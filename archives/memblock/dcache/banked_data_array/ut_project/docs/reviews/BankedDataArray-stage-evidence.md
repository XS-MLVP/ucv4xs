
# BankedDataArray stage_evidence

```yaml
kind: stage_evidence
dut: "BankedDataArray"
reviews:
  refine_tests:
    run: results/20261225T130310Z-474721eb
    source: ut_project/docs/spec/verification/BankedDataArray.md#实现位置检查与一致性自检约定
    observation: 当前签名全量 results/20261225T130310Z-474721eb 为 47 PASS / 0 FAIL / 0 UNCERTAIN（full_selection=true，seed=844146），功能覆盖报告
      6 组（write/read/line/conflict/ecc/init）全部 100.0% 且 covered/goal_met 为真。逐 active 场景复核断言与完成义务：原模板与 API 场景均用合法低地址前态、O-ROW/O-TIMING/O-CONFLICT/O-ECC
      独立预期、真实 valid&&ready 接受沿与下一拍响应/readline can_resp 比较实现，env.finish() 的 assert_settled 结清已接受读/写提交/readline 捕获；API 场景同样使用单
      checker 消费路径，无 assert False 占位，CheckerMismatch 保持 fail-fast。本阶段补齐采样与用例：write_gate_cross 保留 25 个可达交叉单元（排除 5 个 dup=none×selected
      逻辑矛盾单元，wmask=none 用 bank 0 非写探针），test_api_write_gate_mask_cross 以合法写后读回覆盖全部 25 单元；write_timing 从实际同拍写读旧值/下一拍阻塞/提交后新值/普通读采样；wr_read_pattern
      的 set_way_diff_block 与 recovery_allow、wr_line_pattern 的 recovery_allow 从真实阻塞/恢复拍采样；ecc_line_phase 的 hold 在 can_resp=1&can_go=0
      取保持寄存器拍采样；S-READ-WINDOW-BASE 增补多位窗口外 bankMask 样本，S-LINE-DATA-RMASK 增补相邻部分 rmask 样本。最终全量 47 PASS 且功能覆盖 100%，包含
      tests/test_coverage_closure.py 两个低地址合法域补测节点、11 个 random 节点与静态候选探针节点。仍未验证项保持原 deferred/open/gap：S-READ-ADDRDUP-HALF/HASH、S-READ-HOLD-UNSELECTED/OVERLAP、S-WRITE-GATE-UNALIGNED、S-WRITE-BACKPRESSURE、S-LINE-DATA-RMASK-ZERO、S-LINE-CTRL-ATYPICAL、S-CONFLICT-RR-TIE、S-CONFLICT-LINE-EFFECT、S-ECC-*-CORRUPT、S-PSEUDO-INJECT、S-INIT-INFLIGHT-RESET、S-MBIST-DFT-SCOPE、S-DELIVERY-GATE（各自关闭条件见验证规格）；S-ECC-ROUNDTRIP-ALL-ROWS
      仍仅抽样低地址 set 0/21，高地址 hash 与其余 set 为抽样残余。
    next_action: 保留当前签名全量结果与 100% 功能覆盖证据；后续阶段按规格残余向设计 owner/用户确认 open 项并处理原生覆盖与交付复核，不以本阶段通过外推未验证行为。
  review:
    run: results/20261225T130310Z-474721eb
    source: ut_project/docs/spec/verification/BankedDataArray.md#退出与残余
    observation: 综合复核当前签名全量 results/20261225T130310Z-474721eb（full_selection=true，seed=844146）：47 PASS / 0 FAIL / 0 UNCERTAIN，功能覆盖 6 组 100.0%
      且 covered/goal_met=true；原生覆盖 line 2639/2695 有效 100%（justified 56）、branch 294/304 有效 100%（justified 10）、toggle 45546/52212 有效 98.62%（justified
      6030，optional 636），阈值 line 99 / branch 99 / toggle 90 全部 met。groups/checkpoints/refine/static_validation/line_coverage/random/comprehensive 审计均通过。需求与场景矩阵对账：19 条要求、19 个检查点与 39 个已声明场景均有归属；
      active 场景在当前全量真实执行并比较通过；deferred/gap/open 项保持未证明（S-READ-ADDRDUP-HALF/HASH、S-READ-HOLD-UNSELECTED/OVERLAP、S-WRITE-GATE-UNALIGNED、S-LINE-DATA-RMASK-ZERO、S-LINE-CTRL-ATYPICAL、S-CONFLICT-RR-TIE、S-CONFLICT-LINE-EFFECT、S-ECC-*-CORRUPT、S-PSEUDO-INJECT、S-INIT-INFLIGHT-RESET、S-MBIST-DFT-SCOPE、S-DELIVERY-GATE；out-of-domain S-WRITE-BACKPRESSURE），S-ECC-ROUNDTRIP-ALL-ROWS
      仅抽样低地址 set 0/21。静态候选 7 项保持 unconfirmed（S-BDA-RD-SIDEEFF 有定向 characterization results/20261225T123739Z-5af5d529；其余缺独立合同/合法域）。全部要求依据仍为
      inferred/open（无 confirmed 独立输入），因此整体交付仍为 INCOMPLETE，不宣称硬件通过；无 FAIL 节点、无 bug 报告。未发现真实缺口与自动汇总结论冲突。
    next_action: 保留当前签名全量与覆盖审阅；deferred/open 残余等待用户/设计 owner 确认（BDA-DELIVERY、BDA-PSEUDO、BDA-MBIST-DFT、set hash/addr_dup、LqPtr/冲突并列、readline 控制、复位合同等）；下一阶段按原流程生成并复核交付报告，如实披露 INCOMPLETE。
  random:
    source: ut_project/docs/spec/verification/BankedDataArray.md#场景实现范围与抽样残余
    observation: 逐场景核对 39 个已声明场景的随机空间：11 个适用场景新增 tests/test_random_scenarios.py 的 @pytest.mark.random 真实 DUT 节点（定向运行 results/20261225T124858Z-cc86780e，seed=844146，11
      PASS；cases.json 中 roles=random 且 declared_native_seed=844146），均保留独立行/冲突 expected、真实比较与 env.finish 完成义务；其余 28 个场景按可穷举/固定相位/确定性
      clean 标志/out-of-domain 或 deferred-open 无独立 oracle 与合法域记为 not-applicable。随机未替代关键定向组合，也未放宽合法输入域。
    next_action: 保留定向与后续全量回执中的随机节点/seed 对账；deferred/open 场景继续按验证规格等待独立合同确认，不把随机测试外推为未验证行为通过。
    strategies:
    - scenario: S-READ-WINDOW-BASE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_read_window_base
      seed: 844146
    - scenario: S-READ-WINDOW-PARALLEL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_read_window_parallel
      seed: 844146
    - scenario: S-LINE-DATA-RMASK
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_line_data_rmask
      seed: 844146
    - scenario: S-CONFLICT-RR-DETECT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_conflict_rr_detect
      seed: 844146
    - scenario: S-CONFLICT-RR-NOCONFLICT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_conflict_rr_noconflict
      seed: 844146
    - scenario: S-CONFLICT-LINE-DETECT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_conflict_line_detect
      seed: 844146
    - scenario: S-CONFLICT-LINE-NOCONFLICT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_conflict_line_noconflict
      seed: 844146
    - scenario: S-CONFLICT-WR-READ
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_conflict_wr_read
      seed: 844146
    - scenario: S-CONFLICT-WR-LINE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_conflict_wr_line
      seed: 844146
    - scenario: S-ECC-ROUNDTRIP-PATTERN
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_ecc_roundtrip_patterns
      seed: 844146
    - scenario: S-ECC-ROUNDTRIP-ALL-ROWS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_ecc_roundtrip_all_rows
      seed: 844146
    - scenario: S-WRITE-INDEP-ISOLATION
      status: not-applicable
      reason: 单行隔离是固定结构样本；16-bit 数据模式空间已由 S-ECC-ROUNDTRIP-PATTERN 随机节点覆盖，随机不增加隔离结构或历史维度。
    - scenario: S-WRITE-INDEP-MATRIX
      status: not-applicable
      reason: 32 bank x 4 way = 128 个行身份已由定向场景穷举并逐行读回，随机不增加身份空间；数据模式由 S-ECC-ROUNDTRIP-PATTERN 随机覆盖。
    - scenario: S-WRITE-GATE-COMBINED
      status: not-applicable
      reason: wmask 类 x dup valid 类 x 目标 bank 的 25 个可达交叉单元已逐格覆盖（dup=none x selected 的 5 单元逻辑不可达），随机不增加组合空间。
    - scenario: S-WRITE-GATE-UNALIGNED
      status: not-applicable
      reason: 场景 deferred/open：write_dup valid 与主写 valid 对齐前提未确认且无独立 oracle；随机错拍激励只会扩大未确认探针，不能作为合法功能反例。
    - scenario: S-WRITE-TIMING-SAMECYCLE
      status: not-applicable
      reason: 同拍写读的相位关系固定（valid 拍同拍）；定向场景已逐拍比较 ready、旧值与提交后新值，随机数据不增加时序空间。
    - scenario: S-WRITE-TIMING-COMMIT
      status: not-applicable
      reason: 提交前后与阻塞/恢复的固定相位序列已定向覆盖；随机不增加时序或历史空间。
    - scenario: S-WRITE-BACKPRESSURE
      status: not-applicable
      reason: out-of-domain：签名顶层无 io_write_ready/write_dup_*_ready，本层无可构造的合法写反压输入。
    - scenario: S-READ-WAY-EACH
      status: not-applicable
      reason: 4 个 way 已逐一穷举并经 3 个读端口读回，随机不增加 way 选择空间。
    - scenario: S-READ-ADDRDUP-HALF
      status: not-applicable
      reason: 场景 deferred/open：addr_dup 合法域与精确 set hash 未确认，无独立 oracle，随机改变 addr_dup 可能制造非法探针。
    - scenario: S-READ-ADDRDUP-HASH
      status: not-applicable
      reason: 场景 deferred/open：hashBitPairs 定义不在工作区，无独立 oracle。
    - scenario: S-READ-HOLD-UNSELECTED
      status: not-applicable
      reason: 场景 deferred/open：共享 bank 保持语义未由独立合同定义，无确定期望，随机只产生未确认观察。
    - scenario: S-READ-HOLD-OVERLAP
      status: not-applicable
      reason: 场景 deferred/open：跨端口共享 bank 更新与观察责任未确认，无独立 oracle。
    - scenario: S-LINE-DATA-WAY
      status: not-applicable
      reason: 2-bit way 0..3 已逐一穷举并经 readline 比较，随机不增加 way 空间。
    - scenario: S-LINE-DATA-RMASK-ZERO
      status: not-applicable
      reason: 场景 deferred/open：rmask=0 的输出与读使能语义未由独立合同定义。
    - scenario: S-LINE-CTRL-TYPICAL
      status: not-applicable
      reason: 典型控制序列相位固定（捕获/保持更新/保持读取/输出保持）且已定向逐拍覆盖；请求 rmask/way/数据随机已由 S-LINE-DATA-RMASK 随机节点覆盖。
    - scenario: S-LINE-CTRL-ATYPICAL
      status: not-applicable
      reason: 场景 deferred/open：非典型 can_go/can_resp/stall 组合无独立合同。
    - scenario: S-CONFLICT-RR-TIE
      status: not-applicable
      reason: 场景 deferred/open：同 lqIdx 并列与 LqPtr 顺序未确认，无独立 oracle。
    - scenario: S-CONFLICT-LINE-EFFECT
      status: not-applicable
      reason: 场景 deferred/open：readline 读使能副作用与冲突比较范围未确认。
    - scenario: S-ECC-LOAD-FLAGS-CLEAN
      status: not-applicable
      reason: clean 行 delayed 标志恒 0 是确定性属性，定向场景已覆盖 3 端口与观察窗口；随机不增加输出域。
    - scenario: S-ECC-LOAD-FLAGS-SLOW
      status: not-applicable
      reason: slow 抑制相位关系固定且已定向比较 slow 有效/前后拍；随机冲突选择已由 S-CONFLICT-RR-DETECT 随机节点覆盖，本场景不另造随机。
    - scenario: S-ECC-LOAD-FLAGS-CORRUPT
      status: not-applicable
      reason: 场景 deferred/open：错误注入路径缺失，无法构造合法 corrupt 行。
    - scenario: S-ECC-LINE-CLEAN
      status: not-applicable
      reason: clean 行 readline ECC 全 0 是确定性属性，定向场景已覆盖 32 bank 与捕获/保持；随机 rmask/way 已由 S-LINE-DATA-RMASK 随机节点覆盖。
    - scenario: S-ECC-LINE-CORRUPT
      status: not-applicable
      reason: 场景 deferred/open：错误注入路径缺失，无法构造合法 corrupt 行。
    - scenario: S-PSEUDO-INJECT
      status: not-applicable
      reason: 场景 deferred/open：生成顶层无伪错误注入端口，需求与 RTL 冲突。
    - scenario: S-INIT-PRIMED-NONPRIMED
      status: not-applicable
      reason: 已写/未写行是固定二值前置条件；未写行无确定期望仅记录，随机不增加合法输入或输出域。
    - scenario: S-INIT-INFLIGHT-RESET
      status: not-applicable
      reason: 场景 deferred/open：独立复位合同缺失。
    - scenario: S-MBIST-DFT-SCOPE
      status: not-applicable
      reason: 场景 deferred/open：MBIST/DFT 侧带功能合同缺失。
    - scenario: S-DELIVERY-GATE
      status: not-applicable
      reason: 场景 deferred/open：交付门禁类型待用户确认，且不是硬件激励场景。
  line_coverage:
    run: results/20261225T130310Z-474721eb
    source: ut_project/docs/spec/design/BankedDataArray.md#观察精度与未证明义务
    observation: 当前签名全量 results/20261225T130310Z-474721eb 为 47 PASS/0 FAIL（新增 tests/test_coverage_closure.py 两个低地址合法域用例后重跑全量）。逐项核对物理行、分支和翻转零点：行
      56 点均为 MBIST 非激活路径、initial 复位分支或生成顶层 DPI finish 辅助函数；分支 10 点均为 MBIST 非激活、initial 复位分支或 SRAM 时钟门控下 RW0_en 恒 1 的 else 分支；翻转
      6666 点中，MBIST/DFT/SRAM 侧带（SidebandDriver 固定非激活）、errorMask（无错误注入端口、clean 行恒 0）和 r_bank_addr 槽位常量低 3 位记为 justified；剩余 636
      点均为高地址 hash 位（addr[47:12]、set bit6/7、io_r_addr[7]），按验证规格 deferred/open 非必验缺口记为 optional。低地址可达字段与 readline codeword 翻转已由新用例补齐（定向
      run results/20261225T130155Z-62a11408 新增 788 toggle 命中且 2 PASS）。
    next_action: 保留当前全量计数与逐点依据；高地址 hash 与错误注入等 deferred/open 项仍按验证规格关闭条件等待独立合同，不把 optional 当作已验证；后续若取得合同或受验输入变化再复核本审阅。
    uncovered:
    - metric: branch
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 545
      group:
        scope: source-line
      status: justified
      reason: MbistPipeDCacheData 的该分支依赖 activated=1；MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE deferred），activated
        恒 0，该分支不可达。
    - metric: branch
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 552
      group:
        scope: source-line
      status: justified
      reason: MbistPipeDCacheData 的该分支依赖 activated=1；MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE deferred），activated
        恒 0，该分支不可达。
    - metric: branch
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 583
      group:
        scope: source-line
      status: justified
      reason: MbistPipeDCacheData 的该分支依赖 activated=1；MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE deferred），activated
        恒 0，该分支不可达。
    - metric: branch
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_246.sv
      line: 122
      group:
        scope: source-line
      status: justified
      reason: 该分支位于生成 RTL 的 `initial` 块 `if (reset)`；仿真 time 0 时 reset 保持低、夹具构造后才 dut.reset.Set(1)（conftest.py），initial 块只执行一次，该分支不可达。
    - metric: branch
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_248.sv
      line: 122
      group:
        scope: source-line
      status: justified
      reason: 该分支位于生成 RTL 的 `initial` 块 `if (reset)`；仿真 time 0 时 reset 保持低、夹具构造后才 dut.reset.Set(1)（conftest.py），initial 块只执行一次，该分支不可达。
    - metric: branch
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_250.sv
      line: 122
      group:
        scope: source-line
      status: justified
      reason: 该分支位于生成 RTL 的 `initial` 块 `if (reset)`；仿真 time 0 时 reset 保持低、夹具构造后才 dut.reset.Set(1)（conftest.py），initial 块只执行一次，该分支不可达。
    - metric: branch
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_254.sv
      line: 122
      group:
        scope: source-line
      status: justified
      reason: 该分支位于生成 RTL 的 `initial` 块 `if (reset)`；仿真 time 0 时 reset 保持低、夹具构造后才 dut.reset.Set(1)（conftest.py），initial 块只执行一次，该分支不可达。
    - metric: branch
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_262.sv
      line: 122
      group:
        scope: source-line
      status: justified
      reason: 该分支位于生成 RTL 的 `initial` 块 `if (reset)`；仿真 time 0 时 reset 保持低、夹具构造后才 dut.reset.Set(1)（conftest.py），initial 块只执行一次，该分支不可达。
    - metric: branch
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/array_256x88.sv
      line: 74
      group:
        scope: source-line
      status: justified
      reason: SRAM 时钟由 MbistClockGateCell 仅在 rckEn|wckEn 时打开，且 SRAM 侧带 io_broadcast_ram_hold 由 SidebandDriver 固定为 0，因此 RW0_clk
        上升沿时 RW0_en=finalRamWen|rckEn 恒为 1，else 分支不可达（design spec OBS-MBIST/宏内部留项；env/driver.py SidebandDriver）。
    - metric: branch
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6487
      group:
        scope: source-line
      status: justified
      reason: 该分支位于生成 RTL 的 `initial` 块 `if (reset)`；仿真 time 0 时 reset 保持低、夹具构造后才 dut.reset.Set(1)（conftest.py），initial 块只执行一次，该分支不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 546
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 547
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 548
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 549
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 553
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 554
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 555
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 556
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 584
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 585
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 586
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 587
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 588
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 589
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 590
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 591
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 592
      status: justified
      reason: MbistPipeDCacheData 的 MBIST 寄存器更新行仅在 activated=1 时执行；本配置 MBIST/DFT 侧带由 SidebandDriver 固定为非激活（OBS-MBIST；S-MBIST-DFT-SCOPE
        deferred），activated 恒 0，该行不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_246.sv
      line: 123
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_248.sv
      line: 123
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_250.sv
      line: 123
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_254.sv
      line: 123
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_262.sv
      line: 123
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6488
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6489
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6490
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6491
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6492
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6493
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6494
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6495
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6496
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6497
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6498
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6499
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6500
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6501
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6502
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6503
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6504
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6505
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6506
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6507
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6508
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6509
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6510
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6511
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6512
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6513
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6514
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6515
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6516
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6517
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6518
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6519
      status: justified
      reason: 该行位于生成 RTL 的 `initial` 块 `if (reset)` 分支；仿真 time 0 时 reset 由封装保持低、夹具在构造后才 dut.reset.Set(1)（conftest.py native_dut），initial
        块只执行一次，该行在当前仿真流程不可达。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 1147
      status: justified
      reason: 该行是生成顶层导出的 DPI-C finish 辅助函数体；Python/xspcomm 流程通过 DUT.Finish() 与仿真结束退出，不调用该函数（conftest.py），属生成封装非功能路径。
    - metric: line
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 1148
      status: justified
      reason: 该行是生成顶层导出的 DPI-C finish 辅助函数体；Python/xspcomm 流程通过 DUT.Finish() 与仿真结束退出，不调用该函数（conftest.py），属生成封装非功能路径。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank.sv
      line: 17
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank.sv
      line: 18
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_16.sv
      line: 17
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_16.sv
      line: 18
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_16.sv
      line: 24
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_2.sv
      line: 10
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_2.sv
      line: 15
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_2.sv
      line: 17
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_2.sv
      line: 18
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_2.sv
      line: 24
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_4.sv
      line: 16
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_4.sv
      line: 17
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_4.sv
      line: 18
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_4.sv
      line: 23
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_4.sv
      line: 24
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_8.sv
      line: 17
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_8.sv
      line: 18
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/DataSRAMBank_8.sv
      line: 24
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 49
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 50
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 54
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 55
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 56
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 58
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 61
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 62
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 63
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 68
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 70
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 71
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 72
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 73
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 80
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 81
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 82
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 83
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 88
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 89
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 90
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 91
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 92
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 93
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 99
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 100
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 101
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 102
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 103
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 108
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 109
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 111
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 112
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 113
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 118
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 119
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 120
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 121
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 122
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 123
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 128
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 129
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 130
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 131
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 132
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 133
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 138
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 139
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 140
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 141
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 142
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 143
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 149
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 150
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 151
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 152
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 153
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 159
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 160
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 161
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 162
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 163
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 168
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 169
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 170
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 171
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 172
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 173
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 178
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 179
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 180
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 181
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 182
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 183
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 188
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 189
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 190
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 191
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 192
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 193
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 199
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 200
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 201
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 202
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 203
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 209
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 210
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 211
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 212
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 213
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 218
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 219
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 220
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 221
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 222
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 223
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 228
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 229
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 230
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 231
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 232
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 233
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 238
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 239
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 240
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 241
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 242
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 243
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 248
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 249
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 250
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 251
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 252
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 253
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 258
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 259
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 260
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 261
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 262
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 263
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 269
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 270
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 271
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 272
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 273
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 278
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 279
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 280
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 281
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 282
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 283
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 288
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 289
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 291
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 292
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 293
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 299
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 300
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 301
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 302
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 303
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 308
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 309
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 311
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 312
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 313
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 318
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 319
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 320
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 321
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 322
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 323
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 328
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 329
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 330
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 331
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 332
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 333
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 339
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 340
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 341
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 342
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 343
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 348
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 349
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 350
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 351
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 352
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 353
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 358
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 359
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 360
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 361
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 362
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 363
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 368
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 369
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 370
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 371
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 372
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 373
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 378
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 379
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 382
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 383
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 384
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 385
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 386
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 387
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 388
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 389
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 390
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 391
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 392
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 393
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 394
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 395
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 396
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 397
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 398
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 399
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 400
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 401
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 402
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 403
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 404
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 405
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 406
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 407
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 408
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 409
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 410
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 411
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 412
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 414
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 418
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 419
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 420
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 422
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 429
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 432
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 438
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 456
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 462
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 468
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 471
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 477
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 489
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 492
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 495
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 498
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 501
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/MbistPipeDCacheData.sv
      line: 513
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_246.sv
      line: 66
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_246.sv
      line: 67
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_246.sv
      line: 80
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_246.sv
      line: 81
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_248.sv
      line: 50
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_248.sv
      line: 64
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_248.sv
      line: 66
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_248.sv
      line: 67
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_248.sv
      line: 73
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_248.sv
      line: 80
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_248.sv
      line: 81
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_248.sv
      line: 86
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_248.sv
      line: 87
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_250.sv
      line: 65
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_250.sv
      line: 66
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_250.sv
      line: 67
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_250.sv
      line: 72
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_250.sv
      line: 73
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_250.sv
      line: 79
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_250.sv
      line: 80
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_250.sv
      line: 81
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_250.sv
      line: 85
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_250.sv
      line: 87
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_254.sv
      line: 66
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_254.sv
      line: 67
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_254.sv
      line: 73
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_254.sv
      line: 80
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_254.sv
      line: 81
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_254.sv
      line: 87
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_262.sv
      line: 66
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_262.sv
      line: 67
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_262.sv
      line: 73
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_262.sv
      line: 80
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_262.sv
      line: 81
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/BankedDataArray/SRAMTemplate_262.sv
      line: 87
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 52
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 53
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 60
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 61
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 68
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 69
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 75
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 117
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 120
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 123
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 126
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 129
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 132
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 135
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 138
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 141
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 144
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 147
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 150
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 153
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 156
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 159
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 162
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 168
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 171
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 174
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 177
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 180
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 183
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 186
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 189
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 192
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 195
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 198
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 201
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 204
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 207
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 210
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 243
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 246
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 249
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 252
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 255
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 258
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 261
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 264
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 267
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 270
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 273
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 276
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 279
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 282
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 285
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 288
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 291
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 294
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 297
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 300
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 303
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 306
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 309
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 312
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 315
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 318
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 321
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 324
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 327
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 330
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 333
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 336
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 375
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 376
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 380
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 381
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 382
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 384
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 386
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 387
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 389
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 392
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 403
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 413
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 415
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 420
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 429
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 432
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 441
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 443
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 449
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 453
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 455
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 457
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 458
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 460
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 461
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 462
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 464
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 472
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 473
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 479
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 484
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 489
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 493
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 496
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 503
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 511
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 514
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 515
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 520
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 538
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 548
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 552
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 560
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 567
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 570
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 573
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 576
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 578
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 581
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 586
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 587
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 601
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 606
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1126
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1127
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1130
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1131
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1132
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1134
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1135
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1244
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1246
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1248
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1249
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1256
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1261
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1262
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1264
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1270
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1272
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1275
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1276
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1287
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1309
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1331
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1817
      group:
        scope: source-line
      status: justified
      reason: design spec 读返回窗口映射规定槽位 j 对应绝对 bank=bankBase+j；r_bank_addr_{slot} 低 3 位恒等于槽位号 j，仅高 2 位随 addr[5:4] 变化，该点为结构常量。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1821
      group:
        scope: source-line
      status: justified
      reason: design spec 读返回窗口映射规定槽位 j 对应绝对 bank=bankBase+j；r_bank_addr_{slot} 低 3 位恒等于槽位号 j，仅高 2 位随 addr[5:4] 变化，该点为结构常量。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1823
      group:
        scope: source-line
      status: justified
      reason: design spec 读返回窗口映射规定槽位 j 对应绝对 bank=bankBase+j；r_bank_addr_{slot} 低 3 位恒等于槽位号 j，仅高 2 位随 addr[5:4] 变化，该点为结构常量。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1998
      group:
        scope: source-line
      status: justified
      reason: design spec 读返回窗口映射规定槽位 j 对应绝对 bank=bankBase+j；r_bank_addr_{slot} 低 3 位恒等于槽位号 j，仅高 2 位随 addr[5:4] 变化，该点为结构常量。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 1999
      group:
        scope: source-line
      status: justified
      reason: design spec 读返回窗口映射规定槽位 j 对应绝对 bank=bankBase+j；r_bank_addr_{slot} 低 3 位恒等于槽位号 j，仅高 2 位随 addr[5:4] 变化，该点为结构常量。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2001
      group:
        scope: source-line
      status: justified
      reason: design spec 读返回窗口映射规定槽位 j 对应绝对 bank=bankBase+j；r_bank_addr_{slot} 低 3 位恒等于槽位号 j，仅高 2 位随 addr[5:4] 变化，该点为结构常量。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2002
      group:
        scope: source-line
      status: justified
      reason: design spec 读返回窗口映射规定槽位 j 对应绝对 bank=bankBase+j；r_bank_addr_{slot} 低 3 位恒等于槽位号 j，仅高 2 位随 addr[5:4] 变化，该点为结构常量。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2003
      group:
        scope: source-line
      status: justified
      reason: design spec 读返回窗口映射规定槽位 j 对应绝对 bank=bankBase+j；r_bank_addr_{slot} 低 3 位恒等于槽位号 j，仅高 2 位随 addr[5:4] 变化，该点为结构常量。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2004
      group:
        scope: source-line
      status: justified
      reason: design spec 读返回窗口映射规定槽位 j 对应绝对 bank=bankBase+j；r_bank_addr_{slot} 低 3 位恒等于槽位号 j，仅高 2 位随 addr[5:4] 变化，该点为结构常量。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2005
      group:
        scope: source-line
      status: justified
      reason: design spec 读返回窗口映射规定槽位 j 对应绝对 bank=bankBase+j；r_bank_addr_{slot} 低 3 位恒等于槽位号 j，仅高 2 位随 addr[5:4] 变化，该点为结构常量。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2049
      group:
        scope: source-line
      status: justified
      reason: design spec 读返回窗口映射规定槽位 j 对应绝对 bank=bankBase+j；r_bank_addr_{slot} 低 3 位恒等于槽位号 j，仅高 2 位随 addr[5:4] 变化，该点为结构常量。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2052
      group:
        scope: source-line
      status: justified
      reason: design spec 读返回窗口映射规定槽位 j 对应绝对 bank=bankBase+j；r_bank_addr_{slot} 低 3 位恒等于槽位号 j，仅高 2 位随 addr[5:4] 变化，该点为结构常量。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2053
      group:
        scope: source-line
      status: justified
      reason: design spec 读返回窗口映射规定槽位 j 对应绝对 bank=bankBase+j；r_bank_addr_{slot} 低 3 位恒等于槽位号 j，仅高 2 位随 addr[5:4] 变化，该点为结构常量。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2054
      group:
        scope: source-line
      status: justified
      reason: design spec 读返回窗口映射规定槽位 j 对应绝对 bank=bankBase+j；r_bank_addr_{slot} 低 3 位恒等于槽位号 j，仅高 2 位随 addr[5:4] 变化，该点为结构常量。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2705
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2708
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2711
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2714
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2717
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2720
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2723
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2726
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2729
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2732
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2735
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2738
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2741
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2744
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2747
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2750
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2753
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2756
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2759
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2762
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2765
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2768
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2771
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2774
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2777
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2780
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2783
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2786
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2789
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2792
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2795
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 2798
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6527
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6528
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6529
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6533
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6574
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6575
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6576
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6577
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6622
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6623
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6624
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6625
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6629
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6630
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6670
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6671
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6672
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6673
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6678
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6718
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6719
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6720
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6721
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6725
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6726
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6767
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6768
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6769
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6773
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6774
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6814
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6815
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6816
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6817
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6821
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6822
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6862
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6863
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6864
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6865
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6869
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6870
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6910
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6911
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6912
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6913
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6918
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6958
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6959
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6960
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6961
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 6966
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7006
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7007
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7008
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7009
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7013
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7014
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7054
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7055
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7056
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7057
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7061
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7062
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7102
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7103
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7104
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7105
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7109
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7110
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7150
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7151
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7152
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7153
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7158
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7198
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7199
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7200
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7201
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7206
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7246
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7247
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7248
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7249
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7253
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7254
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7294
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7295
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7296
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7297
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7301
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7302
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7340
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7341
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7342
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7343
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7347
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7348
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7386
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7387
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7388
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7389
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7393
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7394
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7432
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7433
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7434
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7435
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7439
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7440
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7478
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7479
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7480
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7481
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7486
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7524
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7525
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7526
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7527
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7531
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7532
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7570
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7571
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7572
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7573
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7577
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7578
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7617
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7618
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7619
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7624
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7662
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7663
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7664
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7665
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7669
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7670
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7709
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7710
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7711
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7715
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7716
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7754
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7755
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7756
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7757
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7761
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7762
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7800
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7801
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7802
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7803
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7808
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7846
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7847
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7848
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7849
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7853
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7854
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7892
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7893
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7894
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7895
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7899
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7900
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7938
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7939
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7940
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7941
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7945
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7946
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7984
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7985
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7986
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7987
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7991
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray.sv
      line: 7992
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 9
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 10
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 17
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 18
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 25
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 26
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 32
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 74
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 80
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 83
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 86
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 89
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 92
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 98
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 101
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 104
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 110
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 113
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 116
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 119
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 122
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 125
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 128
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 131
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 134
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 137
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 143
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 146
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 149
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 152
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 155
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 158
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 161
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 167
      group:
        scope: source-line
      status: optional
      reason: 高地址 set hash 与 addr[47:12] 映射在验证规格中为 deferred/open（S-READ-ADDRDUP-HASH、OBS-SET-HASH、S-ECC-ROUNDTRIP-ALL-ROWS 抽样残余）；本轮
        active 合法域限定 addr[47:12]=0 的低地址，该高位翻转点属非必验缺口，toggle 有效覆盖率已达配置阈值，保留 optional 并沿用验证规格关闭条件。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 200
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 203
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 206
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 209
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 212
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 215
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 218
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 221
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 224
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 227
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 230
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 233
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 236
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 239
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 242
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 245
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 248
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 251
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 254
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 257
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 260
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 263
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 266
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 269
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 272
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 275
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 278
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 281
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 284
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 287
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 290
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 293
      group:
        scope: source-line
      status: justified
      reason: 生成顶层无伪错误注入端口（design spec OBS-PSEUDO；verification spec S-PSEUDO-INJECT/S-ECC-LINE-CORRUPT deferred），clean 行经合法写路径写入后
        errorMask 恒 0；当前构建无合法 corrupt 行激励，errorMask 翻转点不可达。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 332
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 333
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 337
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 338
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 339
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 341
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 343
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 344
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 346
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 349
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 360
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 370
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 372
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 377
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 386
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 389
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 398
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 400
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 406
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 410
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 412
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 414
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 415
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 417
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 418
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 419
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 421
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 429
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 430
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 436
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 441
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 446
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 450
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 453
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 460
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 468
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 471
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 472
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 477
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 495
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 505
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 509
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 517
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 524
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 527
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 530
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 533
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 535
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 538
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 543
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 544
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 558
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
    - metric: toggle
      build: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
      source: /home/piyan/XS/workspace/output/task-000006/workspace/ut_project/dut/BankedDataArray/BankedDataArray_top.sv
      line: 563
      group:
        scope: source-line
      status: justified
      reason: MBIST/DFT 侧带在本配置中由 SidebandDriver 固定为非激活（design spec OBS-MBIST/BDA-MBIST-DFT；verification spec S-MBIST-DFT-SCOPE
        deferred）；这些点只属于 MbistPipeDCacheData、boreChildrenBd_*、sigFromSrams_*、childBd_*、bd_* 侧带路径，当前默认非激活配置下不可达，非必验。
```
