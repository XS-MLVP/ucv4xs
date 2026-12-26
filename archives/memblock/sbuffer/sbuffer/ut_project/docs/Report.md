
# Sbuffer 单元验证报告

<!-- toffee-ut-summary:start -->

## ToffeeUT 验证结果

**交付状态：FAIL**

- 本轮运行：[results/20261226T071720Z-48d9bea6](../results/20261226T071720Z-48d9bea6)
- 全量选择：true；请求种子：431178
- 工作区说明：[README.md](../../README.md)
- 机器摘要：[delivery-summary.json](delivery-summary.json)

用例按 pytest 精确节点 ID 统计。功能候选的筛选标签不证明已实现或已检查。退出码为 0、覆盖点命中或流程完成都不代表 DUT 硬件验收通过。

| 用例范围 | 总数 | 原始结果 |
|---|---:|---|
| 全部用例 | 41 | FAIL: 2; PASS: 39 |
| 功能候选 | 35 | FAIL: 2; PASS: 33 |
| 设施自检 | 6 | PASS: 6 |

### FG / FC / CK 验证进度

FG：6；FC：21；CK：21 （FAIL: 2; UNCERTAIN: 19）。

**已比较：62 / 62 个计划项（100.00%）** · FAIL: 2; PASS: 60。每个矩阵项只计一次，失败项仍计入。

| FG | FC | CK | 检查内容 | 已比较 / 计划 | 结果 | Toffee 覆盖 | 失败 CASE |
|---|---|---|---|---:|---|---|---|
| FG-ENQ | FC-ENQ-01 | CK-ENQ-01 | 与独立按行/lane/字节模型逐字节比较；核对端口 1 未在端口 0 未 ready 时单独接受，且所有接受请求均已进入模型 | 2 / 2 | UNCERTAIN | [sbuffer.FC-ENQ-01 / accept&#95;pattern](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-ENQ | FC-ENQ-02 | CK-ENQ-02 | 独立模型按 ptag 活跃匹配规则维护行集合；核对 merge 不新增行且字节更新、同 ptag inflight 不覆盖在飞行；id 落在合法范围并匹配唯一活行 | 3 / 3 | UNCERTAIN | [sbuffer.FC-ENQ-02 / row&#95;action](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-ENQ | FC-ENQ-03 | CK-ENQ-03 | 独立模型按接受顺序应用端口 0 再端口 1（重叠字节端口 1 优先）；逐字节比较写入结果及未覆盖字节保留原模型值 | 3 / 3 | UNCERTAIN | [sbuffer.FC-ENQ-03 / dual&#95;port&#95;overlap](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-ENQ | FC-ENQ-04 | CK-ENQ-04 | 独立模型根据 addr&#91;5:4&#93;/mask/data/wline 计算行内容；逐字节核对 4 个 lane，wline 零 payload 按全行 64 字节比较；非零 wline 不作父块合法判据 | 2 / 2 | UNCERTAIN | [sbuffer.FC-ENQ-04 / lane&#95;selection](../results/20261226T071720Z-48d9bea6/coverage.html), [sbuffer.FC-ENQ-04 / wline&#95;mode](../results/20261226T071720Z-48d9bea6/coverage.html), [sbuffer.FC-ENQ-04 / write&#95;shape](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-ENQ | FC-ENQ-05 | CK-ENQ-05 | 独立模型计数 16 行满与释放；核对满时 insert ready=0、merge ready 仍可、sbFull 置 1（含寄存延迟）、释放后 ready 恢复且 sbFull 撤回 | 2 / 2 | UNCERTAIN | [sbuffer.FC-ENQ-05 / capacity&#95;event](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-ENQ | FC-ENQ-06 | CK-ENQ-06 | 独立模型预测跨 vtag merge 后行内容混合、行 vtag 仍为原 vtag、触发 drain 后阻塞新入队直至模型行集清空；核对写出 payload 与恢复接受 | 3 / 3 | UNCERTAIN | [sbuffer.FC-ENQ-06 / cross&#95;vtag&#95;merge](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-ENQ | FC-ENQ-07 | CK-ENQ-07 | 核对仅 x&#95;drain&#95;sbuffer 强制 ready=0；其他状态由模型容量/merge 条件决定 ready；端口 1 ready 始终依赖端口 0 ready | 2 / 2 | UNCERTAIN | [sbuffer.FC-ENQ-07 / ready&#95;by&#95;state](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-FLUSH | FC-FLUSH-01 | CK-FL-01 | 独立模型根据行集合、in&#95;valid、mshr&#95;store&#95;empty、sqempty 与一拍寄存预期逐拍比较三输出；核对复位值 0 与释放后首个上升沿更新 | 4 / 4 | UNCERTAIN | [sbuffer.FC-FLUSH-01 / empty&#95;flag&#95;gating](../results/20261226T071720Z-48d9bea6/coverage.html), [sbuffer.FC-FLUSH-01 / empty&#95;flag&#95;values](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-FLUSH | FC-FLUSH-02 | CK-FL-02 | 独立模型按 isCmo 选择 cmo&#95;empty 或 all&#95;empty 作为完成条件，预测写出所有活跃行后完成；比较排空期间写请求 payload 与结束后状态可接受 | 4 / 4 | UNCERTAIN | [sbuffer.FC-FLUSH-02 / flush&#95;completion](../results/20261226T071720Z-48d9bea6/coverage.html), [sbuffer.FC-FLUSH-02 / flush&#95;is&#95;cmo](../results/20261226T071720Z-48d9bea6/coverage.html), [sbuffer.FC-FLUSH-02 / flush&#95;sqempty](../results/20261226T071720Z-48d9bea6/coverage.html), [sbuffer.FC-FLUSH-02 / flush&#95;is&#95;cmo&#95;x&#95;sqempty](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-FLUSH | FC-FLUSH-03 | CK-FL-03 | 独立模型要求在仅 sbuffer 行集合清空后退出 drain，不依赖 mshr/sq；触发与恢复期间 ready 门控及 payload 正确；flush 叠加时按 x&#95;drain&#95;all 完成条件核对 | 4 / 4 | UNCERTAIN | [sbuffer.FC-FLUSH-03 / uarch&#95;drain&#95;event](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-FLUSH | FC-FLUSH-04 | CK-FL-04 | 独立模型按 ActiveCount/ValidCount 条件预测 eviction 启动（不预测 PLRU 槽序）；核对写出 payload 匹配、写后释放、阈值撤销后返回常规行为 | 4 / 4 | UNCERTAIN | [sbuffer.FC-FLUSH-04 / eviction&#95;trigger](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-FWD | FC-FWD-01 | CK-FWD-01 | 独立模型按行 vtag 匹配与 addr&#91;5:4&#93; lane 计算 mask/data，active 优先于 inflight；仅对 mask=1 字节数据比较；核对 s2 有效拍与无命中/无请求行为 | 3 / 3 | UNCERTAIN | [sbuffer.FC-FWD-01 / forward&#95;concurrency](../results/20261226T071720Z-48d9bea6/coverage.html), [sbuffer.FC-FWD-01 / forward&#95;hit](../results/20261226T071720Z-48d9bea6/coverage.html), [sbuffer.FC-FWD-01 / forward&#95;lane](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-FWD | FC-FWD-02 | CK-FWD-02 | 独立模型按 vtag&#95;match!=ptag&#95;match &amp;&amp; live &amp;&amp; !kill 预测 matchInvalid=1 与 drain 触发；一致/无命中/kill 预测 0；告警时转发 mask/data 仍按 vtag 匹配比对 | 4 / 4 | UNCERTAIN | [sbuffer.FC-FWD-02 / match&#95;invalid&#95;condition](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-RESET | FC-RESET-01 | CK-RST-01 | 独立模型复位即清空所有行/请求/mask；核对复位期间输出为 0、释放后首个上升沿空信号按条件置位、无旧请求/旧行命中、新写入正确且 data 残留字节从不比较 | 4 / 4 | UNCERTAIN | [sbuffer.FC-RESET-01 / async&#95;reset&#95;effect](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-RESET | FC-RESET-02 | CK-RST-02 | 仅核对本层可观察的取消结果（无旧行/旧请求/旧 mask）；在父块合同提供前不对已接受 store 的写回义务下 PASS 结论 | 1 / 1 | UNCERTAIN | [sbuffer.FC-RESET-02 / reset&#95;cancel&#95;observable](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-RESP | FC-RESP-01 | CK-RSP-01 | 独立模型从行集删除该行并清 mask；核对 hit&#95;resp 后 forward mask=0、无该行写请求、释放优先与同块等待解除、重新分配后新数据正确 | 3 / 3 | FAIL | [sbuffer.FC-RESP-01 / hit&#95;resp&#95;effect](../results/20261226T071720Z-48d9bea6/coverage.html) | [BUG-001-CASE-003](bugs/open/BUG-001-CASE-003-hit-resp-s0-race-reissues-released-row/report.md) |
| FG-RESP | FC-RESP-02 | CK-RSP-02 | 独立模型记录首次请求与重发请求 payload 完全一致、重发前无 hit&#95;resp 释放、重发次数与超时窗口符合配置；hit&#95;resp 后行撤销且无进一步请求 | 3 / 3 | FAIL | [sbuffer.FC-RESP-02 / replay&#95;effect](../results/20261226T071720Z-48d9bea6/coverage.html) | [BUG-002-CASE-003](bugs/open/BUG-002-CASE-003-second-replay-resp-fails-to-reset-count/report.md) |
| FG-WRITE | FC-WRITE-01 | CK-WR-01 | 独立模型预测触发条件成立后必须出现写出、候选行必须为合法活跃行且 payload 匹配；核对多条件优先级产生正确的行集合与顺序约束（不预测 PLRU 槽号） | 4 / 4 | UNCERTAIN | [sbuffer.FC-WRITE-01 / write&#95;priority](../results/20261226T071720Z-48d9bea6/coverage.html), [sbuffer.FC-WRITE-01 / write&#95;trigger](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-WRITE | FC-WRITE-02 | CK-WR-02 | 逐字节比较 512b data/64b mask、行对齐 addr/vaddr；id 在 0..15 且对应唯一内容匹配活行、非 inflight；背压期间 payload/id 不漂移；无重复在途行请求 | 3 / 3 | UNCERTAIN | [sbuffer.FC-WRITE-02 / block&#95;relation](../results/20261226T071720Z-48d9bea6/coverage.html), [sbuffer.FC-WRITE-02 / payload&#95;shape](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-WRITE | FC-WRITE-03 | CK-WR-03 | 独立模型跟踪每 ptag inflight 状态，断言旧 hit&#95;resp 前同 ptag 不出新请求、hit&#95;resp 后新行才可写出且 payload 与模型一致 | 2 / 2 | UNCERTAIN | [sbuffer.FC-WRITE-03 / same&#95;block&#95;serial](../results/20261226T071720Z-48d9bea6/coverage.html) | — |
| FG-WRITE | FC-WRITE-04 | CK-WR-04 | 独立模型要求 fire 的 payload 包含此前全部已接受写入；检查背压稳定性并记录 valid 撤销是否发生以关闭接口合同问题 | 2 / 2 | UNCERTAIN | [sbuffer.FC-WRITE-04 / backpressure&#95;behavior](../results/20261226T071720Z-48d9bea6/coverage.html) | — |

<details><summary>CK-ENQ-01 · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ENQ-01 | M-ENQ-01-SINGLE | 单端口与双端口 valid&amp;&amp;ready 接受请求按 ptag/vtag/lane 写入并在 forward/dcache.req 读回正确字节 | planned | [C1](#case-1): PASS, [C2](#case-2): PASS, [C13](#case-13): PASS |
| S-ENQ-01 | M-ENQ-01-PORT1-DEP | 端口 0 ready=0 时端口 1 ready=0，端口 1 不单独被接受 | planned | [C3](#case-3): PASS |

</details>

<details><summary>CK-ENQ-02 · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ENQ-02 | M-ENQ-02-MERGE | 同 ptag 活跃行 merge 不新增行且目标字节按 mask/data 更新 | planned | [C14](#case-14): PASS, [C20](#case-20): PASS |
| S-ENQ-02 | M-ENQ-02-INSERT | 新 ptag 请求 insert 分配新行且写出 id 合法唯一匹配活行 | planned | [C20](#case-20): PASS |
| S-ENQ-02 | M-ENQ-02-INFLIGHT | 同 ptag inflight 存在时新请求不 merge 覆盖在飞行而按新行/非合并处理 | planned | [C14](#case-14): PASS, [C20](#case-20): PASS |

</details>

<details><summary>CK-ENQ-03 · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ENQ-03 | M-ENQ-03-DIFF-PTAG | 同拍异 ptag 两路各自 insert/merge 且行内容独立 | planned | [C15](#case-15): PASS, [C21](#case-21): PASS |
| S-ENQ-03 | M-ENQ-03-OVERLAP | 同拍同 ptag 同 lane 重叠字节端口 1 覆盖端口 0，未覆盖字节保留 | planned | [C15](#case-15): PASS, [C21](#case-21): PASS |
| S-ENQ-03 | M-ENQ-03-DIFF-LANE | 同拍同 ptag 不同 lane 或非重叠字节两路均保留 | planned | [C21](#case-21): PASS |

</details>

<details><summary>CK-ENQ-04 · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ENQ-04 | M-ENQ-04-LANE-MASK | addr&#91;5:4&#93; 选 lane、mask 位选字节、addr&#91;3:0&#93; 不改变结果，逐字节匹配 | planned | [C16](#case-16): PASS, [C22](#case-22): PASS |
| S-ENQ-04 | M-ENQ-04-WLINE-ZERO | wline=1 零 payload 写满 4 lane 全 0 且整行 64-bit mask 全 1 | planned | [C16](#case-16): PASS, [C22](#case-22): PASS |
| S-ENQ-04-NZ | M-ENQ-04-WLINE-NZ | 非零 wline payload 仅模块能力观察，不纳入父块合法判据 | out-of-domain: 父块合法域仅 cbo.zero 零 payload 为未签核推断，缺 StoreQueue 合同；出域由 StoreQueue owner 承接。 | — |

</details>

<details><summary>CK-ENQ-05 · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ENQ-05 | M-ENQ-05-FULL | 16 行满时 sbFull 置 1、新 ptag insert ready=0、命中活跃行 merge 仍可接受 | planned | [C23](#case-23): PASS |
| S-ENQ-05 | M-ENQ-05-RESTORE | hit&#95;resp 释放后容量恢复、insert 重新接受且 sbFull 经寄存延迟撤回 | planned | [C23](#case-23): PASS |

</details>

<details><summary>CK-ENQ-06 · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ENQ-06 | M-ENQ-06-DRAIN | 跨 vtag merge 后经寄存延迟进入 drain 并阻塞新入队 ready=0 | planned | [C24](#case-24): PASS |
| S-ENQ-06 | M-ENQ-06-VTAG-PRESERVE | 跨 vtag merge 后写出 vaddr 保持原行 vtag 且 data/mask 含合并字节 | planned | [C24](#case-24): PASS |
| S-ENQ-06 | M-ENQ-06-RECOVER | 所有行 hit&#95;resp 释放后行集清空并恢复接受新请求 | planned | [C24](#case-24): PASS |

</details>

<details><summary>CK-ENQ-07 · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ENQ-07 | M-ENQ-07-IDLE-REPLACE | x&#95;idle/x&#95;replace/x&#95;drain&#95;all 中 ready 由容量/merge 条件决定而非强制 0 | planned | [C25](#case-25): PASS |
| S-ENQ-07 | M-ENQ-07-DRAIN-SBUF | x&#95;drain&#95;sbuffer 中 insert 与 merge 均 ready=0，恢复后重新接受 | planned | [C25](#case-25): PASS |

</details>

<details><summary>CK-FL-01 · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FL-01 | M-FL-01-EMPTY-DELAY | sbempty/flush.empty/sbFull 按组合条件一拍寄存更新且复位值为 0 | planned | [C26](#case-26): PASS |
| S-FL-01 | M-FL-01-REQ-GATE | 未被接受的 in.req.valid 阻止 cmo&#95;empty 进而阻止 sbempty/flush.empty | planned | [C26](#case-26): PASS |
| S-FL-01 | M-FL-01-SQ-SPLIT | sqempty 只影响 flush.empty，不直接影响 sbempty | planned | [C26](#case-26): PASS |
| S-FL-01 | M-FL-01-FULL | ValidCount==16 时 sbFull 置 1 并在释放后延迟撤回 | planned | [C26](#case-26): PASS |

</details>

<details><summary>CK-FL-02 · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FL-02 | M-FL-02-CMO | isCmo=1 在 sqempty=0 时按 cmo&#95;empty 完成 flush 并返回 idle | planned | [C27](#case-27): PASS |
| S-FL-02 | M-FL-02-NORMAL | isCmo=0 要求 all&#95;empty（含 sqempty=1）才完成 flush | planned | [C27](#case-27): PASS |
| S-FL-02 | M-FL-02-PULSE | flush.valid 单拍脉冲足以排空全部活跃行，完成判定不依赖当拍保持 | planned | [C27](#case-27): PASS |
| S-FL-02 | M-FL-02-PRIORITY | flush.valid 与 uarch drain/eviction 同时满足时进入 x&#95;drain&#95;all | planned | [C27](#case-27): PASS |

</details>

<details><summary>CK-FL-03 · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FL-03 | M-FL-03-ENTER | 两种 mismatch 触发源进入 x&#95;drain&#95;sbuffer 后 ready=0 并按行写出 | planned | [C28](#case-28): PASS |
| S-FL-03 | M-FL-03-MSHR-SQ | mshr&#95;store&#95;empty=0 或 sqempty=0 时仅本层行集清空即可退出 drain | planned | [C28](#case-28): PASS |
| S-FL-03 | M-FL-03-EXIT | 所有行 hit&#95;resp 后返回 idle 并恢复接受新请求 | planned | [C28](#case-28): PASS |
| S-FL-03 | M-FL-03-FLUSH-UPGRADE | drain&#95;sbuffer 期间 flush.valid 转 x&#95;drain&#95;all 并按 isCmo 条件完成 | planned | [C28](#case-28): PASS |

</details>

<details><summary>CK-FL-04 · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FL-04 | M-FL-04-THRESHOLD | ActiveCount 达 9（force&#95;write=1 为 8）/15 或 ValidCount==16 触发 eviction | planned | [C29](#case-29): PASS |
| S-FL-04 | M-FL-04-FORCE-SHIFT | force&#95;write 切换仅改变 eviction 触发阈值，写出 payload 正确性不变 | planned | [C29](#case-29): PASS |
| S-FL-04 | M-FL-04-PAYLOAD | x&#95;replace 写出 data/mask/id 匹配模型且不预测 PLRU 槽序 | planned | [C29](#case-29): PASS |
| S-FL-04 | M-FL-04-RECOVER | 响应释放后 do&#95;eviction 撤销并返回常规 idle 行为 | planned | [C29](#case-29): PASS |

</details>

<details><summary>CK-FWD-01 · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FWD-01 | M-FWD-01-TIMING | 三路 s0 在 T、s1 在 T+1、s2Resp.valid 在 T+2 独立有效且无 ready 背压 | planned | [C17](#case-17): PASS, [C30](#case-30): PASS |
| S-FWD-01 | M-FWD-01-LANE-DATA | 按 s1 paddr addr&#91;5:4&#93; 选 lane、vtag 匹配活跃优先，mask=1 字节 forwardData 与模型一致 | planned | [C10](#case-10): PASS, [C11](#case-11): PASS, [C17](#case-17): PASS, [C30](#case-30): PASS |
| S-FWD-01 | M-FWD-01-NOHIT | 无命中时 forwardMask=0 且 forwardData 不比较 | planned | [C17](#case-17): PASS, [C30](#case-30): PASS |
| S-FWD-01-AMBIG | M-FWD-01-AMBIG | 多活行同 vtag 命中时无行身份端口且唯一性前提未确认，端口无法归因 | gap: OBS-08：forward 无行身份输出，多行同 vtag 命中的父块唯一性前提缺 Load 合同；需 Load 合同或允许内部核对后关闭。 | — |

</details>

<details><summary>CK-FWD-02 · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FWD-02 | M-FWD-02-MATCHINV | 有效/在飞行 vtag 与 ptag 单向不一致且 kill=0 时 s2Resp.matchInvalid=1 | planned | [C31](#case-31): PASS |
| S-FWD-02 | M-FWD-02-KILL | s1Kill=1 抑制 matchInvalid 与 drain 触发 | planned | [C31](#case-31): PASS |
| S-FWD-02 | M-FWD-02-DATA-ALERT | matchInvalid=1 时 forwardMask/forwardData 仍按 vtag 命中返回 | planned | [C31](#case-31): PASS |
| S-FWD-02 | M-FWD-02-DRAIN | 未 kill 不一致经寄存延迟触发 drain、阻塞入队并排空后恢复 | planned | [C31](#case-31): PASS |
| S-FWD-02-REACHABLE | M-FWD-02-REACHABLE | 标签单向不一致激励的父块可达性与合法来源未确认 | gap: 缺 Load/TLB 时序与父块标签一致性合同，无法确认单向不一致为父块可达合法激励；当前仅按接口时序构造观察，不作为父块可达信用。 | — |

</details>

<details><summary>CK-RST-01 · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RST-01 | M-RST-01-ASYNC | 异步 reset 立即清零状态与输出，期间 sbempty/flush.empty/sbFull=0 且无 dcache.req.valid | planned | [C35](#case-35): PASS |
| S-RST-01 | M-RST-01-STALE | 释放后旧行/旧请求/旧 mask 不可见且旧地址 forwardMask=0 | planned | [C35](#case-35): PASS |
| S-RST-01 | M-RST-01-RECOVER | 释放后首沿空信号按条件置位且新 store 写入正确，未初始化 data 字节不比较 | planned | [C35](#case-35): PASS |
| S-RST-01 | M-RST-01-MASK | mask 归零立即屏蔽旧字节，跨复位仅比较有效 mask 字节 | planned | [C35](#case-35): PASS |

</details>

<details><summary>CK-RST-02 · PASS: 1</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RST-02-LOCAL | M-RST-02-LOCAL | 有在途行/写请求时复位后端口无旧行/旧请求/旧 mask 可观察 | planned | [C36](#case-36): PASS |
| S-RST-02-OWNER | M-RST-02-OWNER | 已接受未写回 store 的父块取消/写回义务无法由本层证明 | gap: FC-RESET-02 为 open，缺 MemBlock/DCache 复位取消合同与在途状态约定；需取得合同并补成对实验后关闭。 | — |

</details>

<details><summary>CK-RSP-01 · FAIL: 1; PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RSP-01 | M-RSP-01-RELEASE | hit&#95;resp 后该行不再被写请求/forward 命中且 mask 清零后旧字节不可见 | planned | [C32](#case-32): PASS |
| S-RSP-01 | M-RSP-01-S0-RACE | hit&#95;resp 与新 s0 候选同拍竞争时释放优先，已释放行不被同拍重发 | planned | [C32](#case-32): FAIL |
| S-RSP-01 | M-RSP-01-REALLOC | 同块等待标志清除、槽可重新分配并写入新数据且新数据正确可见 | planned | [C32](#case-32): PASS |

</details>

<details><summary>CK-RSP-02 · FAIL: 1; PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RSP-02 | M-RSP-02-RESEND | replay&#95;resp 后有限窗口内经 s0/s1 重发同 id/addr/vaddr/data/mask 写请求 | planned | [C34](#case-34): PASS |
| S-RSP-02 | M-RSP-02-COUNT-RESET | 等待期间再次 replay&#95;resp 清零计数并重置重发窗口 | planned | [C34](#case-34): FAIL |
| S-RSP-02 | M-RSP-02-HIT-RELEASE | hit&#95;resp 释放后无进一步重发且行撤销 | planned | [C33](#case-33): PASS |
| S-RSP-02-WINDOW | M-RSP-02-WINDOW | 重发等待精确拍数口径（约 16 拍相位）未由独立合同确认 | gap: SbufferReplayDelayCycles=16 的拍数起止相位仅在 RTL 推断；active 场景核对有限窗口与 payload 一致，精确相位待 DCache 重放合同确认后关闭。 | — |

</details>

<details><summary>CK-WR-01 · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WR-01 | M-WR-01-TIMEOUT | 活跃行 cohCount 达 sbufferTimeout 后触发该行写请求 | planned | [C38](#case-38): PASS |
| S-WR-01 | M-WR-01-PRIO-REPLAY | 多条件同时成立时 replay timeout 候选优先于 drain、超时与替换 | planned | [C37](#case-37): PASS, [C38](#case-38): PASS |
| S-WR-01 | M-WR-01-PRIO-DRAIN | need&#95;drain 下选最低活跃行并优先于 coh timeout 与 eviction | planned | [C37](#case-37): PASS, [C38](#case-38): PASS |
| S-WR-01 | M-WR-01-EVICT | 容量替换候选写出活跃行且 payload 匹配模型，不预测 PLRU 槽号 | planned | [C38](#case-38): PASS |
| S-WR-01-RANGE | M-WR-01-TIMEOUT-RANGE | sbufferTimeout 合法范围与默认值边界未确认，不宣称超范围行为 | gap: 缺 CSR 寄存器规格确认 sbufferTimeout 合法范围与默认值；active 场景只按选定典型值/小值推断比较，取得 CSR 合同后补边界。 | — |

</details>

<details><summary>CK-WR-02 · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WR-02 | M-WR-02-PAYLOAD | fire 沿 512b data/64b mask 与独立行模型逐字节匹配，仅比较模型有效字节 | planned | [C10](#case-10): PASS, [C11](#case-11): PASS, [C12](#case-12): PASS, [C18](#case-18): PASS, [C39](#case-39): PASS |
| S-WR-02 | M-WR-02-ADDR-ID | addr/vaddr 行对齐、id&#91;5:4&#93;=0 且低 4 位对应唯一内容匹配活行且非 inflight | planned | [C18](#case-18): PASS, [C39](#case-39): PASS |
| S-WR-02 | M-WR-02-NO-DUP | 同一活行在 inflight 期间不重复出现第二条写请求 | planned | [C18](#case-18): PASS, [C39](#case-39): PASS |

</details>

<details><summary>CK-WR-03 · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WR-03 | M-WR-03-ACCEPT-ALLOC | 旧同块写请求 inflight 时同 ptag 新 store 仍被接受并分配新行 | planned | [C40](#case-40): PASS |
| S-WR-03 | M-WR-03-SERIAL | 旧 hit&#95;resp 前同 ptag 新行不发出写请求；hit&#95;resp 后才写出且 payload 正确 | planned | [C40](#case-40): PASS |

</details>

<details><summary>CK-WR-04 · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-WR-04 | M-WR-04-READY-HOLD | ready=0 非冲突背压期间 dcache.req valid 保持且 payload/id 稳定直到 fire | planned | [C19](#case-19): PASS, [C41](#case-41): PASS |
| S-WR-04 | M-WR-04-CONFLICT | 冲突窗口内 fire 写出 payload 包含此前全部已接受字节而不含未接受或残留旧字节 | planned | [C19](#case-19): PASS, [C41](#case-41): PASS |
| S-WR-04-VALID | M-WR-04-VALID-OPEN | blockDcacheWrite 冲突窗口内 ready=0 时 valid 撤销是否合法未确认 | gap: 缺 DCache 写请求 ready/valid 握手稳定性合同，无法判定冲突窗口 valid 撤销是否合法；当前只记录观察，取得合同后关闭。 | — |

</details>

### 验证范围与证据缺口

- 依据未确认的需求: FC-ENQ-01, FC-ENQ-02, FC-ENQ-03, FC-ENQ-04, FC-ENQ-05, FC-ENQ-06, FC-ENQ-07, FC-WRITE-01, FC-WRITE-02, FC-WRITE-03, FC-WRITE-04, FC-RESP-01, FC-RESP-02, FC-FLUSH-01, FC-FLUSH-02, FC-FLUSH-03, FC-FLUSH-04, FC-FWD-01, FC-FWD-02, FC-RESET-01, FC-RESET-02
- 范围排除项: S-ENQ-04-NZ, S-RST-02-OWNER, S-WR-01-RANGE, S-WR-04-VALID, S-RSP-02-WINDOW, S-FWD-01-AMBIG, S-FWD-02-REACHABLE, static:S-REPLAY-RESET-PRIORITY, static:S-STALE-REPLAY-STATE, static:S-DRAINALL-LIVE-ISCMO, static:S-DUAL-PORT-VTAG-ALIAS, static:S-BACKPRESSURE-VALID-DROP, static:S-FORWARD-SAME-CYCLE-STORE, static:S-MEMBLOCK-FLUSH-EXCLUSION, static:S-RESP-ID-HIGH-BITS
- 静态检查候选: id: S-REPLAY-RESET-PRIORITY; source: Sbuffer/Sbuffer.scala; status: unconfirmed, id: S-STALE-REPLAY-STATE; source: Sbuffer/Sbuffer.sv; status: unconfirmed, id: S-DRAINALL-LIVE-ISCMO; source: Sbuffer/Sbuffer.scala; status: unconfirmed, id: S-DUAL-PORT-VTAG-ALIAS; source: Sbuffer/Sbuffer.scala; status: unconfirmed, id: S-BACKPRESSURE-VALID-DROP; source: Sbuffer/Sbuffer.sv; status: unconfirmed, id: S-FORWARD-SAME-CYCLE-STORE; source: Sbuffer/Sbuffer.scala; status: unconfirmed, id: S-MEMBLOCK-FLUSH-EXCLUSION; source: Sbuffer/MemBlock.scala; status: out-of-domain, id: S-RESP-ID-HIGH-BITS; source: Sbuffer/Sbuffer.sv; status: out-of-domain

Toffee 功能覆盖率：100.00%。覆盖检查达标：true。原生覆盖是否必需：true；审阅状态：complete。

| 原生指标 | 采集状态 | 命中 / 总数 | 零命中点 | 原始覆盖率 | 有效覆盖率 | 有依据排除 | 可选缺口 | 目标 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 行覆盖 | collected | 10938 / 12345 | 1407 | 88.60% | 100.00% | 1407 | 0 | 99% (met) |
| 分支覆盖 | collected | 2405 / 2408 | 3 | 99.88% | 100.00% | 3 | 0 | 99% (met) |
| 翻转覆盖 | collected | 42600 / 42854 | 254 | 99.41% | 99.47% | 28 | 226 | 90% (met) |

覆盖率产物：[results/20261226T071720Z-48d9bea6/functional-coverage.json](../results/20261226T071720Z-48d9bea6/functional-coverage.json)；[results/20261226T071720Z-48d9bea6/coverage.html](../results/20261226T071720Z-48d9bea6/coverage.html)；[results/20261226T071720Z-48d9bea6/native/908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8/coverage.dat](../results/20261226T071720Z-48d9bea6/native/908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8/coverage.dat)

### 场景与用例追溯

每行对应一个计划合同。关联项是带场景标签且 call 阶段通过或失败的非自检用例，并不证明 DUT 已原生执行或检查了每个字段。原始用例结果不等于需求结论，同一用例可关联多个场景。

维护中的合同：[设计规格](spec/design/Sbuffer.md)；[验证计划](spec/verification/Sbuffer.md)；[人工审阅](reviews)。

| 场景 | 需求 / 依据 | 来源 | 范围 / 原因 | call 阶段用例 | 原始结果 |
|---|---|---|---|---|---|
| S-ENQ-01 | FC-ENQ-01 / inferred | [Sbuffer/Sbuffer.sv](../../Sbuffer/Sbuffer.sv) | active | [C1](#case-1), [C3](#case-3), [C2](#case-2), [C13](#case-13) | PASS: 4 |
| S-ENQ-02 | FC-ENQ-02 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C11](#case-11), [C14](#case-14), [C20](#case-20) | PASS: 3 |
| S-ENQ-03 | FC-ENQ-03 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C15](#case-15), [C21](#case-21) | PASS: 2 |
| S-ENQ-04 | FC-ENQ-04 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C10](#case-10), [C16](#case-16), [C22](#case-22) | PASS: 3 |
| S-ENQ-04-NZ | FC-ENQ-04 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | out-of-domain / 生成端口可驱动非零 wline，但父块合法域据未签核文档仅 cbo.zero 零 payload；缺少已签核 StoreQueue 合同，按出域记录，不作为本层必测通过证据。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-ENQ-05 | FC-ENQ-05 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C23](#case-23) | PASS: 1 |
| S-ENQ-06 | FC-ENQ-06 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C24](#case-24) | PASS: 1 |
| S-ENQ-07 | FC-ENQ-07 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C25](#case-25) | PASS: 1 |
| S-FL-01 | FC-FLUSH-01 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C26](#case-26) | PASS: 1 |
| S-FL-02 | FC-FLUSH-02 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C27](#case-27) | PASS: 1 |
| S-FL-03 | FC-FLUSH-03 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C28](#case-28) | PASS: 1 |
| S-FL-04 | FC-FLUSH-04 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C29](#case-29) | PASS: 1 |
| S-FWD-01 | FC-FWD-01 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C10](#case-10), [C11](#case-11), [C17](#case-17), [C30](#case-30) | PASS: 4 |
| S-FWD-01-AMBIG | FC-FWD-01 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | deferred / OBS-08：forward 无行身份输出，多行同 vtag 命中的父块唯一性前提缺 Load 合同。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-FWD-02 | FC-FWD-02 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C31](#case-31) | PASS: 1 |
| S-FWD-02-REACHABLE | FC-FWD-02 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | deferred / 缺 Load/TLB 时序与父块标签一致性合同，无法确认单向不一致为父块可达合法激励；当前仅按接口时序构造观察。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-RSP-01 | FC-RESP-01 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C32](#case-32) | FAIL: 1 |
| S-RSP-02 | FC-RESP-02 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C12](#case-12), [C34](#case-34), [C33](#case-33) | FAIL: 1; PASS: 2 |
| S-RSP-02-WINDOW | FC-RESP-02 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | deferred / SbufferReplayDelayCycles=16 的拍数起止相位仅在 RTL 推断；active 场景只核对有限窗口与 payload 一致。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-RST-01 | FC-RESET-01 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C35](#case-35) | PASS: 1 |
| S-RST-02-LOCAL | FC-RESET-02 / open | [pending-owner-confirmation](../../pending-owner-confirmation) | active | [C36](#case-36) | PASS: 1 |
| S-RST-02-OWNER | FC-RESET-02 / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / 缺父块复位取消合同：无法确认已接受未写回 store 的取消边界及与 DCache 在途请求的关系；由 MemBlock/DCache owner 承接。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-WR-01 | FC-WRITE-01 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C38](#case-38), [C37](#case-37) | PASS: 2 |
| S-WR-01-RANGE | FC-WRITE-01 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | deferred / 缺 CSR 寄存器规格确认 sbufferTimeout 合法范围与默认值；M-WR-01-TIMEOUT-RANGE 保留 gap，不宣称超范围行为。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-WR-02 | FC-WRITE-02 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C10](#case-10), [C11](#case-11), [C12](#case-12), [C18](#case-18), [C39](#case-39) | PASS: 5 |
| S-WR-03 | FC-WRITE-03 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C40](#case-40) | PASS: 1 |
| S-WR-04 | FC-WRITE-04 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | active | [C19](#case-19), [C41](#case-41) | PASS: 2 |
| S-WR-04-VALID | FC-WRITE-04 / inferred | [Sbuffer/Sbuffer.scala](../../Sbuffer/Sbuffer.scala) | deferred / 缺 DCache 写请求 ready/valid 握手稳定性合同，无法判定冲突窗口 valid 撤销是否合法；当前只记录观察。 | 没有记录到匹配的 call 阶段候选用例 | — |

### Bug 与逐例问题记录

失败用例数：2；本轮问题记录数：2。

BUG 编号用于归组疑似相关用例，共用 BUG 编号不代表根因已经确认，也不能作为独立根因数量。当前每个失败节点 ID 都对应一份 open CASE 报告。

| 问题报告 | BUG / CASE | 分类 | 状态 | 来源需求 | 用例 |
|---|---|---|---|---|---|
| [docs/bugs/open/BUG-001-CASE-003-hit-resp-s0-race-reissues-released-row/report.md](bugs/open/BUG-001-CASE-003-hit-resp-s0-race-reissues-released-row/report.md) | 001 / 003 | unconfirmed | open | FC-RESP-01 | [C32](#case-32) |
| [docs/bugs/open/BUG-002-CASE-003-second-replay-resp-fails-to-reset-count/report.md](bugs/open/BUG-002-CASE-003-second-replay-resp-fails-to-reset-count/report.md) | 002 / 003 | unconfirmed | open | FC-RESP-02 | [C34](#case-34) |

### 逐例运行详情

按精确 nodeid 在 [cases.json](../results/20261226T071720Z-48d9bea6/cases.json) 中查看完整阶段字段、采集文本和截断计数。场景标签引用上方计划合同。本轮回执不证明实现状态、判据独立性、激励已接受或逐 UID 义务已完成。采集消息不会被解析为比较、完成状态或有效种子证据。波形链接也不证明波形已分析或文件仍可用。

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;enqueue&#95;single&#95;transaction</summary>

- 设施自检：false；角色：api；场景标签：S-ENQ-01
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-0.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-0.fst)；DUT：class: DUTSbuffer; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21299024601466954 | not recorded |
| call | passed | 0.019394828006625175 | not recorded |
| teardown | passed | 0.31115604494698346 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api.py::test&#95;port1&#95;only&#95;enqueue&#95;and&#95;write</summary>

- 设施自检：false；角色：api；场景标签：S-ENQ-01
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-2.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-2.fst)；DUT：class: DUTSbuffer; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16467949212528765 | not recorded |
| call | passed | 0.018501601181924343 | not recorded |
| teardown | passed | 0.29515588702633977 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api.py::test&#95;port1&#95;ready&#95;depends&#95;on&#95;port0&#95;ready</summary>

- 设施自检：false；角色：api；场景标签：S-ENQ-01
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-1.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-1.fst)；DUT：class: DUTSbuffer; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1658722390420735 | not recorded |
| call | passed | 0.10270362114533782 | not recorded |
| teardown | passed | 0.30403912090696394 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;env&#95;evaluate.py::test&#95;api&#95;four&#95;phase&#95;contract&#95;and&#95;validation</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-4; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1752788450103253 | not recorded |
| call | passed | 0.022319104988127947 | not recorded |
| teardown | passed | 0.3283435560297221 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;env&#95;evaluate.py::test&#95;auxiliary&#95;coverage&#95;hits&#95;and&#95;comparison&#95;stays&#95;independent</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：not recorded；回执未证明实际生效的原生种子。
- 未登记原生 DUT，不推定该用例获得原生执行证明。

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002536471001803875 | not recorded |
| call | passed | 0.0007689290214329958 | not recorded |
| teardown | passed | 0.0002735559828579426 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;env&#95;evaluate.py::test&#95;checker&#95;accepts&#95;known&#95;good&#95;and&#95;rejects&#95;single&#95;field&#95;error</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：not recorded；回执未证明实际生效的原生种子。
- 未登记原生 DUT，不推定该用例获得原生执行证明。

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00018376391381025314 | not recorded |
| call | passed | 0.0010214799549430609 | not recorded |
| teardown | passed | 0.0002051901537925005 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;env&#95;evaluate.py::test&#95;checker&#95;trimmed&#95;width&#95;compares&#95;readable&#95;bits&#95;and&#95;reports&#95;gap</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：not recorded；回执未证明实际生效的原生种子。
- 未登记原生 DUT，不推定该用例获得原生执行证明。

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001110290177166462 | not recorded |
| call | passed | 0.00040909810923039913 | not recorded |
| teardown | passed | 0.00044654100202023983 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;env&#95;evaluate.py::test&#95;checker&#95;width&#95;report&#95;and&#95;flags&#95;negative&#95;control</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：not recorded；回执未证明实际生效的原生种子。
- 未登记原生 DUT，不推定该用例获得原生执行证明。

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010024989023804665 | not recorded |
| call | passed | 0.00044172885827720165 | not recorded |
| teardown | passed | 0.00019351299852132797 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;env&#95;evaluate.py::test&#95;env&#95;binding&#95;reset&#95;sample&#95;and&#95;monitor&#95;chain</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-3; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.15724111488088965 | not recorded |
| call | passed | 0.02146517508663237 | not recorded |
| teardown | passed | 0.29809549590572715 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;native&#95;coverage&#95;closure.py::test&#95;native&#95;coverage&#95;data&#95;forward&#95;mask&#95;all&#95;rows</summary>

- 设施自检：false；角色：—；场景标签：S-ENQ-04, S-FWD-01, S-WR-02
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-5.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-5.fst)；DUT：class: DUTSbuffer; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1681405061390251 | not recorded |
| call | passed | 1.1208055489696562 | not recorded |
| teardown | passed | 0.33616445399820805 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;native&#95;coverage&#95;closure.py::test&#95;native&#95;coverage&#95;port1&#95;alloc&#95;and&#95;sameblock&#95;all&#95;rows</summary>

- 设施自检：false；角色：—；场景标签：S-ENQ-02, S-FWD-01, S-WR-02
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-6.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-6.fst)；DUT：class: DUTSbuffer; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16965400613844395 | not recorded |
| call | passed | 2.571422467008233 | not recorded |
| teardown | passed | 0.31828248407691717 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;native&#95;coverage&#95;closure.py::test&#95;native&#95;coverage&#95;replay&#95;count&#95;all&#95;rows</summary>

- 设施自检：false；角色：—；场景标签：S-RSP-02, S-WR-02
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-7.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-7.fst)；DUT：class: DUTSbuffer; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1650819149799645 | not recorded |
| call | passed | 0.7311824481002986 | not recorded |
| teardown | passed | 0.29877741704694927 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;enq&#95;01&#95;payload&#95;and&#95;port&#95;patterns</summary>

- 设施自检：false；角色：random；场景标签：S-ENQ-01
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-8.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-8.fst)；DUT：class: DUTSbuffer; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1656110449694097 | not recorded |
| call | passed | 0.04920847713947296 | not recorded |
| teardown | passed | 0.30227928212843835 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：174/174；采集时截断：false）：seed=431178 scenario=S-ENQ-01 count=4<br>port=1 accepted ptag=0x32e lane=0<br>port=1 accepted ptag=0x39b lane=2<br>port=1 accepted ptag=0x388 lane=1<br>port=1 accepted ptag=0x32a lane=2<br>

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;enq&#95;02&#95;merge&#95;insert&#95;inflight</summary>

- 设施自检：false；角色：random；场景标签：S-ENQ-02
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-9.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-9.fst)；DUT：class: DUTSbuffer; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16510726395063102 | not recorded |
| call | passed | 0.061329239048063755 | not recorded |
| teardown | passed | 0.3066941238939762 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：133/133；采集时截断：false）：seed=431178 scenario=S-ENQ-02 rows=2 keys=&#91;(1326, 1583), (1479, 1652)&#93;<br>seed=431178 inflight ptag=0x604 old&#95;vtag=0x6d3 new&#95;vtag=0x6d6<br>

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;enq&#95;03&#95;dual&#95;port&#95;overlap</summary>

- 设施自检：false；角色：random；场景标签：S-ENQ-03
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-10.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-10.fst)；DUT：class: DUTSbuffer; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16541522508487105 | not recorded |
| call | passed | 0.05740168201737106 | not recorded |
| teardown | passed | 0.3062591969501227 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：161/161；采集时截断：false）：seed=431178 scenario=S-ENQ-03 round=0 relation=different&#95;ptag ptag=0x5af vtag=0x697<br>seed=431178 scenario=S-ENQ-03 round=1 relation=overlap ptag=0x5f4 vtag=0x6e4<br>

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;enq&#95;04&#95;lane&#95;mask&#95;and&#95;wline</summary>

- 设施自检：false；角色：random；场景标签：S-ENQ-04
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-11.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-11.fst)；DUT：class: DUTSbuffer; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16593005997128785 | not recorded |
| call | passed | 0.053943780018016696 | not recorded |
| teardown | passed | 0.29875645390711725 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：66/66；采集时截断：false）：seed=431178 scenario=S-ENQ-04 rows=5 fwd&#95;row=(0x7d8,0x8aa) lane=1<br>

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;fwd&#95;01&#95;forward&#95;queries</summary>

- 设施自检：false；角色：random；场景标签：S-FWD-01
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-14.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-14.fst)；DUT：class: DUTSbuffer; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16629943903535604 | not recorded |
| call | passed | 0.06094046286307275 | not recorded |
| teardown | passed | 0.2964709629304707 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：262/262；采集时截断：false）：seed=431178 scenario=S-FWD-01 rows=2 keys=&#91;(2862, 3119), (2963, 3244)&#93;<br>seed=431178 scenario=S-FWD-01 round=0 hits=&#91;True, True, False&#93;<br>seed=431178 scenario=S-FWD-01 round=1 hits=&#91;False, False, True&#93;<br>seed=431178 scenario=S-FWD-01 round=2 hits=&#91;False, True, False&#93;<br>

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;wr&#95;02&#95;payload&#95;and&#95;backpressure</summary>

- 设施自检：false；角色：random；场景标签：S-WR-02
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-12.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-12.fst)；DUT：class: DUTSbuffer; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1664065809454769 | not recorded |
| call | passed | 0.051589421927928925 | not recorded |
| teardown | passed | 0.2946765290107578 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：58/58；采集时截断：false）：seed=431178 scenario=S-WR-02 rows=3 backpressure&#95;cycles=2<br>

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;wr&#95;04&#95;backpressure&#95;and&#95;conflict</summary>

- 设施自检：false；角色：random；场景标签：S-WR-04
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-13.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-13.fst)；DUT：class: DUTSbuffer; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16533155902288854 | not recorded |
| call | passed | 0.07165723200887442 | not recorded |
| teardown | passed | 0.2954792007803917 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：67/67；采集时截断：false）：seed=431178 scenario=S-WR-04 hold=3 conflict&#95;ptag=0xa85 vtag=0xb33<br>

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;enq&#95;02&#95;merge&#95;insert&#95;and&#95;inflight</summary>

- 设施自检：false；角色：—；场景标签：S-ENQ-02
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-15.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-15.fst)；DUT：class: DUTSbuffer; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1656783598009497 | not recorded |
| call | passed | 0.05417328514158726 | not recorded |
| teardown | passed | 3.692178272875026 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;enq&#95;03&#95;dual&#95;port&#95;priority&#95;and&#95;lanes</summary>

- 设施自检：false；角色：—；场景标签：S-ENQ-03
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-16.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-16.fst)；DUT：class: DUTSbuffer; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16670414013788104 | not recorded |
| call | passed | 0.08251321502029896 | not recorded |
| teardown | passed | 0.32305223192088306 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;enq&#95;04&#95;lane&#95;mask&#95;and&#95;wline&#95;zero</summary>

- 设施自检：false；角色：—；场景标签：S-ENQ-04
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-17.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-17.fst)；DUT：class: DUTSbuffer; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16874464903958142 | not recorded |
| call | passed | 0.06156348600052297 | not recorded |
| teardown | passed | 0.29700854886323214 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;enq&#95;05&#95;full&#95;merge&#95;and&#95;release&#95;recovery</summary>

- 设施自检：false；角色：—；场景标签：S-ENQ-05
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-18.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-18.fst)；DUT：class: DUTSbuffer; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16608176310546696 | not recorded |
| call | passed | 0.2003096560947597 | not recorded |
| teardown | passed | 0.2964116239454597 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;enq&#95;06&#95;cross&#95;vtag&#95;merge&#95;uarch&#95;drain</summary>

- 设施自检：false；角色：—；场景标签：S-ENQ-06
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-19.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-19.fst)；DUT：class: DUTSbuffer; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16670904797501862 | not recorded |
| call | passed | 0.03944859420880675 | not recorded |
| teardown | passed | 0.2937424078118056 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;enq&#95;07&#95;ready&#95;by&#95;public&#95;state</summary>

- 设施自检：false；角色：—；场景标签：S-ENQ-07
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-20.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-20.fst)；DUT：class: DUTSbuffer; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16606753785163164 | not recorded |
| call | passed | 0.13845539698377252 | not recorded |
| teardown | passed | 0.3051754969637841 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;fl&#95;01&#95;empty&#95;delay&#95;and&#95;req&#95;gate</summary>

- 设施自检：false；角色：—；场景标签：S-FL-01
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-27.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-27.fst)；DUT：class: DUTSbuffer; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1661577490158379 | not recorded |
| call | passed | 0.13931899890303612 | not recorded |
| teardown | passed | 0.29317017598077655 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;fl&#95;02&#95;flush&#95;cmo&#95;normal&#95;and&#95;priority</summary>

- 设施自检：false；角色：—；场景标签：S-FL-02
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-28.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-28.fst)；DUT：class: DUTSbuffer; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16582774696871638 | not recorded |
| call | passed | 0.1324871340766549 | not recorded |
| teardown | passed | 0.29671137081459165 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;fl&#95;03&#95;uarch&#95;drain&#95;enter&#95;exit&#95;and&#95;upgrade</summary>

- 设施自检：false；角色：—；场景标签：S-FL-03
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-29.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-29.fst)；DUT：class: DUTSbuffer; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16666929004713893 | not recorded |
| call | passed | 0.11125080706551671 | not recorded |
| teardown | passed | 0.2951753849629313 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;fl&#95;04&#95;eviction&#95;threshold&#95;and&#95;force&#95;write</summary>

- 设施自检：false；角色：—；场景标签：S-FL-04
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-30.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-30.fst)；DUT：class: DUTSbuffer; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18218518397770822 | not recorded |
| call | passed | 0.1535696538630873 | not recorded |
| teardown | passed | 0.2992604239843786 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;fwd&#95;01&#95;three&#95;lane&#95;forward&#95;timing&#95;data</summary>

- 设施自检：false；角色：—；场景标签：S-FWD-01
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-31.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-31.fst)；DUT：class: DUTSbuffer; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16687392396852374 | not recorded |
| call | passed | 0.06495141587220132 | not recorded |
| teardown | passed | 3.7982325858902186 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;fwd&#95;02&#95;match&#95;invalid&#95;kill&#95;and&#95;drain</summary>

- 设施自检：false；角色：—；场景标签：S-FWD-02
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-32.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-32.fst)；DUT：class: DUTSbuffer; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1680346590001136 | not recorded |
| call | passed | 0.10058820620179176 | not recorded |
| teardown | passed | 0.29495509108528495 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · FAIL · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;rsp&#95;01&#95;hit&#95;release&#95;and&#95;reallocation</summary>

- 设施自检：false；角色：—；场景标签：S-RSP-01
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-25.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-25.fst)；DUT：class: DUTSbuffer; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true
- 关联问题：[docs/bugs/open/BUG-001-CASE-003-hit-resp-s0-race-reissues-released-row/report.md](bugs/open/BUG-001-CASE-003-hit-resp-s0-race-reissues-released-row/report.md)

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16593182203359902 | not recorded |
| call | failed | 0.1369009269401431 | not recorded |
| teardown | passed | 0.30539007717743516 | not recorded |

**call 阶段失败：**        settled = await env.cycle()<br>        if valid&#95;values == &#91;0, 0, 0, 0, 0&#93; and env.read&#95;flags(settled&#91;&quot;outputs&quot;&#93;)&#91;&quot;sbempty&quot;&#93; == 1:<br>            sample&#95;group(&quot;FC-RESP-01&quot;, {&quot;hit&#95;resp&#95;effect&quot;: &quot;release&#95;row&quot;})<br>        ut&#95;check(<br>            &quot;M-RSP-01-RELEASE&quot;,<br>            expected={&quot;valid&quot;: &#91;0, 0, 0, … (see cases.json) …   {&&#35;x27;valid&#95;after&#95;release&&#35;x27;: 1}<br>E             differences:<br>E               valid&#95;after&#95;release: expected 0, actual 1<br>E             status: checked=1, passed=0, failed=1, pending=0, processing=0<br><br>/home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/scoreboard.py:356: ScoreboardMismatch

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;rsp&#95;02&#95;hit&#95;release&#95;after&#95;replay</summary>

- 设施自检：false；角色：—；场景标签：S-RSP-02
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-35; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-35.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-35.fst)；DUT：class: DUTSbuffer; instance: main/dut-35; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1686293848324567 | not recorded |
| call | passed | 0.09877695795148611 | not recorded |
| teardown | passed | 0.2985919590573758 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · FAIL · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;rsp&#95;02&#95;replay&#95;resend&#95;and&#95;window</summary>

- 设施自检：false；角色：—；场景标签：S-RSP-02
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-26.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-26.fst)；DUT：class: DUTSbuffer; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true
- 关联问题：[docs/bugs/open/BUG-002-CASE-003-second-replay-resp-fails-to-reset-count/report.md](bugs/open/BUG-002-CASE-003-second-replay-resp-fails-to-reset-count/report.md)

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16597511898726225 | not recorded |
| call | failed | 0.13016692292876542 | not recorded |
| teardown | passed | 0.29618586995638907 | not recorded |

**call 阶段失败：**erify resend occurs within the finite<br>        window, a second replay resets the window, no further requests appear after<br>        hit&#95;resp release and window exhaustion; record exact phase as still open.<br>        &quot;&quot;&quot;<br>        await reset&#95;clean(env)<br>        model = SbufferModel()<br>        p, v = 0x210,  … (see cases.json) … resend&#95;after&#95;second&#91;10&#93;: expected 0, actual 1<br>E               early&#95;resend&#95;after&#95;second&#91;11&#93;: expected 0, actual 1<br>E             status: checked=1, passed=0, failed=1, pending=0, processing=0<br><br>/home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/scoreboard.py:356: ScoreboardMismatch

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;rst&#95;01&#95;async&#95;reset&#95;and&#95;stale&#95;visibility</summary>

- 设施自检：false；角色：—；场景标签：S-RST-01
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-33; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-33.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-33.fst)；DUT：class: DUTSbuffer; instance: main/dut-33; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16649138904176652 | not recorded |
| call | passed | 0.06963168689981103 | not recorded |
| teardown | passed | 0.2988167831208557 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;rst&#95;02&#95;local&#95;reset&#95;cancel&#95;observability</summary>

- 设施自检：false；角色：—；场景标签：S-RST-02-LOCAL
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-34; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-34.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-34.fst)；DUT：class: DUTSbuffer; instance: main/dut-34; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16577518498525023 | not recorded |
| call | passed | 0.04653713200241327 | not recorded |
| teardown | passed | 0.320450124097988 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;wr&#95;01&#95;priority&#95;simultaneous&#95;replay&#95;and&#95;coh</summary>

- 设施自检：false；角色：—；场景标签：S-WR-01
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-36; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-36.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-36.fst)；DUT：class: DUTSbuffer; instance: main/dut-36; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16600107704289258 | not recorded |
| call | passed | 0.11164339608512819 | not recorded |
| teardown | passed | 0.2954482459463179 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;wr&#95;01&#95;write&#95;candidate&#95;priority&#95;and&#95;timeout</summary>

- 设施自检：false；角色：—；场景标签：S-WR-01
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-21.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-21.fst)；DUT：class: DUTSbuffer; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16658775485120714 | not recorded |
| call | passed | 0.19365365919657052 | not recorded |
| teardown | passed | 0.303957920987159 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;wr&#95;02&#95;write&#95;payload&#95;addr&#95;and&#95;id</summary>

- 设施自检：false；角色：—；场景标签：S-WR-02
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-22.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-22.fst)；DUT：class: DUTSbuffer; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1669108180794865 | not recorded |
| call | passed | 0.059701198944821954 | not recorded |
| teardown | passed | 0.30638182698749006 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;wr&#95;03&#95;same&#95;block&#95;serialization</summary>

- 设施自检：false；角色：—；场景标签：S-WR-03
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-23.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-23.fst)；DUT：class: DUTSbuffer; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16821393207646906 | not recorded |
| call | passed | 0.0481415968388319 | not recorded |
| teardown | passed | 0.29763367702253163 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;wr&#95;04&#95;ready&#95;backpressure&#95;and&#95;conflict</summary>

- 设施自检：false；角色：—；场景标签：S-WR-04
- 声明的原生种子：431178；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTSbuffer; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
- 波形：[results/20261226T071720Z-48d9bea6/waveforms/main/dut-24.fst](../results/20261226T071720Z-48d9bea6/waveforms/main/dut-24.fst)；DUT：class: DUTSbuffer; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-20@Sbuffer@toffee-ut@ut@Sbuffer&#95;continue/ut&#95;project/dut/Sbuffer/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16751840198412538 | not recorded |
| call | passed | 0.06999492179602385 | not recorded |
| teardown | passed | 0.29653049912303686 | not recorded |

</details>

### 运行来源与原始产物

- 记录的运行环境：python: /home/piyan/UCAgent-data-api/.venv/bin/python; toffee&#95;module: /home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.5.0; xcomm&#95;version: 2.1.0
- 记录的用例选择：keyword: ; markers: ; targets: tests
- 记录的退出码：1（不是硬件验收结论）
- 源码映射身份：files: 41; sha256: dacc337faf95d098a164475dd38c7b5410b03ed8241bffd99a163677437aa4ea

回执和清单保留源码哈希与构建身份。请求种子或声明种子相同，不能证明不同版本的原生激励完全相同。

- [results/20261226T071720Z-48d9bea6/cases.json](../results/20261226T071720Z-48d9bea6/cases.json)
- [results/20261226T071720Z-48d9bea6/junit.xml](../results/20261226T071720Z-48d9bea6/junit.xml)
- [results/20261226T071720Z-48d9bea6/manifest.json](../results/20261226T071720Z-48d9bea6/manifest.json)
- [results/20261226T071720Z-48d9bea6/receipt.json](../results/20261226T071720Z-48d9bea6/receipt.json)
- [results/20261226T071720Z-48d9bea6/stderr.log](../results/20261226T071720Z-48d9bea6/stderr.log)
- [results/20261226T071720Z-48d9bea6/stdout.log](../results/20261226T071720Z-48d9bea6/stdout.log)

<!-- toffee-ut-summary:end -->
