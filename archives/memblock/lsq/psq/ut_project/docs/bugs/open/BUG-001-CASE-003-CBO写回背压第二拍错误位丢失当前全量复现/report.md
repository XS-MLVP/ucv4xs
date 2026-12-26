
# PhysicalStoreQueue：CBO 写回背压第二拍 exceptionVec_19/7 被清零（当前全量回归复现） · BUG-001-CASE-003

**项目/版本**：PhysicalStoreQueue Toffee UT，工程 ut_project；当前签名全量 results/20261226T035330Z-c65dd2e1，构建与源码指纹见该 run 的 receipt.json 与 manifest.json

**主题**：CBO 写回状态（cboState==5）在 io_writeBack_ready=0 背压时，DCache denied/corrupt 锁存的 exceptionVec_7/19 只在首拍有效，下一拍丢失而 writeBack_valid 保持 1。

**依据**：验证规格 PSQ-SPECIAL-WB（inferred，open）要求 writeBack 背压期间 valid 与全部 payload（含 exceptionVec_19/7）保持稳定直至 fire；同轮全量用例与原始波形。

**报告状态**：FAIL（call 失败，teardown 已通过）/ open / unconfirmed；未修复、未复验。

## 1. Bug 概述

当前签名全量中，合法 CBO clean 项在 DCache 返回 resp_valid=1、denied=1、corrupt=1 后进入 writeback，测试把 io_writeBack_ready 保持 0。同轮波形显示 t=29 首拍 writeBack_valid=1 且 exceptionVec_19=1、exceptionVec_7=1；到 t=31（writeBack_valid 仍为 1、ready 仍为 0）输出 exceptionVec_19/7 同时变为 0，exceptionInfo 同源字段同步变为 0，内部 hasHardwareError/hasAccessFault 同步由 1 变为 0。写回未被接受时错误信息已丢失，ROB 将看不到 CBO 访问错误。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | PhysicalStoreQueue / DeqModule 写回状态与错误锁存 |
| 触发条件 | CBO 项经 toDCache req/resp（denied=1、corrupt=1）进入 cboState=5，且 io_writeBack_ready=0 保持至少一拍 |
| 直接错误 | writeBack 背压第二拍 exceptionVec_19 期望 1 实测 0，exceptionVec_7 期望 1 实测 0 |
| 受影响机制 | DeqModule 在 writeback 状态对 hasHardwareError/hasAccessFault 的保持条件 |
| 最终现象 | writeBack_valid 保持 1 但错误向量清零，exceptionInfo 同源输出丢失错误 |
| Bug 类型 | 端口可观察功能失败；独立规格依据为 inferred/open，分类保持 unconfirmed |
| 修复原则 | writeback 背压期间锁存的 denied/corrupt 错误位必须随 writeBack payload 保持稳定直到 ready fire |

## 3. 相关硬件架构

PhysicalStoreQueue 顶层通过 DeqModule 的 CBO FSM 向 DCache 发请求并接收 resp（io_toDCache_resp_valid/denied/corrupt 为输入），在 cboState==5 输出 io_writeBack_valid 与 io_writeBack_bits_exceptionVec_19/7、io_exceptionInfo_valid。io_writeBack_ready 为下游输入。波形层次前缀为 TOP.PhysicalStoreQueue_top。

## 4. 正常行为与规范依据

PSQ-SPECIAL-WB 规定：writeBack_valid 在 uncache 或 CBO writeback 状态为 1；背压期间 valid 与全部 payload（robIdx、exceptionVec_19/7、debugInfo_isMMIO/isNCIO）保持稳定，ready fire 后退出 writeback；错误位在背压期间不丢失。本条来自 inferred/open 要求，尚无启动时独立设计规格确认。当前全量原件在 results/20261226T035330Z-c65dd2e1/，其中 cases.json 与 receipt.json 保留原始失败和构建身份。

## 5. 当前 RTL 行为

PhysicalStoreQueue/DeqModule.sv 415-424 行在时钟沿计算 hasHardwareError/hasAccessFault：

```verilog
hasHardwareError <=
  ~_GEN_6
  & (io_toDCache_resp_ready_0
       ? io_toDCache_resp_valid & io_toDCache_resp_bits_corrupt
       : ~_GEN_8 & hasHardwareError);
```

其中 _GEN_6=uncacheState==3，_GEN_8=uncacheState==4 | cboState==5（388 行）。在 cboState==5 写回态，io_toDCache_resp_ready_0=(cboState==4) 为 0，故走 else 分支 ~_GEN_8 & hasHardwareError = 0，第一拍后错误位被清零；而 writeBackValid 仍由 cboState==5 保持（317 行）。

## 6. 缺陷触发过程

当前全量 run results/20261226T035330Z-c65dd2e1 的该节点原始状态为 FAIL（setup passed、call failed、teardown passed）。同轮波形 results/20261226T035330Z-c65dd2e1/waveforms/main/dut-47.fst 窗口 [26,33] 采样显示：t=27/29 io_toDCache_resp_valid=1、denied=1、corrupt=1，t=29 writeBack_valid=1 且 exceptionVec_19=1、exceptionVec_7=1（首拍符合预期）；t=31 clock=1、writeBack_valid=1、io_writeBack_ready=0 时 exceptionVec_19/7 变为 0，exceptionInfo_valid=1 且 exceptionInfo exceptionVec_19/7 同步为 0，内部 cboState=101 而 hasHardwareError/hasAccessFault 由 1 变 0。call 诊断首错为 checker 的 writeback.valid.hold payload changed under backpressure：expected exceptionVec_19=1、exceptionVec_7=1，actual 0、0。

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | 合法复位后写入 slot0 CBO clean，preCommit/retired=1 | cboState=3 发 DCache req，resp 后转 cboState=5 | 无错误位 |
| 触发及首错 | t=27 resp_valid=1、denied=1、corrupt=1；t=29 写回有效且 ready=0 | t=29 cboState=101，hasHardwareError=1、hasAccessFault=1 | exceptionVec_19/7=1，符合预期 |
| 结果可见 | t=31 上升沿，ready 仍为 0 | writeBack_valid 保持 1，hasHardwareError/hasAccessFault 变 0 | exceptionVec_19/7 期望 1 实测 0；exceptionInfo 同步 0 |

## 7. 设计意图与边界

必须保持的邻近行为：ready=1 时正常 fire 并退出写回、无错误时错误位保持 0、uncache 写回路径的 payload 保持。不得通过屏蔽 writeBack 背压或删除错误位检查来放宽。当前全量中相邻无错误 CBO 写回用例 test_scenario_psq_special_wb 为 PASS，可作为回归对照。

## 8. 故障传播与影响

已实测影响是本配置下 CBO denied/corrupt 在写回背压第二拍从顶层端口丢失；若真实 ROB 在后续拍消费 exceptionInfo/writeBack，将看不到访问错误。未验证更长背压、其他 CBO 类型及其他错误源。

## 9. 根因分析

同轮波形 t=29 首拍 exceptionVec_19/7=1，t=31 在 ready=0、valid=1 不变时变为 0，且同拍内部 hasHardwareError/hasAccessFault 由 1 变 0；结合 DeqModule.sv 415-424 的 ~_GEN_8 条款，可定位为 writeback 状态未被作为错误保持条件。缺乏 confirmed 独立合同，因此分类暂为 unconfirmed 而非 rtl。

## 10. 修复建议

候选（未应用、未复验）：DeqModule.sv 415-424 行在 cboState==5 且写回未 fire 时保持已锁存错误，仅在写回 fire 或复位/下一事务边界清除。若修改后本例在 t=31 及更长背压每拍保持 exceptionVec_19/7=1，而相邻无错误 CBO 写回与 ready=1 直接 fire 对照仍保持原行为，则支持该建议；反之需重新检查错误保持条件。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| CBO denied+corrupt 背压第二拍 | exceptionVec_19/7 1→0 | 保持 1 | 未复验 |
| 无错误 CBO 背压/直接 fire 对照 | test_scenario_psq_special_wb 当前全量 PASS | 保持原行为 | 未复验 |

## 12. 结论

本例在当前签名全量 results/20261226T035330Z-c65dd2e1 与当前构建下复现写回背压错误位丢失，原始 FAIL 保留。前一全量 results/20261226T033525Z-d0d33f5f 中同一节点因 fixture 清理重复抛出同一 checker 异常而为 ERROR；已修复 env 清理仅在消费者异常尚未送达测试调用者时重抛（验证设施修复，不改 DUT 判据），本全量 call 仍 FAIL、teardown 通过。原始定向复现记录见 BUG-001-CASE-001（原 run results/20261226T030446Z-60eb3236，不改绑），前一全量复现记录见 BUG-001-CASE-002（原 run results/20261226T033525Z-d0d33f5f，不改绑）。关闭条件：设计侧确认独立写回保持合同并修复后，在原节点与相邻对照复验。

## 13. 参考信息

run results/20261226T035330Z-c65dd2e1；nodeid tests/test_scenario_templates.py::test_static_s_deq_wberr_cbo_writeback_hold_error_bits；需求 PSQ-SPECIAL-WB（inferred/open）；受验 RTL PhysicalStoreQueue/DeqModule.sv 388、415-424 行；同轮原始波形 results/20261226T035330Z-c65dd2e1/waveforms/main/dut-47.fst，窗口 [26,33]，关键 t=29/31 采样值见上；同轮诊断见该 run cases.json 的本节点 call failure。

- 交付波形：[打开 waveform.fst](waveform.fst)（原轮已采集，未核对采样）
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T035330Z-c65dd2e1`；`tests/test_scenario_templates.py::test_static_s_deq_wberr_cbo_writeback_hold_error_bits`；[原运行的本例日志](original.log)。
