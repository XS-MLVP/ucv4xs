
# StoreQueue 单元验证报告

<!-- toffee-ut-summary:start -->

## ToffeeUT 验证结果

**交付状态：FAIL**

- 本轮运行：[results/20261226T092150Z-d6c8e515](../results/20261226T092150Z-d6c8e515)
- 全量选择：true；请求种子：328285
- 工作区说明：[README.md](../../README.md)
- 机器摘要：[delivery-summary.json](delivery-summary.json)

用例按 pytest 精确节点 ID 统计。功能候选的筛选标签不证明已实现或已检查。退出码为 0、覆盖点命中或流程完成都不代表 DUT 硬件验收通过。

| 用例范围 | 总数 | 原始结果 |
|---|---:|---|
| 全部用例 | 58 | FAIL: 5; PASS: 53 |
| 功能候选 | 52 | FAIL: 5; PASS: 47 |
| 设施自检 | 6 | PASS: 6 |

### FG / FC / CK 验证进度

FG：13；FC：30；CK：30 （FAIL: 4; UNCERTAIN: 26）。

**已比较：108 / 108 个计划项（100.00%）** · FAIL: 5; PASS: 103。每个矩阵项只计一次，失败项仍计入。

| FG | FC | CK | 检查内容 | 已比较 / 计划 | 结果 | Toffee 覆盖 | 失败 CASE |
|---|---|---|---|---:|---|---|---|
| FG-CAPACITY | FC-CAP-DRAIN | CK-CAP-DRAIN | 所有已接受 UID 恰好完成一次并最终 sqEmpty 为真；统计排空拍数/外部公平假设并标出上界未确认；不得以超时上界替代完成义务。 完成义务：停止发射后所有已接受 UID 在公平下游有限窗口内各完成一次并最终 sqEmpty=1；不得以超时上界替代完成义务。 | 2 / 2 | UNCERTAIN | [StoreQueue.FG-CAPACITY / drain&#95;outcome](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-CAPACITY | FC-CAP-FULL | CK-CAP-FULL | 比较 full 置位/释放与容量账本及寄存延迟；full 时不越代发行/不丢事务；full 阈值与 SqPtr flags 未确认项保留 open 不强行定论。 完成义务：容量内已接受事务在有限窗口内全部完成且不越代、不丢失；full 阈值未确认项保留 open。 | 3 / 3 | UNCERTAIN | [StoreQueue.FG-CAPACITY / capacity&#95;boundary](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-CLK-RESET | FC-CLK-RESET | CK-CLK-RESET | 与独立复位合同/输入账本比较：复位后控制输出为初态、无旧 UID 输出，新 UID 恰好完成一次；未写入 payload 不比较。 完成义务：reset 生效后有限观察窗口内不得再出现旧 UID 的任何输出；新 UID 在合法事务与下游公平响应下完成一次并最终 sqEmpty=1，否则判为响应丢失或残留失败。 | 4 / 4 | UNCERTAIN | [StoreQueue.FG-CLK-RESET / reset&#95;context](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-CLK-RESET / reset&#95;outcome](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-CLK-RESET | FC-LEGAL-DOMAIN | CK-LEGAL-DOMAIN | 合法历史输出与独立预期比较；越域探针只核对不产生合同承诺，并和正常功能 FAIL 分开。 完成义务：合法历史下所有已接受 UID 在有限窗口内结清；越域探针单独终止，不并入正常完成义务。 | 1 / 1 | UNCERTAIN | [StoreQueue.FG-CLK-RESET / legal&#95;domain&#95;outcome](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-CONCURRENT | FC-CONCURRENT | CK-CONCURRENT | 按独立账本逐笔核对完成一次、顺序/许可/数据/forward/invalid 标记与最终排空；错误重放按合同判定，不用模型内部状态作刺激或答案。 完成义务：所有已接受 UID 在有限窗口内各完成一次并最终排空，顺序/许可/数据/forward/invalid 标记与独立账本一致。 | 3 / 3 | UNCERTAIN | [StoreQueue.FG-CONCURRENT / concurrent&#95;outcome](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-CONCURRENT / concurrent&#95;stream](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-CONCURRENT | FC-FAULT | CK-FAULT | 合法域比较独立不变量；若合法输入触发可观察错误保留普通 FAIL/反例；不可达条件需独立 producer 合同证据，否则保持 open/INCOMPLETE。 完成义务：合法域不变量持续成立或保留普通 FAIL 反例；不可达条件需独立 producer 合同证据，否则保持 open/INCOMPLETE。 | 1 / 1 | UNCERTAIN | [StoreQueue.FG-CONCURRENT / fault&#95;invariant](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-CREDIT | FC-CREDIT-MULTI | CK-CREDIT-MULTI | 独立 uop-flow 账本验证前序 flow 完成不会使虚拟项释放；仅最后 flow 真实释放后的反馈使虚拟项退休且无重复。 完成义务：多 flow uop 全部 flow 完成后虚拟项退休一次，后续 uop 在有限窗口内启动并完成。 | 3 / 3 | UNCERTAIN | [StoreQueue.FG-CREDIT / multi&#95;flow&#95;feedback](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-CREDIT | FC-CREDIT-PREFIX | CK-CREDIT-PREFIX | 独立信用账本计算每拍余额与前缀；T 拍 fire 的 credit T+1 才可用；普通消耗 1、特殊不消耗、连续前缀规则与 sqDeq 输出一致，无欠账/溢出。 完成义务：前缀内全部项在有限窗口内出队且 sqDeq 反馈完整，无欠账、溢出或永久停顿。 | 7 / 7 | UNCERTAIN | [StoreQueue.FG-CREDIT / credit&#95;phase](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-CREDIT / credit&#95;safety](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-CREDIT / credit&#95;source](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-DISPATCH | FC-DISPATCH-LANES | CK-DISPATCH-LANES | 按 lane 顺序与 needAlloc 过滤构造独立虚拟项账本，逐 flow 比较最终写/完成数量与顺序，并核对未入队 lane 无副作用。 完成义务：所有被接受 lane 的 flow 在有限窗口内各完成一次并最终 sqEmpty=1；未入队 lane 全程无副作用。 | 2 / 2 | UNCERTAIN | [StoreQueue.FG-DISPATCH / lane&#95;order](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-DISPATCH / lane&#95;pattern](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-DISPATCH | FC-DISPATCH-MULTIFLOW | CK-DISPATCH-MULTIFLOW | 独立 uop/flow 账本验证全部 flow 完成一次、虚拟项仅最后 flow 后退休；之前不得出现下一 uop 释放或缺失 flow。 完成义务：每个 uop 的全部 flow 在有限窗口内完成一次，虚拟项仅在最后 flow 真实释放后的反馈拍退休，无缺失 flow。 | 4 / 4 | UNCERTAIN | [StoreQueue.FG-DISPATCH / multiflow&#95;count](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-DISPATCH / multiflow&#95;retire](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-FORWARD | FC-FWD-MATCH | CK-FWD-MATCH | 独立年龄/字节范围/VA-PA 匹配模型选最年轻 older 候选；无匹配不得返回命中；multi-hit 仅全范围覆盖可安全转发，否则重放标记；零 CBO 可 … (see cases.json) … ，非零 CBO 不转发。 完成义务：每次查询在固定响应拍给出最年轻 older 候选的命中/重放结论；无匹配不得命中，multi-hit 不全覆盖必须标记重放。 | 7 / 7 | UNCERTAIN | [StoreQueue.FG-FORWARD / fwd&#95;match&#95;select](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-FORWARD / fwd&#95;match&#95;special](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-FORWARD | FC-FWD-OUT | CK-FWD-OUT | 独立字节提取/等待/PA 历史模型比较有效字节和 invalid 标记；VA/PA 候选集不一致必须 matchInvalid 要求重放，不得返回旧值完成。 完成义务：每次有效响应在固定拍给出完整字节/等待/重放结论，VA/PA 候选不一致必须 matchInvalid 而不得返回旧值完成。 | 4 / 4 | UNCERTAIN | [StoreQueue.FG-FORWARD / fwd&#95;out&#95;bytes](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-FORWARD / fwd&#95;out&#95;invalid](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-FORWARD | FC-FWD-PIPE | CK-FWD-PIPE | 独立两拍模型核对 s2Resp&#95;valid 相位与 s1Kill 清除；查询字段与独立存储历史比较响应字段；无 s1Resp 额外输出。 完成义务：每次未被 kill 的合法查询在固定两拍后恰好产生一次有效响应；被 kill 查询不产生响应，无 s1Resp 额外输出。 | 3 / 3 | UNCERTAIN | [StoreQueue.FG-FORWARD / fwd&#95;pipe&#95;kill](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-FORWARD / fwd&#95;pipe&#95;timing](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-FORWARD / fwd&#95;pipe&#95;timing&#95;x&#95;kill](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-PERMIT | FC-PERMIT-COMMIT | CK-PERMIT-COMMIT | 比较每条目首次允许写/提交拍与许可边界；无许可拍不得出现写请求或释放，许可满足后按连续前缀推进。 完成义务：获许可条目在有限窗口内写出或提交一次；无许可拍不得出现写请求或释放。 | 2 / 2 | UNCERTAIN | [StoreQueue.FG-PERMIT / permit&#95;boundary](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-PERMIT / permit&#95;commit&#95;outcome](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-PERMIT | FC-PERMIT-SPECIAL | CK-PERMIT-SPECIAL | 独立账本验证普通项按许可写，特殊项仅在 ROB head 许可和完成响应后写回/释放，无顺序抢占。 完成义务：普通项与特殊项均在各自许可与响应完成后有限窗口内各写回或释放一次，无顺序抢占或遗留。 | 3 / 3 | UNCERTAIN | [StoreQueue.FG-PERMIT / special&#95;complete](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-PERMIT / special&#95;permit&#95;order](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-READY | FC-READY-STA | CK-READY-STA | 独立输入历史生成每槽 addr/data 有效性与 byteMask/data（CBO.zero 为零），比较 ready 推进和写出数据/mask/PA；tl … (see cases.json) …  不置 addrValid。 完成义务：所有合法写入槽在有限窗口内按 ready 推进并写出正确数据/mask/PA；tlbMiss 不置 addrValid。 | 4 / 4 | UNCERTAIN | [StoreQueue.FG-READY / sta&#95;attr](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-READY / sta&#95;outcome](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-READY / sta&#95;write](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-READY | FC-READY-VEC | CK-READY-VEC | 按寄存器相位核对位图与独立逐槽有效账本；指针停在首个洞，补洞后按连续前缀推进且不越界。 完成义务：补洞后前缀在有限窗口内推进至 physicalUpper 且不越界，指针/位图与独立账本一致。 | 3 / 3 | UNCERTAIN | [StoreQueue.FG-READY / ready&#95;bitmap&#95;phase](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-READY / ready&#95;hole](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-READY / ready&#95;ptr&#95;bounds](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-RECOVER | FC-RECOVER-PROTO | CK-RECOVER-PROTO | 独立恢复模型/合同比较幸存前缀与取消后缀、sqRedirectPtr 指向胜利 tail、stall 有效期间 ptr 有效、redirect 拍不入队、连续恢 … (see cases.json) …  完成义务：恢复在有限拍内结束且 stall 落下，sqRedirectPtr 指向胜利 tail，redirect 拍不入队；精确拍数待合同确认标 open。 | 3 / 3 | UNCERTAIN | [StoreQueue.FG-RECOVER / recover&#95;proto](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-RECOVER / redirect&#95;context](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-RECOVER | FC-RECOVER-REUSE | CK-RECOVER-REUSE | 独立取消/新 owner 账本验证取消项无任何 ghost 副作用、幸存 committed 项保持、恢复完成后同槽新 UID 恰好完成一次；未完成见证标为未验证。 完成义务：取消项在观察窗口内无任何 ghost 副作用；恢复完成后同槽新 UID 在有限窗口内恰好完成一次。 | 4 / 4 | UNCERTAIN | [StoreQueue.FG-RECOVER / recover&#95;reuse](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-RECOVER | FC-RECOVER-UQ | CK-RECOVER-UQ | 独立 2 项队列 + 取消模型比较保留/取消集合、enqPtr 回收、ready=0（redirect 拍）、幸存顺序与新复用第二页 PA；已取消第二页不得再被 forward 命中。 完成义务：取消集合在 redirect 后不再入队或命中，幸存项按序释放，回收后的槽在有限窗口内可复用并给出正确第二页 PA。 | 5 / 5 | UNCERTAIN | [StoreQueue.FG-RECOVER / recover&#95;uq](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-RETIRE | FC-RETIRE-EMPTY | CK-RETIRE-EMPTY | 中间态 sqEmpty 必须为 false；真实 fire 前旧数据保持且无复用覆盖；fire 后与独立账本比较指针/empty 变化。 完成义务：真实 fire 后下一拍指针与 empty 按独立账本更新，全部条目结清后 sqEmpty=1；fire 前旧数据保持。 | 3 / 3 | UNCERTAIN | [StoreQueue.FG-RETIRE / retire&#95;empty&#95;state](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-RETIRE / retire&#95;empty&#95;transition](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-RETIRE | FC-RETIRE-ONCE | CK-RETIRE-ONCE | 每个接受 flow 的完成计数恰好 1，无重复写/写回/释放，取消项永不完成，完成后无再次输出。 完成义务：每个接受 flow 恰好完成一次，取消项永不完成；观察窗口结束时无未结清 UID 或重复完成。 | 3 / 3 | FAIL | [StoreQueue.FG-RETIRE / completion&#95;balance](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-RETIRE / completion&#95;events](../results/20261226T092150Z-d6c8e515/coverage.html) | [BUG-001-CASE-006](bugs/open/BUG-001-CASE-006-%E8%B7%A816B%E9%AB%98%E6%AE%B5%E5%85%88%E4%BA%8E%E4%BD%8E%E6%AE%B5%E7%81%AB/report.md) |
| FG-SPECIAL | FC-SPECIAL-CBO | CK-SPECIAL-CBO | 独立状态机比较先 flush/drain、非 zero 的 DCache opcode/对齐地址/一次请求、resp denied/corrupt 映射到 ex … (see cases.json) …  在有限窗口内完成各自 flush/req/resp/writeBack 序列一次，denied/corrupt 保持至 WB fire；不产生意外普通写数据。 | 5 / 5 | FAIL | [StoreQueue.FG-SPECIAL / cbo&#95;backpressure](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-SPECIAL / cbo&#95;sequence](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-SPECIAL / cbo&#95;type](../results/20261226T092150Z-d6c8e515/coverage.html) | [BUG-002-CASE-003](bugs/open/BUG-002-CASE-003-CBO%E5%BC%82%E5%B8%B8%E4%BD%8D%E5%9C%A8WB%E5%89%8D%E6%B8%85%E9%9B%B6/report.md) |
| FG-SPECIAL | FC-SPECIAL-EXC | CK-SPECIAL-EXC | 独立异常账本验证异常项不产生 Sbuffer/Uncache/DCache 写、不满足普通 commit、已导出字段与来源一致并保持到真实 fire；未导出字段标为未验证。 完成义务：异常项在有限窗口内经已导出字段写回或报告一次且不产生写副作用；未导出字段保持未验证。 | 3 / 3 | FAIL | [StoreQueue.FG-SPECIAL / exc&#95;report](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-SPECIAL / exc&#95;side&#95;effect](../results/20261226T092150Z-d6c8e515/coverage.html) | [BUG-003-CASE-005](bugs/open/BUG-003-CASE-005-%E5%BC%82%E5%B8%B8%E9%A1%B9%E4%B8%8D%E4%BA%A7%E7%94%9FWB%E6%8A%A5%E5%91%8A/report.md), [BUG-003-CASE-006](bugs/open/BUG-003-CASE-006-%E5%BC%82%E5%B8%B8%E9%A1%B9%E8%83%8C%E5%8E%8B%E4%B8%8B%E6%97%A0%E5%BC%82%E5%B8%B8%E6%8A%A5%E5%91%8A/report.md) |
| FG-SPECIAL | FC-SPECIAL-NC | CK-SPECIAL-NC | 独立状态机比较 req 字段/一次请求、NC 在 idResp(!2lq) 结束、MMIO 在 resp 后 WB、背压保持与 mmioBusy；不把缺失响应错 … (see cases.json) … p(!is2lq) 后有限窗口内释放一次，MMIO 在 resp 后经 writeBack fire 完成一次；背压下 valid/bits 保持，无重复请求。 | 4 / 4 | UNCERTAIN | [StoreQueue.FG-SPECIAL / uncache&#95;completion](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-SPECIAL / uncache&#95;req](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-SPECIAL | FC-SPECIAL-WB | CK-SPECIAL-WB | 背压期间 valid/bits 稳定直至 ready 握手且仅完成一次；exceptionInfo 与 WB 同轮一致；forceWrite 置位/保持/清除符 … (see cases.json) … en）。 完成义务：背压解除后有限窗口内恰好完成一次 writeBack，exceptionInfo 同轮一致；forceWrite 阈值未定项保持 open。 | 4 / 4 | UNCERTAIN | [StoreQueue.FG-SPECIAL / wb&#95;complete](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-SPECIAL / wb&#95;forcewrite](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-SPECIAL / wb&#95;hold](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-SPECIAL / wb&#95;sync](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-WRITE | FC-WRITE-SBUF | CK-WRITE-SBUF | 独立按输入 store 原始字节/地址构造期望对齐 data/mask/addr/vaddr/wline；逐 fire 比较，背压期间 valid/payloa … (see cases.json) … 于端口 0，实际 fire 前不推进释放。 完成义务：每个普通 store 在有限窗口内完成一次写请求并释放；背压期间不丢失、不重复，端口 1 不先于端口 0。 | 4 / 4 | FAIL | [StoreQueue.FG-WRITE / sbuf&#95;backpressure](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-WRITE / sbuf&#95;release](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-WRITE / sbuf&#95;req&#95;fire](../results/20261226T092150Z-d6c8e515/coverage.html) | [BUG-001-CASE-005](bugs/open/BUG-001-CASE-005-%E7%AB%AF%E5%8F%A31%E5%85%88%E4%BA%8E%E7%AB%AF%E5%8F%A30%E7%81%AB/report.md) |
| FG-WRITE | FC-WRITE-SPLIT | CK-WRITE-SPLIT | 独立按页/16B 边界拆分原始字节，比较两段 PA/VA/mask/data 与顺序，第二页 PA 必须来自匹配 sqIdx 的 UQ 条目；wline 仅非跨 … (see cases.json) … 为 1。 完成义务：跨 16B/跨页项两段在有限窗口内按序各 fire 一次且仅产生一个普通 credit；第二页 PA 来自匹配 sqIdx 的 UQ 条目。 | 4 / 4 | UNCERTAIN | [StoreQueue.FG-WRITE / split&#95;case](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-WRITE / split&#95;credit](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-WRITE / write&#95;rotate](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-WRITE | FC-WRITE-UQ | CK-WRITE-UQ | 独立 2 项 FIFO 账本比较 ready 条件（!full、!redirect、sqIdx==addrReadyPtr）、头部顺序、取消/复用与第二页 PA … (see cases.json) … ect 当拍 ready 为低。 完成义务：2 项条目按顺序入队/出队/取消并在有限窗口内复用；redirect 当拍 ready 为低，已取消项不再影响输出。 | 5 / 5 | UNCERTAIN | [StoreQueue.FG-WRITE / uq&#95;cancel&#95;reuse](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-WRITE / uq&#95;order](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-WRITE / uq&#95;ready&#95;condition](../results/20261226T092150Z-d6c8e515/coverage.html) | — |
| FG-ZERO | FC-ZERO-SEQ | CK-ZERO-SEQ | 独立顺序账本验证零写先实际进入/消费、再等待 Sbuffer/UQ drain、最后才 WB/释放；wline 仅非跨 16B zero 置位；零写阶段不产生普通 credit 且不提前释放。 完成义务：零写在有限窗口内进入或被消费，flush/empty 完成后才 WB/释放一次；零写阶段无普通 credit。 | 5 / 5 | UNCERTAIN | [StoreQueue.FG-ZERO / zero&#95;sequence](../results/20261226T092150Z-d6c8e515/coverage.html), [StoreQueue.FG-ZERO / zero&#95;write](../results/20261226T092150Z-d6c8e515/coverage.html) | — |

<details><summary>CK-CAP-DRAIN · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-CAP-DRAIN-MIXED | M-CAP-DRAIN-ALL-ONCE | 停止发射后所有已接受 UID 各完成一次无丢失/重复 | planned | [C21](#case-21): PASS |
| S-CAP-DRAIN-MIXED | M-CAP-DRAIN-EMPTY | 公平下游消费下有限窗口内最终 io&#95;sqEmpty=1 且 full 释放后可再分配 | planned | [C21](#case-21): PASS |
| S-CAP-DRAIN-GAPS-DEFERRED | M-CAP-DRAIN-FORCE-GAP | forceWrite 助攻排空阈值与行为 | gap: ForceWriteUpper/Lower 参数缺失，forceWrite 精确阈值与助攻边界无法作为独立判据 | — |
| S-CAP-DRAIN-GAPS-DEFERRED | M-CAP-DRAIN-BOUND-GAP | 有界完成时间上界与公平性合同 | gap: 缺独立公平/有界完成合同；当前只要求有限公平窗口内全部结清，不以超时上界替代完成义务 | — |

</details>

<details><summary>CK-CAP-FULL · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-CAP-FULL-BOUNDARY | M-CAP-ACCEPTED-SETTLE | 容量内已接受事务全部完成且不越代、不丢失 | planned | [C22](#case-22): PASS |
| S-CAP-FULL-BOUNDARY | M-CAP-FULL-RELEASE-NEW | io&#95;sqFull 释放后新 UID 可继续分配并完成 | planned | [C22](#case-22): PASS |
| S-CAP-FULL-BOUNDARY | M-CAP-FULL-EMPTY-REL | io&#95;sqEmpty=VSQ空且PSQ空，io&#95;physicalUpperSqIdx 约束发行窗口 | planned | [C22](#case-22): PASS |
| S-CAP-THRESHOLD-DEFERRED | M-CAP-THRESHOLD-GAP | 63/64/127/128 精确 full 阈值与 SqPtr flags 语义 | gap: Parameters.scala/DefaultConfig 未提供且 RTL allowEnqueue&#95;REG&gt;8&&#35;x27;h80 与 Scala allowEnqueue&lt;=StoreQueueSize 表述不一致（basis open） | — |

</details>

<details><summary>CK-CLK-RESET · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RESET-IDLE | M-RESET-IDLE-CTRL | reset 期间/释放后控制输出为初态且无旧有效输出 | planned | [C44](#case-44): PASS |
| S-RESET-IDLE | M-RESET-IDLE-NEWUID | 复位后新 UID 完成一次并最终 sqEmpty=1 | planned | [C44](#case-44): PASS |
| S-RESET-ACTIVE | M-RESET-ACTIVE-NOLEAK | 活动/等待响应/WB 前态复位后旧 UID 不再产生输出 | planned | [C43](#case-43): PASS |
| S-RESET-ACTIVE | M-RESET-ACTIVE-NEWUID | 活动前态复位后新 UID 完成一次并结清 | planned | [C43](#case-43): PASS |
| S-RESET-ACTIVE | M-RESET-EXT-SYNC | 外部在途账本同步与复位最短宽度合同 | out-of-domain: 外部在途事务账本与复位同步语义由 LsqEnqCtrl/backend 承接，缺少独立复位合同 | — |

</details>

<details><summary>CK-LEGAL-DOMAIN · PASS: 1</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-LEGAL-HISTORY | M-LEGAL-HISTORY-SETTLE | 合法输入历史下公开输出与账本一致且全部 UID 结清 | planned | [C34](#case-34): PASS |
| S-LEGAL-HISTORY | M-LEGAL-PROBE-OOD | 越域/越代/非法字段探针不作正常功能反例 | out-of-domain: 越域端口压力由独立 producer 合同单列，不作为本层正常功能完成义务 | — |
| S-LEGAL-CONTRACT-DEFERRED | M-LEGAL-CONTRACT-GAP | producer/backend/ROB/StoreUnit 合法域合同确认 | gap: 缺少独立 producer/容量/恢复/物理窗口合同与参数定义，合法域仅按候选协议推断 | — |

</details>

<details><summary>CK-CONCURRENT · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-CONCURRENT-MIXED | M-CONCURRENT-ONCE | 所有已接受 UID 各完成一次且最终排空、无跨槽污染/残留 | planned | [C6](#case-6): PASS, [C7](#case-7): PASS, [C23](#case-23): PASS |
| S-CONCURRENT-MIXED | M-CONCURRENT-DATA-PERMIT | 顺序/许可/数据/forward/invalid 标记与独立 UID/地址/数据账本一致，错误可重放但不错值 | planned | [C6](#case-6): PASS, [C7](#case-7): PASS, [C23](#case-23): PASS |
| S-CONCURRENT-MIXED | M-CONCURRENT-SEED | 固定种子可复现且每层实际到达与比较被核对 | planned | [C23](#case-23): PASS |
| S-CONCURRENT-SPACE-DEFERRED | M-CONCURRENT-SPACE-GAP | 合法混合并发全空间穷举与公平性合同 | gap: 大空间用定向边界加固定种子分层抽样，合法 producer 编码/公平性合同仍 inferred/open，不声称穷举全集 | — |

</details>

<details><summary>CK-FAULT · PASS: 1</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FAULT-INVARIANTS | M-FAULT-LEGAL-INVARIANT | 合法域内公开输出不变量持续成立或保留普通 FAIL 反例 | planned | [C29](#case-29): PASS |
| S-FAULT-INVARIANTS | M-FAULT-ILLEGAL-PROBE | 非法域探针单列 | out-of-domain: 非法端口压力/越域探针不作正常功能反例，由独立 producer 合同单列且不计合法完成义务 | — |
| S-FAULT-UNREACHABLE-DEFERRED | M-FAULT-UNREACHABLE-GAP | 源码 XSError/assert 条件可达性与不可达证明 | gap: 生成 RTL 未保留断言/错误端口，缺独立断言失败语义与 producer 合同；不能以未触发当证明（basis open） | — |

</details>

<details><summary>CK-CREDIT-MULTI · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-CREDIT-MULTI-FLOW | M-CREDIT-MULTI-NOEARLY | 前序 flow 完成不提前产生虚拟释放反馈 | planned | [C24](#case-24): PASS |
| S-CREDIT-MULTI-FLOW | M-CREDIT-MULTI-RETIRE | 全部 flow 真实释放后虚拟 uop 恰好退休一次 | planned | [C24](#case-24): PASS |
| S-CREDIT-MULTI-FLOW | M-CREDIT-MULTI-NEXT | 后续虚拟 uop 退休后按序启动并完成 | planned | [C24](#case-24): PASS |

</details>

<details><summary>CK-CREDIT-PREFIX · PASS: 7</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-CREDIT-PREFIX-MIXED | M-CREDIT-ORDINARY | 普通完整 store 真实 fire 后产生并在出队消耗 1 credit | planned | [C25](#case-25): PASS |
| S-CREDIT-PREFIX-MIXED | M-CREDIT-SPECIAL-NOCONSUME | NC/MMIO/CBO/zero 不消耗 Sbuffer credit | planned | [C25](#case-25): PASS |
| S-CREDIT-PREFIX-MIXED | M-CREDIT-CROSS16-TAIL | 跨 16B 仅尾段 fire 产生 1 个普通 credit | planned | [C25](#case-25): PASS |
| S-CREDIT-PREFIX-MIXED | M-CREDIT-PHASE-T1 | T 拍 fire 的 credit 在 T+1 拍可用且无欠账/溢出 | planned | [C25](#case-25): PASS |
| S-CREDIT-PREFIX-MIXED | M-CREDIT-PREFIX-ONLY | 仅连续 ready 前缀出队且 sqDeq 反馈完整 | planned | [C25](#case-25): PASS |
| S-CREDIT-SPECIAL-ORDER | M-CREDIT-ORDER-BLOCKED | 旧普通请求背压未消费时年轻特殊项完成不得释放旧 SQ 或推进 sqDeqPtr | planned | [C26](#case-26): PASS |
| S-CREDIT-SPECIAL-ORDER | M-CREDIT-ORDER-HOLD | 旧普通请求载荷在背压期间保持至真实 fire | planned | [C26](#case-26): PASS |
| S-CREDIT-VECINACTIVE | M-CREDIT-VECINACTIVE-GAP | vecInactive 项不消耗 Sbuffer credit | gap: 生成 RTL 中 vecInactive 固定接 0 且无顶层端口（OBS-PSQ-ENTRY），无法动态构造与观察；需独立合同与导出 | — |

</details>

<details><summary>CK-DISPATCH-LANES · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-DISPATCH-SPARSE | M-DISPATCH-LANE-ORDER | valid&amp;needAlloc lane 按 lane 顺序压缩分配 | planned | [C3](#case-3): PASS, [C15](#case-15): PASS, [C28](#case-28): PASS |
| S-DISPATCH-SPARSE | M-DISPATCH-FILTER | valid=0 或 needAlloc=0 lane 无副作用 | planned | [C15](#case-15): PASS, [C28](#case-28): PASS |
| S-DISPATCH-SNAPSHOT-DEFERRED | M-DISPATCH-SNAPSHOT-GAP | numLsElem/reqEndPtr/robIdx 内部快照逐字段 | gap: 顶层无 enq.canAccept/resp 与内部快照端口（OBS-ENQ-ACCEPT），只能由下游 flow/完成间接核对，精确快照字段未直接观察 | — |
| S-DISPATCH-GATE | M-DISPATCH-GATE-GAP | allowEnqueue=0 或 redirect&#95;valid 当拍不入队 | gap: 顶层无 allowEnqueue/canAccept 端口且同拍 dispatch/redirect 被排除出正常合法流量；需独立 LsqEnqCtrl 合同确认可测前态 | — |

</details>

<details><summary>CK-DISPATCH-MULTIFLOW · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-DISPATCH-MULTIFLOW | M-MULTIFLOW-ZERO | numLsElem=0 不占物理槽 | planned | [C27](#case-27): PASS |
| S-DISPATCH-MULTIFLOW | M-MULTIFLOW-CONTIG | 多 flow 物理槽按 flow 顺序连续执行各完成一次 | planned | [C27](#case-27): PASS |
| S-DISPATCH-MULTIFLOW | M-MULTIFLOW-LAST-RETIRE | 虚拟 uop 仅最后 flow 真实释放后退休 | planned | [C27](#case-27): PASS |
| S-DISPATCH-MULTIFLOW | M-MULTIFLOW-EARLY-NO | 前序 flow 完成不得提前释放虚拟项或启动后续 uop | planned | [C27](#case-27): PASS |
| S-MULTIFLOW-BOUND-DEFERRED | M-MULTIFLOW-BOUND-GAP | numLsElem 上限边界与 SQ Multiple/SnapshotInterval 参数 | gap: Parameters.scala/DefaultConfig 未提供，多 flow 上限与 SnapshotInterval 参数保持 open | — |

</details>

<details><summary>CK-FWD-MATCH · PASS: 7</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FWD-MATCH-ORDER | M-FWD-MATCH-YOUNGEST | 只在 older 有效重叠候选中选最年轻候选 | planned | [C16](#case-16): PASS, [C30](#case-30): PASS |
| S-FWD-MATCH-ORDER | M-FWD-MATCH-NOHIT | 无匹配/无效/年轻/无重叠/越窗口候选不返回命中 | planned | [C16](#case-16): PASS, [C30](#case-30): PASS |
| S-FWD-MATCH-ORDER | M-FWD-MATCH-MULTI-REPLAY | 多候选不全覆盖 load 范围时标 matchInvalid/forwardInvalid 要求重放 | planned | [C30](#case-30): PASS |
| S-FWD-MATCH-ORDER | M-FWD-MATCH-WRAP | 回绕 flag 下 older 条目域与候选选择正确 | planned | [C30](#case-30): PASS |
| S-FWD-MATCH-SPECIAL | M-FWD-MATCH-CBO | CBO.zero 可转发数据而非 zero CBO 不得转发数据 | planned | [C31](#case-31): PASS |
| S-FWD-MATCH-SPECIAL | M-FWD-MATCH-UQ-SECOND | UQ 有效第二页参与匹配且已取消条目不命中 | planned | [C31](#case-31): PASS |
| S-FWD-MATCH-SPECIAL | M-FWD-MATCH-CROSS16 | cross16Byte 同 16B/下一 16B 与页内偏移匹配正确 | planned | [C31](#case-31): PASS |

</details>

<details><summary>CK-FWD-OUT · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FWD-OUT-PA-DATA | M-FWD-OUT-BYTES | forwardData/Mask 按 offset/size 旋转且只返回有效字节 | planned | [C4](#case-4): PASS, [C32](#case-32): PASS |
| S-FWD-OUT-PA-DATA | M-FWD-OUT-DATAINV | 选中项缺 dataValid 时 dataInvalid 报告对应 SqPtr | planned | [C32](#case-32): PASS |
| S-FWD-OUT-PA-DATA | M-FWD-OUT-ADDRINV | strict 等待未就绪旧项或 waitSqIdx 未就绪/越界时 addrInvalid 报告等待 SqPtr | planned | [C32](#case-32): PASS |
| S-FWD-OUT-PA-DATA | M-FWD-OUT-PA-MISMATCH | VA/PA 候选不一致必须 matchInvalid 要求重放不得返回旧值 | planned | [C32](#case-32): PASS |

</details>

<details><summary>CK-FWD-PIPE · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FWD-PIPE-TIMING | M-FWD-PIPE-PHASE | s0Req.valid 后第 2 个上升沿产生一次 s2Resp&#95;valid 且字段同拍 | planned | [C1](#case-1): PASS, [C33](#case-33): PASS |
| S-FWD-PIPE-TIMING | M-FWD-PIPE-KILL | s1Kill 撤销对应响应且被 kill 查询无响应 | planned | [C33](#case-33): PASS |
| S-FWD-PIPE-TIMING | M-FWD-PIPE-BACK2BACK | 连续查询与间隔下每笔未被 kill 查询在固定两拍各响应一次 | planned | [C33](#case-33): PASS |
| S-FWD-PIPE-NOS1RESP-DEFERRED | M-FWD-PIPE-NOS1RESP-GAP | 无 s1Resp 额外输出 | gap: 顶层接口无 s1Resp 端口，无对应可观察输出；只能以 s2Resp 每次查询至多一次有效响应佐证 | — |

</details>

<details><summary>CK-PERMIT-COMMIT · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-PERMIT-COMMIT-BOUNDARY | M-PERMIT-NOWRITE | 未获许可/未就绪条目不得请求写出或释放 | planned | [C35](#case-35): PASS |
| S-PERMIT-COMMIT-BOUNDARY | M-PERMIT-PREFIX-COMPLETE | 许可满足后连续前缀按序各写出/提交一次 | planned | [C35](#case-35): PASS |
| S-PERMIT-WIDTH-DEFERRED | M-PERMIT-WIDTH-GAP | commitPtr 每拍最多 4 项的内部宽度 | gap: committed/allValid 与 commitPtr 未导出（OBS-PSQ-ENTRY），无法直接断言每拍 4 项内部推进；只能由公开写出时序间接约束 | — |

</details>

<details><summary>CK-PERMIT-SPECIAL · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-PERMIT-SPECIAL | M-PERMIT-SPECIAL-NOEARLY | 特殊项不得因普通项提前退休而被提前消费 | planned | [C36](#case-36): PASS |
| S-PERMIT-SPECIAL | M-PERMIT-SPECIAL-WB | 特殊项仅在 ROB head 许可与响应完成后写回/释放 | planned | [C36](#case-36): PASS |
| S-PERMIT-SPECIAL | M-PERMIT-SPECIAL-COMPLETE | 普通与特殊项各按许可完成一次无抢占遗留 | planned | [C36](#case-36): PASS |

</details>

<details><summary>CK-READY-STA · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-READY-STA-WRITE | M-READY-STA-DATA | STA isLastRequest&amp;&amp;!tlbMiss 置 addrValid 且 STD 写入数据与写出 data/mask/PA 正确 | planned | [C38](#case-38): PASS |
| S-READY-STA-WRITE | M-READY-STA-TLBMISS | tlbMiss 或 isLastRequest=0 不置 addrValid 且不提前写 | planned | [C38](#case-38): PASS |
| S-READY-STA-ATTR | M-READY-STA-RE-PAIR | storeAddrInRe 与前拍 STA 配对写入 nc/mmio/memBackTypeMM/hasException/isLastRequest | planned | [C37](#case-37): PASS |
| S-READY-STA-ATTR | M-READY-STA-ATTR | cross16Byte/isCbo 与同槽重试状态在后续写出/forward/异常中一致 | planned | [C37](#case-37): PASS |

</details>

<details><summary>CK-READY-VEC · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-READY-VEC-HOLE | M-READY-VEC-HOLE | ready 前缀洞阻断后续项且补洞后连续推进 | planned | [C17](#case-17): PASS, [C39](#case-39): PASS |
| S-READY-VEC-HOLE | M-READY-VEC-BITMAP-PHASE | 64 位 ready 位图按 GatedValidRegNext 一拍相位反映逐槽有效 | planned | [C39](#case-39): PASS |
| S-READY-VEC-HOLE | M-READY-VEC-WRAP | 指针可跨物理窗口回绕推进且不越过 physicalUpper/enqPtr 或低于 deqPtr | planned | [C39](#case-39): PASS |

</details>

<details><summary>CK-RECOVER-PROTO · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RECOVER-PROTO-TRANSITION | M-RECOVER-STALL-PTR | 恢复期间 sqRecoverStall 高且 sqRedirectPtr valid 时 stall 高 | planned | [C40](#case-40): PASS |
| S-RECOVER-PROTO-TRANSITION | M-RECOVER-WIN-TAIL | sqRedirectPtr 指向幸存前缀后的胜利尾且恢复结束 stall 落下 | planned | [C40](#case-40): PASS |
| S-RECOVER-PROTO-TRANSITION | M-RECOVER-CONSECUTIVE | 连续 redirect 重启/保持恢复且不丢事件 | planned | [C40](#case-40): PASS |
| S-RECOVER-PROTO-GAP-DEFERRED | M-RECOVER-LEVEL-GAP | level/isFormer 精确取消边界 | gap: 缺少独立 redirect 协议与 VirtualStoreQueue.scala 源码，level/isFormer 精确边界无法独立确定；取得后补样本 | — |
| S-RECOVER-PROTO-GAP-DEFERRED | M-RECOVER-TIMING-GAP | 恢复 release/walk 精确拍数与 ptr 有效拍 | gap: 设计规格 FC-RECOVER-PROTO basis open，恢复状态机拍数待独立合同与动态核对；当前仅检查 stall/ptr 协议不变量 | — |
| S-RECOVER-PROTO-GAP-DEFERRED | M-RECOVER-NOENQ-GAP | redirect 有效当拍不入队 | gap: 同拍 dispatch 与 redirect 不属于 FC-LEGAL-DOMAIN 合法正常流量；需独立 LsqEnqCtrl/redirect 合同确认是否允许该探针 | — |

</details>

<details><summary>CK-RECOVER-REUSE · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RECOVER-REUSE-SAME-SLOT | M-RECOVER-NOGHOST | 取消项不再产生写/写回/forward 命中或完成副作用 | planned | [C41](#case-41): PASS |
| S-RECOVER-REUSE-SAME-SLOT | M-RECOVER-SURVIVOR | 幸存已 committed 项保持数据/许可并完成一次 | planned | [C41](#case-41): PASS |
| S-RECOVER-REUSE-SAME-SLOT | M-RECOVER-SAME-SLOT | 恢复后同槽新 UID 恰好完成一次 | planned | [C41](#case-41): PASS |
| S-RECOVER-REUSE-SAME-SLOT | M-RECOVER-FWD-NOHIT | 取消项不再被 forward s2Resp 命中 | planned | [C41](#case-41): PASS |
| S-RECOVER-REISSUE-DEFERRED | M-RECOVER-REISSUE-GAP | 合法重发新 UID 规则与新旧 owner 绑定合同 | gap: 设计规格 FC-RECOVER-REUSE basis open，缺独立恢复/合法上游重发规则与同槽 owner 绑定合同 | — |

</details>

<details><summary>CK-RECOVER-UQ · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RECOVER-UQ-CANCEL | M-RECOVER-UQ-READY0 | redirect 当拍 unalignQueueReq ready=0 | planned | [C42](#case-42): PASS |
| S-RECOVER-UQ-CANCEL | M-RECOVER-UQ-CANCEL-FLAGS | 按 sqIdx/redirectPtr 含 first/second flag 取消 &gt;= 项并回收 enqPtr | planned | [C42](#case-42): PASS |
| S-RECOVER-UQ-CANCEL | M-RECOVER-UQ-SURVIVOR-ORDER | 未取消项保持顺序且 deq fire 释放 head | planned | [C42](#case-42): PASS |
| S-RECOVER-UQ-CANCEL | M-RECOVER-UQ-REUSE-PA | 回收槽复用后第二页 PA 正确 | planned | [C42](#case-42): PASS |
| S-RECOVER-UQ-CANCEL | M-RECOVER-UQ-FWD-NOHIT | 已取消第二页不再被 forward 命中 | planned | [C42](#case-42): PASS |

</details>

<details><summary>CK-RETIRE-EMPTY · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RETIRE-EMPTY-MID | M-RETIRE-EMPTY-MID | VSQ 已退休而 PSQ 未 fire 中间态 sqEmpty=false | planned | [C45](#case-45): PASS |
| S-RETIRE-EMPTY-MID | M-RETIRE-EMPTY-HOLD | 真实 fire 前旧数据/载荷保持不被覆盖 | planned | [C45](#case-45): PASS |
| S-RETIRE-EMPTY-MID | M-RETIRE-EMPTY-AFTER-FIRE | 真实 fire 后下一拍指针/empty 更新且全部结清后 sqEmpty=1 | planned | [C45](#case-45): PASS |
| S-RETIRE-EMPTY-MID | M-RETIRE-EMPTY-VISIBILITY | 下游真实存储可见性 | out-of-domain: Sbuffer/Cache/Uncache 实际存储可见性由上层承接，不在本层闭合 | — |

</details>

<details><summary>CK-RETIRE-ONCE · FAIL: 1; PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RETIRE-ONCE-MIXED | M-RETIRE-ONCE-EXACT | 每个接受 flow 恰好完成一次（跨 16B 两段算一次） | planned | [C46](#case-46): PASS, [C47](#case-47): FAIL |
| S-RETIRE-ONCE-MIXED | M-RETIRE-ONCE-NODUP | 无重复释放/写/写回且取消项无输出 | planned | [C46](#case-46): PASS |
| S-RETIRE-ONCE-MIXED | M-RETIRE-ONCE-NOEXTRA | 观察窗口结束无额外 UID 输出或未结清 UID | planned | [C46](#case-46): PASS |

</details>

<details><summary>CK-SPECIAL-CBO · FAIL: 1; PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-SPECIAL-CBO-FLOW | M-CBO-FLUSH | CBO 先发 sbufferCtrl.req.flush 并等待 resp.empty 与 EnterSbufferQueue empty | planned | [C49](#case-49): PASS |
| S-SPECIAL-CBO-FLOW | M-CBO-TYPES | clean/flush/inval 各发一次 DCache req(opcode=cboType,对齐 PA) 并等待 resp 后 WB | planned | [C49](#case-49): PASS |
| S-SPECIAL-CBO-FLOW | M-CBO-DCACHE-ERR | DCache resp denied/corrupt 映射为 accessFault/hardwareError 并保持至 WB fire | planned | [C48](#case-48): FAIL |
| S-SPECIAL-CBO-FLOW | M-CBO-BACKPRESSURE | flush/req/resp/WB 背压期间 valid/bits 保持且各完成一次 | planned | [C49](#case-49): PASS |
| S-SPECIAL-CBO-FLOW | M-CBO-NO-ORDINARY-DATA | 非 zero CBO 不产生普通 Sbuffer 数据写且 zero 不向 DCache 发 req | planned | [C49](#case-49): PASS |
| S-CBO-TLBMISS-DEFERRED | M-CBO-TLBMISS-GAP | CBO 在 TLB miss 下的行为 | gap: 验证侧文档登记 CBO TLB miss 缺独立合同；当前无法定义合法输入与独立判据，需取得 CBO TLB miss 合同 | — |

</details>

<details><summary>CK-SPECIAL-EXC · FAIL: 2; PASS: 1</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-SPECIAL-EXC-ITEM | M-EXC-NO-WRITE | hasException 项不产生 Sbuffer/Uncache/DCache 写请求或数据副作用 | planned | [C51](#case-51): PASS |
| S-SPECIAL-EXC-ITEM | M-EXC-REPORT | 已导出 exceptionInfo/writeBack 字段与来源一致并保持至真实 fire | planned | [C51](#case-51): FAIL |
| S-SPECIAL-EXC-ITEM | M-EXC-HOLD | writeBack 背压下异常位保持且异常项恰好报告/写回一次 | planned | [C50](#case-50): FAIL |
| S-EXC-GAP-FIELDS-DEFERRED | M-EXC-GAP-FIELDS | gpaddr/向量元数据/vaNeedExt/isForVSnonLeafPTE/uopIdx/vl/vstart 异常字段 | gap: 生成顶层 io&#95;exceptionInfo 仅导出 valid/robIdx/exceptionVec&#95;7,19/vaddr/isHyper，缺失字段（OBS-EXC-META）无端口观察且缺 ExceptionInfoGen/ROB 消费者合同 | — |

</details>

<details><summary>CK-SPECIAL-NC · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-SPECIAL-NC-FLOW | M-SPECIAL-NC-FIELDS | NC/MMIO 请求字段正确且不写 Sbuffer、mmioBusy 随请求有效 | planned | [C52](#case-52): PASS |
| S-SPECIAL-NC-FLOW | M-SPECIAL-NC-IDRESP | NC 在 idResp(!is2lq) 后结束并释放一次且不重复发请求 | planned | [C52](#case-52): PASS |
| S-SPECIAL-NC-FLOW | M-SPECIAL-NC-IS2LQ-NOISE | idResp(is2lq=1) 与响应噪声不被误当完成，响应只消费一次 | planned | [C52](#case-52): PASS |
| S-SPECIAL-NC-FLOW | M-SPECIAL-MMIO-WB | MMIO/IO 等待 resp 后经 writeBack fire 完成一次且背压保持 | planned | [C52](#case-52): PASS |
| S-SPECIAL-NC-ERR-DEFERRED | M-SPECIAL-NC-ERR-GAP | Uncache idResp mid/nc 匹配与 resp corrupt/denied 错误处理 | gap: 生成顶层/DeqModule 仅有 idResp.valid/is2lq 与 resp.valid，无 mid/nc/corrupt/denied 端口（OBS-UNCACHE-RESP）；缺独立 UncacheBuffer 合同与导出 | — |

</details>

<details><summary>CK-SPECIAL-WB · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-SPECIAL-WB-BACKPRESSURE | M-WB-HOLD | writeBack/exceptionInfo 背压期间 valid/bits 稳定 | planned | [C18](#case-18): PASS, [C53](#case-53): PASS |
| S-SPECIAL-WB-BACKPRESSURE | M-WB-ONCE | 背压解除后 writeBack 恰好完成一次且不提前释放/重复 | planned | [C18](#case-18): PASS, [C53](#case-53): PASS |
| S-SPECIAL-WB-BACKPRESSURE | M-WB-EXC-SYNC | exceptionInfo 与 writeBack 同轮有效且字段一致 | planned | [C18](#case-18): PASS, [C53](#case-53): PASS |
| S-SPECIAL-WB-BACKPRESSURE | M-WB-REQ-HOLD | toUncacheBuffer/toDCache 请求在背压下 valid/bits 保持且不改变已完成结果 | planned | [C18](#case-18): PASS, [C53](#case-53): PASS |
| S-WB-FORCEWRITE-DEFERRED | M-WB-FORCEWRITE-GAP | forceWrite 精确阈值与置位/保持/清除条件 | gap: 缺少 ForceWriteUpper/Lower 参数定义（RTL &gt;8&&#35;x27;h3B/&gt;8&&#35;x27;h36 保持），只能观察现象不能断言精确阈值；需参数合同 | — |

</details>

<details><summary>CK-WRITE-SBUF · FAIL: 1; PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WRITE-SBUF-BASE | M-WRITE-SBUF-DATA | 对齐 data/mask/addr/vaddr/wline 与原始字节旋转模型一致 | planned | [C5](#case-5): PASS, [C19](#case-19): PASS, [C54](#case-54): PASS |
| S-WRITE-SBUF-BASE | M-WRITE-SBUF-BACKPRESSURE | Sbuffer 背压期间 valid/payload 稳定不丢失不重复 | planned | [C54](#case-54): PASS |
| S-WRITE-SBUF-BASE | M-WRITE-SBUF-PORT-ORDER | 端口 1 不先于端口 0 fire | planned | [C55](#case-55): FAIL |
| S-WRITE-SBUF-BASE | M-WRITE-SBUF-FIRE-RELEASE | 仅真实 valid&amp;ready fire 推进 deq/credit 并释放一次 | planned | [C54](#case-54): PASS |

</details>

<details><summary>CK-WRITE-SPLIT · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WRITE-SPLIT-BOUNDARY | M-WRITE-SPLIT-ROTATE | 按 vaddr 低 4 位旋转 data/mask 且连续向量 byteMask 正确 | planned | [C56](#case-56): PASS |
| S-WRITE-SPLIT-BOUNDARY | M-WRITE-SPLIT-16B | 跨 16B 拆成低/高两段各 fire 一次且产生单个 credit | planned | [C8](#case-8): PASS, [C20](#case-20): PASS, [C56](#case-56): PASS |
| S-WRITE-SPLIT-BOUNDARY | M-WRITE-SPLIT-PAGE | 跨页第二页 PA 来自匹配 sqIdx 的 UQ 条目否则 paddrHigh+16 | planned | [C8](#case-8): PASS, [C20](#case-20): PASS, [C56](#case-56): PASS |
| S-WRITE-SPLIT-BOUNDARY | M-WRITE-SPLIT-WLINE | wline 仅在非跨 16B CBO.zero 置位 | planned | [C8](#case-8): PASS, [C20](#case-20): PASS, [C56](#case-56): PASS |
| S-WRITE-SPLIT-BOUNDARY | M-WRITE-SPLIT-VISIBILITY | UQ 释放后第二页整核可见性 | out-of-domain: IWL-UQ-SECOND-PAGE 可见性由 Sbuffer/DCache/上层承接，本层只验证第二页请求内容与 PA | — |

</details>

<details><summary>CK-WRITE-UQ · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WRITE-UQ-FIFO | M-WRITE-UQ-READY | ready 条件为 !full、!redirect&#95;valid 且 sqIdx==addrReadyPtr | planned | [C57](#case-57): PASS |
| S-WRITE-UQ-FIFO | M-WRITE-UQ-REDIRECT-READY0 | redirect 当拍 unalignQueueReq ready=0 | planned | [C57](#case-57): PASS |
| S-WRITE-UQ-FIFO | M-WRITE-UQ-ORDER | 2 项按入队顺序 head 输出且 deq fire 才出队 | planned | [C57](#case-57): PASS |
| S-WRITE-UQ-FIFO | M-WRITE-UQ-CANCEL | redirect 按 sqIdx/flag 取消 &gt;=redirectPtr 项并回收 enqPtr | planned | [C57](#case-57): PASS |
| S-WRITE-UQ-FIFO | M-WRITE-UQ-REUSE | 取消后槽可复用并给出正确第二页 PA，已取消项不影响输出 | planned | [C57](#case-57): PASS |

</details>

<details><summary>CK-ZERO-SEQ · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ZERO-ORDER | M-ZERO-WRITE-FIRST | CBO.zero 先将全零 wline=1 零写实际进入/接受后转 flush | planned | [C58](#case-58): PASS |
| S-ZERO-ORDER | M-ZERO-WLINE | 零写 wline 仅非跨 16B CBO.zero 置位且 mask/data 全零 | planned | [C58](#case-58): PASS |
| S-ZERO-ORDER | M-ZERO-FLUSH-THEN-WB | 等待 resp.empty 与 EnterSbufferQueue empty 后才 WB/释放一次 | planned | [C58](#case-58): PASS |
| S-ZERO-ORDER | M-ZERO-NOCREDIT | 零写阶段不产生普通 Sbuffer credit 且 sqDeqPtr 不提前移动 | planned | [C58](#case-58): PASS |
| S-ZERO-ORDER | M-ZERO-OLD-RESIDENT | 老普通项驻留 Sbuffer 时零写顺序不越序 | planned | [C58](#case-58): PASS |

</details>

### 验证范围与证据缺口

- 依据未确认的需求: FC-CLK-RESET, FC-LEGAL-DOMAIN, FC-DISPATCH-LANES, FC-DISPATCH-MULTIFLOW, FC-PERMIT-COMMIT, FC-PERMIT-SPECIAL, FC-RETIRE-EMPTY, FC-RETIRE-ONCE, FC-CREDIT-PREFIX, FC-CREDIT-MULTI, FC-READY-STA, FC-READY-VEC, FC-WRITE-SBUF, FC-WRITE-SPLIT, FC-WRITE-UQ, FC-FWD-PIPE, FC-FWD-MATCH, FC-FWD-OUT, FC-SPECIAL-NC, FC-SPECIAL-CBO, FC-SPECIAL-EXC, FC-SPECIAL-WB, FC-ZERO-SEQ, FC-RECOVER-PROTO, FC-RECOVER-REUSE, FC-RECOVER-UQ, FC-CAP-FULL, FC-CAP-DRAIN, FC-CONCURRENT, FC-FAULT
- 范围排除项: S-DISPATCH-GATE, S-CREDIT-VECINACTIVE, S-LEGAL-CONTRACT-DEFERRED, S-DISPATCH-SNAPSHOT-DEFERRED, S-MULTIFLOW-BOUND-DEFERRED, S-PERMIT-WIDTH-DEFERRED, S-FWD-PIPE-NOS1RESP-DEFERRED, S-SPECIAL-NC-ERR-DEFERRED, S-CBO-TLBMISS-DEFERRED, S-EXC-GAP-FIELDS-DEFERRED, S-WB-FORCEWRITE-DEFERRED, S-RECOVER-PROTO-GAP-DEFERRED, S-RECOVER-REISSUE-DEFERRED, S-CAP-THRESHOLD-DEFERRED, S-CAP-DRAIN-GAPS-DEFERRED, S-CONCURRENT-SPACE-DEFERRED, S-FAULT-UNREACHABLE-DEFERRED, static:S-WB-ERR-1, static:S-DEQ-UNCACHE-ERR-1, static:S-FWD-RESET-1, static:S-PSQ-FULL-1, static:S-PSQ-CBO-CLASS-1, static:S-VSQ-RECOVER-TIMING-1, static:S-VSQ-CANCEL-LEVEL-1, static:S-UQ-DUALENQ-1, static:S-LSQW-IFACE-1, static:S-NEWSQ-FULL-1
- 静态检查候选: id: S-WB-ERR-1; source: StoreQueue/DeqModule.sv; status: unconfirmed, id: S-DEQ-UNCACHE-ERR-1; source: StoreQueue/DeqModule.sv; status: unconfirmed, id: S-FWD-RESET-1; source: StoreQueue/ForwardModule.sv; status: unconfirmed, id: S-PSQ-FULL-1; source: StoreQueue/PhysicalStoreQueue.sv; status: unconfirmed, id: S-PSQ-CBO-CLASS-1; source: StoreQueue/PhysicalStoreQueue.sv; status: unconfirmed, id: S-VSQ-RECOVER-TIMING-1; source: StoreQueue/VirtualStoreQueue.sv; status: unconfirmed, id: S-VSQ-CANCEL-LEVEL-1; source: StoreQueue/VirtualStoreQueue.sv; status: unconfirmed, id: S-UQ-DUALENQ-1; source: StoreQueue/UnalignQueue.sv; status: unconfirmed, id: S-LSQW-IFACE-1; source: StoreQueue/LSQWrapper.scala; status: unconfirmed, id: S-NEWSQ-FULL-1; source: StoreQueue/NewStoreQueue.scala; status: unconfirmed

Toffee 功能覆盖率：100.00%。覆盖检查达标：true。原生覆盖是否必需：true；审阅状态：complete。

| 原生指标 | 采集状态 | 命中 / 总数 | 零命中点 | 原始覆盖率 | 有效覆盖率 | 有依据排除 | 可选缺口 | 目标 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 行覆盖 | collected | 18455 / 19469 | 1014 | 94.79% | 100.00% | 1014 | 0 | 99% (met) |
| 分支覆盖 | collected | 1122 / 1128 | 6 | 99.47% | 99.91% | 5 | 1 | 99% (met) |
| 翻转覆盖 | collected | 52159 / 54116 | 1957 | 96.38% | 96.38% | 0 | 1957 | 90% (met) |

覆盖率产物：[results/20261226T092150Z-d6c8e515/functional-coverage.json](../results/20261226T092150Z-d6c8e515/functional-coverage.json)；[results/20261226T092150Z-d6c8e515/coverage.html](../results/20261226T092150Z-d6c8e515/coverage.html)；[results/20261226T092150Z-d6c8e515/native/7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e/coverage.dat](../results/20261226T092150Z-d6c8e515/native/7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e/coverage.dat)

### 场景与用例追溯

每行对应一个计划合同。关联项是带场景标签且 call 阶段通过或失败的非自检用例，并不证明 DUT 已原生执行或检查了每个字段。原始用例结果不等于需求结论，同一用例可关联多个场景。

维护中的合同：[设计规格](spec/design/StoreQueue.md)；[验证计划](spec/verification/StoreQueue.md)；[人工审阅](reviews)。

| 场景 | 需求 / 依据 | 来源 | 范围 / 原因 | call 阶段用例 | 原始结果 |
|---|---|---|---|---|---|
| S-CAP-DRAIN-GAPS-DEFERRED | FC-CAP-DRAIN / open | [StoreQueue/design&#95;&#95;store-queue.md&#35;SQ-CAPACITY](../../StoreQueue/design__store-queue.md#SQ-CAPACITY) | deferred / 缺 forceWrite 参数与公平/有界完成合同；M-CAP-DRAIN-FORCE-GAP/M-CAP-DRAIN-BOUND-GAP 保持 gap，承接方为参数与公平性合同提供者。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-CAP-DRAIN-MIXED | FC-CAP-DRAIN / open | [StoreQueue/design&#95;&#95;store-queue.md&#35;SQ-CAPACITY](../../StoreQueue/design__store-queue.md#SQ-CAPACITY) | active | [C21](#case-21) | PASS: 1 |
| S-CAP-FULL-BOUNDARY | FC-CAP-FULL / open | [StoreQueue/PhysicalStoreQueue.sv&#35;L15934-L15935](../../StoreQueue/PhysicalStoreQueue.sv#L15934-L15935) | active | [C22](#case-22) | PASS: 1 |
| S-CAP-THRESHOLD-DEFERRED | FC-CAP-FULL / open | [StoreQueue/PhysicalStoreQueue.sv&#35;L15934-L15935](../../StoreQueue/PhysicalStoreQueue.sv#L15934-L15935) | deferred / Parameters.scala/DefaultConfig 未提供且阈值表述不一致；M-CAP-THRESHOLD-GAP 保持 gap，承接方为参数配置合同提供者。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-CBO-TLBMISS-DEFERRED | FC-SPECIAL-CBO / inferred | [StoreQueue/DeqModule.sv&#35;cbo](../../StoreQueue/DeqModule.sv#cbo) | deferred / CBO TLB miss 缺独立合同；M-CBO-TLBMISS-GAP 保持 gap，承接方为 StoreUnit/MMU 接口合同提供者。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-CONCURRENT-MIXED | FC-CONCURRENT / inferred | [StoreQueue/design&#95;&#95;store-queue.md&#35;SQ-CONCURRENT](../../StoreQueue/design__store-queue.md#SQ-CONCURRENT) | active | [C6](#case-6), [C7](#case-7), [C23](#case-23) | PASS: 3 |
| S-CONCURRENT-SPACE-DEFERRED | FC-CONCURRENT / inferred | [StoreQueue/design&#95;&#95;store-queue.md&#35;SQ-CONCURRENT](../../StoreQueue/design__store-queue.md#SQ-CONCURRENT) | deferred / 缺合法 producer 编码/公平性全空间合同；M-CONCURRENT-SPACE-GAP 保持 gap，承接方为 producer/公平性合同提供者。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-CREDIT-MULTI-FLOW | FC-CREDIT-MULTI / inferred | [StoreQueue/design&#95;&#95;store-queue.md&#35;SQ-CREDIT](../../StoreQueue/design__store-queue.md#SQ-CREDIT) | active | [C24](#case-24) | PASS: 1 |
| S-CREDIT-PREFIX-MIXED | FC-CREDIT-PREFIX / inferred | [StoreQueue/DeqModule.sv&#35;credit](../../StoreQueue/DeqModule.sv#credit) | active | [C25](#case-25) | PASS: 1 |
| S-CREDIT-SPECIAL-ORDER | FC-CREDIT-PREFIX / inferred | [StoreQueue/DeqModule.sv&#35;credit](../../StoreQueue/DeqModule.sv#credit) | active | [C26](#case-26) | PASS: 1 |
| S-CREDIT-VECINACTIVE | FC-CREDIT-PREFIX / inferred | [StoreQueue/DeqModule.sv&#35;credit](../../StoreQueue/DeqModule.sv#credit) | deferred / 生成 RTL 中 vecInactive 固定接 0 且无顶层端口，无法动态构造与观察（OBS-PSQ-ENTRY）。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-DISPATCH-GATE | FC-DISPATCH-LANES / inferred | [StoreQueue/VirtualStoreQueue.sv&#35;enq](../../StoreQueue/VirtualStoreQueue.sv#enq) | deferred / allowEnqueue 无顶层端口且同拍 dispatch/redirect 被 FC-LEGAL-DOMAIN 排除出正常流量；需独立 LsqEnqCtrl 合同确认可测边界。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-DISPATCH-MULTIFLOW | FC-DISPATCH-MULTIFLOW / inferred | [StoreQueue/design&#95;&#95;store-queue.md&#35;SQ-CREDIT](../../StoreQueue/design__store-queue.md#SQ-CREDIT) | active | [C27](#case-27) | PASS: 1 |
| S-DISPATCH-SNAPSHOT-DEFERRED | FC-DISPATCH-LANES / inferred | [StoreQueue/VirtualStoreQueue.sv&#35;enq](../../StoreQueue/VirtualStoreQueue.sv#enq) | deferred / 顶层无内部快照端口（OBS-ENQ-ACCEPT），M-DISPATCH-SNAPSHOT-GAP 保持 gap，承接方为接口/导出定义。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-DISPATCH-SPARSE | FC-DISPATCH-LANES / inferred | [StoreQueue/VirtualStoreQueue.sv&#35;enq](../../StoreQueue/VirtualStoreQueue.sv#enq) | active | [C3](#case-3), [C15](#case-15), [C28](#case-28) | PASS: 3 |
| S-EXC-GAP-FIELDS-DEFERRED | FC-SPECIAL-EXC / open | [StoreQueue/PhysicalStoreQueue.sv&#35;hasException](../../StoreQueue/PhysicalStoreQueue.sv#hasException) | deferred / 缺异常元数据导出（OBS-EXC-META）与消费者合同；M-EXC-GAP-FIELDS 保持 gap，承接方为 ExceptionInfoGen/ROB 合同提供者。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-FAULT-INVARIANTS | FC-FAULT / open | [StoreQueue/NewStoreQueue.scala&#35;XSError](../../StoreQueue/NewStoreQueue.scala#XSError) | active | [C29](#case-29) | PASS: 1 |
| S-FAULT-UNREACHABLE-DEFERRED | FC-FAULT / open | [StoreQueue/NewStoreQueue.scala&#35;XSError](../../StoreQueue/NewStoreQueue.scala#XSError) | deferred / 源码断言未保留、缺独立失败语义合同；M-FAULT-UNREACHABLE-GAP 保持 gap，承接方为断言/错误语义合同提供者。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-FWD-MATCH-ORDER | FC-FWD-MATCH / inferred | [StoreQueue/ForwardModule.sv&#35;match](../../StoreQueue/ForwardModule.sv#match) | active | [C16](#case-16), [C30](#case-30) | PASS: 2 |
| S-FWD-MATCH-SPECIAL | FC-FWD-MATCH / inferred | [StoreQueue/ForwardModule.sv&#35;match](../../StoreQueue/ForwardModule.sv#match) | active | [C31](#case-31) | PASS: 1 |
| S-FWD-OUT-PA-DATA | FC-FWD-OUT / inferred | [StoreQueue/ForwardModule.sv&#35;s2](../../StoreQueue/ForwardModule.sv#s2) | active | [C4](#case-4), [C32](#case-32) | PASS: 2 |
| S-FWD-PIPE-NOS1RESP-DEFERRED | FC-FWD-PIPE / inferred | [StoreQueue/ForwardModule.sv&#35;query](../../StoreQueue/ForwardModule.sv#query) | deferred / 顶层接口无 s1Resp 端口，无对应可观察输出；M-FWD-PIPE-NOS1RESP-GAP 保持 gap，承接方为接口合同确认方。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-FWD-PIPE-TIMING | FC-FWD-PIPE / inferred | [StoreQueue/ForwardModule.sv&#35;query](../../StoreQueue/ForwardModule.sv#query) | active | [C1](#case-1), [C33](#case-33) | PASS: 2 |
| S-LEGAL-CONTRACT-DEFERRED | FC-LEGAL-DOMAIN / open | [StoreQueue/design&#95;&#95;store-queue.md&#35;1-实际端口与输入合同](../../StoreQueue/design__store-queue.md#1-%E5%AE%9E%E9%99%85%E7%AB%AF%E5%8F%A3%E4%B8%8E%E8%BE%93%E5%85%A5%E5%90%88%E5%90%8C) | deferred / 缺少独立 producer/backend/ROB/StoreUnit 合法域合同与参数定义；M-LEGAL-CONTRACT-GAP 保持 gap，承接方为上游接口合同提供者。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-LEGAL-HISTORY | FC-LEGAL-DOMAIN / open | [StoreQueue/design&#95;&#95;store-queue.md&#35;1-实际端口与输入合同](../../StoreQueue/design__store-queue.md#1-%E5%AE%9E%E9%99%85%E7%AB%AF%E5%8F%A3%E4%B8%8E%E8%BE%93%E5%85%A5%E5%90%88%E5%90%8C) | active | [C34](#case-34) | PASS: 1 |
| S-MULTIFLOW-BOUND-DEFERRED | FC-DISPATCH-MULTIFLOW / inferred | [StoreQueue/design&#95;&#95;store-queue.md&#35;SQ-CREDIT](../../StoreQueue/design__store-queue.md#SQ-CREDIT) | deferred / Parameters.scala/DefaultConfig 未提供，多 flow 上限与 SnapshotInterval 参数保持 open；M-MULTIFLOW-BOUND-GAP 由参数定义方承接。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-PERMIT-COMMIT-BOUNDARY | FC-PERMIT-COMMIT / inferred | [StoreQueue/PhysicalStoreQueue.sv&#35;commit](../../StoreQueue/PhysicalStoreQueue.sv#commit) | active | [C35](#case-35) | PASS: 1 |
| S-PERMIT-SPECIAL | FC-PERMIT-SPECIAL / inferred | [StoreQueue/DeqModule.sv&#35;fsm](../../StoreQueue/DeqModule.sv#fsm) | active | [C36](#case-36) | PASS: 1 |
| S-PERMIT-WIDTH-DEFERRED | FC-PERMIT-COMMIT / inferred | [StoreQueue/PhysicalStoreQueue.sv&#35;commit](../../StoreQueue/PhysicalStoreQueue.sv#commit) | deferred / committed/allValid 与 commitPtr 未导出（OBS-PSQ-ENTRY）；M-PERMIT-WIDTH-GAP 保持 gap，承接方为内部观察合同提供者。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-READY-STA-ATTR | FC-READY-STA / inferred | [StoreQueue/PhysicalStoreQueue.sv&#35;sta-std](../../StoreQueue/PhysicalStoreQueue.sv#sta-std) | active | [C37](#case-37) | PASS: 1 |
| S-READY-STA-WRITE | FC-READY-STA / inferred | [StoreQueue/PhysicalStoreQueue.sv&#35;sta-std](../../StoreQueue/PhysicalStoreQueue.sv#sta-std) | active | [C38](#case-38) | PASS: 1 |
| S-READY-VEC-HOLE | FC-READY-VEC / inferred | [StoreQueue/PhysicalStoreQueue.sv&#35;ready](../../StoreQueue/PhysicalStoreQueue.sv#ready) | active | [C17](#case-17), [C39](#case-39) | PASS: 2 |
| S-RECOVER-PROTO-GAP-DEFERRED | FC-RECOVER-PROTO / open | [StoreQueue/VirtualStoreQueue.sv&#35;redirect](../../StoreQueue/VirtualStoreQueue.sv#redirect) | deferred / 缺独立 redirect/恢复合同与 VirtualStoreQueue.scala；M-RECOVER-LEVEL-GAP/M-RECOVER-TIMING-GAP/M-RECOVER-NOENQ-GAP 保持 gap，承接方为恢复协议合同提供者。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-RECOVER-PROTO-TRANSITION | FC-RECOVER-PROTO / open | [StoreQueue/VirtualStoreQueue.sv&#35;redirect](../../StoreQueue/VirtualStoreQueue.sv#redirect) | active | [C40](#case-40) | PASS: 1 |
| S-RECOVER-REISSUE-DEFERRED | FC-RECOVER-REUSE / open | [StoreQueue/PhysicalStoreQueue.sv&#35;needCancel](../../StoreQueue/PhysicalStoreQueue.sv#needCancel) | deferred / 缺独立恢复/合法上游重发规则与同槽 owner 绑定合同；M-RECOVER-REISSUE-GAP 保持 gap，承接方为恢复/重发协议合同提供者。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-RECOVER-REUSE-SAME-SLOT | FC-RECOVER-REUSE / open | [StoreQueue/PhysicalStoreQueue.sv&#35;needCancel](../../StoreQueue/PhysicalStoreQueue.sv#needCancel) | active | [C41](#case-41) | PASS: 1 |
| S-RECOVER-UQ-CANCEL | FC-RECOVER-UQ / inferred | [StoreQueue/UnalignQueue.sv&#35;redirect](../../StoreQueue/UnalignQueue.sv#redirect) | active | [C42](#case-42) | PASS: 1 |
| S-RESET-ACTIVE | FC-CLK-RESET / inferred | [StoreQueue/design&#95;&#95;store-queue.md&#35;SQ-RESET](../../StoreQueue/design__store-queue.md#SQ-RESET) | active | [C43](#case-43) | PASS: 1 |
| S-RESET-IDLE | FC-CLK-RESET / inferred | [StoreQueue/design&#95;&#95;store-queue.md&#35;SQ-RESET](../../StoreQueue/design__store-queue.md#SQ-RESET) | active | [C44](#case-44) | PASS: 1 |
| S-RETIRE-EMPTY-MID | FC-RETIRE-EMPTY / inferred | [StoreQueue/StoreQueue.sv&#35;L1266](../../StoreQueue/StoreQueue.sv#L1266) | active | [C45](#case-45) | PASS: 1 |
| S-RETIRE-ONCE-MIXED | FC-RETIRE-ONCE / inferred | [StoreQueue/design&#95;&#95;store-queue.md&#35;2-独立参考采样和完成](../../StoreQueue/design__store-queue.md#2-%E7%8B%AC%E7%AB%8B%E5%8F%82%E8%80%83%E9%87%87%E6%A0%B7%E5%92%8C%E5%AE%8C%E6%88%90) | active | [C46](#case-46), [C47](#case-47) | FAIL: 1; PASS: 1 |
| S-SPECIAL-CBO-FLOW | FC-SPECIAL-CBO / inferred | [StoreQueue/DeqModule.sv&#35;cbo](../../StoreQueue/DeqModule.sv#cbo) | active | [C2](#case-2), [C49](#case-49), [C48](#case-48) | FAIL: 1; PASS: 2 |
| S-SPECIAL-EXC-ITEM | FC-SPECIAL-EXC / open | [StoreQueue/PhysicalStoreQueue.sv&#35;hasException](../../StoreQueue/PhysicalStoreQueue.sv#hasException) | active | [C51](#case-51), [C50](#case-50) | FAIL: 2 |
| S-SPECIAL-NC-ERR-DEFERRED | FC-SPECIAL-NC / open | [StoreQueue/DeqModule.sv&#35;uncache](../../StoreQueue/DeqModule.sv#uncache) | deferred / 无 Uncache 错误响应端口（OBS-UNCACHE-RESP）且缺独立合同；M-SPECIAL-NC-ERR-GAP 保持 gap，承接方为 UncacheBuffer 合同提供者。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-SPECIAL-NC-FLOW | FC-SPECIAL-NC / open | [StoreQueue/DeqModule.sv&#35;uncache](../../StoreQueue/DeqModule.sv#uncache) | active | [C52](#case-52) | PASS: 1 |
| S-SPECIAL-WB-BACKPRESSURE | FC-SPECIAL-WB / inferred | [StoreQueue/DeqModule.sv&#35;writeback](../../StoreQueue/DeqModule.sv#writeback) | active | [C18](#case-18), [C53](#case-53) | PASS: 2 |
| S-WB-FORCEWRITE-DEFERRED | FC-SPECIAL-WB / inferred | [StoreQueue/DeqModule.sv&#35;writeback](../../StoreQueue/DeqModule.sv#writeback) | deferred / 缺 ForceWriteUpper/Lower 参数合同；M-WB-FORCEWRITE-GAP 保持 gap，承接方为参数/接口合同提供者。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-WRITE-SBUF-BASE | FC-WRITE-SBUF / inferred | [StoreQueue/DeqModule.sv&#35;write-sbuffer](../../StoreQueue/DeqModule.sv#write-sbuffer) | active | [C5](#case-5), [C19](#case-19), [C54](#case-54), [C55](#case-55) | FAIL: 1; PASS: 3 |
| S-WRITE-SPLIT-BOUNDARY | FC-WRITE-SPLIT / inferred | [StoreQueue/DeqModule.sv&#35;split](../../StoreQueue/DeqModule.sv#split) | active | [C8](#case-8), [C20](#case-20), [C56](#case-56) | PASS: 3 |
| S-WRITE-UQ-FIFO | FC-WRITE-UQ / inferred | [StoreQueue/UnalignQueue.sv&#35;entries](../../StoreQueue/UnalignQueue.sv#entries) | active | [C57](#case-57) | PASS: 1 |
| S-ZERO-ORDER | FC-ZERO-SEQ / inferred | [StoreQueue/DeqModule.sv&#35;cbo-zero](../../StoreQueue/DeqModule.sv#cbo-zero) | active | [C58](#case-58) | PASS: 1 |

### Bug 与逐例问题记录

失败用例数：5；本轮问题记录数：5。

BUG 编号用于归组疑似相关用例，共用 BUG 编号不代表根因已经确认，也不能作为独立根因数量。当前每个失败节点 ID 都对应一份 open CASE 报告。

| 问题报告 | BUG / CASE | 分类 | 状态 | 来源需求 | 用例 |
|---|---|---|---|---|---|
| [docs/bugs/open/BUG-001-CASE-005-端口1先于端口0火/report.md](bugs/open/BUG-001-CASE-005-%E7%AB%AF%E5%8F%A31%E5%85%88%E4%BA%8E%E7%AB%AF%E5%8F%A30%E7%81%AB/report.md) | 001 / 005 | unconfirmed | open | FC-WRITE-SBUF | [C55](#case-55) |
| [docs/bugs/open/BUG-001-CASE-006-跨16B高段先于低段火/report.md](bugs/open/BUG-001-CASE-006-%E8%B7%A816B%E9%AB%98%E6%AE%B5%E5%85%88%E4%BA%8E%E4%BD%8E%E6%AE%B5%E7%81%AB/report.md) | 001 / 006 | unconfirmed | open | FC-RETIRE-ONCE | [C47](#case-47) |
| [docs/bugs/open/BUG-002-CASE-003-CBO异常位在WB前清零/report.md](bugs/open/BUG-002-CASE-003-CBO%E5%BC%82%E5%B8%B8%E4%BD%8D%E5%9C%A8WB%E5%89%8D%E6%B8%85%E9%9B%B6/report.md) | 002 / 003 | unconfirmed | open | FC-SPECIAL-CBO | [C48](#case-48) |
| [docs/bugs/open/BUG-003-CASE-005-异常项不产生WB报告/report.md](bugs/open/BUG-003-CASE-005-%E5%BC%82%E5%B8%B8%E9%A1%B9%E4%B8%8D%E4%BA%A7%E7%94%9FWB%E6%8A%A5%E5%91%8A/report.md) | 003 / 005 | unconfirmed | open | FC-SPECIAL-EXC | [C51](#case-51) |
| [docs/bugs/open/BUG-003-CASE-006-异常项背压下无异常报告/report.md](bugs/open/BUG-003-CASE-006-%E5%BC%82%E5%B8%B8%E9%A1%B9%E8%83%8C%E5%8E%8B%E4%B8%8B%E6%97%A0%E5%BC%82%E5%B8%B8%E6%8A%A5%E5%91%8A/report.md) | 003 / 006 | unconfirmed | open | FC-SPECIAL-EXC | [C50](#case-50) |

### 逐例运行详情

按精确 nodeid 在 [cases.json](../results/20261226T092150Z-d6c8e515/cases.json) 中查看完整阶段字段、采集文本和截断计数。场景标签引用上方计划合同。本轮回执不证明实现状态、判据独立性、激励已接受或逐 UID 义务已完成。采集消息不会被解析为比较、完成状态或有效种子证据。波形链接也不证明波形已分析或文件仍可用。

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;forward&#95;pipe&#95;timing</summary>

- 设施自检：false；角色：api；场景标签：S-FWD-PIPE-TIMING
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-0.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-0.fst)；DUT：class: DUTStoreQueue; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2586716669611633 | not recorded |
| call | passed | 6.463020712137222 | not recorded |
| teardown | passed | 0.46259238105267286 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cbo&#95;slot&#95;attribute&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-SPECIAL-CBO-FLOW
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-2.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-2.fst)；DUT：class: DUTStoreQueue; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.194961525965482 | not recorded |
| call | passed | 2.5213458680082113 | not recorded |
| teardown | passed | 0.4214116910006851 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;eight&#95;lane&#95;retire&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-DISPATCH-SPARSE
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-4; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-4.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-4.fst)；DUT：class: DUTStoreQueue; instance: main/dut-4; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1966543709859252 | not recorded |
| call | passed | 0.1282730409875512 | not recorded |
| teardown | passed | 0.41736872703768313 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;forward&#95;slot&#95;lane&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-FWD-OUT-PA-DATA
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-3; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-3.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-3.fst)；DUT：class: DUTStoreQueue; instance: main/dut-3; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19750781496986747 | not recorded |
| call | passed | 8.300451887072995 | not recorded |
| teardown | passed | 0.4097026651725173 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;physical&#95;slot&#95;and&#95;lane&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-WRITE-SBUF-BASE
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-1.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-1.fst)；DUT：class: DUTStoreQueue; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1949460399337113 | not recorded |
| call | passed | 17.978947886964306 | not recorded |
| teardown | passed | 0.42114698118530214 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;redirect&#95;head&#95;retired&#95;state&#95;transition</summary>

- 设施自检：false；角色：—；场景标签：S-CONCURRENT-MIXED
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-5.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-5.fst)；DUT：class: DUTStoreQueue; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19530757912434638 | not recorded |
| call | passed | 0.06552580394782126 | not recorded |
| teardown | passed | 0.3940754209179431 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;redirect&#95;multi&#95;retire&#95;state&#95;transition</summary>

- 设施自检：false；角色：—；场景标签：S-CONCURRENT-MIXED
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-7.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-7.fst)；DUT：class: DUTStoreQueue; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1951358939986676 | not recorded |
| call | passed | 0.19066131091676652 | not recorded |
| teardown | passed | 0.39297058805823326 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;unalign&#95;second&#95;page&#95;paddr&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-WRITE-SPLIT-BOUNDARY
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-6.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-6.fst)；DUT：class: DUTStoreQueue; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19522408489137888 | not recorded |
| call | passed | 0.2386136578861624 | not recorded |
| teardown | passed | 0.40485407621599734 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;comparator&#95;checks&#95;width&#95;together&#95;with&#95;value</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1900230038445443 | not recorded |
| call | passed | 0.0008913520723581314 | not recorded |
| teardown | passed | 0.49969462887384 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;coverage&#95;sampling&#95;reports&#95;local&#95;hit</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18901522806845605 | not recorded |
| call | passed | 0.0008601909503340721 | not recorded |
| teardown | passed | 0.39827015018090606 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;forward&#95;negative&#95;control&#95;mask</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18802151386626065 | not recorded |
| call | passed | 0.03923230594955385 | not recorded |
| teardown | passed | 0.40628346311859787 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;forward&#95;negative&#95;control&#95;phase</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.190048597054556 | not recorded |
| call | passed | 0.03830558084882796 | not recorded |
| teardown | passed | 0.39331607101485133 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;input&#95;contract&#95;rejects&#95;bad&#95;fields</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18972319387830794 | not recorded |
| call | passed | 0.0010140188969671726 | not recorded |
| teardown | passed | 0.40037137106992304 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;reset&#95;and&#95;forward&#95;positive</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18915744102559984 | not recorded |
| call | passed | 0.03916681301780045 | not recorded |
| teardown | passed | 0.39230921608395875 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;dispatch&#95;sparse&#95;random</summary>

- 设施自检：false；角色：random；场景标签：S-DISPATCH-SPARSE
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-14.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-14.fst)；DUT：class: DUTStoreQueue; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19928885996341705 | not recorded |
| call | passed | 0.41433156188577414 | not recorded |
| teardown | passed | 0.4092510000336915 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;fwd&#95;match&#95;order&#95;random</summary>

- 设施自检：false；角色：random；场景标签：S-FWD-MATCH-ORDER
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-17.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-17.fst)；DUT：class: DUTStoreQueue; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19875097693875432 | not recorded |
| call | passed | 0.33448666892945766 | not recorded |
| teardown | passed | 0.418447642121464 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;ready&#95;vec&#95;hole&#95;random</summary>

- 设施自检：false；角色：random；场景标签：S-READY-VEC-HOLE
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-18.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-18.fst)；DUT：class: DUTStoreQueue; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.20095010078512132 | not recorded |
| call | passed | 0.51021229615435 | not recorded |
| teardown | passed | 0.41175193595699966 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;special&#95;wb&#95;random</summary>

- 设施自检：false；角色：random；场景标签：S-SPECIAL-WB-BACKPRESSURE
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-19.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-19.fst)；DUT：class: DUTStoreQueue; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.20081813912838697 | not recorded |
| call | passed | 0.4457182311452925 | not recorded |
| teardown | passed | 0.4089803269598633 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;write&#95;sbuf&#95;random</summary>

- 设施自检：false；角色：random；场景标签：S-WRITE-SBUF-BASE
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-15.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-15.fst)；DUT：class: DUTStoreQueue; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19736183504574 | not recorded |
| call | passed | 0.5744867788162082 | not recorded |
| teardown | passed | 5.016129308845848 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;write&#95;split&#95;random</summary>

- 设施自检：false；角色：random；场景标签：S-WRITE-SPLIT-BOUNDARY
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-16.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-16.fst)；DUT：class: DUTStoreQueue; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2279153810814023 | not recorded |
| call | passed | 0.48233032086864114 | not recorded |
| teardown | passed | 0.42218740400858223 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;scenarios&#95;batch1.py::test&#95;cap&#95;drain&#95;mixed</summary>

- 设施自检：false；角色：—；场景标签：S-CAP-DRAIN-MIXED
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-27.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-27.fst)；DUT：class: DUTStoreQueue; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19722704007290304 | not recorded |
| call | passed | 0.33983268681913614 | not recorded |
| teardown | passed | 0.41000233590602875 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;scenarios&#95;batch1.py::test&#95;cap&#95;full&#95;boundary</summary>

- 设施自检：false；角色：—；场景标签：S-CAP-FULL-BOUNDARY
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-26.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-26.fst)；DUT：class: DUTStoreQueue; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19631420099176466 | not recorded |
| call | passed | 0.9634602649603039 | not recorded |
| teardown | passed | 0.42083277204073966 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;scenarios&#95;batch1.py::test&#95;concurrent&#95;mixed</summary>

- 设施自检：false；角色：random；场景标签：S-CONCURRENT-MIXED
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-29.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-29.fst)；DUT：class: DUTStoreQueue; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19648957485333085 | not recorded |
| call | passed | 9.280147240962833 | not recorded |
| teardown | passed | 0.41634386009536684 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;scenarios&#95;batch1.py::test&#95;credit&#95;multiflow</summary>

- 设施自检：false；角色：—；场景标签：S-CREDIT-MULTI-FLOW
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-22.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-22.fst)；DUT：class: DUTStoreQueue; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19645940302871168 | not recorded |
| call | passed | 0.25491095590405166 | not recorded |
| teardown | passed | 0.40504475799389184 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;scenarios&#95;batch1.py::test&#95;credit&#95;prefix&#95;mixed</summary>

- 设施自检：false；角色：—；场景标签：S-CREDIT-PREFIX-MIXED
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-23.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-23.fst)；DUT：class: DUTStoreQueue; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19747883407399058 | not recorded |
| call | passed | 0.40837198006920516 | not recorded |
| teardown | passed | 0.40677981288172305 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;scenarios&#95;batch1.py::test&#95;credit&#95;special&#95;order</summary>

- 设施自检：false；角色：—；场景标签：S-CREDIT-SPECIAL-ORDER
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-24.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-24.fst)；DUT：class: DUTStoreQueue; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1974060998763889 | not recorded |
| call | passed | 0.12230024789460003 | not recorded |
| teardown | passed | 0.40123720187693834 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;scenarios&#95;batch1.py::test&#95;dispatch&#95;multiflow</summary>

- 设施自检：false；角色：—；场景标签：S-DISPATCH-MULTIFLOW
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-21.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-21.fst)；DUT：class: DUTStoreQueue; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19850350404158235 | not recorded |
| call | passed | 0.17533521889708936 | not recorded |
| teardown | passed | 0.4042963671963662 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;scenarios&#95;batch1.py::test&#95;dispatch&#95;sparse</summary>

- 设施自检：false；角色：—；场景标签：S-DISPATCH-SPARSE
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-20.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-20.fst)；DUT：class: DUTStoreQueue; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1989498499315232 | not recorded |
| call | passed | 0.11028983211144805 | not recorded |
| teardown | passed | 0.4191549059469253 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;scenarios&#95;batch1.py::test&#95;fault&#95;invariants</summary>

- 设施自检：false；角色：—；场景标签：S-FAULT-INVARIANTS
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-28.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-28.fst)；DUT：class: DUTStoreQueue; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19665569416247308 | not recorded |
| call | passed | 0.11560192005708814 | not recorded |
| teardown | passed | 0.41148988995701075 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;scenarios&#95;batch1.py::test&#95;fwd&#95;match&#95;order</summary>

- 设施自检：false；角色：—；场景标签：S-FWD-MATCH-ORDER
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-25.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-25.fst)；DUT：class: DUTStoreQueue; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19642354804091156 | not recorded |
| call | passed | 2.6042565249372274 | not recorded |
| teardown | passed | 0.41169818793423474 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;scenarios&#95;batch2.py::test&#95;fwd&#95;match&#95;special</summary>

- 设施自检：false；角色：—；场景标签：S-FWD-MATCH-SPECIAL
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-31.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-31.fst)；DUT：class: DUTStoreQueue; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1960646789520979 | not recorded |
| call | passed | 0.2113661509938538 | not recorded |
| teardown | passed | 5.194125255802646 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;scenarios&#95;batch2.py::test&#95;fwd&#95;out&#95;pa&#95;data</summary>

- 设施自检：false；角色：—；场景标签：S-FWD-OUT-PA-DATA
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-32.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-32.fst)；DUT：class: DUTStoreQueue; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19717795588076115 | not recorded |
| call | passed | 0.3257855891715735 | not recorded |
| teardown | passed | 0.4102567059453577 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;scenarios&#95;batch2.py::test&#95;fwd&#95;pipe&#95;timing</summary>

- 设施自检：false；角色：—；场景标签：S-FWD-PIPE-TIMING
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-30.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-30.fst)；DUT：class: DUTStoreQueue; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19841387681663036 | not recorded |
| call | passed | 0.13411212107166648 | not recorded |
| teardown | passed | 0.41442775214090943 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;scenarios&#95;batch2.py::test&#95;legal&#95;history</summary>

- 设施自检：false；角色：—；场景标签：S-LEGAL-HISTORY
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-33; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-33.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-33.fst)；DUT：class: DUTStoreQueue; instance: main/dut-33; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1973778922110796 | not recorded |
| call | passed | 0.8804982730653137 | not recorded |
| teardown | passed | 0.40064922207966447 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenarios&#95;batch2.py::test&#95;permit&#95;commit&#95;boundary</summary>

- 设施自检：false；角色：—；场景标签：S-PERMIT-COMMIT-BOUNDARY
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-34; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-34.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-34.fst)；DUT：class: DUTStoreQueue; instance: main/dut-34; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19665510999038815 | not recorded |
| call | passed | 0.2458847879897803 | not recorded |
| teardown | passed | 0.39900950505398214 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenarios&#95;batch2.py::test&#95;permit&#95;special</summary>

- 设施自检：false；角色：—；场景标签：S-PERMIT-SPECIAL
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-35; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-35.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-35.fst)；DUT：class: DUTStoreQueue; instance: main/dut-35; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19685661187395453 | not recorded |
| call | passed | 0.23813520395196974 | not recorded |
| teardown | passed | 0.48477188986726105 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenarios&#95;batch2.py::test&#95;ready&#95;sta&#95;attr</summary>

- 设施自检：false；角色：—；场景标签：S-READY-STA-ATTR
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-37; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-37.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-37.fst)；DUT：class: DUTStoreQueue; instance: main/dut-37; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1976697228383273 | not recorded |
| call | passed | 0.5795576660893857 | not recorded |
| teardown | passed | 0.3994884209241718 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenarios&#95;batch2.py::test&#95;ready&#95;sta&#95;write</summary>

- 设施自检：false；角色：—；场景标签：S-READY-STA-WRITE
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-36; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-36.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-36.fst)；DUT：class: DUTStoreQueue; instance: main/dut-36; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19758643000386655 | not recorded |
| call | passed | 0.2040719569195062 | not recorded |
| teardown | passed | 0.41298849508166313 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenarios&#95;batch2.py::test&#95;ready&#95;vec&#95;hole</summary>

- 设施自检：false；角色：—；场景标签：S-READY-VEC-HOLE
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-38; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-38.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-38.fst)；DUT：class: DUTStoreQueue; instance: main/dut-38; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19677624315954745 | not recorded |
| call | passed | 0.9153320360928774 | not recorded |
| teardown | passed | 0.4077024389989674 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenarios&#95;batch2.py::test&#95;recover&#95;proto&#95;transition</summary>

- 设施自检：false；角色：—；场景标签：S-RECOVER-PROTO-TRANSITION
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-39; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-39.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-39.fst)；DUT：class: DUTStoreQueue; instance: main/dut-39; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19686259399168193 | not recorded |
| call | passed | 0.08928518206812441 | not recorded |
| teardown | passed | 0.3973436509259045 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenarios&#95;batch3.py::test&#95;recover&#95;reuse&#95;same&#95;slot</summary>

- 设施自检：false；角色：—；场景标签：S-RECOVER-REUSE-SAME-SLOT
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-49; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-49.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-49.fst)；DUT：class: DUTStoreQueue; instance: main/dut-49; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19686890207231045 | not recorded |
| call | passed | 0.23028930695727468 | not recorded |
| teardown | passed | 0.408355729887262 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;scenarios&#95;batch3.py::test&#95;recover&#95;uq&#95;cancel</summary>

- 设施自检：false；角色：—；场景标签：S-RECOVER-UQ-CANCEL
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-52; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-52.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-52.fst)；DUT：class: DUTStoreQueue; instance: main/dut-52; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19691874785348773 | not recorded |
| call | passed | 2.469434405909851 | not recorded |
| teardown | passed | 0.4069217471405864 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;scenarios&#95;batch3.py::test&#95;reset&#95;active</summary>

- 设施自检：false；角色：—；场景标签：S-RESET-ACTIVE
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-41; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-41.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-41.fst)；DUT：class: DUTStoreQueue; instance: main/dut-41; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19933518092148006 | not recorded |
| call | passed | 0.43966434500180185 | not recorded |
| teardown | passed | 0.4181047040037811 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;scenarios&#95;batch3.py::test&#95;reset&#95;idle</summary>

- 设施自检：false；角色：—；场景标签：S-RESET-IDLE
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-40; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-40.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-40.fst)；DUT：class: DUTStoreQueue; instance: main/dut-40; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19958841800689697 | not recorded |
| call | passed | 0.10560752893798053 | not recorded |
| teardown | passed | 0.40728799789212644 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;scenarios&#95;batch3.py::test&#95;retire&#95;empty&#95;mid</summary>

- 设施自检：false；角色：—；场景标签：S-RETIRE-EMPTY-MID
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-42; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-42.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-42.fst)；DUT：class: DUTStoreQueue; instance: main/dut-42; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2044836338609457 | not recorded |
| call | passed | 0.0992283090017736 | not recorded |
| teardown | passed | 0.41044271388091147 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;scenarios&#95;batch3.py::test&#95;retire&#95;once&#95;mixed</summary>

- 设施自检：false；角色：—；场景标签：S-RETIRE-ONCE-MIXED
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-50; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-50.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-50.fst)；DUT：class: DUTStoreQueue; instance: main/dut-50; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19779136194847524 | not recorded |
| call | passed | 8.288692597066984 | not recorded |
| teardown | passed | 0.3926875682082027 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · FAIL · tests/test&#95;scenarios&#95;batch3.py::test&#95;retire&#95;once&#95;port&#95;prefix&#95;order</summary>

- 设施自检：false；角色：—；场景标签：S-RETIRE-ONCE-MIXED
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-51; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-51.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-51.fst)；DUT：class: DUTStoreQueue; instance: main/dut-51; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true
- 关联问题：[docs/bugs/open/BUG-001-CASE-006-跨16B高段先于低段火/report.md](bugs/open/BUG-001-CASE-006-%E8%B7%A816B%E9%AB%98%E6%AE%B5%E5%85%88%E4%BA%8E%E4%BD%8E%E6%AE%B5%E7%81%AB/report.md)

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19683473999612033 | not recorded |
| call | failed | 0.043953377986326814 | not recorded |
| teardown | passed | 0.406150511931628 | not recorded |

**call 阶段失败：**<br>        if context is None:<br>            context = CheckContext(self.name, self.&#95;mode)<br>        self.&#95;checked += 1<br>        try:<br>&gt;           self.compare(expected, actual)<br><br>/home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/scoreboard.py:331: <br>&#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95;  … (see cases.json) … (&&#35;x27;writeToSbuffer.port1.req.valid&&#35;x27;, 1, 1))<br>E             differences:<br>E               &#91;1&#93;&#91;2&#93;: expected 0, actual 1<br>E             status: checked=1, passed=0, failed=1, pending=0, processing=0<br><br>/home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/scoreboard.py:356: ScoreboardMismatch

</details>

<a id="case-48"></a>

<details><summary>C48 · FAIL · tests/test&#95;scenarios&#95;batch3.py::test&#95;special&#95;cbo&#95;dcache&#95;err</summary>

- 设施自检：false；角色：—；场景标签：S-SPECIAL-CBO-FLOW
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-45; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-45.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-45.fst)；DUT：class: DUTStoreQueue; instance: main/dut-45; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true
- 关联问题：[docs/bugs/open/BUG-002-CASE-003-CBO异常位在WB前清零/report.md](bugs/open/BUG-002-CASE-003-CBO%E5%BC%82%E5%B8%B8%E4%BD%8D%E5%9C%A8WB%E5%89%8D%E6%B8%85%E9%9B%B6/report.md)

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19768166192807257 | not recorded |
| call | failed | 0.05739564914256334 | not recorded |
| teardown | passed | 0.4001690160948783 | not recorded |

**call 阶段失败：**.resp.bits.denied&quot;&#93; = 1<br>                upd&#91;&quot;toDCache.resp.bits.corrupt&quot;&#93; = 1<br>            if wb&#95;seen:<br>                upd&#91;&quot;writeBack.ready&quot;&#93; = 1<br>            s = await d.cycle(upd)<br>            if s.value(&quot;toDCache.req.valid&quot;) == 1 and upd&#91;&quot;toDCache.req.ready&quot;&#93; == 1:<br>                req&#95;seen = True<br>   … (see cases.json) …  expected 1, actual 0<br>E               &#91;12&#93;&#91;2&#93;: expected 1, actual 0<br>E               &#91;13&#93;&#91;2&#93;: expected 1, actual 0<br>E             status: checked=1, passed=0, failed=1, pending=0, processing=0<br><br>/home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/scoreboard.py:356: ScoreboardMismatch

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;scenarios&#95;batch3.py::test&#95;special&#95;cbo&#95;flow</summary>

- 设施自检：false；角色：—；场景标签：S-SPECIAL-CBO-FLOW
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-44; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-44.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-44.fst)；DUT：class: DUTStoreQueue; instance: main/dut-44; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.20805404684506357 | not recorded |
| call | passed | 0.5410222059581429 | not recorded |
| teardown | passed | 0.3980467179790139 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · FAIL · tests/test&#95;scenarios&#95;batch3.py::test&#95;special&#95;exc&#95;hold</summary>

- 设施自检：false；角色：—；场景标签：S-SPECIAL-EXC-ITEM
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-47; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-47.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-47.fst)；DUT：class: DUTStoreQueue; instance: main/dut-47; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true
- 关联问题：[docs/bugs/open/BUG-003-CASE-006-异常项背压下无异常报告/report.md](bugs/open/BUG-003-CASE-006-%E5%BC%82%E5%B8%B8%E9%A1%B9%E8%83%8C%E5%8E%8B%E4%B8%8B%E6%97%A0%E5%BC%82%E5%B8%B8%E6%8A%A5%E5%91%8A/report.md)

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24331686994992197 | not recorded |
| call | failed | 0.10422205412760377 | not recorded |
| teardown | passed | 5.083459343062714 | not recorded |

**call 阶段失败：** 1}&#93;,<br>            extra=dict(BLOCK&#95;ALL, &#42;&#42;rob&#95;head&#95;updates(0)),<br>        )<br>        exc&#95;vaddr = 0x1104<br>        await setup&#95;store&#95;full(<br>            d, slot=0, rob=0, vaddr=exc&#95;vaddr, paddr=0x2104, data=0x01020304,<br>            size=2, has&#95;exc=1, is&#95;hyper=1, rob&#95;head=0, extra=BLOCK&#95;ALL,<br>        )<br>        … (see cases.json) …            differences:<br>E               &#91;0&#93;&#91;2&#93;: expected 1, actual 0<br>E               &#91;1&#93;&#91;2&#93;: expected 1, actual 0<br>E             status: checked=1, passed=0, failed=1, pending=0, processing=0<br><br>/home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/scoreboard.py:356: ScoreboardMismatch

</details>

<a id="case-51"></a>

<details><summary>C51 · FAIL · tests/test&#95;scenarios&#95;batch3.py::test&#95;special&#95;exc&#95;item</summary>

- 设施自检：false；角色：—；场景标签：S-SPECIAL-EXC-ITEM
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-46; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-46.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-46.fst)；DUT：class: DUTStoreQueue; instance: main/dut-46; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true
- 关联问题：[docs/bugs/open/BUG-003-CASE-005-异常项不产生WB报告/report.md](bugs/open/BUG-003-CASE-005-%E5%BC%82%E5%B8%B8%E9%A1%B9%E4%B8%8D%E4%BA%A7%E7%94%9FWB%E6%8A%A5%E5%91%8A/report.md)

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19880553893744946 | not recorded |
| call | failed | 0.14632710488513112 | not recorded |
| teardown | passed | 0.4176575110759586 | not recorded |

**call 阶段失败：**head across the exception item under writeBack backpressure.<br>        window = &#91;&#93;<br>        for cyc in range(24):<br>            head = 1 if cyc &lt; 12 else 2<br>            s = await d.cycle(dict(READY&#95;BOTH, &#42;&#42;rob&#95;head&#95;updates(head), &#42;&#42;{<br>                &quot;writeBack.ready&quot;: 0,<br>            }))<br>            window … (see cases.json) … &#93;: expected 1, actual 0<br>E               &#91;2&#93;&#91;2&#93;: expected 1, actual 2<br>E               &#91;3&#93;&#91;2&#93;: expected 1, actual 2<br>E             status: checked=1, passed=0, failed=1, pending=0, processing=0<br><br>/home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/scoreboard.py:356: ScoreboardMismatch

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;scenarios&#95;batch3.py::test&#95;special&#95;nc&#95;flow</summary>

- 设施自检：false；角色：—；场景标签：S-SPECIAL-NC-FLOW
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-43; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-43.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-43.fst)；DUT：class: DUTStoreQueue; instance: main/dut-43; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.20430826302617788 | not recorded |
| call | passed | 0.29451598692685366 | not recorded |
| teardown | passed | 0.43431241903454065 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;scenarios&#95;batch3.py::test&#95;special&#95;wb&#95;backpressure</summary>

- 设施自检：false；角色：—；场景标签：S-SPECIAL-WB-BACKPRESSURE
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-48; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-48.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-48.fst)；DUT：class: DUTStoreQueue; instance: main/dut-48; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1980088131967932 | not recorded |
| call | passed | 0.91457599401474 | not recorded |
| teardown | passed | 0.39704398694448173 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：55/55；采集时截断：false）：forceWrite observation at high occupancy: &#91;1, 1, 1, 1&#93;<br>

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;scenarios&#95;batch4.py::test&#95;write&#95;sbuf&#95;base</summary>

- 设施自检：false；角色：—；场景标签：S-WRITE-SBUF-BASE
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-53; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-53.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-53.fst)；DUT：class: DUTStoreQueue; instance: main/dut-53; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19680330902338028 | not recorded |
| call | passed | 0.7186194369569421 | not recorded |
| teardown | passed | 0.4712957348674536 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · FAIL · tests/test&#95;scenarios&#95;batch4.py::test&#95;write&#95;sbuf&#95;port&#95;order</summary>

- 设施自检：false；角色：—；场景标签：S-WRITE-SBUF-BASE
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-54; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-54.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-54.fst)；DUT：class: DUTStoreQueue; instance: main/dut-54; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true
- 关联问题：[docs/bugs/open/BUG-001-CASE-005-端口1先于端口0火/report.md](bugs/open/BUG-001-CASE-005-%E7%AB%AF%E5%8F%A31%E5%85%88%E4%BA%8E%E7%AB%AF%E5%8F%A30%E7%81%AB/report.md)

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19737404910847545 | not recorded |
| call | failed | 0.07303026504814625 | not recorded |
| teardown | passed | 0.3910231599584222 | not recorded |

**call 阶段失败：**&#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; &#95; <br><br>self = &lt;toffee.scoreboard.Scoreboard object at 0x7c8c7413eed0&gt;<br>expected = ((&&#35;x27;writeToSbuffer.port0.req.valid&&#35;x27;, 1, 1), (&&#35;x27;writeToSbuffer.port1.req.valid&&#35;x27;, 1, 0))<br>actual = ((&&#35;x27;writeToSbuffe … (see cases.json) … (&&#35;x27;writeToSbuffer.port1.req.valid&&#35;x27;, 1, 1))<br>E             differences:<br>E               &#91;1&#93;&#91;2&#93;: expected 0, actual 1<br>E             status: checked=1, passed=0, failed=1, pending=0, processing=0<br><br>/home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/scoreboard.py:356: ScoreboardMismatch

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;scenarios&#95;batch4.py::test&#95;write&#95;split&#95;boundary</summary>

- 设施自检：false；角色：—；场景标签：S-WRITE-SPLIT-BOUNDARY
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-55; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-55.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-55.fst)；DUT：class: DUTStoreQueue; instance: main/dut-55; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19762071291916072 | not recorded |
| call | passed | 0.6191182089969516 | not recorded |
| teardown | passed | 0.4018536109942943 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;scenarios&#95;batch4.py::test&#95;write&#95;uq&#95;fifo</summary>

- 设施自检：false；角色：—；场景标签：S-WRITE-UQ-FIFO
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-56; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-56.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-56.fst)；DUT：class: DUTStoreQueue; instance: main/dut-56; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1963439390528947 | not recorded |
| call | passed | 1.6159944368992 | not recorded |
| teardown | passed | 0.3905513060744852 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;scenarios&#95;batch4.py::test&#95;zero&#95;order</summary>

- 设施自检：false；角色：—；场景标签：S-ZERO-ORDER
- 声明的原生种子：328285；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTStoreQueue; instance: main/dut-57; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e
- 波形：[results/20261226T092150Z-d6c8e515/waveforms/main/dut-57.fst](../results/20261226T092150Z-d6c8e515/waveforms/main/dut-57.fst)；DUT：class: DUTStoreQueue; instance: main/dut-57; package: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-11@StoreQueue@toffee-ut@ut@StoreQueue&#95;continue/ut&#95;project/dut/StoreQueue/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19629683904349804 | not recorded |
| call | passed | 0.13379480014555156 | not recorded |
| teardown | passed | 0.4019141439348459 | not recorded |

</details>

### 运行来源与原始产物

- 记录的运行环境：python: /home/piyan/UCAgent-data-api/.venv/bin/python; toffee&#95;module: /home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.5.0; xcomm&#95;version: 2.1.0
- 记录的用例选择：keyword: ; markers: ; targets: tests
- 记录的退出码：1（不是硬件验收结论）
- 源码映射身份：files: 53; sha256: 79454795cb82cd537838f43ce636ee6abcf342f90ba1f2008e422ea73b6c9ede

回执和清单保留源码哈希与构建身份。请求种子或声明种子相同，不能证明不同版本的原生激励完全相同。

- [results/20261226T092150Z-d6c8e515/cases.json](../results/20261226T092150Z-d6c8e515/cases.json)
- [results/20261226T092150Z-d6c8e515/junit.xml](../results/20261226T092150Z-d6c8e515/junit.xml)
- [results/20261226T092150Z-d6c8e515/manifest.json](../results/20261226T092150Z-d6c8e515/manifest.json)
- [results/20261226T092150Z-d6c8e515/receipt.json](../results/20261226T092150Z-d6c8e515/receipt.json)
- [results/20261226T092150Z-d6c8e515/stderr.log](../results/20261226T092150Z-d6c8e515/stderr.log)
- [results/20261226T092150Z-d6c8e515/stdout.log](../results/20261226T092150Z-d6c8e515/stdout.log)

<!-- toffee-ut-summary:end -->
