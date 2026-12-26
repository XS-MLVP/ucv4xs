
# UncacheEntry 单元验证报告

<!-- toffee-ut-summary:start -->

## ToffeeUT 验证结果

**交付状态：INCOMPLETE**

- 本轮运行：[results/20261226T062846Z-f7e54754](../results/20261226T062846Z-f7e54754)
- 全量选择：true；请求种子：319755
- 工作区说明：[README.md](../../README.md)
- 机器摘要：[delivery-summary.json](delivery-summary.json)

用例按 pytest 精确节点 ID 统计。功能候选的筛选标签不证明已实现或已检查。退出码为 0、覆盖点命中或流程完成都不代表 DUT 硬件验收通过。

| 用例范围 | 总数 | 原始结果 |
|---|---:|---|
| 全部用例 | 59 | PASS: 59 |
| 功能候选 | 49 | PASS: 49 |
| 设施自检 | 10 | PASS: 10 |

### FG / FC / CK 验证进度

FG：11；FC：11；CK：11 （UNCERTAIN: 11）。

**已比较：84 / 84 个计划项（100.00%）** · PASS: 84。每个矩阵项只计一次，失败项仍计入。

| FG | FC | CK | 检查内容 | 已比较 / 计划 | 结果 | Toffee 覆盖 | 失败 CASE |
|---|---|---|---|---:|---|---|---|
| FG-ALLOC | FC-ALLOC | CK-ALLOC | 与独立请求历史逐字段比较，确认 allocated/字段载入、flush 优先丢弃 req、writeback/flush 清除；完成义务：保存沿后 1 拍 allocated=1 且字段可见、writeback/flush 后 1 拍 allocated=0，超时未出现即判失败 | 7 / 7 | UNCERTAIN | [UncacheEntry.alloc / allocated&#95;after&#95;save](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.alloc / nc&#95;mmio&#95;select](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.alloc / save&#95;clean](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.alloc / save&#95;type](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.alloc / writeback&#95;clear](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.alloc / save&#95;type&#95;clean](../results/20261226T062846Z-f7e54754/coverage.html) | — |
| FG-EXC | FC-EXC | CK-EXC | 与保存请求和响应错误独立构造的期望逐字段比较，确认 bit5/19 映射、无错误仍 valid、单周期；异常位子集完整性待外部定义；完成义务：writeback 后恰好 1 拍 exception.valid=1，再下一拍撤回，未出现或持续多拍即判失败 | 5 / 5 | UNCERTAIN | [UncacheEntry.exc / exc&#95;bit19](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.exc / exc&#95;bit5](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.exc / exc&#95;error](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.exc / exc&#95;meta](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.exc / exc&#95;pulse](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.exc / exc&#95;error&#95;pulse](../results/20261226T062846Z-f7e54754/coverage.html) | — |
| FG-FLUSH | FC-FLUSH | CK-FLUSH | 按独立 ROB 年龄规则与 RTL 状态/取消规则逐拍比较；取消后无旧事务完成输出且可重用；完成义务：命中取消后下一拍回 idle 且有限窗口内无旧事务 wakeup/Out/exception，未命中/较老 redirect 不改变状态，超时仍产生旧完成输出即判失败 | 8 / 8 | UNCERTAIN | [UncacheEntry.flush / idle&#95;redirect&#95;unchanged](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.flush / no&#95;redirect&#95;complete](../results/20261226T062846Z-f7e54754/coverage.html) | — |
| FG-ID | FC-ID | CK-ID | 仅 mid==0 且无同拍 flush/新 req 时绑定并保持 sid；s&#95;wait 中同拍 writeback 触发 flush 并优先于 slaveAck … (see cases.json) … id；非零 mid 标为端口防御检查并注明父级过滤前提；完成义务：匹配 idResp 后 1 拍 slaveId.valid=1 并保持到释放，非匹配拍不得置位 | 8 / 8 | UNCERTAIN | [UncacheEntry.id&#95;bind / bind&#95;result](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.id&#95;bind / hold](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.id&#95;bind / id&#95;response&#95;kind](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.id&#95;bind / priority&#95;wb](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.id&#95;bind / release](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.id&#95;bind / slave&#95;id&#95;value](../results/20261226T062846Z-f7e54754/coverage.html) | — |
| FG-ISSUE | FC-ISSUE | CK-ISSUE | 按独立年龄规则判断发起时机并逐拍对照 RTL 输出（oracle 规则待外部定义确认）；完成义务：NC 在 req&#95;valid 置位后的下一拍出现 uncache.req.valid，MMIO 在年龄谓词成立的下一拍内出现，超过合法有界窗口未发起即判失败 | 4 / 4 | UNCERTAIN | [UncacheEntry.issue / issue&#95;timing](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.issue / issue&#95;type](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.issue / pending&#95;ptr&#95;delay](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.issue / save&#95;cycle&#95;req&#95;valid](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.issue / issue&#95;type&#95;timing](../results/20261226T062846Z-f7e54754/coverage.html) | — |
| FG-OUT | FC-OUT | CK-OUT | 输出 data/paddr/lqIdx/error 与独立请求及响应历史一致；握手后释放一次；同拍取消下 valid 仍可见，ready=1 时消费与 exception 发生；完成义务：ready=1 后 1 拍内完成握手并释放，背压期间 valid/payload 保持，有限窗口内未握手即判失败 | 14 / 14 | UNCERTAIN | [UncacheEntry.out / mmio&#95;select&#95;state](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.out / other&#95;out&#95;invalid](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.out / out&#95;backpressure](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.out / out&#95;hold](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.out / out&#95;payload&#95;match](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.out / out&#95;release](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.out / out&#95;type](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.out / out&#95;type&#95;bp](../results/20261226T062846Z-f7e54754/coverage.html) | — |
| FG-REQ | FC-REQ | CK-REQ | 与保存请求独立计算 mask、payload 和预期 valid 比较，背压保持且握手沿转移，needFlush 同拍撤销 valid；完成义务：ready=1 后 1 拍内完成握手并转入等待，valid 在背压期间不得消失，有限窗口内未握手即判失败 | 6 / 6 | UNCERTAIN | [UncacheEntry.req / mask&#95;half](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.req / payload&#95;hold](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.req / req&#95;backpressure](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.req / req&#95;handshake](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.req / req&#95;type](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.req / req&#95;type&#95;bp](../results/20261226T062846Z-f7e54754/coverage.html) | — |
| FG-RESET | FC-RESET | CK-RESET | 复位后控制可见输出无旧事务残留（exception.valid 在时钟沿后为 0，无效拍 payload 不比较），新请求与独立历史一致；完成义务：异步复位瞬间 … (see cases.json) … veId.valid/wakeup/Out/uncache.req.valid/mmioSelect 立即无效，复位后新请求在有限窗口内完整完成，未清零即判失败 | 7 / 7 | UNCERTAIN | [UncacheEntry.reset / async&#95;clear](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.reset / exc&#95;clear](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.reset / new&#95;complete](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.reset / no&#95;old&#95;complete](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.reset / reset&#95;context](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.reset / reset&#95;context&#95;clear](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.reset / reset&#95;context&#95;new](../results/20261226T062846Z-f7e54754/coverage.html) | — |
| FG-RESP | FC-RESP | CK-RESP | 与独立响应历史比较 data/error 且只接受一次；取消时确认无 wakeup/Out 完成输出；完成义务：合法响应后 1 拍内进入 wakeup（未取消）或回 idle（取消），重复响应不得改写已接受数据，有限窗口内无完成输出即判失败 | 11 / 11 | UNCERTAIN | [UncacheEntry.resp / data&#95;captured](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.resp / duplicate&#95;data&#95;masked](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.resp / duplicate&#95;error&#95;masked](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.resp / enter&#95;wakeup](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.resp / response&#95;error](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.resp / response&#95;error&#95;wakeup](../results/20261226T062846Z-f7e54754/coverage.html) | — |
| FG-REUSE | FC-REUSE | CK-REUSE | 每轮与独立历史一致且无旧有效状态泄漏；禁用输入不改变占用/输出有效，无效拍 payload 不比较；完成义务：每轮在有限窗口内完成并结清，空闲拍 allocated 与各 valid 恒为 0，出现旧状态泄漏即判失败 | 7 / 7 | UNCERTAIN | [UncacheEntry.reuse / after&#95;reset&#95;complete](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.reuse / clear&#95;error&#95;state](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.reuse / idle&#95;quiet](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.reuse / round&#95;transition](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.reuse / round&#95;type](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.reuse / start&#95;state&#95;clean](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.reuse / unrelated&#95;ready](../results/20261226T062846Z-f7e54754/coverage.html) | — |
| FG-WAKE | FC-WAKE | CK-WAKE | 仅对应类型 wakeup 有效且 LQ 指针匹配保存请求；wakeup valid 受 needFlushReg 门控，同拍 redirect 保留当拍 wak … (see cases.json) … 法流程进入 s&#95;wakeup 时 needFlushReg=0）；完成义务：进入 s&#95;wakeup 的当拍输出一拍 wakeup，下一拍不得重复，未出现即判失败 | 7 / 7 | UNCERTAIN | [UncacheEntry.wake / wake&#95;lqidx&#95;match](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.wake / wake&#95;pulse](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.wake / wake&#95;type](../results/20261226T062846Z-f7e54754/coverage.html), [UncacheEntry.wake / wake&#95;type&#95;lqidx](../results/20261226T062846Z-f7e54754/coverage.html) | — |

<details><summary>CK-ALLOC · PASS: 7</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ALLOC-MMIO | M-ALLOC-MMIO-SAVE | 保存沿后一拍 allocated=1 且 MMIO 字段可从输出端口观察 | planned | [C3](#case-3): PASS, [C44](#case-44): PASS |
| S-ALLOC-MMIO | M-ALLOC-MMIO-CLEAR | 新请求使 nderr/derr/slaveId.valid 保持 0 | planned | [C3](#case-3): PASS, [C44](#case-44): PASS |
| S-ALLOC-NC | M-ALLOC-NC-SAVE | 保存沿后一拍 allocated=1 且 NC 字段可从输出端口观察 | planned | [C1](#case-1): PASS, [C45](#case-45): PASS |
| S-ALLOC-NC | M-ALLOC-NC-NOSELECT | NC 请求保存后 mmioSelect=0 | planned | [C1](#case-1): PASS, [C45](#case-45): PASS |
| S-ALLOC-WB-CLEAR | M-ALLOC-WB-CLEAR | 消费握手 writeback 后一拍 allocated 与 slaveId.valid 清 0 | planned | [C4](#case-4): PASS, [C46](#case-46): PASS |
| S-ALLOC-FLUSH-REQ | M-ALLOC-FLUSH-REQ | 同拍命中 flush 丢弃新 req 且不载入字段 | planned | [C2](#case-2): PASS |
| S-ALLOC-FLUSH-REQ | M-ALLOC-FLUSH-CLEAR | 同拍命中 flush 清除旧占用并下一拍回 idle | planned | [C2](#case-2): PASS |

</details>

<details><summary>CK-EXC · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-EXC-REPORT | M-EXC-PULSE | 真实 writeback 后一拍 exception.valid=1 且再下一拍撤回 | planned | [C5](#case-5): PASS, [C47](#case-47): PASS |
| S-EXC-REPORT | M-EXC-META | exception 元信息字段匹配原请求 | planned | [C5](#case-5): PASS, [C47](#case-47): PASS |
| S-EXC-REPORT | M-EXC-BIT5 | exceptionVec&#95;5 等于响应 nderr | planned | [C5](#case-5): PASS, [C47](#case-47): PASS |
| S-EXC-REPORT | M-EXC-BIT19 | exceptionVec&#95;19 等于响应 error/derr | planned | [C5](#case-5): PASS, [C47](#case-47): PASS |
| S-EXC-REPORT | M-EXC-NOERROR | 无错误消费仍产生一拍 exception.valid 且错误位为 0 | planned | [C5](#case-5): PASS, [C47](#case-47): PASS |
| S-EXC-SUBSET | M-EXC-SUBSET | 父级 selectByFu(LduCfg) 所需异常位子集完整性 | gap: 缺少 FuConfig.LduCfg/ExceptionNO 定义，无法确认 10 位子集完整覆盖父级选位 | — |

</details>

<details><summary>CK-FLUSH · PASS: 8</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FLUSH-NO-REDIRECT | M-FLUSH-NOREDIR | redirect.valid=0 时各阶段不产生取消并正常完成 | planned | [C8](#case-8): PASS, [C49](#case-49): PASS |
| S-FLUSH-IDLE-NOREQ | M-FLUSH-IDLE | req&#95;valid=0 时 redirect.valid=1 不改变占用状态或输出 | planned | [C6](#case-6): PASS, [C48](#case-48): PASS |
| S-FLUSH-HIT-CANCEL | M-FLUSH-HIT-CANCEL | 命中 redirect 在 s&#95;idle/s&#95;req/s&#95;resp/s&#95;wakeup/s&#95;wait 取消并回 idle | planned | [C2](#case-2): PASS, [C15](#case-15): PASS, [C20](#case-20): PASS, [C25](#case-25): PASS, [C31](#case-31): PASS |
| S-FLUSH-HIT-CANCEL | M-FLUSH-HIT-REQ-VALID | s&#95;req 同拍 needFlush 组合撤销 uncache.req.valid | planned | [C20](#case-20): PASS |
| S-FLUSH-HIT-CANCEL | M-FLUSH-HIT-REG | s&#95;resp 等待期间先登记 needFlushReg 后到达响应仍取消 | planned | [C25](#case-25): PASS |
| S-FLUSH-HIT-CANCEL | M-FLUSH-HIT-WAKE-VISIBLE | s&#95;wakeup 同拍 needFlush 不屏蔽当拍 wakeup 但下一拍回 idle | planned | [C31](#case-31): PASS |
| S-FLUSH-HIT-CANCEL | M-FLUSH-HIT-WAIT | s&#95;wait 同拍 needFlush 与 ready 组合的消费/异常可见性 | planned | [C15](#case-15): PASS |
| S-FLUSH-MISS-OLDER | M-FLUSH-MISS-OLDER | 不命中或较老 redirect 不改变状态与输出 | planned | [C7](#case-7): PASS |

</details>

<details><summary>CK-ID · PASS: 8</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ID-BIND | M-ID-BIND-MID0 | mid==0 且 req&#95;valid 时下一拍 slaveId.valid=1 并锁存 sid | planned | [C9](#case-9): PASS |
| S-ID-BIND | M-ID-SID-RANGE | sid 0&#126;15 四位全范围保持原值 | planned | [C9](#case-9): PASS |
| S-ID-BIND | M-ID-HOLD | 无释放事件时 slaveId.valid 与 sid 跨拍保持 | planned | [C9](#case-9): PASS |
| S-ID-MID-MISMATCH | M-ID-MID-LOW | 低位非零 mid 不置 slaveId.valid 不更新 sid | planned | [C10](#case-10): PASS |
| S-ID-MID-MISMATCH | M-ID-MID-HIGH | 高位别名 mid 不置 slaveId.valid 不更新 sid | planned | [C10](#case-10): PASS |
| S-ID-MID-MISMATCH | M-ID-MID-ALLONES | 全 1 mid 不置 slaveId.valid 不更新 sid | planned | [C10](#case-10): PASS |
| S-ID-RELEASE-WB | M-ID-RELEASE-WB | writeback 后一拍 slaveId.valid 清 0 | planned | [C12](#case-12): PASS |
| S-ID-RELEASE-WB | M-ID-RELEASE-INVALID-BITS | slaveId.valid=0 时 slaveId.bits 旧值比较 | out-of-domain: OBS-PAYLOAD-INVALID：无 valid 拍 payload 无保证，消费者仅在 valid 拍采样，不得比较 | — |
| S-ID-PRIORITY-WB | M-ID-PRIORITY-WB | 同拍 slaveAck 与 writeback（s&#95;wait）时 writeback 触发 flush：下一拍 allocated=0、slaveId.valid=0 且不更新 sid | planned | [C11](#case-11): PASS |
| S-ID-PRIORITY-FLUSH-REQ | M-ID-PRIORITY-FLUSH | 同拍 flush/new req 高于 slaveAck 时不置 slaveAccept 且不更新 sid | gap: 缺少 RobPtr/Redirect 年龄定义，无法独立构造合法命中；新 req 写活动 entry 仅同拍 flush 合法 | — |
| S-ID-REPEAT-ILLEGAL | M-ID-REPEAT-ILLEGAL | 活动 entry 同拍新 req（无 flush） | out-of-domain: 重复写活动 entry 属非法输入（FC-ALLOC 前提/FreeList 保证，XSError 未保留于 top） | — |

</details>

<details><summary>CK-ISSUE · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ISSUE-NC | M-ISSUE-NC-TIMING | NC 保存后首个有效时钟沿转入 s&#95;req 并拉高 uncache.req.valid | planned | [C14](#case-14): PASS |
| S-ISSUE-NC | M-ISSUE-NC-NOSAVE-VALID | 请求保存拍不直接输出 uncache.req.valid | planned | [C14](#case-14): PASS |
| S-ISSUE-MMIO-EQ | M-ISSUE-MMIO-EQ-TIMING | MMIO 在 pendingPtr 寄存副本等于 robIdx 后的下一沿发起 | planned | [C13](#case-13): PASS |
| S-ISSUE-MMIO-EQ | M-ISSUE-MMIO-PENDING-DELAY | pendingPtr 变化后一级寄存延迟一拍参与发起判定 | planned | [C13](#case-13): PASS |
| S-ISSUE-MMIO-AGE | M-ISSUE-MMIO-AGE-BOUNDARY | ROB 年龄边界（former/latter、跨环 flag、value 大小）发起分类 | gap: 缺少 RobPtr/isNotAfterSlot/GatedRegNext 定义，无法独立确定年龄分类 | — |
| S-ISSUE-MMIO-AGE | M-ISSUE-MMIO-AGE-WINDOW | MMIO 不满足年龄条件时不发起且保持 s&#95;idle | gap: 缺少 RobPtr/isNotAfterSlot/GatedRegNext 定义，无法独立确定年龄分类 | — |

</details>

<details><summary>CK-OUT · PASS: 14</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-OUT-NC | M-OUT-NC-HOLD | ncOut.valid 与 payload 在 ready=0 背压下保持 | planned | [C18](#case-18): PASS, [C51](#case-51): PASS |
| S-OUT-NC | M-OUT-NC-PAYLOAD | ncOut data/paddr/lqIdx/错误位匹配请求与响应历史 | planned | [C18](#case-18): PASS, [C51](#case-51): PASS |
| S-OUT-NC | M-OUT-NC-RELEASE | NC 消费握手后一拍 valid 与 allocated 释放 | planned | [C18](#case-18): PASS, [C51](#case-51): PASS |
| S-OUT-NC | M-OUT-NC-MMIO-INVALID | NC 事务在 s&#95;wait 时 mmioOut.valid=0 | planned | [C18](#case-18): PASS, [C51](#case-51): PASS |
| S-OUT-MMIO | M-OUT-MMIO-HOLD | mmioOut.valid 与 payload 在 ready=0 背压下保持 | planned | [C16](#case-16): PASS, [C50](#case-50): PASS |
| S-OUT-MMIO | M-OUT-MMIO-PAYLOAD | mmioRawData.lqData/paddr/lqIdx/错误位匹配请求与响应历史 | planned | [C16](#case-16): PASS, [C50](#case-50): PASS |
| S-OUT-MMIO | M-OUT-MMIO-RELEASE | MMIO 消费握手后一拍 valid 与 allocated 释放 | planned | [C16](#case-16): PASS, [C50](#case-50): PASS |
| S-OUT-MMIO | M-OUT-MMIO-NC-INVALID | MMIO 事务在 s&#95;wait 时 ncOut.valid=0 | planned | [C16](#case-16): PASS, [C50](#case-50): PASS |
| S-OUT-MMIOSELECT | M-OUT-MMIOSELECT-HI | 非 idle MMIO 在 s&#95;req/s&#95;resp/s&#95;wakeup/s&#95;wait 期间 mmioSelect=1 | planned | [C17](#case-17): PASS |
| S-OUT-MMIOSELECT | M-OUT-MMIOSELECT-IDLE | idle 状态 mmioSelect=0 | planned | [C17](#case-17): PASS |
| S-OUT-MMIOSELECT | M-OUT-MMIOSELECT-NC | NC 非 idle 状态 mmioSelect=0 | planned | [C17](#case-17): PASS |
| S-OUT-CANCEL | M-OUT-CANCEL-VISIBLE | s&#95;wait 同拍 redirect 不屏蔽当拍 Out valid | planned | [C15](#case-15): PASS |
| S-OUT-CANCEL | M-OUT-CANCEL-FIRE | s&#95;wait 同拍 redirect 与 ready=1 时消费可见且下一拍报告 exception | planned | [C15](#case-15): PASS |
| S-OUT-CANCEL | M-OUT-CANCEL-NOFIRE | s&#95;wait 同拍 redirect 且 ready=0 时下一拍回 idle 无 exception | planned | [C15](#case-15): PASS |

</details>

<details><summary>CK-REQ · PASS: 6</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-REQ-BACKPRESSURE | M-REQ-BP-HOLD | ready=0 背压期间 uncache.req.valid 与 payload 保持 | planned | [C19](#case-19): PASS |
| S-REQ-BACKPRESSURE | M-REQ-HANDSHAKE | valid&amp;&amp;ready 握手沿后一拍转入 s&#95;resp 且 valid 撤回 | planned | [C19](#case-19): PASS, [C52](#case-52): PASS |
| S-REQ-MASK | M-REQ-MASK-LOW | paddr&#91;3&#93;=0 时输出 mask&#91;7:0&#93; | planned | [C21](#case-21): PASS, [C53](#case-53): PASS |
| S-REQ-MASK | M-REQ-MASK-HIGH | paddr&#91;3&#93;=1 时输出 mask&#91;15:8&#93; | planned | [C21](#case-21): PASS, [C53](#case-53): PASS |
| S-REQ-CANCEL | M-REQ-CANCEL-VALID | s&#95;req 同拍命中 redirect 组合撤销 uncache.req.valid | planned | [C20](#case-20): PASS |
| S-REQ-CANCEL | M-REQ-CANCEL-STATE | s&#95;req 同拍命中 redirect 下一拍回 s&#95;idle | planned | [C20](#case-20): PASS |
| S-REQ-ID-UNOBS | M-REQ-ID-OOD | entry0 总线请求 id 字段在本 top 不可观察 | out-of-domain: top 已删除 uncache.req.id（entryIndex=0 常量 0，父级按常量使用，OBS-REQ-ID） | — |

</details>

<details><summary>CK-RESET · PASS: 7</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RESET-IDLE | M-RESET-IDLE-ASYNC | 空闲时异步 reset 立即清控制可见输出 | planned | [C22](#case-22): PASS |
| S-RESET-IDLE | M-RESET-IDLE-EXC | 复位期间时钟沿后 exception.valid=0 | planned | [C22](#case-22): PASS |
| S-RESET-IDLE | M-RESET-IDLE-NEW | 复位释放后新请求可完整完成 | planned | [C22](#case-22): PASS |
| S-RESET-INFLIGHT | M-RESET-INFLIGHT-ASYNC | s&#95;req/s&#95;resp/s&#95;wakeup/s&#95;wait 中异步 reset 立即清控制可见输出 | planned | [C23](#case-23): PASS |
| S-RESET-INFLIGHT | M-RESET-INFLIGHT-NOCOMPLETE | 复位后旧事务无 wakeup/Out/exception 残留完成 | planned | [C23](#case-23): PASS |
| S-RESET-INFLIGHT | M-RESET-INFLIGHT-NEW | 复位释放后新请求按独立历史完整完成 | planned | [C23](#case-23): PASS |
| S-RESET-INFLIGHT | M-RESET-NEEDFLUSH-REG | needFlushReg=1 时 reset 清除取消状态（复位后新请求正常完成不继承取消） | planned | [C24](#case-24): PASS |

</details>

<details><summary>CK-RESP · PASS: 11</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RESP-CAPTURE | M-RESP-DATA | 首次响应 data 锁存并由数据输出端口反映 | planned | [C26](#case-26): PASS, [C54](#case-54): PASS |
| S-RESP-CAPTURE | M-RESP-ERR-00 | nderr=0,error=0 响应保留两个错误位为 0 | planned | [C26](#case-26): PASS, [C54](#case-54): PASS |
| S-RESP-CAPTURE | M-RESP-ERR-01 | nderr=0,error=1 映射到 error/derr 位 | planned | [C26](#case-26): PASS, [C54](#case-54): PASS |
| S-RESP-CAPTURE | M-RESP-ERR-10 | nderr=1,error=0 映射到 nderr 位 | planned | [C26](#case-26): PASS, [C54](#case-54): PASS |
| S-RESP-CAPTURE | M-RESP-ERR-11 | nderr=1,error=1 两个错误位同时保留 | planned | [C26](#case-26): PASS, [C54](#case-54): PASS |
| S-RESP-CAPTURE | M-RESP-ENTER-WAKE | s&#95;resp 收到合法响应后下一拍进入 s&#95;wakeup | planned | [C26](#case-26): PASS, [C54](#case-54): PASS |
| S-RESP-DUP | M-RESP-DUP-DATA | respAccept=1 后重复响应不改写已接受 data | planned | [C27](#case-27): PASS, [C55](#case-55): PASS |
| S-RESP-DUP | M-RESP-DUP-ERR | respAccept=1 后重复响应不改写已接受 nderr/derr | planned | [C27](#case-27): PASS, [C55](#case-55): PASS |
| S-RESP-CANCEL | M-RESP-CANCEL-STATE | s&#95;resp 响应拍命中取消时下一拍回 s&#95;idle 而非 s&#95;wakeup | planned | [C25](#case-25): PASS |
| S-RESP-CANCEL | M-RESP-CANCEL-REG | needFlushReg 先登记后在响应到达时取消且不产生完成输出 | planned | [C25](#case-25): PASS |
| S-RESP-CANCEL | M-RESP-CANCEL-DATA | 被取消响应仍可能更新 data/error 寄存器但无完成输出 | planned | [C25](#case-25): PASS |

</details>

<details><summary>CK-REUSE · PASS: 7</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-REUSE-MULTI | M-REUSE-ROUNDS | 同/异类型多轮事务每轮结果匹配独立历史 | planned | [C30](#case-30): PASS, [C57](#case-57): PASS |
| S-REUSE-MULTI | M-REUSE-CLEAR-ERR | 新请求清除旧 nderr/derr 与 slaveAccept | planned | [C30](#case-30): PASS, [C57](#case-57): PASS |
| S-REUSE-MULTI | M-REUSE-NO-LEAK | 轮次间无旧 sid/data/error/取消状态泄漏 | planned | [C30](#case-30): PASS, [C57](#case-57): PASS |
| S-REUSE-MULTI | M-REUSE-PAYLOAD-INVALID | 无 valid 拍输出 payload 旧值比较 | out-of-domain: OBS-PAYLOAD-INVALID：无 valid 时 payload 无保证且不比较，消费者仅在有效拍采样 | — |
| S-REUSE-IDLE-QUIET | M-REUSE-IDLE-QUIET | 空闲禁用输入不改变 allocated/有效输出且无新完成 | planned | [C29](#case-29): PASS |
| S-REUSE-IDLE-QUIET | M-REUSE-UNRELATED-READY | 空闲时无关 ready 变化不产生副作用 | planned | [C29](#case-29): PASS |
| S-REUSE-AFTER-RESET | M-REUSE-AFTER-RESET | 复位后重用新事务不继承旧状态并完成 | planned | [C28](#case-28): PASS, [C56](#case-56): PASS |
| S-REUSE-AFTER-CANCEL | M-REUSE-AFTER-CANCEL | 取消后重用不继承旧状态 | planned | [C20](#case-20): PASS, [C25](#case-25): PASS |

</details>

<details><summary>CK-WAKE · PASS: 7</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WAKE-NC | M-WAKE-NC-VALID | NC 响应后一拍仅 ncWakeup.valid 有效 | planned | [C33](#case-33): PASS, [C59](#case-59): PASS |
| S-WAKE-NC | M-WAKE-NC-LQIDX | ncWakeup lqIdx flag/value 匹配保存请求 | planned | [C33](#case-33): PASS, [C59](#case-59): PASS |
| S-WAKE-NC | M-WAKE-NC-PULSE | wakeup 单周期脉冲并在下一拍进入 s&#95;wait | planned | [C33](#case-33): PASS, [C59](#case-59): PASS |
| S-WAKE-MMIO | M-WAKE-MMIO-VALID | MMIO 响应后一拍仅 mmioWakeup.valid 有效 | planned | [C32](#case-32): PASS, [C58](#case-58): PASS |
| S-WAKE-MMIO | M-WAKE-MMIO-LQIDX | mmioWakeup lqIdx flag/value 匹配保存请求 | planned | [C32](#case-32): PASS, [C58](#case-58): PASS |
| S-WAKE-MMIO | M-WAKE-MMIO-PULSE | MMIO wakeup 单周期脉冲并在下一拍进入 s&#95;wait | planned | [C32](#case-32): PASS, [C58](#case-58): PASS |
| S-WAKE-CANCEL | M-WAKE-CANCEL | s&#95;wakeup 同拍 redirect 不屏蔽当拍 wakeup 但下一拍回 idle | planned | [C31](#case-31): PASS |

</details>

### 验证范围与证据缺口

- 依据未确认的需求: FC-ALLOC, FC-ISSUE, FC-REQ, FC-ID, FC-RESP, FC-WAKE, FC-OUT, FC-EXC, FC-FLUSH, FC-RESET, FC-REUSE
- 范围排除项: S-ISSUE-MMIO-AGE, S-REQ-ID-UNOBS, S-ID-PRIORITY-FLUSH-REQ, S-ID-REPEAT-ILLEGAL, S-EXC-SUBSET, static:S-UNCACHE-SV-1, static:S-UNCACHE-SV-2, static:S-UNCACHE-SV-3, static:S-UNCACHE-SV-4, static:S-UNCACHE-SV-5, static:S-UNCACHE-SV-6, static:S-UNCACHE-SV-7, static:S-UNCACHE-SV-8, static:S-LOADQUEUE-1, static:S-LOADQUEUE-2, static:S-LOADQUEUE-3
- 静态检查候选: id: S-UNCACHE-SV-1; source: UncacheEntry/UncacheEntry.sv; status: unconfirmed, id: S-UNCACHE-SV-2; source: UncacheEntry/UncacheEntry.sv; status: unconfirmed, id: S-UNCACHE-SV-3; source: UncacheEntry/UncacheEntry.sv; status: unconfirmed, id: S-UNCACHE-SV-4; source: UncacheEntry/UncacheEntry.sv; status: unconfirmed, id: S-UNCACHE-SV-5; source: UncacheEntry/UncacheEntry.sv; status: unconfirmed, id: S-UNCACHE-SV-6; source: UncacheEntry/UncacheEntry.sv; status: unconfirmed, id: S-UNCACHE-SV-7; source: UncacheEntry/UncacheEntry.sv; status: unconfirmed, id: S-UNCACHE-SV-8; source: UncacheEntry/UncacheEntry.sv; status: unconfirmed, id: S-LOADQUEUE-1; source: UncacheEntry/LoadQueueUncache.scala; status: out-of-domain, id: S-LOADQUEUE-2; source: UncacheEntry/LoadQueueUncache.scala; status: out-of-domain, id: S-LOADQUEUE-3; source: UncacheEntry/LoadQueueUncache.scala; status: unconfirmed

Toffee 功能覆盖率：100.00%。覆盖检查达标：true。原生覆盖是否必需：true；审阅状态：complete。

| 原生指标 | 采集状态 | 命中 / 总数 | 零命中点 | 原始覆盖率 | 有效覆盖率 | 有依据排除 | 可选缺口 | 目标 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 行覆盖 | collected | 109 / 111 | 2 | 98.20% | 100.00% | 2 | 0 | 99% (met) |
| 分支覆盖 | collected | 22 / 24 | 2 | 91.67% | 100.00% | 2 | 0 | 99% (met) |
| 翻转覆盖 | collected | 2362 / 2362 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

覆盖率产物：[results/20261226T062846Z-f7e54754/functional-coverage.json](../results/20261226T062846Z-f7e54754/functional-coverage.json)；[results/20261226T062846Z-f7e54754/coverage.html](../results/20261226T062846Z-f7e54754/coverage.html)；[results/20261226T062846Z-f7e54754/native/e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28/coverage.dat](../results/20261226T062846Z-f7e54754/native/e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28/coverage.dat)

### 场景与用例追溯

每行对应一个计划合同。关联项是带场景标签且 call 阶段通过或失败的非自检用例，并不证明 DUT 已原生执行或检查了每个字段。原始用例结果不等于需求结论，同一用例可关联多个场景。

维护中的合同：[设计规格](spec/design/UncacheEntry.md)；[验证计划](spec/verification/UncacheEntry.md)；[人工审阅](reviews)。

| 场景 | 需求 / 依据 | 来源 | 范围 / 原因 | call 阶段用例 | 原始结果 |
|---|---|---|---|---|---|
| S-ALLOC-FLUSH-REQ | FC-ALLOC / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L67-L77,L97-L114](../../UncacheEntry/LoadQueueUncache.scala#L67-L77%2CL97-L114) | active | [C2](#case-2) | PASS: 1 |
| S-ALLOC-MMIO | FC-ALLOC / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L67-L77,L97-L114](../../UncacheEntry/LoadQueueUncache.scala#L67-L77%2CL97-L114) | active | [C3](#case-3), [C44](#case-44) | PASS: 2 |
| S-ALLOC-NC | FC-ALLOC / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L67-L77,L97-L114](../../UncacheEntry/LoadQueueUncache.scala#L67-L77%2CL97-L114) | active | [C1](#case-1), [C45](#case-45) | PASS: 2 |
| S-ALLOC-WB-CLEAR | FC-ALLOC / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L67-L77,L97-L114](../../UncacheEntry/LoadQueueUncache.scala#L67-L77%2CL97-L114) | active | [C4](#case-4), [C46](#case-46) | PASS: 2 |
| S-EXC-REPORT | FC-EXC / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L246-L249](../../UncacheEntry/LoadQueueUncache.scala#L246-L249) | active | [C5](#case-5), [C47](#case-47) | PASS: 2 |
| S-EXC-SUBSET | FC-EXC / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L246-L249](../../UncacheEntry/LoadQueueUncache.scala#L246-L249) | deferred / 缺少 FuConfig.LduCfg 与 ExceptionNO 定义，无法确认异常向量导出子集完整覆盖父级 selectByFu 选位。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-FLUSH-HIT-CANCEL | FC-FLUSH / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L88-L95,L126-L171,L182,L241-L243](../../UncacheEntry/LoadQueueUncache.scala#L88-L95%2CL126-L171%2CL182%2CL241-L243) | active | [C2](#case-2), [C20](#case-20), [C25](#case-25), [C31](#case-31), [C15](#case-15) | PASS: 5 |
| S-FLUSH-IDLE-NOREQ | FC-FLUSH / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L88-L95,L126-L171,L182,L241-L243](../../UncacheEntry/LoadQueueUncache.scala#L88-L95%2CL126-L171%2CL182%2CL241-L243) | active | [C6](#case-6), [C48](#case-48) | PASS: 2 |
| S-FLUSH-MISS-OLDER | FC-FLUSH / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L88-L95,L126-L171,L182,L241-L243](../../UncacheEntry/LoadQueueUncache.scala#L88-L95%2CL126-L171%2CL182%2CL241-L243) | active | [C7](#case-7) | PASS: 1 |
| S-FLUSH-NO-REDIRECT | FC-FLUSH / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L88-L95,L126-L171,L182,L241-L243](../../UncacheEntry/LoadQueueUncache.scala#L88-L95%2CL126-L171%2CL182%2CL241-L243) | active | [C8](#case-8), [C49](#case-49) | PASS: 2 |
| S-ID-BIND | FC-ID / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L80,L107-L109,L178-L179](../../UncacheEntry/LoadQueueUncache.scala#L80%2CL107-L109%2CL178-L179) | active | [C9](#case-9) | PASS: 1 |
| S-ID-MID-MISMATCH | FC-ID / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L80,L107-L109,L178-L179](../../UncacheEntry/LoadQueueUncache.scala#L80%2CL107-L109%2CL178-L179) | active | [C10](#case-10) | PASS: 1 |
| S-ID-PRIORITY-FLUSH-REQ | FC-ID / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L80,L107-L109,L178-L179](../../UncacheEntry/LoadQueueUncache.scala#L80%2CL107-L109%2CL178-L179) | deferred / 缺少 RobPtr/Redirect 年龄定义，无法独立构造合法命中；新 req 写活动 entry 仅在同拍 flush 时合法。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-ID-PRIORITY-WB | FC-ID / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L80,L107-L109,L178-L179](../../UncacheEntry/LoadQueueUncache.scala#L80%2CL107-L109%2CL178-L179) | active | [C11](#case-11) | PASS: 1 |
| S-ID-RELEASE-WB | FC-ID / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L80,L107-L109,L178-L179](../../UncacheEntry/LoadQueueUncache.scala#L80%2CL107-L109%2CL178-L179) | active | [C12](#case-12) | PASS: 1 |
| S-ID-REPEAT-ILLEGAL | FC-ID / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L80,L107-L109,L178-L179](../../UncacheEntry/LoadQueueUncache.scala#L80%2CL107-L109%2CL178-L179) | out-of-domain / FC-ALLOC 前提明确不重复写活动 entry，父级 FreeList 保证；重复写是非法输入而非本层功能。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-ISSUE-MMIO-AGE | FC-ISSUE / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L125-L137,L254-L264](../../UncacheEntry/LoadQueueUncache.scala#L125-L137%2CL254-L264) | deferred / 缺少 RobPtr/isNotAfterSlot/GatedRegNext 定义，无法建立独立年龄 oracle；仅可对 RTL 展开式做 characterization，不列为通过。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-ISSUE-MMIO-EQ | FC-ISSUE / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L125-L137,L254-L264](../../UncacheEntry/LoadQueueUncache.scala#L125-L137%2CL254-L264) | active | [C13](#case-13) | PASS: 1 |
| S-ISSUE-NC | FC-ISSUE / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L125-L137,L254-L264](../../UncacheEntry/LoadQueueUncache.scala#L125-L137%2CL254-L264) | active | [C14](#case-14) | PASS: 1 |
| S-OUT-CANCEL | FC-OUT / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L165-L177,L209-L240](../../UncacheEntry/LoadQueueUncache.scala#L165-L177%2CL209-L240) | active | [C15](#case-15) | PASS: 1 |
| S-OUT-MMIO | FC-OUT / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L165-L177,L209-L240](../../UncacheEntry/LoadQueueUncache.scala#L165-L177%2CL209-L240) | active | [C16](#case-16), [C50](#case-50) | PASS: 2 |
| S-OUT-MMIOSELECT | FC-OUT / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L165-L177,L209-L240](../../UncacheEntry/LoadQueueUncache.scala#L165-L177%2CL209-L240) | active | [C17](#case-17) | PASS: 1 |
| S-OUT-NC | FC-OUT / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L165-L177,L209-L240](../../UncacheEntry/LoadQueueUncache.scala#L165-L177%2CL209-L240) | active | [C18](#case-18), [C51](#case-51) | PASS: 2 |
| S-REQ-BACKPRESSURE | FC-REQ / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L139-L145,L181-L192](../../UncacheEntry/LoadQueueUncache.scala#L139-L145%2CL181-L192) | active | [C19](#case-19), [C52](#case-52) | PASS: 2 |
| S-REQ-CANCEL | FC-REQ / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L139-L145,L181-L192](../../UncacheEntry/LoadQueueUncache.scala#L139-L145%2CL181-L192) | active | [C20](#case-20) | PASS: 1 |
| S-REQ-ID-UNOBS | FC-REQ / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L139-L145,L181-L192](../../UncacheEntry/LoadQueueUncache.scala#L139-L145%2CL181-L192) | out-of-domain / top 已删除 uncache.req.id 端口（entryIndex=0 常量 0，父级按常量使用，OBS-REQ-ID）；本层无法观察或激励。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-REQ-MASK | FC-REQ / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L139-L145,L181-L192](../../UncacheEntry/LoadQueueUncache.scala#L139-L145%2CL181-L192) | active | [C21](#case-21), [C53](#case-53) | PASS: 2 |
| S-RESET-IDLE | FC-RESET / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L67-L77,L88-L95](../../UncacheEntry/LoadQueueUncache.scala#L67-L77%2CL88-L95) | active | [C22](#case-22) | PASS: 1 |
| S-RESET-INFLIGHT | FC-RESET / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L67-L77,L88-L95](../../UncacheEntry/LoadQueueUncache.scala#L67-L77%2CL88-L95) | active | [C23](#case-23), [C24](#case-24) | PASS: 2 |
| S-RESP-CANCEL | FC-RESP / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L147-L155,L197-L207](../../UncacheEntry/LoadQueueUncache.scala#L147-L155%2CL197-L207) | active | [C25](#case-25) | PASS: 1 |
| S-RESP-CAPTURE | FC-RESP / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L147-L155,L197-L207](../../UncacheEntry/LoadQueueUncache.scala#L147-L155%2CL197-L207) | active | [C26](#case-26), [C54](#case-54) | PASS: 2 |
| S-RESP-DUP | FC-RESP / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L147-L155,L197-L207](../../UncacheEntry/LoadQueueUncache.scala#L147-L155%2CL197-L207) | active | [C27](#case-27), [C55](#case-55) | PASS: 2 |
| S-REUSE-AFTER-CANCEL | FC-REUSE / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L67-L114,L197-L249](../../UncacheEntry/LoadQueueUncache.scala#L67-L114%2CL197-L249) | active | [C20](#case-20), [C25](#case-25) | PASS: 2 |
| S-REUSE-AFTER-RESET | FC-REUSE / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L67-L114,L197-L249](../../UncacheEntry/LoadQueueUncache.scala#L67-L114%2CL197-L249) | active | [C28](#case-28), [C56](#case-56) | PASS: 2 |
| S-REUSE-IDLE-QUIET | FC-REUSE / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L67-L114,L197-L249](../../UncacheEntry/LoadQueueUncache.scala#L67-L114%2CL197-L249) | active | [C29](#case-29) | PASS: 1 |
| S-REUSE-MULTI | FC-REUSE / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L67-L114,L197-L249](../../UncacheEntry/LoadQueueUncache.scala#L67-L114%2CL197-L249) | active | [C30](#case-30), [C57](#case-57) | PASS: 2 |
| S-WAKE-CANCEL | FC-WAKE / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L157-L164,L241-L244](../../UncacheEntry/LoadQueueUncache.scala#L157-L164%2CL241-L244) | active | [C31](#case-31) | PASS: 1 |
| S-WAKE-MMIO | FC-WAKE / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L157-L164,L241-L244](../../UncacheEntry/LoadQueueUncache.scala#L157-L164%2CL241-L244) | active | [C32](#case-32), [C58](#case-58) | PASS: 2 |
| S-WAKE-NC | FC-WAKE / inferred | [UncacheEntry/LoadQueueUncache.scala&#35;L157-L164,L241-L244](../../UncacheEntry/LoadQueueUncache.scala#L157-L164%2CL241-L244) | active | [C33](#case-33), [C59](#case-59) | PASS: 2 |

### Bug 与逐例问题记录

失败用例数：0；本轮问题记录数：0。

### 逐例运行详情

按精确 nodeid 在 [cases.json](../results/20261226T062846Z-f7e54754/cases.json) 中查看完整阶段字段、采集文本和截断计数。场景标签引用上方计划合同。本轮回执不证明实现状态、判据独立性、激励已接受或逐 UID 义务已完成。采集消息不会被解析为比较、完成状态或有效种子证据。波形链接也不证明波形已分析或文件仍可用。

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api</summary>

- 设施自检：false；角色：api；场景标签：S-ALLOC-NC
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-0.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-0.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.031671212054789066 | not recorded |
| call | passed | 0.018290081061422825 | not recorded |
| teardown | passed | 0.026228653034195304 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;case&#95;templates.py::test&#95;alloc&#95;flush&#95;req</summary>

- 设施自检：false；角色：—；场景标签：S-ALLOC-FLUSH-REQ, S-FLUSH-HIT-CANCEL
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-26.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-26.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019307167967781425 | not recorded |
| call | passed | 0.008615859085693955 | not recorded |
| teardown | passed | 0.022252282127738 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;case&#95;templates.py::test&#95;alloc&#95;mmio</summary>

- 设施自检：false；角色：—；场景标签：S-ALLOC-MMIO
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-1.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-1.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0236440971493721 | not recorded |
| call | passed | 0.03362735197879374 | not recorded |
| teardown | passed | 0.026039060903713107 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;case&#95;templates.py::test&#95;alloc&#95;wb&#95;clear</summary>

- 设施自检：false；角色：—；场景标签：S-ALLOC-WB-CLEAR
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-2.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-2.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024110336089506745 | not recorded |
| call | passed | 0.04407775797881186 | not recorded |
| teardown | passed | 0.028537256876006722 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;case&#95;templates.py::test&#95;exc&#95;report</summary>

- 设施自检：false；角色：—；场景标签：S-EXC-REPORT
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-18.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-18.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018941123969852924 | not recorded |
| call | passed | 0.051827738992869854 | not recorded |
| teardown | passed | 0.024636163841933012 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;case&#95;templates.py::test&#95;flush&#95;idle&#95;noreq</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-IDLE-NOREQ
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-20.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-20.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019600046100094914 | not recorded |
| call | passed | 0.007988824974745512 | not recorded |
| teardown | passed | 0.02176196896471083 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;case&#95;templates.py::test&#95;flush&#95;miss&#95;older</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-MISS-OLDER
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-31.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-31.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0191158689558506 | not recorded |
| call | passed | 0.029805576894432306 | not recorded |
| teardown | passed | 0.28258612216450274 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;case&#95;templates.py::test&#95;flush&#95;no&#95;redirect</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-NO-REDIRECT
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-19.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-19.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01894125109538436 | not recorded |
| call | passed | 0.0270747821778059 | not recorded |
| teardown | passed | 0.022347299847751856 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;case&#95;templates.py::test&#95;id&#95;bind</summary>

- 设施自检：false；角色：—；场景标签：S-ID-BIND
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-7.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-7.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018914587097242475 | not recorded |
| call | passed | 0.039888046914711595 | not recorded |
| teardown | passed | 0.022045798134058714 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;case&#95;templates.py::test&#95;id&#95;mid&#95;mismatch</summary>

- 设施自检：false；角色：—；场景标签：S-ID-MID-MISMATCH
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-8.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-8.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018876075046136975 | not recorded |
| call | passed | 0.020575203001499176 | not recorded |
| teardown | passed | 0.024936225032433867 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;case&#95;templates.py::test&#95;id&#95;priority&#95;wb</summary>

- 设施自检：false；角色：—；场景标签：S-ID-PRIORITY-WB
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-10.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-10.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01865288312546909 | not recorded |
| call | passed | 0.014456389006227255 | not recorded |
| teardown | passed | 0.021515754982829094 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;case&#95;templates.py::test&#95;id&#95;release&#95;wb</summary>

- 设施自检：false；角色：—；场景标签：S-ID-RELEASE-WB
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-9.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-9.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02540161181241274 | not recorded |
| call | passed | 0.01772002805955708 | not recorded |
| teardown | passed | 0.02426465996541083 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;case&#95;templates.py::test&#95;issue&#95;mmio&#95;eq</summary>

- 设施自检：false；角色：—；场景标签：S-ISSUE-MMIO-EQ
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-4; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-4.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-4.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-4; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01903011603280902 | not recorded |
| call | passed | 0.016445712884888053 | not recorded |
| teardown | passed | 0.021795922191813588 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;case&#95;templates.py::test&#95;issue&#95;nc</summary>

- 设施自检：false；角色：—；场景标签：S-ISSUE-NC
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-3; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-3.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-3.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-3; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019160366151481867 | not recorded |
| call | passed | 0.015334523050114512 | not recorded |
| teardown | passed | 0.021849736105650663 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;case&#95;templates.py::test&#95;out&#95;cancel</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-HIT-CANCEL, S-OUT-CANCEL
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-30.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-30.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018957267981022596 | not recorded |
| call | passed | 0.022291656117886305 | not recorded |
| teardown | passed | 0.022816164884716272 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;case&#95;templates.py::test&#95;out&#95;mmio</summary>

- 设施自检：false；角色：—；场景标签：S-OUT-MMIO
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-16.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-16.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01946641900576651 | not recorded |
| call | passed | 0.031218259129673243 | not recorded |
| teardown | passed | 0.022212935145944357 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;case&#95;templates.py::test&#95;out&#95;mmioselect</summary>

- 设施自检：false；角色：—；场景标签：S-OUT-MMIOSELECT
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-17.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-17.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01871869107708335 | not recorded |
| call | passed | 0.027017459040507674 | not recorded |
| teardown | passed | 0.021778139984235168 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;case&#95;templates.py::test&#95;out&#95;nc</summary>

- 设施自检：false；角色：—；场景标签：S-OUT-NC
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-15.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-15.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0185222621075809 | not recorded |
| call | passed | 0.04292379901744425 | not recorded |
| teardown | passed | 0.26131409988738596 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;case&#95;templates.py::test&#95;req&#95;backpressure</summary>

- 设施自检：false；角色：—；场景标签：S-REQ-BACKPRESSURE
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-5.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-5.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018524400889873505 | not recorded |
| call | passed | 0.0703217328991741 | not recorded |
| teardown | passed | 0.024431286845356226 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;case&#95;templates.py::test&#95;req&#95;cancel</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-HIT-CANCEL, S-REQ-CANCEL, S-REUSE-AFTER-CANCEL
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-27.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-27.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019339035032317042 | not recorded |
| call | passed | 0.03569379914551973 | not recorded |
| teardown | passed | 0.02279460709542036 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;case&#95;templates.py::test&#95;req&#95;mask</summary>

- 设施自检：false；角色：—；场景标签：S-REQ-MASK
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-6.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-6.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.037552558816969395 | not recorded |
| call | passed | 0.026646618964150548 | not recorded |
| teardown | passed | 0.022329991916194558 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;case&#95;templates.py::test&#95;reset&#95;idle</summary>

- 设施自检：false；角色：—；场景标签：S-RESET-IDLE
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-21.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-21.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018758361926302314 | not recorded |
| call | passed | 0.016272142063826323 | not recorded |
| teardown | passed | 0.022112962091341615 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;case&#95;templates.py::test&#95;reset&#95;inflight</summary>

- 设施自检：false；角色：—；场景标签：S-RESET-INFLIGHT
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-22.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-22.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018734702141955495 | not recorded |
| call | passed | 0.09516100981272757 | not recorded |
| teardown | passed | 0.02395693212747574 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;case&#95;templates.py::test&#95;reset&#95;needflush&#95;reg</summary>

- 设施自检：false；角色：—；场景标签：S-RESET-INFLIGHT
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-32.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-32.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019528228091076016 | not recorded |
| call | passed | 0.02662282600067556 | not recorded |
| teardown | passed | 0.023351507959887385 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;case&#95;templates.py::test&#95;resp&#95;cancel</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-HIT-CANCEL, S-RESP-CANCEL, S-REUSE-AFTER-CANCEL
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-28.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-28.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019213072955608368 | not recorded |
| call | passed | 0.04453527205623686 | not recorded |
| teardown | passed | 0.02450390695594251 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;case&#95;templates.py::test&#95;resp&#95;capture</summary>

- 设施自检：false；角色：—；场景标签：S-RESP-CAPTURE
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-11.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-11.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01916802511550486 | not recorded |
| call | passed | 0.052254920825362206 | not recorded |
| teardown | passed | 0.022139349952340126 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;case&#95;templates.py::test&#95;resp&#95;dup</summary>

- 设施自检：false；角色：—；场景标签：S-RESP-DUP
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-12.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-12.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018765632063150406 | not recorded |
| call | passed | 0.034656278090551496 | not recorded |
| teardown | passed | 0.02206657617352903 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;case&#95;templates.py::test&#95;reuse&#95;after&#95;reset</summary>

- 设施自检：false；角色：—；场景标签：S-REUSE-AFTER-RESET
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-25.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-25.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02084329491481185 | not recorded |
| call | passed | 0.029966175090521574 | not recorded |
| teardown | passed | 0.022387298988178372 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;case&#95;templates.py::test&#95;reuse&#95;idle&#95;quiet</summary>

- 设施自检：false；角色：—；场景标签：S-REUSE-IDLE-QUIET
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-24.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-24.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018719061044976115 | not recorded |
| call | passed | 0.03258030512370169 | not recorded |
| teardown | passed | 0.023299430962651968 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;case&#95;templates.py::test&#95;reuse&#95;multi</summary>

- 设施自检：false；角色：—；场景标签：S-REUSE-MULTI
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-23.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-23.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01908801798708737 | not recorded |
| call | passed | 0.035574888810515404 | not recorded |
| teardown | passed | 0.025154480943456292 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;case&#95;templates.py::test&#95;wake&#95;cancel</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-HIT-CANCEL, S-WAKE-CANCEL
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-29.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-29.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019004456931725144 | not recorded |
| call | passed | 0.02040897705592215 | not recorded |
| teardown | passed | 0.022035922156646848 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;case&#95;templates.py::test&#95;wake&#95;mmio</summary>

- 设施自检：false；角色：—；场景标签：S-WAKE-MMIO
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-14.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-14.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018676715902984142 | not recorded |
| call | passed | 0.014431384857743979 | not recorded |
| teardown | passed | 0.02168208104558289 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;case&#95;templates.py::test&#95;wake&#95;nc</summary>

- 设施自检：false；角色：—；场景标签：S-WAKE-NC
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-13.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-13.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01899680821225047 | not recorded |
| call | passed | 0.014182918006554246 | not recorded |
| teardown | passed | 0.021336141973733902 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;env&#95;api&#95;selftest.py::test&#95;env&#95;finish&#95;rejects&#95;outstanding&#95;obligation</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-35; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019691242836415768 | not recorded |
| call | passed | 0.003993484191596508 | not recorded |
| teardown | passed | 0.01810817513614893 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;env&#95;api&#95;selftest.py::test&#95;env&#95;public&#95;api&#95;minimal&#95;active&#95;nc&#95;transaction</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-34; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01913266791962087 | not recorded |
| call | passed | 0.013278633821755648 | not recorded |
| teardown | passed | 0.017847785027697682 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;env&#95;api&#95;selftest.py::test&#95;env&#95;public&#95;api&#95;rejects&#95;invalid&#95;transactions</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-33; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01963115087710321 | not recorded |
| call | passed | 0.0009836419485509396 | not recorded |
| teardown | passed | 0.017500177957117558 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;env&#95;flow&#95;probe.py::test&#95;env&#95;basic&#95;flow</summary>

- 设施自检：true；角色：—；场景标签：—
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-36; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019191343104466796 | not recorded |
| call | passed | 0.011856132885441184 | not recorded |
| teardown | passed | 0.018068502889946103 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;allowed&#95;variation&#95;and&#95;attribution&#95;control</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-38; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018983974820002913 | not recorded |
| call | passed | 0.02312314184382558 | not recorded |
| teardown | passed | 0.01820117491297424 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;auxiliary&#95;coverage&#95;hits&#95;are&#95;isolated</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：not recorded；回执未证明实际生效的原生种子。
- 未登记原生 DUT，不推定该用例获得原生执行证明。

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012902379967272282 | not recorded |
| call | passed | 0.0007330840453505516 | not recorded |
| teardown | passed | 0.00020373892039060593 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;bounded&#95;wait&#95;and&#95;termination</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-39; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018348254030570388 | not recorded |
| call | passed | 0.003356548957526684 | not recorded |
| teardown | passed | 0.017463688040152192 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;known&#95;answer&#95;nc&#95;transaction</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-37; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018828411819413304 | not recorded |
| call | passed | 0.013466358883306384 | not recorded |
| teardown | passed | 0.01897731190547347 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;native&#95;dut&#95;fixture.py::test&#95;native&#95;dut&#95;fixture&#95;returns&#95;compiled&#95;dut</summary>

- 设施自检：true；角色：—；场景标签：—
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-40; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010937908897176385 | not recorded |
| call | passed | 0.00040573999285697937 | not recorded |
| teardown | passed | 0.016170504968613386 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;port&#95;bindings.py::test&#95;bundle&#95;ports&#95;bind&#95;to&#95;real&#95;dut</summary>

- 设施自检：true；角色：—；场景标签：—
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-41; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011364926118403673 | not recorded |
| call | passed | 0.0019287930335849524 | not recorded |
| teardown | passed | 0.016749633941799402 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;random.py::test&#95;random&#95;alloc&#95;mmio</summary>

- 设施自检：false；角色：random；场景标签：S-ALLOC-MMIO
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-42; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-42.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-42.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-42; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01917519699782133 | not recorded |
| call | passed | 0.02829572302289307 | not recorded |
| teardown | passed | 0.024931837106123567 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：819/819；采集时截断：false）：seed=319755 S-ALLOC-MMIO round=0 req=Request(nc=0, mmio=1, robIdx&#95;flag=1, robIdx&#95;value=23, robIdx&#95;isFormer=0, lqIdx&#95;flag=0, lqIdx&#95;value=62, vaddr=25835073877212 … (see cases.json) … 396, memBackTypeMM=1, isHyper=0, isForVSnonLeafPTE=1, exception&#95;bits=(3, 6, 7, 13, 15)) resp=Response(data=3747532786139334754, nderr=0, error=1) sid=13 hold=1<br>

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;random.py::test&#95;random&#95;alloc&#95;nc</summary>

- 设施自检：false；角色：random；场景标签：S-ALLOC-NC
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-43; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-43.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-43.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-43; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01951100816950202 | not recorded |
| call | passed | 0.028451285790652037 | not recorded |
| teardown | passed | 0.027100306935608387 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：815/815；采集时截断：false）：seed=319755 S-ALLOC-NC round=0 req=Request(nc=1, mmio=0, robIdx&#95;flag=1, robIdx&#95;value=23, robIdx&#95;isFormer=0, lqIdx&#95;flag=0, lqIdx&#95;value=62, vaddr=258350738772127, … (see cases.json) … 396, memBackTypeMM=1, isHyper=0, isForVSnonLeafPTE=1, exception&#95;bits=(3, 6, 7, 13, 15)) resp=Response(data=3747532786139334754, nderr=0, error=1) sid=13 hold=1<br>

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;random.py::test&#95;random&#95;alloc&#95;wb&#95;clear</summary>

- 设施自检：false；角色：random；场景标签：S-ALLOC-WB-CLEAR
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-44; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-44.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-44.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-44; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02645290596410632 | not recorded |
| call | passed | 0.03850741684436798 | not recorded |
| teardown | passed | 0.02997353603132069 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：826/826；采集时截断：false）：seed=319755 S-ALLOC-WB-CLEAR round=0 req=Request(nc=0, mmio=1, robIdx&#95;flag=0, robIdx&#95;value=26, robIdx&#95;isFormer=0, lqIdx&#95;flag=0, lqIdx&#95;value=58, vaddr=9145695878 … (see cases.json) … , memBackTypeMM=1, isHyper=0, isForVSnonLeafPTE=0, exception&#95;bits=(6, 13, 15, 21, 23)) resp=Response(data=16529221897157372969, nderr=1, error=0) sid=11 hold=1<br>

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;random.py::test&#95;random&#95;exc&#95;report</summary>

- 设施自检：false；角色：random；场景标签：S-EXC-REPORT
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-53; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-53.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-53.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-53; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020699781831353903 | not recorded |
| call | passed | 0.06031589605845511 | not recorded |
| teardown | passed | 0.024576206924393773 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：1634/1634；采集时截断：false）：seed=319755 S-EXC-REPORT round=0 req=Request(nc=0, mmio=1, robIdx&#95;flag=0, robIdx&#95;value=124, robIdx&#95;isFormer=0, lqIdx&#95;flag=1, lqIdx&#95;value=30, vaddr=9135970253473 … (see cases.json) … 92, mask=62611, memBackTypeMM=1, isHyper=1, isForVSnonLeafPTE=1, exception&#95;bits=(3, 23)) resp=Response(data=3976009800621411992, nderr=1, error=0) sid=1 hold=3<br>

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;random.py::test&#95;random&#95;flush&#95;idle&#95;noreq</summary>

- 设施自检：false；角色：random；场景标签：S-FLUSH-IDLE-NOREQ
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-55; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-55.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-55.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-55; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022533294977620244 | not recorded |
| call | passed | 0.007710696198046207 | not recorded |
| teardown | passed | 0.02464422699995339 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：505/505；采集时截断：false）：seed=319755 S-FLUSH-IDLE-NOREQ round=0 redirect=Redirect(valid=1, level=1, robIdx&#95;flag=0, robIdx&#95;value=26, robIdx&#95;isFormer=0)<br>seed=319755 S-FLUSH-IDLE-NOREQ rou … (see cases.json) … bIdx&#95;value=168, robIdx&#95;isFormer=1)<br>seed=319755 S-FLUSH-IDLE-NOREQ round=3 redirect=Redirect(valid=0, level=1, robIdx&#95;flag=1, robIdx&#95;value=1, robIdx&#95;isFormer=0)<br>

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;random.py::test&#95;random&#95;flush&#95;no&#95;redirect</summary>

- 设施自检：false；角色：random；场景标签：S-FLUSH-NO-REDIRECT
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-54; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-54.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-54.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-54; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019662712002173066 | not recorded |
| call | passed | 0.03016888303682208 | not recorded |
| teardown | passed | 0.02366764796897769 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：832/832；采集时截断：false）：seed=319755 S-FLUSH-NO-REDIRECT round=0 req=Request(nc=1, mmio=0, robIdx&#95;flag=0, robIdx&#95;value=26, robIdx&#95;isFormer=0, lqIdx&#95;flag=0, lqIdx&#95;value=58, vaddr=9145695 … (see cases.json) … 588, memBackTypeMM=0, isHyper=0, isForVSnonLeafPTE=1, exception&#95;bits=(3, 7, 15, 21, 23)) resp=Response(data=7532668116072110013, nderr=0, error=1) sid=4 hold=0<br>

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;random.py::test&#95;random&#95;out&#95;mmio</summary>

- 设施自检：false；角色：random；场景标签：S-OUT-MMIO
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-52; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-52.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-52.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-52; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02192487008869648 | not recorded |
| call | passed | 0.030749304918572307 | not recorded |
| teardown | passed | 0.027427314082160592 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：815/815；采集时截断：false）：seed=319755 S-OUT-MMIO round=0 req=Request(nc=0, mmio=1, robIdx&#95;flag=1, robIdx&#95;value=23, robIdx&#95;isFormer=0, lqIdx&#95;flag=0, lqIdx&#95;value=62, vaddr=258350738772127, … (see cases.json) … 396, memBackTypeMM=1, isHyper=0, isForVSnonLeafPTE=1, exception&#95;bits=(3, 6, 7, 13, 15)) resp=Response(data=3747532786139334754, nderr=0, error=1) sid=13 hold=1<br>

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;random.py::test&#95;random&#95;out&#95;nc</summary>

- 设施自检：false；角色：random；场景标签：S-OUT-NC
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-51; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-51.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-51.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-51; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020062647061422467 | not recorded |
| call | passed | 0.028944555902853608 | not recorded |
| teardown | passed | 0.024572585010901093 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：811/811；采集时截断：false）：seed=319755 S-OUT-NC round=0 req=Request(nc=1, mmio=0, robIdx&#95;flag=1, robIdx&#95;value=23, robIdx&#95;isFormer=0, lqIdx&#95;flag=0, lqIdx&#95;value=62, vaddr=258350738772127, f … (see cases.json) … 396, memBackTypeMM=1, isHyper=0, isForVSnonLeafPTE=1, exception&#95;bits=(3, 6, 7, 13, 15)) resp=Response(data=3747532786139334754, nderr=0, error=1) sid=13 hold=1<br>

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;random.py::test&#95;random&#95;req&#95;backpressure</summary>

- 设施自检：false；角色：random；场景标签：S-REQ-BACKPRESSURE
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-45; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-45.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-45.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-45; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025018996791914105 | not recorded |
| call | passed | 0.05240286700427532 | not recorded |
| teardown | passed | 0.031182812992483377 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：1320/1320；采集时截断：false）：seed=319755 S-REQ-BACKPRESSURE round=0 req=Request(nc=1, mmio=0, robIdx&#95;flag=0, robIdx&#95;value=26, robIdx&#95;isFormer=0, lqIdx&#95;flag=0, lqIdx&#95;value=58, vaddr=91456958 … (see cases.json) … per=1, isForVSnonLeafPTE=1, exception&#95;bits=(3, 4, 6, 15, 23)) resp=Response(data=7149521271121568207, nderr=0, error=0) sid=11 ready&#95;before=1 bp&#95;extra=3 hold=2<br>

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;random.py::test&#95;random&#95;req&#95;mask</summary>

- 设施自检：false；角色：random；场景标签：S-REQ-MASK
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-46; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-46.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-46.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-46; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028142142109572887 | not recorded |
| call | passed | 0.03875085501931608 | not recorded |
| teardown | passed | 0.02916452009230852 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：893/893；采集时截断：false）：seed=319755 S-REQ-MASK round=0 paddr=0xaf84d1b65a37 mask=0x4c6a expected=0x6a req=Request(nc=0, mmio=1, robIdx&#95;flag=0, robIdx&#95;value=71, robIdx&#95;isFormer=0, lqIdx … (see cases.json) … 9266, mask=24962, memBackTypeMM=1, isHyper=1, isForVSnonLeafPTE=1, exception&#95;bits=(3, 6, 7, 21)) resp=Response(data=102392544949168505, nderr=1, error=0) sid=8<br>

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;random.py::test&#95;random&#95;resp&#95;capture</summary>

- 设施自检：false；角色：random；场景标签：S-RESP-CAPTURE
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-47; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-47.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-47.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-47; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025063766865059733 | not recorded |
| call | passed | 0.0700800761114806 | not recorded |
| teardown | passed | 0.28889011102728546 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：1642/1642；采集时截断：false）：seed=319755 S-RESP-CAPTURE round=0 req=Request(nc=0, mmio=1, robIdx&#95;flag=0, robIdx&#95;value=124, robIdx&#95;isFormer=0, lqIdx&#95;flag=1, lqIdx&#95;value=30, vaddr=91359702534 … (see cases.json) … 92, mask=62611, memBackTypeMM=1, isHyper=1, isForVSnonLeafPTE=1, exception&#95;bits=(3, 23)) resp=Response(data=3976009800621411992, nderr=1, error=0) sid=1 hold=1<br>

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;random.py::test&#95;random&#95;resp&#95;dup</summary>

- 设施自检：false；角色：random；场景标签：S-RESP-DUP
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-48; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-48.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-48.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-48; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02289236383512616 | not recorded |
| call | passed | 0.034006515983492136 | not recorded |
| teardown | passed | 0.02520848880521953 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：930/930；采集时截断：false）：seed=319755 S-RESP-DUP round=0 req=Request(nc=0, mmio=1, robIdx&#95;flag=0, robIdx&#95;value=26, robIdx&#95;isFormer=0, lqIdx&#95;flag=0, lqIdx&#95;value=58, vaddr=914569587878109, … (see cases.json) … ption&#95;bits=(3, 7, 15, 21, 23)) first=Response(data=7532668116072110013, nderr=0, error=1) duplicate=Response(data=7629850692642176711, nderr=1, error=0) sid=12<br>

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;random.py::test&#95;random&#95;reuse&#95;after&#95;reset</summary>

- 设施自检：false；角色：random；场景标签：S-REUSE-AFTER-RESET
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-57; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-57.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-57.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-57; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020880903117358685 | not recorded |
| call | passed | 0.031962821958586574 | not recorded |
| teardown | passed | 0.025524118915200233 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：816/816；采集时截断：false）：seed=319755 S-REUSE-AFTER-RESET old req=Request(nc=1, mmio=0, robIdx&#95;flag=0, robIdx&#95;value=26, robIdx&#95;isFormer=0, lqIdx&#95;flag=0, lqIdx&#95;value=58, vaddr=91456958787 … (see cases.json) … 8, memBackTypeMM=1, isHyper=0, isForVSnonLeafPTE=0, exception&#95;bits=(6, 13, 15, 21, 23)) resp=Response(data=16529221897157372969, nderr=1, error=0) sid=7 hold=0<br>

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;random.py::test&#95;random&#95;reuse&#95;multi</summary>

- 设施自检：false；角色：random；场景标签：S-REUSE-MULTI
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-56; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-56.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-56.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-56; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02297800499945879 | not recorded |
| call | passed | 0.0448067388497293 | not recorded |
| teardown | passed | 0.025111660128459334 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：1237/1237；采集时截断：false）：seed=319755 S-REUSE-MULTI round=0 req=Request(nc=1, mmio=0, robIdx&#95;flag=0, robIdx&#95;value=71, robIdx&#95;isFormer=0, lqIdx&#95;flag=0, lqIdx&#95;value=106, vaddr=134590859646 … (see cases.json) … 12, memBackTypeMM=0, isHyper=0, isForVSnonLeafPTE=1, exception&#95;bits=(3, 7, 15, 21, 23)) resp=Response(data=9065268748392204323, nderr=1, error=1) sid=12 hold=0<br>

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;random.py::test&#95;random&#95;wake&#95;mmio</summary>

- 设施自检：false；角色：random；场景标签：S-WAKE-MMIO
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-50; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-50.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-50.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-50; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021287671057507396 | not recorded |
| call | passed | 0.03170095314271748 | not recorded |
| teardown | passed | 0.024105562129989266 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：803/803；采集时截断：false）：seed=319755 S-WAKE-MMIO round=0 req=Request(nc=0, mmio=1, robIdx&#95;flag=1, robIdx&#95;value=23, robIdx&#95;isFormer=0, lqIdx&#95;flag=0, lqIdx&#95;value=62, vaddr=258350738772127 … (see cases.json) … mask=14396, memBackTypeMM=1, isHyper=0, isForVSnonLeafPTE=1, exception&#95;bits=(3, 6, 7, 13, 15)) resp=Response(data=3747532786139334754, nderr=0, error=1) sid=13<br>

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;random.py::test&#95;random&#95;wake&#95;nc</summary>

- 设施自检：false；角色：random；场景标签：S-WAKE-NC
- 声明的原生种子：319755；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry; instance: main/dut-49; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
- 波形：[results/20261226T062846Z-f7e54754/waveforms/main/dut-49.fst](../results/20261226T062846Z-f7e54754/waveforms/main/dut-49.fst)；DUT：class: DUTUncacheEntry; instance: main/dut-49; package: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry&#95;continue/ut&#95;project/dut/UncacheEntry/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02217470994219184 | not recorded |
| call | passed | 0.03277527610771358 | not recorded |
| teardown | passed | 0.0764665431343019 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：799/799；采集时截断：false）：seed=319755 S-WAKE-NC round=0 req=Request(nc=1, mmio=0, robIdx&#95;flag=1, robIdx&#95;value=23, robIdx&#95;isFormer=0, lqIdx&#95;flag=0, lqIdx&#95;value=62, vaddr=258350738772127,  … (see cases.json) … mask=14396, memBackTypeMM=1, isHyper=0, isForVSnonLeafPTE=1, exception&#95;bits=(3, 6, 7, 13, 15)) resp=Response(data=3747532786139334754, nderr=0, error=1) sid=13<br>

</details>

### 运行来源与原始产物

- 记录的运行环境：python: /home/piyan/UCAgent-data-api/.venv/bin/python; toffee&#95;module: /home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.5.0; xcomm&#95;version: 2.1.0
- 记录的用例选择：keyword: ; markers: ; targets: tests
- 记录的退出码：0（不是硬件验收结论）
- 源码映射身份：files: 42; sha256: 5e8ae22e9cbd57278ef01e4275a291a8ddc8d63b02eb5674cbba2050f7c1fa93

回执和清单保留源码哈希与构建身份。请求种子或声明种子相同，不能证明不同版本的原生激励完全相同。

- [results/20261226T062846Z-f7e54754/cases.json](../results/20261226T062846Z-f7e54754/cases.json)
- [results/20261226T062846Z-f7e54754/junit.xml](../results/20261226T062846Z-f7e54754/junit.xml)
- [results/20261226T062846Z-f7e54754/manifest.json](../results/20261226T062846Z-f7e54754/manifest.json)
- [results/20261226T062846Z-f7e54754/receipt.json](../results/20261226T062846Z-f7e54754/receipt.json)
- [results/20261226T062846Z-f7e54754/stderr.log](../results/20261226T062846Z-f7e54754/stderr.log)
- [results/20261226T062846Z-f7e54754/stdout.log](../results/20261226T062846Z-f7e54754/stdout.log)

<!-- toffee-ut-summary:end -->
