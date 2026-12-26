
# BitMapFreeList_1 设计规格

## 范围与来源

本 DUT 为真实 RTL 顶层 `BitMapFreeList_1`（`BitMapFreeList_1/BitMapFreeList_1.sv`，由 `BitMapFreeList_1/FreeList.scala` 中的 `class BitMapFreeList(size, allocWidth)` 生成）。按实际导出端口宽度核对：`io_freeBitmap[55:0]` 表明 `size=56`，`io_allocateSlot_0..2` 各 6 bit（`indexWidth=log2Ceil(56)=6`）、`io_allocateCount[1:0]`（`countWidth=log2Ceil(3+1)=2`）与 `io_canAllocate_0..2` 表明 `allocWidth=3`，窗口深度 `windowSize=2*allocWidth=6`（`windowCount` 内部为 3 bit，即 `log2Ceil(windowSize+1)`）。这与 `LoadQueueRAW.scala:117-120` 中 `new BitMapFreeList(size = LoadQueueRAWSize, allocWidth = LoadPipelineWidth)`（`LoadQueueRAWSize=56`、`LoadPipelineWidth=3`）的实例化及 `verification__plan.md` 记录的 RAW=56、LoadPipelineWidth=3 一致。RTL 输入指纹见 `ut_project/results/input_inventory.json`（`BitMapFreeList_1.sv` 为 `e79f4835…`、`FreeList.scala` 为 `419da205…`、`LoadQueueRAW.scala` 为 `5cdbce66…`）。`ut_project/workspace.json` 已登记本 DUT 的 fixture 名称 `bitmapfreelist_1`、环境 `env/__init__.py` 与测试入口 `tests`（本阶段尚未实现/运行）。

本任务 `runtime_options.ut_document_mode=derive`，启动时没有经设计 owner 批准且与当前 RTL 版本一致的独立规格。随附文档 `BitMapFreeList_1/design__freelist.md` 描述的是旧基线 `893e1580b` 的 `FreeList`/`FreeList_1` 语义（含按 `slot modulo 4` 的延迟回收通道、`validCount`、`empty` 与预分配窗口），与当前 `BitMapFreeList_1.sv` 的端口和微架构不一致：当前 RTL 没有 `empty`/`validCount` 端口，也没有回收通道/延迟回收批次，而是 `2W` 槽位窗口加空闲位图重填；`design__README.md:3` 自身声明为验证侧整理且“未声明设计 owner 批准”，`verification__README.md:16` 亦将 `freelist_raw / BitMapFreeList_1` 列为“骨架；合同与环境待实现”。因此下文所有要求均为 `inferred`（由当前 RTL 推断的候选行为）或 `open`（待独立依据确认）；不把 RTL 推断当作独立正确性证明，也不静默按旧文档改平。资料与 RTL 的差异保留为未决项 R-SPEC-CONFLICT。

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| G-RESET | 当前 RTL 复位分支；本层重建预取窗口与保留位图 | R-RESET | 与上层 `LoadQueueRAW` 的 `allocated` 复位对齐由上层合同确认 |
| G-ALLOC | 当前 RTL `allocateSlot`/`canAllocate`/窗口指针；本层交付前缀候选槽位 | R-ALLOC-ORDER, R-ALLOC-PREFIX, R-ALLOC-IDLE | 上层按压紧 offset 消费候选，本层不证明上层选择逻辑 |
| G-REFILL | 当前 RTL `refillBitmap`、前缀选择与窗口写入；本层从 `freeBitmap` 取未保留空闲槽位 | R-REFILL, R-REFILL-LATENCY | 上层保证 `freeBitmap` 与持有集合一致，本层不维护所有权状态 |
| G-CAPACITY | 当前 RTL `windowCount`/`canAllocate`；本层表达 2W 窗口可用前缀 | R-CAPACITY | 上层 `lqFull` 等容量策略不在本层 |
| G-OWNERSHIP | 当前 RTL `reservedMask` 与内部不变量；本层避免重复或越界保留 | R-OWNERSHIP, R-LEGAL-DOMAIN | 导出 SV 已去除 `XSError` 断言，非法输入不由 DUT 运行时拦截，仅按合法域测试 |
| G-SPEC-BASIS | 随附旧基线文档与当前 RTL 冲突 | R-SPEC-CONFLICT | 独立设计依据待用户提供 |

## 责任边界矩阵

| 行为 ID / 语义 | 来源版本/条款（当前均为推断或未决） | 本层责任与输入前提 | 观察点/禁止副作用 | 上层承接 | 状态与证据 |
|---|---|---|---|---|---|
| R-RESET 复位初态 | `FreeList.scala:40-49`、SV 1298-1310（inferred） | 本层重建窗口与保留位图；前提为复位期间无事务、释放时窗口槽位在合法 freeBitmap 中为 1 | 释放后采样 `allocateSlot_0..2`=[0,1,2]、`canAllocate_0..2`=[1,1,1]；不修改输入 | LoadQueueRAW 的 `allocated` 复位与提交对齐 | 阶段 2 未运行 DUT，未验证 |
| R-ALLOC-ORDER 有序交付 | `FreeList.scala:50-57`（inferred） | 本层按窗口 FIFO 顺序输出有效候选；前提为合法 freeBitmap 与 allocateCount | 采样有效前缀槽位身份与顺序；无效 rank 不比较；不产生额外输出通道 | 上层用压紧 offset 选择 enqueue 接受 | 未运行，未验证 |
| R-ALLOC-PREFIX 前缀有效位 | `FreeList.scala:52-57`（inferred） | 本层表达连续有效前缀；前提为 allocateCount 合法 | 采样 `canAllocate` 前缀与对应槽位；canAllocate=0 的槽位为 don't-care | 上层以 `canAllocate(offset)` 决定 ready 与 `lqFull` | 未运行，未验证 |
| R-ALLOC-IDLE 空闲保持 | `FreeList.scala:100-110`（inferred） | 本层在无消费无重填时保持寄存器状态 | 连续拍采样候选/前缀与输入记录；有重填时按重填合同变化 | 上层无专属承接 | 未运行，未验证 |
| R-REFILL 重填选择 | `FreeList.scala:62-110`（inferred） | 本层按编号选取未保留空闲项追加尾端；前提为合法 freeBitmap | 由后续候选序列与独立账本核对；禁止重复保留或覆盖仍保留槽位 | 上层保证 `freeBitmap=~allocated` 语义 | 未运行，未验证 |
| R-REFILL-LATENCY 拍初资格与一拍可见 | `FreeList.scala:86-102`（inferred） | 本层重填只使用拍初状态与当拍输入，在上升沿写入 | 在输入稳定相位记录 freeBitmap/allocateCount，上升沿后采样；同拍新释放不立即进入候选 | 上层需容忍一拍重填延迟 | 未运行，未验证 |
| R-CAPACITY 窗口容量 | `FreeList.scala:53-57`（inferred） | 本层表达 2W 窗口与饱和前缀；上限 56 槽位 | 采样前缀长度/耗尽行为；有效候选数不超过 3 | 上层容量策略与 `lqFull` 不在本层 | 未运行，未验证 |
| R-OWNERSHIP 保留与唯一交付 | `FreeList.scala:104-122`（inferred） | 本层维护 `reservedMask` 与窗口一致；上层维护真实持有集合 | 跨拍核对槽位身份、范围 0..55、有效前缀内不重复；不读内部状态作 expected | 上层持有/释放账本与撤销 | 未运行，未验证 |
| R-LEGAL-DOMAIN 合法输入域 | `LoadQueueRAW.scala:121-146`（inferred） | 由环境保证 `freeBitmap` 与持有集合一致、`allocateCount` 不超有效前缀 | 在输入稳定相位记录输入并由环境断言/独立模型检查；不把非法探针当功能反例 | LoadQueueRAW 压紧 offset 与 `acceptedVec` | 未运行，未验证 |
| R-SPEC-CONFLICT 规格冲突 | `design__freelist.md:9,21,26` 与当前 SV 端口表对照（open） | 需设计 owner 确认当前基线语义；本阶段不按 RTL 改平旧文档 | 保留两侧证据与端口差异；确认前不把候选行为升级为 confirmed | 用户/设计 owner 提供批准规格 | open，待外部确认 |

## 接口、参数与版本

- 顶层与来源：`BitMapFreeList_1/BitMapFreeList_1.sv` 唯一 module `BitMapFreeList_1`；Chisel 类 `BitMapFreeList` 位于 `BitMapFreeList_1/FreeList.scala:24`。
- 参数：`size=56`、`allocWidth=3`、`indexWidth=6`、`countWidth=2`、`windowSize=6`；内部 `windowCount` 为 3 bit（`log2Ceil(windowSize+1)`），`allocateWindow[0..5]` 每项 6 bit，`headPtr_value`/`tailPtr_value` 各 3 bit（模 6 环形指针值），`reservedMask` 56 bit。
- 实际端口（以导出 SV 第 46-57 行为准，不绑定已删除端口）：

| 端口 | 方向 | 宽度 | 语义（inferred） |
|---|---|---|---|
| `clock` / `reset` | input | 1 | 上升沿时钟；`always @(posedge clock or posedge reset)` 异步高有效复位 |
| `io_freeBitmap` | input | 56 | bit=1 表示对应槽位当前空闲；上层 `LoadQueueRAW` 以 `~allocated.asUInt` 驱动 |
| `io_allocateCount` | input | 2 | 本拍确认消费的前缀候选槽位数，合法范围 0..3 且不超过 `PopCount(canAllocate)` |
| `io_allocateSlot_0..2` | output | 6 ×3 | 窗口头部第 0/1/2 个候选槽位编号（6 bit，合法值为 0..55；无效 rank 为 don't-care） |
| `io_canAllocate_0..2` | output | 1 ×3 | 对应候选是否有效；设计意图为 `canAllocate(rank) = windowCount > rank`（导出 SV 1582-1584 以 `|windowCount`、`|windowCount[2:1]`、`windowCount>2` 实现） |

- 握手与观察边界：该 DUT 只有 `clock`/`reset` 时序，没有输入 `valid/ready` 握手、没有输出反压输入、没有 `flush/redirect/cancel` 或错误/状态端口。输出 `io_allocateSlot_*` 与 `io_canAllocate_*` 仅由寄存器状态组合产生，不组合依赖当拍 `io_freeBitmap`/`io_allocateCount`（inferred，见 SV 75-95、1582-1584 与寄存器写入 1298-1357）。
- 上游实例与责任：`LoadQueueRAW.scala:117-120` 实例化 `BitMapFreeList`（`LoadQueueRAWSize`、`LoadPipelineWidth`），`:121` 驱动 `freeList.io.freeBitmap := ~allocated.asUInt`，`:134` 驱动 `freeList.io.allocateCount := PopCount(acceptedVec)`，`:143-146` 用 `offset = PopCount(needEnqueue.take(w))` 读取 `canAllocate(offset)`/`allocateSlot(offset)` 并驱动 `enq.ready`，`:145,148` 将 `allocateSlot` 作为 `enqIndexVec`，`:149-174` 在 `needEnqueue(w) && enq.ready` 时置 `allocated(enqIndex)` 并写 paddr/mask/uop，`:183-190` 与 `:199-213` 处理释放与撤销，`:215` 以 `!freeList.io.canAllocate.head` 产生 `lqFull`。本 DUT 只负责“空闲位图 → 预取候选槽位前缀”的分配视图；`allocated` 账本、地址/掩码写入、撤销/回滚、`lqFull` 策略属于 `LoadQueueRAW` 及更上层，不由本 DUT 的测试结果代替。注意 `acceptedVec` 的 lane 位置在 `needEnqueue` 稀疏时也可稀疏，但被接受的压紧 offset 是连续前缀（`offset` 从 0 递增），DUT 只看到 `PopCount(acceptedVec)`。
- 版本冲突：随附 `design__freelist.md` 的旧基线行为（延迟回收通道、`validCount`/`empty`）在当前 RTL 中不存在；不得据此要求不存在的端口，也不得把当前 RTL 行为直接写成 `confirmed`。`design__README.md:3` 与 `verification__README.md:16` 表明随附文档是验证侧整理/骨架，不是设计 owner 批准依据。

## 合法输入域

- `io_freeBitmap` 必须与调用者真实持有集合一致：仍被窗口保留（`reservedMask=1`）的槽位在 `freeBitmap` 中必须保持 1（`FreeList.scala:120` 的 `XSError`）；已被上层 `LoadQueueRAW` 分配占用的槽位（`allocated=1`）必须为 0（即 `freeBitmap=~allocated`）；不得对同一槽位重复“释放”或在未被保留且仍被上层持有时置 1。
- `io_allocateCount` 只能取 0..3 且不超过当前 `PopCount(canAllocate)=min(windowCount,3)`（`FreeList.scala:117`）；上层由 `needEnqueue` 压紧产生 `acceptedVec` 连续接受前缀，`allocateCount=PopCount(acceptedVec)` 天然满足该约束。
- 复位释放时，若 `freeBitmap` 有置位，合法性要求窗口保留的槽位 0..5 都必须为 1（`freeBitmap[5:0]=6'h3F`）；复位期间不施加分配/释放，复位终止旧窗口与保留状态。
- 容量不足时的无效 `allocateSlot` 是 don't-care，不比较无效候选，也不为提高覆盖而请求无效 offer。
- 导出 SV 不含 `XSError` 断言（对 SV 全文检索无 `XSError`/`assert`）；以上非法域约束作为测试生成器的合法域合同，不能用非法探针当作正常功能反例。

## 同拍顺序、握手、取消与异常边界

- **无握手/无背压端口**：DUT 不提供输出 `valid/ready` 握手，也不接收背压输入；`canAllocate` 表达当前候选是否可用，消费由输入 `allocateCount` 在上升沿表达。不要为本 DUT 虚构握手、背压或取消信号义务。
- **同拍顺序**：输出是寄存器状态的组合函数，在同一拍内随寄存器稳定；`io_freeBitmap`/`io_allocateCount` 在上升沿被采样。重填申请依据拍初 `windowCount` 与拍初 `reservedMask`（`refillBitmap=io_freeBitmap & ~reservedMask`），本拍 `allocateCount` 释放的窗口空间不会让本拍追加更多候选；拍初已保留的槽位（包括本拍待消费候选）不会被同拍重填重复选中；重填写入与指针/计数、保留位图更新在同一个上升沿生效，下一拍输出可见。
- **取消/刷新（flush/redirect）**：DUT 没有 `redirect/flush/cancel` 输入，也没有取消某次已选候选的协议；`LoadQueueRAW` 的撤销通过在后续拍清除 `allocated` 位、使 `freeBitmap` 对应位重新为 1 表达，DUT 只把它当作普通空闲位进入后续重填。本层不承诺同拍取消已输出候选。
- **异常/优先级**：无异常或错误响应端口；源码 `XSError` 断言未保留在导出 SV，不依赖 DUT 运行时拦截非法输入。
- **复位时序**：`reset` 为异步高有效；复位有效时寄存器异步进入初态，释放后保持初态直到下一个有效上升沿；测试在复位期间不施加合法事务。

## 主要风险

1. **独立规格缺失与版本冲突**：旧文档描述不同基线/微架构；当前全部需求只能保持 `inferred`/`open`，不能声称独立确认正确性。
2. **观察点不足与内部状态盲区**：当前 DUT 仅导出 `canAllocate[3]` 与 `allocateSlot[3]`，没有 `empty`/`validCount` 或内部状态端口；`windowCount` 超过 3 时 `canAllocate` 饱和为全 1（4/5/6 不可单拍区分），窗口可见前缀之后的项（rank≥3）与 `headPtr/tailPtr/reservedMask` 不可直接观察，需要独立模型和连续输出序列间接核对，存在盲区风险。
3. **窗口与重填时序**：重填依赖拍初 `windowCount`（与 `allocateCount` 无关），新释放槽位下一拍才进入候选；拍初保留的槽位不会被同拍重填；易误判同拍可用性或吞吐。
4. **非 2 幂槽位数 56**：指针模 6 回绕与槽位编号 0..55 的映射不可按简单二进制截断；需要多轮回绕覆盖；合法候选不得出现 56..63。
5. **非法输入未被 DUT 拦截**：导出版本删除 `XSError` 断言，必须由环境保证合法激励，并在独立 checker 中核对不变量，不能以 DUT 输出反推合法输入。
6. **旧文档残余行为**：延迟回收、通道积压、`validCount`/`empty` 等不在当前 RTL 范围，不得计入通过或覆盖信用。

## 观察精度与未证明范围

以下按“规格语义—源码读写者—实际导出端口”三向核对，逐项给出关闭条件、承接层与影响；内部寄存器名均来自当前 `BitMapFreeList_1.sv`/`FreeList.scala`。

| 观察 ID | 字段/行为 | 内部语义宽度 | 实际导出端口 | 源码写者/读者 | 消费者需要 | 判断与关闭条件 | 承接/影响 |
|---|---|---|---|---|---|---|---|
| OBS-FREE | `io_freeBitmap` 空闲位图 | 56 bit 输入 | 输入 `[55:0]` | 写者 `LoadQueueRAW.scala:121`（`~allocated.asUInt`）；读者 `FreeList.scala:62`、SV 96-152 | 上层按持有/释放更新 | 输入可见，合法域待环境断言核对；非法输入不产生通过信用 | LoadQueueRAW；本层不跟踪所有权 |
| OBS-COUNT | `io_allocateCount` 消费数 | 2 bit 输入（0..3） | 输入 `[1:0]` | 写者 `LoadQueueRAW.scala:134`（`PopCount(acceptedVec)`）；读者 `FreeList.scala:100-110` | 上层压紧接受的连续前缀 | 输入可见；合法上界 `min(windowCount,3)` 由模型核对 | LoadQueueRAW |
| OBS-SLOT | `io_allocateSlot_0..2` 候选槽号 | 每项 6 bit 输出，有效值 0..55 | 输出 `[5:0]×3` | 读者 `LoadQueueRAW.scala:145,148`；写者 SV 84-95、1579-1581 | 有效 rank 的槽位身份、顺序、唯一性与范围 | 有效 rank 与独立模型比较；canAllocate=0 时 don't-care；有效项落在 0..55 且有效前缀无重复为 checker 不变量 | 上层选择/分配；本层不证明上层接受策略 |
| OBS-CAN | `io_canAllocate_0..2` 有效前缀 | 每项 1 bit 输出；由 `windowCount` 饱和表达 | 输出 `×3` | 读者 `LoadQueueRAW.scala:144,146,215`；写者 SV 1582-1584 | 候选有效性与 `lqFull` 判定 | 与独立模型前缀比较；全 1 仅证明 `windowCount>=3`，不能单拍区分 4/5/6 | LoadQueueRAW；上层容量策略不证明 |
| OBS-WIN | `allocateWindow[0..5]` 窗口内容（含不可见尾部） | 6×6 bit 寄存器 | 无直接端口；仅头部有效 rank 经 `allocateSlot` 可见 | 写者 SV 1312-1347（refill 写入）；读者 SV 75-95（readWindow 选择） | 后续有效候选顺序 | 只能通过连续输出序列与独立窗口/FIFO 模型比较闭合；可见前缀之后的项在 headPtr 推进前不可观察，不能读取内部作 expected | 本层状态；影响单拍可观察性，需多拍序列与模型核对 |
| OBS-CNT | `windowCount` 窗口计数 | 3 bit 寄存器 | 无直接端口；仅经 `canAllocate` 饱和为 0..3 前缀可见 | 写者 SV 1356-1357（`+refillCount-allocateCount`）；读者 SV 1582-1584、refillReq（SV 994-996） | 重填资格与容量前缀 | 由独立模型维护并与输出前缀、后续重填行为核对；>3 的精确值单拍不可区分，需序列行为闭合 | 本层状态；单拍盲区使错误实现可能只在多拍暴露 |
| OBS-PTR | `headPtr_value`/`tailPtr_value` 环形指针 | 各 3 bit（模 6 值）；Chisel `tailPtr.flag` 1 bit | 无直接端口；headPtr 经候选轮转可见，tailPtr 经后续重填位置可见 | 写者 SV 1348-1355；读者 SV 70-95、1000-1002 等；flag 仅用于 `XSError distanceBetween`，SV 已裁剪 | 回绕后的候选与追加位置 | 由连续输出/重填序列与独立模型核对；flag 无功能端口且无断言读者，按裁剪处理但需在报告中说明 | 本层状态；影响单拍可观察性与断言可用性 |
| OBS-MASK | `reservedMask` 保留位图 | 56 bit 寄存器 | 无直接端口 | 写者 SV 1358-1535；读者 SV 96（`~reservedMask`） | 重填去重与槽位所有权 | 通过独立账本预测重填集合与多轮交付闭合；因断言移除，环境须自行保证 `freeBitmap` 合法且 checker 核对不重复保留 | 本层状态；非法输入不会被 DUT 拦截 |
| OBS-ASSERT | 源码 `XSError` 不变量（连续有效掩码、消费不超有效前缀、计数容量、指针与计数一致、保留位图与 freeBitmap 一致、cachedMask 与 reservedMask 一致、计数无重复/越界） | `FreeList.scala:116-122` 断言 | 导出 SV 无 `XSError`/`assert`（全文检索确认） | 设计源码断言；SV 未保留 | 环境/checker 需自行验证等价不变量 | 不可依赖 DUT 运行时诊断；由环境合法域断言与独立模型核对；报告需披露该裁剪及其影响 | 观察/验证侧承接；影响非法输入与内部一致性可见性 |

- 可观察：`io_allocateSlot_0..2`、`io_canAllocate_0..2` 为真实导出输出；输入 `io_freeBitmap`、`io_allocateCount` 可在稳定/采样相位被动观察。
- 不可直接观察：`allocateWindow`、`headPtr`/`tailPtr`、`windowCount`、`reservedMask` 等内部寄存器未导出；只能通过独立账本模型与输出序列间接核对，不能读取 DUT 内部作为 expected。`windowCount` 4/5/6 与 rank≥3 的窗口尾部是明确的单拍观察盲区，必须以多拍序列和独立模型闭合，不能声明为已观察。
- 未证明/出域：上层 `LoadQueueRAW` 的 `allocated` 生命周期、enqueue 接受/撤销、地址/掩码写入、`lqFull` 策略与父级组合行为不在本 DUT 证明范围；旧基线文档中的回收通道/`validCount`/`empty` 行为不适用当前 RTL，保持未验证/出域。当前阶段未运行 DUT，所有动态行为均未验证。

## 覆盖目标

- 功能覆盖：按后续验证规格建立行为族/结果域矩阵与覆盖组；默认目标为各活跃覆盖点/交叉 100%，每个 bin 必须有合法激励入口、真实采样沿和独立比较，reached 与 checked 分开。
- 原生覆盖：`ut_line_coverage=true`，行覆盖必须采集；按 `ut_native_coverage_thresholds=default` 的目标为行/分支/翻转各 90%（仅对已采集指标）。任何未命中零点须逐项审阅并区分缺用例、不可达/配置不适用、出本层责任或观察受限；不得删 bin、降低 goal 或扩大排除来取得绿色结果。
- 覆盖缺口与真实 FAIL 均如实进入报告；覆盖命中不替代功能正确性判定。

## 退出约定

依据用户指令“Build the Toffee unit test environment for DUT BitMapFreeList_1, run simulation, and verify functional correctness and coverage. Report verified outcomes and limitations.”，本任务按“如实报告已验证结果与局限”的交付口径约定：完成 Toffee 环境、真实 DUT 构建、合法激励执行、独立比较与覆盖采集，并在报告中区分已验证通过、真实 FAIL、未执行/未证明和范围排除；不预设全部硬件行为必然 PASS。

若存在必须用户裁决的关键条件，在报告中列明缺失材料与下一确认动作；本阶段识别到的关键条件是：当前 `BitMapFreeList_1` 的独立设计合同/基线确认缺失（R-SPEC-CONFLICT），需要设计 owner 提供与当前 RTL 版本一致的批准规格或确认当前 RTL 语义为预期。未确认前继续以 `inferred` 候选行为推进实现与运行，并在报告中保留“未独立确认”的限制，不将其静默升级为 PASS。

```yaml
kind: design
dut: BitMapFreeList_1
behavior_groups:
  - id: G-RESET
    behavior: 复位重建初始预取窗口、指针、计数与保留位图，并输出初始有效前缀
    source: BitMapFreeList_1/FreeList.scala#L40-L49
    responsibility: 本层 BitMapFreeList_1；与上层 allocated 复位对齐由 LoadQueueRAW 承接
    requirements: [R-RESET]
  - id: G-ALLOC
    behavior: 按窗口头部顺序与有效前缀交付候选槽位，allocateCount 消费前缀并推进窗口
    source: BitMapFreeList_1/FreeList.scala#L50-L57
    responsibility: 本层 BitMapFreeList_1；上层压紧 offset 选择与 enqueue 接受由 LoadQueueRAW 承接
    requirements: [R-ALLOC-ORDER, R-ALLOC-PREFIX, R-ALLOC-IDLE]
  - id: G-REFILL
    behavior: 从空闲位图中选择未被保留的最低编号空闲槽位追加进窗口，新释放项下一拍可见
    source: BitMapFreeList_1/FreeList.scala#L59-L101
    responsibility: 本层 BitMapFreeList_1；freeBitmap 与持有集合一致由上层调用者承接
    requirements: [R-REFILL, R-REFILL-LATENCY]
  - id: G-CAPACITY
    behavior: 2W 窗口容量与可分配前缀表达，耗尽后不承诺不存在容量，释放回收后可恢复
    source: BitMapFreeList_1/FreeList.scala#L53-L57
    responsibility: 本层 BitMapFreeList_1；lqFull 等上层容量策略不由本层证明
    requirements: [R-CAPACITY]
  - id: G-OWNERSHIP
    behavior: 保留位图与缓存窗口一致、已分配候选移出保留集、不重复或丢失槽位所有权
    source: BitMapFreeList_1/FreeList.scala#L104-L122
    responsibility: 本层 BitMapFreeList_1 的保留与分配不变量；上层真实所有权账本由 LoadQueueRAW 承接
    requirements: [R-OWNERSHIP, R-LEGAL-DOMAIN]
  - id: G-SPEC-BASIS
    behavior: 当前 RTL 与随附旧基线文档在接口与微架构上冲突，独立设计依据缺失
    source: BitMapFreeList_1/design__freelist.md#微架构行为
    responsibility: 需设计 owner 确认当前基线 BitMapFreeList_1 的预期语义；本层不自行按 RTL 改平文档
    requirements: [R-SPEC-CONFLICT]
requirements:
  - id: R-RESET
    statement: 复位将 allocateWindow 初始化为 [0,1,2,3,4,5]，headPtr=0、tailPtr=0、windowCount=6、reservedMask=0x3F；复位释放且输入满足合法域（freeBitmap[5:0]=6'h3F）时输出 canAllocate=[1,1,1] 与 allocateSlot=[0,1,2]
    precondition: reset 高有效并保持至少一个时钟沿；复位期间不施加合法分配/释放事务；复位释放时窗口保留槽位 0..5 在 freeBitmap 中为 1 以满足合法域
    observation: 复位释放后及后续上升沿被动采样 io_canAllocate_0..2 与 io_allocateSlot_0..2，并与独立模型状态比较
    timing: 异步高有效复位（always @(posedge clock or posedge reset)，SV 1298-1310）；复位后输出为寄存器状态的组合函数，释放后在输入稳定相位即可观察
    source: BitMapFreeList_1/FreeList.scala#L40-L49
    basis: inferred
    next_action: 向设计 owner 确认复位语义、复位有效沿及与 LoadQueueRAW allocated 复位的一致性；确认前仅作为 RTL 推断候选验证
  - id: R-ALLOC-ORDER
    statement: allocateSlot(rank) 返回窗口 (headPtr+rank) mod windowSize(=6) 处的槽位；在合法分配下窗口按 FIFO 顺序交付槽位，复位后全空闲位图下依次交付 0..55，不重复不遗漏；输出仅由寄存器状态决定，不随本拍 freeBitmap/allocateCount 组合变化
    precondition: 合法 freeBitmap（与持有集合一致）且 allocateCount 不超过当前有效前缀
    observation: 每个上升沿被动采样 io_allocateSlot_0..2 与 io_canAllocate_0..2；只比较 canAllocate 为真的候选
    timing: 候选由寄存窗口与 headPtr 组合输出；本拍 allocateCount 在上升沿消费前缀并推进 headPtr，下一拍输出反映新头部
    source: BitMapFreeList_1/FreeList.scala#L50-L57
    basis: inferred
    next_action: 取得独立规格确认槽位交付顺序与窗口语义；当前由独立 FIFO/窗口模型作为候选 oracle
  - id: R-ALLOC-PREFIX
    statement: canAllocate(rank) 等于 windowCount > rank，形成从 rank 0 开始的连续有效前缀，可观察有效候选数等于 min(windowCount,3)；allocateCount 取 0..min(windowCount,3) 且不得超过 PopCount(canAllocate)；无效 rank 的 allocateSlot 为 don't-care
    precondition: allocateCount 取 0..min(windowCount,3) 的合法值；windowCount 由独立模型维护
    observation: 被动采样 io_canAllocate_0..2 与 io_allocateSlot_0..2；对 canAllocate=0 的候选不作数据比较；canAllocate 全 1 只能证明 windowCount>=3，不能单独区分 4/5/6（内部盲区）
    timing: canAllocate 与 allocateSlot 为同拍组合输出（仅由寄存器状态驱动），allocateCount 在上升沿生效
    source: BitMapFreeList_1/FreeList.scala#L52-L57
    basis: inferred
    next_action: 确认上层 offset 选择合同与 don't-care 范围；未确认前不将无效候选当错误
  - id: R-ALLOC-IDLE
    statement: 当 allocateCount=0 且本拍 refillCount=0（如 windowCount=6 或 refillBitmap=0）时，窗口内容、headPtr、tailPtr、windowCount 与 reservedMask 保持，输出候选与有效前缀不变
    precondition: 合法输入；allocateCount=0；本拍重填条件全假（由独立模型按拍初 windowCount 与 refillBitmap 判定）
    observation: 连续空拍前后被动采样 io_allocateSlot_0..2 与 io_canAllocate_0..2，并记录输入 freeBitmap
    timing: 每拍上升沿更新；无消费无重填时寄存器保持不变
    source: BitMapFreeList_1/FreeList.scala#L100-L110
    basis: inferred
    next_action: 取得独立合同确认空闲拍保持语义；当前作为 RTL 推断候选
  - id: R-REFILL
    statement: refillBitmap = io_freeBitmap & ~reservedMask；按槽位编号从小到大选取最多 allocWidth=3 个未保留空闲槽位（refillSlotOH(rank) 对应第 rank 个置位项），在 tailPtr+rank (mod 6) 处追加并更新 tailPtr/windowCount/reservedMask；不重复保留同一槽位；拍初 reservedMask 仍包含本拍被 allocateCount 消费的候选，因此这些槽位不会被同拍重填选中
    precondition: 合法 freeBitmap；拍初 windowCount 与窗口空位使 refillReq 为真
    observation: 通过后续 allocateSlot 序列、canAllocate 前缀与独立账本预测比较；必要时结合下一拍输出核对重填结果与追加顺序
    timing: refillBitmap/refillSlotOH 组合依赖本拍 freeBitmap 与拍初 reservedMask/窗口计数，结果在上升沿写入窗口并更新计数器，下一拍输出可见
    source: BitMapFreeList_1/FreeList.scala#L62-L110
    basis: inferred
    next_action: 向设计 owner 确认重填优先级与追加顺序；确认前由独立集合/FIFO 模型比较
  - id: R-REFILL-LATENCY
    statement: 重填资格由拍初 windowCount 与饱和空闲前缀数决定，refillReq(rank) = (min(未保留且 freeBitmap=1 的数量,3) > rank) && (windowCount < windowSize - rank)；即使本拍 allocateCount 释放窗口空间，也不在本拍追加；新进入 freeBitmap 的槽位最早下一拍才出现在候选中
    precondition: 合法 freeBitmap 与 allocateCount；存在拍初空间或新释放位
    observation: 在输入稳定相位记录 freeBitmap/allocateCount，在上升沿后采样输出，比较新释放项出现拍与模型预测
    timing: 一拍寄存延迟；freeBitmap/allocateCount 在上升沿被采样进入窗口寄存器与指针，输出在上升沿前不组合依赖本拍输入
    source: BitMapFreeList_1/FreeList.scala#L86-L102
    basis: inferred
    next_action: 确认同拍释放可见性与吞吐时序合同；当前作为推断候选并由独立时序模型核对
  - id: R-CAPACITY
    statement: 窗口深度 windowSize=6，任一拍有效候选数等于 min(windowCount,3)；当无空闲槽位且窗口耗尽时 canAllocate 全 0，不承诺不存在的容量；释放槽位经重填后有效前缀恢复；windowCount>=3 时三个 canAllocate 全 1 为饱和观察，4/5/6 的区分由独立模型与后续行为序列核对
    precondition: 合法输入；槽位总数 56，分配/释放历史保持所有权守恒
    observation: 被动采样 io_canAllocate_0..2 与 io_allocateSlot_0..2，并由独立占用/空闲集合模型预测前缀与饱和状态
    timing: canAllocate 同拍组合输出；容量恢复受一拍重填延迟约束
    source: BitMapFreeList_1/FreeList.scala#L53-L57
    basis: inferred
    next_action: 取得独立容量/背压合同确认 2W 窗口语义与耗尽边界；当前按推断候选验证
  - id: R-OWNERSHIP
    statement: reservedMask 精确对应当前窗口缓存的槽位集合；被 allocateCount 消费的候选从 reservedMask 移除，新重填项加入；同一槽位不得同时保留两次或在仍被上层持有时被再次交付；有效候选槽位落在 0..55 且有效前缀内无重复
    precondition: 合法 freeBitmap 与 allocateCount；上层正确维护持有集合
    observation: 通过连续有效输出序列与独立所有权账本核对每次交付的槽位身份、唯一性、范围（0..55）与最终回收；源码级不变量 cachedMask=/=reservedMask、PopCount(cachedMask)=/=windowCount 等仅存在于 FreeList.scala 断言，导出 SV 已移除，不读取 DUT 内部
    timing: 所有权转移在上升沿随 allocateCount 与重填更新；跨拍序列核对
    source: BitMapFreeList_1/FreeList.scala#L104-L122
    basis: inferred
    next_action: 确认所有权/保留不变量作为独立要求；确认前仅以独立账本模型作候选比较
  - id: R-LEGAL-DOMAIN
    statement: 合法输入要求 freeBitmap 中仍被窗口保留（reservedMask=1）的槽位保持为 1，已被 LoadQueueRAW 分配占用的槽位为 0（LoadQueueRAW 以 ~allocated.asUInt 驱动）；allocateCount 为 0..3 且不超过 PopCount(canAllocate)，等于 LoadQueueRAW PopCount(acceptedVec)，其中 acceptedVec 的 lane 位置可稀疏但接受的压紧 offset 为连续前缀；导出 SV 未保留 XSError 断言，非法输入行为不作正常功能反例
    precondition: 由测试生成器与 LoadQueueRAW producer 合同保证；不构造超出合法域的正常功能激励
    observation: 在 DriveStable/输入稳定相位记录真实输入，由环境合法域断言与独立模型检查，不把非法探针当作 DUT 失败
    timing: 每拍输入施加前校验合法域；与输出采样相位分离
    source: BitMapFreeList_1/LoadQueueRAW.scala#L121-L146
    basis: inferred
    next_action: 确认上层 producer 合法域与导出端口观察限制；当前以 LoadQueueRAW 实例化连接作为合法域依据
  - id: R-SPEC-CONFLICT
    statement: 随附 design__freelist.md 描述旧基线 FreeList_1 的延迟回收通道、validCount/empty 等行为（该文档表中 freelist_raw/FreeList_1 公开 canAllocate[3] 与 empty，回收按 slot modulo 4 通道积压），与当前 BitMapFreeList_1 RTL 的端口与微架构不一致（当前无 empty/validCount、无回收通道，仅 clock/reset/freeBitmap/allocateCount/allocateSlot/canAllocate）；design__README.md 自述未声明设计 owner 批准，verification__README.md 将 freelist_raw 列为骨架待实现；当前基线独立设计合同缺失，预期语义待确认
    precondition: 当前工作区输入为 derive 模式且无经批准且版本一致的独立规格
    observation: 对照随附文档与当前 RTL 端口/实现，保留两侧证据；不据 RTL 静默改平文档
    timing: 关键语义确认前不将相关候选行为标记为 confirmed 或硬件通过
    source: BitMapFreeList_1/design__freelist.md#微架构行为
    basis: open
    next_action: 请用户/设计 owner 提供与当前 BitMapFreeList_1 版本一致的批准设计规格或确认当前 RTL 语义为预期；确认前继续以 inferred 候选实现并在报告披露限制
checkpoints:
  - id: C-RESET
    requirement: R-RESET
    stimulus: 施加合法复位（至少覆盖一个时钟沿）后释放，初始 freeBitmap 为合法状态（窗口保留槽位 0..5 置 1）
    observation: 复位释放后被动采样 io_allocateSlot_0..2 与 io_canAllocate_0..2
    comparison: 与独立模型比较复位后候选 [0,1,2] 及 canAllocate=[1,1,1]，并核对后续无旧状态残留
  - id: C-ALLOC-ORDER
    requirement: R-ALLOC-ORDER
    stimulus: 复位后以全空闲位图和合法 allocateCount 序列（单个、部分批次、满带宽）分配全部 56 个槽位
    observation: 每个上升沿采样有效前缀内的 io_allocateSlot 与 io_canAllocate
    comparison: 与独立窗口/FIFO 模型逐槽位身份比较，验证顺序 0..55 且无重复/遗漏
  - id: C-ALLOC-PREFIX
    requirement: R-ALLOC-PREFIX
    stimulus: 在 windowCount 取 0..6 的不同状态构造合法 allocateCount（含 0、1、2、3），覆盖窗口为空、仅余 1/2、满窗口
    observation: 同拍采样 io_canAllocate_0..2 与 io_allocateSlot_0..2；无效候选不比较数据
    comparison: 核对 canAllocate 为连续前缀且等于 windowCount>rank，有效候选与独立模型一致，无效候选按 don't-care 处理；全 1 时按独立模型判断 windowCount 而非凭输出猜测
  - id: C-ALLOC-IDLE
    requirement: R-ALLOC-IDLE
    stimulus: 在有空闲槽位、窗口耗尽与存在重填边界时分别施加 allocateCount=0 的连续空拍
    observation: 空拍前后采样 io_allocateSlot 与 io_canAllocate，并记录输入 freeBitmap
    comparison: 核对无消费无重填时输出与独立模型状态保持；有重填时仅按重填合同变化
  - id: C-REFILL
    requirement: R-REFILL
    stimulus: 通过合法 freeBitmap 在窗口有空位时释放任意已持有槽位（含低编号/高编号混合），随后继续分配
    observation: 采样重填后各拍 io_allocateSlot 序列与有效前缀
    comparison: 独立集合/FIFO 模型预测最低编号未保留空闲槽位按序追加，核对不重复、不丢失及追加顺序
  - id: C-REFILL-LATENCY
    requirement: R-REFILL-LATENCY
    stimulus: 在窗口满/半满与同拍 allocateCount 变化的组合下改变 freeBitmap，释放新槽位
    observation: 在输入稳定相位记录 freeBitmap 与 allocateCount，在下一拍及后续上升沿采样输出
    comparison: 核对新释放槽位仅下一拍可见、拍初 windowCount 决定重填资格，同拍释放不立即进入候选
  - id: C-CAPACITY
    requirement: R-CAPACITY
    stimulus: 分配至完全耗尽、仅余 1/2 个候选，再释放子集/全部槽位并重新分配
    observation: 采样 io_canAllocate 前缀与 io_allocateSlot 有效候选
    comparison: 与独立占用/空闲模型比较有效前缀长度与耗尽行为，耗尽时 canAllocate 全 0，恢复后按重填时序重新可用
  - id: C-OWNERSHIP
    requirement: R-OWNERSHIP
    stimulus: 交错执行分配、释放与重填，覆盖全部槽位多轮复用、56 非 2 幂指针回绕与保留边界
    observation: 连续记录每拍有效 io_allocateSlot 输出与输入 freeBitmap 历史
    comparison: 独立所有权账本核对每次交付槽位当时空闲、在途不重复、范围 0..55、多轮后每个槽位按轮恰好归还一次
  - id: C-LEGAL-DOMAIN
    requirement: R-LEGAL-DOMAIN
    stimulus: 仅生成符合 LoadQueueRAW producer 合法域的输入（freeBitmap=~allocated 历史、allocateCount 为压紧接受前缀）并覆盖合法边界
    observation: 输入稳定相位记录 freeBitmap/allocateCount 并由环境合法域断言检查
    comparison: 合法域断言与独立模型核对输入合法（保留槽位为 1、已分配为 0、allocateCount 不超 PopCount(canAllocate)）；不将非法探针结果作为正常功能判定
  - id: C-SPEC-CONFLICT
    requirement: R-SPEC-CONFLICT
    stimulus: 独立设计依据确认前不为此项构造功能通过样本，仅做文档与 RTL 端口/语义对照记录
    observation: 保留旧文档与当前 RTL 两侧证据及端口差异记录
    comparison: 等待设计 owner 确认预期语义；本项在确认前保持 open，不计作已验证通过
```

## 未决项与下一步

- R-SPEC-CONFLICT（open）：需用户/设计 owner 提供与当前 `BitMapFreeList_1` 版本一致的批准设计规格或确认当前 RTL 语义；确认前所有动态结果只能作为 inferred 候选行为验证，报告需明确局限。
- 其余 requirements 均为 `inferred`，由独立模型与合法激励在后续阶段验证；当前阶段未运行仿真，不声明任何行为已通过。
- 观察精度残余：`windowCount` 4/5/6 与窗口尾部 rank≥3 存在单拍观察盲区；`reservedMask`/内部指针/窗口内容不可直接读取；源码 `XSError` 不变量未保留到导出 SV。后续阶段需在独立模型、checker 与合法域断言中承接这些盲区，并在报告中保留“未独立确认设计规格”的局限。

## 规格复核记录（3.4.2）

- 复核范围：`ut_project/results/input_inventory.json` 记录 `document_mode=derive`、`documents={}`，工作区没有可逐物理行映射的原始输入文本规格，因此不创建 `docs/spec/verification/BitMapFreeList_1-line-map.md`，也不编造来源行号；改为对照当前 RTL 与 producer/consumer 源码核对行为分组、要求和检查点。
- 依据核对：逐条对照 `BitMapFreeList_1/FreeList.scala` 全文（L24-L123：窗口与指针初始化 L40-L49、候选输出 L50-L57、refillBitmap/前缀计数/refillReq/写入 L62-L102、reservedMask 更新 L104-L110、XSError 不变量 L112-L122）、`BitMapFreeList_1/BitMapFreeList_1.sv` 端口表 L46-L57、寄存器复位/写入块 L1298-L1357 与输出赋值 L1579-L1584、`BitMapFreeList_1/LoadQueueRAW.scala` producer/consumer 连接，以及旧基线 `design__freelist.md`、`design__README.md`、`verification__README.md`。
- 一致性结论：6 个 behavior_groups 覆盖全部 10 条 requirements（每条 requirement 恰有一个所属组）；10 条 requirements 与 10 条 checkpoints 一一对应，每条 checkpoint 的 stimulus/observation/comparison 与要求语义、合法域和时序一致；`R-REFILL`/`R-REFILL-LATENCY` 的拍初 windowCount 与当拍 freeBitmap 前缀资格、一拍寄存可见性、`R-OWNERSHIP` 的 reservedMask 更新与 L104-L122 一致；`R-ALLOC-PREFIX` 的 canAllocate 饱和语义与 L53-L57/L1582-L1584 一致；`R-LEGAL-DOMAIN` 的 `freeBitmap=~allocated` 与保留槽位为 1 与 `LoadQueueRAW.scala:121` 及 `FreeList.scala:120` 一致。
- 实际修正：本轮未发现引用错链、行为遗漏或需要改写的 requirement/checkpoint；未修改 requirements/checkpoints 内容，仅在本节登记复核范围与结论（derive 模式下无原始行映射可修正）。
- 待确认项：`R-SPEC-CONFLICT`（open）仍缺与当前 RTL 版本一致的独立批准设计规格；其余 9 条 requirement 仍为 `inferred` 候选，需设计 owner 确认后才能升级为 `confirmed`；内部状态观察盲区（windowCount 4/5/6、rank>=3 窗口尾部、reservedMask/指针不可直接读、SV 移除 XSError）按观察精度表由后续独立模型/合法域断言承接，当前未验证。
