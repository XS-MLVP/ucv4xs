
# SelectOldest 分阶段复核证据

## 当前状态

第 19 阶段（综合复核与残余收敛）已复核当前签名全量 results/20261226T054937Z-2458f235：UTProject audit 的 groups、checkpoints、refine、line_map（derive 模式无独立输入文档，不适用逐行映射）与 random 均通过；25 PASS / 0 FAIL / 0 uncertain（13 functional + 12 selftest），功能覆盖 8 组均达 100% 目标，原生 line 采集 5 点命中 3（60%），唯一两个零点位于 BuildToffeeDUT 生成的顶层包装 SelectOldest_top.sv L211-L212（DPI-C 终止钩子 finish_DGHqqe8Dbbn 的函数头与 $finish 语句），属生成仿真脚手架/出 DUT 本层责任，按 justified 处置后有效行覆盖 100%（3/3，阈值 99）；toggle 1542/1542（100%，阈值 90）；branch 为 not_collected，CoverageInfo review.state=complete、gaps/unreviewed=0。静态候选维持 5 unconfirmed + 1 out-of-domain，先前 refine_tests/random/line_coverage/静态复核仍对应当前全量或引用仍有效的定向运行。reached/checked/独立 oracle/残余分别记录：功能场景经真实 DUT 与独立 expected 比较；所有 expected/oracle 仍为 inferred/open（derive 模式，无独立输入文档），deferred 场景、未导出 exceptionVec 位及其它 bundle 字段、producer 合法域、无效拍 bits 语义等残余保持 open，summary 状态 INCOMPLETE，不宣称硬件验收通过。

```yaml
kind: stage_evidence
dut: SelectOldest
reviews:
  refine_tests:
    run: results/20261226T053912Z-ca1357d1
    source: ut_project/docs/spec/verification/SelectOldest.md#场景与完成义务
    observation: >-
      已对照设计规格 11 个 checkpoints 与验证规格 9 个 active 场景逐项复核当前签名全量（21 PASS / 0 FAIL / 0 uncertain，full_selection=true）：
      S-VALID-MASK 穷举 16 个 valid 掩码并逐样本比较 io_out_valid 与独立 OR；S-PAIR-SELECT 覆盖 (0,1)/(2,3) 仅左/仅右/双有效谓词真/假/双无效共 10 情形；
      S-TREE-OLDEST 覆盖索引 0..3 获胜与左右组边界；S-COMPARE-PRED 覆盖 flag 同/异 × value 小/等/大 × isFormer 00/01/10/11 与 value 边界及 flag 异 value 等端口压力；
      S-TIE-RIGHT 覆盖两路/跨组/四路全相等取右；S-PAYLOAD-ALL 与 S-PAYLOAD-BOUNDARY 对选中 lane 全部 151 位逐位比较并核对 fields_compared/bits_compared 计数；
      S-INVALID-CYCLE 仅用独立 OR 比较 io_out_valid=0，bits 仅记录观察不计 checked；S-INTERFACE-COMP 核对端口清单无 clock/reset/ready、相同输入重复求值一致、切换输入无历史保持。
      本轮修正：coverage interface_comp 的 repeat_same_input/input_switch 原采样恒为 0，现由 env 在真实捕获快照的同一消费路径按前后输入向量派生；
      env.observe() 补齐 applied_samples 计数；S-INTERFACE-COMP 增加真实重复求值（env.observe）并修正恒真断言；新增 E1-E5 错误算法负控 selftest。
      当前全量 functional coverage 100.0%（8 组均 goal_met=true，interface_comp samples=157：repeated_eval=1/single_eval=156、initial=10/switched_to_second=147）。
      每个 active 场景经 emit->accept->response->complete->finish 生命周期，完成义务核对 outstanding=0、applied==checked==checker.samples_checked；负控（payload 位翻转、io_out_valid 错误、completion obligation、E1-E5 错误算法）均在预定检查点被拒绝。
    next_action: >-
      保持 open/deferred 未验证项：S-OBS-EXCEPTION、S-OBS-OTHER、S-LEGAL-DOMAIN（缺完整 bundle 字段/gen 类型与 producer 合同），
      R-INVALID-BITS 的 io_out_bits 语义、左对全无效内部不可观察选路、其它参数实例与父级时序承接；
      derive 模式无独立输入文档，所有 expected/oracle 仍为 inferred/open，不宣称硬件验收通过；后续阶段继续原生覆盖复盘与最终复核。
  random:
    source: ut_project/docs/spec/verification/SelectOldest.md#大输入空间与定向抽样理由
    observation: 按验证规格 12 个已声明场景逐一判断随机适用性：S-TREE-OLDEST、S-COMPARE-PRED、S-TIE-RIGHT、S-PAYLOAD-ALL 的端口输入空间（2^(4×152)）远超定向样本，新增
      4 个 @pytest.mark.random 真实 DUT 用例（test_random_functional.py），通过 conftest.py 的 ut_seed fixture 取 RunToffee 请求种子并直接构造 random.Random(seed)。定向与全量请求
      seed 均为 220412；当前全量 results/20261226T054937Z-2458f235 为 full_selection=true，25 PASS / 0 FAIL / 0 uncertain，功能覆盖 8 组保持
      100%；4 个随机节点 roles=[random]、真实 native DUT 为 DUTSelectOldest、declared_native_seed=220412 且等于 requested_seed，call 捕获诊断显示
      seed=220412（S-TREE 64 样本 winners=[0,1,2,3] distinct_triples=226；S-COMPARE 24 类/24 值对；S-TIE 24 样本 24 个不同平局三元组；S-PAYLOAD
      48 样本 selected=[0,1,2,3] bits_compared=7248=48×151）。其余 8 个场景因可穷举、无历史、结果域固定或 deferred 记为 not-applicable。所有 oracle 仍为 inferred/open，随机不替代定向等价类与边界，也不证明硬件验收通过。
    next_action: 保持 not-applicable 的定向穷举场景与 deferred/open 项（S-OBS-EXCEPTION、S-OBS-OTHER、S-LEGAL-DOMAIN、R-INVALID-BITS 的 bits
      语义）不因随机通过而关闭；后续仅当规格、参数、seed 接线或相关代码变化时按影响复验受影响节点，并保持当前全量回执可追溯。
    strategies:
    - scenario: S-VALID-MASK
      status: not-applicable
      reason: 16 种 valid 掩码已在定向用例 test_valid_mask_exhaustive_or 穷举，随机不增加掩码取值空间
    - scenario: S-PAIR-SELECT
      status: not-applicable
      reason: (0,1)/(2,3) 两对 × 仅左/仅右/双有效谓词真/假/双无效共 10 情形已由定向用例穷举，随机不增加成对选择类别
    - scenario: S-TREE-OLDEST
      status: tested
      nodeid: testbenches/selectoldest/tests/test_random_functional.py::test_random_tree_oldest_selection
      seed: 220412
    - scenario: S-COMPARE-PRED
      status: tested
      nodeid: testbenches/selectoldest/tests/test_random_functional.py::test_random_compare_predicate_pairs
      seed: 220412
    - scenario: S-TIE-RIGHT
      status: tested
      nodeid: testbenches/selectoldest/tests/test_random_functional.py::test_random_tie_vectors
      seed: 220412
    - scenario: S-PAYLOAD-ALL
      status: tested
      nodeid: testbenches/selectoldest/tests/test_random_functional.py::test_random_payload_propagation
      seed: 220412
    - scenario: S-PAYLOAD-BOUNDARY
      status: not-applicable
      reason: 字段边界位型（全 0/全 1/交替/单比特走 1/value 边界）为有限定向集合且已由 test_payload_field_boundary_patterns_on_selected_lane 穷举；任意随机载荷由
        S-PAYLOAD-ALL 随机用例覆盖
    - scenario: S-INVALID-CYCLE
      status: not-applicable
      reason: 全无效拍仅比较 io_out_valid=0 的固定 OR 结果，io_out_bits 语义 open 仅记录不比较，随机载荷不增加已检查结果域
    - scenario: S-INTERFACE-COMP
      status: not-applicable
      reason: 纯组合 DUT 无时钟/复位/历史状态，重复求值与输入切换性质已由定向用例覆盖；随机载荷的选路与传播由 S-TREE-OLDEST/S-PAYLOAD-ALL 随机用例承担
    - scenario: S-OBS-EXCEPTION
      status: not-applicable
      reason: deferred 场景：未导出 exceptionVec 位无端口可驱动或观察，随机无法增加本层可观察输入
    - scenario: S-OBS-OTHER
      status: not-applicable
      reason: deferred 场景：缺完整 gen 类型与其它 bundle 字段定义，无法构造可观察随机激励
    - scenario: S-LEGAL-DOMAIN
      status: not-applicable
      reason: deferred 场景：缺 producer 合同，端口压力域随机样本不冒充生产可达合法域，保持 open
  line_coverage:
    run: results/20261226T054937Z-2458f235
    source: ut_project/docs/spec/verification/SelectOldest.md#硬件事务描述与采样约定
    observation: 已核对当前签名全量 results/20261226T054937Z-2458f235（full_selection=true，25 PASS / 0 FAIL / 0 uncertain，功能覆盖 8 组 100%）：原生
      line 采集 5 点命中 3（60%），toggle 1542/1542（100%），branch 为 not_collected（未配置阈值且无零点）；行覆盖唯一两个零点为 ut_project/dut/SelectOldest/SelectOldest_top.sv
      L211-L212，即 BuildToffeeDUT 生成的顶层包装中 DPI-C 终止钩子 finish_DGHqqe8Dbbn 的函数头与 $finish 语句。该包装实例化真实 DUT SelectOldest.sv（设计规格“范围与来源/本次
      DUT 与参数/版本”：受验 RTL 为纯组合 SelectOldest.sv，无时钟/复位/握手；验证规格“硬件事务描述与采样约定”：合法事务仅驱动 4 路输入 lane）。L211-L212 位于生成仿真脚手架而非 DUT 功能逻辑，25
      个用例全量（每次 teardown 调用 dut.Finish()）均未触发，任何合法输入事务也不能调用宿主 DPI 终止函数，属出 DUT 本层责任/不可达，按 justified 处置。功能 PASS 的 reached/checked/独立
      oracle 与原生 toggle 计数分别记录；所有 expected/oracle 仍为 inferred/open（derive 无独立输入文档），未导出 exceptionVec 位及其它 bundle 字段、producer
      合法域、无效拍 bits 语义等残余保持 open。
    next_action: 保留本行覆盖 justified 处置与原始计数；若 RTL、构建包装模板或运行输入变化，则重新采集并复核受影响零点。后续阶段按现有规格残余继续记录 derive/inferred-open 限制，不将本审阅等同于硬件验收通过。
    uncovered:
    - metric: line
      build: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1
      source: /home/piyan/XS/workspace/output/task-000049/workspace/ut_project/dut/SelectOldest/SelectOldest_top.sv
      line: 211
      status: justified
      reason: 这两行是 BuildToffeeDUT 生成的顶层仿真包装 SelectOldest_top.sv（L205-L213）中 DPI-C 终止钩子 finish_DGHqqe8Dbbn 的函数头与 $finish 语句，不属于受验
        DUT RTL SelectOldest.sv（设计规格“范围与来源/本次 DUT 与参数/版本”：纯组合选择器、仅 io_in/io_out 端口、无时钟/复位/握手；验证规格“硬件事务描述与采样约定”：合法事务只驱动 4 路输入
        lane，输出只由当前输入决定且无副作用）。任何合法输入事务都不能调用宿主 DPI 终止函数；25 用例全量（每次 teardown 调用 dut.Finish()）计数均为 0。属生成仿真脚手架/出 DUT 本层责任，非功能覆盖缺口。
    - metric: line
      build: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1
      source: /home/piyan/XS/workspace/output/task-000049/workspace/ut_project/dut/SelectOldest/SelectOldest_top.sv
      line: 212
      status: justified
      reason: 这两行是 BuildToffeeDUT 生成的顶层仿真包装 SelectOldest_top.sv（L205-L213）中 DPI-C 终止钩子 finish_DGHqqe8Dbbn 的函数头与 $finish 语句，不属于受验
        DUT RTL SelectOldest.sv（设计规格“范围与来源/本次 DUT 与参数/版本”：纯组合选择器、仅 io_in/io_out 端口、无时钟/复位/握手；验证规格“硬件事务描述与采样约定”：合法事务只驱动 4 路输入
        lane，输出只由当前输入决定且无副作用）。任何合法输入事务都不能调用宿主 DPI 终止函数；25 用例全量（每次 teardown 调用 dut.Finish()）计数均为 0。属生成仿真脚手架/出 DUT 本层责任，非功能覆盖缺口。
  review:
    run: results/20261226T054937Z-2458f235
    source: ut_project/docs/spec/verification/SelectOldest.md#场景与完成义务
    observation: '已对当前签名全量 results/20261226T054937Z-2458f235 按全量范围完成复核：full_selection=true，25 PASS / 0 FAIL / 0 uncertain（13
      functional + 12 selftest），manifest build_id=79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1，RTL/输入指纹与既有设计规格一致；UTProject
      audit 的 groups、checkpoints、refine、line_map（无独立输入文档，derive 模式）及 random 均通过。需求-行为族-检查点-场景承接一致：11 条 requirements、5 个 behavior_groups、11
      个 checkpoints、9 个 active 场景与 3 个 deferred 场景无悬空引用；每个 active 场景对应真实 DUT 的 call-phase 通过用例，实际比较经 emit->accept->response->complete->finish
      生命周期和独立 checker 完成（例如 S-PAYLOAD-ALL/S-PAYLOAD-BOUNDARY 核对选中 lane 151 位逐位传播，S-VALID-MASK 穷举 16 掩码，S-COMPARE-PRED 覆盖谓词类别与边界），随机策略
      4 个 tested 节点在 requested/declared seed=220412 下执行并由当前全量覆盖，其余 8 个场景为有理由的 not-applicable。当前全量 functional-coverage.json 8
      组均 goal_met=true（目标 100%；summary 报 Functional coverage target met: true）；原生覆盖 CoverageInfo 报 line 3/5 原始 60%、2 个零点为生成包装
      SelectOldest_top.sv L211-L212 且已有 justified 处置、有效 100%（阈值 99%），toggle 1542/1542=100%（阈值 90%），branch not_collected，review.state=complete、gaps/unreviewed=0。静态候选
      6 项保持 5 unconfirmed + 1 out-of-domain；其旧动态证据 run results/20261226T053912Z-ca1357d1 在 RTL 未变且所引用定向节点均包含于当前全量并通过的情况下仍适用，当前未新增任何
      rtl 根因。所有 requirements/oracle 仍为 inferred/open（derive 模式，documents={}），summary 状态 INCOMPLETE；无真实 FAIL、无未归类失败、无缺失场景。残余持续披露：S-OBS-EXCEPTION、S-OBS-OTHER、S-LEGAL-DOMAIN，R-INVALID-BITS
      的 io_out_bits 语义，左对 (0,1) 全无效内部不可观察选路，未导出 exceptionVec 14 位及其它 bundle 字段，producer 合法域，其它参数实例及父级时序承接；登记残余不表示硬件验收通过。'
    next_action: 保留当前签名全量 results/20261226T054937Z-2458f235、已发布回执与逐项残余披露；向规格/设计/上游负责人取得 RobPtr/isFormer/平局方向、无效拍 io_out_bits
      语义、producer 合法域及完整 gen/exceptionVec 字段合同后，再评估能否把 inferred/open 升级为 confirmed 并复验受影响场景；若 RTL、规格、参数、seed 或构建输入变化，先按既有配方重建或重跑并按影响范围重新审计；当前按
      INCOMPLETE 报告交付，不宣称硬件验收通过。
```
