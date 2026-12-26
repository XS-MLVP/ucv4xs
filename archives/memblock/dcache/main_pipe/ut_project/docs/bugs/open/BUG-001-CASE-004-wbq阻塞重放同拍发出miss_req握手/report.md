
# MainPipe：WBQ 阻塞 miss 请求时仍与重放响应同拍发出 miss_req 握手 · BUG-001-CASE-004

**项目/版本**：MainPipe 单 DUT UT 工程 ut_project，full run results/20261225T134749Z-f970e336，构建 ID 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf，seed 37646。  

**主题**：合法 AMO miss 请求在 io_wbq_block_miss_req=1 且 io_miss_req_ready=1 时，DUT 在返回 atomic_resp(miss=1,replay=1) 的同一拍仍令 io_miss_req_valid=1，构成一次本应被阻塞的 miss_req 握手。  

**依据**：docs/spec/verification/MainPipe.md S-FP-006-AMO-REPLAY（需求 MP-FP-006，basis=inferred/open）；MainPipe/design__functional-points-main-pipe.md MP-FP-006；受验 RTL MainPipe/MainPipe.scala 第 606、1030、1115-1116 行与 MainPipe/MainPipe.sv 第 3561、3564-3565 行；同轮失败节点诊断。derive 模式没有启动时已提供且未变化的独立输入文件，故依据状态保持 inferred/open。  

**报告状态**：FAIL / open / unconfirmed；未修复，未复验。  

## 1. Bug 概述

对空 set 23、way 2、tag 0x34 发起一笔合法 AMO miss（M_XADD，word_idx=0，amo_data=0x111，amo_mask=0xFF），并预置 io_wbq_block_miss_req=1（io_miss_req_ready 保持默认 1）。S2 拍 DUT 同时给出 io_atomic_resp_valid=1（bits_miss=1、bits_replay=1、bits_data=0、bits_source=2）与 io_miss_req_valid=1，而 io_miss_req_ready=1，按握手约定在同一上升沿形成一次 miss_req 交付。规范期望该拍只有 replay 响应、不得出现 io_miss_req 的 valid && ready 握手；实际同时发生。其影响是同一请求既被重放给 LSU，又向 MissQueue 完成一次 miss_req 握手。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | MainPipe 顶层 S2 重放/miss 请求路径（io_miss_req 与 io_atomic_resp） |
| 触发条件 | 空行 AMO miss 请求被 io_atomic_req 握手接受；io_wbq_block_miss_req=1 且 io_miss_req_ready=1 持续有效 |
| 直接错误 | replay 拍期望 io_miss_req_valid && io_miss_req_ready 为 0；实测 io_miss_req_valid=1、io_miss_req_ready=1 |
| 受影响机制 | WBQ 阻塞 miss 请求时的 replay 与 miss_req 交付互斥 |
| 最终现象 | 同拍 io_atomic_resp(miss=1,replay=1,data=0,source=2) 与 io_miss_req 握手同时出现 |
| Bug 类型 | 设计接口行为与候选规范不一致；需求依据为 inferred/open 且未采集到原始波形，保留 unconfirmed |
| 修复原则 | 当 replay 由 WBQ 阻塞触发时，不得同时完成 miss_req 握手；需先由接口负责人确认 wbq_block_miss_req 与 miss_req.valid/ready 的合同 |

## 3. 相关硬件架构

MainPipe 顶层从 LSU 经 io_atomic_req（valid/ready 与 bits_cmd/addr/vaddr/word_idx/amo_data/amo_mask/amo_cmp）接收原子请求；S2 将 miss 请求经 io_miss_req（valid/ready 与 bits_source/cmd/addr/vaddr/word_idx/amo_data/amo_mask/amo_cmp/id 等，宽度分别为 4/5/48/50/3/128/16/128/6 bit）送 MissQueue；io_wbq_block_miss_req 是来自 WBQ 的 1-bit 阻塞输入；io_atomic_resp（valid 与 bits_source[4]/data[128]/miss[1]/replay[1]/id[6]）返回 LSU。按 docs/spec/verification/MainPipe.md 第 2.2 节，带 ready 的 io_miss_req 在 valid && ready 的 posedge clock 记一次交付；无 ready 的 io_atomic_resp 仅以 valid 在对应拍表达单拍事件。测试环境在下降沿取得整拍引脚快照并在随后的上升沿对齐事件；本轮未生成原始波形（见第 13 节）。

## 4. 正常行为与规范依据

docs/spec/verification/MainPipe.md 的 S-FP-006-AMO-REPLAY（第 263-269 行）规定：S2 驱动 io_miss_req_ready=0 或 io_wbq_block_miss_req=1 使 miss 未被接收；反压拍 io_atomic_resp_valid=1 恰一拍且 bits_miss=1、bits_replay=1、bits_data=0；io_miss_req 无 valid && ready 握手；无 data_write/tag_write/meta_write；释放反压后按 replay 重试同 id 请求并正常走 miss/refill 流程。MainPipe/design__functional-points-main-pipe.md 的 MP-FP-006（第 50-60 行）也写明 MissQueue 反压（io_miss_req_ready=0 或 WBQ 阻塞）时走 replay 路径、由上层重试。

按本笔输入推导：io_atomic_req 握手接受请求；预置 io_wbq_block_miss_req=1、io_miss_req_ready=1；S2 为 replay 拍。由于握手约定只在 valid && ready 时记一次交付，期望在该拍 io_miss_req_valid 为 0（或不存在 valid && ready 事件），只出现 replay 响应。依据为候选设计/验证规格，basis=inferred，尚无独立确认输入。

## 5. 当前 RTL 行为

受验 RTL MainPipe/MainPipe.scala 第 606 行：

```scala
val replay = !io.miss_req.ready || io.wbq_block_miss_req
```

第 1030 行：

```scala
io.miss_req.valid := s2_valid && s2_can_go_to_mq
```

第 1115-1116 行：

```scala
val atomic_replay_resp_valid = s2_valid && (s2_can_go_to_mq && replay ||
  s2_grow_perm_fail && !s2_tag_ce_recovery) && s2_req.isAMO && !s2_req.miss && !s2_req.probe
```

生成的 MainPipe/MainPipe.sv 第 3561 行为 `wire io_miss_req_valid_0 = s2_valid & s2_can_go_to_mq;`，第 3564-3565 行为 `_atomic_replay_resp_valid_T = s2_can_go_to_mq & (~io_miss_req_ready | io_wbq_block_miss_req);`。此外第 556 行的 s2_can_go_to_mq 对无 tag error 的 AMO miss 为 1，第 596-597 行 s2_fire = s2_valid && s2_can_go 使请求在 S2 被消费。

用本笔数值解释：io_wbq_block_miss_req=1 使 replay=1，因此 atomic_replay_resp_valid=1（S2 拍产生 miss=1/replay=1 响应）；同时 io_miss_req.valid = s2_valid && s2_can_go_to_mq = 1，且它未被 !io.wbq_block_miss_req 或 !replay 门控。由于 io_miss_req_ready=1，io_miss_req 在同拍出现 valid && ready 握手。s2_fire 也消费了该请求，请求不会留在流水线等待。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | env.reset() 后 io_wbq_block_miss_req=1（覆盖输入），io_miss_req_ready=1（默认），set 23 为空行；clock/reset 由 env 驱动 | 无在途请求 | 无响应，基线正常 |
| 触发 | io_atomic_req valid && ready 接受 cmd=CMD_M_XADD(8)、vaddr=0x5C0、addr=0x345C0（tag=0x34）、word_idx=0、amo_data=0x111、amo_mask=0xFF、amo_cmp=0 | 请求进入 S0→S1→S2；S2 中 s2_valid=1、s2_can_go_to_mq=1、replay=1 | 尚未产生 miss_req/replay 输出 |
| 首错（S2 拍） | 同一整拍快照中 io_miss_req_valid=1、io_miss_req_ready=1；io_atomic_resp_valid=1、bits_miss=1、bits_replay=1、bits_data=0、bits_source=2 | 推断自 RTL：s2_valid=1、s2_can_go_to_mq=1、replay=1、s2_req.isAMO=1、!s2_req.miss、!s2_req.probe | 期望：仅 replay 响应且无 miss_req valid&&ready；实测：两者同拍出现（断言 assert not (1 and 1) 失败） |

该节点 tests/test_scenario_templates.py::test_amo_replay_then_retry_completes[wbq_block] 的 call 阶段在 tests/test_scenario_templates.py:485 失败：断言为 `assert not (observed.get("io_miss_req_valid", 0) and observed.get("io_miss_req_ready", 0))`，报告 `AssertionError: assert not (1 and 1)`。同一快照的 io_atomic_resp_valid/bits_miss/bits_replay/bits_data/bits_source 断言（第 464-468 行）已先通过，说明这些值与本例断言失败的 observed 来自同一 replay 快照；此处是接口/比较器可见的首个错误，没有波形可进一步定位内部寄存器时序。同轮 cases.json 保留该节点 call 阶段 failure，本 CASE 目录 original.log 为同轮日志摘录。

## 7. 设计意图与边界

WBQ 阻塞 miss 请求时，本层应只让 LSU 收到一次 replay 响应并由 LSU 重试；不得同时把同一请求交给 MissQueue。邻近控制是同一用例的 [miss_ready_low] 参数：io_miss_req_ready=0 时 replay 响应出现且无 miss_req 握手，本轮为 PASS。若接口合同规定 io_wbq_block_miss_req=1 只能与 io_miss_req_ready=0 同时出现，则问题在激励组合；当前候选规格 S-FP-006-AMO-REPLAY 明确把“驱动 io_wbq_block_miss_req=1 使 miss 未接收”列为独立刺激，因此保留 FAIL 并等待合同裁定，不擅自把 ready 置 0 绕过。

## 8. 故障传播与影响

本层已观察到的违约是端口事件：S2 replay 拍 io_miss_req_valid 与 io_miss_req_ready 同时为 1，且 io_atomic_resp 的 replay 响应同时有效。若下游 MissQueue 在该拍 ready=1 并接收该请求，则请求既进入 MissQueue/MSHR 又被 LSU 重放重试，可能导致重复 miss/原子操作或状态冲突。当前为 MainPipe 单 DUT 测试，未接入真实 MissQueue/WBQ，无法证实下游具体后果；也未观察到 data_write/tag_write/meta_write 是否在该拍为 0，因为断言在循环首项即失败，后续检查未执行。

## 9. 根因分析

被破坏的不变量是“replay 与 miss_req 交付互斥”。源码显示 replay 判定（MainPipe.scala:606）包含 io_wbq_block_miss_req，但 io_miss_req.valid（MainPipe.scala:1030）只依赖 s2_valid 与 s2_can_go_to_mq，未受 io_wbq_block_miss_req（或 !replay）约束；当 ready=1、block=1 时 replay=1 且 valid=1，于是同拍既产生 replay 响应又完成 miss_req 握手。区分性证据：同用例 [miss_ready_low]（ready=0，block=0）在同一 run 为 PASS，说明 replay 响应本身和 monitor 采样并非失败来源；wbq_block 参数下 replay 响应能出现（replay=!ready||block 在 ready=1 时只能由 block=1 触发），因此 block 输入确实被采样为 1，失败来自 DUT 同时输出两个事件。尚未排除的解释是接口合同要求 WBQ 阻塞时下游 ready 必须为 0（此时当前测试的 ready=1 组合不被允许）；这也是本报告保留 unconfirmed 的主要原因之一。另一个缺口是本轮 native DUT 未产生原始波形，无法给出内部节点/寄存器沿前值。

## 10. 修复建议

候选（未应用、未复验）：在 MainPipe/MainPipe.scala 第 1030 行把 miss_req 的 valid 在 WBQ 阻塞时关闭，例如 `io.miss_req.valid := s2_valid && s2_can_go_to_mq && !io.wbq_block_miss_req`；同时核对同一 s2_can_go_to_mq 驱动的 io.wbq_conflict_check.valid（第 1055 行）与 s2_fire/s2_can_go（第 596-597 行）是否需保持重放消费语义，确保请求被 replay 消费而不进入 MissQueue。若合同确认 wbq_block_miss_req 只能与 ready=0 配对，则应修改验证侧激励（在 wbq_block 参数同时置 io_miss_req_ready=0）并在规格中写清，而不是改 RTL。无论哪种修法，必须保持 [miss_ready_low] 与释放后重试+refill 的相邻行为：ready=0 时仍只给 replay 响应、无 miss_req 握手；释放后重试完成一次 miss_req 握手、唯一 atomic_resp 与正确写回。能推翻 RTL 建议的观察：若在 block=1、ready=1 下外部接口合同明确允许 miss_req 握手且由 MissQueue 忽略，则需由接口负责人提供该条款并修改候选规范。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入：wbq_block_miss_req=1, io_miss_req_ready=1 | S2 同拍 io_atomic_resp(miss=1,replay=1,data=0,source=2) 与 io_miss_req valid&&ready=1 | 仅 replay 响应，io_miss_req 无 valid&&ready 握手 | 未复验 |
| 相邻对照：io_miss_req_ready=0（[miss_ready_low]） | 同 run PASS：replay 响应出现且无 miss_req 握手 | 保持 PASS | 未复验 |
| 释放后重试 + refill（wbq_block 参数后半段） | 断言在 S2 首错停止，未执行到 | 一次 miss_req 握手、唯一 atomic_resp 与 ALU 写回 | 未复验 |

## 12. 结论

本轮 full run results/20261225T134749Z-f970e336（full_selection=true，seed 37646）101 个用例中 99 PASS、2 FAIL；失败节点为 tests/test_scenario_templates.py::test_amo_replay_then_retry_completes[wbq_block]。事实：在 io_wbq_block_miss_req=1、io_miss_req_ready=1 的 AMO miss replay 拍，DUT 同时输出 replay 响应和 io_miss_req valid&&ready 握手，违反 S-FP-006-AMO-REPLAY 的候选期望；源码定位到 io_miss_req.valid 未受 block/replay 门控。保留原始 FAIL，分类 unconfirmed：需求依据为 inferred/open，缺少独立确认的 WBQ/miss_req 合同，且本轮未取得该节点原始波形。关闭条件：接口负责人确认 io_wbq_block_miss_req 与 io_miss_req.valid/ready 的合法关系并给出独立条款；按合同修正 RTL 或激励；开启并核对本节点原始波形（含 io_miss_req 与 io_atomic_resp 同拍窗口）；在修后构建复跑原节点及 [miss_ready_low] 邻近控制并发布新的 full 证据。同源 BUG-001-CASE-003（store 路径）独立复验、独立结案。

## 13. 参考信息

- 当前 full run：results/20261225T134749Z-f970e336（full_selection=true，seed 37646，101 用例：99 PASS / 2 FAIL；构建 ID 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf）。
- 精确节点：tests/test_scenario_templates.py::test_amo_replay_then_retry_completes[wbq_block]（call 阶段失败，tests/test_scenario_templates.py:485）。
- 独立需求/场景：docs/spec/verification/MainPipe.md S-FP-006-AMO-REPLAY（MP-FP-006，basis=inferred/open）；MainPipe/design__functional-points-main-pipe.md MP-FP-006。
- 受验 RTL：MainPipe/MainPipe.scala:606、1030、1115-1116、556、596-597；MainPipe/MainPipe.sv:3561、3564-3565。
- 原始诊断：results/20261225T134749Z-f970e336/cases.json 中该节点的 call failure 与 stdout.log 对应段；本 CASE 目录的 original.log 为同轮日志摘录。
- 波形：本轮 RunToffee(waveforms 默认 true) 未为该节点生成波形，WaveInfo 返回 UT_WAVEFORM_INVALID（Native DUT produced no waveform; check trace build and registration before simulation）；results/20261225T134749Z-f970e336/waveforms/main 为空；因此本报告不含波形取值，也不声称已做内部节点定位。

- 交付波形：本轮未登记本例的 DUT 波形。
- 核验记录：`FAIL` / `unconfirmed`；`results/20261225T134749Z-f970e336`；`tests/test_scenario_templates.py::test_amo_replay_then_retry_completes[wbq_block]`；[原运行的本例日志](original.log)。
