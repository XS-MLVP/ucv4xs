
# AtomicsUnit 单元验证报告

<!-- toffee-ut-summary:start -->

## ToffeeUT 验证结果

**交付状态：FAIL**

- 本轮运行：[results/20261226T073149Z-f0b80a79](../results/20261226T073149Z-f0b80a79)
- 全量选择：true；请求种子：249614
- 工作区说明：[README.md](../../README.md)
- 机器摘要：[delivery-summary.json](delivery-summary.json)

用例按 pytest 精确节点 ID 统计。功能候选的筛选标签不证明已实现或已检查。退出码为 0、覆盖点命中或流程完成都不代表 DUT 硬件验收通过。

| 用例范围 | 总数 | 原始结果 |
|---|---:|---|
| 全部用例 | 68 | FAIL: 1; PASS: 67 |
| 功能候选 | 56 | FAIL: 1; PASS: 55 |
| 设施自检 | 12 | PASS: 12 |

### FG / FC / CK 验证进度

FG：7；FC：17；CK：17 （FAIL: 1; UNCERTAIN: 16）。

**已比较：95 / 95 个计划项（100.00%）** · FAIL: 1; PASS: 94。每个矩阵项只计一次，失败项仍计入。

| FG | FC | CK | 检查内容 | 已比较 / 计划 | 结果 | Toffee 覆盖 | 失败 CASE |
|---|---|---|---|---:|---|---|---|
| FG-ACCEPT | FC-ACCEPT-IN | CK-ACCEPT-IN | 与独立输入事务历史比对：握手仅在允许状态发生、pdest1/pdest2 与输入一致、第二 uop 不覆盖 uop、非允许状态 ready=0 且不产生额外接受；完成义务为每笔已接受事务最终恰好一次写回。 | 6 / 6 | UNCERTAIN | [AtomicsUnit.FG-ACCEPT / accept&#95;event](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-ACCEPT / accept&#95;latch&#95;scope](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-ACCEPT / accept&#95;op](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-ACCEPT / accept&#95;size](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-ACCEPT / accept&#95;op&#95;x&#95;size](../results/20261226T073149Z-f0b80a79/coverage.html) | — |
| FG-ACCEPT | FC-ACCEPT-STD | CK-ACCEPT-STD | 由独立输入操作数模型计算按尺寸广播后的 amo&#95;data/amo&#95;cmp，并与实测请求字段逐字节比较；检查非 LR 请求不早于 data&#95;valid 置位、LR 请求不依赖 std、无重复/错槽数据；完成义务为每笔事务按操作类型收到正确数量的 std 并完成写回。 | 8 / 8 | UNCERTAIN | [AtomicsUnit.FG-ACCEPT / std&#95;broadcast&#95;size](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-ACCEPT / std&#95;collection](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-ACCEPT / std&#95;gate&#95;timing](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-ACCEPT / std&#95;slot&#95;count](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-ACCEPT / std&#95;collection&#95;x&#95;broadcast&#95;size](../results/20261226T073149Z-f0b80a79/coverage.html) | — |
| FG-CACHE | FC-CACHE-REQ | CK-CACHE-REQ | 独立请求生成模型按 op/size/地址/操作数计算期望命令映射、块地址、字索引、掩码与按尺寸广播数据/比较值，逐字段比较；核对 LR 在 block&#95;lr=1 时不请求、非 LR 不早于 data&#95;valid、背压期间请求字段稳定；完成义务为每笔操作恰好一次请求握手并进入响应流程。 | 7 / 7 | UNCERTAIN | [AtomicsUnit.FG-CACHE / cache&#95;req&#95;backpressure](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;req&#95;cmd](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;req&#95;gate](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;req&#95;mask](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;req&#95;op&#95;family](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;req&#95;size](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;req&#95;word&#95;idx](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;req&#95;op&#95;size](../results/20261226T073149Z-f0b80a79/coverage.html) | — |
| FG-CACHE | FC-CACHE-RESP | CK-CACHE-RESP | 独立响应模型计算非 miss 后期望 resp&#95;data（按 paddr 移位与尺寸符号扩展，Q 128 位，SC 特例）与写回 pdest/data，比较实测 … (see cases.json) … lay 重发相同请求字段、miss&amp;&amp;!replay 不提前完成、每笔最终恰好一次 toRob/toIntRf；完成义务为所有响应分支有区分样本并结清在途请求。 | 5 / 5 | UNCERTAIN | [AtomicsUnit.FG-CACHE / cache&#95;resp&#95;branch](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;resp&#95;completion](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;resp&#95;data&#95;source](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;resp&#95;lane](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;resp&#95;op&#95;family](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;resp&#95;q&#95;high](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;resp&#95;sign](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;resp&#95;size](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;resp&#95;op&#95;size](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / cache&#95;resp&#95;size&#95;x&#95;lane](../results/20261226T073149Z-f0b80a79/coverage.html) | — |
| FG-CACHE | FC-LRSC | CK-LRSC | 独立模型按 block&#95;lr 预测 LR 请求时机，按尺寸计算 LR 写回值，按 RTL 推断比较 SC 写回低 64 位与 id&#91;0&#93; 关系并明确 success 不可直接观察；完成义务为 LR/SC 各完成恰好一次写回且 block&#95;lr=1 时无 LR 请求，success 语义列为待合同确认。 | 4 / 4 | UNCERTAIN | [AtomicsUnit.FG-CACHE / lrsc&#95;block&#95;lr](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / lrsc&#95;data&#95;path](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / lrsc&#95;op](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / lrsc&#95;size](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / lrsc&#95;op&#95;x&#95;data&#95;path](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-CACHE / lrsc&#95;op&#95;x&#95;size](../results/20261226T073149Z-f0b80a79/coverage.html) | — |
| FG-PM-EXC | FC-CACHE-EXC | CK-CACHE-EXC | 独立门控模型根据 cacheErrorEnable 与响应错误字段计算异常位，逐位比较；确认 cacheErrorEnable=0 全不置位、tl&#95;denied 只落访问错误、corrupt/error 非 denied 落 hardwareError；完成义务为每种响应组合完成一次写回且异常随 toRob 一致输出。 | 4 / 4 | UNCERTAIN | [AtomicsUnit.FG-PM-EXC / cache&#95;error&#95;enable](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / cache&#95;error&#95;exc&#95;bits](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / cache&#95;error&#95;op](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / cache&#95;error&#95;resp](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / cache&#95;error&#95;enable&#95;x&#95;resp&#95;x&#95;op](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / cache&#95;error&#95;exc&#95;bits&#95;x&#95;op](../results/20261226T073149Z-f0b80a79/coverage.html) | — |
| FG-PM-EXC | FC-PM-CLASS | CK-PM-CLASS | 独立分类模型按 PBMT/PMP/异常优先级计算 is&#95;mmio、各异常位与是否允许缓存请求，逐位/逐事件比较；重点核对 MMIO/NC 清除对齐位并报访问错误、异常路径不产生 dcache 请求、skipPm 路径直接完成；完成义务为每种组合恰好一次 toRob 且无额外请求。 | 9 / 9 | UNCERTAIN | [AtomicsUnit.FG-PM-EXC / pm&#95;exc&#95;cause](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / pm&#95;is&#95;mmio](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / pm&#95;pa&#95;fault](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / pm&#95;pa&#95;op](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / pm&#95;pbmt](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / pm&#95;pmp&#95;ld](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / pm&#95;pmp&#95;mmio](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / pm&#95;pmp&#95;st](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / pm&#95;route](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / pm&#95;trigger&#95;latch](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / pm&#95;pa&#95;fault&#95;x&#95;op](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / pm&#95;pbmt&#95;x&#95;is&#95;mmio](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / pm&#95;pbmt&#95;x&#95;mmio](../results/20261226T073149Z-f0b80a79/coverage.html) | — |
| FG-PM-EXC | FC-REDIRECT | CK-REDIRECT | 按 RTL 观察核对 exceptionInfo.valid 在 s&#95;finish 置位、redirect 下一拍清 0、bits 与异常信息一致；对取消边界仅记录当前 RTL 行为而不判定正确，因独立合同缺失保持 open；完成义务为已声明可观察部分有比较记录，取消语义列为待确认。 | 3 / 3 | FAIL | [AtomicsUnit.FG-PM-EXC / redirect&#95;event](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / redirect&#95;exception&#95;kind](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-PM-EXC / redirect&#95;exception&#95;kind&#95;x&#95;event](../results/20261226T073149Z-f0b80a79/coverage.html) | [BUG-001-CASE-002](bugs/open/BUG-001-CASE-002-%E5%85%A8%E9%87%8F%E5%A4%8D%E8%B7%91%E5%BC%82%E5%B8%B8%E5%86%99%E5%9B%9E%E5%90%8EexceptionInfo%E6%9C%89%E6%95%88%E6%9C%9F%E9%97%B4%E5%BC%82%E5%B8%B8%E4%BD%8D%E8%A2%AB%E6%B8%85%E9%9B%B6/report.md) |
| FG-RESET | FC-RESET | CK-RESET | 对照 RTL 复位行为核对释放后控制状态清空与空闲输出；在途复位取消与数据寄存器残留副作用因无独立合同保持 open，仅记录观察不作 PASS；完成义务为复位后控制状态观察有比较记录，并明确未证明的在途取消/初值范围。 | 5 / 5 | UNCERTAIN | [AtomicsUnit.FG-RESET / reset&#95;clean&#95;signal](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-RESET / reset&#95;cleared&#95;state](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-RESET / reset&#95;first&#95;txn](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-RESET / reset&#95;kind](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-RESET / reset&#95;kind&#95;x&#95;clean&#95;signal](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-RESET / reset&#95;kind&#95;x&#95;cleared&#95;state](../results/20261226T073149Z-f0b80a79/coverage.html) | — |
| FG-TLB | FC-SBUF-FLUSH | CK-SBUF-FLUSH | 独立时序模型断言 flush&#95;sbuffer.valid 仅在 !empty 且指定状态组合时为高、缓存请求不得早于 empty 被观察到、empty 延迟期间不得发出缓存请求且不得丢失 flush；完成义务为 empty 置位后事务进入缓存请求并最终写回。 | 5 / 5 | UNCERTAIN | [AtomicsUnit.FG-TLB / sbuf&#95;flush&#95;site&#95;mask](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TLB / sbuf&#95;op](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TLB / sbuf&#95;path](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TLB / sbuf&#95;path&#95;x&#95;op](../results/20261226T073149Z-f0b80a79/coverage.html) | — |
| FG-TLB | FC-TLB-REQ | CK-TLB-REQ | 与独立事务模型比较：请求 valid 在状态期间持续为高、cmd 按 LR 区分、vaddr/fullva/robIdx 与输入一致、首拍响应被忽略且不改变后续请求、miss 不推进状态；完成义务为最终非 miss 响应后仅进入一次后续 s&#95;pm/写回。 | 4 / 4 | UNCERTAIN | [AtomicsUnit.FG-TLB / dtlb&#95;req&#95;cmd](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TLB / dtlb&#95;req&#95;response&#95;filter](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TLB / dtlb&#95;req&#95;timing&#95;contract](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TLB / dtlb&#95;req&#95;cmd&#95;x&#95;filter](../results/20261226T073149Z-f0b80a79/coverage.html) | — |
| FG-TLB | FC-TLB-RESP | CK-TLB-RESP | 用独立地址/异常模型根据输入 vaddr 与响应 excp 字段计算对齐与页/访问异常位及 paddr 派生的请求地址，逐位比较；确认对齐异常仅置 load(4) 或 store(6) 对应一侧；完成义务为每笔非 miss 响应后异常与地址字段在写回前稳定且无额外事务。 | 7 / 7 | UNCERTAIN | [AtomicsUnit.FG-TLB / tlb&#95;align&#95;result](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TLB / tlb&#95;align&#95;size](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TLB / tlb&#95;excp&#95;field](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TLB / tlb&#95;excp&#95;op](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TLB / tlb&#95;excp&#95;route](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TLB / tlb&#95;exinfo&#95;vs&#95;nonleaf&#95;pte](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TLB / tlb&#95;resp&#95;derivation](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TLB / tlb&#95;align&#95;size&#95;x&#95;result](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TLB / tlb&#95;excp&#95;field&#95;x&#95;op](../results/20261226T073149Z-f0b80a79/coverage.html) | — |
| FG-TRIGGER | FC-TRIGGER-CFG | CK-TRIGGER-CFG | 独立配置状态模型按 addr 维护 4 组 tdata 与一拍延迟 tEnableVec，预测后续匹配；比较 trigger/breakPoint 是否只来自被写入且使能的配置，验证 tdata 写后生效与 tEnableVec 一拍延迟；完成义务为 4 组配置均可独立写入并影响匹配。 | 6 / 6 | UNCERTAIN | [AtomicsUnit.FG-TRIGGER / trigger&#95;cfg&#95;effect](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TRIGGER / trigger&#95;cfg&#95;group](../results/20261226T073149Z-f0b80a79/coverage.html) | — |
| FG-TRIGGER | FC-TRIGGER-MATCH | CK-TRIGGER-MATCH | 独立触发模型按当前输入配置与 fullva 计算命中、chain 门控与动作优先级，比较 trigger 值与 breakPoint 及 skipPm 是否跳过 … (see cases.json) … 与高位比较的 RTL 观察值，因缺少 Sdtrig 合同不作为独立正确性结论；完成义务为每个合法配置组合产生可区分的 trigger/异常结果且无缓存请求泄漏。 | 9 / 9 | UNCERTAIN | [AtomicsUnit.FG-TRIGGER / trigger&#95;action&#95;priority](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TRIGGER / trigger&#95;action&#95;result](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TRIGGER / trigger&#95;bp&#95;route](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TRIGGER / trigger&#95;cfg&#95;match&#95;type](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TRIGGER / trigger&#95;chain&#95;result](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TRIGGER / trigger&#95;cmp&#95;boundary](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TRIGGER / trigger&#95;hit&#95;branch](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TRIGGER / trigger&#95;mask&#95;condition](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TRIGGER / trigger&#95;match&#95;group](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TRIGGER / trigger&#95;op&#95;class](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TRIGGER / trigger&#95;cfg&#95;match&#95;type&#95;x&#95;boundary](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-TRIGGER / trigger&#95;op&#95;class&#95;x&#95;hit&#95;branch](../results/20261226T073149Z-f0b80a79/coverage.html) | — |
| FG-WB | FC-WB-FEEDBACK | CK-WB-FEEDBACK | 独立延迟模型预测 feedbackSlow.valid 为 io&#95;in.valid 延迟两拍且复位清 0，比较实测波形；记录 bits 不可观察的缺口，不把缺失位当作已验证；完成义务为所有输入 valid 模式的延迟关系均被比较且明确剩余观察缺口。 | 2 / 2 | UNCERTAIN | [AtomicsUnit.FG-WB / feedback&#95;latency](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-WB / feedback&#95;pattern](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-WB / feedback&#95;ready](../results/20261226T073149Z-f0b80a79/coverage.html) | — |
| FG-WB | FC-WB-INT | CK-WB-INT | 独立模型预测写回次数（普通/AMOCAS 非 Q 1 次，AMOCAS.Q 2 次）、每次 pdest 与 data（低 64/高 64 及符号扩展），逐拍比较 … (see cases.json) … 到场景记录 s&#95;finish2 持续 valid 的 RTL 行为并标待确认；完成义务为每个写回脉冲与预测一一对应且无额外 toIntRf/toFpRf 写回。 | 4 / 4 | UNCERTAIN | [AtomicsUnit.FG-WB / int&#95;wb&#95;contract&#95;mask](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-WB / int&#95;wb&#95;count](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-WB / int&#95;wb&#95;data&#95;source](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-WB / int&#95;wb&#95;extra&#95;idle](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-WB / int&#95;wb&#95;pdest](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-WB / int&#95;wb&#95;count&#95;x&#95;pdest](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-WB / int&#95;wb&#95;count&#95;x&#95;source](../results/20261226T073149Z-f0b80a79/coverage.html) | — |
| FG-WB | FC-WB-ROB | CK-WB-ROB | 独立写回序列模型按操作类型预测 toRob 脉冲次数（普通 1、AMOCAS 非 Q 2、AMOCAS.Q 4）、每拍字段与 robIdx 保持，比较实测序列；确认异常路径同样产生 toRob 且不产生缓存请求；完成义务为每笔已接受事务恰好完成其预测次数的 toRob 并在最后回到空闲可接受下一笔。 | 7 / 7 | UNCERTAIN | [AtomicsUnit.FG-WB / rob&#95;wb&#95;count](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-WB / rob&#95;wb&#95;fields&#95;mask](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-WB / rob&#95;wb&#95;idle](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-WB / rob&#95;wb&#95;is&#95;mmio](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-WB / rob&#95;wb&#95;path](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-WB / rob&#95;wb&#95;trigger](../results/20261226T073149Z-f0b80a79/coverage.html), [AtomicsUnit.FG-WB / rob&#95;wb&#95;count&#95;x&#95;path](../results/20261226T073149Z-f0b80a79/coverage.html) | — |

<details><summary>CK-ACCEPT-IN · PASS: 6</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ACCEPT-IN-IDLE | M-ACCEPT-IN-READY | 空闲 s&#95;invalid 下 io&#95;in.ready=1 且 io&#95;in.valid&amp;&amp;io&#95;in.ready 上升沿恰好接受一次 | planned | [C1](#case-1): PASS |
| S-ACCEPT-IN-IDLE | M-ACCEPT-IN-LATCH | 接受的 robIdx/src&#95;0/pdest 在后续 dtlb 请求、toRob、toIntRf 中逐笔一致 | planned | [C1](#case-1): PASS |
| S-ACCEPT-IN-BUSY | M-ACCEPT-IN-BUSY-REJECT | 非 AMOCAS.Q 活跃状态 io&#95;in.ready=0，不产生第二次接受且不覆盖在途 uop | planned | [C2](#case-2): PASS |
| S-ACCEPT-IN-BUSY | M-ACCEPT-IN-BUSY-NEXT | 等待中的新 sta 仅在回到 s&#95;invalid 后按握手接受一次并完成 | planned | [C2](#case-2): PASS |
| S-ACCEPT-IN-Q | M-ACCEPT-IN-Q-WINDOW | AMOCAS.Q 活跃且 pdest1/pdest2 未收齐时 io&#95;in.ready=1，收齐后 ready 关闭 | planned | [C3](#case-3): PASS |
| S-ACCEPT-IN-Q | M-ACCEPT-IN-Q-LATCH | 第二条 sta 的 pdest2 锁存、首条 sta 的 robIdx/src&#95;0/操作类型不被覆盖且二次 toIntRf pdest 对应 | planned | [C3](#case-3): PASS |
| S-ACCEPT-IN-ILLEGAL | M-ACCEPT-IN-ILLEGAL-OOD | 非法 sta uopIdx 或未支持操作/尺寸的输入行为 | out-of-domain: 非法 sta 编码/未支持尺寸不属于本层合法功能域；生成 RTL 未保留断言（OBS-ASSERTS），不能作为正常功能证据 | — |

</details>

<details><summary>CK-ACCEPT-STD · PASS: 8</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ACCEPT-STD-NONCAS | M-STD-NONCAS-SLOT | 普通 AMO/LR/SC 单个 std(uopIdx=0) 写入正确槽并按尺寸广播到 amo&#95;data/amo&#95;cmp | planned | [C4](#case-4): PASS, [C56](#case-56): PASS |
| S-ACCEPT-STD-NONCAS | M-STD-NONCAS-WAIT | 非 LR 事务在所需 std 未收齐且 data&#95;valid 未置位前不发起 dcache 请求 | planned | [C4](#case-4): PASS, [C56](#case-56): PASS |
| S-ACCEPT-STD-NONCAS | M-STD-LR-NOWAIT | LR 事务不等待 std，可在 std 未到达前发起 dcache 请求 | planned | [C4](#case-4): PASS, [C56](#case-56): PASS |
| S-ACCEPT-STD-CAS-D | M-STD-CASD-SLOT | AMOCAS.B/H/W/D 的 uopIdx0/1 两 std 分别进入 rd/rs2 槽并映射为 amo&#95;cmp/amo&#95;data | planned | [C9](#case-9): PASS |
| S-ACCEPT-STD-CAS-D | M-STD-CASD-COUNT | 同拍双路与分拍到达均按有效路数累加至阈值 2 后置 data&#95;valid 并发起请求 | planned | [C9](#case-9): PASS |
| S-ACCEPT-STD-CAS-Q | M-STD-CASQ-SLOT | AMOCAS.Q 四个 std 槽 rd&#95;l/rs2&#95;l/rd&#95;h/rs2&#95;h 组成正确的 128 位 amo&#95;cmp/amo&#95;data | planned | [C10](#case-10): PASS |
| S-ACCEPT-STD-CAS-Q | M-STD-CASQ-COUNT | AMOCAS.Q 未满 4 个 std 前不请求，满后置 data&#95;valid 并发起请求 | planned | [C10](#case-10): PASS |
| S-ACCEPT-STD-ILLEGAL | M-STD-ILLEGAL-OOD | 重复/同拍同 uopIdx/超量/data&#95;valid 后 std 的输入行为 | out-of-domain: 重复、同拍同 uopIdx、超量或 data&#95;valid 后 std 属非法输入；生成 RTL 无断言（OBS-ASSERTS） | — |
| S-ACCEPT-STD-CAS-Q | M-NATIVE-CASQ-LANE1 | AMOCAS.Q 的 rd&#95;h 经 storeDataIn&#95;1 uopIdx=2 写入并进入 amo&#95;cmp 高 64 位；pdest2&#91;0&#93;=1/0 两值下请求字段、四次 toRob 与两次 toIntRf 的拍号/数据与独立模型一致 | planned | [C53](#case-53): PASS |

</details>

<details><summary>CK-CACHE-REQ · PASS: 7</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-CACHE-REQ-OP | M-CACHE-REQ-CMD | opcode/size 到 cmd 的映射（LR/SC/各 AMO 与 CASB/H/W/D/Q） | planned | [C7](#case-7): PASS, [C43](#case-43): PASS, [C57](#case-57): PASS |
| S-CACHE-REQ-OP | M-CACHE-REQ-ADDR | vaddr/addr 块对齐与 word&#95;idx 来自输入/翻译地址 | planned | [C7](#case-7): PASS, [C57](#case-57): PASS |
| S-CACHE-REQ-OP | M-CACHE-REQ-DATA | amo&#95;data/amo&#95;cmp 按尺寸广播输入操作数，Q 为 128 位拼接 | planned | [C7](#case-7): PASS, [C57](#case-57): PASS |
| S-CACHE-REQ-OP | M-CACHE-REQ-MASK | amo&#95;mask 按尺寸与 paddr&#91;2:0&#93; 位移（B/H/W）及 D/Q 常量正确 | planned | [C7](#case-7): PASS, [C57](#case-57): PASS |
| S-CACHE-REQ-OP | M-CACHE-REQ-BP | req.ready=0 背压多拍期间 valid 与全部 bits 稳定且握手后不重复请求 | planned | [C7](#case-7): PASS, [C42](#case-42): PASS, [C57](#case-57): PASS |
| S-CACHE-REQ-GATE | M-CACHE-REQ-LR-GATE | LR 请求受 !block&#95;lr 门控：block&#95;lr=1 期间无请求、撤销后发起 | planned | [C6](#case-6): PASS |
| S-CACHE-REQ-GATE | M-CACHE-REQ-DV-GATE | 非 LR 请求在 data&#95;valid 置位后发起且不在 std 凑齐前发起 | planned | [C6](#case-6): PASS |
| S-CACHE-REQ-CONST | M-CACHE-REQ-CONST-GAP | dcache 请求 miss/replace/probe/local&#95;evict/source 等常量字段 | gap: dcache 请求常量字段未导出（OBS-DCACHE-REQ-FIELDS），缺 AtomicWordIO/dcache 消费者合同 | — |

</details>

<details><summary>CK-CACHE-RESP · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-CACHE-RESP-MISS | M-CACHE-RESP-REPLAY | miss&amp;&amp;replay 后重新发起与首次相同字段的请求 | planned | [C17](#case-17): PASS, [C44](#case-44): PASS, [C59](#case-59): PASS |
| S-CACHE-RESP-MISS | M-CACHE-RESP-WAIT | miss&amp;&amp;!replay 保持等待且不提前写回，直到非 miss 响应 | planned | [C17](#case-17): PASS, [C59](#case-59): PASS |
| S-CACHE-RESP-DATA | M-CACHE-RESP-SHIFT | 非 SC 返回数据按 paddr&#91;2:0&#93;&#42;8 右移选择对应字节 | planned | [C8](#case-8): PASS, [C58](#case-58): PASS |
| S-CACHE-RESP-DATA | M-CACHE-RESP-SEXT | B/H/W/D 符号扩展、Q 128 位完整、SC 取完整响应低 64 位 | planned | [C8](#case-8): PASS, [C58](#case-58): PASS |
| S-CACHE-RESP-DATA | M-CACHE-RESP-FINISH | 非 miss 响应后经 latch 产生一次 toRob 与一次 toIntRf，无额外/提前写回 | planned | [C8](#case-8): PASS, [C45](#case-45): PASS, [C58](#case-58): PASS |

</details>

<details><summary>CK-LRSC · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-LRSC-BASE | M-LRSC-LR-CMD | LR 请求 cmd=M&#95;XLR 且仅在 block&#95;lr=0 时发起 | planned | [C18](#case-18): PASS, [C60](#case-60): PASS |
| S-LRSC-BASE | M-LRSC-SC-REQ | SC 请求 cmd=M&#95;XSC 且在 data&#95;valid 后发起 | planned | [C18](#case-18): PASS, [C46](#case-46): PASS, [C60](#case-60): PASS |
| S-LRSC-BASE | M-LRSC-LR-DATA | LR 写回数据按尺寸移位并符号扩展且 pdest 正确 | planned | [C18](#case-18): PASS, [C60](#case-60): PASS |
| S-LRSC-BASE | M-LRSC-SC-DATA | SC 写回数据为 dcache&#95;resp&#95;data 低 64 位且每笔仅一次写回 | planned | [C18](#case-18): PASS, [C60](#case-60): PASS |
| S-LRSC-SUCCESS | M-LRSC-SUCCESS-GAP | SC success(id&#91;0&#93;) 与 rd 成功值来源 | gap: SC success(id&#91;0&#93;) 无顶层端口且缺 dcache/ISA 成功语义合同（OBS-SC-SUCCESS） | — |
| S-LRSC-DIFFTEST | M-LRSC-DIFFTEST-OOD | Difftest LrScEvent 外部回调与 success 传递 | out-of-domain: Difftest LR/SC DPI 仅非综合且定义 DIFFTEST 时生效；本构建未启用，系统级回调出域 | — |

</details>

<details><summary>CK-CACHE-EXC · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-CACHE-EXC | M-CACHE-EXC-OFF | cacheErrorEnable=0 时任意 error/tl&#95;error 组合不置异常位 5/7/19 | planned | [C5](#case-5): PASS |
| S-CACHE-EXC | M-CACHE-EXC-DENIED | cacheErrorEnable=1 且 tl&#95;denied 时 LR 置 5、非 LR 置 7 | planned | [C5](#case-5): PASS |
| S-CACHE-EXC | M-CACHE-EXC-CORRUPT | cacheErrorEnable=1 且 (error&#124;&#124;tl&#95;corrupt) 且 !tl&#95;denied 时置 hardwareError(19) | planned | [C5](#case-5): PASS |
| S-CACHE-EXC | M-CACHE-EXC-DENIED-PRIO | tl&#95;denied 与 error/tl&#95;corrupt 并存时不置 19 且仍按 LR/非 LR 置 5/7 | planned | [C5](#case-5): PASS |

</details>

<details><summary>CK-PM-CLASS · PASS: 9</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-PM-MMIO | M-PM-MMIO-FLAG | is&#95;mmio 在 pbmt=IO 或 (PMA&amp;&amp;pmp.mmio) 时为 1，其他组合为 0 | planned | [C12](#case-12): PASS |
| S-PM-MMIO | M-PM-PA-SKIP | pmp.mmio/ld/st 或 pbmt IO/NC 时跳过缓存请求并直接异常完成 | planned | [C12](#case-12): PASS |
| S-PM-MMIO | M-PM-NORMAL | 无 PA 异常且无页/对齐/断点时正常进入缓存请求并完成 | planned | [C12](#case-12): PASS |
| S-PM-AFATTR | M-PM-AFATTR-LR | LR 事务下 pmp.ld 或 MMIO/NC 置 loadAccessFault(5) | planned | [C11](#case-11): PASS |
| S-PM-AFATTR | M-PM-AFATTR-ST | 非 LR 事务下 pmp.ld/MMIO/NC 或任意 pmp.st 置 storeAccessFault(7) | planned | [C11](#case-11): PASS |
| S-PM-AFATTR | M-PM-AFATTR-SIDE | 单一 PA 输入仅按规则影响对应异常位，不误置另一侧 | planned | [C11](#case-11): PASS |
| S-PM-PRIORITY | M-PM-PRIORITY-SKIP | TLB 异常、对齐异常或触发断点均跳过缓存请求并恰好一次完成 | planned | [C13](#case-13): PASS |
| S-PM-PRIORITY | M-PM-PRIORITY-LATCH | s&#95;pm 锁存 trigger=triggerAction 与 exceptionVec.breakPoint=triggerBreakpoint | planned | [C13](#case-13): PASS |
| S-PM-PRIORITY | M-PM-PRIORITY-FINISH | 异常/跳过路径下一拍进入 s&#95;finish 并置 out&#95;valid 与 atom&#95;override&#95;xtval | planned | [C13](#case-13): PASS |
| S-PM-MISALIGN-MMIO | M-PM-MISALIGN-MMIO-GAP | 未对齐与 MMIO/NC 访问错误并存时最终异常位的优先级 | gap: 缺少独立异常优先级合同；FC 文本与 RTL skipPm/!skipPm 路径对未对齐+MMIO/NC 是否清除对齐位不一致 | — |

</details>

<details><summary>CK-REDIRECT · FAIL: 1; PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-REDIRECT-EXINFO | M-REDIRECT-SET | 异常路径使 exceptionInfo.valid 置 1 并保持到 redirect | planned | [C14](#case-14): PASS |
| S-REDIRECT-EXINFO | M-REDIRECT-CLEAR | io&#95;redirect.valid 后下一拍 exceptionInfo.valid 清 0 | planned | [C14](#case-14): PASS, [C47](#case-47): PASS |
| S-REDIRECT-EXINFO | M-REDIRECT-BITS | exceptionInfo 的 robIdx/vaddr/gpaddr/isForVSnonLeafPTE/异常向量与异常来源一致 | planned | [C14](#case-14): FAIL |
| S-REDIRECT-CANCEL | M-REDIRECT-CANCEL-GAP | redirect 对在途事务写回与请求的取消边界 | gap: FC-REDIRECT basis=open；RTL 只清 atom&#95;override&#95;xtval，不定义在途取消与写回抑制范围 | — |

</details>

<details><summary>CK-RESET · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RESET-IDLE | M-RESET-IDLE-OUT | 复位期间/释放后空闲输出 io&#95;in.ready=1 且各请求/写回/exceptionInfo/feedbackSlow valid=0 | planned | [C16](#case-16): PASS |
| S-RESET-IDLE | M-RESET-FIRST-TXN | 释放后首个合法事务可被接受并恰好一次写回 | planned | [C16](#case-16): PASS |
| S-RESET-CLEAR | M-RESET-XTVAL-CLEAR | 复位清除 atom&#95;override&#95;xtval 使 exceptionInfo.valid 回到 0 | planned | [C15](#case-15): PASS |
| S-RESET-CLEAR | M-RESET-TRIGGER-CLEAR | 复位清除 tEnableVec/canFire/trigger，后续新事务无残留触发命中且 trigger=0xF | planned | [C15](#case-15): PASS |
| S-RESET-CLEAR | M-RESET-NO-STALE-EXC | 复位后新事务不继承旧异常位与反馈状态，事务正常完成一次写回 | planned | [C15](#case-15): PASS |
| S-RESET-INFLIGHT | M-RESET-INFLIGHT-GAP | 在途事务复位取消副作用与数据寄存器残留（含 tdata 初值） | gap: FC-RESET basis=open；在途复位取消与数据寄存器/tdata 初值缺独立复位/CSR/ROB 合同（OBS-RESET-DATA） | — |

</details>

<details><summary>CK-SBUF-FLUSH · PASS: 5</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-SBUF-EMPTY | M-SBUF-EMPTY-NOFLUSH | empty=1 时 flush&#95;sbuffer.valid=0 且 s&#95;pm 后下一拍直接进入缓存请求 | planned | [C19](#case-19): PASS |
| S-SBUF-EMPTY | M-SBUF-EMPTY-COMPLETE | empty=1 事务直接发起一次缓存请求并恰好一次写回 | planned | [C19](#case-19): PASS |
| S-SBUF-WAIT | M-SBUF-FLUSH-VALID | flush&#95;sbuffer.valid 仅在状态属于 tlb/pm/wait 且 empty=0 时为高 | planned | [C20](#case-20): PASS, [C48](#case-48): PASS |
| S-SBUF-WAIT | M-SBUF-WAIT-GATE | empty=0 等待期间不发起缓存请求，empty=1 被采样后下一拍进入请求 | planned | [C20](#case-20): PASS |
| S-SBUF-WAIT | M-SBUF-WAIT-DONE | empty 延迟后事务恰好一次请求握手与一次写回完成且无丢失 flush | planned | [C20](#case-20): PASS |
| S-SBUF-CMO | M-SBUF-CMO-GAP | flush&#95;sbuffer.isCmo 恒为 false | gap: io&#95;flush&#95;sbuffer.isCmo 恒 false 无导出端口，无法从实际端口观察（design 7.1） | — |

</details>

<details><summary>CK-TLB-REQ · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-TLB-REQ-FIELDS | M-TLB-REQ-FIELDS | dtlb.req 的 vaddr/fullva/cmd(LR=atom&#95;read 其他=atom&#95;write)/debug&#95;robIdx 与输入事务逐字段一致 | planned | [C22](#case-22): PASS, [C61](#case-61): PASS |
| S-TLB-REQ-FIELDS | M-TLB-REQ-STATE | dtlb.req.valid 在接受 sta 后下一拍拉高并仅在请求状态为高，非请求状态为 0 | planned | [C22](#case-22): PASS, [C61](#case-61): PASS |
| S-TLB-REQ-FILTER | M-TLB-REQ-FIRST | 请求状态首拍 dtlb.resp 被忽略，不决定 paddr/fullva/异常且不推进 | planned | [C23](#case-23): PASS, [C49](#case-49): PASS |
| S-TLB-REQ-FILTER | M-TLB-REQ-MISS | miss 响应不推进状态且 req.valid 保持，最终仅非 miss 响应触发一次后续完成 | planned | [C23](#case-23): PASS, [C49](#case-49): PASS |
| S-TLB-REQ-DEBUG | M-TLB-REQ-DEBUG-GAP | dtlb.req.debug.pc 与完整调试信息 | gap: io&#95;dtlb&#95;req.debug.pc 未导出（OBS-DTLB-DEBUG），缺 dtlb 调试接口合同/接线证据 | — |

</details>

<details><summary>CK-TLB-RESP · PASS: 7</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-TLB-RESP-ALIGN | M-TLB-RESP-ALIGN-LR | 未对齐 LR 事务仅置 loadAddrMisaligned(4) 且不发起缓存请求 | planned | [C24](#case-24): PASS |
| S-TLB-RESP-ALIGN | M-TLB-RESP-ALIGN-ST | 未对齐非 LR 事务仅置 storeAddrMisaligned(6) 且不发起缓存请求 | planned | [C24](#case-24): PASS |
| S-TLB-RESP-ALIGN | M-TLB-RESP-ALIGN-OK | 各尺寸对齐地址不置对齐异常并继续正常流程 | planned | [C24](#case-24): PASS |
| S-TLB-RESP-PF | M-TLB-RESP-PF-MAP | excp&#95;0 的 pf/af/gpf 各 ld/st 字段映射到 13/15/5/7/21/23 且全 0 时为 0 | planned | [C26](#case-26): PASS, [C62](#case-62): PASS |
| S-TLB-RESP-PF | M-TLB-RESP-PF-DONE | TLB 页/访问/guest 异常直接完成且无 dcache 请求，exceptionInfo 与 toRob 异常一致 | planned | [C26](#case-26): PASS, [C62](#case-62): PASS |
| S-TLB-RESP-FIELDS | M-TLB-RESP-ADDR | 锁存 paddr 派生的 req.addr/word&#95;idx 与 fullva 派生的 req.vaddr 一致 | planned | [C25](#case-25): PASS |
| S-TLB-RESP-FIELDS | M-TLB-RESP-EXINFO | exceptionInfo 的 robIdx/vaddr/gpaddr/isForVSnonLeafPTE 与响应字段一致 | planned | [C25](#case-25): PASS |
| S-TLB-RESP-EXCVEC | M-TLB-RESP-EXCVEC-GAP | 未导出异常稀疏位按 0 处理的完整性 | gap: 未导出异常稀疏位及其消费者语义缺独立合同（OBS-EXCVEC） | — |

</details>

<details><summary>CK-TRIGGER-CFG · PASS: 6</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-TRIGGER-CFG-WRITE | M-TRIGGER-CFG-WRITE-GRP | tUpdate 按 addr&#91;1:0&#93; 写入对应触发组且不覆盖其他组 | planned | [C28](#case-28): PASS |
| S-TRIGGER-CFG-WRITE | M-TRIGGER-CFG-ISO | 仅修改一组配置时只有该组匹配结果变化（各组独立生效） | planned | [C28](#case-28): PASS |
| S-TRIGGER-CFG-DELAY | M-TRIGGER-CFG-WRITE-EFFECT | tUpdate.valid 写拍后下一拍起按新配置匹配，写拍不改变当拍匹配 | planned | [C27](#case-27): PASS |
| S-TRIGGER-CFG-DELAY | M-TRIGGER-CFG-ENABLE-DLY | tEnableVec 输入变化一拍后才影响命中，变化当拍仍按旧值 | planned | [C27](#case-27): PASS |
| S-TRIGGER-CFG-TDATA | M-TRIGGER-CFG-TDATA-OOD | tdata 复位初值与未配置匹配 | out-of-domain: tdata 不随异步复位初始化，初值与先写后用由 CSR/上层保证（design 7.1/FC-TRIGGER-CFG） | — |
| S-TRIGGER-CFG-WRITE | M-NATIVE-TRIGGER-CFG-TOGGLE | 四组触发配置 tdata2/action/select/chain/store/load 全 1 与全 0 合法写入后，ADD 事务无额外断点，请求/写回字段与单次完成与独立模型一致；覆盖配置位翻转的合法激励 | planned | [C55](#case-55): PASS |
| S-TRIGGER-CFG-WRITE | M-NATIVE-HARTID-TOGGLE | hartId 输入位全 1/全 0 翻转不改变触发配置与 ADD 事务的请求/写回/单次完成（独立模型逐字段一致） | planned | [C54](#case-54): PASS |

</details>

<details><summary>CK-TRIGGER-MATCH · PASS: 9</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-TRIGGER-MATCH-CMP | M-TRIGGER-MATCH-MT0 | matchType=0 的 50 位相等比较在等于/不等边界命中正确 | planned | [C30](#case-30): PASS, [C63](#case-63): PASS |
| S-TRIGGER-MATCH-CMP | M-TRIGGER-MATCH-MT2 | matchType=2 的大于等于比较在小于/等于/大于边界命中正确 | planned | [C30](#case-30): PASS, [C63](#case-63): PASS |
| S-TRIGGER-MATCH-CMP | M-TRIGGER-MATCH-MT3 | matchType=3 的小于比较在小于/等于/大于边界命中正确 | planned | [C30](#case-30): PASS, [C63](#case-63): PASS |
| S-TRIGGER-MATCH-CMP | M-TRIGGER-MATCH-LDST | store/load 分支按 isNotLr/isNotSc 与 store/load 使能门控 | planned | [C30](#case-30): PASS, [C50](#case-50): PASS, [C63](#case-63): PASS |
| S-TRIGGER-MATCH-CMP | M-TRIGGER-MATCH-MASK | select=1、debugMode=1 或 tEnableVec=0 时屏蔽命中 | planned | [C30](#case-30): PASS, [C63](#case-63): PASS |
| S-TRIGGER-MATCH-ACT | M-TRIGGER-MATCH-ACTION | action 优先级：action==1 -&gt; 0x1，否则 action==0 且 triggerCanRaiseBpExp -&gt; 0xA，否则 0xF | planned | [C29](#case-29): PASS |
| S-TRIGGER-MATCH-ACT | M-TRIGGER-MATCH-CHAIN | chain 按组顺序门控并延迟一拍形成 canFire | planned | [C29](#case-29): PASS |
| S-TRIGGER-MATCH-ACT | M-TRIGGER-MATCH-BP | 断点动作在 s&#95;pm 锁存 trigger/breakPoint(3) 并 skipPm 跳过缓存请求 | planned | [C29](#case-29): PASS |
| S-TRIGGER-MATCH-ACT | M-TRIGGER-MATCH-NOHIT | 无命中时 trigger=0xF、无 breakPoint 且正常进入缓存请求 | planned | [C29](#case-29): PASS |
| S-TRIGGER-MATCH-UNSPEC | M-TRIGGER-MATCH-MT1-GAP | matchType=1 的触发匹配语义 | gap: matchType=1 在生成 RTL 恒不匹配，缺 SdtrigExt/TriggerCmp 合同（OBS-TRIGGER） | — |
| S-TRIGGER-MATCH-UNSPEC | M-TRIGGER-MATCH-HIGH-GAP | tdata2/fullva 高 14 位比较与 action 扩展编码 | gap: 仅比较 &#91;49:0&#93; 且 action 仅 0/1 分支，缺 Sdtrig/CSR 合同（OBS-TRIGGER） | — |

</details>

<details><summary>CK-WB-FEEDBACK · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WB-FEEDBACK-VALID | M-WB-FEEDBACK-DELAY | feedbackSlow.valid 等于 io&#95;in.valid 延时两拍且与 ready/fire 无关 | planned | [C21](#case-21): PASS, [C64](#case-64): PASS |
| S-WB-FEEDBACK-VALID | M-WB-FEEDBACK-RESET | 复位清空 feedbackSlow 两级流水，复位释放后按延迟模型重建 | planned | [C21](#case-21): PASS, [C64](#case-64): PASS |
| S-WB-FEEDBACK-BITS | M-WB-FEEDBACK-BITS-GAP | feedbackSlow 的 hit/robIdx/sqIdx/lqIdx 身份与命中信息 | gap: feedbackSlow 的 hit/robIdx/sqIdx/lqIdx 未导出（OBS-FEEDBACK） | — |

</details>

<details><summary>CK-WB-INT · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WB-INT-BASE | M-WB-INT-COUNT | 普通与 AMOCAS 非 Q 恰好 1 次 toIntRf，AMOCAS.Q 恰好 2 次 | planned | [C31](#case-31): PASS |
| S-WB-INT-BASE | M-WB-INT-FIELDS | 每次 toIntRf 的 pdest 与 data（低64/高64及尺寸处理）逐笔一致 | planned | [C31](#case-31): PASS, [C51](#case-51): PASS |
| S-WB-INT-BASE | M-WB-INT-TIMING | toIntRf.valid 仅在 s&#95;finish/s&#95;finish2 为高，s&#95;extra&#95;wb 与空闲不产生多余写回 | planned | [C31](#case-31): PASS, [C51](#case-51): PASS |
| S-WB-INT-BASE | M-WB-INT-HALF | AMOCAS.Q 两拍数据分别取 resp&#95;data 低 64 位与高 64 位且 pdest1/pdest2 对应 | planned | [C31](#case-31): PASS |
| S-WB-INT-FP | M-WB-INT-FP-GAP | toFpRf 永不写回 | gap: io&#95;out&#95;toFpRf 无 valid 端口（design 7.1），无法从实际端口确认永不写回 | — |
| S-WB-INT-LATE | M-WB-INT-LATE-GAP | AMOCAS.Q 第二 sta 迟到时 s&#95;finish2 保持 toIntRf.valid 的行为 | gap: AMOCAS.Q 第二 sta 迟到属合法前提边界，s&#95;finish2 行为仅作 RTL 观察，缺合同 | — |

</details>

<details><summary>CK-WB-ROB · PASS: 7</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WB-ROB-NORMAL | M-WB-ROB-NORMAL-COUNT | 普通非 AMOCAS 操作 toRob 脉冲恰好 1 次 | planned | [C32](#case-32): PASS, [C52](#case-52): PASS |
| S-WB-ROB-NORMAL | M-WB-ROB-NORMAL-FIELDS | toRob 每拍 robIdx/异常稀疏位/trigger/isMMIO 与事务模型一致 | planned | [C32](#case-32): PASS, [C52](#case-52): PASS |
| S-WB-ROB-NORMAL | M-WB-ROB-EXC-PATH | 异常路径同样恰好 1 次 toRob 且不产生缓存请求 | planned | [C32](#case-32): PASS |
| S-WB-ROB-NORMAL | M-WB-ROB-NEXT | toRob 完成后回 s&#95;invalid 可接受下一笔且无残留 out&#95;valid | planned | [C32](#case-32): PASS |
| S-WB-ROB-MULTI | M-WB-ROB-MULTI-COUNT | AMOCAS 非 Q 恰好 2 次 toRob，AMOCAS.Q 恰好 4 次 toRob | planned | [C33](#case-33): PASS |
| S-WB-ROB-MULTI | M-WB-ROB-MULTI-STABLE | 多拍完成期间每拍 robIdx/异常位/trigger/isMMIO 保持一致 | planned | [C33](#case-33): PASS |
| S-WB-ROB-MULTI | M-WB-ROB-MULTI-IDLE | 最后一步写回后回 s&#95;invalid 且无额外 toRob 脉冲 | planned | [C33](#case-33): PASS |
| S-WB-ROB-DELAY | M-WB-ROB-PDEST2-GATE | s&#95;finish2 的 toRob.valid 在 pdest2Valid=0 时保持 0 | gap: AMOCAS.Q 第二 sta 迟到属合法前提边界，pdest2Valid 门控仅作 RTL 观察，缺合同 | — |
| S-WB-ROB-OBS | M-WB-ROB-DEBUG-GAP | toRob 的 debugInfo 其余字段/lqIdx/isRVC 观察 | gap: toRob 扩展 debug 字段未导出（OBS-ROB-DEBUG），缺 MemWriteBack/ROB 消费者合同 | — |
| S-WB-ROB-OBS | M-WB-ROB-NOREADY-GAP | toRob/toIntRf 无 ready 端口的消费者背压假设 | gap: toRob/toIntRf 无 ready 端口（OBS-OUT-READY），消费者背压合同未知 | — |

</details>

### 验证范围与证据缺口

- 依据未确认的需求: FC-ACCEPT-IN, FC-ACCEPT-STD, FC-TLB-REQ, FC-TLB-RESP, FC-SBUF-FLUSH, FC-PM-CLASS, FC-CACHE-EXC, FC-REDIRECT, FC-TRIGGER-CFG, FC-TRIGGER-MATCH, FC-CACHE-REQ, FC-CACHE-RESP, FC-LRSC, FC-WB-ROB, FC-WB-INT, FC-WB-FEEDBACK, FC-RESET
- 范围排除项: S-ACCEPT-IN-ILLEGAL, S-ACCEPT-STD-ILLEGAL, S-TLB-REQ-DEBUG, S-TLB-RESP-EXCVEC, S-SBUF-CMO, S-PM-MISALIGN-MMIO, S-REDIRECT-CANCEL, S-TRIGGER-CFG-TDATA, S-TRIGGER-MATCH-UNSPEC, S-CACHE-REQ-CONST, S-LRSC-SUCCESS, S-LRSC-DIFFTEST, S-WB-ROB-DELAY, S-WB-ROB-OBS, S-WB-INT-FP, S-WB-INT-LATE, S-WB-FEEDBACK-BITS, S-RESET-INFLIGHT, static:S-TLB-MISS-LATCH-1, static:S-TLB-ALIGN-FULLVA-1, static:S-PM-MISALIGN-MMIO-1, static:S-TRIG-CHAIN-1, static:S-TRIG-WIDTH-1, static:S-STICKY-EXC-1, static:S-REDIRECT-CANCEL-1, static:S-EXC-SBUF-FLUSH-1, static:S-FEEDBACK-NONFIRE-1, static:S-QSIZE-UNINIT-1
- 静态检查候选: id: S-TLB-MISS-LATCH-1; source: AtomicsUnit/AtomicsUnit.sv; status: unconfirmed, id: S-TLB-ALIGN-FULLVA-1; source: AtomicsUnit/AtomicsUnit.sv; status: unconfirmed, id: S-PM-MISALIGN-MMIO-1; source: AtomicsUnit/AtomicsUnit.sv; status: unconfirmed, id: S-TRIG-CHAIN-1; source: AtomicsUnit/AtomicsUnit.sv; status: unconfirmed, id: S-TRIG-WIDTH-1; source: AtomicsUnit/AtomicsUnit.sv; status: unconfirmed, id: S-STICKY-EXC-1; source: AtomicsUnit/AtomicsUnit.sv; status: unconfirmed, id: S-REDIRECT-CANCEL-1; source: AtomicsUnit/AtomicsUnit.sv; status: unconfirmed, id: S-EXC-SBUF-FLUSH-1; source: AtomicsUnit/AtomicsUnit.sv; status: unconfirmed, id: S-FEEDBACK-NONFIRE-1; source: AtomicsUnit/AtomicsUnit.sv; status: unconfirmed, id: S-QSIZE-UNINIT-1; source: AtomicsUnit/AtomicsUnit.sv; status: unconfirmed

Toffee 功能覆盖率：100.00%。覆盖检查达标：true。原生覆盖是否必需：true；审阅状态：complete。

| 原生指标 | 采集状态 | 命中 / 总数 | 零命中点 | 原始覆盖率 | 有效覆盖率 | 有依据排除 | 可选缺口 | 目标 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 行覆盖 | collected | 284 / 307 | 23 | 92.51% | 100.00% | 23 | 0 | 99% (met) |
| 分支覆盖 | collected | 43 / 48 | 5 | 89.58% | 100.00% | 5 | 0 | 99% (met) |
| 翻转覆盖 | collected | 4240 / 4276 | 36 | 99.16% | 100.00% | 36 | 0 | 90% (met) |

覆盖率产物：[results/20261226T073149Z-f0b80a79/functional-coverage.json](../results/20261226T073149Z-f0b80a79/functional-coverage.json)；[results/20261226T073149Z-f0b80a79/coverage.html](../results/20261226T073149Z-f0b80a79/coverage.html)；[results/20261226T073149Z-f0b80a79/native/0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7/coverage.dat](../results/20261226T073149Z-f0b80a79/native/0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7/coverage.dat)

### 场景与用例追溯

每行对应一个计划合同。关联项是带场景标签且 call 阶段通过或失败的非自检用例，并不证明 DUT 已原生执行或检查了每个字段。原始用例结果不等于需求结论，同一用例可关联多个场景。

维护中的合同：[设计规格](spec/design/AtomicsUnit.md)；[验证计划](spec/verification/AtomicsUnit.md)；[人工审阅](reviews)。

| 场景 | 需求 / 依据 | 来源 | 范围 / 原因 | call 阶段用例 | 原始结果 |
|---|---|---|---|---|---|
| S-ACCEPT-IN-BUSY | FC-ACCEPT-IN / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L150-L170,L520; AtomicsUnit/AtomicsUnit.sv&#35;L270-L272,L595-L614](../../AtomicsUnit/AtomicsUnit.scala#L150-L170%2CL520%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L270-L272%2CL595-L614) | active | [C2](#case-2) | PASS: 1 |
| S-ACCEPT-IN-IDLE | FC-ACCEPT-IN / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L150-L170,L520; AtomicsUnit/AtomicsUnit.sv&#35;L270-L272,L595-L614](../../AtomicsUnit/AtomicsUnit.scala#L150-L170%2CL520%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L270-L272%2CL595-L614) | active | [C1](#case-1) | PASS: 1 |
| S-ACCEPT-IN-ILLEGAL | FC-ACCEPT-IN / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L150-L170,L520; AtomicsUnit/AtomicsUnit.sv&#35;L270-L272,L595-L614](../../AtomicsUnit/AtomicsUnit.scala#L150-L170%2CL520%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L270-L272%2CL595-L614) | out-of-domain / 非法 sta 编码/未支持尺寸的输入行为不属于本层合法功能域；源码 assert 在生成 RTL 中未保留（OBS-ASSERTS），不能作为正常功能证据。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-ACCEPT-IN-Q | FC-ACCEPT-IN / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L150-L170,L520; AtomicsUnit/AtomicsUnit.sv&#35;L270-L272,L595-L614](../../AtomicsUnit/AtomicsUnit.scala#L150-L170%2CL520%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L270-L272%2CL595-L614) | active | [C3](#case-3) | PASS: 1 |
| S-ACCEPT-STD-CAS-D | FC-ACCEPT-STD / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L88-L107,L172-L193; AtomicsUnit/AtomicsUnit.sv&#35;L493-L510,L615-L630](../../AtomicsUnit/AtomicsUnit.scala#L88-L107%2CL172-L193%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L493-L510%2CL615-L630) | active | [C9](#case-9) | PASS: 1 |
| S-ACCEPT-STD-CAS-Q | FC-ACCEPT-STD / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L88-L107,L172-L193; AtomicsUnit/AtomicsUnit.sv&#35;L493-L510,L615-L630](../../AtomicsUnit/AtomicsUnit.scala#L88-L107%2CL172-L193%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L493-L510%2CL615-L630) | active | [C10](#case-10), [C53](#case-53) | PASS: 2 |
| S-ACCEPT-STD-ILLEGAL | FC-ACCEPT-STD / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L88-L107,L172-L193; AtomicsUnit/AtomicsUnit.sv&#35;L493-L510,L615-L630](../../AtomicsUnit/AtomicsUnit.scala#L88-L107%2CL172-L193%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L493-L510%2CL615-L630) | out-of-domain / 重复/超量/data&#95;valid 后 std 属非法输入，源码 assert（OneHot、stdCnt&lt;=4、禁止重收）在生成 RTL 未保留（OBS-ASSERTS）。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-ACCEPT-STD-NONCAS | FC-ACCEPT-STD / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L88-L107,L172-L193; AtomicsUnit/AtomicsUnit.sv&#35;L493-L510,L615-L630](../../AtomicsUnit/AtomicsUnit.scala#L88-L107%2CL172-L193%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L493-L510%2CL615-L630) | active | [C4](#case-4), [C56](#case-56) | PASS: 2 |
| S-CACHE-EXC | FC-CACHE-EXC / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L406-L413; AtomicsUnit/AtomicsUnit.sv&#35;L392-L395,L515-L543](../../AtomicsUnit/AtomicsUnit.scala#L406-L413%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L392-L395%2CL515-L543) | active | [C5](#case-5) | PASS: 1 |
| S-CACHE-REQ-CONST | FC-CACHE-REQ / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L326-L358,L550-L595; AtomicsUnit/AtomicsUnit.sv&#35;L275-L300,L593-L594,L868-L896](../../AtomicsUnit/AtomicsUnit.scala#L326-L358%2CL550-L595%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L275-L300%2CL593-L594%2CL868-L896) | deferred / dcache 请求常量/控制字段未导出（OBS-DCACHE-REQ-FIELDS），无法验证 source/miss/replace 等消费者语义。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-CACHE-REQ-GATE | FC-CACHE-REQ / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L326-L358,L550-L595; AtomicsUnit/AtomicsUnit.sv&#35;L275-L300,L593-L594,L868-L896](../../AtomicsUnit/AtomicsUnit.scala#L326-L358%2CL550-L595%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L275-L300%2CL593-L594%2CL868-L896) | active | [C6](#case-6) | PASS: 1 |
| S-CACHE-REQ-OP | FC-CACHE-REQ / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L326-L358,L550-L595; AtomicsUnit/AtomicsUnit.sv&#35;L275-L300,L593-L594,L868-L896](../../AtomicsUnit/AtomicsUnit.scala#L326-L358%2CL550-L595%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L275-L300%2CL593-L594%2CL868-L896) | active | [C7](#case-7), [C42](#case-42), [C43](#case-43), [C57](#case-57) | PASS: 4 |
| S-CACHE-RESP-DATA | FC-CACHE-RESP / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L354-L418; AtomicsUnit/AtomicsUnit.sv&#35;L264-L267,L447-L474,L593-L643](../../AtomicsUnit/AtomicsUnit.scala#L354-L418%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L264-L267%2CL447-L474%2CL593-L643) | active | [C8](#case-8), [C45](#case-45), [C58](#case-58) | PASS: 3 |
| S-CACHE-RESP-MISS | FC-CACHE-RESP / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L354-L418; AtomicsUnit/AtomicsUnit.sv&#35;L264-L267,L447-L474,L593-L643](../../AtomicsUnit/AtomicsUnit.scala#L354-L418%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L264-L267%2CL447-L474%2CL593-L643) | active | [C17](#case-17), [C44](#case-44), [C59](#case-59) | PASS: 3 |
| S-LRSC-BASE | FC-LRSC / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L391,L394,L552,L597-L617; AtomicsUnit/AtomicsUnit.sv&#35;L276,L302,L635-L642,L836-L843](../../AtomicsUnit/AtomicsUnit.scala#L391%2CL394%2CL552%2CL597-L617%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L276%2CL302%2CL635-L642%2CL836-L843) | active | [C18](#case-18), [C46](#case-46), [C60](#case-60) | PASS: 3 |
| S-LRSC-DIFFTEST | FC-LRSC / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L391,L394,L552,L597-L617; AtomicsUnit/AtomicsUnit.sv&#35;L276,L302,L635-L642,L836-L843](../../AtomicsUnit/AtomicsUnit.scala#L391%2CL394%2CL552%2CL597-L617%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L276%2CL302%2CL635-L642%2CL836-L843) | out-of-domain / Difftest LR/SC DPI 只在非综合且定义 DIFFTEST 且未定义 CONFIG&#95;DIFFTEST&#95;FPGA 时生效；本构建未启用，系统级回调不属于本 DUT 功能通过范围。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-LRSC-SUCCESS | FC-LRSC / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L391,L394,L552,L597-L617; AtomicsUnit/AtomicsUnit.sv&#35;L276,L302,L635-L642,L836-L843](../../AtomicsUnit/AtomicsUnit.scala#L391%2CL394%2CL552%2CL597-L617%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L276%2CL302%2CL635-L642%2CL836-L843) | deferred / SC success(id&#91;0&#93;) 无顶层端口且默认 difftest 宏关闭，成功位与 rd 成功值来源缺独立合同（OBS-SC-SUCCESS）。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-PM-AFATTR | FC-PM-CLASS / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L286-L318; AtomicsUnit/AtomicsUnit.sv&#35;L382-L390,L511-L554,L631-L632](../../AtomicsUnit/AtomicsUnit.scala#L286-L318%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L382-L390%2CL511-L554%2CL631-L632) | active | [C11](#case-11) | PASS: 1 |
| S-PM-MISALIGN-MMIO | FC-PM-CLASS / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L286-L318; AtomicsUnit/AtomicsUnit.sv&#35;L382-L390,L511-L554,L631-L632](../../AtomicsUnit/AtomicsUnit.scala#L286-L318%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L382-L390%2CL511-L554%2CL631-L632) | deferred / 缺少独立异常优先级合同；FC-PM-CLASS 文本与生成 RTL 的 skipPm/!skipPm 路径对未对齐与 MMIO/NC 并存时是否清除对齐位不一致，需负责人确认后才能定义 expected。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-PM-MMIO | FC-PM-CLASS / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L286-L318; AtomicsUnit/AtomicsUnit.sv&#35;L382-L390,L511-L554,L631-L632](../../AtomicsUnit/AtomicsUnit.scala#L286-L318%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L382-L390%2CL511-L554%2CL631-L632) | active | [C12](#case-12) | PASS: 1 |
| S-PM-PRIORITY | FC-PM-CLASS / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L286-L318; AtomicsUnit/AtomicsUnit.sv&#35;L382-L390,L511-L554,L631-L632](../../AtomicsUnit/AtomicsUnit.scala#L286-L318%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L382-L390%2CL511-L554%2CL631-L632) | active | [C13](#case-13) | PASS: 1 |
| S-REDIRECT-CANCEL | FC-REDIRECT / open | [AtomicsUnit/AtomicsUnit.scala&#35;L455-L457,L472-L482; AtomicsUnit/AtomicsUnit.sv&#35;L555,L908-L924](../../AtomicsUnit/AtomicsUnit.scala#L455-L457%2CL472-L482%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L555%2CL908-L924) | deferred / FC-REDIRECT basis=open；RTL 只清 atom&#95;override&#95;xtval 而不清 FSM/out&#95;valid/exceptionVec，在途重定向的取消范围与副作用缺独立合同。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-REDIRECT-EXINFO | FC-REDIRECT / open | [AtomicsUnit/AtomicsUnit.scala&#35;L455-L457,L472-L482; AtomicsUnit/AtomicsUnit.sv&#35;L555,L908-L924](../../AtomicsUnit/AtomicsUnit.scala#L455-L457%2CL472-L482%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L555%2CL908-L924) | active | [C14](#case-14), [C47](#case-47) | FAIL: 1; PASS: 1 |
| S-RESET-CLEAR | FC-RESET / open | [AtomicsUnit/AtomicsUnit.scala&#35;L77-L112,L197-L209,L459-L467; AtomicsUnit/AtomicsUnit.sv&#35;L404-L435,L800-L830](../../AtomicsUnit/AtomicsUnit.scala#L77-L112%2CL197-L209%2CL459-L467%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L404-L435%2CL800-L830) | active | [C15](#case-15) | PASS: 1 |
| S-RESET-IDLE | FC-RESET / open | [AtomicsUnit/AtomicsUnit.scala&#35;L77-L112,L197-L209,L459-L467; AtomicsUnit/AtomicsUnit.sv&#35;L404-L435,L800-L830](../../AtomicsUnit/AtomicsUnit.scala#L77-L112%2CL197-L209%2CL459-L467%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L404-L435%2CL800-L830) | active | [C16](#case-16) | PASS: 1 |
| S-RESET-INFLIGHT | FC-RESET / open | [AtomicsUnit/AtomicsUnit.scala&#35;L77-L112,L197-L209,L459-L467; AtomicsUnit/AtomicsUnit.sv&#35;L404-L435,L800-L830](../../AtomicsUnit/AtomicsUnit.scala#L77-L112%2CL197-L209%2CL459-L467%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L404-L435%2CL800-L830) | deferred / FC-RESET basis=open；在途复位取消边界与数据寄存器/tdata 初值缺独立复位/CSR/ROB 合同（OBS-RESET-DATA）。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-SBUF-CMO | FC-SBUF-FLUSH / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L306,L320-L324,L510-L515; AtomicsUnit/AtomicsUnit.sv&#35;L256-L258,L475-L490,L904-L906](../../AtomicsUnit/AtomicsUnit.scala#L306%2CL320-L324%2CL510-L515%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L256-L258%2CL475-L490%2CL904-L906) | deferred / io&#95;flush&#95;sbuffer.isCmo 恒 false 无导出端口，本层实际端口无法观察（design 7.1）。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-SBUF-EMPTY | FC-SBUF-FLUSH / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L306,L320-L324,L510-L515; AtomicsUnit/AtomicsUnit.sv&#35;L256-L258,L475-L490,L904-L906](../../AtomicsUnit/AtomicsUnit.scala#L306%2CL320-L324%2CL510-L515%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L256-L258%2CL475-L490%2CL904-L906) | active | [C19](#case-19) | PASS: 1 |
| S-SBUF-WAIT | FC-SBUF-FLUSH / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L306,L320-L324,L510-L515; AtomicsUnit/AtomicsUnit.sv&#35;L256-L258,L475-L490,L904-L906](../../AtomicsUnit/AtomicsUnit.scala#L306%2CL320-L324%2CL510-L515%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L256-L258%2CL475-L490%2CL904-L906) | active | [C20](#case-20), [C48](#case-48) | PASS: 2 |
| S-TLB-REQ-DEBUG | FC-TLB-REQ / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L150-L157,L252-L284,L497-L508; AtomicsUnit/AtomicsUnit.sv&#35;L251-L253,L556,L897-L903](../../AtomicsUnit/AtomicsUnit.scala#L150-L157%2CL252-L284%2CL497-L508%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L251-L253%2CL556%2CL897-L903) | deferred / io&#95;dtlb&#95;req.debug.pc 未导出（OBS-DTLB-DEBUG），无法从实际端口核对调试 PC 语义。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-TLB-REQ-FIELDS | FC-TLB-REQ / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L150-L157,L252-L284,L497-L508; AtomicsUnit/AtomicsUnit.sv&#35;L251-L253,L556,L897-L903](../../AtomicsUnit/AtomicsUnit.scala#L150-L157%2CL252-L284%2CL497-L508%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L251-L253%2CL556%2CL897-L903) | active | [C22](#case-22), [C61](#case-61) | PASS: 2 |
| S-TLB-REQ-FILTER | FC-TLB-REQ / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L150-L157,L252-L284,L497-L508; AtomicsUnit/AtomicsUnit.sv&#35;L251-L253,L556,L897-L903](../../AtomicsUnit/AtomicsUnit.scala#L150-L157%2CL252-L284%2CL497-L508%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L251-L253%2CL556%2CL897-L903) | active | [C23](#case-23), [C49](#case-49) | PASS: 2 |
| S-TLB-RESP-ALIGN | FC-TLB-RESP / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L258-L286; AtomicsUnit/AtomicsUnit.sv&#35;L511-L549,L607-L614](../../AtomicsUnit/AtomicsUnit.scala#L258-L286%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L511-L549%2CL607-L614) | active | [C24](#case-24) | PASS: 1 |
| S-TLB-RESP-EXCVEC | FC-TLB-RESP / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L258-L286; AtomicsUnit/AtomicsUnit.sv&#35;L511-L549,L607-L614](../../AtomicsUnit/AtomicsUnit.scala#L258-L286%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L511-L549%2CL607-L614) | deferred / 未导出异常向量位的消费者语义与恒 0 结构证明缺失（OBS-EXCVEC），不能把端口裁剪当作需求已满足。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-TLB-RESP-FIELDS | FC-TLB-RESP / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L258-L286; AtomicsUnit/AtomicsUnit.sv&#35;L511-L549,L607-L614](../../AtomicsUnit/AtomicsUnit.scala#L258-L286%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L511-L549%2CL607-L614) | active | [C25](#case-25) | PASS: 1 |
| S-TLB-RESP-PF | FC-TLB-RESP / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L258-L286; AtomicsUnit/AtomicsUnit.sv&#35;L511-L549,L607-L614](../../AtomicsUnit/AtomicsUnit.scala#L258-L286%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L511-L549%2CL607-L614) | active | [C26](#case-26), [C62](#case-62) | PASS: 2 |
| S-TRIGGER-CFG-DELAY | FC-TRIGGER-CFG / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L195-L209; AtomicsUnit/AtomicsUnit.sv&#35;L557-L560,L644-L670](../../AtomicsUnit/AtomicsUnit.scala#L195-L209%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L557-L560%2CL644-L670) | active | [C27](#case-27) | PASS: 1 |
| S-TRIGGER-CFG-TDATA | FC-TRIGGER-CFG / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L195-L209; AtomicsUnit/AtomicsUnit.sv&#35;L557-L560,L644-L670](../../AtomicsUnit/AtomicsUnit.scala#L195-L209%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L557-L560%2CL644-L670) | out-of-domain / tdata 寄存器不随异步复位初始化（design 7.1/FC-TRIGGER-CFG），复位初值与未配置匹配由 CSR/上层承担，本 DUT 无读回端口也不定义其初值。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-TRIGGER-CFG-WRITE | FC-TRIGGER-CFG / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L195-L209; AtomicsUnit/AtomicsUnit.sv&#35;L557-L560,L644-L670](../../AtomicsUnit/AtomicsUnit.scala#L195-L209%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L557-L560%2CL644-L670) | active | [C28](#case-28), [C55](#case-55), [C54](#case-54) | PASS: 3 |
| S-TRIGGER-MATCH-ACT | FC-TRIGGER-MATCH / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L220-L248,L297-L300; AtomicsUnit/AtomicsUnit.sv&#35;L306-L377,L550-L554](../../AtomicsUnit/AtomicsUnit.scala#L220-L248%2CL297-L300%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L306-L377%2CL550-L554) | active | [C29](#case-29) | PASS: 1 |
| S-TRIGGER-MATCH-CMP | FC-TRIGGER-MATCH / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L220-L248,L297-L300; AtomicsUnit/AtomicsUnit.sv&#35;L306-L377,L550-L554](../../AtomicsUnit/AtomicsUnit.scala#L220-L248%2CL297-L300%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L306-L377%2CL550-L554) | active | [C30](#case-30), [C50](#case-50), [C63](#case-63) | PASS: 3 |
| S-TRIGGER-MATCH-UNSPEC | FC-TRIGGER-MATCH / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L220-L248,L297-L300; AtomicsUnit/AtomicsUnit.sv&#35;L306-L377,L550-L554](../../AtomicsUnit/AtomicsUnit.scala#L220-L248%2CL297-L300%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L306-L377%2CL550-L554) | deferred / 生成 RTL 仅比较 &#91;49:0&#93;、matchType=1 恒不匹配且 action 只实现 0/1 分支，缺少 SdtrigExt/TriggerCmp/CSR 合同（OBS-TRIGGER）。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-WB-FEEDBACK-BITS | FC-WB-FEEDBACK / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L484-L495; AtomicsUnit/AtomicsUnit.sv&#35;L589-L590,L907](../../AtomicsUnit/AtomicsUnit.scala#L484-L495%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L589-L590%2CL907) | deferred / feedbackSlow 的 hit/robIdx/sqIdx/lqIdx 未导出（OBS-FEEDBACK），本层实际端口不可观察。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-WB-FEEDBACK-VALID | FC-WB-FEEDBACK / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L484-L495; AtomicsUnit/AtomicsUnit.sv&#35;L589-L590,L907](../../AtomicsUnit/AtomicsUnit.scala#L484-L495%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L589-L590%2CL907) | active | [C21](#case-21), [C64](#case-64) | PASS: 2 |
| S-WB-INT-BASE | FC-WB-INT / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L526-L536; AtomicsUnit/AtomicsUnit.sv&#35;L267,L861-L867](../../AtomicsUnit/AtomicsUnit.scala#L526-L536%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L267%2CL861-L867) | active | [C31](#case-31), [C51](#case-51) | PASS: 2 |
| S-WB-INT-FP | FC-WB-INT / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L526-L536; AtomicsUnit/AtomicsUnit.sv&#35;L267,L861-L867](../../AtomicsUnit/AtomicsUnit.scala#L526-L536%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L267%2CL861-L867) | deferred / io&#95;out&#95;toFpRf 无 valid 端口（design 7.1），无法从实际端口确认 toFpRf 永不写回这一要求。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-WB-INT-LATE | FC-WB-INT / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L526-L536; AtomicsUnit/AtomicsUnit.sv&#35;L267,L861-L867](../../AtomicsUnit/AtomicsUnit.scala#L526-L536%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L267%2CL861-L867) | deferred / AMOCAS.Q 第二 sta 迟到属于合法前提边界，s&#95;finish2 的 toIntRf.valid 行为仅作 RTL 观察（FC-WB-INT 注）。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-WB-ROB-DELAY | FC-WB-ROB / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L420-L467,L524-L548; AtomicsUnit/AtomicsUnit.sv&#35;L273-L274,L437-L510,L844-L860](../../AtomicsUnit/AtomicsUnit.scala#L420-L467%2CL524-L548%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L273-L274%2CL437-L510%2CL844-L860) | deferred / AMOCAS.Q 第二 sta 迟到属于合法前提边界，FC-WB-ROB 的 pdest2Valid 门控与 FC-WB-INT 的 s&#95;finish2 行为需合同确认，仅作 RTL 观察。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-WB-ROB-MULTI | FC-WB-ROB / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L420-L467,L524-L548; AtomicsUnit/AtomicsUnit.sv&#35;L273-L274,L437-L510,L844-L860](../../AtomicsUnit/AtomicsUnit.scala#L420-L467%2CL524-L548%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L273-L274%2CL437-L510%2CL844-L860) | active | [C33](#case-33) | PASS: 1 |
| S-WB-ROB-NORMAL | FC-WB-ROB / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L420-L467,L524-L548; AtomicsUnit/AtomicsUnit.sv&#35;L273-L274,L437-L510,L844-L860](../../AtomicsUnit/AtomicsUnit.scala#L420-L467%2CL524-L548%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L273-L274%2CL437-L510%2CL844-L860) | active | [C32](#case-32), [C52](#case-52) | PASS: 2 |
| S-WB-ROB-OBS | FC-WB-ROB / inferred | [AtomicsUnit/AtomicsUnit.scala&#35;L420-L467,L524-L548; AtomicsUnit/AtomicsUnit.sv&#35;L273-L274,L437-L510,L844-L860](../../AtomicsUnit/AtomicsUnit.scala#L420-L467%2CL524-L548%3B%20AtomicsUnit%2FAtomicsUnit.sv%23L273-L274%2CL437-L510%2CL844-L860) | deferred / toRob 扩展 debug 字段未导出（OBS-ROB-DEBUG）且 toRob/toIntRf 无 ready 端口（OBS-OUT-READY），消费者背压与字段语义缺合同。 | 没有记录到匹配的 call 阶段候选用例 | — |

### Bug 与逐例问题记录

失败用例数：1；本轮问题记录数：1。

BUG 编号用于归组疑似相关用例，共用 BUG 编号不代表根因已经确认，也不能作为独立根因数量。当前每个失败节点 ID 都对应一份 open CASE 报告。

| 问题报告 | BUG / CASE | 分类 | 状态 | 来源需求 | 用例 |
|---|---|---|---|---|---|
| [docs/bugs/open/BUG-001-CASE-002-全量复跑异常写回后exceptionInfo有效期间异常位被清零/report.md](bugs/open/BUG-001-CASE-002-%E5%85%A8%E9%87%8F%E5%A4%8D%E8%B7%91%E5%BC%82%E5%B8%B8%E5%86%99%E5%9B%9E%E5%90%8EexceptionInfo%E6%9C%89%E6%95%88%E6%9C%9F%E9%97%B4%E5%BC%82%E5%B8%B8%E4%BD%8D%E8%A2%AB%E6%B8%85%E9%9B%B6/report.md) | 001 / 002 | unconfirmed | open | FC-REDIRECT | [C14](#case-14) |

### 逐例运行详情

按精确 nodeid 在 [cases.json](../results/20261226T073149Z-f0b80a79/cases.json) 中查看完整阶段字段、采集文本和截断计数。场景标签引用上方计划合同。本轮回执不证明实现状态、判据独立性、激励已接受或逐 UID 义务已完成。采集消息不会被解析为比较、完成状态或有效种子证据。波形链接也不证明波形已分析或文件仍可用。

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;accept&#95;in&#95;idle</summary>

- 设施自检：false；角色：api；场景标签：S-ACCEPT-IN-IDLE
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-0.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-0.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03072044486179948 | not recorded |
| call | passed | 0.015920934034511447 | not recorded |
| teardown | passed | 0.04158355598337948 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;batch1&#95;accept.py::test&#95;scenario&#95;accept&#95;in&#95;busy</summary>

- 设施自检：false；角色：—；场景标签：S-ACCEPT-IN-BUSY
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-1.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-1.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022780512925237417 | not recorded |
| call | passed | 0.03452809783630073 | not recorded |
| teardown | passed | 0.04256063001230359 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;batch1&#95;accept.py::test&#95;scenario&#95;accept&#95;in&#95;q</summary>

- 设施自检：false；角色：—；场景标签：S-ACCEPT-IN-Q
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-2.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-2.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02167420694604516 | not recorded |
| call | passed | 0.018781665014103055 | not recorded |
| teardown | passed | 0.041447303956374526 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;batch1&#95;accept.py::test&#95;scenario&#95;accept&#95;std&#95;noncas</summary>

- 设施自检：false；角色：—；场景标签：S-ACCEPT-STD-NONCAS
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-3; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-3.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-3.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-3; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021756942151114345 | not recorded |
| call | passed | 0.6404500307980925 | not recorded |
| teardown | passed | 0.04322850494645536 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;batch1&#95;cache&#95;req.py::test&#95;scenario&#95;cache&#95;exc</summary>

- 设施自检：false；角色：—；场景标签：S-CACHE-EXC
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-4; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-4.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-4.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-4; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021819312125444412 | not recorded |
| call | passed | 0.4658744400367141 | not recorded |
| teardown | passed | 0.0444136809092015 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;batch1&#95;cache&#95;req.py::test&#95;scenario&#95;cache&#95;req&#95;gate</summary>

- 设施自检：false；角色：—；场景标签：S-CACHE-REQ-GATE
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-6.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-6.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02233712817542255 | not recorded |
| call | passed | 0.08798512606881559 | not recorded |
| teardown | passed | 0.048117191065102816 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;batch1&#95;cache&#95;req.py::test&#95;scenario&#95;cache&#95;req&#95;op</summary>

- 设施自检：false；角色：—；场景标签：S-CACHE-REQ-OP
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-5.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-5.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021665720036253333 | not recorded |
| call | passed | 0.7122054870706052 | not recorded |
| teardown | passed | 0.044841299997642636 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;batch1&#95;cache&#95;resp.py::test&#95;scenario&#95;cache&#95;resp&#95;data</summary>

- 设施自检：false；角色：—；场景标签：S-CACHE-RESP-DATA
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-7.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-7.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022218773141503334 | not recorded |
| call | passed | 0.31570910196751356 | not recorded |
| teardown | passed | 0.04344986891373992 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;batch1&#95;cas.py::test&#95;scenario&#95;accept&#95;std&#95;cas&#95;d</summary>

- 设施自检：false；角色：—；场景标签：S-ACCEPT-STD-CAS-D
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-8.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-8.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02172860293649137 | not recorded |
| call | passed | 0.18611102597787976 | not recorded |
| teardown | passed | 0.06390536390244961 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;batch1&#95;cas.py::test&#95;scenario&#95;accept&#95;std&#95;cas&#95;q</summary>

- 设施自检：false；角色：—；场景标签：S-ACCEPT-STD-CAS-Q
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-9.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-9.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021827796008437872 | not recorded |
| call | passed | 0.0388786259572953 | not recorded |
| teardown | passed | 0.05241382890380919 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;batch2&#95;pm.py::test&#95;scenario&#95;pm&#95;afattr</summary>

- 设施自检：false；角色：—；场景标签：S-PM-AFATTR
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-11.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-11.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023693198803812265 | not recorded |
| call | passed | 0.1265112329274416 | not recorded |
| teardown | passed | 0.046218706062063575 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;batch2&#95;pm.py::test&#95;scenario&#95;pm&#95;mmio</summary>

- 设施自检：false；角色：—；场景标签：S-PM-MMIO
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-10.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-10.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02851850399747491 | not recorded |
| call | passed | 0.8155861888080835 | not recorded |
| teardown | passed | 0.04734801594167948 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;batch2&#95;pm.py::test&#95;scenario&#95;pm&#95;priority</summary>

- 设施自检：false；角色：—；场景标签：S-PM-PRIORITY
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-12.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-12.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02334026084281504 | not recorded |
| call | passed | 0.18984782393090427 | not recorded |
| teardown | passed | 0.05474861804395914 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · FAIL · tests/test&#95;batch2&#95;reset&#95;redirect.py::test&#95;scenario&#95;redirect&#95;exinfo</summary>

- 设施自检：false；角色：—；场景标签：S-REDIRECT-EXINFO
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-13.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-13.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true
- 关联问题：[docs/bugs/open/BUG-001-CASE-002-全量复跑异常写回后exceptionInfo有效期间异常位被清零/report.md](bugs/open/BUG-001-CASE-002-%E5%85%A8%E9%87%8F%E5%A4%8D%E8%B7%91%E5%BC%82%E5%B8%B8%E5%86%99%E5%9B%9E%E5%90%8EexceptionInfo%E6%9C%89%E6%95%88%E6%9C%9F%E9%97%B4%E5%BC%82%E5%B8%B8%E4%BD%8D%E8%A2%AB%E6%B8%85%E9%9B%B6/report.md)

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026981161907315254 | not recorded |
| call | failed | 0.05100236600264907 | not recorded |
| teardown | passed | 0.044379431987181306 | not recorded |

**call 阶段失败：**&#93;,<br>                &#42;&#42;{f&quot;exceptionVec&#95;{b}&quot;: case&#91;&quot;bits&quot;&#93;.get(b, 0)<br>                   for b in EXCEPTION&#95;BITS},<br>                &quot;stable&#95;while&#95;valid&quot;: True,<br>            })<br>            first = &#95;excinfo&#95;proj(h&#91;&quot;excinfo&quot;&#93;&#91;0&#93;) if h&#91;&quot;excinfo&quot;&#93; else {}<br>            stable = bool(h&#91;&quot;excinfo&quot;&#93;) and all(<br>       … (see cases.json) … ile&#95;valid&&#35;x27;: True}&#93;<br>E             differences:<br>E               &#91;0&#93;.stable&#95;while&#95;valid: expected True, actual False<br>E             status: checked=1, passed=0, failed=1, pending=0, processing=0<br><br>/home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/scoreboard.py:356: ScoreboardMismatch

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;batch2&#95;reset&#95;redirect.py::test&#95;scenario&#95;reset&#95;clear</summary>

- 设施自检：false；角色：—；场景标签：S-RESET-CLEAR
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-15.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-15.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02211994701065123 | not recorded |
| call | passed | 0.039923517033457756 | not recorded |
| teardown | passed | 0.4739662390202284 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;batch2&#95;reset&#95;redirect.py::test&#95;scenario&#95;reset&#95;idle</summary>

- 设施自检：false；角色：—；场景标签：S-RESET-IDLE
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-14.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-14.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02196976193226874 | not recorded |
| call | passed | 0.02481081080622971 | not recorded |
| teardown | passed | 0.044788609025999904 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;batch2&#95;sbuf&#95;cache.py::test&#95;scenario&#95;cache&#95;resp&#95;miss</summary>

- 设施自检：false；角色：—；场景标签：S-CACHE-RESP-MISS
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-18.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-18.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021915491903200746 | not recorded |
| call | passed | 0.08394460310228169 | not recorded |
| teardown | passed | 0.04425815097056329 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;batch2&#95;sbuf&#95;cache.py::test&#95;scenario&#95;lrsc&#95;base</summary>

- 设施自检：false；角色：—；场景标签：S-LRSC-BASE
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-19.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-19.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022293023066595197 | not recorded |
| call | passed | 0.15748543292284012 | not recorded |
| teardown | passed | 0.0444383779540658 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;batch2&#95;sbuf&#95;cache.py::test&#95;scenario&#95;sbuf&#95;empty</summary>

- 设施自检：false；角色：—；场景标签：S-SBUF-EMPTY
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-16.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-16.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022241692058742046 | not recorded |
| call | passed | 0.05915325018577278 | not recorded |
| teardown | passed | 0.04564830684103072 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;batch2&#95;sbuf&#95;cache.py::test&#95;scenario&#95;sbuf&#95;wait</summary>

- 设施自检：false；角色：—；场景标签：S-SBUF-WAIT
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-17.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-17.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021980271907523274 | not recorded |
| call | passed | 0.04487108485773206 | not recorded |
| teardown | passed | 0.04358912515453994 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;batch3&#95;feedback.py::test&#95;scenario&#95;wb&#95;feedback&#95;valid</summary>

- 设施自检：false；角色：—；场景标签：S-WB-FEEDBACK-VALID
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-20.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-20.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022234078962355852 | not recorded |
| call | passed | 0.031160169979557395 | not recorded |
| teardown | passed | 0.035082510905340314 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;batch3&#95;tlb.py::test&#95;scenario&#95;tlb&#95;req&#95;fields</summary>

- 设施自检：false；角色：—；场景标签：S-TLB-REQ-FIELDS
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-21.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-21.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02231823792681098 | not recorded |
| call | passed | 0.22933252714574337 | not recorded |
| teardown | passed | 0.0449060769751668 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;batch3&#95;tlb.py::test&#95;scenario&#95;tlb&#95;req&#95;filter</summary>

- 设施自检：false；角色：—；场景标签：S-TLB-REQ-FILTER
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-22.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-22.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022515716962516308 | not recorded |
| call | passed | 0.04589774506166577 | not recorded |
| teardown | passed | 0.04463656712323427 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;batch3&#95;tlb&#95;resp.py::test&#95;scenario&#95;tlb&#95;resp&#95;align</summary>

- 设施自检：false；角色：—；场景标签：S-TLB-RESP-ALIGN
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-23.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-23.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021529439836740494 | not recorded |
| call | passed | 0.2864039819687605 | not recorded |
| teardown | passed | 0.04402549797669053 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;batch3&#95;tlb&#95;resp.py::test&#95;scenario&#95;tlb&#95;resp&#95;fields</summary>

- 设施自检：false；角色：—；场景标签：S-TLB-RESP-FIELDS
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-25.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-25.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02210034686140716 | not recorded |
| call | passed | 0.05782323703169823 | not recorded |
| teardown | passed | 0.04615380009636283 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;batch3&#95;tlb&#95;resp.py::test&#95;scenario&#95;tlb&#95;resp&#95;pf</summary>

- 设施自检：false；角色：—；场景标签：S-TLB-RESP-PF
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-24.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-24.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022058316972106695 | not recorded |
| call | passed | 0.3272245340049267 | not recorded |
| teardown | passed | 0.04464710992760956 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;batch3&#95;trigger&#95;cfg.py::test&#95;scenario&#95;trigger&#95;cfg&#95;delay</summary>

- 设施自检：false；角色：—；场景标签：S-TRIGGER-CFG-DELAY
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-27.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-27.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021798969944939017 | not recorded |
| call | passed | 0.1449731879401952 | not recorded |
| teardown | passed | 0.05239475192502141 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;batch3&#95;trigger&#95;cfg.py::test&#95;scenario&#95;trigger&#95;cfg&#95;write</summary>

- 设施自检：false；角色：—；场景标签：S-TRIGGER-CFG-WRITE
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-26.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-26.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022482272004708648 | not recorded |
| call | passed | 0.32157959695905447 | not recorded |
| teardown | passed | 0.044765160186216235 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;batch3&#95;trigger&#95;match.py::test&#95;scenario&#95;trigger&#95;match&#95;act</summary>

- 设施自检：false；角色：—；场景标签：S-TRIGGER-MATCH-ACT
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-29.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-29.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02171461097896099 | not recorded |
| call | passed | 0.6871097218245268 | not recorded |
| teardown | passed | 0.05110480706207454 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;batch3&#95;trigger&#95;match.py::test&#95;scenario&#95;trigger&#95;match&#95;cmp</summary>

- 设施自检：false；角色：—；场景标签：S-TRIGGER-MATCH-CMP
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-28.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-28.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02460149908438325 | not recorded |
| call | passed | 0.5239156950265169 | not recorded |
| teardown | passed | 0.04473926592618227 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;batch4&#95;wb&#95;int.py::test&#95;scenario&#95;wb&#95;int&#95;base</summary>

- 设施自检：false；角色：—；场景标签：S-WB-INT-BASE
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-30.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-30.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024011357920244336 | not recorded |
| call | passed | 0.23297608294524252 | not recorded |
| teardown | passed | 0.04839920299127698 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;batch4&#95;wb&#95;rob.py::test&#95;scenario&#95;wb&#95;rob&#95;normal</summary>

- 设施自检：false；角色：—；场景标签：S-WB-ROB-NORMAL
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-31.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-31.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023596622981131077 | not recorded |
| call | passed | 0.23226192290894687 | not recorded |
| teardown | passed | 0.45218926714733243 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;batch4&#95;wb&#95;rob&#95;multi.py::test&#95;scenario&#95;wb&#95;rob&#95;multi</summary>

- 设施自检：false；角色：—；场景标签：S-WB-ROB-MULTI
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-32.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-32.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02389144990593195 | not recorded |
| call | passed | 0.18293830007314682 | not recorded |
| teardown | passed | 0.047950806096196175 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;env&#95;binding&#95;selftest.py::test&#95;env&#95;bundle&#95;binding</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-33; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.017952532973140478 | not recorded |
| call | passed | 0.004631899995729327 | not recorded |
| teardown | passed | 0.029971140902489424 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;allowed&#95;dcache&#95;backpressure</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-39; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022227345034480095 | not recorded |
| call | passed | 0.010445181047543883 | not recorded |
| teardown | passed | 0.029689651913940907 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;controlled&#95;spec&#95;width&#95;restored&#95;bit</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-37; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022941793082281947 | not recorded |
| call | passed | 0.0011006549466401339 | not recorded |
| teardown | passed | 0.02960380003787577 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;known&#95;correct&#95;and&#95;wrong&#95;samples</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-34; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02371973218396306 | not recorded |
| call | passed | 0.010539920069277287 | not recorded |
| teardown | passed | 0.03051211591809988 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;reset&#95;clears&#95;visible&#95;state</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-36; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02296463609673083 | not recorded |
| call | passed | 0.003668992081657052 | not recorded |
| teardown | passed | 0.02999375807121396 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;total&#95;unchanged&#95;ownership&#95;and&#95;timing&#95;errors</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-38; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023591900011524558 | not recorded |
| call | passed | 0.0010595640633255243 | not recorded |
| teardown | passed | 0.030298778088763356 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;width&#95;report&#95;accepts&#95;spec&#95;and&#95;flags&#95;missing</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-35; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023266015108674765 | not recorded |
| call | passed | 0.009822827996686101 | not recorded |
| teardown | passed | 0.030346530955284834 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;fixture&#95;selftest.py::test&#95;native&#95;dut&#95;is&#95;real&#95;atomics&#95;unit</summary>

- 设施自检：true；角色：—；场景标签：—
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-40; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0173190850764513 | not recorded |
| call | passed | 0.0004683220759034157 | not recorded |
| teardown | passed | 0.02745296899229288 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;functional&#95;coverage&#95;closure.py::test&#95;closure&#95;cache&#95;backpressure&#95;one&#95;cycle</summary>

- 设施自检：false；角色：—；场景标签：S-CACHE-REQ-OP
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-44; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-44.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-44.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-44; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023661880055442452 | not recorded |
| call | passed | 0.016417789040133357 | not recorded |
| teardown | passed | 0.048191598150879145 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;functional&#95;coverage&#95;closure.py::test&#95;closure&#95;cache&#95;minu&#95;request</summary>

- 设施自检：false；角色：—；场景标签：S-CACHE-REQ-OP
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-46; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-46.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-46.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-46; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023024954134598374 | not recorded |
| call | passed | 0.015907946974039078 | not recorded |
| teardown | passed | 0.046979414066299796 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;functional&#95;coverage&#95;closure.py::test&#95;closure&#95;cache&#95;miss&#95;replay&#95;then&#95;wait</summary>

- 设施自检：false；角色：—；场景标签：S-CACHE-RESP-MISS
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-45; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-45.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-45.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-45; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02324282587505877 | not recorded |
| call | passed | 0.019145376048982143 | not recorded |
| teardown | passed | 0.04572640382684767 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;functional&#95;coverage&#95;closure.py::test&#95;closure&#95;cache&#95;resp&#95;q&#95;high&#95;zero</summary>

- 设施自检：false；角色：—；场景标签：S-CACHE-RESP-DATA
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-48; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-48.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-48.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-48; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023836340056732297 | not recorded |
| call | passed | 0.020894001005217433 | not recorded |
| teardown | passed | 0.047382673015818 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;functional&#95;coverage&#95;closure.py::test&#95;closure&#95;lrsc&#95;sc&#95;block&#95;lr&#95;ignored</summary>

- 设施自检：false；角色：—；场景标签：S-LRSC-BASE
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-47; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-47.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-47.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-47; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023229257902130485 | not recorded |
| call | passed | 0.015864887041971087 | not recorded |
| teardown | passed | 0.4512974249664694 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;functional&#95;coverage&#95;closure.py::test&#95;closure&#95;redirect&#95;clears&#95;all&#95;exception&#95;kinds</summary>

- 设施自检：false；角色：—；场景标签：S-REDIRECT-EXINFO
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-43; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-43.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-43.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-43; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023459770949557424 | not recorded |
| call | passed | 0.05394807015545666 | not recorded |
| teardown | passed | 0.04784691985696554 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;functional&#95;coverage&#95;closure.py::test&#95;closure&#95;sbuf&#95;flush&#95;site&#95;masks</summary>

- 设施自检：false；角色：—；场景标签：S-SBUF-WAIT
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-42; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-42.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-42.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-42; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023886775132268667 | not recorded |
| call | passed | 0.04191086208447814 | not recorded |
| teardown | passed | 0.04758106078952551 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;functional&#95;coverage&#95;closure.py::test&#95;closure&#95;tlb&#95;filter&#95;pure&#95;paths</summary>

- 设施自检：false；角色：—；场景标签：S-TLB-REQ-FILTER
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-41; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-41.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-41.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-41; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022812002105638385 | not recorded |
| call | passed | 0.056291577173396945 | not recorded |
| teardown | passed | 0.04717885795980692 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;functional&#95;coverage&#95;closure.py::test&#95;closure&#95;trigger&#95;amocas&#95;hit&#95;branches</summary>

- 设施自检：false；角色：—；场景标签：S-TRIGGER-MATCH-CMP
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-49; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-49.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-49.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-49; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02414022502489388 | not recorded |
| call | passed | 0.05203912686556578 | not recorded |
| teardown | passed | 0.04463165416382253 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;functional&#95;coverage&#95;closure.py::test&#95;closure&#95;wb&#95;int&#95;contract&#95;mask</summary>

- 设施自检：false；角色：—；场景标签：S-WB-INT-BASE
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-51; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-51.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-51.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-51; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02270044502802193 | not recorded |
| call | passed | 0.016008723992854357 | not recorded |
| teardown | passed | 0.04749019886367023 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;functional&#95;coverage&#95;closure.py::test&#95;closure&#95;wb&#95;rob&#95;fields&#95;mask</summary>

- 设施自检：false；角色：—；场景标签：S-WB-ROB-NORMAL
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-50; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-50.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-50.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-50; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02318947110325098 | not recorded |
| call | passed | 0.016039245994761586 | not recorded |
| teardown | passed | 0.04645243985578418 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;line&#95;coverage&#95;closure.py::test&#95;native&#95;amocasq&#95;lane1&#95;rd&#95;h&#95;pdest2&#95;toggle</summary>

- 设施自检：false；角色：—；场景标签：S-ACCEPT-STD-CAS-Q
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-54; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-54.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-54.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-54; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024458043044432998 | not recorded |
| call | passed | 0.04016845999285579 | not recorded |
| teardown | passed | 0.05024321912787855 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;line&#95;coverage&#95;closure.py::test&#95;native&#95;hartid&#95;bit&#95;toggle</summary>

- 设施自检：false；角色：—；场景标签：S-TRIGGER-CFG-WRITE
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-53; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-53.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-53.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-53; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022866460029035807 | not recorded |
| call | passed | 0.01966460607945919 | not recorded |
| teardown | passed | 0.08783684810623527 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;line&#95;coverage&#95;closure.py::test&#95;native&#95;trigger&#95;cfg&#95;all&#95;bit&#95;toggle</summary>

- 设施自检：false；角色：—；场景标签：S-TRIGGER-CFG-WRITE
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-52; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-52.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-52.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-52; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023375970078632236 | not recorded |
| call | passed | 0.04497590893879533 | not recorded |
| teardown | passed | 0.04669521516188979 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;accept&#95;std&#95;noncas</summary>

- 设施自检：false；角色：random；场景标签：S-ACCEPT-STD-NONCAS
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-55; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-55.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-55.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-55; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02368257101625204 | not recorded |
| call | passed | 0.21899287891574204 | not recorded |
| teardown | passed | 0.0494294420350343 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：1297/1297；采集时截断：false）：&#91;random&#93; seed=249614 test&#95;random&#95;accept&#95;std&#95;noncas<br>&#91;random&#93; lr&#95;nowait,op=0,size=3,delay=4,lane=0,src0=0x1022065efb01a018,paddr=0x9b0b581c2bf0<br>&#91;random&#93; lr&#95;nowait … (see cases.json) … op=7,size=1,delay=3,lane=1,src0=0xbe2995460d39d4e4,paddr=0x5097c41aebca<br>&#91;random&#93; non&#95;lr,op=1,size=3,delay=0,lane=1,src0=0xe6cfc3bc3a975d58,paddr=0x693a5b156118<br>

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;cache&#95;req&#95;op</summary>

- 设施自检：false；角色：random；场景标签：S-CACHE-REQ-OP
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-58; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-58.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-58.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-58; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02414591400884092 | not recorded |
| call | passed | 0.16699032299220562 | not recorded |
| teardown | passed | 0.04891788912937045 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：870/870；采集时截断：false）：&#91;random&#93; seed=249614 test&#95;random&#95;cache&#95;req&#95;op<br>&#91;random&#93; op=9,size=3,bp=1,src0=0x7c182f37ad5976c0,paddr=0xd754a90d5128,delays=&#91;0&#93;<br>&#91;random&#93; op=2,size=1,bp=1,src0=0 … (see cases.json) … om&#93; op=2,size=0,bp=1,src0=0x4fa2ddac78028e5a,paddr=0x3395d5dde4e8,delays=&#91;2&#93;<br>&#91;random&#93; op=13,size=0,bp=2,src0=0xeecedb3e1fda3277,paddr=0xf9386c942316,delays=&#91;2&#93;<br>

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;cache&#95;resp&#95;data</summary>

- 设施自检：false；角色：random；场景标签：S-CACHE-RESP-DATA
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-60; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-60.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-60.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-60; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024296033894643188 | not recorded |
| call | passed | 0.14900565706193447 | not recorded |
| teardown | passed | 0.05506735108792782 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：1237/1237；采集时截断：false）：&#91;random&#93; seed=249614 test&#95;random&#95;cache&#95;resp&#95;data<br>&#91;random&#93; op=2,size=3,src0=0x7c182f37ad5976c0,paddr=0xd754a90d5128,data=0x645fcc9821c8c4638678a071bc8c8bc0,id=0, … (see cases.json) … f76868a31910a2cb31398ea9827,id=0,delay=1<br>&#91;random&#93; op=0,size=0,src0=0x4fa2ddac78028e5a,paddr=0x3395d5dde4e8,data=0x9dbe8cabaa6a511723af5d7a923f7b3c,id=1,delay=2<br>

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;cache&#95;resp&#95;miss</summary>

- 设施自检：false；角色：random；场景标签：S-CACHE-RESP-MISS
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-59; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-59.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-59.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-59; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023504018085077405 | not recorded |
| call | passed | 0.1558425121475011 | not recorded |
| teardown | passed | 0.04933013394474983 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：702/702；采集时截断：false）：&#91;random&#93; seed=249614 test&#95;random&#95;cache&#95;resp&#95;miss<br>&#91;random&#93; op=7,size=2,r=2,w=1,delay=1,src0=0x56ae77f61306c08c,paddr=0xbcc9dcd5b094<br>&#91;random&#93; op=7,size=0,r=2,w=2, … (see cases.json) … dom&#93; op=2,size=0,r=0,w=2,delay=1,src0=0xfc70cfcdc63219ff,paddr=0xc596844f456e<br>&#91;random&#93; op=3,size=0,r=0,w=2,delay=1,src0=0x9756c10509a359ac,paddr=0xbe290d39d4e4<br>

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;lrsc&#95;base</summary>

- 设施自检：false；角色：random；场景标签：S-LRSC-BASE
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-61; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-61.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-61.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-61; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028066106839105487 | not recorded |
| call | passed | 0.1966400931123644 | not recorded |
| teardown | passed | 0.04862179886549711 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：1396/1396；采集时截断：false）：&#91;random&#93; seed=249614 test&#95;random&#95;lrsc&#95;base<br>&#91;random&#93; lr,size=3,release=6,src0=0x7c182f37ad5976c0,paddr=0xd754a90d5128,data=0x645fcc9821c8c4638678a071bc8c8bc0<br>&#91;ra … (see cases.json) … 2f10808,data=0x42195719cdb5cd9ef5f66a70cbb05330<br>&#91;random&#93; sc,size=0,delay=3,src0=0xf938d1796c942316,paddr=0x6b624631fa6b,data=0xa3f0fcd822e32198082059d48d24980e<br>

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;tlb&#95;req&#95;fields</summary>

- 设施自检：false；角色：random；场景标签：S-TLB-REQ-FIELDS
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-56; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-56.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-56.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-56; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024061542004346848 | not recorded |
| call | passed | 0.129006088944152 | not recorded |
| teardown | passed | 0.0491955850739032 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：703/703；采集时截断：false）：&#91;random&#93; seed=249614 test&#95;random&#95;tlb&#95;req&#95;fields<br>&#91;random&#93; op=10,size=3,src0=0x7c182f37ad5976c0,paddr=0xd754a90d5128,rob=(0, 200, 0)<br>&#91;random&#93; op=2,size=1,src0=0x4 … (see cases.json) … dom&#93; op=2,size=2,src0=0x24c3d1a9d3c26b90,paddr=0x854a0c01ae98,rob=(1, 131, 0)<br>&#91;random&#93; op=10,size=1,src0=0x6308205ee7e50ec,paddr=0x20a30385c958,rob=(1, 187, 1)<br>

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;tlb&#95;resp&#95;pf</summary>

- 设施自检：false；角色：random；场景标签：S-TLB-RESP-PF
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-57; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-57.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-57.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-57; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023920061998069286 | not recorded |
| call | passed | 0.13082030694931746 | not recorded |
| teardown | passed | 0.049061939120292664 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：1182/1182；采集时截断：false）：&#91;random&#93; seed=249614 test&#95;random&#95;tlb&#95;resp&#95;pf<br>&#91;random&#93; op=3,exc=0x0,src0=0xad5976cf7a0daffc,paddr=0xf82a79b3ee8,gpaddr=0x8678a071bc8c8bc0,vs=0,rob=(1, 17, 0)<br>&#91;ra … (see cases.json) … gpaddr=0xa2cb31398ea9827,vs=0,rob=(1, 136, 0)<br>&#91;random&#93; op=3,exc=0x27,src0=0xf3af7f04fd8f72d8,paddr=0x3395d5dde4e8,gpaddr=0x23af5d7a923f7b3c,vs=1,rob=(0, 36, 1)<br>

</details>

<a id="case-63"></a>

<details><summary>C63 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;trigger&#95;match&#95;cmp</summary>

- 设施自检：false；角色：random；场景标签：S-TRIGGER-MATCH-CMP
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-62; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-62.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-62.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-62; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023664513137191534 | not recorded |
| call | passed | 0.25521269510500133 | not recorded |
| teardown | passed | 0.04899528785608709 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：1241/1241；采集时截断：false）：&#91;random&#93; seed=249614 test&#95;random&#95;trigger&#95;match&#95;cmp<br>&#91;random&#93; mt=2,rel=equal,op=3,store=1,load=0,mode=baseline,addr=0x2b5657a0fafec,tdata2=0x2b5657a0fafec<br>&#91;random … (see cases.json) … oad=0,mode=debug,addr=0x3cebdfd9172ec,tdata2=0x3cebdfd926300<br>&#91;random&#93; mt=3,rel=far,op=0,store=0,load=1,mode=disable,addr=0x151957dfe24e8,tdata2=0x350b78c6bab0d<br>

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;wb&#95;feedback&#95;valid</summary>

- 设施自检：false；角色：random；场景标签：S-WB-FEEDBACK-VALID
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-63; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
- 波形：[results/20261226T073149Z-f0b80a79/waveforms/main/dut-63.fst](../results/20261226T073149Z-f0b80a79/waveforms/main/dut-63.fst)；DUT：class: DUTAtomicsUnit; instance: main/dut-63; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023855448933318257 | not recorded |
| call | passed | 0.043995475862175226 | not recorded |
| teardown | passed | 0.4465354769490659 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：358/358；采集时截断：false）：&#91;random&#93; seed=249614 test&#95;random&#95;wb&#95;feedback&#95;valid<br>&#91;random&#93; schedule=&#91;(1, 0), (1, 0), (0, 0), (0, 0), (0, 1), (0, 0), (0, 0), (0, 0), (0, 1), (0, 0), (0, 1), (0 … (see cases.json) … (0, 1), (0, 1), (0, 1), (1, 0), (0, 1), (0, 1), (0, 0), (0, 1), (0, 1), (1, 0), (0, 0), (0, 1), (1, 0), (0, 1), (0, 1), (0, 0), (0, 0), (0, 1), (0, 0), (0, 0)&#93;<br>

</details>

<a id="case-65"></a>

<details><summary>C65 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;api&#95;mapping&#95;validation</summary>

- 设施自检：true；角色：—；场景标签：—
- 声明的原生种子：not recorded；回执未证明实际生效的原生种子。
- 未登记原生 DUT，不推定该用例获得原生执行证明。

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00024314085021615028 | not recorded |
| call | passed | 0.0009112241677939892 | not recorded |
| teardown | passed | 0.00021989294327795506 | not recorded |

</details>

<a id="case-66"></a>

<details><summary>C66 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;api&#95;offer&#95;accept&#95;response&#95;finish</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-65; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022463280940428376 | not recorded |
| call | passed | 0.00965072400867939 | not recorded |
| teardown | passed | 0.031031938968226314 | not recorded |

</details>

<a id="case-67"></a>

<details><summary>C67 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;api&#95;phase&#95;order&#95;enforced</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-66; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022866017883643508 | not recorded |
| call | passed | 0.0021236089523881674 | not recorded |
| teardown | passed | 0.030708960024639964 | not recorded |

</details>

<a id="case-68"></a>

<details><summary>C68 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;api&#95;rejects&#95;bad&#95;mapping&#95;and&#95;static</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：249614；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTAtomicsUnit; instance: main/dut-64; package: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit&#95;continue/ut&#95;project/dut/AtomicsUnit/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023565125884488225 | not recorded |
| call | passed | 0.0008580400608479977 | not recorded |
| teardown | passed | 0.03250252897851169 | not recorded |

</details>

### 运行来源与原始产物

- 记录的运行环境：python: /home/piyan/UCAgent-data-api/.venv/bin/python; toffee&#95;module: /home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.5.0; xcomm&#95;version: 2.1.0
- 记录的用例选择：keyword: ; markers: ; targets: tests
- 记录的退出码：1（不是硬件验收结论）
- 源码映射身份：files: 64; sha256: e9e0a62071bf3d5723ed59571f3c59ebfcc90f524a0acfe50ec53e6972966a83

回执和清单保留源码哈希与构建身份。请求种子或声明种子相同，不能证明不同版本的原生激励完全相同。

- [results/20261226T073149Z-f0b80a79/cases.json](../results/20261226T073149Z-f0b80a79/cases.json)
- [results/20261226T073149Z-f0b80a79/junit.xml](../results/20261226T073149Z-f0b80a79/junit.xml)
- [results/20261226T073149Z-f0b80a79/manifest.json](../results/20261226T073149Z-f0b80a79/manifest.json)
- [results/20261226T073149Z-f0b80a79/receipt.json](../results/20261226T073149Z-f0b80a79/receipt.json)
- [results/20261226T073149Z-f0b80a79/stderr.log](../results/20261226T073149Z-f0b80a79/stderr.log)
- [results/20261226T073149Z-f0b80a79/stdout.log](../results/20261226T073149Z-f0b80a79/stdout.log)

<!-- toffee-ut-summary:end -->
