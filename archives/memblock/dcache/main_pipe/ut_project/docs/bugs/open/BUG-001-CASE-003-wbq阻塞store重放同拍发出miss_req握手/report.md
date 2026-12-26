
# MainPipe：WBQ 阻塞 store miss 重放拍仍与 replay 响应同拍完成 miss_req 握手 · BUG-001-CASE-003

**项目/版本**：MainPipe 单 DUT UT 工程 ut_project，full run results/20261225T134749Z-f970e336，构建 ID 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf，seed 37646。  

**主题**：合法 store miss 请求在 io_wbq_block_miss_req=1 且 io_miss_req_ready=1 时，S2 拍 io_miss_req_valid=1 与 ready=1 形成一次本应被阻塞的 miss_req 握手，随后 S3 又返回 store_replay_resp。  

**依据**：docs/spec/verification/MainPipe.md S-FP-004-STORE-REPLAY（需求 MP-FP-004，basis=inferred/open）；MainPipe/design__functional-points-main-pipe.md MP-FP-004；受验 RTL MainPipe/MainPipe.scala 第 606、1030、1066-1073 行与 MainPipe/MainPipe.sv 第 3561、3564-3569、4130、9025、9048 行；同轮失败节点诊断。derive 模式没有启动时已提供且未变化的独立输入文件，故依据状态保持 inferred/open。  

**报告状态**：FAIL / open / unconfirmed；未修复，未复验。  

## 1. Bug 概述

对空 set 21、tag 0x555 发起一笔合法 store miss（id=22，vaddr=0x540，addr=0x555540，store_mask=0x2 仅写第 1 字节，store_data 为可区分整行），预置 io_wbq_block_miss_req=1，io_miss_req_ready 保持默认 1。请求被 io_store_req 握手接受后，DUT 在 S2 拍输出 io_miss_req_valid=1；由于 ready=1，同一上升沿构成一次 miss_req 握手。测试随后在 S3 看到 io_store_replay_resp_valid=1 且 bits_id=22（replay 响应本身已断言通过）。规范 S-FP-004-STORE-REPLAY 要求 WBQ 阻塞期间只产生 replay 响应、io_miss_req 无 valid && ready 握手。首错为 tests/test_basic_api.py:689 的断言失败：实测 io_miss_req_valid=1 且 io_miss_req_ready=1。其影响是同一 store miss 既被重放给 Sbuffer，又向 MissQueue 完成一次 miss_req 交付。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | MainPipe 顶层 S2 miss/replay 路径（io_miss_req 与 io_store_replay_resp） |
| 触发条件 | 空行 store miss 被 io_store_req 握手接受；io_wbq_block_miss_req=1 且 io_miss_req_ready=1 持续有效 |
| 直接错误 | 期望 WBQ 阻塞拍 io_miss_req_valid && io_miss_req_ready 为 0；实测 io_miss_req_valid=1、io_miss_req_ready=1 |
| 受影响机制 | WBQ 阻塞 miss 请求时 replay 与 miss_req 交付的互斥 |
| 最终现象 | S2 出现 io_miss_req 握手，S3 同时出现 id=22 的 store_replay_resp |
| Bug 类型 | 设计接口行为与候选规范不一致；需求依据为 inferred/open 且本轮未采集到原始波形，保留 unconfirmed |
| 修复原则 | WBQ 阻塞触发 replay 时不得同时完成 miss_req 握手；需接口负责人先确认 io_wbq_block_miss_req 与 io_miss_req.valid/ready 的合同 |

## 3. 相关硬件架构

MainPipe 顶层从 Sbuffer 经 io_store_req（valid/ready 与 bits_addr[47:0]、bits_vaddr[49:0]、bits_data[511:0]、bits_mask[63:0]、bits_id[5:0]）接收 store 请求；S2 将 miss 请求经 io_miss_req（valid/ready 与 bits_source/cmd/addr/vaddr/store_data/store_mask/id 等）送 MissQueue；io_wbq_block_miss_req 是来自 WBQ 的 1-bit 阻塞输入；io_store_replay_resp（valid 与 bits_id[5:0]）是无 ready 的单拍响应。按 docs/spec/verification/MainPipe.md 第 2.2 节，带 ready 的 io_miss_req 在 valid && ready 的 posedge clock 记一次交付；无 ready 的 io_store_replay_resp 仅以 valid 在对应拍表达单拍事件。测试环境在下降沿取得整拍引脚快照并在随后的上升沿对齐事件；本轮未生成原始波形（见第 13 节）。

## 4. 正常行为与规范依据

docs/spec/verification/MainPipe.md 的 S-FP-004-STORE-REPLAY 规定：分别驱动 io_miss_req_ready=0 与 io_wbq_block_miss_req=1 持续若干拍后释放；反压期间 S2 io_store_replay_resp_valid=1 恰一拍且 bits_id 等于请求 id，io_store_hit_resp_valid=0，io_miss_req 无 valid && ready 握手，无 data_write/meta_write/tag_write；释放后重试请求完成一次 io_miss_req 握手并在 S3 出现一次 store_hit_resp。MainPipe/design__functional-points-main-pipe.md 的 MP-FP-004 也写明 MissQueue 未 ready 或 WBQ 阻塞时 S2 产生 store_replay_resp，此时不产生 store_hit_resp。

按本笔输入推导：io_store_req 握手接受请求；预置 io_wbq_block_miss_req=1、io_miss_req_ready=1；S2 为 WBQ 阻塞 replay 拍。由于握手约定只在 valid && ready 时记一次交付，期望该拍 io_miss_req_valid 为 0（或不存在 valid && ready 事件），只出现 store_replay_resp。依据为候选设计/验证规格，basis=inferred，尚无独立确认输入。

## 5. 当前 RTL 行为

受验 RTL MainPipe/MainPipe.scala 第 606 行：

```scala
val replay = !io.miss_req.ready || io.wbq_block_miss_req
```

第 1030 行：

```scala
io.miss_req.valid := s2_valid && s2_can_go_to_mq
```

第 1066-1067、1071-1073 行：

```scala
val s2_store_replay_event = s2_valid && (s2_can_go_to_mq && replay && s2_req.isStore ||
  s2_grow_perm_fail && s2_isStore && !s2_tag_ce_recovery) || s2_store_hit_replay
val s3_store_replay_from_s2 = RegNext(s2_store_replay_event, false.B)
```

生成的 MainPipe/MainPipe.sv 第 3561 行为 `wire io_miss_req_valid_0 = s2_valid & s2_can_go_to_mq;`，第 3564-3565 行为 `_atomic_replay_resp_valid_T = s2_can_go_to_mq & (~io_miss_req_ready | io_wbq_block_miss_req);`，第 3566-3569 行由该条件与 isStore 生成 s2_store_replay_event，第 4130 行寄存为 s3_store_replay_from_s2，第 9025 行驱动 io_miss_req_valid，第 9048 行驱动 io_store_replay_resp_valid。

用本笔数值解释：io_wbq_block_miss_req=1 使 replay=1，s2_can_go_to_mq 对空行 store miss（s1_pregen_can_go_to_mq = isStore && !hit）为 1，因此 s2_store_replay_event=1 并在下一拍产生 store_replay_resp；同时 io_miss_req.valid = s2_valid && s2_can_go_to_mq = 1，未被 !io.wbq_block_miss_req 或 !replay 门控。io_miss_req_ready=1 使同拍形成 miss_req 握手。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | env.reset() 后 io_wbq_block_miss_req=1（覆盖输入），io_miss_req_ready=1（默认），set 21 为空行；clock/reset 由 env 驱动 | 无在途请求 | 无响应，基线正常 |
| 触发 | io_store_req valid && ready 接受 addr=0x555540、vaddr=0x540、data 可区分整行、mask=0x2、id=22 | 请求进入 S0→S1→S2；S2 中 s2_valid=1、s2_can_go_to_mq=1、replay=1、isStore=1 | 尚未产生 miss_req/replay 输出 |
| 首错（S2 拍） | 同一整拍快照中 io_miss_req_valid=1、io_miss_req_ready=1 | 推断自 RTL：s2_valid=1、s2_can_go_to_mq=1、replay=1 | 期望：无 miss_req valid&&ready；实测：valid=1 且 ready=1 |
| 结果可见（S3 拍） | io_store_replay_resp_valid=1、bits_id=22；无 io_store_hit_resp | 推断自 RTL：s3_store_replay_from_s2 寄存一拍 | 期望的 replay 响应已出现，但前拍非法 miss_req 握手已发生 |

该节点 tests/test_basic_api.py::test_store_miss_wbq_block_replay_then_retry 的 call 阶段在 tests/test_basic_api.py:689 失败：断言为 `assert not (snap.get("io_miss_req_valid", 0) and snap.get("io_miss_req_ready", 0))`，报告 `AssertionError: assert not (1 and 1)`。同轮 cases.json 保留该节点 call 阶段 failure；首错前的断言已通过：replay.id == 22、replay.snapshot["io_store_replay_resp_valid"] == 1、first.responses 中无 store_hit_resp，说明 replay 响应身份已比较且首个偏差是该拍 miss_req 握手。

## 7. 设计意图与边界

WBQ 阻塞 miss 请求时，本层应只让 Sbuffer 收到一次 replay 响应并重试；不得同时把同一请求交给 MissQueue。邻近控制是同文件的 tests/test_basic_api.py::test_store_miss_replay_then_retry（io_miss_req_ready=0、wbq_block=0），本轮 full run 为 PASS：replay 响应出现且无 miss_req 握手，释放后重试完成 miss_req 握手与 store_hit_resp。同组测试 tests/test_scenario_templates.py::test_amo_replay_then_retry_completes[wbq_block] 在 AMO 路径观察到同类现象（同轮登记 BUG-001-CASE-004，unconfirmed），两例共享 BUG-001 号但各自独立复现与结案。若接口合同规定 io_wbq_block_miss_req=1 只能与 io_miss_req_ready=0 同时出现，则问题在激励组合；当前候选规格 S-FP-004 明确把“驱动 io_wbq_block_miss_req=1 使 miss 未接收”列为独立刺激，因此保留 FAIL 并等待合同裁定，不擅自把 ready 置 0 绕过。

## 8. 故障传播与影响

本层已观察到的违约是端口事件：WBQ 阻塞拍 io_miss_req_valid 与 io_miss_req_ready 同时为 1，而后续拍仍有 store_replay_resp。若下游 MissQueue 在该拍 ready=1 并接收该请求，则同一 store miss 既进入 MissQueue/MSHR 又被 Sbuffer 重放重试，可能导致重复 miss 或写回状态冲突。当前为 MainPipe 单 DUT 测试，未接入真实 MissQueue/WBQ，无法证实下游具体后果；也未观察到重试阶段的写回字段，因为断言在禁止副作用循环首项即失败，后续检查未执行。

## 9. 根因分析

被破坏的不变量是“WBQ 阻塞 replay 与 miss_req 交付互斥”。源码显示 replay 判定（MainPipe.scala:606）包含 io_wbq_block_miss_req，但 io_miss_req.valid（MainPipe.scala:1030）只依赖 s2_valid 与 s2_can_go_to_mq，未受 io_wbq_block_miss_req（或 !replay）约束；当 ready=1、block=1 时 replay=1 且 valid=1，于是同拍既产生 replay 事件又完成 miss_req 握手。区分性证据：同文件 tests/test_basic_api.py::test_store_miss_replay_then_retry（ready=0、block=0）在本轮 full run 为 PASS，说明 replay 响应、monitor 采样与重试路径并非失败来源；wbq_block 参数下 replay 事件能出现（replay=!ready||block 在 ready=1 时只能由 block=1 触发），因此 block 输入确实被采样为 1，失败来自 DUT 同时输出两个事件。尚未排除的解释是接口合同要求 WBQ 阻塞时下游 ready 必须为 0（此时当前测试的 ready=1 组合不被允许）；这也是本报告保留 unconfirmed 的主要原因之一。另一个缺口是本轮 native DUT 未产生原始波形，无法给出内部节点/寄存器沿前值。

## 10. 修复建议

候选（未应用、未复验）：在 MainPipe/MainPipe.scala 第 1030 行把 miss_req 的 valid 在 WBQ 阻塞时关闭，例如 `io.miss_req.valid := s2_valid && s2_can_go_to_mq && !io.wbq_block_miss_req`；同时核对同一 s2_can_go_to_mq 驱动的 io.wbq_conflict_check.valid（第 1055 行）与 s2_fire/s2_can_go（第 596-597 行）是否需保持重放消费语义，确保请求被 replay 消费而不进入 MissQueue。若合同确认 wbq_block_miss_req 只能与 ready=0 配对，则应修改验证侧激励（在 wbq_block 参数同时置 io_miss_req_ready=0）并在规格中写清，而不是改 RTL。无论哪种修法，必须保持相邻行为：ready=0 时仍只给 replay 响应、无 miss_req 握手；释放后重试完成一次 miss_req 握手与唯一 store_hit_resp，且单字节 mask 合并写回正确。能推翻 RTL 建议的观察：若在 block=1、ready=1 下外部接口合同明确允许 miss_req 握手且由 MissQueue 忽略，则需由接口负责人提供该条款并修改候选规范。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入：wbq_block_miss_req=1, io_miss_req_ready=1, mask=0x2 | S2 io_miss_req_valid=1 且 ready=1，S3 store_replay_resp id=22 | 仅 replay 响应，io_miss_req 无 valid&&ready 握手 | 未复验 |
| 相邻对照：io_miss_req_ready=0（test_store_miss_replay_then_retry） | 同 run PASS：replay 响应出现且无 miss_req 握手 | 保持 PASS | 未复验 |
| 释放后重试 + miss | 断言在 S2 首错停止，未执行到 | 一次 miss_req 握手与唯一 store_hit_resp、单字节写回正确 | 未复验 |

## 12. 结论

本轮 full run results/20261225T134749Z-f970e336（full_selection=true，seed 37646）101 个用例中 99 PASS、2 FAIL；本例失败节点为 tests/test_basic_api.py::test_store_miss_wbq_block_replay_then_retry。事实：在 io_wbq_block_miss_req=1、io_miss_req_ready=1 的 store miss replay 拍，DUT 同时输出 io_miss_req valid&&ready 握手并在后续拍返回 store_replay_resp，违反 S-FP-004-STORE-REPLAY 的候选期望；源码定位到 io_miss_req.valid 未受 block/replay 门控。保留原始 FAIL，分类 unconfirmed：需求依据为 inferred/open，缺少独立确认的 WBQ/miss_req 合同，且本轮未取得原始波形。关闭条件：接口负责人确认 io_wbq_block_miss_req 与 io_miss_req.valid/ready 的合法关系并给出独立条款；按合同修正 RTL 或激励；开启并核对本节点原始波形（含 io_miss_req 与 io_store_replay_resp 窗口）；在修后构建复跑原节点及 ready=0 邻近控制并发布新的 full 证据。同源 BUG-001-CASE-004（AMO 路径）独立复验、独立结案。

## 13. 参考信息

- 当前 full run：results/20261225T134749Z-f970e336（full_selection=true，seed 37646，101 用例：99 PASS / 2 FAIL；构建 ID 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf）。
- 精确节点：tests/test_basic_api.py::test_store_miss_wbq_block_replay_then_retry（call 阶段失败，tests/test_basic_api.py:689）。
- 独立需求/场景：docs/spec/verification/MainPipe.md S-FP-004-STORE-REPLAY（MP-FP-004，basis=inferred/open）；MainPipe/design__functional-points-main-pipe.md MP-FP-004。
- 受验 RTL：MainPipe/MainPipe.scala:606、1030、1066-1073、596-597；MainPipe/MainPipe.sv:3561、3564-3569、4130、9025、9048。
- 原始诊断：results/20261225T134749Z-f970e336/cases.json 中该节点 call failure 与 stdout.log 对应段；本 CASE 目录的 original.log 为同轮日志摘录。
- 波形：本轮 RunToffee(waveforms 默认 true) 未为该节点生成波形，WaveInfo 返回 UT_WAVEFORM_INVALID（Native DUT produced no waveform; check trace build and registration before simulation）；results/20261225T134749Z-f970e336/waveforms/main 为空；因此本报告不含波形取值，也不声称已做内部节点定位。

- 交付波形：本轮未登记本例的 DUT 波形。
- 核验记录：`FAIL` / `unconfirmed`；`results/20261225T134749Z-f970e336`；`tests/test_basic_api.py::test_store_miss_wbq_block_replay_then_retry`；[原运行的本例日志](original.log)。
