
# BitMapFreeList_3 验证规格

## 范围与依据状态

本规格在 `ut_document_mode=derive` 下维护 BitMapFreeList_3 的行为等价类、场景与完成义务。
设计来源为 `ut_project/docs/spec/design/BitMapFreeList_3.md`（全部 requirement 当前为
`inferred` 或 `open`，无 `confirmed` 独立权威输入）；场景中所有 expected 都是候选合同
下的计划性判据，尚未执行，不表示 PASS。实际运行结果由后续同轮运行与报告给出。

本层 DUT 接口为：输入 `clock`、`reset`、`io_freeBitmap[15:0]`（电平快照，非释放脉冲）、
`io_allocateCount[1:0]`；输出 `io_canAllocate_0..2`（连续有效前缀）与
`io_allocateSlot_0..2`（仅 `canAllocate_rank=1` 时有效，否则 don't-care）。本 DUT 无
`valid/ready`、`allocateReq`、`empty`、`validCount`、`flush` 或时钟使能端口，
输入在每个 `clock` 上升沿被无条件采样；上游接口角色（单元测试中代驱 LoadQueueUncache
一侧）负责提供合法 `io_freeBitmap` 与合法 `io_allocateCount`，下游接收端在稳定拍
（上升沿前组合有效前缀）读取有效 offer，并在上升沿后观察下一拍有效前缀与后续分配。

## 行为等价类与来源映射

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/比较位置 | 状态 |
|---|---|---|---|---|---|
| G-RESET / S-RESET-INIT | 异步复位后释放，期间不驱动分配/释放 | 复位初态固定答案 + 后续合法分配 | 正确：初始 canAllocate=111、offer=0,1,2 且旧槽位不返回；错误：残留旧所有权或初态错误 | 复位期间与释放后稳定拍输出 + 后续分配序列 | planned |
| G-RESET / S-RESET-ACTIVE | 持有或积压历史后施加复位（候选持续≥3拍） | 复位取消与最小拍数口径未确认，单列分解 | 权威合同缺失，正确/错误判据待确认 | 复位沿前后输出与后续新身份事务 | gap |
| G-ALLOC / S-ALLOC-SINGLE、S-ALLOC-BATCH | 复位后及窗口非空，合法 `allocateCount=0/1/2/3` | 按消耗 1 槽与 2/3 槽满带宽拆分；offset 顺序由独立账本给出 | 正确：返回窗口头起 k 个唯一槽位并同沿退出窗口/保留；错误：错序、重复、越界或未退出 | 上升沿前有效 offer + 上升沿后前缀/后续分配 | planned |
| G-IDLE / S-IDLE-HOLD | `allocateCount=0` 且无新补入（refillBitmap=0 或 windowCount=6） | 覆盖满窗口、部分占用无新补入、耗尽三前态 | 正确：多拍有效输出不变且后续顺序保留；错误：无请求状态漂移或 offer 改变 | 连续稳定拍与上升沿后输出快照 | planned |
| G-CAPACITY / S-CAP-DRAIN、S-CAP-RECOVER | 合法连续分配到全 16 槽位被持有致窗口耗尽，再释放恢复 | 按耗尽边界与恢复两阶段拆分；canAllocate 仅暴露阈值 | 正确：前缀连续且耗尽为 000；错误：非连续前缀、耗尽仍承诺或恢复错误 | 每拍 `io_canAllocate[2:0]` 与有效 `io_allocateSlot` 对应 | planned |
| G-RETURN / S-RETURN-ONE | 已持有槽位通过 `io_freeBitmap` bit 0→1 合法释放，窗口有空位或后续有空位 | 单槽释放使可见拍与身份唯一，避开多槽顺序冲突 | 正确：释放拍组合入选、上升沿写入、下一拍起 offer 且仅一次；错误：提前/丢失/重复 | 释放拍输入快照与后续各拍有效 offer/分配 | planned |
| G-CONGESTION / S-CONGEST-MULTI | 同时或连续释放使可补入数超过单拍上限 3 或窗口容量不足 | 积压只比较集合守恒与次数，顺序留给 FL-ORDER | 正确：未入选保留后续拍全部返回各一次；错误：丢失、重复、未释放槽位出现 | 跨拍 freeBitmap、有效 offer 与分配身份对账 | planned |
| G-OVERLAP / S-OVERLAP-ALLOC-FREE、S-OVERLAP-RESERVED-GUARD | 同沿合法分配与释放/补入重叠，含保留槽位仍为 1 的前态 | 分别检验同沿更新总量守恒与保留位图防同拍重补 | 正确：分配与补入集合不交、容量按拍初 windowCount；错误：同拍既分配又补回或容量被同拍分配放大 | 同拍输入前后快照与账本联合更新比较 | planned |
| G-WRAP / S-WRAP-WINDOW、S-WRAP-POOL | 多轮分配/释放覆盖窗口 6 回绕与 16 槽池跨 15→0 | 窗口非 2 幂回绕与槽位池回绕分开覆盖 | 正确：回绕后循环位置正确、槽位 0..15 无重复越界；错误：错序、跳槽、陈旧槽位 | 回绕附近逐拍有效 offer 与逐槽位身份记录 | planned |
| G-PREFETCH / S-PREFETCH-VISIBLE | 窗口空后恢复、连续满带宽、释放后下一拍/多拍观察 | 新归还可见延迟与 don't-care 语义独立于单槽身份 | 正确：新归还最早下一拍可见且不交付陈旧/已分配槽位；错误：提前可用、陈旧交付 | 每拍有效前缀内 offer 与独立可见性账本 | planned |
| G-ORDER / S-ORDER-RECLAIM | 乱序释放、同通道/多通道混合（合同确认后） | 文档通道模型与 RTL 升序前缀冲突，无法合并为单一 oracle | 无权威答案，不建立 expected | 待合同确认后建立独立回收账本比较 | gap |

## 类别 × 响应结果域矩阵

列取本 DUT 适用结果域；`planned` 仅表示计划，不是 PASS。`na`、`out-of-domain`、`gap`
均写原因与承接，未执行计划不标 PASS。

| 行为族 | 正常有效 offer/分配 | 耗尽/无有效 offer | 延迟回收/积压恢复 | 同拍重叠/守恒 | 回绕边界 | 复位重建 | 无效 offer don't-care | 顺序规则(open) | 非适用域 |
|---|---|---|---|---|---|---|---|---|---|
| G-RESET | planned S-RESET-INIT | na：耗尽由 G-CAPACITY 覆盖 | gap S-RESET-ACTIVE：活动/积压复位取消合同待确认 | na：复位期间不驱动分配/释放（规格 2.1/2.3） | na：回绕见 G-WRAP | planned S-RESET-INIT；gap S-RESET-ACTIVE | na：初始前缀为 111，无无效前缀义务 | na：初始 offer 非回收顺序 | na：无故障/错误响应端口 |
| G-ALLOC | planned S-ALLOC-SINGLE、S-ALLOC-BATCH | na：耗尽由 G-CAPACITY 覆盖 | na：回收延迟见 G-RETURN | na：同拍重叠由 G-OVERLAP 承接 | na：回绕由 G-WRAP 承接 | na：复位初态由 G-RESET 承接 | planned S-ALLOC-BATCH（仅比较有效前缀） | na：无回收顺序义务 | na：无 valid/ready 握手与错误端口；out-of-domain：压紧 offset/lane 选择归上层 |
| G-IDLE | planned S-IDLE-HOLD | planned S-IDLE-HOLD（全部 16 槽持有耗尽态空拍保持 000） | na：无新补入时保持由本族覆盖，延迟回收见 G-RETURN | na：本族要求无同拍重叠，见 G-OVERLAP | na：回绕由 G-WRAP 覆盖 | na：复位初态由 G-RESET 覆盖 | na：空拍不新增无效 offer 义务 | na：空拍无回收顺序 | na：无握手/错误端口 |
| G-CAPACITY | planned S-CAP-RECOVER | planned S-CAP-DRAIN（耗尽为 000 且无有效 offer） | planned S-CAP-RECOVER（释放后恢复承诺） | na：同拍容量判定见 G-OVERLAP | planned S-WRAP-WINDOW（回绕附近前缀） | planned S-RESET-INIT（初始 111） | planned S-PREFETCH-VISIBLE（rank=0 的 offer 不比较） | na：容量不依赖顺序规则 | out-of-domain：validCount/empty 无输出端口，完整占用由上层或新增接口承接（OBS-MISSING） |
| G-RETURN | planned S-RETURN-ONE | planned S-CAP-RECOVER（耗尽后释放恢复） | planned S-RETURN-ONE、S-CONGEST-MULTI | planned S-OVERLAP-ALLOC-FREE | planned S-WRAP-WINDOW（跨回绕回收） | na：复位取消见 G-RESET | planned S-PREFETCH-VISIBLE（释放拍不可提前消费） | gap S-ORDER-RECLAIM：多槽同拍入选顺序冲突 | na：无故障/错误端口 |
| G-CONGESTION | planned S-CONGEST-MULTI（最终全部回收） | planned S-CONGEST-MULTI（窗口满/耗尽邻近） | planned S-CONGEST-MULTI（积压分拍补入） | planned S-OVERLAP-ALLOC-FREE（释放+分配同拍） | na：回绕由 G-WRAP 覆盖，积压与该编号回绕独立 | gap S-RESET-ACTIVE：积压期间复位取消未确认 | na：积压不引入无效 offer 观察 | gap S-ORDER-RECLAIM：多槽积压返回顺序 open | na：无故障/错误端口 |
| G-OVERLAP | planned S-OVERLAP-ALLOC-FREE | planned S-OVERLAP-ALLOC-FREE（近满/空及合法 k） | planned S-OVERLAP-ALLOC-FREE（新释放本拍入选、下一拍可见） | planned S-OVERLAP-ALLOC-FREE、S-OVERLAP-RESERVED-GUARD | na：回绕由 G-WRAP 覆盖 | na：复位初态见 G-RESET | na：同拍只比较有效前缀内 offer | gap S-ORDER-RECLAIM：同拍多槽补入选顺序 open | na：无故障/错误端口 |
| G-WRAP | planned S-WRAP-WINDOW、S-WRAP-POOL | planned S-CAP-DRAIN（跨全池耗尽） | planned S-WRAP-WINDOW（回绕后回收再分配） | na：同拍重叠见 G-OVERLAP | planned S-WRAP-WINDOW、S-WRAP-POOL | na：复位初态见 G-RESET | planned S-WRAP-WINDOW（仅比较有效前缀） | gap S-ORDER-RECLAIM：回收顺序冲突 | na：无故障/错误端口 |
| G-PREFETCH | planned S-PREFETCH-VISIBLE | planned S-PREFETCH-VISIBLE（空后恢复） | planned S-PREFETCH-VISIBLE、S-RETURN-ONE | planned S-OVERLAP-ALLOC-FREE | na：回绕由 G-WRAP 覆盖 | gap：复位后 warm-up/预分配初始化窗口口径待确认（FL-PREFETCH next_action） | planned S-PREFETCH-VISIBLE（rank=0 不比较） | gap S-ORDER-RECLAIM：新归还入选顺序 open | out-of-domain：上层 freeBitmap 与持有状态时序一致性归 LoadQueueUncache 承接；na：无错误端口 |
| G-ORDER | gap S-ORDER-RECLAIM | na：顺序规则与容量耗尽独立 | gap S-ORDER-RECLAIM | gap S-ORDER-RECLAIM（同拍多槽顺序 open） | na：回绕与顺序规则独立 | na：复位重建无回收顺序 | na：无无效 offer 顺序义务 | gap S-ORDER-RECLAIM：文档 slot modulo 4 通道模型与 RTL 全局升序前缀冲突 | na：无故障/错误端口 |

## 场景与完成义务

所有场景以硬件端口事务描述：上游接口角色在 `clock` 上升沿前稳定驱动 `io_freeBitmap`
电平快照与 `io_allocateCount`（每上升沿无条件采样，无握手），并在分配生效后把已确认
槽位的 `io_freeBitmap` 位更新为 0 以维持合法持有域；下游接收端在稳定拍按
`io_canAllocate_rank=1` 的有效前缀读取 `io_allocateSlot_rank`，在上升沿后核对下一拍
前缀与后续分配。`canAllocate_rank=0` 对应的 `io_allocateSlot_rank` 一律不比较。
以下 `expected` 均由独立窗口/所有权/延迟回收账本按输入历史重建，不读取 DUT 内部寄存器，
不照抄 RTL 边界表达式；来源均为 `inferred` 候选合同，`open` 项不建立伪造答案。

| 场景 ID | requirement | 合法前提与历史 | 覆盖结果域/关键交叉 | 区分性（正确 vs 代表性错误） | 状态 |
|---|---|---|---|---|---|
| S-RESET-INIT | FL-RESET | 初始异步复位，期间不驱动分配/释放，释放后合法输入 | 复位重建、初始 offer | 正确初始 111/0,1,2 且旧所有权不返回；错误为初态非 0,1,2 或旧槽位泄漏 | active |
| S-RESET-ACTIVE | FL-RESET | 持有/积压历史后活动复位（候选≥3拍） | 活动复位取消 | 合同缺失，无法定义区分性 expected | deferred |
| S-ALLOC-SINGLE | FL-ALLOC | 满窗口/非空，`allocateCount=1`，合法 bitmap | 单槽分配与退出窗口 | 正确返回头部槽位并推进；错误为错槽、未退出或重复 | active |
| S-ALLOC-BATCH | FL-ALLOC | 余量≥k，`allocateCount=k∈{2,3}` | 部分批次/满带宽分配 | 正确返回头起 k 个唯一槽位；错误为错序、重复、越界 | active |
| S-IDLE-HOLD | FL-IDLE | 满窗口、部分占用无新补入、全 16 槽持有耗尽三前态，`allocateCount=0` 且 refillBitmap=0 或 windowCount=6，多拍 | 空拍保持、耗尽保持 | 正确输出多拍不变且后续顺序保留；错误为无请求漂移或 offer 改变 | active |
| S-CAP-DRAIN | FL-CAPACITY | 连续合法分配到全 16 槽持有、窗口耗尽，覆盖余 3/2/1/0 与 rank=0 don't-care | 耗尽边界、无效 offer | 正确前缀连续、耗尽 000 无有效 offer；错误为前缀不连续或虚假承诺 | active |
| S-CAP-RECOVER | FL-CAPACITY | 耗尽或余量<3 时合法释放并在后续拍分配 | 耗尽后恢复承诺 | 正确按账本恢复前缀与 offer；错误为恢复延迟错误或重复承诺 | active |
| S-RETURN-ONE | FL-RETURN | 分配持有若干槽位，单槽合法释放（bit 0→1，窗口有空位或后续有空位） | 单槽延迟回收、窗口满等待 | 正确上一拍组合入选、上升沿写入、下一拍起可见一次；错误为提前/丢失/重复 | active |
| S-CONGEST-MULTI | FL-CONGESTION | 一次/连续释放多槽使可补入>3 或窗口不足，随后合法分配直到结清 | 积压分拍返回、集合守恒 | 正确全部释放槽位各返回一次；错误为丢失、重复、未释放槽位出现；顺序不下结论 | active |
| S-OVERLAP-ALLOC-FREE | FL-OVERLAP | 同拍 `allocateCount>0` 与其他已持有槽位释放，覆盖窗口空/近满、k=1..3 | 同拍分配与补入重叠 | 正确无交集、容量按拍初 windowCount、总量守恒；错误为同拍既分配又补回或同拍分配扩大补入空间 | active |
| S-OVERLAP-RESERVED-GUARD | FL-OVERLAP | 即将被确认的保留槽位同拍仍保持 bitmap=1，另有非保留新释放；上升沿后合法更新 bitmap | 保留位图防同拍重补 | 正确保留槽位不进入同拍 refill 且仅按分配退出；错误为同拍被重新补回造成双份所有权 | active |
| S-WRAP-WINDOW | FL-WRAP | 多轮分配/释放跨窗口 head/tail 5→0，含 2/3 槽跨界推进与空后恢复 | 非 2 幂窗口回绕 | 正确循环位置正确、无错序/重复/陈旧；错误为跳槽或回绕错位 | active |
| S-WRAP-POOL | FL-WRAP | 完整分配/释放覆盖 16 槽池至少两轮，含 15→0 | 槽位编号回绕与互斥 | 正确槽位 0..15 各返回一次无越界；错误为越界、重复或旧所有权滞留 | active |
| S-PREFETCH-VISIBLE | FL-PREFETCH | 窗口空后恢复、连续满带宽、部分→满批次、释放后下一拍/多拍；复位初态另行记录 | 可见延迟、don't-care、无陈旧交付 | 正确新归还下一拍才可见且 rank=0 不比较；错误为提前可用或陈旧槽位交付 | active |
| S-ORDER-RECLAIM | FL-ORDER | 权威合同确认后构造乱序释放、同/多通道混合与通知同拍 | 回收顺序规则（open） | 文档通道模型与 RTL 升序前缀冲突，无独立正确算法；当前不建立 expected | deferred |

## 大空间与抽样理由

`io_freeBitmap` 有 16 位、窗口 6 项、槽位池 16，存在远大于定向样本的位图组合与历史序列。
本规格不要求全笛卡尔积：按行为等价类选择可区分正误的定向样本覆盖合法边界（单槽/多槽、
`allocateCount`=0/1/2/3、窗口满/部分/耗尽、余 1/2/3/0、rank=0 don't-care、回绕 5→0
与 15→0、同拍分配+释放、积压超过能力/容量），并对关键交叉（保留槽位同拍分配、耗尽后恢复、
多槽积压）各设定向场景。`io_allocateCount > popcount(io_canAllocate)`、释放未持有槽位、
对保留槽位制造不一致 0、重复释放和复位期间分配/释放均属非法域，仅可作端口压力/负对照，
不计功能覆盖；不通过扩大非法激励换取覆盖。随机或扩展样本只在大空间上补充，不替代上述
定向义务与独立比较。

## 独立 oracle、观察点与禁止副作用

- oracle 来源与适用域：独立窗口账本（窗口头/尾 FIFO 位置、窗口占用计数）与所有权账本
  （16 槽位持有/保留集合、按输入历史演化）以及延迟回收账本（释放拍输入、下一拍可见）。
  依据为 `docs/spec/design/BitMapFreeList_3.md` 的 `inferred` 候选合同；`FL-ORDER` 为
  `open`，不照抄文档通道模型或 RTL 升序前缀任一方。所有 oracle 不读取 DUT 内部寄存器
  （`allocateWindow_*`、`headPtr`、`tailPtr`、`windowCount`、`reservedMask`）。
- 观察点：稳定拍组合输出 `io_canAllocate[2:0]` 与有效前缀内 `io_allocateSlot_0..2`；
  上升沿后下一拍前缀与后续分配序列；输入侧被动采样真实 `io_freeBitmap`/`io_allocateCount`
  快照，不用驱动日志替代输入观察。`canAllocate_rank=0` 的输出为 don't-care，禁止比较或用
  于发起分配。
- 禁止副作用：不得出现未释放槽位、重复槽位、0..15 外槽位、已消费槽位滞留窗口/重复 offer，
  不得在 `io_canAllocate` 前缀外承诺容量；复位后不得保留旧所有权。内部状态不作为 oracle，
  完整 `windowCount` 4..6 与 `validCount/empty` 不可直接观察，只能从有效前缀与序列间接推断。

## 实现与检查（计划，不含运行结果）

本阶段不填写 `pass/fail`，也不宣称任何场景已通过。后续环境/模型与用例应通过
`@pytest.mark.scenario("<场景 ID>")` 关联本表场景，由独立账本逐拍比较并在 completion 条件
满足时结清义务；功能覆盖 bin 与 `coverage.py` 一致性自检需对账本表行为族、结果域、场景 ID
及实际 collection（不另建运行前计划 JSON）。当前实现与运行状态：尚未执行。

环境与检查器实现说明（当前阶段，不构成场景 PASS）：

- `env.bundle` 通过 Toffee `Bundle.bind(..., Field(...))` 绑定真实导出的 10 个端口；对缺/多端口、重复绑定、方向、位宽和 claim 冲突报错，不静默补零。该 Picker 构建的 1-bit 引脚 `XData.W()` 返回 0，按 Toffee `signal_width` 规范化 1 并与 RTL top 1-bit 声明核对且保留原始值记录。
- `env` 在同一个 `Execution` 中管理唯一输入 Driver（reset/io_freeBitmap/io_allocateCount，immediate write）与 DriveStable（拍前）/RisingEdge（拍后）两个 SamplingMonitor；每拍先取得两相位不可变快照，再由 `checker.py` 独立账本按输入历史比较 `canAllocate` 连续前缀与有效前缀内 offer（`canAllocate_rank=0` 不比较），并用 `ConservationLedger` 核对合法 `freeBitmap`（持有/保留位）、`allocateCount <= popcount(canAllocate)`、身份唯一、释放当拍不得被 offer/分配、无重复持有等禁止副作用；内部寄存器不作 oracle。
- FL-ORDER open 落地：补入候选多于一个且存在窗口空间时，独立窗口账本仅保留确定的有效头部前缀，尾部补入记为未知计数，不编造多槽顺序；`canAllocate` 前缀长度、已知头部 offer 与集合/身份守恒继续逐拍核对，未知尾部被消费耗尽后回到确定账本。
- 覆盖采样在唯一事务消费路径 `BitMapFreeListEnv` 中先完成比较与账本更新，再调用 `BitMapFreeListCoverage.sample_*`；直接信号 `port_observation` 组以 `bind(trigger=RisingEdge(...), fields=...)` 登记在同一 Execution；`order_reclaim_observation` 保持 `capture=False` 辅助组且不登记为正式覆盖。

### 事务 API 合同（basic_api_implementation）

- 请求发射：`CycleRequest(reset, free_bitmap, allocate_count)` 表示一个上升沿前驱动的请求拍；三个字段均为必需字段，缺字段、未知字段、非 CycleRequest/mapping 类型或位宽越界（free_bitmap 16 位、allocate_count 0..3、reset 0/1）由 `TransactionError` 明确报错，不静默补零或忽略未知键。`env.step` 同时拒绝混用 `request` 与显式字段或缺少显式字段的调用；测试只调用事务 API，不直接驱动引脚，也不在 Execution 内额外 Step。
- 接受/采样沿：DUT 无 valid/ready 握手，输入在下一个 `clock` 上升沿无条件采样。`BeatResult.sampled_input` 给出该沿实际采到的输入；`response_before_edge` 为采样前稳定拍有效前缀响应，`response_after_edge` 为同沿后的下一拍响应；`consumed_slots`/`released_slots` 区分本拍确认分配与通过 freeBitmap 释放的槽位。响应视图只暴露 `canAllocate_rank=1` 的有效 offer，rank=0 槽位仍为 don't-care 不比较。
- 合法域校验（在发射前，不消耗时钟沿）：`reset=1` 仅允许 `allocate_count=0` 且 `free_bitmap=0xFFFF`（复位期间不分配/释放）；非复位拍要求已调用过 `env.reset()`、`allocate_count <=` 当前独立模型有效前缀、`free_bitmap` 非持有位必须为 1 且上一拍已确认分配槽位必须为 0；`release` 只允许当前持有槽位、不重复且槽位编号在 0..15。违规在 API 检查点抛 `IllegalInputError`/`CheckerError`/`TransactionError`，不向 DUT 发射请求。
- 结束/结清：`env.outstanding` 公开 held、pending_releases、must_be_zero、edges_sent、beats_consumed、beats_checked；`env.finish(require_released_returned=..., require_no_held=...)` 只核对已观测拍数守恒与未结清义务，不自动复位、不补发请求、不推进时钟。
- 最小合法事务与独立判据（供后续基础 API 场景使用）：复位后（`env.reset()`，独立固定答案 FL-RESET：`canAllocate=111`、有效 offer 0,1,2，来源 inferred 候选合同）最小合法事务为 `env.idle()` 或 `env.step(free_bitmap=0xFFFF, allocate_count=0, reset=0)`；最小分配 `env.allocate(1)`（独立窗口账本消费槽位 0、拍前 offer 0,1,2、拍后 offer 1,2,3、held={0}）；最小释放 `env.release([0])`（分配生效后的下一拍必须先把该槽位 bit 置 0 保持一拍，随后合法 freeBitmap 只由当前 held 推导；释放拍不提前出现在有效 offer，下一拍起可见）。判据来自 `model.py` 独立窗口/所有权账本与设计规格 FL-*（inferred），不读取 DUT 内部寄存器、不照抄 RTL；FL-ORDER open 时多槽补入顺序不下结论。
- API 层合法域/错误对照自检位于 `tests/test_api_contract_selftest.py`（`@pytest.mark.selftest`，不计 DUT 功能覆盖、不绑定 scenario 场景 PASS），覆盖严格字段形状与位宽、发射前拒绝且不消耗拍沿、复位非法组合、持有域/freeBitmap 非法组合、当前有效前缀约束、阶段视图与 outstanding/finish 语义；本阶段未提前编写后续全量功能模板，也未改变 FL-ORDER/活动复位/warm-up 等 open 项。

## 未分类项、缺口与残余

1. **FL-ORDER（open）**：文档 `slot modulo 4` 通道回收模型与现成 RTL 全局升序前缀选择
   冲突（`design__freelist.md#微架构行为` vs `BitMapFreeList_3.sv:96-112`），无权威合同；
   S-ORDER-RECLAIM 保持 deferred、矩阵对应格为 gap。关闭条件：设计负责人确认权威基线/回收
   顺序规则后建立独立账本并补测；承接方：设计负责人/用户。
2. **活动/积压复位与 warm-up（gap）**：复位最小持续拍数（文档候选≥3拍）、活动复位取消
   合同、复位后预分配初始化窗口口径未确认（FL-RESET/FL-PREFETCH 的 next_action）。
   S-RESET-ACTIVE 与矩阵复位/预热格保持 gap；承接方：设计负责人/用户。
3. **依据版本缺口（open）**：四份输入文档基线互不一致且未声明设计 owner 批准，无
   `confirmed` 来源；所有 requirement 保持 `inferred`/`open`，待权威合同与批准后升级。
4. **观察精度残余**：无 `validCount`/`empty`/`allocateReq` 端口（OBS-MISSING），完整占用
   不能直接验证；生成 SV 未保留 `XSError` 断言（OBS-ASSERT），内部不变量仅能从端口行为
   间接推断；`windowCount` 4..6 不能单拍区分的局限在正文与场景 completion 中声明。
5. **非适用域**：本 DUT 无故障/错误响应、无 `valid/ready` 握手与背压、无时钟使能；相关
   结果域在矩阵中标为 `na`，不虚构协议义务。上游压紧 offset/lane 选择、`freeBitmap`
   生成与持有状态时序一致性由 LoadQueueUncache 承接（`out-of-domain`），不当作本层观察。

```yaml
kind: verification
dut: BitMapFreeList_3
behavior_matrix:
- scenario: S-RESET-INIT
  outcome: 复位重建后的初始有效 offer
  status: planned
- scenario: S-RESET-INIT
  outcome: 复位前旧所有权不泄漏
  status: planned
- scenario: S-RESET-ACTIVE
  outcome: 活动/积压复位取消
  status: gap
  reason: 活动/积压期间复位取消合同与最小持续拍数（候选≥3 拍）及 warm-up 未获权威确认；关闭条件：设计负责人确认复位合同后补成对比较；承接方：设计负责人/用户。
- scenario: S-ALLOC-SINGLE
  outcome: 单槽正常分配与退出窗口
  status: planned
- scenario: S-ALLOC-SINGLE
  outcome: 无错误/故障响应端口(非适用域)
  status: na
  reason: 本 DUT 无错误/故障输出端口（设计规格 2），错误响应结果域不适用。
- scenario: S-ALLOC-BATCH
  outcome: 部分批次/满带宽合法分配
  status: planned
- scenario: S-ALLOC-BATCH
  outcome: valid/ready 握手背压(非适用域)
  status: na
  reason: 本 DUT 无 valid/ready、allocateReq 或时钟使能端口，输入每 clock 上升沿无条件采样（设计规格 2.2），不存在握手背压义务。
- scenario: S-IDLE-HOLD
  outcome: 空拍保持有效输出
  status: planned
- scenario: S-IDLE-HOLD
  outcome: 耗尽态空拍保持 canAllocate=000
  status: planned
- scenario: S-CAP-DRAIN
  outcome: 耗尽/无有效 offer 边界
  status: planned
- scenario: S-CAP-DRAIN
  outcome: 无效 offer don't-care 不比较
  status: planned
- scenario: S-CAP-RECOVER
  outcome: 耗尽后回收恢复承诺
  status: planned
- scenario: S-CAP-RECOVER
  outcome: validCount/empty 直接观察缺失
  status: out-of-domain
  reason: 本 DUT 无 validCount/empty/allocateReq 端口（OBS-MISSING），完整占用需上层或新增观察接口承接；本场景仅验证 canAllocate 前缀与后续 offer。
- scenario: S-RETURN-ONE
  outcome: 单槽延迟回收下一拍可见
  status: planned
- scenario: S-RETURN-ONE
  outcome: 窗口满时回收等待空位
  status: planned
- scenario: S-CONGEST-MULTI
  outcome: 多槽积压不丢失且各返回一次
  status: planned
- scenario: S-CONGEST-MULTI
  outcome: 多槽积压返回顺序判定
  status: gap
  reason: 多槽同拍入选顺序依赖 FL-ORDER（open），无权威合同下不能断言具体顺序；当前仅判定集合守恒与返回次数，顺序由 S-ORDER-RECLAIM 承接，关闭条件为设计负责人确认回收顺序合同。
- scenario: S-OVERLAP-ALLOC-FREE
  outcome: 同拍分配与释放/补入所有权守恒
  status: planned
- scenario: S-OVERLAP-ALLOC-FREE
  outcome: 上游压紧 offset 与 lane 选择
  status: out-of-domain
  reason: 由 LoadQueueUncache 上层调用约定承接（设计规格 FL-ALLOC responsibility），本层只观察端口槽位与 allocateCount 合法性。
- scenario: S-OVERLAP-RESERVED-GUARD
  outcome: 保留槽位同拍不被重复补回
  status: planned
- scenario: S-WRAP-WINDOW
  outcome: 非 2 幂窗口 6 指针回绕
  status: planned
- scenario: S-WRAP-POOL
  outcome: 16 槽位池多轮回绕与互斥
  status: planned
- scenario: S-PREFETCH-VISIBLE
  outcome: 新归还容量最早下一拍可见
  status: planned
- scenario: S-PREFETCH-VISIBLE
  outcome: canAllocate_rank=0 输出 don't-care 不比较
  status: planned
- scenario: S-PREFETCH-VISIBLE
  outcome: 复位后 warm-up/预分配初始化窗口口径
  status: gap
  reason: 复位后最小等待拍数与预分配初始化窗口口径未获权威确认（FL-PREFETCH next_action）；关闭条件：设计负责人确认 warm-up 合同后补定向比较；承接方：设计负责人/用户。
- scenario: S-PREFETCH-VISIBLE
  outcome: 上层 freeBitmap 与持有状态时序一致性
  status: out-of-domain
  reason: io_freeBitmap 相对 allocated 更新的精确时序由 LoadQueueUncache 上层合同承接且待用户确认；本层假设合法前态，不当作本层观察。
- scenario: S-ORDER-RECLAIM
  outcome: 回收槽位重新进入池的顺序规则（文档通道模型 vs RTL 升序前缀冲突）
  status: gap
  reason: FL-ORDER 为 open：文档 slot modulo 4 通道模型与现成 RTL 全局升序前缀选择冲突且无权威合同；关闭条件：设计负责人确认权威基线/回收顺序规则后建立独立 oracle 并补测；承接方：设计负责人/用户。
scenarios:
- id: S-RESET-INIT
  requirement: FL-RESET
  stimulus: 上游接口角色在 DUT reset 端口施加高有效异步复位（初始复位，复位期间不驱动分配/释放：io_allocateCount=0、io_freeBitmap 保持合法初值）；复位释放后在 clock 上升沿前按拍稳定驱动合法
    io_freeBitmap 电平快照与 io_allocateCount（0..3 且不超过 io_canAllocate 有效前缀），先空拍再执行合法分配。复位最小持续拍数与 warm-up 口径待确认，见 S-RESET-ACTIVE。
  expected: 复位有效期间及释放后首个稳定拍（下一 clock 上升沿前）组合输出 io_canAllocate[2:0]=3'b111、有效前缀内 io_allocateSlot_0..2 依次为 0,1,2；随后合法分配按独立窗口账本头部槽位交付；复位前持有/在途槽位不出现在后续有效
    offer 中，旧所有权不泄漏；canAllocate_rank=0 输出不比较。
  oracle: 独立初始状态固定答案（设计规格 FL-RESET 推断条款：窗口 0..5、head=tail=0、windowCount=6、reservedMask=0x3F）+ 独立窗口/所有权账本按输入历史演化；不读取 DUT 内部寄存器；来源为
    inferred 候选合同，非 confirmed 权威依据。
  completion: 复位期间与释放后捕获输出快照并与独立账本比较初始有效 offer，随后执行合法分配并跟踪 16 槽位可回收/再分配，确认旧槽位无泄漏；活动复位与最小拍数缺口按 S-RESET-ACTIVE 保持未关闭。
  status: active
- id: S-RESET-ACTIVE
  requirement: FL-RESET
  stimulus: 在真实持有/窗口部分占用或回收积压历史之后，于 clock 运行期间拉高 reset（候选持续不少于三拍，待设计负责人确认）并随后释放，释放后不立即假设 warm-up 拍数。
  expected: 待权威复位合同确认：异步复位立即重建初始窗口并取消复位前持有者与待回收批次；确认前不建立确定 expected，也不标 PASS。
  oracle: 尚无独立依据；文档候选（活动/积压复位持续至少三拍）与 RTL 直接满窗口口径存在差异，不能照抄任一方作为 oracle。
  completion: 设计负责人确认复位最小持续拍数、活动复位生效沿/取消合同及释放后 warm-up 后，补成对实验并绑定同轮 run/nodeid 才可关闭；当前保持 deferred/gap。
  status: deferred
  reason: 活动/积压期间复位取消合同及最小持续拍数（候选≥3 拍）与 warm-up 未获权威确认；影响 FL-RESET 活动复位分支。关闭条件：权威复位合同确认后补定向比较。承接方：设计负责人/用户。
- id: S-ALLOC-SINGLE
  requirement: FL-ALLOC
  stimulus: 复位释放后的满窗口状态，上游接口角色在稳定拍令 io_freeBitmap=16'hFFFF（无新释放）、io_allocateCount=2'b01；输入在 clock 上升沿被无条件采样（无 valid/ready
    握手）。上升沿后在同一上升沿对应分配生效，下一拍将已分配槽位在 io_freeBitmap 中置 0 以维持合法持有域。
  expected: 采样前组合 io_canAllocate[2:0]=3'b111 且有效 io_allocateSlot_0 为独立窗口账本头部槽位（初始 0）；上升沿后该槽位退出窗口与 reservedMask，下一拍有效 offer
    前进到账本下一槽位且 canAllocate 前缀与剩余窗口一致；canAllocate_rank=0 输出不比较；后续分配不返回已确认槽位。
  oracle: 独立窗口/所有权账本（来源 FL-ALLOC 推断合同 + 输入历史；按抽象 FIFO 窗口头分配，不照抄 RTL 边界表达式、不读取 DUT 内部）；仅比较 canAllocate_rank=1 的 offer。
  completion: 捕获分配前后有效前缀与有效 offer 快照，核对被确认槽位身份唯一且在 0..15，并在账本中转为持有且不再被 offer；逐拍模型演化与端口观察一致。
  status: active
- id: S-ALLOC-BATCH
  requirement: FL-ALLOC
  stimulus: 在窗口有效前缀覆盖 k（k=2、k=3，覆盖部分批次与满带宽）且合法 freeBitmap 的前态下，上游接口角色驱动 io_allocateCount=k（<=popcount(io_canAllocate[2:0])），输入在
    clock 上升沿被无条件采样；下一拍合法更新 io_freeBitmap 将已确认槽位置 0。
  expected: 上升沿前有效前缀内前 k 个 io_allocateSlot_0..k-1 互不重复且在 0..15，对应独立账本窗口头起 k 个槽位；上升沿后这 k 个槽位同时退出窗口与 reservedMask，head 推进 k，剩余有效
    offer 顺序前移；canAllocate_rank=0 的槽位输出为 don't-care 不比较；被确认槽位不得在后续有效 offer 中出现。
  oracle: 独立窗口/所有权账本与输入历史（来源 FL-ALLOC 推断合同）；按压缩 offset 的窗口头顺序给出期望，不读取 DUT 内部，仅比较有效前缀内 offer。
  completion: 逐身份核对返回的 k 个槽位与账本顺序、唯一性和 0..15 范围，核对下一拍有效前缀与新头部，并结清这 k 个槽位的持有状态。
  status: active
- id: S-IDLE-HOLD
  requirement: FL-IDLE
  stimulus: 在满窗口（6 项、windowCount=6 使 refill 空间为 0）、部分占用且 freeBitmap & ~reservedMask=0 的无新补入前态、以及全部 16 槽位被持有导致窗口耗尽态等前态下，连续多拍驱动
    io_allocateCount=0 且合法 io_freeBitmap 不产生新增 refill（refillBitmap=0 或 windowCount=6），随后执行一次合法分配。
  expected: 每个空拍在稳定拍与上升沿前后的有效 io_canAllocate 前缀与有效 io_allocateSlot 输出与独立账本演化一致且保持不变（有效 offer 顺序与值不变）；耗尽前态下 io_canAllocate=3'b000
    且无有效 offer；无额外 offer、槽位丢失或状态漂移；后续分配仍按原窗口顺序返回。
  oracle: 独立窗口/所有权账本按拍演化（来源 FL-IDLE 推断合同）；不读取 DUT 内部寄存器；canAllocate_rank=0 输出不比较。
  completion: 连续多拍输出快照与账本逐拍比较一致，并在空拍后合法分配验证原顺序保留；出现非请求状态变化或 offer 改变即判失败。
  status: active
- id: S-CAP-DRAIN
  requirement: FL-CAPACITY
  stimulus: 从复位后满窗口（6 项）开始，按合法 io_allocateCount 组合（1/2/3）连续确认直至全部 16 槽位被调用者持有、窗口耗尽（windowCount=0），覆盖剩余 3→2→1→0 的边界与 io_canAllocate
    前缀变化；每拍在上升沿后合法更新 io_freeBitmap 使已分配槽位为 0。
  expected: 每拍 io_canAllocate[2:0] 为从 bit0 起的连续前缀且等于独立账本 windowCount 的 >0/>1/>2 阈值；余 1 时仅 io_canAllocate_0=1，耗尽时 io_canAllocate=3'b000
    且无有效 offer；canAllocate_rank=0 的 io_allocateSlot 为 don't-care 不比较；不把 canAllocate 当作 validCount/empty，不声称直接观察 windowCount
    4..6。
  oracle: 独立窗口占用计数与 16 槽位所有权账本（来源 FL-CAPACITY/FL-ALLOC 推断合同）；仅通过 canAllocate 前缀和后续有效 offer 间接验证，不读取 DUT 内部。
  completion: 逐拍比较 canAllocate 前缀与账本一致，确认耗尽拍不承诺容量且有效前缀与 allocateSlot 有效性对应，并结清全部 16 槽位分配记录；声明 4..6 占用不可单拍直接区分的观察局限。
  status: active
- id: S-CAP-RECOVER
  requirement: FL-CAPACITY
  stimulus: 在窗口耗尽或仅余 <3 的状态下，上游接口角色按合法持有域释放已持有槽位（io_freeBitmap 对应 bit 0→1 且不在 reservedMask），在后续上升沿提供窗口空间并继续合法分配；覆盖单槽释放与顺序释放，避免同拍多槽顺序依赖。
  expected: 释放后在窗口有空位时于对应 clock 上升沿补入，下一拍起 io_canAllocate 按独立账本恢复连续前缀承诺，并可再次合法分配回收槽位且仅一次；恢复前不提前承诺容量；有效 offer 与账本一致，canAllocate_rank=0
    输出不比较。
  oracle: 独立窗口/延迟回收账本（来源 FL-CAPACITY/FL-RETURN 推断合同）；不读取 DUT 内部；多槽同拍入选顺序留给 FL-ORDER，不在本场景断言。
  completion: 跨拍核对释放拍、恢复拍 canAllocate 前缀与账本一致，核对回收槽位再次分配各一次且无未释放槽位出现；单槽释放核对下一拍可见。
  status: active
- id: S-RETURN-ONE
  requirement: FL-RETURN
  stimulus: 分配并持有若干槽位使窗口有空位或后续出现空位，随后上游接口角色在 io_freeBitmap 中将被持有槽位 bit 由 0 置 1（电平快照，非一次性脉冲），保持 io_allocateCount=0 空拍后在后续拍执行合法分配。
  expected: 释放拍该槽位不在 reservedMask，组合参与 refill 选择但不出现在同拍有效 offer；在释放对应的 clock 上升沿写入窗口，最早下一拍起按窗口顺序作为有效 io_allocateSlot 再次分配且仅一次；窗口满时等待后续拍出现空间；未释放槽位不得出现。
  oracle: 独立延迟回收账本（来源 FL-RETURN 推断合同：释放拍下一拍起可见）；不读取 DUT 内部寄存器，不照抄 RTL 选择表达式。
  completion: 记录释放拍 io_freeBitmap 快照、后续各拍有效 offer 与分配，核对槽位首次重新出现时刻、再分配身份与唯一性，并结清所有持有槽位。
  status: active
- id: S-CONGEST-MULTI
  requirement: FL-CONGESTION
  stimulus: 一次或连续拍释放多个已持有槽位，使空闲可补入数超过单拍能力 3 或窗口容量 6-windowCount（覆盖窗口接近满/满的积压前态），使用合法电平 io_freeBitmap 并保持持有域一致；随后持续合法分配直到全部回收。
  expected: 每拍补入数受单拍能力与拍初 windowCount 容量约束，未入选槽位保留在 io_freeBitmap & ~reservedMask 并在后续拍补入；最终全部释放槽位返回集合与释放集合一致且各返回一次，无丢失、无重复、无未释放槽位出现；多槽同拍入选顺序判定见
    FL-ORDER（open），本场景不下顺序结论。
  oracle: 独立槽位集合/所有权账本（来源 FL-CONGESTION 推断合同）；按集合守恒与每槽位返回次数判定，不照抄 RTL 选择表达式、不读取 DUT 内部、不读取内部窗口/指针。
  completion: 跨拍跟踪 io_freeBitmap、有效 offer 与分配结果，按槽位身份对账全部释放槽位恰好返回一次并在有限观察窗口内结清积压；顺序相关缺口显式保留给 S-ORDER-RECLAIM。
  status: active
- id: S-OVERLAP-ALLOC-FREE
  requirement: FL-OVERLAP
  stimulus: 构造在同一 clock 上升沿既有合法 io_allocateCount>0 确认窗口头部槽位、又有其他已持有槽位通过 io_freeBitmap 释放（bit 0→1 且不在 reservedMask）的场景，覆盖窗口空/接近满及
    allocateCount=1..3；输入每上升沿无条件采样，下一拍合法更新已分配槽位 bitmap 为 0。
  expected: refill 使用拍初 reservedMask 与当拍 io_freeBitmap，容量判定使用拍初 windowCount（同拍 allocateCount 不扩大本拍补入空间）；被确认槽位在上升沿退出窗口与 reservedMask，本拍补入槽位同时加入窗口与
    reservedMask；同一槽位不在同拍既被分配又被补回，所有权总量守恒；有效 offer 与账本一致，rank=0 输出不比较。
  oracle: 独立窗口/所有权账本分别应用分配与补入更新（来源 FL-OVERLAP 推断合同）；不读取 DUT 内部，不照抄 RTL 边界表达式。
  completion: 核对同拍前后有效前缀/有效输出与账本一致，确认分配集合与补入集合无交集、窗口与保留总量守恒，且下一拍合法 bitmap 更新后不产生重复补入。
  status: active
- id: S-OVERLAP-RESERVED-GUARD
  requirement: FL-OVERLAP
  stimulus: 在窗口内某保留槽位即将被 io_allocateCount 确认的同一拍，保持合法 io_freeBitmap 中该槽位 bit=1（窗口/保留槽位必须为 1 的前态），同时在其他非保留位提供新释放；上升沿后按合法持有域将已分配槽位
    bit 更新为 0。
  expected: 该保留槽位因拍初 reservedMask 含其位而不进入当拍 refill，只按分配确认退出窗口/保留；它不会在同一上升沿被重新补回窗口；其他新释放槽位按容量/单拍上限正常入选或不入选；所有有效 offer 槽位在 0..15
    且不重复。
  oracle: 独立保留集合与窗口/所有权账本（来源 FL-OVERLAP/FL-ALLOC 推断合同及合法 io_freeBitmap 电平约束）；以“拍初 bitmap=1 即当拍可重补”的错误算法作负对照，正确模型不产生同拍重补。
  completion: 比较分配前后有效 offer 与账本，确认被分配槽位未在同拍重新进入窗口，下一拍合法 bitmap 更新后也无重复所有权，且其他释放槽位最终各返回一次。
  status: active
- id: S-WRAP-WINDOW
  requirement: FL-WRAP
  stimulus: 多轮合法分配/回收使窗口 headPtr/tailPtr 跨 5→0 回绕，含一次 2/3 槽位跨界推进（跨窗口末端）及窗口空后恢复；全程使用合法 io_freeBitmap 与 io_allocateCount，输入在
    clock 上升沿无条件采样。
  expected: 非 2 幂窗口大小 6 回绕后有效 offer 按独立模 6 窗口账本的循环位置给出，无错序、重复或陈旧槽位；io_allocateSlot 始终在 0..15；io_canAllocate 前缀与账本占用一致；canAllocate_rank=0
    输出不比较。
  oracle: 独立模 6 窗口账本与 16 槽位所有权账本（来源 FL-WRAP 推断合同）；不读取 DUT 内部寄存器。
  completion: 逐次核对回绕附近有效前缀与分配槽位身份，确认跨界推进与 5→0 回绕无重复/越界/跳槽，并结清所有已分配槽位；观察覆盖多轮回绕。
  status: active
- id: S-WRAP-POOL
  requirement: FL-WRAP
  stimulus: 连续多轮完整分配与释放覆盖整个 16 槽位池至少两轮，含槽位编号 15→0 跨越；每拍保持合法 io_freeBitmap（分配生效后下一拍置 0、释放拍置 1），输入在 clock 上升沿采样。
  expected: 槽位编号始终在 0..15 且同一时刻所有权互斥；多轮后全部槽位可重新返回各一次，无编号越界、重复或旧所有权滞留；有效 offer 与独立账本一致；多槽同拍入选顺序判定见 FL-ORDER。
  oracle: 独立 16 槽位所有权账本与输入历史（来源 FL-WRAP 推断合同）；不读取 DUT 内部；顺序跨多槽情形留给 FL-ORDER。
  completion: 按槽位身份记录每轮分配/释放事件，核对覆盖 16 槽位两轮后无越界、重复或滞留，并在有限窗口内结清账本。
  status: active
- id: S-PREFETCH-VISIBLE
  requirement: FL-PREFETCH
  stimulus: 覆盖窗口空后恢复、连续满带宽消费、部分批次后满批次、释放后下一拍/多拍有效 offer 观察；复位释放后亦观察初始满窗口输出（warm-up 口径待确认，见矩阵 gap）。全程合法驱动 io_freeBitmap 与 io_allocateCount。
  expected: 仅已就绪且写入窗口的槽位在有效前缀内作为 offer；新归还容量在释放拍不可消费、最早下一拍可见；io_canAllocate_rank=0 的 io_allocateSlot_rank 为 don't-care 不比较、不用于发起分配；连续消费与空后恢复不交付陈旧或已分配槽位；有效
    offer 与独立可见性账本一致。
  oracle: 独立窗口可见性/延迟账本（来源 FL-PREFETCH 推断合同）；不读取 DUT 内部；复位 warm-up 口径待确认时该子项记为打开缺口，不伪造固定 warm-up 拍数。
  completion: 逐拍比较有效 offer 与账本及可见性时序，确认新归还无提前可用、无陈旧或已分配槽位交付、rank=0 不比较；记录 warm-up 待确认残余。
  status: active
- id: S-ORDER-RECLAIM
  requirement: FL-ORDER
  stimulus: 权威合同确认后构造乱序释放多个槽位、同通道/多通道混合及通知同拍场景；合同确认前只记录现象，不建立确定 expected。
  expected: 待权威合同确认：输入文档候选按 slot modulo 4 通道优先同通道小编号并按通道追加，现成 RTL 为 freeBitmap & ~reservedMask 的全局槽位编号升序前缀选择；两者冲突，不伪造 expected、不标
    PASS。
  oracle: 尚无独立权威依据（FL-ORDER 为 open）；不得照抄文档通道模型或 RTL 升序前缀任一方作为验收 oracle。
  completion: 设计负责人确认权威 FreeList 合同与基线后，按确认规则建立独立回收账本并逐身份比较、绑定同轮 run/nodeid 才可关闭；当前保持 deferred/gap。
  status: deferred
  reason: 文档 slot modulo 4 通道回收模型与现成 RTL 全局升序前缀选择冲突且无权威合同；关闭条件：设计负责人确认权威基线/回收顺序规则后建立独立 oracle 并补测。承接方：设计负责人/用户。影响：FL-ORDER
    及依赖回收顺序的多槽补入判定。
```
