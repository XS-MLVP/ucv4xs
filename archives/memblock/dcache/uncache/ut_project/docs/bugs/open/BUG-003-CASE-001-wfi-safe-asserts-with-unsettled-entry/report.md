
# Uncache：存在未结清条目时 io_wfi_wfiSafe 提前置位 · BUG-003-CASE-001

**项目/版本**：Uncache（ut_project，Toffee UT；运行构建 DUTUncache build_id 3f6bd6e008f86fde8fa62acadeae3093b81d9624e16e33a5ce28af7adc38e1，受验 RTL Uncache/Uncache.sv SHA-256 b8a32965227a6b7a39eef5d3433caa324fb6db91b506c00aa6703a6ef9017550）。

**主题**：存在 valid 待发条目或 waitReturn 未结清条目时，io_wfi_wfiSafe 在 wfiReq=1 下经一拍寄存置 1。

**依据**：候选验证规格 S-WFI-PENDING（Q-WFI，basis inferred；input_inventory.json 的 documents 为空，无 confirmed 独立合同）；同轮 call 诊断、WaveInfo 原始波形与受验 RTL 定位。

**报告状态**：FAIL / open / unconfirmed；未修复。

## 1. Bug 概述

本用例分三阶段放置未完成请求并拉高 io_wfi_wfiReq。首错拍 t=11：请求已被 LSQ 接受并处于 entry 0（states_0_valid=1、states_0_inflight=0、entries_0_cmd=00000(XRD)、noPending_0=1），由于 io_lsq_req_ready 与 tl_a_ready=0 条件该请求尚未在 TL A 发出，属于未结清条目；wfiReq=1 在 t=11 上升沿使 io_wfi_wfiSafe 与顶层 TOP.Uncache_top.io_wfi_wfiSafe 置 1，期望为 0。随后 waitReturn 阶段 t=27 再次在 states_0_valid=1、states_0_waitReturn=1、io_lsq_resp_valid=1、io_lsq_resp_ready=0、noPending_0=1 时置 wfiSafe=1；用例在断言 waitreturn_safe == 0 失败（实测 1）。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | Uncache，wfiSafe 寄存输出与 noPending 状态 |
| 触发条件 | 存在 entry 0 的未完成事务：t=11 前为已接受未在 A 发出（inflight=0、noPending_0=1）；t=27 前为已收 D 转 waitReturn 但 io_lsq_resp_ready=0 尚未返回 LSQ（inflight=0、waitReturn=1、noPending_0=1）；两阶段均置 io_wfi_wfiReq=1 |
| 直接错误 | t=11 io_wfi_wfiSafe=1（期望 0）；t=27 io_wfi_wfiSafe=1（断言 waitreturn_safe==0 实测 1） |
| 受影响机制 | wfiSafe 只看 noPending 全部为真，未纳入已分配未发出与 waitReturn 未结清条目 |
| 最终现象 | call 断言 tests/test_scenarios.py:1749 waitreturn_safe == 0 失败；同轮波形 t=11 已出现同类提前置位 |
| Bug 类型 | 设计（RTL）行为候选；需求 basis 为 inferred，分类保留 unconfirmed |
| 修复原则 | 任何未完成内存事务（noPending 为假或有未结清有效条目）存在时 wfiSafe 必须为 0；全部结清后按一拍寄存延迟置 1 |

## 3. 相关硬件架构

LSQ 通过 io_lsq_req_* 请求，在 io_lsq_req_valid && io_lsq_req_ready 上升沿接受；被接受请求在条目缓冲中先处于 valid 未发出状态，经 auto_client_out_a_valid && auto_client_out_a_ready 上升沿发出（清 noPending），下游通过 auto_client_out_d_valid 返回 D 响应（恢复 noPending，条目转 waitReturn），再经 io_lsq_resp_valid && io_lsq_resp_ready 握手释放条目。控制端通过 io_wfi_wfiReq 请求 WFI，Uncache 输出 io_wfi_wfiSafe 到顶层同名端口。波形层次前缀：实例 TOP.Uncache_top.Uncache.*，顶层输出 TOP.Uncache_top.*。wfiSafe 为寄存输出（io_wfi_wfiSafe_last_REG 驱动），wfiReq 的采样沿为时钟上升沿。

## 4. 正常行为与规范依据

候选验证规格 S-WFI-PENDING（requirement Q-WFI）要求：只要存在任何未完成内存事务（noPending 为假或有未结清条目），io_wfi_wfiSafe 不得置 1；请求在 A 握手发出时清 noPending，D 响应恢复 noPending；全部事务结清后且 wfiReq 仍为 1 时，safe 经一拍寄存延迟置 1，不得通过组合路径提前出现。按本笔阶段，t=11 有已接受未发出有效条目，t=27 有 waitReturn 未完成 LSQ resp 的条目，均属未结清事务，因此期望 wfiSafe=0；仅 t=35 全部结清后 wfiSafe=1 符合期望。由于 Q-WFI basis 为 inferred 且无独立输入文档，本 CASE 保留 unconfirmed。

## 5. 当前 RTL 行为

Uncache/Uncache.scala L241 将 noPending 全部初值置 true；L436 在 wfiReq=1 时把 mem_acquire.valid 强制为 0，使待发请求无法发出；L440-L442 仅在 A fire 时清 noPending；L470-L475 在 D fire 时恢复 noPending=1；L492 的 io.wfi.wfiSafe := GatedValidRegNext(noPending.asUInt.andR && io.wfi.wfiReq) 只检查 noPending 全 1 与 wfiReq，不检查条目 valid/waitReturn 占用。生成 RTL Uncache/Uncache.sv L3670-L3686 与 L4505 给出同一寄存式 io_wfi_wfiSafe = &{noPending_15..noPending_0} & io_wfi_wfiReq。按本笔数值：t=11 states_0_valid=1、states_0_inflight=0、noPending_0=1，无 A fire 清 noPending，故 wfiSafe 置 1；t=27 D fire 已把 noPending_0 恢复 1，states_0_waitReturn=1 且 io_lsq_resp_valid=1/io_lsq_resp_ready=0，寄存输出仍为 1。波形值为实测，RTL 行号与表达式为源码推断。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 t=7 至 t=10 | io_lsq_req_valid=1 请求被接受；t=10 clock=0：io_wfi_wfiReq=1、io_lsq_resp_ready=1、auto_client_out_d_valid=0 | entry 0 有效未发出：states_0_valid=1、states_0_inflight=0、waitReturn=0、noPending_0=1、entries_0_cmd=00000(XRD) | 采样前 wfiSafe=0、顶层 0、io_wfi_wfiSafe_last_REG=0 |
| 首错／有效沿 t=11 | clock=1 上升沿采样 wfiReq=1；dValid=0、req_valid=0 | states_0_valid=1、inflight=0、noPending_0=1 | 期望 wfiSafe=0；实测实例 io_wfi_wfiSafe=1、last_REG=1、顶层 TOP.Uncache_top.io_wfi_wfiSafe=1 |
| 沿后结果 t=12 | clock=0，wfiReq 保持 1 | 状态保持 | wfiSafe=1 持续 |
| 有效对照（inflight）t=17 | A 握手已发出后 wfiReq=1 | noPending_0=0、states_0_inflight=1 | wfiSafe=0（符合期望） |
| 断言失败拍 t=27 | D 响应已把条目转 waitReturn；clock=1 上升沿；io_lsq_resp_ready=0、io_lsq_resp_valid=1、io_lsq_resp_bits_id=0000、wfiReq=1、auto_client_out_d_valid=0 | states_0_valid=1、inflight=0、waitReturn=1、noPending_0=1、entries_0_data=0xAA | 期望 wfiSafe=0；实测 io_wfi_wfiSafe=1、last_REG=1、顶层 1；对应测试 line 1749 waitreturn_safe==0 失败 |
| 结清后对照 t=35 | 响应在 t=30/31 握手释放条目，无有效条目且 wfiReq=1 | states_0_valid=0、noPending_0=1 | wfiSafe=1（符合一拍寄存延迟） |

## 7. 设计意图与边界

正确边界必须保持：空闲且无 pending 请求时 wfiReq=1 经一拍寄存置 1（同 run S-WFI-IDLE、S-WFI-RELEASE 已 PASS）；inflight 且 noPending 为假时 wfiSafe=0（本节点中间阶段实测 0）；全部结清后一拍置 1（t=35 实测 1）。本 CASE 只针对存在 valid 未发出或 waitReturn 未结清条目时提前置 1，不得通过把 wfiSafe 永久清 0 或延长固定延迟来掩盖；wfiReq 保持、A/D/resp 事件与上级 WFI 控制职责不在本 CASE 扩展范围。

## 8. 故障传播与影响

首个对外可见错误出现在 t=11，顶层 TOP.Uncache_top.io_wfi_wfiSafe 已变为 1；t=27 在 waitReturn 未返回 LSQ 时再次置 1。若父级/处理器在 wfiSafe=1 时认为 Uncache 已无未完成内存事务，可能在还有待发请求或未返回 LSQ 响应时进入 WFI 或推进状态；本层未执行父级 WFI 消费与全局状态机，不能声称父级已实际挂死，只确认端口在未结清条目存在时错误报告 safe。

## 9. 根因分析

候选不变量是「wfiSafe 的 true 蕴含不存在未完成内存事务」。当前实现用 noPending.andR 作为全部事务结清的唯一判据，但 noPending 只跟踪已发出未返回的 TL 事务：已接受未发出的有效条目保持 noPending=1（t=11），已收 D 转 waitReturn 的条目把 noPending 恢复为 1 但尚未经 LSQ resp 释放（t=27），两者都会让 andR 为真而提前置 safe。本笔数值确认 t=11 states_0_valid=1/inflight=0/noPending_0=1 而 wfiSafe=1，t=27 states_0_waitReturn=1/resp_valid=1/resp_ready=0/noPending_0=1 而 wfiSafe=1。已排除采样或 monitor 假象：实例与顶层输出一致，且 inflight 对照 t=17、结清对照 t=35 行为符合模型；已排除 wfiReq 信号问题：t=10/t=26 wfiReq=1 与 t=11/t=27 一拍寄存关系确定。

## 10. 修复建议

候选位置 Uncache/Uncache.scala L492 与生成 RTL Uncache/Uncache.sv L3670-L3686：把未结清有效条目纳入 safe 条件（例如与 entriesEmpty/无 valid 状态项相与），保留一拍寄存与 wfiReq 门控。最小候选 diff（候选，未应用／未复验）：

~~~diff
-  io.wfi.wfiSafe := GatedValidRegNext(noPending.asUInt.andR && io.wfi.wfiReq)
+  io.wfi.wfiSafe := GatedValidRegNext(noPending.asUInt.andR && !VecInit(states.map(_.isValid())).asUInt.orR && io.wfi.wfiReq)
~~~

必须保持的相邻输入：S-WFI-IDLE（空闲 wfiReq=1 一拍置 1）、S-WFI-RELEASE（拉低清除、重新请求再次置 1）、t=17 inflight 期间 wfiSafe=0、t=35 全部结清后置 1、以及全部 A/D/resp 事件不因 WFI 门控丢失。能推翻本建议的观察：若独立 WFI 合同明确允许 waitReturn/未发出条目存在时报告 safe，则 S-WFI-PENDING 的期望需外部确认；当前候选合同要求不得置位。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入 S-WFI-PENDING waitReturn 阶段（t=27，valid=1/waitReturn=1/resp_ready=0/wfiReq=1） | io_wfi_wfiSafe=1、顶层=1，waitreturn_safe==0 断言失败 | wfiSafe=0 直至 resp 握手释放后按一拍延迟置 1 | 未复验 |
| 相邻对照 pre-issue 阶段（t=11，valid=1/inflight=0/wfiReq=1） | io_wfi_wfiSafe=1（同为提前置位） | 未结清期间保持 0 | 未复验 |
| 相邻对照 S-WFI-IDLE / S-WFI-RELEASE / inflight 阶段 | 同 run 已 PASS；inflight wfiSafe=0 | 修后仍保持 | 未复验 |

## 12. 结论

同轮原始波形确认存在有效未发出条目（t=11）和 waitReturn 未结清条目（t=27）时 io_wfi_wfiSafe 与顶层输出均提前置 1；根因定位到 wfiSafe 只使用 noPending.andR 而不含未结清条目状态。保留原始 FAIL 与断言，未删改。因独立需求合同为 inferred，分类保留 unconfirmed；关闭需 Q-WFI 独立合同确认、应用候选修复后复跑本节点与 S-WFI-IDLE/S-WFI-RELEASE/inflight 对照。

## 13. 参考信息

- 运行/回执：results/20261225T123048Z-7d3181b5（full，seed 17，构建 DUTUncache build_id 3f6bd6e008f86fde8fa62acadeae3093b81d9624e16e33a5ce28af7adc38e1）。
- 精确 nodeid：tests/test_scenarios.py::test_s_wfi_pending — FAIL / call；断言 tests/test_scenarios.py:1749（assert waitreturn_safe == 0，实测 1）。
- 需求：Q-WFI（场景 S-WFI-PENDING，inferred）。
- 受验 RTL：Uncache/Uncache.scala L241、L436、L440-L442、L470-L475、L492；Uncache/Uncache.sv L3670-L3686、L4505。
- 原始波形：results/20261225T123048Z-7d3181b5/waveforms/main/dut-27.fst（同 run，已采集并分析，窗口 0..43，关键窗口 8..30）；原始日志在同 run stdout.log 与 cases.json。

- 交付波形：[打开 waveform.fst](waveform.fst)（原轮已采集，未核对采样）
- 核验记录：`FAIL` / `unconfirmed`；`results/20261225T123048Z-7d3181b5`；`tests/test_scenarios.py::test_s_wfi_pending`；[原运行的本例日志](original.log)。
