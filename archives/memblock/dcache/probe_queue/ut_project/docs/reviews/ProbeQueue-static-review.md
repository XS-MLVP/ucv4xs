
# ProbeQueue 静态候选审查

## 范围、输入盘点与依据状态

本轮通过 `UTProject(action="inspect")` 确认 8 份已盘点来源的真实路径与当前指纹，与 `ut_project/results/input_inventory.json` 中 `rtl` 字段逐项一致：

| 来源路径 | 当前盘点指纹（SHA-256） | 文件类型/归属 |
|---|---|---|
| `ProbeQueue/ProbeQueue.sv` | `f42cfa8d5b20aceaa17da259fa9b3ff263c24fbba9a95fc0959990762b626746` | 生成 RTL 顶层 |
| `ProbeQueue/ProbeEntry.sv` | `e9ab15d46a30d0c432487fc837fe7ff905833159b059ce54605757a0a1173a4e` | 生成 RTL probe 条目叶块 |
| `ProbeQueue/EccEvictEntry.sv` | `95663feb9b87c4613546ff2d1073531ca8a13351ff2e59c11f083d71579474e1` | 生成 RTL tag evict 叶块 |
| `ProbeQueue/EccEvictEntry_1.sv` | `5043d3b3f5989a368a01c64c6aa743ff92af0bc387c2054c0d1e6ba1eab24f5b` | 生成 RTL data evict 叶块 |
| `ProbeQueue/RRArbiter10_MainPipeReq.sv` | `6dbe98abb68424a626de92dae3a89ac2ed813ef2fd94c3aaaac3d4fd0c53c33e` | 生成 RTL 10 路 RR 仲裁 |
| `ProbeQueue/Arbiter2_ProbeResp.sv` | `9576dc5b2a3e56e98946648a5cce7f8421da4ddc667805a50cdbbbe5acaee294` | 生成 RTL 2 路响应合并 |
| `ProbeQueue/Probe.scala` | `0a6caf41084bf679459c97e43cf84488ddbb4e34adcf9d48a2f2c9ca96fc24ad` | Chisel 源定义 |
| `ProbeQueue/DCacheWrapper.scala` | `c52c521b927b8a6519d8e589baf6f612d7f606bf8c9fa47ee61ea6e0cd2beb4b` | 父块连接上下文，不在 `filelist.f` |

本阶段依据 `ut_project/docs/spec/design/ProbeQueue.md` 的行为族 G-PROBE-ACCEPT、G-PROBE-REQ、G-LRSC-BLOCK、G-ENTRY-LIFE、G-EVICT、G-ARB、G-PERF、G-RESET、G-LEGAL-DOMAIN，以及 PQ-REQ-001..011、CP-* 与 OP-01..OP-20 进行静态对照。当前 `document_mode=derive`、`documents={}`，没有独立签核规格可把要求提升为 `confirmed`；OPEN-001..OPEN-005 全部保持 open。本阶段未运行 DUT、未编写用例、未生成波形，不把静态疑点写成动态确认缺陷，也不把设计边界或观察缺口伪装成已确认 Bug。

## 逐源审阅

### ProbeQueue/ProbeQueue.sv

- 受理与分配：`allocate` 为 8 个条目 `io_req_ready` 的 OR（第 206-214 行），`io_mem_probe_ready = allocate`（第 707 行）；`alloc_idx` 按 0..7 最低空闲编号优先编码（第 215-226 行），第 226 行用 `{2'h3, ~_entries_6_io_req_ready}` 表达 6/7 的剩余分支；各条目 `io_req_valid` 用 `alloc_idx == i & allocate & io_mem_probe_valid` 产生（第 454、479、504、529、554、579、604、629 行）。对照 `Probe.scala#L221-267`，分配逻辑与生成 RTL 一致，未见双分配或空闲表越界。
- 字段捕获与位宽：probe `vaddr` 由 `{36'h0, io_mem_probe_bits_data[2:1], io_mem_probe_bits_address[11:0]}` 构造为 50-bit（第 227-228 行），对应 `Probe.scala#L228-241` 的别名位与地址低 12 位拼接；`needData` 取 `data[0]`（第 458 等行），`param` 原样透传，`addr` 全 48-bit 保存；条目 `id` 为 `{3'h0, io_id}`。位宽拼接与设计规格 PQ-REQ-002/003 及 OP-03/OP-07 的推断一致，高 36 位恒零与别名位含义仍属 OPEN-005/OP-03 的待确认边界。
- LR/SC 与 update_resv_set：`resvsetProbeBlock` 为无复位寄存器（第 248、286-293 行），每拍根据 `io_update_resv_set` 或 `io_lrsc_locked_block_valid` 与候选/已选地址的 `[47:6]` 块比较更新；`_selected_lrsc_blocked_T = pipe_req_arb_io_out_ready & _pipe_req_arb_io_out_valid`（第 236-237 行）等价于 `Probe.scala#L289-294` 的 `out.fire`。输出级阻塞作用于所有已选请求（probe 与 tag/data evict 共用），见候选 S-LRSC-EVICT-1 与 OP-20。
- 输出缓冲与握手：`pipe_req_arb_io_out_ready = ~selected_req_valid | perfEvents_0_2`（第 250 行），`perfEvents_0_2 = io_pipe_req_ready & io_pipe_req_valid_0`（第 249 行），`io_pipe_req_valid_0 = selected_req_valid & ~resvsetProbeBlock`（第 251 行）；`selected_req_valid` 在 `_selected_lrsc_blocked_T` 时置 1、在 `perfEvents_0_2` 且无新选中时清 0（第 263-268 行），与 `Probe.scala#L298-306` 同拍成交并切换下一请求的语义一致。背压或阻塞时 `out_ready=0`，`selected_req_bits_*` 保持（第 271-285 行），未见丢请求或重复成交的静态路径。
- 响应合并：`_GEN = ~io_pipe_resp_valid & _evictRespArb_io_out_valid`（第 230 行），`evict_pipe_resp_valid = _GEN | io_pipe_resp_valid`，id 在 `_GEN` 时取 evict 仲裁 id、否则取 `io_pipe_resp_bits_id`，replay 在 `_GEN` 时强制为 1（第 231-234 行）；`evictRespArb.io_out_ready = ~io_pipe_resp_valid`（第 703 行）。该路径与 `Probe.scala#L218-219,280-284` 一致：probe_resp 有效时优先，evict done_resp 等待；tag/data 均空闲时 `entries_7_io_retry_ready` 为 1（第 229 行）。
- perf 计数：`perfValidCount` 只对 8 个 `_entries_*_io_block_addr_valid`（即 `|state`，第 148 行）做 4-bit PopCount（第 294-308 行），阈值 `<2`、`>2 & <5`、`>4 & <7`、`>6`（第 311-318 行）对应 0..1、3..4、5..6、7..8，count=2 不命中任何分类；`perf_0` 来自 `perfEvents_0_2`，输出再经两级寄存（第 309-310、722-726 行）。与 `Probe.scala#L326-333` 及设计规格 OPEN-004/OP-12 的推断一致；统计范围不含 tag/data evict 的合同问题保留为观察边界。
- 复位与未复位寄存器：异步复位只清 `selected_req_valid`（第 263-269 行）和条目的 `state/replaying`；`selected_req_bits_*`、`resvsetProbeBlock`、`perfValidCount`、`io_perf_*_value_REG*` 无复位（第 271-319 行）。见候选 S-PERF-RESET-1 与 S-RESET-PAYLOAD-1，以及设计规格 OP-17/OP-18/R7/R12。
- 其他：`Probe.scala#L309-315` 的 opcode 与同块 probe 冲突断言未出现在生成 RTL；生成端口无 B.source/opcode 与错误输出，按 OPEN-001/OP-01/OP-15 作为合法输入域边界保留，不把非法 probe 结果作为功能反例。

### ProbeQueue/ProbeEntry.sv

- 状态机：`state` 为 2-bit，`io_req_ready = state == 0`（第 78 行）；接受时 `state <= 1`（第 95-96 行）；`state == 1` 且 `io_pipe_req_ready & io_pipe_req_valid_0` 时进入 `state <= 2`（第 93-94 行）；`state == 2` 且 `io_pipe_resp_valid & bits_id == io_id` 时 `state <= {1'h0, bits_replay}` 并更新 `replaying`（第 89-92 行），即 replay=0 释放、replay=1 回请求态。与 `Probe.scala#L130-195` 的 `s_invalid/s_pipe_req/s_wait_resp` 语义一致。
- 请求有效与重试：`io_pipe_req_valid_0 = state == 1 & ~io_pipe_req_valid_REG & (~replaying | io_retry_ready)`（第 82-83 行）；`io_pipe_req_valid_REG` 每拍记录 `lrsc_blocked`（第 105-109 行），接受拍用 `io_req_bits_addr[47:6]`，否则用已保存 `req_addr[47:6]`，等价于 `Probe.scala#L157-166` 的 `RegNext(lrsc_blocked)` 延迟一拍抑制。`io_retry_ready` 由顶层两 evict 条目空闲合成，replay=1 时需等待其释放。
- 字段与位宽：`req_addr` 48-bit、`req_vaddr` 50-bit、`req_param` 2-bit、`req_needData` 1-bit 在 `_GEN = state==0 & io_req_valid` 时捕获（第 79、99-104 行）；请求字段直接输出这些寄存器，`id = {3'h0, io_id}`（第 143-147 行）；`io_block_addr_valid = |state`（第 148 行）。位宽与零扩展符合设计规格 PQ-REQ-002/003 与 OP-07/OP-14 的推断。
- 静态疑点：响应只在 `state == 2` 被消费，若匹配响应与请求握手同拍到达（state 仍为 1）会被忽略，见候选 S-RESP-SAMECYCLE-1。未发现其他越界或未连接字段。

### ProbeQueue/EccEvictEntry.sv

- 状态机：`state` 为 2-bit，`io_req_ready = state == 0`（第 77 行），接受后 `state <= 1`（第 90-91 行），请求握手后 `state <= 2`（第 88-89 行），`state == 2 & io_pipe_done` 时 `state <= {2{req_probe}}`（第 86-87 行，probe=1 进 waitRetry=3，否则回 empty=0），`&state`（即 waitRetry）且 `io_done_resp_ready` 时回 empty（第 84-85 行）。与 `Probe.scala#L69-115` 的 empty/issue/waitResp/waitRetry 顺序一致。
- 字段与位宽：`req_addr/vaddr/way_en/clean_only/probe/probe_id` 在接受拍捕获（第 93-101 行）；输出 `vaddr = {req_vaddr[49:6], 6'h0}`、`addr = {req_addr[47:6], 6'h0}`（第 135-136 行）实现 64B 块对齐，`id = {3'h0, req_probe_id}`（第 137 行）；`done_resp_valid = &state`，`done_resp_bits_id = req_probe_id`（第 138-139 行）。与设计规格 PQ-REQ-007、OP-05/OP-07/OP-10 的推断一致；地址低 6 位清零的消费者合同仍见 OPEN-005。
- 静态疑点：`io_pipe_done` 只在 `state == 2` 被消费，若完成事件与请求握手同拍到达会被忽略，见候选 S-EVICT-SAMECYCLE-1。另 `io_done_resp_bits_id` 直接使用 `req_probe_id`，若上游 probe_id 非法则可能消费后无匹配条目，此合法域边界见 OPEN-005/OP-19，不单独算作 RTL 缺陷。

### ProbeQueue/EccEvictEntry_1.sv

- 逐行对照 `EccEvictEntry.sv` 与 `EccEvictEntry_1.sv`（均 141 行），除模块名分别为 `EccEvictEntry` 与 `EccEvictEntry_1` 外内容一致；状态机、位宽、`&state` waitRetry 判定、块对齐输出与 `done_resp` 输出均相同。tag/data 的差异由顶层实例化时输入来源与 `RRArbiter10_MainPipeReq` 的输入 8/9 固定字段（local_evict_tag）区分，见下文。未发现该副本引入的额外静态差异。

### ProbeQueue/RRArbiter10_MainPipeReq.sv

- 仲裁控制：`ctrl_validMask_grantMask_lastGrant` 为 4-bit 无复位寄存器（第 313、393-396 行）；各输入掩码 `grantMask_i = lastGrant < i`（第 314-329 行），输入 8 使用 `~lastGrant[3]` 等价于 `lastGrant < 8`，输入 9 使用 `lastGrant < 9`；`io_chosen_choice` 先选掩码后有效的最低编号，若无掩码命中再按 0..9 优先级回退（第 356-392 行）。已静态核对 only-8/only-9 与 lastGrant=8/9 的边界，回退分支 `{3'h4, ~io_in_8_valid}` 在 in_8 有效时选 8、否则选 9，未见空授权。
- 握手与更新：`io_out_valid_0 = _GEN_4[io_chosen_choice]`（第 203 行）；`lastGrant` 仅在 `io_out_ready & io_out_valid_0` 更新为 `io_chosen_choice`（第 394-395 行）。各 `io_in_i_ready` 为掩码优先级与 `io_out_ready` 的组合（第 415-433 行），与标准 RRArbiter 行为一致。
- 固定字段与位宽：packed array `_GEN*` 的索引 8/9 对应 tag/data evict：`cmd=5'h10`、`probe_param=2'h2`、`probe_need_data=1`、`local_evict=1`、`local_evict_tag` 仅索引 8 为 1、`local_evict_clean_only/way_en` 透传输入 8/9；索引 0..7 的 probe 对应字段为 0 或透传（第 133-312、435-444 行）。与 `Probe.scala#L89-104`、设计规格 PQ-REQ-003/007 与 OP-06/OP-13 的推断一致。
- 静态疑点：`lastGrant` 无复位，复位后首次仲裁起点取决于未初始化/随机值；见候选 S-ARB-RESET-1 与 OPEN-005/OP-16。

### ProbeQueue/Arbiter2_ProbeResp.sv

- 组合逻辑：`io_in_0_ready = io_out_ready`、`io_in_1_ready = ~io_in_0_valid & io_out_ready`、`io_out_valid = io_in_0_valid | io_in_1_valid`、`io_out_bits_id = io_in_0_valid ? io_in_0_bits_id : io_in_1_bits_id`（第 14-17 行）。在顶层 `in_0` 为 tagEvict `done_resp`、`in_1` 为 dataEvict `done_resp`，故 tag 优先于 data，且 `io_out_ready = ~io_pipe_resp_valid` 保证 probe_resp 优先。未发现组合环或位宽问题；该模块本身无时钟/状态。

### ProbeQueue/Probe.scala

- 该文件是生成 RTL 的 Chisel 源定义，逐项对照了 `ProbeReq/ProbeResp/EccEvictReq`、`EccEvictEntry#L60-115`、`ProbeEntry#L117-202`、`ProbeQueue#L204-335`：状态编码、字段捕获、`lrsc_blocked` 的 `RegNext`、`selected_lrsc_blocked` 与 `resvsetProbeBlock` 的 `RegNext`、`pipe_req_arb.io.out.ready`、`evictRespArb.io.out.ready = !io.pipe_resp.valid`、`perfValidCount` 阈值与 RTL 逐项一致。
- 源码断言 `Probe.scala#L309-315`（`probe_conflict` 与 `opcode === TLMessages.Probe`）未出现在生成 RTL；`ProbeReq` 的 `source/opcode` 与 `MainPipeReq` 的若干常量字段在生成端口被裁剪，按 OPEN-001/OP-01/OP-13/OP-15 记录为设计边界与观察缺口，不按 RTL 擅自改平要求。
- 静态疑点与 RTL 侧一致：响应同拍消费边界、无复位寄存器（lastGrant、resvsetProbeBlock、selected/perf/req 数据寄存器）与 evict 输出级 LRSC 阻塞范围均以 RTL 行号登记为候选，未由源码注释直接断言为缺陷。

### ProbeQueue/DCacheWrapper.scala

- 该文件不在 `ProbeQueue/filelist.f` 中，只提供父块连接上下文：`val probeQueue = Module(new ProbeQueue(edge))`（第 1126 行），`probeQueue.io.tag_evict <> tagEvictArb.io.out`、`data_evict <> dataEvictArb.io.out`、`evict_done <> mainPipe.io.evict_done`（第 1137-1139 行），`block_decoupled(probeArb, probeQueue.io.mem_probe, missQueue.io.probe.block)`（第 1680 行），`lrsc_locked_block/update_resv_set` 来自 `mainPipe`（第 1681-1682 行），`probeQueue.io.pipe_req <> mainPipe.io.probe_req`、`pipe_resp := mainPipe.io.probe_resp`（第 1689-1690 行）。这些连接支持父块合法输入域与 evict 完成来源的上下文，不定义 ProbeQueue 内部行为族，不作为本 DUT 的行为证据或覆盖信用；未发现该层连接与生成端口不匹配。

## 设计边界、观察缺口与真实静态疑点

| 类别 | 项目 | 依据/影响 | 后续处置 |
|---|---|---|---|
| 设计边界 | B 通道 source/opcode 与同块在途冲突检查不在生成 RTL | `Probe.scala#L309-315` 断言被裁剪，生成端口无 source/opcode；OPEN-001/OP-01/OP-15 | 合法域由父块/上游保证；动态只施加合法 ProbeBlock，不将非法 probe 作为反例或覆盖信用 |
| 设计边界 | ProbeAck/数据返回、实际 evict 执行、LR/SC 保留集合维护、perf 汇总 | 由 MainPipe/DCache 顶层或 CSR 承接（设计规格责任边界表） | 保持 out-of-domain，不计入本层通过 |
| 观察缺口 | B.data[255:3] 未存未转发；probe vaddr 高 36 位恒零；evict addr/vaddr 低 6 位清零；id/perf 零扩展；MainPipeReq 常量与 block_addr 裁剪 | OP-02/03/05/06/07/11/13/14，OPEN-005 | 保留未证明边界；取得消费者合同后再关闭，不能按端口现状改小要求 |
| 观察缺口 | `perfValidCount` 仅统计 8 个 probe 条目、不含 evict；count=2 无分类；perf 延迟 2/3 拍；perf 寄存器无复位 | `ProbeQueue.sv#L294-318`，OPEN-004/OP-12/R11 | 按 inferred 模型建立期望并披露，向 owner 确认统计范围与延迟 |
| 观察缺口 | evict `done_resp` 的 `probe_id` 合法域与无独立 done_resp 端口 | `ProbeQueue.sv#L230-234,696-706`，OPEN-005/OP-19 | 确认父块保证 probe_id 对应等待条目；错误 id 不作为正常功能反例 |
| 真实静态疑点 | 响应/完成事件同拍到达可能被忽略 | 候选 S-RESP-SAMECYCLE-1、S-EVICT-SAMECYCLE-1 | 先确认父块响应最小延迟合同；再构造合法同拍实验并核对波形 |
| 真实静态疑点 | 输出级 LRSC/update_resv_set 阻塞是否应覆盖 evict | 候选 S-LRSC-EVICT-1；`ProbeQueue.sv#L286-293`；OPEN-005/OP-20 | 向 owner 确认阻塞范围；构造合法 probe/evict 混合阻塞实验 |
| 真实静态疑点 | 无复位寄存器在复位后初值/载荷/仲裁起点边界 | 候选 S-PERF-RESET-1、S-RESET-PAYLOAD-1、S-ARB-RESET-1；OPEN-003/004/005、OP-16/17/18 | 确认复位取消与 perf/仲裁起点合同；在原生仿真检查首拍观察值，不把未复位值当期望 |

## 静态候选（typed YAML）

```yaml
kind: static_review
dut: ProbeQueue
sources:
  - path: ProbeQueue/ProbeQueue.sv
    review: "已逐项审阅受理分配、字段捕获、LRSC/update_resv_set 阻塞、selected_req 输出缓冲、响应合并、perf 计数与无复位寄存器；分配与握手路径与 Probe.scala 一致，静态疑点见 S-LRSC-EVICT-1、S-PERF-RESET-1、S-RESET-PAYLOAD-1；B source/opcode 断言裁剪与多个观察缺口按 OPEN-001/005 保留。"
  - path: ProbeQueue/ProbeEntry.sv
    review: "已逐项审阅 s_invalid/s_pipe_req/s_wait_resp 状态机、lrsc_blocked 的 RegNext 抑制、replaying/retry_ready 约束、字段捕获与零扩展 id；响应只在 state==2 消费，存在同拍响应边界候选 S-RESP-SAMECYCLE-1；其余位宽与控制路径未发现静态异常。"
  - path: ProbeQueue/EccEvictEntry.sv
    review: "已逐项审阅 empty/issue/waitResp/waitRetry 状态机、请求字段捕获、块对齐 addr/vaddr 与 done_resp 输出；io_pipe_done 只在 state==2 消费，存在同拍完成边界候选 S-EVICT-SAMECYCLE-1；req_probe_id 合法域按 OPEN-005/OP-19 作为边界。"
  - path: ProbeQueue/EccEvictEntry_1.sv
    review: "已与 EccEvictEntry.sv 逐行对照，除模块名外内容一致；状态机、位宽、块对齐与 done_resp 逻辑相同，未发现该副本引入的额外静态差异。"
  - path: ProbeQueue/RRArbiter10_MainPipeReq.sv
    review: "已审阅 10 路 RR 掩码与回退优先级、lastGrant 握手更新、输入 8/9 的 local_evict 固定字段及 packed array 索引；边界 only-8/only-9 与 lastGrant=8/9 静态核对无空授权；lastGrant 无复位，登记候选 S-ARB-RESET-1。"
  - path: ProbeQueue/Arbiter2_ProbeResp.sv
    review: "已审阅 2 路组合仲裁：in_0（tag）优先于 in_1（data），out_ready 由顶层 ~io_pipe_resp_valid 驱动保证 probe_resp 优先；无时钟状态、无组合环或位宽问题。"
  - path: ProbeQueue/Probe.scala
    review: "已对照源定义与生成 RTL 的状态编码、字段捕获、lrsc_blocked/selected_lrsc_blocked/resvsetProbeBlock 的 RegNext、输出握手、响应合并与 perf 阈值；源码断言 source/opcode 与 probe_conflict 未保留在生成 RTL，按 OPEN-001 保留两侧证据，不把源码注释当作已确认规格。"
  - path: ProbeQueue/DCacheWrapper.scala
    review: "已核对 ProbeQueue 实例与父块连接上下文（tag/data evict 仲裁、evict_done、mem_probe 适配、lrsc/update_resv_set、pipe_req/pipe_resp）；该文件不在 filelist.f，不定义 ProbeQueue 内部行为族，仅作父块合法输入域与承接层上下文，不作为本 DUT 行为证据。"
candidates:
  - id: S-RESP-SAMECYCLE-1
    source: ProbeQueue/ProbeEntry.sv
    line: 89
    hypothesis: "ProbeEntry 仅在 state==2（s_wait_resp）消费匹配响应；若父块在 probe 请求握手同拍（state==1）返回匹配 io_pipe_resp，该响应会被忽略并丢失，条目可能停在等待响应或重发。"
    trigger: "条目处于 state==1，io_pipe_req_valid && io_pipe_req_ready 的上升沿同时出现 evict_pipe_resp_valid 且 bits_id==io_id。"
    next_experiment: "若 owner 确认等待态之前的同拍响应属于必须接受的独立合同，再补合法同拍响应场景并核对条目是否消费该响应；当前按验证规格 PQ-SCN-RESP-COMPLETE 的 inferred 期望（非等待态响应无影响）记录，OPEN-003 保持 open。"
    status: ruled-out
    evidence: "当前签名全量 results/20261225T131520Z-04ea0ba0 的 tests/test_basic_api.py::test_probe_response_complete_ignores_early_and_mismatched 在 state==1 提前给出匹配 id=0、replay=0 响应后断言条目未完成，随后仍发出字段正确的 probe 请求并在后续等待态匹配响应上完成；独立模型与场景 PQ-SCN-RESP-COMPLETE 的期望规定非等待态响应不改变后续请求/完成序列，故“忽略导致挂起/重发”的缺陷假设在该触发下被反证。范围仅限非等待态响应；若 owner 确认同拍响应必须被接受（OPEN-003），需重开。"
  - id: S-EVICT-SAMECYCLE-1
    source: ProbeQueue/EccEvictEntry.sv
    line: 86
    hypothesis: "EccEvictEntry 仅在 state==2（waitResp）消费 io_pipe_done；若 evict 完成事件与 local evict 请求握手同拍到达（state==1），完成事件被忽略，条目可能无法离开 waitResp 且不产生 done_resp。"
    trigger: "evict 条目处于 state==1，io_pipe_req_ready && io_pipe_req_valid 的上升沿同时 io_evict_done_valid 且 bits 选择该 tag/data 条目。"
    next_experiment: "先向父块/owner 确认 io_evict_done 相对 local evict 请求的最小完成延迟与合法到达时序（OP-10/OPEN-005）；若允许同拍或等待态之前完成，再构造合法同拍场景并观察条目状态、done_resp 与后续回收；当前声明的合法历史为 io_evict_done 仅在对应条目等待态给出，故不施加该提前激励。"
    status: unconfirmed
    evidence: "当前签名全量 results/20261225T131520Z-04ea0ba0（35 PASS / 0 FAIL）中既有 evict 用例（tests/test_basic_api.py::test_evict_tag_and_data_request_fields_and_completion、test_evict_probe_done_resp_merged_replay_retries_probe、test_evict_done_resp_priority_probe_resp_then_tag_over_data）均在请求握手后的等待态驱动 evict_done，未覆盖 state==1 提前/同拍完成；该触发也不在验证规格声明的合法历史（io_evict_done 仅在等待态给出）内，且父块完成时序合同未确认（OPEN-005/OP-10），缺独立判据与合法动态触发，不能升级为 rtl。"
  - id: S-LRSC-EVICT-1
    source: ProbeQueue/ProbeQueue.sv
    line: 286
    hypothesis: "输出级 resvsetProbeBlock 由 selected/arb 输出地址与 LRSC 保留块比较并对所有已选请求生效，因此合法 tag/data evict 请求也会被 io_update_resv_set 或同块 LRSC 阻塞；若合同只要求阻塞 probe，则 evict 会被意外延迟。"
    trigger: "已选请求为 local_evict=1 的 tag/data evict 且在 selected_req 缓冲中，同时 io_update_resv_set=1 或 io_lrsc_locked_block_valid 且块地址 [47:6] 匹配。"
    next_experiment: "向 owner 确认输出级 LRSC/update_resv_set 阻塞范围是否包含 evict（OPEN-005/OP-20）；当前动态用例已确认 evict 被抑制后可恢复且恰好一次握手，若 owner 给出独立合同要求只阻塞 probe，再按合同补 evict 应放行场景。"
    status: unconfirmed
    evidence: "当前签名全量 results/20261225T131520Z-04ea0ba0 的 tests/test_scenario_templates.py::test_lrsc_block_same_adjacent_other_and_evict（Phase 4 tag evict）与 test_arb_concurrent_lrsc_and_update_resv_set_block 显示同块 LRSC/update_resv_set 会抑制已选请求并在撤销后恢复原字段、恰好一次握手；行为与设计规格 G-LRSC-BLOCK/PQ-REQ-004 的 inferred 描述一致且无丢失/重复，但 evict 是否应受输出级阻塞仍缺独立合同（OPEN-005/OP-20），无法判定是否属于意外延迟。"
  - id: S-PERF-RESET-1
    source: ProbeQueue/ProbeQueue.sv
    line: 252
    hypothesis: "perfValidCount 与 io_perf_0..4_value_REG/_REG_1 均无复位，复位释放后前 2 至 3 拍 io_perf_*_value 可能为未定义或残留值；若消费者在复位期间或释放后立即采样，会得到错误 perf 事件。"
    trigger: "复位释放后立即读取 io_perf_0..4_value，或在复位前已有 perf 活动时复位后继续采样。"
    next_experiment: "向父块/CSR 确认 perf 复位后采样窗口、延迟与初值合同（OPEN-004/OP-11/OP-12）；若要求复位后立即有效或固定初值，再在非零初始化或复位前有 perf 活动的条件下构造合法对照并核对首个有效事件；当前固定 Verilator 构建无 RANDOMIZE_REG_INIT、无复位寄存器从零开始，不能区分硬件未定义值与复位正确。"
    status: unconfirmed
    evidence: "当前签名全量 results/20261225T131520Z-04ea0ba0 的 tests/test_scenario_templates.py::test_perf_threshold_regions_latency_and_evict_exclusion 在复位释放后先等待 4 拍再比较 perf 区间，且 checker.py 对初始 reset 前 6 个模型沿跳过比较（model.edges<6），未观察复位释放后前 2-3 拍的 perf 输出；固定构建 model.py 记录无 RANDOMIZE_REG_INIT、无复位寄存器初值为零属构建事实而非硬件复位证据，合同未确认（OPEN-004/OP-11/OP-12），不能升级为 rtl。"
  - id: S-RESET-PAYLOAD-1
    source: ProbeQueue/ProbeQueue.sv
    line: 271
    hypothesis: "selected_req_bits_* 与 resvsetProbeBlock 无复位；复位期间及释放后 selected_req_valid=0 时 io_pipe_req_bits_* 可能输出未定义或旧载荷，若下游未严格按 valid=1 采样或要求在途复位有确定取消行为，可能观察到错误载荷或阻塞。"
    trigger: "复位期间或复位释放后 selected_req_valid=0 的拍读取 io_pipe_req_bits_*；或复位前存在在途 probe/evict 请求时施加复位。"
    next_experiment: "向父块/owner 确认 MainPipe 对 io_pipe_req 的采样条件（仅 valid=1）与在途取消语义（OPEN-003/005、OP-18）；若合同要求复位取消确定或无效载荷可观察，再在非零初始化构建或有旧载荷的复位前态下补合法观察；当前按 OP-18 仅比较 valid=1 载荷。"
    status: unconfirmed
    evidence: "当前签名全量 results/20261225T131520Z-04ea0ba0 的 tests/test_scenario_templates.py::test_reset_no_inflight_inflight_and_selected 在无在途、在途 evict 与已选 probe 三种复位前态下断言复位期间 pipe_valid=0 且 ready 恢复，但按 OP-18 不采样 valid=0 时的 bits；checker.py 仅在 pipe_valid==1 时比较 bits，且固定构建无复位寄存器零初始化，不能观察真实硬件未定义或旧载荷；下游采样与在途取消合同未确认（OPEN-003/005、OP-18），不能升级为 rtl。"
  - id: S-ARB-RESET-1
    source: ProbeQueue/RRArbiter10_MainPipeReq.sv
    line: 393
    hypothesis: "ctrl_validMask_grantMask_lastGrant 无复位，复位后首次多请求仲裁的起点取决于未初始化/随机值；若合同要求固定复位起点（如从最低 id 或 0 之后开始），首次授权顺序可能与合同不符。"
    trigger: "复位后多个条目或 evict 请求同时 valid，观察首次 io_pipe_req 握手携带的 id；或先记录 lastGrant 初值（内部信号）对照首次授权。"
    next_experiment: "向 owner 确认复位后仲裁起点与公平性合同（OPEN-005/OP-16）；若合同规定固定起点，再对照复位后首次多请求授权的实测首 id 判定；当前以实测首授权校准后续 RR 轮转，不假设 lastGrant 复位为 0。"
    status: unconfirmed
    evidence: "当前签名全量 results/20261225T131520Z-04ea0ba0 的 tests/test_scenario_templates.py::test_arb_rr_order_backpressure_hold_block_and_post_reset 在复位后提交 slots 0/1/2，先用实测首个授权 id 校准再验证后续 RR 轮转序列与字段，未假设固定复位起点；固定构建无 RANDOMIZE_REG_INIT、lastGrant 初值为零属构建事实，且复位后起点/公平性合同未确认（OPEN-005/OP-16），缺独立判据，不能升级为 rtl。"
```

## 动态复核记录

本阶段以当前有效签名全量 `results/20261225T131520Z-04ea0ba0`（`full_selection=true`，请求 seed `271093`，35 PASS / 0 FAIL，功能覆盖 11 组 100%）为动态基线，逐项复核 6 条静态候选。该全量没有失败 nodeid，因此本轮不声称任何 `rtl` 根因，不填写 `requirement`、失败 `nodeids` 或 `waveform_evidence`，也不生成 Bug 占位；所有要求与 OPEN-001..005 保持 inferred/open。逐源审阅与候选来源沿用前阶段记录，以下只补充当前动态复核结论。

| 候选 | 当前状态 | 现有动态证据（run/nodeid） | 独立判据 / 缺口 | 下一步 |
|---|---|---|---|---|
| S-RESP-SAMECYCLE-1 | ruled-out（范围受限） | `results/20261225T131520Z-04ea0ba0` / `tests/test_basic_api.py::test_probe_response_complete_ignores_early_and_mismatched` | 该用例在 state==1 提前给出匹配响应后断言未完成，随后仍发出字段正确的 probe 请求并在等待态匹配响应上完成；独立模型与场景 PQ-SCN-RESP-COMPLETE 期望非等待态响应无影响，反证“忽略导致挂起/重发”。范围限非等待态响应；同拍响应是否必须接受仍属 OPEN-003 | 若 owner 确认同拍响应必须接受则重开并补合法同拍对照 |
| S-EVICT-SAMECYCLE-1 | unconfirmed | 既有 evict 用例（`tests/test_basic_api.py::test_evict_tag_and_data_request_fields_and_completion`、`test_evict_probe_done_resp_merged_replay_retries_probe`、`test_evict_done_resp_priority_probe_resp_then_tag_over_data`）均在等待态驱动 evict_done | 无 state==1 提前/同拍完成的合法动态触发；验证规格声明合法历史为 evict_done 仅在等待态给出；父块完成时序合同缺独立确认（OP-10/OPEN-005） | 先确认父块最小完成延迟；若允许同拍再构造合法实验并观察条目回收 |
| S-LRSC-EVICT-1 | unconfirmed | `tests/test_scenario_templates.py::test_lrsc_block_same_adjacent_other_and_evict`（Phase 4 tag evict）与 `test_arb_concurrent_lrsc_and_update_resv_set_block` | 动态确认同块 LRSC/update_resv_set 抑制已选 evict 并在撤销后恢复、恰好一次握手、无丢失/重复；但 evict 是否应受输出级阻塞缺独立合同（OPEN-005/OP-20） | 向 owner 确认阻塞范围；若要求只阻塞 probe 再补应放行对照 |
| S-PERF-RESET-1 | unconfirmed | `tests/test_scenario_templates.py::test_perf_threshold_regions_latency_and_evict_exclusion`（复位后等待 4 拍再比较）；checker 跳过初始 6 沿比较 | 未观察复位释放后前 2-3 拍 perf；固定构建无 RANDOMIZE_REG_INIT、无复位寄存器零初值属构建事实非硬件复位证据；合同未确认（OPEN-004/OP-11/OP-12） | 确认 perf 复位后采样窗口/初值合同；需要时用非零初始化或复位前 perf 活动对照 |
| S-RESET-PAYLOAD-1 | unconfirmed | `tests/test_scenario_templates.py::test_reset_no_inflight_inflight_and_selected`（三种复位前态断言 pipe_valid=0 与 ready 恢复） | 按 OP-18 不采样 valid=0 载荷；checker 仅在 pipe_valid==1 比较 bits；固定构建零初始化不能观察未定义/旧载荷；下游采样与在途取消合同未确认（OPEN-003/005、OP-18） | 确认 MainPipe 采样条件与复位取消语义；需要时补非零初始化/旧载荷对照 |
| S-ARB-RESET-1 | unconfirmed | `tests/test_scenario_templates.py::test_arb_rr_order_backpressure_hold_block_and_post_reset`（复位后 slots 0/1/2 以实测首授权校准再核对轮转） | 动态显示复位后首授权由实测校准、后续 RR 轮转与字段匹配；未假设固定起点；固定构建 lastGrant 零初值属构建事实；复位起点/公平性合同未确认（OPEN-005/OP-16） | 确认复位后仲裁起点合同；若规定固定起点再对照首授权 |

未新增定向实验：S-RESP-SAMECYCLE-1、S-LRSC-EVICT-1 与 S-ARB-RESET-1 已有合法动态用例覆盖其可观察边界；S-EVICT-SAMECYCLE-1 的触发不在当前声明的合法历史内，S-PERF-RESET-1 与 S-RESET-PAYLOAD-1 在当前固定构建下无法用仿真区分未初始化/旧值与复位行为，且均缺独立合同，故按上表记录缺口与下一实验，不重复运行全量，也不以换标签消除残余。

## 后续实验与退出条件

1. 先向设计 owner/父块确认 OPEN-003 的响应完成责任与响应/完成最小延迟、OPEN-004 的 perf 统计与复位口径、OPEN-005 的复位取消、仲裁起点与输出级 LRSC 阻塞范围；这些是候选能否升级或排除的前提。
2. 对 S-EVICT-SAMECYCLE-1 在取得父块最小完成延迟合同后决定是否构造合法同拍完成实验；对 S-LRSC-EVICT-1 在取得阻塞范围合同后决定是否补应放行对照；对 S-PERF-RESET-1、S-RESET-PAYLOAD-1、S-ARB-RESET-1 在取得复位/采样/仲裁起点合同并使用可区分未初始化值的构建后补对照。所有动态复核须使用真实运行回执、精确 nodeid 与波形窗口，并保留原始结果，不以静态文本替代动态证据。
3. 当前 S-RESP-SAMECYCLE-1 按范围受限的 ruled-out 记录，其余 5 条保持 `unconfirmed`；OPEN-001..005 与 OP-01..20 保持 open，不写 `rtl`、不生成 Bug 或波形占位、不宣称硬件通过。观察缺口与设计边界继续按 OPEN-001..005/OP-01..20 跟踪，关闭条件见设计规格。
