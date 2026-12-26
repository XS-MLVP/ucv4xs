
# PhysicalStoreQueue：EnterSbufferQueue 端口 1 在端口 0 未就绪时提前出队 · BUG-002-CASE-001

**项目/版本**：PhysicalStoreQueue Toffee UT，工程 ut_project，测试构建与源码指纹见 results/20261226T030446Z-60eb3236/receipt.json 与 manifest.json  
**主题**：两个已分配 Sbuffer 写请求排队时，仅 io_writeToSbuffer_req_1_ready=1、req_0_ready=0，端口 1 单独 fire 使 deqPtr 越过端口 0，破坏 FIFO 顺序。  
**依据**：验证规格 PSQ-DEQ-ESB（inferred，open）要求端口 1 valid 不先于端口 0、端口 1 fire 依赖端口 0 fire、输出按 EnterSbufferQueue allocated 顺序；同轮定向用例与原始波形。  
**报告状态**：FAIL / open / unconfirmed；独立设计规格未确认，未修复、未复验。

## 1. Bug 概述

两个普通 cacheable store 依次提交后，DeqModule 把两者放入 EnterSbufferQueue 两槽且 Sbuffer ready 均保持 0。随后仅把 io_writeToSbuffer_req_1_ready 置 1、req_0_ready 保持 0。t=31 上升沿 req_0_valid=1、req_1_valid=1，端口 1 在端口 0 未 fire 时单独握手，携带的是较年轻 slot1 的地址 0x82000；下一拍 deqPtr 前进 1 并清掉 allocated_1，端口 0 valid 变 0，端口 1 转而呈现 slot0 的 0x81000，顺序被交换且端口 1 独立于端口 0。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | DeqModule / EnterSbufferQueue 两端口写 Sbuffer 队列 |
| 触发条件 | 两个 committed store 已进入 ESB（allocated_0=allocated_1=1），req_0_ready=0 时仅 req_1_ready=1 |
| 直接错误 | req_1_valid=1 且 req_1_ready=1 在 req_0_ready=0 时发生 fire，且首笔端口 1 数据为 slot1 而非最老 slot0 |
| 受影响机制 | EnterSbufferQueue 端口 1 valid/fire 未受端口 0 fire 约束，deqPtr 被 PopCount=1 推进 |
| 最终现象 | Sbuffer 写出顺序颠倒、端口 1 先于端口 0 交付，随后出现 req_0_valid=0 而 req_1_valid=1 |
| Bug 类型 | 端口可观察功能失败；独立规格依据为 inferred，分类保持 unconfirmed |
| 修复原则 | 端口 1 不得在端口 0 未 fire 时独立 fire；输出必须按 allocated 顺序且两端口依赖满足 |

## 3. 相关硬件架构

PhysicalStoreQueue 顶层输出 io_writeToSbuffer_req_0/1_valid 与 bits_addr/data，其中 req_0/1 的 ready 来自下游 Sbuffer 输入。DeqModule 内含 EnterSbufferQueue 实例 dataQueue（路径 TOP.PhysicalStoreQueue_top.PhysicalStoreQueue.deqModule.dataQueue），以 allocated_0/1 与 deqPtrVec/enqPtrVec 管理两槽。波形层次前缀为 TOP.PhysicalStoreQueue_top。

## 4. 正常行为与规范依据

PSQ-DEQ-ESB 规定：writeToSbuffer_req_0/1_valid 与 bits 在背压期间保持稳定直至 fire；port1 valid 不先于 port0 且 port1 fire 依赖 port0 fire；输出顺序按 EnterSbufferQueue allocated 顺序；enq/deq 指针按 PopCount 推进。本条来自 inferred/open 要求，尚无启动时独立设计规格确认。

## 5. 当前 RTL 行为

PhysicalStoreQueue/EnterSbufferQueue.sv 124-125 行：

```verilog
assign io_toSbuffer_req_0_valid_0 = deqPtrVec_0_value ? allocated_1 : allocated_0;
assign io_toSbuffer_req_1_valid_0 = deqPtrVec_1_value ? allocated_1 : allocated_0;
```

111-112、167、184-191 行只用各自 ready&valid 计算 _io_deqPtrMove_0_T/_io_deqPtrMove_1_T 与 doDeqNum，没有把端口 1 fire 门控到端口 0 fire；故 req_1_ready=1 可直接清除当前 deqPtr 指向槽之外的另一槽并使 deqPtr+1。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | 复位后写入 slot0(0x1000/0x81000) 与 slot1(0x2000/0x82000)，许可提交，ready0=0/ready1=0 | ESB allocated_0=1、allocated_1=1，deqPtrVec_0_value=0、deqPtrVec_1_value=1 | req0_valid=1(req0 addr 0x81000)、req1_valid=1(req1 addr 0x82000)，背压保持 |
| 触发及首错 | t≈31 仅 req_1_ready=1，req_0_ready=0 | t=31 上升沿 allocated_0=1、allocated_1=1、deqPtr_1_value=1 | 期望 req_1 不 fire 或先交付 slot0；实测 req1_valid=1&req1_ready=1 fire slot1 0x82000 |
| 结果可见 | 下一拍仍 ready0=0 | t=33 allocated_1=0、deqPtrVec_0_value=1、deqPtrVec_1_value=0 | req0_valid=0、req1_valid=1 且 req1 bits_addr 变为 slot0 0x81000，顺序倒置 |

## 7. 设计意图与边界

必须保持的邻近行为：端口 0 单独 ready 时按序交付端口 0（已有 PSQ-DEQ-ESB port0_ready_only 用例）；两端口同时 ready 时按 allocated 顺序交付并用 PopCount 推进指针；背压期间 payload 稳定。不得通过约束下游 ready 组合掩盖端口 1 依赖缺失。

## 8. 故障传播与影响

已实测影响是两槽排队且仅端口 1 ready 时，较年轻 slot1 先被写出、deqPtr 越过 slot0，随后 slot0 仅从端口 1 输出；消费者看到乱序写出且端口 1 在端口 0 valid=0 时仍有效。未验证 cross16B 占用两端口等相邻顺序场景。

## 9. 根因分析

波形 t=31 在 req_0_ready=0、req_1_ready=1、两槽 allocated 均为 1 时，req_1 独立 fire；t=33 的 allocated_1=0、deqPtrVec_0_value=1、req0_valid=0/req1_valid=1 直接对应 EnterSbufferQueue.sv 111-125 与 184-191 的独立 valid/ready 逻辑。独立 Spec 依据尚为 inferred，因此分类保持 unconfirmed。

## 10. 修复建议

候选（未应用、未复验）：EnterSbufferQueue.sv 在 io_toSbuffer_req_1_valid 或 deq 推进条件中要求端口 0 已 ready/fire（或当端口 0 存在待发项时禁止端口 1 单独 fire）；修后本例在 ready0=0/ready1=1 时 req_1 不应被接受，释放 ready0 后按 slot0、slot1 顺序输出。相邻同时 ready 与仅端口 0 ready 场景必须保持原行为。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 两槽排队，仅端口 1 ready | 端口 1 fire slot1，下一拍端口 0 valid 清零并仅端口 1 给 slot0 | 端口 1 不先于端口 0 fire，FIFO 顺序保持 | 未复验 |
| 仅端口 0 ready / 双端口 ready 对照 | 既有用例通过 | 保持原行为 | 未复验 |

## 12. 结论

本例在当前构建与定向输入下可重复观察到端口 1 先于端口 0 出队与顺序颠倒，原始 FAIL 保留。关闭条件：设计侧确认端口依赖/顺序合同并修复后，在原节点与相邻 ready 组合复验。

## 13. 参考信息

run results/20261226T030446Z-60eb3236；nodeid tests/test_scenario_templates.py::test_static_s_esb_port1_ready_without_port0；需求 PSQ-DEQ-ESB（inferred/open）；受验 RTL PhysicalStoreQueue/EnterSbufferQueue.sv 111-125、167、184-191 行；原始波形 results/20261226T030446Z-60eb3236/waveforms/main/dut-1.fst，窗口 [29,33]，关键 t=31/33 采样值见上。

- 交付波形：[打开 waveform.fst](waveform.fst)（原轮已采集，未核对采样）
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T030446Z-60eb3236`；`tests/test_scenario_templates.py::test_static_s_esb_port1_ready_without_port0`；[原运行的本例日志](original.log)。
