
# BitMapFreeList_1 验证规格

## 行为划分与硬件事务合同

本规格面向真实 RTL 顶层 `BitMapFreeList_1`（`size=56`、`allocWidth=3`、`windowSize=6`、`indexWidth=6`、`countWidth=2`），只描述本层可观察的端口事务，不把上层 `LoadQueueRAW` 的整机行为当作本层观察。

- **上游接口角色**：单元测试代驱 `LoadQueueRAW` 的上游接口角色，仅在上升沿前稳定驱动 DUT 的输入端口 `io_freeBitmap[55:0]` 与 `io_allocateCount[1:0]`。`io_freeBitmap` 表示各槽位当前空闲（上层以 `~allocated.asUInt` 驱动）；`io_allocateCount` 表示本拍在上升沿确认消费的有效前缀候选数（上层以 `PopCount(acceptedVec)` 驱动，稀疏 lane 已压紧为连续接受前缀）。单元测试代驱只承担接口角色，不证明上层 `allocated` 生命周期、enqueue 接受、撤销或 `lqFull` 策略。
- **握手/采样语义**：本 DUT 没有 `valid/ready` 握手、没有输出背压输入、没有 `flush/redirect/cancel` 端口，也没有错误/状态输出端口。`io_allocateCount` 是上升沿采样的单周期输入；`io_freeBitmap` 在上升沿参与重填采样；`io_canAllocate_0..2` 与 `io_allocateSlot_0..2` 是仅由寄存器状态产生的同拍组合输出，不组合依赖当拍 `io_freeBitmap`/`io_allocateCount`。`reset` 为异步高有效复位。
- **接收端观察**：接收端为上层 `LoadQueueRAW` 的 enqueue 消费接口角色（按压紧 offset 读取 `canAllocate`/`allocateSlot`），在本层由独立 checker 在输入稳定相位（上升沿前）与上升沿后被动采样 `io_canAllocate_0..2`、`io_allocateSlot_0..2`；`io_canAllocate=0` 的 rank 槽号为 don't-care，不比较数据。输出 `allocateSlot` 的有效值为 0..55 的槽位编号。
- **前态与生效条件**：复位后初态窗口为 `[0,1,2,3,4,5]`、`headPtr=0`、`tailPtr=0`、`windowCount=6`、`reservedMask=0x3F`；重填资格由拍初 `windowCount` 与当拍 `freeBitmap & ~reservedMask` 的饱和前缀数决定，在上升沿写入并更新指针/计数/保留位图，下一拍输出可见。合法域要求仍被窗口保留的槽位在 `freeBitmap` 中保持 1、已分配槽位为 0、`allocateCount` 取 0..min(`windowCount`,3) 且不超过 `PopCount(canAllocate)`，复位释放时 `freeBitmap[5:0]=6'h3F`。
- **独立预期来源**：全部要求为 `inferred` 或 `open`（`document_mode=derive`，无经批准的独立设计规格）；expected 由独立窗口/FIFO/所有权账本模型与合法域合同给出，不读取 DUT 内部寄存器或输出反推答案。当前阶段尚未执行仿真，所有 planned 场景只表示计划，不表示 PASS。

## 类别 × 结果域矩阵

| 行为族 / 场景类 × 结果域 | 正常完成 | 容量/边界 | 重填/时序 | 复位 | 非法/未确认 |
|---|---|---|---|---|---|
| G-RESET（S-RESET-BASIC、S-RESET-MID） | planned：复位后 [0,1,2]/111 与无旧状态 | planned：0x3F 与全空闲两种合法初态；复位前不同历史 | na：复位不产生重填事务 | planned：冷复位与异步在途复位 | out-of-domain：复位期间分配/释放事务被合法域禁止 |
| G-ALLOC（S-ALLOC-ORDER-SEQ、S-ALLOC-ORDER-TIMING、S-PREFIX-EDGE、S-IDLE-HOLD） | planned：FIFO 顺序交付 0..55 | planned：windowCount 0..6、仅余 1/2、饱和 4/5/6、无效 rank don't-care | planned：同拍组合输出与上升沿消费；空拍保持 | na：复位不改变 alloc 顺序合同（由 G-RESET 单列） | out-of-domain：allocateCount 超有效前缀属非法域；握手/背压/取消无端口 |
| G-REFILL（S-REFILL-ORDER、S-REFILL-LATENCY） | planned：最低编号未保留空闲槽位升序追加 | planned：1/2/3/≥4 候选、低/高/非连续编号、空窗全空闲 | planned：拍初资格、一拍可见、同拍释放不立即入候选 | na：复位后重填源由 G-RESET 与合法初态约束 | out-of-domain：非法 freeBitmap 与保留位冲突属非法域 |
| G-CAPACITY（S-CAPACITY-DRAIN） | planned：有效候选数=min(windowCount,3) | planned：耗尽、仅余 1/2、释放 1/2/全部恢复 | planned：恢复受一拍重填延迟约束 | na：容量恢复历史不含复位 | na：DUT 无错误/故障响应端口 |
| G-OWNERSHIP（S-OWNERSHIP-ROUNDS、S-LEGAL-DOMAIN-GUARD） | planned：每次交付唯一且当时空闲未保留 | planned：≥2 轮全 56 槽位、55→0 与模 6 回绕 | planned：释放→一拍重填→再交付 | na：所有权历史由复位重建（G-RESET 单列） | out-of-domain：导出 SV 移除 XSError，非法输入不作正常功能反例 |
| G-SPEC-BASIS（S-SPEC-CONFLICT-DEFERRED、S-OLD-BASELINE-OOD） | gap：缺独立批准规格，无法确认预期语义 | gap：缺独立批准规格 | gap：缺独立批准规格 | gap：缺独立批准规格 | out-of-domain：旧基线延迟回收/validCount/empty 在当前端口不存在 |

矩阵中未出现「其他」兜底；新增行为族或结果域时必须重新分类并同步实现与一致性自检。G-SPEC-BASIS 的四个结果域在独立规格确认前保持 gap，不计入通过信用。

## 等价类与区分性样本

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/nodeid | 状态 |
|---|---|---|---|---|---|
| S-RESET-BASIC | 复位期间无事务；释放前 freeBitmap[5:0]=6'h3F 或全空闲 | 冷复位初态，与在途复位拆开 | 正确输出 [0,1,2]/111 且无旧状态；错误实现保留旧窗口或指针 | 后续测试断言；当前无 nodeid | planned |
| S-RESET-MID | 先以合法消费推进窗口，再在上升沿间异步拉高 reset | 异步复位清除非初态历史 | 复位立即恢复初态；错误实现等待时钟沿或残留 headPtr/reserved | 后续测试断言；当前无 nodeid | planned |
| S-ALLOC-ORDER-SEQ | 全空闲 freeBitmap；合法 allocateCount=1/2/3 连续消费 | 顺序与指针模 6 回绕合并；与混合重填拆开 | 正确按 0..55 FIFO 无重复遗漏；错误实现跳槽、重复或越界 56..63 | 后续测试断言；当前无 nodeid | planned |
| S-ALLOC-ORDER-TIMING | 窗口非空；同拍改变 freeBitmap/allocateCount 后过上升沿 | 组合输出 vs 上升沿采样单独拆分 | 同拍输出不随输入变化、下一拍才推进；错误实现组合穿透或漏采 | 后续测试断言；当前无 nodeid | planned |
| S-PREFIX-EDGE | 模型 windowCount=0..6；合法 allocateCount 含 0 与上限 | 前缀有效位与饱和盲区单列 | 正确 canAllocate=windowCount>rank；错误实现非连续前缀或把饱和当精确计数 | 后续测试断言；当前无 nodeid | planned |
| S-IDLE-HOLD | allocateCount=0 且拍初 refillReq 全假（满窗或无重填源） | 无消费无重填的保持语义 | 正确输出与模型状态保持；错误实现自发重填或状态漂移 | 后续测试断言；当前无 nodeid | planned |
| S-REFILL-ORDER | 拍初有空位；合法 freeBitmap 含 1/2/3/≥4 候选、低/高/非连续、空窗全空闲 | 升序选择与去重边界合并，时序另列 | 正确按最低编号未保留空闲追加且不重复保留；错误实现选错顺序或重复保留 | 后续测试断言；当前无 nodeid | planned |
| S-REFILL-LATENCY | 拍初 windowCount=0/4/5/6 与 allocateCount、新释放位组合 | 拍初资格与一拍可见性单独拆分 | 正确新释放项下一拍可见、满窗同拍不追加；错误实现同拍可见或资格用当拍 allocateCount | 后续测试断言；当前无 nodeid | planned |
| S-CAPACITY-DRAIN | 全空闲分配 56 槽位至耗尽，再释放 1/2/全部恢复 | 耗尽与恢复边界单列 | 正确耗尽时 000 且无虚假容量、恢复符合一拍延迟；错误实现越界或提前恢复 | 后续测试断言；当前无 nodeid | planned |
| S-OWNERSHIP-ROUNDS | ≥2 轮全 56 槽位交错分配/释放/重填，覆盖 0/5/6/55 与模 6 回绕 | 多轮身份与保留不变量单列 | 正确每槽位每轮恰好交付/归还一次；错误实现重复交付、丢失或越界 | 后续测试断言；当前无 nodeid | planned |
| S-LEGAL-DOMAIN-GUARD | 所有 active 场景输入按 producer 合法域生成并记录 | 合法域断言与独立模型输入对账 | 正确输入满足保留为 1/已分配为 0/allocateCount 不超前缀；错误生成被断言拦截 | 后续测试断言；当前无 nodeid | planned |
| S-ILLEGAL-PROBE-EXCLUDED | 不生成非法输入功能样本 | 非法域不在正常功能合同内 | 无功能预期；导出 SV 不拦截非法输入 | 不适用 | out-of-domain |
| S-SPEC-CONFLICT-DEFERRED | 不构造功能通过样本，仅保留文档与 RTL 对照 | 缺独立批准规格 | 无法区分正确与代表性错误预期 | 不适用（待设计 owner） | deferred |
| S-OLD-BASELINE-OOD | 不激励旧基线回收通道/validCount/empty | 当前 RTL 无对应端口 | 无当前 DUT 预期；不产生覆盖信用 | 不适用 | out-of-domain |

## 规划的结构化合同

```yaml
kind: verification
dut: BitMapFreeList_1
behavior_matrix:
  - scenario: S-RESET-BASIC
    outcome: 正常完成：复位释放后输出 allocateSlot=[0,1,2] 与 canAllocate=111 且无旧状态
    status: planned
  - scenario: S-RESET-MID
    outcome: 正常完成：在途异步复位清除旧窗口/指针/保留状态
    status: planned
  - scenario: S-ALLOC-ORDER-SEQ
    outcome: 正常完成：全空闲下 FIFO 顺序交付 0..55 并覆盖指针模 6 回绕
    status: planned
  - scenario: S-ALLOC-ORDER-TIMING
    outcome: 重填/时序：同拍输出仅依赖寄存器、allocateCount 上升沿采样后下一拍生效
    status: planned
  - scenario: S-ALLOC-ORDER-TIMING
    outcome: 握手/背压/取消结果域
    status: na
    reason: DUT 无 valid/ready 握手、无背压输入、无 flush/redirect/cancel 端口（BitMapFreeList_1.sv L46-L57）；消费仅由上升沿采样 io_allocateCount 表达
  - scenario: S-PREFIX-EDGE
    outcome: 容量/边界：canAllocate 连续前缀等于 windowCount>rank，覆盖 windowCount=0..6 与无效 rank don't-care
    status: planned
  - scenario: S-IDLE-HOLD
    outcome: 重填/时序：无消费无重填时输出与模型状态保持
    status: planned
  - scenario: S-REFILL-ORDER
    outcome: 正常完成：最低编号未保留空闲槽位按序追加且不重复保留
    status: planned
  - scenario: S-REFILL-LATENCY
    outcome: 重填/时序：拍初 windowCount 决定资格，新释放项一拍后可见，满窗同拍不追加
    status: planned
  - scenario: S-CAPACITY-DRAIN
    outcome: 容量/边界：耗尽时 canAllocate=000，仅余 1/2 与释放恢复符合模型
    status: planned
  - scenario: S-OWNERSHIP-ROUNDS
    outcome: 正常完成：多轮全 56 槽位交付唯一、无重复/丢失/越界且保留不变量成立
    status: planned
  - scenario: S-LEGAL-DOMAIN-GUARD
    outcome: 合法域边界：所有输入满足 producer 合法域并通过独立模型对账
    status: planned
  - scenario: S-LEGAL-DOMAIN-GUARD
    outcome: 错误/故障响应结果域
    status: na
    reason: DUT 无异常或错误响应端口，导出 SV 移除 XSError 断言（全文无 XSError/assert）；无 fault 结果域可观察
  - scenario: S-ILLEGAL-PROBE-EXCLUDED
    outcome: 非法输入行为
    status: out-of-domain
    reason: 导出 SV 无 XSError 断言且合法域由 LoadQueueRAW producer 与测试生成器保证；非法探针不作为正常功能反例，承接方为上层 LoadQueueRAW producer 与后续独立合同；当前不纳入通过信用
  - scenario: S-SPEC-CONFLICT-DEFERRED
    outcome: 独立设计规格冲突与未决预期语义
    status: gap
    reason: 缺与当前 RTL 版本一致的经批准独立设计规格（document_mode=derive、input_inventory.documents={}，design__README.md 自述未获设计 owner 批准）；需设计 owner 提供批准规格或确认当前 RTL 语义后补定向比较，当前无法判定通过或失败
  - scenario: S-OLD-BASELINE-OOD
    outcome: 旧基线延迟回收通道/validCount/empty 结果域
    status: out-of-domain
    reason: 当前 BitMapFreeList_1 端口表与实现不存在回收通道、validCount 或 empty（BitMapFreeList_1.sv L46-L57、FreeList.scala L24-L123）；旧基线行为属出本层范围，承接方为设计 owner/需求确认，不产生当前 DUT 覆盖信用
scenarios:
  - id: S-RESET-BASIC
    requirement: R-RESET
    stimulus: "上游代驱（LoadQueueRAW 复位与空闲位图接口角色，仅驱动 DUT 端口）在 reset=1 期间保持 io_freeBitmap 稳定且不提交分配事务；释放前分别设置两种合法初态 io_freeBitmap[55:0]=56'h0000_0000_0000_3F（仅保留槽位 0..5 空闲）与 56'hFFFF_FFFF_FFFF_FF（全部空闲），并保持 io_allocateCount=0。reset 为异步高有效；reset 拉低后在输入稳定相位（上升沿前）及上升沿后采样输出。本 DUT 无 valid/ready 握手，io_allocateCount 为上升沿采样输入，io_canAllocate/io_allocateSlot 为同拍组合输出。"
    expected: "复位释放后 io_canAllocate_0..2=3'b111，io_allocateSlot_0..2 依次为 6'd0、6'd1、6'd2；无旧窗口或旧保留状态残留；同一拍内改变 io_freeBitmap/io_allocateCount 不改变当拍组合输出。"
    oracle: "独立复位常量与窗口模型（初态 [0,1,2,3,4,5]/headPtr=0/tailPtr=0/windowCount=6/reservedMask=0x3F 为 FreeList.scala L40-L49 的 inferred 候选）；不读取 DUT 内部寄存器。"
    completion: "两种合法 freeBitmap 初态各完成一次复位序列，复位释放后至少连续 2 个上升沿采样并逐拍与模型比较，无未偿还分配事务；两种初态均覆盖才完成。"
    status: active
  - id: S-RESET-MID
    requirement: R-RESET
    stimulus: "先以合法输入将窗口推进到非初态（例如复位释放后消费 2 个槽位使 headPtr=2、windowCount=4，或消费 3 个槽位后窗口为 [3,4,5]），在两次上升沿之间（无时钟沿）异步拉高 reset；reset 保持至少 1 个周期后释放，释放前将 io_freeBitmap 恢复合法初态（窗口保留槽位 0..5 为 1、已分配位为 0），io_allocateCount=0。"
    expected: "异步复位立即（不等待上升沿）将输出恢复为 io_canAllocate_0..2=3'b111、io_allocateSlot_0..2={0,1,2}；释放后无旧窗口、旧指针或旧保留位残留，后续合法分配从槽位 0 开始。"
    oracle: "独立复位/窗口模型（inferred 初态常量）；不读取 DUT 内部寄存器。"
    completion: "至少 2 个不同非初态历史（消费 2 次与消费 3 次后）在异步复位前、复位期间与释放后采样并比较；复位后再消费 1 拍确认从槽位 0 开始且无旧状态残留。"
    status: active
  - id: S-ALLOC-ORDER-SEQ
    requirement: R-ALLOC-ORDER
    stimulus: "复位释放后 io_freeBitmap 保持全 56 位为 1；上游代驱在上升沿前稳定施加合法 io_allocateCount 序列，覆盖单拍满带宽 3、部分 2/1 及跨 6 槽窗口回绕的连续拍（如连续 3 消费 18 拍耗尽 54，再以 1/2 收尾）。每拍上升沿采样 io_allocateCount；接收端接口角色（上层 enqueue 消费方）由本层 checker 在同拍稳定相位及上升沿后采样 io_allocateSlot_0..2 与 io_canAllocate_0..2。无 valid/ready 握手。"
    expected: "有效 rank（io_canAllocate_rank=1）的 io_allocateSlot_rank 依次等于 0,1,2,...,55 的 FIFO 顺序，无重复、无遗漏、无 56..63 越界；每拍消费 allocateCount 个前缀候选，下一拍输出反映推进后的 headPtr；headPtr 在模 6 窗口上回绕，覆盖非 2 幂 56 边界。"
    oracle: "独立窗口/FIFO 模型（按入窗顺序与 allocateCount 消费维护 head/tail/count，不读取 DUT 内部）。"
    completion: "独立模型账本中全部 56 个槽位被逐一交付并比较，headPtr 至少完成一次模 6 回绕；结束时模型无未偿还候选、无重复交付。"
    status: active
  - id: S-ALLOC-ORDER-TIMING
    requirement: R-ALLOC-ORDER
    stimulus: "在合法稳态（窗口非空）于上升沿前稳定相位采样输出快照；随后在同一拍内（下一个上升沿前）改变 io_freeBitmap 与 io_allocateCount（保持合法域），再次采样输出；在上升沿让 io_allocateCount 生效后采样下一拍输出。覆盖 allocateCount=0/1/2/3 与 freeBitmap 变化。"
    expected: "同拍内改变输入不改变 io_canAllocate/io_allocateSlot（组合输出仅依赖寄存器状态）；上升沿后输出才按 allocateCount 推进与重填合同更新；无输入到输出的组合穿透，无额外输出通道。"
    oracle: "独立窗口模型与同拍/跨拍时序合同（输入在上升沿采样、输出组合于寄存器状态）。"
    completion: "至少覆盖 3 组（输入变化-上升沿-下一拍）成对采样，记录同拍输出不变且下一拍与模型一致；无未声明组合路径。"
    status: active
  - id: S-PREFIX-EDGE
    requirement: R-ALLOC-PREFIX
    stimulus: "通过合法消费序列构造独立模型 windowCount=0..6 七种状态（0 为耗尽；1/2 仅余 1/2；3/4/5/6 为半满至满窗），在每个状态施加合法 io_allocateCount ∈ 0..min(windowCount,3)（含 0 与最大合法值），输入稳定后采样 io_canAllocate_0..2 与 io_allocateSlot_0..2；io_canAllocate=0 的 rank 按 don't-care 不比较槽号。"
    expected: "io_canAllocate 为从 rank0 起的连续前缀，等于 (windowCount > rank) 对 rank 0..2；有效候选数等于 min(windowCount,3)；windowCount∈{3,4,5,6} 时输出均为 111（饱和盲区，由独立模型精确计数并结合后续序列区分）；io_canAllocate=0 的 rank 槽号不比较；allocateCount 不超前缀。"
    oracle: "独立窗口计数模型（windowCount 4/5/6 由消费/重填历史计算，不依赖 DUT 输出反推）。"
    completion: "七个 windowCount 状态均被到达并采样，每个状态至少一次合法 allocateCount（含 0 与上限）；所有有效 rank 与模型比较，无效 rank 记为 don't-care；后续序列将模型计数推进到 0 以闭合饱和盲区。"
    status: active
  - id: S-IDLE-HOLD
    requirement: R-ALLOC-IDLE
    stimulus: "构造两类合法无消费无重填前态：(a) windowCount=6（满窗，拍初空间不足使 refillReq 全假）且 io_freeBitmap 合法；(b) windowCount∈0..5 但 refillBitmap=io_freeBitmap & ~reservedMask=0（所有未保留槽位均已分配，无重填源）。两类前态均保持 io_allocateCount=0 至少 2 个连续上升沿，io_freeBitmap 保持稳定合法；每拍在稳定相位采样 io_canAllocate/io_allocateSlot。"
    expected: "两类前态下连续空拍前后输出候选与有效前缀保持不变，独立模型状态（窗口内容/headPtr/tailPtr/windowCount/reservedMask）保持；不出现自发重填或候选变化。"
    oracle: "独立窗口模型（按拍初 windowCount 与 refillBitmap 判定 refillCount=0）。"
    completion: "(a) 满窗空拍与 (b) 耗尽空拍各覆盖至少 2 个连续空拍并逐拍比较；空拍后接一次合法消费确认状态未漂移。"
    status: active
  - id: S-REFILL-ORDER
    requirement: R-REFILL
    stimulus: "复位后先合法消费使窗口出现空位（拍初 windowCount<6），通过上层接口角色释放已分配槽位（io_freeBitmap 对应位置 1，仍被窗口保留的槽位保持 1）；覆盖未保留空闲集合大小 1/2/3/≥4、编号分布低（0..5）/高（50..55）/非连续混合，以及空窗口时全 56 位空闲。每拍在上升沿前稳定输入，上升沿后采样 io_allocateSlot/io_canAllocate，继续消费直到重填项进入有效前缀。"
    expected: "重填按槽位编号升序选取最多 3 个未被 reservedMask 保留的空闲槽位，依次追加到 tailPtr+rank (mod 6)，并更新 tailPtr/windowCount/reservedMask；窗口内仍保留槽位（即使 freeBitmap=1）不被重复选中；后续有效 allocateSlot 序列与独立模型一致，无重复、无丢失、不覆盖仍保留项。"
    oracle: "独立集合/FIFO 窗口模型（refillBitmap=freeBitmap & ~reservedMask 与升序前缀选择为 inferred 合同）；不读取 DUT 内部。"
    completion: "覆盖 ≥1、2、3、≥4 个空闲候选、低/高/非连续编号及空窗口全空闲边界；每个重填批次后消费完新增候选并与模型逐一比较，模型账本闭合无剩余预测项。"
    status: active
  - id: S-REFILL-LATENCY
    requirement: R-REFILL-LATENCY
    stimulus: "针对拍初 windowCount 与 allocateCount/freeBitmap 的边界组合做定向时序序列：(a) 空窗或部分窗下本拍新释放 freeBitmap 位（此前为 0 本拍置 1）且 allocateCount=0；(b) 满窗 windowCount=6、allocateCount=3 且存在未保留空闲槽位；(c) windowCount=5、allocateCount=1 且存在 1 个未保留空闲槽位；(d) windowCount=4 且存在至少 2 个未保留空闲槽位。每拍在输入稳定相位记录 freeBitmap/allocateCount，在上升沿后及下一拍采样输出。"
    expected: "(a) 新释放槽位本拍不出现在有效候选中，最早下一拍可见；(b) 拍初 windowCount=6 时本拍 refillReq 全假（即使 allocateCount 释放窗口），下一拍才追加；(c) windowCount=5 时仅 rank0 可重填（5<6 真、5<5 假），追加 1 项后下一拍 windowCount=5；(d) windowCount=4 时 rank0/rank1 可重填（4<6、4<5 真，4<4 假），追加 2 项；重填资格由拍初 windowCount 与饱和空闲前缀数决定，新释放项不立即进入候选。"
    oracle: "独立时序/窗口模型（refillReq(rank)=(min(未保留空闲数,3)>rank)&&(windowCount<6-rank)，一拍寄存延迟，inferred 合同）。"
    completion: "四类边界组合均采样并比较：输入稳定相位记录、上升沿后与下一拍输出；模型预测的新释放项首次可见拍与 DUT 一致，无同拍穿透；每类至少覆盖一次出现/不出现成对控制。"
    status: active
  - id: S-CAPACITY-DRAIN
    requirement: R-CAPACITY
    stimulus: "复位后 io_freeBitmap 全 1，连续以合法 allocateCount（以 3 为主，辅以 1/2）分配全部 56 个槽位直至独立模型 windowCount=0 且 freeBitmap=0（无空闲槽位）；在仅余 1/2 候选与耗尽（0）时各保持至少 1 拍；随后按合法历史释放 1 个、2 个、全部槽位（io_freeBitmap 置 1）并继续分配，覆盖释放后一拍重填延迟与恢复。"
    expected: "任一拍有效候选数等于 min(windowCount,3)；windowCount=0 且无空闲槽位时 io_canAllocate_0..2=3'b000 并保持，不承诺不存在的容量；仅余 1/2 时候选前缀为 100/110；释放后下一拍经重填恢复前缀（1 个至少 rank0，2 个 rank0/1，全部饱和 111）；无虚假候选或越界槽号。"
    oracle: "独立占用/空闲集合与窗口模型（56 槽位守恒，按一拍重填延迟预测恢复拍）。"
    completion: "完整耗尽到 canAllocate=000 且稳定至少 1 拍；覆盖仅余 1/2、耗尽、释放 1/2/全部后恢复各状态；所有有效输出与模型比较，模型无槽位重复或丢失。"
    status: active
  - id: S-OWNERSHIP-ROUNDS
    requirement: R-OWNERSHIP
    stimulus: "交错执行合法分配、释放与重填，完成至少 2 轮全部 56 个槽位的分配-释放循环，覆盖槽位 0、5、6、55 等非 2 幂边界与 headPtr/tailPtr 模 6 多轮回绕；释放历史包含乱序释放、批量释放及保留槽位保持 1 的合法 freeBitmap。每拍记录有效 io_allocateSlot 输出与输入 freeBitmap 历史。"
    expected: "每次交付槽位当时处于空闲且未被保留，落在 0..55，有效前缀内及在途保留集中无重复；同一槽位在仍被上层持有或窗口保留时不被再次交付；每轮每个槽位按独立账本恰好交付一次并归还一次；多轮回绕后无槽位丢失或重复保留。"
    oracle: "独立所有权账本（维护 allocated/reserved 集合与历史，不读取 DUT 内部 reservedMask/window）。"
    completion: "至少 2 轮完整 56 槽位交付与归还，账本逐槽位对账无重复/丢失/越界；覆盖至少一次 55→0 与指针模 6 回绕；所有交付与模型一致。"
    status: active
  - id: S-LEGAL-DOMAIN-GUARD
    requirement: R-LEGAL-DOMAIN
    stimulus: "测试生成器按 LoadQueueRAW producer 合法域驱动所有场景：io_freeBitmap=~allocated 历史且窗口保留槽位保持为 1、已分配槽位为 0；io_allocateCount=PopCount(acceptedVec) 为 0..min(windowCount,3) 的连续接受前缀（上层稀疏 lane 已压紧，仅 PopCount 进入本 DUT）；复位释放时 freeBitmap[5:0]=6'h3F。在输入稳定相位记录真实 freeBitmap/allocateCount，由环境合法域断言核对。"
    expected: "所有施加输入满足合法域：保留槽位为 1、已分配为 0、allocateCount 不超过 PopCount(canAllocate)、无重复释放；合法边界（allocateCount=0 与最大合法值、全空/全占用 freeBitmap、复位初态 0x3F）被覆盖；不构造超出合法域的正常功能激励。"
    oracle: "合法域合同（LoadQueueRAW.scala L121-L146 与 FreeList.scala L116-L122 的 inferred 合法域）与独立模型；非法输入行为不用于判定 DUT 功能。"
    completion: "所有 active 场景的运行输入均通过合法域断言且边界合法值均被记录；无非法探针样本混入通过信用；合法域断言与独立模型输入记录对账一致。"
    status: active
  - id: S-ILLEGAL-PROBE-EXCLUDED
    requirement: R-LEGAL-DOMAIN
    stimulus: "不构造非法输入功能样本（例如 freeBitmap 中保留槽位为 0、allocateCount 超过 PopCount(canAllocate) 或有效前缀不足时 allocateCount=3）。"
    expected: "无合法功能预期；导出 SV 已移除 XSError 断言，DUT 不承诺运行时拦截非法输入。"
    oracle: "无；非法域不在本层正常功能合同内。"
    completion: "不适用；如未来需验证非法输入鲁棒性须先获得设计 owner 确认的独立合同并新增场景。"
    status: out-of-domain
    reason: "导出 SV 无 XSError 断言且合法域由 LoadQueueRAW producer 与测试生成器保证；非法探针不作为正常功能反例，承接方为上层 LoadQueueRAW producer 与后续独立合同；当前不纳入通过信用。"
  - id: S-SPEC-CONFLICT-DEFERRED
    requirement: R-SPEC-CONFLICT
    stimulus: "不构造功能通过样本；仅做文档与 RTL 端口/语义对照：随附 design__freelist.md 的延迟回收通道、validCount/empty 与当前 BitMapFreeList_1 端口（clock/reset/freeBitmap/allocateCount/allocateSlot/canAllocate）不一致。"
    expected: "尚无独立批准预期语义；保留两侧证据，不按 RTL 静默改平旧文档，不将当前 RTL 行为升级为 confirmed。"
    oracle: "尚无独立依据；需设计 owner 提供与当前 RTL 版本一致的批准设计规格。"
    completion: "设计 owner 提供批准规格或确认当前 RTL 语义为预期后，重新复核受影响 requirements/scenarios 并补充定向比较；在此之前保持 deferred，不计为已验证通过。"
    status: deferred
    reason: "本任务 document_mode=derive、input_inventory.documents={}，缺经批准的独立规格；design__README.md 自述未获设计 owner 批准、verification__README.md 将 freelist_raw 列为骨架；承接方为用户/设计 owner；关闭条件为提供批准规格并重启复核。"
  - id: S-OLD-BASELINE-OOD
    requirement: R-SPEC-CONFLICT
    stimulus: "不针对旧基线文档描述的延迟回收通道、按 slot modulo 4 回收、validCount、empty 等行为施加激励。"
    expected: "当前 RTL 无对应端口/寄存器/回收通道，旧基线行为不属于当前 DUT 功能范围。"
    oracle: "当前端口表（BitMapFreeList_1.sv L46-L57）与旧文档对照记录；不产生覆盖信用。"
    completion: "不适用；若设计 owner 确认旧基线为预期，需回到需求阶段重新界定 DUT 与端口后另建场景。"
    status: out-of-domain
    reason: "旧基线行为在当前 BitMapFreeList_1 端口与实现中不存在，属出本层范围；承接方为设计 owner/上层需求确认，不能作为当前 DUT 的验证通过或覆盖信用。"
```

## 观察点、禁止副作用与未证明范围

- 观察点：真实导出输出 `io_allocateSlot_0..2`、`io_canAllocate_0..2`；输入 `io_freeBitmap`、`io_allocateCount` 在输入稳定相位被动记录。禁止把 DUT 内部 `allocateWindow`、`headPtr`、`tailPtr`、`windowCount`、`reservedMask` 读取为 expected；禁止额外输出通道或副作用。
- 内部盲区：`windowCount` 4/5/6 与窗口尾部 rank≥3 无法单拍直接观察；必须由独立模型精确计数并通过后续消费/重填序列闭合，不能把 `canAllocate=111` 当作精确计数。源码 `XSError` 不变量未保留到导出 SV，需由环境合法域断言与独立 checker 承接。
- 上层出域：`LoadQueueRAW` 的 `allocated` 生命周期、enqueue 接受/撤销、地址/掩码写入、`lqFull` 策略与父级组合行为不在本 DUT 证明范围。
- 当前状态：本阶段仅完成场景与行为矩阵细化，未运行仿真，不填写 pass/fail，不声称任何行为已验证通过。`S-SPEC-CONFLICT-DEFERRED` 在独立批准规格提供前保持 deferred/gap；`R-LEGAL-DOMAIN` 的非法输入探针与旧基线行为显式 out-of-domain。全部 active 场景须在后续实现与执行阶段真实比较后才可升级结果。

## 事务 API 合同与最小合法事务（阶段 9）

- **事务字段与准入**：`BitMapCycleRequest` 的 `reset`、`free_bitmap`、`allocate_count` 三个字段均为必填；未知字段、缺失字段或越界值在构造或 `from_mapping` 边界直接报错（`TypeError`/`TransactionError`），不默认补零。`allocate_count` 取 0..3，`free_bitmap` 为 56 bit，`reset` 为 0/1。
- **合法域准入**：在驱动任何引脚前由独立模型核对 producer 合法域：复位周期 `allocate_count=0` 且 `free_bitmap[5:0]=6'h3F`；非复位周期仍被窗口保留的槽位在 `free_bitmap` 中保持 1、上一拍交付的槽位已置 0（已分配）、`allocate_count <= min(windowCount,3)`。非法请求在发射前被 `LegalDomainError` 拒绝，不推进 backend tick、不增加 offered/accepted/completed 计数，不作为正常功能反例。
- **发射/接受/响应/完成/收尾区分**：`env.offer(request)` 返回 `CycleReceipt`：`offered_index` 为发射前的 1-based offer 序号；`accepted`/`accepted_tick` 表示请求在上升沿被采样接受；`response` 为同一上升沿后的全通道快照，经独立模型比较后才置 `completed=True`；`outstanding` 为完成后剩余义务。比较失败在返回回执前抛出，保留义务不平衡供 `env.finish()` 检出。`env.send/cycle/reset` 复用同一路径并返回 `CycleSnapshot`；`env.finish(timeout_cycles, observe_cycles)` 只校验 `offered == accepted == completed` 且 `outstanding == 0`，不清债、不补响应、不额外推进时钟。
- **最小合法事务与独立固定判据**：基础 API 最小合法序列为：①复位事务 `(reset=1, free_bitmap=6'h3F 或全空闲, allocate_count=0)`；②复位释放后一拍合法消费 `(reset=0, free_bitmap=6'h3F, allocate_count=1)`。独立固定 expected 来自本规格复位初态与 FIFO 窗口合同（不读取 DUT 内部或按 actual 修改）：复位后 `io_canAllocate_0..2=3'b111`、`io_allocateSlot_0..2=(0,1,2)`；随后一拍无重填源时 `io_canAllocate_0..2=3'b111`、`io_allocateSlot_0..2=(1,2,3)`。同时以性质核对：有效前缀连续、有效槽位在 0..55 且有效前缀内唯一、无效 rank 不比较。上述动态结果仍为 `inferred` 候选，`R-SPEC-CONFLICT` 保持 open，不构成独立确认的硬件通过。
- **阶段 9 自检范围**：`tests/test_basic_api_contract.py` 仅验证字段/合法域准入、receipt 相位区分、固定 expected 最小事务与 `finish` 义务守恒，并标记 `selftest`/`api`；完整功能场景模板与正式覆盖达标由后续阶段实现。
