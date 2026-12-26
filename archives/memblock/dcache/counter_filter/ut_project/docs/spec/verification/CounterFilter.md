
# CounterFilter 验证规格

## 1. 范围、来源与当前阶段

本文件把 `ut_project/docs/spec/design/CounterFilter.md` 中的 8 个行为族与 8 条候选要求（CF-RESET-EMPTY、CF-ENQ、CF-QUERY、CF-LIFETIME、CF-CAPACITY、CF-SAME-CYCLE、CF-RESET-PIPELINE、CF-LEGAL-DOMAIN）细化为可执行的场景与行为矩阵。

- 来源状态：`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`，没有启动时提供的独立非空需求文档。因此本文件所有 expected/oracle 均标注为 `inferred` 或 `open`，不把 RTL、功能点文档或本文件自身当作已确认独立依据；取得用户/设计负责人本地独立资料后需重启复核。
- 本阶段只维护场景与行为矩阵：`planned` 表示计划中的检查，不是 PASS；不填写尚未执行的 pass/fail。实际结果由后续同轮真实运行与报告给出。
- 事务术语：`io_ld_in_i` 是 `ValidIO`（无 `ready` 背压），生产者在上升沿被采样；`io_query_i` 是同拍组合查询（无响应 valid 握手）；DUT 没有显式 dequeue/flush/occupancy/error 端口，不虚构这些握手。单元测试代驱的上游只承担 LoadPipe 的接口角色，不把 LoadPipe 整机行为当作本层观察。

## 2. 行为划分、合法历史与响应结果域

### 2.1 划分维度

- **身份与粒度**：entry 身份是完整 10 bit 的 `(idx[7:0], way[1:0])`，输入侧建立身份；查询比较逐位全等，不能截断高位或只比较 idx。
- **合法历史**：清洁复位后，合法入队历史决定已提交集合；每条入队记录按入队上升沿计数，在之后 4 个连续周期可见（age 0..3），第 4 个后续上升沿按该沿有效入队数清除。历史维度包括空集合、单条、同拍 2/3 端口、不同批大小、重复身份、15 槽回绕、在途复位与同拍竞争。
- **响应结果域**：本 DUT 只有 1 bit 查询响应，适用域为 `hit=1`、`miss=0` 与 `req_valid=0 强制 0`；同时把“入队已提交/未提交/到期/复位清除”作为可观察的集合变化结果。没有 error/fault/backpressure 响应域，不强行造列。
- **开放域**：同槽 dequeue/enqueue 优先级冲突、短复位延迟链残留、占用 13..15/满溢出属于 `open` 或未确认域，不能当作已确认合法反例，保留为 `gap`/deferred。

### 2.2 行为族与等价类表

| 行为族 | 合法前提与历史 | 等价类、边界与定向/抽样理由 | 合并/拆分依据 | 正确与代表性错误的可区分点 | 关联要求 | 状态 |
|---|---|---|---|---|---|---|
| G-RESET-EMPTY | 清洁长复位（复位高期间输入为 0，释放前至少 3 个空闲上升沿）；异步复位在无时钟沿时生效 | 空集合查询：req_valid=0/1、边界 idx/way；复位前有/无在途条目 | 复位清空语义与正常生命周期分开；异步拉高与清洁释放分开验证 | 正确：reset 拉高立即清空、释放后任意查询 0；错误：仅清部分 valid 或异步无效会残留命中 | CF-RESET-EMPTY | planned |
| G-ENQ | 复位清洁完成；在途不超过候选合法上限 12；idx/way 位宽内任意值 | 端口子集（单端口、2/3 端口、含无效端口）；边界 idx 0x00/0xFF 与 way 0/3；逐位翻转 | 按有效端口集合与 payload 边界拆分；大身份空间用边界+邻近抽样 | 正确：有效端口 payload 下一拍全等命中；错误：无效端口被写入、位宽截断或端口顺序错位导致提前/延后到期 | CF-ENQ | planned |
| G-QUERY | 已提交集合由合法输入历史确定；三端口可同拍任意请求 | hit/miss/req_valid=0；三端口独立与同拍组合；同拍组合传播 | 按响应结果域与端口独立性拆分；组合传播单独验证无跨拍延迟 | 正确：每端口按自身 req 与共享集合组合计算；错误：串扰、跨拍寄存或 req_valid=0 仍命中 | CF-QUERY | planned |
| G-LIFETIME | 复位清洁；无同槽碰撞干扰；合法入队/查询 | 单条年龄边界 age 3→4；不同批大小（1/2/3 条）交错；重复身份跨拍副本 | 单条精确拍点与多批延迟/清除数量分开；重复身份单列以暴露掩蔽风险 | 正确：入队后 age0..3 命中、第 4 个后续沿清除后 miss；错误：可见 3 拍/5 拍或按 1 条清除整批 | CF-LIFETIME | planned |
| G-CAPACITY | 候选合法在途 ≤12；连续满带宽、重复身份与回绕历史 | 满带宽稳态 12 条在途；15 槽 enq/deq 指针回绕；重复 line 多副本；占用 13..15 为开放域 | 回绕与重复身份有独立可观察后果；溢出因无端口观察保留 gap | 正确：回绕只覆盖已出队槽位、重复副本各自到期；错误：固定 15 槽不绕回、提前覆盖或重复副本到期错拍 | CF-CAPACITY | planned/gap |
| G-SAME-CYCLE | 合法流量；同拍 enqueue 与 query 必可构造；同槽碰撞可达性待确认 | 同拍入队对同拍查询不可见；查询无副作用；同槽碰撞优先级为冲突开放项 | 同拍可见性可独立验证；同槽碰撞因来源冲突与可达性未确认拆为 deferred | 正确：同拍查询读已提交集合；错误：同拍旁路使新 line 当拍命中；同槽碰撞两侧来源相反无法定 expected | CF-SAME-CYCLE | planned/gap |
| G-RESET-PIPELINE | 长复位清洁对照；短复位（释放前 <3 空闲沿）为开放缺陷候选 | 长复位对照（旧条目清空、新流量正常）；短复位残留行为 | 长复位可作独立对照；短复位预期未确认，不能由长复位外推 | 正确：长复位后无残留出队偏移；短复位若按旧延迟链出队会使 deqPtr 越过 enqPtr，预期待 owner 确认 | CF-RESET-PIPELINE | planned/gap |
| G-LEGAL-DOMAIN | producer 候选合法域：3 端口/拍、4 拍可见、在途 ≤12；越界仅诊断 | 合法域内满带宽/稀疏混合；公开端口无 ready/error/occupancy；溢出与占用为开放域 | 合法域可观察“有效入队均被接受”；溢出因无公开反馈且 assert 未保留保持 gap | 正确：合法域无静默丢失、不虚构握手；错误：合法域内丢条目；溢出拒绝语义无公开判据 | CF-LEGAL-DOMAIN | planned/gap |

## 3. 类别 × 结果域矩阵

下表与 YAML 的 `behavior_matrix` 对应；每格只取本阶段允许的 `planned` / `gap` / `na` / `out-of-domain`，不填 pass/fail。

| 行为族 × 结果域 | 命中/未命中（正常响应） | 强制 0 / 无效请求 | 同拍竞争 | 生命周期到期 | 容量/回绕/重复 | 复位（清洁/异步） | 开放或出域 |
|---|---|---|---|---|---|---|---|
| G-RESET-EMPTY | planned：SC-RESET-EMPTY-CLEAN | planned：SC-RESET-EMPTY-CLEAN | na：复位后无入队，不涉及同拍入队可见性 | na：空集合无到期义务 | na：无条目占用 | planned：SC-RESET-EMPTY-CLEAN、SC-RESET-ASYNC-CLEAR | gap：短复位见 G-RESET-PIPELINE |
| G-ENQ | planned：SC-ENQ-SINGLE-PORT、SC-ENQ-MULTI-PORT、SC-ENQ-PAYLOAD-BOUNDARY | planned：SC-ENQ-INVALID-PORT | planned：SC-SAME-CYCLE-ENQ-QUERY（入队下一拍可见） | planned：SC-LIFETIME-SINGLE、SC-LIFETIME-BATCH | planned：SC-CAPACITY-WRAP、SC-CAPACITY-DUP | planned：SC-RESET-ASYNC-CLEAR（复位清除后无入队残留） | gap：同批多端口物理槽位先后顺序不可由 resp 区分；out-of-domain：producer 时序由 LoadPipe 承接 |
| G-QUERY | planned：SC-QUERY-HIT-MISS、SC-ENQ-PAYLOAD-BOUNDARY | planned：SC-QUERY-HIT-MISS、SC-QUERY-PARALLEL-IND | planned：SC-SAME-CYCLE-ENQ-QUERY | planned：SC-LIFETIME-SINGLE | planned：SC-CAPACITY-WRAP、SC-CAPACITY-DUP | planned：SC-RESET-EMPTY-CLEAN | out-of-domain：下游 LoadPipe 如何使用 resp 不属于本 DUT |
| G-LIFETIME | planned：SC-LIFETIME-SINGLE、SC-LIFETIME-BATCH | planned：SC-QUERY-HIT-MISS（过期后 req_valid=0 对照） | planned：SC-SAME-CYCLE-ENQ-QUERY | planned：SC-LIFETIME-SINGLE、SC-LIFETIME-BATCH | planned：SC-CAPACITY-DUP | planned：SC-RESET-LONG-CONTROL | gap：逐槽出队清除在重复身份下不可直接观察（OBS-DUP-REMOVE） |
| G-CAPACITY | planned：SC-CAPACITY-WRAP、SC-CAPACITY-DUP | planned：SC-CAPACITY-WRAP（到期 line 强制/无效查询） | planned：SC-SAME-CYCLE-ENQ-QUERY | planned：SC-LIFETIME-BATCH | planned：SC-CAPACITY-WRAP、SC-CAPACITY-DUP | planned：SC-RESET-LONG-CONTROL | gap：占用 13..15/溢出与同槽碰撞见 SC-CAPACITY-OVERFLOW、SC-SAME-SLOT-COLLISION |
| G-SAME-CYCLE | planned：SC-SAME-CYCLE-ENQ-QUERY | planned：SC-SAME-CYCLE-ENQ-QUERY | planned：SC-SAME-CYCLE-ENQ-QUERY；gap：SC-SAME-SLOT-COLLISION | planned：SC-LIFETIME-SINGLE（到期沿前后） | gap：同槽碰撞需占用 ≥13 可达性未确认 | na：复位清空由 G-RESET-EMPTY 承接 | gap：CF-FP-006 与 RTL 优先级冲突 |
| G-RESET-PIPELINE | planned：SC-RESET-LONG-CONTROL（新流量正常） | planned：SC-RESET-LONG-CONTROL（释放后旧 line 强制 miss） | na：与同拍入队无关 | planned：SC-RESET-LONG-CONTROL（新流量 age 拍点） | na：复位后无占用 | planned：SC-RESET-LONG-CONTROL（清洁长复位对照） | gap：SC-RESET-PIPELINE-SHORT 短复位残留预期未确认 |
| G-LEGAL-DOMAIN | planned：SC-LEGAL-DOMAIN-MAX | na：无响应 valid 握手，不适用强制握手域 | planned：SC-SAME-CYCLE-ENQ-QUERY（合法同拍） | planned：SC-LIFETIME-BATCH（合法批流量） | planned：SC-CAPACITY-WRAP（合法上限 12 内） | planned：SC-RESET-LONG-CONTROL | gap：溢出/占用无公开观察；out-of-domain：越界流量不能作合法反例 |

## 4. 场景与完成义务（硬件事务描述）

YAML `scenarios` 中每条场景给出 `stimulus`（哪个生产者在 DUT 哪个端口送什么、前态与生效条件）、`expected`（独立预期）、`oracle`（独立来源与适用范围）和 `completion`（在哪个沿/何时检查哪个输出、如何结清义务）。补充约定：

- **生产者与接收端角色**：`io_ld_in_{0,1,2}` 由上游 LoadPipe 角色的合法 producer 驱动（单元测试由 testbench 驱动源承担该接口角色）；`io_query_{0,1,2}` 由查询接收端驱动并观察 `io_query_{0,1,2}_resp`。不读取 DUT 内部 entry/valid/指针作为 expected 或观察。
- **采样相位**：入队是上升沿单周期事件（`valid=1` 在该沿被采样，无 ready 握手）；查询是组合传播，应在同一组合拍（下一上升沿之前）采样 resp；跨拍结果只用于验证已提交集合变化。
- **禁止副作用**：查询请求不得改变已提交集合；无效端口 payload 不得进入集合；DUT 不产生额外响应或错误信号；场景完成后窗口内不得残留过期命中。
- **完成义务**：每个 active 场景都要在真实 native DUT 上执行并对所有三查询端口逐拍比较；未到期/到期边界必须精确到上升沿；deferred 场景在合同确认前不得计为 PASS，也不得用长复位规避或诊断越界流量冒充合法通过。

## 5. 独立 oracle 与可区分正误样本

| oracle ID | 来源与适用范围 | 独立算法/模型 | 代表性错误算法 | 可区分样本（场景） | 依据状态 |
|---|---|---|---|---|---|
| O-CF-COMMIT | CF-ENQ/CF-QUERY/CF-SAME-CYCLE：只在上升沿把有效端口 payload 加入已提交集合，查询读当前集合 | 输入侧建立的已提交集合，逐端口做 `req_valid && exists(idx==req_idx && way==req_way)` | 同拍组合旁路使新入队当拍命中 | SC-SAME-CYCLE-ENQ-QUERY：同拍查 A 必须 0、下一拍 1 | inferred |
| O-CF-EQ | CF-QUERY/CF-ENQ：10 bit 身份全等 | 逐位比较 idx[7:0] 与 way[1:0]，不截断 | 只比较 idx 忽略 way，或截断 idx 高位 | SC-ENQ-PAYLOAD-BOUNDARY：idx 位翻转、way 位翻转、仅 idx/way 匹配均须 miss | inferred |
| O-CF-AGE | CF-LIFETIME/CF-CAPACITY：每批按入队沿延迟 4 拍清除对应数量 | 逐批队列：记录每个上升沿有效入队数与身份，在第 4 个后续上升沿删除该批 | 固定可见 3 拍/5 拍，或每拍固定清 1 条而非按批数量 | SC-LIFETIME-SINGLE（age3→4 边界）、SC-LIFETIME-BATCH（1/3/2 交错批） | inferred |
| O-CF-RING | CF-CAPACITY/CF-LEGAL-DOMAIN：15 物理槽环形、指针按 15 回绕、合法在途 ≤12 | 独立 15 槽环形 FIFO，按批延迟出队并禁止覆盖仍有效槽位 | 不绕回/覆盖活跃 entry、把物理槽号固定为端口号导致到期残留 | SC-CAPACITY-WRAP（满带宽跨回绕）、SC-ENQ-INVALID-PORT（仅端口 2 有效仍须 age4 到期） | inferred/open（上限 12 待确认） |
| O-CF-DUP | CF-CAPACITY/CF-LIFETIME：重复身份形成多个有效副本，查询为存在性 OR | 逐 entry 多重集合模型，各副本独立按入队拍到期 | 重复身份被去重为一个条目，导致首个副本到期即 miss | SC-CAPACITY-DUP：E0 与 E2 两份 L，E4 后仍须命中至 E6 后 | inferred |
| O-CF-RESET | CF-RESET-EMPTY/CF-RESET-PIPELINE：异步高有效复位清空复位域，清洁释放无残留 | 复位高立即清空集合与复位域状态，释放后从空状态演化 | 异步无效（需等时钟沿）、复位只清 valid 不清指针/延迟链 | SC-RESET-ASYNC-CLEAR（无沿拉高即 miss）、SC-RESET-LONG-CONTROL（释放后新流量正常） | inferred/open（短复位预期未确认） |
| O-CF-LEGAL | CF-LEGAL-DOMAIN：producer 候选合法域内每次有效入队被接受 | 输入约束生成器与独立在途计数模型 | 合法域内静默丢条目，或把越界诊断当合法反例 | SC-LEGAL-DOMAIN-MAX（合法域满/稀疏混合） | open（producer 合同待确认） |

**同源错误反查**：O-CF-COMMIT/O-CF-AGE/O-CF-RING 与 RTL 结构分离，仅从输入历史推导 expected；若错误模型把同拍入队当可见、把可见期改成 3/5 拍、把端口固定到物理槽或忽略重复副本，上述场景分别产生不同观察（同拍命中差异、age3/age4 边界差异、回绕覆盖差异、重复副本到期差异）。不以“用例标题声称覆盖优先级”或“RTL 行为一致”作为独立性证据。

## 6. 抽样、边界与组合策略

- **单维定向穷举**：单条身份空间为 256×4=1024；不逐值穷举，按等价类选边界 `idx∈{0x00,0x01,0x7F,0x80,0xFF}`、`way∈{0,1,2,3}`、端口有效子集（8 种）、批大小 0..3、年龄边界 3/4、指针边界 14/0/1、req_valid 0/1。
- **邻近抽样**：每条边界 line 至少做 8 位 idx 与 2 位 way 的逐位翻转 miss 对照，区分全等比较与截断/仅 idx 比较错误。
- **高风险交叉定向**：同拍入队+查询（可见性/无副作用）、同拍多端口+批大小+回绕（容量/顺序）、重复身份+不同入队拍（掩蔽与逐副本到期）、异步/长复位+有在途条目（清空与残留）。这些交叉由场景显式构造，不依赖随机。
- **不做全笛卡尔积**：多 entry 历史与任意查询组合的组合空间很大，且同拍多端口批内物理槽位顺序不可由公开 resp 区分；先以定向边界与关键交叉覆盖，后续如需扩大空间可对合法域做可复现 seed 的约束随机（本阶段不预填随机策略）。
- **组合原则**：每个场景只验证一个已声明 requirement 的明确部分；跨需求行为用关联场景承接（如 SC-SAME-CYCLE-ENQ-QUERY 关联 CF-SAME-CYCLE，生命周期交叉见 SC-LIFETIME-BATCH）。

## 7. 观察点与覆盖映射（计划）

- 观察点：仅 `io_query_{0,1,2}_resp`（组合读）与公开输入时序；逐拍三端口全采样，不能只检查单端口。
- 计划功能覆盖组（待后续 coverage 实现）：`counter_filter.query` 对应 hit/miss/req_valid=0/三端口独立与组合；`counter_filter.enq` 对应端口子集、payload 边界、无效端口；`counter_filter.lifetime` 对应 age0..3 与到期、批大小、重复身份与回绕。本阶段只建立场景到行为族的关联，不声称 bin 已实现或已命中。
- 一致性自检（待 tests/coverage 实现）：对账 requirement↔scenario↔matrix 无漏项、active/deferred/out-of-domain 与 planned/gap/na/out-of-domain 均带 reason、每个 active 场景有真实测试入口。

## 8. 未证明范围、缺口与承接

| 缺口 | 原因与影响 | 关闭条件 | 承接方 |
|---|---|---|---|
| 同拍多端口物理槽位先后顺序 | 同批 entry 同沿清除，公开 resp 只反映存在性，无法区分批内槽位顺序 | 取得独立槽位/占用观察或上层合同；当前只验证有效端口占用数量与批生命周期 | 设计 owner/上层合同 |
| 重复身份逐槽清除 | 查询为存在性 OR，重复副本会掩蔽具体槽位清除（OBS-DUP-REMOVE）；当前用不同入队拍副本间接验证到期 | 增加独立占用/条目观察或唯一 line 延迟对照 | 本层测试/上层观察 |
| 占用与溢出（13..15/满） | 无 ready/error/occupancy 公开端口，RTL 仅内部 canAlloc 静默拒绝，Chisel assert 未保留（OBS-OCCUPANCY/OBS-OVERFLOW） | producer 合同确认合法上限 12 与溢出处置，或提供独立观察接口 | LoadPipe/DCache 设计负责人 |
| 同槽 dequeue/enqueue 优先级 | CF-FP-006 称新入队优先，生成 RTL L500-L574 为 dequeue 清除优先；合法上限 12 下可达性未确认 | owner 确认优先级与可达性并提供独立合同；构造可区分前后拍样本 | 设计负责人 |
| 短复位延迟链残留 | last3CycleAlloc_REG/_1/_2 无复位（L608-L612），属开放缺陷候选；长复位 5 拍规避不等于修复 | 上游修复或系统保证复位长度，确认短复位独立预期并做短/长对照 | 设计负责人/系统 |
| 独立来源缺失 | document_mode=derive、documents 为空；全部 expected 为 inferred/open | 用户提供本地独立需求/微架构规格并重启复核 | 用户/设计负责人 |
| 上游整机行为 | LoadPipe 预取计数/阵列写入、SRAM 清扫、DCache 仲裁不属于本 DUT | 由上层验证承接，不作为本层功能证据 | LoadPipe/DCache |

## 9. 当前阶段边界

本阶段只完成边界与等价类细化、场景与行为矩阵维护；所有条目为计划或缺口，未运行 native DUT、未实现测试、未填写 pass/fail。active 场景必须后续在真实 DUT 上执行并比较后才能获得通过信用；deferred/gap 项在关闭条件满足前保持未证明。

## 10. 事务 API 合同与基础 API 测试最小事务（阶段 9）

本节补充 `ut_project/transactions.py` 与 `ut_project/env/agent.py` 的稳定事务入口，供后续基础 API 测试使用。API 只接受事务对象，不暴露物理引脚操作，也不在 Execution 内额外 Step；时钟推进只由唯一 `Execution`/`XCommClockBackend` 负责。

### 10.1 事务阶段语义

| 阶段 | API 入口 | 合同语义 |
|---|---|---|
| 请求发射 | `EnqBatch`/`QueryBatch`（经 `env.enqueue`/`env.query`/`env.cycle`/`env.evaluate`/`env.cycle_result`/`env.idle`） | 事务对象构造时校验合法域、位宽、未知/缺失字段，不做 `int(...)` 静默强转；驱动只由已声明所有权的 channel driver 写入；无效端口 payload 通过 `EnqPortOffer(valid=0, idx, way)` 显式表达，查询 `req_valid=0` 保留任意 payload。 |
| 接受 | `env.enqueue()` / `env.cycle_result().accepted`（`EdgeResult`） | `io_ld_in_i` 是无 `ready` 的 ValidIO：有效端口只在时钟上升沿被接受，驱动调用返回不等于已接受；模型按输入历史记录 accepted/dequeued/occupancy。查询请求在同一组合拍被接受。 |
| 响应 | `env.query()` 返回三端口 resp 元组；`env.evaluate()`/`env.cycle()` 返回 `CycleObservation` | 查询响应是同一组合拍的 `io_query_{0,1,2}_resp`，在上升沿前由唯一快照消费路径与独立 expected 比较，不轮询、不等待目标值。 |
| 结束/排空 | `env.drain(timeout_cycles=...)`、`env.finish(timeout_cycles=..., observe_cycles=..., require_drained=...)` | `drain` 只推进有界空闲周期直到已接受条目自然到期；`finish` 校验 scoreboard、快照计数与逐身份守恒，不自动复位、补响应或发新入队计划；`require_drained=True` 在仍有在途条目时失败。 |

### 10.2 最小合法事务与独立判据（供基础 API 测试）

以下最小事务只依赖公开端口与独立输入历史/固定答案，不读取 DUT 内部；模型阶段可选时这些独立 expected 仍必须保留。

| 最小事务 | 合法激励（通过 API） | 独立 expected | 对应要求/场景 |
|---|---|---|---|
| T-RESET-EMPTY | `await env.reset()` 后 `env.query(QueryBatch.from_ports({0:(0x00,0),1:(0xFF,3),2:QueryPortRequest(0,0xFF,3)}))` | 三端口 resp 恒 `(0,0,0)`；req_valid=0 即使 payload 任意也 0 | CF-RESET-EMPTY / SC-RESET-EMPTY-CLEAN |
| T-ENQ-QUERY | 上升沿 `enqueue(EnqBatch.single(0x12,1))`；同拍 `cycle` 查询该 line，下一拍 `query` 查询该 line 与邻近 `(0x12,2)` | 同拍 `0`、下一拍 `1`、邻近 `0`；固定答案由 10-bit 全等和下一拍可见性给出 | CF-ENQ / CF-QUERY / CF-SAME-CYCLE |
| T-LIFETIME | 入队唯一 line 后逐拍 `query` 同一 line 并 `drain()` | age0..3 命中、age4 起 miss，固定序列 `[1,1,1,1,0]` | CF-LIFETIME / SC-LIFETIME-SINGLE |
| T-INVALID-PORT | `EnqBatch.from_ports({1:(0x20,0), 2:EnqPortOffer(0,0xFF,3)})`，下一拍查询有效 line 与无效端口 payload | 仅有效端口 line 命中；无效端口 `(0xFF,3)` 恒 miss；有效批次按数量在 E4 后 miss | CF-ENQ / SC-ENQ-INVALID-PORT |
| T-ASYNC-RESET | 入队 line 后 `assert_reset()` 无时钟沿拉高 reset，再 `query` 原 line | 拉高后当拍即 `0`（异步清空），释放后仍 `0` | CF-RESET-EMPTY / SC-RESET-ASYNC-CLEAR |
| T-DRAIN-FINISH | 入队后 `await env.drain(timeout_cycles=8)` 再 `await env.finish(require_drained=True)` | `drain` 返回正整数且 outstanding=0；`finish` 守恒通过，无自动复位/补响应 | CF-LIFETIME / CF-LEGAL-DOMAIN 完成义务 |

### 10.3 未确认边界

- producer（LoadPipe）合同、合法在途上限 12 与溢出处置、同槽 dequeue/enqueue 优先级、短复位延迟链仍保持 open/inferred；基础 API 事务不把这些越界流量当作正常功能反例。
- 阶段 9 只实现事务/agent 接口与上述最小判据，不运行尚未实现的完整功能模板，也不声称任何功能场景已通过。

```yaml
kind: verification
dut: CounterFilter
behavior_matrix:
- scenario: SC-RESET-EMPTY-CLEAN
  outcome: 清洁复位后无入队：req_valid=0 强制 miss，req_valid=1 任意边界 idx/way 也 miss
  status: planned
- scenario: SC-RESET-EMPTY-CLEAN
  outcome: 清洁复位后旧 entry 已清除，无残留命中
  status: planned
- scenario: SC-RESET-ASYNC-CLEAR
  outcome: reset 高电平立即清除已提交集合并使原命中 query 当拍返回 0（无需时钟沿）
  status: planned
- scenario: SC-RESET-ASYNC-CLEAR
  outcome: 清洁释放后旧 line 持续 miss，直到新的合法入队
  status: planned
- scenario: SC-RESET-LONG-CONTROL
  outcome: 长复位冲净无复位延迟链后旧 line 全 miss，新流量 age0..3 命中与 age4 后 miss 正常
  status: planned
- scenario: SC-RESET-LONG-CONTROL
  outcome: 以长复位控制代替短复位证明短复位行为
  status: na
  reason: 长复位只是成对清洁对照，不能证明短复位残留行为；短复位由 SC-RESET-PIPELINE-SHORT 单列且为 deferred
- scenario: SC-ENQ-SINGLE-PORT
  outcome: 单端口有效入队下一拍（age0）可见，未匹配 line miss
  status: planned
- scenario: SC-ENQ-SINGLE-PORT
  outcome: 端口 0/1/2 各自单独入队均生效，无效端口不产生命中
  status: planned
- scenario: SC-ENQ-MULTI-PORT
  outcome: 同拍 2/3 端口有效入队全部同时可见，并在入队后第 4 个上升沿按批同时到期
  status: planned
- scenario: SC-ENQ-MULTI-PORT
  outcome: 同拍多端口物理槽位按端口号 0->1->2 的先后顺序
  status: gap
  reason: 同批 entry 在同一沿清除，公开 resp 只反映存在性，无法区分同批内物理槽位先后；需独立槽位/占用观察或上层合同
- scenario: SC-ENQ-PAYLOAD-BOUNDARY
  outcome: 边界 idx 0x00/0xFF、way 0/3 精确命中，任一 idx/way 位翻转 miss
  status: planned
- scenario: SC-ENQ-PAYLOAD-BOUNDARY
  outcome: 完整 8+2 位全等比较，无位宽截断或仅按 idx 比较的错误命中
  status: planned
- scenario: SC-ENQ-INVALID-PORT
  outcome: 无效端口非零 payload 不进入集合、不产生命中
  status: planned
- scenario: SC-ENQ-INVALID-PORT
  outcome: 仅非 0 有效端口入队仍按有效端口数量在 age4 到期，不因固定槽号偏移残留
  status: planned
- scenario: SC-QUERY-HIT-MISS
  outcome: 命中=1、未命中=0、req_valid=0 强制 0 三类结果域逐端口正确
  status: planned
- scenario: SC-QUERY-HIT-MISS
  outcome: 下游 LoadPipe 使用 resp 过滤预取或更新预取计数器
  status: out-of-domain
  reason: 属于 LoadPipe/DCache 上层消费行为，本 DUT 仅输出 1 bit 命中；承接方为 LoadPipe/DCache（design spec §2.3）
- scenario: SC-QUERY-PARALLEL-IND
  outcome: 同拍三端口独立查询互不串扰，端口轮换后结果随各自请求正确变化
  status: planned
- scenario: SC-QUERY-COMBINATIONAL
  outcome: 请求输入在同一组合拍变化立即反映到 resp，无跨拍寄存延迟
  status: planned
- scenario: SC-QUERY-COMBINATIONAL
  outcome: 查询请求不改变已提交集合（无副作用）
  status: planned
- scenario: SC-LIFETIME-SINGLE
  outcome: 入队同拍不可见、age0..3 命中、第 4 个后续上升沿清除后 age4 起 miss 的精确拍点
  status: planned
- scenario: SC-LIFETIME-BATCH
  outcome: 不同批大小（1/3/2 条）各自独立按 4 拍延迟清除且不误删其他批
  status: planned
- scenario: SC-CAPACITY-WRAP
  outcome: 15 槽 enq/deq 指针回绕后新入队只覆盖已出队槽位，不覆盖活跃 entry
  status: planned
- scenario: SC-CAPACITY-WRAP
  outcome: 候选合法上限 12 下 3 端口满带宽稳态在途 12 条平衡且无丢失
  status: planned
- scenario: SC-CAPACITY-DUP
  outcome: 重复 line 多副本存在时命中保持，各副本按各自入队拍到期后转 miss
  status: planned
- scenario: SC-CAPACITY-DUP
  outcome: 重复副本中具体物理槽位被逐个出队清除的直接观察
  status: gap
  reason: 公开 resp 仅做存在性 OR，无法区分重复副本中哪个槽位被清除；本场景用不同入队拍副本间接验证到期，逐槽清除需独立占用/槽位观察（OBS-DUP-REMOVE）
- scenario: SC-CAPACITY-OVERFLOW
  outcome: 占用 13/14/15 及满后入队的接受或静默丢弃语义
  status: gap
  reason: 合法在途上限 12 与溢出处置 basis=open；无公开 ready/error/occupancy 端口，不能以 RTL canAlloc 作独立 oracle；需 producer 合同确认
- scenario: SC-CAPACITY-OVERFLOW
  outcome: 同槽 dequeue/enqueue 碰撞在容量域内的可达性
  status: gap
  reason: 仅在占用至少 13 时可能重叠，合法上限 12 下可达性未确认；由 SC-SAME-SLOT-COLLISION 单列
- scenario: SC-SAME-CYCLE-ENQ-QUERY
  outcome: 同拍入队对同拍查询不可见，下一拍起可见
  status: planned
- scenario: SC-SAME-CYCLE-ENQ-QUERY
  outcome: 同拍查询不改变已提交集合且不影响已有 line 命中
  status: planned
- scenario: SC-SAME-SLOT-COLLISION
  outcome: 同槽 dequeue 清除与 enqueue 写入的优先级（新入队优先 vs 清除优先）
  status: gap
  reason: CF-FP-006 与 CounterFilter.sv#L500-L574 语义相反，且合法上限 12 下可达性未确认；需 owner 确认独立语义
- scenario: SC-SAME-SLOT-COLLISION
  outcome: 同槽碰撞在合法输入域内的可达性
  status: gap
  reason: 需占用至少 13 才可能重叠，合法上限 12 合同未确认；先由 SC-CAPACITY-OVERFLOW 与 owner 确认
- scenario: SC-RESET-PIPELINE-SHORT
  outcome: 短复位后无复位延迟链残留导致的首沿或永久偏移
  status: gap
  reason: RTL last3CycleAlloc_REG/_1/_2 无复位（CounterFilter.sv#L608-L612），属开放缺陷候选；预期与修复/系统复位长度合同未确认
- scenario: SC-RESET-PIPELINE-SHORT
  outcome: 短复位与清洁长复位的成对对照判据
  status: gap
  reason: 需先确认短复位独立期望与复位长度合同；长复位对照不能外推短复位通过
- scenario: SC-LEGAL-DOMAIN-MAX
  outcome: 合法域内所有有效入队被接受且无静默丢失
  status: planned
- scenario: SC-LEGAL-DOMAIN-MAX
  outcome: DUT 提供 ready/error/occupancy 握手反馈
  status: na
  reason: DUT 公开端口本就不存在这些信号（design spec §2.1），该结果域不适用而非缺口；不虚构握手
- scenario: SC-LEGAL-DOMAIN-MAX
  outcome: producer 合法并发时序与在途上限的产生责任
  status: out-of-domain
  reason: 由 LoadPipe/DCache 上层承担；本 DUT 不反馈占用，仅按公开输入历史观察（design spec §2.3）
- scenario: SC-LEGAL-DOMAIN-OVERFLOW
  outcome: 满或越界时静默拒绝与占用 13..15 行为
  status: gap
  reason: 无公开拒绝/占用端口且 Chisel assert 未保留；需 producer 合同与独立观察依据
- scenario: SC-LEGAL-DOMAIN-OVERFLOW
  outcome: 越界入队流量作为合法功能反例
  status: out-of-domain
  reason: 越界入队不属于候选合法输入域，不能作为合法功能反例；仅作诊断，承接方为 producer/设计 owner
scenarios:
- id: SC-RESET-EMPTY-CLEAN
  requirement: CF-RESET-EMPTY
  stimulus: 前态无有效 entry。上游在 reset=1 期间保持 io_ld_in_{0,1,2}_valid=0 且查询输入为 0；reset 保持高至少 3 个空闲 clock 上升沿后释放（清洁释放，历史环境使用 5 拍余量）；释放后无任何
    io_ld_in_i_valid 置 1，查询接收端在多个连续组合拍驱动 io_query_i_req_valid=0/1 及边界 idx/way（0x00/0x00、0xFF/0x03、0x01/0x01）。
  expected: reset 高电平异步清除 15 个 entry 的 valid/payload、enq/deq 指针与 last3CycleAlloc；清洁释放后每个组合拍三个 io_query_i_resp 恒为 0（req_valid=0
    强制 0，req_valid=1 也无匹配 entry），不出现残留命中。
  oracle: 独立复位空集合模型（依据 CF-RESET-EMPTY 候选要求与 design spec §2.2/§3，当前 inferred）：输入历史为空，任意 (idx,way) 均无有效 entry；不读取 DUT 内部寄存器。
  completion: 清洁释放后至少覆盖 1 个 req_valid=0 与若干 req_valid=1（含边界值）的组合观察，三查询端口全部同拍采样且均为 0；无入队窗口内持续检查无额外命中。
  status: active
- id: SC-RESET-ASYNC-CLEAR
  requirement: CF-RESET-EMPTY
  stimulus: 先经合法入队使至少一条唯一 line 在已提交集合中（age 0..3 内可命中）；随后在两个 clock 上升沿之间的间隙将 reset 拉高（异步高有效），同时 io_ld_in_{0,1,2}_valid 保持 0；查询接收端在
    reset 高电平期间不等待时钟沿即对原命中 line 发 io_query_i_req_valid=1 并观察 resp；reset 保持高至少 3 个空闲上升沿后释放，释放后继续查询旧 line 与边界值。
  expected: reset 拉高后立即（无需时钟沿）清空复位域，原命中 line 的 io_query_i_resp 当拍变为 0；清洁释放后旧 line 仍为 miss，直到新的合法入队使其可见。
  oracle: 独立异步复位模型（依据 CF-RESET-EMPTY 候选要求与 design spec §2.2，当前 inferred）：reset=1 立即把已提交集合置空。
  completion: 复位拉高前后同一组合拍查询形成对照（前命中、后 0），释放后旧 line 连续 miss；确认复位期间无入队且释放前有至少 3 个空闲上升沿。
  status: active
- id: SC-RESET-LONG-CONTROL
  requirement: CF-RESET-PIPELINE
  stimulus: 先在合法流量下使若干唯一 line 在途（覆盖刚入队与 age3 边界），然后在 io_ld_in_{0,1,2}_valid=0 下施加 reset=1 并保持至少 3 个空闲 clock 上升沿以冲净无复位 last3CycleAlloc_REG/_1/_2，再释放；释放后查询旧
    line，并重新施加一组 3 端口合法入队与逐拍查询。
  expected: 清洁长复位后旧 line 全部 miss；释放后新入队 line 在下一拍起按 age0..3 命中、age4 起 miss，不出现因残留出队计数导致的 deqPtr 越位或永久偏移。
  oracle: 独立复位/生命周期模型（依据 CF-RESET-PIPELINE 清洁对照与 CF-LIFETIME 候选要求，当前 inferred）：复位清空全部状态含延迟链，新流量从空状态演化。
  completion: 旧 line 释放后全 miss；新流量完整观察 4 拍命中与到期 miss 的精确拍点并与独立历史逐拍一致；作为短复位场景的成对清洁控制，不代替短复位证明。
  status: active
- id: SC-ENQ-SINGLE-PORT
  requirement: CF-ENQ
  stimulus: 清洁复位后，上游在某一 clock 上升沿 E0 仅在一个端口 i（i=0,1,2 分别定向）置 io_ld_in_i_valid=1，送唯一 (idx,way)（如 idx=0x00/way=0、idx=0xFF/way=3）；同拍其余
    ld_in 端口 valid=0；E0 之后的下一拍起由查询接收端用 req_valid=1 查询该 (idx,way) 及不同 idx/way。io_ld_in_i 无 ready 握手，valid 在上升沿被采样。
  expected: 被采样入队后下一拍（age0）起该 (idx,way) 命中 resp=1，不同 (idx,way) 为 0；端口 0/1/2 单独使用都生效，无效端口不产生额外命中；写入 payload 完整。
  oracle: 独立提交历史集合（依据 CF-ENQ 候选要求与 design spec §2.1/§3，当前 inferred）：E0 采样到的有效 (idx,way) 集合。
  completion: 每个端口单独至少一次入队并在下一拍比较命中/未命中；确认无同拍可见（与 SC-SAME-CYCLE-ENQ-QUERY 交叉）；入队后观察 4 拍并按生命周期检查到期 miss。
  status: active
- id: SC-ENQ-MULTI-PORT
  requirement: CF-ENQ
  stimulus: 上游在同一上升沿 E0 同时置两个或三个 io_ld_in_i_valid=1，送彼此可区分的不同 (idx,way)（覆盖端口 0+1、0+2、1+2、0+1+2 组合），其余端口 valid=0；下一拍起查询接收端逐拍查询每个
    line 及非匹配 line。
  expected: 同拍所有有效端口送入的 line 在 E0 后下一拍同时命中；无效端口 payload 不命中；该批次在 E0 后第 4 个上升沿 E4 一并清除（age0..3 命中、age4 起 miss）；三个有效端口不丢失、不相互覆盖。
  oracle: 独立批提交历史（依据 CF-ENQ/CF-LIFETIME 候选要求，当前 inferred）：每个上升沿记录有效端口集合与对应 (idx,way)，按批次 age 计算可见集合。
  completion: 覆盖 2 端口与 3 端口组合；每批在 age0..3 与 age4 后逐拍比较；确认批内所有 line 同时可见与同时到期；同拍批内物理槽位先后顺序不可由公开 resp 区分，单列 gap 而不作为已证明项。
  status: active
- id: SC-ENQ-PAYLOAD-BOUNDARY
  requirement: CF-ENQ
  stimulus: 上游经合法端口在独立周期分别入队边界与全位宽组合：(idx,way)=(0x00,0)、(0xFF,3)、(0x80,2)、(0x7F,1)；对每条 line 在 age0 窗口由查询接收端查询精确 (idx,way)，并分别构造
    idx 任一位翻转或 way 任一位翻转的邻近值（覆盖 8 位 idx 与 2 位 way 的逐位差异），以及只匹配 idx 不匹配 way、只匹配 way 不匹配 idx 的请求。
  expected: 精确 (idx,way) 全等时 resp=1；任一 idx 位或 way 位不同则 resp=0；不发生位宽截断（高位 idx 被忽略）或仅按 idx 比较的错误命中；边界值 0x00/0xFF 与 way 0/3 均按完整
    8+2 位比较。
  oracle: 独立全等比较模型（依据 CF-QUERY/CF-ENQ 候选要求，当前 inferred）：8 位 idx + 2 位 way 逐位相等且 valid entry 存在；不读取 DUT 内部。
  completion: 每条边界 line 至少覆盖精确命中与每位翻转 miss；查询与入队时序满足年龄窗口；三个查询端口至少各承担一次比较；窗口结束确认无残留。
  status: active
- id: SC-ENQ-INVALID-PORT
  requirement: CF-ENQ
  stimulus: 上游在上升沿仅使一个或两个端口有效，同时在无效端口驱动非零 idx/way（如无效端口送 0xFF/3 或与有效端口相同/不同的 line）；定向覆盖仅端口 1 有效、仅端口 2 有效、端口 0+2 有效等组合；下一拍起查询有效与无效端口
    payload。
  expected: 只有 valid=1 端口对应的 (idx,way) 进入已提交集合；无效端口 payload 不产生命中；有效端口写入从当前 enqPtr 起连续槽位，使该批次在 E0 后第 4 个上升沿按有效端口数量清除（例如仅端口
    2 有效时 age4 起也正确 miss，不因固定槽号偏移残留）。
  oracle: 独立按 valid 过滤的批提交历史（依据 CF-ENQ 候选要求与 design spec §3 行为族 G-ENQ，当前 inferred）。
  completion: 覆盖单有效端口（含非 0 端口）与含无效端口的 2/3 端口组合；逐拍比较命中集合与 E4 到期；确认无效端口 payload 永不命中且有效批次按数量到期。
  status: active
- id: SC-QUERY-HIT-MISS
  requirement: CF-QUERY
  stimulus: 先合法入队至少 3 条不同 (idx,way)；在已提交窗口内查询接收端在三个 query 端口分别驱动：精确命中请求、idx 相同 way 不同的未命中请求、idx 不同 way 相同的未命中请求、以及 io_query_i_req_valid=0
    但 idx/way 与已入队 line 相同的请求；在同一组合拍采样 resp。
  expected: 命中请求 resp=1；任一字段不同的未命中请求 resp=0；req_valid=0 时即使 idx/way 匹配 resp 也恒为 0；三个端口各自独立给出与请求对应的结果，不共享响应。
  oracle: 独立已提交集合成员测试模型（依据 CF-QUERY 候选要求，当前 inferred）：逐端口独立计算 valid(req_valid && exists entry matching idx&way)。
  completion: 每个端口覆盖 hit、miss、req_valid=0 强制 0 三类结果域；同一拍采样三端口并逐项比较；确认无跨拍延迟或错误保持。
  status: active
- id: SC-QUERY-PARALLEL-IND
  requirement: CF-QUERY
  stimulus: 在已提交集合含多条 line 时，同一组合拍让 io_query_0/1/2 分别请求不同目标（如端口 0 命中 A、端口 1 未命中 C、端口 2 req_valid=0 请求 B），下一拍交换端口请求分配（端口 0
    未命中、端口 1 命中 B、端口 2 命中 A），连续若干拍保持或更换请求；每拍在上升沿前采样三路 resp。
  expected: 三路 resp 各自只由本端口 req_valid/req_bits 与共享已提交集合决定，互不串扰、不因其他端口命中而置 1；端口交换后结果随各自请求正确变化；req_valid=0 端口保持 0。
  oracle: 独立三端口并行成员测试模型（依据 CF-QUERY 候选要求，当前 inferred）：共享同一已提交集合，端口间无状态耦合。
  completion: 至少覆盖命中/未命中/无效三类在三个端口上的轮换分配；逐拍比较三端口快照；确认共享集合改变前响应稳定。
  status: active
- id: SC-QUERY-COMBINATIONAL
  requirement: CF-QUERY
  stimulus: 已提交集合固定后，查询接收端在相邻两个 clock 上升沿之间（时钟保持稳定、不等待新沿）多次改变 io_query_i_req_valid 与 idx/way，分别从命中改为未命中、从未命中改为命中、从有效改为 req_valid=0，并在每次改变后的同一组合拍读取
    io_query_i_resp；同时保持 io_ld_in_{0,1,2}_valid=0 不改变已提交集合。
  expected: resp 随同拍请求输入组合变化立即更新，无跨拍寄存延迟；命中→未命中或 req_valid 1→0 当拍即变 0，未命中→命中当拍即变 1；三个端口均如此。
  oracle: 独立组合传播语义（依据 CF-QUERY 的 timing 纯组合候选要求，当前 inferred）：resp 为当前 req 与当前已提交集合的组合函数。
  completion: 在不推进时钟沿的同一拍内完成至少一次命中↔未命中与有效↔无效切换并读取正确 resp；再推进上升沿确认查询请求未改变已提交集合（无副作用）。
  status: active
- id: SC-LIFETIME-SINGLE
  requirement: CF-LIFETIME
  stimulus: 清洁复位后，上游在上升沿 E0 仅入队一条唯一 (idx,way)=L（其余端口 valid=0），随后停止入队；查询接收端在 E0 之前的入队拍查询 L，并在 E0 后连续每个组合拍（age0..age5）用 req_valid=1
    查询 L；同时查询一个不同 line 作对照。
  expected: E0 入队拍同拍查询 L 为 0（同拍入队不可见）；E0 后 age0、age1、age2、age3 四个连续周期查询 L 均为 1；E0 后第 4 个上升沿 E4 清除后（age4 起）查询 L 为 0；对照 line
    全程 0；清除后持续 miss 无残留。
  oracle: 独立生命周期模型（依据 CF-LIFETIME 候选要求与 design spec §3，当前 inferred）：每条入队记录在入队沿后可见 4 个连续周期并在第 4 个后续上升沿按该沿入队数清除。
  completion: 逐拍记录 E0 前、age0..age4 及之后至少一拍的全部 query 响应并与模型比较，确认精确拍点（不早一拍、不晚一拍）；三端口至少各覆盖一次；窗口内无额外入队。
  status: active
- id: SC-LIFETIME-BATCH
  requirement: CF-LIFETIME
  stimulus: 在连续上升沿按不同批大小入队：E0 入队 1 条（端口 0）、E1 入队 3 条（端口 0/1/2）、E2 不入队、E3 入队 2 条（端口 1/2），各批使用互不相同的唯一 line；查询接收端从 E0 后逐拍查询所有批的
    line，至少覆盖到 E3 后第 5 拍。
  expected: 每批独立在其入队沿后 age0..3 命中、在其第 4 个后续上升沿（E0→E4、E1→E5、E3→E7）清除后 miss；清除数量与该拍有效入队数一致，不误删其他批仍在有效期内的 line；deqPtr 按各批数量推进，不发生批次错位。
  oracle: 独立批生命周期/延迟队列模型（依据 CF-LIFETIME 候选要求，当前 inferred）：每拍入队数量延迟 4 拍后清除对应数量的最早槽位。
  completion: 每批至少观察 age0 与到期后 miss 的精确拍点，并核对跨批重叠窗口内其他批 line 不被提前清除；全部被查询 line 的逐拍命中集合与独立模型一致。
  status: active
- id: SC-CAPACITY-WRAP
  requirement: CF-CAPACITY
  stimulus: 清洁复位后，上游以连续 3 端口满带宽（每拍 3 条不同唯一 line）驱动至少 6 个上升沿，使累计入队超过 15 个物理槽位并触发 enqPtr/deqPtr 按 15 回绕；同时每拍查询接收端查询当前在途及已到期
    line（逐拍抽样覆盖全部活跃 line 与关键边界 line）；保持任一时刻候选合法在途占用不超过 12。
  expected: 稳态每拍有 4 个批次（12 条）在途，最老批次在入队后第 4 个上升沿清除；指针回绕后新入队只覆盖已出队槽位，不覆盖仍有效 entry；每条唯一 line 在 age0..3 命中、age4 起 miss，无别名、无丢失、无提前覆盖；15
    槽边界处行为与独立环形模型一致。
  oracle: 独立 15 槽环形 FIFO/批延迟模型（依据 CF-CAPACITY/CF-LIFETIME 候选要求，当前 inferred，合法在途上限 12 待确认）：按候选合法域演化并禁止覆盖仍有效槽位。
  completion: 至少完成一次 enqPtr 从 14 回绕到 0 与对应 deqPtr 回绕；比较回绕前后所有活跃 line 的逐拍命中；确认满带宽稳态占用不超过 12；结束后排空并确认全 miss。
  status: active
- id: SC-CAPACITY-DUP
  requirement: CF-CAPACITY
  stimulus: 上游在不同周期入队相同 (idx,way) 形成多份物理 entry：E0 入队 line L 一次、E2 再次入队 L（其余拍可穿插其他唯一 line 作对照）；查询接收端从 E0 后逐拍查询 L 直到 E2 后第 4
    个上升沿之后，并穿插查询对照 line。
  expected: L 在任一副本有效期内命中；E4 第一个副本到期清除后，因 E2 副本仍有效（age2..3）L 仍命中；直到 E2 副本在其第 4 个后续上升沿清除后（age4）L 才 miss；对照 line 生命周期不受重复 L
    影响；重复 L 不导致对照 line 被误清或指针错位。
  oracle: 独立多重集合/逐 entry 生命周期模型（依据 CF-CAPACITY 与 design spec §4 OBS-DUP-REMOVE，当前 inferred）：重复身份允许多个有效副本，存在性查询为任一有效副本命中。
  completion: 观察 L 命中跨过第一副本到期仍保持，再在第二副本到期后准确转为 miss；确认重复入队未掩盖 dequeue 计数错误（对照 line 到期拍点正确）；结束后全 miss。
  status: active
- id: SC-CAPACITY-OVERFLOW
  requirement: CF-CAPACITY
  stimulus: 在容量合同确认后，构造在途占用达 13、14、15 及满后继续 valid 入队的边界流量，并尝试同槽 dequeue/enqueue 碰撞；当前仅作为未确认域记录，不实现为合法功能反例。
  expected: 待 producer/设计 owner 确认合法在途上限（候选 12）及占用 13..15/满时是否接受或静默丢弃后再定义；公开端口无 ready/error/occupancy 可观察，不能以 RTL canAlloc
    行为直接作独立期望。
  oracle: 尚无已确认独立依据；需 producer 合同与占用/拒绝观察或上层接口（basis=open）。
  completion: 合同确认并给出可观察判据后补定向场景并逐拍比较；当前不得关闭或计为 PASS。
  status: deferred
  reason: 合法在途上限 12 与 13..15/满溢出的接受或丢弃语义来自实现与历史报告，basis=open，且无公开拒绝/占用端口；关闭条件为 owner 确认上限与溢出处置（必要时增加观察接口）。
- id: SC-SAME-CYCLE-ENQ-QUERY
  requirement: CF-SAME-CYCLE
  stimulus: 已提交集合先含一条唯一 line B（处于 age0..3）；在上升沿 E 所在拍，上游经 io_ld_in_0 送入新的唯一 line A（valid=1），同一组合拍查询接收端分别在三个 query 端口查询 A 与
    B；E 后下一拍再次查询 A 与 B。
  expected: E 所在拍（入队沿之前）查询 A 为 0（同拍入队使用已提交集合，不可见），查询 B 为 1；E 之后下一拍（age0）查询 A 为 1、B 仍为 1（若 B 未到期）；查询请求不改变已提交集合。
  oracle: 独立已提交集合历史（依据 CF-SAME-CYCLE 候选要求与 design spec §2.2/§3，当前 inferred）：只在上升沿把有效 ld_in 加入集合，查询读集合当前值。
  completion: 同一拍对照 A/B 的 resp，再在 E 后一拍复核 A 变 1；覆盖三查询端口至少各一次；确认无同拍旁路且无查询副作用。
  status: active
- id: SC-SAME-SLOT-COLLISION
  requirement: CF-SAME-CYCLE
  stimulus: 仅在同槽 dequeue 清除与 enqueue 写入同一物理槽位的条件被确认可达后，构造占用接近满且 deqPtr 槽位与 enqPtr 槽位重合的合法流量，并在碰撞前后逐拍查询新入队 line 与旧 line；当前不构造非法或未确认域流量。
  expected: 尚未确定：功能点 CF-FP-006 称新入队优先（下一拍新 line 命中），生成 RTL CounterFilter.sv#L500-L574 显示 dequeue 清除优先（新 payload 写入但 valid=0）；两侧冲突，需
    owner 确认独立语义后才定义期望。
  oracle: 尚无一致独立依据；保留 CF-FP-006 与 CounterFilter.sv#L500-L574 双方证据，不按任一侧改写期望。
  completion: 确认优先级与可达性后，用可区分新旧 line 的前后拍观察与成对正负样本比较；当前保持 deferred，不计 PASS。
  status: deferred
  reason: CF-FP-006 与生成 RTL 的同槽优先级相反，且合法上限 12 下可达性未确认；关闭条件为设计 owner 确认优先级/可达性并提供独立合同。
- id: SC-RESET-PIPELINE-SHORT
  requirement: CF-RESET-PIPELINE
  stimulus: 与 SC-RESET-LONG-CONTROL 相同的前态（有在途批次与残留出队计数），但在复位释放前只保留 0 或 1 个空闲 clock 上升沿（不足以冲净无复位 last3CycleAlloc_REG/_1/_2），reset
    高电平期间 io_ld_in_{0,1,2}_valid 保持 0；释放后立即查询旧 line 并施加新合法入队/查询。
  expected: 尚未确认：短复位后无复位三级延迟链可能残留旧值并在后续上升沿触发额外出队，使 deqPtr 越过 enqPtr；具体首沿响应与是否永久偏移需 owner 确认预期，当前不能定义 PASS 判据。
  oracle: 尚无已确认独立依据；清洁长复位对照由 SC-RESET-LONG-CONTROL 提供，不以 5 拍规避外推短复位通过。
  completion: owner 确认修复方案或系统复位长度合同后，定义精确期望并做短/长复位成对比较；当前不得关闭。
  status: deferred
  reason: RTL last3CycleAlloc_REG/_1/_2 位于无复位块（CounterFilter.sv#L608-L612），属开放缺陷候选；关闭条件为上游修复或系统保证复位长度并提供独立预期。
- id: SC-LEGAL-DOMAIN-MAX
  requirement: CF-LEGAL-DOMAIN
  stimulus: 上游按 producer 合法域候选（每拍最多 3 端口、条目可见 4 拍、在途占用不超过 12）驱动含满带宽与稀疏混合的合法流量，不触发 FIFO 满；查询接收端逐拍查询所有在途与到期 line；公开端口本就不存在 ready/error/occupancy
    反馈，不虚构握手。
  expected: 合法域内每次 io_ld_in_i_valid=1 均被接受并下一拍起可见，无静默丢弃；查询结果与独立在途历史一致；所有有效入队最终按生命周期清除；不要求也不检查 DUT 提供拒绝或占用反馈。
  oracle: 独立 producer 合法域与批生命周期模型（依据 CF-LEGAL-DOMAIN/CF-CAPACITY 候选要求与 design spec §2.4，当前 open，候选上限 12 待确认）。
  completion: 覆盖满带宽稳态与稀疏/单端口流量；确认合法域内无丢失、无越界请求；逐拍比较命中集合；记录该场景依赖候选上限 12 的 inferred/open 依据，不外推至 13..15。
  status: active
- id: SC-LEGAL-DOMAIN-OVERFLOW
  requirement: CF-LEGAL-DOMAIN
  stimulus: 仅在明确标记为诊断或未确认域的前提下，构造在途占用超过 12 至满（15）及满后继续 valid 入队的流量；不得作为合法功能反例。
  expected: 尚未确认：DUT 在满时经内部 canAlloc 静默拒绝且无 ready/error/occupancy 输出，溢出条目是否应被接受、丢弃或需上层保证不可达待 owner 合同确认。
  oracle: 尚无已确认独立依据；公开端口无拒绝/占用观察，生成 RTL 不含 Chisel assert（basis=open）。
  completion: 取得 producer 合同与所需观察接口后定义期望并做合法/越界成对比较；当前保持 deferred。
  status: deferred
  reason: 合法上限与溢出处置 basis=open 且无公开拒绝/占用观察端口（OBS-OCCUPANCY/OBS-OVERFLOW）；关闭条件为 owner 合同确认或增加观察依据。
```
