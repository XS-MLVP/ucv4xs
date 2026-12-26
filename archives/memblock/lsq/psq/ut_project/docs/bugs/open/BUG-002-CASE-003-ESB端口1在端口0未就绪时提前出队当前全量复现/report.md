
# PhysicalStoreQueue：EnterSbufferQueue 端口 1 在端口 0 未就绪时提前出队（当前全量回归复现） · BUG-002-CASE-003

**项目/版本**：PhysicalStoreQueue Toffee UT，工程 ut_project；当前签名全量 results/20261226T035330Z-c65dd2e1，构建与源码指纹见该 run 的 receipt.json 与 manifest.json

**主题**：两个已分配 Sbuffer 写请求排队时，仅 io_writeToSbuffer_req_1_ready=1、req_0_ready=0，端口 1 单独 fire 且携带较年轻 slot1 的地址，违反端口依赖与 FIFO 顺序。

**依据**：验证规格 PSQ-DEQ-ESB（inferred，open）要求端口 1 valid 不先于端口 0、端口 1 fire 依赖端口 0 fire、输出按 EnterSbufferQueue allocated 顺序；同轮全量用例与原始波形。

**报告状态**：FAIL / open / unconfirmed；未修复、未复验。

## 1. Bug 概述

当前签名全量中，两个普通 cacheable store 依次提交后进入 EnterSbufferQueue 两槽并保持 Sbuffer ready 均为 0。随后仅把 io_writeToSbuffer_req_1_ready 置 1、req_0_ready 保持 0。t=31 上升沿 req_0_valid=1、req_1_valid=1 且 req_1_ready=1、req_0_ready=0，端口 1 在端口 0 未 fire 时单独握手并携带较年轻 slot1 的地址 0x82000（slot0 为 0x81000），违反端口 1 依赖端口 0 fire 的 FIFO 顺序合同。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | DeqModule / EnterSbufferQueue 两端口写 Sbuffer 队列 |
| 触发条件 | 两个 committed store 已进入 ESB（allocated_0=allocated_1=1），req_0_ready=0 时仅 req_1_ready=1 |
| 直接错误 | req_1_valid=1 且 req_1_ready=1 在 req_0_ready=0 时发生 fire，首笔端口 1 数据为 slot1 而非最老 slot0 |
| 受影响机制 | EnterSbufferQueue 端口 1 valid/fire 未受端口 0 fire 约束，deq 推进未要求端口 0 先 fire |
| 最终现象 | Sbuffer 写出顺序颠倒、端口 1 先于端口 0 交付 |
| Bug 类型 | 端口可观察功能失败；独立规格依据为 inferred/open，分类保持 unconfirmed |
| 修复原则 | 端口 1 不得在端口 0 未 fire 时独立 fire；输出必须按 allocated 顺序且两端口依赖满足 |

## 3. 相关硬件架构

PhysicalStoreQueue 顶层输出 io_writeToSbuffer_req_0/1_valid 与 bits_addr/data，其中 req_0/1 的 ready 来自下游 Sbuffer 输入。DeqModule 内含 EnterSbufferQueue 实例 dataQueue（路径 TOP.PhysicalStoreQueue_top.PhysicalStoreQueue.deqModule.dataQueue），以 allocated_0/1 与 deqPtrVec/enqPtrVec 管理两槽。波形层次前缀为 TOP.PhysicalStoreQueue_top。

## 4. 正常行为与规范依据

PSQ-DEQ-ESB 规定：writeToSbuffer_req_0/1_valid 与 bits 在背压期间保持稳定直至 fire；port1 valid 不先于 port0 且 port1 fire 依赖 port0 fire；输出顺序按 EnterSbufferQueue allocated 顺序；enq/deq 指针在 fire 拍按 PopCount 推进。本条来自 inferred/open 要求，尚无启动时独立设计规格确认。当前全量原件在 results/20261226T035330Z-c65dd2e1/。

## 5. 当前 RTL 行为

PhysicalStoreQueue/EnterSbufferQueue.sv 124-125 行：

```verilog
assign io_toSbuffer_req_0_valid_0 = deqPtrVec_0_value ? allocated_1 : allocated_0;
assign io_toSbuffer_req_1_valid_0 = deqPtrVec_1_value ? allocated_1 : allocated_0;
```

111-112、167、184-191 行只用各自 ready&valid 计算 _io_deqPtrMove_0_T/_io_deqPtrMove_1_T 与 doDeqNum，没有把端口 1 fire 门控到端口 0 fire；故 req_1_ready=1 可直接清除另一槽的接受状态，破坏端口依赖与交付顺序。

## 6. 缺陷触发过程

当前全量 run results/20261226T035330Z-c65dd2e1 的该节点原始状态为 FAIL（setup passed、call failed、teardown passed）。同轮波形 results/20261226T035330Z-c65dd2e1/waveforms/main/dut-48.fst 窗口 [29,33] 显示：t=29/30 时 io_writeToSbuffer_req_0_ready=0、req_1_ready=0，req_0_valid=1 且 bits_addr=0x81000，req_1_valid=1 且 bits_addr=0x82000（背压保持），内部 allocated_0=allocated_1=1、deqPtrVec_0_value=0、deqPtrVec_1_value=1、doDeqNum=00；t=31 clock=1 时 req_0_ready=0、req_1_ready=1，req_0_valid=1、req_1_valid=1，req_1 仍携带 slot1 的 0x82000，内部 doDeqNum=01。call 诊断断言首错即该拍：port1 fired while port0 was not ready，observed={'sbuffer_req_0_valid': 1, 'sbuffer_req_0_ready': 0, 'sbuffer_req_1_valid': 1, 'sbuffer_req_1_ready': 1, 'sbuffer_req_1_addr': 532480（0x82000）}。当前全量波形记录止于 t=33（不包含 t=33 行），因此本报告只确认 t=31 首错拍，不引用后续拍状态。

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | 复位后写入 slot0(0x1000/0x81000) 与 slot1(0x2000/0x82000)，许可提交，ready0=0/ready1=0 | allocated_0=1、allocated_1=1，deqPtrVec_0_value=0、deqPtrVec_1_value=1 | req0_valid=1(addr 0x81000)、req1_valid=1(addr 0x82000)，背压保持 |
| 触发及首错 | t=31 仅 req_1_ready=1，req_0_ready=0 | t=31 req_0_valid=1、req_1_valid=1、doDeqNum=01 | 期望 req_1 不 fire 或先交付 slot0；实测 req1_valid=1&req1_ready=1 且 addr=0x82000 |
| 结果可见 | 同拍握手 | 端口 1 单独接受 | 端口 1 先于端口 0 交付 slot1，顺序违背 |

## 7. 设计意图与边界

必须保持的邻近行为：端口 0 单独 ready 时按序交付端口 0（当前全量 test_scenario_psq_deq_port0_ready_only 为 PASS）；两端口同时 ready 时按 allocated 顺序交付并用 PopCount 推进指针；背压期间 payload 稳定。不得通过约束下游 ready 组合掩盖端口 1 依赖缺失。当前全量波形录制窗口止于 [29,33)，因此本次只确认触发拍 t=31 的端口 1 违约，不引用上一轮波形分析后续拍状态。

## 8. 故障传播与影响

已实测影响是两槽排队且仅端口 1 ready 时，较年轻 slot1 在端口 0 未 fire 时被端口 1 接受。未在当前轮验证后续交叉/跨 16B 占用两端口等相邻顺序场景；不能由本例推断所有背压长度或系统级后果。

## 9. 根因分析

当前轮波形 t=31 的 req_0_ready=0、req_1_ready=1、req_0_valid=1、req_1_valid=1 与 req_1_bits_addr=0x82000，对应 EnterSbufferQueue.sv 111-125 与 184-191 的独立 valid/ready 逻辑：端口 1 valid/fire 不依赖端口 0 已 fire。独立 Spec 依据尚为 inferred，因此分类保持 unconfirmed。

## 10. 修复建议

候选（未应用、未复验）：EnterSbufferQueue.sv 在 io_toSbuffer_req_1_valid 或 deq 推进条件中要求端口 0 已 ready/fire（或当端口 0 存在待发项时禁止端口 1 单独 fire）。修后本例在 ready0=0/ready1=1 时 req_1 不应被接受；释放 ready0 后应按 slot0、slot1 顺序输出。相邻仅端口 0 ready 与双端口同时 ready 场景必须保持原行为，否则需重新核对依赖条件。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 两槽排队，仅端口 1 ready | t=31 端口 1 在端口 0 未 ready 时 fire 并给出 slot1 addr 0x82000 | 端口 1 不先于端口 0 fire，FIFO 顺序保持 | 未复验 |
| 仅端口 0 ready / 双端口 ready 对照 | test_scenario_psq_deq_port0_ready_only 当前全量 PASS | 保持原行为 | 未复验 |

## 12. 结论

本例在当前签名全量 results/20261226T035330Z-c65dd2e1 与当前构建下复现端口 1 先于端口 0 出队，原始 FAIL 保留。原始定向复现记录见 BUG-002-CASE-001（原 run results/20261226T030446Z-60eb3236，不改绑），前一全量复现记录见 BUG-002-CASE-002（原 run results/20261226T033525Z-d0d33f5f，不改绑）。关闭条件：设计侧确认端口依赖/顺序合同并修复后，在原节点与相邻 ready 组合复验。

## 13. 参考信息

run results/20261226T035330Z-c65dd2e1；nodeid tests/test_scenario_templates.py::test_static_s_esb_port1_ready_without_port0；需求 PSQ-DEQ-ESB（inferred/open）；受验 RTL PhysicalStoreQueue/EnterSbufferQueue.sv 111-125、167、184-191 行；同轮原始波形 results/20261226T035330Z-c65dd2e1/waveforms/main/dut-48.fst，窗口 [29,33]，关键 t=31 采样值见上；同轮诊断见该 run cases.json 的本节点 call failure。

- 交付波形：[打开 waveform.fst](waveform.fst)（原轮已采集，未核对采样）
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T035330Z-c65dd2e1`；`tests/test_scenario_templates.py::test_static_s_esb_port1_ready_without_port0`；[原运行的本例日志](original.log)。
