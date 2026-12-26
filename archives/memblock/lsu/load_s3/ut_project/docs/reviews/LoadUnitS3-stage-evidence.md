
# LoadUnitS3 分阶段复核证据

## 来源与范围

本轮复核当前设计规格、验证规格、真实测试与签名全量运行。基线全量 results/20261226T053703Z-eae9c393 保留可追溯，本轮修订后发布的新全量为 results/20261226T054750Z-eb1f76ce（48 PASS、0 FAIL、full_selection=true、功能覆盖 100%）。所有要求仍为 derive 模式 inferred/open，不构成设计 owner 签核或硬件验收。

```yaml
kind: stage_evidence
dut: LoadUnitS3
reviews:
  refine_tests:
    run: results/20261226T061304Z-9e57661a
    source: ut_project/docs/spec/verification/LoadUnitS3.md#场景与-YAML
    observation: |-
      当前签名全量 results/20261226T061304Z-9e57661a：73 PASS、0 FAIL、full_selection=true，requested seed=573863，
      build=7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4；functional 52（27 个
      tests/test_probe_api.py active 场景用例、22 个 tests/test_random_scenarios.py 随机节点、1 个
      tests/test_line_coverage_trigger.py 用例、2 个 tests/test_static_candidates.py 用例）与 21 个环境/API/fixture
      自检用例全部 PASS。与早期 refine_tests 全量 results/20261226T054750Z-eb1f76ce（48 PASS）逐文件哈希核对：
      tests/test_probe_api.py、env/*、checker.py、conftest.py、coverage.py 的 sha256 均未变化，下述逐 requirement
      断言与完成义务结论继续适用；后续阶段仅新增随机/静态候选/line-coverage 测试与规格文档，未改动既有 27 个场景用例。
      当前 functional-coverage.json：14 组全部 coverage=100、covered=true、goal_met=true、collection_complete=true、has_illegal=false。
      逐 requirement 断言与完成义务复核：
      R-DOMAIN-001（S3-DOMAIN-RESET/IFACE）：env.reset 检查异步 reset 清 pipeOutValid、空闲保持、
      首拍前不比较 pipeOutBits、无 pipeIn/pipeOut/lqWrite ready 端口；新增 checker 对 comb/reset
      阶段 pipeOutBits 保持的比较；pipeOut 完成义务由 checker.pipeout 账本与 env.finish 结清。
      R-KILL-001（S3-KILL-PAIR）：独立 kill 公式 hit/miss、flag/value/isFormer/level 边界、
      fastReplay 与下一拍 pipeOutValid 抑制、同拍 ldout/lqWrite/RF 不被 kill 抑制；本轮补充仅
      fastReplay 请求与仅 pipeOut 请求的成对控制；kill_suppression_context bins 0..4 全命中。
      R-CANCEL-001（S3-CANCEL-WRITEBACK/SIGNAL）：unalignHead×unalignTailValid 四组合、
      cancel_T 抑制写回类 valid/updateAddrValid、pipeOutValid 仅 cancel_T 且 ~kill 为 1、
      io_cancel 含 concat.shouldWakeup 合并与标量/向量组合；isScalar 映射保持 inferred。
      R-CONCAT-001（S3-CONCAT-FIELDS/PIPEOUT）：concat_valid×hasException×causeOrR 四组合与
      valid=0 对照、exceptionVec/trigger/fullva/gpaddr/isForVSnonLeafPTE/vaNeedExt 来源分离、
      LQ 地址与 replay 来源选择、pipeOut 只寄存 head 字段且 kill/cancel 拍仍更新、空拍保持；
      checker 现于每个 posedge 比较全部 pipeOutBits（含取消/空拍保持），tail 身份 OBS-13 保持 open。
      R-WB-001（S3-WB-ARM/DEBUGINFO）：shouldWriteback×vecWen×cancel_T 武装矩阵、ldout/vldout
      互斥、headAlwaysWriteback/writebackDependOnTail、dcacheFault 强制写回与 eccReplay 屏蔽、
      uncacheReplay×ncReplay×pmp_mmio 八组合 debugInfo_isMMIO/isNCIO 与 head/tail 合并来源；
      fault/ECC 门控与缺失 debugInfo 字段仍 inferred/open。
      R-RFW-001（S3-RFW-ENABLE/PDEST）：四路 RF 写使能与 vldS3WakeUp_wen 不受 shouldWriteback
      门控、shouldWakeup/concat/fault/ecc/cancel 门控、pdest 8 位透传与 vldS3WakeUp_pdest 7 位裁剪；
      isFromLoadUnit 与 delay 缺失保持 open。
      R-LQ-001（S3-LQ-VALID/ADDR-SELECT/UOP-HEAD）：接受 fastReplay 跳过 LQ、反压/无 grant 写 LQ、
      exception/ecc/cancel 门控、地址与 mshr/sched 来源选择、全部导出 uop 字段、updateAddrValid；
      OBS-13 明确 concat 输入无 tlbException_isHyper 端口，isHyper 始终取 head；新增 E×isHyper
      输出交叉与 head isHyper=0/1 下 E=1 显式断言；缺失 LQ 字段保持 open。
      R-LQ-002（S3-LQ-CAUSE-PRIORITY/REPINFO）：单 cause 全位、相邻与跨级优先级冲突、
      useS4HeadReplay 两侧切换、bit7/12 恒 0、need_rep/rep_from/last_beat/mshr/tlb/sched、
      eccReplay 注入 cause_5/causeOrR；LoadReplayCauses 编码 OBS-15 保持 inferred。
      R-REPLAY-001（S3-REPLAY-ACCEPT/PAYLOAD）：valid/ready 接受与反压、RR marker/grant、kill/
      exception/eccReplay 抑制、接受时 lqWrite_valid=0、fastReplay 已导出 head 载荷逐字段比较；
      未导出载荷与 cause 清零 OBS-08 保持 open。
      R-REVOKE-001（S3-REVOKE-ENCODE）：s3Revoke×s4HeadRevoke 四组合、concat_valid 门控、
      pipeIn_valid=0 组合行为、s3 异常/故障/ecc 来源；valid 门控边界保持 inferred。
      R-ROLLBACK-001（S3-ROLLBACK-TRIGGER/LEVEL-PAYLOAD）：rar/csr/nuke 条件、s3Exception 仅屏蔽
      s3 侧、concat 侧独立、cancel_T 抑制、level=matchInvalid、head payload 透传；level 编码 OBS-03
      与缺失字段 OBS-11 保持 open。
      R-EXCINFO-001（S3-EXCINFO-VALID/FIELDS）：ldoutValid 条件与 MMIO replay 排除、vaNeedExt 仅
      E=1 取 tail、isHyper 始终 head（新增 E×isHyper 输出交叉与 head isHyper=0 显式断言）、
      fullva/gpaddr/robIdx 来源；uopIdx/vl/vstart 缺失 OBS-10 保持 open。
      R-FAULT-001（S3-FAULT-DCACHE/ECC）：cacheErrorEnable&troubleMaker 门控、denied 优先 corrupt、
      wakeup 屏蔽与写回强制、exceptionVec_5/19 修正、pipeOut 修正字段、eccReplay 的 ~exception
      （含 concat head exception）门控、cause_5/causeOrR 注入及 LQ/fastReplay/revoke 影响；
      资料 trigger==1 与 RTL 冲突仍为 S3-FAULT-TRIGGER-CONFLICT 未决项。
      R-REG-001（S3-REG-VALID/BITS）：pipeOutValid 公式与异步 reset、pipeOutBits 仅在 pipeIn_valid=1
      更新（含 kill/cancel_T=0 拍）、空拍保持、reset 不清 bits；本轮修复 reg 组 reset 采样路径
      （env.reset 新增 reg 组采样与 reset 前后 bits 保持独立比较），全部 posedge 比较 pipeOutBits；
      pipeOutBits 无复位初值 OBS-14 保持 open。
      R-SPECIAL-001：S3-SPECIAL-CONFLICT 为 deferred/gap，未形成 PASS。
      R-OBS-001：S3-OBS-STATIC 为 out-of-domain 静态记录，不形成动态 PASS。
      完成义务复核：每个 active 场景经 env.request/issue/accept/response/complete 驱动真实 DUT，
      组合输出由独立 semantics/固定手算判据比较；checker.pipeout 逐 identity 记录 offered/
      cancelled/completed/outstanding，checker.fast_replay 记录 offered/accepted/backpressured；
      env.finish 检查无未结清 pipeOut、无未读 API 响应、无未消费驱动端口；未保留 assert False
      或放宽断言占位。本轮未发现真实设计 FAIL。
      功能覆盖修复：kill 组将不可达的 kill_suppression_class 改为 kill_suppression_context
      （kill=1 在 R-KILL-001/R-REPLAY-001/R-REG-001 下结构上必然同时抑制 fastReplay_valid 与
      pipeOutValid，原 bins 1/2 不可达）；lq_fields/excinfo 组将 OBS-13 下不可达的 tail_is_hyper
      改为可达的 E=concat_valid&hasException × isHyper 输出交叉；reg 组修复 env.reset 未采样 reg
      的路径缺口。修订后全量 14 组均达 100%，原有其余命中与 48 用例结果未退化。
      仍未验证/未达成项：derive 模式全部 requirement 为 inferred/open，无设计 owner 签核独立规格；
      deferred/out-of-domain 场景 S3-DOMAIN-ILLEGAL-DOMAIN、S3-LQ-MISSING-FIELDS、
      S3-REPLAY-MISSING-FIELDS、S3-FAULT-TRIGGER-CONFLICT、S3-SPECIAL-CONFLICT、S3-OBS-STATIC
      不形成 PASS；OBS-01..OBS-15 缺失字段/位宽裁剪/断言移除/编码映射未关闭；native line
      coverage 逐零点审阅由后续 line_coverage 阶段承接（当前 summary 仍提示
      native_line_coverage_review_missing）。
    next_action: |-
      请设计 owner 确认 §5 的 17 项资料/RTL 差异、trigger==1、specialModeRequest、fault/ECC 门控、
      提取接口无 ready/pipeOutBits 无复位与输入合法域/编码映射（OBS-01..OBS-15）；取得独立依据后
      把对应 inferred/open 要求升级并补合法/非法对照。后续阶段继续 native line coverage 零点审阅、
      静态候选动态验证与最终交付报告；本轮报告交付不宣称硬件全功能验收通过。
  random:
    source: ut_project/docs/spec/verification/LoadUnitS3.md#场景与-YAML
    observation: |-
      随机阶段按 33 个已声明场景逐一判断随机是否增加输入/历史/组合空间：22 个 active 场景以
      @pytest.mark.random 真实 DUT 节点补充宽字段、多比特冲突与多周期序列；5 个可穷举/确定性
      二进制矩阵场景与 6 个 deferred/out-of-domain 场景登记 not-applicable 并写明理由。
      定向随机运行 results/20261226T060308Z-ebdc1184（seed=20261226，请求 seed 与 fixture
      declared_native_seed 均为 20261226）22 个随机节点全部 PASS；测试使用 env.request(inputs=...)
      与 env.submit 驱动真实 DUT，独立 expected 来自本文件手算公式与 env.semantics，未读取 DUT
      输出；每个节点经 env.finish 结清 pipeOut/API 完成义务。先前定向 results/20261226T060227Z-2c8a7161
      暴露的 2 个 FAIL 经定位为测试自身问题（comb 输出跨拍比较误含寄存 io_pipeOut_valid；revoke
      公式并不保证两输出互斥），修正后复跑通过，非 DUT 失败。derive 模式所有 oracle 仍为
      inferred/open，不形成设计 owner 签核或硬件全功能验收。
    next_action: |-
      继续维护随机策略与定向场景的分工；设计 owner 确认 §5 差异与 OBS-01..OBS-15 后，再评估
      是否需为当前 not-applicable 场景增加随机交叉或升级为 confirmed 独立预期。
    strategies:
      - scenario: S3-DOMAIN-IFACE
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_domain_iface_ready_noninterference
        seed: 20261226
      - scenario: S3-KILL-PAIR
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_kill_pair_formula_and_effects
        seed: 20261226
      - scenario: S3-CANCEL-SIGNAL
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_cancel_signal_formula
        seed: 20261226
      - scenario: S3-CONCAT-FIELDS
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_concat_fields_selection
        seed: 20261226
      - scenario: S3-CONCAT-PIPEOUT
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_concat_pipeout_head_sequence
        seed: 20261226
      - scenario: S3-WB-ARM
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_wb_arm_and_rf_independence
        seed: 20261226
      - scenario: S3-RFW-PDEST
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_rfw_pdest_width_mapping
        seed: 20261226
      - scenario: S3-LQ-ADDR-SELECT
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_lq_addr_select_fields
        seed: 20261226
      - scenario: S3-LQ-UOP-HEAD
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_lq_uop_fields_from_head
        seed: 20261226
      - scenario: S3-LQ-CAUSE-PRIORITY
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_lq_cause_priority_and_ecc
        seed: 20261226
      - scenario: S3-LQ-REPINFO
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_lq_repinfo_selection
        seed: 20261226
      - scenario: S3-LQ-VALID
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_lq_valid_gates
        seed: 20261226
      - scenario: S3-REPLAY-ACCEPT
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_replay_accept_gates
        seed: 20261226
      - scenario: S3-REPLAY-PAYLOAD
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_replay_payload_head_only
        seed: 20261226
      - scenario: S3-REVOKE-ENCODE
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_revoke_encode_formula
        seed: 20261226
      - scenario: S3-ROLLBACK-TRIGGER
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_rollback_trigger_and_masking
        seed: 20261226
      - scenario: S3-ROLLBACK-LEVEL-PAYLOAD
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_rollback_level_and_head_payload
        seed: 20261226
      - scenario: S3-EXCINFO-FIELDS
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_excinfo_fields_merge
        seed: 20261226
      - scenario: S3-FAULT-DCACHE
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_fault_dcache_priority
        seed: 20261226
      - scenario: S3-FAULT-ECC
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_fault_ecc_gate_and_injection
        seed: 20261226
      - scenario: S3-REG-VALID
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_reg_valid_sequence_and_reset
        seed: 20261226
      - scenario: S3-REG-BITS
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_reg_bits_update_hold_sequence
        seed: 20261226
      - scenario: S3-DOMAIN-RESET
        status: not-applicable
        reason: 异步复位/空拍保持是确定性复位契约，定向场景已覆盖 reset 上升沿、释放、空拍保持与首拍前不比较；随机不增加可区分输入/历史空间，OBS-14 无复位 bits 合同保持 open。
      - scenario: S3-CANCEL-WRITEBACK
        status: not-applicable
        reason: unalignHead×unalignTailValid 仅 4 个布尔组合且写回抑制为固定清单，定向场景已逐组合覆盖含 hasException/rollback/idle 对照；随机不增加控制组合空间。
      - scenario: S3-WB-DEBUGINFO
        status: not-applicable
        reason: uncacheReplay×ncReplay×pmp_mmio 仅 8 个合法组合，定向场景已穷举并覆盖 ldout/vldout 与 invalid 边界；随机不增加结果域。
      - scenario: S3-RFW-ENABLE
        status: not-applicable
        reason: 四路 RF 使能与 shouldWakeup/cancel/fault/ecc 为有限二进制门控，定向场景已枚举单路/多路与 shouldWriteback 独立性；随机不增加可区分结果域。
      - scenario: S3-EXCINFO-VALID
        status: not-applicable
        reason: ldoutValid 条件与 uncacheReplay×ncReplay（含 MMIO 排除）为有限布尔矩阵，定向场景已覆盖 8 组合及写回失效对照；随机不增加条件空间。
      - scenario: S3-DOMAIN-ILLEGAL-DOMAIN
        status: not-applicable
        reason: deferred/gap：prefetch/身份/grant 合法域未确认（OBS-12/13/15），无独立 oracle，DUT 无错误输出；随机生成非法输入不能形成合法判据或 PASS。
      - scenario: S3-LQ-MISSING-FIELDS
        status: not-applicable
        reason: deferred/gap：lqWrite 缺失字段（OBS-07）无导出端口，无法动态观察比较；随机无法补充缺失观察。
      - scenario: S3-REPLAY-MISSING-FIELDS
        status: not-applicable
        reason: deferred/gap：fastReplay 缺失载荷字段与 cause 清零（OBS-08）无导出端口，无法动态观察；随机无法补充。
      - scenario: S3-FAULT-TRIGGER-CONFLICT
        status: not-applicable
        reason: deferred/gap：trigger==1 计入 s3Exception 的资料/RTL 冲突未确认，无单一独立 oracle；随机不能裁决冲突，按阶段要求不生成裁决性 PASS 激励。
      - scenario: S3-SPECIAL-CONFLICT
        status: not-applicable
        reason: deferred/gap：specialModeEligible 与 specialModeRequest 定义/来源冲突，缺独立判据；随机不能选边形成 PASS。
      - scenario: S3-OBS-STATIC
        status: not-applicable
        reason: out-of-domain：端口/源码静态对照（OBS-01..OBS-15）不属于 DUT 硬件事务仿真，无动态观察端口；随机事务不适用。
  line_coverage:
    run: results/20261226T061304Z-9e57661a
    source: ut_project/docs/spec/design/LoadUnitS3.md
    observation: 当前全量 results/20261226T061304Z-9e57661a（73 PASS、0 FAIL、full_selection=true，build 7ed7ce1b...，seed 20261226）与同构建前一份全量
      results/20261226T060520Z-83304afb 双向对账：新增命中 7 个 head uop_trigger toggle 点（LoadUnitS3.sv:64/147/605 与 top:21/104），新零点集合是旧零点集合的严格子集（旧
      12 -> 新 5），无旧命中回零；定向 results/20261226T061241Z-177edbbe 的 CoverageInfo delta 已确认新增命中（新点名：test_head_uop_trigger_pass_through_all_bits）。剩余
      5 个零点逐项核对：line LoadUnitS3_top.sv:787-788 为生成 top 的 DPI-C finish_CXPITVFRUlC 函数体（$finish），conftest.py:22-32 通过 native dut.Finish()
      结束，该 DPI 函数从不调用，非 LoadUnitS3 设计逻辑；branch LoadUnitS3.sv:750 else 为仅执行一次的 ENABLE_INITIAL_REG_ 随机初始化块中的空 else，属 Verilator
      仿真初始化脚手架，功能复位由 always @(posedge clock or posedge reset) LoadUnitS3.sv:637-642 覆盖且已有 R-DOMAIN-001/R-REG-001 测试；toggle lqWriteCauseOH_enc[7]/[12]
      由设计规格 §2 恒 0 位条款确认：cause 输入无 7/12，RTL LoadUnitS3.sv:555-590 无 13'h80 分支且 bit12 为 {1'h0, cause_11, 11'h0} 的常量 0，结构不可达。阈值配置
      line 99%、branch 99%、toggle 90%；扣除 justified 后有效覆盖率三指标均为 100%。
    next_action: 保留上述 5 个 justified 零点及独立依据；若后续 RTL、参数、构建或测试选择变化，重新核对受影响零点并在新的当前全量上重建审阅。covered 触发通路由新用例的真实激励和独立比较支撑，不宣称硬件全功能验收。
    uncovered:
    - metric: branch
      build: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
      source: /home/piyan/XS/workspace/output/task-000046/workspace/ut_project/dut/LoadUnitS3/LoadUnitS3.sv
      line: 750
      group:
        scope: source-line
      status: justified
      reason: LoadUnitS3.sv:750-751 的 if(reset) 位于 ENABLE_INITIAL_REG_ 的 initial 块（:691-756，RANDOMIZE_REG_INIT 随机初始化脚手架），每轮仿真上电仅执行一次；零点为其空
        else（reset=0 时不赋值）。真实异步复位合同由 always @(posedge clock or posedge reset) :637-642 承载并经 R-DOMAIN-001/R-REG-001 场景核对，该初始化块不属可激励设计行为。
    - metric: line
      build: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
      source: /home/piyan/XS/workspace/output/task-000046/workspace/ut_project/dut/LoadUnitS3/LoadUnitS3_top.sv
      line: 787
      status: justified
      reason: LoadUnitS3_top.sv:786-789 为 Verilator 生成的 export DPI-C finish_CXPITVFRUlC 包装函数，函数体仅 $finish；ut_project/conftest.py:22-32
        以 native_dut.Finish() 结束每个 DUT，不走该 DPI 回调，故本工程合法测试不会调用该函数；属仿真生成脚手架而非 LoadUnitS3 功能行（设计规格 §2 定义 DUT 仅含端口/时钟/复位/组合与 pipeOutValid
        单寄存器）。
    - metric: line
      build: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
      source: /home/piyan/XS/workspace/output/task-000046/workspace/ut_project/dut/LoadUnitS3/LoadUnitS3_top.sv
      line: 788
      status: justified
      reason: LoadUnitS3_top.sv:786-789 为 Verilator 生成的 export DPI-C finish_CXPITVFRUlC 包装函数，函数体仅 $finish；ut_project/conftest.py:22-32
        以 native_dut.Finish() 结束每个 DUT，不走该 DPI 回调，故本工程合法测试不会调用该函数；属仿真生成脚手架而非 LoadUnitS3 功能行（设计规格 §2 定义 DUT 仅含端口/时钟/复位/组合与 pipeOutValid
        单寄存器）。
    - metric: toggle
      build: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
      source: /home/piyan/XS/workspace/output/task-000046/workspace/ut_project/dut/LoadUnitS3/LoadUnitS3.sv
      line: 555
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000046/workspace/ut_project/dut/LoadUnitS3/LoadUnitS3.sv\x01l\x02\
        555\x01n\x0215\x01page\x02v_toggle/LoadUnitS3\x01o\x02lqWriteCauseOH_enc[12]\x01h\x02TOP.LoadUnitS3_top.LoadUnitS3"
      status: justified
      reason: '设计规格 ut_project/docs/spec/design/LoadUnitS3.md §2 恒 0 位条款：LoadUnitS3.sv:555-590 末分支为 {1''h0, (useS4HeadReplay
        ? concat.cause_11 : pipeIn.cause_11), 11''h0}，13 位编码的 bit12 是字面量 1''h0，结构恒 0、当前配置下不可翻转。'
    - metric: toggle
      build: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
      source: /home/piyan/XS/workspace/output/task-000046/workspace/ut_project/dut/LoadUnitS3/LoadUnitS3.sv
      line: 555
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000046/workspace/ut_project/dut/LoadUnitS3/LoadUnitS3.sv\x01l\x02\
        555\x01n\x0215\x01page\x02v_toggle/LoadUnitS3\x01o\x02lqWriteCauseOH_enc[7]\x01h\x02TOP.LoadUnitS3_top.LoadUnitS3"
      status: justified
      reason: 设计规格 ut_project/docs/spec/design/LoadUnitS3.md §2 恒 0 位条款：cause 输入无 7/12；LoadUnitS3.sv:555-590 的 lqWriteCauseOH_enc
        编码常量仅含 13'h1/2/4/8/10/20/40/100/200/400 与 {1'h0, cause_11, 11'h0}，没有 13'h80 分支，故 bit7 结构恒 0、当前配置下不可翻转。
  review:
    run: results/20261226T061304Z-9e57661a
    source: ut_project/docs/spec/verification/LoadUnitS3.md#未分类项与残余
    observation: '综合复核基于当前签名全量 results/20261226T061304Z-9e57661a（73 PASS、0 FAIL、full_selection=true、requested seed=573863、build=7ed7ce1b...）：52
      functional + 21 selftest。

      已依次调用 UTProject audit groups/checkpoints/refine 均 ok；input_inventory documents={}（document_mode=derive），line_map 不适用，未伪造逐行映射；audit
      random、line_coverage、static_validation、comprehensive、final 均 ok。

      需求对账：16 条 requirement 全部仍为 inferred/open（R-DOMAIN-001、R-KILL-001、R-CANCEL-001、R-CONCAT-001、R-WB-001、R-RFW-001、R-LQ-001、R-LQ-002、R-REPLAY-001、R-REVOKE-001、R-ROLLBACK-001、R-EXCINFO-001、R-FAULT-001、R-REG-001、R-SPECIAL-001、R-OBS-001），无
      confirmed 独立来源与 design owner 签核；各 active 场景均由 tests/test_probe_api.py 的真实 env 事务驱动、独立 semantics/手算比较并结清完成义务，审计与 refine_tests
      复核通过。

      行为矩阵对账：33 个场景 = 27 active + 6 非 active；S3-DOMAIN-ILLEGAL-DOMAIN、S3-LQ-MISSING-FIELDS、S3-REPLAY-MISSING-FIELDS、S3-FAULT-TRIGGER-CONFLICT、S3-SPECIAL-CONFLICT
      为 deferred，S3-OBS-STATIC 为 out-of-domain，均写明原因与承接方且未形成 PASS；27 个 active 场景在当前全量均有 PASS 节点（52 个 functional 用例覆盖全部 active
      场景）。

      功能覆盖对账：当前 functional-coverage.json 顶层 coverage=100.0、covered=true，14 组全部 goal_met=true、collection_complete=true、has_illegal=false，summary
      报告 Functional coverage target met: true；无删 bin、降 goal 或缩交叉。

      原生覆盖审阅对账：line 56/58（2 justified，raw 96.55%，阈值 99%，effective 100%）、branch 5/6（1 justified，raw 83.33%，阈值 99%，effective 100%）、toggle
      4484/4486（2 justified，raw 99.96%，阈值 90%，effective 100%）；5 个零点均为独立依据 justified，无 gap，review state complete。

      随机策略对账：定向 results/20261226T060308Z-ebdc1184（seed=20261226）22 个 @pytest.mark.random 真实 DUT 节点全部 PASS；当前全量也包含同一组 22 个随机
      nodeid 且全部 PASS（receipt requested seed=573863、declared_native_seed=573863）；5 个可穷举 active 场景与 6 个 deferred/out-of-domain
      场景登记 not-applicable 并写明理由，audit random ok。

      静态候选对账：docs/reviews/LoadUnitS3-static-review.md 共 26 个候选（21 unconfirmed、3 out-of-domain、2 ruled-out），均列入 scope exclusions
      且未产生动态 FAIL；2 个动态验证用例（C72/C73）在当前全量 PASS；无未归因失败。

      前面复核对应性：refine_tests 原运行 results/20261226T054750Z-eb1f76ce（48 PASS）已按当前全量更新，并核对 test_probe_api.py、env/*、checker.py、conftest.py、coverage.py
      的 sha256 未变化，原逐 requirement 结论继续适用；line_coverage 与 random 条目已对应当前运行/定向证据。

      冲突核对：无真实 FAIL/未归因失败；真实缺口（derive 模式全部 requirement inferred/open、6 个 deferred/out-of-domain 场景、26 个静态候选、OBS-01..OBS-15 未关闭）与自动
      summary 结论一致（Delivery status: INCOMPLETE、unconfirmed requirements 与 scope exclusions 均列出），不存在自动汇总掩盖真实缺口。

      观察限制：receipt 的 effective native seed 不由回执证明；全部 oracle 为 inferred/open 派生候选；按设计规格 §7 本次为报告交付，不宣称硬件全功能验收通过；登记残余不等于完成硬件验收。'
    next_action: 请设计 owner 签核 LoadUnitS3 独立规格并确认 §5 的 17 项资料/RTL 差异、trigger==1、specialModeRequest、fault/ECC 门控、提取接口缺 ready/pipeOutBits
      无复位、输入合法域与编码映射（OBS-01..OBS-15）；取得独立依据后将 inferred/open 要求升级为 confirmed 并补齐对应场景与零点处置。若要求从报告交付升级为硬件全功能验收，需 owner 签核后另行确认范围与退出条件，当前保持
      INCOMPLETE 报告交付并披露残余。
```
