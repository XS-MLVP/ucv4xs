
# SbufferData 单元验证报告

<!-- toffee-ut-summary:start -->

## ToffeeUT 验证结果

**交付状态：INCOMPLETE**

- 本轮运行：[results/20261226T060440Z-39ec0570](../results/20261226T060440Z-39ec0570)
- 全量选择：true；请求种子：582632
- 工作区说明：[README.md](../../README.md)
- 机器摘要：[delivery-summary.json](delivery-summary.json)

用例按 pytest 精确节点 ID 统计。功能候选的筛选标签不证明已实现或已检查。退出码为 0、覆盖点命中或流程完成都不代表 DUT 硬件验收通过。

| 用例范围 | 总数 | 原始结果 |
|---|---:|---|
| 全部用例 | 45 | PASS: 45 |
| 功能候选 | 32 | PASS: 32 |
| 设施自检 | 13 | PASS: 13 |

### FG / FC / CK 验证进度

FG：4；FC：15；CK：15 （UNCERTAIN: 15）。

**已比较：34 / 34 个计划项（100.00%）** · PASS: 34。每个矩阵项只计一次，失败项仍计入。

| FG | FC | CK | 检查内容 | 已比较 / 计划 | 结果 | Toffee 覆盖 | 失败 CASE |
|---|---|---|---|---:|---|---|---|
| FG-FLUSH | FC-FLUSH-INVALID | CK-FLUSH-INVALID | 与模型比较全部 mask 位在请求拍及后续空闲拍保持不变；若请求后两拍内出现任何 mask 变化即判定无效清理产生副作用/失败 | 1 / 1 | UNCERTAIN | [FG-FLUSH / invalid&#95;flush&#95;no&#95;side&#95;effect](../results/20261226T060440Z-39ec0570/coverage.html) | — |
| FG-FLUSH | FC-FLUSH-LINE | CK-FLUSH-LINE | 与模型比较：捕获沿后输出不变，提交沿后目标行 64 个 mask 清 0、已知 data 字节保留、其余行不变；提交沿后 mask 未清零或 data 被改即失败 | 2 / 2 | UNCERTAIN | [FG-FLUSH / flush&#95;line&#95;cleared](../results/20261226T060440Z-39ec0570/coverage.html), [FG-FLUSH / flush&#95;line&#95;data&#95;preserved](../results/20261226T060440Z-39ec0570/coverage.html), [FG-FLUSH / flush&#95;line&#95;other&#95;preserved](../results/20261226T060440Z-39ec0570/coverage.html) | — |
| FG-FLUSH | FC-FLUSH-WRITE-CONCURRENT | CK-FLUSH-WRITE-CONCURRENT | 与模型比较：捕获沿后输出不变，提交沿后同行先清后写（未写字节 mask=0、被写字节 mask=1）、异行互不影响、data 保留并更新被写字节；提交沿后结果不符即失败 | 3 / 3 | UNCERTAIN | [FG-FLUSH / concurrent&#95;kind](../results/20261226T060440Z-39ec0570/coverage.html), [FG-FLUSH / concurrent&#95;result&#95;ok](../results/20261226T060440Z-39ec0570/coverage.html), [FG-FLUSH / concurrent&#95;outcome](../results/20261226T060440Z-39ec0570/coverage.html) | — |
| FG-FLUSH | FC-FLUSH-WVEC | CK-FLUSH-WVEC | 与模型比较：捕获沿后输出不变，提交沿后所有置位行 mask 清 0、未置位行保持、data 不变；任一置位行未清或未置位行被清即失败 | 2 / 2 | UNCERTAIN | [FG-FLUSH / flush&#95;wvec&#95;kind](../results/20261226T060440Z-39ec0570/coverage.html), [FG-FLUSH / flush&#95;wvec&#95;unset&#95;preserved](../results/20261226T060440Z-39ec0570/coverage.html) | — |
| FG-RESET | FC-RESET | CK-RESET | 与模型比较：复位期间及释放后 mask 全 0、旧在途请求不写回、复位后新写数据按预期出现；释放并等待一个提交窗口后仍有旧 payload 写回或 mask 非 0 即失败 | 2 / 2 | UNCERTAIN | [FG-RESET / reset&#95;mask&#95;cleared](../results/20261226T060440Z-39ec0570/coverage.html), [FG-RESET / reset&#95;new&#95;write](../results/20261226T060440Z-39ec0570/coverage.html) | — |
| FG-TIMING | FC-DATA-UNINIT | CK-DATA-UNINIT | 仅比较模型 known 账本标记为已知的字节；未写字节不比较且不据此判错，但对应 maskOut 必须为 0；未写字节 mask 非 0 或已写字节不符即失败 | 2 / 2 | UNCERTAIN | [FG-TIMING / known&#95;byte&#95;checked](../results/20261226T060440Z-39ec0570/coverage.html), [FG-TIMING / unknown&#95;byte&#95;boundary](../results/20261226T060440Z-39ec0570/coverage.html), [FG-TIMING / uninit&#95;boundary&#95;outcome](../results/20261226T060440Z-39ec0570/coverage.html) | — |
| FG-TIMING | FC-IDLE-STABLE | CK-IDLE-STABLE | 与上一拍快照逐字节逐位比较保持相等：连续空闲拍每个上升沿后 dataOut/maskOut 均一致；任一拍自发变化即失败 | 1 / 1 | UNCERTAIN | [FG-TIMING / idle&#95;stable](../results/20261226T060440Z-39ec0570/coverage.html) | — |
| FG-TIMING | FC-TIMING-LATENCY | CK-TIMING-LATENCY | 与模型比较：捕获沿后输出必须不变、提交沿后精确出现预期更新；捕获沿提前变化或提交沿未出现预期更新即判定时序失败/响应丢失 | 3 / 3 | UNCERTAIN | [FG-TIMING / back&#95;to&#95;back&#95;ordered](../results/20261226T060440Z-39ec0570/coverage.html), [FG-TIMING / flush&#95;capture&#95;unchanged](../results/20261226T060440Z-39ec0570/coverage.html), [FG-TIMING / flush&#95;commit&#95;updated](../results/20261226T060440Z-39ec0570/coverage.html), [FG-TIMING / write&#95;capture&#95;unchanged](../results/20261226T060440Z-39ec0570/coverage.html), [FG-TIMING / write&#95;commit&#95;updated](../results/20261226T060440Z-39ec0570/coverage.html), [FG-TIMING / flush&#95;phase&#95;pair](../results/20261226T060440Z-39ec0570/coverage.html), [FG-TIMING / write&#95;phase&#95;pair](../results/20261226T060440Z-39ec0570/coverage.html) | — |
| FG-WRITE | FC-BYTE-MASK-WRITE | CK-BYTE-MASK-WRITE | 与按输入历史维护的字节级 data/mask/known 模型逐字节比较：捕获沿后输出应不变，提交沿（下一上升沿）后目标位置精确更新、未选行/lane/字节保持；未写字节不比较。提交沿后仍无预期更新即判定响应丢失/失败 | 5 / 5 | UNCERTAIN | [FG-WRITE / byte&#95;unselected&#95;held](../results/20261226T060440Z-39ec0570/coverage.html), [FG-WRITE / mask&#95;kind](../results/20261226T060440Z-39ec0570/coverage.html), [FG-WRITE / byte&#95;mask&#95;outcome](../results/20261226T060440Z-39ec0570/coverage.html) | — |
| FG-WRITE | FC-DUAL-PORT | CK-DUAL-PORT | 与模型比较：捕获沿后输出不变，提交沿后非重叠字节各自生效、同字节最终值等于 1 号端口 payload；提交沿后合并结果不符即失败 | 3 / 3 | UNCERTAIN | [FG-WRITE / dual&#95;merge&#95;ok](../results/20261226T060440Z-39ec0570/coverage.html), [FG-WRITE / dual&#95;port&#95;kind](../results/20261226T060440Z-39ec0570/coverage.html), [FG-WRITE / dual&#95;port&#95;outcome](../results/20261226T060440Z-39ec0570/coverage.html) | — |
| FG-WRITE | FC-INVALID-WRITE | CK-INVALID-WRITE | 与模型比较全部 1024 mask 位与已知 data 字节在请求拍及后续空闲拍保持不变；若请求后两拍内出现任何更新即判定无效写产生副作用/失败 | 2 / 2 | UNCERTAIN | [FG-WRITE / invalid&#95;no&#95;side&#95;effect](../results/20261226T060440Z-39ec0570/coverage.html), [FG-WRITE / invalid&#95;write&#95;kind](../results/20261226T060440Z-39ec0570/coverage.html) | — |
| FG-WRITE | FC-LANE-SELECT | CK-LANE-SELECT | 与模型比较：捕获沿后输出不变，提交沿后仅低 2 位选中 lane 更新、高位变化不改变 lane 选择；若选中 lane 错误或提交沿未出现更新即失败 | 1 / 1 | UNCERTAIN | [FG-WRITE / lane](../results/20261226T060440Z-39ec0570/coverage.html), [FG-WRITE / lane&#95;unselected&#95;held](../results/20261226T060440Z-39ec0570/coverage.html) | — |
| FG-WRITE | FC-WLINE-BROADCAST | CK-WLINE-BROADCAST | 与模型比较：捕获沿后输出不变，提交沿后整行 64 个 mask 全 1、4 个 lane 字节等于 payload 对应字节、其余行不变；提交沿后未出现整行广播即判定响应丢失/失败 | 3 / 3 | UNCERTAIN | [FG-WRITE / wline&#95;kind](../results/20261226T060440Z-39ec0570/coverage.html), [FG-WRITE / wline&#95;mask&#95;kind](../results/20261226T060440Z-39ec0570/coverage.html), [FG-WRITE / wline&#95;other&#95;rows&#95;held](../results/20261226T060440Z-39ec0570/coverage.html) | — |
| FG-WRITE | FC-WRITE-ACCUM | CK-WRITE-ACCUM | 与模型比较：每拍请求在其提交沿后 mask 累积、后写覆盖其命中字节且不清除未命中字节；任一提交沿后值不符即失败 | 2 / 2 | UNCERTAIN | [FG-WRITE / accum&#95;kind](../results/20261226T060440Z-39ec0570/coverage.html), [FG-WRITE / accum&#95;preserved](../results/20261226T060440Z-39ec0570/coverage.html), [FG-WRITE / accum&#95;outcome](../results/20261226T060440Z-39ec0570/coverage.html) | — |
| FG-WRITE | FC-WVEC-MULTILINE | CK-WVEC-MULTILINE | 与模型比较：捕获沿后输出不变，提交沿后所有置位行同步更新、未置位行完全不变；提交沿后任一置位行未更新或未置位行被改即失败 | 2 / 2 | UNCERTAIN | [FG-WRITE / wvec&#95;kind](../results/20261226T060440Z-39ec0570/coverage.html), [FG-WRITE / wvec&#95;unselected&#95;held](../results/20261226T060440Z-39ec0570/coverage.html) | — |

<details><summary>CK-FLUSH-INVALID · PASS: 1</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FLUSH-INVALID | M-FLUSH-INVALID | maskFlushReq.valid=0 且 wvec 任意时请求拍及后续空闲拍 mask 无变化 | planned | [C34](#case-34): PASS |

</details>

<details><summary>CK-FLUSH-LINE · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FLUSH-LINE | M-FLUSH-LINE-CLEAR | 目标行 64 个 mask 位提交沿后清 0 且已知 data 字节保留 | planned | [C16](#case-16): PASS, [C29](#case-29): PASS |
| S-FLUSH-LINE | M-FLUSH-LINE-OTHER | 清理未置位行的 mask 与 data 不变 | planned | [C16](#case-16): PASS, [C29](#case-29): PASS |

</details>

<details><summary>CK-FLUSH-WRITE-CONCURRENT · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FLUSH-WRITE-SAME | M-FLUSH-WRITE-SAME-MASK | 同行同拍清理加部分 mask 写：先清后写，仅写命中位 mask=1、未写位 mask=0、data 保留并更新 | planned | [C18](#case-18): PASS, [C31](#case-31): PASS |
| S-FLUSH-WRITE-SAME | M-FLUSH-WRITE-SAME-WLINE | 同行同拍清理加 wline 广播：整行 64 个 mask 置 1 且 data 广播 | planned | [C18](#case-18): PASS, [C31](#case-31): PASS |
| S-FLUSH-WRITE-DIFF | M-FLUSH-WRITE-DIFF | 异行同拍清理与写互不影响 | planned | [C17](#case-17): PASS, [C30](#case-30): PASS |

</details>

<details><summary>CK-FLUSH-WVEC · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FLUSH-WVEC | M-FLUSH-WVEC-MULTI | wvec 两行、多行与全 16 行位图的所有置位行 mask 清 0 | planned | [C11](#case-11): PASS, [C19](#case-19): PASS, [C32](#case-32): PASS |
| S-FLUSH-WVEC | M-FLUSH-WVEC-UNSET | 清理多位图时未置位行 mask 与 data 保持 | planned | [C19](#case-19): PASS, [C32](#case-32): PASS |

</details>

<details><summary>CK-RESET · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RESET-IDLE | M-RESET-MASK-CLEAR | 复位期间与释放后全部 1024 个 maskOut 位清 0 | planned | [C20](#case-20): PASS, [C37](#case-37): PASS |
| S-RESET-IDLE | M-RESET-NEW-WRITE | 复位释放后新写请求按固定两拍延迟出现 | planned | [C20](#case-20): PASS, [C37](#case-37): PASS |
| S-RESET-INFLIGHT | M-RESET-INFLIGHT-CANCEL | 写或清理在途时复位：在途请求被取消、释放后不写回旧 payload | gap: 设计 owner 未确认复位生效沿、在途写与清理取消语义及 data 无复位要求；取得独立规格后补定向比较，当前不声称已验证在途取消 | — |

</details>

<details><summary>CK-DATA-UNINIT · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-DATA-UNINIT | M-UNINIT-KNOWN | 已写字节 dataOut 与输入历史 known 账本逐字节一致 | planned | [C14](#case-14): PASS, [C27](#case-27): PASS |
| S-DATA-UNINIT | M-UNINIT-UNWRITTEN | 未写字节不比较 dataOut 且对应 maskOut 必须为 0 | planned | [C14](#case-14): PASS, [C27](#case-27): PASS |

</details>

<details><summary>CK-IDLE-STABLE · PASS: 1</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-IDLE-STABLE | M-IDLE-STABLE | 无有效请求且无在途提交时连续空闲拍 dataOut 与 maskOut 逐位保持 | planned | [C33](#case-33): PASS |

</details>

<details><summary>CK-TIMING-LATENCY · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-TIMING-LATENCY | M-LATENCY-WRITE | 写请求捕获沿后输出不变、下一上升沿提交精确更新 | planned | [C21](#case-21): PASS, [C38](#case-38): PASS |
| S-TIMING-LATENCY | M-LATENCY-FLUSH | 清理请求捕获沿后输出不变、下一上升沿提交精确清 mask | planned | [C21](#case-21): PASS, [C38](#case-38): PASS |
| S-TIMING-LATENCY | M-LATENCY-NO-EARLY | 背靠背请求各按固定两拍依次提交，无提前一拍或延迟一拍 | planned | [C21](#case-21): PASS, [C38](#case-38): PASS |

</details>

<details><summary>CK-BYTE-MASK-WRITE · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-BYTE-MASK-WRITE | M-BYTE-SINGLE | 单字节 mask 写：捕获沿输出不变，提交沿仅该字节 data 与 mask 更新 | planned | [C1](#case-1): PASS, [C13](#case-13): PASS |
| S-BYTE-MASK-WRITE | M-BYTE-ZERO | 全 0 mask 有效写：请求被接受进入流水，捕获沿与提交沿后 data 与 mask 均保持原值，无字节被置位 | planned | [C11](#case-11): PASS, [C13](#case-13): PASS, [C26](#case-26): PASS |
| S-BYTE-MASK-WRITE | M-BYTE-MULTI | 多字节子集 mask 写：命中字节更新、未命中字节 data 与 mask 保持 | planned | [C13](#case-13): PASS, [C25](#case-25): PASS |
| S-BYTE-MASK-WRITE | M-BYTE-ALL | 全 1 mask 写：目标 lane 16 字节与 16 mask 位全部更新 | planned | [C11](#case-11): PASS, [C12](#case-12): PASS, [C13](#case-13): PASS, [C25](#case-25): PASS |
| S-BYTE-MASK-WRITE | M-BYTE-UNSELECTED | 未选中行与未选中 lane 保持原值 | planned | [C25](#case-25): PASS |

</details>

<details><summary>CK-DUAL-PORT · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-DUAL-PORT-MERGE | M-DUAL-DIFFLINE | 两端口同拍异行写入各自生效且互不干扰 | planned | [C15](#case-15): PASS, [C28](#case-28): PASS |
| S-DUAL-PORT-MERGE | M-DUAL-DIFFLANE | 两端口同拍同行异 lane 写入各自生效 | planned | [C15](#case-15): PASS, [C28](#case-28): PASS |
| S-DUAL-PORT-MERGE | M-DUAL-DISJOINT | 两端口同拍同 lane 不重叠字节合并生效且互不破坏 | planned | [C15](#case-15): PASS, [C28](#case-28): PASS |
| S-DUAL-PORT-OVERLAP | M-DUAL-OVERLAP | 两端口同拍同字节重叠时 1 号端口覆盖 0 号端口 | gap: 设计 owner 未确认双端口同字节优先级是否为模块合同要求及父块合法并发域；取得独立规格后补定向比较，不把同字节竞争当父块常规并发域 | — |

</details>

<details><summary>CK-INVALID-WRITE · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-INVALID-WRITE | M-INVALID-WRITE | writeReq.valid=0 且 wvec/mask/data 任意时请求拍及后续空闲拍无任何更新 | planned | [C11](#case-11): PASS, [C35](#case-35): PASS |
| S-INVALID-WRITE | M-INVALID-WRITE-WLINE | writeReq.valid=0 且 wline=1 时不产生整行广播副作用 | planned | [C35](#case-35): PASS |

</details>

<details><summary>CK-LANE-SELECT · PASS: 1</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-LANE-SELECT | M-LANE-EACH | vwordOffset&#91;1:0&#93; 取 0..3 分别选中对应 lane，其余 3 个 lane 不变 | planned | [C36](#case-36): PASS |
| S-LANE-ALIAS | M-LANE-HIGH-ALIAS | vwordOffset&#91;43:2&#93; 不同但低 2 位相同时落到同一 lane | gap: 设计 owner 未确认 44-bit vwordOffset 高位 don&&#35;x27;t-care 与 lane 别名属于模块合同；取得独立规格后补定向比较 | — |

</details>

<details><summary>CK-WLINE-BROADCAST · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WLINE-ZERO | M-WLINE-ZERO | wline=1 零 payload：目标行 4 lane 全部 data 为 0 且 64 mask 位全为 1 | planned | [C11](#case-11): PASS, [C22](#case-22): PASS, [C39](#case-39): PASS |
| S-WLINE-ZERO | M-WLINE-IGNORE-MASK | wline=1 忽略原 mask（mask=0 与部分置位均广播整行） | planned | [C22](#case-22): PASS, [C39](#case-39): PASS |
| S-WLINE-ZERO | M-WLINE-OTHER-ROWS | wline 广播时未置位行 data 与 mask 不变 | planned | [C22](#case-22): PASS, [C39](#case-39): PASS |
| S-WLINE-NONZERO | M-WLINE-NONZERO | wline=1 非零 payload 广播到目标行 4 lane | gap: 设计 owner 未确认 wline=1 非零 payload 是否属于模块级合同（父块仅发零 payload）；取得独立规格后补定向比较，当前不声称已验证 | — |

</details>

<details><summary>CK-WRITE-ACCUM · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WRITE-ACCUM | M-ACCUM-MASK | 同一行连续多拍跨 lane 与子集 mask 写时 mask 逐拍累积 | planned | [C23](#case-23): PASS, [C40](#case-40): PASS |
| S-WRITE-ACCUM | M-ACCUM-OVERWRITE | 同一 lane 后写只替换命中字节，未命中字节 data 与 mask 保持 | planned | [C23](#case-23): PASS, [C40](#case-40): PASS |

</details>

<details><summary>CK-WVEC-MULTILINE · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WVEC-MULTILINE | M-WVEC-TWO | wvec 两行位图：两个置位行同步更新、未置位行不变 | planned | [C24](#case-24): PASS, [C41](#case-41): PASS |
| S-WVEC-MULTILINE | M-WVEC-MANY | wvec 多行与全 16 行位图：全部置位行同步更新且无遗漏 | planned | [C24](#case-24): PASS, [C41](#case-41): PASS |

</details>

### 验证范围与证据缺口

- 依据未确认的需求: FC-BYTE-MASK-WRITE, FC-WLINE-BROADCAST, FC-LANE-SELECT, FC-WVEC-MULTILINE, FC-INVALID-WRITE, FC-DUAL-PORT, FC-WRITE-ACCUM, FC-FLUSH-LINE, FC-FLUSH-WVEC, FC-FLUSH-WRITE-CONCURRENT, FC-FLUSH-INVALID, FC-RESET, FC-TIMING-LATENCY, FC-IDLE-STABLE, FC-DATA-UNINIT
- 范围排除项: S-WLINE-NONZERO, S-LANE-ALIAS, S-DUAL-PORT-OVERLAP, S-RESET-INFLIGHT, static:S-SBUF-PRIO-1, static:S-SBUF-FLUSH-WRITE-1, static:S-SBUF-RESET-INFLIGHT-1, static:S-SBUF-OFFSET-TRUNC-1, static:S-SBUF-WLINE-NONZERO-1, static:S-SBUF-PIPELINE-1, static:S-SBUF-MULTILINE-1, static:S-SBUF-UNINIT-1, static:S-SBUF-IDLE-1
- 静态检查候选: id: S-SBUF-PRIO-1; source: SbufferData/SbufferData.sv; status: unconfirmed, id: S-SBUF-FLUSH-WRITE-1; source: SbufferData/SbufferData.sv; status: unconfirmed, id: S-SBUF-RESET-INFLIGHT-1; source: SbufferData/SbufferData.sv; status: unconfirmed, id: S-SBUF-OFFSET-TRUNC-1; source: SbufferData/SbufferData.sv; status: unconfirmed, id: S-SBUF-WLINE-NONZERO-1; source: SbufferData/SbufferData.sv; status: unconfirmed, id: S-SBUF-PIPELINE-1; source: SbufferData/SbufferData.sv; status: unconfirmed, id: S-SBUF-MULTILINE-1; source: SbufferData/SbufferData.sv; status: unconfirmed, id: S-SBUF-UNINIT-1; source: SbufferData/SbufferData.sv; status: unconfirmed, id: S-SBUF-IDLE-1; source: SbufferData/SbufferData.sv; status: unconfirmed

Toffee 功能覆盖率：100.00%。覆盖检查达标：true。原生覆盖是否必需：true；审阅状态：complete。

| 原生指标 | 采集状态 | 命中 / 总数 | 零命中点 | 原始覆盖率 | 有效覆盖率 | 有依据排除 | 可选缺口 | 目标 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 行覆盖 | collected | 8905 / 8907 | 2 | 99.98% | 100.00% | 2 | 0 | 99% (met) |
| 分支覆盖 | collected | 2115 / 2116 | 1 | 99.95% | 100.00% | 1 | 0 | 99% (met) |
| 翻转覆盖 | collected | 35342 / 35342 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

覆盖率产物：[results/20261226T060440Z-39ec0570/functional-coverage.json](../results/20261226T060440Z-39ec0570/functional-coverage.json)；[results/20261226T060440Z-39ec0570/coverage.html](../results/20261226T060440Z-39ec0570/coverage.html)；[results/20261226T060440Z-39ec0570/native/684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d/coverage.dat](../results/20261226T060440Z-39ec0570/native/684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d/coverage.dat)

### 场景与用例追溯

每行对应一个计划合同。关联项是带场景标签且 call 阶段通过或失败的非自检用例，并不证明 DUT 已原生执行或检查了每个字段。原始用例结果不等于需求结论，同一用例可关联多个场景。

维护中的合同：[设计规格](spec/design/SbufferData.md)；[验证计划](spec/verification/SbufferData.md)；[人工审阅](reviews)。

| 场景 | 需求 / 依据 | 来源 | 范围 / 原因 | call 阶段用例 | 原始结果 |
|---|---|---|---|---|---|
| S-BYTE-MASK-WRITE | FC-BYTE-MASK-WRITE / inferred | [SbufferData/Sbuffer.scala&#35;L133-L161; SbufferData/SbufferData.sv&#35;L4177-L4187,L11057-L11080,L16423-L16435](../../SbufferData/Sbuffer.scala#L133-L161%3B%20SbufferData%2FSbufferData.sv%23L4177-L4187%2CL11057-L11080%2CL16423-L16435) | active | [C1](#case-1), [C12](#case-12), [C11](#case-11), [C13](#case-13), [C25](#case-25), [C26](#case-26) | PASS: 6 |
| S-DATA-UNINIT | FC-DATA-UNINIT / inferred | [SbufferData/SbufferData.sv&#35;L11057-L15153,L18926-L18955; SbufferData/Sbuffer.scala&#35;L107](../../SbufferData/SbufferData.sv#L11057-L15153%2CL18926-L18955%3B%20SbufferData%2FSbuffer.scala%23L107) | active | [C14](#case-14), [C27](#case-27) | PASS: 2 |
| S-DUAL-PORT-MERGE | FC-DUAL-PORT / inferred | [SbufferData/Sbuffer.scala&#35;L133-L161; SbufferData/SbufferData.sv&#35;L11057-L11070,L15154-L15165,L15250-L15255](../../SbufferData/Sbuffer.scala#L133-L161%3B%20SbufferData%2FSbufferData.sv%23L11057-L11070%2CL15154-L15165%2CL15250-L15255) | active | [C15](#case-15), [C28](#case-28) | PASS: 2 |
| S-DUAL-PORT-OVERLAP | FC-DUAL-PORT / inferred | [SbufferData/Sbuffer.scala&#35;L133-L161; SbufferData/SbufferData.sv&#35;L11057-L11070,L15154-L15165,L15250-L15255](../../SbufferData/Sbuffer.scala#L133-L161%3B%20SbufferData%2FSbufferData.sv%23L11057-L11070%2CL15154-L15165%2CL15250-L15255) | deferred / 设计 owner 未确认双端口同字节重叠的端口优先级是否为模块合同要求及父块合法并发域；需独立规格确认后补定向比较。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-FLUSH-INVALID | FC-FLUSH-INVALID / inferred | [SbufferData/Sbuffer.scala&#35;L120; SbufferData/SbufferData.sv&#35;L18855-L18856](../../SbufferData/Sbuffer.scala#L120%3B%20SbufferData%2FSbufferData.sv%23L18855-L18856) | active | [C34](#case-34) | PASS: 1 |
| S-FLUSH-LINE | FC-FLUSH-LINE / inferred | [SbufferData/Sbuffer.scala&#35;L118-L130; SbufferData/SbufferData.sv&#35;L18855-L18886,L16423-L16424](../../SbufferData/Sbuffer.scala#L118-L130%3B%20SbufferData%2FSbufferData.sv%23L18855-L18886%2CL16423-L16424) | active | [C16](#case-16), [C29](#case-29) | PASS: 2 |
| S-FLUSH-WRITE-DIFF | FC-FLUSH-WRITE-CONCURRENT / inferred | [SbufferData/Sbuffer.scala&#35;L123-L157; SbufferData/SbufferData.sv&#35;L16423-L16424](../../SbufferData/Sbuffer.scala#L123-L157%3B%20SbufferData%2FSbufferData.sv%23L16423-L16424) | active | [C17](#case-17), [C30](#case-30) | PASS: 2 |
| S-FLUSH-WRITE-SAME | FC-FLUSH-WRITE-CONCURRENT / inferred | [SbufferData/Sbuffer.scala&#35;L123-L157; SbufferData/SbufferData.sv&#35;L16423-L16424](../../SbufferData/Sbuffer.scala#L123-L157%3B%20SbufferData%2FSbufferData.sv%23L16423-L16424) | active | [C18](#case-18), [C31](#case-31) | PASS: 2 |
| S-FLUSH-WVEC | FC-FLUSH-WVEC / inferred | [SbufferData/Sbuffer.scala&#35;L120; SbufferData/SbufferData.sv&#35;L18855-L18886](../../SbufferData/Sbuffer.scala#L120%3B%20SbufferData%2FSbufferData.sv%23L18855-L18886) | active | [C11](#case-11), [C19](#case-19), [C32](#case-32) | PASS: 3 |
| S-IDLE-STABLE | FC-IDLE-STABLE / inferred | [SbufferData/Sbuffer.scala&#35;L187-L188; SbufferData/SbufferData.sv&#35;L22398-L24445](../../SbufferData/Sbuffer.scala#L187-L188%3B%20SbufferData%2FSbufferData.sv%23L22398-L24445) | active | [C33](#case-33) | PASS: 1 |
| S-INVALID-WRITE | FC-INVALID-WRITE / inferred | [SbufferData/Sbuffer.scala&#35;L136-L137; SbufferData/SbufferData.sv&#35;L4177-L4178](../../SbufferData/Sbuffer.scala#L136-L137%3B%20SbufferData%2FSbufferData.sv%23L4177-L4178) | active | [C11](#case-11), [C35](#case-35) | PASS: 2 |
| S-LANE-ALIAS | FC-LANE-SELECT / inferred | [SbufferData/Sbuffer.scala&#35;L141,L151; SbufferData/SbufferData.sv&#35;L15158,L4177-L4187](../../SbufferData/Sbuffer.scala#L141%2CL151%3B%20SbufferData%2FSbufferData.sv%23L15158%2CL4177-L4187) | deferred / 设计 owner 未确认 44-bit vwordOffset 高位 don&&#35;x27;t-care 与 lane 别名属于模块合同；需独立规格确认后补定向比较。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-LANE-SELECT | FC-LANE-SELECT / inferred | [SbufferData/Sbuffer.scala&#35;L141,L151; SbufferData/SbufferData.sv&#35;L15158,L4177-L4187](../../SbufferData/Sbuffer.scala#L141%2CL151%3B%20SbufferData%2FSbufferData.sv%23L15158%2CL4177-L4187) | active | [C12](#case-12), [C36](#case-36) | PASS: 2 |
| S-RESET-IDLE | FC-RESET / inferred | [SbufferData/Sbuffer.scala&#35;L109-L115; SbufferData/SbufferData.sv&#35;L15347-L16421](../../SbufferData/Sbuffer.scala#L109-L115%3B%20SbufferData%2FSbufferData.sv%23L15347-L16421) | active | [C20](#case-20), [C37](#case-37) | PASS: 2 |
| S-RESET-INFLIGHT | FC-RESET / inferred | [SbufferData/Sbuffer.scala&#35;L109-L115; SbufferData/SbufferData.sv&#35;L15347-L16421](../../SbufferData/Sbuffer.scala#L109-L115%3B%20SbufferData%2FSbufferData.sv%23L15347-L16421) | deferred / 设计 owner 未确认复位生效沿、在途写与清理取消及 data 无复位要求；需独立规格确认后补定向比较。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-TIMING-LATENCY | FC-TIMING-LATENCY / inferred | [SbufferData/Sbuffer.scala&#35;L137-L138; SbufferData/SbufferData.sv&#35;L11057-L11070,L16423-L16424,L18887-L18918](../../SbufferData/Sbuffer.scala#L137-L138%3B%20SbufferData%2FSbufferData.sv%23L11057-L11070%2CL16423-L16424%2CL18887-L18918) | active | [C21](#case-21), [C38](#case-38) | PASS: 2 |
| S-WLINE-NONZERO | FC-WLINE-BROADCAST / inferred | [SbufferData/Sbuffer.scala&#35;L150-L156; SbufferData/SbufferData.sv&#35;L4185-L4187,L11057-L11061,L16423-L16424](../../SbufferData/Sbuffer.scala#L150-L156%3B%20SbufferData%2FSbufferData.sv%23L4185-L4187%2CL11057-L11061%2CL16423-L16424) | deferred / 设计 owner 未确认 wline=1 非零 payload 是否属于模块级合同（父块仅发零 payload）；需独立规格确认后再补定向比较。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-WLINE-ZERO | FC-WLINE-BROADCAST / inferred | [SbufferData/Sbuffer.scala&#35;L150-L156; SbufferData/SbufferData.sv&#35;L4185-L4187,L11057-L11061,L16423-L16424](../../SbufferData/Sbuffer.scala#L150-L156%3B%20SbufferData%2FSbufferData.sv%23L4185-L4187%2CL11057-L11061%2CL16423-L16424) | active | [C11](#case-11), [C22](#case-22), [C39](#case-39) | PASS: 3 |
| S-WRITE-ACCUM | FC-WRITE-ACCUM / inferred | [SbufferData/Sbuffer.scala&#35;L154-L157; SbufferData/SbufferData.sv&#35;L11057-L11070,L16423-L16435](../../SbufferData/Sbuffer.scala#L154-L157%3B%20SbufferData%2FSbufferData.sv%23L11057-L11070%2CL16423-L16435) | active | [C23](#case-23), [C40](#case-40) | PASS: 2 |
| S-WVEC-MULTILINE | FC-WVEC-MULTILINE / inferred | [SbufferData/Sbuffer.scala&#35;L136; SbufferData/SbufferData.sv&#35;L4177-L4178,L7425-L7426](../../SbufferData/Sbuffer.scala#L136%3B%20SbufferData%2FSbufferData.sv%23L4177-L4178%2CL7425-L7426) | active | [C12](#case-12), [C11](#case-11), [C24](#case-24), [C41](#case-41) | PASS: 4 |

### Bug 与逐例问题记录

失败用例数：0；本轮问题记录数：0。

### 逐例运行详情

按精确 nodeid 在 [cases.json](../results/20261226T060440Z-39ec0570/cases.json) 中查看完整阶段字段、采集文本和截断计数。场景标签引用上方计划合同。本轮回执不证明实现状态、判据独立性、激励已接受或逐 UID 义务已完成。采集消息不会被解析为比较、完成状态或有效种子证据。波形链接也不证明波形已分析或文件仍可用。

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;basic&#95;api&#95;byte&#95;mask&#95;write</summary>

- 设施自检：false；角色：api；场景标签：S-BYTE-MASK-WRITE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-0.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-0.fst)；DUT：class: DUTSbufferData; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3545632599852979 | not recorded |
| call | passed | 0.3409925429150462 | not recorded |
| teardown | passed | 0.276281809899956 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;sample&#95;and&#95;one&#95;write</summary>

- 设施自检：true；角色：—；场景标签：—
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-3; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.14570898283272982 | not recorded |
| call | passed | 0.14540165103971958 | not recorded |
| teardown | passed | 0.2602206850424409 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：23/23；采集时截断：false）：BUNDLE&#95;SAMPLE&#95;SMOKE&#95;OK<br>

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;wrapper&#95;metadata&#95;and&#95;widths</summary>

- 设施自检：true；角色：—；场景标签：—
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.14437145506963134 | not recorded |
| call | passed | 0.11261402699165046 | not recorded |
| teardown | passed | 0.352029318921268 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：47/47；采集时截断：false）：BUNDLE&#95;METADATA&#95;PORTS 2064 width&#95;differences=0<br>

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;wrapper&#95;negative&#95;controls</summary>

- 设施自检：true；角色：—；场景标签：—
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.14496227586641908 | not recorded |
| call | passed | 0.09990363894030452 | not recorded |
| teardown | passed | 0.27009551716037095 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：28/28；采集时截断：false）：BUNDLE&#95;NEGATIVE&#95;CONTROLS&#95;OK<br>

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;controlled&#95;width&#95;restore</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2798315999098122 | not recorded |
| call | passed | 0.3321447861380875 | not recorded |
| teardown | passed | 0.36877578287385404 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;correct&#95;sample</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-4; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24027872690930963 | not recorded |
| call | passed | 0.24293442396447062 | not recorded |
| teardown | passed | 0.268142196116969 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：29/29；采集时截断：false）：ENV&#95;COVERAGE&#95;SAMPLES 0 0 0 0<br>

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;coverage&#95;classification</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：not recorded；回执未证明实际生效的原生种子。
- 未登记原生 DUT，不推定该用例获得原生执行证明。

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00025649997405707836 | not recorded |
| call | passed | 0.0013711389619857073 | not recorded |
| teardown | passed | 0.00027254200540483 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;finish&#95;obligation</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2717022569850087 | not recorded |
| call | passed | 0.3016336550936103 | not recorded |
| teardown | passed | 0.2845554940868169 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;paired&#95;positive&#95;negative</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24393470492213964 | not recorded |
| call | passed | 0.34177905414253473 | not recorded |
| teardown | passed | 0.3069867279846221 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;fixture&#95;selftest.py::test&#95;native&#95;dut&#95;fixture&#95;identity</summary>

- 设施自检：true；角色：—；场景标签：—
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1812719590961933 | not recorded |
| call | passed | 0.0007892439607530832 | not recorded |
| teardown | passed | 0.29609773494303226 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;native&#95;coverage&#95;sweep.py::test&#95;native&#95;coverage&#95;wline&#95;flush&#95;sweep</summary>

- 设施自检：false；角色：api；场景标签：S-BYTE-MASK-WRITE, S-FLUSH-WVEC, S-INVALID-WRITE, S-WLINE-ZERO, S-WVEC-MULTILINE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-10.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-10.fst)；DUT：class: DUTSbufferData; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.32071858108974993 | not recorded |
| call | passed | 0.6840308199170977 | not recorded |
| teardown | passed | 0.27133347489871085 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;native&#95;coverage&#95;sweep.py::test&#95;native&#95;coverage&#95;write&#95;all&#95;rows&#95;lanes&#95;ports</summary>

- 设施自检：false；角色：api；场景标签：S-BYTE-MASK-WRITE, S-LANE-SELECT, S-WVEC-MULTILINE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-9.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-9.fst)；DUT：class: DUTSbufferData; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24867425300180912 | not recorded |
| call | passed | 1.2999383879359812 | not recorded |
| teardown | passed | 0.3196385339833796 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;byte&#95;mask&#95;write</summary>

- 设施自检：false；角色：random；场景标签：S-BYTE-MASK-WRITE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-11.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-11.fst)；DUT：class: DUTSbufferData; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2592489439994097 | not recorded |
| call | passed | 1.0188046689145267 | not recorded |
| teardown | passed | 0.28610439016483724 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：27/27；采集时截断：false）：RANDOM&#95;HISTORY&#95;SEED 582632<br>

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;data&#95;uninit</summary>

- 设施自检：false；角色：random；场景标签：S-DATA-UNINIT
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-22.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-22.fst)；DUT：class: DUTSbufferData; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24392758798785508 | not recorded |
| call | passed | 0.6786391700152308 | not recorded |
| teardown | passed | 0.2660819571465254 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：27/27；采集时截断：false）：RANDOM&#95;HISTORY&#95;SEED 582632<br>

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;dual&#95;port&#95;merge</summary>

- 设施自检：false；角色：random；场景标签：S-DUAL-PORT-MERGE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-14.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-14.fst)；DUT：class: DUTSbufferData; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.25166704203002155 | not recorded |
| call | passed | 0.8399019739590585 | not recorded |
| teardown | passed | 0.2942115389741957 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：27/27；采集时截断：false）：RANDOM&#95;HISTORY&#95;SEED 582632<br>

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;flush&#95;line</summary>

- 设施自检：false；角色：random；场景标签：S-FLUSH-LINE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-16.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-16.fst)；DUT：class: DUTSbufferData; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2493865208234638 | not recorded |
| call | passed | 1.6283373159822077 | not recorded |
| teardown | passed | 0.27271861606277525 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：27/27；采集时截断：false）：RANDOM&#95;HISTORY&#95;SEED 582632<br>

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;flush&#95;write&#95;diff</summary>

- 设施自检：false；角色：random；场景标签：S-FLUSH-WRITE-DIFF
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-19.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-19.fst)；DUT：class: DUTSbufferData; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2551351170986891 | not recorded |
| call | passed | 1.8678290308453143 | not recorded |
| teardown | passed | 0.2738385151606053 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：27/27；采集时截断：false）：RANDOM&#95;HISTORY&#95;SEED 582632<br>

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;flush&#95;write&#95;same</summary>

- 设施自检：false；角色：random；场景标签：S-FLUSH-WRITE-SAME
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-18.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-18.fst)；DUT：class: DUTSbufferData; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3007082720287144 | not recorded |
| call | passed | 1.328013023128733 | not recorded |
| teardown | passed | 0.30325363809242845 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：27/27；采集时截断：false）：RANDOM&#95;HISTORY&#95;SEED 582632<br>

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;flush&#95;wvec</summary>

- 设施自检：false；角色：random；场景标签：S-FLUSH-WVEC
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-17.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-17.fst)；DUT：class: DUTSbufferData; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24666434107348323 | not recorded |
| call | passed | 1.5505300529766828 | not recorded |
| teardown | passed | 0.3462454150430858 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：27/27；采集时截断：false）：RANDOM&#95;HISTORY&#95;SEED 582632<br>

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;reset&#95;idle</summary>

- 设施自检：false；角色：random；场景标签：S-RESET-IDLE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-20.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-20.fst)；DUT：class: DUTSbufferData; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2464620261453092 | not recorded |
| call | passed | 1.0183045968879014 | not recorded |
| teardown | passed | 0.26680561108514667 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：27/27；采集时截断：false）：RANDOM&#95;HISTORY&#95;SEED 582632<br>

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;timing&#95;latency</summary>

- 设施自检：false；角色：random；场景标签：S-TIMING-LATENCY
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-21.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-21.fst)；DUT：class: DUTSbufferData; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2482143898960203 | not recorded |
| call | passed | 0.9037857479415834 | not recorded |
| teardown | passed | 0.27055471087805927 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：27/27；采集时截断：false）：RANDOM&#95;HISTORY&#95;SEED 582632<br>

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;wline&#95;zero&#95;broadcast</summary>

- 设施自检：false；角色：random；场景标签：S-WLINE-ZERO
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-12.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-12.fst)；DUT：class: DUTSbufferData; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.25010637007653713 | not recorded |
| call | passed | 1.0142517341300845 | not recorded |
| teardown | passed | 0.27078052796423435 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：27/27；采集时截断：false）：RANDOM&#95;HISTORY&#95;SEED 582632<br>

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;write&#95;accum</summary>

- 设施自检：false；角色：random；场景标签：S-WRITE-ACCUM
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-15.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-15.fst)；DUT：class: DUTSbufferData; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.25835673115216196 | not recorded |
| call | passed | 1.154341593850404 | not recorded |
| teardown | passed | 3.3793031878303736 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：27/27；采集时截断：false）：RANDOM&#95;HISTORY&#95;SEED 582632<br>

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;wvec&#95;multiline</summary>

- 设施自检：false；角色：random；场景标签：S-WVEC-MULTILINE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-13.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-13.fst)；DUT：class: DUTSbufferData; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2621613941155374 | not recorded |
| call | passed | 0.9637203989550471 | not recorded |
| teardown | passed | 0.2777048258576542 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：27/27；采集时截断：false）：RANDOM&#95;HISTORY&#95;SEED 582632<br>

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;byte&#95;mask&#95;write&#95;multi&#95;all&#95;unselected</summary>

- 设施自检：false；角色：api；场景标签：S-BYTE-MASK-WRITE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-23.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-23.fst)；DUT：class: DUTSbufferData; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24418508308008313 | not recorded |
| call | passed | 0.5434395170304924 | not recorded |
| teardown | passed | 0.33065526303835213 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;byte&#95;mask&#95;zero&#95;write&#95;no&#95;change</summary>

- 设施自检：false；角色：api；场景标签：S-BYTE-MASK-WRITE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-24.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-24.fst)；DUT：class: DUTSbufferData; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2683421189431101 | not recorded |
| call | passed | 0.6447872838471085 | not recorded |
| teardown | passed | 0.2653092839755118 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;data&#95;uninit&#95;known&#95;ledger</summary>

- 设施自检：false；角色：—；场景标签：S-DATA-UNINIT
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-33; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-33.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-33.fst)；DUT：class: DUTSbufferData; instance: main/dut-33; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24755444983020425 | not recorded |
| call | passed | 0.313311745878309 | not recorded |
| teardown | passed | 0.27220907900482416 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;dual&#95;port&#95;merge</summary>

- 设施自检：false；角色：—；场景标签：S-DUAL-PORT-MERGE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-26.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-26.fst)；DUT：class: DUTSbufferData; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2497533590067178 | not recorded |
| call | passed | 0.5399861710611731 | not recorded |
| teardown | passed | 0.2790454961359501 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;flush&#95;line&#95;clears&#95;mask&#95;preserves&#95;data</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-LINE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-27.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-27.fst)；DUT：class: DUTSbufferData; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24762200005352497 | not recorded |
| call | passed | 0.5846952490974218 | not recorded |
| teardown | passed | 0.29259690595790744 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;flush&#95;write&#95;different&#95;lines</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-WRITE-DIFF
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-30.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-30.fst)；DUT：class: DUTSbufferData; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24805166199803352 | not recorded |
| call | passed | 0.5109128658659756 | not recorded |
| teardown | passed | 0.26381025603041053 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;flush&#95;write&#95;same&#95;line</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-WRITE-SAME
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-29.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-29.fst)；DUT：class: DUTSbufferData; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2492225719615817 | not recorded |
| call | passed | 0.673344095936045 | not recorded |
| teardown | passed | 0.2794995659496635 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;flush&#95;wvec&#95;multi</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-WVEC
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-28.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-28.fst)；DUT：class: DUTSbufferData; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24714081012643874 | not recorded |
| call | passed | 0.7207363450434059 | not recorded |
| teardown | passed | 0.2663435870781541 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;idle&#95;outputs&#95;stable</summary>

- 设施自检：false；角色：—；场景标签：S-IDLE-STABLE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-32.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-32.fst)；DUT：class: DUTSbufferData; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2484816329088062 | not recorded |
| call | passed | 0.6696099918335676 | not recorded |
| teardown | passed | 0.27592682000249624 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;invalid&#95;flush&#95;no&#95;side&#95;effect</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-INVALID
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-31.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-31.fst)；DUT：class: DUTSbufferData; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24948460096493363 | not recorded |
| call | passed | 0.48860522313043475 | not recorded |
| teardown | passed | 3.5757702130358666 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;invalid&#95;write&#95;no&#95;side&#95;effect</summary>

- 设施自检：false；角色：—；场景标签：S-INVALID-WRITE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-25.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-25.fst)；DUT：class: DUTSbufferData; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24570937594398856 | not recorded |
| call | passed | 0.7348812709096819 | not recorded |
| teardown | passed | 0.29114320292137563 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;lane&#95;select&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-LANE-SELECT
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-35; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-35.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-35.fst)；DUT：class: DUTSbufferData; instance: main/dut-35; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24598401715047657 | not recorded |
| call | passed | 0.664934067055583 | not recorded |
| teardown | passed | 0.27247703121975064 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;reset&#95;idle&#95;clears&#95;mask&#95;and&#95;allows&#95;new&#95;write</summary>

- 设施自检：false；角色：—；场景标签：S-RESET-IDLE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-38; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-38.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-38.fst)；DUT：class: DUTSbufferData; instance: main/dut-38; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2477778799366206 | not recorded |
| call | passed | 0.5900501268915832 | not recorded |
| teardown | passed | 0.26887958287261426 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;timing&#95;latency&#95;two&#95;edges</summary>

- 设施自检：false；角色：—；场景标签：S-TIMING-LATENCY
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-39; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-39.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-39.fst)；DUT：class: DUTSbufferData; instance: main/dut-39; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2451218171045184 | not recorded |
| call | passed | 0.6579035348258913 | not recorded |
| teardown | passed | 0.26387449400499463 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;wline&#95;zero&#95;broadcast</summary>

- 设施自检：false；角色：—；场景标签：S-WLINE-ZERO
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-34; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-34.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-34.fst)；DUT：class: DUTSbufferData; instance: main/dut-34; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24719007103703916 | not recorded |
| call | passed | 0.6018454721197486 | not recorded |
| teardown | passed | 0.2724042530171573 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;write&#95;accum&#95;and&#95;overwrite</summary>

- 设施自检：false；角色：—；场景标签：S-WRITE-ACCUM
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-37; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-37.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-37.fst)；DUT：class: DUTSbufferData; instance: main/dut-37; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24671699316240847 | not recorded |
| call | passed | 0.42916227015666664 | not recorded |
| teardown | passed | 0.2770038291346282 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;wvec&#95;multiline</summary>

- 设施自检：false；角色：—；场景标签：S-WVEC-MULTILINE
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-36; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d
- 波形：[results/20261226T060440Z-39ec0570/waveforms/main/dut-36.fst](../results/20261226T060440Z-39ec0570/waveforms/main/dut-36.fst)；DUT：class: DUTSbufferData; instance: main/dut-36; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24799626506865025 | not recorded |
| call | passed | 0.5768470840994269 | not recorded |
| teardown | passed | 0.2624512140173465 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;api&#95;sampled&#95;width&#95;vs&#95;spec&#95;expected</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-41; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.23679863521829247 | not recorded |
| call | passed | 0.29495137091726065 | not recorded |
| teardown | passed | 0.26542096491903067 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;api&#95;send&#95;accept&#95;response&#95;finish</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：582632；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbufferData; instance: main/dut-40; package: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-19@SbufferData@toffee-ut@ut@SbufferData&#95;continue/ut&#95;project/dut/SbufferData/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：684d37520a8801cd31c2f2cfbd3d7e3f239a6a772dc4cc5836365e64f0a86b7d

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.23998933006078005 | not recorded |
| call | passed | 0.5474693919532001 | not recorded |
| teardown | passed | 0.2643744561355561 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;transaction&#95;api&#95;validation&#95;before&#95;advance</summary>

- 设施自检：true；角色：—；场景标签：—
- 声明的原生种子：not recorded；回执未证明实际生效的原生种子。
- 未登记原生 DUT，不推定该用例获得原生执行证明。

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00042217993177473545 | not recorded |
| call | passed | 0.0005179119762033224 | not recorded |
| teardown | passed | 0.0003494718112051487 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;transaction&#95;field&#95;validation&#95;boundaries</summary>

- 设施自检：true；角色：—；场景标签：—
- 声明的原生种子：not recorded；回执未证明实际生效的原生种子。
- 未登记原生 DUT，不推定该用例获得原生执行证明。

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00019049202091991901 | not recorded |
| call | passed | 0.0010096700862050056 | not recorded |
| teardown | passed | 0.00019775494001805782 | not recorded |

</details>

### 运行来源与原始产物

- 记录的运行环境：python: /home/piyan/UCAgent-data-api/.venv/bin/python; toffee&#95;module: /home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.5.0; xcomm&#95;version: 2.1.0
- 记录的用例选择：keyword: ; markers: ; targets: tests
- 记录的退出码：0（不是硬件验收结论）
- 源码映射身份：files: 44; sha256: 707faafb7aa6fcee21d8427af3195c95e4d879cd6c7e3d7eb4b17d86f026ee7c

回执和清单保留源码哈希与构建身份。请求种子或声明种子相同，不能证明不同版本的原生激励完全相同。

- [results/20261226T060440Z-39ec0570/cases.json](../results/20261226T060440Z-39ec0570/cases.json)
- [results/20261226T060440Z-39ec0570/junit.xml](../results/20261226T060440Z-39ec0570/junit.xml)
- [results/20261226T060440Z-39ec0570/manifest.json](../results/20261226T060440Z-39ec0570/manifest.json)
- [results/20261226T060440Z-39ec0570/receipt.json](../results/20261226T060440Z-39ec0570/receipt.json)
- [results/20261226T060440Z-39ec0570/stderr.log](../results/20261226T060440Z-39ec0570/stderr.log)
- [results/20261226T060440Z-39ec0570/stdout.log](../results/20261226T060440Z-39ec0570/stdout.log)

<!-- toffee-ut-summary:end -->
