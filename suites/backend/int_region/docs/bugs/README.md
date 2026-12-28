# 问题汇总

同一问题保留稳定 ID；当前状态由 open/closed 目录决定。

<!-- ucv:bugs:start -->

由 `ucv docs --write` 生成；目录表示当前处理状态，版本结论见各记录。

当前工程基线：`public-9b0eeb0a5`。未复验项不继承历史通过结论。

## 未解决（14）

| ID | 问题 | 类型 | 本基线结论 | 关闭原因 |
|---|---|---|---|---|
| [DATAPATH-CONTRACT-GAPS](open/DATAPATH-CONTRACT-GAPS.md) | DataPath 42/42 通过但独立微架构/复位合同与 6 个静态候选未确认 | verification | 未解决 | — |
| [EXUBLOCK-COVERAGE-CONTRACT](open/EXUBLOCK-COVERAGE-CONTRACT.md) | ExuBlock 36 个功能用例通过，但原生覆盖零点和独立合同缺口阻止交付闭环 | verification | 未解决 | — |
| [IQ-ALU-BKU-VSET-OG0-CANCEL](open/IQ-ALU-BKU-VSET-OG0-CANCEL.md) | IssueQueueAluBkuVset 在 OG0 cancel 有效时仍由匹配 0-latency Iq wakeup 发射 uop | investigation | 未解决 | — |
| [IQ-ALU-DIV-BRH-NJMP-OG0-CANCEL](open/IQ-ALU-DIV-BRH-NJMP-OG0-CANCEL.md) | IssueQueueAluDivBrhNjmp 在匹配 0-latency Iq wakeup 与 OG0 cancel 同拍时仍发射 uop | investigation | 未解决 | — |
| [IQ-ALU-DIV-BRH-NJMP-VALID-COUNT](open/IQ-ALU-DIV-BRH-NJMP-VALID-COUNT.md) | IssueQueueAluDivBrhNjmp 连续发射四项后 validCntDeqVec_0 仍为 1 | investigation | 未解决 | — |
| [IQ-ALU-I2F-BRH-NJMP-OG0-CANCEL](open/IQ-ALU-I2F-BRH-NJMP-OG0-CANCEL.md) | IssueQueueAluI2fBrhNjmp 六个导出 og0Cancel lane 均未抑制 complex 池同拍 IQ wakeup 发射 | investigation | 未解决 | — |
| [IQ-ALU-MUL-BUSY-TABLE-GATING](open/IQ-ALU-MUL-BUSY-TABLE-GATING.md) | IssueQueueAluMul 在 busyTableWrite=2 时仍允许第二条 MUL 条目发射 | investigation | 未解决 | — |
| [IQ-ALU-MUL-RESPONSE-FAIL-NO-RETRY](open/IQ-ALU-MUL-RESPONSE-FAIL-NO-RETRY.md) | IssueQueueAluMul 在 failed 响应后没有按独立生命周期模型重发同一 UID | investigation | 未解决 | — |
| [IQ-ALU-MUL-WAKEUP-CANCEL](open/IQ-ALU-MUL-WAKEUP-CANCEL.md) | IssueQueueAluMul 在匹配 0-latency Iq wakeup 与 OG0 cancel 同拍时仍发射 uop | investigation | 未解决 | — |
| [IQ-STA-MOU-1-FLUSH-READY](open/IQ-STA-MOU-1-FLUSH-READY.md) | IssueQueueStaMou_1 在 flush 有效拍仍以 ready 接受同拍 enqueue | investigation | 未解决 | — |
| [IQ-STA-MOU-1-OG0-CANCEL](open/IQ-STA-MOU-1-OG0-CANCEL.md) | IssueQueueStaMou_1 在 OG0 cancel 与匹配 0-latency IQ wakeup 同拍时仍发射条目 | investigation | 未解决 | — |
| [REGION-NATIVE-COVERAGE-CONTRACTS](open/REGION-NATIVE-COVERAGE-CONTRACTS.md) | Region 原生覆盖与 RegionIO/非法 vtype 合同缺口阻止硬件验收 | verification | 未解决 | — |
| [REGION-VSETIVLI-VTYPE-VALID](open/REGION-VSETIVLI-VTYPE-VALID.md) | Region 对合法 vsetivli 输出正确 vtype 字段但不置 io_vtype_valid | rtl | 未解决 | — |
| [VSET-KEEP-OLD-VTYPE](open/VSET-KEEP-OLD-VTYPE.md) | VSETVL 保持 e16,m1 时旧类型按 e8,m1 参与比较，导致 vill=1、VL=0 | rtl | 未解决 | — |

## 已关闭（0）

暂无登记条目。

<!-- ucv:bugs:end -->
