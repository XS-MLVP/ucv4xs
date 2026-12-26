
# BUG-001-CASE-002 · StoreQueue：跨16B写请求的端口1高段先于端口0低段 fire

**项目/版本**：StoreQueue 单元验证，ut_project 构建标识 7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e，受验顶层 StoreQueue/StoreQueue.sv（SHA-256 7831a397681f148684c93bbf1313b67e47189ecaa7b3261e72e82bbbff6ef460），子模块 StoreQueue/EnterSbufferQueue.sv。

**主题**：一笔合法跨 16B 普通 store 被拆成低段（端口0）与高段（端口1），当 port0.req.ready=0、port1.req.ready=1 时，端口1 的高段在端口0 低段尚未 fire 时先行 fire，违反端口 ready-prefix 与低段先于高段的有序两段要求。

**依据**：设计规格 docs/spec/design/StoreQueue.md 的 SQ-WRITE/FC-WRITE-SBUF/FC-WRITE-SPLIT/FC-RETIRE-ONCE（basis inferred）与验证规格 S-WRITE-SPLIT-BOUNDARY、S-RETIRE-ONCE-MIXED；源码 NewStoreQueue.scala:849-850、:1472 的端口 valid/fire 前缀 XSError/assert；同轮用例 tests/test_scenarios_batch3.py::test_retire_once_port_prefix_order 与原始波形。

**报告状态**：FAIL / open / unconfirmed；尚未修复、未复验。任务启动时无独立规格文档（document_mode=derive，documents 为空），所据要求为 inferred/open。

## 1. Bug 概述

复位后派发一笔合法跨 16B 的普通 store（vaddr 0x100E、paddr 0x200E、data 0xAABBCCDD、size 2），STA 两拍与 STD 完成后该 flow 拆分出低段 addr 0x2000/mask 0xC000/vaddr 0x1000（端口0）与高段 addr 0x2010/mask 0x0003/vaddr 0x1010（端口1）。在 t=19 ns 采样沿，port0.req.ready=0、port1.req.ready=1，而 port0.req.valid=1、port1.req.valid=1；端口1 高段因此在低段尚未 fire 时先行 fire。M-RETIRE-ONCE-EXACT 期望该拍 writeToSbuffer.port1.req.valid=0，实测为 1。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | StoreQueue 顶层 writeToSbuffer 端口0/1；内部控制为 PhysicalStoreQueue.deqModule.dataQueue（EnterSbufferQueue） |
| 触发条件 | 复位空队列后派发 1 lane 合法跨16B普通 store（slot0，vaddr 0x100E/paddr 0x200E/data 0xAABBCCDD/size 2，STA/STD 后进入写队列）；随后保持 port0.req.ready=0、port1.req.ready=1 |
| 直接错误 | t=19 采样沿：writeToSbuffer.port1.req.valid 期望 0，实测 1；port1 携带高段 addr 0x2010/mask 0x0003/vaddr 0x1010 且 ready=1，先行 fire |
| 受影响机制 | 跨16B低/高两段的有序端口发射与共享 deqPtrVec 指针推进 |
| 最终现象 | 高段先发；下一拍 t=21 指针错位为 port0.valid=0、port1.valid=1 且 port1 改指低段 addr 0x2000/mask 0xC000，低段被错误端口继续服务 |
| Bug 类型 | 设计错误：RTL 输出违反源码 XSError/assert 及推断的端口前缀/分段顺序合同；需求依据尚未 confirmed |
| 修复原则 | low 段（端口0）必须先于 high 段（端口1）fire；port0 未就绪时 port1 不得 fire；两段最终各 fire 一次且仅产生一个完成 |

## 3. 相关硬件架构

顶层 StoreQueue 实例化 PhysicalStoreQueue physicalQueue，后者实例化 DeqModule deqModule，再由 deqModule 实例化 EnterSbufferQueue dataQueue。跨 16B store 在 DeqModule 产生两路写请求（io_toSbuffer_req_0 为低段、io_toSbuffer_req_1 为高段），进入 dataQueue 的两个条目；writeToSbuffer_req_0/1 为 valid/ready 通道，valid 输出、ready 输入。波形层次前缀为 TOP.StoreQueue_top.StoreQueue.，下文信号均相对此前缀。

## 4. 正常行为与规范依据

验证规格 S-WRITE-SPLIT-BOUNDARY 明确跨 16B 写请求拆成“端口 0 低段、端口 1 高段，addr/vaddr 加 16，mask 按 16B 分界切割”，两段按序各 fire 一次且仅产生一个普通 credit；S-RETIRE-ONCE-MIXED 要求跨 16B 为有序两段但一次完成。独立拆分模型给出低段 addr 0x2000、vaddr 0x1000、mask 0xC000、data 旋转值；高段 addr 0x2010、vaddr 0x1010、mask 0x0003。当 port0.ready=0 时低段不能 fire；依据 FC-WRITE-SBUF/NewStoreQueue.scala:1472，“端口 1 不先于端口 0 fire”，因此在 port1.ready=1 时 port1.valid 必须保持 0，低段必须由端口0先完成。该要求 basis 为 inferred/open，缺少独立 Sbuffer/跨16B接口合同，故分类保持 unconfirmed。

## 5. 当前 RTL 行为

受验 RTL StoreQueue/EnterSbufferQueue.sv:124-125 中两个端口 valid 分别由 allocated 与各自 deqPtrVec 值独立选择，:111-116 只把各端口 ready&valid 作为独立 fire 计数，:164-169 的 doDeqNum 汇总两端口 fire 数，:192-199 把两个读指针都推进 doDeqNum。本例两段同拍入队后 allocated_0=1、allocated_1=1、deqPtrVec_0_value=0、deqPtrVec_1_value=1（与新波形 t=19 实测一致），故 valid_0=allocated_0=1（低段）、valid_1=allocated_1=1（高段）。由于 port1.ready=1 而 port0.ready=0，doDeqNum=1 且仅 port1 fire；下一拍两个指针各加 1 变为 deqPtrVec_0_value=1、deqPtrVec_1_value=0，t=21 实测 port0.valid=0、port1.valid=1 且 port1 载荷变成低段 addr 0x2000/mask 0xC000，低段被错位交付到端口1。StoreQueue/DeqModule.sv:468-480 与 :638-654 将两个端口请求及 ready 直接透传给 dataQueue，未对 port1 加端口0 fire 门控。NewStoreQueue.scala:850 与 :1472 的前缀断言未保留在生成 RTL 中。上述端口载荷/valid/指针取值来自本轮原始波形；指针推进与门控缺失是结合受验 RTL 的源码推断。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | reset 释放；t=7 派发 lane0；t=9/t=11 STA 两拍写入跨16B元数据；t=13 起 store 已提交并拆成两段 | allocated_0=1、allocated_1=1、deqPtrVec_0_value=0、deqPtrVec_1_value=1 | port0.valid=1（低段 addr 0x2000/vaddr 0x1000/mask 0xC000），port1.valid=1（高段 addr 0x2010/vaddr 0x1010/mask 0x0003） |
| 触发及首错 | t=19 上升沿采样前值：port0.ready=0、port1.ready=1 | 两端口 valid=1；仅 port1 具备 ready&valid | 期望 port1.valid=0（低段必须先在 port0 fire）；实测 port1.valid=1，高段先行 fire |
| 结果可见 | t=21 下一拍 | doDeqNum=1 后两读指针各前进 1：deqPtrVec_0_value=1、deqPtrVec_1_value=0 | port0.valid=0、port1.valid=1 且 port1 改为低段 addr 0x2000/vaddr 0x1000/mask 0xC000，低段未按端口0/顺序交付 |

t=19 与 t=21 的端口、allocated、deqPtrVec 取值均为本轮原始波形实测；“两指针都按 doDeqNum 前进”为受验 RTL 语法推断，且与 t=21 的可见端口切换一致。

## 7. 设计意图与边界

必须保持的相邻行为：当 port0.ready=1 且 port1.ready=1 时，低段应经端口0先发（或同拍与高段各发一次），高段经端口1 发出，两段顺序与独立 split16_segments 模型一致；整个跨 16B flow 仅产生一次完成/sqDeq 计数（两段算一次）。背压期间未 fire 段的有效载荷必须稳定。本层不验证 Sbuffer 实际写入可见性；不得通过修改 split 预期或放宽顺序断言消除失败。

## 8. 故障传播与影响

实测影响：单笔跨 16B store 的高段在低段前先被 Sbuffer 接收，低段随后被错位从端口1 发出；对 Sbuffer 接收端表现为分段顺序与端口身份同时错误。可能后果是跨 16B 事务写入顺序/数据组合错误；未验证范围：未覆盖跨页第二页 PA（UQ 条目）、cache line 边界、其他 size/offset 组合及连续多笔跨 16B 流；本例不能推断所有这些情形均有相同表现。

## 9. 根因分析

不变量被破坏与 BUG-001-CASE-001 同类：端口1 valid 未以端口0 fire 为门控，且 EnterSbufferQueue 用单一 doDeqNum 同时推进两个读指针。单独一次 port1 fire 使两个读指针错位一个槽，低段从端口1 被服务，违反“端口1 不先于端口0 fire”和“低段先于高段”。已排除：激励违法（单笔合法跨 16B store，STA/STD 正常完成）、比较器/采样错误（原始波形引脚直接显示 port1.valid=1/ready=1 与载荷高段，独立拆分模型来自输入字节）、提前终止或完成错误（fire 事件与独立预期首次偏差在 t=19）。尚需设计裁定的是端口门控方案还是共享指针重写；本 CASE 与 BUG-001-CASE-001 共享 BUG 号但独立复验。

## 10. 修复建议

候选修改（未应用、未复验）：StoreQueue/EnterSbufferQueue.sv:125 附近对端口1 的 fire 许可加端口0 fire 条件（例如端口1 valid 需在端口0 可真实 fire 时成立，或等价地由上层/该队列保证两段顺序推进），同时保证双端口同时 ready 时两段各发一次且 doDeqNum=2；并恢复/等效检查 NewStoreQueue.scala:1472 的 fire 前缀不变量。候选方向示例（未验证）：

    候选（未应用）：仅在 port0 真实 fire（_io_deqPtrMove_0_T）时允许 port1 的 valid/fire 生效
    同时在双 ready 合法场景保持两段全部 fire 且指针前进 2。

改后应见：t=19 在 port0.ready=0 时 port1.valid=0，仅 port0 向 Sbuffer 呈现低段；port0.ready=1 后低段经端口0发出、高段经端口1发出，各一次且完成计数为 1。若改后双 ready 场景不能发出两段或低段仍未先发，则建议被推翻。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入：跨16B store，port0.ready=0、port1.ready=1 | t=19 port0.valid=1、port1.valid=1，高段经 port1 先行 fire；t=21 低段被 port1 取走 | port1.valid=0，低段留在端口0等待；两段按低后高各 fire 一次 | 未复验 |
| 相邻对照：同输入但 port0.ready=port1.ready=1 | 本轮未单独作为该节点断言项 | 端口0 低段、端口1 高段按序/同拍各发一次，流量完成一次 | 未复验 |

## 12. 结论

本例独立复现跨 16B 高段先于低段 fire 的端口违约，原始 FAIL 保留、断言不放宽。根因与 BUG-001-CASE-001 位于同一 EnterSbufferQueue 端口选择/指针推进逻辑，但本 CASE 保留自己的波形、首错与复验义务。因缺少独立接口合同，要求仍为 inferred/open，分类为 unconfirmed。关闭条件：合同确认后按设计修复，本节点与双 ready 邻近对照在修后构建复跑通过，且两段载荷/完成次数保持独立模型一致。

## 13. 参考信息

运行 results/20261226T070518Z-18f93d52（当前 full run，seed 328285，构建 7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e）；精确节点 tests/test_scenarios_batch3.py::test_retire_once_port_prefix_order；需求 FC-RETIRE-ONCE（场景 S-RETIRE-ONCE-MIXED；相关分段规则见 FC-WRITE-SPLIT/S-WRITE-SPLIT-BOUNDARY，均为 inferred）；受验 RTL StoreQueue/EnterSbufferQueue.sv:111-125,164-199、StoreQueue/DeqModule.sv:468-480,638-654；原始诊断见工具附带 original.log；原始波形 results/20261226T070518Z-18f93d52/waveforms/main/dut-38.fst，窗口 [11,21) ns，游标 t=19 ns。缺少启动时独立规格文档，需补充独立 StoreQueue/Sbuffer 跨16B端口合同以确认顺序与端口分配要求。

- 交付波形：[查看波形](/wave/?meta=ut_project/docs/bugs/open/BUG-001-CASE-002-%E8%B7%A816B%E9%AB%98%E6%AE%B5%E5%85%88%E4%BA%8E%E4%BD%8E%E6%AE%B5%E7%81%AB/waveform-BUG-001-CASE-002-%E8%B7%A816B%E9%AB%98%E6%AE%B5%E5%85%88%E4%BA%8E%E4%BD%8E%E6%AE%B5%E7%81%AB.fst.json)（原轮已采集，未核对采样） · [波形原文件](waveform-BUG-001-CASE-002-%E8%B7%A816B%E9%AB%98%E6%AE%B5%E5%85%88%E4%BA%8E%E4%BD%8E%E6%AE%B5%E7%81%AB.fst)
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T070518Z-18f93d52`；`tests/test_scenarios_batch3.py::test_retire_once_port_prefix_order`；[原运行的本例日志](original.log)。
