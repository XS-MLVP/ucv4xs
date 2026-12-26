
# BUG-003-CASE-002 · StoreQueue：hasException项单独存在且writeBack背压时不报告异常信息

**项目/版本**：StoreQueue 单元验证，ut_project 构建标识 7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e，受验顶层 StoreQueue/StoreQueue.sv（SHA-256 7831a397681f148684c93bbf1313b67e47189ecaa7b3261e72e82bbbff6ef460），子模块 StoreQueue/DeqModule.sv 与 StoreQueue/PhysicalStoreQueue.sv。

**主题**：单独一笔合法 hasException=1 store 在 robHeadPtr=0 且 writeBack.ready=0 的背压窗口内，writeBack.valid 与 exceptionInfo.valid 始终为 0，exceptionInfo 导出字段虽携带期望值但 valid 不成立，M-EXC-HOLD 比较失败。

**依据**：设计规格 docs/spec/design/StoreQueue.md 的 FC-SPECIAL-EXC（basis open）与 FC-SPECIAL-WB；验证规格 S-SPECIAL-EXC-ITEM/M-EXC-HOLD（写回背压下异常位保持且异常项恰好报告/写回一次）；受验 RTL DeqModule.sv:317,330-334,399-401,426-431,680-699 与 PhysicalStoreQueue.sv:1798-1801,8314-8321,9783-9786；同轮用例 tests/test_scenarios_batch3.py::test_special_exc_hold 与原始波形。

**报告状态**：FAIL / open / unconfirmed；尚未修复、未复验。任务启动时无独立规格文档（document_mode=derive，documents 为空），FC-SPECIAL-EXC 为 basis open。

## 1. Bug 概述

复位后只派发一笔合法异常 store（slot0、rob0、vaddr 0x1104、paddr 0x2104、data 0x01020304、size 2、STA 第二拍 has_exception=1、is_hyper=1），robHeadPtr 恒为 0，随后 20 拍保持 writeBack.ready=0。t=11 ns 输入 STA 第二拍 hasException=1，t=13 ns 起 ctrlEntries_0_hasException=1 且 committed=0；整个窗口内没有任何 writeToSbuffer/toUncacheBuffer/toDCache 请求（符合“异常项无写副作用”），但 writeBack.valid 与 exceptionInfo.valid 始终为 0。t=51 ns 的 hold 样本（用例 window[-1]）在 M-EXC-HOLD 期望 writeBack.valid=1、exceptionInfo.valid=1、robIdx=0、vaddr 0x1104、isHyper=1、debugInfo 0，实测仅 valid 两位为 0，其余已导出字段值匹配。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | StoreQueue 顶层 writeBack/exceptionInfo 输出；内部控制为 PhysicalStoreQueue.ctrlEntries_* 与 DeqModule 状态机 |
| 触发条件 | 复位空队列后派发 1 lane 并写入 hasException=1 的 store（slot0、rob0、vaddr 0x1104/paddr 0x2104/data 0x01020304/size 2/is_hyper=1）；robHeadPtr=0；writeBack.ready 恒为 0 |
| 直接错误 | t=51 hold 样本：writeBack.valid 期望 1 实测 0；exceptionInfo.valid 期望 1 实测 0；字段 robIdx=0、vaddr=0x1104、isHyper=1、isMMIO=0、isNCIO=0 已与预期一致 |
| 受影响机制 | hasException 项从 ctrlEntries.hasException 到 committed/状态机/writeBack 有效生成的通路缺失；背压下无报告 |
| 最终现象 | 异常项无任何写请求且无异常报告；ctrlEntries_0_hasException=1、committed=0、cboState=000、uncacheState=000、sqDeqPtr=0 持续到窗口末 |
| Bug 类型 | 设计错误：导出字段值正确但 valid 永不拉高，违反异常项报告义务；要求 basis open，分类 unconfirmed |
| 修复原则 | hasException 项在无写副作用前提下，应在有限窗口内使 writeBack/exceptionInfo valid 有效并在背压下保持，导出字段与输入一致，ready 握手后恰好完成一次 |

## 3. 相关硬件架构

顶层 StoreQueue 含 VirtualStoreQueue virtualStoreQueue 与 PhysicalStoreQueue physicalQueue；physicalQueue 例化 DeqModule deqModule。STA 第一拍/storeAddrIn 写地址，STA 第二拍/storeAddrInRe 写 hasException/fu 属性；ctrlEntries.hasException 记录该状态，committed 与 DeqModule 的 Sbuffer/Uncache/CBO 状态机决定是否产生输出。writeBack 为 valid/ready 输出通道，exceptionInfo 为同轮 valid+bits 输出；robIdx 来自 fromVirtualStoreQueue.headRobIdx，vaddr/isHyper 来自 head data entry。波形层次前缀为 TOP.StoreQueue_top.StoreQueue.，下文信号相对该前缀。

## 4. 正常行为与规范依据

验证规格 S-SPECIAL-EXC-ITEM 期望 hasException=1 的 store 不得产生 writeToSbuffer/toUncacheBuffer/toDCache 写请求或数据副作用，且 io_exceptionInfo/io_writeBack 在有效拍按已导出字段（robIdx、isHyper、exceptionVec_7/19、vaddr、debugInfo_isMMIO/isNCIO）报告并与来源一致，错误位保持至真实 writeBack fire；M-EXC-HOLD 要求 writeBack 背压下异常位保持且异常项恰好报告/写回一次。独立推导：本笔输入给出 robIdx=0、vaddr=0x1104、isHyper=1、debugInfo_isMMIO/isNCIO=0；在 robHead=0 且 writeBack.ready=0 的合法背压下，异常项应在有限延迟后拉高 writeBack.valid 与 exceptionInfo.valid 并保持，而不应一直为 0。该要求在设计规格 FC-SPECIAL-EXC 标为 basis open，无独立 ExceptionInfo/ROB 消费者合同，故分类保持 unconfirmed。

## 5. 当前 RTL 行为

受验 RTL StoreQueue/DeqModule.sv 中 writeBackValid 仅在 :317 定义为 uncacheState==3'h4 | cboState==3'h5，:680 与 :691 分别驱动 io_writeBack_valid 与 io_exceptionInfo_valid。异常项路径被三处排除：

- :330-334 toSbufferValid_0 要求 io_rdataCtrlEntries_0_committed=1；异常项 committed=0（见下）。
- :399-401 cboState 从 idle 启动条件包含 ~io_rdataCtrlEntries_0_hasException；:426-431 uncacheState 从 idle 启动同样要求 ~io_rdataCtrlEntries_0_hasException；所以 cboState 与 uncacheState 永不为 writeback。
- StoreQueue/PhysicalStoreQueue.sv:1798-1801 的 _GEN_4 为 ctrlEntries_*_hasException 查找向量；:8314-8321 与 :8360-8369 的 committed/commitVec 条件包含 ~_GEN_4[commitPtrExt_*_value]，:9783-9786 将该结果写入 ctrlEntries_0_committed。因此 hasException=1 时 committed 永不为 1。

波形实测：t=11 input storeAddrInRe_0_hasException=1；t=13 起 ctrlEntries_0_hasException=1、ctrlEntries_0_committed=0、cboState=000、uncacheState=000；t=51 时 writeBack.valid=0、exceptionInfo.valid=0、robIdx=0、vaddr 位宽 64 值为 0x1104（二进制 0000000000000000000000000000000000000000000000000001000100000100）、isHyper=1、writeBack.debugInfo_isMMIO=0、debugInfo_isNCIO=0，四类写请求 valid=0。字段值正确但 valid=0 与上述状态机排除的源码推断一致。NewStoreQueue.scala:1248,1261-1279 的 committed 注释同样写明含 !hasException，且源码未提供异常项专用 writeBack 路径。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | reset 释放；派发 lane0；t=9 STA 第一拍、t=11 STA 第二拍 storeAddrInRe_0_hasException=1；robHeadPtr=0、writeBack.ready=0 | t=13 起 ctrlEntries_0_hasException=1、committed=0；cboState=uncacheState=000 | 所有写请求 valid=0；writeBack.valid=0、exceptionInfo.valid=0 |
| 触发及首错 | t=13..51 robHeadPtr 保持 0、writeBack.ready=0；异常项为 head 且无写副作用 | 因 hasException 被排除在 committed 与 CBO/Uncache 启动条件外，writeBackValid 恒 0 | 期望 t=51 之前有效窗口内 writeBack.valid=1、exceptionInfo.valid=1 并保持；实测两位始终 0，sqDeqPtr=0 |
| 结果可见 | t=51 hold 样本（用例 window[-1]） | 保持 ctrlEntries_0_hasException=1、committed=0、cbo/uncache=000 | M-EXC-HOLD 比较：valid 两位期望 1 实测 0；robIdx/vaddr/isHyper/debugInfo 字段值匹配 |

t=11/13/51 的输入、状态与导出字段取自本轮原始波形；状态机门控与 committed 条件为受验 RTL 源码推断且与波形 committed=0、valid=0 一致。

## 7. 设计意图与边界

必须保持的相邻行为：异常项不得产生 Sbuffer/Uncache/DCache 写请求或数据副作用；writeBack/exceptionInfo 一旦 valid，bits 必须在 ready=0 期间保持不变；异常项只报告/写回一次且不阻塞合法后续 flow。若异常项同时带有 MMIO/CBO 属性，优先级与错误位组合需要按独立合同裁定（本用例只含异常属性，未测试组合）。未导出字段（gpaddr、向量元数据、vaNeedExt、isForVSnonLeafPTE、uopIdx/vl/vstart）在本层不可观察，保持规范 gap，不假定正确。

## 8. 故障传播与影响

实测影响：单独异常 store 在 head 且 writeBack 背压时，ROB 永远收不到 exceptionInfo/writeBack 有效；队列项不释放，若后面有后续项会被阻塞（CASE-001 的 slot2 NC 也观察到此阻塞）。无写副作用检查通过，说明不是把异常项误发到下游存储，而是完全缺失报告/退休路径。未验证范围：未验证多个异常项、异常与 redirect 取消、复位在异常等待期间的作用，以及未导出的异常元数据字段。

## 9. 根因分析

根因与 BUG-003-CASE-001 相同但不是通过同一用例代替：hasException 项被 committed 条件和 CBO/Uncache 启动条件同时排除，而 writeBackValid 只由 CBO/Uncache 的 writeback 状态产生，缺少异常专用报告/完成路径。结果是 valid 永不拉高，即使 combinational 的 vaddr/isHyper 等数据字段已正确取自 head 条目。已排除：激励非法（STA 第二拍 has_exception=1、memBackTypeMM=1，合法）、采样错误（原始波形 t=13..51 稳定显示 valid=0 且同 owner 字段稳定）、比较器误差（仅 valid 两位差异，字段值匹配）、外部写请求副作用（断言与观察均无写 fire）。待设计裁定异常项的合法状态机/报告时机与释放动作。

## 10. 修复建议

候选修改（未应用、未复验）：为 hasException 项增加不经过普通 commit/CBO/Uncache 写路径的专用报告与完成条件，使 DeqModule 能在 head 为 hasException 有效条目时拉高 writeBack.valid 与 exceptionInfo.valid（或按合同定义的合法延迟），在 writeBack.ready=0 时保持，并在真实 fire 后恰好释放一次；同时保留无 Sbuffer/Uncache/DCache 副作用。需要与设计/上层确认异常项 exceptionVec_7/19 的期望来源、是否等待 ROB head、以及与 MMIO/CBO 重叠的优先级。判断方向正确的观察：修后 t=13 起有限窗口内（如 t=51 前）writeBack.valid=1 与 exceptionInfo.valid=1、robIdx=0、vaddr=0x1104、isHyper=1，writeBack.ready=0 时保持；ready=1 后仅 fire 一次并释放，且无写请求。若修后 valid 仍不出现或出现写副作用，建议被推翻。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入：单笔 hasException store，robHead=0、writeBack.ready=0 | t=13..51 ctrlEntries_0_hasException=1、committed=0、cbo/uncache=0；t=51 valid=0/0；M-EXC-HOLD FAIL | 有限窗口内 writeBack/exceptionInfo valid=1 并保持，字段 robIdx=0/vaddr=0x1104/isHyper=1；无写请求 | 未复验 |
| 相邻对照：同输入但 writeBack.ready=1 | 本轮未单独测量 | 异常报告恰好完成一次，bits 在 fire 拍保持，随后释放，不重复 | 未复验 |

## 12. 结论

本例在合法单笔 hasException 输入与 writeBack 背压下稳定暴露 valid 永不成立，原始 FAIL 保留、断言不放宽。RTL 报告路径缺失已定位，但 FC-SPECIAL-EXC 为 basis open，缺少独立异常/ExceptionInfo 合同，分类保持 unconfirmed。关闭条件：独立合同确认异常项报告/完成语义，设计补齐路径后，本节点及 ready=1 相邻对照复跑通过，并与 BUG-003-CASE-001 分别保留复验证据。

## 13. 参考信息

运行 results/20261226T070518Z-18f93d52（当前 full run，seed 328285，构建 7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e）；精确节点 tests/test_scenarios_batch3.py::test_special_exc_hold；需求 FC-SPECIAL-EXC（docs/spec/design/StoreQueue.md，basis open；场景 S-SPECIAL-EXC-ITEM/M-EXC-HOLD）；受验 RTL StoreQueue/DeqModule.sv:317,330-334,399-401,426-431,680-699 与 StoreQueue/PhysicalStoreQueue.sv:1798-1801,8314-8321,9783-9786；原始诊断见工具附带 original.log；原始波形 results/20261226T070518Z-18f93d52/waveforms/main/dut-34.fst，窗口 [11,53) ns，游标 t=51 ns。缺少启动时独立文档，需补充独立 StoreQueue/ExceptionInfo/ROB 异常项合同以确认报告时机与背压语义。

- 交付波形：[查看波形](/wave/?meta=ut_project/docs/bugs/open/BUG-003-CASE-002-%E5%BC%82%E5%B8%B8%E9%A1%B9%E8%83%8C%E5%8E%8B%E4%B8%8B%E6%97%A0%E5%BC%82%E5%B8%B8%E6%8A%A5%E5%91%8A/waveform-BUG-003-CASE-002-%E5%BC%82%E5%B8%B8%E9%A1%B9%E8%83%8C%E5%8E%8B%E4%B8%8B%E6%97%A0%E5%BC%82%E5%B8%B8%E6%8A%A5%E5%91%8A.fst.json)（原轮已采集，未核对采样） · [波形原文件](waveform-BUG-003-CASE-002-%E5%BC%82%E5%B8%B8%E9%A1%B9%E8%83%8C%E5%8E%8B%E4%B8%8B%E6%97%A0%E5%BC%82%E5%B8%B8%E6%8A%A5%E5%91%8A.fst)
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T070518Z-18f93d52`；`tests/test_scenarios_batch3.py::test_special_exc_hold`；[原运行的本例日志](original.log)。
