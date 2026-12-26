
# BUG-002-CASE-002 · StoreQueue：CBO的DCache denied/corrupt异常位在writeBack fire前被清零

**项目/版本**：StoreQueue 单元验证，ut_project 构建标识 7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e，受验顶层 StoreQueue/StoreQueue.sv（SHA-256 7831a397681f148684c93bbf1313b67e47189ecaa7b3261e72e82bbbff6ef460），子模块 StoreQueue/DeqModule.sv。

**主题**：非 zero CBO 在 waitResp 采样到 toDCache.resp.valid&denied&corrupt 后，进入 writeback 状态且 writeBack.ready=0 背压一拍；下一拍 writeBack 仍 valid 但 exceptionVec_7/19 被清零，到真实 fire 拍（t=25）异常位为 0，违反异常位保持至真实 writeBack fire 的要求。

**依据**：设计规格 docs/spec/design/StoreQueue.md 的 FC-SPECIAL-CBO（basis inferred）与 FC-SPECIAL-WB；验证规格 S-SPECIAL-CBO-FLOW/M-CBO-DCACHE-ERR；源码 NewStoreQueue.scala:1104-1126 与 DeqModule.sv:415-424,684-685,696-697；同轮用例 tests/test_scenarios_batch3.py::test_special_cbo_dcache_err 与原始波形。

**报告状态**：FAIL / open / unconfirmed；尚未修复、未复验。任务启动时无独立规格文档（document_mode=derive，documents 为空），所据要求为 inferred/open。

## 1. Bug 概述

复位后派发一笔非 zero CBO（fuOpType=1，DCache 请求 opcode=0），经 sbufferCtrl.req.flush 等待 resp.empty 后向 toDCache 发一次 req；在 waitResp 状态施加 toDCache.resp.valid=1、denied=1、corrupt=1 并于 t=21 ns 完成 resp 握手。t=23 ns 进入 writeback，writeBack.valid=1、exceptionInfo.valid=1 且 writeBack/exceptionInfo 的 exceptionVec_7=1、exceptionVec_19=1（内部 hasAccessFault=1、hasHardwareError=1），但 writeBack.ready=0。t=25 ns writeBack.ready 变为 1 的 fire 拍，writeBack.valid 仍为 1，然而 exceptionVec_7=0、exceptionVec_19=0（内部两错误寄存器变为 0）。用例在 M-CBO-DCACHE-ERR 期望 writeBack 与 exceptionInfo 的 exceptionVec_7/exceptionVec_19 均为 1，实测四个位全为 0。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | StoreQueue 顶层 writeBack/exceptionInfo 输出；内部控制为 PhysicalStoreQueue.deqModule 的 CBO 状态机与 hasAccessFault/hasHardwareError 寄存器 |
| 触发条件 | 合法非 zero CBO（slot0/rob0，vaddr 0x2044、paddr 0x3044、data 0、size 2、fuOpType=1、is_hyper=1）在 sbufferCtrl.resp.empty=1 后发 toDCache req；resp 拍置 valid=1/denied=1/corrupt=1；随后保持 writeBack.ready=0 一拍，再置 writeBack.ready=1 完成 WB fire |
| 直接错误 | t=25（WB fire 拍）writeBack.bits.exceptionVec_7、exceptionVec_19 及 exceptionInfo 同名字段期望 1，实测 0；t=23 背压拍这些位曾为 1 |
| 受影响机制 | CBO 错误位在 writeback 状态的保持逻辑与 writeBack 背压稳定性 |
| 最终现象 | 写回握手携带的异常位为 0，denied/corrupt 错误未传到 ROB；compare 差异为 M-CBO-DCACHE-ERR [5][6][12][13] expected 1 actual 0 |
| Bug 类型 | 设计错误：valid/ready 背压期间 bits 未保持，违反 FC-SPECIAL-CBO/FC-SPECIAL-WB 与 valid/ready 稳妥性；需求依据尚未 confirmed |
| 修复原则 | 将错误位清零条件绑定到真实 writeBack fire（或离开 writeback），只要 valid=1 且未 fire 就必须保持 denied→exc7、corrupt→exc19 的采样值 |

## 3. 相关硬件架构

顶层 StoreQueue 实例化 PhysicalStoreQueue physicalQueue，后者实例化 DeqModule deqModule。CBO FSM 在 cboState 中依次经过 flushSb→sendReq→waitResp→writeback，writeBackValid 在 cboState==writeback（或 uncacheState==writeback）时有效。toDCache.req/resp 是 valid/ready 通道；writeBack 为输出 valid+b：robIdx、exceptionVec_19/7、debugInfo_isMMIO/isNCIO，输入 writeBack.ready；exceptionInfo 与 writeBack 同轮有效并导出同名异常位与 vaddr/isHyper。波形层次前缀为 TOP.StoreQueue_top.StoreQueue.，下文信号相对该前缀。

## 4. 正常行为与规范依据

验证规格 S-SPECIAL-CBO-FLOW 与 M-CBO-DCACHE-ERR 规定：DCache resp denied/corrupt 记录为 accessFault/hardwareError 并随 writeBack/exceptionInfo 输出，保持至真实 WB fire；FC-SPECIAL-WB 要求 writeBack 为 valid/ready 通道，valid 为高时 bits 保持稳定直到 ready，下游未 ready 不得丢失/提前清除。按本例合法输入：t=21 resp 握手时 denied=1→exceptionVec_7（storeAccessFault）=1、corrupt=1→exceptionVec_19（hardwareError）=1（见 Scala 1124-1125 映射及 DeqModule 684-685,696-697）。t=23 writeBack.valid=1 且 ready=0 时 bits 必须保持 1；t=25 真实 fire 握手时仍必须采样到 1、1，直到 fire 后才允许清零。该要求依据为 inferred（无独立 DCache/StoreQueue 接口合同），分类保持 unconfirmed。

## 5. 当前 RTL 行为

受验 RTL StoreQueue/DeqModule.sv:415-424 的寄存器更新：

    hasHardwareError <= ~_GEN_6 & (io_toDCache_resp_ready_0
      ? io_toDCache_resp_valid & io_toDCache_resp_bits_corrupt
      : ~_GEN_8 & hasHardwareError);
    hasAccessFault <= ~_GEN_6 & (io_toDCache_resp_ready_0
      ? io_toDCache_resp_valid & io_toDCache_resp_bits_denied
      : ~_GEN_8 & hasAccessFault);

其中 :386-388 定义 _GEN_6=uncacheState==3'h3、_GEN_7=uncacheState==3'h4、_GEN_3=cboState==3'h5、_GEN_8=_GEN_7|_GEN_3。CBO 进入 writeback 即 cboState=3'h5，故下一拍 ~_GEN_8=0，无论 io_writeBack_ready 是否为 1，两个错误寄存器都被清零。:684-685 与 :696-697 把 hasAccessFault/hasHardwareError 直接赋给 writeBack/exceptionInfo 的 exceptionVec_7/19。结合波形：t=21 resp 握手后，t=23 实测 cboState=101、writeBack.valid=1、writeBack.ready=0、exceptionVec_7/19=1、hasAccessFault=1、hasHardwareError=1；到 t=25 实测 writeBack.ready=1、writeBack.valid=1 但 exceptionVec_7/19=0、hasAccessFault=0、hasHardwareError=0。源码 NewStoreQueue.scala:1104-1118 中 .elsewhen(uncacheState===writeback || cboState===writeback) 同样无条件赋值 false，说明该行为来源于设计源码而非生成工具偏差；但其结果违反 writeBack 背压保持约束。波形端口/寄存器值为实测，清零条件是源码推断。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | reset 释放后派发/写入非 zero CBO，sbufferCtrl.resp.empty=1，toDCache.req.ready=1，writeBack.ready=0 | cboState 由 flushSb 进入 sendReq→waitResp；t=19 req valid&ready fire | 请求只发一次；writeBack.valid=0、exceptionInfo.valid=0 |
| 触发及首错 | t=21 上升沿采样前值：toDCache.resp.valid=1、resp.ready=1、denied=1、corrupt=1 | cboState=100（waitResp）握手，记录 hasAccessFault=1、hasHardwareError=1；下一状态 writeback=101 | t=23 writeBack.valid=1（ready=0）时 exceptionVec_7=1、exceptionVec_19=1（此时尚正确） |
| 结果可见 | t=25 上升沿：writeBack.ready=1，writeBack.valid 仍为 1 的 fire 拍 | cboState==101 导致 ~_GEN_8=0；本拍 hasAccessFault=0、hasHardwareError=0；直到 t=27 才回 idle | 期望 exceptionVec_7=1、exceptionVec_19=1；实测 writeBack/exceptionInfo 四位全部为 0 |

t=21/23/25/27 的引脚、valid/ready 与内部状态取值均来自本轮原始波形。t=25 的 fire 拍是 test_special_cbo_dcache_err 的比较样本；写回字段其余项（robIdx=0、vaddr 0x2044、isHyper=1、isMMIO=0、isNCIO=0）均匹配。

## 7. 设计意图与边界

必须保持的相邻行为：正常无错误 CBO（denied=0、corrupt=0）在 writeBack 握手时 exceptionVec_7/19 仍为 0；denied 与 corrupt 独立置位（仅 denied=1 时 exc7=1/exc19=0，仅 corrupt=1 时反之）且在 ready 立即为 1 时于首个 writeBack fire 拍仍保持正确；flush/sendReq/waitResp 序列与非 zero CBO 不产生普通 Sbuffer 写数据保持。本层不涉及 DCache 实际错误注入语义，只要求 StoreQueue 对响应错误按公开合同映射并在握手前保持。

## 8. 故障传播与影响

实测影响：CBO 的 denied/corrupt 错误在 writeBack 背压一拍的时序下于 WB fire 拍丢失，ROB 收到的 exceptionVec_7/19 为 0，可能把访问错误当正常写回处理。若下游 writeBack.ready 立即为 1 且无背压，可能掩盖该问题（t=23 已采样到 1，但未成为真实 fire）；任何 ≥1 拍的 writeBack 背压都会触发清零。未验证范围：未覆盖 Uncache/MMIO 路径的 corrupt/denied（顶层无该字段端口，见规范 gap）、不同背压长度及与后续 store 混排；本用例只证实非 zero CBO 单笔路径。

## 9. 根因分析

根因是错误位清除条件用了“状态处于 writeback”而非“真实 writeBack fire”。在 valid=1、ready=0 的背压拍，状态已进入 writeback，下一拍错误寄存器被强制为 0，导致有效窗口内的 bits 在 fire 前改变，违反 valid/ready 的保持不变量与异常位保持至真实 WB fire 的要求。已排除：激励非法（合法 CBO 配置、denied/corrupt 同拍合法响应）、采样/比较错误（原始波形 t=23 与 t=25 的引脚值直接显示位变化，比较器记录只该字段差异）、测试期待来源问题（denied→exc7/corrupt→exc19 映射由独立规格/Scala 给出）。已确认源码位置：DeqModule.sv:415-424 与 NewStoreQueue.scala:1104-1118；尚未验证具体修复方案。

## 10. 修复建议

候选修改（未应用、未复验）：把 StoreQueue/DeqModule.sv:415-424 中 else 分支的保留条件改为仅在真实 writeBack fire（io_writeBack_ready & writeBackValid，及相同 uncache 条件）或离开对应状态时清零；在 writeback 背压期间保持寄存器。对应 Scala 1104-1118 也应同改。方向示例：

    候选（未应用）：在 cboState==waitResp 采样 resp 错误到 writeback；在 cboState==writeback 时仅当 io_writeBack_ready & writeBackValid 才清零 hasHardwareError/hasAccessFault

改后应观察：t=23 背压拍仍为 1/1；t=25 fire 拍仍为 1/1；t=27 离开 writeback 后允许清零；无错误响应保持 0/0。若修复后 t=25 仍为 0 或在无错误场景误置 1，则该建议被推翻。相邻合法场景还须验证仅 denied 或仅 corrupt 的映射以及 ready 立即为 1 的路径。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入：CBO denied=1&corrupt=1，writeBack.ready 先 0 后 1 | t=23 bits=1/1，t=25 fire 拍 bits=0/0，compare FAIL | t=25 fire 拍 exceptionVec_7=1、exceptionVec_19=1 并保持到 fire 后 | 未复验 |
| 相邻对照：同一 CBO 但 writeBack.ready 立即为 1 | 本轮未单独测量 | 首个 writeBack fire 拍仍携带 exc7=1/exc19=1 且仅写回一次 | 未复验 |

## 12. 结论

本例在合法 CBO 输入与合法 writeBack 背压下稳定暴露异常位在 fire 前清零，原始 FAIL 保留、断言不放宽。根因已定位到 DeqModule 错误位更新未受 fire 门控并与 Scala 1104-1118 一致；但要求仅为 inferred，分类保持 unconfirmed。关闭条件：取得独立 DCache/CBO 接口合同确认异常位保持规则，修后复跑 tests/test_scenarios_batch3.py::test_special_cbo_dcache_err 及无背压/单错误相邻对照通过，并更新原波形与记录。

## 13. 参考信息

运行 results/20261226T090845Z-76be350e（当前 full run，seed 328285，构建 7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e）；精确节点 tests/test_scenarios_batch3.py::test_special_cbo_dcache_err；需求 FC-SPECIAL-CBO（docs/spec/design/StoreQueue.md，basis inferred；关联 S-SPECIAL-CBO-FLOW M-CBO-DCACHE-ERR）；受验 RTL StoreQueue/DeqModule.sv:386-388,415-424,684-685,696-697；原始诊断见工具附带 original.log；原始波形 results/20261226T090845Z-76be350e/waveforms/main/dut-45.fst，窗口 [17,28) ns，游标 t=25 ns。缺少启动时独立文档，需补充独立 DCache/StoreQueue 接口合同确认 denied/corrupt 映射与 writeBack 背压保持义务。

- 交付波形：[查看波形](/wave/?meta=ut_project/docs/bugs/open/BUG-002-CASE-002-CBO%E5%BC%82%E5%B8%B8%E4%BD%8D%E5%9C%A8WB%E5%89%8D%E6%B8%85%E9%9B%B6/waveform-BUG-002-CASE-002-CBO%E5%BC%82%E5%B8%B8%E4%BD%8D%E5%9C%A8WB%E5%89%8D%E6%B8%85%E9%9B%B6.fst.json)（原轮已采集，未核对采样） · [波形原文件](waveform-BUG-002-CASE-002-CBO%E5%BC%82%E5%B8%B8%E4%BD%8D%E5%9C%A8WB%E5%89%8D%E6%B8%85%E9%9B%B6.fst)
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T090845Z-76be350e`；`tests/test_scenarios_batch3.py::test_special_cbo_dcache_err`；[原运行的本例日志](original.log)。
