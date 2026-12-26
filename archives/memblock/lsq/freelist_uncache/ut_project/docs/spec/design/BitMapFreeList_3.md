
# BitMapFreeList_3 设计规格

## 1. DUT、参数与版本

`BitMapFreeList_3` 是 LoadQueueUncache 中管理 16 个 UncacheEntry 槽位所有权的位图空闲列表（FreeList / 预分配变体）。RTL 顶层模块为 `BitMapFreeList_3`（`BitMapFreeList_3/BitMapFreeList_3.sv:46`），对应 Chisel 类 `BitMapFreeList(size, allocWidth)`（`BitMapFreeList_3/FreeList.scala:24`），由 `LoadQueueUncache.scala:311-314` 以 `size = LoadUncacheBufferSize`、`allocWidth = LoadPipelineWidth` 实例化。输入设计文档把同一实例称为 `FreeList_3` / `freelist_uncache`。

- 实例参数（`inferred`）：`size = 16`、`allocWidth = 3`。依据：`BitMapFreeList_3.sv:49-56` 的端口宽度（`io_freeBitmap[15:0]`、`io_allocateCount[1:0]`、三路 `allocateSlot`/`canAllocate`）；`LoadQueueUncache.scala:308-315`；`verification__plan.md:76` 记录 Uncache entries=16、LoadPipelineWidth=3。
- 派生宽度（`inferred`）：`windowSize = 2 * allocWidth = 6`（窗口寄存器 `allocateWindow_0..5`，3 bit 指针），`indexWidth = log2Ceil(16) = 4`，`countWidth = log2Ceil(3+1) = 2`；与 `FreeList.scala:27-29` 及 SV 内部寄存器宽度一致。
- 工程入口：`ut_project/workspace.json`（schema 2，testbench `bitmapfreelist_3`，environment `env/__init__.py`，tests `tests`，设计规格与验证规格路径见 inventory）；`ut_project/pytest.ini`；`ut_project/toffee.toml`（`dut_package = "dut"`）；RTL 输入与 SHA-256 见 `ut_project/results/input_inventory.json`。

### 1.1 输入文档盘点与来源状态

`UTProject(action="inspect")` 返回 `document_mode: derive`、`documents: {}`。工作区输入文档存在但未注册为权威独立依据，且四份文档基线互不一致，其中 `design__README.md` 明确为验证侧整理、未声明设计 owner 批准。因此本规格的 requirements 只使用 `inferred` 或 `open`，不写 `confirmed`。

| 文件 | 声明基线 / 状态 | 在本规格中的用途 |
|---|---|---|
| `BitMapFreeList_3/design__freelist.md` | 开源 `893e1580b`；功能合同与功能点 | 行为、合法域、时序的候选来源（`inferred`） |
| `BitMapFreeList_3/design__README.md` | `public-e716c7658`；验证侧整理，**未声明设计 owner 批准** | 实例层次与合同索引线索（`inferred`） |
| `BitMapFreeList_3/verification__README.md` | `public-9b0eeb0a5` | 验证状态与范围线索（非设计 oracle） |
| `BitMapFreeList_3/verification__plan.md` | `public-a0c2a26cb`；记录 Uncache entries=16、LoadPipelineWidth=3 | 参数与实例线索（`inferred`） |

版本缺口（`open`）：上述基线冲突且缺少 owner 批准，本次以工作区现成 RTL 快照和 inventory 中 SHA-256 为对象，不自动在冲突基线间选边；权威基线和 owner 批准需后续确认。

补充观察（`inferred`）：Chisel 源码中的 `XSError` 内部一致性断言（`FreeList.scala:116-122`）未出现在生成 SV 中（`BitMapFreeList_3.sv` 无对应 assert）。源码断言不能当作生成 RTL 的运行时检查或已启用义务。

来源核对发现（`inferred`）：输入文档中 `LoadQueueUncache.scala:300` 与 `FreeList.scala:25` 的实例/类行号相对当前 RTL 快照已陈旧（当前快照为 `LoadQueueUncache.scala:311-314` 实例化、`FreeList.scala:24` 类定义）；本规格引用以当前快照核对后的行号为准。`design__freelist.md:51-58` 引用的历史 `results/freelist-initial-02/line-audit.json` 不属于本次工作区证据，仅作缺口线索，不作当前运行证据。

## 2. 实际接口、时钟/复位与握手

| 方向 | 端口 | 宽度 | 语义与合法域 |
|---|---|---:|---|
| 输入 | `clock` | 1 | 单时钟域；上升沿更新窗口/指针/计数/保留位图（`BitMapFreeList_3.sv:402-521`），无时钟使能。 |
| 输入 | `reset` | 1 | 高有效异步复位（`always @(posedge clock or posedge reset)`），置 `allocateWindow_0..5 = 0..5`、`headPtr = 0`、`tailPtr = 0`、`windowCount = 6`、`reservedMask = 0x3F`（`:402-414`）。 |
| 输入 | `io_freeBitmap` | 16 | 槽位空闲/未持有状态的**电平快照**（非一次性释放脉冲）：bit=1 表示该槽位未被调用者持有（空闲或在预分配窗口缓存中），bit=0 表示由调用者持有。上游 `LoadQueueUncache.scala:315` 驱动 `~allocated`（`allocated = entries.map(_.io.allocated)`，`io.allocated := req_valid`，`LoadQueueUncache.scala:175`）。当前保留（reserved）槽位应保持 bit=1；已确认分配槽位从分配生效后的下一拍起应为 0（见 2.3）。 |
| 输入 | `io_allocateCount` | 2 | 本拍从窗口头部确认消耗的槽位数，编码 0..3。合法域要求不超过 `popcount(io_canAllocate[2:0])`（`FreeList.scala:117`；上游 `LoadQueueUncache.scala:368-377` 以压紧 offset 与 `canAllocate(offset)` 生成前缀计数）。 |
| 输出 | `io_allocateSlot_0..2` | 3 × 4 | 窗口头起第 rank 个候选槽位编号（`BitMapFreeList_3.sv:84-95, 563-565`）。仅当对应 `canAllocate_rank=1` 时为有效 offer；无效时为 don't-care，不得作为承诺或用于发起分配。 |
| 输出 | `io_canAllocate_0..2` | 3 × 1 | 有效前缀，`canAllocate_i = (windowCount > i)`（`:566-568`）；输出恒为从 bit0 起的连续前缀，用于判断本拍可确认的最大槽位数。 |

内部状态（`allocateWindow_0..5`、`headPtr_value`、`tailPtr_value`、`windowCount`、`reservedMask`）不在端口导出，只能通过每拍的 `canAllocate`/`allocateSlot` 与后续分配结果观察；独立模型和 checker 不得直接读取它们作为 expected。本 DUT 没有 `empty`、`validCount`、`allocateReq` 或 `flush`/`redirect` 端口（`design__freelist.md:28-30` 已指出 `freelist_uncache` 只公开 `canAllocate[3]`）。

### 2.1 时钟与复位语义

- 所有寄存器仅在 `clock` 上升沿或 `reset` 异步置位时变化；无时钟使能，复位优先于时钟沿更新。
- 异步复位立即将内部状态置为初值，端口输出组合立即反映：`io_canAllocate[2:0] = 3'b111`，`io_allocateSlot_0..2 = 0,1,2`（窗口 0..5、headPtr=0、windowCount=6）。复位不保留复位前持有者或待回收批次。
- 复位同时清零 16 槽位所有权，但初始仅槽位 0..5 位于预分配窗口（`reservedMask = 0x3F`）；槽位 6..15 为未持有且空闲，需在窗口出现空位后经 `io_freeBitmap` 补入窗口才能被 offer。
- RTL 未编码复位最小持续拍数或释放后 warm-up 拍数；输入文档要求 reset 中不发分配/释放、释放后留预分配初始化窗口（`design__freelist.md:19`），并要求活动/积压期间复位持续至少三拍（`design__freelist.md:55`）。这些口径与 RTL 直接满窗口存在差异，保持 `open` 待确认（见 FL-RESET/FL-PREFETCH）。

### 2.2 握手、采样与无效 offer 语义

- 本 DUT 没有 `valid`/`ready`、`allocateReq`、`empty`、`validCount`、`flush`/`redirect` 或时钟使能端口；`io_freeBitmap` 与 `io_allocateCount` 在每个 `clock` 上升沿被无条件采样，`io_allocateCount=0` 表示本拍不确认分配。不得虚构握手、背压、valid 保持或 validCount/empty 义务，也不得因缺少这些端口而改小既有行为要求。
- `io_canAllocate_0..2` 恒为从 bit0 起的连续前缀（`:566-568`）。
- `io_allocateSlot_rank` 仅在 `canAllocate_rank=1` 时是有效 offer；`canAllocate_rank=0` 时为 don't-care，比较器与覆盖不得把它当作承诺，也不得用无效 offer 发起分配（`design__freelist.md:11,17`）。上游只在 `canAllocate(offset)` 为 1 时采用 `allocateSlot(offset)`（`LoadQueueUncache.scala:375-376`）。

### 2.3 合法输入域与前置条件

- `io_freeBitmap` 必须准确表示当前未被调用者持有的槽位集合（电平快照）：所有窗口缓存/保留槽位 bit=1；所有调用者当前持有的槽位 bit=0；其余空闲槽位 bit=1。上游以 `~allocated` 驱动，`UncacheEntry.io.allocated := req_valid` 在入队沿置位、在 writeback/flush 时清除（`LoadQueueUncache.scala:175,310-315`）。
- 已确认分配的槽位必须在分配生效后的下一拍起在 `io_freeBitmap` 中为 0（上游在同一上升沿将 entry `req_valid` 置 1）；若调用者在分配后仍保持 bit=1，该槽位在下一拍会因不在 `reservedMask` 中而被再次补入窗口，造成重复所有权。
- 被释放槽位必须是调用者当前持有的槽位（bit 由 0 变 1），不得释放未持有槽位，也不得对保留槽位制造不一致的 0；重复释放或非法 bitmap 不属于功能覆盖范围。
- `io_allocateCount` 合法域为 `0..3` 且不超过当前 `popcount(io_canAllocate[2:0])`；上游 `allocateCount = PopCount(s2_enqValidVec)`，其中 `s2_enqValidVec(w) = s2_enqueue(w) && canAllocate(offset)`，`offset = PopCount(s2_enqueue.take(w))`（`LoadQueueUncache.scala:368-377`）。非法 `allocateCount` 仅可作端口压力/负对照，不计功能通过。
- 复位期间不驱动分配/释放；复位释放后输入满足上述约束。复位最小持续拍数与 warm-up 口径待确认（见 FL-RESET/FL-PREFETCH）。

## 3. 观察点精度与源码读写者映射

### 3.1 观察点精度与未证明义务

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-CANALLOC | `io_canAllocate_0..2` 有效前缀 | `windowCount` 3 bit（0..6） | 3 × 1 bit | `LoadQueueUncache.scala:375` 用 `canAllocate(offset)` 决定是否入队 | 已证明可观察；仅暴露 windowCount 的 >0/>1/>2 阈值，不能单拍直接区分 3..6 | 独立窗口模型逐拍比较 rank 0..2 前缀；超过 3 的占用由后续 offer/消费序列间接验证 | 本层端口；完整 occupancy 需上层或新增观察接口 | 不能把 canAllocate 当作 validCount/empty；不能声明已直接验证精确占用 |
| OBS-SLOT | `io_allocateSlot_0..2` 有效 offer | `allocateWindow` 每项 4 bit，indexWidth=4 | 3 × 4 bit | `LoadQueueUncache.scala:376,412-416` 以 `allocateSlot(offset)` 选 entry | 有效前缀内已证明可观察；`canAllocate_rank=0` 时为 don't-care，不比较 | 仅在 `canAllocate_rank=1` 时与独立窗口模型比较槽位编号、唯一性与 0..15 范围 | 本层端口 | 无效 offer 的槽位值不构成正确性证据；不得用无效 offer 分配 |
| OBS-COUNT | `io_allocateCount[1:0]` 输入确认数 | countWidth=2 bit（0..3） | 2 bit 输入 | `LoadQueueUncache.scala:371` 以合法前缀 PopCount 驱动 | 可驱动且可按拍观察；合法域受 canAllocate 前缀约束 | 激励侧保证 <=popcount(canAllocate)；checker 用同拍输入快照演化 | 本层/测试环境 | 非法值仅作端口压力/负对照，不计功能通过 |
| OBS-FREEBITMAP | `io_freeBitmap[15:0]` 空闲电平快照 | size=16 bit | 16 bit 输入 | `LoadQueueUncache.scala:315` 以 `~allocated` 驱动 | 可驱动且可按拍观察；必须与持有/保留状态一致 | 激励模型维护合法持有/保留集合，释放拍与后续 offer 序列对账 | 本层/测试环境 | 非法 bitmap 会触发重复补入或与保留位图冲突；RTL 断言未保留，不会自动报错 |
| OBS-WINDOW | `allocateWindow_0..5` 窗口内容 | 6 × 4 bit | 无直接端口 | 仅通过 allocateSlot 间接需要 | 内部状态，不可直接作为 oracle；只能通过有效 offer 与后续分配间接观察 | 独立窗口账本从合法输入/输出历史重建并比较；不读取内部寄存器作 expected | 本层行为观察；深层状态损坏无直接观察 | 不能声称窗口寄存器内容本身已验证，只证明端口可见行为 |
| OBS-PTR | `headPtr/tailPtr/windowCount` | 3 bit each（模 6 / 0..6） | 无直接端口 | 通过 canAllocate/allocateSlot 与后续分配间接需要 | 内部状态，不可直接 oracle；canAllocate 仅暴露 windowCount 阈值 | 独立指针/计数模型与逐拍有效输出及再分配序列比较 | 本层行为观察 | 指针回绕/计数内部错误只能通过端口序列暴露 |
| OBS-RESERVED | `reservedMask` 保留位图 | 16 bit | 无直接端口 | 决定哪些槽位可补入，间接影响 offer 与分配 | 内部状态，不可直接 oracle；通过后续 offer 与分配结果间接观察 | 独立保留集合模型逐拍演化并核对；不读取 DUT 内部 | 本层行为观察 | reservedMask 与窗口不一致不能直接断言，只能从端口行为差异发现 |
| OBS-ASSERT | Chisel `XSError` 内部一致性断言 | 7 条（`FreeList.scala:116-122`） | 生成 SV 中无 assert/端口 | 设计者内部检查，非接口消费者 | 生成 RTL 未保留/启用，不能作为运行时检查或已证明义务 | 若需内部不变量证据，需设计/构建方提供保留断言的构建或独立性质；本层仅用端口行为验证 | 设计/构建方 | 不变量违规可能静默表现为端口行为差异，不能依赖断言 PASS |
| OBS-MISSING | `validCount/empty/allocateReq` 等文档提及状态 | 文档描述（`design__freelist.md:28-30`） | 本 DUT 无对应端口 | 文档明确 `freelist_uncache` 只公开 `canAllocate[3]`，上层按此接口使用 | 无端口且无直接合法观察路径；不虚构义务，不因缺失改小 FL-CAPACITY 等要求 | 若上层需要完整占用/空状态，需新增观察接口或上层承接；当前保持未证明/残余 | 上层 LoadQueueUncache / 设计接口 | 不能声明已验证 validCount/empty；容量结论限于 canAllocate 前缀与序列推断 |

### 3.2 源码写者/读者与外部消费者

| 信号/状态 | 源码写者 | 源码读者 | 外部 producer/consumer | 可观察性 |
|---|---|---|---|---|
| `clock` / `reset` | 测试环境/上层驱动 | SV `:402-521` | 环境 | 输入 |
| `io_freeBitmap` | `LoadQueueUncache.scala:310-315` | `FreeList.scala:62,120`；SV `:96-112` | 上游 `~allocated` | 输入电平快照 |
| `io_allocateCount` | `LoadQueueUncache.scala:368-377` | `FreeList.scala:100-105,117`；SV `:398,452-466` | 上游压紧 offset 前缀计数 | 输入 |
| `io_allocateSlot_0..2` | SV `:84-95,563-565` | `LoadQueueUncache.scala:376,412-416` | 下游 entry 索引选择 | 输出（有效前缀内） |
| `io_canAllocate_0..2` | SV `:566-568` | `LoadQueueUncache.scala:375` | 下游可分配前缀判定 | 输出 |
| `allocateWindow_0..5` | SV `:416-451` | SV `:69-95` | 无直接端口 | 内部状态 |
| `headPtr/tailPtr/windowCount` | SV `:452-461` | SV `:69-95,290-292,566-568` | 无直接端口 | 内部状态 |
| `reservedMask` | SV `:462-519` | SV `:96` | 无直接端口 | 内部状态 |

### 3.3 时序与采样相位

- 稳定拍（上升沿前）：`io_freeBitmap`、`io_allocateCount` 为待采样输入，`io_canAllocate`/`io_allocateSlot` 由当前寄存状态组合输出；模型应被动采样真实输入与有效输出，不用 driver 发送日志替代输入观察。
- 上升沿（无复位）：同时发生以下更新（`BitMapFreeList_3.sv:416-519`）：
  - 补入：`refillBitmap = io_freeBitmap & ~reservedMask`（使用拍初 reservedMask）；按槽位编号升序取前 `allocWidth=3` 个（RTL 实现行为，顺序规则见 FL-ORDER `open`）；`refillReq_rank = (freeCount > rank) && (windowCount < 6 - rank)`，容量判定使用拍初 windowCount，故同拍 `allocateCount` 不扩大本拍补入空间；`refillCount = popcount(refillReq)`；写入 `allocateWindow[(tailPtr + rank) mod 6]`。
  - 分配：`headPtr += allocateCount`；`allocatedMask` 由 `allocateSlot_0..allocateCount-1` 对应位组成。
  - 指针/计数：`tailPtr += refillCount`；`windowCount += refillCount - allocateCount`；headPtr/tailPtr 按模 6 回绕。
  - 保留位图：`reservedMask = (reservedMask & ~allocatedMask) | refillMask`。
- 可见性：本拍 `io_freeBitmap` 中释放的槽位在上升沿写入窗口，最早下一拍出现在有效 `io_allocateSlot`；窗口满时需等待后续拍出现空间。本拍 `io_allocateCount` 确认的槽位在上升沿退出窗口，其释放最早影响下一拍。
- 复位可见性：异步复位立即置状态，输出组合立即反映初值；复位释放后从初始窗口状态继续。

## 4. 责任边界、行为族与来源

本层责任：管理 16 槽位所有权的可用窗口，按合法 `io_allocateCount` 确认并返回槽位，按 `io_freeBitmap` 回收空闲槽位并在有效 offer 上暴露。不由本 DUT 负责：由 LoadQueueUncache 决定哪些流水 lane 需要分配、执行 s1 排序与 s2 入队条件、压紧 offset 并选择 entry、生成 `freeBitmap` 与 `allocateCount`、保证持有/保留状态与 bitmap 的时序一致、处理 writeback/flush 释放以及复位持续拍数；其他 FreeList 变体（`FreeList`/`FreeList_1`/`FreeList_2`）及其 `empty`/`validCount` 行为不在本次范围；文档中的槽位回收通道（`slot modulo 4`）机制在现成 RTL 中不存在，作为冲突单列。

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明 / 冲突 |
|---|---|---|---|
| G-RESET 复位重建 | 输入文档 `design__freelist.md#合法域、观察与时序`；SV `:402-414`。本层可观察复位后有效 offer。 | FL-RESET | 复位最小持续拍数、活动/积压期间复位取消合同待确认。 |
| G-ALLOC 分配 | 文档 `#微架构行为`；SV `:59-95, 452-466`。按前缀计数交付槽位。 | FL-ALLOC | 文档未声明设计 owner 批准，为主观推断来源。 |
| G-IDLE 空闲保持 | 文档 `#人类可读功能点`；SV 无输入时状态保持。 | FL-IDLE | 无。 |
| G-CAPACITY 容量 | 文档 `#人类可读功能点`；SV `:566-568`。 | FL-CAPACITY | 无 `validCount`/`empty` 输出，容量只从 `canAllocate` 与后续 offer 推断。 |
| G-RETURN 延迟回收 | 文档 `#微架构行为`；SV `:96-112, 416-519`。释放槽位重新进入窗口。 | FL-RETURN | 文档称经回收通道两拍流水；RTL 为位图前缀选择、下一拍可见，见 FL-ORDER。 |
| G-CONGESTION 回收积压 | 文档 `#人类可读功能点`；SV 每拍最多补入 3 个、窗口容量有限。 | FL-CONGESTION | 通道级积压语义不在 RTL 中，仅保留位图剩余槽位不丢失的推断行为。 |
| G-OVERLAP 分配/回收重叠 | 文档 `#人类可读功能点`；SV `reservedMask` 与指针同沿更新 `:452-519`。 | FL-OVERLAP | 无。 |
| G-WRAP 回绕 | 文档 `#人类可读功能点`；SV 非 2 幂窗口 6 与 16 槽池。 | FL-WRAP | 指针 wrap 条件仅在 RTL 中推断。 |
| G-PREFETCH 预分配窗口 | 文档 `#微架构行为`；SV 窗口/新归还延迟。 | FL-PREFETCH | 新归还最早可见拍与文档初始化窗口口径需确认。 |
| G-ORDER 回收顺序 | 文档 `#微架构行为`（slot modulo 4 通道）vs SV `:96-112`（全局升序前缀选择）。 | FL-ORDER | **open 冲突**：两来源不一致，不得据此建立 confirmed oracle。 |

```yaml
kind: design
dut: BitMapFreeList_3
behavior_groups:
  - id: G-RESET
    behavior: "复位重建 16 槽位所有权与预分配窗口，不携带复位前使用者或待回收批次"
    source: "BitMapFreeList_3/design__freelist.md#合法域、观察与时序; BitMapFreeList_3/BitMapFreeList_3.sv#L402-L414"
    responsibility: "本层 BitMapFreeList_3 复位后的有效 offer 与后续分配；复位持续拍数与上层驱动由环境/上层合同承接"
    requirements: [FL-RESET]
  - id: G-ALLOC
    behavior: "合法前缀分配按窗口顺序交付 1..3 个槽位，不重复、不越界"
    source: "BitMapFreeList_3/design__freelist.md#微架构行为; BitMapFreeList_3/BitMapFreeList_3.sv#L59-L95"
    responsibility: "本层 BitMapFreeList_3 分配执行；调用者压紧 offset 与 lane 选择由上层调用约定承接"
    requirements: [FL-ALLOC]
  - id: G-IDLE
    behavior: "无确认分配且无新补入时窗口与有效输出保持不变"
    source: "BitMapFreeList_3/design__freelist.md#人类可读功能点; BitMapFreeList_3/BitMapFreeList_3.sv#L402-L519"
    responsibility: "本层 BitMapFreeList_3 状态保持"
    requirements: [FL-IDLE]
  - id: G-CAPACITY
    behavior: "canAllocate 连续前缀准确表示可用窗口容量，耗尽后不承诺不存在的容量"
    source: "BitMapFreeList_3/design__freelist.md#人类可读功能点; BitMapFreeList_3/BitMapFreeList_3.sv#L566-L568"
    responsibility: "本层 BitMapFreeList_3 容量公开；不提供 validCount/empty"
    requirements: [FL-CAPACITY]
  - id: G-RETURN
    behavior: "已释放槽位经补入窗口后重新可用，不提前、不丢失、不重复"
    source: "BitMapFreeList_3/design__freelist.md#微架构行为; BitMapFreeList_3/BitMapFreeList_3.sv#L96-L112"
    responsibility: "本层 BitMapFreeList_3 回收与再分配；上层保证 freeBitmap 对持有者状态的正确性"
    requirements: [FL-RETURN]
  - id: G-CONGESTION
    behavior: "回收量超过单拍补入能力或窗口容量时，剩余空闲槽位保留到后续拍返回且不丢失"
    source: "BitMapFreeList_3/design__freelist.md#人类可读功能点; BitMapFreeList_3/BitMapFreeList_3.sv#L290-L294"
    responsibility: "本层 BitMapFreeList_3 有界补入与积压保留；文档中的按通道积压由 G-ORDER 单列"
    requirements: [FL-CONGESTION]
  - id: G-OVERLAP
    behavior: "同拍分配与释放/补入分别更新所有权且总量守恒"
    source: "BitMapFreeList_3/design__freelist.md#人类可读功能点; BitMapFreeList_3/BitMapFreeList_3.sv#L452-L519"
    responsibility: "本层 BitMapFreeList_3 同拍状态更新"
    requirements: [FL-OVERLAP]
  - id: G-WRAP
    behavior: "非 2 幂窗口(6)与槽位池(16)多次回绕后仍正确区分槽位生命周期"
    source: "BitMapFreeList_3/design__freelist.md#人类可读功能点; BitMapFreeList_3/BitMapFreeList_3.sv#L69-L95"
    responsibility: "本层 BitMapFreeList_3 指针与槽位编号回绕"
    requirements: [FL-WRAP]
  - id: G-PREFETCH
    behavior: "预分配窗口只暴露已就绪有效 offer；新归还容量不提前可用，不交付陈旧槽位"
    source: "BitMapFreeList_3/design__freelist.md#微架构行为; BitMapFreeList_3/BitMapFreeList_3.sv#L59-L112"
    responsibility: "本层 BitMapFreeList_3 窗口可见性与延迟"
    requirements: [FL-PREFETCH]
  - id: G-ORDER
    behavior: "回收槽位重新进入可分配池的顺序规则（文档通道模型与 RTL 升序前缀模型冲突）"
    source: "BitMapFreeList_3/design__freelist.md#微架构行为; BitMapFreeList_3/BitMapFreeList_3.sv#L96-L112"
    responsibility: "待确认权威合同；当前不作为已确认验收要求"
    requirements: [FL-ORDER]
requirements:
  - id: FL-RESET
    statement: "异步高有效复位重建 16 槽位所有权、预分配窗口与保留位图（allocateWindow=0..5、headPtr=tailPtr=0、windowCount=6、reservedMask=0x3F）；复位期间与释放后初始有效 offer 为 0,1,2 且 canAllocate=111，不保留复位前持有者或待回收批次"
    precondition: "reset 有效；复位期间不依赖分配/释放输入；复位释放后驱动合法 freeBitmap 与 allocateCount（复位最小持续拍数与 warm-up 待确认）"
    observation: "复位期间与释放后采样 io_canAllocate[2:0] 与 io_allocateSlot_0..2；随后驱动分配并跟踪 16 槽位可回收/再分配，确认旧槽位不泄漏"
    timing: "异步复位立即置内部状态并组合反映到输出（SV 402-414, 563-568）；释放后在时钟上升沿更新"
    source: "BitMapFreeList_3/design__freelist.md#合法域、观察与时序; BitMapFreeList_3/BitMapFreeList_3.sv#L402-L414"
    basis: inferred
    next_action: "向设计负责人确认权威基线、复位最小持续拍数（文档候选至少三拍）与活动复位取消合同，再把依据升级为 confirmed"
  - id: FL-ALLOC
    statement: "合法分配拍（allocateCount=k，0<=k<=popcount(canAllocate)）中，有效 offer allocateSlot_rank=allocateWindow[(headPtr+rank) mod 6]（rank<windowCount 且 rank<3）；调用者按压紧 offset 取前 k 个槽位，返回槽位互不重复且在 0..15 内，被确认槽位在同一上升沿退出窗口与 reservedMask"
    precondition: "复位已释放、freeBitmap 满足持有/保留约束；allocateCount <= popcount(canAllocate[2:0])；只使用 canAllocate_rank=1 的 offer"
    observation: "每拍采样 io_canAllocate[2:0] 与有效 io_allocateSlot_0..2；在上升沿后采样更新后的有效前缀与后续分配结果"
    timing: "allocateSlot/canAllocate 由寄存状态组合输出；allocateCount 在下一上升沿推进 headPtr/windowCount/reservedMask（SV 452-466, 563-568）"
    source: "BitMapFreeList_3/design__freelist.md#微架构行为; BitMapFreeList_3/BitMapFreeList_3.sv#L59-L95"
    basis: inferred
    next_action: "取得 owner 批准的设计合同后确认分配顺序与 offset 语义"
  - id: FL-IDLE
    statement: "未确认分配（allocateCount=0）且本拍无新补入（freeBitmap & ~reservedMask 为空或窗口已满 windowCount=6）时，窗口内容、槽位归属与有效输出保持不变"
    precondition: "allocateCount=0 且 freeBitmap 不产生新增有效 refill（refillBitmap=0 或 windowCount=6）；freeBitmap 合法"
    observation: "连续多拍在稳定拍与上升沿后采样的有效 canAllocate/allocateSlot 输出，并检查后续分配仍按原顺序"
    timing: "时钟上升沿更新；无分配/无补入时状态保持"
    source: "BitMapFreeList_3/design__freelist.md#人类可读功能点; BitMapFreeList_3/BitMapFreeList_3.sv#L402-L519"
    basis: inferred
    next_action: "等待权威合同确认状态保持的适用拍数范围"
  - id: FL-CAPACITY
    statement: "io_canAllocate_i = (windowCount > i)（i=0,1,2）且恒为从 bit0 起的连续前缀；耗尽时无有效 offer，补充回收后按模型恢复承诺；本 DUT 不导出 validCount/empty，windowCount 超过 3 的精确占用不能单拍直接观察"
    precondition: "驱动合法 freeBitmap；allocateCount 不超过当前有效前缀数"
    observation: "每拍采样 canAllocate[2:0] 连续前缀及与 allocateSlot 有效性的对应，覆盖余 0/1/2/3 与耗尽边界"
    timing: "canAllocate 随寄存的 windowCount 组合输出，分配/补入在下一上升沿更新"
    source: "BitMapFreeList_3/design__freelist.md#人类可读功能点; BitMapFreeList_3/BitMapFreeList_3.sv#L566-L568"
    basis: inferred
    next_action: "确认权威合同的容量定义；本 DUT 不提供 validCount/empty，完整占用需上层承接或新增观察接口"
  - id: FL-RETURN
    statement: "已持有槽位释放（freeBitmap 对应 bit 变为 1 且该槽位不在 reservedMask 中）后，本拍组合参与补入选择，在窗口有空位时于上升沿写入窗口，下一拍起可作为有效 offer 再分配；在重新成为有效 offer 前不可用，且不丢失、不重复"
    precondition: "被释放槽位确由调用者持有；freeBitmap 与当前持有/保留状态一致；不重复释放；窗口存在空间或后续出现空间"
    observation: "记录释放拍 freeBitmap、后续每拍有效 offer 与分配结果，核对槽位重新出现且仅出现一次"
    timing: "RTL 拍初以 freeBitmap & ~reservedMask 选出最多 allocWidth 个新槽位写入窗口，写入在上升沿生效，下一拍起才可能出现在 allocateSlot；窗口满时需等待后续拍出现空间（SV 96-112, 290-294, 416-519）"
    source: "BitMapFreeList_3/design__freelist.md#微架构行为; BitMapFreeList_3/BitMapFreeList_3.sv#L96-L112"
    basis: inferred
    next_action: "确认释放到可分配的最早拍与文档流水描述差异（见 FL-ORDER）"
  - id: FL-CONGESTION
    statement: "当可补入空闲槽位多于单拍能力（3）或窗口容量不足（6-windowCount）时，未入选槽位保留在 freeBitmap & ~reservedMask 中并在后续拍补入；最终全部释放槽位返回集合与释放集合一致且各返回一次，无丢失、无重复（具体返回顺序见 FL-ORDER open）"
    precondition: "释放多个已持有槽位且窗口可能满/接近满；不重复释放；freeBitmap 合法"
    observation: "跨拍跟踪 freeBitmap、有效 offer 与分配结果，核对完整返回集合与次数"
    timing: "每拍补入数 = min(freeCount, 3, max(0, 6-windowCount))，容量以拍初 windowCount 计算；剩余在后续拍补入（SV 290-294）"
    source: "BitMapFreeList_3/design__freelist.md#人类可读功能点; BitMapFreeList_3/BitMapFreeList_3.sv#L290-L294"
    basis: inferred
    next_action: "确认按通道积压是否属于本 DUT 要求；当前只推断位图积压不丢失"
  - id: FL-OVERLAP
    statement: "同拍发生分配与释放/补入时分别更新所有权：被确认槽位在上升沿退出窗口与 reservedMask，本拍补入槽位在上升沿加入窗口与 reservedMask；同一槽位不会在同拍既被分配又被补回，总量守恒"
    precondition: "分配与释放合法、freeBitmap 与 reservedMask 一致；allocateCount 合法；已分配槽位在下一拍 freeBitmap 中为 0"
    observation: "采样同拍输入 freeBitmap/allocateCount、前后有效 offer 与实际分配结果"
    timing: "refill 使用拍初 reservedMask 与当拍 freeBitmap，容量判定使用拍初 windowCount（不受同拍 allocateCount 影响）；reservedMask=(reservedMask & ~allocatedMask)|refillMask，head/tail/windowCount 同沿更新（SV 452-519）"
    source: "BitMapFreeList_3/design__freelist.md#人类可读功能点; BitMapFreeList_3/BitMapFreeList_3.sv#L452-L519"
    basis: inferred
    next_action: "确认权威合同中同拍新释放槽位是否允许当拍补入、后拍可见的边界及 freeBitmap 更新时序"
  - id: FL-WRAP
    statement: "窗口指针以 6 为模、槽位编号以 16 为模回绕；多轮完整分配/回收后不因非 2 幂回绕产生重复、错序或越界"
    precondition: "连续分配/释放覆盖超过一个窗口及整个槽位池多轮，输入合法"
    observation: "逐次分配结果序列、回绕附近有效前缀与槽位编号范围"
    timing: "headPtr/tailPtr 在上升沿按模 6 推进；窗口读取/写入位置分别为 (headPtr+rank) mod 6 与 (tailPtr+rank) mod 6，须覆盖 5→0 与计数叠加（SV 69-95, 452-459）"
    source: "BitMapFreeList_3/design__freelist.md#人类可读功能点; BitMapFreeList_3/BitMapFreeList_3.sv#L69-L95"
    basis: inferred
    next_action: "取得权威合同后确认回绕顺序判定"
  - id: FL-PREFETCH
    statement: "预分配窗口只暴露已就绪有效 offer；最近拍新归还容量不能当拍作为已就绪容量消费；canAllocate_rank=0 时 allocateSlot_rank 为 don't-care；连续消费与空窗口恢复不交付陈旧槽位；复位后窗口直接满（6 项），无额外 warm-up 拍"
    precondition: "预分配变体；合法 freeBitmap 与 allocateCount 序列，覆盖窗口空/满边界"
    observation: "每拍有效 canAllocate/allocateSlot 与独立窗口账本；单独识别无效 offer 不比较其槽位值"
    timing: "补入在上升沿写入窗口，下一拍起可见；canAllocate 由 windowCount 决定（SV 416-451, 563-568）"
    source: "BitMapFreeList_3/design__freelist.md#微架构行为; BitMapFreeList_3/BitMapFreeList_3.sv#L59-L112"
    basis: inferred
    next_action: "向负责人确认预分配流水初始化窗口口径、reset 后最小等待拍数与文档两拍回收描述的差异"
  - id: FL-ORDER
    statement: "回收槽位重新进入可分配池的顺序规则待确认：输入文档描述按回收通道（slot modulo 4）选定批次优先同通道小编号并按通道追加；现成 RTL 实际按 freeBitmap & ~reservedMask 的全局槽位编号升序前缀选择补入（每拍最多 allocWidth 个）"
    precondition: "乱序释放多个槽位、同通道/多通道混合，窗口存在空位"
    observation: "逐拍记录 freeBitmap 输入、有效 offer 与分配结果；合同确认前只记录现象"
    timing: "文档称通知先登记、下一拍选择、再下一拍可分配；RTL 为拍初组合选择、下一拍窗口可见"
    source: "BitMapFreeList_3/design__freelist.md#微架构行为; BitMapFreeList_3/BitMapFreeList_3.sv#L96-L112"
    basis: open
    next_action: "请设计负责人确认权威 FreeList 合同与基线：若 RTL 升序前缀为要求则修订文档并关闭冲突，否则按缺陷/变更流程处理；确认前 FL-ORDER 不计 PASS"
checkpoints:
  - id: C-RESET
    requirement: FL-RESET
    stimulus: "施加复位（初始复位；活动/积压期间复位按确认后的合同补充，文档候选持续至少三拍待确认），复位释放后驱动合法 freeBitmap 并执行空拍与后续分配"
    observation: "在上升沿与稳定拍采样复位期间/释放后 io_canAllocate[2:0] 与 io_allocateSlot_0..2，并跟踪后续分配事务"
    comparison: "以独立窗口/所有权模型比较初始有效 offer（canAllocate=111，allocateSlot=0,1,2）与顺序并确认旧槽位不泄漏；活动复位与最小拍数在合同确认前不得计为已通过"
  - id: C-ALLOC
    requirement: FL-ALLOC
    stimulus: "在复位后及窗口非空状态，以合法 allocateCount=0/1/2/3 组合分配，覆盖单槽、部分批次、满带宽"
    observation: "每次有效分配前采样 canAllocate/allocateSlot 快照，上升沿后采样新状态并记录被确认槽位身份"
    comparison: "用独立槽位所有权账本按偏移核对返回槽位身份、顺序与唯一性；仅比较 canAllocate_rank=1 的 offer"
  - id: C-IDLE
    requirement: FL-IDLE
    stimulus: "在窗口非空、部分占用或耗尽等状态保持 allocateCount=0 且不提供新释放的多拍空拍（确保 refillBitmap=0 或 windowCount=6）"
    observation: "连续拍采样有效 canAllocate/allocateSlot 输出并与输入快照对齐"
    comparison: "独立模型演化后逐拍比较，确认有效输出与先前 offer 保持一致"
  - id: C-CAPACITY
    requirement: FL-CAPACITY
    stimulus: "从满窗口连续分配到耗尽，覆盖仅余 1/2/3 个的边界与回收后恢复"
    observation: "逐拍采样 canAllocate[2:0]、allocateSlot 有效性与后续分配"
    comparison: "与独立模型窗口占用比较 canAllocate 连续前缀；确认耗尽不承诺容量、恢复后正确重新承诺；不声称直接观察 validCount/empty"
  - id: C-RETURN
    requirement: FL-RETURN
    stimulus: "释放一个或多个已分配槽位并保持窗口有空位，在释放后可分配拍继续分配直到该槽位重新分配"
    observation: "记录释放拍 freeBitmap、随后各拍有效 canAllocate/allocateSlot 与分配结果，跟踪槽位再次分配时刻"
    comparison: "独立延迟回收账本比较槽位重新可用最早拍（释放拍下一拍起可见）、再次分配身份与唯一性"
  - id: C-CONGESTION
    requirement: FL-CONGESTION
    stimulus: "一次或连续释放超过单拍补入能力或窗口临时不足的多个已持有槽位，随后持续合法分配直到全部回收"
    observation: "跨拍采样 freeBitmap、有效 offer 与实际分配结果，逐槽位跟踪"
    comparison: "独立账本核对全部释放槽位最终重新分配且各一次，无丢失、无重复、无未释放槽位出现；顺序判定留给 FL-ORDER"
  - id: C-OVERLAP
    requirement: FL-OVERLAP
    stimulus: "构造同拍分配与释放重叠，覆盖新释放与已选补入同拍、窗口有空/接近满及合法 allocateCount"
    observation: "采样同拍输入 freeBitmap/allocateCount 与前后有效输出及分配结果"
    comparison: "独立模型分别应用分配与补入更新后比较，核对无同拍重复分配/补回且总量守恒"
  - id: C-WRAP
    requirement: FL-WRAP
    stimulus: "多轮分配/释放覆盖整个 16 槽池和窗口 6 指针 5→0 回绕，含一次 2/3 槽位跨界推进"
    observation: "逐次分配结果、有效 offer 与回绕附近 canAllocate"
    comparison: "独立账本核对槽位编号始终在 0..15、窗口顺序按模型回绕，无重复或陈旧槽位交付"
  - id: C-PREFETCH
    requirement: FL-PREFETCH
    stimulus: "覆盖窗口空后恢复、连续满带宽消费、部分批次后满批次，以及释放后下一拍/多拍的有效 offer 观察"
    observation: "每拍有效 canAllocate/allocateSlot；canAllocate_rank=0 的 don't-care 输出不参与比较"
    comparison: "独立窗口账本核对有效 offer 与最早可用拍，确认新归还容量未提前进入 offer 且不交付陈旧槽位"
  - id: C-ORDER
    requirement: FL-ORDER
    stimulus: "权威合同确认后构造乱序释放、同通道/多通道混合与通知同拍场景"
    observation: "在真实输入与有效 offer/分配结果上采样并比较"
    comparison: "合同确认前不定义 expected、不计完成；确认后按权威顺序规则建立独立回收账本并逐身份比较"
```

## 5. 主要风险

1. **文档与 RTL 回收模型冲突**：`design__freelist.md` 描述按 `slot modulo 4` 回收通道、通知登记与两拍流水；现成 SV 只有 `freeBitmap & ~reservedMask` 的全局升序前缀选择，单拍组合选中、下一拍窗口可见。若照抄文档或照抄 RTL 建 expected，会得到错误 oracle；FL-ORDER 保持 open。
2. **版本与批准缺口**：四份输入文档基线互不一致且声明未获设计 owner 批准，不能把文档当已确认独立依据。
3. **合法域耦合**：`freeBitmap` 是电平快照而非释放脉冲，必须准确表示未持有/持有状态；保留（reserved）槽位须保持 1（`FreeList.scala:120` 检查意图），已确认分配槽位必须在下一拍起为 0；否则会重复补入或触发内部不一致。`allocateCount` 必须不超过 `canAllocate` 有效前缀数（`FreeList.scala:117`）；非法请求不计功能覆盖。
4. **非 2 幂回绕**：窗口大小为 6、槽位数为 16；SV 指针用条件减 6 实现回绕，`headPtr + allocateCount` 与 `tailPtr + refillCount` 可能跨界，需要专门覆盖。
5. **观察精度**：只有 3 路 `allocateSlot`/`canAllocate` 是端口可观察；内部窗口/指针/`reservedMask` 不可直接作为 oracle；`canAllocate=0` 的 `allocateSlot` 为 don't-care，不得错误比较。
6. **补入时机与重叠**：拍初 `freeBitmap` 参与补入选择，同拍被分配槽位不清除当拍入选资格之外还需覆盖 `reservedMask` 同沿更新；新归还容量最早下一拍可见；补入容量判定用拍初 `windowCount`，同拍 `allocateCount` 不扩大补入空间。
7. **活动复位与 reset 期间输入**：文档要求“reset 中不发分配/释放、释放后留预分配初始化窗口”；RTL 异步复位直接重建窗口，最小持续拍数和 warm-up 长度需确认。
8. **缺失观察字段与未保留断言**：无 `validCount`/`empty` 端口，无法直接验证完整占用；`XSError` 断言未出现在生成 SV 中，内部不变量只能从端口行为间接推断。
9. **无握手接口**：本 DUT 无 `valid`/`ready`，`freeBitmap`/`allocateCount` 每拍无条件采样，不能按握手协议假设背压、valid 保持或请求取消义务。

## 6. 覆盖目标与退出约定

覆盖目标（依据 runtime defaults 与用户指令；用户未指定不同数值时沿用默认，不自行放宽）：

- 功能覆盖：每个已声明 active 场景必须真实执行独立比较与完成义务；`coverage.py` 正式组按 `guide_doc/ut_coverage.md` 默认 goal 100%（缺报告/未达目标不算完成）。FL-ORDER 在合同确认前为 open，不建立伪造 expected；其场景保持 deferred/gap 并如实报告。
- 原生覆盖：`runtime_options.ut_line_coverage=true`，`ut_native_coverage_thresholds=default`（行/分支/翻转默认 90%），先取得当前签名全量并用 `CoverageInfo` 逐零点复核；`gap` 不得用 `justified` 无依据豁免。
- 观察路径：功能 bin 由真实事务采样并在同一消费路径完成比较；scenario 标签、bin 命中或退出码 0 均不等于功能通过。

退出约定：

- 用户指令（`user_instruction`）要求：构建 `BitMapFreeList_3` 的 Toffee UT 环境、运行仿真、验证功能正确性与覆盖，并报告已验证结果与局限。交付必须包含真实验证结果和限制说明。
- 交付要求与硬件通过分开：已执行且通过独立比较的 active 场景可报告 PASS；真实设计失败保留 FAIL 并归因；未运行、依据不足、open 或覆盖缺口保持 INCOMPLETE/limitation，不写成 PASS。
- 待用户确认事项（不自行编造）：
  1. 权威基线/提交与 owner 批准的设计合同（当前四份文档基线冲突）；
  2. 回收顺序口径：文档 `slot modulo 4` 通道模型与 RTL 全局升序前缀冲突，哪一方是验收要求；
  3. 是否允许以“如实披露未完成范围的报告交付”作为本轮最终退出条件，还是必须达到硬件功能通过；若允许，未确认/未覆盖项将明确列在报告中；
  4. 数值覆盖目标是否沿用默认（功能 100%，原生 90/90/90）以及可接受的残余范围；
  5. 复位最小持续拍数、复位后预分配初始化窗口、`freeBitmap` 相对分配更新的精确时序合同；
  6. 是否需要为完整占用/空状态提供额外观察接口（当前无 `validCount`/`empty`）。

## 7. 来源复核记录

- 核对范围：四份输入文档（`design__freelist.md`、`design__README.md`、`verification__README.md`、`verification__plan.md`）的全部非空物理行（逐行映射见 `docs/spec/verification/BitMapFreeList_3-line-map.md`），以及真实 RTL 快照 `BitMapFreeList_3.sv`、`FreeList.scala`、`LoadQueueUncache.scala`。
- 一致性核对：FL-RESET/ALLOC/IDLE/CAPACITY/RETURN/CONGESTION/OVERLAP/WRAP/PREFETCH 的行为、合法域、观察与时序均能在原文找到候选来源并落到 checkpoint；原文中独立要求（前缀分配与压紧 offset、仅比较有效 offer、无效 offer don't-care、freeBitmap 合法持有域、释放后流水延迟、复位取消旧所有权、Uncache 不可伪造 validCount/empty 等）均已纳入规格或观察精度未证明项。
- 实际修正：补充输入文档行号陈旧说明（`LoadQueueUncache.scala:300`/`FreeList.scala:25` → 当前快照 `311-314`/`24`）；补充文档候选“活动/积压期间复位持续至少三拍”（`design__freelist.md:55`）到 2.1、FL-RESET next_action 与 C-RESET stimulus，仍保持 `open`；确认历史 `results/freelist-initial-02/line-audit.json` 不作当前证据。
- 待确认项：权威基线与 owner 批准；回收顺序（文档 `slot modulo 4` 通道模型 vs RTL 全局升序前缀，FL-ORDER 保持 `open`）；复位最小持续拍数/活动复位取消/warm-up；`freeBitmap` 相对分配更新的精确时序；是否新增完整占用/空状态观察接口；数值覆盖目标与最终退出范围。未确认项保持 `inferred`/`open`，不计 PASS。
