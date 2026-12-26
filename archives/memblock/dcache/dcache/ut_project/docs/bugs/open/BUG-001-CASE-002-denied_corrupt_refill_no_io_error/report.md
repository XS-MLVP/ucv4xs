
# BUG-001-CASE-002 · DCache：D 通道 denied/corrupt refill 未产生 io_error_valid 事件（当前全量复现）

**项目/版本**：DCache（受验顶层 `DCache/DCache.sv`，构建 `ut_project/dut/DCache`，native build_id `a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311`）

**主题**：合法 load/atomics miss 的 D 通道 GrantData 注入 denied/corrupt 后，响应错误位已正确回传，但 io_error_valid 始终不产生错误事件。

**依据**：验证规格 S-ERR-REFILL 与设计规格 DC-R-014（均 inferred/open）；OBS-09 明确 errorPaddr/severity/errorSource 与 BEU 消费合同待确认；当前签名全量 results/20261226T043012Z-eba986db 的 call 诊断与同轮波形。

**报告状态**：FAIL / open / unconfirmed；未修复，未复验。

## 1. Bug 概述

在合法冷 miss 上由环境 L2 manager 在 D 通道返回 GrantData 并置 denied 或 corrupt，D 握手（d_valid && d_ready）真实完成后，DUT 的 load 后续响应 tl_error_delayed_tl_denied/corrupt 与 atomics 响应的 tl_error 字段都按注入域置位；但顶层输出 io_error_valid 在该事务窗口内始终为 0，未出现错误事件。按 S-ERR-REFILL 的 planned 期望与 DC-R-014 的候选陈述，D denied/corrupt 应触发 io_error_valid。该偏差在 4 个注入域（load-denied、load-corrupt、atomic-denied、atomic-corrupt）都观察到，首个可见失败是 call 断言 `tests/test_scenario_templates.py:2403` 报告 4 个域均未观察到 io_error_valid。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | DCache 顶层 io_error_valid 输出，内部由 MainPipe 的 ECC 事件信号驱动 |
| 触发条件 | 复位并等待 260 拍后，LSU 发起合法 load/atomics 冷 miss；环境在 D 通道 GrantData 握手时注入 denied=1/corrupt=0 或 denied=0/corrupt=1 |
| 直接错误 | D denied/corrupt 事务窗口内 io_error_valid 期望 1、实测恒为 0（load-denied、load-corrupt、atomic-denied、atomic-corrupt） |
| 受影响机制 | refill denied/corrupt 到 io_error 错误上报事件的传播 |
| 最终现象 | 响应错误位正确，但顶层没有 io_error_valid 错误事件；测试 call 断言失败 |
| Bug 类型 | 未确认：规格 DC-R-014 为 inferred/open 且 OBS-09 合同未确认；波形与源码显示当前 RTL 仅把 ECC 事件送入 io_error_valid |
| 修复原则 | 先由 owner 确认 refill denied/corrupt 是否必须产生 io_error_valid；确认后应使该事件产生且保持响应错误位与 ECC 事件路径不退化 |

## 3. 相关硬件架构

LSU 通过 `io_lsu_load_0_req_valid/ready` 与 `io_lsu_atomics_req_valid/ready` 发起请求；DCache 在 A 向 L2 manager 发 Acquire，环境 L2 manager 在 D 通道以 `auto_client_nodes_out_0_d_valid/d_ready` 返回两拍 GrantData，并在 `d_bits_denied` 或 `d_bits_corrupt` 上携带错误域。D 响应由 MissEntry/MissQueue 收集并送入 MainPipe 的 refill 信息，MainPipe 再把响应错误位写入 load/atomics 响应；顶层 `io_error_valid` 由 MainPipe 的 `_mainPipe_io_error_valid` 直接连到 DCache 顶层输出。波形层次前缀为 `TOP.DCache_top.DCache`（时钟 `TOP.DCache_top.DCache.clock`）。

## 4. 正常行为与规范依据

验证规格 `ut_project/docs/spec/verification/DCache.md` 的 S-ERR-REFILL 规定：合法 D denied/corrupt 响应被对应请求消费，load 的 `io_lsu_load_N_resp_bits_tl_error_delayed_tl_denied/corrupt` 或 atomics 的 `resp_bits_tl_error` 按错误域置位，且 `io_error_valid` 产生错误事件；同时声明 errorPaddr/severity/errorSource 编码与 BEU 消费合同依据 OBS-09 待确认。设计规格 `ut_project/docs/spec/design/DCache.md` 的 DC-R-014 为 inferred，陈述 refill denied/corrupt 与 ECC 错误按合同上报 io_error。历史派生文档 `DCache/design__functional-points-dcache.md` 的 DC-FP-009 也记录 denied/corrupt refill 上报 io_error（report_to_beu 仅对 ECC 置 1）。因此按当前推导规格，本例注入 D denied 后应在该笔事务窗口内观察到 io_error_valid=1；由于没有启动时独立输入文件，DC-R-014 仍为 inferred，不能据此升级为 confirmed 合同。

## 5. 当前 RTL 行为

受验 RTL 中 `DCache/DCache.sv:26039` 直接连接 `assign io_error_valid = _mainPipe_io_error_valid;`，而 `DCache/MainPipe.sv:10829` 给出 `assign io_error_valid = s3_uec_event | s3_local_ce_event;`。其中 `s3_uec_event` 由 tag/data 不可纠正 ECC 事件（`MainPipe.sv:4046-4050`）生成，`s3_local_ce_event` 由 tag/data 可纠正 ECC 与 local evict 条件（`MainPipe.sv:4042-4044`）生成；两者在本例中均为 0（当前 full 波形实测）。D 通道 denied/corrupt 被捕获到 `s3_l2_error_wb_tl_denied` / `s3_l2_error_wb_tl_corrupt` 与 `s3_error_wb_r`（`MainPipe.sv:4114-4119`），并用于响应错误位与 error flag 写回（`MainPipe.sv:9065-9071`、`10100-10110`），但没有任何 denied/corrupt 项进入 `io_error_valid` 的或项。这是源码层对“为何 io_error_valid 恒为 0”的解释；波形只直接证明端口与这些内部信号取值。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | reset 释放后等待 260 拍；idle，无在途事务 | 时钟上升沿按周期推进 | 公开输出已知，基线无错误事件 |
| 触发（load denied，t=541、543 上升沿） | `auto_client_nodes_out_0_d_valid=1`、`d_ready=1`、`d_bits_denied=1` 完成两拍 GrantData 握手 | 采样前 t=541：`s3_l2_error_wb_tl_denied=0`、`s3_error_wb_r=0`；沿后 t=549：`s3_l2_error_wb_tl_denied=1`、`s3_error_wb_r=1`、`s3_uec_event=0`、`s3_local_ce_event=0`（波形实测） | 期望 D 握手后 io_error_valid 事件=1；实测 t=541..579 每个时刻 `io_error_valid=0` |
| 响应可见（t=573/574） | 后续 load 响应拍 | 组合 `io_error_valid = s3_uec_event | s3_local_ce_event` 无采样沿，两输入均 0 | `io_lsu_load_0_resp_bits_tl_error_delayed_tl_denied=1`（实测），`io_error_valid=0`（期望 1，实测 0） |
| 其余域 | load corrupt（后续响应 cycle=326）、atomic denied（cycle=355）、atomic corrupt（cycle=374） | 同源路径，响应错误位与注入域一致；`s3_uec_event`/`s3_local_ce_event` 无 ECC 事件 | 4 个域的 io_error_valid 事件均未观察到；call 断言失败 |

当前 full 原始 call 诊断：`ERR-REFILL load denied: followup cycle=287 denied=1 corrupt=0`、`ERR-REFILL load corrupt: followup cycle=326 denied=0 corrupt=1`、`ERR-REFILL atomic denied: cycle=355 denied=1 corrupt=0 error=1 miss=0`、`ERR-REFILL atomic corrupt: cycle=374 denied=0 corrupt=1 error=1 miss=0`，随后 `AssertionError: io_error_valid event not observed after injected D error domains: load-denied, load-corrupt, atomic-denied, atomic-corrupt (load/atomics response error fields matched the injected domain)`。

## 7. 设计意图与边界

本层需要保持的正常行为包括：合法 D denied/corrupt 必须正确反映在对应 load/atomics 响应错误位；ECC 路径触发的 io_error_valid 与 errorPaddr/severity/errorSource 语义不能被本例改动破坏；错误编码与 BEU 消费策略属于上层，本 CASE 不据此断言编码值。本 DUT 不包含 L2 manager 存储阵列与 BEU；ECC 合法注入路径缺失（S-ECC gap），因此不能把 ECC 事件作为本例的合法替代激励。

## 8. 故障传播与影响

已实测影响：注入 D denied/corrupt 的 4 笔事务中，load 与 atomics 响应错误位均与注入域匹配，但顶层 io_error_valid 未产生任何事件；若上层 BEU 依赖 io_error_valid 获知 refill 错误，则该路径收不到通知。未验证范围：BEU 实际消费行为、errorPaddr/severity/errorSource 编码、denied/corrupt 与 ECC 组合、其他响应类型或背压组合；不能由本例推断所有错误上报路径均失效。

## 9. 根因分析

当前 full 波形实测表明 D denied 握手后内部 `s3_l2_error_wb_tl_denied=1` 与 `s3_error_wb_r=1`，同时 `s3_uec_event=0`、`s3_local_ce_event=0`，顶层 `io_error_valid=0`；源码显示 `io_error_valid` 仅由 ECC 事件或项驱动，而 denied/corrupt 只进入响应错误位与 error flag。这与 S-ERR-REFILL 的 planned 期望以及历史 DC-FP-009 冲突，但与“io_error 仅上报 ECC”的当前 RTL 实现一致。现有证据足以说明偏差位置在 io_error_valid 事件选择逻辑或规格期望本身，但不足以在 inferred/open 合同下判定哪一方是权威根因；还需 owner 确认 DC-R-014/OBS-09 的合同。

## 10. 修复建议

若 owner 确认 refill denied/corrupt 必须上报 io_error，候选修改位置为 `DCache/MainPipe.sv:10829` 的事件选择，将 D refill denied/corrupt 事件（现有 `s3_l2_error_wb_tl_denied/corrupt` 或对应事件脉冲）纳入 io_error_valid，并按确认后的 errorPaddr/severity/errorSource 语义生成字段；该候选未应用、未复验。必须保持的相邻行为：ECC 的 `s3_uec_event`/`s3_local_ce_event` 仍能产生 io_error_valid，且 load/atomics 响应错误位保持当前正确值。若 owner 确认 io_error 只用于 ECC，则应修订 S-ERR-REFILL/DC-R-014 的 inferred 期望，移除本例对 denied/corrupt 的 io_error_valid 断言并在规格中记录依据。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入（D denied/corrupt refill） | 响应错误位正确，io_error_valid=0 | 响应错误位正确且 io_error_valid 产生错误事件 | 未复验 |
| 相邻对照（正常 refill 与 ECC 事件路径） | 正常 refill 数据正确；本例未注入 ECC（S-ECC gap） | 正常 refill 不产生伪 io_error；ECC 路径保持原语义 | 未复验 |

## 12. 结论

本例在当前签名全量中已确认的事实：合法 D denied/corrupt 握手后响应错误位与注入域一致，但 io_error_valid 在 4 个域均未产生事件；波形与源码表明当前 RTL 的 io_error_valid 仅由 ECC 事件驱动。仍待处理：DC-R-014/OBS-09 的合同未确认，因此分类保留 unconfirmed，不能宣称 RTL 缺陷已确认或验证错误已修正。关闭条件：owner 给出 refill denied/corrupt 是否上报 io_error 及字段语义的明确合同；若需上报则修复 RTL 并复跑原节点与正常/ECC 对照，若仅 ECC 上报则更新规格期望并复验。原 CASE `ut_project/docs/bugs/open/BUG-001-CASE-001-denied_corrupt_refill_no_io_error/report.md` 保持原运行证据不改绑。

## 13. 参考信息

- 当前 run：`results/20261226T043012Z-eba986db`；精确 nodeid：`tests/test_scenario_templates.py::test_err_refill_d_denied_corrupt_error_propagation`；call 阶段 FAIL，seed 124186，native DUT `DUTDCache`，build_id `a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311`。
- 原始日志：`results/20261226T043012Z-eba986db/stdout.log` 与 `results/20261226T043012Z-eba986db/cases.json`（该节点 call 诊断与失败文本）。
- 同轮波形：`results/20261226T043012Z-eba986db/waveforms/main/dut-34.fst`；WaveInfo 查询窗口 `[530, 580]`，信号组 clocks=`[TOP.DCache_top.DCache.clock]`，inputs=`[TOP.DCache_top.DCache.auto_client_nodes_out_0_d_valid, TOP.DCache_top.DCache.auto_client_nodes_out_0_d_ready, TOP.DCache_top.DCache.auto_client_nodes_out_0_d_bits_denied, TOP.DCache_top.DCache.auto_client_nodes_out_0_d_bits_corrupt]`，outputs=`[TOP.DCache_top.DCache.io_error_valid, TOP.DCache_top.DCache.io_lsu_load_0_resp_bits_tl_error_delayed_tl_denied, TOP.DCache_top.DCache.io_lsu_load_0_resp_bits_tl_error_delayed_tl_corrupt]`，internal=`[TOP.DCache_top.DCache.mainPipe.s3_l2_error_wb_tl_denied, TOP.DCache_top.DCache.mainPipe.s3_l2_error_wb_tl_corrupt, TOP.DCache_top.DCache.mainPipe.s3_error_wb_r, TOP.DCache_top.DCache.mainPipe.s3_uec_event, TOP.DCache_top.DCache.mainPipe.s3_local_ce_event]`。关键时刻取值（当前 full 波形实测）：t=541 clock=1、d_valid=1、d_ready=1、d_bits_denied=1、d_bits_corrupt=0、io_error_valid=0、s3_l2_error_wb_tl_denied=0、s3_error_wb_r=0；t=543 第二拍握手同样 d_valid=1、d_ready=1、d_bits_denied=1、io_error_valid=0；t=549 s3_l2_error_wb_tl_denied=1、s3_error_wb_r=1、s3_uec_event=0、s3_local_ce_event=0、io_error_valid=0；t=573/574 load tl_error_delayed_tl_denied=1、io_error_valid=0。t=541 与 t=543 为采样前/握手有效沿，t=549 为沿后寄存结果，t=573 为响应输出拍；io_error_valid 为组合赋值，无采样沿。
- 规格依据：`ut_project/docs/spec/verification/DCache.md` S-ERR-REFILL / O-ERR；`ut_project/docs/spec/design/DCache.md` DC-R-014、OBS-09；历史派生文档 `DCache/design__functional-points-dcache.md` DC-FP-009（非独立 confirmed 来源）。
- 受验 RTL：`DCache/MainPipe.sv:10829`（io_error_valid 选择）、`DCache/MainPipe.sv:4042-4050`（ECC 事件定义）、`DCache/MainPipe.sv:4114-4119`（l2 error 寄存）、`DCache/DCache.sv:26039`（顶层连接）。
- 关联用例与说明：`ut_project/tests/test_scenario_templates.py:2169-2409`（S-ERR-REFILL 测试）；本 CASE 仅覆盖当前 full 的唯一失败节点。

- 交付波形：[打开 waveform.fst](waveform.fst)（原轮已采集，未核对采样）
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T043012Z-eba986db`；`tests/test_scenario_templates.py::test_err_refill_d_denied_corrupt_error_propagation`；[原运行的本例日志](original.log)。
