
# BUG-001-CASE-001 · Sbuffer：hit_resp 释放与 s0 重发同拍竞争时已释放行仍被发出写请求

**项目/版本**：Sbuffer 单元验证工程 `ut_project`，全量运行 `results/20261226T055242Z-ed1af0ec`，构建 ID `908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8`（RTL `Sbuffer/Sbuffer.sv` SHA-256 `c364738e281c2ebd5ac38b89e09ffa70dd626707273c8cbcb9ddc4e19ae71c0c`）。

**主题**：`main_pipe_hit_resp` 与 replay timeout 的 s0 发射在同一上升沿竞争时释放优先未生效，已释放行的写请求被装入 s1 并出现在 `dcache.req.valid`。

**依据**：验证规格 S-RSP-01 / M-RSP-01-S0-RACE 与设计规格 FC-RESP-01（basis: inferred，缺独立 DCache 响应合同）；同轮运行 `results/20261226T055242Z-ed1af0ec` 的 call 诊断与原始波形 `results/20261226T055242Z-ed1af0ec/waveforms/main/dut-14.fst`。

**报告状态**：FAIL / open / unconfirmed；RTL 根因与波形已定位，需求 FC-RESP-01 仍为 inferred，未修复，未复验。

## 1. Bug 概述

复位释放后经端口 0 写入一行（ptag=0x202、vtag=0x303），flush 后首个 `dcache.req` 被接受，行处于 inflight。随后在 `dcache.req.ready=0` 下给出一次 `replay_resp`，等待 17 拍使 replay timeout 候选成立。下一拍同时驱动 `main_pipe_hit_resp.valid=1`（id=0）释放该行。按已记录的规范，释放优先，已释放行不应在同一拍再被发出写请求；但该沿之后 `dcache.req.valid` 仍为 1，且 `id=0`、`addr=0x8080` 正是刚释放行的地址。首个对外偏差是采样沿后 `dcache.req.valid` 期望 0、实测 1。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | Sbuffer 写出流水（s0 候选选择与 s1 输出寄存器）与 `main_pipe_hit_resp` 释放逻辑 |
| 触发条件 | 行已 inflight 且 replay timeout 候选成立（`missqReplayHasTimeOut=1`），在同一上升沿同时置 `hit_resp.valid=1` 指向该槽 |
| 直接错误 | `dcache.req.valid`：期望 0，实测 1；已释放槽的请求被装载到 `sbuffer_out_s1_valid` |
| 受影响机制 | hit_resp 与 s0 发射同拍竞争时的释放优先/取消 |
| 最终现象 | 已释放行仍被发出写请求（`valid=1`、`id=0`、`addr=0x8080`）；本拍 `ready=0`，尚未完成握手 |
| Bug 类型 | 设计错误（端口与内部状态实测确认）；因独立需求 FC-RESP-01 仅有 inferred 依据，按工具分类保留 unconfirmed |
| 修复原则 | 同一槽被 hit_resp 释放时，该沿不得同时把它的写请求装入 s1/输出；正常 hit_resp 释放与无 hit_resp 的 replay 重发必须保持 |

## 3. 相关硬件架构

`Sbuffer` 位于 StoreQueue 与 DCache 之间，顶层端口见 `Sbuffer/Sbuffer.sv:46-213`。UT 作为 StoreQueue 在 `clock` 上升沿驱动 `in.req[0/1].valid` 与 payload；作为 DCache 驱动 `dcache.req.ready`、`dcache.main_pipe_hit_resp.valid/bits.id`、`dcache.replay_resp.valid/bits.id`。内部 s0 组合选择写出候选，`sbuffer_out_s0_fire` 后在上升沿把请求装入 s1 寄存器；`dcache.req.valid` 由 s1 有效位经组合输出。波形层次前缀为 `TOP.Sbuffer_top.Sbuffer`。本笔事务只观察端口与内部 s0/s1/stateVec 信号，不依赖内部槽序作为预期。

## 4. 正常行为与规范依据

设计规格 `ut_project/docs/spec/design/Sbuffer.md:323-331` 的 FC-RESP-01（basis: inferred）规定：`dcache.main_pipe_hit_resp.valid=1` 且 id 指向合法 inflight 行 k 时，采样沿释放第 k 行并清 mask；hit_resp 与 s0 新发射同拍竞争时释放优先。验证规格 `ut_project/docs/spec/verification/Sbuffer.md:221-224` 的 M-RSP-01-S0-RACE 要求“hit_resp 与新 s0 候选同拍竞争时释放优先，已释放行不被同拍重发”，S-RSP-01（517-525 行）要求采样 hit_resp 及随后若干拍确认旧行不可见、不再发写请求。

本笔合法前态与触发：复位释放；`in.req[0]` 接受 ptag=0x202、vtag=0x303、lane 0、mask=0x1、data=0x45；flush 后首个写请求被接受（id=0、addr=0x8080）；`dcache.req.ready=0` 期间发送 `replay_resp`（id=0），等待 17 拍后 replay timeout 候选成立；在同一上升沿驱动 `hit_resp.valid=1`（id=0）。由于释放优先，期望该沿后该行不再有写请求，`dcache.req.valid=0`。该要求缺少签核的 DCache 响应时序合同，依据保持 inferred；已记录的要求语义不依赖内部 PLRU 或槽号。缺哪份资料：DCache/Sbuffer 的 hit_resp 与 replay 响应时序合同（含同拍竞争优先级）。

## 5. 当前 RTL 行为

受验 RTL `ut_project/dut/Sbuffer/Sbuffer.sv` 中，s0 候选有效/发射没有用同拍 hit_resp 屏蔽：

```verilog
// Sbuffer.sv:3221-3225
wire sbuffer_out_s0_valid =
  missqReplayHasTimeOut | _GEN_48[sbuffer_out_s0_evictionIdx]
  & ~_GEN_49[sbuffer_out_s0_evictionIdx] & ~_GEN_50[sbuffer_out_s0_evictionIdx]
  & (sbuffer_state[1] | cohHasTimeOut | need_replace);
wire sbuffer_out_s0_fire = sbuffer_out_s0_valid & sbuffer_out_s1_ready;
```

```verilog
// Sbuffer.sv:14291-14294
sbuffer_out_s1_valid <=
  sbuffer_out_s1_ready ? sbuffer_out_s0_valid : ~perfEvents_5_2 & sbuffer_out_s1_valid;
```

同沿 hit_resp 只清行状态，不清 s0/s1：

```verilog
// Sbuffer.sv:13257-13259, 13746-13751
wire _GEN_727 = io_dcache_main_pipe_hit_resp_valid & io_dcache_main_pipe_hit_resp_bits_id[3:0] == 4'h0;
stateVec_0_state_valid <= ~_GEN_727 & (... | stateVec_0_state_valid);
stateVec_0_state_inflight <= ~_GEN_727 & (_GEN_711 | stateVec_0_state_inflight);
```

Chisel 源码 `Sbuffer/Sbuffer.scala:646-654` 计算 `sbuffer_out_s0_valid/fire`，`:677-684` 在 `sbuffer_out_s0_cango` 时把 `sbuffer_out_s0_valid` 装入 `sbuffer_out_s1_valid` 并置 inflight，`:720-728` 在 hit_resp 时只清该行 valid/inflight。两段在同一上升沿都成立时，后写入的 s1 有效位与行释放同时发生。按本笔数值，槽 0 的 `missqReplayCount_0=10000`、`stateVec_0_w_timeout=1`、`missqReplayHasTimeOut=1` 使 `sbuffer_out_s0_valid=1`、`sbuffer_out_s0_fire=1`（s1 当前为空，`sbuffer_out_s1_ready=1`），所以该沿把槽 0 的请求装入 s1；同一沿 hit_resp 又把槽 0 的 `state_valid/inflight` 清 0。波形实测的是端口与内部寄存器值；把因果归到上述赋值语句属于源码推断。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | 复位释放；`in.req[0]` 接受 ptag=0x202/vtag=0x303/lane0/mask=0x1/data=0x45；flush 后首请求被接受 | 槽 0 inflight=1、valid=1；首请求 id=0、addr=0x8080 | 首请求合法接受 |
| 重放等待 | `dcache.req.ready=0`；`replay_resp.valid=1`（id=0）在 t=107 上升沿采样；等待 17 拍 | `stateVec_0_w_timeout=1`，`missqReplayCount_0` 递增到 16（t=139 起 `10000`） | `dcache.req.valid=0` |
| 同拍竞争（采样前） | t=141-142 组合稳定：`hit_resp.valid` 尚未置 1，`req_ready=0` | `missqReplayHasTimeOut=1`、`sbuffer_out_s0_valid=1`、`sbuffer_out_s0_fire=1`、`s0_evictionIdx=0`、`s1_valid=0`、`s1_ready=1` | `dcache.req.valid=0`（组合逻辑，无采样沿） |
| 触发及首错 | t=143 上升沿：`hit_resp.valid=1`、`hit_resp.id=0`，同时 `req_ready=0`、`s0_fire=1` | 该沿同时：hit_resp 清 `stateVec_0_state_valid/inflight` 为 0；`sbuffer_out_s1_valid` 装入 1，`s1_evictionIdx=0` | 期望 `dcache.req.valid=0`；实测 t=143 沿后 `dcache.req.valid=1`、`id=000000`、`addr=0x8080` |
| 结果可见 | 同一上升沿后的端口快照 | `stateVec_0_state_valid=0`、`stateVec_0_state_inflight=0`、`sbuffer_out_s1_valid=1` | 已释放行被重发到写请求端口 |

首个失败比较在测试第 1044 行：`M-RSP-01-S0-RACE expected={'valid_after_release': 0}, actual={'valid_after_release': 1}`。该用例先比较端口 ready（通过）再比较 valid，首错为沿后 valid。

## 7. 设计意图与边界

必须保持：hit_resp 指向某 inflight 槽时，该行在采样沿后不可见、不再被写出；若同一拍该槽又成为 replay timeout s0 候选，释放优先，不能把已释放请求装入 s1。邻近行为不得放宽：没有 hit_resp 时 replay timeout 仍须在有限窗口后重发同一行；普通 hit_resp 释放后 forward 不再命中且空信号正确。上游 DCache 是否允许 hit_resp 与 replay timeout 竞争由接口合同承接，本层已记录的要求要求释放优先。

## 8. 故障传播与影响

实测传播到顶层 `dcache.req.valid=1`、`id=0`、`addr=0x8080`，且该行状态已清 0；若下游 `req_ready` 为 1，该请求会被 DCache 接受为一次新的写请求，可能对已释放行重复写回。本拍 `req_ready=0`，只观察到 valid 与 payload，未观察到实际 fire；本记录只覆盖槽 0、单次 replay timeout 与单次 hit_resp 竞争，未测其他槽号或连续竞争。没有证据表明其他写出路径同样受影响。

## 9. 根因分析

不变量被破坏：hit_resp 释放某槽后，该槽不得在释放沿同时进入 s1 写请求流水。波形显示释放前 `s0_fire=1`（t=141-142），释放沿后 `stateVec_0_state_valid/inflight=0` 但 `s1_valid=1`、`dcache.req.valid=1`，且 id/addr 与刚释放行一致；因此不是 monitor 或比较器误采样，也不是 s1 旧值残留（s1 在 t=141 前为 0）。RTL 中 s0_valid/fire 未引用 hit_resp，s1 装载与 hit_resp 清状态在同一沿并行，能解释首错。剩余待设计确认：应在 s0 发射条件中加同槽 hit_resp 屏蔽，还是在 hit_resp 沿清 s1；两者对正常重发路径的影响需成对复验。分类保留 unconfirmed 仅因独立需求 FC-RESP-01 为 inferred（无签核 DCache 响应时序合同），并非根因未定位。

## 10. 修复建议

候选（未应用、未复验）：在 `Sbuffer.scala:646-654`（对应生成 RTL `Sbuffer.sv:3221-3225`）把同槽 hit_resp 纳入 s0 有效/发射屏蔽，例如当 `io.dcache.main_pipe_hit_resp.valid && id[3:0]==sbuffer_out_s0_evictionIdx` 时不产生 `sbuffer_out_s0_valid/fire`；或在 hit_resp 命中 s1 槽时同步清除 `sbuffer_out_s1_valid`。该改动应使本笔 t=143 沿后 `dcache.req.valid=0`，同时保持无 hit_resp 的 replay timeout 重发（M-RSP-02-RESEND）与普通 hit_resp 释放（M-RSP-01-RELEASE）不变。若设计认为 hit_resp 与 replay timeout 同拍不可能由父块产生，需给出独立接口时序合同并由设计 owner 裁定；在此之前按已记录要求保留 FAIL。若修后无 hit_resp 的重发不再出现，或普通释放后 forward 仍命中，则候选不成立。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入（replay timeout 与 hit_resp 同沿） | t=143 沿后 `dcache.req.valid=1`、id=0、addr=0x8080 | `dcache.req.valid=0`，已释放行不再发出 | 未复验 |
| 相邻对照：普通 hit_resp 释放（M-RSP-01-RELEASE） | 当前全量该矩阵项 PASS：释放后 valid 保持 0、forward mask=0 | 保持释放后不可见 | 未复验 |
| 相邻对照：无 hit_resp 的 replay timeout 重发（M-RSP-02-RESEND） | 当前全量该矩阵项 PASS：有限窗口内重发同 payload | 保持重发 | 未复验 |

## 12. 结论

本节点为正确用例在当前构建上稳定暴露的真实端口违约：已释放行的写请求被同沿 s0 发射装入 s1 并在顶层 valid 输出，具备同轮原始波形与 RTL 语句归因，保留 FAIL。需求 FC-RESP-01 依据仍为 inferred（缺独立 DCache/Sbuffer 响应时序合同），工具按规则要求未确认需求不能标 rtl，因此分类为 unconfirmed；根因已定位到 RTL，待设计 owner 确认时序前提及修复方向，补齐签核合同后可升级分类；修后在原节点与相邻对照复验通过方可关闭。本例未修改断言或转 PASS。

## 13. 参考信息

- 运行：`results/20261226T055242Z-ed1af0ec`（全量选择，seed 431178，构建 ID `908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8`）。
- 精确节点：`tests/test_scenario_templates.py::test_scenario_rsp_01_hit_release_and_reallocation`。
- 独立需求：`FC-RESP-01`（`ut_project/docs/spec/design/Sbuffer.md:323-331`，basis inferred）；矩阵项 `M-RSP-01-S0-RACE`（`ut_project/docs/spec/verification/Sbuffer.md:221-224`）；场景 `S-RSP-01`（同文件 517-525 行）。
- 受验 RTL 定位：`ut_project/dut/Sbuffer/Sbuffer.sv:3221-3225`、`:13257-13259`、`:13746-13751`、`:14291-14294`、`:3254`；`ut_project/dut/Sbuffer/Sbuffer.scala:646-654`、`:677-684`、`:720-728`。
- 原始诊断：同轮 `cases.json` 该节点 call 阶段首错 `valid_after_release: expected 0, actual 1`；原始波形 `results/20261226T055242Z-ed1af0ec/waveforms/main/dut-14.fst`，窗口 [139,144)、游标 143。波形窗口实测值：t=141-142 `missqReplayHasTimeOut=1`、`sbuffer_out_s0_valid=1`、`sbuffer_out_s0_fire=1`、`s0_evictionIdx=0`、`s1_valid=0`；t=143 `clock=1`、`hit_resp_valid=1`、`hit_resp_id=000000`、`req_valid=1`、`req_id=000000`、`req_addr=000000000000000000000000000000001000000010000000`、`stateVec_0_state_valid=0`、`stateVec_0_state_inflight=0`、`s1_valid=1`、`s1_evictionIdx=0000`。因分类为 unconfirmed（需求 inferred），本报告不登记 rtl 专用 observation_id，保留上述实测值供复核。
- 复跑：`RunToffee(targets=["tests/test_scenario_templates.py::test_scenario_rsp_01_hit_release_and_reallocation"])`；本轮未做修后复验。

- 交付波形：[查看波形](/wave/?meta=ut_project/docs/bugs/open/BUG-001-CASE-001-hit-resp-s0-race-reissues-released-row/waveform-BUG-001-CASE-001-hit-resp-s0-race-reissues-released-row.fst.json)（原轮已采集，未核对采样） · [波形原文件](waveform-BUG-001-CASE-001-hit-resp-s0-race-reissues-released-row.fst)
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T055242Z-ed1af0ec`；`tests/test_scenario_templates.py::test_scenario_rsp_01_hit_release_and_reallocation`；[原运行的本例日志](original.log)。
