
# DCacheEccDetect_160 stage_evidence

```yaml
kind: stage_evidence
dut: "DCacheEccDetect_160"
reviews:
  line_coverage:
    run: results/20261225T114333Z-f6a81904
    source: ut_project/docs/spec/design/DCacheEccDetect_160.md#范围与来源
    observation: 核对当前全量 results/20261225T114333Z-f6a81904（35 PASS/0 FAIL，full_selection=true，build bad661cd...，seed 970141）的原生行覆盖：5
      个物理行命中 3 个，仅 DCacheEccDetect_160_top.sv 第 31、32 行为 0；toggle 167/167=100%，branch 未采集。对同一构建的两次完整运行（前一份全量 results/20261225T112847Z-4b219c35
      与当前全量）逐指标双向对账：line found=5/hit=3 且未命中集合均为第 31、32 行，toggle found=167/hit=167 且零未命中，branch 两次均未采集，故新增命中 0、回零 0，未变处置继续适用。
    next_action: 保留该 picker 生成包装器两行的 justified 依据；若后续更换构建配方使 top 包装器或 finish 导出成为受验输入则重新复核行覆盖；当前有效覆盖率 3/3=100%。
    uncovered:
    - metric: line
      build: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
      source: /home/piyan/XS/workspace/output/task-000015/workspace/ut_project/dut/DCacheEccDetect_160/DCacheEccDetect_160_top.sv
      line: 31
      status: justified
      reason: 该行是 picker export 生成在 DCacheEccDetect_160_top.sv 中的 DPI-C 函数声明 function void finish_JKvykiR0LEr，属于仿真控制包装器而非 DCacheEccDetect_160
        的端口组合逻辑；ut_project/results/build-20261225T101546Z-58e1db5f/build.json 的 inputs 仅登记 DCacheEccDetect_160.sv，input_inventory.json
        的 rtl_paths 不包含该包装器，且该函数用于终止仿真，无合法 DUT 端口刺激可执行它，也不对应任何功能要求。
    - metric: line
      build: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
      source: /home/piyan/XS/workspace/output/task-000015/workspace/ut_project/dut/DCacheEccDetect_160/DCacheEccDetect_160_top.sv
      line: 32
      status: justified
      reason: 该行是 picker export 生成的 DPI-C finish_JKvykiR0LEr 函数体中的 $finish 调用，属于仿真控制包装器而非 DCacheEccDetect_160 的端口组合逻辑；ut_project/results/build-20261225T101546Z-58e1db5f/build.json
        的 inputs 仅登记 DCacheEccDetect_160.sv，input_inventory.json 的 rtl_paths 不包含该包装器；执行该行会终止仿真，不构成合法端口刺激或功能义务。
  refine_tests:
    run: results/20261225T114333Z-f6a81904
    source: ut_project/docs/spec/verification/DCacheEccDetect_160.md#场景与硬件事务定义
    observation: 逐场景按 design 检查点 C-VALID-GATE、C-COMB-STATELESS、C-NOERR、C-SBE-DATA、C-SBE-PARITY、C-SBE-OVERALL、C-DBE、C-UNDETECTED、
      C-MISCORRECT、C-MASK-MAP 与 verification 场景 S-VALID-GATE 至 S-MASK-MAP 反查 tests/test_api.py：10 个 active 场景均有真实 DUT
      nodeid，全部通过事务 API 驱动 io_valid/io_encoded，以独立候选 SECDED 模型与固定合同答案同拍比较三输出（含 36 位 errorMask 逐位、two flags），
      并在每例调用 env.finish() 核对 offered==accepted==observed==checked 且 pending=0；S-OBS-ERRORMASK、S-PARITY-POS 保持 out-of-domain。
      阶段 15 曾依据 results/20261225T112847Z-4b219c35 的 functional-coverage.json 修复两处功能覆盖缺口：test_api_valid_gate 增加
      valid=0 的合法 multi_miscorrect 多比特向量补 v0_multi_miscorrect 交叉；test_api_comb_stateless 增加全部 7x7 行为类别有序转换的合法输入序列
      （固定合同答案+候选模型比较、重复求值与端口审计保持），使 comb_stateless 的 sequence_transition 命中 49/49；同时 coverage.py 的
      CoverageSampler.selfcheck_group 改为 capture=False，隔离 capture=False 辅助自检组，不再以 0 采样进入正式汇总。阶段 19 复核当前全量
      results/20261225T114333Z-f6a81904（35 个 nodeid 全部 PASS，0 FAIL/ERROR/UNCERTAIN；相对 112847 仅新增 tests/test_random.py、
      test_seed_probe.py 与 conftest.py 随机支持，tests/test_api.py、env/model/checker/coverage 源哈希未变），4 个正式功能组
      （valid_gate、comb_stateless、secded_class、mask_map）均 100% covered=true、collection_complete=true 且无非法命中；原生行覆盖
      3/5（仅两行包装器 justified，effective 100%）、toggle 167/167=100%。仍未验证项：全部 10 条要求 basis=inferred（document_mode=derive、
      documents={}，无独立 tagCode/Code 定义，比较通过仅证明对推断码定义的符合性）；OBS-ERRORMASK 消费者接线与 OBS-PARITY-POS 校验位位置诊断
      属上层/本层端口外范围；2 态仿真不覆盖 X/Z。
    next_action: 保持当前签名全量与功能覆盖 100% 证据；独立规格/Code 定义就绪后重启以将 inferred 要求转 confirmed，并由上层承接 errorMask 接线与
      校验位位置诊断。
  random:
    source: ut_project/docs/spec/verification/DCacheEccDetect_160.md#场景与硬件事务定义
    observation: 按 verification spec 的 12 个已声明场景逐一判断随机增益，并对照当前签名全量 results/20261225T114333Z-f6a81904（35 PASS / 0 FAIL / 0 ERROR，full_selection=true，seed=970141）：S-NOERR（2^36
      码字空间，256 个随机码字）、S-UNDETECTED（随机 P=0,S=0 偶权重多比特错误 192 例，权重 4/6/8）、S-MISCORRECT（随机奇权重多比特错误 256 例，覆盖全部 64 个 syndrome 与 data/parity/zero/out_of_range
      四类）、S-MASK-MAP（随机码字×36 个数据位单错 108 例 + 随机 P=1 多比特 128 例覆盖全部 64 syndrome 与 one-hot/zero 掩码）使用 @pytest.mark.random 的真实 DUT
      节点并全部 PASS；各节点在 cases.json 中 scenarios/roles/native_duts 正确，declared_native_seed=970141 与 requested_seed 一致，fixture 由
      --toffee-ut-seed 读取种子并经 random.Random(f'{seed}:{scenario}')、xspcomm.XSeed 与 DUT 构造参数接线。S-VALID-GATE（输出恒零、7 类代表已覆盖）、S-COMB-STATELESS（纯组合无历史、7×7
      类转移已定向穷举）、S-SBE-DATA（36 位已穷举）、S-SBE-PARITY（6 位已穷举）、S-SBE-OVERALL（唯一位已覆盖）、S-DBE（903 对已穷举）不因随机增加结果域/位置组合而记 not-applicable；S-OBS-ERRORMASK、S-PARITY-POS
      为 out-of-domain 记 not-applicable。
    next_action: 保持上述随机节点与 seed=970141 的当前全量证据；若独立 tagCode/Code 定义、上层 errorMask 接线或校验位位置诊断合同就绪并改变输入域/场景，则重新评估各场景随机策略并定向复验。随机
      PASS 仅证明对候选 SECDED 模型的符合性（basis=inferred）。
    strategies:
    - scenario: S-VALID-GATE
      status: not-applicable
      reason: io_valid=0 时三输出恒零、结果域唯一；定向用例已覆盖无错/单错/双错/多比特 7 类代表并做 0→1→0 往返，随机编码不增加结果域或历史，不另造随机用例。
    - scenario: S-COMB-STATELESS
      status: not-applicable
      reason: DUT 为纯组合函数，无时钟/复位/状态/历史；定向用例已覆盖同一输入重复求值与全部 7×7 行为类转移（49 个）并审计端口，随机序列不增加历史空间。
    - scenario: S-NOERR
      status: tested
      nodeid: tests/test_random.py::test_random_no_error_codewords_return_zero
    - scenario: S-SBE-DATA
      status: not-applicable
      reason: 36 个数据位单错位置已由定向用例逐位穷举并逐位比较 36 位掩码；候选模型输出仅由 P/S 决定，随机不增加位置或结果域。
    - scenario: S-SBE-PARITY
      status: not-applicable
      reason: 6 个 Hamming 校验位单错位置已穷举，输出固定 correctable=1、errorMask=0；无额外输入组合空间。
    - scenario: S-SBE-OVERALL
      status: not-applicable
      reason: 唯一总校验位 io_encoded[42] 单错已定向覆盖，输出固定 correctable=1、errorMask=0；无额外位置空间。
    - scenario: S-DBE
      status: not-applicable
      reason: 43 选 2 共 903 个双错组合已由定向用例全部穷举并逐一比较三输出，位置组合空间已完全覆盖，随机不增加组合。
    - scenario: S-UNDETECTED
      status: tested
      nodeid: tests/test_random.py::test_random_undetected_multibit_errors_match_no_error
    - scenario: S-MISCORRECT
      status: tested
      nodeid: tests/test_random.py::test_random_odd_multibit_miscorrection_boundaries
    - scenario: S-MASK-MAP
      status: tested
      nodeid: tests/test_random.py::test_random_mask_map_combinations
    - scenario: S-OBS-ERRORMASK
      status: not-applicable
      reason: out-of-domain：本 DUT 无上层 LoadPipe 的 errorMask 接线与 tag 位序端口，需上层接线合同与上层测试承接，随机不适用。
    - scenario: S-PARITY-POS
      status: not-applicable
      reason: out-of-domain：端口未导出 6 个 Hamming 校验位与总校验位的错误位置，本层不可观察，需独立诊断合同或新增导出，随机不适用。
  review:
    run: results/20261225T114333Z-f6a81904
    source: ut_project/docs/spec/verification/DCacheEccDetect_160.md#结构化场景与行为矩阵
    observation: >-
      阶段 19 对当前签名全量 results/20261225T114333Z-f6a81904（full_selection=true，35 PASS/0 FAIL/0 ERROR/0 UNCERTAIN，
      15 functional + 20 selftest，requested seed=970141，build=bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a，
      receipt signature=b6d926ddadba8dd02221cd7da729f88b710a611f9931e244f774fa415543c3da）做综合对账。
      本轮依次执行 UTProject(action="audit") 的 groups、checkpoints、refine、random、line_coverage 与 comprehensive 均 ok。
      输入盘点为 document_mode=derive、documents={}，无原始文档可做 line_map；设计规格 10 条要求全部 basis=inferred
      （confirmed=0，delivery-summary 的 unconfirmed_requirements 列出全部 10 条 REQ），未伪造 confirmed。10 个 active 场景
      S-VALID-GATE、S-COMB-STATELESS、S-NOERR、S-SBE-DATA、S-SBE-PARITY、S-SBE-OVERALL、S-DBE、S-UNDETECTED、S-MISCORRECT、
      S-MASK-MAP 均有真实 DUT 功能 nodeid 并在当前全量 PASS（11 个 test_api 功能节点 + 4 个 @pytest.mark.random 节点，另 20 个
      selftest/selfcheck 节点 PASS）；S-OBS-ERRORMASK、S-PARITY-POS 保持 out-of-domain 并保留 reason。当前全量
      functional-coverage.json 为 coverage=100、covered=true，4 个正式组 valid_gate、comb_stateless、secded_class、mask_map
      均 100%、collection_complete=true、has_illegal=false。CoverageInfo 以当前全量复核：line found=5/hit=3、effective 100%
      （top.sv L31-L32 两个 picker 包装器零点 justified，阈值 99 met），toggle 167/167=100%（阈值 90 met），branch not_collected，
      review.state=complete、unreviewed_total=0。随机审计 ok：4 个 @pytest.mark.random 真实 DUT 节点
      test_random_no_error_codewords_return_zero、test_random_undetected_multibit_errors_match_no_error、
      test_random_odd_multibit_miscorrection_boundaries、test_random_mask_map_combinations 在 cases.json 中带随机角色与场景、
      declared_native_seed=970141 与 requested_seed 一致；其余 7 个场景的 not-applicable 依据仍对应现有穷举范围或 out-of-domain。
      静态复核 4 个候选仍对应当前全量：S-SELF-XOR-MASK ruled-out、S-ERRORMASK-UNWIRED out-of-domain、S-ENCTAG-WIDTH
      unconfirmed、S-SYNDROME-RANGE out-of-domain；static-review 引用旧全量 results/20261225T112847Z-4b219c35 的动态节点，
      该运行与当前全量的 tests/test_api.py、env、model、checker、coverage 源哈希相同（仅新增 tests/test_random.py、
      tests/test_seed_probe.py 与 conftest.py 随机支持），对应节点在当前全量仍 PASS，证据有效。对账发现旧 docs/README.md 与
      docs/delivery-summary.json 在 19:46 生成，早于 stage-evidence 的 line_coverage 审阅更新（19:47），仍报
      native_line_coverage_review_invalid 与 line effective 60%/justified 0；当前 CoverageInfo 与 audit(line_coverage) 为
      review complete、effective 100%、justified 2、无必验 gap，属陈旧自动汇总而非真实缺口；已重新运行 UTProject(action="summary")，当前 docs/README.md 与 delivery-summary.json problems=[]、review state=complete、line effective 100%/justified 2 met，自动汇总结论与当前证据一致。继续披露未证明范围：全部 10 条要求
      inferred 缺独立 tagCode/Code 与接口合同；OBS-ERRORMASK 上层 errorMask 接线与 OBS-PARITY-POS 校验位位置诊断超出本层观察；
      原生 2 态不覆盖 X/Z；所有 PASS 仅证明对候选 SECDED 推断模型的符合性，不等于硬件签核，整体结论仍为 INCOMPLETE。
    next_action: >-
      已重新生成 UTProject(action="summary") 且 problems=[]、line_coverage review state=complete，自动汇总与当前证据一致；代码未变化
      则复用当前全量 results/20261225T114333Z-f6a81904，不重跑未变代码。等待用户/设计负责人提供独立 tagCode 与 utility.Code 定义、
      接口合同及上层 errorMask 接线/校验位位置诊断合同后重启并将 inferred 转 confirmed；在此之前保留 INCOMPLETE 结论，不把
      residual 当作硬件通过。
```
