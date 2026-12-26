
# AMOALU stage_evidence

```yaml
kind: stage_evidence
dut: "AMOALU"
reviews:
  refine_tests:
    run: results/20261225T114632Z-c0a13db6
    source: ut_project/docs/spec/verification/AMOALU.md#场景与行为矩阵
    observation: 对当前签名全量 results/20261225T114632Z-c0a13db6（58/58 PASS，功能覆盖 100%，5 个正式组均 goal_met=true）逐场景复核：S-IFACE-COMBO（tests/test_basic_api.py
      与 tests/test_scenarios.py::test_scenario_iface_combo，重复同输入一致并仅改 rhs/mask/lhs 后按 reference_amoalu 全 64 位比较）、S-MASK-MERGE（9
      命令族×多 mask，8 字节通道均覆盖 from_lhs/from_op 并断言掩码字节与 lhs 不同）、S-ADD-NARROW-P1（8 字节 lane 各含 no_carry/lane_wrap_carry）、S-ADD-NARROW-P2（4
      半字 lane 各含 no_carry/internal_byte_carry/lane_wrap_carry）、S-ADD-WIDE-CARRY（mask[3]=0/1、popcount 4..8、bit31/bit32/bit63
      进位，0xF7 与 0xFF 手算固定答案分别验证进位切断/传播）、S-ADD-ODD（popcount 0/3 推断刻画并记录合法域 open）、S-LOGIC-AND/XOR/OR（边界模式与 mask popcount 0/1/2/3/4/8）、S-CMP-NARROW-P1/P2（4
      cmd×8 字节 lane 与 4 半字 lane，覆盖 </=/> 及 signed/unsigned 符号边界）、S-CMP-WIDE-64（mask[4]=1 且 popcount>=4，64 位符号边界与高位相等低位不同）、S-CMP-WIDE-32（mask[4]=0
      且 mask[2]=0/1，0x4F/0x4B 对照确认 mask[2] 不改变选择）、S-CMP-ODD（popcount 0/3 less=0 推断刻画）、S-CMD-DEFAULT（cmd 0x0..0x7×4 mask 模式及
      lhs_eq/ne_rhs）均使用 env.offer/respond/complete 同拍五端口快照、独立 expected（reference_amoalu 与手算固定答案）及 env.finish 守恒断言，无 assert
      False 占位或未比较字节。覆盖缺口定位为采样字段类型错误：coverage.py derive_coverage_fields 将 default_cmd 赋为字符串 "cmd_%d"，而 default_cmd 点 bin 匹配整数
      0..7，导致原全量 amoalu_default 仅 50%（default_cmd 0/8、default_cmd_x_mask_mode 0/32）；修正为输出整数 io_cmd（非 default 为 -1），新增 coverage
      自检 test_formal_group_default_cmd_sampling_hits_integer_bins_and_cross，全量后 amoalu_default 达 100%。定向复验 results/20261225T114608Z-305e8863
      8/8 PASS 后签发新全量。仍未验证/未确认项：O-CMD-ENC、O-MASK-DOMAIN、O-WIDE-CMP、O-UNMASKED、O-DOC、O-ACCEPTANCE；deferred 场景 S-ADD-NARROW-MISALIGNED、S-CMP-NARROW-NONCONTIG、S-UNMASKED
      及 io_cmd 0x10..0x1F 未纳入正常功能通过计数，expected 仍为 inferred 候选 oracle。
    next_action: 在独立规格/生产者合同与 MemoryOpConstants 确认前保留上述 open/deferred 残余；后续若补充规格或 RTL/测试变更，按影响范围定向复验并重新签发全量。
  random:
    source: ut_project/docs/spec/verification/AMOALU.md#场景与行为矩阵
    observation: 按 verification/AMOALU.md 的 18 个声明场景逐项判定：15 个 active 场景的 64 位操作数与命令×mask×操作数组合空间不可穷举，补齐随机有实际输入空间增益，新增 tests/test_random_scenarios.py
      的 15 个 @pytest.mark.random 真实 DUT 用例；每个用例按场景声明域生成合法宽度输入（排除 deferred 域与 io_cmd 0x10..0x1F），使用固定可复现 seed=485397（runtime_config
      ut_run_seed 为空，沿用任务种子 485397），经 env.offer/respond/complete 与 reference_amoalu 及本地独立语义公式双重全 64 位比较，并由 env.finish() 结清 offered/observed/checked/sampled
      守恒。种子接线已在 conftest.py 修复：读取 --toffee-ut-seed 并经 ut_seed fixture 声明 toffee_ut_seed、在构造 native DUT 前调用 XSeed(ut_seed)。定向执行
      results/20261225T120705Z-20c50aab（15 个精确 nodeid，seed=485397）15/15 PASS；发布当前签名全量 results/20261225T120754Z-1b0e5e64（seed=485397）73/73
      PASS，15 个随机节点均 PASS、roles 含 random、scenario 与声明一致且 declared_native_seed=requested_seed=485397，原 58 个定向/自检用例无退化。3 个 deferred/gap
      场景（S-ADD-NARROW-MISALIGNED、S-CMP-NARROW-NONCONTIG、S-UNMASKED）因合法域未确认或输出不可观察记 not-applicable。随机仅补大空间，不替代既有定向边界/组合与独立 expected；O-CMD-ENC、O-MASK-DOMAIN、O-WIDE-CMP、O-UNMASKED、O-DOC、O-ACCEPTANCE
      仍为 open。
    next_action: 保留 15 个随机用例与 seed=485397 的可复现接线作为补充证据；继续维护既有定向边界与独立 overlap 检查，待独立规格/生产者合同确认 open/deferred 项后再扩展合法域，不将随机 PASS
      当作硬件验收。
    strategies:
    - scenario: S-IFACE-COMBO
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scenario_iface_combo
    - scenario: S-MASK-MERGE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scenario_mask_merge
    - scenario: S-ADD-NARROW-P1
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scenario_add_narrow_p1
    - scenario: S-ADD-NARROW-P2
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scenario_add_narrow_p2
    - scenario: S-ADD-NARROW-MISALIGNED
      status: not-applicable
      reason: deferred/gap：非连续或未对齐 popcount=2 mask 的合法域未确认（O-MASK-DOMAIN），场景保持 deferred，不能以随机采样扩大未确认合法域或作为正常功能通过依据；待生产者合同确认合法
        mask 集合后再决定补测。
    - scenario: S-ADD-WIDE-CARRY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scenario_add_wide_carry
    - scenario: S-ADD-ODD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scenario_add_odd
    - scenario: S-LOGIC-AND
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scenario_logic_and
    - scenario: S-LOGIC-XOR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scenario_logic_xor
    - scenario: S-LOGIC-OR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scenario_logic_or
    - scenario: S-CMP-NARROW-P1
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scenario_cmp_narrow_p1
    - scenario: S-CMP-NARROW-P2
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scenario_cmp_narrow_p2
    - scenario: S-CMP-NARROW-NONCONTIG
      status: not-applicable
      reason: deferred/gap：非连续 popcount=2 mask 的 Mux1H OR/零路径合法域未确认（O-MASK-DOMAIN），场景保持 deferred，不能以随机采样扩大未确认合法域或作为正常功能通过依据；待生产者合同确认合法
        mask 集合后再决定补测。
    - scenario: S-CMP-WIDE-64
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scenario_cmp_wide_64
    - scenario: S-CMP-WIDE-32
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scenario_cmp_wide_32
    - scenario: S-CMP-ODD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scenario_cmp_odd
    - scenario: S-CMD-DEFAULT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scenario_cmd_default
    - scenario: S-UNMASKED
      status: not-applicable
      reason: deferred/gap：当前 AMOALU.sv 未导出 out_unmasked，端口不可观察（O-UNMASKED），无可驱动/采样观察点，无法构造随机比较；待消费者确认不需要该字段或重新导出后补测。
  line_coverage:
    run: results/20261225T120754Z-1b0e5e64
    source: ut_project/docs/spec/design/AMOALU.md#范围与来源
    observation: 已核对当前签名全量 results/20261225T120754Z-1b0e5e64 的原生计数：line 采集 5 点命中 3（60%），零点仅为 ut_project/dut/AMOALU/AMOALU_top.sv
      第 31、32 行（自动生成的 DPI-C finish_PfBDHPkdK2b/$finish 结束钩子），与对比全量 results/20261225T114632Z-c0a13db6 同构建 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
      的零点集合一致；toggle 采集 545 点全部命中（100%），branch 未采集（0 点，无阈值）。设计规格明确 DUT 为 AMOALU/AMOALU.sv 的组合模块（输入盘点仅 AMOALU.sv/AMOALU.scala），AMOALU_top.sv
      是构建生成的测试夹具包装，其中 finish 辅助函数为框架结束钩子而非 AMOALU 功能逻辑；工作区搜索仅有其定义、无任何测试或运行时调用，属于夹具不可达点，不承载设计行为或独立功能义务。
    next_action: 保留这 2 个生成夹具结束钩子为零点的 justified 处置（原始计数 3/5=60% 照实保留，排除 justified 后有效行覆盖 3/3=100%）；后续仅当构建夹具或结束方式改变时重新复核，真实 AMOALU.sv
      行为覆盖与 open 残余（O-CMD-ENC/O-MASK-DOMAIN/O-WIDE-CMP/O-UNMASKED/O-DOC/O-ACCEPTANCE）按既有验证规格与报告披露处理。
    uncovered:
    - metric: line
      build: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
      source: /home/piyan/XS/workspace/output/task-000017/workspace/ut_project/dut/AMOALU/AMOALU_top.sv
      line: 31
      status: justified
      reason: 第 31-32 行是构建生成的夹具包装 AMOALU_top.sv 中 DPI-C 辅助函数 finish_PfBDHPkdK2b 的函数头与 $finish 语句，不是 AMOALU 设计 RTL；设计合同 docs/spec/design/AMOALU.md#范围与来源
        与 results/input_inventory.json 明确受验 DUT 仅为 AMOALU/AMOALU.sv/AMOALU.scala。工作区搜索该函数仅有定义、无测试或运行时调用，属于夹具不可达点且不承载任何 AMOALU
        功能义务；仿真结束由 Toffee/Python 运行生命周期管理，不能为点亮行计数伪造调用。
    - metric: line
      build: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
      source: /home/piyan/XS/workspace/output/task-000017/workspace/ut_project/dut/AMOALU/AMOALU_top.sv
      line: 32
      status: justified
      reason: 第 31-32 行是构建生成的夹具包装 AMOALU_top.sv 中 DPI-C 辅助函数 finish_PfBDHPkdK2b 的函数头与 $finish 语句，不是 AMOALU 设计 RTL；设计合同 docs/spec/design/AMOALU.md#范围与来源
        与 results/input_inventory.json 明确受验 DUT 仅为 AMOALU/AMOALU.sv/AMOALU.scala。工作区搜索该函数仅有定义、无测试或运行时调用，属于夹具不可达点且不承载任何 AMOALU
        功能义务；仿真结束由 Toffee/Python 运行生命周期管理，不能为点亮行计数伪造调用。
  review:
    run: results/20261225T120754Z-1b0e5e64
    source: ut_project/docs/spec/verification/AMOALU.md#场景与行为矩阵
    observation: '综合复核当前签名全量 results/20261225T120754Z-1b0e5e64（73/73 PASS：54 functional + 19 selftest，seed=485397，build=6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07；代码与构建未变，复用已验签完整运行）。UTProject
      inspect 确认 document_mode=derive 且 documents={}，无输入文档故 line_map 不适用；audit groups/checkpoints/refine/comprehensive/random
      均返回 ok。按全量对账：设计规格 13 条 requirement 与 15 个 active 场景、3 个 deferred/gap 场景（S-ADD-NARROW-MISALIGNED、S-CMP-NARROW-NONCONTIG、S-UNMASKED）逐项对应，README
      场景追溯表中每个 active 场景均有真实 call-phase PASS 节点；各 active 场景经 env.offer/respond/complete 同拍五端口快照与 reference_amoalu 及手算 MINIMAL_LEGAL_API_CASES
      做全部 64 位比较，env.finish 守恒断言与 19 个环境/API/覆盖自检均 PASS，无 assert False 占位或真实 FAIL。功能覆盖目标已按当前签名全量重查：README 记录 Functional coverage
      target met: true，5 个正式覆盖组 goal_met=true。原生覆盖审阅对应当前 run：line 采集 5 点命中 3（原始 60%，阈值 99%），唯一零点是 AMOALU_top.sv 第 31-32 行构建生成夹具
      finish 辅助函数（非 AMOALU.sv 设计 RTL），按 justified 处置后有效行覆盖 3/3=100% 达标；toggle 545/545=100% 达标（阈值 90%）；branch 未采集；review state=complete、0
      unreviewed、0 gap。随机策略复核：15 个 @pytest.mark.random 真实 DUT 节点在当前全量中 PASS，roles 含 random、scenario 与声明一致、declared_native_seed=requested_seed=485397，3
      个 deferred/gap 场景记 not-applicable，audit random ok。静态候选 8 项：S-UNMASKED-1 为 out-of-domain（当前生成 RTL 未导出 out_unmasked，不可观察），其余
      7 项 unconfirmed（仅与 inferred oracle 一致，缺独立编码/mask/进位/宽比较合同），无 rtl 失败节点。自动汇总 status=INCOMPLETE 与真实缺口一致：13 条 requirement
      均 inferred/open，存在 scope exclusions（3 个 deferred 场景与静态候选），未宣称整个 AMOALU 硬件通过；O-CMD-ENC、O-MASK-DOMAIN、O-WIDE-CMP、O-UNMASKED、O-DOC、O-ACCEPTANCE
      持续披露，不以报告披露冒充签核。'
    next_action: 保留当前签名全量及其原生覆盖审阅为有效基线；在独立 AMOALU 规格/上游 MemoryOpConstants 与生产者合同提供前，维持 deferred/gap 与 unconfirmed/open 披露并关闭
      O-CMD-ENC、O-MASK-DOMAIN、O-WIDE-CMP、O-UNMASKED、O-DOC、O-ACCEPTANCE；若取得独立合同或 RTL/测试变更，按影响范围定向复验并重新签发全量，再重查功能覆盖与原生覆盖。
```
