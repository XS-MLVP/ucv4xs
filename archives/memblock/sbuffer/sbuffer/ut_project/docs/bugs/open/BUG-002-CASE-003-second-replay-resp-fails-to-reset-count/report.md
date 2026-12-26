
# BUG-002-CASE-003 · Sbuffer：等待期间第二次 replay_resp 未清零 missqReplayCount，重发窗口提前到期

**项目/版本**：Sbuffer 单元验证工程 `ut_project`，全量运行 `results/20261226T071720Z-48d9bea6`，构建 ID `908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8`（RTL `Sbuffer/Sbuffer.sv` SHA-256 `c364738e281c2ebd5ac38b89e09ffa70dd626707273c8cbcb9ddc4e19ae71c0c`）。

**主题**：replay 等待期间再次收到 `replay_resp` 时，`missqReplayCount` 没有被清零而是继续加一，导致重发窗口未重置并在第二次 replay 后约 9 拍提前重发。

**依据**：验证规格 S-RSP-02 / M-RSP-02-COUNT-RESET 与设计规格 FC-RESP-02（basis: inferred，缺独立 DCache 重放合同）；同轮运行 `results/20261226T071720Z-48d9bea6` 的 call 诊断与原始波形 `results/20261226T071720Z-48d9bea6/waveforms/main/dut-26.fst`。

**报告状态**：FAIL / open / unconfirmed；RTL 根因与波形已定位，需求 FC-RESP-02 仍为 inferred，未修复，未复验。

## 1. Bug 概述

复位释放后经端口 0 写入一行（ptag=0x211、vtag=0x311、lane 2、mask=0x3、data=0x00440022），flush 后首个 `dcache.req` 被接受（id=0、addr=0x8440）。在 `dcache.req.ready=0` 下发送第一次 `replay_resp`（id=0），等待 8 拍后 `missqReplayCount_0` 已计到 8；随后在同一行仍等待时发送第二次 `replay_resp`（id=0）。按规范第二次 replay 应把计数清 0 并重置等待窗口，但采样沿后计数从 8 变为 9（期望 0），窗口未重置；此后计数继续递增到 16，在第二次 replay 后第 9 拍（t=123）就提前出现 `dcache.req.valid=1`（id=0、addr=0x8440）。首个偏差是第二次 replay 采样沿后的计数未清零；首个对外可见偏差是 t=123 的提前重发。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | Sbuffer replay 响应处理与 `missqReplayCount` 更新优先级（写回/重发路径） |
| 触发条件 | 行已 inflight 且 `w_timeout=1`，`missqReplayCount` 尚未到 bit4 时再次收到指向同一行的 `replay_resp.valid=1` |
| 直接错误 | 第二次 replay 采样沿后 `missqReplayCount_0` 期望 `00000`，实测 `01001`（由 8 加一为 9） |
| 受影响机制 | replay 计数清零与重发等待窗口重置 |
| 最终现象 | 第二次 replay 后仅 9 拍就出现 `dcache.req.valid=1`（id=0、addr=0x8440），早于清零后应有的 16 拍窗口 |
| Bug 类型 | 设计错误（波形与 RTL 写优先顺序实测/定位）；因独立需求 FC-RESP-02 仅有 inferred 依据，按工具分类保留 unconfirmed |
| 修复原则 | 同一行的 `replay_resp` 采样沿必须清零 `missqReplayCount` 并重置等待窗口，优先级高于同拍递增；单次 replay 重发与 hit_resp 释放行为必须保持 |

## 3. 相关硬件架构

`Sbuffer` 位于 StoreQueue 与 DCache 之间，顶层端口见 `Sbuffer/Sbuffer.sv:46-213`。UT 作为 StoreQueue 驱动 `in.req[0/1]`；作为 DCache 驱动 `dcache.req.ready`、`dcache.main_pipe_hit_resp.valid/bits.id`、`dcache.replay_resp.valid/bits.id`。`dcache.replay_resp` 置行的 `w_timeout` 并清零 `missqReplayCount`；等待期间计数递增到 bit4 时产生 replay timeout，经 s0/s1 重发同槽写请求。波形层次前缀为 `TOP.Sbuffer_top.Sbuffer`。预期仅依赖规范中的清零/窗口语义，不读取 DUT 内部计数作为答案。

## 4. 正常行为与规范依据

设计规格 `ut_project/docs/spec/design/Sbuffer.md:332-341` 的 FC-RESP-02（basis: inferred）规定：`replay_resp.valid=1` 且 id 指向 inflight 行 k 时，将 k 行 `w_timeout` 置 1、`missqReplayCount` 清 0；之后每拍在 `w_timeout && state_inflight` 且计数未到 bit4 时递增，计到 16（bit4=1）产生 replay timeout 并经 s0/s1 重发同槽写请求（payload 与首次一致）；期间再次 `replay_resp` 重新清零计数；最终由 hit_resp 释放。验证规格 `ut_project/docs/spec/verification/Sbuffer.md:231-251` 的 M-RSP-02-COUNT-RESET 要求“等待期间再次 replay_resp 清零计数并重置重发窗口”；S-RSP-02（526-534 行）要求第二次 replay 后窗口重置。

本笔合法前态与触发：复位释放；`in.req[0]` 接受 ptag=0x211、vtag=0x311、lane 2、mask=0x3、data=0x00440022；flush 后首请求被接受（id=0、addr=0x8440）；`dcache.req.ready=0`；第一次 `replay_resp`（id=0）采样于 t=87；经过 8 个采样沿计数到 8（t=103）；第二次 `replay_resp`（id=0）在 t=105 上升沿采样。按 FC-RESP-02，该沿后计数应为 0，随后至少经过 16 次递增才会产生 bit4 重发，因此测试在第二次 replay 后 12 拍内期望 `dcache.req.valid=0`（12 < 16，不依赖 M-RSP-02-WINDOW 仍开放的精确相位）。缺哪份资料：签核的 DCache 重放响应/超时重试合同（含再次 replay 清零与 `SbufferReplayDelayCycles=16` 拍数口径）。

## 5. 当前 RTL 行为

Chisel 源码 `Sbuffer/Sbuffer.scala:753-760` 在 `replay_resp.fire` 时写 `missqReplayCount(replay_resp_id) := 0.U` 与 `w_timeout := true.B`，但同文件 `:763-766` 后面又对每个槽写：

```scala
when(stateVec(i).w_timeout && stateVec(i).state_inflight && !missqReplayCount(i)(MissqReplayCountBits-1)) {
  missqReplayCount(i) := missqReplayCount(i) + 1.U
}
```

Chisel 后写覆盖前写，导致等待期间再次 replay 时递增条件同时成立，清零被覆盖。生成 RTL `ut_project/dut/Sbuffer/Sbuffer.sv:14094-14097` 固化为 if/else-if：

```verilog
if (stateVec_0_w_timeout & stateVec_0_state_inflight & ~(missqReplayCount_0[4]))
  missqReplayCount_0 <= 5'(missqReplayCount_0 + 5'h1);
else if (_GEN_743)
  missqReplayCount_0 <= 5'h0;
```

其中 `_GEN_743 = io_dcache_replay_resp_valid & io_dcache_replay_resp_bits_id[3:0] == 4'h0`（`Sbuffer.sv:13304-13305`）。按本笔数值，t=105 前 `stateVec_0_w_timeout=1`、`stateVec_0_state_inflight=1`、`missqReplayCount_0=01000`（bit4=0），所以递增分支优先，计数变成 `01001`，`else if (_GEN_743)` 不执行；`stateVec_0_w_timeout` 仍由 `_GEN_743` 保持 1（`Sbuffer.sv:13752`）。之后计数继续递增到 `10000`（t=119），产生 `missqReplayHasTimeOut=1`（`Sbuffer.sv:2627-2667`）并经 s0/s1 在 t=123 输出重发（`Sbuffer.sv:3104-3106`、`:3221-3225`、`:14291-14294`、`:3254`、`:19071`）。波形实测的是计数/状态/端口值；归因到上述写优先顺序属于源码推断。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | 复位释放；`in.req[0]` 接受 ptag=0x211/vtag=0x311/lane2/mask=0x3/data=0x00440022；flush 后首请求被接受 | 槽 0 inflight=1、valid=1；首请求 id=0、addr=0x8440 | 首请求合法接受 |
| 第一次 replay | `req_ready=0`；t=87 上升沿采样 `replay_resp_valid=1`、id=0 | 沿后 `w_timeout=1`、`missqReplayCount_0=00000`；t=89..103 递增到 `01000`（8） | `dcache.req.valid=0`（前 8 拍） |
| 第二次 replay（首错） | t=105 上升沿采样 `replay_resp_valid=1`、id=000000，`req_ready=0` | 期望 `missqReplayCount_0=00000`；实测沿后 `01001`（9），`stateVec_0_w_timeout=1`、`state_valid=1`、`inflight=1` | 该沿 `dcache.req.valid=0`（组合无采样沿；错误先出现在内部计数） |
| 窗口未重置 | 后续 t=107..117 每拍递增：`01010`..`01111`；t=119 到 `10000` | `missqReplayCount_0=10000`（16），`w_timeout=1` | `dcache.req.valid=0` 到 t=121 |
| 结果可见 | t=121 `missqReplayHasTimeOut=1`、`sbuffer_out_s0_valid=1`、`sbuffer_out_s0_fire=1`；t=123 上升沿后 s1 输出 | t=123 沿后 `w_timeout=0`、`s1_valid=1` | 期望第二次 replay 后 12 拍内全 0；实测 t=123 起 `dcache.req.valid=1`、id=0、addr=0x8440（第 9 拍提前重发） |

首个失败比较在测试第 1304 行：`M-RSP-02-COUNT-RESET expected={'early_resend_after_second': [0]*12}, actual={'early_resend_after_second': [0,0,0,0,0,0,0,0,1,1,1,1]}`，首次差异在索引 8（t=123 沿后）。此前 8 拍 `early_valid` 全 0 已通过，说明首次 replay 的初始等待正常。

## 7. 设计意图与边界

必须保持：同一 inflight 行在等待期间每次 `replay_resp` 都必须把 `missqReplayCount` 清 0 并重置窗口，不得让同拍递增覆盖清零。邻近行为不得放宽：单次 replay 后仍须在有限窗口内重发同 payload 请求（M-RSP-02-RESEND 当前 PASS）；replay 后 hit_resp 释放仍须取消后续重发（M-RSP-02-HIT-RELEASE 当前 PASS）；`w_timeout` 置位行为保持不变。精确 16 拍相位仍是开放合同项（M-RSP-02-WINDOW gap），本失败只用“清零后 12 拍内不应重发”判别，不要求精确相位。

## 8. 故障传播与影响

实测传播到顶层 `dcache.req.valid=1`（id=0、addr=0x8440）在第二次 replay 后第 9 拍提前出现；若 `req_ready=1` 会提前向 DCache 发出重发写请求，可能早于 DCache 期望的重放窗口并增加重复写回/竞争。本拍 `req_ready=0`，未观察到实际 fire。本记录只覆盖槽 0、单次等待中第二次 replay；未测多次连续 replay、其他槽号或与 hit_resp 同拍的情形。未验证该问题是否影响其他行或上层协议。

## 9. 根因分析

不变量被破坏：`replay_resp` 事件应清零计数并重置重发等待窗口；实现中同拍递增与清零同时命中，而生成 RTL 把递增放在优先分支，导致清零失效。证据：t=105 沿前计数 `01000`，`replay_resp_valid=1` 且 id 指向同一 inflight 行，沿后计数为 `01001` 而非 `00000`；随后 t=119 到 `10000`，t=121 产生 `missqReplayHasTimeOut`，t=123 端口重发。首错在内部计数（t=105），端口后果在 t=123；可排除测试激励非法（响应在首请求被接受后、id 指向 inflight 行、id[5:4]=0）与采样错误（端口与内部状态同轮原始波形一致）。分类保留 unconfirmed 仅因独立需求 FC-RESP-02 为 inferred（缺签核 DCache 重放合同），并非根因未定位。

## 10. 修复建议

候选（未应用、未复验）：调整 `Sbuffer.scala:753-770` 的写优先顺序，使 `io.dcache.replay_resp.fire` 对应槽的清零具有高于递增的优先级（例如在递增 `when` 中排除 `replay_resp.fire && replay_resp_id == i`，或在 `when(stateVec(i).w_timeout ...)` 条件中加入 `!(io.dcache.replay_resp.fire && replay_resp_id === i.U)`），生成 RTL 对应 `Sbuffer.sv:14094-14097` 把 `else if (_GEN_743)` 提前为 `if (_GEN_743) count <= 0; else if (w_timeout & inflight & ~bit4) count <= count + 1;`。改后本笔 t=105 沿后计数应为 `00000`，t=123 不应出现 `dcache.req.valid`；必须同时保持 M-RSP-02-RESEND 的单次 replay 重发与 M-RSP-02-HIT-RELEASE 的释放行为。若修后单次 replay 不再重发或 hit_resp 后仍有请求，则候选不成立。需求拍数口径仍需 DCache 合同确认。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入（等待中第二次 replay） | t=105 计数 `01001`；t=123（第 9 拍）`dcache.req.valid=1` | t=105 计数 `00000`；第二次 replay 后 12 拍内 `dcache.req.valid=0`，约 16 拍后重发 | 未复验 |
| 相邻对照：单次 replay 重发（M-RSP-02-RESEND） | 当前全量该矩阵项 PASS：有限窗口内重发同 payload | 保持重发与 payload 一致 | 未复验 |
| 相邻对照：replay 后 hit_resp 释放（M-RSP-02-HIT-RELEASE） | 当前全量该矩阵项 PASS：释放后无进一步重发 | 保持释放后无重发 | 未复验 |

## 12. 结论

本节点为正确用例在当前构建上稳定暴露的真实端口违约：第二次 `replay_resp` 未清零计数导致重发窗口未重置、提前重发，具备同轮原始波形与 RTL 写优先语句归因，保留 FAIL。需求 FC-RESP-02 依据仍为 inferred（缺签核 DCache 重放合同），工具按规则要求未确认需求不能标 rtl，因此分类为 unconfirmed；根因已定位到 RTL，待设计 owner 确认合同与修复方向，补齐签核合同后可升级分类；修后在原节点与相邻对照复验通过方可关闭。本例未修改断言或转 PASS。

## 13. 参考信息

- 运行：`results/20261226T071720Z-48d9bea6`（全量选择，seed 431178，构建 ID `908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8`）。
- 精确节点：`tests/test_scenario_templates.py::test_scenario_rsp_02_replay_resend_and_window`。
- 独立需求：`FC-RESP-02`（`ut_project/docs/spec/design/Sbuffer.md:332-341`，basis inferred）；矩阵项 `M-RSP-02-COUNT-RESET`（`ut_project/docs/spec/verification/Sbuffer.md:236-240`）；场景 `S-RSP-02`（同文件 526-534 行）。
- 受验 RTL 定位：`ut_project/dut/Sbuffer/Sbuffer.sv:14094-14097`、`:13304-13305`、`:13752`、`:2627-2667`、`:3104-3106`、`:3221-3225`、`:14291-14294`、`:3254`、`:19071`；`ut_project/dut/Sbuffer/Sbuffer.scala:753-760`、`:763-766`。
- 原始诊断：同轮 `cases.json` 该节点 call 阶段首错 `early_resend_after_second[8]: expected 0, actual 1`；原始波形 `results/20261226T071720Z-48d9bea6/waveforms/main/dut-26.fst`，窗口 [84,126)、游标 105。波形窗口实测值：t=87 `replay_resp_valid=1`、id=0，沿后 `w_timeout=1`、计数 `00000`；t=89..103 计数 `00001`..`01000`；t=105 `clock=1`、`replay_resp_valid=1`、`replay_resp_bits_id=000000`、`req_ready=0`、`req_valid=0`、`req_id=000000`、`req_addr=000000000000000000000000000000001000010001000000`、`missqReplayCount_0=01001`、`stateVec_0_w_timeout=1`、`stateVec_0_state_valid=1`、`stateVec_0_state_inflight=1`、`missqReplayHasTimeOut=0`、`s0_valid=0`、`s0_fire=0`、`s1_valid=0`；t=119 计数 `10000`；t=121 `missqReplayHasTimeOut=1`、`s0_valid=1`、`s0_fire=1`；t=123 `req_valid=1`、`req_id=000000`、`req_addr=000000000000000000000000000000001000010001000000`、`w_timeout=0`、`s1_valid=1`。因分类为 unconfirmed（需求 inferred），本报告不登记 rtl 专用 observation_id，保留上述实测值供复核。
- 复跑：`RunToffee(targets=["tests/test_scenario_templates.py::test_scenario_rsp_02_replay_resend_and_window"])`；本轮未做修后复验。

- 交付波形：[查看波形](/wave/?meta=ut_project/docs/bugs/open/BUG-002-CASE-003-second-replay-resp-fails-to-reset-count/waveform-BUG-002-CASE-003-second-replay-resp-fails-to-reset-count.fst.json)（原轮已采集，未核对采样） · [波形原文件](waveform-BUG-002-CASE-003-second-replay-resp-fails-to-reset-count.fst)
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T071720Z-48d9bea6`；`tests/test_scenario_templates.py::test_scenario_rsp_02_replay_resend_and_window`；[原运行的本例日志](original.log)。
