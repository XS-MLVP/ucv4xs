
# BitMapFreeList_3 静态候选审查

## 范围与依据

本轮依据 `UTProject(action="inspect")` 返回的当前 RTL 路径与 SHA-256 盘点，对照 `ut_project/docs/spec/design/BitMapFreeList_3.md` 逐文件审阅 `BitMapFreeList_3/BitMapFreeList_3.sv`、`BitMapFreeList_3/FreeList.scala`、`BitMapFreeList_3/LoadQueueUncache.scala`。动态复核阶段逐项核对候选的合法可达性、独立要求状态及现有原件，引用当前签名全量 `results/20261225T145702Z-9b23b277` 的真实 nodeid 与观察；未取得 confirmed 合同或真实根因证据的候选保持如实状态，不改标签冒充完成。

已应用 `ext/toffee-ut/observation-precision` 方法：核对内部语义宽度（`windowSize=6`、`indexWidth=4`、`countWidth=2`、`windowCount` 3 bit）与导出端口（3 路 `allocateSlot[3:0]`、3 路 `canAllocate`），区分有效前缀内 offer 与 `canAllocate_rank=0` 的 don't-care，并记录生成 RTL 未保留的源码断言。

## 逐源审阅

### BitMapFreeList_3/BitMapFreeList_3.sv

- 复位（402-414）：异步高有效复位置 `allocateWindow_0..5=0..5`、`headPtr=tailPtr=0`、`windowCount=6`、`reservedMask=0x3F`；端口输出组合立即为 `canAllocate=111`、`allocateSlot=0,1,2`。复位分支不采样 `io_freeBitmap`/`io_allocateCount`。
- 窗口读取与回绕（69-95）：`headPtr` 仅 0..5；rank0 恒用 `headPtr`，rank1/rank2 在 `headPtr+rank>=6` 时用 5-bit 差 `[2:0]` 得 0/1，否则直接用和值；`_GEN_0` 的索引 6/7 仅在非法指针下可达。
- 补入选择（96-292）：`refillBitmap=io_freeBitmap & ~reservedMask`；前缀计数每级 2 bit 饱和到 3；rank 0/1/2 选择分别对应前缀计数等于 0/1/2；`refillReq_0/1/2` 等价于 `freeCount>rank && windowCount < 6-rank`，使用拍初 `windowCount`，同拍 `allocateCount` 不扩大补入空间；`refillCount` 为 3 个前缀请求之和。
- 写指针与窗口更新（295-368, 416-451）：`tailPtr` 仅 0..5，rank 0/1/2 写指针为 `tailPtr+rank` 模 6；OHToUInt 对 rank0/1/2 的 16 位 one-hot 转换逐项核对正确（含 bit0/8/12/15 边界）。三个 rank 写指针互异，寄存器更新优先级（rank2>rank1>rank0）在合法前缀请求下不冲突。
- 指针/计数更新（398-401, 452-461）：合法输入下 `headPtr+allocateCount<=8`、`tailPtr+refillCount<=8`，单次减 6 足够完成模 6 回绕；`refillCount<=6-windowCount` 且合法 `allocateCount<=min(windowCount,3)`，故 `windowCount+refillCount-allocateCount` 保持在 0..6，无 3-bit 溢出/下溢。
- 保留位图（462-519）：`allocatedMask` 按 `allocateCount` 前缀门控 rank0/1/2 的 `allocateSlot` 位；`refillMask` 按 `refillReq` 门控三个互斥 one-hot；`reservedMask=(reservedMask & ~allocatedMask)|refillMask`。由于 `refillBitmap` 已用拍初 `reservedMask` 屏蔽窗口内槽位，合法状态下 `allocatedMask` 与 `refillMask` 不相交；被分配槽位当拍仍保留 bit=1 而被屏蔽，下一拍上游将 `freeBitmap` 置 0，不产生同拍重复补入。
- 输出与观察裁剪（563-568）：`canAllocate_0/1/2` 分别为 `windowCount!=0`、`>=2`、`>=3` 的连续前缀；`allocateSlot_rank` 仅在前缀内有效，`canAllocate_rank=0` 时来源窗口位置仍被驱动但属 don't-care。生成 SV 无任何 `assert`，Scala 的 `XSError` 不参与运行时检查。

### BitMapFreeList_3/FreeList.scala

- 类与参数（24-29）：`BitMapFreeList(size, allocWidth)`，`indexWidth=log2Ceil(16)=4`、`countWidth=log2Ceil(4)=2`、`windowSize=2*3=6`；与 SV 端口及寄存器宽度一致。
- 状态初始化（38-49）：窗口初值 0..5、`headPtr=0`、`tailPtr` 初值 flag=true/value=0、`windowCount=6`、`reservedMask=0x3F`；与 SV 复位值一致。
- 读取与容量（50-57）：`readWindow` 通过 `readPtrs(rank).value` 取模 6 位置；`candidateValid(rank)=windowCount>rank`；与 SV 组合输出一致。
- 回收与补入（59-99）：`refillBitmap=freeBitmap & ~reservedMask`；前缀计数饱和到 `allocWidth=3`；`refillSlotOH` 按前缀计数等于 rank 选槽；`refillReq(rank)=prefixCounts.last.last>rank && windowCount<6-rank`；写窗口使用 `tailPtr+rank` 并仅在 `refillReq(rank)` 时写；与 SV 逻辑一致。
- 同拍更新（100-110）：`headPtr+allocateCount`、`tailPtr+refillCount`、`windowCount+refillCount-allocateCount`；`allocatedMask` 按 `allocateCount>rank` 门控 `UIntToOH(candidates(rank))`；`refillMask` 按 `refillReq` 门控；与 SV 一致。
- 内部不变量（112-122）：7 条 `XSError` 检查前缀有效、`allocateCount<=PopCount(candidateValid)`、`windowCount<=windowSize`、指针距离等于 `windowCount`、`reservedMask & ~freeBitmap` 为空、`cachedMask==reservedMask`、缓存项不重复且不越界。当前生成的 `BitMapFreeList_3.sv` 不含对应断言，故这些性质只能通过端口行为间接检验。

### BitMapFreeList_3/LoadQueueUncache.scala

- 实例与位图驱动（308-315）：以 `size=LoadUncacheBufferSize`、`allocWidth=LoadPipelineWidth` 实例化；`freeList.io.freeBitmap := ~allocated.asUInt`，其中 `allocated(i)=entries(i).io.allocated`，`UncacheEntry.io.allocated := req_valid`（175）。条目在 `io.req.valid` 的上升沿置 `req_valid=1`，与 freelist 清 `reservedMask` 同沿；下一拍起该槽位 `freeBitmap` 为 0，符合合法域时序。
- 分配确认与合法前缀（368-377）：`allocateCount := PopCount(s2_enqValidVec)`；每 lane 的 `offset = PopCount(s2_enqueue.take(w))`，`s2_enqValidVec(w)=s2_enqueue(w) && canAllocate(offset)`，`s2_enqIndexVec(w)=allocateSlot(offset)`。在 `LoadPipelineWidth=3` 下 offset 为 0..2，不越出 `canAllocate[2:0]`；`canAllocate` 为连续前缀，故有效 lane 在压紧顺序上连续，`allocateCount<=PopCount(canAllocate)`；`canAllocate`/`allocateSlot` 仅依赖寄存状态，无组合环。
- 条目写入与写回/刷新（98-113, 408-416）：`s2_enqValidVec(w)` 与索引匹配时置 `e.io.req.valid`；已持有条目 `req_valid=1` 使 `allocated` 保持 1，直到 flush 或 writeback 清 0，之后槽位才重新出现在 `freeBitmap` 中。未发现同一拍对同一槽位既分配又释放的合法路径。

## 静态候选

以下候选逐项记录动态复核后的状态：缺少独立权威判据的项保持 `unconfirmed` 并说明缺失与下一实验；属本层责任域之外的项标 `out-of-domain` 并写明独立依据与承接范围；当前无候选达到 `rtl` 根因确认条件。

```yaml
kind: static_review
dut: BitMapFreeList_3
sources:
  - path: BitMapFreeList_3/BitMapFreeList_3.sv
    review: "已逐项审阅复位(402-414)、窗口读取与模6回绕(69-95)、refillBitmap与前缀选择(96-292)、写指针与窗口更新(295-368,416-451)、head/tail/windowCount更新(398-401,452-461)、reservedMask与allocatedMask/refillMask(462-519)、canAllocate/allocateSlot输出(563-568)。合法域下宽度与回绕一致；生成SV无XSError断言。"
  - path: BitMapFreeList_3/FreeList.scala
    review: "已审阅BitMapFreeList类参数(24-29)、RegInit状态(38-49)、readWindow与candidateValid(50-57)、refillBitmap与前缀饱和选择(59-99)、同拍状态更新(100-110)及7条XSError内部不变量(112-122)。Chisel逻辑与生成SV对应；XSError未出现在生成RTL中。"
  - path: BitMapFreeList_3/LoadQueueUncache.scala
    review: "已审阅BitMapFreeList实例与freeBitmap=~allocated驱动(308-315)、UncacheEntry allocated/req_valid时序(98-113,175)、allocateCount与offset压紧分配(368-377)及条目写入(408-416)。LoadPipelineWidth=3下offset范围0..2，canAllocate前缀保证allocateCount合法，无组合环。"
candidates:
  - id: S-RESET-1
    source: BitMapFreeList_3/BitMapFreeList_3.sv
    line: 402
    hypothesis: "RTL仅以异步复位直接重建满窗口状态，未编码复位最小持续拍数或释放后warm-up拍数；若文档候选要求活动/积压期间复位至少三拍并保留预分配初始化窗口，则复位取消与初始化时序可能与文档合同不一致。"
    status: unconfirmed
    evidence: "复核依据：权威复位持续拍数、活动/积压复位取消与复位后 warm-up/预分配初始化窗口合同仍未获得设计 owner 确认（FL-RESET/FL-PREFETCH 保持 open，验证规格 S-RESET-ACTIVE 为 deferred、矩阵为 gap），故不能建立 confirmed 判据。现有动态证据：当前签名全量 results/20261225T145702Z-9b23b277 的 tests/test_api_functional.py::test_reset_init_clears_old_ownership（S-RESET-INIT）在已持有 9 槽（含槽位>=6）后施加单拍异步复位，实测复位输出 canAllocate=7（111）、有效 offer={0,1,2}，随后 16 槽全部分配且无旧所有权泄漏；该观察支持单拍复位立即重建初态，但未覆盖文档候选的复位持续至少三拍、积压期间复位取消和 warm-up 口径。缺失项：权威复位合同与活动/积压复位定向对照；下一实验：合同确认后在持有/积压状态施加 1/2/3 拍复位，逐拍记录复位释放后有效 offer 与后续分配身份，与确认后的独立 expected 比较。承接方：设计负责人/用户。"
  - id: S-ORDER-1
    source: BitMapFreeList_3/BitMapFreeList_3.sv
    line: 96
    hypothesis: "回收槽位补入顺序由refillBitmap全局槽位编号升序前缀选择决定(每拍最多3个)，而输入文档design__freelist.md描述slot modulo 4回收通道顺序；若文档为权威合同，则乱序释放后的重新分配顺序与文档不一致。"
    status: unconfirmed
    evidence: "复核依据：FL-ORDER 仍为 open，design__freelist.md 的 slot modulo 4 回收通道顺序与 BitMapFreeList_3/BitMapFreeList_3.sv:96-112 的 freeBitmap&~reservedMask 全局升序前缀选择（每拍最多 3 个）两份来源冲突，无权威合同，验证规格 S-ORDER-RECLAIM 为 deferred、矩阵为 gap，不能建立 confirmed oracle。现有动态证据：当前签名全量 results/20261225T145702Z-9b23b277 的 tests/test_api_functional.py::test_congest_multi_release_backlog_set_conservation（释放 [0,1,2,3,4]）与 tests/test_api_functional.py::test_congest_multi_release_window_space_backlog（释放 sorted(held)）均由独立账本完成集合守恒/各返回一次比较并 PASS，但多槽补入顺序在 FL-ORDER open 下被记为 unknown 不比较，且已运行的释放集合都是升序，未覆盖乱序释放/同通道混合。缺失项：权威回收顺序合同及乱序/同通道混合动态对照；下一实验：负责人裁定顺序口径后，在窗口有空位时乱序释放多槽并逐拍记录有效 offer 与分配结果，按裁定规则建立独立比较。承接方：设计负责人/用户。"
  - id: S-ASSERT-1
    source: BitMapFreeList_3/FreeList.scala
    line: 116
    hypothesis: "FreeList.scala的7条XSError内部一致性断言未保留在生成BitMapFreeList_3.sv中，若出现窗口指针/计数不一致、reservedMask与缓存项不一致或非法allocateCount/freeBitmap，生成RTL不会报错而会静默输出错误offer或丢失槽位。"
    status: out-of-domain
    evidence: "独立依据：本轮核对源码，FreeList.scala:116-122 的 7 条 XSError 内部一致性检查未保留在生成 BitMapFreeList_3/BitMapFreeList_3.sv 中（生成 SV 无 assert，与设计规格第 25 行/OBS-ASSERT 一致）；设计规格 2.3 与 OBS-ASSERT 明确：非法 allocateCount（超过 popcount(canAllocate)）、释放未持有/重复释放槽位、对保留槽位制造不一致 0 属于非法输入域，仅可作端口压力/负对照、不计功能覆盖；生成 RTL 未保留/启用断言，内部不变量证据若需要须由设计/构建方提供保留断言的构建或独立性质。承接范围：XSError/断言保留属设计/构建侧义务，本 UT 层只验证合法输入下的端口行为（当前签名全量 results/20261225T145702Z-9b23b277 39 用例 PASS、10/10 正式功能组 100%）；内部不一致若在合法输入下发生会由独立账本在端口比较中暴露，但缺失断言本身不是端口可观察行为，非法域压力不能作为功能正确性证据。"
```

## 后续实验

本轮动态复核未新增仿真：现有签名全量 `results/20261225T145702Z-9b23b277` 已提供 S-RESET-1 的单拍活动复位观察与 S-ORDER-1 的多槽集合守恒观察，二者缺少的是设计 owner 对权威基线、复位持续拍数/warm-up 与回收顺序合同的确认，不能靠额外全量或改标签消除。合同确认后需补：1) 持有/积压状态施加 1/2/3 拍复位的定向对照；2) 窗口有空位时乱序释放/同通道混合释放的逐拍 offer 与分配记录，并按确认后的顺序规则建立独立比较。S-ASSERT-1 已按独立依据归为 `out-of-domain`（非法输入域与生成 RTL 未保留断言），其断言保留/内部不变量证据由设计/构建方承接。所有未取得 confirmed 独立判据或真实根因证据的项保持未确认/出域，不计为已确认缺陷或已通过。
