
# BUG-001-CASE-003 · StoreQueue：端口0未就绪时端口1先行 fire 并取走第二笔写请求

**项目/版本**：StoreQueue 单元验证，ut_project 构建标识 7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e，受验顶层 StoreQueue/StoreQueue.sv（SHA-256 7831a397681f148684c93bbf1313b67e47189ecaa7b3261e72e82bbbff6ef460），子模块 StoreQueue/EnterSbufferQueue.sv。

**主题**：两笔普通 store 写入 Sbuffer 时，在 port0.req.ready=0、port1.req.ready=1 的合法背压下，port1.req.valid 仍为 1 并发生实际 fire，违反“端口1不先于端口0 fire”的 ready-prefix 合同。

**依据**：设计规格 docs/spec/design/StoreQueue.md 的 SQ-WRITE/FC-WRITE-SBUF（basis inferred）与验证规格 S-WRITE-SBUF-BASE；源码 NewStoreQueue.scala:849-850 的端口 valid 前缀 XSError 与 :1472 的 fire 前缀 assert；同轮用例 tests/test_scenarios_batch4.py::test_write_sbuf_port_order 与原始波形。

**报告状态**：FAIL / open / unconfirmed；尚未修复、未复验。未 confirmed 的原因是任务启动时没有独立规格文档（document_mode=derive，documents 为空），现有要求仅由 RTL/源码与验证规格推断。

## 1. Bug 概述

在普通 store 写 Sbuffer 场景，复位后派发两笔普通 store 并等待两笔进入 Sbuffer 写队列，随后只把 port1.req.ready 置 1、port0.req.ready 保持 0。t=35 ns 的采样沿上，port0.req.valid=1（地址 0x2000、mask 0x000F）且 port1.req.valid=1（地址 0x2020、mask 0x000F）；由于 port1.req.ready=1，port1 在 port0 尚未 fire 时率先 fire。本用例在 M-WRITE-SBUF-PORT-ORDER 期望 writeToSbuffer.port1.req.valid=0，实际为 1。该错误使第二笔 store 的写请求先于第一笔发出，并使内部共享出队指针错位。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | StoreQueue 顶层 writeToSbuffer 端口0/1；内部控制为 PhysicalStoreQueue.deqModule.dataQueue（EnterSbufferQueue）两端口选择与指针 |
| 触发条件 | 复位后合法派发两笔普通 store：slot0/vaddr 0x1000/paddr 0x2000/data 0x1111222233334444/size 2，slot1/vaddr 0x1020/paddr 0x2020/data 0x5566778899AABBCC/size 2；两笔入队后保持 port0.req.ready=0、port1.req.ready=1 |
| 直接错误 | t=35 采样沿：writeToSbuffer.port1.req.valid 期望 0，实测 1；且 port1.req.ready=1，构成 port1 先于 port0 的真实 fire |
| 受影响机制 | Sbuffer 双端口 ready-prefix 排序与共享 deqPtrVec 指针推进 |
| 最终现象 | 写请求顺序被换序：port1 先发 slot1（0x2020），下一步指针错位为 port0.valid=0、port1.valid=1 指向 0x2000（波形 t=37） |
| Bug 类型 | 设计错误：RTL 输出与源码 XSError/assert 不变量及推断的接口合同冲突；需求依据尚未 confirmed |
| 修复原则 | port1 不得在 port0 未 fire 时 fire；双端口同时 ready 时仍应同拍正确发出两槽，单次 fire 不得让共享读指针错位 |

## 3. 相关硬件架构

顶层 StoreQueue 实例化 PhysicalStoreQueue physicalQueue，后者实例化 DeqModule deqModule，再由 deqModule 实例化 EnterSbufferQueue dataQueue。writeToSbuffer_req_0/1 是输出 valid、输入 ready 的写请求通道，分别携带 addr/vaddr/mask/data/wline。波形层次前缀为 TOP.StoreQueue_top.StoreQueue.，下文信号均相对该前缀。

## 4. 正常行为与规范依据

验证规格 S-WRITE-SBUF-BASE 规定 io_writeToSbuffer_req_0/1 在背压期间保持有效载荷，且“端口 1 不先于端口 0 fire”；设计规格 SQ-WRITE/FC-WRITE-SBUF 同样记录该 ready-prefix 约束。独立推导：本例两笔合法普通 store 均已提交且地址/掩码符合独立字节模型（slot0→addr 0x2000、mask 0x000F；slot1→addr 0x2020、mask 0x000F）。当 port0.ready=0 时 port0 不能 fire；由于 port1 也不得先于 port0 fire，在 port1.ready=1 的条件下 port1.valid 必须保持 0。该要求目前在任务输入中只有 inferred/open 依据（缺独立 Sbuffer/StoreQueue 端口合同文档），因此分类保持 unconfirmed。

## 5. 当前 RTL 行为

受验 RTL StoreQueue/EnterSbufferQueue.sv:124-125：

    assign io_toSbuffer_req_0_valid_0 = deqPtrVec_0_value ? allocated_1 : allocated_0;
    assign io_toSbuffer_req_1_valid_0 = deqPtrVec_1_value ? allocated_1 : allocated_0;

两端口 valid 分别独立由 allocated 与各自 deqPtrVec 值选出，没有以 port0 真实 fire 作为 port1 可 fire 的门控。同文件 :164-169 用 doDeqNum 统计两端口 fire 总数并同时加到两个 deqPtrVec；:192-199 将两个指针都更新为各自旧值加 doDeqNum。组合上，波形 t=35 实测 allocated_0=1、allocated_1=1、deqPtrVec_0_value=0、deqPtrVec_1_value=1（源码推断与波形寄存器值一致），因此 valid_0=1、valid_1=allocated_1=1；在 port0.ready=0、port1.ready=1 时 port1 单独 fire，doDeqNum=1，下一步两个指针都加 1 变为 deqPtrVec_0_value=1、deqPtrVec_1_value=0，导致 t=37 port0.valid=0 而 port1.valid=1 且改指 entries_0（0x2000）。DeqModule.sv:638-654 直接把 writeToSbuffer ready/valid 透传给 dataQueue，没有额外门控。NewStoreQueue.scala:850 与 :1472 原本以 XSError/assert 表达端口 valid/fire 前缀不变量，但生成的 SV 中没有保留这些断言。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | reset 释放；派发 2 lane、STA/STD 写入 slot0/slot1；t=27 起两笔都在 Sbuffer 写队列 | allocated_0=1、allocated_1=1、deqPtrVec_0_value=0、deqPtrVec_1_value=1 | port0.valid=1（addr 0x2000/mask 0x000F）、port1.valid=1（addr 0x2020/mask 0x000F） |
| 触发及首错 | t=35 上升沿采样前值：port0.ready=0、port1.ready=1 | 两个 valid 均为 1；port1 满足 ready&valid 而 port0 不满足 | 期望 port1.valid=0；实测 port1.valid=1，port1 在 port0 未 fire 时 fire |
| 结果可见 | 下一拍 t=37 | 单次 port1 fire 使两读指针各加 1：deqPtrVec_0_value=1、deqPtrVec_1_value=0 | port0.valid=0、port1.valid=1 且 port1.addr=0x2000，写请求由 port1 错位取走 |

上述 t=35 与 t=37 的端口及 allocated/deqPtrVec 取值均为本轮原始波形实测；指针为何推进是依据受验 RTL 语法的源码推断。

## 7. 设计意图与边界

必须保持的相邻合法行为：当 port0.ready=1 且 port1.ready=1 时，两端口应能同拍分别发出 slot0（addr 0x2000/mask 0x000F）与 slot1（addr 0x2020/mask 0x000F），并各自恰好完成一次；背压期间未被 fire 的端口 payload 必须保持稳定。本层只负责 Sbuffer 请求接口的排序与握手，不涉及 Sbuffer 实际存储可见性；不能为通过本用例而放宽端口前缀或删除相邻双 ready 行为。

## 8. 故障传播与影响

实测影响：在 port0 单独背压时，第二笔 store 先于第一笔发出，随后 port0 变 invalid、两槽内容被 port1 以错位方式继续服务，第一笔写请求未能在正确端口完成。可能后果是 Sbuffer 接收端看到乱序/端口错位的写请求；若其后还有更多普通 store 且持续 port0 背压，指针错位可能持续累积。未验证范围：未覆盖不同 size/offset、跨 16B、长时间混合背压及复位叠加；不能由本例断言所有背压模式都产生相同后果。

## 9. 根因分析

中心不变量被破坏：端口 1 的 valid/fire 没有被端口 0 的 fire 约束，且 EnterSbufferQueue 只有一个 doDeqNum 同时推进两个端口读指针。独立 valid 使 port1 可在 port0 ready=0 时单独 fire；这一次 fire 却让两个指针都前进 1，于是下一拍 port0 指向未分配槽而 port1 回绕到另一槽，造成错位。已排除：激励合法（两笔合法普通 store、只改变 ready 背压）、采样/比较器一致（同一波形中 t=27-33 双端口均稳定保持；call 比较记录的差异只在 port1.valid 期望 0 实测 1）、独立预期来自字节模型而非读 DUT 内部。仍待设计决定：修复应门控 port1 valid/fire，还是重构两个读指针的推进规则以保持双端口语义一致。

## 10. 修复建议

候选修改（未应用、未复验）：在 StoreQueue/EnterSbufferQueue.sv:125 附近让端口 1 的 valid 只在与端口 0 具备真实 fire 条件时有效，例如在保证不引入 ready->valid 非法握手的前提下门控端口 1 的 fire 许可；并保留 NewStoreQueue.scala:1472 的 fire 前缀 assert 作为不变量。最小候选思路如下（仅为方向，不是已验证补丁）：

    候选（未应用）：io_toSbuffer_req_1_valid_0 = base_valid_1 & (_io_deqPtrMove_0_T)
    同时确认双端口 ready=1 且两槽已分配时两端口仍同拍 fire，doDeqNum=2 后两个指针各前进 2 且不越界。

改后应观察：t=35 在 port0.ready=0 时 port1.valid 变为 0，port0 保持唯一有效；port0 与 port1 同时 ready 时两端口各发各自槽一次；任何单端口 fire 不再改变另一槽的可选地址。能推翻该建议的观察：合法双 ready 时不再能同拍发出两槽，或门控后端口0单独 ready 时仍无法释放其槽。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入：两笔普通 store，port0.ready=0、port1.ready=1 | t=35 port0.valid=1、port1.valid=1，port1 先 fire | port0.valid=1、port1.valid=0，port1 不先 fire | 未复验 |
| 相邻对照：两笔普通 store，port0.ready=1、port1.ready=1 | 本轮未单独断言该对照 | port0 发 0x2000、port1 发 0x2020 各一次且顺序正确 | 未复验 |

## 12. 结论

本例在当前构建上稳定暴露端口 1 先于端口 0 fire 的可见违约，原始 FAIL 保留且不修改断言。根因已定位到 EnterSbufferQueue 的独立端口 valid 与共享 doDeqNum 指针推进；但任务没有独立规格文档，要求状态为 inferred/open，分类保持 unconfirmed。关闭条件：取得独立接口合同确认该前缀规则，设计侧按合同修复后，验证侧复跑 tests/test_scenarios_batch4.py::test_write_sbuf_port_order 及双端口就绪对照均通过，并保留原 FAIL 波形与记录。

## 13. 参考信息

运行 results/20261226T090845Z-76be350e（当前 full run，seed 328285，构建 7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e）；精确节点 tests/test_scenarios_batch4.py::test_write_sbuf_port_order；需求 FC-WRITE-SBUF（docs/spec/design/StoreQueue.md，basis inferred）；受验 RTL StoreQueue/EnterSbufferQueue.sv:124-125,164-169,192-199 与 StoreQueue/DeqModule.sv:638-654；原始诊断由工具附带的 original.log 记录；原始波形 results/20261226T090845Z-76be350e/waveforms/main/dut-54.fst，窗口 [27,37) ns，游标 t=35 ns。当前没有启动时提供的独立规格文档，缺失资料为独立 StoreQueue/Sbuffer 端口接口合同（需确认 port1 不先于 port0 fire 的适用条件与同拍双 ready 语义）。

- 交付波形：[查看波形](/wave/?meta=ut_project/docs/bugs/open/BUG-001-CASE-003-%E7%AB%AF%E5%8F%A31%E5%85%88%E4%BA%8E%E7%AB%AF%E5%8F%A30%E7%81%AB/waveform-BUG-001-CASE-003-%E7%AB%AF%E5%8F%A31%E5%85%88%E4%BA%8E%E7%AB%AF%E5%8F%A30%E7%81%AB.fst.json)（原轮已采集，未核对采样） · [波形原文件](waveform-BUG-001-CASE-003-%E7%AB%AF%E5%8F%A31%E5%85%88%E4%BA%8E%E7%AB%AF%E5%8F%A30%E7%81%AB.fst)
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T090845Z-76be350e`；`tests/test_scenarios_batch4.py::test_write_sbuf_port_order`；[原运行的本例日志](original.log)。
