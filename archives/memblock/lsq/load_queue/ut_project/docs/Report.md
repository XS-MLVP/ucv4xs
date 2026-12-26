
# LoadQueue 单元验证报告

<!-- toffee-ut-summary:start -->

## ToffeeUT 验证结果

**交付状态：INCOMPLETE**

- 本轮运行：[results/20261226T113518Z-27c75d56](../results/20261226T113518Z-27c75d56)
- 全量选择：true；请求种子：751385
- 工作区说明：[README.md](../../README.md)
- 机器摘要：[delivery-summary.json](delivery-summary.json)

用例按 pytest 精确节点 ID 统计。功能候选的筛选标签不证明已实现或已检查。退出码为 0、覆盖点命中或流程完成都不代表 DUT 硬件验收通过。

| 用例范围 | 总数 | 原始结果 |
|---|---:|---|
| 全部用例 | 64 | PASS: 64 |
| 功能候选 | 59 | PASS: 59 |
| 设施自检 | 5 | PASS: 5 |

### FG / FC / CK 验证进度

FG：6；FC：9；CK：9 （UNCERTAIN: 9）。

**已比较：41 / 41 个计划项（100.00%）** · PASS: 41。每个矩阵项只计一次，失败项仍计入。

| FG | FC | CK | 检查内容 | 已比较 / 计划 | 结果 | Toffee 覆盖 | 失败 CASE |
|---|---|---|---|---:|---|---|---|
| FG-LQ-CTRL | FC-CLOCK-RESET | CK-CLOCK-RESET | 按已确认复位初态、生效沿、优先级与在途取消终态合同核对；不得把清空现象或随机初态当作正确性依据，无复位 perf 寄存器不用于功能判据 | 2 / 2 | UNCERTAIN | [loadqueue.clock&#95;reset / reset&#95;scenario](../results/20261226T113518Z-27c75d56/coverage.html) | — |
| FG-LQ-CTRL | FC-PROTOCOL-DOMAIN | CK-PROTOCOL-DOMAIN | 合同确认前不建立 PASS 判据、不计入已验证；确认后以独立接口合同/消费者协议比较合法域与可观察结果，禁止用默认补零或端口现状缩小要求 | — | UNCERTAIN | — | — |
| FG-LQ-CTRL | FC-REDIR | CK-REDIR | 按已确认终态/恢复合同比较受影响事务是否被取消、旧身份是否零次出现、新事务是否独立完成且字段正确；未确认前仅保留 open 缺口，不以“输出变空”作正确性依据 | — | UNCERTAIN | — | — |
| FG-LQ-CTRL | FC-TOP-GLUE | CK-TOP-GLUE | 按顶层组合独立预期（各子块独立账本合并 + 顶层分发/连线规则）逐笔核对每个公开事务仅产生一次正确效果，检查共享 ldin 仅在真实条件送 Uncache、full/wake 连线效应可观察等价；不以内部信号或 perf 计数替代功能判据 | 3 / 3 | UNCERTAIN | [loadqueue.top&#95;concurrent / concurrent&#95;blocks](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.top&#95;glue&#95;signals / ldin0&#95;cause0](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.top&#95;glue&#95;signals / ldin0&#95;valid](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.top&#95;glue&#95;signals / ldin1&#95;cause0](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.top&#95;glue&#95;signals / ldin1&#95;valid](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.top&#95;glue&#95;signals / ldin2&#95;cause0](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.top&#95;glue&#95;signals / ldin2&#95;valid](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.top&#95;glue&#95;signals / uncache&#95;req&#95;ready](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.top&#95;glue&#95;signals / uncache&#95;req&#95;valid](../results/20261226T113518Z-27c75d56/coverage.html) | — |
| FG-LQ-RAR | FC-RAR | CK-RAR | 以独立记录/查询/释放历史模型逐请求身份预测 ready 与 nuke 结论及记录可重用状态，比较误命中/误释放为禁止副作用；记录条件与编码未确认部分保持待合同 | 6 / 6 | UNCERTAIN | [loadqueue.rar&#95;query / query&#95;batch](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.rar&#95;query / query&#95;lane](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.rar&#95;query / query&#95;response](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.rar&#95;query / wrap&#95;state](../results/20261226T113518Z-27c75d56/coverage.html) | — |
| FG-LQ-RAW | FC-RAW | CK-RAW | 用独立地址/字节范围/年龄/SQ 就绪模型预测查询决策、rollback 与 mdpTrain 身份；重点比较无关联/未就绪/已退休 store 不得误报以及 rollback/mdpTrain 身份一致；比较时序允许窗口待合同确认 | 5 / 5 | UNCERTAIN | [loadqueue.raw&#95;query / mdptrain&#95;observed](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.raw&#95;query / query&#95;decision](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.raw&#95;query / query&#95;lane](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.raw&#95;query / rollback&#95;observed](../results/20261226T113518Z-27c75d56/coverage.html) | — |
| FG-LQ-REPLAY | FC-REPLAY | CK-REPLAY | 以独立 replay 生命周期账本按身份预测分配槽、选择顺序、payload 字段、背压保持、反馈后释放与模式标志；核对未反馈前不重复释放、背压下不丢失或不替换在途身份；hint/wakeup 非法值不得影响结果 | 8 / 8 | UNCERTAIN | [loadqueue.replay&#95;lifecycle / alloc&#95;batch](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.replay&#95;lifecycle / backpressure&#95;cycles](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.replay&#95;lifecycle / event](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.replay&#95;lifecycle / hint&#95;effect](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.replay&#95;lifecycle / output&#95;lane](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.replay&#95;lifecycle / release&#95;guard](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.replay&#95;lifecycle / replay&#95;allocate](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.replay&#95;lifecycle / special&#95;mode](../results/20261226T113518Z-27c75d56/coverage.html) | — |
| FG-LQ-UNCACHE | FC-UNCACHE | CK-UNCACHE | 以独立事务账本按 robIdx/id 关联逐笔比较请求字段、响应数据/错误保持与 bypass 身份，明确检查不得串单、不得重复响应、异常/rollback 仅适用条件产生；id 映射未获独立合同前该部分保持未决 | 10 / 10 | UNCERTAIN | [loadqueue.uncache / bypass&#95;lane](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.uncache / bypass&#95;match](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.uncache / capacity&#95;level](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.uncache / event](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.uncache / resp&#95;error&#95;bits](../results/20261226T113518Z-27c75d56/coverage.html) | — |
| FG-LQ-VLQ | FC-VLQ-ALLOC | CK-VLQ-ALLOC | 以独立接受的输入账本（身份→lqIdx/numLsElem 与接受顺序）预测连续完成前缀顺序、lqDeqPtr 位置与禁止的幽灵/重复完成，按事务身份逐笔比较；不得读取 DUT 内部状态作为 expected；指针回绕映射待合同补全前只比较可独立推导部分 | 7 / 7 | UNCERTAIN | [loadqueue.vlq&#95;alloc / deq&#95;outcome](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.vlq&#95;alloc / enq&#95;batch](../results/20261226T113518Z-27c75d56/coverage.html), [loadqueue.vlq&#95;alloc / lqidx&#95;relation](../results/20261226T113518Z-27c75d56/coverage.html) | — |

<details><summary>CK-CLOCK-RESET · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-CR-RESET-IDLE | M-CR-RESET-IDLE-NEW | 空闲复位释放后新身份事务独立正确完成 | planned | [C3](#case-3): PASS, [C47](#case-47): PASS |
| S-CR-RESET-IDLE-STATE | M-CR-RESET-IDLE-STATE | 复位后精确初态与生效沿 | gap: OBS-RESET-STATE：复位后精确初态与生效沿未确认，需独立复位/时钟合同 | — |
| S-CR-RESET-INFLIGHT | M-CR-RESET-INFLIGHT-NEW | 在途复位释放后新身份事务独立完成且旧身份有限窗口零次出现 | planned | [C4](#case-4): PASS, [C48](#case-48): PASS |
| S-CR-RESET-INFLIGHT-GAP | M-CR-RESET-INFLIGHT-TERM | 在途事务复位终态（取消或保留） | gap: OBS-RESET-STATE：在途事务复位终态（取消/保留）无独立合同 | — |
| S-CR-RESET-INFLIGHT-GAP | M-CR-RESET-ASYNCH | 混合同步/异步复位块与无复位寄存器初态 | gap: 混合异步复位块与无复位寄存器初态未确认，清空现象不构成正确性依据 | — |
| S-CR-PRIORITY | M-CR-PRIORITY | reset 与 redirect 同拍/相邻拍优先级 | gap: OBS-RESET-STATE：reset 与 redirect 的优先级未确认 | — |

</details>

<details><summary>CK-PROTOCOL-DOMAIN · —</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-PDOMAIN-CAPACITY | M-PDOMAIN-CAPACITY | 缺失容量/ready 端口对应的合法生产者域与承接 | gap: FC-PROTOCOL-DOMAIN open：OBS-CAPACITY-READY 缺失端口合法域名与承接层未确认 | — |
| S-PDOMAIN-ENQ-DOMAIN | M-PDOMAIN-ENQ-DOMAIN | numLsElem/lqIdx 回绕合法生产者域 | gap: FC-PROTOCOL-DOMAIN open：OBS-ENQ-NUM-LSELEM/OBS-LQIDX-WRAP 合法生产者域未确认 | — |
| S-PDOMAIN-ENQ-DOMAIN | M-PDOMAIN-UNEXPORTED | 未导出异常位/uncache id/复位初态观察范围 | gap: OBS-EXCEPTION-VEC/OBS-UNCACHE-ID/OBS-RESET-STATE 未导出观察范围无独立合同 | — |
| S-PDOMAIN-ENQ-DOMAIN | M-PDOMAIN-PERF | perf 统计不属于功能必验项 | na: OBS-PERF-STAT 仅统计诊断，不属于功能必验项，由上层性能统计承接 | — |

</details>

<details><summary>CK-REDIR · —</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-REDIR-INFLIGHT | M-REDIR-CANCEL | 在途事务被 redirect 取消且终态符合合同 | gap: FC-REDIR open：redirect 生效沿与在途事务终态未确认，需独立复位/取消合同 | — |
| S-REDIR-RECOVER-NEW | M-REDIR-RECOVER-NEW | 多拍恢复后新身份事务独立完成不继承旧状态 | gap: 多拍恢复拍数与终止状态未确认，旧/新身份隔离无独立判据 | — |
| S-REDIR-STALE-SUPPRESS | M-REDIR-NO-STALE | 取消边界后旧身份在有限窗口内零次输出 | gap: 旧输出抑制规则与观察窗口未确认，不得以输出变空作为正确性依据 | — |

</details>

<details><summary>CK-TOP-GLUE · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-TOP-SHARED-LDIN | M-TOP-LDIN-DIST | 共享 ldin 按条件分发且不重复建立义务 | planned | [C18](#case-18): PASS, [C58](#case-58): PASS |
| S-TOP-SHARED-LDIN | M-TOP-LDIN-FILTER | 仅 valid&amp;rep&#95;info&#95;cause&#95;0 进入 uncache 请求路径 | planned | [C18](#case-18): PASS, [C58](#case-58): PASS |
| S-TOP-CONCURRENT | M-TOP-CONCURRENT-NO-DUP | 并发子块事务无重复/丢失/跨块串单 | planned | [C17](#case-17): PASS |
| S-TOP-FULL-WAKE-EQUIV | M-TOP-FULL-WAKE-EQUIV | RAR/RAW full→Replay 与 Uncache wake→Replay 内部连线等价性 | gap: RAR/RAW full→Replay 与 Uncache wake→Replay 内部连线等价性质无独立合同，需顶层组合合同 | — |
| S-TOP-CONCURRENT | M-TOP-PERF-NOT-ORACLE | io&#95;perf 统计仅诊断不作功能判据 | na: io&#95;perf&#95;0..26&#95;value 仅统计诊断，不承担功能判据（OBS-PERF-STAT），由上层性能统计承接 | — |
| S-TOP-REDIR-CROSS | M-TOP-REDIR-CROSS | 跨块取消后无残留且新事务独立完成 | gap: FC-REDIR/FC-CLOCK-RESET 取消/复位合同未确认，跨块取消残留无独立判据 | — |

</details>

<details><summary>CK-RAR · PASS: 6</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RAR-RECORD-QUERY-HIT | M-RAR-HIT-NUKE | 命中活动记录时 resp&#95;valid=1 且 resp&#95;bits&#95;nuke=1 | planned | [C2](#case-2): PASS, [C50](#case-50): PASS |
| S-RAR-RECORD-QUERY-HIT | M-RAR-MISS-NONUKE | 无关/无记录查询不误报 nuke（resp&#95;bits&#95;nuke=0） | planned | [C1](#case-1): PASS, [C28](#case-28): PASS, [C40](#case-40): PASS, [C50](#case-50): PASS |
| S-RAR-RELEASE-RECLAIM | M-RAR-RELEASED-NOHIT | 合法 release 后旧身份不再命中 | planned | [C6](#case-6): PASS, [C51](#case-51): PASS |
| S-RAR-RELEASE-RECLAIM | M-RAR-KEEP-UNRELEASED | 释放某一记录不影响其他活动记录 | planned | [C6](#case-6): PASS, [C51](#case-51): PASS |
| S-RAR-RELEASE-WINDOW | M-RAR-RELEASE-WINDOW | release/ldWbPtr 合法生产窗口与回收时机 | gap: RAR release/ldWbPtr 合法生产窗口与回写时机未确认，需独立 RAR 合同 | — |
| S-RAR-MULTIQUERY | M-RAR-3WAY-ISOLATION | 同拍 3 路查询各自响应独立且不串路 | planned | [C5](#case-5): PASS, [C28](#case-28): PASS, [C49](#case-49): PASS |
| S-RAR-WRAP96 | M-RAR-WRAP-NO-STALE | 跨 96 项回绕后已释放身份不被误命中 | planned | [C7](#case-7): PASS |
| S-RAR-WRAP-MAP | M-RAR-WRAP-MAP | 96 项槽位/flag 回绕映射 | gap: OBS-LQIDX-WRAP：96 项槽位/flag 回绕映射无独立合同，需独立接口合同确认 | — |

</details>

<details><summary>CK-RAW · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RAW-CONFLICT-ROLLBACK | M-RAW-CONFLICT-ROLLBACK | 地址/字节重叠且资格满足时产生身份一致的 io&#95;nuke&#95;rollback&#95;&#42; | planned | [C8](#case-8): PASS, [C29](#case-29): PASS, [C52](#case-52): PASS |
| S-RAW-CONFLICT-ROLLBACK | M-RAW-CONFLICT-MDPTRAIN | 适用冲突产生可观察 io&#95;mdpTrain&#95;valid 且身份一致 | planned | [C8](#case-8): PASS, [C29](#case-29): PASS, [C52](#case-52): PASS |
| S-RAW-NONCONFLICT | M-RAW-NOCONFLICT-NOROLLBACK | 无冲突/无关/已退休 store 不误报 rollback 或 mdpTrain | planned | [C9](#case-9): PASS, [C53](#case-53): PASS |
| S-RAW-UNREADY | M-RAW-UNREADY-NOFALSE | 未就绪地址不误报 rollback 或 mdpTrain | planned | [C10](#case-10): PASS |
| S-RAW-WRAP56 | M-RAW-WRAP-CONSISTENT | 跨 56 项回绕后冲突判定与 rollback 身份一致 | planned | [C11](#case-11): PASS |
| S-RAW-WRAP-MAP | M-RAW-WRAP-MAP | 56 项槽位/flag 回绕映射 | gap: OBS-LQIDX-WRAP：56 项槽位/flag 回绕映射无独立合同，需独立接口合同确认 | — |

</details>

<details><summary>CK-REPLAY · PASS: 8</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-REPLAY-ALLOC-EMIT | M-REPLAY-ALLOC-INDEX | 合法分配得到与独立账本一致的 lrqAllocIndex/credit 状态 | planned | [C12](#case-12): PASS, [C30](#case-30): PASS, [C54](#case-54): PASS |
| S-REPLAY-ALLOC-EMIT | M-REPLAY-OUTPUT-IDENTITY | replay 握手拍 payload 身份与账本一致 | planned | [C12](#case-12): PASS, [C30](#case-30): PASS, [C42](#case-42): PASS, [C54](#case-54): PASS |
| S-REPLAY-ALLOC-EMIT | M-REPLAY-ALLOCATE-SPECIAL | io&#95;replayAllocate 与 io&#95;specialMode 仅在适用条件置位 | planned | [C12](#case-12): PASS |
| S-REPLAY-BACKPRESSURE | M-REPLAY-BACKPRESSURE-HOLD | 背压期间 valid/身份保持且释放后恰好一次握手 | planned | [C13](#case-13): PASS, [C55](#case-55): PASS |
| S-REPLAY-FEEDBACK-RELEASE | M-REPLAY-RELEASE-ONCE | 合法反馈后该项恰好释放一次且可复用 | planned | [C14](#case-14): PASS, [C30](#case-30): PASS, [C42](#case-42): PASS, [C56](#case-56): PASS |
| S-REPLAY-FEEDBACK-RELEASE | M-REPLAY-NO-EARLY-RELEASE | 未收到合法反馈前不重复释放或错误完成 | planned | [C14](#case-14): PASS, [C56](#case-56): PASS |
| S-REPLAY-FEEDBACK-ENCODE | M-REPLAY-FEEDBACK-ENCODE | cause/need&#95;rep/credit returned 合法反馈编码 | gap: cause/need&#95;rep/credit returned 的合法反馈编码未确认，需独立 Replay 合同 | — |
| S-REPLAY-HINT-WAKEUP | M-REPLAY-HINT-EFFECT | 相关 hint/wakeup 按账本影响选择且无关项不变 | planned | [C15](#case-15): PASS, [C57](#case-57): PASS |
| S-REPLAY-HINT-ILLEGAL-GUARD | M-REPLAY-HINT-ILLEGAL-GUARD | hint/wakeup 生产者合法域与无效值处置 | gap: hint/wakeup 生产者合法域与无效值处置未确认，不能构造非法探针当作反例 | — |
| S-REPLAY-WRAP36 | M-REPLAY-WRAP-CONSERVE | 跨 36 项回绕无重复分配/释放 | planned | [C16](#case-16): PASS |
| S-REPLAY-BANK-MAP | M-REPLAY-BANK-MAP | 3 bank×12 槽位/年龄选择映射与 specialMode 边界 | gap: 3 bank×12 槽位/年龄选择映射与 specialMode 边界未确认，需独立 Replay 合同 | — |

</details>

<details><summary>CK-UNCACHE · PASS: 10</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-UNCACHE-REQ-RESP | M-UNCACHE-REQ-FIELDS | io&#95;uncache&#95;req&#95;&#42; 握手字段与独立请求账本一致 | planned | [C23](#case-23): PASS, [C31](#case-31): PASS, [C43](#case-43): PASS, [C62](#case-62): PASS |
| S-UNCACHE-REQ-RESP | M-UNCACHE-RESP-MATCH | idResp/resp 按 id 匹配正确事务且数据/错误不串单 | planned | [C23](#case-23): PASS, [C62](#case-62): PASS |
| S-UNCACHE-REQ-RESP | M-UNCACHE-MMIOBUSY | io&#95;rob&#95;mmioBusy 电平在占用/释放边界反映正确状态 | planned | [C23](#case-23): PASS |
| S-UNCACHE-ID-MAP | M-UNCACHE-ID-MAP | req id/mid/sid/resp id 关联映射 | gap: OBS-UNCACHE-ID：req id/mid/sid/resp id 映射无独立合同，需总线协议合同 | — |
| S-UNCACHE-ERROR | M-UNCACHE-ERROR-HOLD | error/nderr 随原身份保持且不串单 | planned | [C21](#case-21): PASS, [C43](#case-43): PASS, [C60](#case-60): PASS |
| S-UNCACHE-ERROR | M-UNCACHE-EXCEPTION | io&#95;exceptionInfo&#95;&#42; 仅在适用条件产生且身份一致 | planned | [C21](#case-21): PASS, [C60](#case-60): PASS |
| S-UNCACHE-ERROR | M-UNCACHE-NACK-ROLLBACK | io&#95;nack&#95;rollback&#95;0&#95;&#42; 仅在适用条件产生且身份一致 | planned | [C21](#case-21): PASS |
| S-UNCACHE-EXC-VEC-GAP | M-UNCACHE-EXC-VEC-GAP | 未导出异常位与消费者裁剪边界 | gap: OBS-EXCEPTION-VEC：未导出异常位与消费者裁剪边界未确认，需消费者合同 | — |
| S-UNCACHE-BYPASS | M-UNCACHE-BYPASS-MATCH | 匹配 lqIdx/Replay 类型的 bypass 返回正确 paddr/data/error | planned | [C19](#case-19): PASS, [C31](#case-31): PASS, [C43](#case-43): PASS, [C59](#case-59): PASS |
| S-UNCACHE-BYPASS | M-UNCACHE-BYPASS-ISOLATION | 不匹配或多路同拍时不串单 | planned | [C19](#case-19): PASS, [C59](#case-59): PASS |
| S-UNCACHE-CAPACITY16 | M-UNCACHE-CAP16-CONSERVE | 接近/达到 16 项时无覆盖且释放后可复用 | planned | [C20](#case-20): PASS |
| S-UNCACHE-CAP-FULL | M-UNCACHE-CAP-FULL | 满/容量不足条件的合法生产者域与公开响应 | gap: OBS-CAPACITY-READY：满/容量不足条件的合法生产者域与公开响应未确认 | — |
| S-UNCACHE-LATE-ORDER | M-UNCACHE-OOO-RESP | 乱序/迟到响应按 id 正确归属 | planned | [C22](#case-22): PASS, [C61](#case-61): PASS |
| S-UNCACHE-LATE-ORDER-GAP | M-UNCACHE-LATE-ORDER-GAP | 外部总线乱序/迟到合法窗口 | gap: 外部总线乱序/迟到合法窗口未确认，需总线协议合同 | — |

</details>

<details><summary>CK-VLQ-ALLOC · PASS: 7</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-VLQ-SINGLE | M-VLQ-SINGLE-COMPLETE | 单笔合法 enq 完成恰好一次且前缀/指针与独立账本一致 | planned | [C26](#case-26): PASS |
| S-VLQ-SINGLE | M-VLQ-SINGLE-NO-GHOST | 未驱动/未接受路在完成与边界窗口内不产生幽灵完成 | planned | [C26](#case-26): PASS |
| S-VLQ-MULTI8 | M-VLQ-MULTI8-ALL | 8 路同拍 enq 全部建立并按 lqIdx 顺序各完成一次 | planned | [C25](#case-25): PASS, [C64](#case-64): PASS |
| S-VLQ-MULTI8 | M-VLQ-MULTI8-SUBSET | 部分 valid 拍中仅有效路被计入，无效路无完成 | planned | [C25](#case-25): PASS, [C64](#case-64): PASS |
| S-VLQ-CONTIG | M-VLQ-CONTIG-STALL | 缺口存在时连续完成前缀不越过缺口 | planned | [C24](#case-24): PASS, [C63](#case-63): PASS |
| S-VLQ-CONTIG | M-VLQ-CONTIG-ADVANCE | 补齐缺口后前缀顺序推进且各身份恰好一次 | planned | [C24](#case-24): PASS, [C63](#case-63): PASS |
| S-VLQ-NUMLSELEM | M-VLQ-NUMLSELEM-MULTI | numLsElem&gt;1 的多元素分配与完成规则 | gap: OBS-ENQ-NUM-LSELEM：numLsElem&gt;1 的多元素分配与完成规则无独立 oracle，需独立接口合同 | — |
| S-VLQ-NUMLSELEM | M-VLQ-NUMLSELEM-BOUND | numLsElem 合法上限/边界值行为 | gap: OBS-ENQ-NUM-LSELEM：numLsElem 合法上限/边界值未确认，不能扩大激励 | — |
| S-VLQ-WRAP120 | M-VLQ-WRAP-CONSERVE | 跨 120 项回绕时身份计数守恒且无重复/幽灵完成 | planned | [C27](#case-27): PASS, [C46](#case-46): PASS |
| S-VLQ-WRAP-MAP | M-VLQ-WRAP-MAP | 119→0 的 flag/value 回绕映射与物理槽区分 | gap: OBS-LQIDX-WRAP：119→0 的 flag/value 回绕映射无独立合同，需独立接口合同确认后再比较 | — |

</details>

### 验证范围与证据缺口

- 依据未确认的需求: FC-VLQ-ALLOC, FC-REDIR, FC-RAR, FC-RAW, FC-REPLAY, FC-UNCACHE, FC-TOP-GLUE, FC-PROTOCOL-DOMAIN, FC-CLOCK-RESET
- 范围排除项: S-VLQ-NUMLSELEM, S-REDIR-INFLIGHT, S-REDIR-RECOVER-NEW, S-REDIR-STALE-SUPPRESS, S-TOP-REDIR-CROSS, S-PDOMAIN-CAPACITY, S-PDOMAIN-ENQ-DOMAIN, S-CR-PRIORITY, S-VLQ-WRAP-MAP, S-RAR-RELEASE-WINDOW, S-RAR-WRAP-MAP, S-RAW-WRAP-MAP, S-REPLAY-FEEDBACK-ENCODE, S-REPLAY-HINT-ILLEGAL-GUARD, S-REPLAY-BANK-MAP, S-UNCACHE-ID-MAP, S-UNCACHE-EXC-VEC-GAP, S-UNCACHE-CAP-FULL, S-UNCACHE-LATE-ORDER-GAP, S-TOP-FULL-WAKE-EQUIV, S-CR-RESET-IDLE-STATE, S-CR-RESET-INFLIGHT-GAP, static:S-AGE-1, static:S-AGE-2, static:S-ARB-1, static:S-DLY-1, static:S-DLY-113-1, static:S-DLY-158-1, static:S-FL-1, static:S-FL-2, static:S-FL-3, static:S-FL-3b, static:S-FA-1, static:S-FA-2, static:S-DN-10-1, static:S-DN-8-1, static:S-TOP-CAUSE0, static:S-RAR-FULL, static:S-RAR-REL, static:S-RAW-1, static:S-REP-1, static:S-UNC-1, static:S-UNC-2, static:S-MASK-1, static:S-PADDR-1, static:S-PADDR1-1, static:S-UE-ACK, static:S-UE-FLUSH, static:S-UE-RESP, static:S-UE-WAKE, static:S-UE-BOTH, static:S-VLQ-DEQ, static:S-VLQ-RST, static:S-VLQ-CMT, static:S-VLQ-REDIR
- 静态检查候选: id: S-AGE-1; source: LoadQueue/AgeDetector&#95;36.sv; status: unconfirmed, id: S-AGE-2; source: LoadQueue/AgeDetector&#95;36.sv; status: unconfirmed, id: S-ARB-1; source: LoadQueue/Arbiter16&#95;LqPtr.sv; status: unconfirmed, id: S-DLY-1; source: LoadQueue/DelayNWithValid.sv; status: unconfirmed, id: S-DLY-113-1; source: LoadQueue/DelayNWithValid&#95;113.sv; status: unconfirmed, id: S-DLY-158-1; source: LoadQueue/DelayNWithValid&#95;158.sv; status: unconfirmed, id: S-FL-1; source: LoadQueue/BitMapFreeList.sv; status: unconfirmed, id: S-FL-2; source: LoadQueue/BitMapFreeList&#95;2.sv; status: unconfirmed, id: S-FL-3; source: LoadQueue/BitMapFreeList&#95;1.sv; status: unconfirmed, id: S-FL-3b; source: LoadQueue/BitMapFreeList&#95;3.sv; status: unconfirmed, id: S-FA-1; source: LoadQueue/FastArbiter&#95;2.sv; status: unconfirmed, id: S-FA-2; source: LoadQueue/FastArbiter&#95;2.sv; status: unconfirmed, id: S-DN-10-1; source: LoadQueue/DelayN&#95;10.sv; status: unconfirmed, id: S-DN-8-1; source: LoadQueue/DelayN&#95;8.sv; status: unconfirmed, id: S-TOP-CAUSE0; source: LoadQueue/LoadQueue.sv; status: unconfirmed, id: S-RAR-FULL; source: LoadQueue/LoadQueueRAR.sv; status: unconfirmed, id: S-RAR-REL; source: LoadQueue/LoadQueueRAR.sv; status: unconfirmed, id: S-RAW-1; source: LoadQueue/LoadQueueRAW.sv; status: unconfirmed, id: S-REP-1; source: LoadQueue/LoadQueueReplay.sv; status: unconfirmed, id: S-UNC-1; source: LoadQueue/LoadQueueUncache.sv; status: unconfirmed, id: S-UNC-2; source: LoadQueue/LoadQueueUncache.sv; status: unconfirmed, id: S-MASK-1; source: LoadQueue/LqMaskModule.sv; status: unconfirmed, id: S-PADDR-1; source: LoadQueue/LqPAddrModule.sv; status: unconfirmed, id: S-PADDR1-1; source: LoadQueue/LqPAddrModule&#95;1.sv; status: unconfirmed, id: S-UE-ACK; source: LoadQueue/UncacheEntry.sv; status: unconfirmed, id: S-UE-FLUSH; source: LoadQueue/UncacheEntry.sv; status: unconfirmed, id: S-UE-RESP; source: LoadQueue/UncacheEntry.sv; status: unconfirmed, id: S-UE-WAKE; source: LoadQueue/UncacheEntry.sv; status: unconfirmed, id: S-UE-BOTH; source: LoadQueue/UncacheEntry.sv; status: unconfirmed, id: S-VLQ-DEQ; source: LoadQueue/VirtualLoadQueue.sv; status: unconfirmed, id: S-VLQ-RST; source: LoadQueue/VirtualLoadQueue.sv; status: unconfirmed, id: S-VLQ-CMT; source: LoadQueue/VirtualLoadQueue.sv; status: unconfirmed, id: S-VLQ-REDIR; source: LoadQueue/VirtualLoadQueue.sv; status: unconfirmed

Toffee 功能覆盖率：100.00%。覆盖检查达标：true。原生覆盖是否必需：true；审阅状态：complete。

| 原生指标 | 采集状态 | 命中 / 总数 | 零命中点 | 原始覆盖率 | 有效覆盖率 | 有依据排除 | 可选缺口 | 目标 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 行覆盖 | collected | 32367 / 32429 | 62 | 99.81% | 99.81% | 2 | 60 | 99% (met) |
| 分支覆盖 | collected | 2156 / 2190 | 34 | 98.45% | 99.95% | 33 | 1 | 99% (met) |
| 翻转覆盖 | collected | 69206 / 71127 | 1921 | 97.30% | 97.79% | 357 | 1564 | 90% (met) |

覆盖率产物：[results/20261226T113518Z-27c75d56/functional-coverage.json](../results/20261226T113518Z-27c75d56/functional-coverage.json)；[results/20261226T113518Z-27c75d56/coverage.html](../results/20261226T113518Z-27c75d56/coverage.html)；[results/20261226T113518Z-27c75d56/native/7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3/coverage.dat](../results/20261226T113518Z-27c75d56/native/7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3/coverage.dat)

### 场景与用例追溯

每行对应一个计划合同。关联项是带场景标签且 call 阶段通过或失败的非自检用例，并不证明 DUT 已原生执行或检查了每个字段。原始用例结果不等于需求结论，同一用例可关联多个场景。

维护中的合同：[设计规格](spec/design/LoadQueue.md)；[验证计划](spec/verification/LoadQueue.md)；[人工审阅](reviews)。

| 场景 | 需求 / 依据 | 来源 | 范围 / 原因 | call 阶段用例 | 原始结果 |
|---|---|---|---|---|---|
| S-CR-PRIORITY | FC-CLOCK-RESET / inferred | [LoadQueue/LoadQueue.sv](../../LoadQueue/LoadQueue.sv) | deferred / OBS-RESET-STATE：reset 与 redirect 优先级未确认 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-CR-RESET-IDLE | FC-CLOCK-RESET / inferred | [LoadQueue/LoadQueue.sv](../../LoadQueue/LoadQueue.sv) | active | [C3](#case-3), [C47](#case-47) | PASS: 2 |
| S-CR-RESET-IDLE-STATE | FC-CLOCK-RESET / inferred | [LoadQueue/LoadQueue.sv](../../LoadQueue/LoadQueue.sv) | deferred / OBS-RESET-STATE：复位后精确初态与生效沿未确认 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-CR-RESET-INFLIGHT | FC-CLOCK-RESET / inferred | [LoadQueue/LoadQueue.sv](../../LoadQueue/LoadQueue.sv) | active | [C4](#case-4), [C48](#case-48) | PASS: 2 |
| S-CR-RESET-INFLIGHT-GAP | FC-CLOCK-RESET / inferred | [LoadQueue/LoadQueue.sv](../../LoadQueue/LoadQueue.sv) | deferred / OBS-RESET-STATE：在途事务复位终态（取消/保留）与混合异步块初态无独立合同 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-PDOMAIN-CAPACITY | FC-PROTOCOL-DOMAIN / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / FC-PROTOCOL-DOMAIN open；缺权威接口合同与消费者确认（OBS-CAPACITY-READY） | 没有记录到匹配的 call 阶段候选用例 | — |
| S-PDOMAIN-ENQ-DOMAIN | FC-PROTOCOL-DOMAIN / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / 合法生产者/观察域未确认；缺独立接口与消费者合同 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-RAR-MULTIQUERY | FC-RAR / inferred | [LoadQueue/LoadQueueRAR.sv](../../LoadQueue/LoadQueueRAR.sv) | active | [C5](#case-5), [C28](#case-28), [C49](#case-49) | PASS: 3 |
| S-RAR-RECORD-QUERY-HIT | FC-RAR / inferred | [LoadQueue/LoadQueueRAR.sv](../../LoadQueue/LoadQueueRAR.sv) | active | [C1](#case-1), [C2](#case-2), [C28](#case-28), [C40](#case-40), [C50](#case-50) | PASS: 5 |
| S-RAR-RELEASE-RECLAIM | FC-RAR / inferred | [LoadQueue/LoadQueueRAR.sv](../../LoadQueue/LoadQueueRAR.sv) | active | [C6](#case-6), [C51](#case-51) | PASS: 2 |
| S-RAR-RELEASE-WINDOW | FC-RAR / inferred | [LoadQueue/LoadQueueRAR.sv](../../LoadQueue/LoadQueueRAR.sv) | deferred / RAR release/ldWbPtr 合法生产窗口与回写时机未确认 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-RAR-WRAP-MAP | FC-RAR / inferred | [LoadQueue/LoadQueueRAR.sv](../../LoadQueue/LoadQueueRAR.sv) | deferred / OBS-LQIDX-WRAP：96 项槽位/flag 回绕映射无独立合同 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-RAR-WRAP96 | FC-RAR / inferred | [LoadQueue/LoadQueueRAR.sv](../../LoadQueue/LoadQueueRAR.sv) | active | [C7](#case-7) | PASS: 1 |
| S-RAW-CONFLICT-ROLLBACK | FC-RAW / inferred | [LoadQueue/LoadQueueRAW.sv](../../LoadQueue/LoadQueueRAW.sv) | active | [C8](#case-8), [C29](#case-29), [C52](#case-52) | PASS: 3 |
| S-RAW-NONCONFLICT | FC-RAW / inferred | [LoadQueue/LoadQueueRAW.sv](../../LoadQueue/LoadQueueRAW.sv) | active | [C9](#case-9), [C53](#case-53) | PASS: 2 |
| S-RAW-UNREADY | FC-RAW / inferred | [LoadQueue/LoadQueueRAW.sv](../../LoadQueue/LoadQueueRAW.sv) | active | [C10](#case-10) | PASS: 1 |
| S-RAW-WRAP-MAP | FC-RAW / inferred | [LoadQueue/LoadQueueRAW.sv](../../LoadQueue/LoadQueueRAW.sv) | deferred / OBS-LQIDX-WRAP：56 项槽位/flag 回绕映射无独立合同 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-RAW-WRAP56 | FC-RAW / inferred | [LoadQueue/LoadQueueRAW.sv](../../LoadQueue/LoadQueueRAW.sv) | active | [C11](#case-11), [C29](#case-29) | PASS: 2 |
| S-REDIR-INFLIGHT | FC-REDIR / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / FC-REDIR 为 open；redirect 生效沿与在途事务终态未确认 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-REDIR-RECOVER-NEW | FC-REDIR / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / 多拍恢复拍数与终止状态未确认 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-REDIR-STALE-SUPPRESS | FC-REDIR / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / 旧输出抑制规则与观察窗口未确认 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-REPLAY-ALLOC-EMIT | FC-REPLAY / inferred | [LoadQueue/LoadQueueReplay.sv](../../LoadQueue/LoadQueueReplay.sv) | active | [C12](#case-12), [C30](#case-30), [C42](#case-42), [C54](#case-54) | PASS: 4 |
| S-REPLAY-BACKPRESSURE | FC-REPLAY / inferred | [LoadQueue/LoadQueueReplay.sv](../../LoadQueue/LoadQueueReplay.sv) | active | [C13](#case-13), [C55](#case-55) | PASS: 2 |
| S-REPLAY-BANK-MAP | FC-REPLAY / inferred | [LoadQueue/LoadQueueReplay.sv](../../LoadQueue/LoadQueueReplay.sv) | deferred / 3 bank×12 槽位/年龄选择映射与 specialMode 边界未确认 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-REPLAY-FEEDBACK-ENCODE | FC-REPLAY / inferred | [LoadQueue/LoadQueueReplay.sv](../../LoadQueue/LoadQueueReplay.sv) | deferred / cause/need&#95;rep/credit returned 的合法反馈编码未确认 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-REPLAY-FEEDBACK-RELEASE | FC-REPLAY / inferred | [LoadQueue/LoadQueueReplay.sv](../../LoadQueue/LoadQueueReplay.sv) | active | [C14](#case-14), [C30](#case-30), [C42](#case-42), [C56](#case-56) | PASS: 4 |
| S-REPLAY-HINT-ILLEGAL-GUARD | FC-REPLAY / inferred | [LoadQueue/LoadQueueReplay.sv](../../LoadQueue/LoadQueueReplay.sv) | deferred / hint/wakeup 生产者合法域与无效值处置未确认 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-REPLAY-HINT-WAKEUP | FC-REPLAY / inferred | [LoadQueue/LoadQueueReplay.sv](../../LoadQueue/LoadQueueReplay.sv) | active | [C15](#case-15), [C57](#case-57) | PASS: 2 |
| S-REPLAY-WRAP36 | FC-REPLAY / inferred | [LoadQueue/LoadQueueReplay.sv](../../LoadQueue/LoadQueueReplay.sv) | active | [C16](#case-16) | PASS: 1 |
| S-TOP-CONCURRENT | FC-TOP-GLUE / inferred | [LoadQueue/LoadQueue.sv](../../LoadQueue/LoadQueue.sv) | active | [C17](#case-17) | PASS: 1 |
| S-TOP-FULL-WAKE-EQUIV | FC-TOP-GLUE / inferred | [LoadQueue/LoadQueue.sv](../../LoadQueue/LoadQueue.sv) | deferred / RAR/RAW full→Replay 与 Uncache wake→Replay 内部连线等价性质无独立合同 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-TOP-REDIR-CROSS | FC-TOP-GLUE / inferred | [LoadQueue/LoadQueue.sv](../../LoadQueue/LoadQueue.sv) | deferred / FC-REDIR/FC-CLOCK-RESET 复位/取消合同未确认，跨块取消残留无独立判据 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-TOP-SHARED-LDIN | FC-TOP-GLUE / inferred | [LoadQueue/LoadQueue.sv](../../LoadQueue/LoadQueue.sv) | active | [C18](#case-18), [C58](#case-58) | PASS: 2 |
| S-UNCACHE-BYPASS | FC-UNCACHE / inferred | [LoadQueue/LoadQueueUncache.sv](../../LoadQueue/LoadQueueUncache.sv) | active | [C19](#case-19), [C31](#case-31), [C43](#case-43), [C59](#case-59) | PASS: 4 |
| S-UNCACHE-CAP-FULL | FC-UNCACHE / inferred | [LoadQueue/LoadQueueUncache.sv](../../LoadQueue/LoadQueueUncache.sv) | deferred / OBS-CAPACITY-READY：满/容量不足条件的合法生产者域与公开响应未确认 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-UNCACHE-CAPACITY16 | FC-UNCACHE / inferred | [LoadQueue/LoadQueueUncache.sv](../../LoadQueue/LoadQueueUncache.sv) | active | [C20](#case-20) | PASS: 1 |
| S-UNCACHE-ERROR | FC-UNCACHE / inferred | [LoadQueue/LoadQueueUncache.sv](../../LoadQueue/LoadQueueUncache.sv) | active | [C21](#case-21), [C43](#case-43), [C60](#case-60) | PASS: 3 |
| S-UNCACHE-EXC-VEC-GAP | FC-UNCACHE / inferred | [LoadQueue/LoadQueueUncache.sv](../../LoadQueue/LoadQueueUncache.sv) | deferred / OBS-EXCEPTION-VEC：未导出异常位与消费者裁剪边界未确认 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-UNCACHE-ID-MAP | FC-UNCACHE / inferred | [LoadQueue/LoadQueueUncache.sv](../../LoadQueue/LoadQueueUncache.sv) | deferred / OBS-UNCACHE-ID：req id/mid/sid/resp id 映射无独立合同 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-UNCACHE-LATE-ORDER | FC-UNCACHE / inferred | [LoadQueue/LoadQueueUncache.sv](../../LoadQueue/LoadQueueUncache.sv) | active | [C22](#case-22), [C61](#case-61) | PASS: 2 |
| S-UNCACHE-LATE-ORDER-GAP | FC-UNCACHE / inferred | [LoadQueue/LoadQueueUncache.sv](../../LoadQueue/LoadQueueUncache.sv) | deferred / 外部总线乱序/迟到合法窗口未确认 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-UNCACHE-REQ-RESP | FC-UNCACHE / inferred | [LoadQueue/LoadQueueUncache.sv](../../LoadQueue/LoadQueueUncache.sv) | active | [C23](#case-23), [C31](#case-31), [C43](#case-43), [C62](#case-62) | PASS: 4 |
| S-VLQ-CONTIG | FC-VLQ-ALLOC / inferred | [LoadQueue/VirtualLoadQueue.sv](../../LoadQueue/VirtualLoadQueue.sv) | active | [C24](#case-24), [C63](#case-63) | PASS: 2 |
| S-VLQ-MULTI8 | FC-VLQ-ALLOC / inferred | [LoadQueue/VirtualLoadQueue.sv](../../LoadQueue/VirtualLoadQueue.sv) | active | [C25](#case-25), [C64](#case-64) | PASS: 2 |
| S-VLQ-NUMLSELEM | FC-VLQ-ALLOC / inferred | [LoadQueue/VirtualLoadQueue.sv](../../LoadQueue/VirtualLoadQueue.sv) | deferred / OBS-ENQ-NUM-LSELEM 未确认：缺独立接口合同说明 numLsElem 编码、上限与完成粒度 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-VLQ-SINGLE | FC-VLQ-ALLOC / inferred | [LoadQueue/VirtualLoadQueue.sv](../../LoadQueue/VirtualLoadQueue.sv) | active | [C26](#case-26) | PASS: 1 |
| S-VLQ-WRAP-MAP | FC-VLQ-ALLOC / inferred | [LoadQueue/VirtualLoadQueue.sv](../../LoadQueue/VirtualLoadQueue.sv) | deferred / OBS-LQIDX-WRAP：119→0 的 flag/value 回绕映射无独立合同 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-VLQ-WRAP120 | FC-VLQ-ALLOC / inferred | [LoadQueue/VirtualLoadQueue.sv](../../LoadQueue/VirtualLoadQueue.sv) | active | [C27](#case-27), [C46](#case-46) | PASS: 2 |

### Bug 与逐例问题记录

失败用例数：0；本轮问题记录数：0。

### 逐例运行详情

按精确 nodeid 在 [cases.json](../results/20261226T113518Z-27c75d56/cases.json) 中查看完整阶段字段、采集文本和截断计数。场景标签引用上方计划合同。本轮回执不证明实现状态、判据独立性、激励已接受或逐 UID 义务已完成。采集消息不会被解析为比较、完成状态或有效种子证据。波形链接也不证明波形已分析或文件仍可用。

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api</summary>

- 设施自检：false；角色：api；场景标签：S-RAR-RECORD-QUERY-HIT
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-0.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-0.fst)；DUT：class: DUTLoadQueue; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.372791982954368 | not recorded |
| call | passed | 1.4753616589587182 | not recorded |
| teardown | passed | 0.5746122570708394 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;batch1&#95;scenarios.py::test&#95;rar&#95;query&#95;hit&#95;nuke</summary>

- 设施自检：false；角色：—；场景标签：S-RAR-RECORD-QUERY-HIT
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-4; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-4.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-4.fst)；DUT：class: DUTLoadQueue; instance: main/dut-4; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29196686507202685 | not recorded |
| call | passed | 0.03937407210469246 | not recorded |
| teardown | passed | 0.522786654997617 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;batch1&#95;scenarios.py::test&#95;s&#95;cr&#95;reset&#95;idle</summary>

- 设施自检：false；角色：—；场景标签：S-CR-RESET-IDLE
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-1.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-1.fst)；DUT：class: DUTLoadQueue; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2896116548217833 | not recorded |
| call | passed | 0.05032028700225055 | not recorded |
| teardown | passed | 0.533602830953896 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;batch1&#95;scenarios.py::test&#95;s&#95;cr&#95;reset&#95;inflight</summary>

- 设施自检：false；角色：—；场景标签：S-CR-RESET-INFLIGHT
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-2.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-2.fst)；DUT：class: DUTLoadQueue; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2916108211502433 | not recorded |
| call | passed | 0.15716862212866545 | not recorded |
| teardown | passed | 0.5280131020117551 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;batch1&#95;scenarios.py::test&#95;s&#95;rar&#95;multiquery</summary>

- 设施自检：false；角色：—；场景标签：S-RAR-MULTIQUERY
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-3; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-3.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-3.fst)；DUT：class: DUTLoadQueue; instance: main/dut-3; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2913688567932695 | not recorded |
| call | passed | 0.03744068602100015 | not recorded |
| teardown | passed | 0.5453864990267903 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;batch1&#95;scenarios.py::test&#95;s&#95;rar&#95;release&#95;reclaim</summary>

- 设施自检：false；角色：—；场景标签：S-RAR-RELEASE-RECLAIM
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-5.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-5.fst)；DUT：class: DUTLoadQueue; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29060752410441637 | not recorded |
| call | passed | 0.07323463587090373 | not recorded |
| teardown | passed | 0.5309532929677516 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;batch1&#95;scenarios.py::test&#95;s&#95;rar&#95;wrap96</summary>

- 设施自检：false；角色：—；场景标签：S-RAR-WRAP96
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-6.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-6.fst)；DUT：class: DUTLoadQueue; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2897753771394491 | not recorded |
| call | passed | 0.5637988320086151 | not recorded |
| teardown | passed | 0.5270885969512165 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;batch1&#95;scenarios.py::test&#95;s&#95;raw&#95;conflict&#95;rollback</summary>

- 设施自检：false；角色：—；场景标签：S-RAW-CONFLICT-ROLLBACK
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-7.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-7.fst)；DUT：class: DUTLoadQueue; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2925510839559138 | not recorded |
| call | passed | 0.04333616211079061 | not recorded |
| teardown | passed | 0.5512554489541799 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;batch1&#95;scenarios.py::test&#95;s&#95;raw&#95;nonconflict</summary>

- 设施自检：false；角色：—；场景标签：S-RAW-NONCONFLICT
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-8.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-8.fst)；DUT：class: DUTLoadQueue; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3382161711342633 | not recorded |
| call | passed | 0.1037242989987135 | not recorded |
| teardown | passed | 0.5284166079945862 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;batch1&#95;scenarios.py::test&#95;s&#95;raw&#95;unready</summary>

- 设施自检：false；角色：—；场景标签：S-RAW-UNREADY
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-9.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-9.fst)；DUT：class: DUTLoadQueue; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2890536501072347 | not recorded |
| call | passed | 0.04806202696636319 | not recorded |
| teardown | passed | 0.5279234091285616 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;batch1&#95;scenarios.py::test&#95;s&#95;raw&#95;wrap56</summary>

- 设施自检：false；角色：—；场景标签：S-RAW-WRAP56
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-10.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-10.fst)；DUT：class: DUTLoadQueue; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2898661862127483 | not recorded |
| call | passed | 0.21865007793530822 | not recorded |
| teardown | passed | 0.5349908520001918 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;replay&#95;alloc&#95;emit</summary>

- 设施自检：false；角色：—；场景标签：S-REPLAY-ALLOC-EMIT
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-11.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-11.fst)；DUT：class: DUTLoadQueue; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29152518999762833 | not recorded |
| call | passed | 5.104181820061058 | not recorded |
| teardown | passed | 0.5378965521231294 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;replay&#95;backpressure</summary>

- 设施自检：false；角色：—；场景标签：S-REPLAY-BACKPRESSURE
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-12.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-12.fst)；DUT：class: DUTLoadQueue; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2930913541931659 | not recorded |
| call | passed | 0.05678029591217637 | not recorded |
| teardown | passed | 0.5946051920764148 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;replay&#95;feedback&#95;release</summary>

- 设施自检：false；角色：—；场景标签：S-REPLAY-FEEDBACK-RELEASE
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-13.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-13.fst)；DUT：class: DUTLoadQueue; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29005162697285414 | not recorded |
| call | passed | 0.09072340396232903 | not recorded |
| teardown | passed | 0.5292471051216125 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;replay&#95;hint&#95;wakeup</summary>

- 设施自检：false；角色：—；场景标签：S-REPLAY-HINT-WAKEUP
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-14.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-14.fst)；DUT：class: DUTLoadQueue; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2898743408732116 | not recorded |
| call | passed | 0.0751595578622073 | not recorded |
| teardown | passed | 0.5324390318710357 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;replay&#95;wrap36</summary>

- 设施自检：false；角色：—；场景标签：S-REPLAY-WRAP36
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-15.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-15.fst)；DUT：class: DUTLoadQueue; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.28968524280935526 | not recorded |
| call | passed | 0.33699610084295273 | not recorded |
| teardown | passed | 6.892746697179973 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;top&#95;concurrent</summary>

- 设施自检：false；角色：—；场景标签：S-TOP-CONCURRENT
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-20.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-20.fst)；DUT：class: DUTLoadQueue; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.28927500708959997 | not recorded |
| call | passed | 0.10130855487659574 | not recorded |
| teardown | passed | 0.5366163880098611 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;top&#95;shared&#95;ldin</summary>

- 设施自检：false；角色：—；场景标签：S-TOP-SHARED-LDIN
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-19.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-19.fst)；DUT：class: DUTLoadQueue; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29169541085138917 | not recorded |
| call | passed | 0.09551611007191241 | not recorded |
| teardown | passed | 0.5282578449696302 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;uncache&#95;bypass</summary>

- 设施自检：false；角色：—；场景标签：S-UNCACHE-BYPASS
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-16.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-16.fst)；DUT：class: DUTLoadQueue; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2927270350046456 | not recorded |
| call | passed | 0.08142368914559484 | not recorded |
| teardown | passed | 0.5426379749551415 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;uncache&#95;capacity16</summary>

- 设施自检：false；角色：—；场景标签：S-UNCACHE-CAPACITY16
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-17.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-17.fst)；DUT：class: DUTLoadQueue; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29343747184611857 | not recorded |
| call | passed | 0.5966751740779728 | not recorded |
| teardown | passed | 0.5602861470542848 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;uncache&#95;error</summary>

- 设施自检：false；角色：—；场景标签：S-UNCACHE-ERROR
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-18.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-18.fst)；DUT：class: DUTLoadQueue; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2912118479143828 | not recorded |
| call | passed | 0.20106343901716173 | not recorded |
| teardown | passed | 0.5316313039511442 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;uncache&#95;late&#95;order</summary>

- 设施自检：false；角色：—；场景标签：S-UNCACHE-LATE-ORDER
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-26.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-26.fst)；DUT：class: DUTLoadQueue; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2915900400839746 | not recorded |
| call | passed | 0.14703711192123592 | not recorded |
| teardown | passed | 0.5418500110972673 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;uncache&#95;req&#95;resp</summary>

- 设施自检：false；角色：—；场景标签：S-UNCACHE-REQ-RESP
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-25.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-25.fst)；DUT：class: DUTLoadQueue; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2922727030236274 | not recorded |
| call | passed | 0.19570904783904552 | not recorded |
| teardown | passed | 0.5368874908890575 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;vlq&#95;contig</summary>

- 设施自检：false；角色：—；场景标签：S-VLQ-CONTIG
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-23.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-23.fst)；DUT：class: DUTLoadQueue; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.293865259969607 | not recorded |
| call | passed | 0.08235117699950933 | not recorded |
| teardown | passed | 0.596706610172987 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;vlq&#95;multi8</summary>

- 设施自检：false；角色：—；场景标签：S-VLQ-MULTI8
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-22.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-22.fst)；DUT：class: DUTLoadQueue; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.30877569899894297 | not recorded |
| call | passed | 0.3074213119689375 | not recorded |
| teardown | passed | 0.6916068070568144 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;vlq&#95;single</summary>

- 设施自检：false；角色：—；场景标签：S-VLQ-SINGLE
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-21.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-21.fst)；DUT：class: DUTLoadQueue; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.30061864107847214 | not recorded |
| call | passed | 0.050484905019402504 | not recorded |
| teardown | passed | 0.6225216719321907 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;batch2&#95;scenarios.py::test&#95;s&#95;vlq&#95;wrap120</summary>

- 设施自检：false；角色：—；场景标签：S-VLQ-WRAP120
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-24.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-24.fst)；DUT：class: DUTLoadQueue; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2920938099268824 | not recorded |
| call | passed | 0.5097595797851682 | not recorded |
| teardown | passed | 0.5347291207872331 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;coverage&#95;sweeps.py::test&#95;rar&#95;lane&#95;entry&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-RAR-MULTIQUERY, S-RAR-RECORD-QUERY-HIT
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-27.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-27.fst)；DUT：class: DUTLoadQueue; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2923930638935417 | not recorded |
| call | passed | 1.3047903990373015 | not recorded |
| teardown | passed | 0.6642737230286002 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;coverage&#95;sweeps.py::test&#95;raw&#95;lane&#95;entry&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-RAW-CONFLICT-ROLLBACK, S-RAW-WRAP56
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-28.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-28.fst)；DUT：class: DUTLoadQueue; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2907716049812734 | not recorded |
| call | passed | 0.9792081362102181 | not recorded |
| teardown | passed | 0.5403013098984957 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;coverage&#95;sweeps.py::test&#95;replay&#95;lane&#95;entry&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-REPLAY-ALLOC-EMIT, S-REPLAY-FEEDBACK-RELEASE
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-29.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-29.fst)；DUT：class: DUTLoadQueue; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2928098861593753 | not recorded |
| call | passed | 9.435148851014674 | not recorded |
| teardown | passed | 0.5642688029911369 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;coverage&#95;sweeps.py::test&#95;uncache&#95;multilane&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-UNCACHE-BYPASS, S-UNCACHE-REQ-RESP
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-31.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-31.fst)；DUT：class: DUTLoadQueue; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2907380471006036 | not recorded |
| call | passed | 0.08270302810706198 | not recorded |
| teardown | passed | 7.433444330934435 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;coverage&#95;sweeps.py::test&#95;uncache&#95;redirect&#95;state&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：—
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-32.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-32.fst)；DUT：class: DUTLoadQueue; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2971725829411298 | not recorded |
| call | passed | 0.46337942592799664 | not recorded |
| teardown | passed | 0.5374254160560668 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;coverage&#95;sweeps.py::test&#95;vlq&#95;replay&#95;redirect&#95;idle&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：—
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-30.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-30.fst)；DUT：class: DUTLoadQueue; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29416861408390105 | not recorded |
| call | passed | 0.02817631303332746 | not recorded |
| teardown | passed | 0.548000096110627 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;binding&#95;direction&#95;and&#95;ownership&#95;controls</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-36; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.34730999707244337 | not recorded |
| call | passed | 0.009947306010872126 | not recorded |
| teardown | passed | 0.6746601569466293 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;completion&#95;ledger&#95;and&#95;coverage&#95;local&#95;controls</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-34; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2775874179787934 | not recorded |
| call | passed | 0.0016242337878793478 | not recorded |
| teardown | passed | 0.5264063579961658 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;sampling&#95;comparison&#95;timing&#95;and&#95;completion</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-33; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2923049950040877 | not recorded |
| call | passed | 0.08601955906488001 | not recorded |
| teardown | passed | 0.5878572820220143 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;width&#95;controlled&#95;restored&#95;bit&#95;counterexample</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-35; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2993447999469936 | not recorded |
| call | passed | 0.0009844291489571333 | not recorded |
| teardown | passed | 0.5426875199191272 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;public&#95;transaction&#95;api&#95;admission&#95;controls</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-37; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3211547799874097 | not recorded |
| call | passed | 0.035041388124227524 | not recorded |
| teardown | passed | 0.7485154150053859 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;payload&#95;toggle&#95;sweeps.py::test&#95;all&#95;input&#95;ports&#95;toggle&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：—
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-38; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-38.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-38.fst)；DUT：class: DUTLoadQueue; instance: main/dut-38; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3596379468217492 | not recorded |
| call | passed | 0.2905781001318246 | not recorded |
| teardown | passed | 0.6223354830872267 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;payload&#95;toggle&#95;sweeps.py::test&#95;rar&#95;full&#95;toggle&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-RAR-RECORD-QUERY-HIT
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-45; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-45.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-45.fst)；DUT：class: DUTLoadQueue; instance: main/dut-45; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29286279110237956 | not recorded |
| call | passed | 1.5325999548658729 | not recorded |
| teardown | passed | 0.5370229969266802 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;payload&#95;toggle&#95;sweeps.py::test&#95;raw&#95;payload&#95;toggle&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：—
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-44; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-44.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-44.fst)；DUT：class: DUTLoadQueue; instance: main/dut-44; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29936490883119404 | not recorded |
| call | passed | 0.538597390986979 | not recorded |
| teardown | passed | 0.534455040935427 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;payload&#95;toggle&#95;sweeps.py::test&#95;replay&#95;payload&#95;toggle&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-REPLAY-ALLOC-EMIT, S-REPLAY-FEEDBACK-RELEASE
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-40; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-40.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-40.fst)；DUT：class: DUTLoadQueue; instance: main/dut-40; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.295915924012661 | not recorded |
| call | passed | 0.790810425998643 | not recorded |
| teardown | passed | 0.5889076369348913 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;payload&#95;toggle&#95;sweeps.py::test&#95;uncache&#95;payload&#95;toggle&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-UNCACHE-BYPASS, S-UNCACHE-ERROR, S-UNCACHE-REQ-RESP
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-39; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-39.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-39.fst)；DUT：class: DUTLoadQueue; instance: main/dut-39; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3178799010347575 | not recorded |
| call | passed | 2.6979023369494826 | not recorded |
| teardown | passed | 0.533746229019016 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;payload&#95;toggle&#95;sweeps.py::test&#95;uncache&#95;state1&#95;flush&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：—
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-41; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-41.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-41.fst)；DUT：class: DUTLoadQueue; instance: main/dut-41; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3263212670572102 | not recorded |
| call | passed | 0.1254235680680722 | not recorded |
| teardown | passed | 0.6188815450295806 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;payload&#95;toggle&#95;sweeps.py::test&#95;vlq&#95;inflight&#95;redirect&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：—
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-43; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-43.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-43.fst)；DUT：class: DUTLoadQueue; instance: main/dut-43; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.35025235498324037 | not recorded |
| call | passed | 0.30007056589238346 | not recorded |
| teardown | passed | 0.5846974551677704 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;payload&#95;toggle&#95;sweeps.py::test&#95;vlq&#95;payload&#95;toggle&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-VLQ-WRAP120
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-42; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-42.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-42.fst)；DUT：class: DUTLoadQueue; instance: main/dut-42; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2926169359125197 | not recorded |
| call | passed | 0.820850231917575 | not recorded |
| teardown | passed | 0.6513510840013623 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;cr&#95;reset&#95;idle</summary>

- 设施自检：false；角色：random；场景标签：S-CR-RESET-IDLE
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-61; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-61.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-61.fst)；DUT：class: DUTLoadQueue; instance: main/dut-61; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.32552955695427954 | not recorded |
| call | passed | 0.04867910989560187 | not recorded |
| teardown | passed | 0.643681749003008 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：56/56；采集时截断：false）：seed=751385<br>cr&#95;reset&#95;idle hold=3 settle=1 fresh&#95;rob=253<br>

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;cr&#95;reset&#95;inflight</summary>

- 设施自检：false；角色：random；场景标签：S-CR-RESET-INFLIGHT
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-62; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-62.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-62.fst)；DUT：class: DUTLoadQueue; instance: main/dut-62; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3639282709918916 | not recorded |
| call | passed | 0.09323557699099183 | not recorded |
| teardown | passed | 0.5347924469970167 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：56/56；采集时截断：false）：seed=751385<br>cr&#95;reset&#95;inflight variant=1 hold=4 settle=4<br>

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;rar&#95;multiquery</summary>

- 设施自检：false；角色：random；场景标签：S-RAR-MULTIQUERY
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-49; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-49.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-49.fst)；DUT：class: DUTLoadQueue; instance: main/dut-49; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29490042198449373 | not recorded |
| call | passed | 0.036434822948649526 | not recorded |
| teardown | passed | 0.6040445400867611 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：87/87；采集时截断：false）：seed=751385<br>rar&#95;multiquery rec&#95;p=0x31e80 rec&#95;rob=17 hit&#95;lane=1 miss&#95;lane=0 rand&#95;lane=2<br>

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;rar&#95;record&#95;query&#95;hit</summary>

- 设施自检：false；角色：random；场景标签：S-RAR-RECORD-QUERY-HIT
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-48; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-48.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-48.fst)；DUT：class: DUTLoadQueue; instance: main/dut-48; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.30155009403824806 | not recorded |
| call | passed | 0.06817692797631025 | not recorded |
| teardown | passed | 0.5560485671740025 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：101/101；采集时截断：false）：seed=751385<br>rar&#95;hit rec&#95;p=0x31e80 rec&#95;rob=17 rec&#95;lq=16 hit&#95;lane=1 q&#95;rob=12 miss&#95;mode=age miss&#95;lane=0<br>

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;rar&#95;release&#95;reclaim</summary>

- 设施自检：false；角色：random；场景标签：S-RAR-RELEASE-RECLAIM
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-50; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-50.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-50.fst)；DUT：class: DUTLoadQueue; instance: main/dut-50; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2926160821225494 | not recorded |
| call | passed | 0.08467592694796622 | not recorded |
| teardown | passed | 0.57110814191401 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：84/84；采集时截断：false）：seed=751385<br>rar&#95;release n=4 wb&#95;advance=1 release&#95;indices=&#91;0, 1, 2, 3&#93; query&#95;lanes=3<br>

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;raw&#95;conflict&#95;rollback</summary>

- 设施自检：false；角色：random；场景标签：S-RAW-CONFLICT-ROLLBACK
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-51; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-51.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-51.fst)；DUT：class: DUTLoadQueue; instance: main/dut-51; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29669386707246304 | not recorded |
| call | passed | 0.04699907684698701 | not recorded |
| teardown | passed | 0.5871413389686495 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：212/212；采集时截断：false）：seed=751385<br>raw&#95;conflict paddr=0x1735800 qmask=0xf000 smask=0xf000 rec&#95;rob=124 store&#95;rob=34 record={&&#35;x27;ftq&#95;flag&&#35;x27;: 0, &&#35;x27;ftq&#95;value&&#35;x27;: 7, &&#35;x27;ftq&#95;offset&&#35;x27;: 9, &&#35;x27;isRVC&&#35;x27;: 0, &&#35;x27;rob&#95;flag&&#35;x27;: 0, &&#35;x27;rob&#95;value&&#35;x27;: 124, &&#35;x27;rob&#95;isFormer&&#35;x27;: 0}<br>

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;raw&#95;nonconflict</summary>

- 设施自检：false；角色：random；场景标签：S-RAW-NONCONFLICT
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-52; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-52.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-52.fst)；DUT：class: DUTLoadQueue; instance: main/dut-52; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3234459040686488 | not recorded |
| call | passed | 0.04335523396730423 | not recorded |
| teardown | passed | 0.5766615769825876 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：138/138；采集时截断：false）：seed=751385<br>raw&#95;nonconflict control=disjoint&#95;mask paddr=0x20e740 store&#95;paddr=0x20e740 qmask=0x000f smask=0x00f0 rec&#95;rob=185 store&#95;rob=126<br>

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;replay&#95;alloc&#95;emit</summary>

- 设施自检：false；角色：random；场景标签：S-REPLAY-ALLOC-EMIT
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-53; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-53.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-53.fst)；DUT：class: DUTLoadQueue; instance: main/dut-53; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3243149039335549 | not recorded |
| call | passed | 0.05916859791614115 | not recorded |
| teardown | passed | 0.5348762238863856 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：88/88；采集时截断：false）：seed=751385<br>replay&#95;alloc lqs=&#91;46, 4, 83&#93; robs=&#91;127, 238, 128&#93; vaddrs=&#91;3219, 1944, 2962&#93;<br>

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;replay&#95;backpressure</summary>

- 设施自检：false；角色：random；场景标签：S-REPLAY-BACKPRESSURE
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-54; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-54.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-54.fst)；DUT：class: DUTLoadQueue; instance: main/dut-54; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2929435179103166 | not recorded |
| call | passed | 0.05256855092011392 | not recorded |
| teardown | passed | 0.5410920660942793 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：59/59；采集时截断：false）：seed=751385<br>replay&#95;bp lq=46 rob=8 vaddr=4051 lane=0 held=3<br>

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;replay&#95;feedback&#95;release</summary>

- 设施自检：false；角色：random；场景标签：S-REPLAY-FEEDBACK-RELEASE
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-55; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-55.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-55.fst)；DUT：class: DUTLoadQueue; instance: main/dut-55; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29297215514816344 | not recorded |
| call | passed | 0.10505766305141151 | not recorded |
| teardown | passed | 0.5324381669051945 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：63/63；采集时截断：false）：seed=751385<br>replay&#95;fb n=3 lqs=&#91;4, 83, 64&#93; robs=&#91;238, 128, 206&#93;<br>

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;replay&#95;hint&#95;wakeup</summary>

- 设施自检：false；角色：random；场景标签：S-REPLAY-HINT-WAKEUP
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-56; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-56.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-56.fst)；DUT：class: DUTLoadQueue; instance: main/dut-56; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2927825830411166 | not recorded |
| call | passed | 0.07723990106023848 | not recorded |
| teardown | passed | 0.5861505270004272 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：106/106；采集时截断：false）：seed=751385<br>replay&#95;hint lqs=&#91;46, 4&#93; robs=&#91;166, 127&#93; tlb&#95;id=15 mshr&#95;id=12 unrelated&#95;tlb=6 unrelated&#95;mshr=1<br>

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;top&#95;shared&#95;ldin</summary>

- 设施自检：false；角色：random；场景标签：S-TOP-SHARED-LDIN
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-63; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-63.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-63.fst)；DUT：class: DUTLoadQueue; instance: main/dut-63; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29406952299177647 | not recorded |
| call | passed | 0.1644827900454402 | not recorded |
| teardown | passed | 7.073492528870702 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：185/185；采集时截断：false）：seed=751385<br>top&#95;shared seed=751385<br>top&#95;shared cause0=0 lq=23 rob=8 paddr=0x29b440 vaddr=0x29b47f vlq&#95;rob=255<br>top&#95;shared cause0=1 lq=34 rob=150 paddr=0x230e80 vaddr=0x230eba vlq&#95;rob=183<br>

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;uncache&#95;bypass</summary>

- 设施自检：false；角色：random；场景标签：S-UNCACHE-BYPASS
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-59; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-59.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-59.fst)；DUT：class: DUTLoadQueue; instance: main/dut-59; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29662176105193794 | not recorded |
| call | passed | 0.08795571699738503 | not recorded |
| teardown | passed | 0.5395000090356916 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：223/223；采集时截断：false）：seed=751385<br>uncache&#95;bypass lqs=&#91;46, 4, 83&#93; paddrs=&#91;&&#35;x27;0x1fe7c0&&#35;x27;, &&#35;x27;0x1fe800&&#35;x27;, &&#35;x27;0x1fe840&&#35;x27;&#93; assign={0: 0, 1: None, 2: None} data=&#91;&&#35;x27;0xf04889dd5fa43b46&&#35;x27;, &&#35;x27;0x959baaff865093b5&&#35;x27;, &&#35;x27;0x74443c178b3a2527&&#35;x27;&#93; errors=&#91;(1, 0), (1, 0), (1, 1)&#93;<br>

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;uncache&#95;error</summary>

- 设施自检：false；角色：random；场景标签：S-UNCACHE-ERROR
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-58; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-58.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-58.fst)；DUT：class: DUTLoadQueue; instance: main/dut-58; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2964061328675598 | not recorded |
| call | passed | 0.11216708808206022 | not recorded |
| teardown | passed | 0.5848331970628351 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：137/137；采集时截断：false）：seed=751385<br>uncache&#95;error pairs=&#91;(0, 1), (1, 0)&#93; lqs=&#91;83, 35&#93; paddrs=&#91;3907456, 255680&#93; data=&#91;&&#35;x27;0x86d88096c64269f1&&#35;x27;, &&#35;x27;0x363b72ef3cc7b5d7&&#35;x27;&#93;<br>

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;uncache&#95;late&#95;order</summary>

- 设施自检：false；角色：random；场景标签：S-UNCACHE-LATE-ORDER
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-60; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-60.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-60.fst)；DUT：class: DUTLoadQueue; instance: main/dut-60; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.30146301398053765 | not recorded |
| call | passed | 0.1456290080677718 | not recorded |
| teardown | passed | 0.6134895980358124 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：221/221；采集时截断：false）：seed=751385<br>uncache&#95;late order=&#91;0, 2, 1&#93; sids=&#91;6, 3, 5&#93; delays=&#91;2, 0, 1&#93; paddrs=&#91;&&#35;x27;0x1fe7c0&&#35;x27;, &&#35;x27;0x1fe800&&#35;x27;, &&#35;x27;0x1fe840&&#35;x27;&#93; data=&#91;&&#35;x27;0x27b26d8cd9c27dbb&&#35;x27;, &&#35;x27;0x8c7cc8bffc43882d&&#35;x27;, &&#35;x27;0xd7c52fabf3ef3a4e&&#35;x27;&#93; errors=&#91;(1, 1), (0, 0), (1, 1)&#93;<br>

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;uncache&#95;req&#95;resp</summary>

- 设施自检：false；角色：random；场景标签：S-UNCACHE-REQ-RESP
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-57; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-57.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-57.fst)；DUT：class: DUTLoadQueue; instance: main/dut-57; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29691101098433137 | not recorded |
| call | passed | 0.1497689860407263 | not recorded |
| teardown | passed | 0.5524808601476252 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：296/296；采集时截断：false）：seed=751385<br>uncache&#95;req&#95;resp seed=751385<br>uncache&#95;req&#95;resp trial=0 mmio=1 nc=0 lq=46 rob=8 paddr=0x29b440 req&#95;id=0 sid=3 data=0x83b84fa80e9b18fb error=0 nderr=0 hold=2<br>uncache&#95;req&#95;resp trial=1 mmio=0 nc=1 lq=72 rob=195 paddr=0x3018c0 req&#95;id=1 sid=10 data=0x74443c178b3a2527 error=1 nderr=0 hold=3<br>

</details>

<a id="case-63"></a>

<details><summary>C63 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;vlq&#95;contig</summary>

- 设施自检：false；角色：random；场景标签：S-VLQ-CONTIG
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-47; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-47.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-47.fst)；DUT：class: DUTLoadQueue; instance: main/dut-47; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29604632896371186 | not recorded |
| call | passed | 0.09101361385546625 | not recorded |
| teardown | passed | 6.9394360890146345 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：63/63；采集时截断：false）：seed=751385<br>vlq&#95;contig total=6 gap=1 enq&#95;order=&#91;0, 3, 2, 5, 4&#93;<br>

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;vlq&#95;multi8</summary>

- 设施自检：false；角色：random；场景标签：S-VLQ-MULTI8
- 声明的原生种子：751385；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLoadQueue; instance: main/dut-46; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
- 波形：[results/20261226T113518Z-27c75d56/waveforms/main/dut-46.fst](../results/20261226T113518Z-27c75d56/waveforms/main/dut-46.fst)；DUT：class: DUTLoadQueue; instance: main/dut-46; package: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-12@LoadQueue@toffee-ut@ut@LoadQueue&#95;continue/ut&#95;project/dut/LoadQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29330275813117623 | not recorded |
| call | passed | 0.06315783108584583 | not recorded |
| teardown | passed | 0.5593434700276703 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：97/97；采集时截断：false）：seed=751385<br>vlq&#95;multi8 k=6 lanes=&#91;0, 5, 3, 6, 4, 1&#93; mapping={0: 4, 5: 3, 3: 5, 6: 0, 4: 1, 1: 2}<br>

</details>

### 运行来源与原始产物

- 记录的运行环境：python: /home/piyan/UCAgent-data-api/.venv/bin/python; toffee&#95;module: /home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.5.0; xcomm&#95;version: 2.1.0
- 记录的用例选择：keyword: ; markers: ; targets: tests
- 记录的退出码：0（不是硬件验收结论）
- 源码映射身份：files: 95; sha256: 897d42415aaa648f1ed231f409e673041d23465dba3227c36529a469f72e3631

回执和清单保留源码哈希与构建身份。请求种子或声明种子相同，不能证明不同版本的原生激励完全相同。

- [results/20261226T113518Z-27c75d56/cases.json](../results/20261226T113518Z-27c75d56/cases.json)
- [results/20261226T113518Z-27c75d56/junit.xml](../results/20261226T113518Z-27c75d56/junit.xml)
- [results/20261226T113518Z-27c75d56/manifest.json](../results/20261226T113518Z-27c75d56/manifest.json)
- [results/20261226T113518Z-27c75d56/receipt.json](../results/20261226T113518Z-27c75d56/receipt.json)
- [results/20261226T113518Z-27c75d56/stderr.log](../results/20261226T113518Z-27c75d56/stderr.log)
- [results/20261226T113518Z-27c75d56/stdout.log](../results/20261226T113518Z-27c75d56/stdout.log)

<!-- toffee-ut-summary:end -->
