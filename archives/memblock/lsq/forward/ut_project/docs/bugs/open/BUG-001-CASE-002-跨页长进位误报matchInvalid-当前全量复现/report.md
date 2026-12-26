
# ForwardModule：跨页边界 cross16Byte store 的长进位使下一页 load 误报 matchInvalid · BUG-001-CASE-002

**项目/版本**：ForwardModule，Toffee UT 工程 ut_project，当前全量运行 results/20261226T014716Z-cea205eb，native build 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82。

**主题**：页内 16B 偏移 0xFF 的跨 16B store 与下一页偏移 0 的 load 相遇时，S2 物理 CAM 的 next-16B 匹配跨 4KB 页长进位，产生 matchInvalid=1。

**依据**：FWD-CROSS-16B（推断依据，basis=inferred，尚未取得用户独立输入确认）；受验 RTL ForwardModule/ForwardModule.sv 第 996、1377、2819-2820、11052-11053 行；同轮用例诊断与原始波形。

**报告状态**：FAIL / open / unconfirmed；未修复，未复验。本例是当前全量对同一症状的复现记录；原 BUG-001-CASE-001 报告绑定旧运行 results/20261225T183442Z-88da9cc8，保持原样不改绑。

## 1. Bug 概述

合法跨页页边界负对照中输入 store slot 0：vaddr=0x1FF1（4KB 页 tag 1、页内 16B 块偏移 0xFF、16B 范围、cross16Byte=1、paddrHigh=0x12，即 paddr=0x12FF1），输入 load lane 0：vaddr=0x2000（页 tag 2、偏移 0、4B），S1 paddr=0x13000。按 4KB 页内偏移截断的独立模型，二者不在同一页也不是同页 next 16B 段，应无匹配：forward_mask=0、matchInvalid=0、forwardInvalid=0。实际在 S2 有效拍（波形 t=17）s2Resp.valid=1，但 matchInvalid=1。该字段会使消费者把一次本无物理命中关系的查询判为 VA/PA 命中不一致并要求重放。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | ForwardModule 的 S2 物理 CAM next-16B 匹配与 matchInvalid 生成 |
| 触发条件 | store 页内 16B 偏移 0xFF、cross16Byte=1、size=4（16B），load 位于下一页页内偏移 0，VA/PA 页 tag 均不同 |
| 直接错误 | 首个可见偏差：S2 有效拍 matchInvalid 期望 0、实测 1（lane 0，t=17） |
| 受影响机制 | 物理 CAM 的 next-16B 候选匹配跨页长进位 |
| 最终现象 | 该查询在端口上产生 matchInvalid=1；forward_mask 仍为 0、forwardInvalid=0 |
| Bug 类型 | 未确认（端口违约已实测；FWD-CROSS-16B 仅有 inferred 依据，按分类规则不冒称 confirmed） |
| 修复原则 | next-16B 匹配必须保持 4KB 页 tag 不变且块偏移加一不跨页；同页 k→k+1 合法命中须保持 |

## 3. 相关硬件架构

被测实例层次前缀为 TOP.ForwardModule_top.ForwardModule。3 路查询 lane 经 io_query_lane_s0Req_* 在 S0 拍接受，下一拍经 io_query_lane_s1Req_paddr 与 s1Kill 进入 S1，再下一拍到 S2 输出 io_query_lane_s2Resp_*（valid、forwardMask、forwardData、forwardInvalid、matchInvalid、addrInvalid、dataInvalid）。64 槽 store bank 由 io_dataEntriesIn_slot_*（vaddr、paddrHigh、size、byteMask、data、cboType）与 io_ctrlEntriesIn_slot_*（addrValid、dataValid、cross16Byte、isCbo）提供，物理地址低 12 位来自 vaddr[11:0]，页 tag 为 paddrHigh[35:0]。CtrlInfo 提供完整 SqPtr 的 deqPtr 与 physicalQueueUpper。本 top 无 reset、无 ready 握手，S0 为单拍有效。

## 4. 正常行为与规范依据

验证规格 docs/spec/verification/ForwardModule.md 中 S-CROSS-16B 与要求 FWD-CROSS-16B 规定：同页且 cross16Byte=1 且 store 页内 16B 偏移加一等于 load 页内 16B 偏移时，store 作为 next 16B 候选；跨页 tag 不同的对照不得发生错误长进位；S2 有效拍 forwardMask/forwardData/matchInvalid 与独立模型一致。独立 oracle 按 4KB 页内偏移/页 tag 截断比较：store 页内块偏移 0xFF 的“下一个 16B 块”只能是下一页块 0，不属于同页 next 段，故该对照应 matchInvalid=0。该要求目前标为 inferred（来源 ForwardModule/design__forward-module.md#3 与 NewStoreQueue.scala#455-481,620-625），未在启动时独立输入中取得 confirmed 依据。

定向复现节点为 tests/test_scenario_templates.py::test_s_cross_16b_page_boundary_no_carry；当前轮已由全量选择 RunToffee() 使用种子 959320 执行并保留结果，未另跑独立定向复跑。

## 5. 当前 RTL 行为

受验文件 ForwardModule/ForwardModule.sv。第 996 行把 slot 0 的物理地址高 44 位拼为 `_GEN_0 = {io_dataEntriesIn_0_paddrHigh, io_dataEntriesIn_0_vaddr[11:4]}` = 44'h000000012FF。第 1377 行在 S2 物理 CAM 匹配中直接对 44 位加一：

```verilog
| io_ctrlEntriesIn_0_cross16Byte & 44'(_GEN_0 + 44'h1) == s2LoadPaddr
```

本笔 store _GEN_0+1 = 44'h00000001300，恰好等于 load 的 s2LoadPaddr = s1_paddr[47:4] = 0x13000>>4 = 0x1300，进位从页内块偏移 0xFF 跨入页 tag 0x12→0x13。与之对照，S1 虚拟 next-16B 匹配（第 2819-2820 行）用 9 位加一比较页内偏移，0xFF+1=0x100 与 load 块偏移 0x00 不相等，故虚拟候选为 0。第 11052-11053 行：

```verilog
assign io_query_0_s2Resp_bits_matchInvalid =
  (|(_s2PaddrMatchVec_T_192 & s2OverlapCandidateVec ^ s2VaddrForward)) & s2SafeForward;
```

物理匹配向量因此为 1、虚拟候选为 0，异或为 1，在 safeForward 有效时输出 matchInvalid=1。以上内部向量值是根据 RTL 语句与输入数值的源码推断；波形仅直接观测到端口值。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | 波形 t=0..12 空闲；t=13（clock=1）S0 接受 lane 0 查询：s0Req_valid=1、vaddr=0x2000、size=2、sqIdx.value=1；store slot0 vaddr=0x1FF1、paddrHigh=0x12、size=4、cross16Byte=1、addrValid=1、dataValid=1；deqPtr/upper 全 0 值（flags 提供环形边界） | 无在途查询 | S2 valid=0、matchInvalid=0 |
| 触发及首错 | t=15（clock=1）S1 拍 drive s1Req_paddr=0x13000、s1Kill=0；store 字段保持 | S1 虚拟 next-16B 不命中（页内 0xFF+1=0x100 ≠ load 0x00），物理 next-16B 按 44 位加一命中（源码推断） | 尚无 S2 有效响应 |
| 结果可见 | t=17（clock=1）S0 输入已清零，store 字段仍为 vaddr=0x1FF1、paddrHigh=0x12、size=4、cross16Byte=1 | 首个可见错误拍：s2Resp.valid=1、forwardMask=0、forwardInvalid=0 | matchInvalid 期望 0／实测 1 |

用例 call 诊断在 checker cycle 2 的首个字段比较即报 FIELD_MISMATCH，expected_source='S-CROSS-16B/page-boundary-no-carry'，expected {forward_mask:0, forward_invalid:0, match_invalid:0, addr_invalid_valid:0, data_invalid_valid:0}，actual {forward_mask:0, forward_invalid:0, match_invalid:1, ...}。采样前值/有效沿/沿后结果：t=13 与 t=15 的输入沿后进入 S1/S2 快照，t=17 上升沿后采样到 s2Resp 输出。

## 7. 设计意图与边界

同页跨 16B store 的 next-16B 命中、缩短为不跨段的 store 不命中、不同 4KB 页 tag 的对照无错误长进位，三者共同约束页内偏移与页 tag 的处理；不得用放宽 expected 或删除页边界负对照换取通过。本 DUT 只负责本层 S0/S1/S2 转发与匹配结果；跨页第二页的整核可见性与上层事务后果由 S-CROSS-PAGE/S-UQ 及上层承接，不在本例范围。

## 8. 故障传播与影响

已实测的是 matchInvalid=1 出现在 s2Resp 有效拍。若消费者按该字段把查询视为 VA/PA 命中集合不一致并触发重放，会带来一次不必要（且按此模型不应发生）的重放；本层未观察到错误 forwardData 或 forwardMask（均为 0），因此不能断言错误数据已被转发。相邻对照 tests/test_scenario_templates.py::test_s_cross_16b 在同轮 PASS，说明同页 next-16B 与同页负对照仍工作；其他页边界组合与跨页第二页后果未在本例验证。

## 9. 根因分析

已排除：输入合法性满足 store/load 同页内字段一致与 s1_paddr 与 S0 vaddr 同页偏移的低 12 位关系（0x2000 与 0x13000 低 12 位均为 0x000）；采样在 t=17 的 S2 有效拍、matchInvalid 端口实际电平；独立模型明确按页 tag 截断，故期望为 0。剩余且与观察一致的假设是 S2 物理 CAM 的 44 位 next-16B 比较把 +1 的长进位跨过页 tag 边界（ForwardModule.sv 第 1377 行与第 996 行），与虚拟路径 9 位比较（第 2819-2820 行）不对称，导致物理命中向量与虚拟候选不一致并置 matchInvalid。该内部机制是源码推断，端口波形不直接证明某一级；需要设计侧确认或进一步内部信号实验。分类保留 unconfirmed：要求 FWD-CROSS-16B 目前为 inferred，按分类表 rtl 需要 confirmed requirement。

## 10. 修复建议

候选（未应用、未复验）：在 S2 物理 next-16B 对每个槽改用不可跨页的页内偏移加一，并显式保持页 tag 相等，例如对 slot 0：

```diff
- | io_ctrlEntriesIn_0_cross16Byte & 44'(_GEN_0 + 44'h1) == s2LoadPaddr
+ | io_ctrlEntriesIn_0_cross16Byte & (io_dataEntriesIn_0_paddrHigh == s2LoadPaddr[43:8])
+   & (io_dataEntriesIn_0_vaddr[11:4] != 8'hFF)
+   & (8'(io_dataEntriesIn_0_vaddr[11:4] + 8'h1) == s2LoadPaddr[7:0])
```

slot 1..63 同样处理。改后本例 matchInvalid 应从 1 变 0；必须保持的相邻行为是同页 next-16B 命中（store k=0x10→load k+1=0x11 仍应命中并复制转发数据），以及同页不同段/不同页 tag 的负对照不误报。若设计负责人确认允许 next-16B 跨页，则应提供 confirmed 依据并修订 FWD-CROSS-16B 预期，再关闭本例。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 页边界长进位对照（本例） | t=17 s2Resp.valid=1, matchInvalid=1, forwardMask=0 | matchInvalid=0 | 未复验 |
| 同页 next-16B 命中与缩短/跨页 tag 邻近对照 | 同轮 test_s_cross_16b PASS（matchInvalid 与独立模型一致） | 必须保持 PASS | 未复验 |

## 12. 结论

保留原始 FAIL，不删除节点、不切换为 selftest、不放宽独立 expected。当前全量 results/20261226T014716Z-cea205eb 已确认同轮端口在 S2 有效拍输出 matchInvalid=1 与推断需求 FWD-CROSS-16B 的页 tag 截断规则不符；源码候选指向 ForwardModule.sv#1377 的 44 位 next-16B 长进位。由于该 requirement 尚无 confirmed 依据，分类为 unconfirmed；下一步由设计/需求负责人确认页 tag 规则（或提供独立来源），设计侧按候选核实后修复，验证侧复跑原节点及同页相邻对照并重新归因。原 BUG-001-CASE-001 仍绑定旧运行并保持原样。

## 13. 参考信息

- 全量运行：results/20261226T014716Z-cea205eb（full_selection=true，seed 959320，native build 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82）。
- 精确节点：tests/test_scenario_templates.py::test_s_cross_16b_page_boundary_no_carry。
- 原始波形：results/20261226T014716Z-cea205eb/waveforms/main/dut-14.fst（同轮同 DUT，窗口 [0,19)，关键时刻 t=13/15/17）。
- 诊断：同 run cases.json 中该节点 call 阶段 FIELD_MISMATCH（checker cycle 2）。
- 独立需求：FWD-CROSS-16B（docs/spec/verification/ForwardModule.md，basis=inferred）；静态候选 S-PADDR-NEXT16-CARRY（docs/reviews/ForwardModule-static-review.md）。
- 受验 RTL：ForwardModule/ForwardModule.sv 第 996、1377、2819-2820、11052-11053 行。
- 历史原件：docs/bugs/open/BUG-001-CASE-001-跨页长进位误报matchInvalid/report.md（绑定 results/20261225T183442Z-88da9cc8，保持未改绑）。

- 交付波形：[打开 waveform.fst](waveform.fst)（原轮已采集，未核对采样）
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T014716Z-cea205eb`；`tests/test_scenario_templates.py::test_s_cross_16b_page_boundary_no_carry`；[原运行的本例日志](original.log)。
