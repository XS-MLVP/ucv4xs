
# DummyDPICWrapper_LrScEvent stage_evidence

```yaml
kind: stage_evidence
dut: "DummyDPICWrapper_LrScEvent"
reviews:
  line_coverage:
    run: results/20261226T051627Z-0df7b77c
    source: ut_project/docs/spec/design/DummyDPICWrapper_LrScEvent.md
    observation: 已核对当前签名全量 results/20261226T051627Z-0df7b77c 的原生计数与两个行零点：均位于构建工具生成的仿真顶层 ut_project/dut/DummyDPICWrapper_LrScEvent/DummyDPICWrapper_LrScEvent_top.sv
      第33-34行的导出 finish_L2kKZYx22OY/$finish 仿真结束钩子，不属于受验 DUT 功能 RTL，也无场景合同要求调用。
    next_action: 保留上述不适用依据；若后续更换构建顶层生成方式或新增需要调用结束钩子的场景，重新复核该零点。
    uncovered:
    - metric: line
      build: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b
      source: /home/piyan/XS/workspace/output/task-000050/workspace/ut_project/dut/DummyDPICWrapper_LrScEvent/DummyDPICWrapper_LrScEvent_top.sv
      line: 33
      status: justified
      reason: 第33-34行是 Toffee/Verilator 构建自动生成的顶层 harness 的导出 DPI-C finish_L2kKZYx22OY 函数与 $finish 调用，仅用于仿真器结束钩子，不属于受验 DUT 功能
        RTL（设计规格第1节只把 DummyDPICWrapper_LrScEvent.sv、DiffExtLrScEvent.v、DPIC.scala 列为设计来源），也没有场景合同要求调用结束钩子；本次全部 40 个用例经 Python
        env API 正常结束，不调用该仿真结束钩子。
    - metric: line
      build: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b
      source: /home/piyan/XS/workspace/output/task-000050/workspace/ut_project/dut/DummyDPICWrapper_LrScEvent/DummyDPICWrapper_LrScEvent_top.sv
      line: 34
      status: justified
      reason: 第33-34行是 Toffee/Verilator 构建自动生成的顶层 harness 的导出 DPI-C finish_L2kKZYx22OY 函数与 $finish 调用，仅用于仿真器结束钩子，不属于受验 DUT 功能
        RTL（设计规格第1节只把 DummyDPICWrapper_LrScEvent.sv、DiffExtLrScEvent.v、DPIC.scala 列为设计来源），也没有场景合同要求调用结束钩子；本次全部 40 个用例经 Python
        env API 正常结束，不调用该仿真结束钩子。
  refine_tests:
    run: results/20261226T051627Z-0df7b77c
    source: ut_project/docs/spec/verification/DummyDPICWrapper_LrScEvent.md#8-基础事务-api-合同与最小合法事务判据阶段-9
    observation: 当前签名全量 results/20261226T051627Z-0df7b77c（full_selection=true，requested_seed=472562，40 PASS / 0 FAIL / 0 ERROR
      / 0 UNCERTAIN）已逐场景复核断言与完成义务： S-LRSC-CALL-ON(test_api_call_on_observable_sequence) 驱动 [1,0]，断言 issued/accepted/response=None/settled、6
      引脚 RISING_STABLE 快照逐项等于驱动历史、独立使能 [1,0] 与 finish 2/2/2 守恒； S-LRSC-CALL-CONTINUOUS(test_api_call_continuous_observable_sequence)
      断言 4 使能沿参数位型逐沿一致与撤回沿 [1,1,1,1,0]，5 沿结清； S-LRSC-NO-CALL(test_api_no_call_observable_sequence) 断言 [1,0,1,0,1] 成对控制（io_valid=0
      与 reset=1 禁止沿分类、对照沿使能=1），finish 5/5/5； S-LRSC-PAYLOAD(test_api_payload_observable_sequence) 断言 success 0/1 × coreid 0x00/0x01/0x7F/0x80/0xFF
      共 10 沿原始位型匹配且 0x80/0xFF 不作符号扩展； S-LRSC-RESET-GATE(test_api_reset_gate_observable_sequence) 断言 reset 0/1/0 序列 [1,0,1]、参数
      0x11/0x22/0x33 与 reset_level 恢复 0； S-LRSC-VALID-IGNORED(test_api_valid_field_characterization_sequence) 断言 io_bits_valid
      0/1 同参数两沿均使能且参数一致，仅 characterization（Q3 仍 open）； API-LEGAL-REJECT(test_api_rejects_illegal_requests_before_issue) 断言非法字段/越域在发射前拒绝、history
      为空、finish 0/0/0，随后合法 exchange 1/1/1。 功能覆盖：修复 ut_project/coverage.py 的 Toffee 2.4.1 API 错误（移除非法 capture 参数、改用 group.sample(mapping)、修正实例命名）并在
      ut_project/env/__init__.py 的交换检查路径注册 register_capture 与 sample_edge；全量 functional_groups=5，call_on/no_call/reset_gate/payload/valid_field
      五组 coverage=100% 且 goal_met=true，全部 bin 由真实 monitor 快照与独立引脚/使能比较命中；coverage.py 与 tests/test_coverage_selftest.py 自检 2
      项 PASS（总计 33 selftest）。macro_branch/macro_config 保留 goal=100 但按 Q1 延迟不实例化/不采样；所有 bin 明确仅代表输入引脚与候选 enable 判据的可观察域比较，不声称观察到
      DPI 调用回执。 仍未验证：DPI 调用次数/时刻/io_success/io_coreid 实参回执与零调用观察（Q1/Q2/Q5/Q6，当前 rtl_defines=[] 未编入 DIFFTEST 分支、无测试侧 DPI-C 桩，env.dpi_observation_available=False）；S-LRSC-MACRO-CONFIG/MACRO-BRANCH
      deferred（Q1 目标宏配置与权威 DifftestMacros.svh 缺失）；io_bits_valid 语义（Q3）、reset 同步异步与状态清除约定（Q4）、消费者 reference 副作用与父级 control.enable
      为 out-of-domain；全部 expected 保持 inferred，整体交付仍为 INCOMPLETE，不宣称硬件通过。 来源：ut_project/docs/spec/verification/DummyDPICWrapper_LrScEvent.md#8-基础事务-api-合同与最小合法事务判据阶段-9、ut_project/docs/spec/design/DummyDPICWrapper_LrScEvent.md#5-候选行为要求与端口核对、ut_project/coverage.py、ut_project/env/__init__.py、ut_project/tests/test_basic_api_functional.py、ut_project/tests/test_coverage_selftest.py。
    next_action: 保持当前可观察域功能覆盖 100% 与逐场景断言；取得 Q1 目标宏配置及权威 DifftestMacros.svh 后重建启用 DIFFTEST 的原生构建并接入测试侧 DPI-C 桩，再按原场景 completion
      复验 DPI 调用/参数/时刻与 macro_branch/macro_config 组。
  random:
    run: results/20261226T051627Z-0df7b77c
    source: ut_project/docs/spec/verification/DummyDPICWrapper_LrScEvent.md
    observation: 已核对当前签名全量 results/20261226T051627Z-0df7b77c（full_selection=true，requested_seed=472562，40 PASS/0 FAIL）与验证规格
      §3/§4/§6：6 个 active 场景的受验域是单拍组合门控 enable=io_valid & ~reset 与 io_bits_success/io_bits_coreid 位型透传，端口输入取值有限且 DUT 无内部状态或历史累积，当前构建
      rtl_defines=[] 未编入 DIFFTEST 分支且无输出端口/DPI 观察路径，定向用例已按等价类覆盖边界与关键交叉，约束随机不增加可区分的输入、历史或组合空间；2 个 deferred 场景仅涉构建配置且受 Q1 外部输入阻塞；2
      个 out-of-domain 场景在本层无观察路径，随机不能补造独立预期或观察路径。
    next_action: 保持全部 10 个已声明场景的 not-applicable 结论与现有定向用例；若后续确认 Q1 目标宏配置并接入测试侧 DPI-C 桩使 DPI 调用次数/实参可观察，或补齐 Q2/Q3/Q4/Q5 独立合同改变观察域后，再按新观察域重新评估随机策略。
    strategies:
    - scenario: S-LRSC-CALL-ON
      status: not-applicable
      reason: 合法输入为单拍有限域（reset/io_valid/io_bits_valid/io_bits_success 各 2 值、coreid 8 位），定向用例已覆盖使能上升沿与撤回对照沿 enable=[1,0]；DUT
        无内部状态且当前构建无输出端口/DPI 观察路径，随机化 coreid 等字段不会增加可区分的输入、历史或组合类。
    - scenario: S-LRSC-CALL-CONTINUOUS
      status: not-applicable
      reason: spec §3 已用连续 4 个使能沿加第 5 沿撤回的定向序列覆盖连续调用与撤回模式；DUT 为无状态组合门控，每沿独立判定，任意长度随机序列不产生新的历史或状态等价类，随机不增加定向对账已覆盖的判别能力。
    - scenario: S-LRSC-NO-CALL
      status: not-applicable
      reason: 两个禁止来源仅为 io_valid=0 与 reset=1 两个布尔门控条件，定向用例已用 [1,0,1,0,1] 成对控制同时覆盖使能对照沿与两类禁止沿；输入组合有限且无历史状态，随机化不能产生新的门控等价类或增强对照判别力。
    - scenario: S-LRSC-PAYLOAD
      status: not-applicable
      reason: success∈{0,1} 与 coreid 的 5 个边界值（0x00/0x01/0x7F/0x80/0xFF）已覆盖全部位端点与符号位边界；8 位 coreid 为有限小空间且本构建仅能检查输入引脚快照与候选位型透传，随机中间值不增加边界/类型判别类，DPI
        实参在当前构建不可观察，随机无法替代独立合同与 DPI 桩。
    - scenario: S-LRSC-RESET-GATE
      status: not-applicable
      reason: reset 只有 0/1 两个取值，定向序列 [1,0,1] 已同时覆盖 0→1 与 1→0 两侧及前后对照沿；源码核对 reset 仅参与组合 enable 且 DUT 无内部状态/异步复位义务，随机翻转 reset
        不增加行为等价类。
    - scenario: S-LRSC-VALID-IGNORED
      status: not-applicable
      reason: io_bits_valid 只有 0/1 两个取值，定向用例已用相同参数覆盖两沿；该场景仅作 characterization 且 Q3 的 valid 语义仍待独立确认，随机化既不增加取值空间，也不能弥补缺失的独立规范。
    - scenario: S-LRSC-MACRO-CONFIG
      status: not-applicable
      reason: 该场景是构建前收集目标宏配置与 DifftestMacros.svh 受控来源的配置记录义务，不驱动 DUT 端口；随机测试不适用且受 Q1 外部输入阻塞，需用户/设计负责人提供配置与头文件。
    - scenario: S-LRSC-MACRO-BRANCH
      status: not-applicable
      reason: 需先在非目标宏组合下分别原生构建，且该前提受 Q1 未确认的头文件与构建配方阻塞；构建后施加的是与 CALL-ON 相同的单拍固定合法激励并观察整窗零调用，无参数/序列随机价值。
    - scenario: S-LRSC-PARENT-CTRLEN
      status: not-applicable
      reason: control.enable 属父级实例与绑定合同，本 DUT 无对应端口、本层无激励与观察路径（out-of-domain）；随机测试无法在本层构造或证明父级行为。
    - scenario: S-LRSC-CONSUMER-EFFECT
      status: not-applicable
      reason: 消费者 reference 状态副作用未提供 C/C++ 实现且不在本层观察域（out-of-domain）；本层只能观察桩调用参数，随机化输入不能创建消费者状态观察路径或独立预期。
  review:
    run: results/20261226T051627Z-0df7b77c
    source: ut_project/docs/spec/verification/DummyDPICWrapper_LrScEvent.md#6-退出与残余
    observation: 已对当前工件依次执行 UTProject(action="audit", phase="groups"/"checkpoints"/"refine"/"random")，四项均 ok；document_mode=derive 且 documents={}，无输入文档，逐行 line_map 按 guide_doc/ut_stages.md 跳过。当前签名全量为 results/20261226T051627Z-0df7b77c（full_selection=true，requested_seed=472562，manifest committed，40 PASS / 0 FAIL / 0 ERROR / 0 UNCERTAIN，functional_groups=5，coverage_complete=true，signature=e6586845418b3a58e908aa1e5e159c994154c86e5f1337ad9266361e3b761cf4）；既有 refine_tests、line_coverage、random 复核条目均绑定同一 run 且源码/构建未变化，按证据维护规则继续复用，不重跑。需求与场景对账：设计规格 R-LRSC-001..007 全部归入 5 个 behavior_groups 并逐一对应 7 个 checkpoints；验证规格 10 个声明场景中 6 个 active（S-LRSC-CALL-ON、CALL-CONTINUOUS、NO-CALL、PAYLOAD、RESET-GATE、VALID-IGNORED）已真实执行并按输入引脚快照与独立候选使能 enable=io_valid & ~reset 逐沿比较及结清，2 个 deferred（S-LRSC-MACRO-CONFIG、MACRO-BRANCH，Q1 目标宏配置与权威 DifftestMacros.svh 缺失）保持未执行，2 个 out-of-domain（S-LRSC-PARENT-CTRLEN、S-LRSC-CONSUMER-EFFECT）由父级/difftest 运行库承接；API-LEGAL-REJECT 覆盖发射前非法准入负对照，33 项 selftest 均 PASS。静态候选复核：S-LRSC-VALID-1、COREID-TYPE-1、MACRO-1 保持 unconfirmed，S-LRSC-VALID-2、CTRLEN-1 为 out-of-domain，当前无动态可区分证据与 rtl 失败节点，不生成 Bug。功能覆盖复核：当前全量 functional-coverage.json 顶层 coverage=100.0、covered=true，5 个活动组 lrscevent.call_on/no_call/reset_gate/payload/valid_field 均 coverage=100、goal_met=true、covered=true、collection_complete=true、无 illegal hits；macro_branch/macro_config 因 Q1 延迟未实例化/未采样（goal=100 保留）；各 bin 只代表输入引脚与候选 enable 判据的可观察域，不证明观察到 DPI 调用回执。原生覆盖复核：CoverageInfo 当前 run line found=5/hit=3（原始60%，eligible 3 + justified 2，effective_coverage=100，threshold 99 met），toggle found=38/hit=38（100%，threshold 90 met），branch not_collected；review state=complete、unreviewed_total=0、gaps_total=0；两个行零点为构建顶层生成 harness 第33-34行仿真结束钩子，已按非受验 DUT 功能 RTL 依据登记 justified。真实缺口与汇总无冲突：manifest 40 PASS 与功能覆盖 5 组达标均按当前签名原件核对，但全部 expected 依据仍为 inferred（无独立输入文档，Q1 宏配置与头文件、Q2 bundle 定义、Q3 io_bits_valid 语义、Q4 独立需求与复位约定、Q5 byte/uint8_t 边界、Q6 采样竞争、Q8 父级 control.enable 未确认），当前 rtl_defines=[] 构建未编入 DIFFTEST 分支且无测试侧 DPI-C 桩（env.dpi_observation_available=False），DPI 调用次数/时刻/实参与零调用观察不可得，S-LRSC-VALID-IGNORED 仅为 characterization；因此整体交付保持 INCOMPLETE，不宣称硬件通过，残余不因审阅登记而关闭。
    next_action: 保持当前可观察域 40 用例与 5 组功能覆盖 100% 的签名全量证据；请用户/设计负责人提供 Q1 目标宏配置与权威 DifftestMacros.svh、Q2 LrScEvent/v_difftest_LrScEvent 合同及 Q3/Q4/Q5/Q8 独立依据后，按既有配方重建启用 DIFFTEST 的原生构建并接入被动 DPI-C 桩，再按原场景 completion 复验 DPI 调用次数/时刻/参数与零调用观察，并执行 S-LRSC-MACRO-CONFIG/MACRO-BRANCH 的成对构建；在此之前保留 inferred/open 与 INCOMPLETE 披露。
```
