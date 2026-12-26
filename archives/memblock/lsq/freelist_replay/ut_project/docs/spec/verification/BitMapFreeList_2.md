
# BitMapFreeList_2 验证规格

## 范围、来源与依据状态

本验证规格只覆盖单 DUT `BitMapFreeList_2`（顶层模块 `BitMapFreeList_2/BitMapFreeList_2.sv`）及其已登记测试入口 `ut_project/tests`、环境入口 `ut_project/env/__init__.py`。不覆盖 LoadQueueReplay 父块的信用/仲裁业务、其他 FreeList 变体或整个 LSQ 验收。

本次输入盘点为 `document_mode=derive`、`documents={}`（见 `ut_project/results/input_inventory.json` 与 `UTProject(action="inspect")` 结果）。随附 `design__freelist.md`、`FreeList.scala`、`LoadQueueReplay.scala` 与参考 README/plan 没有被登记为启动时捕获的独立输入文档，且参考文档、Chisel 源码与实际生成 SV 之间存在版本/接口冲突。因此本规格沿用设计规格的来源状态：全部 11 条要求仍为 `inferred`（7 条）或 `open`（4 条），本阶段不新增任何 `confirmed` 依据，也不填写尚未执行的 pass/fail。

## 硬件事务、端口职责与采样相位

上游调用者角色（单元测试环境只代理 LoadQueueReplay 对本 DUT 的输入侧接口角色，不运行父块业务，也不把父块整机行为当作本层观察）：

- `reset`：异步高有效电平输入。置位时状态立即回到初值，撤销后初值保持到下一个 `clock` 上升沿；合法域要求复位期间不驱动分配确认或释放变化。
- `clock`：单时钟，全部状态寄存器只在 `clock` 上升沿更新；无时钟使能、无门控。
- `io_freeBitmap[35:0]`：每拍在上升沿前保持稳定的电平位图，1 表示调用者未持有/可补充，0 表示调用者已持有；本层保留集合（窗口内缓存项）对应位必须为 1。释放通过已持有槽位对应位由 0 变 1 表达，同拍可有多个位变化。它是电平输入而不是握手消息。
- `io_allocateCount[1:0]`：本拍确认消耗的前缀槽位数，合法值 0～3 且不超过独立模型当前有效前缀长度 `windowCount`。它在时钟上升沿作为单周期确认事件生效，没有 ready/valid 握手、拒绝或背压；合法性由上游调用者按模型保证。
- `io_allocateSlot_0..2[5:0]`：接收端（检查器）在时钟上升沿前的稳定相位采样真实输出；它们由内部寄存器状态组合传播得到，不由当拍 `io_allocateCount` 或 `io_freeBitmap` 同拍改变，只在复位有效沿或时钟上升沿之后改变。独立账本只对 rank < `windowCount` 的有效前缀比较，无效 rank 输出为 don't-care，不作为容量或正确性证据。

接收与完成相位：测试平台在上升沿前稳定相位同时采样真实 `reset`、`io_freeBitmap`、`io_allocateCount` 与当拍 `io_allocateSlot_0..2`；独立模型只依据这份真实输入历史演化。上升沿后采样更新后的输出，并把已确认槽位结算到独立所有权/窗口账本。不得用驱动者发送日志替代真实输入采样，也不得把父块信用控制、`allocated` 位图业务更新、AgeDetector 或父层仲裁当作本层观察。

候选模型与独立 oracle 边界：设计规格的行为模型候选（窗口 FIFO [0..5]、模 6 头尾指针、`windowCount`、`reservedMask=0x3F`、`refillBitmap = io_freeBitmap & ~reservedMask` 按最低槽位编号前缀补充、上升沿写入下一拍可见）是从参考文档与随附源码/SV 推导的 characterization，basis 为 inferred；检查器将维护独立账本（窗口、持有集合、保留集合、总量守恒），不读取 DUT 内部寄存器或源码断言。归还时序/顺序/接口等来源冲突项目没有独立确认 oracle，保持 open/gap。

## 行为族 × 结果域矩阵

下表按行为族 × 适用结果域列出场景与状态；`planned` 仅是本阶段计划，不代表 PASS。缺口与出域项给出原因和承接方。

| 行为族（要求） | 合法正常完成 | 合法边界/耗尽/历史 | 观察/接口缺口 | 出域/不适用 |
|---|---|---|---|---|
| G-RESET（FL-RESET） | S-RESET-INIT planned | S-RESET-ACTIVE planned | 复位取消/预热窗口独立合同待确认（inferred） | 父层复位控制由 LoadQueueReplay 承接 |
| G-ALLOC（FL-ALLOC、FL-IDLE、FL-CAPACITY） | S-ALLOC-SINGLE/PARTIAL/FULL planned；S-IDLE-AVAILABLE/FULL planned | S-CAP-LIMIT planned；S-CAP-DEPLETE planned；S-IDLE-EXHAUSTED planned | S-CAP-OBS-GAP gap；S-CAP-RECOVER gap | S-IFACE-HANDSHAKE-NA na；S-SPARSE-LANE-OOD out-of-domain；S-OVERCONFIRM-OOD out-of-domain |
| G-WINDOW（FL-PREFETCH、FL-OVERLAP、FL-WRAP） | S-PREFETCH-NEXT/FULL/EMPTY planned；S-OVERLAP planned | S-WRAP planned（多轮整池与模6回绕） | 归还时序冲突见 FL-RETURN gap | 无新增出域项 |
| G-RECOVERY（FL-RETURN、FL-CONGESTION、FL-ORDER） | S-RETURN gap；S-CONGESTION gap；S-ORDER gap | 通道/顺序合同未确认，不组织非法替代场景 | 参考文档流水 vs SV 位图补充冲突（open） | 回收通道若不存在则由负责人确认适用版本 |
| G-CONFIG（FL-PARAM-IF） | S-PARAM-IF-CONFLICT gap | 36 槽 vs 120 槽接口差异保持 open | S-PARAM-IF-CONFLICT gap | S-PARAM-IF-ALT out-of-domain（120 槽/empty/canAllocate 由匹配配置承接） |

## 场景清单与硬件事务判据

以下每个场景都声明唯一 requirement。独立 oracle 统一使用候选独立账本 L（依据真实沿前输入历史维护窗口 FIFO、持有集合、保留集合、模 6 头尾指针、windowCount 与总量守恒；不读取 DUT 内部寄存器或源码断言；basis=inferred），除非场景明确标注无独立确认 oracle。

### G-RESET（FL-RESET）

- **S-RESET-INIT**（status: active）。stimulus：初始上电态，上游调用者角色在功能时钟沿前异步置位 `reset=1` 并保持高电平覆盖至少一个时钟周期；复位期间 `io_allocateCount=0`，`io_freeBitmap` 保持全 1（含初始保留位 0..5）；随后异步撤销 `reset=0`。expected：复位有效沿及复位期间状态为初值；撤销后至首个上升沿前组合输出 `io_allocateSlot_0=0`、`io_allocateSlot_1=1`、`io_allocateSlot_2=2`（rank 0..2 有效，windowCount=6），独立账本初始 window=[0..5]、head=0、tail=0、reservedMask=0x3F、持有集合为空；无旧槽位/旧窗口泄漏。oracle：复位初值候选常量来自设计规格参数/时钟复位章节（SV L804-816、FreeList.scala L40-49），basis=inferred，加独立账本 L。completion：复位撤销后在上升沿前稳定相位及随后每个上升沿后采样有效前缀并与账本逐项比较，确认初始 offer 为 [0,1,2] 且所有权账本已清空。
- **S-RESET-ACTIVE**（status: active）。stimulus：从活动状态施加复位：先合法分配、消费并归还若干槽位，覆盖 windowCount 满/非满、head/tail 非零或接近模 6 回绕、存在调用者持有槽位及 freeBitmap 中已归还位；在 `reset=1` 期间保持 `io_allocateCount=0` 且不改变释放语义，复位持续至少 3 拍后异步撤销，再按合法域重新分配。expected：复位后旧持有/旧窗口/旧缓存不残留；撤销后有效前缀回到初始窗口 [0,1,2]（windowCount=6、head=tail=0、reservedMask=0x3F），所有权账本清空；随后使用完整池时旧槽位不泄漏、不重复归还。oracle：同 S-RESET-INIT 的候选初值加独立账本 L；复位取消边界独立合同待确认，本场景只作候选证据。completion：复位撤销后逐拍采样并比较初始窗口，再执行一轮完整槽位重新分配/归还对账确认旧状态无泄漏；结果不计 confirmed。

### G-ALLOC（FL-ALLOC、FL-IDLE、FL-CAPACITY）

- **S-ALLOC-SINGLE**（status: active）。stimulus：复位后在上升沿前稳定驱动 `io_allocateCount=1`，`io_freeBitmap` 为合法前态（0..5 保留位为 1，其余位按持有集合取值，可为全 1 空闲），在时钟上升沿确认消耗 rank 0；沿后把新分配槽位在 `io_freeBitmap` 中置 0 以作为下一拍合法输入，继续若干单槽分配。expected：沿前 `io_allocateSlot_0..2` 有效前缀（rank < windowCount）与窗口模型逐项一致；allocateCount=1 时 rank 0 槽位为确认槽位并记入持有集合；沿后 head=(head+1) mod 6、reservedMask 清除该槽位、windowCount 按模型含当拍 refill 更新，不重复交付已持有槽位。oracle：独立账本 L（FL-ALLOC inferred）。completion：每个上升沿前比较有效槽位与账本窗口，记录 rank<1 的确认槽位；上升沿后核对模型窗口/保留集合/持有集合一致且无重复活跃，有限序列结清后无额外响应。
- **S-ALLOC-PARTIAL**（status: active）。stimulus：在复位后及不同合法前态（窗口满、部分消费、窗口回绕后）驱动 `io_allocateCount=2` 的部分批次，并配合合法 `io_freeBitmap` 变化（已持有位置 0、已释放位置 1），输入在上升沿前稳定。expected：每拍确认 rank 0、1 两个槽位；沿前有效前缀与独立窗口逐项相同且两槽位互异、均未持有；沿后 head=(head+2) mod 6、两槽位进入持有集合、reservedMask 清除对应位，按模型最多补充 refillCount；rank>=allocateCount 的输出不作为已确认结果比较。oracle：独立账本 L。completion：逐拍比较有效前缀与两个确认槽位身份，核对持有/窗口集合无交集且总量守恒；上升沿后模型状态与下一拍有效输出一致；有限观察窗口无额外响应。
- **S-ALLOC-FULL**（status: active）。stimulus：构造有窗口空位且 `io_freeBitmap` 含非保留可补充槽位的合法前态，连续多拍驱动 `io_allocateCount=3`（满带宽），并同步按合法域在沿后更新 freeBitmap（新分配位置 0、归还位置 1），覆盖满带宽消费与补充并存。expected：每拍仅在模型 windowCount>=3 时合法确认 rank 0..2；有效槽位逐项匹配窗口模型；沿后 head=(head+3) mod 6、tail=(tail+refillCount) mod 6、windowCount=windowCount+refillCount-3、reservedMask 更新；持续消耗不产生重复活跃或丢失槽位。oracle：独立账本 L。completion：逐拍比较满带宽有效前缀与账本，核对每个确认槽位结算到持有集合、补充槽位进入窗口尾部；有限窗口后结清全部持有/归还，确认无额外响应与总量守恒。
- **S-IDLE-AVAILABLE**（status: active）。stimulus：窗口非空且仍有合法可用槽位时，连续若干拍驱动 `io_allocateCount=0`，且保持 `io_freeBitmap` 不引入非保留可补充位（或窗口已满无法补充），时钟上升沿照常推进。expected：每拍上升沿前 `io_allocateSlot_0..2` 有效前缀与当前窗口模型相同；上升沿后 head/tail/windowCount/reservedMask 与持有集合不变；无额外响应或槽位跳变。oracle：独立账本 L。completion：连续周期在上升沿前采样有效前缀、上升沿后核对账本不变，确认有限观察窗口无额外响应且所有权不变。
- **S-IDLE-EXHAUSTED**（status: active）。stimulus：先合法消耗至窗口剩余 0（初始仅 0..5 保留可用且无外部可补充位时按 3+3 合法确认），耗尽后持续驱动 `io_allocateCount=0` 且 `io_freeBitmap` 无新增可补充位（不释放）。expected：耗尽时模型 windowCount=0，上升沿前无 rank<windowCount 的有效 offer（不比较无效 rank 输出）；连续空闲保持 windowCount=0、持有集合不变；不把无效 allocateSlot 当作容量或有效槽位。oracle：独立账本 L。completion：沿前确认有效前缀为空且窗口模型为空，沿后核对账本保持不变、无新持有或保留变化；直接容量端口不可观察的残余由 S-CAP-OBS-GAP 承接。
- **S-IDLE-FULL**（status: active）。stimulus：复位后窗口满（windowCount=6、[0..5]）或预分配补充后满窗，连续多拍 `io_allocateCount=0`；`io_freeBitmap` 可在非保留位变化（如位 6 由 0 变 1）但不改变当前有效窗口。expected：满窗期间当拍有效前缀保持当前窗口前项（复位后 [0,1,2]），不被 freeBitmap 变化提前改写；上升沿后满窗不覆盖有效内容（refillReq 全否，窗口/指针/计数/reservedMask 保持不变）；新归还位保持待补充，不当作已就绪 offer。oracle：独立账本 L 加 inferred 满窗不覆盖约束。completion：沿前/沿后逐拍比较有效前缀与账本，确认满窗状态保持、无陈旧槽位覆盖；本场景只结清满窗空闲保持义务。
- **S-CAP-LIMIT**（status: active）。stimulus：从满窗或部分窗状态，用合法输入控制仅剩有限可补充槽位，逐拍只确认不超过模型 windowCount 的前缀，覆盖窗口剩余 3、2、1、0 的边界（allocateCount 分别为 3、2、1、0），每拍只消费 rank < allocateCount 的有效槽位；不驱动 allocateCount > windowCount。expected：每拍模型 windowCount 与实际有效前缀一致，确认数不超过模型可用前缀；剩余 1/2/3 时只确认对应前缀且交付槽位均未持有、互异；剩余 0 时无合法确认（allocateCount=0），模型无超发。oracle：独立账本 L。completion：逐拍比较有效前缀/确认槽位与独立账本，核对无超容量确认、无重复活跃；每个剩余边界均记录模型与观察一致；直接容量输出不可观察的事实由 S-CAP-OBS-GAP 记录，不把非法越界确认当反例。
- **S-CAP-DEPLETE**（status: active）。stimulus：合法消耗至窗口完全耗尽（windowCount=0），之后保持 `io_allocateCount=0` 且不释放槽位若干周期，使合法域内不存在可确认前缀。expected：耗尽后模型 windowCount=0，上升沿前无有效 offer，窗口/持有/保留集合保持稳定，调用者没有合法可确认槽位直到归还进入窗口；不虚构空标志或容量端口。oracle：独立账本 L。completion：沿前确认有效前缀为空、沿后核对账本稳定与无超发；归还后恢复部分明确留待 S-CAP-RECOVER，不在此把归时序当作已确认。
- **S-CAP-RECOVER**（status: deferred）。reason：容量恢复依赖归还到可用窗口的时延；参考文档通道流水（登记、下一拍选择、再下一拍返回）与随附 FreeList.scala/SV 位图单拍补充（上升沿写入、下一拍可见）冲突未确认（FL-RETURN open）。stimulus：合同确认后构造耗尽后归还已持有槽位并重新确认容量恢复的完整序列。expected：等待确认适用时序后定义，当前不得擅选任一时序。oracle：无独立确认 oracle。completion：负责人确认版本与归还时序并登记独立规格后，补齐耗尽→归还→容量恢复的定向比较；当前保持 gap，不计 PASS。
- **S-CAP-OBS-GAP**（status: deferred）。reason：实际 BitMapFreeList_2.sv 模块头没有 canAllocate、empty、validCount 端口（OBS-CANALLOC/OBS-EMPTY/OBS-VALIDCOUNT），无法直接观察容量/池空/占用计数；容量合法性只能由独立模型 windowCount 与合法输入域间接约束，不能把无效 allocateSlot 当容量证据。stimulus：观察能力核对，不新增动态刺激。expected：确认无上述输出端口，因此这些公开状态不能算作已测；不虚构端口或按现有端口改小 FL-CAPACITY/FL-RETURN 要求。oracle：无端口独立观察；文档表与 FreeList.scala/SV 冲突。completion：负责人确认受验版本是否需要这些输出及匹配独立规格；若需要则补导出/观察后关闭，当前保持 gap。
- **S-OVERCONFIRM-OOD**（status: out-of-domain）。reason：allocateCount > 模型 windowCount、窗口剩余 1 却确认 2/3、reset 期间分配/释放、释放未持有槽位、freeBitmap 清除保留位等属于非法输入域；SV 在 windowCount=0 且 allocateCount>0 时 3 位计数可能下溢回绕，仅用于静态负向分析，不作为合法功能反例或覆盖信用。stimulus：仅静态列举并分析非法输入，不驱动为功能场景。expected：不属于合法域，不产生功能正确性判定。oracle：设计规格合法输入域（inferred）与 SV 行为分析。completion：保持非法域记录，不为覆盖率扩大非法激励或删除难验行为。

### G-WINDOW（FL-PREFETCH、FL-OVERLAP、FL-WRAP）

- **S-PREFETCH-NEXT**（status: active）。stimulus：在窗口未满且存在空位的合法前态，上升沿前把已持有槽位的 `io_freeBitmap` 位由 0 置 1（单槽或小批归还），可同拍或后续拍驱动合法 allocateCount；输入沿前稳定，沿后按模型更新 freeBitmap；覆盖部分批次后满批次与窗口尾部写入。expected：归还位变化当拍不进入当拍有效 offer（组合输出仍对应沿前寄存器窗口，新释放槽位不提前可用）；该 freeBitmap 在上升沿按候选模型以最低编号前缀写入 tailPtr 位置，下一拍起才可能出现在有效前缀/窗口尾部；不交付陈旧槽位。oracle：候选位图模型加独立账本 L（FL-PREFETCH inferred；归还时序独立合同受 FL-RETURN open 约束，本场景仅检验候选窗口语义，不计 confirmed）。completion：沿前/沿后逐拍比较有效前缀与模型窗口，确认新释放槽位当拍不可见、按模型在下一拍进入并随后续消费按序交付；有限观察窗口结清无陈旧或丢失槽位。
- **S-PREFETCH-FULL**（status: active）。stimulus：复位后窗口满（windowCount=6）时，仅将非保留空闲的 `io_freeBitmap` 位置 1（如位 6），或保持已有可用空闲位，持续若干拍 `io_allocateCount=0`，再在后续拍消费出空位；不改变保留位。expected：窗口满时新增可补充位不覆盖当前有效窗口内容，当拍与下一拍有效前缀保持当前窗口前项；仅在窗口出现空位后的上升沿按最低编号前缀补充并把新槽位放 tail，下一拍可见；不交付陈旧或被覆盖槽位。oracle：独立账本 L。completion：沿前/沿后比较有效前缀与账本，确认满窗不提前改写、窗空后才补充，窗口内容无陈旧重复并结清。
- **S-PREFETCH-EMPTY**（status: active）。stimulus：先合法耗尽窗口至 windowCount=0（无有效 offer），随后在上升沿前将已持有槽位的 freeBitmap 位置 1（单槽归还，维持 windowCount=0）并驱动 `io_allocateCount=0`；观察归还在本拍与下一拍对窗口的影响，随后合法确认该槽位。expected：耗尽当拍及归还变化当拍无有效 offer；按候选位图模型上升沿将归还槽位写入窗口（windowCount=1），下一拍起有效前缀出现该槽位且身份正确、可被合法确认；不早用、不丢失；归还时序独立合同仍 open，本场景不作 confirmed 依据。oracle：候选独立账本 L。completion：沿前确认耗尽/归还当拍无 offer，沿后及下一拍检查窗口模型与有效槽位身份，合法确认并核对持有集合；记录 FL-RETURN open 限制。
- **S-OVERLAP**（status: active）。stimulus：同一拍同时驱动合法 `io_allocateCount>0`（部分/满带宽且不超过模型 windowCount）与 `io_freeBitmap` 中一个或多个已持有槽位由 0 变 1 归还；覆盖窗口满/非满及尾部写位置回绕；输入沿前稳定，沿后按模型更新 freeBitmap。expected：沿前分配输出对应当拍确认的窗口前缀且与独立账本一致；同拍新归还槽位不出现在当拍 offer；上升沿同时完成窗口消费与 refill 写入/保留集合更新，新释放槽位下一拍才可能进入窗口尾部可见；持有+自由+窗口/保留总量守恒，无丢失或重复。oracle：独立账本 L 加 inferred 重叠模型。completion：沿前比较分配前缀与输入快照，沿后下一拍比较有效输出与账本窗口/保留集合；核对多槽位归还全部入账、无重复活跃与总量守恒。
- **S-WRAP**（status: active）。stimulus：多轮合法分配/归还序列覆盖整池 36 槽全量分配与全部归还、每轮消耗 0-3 可重复；强制 head/tail 指针多次模 6 回绕；覆盖非 2 幂边界槽位 0、5、6、31、35 与窗口回绕后的写位置；每拍按合法域同步 freeBitmap。expected：完整序列每拍有效前缀与独立所有权账本一致；同一槽位不同轮次可复用但不得在同一生命周期重复活跃分配；模 6 指针与 36 槽边界无越界或别名；最终全部槽位结清，无丢失或重复。oracle：独立所有权账本 L；大空间按定向序列覆盖边界与关键交叉，不要求 36 槽 × 所有状态的笛卡尔积。completion：记录每拍有效前缀比较与每个确认槽位结算；核对全序列无重复活跃、最终持有集合为空且窗口账本一致、无额外响应；定向覆盖所有声明边界。

### G-RECOVERY（FL-RETURN、FL-CONGESTION、FL-ORDER）

- **S-RETURN**（status: deferred）。reason：参考文档 design__freelist.md 描述同一回收通道（slot modulo 4）积压、下一拍选择、再下一拍返回可分配池；随附 FreeList.scala 与本次 BitMapFreeList_2.sv 为 refillBitmap 单拍写入窗口、下一拍可见，无回收通道。两种归还时序冲突，且无已登记独立规格确认适用版本。stimulus：合同确认后构造释放到再次分配的完整间隔（单次释放与全部槽位回收），记录释放接受、等待/选择批次与重新可分配的有效输出；当前不按未确认结构驱动。expected：等待负责人确认适用版本后定义；当前不确定 expected，不把任一时序当独立 oracle。oracle：无独立确认 oracle；两侧来源冲突保留证据。completion：负责人确认版本与归还时序并登记独立规格后，补齐完整时序比较；当前 gap，不计 checked/PASS。
- **S-CONGESTION**（status: deferred）。reason：参考文档按 slot modulo 4 回收通道描述同通道积压不丢回收、其他通道仍能推进；实际 SV/FreeList.scala 无通道结构或积压寄存器，适用语义未确认。stimulus：合同确认后构造同通道多项积压、多通道混合与边回收边继续通知；当前不虚构通道端口或积压寄存器。expected：待确认回收通道是否存在及语义；若适用位图模型则另行确认多槽位同时释放后的补充进展与不丢失；确认前无独立 expected。oracle：无独立确认 oracle。completion：负责人确认变体结构后按期补场景；若仅适用位图模型则先更新独立合同再定义检查；当前 gap。
- **S-ORDER**（status: deferred）。reason：参考文档称回收顺序由实际回收通道与积压决定，而非通知顺序；实际候选行为为按 freeBitmap 最低槽位编号前缀补充并维持窗口 FIFO，两者冲突且独立顺序合同未确认。stimulus：合同确认后构造乱序归还、同通道大小编号混合与最低编号/通道顺序对照，逐项观察再次分配序列。expected：待确认归还/再分配顺序合同后定义；当前不把任一顺序当独立 oracle。oracle：无独立确认 oracle；FreeList.scala L62-L101 与 SV L93-L129/L418-L622 为候选实现证据。completion：负责人确认顺序合同后以独立回收/窗口账本比较再次分配序列；当前 gap。

### G-CONFIG（FL-PARAM-IF）

- **S-PARAM-IF-CONFLICT**（status: deferred）。reason：文档表称 freelist_replay/FreeList_2 为 120 槽、empty 输出、无 canAllocate；随附 FreeList.scala 声明 canAllocate[3] 且无 empty；实际 SV 为 36 槽、无 empty/canAllocate/validCount，LoadQueueReplay.scala:428 仍引用不存在的 canAllocate；基线字符串 893e1580b、public-a0c2a26cb、public-e716c7658、public-9b0eeb0a5 互不一致；文档未登记为启动独立输入。stimulus：静态核对（无新增动态激励），对比实际 SV 模块头端口/宽度/参数、FreeList.scala、LoadQueueReplay.scala 使用点、参考文档表与输入指纹。expected：记录实际 SV 36 槽、3 个 6 位 io_allocateSlot、无 empty/canAllocate/validCount/断言，与文档 120 槽/empty 及源码 canAllocate 的差异；无法确认接口/参数/基线一致性。oracle：输入文件静态对照，非动态 oracle；无匹配独立规格。completion：交付差异清单并保持 open；负责人确认受验配置/接口/版本或登记匹配独立规格后关闭；本场景不计 PASS。
- **S-PARAM-IF-ALT**（status: out-of-domain）。reason：本次唯一被 Verilator 编译的 RTL 是 36 槽 BitMapFreeList_2.sv 且无 empty/canAllocate/validCount；验证参考文档的 120 槽配置、empty 输出或 canAllocate[3] 端口需由操作者提供匹配构建或独立规格后另行启动，不属于当前 DUT 合法观察域。stimulus：若负责人要求这些配置/输出，需提供对应匹配 RTL 或独立规格后另行验证。expected：当前 36 槽 SV 的端口清单不支持这些观察，不能在此验证。oracle：无；超出当前实际 SV 接口范围。completion：由操作者确认配置差异与承接方，不按端口现状改小或删除原要求。

### 接口编码与非法域处置场景

- **S-IFACE-HANDSHAKE-NA**（status: out-of-domain）。reason：DUT 端口无 ready/valid 握手、背压、时钟使能或释放通道；io_allocateCount 是上游已确认消费计数，不是可拒绝请求，握手义务不适用。stimulus：接口清单静态核对，不驱动握手或背压信号。expected：不存在握手接受/拒绝或背压响应义务；不虚构 ready/valid 输出或等待条件。oracle：实际 SV 模块头与设计规格 OBS-HANDSHAKE。completion：仅记录不适用与父层 LoadQueueReplay 承接信用/仲裁/allocated 更新，不作为本层功能场景。
- **S-SPARSE-LANE-OOD**（status: out-of-domain）。reason：参考文档的稀疏确认 lane 经父层 PopCount 映射为 io_allocateCount，本 DUT 没有稀疏 lane 编码端口；稀疏 lane 编码由 LoadQueueReplay 承接，不属于本层观察域。stimulus：仅对照 LoadQueueReplay.scala L413-L418 的父层使用关系，不向本 DUT 虚构稀疏端口。expected：本层只按 io_allocateCount 前缀计数与窗口顺序槽位比较，不把稀疏 lane 同编号解释为本 DUT 行为。oracle：LoadQueueReplay.scala 上游使用关系与 SV 端口清单。completion：保持出域记录；若提供匹配父层/接口版本再补父层场景。

## 观察点、禁止副作用、checker/模型位置与覆盖 bin 规划

所有 active 场景共用的观察方式：在时钟上升沿前稳定相位采样真实 `reset`、`io_freeBitmap`、`io_allocateCount` 与 `io_allocateSlot_0..2`（有效前缀仅 rank < 模型 windowCount），在上升沿后采样更新输出与账本；禁止副作用为：不得修改 DUT 内部寄存器/强制内部信号，不得读取 DUT 内部状态作为 oracle，不得用发送日志代替真实输入观察，不得虚构握手/释放通道/容量端口，不得把父块业务行为当作本层观察。checker/模型已实现于 `ut_project/env/__init__.py`、`ut_project/transactions.py`、`ut_project/model.py`、`ut_project/checker.py`；测试入口为已登记 `ut_project/tests`。

| 场景/组 | 主要观察信号与相位 | 禁止副作用 | checker/模型位置（计划） | 覆盖 bin 规划（待覆盖阶段实现并绑定） |
|---|---|---|---|---|
| S-RESET-INIT、S-RESET-ACTIVE | 复位撤销后上升沿前/后：io_allocateSlot_0..2、账本初始窗口与所有权 | 不复位中分配/释放；不读内部寄存器 | env 独立账本/比较器 | cg_reset 初始窗口/活动复位清空状态 |
| S-ALLOC-SINGLE/PARTIAL/FULL、S-IDLE-* | 上升沿前有效前缀与确认槽位；沿后账本/保留/持有集合 | 不比较无效 rank 作为结果；不重复活跃 | env 独立账本与分配比较器 | cg_alloc count 0/1/2/3 × windowCount 边界 × 拍型 |
| S-CAP-LIMIT、S-CAP-DEPLETE、S-CAP-RECOVER、S-CAP-OBS-GAP | 沿前有效前缀长度与模型 windowCount；无 canAllocate/empty/validCount 端口 | 不驱动越界确认；不以无效 slot 证明容量 | env 独立账本；观察缺口由规格记录 | cg_capacity 剩余 0/1/2/3 与耗尽 |
| S-PREFETCH-NEXT/FULL/EMPTY、S-OVERLAP | 沿前/沿后有效前缀、freeBitmap 变化拍与下一拍可见性、窗口保留 | 不提前消费新归还槽位；不覆盖满窗内容 | env 独立窗口/保留账本与比较器 | cg_window 满/非满/空窗、同拍分配归还、多槽位归还 |
| S-WRAP | 多轮完整序列沿前/沿后有效输出与所有权账本 | 不提前/重复复用生命周期；不跳边界 | env 独立所有权账本 | cg_wrap 模6指针回绕、槽位 0/5/6/31/35 边界、多轮复用 |
| S-RETURN、S-CONGESTION、S-ORDER | 待确认；当前只记录来源冲突与缺口，不作动态 checked 信用 | 不虚构通道/通知端口；不擅选时序或顺序 | 无独立确认 oracle | 暂不建可伪造 bin；合同确认后补 |
| S-PARAM-IF-CONFLICT、S-PARAM-IF-ALT | 静态 SV 模块头/参数/端口与源码/文档/指纹对照 | 不按 RTL 现状改小或删除要求 | 来源映射与差异清单 | 暂不把差异项算作功能 bin |
| S-IFACE-HANDSHAKE-NA、S-SPARSE-LANE-OOD、S-OVERCONFIRM-OOD | 端口/合法域静态核对；不适用于动态功能覆盖 | 不驱动非法激励；不虚构握手/稀疏端口 | 规格与静态分析记录 | 排除或 out-of-domain，不伪造命中 |

## 事务 API 合同与最小合法事务（9-basic_api_implementation）

本阶段只实现稳定事务接口与最小合法事务判据，不运行尚未实现的全部功能模板。API 位于已登记环境入口 `ut_project/env/__init__.py`，事务记录位于 `ut_project/transactions.py`；测试只能调用该 API，不直接驱动/轮询物理引脚，不在 Execution 内额外 Step。

| API 入口 | 阶段/职责 | 字段与合法域校验 |
|---|---|---|
| `env.build_request(*, reset, allocate_count, free_bitmap=None, release=())` | 请求发射前构造并准入 | `reset`/`allocate_count` 为必填关键字字段，无默认零补齐；未知/缺失字段由 Python 或 `CycleRequest.from_mapping` 报错；位宽按真实端口（reset 1、freeBitmap 36、allocateCount 2）；freeBitmap 缺省时由独立持有账本推导（非补零）；通过 `FreeListModel.validate_request` 在驱动前拒绝非法域（越界确认、清除保留位、释放未持有槽位、reset 期间分配/释放）并抛 `IllegalStimulusError` |
| `env.emit(request)` / `env.cycle(...)` | 请求发射 → 上升沿接受 → 沿前响应比较 → 沿后账本提交 | 只驱动唯一 driver；本 DUT 无 ready/valid，合法请求在上升沿无条件接受；DriveStable 采样 `OfferResponse` 并与独立模型有效前缀比较；非法请求不驱动引脚、不推进时钟 |
| `env.reset(...)` / `env.allocate(count)` / `env.release_slots(slots)` | 最小合法事务便捷入口 | 内部经 `cycle`/`build_request` 准入；reset 释放拍以 FULL_MASK 重建空闲；allocate 使用当前独立持有账本推导的合法 freeBitmap；release 仅允许释放已持有槽位且禁止重复列出 |
| `env.finish(timeout_cycles, observe_cycles)` | 完成义务结算 | 要求无 pending pre-edge、快照捕获/消费平衡、独立账本不变量成立、offered/accepted/completed/cancelled/outstanding 守恒（outstanding=0）；返回有界完成摘要 |
| `CycleOutcome` / `OfferResponse` | 阶段字段区分 | `emitted`/`request` 为发射请求；`accepted` 表示上升沿已接受（无握手拒绝）；`accepted_slots` 为沿上确认消费槽位；`response.valid_prefix`/`valid_slots`/`slots` 为沿前组合 offer 响应；完成由 `finish` 单独结算 |

最小合法事务与独立判据（供后续基础 API 测试使用；basis=inferred，来自候选账本与设计规格固定常量，不读取 DUT 输出、不按 actual 修改预期；无效 rank 不比较）：

| 最小事务 | 沿前独立 expected 响应 | 沿上接受/沿后独立账本 expected |
|---|---|---|
| T-API-RESET：`env.reset(hold_cycles>=1)` 撤销后首拍 | `valid_prefix=(0,1,2)`、`valid_slots=(0,1,2)` | `accepted_slots=()`；window=[0..5]、head=tail=0、window_count=6、reserved_mask=0x3F、held_mask=0 |
| T-API-ALLOC1：T-API-RESET 后 `env.allocate(1)` | `valid_slots=(0,1,2)` | `accepted_slots=(0,)`；head 0→1、window_count 6→5、reserved_mask 0x3F→0x3E、held_mask 0→0x1 |
| T-API-RELEASE1：T-API-ALLOC1 后 `env.release_slots([0])` | `valid_slots=(1,2,3)`（新归还槽位不当拍 offer） | `accepted_slots=()`；released=(0,)、refilled=(0,)、window_count 5→6、reserved_mask 0x3E→0x3F、held_mask 0x1→0 |
| T-API-ILLEGAL：非法域请求（越界确认、清保留位、释放未持有、reset 期间分配/释放） | 不产生响应 | API 在驱动前抛 `IllegalStimulusError`，offered/accepted/completed 与时钟/快照计数保持不变 |

残余：上述固定答案属于候选 inferred 判据，不能替代 confirmed 独立规格；FL-RETURN/FL-CONGESTION/FL-ORDER/FL-PARAM-IF 与观察缺口保持 open/deferred，后续基础 API 测试不得把未确认归还时序或缺失端口当作已确认 expected。

## 未分类项、大空间抽样与残余

- 未分类项：无。设计规格的 11 条 requirement 全部且唯一归属到一个行为族；本规格为每条要求提供至少一个 active 候选场景或明确的 deferred/out-of-domain 处置与原因，未使用「其他」兜底。
- 大空间抽样理由：36 位 freeBitmap、6 项窗口、模 6 头尾指针和 0-3 分配计数形成大状态空间，本阶段不要求也不声称穷举笛卡尔积；采用定向边界/历史序列覆盖窗口占用 0/1/2/3/5/6、槽位边界 0/5/6/31/35、满/空/部分窗、同拍分配与多槽位归还、多轮整池复用及模 6 回绕，后续合法随机仅作补充。未覆盖状态保持残余，不因定向覆盖把未执行空间写成 PASS。
- 来源与范围残余：文档未登记为独立输入（derive、documents={}），所有要求保持 inferred/open；版本/接口冲突（120 vs 36 槽、empty、canAllocate、validCount、断言未保留、父层引用缺失端口、基线字符串不一致）未关闭；归还通道/时序/顺序（FL-RETURN/FL-CONGESTION/FL-ORDER）与观察缺口（S-CAP-OBS-GAP）保持 gap/open；上电复位/活动复位、预分配窗口与重叠/回绕仅由候选模型或来源推断，不能宣称 confirmed 或硬件 PASS。
- 不列为动态功能场景的项：非法越界确认、释放未持有槽位、清除保留位等非法输入域只作静态负向分析；父块信用/仲裁、allocated 位图更新、AgeDetector 与完整队列生命周期出域由 LoadQueueReplay 承接。它们的处置见 S-OVERCONFIRM-OOD、S-SPARSE-LANE-OOD、S-IFACE-HANDSHAKE-NA 与出域说明，不误记为已测。

## 退出与残余约定

本阶段只完成边界与等价类细化，不执行仿真、不填写 pass/fail；所有 active 场景均为待实现计划，后续阶段须以真实原生 DUT、独立输入历史、独立账本比较和完成义务执行并按同轮 run/nodeid 记录。closed 条件：独立 oracle 与观察路径真实存在并比较通过、合法域内无未归因设施错误；deferred/gap/open 项在负责人确认版本/接口/时序或提供匹配独立规格前保持未证明，不因工作流结束变成 PASS。

## 结构化验证矩阵与场景

```yaml
kind: verification
dut: BitMapFreeList_2
behavior_matrix:
  - scenario: S-RESET-INIT
    outcome: "初始上电复位后有效前缀回到初始窗口 [0,1,2]，所有权账本为空，无旧状态泄漏"
    status: planned
  - scenario: S-RESET-ACTIVE
    outcome: "活动状态异步复位清除旧窗口/旧所有权/旧归还状态，撤销后按候选初值重建"
    status: planned
  - scenario: S-ALLOC-SINGLE
    outcome: "单槽合法确认交付窗口 rank 0 且不重复活跃"
    status: planned
  - scenario: S-ALLOC-PARTIAL
    outcome: "部分批次 count=2 顺序交付互异空闲槽位并正确更新窗口/保留集合"
    status: planned
  - scenario: S-ALLOC-FULL
    outcome: "满带宽 count=3 持续分配与补充并存，有效前缀与独立账本一致"
    status: planned
  - scenario: S-IDLE-AVAILABLE
    outcome: "可用窗口且无新回收时连续空拍保持有效前缀与所有权"
    status: planned
  - scenario: S-IDLE-EXHAUSTED
    outcome: "窗口耗尽且无新回收时无有效 offer 并保持账本稳定"
    status: planned
  - scenario: S-IDLE-FULL
    outcome: "窗口满时连续空拍不覆盖有效内容，新归还位不提前就绪"
    status: planned
  - scenario: S-CAP-LIMIT
    outcome: "窗口剩余 3/2/1/0 边界只确认不超过模型 windowCount 的合法前缀"
    status: planned
  - scenario: S-CAP-DEPLETE
    outcome: "完全耗尽后无合法可确认槽位且无能力端口被虚构"
    status: planned
  - scenario: S-CAP-RECOVER
    outcome: "耗尽后归还使容量恢复的时序比较"
    status: gap
    reason: "容量恢复依赖归还时序，参考文档通道流水与 SV 位图单拍补充冲突未确认（FL-RETURN open）；确认版本与独立规格后补定向比较"
  - scenario: S-CAP-OBS-GAP
    outcome: "直接观察 canAllocate/empty/validCount 与池空/占用状态"
    status: gap
    reason: "实际 SV 无 canAllocate/empty/validCount 端口，无法直接观察；容量只能由独立模型 windowCount 与合法域间接约束，待负责人确认是否应有输出"
  - scenario: S-PREFETCH-NEXT
    outcome: "新归还槽位变化当拍不可用，上升沿写入窗口后下一拍起可见"
    status: planned
  - scenario: S-PREFETCH-FULL
    outcome: "窗口满时新增空闲位不覆盖有效窗口，窗空后才补充"
    status: planned
  - scenario: S-PREFETCH-EMPTY
    outcome: "空窗耗尽时本拍无 offer，归还后按候选模型进入窗口并可被合法确认"
    status: planned
  - scenario: S-OVERLAP
    outcome: "同拍分配与多槽位归还分别更新所有权与窗口且总量守恒"
    status: planned
  - scenario: S-WRAP
    outcome: "多轮整池使用与模6指针回绕/非2幂边界无重复活跃且全部结清"
    status: planned
  - scenario: S-RETURN
    outcome: "已释放槽位经实际回收/补充流水重新可用，不早用/丢失/重复"
    status: gap
    reason: "参考文档通道流水时序与 FreeList.scala/SV 位图单拍补充冲突；无匹配独立规格；待负责人确认适用版本与归还时序"
  - scenario: S-CONGESTION
    outcome: "同回收通道积压不丢回收且其他通道推进"
    status: gap
    reason: "实际 SV/FreeList.scala 无 slot modulo 4 通道结构；是否适用通道积压语义待确认；不虚构通道端口或积压义务"
  - scenario: S-ORDER
    outcome: "回收/再分配顺序按确认合同比较而非通知顺序"
    status: gap
    reason: "通道积压顺序与候选位图最低槽位编号前缀补充加窗口 FIFO 冲突；独立顺序 oracle 未确认"
  - scenario: S-PARAM-IF-CONFLICT
    outcome: "36槽实际 SV 与 120槽文档/FreeList.scala 接口/父层使用点一致性核对"
    status: gap
    reason: "文档称120槽/empty/无canAllocate，源码有 canAllocate[3]，SV为36槽且无 empty/canAllocate/validCount，LoadQueueReplay 引用不存在的 canAllocate，基线字符串不一致；无登记独立规格"
  - scenario: S-PARAM-IF-ALT
    outcome: "120槽配置、empty 或 canAllocate[3] 输出的验证"
    status: out-of-domain
    reason: "当前唯一编译 RTL 为36槽 BitMapFreeList_2.sv 且无这些端口；需匹配配置或独立规格确认后由操作者另行承接"
  - scenario: S-IFACE-HANDSHAKE-NA
    outcome: "ready/valid 握手、背压或释放通道响应义务"
    status: na
    reason: "DUT 无物理握手/背压/释放通道端口；io_allocateCount 为已确认消费计数，上游 LoadQueueReplay 承接合法性与信用"
  - scenario: S-SPARSE-LANE-OOD
    outcome: "稀疏确认 lane 编码到槽位选择的映射"
    status: out-of-domain
    reason: "稀疏 lane 经 LoadQueueReplay PopCount 映射为 io_allocateCount；本 DUT 只接收前缀计数，不定义稀疏同编号选择"
  - scenario: S-OVERCONFIRM-OOD
    outcome: "越界确认等非法输入域的行为"
    status: out-of-domain
    reason: "allocateCount 超过 windowCount、释放未持有槽位、清除保留位等属于非法域，仅静态负向分析，不作为功能反例或覆盖信用"
scenarios:
  - id: S-RESET-INIT
    requirement: FL-RESET
    stimulus: "初始上电态，上游调用者角色在功能时钟沿前异步置 reset=1 并保持覆盖至少一个时钟周期，复位期间 io_allocateCount=0、io_freeBitmap 全1（含保留位0..5）；随后异步撤销 reset=0。沿前稳定后按合法域驱动。"
    expected: "复位有效沿及复位期间为初值；撤销后至首个上升沿前组合输出 io_allocateSlot_0=0、_1=1、_2=2（rank0..2 有效），独立账本 window=[0..5]、head=tail=0、windowCount=6、reservedMask=0x3F、持有集合为空，无旧槽位/窗口泄漏。"
    oracle: "复位初值候选常量来自设计规格参数/时钟复位章节（SV L804-816、FreeList.scala L40-49），basis=inferred，加独立账本 L；不读 DUT 内部状态。"
    completion: "复位撤销后在上升沿前稳定相位及随后每个上升沿后采样有效前缀并与账本逐项比较，确认初始 offer 为 [0,1,2] 且所有权账本清空，无额外响应。"
    status: active
  - id: S-RESET-ACTIVE
    requirement: FL-RESET
    stimulus: "从活动状态施加复位：先合法分配/消费/归还若干槽位，覆盖 windowCount 满与非满、head/tail 非零或接近模6回绕、存在调用者持有槽位与 freeBitmap 已归还位；reset=1 期间保持 io_allocateCount=0 且不改变释放语义，复位持续至少3拍后异步撤销，再按合法域重新分配。"
    expected: "复位后旧持有/旧窗口/旧缓存不残留；撤销后有效前缀回到初始窗口 [0,1,2]（windowCount=6、head=tail=0、reservedMask=0x3F），所有权账本清空；随后完整池使用时旧槽位不泄漏、不重复归还。"
    oracle: "同 S-RESET-INIT 的候选初值加独立账本 L；复位取消边界独立合同待确认，本场景只作候选证据，basis=inferred。"
    completion: "复位撤销后逐拍采样比较初始窗口，再执行一轮完整槽位重新分配与归还对账确认旧状态无泄漏；结果不计 confirmed。"
    status: active
  - id: S-ALLOC-SINGLE
    requirement: FL-ALLOC
    stimulus: "复位后在上升沿前稳定驱动 io_allocateCount=1，io_freeBitmap 为合法前态（0..5 保留位为1，其余按持有集合取值，可为全1空闲）；时钟上升沿确认消耗 rank0；沿后将新分配槽位在 io_freeBitmap 置0以作为下一拍合法输入，继续若干单槽分配。"
    expected: "沿前 io_allocateSlot_0..2 有效前缀（rank<windowCount）与窗口模型逐项一致；allocateCount=1 时 rank0 槽位为确认槽位并记入持有集合；沿后 head=(head+1) mod6、reservedMask 清除该槽位、windowCount 按模型含当拍 refill 更新，不重复交付已持有槽位。"
    oracle: "独立账本 L（FL-ALLOC inferred），依据真实沿前输入历史维护窗口/持有/保留集合与总量守恒。"
    completion: "每个上升沿前比较有效槽位与账本窗口并记录 rank<1 的确认槽位；沿后核对模型窗口/保留集合/持有集合一致且无重复活跃；有限序列结清后无额外响应。"
    status: active
  - id: S-ALLOC-PARTIAL
    requirement: FL-ALLOC
    stimulus: "在复位后及不同合法前态（窗口满、部分消费、窗口回绕后）驱动 io_allocateCount=2 的部分批次，并配合合法 io_freeBitmap 变化（已持有位置0、已释放位置1），输入在上升沿前稳定。"
    expected: "每拍确认 rank0、1 两个槽位；沿前有效前缀与独立窗口逐项相同且两槽位互异、均未持有；沿后 head=(head+2) mod6、两槽位进入持有集合、reservedMask 清除对应位，按模型最多补充 refillCount；rank>=allocateCount 的输出不作为已确认结果比较。"
    oracle: "独立账本 L，依据真实输入历史预测窗口前缀与所有权更新。"
    completion: "逐拍比较有效前缀与两个确认槽位身份，核对持有/窗口集合无交集且总量守恒；沿后模型状态与下一拍有效输出一致；有限观察窗口无额外响应。"
    status: active
  - id: S-ALLOC-FULL
    requirement: FL-ALLOC
    stimulus: "构造有窗口空位且 io_freeBitmap 含非保留可补充槽位的合法前态，连续多拍驱动 io_allocateCount=3（满带宽），并同步按合法域在沿后更新 freeBitmap（新分配位置0、归还位置1），覆盖满带宽消费与补充并存。"
    expected: "每拍仅在模型 windowCount>=3 时合法确认 rank0..2；有效槽位逐项匹配窗口模型；沿后 head=(head+3) mod6、tail=(tail+refillCount) mod6、windowCount=windowCount+refillCount-3、reservedMask 更新；持续消耗不产生重复活跃或丢失槽位。"
    oracle: "独立账本 L，维护窗口 FIFO、模6指针与保留集合。"
    completion: "逐拍比较满带宽有效前缀与账本，核对每个确认槽位结算到持有集合、补充槽位进入窗口尾部；有限窗口后结清全部持有/归还，确认无额外响应与总量守恒。"
    status: active
  - id: S-IDLE-AVAILABLE
    requirement: FL-IDLE
    stimulus: "窗口非空且仍有合法可用槽位时，连续若干拍驱动 io_allocateCount=0，且保持 io_freeBitmap 不引入非保留可补充位（或窗口已满无法补充），时钟上升沿照常推进。"
    expected: "每拍上升沿前 io_allocateSlot_0..2 有效前缀与当前窗口模型相同；上升沿后 head/tail/windowCount/reservedMask 与持有集合不变；无额外响应或槽位跳变。"
    oracle: "独立账本 L 与组合输出定时模型；不读 DUT 内部寄存器。"
    completion: "连续周期在上升沿前采样有效前缀、上升沿后核对账本不变，确认有限观察窗口无额外响应且所有权不变。"
    status: active
  - id: S-IDLE-EXHAUSTED
    requirement: FL-IDLE
    stimulus: "先合法消耗至窗口剩余0（初始仅0..5保留可用且无外部可补充位时按3+3合法确认），耗尽后持续驱动 io_allocateCount=0 且 io_freeBitmap 无新增可补充位（不释放）。"
    expected: "耗尽时模型 windowCount=0，上升沿前无 rank<windowCount 的有效 offer（不比较无效 rank 输出）；连续空闲保持 windowCount=0、持有集合不变；不把无效 allocateSlot 当作容量或有效槽位。"
    oracle: "独立账本 L。"
    completion: "沿前确认有效前缀为空且窗口模型为空，沿后核对账本保持不变、无新持有或保留变化；直接容量端口不可观察残余由 S-CAP-OBS-GAP 承接。"
    status: active
  - id: S-IDLE-FULL
    requirement: FL-IDLE
    stimulus: "复位后窗口满（windowCount=6、[0..5]）或预分配补充后满窗，连续多拍 io_allocateCount=0；io_freeBitmap 可在非保留位变化（如位6由0变1）但不改变当前有效窗口。"
    expected: "满窗期间当拍有效前缀保持当前窗口前项（复位后 [0,1,2]），不被 freeBitmap 变化提前改写；上升沿后满窗不覆盖有效内容（refillReq 全否，窗口/指针/计数/reservedMask 保持不变）；新归还位保持待补充，不当作已就绪 offer。"
    oracle: "独立账本 L 加 inferred 满窗不覆盖约束。"
    completion: "沿前/沿后逐拍比较有效前缀与账本，确认满窗状态保持、无陈旧槽位覆盖；本场景只结清满窗空闲保持义务。"
    status: active
  - id: S-CAP-LIMIT
    requirement: FL-CAPACITY
    stimulus: "从满窗或部分窗状态，用合法输入控制仅剩有限可补充槽位，逐拍只确认不超过模型 windowCount 的前缀，覆盖窗口剩余3、2、1、0（allocateCount 分别3、2、1、0），每拍只消费 rank<allocateCount 的有效槽位；不驱动 allocateCount>windowCount。"
    expected: "每拍模型 windowCount 与实际有效前缀一致，确认数不超过模型可用前缀；剩余1/2/3时只确认对应前缀且交付槽位均未持有、互异；剩余0时无合法确认（allocateCount=0），模型无超发。"
    oracle: "独立账本 L 与合法域约束。"
    completion: "逐拍比较有效前缀/确认槽位与独立账本，核对无超容量确认、无重复活跃；每个剩余边界记录模型与观察一致；直接容量输出不可观察事实记入 S-CAP-OBS-GAP，不把非法越界确认当反例。"
    status: active
  - id: S-CAP-DEPLETE
    requirement: FL-CAPACITY
    stimulus: "合法消耗至窗口完全耗尽（windowCount=0），之后保持 io_allocateCount=0 且不释放槽位若干周期，使合法域内不存在可确认前缀。"
    expected: "耗尽后模型 windowCount=0，上升沿前无有效 offer，窗口/持有/保留集合保持稳定，调用者没有合法可确认槽位直到归还进入窗口；不虚构空标志或容量端口。"
    oracle: "独立账本 L。"
    completion: "沿前确认有效前缀为空、沿后核对账本稳定与无超发；归还后恢复部分明确留待 S-CAP-RECOVER，不在此把归时序当作已确认。"
    status: active
  - id: S-CAP-RECOVER
    requirement: FL-CAPACITY
    stimulus: "合同确认后构造耗尽后归还已持有槽位并重新确认容量恢复的完整序列（释放到再次可分配）；当前待确认时序，不擅选通道流水或位图单拍方案。"
    expected: "等待负责人确认适用版本与归还时序后定义；当前不确定 expected，不把任一时序当独立 oracle。"
    oracle: "无独立确认 oracle；FL-RETURN 冲突未解决。"
    completion: "确认版本与归还时序并登记独立规格后，补齐耗尽→归还→容量恢复定向比较；当前保持 deferred/gap，不计 PASS。"
    status: deferred
    reason: "容量恢复依赖归还到可用窗口的时延，参考文档通道流水与 SV 位图单拍补充冲突未确认（FL-RETURN open）；禁止为追覆盖率擅选时序或扩大非法激励。"
  - id: S-CAP-OBS-GAP
    requirement: FL-CAPACITY
    stimulus: "观察能力核对，不新增动态刺激；尝试直接从实际端口观察 canAllocate、empty、validCount 或池空/占用计数。"
    expected: "实际 BitMapFreeList_2.sv 模块头无 canAllocate/empty/validCount 端口，无法直接采集这些状态；不得从 allocateSlot 或内部寄存器推断为已测容量输出。"
    oracle: "无端口独立观察；文档表与 FreeList.scala/SV 冲突，待负责人确认。"
    completion: "负责人确认受验版本是否需要这些输出及匹配独立规格；若需要则补导出/观察后关闭；当前保持 gap，不把无效 allocateSlot 当容量证据。"
    status: deferred
    reason: "实际 SV 无 canAllocate/empty/validCount 导出（OBS-CANALLOC/OBS-EMPTY/OBS-VALIDCOUNT），容量只能由独立模型 windowCount 与合法域间接约束；不得按现有端口改小要求。"
  - id: S-PREFETCH-NEXT
    requirement: FL-PREFETCH
    stimulus: "在窗口未满且存在空位的合法前态，上升沿前把已持有槽位的 io_freeBitmap 位由0置1（单槽或小批归还），可同拍或后续拍驱动合法 allocateCount；输入沿前稳定，沿后按模型更新 freeBitmap；覆盖部分批次后满批次与窗口尾部写入。"
    expected: "归还位变化当拍不进入当拍有效 offer（组合输出对应沿前寄存器窗口，新释放槽位不提前可用）；该 freeBitmap 在上升沿按候选模型以最低编号前缀写入 tailPtr 位置，下一拍起才可能出现在有效前缀/窗口尾部；不交付陈旧槽位。"
    oracle: "候选位图模型加独立账本 L（FL-PREFETCH inferred）；归还时序独立合同受 FL-RETURN open 约束，本场景仅检验候选窗口语义，不计 confirmed。"
    completion: "沿前/沿后逐拍比较有效前缀与模型窗口，确认新释放槽位当拍不可见、按模型在下一拍进入并随后续消费按序交付；有限观察窗口结清无陈旧或丢失槽位。"
    status: active
  - id: S-PREFETCH-FULL
    requirement: FL-PREFETCH
    stimulus: "复位后窗口满（windowCount=6）时，仅将非保留空闲的 io_freeBitmap 位置1（如位6），或保持已有可用空闲位，持续若干拍 io_allocateCount=0，再在后续拍消费出空位；不改变保留位。"
    expected: "窗口满时新增可补充位不覆盖当前有效窗口内容，当拍与下一拍有效前缀保持当前窗口前项；仅在窗口出现空位后的上升沿按最低编号前缀补充并把新槽位放 tail，下一拍可见；不交付陈旧或被覆盖槽位。"
    oracle: "独立账本 L 与候选窗口模型。"
    completion: "沿前/沿后比较有效前缀与账本，确认满窗不提前改写、窗空后才补充，窗口内容无陈旧重复并结清。"
    status: active
  - id: S-PREFETCH-EMPTY
    requirement: FL-PREFETCH
    stimulus: "先合法耗尽窗口至 windowCount=0（无有效 offer），随后在上升沿前将已持有槽位的 freeBitmap 位置1（单槽归还，维持 windowCount=0）并驱动 io_allocateCount=0；观察归还在本拍与下一拍对窗口的影响，随后合法确认该槽位。"
    expected: "耗尽当拍及归还变化当拍无有效 offer；按候选位图模型上升沿将归还槽位写入窗口（windowCount=1），下一拍起有效前缀出现该槽位且身份正确、可被合法确认；不早用、不丢失；归还时序独立合同仍 open，本场景不作 confirmed 依据。"
    oracle: "候选独立账本 L。"
    completion: "沿前确认耗尽/归还当拍无 offer，沿后及下一拍检查窗口模型与有效槽位身份，合法确认并核对持有集合；记录 FL-RETURN open 限制。"
    status: active
  - id: S-OVERLAP
    requirement: FL-OVERLAP
    stimulus: "同一拍同时驱动合法 io_allocateCount>0（部分/满带宽且不超过模型 windowCount）与 io_freeBitmap 中一个或多个已持有槽位由0变1归还；覆盖窗口满/非满及尾部写位置回绕；输入沿前稳定，沿后按模型更新 freeBitmap。"
    expected: "沿前分配输出对应当拍确认的窗口前缀且与独立账本一致；同拍新归还槽位不出现在当拍 offer；上升沿同时完成窗口消费与 refill 写入/保留集合更新，新释放槽位下一拍才可能进入窗口尾部可见；持有+自由+窗口/保留总量守恒，无丢失或重复。"
    oracle: "独立账本 L 加 inferred 重叠模型。"
    completion: "沿前比较分配前缀与输入快照，沿后下一拍比较有效输出与账本窗口/保留集合；核对多槽位归还全部入账、无重复活跃与总量守恒。"
    status: active
  - id: S-WRAP
    requirement: FL-WRAP
    stimulus: "多轮合法分配/归还序列覆盖整池36槽全量分配与全部归还、每轮消耗0-3可重复；强制 head/tail 指针多次模6回绕；覆盖非2幂边界槽位0、5、6、31、35与窗口回绕后的写位置；每拍按合法域同步 freeBitmap。"
    expected: "完整序列每拍有效前缀与独立所有权账本一致；同一槽位不同轮次可复用但不得在同一生命周期重复活跃分配；模6指针与36槽边界无越界或别名；最终全部槽位结清，无丢失或重复。"
    oracle: "独立所有权账本 L；大空间按定向序列覆盖边界与关键交叉，不要求36槽×所有状态的笛卡尔积。"
    completion: "记录每拍有效前缀比较与每个确认槽位结算；核对全序列无重复活跃、最终持有集合为空且窗口账本一致、无额外响应；定向覆盖所有声明边界。"
    status: active
  - id: S-RETURN
    requirement: FL-RETURN
    stimulus: "合同确认后构造释放到再次分配的完整间隔（单次释放与全部槽位回收），记录释放接受、等待/选择批次与重新可分配的有效输出；当前仅定义待确认双方时序方案，不驱动未确认的回收结构。"
    expected: "等待负责人确认适用版本：参考文档同通道积压→下一拍选择→再下一拍返回，或随附 FreeList.scala/SV 的 refillBitmap 上升沿写入窗口、下一拍可见；确认前无独立 expected。"
    oracle: "无独立确认 oracle；design__freelist.md 与 FreeList.scala/SV 两侧来源冲突保留证据。"
    completion: "负责人确认版本与归还时序并登记独立规格后，补齐单次/全部槽位回收的完整时序比较；当前 deferred/gap，不计 checked/PASS。"
    status: deferred
    reason: "参考文档通道流水时序与 SV/FreeList.scala 位图单拍补充冲突；无匹配独立规格；待负责人确认适用版本与归还时序。"
  - id: S-CONGESTION
    requirement: FL-CONGESTION
    stimulus: "合同确认后构造同回收通道多项积压、多通道混合与边回收边继续通知；当前不虚构通道端口或积压寄存器。"
    expected: "待确认回收通道是否存在及语义；若适用位图模型则另行确认多槽位同时释放后的补充进展与不丢失；确认前无独立 expected。"
    oracle: "无独立确认 oracle；参考文档 modulo4 通道与 SV/FreeList.scala 无通道结构冲突。"
    completion: "负责人确认变体结构；若适用通道则补积压/混合场景，若仅位图模型则先修订独立合同再定义多槽位释放检查；当前 deferred/gap。"
    status: deferred
    reason: "实际 SV/FreeList.scala 无 slot modulo4 通道结构；通道积压语义是否适用待确认；不虚构通道端口或积压义务。"
  - id: S-ORDER
    requirement: FL-ORDER
    stimulus: "合同确认后构造乱序归还、同通道大小编号混合与最低编号/通道顺序对照，逐项观察再次分配序列。"
    expected: "待确认归还/再分配顺序合同：通道积压优先或候选位图最低槽位编号前缀补充加窗口 FIFO；确认前无独立 expected。"
    oracle: "无独立确认 oracle；参考文档顺序与 FreeList.scala/SV 位图前缀顺序冲突。"
    completion: "负责人确认顺序合同后以独立回收/窗口账本比较再次分配序列；当前 deferred/gap，不把任一顺序当独立 oracle。"
    status: deferred
    reason: "通道/积压决定的回收顺序与实际候选最低编号前缀补充加窗口 FIFO 冲突；独立顺序 oracle 未确认。"
  - id: S-PARAM-IF-CONFLICT
    requirement: FL-PARAM-IF
    stimulus: "静态核对（无新增动态激励）：对比实际 BitMapFreeList_2.sv 模块头端口/宽度/参数、FreeList.scala、LoadQueueReplay.scala 使用点、参考文档表与输入指纹。"
    expected: "记录实际 SV 36槽、3个6位 io_allocateSlot、无 empty/canAllocate/validCount/断言，与文档120槽/empty及源码 canAllocate 的差异；无法确认接口/参数/基线一致性。"
    oracle: "输入文件静态对照，非动态 oracle；无匹配独立规格，冲突保持 open。"
    completion: "交付差异清单并保持 open；负责人确认受验配置/接口/版本或登记匹配独立规格后关闭；本场景不计 PASS。"
    status: deferred
    reason: "文档称120槽/empty/无canAllocate，源码有 canAllocate[3] 且无 empty，SV 为36槽且无 empty/canAllocate/validCount，LoadQueueReplay.scala:428 引用不存在的 canAllocate，基线字符串不一致；文档未登记独立输入。"
  - id: S-PARAM-IF-ALT
    requirement: FL-PARAM-IF
    stimulus: "若需验证参考文档的120槽配置、empty 输出或 canAllocate[3] 端口，需由操作者提供含这些端口的匹配构建或独立规格并另行启动。"
    expected: "当前36槽 SV 无这些端口/配置，无法在本 DUT 合法观察域内验证。"
    oracle: "无；超出当前实际 SV 接口范围。"
    completion: "由操作者确认配置差异与承接方；当前 out-of-domain，不按端口现状改小或删除原要求。"
    status: out-of-domain
    reason: "本次唯一编译 RTL 为36槽 BitMapFreeList_2.sv 且无 empty/canAllocate/validCount；120槽/这些输出的验证须在匹配配置或独立规格确认后另行承接，不属于当前可观察域。"
  - id: S-IFACE-HANDSHAKE-NA
    requirement: FL-ALLOC
    stimulus: "DUT 无 ready/valid 握手、背压、时钟使能或释放通道端口；io_allocateCount 为已确认消费计数，由上游调用者按模型保证合法后提交。"
    expected: "不存在握手接受/拒绝或背压响应义务；不虚构 ready/valid 输出或等待条件。"
    oracle: "实际 SV 模块头与设计规格 OBS-HANDSHAKE。"
    completion: "仅记录不适用与父层 LoadQueueReplay 承接信用/仲裁/allocated 更新，不作为本层功能场景。"
    status: out-of-domain
    reason: "DUT 无物理握手/背压/释放通道接口，非本层合法观察域；上游 LoadQueueReplay 负责调用合法性与信用。"
  - id: S-SPARSE-LANE-OOD
    requirement: FL-ALLOC
    stimulus: "参考文档的 doAllocate/allocateReq 稀疏确认 lane 经父层 PopCount 映射为 io_allocateCount；本 DUT 没有稀疏 lane 编码端口。"
    expected: "本 DUT 只按 io_allocateCount 前缀计数与窗口顺序槽位比较，不把稀疏 lane 同编号解释为本 DUT 行为。"
    oracle: "LoadQueueReplay.scala L413-L418 上游使用关系与 SV 端口清单。"
    completion: "保持出域记录；若提供匹配父层/接口版本再补父层场景，本层不虚构端口。"
    status: out-of-domain
    reason: "稀疏 lane 选择由 LoadQueueReplay PopCount 完成，本层只接收已确认计数；父层业务不在本 DUT 观察域。"
  - id: S-OVERCONFIRM-OOD
    requirement: FL-CAPACITY
    stimulus: "allocateCount > 模型 windowCount、窗口剩余1却确认2/3、reset 期间分配/释放、释放未持有槽位、freeBitmap 清除保留位等非法输入。"
    expected: "违反合法输入域（SV windowCount 3位在 windowCount=0 且 allocateCount>0 时下溢回绕，allocatedMask 可能清无效保留位）；仅用于静态负向分析，不作为合法功能反例或覆盖信用。"
    oracle: "设计规格合法输入域（inferred）与 SV 行为分析；独立确认规格待提供。"
    completion: "不驱动非法激励作为功能场景；保持非法域文档记录；不得为覆盖率扩大非法激励或删除难验行为。"
    status: out-of-domain
    reason: "非法输入域，不产生合法功能判定；仅静态分析，非本 DUT 合法动态场景。"
```
