
# BUG-001-CASE-001 · LsqWrapper：replay 载荷的 uop_exceptionVec 位在入队时被清零

**项目/版本**：LsqWrapper 单元验证，工程 ut_project；原生构建 DUTLsqWrapper，build_id 2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3，LsqWrapper.sv sha256 0b757c03579231237a9527324dfecfaf997ac3424adf9e1b117d5889447786ae；toffee 2.5.0，seed 216925。

**主题**：合法 Load 从 ldin 经 rep_info_need_rep=1 入 Replay 队列且 uop exceptionVec 位 23/7 为 1 时，replay 输出载荷的 uop_exceptionVec_23/7 被清零，与原 Load 身份不一致。

**依据**：设计规格 ut_project/docs/spec/design/LsqWrapper.md 的 FC-REPLAY-OUT（inferred，replay payload 的 uop 子集等字段与对应原 Load 身份一致）与 OP-08；受验 RTL LsqWrapper/LoadQueueReplay.sv；本轮 full run results/20261226T084642Z-a09eb0fc 的 call 失败与同轮原始波形 waveforms/main/dut-22.fst。本任务为 derive 资料模式，documents={}，FC-REPLAY-OUT 无启动时登记的独立确认来源，故按 guide_doc/ut_contracts.md / ut_results.md 保留 classification: unconfirmed，但波形与 RTL 源码已把首错定位到 LoadQueueReplay 的异常向量位入队逻辑（未用 observation_id 机器引用，因发布工具仅在 rtl 分类接受该字段）。

**报告状态**：FAIL / open / unconfirmed；未修复。

## 1. Bug 概述

合法 Load 在 ldin 拍携 uop_exceptionVec_23=1、uop_exceptionVec_7=1、rep_info_need_rep=1、schedIndex=0 进入 Replay 队列 slot 0。在 t=11 的 clock 上升沿完成入队后，内部 uop_0_exceptionVec_23/7 由入队前的 1 变为 0，而同拍的 uop_0_isRVC 等其余 uop 字段保持正确。随后 t=15 的 replay_0_valid=1、replay_0_ready=1 握手输出 replay_0_bits_uop_exceptionVec_23=0、_7=0，期望应为 1、1；其余 40 个可见载荷字段均与独立账本一致。首错在入队寄存拍，向外可见于 replay 握手拍。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | LsqWrapper.loadQueue.loadQueueReplay（LoadQueueReplay），replay 输出的 uop 异常向量入队寄存器 |
| 触发条件 | LoadQueueReplay 接受合法 ldin 0：valid=1、rep_info_need_rep=1、schedIndex=0（slot 0）、uop exceptionVec_23=1、_7=1；需要入队且时钟上升沿到来 |
| 直接错误 | M-REPLAY-PAYLOAD-MATCH：replay_0_bits_uop_exceptionVec_23 期望 1 实测 0；replay_0_bits_uop_exceptionVec_7 期望 1 实测 0 |
| 受影响机制 | Replay 载荷 uop.exceptionVec 可见位（23/19/15/7/6）的入队保持逻辑；其余 uop/地址/元数据字段正常 |
| 最终现象 | 原 Load 在 t=15 被恰好交付一次且其他字段匹配，但 replay payload 丢失 exceptionVec 位 23 与 7，消费者收到错误的异常元信息 |
| Bug 类型 | 设计 RTL 缺陷（源码表达式与同文件其余字段拷贝逻辑不一致，波形实测入队即清零）；因 requirement 为 inferred，按规则分类 unconfirmed |
| 修复原则 | Replay 入队必须把 ldin 的 uop exceptionVec 位按 schedIndex 选中槽原样保存，并在 replay 握手时输出与原 Load 一致的值；其它槽/其它字段及 exceptionVec=0 的相邻控制不得退化 |

## 3. 相关硬件架构

上游 NewLoadUnit 在 ldin valid 拍向 LoadQueue 提交 3 路 Valid-only 载荷（无 ready），其中包含 uop、vaddr/fullva、mask 与 rep_info。LoadQueue.loadQueueReplay 在接受 ldin 时按 uop.schedIndex 选中 36 个槽之一，在时钟上升沿把 uop 与地址元数据记入槽寄存器；随后通过 replay_0/1/2 的 valid/ready 握手向消费者交付 40 个可见 payload 字段（entrance、accessType、uop 子集、vaddr、fullva、size、mask、mshrId、replayQueueIdx 等）。本轮顶层层次前缀为 TOP.LsqWrapper_top.LsqWrapper，关键端口方向/位宽：输入 TOP.LsqWrapper_top.LsqWrapper.io_ldu_ldin_0_valid（1）、io_ldu_ldin_0_bits_uop_exceptionVec_23/_7（各 1）、io_ldu_ldin_0_bits_uop_robIdx_value（8）、io_ldu_ldin_0_bits_schedIndex（6）、io_ldu_ldin_0_bits_rep_info_need_rep（1）；输出 TOP.LsqWrapper_top.LsqWrapper.io_replay_0_valid（1）、io_replay_0_ready（输入 1）、io_replay_0_bits_uop_exceptionVec_23/_7（各 1）、io_replay_0_bits_uop_isRVC（1）、io_replay_0_bits_uop_robIdx_value（8）、io_replay_0_bits_replayQueueIdx（6）。内部寄存器前缀 TOP.LsqWrapper_top.LsqWrapper.loadQueue.loadQueueReplay.uop_0_exceptionVec_23/_7 与 needEnqueue_0。

## 4. 正常行为与规范依据

设计规格 ut_project/docs/spec/verification/LsqWrapper.md 的 SC-REPLAY-HANDSHAKE 与 M-REPLAY-PAYLOAD-MATCH、设计规格 FC-REPLAY-OUT 要求：处于可重放状态的 Load 在 valid && ready 的 posedge 恰好交付一次，entrance/accessType/uop 子集/vaddr/fullva/size/mask/mshrId/replayQueueIdx/forwardDChannel/uncacheReplay/ncReplay 与原 Load 身份及元数据一致；可见 uop 子集包含 exceptionVec_23/19/15/7/6。独立账本由测试激励 ldin 记录：原 Load robIdx=7、lqIdx=0、vaddr/fullva=0x12340、schedIndex=0（经 lrqAllocIndex 确认为 slot 0）、uop exceptionVec 仅位 23 与位 7 置 1、其余位 0、isRVC=1、pdest=0x2A 等。复位后按上述合法 ldin 触发重放，无其他修改；预期 replay_0 握手载荷中 uop_exceptionVec_23=1、_7=1，其余可见字段与激励一致。需求依据为 inferred（derive 模式无独立确认资料），未导出位按 OP-01/OP-08 保持 gap，不当作已检查。定向复现命令（需要在同一原生构建上执行，未执行新复验）：RunToffee(targets=["tests/test_templates_load.py::test_sc_replay_handshake"], seed=216925)。原件：results/20261226T084642Z-a09eb0fc 的 cases.json、stdout.log 与 waveforms/main/dut-22.fst。

## 5. 当前 RTL 行为

受验 RTL 位于 LsqWrapper/LoadQueueReplay.sv。槽选择条件在 LsqWrapper/LoadQueueReplay.sv:4518 为 wire _GEN_152 = io_enq_0_bits_schedIndex == 6'h0；bit 7 的入队组合逻辑在 LsqWrapper/LoadQueueReplay.sv:13243-13245 为：
wire _GEN_1009 = ~_GEN_152 & (_GEN_152 ? io_enq_0_bits_uop_exceptionVec_7 : uop_0_exceptionVec_7);
wire _GEN_1010 = needEnqueue_0 ? _GEN_1009 : uop_0_exceptionVec_7;
bit 23 同构，位于 LsqWrapper/LoadQueueReplay.sv:13567-13569：
wire _GEN_1225 = ~_GEN_152 & (_GEN_152 ? io_enq_0_bits_uop_exceptionVec_23 : uop_0_exceptionVec_23);
wire _GEN_1226 = needEnqueue_0 ? _GEN_1225 : uop_0_exceptionVec_23;
同样的错误形态覆盖 5 个 exceptionVec 位与全部槽（例如 bit6 自 13136、bit7 自 13244、bit15 自 13352、bit19 自 13460、bit23 自 13568）。当 slot 0 被选中（_GEN_152=1）且 needEnqueue_0=1 时，~_GEN_152 为 0，使 _GEN_1009/_GEN_1225 恒为 0，于是本拍时钟沿写入 uop_0_exceptionVec_7<=0、uop_0_exceptionVec_23<=0；本笔输入和入队前旧值均为 1，因此不能归因于旧值或输入。作为对照，同文件普通字段 uop_0_isRVC 在 LsqWrapper/LoadQueueReplay.sv:15406-15408 使用 wire _GEN_188 = needEnqueue_0 & _GEN_152（4554 行），if (_GEN_188) uop_0_isRVC <= io_enq_0_bits_uop_isRVC，波形中保持为 1。输出端口在 LsqWrapper/LoadQueueReplay.sv:23651-23655 直接把 s1_replayUop_0_r_exceptionVec_23/7 赋给 io_replay_0_bits_uop_exceptionVec_23/7，而 s1_replayUop_0_r 的装载同样读到已被清零的 uop_0_exceptionVec_23/7（LsqWrapper/LoadQueueReplay.sv:19973-20000 附近），最终在 t=15 顶层输出 0。以上 RTL 求值解释了波形实测的首错（第 6 节时间为波形实测，本节的写入覆盖为源码推断）；requirement 本身仍为 inferred，未做外部规范确认。

## 6. 缺陷触发过程

用例 tests/test_templates_load.py::test_sc_replay_handshake 在复位释放后先通过 lrqAlloc 获得 slot 0，再于 t=10 驱动 ldin_0（t=9 至 t=17 观察窗口，原始波形 results/20261226T084642Z-a09eb0fc/waveforms/main/dut-22.fst，WaveInfo 按同 run 观测；波形时间单位与 FST 时间戳一致）：TOP 层次前缀 TOP.LsqWrapper_top.LsqWrapper。采样前值（t=10）、有效沿（t=11 clock rising）与沿后结果（t=11 post、t=15 replay 握手）如下表：

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 t=9 | reset 已释放；ldin_0_valid=0，replay_0_ready=1；lrqAlloc 已分配 slot 0，schedIndex 预期 0 | clock=1；loadQueueReplay.needEnqueue_0=0；内部 uop_0_exceptionVec_23=1、uop_0_exceptionVec_7=1（旧值）、uop_0_isRVC=1 | replay_0_valid=0，输出载荷尚未有效 |
| 触发及首错 t=10→t=11 | t=10：ldu_ldin_0_valid=1，exceptionVec_23=1、_7=1，robIdx_value=0x07，schedIndex=0，rep_info_need_rep=1，nc=0，clock=0；t=11 为 clock 上升沿（1） | t=10 needEnqueue_0=1；t=11 沿后（clock=1）内部 uop_0_exceptionVec_23=0、_7=0，输入引脚在沿时仍为 1，uop_0_isRVC 保持 1；属实测首错，RTL 解释见第 5 节 | t=11 尚无 replay 输出（valid=0）；内部异常向量位已被错误清零 |
| 结果可见 t=15 | clock=1，replay_0_valid=1，replay_0_ready=1（有效握手沿）；ldin 已撤销 valid=0 | s1_replayUop_0_r_exceptionVec_23=0、_7=0，replayQueueIdx=0x00 | replay_0_bits_uop_exceptionVec_23 期望 1／实测 0；_7 期望 1／实测 0；同时 isRVC=1、robIdx_value=0x07、replayQueueIdx=0 与账本一致 |

call 诊断在 M-REPLAY-PAYLOAD-MATCH 报 expected 1 observed 0（仅 exceptionVec_23 与 _7 两项差异），前置 M-REPLAY-HANDSHAKE-ONCE 通过（alloc_index=0、恰好 1 次握手、lane1/2 无 valid）。

## 7. 设计意图与边界

Replay 输出是 ldin 载荷的子集再附加 replay 元数据；已导出的 uop exceptionVec 位 23/19/15/7/6 属于可见身份，入队与交付必须原样保持，不能在选中槽写入时丢失。相邻行为必须保持：exceptionVec=0 的正常重放（SC-REPLAY-BACKPRESSURE、SC-REPLAY-MULTILANE 当前通过）、其余 uop/地址字段（本用例 38 个其它字段匹配）、单笔交付计数与 ready 背压规则。未导出的 24 位其余异常向量、vaNeedExt/vstart/vl 及上游如何产生 exceptionVec+need_rep=1 的组合仍属 OP-01/OP-08 缺口，本 CASE 不据此扩大结论；本层不替代上层 ExceptionInfoGen 或 Replay 消费者合同。

## 8. 故障传播与影响

首错发生在 LoadQueueReplay 槽寄存器更新沿：t=11 内部 uop_0_exceptionVec_23/7 变 0 后，t=15 的 replay 握手载荷把这 2 个 0 送到顶层输出端口，构成对外可见的载荷元数据错误。已证实的影响是当前配置下具备 exceptionVec_23/7 的可见 replay Load 丢失异常标记；未验证是否会造成重放消费者漏报/误判异常或下游取数行为，不能由本 CASE 推断最终架构后果；也未证明只影响这两位（源码显示同构逻辑覆盖 5 个导出位）。未发现其它字段或握手次数异常。

## 9. 根因分析

不变量是“重放交付的 uop 可见子集与原 Load 账本一致”。RTL 中 5 个 exceptionVec 位的槽写入使用 ~_GEN_152 & (_GEN_152 ? ldin : old) 形态，使选中槽时无论输入和旧值为何都被写 0；而 _GEN_152 是 schedIndex==slot0 的条件，正好在本笔 schedIndex=0 的合法 Load 命中，解释了 t=11 沿后内部 0 与 t=15 输出 0。对照证据排除验证设施：激励在 t=10/11 引脚上 exceptionVec_23/_7 为 1，schedIndex=0、need_rep=1，监控记录的同拍其余字段（isRVC=1、robIdx=7、replayQueueIdx=0 等）正确；RTL 139xx 段同位字段用 needEnqueue_0 & 槽匹配条件直接拷贝且观测为 1。剩余假设仅在上游 producer 是否允许 exceptionVec 与 need_rep 同时为 1（按本层端口合同未禁止，且 RTL 接受并完成入队）；该 consumer/接口语义未确认使 classification 保持 unconfirmed，但不影响源码与波形定位。

## 10. 修复建议

候选修法（未应用、未复验）：在 LsqWrapper/LoadQueueReplay.sv 中把 5 个 exceptionVec 位的槽写入逻辑与普通字段一致地改成正确 mux，例如将 LsqWrapper/LoadQueueReplay.sv:13243-13245 由：
- wire _GEN_1009 = ~_GEN_152 & (_GEN_152 ? io_enq_0_bits_uop_exceptionVec_7 : uop_0_exceptionVec_7);
- wire _GEN_1010 = needEnqueue_0 ? _GEN_1009 : uop_0_exceptionVec_7;
改为（或直接在 needEnqueue_0 & 槽匹配时直接赋 io_enq 值，与 15406-15408 的 isRVC 写法一致）：
- wire _GEN_1009 = _GEN_152 ? io_enq_0_bits_uop_exceptionVec_7 : uop_0_exceptionVec_7;
- wire _GEN_1010 = needEnqueue_0 ? _GEN_1009 : uop_0_exceptionVec_7;
并对 13136/13352/13460/13568 及其它槽/enq1/enq2 的同构表达式统一修正。该改动恢复“选中槽写入 ldin 值、未选中槽保持旧值”的不变量，应使本 CASE 的 replay_0_bits_uop_exceptionVec_23/_7 恢复为 1，同时必须保持 exceptionVec=0 的 SC-REPLAY-BACKPRESSURE/MULTILANE 及单次握手、其它字段行为不变；任何观察到的非选中槽串扰或交付计数变化均可推翻建议。要求/消费者合同需由设计或接口 owner 提供（本层 derive 模式仅有 inferred 依据），确认后再将分类升级为 rtl；复验时重跑原节点及邻近控制。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入（ldin exceptionVec_23/7=1、schedIndex=0、need_rep=1） | t=11 内部清零，t=15 replay payload exceptionVec_23=0、_7=0（M-REPLAY-PAYLOAD-MATCH FAIL） | 入队保持 1，t=15 replay payload exceptionVec_23=1、_7=1 且其余字段一致 | 未复验 |
| 相邻对照（exceptionVec=0 的重放/背压/多 lane，SC-REPLAY-BACKPRESSURE、SC-REPLAY-MULTILANE） | 本轮 full run PASS | 修复后仍 PASS，不新增异常标记 | 未复验 |

## 12. 结论

保留当前构建上的 FAIL 与 M-REPLAY-PAYLOAD-MATCH 差异；已用同轮原始波形和受验 RTL 定位到 LoadQueueReplay 的 exceptionVec 位入队 mux。由于 derive 资料模式下 FC-REPLAY-OUT 尚无独立确认的外部合同，报告分类保留 unconfirmed，不宣称已确认硬件根因关闭；关闭条件为设计/接口 owner 确认 replay 可见 exceptionVec 保持合同或修复 RTL，并在修后构建重跑原节点及 SC-REPLAY-BACKPRESSURE/SC-REPLAY-MULTILANE 控制且保持 40 字段与单次握手。

## 13. 参考信息

- run：results/20261226T084642Z-a09eb0fc（full_selection=true，71 节点，70 PASS / 1 FAIL，seed 216925，原生 build_id 2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3）。
- 完整 nodeid：tests/test_templates_load.py::test_sc_replay_handshake；FAIL/call；M-REPLAY-HANDSHAKE-ONCE PASS；M-REPLAY-PAYLOAD-MATCH FAIL。
- 需求：FC-REPLAY-OUT（inferred）、场景 SC-REPLAY-HANDSHAKE、行为矩阵项 M-REPLAY-PAYLOAD-MATCH；规格定位 ut_project/docs/spec/design/LsqWrapper.md 与 ut_project/docs/spec/verification/LsqWrapper.md 对应条目；缺口 OP-01/OP-08。
- 受验 RTL：LsqWrapper/LoadQueueReplay.sv:4518、4554、13136、13243-13245、13352、13460、13567-13569、15406-15408、19973-20000、23651-23655；顶层连接 LsqWrapper/LsqWrapper.sv:598-723 与 LoadQueue.sv。
- 原始诊断：results/20261226T084642Z-a09eb0fc/cases.json 与 stdout.log 的 M-REPLAY-PAYLOAD-MATCH mismatch；独立记录账本在 tests/test_templates_load.py::test_sc_replay_handshake 与 _expected_replay_payload。
- 原始波形：results/20261226T084642Z-a09eb0fc/waveforms/main/dut-22.fst；观察窗口 [9,17)，关键时间 t=10（前态：ldin_0_valid=1、exceptionVec_23/_7=1、schedIndex=0、need_rep=1、needEnqueue_0=1，clock=0）、t=11（clock=1 上升沿后：输入仍 23/7=1，内部 uop_0_exceptionVec_23/_7 变 0、uop_0_isRVC=1）、t=15（replay_0_valid=1、replay_0_ready=1，输出 exceptionVec_23/_7=0，isRVC=1、robIdx=7、replayQueueIdx=0）。该窗口与本报告正文值来自同 run WaveInfo；因 classification 非 rtl，未附 observation_id 机器引用。

- 交付波形：[查看波形](/wave/?meta=ut_project/docs/bugs/open/BUG-001-CASE-001-replay%E8%BD%BD%E8%8D%B7exceptionVec%E4%BD%8D%E6%B8%85%E9%9B%B6/waveform-BUG-001-CASE-001-replay%E8%BD%BD%E8%8D%B7exceptionVec%E4%BD%8D%E6%B8%85%E9%9B%B6.fst.json)（原轮已采集，未核对采样） · [波形原文件](waveform-BUG-001-CASE-001-replay%E8%BD%BD%E8%8D%B7exceptionVec%E4%BD%8D%E6%B8%85%E9%9B%B6.fst)
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T084642Z-a09eb0fc`；`tests/test_templates_load.py::test_sc_replay_handshake`；[原运行的本例日志](original.log)。
