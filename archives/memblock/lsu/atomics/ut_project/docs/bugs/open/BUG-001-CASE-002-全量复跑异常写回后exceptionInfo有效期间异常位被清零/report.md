
# BUG-001-CASE-002 · AtomicsUnit：全量复跑异常写回后 exceptionInfo.valid 仍为 1，但 exceptionVec 异常位被清零

**项目/版本**：AtomicsUnit，DUT 工程 ut_project，受验 RTL `AtomicsUnit/AtomicsUnit.sv`（sha256 7c9606db25452d10e20b850daf06d3d300951b9db252ce2c1749c08147e7719e），原生构建 ID 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7。  
**主题**：非 AMOCAS 异常事务在写回拍后清除 exceptionVec 寄存器，而 io_exceptionInfo_valid 仍保持为 1，导致有效期间异常向量从 1 变为 0。  
**依据**：docs/spec/design/AtomicsUnit.md 的 FC-REDIRECT（statement/timing，basis=open）与 docs/spec/verification/AtomicsUnit.md 的 S-REDIRECT-EXINFO（expected 要求 bits 与当前异常事务一致并在 valid=1 期间稳定）；同轮用例 tests/test_batch2_reset_redirect.py::test_scenario_redirect_exinfo 的 M-REDIRECT-BITS 失败诊断与同轮 WaveInfo 波形观察（窗口 [7,23)，at_time=15）。本轮资料模式 derive，无独立规格，FC-REDIRECT 依据为 open，不能标为 confirmed。  
**报告状态**：FAIL / open / unconfirmed；未修复，未复验。已实测到 DUT 行为与推断预期的偏差并定位 RTL 门控，但独立要求缺失，分类保持 unconfirmed。

## 1. Bug 概述

在异常路径事务（LR、TLB pf_ld=1）完成 s_finish 写回后的下一拍，`io_exceptionInfo_valid` 仍为 1，但 `io_exceptionInfo_bits_exceptionVec_13` 从 1 被清为 0。按 S-REDIRECT-EXINFO 的推断预期，异常向量应与本笔异常事务一致并在 valid=1 期间保持稳定，直到 io_redirect_valid 将 valid 清零。该偏差已在 DUT 顶层端口上实测，不只是比较器差异；由于没有独立规格确认该要求，报告分类保持 unconfirmed，但 DUT 行为、首错时刻和 RTL 机制已查清。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | AtomicsUnit 顶层异常信息输出与异常向量寄存器更新 |
| 触发条件 | LR sta 被接受，dtlb 非 miss 响应置 pf_ld=1，异常路径经 s_pm 进入 s_finish 并完成写回；未立即 redirect |
| 直接错误 | 写回后下一拍 exceptionInfo.valid 仍为 1，exceptionVec_13 期望保持 1，实测变为 0 |
| 受影响机制 | exceptionVec_* 寄存器在非 AMOCAS 的写回状态被整体清零，atom_override_xtval 却独立保持 |
| 最终现象 | io_exceptionInfo_valid=1 期间 io_exceptionInfo_bits_exceptionVec_13 由 1 变 0，并保持到 redirect 清除 valid |
| Bug 类型 | 波形实测与受验 RTL 行号一致，指向 DUT 异常向量保持逻辑错误；因 FC-REDIRECT 依据为 open，根因分类保留 unconfirmed |
| 修复原则 | exceptionInfo.valid 为高期间，所有 exceptionVec 位与 robIdx/vaddr/gpaddr/isVSnonLeaf 必须保持本笔异常事务的值，直到 redirect 下一拍清零 valid |

## 3. 相关硬件架构

生产者经 `io_in`（valid/ready）提交 sta 微操作，DUT 向 `io_dtlb_req` 发起请求并从 `io_dtlb_resp` 接收非 miss 响应；异常路径在 s_pm 后进入 s_finish 写回 `io_out_toRob`/`io_out_toIntRf`，同时置位内部 `atom_override_xtval`。`io_exceptionInfo_valid` 直接等于 `atom_override_xtval`，其 bits 来自 `uop_robIdx_*`、`rs1`、`gpaddr`、`isForVSnonLeafPTE` 与 `exceptionVec_*`。`io_redirect_valid` 在上升沿采样，下一拍清 `atom_override_xtval`。波形层次前缀统一为 `TOP.AtomicsUnit_top.AtomicsUnit`。

## 4. 正常行为与规范依据

依据 docs/spec/design/AtomicsUnit.md 的 FC-REDIRECT（第 278–287 行，basis=open）与 docs/spec/verification/AtomicsUnit.md 的 S-REDIRECT-EXINFO（第 313–321 行，oracle 为 inferred）：异常路径置位后 `io_exceptionInfo_valid=1` 并保持；`io_exceptionInfo` 的 robIdx/vaddr/gpaddr/isForVSnonLeafPTE 与异常稀疏向量应与当前异常事务一致并在 valid=1 期间稳定；`io_redirect_valid` 上升沿后的下一拍 exceptionInfo.valid 清 0。本笔输入历史为 LR（opcode 0, size W）src_0=0x20004、robIdx=(flag=1,value=0x31,isFormer=0)、pdest=0x61；dtlb 响应 paddr=0x30004、fullva=0x20004、gpaddr=0x123456789ABCDEF0、isForVSnonLeafPTE=1、pf_ld=1、miss=0、pbmt=0。按推断合同期望 `io_exceptionInfo_bits_exceptionVec_13=1` 且在整个 valid 窗口保持 1，redirect 后下一拍 valid=0。当前缺少独立规格确认“valid 期间 bits 必须稳定”这一条款，需用户补充 ROB/异常接口合同或 AtomicsUnit 独立规格。复现选择为 `RunToffee(targets=["tests/test_batch2_reset_redirect.py::test_scenario_redirect_exinfo"])`，seed=249614。

## 5. 当前 RTL 行为

受验文件 `AtomicsUnit/AtomicsUnit.sv`：

- 第 266 行：`wire _difftest_valid_T = state == 4'h7;`
- 第 396–400 行：
  `wire _GEN_15 = {uop_fuOpType[6:4], uop_fuOpType[0]} == 4'hA;`
  `wire _GEN_16 = _GEN_15 & uop_fuOpType[3:1] == 3'h4;`
  `wire _GEN_17 = _GEN_15 & ~_GEN_16;`
  `wire _GEN_18 = _difftest_valid_T & io_out_toRob_valid_0;`
  `wire _GEN_19 = ~_GEN_18 | _GEN_16 | _GEN_17;`
- 第 524–525 行：
  `exceptionVec_13 <= ~_GEN_20 & _GEN_19 & (_GEN_5 ? io_dtlb_resp_bits_excp_0_pf_ld : exceptionVec_13);`
- 第 555 行：`atom_override_xtval <= ~io_redirect_valid & (_GEN_13 | atom_override_xtval);`
- 第 908 行：`assign io_exceptionInfo_valid = atom_override_xtval;`

本笔是 LR（opcode=0），`_GEN_15=0`，故 `_GEN_16=_GEN_17=0`，`_GEN_19 = ~_GEN_18`。当状态进入 4'h7 且 `io_out_toRob_valid_0=1` 时，`_GEN_18=1`、`_GEN_19=0`，在下一上升沿 `exceptionVec_13` 被赋 0；而 `atom_override_xtval` 的保持条件与 `_GEN_19` 无关，仍为 1，因此 `io_exceptionInfo_valid` 保持 1。第 511–552 行的其他 exceptionVec 位共用同一 `_GEN_19` 门控，具有相同风险；本笔仅 bit13 置位。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | 复位释放后空闲；t=7 上升沿接受 LR sta（src_0=0x20004, robIdx=0x31） | state 0→1，锁存 uop/rs1 | 无异常输出 |
| 响应 | t=11 上升沿 io_dtlb_resp_valid=1、pf_ld=1、gpaddr=0x123456789ABCDEF0、isForVSnonLeafPTE=1 | state 1→2（s_pm）；exceptionVec_13<=1、gpaddr 锁存 | 期望/实测异常位均置 1 |
| 触发写回 | t=13 上升沿进入 s_finish | state=7、out_valid=1、toRob_valid=1、toIntRf_valid=1、atom_override_xtval=1、exceptionVec_13=1 | io_exceptionInfo_valid=1，bit13=1（正确） |
| 首错 | t=15 上升沿离开 state=7 | out_valid=0、state=0；_GEN_19=0 清 exceptionVec_13；atom_override_xtval 仍为 1 | 期望 valid=1 且 bit13=1；实测 valid=1、bit13=0（首个偏差） |
| 结果可见 | t=15–20 保持 | valid=1、bit13=0、robIdx/vaddr/gpaddr/isForVSnonLeaf 仍为本笔值 | 异常向量有效期内已丢失 bit13 |
| redirect | t=21 上升沿 io_redirect_valid=1 | atom_override_xtval<=0 | 下一拍 valid=0（M-REDIRECT-CLEAR 通过） |

采样关系：测试环境在驱动稳定窗口采样沿前输出快照；cycle 5 采样到 valid=1、bit13=1，cycle 6 采样到 valid=1、bit13=0，因此 M-REDIRECT-BITS 的 stable_while_valid 期望 True、实测 False。t=15 的端口值是沿后稳定值，与源码推断一致。

## 7. 设计意图与边界

必须保持的邻近行为：异常路径完成写回后、redirect 到达前，exceptionInfo.valid 及其全部 bits 应保持本笔异常事务的值；redirect 上升沿后的下一拍只清 valid，不应把有效期间的值提前清掉。本 CASE 只验证异常事务完成后不同拍 redirect 的 exceptionInfo 行为；redirect 在途取消 FSM/写回的范围仍为 FC-REDIRECT open 项，不在本例判定。同用例第二笔 align_nonlr 因 redirect 与写回同拍、valid 仅 1 拍，未暴露该保持期清零问题；redirect 后正常事务按预期完成。

## 8. 故障传播与影响

已实测影响：在本配置下，异常事务写回后 exceptionInfo.valid 保持为 1 的 3 个采样拍（cycle 6–8）中，exceptionVec_13 均为 0；任何在 valid=1 期间采样 exceptionInfo 的 ROB/异常汇聚消费者会丢失本笔 loadPageFault(13)，从而可能漏报页错误或把异常原因归错。未验证范围：其他异常位（如 5/7/15/21/23）在写回后是否同样被清仅由同一 RTL 门控推断，未逐位实测；消费者侧最终后果未在本层验证。

## 9. 根因分析

根因不变量被破坏：`io_exceptionInfo_valid` 由 `atom_override_xtval` 保持，但 exceptionVec 寄存器只在 `_GEN_19=1` 时保持；对非 AMOCAS 操作，state=7 写回时 `_GEN_18=1` 使 `_GEN_19=0`，于是在离开写回状态时清掉全部 exceptionVec 位，而 valid 继续为 1。已用同轮波形实测排除仅由测试/监视器导致的可能：顶层端口在 t=15 后确实显示 valid=1、exceptionVec_13=0，且此前 t=13 为 1。源码第 524–525、400、399、266、555、908 行给出该行为的门控解释，属于源码推断与波形实测一致。相邻控制（同用例第二笔 redirect 与写回同拍、redirect 后正常事务）未出现异常，支持问题局限于异常向量保持路径。因 FC-REDIRECT 依据为 open 且无独立资料确认稳定期条款，当前根因分类保持 unconfirmed。

## 10. 修复建议

候选修法（未应用、未复验）：让 exceptionVec_* 的保持条件不再依赖写回状态的 `_GEN_19`，或在 exceptionInfo.valid 保持期间保留异常向量；即 `exceptionVec_13` 等位在 `_GEN_19=0` 时仍保持原值，只有 redirect 或下一次合法事务加载时才更新。改后本例应观察到 t=15 后 bit13 仍为 1，直到 t=21 redirect 下一拍 valid=0。必须保持的相邻行为：新事务的异常位仍按本事务 TLB/dcache 响应正确更新（例如 align_nonlr 的 bit6 与 tlb_pf_lr 的 bit13），redirect 仍只清 valid，不破坏写回时序。若设计意图是写回后即清除异常向量，则必须同时清 valid 或由独立合同说明消费者只在首个 valid 拍采样；当前验证规格 S-REDIRECT-EXINFO 与接口消费者语义不支持该替代解释。推翻建议的观察：若独立规格明确 exceptionInfo 仅在 valid 首拍有效且允许后续拍变化，则本例判据需按合同重审。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| tlb_pf_lr 异常写回后保持（t=15–20） | valid=1、exceptionVec_13=0（原 1 被清） | valid=1、exceptionVec_13=1 保持到 redirect | 未复验 |
| align_nonlr redirect 与写回同拍 | valid 单拍、bit6=1，M-REDIRECT-BITS 通过 | 仍保持 bit6=1 且下一拍 valid=0 | 未复验 |
| redirect 后正常 LR 事务 | 完成 1 次 toRob/1 次 toIntRf，无残留异常 | 仍正常完成且无异常 | 未复验 |

## 12. 结论

本例在真实 DUT 当前构建上稳定暴露顶层端口与推断预期的偏差：exceptionInfo.valid 为高期间异常向量被清零；比较器期望与波形实测一致，RTL 门控给出明确机制。保留原始 FAIL，不修改断言或预期。由于资料模式 derive 且 FC-REDIRECT basis=open，缺少独立规格确认稳定期条款，报告分类保持 unconfirmed；下一步需要用户提供 AtomicsUnit 独立规格或 ROB/异常汇聚接口合同以确认该要求。关闭条件：独立要求确认后，修复异常向量保持逻辑并在当前构建复跑 `tests/test_batch2_reset_redirect.py::test_scenario_redirect_exinfo`，M-REDIRECT-BITS 通过且相邻控制不退化；当前未修复、未复验。

## 13. 参考信息

- 运行：results/20261226T073149Z-f0b80a79，全量选择 true，seed 249614；构建 ID 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7。
- 精确 nodeid：tests/test_batch2_reset_redirect.py::test_scenario_redirect_exinfo（call FAIL，M-REDIRECT-SET=PASS、M-REDIRECT-CLEAR=PASS、M-REDIRECT-BITS=FAIL）。
- 推断需求：FC-REDIRECT（docs/spec/design/AtomicsUnit.md 第 278–287 行，basis=open）；场景 S-REDIRECT-EXINFO（docs/spec/verification/AtomicsUnit.md 第 313–321 行）。
- 受验 RTL：AtomicsUnit/AtomicsUnit.sv 第 266、396–400、511–525、555、908–924 行。
- 原始波形：results/20261226T073149Z-f0b80a79/waveforms/main/dut-13.fst；观察窗口 [7,23)，游标 t=15，信号为 clock、io_in_valid/ready、io_dtlb_resp_valid/pf_ld、io_redirect_valid、io_exceptionInfo_valid/bits、io_out_toRob_valid、io_out_toIntRf_valid、state、out_valid、atom_override_xtval、exceptionVec_13、rs1、gpaddr。

- 交付波形：[查看波形](/wave/?meta=ut_project/docs/bugs/open/BUG-001-CASE-002-%E5%85%A8%E9%87%8F%E5%A4%8D%E8%B7%91%E5%BC%82%E5%B8%B8%E5%86%99%E5%9B%9E%E5%90%8EexceptionInfo%E6%9C%89%E6%95%88%E6%9C%9F%E9%97%B4%E5%BC%82%E5%B8%B8%E4%BD%8D%E8%A2%AB%E6%B8%85%E9%9B%B6/waveform-BUG-001-CASE-002-%E5%85%A8%E9%87%8F%E5%A4%8D%E8%B7%91%E5%BC%82%E5%B8%B8%E5%86%99%E5%9B%9E%E5%90%8EexceptionInfo%E6%9C%89%E6%95%88%E6%9C%9F%E9%97%B4%E5%BC%82%E5%B8%B8%E4%BD%8D%E8%A2%AB%E6%B8%85%E9%9B%B6.fst.json)（原轮已采集，未核对采样） · [波形原文件](waveform-BUG-001-CASE-002-%E5%85%A8%E9%87%8F%E5%A4%8D%E8%B7%91%E5%BC%82%E5%B8%B8%E5%86%99%E5%9B%9E%E5%90%8EexceptionInfo%E6%9C%89%E6%95%88%E6%9C%9F%E9%97%B4%E5%BC%82%E5%B8%B8%E4%BD%8D%E8%A2%AB%E6%B8%85%E9%9B%B6.fst)
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T073149Z-f0b80a79`；`tests/test_batch2_reset_redirect.py::test_scenario_redirect_exinfo`；[原运行的本例日志](original.log)。
