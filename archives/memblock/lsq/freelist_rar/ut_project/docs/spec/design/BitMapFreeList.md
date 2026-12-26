
# BitMapFreeList 设计规格

## 1. 本次 DUT、参数与版本

- DUT 名称与顶层：`BitMapFreeList`（`ut_project/workspace.json` 登记 key 同为 `BitMapFreeList`，testbench `bitmapfreelist`，环境入口 `env/__init__.py`，测试入口 `tests`）。
- 输入盘点 `UTProject(action="inspect")` 返回的 RTL：`BitMapFreeList/BitMapFreeList.sv`（唯一模块声明 `module BitMapFreeList`，第 46 行），其 Chisel 定义来源为 `BitMapFreeList/FreeList.scala` 的 `class BitMapFreeList(size: Int, allocWidth: Int)`（第 24 行）。`BitMapFreeList/LoadQueueRAR.scala` 第 117-120 行以 `size = LoadQueueRARSize`、`allocWidth = LoadPipelineWidth` 实例化该类，是当前 top 的实际调用者。
- 当前盘点 RTL 指纹（`ut_project/results/input_inventory.json`）：`BitMapFreeList/FreeList.scala` = `419da20527b87c5394e025e7351a6ec47dfe6235161dd0a86afd36688710d4ec`；`BitMapFreeList/BitMapFreeList.sv` = `ea4fd01e2a35b8e8a7c13b055e02d9200f8e864d1096ee120515b46bd8431fd0`；`BitMapFreeList/LoadQueueRAR.scala` = `9a734c1ccb01943803491286ed1868166eb2ca2bf7a4b5a3656653216a005acc`。
- 文档模式：`document_mode = derive`；`UTProject(action="inspect")` 返回 `documents = {}`，没有登记为独立 confirmed 来源的输入文档。

| 参数 | 本次值 | 依据位置 |
|---|---:|---|
| size | 96（`io_freeBitmap[95:0]`） | `BitMapFreeList.sv:49`；`FreeList.scala:24,27` |
| allocWidth | 3（`io_allocateSlot_0..2`、`io_canAllocate_0..2`） | `BitMapFreeList.sv:51-56`；`FreeList.scala:24,34-35` |
| indexWidth | 7（槽位编号 0..95） | `FreeList.scala:27`；`BitMapFreeList.sv:51-53` |
| countWidth | 2（`io_allocateCount[1:0]`，合法 0..3） | `FreeList.scala:28`；`BitMapFreeList.sv:50` |
| windowSize | 6（`2 * allocWidth`，预分配窗口） | `FreeList.scala:29`；`BitMapFreeList.sv:59-64`（`allocateWindow_0..5`） |
| reset | 高有效异步复位（`always @(posedge clock or posedge reset)`）：窗口初始化为 `[0,1,2,3,4,5]`，headPtr value=0，tailPtr value=0 且 CircularQueuePtr flag=1（尾指针领先窗口 6 项），windowCount=6，reservedMask=`96'h3F` | `BitMapFreeList.sv:2541-2553`；`FreeList.scala:40-49` |
| 参数约束与内部位宽 | `require(allocWidth > 0 && size >= allocWidth)`；windowCount 位宽 3（`log2Ceil(windowSize+1)`）；headPtr/tailPtr 各含 3 位 value 与 flag | `FreeList.scala:26,29,41-48`；`BitMapFreeList.sv:65-68` |

## 2. 文档版本核对与冲突证据

工作区启动时只读目录 `BitMapFreeList/` 还包含 `design__freelist.md`、`design__README.md`、`verification__README.md`、`verification__plan.md`。核对发现这些文档描述的基线与当前 RTL 不一致，两侧证据按合同保留，不按 RTL 擅改要求：

| 来源 | 所描述的 DUT / 接口 | 与当前 RTL 的差异 |
|---|---|---|
| `BitMapFreeList/design__freelist.md`（基线 `893e1580b`） | 非预分配 `freelist_rar / FreeList`（96，公开 `canAllocate[3]`、`validCount`）；预分配 `freelist_raw`（56）、`freelist_replay`（120）、`freelist_uncache`（16）；带 `allocateReq`/`empty` 端口；释放按 slot mod 4 回收通道积压、下一拍选择、再下一拍返回 | 当前 RTL 只有单 top `BitMapFreeList`（96，allocWidth=3），无 `validCount`/`empty`/`allocateReq`；释放通过 96 位 `freeBitmap` 位图即时参与下一窗口回填，没有 mod 4 回收通道 |
| `BitMapFreeList/verification__README.md`（基线 `public-9b0eeb0a5`） | 4 个 FreeList DUT：`freelist_rar/BitMapFreeList`、`freelist_raw/BitMapFreeList_1`、`freelist_replay/BitMapFreeList_2`、`freelist_uncache/BitMapFreeList_3`，状态均为“骨架；合同与环境待实现” | 当前工作区只有 `BitMapFreeList.sv` 的单个 `module BitMapFreeList`，不存在 `_1/_2/_3` top；本次范围只覆盖当前真实 top |
| `BitMapFreeList/design__README.md`（基线 `public-a0c2a26cb`） | 4 个 FreeList top 共用同一类，`FreeList` 定义于 `FreeList.scala:25`，实例为 `freelist_rar/raw/replay/uncache` | 当前 RTL 只有单个 `BitMapFreeList`，定义行实际为 `FreeList.scala:24`；其余变体不在本次工作区，不构成当前 top 的独立要求 |
| `BitMapFreeList/verification__plan.md`（基线 `public-a0c2a26cb`） | 23 个叶子 DUT 各有独立环境；FreeList 4 个变体按参数一对一拆分 | 与当前单 top 输入盘点不一致；本 DUT 以真实 `BitMapFreeList`（96/3）为唯一范围，旧计划不作为行为 oracle |
| `BitMapFreeList/FreeList.scala` 与 `BitMapFreeList.sv`（本次输入 RTL） | `class BitMapFreeList(size, allocWidth)`：位图 `freeBitmap & ~reservedMask` 逐级前缀计数，每拍最多回填 3 个最低编号未保留槽位，6 项预分配窗口 FIFO，输出 `allocateSlot[0..2]`、`canAllocate[0..2]`；注释明确“A newly released entry participates immediately; there is no extra bitmap pipeline stage.” | RTL 与旧文档语义、端口、变体数均不同；RTL 本身不是独立需求依据 |

结论：当前 DUT 的关键 expected 没有可引用的独立 confirmed 来源。全部行为要求只按 RTL/源码推断并标注 `inferred`；独立合同缺失单列为 `open` 的 BMF-CONTRACT，请用户/负责人确认或提供对应基线规格（见 §6）。

## 3. 接口、责任边界与观察精度

### 3.1 实际导出端口（黑盒观察点）

| 端口 | 方向/宽度 | 语义（RTL 推断，inferred） | 依据 |
|---|---|---|---|
| `clock` | input 1 | 上升沿更新全部寄存器 | `BitMapFreeList.sv:47,2541` |
| `reset` | input 1 | 高有效异步复位，恢复 §1 初值 | `BitMapFreeList.sv:48,2542-2552` |
| `io_freeBitmap` | input [95:0] | 调用者所有权位图，1=槽位可回填；DUT 只回填 `freeBitmap & ~reservedMask` 的槽位 | `BitMapFreeList.sv:49,96`；`FreeList.scala:62` |
| `io_allocateCount` | input [1:0] | 本拍确认消耗的候选前缀数量 0..3；推进 headPtr/windowCount | `BitMapFreeList.sv:50,2599-2600`；`FreeList.scala:100-102` |
| `io_allocateSlot_0..2` | output [6:0] | 窗口头部第 0..2 位候选槽位编号，按 headPtr 环绕读取 `allocateWindow` | `BitMapFreeList.sv:51-53,84-95,2646-2648` |
| `io_canAllocate_0..2` | output 1 | `windowCount>0 / >1 / >2`，连续前缀候选有效标志 | `BitMapFreeList.sv:54-56,2649-2651` |

### 3.2 责任边界与观察精度

| 行为 ID / 语义 | 来源版本/条款 | 本层责任与输入前提 | 观察点/禁止副作用 | 上层承接 | 状态与证据 |
|---|---|---|---|---|---|
| BMF-RESET 复位重建窗口 | `FreeList.scala:40-49`；`BitMapFreeList.sv:2541-2553`（inferred） | 本层 `BitMapFreeList`；复位期间调用者不发有效分配/释放 | 复位释放后有效输出（`canAllocate`/`allocateSlot`）；不携带旧分配/回收 | 调用者复位期间不驱动有效事务 | 未执行，待后续阶段补验证 |
| BMF-ALLOC 前缀分配与顺序交付 | `FreeList.scala:50-57,100-106`（inferred） | 本层；合法前提 `allocateCount` 不超过连续有效前缀 | 本拍 `allocateSlot[0..allocateCount-1]` 与独立所有权账本；不得重复交付 | 调用者按自己的压紧 offset 取槽位 | 未执行 |
| BMF-CAPACITY 容量/前缀有效标志 | `FreeList.scala:53-57,91,118`；`BitMapFreeList.sv:2649-2651`（inferred） | 本层；`windowCount` 不超过 6 且前缀连续 | `canAllocate[0..2]` 与窗口可用数一致；无效 offer 的 `allocateSlot` 是 don't-care，不比较 | 调用者仅在 `canAllocate[r]` 为真时消费第 r 位 | 未执行 |
| BMF-REFILL 位图回填与去重 | `FreeList.scala:62-99,107-110`（inferred） | 本层；`freeBitmap` 反映调用者当前空闲所有权 | 按编号升序回填未保留槽位，最多 3 个/拍；`reservedMask` 防止重复；新释放位在写入沿后下一拍可见 | 调用者维护 `allocated`/`freeBitmap` 并负责释放 | 未执行 |
| BMF-OVERLAP 分配与回填同拍 | `FreeList.scala:86-110`；`BitMapFreeList.sv:2591-2601`（inferred） | 本层；合法前缀分配与 `freeBitmap` 同拍 | head/tail/windowCount/reservedMask 的净更新；回填容量只看拍初 `windowCount`，不用同拍 `allocateCount` | 上层同拍分配/释放的集成交由父块验证 | 未执行 |
| BMF-WRAP 环形窗口与非 2 幂边界 | `FreeList.scala:27-29,41-51,94-102`（inferred） | 本层；持续多轮分配/回填 | 6 项窗口与 96 位位图的多次回绕、非 2 幂槽位编号；无陈旧/重复槽位 | 上层多轮生命周期复用 | 未执行 |
| BMF-CONTRACT 独立要求来源未确认 | `BitMapFreeList/design__freelist.md` 等旧基线文档 vs 当前 RTL（open） | 未确认；影响全部 correctness 结论 | 目前无法以独立 oracle 确认上述行为是否为目标要求 | 用户/设计负责人 | 未确认，待确认 |

观察精度限制：`allocateWindow_*`、`headPtr_value`、`tailPtr_value`、`windowCount`、`reservedMask` 未导出，只能经有效输出与后续拍行为间接观察；`FreeList.scala` 中的 `XSError` 断言（第 116-122 行）在导出的 `BitMapFreeList.sv` 中检索不到 `XSError/assert/$error/$fatal`（0 匹配），因此非法输入不会由 RTL 断言捕获，合法输入域必须由验证侧激励与模型保证。`canAllocate_r=0` 对应的 `allocateSlot_r` 不可作为正确性依据。

### 3.3 需求边界、生产者/消费者与不适用项（requirements-boundary）

以下边界均来自 RTL 与上游调用者推断（inferred），无独立 confirmed 合同。

| 边界项 | 结论 | 依据 |
|---|---|---|
| 事务单位与身份 | 槽位编号 0..95（7 位整数）；一次分配确认消耗当前窗口前缀 `allocateCount` 项；`freeBitmap` 按位表达调用者空闲所有权（1=空闲可回填） | `FreeList.scala:24-36`；`BitMapFreeList.sv:46-56` |
| 生产者（调用者） | `LoadQueueRAR` 实例化 `BitMapFreeList(size=LoadQueueRARSize, allocWidth=LoadPipelineWidth)`；`freeBitmap := ~allocated.asUInt`；`allocateCount := PopCount(acceptedVec)`；每 lane `offset := PopCount(needEnqueue.take(w))`，仅 `canAllocate(offset)` 为真时置 `acceptedVec(w)` 并取 `allocateSlot(offset)` | `LoadQueueRAR.scala:117-121,143-166` |
| 稀疏 lane 到压紧 offset | 上游把稀疏 `needEnqueue` 压紧为 0..2 的 `offset` 后索引 `canAllocate/allocateSlot`；DUT 只接收压紧后的 `allocateCount` 与候选前缀，不承担稀疏 lane 语义 | `LoadQueueRAR.scala:151-159` |
| 消费者 | 调用者以返回槽位写 `allocated(enqIndex)`、`uop`、`paddr`；DUT 不写调用者状态 | `LoadQueueRAR.scala:158-180` |
| 复位 | 高有效异步复位；复位期调用者不发起有效分配/释放；复位后窗口初值即满 6 项，无额外预分配初始化拍（旧文档的初始化窗口说法针对旧实现） | `BitMapFreeList.sv:2541-2553`；`FreeList.scala:40-49` |
| 背压/握手/取消/flush/redirect/异常优先级 | 不适用：DUT 无 valid/ready 握手、无 flush/redirect、无异常端口；`allocateCount` 是调用者已确认数，`canAllocate` 是候选有效标志而非 DUT 反压；这些语义由上层/调用者承接，不计入本 DUT 义务 | `FreeList.scala:31-36`；`BitMapFreeList.sv:46-56` |
| 同拍顺序与时间保证 | 候选输出由拍初寄存器状态组合产生；输入 `freeBitmap`/`allocateCount` 在上升沿采样；回填空间只看拍初 `windowCount`，同拍 `allocateCount` 不提前释放空间；输入 `freeBitmap` 中的空闲位在采样沿写入窗口，下一拍作为 offer 可见（无额外位图流水级） | `FreeList.scala:59-62,86-102`；`BitMapFreeList.sv:2591-2601` |
| 上层承接 | 多拍释放/分配的父块集成、`LoadQueueRAR` 的 `allocated/released` 维护、四变体与父块验收不在本 DUT 范围 | `LoadQueueRAR.scala:117-180`；`BitMapFreeList/verification__README.md` |

### 3.4 观察点精度与未证明义务（observation-precision）

字段三向核对结论：导出端口 `io_allocateSlot_0..2`（7 位）与 `io_canAllocate_0..2`（1 位）在语义宽度上与 96 槽位/3 lane 的消费者需求一致，未见端口位宽裁剪；内部状态与源码断言未导出，按下表逐项处置。

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-WINDOW | `allocateWindow_0..5` 预分配窗口内容 | 6×7 位 | 仅经 `io_allocateSlot_0..2` 每拍看到窗口头部 3 项 | 按序取用候选槽位 | 留下（间接可观察；隐藏项 3..5 只能经多拍轮转观察） | 多拍分配/回填序列与独立账本逐身份一致，覆盖窗口轮转 | 本 DUT 动态检查 | 无法单拍直接确认隐藏窗口项 |
| OBS-PTR | `headPtr_value`/`tailPtr_value`（Scala CircularQueuePtr 含 flag；生成 SV 仅保留 3 位 value，`BitMapFreeList.sv:65-66` 无 flag 寄存器） | 3 位 value + flag | 无导出端口 | 维护环形窗口顺序与计数一致 | 留下（间接） | 多轮回绕与独立窗口 FIFO 模型一致 | 本 DUT 动态检查 | 指针/计数不一致只能由可见输出序列间接暴露 |
| OBS-COUNT | `windowCount` | 3 位（0..6） | 仅经 `io_canAllocate_0..2` 的阈值 `>0/>1/>2` 间接观察 | 判断前缀可用数与回填空间 | 留下（间接；3..6 在 `canAllocate` 上不可区分） | 结合后续分配/回填拍与独立模型比较容量 | 本 DUT 动态检查 | 不能仅凭 `canAllocate` 单拍断定精确窗口占用 |
| OBS-RESERVED | `reservedMask` 保留位图 | 96 位 | 无导出端口 | 防止已缓存槽位被重复回填 | 留下（间接；经回填去重与再分配序列观察） | 多轮释放/回填/再分配不重复且不漏槽位 | 本 DUT 动态检查 | 重复保留只能在后续输出或独立账本暴露 |
| OBS-ASSERT | `XSError` 断言（连续性、超分配、计数、指针、保留位图、重复缓存） | `FreeList.scala:116-122` 共 7 条 | 生成 `BitMapFreeList.sv` 中无 `assert/$error/$fatal/XSError`（检索 0 匹配） | 设计者希望捕获的非法状态 | 留下（未保留）；不以源码断言当动态检查 | 验证侧在激励/checker 中强制合法域并记录静态复核 | 验证侧 + 上层 | 非法输入不会由 RTL 报错，非法激励可能产生伪结论 |
| OBS-SLOT-INVALID | `io_allocateSlot_r`（`canAllocate_r=0` 时） | 7 位候选值仍由窗口头部组合产生 | 导出端口可见但为 don't-care | 调用者只在 `canAllocate[r]=1` 时消费 | 关闭比较义务（有独立依据：`LoadQueueRAR.scala:153-154` 仅在 `canAllocate` 为真时取用） | 仅比较有效前缀；无效 offer 不进入比较 | 本 DUT checker | 无效 offer 不能作为正确性证据 |
| OBS-FREEBITMAP | `io_freeBitmap` 输入合法性（缓存项保持 1、已分配项为 0、不重复释放） | 96 位输入 | 输入端口可见，但 DUT 输出不能证明其合法 | 合法激励域前提 | 留下（验证侧约束）；非法域不验证 | 激励生成与独立账本保证合法域；非法域单列 out-of-domain | 验证侧 + 上层调用者 | 非法 `freeBitmap` 会破坏保留位图前提，相关结果不计入合法验证 |
| OBS-COUNTIN | `io_allocateCount` 输入合法性（0..3 且不超过连续前缀） | 2 位输入 | 输入端口可见；生成 SV 无断言 | 合法激励域前提 | 留下（验证侧约束） | 激励仅发合法确认数；越界计数不验证 | 验证侧 + 上层调用者 | 超前缀确认会导致 `windowCount` 下溢/行为未定义 |

## 4. 合法输入域与时序约定（候选，inferred）

- 分配域：每拍 `io_allocateCount` 取 0..3，且必须是 `canAllocate` 连续前缀长度以内的确认数（等价于不超过 `windowCount` 与 3）。来自 `FreeList.scala:116-117` 的 `XSError` 与 `LoadQueueRAR.scala:151-159` 的用法：调用者以 `PopCount(needEnqueue.take(w))` 作为候选 offset，并仅在 `canAllocate(offset)` 为真时置位 `acceptedVec`。
- `freeBitmap` 域：调用者当前空闲所有权位图；已缓存在 DUT 窗口内的槽位（`reservedMask` 位）必须仍为 1（`FreeList.scala:120`），已分配槽位为 0。释放表现为对应位由 0 变 1；不得重复释放或释放未持有槽位（由调用者/激励保证）。
- 复位域：`reset` 有效期间不发起有效分配/释放；复位释放后本 RTL 初值已给出 6 项窗口，无需额外预分配初始化窗口（旧文档“释放 reset 后留出预分配流水初始化窗口”的描述针对旧实现，不适用于当前 RTL，列为差异证据）。
- 采样相位：`allocateSlot`/`canAllocate` 由当前寄存器状态组合产生，输入 `freeBitmap`/`allocateCount` 在上升沿被采样并更新状态；应在采样输入后在上升沿后（或下一拍稳态）读取更新后的输出，用拍前输入与独立账本演进模型。回填容量使用拍初 `windowCount`（`FreeList.scala:86-93`），不把同拍 `allocateCount` 计入可用空间；新进入 `freeBitmap` 的槽位在写入沿后的下一拍才作为有效 offer 出现。
- 单位/身份：槽位编号 0..95 为 7 位整数；`allocateWindow` 存的是槽位编号（身份），不是 `reservedMask` 的位号去重结果；独立参考账本应以槽位编号集合、窗口 FIFO 顺序与保留集合建模，不读取 DUT 内部信号求解。

## 5. 主要风险与处置

| 风险 | 说明 | 影响 | 当前处置 |
|---|---|---|---|
| 文档与 RTL 版本冲突 | 旧基线文档描述回收通道/四变体/额外端口，与当前单 top 位图窗口 RTL 不同 | 关键 expected 无独立 confirmed 依据，硬件 PASS 不可宣称 | 保留两侧证据；要求标注 inferred/open；请用户确认 BMF-CONTRACT |
| 回填与同拍分配时序边界 | 回填需求只看拍初 `windowCount`，忽视 `allocateCount`；新释放位下一拍才可见 | 容易错误期待同拍空闲复用，造成伪 FAIL/伪 PASS | 模型以拍初状态计算回填，区分 released 可见拍与 offer 拍 |
| 非 2 幂边界 | 窗口 6 项、槽位 96 个，指针回绕和前缀计数不能按 2 幂截断 | 回绕/边界槽位丢失或重复 | 预留多轮环绕与高低编号边界场景 |
| 合法域与断言缺失 | 导出 SV 无 XSError 断言，非法 `allocateCount`/`freeBitmap` 不被捕获 | 非法激励可能制造假结论 | 激励生成与 checker 强制合法输入域；非法域单列为不适用/未验证 |
| 无效 offer 比较 | `canAllocate_r=0` 时 `allocateSlot_r` 为 don't-care | 误比较 don't-care 造成伪失败 | 仅在有效前缀上比较输出 |
| 内部状态/断言不可观察 | 内部指针、reservedMask、XSError 无导出 | 只能间接验证不变量 | 规格中显式保留为未证明/上层或源码静态复核责任 |
| 范围仅单 DUT | 本次只有 `BitMapFreeList`（96/3）真实 RTL | 不能替代旧文档 4 变体与 `LoadQueueRAR` 父块验收 | 退出范围限定本 DUT；父块/其他变体列为出域 |

## 6. 覆盖目标与退出约定

- 覆盖目标：后续阶段对 `BitMapFreeList` 建立真实 Toffee 环境、独立账本模型、checker 与覆盖组，覆盖 §3.2 各 inferred 行为族的边界（复位初始与活动期复位、单/满带宽分配、`windowCount` 0/1/2/≥3、`freeBitmap` 单/多/低编号优先/高低端槽位、窗口有空位与满时释放、分配与回填同拍、指针与位图多轮回绕），并采集 `BitMapFreeList.sv` 的原生 line/branch/toggle 覆盖。目标按运行配方默认门槛执行，不得通过删 bin、降低 goal、扩大排除范围取得绿色；未覆盖零点逐项审阅并区分 gap/justified/optional。
- 交付定位（明确区分）：用户指令为 “Build the Toffee unit test environment for DUT BitMapFreeList, run simulation, and verify functional correctness and coverage. Report verified outcomes and limitations.”，本次按**允许披露未完成范围的报告交付**执行——必须如实报告已执行场景/回执、通过/失败、覆盖与未测范围。由于独立规格缺失（BMF-CONTRACT 仍 open）且所有要求仅 inferred，不能把本 DUT 宣称为硬件 PASS；若要求以“硬件通过”为退出标准，需用户/负责人先提供并确认对应基线的独立规格，再据其重核 oracle 与验收结论。登记残余不等于豁免，必验缺口未解决时保持 INCOMPLETE/披露。
- 后续阶段承接：DUT 功能理解、功能规格分析（behavior_groups/checkpoints/basis 完善）、规格细化（类别 × 结果域矩阵与场景处置）、静态 Bug 分析、环境/模型/checker/coverage/tests 实现与运行复核均按工作流后续阶段完成。本阶段不编写全量用例，不声称任何动态验证结果。

```yaml
kind: design
dut: BitMapFreeList
behavior_groups:
  - id: G-RESET
    behavior: 复位将 6 项预分配窗口恢复为 [0..5] 初值，不保留旧分配或旧回填状态
    source: BitMapFreeList/FreeList.scala#L40-L49; BitMapFreeList/BitMapFreeList.sv#L2541-L2553
    responsibility: 本层 BitMapFreeList；复位期间调用者不发起有效分配/释放
    requirements: [BMF-RESET]
  - id: G-ALLOC
    behavior: 确认 allocateCount 个连续前缀候选槽位并按窗口顺序交付，不重复
    source: BitMapFreeList/FreeList.scala#L50-L57; BitMapFreeList/FreeList.scala#L100-L106
    responsibility: 本层 BitMapFreeList；合法前提为不超过 canAllocate 连续前缀
    requirements: [BMF-ALLOC]
  - id: G-CAPACITY
    behavior: canAllocate[0..2] 反映窗口可用数并保证连续前缀有效；容量不超过 6
    source: BitMapFreeList/FreeList.scala#L53-L57; BitMapFreeList/BitMapFreeList.sv#L2649-L2651
    responsibility: 本层 BitMapFreeList；调用者只在有效 offer 上消费
    requirements: [BMF-CAPACITY]
  - id: G-REFILL
    behavior: 每拍从 freeBitmap 与未保留位中按编号升序回填最多 3 个槽位，新释放位下一拍可见且不重复保留
    source: BitMapFreeList/FreeList.scala#L62-L99; BitMapFreeList/FreeList.scala#L107-L110
    responsibility: 本层 BitMapFreeList；freeBitmap 反映调用者当前空闲所有权
    requirements: [BMF-REFILL]
  - id: G-OVERLAP
    behavior: 同拍分配与回填分别推进 head/tail/windowCount 并按净差更新保留位图
    source: BitMapFreeList/FreeList.scala#L86-L110; BitMapFreeList/BitMapFreeList.sv#L2591-L2601
    responsibility: 本层 BitMapFreeList；回填空间按拍初 windowCount 判定
    requirements: [BMF-OVERLAP]
  - id: G-WRAP
    behavior: 6 项环形窗口与 96 位位图在多次回绕和非 2 幂边界上保持槽位身份、顺序与不重复
    source: BitMapFreeList/FreeList.scala#L27-L29; BitMapFreeList/FreeList.scala#L41-L51; BitMapFreeList/FreeList.scala#L94-L102
    responsibility: 本层 BitMapFreeList；多轮分配/释放复用生命周期
    requirements: [BMF-WRAP]
  - id: G-CONTRACT
    behavior: 当前 DUT 的独立要求来源尚未确认，旧基线文档与当前 RTL 接口/语义冲突
    source: pending-owner-confirmation
    responsibility: 需用户/设计负责人确认目标语义或提供对应独立规格
    requirements: [BMF-CONTRACT]
requirements:
  - id: BMF-RESET
    statement: 高有效异步复位后预分配窗口按 [0,1,2,3,4,5] 初始化，headPtr value=0、tailPtr value=0（flag=1，尾指针领先窗口 6 项），windowCount=6，reservedMask 为低 6 位，旧窗口与回填状态不保留
    precondition: reset 有效；有效分配/释放不发生于复位期
    observation: 复位释放后稳态拍的有效 canAllocate[0..2]（应全 1）与 allocateSlot[0..2]（应依次为 0,1,2）
    timing: 高有效异步复位立即更新寄存器；释放后输出由寄存器组合产生
    source: BitMapFreeList/FreeList.scala#L40-L49; BitMapFreeList/BitMapFreeList.sv#L2541-L2553
    basis: inferred
    next_action: 取得独立规格确认后升级依据；当前仅作 RTL 推断候选
  - id: BMF-ALLOC
    statement: 在 allocateCount 不超过连续有效前缀时，allocateSlot[0..allocateCount-1] 按顺序返回被消耗槽位且不重复
    precondition: allocateCount 属于 0..3 且不超过 canAllocate 连续前缀；freeBitmap 合法
    observation: 拍离开前有效前缀（canAllocate[r]=1）上的 allocateSlot 与独立所有权账本；canAllocate[r]=0 的 allocateSlot 为 don't-care 不比较
    timing: 上升沿按拍前输入更新 headPtr/windowCount
    source: BitMapFreeList/FreeList.scala#L50-L57; BitMapFreeList/FreeList.scala#L100-L106
    basis: inferred
    next_action: 后续阶段用独立槽位账本场景核验，并等待独立规格确认
  - id: BMF-CAPACITY
    statement: canAllocate[r] 等价于 windowCount > r（r=0..2），构成连续前缀，windowCount 不超过 6
    precondition: 合法输入域；复位后任何周期
    observation: 每拍 canAllocate[0..2] 与独立模型窗口可用数；单拍仅能区分 0/1/2/≥3，精确占用需结合后续分配/回填拍
    timing: 输出与当前寄存器组合一致，不依赖同拍输入
    source: BitMapFreeList/FreeList.scala#L53-L57; BitMapFreeList/BitMapFreeList.sv#L2649-L2651
    basis: inferred
    next_action: 后续阶段覆盖 0/1/2/≥3 边界并与独立模型比较
  - id: BMF-REFILL
    statement: 每拍按当前拍 freeBitmap & ~reservedMask 中未被保留的最多 3 个最低编号槽位回填窗口尾部，回填资格只看拍初 windowCount；输入中的空闲位在采样沿写入，下一拍作为 offer 可见；保留集去重
    precondition: freeBitmap 反映调用者空闲所有权且被缓存槽位保持 1；windowCount 允许空间
    observation: 多拍后重新分配到的槽位身份与顺序；与独立 slot 账本/窗口 FIFO 比较
    timing: 回填资格按拍初 windowCount 判定；新位下一拍可见
    source: BitMapFreeList/FreeList.scala#L62-L99; BitMapFreeList/FreeList.scala#L107-L110
    basis: inferred
    next_action: 后续阶段构造释放/回填/再分配闭环场景并等待独立规格确认
  - id: BMF-OVERLAP
    statement: 同拍分配与回填时 head 增 allocateCount、tail 增 refillCount、windowCount 增量为 refillCount-allocateCount，保留位图按 (reserved & ~allocated) | refill 更新
    precondition: 合法分配输入与可用 freeBitmap；回填空间按拍初 windowCount
    observation: 同拍前后有效输出、后续槽位顺序与独立模型容量
    timing: 同拍输入在上升沿共同更新状态；不将同拍 allocateCount 计入回填空间
    source: BitMapFreeList/FreeList.scala#L86-L110; BitMapFreeList/BitMapFreeList.sv#L2591-L2601
    basis: inferred
    next_action: 后续阶段设计成对重叠场景并等待独立规格确认
  - id: BMF-WRAP
    statement: 6 项窗口与 96 位位图在指针回绕、多轮全池复用及非 2 幂边界上保持槽位身份、顺序和不重复
    precondition: 合法输入域；多轮分配/释放
    observation: 完整分配序列、回填顺序与独立生命周期账本
    timing: 按拍更新，跨多轮保持
    source: BitMapFreeList/FreeList.scala#L27-L29; BitMapFreeList/FreeList.scala#L41-L51; BitMapFreeList/FreeList.scala#L94-L102
    basis: inferred
    next_action: 后续阶段覆盖多轮回绕与槽位 0/95 边界并等待独立规格确认
  - id: BMF-CONTRACT
    statement: 当前 RTL 的独立要求来源未确认：旧基线文档描述 4 个 FreeList 变体与回收通道/额外端口，与当前单 top BitMapFreeList 位图窗口 RTL 冲突
    precondition: 任何正确性结论或硬件验收声明
    observation: 文档与 RTL 两侧证据（design__freelist.md、verification__README.md 对比 FreeList.scala、BitMapFreeList.sv）
    timing: 不适用
    source: pending-owner-confirmation
    basis: open
    next_action: 请用户/设计负责人确认当前 BitMapFreeList RTL 为目标要求或提供对应基线的独立规格文档后重核 oracle
checkpoints:
  - id: C-RESET
    requirement: BMF-RESET
    stimulus: 施加高有效异步复位并在复位期间保持合法空闲输入（不发起有效分配/释放），复位释放后保持 freeBitmap 合法
    observation: 复位释放后首个及后续有效稳态拍的 canAllocate[0..2]（全 1）与 allocateSlot[0..2]（依次 0,1,2）；有效相位为上升沿后寄存器组合输出稳态
    comparison: 与独立初始窗口模型 [0..5] 及保留集低 6 位比较，并核对无旧槽位残留；完成义务：复位释放后至少一拍完整比较有效前缀输出
  - id: C-ALLOC
    requirement: BMF-ALLOC
    stimulus: 合法前缀确认 allocateCount=0、1、2、3（上游压紧 offset 语义见 §3.3，DUT 只接收压紧后的 allocateCount）
    observation: 拍前输入与有效前缀（canAllocate[r]=1）上的 allocateSlot、后续 canAllocate；canAllocate[r]=0 的 allocateSlot 为 don't-care 不比较；有效相位为拍前输入对应的当前输出与上升沿后的后续拍
    comparison: 与独立槽位所有权账本逐身份比较，检查不重复且顺序一致；完成义务：每个已确认槽位在独立账本中恰好结清一次
  - id: C-CAPACITY
    requirement: BMF-CAPACITY
    stimulus: 构造窗口可用数为 0、1、2 和 ≥3 的合法状态（覆盖 6 项满窗与回填边界）
    observation: 每拍 canAllocate[0..2]（输出与当前寄存器组合一致，不依赖同拍输入）
    comparison: 与独立模型窗口可用数比较，确认连续前缀且不超过容量；3..6 的精确占用用后续分配/回填行为核对；完成义务：四种可区分边界均被实际观察比较
  - id: C-REFILL
    requirement: BMF-REFILL
    stimulus: 合法释放不同编号槽位（单/多/低编号/高低端），覆盖窗口满与有空位，freeBitmap 保持已缓存槽位为 1
    observation: 后续拍的有效 offer 与多拍再分配序列，覆盖窗口满/有空位与下一拍可见时序；有效相位为输入写入沿后的下一拍
    comparison: 与独立回填账本比较编号升序、最多 3 个/拍、去重与下一拍可见时序；完成义务：每个释放槽位按预期回填或被保留集去重
  - id: C-OVERLAP
    requirement: BMF-OVERLAP
    stimulus: 同拍同时确认合法分配并改变 freeBitmap（释放），覆盖拍初窗口有余量与满两种情形
    observation: 同拍输入、拍后有效输出与后续容量（有效前缀 allocateSlot 与 canAllocate）
    comparison: 与独立模型净更新比较 head/tail/windowCount 行为等价结果，确认回填空间按拍初 windowCount 判定且不早用同拍新回收位；完成义务：同拍净增量与后续槽位顺序均一致
  - id: C-WRAP
    requirement: BMF-WRAP
    stimulus: 多轮耗尽并释放整个池，覆盖 6 项环形窗口指针回绕与槽位 0/95 等非 2 幂边界
    observation: 完整分配与再分配序列及有效 offer
    comparison: 与独立生命周期账本逐身份、逐顺序比较，检查丢失/重复/陈旧槽位；完成义务：多轮回绕后全池槽位生命周期账本结清
  - id: C-CONTRACT
    requirement: BMF-CONTRACT
    stimulus: 取得用户/负责人独立规格确认后按对应条款定义激励
    observation: 待确认（当前无独立 oracle，不计入 checked）
    comparison: 待确认前不得算作已完成检查，当前不计入通过范围；完成义务：独立规格确认后重核 oracle 与全部检查点
```
