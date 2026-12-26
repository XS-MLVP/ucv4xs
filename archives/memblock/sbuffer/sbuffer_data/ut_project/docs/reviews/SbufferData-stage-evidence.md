
# SbufferData 分阶段复核证据

## 来源与范围

本文件记录 SbufferData 单元验证各阶段的复核证据。当前阶段为 `verification_review_and_summary`（19-verification_review_and_summary），依据当前全量运行 `results/20261226T060440Z-39ec0570`（full_selection=true，45/45 PASS，seed=582632）、设计规格 `ut_project/docs/spec/design/SbufferData.md`、验证规格 `ut_project/docs/spec/verification/SbufferData.md`、覆盖模型 `ut_project/coverage.py` 以及同轮原生与功能覆盖报告复核；历史 `refine_tests`、`random` 与 `line_coverage` 复核记录保留在下方 YAML 中并已对齐当前运行。

```yaml
kind: stage_evidence
dut: SbufferData
reviews:
  review:
    run: results/20261226T060440Z-39ec0570
    source: ut_project/docs/spec/verification/SbufferData.md
    observation: >-
      按全量范围对账当前全量 results/20261226T060440Z-39ec0570（full_selection=true，45/45 PASS，seed=582632；32 个功能候选 + 13 个设施自检；功能覆盖 4 组均 goal_met=true、coverage=100%、collection_complete=true、has_illegal=false；原生 line 8905/8907、branch 2115/2116、toggle 35342/35342 达标）。
      UTProject audit(groups/checkpoints/refine/random) 结果：4 FG / 15 FC / 15 CK；20 场景 / 38 矩阵单元（34 planned、4 deferred/gap）；随机 20 策略 / 12 tested，12 个 @pytest.mark.random 节点 declared_native_seed=582632 且 PASS。
      checkpoints_for_review 为空（同场景无失败需回查），matrix_gaps、missing_scenarios、unclassified_failures、targeted_conflicts 均为空，issues_total=0；checkpoint 结果 15 项 UNCERTAIN（因全部 FC basis=inferred）、34/34 planned 单元 PASS。
      本轮修复：test_native_coverage_sweep.py::test_native_coverage_wline_flush_sweep 的 ut_check('M-RESET-MASK-CLEAR') 及 M-BYTE-ALL/M-BYTE-ZERO 不属于节点 scenario 的 UT_STAGE_EVIDENCE_MISSING 冲突——补声明 S-BYTE-MASK-WRITE，setup reset 改为不绑定矩阵 check_id，定向与全量复验后比较项与场景归属无冲突。
      静态候选 9 项均保持 unconfirmed（缺独立签核规格，见 SbufferData-static-review.md）；4 个 deferred/gap 场景与 15 条 inferred FC 持续披露，未因本轮复核关闭。
    next_action: >-
      保持交付状态 INCOMPLETE（依据未确认 + 4 个 deferred/gap 场景）；由设计 owner 登记并签核独立 SbufferData 规格（runtime_options.ut_documents）并重启任务重新 inspect 后，补 S-WLINE-NONZERO、S-LANE-ALIAS、S-DUAL-PORT-OVERLAP、S-RESET-INFLIGHT 定向比较并复核 static 候选；RTL/构建/测试输入再变化时按新全量重新核对覆盖与摘要。登记残余不等于硬件验收通过。
  refine_tests:
    run: results/20261226T060440Z-39ec0570
    source: ut_project/docs/spec/verification/SbufferData.md
    observation: >-
      当前全量 full_selection=true，45 个用例全部 PASS（32 个功能候选、13 个设施自检），
      无 FAIL/ERROR/UNCERTAIN。逐场景复核：16 个 active 场景、34 个 planned 矩阵单元
      均在真实原生 DUT 上执行并经 ut_check 与独立输入历史模型（ut_project/model.py）
      比较，捕获沿保持、提交沿更新或无副作用、未选中行/lane/字节保持、known 账本未写
      字节不比较，且每个场景以 finish(observe_cycles=1) 确认 pending 与 ticket 全部结清。
      本轮针对旧全量 results/20261226T052747Z-585f53e9 的功能覆盖缺口（FG-WRITE 的
      mask_kind.zero 与 byte_mask_outcome["zero","held"] 未命中）补入合法用例
      test_byte_mask_zero_write_no_change（S-BYTE-MASK-WRITE / M-BYTE-ZERO：mask=0 且
      valid=1、wline=0 的写被接受进入固定两拍流水，但不更新任何字节或 mask），并同步
      在验证规格登记 M-BYTE-ZERO 与全 0 mask 激励。同轮 functional-coverage.json 显示
      4 个正式组全部 goal_met=true、overall=100%、collection_complete=true、
      has_illegal=false；15 个含 planned 单元的 CK 均有正式关联命中。weight=0 的
      合同未确认诊断项（wline_nonzero、lane_high_alias、dual_overlap、reset_inflight）
      保持 0 命中，不计入目标。环境与自检复核：test_env_paired_positive_negative 与
      test_env_controlled_width_restore 以同一比较路径对单字段、单 bit 和时序偏差的负
      对照在 ut_check 比较点抛出 ScoreboardMismatch，合规正对照通过，覆盖采样仅在比较
      成功后按独立输入历史发出，不依赖任何已知缺陷；未删除 bin、未降低 goal、未扩大
      非法激励。
    next_action: >-
      功能覆盖已在当前全量达标，本阶段可完成；仍保留未验证项：4 个 deferred/gap 场景
      （S-WLINE-NONZERO / M-WLINE-NONZERO、S-LANE-ALIAS / M-LANE-HIGH-ALIAS、
      S-DUAL-PORT-OVERLAP / M-DUAL-OVERLAP、S-RESET-INFLIGHT / M-RESET-INFLIGHT-CANCEL）
      需设计 owner 签核独立规格后补定向比较；15 条 FC 仍为 basis: inferred，缺独立签核
      规格；原生行/分支/翻转覆盖审阅留待后续原生覆盖阶段按 guide_doc/ut_coverage.md 逐项
      处置，当前未作为本阶段结论。
  random:
    source: ut_project/docs/spec/verification/SbufferData.md
    observation: 当前全量 results/20261226T060440Z-39ec0570（full_selection=true，seed=582632，45/45 PASS，其中 12 个 @pytest.mark.random
      真实 DUT 节点全部 PASS）逐场景核对随机策略：12 个 active 场景各新增可重放随机历史节点，覆盖定向未展开的组合/历史空间——stratified zero/single/multi/all 16-bit mask 与随机
      data/row/lane 写历史（S-BYTE-MASK-WRITE）、随机忽略 mask 的 wline=1 零 payload 广播（S-WLINE-ZERO）、2..16 行随机 wvec 位图（S-WVEC-MULTILINE）、随机双端口异行/异
      lane/同 lane 不重叠字节合并（S-DUAL-PORT-MERGE）、同/小行池背靠背累积与子集复写（S-WRITE-ACCUM）、随机行/位图 flush 及同行/异行同拍 flush+写（S-FLUSH-LINE、S-FLUSH-WVEC、S-FLUSH-WRITE-SAME、S-FLUSH-WRITE-DIFF）、排空后随机复位保持拍数与复位后新写（S-RESET-IDLE）、随机
      back-to-back write/flush/idle 交错（S-TIMING-LATENCY）、部分写后未写字节 known 账本边界（S-DATA-UNINIT）。每节点在用例内由 config option toffee_ut_seed
      派生随机序列并断言 native_dut fixture 的 user_properties 声明同一 seed（conftest.py:34-42 将该 seed 以 +verilator+seed 传入 DUT 构造）；cases.json
      回执各节点 roles=[random]、selftest=false、declared_native_seed=582632、scenarios 与所引策略一致、call 比较均为 PASS。其余 8 个场景按 reason 记为 not-applicable（4
      个 deferred/gap 无独立 oracle 不探测；lane 4 值/M-BYTE 枚举、valid=0 单结果域与 idle 单输入域已被定向穷举）。本次随机未暴露 FAIL；未声称已覆盖 deferred/gap 行为或 44-bit
      全地址/非零 wline payload。
    next_action: 后续原生覆盖审阅与全局复核继续引用当前全量 results/20261226T060440Z-39ec0570；4 个 deferred/gap 场景待设计 owner 提供并签核独立 SbufferData 规格后按合同补定向/随机比较；若后续修改随机序列或
      seed，需重跑受影响节点并重新发布全量核对 declared_native_seed 与结果。
    strategies:
    - scenario: S-BYTE-MASK-WRITE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_byte_mask_write
      result: PASS
    - scenario: S-WLINE-ZERO
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_wline_zero_broadcast
      result: PASS
    - scenario: S-WVEC-MULTILINE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_wvec_multiline
      result: PASS
    - scenario: S-DUAL-PORT-MERGE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_dual_port_merge
      result: PASS
    - scenario: S-WRITE-ACCUM
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_write_accum
      result: PASS
    - scenario: S-FLUSH-LINE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_flush_line
      result: PASS
    - scenario: S-FLUSH-WVEC
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_flush_wvec
      result: PASS
    - scenario: S-FLUSH-WRITE-SAME
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_flush_write_same
      result: PASS
    - scenario: S-FLUSH-WRITE-DIFF
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_flush_write_diff
      result: PASS
    - scenario: S-RESET-IDLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_reset_idle
      result: PASS
    - scenario: S-TIMING-LATENCY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_timing_latency
      result: PASS
    - scenario: S-DATA-UNINIT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_data_uninit
      result: PASS
    - scenario: S-WLINE-NONZERO
      status: not-applicable
      reason: deferred/gap 场景：wline=1 非零 payload 的合法性待设计 owner 独立规格确认，无独立 oracle；随机测试不探测未确认合法域，保持未证明。
    - scenario: S-LANE-SELECT
      status: not-applicable
      reason: vwordOffset[1:0] 仅 4 个取值，定向 test_lane_select_sweep 已逐值穷举；高位别名属 deferred S-LANE-ALIAS 且无独立 oracle；随机仅在其他写场景中自然复用合法
        lane 取值，不增加本场景可区分等价类。
    - scenario: S-LANE-ALIAS
      status: not-applicable
      reason: deferred/gap 场景：vwordOffset[43:2] don't-care 与 lane 别名语义待独立规格确认，无独立 oracle；随机测试保持 vwordOffset 高位为 0，不探测未确认行为。
    - scenario: S-INVALID-WRITE
      status: not-applicable
      reason: valid=0 的结果域单一（无任何状态变化），任意 payload/wline 属于同一等价类；定向 test_invalid_write_no_side_effect 已覆盖 wline=0/1、任意非零字段与后续两拍空闲，随机载荷不增加可区分结果域。
    - scenario: S-DUAL-PORT-OVERLAP
      status: not-applicable
      reason: deferred/gap 场景：双端口同字节优先级与父块合法并发域待独立规格确认，无独立 oracle；随机双端口测试已约束字节不重叠。
    - scenario: S-FLUSH-INVALID
      status: not-applicable
      reason: maskFlushReq.valid=0 结果域单一（mask 不变），wvec 任意取值不产生可区分结果；定向 test_invalid_flush_no_side_effect 已覆盖 wvec=0xFFFF 与后续两拍空闲。
    - scenario: S-RESET-INFLIGHT
      status: not-applicable
      reason: deferred/gap 场景：复位生效沿与在途写/清理取消语义待独立规格确认，无独立 oracle；随机复位仅在排空后施加。
    - scenario: S-IDLE-STABLE
      status: not-applicable
      reason: 输入域仅空闲一种，无可参数化组合；定向 test_idle_outputs_stable 已覆盖连续 4 拍空闲逐拍保持，随机不增加可区分历史。
  line_coverage:
    run: results/20261226T060440Z-39ec0570
    source: ut_project/docs/spec/design/SbufferData.md#6-主要风险与未决项
    observation: 已核对当前全量 results/20261226T060440Z-39ec0570（full_selection=true，45/45 PASS，seed=582632，build=684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d）的物理行/分支/翻转实际计数：line
      8905/8907=99.98%（阈值99%）、branch 2115/2116=99.95%（阈值99%）、toggle 35342/35342=100.00%（阈值90%）。与上一全量 results/20261226T055746Z-5a7982cc
      逐点核对计数与零点完全一致（build 相同，回零 0）；本轮仅修正 test_native_coverage_sweep.py 的 ut_check 场景归属/check_id 引用（补声明 S-BYTE-MASK-WRITE，setup reset 不绑定 M-RESET-MASK-CLEAR），未改变激励与覆盖采集。新增 tests/test_native_coverage_sweep.py
      两个真实 DUT 用例（独立输入历史模型比较 + finish 有界完成）：wvec=0xFFFF/mask=0xFFFF 对 0->全1->0 载荷遍历两端口全部 16 行×4 lane×16 字节、零 payload wline 广播、全行
      flush，以及 valid=0/vwordOffset=44'hFFFFFFFFF 的 active 无效写请求（S-INVALID-WRITE，合法无副作用并翻转两端口 vwordOffset[43:2] 输入位，不探测 S-LANE-ALIAS
      合法写别名）。剩余 3 个零点均已独立核对：line 仅 SbufferData_top.sv:4149-4150（生成测试平台包装器的 DPI-C finish 函数，正常 pytest/Finish 路径不调用，非 DUT RTL 责任）；branch
      仅 SbufferData.sv:21319 生成 RTL initial 块 if(reset) 的 else 分支（initial 块仅时间 0 执行一次，运行期激励不可达，属工具/生成 RTL 边界）。无必验 gap；deferred
      场景（S-WLINE-NONZERO/S-LANE-ALIAS/S-DUAL-PORT-OVERLAP/S-RESET-INFLIGHT）仍按验证规格保持未证明，不纳入本次原生覆盖关闭声明。
    next_action: 保留 2 个 justified 行与 1 个 justified 分支的工具/包装器边界依据；后续 RTL/构建/测试输入变化时按新全量重新核对。deferred/gap 功能场景需设计 owner 提供并签核独立
      SbufferData 规格后另补定向/随机比较；当前覆盖复核完成不等于硬件验收通过。
    uncovered:
    - metric: branch
      build: 684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
      source: /home/piyan/XS/workspace_new/task-19@SbufferData@toffee-ut@ut@SbufferData_continue/ut_project/dut/SbufferData/SbufferData.sv
      line: 21319
      group:
        scope: source-line
      status: justified
      reason: 该 branch 点为生成 RTL initial 块内 if(reset) 的 else 分支；initial 块仅在时间 0 执行一次，运行期激励无法到达该分支，属于工具/生成 RTL 边界而非 DUT 功能路径（design
        规格 §6 第 6 项已记录）。
    - metric: line
      build: 684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
      source: /home/piyan/XS/workspace_new/task-19@SbufferData@toffee-ut@ut@SbufferData_continue/ut_project/dut/SbufferData/SbufferData_top.sv
      line: 4149
      status: justified
      reason: SbufferData_top.sv 是生成的仿真测试平台包装器而非 DUT RTL；4149-4150 定义 DPI-C finish_FUGVlciI6P3/$finish 提前终止辅助函数，正常 pytest 运行与
        Finish() 路径不调用它，不属于 SbufferData 功能行为或本层验证责任（design 规格 §3 责任边界）。
    - metric: line
      build: 684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
      source: /home/piyan/XS/workspace_new/task-19@SbufferData@toffee-ut@ut@SbufferData_continue/ut_project/dut/SbufferData/SbufferData_top.sv
      line: 4150
      status: justified
      reason: SbufferData_top.sv 是生成的仿真测试平台包装器而非 DUT RTL；4149-4150 定义 DPI-C finish_FUGVlciI6P3/$finish 提前终止辅助函数，正常 pytest 运行与
        Finish() 路径不调用它，不属于 SbufferData 功能行为或本层验证责任（design 规格 §3 责任边界）。
```

## 逐场景断言与完成义务复核

- 写场景（S-BYTE-MASK-WRITE 含新增 M-BYTE-ZERO、S-WLINE-ZERO、S-LANE-SELECT、S-WVEC-MULTILINE、S-INVALID-WRITE、S-DUAL-PORT-MERGE、S-WRITE-ACCUM）：逐笔在捕获沿与提交沿用输入历史模型比较，检查未选中行/lane/字节保持及无副作用；新增 M-BYTE-ZERO 同时覆盖已写 lane 与未写 lane 的 mask=0 有效写。
- 清理场景（S-FLUSH-LINE、S-FLUSH-WVEC、S-FLUSH-WRITE-SAME、S-FLUSH-WRITE-DIFF、S-FLUSH-INVALID）：检查目标行 mask 清零、data 保留、未置位行保持及同拍先清后写优先级。
- 复位与时序场景（S-RESET-IDLE、S-TIMING-LATENCY、S-IDLE-STABLE、S-DATA-UNINIT）：检查复位期间与释放后 mask 全 0、复位后新写固定两拍、空闲多拍保持、known 账本未写字节不比较且 mask 为 0。
- 完成义务：每个用例结束调用 `env.finish(observe_cycles=1)` 并断言 `completed=True`、`outstanding=0`；当前全量 `results/20261226T060440Z-39ec0570` 的 45 个节点全部 PASS 并满足，其中新增 `tests/test_native_coverage_sweep.py` 的 2 个原生覆盖定向节点经独立输入历史模型逐拍比较并通过。
- 原生覆盖补测（本阶段）：新增 `test_native_coverage_write_all_rows_lanes_ports`（两端口全 16 行×4 lane×16 字节、0->全1->0 载荷、wvec=0xFFFF/mask=0xFFFF）与 `test_native_coverage_wline_flush_sweep`（零 payload wline 广播、全行 flush、以及 valid=0/vwordOffset=44'hFFFFFFFFF 的 active 无效写请求）。当前全量原生计数 line 8905/8907=99.98%、branch 2115/2116=99.95%、toggle 35342/35342=100.00%；与基线 `results/20261226T054715Z-9e30ab80` 逐点核对新增命中 line 1268、branch 24、toggle 1634，回零 0。剩余 2 行（`SbufferData_top.sv:4149-4150` 测试平台包装器 DPI finish）与 1 分支（`SbufferData.sv:21319` 生成 RTL initial 块时间 0 分支）以独立依据登记为 justified，无必验 gap。

## 仍未验证的范围

- S-WLINE-NONZERO / M-WLINE-NONZERO、S-LANE-ALIAS / M-LANE-HIGH-ALIAS、S-DUAL-PORT-OVERLAP / M-DUAL-OVERLAP、S-RESET-INFLIGHT / M-RESET-INFLIGHT-CANCEL 共 4 个 deferred/gap 场景保持未证明，不计入已测。
- 全部 15 条 FC 依据仍为 `inferred`，缺设计 owner 签核的独立 SbufferData 规格。
- 原生覆盖（行/分支/翻转）审阅已按当前全量 `results/20261226T060440Z-39ec0570` 逐点处置：line/branch/toggle 均已达到配置阈值（99%/99%/90%），仅保留 3 个有独立依据的 justified 工具/包装器边界点，无未审零点与必验 gap；该结论仅覆盖本次构建与输入，不替代 deferred 功能场景验证，也不代表硬件验收通过。
