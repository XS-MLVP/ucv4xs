
# DCacheEccDetect stage_evidence

```yaml
kind: stage_evidence
dut: "DCacheEccDetect"
reviews:
  line_coverage:
    run: results/20261225T114259Z-9b2cbcff
    source: ut_project/docs/spec/design/DCacheEccDetect.md#责任边界
    observation: 已核对当前全量 results/20261225T114259Z-9b2cbcff 的 25/25 PASS 与原生计数：line 采集 5 点命中 3（DCacheEccDetect_top.sv 第25-27行 initial
      dump 块），唯一零点为 ut_project/dut/DCacheEccDetect/DCacheEccDetect_top.sv 第31-32行 Verilator/picker 生成的顶层包装器仿真关闭辅助函数 finish_PfBDHPgvshY/$finish（块
      S 31-32 计数0）；branch 未采集（not_collected）；toggle 85/85=100%。DUT 本体 DCacheEccDetect.sv 的端口/译码功能已由 25 个用例的独立 SECDED 模型逐字段比较，两处零点不属于
      DUT io 端口合同，无必验功能缺口需要补用例。
    next_action: 保留两处包装器关闭辅助函数的有依据不适用处置；line 有效覆盖率为 3/(5-2)=100%，toggle 100%；若顶层包装器、构建配方、采集配置或注册测试变更，重新获取当前全量并复核本审阅。
    uncovered:
    - metric: line
      build: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f
      source: /home/piyan/XS/workspace/output/task-000014/workspace/ut_project/dut/DCacheEccDetect/DCacheEccDetect_top.sv
      line: 31
      status: justified
      reason: DCacheEccDetect_top.sv 第30-33行是 Verilator/picker 生成顶层包装器导出的仿真关闭辅助函数 finish_PfBDHPgvshY（调用 $finish），不属于设计规格 DUT 接口中定义的
        DCacheEccDetect 纯组合端口 io_encoded/io_valid/io_errorMask/io_correctable/io_uncorrectable 与译码行为；注册测试不调用该关闭 DPI-C API，DUT
        功能与 85/85 toggle 覆盖由 25 个用例的独立 SECDED oracle 承担。
    - metric: line
      build: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f
      source: /home/piyan/XS/workspace/output/task-000014/workspace/ut_project/dut/DCacheEccDetect/DCacheEccDetect_top.sv
      line: 32
      status: justified
      reason: DCacheEccDetect_top.sv 第30-33行是 Verilator/picker 生成顶层包装器导出的仿真关闭辅助函数 finish_PfBDHPgvshY（调用 $finish），不属于设计规格 DUT 接口中定义的
        DCacheEccDetect 纯组合端口 io_encoded/io_valid/io_errorMask/io_correctable/io_uncorrectable 与译码行为；注册测试不调用该关闭 DPI-C API，DUT
        功能与 85/85 toggle 覆盖由 25 个用例的独立 SECDED oracle 承担。
  refine_tests:
    run: results/20261225T114259Z-9b2cbcff
    source: ut_project/tests/test_scenario_templates.py
    observation: 已逐场景复核当前签名全量 results/20261225T114259Z-9b2cbcff 的 12 个功能候选用例（另 13 个 selftest，共 25/25 PASS）的断言、合法输入域与完成义务：S-VALID-GATE-ZERO
      在 valid=0 下覆盖全0/全1/合法码字/单错/双错/非常规字并逐字段比较三路清零；S-NO-ERROR-BOUNDARY 对 6 个数据值边界合法码字比较三路全零；S-SEC-DATA-BIT 16/16 数据位×6 数据值=96
      次 one-hot 掩码全字段比较（bitmap 0xffff）；S-SEC-PARITY-BIT 6/6 校验/总奇偶位×6=36 次 correctable=1/mask=0 比较（bitmap 0x3f0000）；S-DED-ALL-PAIRS
      231/231 唯一位对全部 uncorrectable=1/mask=0；S-CLASS-MUTEX 2×29=58 个样本独立判定两分类互斥；S-COMB-HISTORY 的 A->B->A->C->A 5 点采样并核对 3 个 A 点输出一致；test_random_scenarios.py
      的 5 个随机节点对 5 个场景各 64 样本以 seed=819915 与独立 SECDED 模型/互斥不变量比较。每用例经 env.finish() 结清 emitted=accepted=responded=completed=evaluations
      与 driven=captured=checked 且 checker failures=0。当前全量功能覆盖 4 个正式组均 100%（每组 752 样本）；辅助组 multi_bit_open_observation 按 capture=False
      隔离，不计入正式目标。仍未验证：S-MULTI-BIT-OPEN 为 deferred/open，≥3 比特翻转缺独立保证域与 oracle，不定义 PASS/FAIL；OBS-PARITY-MASK 校验位位置报告、OBS-VALID 门控/时序、OBS-ENC-LAYOUT/OBS-MASK-MAP/OBS-CLASS
      码矩阵与映射依据仍为 inferred/open，缺权威 utility.Code/dataCode 定义。
    next_action: 保留当前 25 用例签名全量通过证据；若设计负责人提供权威码定义或 ≥3 比特保证域，再补独立 oracle 并转为 active 场景；当前不把 deferred/open 项计为已通过。
  random:
    source: ut_project/docs/spec/verification/DCacheEccDetect.md#行为划分、合法边界与大空间抽样
    observation: 在当前签名全量 results/20261225T114259Z-9b2cbcff 中对账 5 个随机节点（test_random_no_error_boundary、test_random_sec_data_bit_single_error_mask、test_random_sec_parity_bit_single_error_mask、test_random_ded_two_bit_pairs、test_random_irregular_class_mutex_invariant）：全部
      PASS 且 declared_native_seed=819915 与 requested_seed=819915 一致，各 64 样本，分别对 S-NO-ERROR-BOUNDARY/S-SEC-DATA-BIT/S-SEC-PARITY-BIT/S-DED-ALL-PAIRS
      的 2^16 数据空间定向抽样及 S-CLASS-MUTEX 的 2^22 任意 22 位字互斥不变量与独立 SECDED 模型逐字段比较；S-VALID-GATE-ZERO、S-COMB-HISTORY 的定向场景已覆盖唯一可区分行为或性质，S-MULTI-BIT-OPEN
      缺独立 oracle 保持 deferred，均按 not-applicable 处置。
    next_action: 保留 5 个随机节点的当前全量回执与 seed=819915 证据；若后续调整策略或 seed 需重跑受影响随机场景并复核 declared_native_seed；S-MULTI-BIT-OPEN 仍需设计负责人提供
      ≥3 比特保证域与独立 oracle。
    strategies:
    - scenario: S-VALID-GATE-ZERO
      status: not-applicable
      reason: io_valid=0 门控合同使 io_encoded 任意 22 位取值都映射到同一常量输出 0/0/16'h0000；定向场景已覆盖全0、全1、合法码字、数据/校验单错、双错与非常规字，随机取值不增加可区分的合法结果域或历史空间。
    - scenario: S-NO-ERROR-BOUNDARY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_no_error_boundary
    - scenario: S-SEC-DATA-BIT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_sec_data_bit_single_error_mask
    - scenario: S-SEC-PARITY-BIT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_sec_parity_bit_single_error_mask
    - scenario: S-DED-ALL-PAIRS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_ded_two_bit_pairs
    - scenario: S-CLASS-MUTEX
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_irregular_class_mutex_invariant
    - scenario: S-COMB-HISTORY
      status: not-applicable
      reason: 组合无状态关系的定向 A->B->A->C->A 历史已对同一 (io_valid, io_encoded) 跨三个历史位置逐位比较输出；随机更换 A/B/C 数据词只增加已由 S-NO-ERROR-BOUNDARY/S-SEC-DATA-BIT/S-DED-ALL-PAIRS
        随机策略覆盖的数据空间，不增加可区分的历史或组合性质。
    - scenario: S-MULTI-BIT-OPEN
      status: not-applicable
      reason: 该场景为 deferred/open，缺少 >=3 比特翻转的独立保证域合同与 expected oracle，无法定义可判定的随机断言；随机观测不能替代缺失的独立 expected，保持 gap。
  review:
    run: results/20261225T114259Z-9b2cbcff
    source: ut_project/docs/spec/verification/DCacheEccDetect.md#场景与独立判据
    observation: 对当前签名全量 results/20261225T114259Z-9b2cbcff（full_selection=true，build 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f，requested
      seed=819915）完成全量对账：25/25 PASS（功能候选 12、selftest 13），0 FAIL/ERROR/UNCERTAIN，无未分类失败、无缺失场景、无在册 Bug；groups、checkpoints、refine、random、line_coverage
      审计均 ok=true，输入 documents={} 无逐行映射来源故不补造 line_map。功能覆盖 4 个正式组（valid_gate/decode_class/error_mask/comb_structure）均 100%（各
      752 样本），目标达标；辅助组 multi_bit_open_observation 按 capture=False 排除于正式目标。原生覆盖 review 状态 complete（gaps=0，unreviewed=0）：line
      原始 3/5=60%，line 31-32 两个包装器 $finish 行 justified 后有效 100%，branch not_collected，toggle 85/85=100%；line_coverage 审计通过。8 条
      requirements 全部为 inferred/open（无 confirmed 独立来源），S-MULTI-BIT-OPEN deferred/open 为必验残余，静态候选 S-SYNDROME-HIGH 保持 unconfirmed、S-LOAD-MASK-UNUSED
      为 out-of-domain。自动汇总 status=INCOMPLETE（unconfirmed_requirements 8 条、scope_exclusions 3 项）与人工残余清单一致，无冲突；按 closure-and-residuals
      方法保留未证明范围，不将 inferred/open 场景或覆盖命中宣称为硬件确认通过。
    next_action: 复用当前签名全量与审阅证据；若要转为 confirmed 硬件验收，需设计负责人提供带版本的权威规格、utility.Code/dcacheParameters.dataCode 定义、≥3 比特保证域与 valid
      门控/校验位位置报告合同（OBS-ENC-LAYOUT/OBS-MASK-MAP/OBS-PARITY-MASK/OBS-VALID/OBS-CLASS），重启后补独立 oracle 并复验；代码、测试或构建输入变化时重新运行全量并复核本审阅。
```
