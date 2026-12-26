
# Uncache：forward 标签不匹配时 matchInvalid 拍仍输出命中 mask/data · BUG-001-CASE-002

**项目/版本**：Uncache（ut_project，Toffee UT；运行构建 DUTUncache build_id 3f6bd6e008f86fde8fa62acadeae3093b81d9624e16e33a5ce28af7adc38e1，受验 RTL Uncache/Uncache.sv SHA-256 b8a32965227a6b7a39eef5d3433caa324fb6db91b506c00aa6703a6ef9017550）。

**主题**：非空缓冲下 forward vaddr=0x190000、paddr=0x191000 标签不匹配，s2Resp 的 matchInvalid=1 拍仍输出错配 store 的 mask/data。

**依据**：候选验证规格 S-FORWARD-TAG-MISMATCH（Q-FORWARD，basis inferred；input_inventory.json 的 documents 为空，无 confirmed 独立合同）；同轮 call 诊断、WaveInfo 原始波形与受验 RTL 定位。

**报告状态**：FAIL / open / unconfirmed；未修复。

## 1. Bug 概述

缓冲中存在 inflight store 条目（paddr/vaddr=0x190000，mask=0xFF，data=0x8877665544332211）。loadunit forward 请求在 s0 拍给 vaddr=0x190000，s1 拍给 paddr=0x191000、s1Kill=0。波形首错拍为 t=13：s2Resp_bits_matchInvalid=1，同时 forwardMask_0=1、forwardData_0=0x11、forwardData_1=0x22（来自错配 store 的低字节），实例端口与顶层 TOP.Uncache_top 输出一致。按候选合同，matchInvalid 报告拍不得把错配 store 数据作为命中输出，期望 forwardMask=0；用例断言 fwd.forward_mask == 0 失败（实测 255）。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | Uncache，forward_0 两级流水 s0/s1 到 s2Resp 输出 |
| 触发条件 | LSQ 接受并发出 store 条目 0x190000（mask=0xFF，data=0x8877665544332211）；随后 forward s0Req_valid=1、vaddr=0x190000，s1Req_paddr=0x191000、s1Kill=0 |
| 直接错误 | t=13 matchInvalid=1 时 forwardMask_0=1、forwardData_0=0x11、forwardData_1=0x22；期望 forwardMask=0、无有效命中数据 |
| 受影响机制 | forward 响应 mask/data 未被标签不匹配条件门控 |
| 最终现象 | call 断言 fwd.forward_mask==0 失败，ForwardResp(forward_mask=255, match_invalid=1, forward_data[0]=0x11) |
| Bug 类型 | 设计（RTL）行为候选；需求 basis 为 inferred，分类保留 unconfirmed |
| 修复原则 | 错配拍保留 matchInvalid=1 与缓冲非空排空，但不得置命中 mask 或输出有效命中数据；正常匹配命中必须保持 |

## 3. 相关硬件架构

LSQ 通过 io_lsq_req_* 送请求，接受发生在 io_lsq_req_valid && io_lsq_req_ready 的上升沿；条目经 auto_client_out_a_* 发出，下游通过 auto_client_out_d_valid 返回 D 响应，条目最终经 io_lsq_resp_* 返回。loadunit 通过 io_forward_0_s0Req_bits_vaddr/io_forward_0_s0Req_valid 与 io_forward_0_s1Req_paddr/io_forward_0_s1Kill 输入两级流水，Uncache 输出 io_forward_0_s2Resp_valid、forwardMask_0..15、forwardData_0..15、matchInvalid。波形层次前缀：实例 TOP.Uncache_top.Uncache.*，顶层输出 TOP.Uncache_top.*；s2Resp 由 f1 状态组合输出，无独立输出采样沿，s0/s1 输入在时钟上升沿采样。

## 4. 正常行为与规范依据

候选验证规格 S-FORWARD-TAG-MISMATCH（requirement Q-FORWARD）要求：s2Resp_bits_matchInvalid=1 时，该报告拍不把错配 store 数据作为命中输出，并在缓冲非空时触发排空；完成义务包含 matchInvalid 标记、排空到 empty、无错配数据被当作命中以及无残留挂死。按本笔输入，store 块为 0x190000，forward paddr=0x191000 属于不同块（vaddr 与 store 同块但 paddr 不匹配），因此是标签不匹配，期望 matchInvalid=1 且 forwardMask=0、无有效命中数据。由于 Q-FORWARD basis 为 inferred 且无独立输入文档，本 CASE 分类为 unconfirmed，不将候选规则宣称为已确认合同。

## 5. 当前 RTL 行为

Uncache/Uncache.scala L570-L572 计算 f1_tagMismatchVec(i)（含 && !f1_kill），该位只用于 matchInvalid 和 f1_needDrain；L582-L590 中 s2Resp.bits.matchInvalid := f1_tagMismatchVec(i)，forwardData 直接取 f1_fwdData(j)，forwardMask 仅在 f1_fwdMask(j) && f1_fwdValid 时置真，未排除 f1_tagMismatchVec。生成文件 Uncache/Uncache.sv L4403-L4436 给出：io_forward_0_s2Resp_valid = f1_fwdValid；forwardMask_0 = _f1_fwdMask_T_2[0] & f1_fwdValid（L4404）；forwardData_0 = _f1_fwdData_T_2[7:0]（L4420）；matchInvalid = f1_tagMismatchVec_0（L4436）。f1_tagMismatchVec_0 的 L1541-L1573 以 ~f1_kill 收尾但不参与 mask/data。按本笔数值 f1_fwdValid=1、f1_kill=0、f1_tagMismatchVec_0=1、f1_fwdPAddr=0x191000（bit3=1），移位后响应低字节域取错配 store 数据 0x8877665544332211 的低字节 0x11（forwardData_0=00010001、forwardData_1=00100010），mask 来自条目 0xFF 而置位。波形值为实测；RTL 行号与表达式为源码推断。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 t=11 | store 0x190000 已接受并在 TL A 发出：states_0_valid=1、states_0_inflight=1、entries_0_cmd=00001(XWR)、entries_0_data=0x8877665544332211；同时 s0Req_valid=1、s0Req_vaddr=0x190000 | f1_fwdValid=0、do_uarch_drain=0 | s2Resp_valid=0、matchInvalid=0、forwardMask_0=0 |
| 采样前值 t=12 | clock=0；s0Req_valid=1 保持，s1Kill=0 | f1_fwdValid=0、f1_tagMismatchVec_0=0 | s2Resp_valid=0、forwardMask_0=0 |
| 首错／有效沿 t=13 | clock=1 上升沿：s1Req_paddr=0x191000（与 store 块不同）、s1Kill=0；s2Resp 由 f1 状态组合产生，无独立采样沿 | f1_fwdValid=1、f1_kill=0、f1_tagMismatchVec_0=1、f1_fwdPAddr=0x191000、states_0_inflight=1 | 期望 matchInvalid=1、forwardMask_0=0；实测实例与顶层 matchInvalid=1、forwardMask_0=1、forwardData_0=0x11、forwardData_1=0x22 |
| 沿后结果 t=14 | clock=0，输入保持 | f1 状态保持 | 错配 mask/data 在响应拍持续有效 |
| 排空后 t=15 | s0Req_valid 撤回、s1 清零 | do_uarch_drain=1 | io_lsq_req_ready=0；排空门控生效，但错配输出已发生 |

## 7. 设计意图与边界

正常命中必须保持：同轮 S-FORWARD-HIT-PARTIAL 已 PASS（同块命中输出 mask=0xFF 且逐字节数据正确），S-FORWARD-MISS 已 PASS（无匹配 mask=0、matchInvalid=0、无虚假数据）。本 CASE 仅针对 vaddr/paddr 标签不匹配响应拍仍报告命中 mask/data；修复不得把正常命中、未命中或缓冲非空排空行为一并屏蔽，也不得把 open 的 Q-RESET/Q-LEGAL 合同问题混入本 CASE。

## 8. 故障传播与影响

首个对外可见错误在 t=13：s2Resp 同时向 loadunit 与顶层输出 matchInvalid=1 与 forwardMask_0=1、forwardData_0=0x11、forwardData_1=0x22。若 loadunit 按 mask 采信前递数据，可能消费错配 store 字节；该传播属可能后果，本层未对 loadunit 消费建模。后续排空路径在本节点流程可继续到 empty 并恢复接受新请求，说明错误集中在响应资格判定，未完全阻断排空。

## 9. 根因分析

不变量是「被标记 matchInvalid 的响应不能是有效命中」。当前实现将 tagMismatch 只输出到 matchInvalid 和 drain 触发，未用同一条件门控 forwardMask/forwardData；forwardMask 仅依赖 f1_fwdMask 与 f1_fwdValid，故 f1_tagMismatchVec_0=1 时 mask 仍置 1。本笔数值确认：f1_kill=0、f1_fwdValid=1、f1_tagMismatchVec_0=1，forwardMask_0=1 且数据为错配 store 字节。已排除 monitor/采样伪影：实例与顶层输出一致、独立模型期望 0；已排除普遍 mask 失效：同 run 的正常命中与 miss 对照均 PASS。

## 10. 修复建议

候选文件 Uncache/Uncache.scala L583-L589 与生成 RTL Uncache/Uncache.sv L4404-L4419：在 forwardMask 计算中加入 !f1_tagMismatchVec(i)，保留 matchInvalid、s2Resp.valid 与排空不变。最小候选 diff（候选，未应用／未复验）：

~~~diff
     for (j <- 0 until VDataBytes) {
       forward.s2Resp.bits.forwardData(j) := f1_fwdData(j)
       forward.s2Resp.bits.forwardMask(j) := false.B
-      when(f1_fwdMask(j) && f1_fwdValid) {
+      when(f1_fwdMask(j) && f1_fwdValid && !f1_tagMismatchVec(i)) {
         forward.s2Resp.bits.forwardMask(j) := true.B
       }
     }
~~~

必须保持的相邻输入：S-FORWARD-HIT-PARTIAL（正常匹配命中 mask=0xFF 数据正确）、S-FORWARD-MISS（无匹配 mask=0、matchInvalid=0、不排空）以及本 CASE 的 matchInvalid=1 与排空/恢复义务。若独立合同实际允许 matchInvalid 拍仍输出 mask（或消费者在 matchInvalid=1 时忽略 mask），则该候选判据需外部裁定；当前候选合同不允许。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入 S-FORWARD-TAG-MISMATCH（store 0x190000，forward vaddr=0x190000/paddr=0x191000） | t=13 matchInvalid=1 同时 forwardMask_0=1、forwardData_0=0x11、forwardData_1=0x22，响应 mask=255 | matchInvalid=1 且 forwardMask=0、无有效命中数据，排空/恢复保持 | 未复验 |
| 相邻对照 S-FORWARD-HIT-PARTIAL / S-FORWARD-MISS（同 run） | 正常命中 PASS（mask=0xFF data 正确）；无匹配 PASS（mask=0、matchInvalid=0） | 修后仍保持正确命中与无匹配 | 未复验 |

## 12. 结论

同轮原始波形确认本节点对外端口在 matchInvalid=1 的响应拍仍输出错配 store 的 mask/data；根因定位到 s2Resp mask/data 未受标签不匹配资格门控。保留原始 FAIL 与断言，不删减或放宽 expected。因独立需求合同 basis 为 inferred，分类保留 unconfirmed；关闭需确认 Q-FORWARD 合同、应用候选修复后复跑本节点及相邻命中/未命中对照。

## 13. 参考信息

- 运行/回执：results/20261225T123048Z-7d3181b5（full，seed 17，构建 DUTUncache build_id 3f6bd6e008f86fde8fa62acadeae3093b81d9624e16e33a5ce28af7adc38e1）。
- 精确 nodeid：tests/test_scenarios.py::test_s_forward_tag_mismatch — FAIL / call；断言 tests/test_scenarios.py:1552（assert fwd.forward_mask == 0，实测 255）。
- 需求：Q-FORWARD（场景 S-FORWARD-TAG-MISMATCH，inferred）。
- 受验 RTL：Uncache/Uncache.scala L570-L572、L582-L590；Uncache/Uncache.sv L1471-L1474、L1541-L1573、L4403-L4436。
- 原始波形：results/20261225T123048Z-7d3181b5/waveforms/main/dut-23.fst（同 run，已采集并分析，窗口 0..39，关键窗口 11..17）；原始日志在同 run stdout.log 与 cases.json。

- 交付波形：[打开 waveform.fst](waveform.fst)（原轮已采集，未核对采样）
- 核验记录：`FAIL` / `unconfirmed`；`results/20261225T123048Z-7d3181b5`；`tests/test_scenarios.py::test_s_forward_tag_mismatch`；[原运行的本例日志](original.log)。
