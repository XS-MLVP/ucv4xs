
# BUG-003-CASE-005 · StoreQueue：hasException项到达head后不产生writeBack/exceptionInfo报告并阻塞队列

**项目/版本**：StoreQueue 单元验证，ut_project 构建标识 7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e，受验顶层 StoreQueue/StoreQueue.sv（SHA-256 7831a397681f148684c93bbf1313b67e47189ecaa7b3261e72e82bbbff6ef460），子模块 StoreQueue/DeqModule.sv 与 StoreQueue/PhysicalStoreQueue.sv。

**主题**：合法 STA 第二拍置 hasException=1 的 store 到达 PSQ head 后，在 writeBack 背压窗口内 writeBack.valid 与 exceptionInfo.valid 始终为 0，且因 ctrlEntries.hasException 被排除在 committed/cbo/uncache 路径之外，异常项不发生报告也不释放，后续项被阻塞。

**依据**：设计规格 docs/spec/design/StoreQueue.md 的 FC-SPECIAL-EXC（basis open）与 FC-SPECIAL-WB；验证规格 S-SPECIAL-EXC-ITEM/M-EXC-REPORT 要求异常项在有限窗口内按已导出字段写回/报告一次且无写副作用；受验 RTL DeqModule.sv:317,330-334,399-401,426-431 与 PhysicalStoreQueue.sv:1798-1801,8314-8321,9783-9786,9819-9822；同轮用例 tests/test_scenarios_batch3.py::test_special_exc_item 与原始波形。

**报告状态**：FAIL / open / unconfirmed；尚未修复、未复验。任务启动时无独立规格文档（document_mode=derive，documents 为空），FC-SPECIAL-EXC 在设计与验证规格中均为 basis open，需独立异常/ROB/ExceptionInfo 合同确认。

## 1. Bug 概述

复位后派发 3 个 slot：slot0 普通 store（staff 正常完成）、slot1 异常 store（vaddr 0x1004、paddr 0x2004、data 0x1122334455667788、size 2、STA 第二拍 hasException=1、is_hyper=1）、slot2 NC store。slot0 在 t=25 ns 完成释放使 sqDeqPtr=1；t=27 ns 起 robHeadPtr=1 指向异常项。此后 24 拍窗口内 writeBack.ready=0、robHead 随后推进到 2，writeBack.valid 与 exceptionInfo.valid 始终为 0；内部 ctrlEntries_1_hasException=1 但 committed=0，cboState=uncacheState=0，sqDeqPtr 停在 1，slot2 的 NC 项也无法被服务。用例在 M-EXC-REPORT 期望 writeBack.valid=1、exceptionInfo.valid=1、robIdx=1，实测前两项为 0 且回退样本 robIdx 跟踪到 2；主差异为 writeBack.valid 与 exceptionInfo.valid 期望 1 实测 0。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | StoreQueue 顶层 writeBack/exceptionInfo 输出与 PSQ head/deq 路径；内部 PhysicalStoreQueue 的 ctrlEntries 与 DeqModule 状态机 |
| 触发条件 | 合法派发 slot0 普通 store、slot1 hasException=1 store（STA 第二拍 has_exc=1）、slot2 NC store；slot0 完成后 robHeadPtr 从 0 推进到 1（异常项成为 head），writeBack.ready=0 保持 |
| 直接错误 | t=27..窗口末 exceptionInfo/writeBack valid 期望 1，实测始终 0；M-EXC-REPORT 差异 [0][2]、[1][2] expected 1 actual 0 |
| 受影响机制 | hasException 项进入 committed 与 CBO/Uncache 状态机的条件、异常项报告与释放路径 |
| 最终现象 | hasException 项 ctrlEntries_1_hasException=1、committed=0、cbo/uncache 不启动、无任何写请求、无 writeBack/exceptionInfo、sqDeqPtr 停在 1，队列无法排空且后项阻塞 |
| Bug 类型 | 设计错误：合法 hasException 项缺少导出报告与退休路径，违反 S-SPECIAL-EXC-ITEM 期望；但要求 basis 为 open，分类 unconfirmed |
| 修复原则 | hasException 项应跳过普通/Sbuffer/Uncache/DCache 写副作用，按已导出字段通过 exceptionInfo/writeBack 报告一次并按其握手完成释放；不得阻塞后继项 |

## 3. 相关硬件架构

顶层 StoreQueue 实例化 VirtualStoreQueue virtualStoreQueue 与 PhysicalStoreQueue physicalQueue；physicalQueue 实例化 DeqModule deqModule。STA/STD 在 storeAddrIn/storeDataIn 写入 PSQ 条目，STA 第二拍 storeAddrInRe.hasException 记录到 ctrlEntries.hasException；DeqModule 在 head 条目的 committed/addrValid/dataValid/isCbo/memoryType 条件下推进 Sbuffer/Uncache/CBO 路径并产生 writeBack（valid/ready）与 exceptionInfo（valid+bits）输出。writeBack/exceptionInfo 的 robIdx 来自 fromVirtualStoreQueue.headRobIdx，vaddr/isHyper/exceptionVec_7,19 来自 head data entry 与内部错误寄存器。波形层次前缀为 TOP.StoreQueue_top.StoreQueue.，下文信号相对该前缀。

## 4. 正常行为与规范依据

验证规格 S-SPECIAL-EXC-ITEM 期望：hasException=1 的 store 不得产生 writeToSbuffer/toUncacheBuffer/toDCache 写请求或数据副作用，不满足普通 commit/完成条件；io_exceptionInfo/io_writeBack 在有效拍按已导出字段（robIdx、isHyper、exceptionVec_7/19、vaddr、debugInfo_isMMIO/isNCIO）报告且与来源一致，错误位保持至真实 writeBack fire；completion 要求异常项在有限窗口内按已导出字段写回/报告一次且无写副作用。独立推导：本例 slot1 的 robIdx=1、vaddr=0x1004、isHyper=1、debugInfo_isMMIO/isNCIO=0；在 robHeadPtr=1 且 writeBack.ready=0 的合法背压下，writeBack.valid 与 exceptionInfo.valid 应为 1 并保持到 ready 握手，而不应永远为 0。该要求在设计规格 FC-SPECIAL-EXC 标为 basis open（缺独立异常语义/ExceptionInfoGen/ROB 合同），故分类保持 unconfirmed；缺失字段（gpaddr/向量元数据等）仍按规范 gap 不验证。

## 5. 当前 RTL 行为

受验 RTL 导致异常项无报告的关键语句：

- StoreQueue/DeqModule.sv:317：writeBackValid = (uncacheState == 3'h4) | (cboState == 3'h5)；仅在 Uncache/CBO 的 writeback 状态产生 writeBack 与 exceptionInfo（:680,691）。
- DeqModule.sv:330-334：toSbufferValid_0 需要 io_rdataCtrlEntries_0_committed=1，异常项不会进入普通 Sbuffer 写路径。
- DeqModule.sv:399-401：cboState 从 idle 启动条件包含 ~io_rdataCtrlEntries_0_hasException；:426-431 uncacheState 从 idle 启动同样要求 ~io_rdataCtrlEntries_0_hasException。因此 hasException=1 时 Uncache/CBO 状态机均不启动，writeBackValid 永远为 0。
- StoreQueue/PhysicalStoreQueue.sv:1798-1801 的 _GEN_4 是 ctrlEntries_*_hasException 查找向量；:8314-8321 至 :8360-8369 的 committed/commitVec 条件含 ~_GEN_4[commitPtrExt_*_value]（并依赖 _GEN_1 dataValid、_GEN_2 addrValid）；:9783-9786 与 :9819-9822 将 committed 更新为这些条件。故 hasException 项保持 committed=0。
- 波形实测 t=27：io_fromRob_robHeadPtr_value=00000001、physicalQueue.ctrlEntries_1_hasException=1、ctrlEntries_1_committed=0、cboState=000、uncacheState=000、io_writeBack_valid=0、io_exceptionInfo_valid=0、io_sqDeqPtr_value=000001、io_toLsqEnqCtrl_sqDeq_valid=0，且四类写请求 valid 均为 0。这与上述 RTL 源码推断一致；NewStoreQueue.scala:1248,1261-1279 的注释也明确 committed 含 !hasException，源码在 hasException 条件下没有独立报告/释放路径。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | reset 释放；派发 3 lane；t=17 前写入 slot0 普通、slot1 异常（STA 第二拍 hasException=1）、slot2 NC | slot0 正常提交并写 Sbuffer；slot1 ctrlEntries_1_hasException=1、committed=0；slot2 尚未到 head | t=17 前 port0 向 Sbuffer 写 slot0；writeBack/exceptionInfo.valid=0 |
| 触发及首错 | t=25 slot0 完成 sqDeqPtr=1；t=27 robHeadPtr=1，异常项成为 head，writeBack.ready=0 | cboState=000、uncacheState=000，因 hasException 被排除在启动条件外；committed=0；sqDeqPtr 停在 1 | 期望 writeBack.valid=1、exceptionInfo.valid=1（robIdx=1、vaddr=0x1004、isHyper=1）；实测两者均 0，无写请求 |
| 结果可见 | t=27..53 窗口保持；t=51 robHeadPtr=2，t=55 后 writeBack.bits.robIdx=2 但 valid 仍 0；用例窗口末比较失败 | 异常项既不报告也不释放，后续 NC 项被前缀阻塞；写副作用检查 M-EXC-NO-WRITE 通过 | M-EXC-REPORT 在回退样本期望 valid=1/robIdx=1，实测 valid=0/robIdx=2；主差异为 valid 两位 |

t=17/25/27/51/55 的端口、状态与取值来自本轮原始波形；“因 committed 与状态机门控导致无报告”为结合受验 RTL 的源码推断。用例因窗口内未找到 valid 位为 1 的样本而按代码回退到 window[-1] 作比较，故实际 robIdx 显示 2；首位差异仍是 writeBack.valid 与 exceptionInfo.valid 的 0。

## 7. 设计意图与边界

必须保持的相邻行为：普通 store（本例 slot0）和无异常特殊项（本例 slot2 NC）仍按原有合同完成且各一次；异常项不得产生 Sbuffer/Uncache/DCache 请求或数据副作用；异常报告在 writeBack 背压下保持到真实 fire；后续项不应因异常项永不退休而永久阻塞。本层只验证导出的 exceptionInfo/writeBack 子集字段与释放可见性，不声称 gpaddr、向量元数据、vaNeedExt 等缺失端口字段正确（规范 M-EXC-GAP-FIELDS）。

## 8. 故障传播与影响

实测影响：hasException 项在 PSQ head 永不产生 writeBack/exceptionInfo，ROB 收不到其异常报告；同时 sqDeqPtr 不前进，slot2 及后续所有条目被阻塞，最终队列无法排空。独立无写副作用检查通过（仅 slot0 发生一次写）。未验证范围：未测试异常项被 redirect 取消/复位清除、与 MMIO/CBO 混排、多个异常项连续排队等；也未确认系统是否另有上层异常上报通道可绕过本层（当前顶层仅该组端口可观察）。

## 9. 根因分析

根因是该设计对 hasException 项只有“排除”没有“完成路径”：PhysicalStoreQueue 将 hasException 纳入 committed 排除项，DeqModule 的 Sbuffer 路径要求 committed，CBO/Uncache 状态机入口又显式要求 ~hasException，而 writeBack/exceptionInfo 的 valid 仅来自这两个状态机的 writeback 状态。于是异常项停在 head，既不写、不报告、也不释放，破坏“异常项按已导出字段报告一次并完成/释放”的不变量。已排除：激励非法（hasException 在合法 STA 第二拍置位，setup_store_full 同时给 memBack=1，符合源码 XSError 输入约束）、采样/比较错误（原始波形直接显示 head=1、hasExc1=1、committed=0、valid=0；M-EXC-NO-WRITE 亦通过）、无关字段问题（vaddr/isHyper 等已导出的旧值在波形中可读，差异只在 valid/robIdx）。待设计确认的是：异常项应由哪一路输出、是否需要在 uncache/CBO 之外的专用状态，以及释放/指针推进条件。

## 10. 修复建议

候选修改（未应用、未复验）：这是缺失路径而非单行门控问题。方向是在 DeqModule/PhysicalStoreQueue 为 hasException 的 head 项建立独立的报告/完成状态（或在进入头部的合法时机产生 exceptionInfo/writeBack 有效并等待真实 ready 握手后释放 sqDeqPtr），同时保持其不触发 Sbuffer/Uncache/DCache 写、不进入普通 commit 写路径；并确认异常与 MMIO/CBO 重叠时的优先级与 exceptionVec 位。可先检查将 hasException 排除项从 committed 语义中单独记录所需的最小状态，以及 writeBack.valid 的生成条件是否应包含该状态。判断建议有效的观察：修后 t=27 起的窗口内 writeBack.valid=1 与 exceptionInfo.valid=1、robIdx=1、vaddr=0x1004、isHyper=1，且在 writeBack.ready=0 时保持、ready=1 后恰好 fire 一次并释放；同时 M-EXC-NO-WRITE 仍通过、slot2 NC 随后可完成。若修后仍无报告或出现写副作用，则建议被推翻。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入：slot1 hasException=1 到 head，writeBack.ready=0 | t=27 起 writeBack.valid=0、exceptionInfo.valid=0，sqDeqPtr 停 1；M-EXC-REPORT FAIL | writeBack/exceptionInfo valid=1 并按导出的 robIdx=1/vaddr=0x1004/isHyper=1 报告一次，释放后队列可继续 | 未复验 |
| 相邻对照：slot0 普通 store 与 slot2 NC store | 本用例中 slot0 完成一次且无异常写请求（M-EXC-NO-WRITE PASS）；slot2 因阻塞未执行完成 | 异常项修复后 slot0 与 slot2 仍各按合同完成且无额外写 | 未复验 |

## 12. 结论

本例在合法 hasException 输入下稳定暴露异常项无 writeBack/exceptionInfo 报告且阻塞队列的行为，原始 FAIL 保留、断言不放宽。RTL 缺失路径已定位，但 FC-SPECIAL-EXC 为 basis open，缺少独立异常/ROB 合同，分类保持 unconfirmed。关闭条件：取得独立异常处理与 ExceptionInfo/ROB 接口合同，设计侧明确并实现异常项报告/释放路径，验证侧复跑本节点与相邻普通/NC 对照通过并保留原波形。

## 13. 参考信息

运行 results/20261226T092150Z-d6c8e515（当前 full run，seed 328285，构建 7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e）；精确节点 tests/test_scenarios_batch3.py::test_special_exc_item；需求 FC-SPECIAL-EXC（docs/spec/design/StoreQueue.md，basis open；场景 S-SPECIAL-EXC-ITEM/M-EXC-REPORT）；受验 RTL StoreQueue/DeqModule.sv:317,330-334,399-401,426-431,680-699 与 StoreQueue/PhysicalStoreQueue.sv:1798-1801,8314-8321,9783-9786,9819-9822；原始诊断见工具附带 original.log；原始波形 results/20261226T092150Z-d6c8e515/waveforms/main/dut-46.fst，窗口 [15,55) ns，游标 t=27 ns。缺少启动时独立文档，需补充独立 StoreQueue/ExceptionInfo/ROB 异常项语义合同以确认报告内容与释放条件。

- 交付波形：[查看波形](/wave/?meta=ut_project/docs/bugs/open/BUG-003-CASE-005-%E5%BC%82%E5%B8%B8%E9%A1%B9%E4%B8%8D%E4%BA%A7%E7%94%9FWB%E6%8A%A5%E5%91%8A/waveform-BUG-003-CASE-005-%E5%BC%82%E5%B8%B8%E9%A1%B9%E4%B8%8D%E4%BA%A7%E7%94%9FWB%E6%8A%A5%E5%91%8A.fst.json)（原轮已采集，未核对采样） · [波形原文件](waveform-BUG-003-CASE-005-%E5%BC%82%E5%B8%B8%E9%A1%B9%E4%B8%8D%E4%BA%A7%E7%94%9FWB%E6%8A%A5%E5%91%8A.fst)
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T092150Z-d6c8e515`；`tests/test_scenarios_batch3.py::test_special_exc_item`；[原运行的本例日志](original.log)。
