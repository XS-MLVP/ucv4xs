
# MissReadyGen stage_evidence

```yaml
kind: stage_evidence
dut: "MissReadyGen"
reviews:
  line_coverage:
    run: results/20261225T114748Z-265952e2
    source: ut_project/dut/MissReadyGen/MissReadyGen_top.sv#L267-L275
    observation: 'Signed full run results/20261225T114748Z-265952e2 passed 29/29 tests (13 basic API + 11 constrained-random + 5 env self-checks; 0 FAIL, 0 UNCERTAIN). Native coverage:
      line 3/5 hit (60%), zeros only at generated wrapper MissReadyGen_top.sv lines 273-274; toggle 3512/3512 (100%); branch
      not collected. Lines 273-274 are the body of the generated Verilator wrapper''s exported DPI-C finish hook (function
      finish_PfBDHOAikjZ calling $finish), not MissReadyGen functional RTL (MissReadyGen.sv).'
    next_action: No functional stimulus is missing for these two wrapper cleanup lines; retain the justified disposition and
      rely on the signed full run for DUT port behavior.
    uncovered:
    - metric: line
      build: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
      source: /home/piyan/XS/workspace/output/task-000002/workspace/ut_project/dut/MissReadyGen/MissReadyGen_top.sv
      line: 273
      status: justified
      reason: Generated Verilator top-level wrapper cleanup DPI-C hook (exported finish_PfBDHOAikjZ function containing $finish
        at MissReadyGen_top.sv:272-275), not design RTL behavior; all 29 DUT/self-check tests completed without invoking this
        simulation-termination hook, so no legal functional stimulus can hit it during test execution.
    - metric: line
      build: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
      source: /home/piyan/XS/workspace/output/task-000002/workspace/ut_project/dut/MissReadyGen/MissReadyGen_top.sv
      line: 274
      status: justified
      reason: Generated Verilator top-level wrapper cleanup DPI-C hook (exported finish_PfBDHOAikjZ function containing $finish
        at MissReadyGen_top.sv:272-275), not design RTL behavior; all 29 DUT/self-check tests completed without invoking this
        simulation-termination hook, so no legal functional stimulus can hit it during test execution.
  refine_tests:
    run: results/20261225T114748Z-265952e2
    source: ut_project/docs/spec/verification/MissReadyGen.md
    observation: 复核当前签名全量 results/20261225T114748Z-265952e2（seed=1）：29/29 PASS（13 个 test_basic_api 场景用例 + 11 个 test_random_api
      约束随机节点 + 5 个 env 自检），0 FAIL / 0 UNCERTAIN。功能覆盖报告 functional-coverage.json：coverage=100.0、covered=true；miss_ready_gen.channel/field/independence
      三组及全部覆盖点与交叉（channel_x_valid、channel_x_ready、channel_x_payload_shape、channel_x_shape、valid_x_ready）均为 100%。逐场景断言与完成义务复核：S-PASS-VALID-PAYLOAD
      / S-PASS-NO-READY-GATING 覆盖 16 种 valid 位图及 ready/valid 组合，_assert_contract 逐通道比较 req_valid=valid 与全部 req_bits 字段，valid=0
      不伪造请求，_finish 核对 evaluations/checker_checked/passed 与 compared_channels/fields/bits 全部结清；S-READY-BITMAP 穷举 16×16 valid×ready，io_in_i_ready
      逐位等于 query_ready 且不依赖 valid；S-INDEP-SINGLE 对 4 通道×{valid,payload,ready} 扰动并比较扰动前后全通道快照，未扰动通道保持不变；S-INDEP-MULTI 的全变/成对/互补/部分变化序列逐通道独立期望并把变化与未变通道输出对账；S-INDEP-DISTINGUISH
      用四通道唯一签名验证通道身份、通道 0 独有字段不泄漏与 isSpecMiss 归属；S-FIELD-CH0/1/2/3-SHAPES 对每通道全部导出字段施加全零/全一/全位 walking（含 store_data[511]、amo_data/amo_cmp[127]、store_mask[63]、addr[47]、vaddr[49]）与确定性随机并逐字段比较，完成义务按
      evaluations×55 字段及 TOTAL_COMPARED_BITS 结清；S-FIELD-ASYMMETRY 核对通道 0 独有字段与通道 1..3 isSpecMiss 无补零或错接；S-COMB-HOLD 固定向量连续 5 次求值快照一致且无时钟/复位；S-COMB-CHANGE
      输入变化后下一求值点立即匹配新输入。11 个 @pytest.mark.random 节点（S-PASS-VALID-PAYLOAD、S-PASS-NO-READY-GATING、S-INDEP-SINGLE、S-INDEP-MULTI、S-INDEP-DISTINGUISH、S-FIELD-CH0/1/2/3-SHAPES、S-FIELD-ASYMMETRY、S-COMB-CHANGE）用请求
      seed=1 生成宽字段与多通道随机样本，同样走独立 model.predict 比较与 env.finish 结清，未替代定向关键组合或独立 expected。env.finish 另核对 monitor 无未消费响应、全部导出引脚唯一
      owner、coverage traceability ledger 一致且 checker 无失败；覆盖采样仅在独立比较通过后执行。仍未验证项：S-FIELD-UNEXPORTED（缺 class MissReq 定义，保持 gap）、S-CONFIG-EXPORTED-4CH（缺独立配置参数与通道绑定，保持
      gap）、S-DOMAIN-PHYSICAL 与 S-DOMAIN-UPSTREAM-PROTOCOL（out-of-domain 出域承接）；全部 MRG-FP-001..005 因 derive 模式无独立 owner 文档仍为 inferred，MRG-CONFIG
      为 open；原生覆盖 branch 未采集，line 仅生成 wrapper 清理 DPI finish 两行零点已按 line_coverage 条目以 justified 处置，toggle 3512/3512。
    next_action: 当前功能覆盖已达标且无新增可执行补测；保留 S-FIELD-UNEXPORTED、S-CONFIG-EXPORTED-4CH 的 gap 与 inferred/open 要求，待设计 owner 提供独立接口/MissReq
      类型和配置参数后再升级依据并扩展场景。
  random:
    source: ut_project/docs/spec/verification/MissReadyGen.md
    observation: 逐场景判断随机是否增加输入/组合空间。宽 payload（ch0 19 字段 986 bit、ch1..3 各 12 字段 132 bit，共 55 字段 1382 bit）与多通道组合在 11 个 active 场景用
      @pytest.mark.random 真实 DUT 节点（tests/test_random_api.py）补随机样本；当前签名全量 results/20261225T114748Z-265952e2（seed=1，29/29 PASS）包含全部
      11 个随机节点且 declared_native_seed=1 与请求 seed=1 一致，定向运行 results/20261225T114605Z-c2a77683 与之一致；节点均带 random 角色、独立 model.predict
      比较与 env.finish 结清。S-READY-BITMAP 已穷举 16x16、S-COMB-HOLD 为确定性重复求值性质、两个静态 gap 与两个 out-of-domain 场景无动态激励，故记 not-applicable。随机不替代定向关键组合或独立
      expected。
    next_action: 随机策略已随当前签名全量复核（seed=1，declared_native_seed 一致）；保留 S-FIELD-UNEXPORTED、S-CONFIG-EXPORTED-4CH 的 gap 与 S-DOMAIN-PHYSICAL、S-DOMAIN-UPSTREAM-PROTOCOL
      的 out-of-domain 状态，待独立依据后再扩展。
    strategies:
    - scenario: S-PASS-VALID-PAYLOAD
      status: tested
      nodeid: tests/test_random_api.py::test_random_pass_valid_payload
    - scenario: S-PASS-NO-READY-GATING
      status: tested
      nodeid: tests/test_random_api.py::test_random_pass_no_ready_gating
    - scenario: S-READY-BITMAP
      status: not-applicable
      reason: 16x16 的 (ready,valid) 位图小空间已由定向用例 tests/test_basic_api.py::test_api_ready_bitmap 穷举；随机不增加该场景的输入或组合类。
    - scenario: S-INDEP-SINGLE
      status: tested
      nodeid: tests/test_random_api.py::test_random_indep_single
    - scenario: S-INDEP-MULTI
      status: tested
      nodeid: tests/test_random_api.py::test_random_indep_multi
    - scenario: S-INDEP-DISTINGUISH
      status: tested
      nodeid: tests/test_random_api.py::test_random_indep_distinguish
    - scenario: S-FIELD-CH0-SHAPES
      status: tested
      nodeid: tests/test_random_api.py::test_random_field_ch0_shapes
    - scenario: S-FIELD-CH1-SHAPES
      status: tested
      nodeid: tests/test_random_api.py::test_random_field_ch1_shapes
    - scenario: S-FIELD-CH2-SHAPES
      status: tested
      nodeid: tests/test_random_api.py::test_random_field_ch2_shapes
    - scenario: S-FIELD-CH3-SHAPES
      status: tested
      nodeid: tests/test_random_api.py::test_random_field_ch3_shapes
    - scenario: S-FIELD-ASYMMETRY
      status: tested
      nodeid: tests/test_random_api.py::test_random_field_asymmetry
    - scenario: S-FIELD-UNEXPORTED
      status: not-applicable
      reason: 静态 gap：缺 class MissReq 定义、本层端口不可观察，不存在可施加的合法动态激励。
    - scenario: S-COMB-HOLD
      status: not-applicable
      reason: 保持同一输入多次求值结果一致是确定性性质，定向用例 S-COMB-HOLD 已用固定向量连续求值覆盖；随机只改变固定向量的取值，不增加保持/组合类，宽字段随机取值由其它 random 场景承接。
    - scenario: S-COMB-CHANGE
      status: tested
      nodeid: tests/test_random_api.py::test_random_comb_change
    - scenario: S-DOMAIN-PHYSICAL
      status: not-applicable
      reason: out-of-domain：物理延时/X-Z/亚稳态不属二值 RTL 功能域，无对应动态激励。
    - scenario: S-CONFIG-EXPORTED-4CH
      status: not-applicable
      reason: 静态配置 gap：缺独立配置参数与通道绑定确认，无对应动态输入可取随机。
    - scenario: S-DOMAIN-UPSTREAM-PROTOCOL
      status: not-applicable
      reason: out-of-domain：上游协议合法性由生产者/协议层承接，本 DUT 不检查不保持协议，无本层动态场景。
  review:
    run: results/20261225T114748Z-265952e2
    source: ut_project/docs/spec/verification/MissReadyGen.md
    observation: 全局复核当前签名全量 results/20261225T114748Z-265952e2（seed=1，full_selection=true）：29/29 PASS（13 个基础 API 场景用例、11 个约束随机节点、5
      个 env 自检），0 FAIL / 0 UNCERTAIN。需求对账：MRG-FP-001..005 均为 inferred（derive 模式无独立 owner 文档），各有 active 场景与真实 DUT 独立比较证据（model.predict
      同拍冻结输入期望）；MRG-CONFIG 保持 open。场景矩阵：16 个 active 场景均有对应测试节点并通过；S-FIELD-UNEXPORTED 与 S-CONFIG-EXPORTED-4CH 保持 gap；S-DOMAIN-PHYSICAL
      与 S-DOMAIN-UPSTREAM-PROTOCOL 为 out-of-domain。功能覆盖 functional-coverage.json 报告 coverage=100.0、covered=true，miss_ready_gen.channel/field/independence
      三组及全部覆盖点与交叉均为 100%。静态候选 S-FIELD-ASYM、S-TYPE-WIDTH、S-CONFIG-PORT 保持 unconfirmed，当前签名全量无失败节点故不升级为 rtl。原生覆盖审阅：line 3/5（60%，生效覆盖
      100%，零点仅生成 wrapper 清理 DPI finish hook MissReadyGen_top.sv:273-274，已 justified），toggle 3512/3512（100%），branch not_collected。随机策略
      11 个 tested 节点与 not-applicable 理由在当前全量中核对一致。groups/checkpoints/refine/line_map/random/line_coverage 审计均通过，未见真实缺口与自动汇总结论冲突；inferred/open、gap、out-of-domain
      与 justified 零点仍持续披露，不构成硬件验收通过。
    next_action: 保留 inferred/open 要求、S-FIELD-UNEXPORTED/S-CONFIG-EXPORTED-4CH gap、out-of-domain 场景与原生 line justified 零点披露；待设计
      owner/上游类型 owner 提供独立接口/MissReq 类型/配置参数后再升级依据并扩展场景；当前签名全量可复用于交付报告生成。
```
