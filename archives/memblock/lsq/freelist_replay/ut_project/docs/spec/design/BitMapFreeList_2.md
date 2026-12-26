
# BitMapFreeList_2 设计规格

## 范围与来源

本 DUT 为单 DUT 验证对象 `BitMapFreeList_2`（顶层 SystemVerilog 模块名 `BitMapFreeList_2`，位于 `BitMapFreeList_2/BitMapFreeList_2.sv`）。本次工作流仅选择该单 DUT 的 Toffee UT 环境构建、仿真执行与覆盖/结果复核；不包含 LoadQueueReplay 父块、其他 FreeList 变体或整个 LSQ 验收。

真实输入关系：

- `BitMapFreeList_2/BitMapFreeList_2.sv` 是由 CIRCT/firtool-1.162.0-param 生成的独立 SystemVerilog 实现，是本次唯一被 Verilator 编译的 RTL 文件。
- `BitMapFreeList_2/filelist.f` 只有一行 `BitMapFreeList_2.sv`，没有附加 RTL 依赖。
- `BitMapFreeList_2/FreeList.scala` 定义 Chisel 类 `BitMapFreeList(size: Int, allocWidth: Int)`（第 24-123 行）；它是 SV 的生成来源和设计参考，不是 Verilator 编译输入。
- `BitMapFreeList_2/LoadQueueReplay.scala` 第 343-346 行实例化 `new BitMapFreeList(size = LoadQueueReplaySize, allocWidth = LoadPipelineWidth)`；第 347 行连接 `freeBitmap = ~allocated.asUInt`；第 413-418 行由 `PopCount(newAlloc)` 产生 `allocateCount`、按 `PopCount(newAlloc.take(port))` 的 rank 读取 `allocateSlot(rank)` 作为 `io.allocIndex(port)`；第 419-420 行在分配同拍把 `allocated(index) := true`；第 428 行断言引用 `freeList.io.canAllocate(rank)` 并检查 `allocated(index)`。该文件是父层使用关系与合法输入域的上游依据，不是本 DUT 编译输入。
- `BitMapFreeList_2/verification__plan.md`、`design__freelist.md`、`verification__README.md`、`design__README.md` 是随输入提供的参考文档，已逐份阅读；`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`（`ut_documents=null`），这些文件没有被登记为启动时捕获的独立 `documents` 输入。因此按 `guide_doc/ut_contracts.md`，它们不能作为 `confirmed` 来源；本轮所有来自这些文档的要求只能是 `inferred` 或 `open` 候选。

版本与缺口：`design__freelist.md` 标注基线 `893e1580b`；`verification__plan.md` 描述 `public-a0c2a26cb`；`design__README.md` 当前身份核对标注 `public-e716c7658`（完整 commit `e716c765824900ff78816b92ac827fd4aa2cab35`）；`verification__README.md` 工作索引标注 `public-9b0eeb0a5`。这些基线字符串不一致，不能假定文档、随附 Scala 源码与本次生成的 `BitMapFreeList_2.sv` 为同一版本或同一构建配置。

关键资料冲突（保留各方证据，不按 RTL 擅改文档要求）：

| 项目 | `design__freelist.md` 描述 | 随附 `FreeList.scala` | 本次实际 `BitMapFreeList_2.sv` / 父层使用 |
|---|---|---|---|
| freelist_replay / FreeList_2 槽位数 | 120 | `size` 参数化；配合本次 SV 推断为 36（`indexWidth=log2Ceil(size)=6`） | 36（`io_freeBitmap[35:0]`、`reservedMask[35:0]`、6 位槽位索引；第 49、65 行） |
| 导出状态 | `empty`；没有 `canAllocate` | 输出 `Vec(allocWidth, Bool()) canAllocate`（第 35、56 行）；无 `empty`、无 `validCount` | 无 `empty`、无 `canAllocate`、无 `validCount`，仅有 `io_allocateSlot_0..2`（第 46-54 行） |
| 可分配前缀输出 | 预分配变体不公开可用前缀，激励用独立模型限制 | 有 `io.canAllocate(rank) := windowCount > rank.U` | SV 无 `canAllocate` 端口；`LoadQueueReplay.scala:428` 仍引用 `freeList.io.canAllocate(rank)`，父层源码与该 SV 接口不一致 |
| 归还机制 | 同一回收通道（slot modulo 4）积压、下一拍选择、再下一拍返回可分配池 | `refillBitmap = io.freeBitmap & ~reservedMask`（第 62 行），按最低编号前缀选择（63-84 行），上升沿写入窗口、下一拍可见（86-110 行）；无 modulo-4 通道 | 与 `FreeList.scala` 一致：`freeBitmap & ~reservedMask` 按最低槽位编号前缀补充；状态在上升沿写入，下一拍输出可见；无通道/通知寄存器（第 93-129、623-627、804-981 行） |
| 断言 | 文档要求独立检查 | `XSError` 6 条（第 116-122 行） | 生成的 SV 中无任何 assert/printf；源码断言没有保留到本次编译产物 |

结论：通用所有权、分配前缀、预分配窗口、容量约束与复位语义可以从参考文档和随附源码中提取为候选要求，但因文档未登记为独立输入且与 RTL/源码存在冲突，保持 `inferred`/`open`；归还通道、回收顺序和接口参数差异保持 `open`，等待操作者/负责人确认适用版本或提供与本次 `BitMapFreeList_2.sv` 匹配且已登记的独立规格。不得为了通过 Check 把这些条目标为 `confirmed`。

## 本次 DUT 与工程入口

| 内容 | 值 |
|---|---|
| DUT | `BitMapFreeList_2` |
| 工程目录 | `ut_project` |
| 工程注册 | `ut_project/workspace.json`（DUT key `BitMapFreeList_2`，testbench `bitmapfreelist_2`；已核对） |
| 设计规格 | `ut_project/docs/spec/design/BitMapFreeList_2.md` |
| 验证规格 | `ut_project/docs/spec/verification/BitMapFreeList_2.md` |
| 环境入口 | `ut_project/env/__init__.py`（已登记路径；当前文件尚不存在，后续阶段补齐） |
| 测试入口 | `ut_project/tests`（已登记路径；后续阶段补齐） |
| 根 fixture | `ut_project/conftest.py`（后续阶段建立） |
| 输入盘点 | `ut_project/results/input_inventory.json`（已核对，与 `inspect` 一致，未覆盖；`documents={}`，`document_mode=derive`） |
| 构建来源 | `BitMapFreeList_2/BitMapFreeList_2.sv`，top `BitMapFreeList_2` |
| 构建配方 | `runtime_options.ut_native_build_recipe` 与 `ut_dut_package` 均为 `null`；后续由 BuildToffeeDUT 显式传参构建 |
| 输入指纹 | 已登记 `FreeList.scala`（419da205...）、`LoadQueueReplay.scala`（4991d110...）、`BitMapFreeList_2.sv`（5ea19bc5...）的 SHA-256；任一输入变化需重新盘点与复验 |

## 参数、接口与时钟复位（对照实际 SV）

`BitMapFreeList_2.sv` 模块头（第 46-54 行）实际公开端口，均由 SV 端口声明与驱动/赋值位置核对：

| 端口 | 方向 | 宽度 | SV 依据 | 语义、合法值域与责任边界 |
|---|---|---:|---|---|
| `clock` | input | 1 | 第 47 行；状态更新见第 804 行 | 单时钟，全部寄存器在上升沿更新；无门控、无握手时钟输出 |
| `reset` | input | 1 | 第 48、804-816、1008-1018 行 | 异步复位、高有效（`always @(posedge clock or posedge reset)`）；复位期间状态保持初值；复位释放后第一个时钟周期按初始窗口工作 |
| `io_freeBitmap` | input | 36 | 第 49、93 行 | 调用者空闲位图：1 表示调用者未持有（空闲/可补充），0 表示调用者已持有/已分配；合法输入需保持本层已保留槽位对应位为 1（`reservedMask & ~io_freeBitmap == 0`） |
| `io_allocateCount` | input | 2 | 第 50 行；用于第 863、866-868 行 | 本拍确认消耗的前缀槽位数，合法值 0-3；该 DUT 没有 ready/valid 握手或拒绝机制，输入即已确认消费；合法前提是不超过独立模型的当前有效前缀长度 windowCount |
| `io_allocateSlot_0` | output | 6 | 第 51、81-84、1025 行 | 当前窗口 rank 0 候选槽位；只有 rank < windowCount 时有效，其余为 don't-care |
| `io_allocateSlot_1` | output | 6 | 第 52、85-88、1026 行 | 当前窗口 rank 1 候选槽位；只有 rank < windowCount 时有效 |
| `io_allocateSlot_2` | output | 6 | 第 53、89-92、1027 行 | 当前窗口 rank 2 候选槽位；只有 rank < windowCount 时有效 |

时钟/复位与输出时序：

- 状态寄存器为 `allocateWindow_0..5`、`headPtr_value`、`tailPtr_value`、`windowCount`、`reservedMask`（第 56-65 行）；全部仅在 `clock` 上升沿或 `reset` 有效沿更新。
- `reset` 为异步高有效（第 804 与 1008 行同时存在异步块与初始化块）；置位时 `allocateWindow_0..5 = 0..5`、`headPtr_value = 0`、`tailPtr_value = 0`、`windowCount = 6`、`reservedMask = 36'h3F`（第 806-815 行）。复位撤销后初态保持到下一个上升沿。
- 输出 `io_allocateSlot_r` 直接由寄存器状态组合选择（第 66-92、1025-1027 行），没有额外输出寄存器；当拍 `io_allocateCount` 与 `io_freeBitmap` 只通过上升沿影响后续输出，不改变当拍输出。
- 本 DUT 没有 ready/valid 握手、背压、时钟使能、释放通道或状态输出端口；释放通过 `io_freeBitmap` 位从 0 变 1 表达，不得为 DUT 虚构这些义务或端口。

由 SV 结构推断的编译参数：`size=36`（`freeBitmap`/`reservedMask` 均 36 位，槽位 0..35，`log2Ceil(36)=6` 位索引）、`allocWidth=3`（3 个 `allocateSlot` 输出、2 位 `allocateCount`）、`windowSize=2*allocWidth=6`（`allocateWindow_0..5`）、`countWidth=2`；`windowCount` 3 位（可表示 0..7，合法不变量应 ≤6），`headPtr/tailPtr` 3 位并显式按模 6 回绕（第 797-800、854-861 行）。`LoadQueueReplay.scala:344` 传入的 `LoadQueueReplaySize` 在参考文档中称 120，而本次 SV 为 36 槽，属 `FL-PARAM-IF` 的配置/版本冲突；测试只能按实际 SV 的 36 槽验证，不能把 36 槽结果宣称为已验证 120 槽配置。

## 观察点精度与未证明义务

按 `observation-precision` 方法，对规格语义、源码读写者和实际导出端口做三向核对；未证明项保持未证明，不以端口现状替代需求：

| id | 字段/行为 | 内部语义宽度/来源 | 实际观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-ALLOCSLOT | 候选槽位 rank 0..2 | `FreeList.scala:24-29,50-56`：indexWidth=6、3 个候选 | `io_allocateSlot_0..2`，各 6 位，存在 | `LoadQueueReplay.scala:416-418` 用 rank 取 `allocateSlot(rank)` 作为 index，并要求 index < 36（第 430 行） | 可观察；仅 rank < windowCount 的有效前缀参与比较 | 在独立模型判定的合法 rank 上逐项比较 | 本层 DUT + 独立模型 | 无效 rank 输出为 don't-care，不计为已测容量或正确性 |
| OBS-CANALLOC | 可分配前缀有效位 | `FreeList.scala:35,56` 声明并输出 `canAllocate[3]`；`LoadQueueReplay.scala:428` 用 `freeList.io.canAllocate(rank)` 做断言 | SV 无该端口（第 46-54 行） | 父层需要知道每个 rank 在当拍是否有效，以验证分配合法 | 消费者需要但生成端口缺失，且与随附源码不一致；未证明 | 负责人确认 `canAllocate` 是否被裁剪、替代合法判定方式或提供含该端口的匹配 SV/构建 | 操作者/负责人配置；父块 LoadQueueReplay | 不能把 `canAllocate` 当作已测输出；容量合法性只能由独立模型 windowCount 和合法输入域间接约束 |
| OBS-EMPTY | 池空标志 | `design__freelist.md` 表称 replay 变体有 `empty`；随附 `FreeList.scala` 与 SV 均无 `empty` | 无 | 文档声称存在；父层具体使用点待核 | 来源与实现冲突，保持 `open` | 负责人确认适用版本是否要求 `empty` 及其语义 | 操作者/负责人 | 无法直接观察池空；不得按现有端口改小 FL-CAPACITY/FL-RETURN 要求 |
| OBS-VALIDCOUNT | 占用计数 | `design__freelist.md` 只给非预分配变体列出 `validCount`；`FreeList.scala`/SV 均无 | 无 | 参考文档表下 replay 变体不声明该输出 | 不适用依据未随版本确认而关闭，保持 gap/open | 确认受验版本；若要求则补导出与观察 | 操作者/负责人 | 不能声称已测占用/剩余容量状态 |
| OBS-STATE | `allocateWindow_0..5`、`headPtr_value`、`tailPtr_value`、`windowCount`、`reservedMask` | SV 第 56-65 行内部寄存器；`FreeList.scala:40-49` | 无直接导出；仅经 `allocateSlot` 间接可见 | 独立参考模型需维护自己的等价账本，不得读取 DUT 内部寄存器 | 不可直接观察；内部不变量只能间接验证 | 独立账本维护窗口、所有权与保留集合，按合法输入逐拍比较有效输出 | 验证侧独立模型/checker | 不能以内部信号读取作为 oracle；不能声称已由运行时断言检查内部不变量 |
| OBS-ASSERT | 6 条 `XSError` 不变量 | `FreeList.scala:116-122`：候选有效掩码连续、`allocateCount <= PopCount(candidateValid)`、`windowCount <= windowSize`、`distanceBetween(tailPtr,headPtr)==windowCount`、`reservedMask & ~freeBitmap==0`、`cachedMask==reservedMask`、`PopCount(cachedMask)==windowCount` | SV 中无任何 assert/printf | 源码期望在非法状态时暴露错误 | 生成产物未保留断言，未证明 | checker 在测试平台独立实现对应不变量、所有权与守恒检查；如需 DUT 断言证据须提供保留断言的匹配构建 | 验证侧 checker；操作者/负责人确认构建选项 | 不能用源码断言当作运行时证据；不把未触发断言当作正确性证明 |
| OBS-HANDSHAKE | 消费握手/背压 | SV 只有 `io_allocateCount` 输入，没有 ready/valid | 无 | DUT 无此接口；父层直接提交已确认消费的前缀数 | 不适用（DUT 无握手接口），不得虚构 | 无需关闭；接口变化时重新盘点 | 父层 LoadQueueReplay | `allocateCount` 是已确认消费而非可拒绝请求；合法性由调用者/模型限制 |
| OBS-RESET-STATE | 复位取消边界 | SV 第 804-816、1008-1018 行异步复位初值 | 复位撤销后有效输出；复位期间组合输出 | 合法域规定 reset 期间不发分配/释放 | 复位后初值可观察；复位取消在途状态的独立边界合同待确认 | 独立规格确认复位边界后，在复位撤销后检查旧槽位/旧窗口不泄漏 | 本层 DUT；父层复位控制 | 仅能在复位后观察初值与无旧槽位残留；不以复位清空现象单独证明正确性 |

源码写者/读者位置（与实际端口清单对照）：

- 输入 `io_freeBitmap` 由 `LoadQueueReplay.scala:347` 的 `~allocated.asUInt` 驱动；`allocated` 在分配同拍由第 419-420 行置 true，释放时由父块逻辑清 false，本 DUT 不负责 `allocated` 维护。
- 输入 `io_allocateCount` 由 `LoadQueueReplay.scala:413-414` 的 `PopCount(newAlloc)` 驱动；rank 由第 416 行 `PopCount(newAlloc.take(port))` 得到；index 由第 417 行 `freeList.io.allocateSlot(rank)` 取得。
- `LoadQueueReplay.scala:428` 断言引用 `freeList.io.canAllocate(rank)`，而本次 SV 无该端口，说明随附父层源码与本次生成 SV 不是同一接口版本；本单 DUT 验证不修补 RTL，也不把父层引用当作已测端口。

## 责任边界与合法输入域

本层 `BitMapFreeList_2` 负责：维护一个 6 项预分配窗口与 36 位保留掩码；按本拍 `freeBitmap` 与窗口空位从尚未保留的空闲槽位中按最低编号前缀补充窗口；按 `allocateCount` 推进头指针并清除已分配槽位的保留位；输出当前窗口的前 3 个候选槽位。

本层不负责：`LoadQueueReplay` 的信用/容量控制（`LrqCreditManager`）、`allocated` 位图的业务更新、AgeDetector、父层分配仲裁与完整队列生命周期。这些由父块或上游承接，不在本次单 DUT 证据范围内。

合法输入域（候选，来自参考文档和 `LoadQueueReplay.scala` 使用关系；待独立规格确认）：

- 每拍 `allocateCount` 为 0-3，且不得超过独立模型维护的当前有效前缀长度（`windowCount`）；由于没有 ready/valid 拒绝机制，调用者必须在驱动前由模型保证合法性。
- 只消费有效前缀：rank < `allocateCount` 的 `allocateSlot` 才是被确认的槽位；稀疏/越界确认（例如窗口仅剩 1 项却确认 rank 1 或 allocateCount=2）不属于合法域，也不比较无效 rank 输出。
- `freeBitmap` 必须与调用者持有集合一致：调用者持有的槽位为 0；未持有且可补充的槽位为 1；已保留（在窗口内，含窗口可见前缀之外的缓存项）的槽位必须保持为 1，即 `reservedMask & ~freeBitmap == 0`（对应 `FreeList.scala:120` 的不变量）。复位后的初始窗口保留槽位 0..5 在 `freeBitmap` 中也必须为 1。
- 不得重复释放或释放未持有的槽位；释放通过 `freeBitmap` 位从 0 变 1 表达，由本层在后续上升沿补充进窗口。
- 由于父层在同一上升沿将新分配槽位标记为已分配（`LoadQueueReplay.scala:419-420`），模型必须在同一沿后把该槽位在 `freeBitmap` 中置 0；若仍为 1，下一拍 `freeBitmap & ~reservedMask` 会再次选中该槽位，属于非法激励。
- `reset` 期间不发出分配/释放；复位终止旧所有权与旧窗口状态。
- 非法输入仅用于负向静态分析，不作为合法功能反例：`allocateCount > windowCount`、`allocateCount=3` 而窗口不足 3、释放已持有槽位、reset 期间分配、`freeBitmap` 清除已保留槽位。SV 在 `windowCount=0` 且 `allocateCount>0` 时，3 位 `windowCount` 更新会下溢回绕，属于非法域后果。
- 实际 SV 没有 `canAllocate/empty/validCount`，不能按现有端口改小上游要求，也不能把容量输出算作已测（见观察点表）。

驱动/观察接口：驱动 `clock`、`reset`、`io_freeBitmap`、`io_allocateCount`；观察 `io_allocateSlot_0..2`。建议在时钟沿前采样真实输入与当拍 offer，在上升沿后采样更新后的输出/模型状态；不依赖 driver 的发送日志替代真实输入观察。

## 行为模型候选（inferred from RTL）

以下为从 `FreeList.scala` 与 `BitMapFreeList_2.sv` 推断的候选行为，仅用于建立独立参考模型和检查点，不构成独立正确性证明：

1. 当拍输出：`io_allocateSlot_r = allocateWindow[(headPtr + r) mod 6]`（r=0..2），组合自寄存器状态（SV 第 66-92、1025-1027 行；`FreeList.scala:50-52`）；输出不依赖当拍 `io_allocateCount` 或 `io_freeBitmap`。
2. 补充候选位图：`refillBitmap = io_freeBitmap & ~reservedMask`（`FreeList.scala:62`；SV 第 93-129 行）。按槽位编号 0..35 计算饱和到 3 的前缀计数（`FreeList.scala:63-77`；SV 第 130-417 行），`refillSlotOH(r)` 选择第 r 个置位（最低编号优先，r=0,1,2；SV 第 418-622 行）。
3. 补充请求：`refillReq(r) = (popcount(refillBitmap) > r) && (windowCount < 6 - r)`（`FreeList.scala:90-92`；SV 第 623-625 行，其中 windowCount 3 位编码下 `windowCount[2:1] != 3` 等价于合法范围内 `windowCount < 6`）。补充判断使用当拍起始的 `windowCount` 与本拍 `io_freeBitmap`，与本拍 `allocateCount` 无关。
4. 上升沿更新：对每个 `refillReq(r)` 为真的 rank，写 `allocateWindow[(tailPtr + r) mod 6] = index(refillSlotOH(r))`（写位置互不冲突，因为 6 > 3；SV 第 818-853 行的优先级选择与无冲突写入一致）；`headPtr = (headPtr + allocateCount) mod 6`；`tailPtr = (tailPtr + refillCount) mod 6`；`windowCount = windowCount + refillCount - allocateCount`（SV 第 797-800、854-863 行）；`reservedMask` 清除本次已分配槽位（按当拍 `candidates(rank)` 中 rank < `allocateCount` 的槽位，SV 第 801-803、864-868 行；`FreeList.scala:104-106`）并置位本次补充槽位（SV 第 869-981 行；`FreeList.scala:107-110`）。`refillCount = PopCount(refillReq)`；由于条件对 rank 单调，`refillReq` 为连续前缀。
5. 可见时序：本拍新观察到可用的 `freeBitmap` 槽位在上升沿写入窗口，下一拍才对输出可见（`FreeList.scala:86-89`）；窗口已满（`windowCount=6`）时即使存在空闲槽位也不会提前覆盖窗口内容；窗口为空（`windowCount=0`）时当拍输出无有效 offer，下一拍才可能看到新写入的槽位。
6. 复位：异步高有效复位把窗口重置为 0..5、head/tail=0、windowCount=6、reservedMask=0x3F（SV 第 804-816 行）。复位撤销后第一个时钟周期前，组合输出为 allocateSlot_0..2 = 0,1,2，合法 offer 为 rank 0..2。

候选模型的边界与待确认点：

- 指针按模 6 回绕，`windowSize=6` 与 `size=36` 均非 2 的幂；`windowCount` 3 位可编码到 7，但合法状态必须保持 ≤6，否则与窗口容量不变量冲突（`FreeList.scala:118`）。
- `allocateCount > windowCount` 时 3 位 `windowCount` 下溢并按模 8 回绕，且 `allocatedMask` 可能清除无效窗口位置的保留位；这是非法域行为，不作为正常功能反例。
- 补充写入位置从 `tailPtr` 起，只覆盖窗口有效范围之后的空位/陈旧位置；合法 `refillReq` 保证 `windowCount + refillCount ≤ 6`，写位置不会覆盖当前有效窗口。
- `reservedMask` 与窗口缓存条目的一致性、指针距离与 `windowCount` 的一致性、可分配掩码连续性均依赖 `FreeList.scala:116-122` 所列不变量；这些断言未保留在 SV 中，需由独立模型/checker 实现。

## 主要风险与未决项

1. **文档、随附源码与实际 RTL 的版本/接口冲突（open，阻塞已确认规格）**：`design__freelist.md` 的 120 槽、`empty` 输出、无 `canAllocate`、modulo-4 回收通道与两拍回收流水，与 `FreeList.scala` 的 `canAllocate` 输出/位图单拍补充模型、以及实际 `BitMapFreeList_2.sv` 的 36 槽、无 `empty/canAllocate`、无断言模型不一致；版本基线字符串 `893e1580b`、`public-a0c2a26cb`、`public-e716c7658`、`public-9b0eeb0a5` 互不一致。需要操作者/设计负责人确认本次受验 DUT 的权威配置与文档版本，或提供与 `BitMapFreeList_2.sv` 匹配且已登记的独立规格；确认前冲突项保持 `open`，不计为已验证。
2. **canAllocate 端口缺失且父层仍引用（interface gap / 未证明）**：`FreeList.scala:35,56` 定义并驱动 `canAllocate`，`LoadQueueReplay.scala:428` 用它断言分配可用性，但本次 SV 无该端口；说明生成 SV 与随附父层源码/Chisel 定义不是同一构建版本。需确认构建版本与裁剪选项；在此之前不能把可分配前缀输出、容量合法性或父层断言当作已测。
3. **容量/有效性不可直接观察（observation gap）**：实际 SV 无 `canAllocate/empty/validCount`，只能通过独立模型的 `windowCount` 与合法输入域间接约束；无效 `allocateSlot` 为 don't-care，不能当作已测容量输出；池空无法直接观察。
4. **断言未保留**：`FreeList.scala` 的 6 条 `XSError` 未在 SV 中保留；检查器必须在测试平台独立实现所有权、容量、窗口、保留掩码与守恒不变量，不能用源码断言声称运行时已检查。
5. **非 2 幂与回绕**：`size=36`、`windowSize=6` 均非 2 的幂，指针模 6 回绕、最低编号补充、窗口满/空边界容易出错；需专门覆盖多轮整池使用、窗口回绕与空窗恢复。
6. **输入指纹与构建**：当前无已登记 native build recipe/package；后续需以 `BuildToffeeDUT` 显式构建，输入包含 `FreeList.scala`、`LoadQueueReplay.scala`、`BitMapFreeList_2.sv` 的指纹，任一变化需重新盘点与复验。
7. **参考文档未登记为 documents**：`input_inventory.json` 的 `documents={}` 且 `document_mode=derive`；若要用文档作为正式确认依据，需操作者/负责人登记与本次 RTL 版本匹配的文档并重启，或提供本地资料。
8. **输入合法性依赖外部 `freeBitmap`**：`freeBitmap` 由父层 `~allocated` 位图导出；模型必须正确同步分配/释放边沿与保留集合，否则会产生非法激励而非真实功能反例。
9. **活动复位边界待确认**：异步复位初值可由 SV 确认，但“复位取消在途窗口/所有权”的独立合同仍随 FL-RESET 为 `inferred`；复位期间禁止分配/释放仅为候选合法域，需独立规格确认后补充活动复位检查。

## 覆盖目标与退出约定

覆盖目标：

- 功能覆盖：按后续验证规格与 `coverage.py` 建立的覆盖组/覆盖点/交叉，从当前签名全量的 `coverage_reports.functional` 核对；默认目标 100%，不得删 bin、降低 goal 或缩小交叉来取得绿色结果。
- 原生覆盖：`ut_line_coverage=true`，行覆盖必须采集；`ut_native_coverage_thresholds=default` 时默认行/分支/翻转 90%。所有原生零点按 `guide_doc/ut_coverage.md` 逐项审阅，区分缺用例、不可达、出本层责任、观测受限或有依据的 `optional`；必验缺口保持 `gap`，不把缺口登记为通过。
- 每个功能 bin 必须绑定合法激励入口、真实采样沿和独立比较器/断言；`reached`、场景标签和 `checked` 分开记录。

退出约定：

- **硬件功能通过（hardware PASS）**：需要所有 active 且 confirmed 的需求有真实运行与独立比较证据，无未归因设施错误，真实 FAIL 保留并归因（RTL 缺陷需按 `guide_doc/ut_results.md` 建 CASE 报告与波形证据），功能覆盖达标且原生零点无阻塞 `gap`，无未确认的必验行为。当前为 `derive` 模式且文档/RTL/源码冲突未解决，所有要求为 `inferred/open`，不能宣称完整硬件通过。
- **报告交付（report delivery with limitations）**：`user_instruction` 要求 “Report verified outcomes and limitations”，因此允许在如实披露未完成范围、未确认项、真实 FAIL/INCOMPLETE 与残余风险的前提下交付报告；报告交付不等于 DUT 通过，FAIL/INCOMPLETE 不因工作流结束变成 PASS。
- 当前未决的关键条件（文档/RTL/源码版本与接口冲突、缺少 `canAllocate/empty/validCount` 观察点、文档未登记）会影响验收范围；在获得负责人确认前，最终结论应保持相应的 `open`/INCOMPLETE 范围说明，不自行放宽或编造验收标准。

## 行为族责任矩阵

| 行为族 | 来源与本层责任 | 观察点/禁止副作用 | 上层承接 | 关联要求 |
|---|---|---|---|---|
| G-RESET | 参考文档 `design__freelist.md#微架构行为`（未登记）与 SV 复位初值；本层复位重建所有权与窗口 | 复位撤销后的有效 offer；禁止旧槽位/旧窗口泄漏；复位期间不发分配/释放 | 父层复位控制 | FL-RESET |
| G-ALLOC | 参考文档 `design__freelist.md#微架构行为` 与 `LoadQueueReplay.scala:413-428`；本层按前缀顺序交付 0-3 个槽位 | `io_allocateSlot_0..2` 有效前缀与独立所有权账本；禁止重复活跃分配；无 `canAllocate` 可观察 | LoadQueueReplay 信用与 `allocated` 位图 | FL-ALLOC、FL-IDLE、FL-CAPACITY |
| G-WINDOW | 参考文档 `design__freelist.md#微架构行为` 与 `LoadQueueReplay.scala` 使用关系；本层预分配窗口、重叠与回绕 | 当拍/下一拍有效 offer 与独立窗口模型；禁止提前使用新归还槽位或陈旧槽位 | 父层事务生命周期 | FL-PREFETCH、FL-OVERLAP、FL-WRAP |
| G-RECOVERY | 参考文档 `design__freelist.md#微架构行为` 与实际 RTL/`FreeList.scala` 冲突；归还时序/顺序待确认 | 待确认；禁止把冲突时序算作已通过；不虚构回收通道/通知端口 | 待负责人确认 | FL-RETURN、FL-CONGESTION、FL-ORDER |
| G-CONFIG | 实际 SV 端口/参数、`FreeList.scala` 与参考文档表；本层输入/构建范围 | 端口/参数/版本对照；差异保持 open；`canAllocate/empty` 缺失不得按端口现状改小要求 | 操作者/负责人确认版本 | FL-PARAM-IF |

### 行为族归属与未分类来源留项

- 行为族按 DUT 可观察行为与责任边界划分，不按测试标题、端口名或 RTL 分支划分；11 条现有要求均且仅归属到一个行为族（见下方 YAML `behavior_groups` 的 `requirements` 引用），无“其他”兜底族。
- 随附来源中尚未产生独立行为族条款的文档保留为未分类来源留项，其与 FreeList_2 相关的条款在 3.4.1 逐行映射中指向已有检查点或标明出域承接：
  - `BitMapFreeList_2/design__freelist.md` 的“合法域、观察与时序”与“首轮与补例规则”小节：属于合法输入域、采样相位和验证流程条款，分别归入相关 `requirements` 的 `precondition`/`observation` 与验证侧实现，不另立行为族；其中 reached/checked 覆盖口径与首轮/补例规则（47-62 行）归入后续验证规格与 coverage/tests 一致性自检；其与本次 SV 冲突的通道、`empty`、120 槽条款已保留在 G-RECOVERY 与 G-CONFIG 的 open 项。
  - `BitMapFreeList_2/verification__plan.md`：LSQ 父级验证计划与实施顺序；其中 §5 的 `LSQ-FL` 必查项和 §7 合同门禁条款可归属到现有 G-RESET/G-ALLOC/G-WINDOW/G-RECOVERY/G-CONFIG，其余父块、其他 DUT 与流程条款出域（由 LoadQueueReplay 等父级或对应 DUT 承接）。
  - `BitMapFreeList_2/design__README.md`：LSQ 设计索引、实例映射与基线身份；只提供 FreeList_2 的父层实例与基线身份，不新增本层行为族，父块合同由上层承接。
  - `BitMapFreeList_2/verification__README.md`：LSQ 验证索引、历史运行与父级完成条件；不含本 DUT 的新行为族，历史运行与父级完成条件不作为本 DUT 证据。
- 未分类来源留项不是已覆盖或已通过；若后续登记独立规格出现无法归属的行为，应新增行为族或明确承接方与关闭条件，不得以“其他”掩盖遗漏。

### 功能点定义与独立判定边界

| 要求 ID | 独立可判定承诺 | 合法前提（摘要） | 可观察结果与时序 | 来源/依据状态 |
|---|---|---|---|---|
| FL-RESET | 复位重建完整所有权与初始窗口，不携带旧状态 | 任意活动状态施加复位；复位期间不分配/释放；freeBitmap 含保留集合 | 异步高有效；复位撤销后首拍及后续有效 offer 从 [0..5] 起，无旧槽位泄漏 | design__freelist.md#微架构行为；SV#L804-L816；inferred |
| FL-ALLOC | 按窗口顺序交付 0-3 个空闲槽位且不重复交付已持有槽位 | allocateCount 0-3 且不超过模型 windowCount；freeBitmap 与持有集合一致 | 沿前采样 io_allocateSlot_0..2 有效前缀逐项比较；沿后状态更新；无 ready/valid 握手 | design__freelist.md#微架构行为；LoadQueueReplay.scala#L413-L420；inferred |
| FL-IDLE | 无分配且无新回收时所有权与下一可用前缀保持 | allocateCount=0 且 freeBitmap 无新增可用槽位（或窗口已满） | 连续周期有效前缀与模型一致；输出组合自寄存器 | design__freelist.md#人类可读功能点；SV#L66-L92；inferred |
| FL-CAPACITY | 不确认超过实际容量的分配；耗尽后无合法可确认槽位直到归还进入窗口 | 只确认有效前缀；实际 RTL 无 canAllocate/empty/validCount 输出 | 有效前缀长度与模型窗口；容量由模型与合法域间接约束并保留观察缺口 | design__freelist.md#人类可读功能点；SV#L46-L54；inferred |
| FL-PREFETCH | 新归还槽位不当拍可用，窗口不交付陈旧槽位 | 合法 freeBitmap 变化与 allocateCount；窗口 6 项满时不覆盖有效内容 | 变化当拍与下一拍有效输出；本拍 freeBitmap 在上升沿写入、下一拍可见 | design__freelist.md#微架构行为；FreeList.scala#L59-L101；inferred |
| FL-OVERLAP | 同拍分配与释放/回收分别更新所有权与窗口且总槽位守恒 | allocateCount 合法；freeBitmap 反映真实持有；保留集合包含于空闲集合 | 沿前分配输出与沿后下一拍输出/模型窗口；同拍新释放不当拍 offer | design__freelist.md#人类可读功能点；FreeList.scala#L86-L110；inferred |
| FL-WRAP | 多轮整池使用仍区分新旧生命周期；非 2 幂回绕不产生重复活跃分配 | 多轮合法分配/归还覆盖 36 槽与 6 项窗口 | 完整序列有效输出与独立所有权账本 | design__freelist.md#人类可读功能点；SV#L797-L863；inferred |
| FL-RETURN | 已释放槽位经实际回收/补充流水后重新可用，不早用/丢失/重复 | 参考文档为通道流水，SV/FreeList.scala 为位图单拍补充，适用版本待确认 | 释放到再次分配之间的有效输出与独立所有权/保留集合关联 | design__freelist.md#微架构行为；FreeList.scala#L59-L110；SV#L93-L130,L623-L627；open |
| FL-CONGESTION | 同通道积压不丢回收、其他通道仍能推进 | 通道结构是否适用待确认 | 待确认；若适用位图模型则观察多槽位同时释放后的补充进展与不丢失 | design__freelist.md#微架构行为；SV#L93-L130；open |
| FL-ORDER | 回收顺序由实际回收通道与积压决定，而非通知顺序 | 通道顺序与最低编号前缀补充语义待确认 | 再次分配序列与独立回收/窗口账本 | design__freelist.md#人类可读功能点；FreeList.scala#L62-L101；SV#L93-L129,L418-L622；open |
| FL-PARAM-IF | 槽位数、参数、导出端口与基线和独立文档一致；被裁剪的观察点不算已测 | 120 vs 36 槽、empty、canAllocate、断言与版本字符串差异 | 实际 SV 模块头/参数对照文档表、FreeList.scala 与父层使用点 | design__freelist.md#微架构行为；SV#L46-L54；FreeList.scala#L24-L56；LoadQueueReplay.scala#L343-L346,L428；open |

拆分与初稿说明：每个 FL-* 对应一个可独立判定的承诺；单次/部分/满带宽分配、耗尽与恢复、各通道积压、不同轮次回绕等是同一承诺下的场景边界，不另立功能点。下方 `checkpoints` 已为每条要求提供 stimulus/observation/comparison 初稿，独立 oracle、比较字段与完成义务在下一子阶段细化。open 项不并入 inferred 项，也不因缺端口改小承诺。

### 检查点设计说明（3.3 细化）

- 统一采样相位：在 DriveStable（时钟沿前）记录真实输入 `io_freeBitmap`/`io_allocateCount` 与当拍 offer `io_allocateSlot_0..2`（各 6 位，仅 rank < 独立模型 `windowCount` 的有效前缀参与比较）；在 RisingEdge（时钟沿后）观察更新后的输出与独立模型状态，不用 driver 发送日志替代真实输入观察。
- 独立比较器：只依据真实输入历史、独立所有权/窗口/保留集合账本和候选行为模型计算 expected，不读取 DUT 内部寄存器或源码断言作为 oracle；无效 rank 的 `io_allocateSlot` 为 don't-care，不比较、不算作容量证据。
- 完成义务：已确认分配与独立账本逐槽对账、无重复活跃槽位、有限观察窗口内无额外响应；open 项（FL-RETURN/FL-CONGESTION/FL-ORDER/FL-PARAM-IF）在独立合同确认前不得计为 checked。
- 观察缺口（`canAllocate`/`empty`/`validCount`/内部状态/源码断言）按“观察点精度与未证明义务”表保留，不因端口现状改小要求。

```yaml
kind: design
dut: BitMapFreeList_2
behavior_groups:
  - id: G-RESET
    behavior: 复位重新建立完整槽位所有权与初始分配窗口，不携带旧使用者或旧回收状态
    source: BitMapFreeList_2/design__freelist.md#微架构行为；BitMapFreeList_2/FreeList.scala#L40-L49；BitMapFreeList_2/BitMapFreeList_2.sv#L804-L816
    responsibility: 本层 BitMapFreeList_2；复位取消旧所有权与窗口状态，父层复位控制由上层承接；独立复位合同待确认
    requirements: [FL-RESET]
  - id: G-ALLOC
    behavior: 按窗口顺序前缀分配 0-3 个空闲槽位，不重复交付已持有槽位，容量不足不超发
    source: BitMapFreeList_2/design__freelist.md#微架构行为；BitMapFreeList_2/LoadQueueReplay.scala#L413-L428
    responsibility: 本层 BitMapFreeList_2；LoadQueueReplay 的信用与 allocated 位图更新由父块承接；容量有效位无可观察端口
    requirements: [FL-ALLOC, FL-IDLE, FL-CAPACITY]
  - id: G-WINDOW
    behavior: 预分配窗口、同拍分配/归还重叠、指针回绕与多轮复用
    source: BitMapFreeList_2/design__freelist.md#人类可读功能点；BitMapFreeList_2/FreeList.scala#L59-L110
    responsibility: 本层 BitMapFreeList_2；仅比较有效 offer，无效 allocateSlot 为 dont-care；新归还槽位下一拍才可见
    requirements: [FL-PREFETCH, FL-OVERLAP, FL-WRAP]
  - id: G-RECOVERY
    behavior: 已释放槽位的回收时序与再分配顺序；参考文档通道模型与实际位图补充模型冲突
    source: BitMapFreeList_2/design__freelist.md#微架构行为；BitMapFreeList_2/FreeList.scala#L59-L110；BitMapFreeList_2/BitMapFreeList_2.sv#L93-L130
    responsibility: 本层 BitMapFreeList_2；冲突项待负责人确认，不作为已确认要求
    requirements: [FL-RETURN, FL-CONGESTION, FL-ORDER]
  - id: G-CONFIG
    behavior: 实际 DUT 参数、导出端口、版本与独立文档/父层源码的一致性
    source: BitMapFreeList_2/BitMapFreeList_2.sv#L46-L54；BitMapFreeList_2/FreeList.scala#L24-L56；BitMapFreeList_2/LoadQueueReplay.scala#L343-L346,L428
    responsibility: 本次输入与构建范围；LoadQueueReplay.scala 的实例化参数和 canAllocate 使用由父层承接，差异保持 open
    requirements: [FL-PARAM-IF]
requirements:
  - id: FL-RESET
    statement: 复位重新建立完整槽位所有权与初始分配窗口，不携带旧使用者或旧回收状态
    precondition: 初始上电或任意活动状态（窗口未满/已满、存在已分配或已归还槽位）施加复位；复位期间不施加分配确认；freeBitmap 满足保留集合包含于空闲集合
    observation: 复位撤销后逐拍采样 io_allocateSlot_0..2 与独立模型窗口，只比较模型判定的有效前缀；结合 SV 复位初值核对首拍 offer
    timing: reset 为异步高有效；有效沿清除状态，撤销后第一个时钟周期按初始窗口 [0..5] 提供槽位；复位期间无分配/释放
    source: BitMapFreeList_2/design__freelist.md#微架构行为；BitMapFreeList_2/FreeList.scala#L40-L49；BitMapFreeList_2/BitMapFreeList_2.sv#L804-L816
    basis: inferred
    next_action: 请操作者登记与本次 BitMapFreeList_2.sv 匹配的独立规格并重启，或由设计负责人确认复位边界；参考文档另称复位后需留出预分配流水初始化窗口，与本次 SV 复位即预置 [0..5] 的差异亦待确认；在此之前仅作为候选要求，不计为 confirmed
  - id: FL-ALLOC
    statement: 每拍确认的分配数为 0-3 的前缀；按窗口顺序交付空闲槽位且不重复交付已持有槽位
    precondition: allocateCount 不超过当前独立模型有效前缀长度（≤3），freeBitmap 与调用者持有集合一致且保留槽位保持为 1；参考文档的稀疏确认 lane 经父层 PopCount 映射为 io_allocateCount，本 DUT 只接收计数，稀疏 lane 编码由 LoadQueueReplay 承接
    observation: 时钟沿前采样 io_allocateSlot_0..2 与 io_allocateCount；只对 rank < allocateCount 的槽位比较，并核对独立所有权账本
    timing: 当拍输出对应本拍确认的前缀；上升沿后头指针与窗口状态更新；无 ready/valid 握手
    source: BitMapFreeList_2/design__freelist.md#微架构行为；BitMapFreeList_2/LoadQueueReplay.scala#L413-L420
    basis: inferred
    next_action: 请操作者登记匹配版本的独立接口/功能规格，或确认参考文档可作为本次要求的依据并重启；确认前保持候选
  - id: FL-IDLE
    statement: 未确认分配且没有新回收时，槽位所有权与下一可用前缀保持不变
    precondition: allocateCount=0 且 freeBitmap 不引入可补充的新空闲槽位（或窗口已满无法补充）
    observation: 连续周期的 io_allocateSlot_0..2 有效前缀与独立模型窗口；不比较无效 rank
    timing: 跨任意合法空闲周期保持；输出组合自寄存器状态
    source: BitMapFreeList_2/design__freelist.md#人类可读功能点；BitMapFreeList_2/BitMapFreeList_2.sv#L66-L92
    basis: inferred
    next_action: 需独立规格确认空闲保持条款的适用版本；确认前仅作候选
  - id: FL-CAPACITY
    statement: 可用槽位不足时不得确认超过实际容量的分配；耗尽后无合法可确认槽位，直到槽位归还并重新进入窗口
    precondition: 独立模型按所有权与窗口跟踪当前可用数；调用者只确认有效前缀；实际 RTL 无 canAllocate/empty/validCount 输出
    observation: 有效前缀输出与模型窗口长度；容量由模型与合法域间接约束，不能直接观察 canAllocate/empty/validCount
    timing: 容量按实际窗口与归还时序生效，不提前承诺最近一拍归还的容量；新归还槽位下一拍才进入有效输出
    source: BitMapFreeList_2/design__freelist.md#人类可读功能点；BitMapFreeList_2/design__freelist.md#微架构行为；BitMapFreeList_2/BitMapFreeList_2.sv#L46-L54
    basis: inferred
    next_action: 需负责人确认缺失的容量/有效性输出是否应存在及如何独立判定；确认前保持候选并保留观察缺口
  - id: FL-PREFETCH
    statement: 预分配窗口先准备槽位；最近一拍新归还的槽位不能立即当作已就绪的预分配窗口内容，窗口在连续消费和回收边界上不交付陈旧槽位
    precondition: 合法 freeBitmap 变化与 allocateCount；窗口大小为 2*allocWidth=6；窗口满时不覆盖有效内容
    observation: freeBitmap 变化后当拍与后续周期的有效输出与独立窗口模型；只比较有效前缀
    timing: 本拍观察到的 freeBitmap 在上升沿写入窗口，下一拍才对输出可见；补充判断使用当拍起始 windowCount
    source: BitMapFreeList_2/design__freelist.md#微架构行为；BitMapFreeList_2/FreeList.scala#L59-L101
    basis: inferred
    next_action: 需独立规格确认预分配流水/可见时延合同；确认前仅作候选
  - id: FL-OVERLAP
    statement: 分配与释放/回收（含同拍归还多个已持有槽位）在同一拍重叠时分别更新所有权与窗口且总槽位守恒，不丢失或重复槽位
    precondition: allocateCount 合法且 freeBitmap 只反映调用者真实持有状态（同拍可有多位从 0 变 1 表示多槽位释放）；保留集合包含于空闲集合
    observation: 同拍沿前分配输出与沿后下一拍输出/模型窗口；独立账本核对总量与保留集合
    timing: 同拍按真实输入快照更新；输出下一拍反映新窗口；同拍新释放槽位不在当拍 offer
    source: BitMapFreeList_2/design__freelist.md#人类可读功能点；BitMapFreeList_2/FreeList.scala#L86-L110
    basis: inferred
    next_action: 需独立规格确认同拍重叠语义与守恒义务；确认前仅作候选
  - id: FL-WRAP
    statement: 多次使用整个池后仍能区分新旧槽位生命周期；窗口/分配指针回绕及非 2 幂槽位边界不产生重复活跃分配
    precondition: 多轮合法分配与归还，覆盖完整池（36 槽）与 6 项窗口回绕；若适用版本有回收指针/批次，亦覆盖其回绕
    observation: 完整分配/归还序列的实际输出与独立所有权账本；核对没有重复活跃槽位
    timing: 跨多轮事务与模 6 指针回绕边界
    source: BitMapFreeList_2/design__freelist.md#人类可读功能点；BitMapFreeList_2/BitMapFreeList_2.sv#L797-L863
    basis: inferred
    next_action: 需独立规格确认回绕与非 2 幂语义；确认前仅作候选
  - id: FL-RETURN
    statement: 已释放槽位经过实际回收/补充流水后重新可用，不能早用、丢失或重复
    precondition: 参考文档描述同通道积压、下一拍选择、再下一拍返回；随附 FreeList.scala 与 SV 为 refillBitmap 单拍写入窗口、下一拍可见，须先确认适用版本
    observation: 释放到再次可分配之间的有效输出与独立所有权/保留集合关联
    timing: 文档与 RTL/FreeList.scala 时序不同，等待负责人确认；以独立模型按确认版本核对
    source: BitMapFreeList_2/design__freelist.md#微架构行为；BitMapFreeList_2/FreeList.scala#L59-L110；BitMapFreeList_2/BitMapFreeList_2.sv#L93-L130,L623-L627,L804-L981
    basis: open
    next_action: 请用户或设计负责人确认本 DUT 适用 FreeList 版本及归还时序（是否保留通道模型或采用位图单拍补充）；确认前不把任一时序当作已确认要求
  - id: FL-CONGESTION
    statement: 同一回收通道积压不丢回收，其他通道仍能推进
    precondition: 参考文档按 slot modulo 4 回收通道描述；随附 FreeList.scala 与 SV 无通道结构，需确认适用版本
    observation: 待确认后定义；若适用位图模型则观察多槽位同时释放后的补充进展与不丢失
    timing: 待确认；参考文档为通道流水，SV 为单拍补充
    source: BitMapFreeList_2/design__freelist.md#微架构行为；BitMapFreeList_2/BitMapFreeList_2.sv#L93-L130
    basis: open
    next_action: 确认该变体是否存在回收通道；若仅适用位图补充模型，应先更新独立合同再补检查点，不虚构通道端口或积压义务
  - id: FL-ORDER
    statement: 回收顺序由实际回收通道和积压决定，而非通知顺序
    precondition: 参考文档描述按通道与积压；实际 RTL 候选行为为按 freeBitmap 中最低槽位编号前缀补充并维持窗口 FIFO
    observation: 再次分配序列与独立回收/窗口账本
    timing: 待确认；最低编号前缀补充与通知年龄/通道顺序不同
    source: BitMapFreeList_2/design__freelist.md#人类可读功能点；BitMapFreeList_2/FreeList.scala#L62-L101；BitMapFreeList_2/BitMapFreeList_2.sv#L93-L129,L418-L622
    basis: open
    next_action: 确认归还/再分配顺序合同，区分通道积压语义与位图最低编号优先语义；确认前不把任一顺序作为独立 oracle
  - id: FL-PARAM-IF
    statement: DUT 的槽位数、参数、导出端口与基线必须与独立文档一致，且不得把被裁剪的观察点算作已测
    precondition: 文档表称 freelist_replay/FreeList_2 为 120 槽、预分配、empty 输出、无 canAllocate；随附 FreeList.scala 声明 canAllocate[3] 且无 empty；实际 SV 为 36 槽、无 empty/canAllocate/validCount，父层 LoadQueueReplay.scala:428 仍引用 canAllocate；版本字符串互不一致；参考文档的 doAllocate/allocateReq 对应本次 SV 的 io_allocateCount，无独立 allocateReq 端口
    observation: 实际 SV 端口与参数推断对照文档表、FreeList.scala 与 LoadQueueReplay.scala 使用点
    timing: 构建与输入版本核对；输入指纹变化后重新盘点
    source: BitMapFreeList_2/design__freelist.md#微架构行为；BitMapFreeList_2/BitMapFreeList_2.sv#L46-L54；BitMapFreeList_2/FreeList.scala#L24-L56；BitMapFreeList_2/LoadQueueReplay.scala#L343-L346,L428
    basis: open
    next_action: 请用户或设计负责人确认本次受验 DUT 的实际配置（36 vs 120 槽）、canAllocate/empty 接口是否应存在及对应文档版本；确认前槽位数与接口差异保持 open，禁止把裁剪后的端口算作已测
checkpoints:
  - id: C-RESET
    requirement: FL-RESET
    stimulus: 初始上电复位与活动状态（窗口未满/已满、存在已分配或已归还槽位、若适用版本有回收流水则含待回收/积压状态）施加异步高有效复位；复位期间不施加分配/释放，撤销后按合法域驱动
    observation: 在 DriveStable（沿前）记录 clock/reset/io_freeBitmap/io_allocateCount 与 io_allocateSlot_0..2；复位撤销后逐拍在 RisingEdge 采样输出，仅比较模型判定 rank < windowCount 的有效前缀
    comparison: 与独立模型初始窗口 [0..5]（head/tail=0、windowCount=6、reservedMask=0x3F）逐项比较；确认无旧槽位/旧窗口泄漏且无旧回收状态；参考文档“复位后留出预分配流水初始化窗口”与 SV 预置 [0..5] 的差异待确认；候选合同未确认前不计为已完成检查
  - id: C-ALLOC
    requirement: FL-ALLOC
    stimulus: 复位后合法 0-3 前缀分配（单个/部分/满带宽，计数可来自上游稀疏/连续 doAllocate 的 PopCount）与不同合法前态；每拍 freeBitmap 与独立持有集合一致且保留槽位保持为 1
    observation: 沿前记录 io_allocateSlot_0..2（各 6 位）与 io_allocateCount（2 位），仅记录 rank < 模型 windowCount 的有效 offer；沿后更新模型窗口并观察下一拍有效输出
    comparison: 与独立所有权账本逐槽比较有效前缀、顺序与唯一性，禁止重复活跃分配；确认已确认分配全部记入持有集合；候选合同未确认前不计为已完成检查
  - id: C-IDLE
    requirement: FL-IDLE
    stimulus: allocateCount=0 且 freeBitmap 不引入可补充的新空闲槽位（或窗口已满）持续若干周期；覆盖有空闲、耗尽与预分配连续空拍
    observation: 连续周期在沿前采样 io_allocateSlot_0..2 的有效前缀与模型窗口，不比较无效 rank
    comparison: 有效前缀与独立模型窗口保持逐项一致且所有权不变；有限窗口内无额外响应；候选合同未确认前不计为已完成检查
  - id: C-CAPACITY
    requirement: FL-CAPACITY
    stimulus: 逐次消耗至窗口剩余 0/1/2/3 个槽位，再归还恢复；只确认不超过模型 windowCount 的前缀
    observation: 沿前有效前缀长度与独立模型窗口；不比较无效 offer；无直接 canAllocate/empty/validCount 端口可观察
    comparison: 调用者不确认超过窗口的分配，耗尽后无合法可确认槽位，归还经流水后容量恢复；记录观察限制，不计为已观察容量输出
  - id: C-PREFETCH
    requirement: FL-PREFETCH
    stimulus: 窗口有空位/满/空边界时改变 freeBitmap 归还槽位，并与连续消费组合；覆盖空池恢复、部分批次后满批次
    observation: 沿前采样变化当拍与下一拍的 io_allocateSlot_0..2 有效输出，仅比较 rank < windowCount
    comparison: 独立窗口模型核对本拍 freeBitmap 在上升沿写入、下一拍才对输出可见，不交付陈旧槽位且窗口满时不覆盖有效内容；候选合同未确认前不计为已完成检查
  - id: C-OVERLAP
    requirement: FL-OVERLAP
    stimulus: 同拍 allocateCount>0 与 freeBitmap 新归还重叠（含同拍归还多个已持有槽位），覆盖部分/满带宽与不同窗口占用；若适用版本存在已选择回收批次，另补其与分配同拍
    observation: 沿前记录分配输出与输入快照，沿后采样下一拍有效输出与独立模型窗口/保留集合
    comparison: 独立账本核对分配与归还同时更新、总量守恒且无丢失或重复；同拍新释放槽位不在当拍 offer；候选合同未确认前不计为已完成检查
  - id: C-WRAP
    requirement: FL-WRAP
    stimulus: 多轮分配/归还覆盖 36 槽与 6 项窗口模 6 回绕及非 2 幂边界；分配/回收指针回绕（回收指针按确认版本）
    observation: 完整序列沿前有效输出与沿后模型状态，逐拍记录有效前缀
    comparison: 与独立所有权账本逐槽比较，确认无重复活跃分配与新旧生命周期混淆，最终全部槽位结清；候选合同未确认前不计为已完成检查
  - id: C-RETURN
    requirement: FL-RETURN
    stimulus: 合同确认后构造归还到再次分配的完整窗口（含单次与全部槽位回收）
    observation: 沿前/沿后有效输出与独立所有权/保留集合账本，覆盖释放到再次可分配的完整间隔
    comparison: 按确认的适用版本（通道流水或位图单拍补充）独立预测时序；当前待确认，不得算作已完成检查
  - id: C-CONGESTION
    requirement: FL-CONGESTION
    stimulus: 合同确认后构造同通道积压、多通道混合与边回收边通知情形
    observation: 沿前有效输出与模型回收账本；若为位图模型则观察多槽位同时释放后的补充进展
    comparison: 按确认的回收结构比较不丢失与推进；当前待确认，不得算作已完成检查
  - id: C-ORDER
    requirement: FL-ORDER
    stimulus: 合同确认后构造乱序归还、同通道大小编号混合与最低编号/通道顺序对照
    observation: 再次分配序列与独立回收/窗口账本
    comparison: 按确认后的顺序合同比较；当前待确认，不得算作已完成检查
  - id: C-PARAM-IF
    requirement: FL-PARAM-IF
    stimulus: 静态核对实际 SV 模块头端口/参数与文档表、FreeList.scala、LoadQueueReplay.scala 使用点及输入指纹
    observation: SV 端口与宽度、编译参数推断、输入指纹及父层使用位置
    comparison: 逐项列出 120/36 槽、empty、canAllocate、validCount、断言与 doAllocate/allocateReq 映射差异；差异保持 open，不计为通过
```

## 规格复核记录（3.4.2）

核对范围：`BitMapFreeList_2/design__freelist.md`（1-62 行）、`BitMapFreeList_2/FreeList.scala`（24-123 行）、`BitMapFreeList_2/LoadQueueReplay.scala`（343-346、413-428 行）、`BitMapFreeList_2/BitMapFreeList_2.sv`（46-54、56-129、418-627、797-981、1025-1027 行）、`BitMapFreeList_2/verification__plan.md`、`BitMapFreeList_2/design__README.md`、`BitMapFreeList_2/verification__README.md`，以及 `ut_project/results/input_inventory.json` 与 `UTProject(action="inspect")` 的 `document_mode=derive`、`documents={}` 结果；逐项对照 behavior_groups、requirements 与 checkpoints 的语义与引用。

实际修正：

- FL-OVERLAP 明确同拍可归还多个已持有槽位（源文档“释放通知可包含多个已持有槽位”），precondition 与 C-OVERLAP 同步。
- FL-ALLOC/C-ALLOC 明确源文档稀疏确认 lane 经父层 PopCount 映射为 `io_allocateCount`，稀疏 lane 编码由 LoadQueueReplay 承接，不误判为 DUT 同编号槽位选择。
- FL-RESET/C-RESET 补记源文档“复位后留出预分配流水初始化窗口”与本次 SV 复位即预置 [0..5] 的差异为待确认；C-RESET 覆盖待回收/积压状态再复位（若适用版本存在回收流水）。
- FL-WRAP/C-WRAP 补回收指针回绕（按确认版本）；C-IDLE 补耗尽/预分配连续空拍；C-PREFETCH 补空池恢复/部分批次后满批次；C-OVERLAP 补已选择回收与分配同拍（待回收模型确认）。
- FL-PARAM-IF 补记源文档 `doAllocate`/`allocateReq` 对应本次 SV `io_allocateCount`、无独立 `allocateReq` 端口；C-PARAM-IF 同步。
- “行为族归属与未分类来源留项”补记 `design__freelist.md` 47-62 行的 reached/checked 覆盖口径与首轮/补例规则属验证实现与覆盖要求，归入后续验证规格与 coverage/tests 自检。

待确认项（保持 open/inferred，不冒充 confirmed）：

- 文档/源码/实际 RTL 版本与接口冲突未解决：120 槽 vs 36 槽、`empty`/`canAllocate`/`validCount` 缺失、`LoadQueueReplay.scala:428` 引用不存在的 `canAllocate`、断言未保留、基线字符串不一致（FL-PARAM-IF open）。
- 归还通道/时序/顺序冲突（FL-RETURN、FL-CONGESTION、FL-ORDER open）；复位预热窗口与复位取消边界（FL-RESET inferred，待确认）。
- 输入文档未登记为启动独立输入（`document_mode=derive`、`documents={}`），11 条要求保持 inferred（7 条）或 open（4 条），不因本复核变为 confirmed。

结论：行为族、要求与检查点对同一承诺的语义一致；每个要求有唯一行为族归属与至少一个检查点；无法归属的源文档条款已明确留项/出域（见“行为族归属与未分类来源留项”）。因无已登记独立文档，按 `guide_doc/ut_stages.md` 跳过逐行物理映射，不补造 line-map。本复核只核对规格资料一致性，不代表任何动态验证或硬件通过。
