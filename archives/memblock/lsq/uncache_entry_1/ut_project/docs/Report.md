
# UncacheEntry_1 单元验证报告

<!-- toffee-ut-summary:start -->

## ToffeeUT 验证结果

**交付状态：INCOMPLETE**

- 本轮运行：[results/20261226T060707Z-451bf093](../results/20261226T060707Z-451bf093)
- 全量选择：true；请求种子：792529
- 工作区说明：[README.md](../../README.md)
- 机器摘要：[delivery-summary.json](delivery-summary.json)

用例按 pytest 精确节点 ID 统计。功能候选的筛选标签不证明已实现或已检查。退出码为 0、覆盖点命中或流程完成都不代表 DUT 硬件验收通过。

| 用例范围 | 总数 | 原始结果 |
|---|---:|---|
| 全部用例 | 43 | PASS: 43 |
| 功能候选 | 37 | PASS: 37 |
| 设施自检 | 6 | PASS: 6 |

### FG / FC / CK 验证进度

FG：9；FC：16；CK：24 （UNCERTAIN: 24）。

**已比较：89 / 89 个计划项（100.00%）** · PASS: 89。每个矩阵项只计一次，失败项仍计入。

| FG | FC | CK | 检查内容 | 已比较 / 计划 | 结果 | Toffee 覆盖 | 失败 CASE |
|---|---|---|---|---:|---|---|---|
| FG-ALLOC-ISSUE | FC-ALLOC | CK-ALLOC-REQ | 以独立输入记录预期下一拍 io&#95;allocated=1，各有效输出阶段字段与输入逐字段相等；无效 payload 阶段不比较；不得在活动 owner 上覆盖请求或把同拍内部 flush 当作零气泡分配。 | 4 / 4 | UNCERTAIN | [UncacheEntry&#95;1.alloc&#95;request / allocated&#95;after&#95;edge](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.alloc&#95;request / fields&#95;match](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.alloc&#95;request / req&#95;type](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.alloc&#95;request / same&#95;cycle&#95;issue](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.exception / reserved&#95;bits](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-ALLOC-ISSUE | FC-ISSUE | CK-ISSUE-MMIO | 用独立 ROB 年龄模型计算不晚于寄存 pendingPtr 的条件（含复位后首拍使用 0 的相位），比较进入 s&#95;req 的许可拍与 io&#95;uncache&#95;req&#95;valid 首次有效拍；不许可时保持 s&#95;idle 且无总线请求。 | 4 / 4 | UNCERTAIN | [UncacheEntry&#95;1.issue&#95;mmio / outcome](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.issue&#95;mmio / relation](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.issue&#95;mmio / relation&#95;x&#95;outcome](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.issue&#95;mmio&#95;regphase / phase&#95;evidence](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-ALLOC-ISSUE | FC-ISSUE | CK-ISSUE-NC | 独立模型预期 NC 不等待 pendingPtr，在请求保存后的下一边沿进入发起阶段并在无取消时呈现 io&#95;uncache&#95;req&#95;valid；比较首次 valid 拍与预期相位一致。 | 1 / 1 | UNCERTAIN | [UncacheEntry&#95;1.issue&#95;nc / issue&#95;phase](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.issue&#95;nc / pending&#95;relation](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.issue&#95;nc / pending&#95;x&#95;issue](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-ALLOC-ISSUE | FC-MMIOSEL | CK-MMIOSEL-LEVELS | 独立阶段模型预期 io&#95;mmioSelect 仅当锁存类型为 MMIO 且状态非空闲时为 1，否则恒 0；与 req&#95;valid 或握手无必然等价关系。 | 3 / 3 | UNCERTAIN | [UncacheEntry&#95;1.mmiosel / stage&#95;select](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.mmiosel&#95;contrast / contrast](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-BUS-REQ | FC-MASK | CK-MASK-HALF | 独立字节掩码模型按 paddr&#91;3&#93; 选择输入 mask&#91;7:0&#93; 或 mask&#91;15:8&#93;，与实测 8 位 mask 逐位相等，背压期间不变。 | 4 / 4 | UNCERTAIN | [UncacheEntry&#95;1.mask / addr3](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.mask / half](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.mask / pattern](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.mask / half&#95;x&#95;pattern](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.mask&#95;hold / hold](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-BUS-REQ | FC-REQ | CK-REQ-CANCEL | 预期 needFlush 同拍压制 io&#95;uncache&#95;req&#95;valid、该边沿 flush 释放（io&#95;allocated=0）且无后续 wakeup/Out，不产生总线握手；随后新合法请求可重新发起。 | 3 / 3 | UNCERTAIN | [UncacheEntry&#95;1.req&#95;cancel / evidence](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-BUS-REQ | FC-REQ | CK-REQ-HOLD | 独立合法总线模型预期背压期间 valid 与全部 payload 保持，仅首个 valid&amp;ready 沿算一次握手并转入等待回包，握手后不再重复请求；完成义务核对无第二次请求且后续响应阶段正常。 | 3 / 3 | UNCERTAIN | [UncacheEntry&#95;1.req&#95;hold / backpressure](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.req&#95;hold / fields&#95;match](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.req&#95;hold / handshake](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.req&#95;hold / req&#95;type](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.req&#95;hold / type&#95;x&#95;backpressure](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-CANCEL | FC-AGE | CK-AGE-CANCEL | 独立 ROB 年龄模型按候选判据计算 needFlush；比较取消/幸存结果与模型一致；较老或不匹配 redirect 事务必须完整完成，匹配 redirect 按阶段取消，禁止只用 value 相等判断。 | 4 / 4 | UNCERTAIN | [UncacheEntry&#95;1.age&#95;cancel / outcome](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.age&#95;cancel / relation](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.age&#95;cancel / relation&#95;x&#95;outcome](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.age&#95;cancel&#95;samecycle / evidence](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-CANCEL | FC-AGE | CK-AGE-ISSUE | 独立 ROB 年龄模型按不晚于寄存 pendingPtr 的候选判据计算许可拍；比较发起拍与模型一致，覆盖跨环与 former/latter 方向；不把数值相等当作唯一许可。 | 3 / 3 | UNCERTAIN | [UncacheEntry&#95;1.issue&#95;mmio / outcome](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.issue&#95;mmio / relation](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.issue&#95;mmio / relation&#95;x&#95;outcome](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.issue&#95;mmio&#95;regphase / phase&#95;evidence](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-CANCEL | FC-FLUSH | CK-FLUSH-EARLY | 预期 s&#95;idle/wait ROB 与 s&#95;req 的匹配取消立即 flush 释放 io&#95;allocated=0，s&#95;req 同拍压制 req&#95;valid，不产生总线握手或后续 wakeup/Out/exception（除已发生消费），取消后 entry 可接受并完成新事务。 | 3 / 3 | UNCERTAIN | [UncacheEntry&#95;1.flush&#95;early / evidence](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-CANCEL | FC-FLUSH | CK-FLUSH-RESP-STICKY | 预期 s&#95;resp 中取消只锁存 needFlushReg 且不提前释放；撤回 redirect 后仍保持取消；response 到达同拍 flush 回 s&#95;idle、io&#95;allocated=0 且不产生 wakeup/Out（旧数据不报告）；对照无取消时进入 wakeup。 | 3 / 3 | UNCERTAIN | [UncacheEntry&#95;1.flush&#95;resp / evidence](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-CANCEL | FC-FLUSH | CK-FLUSH-WAKE-OUT | 预期 s&#95;wakeup 取消后转 idle 且无后续 Out；s&#95;wait 取消/写回转 idle 释放；同拍 wakeup/Out 握手或消费的公开后果按 RTL 合法相位保留（消费同拍产生后一拍 exception），取消后旧事务无其他完成且 entry 可重用。 | 4 / 4 | UNCERTAIN | [UncacheEntry&#95;1.flush&#95;wake&#95;out / req&#95;type](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.flush&#95;wake&#95;out / result](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.flush&#95;wake&#95;out / stage&#95;ready](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.flush&#95;wake&#95;out / stage&#95;ready&#95;x&#95;type](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-IDLE | FC-IDLE | CK-IDLE-STABLE | 独立空闲期望所有事务输出 valid=0（写回后合法一拍 exception 除外）、禁用 payload 变化前后状态与输出完全相同、非选择 ready 不触发握手/推进；有效输入对照确认检查能区分。 | 4 / 4 | UNCERTAIN | [UncacheEntry&#95;1.idle / evidence](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-OUTPUT-EXC | FC-EXCEPTION | CK-EXCEPTION-PAYLOAD | 独立异常记录预期写回后一拍 valid=1 恰好一拍，8 位透传原值、5=nderr/&#95;19=derr、元信息字段与原请求逐位相等；无错误也报告；无新消费时下一拍 valid=0。 | 5 / 5 | UNCERTAIN | [UncacheEntry&#95;1.exception / err&#95;comb](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.exception / fullva&#95;checked](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.exception / gpaddr&#95;checked](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.exception / is&#95;hyper&#95;checked](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.exception / is&#95;vs&#95;nonleaf&#95;checked](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.exception / reserved&#95;bits](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.exception / rob&#95;idx&#95;checked](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.exception&#95;timing / timing](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-OUTPUT-EXC | FC-OUT | CK-OUT-CANCEL | 预期当前拍 needFlush 不直接屏蔽 Out.valid；ready=0 时转 flush 释放且无消费异常；ready=1 与 redirect 同拍仍算一次消费、产生对应下一拍 exception 并释放；对照确认写回后果不丢失且无二次消费。 | 3 / 3 | UNCERTAIN | [UncacheEntry&#95;1.out&#95;cancel / cancel&#95;ready](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.out&#95;cancel / req&#95;type](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.out&#95;cancel / result](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.out&#95;cancel / type&#95;x&#95;cancel&#95;ready](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-OUTPUT-EXC | FC-OUT | CK-OUT-DATA | 独立消费模型预期仅匹配通道 valid=1 且 payload 与请求/响应独立记录逐字段相等（mmioRawData 仅在 mmioOut&#95;valid 时有意义，NC paddr/data 与错误位对应）；背压保持、非匹配 ready 不写回、消费仅释放一次（无重复 Out/写回）并触发下一拍 exception。 | 5 / 5 | UNCERTAIN | [UncacheEntry&#95;1.resp&#95;data&#95;walk / bit&#95;index](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.out / backpressure](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.out / err&#95;comb](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.out / lqidx&#95;flag](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.out / lqidx&#95;value](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.out / payload&#95;match](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.out / release](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.out / req&#95;type](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.out / type&#95;x&#95;backpressure](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.out / type&#95;x&#95;err](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-RESET | FC-RESET | CK-RESET-STAGES | 按独立事务生命周期模型预期主状态与所有有效输出清零、旧事务无 wakeup/Out/消费/异常完成；复位释放后新事务完整比较独立预期并结清旧事务义务。复位后异常负载见 CK-RESET-EXC-PENDING，不把首拍异常 payload 计入本检查。 | 7 / 7 | UNCERTAIN | [UncacheEntry&#95;1.reset / exc&#95;valid&#95;after&#95;reset](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.reset / outputs&#95;cleared](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.reset / stage](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-RESET | FC-RESET-EXC | CK-RESET-EXC-PENDING | 当前无独立复位合同，期望值未确定；记录实测只作为待确认证据，不判定 PASS/FAIL，不把旧负载或任选值当作期望。待负责人确认是否立即清零与最短脉宽后再定义比较。 | — | UNCERTAIN | — | — |
| FG-RESP-ID | FC-ID | CK-ID-BIND | 独立身份模型预期命中边沿后下一拍 slaveId&#95;valid=1 且 bits=sid，sid 完整保持至 writeback/flush/新请求；无效/旧 sid 不比较，完成义务核对 header 绑定与释放一致。 | 5 / 5 | UNCERTAIN | [UncacheEntry&#95;1.id&#95;bind / phase](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.id&#95;bind / sid](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.id&#95;lifecycle / lifecycle](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-RESP-ID | FC-ID | CK-ID-REJECT | 独立路由模型预期凡完整 mid!=7&&#35;x27;h1 或 req&#95;valid=0 均不改变 slaveAccept/slaveId，不产生 io&#95;slaveId&#95;valid，不影响后续正常绑定；比较实测不变性。 | 3 / 3 | UNCERTAIN | [UncacheEntry&#95;1.id&#95;reject / mid](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.id&#95;reject / rejected](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.id&#95;reject / req&#95;valid&#95;state](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.id&#95;reject / mid&#95;x&#95;req&#95;valid](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.id&#95;reject&#95;follow / follow](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-RESP-ID | FC-RESP | CK-RESP-SAVE | 独立响应记录预期 data 与两个错误位被保存并在后续有效输出正确呈现；未取消时进入 wakeup，取消挂起时同拍 flush 回空闲、io&#95;allocated=0 且不产生 wakeup/Out；重复响应不在合法域内，不据此声明协议通过。 | 6 / 6 | UNCERTAIN | [UncacheEntry&#95;1.resp / cancel&#95;kind](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.resp / cancel&#95;result](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.resp / data&#95;pattern](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.resp / delay](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.resp / err&#95;comb](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.resp / req&#95;type](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.resp / type&#95;x&#95;err](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.resp&#95;data&#95;walk / bit&#95;index](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-REUSE | FC-REUSE | CK-REUSE-CYCLE | 独立生命周期记录预期新事务仅在自身合法请求/响应/绑定后出现对应值，旧 sid&#95;valid 从 0 重来、旧 error/data/exception 不泄漏/不重复；每轮按身份与字段完整比较并结清，不以旧值残留作为新值证据。 | 5 / 5 | UNCERTAIN | [UncacheEntry&#95;1.reuse / no&#95;leak](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.reuse / release&#95;kind](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.reuse / rounds](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.reuse / sid&#95;restart](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.reuse / type&#95;transition](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.reuse / release&#95;x&#95;transition](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-WAKEUP | FC-WAKE | CK-WAKE-CANCEL | 预期 needFlushReg 掩码 wakeup valid 且转 flush；仅当前 needFlush 时同拍可仍见 valid/握手但该边沿 flush 回 s&#95;idle 且不产生后续 Out；粘滞取消不因 redirect 撤回消失；核对无旧 Out 并可重用。 | 3 / 3 | UNCERTAIN | [UncacheEntry&#95;1.wake&#95;cancel / cancel&#95;phase](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.wake&#95;cancel / ready](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.wake&#95;cancel / result](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.wake&#95;cancel / phase&#95;x&#95;ready](../results/20261226T060707Z-451bf093/coverage.html) | — |
| FG-WAKEUP | FC-WAKE | CK-WAKE-SELECT | 独立类型模型预期仅锁存类型匹配通道 valid=1 且 bits 为原 lqIdx；背压期间 valid/bits 保持，非匹配 ready 无副作用，匹配 ready 握手一次后仅推进到 s&#95;wait 并随后出现对应 Out；类型错误通道恒 0。 | 4 / 4 | UNCERTAIN | [UncacheEntry&#95;1.wake / backpressure](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.wake / lqidx&#95;flag](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.wake / lqidx&#95;value](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.wake / req&#95;type](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.wake / type&#95;x&#95;backpressure](../results/20261226T060707Z-451bf093/coverage.html), [UncacheEntry&#95;1.wake&#95;order / order](../results/20261226T060707Z-451bf093/coverage.html) | — |

<details><summary>CK-ALLOC-REQ · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ALLOC-REQ | M-ALLOC-MMIO-SAVE | MMIO 请求保存完整字段并在后续有效输出阶段逐字段透传 | planned | [C10](#case-10): PASS, [C23](#case-23): PASS |
| S-ALLOC-REQ | M-ALLOC-NC-SAVE | NC 请求保存完整字段并在后续有效输出阶段逐字段透传 | planned | [C10](#case-10): PASS, [C23](#case-23): PASS |
| S-ALLOC-REQ | M-ALLOC-OWNER-PHASE | io&#95;req&#95;valid 边沿后 io&#95;allocated=1 且同拍不当作已发总线请求 | planned | [C10](#case-10): PASS, [C23](#case-23): PASS |
| S-ALLOC-REQ | M-ALLOC-RESERVED-EXC | 8 个保留输入异常位在消费后 io&#95;exception&#95;bits 原值透传 | planned | [C10](#case-10): PASS, [C23](#case-23): PASS |
| S-ALLOC-OOD | M-ALLOC-OOD | 活动 owner 覆盖及同拍 flush 新请求的非零气泡边界（合法域外） | out-of-domain: 上层 FreeList 过滤 redirect 且不保证零气泡分配；由 LoadQueueUncache 分配/过滤验证承接 | — |

</details>

<details><summary>CK-ISSUE-MMIO · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ISSUE-MMIO | M-ISSUE-MMIO-ALLOW | 许可年龄层（older/equal 及合法 former/latter 组合）MMIO 进入 s&#95;req 时机 | planned | [C13](#case-13): PASS, [C31](#case-31): PASS |
| S-ISSUE-MMIO | M-ISSUE-MMIO-BLOCK | 不许可年龄层（later/反向 former-latter）保持 s&#95;idle 且 io&#95;uncache&#95;req&#95;valid=0 | planned | [C13](#case-13): PASS, [C31](#case-31): PASS |
| S-ISSUE-MMIO | M-ISSUE-MMIO-REGPHASE | pendingPtr 一级寄存相位：输入改变后下一拍才影响许可判定 | planned | [C13](#case-13): PASS, [C31](#case-31): PASS |
| S-ISSUE-MMIO | M-ISSUE-MMIO-RESET-FIRST | 复位后首沿使用 pendingPtr 寄存复位值 0，再于该沿采样输入 | planned | [C31](#case-31): PASS |

</details>

<details><summary>CK-ISSUE-NC · PASS: 1</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ISSUE-NC | M-ISSUE-NC-NOWAIT | NC 保存后下一拍即呈现 io&#95;uncache&#95;req&#95;valid，不受 pendingPtr 年龄影响 | planned | [C3](#case-3): PASS, [C14](#case-14): PASS |

</details>

<details><summary>CK-MMIOSEL-LEVELS · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-MMIOSEL-LEVELS | M-MMIOSEL-MMIO | MMIO 在 s&#95;req/s&#95;resp/s&#95;wakeup/s&#95;wait 为 1，s&#95;idle 等待 ROB 为 0 | planned | [C33](#case-33): PASS |
| S-MMIOSEL-LEVELS | M-MMIOSEL-NC | NC 全生命周期包括 s&#95;resp/wakeup/Out 阶段 io&#95;mmioSelect 恒 0 | planned | [C33](#case-33): PASS |
| S-MMIOSEL-LEVELS | M-MMIOSEL-NOT-EQUIV | io&#95;mmioSelect 与 io&#95;uncache&#95;req&#95;valid/握手不等价的阶段可区分 | planned | [C33](#case-33): PASS |

</details>

<details><summary>CK-MASK-HALF · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-MASK-HALF | M-MASK-LOW | paddr&#91;3&#93;=0 时 io&#95;uncache&#95;req&#95;bits&#95;mask 等于输入 mask&#91;7:0&#93; 且逐位相等 | planned | [C15](#case-15): PASS, [C32](#case-32): PASS |
| S-MASK-HALF | M-MASK-HIGH | paddr&#91;3&#93;=1 时 io&#95;uncache&#95;req&#95;bits&#95;mask 等于输入 mask&#91;15:8&#93; 且逐位相等 | planned | [C15](#case-15): PASS, [C32](#case-32): PASS |
| S-MASK-HALF | M-MASK-HOLD | 背压期间 io&#95;uncache&#95;req&#95;bits&#95;mask 保持 | planned | [C15](#case-15): PASS, [C32](#case-32): PASS |
| S-MASK-HALF | M-MASK-ADDR3 | io&#95;uncache&#95;req&#95;bits&#95;addr&#91;3&#93; 与锁存 paddr&#91;3&#93; 一致 | planned | [C15](#case-15): PASS, [C32](#case-32): PASS |

</details>

<details><summary>CK-REQ-CANCEL · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-REQ-CANCEL | M-REQ-CANCEL-SAME | s&#95;req 中匹配 needFlush 同拍组合压制 io&#95;uncache&#95;req&#95;valid | planned | [C36](#case-36): PASS |
| S-REQ-CANCEL | M-REQ-CANCEL-RELEASE | 取消边沿 flush 释放 io&#95;allocated 且无总线握手或旧后续输出 | planned | [C36](#case-36): PASS |
| S-REQ-CANCEL | M-REQ-CANCEL-RETRY | 取消后新合法请求可重新发起并完成 | planned | [C36](#case-36): PASS |

</details>

<details><summary>CK-REQ-HOLD · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-REQ-HOLD | M-REQ-HOLD | 背压各拍 io&#95;uncache&#95;req&#95;valid 与全部 payload 保持 | planned | [C17](#case-17): PASS, [C37](#case-37): PASS |
| S-REQ-HOLD | M-REQ-HANDSHAKE-ONCE | 仅首个 valid&amp;ready 上升沿握手一次，握手后不再重复请求 | planned | [C17](#case-17): PASS, [C37](#case-37): PASS |
| S-REQ-HOLD | M-REQ-FIELDS | MMIO/NC 握手沿 robIdx/addr/vaddr/mask/nc/memBackTypeMM 与锁存请求逐字段相等 | planned | [C17](#case-17): PASS, [C37](#case-37): PASS |
| S-REQ-ID-OOD | M-REQ-ID-OOD | uncache.req.id/cmd/data 不出现在本 top 导出端口的域外观察 | out-of-domain: 字段已被上游裁剪；由 LoadQueueUncache 父级与总线协议验证承接，本层不伪造端口 | — |

</details>

<details><summary>CK-AGE-CANCEL · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-AGE-CANCEL | M-AGE-CANCEL-MATCH | 匹配年龄关系（较新/相等/跨环/level 与 former-latter 判据）redirect 按阶段取消 | planned | [C8](#case-8): PASS, [C21](#case-21): PASS |
| S-AGE-CANCEL | M-AGE-CANCEL-OLDER | 较老/无效/不匹配 redirect 不取消当前 owner，事务完整完成至 wakeup/Out/exception | planned | [C8](#case-8): PASS, [C21](#case-21): PASS |
| S-AGE-CANCEL | M-AGE-CANCEL-LEVEL | value 相等时 level 与 isFormer/latter（含 flushAfter/flushSelf 语义）决定取消或幸存 | planned | [C8](#case-8): PASS, [C21](#case-21): PASS |
| S-AGE-CANCEL | M-AGE-CANCEL-SAMECYCLE | redirect 与 io&#95;req&#95;valid 同拍不取消新保存请求（依赖旧 req&#95;valid） | planned | [C8](#case-8): PASS, [C21](#case-21): PASS |

</details>

<details><summary>CK-AGE-ISSUE · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-AGE-ISSUE | M-AGE-ISSUE-ALLOW | 不晚于寄存 pendingPtr 的年龄关系（含跨环/former-latter）许可进入发起 | planned | [C9](#case-9): PASS, [C22](#case-22): PASS |
| S-AGE-ISSUE | M-AGE-ISSUE-BLOCK | 晚于 pendingPtr 或反向 former-latter 关系保持空闲无总线请求 | planned | [C9](#case-9): PASS, [C22](#case-22): PASS |
| S-AGE-ISSUE | M-AGE-ISSUE-REG | pendingPtr 一级寄存器相位与许可证拍一致（输入改变下一拍生效） | planned | [C22](#case-22): PASS |

</details>

<details><summary>CK-FLUSH-EARLY · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FLUSH-EARLY | M-FLUSH-EARLY-WAITROB | 等待 ROB 阶段匹配 redirect 立即释放且无总线副作用 | planned | [C25](#case-25): PASS |
| S-FLUSH-EARLY | M-FLUSH-EARLY-REQ | s&#95;req 阶段匹配 redirect 同拍压制 io&#95;uncache&#95;req&#95;valid 并释放 | planned | [C25](#case-25): PASS |
| S-FLUSH-EARLY | M-FLUSH-EARLY-RETRY | 提前取消后无旧完成且新合法事务可完成 | planned | [C25](#case-25): PASS |

</details>

<details><summary>CK-FLUSH-RESP-STICKY · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FLUSH-RESP-STICKY | M-FLUSH-RESP-HOLD | s&#95;resp 匹配 redirect 只锁存 needFlushReg 不提前释放，撤回后仍保持 | planned | [C26](#case-26): PASS |
| S-FLUSH-RESP-STICKY | M-FLUSH-RESP-RELEASE | 取消挂起时 response 到达同拍 flush 释放且无 wakeup/Out | planned | [C26](#case-26): PASS |
| S-FLUSH-RESP-STICKY | M-FLUSH-RESP-CONTROL | 无取消 response 对照正常进入 wakeup，区分取消效果 | planned | [C26](#case-26): PASS |

</details>

<details><summary>CK-FLUSH-WAKE-OUT · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FLUSH-WAKE-OUT | M-FLUSH-WAKE | s&#95;wakeup 匹配取消（当前/寄存）转 idle 且无后续 Out，当前 needFlush 同拍握手后果保留 | planned | [C27](#case-27): PASS |
| S-FLUSH-WAKE-OUT | M-FLUSH-OUT-NOEXC | s&#95;wait 取消且 ready=0 时转 flush 释放且无消费 exception | planned | [C27](#case-27): PASS |
| S-FLUSH-WAKE-OUT | M-FLUSH-OUT-CONSUME | s&#95;wait 取消且 ready=1 同拍消费并产生后一拍 exception | planned | [C27](#case-27): PASS |
| S-FLUSH-WAKE-OUT | M-FLUSH-WAKEOUT-REUSE | 取消释放后无旧完成且新合法事务可完成 | planned | [C27](#case-27): PASS |

</details>

<details><summary>CK-IDLE-STABLE · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-IDLE-STABLE | M-IDLE-VALIDS | 空闲多拍全部事务输出 valid 保持 0（合法一拍 exception 除外） | planned | [C12](#case-12): PASS, [C30](#case-30): PASS |
| S-IDLE-STABLE | M-IDLE-DISABLED-PAYLOAD | 无效输入的 payload 翻转不改变状态或输出 | planned | [C12](#case-12): PASS, [C30](#case-30): PASS |
| S-IDLE-STABLE | M-IDLE-NONSELECT-READY | 非选择通道 ready 不触发握手/写回/状态推进 | planned | [C12](#case-12): PASS, [C30](#case-30): PASS |
| S-IDLE-STABLE | M-IDLE-CONTROL | 有效输入对照出现预期输出变化，确认检查能区分 | planned | [C12](#case-12): PASS, [C30](#case-30): PASS |

</details>

<details><summary>CK-EXCEPTION-PAYLOAD · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-EXCEPTION-PAYLOAD | M-EXC-VALID-TIMING | 写回后一拍 io&#95;exception&#95;valid=1 恰好一拍，无新消费下一拍回 0 | planned | [C11](#case-11): PASS, [C24](#case-24): PASS |
| S-EXCEPTION-PAYLOAD | M-EXC-ERR-MAP | 四种响应错误组合映射 exceptionVec&#95;5=nderr/&#95;19=derr 且 00 也报告 | planned | [C11](#case-11): PASS, [C24](#case-24): PASS |
| S-EXCEPTION-PAYLOAD | M-EXC-RESERVED-BITS | 8 个保留输入异常位逐位原值透传 | planned | [C11](#case-11): PASS, [C24](#case-24): PASS |
| S-EXCEPTION-PAYLOAD | M-EXC-META | robIdx/fullva/gpaddr/isHyper/isForVSnonLeafPTE 与原请求逐字段相等 | planned | [C11](#case-11): PASS, [C24](#case-24): PASS |
| S-EXCEPTION-PAYLOAD | M-EXC-CONSECUTIVE | 连续两次消费分别产生对应的一拍异常且不混淆 | planned | [C24](#case-24): PASS |
| S-EXC-PARENT-OOD | M-EXC-PARENT-OOD | 保留输入异常位的父级入队过滤、ROB 提交与异常汇聚（合法域外） | out-of-domain: 父级 LoadQueueUncache/ROB 负责异常汇聚与过滤；本层只做接口级元信息透传 | — |

</details>

<details><summary>CK-OUT-CANCEL · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-OUT-CANCEL | M-OUT-CANCEL-VALID | s&#95;wait 中当前 needFlush 不直接屏蔽 Out valid 且 ready=0 时转 flush 释放 | planned | [C34](#case-34): PASS |
| S-OUT-CANCEL | M-OUT-CANCEL-CONSUME | redirect 同拍 ready=1 仍完成一次消费并产生下一拍 exception | planned | [C34](#case-34): PASS |
| S-OUT-CANCEL | M-OUT-CANCEL-NOEXC | redirect 且 ready=0 时无消费异常、无旧完成且可重用 | planned | [C34](#case-34): PASS |

</details>

<details><summary>CK-OUT-DATA · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-OUT-DATA | M-OUT-MMIO | MMIO Out 有效时 debug&#95;paddr/lqIdx/exceptionVec&#95;5/19 与 mmioRawData&#95;lqData 逐字段正确 | planned | [C16](#case-16): PASS, [C35](#case-35): PASS |
| S-OUT-DATA | M-OUT-NC | NC Out 有效时 paddr/data/lqIdx/exceptionVec&#95;5/19 逐字段正确 | planned | [C16](#case-16): PASS, [C35](#case-35): PASS |
| S-OUT-DATA | M-OUT-HOLD | 对应 ready=0 背压期间 Out valid 与有效 payload 保持 | planned | [C16](#case-16): PASS, [C35](#case-35): PASS |
| S-OUT-DATA | M-OUT-MISMATCH-READY | 非选择通道 ready 变化不触发写回/推进，仅匹配通道消费一次 | planned | [C16](#case-16): PASS, [C35](#case-35): PASS |
| S-OUT-DATA | M-OUT-RELEASE | 消费后下一拍 io&#95;allocated=0、io&#95;slaveId&#95;valid=0 且无重复 Out/消费并触发下一拍 exception | planned | [C16](#case-16): PASS, [C35](#case-35): PASS |

</details>

<details><summary>CK-RESET-STAGES · PASS: 7</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RESET-STAGES | M-RESET-IDLE | 空闲前态复位后保持空闲且无旧事务输出 | planned | [C38](#case-38): PASS |
| S-RESET-STAGES | M-RESET-WAITROB | 已保存等待 ROB 前态复位后清除 io&#95;allocated 且不发起旧总线请求 | planned | [C38](#case-38): PASS |
| S-RESET-STAGES | M-RESET-REQ | 总线请求阶段复位后 io&#95;uncache&#95;req&#95;valid 清除且无旧握手 | planned | [C38](#case-38): PASS |
| S-RESET-STAGES | M-RESET-RESP | 等待回包阶段复位后无旧 wakeup/Out/异常完成 | planned | [C38](#case-38): PASS |
| S-RESET-STAGES | M-RESET-WAKE | wakeup 阶段复位后 wakeup valid 清除且无旧 Out/异常 | planned | [C38](#case-38): PASS |
| S-RESET-STAGES | M-RESET-WAIT | 消费阶段复位后 Out valid 清除且无旧消费异常 | planned | [C38](#case-38): PASS |
| S-RESET-STAGES | M-RESET-EXC-VALID | reset 保持至少一个 clock 上升沿后 io&#95;exception&#95;valid 清零 | planned | [C38](#case-38): PASS |

</details>

<details><summary>CK-RESET-EXC-PENDING · —</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RESET-EXC | M-RESET-EXC-PENDING | 复位断言/保持/释放首拍异常输出合法期望待确认 | gap: FC-RESET-EXC 为 open；RTL 未覆盖异常输出寄存器且无独立合同定义期望，需负责人确认是否立即清零及最短脉宽后补定向比较 | — |

</details>

<details><summary>CK-ID-BIND · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ID-BIND | M-ID-BIND-NEXT | 完整 mid==7&&#35;x27;h1 命中后下一拍 io&#95;slaveId&#95;valid=1 且 bits=sid，命中间拍保持旧值 | planned | [C28](#case-28): PASS |
| S-ID-BIND | M-ID-SID-ALL | sid 0&#126;15 全值绑定且 io&#95;slaveId&#95;bits 逐位等于输入 sid | planned | [C28](#case-28): PASS |
| S-ID-BIND | M-ID-HOLD | sid 与 slaveId&#95;valid 从绑定保持至 writeback/flush/新请求 | planned | [C28](#case-28): PASS |
| S-ID-BIND | M-ID-CLEAR | writeback/flush/新请求后 io&#95;slaveId&#95;valid 清零且无旧 sid 语义 | planned | [C28](#case-28): PASS |
| S-ID-BIND | M-ID-HS-PHASE | idResp 在真实 uncache.req 握手当拍及之后到达均相位正确地绑定 | planned | [C28](#case-28): PASS |

</details>

<details><summary>CK-ID-REJECT · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ID-REJECT | M-ID-REJECT-MID | req&#95;valid=1 下所有非 7&&#35;x27;h1 mid（含高位别名）均不产生绑定 | planned | [C29](#case-29): PASS |
| S-ID-REJECT | M-ID-REJECT-IDLE | req&#95;valid=0 下任意 mid 的 idResp 不产生 slaveId&#95;valid | planned | [C29](#case-29): PASS |
| S-ID-REJECT | M-ID-REJECT-FOLLOW | 拒绝错误 mid 后合法 7&&#35;x27;h1 仍可绑定且状态无副作用 | planned | [C29](#case-29): PASS |

</details>

<details><summary>CK-RESP-SAVE · PASS: 6</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RESP-SAVE | M-RESP-DATA | 64 位 response data 保存并在 MMIO 与 NC 有效 Out 输出逐位一致 | planned | [C18](#case-18): PASS, [C40](#case-40): PASS |
| S-RESP-SAVE | M-RESP-ERR-COMB | 四种 error/nderr 组合保存并映射到 exceptionVec&#95;5/19 | planned | [C18](#case-18): PASS, [C40](#case-40): PASS |
| S-RESP-SAVE | M-RESP-DELAY | 握手后延迟若干周期到达的合法 response 仍被正确接受并保存 | planned | [C18](#case-18): PASS, [C40](#case-40): PASS |
| S-RESP-CANCEL | M-RESP-CANCEL-FLUSH | 取消挂起（needFlush/needFlushReg）时 response 到达同拍 flush 释放 io&#95;allocated=0 | planned | [C39](#case-39): PASS |
| S-RESP-CANCEL | M-RESP-CANCEL-NOOUT | 取消挂起 response 后不产生 wakeup/Out 且旧数据不报告 | planned | [C39](#case-39): PASS |
| S-RESP-CANCEL | M-RESP-CANCEL-CONTROL | 无取消 response 对照正常进入 wakeup，区分取消效果 | planned | [C39](#case-39): PASS |
| S-RESP-OOD | M-RESP-OOD | 重复/提前/无 sid 路由 response 及 response ready 路由的合法域外项 | out-of-domain: 协议要求握手后最多一次并由父级按 sid 路由；由 LoadQueueUncache/总线验证承接，不作合法通过证据 | — |

</details>

<details><summary>CK-REUSE-CYCLE · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-REUSE-CYCLE | M-REUSE-NORMAL | 正常消费释放后重用新事务不继承旧 sid/error/data/exception 且完整完成 | planned | [C19](#case-19): PASS, [C41](#case-41): PASS |
| S-REUSE-CYCLE | M-REUSE-CANCEL | 取消释放后重用新事务无旧取消/旧数据/旧异常残留 | planned | [C19](#case-19): PASS, [C41](#case-41): PASS |
| S-REUSE-CYCLE | M-REUSE-ALTERNATE | MMIO 与 NC 类型交替重用类型与输出路由独立正确 | planned | [C19](#case-19): PASS, [C41](#case-41): PASS |
| S-REUSE-CYCLE | M-REUSE-MULTI | 连续多轮不同 sid/error/data/robIdx/lqIdx/元信息逐轮完整比较并结清 | planned | [C19](#case-19): PASS, [C41](#case-41): PASS |
| S-REUSE-CYCLE | M-REUSE-SID-RESET | 重用后 io&#95;slaveId&#95;valid 从 0 重新开始，仅新合法绑定更新 sid | planned | [C19](#case-19): PASS, [C41](#case-41): PASS |

</details>

<details><summary>CK-WAKE-CANCEL · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WAKE-CANCEL | M-WAKE-CANCEL-CUR | 仅当前 needFlush 时 wakeup valid 不被直接屏蔽，同拍握手后该沿 flush 且无后续 Out | planned | [C42](#case-42): PASS |
| S-WAKE-CANCEL | M-WAKE-CANCEL-REG | 寄存 needFlushReg 屏蔽 wakeup valid 并转 flush 回空闲 | planned | [C42](#case-42): PASS |
| S-WAKE-CANCEL | M-WAKE-CANCEL-STICKY | redirect 撤回后粘滞取消仍阻止 wakeup/Out 并可重用 | planned | [C42](#case-42): PASS |

</details>

<details><summary>CK-WAKE-SELECT · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WAKE-SELECT | M-WAKE-MMIO | MMIO 仅 io&#95;mmioWakeup&#95;valid 有效且 bits 等于原 lqIdx | planned | [C20](#case-20): PASS, [C43](#case-43): PASS |
| S-WAKE-SELECT | M-WAKE-NC | NC 仅 io&#95;ncWakeup&#95;valid 有效且 bits 等于原 lqIdx | planned | [C20](#case-20): PASS, [C43](#case-43): PASS |
| S-WAKE-SELECT | M-WAKE-HOLD | 对应 ready=0 时 wakeup valid/bits 保持，非匹配 ready 无副作用 | planned | [C20](#case-20): PASS, [C43](#case-43): PASS |
| S-WAKE-SELECT | M-WAKE-ORDER | 匹配 ready 握手一次后才进入 s&#95;wait 并出现对应 Out（先 wakeup 后 Out） | planned | [C20](#case-20): PASS, [C43](#case-43): PASS |

</details>

### 验证范围与证据缺口

- 依据未确认的需求: FC-RESET, FC-RESET-EXC, FC-ALLOC, FC-ISSUE, FC-MMIOSEL, FC-REQ, FC-MASK, FC-ID, FC-RESP, FC-WAKE, FC-OUT, FC-EXCEPTION, FC-FLUSH, FC-AGE, FC-REUSE, FC-IDLE
- 范围排除项: S-RESET-EXC, S-ALLOC-OOD, S-REQ-ID-OOD, S-RESP-OOD, S-EXC-PARENT-OOD, static:S-RESET-EXC-1, static:S-AGE-CANCEL-1, static:S-AGE-ISSUE-1, static:S-PENDING-REG-1, static:S-ID-STATE-1, static:S-WAKE-CURRENT-FLUSH-1, static:S-OUT-CURRENT-FLUSH-1, static:S-RESP-STATE-1, static:S-EXC-MAP-1, static:S-PARENT-IDRESP-RESP-1
- 静态检查候选: id: S-RESET-EXC-1; source: UncacheEntry&#95;1/UncacheEntry&#95;1.sv; status: unconfirmed, id: S-AGE-CANCEL-1; source: UncacheEntry&#95;1/UncacheEntry&#95;1.sv; status: unconfirmed, id: S-AGE-ISSUE-1; source: UncacheEntry&#95;1/UncacheEntry&#95;1.sv; status: unconfirmed, id: S-PENDING-REG-1; source: UncacheEntry&#95;1/UncacheEntry&#95;1.sv; status: unconfirmed, id: S-ID-STATE-1; source: UncacheEntry&#95;1/UncacheEntry&#95;1.sv; status: out-of-domain, id: S-WAKE-CURRENT-FLUSH-1; source: UncacheEntry&#95;1/UncacheEntry&#95;1.sv; status: unconfirmed, id: S-OUT-CURRENT-FLUSH-1; source: UncacheEntry&#95;1/UncacheEntry&#95;1.sv; status: unconfirmed, id: S-RESP-STATE-1; source: UncacheEntry&#95;1/UncacheEntry&#95;1.sv; status: out-of-domain, id: S-EXC-MAP-1; source: UncacheEntry&#95;1/UncacheEntry&#95;1.sv; status: unconfirmed, id: S-PARENT-IDRESP-RESP-1; source: UncacheEntry&#95;1/LoadQueueUncache.scala; status: out-of-domain

Toffee 功能覆盖率：100.00%。覆盖检查达标：true。原生覆盖是否必需：true；审阅状态：complete。

| 原生指标 | 采集状态 | 命中 / 总数 | 零命中点 | 原始覆盖率 | 有效覆盖率 | 有依据排除 | 可选缺口 | 目标 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 行覆盖 | collected | 109 / 111 | 2 | 98.20% | 100.00% | 2 | 0 | 99% (met) |
| 分支覆盖 | collected | 23 / 24 | 1 | 95.83% | 100.00% | 1 | 0 | 99% (met) |
| 翻转覆盖 | collected | 2366 / 2366 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

覆盖率产物：[results/20261226T060707Z-451bf093/functional-coverage.json](../results/20261226T060707Z-451bf093/functional-coverage.json)；[results/20261226T060707Z-451bf093/coverage.html](../results/20261226T060707Z-451bf093/coverage.html)；[results/20261226T060707Z-451bf093/native/55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e/coverage.dat](../results/20261226T060707Z-451bf093/native/55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e/coverage.dat)

### 场景与用例追溯

每行对应一个计划合同。关联项是带场景标签且 call 阶段通过或失败的非自检用例，并不证明 DUT 已原生执行或检查了每个字段。原始用例结果不等于需求结论，同一用例可关联多个场景。

维护中的合同：[设计规格](spec/design/UncacheEntry_1.md)；[验证计划](spec/verification/UncacheEntry_1.md)；[人工审阅](reviews)。

| 场景 | 需求 / 依据 | 来源 | 范围 / 原因 | call 阶段用例 | 原始结果 |
|---|---|---|---|---|---|
| S-AGE-CANCEL | FC-AGE / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C8](#case-8), [C21](#case-21) | PASS: 2 |
| S-AGE-ISSUE | FC-AGE / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C9](#case-9), [C22](#case-22) | PASS: 2 |
| S-ALLOC-OOD | FC-ALLOC / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | out-of-domain / 合法分配前提要求父级 FreeList 过滤当前 redirect 且不在活动 owner 上写新请求；同拍内部 flush 与活动 owner 新 req 属非法覆盖/非零气泡分配，由上层 LoadQueueUncache 的分配与过滤验证承接，本 DUT 不承诺该协议。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-ALLOC-REQ | FC-ALLOC / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C10](#case-10), [C23](#case-23) | PASS: 2 |
| S-EXC-PARENT-OOD | FC-EXCEPTION / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | out-of-domain / 8 个保留输入异常位的合法来源、父级普通异常入队过滤、ROB 提交与异常汇聚由上层 LoadQueueUncache/ROB 负责；本层只做接口级异常元信息透传观察，不声称父级异常入队合法。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-EXCEPTION-PAYLOAD | FC-EXCEPTION / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C11](#case-11), [C24](#case-24) | PASS: 2 |
| S-FLUSH-EARLY | FC-FLUSH / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C25](#case-25) | PASS: 1 |
| S-FLUSH-RESP-STICKY | FC-FLUSH / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C26](#case-26) | PASS: 1 |
| S-FLUSH-WAKE-OUT | FC-FLUSH / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C27](#case-27) | PASS: 1 |
| S-ID-BIND | FC-ID / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C28](#case-28) | PASS: 1 |
| S-ID-REJECT | FC-ID / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C29](#case-29) | PASS: 1 |
| S-IDLE-STABLE | FC-IDLE / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C12](#case-12), [C30](#case-30) | PASS: 2 |
| S-ISSUE-MMIO | FC-ISSUE / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C13](#case-13), [C31](#case-31) | PASS: 2 |
| S-ISSUE-NC | FC-ISSUE / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C3](#case-3), [C14](#case-14) | PASS: 2 |
| S-MASK-HALF | FC-MASK / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C15](#case-15), [C32](#case-32) | PASS: 2 |
| S-MMIOSEL-LEVELS | FC-MMIOSEL / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C33](#case-33) | PASS: 1 |
| S-OUT-CANCEL | FC-OUT / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C34](#case-34) | PASS: 1 |
| S-OUT-DATA | FC-OUT / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C16](#case-16), [C35](#case-35) | PASS: 2 |
| S-REQ-CANCEL | FC-REQ / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C36](#case-36) | PASS: 1 |
| S-REQ-HOLD | FC-REQ / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C17](#case-17), [C37](#case-37) | PASS: 2 |
| S-REQ-ID-OOD | FC-REQ / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | out-of-domain / uncache.req.id/cmd/data 已被上游裁剪且本 top 无导出端口；cmd/id/data 由父级 LoadQueueUncache/总线协议保证，本层不能伪造端口或声明已验证。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-RESET-EXC | FC-RESET-EXC / open | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | deferred / FC-RESET-EXC 为 open；RTL 未将 io&#95;exception&#95;valid&#95;REG 与异常输出负载纳入 reset，且缺少独立复位合同确认复位后异常输出期望与最短脉宽；需操作者提供独立资料并重启盘点后再定义 expected 与比较。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-RESET-STAGES | FC-RESET / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C38](#case-38) | PASS: 1 |
| S-RESP-CANCEL | FC-RESP / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C39](#case-39) | PASS: 1 |
| S-RESP-OOD | FC-RESP / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | out-of-domain / response 仅在真实 uncache.req 握手后、当前等待回包时到达且最多一次，并按 sid 由父级路由到本 entry；重复响应、提前响应、无 sid 路由响应及 response ready/sid 路由不在本 top 端口内，属总线/父级合法域外，不能作为合法协议通过证据。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-RESP-SAVE | FC-RESP / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C18](#case-18), [C40](#case-40) | PASS: 2 |
| S-REUSE-CYCLE | FC-REUSE / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C19](#case-19), [C41](#case-41) | PASS: 2 |
| S-WAKE-CANCEL | FC-WAKE / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C42](#case-42) | PASS: 1 |
| S-WAKE-SELECT | FC-WAKE / inferred | [UncacheEntry&#95;1/UncacheEntry&#95;1.sv](../../UncacheEntry_1/UncacheEntry_1.sv) | active | [C20](#case-20), [C43](#case-43) | PASS: 2 |

### Bug 与逐例问题记录

失败用例数：0；本轮问题记录数：0。

### 逐例运行详情

按精确 nodeid 在 [cases.json](../results/20261226T060707Z-451bf093/cases.json) 中查看完整阶段字段、采集文本和截断计数。场景标签引用上方计划合同。本轮回执不证明实现状态、判据独立性、激励已接受或逐 UID 义务已完成。采集消息不会被解析为比较、完成状态或有效种子证据。波形链接也不证明波形已分析或文件仍可用。

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;interface.py::test&#95;api&#95;minimal&#95;transaction&#95;distinguishes&#95;lifecycle</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01484139496460557 | not recorded |
| call | passed | 0.021601065061986446 | not recorded |
| teardown | passed | 0.018083152128383517 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;interface.py::test&#95;api&#95;request&#95;validation&#95;unknown&#95;missing&#95;range</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02203746000304818 | not recorded |
| call | passed | 0.002282080939039588 | not recorded |
| teardown | passed | 0.01802600803785026 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;nc&#95;issue&#95;nowait</summary>

- 设施自检：false；角色：api；场景标签：S-ISSUE-NC
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-2.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-2.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01475541410036385 | not recorded |
| call | passed | 0.03580820909701288 | not recorded |
| teardown | passed | 0.018252942012622952 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;comparator&#95;positive&#95;and&#95;single&#95;error</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013882495928555727 | not recorded |
| call | passed | 0.0016037470195442438 | not recorded |
| teardown | passed | 0.016413889126852155 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;completion&#95;and&#95;bounded&#95;wait</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013984249904751778 | not recorded |
| call | passed | 0.008923585992306471 | not recorded |
| teardown | passed | 0.017408595886081457 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;nc&#95;transaction&#95;known&#95;good&#95;path</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-4; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01381957484409213 | not recorded |
| call | passed | 0.021580950124189258 | not recorded |
| teardown | passed | 0.017572063952684402 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;ports&#95;widths&#95;and&#95;domain&#95;controls</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-3; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014052578015252948 | not recorded |
| call | passed | 0.0015770138707011938 | not recorded |
| teardown | passed | 0.016667201882228255 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;age&#95;cancel</summary>

- 设施自检：false；角色：random；场景标签：S-AGE-CANCEL
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-10.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-10.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014635077910497785 | not recorded |
| call | passed | 0.13085267296992242 | not recorded |
| teardown | passed | 0.018236526986584067 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：158/158；采集时截断：false）：seed=792529 age&#95;cancel&#95;outcomes=&#91;&&#35;x27;cancel&&#35;x27;, &&#35;x27;survive&&#35;x27;, &&#35;x27;cancel&&#35;x27;, &&#35;x27;survive&&#35;x27;, &&#35;x27;cancel&&#35;x27;, &&#35;x27;survive&&#35;x27;, &&#35;x27;cancel&&#35;x27;, &&#35;x27;cancel&&#35;x27;, &&#35;x27;survive&&#35;x27;, &&#35;x27;cancel&&#35;x27;, &&#35;x27;survive&&#35;x27;, &&#35;x27;cancel&&#35;x27;&#93;<br>

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;age&#95;issue</summary>

- 设施自检：false；角色：random；场景标签：S-AGE-ISSUE
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-9.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-9.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014816648093983531 | not recorded |
| call | passed | 0.18178420304320753 | not recorded |
| teardown | passed | 0.018689522985368967 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：139/139；采集时截断：false）：seed=792529 age&#95;issue&#95;classes=&#91;&&#35;x27;allow&&#35;x27;, &&#35;x27;block&&#35;x27;, &&#35;x27;allow&&#35;x27;, &&#35;x27;allow&&#35;x27;, &&#35;x27;block&&#35;x27;, &&#35;x27;allow&&#35;x27;, &&#35;x27;block&&#35;x27;, &&#35;x27;allow&&#35;x27;, &&#35;x27;block&&#35;x27;, &&#35;x27;allow&&#35;x27;, &&#35;x27;allow&&#35;x27;, &&#35;x27;block&&#35;x27;&#93;<br>

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;alloc&#95;request&#95;fields</summary>

- 设施自检：false；角色：random；场景标签：S-ALLOC-REQ
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-11.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-11.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01460527116432786 | not recorded |
| call | passed | 0.13509938400238752 | not recorded |
| teardown | passed | 0.019021054031327367 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：35/35；采集时截断：false）：seed=792529 alloc&#95;random&#95;fields=10<br>

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;exception&#95;payload</summary>

- 设施自检：false；角色：random；场景标签：S-EXCEPTION-PAYLOAD
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-15.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-15.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01513669197447598 | not recorded |
| call | passed | 0.1375664819497615 | not recorded |
| teardown | passed | 0.26806453499011695 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：40/40；采集时截断：false）：seed=792529 exception&#95;payload&#95;random=10<br>

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;idle&#95;stable</summary>

- 设施自检：false；角色：random；场景标签：S-IDLE-STABLE
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-19.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-19.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014593460131436586 | not recorded |
| call | passed | 0.06099072308279574 | not recorded |
| teardown | passed | 0.02021860098466277 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：34/34；采集时截断：false）：seed=792529 idle&#95;stable&#95;random=ok<br>

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;issue&#95;mmio&#95;age</summary>

- 设施自检：false；角色：random；场景标签：S-ISSUE-MMIO
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-8.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-8.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014857655158266425 | not recorded |
| call | passed | 0.1793753569945693 | not recorded |
| teardown | passed | 0.018294780980795622 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：122/122；采集时截断：false）：seed=792529 issue&#95;mmio&#95;classes=&#91;&&#35;x27;allow&&#35;x27;, &&#35;x27;block&&#35;x27;, &&#35;x27;allow&&#35;x27;, &&#35;x27;allow&&#35;x27;, &&#35;x27;block&&#35;x27;, &&#35;x27;allow&&#35;x27;, &&#35;x27;block&&#35;x27;, &&#35;x27;allow&&#35;x27;, &&#35;x27;allow&&#35;x27;, &&#35;x27;allow&&#35;x27;&#93;<br>

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;issue&#95;nc&#95;pending</summary>

- 设施自检：false；角色：random；场景标签：S-ISSUE-NC
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-7.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-7.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015131141059100628 | not recorded |
| call | passed | 0.11123760812915862 | not recorded |
| teardown | passed | 0.018275514943525195 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：129/129；采集时截断：false）：seed=792529 issue&#95;nc&#95;relations=&#91;&&#35;x27;allowed&&#35;x27;, &&#35;x27;disallowed&&#35;x27;, &&#35;x27;allowed&&#35;x27;, &&#35;x27;allowed&&#35;x27;, &&#35;x27;disallowed&&#35;x27;, &&#35;x27;allowed&&#35;x27;, &&#35;x27;disallowed&&#35;x27;, &&#35;x27;allowed&&#35;x27;&#93;<br>

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;mask&#95;half</summary>

- 设施自检：false；角色：random；场景标签：S-MASK-HALF
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-12.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-12.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01488272799178958 | not recorded |
| call | passed | 0.17116474779322743 | not recorded |
| teardown | passed | 0.01851691398769617 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：32/32；采集时截断：false）：seed=792529 mask&#95;half&#95;random=10<br>

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;out&#95;data</summary>

- 设施自检：false；角色：random；场景标签：S-OUT-DATA
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-14.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-14.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015187397133558989 | not recorded |
| call | passed | 0.1400148922111839 | not recorded |
| teardown | passed | 0.01852228003554046 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：30/30；采集时截断：false）：seed=792529 out&#95;data&#95;random=8<br>

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;req&#95;hold</summary>

- 设施自检：false；角色：random；场景标签：S-REQ-HOLD
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-17.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-17.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01485012611374259 | not recorded |
| call | passed | 0.1706775480415672 | not recorded |
| teardown | passed | 0.018669534008949995 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：31/31；采集时截断：false）：seed=792529 req&#95;hold&#95;random=10<br>

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;resp&#95;save</summary>

- 设施自检：false；角色：random；场景标签：S-RESP-SAVE
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-13.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-13.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014805985148996115 | not recorded |
| call | passed | 0.12349443999119103 | not recorded |
| teardown | passed | 0.018421227112412453 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：31/31；采集时截断：false）：seed=792529 resp&#95;save&#95;random=8<br>

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;reuse&#95;cycle</summary>

- 设施自检：false；角色：random；场景标签：S-REUSE-CYCLE
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-16.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-16.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015508919954299927 | not recorded |
| call | passed | 0.10862416191957891 | not recorded |
| teardown | passed | 0.019760814029723406 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：106/106；采集时截断：false）：seed=792529 reuse&#95;rounds=&#91;&&#35;x27;normal&&#35;x27;, &&#35;x27;normal&&#35;x27;, &&#35;x27;cancel&&#35;x27;, &&#35;x27;normal&&#35;x27;, &&#35;x27;normal&&#35;x27;, &&#35;x27;cancel&&#35;x27;, &&#35;x27;normal&&#35;x27;, &&#35;x27;cancel&&#35;x27;&#93;<br>

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;wake&#95;select</summary>

- 设施自检：false；角色：random；场景标签：S-WAKE-SELECT
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-18.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-18.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014982807915657759 | not recorded |
| call | passed | 0.12967367004603148 | not recorded |
| teardown | passed | 0.018436457961797714 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：33/33；采集时截断：false）：seed=792529 wake&#95;select&#95;random=8<br>

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;age&#95;cancel</summary>

- 设施自检：false；角色：—；场景标签：S-AGE-CANCEL
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-39; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-39.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-39.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-39; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015353737864643335 | not recorded |
| call | passed | 0.10023564100265503 | not recorded |
| teardown | passed | 0.019995167152956128 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;age&#95;issue</summary>

- 设施自检：false；角色：—；场景标签：S-AGE-ISSUE
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-40; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-40.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-40.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-40; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015897462144494057 | not recorded |
| call | passed | 0.12552031292580068 | not recorded |
| teardown | passed | 0.01978712691925466 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;alloc&#95;req</summary>

- 设施自检：false；角色：—；场景标签：S-ALLOC-REQ
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-21.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-21.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.017875441117212176 | not recorded |
| call | passed | 0.03853726899251342 | not recorded |
| teardown | passed | 0.018744864966720343 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;exception&#95;payload</summary>

- 设施自检：false；角色：—；场景标签：S-EXCEPTION-PAYLOAD
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-35; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-35.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-35.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-35; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015254325000569224 | not recorded |
| call | passed | 0.22042332403361797 | not recorded |
| teardown | passed | 0.020825731102377176 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;flush&#95;early</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-EARLY
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-36; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-36.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-36.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-36; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015407004859298468 | not recorded |
| call | passed | 0.04660856002010405 | not recorded |
| teardown | passed | 0.018949520075693727 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;flush&#95;resp&#95;sticky</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-RESP-STICKY
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-37; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-37.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-37.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-37; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015461167087778449 | not recorded |
| call | passed | 0.03230394306592643 | not recorded |
| teardown | passed | 0.018933468032628298 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;flush&#95;wake&#95;out</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-WAKE-OUT
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-38; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-38.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-38.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-38; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01535425498150289 | not recorded |
| call | passed | 0.12127008801326156 | not recorded |
| teardown | passed | 0.01953422394581139 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;id&#95;bind</summary>

- 设施自检：false；角色：—；场景标签：S-ID-BIND
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-27.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-27.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01633984292857349 | not recorded |
| call | passed | 0.24014881788752973 | not recorded |
| teardown | passed | 0.019205926917493343 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;id&#95;reject</summary>

- 设施自检：false；角色：—；场景标签：S-ID-REJECT
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-28.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-28.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014946505893021822 | not recorded |
| call | passed | 0.4610103031154722 | not recorded |
| teardown | passed | 0.02750409208238125 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;idle&#95;stable</summary>

- 设施自检：false；角色：—；场景标签：S-IDLE-STABLE
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-42; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-42.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-42.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-42; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015296218916773796 | not recorded |
| call | passed | 0.06070743501186371 | not recorded |
| teardown | passed | 0.019274723017588258 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;issue&#95;mmio</summary>

- 设施自检：false；角色：—；场景标签：S-ISSUE-MMIO
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-22.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-22.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015101782977581024 | not recorded |
| call | passed | 0.1539661770220846 | not recorded |
| teardown | passed | 0.01972563099116087 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;mask&#95;half</summary>

- 设施自检：false；角色：—；场景标签：S-MASK-HALF
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-26.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-26.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015288992086425424 | not recorded |
| call | passed | 0.3661062989849597 | not recorded |
| teardown | passed | 0.019388315035030246 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;mmiosel&#95;levels</summary>

- 设施自检：false；角色：—；场景标签：S-MMIOSEL-LEVELS
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-23.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-23.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015095500973984599 | not recorded |
| call | passed | 0.036933904979377985 | not recorded |
| teardown | passed | 0.019491110928356647 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;out&#95;cancel</summary>

- 设施自检：false；角色：—；场景标签：S-OUT-CANCEL
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-34; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-34.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-34.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-34; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01492890389636159 | not recorded |
| call | passed | 0.08675302308984101 | not recorded |
| teardown | passed | 0.01999418786726892 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;out&#95;data</summary>

- 设施自检：false；角色：—；场景标签：S-OUT-DATA
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-33; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-33.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-33.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-33; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015615326119586825 | not recorded |
| call | passed | 0.15108477091416717 | not recorded |
| teardown | passed | 0.019689310109242797 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;req&#95;cancel</summary>

- 设施自检：false；角色：—；场景标签：S-REQ-CANCEL
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-25.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-25.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014845540979877114 | not recorded |
| call | passed | 0.035076004918664694 | not recorded |
| teardown | passed | 0.018888863967731595 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;req&#95;hold</summary>

- 设施自检：false；角色：—；场景标签：S-REQ-HOLD
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-24.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-24.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016573664965108037 | not recorded |
| call | passed | 0.10074941394850612 | not recorded |
| teardown | passed | 0.022088109981268644 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;reset&#95;stages</summary>

- 设施自检：false；角色：—；场景标签：S-RESET-STAGES
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-20.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-20.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.017838098108768463 | not recorded |
| call | passed | 0.36326562613248825 | not recorded |
| teardown | passed | 0.02321650111116469 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;resp&#95;cancel</summary>

- 设施自检：false；角色：—；场景标签：S-RESP-CANCEL
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-30.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-30.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015433551976457238 | not recorded |
| call | passed | 0.04327287990599871 | not recorded |
| teardown | passed | 0.01987680490128696 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;resp&#95;save</summary>

- 设施自检：false；角色：—；场景标签：S-RESP-SAVE
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-29.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-29.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016036673914641142 | not recorded |
| call | passed | 0.999694867990911 | not recorded |
| teardown | passed | 0.022657561814412475 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;reuse&#95;cycle</summary>

- 设施自检：false；角色：—；场景标签：S-REUSE-CYCLE
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-41; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-41.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-41.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-41; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015455159824341536 | not recorded |
| call | passed | 0.22924600401893258 | not recorded |
| teardown | passed | 0.02747127180919051 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;wake&#95;cancel</summary>

- 设施自检：false；角色：—；场景标签：S-WAKE-CANCEL
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-32.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-32.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015443719923496246 | not recorded |
| call | passed | 0.11252241698093712 | not recorded |
| teardown | passed | 0.019161416217684746 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;wake&#95;select</summary>

- 设施自检：false；角色：—；场景标签：S-WAKE-SELECT
- 声明的原生种子：792529；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
- 波形：[results/20261226T060707Z-451bf093/waveforms/main/dut-31.fst](../results/20261226T060707Z-451bf093/waveforms/main/dut-31.fst)；DUT：class: DUTUncacheEntry&#95;1; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-15@UncacheEntry&#95;1@toffee-ut@ut@UncacheEntry&#95;1&#95;continue/ut&#95;project/dut/UncacheEntry&#95;1/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015488077187910676 | not recorded |
| call | passed | 0.1667577710468322 | not recorded |
| teardown | passed | 0.2810411269310862 | not recorded |

</details>

### 运行来源与原始产物

- 记录的运行环境：python: /home/piyan/UCAgent-data-api/.venv/bin/python; toffee&#95;module: /home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.5.0; xcomm&#95;version: 2.1.0
- 记录的用例选择：keyword: ; markers: ; targets: tests
- 记录的退出码：0（不是硬件验收结论）
- 源码映射身份：files: 39; sha256: 6e538dbf6277c3d743de8ab626ca49d479dec3481c2a653adb52b8995663945b

回执和清单保留源码哈希与构建身份。请求种子或声明种子相同，不能证明不同版本的原生激励完全相同。

- [results/20261226T060707Z-451bf093/cases.json](../results/20261226T060707Z-451bf093/cases.json)
- [results/20261226T060707Z-451bf093/junit.xml](../results/20261226T060707Z-451bf093/junit.xml)
- [results/20261226T060707Z-451bf093/manifest.json](../results/20261226T060707Z-451bf093/manifest.json)
- [results/20261226T060707Z-451bf093/receipt.json](../results/20261226T060707Z-451bf093/receipt.json)
- [results/20261226T060707Z-451bf093/stderr.log](../results/20261226T060707Z-451bf093/stderr.log)
- [results/20261226T060707Z-451bf093/stdout.log](../results/20261226T060707Z-451bf093/stdout.log)

<!-- toffee-ut-summary:end -->
