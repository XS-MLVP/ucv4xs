
# Uncache：forward 标签不匹配且 matchInvalid=1 时仍输出命中 mask/data · BUG-001-CASE-001

**项目/版本**：Uncache（ut_project，Toffee UT；运行构建 DUTUncache build_id 3f6bd6e008f86fde8fa62acadeae3093b81d9624e16e33a5ce28af7adc38e1，受验 RTL Uncache/Uncache.sv SHA-256 b8a32965227a6b7a39eef5d3433caa324fb6db91b506c00aa6703a6ef9017550）。

**主题**：非空缓冲下 forward 请求 vaddr 与 paddr 指向不同块时，matchInvalid 拍仍把错配 store 的数据作为命中输出（forwardMask 置位）。

**依据**：候选验证规格 S-FLUSH-TAG-MISMATCH（Q-FLUSH）与 S-FORWARD-TAG-MISMATCH（Q-FORWARD）；两者依据均为 inferred（input_inventory.json 的 documents 为空，未取得独立确认合同）；同轮 call 诊断、WaveInfo 原始波形与受验 RTL 定位见下。

**报告状态**：FAIL / open / unconfirmed；未修复。

## 1. Bug 概述

缓冲中已有 inflight store 条目（paddr/vaddr=0xB0000，数据 0x0123456789ABCDEF），非空条件下注入 forward 请求：s0 拍 vaddr=0xB0000，s1 拍 paddr=0xC0000，s1Kill=0。波形首错拍为 t=23：s2Resp_bits_matchInvalid=1 的同时 forwardMask_0=1 且 forwardData_0=0xEF（forwardData_1=0xCD），实例端口和顶层 TOP.Uncache_top 输出一致。按候选合同，matchInvalid 报告拍不得把错配 store 数据当作命中输出；期望 forwardMask=0。用例在后续断言 fwd.forward_mask == 0 处失败（实测 255）。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | Uncache，forward_0 两级流水 s0/s1 到 s2Resp 输出 |
| 触发条件 | 先由 LSQ 接受并发出 store 条目（0xB0000，mask=0xFF，data=0x0123456789ABCDEF），再注入 s0Req_valid=1、vaddr=0xB0000、s1Req_paddr=0xC0000、s1Kill=0 的 forward 请求 |
| 直接错误 | t=23 s2Resp 在 matchInvalid=1 同时输出 forwardMask_0=1、forwardData_0=0xEF；期望 forwardMask=0、无有效命中数据 |
| 受影响机制 | forward 响应命中掩码/数据没有被标签不匹配条件门控 |
| 最终现象 | call 断言 fwd.forward_mask==0 失败，ForwardResp.forward_mask=255 而 match_invalid=1 |
| Bug 类型 | 设计（RTL）行为候选；因需求 basis 为 inferred，分类保留 unconfirmed |
| 修复原则 | 标签不匹配拍保持 matchInvalid=1 与排空，但 forwardMask 不得置位；正常标签匹配命中必须保持不变 |

## 3. 相关硬件架构

上游 LSQ 通过 io_lsq_req_* 送请求，LSQ 请求在 io_lsq_req_valid && io_lsq_req_ready 的上升沿被接受，经条目缓冲后在 auto_client_out_a_* 发往 TL；下游 TL 通过 auto_client_out_d_* 返回响应。loadunit 通过 io_forward_0_s0Req_*（vaddr）与 s1Req_paddr/s1Kill 送两级 forward 请求，Uncache 在 s2Resp_* 返回 valid、forwardMask_0..15、forwardData_0..15 和 matchInvalid。o_unload 不是本次接口。

波形层次前缀一次列出：实例信号为 TOP.Uncache_top.Uncache.*，顶层输出为 TOP.Uncache_top.*。实例端口 io_forward_0_s2Resp_valid 驱动顶层 io_forward_0_s2Resp_valid，matchInvalid/forwardMask/forwardData 同样向顶层引出。s2Resp_* 由 f1 寄存器状态组合输出，没有独立的输出采样沿；s0/s1 输入在时钟上升沿被采样。

## 4. 正常行为与规范依据

本笔以候选验证规格 S-FLUSH-TAG-MISMATCH（requirement Q-FLUSH）与 S-FORWARD-TAG-MISMATCH（Q-FORWARD）为独立判据：缓冲非空时 forward vaddr/paddr 标签不匹配置 s2Resp_bits_matchInvalid 并触发排空；matchInvalid 报告拍不得把错配 store 数据作为命中输出。按本笔输入，store 条目块为 0xB0000，forward s0Req_vaddr=0xB0000 与 s1Req_paddr=0xC0000 的地址块不同，因此 paddr 标签不匹配，期望 matchInvalid=1 且 forwardMask=0、无有效命中的数据；同时缓冲非空应触发 drain，随后已接受条目结清、empty 后恢复接收。因文档清单为空、该候选合同 basis 为 inferred，未取得独立 confirmed 合同，故分类保留 unconfirmed。

## 5. 当前 RTL 行为

受验文件 Uncache/Uncache.scala L570-L572 只将标签匹配差异写入 f1_tagMismatchVec（并包含 && !f1_kill），该信号用于 matchInvalid 与排空判定；L582-L590 中 forward.s2Resp.bits.matchInvalid := f1_tagMismatchVec(i)，而 forwardMask 仅在 f1_fwdMask(j) && f1_fwdValid 时置真，forwardData 直接输出 f1_fwdData(j)，均未按 f1_tagMismatchVec 或 !f1_kill 门控。生成 RTL Uncache/Uncache.sv L4403-L4436 体现同一结构：io_forward_0_s2Resp_valid = f1_fwdValid（L4403），forwardMask_0 = _f1_fwdMask_T_2[0] & f1_fwdValid（L4404），forwardData_0 = _f1_fwdData_T_2[7:0]（L4420），matchInvalid = f1_tagMismatchVec_0（L4436）；f1_tagMismatchVec_0 的生成式 L1541-L1573 仅额外与 ~f1_kill，不进入 mask/data 赋值。按本笔数值：f1_fwdValid=1、f1_kill=0、f1_tagMismatchVec_0=1、f1_fwdPAddr=0xC0000（bit3=0），_f1_fwdMask_T_2 低位来自条目 mask=0xFF，因此实例与顶层均得到 forwardMask_0=1、forwardData_0=0xEF（条目 data 0x0123456789ABCDEF 的最低字节）。以上波形取值为实测，RTL 语句解释为源码推断。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 t=21 | clock 上升沿：io_lsq_req 已完成 store 接受并已在 TL A 发出，states_0_valid=1、states_0_inflight=1、entries_0_cmd=00001(XWR)、entries_0_data=0x0123456789ABCDEF；同时 s0Req_valid=1、s0Req_vaddr=0xB0000 | f1_fwdValid=0、do_uarch_drain=0 | s2Resp_valid=0、matchInvalid=0、forwardMask_0=0 |
| 采样前值 t=22 | clock=0；s0Req_valid=1 保持、s1Kill=0；s0Req_vaddr 仍为 0xB0000 | f1_fwdValid=0、f1_tagMismatchVec_0=0 | s2Resp_valid=0、forwardMask_0=0 |
| 首错／有效沿 t=23 | clock=1 上升沿：s1Req_paddr=0xC0000（与 store 块不同）、s1Kill=0；s2Resp 由 f1 状态组合输出，无单独采样沿 | f1_fwdValid=1、f1_kill=0、f1_tagMismatchVec_0=1、f1_fwdPAddr=0xC0000、states_0_inflight=1 | 期望 matchInvalid=1 且 forwardMask_0=0；实测实例与顶层 matchInvalid=1、forwardMask_0=1、forwardData_0=0xEF、forwardData_1=0xCD |
| 沿后结果 t=24 | clock=0，输入保持 | f1 状态保持 | 上述错配命中 mask/data 在响应拍持续有效 |
| 排空后 t=25 | s0Req_valid 已撤，s0Req_vaddr 清零 | do_uarch_drain=1（由 matchInvalid 触发） | io_lsq_req_ready=0；排空门控生效，但首错响应已输出 |

## 7. 设计意图与边界

标签匹配的正确命中必须保持输出完整 mask/data：同轮 S-FORWARD-HIT-PARTIAL 与 S-FORWARD-MISS 已通过，前者验证相同 vaddr/paddr 下 mask=0xFF 与正确数据，后者验证无匹配时 mask=0、matchInvalid=0。本 CASE 只要求：遇到 vaddr/paddr 标签不匹配时，matchInvalid 仍置位、缓冲非空仍触发排空、已接受请求仍结清，但不能在 s2Resp 报告拍把错配 store 字节作为命中掩码输出。不得为修复本 CASE 而把正常匹配命中一并屏蔽（例如永久屏蔽全部 forwardMask），也不能把 Q-RESET/Q-LEGAL 等 open 合同问题并入本 CASE。

## 8. 故障传播与影响

首个可见错误已在 DUT 端口出现：t=23 的 s2Resp 同时向 loadunit 和顶层输出 matchInvalid=1 与 forwardMask_0=1、forwardData_0=0xEF。若上游 loadunit 只依据 mask 采纳前递数据，可能把错配 store 的字节当作命中结果消费；该后果属于基于端口的可能影响，本层未执行父级 loadunit 消费模型，不能声称父级已实际发生错误。排空触发（t=25 do_uarch_drain=1、io_lsq_req_ready=0）和随后 empty/恢复路径在本节点流程中观测到，说明错误集中在响应命中资格而未阻断排空。

## 9. 根因分析

候选不变量是「matchInvalid 标记的响应不是有效命中，其 forwardMask 不应置位」。当前实现把标签匹配结果只用于独立的 matchInvalid 位和 drain 触发，未把同一 f1_tagMismatchVec_0 并入 s2Resp 的 mask/data 资格判定：forwardMask 仅由 f1_fwdMask 与 f1_fwdValid 决定，而 f1_fwdValid 对命中与错配请求相同为 1。本笔数值直接展示这一混淆：f1_kill=0 时 f1_tagMismatchVec_0=1，但 f1_fwdValid=1 使 forwardMask_0 仍等于 1。已排除 monitor 采样假象：实例端口与顶层端口在 t=23、t=24 的取值一致，且独立模型期望 0；已排除「mask 恒不工作」：同轮正常匹配命中与 miss 对照均通过。

## 10. 修复建议

候选 RTL 位置 Uncache/Uncache.scala L583-L589 与生成文件 Uncache/Uncache.sv L4404-L4419：在计算 forwardMask 时加入 !f1_tagMismatchVec(i) 资格条件，保留 matchInvalid、s2Resp.valid 和排空逻辑不变。最小候选 diff（候选，未应用／未复验）：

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

需要保持的相邻输入：S-FORWARD-HIT-PARTIAL（相同块匹配，mask=0xFF 且逐字节数据正确）与 S-FORWARD-MISS（无匹配，mask=0、matchInvalid=0、不排空）；还必须保留本 CASE 中 matchInvalid=1、排空和 empty 后恢复的预期行为。能推翻建议的观察：若确认需求允许 matchInvalid 拍同时输出 mask（或上游 loadunit 在 matchInvalid=1 时忽略 mask），则首错判据本身需由外部合同裁定；当前候选合同不允许。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入 S-FLUSH-TAG-MISMATCH（store 0xB0000，forward vaddr=0xB0000/paddr=0xC0000） | t=23 matchInvalid=1 同时 forwardMask_0=1、forwardData_0=0xEF，响应 mask=255 | matchInvalid=1 且 forwardMask=0、无有效命中数据，排空与恢复不变 | 未复验 |
| 相邻对照 S-FORWARD-HIT-PARTIAL / S-FORWARD-MISS（同 run） | 正常命中 mask=0xFF 数据正确 PASS；无匹配 mask=0、matchInvalid=0 PASS | 修后仍保持正常命中与无匹配行为 | 未复验 |

## 12. 结论

本 CASE 已由同轮原始波形确认：端口在 matchInvalid=1 的响应拍仍输出错配 store 的 mask/data，根因定位到 s2Resp mask/data 未按标签不匹配资格门控；保留原始 FAIL，未删断言或放宽期望。因独立需求合同 basis 为 inferred，分类保留 unconfirmed；关闭条件为设计/接口负责人确认 Q-FLUSH/Q-FORWARD 独立合同、应用候选修复并在修后构建复跑本节点与相邻命中/未命中对照。

## 13. 参考信息

- 运行/回执：results/20261225T123048Z-7d3181b5（full，seed 17，构建 DUTUncache build_id 3f6bd6e008f86fde8fa62acadeae3093b81d9624e16e33a5ce28af7adc38e1）。
- 精确 nodeid：tests/test_scenarios.py::test_s_flush_tag_mismatch — FAIL / call；断言位置 tests/test_scenarios.py:1389（assert fwd.forward_mask == 0，实测 255）。
- 需求：Q-FLUSH（场景 S-FLUSH-TAG-MISMATCH），相关 forward 语义参照 Q-FORWARD（S-FORWARD-TAG-MISMATCH）；均为 inferred。
- 受验 RTL：Uncache/Uncache.scala L570-L572、L582-L590；Uncache/Uncache.sv L1471-L1474、L1541-L1573、L4403-L4436。
- 原始波形：results/20261225T123048Z-7d3181b5/waveforms/main/dut-20.fst（本例已采集并分析；窗口 0..49，关键窗口 20..27）。原始日志见同 run stdout.log 与 cases.json。

- 交付波形：[打开 waveform.fst](waveform.fst)（原轮已采集，未核对采样）
- 核验记录：`FAIL` / `unconfirmed`；`results/20261225T123048Z-7d3181b5`；`tests/test_scenarios.py::test_s_flush_tag_mismatch`；[原运行的本例日志](original.log)。
