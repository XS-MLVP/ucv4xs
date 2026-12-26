
# LsqWrapper 单元验证报告

<!-- toffee-ut-summary:start -->

## ToffeeUT 验证结果

**交付状态：FAIL**

- 本轮运行：[results/20261226T090039Z-73d7fe86](../results/20261226T090039Z-73d7fe86)
- 全量选择：true；请求种子：216925
- 工作区说明：[README.md](../../README.md)
- 机器摘要：[delivery-summary.json](delivery-summary.json)

用例按 pytest 精确节点 ID 统计。功能候选的筛选标签不证明已实现或已检查。退出码为 0、覆盖点命中或流程完成都不代表 DUT 硬件验收通过。

| 用例范围 | 总数 | 原始结果 |
|---|---:|---|
| 全部用例 | 73 | FAIL: 1; PASS: 72 |
| 功能候选 | 64 | FAIL: 1; PASS: 63 |
| 设施自检 | 9 | PASS: 9 |

### FG / FC / CK 验证进度

FG：7；FC：20；CK：20 （FAIL: 1; UNCERTAIN: 19）。

**已比较：102 / 102 个计划项（100.00%）** · FAIL: 1; PASS: 101。每个矩阵项只计一次，失败项仍计入。

| FG | FC | CK | 检查内容 | 已比较 / 计划 | 结果 | Toffee 覆盖 | 失败 CASE |
|---|---|---|---|---:|---|---|---|
| FG-ALLOC | FC-ALLOC-STATUS | CK-ALLOC-STATUS | 与独立队列状态模型或明确状态转换对照，检查无幽灵跳变与非法空满；不把未导出状态计为已验证 | 4 / 4 | UNCERTAIN | [LsqWrapper.FC-ALLOC-STATUS / alloc&#95;status&#95;event](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-ALLOC | FC-ENQ-GATE | CK-ENQ-GATE | 与独立 dispatch 账本比较被接受的队列分配，确认无效负载不改变队列状态；不声称已观察 canAccept | 5 / 5 | UNCERTAIN | [LsqWrapper.FC-ENQ-GATE / enq&#95;gate&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-EXCEPTION | FC-EXC | CK-EXC | 与原事务身份及独立异常期望的可见字段比较；未导出异常位与 Store GP 字段单列缺口 | 4 / 4 | UNCERTAIN | [LsqWrapper.FC-EXC / exc&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-LOAD | FC-BYPASS | CK-BYPASS | 与对应原 Load 的独立期望数据/错误及 lqIdx 身份比较 | 5 / 5 | UNCERTAIN | [LsqWrapper.FC-BYPASS / bypass&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-LOAD | FC-FORWARD | CK-FORWARD | 与独立 PA 字节窗口和年龄顺序比较；s1Kill 后不得出现未授权响应 | 5 / 5 | UNCERTAIN | [LsqWrapper.FC-FORWARD / forward&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-LOAD | FC-LDIN | CK-LDIN | 跟踪原 Load 身份并核对后续结果来自同一笔事务；不把未导出 payload 字段纳入证明 | 3 / 3 | UNCERTAIN | [LsqWrapper.FC-LDIN / ldin&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-LOAD | FC-LRQ-ALLOC | CK-LRQ-ALLOC | 与独立 LRQ credit 账本比较 | 4 / 4 | UNCERTAIN | [LsqWrapper.FC-LRQ-ALLOC / lrq&#95;alloc&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-LOAD | FC-RAR-QUERY | CK-RAR-QUERY | 与独立 RAR/release/revoke 规则及原 Load 身份比较 | 5 / 5 | UNCERTAIN | [LsqWrapper.FC-RAR-QUERY / rar&#95;query&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-LOAD | FC-RAW-QUERY | CK-RAW-QUERY | 与独立 RAW 地址/mask/年龄冲突计算及 rollback/mdpTrain 账本比较，检查冲突结果与身份；不把 req&#95;ready 当冲突结果 | 5 / 5 | UNCERTAIN | [LsqWrapper.FC-RAW-QUERY / raw&#95;query&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-LOAD | FC-REPLAY-OUT | CK-REPLAY-OUT | 与已记录的原 Load 身份/可见字段逐项比较，确认不丢不重；未导出字段单列为观察缺口 | 5 / 5 | FAIL | [LsqWrapper.FC-REPLAY-OUT / replay&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-RECOVER | FC-REDIR | CK-REDIR | 与独立取消/保留规则及可见 rollback 字段比较，确认取消后无幽灵完成、已退休 Store 副作用保留；字段裁剪单列 | 7 / 7 | UNCERTAIN | [LsqWrapper.FC-REDIR / redir&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-RECOVER | FC-RESET | CK-RESET | 只能在 reset 合同确认后比较终态；当前不得计为已完成检查，且不得要求 reset 拍所有输出立即为 0 | 3 / 3 | UNCERTAIN | [LsqWrapper.FC-RESET / reset&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-STATUS | FC-HINT-WAKE | CK-HINT-WAKE | 与独立匹配账本比较，负对照不得解锁无关事务；裁剪的 wakeupToLRQCancel 不声称已查 | 10 / 10 | UNCERTAIN | [LsqWrapper.FC-HINT-WAKE / hint&#95;kind](../results/20261226T090039Z-73d7fe86/coverage.html), [LsqWrapper.FC-HINT-WAKE / hint&#95;match](../results/20261226T090039Z-73d7fe86/coverage.html), [LsqWrapper.FC-HINT-WAKE / hint&#95;kind&#95;x&#95;match](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-STATUS | FC-PERF | CK-PERF | 与事件定义确认后的独立计数按 2 拍对齐比较；当前定义未确认，不得声称已检查 | 2 / 2 | UNCERTAIN | [LsqWrapper.FC-PERF / perf&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-STORE | FC-MDP | CK-MDP | 与原 Load/Store 的可见 FTQ/RVC 身份及独立触发规则比较；裁剪字段单列不声称已查 | 3 / 3 | UNCERTAIN | [LsqWrapper.FC-MDP / mdp&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-STORE | FC-SBUF | CK-SBUF | 与原 Store 独立字节/地址账本比较，检查握手完成与 flush/force&#95;write 一致性 | 5 / 5 | UNCERTAIN | [LsqWrapper.FC-SBUF / sbuf&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-STORE | FC-STA | CK-STA | 与独立 Store 地址/代账本和未对齐队列接受规则比较；不把 STA 低 6 位直接当唯一身份 | 6 / 6 | UNCERTAIN | [LsqWrapper.FC-STA / sta&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-STORE | FC-STD | CK-STD | 与输入 Store 字节及 sqIdx 双 flag 身份逐项比较，确认无串扰 | 5 / 5 | UNCERTAIN | [LsqWrapper.FC-STD / std&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-UNCACHE | FC-UC-MMIO | CK-UC-MMIO | 与原事务身份和独立协议期望比较；未导出字段不计已查 | 6 / 6 | UNCERTAIN | [LsqWrapper.FC-UC-MMIO / uc&#95;mmio&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |
| FG-UNCACHE | FC-UC-REQ | CK-UC-REQ | 用独立事务账本按 robIdx/mid/sid 匹配请求与响应，检查唯一应答、无串单、方向正确与 pendingstate 时序；Store 响应字段裁剪不计 checked | 10 / 10 | UNCERTAIN | [LsqWrapper.FC-UC-REQ / uc&#95;req&#95;outcome](../results/20261226T090039Z-73d7fe86/coverage.html) | — |

<details><summary>CK-ALLOC-STATUS · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-ALLOC-STATUS-PTR | M-ALLOC-STATUS-PTR-ALLOC | pointer and deq/redirect status advance consistently after accepted allocation | planned | [C9](#case-9): PASS |
| SC-ALLOC-STATUS-PTR | M-ALLOC-STATUS-PTR-COMPLETE | pointer and deq status advance consistently after completion | planned | [C9](#case-9): PASS |
| SC-ALLOC-STATUS-SQFULL | M-ALLOC-STATUS-EMPTY-FULL | sqEmpty and sqFull assert only at consistent occupancy boundaries | planned | [C10](#case-10): PASS |
| SC-ALLOC-STATUS-SQFULL | M-ALLOC-STATUS-CAPACITY | exact LQ/SQ capacity and wrap-around boundary | gap: 真实容量 LQ=120 与 SQ=64x2 仅有整理文档推断，未经独立资料确认，无法作为精确边界 oracle | — |
| SC-ALLOC-STATUS-MMIOBUSY | M-ALLOC-STATUS-MMIOBUSY-REG | io&#95;rob&#95;mmioBusy is registered and not asynchronously cleared by reset | planned | [C8](#case-8): PASS |
| SC-ALLOC-STATUS-MMIOBUSY | M-ALLOC-STATUS-MMIOBUSY-OR | io&#95;rob&#95;mmioBusy equals previous-cycle OR of internal branch mmioBusy | gap: 两个分支 mmioBusy 为内部连线未导出，无法独立观察其 OR 输入，需消费者合同或间接相位证明 | — |
| SC-ALLOC-STATUS-PTR | M-ALLOC-STATUS-UNEXPORTED | lqEmpty lqFull lq&#95;rep&#95;full physicalStoreQueueFull rarValidCount status outputs | gap: 这些状态端口在生成 SV 中被裁剪 OP-04，本层无法观察，需上层承接或补导出 | — |

</details>

<details><summary>CK-ENQ-GATE · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-ENQ-GATE-LOAD | M-ENQ-GATE-LOAD-ALLOC | Load-only valid enq allocates exactly one LoadQueue entry | planned | [C11](#case-11): PASS |
| SC-ENQ-GATE-STORE | M-ENQ-GATE-STORE-ALLOC | Store-only valid enq allocates exactly one StoreQueue entry | planned | [C1](#case-1): PASS |
| SC-ENQ-GATE-MASK | M-ENQ-GATE-MASK-VALID0 | valid=0 payload causes no allocation on either branch | planned | [C12](#case-12): PASS |
| SC-ENQ-GATE-MASK | M-ENQ-GATE-MASK-NEEDALLOC0 | valid=1 with needAlloc=0 causes no allocation | planned | [C12](#case-12): PASS |
| SC-ENQ-GATE-MULTILANE | M-ENQ-GATE-MULTILANE | mixed multi-lane enq allocates each active lane to its own branch without cross-lane bleed | planned | [C13](#case-13): PASS |
| SC-ENQ-GATE-DUAL | M-ENQ-GATE-DUAL | needAlloc both bits set dual-branch allocation behavior | gap: needAlloc 两位同时为 1 的合法编码与分配语义未经设计 owner 确认，设计规格 3.3 仅列为接口域探针，无法定义独立 expected | — |

</details>

<details><summary>CK-EXC · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-EXC-LOAD | M-EXC-LOAD-FIELDS | ldExceptionInfo visible fields match original Load exception identity and values | planned | [C14](#case-14): PASS |
| SC-EXC-LOAD | M-EXC-LOAD-NO-FALSE | non-exception Load produces no ldExceptionInfo valid | planned | [C14](#case-14): PASS |
| SC-EXC-STORE | M-EXC-STORE-FIELDS | stExceptionInfo visible fields match original Store exception identity and values | planned | [C15](#case-15): PASS |
| SC-EXC-STORE | M-EXC-STORE-NO-FALSE | non-exception Store produces no stExceptionInfo valid | planned | [C15](#case-15): PASS |
| SC-EXC-LOAD | M-EXC-CROPPED-LOAD | full 24-bit exceptionVec and vaNeedExt vstart vl fields | gap: ldExceptionInfo 仅导出 10 位 exceptionVec 且缺 vaNeedExt vstart vl OP-01 | — |
| SC-EXC-STORE | M-EXC-CROPPED-STORE | Store GP address fields and remaining exceptionVec bits | gap: stExceptionInfo 仅导出 2 位 exceptionVec 且无 gpaddr isForVSnonLeafPTE OP-01 | — |
| SC-EXC-PRIORITY | M-EXC-PRIORITY | exception priority and timing relative to completion | gap: 异常优先级与完成退休流水关系未确认 | — |

</details>

<details><summary>CK-BYPASS · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-BYPASS-NC | M-BYPASS-NC-S1 | bypass s1Resp paddr matches NC Load physical address | planned | [C18](#case-18): PASS |
| SC-BYPASS-NC | M-BYPASS-NC-S2-DATA | bypass s2Resp data matches independent uncache response for NC Load | planned | [C18](#case-18): PASS |
| SC-BYPASS-MMIO | M-BYPASS-MMIO | MMIO replay bypass returns matching address and data | planned | [C16](#case-16): PASS |
| SC-BYPASS-MMIO | M-BYPASS-ERR-MAP | nderr and derr mapping from uncache error fields | gap: bypass 通道语义与错误字段来源未确认 | — |
| SC-BYPASS-MULTILANE | M-BYPASS-MULTILANE | concurrent bypass lanes preserve per-lane identity without mix-up | planned | [C17](#case-17): PASS |
| SC-BYPASS-NC | M-BYPASS-PHASE | s0Req to s1Resp and s2Resp fixed pipeline latency | gap: bypass s1 s2 与 s0Req 固定流水关系无独立依据 | — |
| SC-BYPASS-NC | M-BYPASS-NO-READY | single-cycle s0Req valid produces exactly one query without ready handshake | planned | [C18](#case-18): PASS |

</details>

<details><summary>CK-FORWARD · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-FORWARD-HIT | M-FORWARD-HIT-MASK | forwardMask matches per-byte PA window of youngest older Store | planned | [C19](#case-19): PASS |
| SC-FORWARD-HIT | M-FORWARD-HIT-DATA | forwardData bytes match Store data for matching byte positions | planned | [C19](#case-19): PASS |
| SC-FORWARD-MISS | M-FORWARD-MISS-NO-DATA | non-matching address produces no forwarded data for query bytes | planned | [C22](#case-22): PASS |
| SC-FORWARD-INVALID | M-FORWARD-INVALID-NO-FALSE | incomplete Store data or address does not forward false data | planned | [C20](#case-20): PASS |
| SC-FORWARD-INVALID | M-FORWARD-INVALID-CLASS | addrInvalid dataInvalid matchInvalid forwardInvalid classification for alias range and cross-page cases | gap: 缺地址 缺数据 别名 跨字 跨页 invalid 合同未确认 | — |
| SC-FORWARD-KILL | M-FORWARD-KILL | s1Kill cancels the corresponding lane query without s2Resp | planned | [C21](#case-21): PASS |
| SC-FORWARD-HIT | M-FORWARD-PHASE | s0 to s1 to s2 pipeline phase and s1Kill effective cycle | gap: forward 响应相位与 kill 生效拍无独立依据 | — |
| SC-FORWARD-HIT | M-FORWARD-UNEXPORTED | full exceptionVec and invalid detail fields | gap: forward 仅导出裁剪后的 uop exceptionVec 子集与可见 invalid 字段 OP-01 | — |

</details>

<details><summary>CK-LDIN · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-LDIN-SINGLE | M-LDIN-IDENTITY | subsequent visible result is attributable to the same ldin Load identity | planned | [C24](#case-24): PASS |
| SC-LDIN-SINGLE | M-LDIN-NO-READY | single-cycle ldin valid submits exactly one transaction without ready handshake | planned | [C24](#case-24): PASS |
| SC-LDIN-REPINFO | M-LDIN-NC-MMIO | nc or mmio ldin routes to uncache bypass path with matching identity | planned | [C23](#case-23): PASS |
| SC-LDIN-REPINFO | M-LDIN-REP-CAUSE | rep&#95;info cause bits to replay or bypass outcome mapping | gap: rep&#95;info 各 cause 位语义与消费者合同未确认 | — |
| SC-LDIN-SINGLE | M-LDIN-PAYLOAD-SUBSET | full ldin payload retention in replay output | gap: replay payload 仅保留 ldin 字段子集 OP-08，未导出字段无法证明保持 | — |
| SC-LDIN-SINGLE | M-LDIN-EXC-BITS | full 24-bit exceptionVec propagation from ldin | gap: ldin 仅导出 10 位 exceptionVec OP-01，其余位不可驱动或观察 | — |

</details>

<details><summary>CK-LRQ-ALLOC · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-LRQ-ALLOC-SINGLE | M-LRQ-INDEX-ASSIGN | lrqAllocIndex matches independent LRQ allocation ledger | planned | [C26](#case-26): PASS |
| SC-LRQ-ALLOC-SINGLE | M-LRQ-CREDIT-RETURN | lrqCreditUpdate returned and snapshot fields change consistently with allocations and completions | planned | [C26](#case-26): PASS |
| SC-LRQ-ALLOC-MULTI | M-LRQ-MULTI-UNIQUE | concurrent lrqAlloc lanes receive unique indices without double allocation | planned | [C25](#case-25): PASS |
| SC-LRQ-CREDIT-BOUNDARY | M-LRQ-CREDIT-SNAPSHOT | snapshot&#95;valid and snapshot&#95;bits consistent at credit boundary | planned | [C27](#case-27): PASS |
| SC-LRQ-CREDIT-BOUNDARY | M-LRQ-CREDIT-BORROW | borrowAllowed and credit exhaustion rule | gap: returned snapshot borrowAllowed 精确规则与时序未确认 | — |
| SC-LRQ-ALLOC-SINGLE | M-LRQ-INDEX-TIMING | latency of lrqAllocIndex relative to lrqAlloc valid | gap: 分配索引相对 valid 的延迟无独立合同 | — |

</details>

<details><summary>CK-RAR-QUERY · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-RAR-QUERY-NUKE | M-RAR-QUERY-NUKE-1 | same-line RAR query returns resp&#95;valid with resp&#95;nuke=1 within bounded window | planned | [C29](#case-29): PASS |
| SC-RAR-QUERY-CONTROL | M-RAR-QUERY-NUKE-0 | non-matching-line RAR query returns resp&#95;valid with resp&#95;nuke=0 | planned | [C28](#case-28): PASS |
| SC-RAR-QUERY-CONTROL | M-RAR-QUERY-NC | nc RAR query response matches independent nc rule | planned | [C28](#case-28): PASS |
| SC-RAR-QUERY-REVOKE | M-RAR-QUERY-REVOKE | revoked RAR query does not produce spurious nuke response | planned | [C30](#case-30): PASS |
| SC-RAR-QUERY-REVOKE | M-RAR-QUERY-BACKPRESSURE | RAR query with req&#95;ready=0 is not accepted until handshake | planned | [C30](#case-30): PASS |
| SC-RAR-QUERY-REVOKE | M-RAR-QUERY-PHASE | revokeLastCycle revokeLastLastCycle release and resp&#95;valid phase relation | gap: RAR nuke revoke release 相位语义无独立合同，不能定义精确拍关系 | — |

</details>

<details><summary>CK-RAW-QUERY · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-RAW-QUERY-CONFLICT | M-RAW-QUERY-ACCEPT | rawNukeQuery request accepted exactly once on req&#95;valid and req&#95;ready edge | planned | [C31](#case-31): PASS |
| SC-RAW-QUERY-CONFLICT | M-RAW-QUERY-CONFLICT | conflicting query produces attributable visible consequence via rollback mdpTrain or recovery | planned | [C31](#case-31): PASS |
| SC-RAW-QUERY-NOCONFLICT | M-RAW-QUERY-NOCONFLICT | non-conflicting query produces no spurious rollback or mdpTrain | planned | [C32](#case-32): PASS |
| SC-RAW-QUERY-REVOKE | M-RAW-QUERY-REVOKE | revoked query produces no conflict consequence | planned | [C33](#case-33): PASS |
| SC-RAW-QUERY-REVOKE | M-RAW-QUERY-BACKPRESSURE | query with req&#95;ready=0 is not accepted until handshake | planned | [C33](#case-33): PASS |
| SC-RAW-QUERY-CONFLICT | M-RAW-QUERY-RESP | raw resp&#95;valid and resp&#95;nuke direct conflict result | gap: raw resp 端口未导出，无法直接比较冲突结果，需上层导出或消费者合同映射到可见后果 | — |

</details>

<details><summary>CK-REPLAY-OUT · FAIL: 1; PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-REPLAY-HANDSHAKE | M-REPLAY-HANDSHAKE-ONCE | replayable Load delivered exactly once on valid and ready edge | planned | [C35](#case-35): PASS, [C36](#case-36): PASS |
| SC-REPLAY-HANDSHAKE | M-REPLAY-PAYLOAD-MATCH | replay visible payload fields match original Load identity and metadata | planned | [C35](#case-35): FAIL, [C36](#case-36): PASS |
| SC-REPLAY-BACKPRESSURE | M-REPLAY-BACKPRESSURE-HOLD | replay payload and valid are not lost while ready=0 | planned | [C34](#case-34): PASS |
| SC-REPLAY-BACKPRESSURE | M-REPLAY-BACKPRESSURE-COMPLETE | backpressured replay completes exactly once after ready release | planned | [C34](#case-34): PASS |
| SC-REPLAY-MULTILANE | M-REPLAY-MULTILANE | concurrent replay lanes deliver distinct payloads without cross-lane mix-up | planned | [C37](#case-37): PASS |
| SC-REPLAY-BACKPRESSURE | M-REPLAY-HOLD-RULE | exact valid-not-ready hold or change rule | gap: replay 输出未 ready 时的保持规则无独立合同 | — |
| SC-REPLAY-HANDSHAKE | M-REPLAY-UNEXPORTED | unexported ldin fields in replay payload | gap: replay payload 缺少 paddr gpaddr nc mmio rep&#95;info 等字段 OP-08，无法证明这些字段保持 | — |

</details>

<details><summary>CK-REDIR · PASS: 7</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-REDIR-PARTIAL | M-REDIR-PARTIAL-CANCEL | younger suffix transactions are cancelled without ghost completion or side effects | planned | [C40](#case-40): PASS |
| SC-REDIR-PARTIAL | M-REDIR-PARTIAL-RETAIN | older unaffected transactions still complete correctly after partial redirect | planned | [C40](#case-40): PASS |
| SC-REDIR-PARTIAL | M-REDIR-ROLLBACK-FIELDS | visible nuke&#95;rollback and nack&#95;rollback fields match original affected transaction identity | planned | [C40](#case-40): PASS |
| SC-REDIR-PARTIAL | M-REDIR-RECOVER-PTR | lqRedirectPtr sqRedirectPtr and recoverStall indicate consistent recovery position | planned | [C40](#case-40): PASS |
| SC-REDIR-RETIRED-STORE | M-REDIR-RETIRED-STORE | already retired Store side effect is preserved across redirect | planned | [C41](#case-41): PASS |
| SC-REDIR-ALL | M-REDIR-ALL-CANCEL | all in-flight transactions cancelled and subsequent new allocation works | planned | [C38](#case-38): PASS |
| SC-REDIR-CONCURRENT | M-REDIR-CONCURRENT-NO-GHOST | redirect concurrent with new request produces no ghost completion or illegal ordering | planned | [C39](#case-39): PASS |
| SC-REDIR-PARTIAL | M-REDIR-CROPPED-FIELDS | asymmetric rollback fields and redirect ftq fields | gap: nuke nack mdpTrain 字段不对称且 brqRedirect 缺 ftqIdx ftqOffset isRVC OP-02 | — |
| SC-REDIR-CONCURRENT | M-REDIR-CONCURRENT-PRIORITY | exact redirect versus concurrent new request priority | gap: 并发优先级无独立合同 | — |
| SC-REDIR-SENT-BUFFERED | M-REDIR-SENT-BUFFERED | sent or buffered Load after redirect and same-slot reuse completion | gap: sent&#95;load buffered&#95;load 在 redirect 后继续出现及同槽复用完成未单列要求 | — |

</details>

<details><summary>CK-RESET · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-RESET-IDLE | M-RESET-IDLE-NO-SPURIOUS | reset while idle produces no spurious uncache req rollback or exception output | planned | [C42](#case-42): PASS |
| SC-RESET-IDLE | M-RESET-IDLE-PENDINGSTATE | after reset release pendingstate is idle and a new legal transaction works | planned | [C42](#case-42): PASS |
| SC-RESET-PIPELINE | M-RESET-PIPELINE-NO-SPURIOUS | reset edge does not create spurious valid pulses from no-reset pipelines | planned | [C43](#case-43): PASS |
| SC-RESET-PIPELINE | M-RESET-PIPELINE-RETAIN | exact post-reset value of no-reset mmioBusy and perf pipelines | gap: 无复位流水寄存器在 reset 前后的期望值依赖内部子模块复位属性与 perf 事件定义 OP-06 | — |
| SC-RESET-PIPELINE | M-RESET-PIPELINE-INIT | initial register state under ENABLE&#95;INITIAL&#95;REG&#95; and RANDOMIZE&#95;REG&#95;INIT | gap: initial 块仅在 RANDOMIZE&#95;REG&#95;INIT 时随机初始化，启动初值合同未确认 | — |
| SC-RESET-INFLIGHT | M-RESET-INFLIGHT-CANCEL | in-flight transaction cancellation or retention on reset | gap: 在途事务遇 reset 的取消或保留语义 open，缺设计 owner 确认 | — |
| SC-RESET-INFLIGHT | M-RESET-INFLIGHT-NEW-TX | post-reset new transaction behavior after in-flight reset | gap: 在途复位后新事务与迟到响应规则 open | — |
| SC-RESET-IDLE | M-RESET-RELEASE-TIMING | reset effective and release edge semantics for async versus no-reset registers | gap: reset 生效沿 释放沿及无复位寄存器排空规则未确认 | — |

</details>

<details><summary>CK-HINT-WAKE · PASS: 10</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-HINT-RELEASE | M-HINT-RELEASE-MATCH | release matching in-flight Load paddr permits expected progress | planned | [C46](#case-46): PASS |
| SC-HINT-RELEASE | M-HINT-RELEASE-NOMATCH | release with non-matching paddr does not unlock unrelated Load | planned | [C46](#case-46): PASS |
| SC-HINT-LOADWAKEUP | M-HINT-WAKEUP-MATCH | loadWakeup matching mshrId permits expected progress | planned | [C45](#case-45): PASS |
| SC-HINT-LOADWAKEUP | M-HINT-WAKEUP-NOMATCH | loadWakeup with non-matching mshrId does not unlock unrelated Load | planned | [C45](#case-45): PASS |
| SC-HINT-L2 | M-HINT-L2-MATCH | l2&#95;hint matching sourceId produces allowed progress or cancel | planned | [C44](#case-44): PASS |
| SC-HINT-L2 | M-HINT-L2-NOMATCH | l2&#95;hint with non-matching sourceId does not affect unrelated Load | planned | [C44](#case-44): PASS |
| SC-HINT-TLB | M-HINT-TLB-MATCH | tlb&#95;hint and fast&#95;tlb&#95;hint matching id produce allowed replay or refill progress | planned | [C47](#case-47): PASS |
| SC-HINT-TLB | M-HINT-TLB-NOMATCH | tlb hint with non-matching id does not affect unrelated Load | planned | [C47](#case-47): PASS |
| SC-HINT-WAKEUP-LRQ | M-HINT-WAKEUPLRQ-MATCH | wakeupToLRQ matching sqIdx permits expected Load progress | planned | [C48](#case-48): PASS |
| SC-HINT-WAKEUP-LRQ | M-HINT-WAKEUPLRQ-NOMATCH | wakeupToLRQ with non-matching sqIdx does not unlock unrelated Load | planned | [C48](#case-48): PASS |
| SC-HINT-CANCEL-GAP | M-HINT-CANCEL | wakeupToLRQCancel cancellation behavior | gap: wakeupToLRQCancel 在顶层与 LoadQueue 均无端口 OP-03，无法驱动或观察 | — |
| SC-HINT-L2 | M-HINT-SEMANTICS | exact hint matching priority and effect latency | gap: hint wakeup release 匹配规则 取消优先级与效果延迟未确认 | — |

</details>

<details><summary>CK-PERF · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-PERF-PIPELINE | M-PERF-REG-NO-ASYNC-CLEAR | io&#95;perf&#95;0..38&#95;value are not asynchronously cleared by reset edge | planned | [C49](#case-49): PASS |
| SC-PERF-PIPELINE | M-PERF-REG-NO-COMB | io&#95;perf&#95;0..38&#95;value change only on clock edges and not combinationally with mid-cycle input changes | planned | [C49](#case-49): PASS |
| SC-PERF-PIPELINE | M-PERF-RESET-HOLD | exact retained perf value across reset | gap: 无复位 perf 流水在 reset 后的保持值依赖子模块 perf 复位属性与事件历史 OP-06 | — |
| SC-PERF-EVENTS | M-PERF-EVENT-COUNTS | perf counter increments match event definitions | gap: 39 个 perf 事件定义未提供 FC-PERF open | — |
| SC-PERF-EVENTS | M-PERF-EVENT-MAP | io&#95;perf&#95;0..26 Load and 27..38 Store mapping and 2-cycle phase | gap: perf 事件映射与两级流水相位未独立确认 OP-06 | — |
| SC-PERF-EVENTS | M-PERF-SATURATION | 6-bit counter overflow or saturation behavior | gap: 6 位计数器溢出饱和语义未确认 | — |

</details>

<details><summary>CK-MDP · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-MDP-TRIGGER | M-MDP-TRIGGER | real Store Load conflict triggers mdpTrain within bounded window | planned | [C51](#case-51): PASS |
| SC-MDP-TRIGGER | M-MDP-FIELDS | mdpTrain visible FTQ RVC fields match original Load and Store identity | planned | [C51](#case-51): PASS |
| SC-MDP-NOCONFLICT | M-MDP-NO-SPURIOUS | no conflict produces no mdpTrain | planned | [C50](#case-50): PASS |
| SC-MDP-TRIGGER | M-MDP-TRIGGER-RULE | exact mdpTrain trigger condition and latency | gap: mdpTrain 触发条件与流水延迟未确认 | — |
| SC-MDP-TRIGGER | M-MDP-CROPPED | ftqIdx flag robIdx level identity fields | gap: mdpTrain 无 ftqIdx flag stFtqIdx flag robIdx level OP-02，裁剪字段无法检查 | — |

</details>

<details><summary>CK-SBUF · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-SBUF-HANDSHAKE | M-SBUF-DELIVER-ONCE | committed Store produces exactly one sbuffer handshake delivery | planned | [C53](#case-53): PASS |
| SC-SBUF-HANDSHAKE | M-SBUF-PAYLOAD-MATCH | sbuffer vaddr data mask addr wline match independent Store ledger | planned | [C53](#case-53): PASS |
| SC-SBUF-HANDSHAKE | M-SBUF-BACKPRESSURE-HOLD | sbuffer request is held without loss or duplication while ready=0 | planned | [C53](#case-53): PASS |
| SC-SBUF-MULTI | M-SBUF-MULTILANE | two sbuffer lanes deliver distinct Stores without mix-up | planned | [C54](#case-54): PASS |
| SC-SBUF-FLUSH | M-SBUF-FLUSH-NO-LOSS | committed Stores are not lost or duplicated across flush interaction | planned | [C52](#case-52): PASS |
| SC-SBUF-FLUSH | M-SBUF-FLUSH-CONTRACT | flushSbuffer valid empty and force&#95;write exact timing and meaning | gap: flush force&#95;write 合同与 CBO 特殊 Store 规则未确认 | — |
| SC-SBUF-HANDSHAKE | M-SBUF-UNEXPORTED | flushSbuffer isCmo and CMO metadata | gap: flushSbuffer.isCmo 端口未导出 | — |

</details>

<details><summary>CK-STA · PASS: 6</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-STA-BASIC | M-STA-BASIC-ACCEPT | valid storeAddrIn accepted with all fields and attributable subsequent Store behavior | planned | [C55](#case-55): PASS |
| SC-STA-S2-PAIR | M-STA-S2-PAIR | storeAddrInRe S2 attributes bind only to paired same-lane Store | planned | [C56](#case-56): PASS |
| SC-STA-S2-PAIR | M-STA-S2-BLEED | S2 attributes of one Store do not corrupt another in-flight Store | planned | [C56](#case-56): PASS |
| SC-STA-UQ | M-STA-UQ-HANDSHAKE | unalignQueueReq accepted exactly once on valid and ready edge | planned | [C57](#case-57): PASS |
| SC-STA-UQ | M-STA-UQ-BACKPRESSURE | unalignQueueReq with ready=0 does not alter queue state until handshake | planned | [C57](#case-57): PASS |
| SC-STA-BASIC | M-STA-SQID-GEN | STA sqIdx&#95;value maps to the correct live Store generation via external ledger | planned | [C55](#case-55): PASS |
| SC-STA-S2-PAIR | M-STA-PAIR-RULE | exact S2 pairing rule with storeAddrInRe lacking valid | gap: storeAddrInRe 无 valid 的配对合同与 SQ 代账规则未确认 OP-07 | — |

</details>

<details><summary>CK-STD · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-STD-BASIC | M-STD-DATA-SBUF | STD data appears correctly in subsequent sbuffer request | planned | [C58](#case-58): PASS |
| SC-STD-BASIC | M-STD-DATA-FORWARD | STD data appears correctly in subsequent forwardData | planned | [C58](#case-58): PASS |
| SC-STD-MULTILANE | M-STD-MULTILANE | concurrent STD lanes write only their own Store without cross-talk | planned | [C60](#case-60): PASS |
| SC-STD-IDENTITY | M-STD-IDENTITY-FLAGS | double-flag sqIdx selects correct in-flight Store generation | planned | [C59](#case-59): PASS |
| SC-STD-BASIC | M-STD-NO-READY | valid-only storeDataIn accepts one Store write per valid cycle | planned | [C58](#case-58): PASS |
| SC-STD-BASIC | M-STD-WRITE-TIMING | STD write visibility latency relative to STA and consumption | gap: STD 数据写入与后续可见延迟无独立依据 | — |

</details>

<details><summary>CK-UC-MMIO · PASS: 6</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-UC-MMIO-STORE | M-UC-MMIO-DELIVER | MMIO Store produces exactly one mmioStout handshake delivery | planned | [C65](#case-65): PASS |
| SC-UC-MMIO-STORE | M-UC-MMIO-FIELDS | mmioStout robIdx exceptionVec&#95;19&#95;7 debugInfo fields match original Store | planned | [C65](#case-65): PASS |
| SC-UC-MMIO-STORE | M-UC-MMIO-BACKPRESSURE | mmioStout is held without loss or duplicate while ready=0 | planned | [C65](#case-65): PASS |
| SC-UC-CMO-REQ | M-UC-CMO-REQ | CMO operation produces exactly one cmoOpReq handshake with matching address | planned | [C62](#case-62): PASS |
| SC-UC-CMO-REQ | M-UC-CMO-REQ-BACKPRESSURE | cmoOpReq is held without loss or duplicate while ready=0 | planned | [C62](#case-62): PASS |
| SC-UC-CMO-RESP | M-UC-CMO-RESP | cmoOpResp is consumed once on valid and ready and paired to its request | planned | [C63](#case-63): PASS |
| SC-UC-CMO-REQ | M-UC-CMO-OPCODE-MAP | cmoOpReq opcode encoding mapping | gap: CMO opcode 编码与优先级未确认 | — |
| SC-UC-CMO-ERR-HOLD | M-UC-CMO-ERR-HOLD | denied corrupt retention until Store WB | gap: Cache denied corrupt 保持至 WB 的规则未单列要求且缺独立合同 | — |
| SC-UC-CMO-RESP | M-UC-CMO-RESP-EFFECT | effect of denied corrupt on Store completion and priority | gap: 响应与请求的优先级及 denied corrupt 后果未确认 | — |
| SC-UC-MMIO-STORE | M-UC-MMIO-UNEXPORTED | unexported mmioStout fields and Store response fields | gap: mmioStout 仅导出 robIdx exceptionVec&#95;19&#95;7 debugInfo&#95;isMMIO isNCIO | — |

</details>

<details><summary>CK-UC-REQ · PASS: 10</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| SC-UC-LOAD-REQ | M-UC-REQ-LOAD | Load uncache request fires with matching robIdx cmd addr vaddr data mask id nc memBackTypeMM | planned | [C64](#case-64): PASS |
| SC-UC-STORE-REQ | M-UC-REQ-STORE | Store uncache request fires with matching address vaddr data mask and cmd fixed to 1 | planned | [C70](#case-70): PASS |
| SC-UC-ARBITRATION | M-UC-ARB-AGE | older branch wins uncache arbitration by ROB flag value isFormer age | planned | [C61](#case-61): PASS |
| SC-UC-ARBITRATION | M-UC-ARB-TIE-STORE | same ROB identity tie selects Store branch | planned | [C61](#case-61): PASS |
| SC-UC-SERIAL | M-UC-BUSY-SUPPRESS | uncache&#95;req&#95;valid is 0 while pendingstate is busy | planned | [C69](#case-69): PASS |
| SC-UC-SERIAL | M-UC-IDRESP-NOCLEAR | uncache&#95;idResp&#95;valid does not clear pendingstate wait | planned | [C69](#case-69): PASS |
| SC-UC-SERIAL | M-UC-RESP-CLEAR | uncache&#95;resp&#95;valid clears pendingstate back to idle | planned | [C69](#case-69): PASS |
| SC-UC-OUTSTANDING-NC | M-UC-OUTSTANDING-NC | outstanding and nc request keeps pendingstate idle after fire | planned | [C66](#case-66): PASS |
| SC-UC-RESP-ROUTE | M-UC-RESP-ROUTE | idResp and resp route by their own is2lq without cross-talk | planned | [C68](#case-68): PASS |
| SC-UC-REQ-BACKPRESSURE | M-UC-BACKPRESSURE-HOLD | uncache request payload and valid hold while ready=0 and fire once on ready | planned | [C67](#case-67): PASS |
| SC-UC-STORE-REQ | M-UC-STORE-RESP-FIELDS | Store branch uncache response data id error nderr delivery | gap: StoreQueue 子块仅保留 resp&#95;valid 与 idResp valid is2lq OP-05，无法证明 Store 响应字段消费 | — |
| SC-UC-LOAD-REQ | M-UC-REQ-DIRECTION | request direction is2lq observation | gap: uncache&#95;req 无 is2lq 输出 OP-05，方向只能由外部账本推断 | — |
| SC-UC-SID-REUSE | M-UC-SID-REUSE | sid reuse and cancelled response return handling | gap: sid&#95;reuse 与 cancelled&#95;return 未单列要求且缺独立合同 | — |

</details>

### 验证范围与证据缺口

- 问题: native&#95;line&#95;coverage&#95;review&#95;missing
- 依据未确认的需求: FC-ENQ-GATE, FC-ALLOC-STATUS, FC-RAW-QUERY, FC-RAR-QUERY, FC-LDIN, FC-REPLAY-OUT, FC-FORWARD, FC-BYPASS, FC-LRQ-ALLOC, FC-STA, FC-STD, FC-SBUF, FC-MDP, FC-UC-REQ, FC-UC-MMIO, FC-REDIR, FC-RESET, FC-EXC, FC-HINT-WAKE, FC-PERF
- 范围排除项: SC-ENQ-GATE-DUAL, SC-UC-SID-REUSE, SC-UC-CMO-ERR-HOLD, SC-REDIR-SENT-BUFFERED, SC-RESET-INFLIGHT, SC-EXC-PRIORITY, SC-HINT-CANCEL-GAP, SC-PERF-EVENTS, static:S-AGEDET-ENQDEQ-1, static:S-AGEDET-READY-2, static:S-ARB16-PRIO-1, static:S-BFL96-WRAP-1, static:S-BFL96-UPD-1, static:S-BFL56-WRAP-1, static:S-BFL56-UPD-1, static:S-BFL36-WRAP-1, static:S-BFL36-UPD-1, static:S-BFL16-WRAP-1, static:S-BFL16-UPD-1, static:S-DELAY3-RST-1, static:S-DELAY1-RST-1, static:S-DELAY0-PHASE-1, static:S-DELAY3FV-RST-1, static:S-DELAY3-OFF-1, static:S-DELAY0-DATA-1, static:S-DELAY1-ADDR-1, static:S-DELAY1-WDATA-1, static:S-DELAY3-NORST-1, static:S-DELAY0-EN-1, static:S-DELAY1-NORST-1, static:S-DEQ-NC-1, static:S-DEQ-CROSS16-1, static:S-DEQ-PTRCNT-1, static:S-DEQ-WBID-1, static:S-DEQ-ERR-1, static:S-SBUF-WRAP-1, static:S-SBUF-LANE1-1, static:S-ARB2-STALL-1, static:S-ARB2-FAIR-1, static:S-FWD-RST-1, static:S-FWD-KILL-1, static:S-FWD-PREC-1, static:S-FWD-MASK-1, static:S-SCALA-ASSERT-1, static:S-LQ-PERF-1, static:S-RAR-UNREADY-1, static:S-RAR-REVOKE-1, static:S-RAR-LQFULL-1, static:S-RAW-QUERY-1, static:S-RAW-RST-1, static:S-RAW-DUAL-1, static:S-RAW-DATAVALID-1, static:S-REPLAY-FULLVA-1, static:S-REPLAY-SPECIAL-1, static:S-REPLAY-COLD-1, static:S-REPLAY-CREDIT-1, static:S-UC-EXCPRIO-1, static:S-UC-WAKEUP-1, static:S-UC-REDIR-1, static:S-UC-BYPASS-1, static:S-LQMASK-MULTI-1, static:S-LQMASK-RST-1, static:S-LQPA-MULTI-1, static:S-LQPA-RST-1, static:S-LQPA-ENC-1, static:S-LQPA1-LINE-1, static:S-LQPA1-RST-1, static:S-LQWRAP-PEND-1, static:S-LQWRAP-NC-1, static:S-LQWRAP-SELECT-1, static:S-LQWRAP-PERF-1, static:S-MEM-UNCACHE-1, static:S-MEM-VIOL-1, static:S-MEM-FLUSH-1, static:S-MEM-SBEMPTY-1, static:S-PSQ-FULL-1, static:S-PSQ-NORST-1, static:S-PSQ-REDIR-1, static:S-PSQ-PORT-1, static:S-PSQ-EMPTY-1, static:S-PIPEREG-RST-1, static:S-SQ-PERF-1, static:S-SQ-EMPTY-1, static:S-TWOARB-FAIR-1, static:S-TWOARB-READY-1, static:S-UNALIGN-DUAL-1, static:S-UNALIGN-REDIR-1, static:S-UNALIGN-RST-1, static:S-UNCENT0-WAKE-1, static:S-UNCENT-NCORDER-1, static:S-UNCENT-MASK-1, static:S-UNCENT-FLUSH-1, static:S-UNCENT1-WAKE-1, static:S-UNCENT1-SLAVE-1, static:S-UNCENT1-NCORDER-1, static:S-UNCENT10-MID-1, static:S-UNCENT10-WAKE-1, static:S-UNCENT10-FLUSH-1, static:S-UNCENT11-MID-1, static:S-UNCENT11-WAKE-1, static:S-UNCENT12-MID-1, static:S-UNCENT12-WAKE-1, static:S-UNCENT13-MID-1, static:S-UNCENT13-WAKE-1, static:S-UNCENT14-MID-1, static:S-UNCENT14-WAKE-1, static:S-UNCENT15-MID-1, static:S-UNCENT15-WAKE-1, static:S-UNCENT2-MID-1, static:S-UNCENT2-WAKE-1, static:S-UNCENT3-MID-1, static:S-UNCENT3-WAKE-1, static:S-UNCENT4-MID-1, static:S-UNCENT4-WAKE-1, static:S-UNCENT5-MID-1, static:S-UNCENT5-WAKE-1, static:S-UNCENT6-MID-1, static:S-UNCENT6-WAKE-1, static:S-UNCENT7-MID-1, static:S-UNCENT7-WAKE-1, static:S-UNCENT8-MID-1, static:S-UNCENT8-WAKE-1, static:S-UNCENT9-MID-1, static:S-UNCENT9-WAKE-1, static:S-VLQ-REDIR-1, static:S-VLQ-ENQBOUND-1, static:S-VLQ-COMMIT-1, static:S-VLQ-OVERFLOW-1, static:S-VLQ-STALL-1, static:S-VSQ-STATE-1, static:S-VSQ-REDIR-1, static:S-VSQ-PRECOMMIT-1, static:S-VSQ-RETIRE-1, static:S-VSQ-ENQWRAP-1
- 静态检查候选: id: S-AGEDET-ENQDEQ-1; source: LsqWrapper/AgeDetector&#95;36.sv; status: unconfirmed, id: S-AGEDET-READY-2; source: LsqWrapper/AgeDetector&#95;36.sv; status: unconfirmed, id: S-ARB16-PRIO-1; source: LsqWrapper/Arbiter16&#95;LqPtr.sv; status: unconfirmed, id: S-BFL96-WRAP-1; source: LsqWrapper/BitMapFreeList.sv; status: unconfirmed, id: S-BFL96-UPD-1; source: LsqWrapper/BitMapFreeList.sv; status: unconfirmed, id: S-BFL56-WRAP-1; source: LsqWrapper/BitMapFreeList&#95;1.sv; status: unconfirmed, id: S-BFL56-UPD-1; source: LsqWrapper/BitMapFreeList&#95;1.sv; status: unconfirmed, id: S-BFL36-WRAP-1; source: LsqWrapper/BitMapFreeList&#95;2.sv; status: unconfirmed, id: S-BFL36-UPD-1; source: LsqWrapper/BitMapFreeList&#95;2.sv; status: unconfirmed, id: S-BFL16-WRAP-1; source: LsqWrapper/BitMapFreeList&#95;3.sv; status: unconfirmed, id: S-BFL16-UPD-1; source: LsqWrapper/BitMapFreeList&#95;3.sv; status: unconfirmed, id: S-DELAY3-RST-1; source: LsqWrapper/DelayNWithValid.sv; status: unconfirmed, id: S-DELAY1-RST-1; source: LsqWrapper/DelayNWithValid&#95;113.sv; status: unconfirmed, id: S-DELAY0-PHASE-1; source: LsqWrapper/DelayNWithValid&#95;14.sv; status: unconfirmed, id: S-DELAY3FV-RST-1; source: LsqWrapper/DelayNWithValid&#95;158.sv; status: unconfirmed, id: S-DELAY3-OFF-1; source: LsqWrapper/DelayNWithValid&#95;159.sv; status: unconfirmed, id: S-DELAY0-DATA-1; source: LsqWrapper/DelayNWithValid&#95;17.sv; status: unconfirmed, id: S-DELAY1-ADDR-1; source: LsqWrapper/DelayNWithValid&#95;62.sv; status: unconfirmed, id: S-DELAY1-WDATA-1; source: LsqWrapper/DelayNWithValid&#95;65.sv; status: unconfirmed, id: S-DELAY3-NORST-1; source: LsqWrapper/DelayN&#95;10.sv; status: unconfirmed, id: S-DELAY0-EN-1; source: LsqWrapper/DelayN&#95;159.sv; status: unconfirmed, id: S-DELAY1-NORST-1; source: LsqWrapper/DelayN&#95;8.sv; status: unconfirmed, id: S-DEQ-NC-1; source: LsqWrapper/DeqModule.sv; status: unconfirmed, id: S-DEQ-CROSS16-1; source: LsqWrapper/DeqModule.sv; status: unconfirmed, id: S-DEQ-PTRCNT-1; source: LsqWrapper/DeqModule.sv; status: unconfirmed, id: S-DEQ-WBID-1; source: LsqWrapper/DeqModule.sv; status: unconfirmed, id: S-DEQ-ERR-1; source: LsqWrapper/DeqModule.sv; status: unconfirmed, id: S-SBUF-WRAP-1; source: LsqWrapper/EnterSbufferQueue.sv; status: unconfirmed, id: S-SBUF-LANE1-1; source: LsqWrapper/EnterSbufferQueue.sv; status: unconfirmed, id: S-ARB2-STALL-1; source: LsqWrapper/FastArbiter&#95;2.sv; status: unconfirmed, id: S-ARB2-FAIR-1; source: LsqWrapper/FastArbiter&#95;2.sv; status: unconfirmed, id: S-FWD-RST-1; source: LsqWrapper/ForwardModule.sv; status: unconfirmed, id: S-FWD-KILL-1; source: LsqWrapper/ForwardModule.sv; status: unconfirmed, id: S-FWD-PREC-1; source: LsqWrapper/ForwardModule.sv; status: unconfirmed, id: S-FWD-MASK-1; source: LsqWrapper/ForwardModule.sv; status: unconfirmed, id: S-SCALA-ASSERT-1; source: LsqWrapper/LSQWrapper.scala; status: unconfirmed, id: S-LQ-PERF-1; source: LsqWrapper/LoadQueue.sv; status: unconfirmed, id: S-RAR-UNREADY-1; source: LsqWrapper/LoadQueueRAR.sv; status: unconfirmed, id: S-RAR-REVOKE-1; source: LsqWrapper/LoadQueueRAR.sv; status: unconfirmed, id: S-RAR-LQFULL-1; source: LsqWrapper/LoadQueueRAR.sv; status: unconfirmed, id: S-RAW-QUERY-1; source: LsqWrapper/LoadQueueRAW.sv; status: unconfirmed, id: S-RAW-RST-1; source: LsqWrapper/LoadQueueRAW.sv; status: unconfirmed, id: S-RAW-DUAL-1; source: LsqWrapper/LoadQueueRAW.sv; status: unconfirmed, id: S-RAW-DATAVALID-1; source: LsqWrapper/LoadQueueRAW.sv; status: unconfirmed, id: S-REPLAY-FULLVA-1; source: LsqWrapper/LoadQueueReplay.sv; status: unconfirmed, id: S-REPLAY-SPECIAL-1; source: LsqWrapper/LoadQueueReplay.sv; status: unconfirmed, id: S-REPLAY-COLD-1; source: LsqWrapper/LoadQueueReplay.sv; status: unconfirmed, id: S-REPLAY-CREDIT-1; source: LsqWrapper/LoadQueueReplay.sv; status: unconfirmed, id: S-UC-EXCPRIO-1; source: LsqWrapper/LoadQueueUncache.sv; status: unconfirmed, id: S-UC-WAKEUP-1; source: LsqWrapper/LoadQueueUncache.sv; status: unconfirmed, id: S-UC-REDIR-1; source: LsqWrapper/LoadQueueUncache.sv; status: unconfirmed, id: S-UC-BYPASS-1; source: LsqWrapper/LoadQueueUncache.sv; status: unconfirmed, id: S-LQMASK-MULTI-1; source: LsqWrapper/LqMaskModule.sv; status: unconfirmed, id: S-LQMASK-RST-1; source: LsqWrapper/LqMaskModule.sv; status: unconfirmed, id: S-LQPA-MULTI-1; source: LsqWrapper/LqPAddrModule.sv; status: unconfirmed, id: S-LQPA-RST-1; source: LsqWrapper/LqPAddrModule.sv; status: unconfirmed, id: S-LQPA-ENC-1; source: LsqWrapper/LqPAddrModule.sv; status: unconfirmed, id: S-LQPA1-LINE-1; source: LsqWrapper/LqPAddrModule&#95;1.sv; status: unconfirmed, id: S-LQPA1-RST-1; source: LsqWrapper/LqPAddrModule&#95;1.sv; status: unconfirmed, id: S-LQWRAP-PEND-1; source: LsqWrapper/LsqWrapper.sv; status: unconfirmed, id: S-LQWRAP-NC-1; source: LsqWrapper/LsqWrapper.sv; status: unconfirmed, id: S-LQWRAP-SELECT-1; source: LsqWrapper/LsqWrapper.sv; status: unconfirmed, id: S-LQWRAP-PERF-1; source: LsqWrapper/LsqWrapper.sv; status: unconfirmed, id: S-MEM-UNCACHE-1; source: LsqWrapper/MemBlock.scala; status: unconfirmed, id: S-MEM-VIOL-1; source: LsqWrapper/MemBlock.scala; status: unconfirmed, id: S-MEM-FLUSH-1; source: LsqWrapper/MemBlock.scala; status: unconfirmed, id: S-MEM-SBEMPTY-1; source: LsqWrapper/MemBlock.scala; status: unconfirmed, id: S-PSQ-FULL-1; source: LsqWrapper/PhysicalStoreQueue.sv; status: unconfirmed, id: S-PSQ-NORST-1; source: LsqWrapper/PhysicalStoreQueue.sv; status: unconfirmed, id: S-PSQ-REDIR-1; source: LsqWrapper/PhysicalStoreQueue.sv; status: unconfirmed, id: S-PSQ-PORT-1; source: LsqWrapper/PhysicalStoreQueue.sv; status: unconfirmed, id: S-PSQ-EMPTY-1; source: LsqWrapper/PhysicalStoreQueue.sv; status: unconfirmed, id: S-PIPEREG-RST-1; source: LsqWrapper/PipelineRegModule.sv; status: unconfirmed, id: S-SQ-PERF-1; source: LsqWrapper/StoreQueue.sv; status: unconfirmed, id: S-SQ-EMPTY-1; source: LsqWrapper/StoreQueue.sv; status: unconfirmed, id: S-TWOARB-FAIR-1; source: LsqWrapper/TwoLevelRRArbiter&#95;1.sv; status: unconfirmed, id: S-TWOARB-READY-1; source: LsqWrapper/TwoLevelRRArbiter&#95;1.sv; status: unconfirmed, id: S-UNALIGN-DUAL-1; source: LsqWrapper/UnalignQueue.sv; status: unconfirmed, id: S-UNALIGN-REDIR-1; source: LsqWrapper/UnalignQueue.sv; status: unconfirmed, id: S-UNALIGN-RST-1; source: LsqWrapper/UnalignQueue.sv; status: unconfirmed, id: S-UNCENT0-WAKE-1; source: LsqWrapper/UncacheEntry.sv; status: unconfirmed, id: S-UNCENT-NCORDER-1; source: LsqWrapper/UncacheEntry.sv; status: unconfirmed, id: S-UNCENT-MASK-1; source: LsqWrapper/UncacheEntry.sv; status: unconfirmed, id: S-UNCENT-FLUSH-1; source: LsqWrapper/UncacheEntry.sv; status: unconfirmed, id: S-UNCENT1-WAKE-1; source: LsqWrapper/UncacheEntry&#95;1.sv; status: unconfirmed, id: S-UNCENT1-SLAVE-1; source: LsqWrapper/UncacheEntry&#95;1.sv; status: unconfirmed, id: S-UNCENT1-NCORDER-1; source: LsqWrapper/UncacheEntry&#95;1.sv; status: unconfirmed, id: S-UNCENT10-MID-1; source: LsqWrapper/UncacheEntry&#95;10.sv; status: unconfirmed, id: S-UNCENT10-WAKE-1; source: LsqWrapper/UncacheEntry&#95;10.sv; status: unconfirmed, id: S-UNCENT10-FLUSH-1; source: LsqWrapper/UncacheEntry&#95;10.sv; status: unconfirmed, id: S-UNCENT11-MID-1; source: LsqWrapper/UncacheEntry&#95;11.sv; status: unconfirmed, id: S-UNCENT11-WAKE-1; source: LsqWrapper/UncacheEntry&#95;11.sv; status: unconfirmed, id: S-UNCENT12-MID-1; source: LsqWrapper/UncacheEntry&#95;12.sv; status: unconfirmed, id: S-UNCENT12-WAKE-1; source: LsqWrapper/UncacheEntry&#95;12.sv; status: unconfirmed, id: S-UNCENT13-MID-1; source: LsqWrapper/UncacheEntry&#95;13.sv; status: unconfirmed, id: S-UNCENT13-WAKE-1; source: LsqWrapper/UncacheEntry&#95;13.sv; status: unconfirmed, id: S-UNCENT14-MID-1; source: LsqWrapper/UncacheEntry&#95;14.sv; status: unconfirmed, id: S-UNCENT14-WAKE-1; source: LsqWrapper/UncacheEntry&#95;14.sv; status: unconfirmed, id: S-UNCENT15-MID-1; source: LsqWrapper/UncacheEntry&#95;15.sv; status: unconfirmed, id: S-UNCENT15-WAKE-1; source: LsqWrapper/UncacheEntry&#95;15.sv; status: unconfirmed, id: S-UNCENT2-MID-1; source: LsqWrapper/UncacheEntry&#95;2.sv; status: unconfirmed, id: S-UNCENT2-WAKE-1; source: LsqWrapper/UncacheEntry&#95;2.sv; status: unconfirmed, id: S-UNCENT3-MID-1; source: LsqWrapper/UncacheEntry&#95;3.sv; status: unconfirmed, id: S-UNCENT3-WAKE-1; source: LsqWrapper/UncacheEntry&#95;3.sv; status: unconfirmed, id: S-UNCENT4-MID-1; source: LsqWrapper/UncacheEntry&#95;4.sv; status: unconfirmed, id: S-UNCENT4-WAKE-1; source: LsqWrapper/UncacheEntry&#95;4.sv; status: unconfirmed, id: S-UNCENT5-MID-1; source: LsqWrapper/UncacheEntry&#95;5.sv; status: unconfirmed, id: S-UNCENT5-WAKE-1; source: LsqWrapper/UncacheEntry&#95;5.sv; status: unconfirmed, id: S-UNCENT6-MID-1; source: LsqWrapper/UncacheEntry&#95;6.sv; status: unconfirmed, id: S-UNCENT6-WAKE-1; source: LsqWrapper/UncacheEntry&#95;6.sv; status: unconfirmed, id: S-UNCENT7-MID-1; source: LsqWrapper/UncacheEntry&#95;7.sv; status: unconfirmed, id: S-UNCENT7-WAKE-1; source: LsqWrapper/UncacheEntry&#95;7.sv; status: unconfirmed, id: S-UNCENT8-MID-1; source: LsqWrapper/UncacheEntry&#95;8.sv; status: unconfirmed, id: S-UNCENT8-WAKE-1; source: LsqWrapper/UncacheEntry&#95;8.sv; status: unconfirmed, id: S-UNCENT9-MID-1; source: LsqWrapper/UncacheEntry&#95;9.sv; status: unconfirmed, id: S-UNCENT9-WAKE-1; source: LsqWrapper/UncacheEntry&#95;9.sv; status: unconfirmed, id: S-VLQ-REDIR-1; source: LsqWrapper/VirtualLoadQueue.sv; status: unconfirmed, id: S-VLQ-ENQBOUND-1; source: LsqWrapper/VirtualLoadQueue.sv; status: unconfirmed, id: S-VLQ-COMMIT-1; source: LsqWrapper/VirtualLoadQueue.sv; status: unconfirmed, id: S-VLQ-OVERFLOW-1; source: LsqWrapper/VirtualLoadQueue.sv; status: unconfirmed, id: S-VLQ-STALL-1; source: LsqWrapper/VirtualLoadQueue.sv; status: unconfirmed, id: S-VSQ-STATE-1; source: LsqWrapper/VirtualStoreQueue.sv; status: unconfirmed, id: S-VSQ-REDIR-1; source: LsqWrapper/VirtualStoreQueue.sv; status: unconfirmed, id: S-VSQ-PRECOMMIT-1; source: LsqWrapper/VirtualStoreQueue.sv; status: unconfirmed, id: S-VSQ-RETIRE-1; source: LsqWrapper/VirtualStoreQueue.sv; status: unconfirmed, id: S-VSQ-ENQWRAP-1; source: LsqWrapper/VirtualStoreQueue.sv; status: unconfirmed
- 必须比较但仍缺失的矩阵项：checkpoint: CK-ALLOC-STATUS; id: M-ALLOC-STATUS-CAPACITY; outcome: exact LQ/SQ capacity and wrap-around boundary; reason: 真实容量 LQ=120 与 SQ=64x2 仅有整理文档推断，未经独立资料确认，无法作为精确边界 oracle; scenario: SC-ALLOC-STATUS-SQFULL; status: gap, checkpoint: CK-ALLOC-STATUS; id: M-ALLOC-STATUS-MMIOBUSY-OR; outcome: io&#95;rob&#95;mmioBusy equals previous-cycle OR of internal branch mmioBusy; reason: 两个分支 mmioBusy 为内部连线未导出，无法独立观察其 OR 输入，需消费者合同或间接相位证明; scenario: SC-ALLOC-STATUS-MMIOBUSY; status: gap, checkpoint: CK-ALLOC-STATUS; id: M-ALLOC-STATUS-UNEXPORTED; outcome: lqEmpty lqFull lq&#95;rep&#95;full physicalStoreQueueFull rarValidCount status outputs; reason: 这些状态端口在生成 SV 中被裁剪 OP-04，本层无法观察，需上层承接或补导出; scenario: SC-ALLOC-STATUS-PTR; status: gap, checkpoint: CK-RAW-QUERY; id: M-RAW-QUERY-RESP; outcome: raw resp&#95;valid and resp&#95;nuke direct conflict result; reason: raw resp 端口未导出，无法直接比较冲突结果，需上层导出或消费者合同映射到可见后果; scenario: SC-RAW-QUERY-CONFLICT; status: gap, checkpoint: CK-RAR-QUERY; id: M-RAR-QUERY-PHASE; outcome: revokeLastCycle revokeLastLastCycle release and resp&#95;valid phase relation; reason: RAR nuke revoke release 相位语义无独立合同，不能定义精确拍关系; scenario: SC-RAR-QUERY-REVOKE; status: gap, checkpoint: CK-LDIN; id: M-LDIN-REP-CAUSE; outcome: rep&#95;info cause bits to replay or bypass outcome mapping; reason: rep&#95;info 各 cause 位语义与消费者合同未确认; scenario: SC-LDIN-REPINFO; status: gap, checkpoint: CK-LDIN; id: M-LDIN-PAYLOAD-SUBSET; outcome: full ldin payload retention in replay output; reason: replay payload 仅保留 ldin 字段子集 OP-08，未导出字段无法证明保持; scenario: SC-LDIN-SINGLE; status: gap, checkpoint: CK-LDIN; id: M-LDIN-EXC-BITS; outcome: full 24-bit exceptionVec propagation from ldin; reason: ldin 仅导出 10 位 exceptionVec OP-01，其余位不可驱动或观察; scenario: SC-LDIN-SINGLE; status: gap, checkpoint: CK-REPLAY-OUT; id: M-REPLAY-HOLD-RULE; outcome: exact valid-not-ready hold or change rule; reason: replay 输出未 ready 时的保持规则无独立合同; scenario: SC-REPLAY-BACKPRESSURE; status: gap, checkpoint: CK-REPLAY-OUT; id: M-REPLAY-UNEXPORTED; outcome: unexported ldin fields in replay payload; reason: replay payload 缺少 paddr gpaddr nc mmio rep&#95;info 等字段 OP-08，无法证明这些字段保持; scenario: SC-REPLAY-HANDSHAKE; status: gap, checkpoint: CK-FORWARD; id: M-FORWARD-INVALID-CLASS; outcome: addrInvalid dataInvalid matchInvalid forwardInvalid classification for alias range and cross-page cases; reason: 缺地址 缺数据 别名 跨字 跨页 invalid 合同未确认; scenario: SC-FORWARD-INVALID; status: gap, checkpoint: CK-FORWARD; id: M-FORWARD-PHASE; outcome: s0 to s1 to s2 pipeline phase and s1Kill effective cycle; reason: forward 响应相位与 kill 生效拍无独立依据; scenario: SC-FORWARD-HIT; status: gap, checkpoint: CK-FORWARD; id: M-FORWARD-UNEXPORTED; outcome: full exceptionVec and invalid detail fields; reason: forward 仅导出裁剪后的 uop exceptionVec 子集与可见 invalid 字段 OP-01; scenario: SC-FORWARD-HIT; status: gap, checkpoint: CK-BYPASS; id: M-BYPASS-ERR-MAP; outcome: nderr and derr mapping from uncache error fields; reason: bypass 通道语义与错误字段来源未确认; scenario: SC-BYPASS-MMIO; status: gap, checkpoint: CK-BYPASS; id: M-BYPASS-PHASE; outcome: s0Req to s1Resp and s2Resp fixed pipeline latency; reason: bypass s1 s2 与 s0Req 固定流水关系无独立依据; scenario: SC-BYPASS-NC; status: gap, checkpoint: CK-LRQ-ALLOC; id: M-LRQ-CREDIT-BORROW; outcome: borrowAllowed and credit exhaustion rule; reason: returned snapshot borrowAllowed 精确规则与时序未确认; scenario: SC-LRQ-CREDIT-BOUNDARY; status: gap, checkpoint: CK-LRQ-ALLOC; id: M-LRQ-INDEX-TIMING; outcome: latency of lrqAllocIndex relative to lrqAlloc valid; reason: 分配索引相对 valid 的延迟无独立合同; scenario: SC-LRQ-ALLOC-SINGLE; status: gap, checkpoint: CK-STA; id: M-STA-PAIR-RULE; outcome: exact S2 pairing rule with storeAddrInRe lacking valid; reason: storeAddrInRe 无 valid 的配对合同与 SQ 代账规则未确认 OP-07; scenario: SC-STA-S2-PAIR; status: gap, checkpoint: CK-STD; id: M-STD-WRITE-TIMING; outcome: STD write visibility latency relative to STA and consumption; reason: STD 数据写入与后续可见延迟无独立依据; scenario: SC-STD-BASIC; status: gap, checkpoint: CK-SBUF; id: M-SBUF-FLUSH-CONTRACT; outcome: flushSbuffer valid empty and force&#95;write exact timing and meaning; reason: flush force&#95;write 合同与 CBO 特殊 Store 规则未确认; scenario: SC-SBUF-FLUSH; status: gap, checkpoint: CK-SBUF; id: M-SBUF-UNEXPORTED; outcome: flushSbuffer isCmo and CMO metadata; reason: flushSbuffer.isCmo 端口未导出; scenario: SC-SBUF-HANDSHAKE; status: gap, checkpoint: CK-MDP; id: M-MDP-TRIGGER-RULE; outcome: exact mdpTrain trigger condition and latency; reason: mdpTrain 触发条件与流水延迟未确认; scenario: SC-MDP-TRIGGER; status: gap, checkpoint: CK-MDP; id: M-MDP-CROPPED; outcome: ftqIdx flag robIdx level identity fields; reason: mdpTrain 无 ftqIdx flag stFtqIdx flag robIdx level OP-02，裁剪字段无法检查; scenario: SC-MDP-TRIGGER; status: gap, checkpoint: CK-UC-REQ; id: M-UC-STORE-RESP-FIELDS; outcome: Store branch uncache response data id error nderr delivery; reason: StoreQueue 子块仅保留 resp&#95;valid 与 idResp valid is2lq OP-05，无法证明 Store 响应字段消费; scenario: SC-UC-STORE-REQ; status: gap, checkpoint: CK-UC-REQ; id: M-UC-REQ-DIRECTION; outcome: request direction is2lq observation; reason: uncache&#95;req 无 is2lq 输出 OP-05，方向只能由外部账本推断; scenario: SC-UC-LOAD-REQ; status: gap, checkpoint: CK-UC-MMIO; id: M-UC-CMO-OPCODE-MAP; outcome: cmoOpReq opcode encoding mapping; reason: CMO opcode 编码与优先级未确认; scenario: SC-UC-CMO-REQ; status: gap, checkpoint: CK-UC-MMIO; id: M-UC-CMO-RESP-EFFECT; outcome: effect of denied corrupt on Store completion and priority; reason: 响应与请求的优先级及 denied corrupt 后果未确认; scenario: SC-UC-CMO-RESP; status: gap, checkpoint: CK-UC-MMIO; id: M-UC-MMIO-UNEXPORTED; outcome: unexported mmioStout fields and Store response fields; reason: mmioStout 仅导出 robIdx exceptionVec&#95;19&#95;7 debugInfo&#95;isMMIO isNCIO; scenario: SC-UC-MMIO-STORE; status: gap, checkpoint: CK-REDIR; id: M-REDIR-CROPPED-FIELDS; outcome: asymmetric rollback fields and redirect ftq fields; reason: nuke nack mdpTrain 字段不对称且 brqRedirect 缺 ftqIdx ftqOffset isRVC OP-02; scenario: SC-REDIR-PARTIAL; status: gap, checkpoint: CK-REDIR; id: M-REDIR-CONCURRENT-PRIORITY; outcome: exact redirect versus concurrent new request priority; reason: 并发优先级无独立合同; scenario: SC-REDIR-CONCURRENT; status: gap, checkpoint: CK-RESET; id: M-RESET-PIPELINE-RETAIN; outcome: exact post-reset value of no-reset mmioBusy and perf pipelines; reason: 无复位流水寄存器在 reset 前后的期望值依赖内部子模块复位属性与 perf 事件定义 OP-06; scenario: SC-RESET-PIPELINE; status: gap, checkpoint: CK-RESET; id: M-RESET-PIPELINE-INIT; outcome: initial register state under ENABLE&#95;INITIAL&#95;REG&#95; and RANDOMIZE&#95;REG&#95;INIT; reason: initial 块仅在 RANDOMIZE&#95;REG&#95;INIT 时随机初始化，启动初值合同未确认; scenario: SC-RESET-PIPELINE; status: gap, checkpoint: CK-RESET; id: M-RESET-RELEASE-TIMING; outcome: reset effective and release edge semantics for async versus no-reset registers; reason: reset 生效沿 释放沿及无复位寄存器排空规则未确认; scenario: SC-RESET-IDLE; status: gap, checkpoint: CK-EXC; id: M-EXC-CROPPED-LOAD; outcome: full 24-bit exceptionVec and vaNeedExt vstart vl fields; reason: ldExceptionInfo 仅导出 10 位 exceptionVec 且缺 vaNeedExt vstart vl OP-01; scenario: SC-EXC-LOAD; status: gap, checkpoint: CK-EXC; id: M-EXC-CROPPED-STORE; outcome: Store GP address fields and remaining exceptionVec bits; reason: stExceptionInfo 仅导出 2 位 exceptionVec 且无 gpaddr isForVSnonLeafPTE OP-01; scenario: SC-EXC-STORE; status: gap, checkpoint: CK-HINT-WAKE; id: M-HINT-SEMANTICS; outcome: exact hint matching priority and effect latency; reason: hint wakeup release 匹配规则 取消优先级与效果延迟未确认; scenario: SC-HINT-L2; status: gap, checkpoint: CK-PERF; id: M-PERF-RESET-HOLD; outcome: exact retained perf value across reset; reason: 无复位 perf 流水在 reset 后的保持值依赖子模块 perf 复位属性与事件历史 OP-06; scenario: SC-PERF-PIPELINE; status: gap

Toffee 功能覆盖率：100.00%。覆盖检查达标：true。原生覆盖是否必需：true；审阅状态：missing。

| 原生指标 | 采集状态 | 命中 / 总数 | 零命中点 | 原始覆盖率 | 有效覆盖率 | 有依据排除 | 可选缺口 | 目标 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 行覆盖 | collected | 29922 / 51987 | 22065 | 57.56% | 57.56% | 0 | 0 | 99% (below&#95;threshold) |
| 分支覆盖 | collected | 2790 / 3324 | 534 | 83.94% | 83.94% | 0 | 0 | 99% (below&#95;threshold) |
| 翻转覆盖 | collected | 96872 / 131552 | 34680 | 73.64% | 73.64% | 0 | 0 | 90% (below&#95;threshold) |

覆盖率产物：[results/20261226T090039Z-73d7fe86/functional-coverage.json](../results/20261226T090039Z-73d7fe86/functional-coverage.json)；[results/20261226T090039Z-73d7fe86/coverage.html](../results/20261226T090039Z-73d7fe86/coverage.html)；[results/20261226T090039Z-73d7fe86/native/2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3/coverage.dat](../results/20261226T090039Z-73d7fe86/native/2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3/coverage.dat)

### 场景与用例追溯

每行对应一个计划合同。关联项是带场景标签且 call 阶段通过或失败的非自检用例，并不证明 DUT 已原生执行或检查了每个字段。原始用例结果不等于需求结论，同一用例可关联多个场景。

维护中的合同：[设计规格](spec/design/LsqWrapper.md)；[验证计划](spec/verification/LsqWrapper.md)；[人工审阅](reviews)。

| 场景 | 需求 / 依据 | 来源 | 范围 / 原因 | call 阶段用例 | 原始结果 |
|---|---|---|---|---|---|
| SC-ALLOC-STATUS-MMIOBUSY | FC-ALLOC-STATUS / inferred | [LsqWrapper/LsqWrapper.sv&#35;990-1012,LsqWrapper/LsqWrapper.sv&#35;1425-1426,LsqWrapper/LsqWrapper.sv&#35;3045](../../LsqWrapper/LsqWrapper.sv#990-1012%2CLsqWrapper%2FLsqWrapper.sv%231425-1426%2CLsqWrapper%2FLsqWrapper.sv%233045) | active | [C8](#case-8) | PASS: 1 |
| SC-ALLOC-STATUS-PTR | FC-ALLOC-STATUS / inferred | [LsqWrapper/LsqWrapper.sv&#35;990-1012,LsqWrapper/LsqWrapper.sv&#35;1425-1426,LsqWrapper/LsqWrapper.sv&#35;3045](../../LsqWrapper/LsqWrapper.sv#990-1012%2CLsqWrapper%2FLsqWrapper.sv%231425-1426%2CLsqWrapper%2FLsqWrapper.sv%233045) | active | [C9](#case-9) | PASS: 1 |
| SC-ALLOC-STATUS-SQFULL | FC-ALLOC-STATUS / inferred | [LsqWrapper/LsqWrapper.sv&#35;990-1012,LsqWrapper/LsqWrapper.sv&#35;1425-1426,LsqWrapper/LsqWrapper.sv&#35;3045](../../LsqWrapper/LsqWrapper.sv#990-1012%2CLsqWrapper%2FLsqWrapper.sv%231425-1426%2CLsqWrapper%2FLsqWrapper.sv%233045) | active | [C10](#case-10) | PASS: 1 |
| SC-BYPASS-MMIO | FC-BYPASS / inferred | [LsqWrapper/LsqWrapper.sv&#35;540-572](../../LsqWrapper/LsqWrapper.sv#540-572) | active | [C16](#case-16) | PASS: 1 |
| SC-BYPASS-MULTILANE | FC-BYPASS / inferred | [LsqWrapper/LsqWrapper.sv&#35;540-572](../../LsqWrapper/LsqWrapper.sv#540-572) | active | [C17](#case-17) | PASS: 1 |
| SC-BYPASS-NC | FC-BYPASS / inferred | [LsqWrapper/LsqWrapper.sv&#35;540-572](../../LsqWrapper/LsqWrapper.sv#540-572) | active | [C18](#case-18) | PASS: 1 |
| SC-ENQ-GATE-DUAL | FC-ENQ-GATE / inferred | [LsqWrapper/LsqWrapper.sv&#35;54-141,LsqWrapper/LsqWrapper.sv&#35;1628-1659,LsqWrapper/LSQWrapper.scala&#35;173-205](../../LsqWrapper/LsqWrapper.sv#54-141%2CLsqWrapper%2FLsqWrapper.sv%231628-1659%2CLsqWrapper%2FLSQWrapper.scala%23173-205) | deferred / needAlloc 两位同时为 1 的合法编码与分配语义未确认，无法定义独立 expected | 没有记录到匹配的 call 阶段候选用例 | — |
| SC-ENQ-GATE-LOAD | FC-ENQ-GATE / inferred | [LsqWrapper/LsqWrapper.sv&#35;54-141,LsqWrapper/LsqWrapper.sv&#35;1628-1659,LsqWrapper/LSQWrapper.scala&#35;173-205](../../LsqWrapper/LsqWrapper.sv#54-141%2CLsqWrapper%2FLsqWrapper.sv%231628-1659%2CLsqWrapper%2FLSQWrapper.scala%23173-205) | active | [C11](#case-11) | PASS: 1 |
| SC-ENQ-GATE-MASK | FC-ENQ-GATE / inferred | [LsqWrapper/LsqWrapper.sv&#35;54-141,LsqWrapper/LsqWrapper.sv&#35;1628-1659,LsqWrapper/LSQWrapper.scala&#35;173-205](../../LsqWrapper/LsqWrapper.sv#54-141%2CLsqWrapper%2FLsqWrapper.sv%231628-1659%2CLsqWrapper%2FLSQWrapper.scala%23173-205) | active | [C12](#case-12) | PASS: 1 |
| SC-ENQ-GATE-MULTILANE | FC-ENQ-GATE / inferred | [LsqWrapper/LsqWrapper.sv&#35;54-141,LsqWrapper/LsqWrapper.sv&#35;1628-1659,LsqWrapper/LSQWrapper.scala&#35;173-205](../../LsqWrapper/LsqWrapper.sv#54-141%2CLsqWrapper%2FLsqWrapper.sv%231628-1659%2CLsqWrapper%2FLSQWrapper.scala%23173-205) | active | [C13](#case-13) | PASS: 1 |
| SC-ENQ-GATE-STORE | FC-ENQ-GATE / inferred | [LsqWrapper/LsqWrapper.sv&#35;54-141,LsqWrapper/LsqWrapper.sv&#35;1628-1659,LsqWrapper/LSQWrapper.scala&#35;173-205](../../LsqWrapper/LsqWrapper.sv#54-141%2CLsqWrapper%2FLsqWrapper.sv%231628-1659%2CLsqWrapper%2FLSQWrapper.scala%23173-205) | active | [C1](#case-1) | PASS: 1 |
| SC-EXC-LOAD | FC-EXC / inferred | [LsqWrapper/LsqWrapper.sv&#35;1051-1076](../../LsqWrapper/LsqWrapper.sv#1051-1076) | active | [C14](#case-14) | PASS: 1 |
| SC-EXC-PRIORITY | FC-EXC / inferred | [LsqWrapper/LsqWrapper.sv&#35;1051-1076](../../LsqWrapper/LsqWrapper.sv#1051-1076) | deferred / 异常优先级与完成退休流水关系未确认 | 没有记录到匹配的 call 阶段候选用例 | — |
| SC-EXC-STORE | FC-EXC / inferred | [LsqWrapper/LsqWrapper.sv&#35;1051-1076](../../LsqWrapper/LsqWrapper.sv#1051-1076) | active | [C15](#case-15) | PASS: 1 |
| SC-FORWARD-HIT | FC-FORWARD / inferred | [LsqWrapper/LsqWrapper.sv&#35;738-905](../../LsqWrapper/LsqWrapper.sv#738-905) | active | [C19](#case-19) | PASS: 1 |
| SC-FORWARD-INVALID | FC-FORWARD / inferred | [LsqWrapper/LsqWrapper.sv&#35;738-905](../../LsqWrapper/LsqWrapper.sv#738-905) | active | [C20](#case-20) | PASS: 1 |
| SC-FORWARD-KILL | FC-FORWARD / inferred | [LsqWrapper/LsqWrapper.sv&#35;738-905](../../LsqWrapper/LsqWrapper.sv#738-905) | active | [C21](#case-21) | PASS: 1 |
| SC-FORWARD-MISS | FC-FORWARD / inferred | [LsqWrapper/LsqWrapper.sv&#35;738-905](../../LsqWrapper/LsqWrapper.sv#738-905) | active | [C22](#case-22) | PASS: 1 |
| SC-HINT-CANCEL-GAP | FC-HINT-WAKE / inferred | [LsqWrapper/LsqWrapper.sv&#35;951-956,LsqWrapper/LsqWrapper.sv&#35;1013-1039](../../LsqWrapper/LsqWrapper.sv#951-956%2CLsqWrapper%2FLsqWrapper.sv%231013-1039) | deferred / wakeupToLRQCancel 在顶层与 LoadQueue 均无端口，无法驱动或观察 | 没有记录到匹配的 call 阶段候选用例 | — |
| SC-HINT-L2 | FC-HINT-WAKE / inferred | [LsqWrapper/LsqWrapper.sv&#35;951-956,LsqWrapper/LsqWrapper.sv&#35;1013-1039](../../LsqWrapper/LsqWrapper.sv#951-956%2CLsqWrapper%2FLsqWrapper.sv%231013-1039) | active | [C44](#case-44) | PASS: 1 |
| SC-HINT-LOADWAKEUP | FC-HINT-WAKE / inferred | [LsqWrapper/LsqWrapper.sv&#35;951-956,LsqWrapper/LsqWrapper.sv&#35;1013-1039](../../LsqWrapper/LsqWrapper.sv#951-956%2CLsqWrapper%2FLsqWrapper.sv%231013-1039) | active | [C45](#case-45) | PASS: 1 |
| SC-HINT-RELEASE | FC-HINT-WAKE / inferred | [LsqWrapper/LsqWrapper.sv&#35;951-956,LsqWrapper/LsqWrapper.sv&#35;1013-1039](../../LsqWrapper/LsqWrapper.sv#951-956%2CLsqWrapper%2FLsqWrapper.sv%231013-1039) | active | [C46](#case-46) | PASS: 1 |
| SC-HINT-TLB | FC-HINT-WAKE / inferred | [LsqWrapper/LsqWrapper.sv&#35;951-956,LsqWrapper/LsqWrapper.sv&#35;1013-1039](../../LsqWrapper/LsqWrapper.sv#951-956%2CLsqWrapper%2FLsqWrapper.sv%231013-1039) | active | [C47](#case-47) | PASS: 1 |
| SC-HINT-WAKEUP-LRQ | FC-HINT-WAKE / inferred | [LsqWrapper/LsqWrapper.sv&#35;951-956,LsqWrapper/LsqWrapper.sv&#35;1013-1039](../../LsqWrapper/LsqWrapper.sv#951-956%2CLsqWrapper%2FLsqWrapper.sv%231013-1039) | active | [C48](#case-48) | PASS: 1 |
| SC-LDIN-REPINFO | FC-LDIN / inferred | [LsqWrapper/LsqWrapper.sv&#35;235-465](../../LsqWrapper/LsqWrapper.sv#235-465) | active | [C23](#case-23) | PASS: 1 |
| SC-LDIN-SINGLE | FC-LDIN / inferred | [LsqWrapper/LsqWrapper.sv&#35;235-465](../../LsqWrapper/LsqWrapper.sv#235-465) | active | [C24](#case-24) | PASS: 1 |
| SC-LRQ-ALLOC-MULTI | FC-LRQ-ALLOC / inferred | [LsqWrapper/LsqWrapper.sv&#35;573-597](../../LsqWrapper/LsqWrapper.sv#573-597) | active | [C25](#case-25) | PASS: 1 |
| SC-LRQ-ALLOC-SINGLE | FC-LRQ-ALLOC / inferred | [LsqWrapper/LsqWrapper.sv&#35;573-597](../../LsqWrapper/LsqWrapper.sv#573-597) | active | [C26](#case-26) | PASS: 1 |
| SC-LRQ-CREDIT-BOUNDARY | FC-LRQ-ALLOC / inferred | [LsqWrapper/LsqWrapper.sv&#35;573-597](../../LsqWrapper/LsqWrapper.sv#573-597) | active | [C27](#case-27) | PASS: 1 |
| SC-MDP-NOCONFLICT | FC-MDP / inferred | [LsqWrapper/LsqWrapper.sv&#35;944-950](../../LsqWrapper/LsqWrapper.sv#944-950) | active | [C50](#case-50) | PASS: 1 |
| SC-MDP-TRIGGER | FC-MDP / inferred | [LsqWrapper/LsqWrapper.sv&#35;944-950](../../LsqWrapper/LsqWrapper.sv#944-950) | active | [C51](#case-51) | PASS: 1 |
| SC-PERF-EVENTS | FC-PERF / open | [LsqWrapper/LsqWrapper.sv&#35;1079-1117,LsqWrapper/LsqWrapper.sv&#35;1427-1504](../../LsqWrapper/LsqWrapper.sv#1079-1117%2CLsqWrapper%2FLsqWrapper.sv%231427-1504) | deferred / 39 个 perf 事件定义、映射与溢出语义未提供 | 没有记录到匹配的 call 阶段候选用例 | — |
| SC-PERF-PIPELINE | FC-PERF / open | [LsqWrapper/LsqWrapper.sv&#35;1079-1117,LsqWrapper/LsqWrapper.sv&#35;1427-1504](../../LsqWrapper/LsqWrapper.sv#1079-1117%2CLsqWrapper%2FLsqWrapper.sv%231427-1504) | active | [C49](#case-49) | PASS: 1 |
| SC-RAR-QUERY-CONTROL | FC-RAR-QUERY / inferred | [LsqWrapper/LsqWrapper.sv&#35;193-234](../../LsqWrapper/LsqWrapper.sv#193-234) | active | [C28](#case-28) | PASS: 1 |
| SC-RAR-QUERY-NUKE | FC-RAR-QUERY / inferred | [LsqWrapper/LsqWrapper.sv&#35;193-234](../../LsqWrapper/LsqWrapper.sv#193-234) | active | [C29](#case-29) | PASS: 1 |
| SC-RAR-QUERY-REVOKE | FC-RAR-QUERY / inferred | [LsqWrapper/LsqWrapper.sv&#35;193-234](../../LsqWrapper/LsqWrapper.sv#193-234) | active | [C30](#case-30) | PASS: 1 |
| SC-RAW-QUERY-CONFLICT | FC-RAW-QUERY / inferred | [LsqWrapper/LsqWrapper.sv&#35;142-192,LsqWrapper/LsqWrapper.sv&#35;911-950](../../LsqWrapper/LsqWrapper.sv#142-192%2CLsqWrapper%2FLsqWrapper.sv%23911-950) | active | [C31](#case-31) | PASS: 1 |
| SC-RAW-QUERY-NOCONFLICT | FC-RAW-QUERY / inferred | [LsqWrapper/LsqWrapper.sv&#35;142-192,LsqWrapper/LsqWrapper.sv&#35;911-950](../../LsqWrapper/LsqWrapper.sv#142-192%2CLsqWrapper%2FLsqWrapper.sv%23911-950) | active | [C32](#case-32) | PASS: 1 |
| SC-RAW-QUERY-REVOKE | FC-RAW-QUERY / inferred | [LsqWrapper/LsqWrapper.sv&#35;142-192,LsqWrapper/LsqWrapper.sv&#35;911-950](../../LsqWrapper/LsqWrapper.sv#142-192%2CLsqWrapper%2FLsqWrapper.sv%23911-950) | active | [C33](#case-33) | PASS: 1 |
| SC-REDIR-ALL | FC-REDIR / inferred | [LsqWrapper/LsqWrapper.sv&#35;49-53,LsqWrapper/LsqWrapper.sv&#35;911-943,LsqWrapper/LSQWrapper.scala&#35;207-273](../../LsqWrapper/LsqWrapper.sv#49-53%2CLsqWrapper%2FLsqWrapper.sv%23911-943%2CLsqWrapper%2FLSQWrapper.scala%23207-273) | active | [C38](#case-38) | PASS: 1 |
| SC-REDIR-CONCURRENT | FC-REDIR / inferred | [LsqWrapper/LsqWrapper.sv&#35;49-53,LsqWrapper/LsqWrapper.sv&#35;911-943,LsqWrapper/LSQWrapper.scala&#35;207-273](../../LsqWrapper/LsqWrapper.sv#49-53%2CLsqWrapper%2FLsqWrapper.sv%23911-943%2CLsqWrapper%2FLSQWrapper.scala%23207-273) | active | [C39](#case-39) | PASS: 1 |
| SC-REDIR-PARTIAL | FC-REDIR / inferred | [LsqWrapper/LsqWrapper.sv&#35;49-53,LsqWrapper/LsqWrapper.sv&#35;911-943,LsqWrapper/LSQWrapper.scala&#35;207-273](../../LsqWrapper/LsqWrapper.sv#49-53%2CLsqWrapper%2FLsqWrapper.sv%23911-943%2CLsqWrapper%2FLSQWrapper.scala%23207-273) | active | [C40](#case-40) | PASS: 1 |
| SC-REDIR-RETIRED-STORE | FC-REDIR / inferred | [LsqWrapper/LsqWrapper.sv&#35;49-53,LsqWrapper/LsqWrapper.sv&#35;911-943,LsqWrapper/LSQWrapper.scala&#35;207-273](../../LsqWrapper/LsqWrapper.sv#49-53%2CLsqWrapper%2FLsqWrapper.sv%23911-943%2CLsqWrapper%2FLSQWrapper.scala%23207-273) | active | [C41](#case-41) | PASS: 1 |
| SC-REDIR-SENT-BUFFERED | FC-REDIR / inferred | [LsqWrapper/LsqWrapper.sv&#35;49-53,LsqWrapper/LsqWrapper.sv&#35;911-943,LsqWrapper/LSQWrapper.scala&#35;207-273](../../LsqWrapper/LsqWrapper.sv#49-53%2CLsqWrapper%2FLsqWrapper.sv%23911-943%2CLsqWrapper%2FLSQWrapper.scala%23207-273) | deferred / sent&#95;load buffered&#95;load 在 redirect 后继续出现及同槽复用完成未单列要求 | 没有记录到匹配的 call 阶段候选用例 | — |
| SC-REPLAY-BACKPRESSURE | FC-REPLAY-OUT / inferred | [LsqWrapper/LsqWrapper.sv&#35;598-723](../../LsqWrapper/LsqWrapper.sv#598-723) | active | [C34](#case-34) | PASS: 1 |
| SC-REPLAY-HANDSHAKE | FC-REPLAY-OUT / inferred | [LsqWrapper/LsqWrapper.sv&#35;598-723](../../LsqWrapper/LsqWrapper.sv#598-723) | active | [C35](#case-35), [C36](#case-36) | FAIL: 1; PASS: 1 |
| SC-REPLAY-MULTILANE | FC-REPLAY-OUT / inferred | [LsqWrapper/LsqWrapper.sv&#35;598-723](../../LsqWrapper/LsqWrapper.sv#598-723) | active | [C37](#case-37) | PASS: 1 |
| SC-RESET-IDLE | FC-RESET / open | [pending-owner-confirmation,LsqWrapper/LsqWrapper.sv&#35;1425-1619](../../pending-owner-confirmation%2CLsqWrapper/LsqWrapper.sv#1425-1619) | active | [C42](#case-42) | PASS: 1 |
| SC-RESET-INFLIGHT | FC-RESET / open | [pending-owner-confirmation,LsqWrapper/LsqWrapper.sv&#35;1425-1619](../../pending-owner-confirmation%2CLsqWrapper/LsqWrapper.sv#1425-1619) | deferred / 在途事务遇 reset 的取消或保留语义及迟到响应规则 open | 没有记录到匹配的 call 阶段候选用例 | — |
| SC-RESET-PIPELINE | FC-RESET / open | [pending-owner-confirmation,LsqWrapper/LsqWrapper.sv&#35;1425-1619](../../pending-owner-confirmation%2CLsqWrapper/LsqWrapper.sv#1425-1619) | active | [C43](#case-43) | PASS: 1 |
| SC-SBUF-FLUSH | FC-SBUF / inferred | [LsqWrapper/LsqWrapper.sv&#35;724-737](../../LsqWrapper/LsqWrapper.sv#724-737) | active | [C52](#case-52) | PASS: 1 |
| SC-SBUF-HANDSHAKE | FC-SBUF / inferred | [LsqWrapper/LsqWrapper.sv&#35;724-737](../../LsqWrapper/LsqWrapper.sv#724-737) | active | [C53](#case-53) | PASS: 1 |
| SC-SBUF-MULTI | FC-SBUF / inferred | [LsqWrapper/LsqWrapper.sv&#35;724-737](../../LsqWrapper/LsqWrapper.sv#724-737) | active | [C54](#case-54) | PASS: 1 |
| SC-STA-BASIC | FC-STA / inferred | [LsqWrapper/LsqWrapper.sv&#35;466-527](../../LsqWrapper/LsqWrapper.sv#466-527) | active | [C55](#case-55) | PASS: 1 |
| SC-STA-S2-PAIR | FC-STA / inferred | [LsqWrapper/LsqWrapper.sv&#35;466-527](../../LsqWrapper/LsqWrapper.sv#466-527) | active | [C56](#case-56) | PASS: 1 |
| SC-STA-UQ | FC-STA / inferred | [LsqWrapper/LsqWrapper.sv&#35;466-527](../../LsqWrapper/LsqWrapper.sv#466-527) | active | [C57](#case-57) | PASS: 1 |
| SC-STD-BASIC | FC-STD / inferred | [LsqWrapper/LsqWrapper.sv&#35;528-539](../../LsqWrapper/LsqWrapper.sv#528-539) | active | [C58](#case-58) | PASS: 1 |
| SC-STD-IDENTITY | FC-STD / inferred | [LsqWrapper/LsqWrapper.sv&#35;528-539](../../LsqWrapper/LsqWrapper.sv#528-539) | active | [C59](#case-59) | PASS: 1 |
| SC-STD-MULTILANE | FC-STD / inferred | [LsqWrapper/LsqWrapper.sv&#35;528-539](../../LsqWrapper/LsqWrapper.sv#528-539) | active | [C60](#case-60) | PASS: 1 |
| SC-UC-ARBITRATION | FC-UC-REQ / inferred | [LsqWrapper/LsqWrapper.sv&#35;958-980,LsqWrapper/LsqWrapper.sv&#35;1325-1360,LsqWrapper/LsqWrapper.sv&#35;1506-1518,LsqWrapper/LSQWrapper.scala&#35;279-345](../../LsqWrapper/LsqWrapper.sv#958-980%2CLsqWrapper%2FLsqWrapper.sv%231325-1360%2CLsqWrapper%2FLsqWrapper.sv%231506-1518%2CLsqWrapper%2FLSQWrapper.scala%23279-345) | active | [C61](#case-61) | PASS: 1 |
| SC-UC-CMO-ERR-HOLD | FC-UC-MMIO / inferred | [LsqWrapper/LsqWrapper.sv&#35;981-989,LsqWrapper/LsqWrapper.sv&#35;1040-1047](../../LsqWrapper/LsqWrapper.sv#981-989%2CLsqWrapper%2FLsqWrapper.sv%231040-1047) | deferred / Cache denied corrupt 保持至 WB 的规则未单列要求且缺独立合同 | 没有记录到匹配的 call 阶段候选用例 | — |
| SC-UC-CMO-REQ | FC-UC-MMIO / inferred | [LsqWrapper/LsqWrapper.sv&#35;981-989,LsqWrapper/LsqWrapper.sv&#35;1040-1047](../../LsqWrapper/LsqWrapper.sv#981-989%2CLsqWrapper%2FLsqWrapper.sv%231040-1047) | active | [C62](#case-62) | PASS: 1 |
| SC-UC-CMO-RESP | FC-UC-MMIO / inferred | [LsqWrapper/LsqWrapper.sv&#35;981-989,LsqWrapper/LsqWrapper.sv&#35;1040-1047](../../LsqWrapper/LsqWrapper.sv#981-989%2CLsqWrapper%2FLsqWrapper.sv%231040-1047) | active | [C63](#case-63) | PASS: 1 |
| SC-UC-LOAD-REQ | FC-UC-REQ / inferred | [LsqWrapper/LsqWrapper.sv&#35;958-980,LsqWrapper/LsqWrapper.sv&#35;1325-1360,LsqWrapper/LsqWrapper.sv&#35;1506-1518,LsqWrapper/LSQWrapper.scala&#35;279-345](../../LsqWrapper/LsqWrapper.sv#958-980%2CLsqWrapper%2FLsqWrapper.sv%231325-1360%2CLsqWrapper%2FLsqWrapper.sv%231506-1518%2CLsqWrapper%2FLSQWrapper.scala%23279-345) | active | [C64](#case-64) | PASS: 1 |
| SC-UC-MMIO-STORE | FC-UC-MMIO / inferred | [LsqWrapper/LsqWrapper.sv&#35;981-989,LsqWrapper/LsqWrapper.sv&#35;1040-1047](../../LsqWrapper/LsqWrapper.sv#981-989%2CLsqWrapper%2FLsqWrapper.sv%231040-1047) | active | [C65](#case-65) | PASS: 1 |
| SC-UC-OUTSTANDING-NC | FC-UC-REQ / inferred | [LsqWrapper/LsqWrapper.sv&#35;958-980,LsqWrapper/LsqWrapper.sv&#35;1325-1360,LsqWrapper/LsqWrapper.sv&#35;1506-1518,LsqWrapper/LSQWrapper.scala&#35;279-345](../../LsqWrapper/LsqWrapper.sv#958-980%2CLsqWrapper%2FLsqWrapper.sv%231325-1360%2CLsqWrapper%2FLsqWrapper.sv%231506-1518%2CLsqWrapper%2FLSQWrapper.scala%23279-345) | active | [C66](#case-66) | PASS: 1 |
| SC-UC-REQ-BACKPRESSURE | FC-UC-REQ / inferred | [LsqWrapper/LsqWrapper.sv&#35;958-980,LsqWrapper/LsqWrapper.sv&#35;1325-1360,LsqWrapper/LsqWrapper.sv&#35;1506-1518,LsqWrapper/LSQWrapper.scala&#35;279-345](../../LsqWrapper/LsqWrapper.sv#958-980%2CLsqWrapper%2FLsqWrapper.sv%231325-1360%2CLsqWrapper%2FLsqWrapper.sv%231506-1518%2CLsqWrapper%2FLSQWrapper.scala%23279-345) | active | [C67](#case-67) | PASS: 1 |
| SC-UC-RESP-ROUTE | FC-UC-REQ / inferred | [LsqWrapper/LsqWrapper.sv&#35;958-980,LsqWrapper/LsqWrapper.sv&#35;1325-1360,LsqWrapper/LsqWrapper.sv&#35;1506-1518,LsqWrapper/LSQWrapper.scala&#35;279-345](../../LsqWrapper/LsqWrapper.sv#958-980%2CLsqWrapper%2FLsqWrapper.sv%231325-1360%2CLsqWrapper%2FLsqWrapper.sv%231506-1518%2CLsqWrapper%2FLSQWrapper.scala%23279-345) | active | [C68](#case-68) | PASS: 1 |
| SC-UC-SERIAL | FC-UC-REQ / inferred | [LsqWrapper/LsqWrapper.sv&#35;958-980,LsqWrapper/LsqWrapper.sv&#35;1325-1360,LsqWrapper/LsqWrapper.sv&#35;1506-1518,LsqWrapper/LSQWrapper.scala&#35;279-345](../../LsqWrapper/LsqWrapper.sv#958-980%2CLsqWrapper%2FLsqWrapper.sv%231325-1360%2CLsqWrapper%2FLsqWrapper.sv%231506-1518%2CLsqWrapper%2FLSQWrapper.scala%23279-345) | active | [C69](#case-69) | PASS: 1 |
| SC-UC-SID-REUSE | FC-UC-REQ / inferred | [LsqWrapper/LsqWrapper.sv&#35;958-980,LsqWrapper/LsqWrapper.sv&#35;1325-1360,LsqWrapper/LsqWrapper.sv&#35;1506-1518,LsqWrapper/LSQWrapper.scala&#35;279-345](../../LsqWrapper/LsqWrapper.sv#958-980%2CLsqWrapper%2FLsqWrapper.sv%231325-1360%2CLsqWrapper%2FLsqWrapper.sv%231506-1518%2CLsqWrapper%2FLSQWrapper.scala%23279-345) | deferred / sid&#95;reuse 与 cancelled&#95;return 未单列要求且缺独立合同 | 没有记录到匹配的 call 阶段候选用例 | — |
| SC-UC-STORE-REQ | FC-UC-REQ / inferred | [LsqWrapper/LsqWrapper.sv&#35;958-980,LsqWrapper/LsqWrapper.sv&#35;1325-1360,LsqWrapper/LsqWrapper.sv&#35;1506-1518,LsqWrapper/LSQWrapper.scala&#35;279-345](../../LsqWrapper/LsqWrapper.sv#958-980%2CLsqWrapper%2FLsqWrapper.sv%231325-1360%2CLsqWrapper%2FLsqWrapper.sv%231506-1518%2CLsqWrapper%2FLSQWrapper.scala%23279-345) | active | [C70](#case-70) | PASS: 1 |

### Bug 与逐例问题记录

失败用例数：1；本轮问题记录数：0。

尚未归因的失败用例：[C35](#case-35)

### 逐例运行详情

按精确 nodeid 在 [cases.json](../results/20261226T090039Z-73d7fe86/cases.json) 中查看完整阶段字段、采集文本和截断计数。场景标签引用上方计划合同。本轮回执不证明实现状态、判据独立性、激励已接受或逐 UID 义务已完成。采集消息不会被解析为比较、完成状态或有效种子证据。波形链接也不证明波形已分析或文件仍可用。

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;enq&#95;gate&#95;store</summary>

- 设施自检：false；角色：api；场景标签：SC-ENQ-GATE-STORE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-0.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-0.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.6382704821880907 | not recorded |
| call | passed | 0.28693125303834677 | not recorded |
| teardown | passed | 1.0532711590640247 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;binding&#95;schema&#95;and&#95;ownership&#95;guards</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.49100773804821074 | not recorded |
| call | passed | 0.0010679129045456648 | not recorded |
| teardown | passed | 1.0194313060492277 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;checker&#95;positive&#95;and&#95;negative&#95;field&#95;controls</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-3; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.48985481704585254 | not recorded |
| call | passed | 0.0011462930124253035 | not recorded |
| teardown | passed | 1.0117318090051413 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;checker&#95;width&#95;controls&#95;and&#95;restored&#95;bit</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-4; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.48959394404664636 | not recorded |
| call | passed | 0.03720371099188924 | not recorded |
| teardown | passed | 1.1325481368694454 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;clocked&#95;sampling&#95;and&#95;reset&#95;sequence</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4893233741167933 | not recorded |
| call | passed | 0.07831940101459622 | not recorded |
| teardown | passed | 1.0275040508713573 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;coverage&#95;handoff&#95;is&#95;separate&#95;from&#95;value&#95;compare</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.49537234799936414 | not recorded |
| call | passed | 0.0010072039440274239 | not recorded |
| teardown | passed | 1.0896502891555429 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;replay&#95;payload&#95;single&#95;restored&#95;bit&#95;control</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.49256278784014285 | not recorded |
| call | passed | 0.0010718628764152527 | not recorded |
| teardown | passed | 1.0120847059879452 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;templates&#95;alloc.py::test&#95;sc&#95;alloc&#95;status&#95;mmiobusy</summary>

- 设施自检：false；角色：—；场景标签：SC-ALLOC-STATUS-MMIOBUSY
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-12.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-12.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5124455369077623 | not recorded |
| call | passed | 0.13954692403785884 | not recorded |
| teardown | passed | 1.0142372699920088 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;templates&#95;alloc.py::test&#95;sc&#95;alloc&#95;status&#95;ptr</summary>

- 设施自检：false；角色：—；场景标签：SC-ALLOC-STATUS-PTR
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-10.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-10.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5113671810831875 | not recorded |
| call | passed | 0.3745679568964988 | not recorded |
| teardown | passed | 1.062944713048637 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;templates&#95;alloc.py::test&#95;sc&#95;alloc&#95;status&#95;sqfull</summary>

- 设施自检：false；角色：—；场景标签：SC-ALLOC-STATUS-SQFULL
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-11.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-11.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5128138700965792 | not recorded |
| call | passed | 0.46761120297014713 | not recorded |
| teardown | passed | 1.0239575901068747 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;templates&#95;alloc.py::test&#95;sc&#95;enq&#95;gate&#95;load</summary>

- 设施自检：false；角色：—；场景标签：SC-ENQ-GATE-LOAD
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-7.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-7.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5143912960775197 | not recorded |
| call | passed | 0.15022891107946634 | not recorded |
| teardown | passed | 1.0475621782243252 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;templates&#95;alloc.py::test&#95;sc&#95;enq&#95;gate&#95;mask</summary>

- 设施自检：false；角色：—；场景标签：SC-ENQ-GATE-MASK
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-8.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-8.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5129937620367855 | not recorded |
| call | passed | 0.2085040621459484 | not recorded |
| teardown | passed | 1.010299741057679 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;templates&#95;alloc.py::test&#95;sc&#95;enq&#95;gate&#95;multilane</summary>

- 设施自检：false；角色：—；场景标签：SC-ENQ-GATE-MULTILANE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-9.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-9.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5120538859628141 | not recorded |
| call | passed | 0.4078868262004107 | not recorded |
| teardown | passed | 1.0435968439560384 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;templates&#95;exception.py::test&#95;sc&#95;exc&#95;load</summary>

- 设施自检：false；角色：—；场景标签：SC-EXC-LOAD
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-13.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-13.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5107431539800018 | not recorded |
| call | passed | 0.6321677919477224 | not recorded |
| teardown | passed | 1.0398300138767809 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;templates&#95;exception.py::test&#95;sc&#95;exc&#95;store</summary>

- 设施自检：false；角色：—；场景标签：SC-EXC-STORE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-14.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-14.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5150703999679536 | not recorded |
| call | passed | 0.9595740819349885 | not recorded |
| teardown | passed | 1.077256449032575 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;bypass&#95;mmio</summary>

- 设施自检：false；角色：—；场景标签：SC-BYPASS-MMIO
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-32.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-32.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.6080585760064423 | not recorded |
| call | passed | 0.28294092416763306 | not recorded |
| teardown | passed | 1.0637700611259788 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;bypass&#95;multilane</summary>

- 设施自检：false；角色：—；场景标签：SC-BYPASS-MULTILANE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-33; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-33.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-33.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-33; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5144055299460888 | not recorded |
| call | passed | 0.47059329506009817 | not recorded |
| teardown | passed | 1.1079199889209121 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;bypass&#95;nc</summary>

- 设施自检：false；角色：—；场景标签：SC-BYPASS-NC
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-31.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-31.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5434520691633224 | not recorded |
| call | passed | 0.21650875406339765 | not recorded |
| teardown | passed | 13.726777736097574 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;forward&#95;hit</summary>

- 设施自检：false；角色：—；场景标签：SC-FORWARD-HIT
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-27.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-27.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5351279401220381 | not recorded |
| call | passed | 0.30346019309945405 | not recorded |
| teardown | passed | 1.2981871098745614 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;forward&#95;invalid</summary>

- 设施自检：false；角色：—；场景标签：SC-FORWARD-INVALID
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-29.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-29.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.523383759893477 | not recorded |
| call | passed | 0.16369456122629344 | not recorded |
| teardown | passed | 1.1090221910271794 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;forward&#95;kill</summary>

- 设施自检：false；角色：—；场景标签：SC-FORWARD-KILL
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-30.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-30.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5428084239829332 | not recorded |
| call | passed | 0.3143656640313566 | not recorded |
| teardown | passed | 1.1528200381435454 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;forward&#95;miss</summary>

- 设施自检：false；角色：—；场景标签：SC-FORWARD-MISS
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-28.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-28.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.529072895180434 | not recorded |
| call | passed | 0.17444736906327307 | not recorded |
| teardown | passed | 1.0834326918702573 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;ldin&#95;repinfo</summary>

- 设施自检：false；角色：—；场景标签：SC-LDIN-REPINFO
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-22.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-22.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5277642300352454 | not recorded |
| call | passed | 0.5409170528873801 | not recorded |
| teardown | passed | 1.160752943949774 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;ldin&#95;single</summary>

- 设施自检：false；角色：—；场景标签：SC-LDIN-SINGLE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-21.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-21.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5313589728903025 | not recorded |
| call | passed | 0.20379524701274931 | not recorded |
| teardown | passed | 1.1325926838908345 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;lrq&#95;alloc&#95;multi</summary>

- 设施自检：false；角色：—；场景标签：SC-LRQ-ALLOC-MULTI
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-35; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-35.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-35.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-35; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5256726818624884 | not recorded |
| call | passed | 0.19809990120120347 | not recorded |
| teardown | passed | 1.0268539132084697 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;lrq&#95;alloc&#95;single</summary>

- 设施自检：false；角色：—；场景标签：SC-LRQ-ALLOC-SINGLE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-34; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-34.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-34.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-34; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5145333979744464 | not recorded |
| call | passed | 0.23765548993833363 | not recorded |
| teardown | passed | 1.1249785861000419 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;lrq&#95;credit&#95;boundary</summary>

- 设施自检：false；角色：—；场景标签：SC-LRQ-CREDIT-BOUNDARY
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-36; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-36.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-36.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-36; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5192362770903856 | not recorded |
| call | passed | 0.7398485660087317 | not recorded |
| teardown | passed | 1.0556663069874048 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;rar&#95;query&#95;control</summary>

- 设施自检：false；角色：—；场景标签：SC-RAR-QUERY-CONTROL
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-19.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-19.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5464038071222603 | not recorded |
| call | passed | 0.3916670710314065 | not recorded |
| teardown | passed | 1.1320652309805155 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;rar&#95;query&#95;nuke</summary>

- 设施自检：false；角色：—；场景标签：SC-RAR-QUERY-NUKE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-18.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-18.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5411357660777867 | not recorded |
| call | passed | 0.1931706548202783 | not recorded |
| teardown | passed | 1.1420304670464247 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;rar&#95;query&#95;revoke</summary>

- 设施自检：false；角色：—；场景标签：SC-RAR-QUERY-REVOKE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-20.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-20.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5407956049311906 | not recorded |
| call | passed | 2.0544162429869175 | not recorded |
| teardown | passed | 1.208557371981442 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;raw&#95;query&#95;conflict</summary>

- 设施自检：false；角色：—；场景标签：SC-RAW-QUERY-CONFLICT
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-15.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-15.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5138811061624438 | not recorded |
| call | passed | 0.2652898191008717 | not recorded |
| teardown | passed | 12.917875743005425 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;raw&#95;query&#95;noconflict</summary>

- 设施自检：false；角色：—；场景标签：SC-RAW-QUERY-NOCONFLICT
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-16.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-16.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5134326580446213 | not recorded |
| call | passed | 0.30987246287986636 | not recorded |
| teardown | passed | 1.0918539681006223 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;raw&#95;query&#95;revoke</summary>

- 设施自检：false；角色：—；场景标签：SC-RAW-QUERY-REVOKE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-17.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-17.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5424264220055193 | not recorded |
| call | passed | 1.8396898449864239 | not recorded |
| teardown | passed | 1.1203732590656728 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;replay&#95;backpressure</summary>

- 设施自检：false；角色：—；场景标签：SC-REPLAY-BACKPRESSURE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-25.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-25.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5426404629833996 | not recorded |
| call | passed | 0.2294209219980985 | not recorded |
| teardown | passed | 1.1043828639667481 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · FAIL · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;replay&#95;handshake</summary>

- 设施自检：false；角色：—；场景标签：SC-REPLAY-HANDSHAKE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-23.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-23.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5460875439457595 | not recorded |
| call | failed | 0.18834469397552311 | not recorded |
| teardown | passed | 1.1516094559337944 | not recorded |

**call 阶段失败：**es(<br>                    window, &quot;replay&#95;1&#95;valid&quot;<br>                ),<br>                &quot;replay&#95;2&#95;valid&#95;pulse&#95;count&quot;: count&#95;pulses(<br>                    window, &quot;replay&#95;2&#95;valid&quot;<br>                ),<br>            },<br>        )<br>        assert slot == 0<br>        assert len(handshakes) == 1<br>    <br>        expected&#95; … (see cases.json) … &#95;uop&#95;exceptionVec&#95;23: expected 1, actual 0<br>E               replay&#95;0&#95;bits&#95;uop&#95;exceptionVec&#95;7: expected 1, actual 0<br>E             status: checked=1, passed=0, failed=1, pending=0, processing=0<br><br>/home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/scoreboard.py:356: ScoreboardMismatch

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;replay&#95;handshake&#95;no&#95;exception&#95;control</summary>

- 设施自检：false；角色：—；场景标签：SC-REPLAY-HANDSHAKE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-24.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-24.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5449351849965751 | not recorded |
| call | passed | 0.21314220293425024 | not recorded |
| teardown | passed | 1.178525327006355 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;templates&#95;load.py::test&#95;sc&#95;replay&#95;multilane</summary>

- 设施自检：false；角色：—；场景标签：SC-REPLAY-MULTILANE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-26.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-26.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5311876151245087 | not recorded |
| call | passed | 0.4490924950223416 | not recorded |
| teardown | passed | 1.1068173989187926 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;templates&#95;recover.py::test&#95;sc&#95;redir&#95;all</summary>

- 设施自检：false；角色：—；场景标签：SC-REDIR-ALL
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-39; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-39.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-39.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-39; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5230510770343244 | not recorded |
| call | passed | 0.4330333210527897 | not recorded |
| teardown | passed | 1.021052340976894 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;templates&#95;recover.py::test&#95;sc&#95;redir&#95;concurrent</summary>

- 设施自检：false；角色：—；场景标签：SC-REDIR-CONCURRENT
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-40; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-40.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-40.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-40; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5186277229804546 | not recorded |
| call | passed | 0.16633373009972274 | not recorded |
| teardown | passed | 1.060589951928705 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;templates&#95;recover.py::test&#95;sc&#95;redir&#95;partial</summary>

- 设施自检：false；角色：—；场景标签：SC-REDIR-PARTIAL
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-37; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-37.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-37.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-37; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5219708059448749 | not recorded |
| call | passed | 1.422223353991285 | not recorded |
| teardown | passed | 1.0308010098524392 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;templates&#95;recover.py::test&#95;sc&#95;redir&#95;retired&#95;store</summary>

- 设施自检：false；角色：—；场景标签：SC-REDIR-RETIRED-STORE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-38; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-38.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-38.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-38; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5216862009838223 | not recorded |
| call | passed | 0.2628233900759369 | not recorded |
| teardown | passed | 1.0480499130208045 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;templates&#95;recover.py::test&#95;sc&#95;reset&#95;idle</summary>

- 设施自检：false；角色：—；场景标签：SC-RESET-IDLE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-41; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-41.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-41.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-41; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5239124719519168 | not recorded |
| call | passed | 0.18756688595749438 | not recorded |
| teardown | passed | 1.15287506300956 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;templates&#95;recover.py::test&#95;sc&#95;reset&#95;pipeline</summary>

- 设施自检：false；角色：—；场景标签：SC-RESET-PIPELINE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-42; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-42.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-42.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-42; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5770849981345236 | not recorded |
| call | passed | 0.20419099600985646 | not recorded |
| teardown | passed | 1.0543195800855756 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;templates&#95;status.py::test&#95;sc&#95;hint&#95;l2</summary>

- 设施自检：false；角色：—；场景标签：SC-HINT-L2
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-45; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-45.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-45.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-45; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.545736470958218 | not recorded |
| call | passed | 0.43383794417604804 | not recorded |
| teardown | passed | 1.0219373060390353 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;templates&#95;status.py::test&#95;sc&#95;hint&#95;loadwakeup</summary>

- 设施自检：false；角色：—；场景标签：SC-HINT-LOADWAKEUP
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-44; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-44.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-44.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-44; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5300620829220861 | not recorded |
| call | passed | 0.22474193293601274 | not recorded |
| teardown | passed | 1.1111504251603037 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;templates&#95;status.py::test&#95;sc&#95;hint&#95;release</summary>

- 设施自检：false；角色：—；场景标签：SC-HINT-RELEASE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-43; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-43.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-43.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-43; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5212664031423628 | not recorded |
| call | passed | 0.31062414194457233 | not recorded |
| teardown | passed | 1.0330842521507293 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;templates&#95;status.py::test&#95;sc&#95;hint&#95;tlb</summary>

- 设施自检：false；角色：—；场景标签：SC-HINT-TLB
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-46; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-46.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-46.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-46; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.521665854845196 | not recorded |
| call | passed | 0.6129621600266546 | not recorded |
| teardown | passed | 1.0695102140307426 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;templates&#95;status.py::test&#95;sc&#95;hint&#95;wakeup&#95;lrq</summary>

- 设施自检：false；角色：—；场景标签：SC-HINT-WAKEUP-LRQ
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-47; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-47.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-47.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-47; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5263651558198035 | not recorded |
| call | passed | 0.406061866087839 | not recorded |
| teardown | passed | 13.357926258118823 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;templates&#95;status.py::test&#95;sc&#95;perf&#95;pipeline</summary>

- 设施自检：false；角色：—；场景标签：SC-PERF-PIPELINE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-48; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-48.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-48.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-48; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5172487599775195 | not recorded |
| call | passed | 0.20839683013036847 | not recorded |
| teardown | passed | 1.1050947499461472 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;templates&#95;store.py::test&#95;sc&#95;mdp&#95;noconflict</summary>

- 设施自检：false；角色：—；场景标签：SC-MDP-NOCONFLICT
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-59; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-59.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-59.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-59; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5229937261901796 | not recorded |
| call | passed | 0.40715544507838786 | not recorded |
| teardown | passed | 1.0224981161300093 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;templates&#95;store.py::test&#95;sc&#95;mdp&#95;trigger</summary>

- 设施自检：false；角色：—；场景标签：SC-MDP-TRIGGER
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-58; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-58.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-58.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-58; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5238126220647246 | not recorded |
| call | passed | 0.1914945561438799 | not recorded |
| teardown | passed | 1.0446634779218584 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;templates&#95;store.py::test&#95;sc&#95;sbuf&#95;flush</summary>

- 设施自检：false；角色：—；场景标签：SC-SBUF-FLUSH
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-57; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-57.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-57.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-57; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5171517711132765 | not recorded |
| call | passed | 0.2975653170142323 | not recorded |
| teardown | passed | 1.1008042539469898 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;templates&#95;store.py::test&#95;sc&#95;sbuf&#95;handshake</summary>

- 设施自检：false；角色：—；场景标签：SC-SBUF-HANDSHAKE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-55; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-55.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-55.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-55; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5158815230242908 | not recorded |
| call | passed | 0.5535495940130204 | not recorded |
| teardown | passed | 1.0190070290118456 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;templates&#95;store.py::test&#95;sc&#95;sbuf&#95;multi</summary>

- 设施自检：false；角色：—；场景标签：SC-SBUF-MULTI
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-56; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-56.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-56.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-56; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.515893632080406 | not recorded |
| call | passed | 0.21369616594165564 | not recorded |
| teardown | passed | 1.025239547016099 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;templates&#95;store.py::test&#95;sc&#95;sta&#95;basic</summary>

- 设施自检：false；角色：—；场景标签：SC-STA-BASIC
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-49; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-49.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-49.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-49; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5314359720796347 | not recorded |
| call | passed | 0.2878757209982723 | not recorded |
| teardown | passed | 1.0604602640960366 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;templates&#95;store.py::test&#95;sc&#95;sta&#95;s2&#95;pair</summary>

- 设施自检：false；角色：—；场景标签：SC-STA-S2-PAIR
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-50; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-50.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-50.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-50; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5301790859084576 | not recorded |
| call | passed | 0.5007562399841845 | not recorded |
| teardown | passed | 1.0409863379318267 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;templates&#95;store.py::test&#95;sc&#95;sta&#95;uq</summary>

- 设施自检：false；角色：—；场景标签：SC-STA-UQ
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-51; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-51.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-51.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-51; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5172375328838825 | not recorded |
| call | passed | 0.1892825982067734 | not recorded |
| teardown | passed | 1.0168630201369524 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;templates&#95;store.py::test&#95;sc&#95;std&#95;basic</summary>

- 设施自检：false；角色：—；场景标签：SC-STD-BASIC
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-52; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-52.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-52.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-52; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5216674159746617 | not recorded |
| call | passed | 0.3095345289912075 | not recorded |
| teardown | passed | 1.0207267019432038 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;templates&#95;store.py::test&#95;sc&#95;std&#95;identity</summary>

- 设施自检：false；角色：—；场景标签：SC-STD-IDENTITY
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-54; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-54.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-54.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-54; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5185511629097164 | not recorded |
| call | passed | 7.04288707091473 | not recorded |
| teardown | passed | 1.0599959280807525 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;templates&#95;store.py::test&#95;sc&#95;std&#95;multilane</summary>

- 设施自检：false；角色：—；场景标签：SC-STD-MULTILANE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-53; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-53.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-53.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-53; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5209069529082626 | not recorded |
| call | passed | 0.3142140668351203 | not recorded |
| teardown | passed | 1.1135335511062294 | not recorded |

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;templates&#95;uncache.py::test&#95;sc&#95;uc&#95;arbitration</summary>

- 设施自检：false；角色：—；场景标签：SC-UC-ARBITRATION
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-62; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-62.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-62.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-62; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5452098860405385 | not recorded |
| call | passed | 1.0126319739501923 | not recorded |
| teardown | passed | 1.0333766438998282 | not recorded |

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;templates&#95;uncache.py::test&#95;sc&#95;uc&#95;cmo&#95;req</summary>

- 设施自检：false；角色：—；场景标签：SC-UC-CMO-REQ
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-68; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-68.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-68.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-68; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5143585850019008 | not recorded |
| call | passed | 0.2484624299686402 | not recorded |
| teardown | passed | 1.0380533288698643 | not recorded |

</details>

<a id="case-63"></a>

<details><summary>C63 · PASS · tests/test&#95;templates&#95;uncache.py::test&#95;sc&#95;uc&#95;cmo&#95;resp</summary>

- 设施自检：false；角色：—；场景标签：SC-UC-CMO-RESP
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-69; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-69.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-69.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-69; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5166911859996617 | not recorded |
| call | passed | 0.41106411698274314 | not recorded |
| teardown | passed | 1.033856654074043 | not recorded |

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;templates&#95;uncache.py::test&#95;sc&#95;uc&#95;load&#95;req</summary>

- 设施自检：false；角色：—；场景标签：SC-UC-LOAD-REQ
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-60; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-60.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-60.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-60; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5161060991231352 | not recorded |
| call | passed | 0.30745750898495317 | not recorded |
| teardown | passed | 1.0269903040025383 | not recorded |

</details>

<a id="case-65"></a>

<details><summary>C65 · PASS · tests/test&#95;templates&#95;uncache.py::test&#95;sc&#95;uc&#95;mmio&#95;store</summary>

- 设施自检：false；角色：—；场景标签：SC-UC-MMIO-STORE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-67; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-67.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-67.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-67; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5165488549973816 | not recorded |
| call | passed | 0.36797142191790044 | not recorded |
| teardown | passed | 1.0383578890468925 | not recorded |

</details>

<a id="case-66"></a>

<details><summary>C66 · PASS · tests/test&#95;templates&#95;uncache.py::test&#95;sc&#95;uc&#95;outstanding&#95;nc</summary>

- 设施自检：false；角色：—；场景标签：SC-UC-OUTSTANDING-NC
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-64; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-64.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-64.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-64; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5144591629505157 | not recorded |
| call | passed | 0.4319998328574002 | not recorded |
| teardown | passed | 1.0255794988479465 | not recorded |

</details>

<a id="case-67"></a>

<details><summary>C67 · PASS · tests/test&#95;templates&#95;uncache.py::test&#95;sc&#95;uc&#95;req&#95;backpressure</summary>

- 设施自检：false；角色：—；场景标签：SC-UC-REQ-BACKPRESSURE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-66; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-66.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-66.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-66; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5173550841864198 | not recorded |
| call | passed | 0.15162810892798007 | not recorded |
| teardown | passed | 1.03276302292943 | not recorded |

</details>

<a id="case-68"></a>

<details><summary>C68 · PASS · tests/test&#95;templates&#95;uncache.py::test&#95;sc&#95;uc&#95;resp&#95;route</summary>

- 设施自检：false；角色：—；场景标签：SC-UC-RESP-ROUTE
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-65; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-65.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-65.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-65; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5122862700372934 | not recorded |
| call | passed | 0.67804219503887 | not recorded |
| teardown | passed | 1.0400394392199814 | not recorded |

</details>

<a id="case-69"></a>

<details><summary>C69 · PASS · tests/test&#95;templates&#95;uncache.py::test&#95;sc&#95;uc&#95;serial</summary>

- 设施自检：false；角色：—；场景标签：SC-UC-SERIAL
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-63; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-63.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-63.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-63; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5252998350188136 | not recorded |
| call | passed | 0.5118544700089842 | not recorded |
| teardown | passed | 13.420126636046916 | not recorded |

</details>

<a id="case-70"></a>

<details><summary>C70 · PASS · tests/test&#95;templates&#95;uncache.py::test&#95;sc&#95;uc&#95;store&#95;req</summary>

- 设施自检：false；角色：—；场景标签：SC-UC-STORE-REQ
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-61; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3
- 波形：[results/20261226T090039Z-73d7fe86/waveforms/main/dut-61.fst](../results/20261226T090039Z-73d7fe86/waveforms/main/dut-61.fst)；DUT：class: DUTLsqWrapper; instance: main/dut-61; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5279104399960488 | not recorded |
| call | passed | 0.30942622502334416 | not recorded |
| teardown | passed | 1.0495964521542192 | not recorded |

</details>

<a id="case-71"></a>

<details><summary>C71 · PASS · tests/test&#95;transactions&#95;selftest.py::test&#95;transaction&#95;issue&#95;accept&#95;observe&#95;finish&#95;wiring</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-71; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5000676270574331 | not recorded |
| call | passed | 0.09311166708357632 | not recorded |
| teardown | passed | 1.0203864369541407 | not recorded |

</details>

<a id="case-72"></a>

<details><summary>C72 · PASS · tests/test&#95;transactions&#95;selftest.py::test&#95;transaction&#95;response&#95;validation&#95;and&#95;timeout</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-72; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4953130939975381 | not recorded |
| call | passed | 0.06794634903781116 | not recorded |
| teardown | passed | 1.0655732417944819 | not recorded |

</details>

<a id="case-73"></a>

<details><summary>C73 · PASS · tests/test&#95;transactions&#95;selftest.py::test&#95;transaction&#95;validation&#95;rejects&#95;unknown&#95;missing&#95;range&#95;and&#95;gap</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：216925；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTLsqWrapper; instance: main/dut-70; package: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-13@LsqWrapper@toffee-ut@ut@LsqWrapper&#95;continue/ut&#95;project/dut/LsqWrapper/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：2d7068fc62798e71437dbf176a0da700c514a85baad4ce92ca5f249ff22411a3

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4980127380695194 | not recorded |
| call | passed | 0.0014103918801993132 | not recorded |
| teardown | passed | 1.0378887760452926 | not recorded |

</details>

### 运行来源与原始产物

- 记录的运行环境：python: /home/piyan/UCAgent-data-api/.venv/bin/python; toffee&#95;module: /home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.5.0; xcomm&#95;version: 2.1.0
- 记录的用例选择：keyword: ; markers: ; targets: tests
- 记录的退出码：1（不是硬件验收结论）
- 源码映射身份：files: 113; sha256: 84bd15cc6c3ab614a1feb97458504697f99a3ec65409a3077f6719aaa606c451

回执和清单保留源码哈希与构建身份。请求种子或声明种子相同，不能证明不同版本的原生激励完全相同。

- [results/20261226T090039Z-73d7fe86/cases.json](../results/20261226T090039Z-73d7fe86/cases.json)
- [results/20261226T090039Z-73d7fe86/junit.xml](../results/20261226T090039Z-73d7fe86/junit.xml)
- [results/20261226T090039Z-73d7fe86/manifest.json](../results/20261226T090039Z-73d7fe86/manifest.json)
- [results/20261226T090039Z-73d7fe86/receipt.json](../results/20261226T090039Z-73d7fe86/receipt.json)
- [results/20261226T090039Z-73d7fe86/stderr.log](../results/20261226T090039Z-73d7fe86/stderr.log)
- [results/20261226T090039Z-73d7fe86/stdout.log](../results/20261226T090039Z-73d7fe86/stdout.log)

<!-- toffee-ut-summary:end -->
