
# Uncache：s1Kill=1 时 forward 响应仍输出命中 mask/data · BUG-002-CASE-001

**项目/版本**：Uncache（ut_project，Toffee UT；运行构建 DUTUncache build_id 3f6bd6e008f86fde8fa62acadeae3093b81d9624e16e33a5ce28af7adc38e1，受验 RTL Uncache/Uncache.sv SHA-256 b8a32965227a6b7a39eef5d3433caa324fb6db91b506c00aa6703a6ef9017550）。

**主题**：forward 请求在 s1 拍置 s1Kill=1 时，s2Resp_valid 仍为 1、forwardMask 仍为 0xFF 且 forwardData 输出匹配 store 数据。

**依据**：候选验证规格 S-FORWARD-S1KILL（Q-FORWARD，basis inferred；input_inventory.json 的 documents 为空，无 confirmed 独立合同）；同轮 call 诊断、WaveInfo 原始波形与受验 RTL 定位。

**报告状态**：FAIL / open / unconfirmed；未修复。

## 1. Bug 概述

缓冲中存在 inflight store 条目（paddr/vaddr=0x170000，mask=0xFF，data=0x1122334455667788）。注入匹配 forward 请求：s0 拍 vaddr=0x170000，s1 拍 paddr=0x170000 且 s1Kill=1。波形首错拍 t=13：s2Resp_valid=1、matchInvalid=0，但 forwardMask_0=1、forwardMask_7=1、forwardData_0=0x88、forwardData_7=0x11；实例端口与顶层 TOP.Uncache_top 输出一致。按候选合同，s1Kill=1 应抑制该请求的 forward 有效输出（不产生命中 mask/有效数据，也不产生 matchInvalid/排空）；期望 forwardMask_0/forwardMask_7=0。用例在断言 fwd_kill.forward_mask == 0 失败（实测 255）。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | Uncache，forward_0 两级流水 s0/s1 到 s2Resp 输出 |
| 触发条件 | LSQ 接受并发出 store 条目 0x170000（mask=0xFF，data=0x1122334455667788）；随后 forward s0Req_valid=1、vaddr=0x170000，s1Req_paddr=0x170000、s1Kill=1 |
| 直接错误 | t=13 s2Resp_valid=1 且 forwardMask_0=1、forwardMask_7=1、forwardData_0=0x88、forwardData_7=0x11；期望无命中 mask/有效数据 |
| 受影响机制 | s1Kill 未进入 s2Resp.valid/forwardMask 的输出门控 |
| 最终现象 | call 断言 fwd_kill.forward_mask==0 失败，ForwardResp(forward_mask=255, match_invalid=0, forward_data[0]=0x88) |
| Bug 类型 | 设计（RTL）行为候选；需求 basis 为 inferred，分类保留 unconfirmed |
| 修复原则 | s1Kill=1 抑制被 kill 请求的 s2Resp.valid 与命中 mask（及有效数据），matchInvalid 保持 0 且不触发排空；s1Kill=0 正常命中必须保持 |

## 3. 相关硬件架构

LSQ 通过 io_lsq_req_* 送请求，在 io_lsq_req_valid && io_lsq_req_ready 上升沿被接受；条目经 auto_client_out_a_* 发出，经 auto_client_out_d_valid 接收 D 响应，最终经 io_lsq_resp_* 返回。loadunit 通过 io_forward_0_s0Req_valid / io_forward_0_s0Req_bits_vaddr 与 io_forward_0_s1Req_paddr / io_forward_0_s1Kill 驱动两级流水；Uncache 返回 io_forward_0_s2Resp_valid、forwardMask_0..15、forwardData_0..15、matchInvalid。波形层次前缀：实例 TOP.Uncache_top.Uncache.*，顶层输出 TOP.Uncache_top.*。s2Resp 是 f1 状态组合输出（无独立输出采样沿）；s0/s1 输入在时钟上升沿采样。

## 4. 正常行为与规范依据

候选验证规格 S-FORWARD-S1KILL（requirement Q-FORWARD）规定：s1Kill=1 抑制该请求的 forward 有效输出（不产生命中 mask/有效数据，不因该被 kill 请求产生 matchInvalid 或触发排空）；同条件 s1Kill=0 对照产生正常命中输出；kill 不改变 store 条目状态或数据。按本笔输入 store 块 0x170000 与 forward vaddr/paddr 0x170000 匹配，但 s1Kill=1，因此期望 s2Resp 无有效命中输出（以本用例判据 forwardMask=0；matchInvalid=0、不排空），后续 store 条目的 LSQ resp 不受影响。由于 Q-FORWARD basis 为 inferred 且无独立输入文档，本 CASE 保留 unconfirmed。

## 5. 当前 RTL 行为

Uncache/Uncache.scala L558 将 f0_kill 打一拍为 f1_kill；L570-L572 的 f1_tagMismatchVec(i) 以 && !f1_kill 门控，因此 matchInvalid 与排空被 kill 抑制；但 L582-L590 中 forward.s2Resp.bits.matchInvalid := f1_tagMismatchVec(i)、forwardData(j) := f1_fwdData(j)、forwardMask 在 f1_fwdMask(j) && f1_fwdValid 时置真、forward.s2Resp.valid := f1_fwdValid，均未使用 f1_kill。生成 RTL Uncache/Uncache.sv L4403-L4436 同样：s2Resp_valid = f1_fwdValid（L4403），forwardMask_0 = _f1_fwdMask_T_2[0] & f1_fwdValid（L4404），forwardData_0 = _f1_fwdData_T_2[7:0]（L4420），而 f1_kill 仅出现在 f1_tagMismatchVec_0 生成式 L1541-L1573 的 ~f1_kill 项。按本笔数值 f1_fwdValid=1、f1_kill=1、f1_tagMismatchVec_0=0，结果实例与顶层 s2Resp_valid=1、matchInvalid=0，但 mask 与数据仍输出：forwardMask_0/7=1、forwardData_0=0x88、forwardData_7=0x11（store data 0x1122334455667788 的首尾字节）。波形为实测，RTL 语句为源码推断。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 t=11 | clock=1 上升沿：store 已接受并在 TL A 发出，states_0_valid=1、states_0_inflight=1、entries_0_cmd=00001(XWR)、entries_0_data=0x1122334455667788；同时 s0Req_valid=1、s0Req_vaddr=0x170000 | f1_fwdValid=0、do_uarch_drain=0 | s2Resp_valid=0、matchInvalid=0、forwardMask_0=0 |
| 采样前值 t=12 | clock=0；s0Req_valid=1 保持，s1Kill=0 | f1_fwdValid=0、f1_tagMismatchVec_0=0 | s2Resp_valid=0、forwardMask_0=0 |
| 首错／有效沿 t=13 | clock=1 上升沿：s1Req_paddr=0x170000、s1Kill=1；s2Resp 由 f1 状态组合产生，无独立采样沿 | f1_fwdValid=1、f1_kill=1、f1_tagMismatchVec_0=0、states_0_inflight=1 | 期望 s2Resp 无命中输出且 forwardMask_0/7=0；实测实例与顶层 s2Resp_valid=1、matchInvalid=0、forwardMask_0=1、forwardMask_7=1、forwardData_0=0x88、forwardData_7=0x11 |
| 沿后结果 t=14 | clock=0，输入保持 | f1_kill=1、f1_fwdValid=1 保持 | 被 kill 的命中 mask/data 继续有效 |
| 非 kill 对照 t=19 | 第二次 forward：vaddr/paddr=0x170000、s1Kill=0 | f1_kill=0、f1_fwdValid=1、f1_tagMismatchVec_0=0 | 正常命中 forwardMask_0/7=1、forwardData_0=0x88、forwardData_7=0x11（符合期望） |

## 7. 设计意图与边界

s1Kill=0 的正常匹配样本必须继续输出命中 mask/data（同 run S-FORWARD-HIT-PARTIAL 与本节点 t=19 对照均验证）。本 CASE 只要求 s1Kill=1 时抑制该被 kill 请求的输出和任何命中掩码/有效数据，同时保留 store 条目状态、数据与后续 resp，且不触发排空；不得为让本节点变绿而屏蔽所有 forward 输出或改写 store 条目。Q-RESET/Q-LEGAL 的 open 边界不应并入本 CASE。

## 8. 故障传播与影响

首错在 t=13 已出现在实例端口与顶层输出：loadunit 若只看 s2Resp_valid/forwardMask 而不额外判断 kill 语义，可能把被 kill 请求当成有效命中并消费 store 数据 0x88..0x11；该上层消费后果未在本层实测。store 条目状态与后续 LSQ resp 在本节点流程中继续结清且测试最终到达 finish；kill 未触发 matchInvalid 或排空（matchInvalid=0、do_uarch_drain=0），说明影响集中在输出有效性与 mask 门控。

## 9. 根因分析

不变量是「s1Kill 请求不能产生有效 forward 命中输出」。当前代码仅将 f1_kill 并入 f1_tagMismatchVec 计算（Scala L572 / SV L1573），未纳入 s2Resp.valid、forwardMask 或 forwardData 输出路径，导致 f1_kill=1 时 f1_fwdValid=1 仍驱动 s2Resp_valid=1，且 f1_fwdMask 置位。本笔数值确认：t=13 s1Kill=1、f1_kill=1、f1_fwdValid=1 而 s2Resp_valid=1、mask=0xFF；t=19 kill=0 对照正常。已排除 monitor 采样问题：实例与顶层端口一致且独立期望 0；已排除 store 数据或 mask 计算错误：kill=0 对照与正常命中 PASS。

## 10. 修复建议

候选修改点 Uncache/Uncache.scala L558/L583-L590（以及生成 RTL Uncache/Uncache.sv L4403-L4419）：为 kill 请求门控 s2Resp.valid 与 forwardMask，保留 f1_tagMismatchVec 的 matchInvalid/排空逻辑和 f1_kill=0 行为。最小候选 diff（候选，未应用／未复验）：

~~~diff
-  forward.s2Resp.valid := f1_fwdValid
+  forward.s2Resp.valid := f1_fwdValid && !f1_kill
   for (j <- 0 until VDataBytes) {
     forward.s2Resp.bits.forwardData(j) := f1_fwdData(j)
     forward.s2Resp.bits.forwardMask(j) := false.B
-    when(f1_fwdMask(j) && f1_fwdValid) {
+    when(f1_fwdMask(j) && f1_fwdValid && !f1_kill) {
       forward.s2Resp.bits.forwardMask(j) := true.B
     }
   }
~~~

必须保持的相邻输入：同节点 s1Kill=0 的匹配对照（mask=0xFF、数据逐字节正确）、同 run S-FORWARD-HIT-PARTIAL 与 S-FORWARD-MISS；store 条目数据和后续 LSQ resp 不受影响。能推翻建议的观察：若 loadunit 合同要求被 kill 请求仍返回候选数据但由消费者忽略，则 spec 的 S-FORWARD-S1KILL 判据需外部确认；当前候选合同要求抑制。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入 S-FORWARD-S1KILL（store 0x170000，forward vaddr/paddr=0x170000，s1Kill=1） | t=13 s2Resp_valid=1、matchInvalid=0、forwardMask_0/7=1、forwardData_0=0x88、forwardData_7=0x11，mask=255 | 无有效命中输出，forwardMask=0（matchInvalid=0、不排空） | 未复验 |
| 相邻对照 S-FORWARD-S1KILL 的 s1Kill=0 样本（同 run t=19） | 正常命中 mask=0xFF、数据正确 PASS | 修后仍保持正常命中输出 | 未复验 |

## 12. 结论

同轮原始波形确认 s1Kill=1 时端口仍输出命中 mask/data，而 matchInvalid 与排空被抑制；根因在 s2Resp.valid/forwardMask 未使用 f1_kill。保留原始 FAIL 与断言，未放宽 expected。因独立需求合同为 inferred，分类保留 unconfirmed；关闭需 Q-FORWARD 合同确认、应用候选修复并在修后构建复跑本节点和 s1Kill=0 及正常命中对照。

## 13. 参考信息

- 运行/回执：results/20261225T123048Z-7d3181b5（full，seed 17，构建 DUTUncache build_id 3f6bd6e008f86fde8fa62acadeae3093b81d9624e16e33a5ce28af7adc38e1）。
- 精确 nodeid：tests/test_scenarios.py::test_s_forward_s1kill — FAIL / call；断言 tests/test_scenarios.py:1604（assert fwd_kill.forward_mask == 0，实测 255）。
- 需求：Q-FORWARD（场景 S-FORWARD-S1KILL，inferred）。
- 受验 RTL：Uncache/Uncache.scala L558、L570-L572、L582-L590；Uncache/Uncache.sv L1541-L1573、L4403-L4436。
- 原始波形：results/20261225T123048Z-7d3181b5/waveforms/main/dut-24.fst（同 run，已采集并分析，窗口 0..33，关键窗口 11..21）；原始日志在同 run stdout.log 与 cases.json。

- 交付波形：[打开 waveform.fst](waveform.fst)（原轮已采集，未核对采样）
- 核验记录：`FAIL` / `unconfirmed`；`results/20261225T123048Z-7d3181b5`；`tests/test_scenarios.py::test_s_forward_s1kill`；[原运行的本例日志](original.log)。
