
# Arbiter3_StoreStageIO 场景实现与定向运行记录

## 运行基线

- 定向运行：`results/20261226T050447Z-5e6b87c8`
- 种子：112514（声明的原生种子；各节点记录在 cases.json）
- 原生构建：Verilator 包 `ut_project/dut/Arbiter3_StoreStageIO`（本批沿用 6.1 构建，未改动 RTL）
- 选择：`tests/test_basic_api.py::test_basic_api_priority_in0` 与 `tests/test_scenario_templates.py` 全部 8 个 scenario 用例
- 结果：9/9 PASS，0 FAIL，0 ERROR；41 个 planned 矩阵单元均在本批定向运行中由 `ut_check` 比较并通过（M-PRIORITY-10 同时在 api 与 priority 场景节点比较）

## 逐场景汇总

| 场景 | 需求 | 用例 nodeid | 实际比较矩阵单元 | 结果 |
|---|---|---|---|---|
| S-PRIORITY | R-PRIORITY | tests/test_basic_api.py::test_basic_api_priority_in0; tests/test_scenario_templates.py::test_scenario_priority | M-PRIORITY-00/01/10/11 | PASS |
| S-READY | R-READY-BACKPRESSURE | tests/test_scenario_templates.py::test_scenario_ready | M-READY-IN0-LOW, M-READY-IN0-HIGH, M-READY-IN0-ACCEPT, M-READY-IN1-HANDSHAKE | PASS |
| S-IN0-PASS | R-PASSTHROUGH-IN0 | tests/test_scenario_templates.py::test_scenario_in0_pass | M-IN0-PASS-FIELDS, M-IN0-PASS-SYNTH-SSID, M-IN0-PASS-SYNTH-SET, M-IN0-PASS-BOUNDARY | PASS |
| S-IN1-PASS | R-PASSTHROUGH-IN1 | tests/test_scenario_templates.py::test_scenario_in1_pass | M-IN1-PASS-FIELDS, M-IN1-PASS-INSTRTYPE, M-IN1-PASS-EXCV19, M-IN1-PASS-BOUNDARY | PASS |
| S-ISOLATION | R-ISOLATION-GATED | tests/test_scenario_templates.py::test_scenario_isolation | M-ISOL-FLIP-IN0SEL/IN1SEL/BUBBLE, 11 个 M-ISOL-GATED-* | PASS |
| S-BUBBLE | R-BUBBLE | tests/test_scenario_templates.py::test_scenario_bubble | M-BUBBLE-CTRL, M-BUBBLE-ENTRANCE, M-BUBBLE-CONST-NONZERO, M-BUBBLE-CONST-ZERO | PASS |
| S-COMB | R-COMB-NO-STATE | tests/test_scenario_templates.py::test_scenario_comb | M-COMB-REPEAT, M-COMB-ALTERNATE, M-COMB-PAYLOAD-CHANGE | PASS |
| S-OBS | R-OBS-IN1-FIELDS | tests/test_scenario_templates.py::test_scenario_obs | M-OBS-IN1-INSTRTYPE, M-OBS-IN1-EXCV19, M-OBS-IN0-SSID, M-OBS-IN0-SET | PASS |

## 判据与依据边界

- 期望值来自 `ut_project/env/__init__.py` 的独立组合参考模型（仅由采样输入快照与候选规格规则求值，不读取 DUT 输出或内部状态）及各场景测试内的显式真值表/门控规则；实际值均来自同一次稳定组合求值的真实 DUT 快照。
- 本任务资料模式为 `derive`，`UTProject(inspect)` 返回 `documents: {}`：6 条要求为 `inferred`，R-BUBBLE 与 R-OBS-IN1-FIELDS 为 `open`。因此本表 PASS 表示“按候选规格判据在本次构建的实测结果”，不等同于交付 A 的硬件通过，也不关闭 M-BUBBLE-CONTRACT 与 M-OBS-CONSUMER-CONTRACT 两个 gap。
- S-BUBBLE 常量与 S-OBS 缺失端口字段观察仅作为生成实现表征/端口清单对账记录，保持 open；需独立设计合同或消费者合同确认后方可升级为已确认要求。
- 功能覆盖（本轮目标 run functional-coverage.json）：98.98%（未完全覆盖）；仅 arbitration.stimulus_mode 的 `random_bernoulli` bin 未命中，其余已声明 bin 均命中。该 bin 属于后续随机用例阶段范围，本批不通过修改覆盖定义消除缺口。

## 未验证范围

- 全量回归与全量验收留给父阶段。
- 随机 Bernoulli 合法激励序列与覆盖 bin 尚未在本阶段实现。
- 独立设计合同与消费者合同缺失，所有 inferred/open 要求的架构确认仍未关闭。
