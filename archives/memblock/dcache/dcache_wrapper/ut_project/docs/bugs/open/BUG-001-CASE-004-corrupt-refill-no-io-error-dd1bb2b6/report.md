
# ut_project DCacheWrapper：corrupt refill 后 io_error_valid 从未置起 · BUG-001-CASE-004

**项目/版本**：ut_project DCacheWrapper，构建 ut_project/dut/DCacheWrapper（build_id 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240）。

**主题**：合法 atomic miss 的 D 通道 refill 注入 corrupt=1 后，原子响应 tl_error_tl_corrupt 正确为 1，但 io_error_valid 在整个响应窗口保持 0。

**依据**：设计要求 R-ERROR-PROP（basis=inferred，缺独立错误合同）与同轮全量运行及原始波形；severity/errorSource 映射未提供。

**报告状态**：FAIL / open / unconfirmed；未修复、未复验。

## 1. Bug 概述

复位与清扫完成后，LSU 对 0x12000 发合法 atomic 请求，经通道 0 A Acquire 后在 D 通道返回 corrupt=1 的合法 refill。t=617 上升沿接受该 refill 后，内部 corrupt 位与 s3_l2_error_wb_tl_corrupt 均置 1，t=627 上升沿的 atomic 响应 tl_error_tl_corrupt=1 符合预期；但 io_error_valid 在整个 0..676 录制窗口从未置起（恒为 0），errorPaddr 在 t=623 后变为全 0。按 R-ERROR-PROP 的 inferred 预期，响应窗口内应见 io_error_valid=1 且 errorPaddr=0x12000。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | DCacheWrapper 的 DCache.mainPipe io_error_* 上报路径 |
| 触发条件 | 复位清扫后对 paddr=0x12000 发 atomic miss；t=611 A 通道 Acquire；t=617 上升沿接受 D 通道 opcode=5、source=0、sink=0、denied=0、corrupt=1 的 refill |
| 直接错误 | 响应窗口 io_error_valid 期望 1、实测恒为 0；errorPaddr 期望 0x12000、t=623 后实测全 0 |
| 受影响机制 | L2 refill denied/corrupt 到 io_error_* 的错误上报 |
| 最终现象 | atomic 响应 tl_error_tl_corrupt=1 但无 io_error_valid 事件；用例在 test_case_templates.py:3034 因 error_event 为 None 失败 |
| Bug 类型 | 未确认：波形确认 io_error_valid 未由 L2 refill 错误驱动，但 R-ERROR-PROP 仅有 inferred 依据，尚无 confirmed 独立错误合同 |
| 修复原则 | 若 owner 确认 io_error_* 应覆盖 TileLink denied/corrupt，则需把 s3_l2_error_wb_tl_corrupt 接入 io_error_valid 并定义 errorPaddr/severity/errorSource 选择；若 io_error_* 仅服务 ECC，则修订 R-ERROR-PROP 与场景判据 |

## 3. 相关硬件架构

层次前缀：`TOP.DCacheWrapper_top.DCacheWrapper`。wrapper 将 DCache 的 io_error_valid、io_error_bits_errorPaddr(48)、io_error_bits_severity(2)、io_error_bits_errorSource(1) 直连到顶层（DCacheWrapper/DCacheWrapper.sv:1704-1707）；DCache 再把 io_error_valid 连到 mainPipe（DCacheWrapper/DCache.sv:26039）。L2 通道 0 的 D 通道 corrupt 在 DCache 顶层进入 missQueue（DCacheWrapper/DCache.sv:25004），由 MissEntry 的 corrupt 寄存器捕获并作为 refill 信息送入 mainPipe。

## 4. 正常行为与规范依据

R-ERROR-PROP（ut_project/docs/spec/design/DCacheWrapper.md:284-291，basis=inferred）声明：denied/corrupt refill 产生的错误经 wrapper 在 io_error_valid/io_error_bits_errorPaddr/severity/errorSource 及相应 load/atomic 响应 tl_error 位中如实上报，前提为合法 L2 响应注入 denied 或 corrupt。本笔输入合法：D 通道握手时 d_valid=1、d_ready=1、opcode=5、source=0、sink=0、corrupt=1，且此前已有对应 A Acquire。按该 inferred 条款，响应窗口内应观察到 io_error_valid=1 且 errorPaddr=0x12000；severity/errorSource 映射未确认，不臆造数值。本轮 document_mode=derive、无独立输入文档，因此该依据不是 confirmed，仅作为期望来源。

## 5. 当前 RTL 行为

受验 RTL 关键语句：

- DCacheWrapper/DCacheWrapper.sv:1704：`.io_error_valid (io_error_valid)`，wrapper 仅直连。
- DCacheWrapper/DCache.sv:26039：`assign io_error_valid = _mainPipe_io_error_valid;`
- DCacheWrapper/MainPipe.sv:10829：`assign io_error_valid = s3_uec_event | s3_local_ce_event;`
- DCacheWrapper/MainPipe.sv:4042-4050：s3_local_ce_event 与 s3_uec_event 均来自 ECC CE/UEC 事件。
- DCacheWrapper/MainPipe.sv:10830-10833：errorPaddr/severity/errorSource 仅由 s3_uec_event/s3_local_ce_event/s3_tag 决定，未包含 s3_l2_error_wb_tl_corrupt。
- DCacheWrapper/MissEntry.sv:1168-1171：`corrupt <= io_mem_grant_valid ? corrupt | io_mem_grant_bits_corrupt : ...`；1425：`assign io_refill_info_bits_error_tl_corrupt = corrupt;`
- DCacheWrapper/MainPipe.sv:4063-4067：`s2_l2_error_tl_corrupt = s2_req_miss & io_refill_info_valid & io_refill_info_bits_error_tl_corrupt;`；4115：`s3_l2_error_wb_tl_corrupt <= s2_l2_error_tl_corrupt;`；9070-9071：`io_atomic_resp_bits_tl_error_tl_corrupt = ~io_atomic_resp_bits_miss_0 & s3_l2_error_wb_tl_corrupt;`

本笔 D 通道 corrupt=1 使 MissEntry corrupt=1、mainPipe s2/s3 l2 error 与 atomic 响应 tl_corrupt 均正确为 1；但 io_error_valid 的 OR 项只有 s3_uec_event 与 s3_local_ce_event，两者在 t=617..627 均为 0，因此 io_error_valid 恒为 0。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 t=604..616 | 复位已释放，clock 周期 2 时间单位，idle；t=616 采样前 d_valid=0、d_bits_corrupt=0 | entries_0.corrupt=0、io_refill_info_valid=0、s2/s3 l2 error=0、s3_uec_event=0、s3_local_ce_event=0 | io_error_valid=0；errorPaddr=0x7...（复位后残留，非有效错误） |
| 请求与 Acquire t=607、t=611 上升沿 | t=607 atomics_req_valid=1&&ready=1；t=611 A 通道 valid=1&&ready=1，address=0x12000 | miss 进入 entry 0 | 无错误输出 |
| 触发沿 t=617 上升沿 | 采样前 t=616 d_valid=0；t=617 沿上 d_valid=1、d_ready=1、d_bits_corrupt=1、opcode=5、source=0、sink=0 | 沿后 entries_0.corrupt=1、io_refill_info_valid=1、io_refill_info_bits_error_tl_corrupt=1 | io_error_valid 仍 0 |
| 内部传播 t=621、t=623 上升沿 | D 通道握手完成 | t=621 沿后 s2_l2_error_tl_corrupt=1；t=623 沿后 s3_l2_error_wb_tl_corrupt=1，errorPaddr 变为全 0 | io_error_valid 仍 0 |
| 结果可见 t=627 上升沿 | atomic 响应交付 | s3_l2_error_wb_tl_corrupt=1、s3_uec_event=0、s3_local_ce_event=0 | 期望 io_error_valid=1、errorPaddr=0x12000；实测 io_error_valid=0、errorPaddr=0x000000000000000000000000000000000000000000000000；atomic_resp_valid=1 且 tl_error_tl_corrupt=1 正确 |

首错拍为 t=627 上升沿（响应窗口内首次应可观察 io_error_valid 而实测为 0）；整段 0..676 波形中 io_error_valid 没有任何一拍为 1。

## 7. 设计意图与边界

必须保持的相邻行为：无错误注入的合法 refill（denied=0、corrupt=0）不得产生 io_error_valid；atomic 响应的 tl_error_tl_corrupt 位应继续按注入如实为 1。本层只负责 wrapper/DCache 公开端口可观察的错误上报，不定义 severity/errorSource 映射和精确上报延迟；这些仍是 open 项。

## 8. 故障传播与影响

已实测：注入 corrupt 后，错误已被 DUT 捕获并传到 atomic 响应的 tl_error_tl_corrupt=1，但没有出现在 io_error_valid/errorPaddr。依赖 io_error_valid 的上层会漏报这次 corrupt 错误；atomic 响应消费者仍能看到 tl_corrupt。其他 load lane、CMO 或 denied 分支的影响未在本例验证，需各自 CASE 或补充实验。

## 9. 根因分析

波形实测排除了采样或 monitor 漏采：io_error_valid 端口在 0..676 所有时刻均为 0，而内部 s3_l2_error_wb_tl_corrupt=1 与 atomic 响应 tl_corrupt=1 证明 D 通道错误确实进入并穿过 DCache。源码对照显示 MainPipe.sv:10829 的 io_error_valid 只由 ECC 的 s3_uec_event 和 s3_local_ce_event 驱动，未包含 L2 refill 的 s3_l2_error_wb_tl_denied/corrupt；10830-10833 的 errorPaddr/severity/errorSource 选择同样未考虑该错误。因此本笔首错与 RTL 中缺失 L2 错误到 io_error_* 的通路一致；但由于 R-ERROR-PROP 尚无 confirmed 独立合同，不能排除 io_error_* 仅面向 ECC 的设计解释，故分类保持 unconfirmed。

## 10. 修复建议

候选（未应用、未复验）：若 owner 确认 io_error_* 应覆盖 TileLink refill denied/corrupt，则在 DCacheWrapper/MainPipe.sv:10829 把 s3_l2_error_wb_tl_denied 与 s3_l2_error_wb_tl_corrupt 纳入 io_error_valid，并在 10830-10833 为 L2 错误定义 errorPaddr/severity/errorSource（例如 errorPaddr 使用该 miss 的 48 位请求物理地址）。最小方向示例：`assign io_error_valid = s3_uec_event | s3_local_ce_event | s3_l2_error_wb_tl_denied | s3_l2_error_wb_tl_corrupt;`（候选，未应用）。必须保持的相邻行为：clean refill 时 io_error_valid 仍为 0，且 atomic 响应 tl_error_tl_corrupt 继续为 1。若 owner 确认 io_error_* 仅服务 ECC，则本 CASE 应按合同修订场景判据并关闭。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入：corrupt=1 refill | t=627 响应窗口 io_error_valid=0、errorPaddr=0；atomic tl_corrupt=1 | 响应窗口 io_error_valid=1、errorPaddr=0x12000；atomic tl_corrupt=1 | 未复验 |
| 相邻对照：clean refill（denied=0、corrupt=0） | 本记录未单测 io_error_valid | io_error_valid 保持 0，响应无错误位 | 未复验 |

## 12. 结论

保留原始 FAIL。已确认 corrupt refill 在端口未产生 io_error_valid，且 atomic 响应 tl_corrupt 位正确；根因与 MainPipe io_error_valid 仅接 ECC 事件一致。关闭条件：owner 提供独立错误合同确认 io_error_* 语义（含 severity/errorSource 映射与上报时机），若要求上报 L2 corrupt 则修复 RTL 后复跑本节点及 clean refill 对照；在此之前保持 open/unconfirmed。

## 13. 参考信息

- run：`results/20261226T024851Z-dd1bb2b6`（当前签名 full），requested_seed=112358、declared_native_seed=112358，构建 build_id=9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240。
- 精确 nodeid：`tests/test_case_templates.py::test_template_s_error_corrupt`，call 阶段 FAIL，失败于 `tests/test_case_templates.py:3034`（`io_error_valid was not observed in the corrupt refill response window`）。
- 独立需求：R-ERROR-PROP（inferred）。
- 受验 RTL：DCacheWrapper/DCacheWrapper.sv:1704-1707；DCacheWrapper/DCache.sv:25004、26039；DCacheWrapper/MainPipe.sv:4042-4050、4063-4067、4115、9070-9071、10829-10833；DCacheWrapper/MissEntry.sv:1168-1171、1425。
- 原始波形：`results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-30.fst`（0..676 已采集并经 WaveInfo 分析；采样值见机器关联 waveform_evidence）。

- 交付波形：[打开 waveform.fst](waveform.fst)（原轮已采集，未核对采样）
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T024851Z-dd1bb2b6`；`tests/test_case_templates.py::test_template_s_error_corrupt`；[原运行的本例日志](original.log)。
