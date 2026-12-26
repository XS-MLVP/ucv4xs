
# LoadQueueReplay 验证规格

## 范围、来源与依据边界

本文件定义 DUT `LoadQueueReplay`（导出 top，36 个 replay 槽 = 3 bank × 12，6-bit `schedIndex`/`replayQueueIdx`）的验证场景、类别 × 结果域矩阵、独立 oracle、完成义务与残余。它承接设计规格 `ut_project/docs/spec/design/LoadQueueReplay.md` 的 9 个 behavior_groups、19 条 requirements 与 19 个 checkpoints；每条需求至少由一个场景或显式范围处置承接，不新增需求 ID。

依据边界：

- 本轮 `UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`，没有启动时提供且未变化的独立输入文档。所有需求保持 `inferred`；`LRQ-CAPACITY` 保持 `open`（启动说明 120 项/3×40、7-bit 与实际导出 RTL 36 项/3×12、6-bit 端口冲突）。启动说明 `LoadQueueReplay/design__load-queue-replay.md`、`verification__plan.md` 只作候选规划依据，不构成独立正确性证明；其中历史 PASS/FAIL/覆盖数字不作为本轮证据。
- 本阶段只规划与分类，不填写尚未执行的 pass/fail；`planned` 仅是计划而非 PASS。实际结果留给后续同轮运行和报告，只有具备真实 `run/nodeid` 比较与完成义务证据后才可写 pass/fail。
- 观察只使用实际导出端口（见设计规格端口表）。已删除或未导出的取消/调试/统计/向量字段不驱动、不伪造，按 OBS-* 留在残余或出域。

## 行为族 × 结果域矩阵

结果域按本 DUT 适用项取：正常完成与反馈生命周期、背压保持、依赖等待与解除、redirect 取消与槽位回收、复位中止、容量/满池边界、负向隔离、域外/未证明。矩阵逐格只写 `planned`/`gap`/`na`/`out-of-domain`；`gap`/`na`/`out-of-domain` 的 reason 与逐场景明细保存在下方 YAML `behavior_matrix` 与 `scenarios`。未分类项与残余单列在“未分类项、残余与关闭条件”，不用“其他”兜底。

| 行为族 | 正常完成/反馈生命周期 | 背压保持 | 依赖等待与解除 | 取消/回收 | 复位 | 容量边界 | 负向隔离 | 域外/未证明 |
|---|---|---|---|---|---|---|---|---|
| G-RESET | planned: SC-RESET-IDLE 新 UID 走通 | na: 复位中无握手 | planned: SC-RESET-OUTSTANDING | planned: 旧 UID 不复现 | planned: 异步复位清零 | planned: 占用归零 | planned: reset 期间 valid=0 | gap: 未复位寄存器初值（OBS-RESET） |
| G-ADMIT | planned: SC-ALLOC-SPARSE / SC-ALLOC-CONTIG-REFILL / SC-OWNER-LIFECYCLE | na: 无 enq_ready 背压 | planned: SC-OWNER-REFEEDBACK-AGE | planned: SC-RECYCLE-MULTI-ROUND | planned: SC-RESET-OUTSTANDING | planned: SC-CAPACITY-FULL36 | planned: SC-IDLE-EMPTY | out-of-domain: 索引 36..63、未调度/重复/同拍同槽反馈；gap: 120 项文档基线 |
| G-SELECT | planned: SC-BANK-MOD3-ALL36 / SC-BANK-PARALLEL-3LANE / SC-ORDER-* | planned: SC-HOLD-BACKPRESSURE-STABLE / SC-HOLD-SEND-AND-RELOAD | planned: SC-ORDER-WINDOW | planned: SC-REDIRECT-CANCEL-STATES | planned: SC-RESET-OUTSTANDING | planned: SC-BANK-MOD3-ALL36 每 bank 12 项 | planned: SC-SPECIAL-SELECTION-LIMIT | gap: 冷却 12/16 相位独立依据 |
| G-CAUSE | planned: SC-CAUSE-* / SC-OWNER-LIFECYCLE | na: 握手独立按 lane | planned: SC-CAUSE-MA-* / FF-* / TM-* / DM-* / OTHER-* 正反例 | planned: SC-REDIRECT-CANCEL-STATES | planned: SC-RESET-OUTSTANDING | na: 不按容量分域 | planned: SC-IDLE-NEGATIVE-ISOLATION | out-of-domain: C_MF/多 hot/零 cause、同 MSHR 双 channel hint、cancel 端口删除；gap: full_fwd OBS |
| G-PAYLOAD | planned: SC-PAYLOAD-SCALAR / VECTOR / ENTRANCE-FLAGS | planned: SC-HOLD-BACKPRESSURE-STABLE | na: payload 不决定依赖解除 | planned: SC-OWNER-REFEEDBACK-AGE | na: 复位初值另列 | na: 不按容量分域 | planned: SC-IDLE-NEGATIVE-ISOLATION | gap: OBS-UOP / VECMETA / EXCVEC 其余位 / CAUSE 向量 |
| G-REDIRECT | planned: SC-REDIRECT-CANCEL-STATES 幸存者完成 | planned: SC-HOLD-SEND-AND-RELOAD | na: 不按 cause 分域 | planned: SC-REDIRECT-RELEASE-OVERLAP / SC-RECYCLE-MULTI-ROUND | planned: SC-RESET-OUTSTANDING | planned: SC-RECYCLE-MULTI-ROUND | planned: SC-IDLE-EMPTY | out-of-domain: 非法 RobPtr；gap: s1_flushed 精确相位待波形 |
| G-SPECIAL | planned: SC-SPECIAL-ENTRY-EXIT / SELECTION-LIMIT / REQUEST-CTM | na: 背压由 C-HOLD 承接 | planned: SC-SPECIAL-REQUEST-CTM 正反例 | planned: SC-REDIRECT-CANCEL-STATES 头 flush 退出 | planned: SC-RESET-OUTSTANDING | na: 不按容量分域 | planned: SC-SPECIAL-ENTRY-EXIT | gap: 2048 阈值/输出拍独立依据 |
| G-STATUS | planned: SC-STATUS-PERF / CREDIT / OCCUPANCY | planned: SC-STATUS-PERF 阻塞计数 | planned: SC-STATUS-CREDIT borrowAllowed | planned: SC-STATUS-CREDIT snapshot | planned: SC-RESET-IDLE | planned: SC-STATUS-OCCUPANCY | planned: SC-IDLE-EMPTY | gap: OBS-PERF/STATS 初值与未导出统计 |
| G-IDLE | planned: SC-IDLE-EMPTY | na: 无有效请求不握手 | planned: SC-IDLE-NEGATIVE-ISOLATION | planned: SC-OWNER-LIFECYCLE | planned: SC-RESET-IDLE | na: 不按容量分域 | planned: SC-IDLE-EMPTY / NEGATIVE-ISOLATION | out-of-domain: 域外输入不用于正常事务 |

正文矩阵是 YAML `behavior_matrix` 的摘要；以 YAML 逐场景/结果域条目为一致性与验收核对对象。

## 场景与硬件事务定义

所有场景先完成异步复位并建立合法前态，再按硬件事务描述；不以测试 API 名称代替信号，不把上游整机（LDU/ROB/StoreQueue/TLB/MSHR/L2）的整机行为当成本层观察。单元测试代驱的上游只模拟其接口角色：生产者按合法时机驱动对应 DUT 输入端口，接收端在 DUT 输出端口采样。

事务类型与采样约定：

- **组合传播**：`io_allocIndex_0..2` 为当拍 FreeList 窗口组合输出，须在同一拍 `io_alloc_0..2_valid` 有效的时钟沿前采样；`io_replay_i_valid` 在 s0 选择后的下一拍（s1 寄存）出现，不可假设同拍直通。
- **valid/ready 握手**：仅 `io_replay_0..2` 是双向握手，`fire = valid && ready` 在时钟上升沿采样。`ready=false` 期间 valid 与全部导出 payload 必须保持同一 UID 逐位稳定（寄存器保持电平），不得重复调度；fire 沿后 s1 清空或换入，槽位仍由原 UID 所有。
- **无 ready 的单周期接受事件**：`io_enq_0..2` 没有导出 `enq_ready`（已常量化删除），接受条件为 `valid && !cancelEnq && allocated(schedIndex)`，在时钟上升沿生效；首次合法入队为 `need_rep=1`、`isLoadReplay=0`、单 hot cause，后续反馈为 `isLoadReplay=1`。本层不定义入队背压。
- **异步复位**：`reset` 为异步高有效，在上升沿或非沿断言均清零状态寄存器；在 reset 断言期间与释放后的逐拍上升沿采样输出。未复位数据/统计寄存器不假设初值。
- **本地延迟与历史窗口**：store Addr/Data wakeup、loadWakeup、慢 TLB hint、MMIO/NC wakeup 经一级本地延迟（`RegNext`）；`rep_from_unalign_head` 额外使用再前一/前两拍历史；`fast_tlb_hint` 与 `l2_hint` 当拍匹配；L2 hint 对另一 beat 的解除经一拍寄存。场景 expected 按“输入拍 + 合同延迟”核对，精确拍数由后续波形确认。
- **保持电平与派生输出**：`io_specialMode` 为寄存输出（进入后保持高直到头移动/非 load/redirect 退出）；`lqFull`/`replayAllocate` 为占用组合输出；`creditUpdate_*` 与 `perf_0..12` 为寄存事件/消息输出。

## 独立 oracle、身份与粒度映射

独立 oracle 不读取 DUT 内部 `allocated/pending/scheduled/age/cause/blocking/strict` 矩阵、FreeList 位图/窗口或 perf 寄存器；只从本场景生产者实际驱动的输入历史、公开端口响应和独立软件账本推导 expected。由于本轮无独立输入文档，所有 oracle 均为 inferred 候选合同 + 独立实现；确认动作列在残余。

| 检查类别 | 身份/单位/粒度 | 独立 oracle 与适用域 | 代表性错误算法（必须被区分性样本拒绝） | 待确认 |
|---|---|---|---|---|
| 分配/所有权（LRQ-ALLOC/OWNER/RECYCLE） | UID=(robIdx slot+flag, lqIdx flag+value) 与物理槽 schedIndex 0..35 分离；反馈以 schedIndex 绑定 UID；年龄按首次分配顺序 | 独立槽位/容量/所有权账本：有效 lane rank 压紧、allocIndex 当拍得到不同合法槽、沿后占用置位、握手不释放、need_rep=0 释放一次、回收等待真实 refill；域为合法前缀与单 owner 反馈 | “握手即释放”“反馈新增槽/重置年龄”“把 FreeList 内部位图或槽号当年龄”“回收按 2 幂截断” | 36/3×12 参数基线（open）；refill 精确延迟；isLoadReplay 上游语义边界 |
| 选择/年龄/bank（LRQ-BANK/ORDER/HOLD/COOLDOWN） | lane i = slot%3；头窗口以 ldWbPtr 120 项环形指针 +0..+3；同掩码取 bank 内低索引；年龄为首次分配顺序（同拍按 alloc 端口小者更老） | 独立优先/环形年龄/握手历史模型：先高组(DM/FF/UNCACHE)否则低组，再头精确/+1..+3 窗口，再首次年龄；s1 保持/清空与连续握手冷却计数由外部握手历史推导 | “先选最老再分高低组”“用槽号/ROB 值代替年龄”“窗口 +1/+2/+3 分先后或回绕按二进制截断”“握手后重复保留 s1”“用固定 sleep 绕过冷却” | 选择拍/s1 相位；冷却 12/16 饱和回绕；头窗口精确边界 |
| 依赖解除（LRQ-CAUSE-*） | 单 hot cause 编码 0..11；SQ 指针为 64 项×四圈 flag 环形，LQ 为 120 项环形；MSHR/TLB id 4-bit；本地延迟与历史窗口以输入拍为坐标 | 独立 store/TLB/refill/uncache 依赖模型：按每个生产者实际合法输入（指针/flag/value/ready 向量/wakeup/hint 时间）判定 blocking 解除；正反例成对，域外输入不混入合法事务 | “忽略 strict/物理窗口/flag”“把 fast 与慢 hint 统一延迟或统一即时”“错/旧 hint 跨 UID 解除”“把任意 storeDataWrite 当数据就绪” | C_MF 非法域；full_fwd 删除；精确内部匹配拍；storeWakeupCancel 已删除 |
| payload（LRQ-PAYLOAD） | 字段逐位导出粒度；标量 size/mask 由 fuOpType/vaddr 派生，向量 size=alignedType、mask=input mask；fullva={14'b0,vaddr}；exceptionVec 导出 5 位清零 | 独立保存的合法 enq 记录 + 独立派生规则（零扩展/掩码生成/字段清零/entrance/flags 映射）在 replay fire 沿逐字段比较；未导出字段不参与 | “exceptionVec 非零保留”“fullva 符号扩展/截断”“标量 mask 不按 vaddr/size 生成”“C_FF 误用高 entrance 0x02”“ncReplay 不按 cause&&isNC” | OBS-UOP/VECMETA/EXC 其余位/CAUSE 向量无端口 |
| redirect/复位/回收（LRQ-REDIRECT/RECYCLE/RESET） | RobPtr needFlush 语义（former/latter+回绕）；取消为一次性释放；复用身份必须来自新 UID | 独立 RobPtr flush/所有权/新身份账本：当前与上一拍 redirect 取消；s1 抑制；同拍 alloc 下一拍取消；幸存者继续；reset 后仅新 UID；池多圈复用 | “只取消当前拍不取消 lastRedirect”“已发未反馈不取消”“同拍 release+redirect 释放两次”“reset 后旧 UID 重现” | s1_flushed/lastRedirect/snapshot 精确相位；未复位寄存器 |
| specialMode（LRQ-SPECIAL） | ROB 头同槽（含 former/latter）+ isLoad 连续计数；阈值 2048；输出经一级寄存 | 独立驻留计数与头身份模型：进入/退出条件、头移动/非 load/flush 清零、模式期间仅 lqIdx==ldWbPtr 可选、specialModeRequest 标记来源 | “任意 load 长期驻留都触发”“头移动仍保持”“同槽反馈重启计时”“普通 C_TM 置标记绕过 TLB” | 2048/输出精确拍独立依据 |
| 状态/事件（LRQ-STATUS/IDLE） | 事件按拍计数 0..3（perf_3 为 0/1）并高位零扩展；credit 值/消息按寄存相位；占用按槽集合 | 独立事件/事务账本逐拍对照：13 个 perf 映射、两级寄存、returned 上一拍完成数、snapshot 排除取消后的存活数、borrowAllowed 头条件、lqFull/replayAllocate；负向输入不得改变状态 | “perf 当累计值或映射 SMF 到 index12”“perf 忽略 !isLoadReplay 或误加 cancelEnq 门控”“snapshot 计入被取消槽”“borrowAllowed 忽略头移动/redirect”“负向提示污染阻塞” | perf/credit 未复位初值；相位需波形确认 |

同一身份/粒度在模型与 checker 共用一份定义（后续 model/checker 实现共享符号或同源字段表），但 expected 不得从 DUT 回读；正确模型需与至少一种代表性错误算法在区分性样本上产生不同观察，成对控制（翻转优先级组、头指针、cause、sticky strict、redirect 命中与非命中）用于反查同源错误。

## 大空间与组合策略

- 槽号 × 原因 × payload × 时序的全笛卡尔积不可行且会混入非法域。采用等价类定向：原因 0..11 逐值各建正反例（12 与多 hot/零 cause 仅域外记录）；36 槽全量定向分配与每 bank 12 项边界；payload 按导出字段与标量/向量两类等价划分；头窗口按 exact/+1..+3/非窗口/回绕四类；store/TLB/MSHR/L2 按身份（匹配/错 flag/错 value/错 id）与时间（当拍/本地延迟/历史窗口内/过期）各取正反边界。
- 并发与背压：三 lane 独立 ready 的背压×握手×换入、三 bank 并行、同拍多 alloc、同拍反馈/redirect 竞争、同拍分配与回收按边界定向；本轮不穷举所有逐拍交错。
- 后续约束随机只用于补充大空间时序交错，必须使用同一独立账本与完成义务并保留 seed；不把随机命中或 bin 命中当语义通过。抽样/定向覆盖之外的残余在最终报告披露。
- 结束义务统一：已接受 UID 逐身份结清（正常完成 = fire 后 need_rep=0 释放；取消 = redirect 后不再出现并释放；复位 = 中止并记录，不当作正常完成）；占用归零且有限观察窗口内无额外输出。依赖负例须先观察其在完整延迟链内保持阻塞，再用合法释放条件清理，不能留未结清槽。

## 一致性自检与后续实现约束

后续 `coverage` 实现与 `tests` 自检需机械对账：本文件声明的 19 条 requirement、场景 ID 与 `behavior_matrix.scenario` 引用一一存在；每个场景有唯一 requirement；每条要求有 active 场景或显式 deferred/out-of-domain 处置；非 planned 矩阵行有非空 reason；active 场景在 pytest 中有对应 `@pytest.mark.scenario("<ID>")` 且真实驱动 DUT 并比较独立 expected，标签不能代替采样/比较；覆盖组能追溯到 active 场景与结果域，但自检通过只证明资料关联一致，不证明 oracle、实际比较或行为全集正确。历史运行结果或旧 baseline 不得冒充本轮同轮证据。

## 未分类项、残余与关闭条件

| ID | 类别/影响 | 缺口/依据 | 承接方与下一动作 | 是否阻塞 |
|---|---|---|---|---|
| RES-CAPACITY | 参数基线冲突：启动说明为 120 项/3×40、7-bit；导出为 36 项/3×12、6-bit | 启动说明与导出 RTL 冲突，`LRQ-CAPACITY` open；只按实际导出端口建立可驱动合同 | 设计负责人/用户提供未变独立文档确认基线；确认后更新来源与场景 SC-CAPACITY-DOC-BASELINE | 阻塞 confirmed 结论；不阻塞对实际导出 top 的 inferred 测试 |
| RES-INFERRED | 全部 19 条需求无独立文档，仅 inferred | `document_mode=derive`、`documents={}` | 用户提供独立本地规格后重启相应阶段；当前保留 inferred | 影响验收级别（不能写 confirmed） |
| RES-OBS-CAUSE | 输出无 cause 向量，仅 entrance/forwardDChannel/uncacheReplay/ncReplay | OBS-CAUSE | 消费者合同或端口恢复；当前仅由历史/派生标志间接归因 | 未证明，不阻塞已导出字段比较 |
| RES-OBS-FULLFWD | C_DM full_fwd 快路径不可驱动（顶层无输入） | OBS-FULLFWD；生成 SV 恒 false | 独立配置/生产者确认；当前按恒 false 观察并保留配置边界 | 未证明残余 |
| RES-OBS-VEC-UOP-EXC | 未导出 uop/向量元数据与异常向量其余位 | OBS-UOP/VECMETA/EXCVEC | 端口恢复或上层承接；仅比较导出字段，不外推 | 未证明残余 |
| RES-OBS-DEBUG-STATS | 调试/取消/统计输出未导出（debugTopDown、validCount 等）或已删除端口 | OBS-DEBUG/STATS、已删除端口表 | 上层集成/离线设施；不伪造端口、不声称动态验证 | 未证明残余 |
| RES-OBS-RESET | 未复位寄存器初值（uop/vaddr/creditMessage/perf/lastRobHeadPtr/lastReplay） | OBS-RESET | 后续构建波形确认；当前测试先写后读、不假设 0 | 影响复位首拍结论 |
| RES-TIMING | 选择/s1 清空、s1_flushed、冷却 12/16 回绕、2048 specialMode、perf/credit 精确拍数 | 仅有 RTL 推断与候选说明，缺独立合同 | 后续同轮波形确认（guide_doc/ut_waveform.md）并保留 inferred | 影响精确 expected 确认 |
| RES-DELETED-CANCEL | storeAddr/DataWakeupCancel 端口已删除，无法验证 wakeup 被生产者撤销路径 | 导出端口表已删除 | 上层配置边界另行审查；出域记录 | 出域，不作动态通过 |
| RES-OOD | C_MF(12)、多 hot/零 cause、schedIndex 36..63、未调度/重复/同拍同槽反馈、同 MSHR 双 channel L2 hint | 设计规格合法域与源 assert | 上游 LDU/ROB/MSHR/L2 与设计负责人；域外单列不计合法通过 | 域外 |
| RES-PHASE | 本阶段尚未运行，所有 active 场景仍为 planned | 当前仅完成场景/矩阵/oracle 规划 | 后续实现/模板/运行阶段真实执行，保留原始 FAIL | 当前不计 PASS |

## 基础 API 事务与最小合法判据（阶段 9，inferred）

本阶段在 `ut_project/env/transactions.py` 与 `LoadQueueReplayEnv` 中实现事务 API；本节确定后续基础 API 测试（`@pytest.mark.api`）使用的最小合法事务与独立判据。所有条目依据现有设计与验证规格以及导出端口/源码中的接受条件整理，仍为 `inferred`（无独立输入文档），不新增需求 ID。

### 事务阶段区分（发射、接受、响应、结束）

- **请求发射（offered）**：生产者在某拍把事务字段驱动到对应通道（`io_alloc_0..2` 或 `io_enq_0..2`）且 `valid=1`。API 只在单拍呈现并随后清除，不隐式重发；`valid=0` 不算 offered。
- **接受（accepted）**：在时钟上升沿按合同生效。`alloc` 无 ready，当拍 `io_allocIndex_i` 为组合输出，沿后槽位占用并绑定 UID；`enq/feedback` 无 `enq_ready`，接受条件为 `valid && !cancelEnq && allocated(schedIndex)`（预沿状态），首次入队清 `pending`，反馈清 `scheduled`，完成反馈释放槽。`offer` 返回的 `accepted` 由独立账本按驱动输入历史推导，不等同于 API 调用返回。
- **响应（responded）**：仅 `io_replay_0..2` 为 `valid/ready` 握手；`fire = valid && ready` 在上升沿采样，lane `i` 只输出 `replayQueueIdx % 3 == i` 的槽。响应读取取有界窗口内**首个** fire，不按 expected 值筛选；同拍所有 lane 的 fire 都进入独立账本。
- **结束（completed / end）**：单笔事务结束为 `isLoadReplay=1, need_rep=0` 的完成反馈在上升沿被接受并恰好释放槽一次；场景结束调用 `finish(observe_cycles=..., require_settled=True)`，只推进显式观察窗并检查独立账本 `outstanding=0`，不自动补响应、不复位、不清债。复位中止记录为 `aborted`，不算正常完成。
- **字段与合法域校验**：事务记录拒绝未知/缺失字段、位宽越界和域外值；`cause` 只允许单 hot 0..11（`C_MF=12`、多 hot、零 cause 用于 `need_rep=1` 均拒绝）；`schedIndex` 仅 0..35；LqPtr/SqPtr 值与真实环形容量一致；`need_rep` 必须与 cause 是否非零一致（`need_rep=1` 需单 hot cause，`need_rep=0` 需全零 cause/None）；首次入队（`isLoadReplay=0`）要求 `need_rep=1`，反馈须指向已拥有且已调度槽；`enq`/反馈的 `robIdx` 槽身份与 `lqIdx` 必须匹配已分配 UID。

### 最小合法事务

1. 复位释放后空池，用 `AllocRequest(lane=0, valid=1, rob_idx=RobPtr(flag=0, value=0x10, is_former=0), lq_idx=LqPtr(flag=0, value=0x20))` 发射一次分配，记录当拍 `io_allocIndex_0` 得到槽 `s`（合法 0..35，且未被占用）；沿后独立账本拥有 `s`、`pending`。
2. 在 `s` 上发射最小首次入队 `EnqRequest(lane=0, valid=1, sched_index=s, rob_idx/lq_idx 同上, is_load_replay=0, need_rep=1, cause=C_DR(5), isvec=0, vaddr=0x40, fu_op_type=0x6, uop 字段固定见工厂 minimal_direct_enq, handled_by_mshr=0, mshr_id=0, 其余 rep_info 固定合法值)`。该事务为直接 cause（入队即非阻塞），不依赖任何 store/TLB/MSHR/L2 输入。
3. 置 `io_replay_ready=1`，在有限观察窗内接收首个 fire（期望 lane=`s%3`）；独立 expected 由输入历史与下列派生规则生成，不读取 DUT 内部或输出反推。
4. 以 `is_load_replay=1, need_rep=0, cause=None(全零)` 且同一 owner/`sched_index=s` 的完成反馈结束；确认槽释放、占用归零、有限观察窗内不再出现该 UID 的 replay valid。

### 独立判据（固定答案与性质）

- **分配**：当拍各有效 alloc lane 的 `allocIndex` 互不相同且在 0..35，未占用槽；沿后占用与 `replayAllocate`/`lqFull` 与独立账本一致。不把具体首槽号 0 当独立合同（只要求合法且未占用）。
- **接受**：`valid=1 && !cancelEnq && allocated(schedIndex)` 才接受；接受后首次入队清 `pending`，`need_rep=1` 反馈清 `scheduled`，`need_rep=0` 释放一次。错误 owner、未分配槽、未调度反馈、重复槽在 API/账本边界拒绝。
- **响应与 payload**：最小事务固定 expected：`lane=s%3`、`replayQueueIdx=s`、`vaddr=0x40`、`fullva=0x40`、`size=3`（`fuOpType[3:1]=3`）、`mask=0x00FF`（8B、低 4 位为 0）、`accessType_instrType=1`（标量）、`entrance=0x08`（C_DR 非 DM/UNCACHE）、`forwardDChannel=0`、`uncacheReplay=0`、`ncReplay=0`、`mshrId=0`（`handledByMSHR=0` 保留复位后存储值 0）、导出 `uop_exceptionVec_23/19/15/7/6=0`，其余导出 uop 字段、robIdx/lqIdx 与入队保存值逐字段一致。
- **成对/区分性控制**：`C_DM`/`C_UNCACHE` 的 `entrance=0x02` 与 `C_FF` 虽属高选择组但 `entrance=0x08`；`forwardDChannel` 仅 `C_DM`、`uncacheReplay` 仅 `C_UNCACHE`、`ncReplay` 需 `C_UNCACHE && nc`；向量事务 `instrType=2`、`size=alignedType`、`mask` 取入队保存值；标量 `mask` 由 `vaddr` 低 4 位与 `size` 独立生成。`assert_replay_payload` 必须逐字段报告所有差异，单一错字段/错 lane/错槽必须被识别。
- **完成义务**：每笔已接受 UID 在有限窗口内由完成反馈或复位中止结清；`finish(require_settled=True)` 在 `outstanding` 非空时失败而不是自动清债。未导出的 uop/向量/异常位、`C_MF`、非法索引、未调度/重复反馈等仍按既有残余/域外条目保留。

后续基础 API 测试（阶段 12）使用 `@pytest.mark.api` 与上述事务 API；本阶段仅实现接口、校验、账本与独立判据，不运行完整功能模板，也不声称 DUT 功能已通过。

## 结构化合同块

下方 `kind: verification` 块维护机器可读的 `scenarios` 与 `behavior_matrix`；正文与 YAML 使用同一批场景 ID，不另建平行计划 JSON。

```yaml
kind: verification
dut: LoadQueueReplay
behavior_matrix:
- scenario: SC-RESET-IDLE
  outcome: 异步复位期间无输出、释放后新 UID 正常完成
  status: planned
- scenario: SC-RESET-IDLE
  outcome: 未复位寄存器初值（OBS-RESET）
  status: gap
  reason: uop/vaddr/creditMessage/perf/lastRobHeadPtr/lastReplay 无复位分支，初值未定义；需后续实际构建与波形确认，本场景不假设为 0。
- scenario: SC-RESET-OUTSTANDING
  outcome: 各在途状态异步复位取消且旧 UID 不复现、新 UID 完成
  status: planned
- scenario: SC-RESET-OUTSTANDING
  outcome: 复位中止不计正常完成、占用归零
  status: planned
- scenario: SC-CAPACITY-FULL36
  outcome: 实际导出 36 项满池与 6-bit 索引边界
  status: planned
- scenario: SC-CAPACITY-FULL36
  outcome: 36/3×12 参数基线的独立依据
  status: gap
  reason: LRQ-CAPACITY 为 open；启动说明 120 项/3×40、7-bit 与实际导出 36 项/3×12、6-bit 冲突，需设计负责人/用户提供未变独立文档确认。
- scenario: SC-CAPACITY-DOC-BASELINE
  outcome: 120 项/3×40、7-bit 文档基线行为
  status: gap
  reason: 导出 top 仅暴露 36 槽与 6-bit 索引，无法驱动 120 项基线；启动说明未获独立确认，待负责人确认参数后补测。
- scenario: SC-CAPACITY-OOD-INDEX
  outcome: schedIndex/replayQueueIdx 36..63 域外索引
  status: out-of-domain
  reason: 超出实际导出 36 槽容量，属非法域；由上游 LDU/设计负责人承接，不用于正常激励。
- scenario: SC-ALLOC-SPARSE
  outcome: 稀疏 3-lane 有效组合的 rank 压紧合法分配与当拍 allocIndex
  status: planned
- scenario: SC-ALLOC-SPARSE
  outcome: 入队 ready/valid 背压义务
  status: na
  reason: io_enq_ready 输出已常量化删除（OBS-ENQREADY）；接受条件 valid&&!cancelEnq&&allocated(schedIndex)，本层不存在 ready 背压义务。
- scenario: SC-ALLOC-CONTIG-REFILL
  outcome: 连续分配、真实 FreeList refill 延迟与释放后重用
  status: planned
- scenario: SC-OWNER-LIFECYCLE
  outcome: 握手不释放、同槽再反馈更新、need_rep=0 恰好释放一次
  status: planned
- scenario: SC-OWNER-LIFECYCLE
  outcome: 入队 ready 背压
  status: na
  reason: 顶层无 enq_ready 输出（OBS-ENQREADY），入队为 valid&&!cancelEnq&&allocated(schedIndex) 的单向接受事件，不存在 ready 握手义务。
- scenario: SC-OWNER-REFEEDBACK-AGE
  outcome: 同槽再反馈不新增槽且保持首次分配年龄
  status: planned
- scenario: SC-OWNER-OOD-FEEDBACK
  outcome: 未调度/未分配/重复/同拍同槽反馈与释放
  status: out-of-domain
  reason: 超出上游 LDU 单 owner 与互斥反馈合法域；源 XSError 生成 SV 已删除；由上游 LDU/设计负责人承接，不计合法通过。
- scenario: SC-BANK-MOD3-ALL36
  outcome: 36 槽 mod3 固定 lane 映射与每 bank 12 项边界
  status: planned
- scenario: SC-BANK-PARALLEL-3LANE
  outcome: 三 bank 独立并行 valid/fire 与独立背压
  status: planned
- scenario: SC-ORDER-GROUP-PRIORITY
  outcome: 高组(DM/FF/UNCACHE)优先于低组（成对翻转控制）
  status: planned
- scenario: SC-ORDER-WINDOW
  outcome: ldWbPtr 精确/+1..+3 窗口/LQ 120 回绕与同掩码低索引
  status: planned
- scenario: SC-ORDER-AGE-FIRST-ALLOC
  outcome: 首次分配年龄、同拍端口顺序与再反馈不改年龄
  status: planned
- scenario: SC-HOLD-BACKPRESSURE-STABLE
  outcome: ready=false 期间 valid/UID/完整导出 payload 逐位稳定
  status: planned
- scenario: SC-HOLD-SEND-AND-RELOAD
  outcome: 握手同拍换入新 UID 与 redirect 取消保持项
  status: planned
- scenario: SC-COOLDOWN-THRESHOLD
  outcome: 连续握手 12/16 冷却边界与已握手 s1 清空
  status: planned
- scenario: SC-COOLDOWN-THRESHOLD
  outcome: 冷却阈值 12 与 4-bit 回绕相位的独立依据
  status: gap
  reason: 阈值 12、ColdDownCycles=16 与 4-bit 饱和/回绕来自 RTL 常量与候选说明，缺少独立设计合同；本阶段按 inferred 计划并以波形确认，确认前不作 confirmed。
- scenario: SC-CAUSE-MA-STORE-READY
  outcome: C_MA 指针/ready 向量/upper/sqEmpty/strict 正反例
  status: planned
- scenario: SC-CAUSE-MA-WAKEUP
  outcome: 延迟 storeAddrWakeup 身份/物理窗口匹配与反例
  status: planned
- scenario: SC-CAUSE-MA-WAKEUP
  outcome: storeAddrWakeup 被生产者撤销（cancel 端口）
  status: out-of-domain
  reason: storeAddrWakeupCancel 未在导出 top 中，无法驱动；按配置边界出域，由上层集成审查承接，不宣称动态验证。
- scenario: SC-CAUSE-FF-ENQ-FAST
  outcome: 入队当拍延迟 data wakeup 或当拍 storeDataWrite 快路径正反例
  status: planned
- scenario: SC-CAUSE-FF-RESIDENT
  outcome: 驻留 C_FF data ready 指针/向量/延迟 wakeup 正反例
  status: planned
- scenario: SC-CAUSE-TM-HINT-SLOW
  outcome: tlb_full/慢 hint/replay_all/非对齐头历史与普通 load 负例
  status: planned
- scenario: SC-CAUSE-TM-FAST-AND-SPECIALREQ
  outcome: fast_tlb_hint 选择拍唤醒与 specialModeRequest 正反例
  status: planned
- scenario: SC-CAUSE-DM-REFILL
  outcome: 两 channel loadWakeup 当前/前/前前历史与错 ID 负例
  status: planned
- scenario: SC-CAUSE-DM-REFILL
  outcome: C_DM full_fwd 快路径
  status: gap
  reason: 顶层无 full_fwd 输入，生成 SV 等价恒 false（OBS-FULLFWD）；该 C_DM 快路径不可驱动/不可观察，需独立配置或生产者确认。
- scenario: SC-CAUSE-DM-L2HINT
  outcome: 两 channel L2 hint lastBeat×keyword beat 选择与一拍延迟/错 ID beat 负例
  status: planned
- scenario: SC-CAUSE-DM-L2HINT
  outcome: 同 MSHR 两 channel 同时 L2 hint
  status: out-of-domain
  reason: 源 assert 将同一 MSHR 两 channel 同时 L2 hint 列为非法域；由上游 TLB/L2/MSHR 承接，不作为合法激励。
- scenario: SC-CAUSE-DM-NONMSHR
  outcome: handledByMSHR=false 保持阻塞与 redirect 清理
  status: planned
- scenario: SC-CAUSE-DIRECT
  outcome: C_DR/C_WF/C_BC/C_NK 入队即解锁并重选
  status: planned
- scenario: SC-CAUSE-RAR-RAW
  outcome: C_RAR/C_RAW full 标志与环形指针/窗口解除正反例
  status: planned
- scenario: SC-CAUSE-SMF
  outcome: C_SMF sqDeqPtr 解除正反例与 SQ 四圈回绕
  status: planned
- scenario: SC-CAUSE-UNCACHE
  outcome: C_UNCACHE mmio/nc 完整 LqPtr 匹配与派生标志
  status: planned
- scenario: SC-CAUSE-OOD-MF
  outcome: C_MF(12)、多 hot cause、need_rep=1 零 cause
  status: out-of-domain
  reason: C_MF 源码含 assert(false)/TODO；多 hot/零 cause 与上游 PriorityEncoderOH 单 hot 生产者矛盾；域外记录不计合法通过。
- scenario: SC-PAYLOAD-SCALAR
  outcome: 标量导出字段、fullva 零扩展、size/mask 派生、exceptionVec 5 位清零
  status: planned
- scenario: SC-PAYLOAD-SCALAR
  outcome: 未导出 uop 字段
  status: gap
  reason: OBS-UOP：顶层仅导出 uop 子集，其余字段无端口；需消费者合同或端口恢复，不比较也不声称已验证。
- scenario: SC-PAYLOAD-VECTOR
  outcome: 向量 instrType/size=alignedType/mask=保存值及导出字段
  status: planned
- scenario: SC-PAYLOAD-VECTOR
  outcome: 向量扩展元数据（elemIdx/mbIndex/regOffset 等）
  status: gap
  reason: OBS-VECMETA：向量扩展元数据未导出；本层仅比较导出字段，其余需消费者合同或端口恢复。
- scenario: SC-PAYLOAD-ENTRANCE-FLAGS
  outcome: entrance 仅 DM/UNCACHE 为 0x02，forwardDChannel/uncacheReplay/ncReplay 派生
  status: planned
- scenario: SC-PAYLOAD-ENTRANCE-FLAGS
  outcome: 每槽完整 cause 向量直接观察
  status: gap
  reason: OBS-CAUSE：输出 cause 向量未导出，仅能由激励历史与 entrance/flags 间接归因；需消费者合同或独立端口证据。
- scenario: SC-REDIRECT-CANCEL-STATES
  outcome: 各在途状态 redirect 取消、s1 抑制、同拍 alloc 旧 UID 不重现、幸存者完成
  status: planned
- scenario: SC-REDIRECT-RELEASE-OVERLAP
  outcome: redirect 与完成反馈同拍同槽仅释放一次且 cancelEnq 生效
  status: planned
- scenario: SC-RECYCLE-MULTI-ROUND
  outcome: 多圈池回收、真实 refill 延迟与无旧身份残留
  status: planned
- scenario: SC-SPECIAL-ENTRY-EXIT
  outcome: 2048 周期阈值进入与头移动/非 load/redirect 退出
  status: planned
- scenario: SC-SPECIAL-ENTRY-EXIT
  outcome: specialMode 2048 阈值与输出一级寄存的独立依据
  status: gap
  reason: 阈值 2048 与输出拍来自候选说明/RTL 推断，缺独立设计合同；本阶段按 inferred 测试并用波形确认，不写 confirmed。
- scenario: SC-SPECIAL-SELECTION-LIMIT
  outcome: specialMode 期间仅 lqIdx==ldWbPtr 可被选择
  status: planned
- scenario: SC-SPECIAL-REQUEST-CTM
  outcome: specialModeRequest 标记 C_TM 不等待 TLB 与普通反例
  status: planned
- scenario: SC-STATUS-PERF
  outcome: 13 个 perf 映射、两级寄存相位与 6-bit 零扩展
  status: planned
- scenario: SC-STATUS-PERF
  outcome: 调试/统计/扩展输出与未复位统计初值
  status: gap
  reason: OBS-PERF/STATS/DEBUG：perf 变量无复位分支，debugTopDown/validCount/直方图/累计统计未导出；需构建波形确认初值并由上层/离线设施承接统计。
- scenario: SC-STATUS-CREDIT
  outcome: creditUpdate_returned/snapshot_valid/bits/borrowAllowed 相位与内容
  status: planned
- scenario: SC-STATUS-OCCUPANCY
  outcome: lqFull/replayAllocate 随占用/释放/取消/复位准确变化
  status: planned
- scenario: SC-IDLE-EMPTY
  outcome: 空闲/无效输入不产生 replay_valid 或占用变化
  status: planned
- scenario: SC-IDLE-NEGATIVE-ISOLATION
  outcome: 错 id/旧提示/旧反馈/禁用 payload 不解除阻塞、不污染已释放槽位
  status: planned
scenarios:
- id: SC-RESET-IDLE
  requirement: LRQ-RESET
  stimulus: 在无槽位占用的空闲前态下，将异步高有效 reset 在时钟上升沿与沿间断言并释放；释放后由生产者按合法 alloc→首次 need_rep=1 入队（isLoadReplay=0，单 hot cause）→replay
    握手→isLoadReplay=1/need_rep=0 完成反馈驱动一个新 UID。逐拍在上升沿采样 replay_0..2_valid/payload、lqFull、replayAllocate、perf 与 creditUpdate
    输出。
  expected: reset 断言期间 replay_0..2_valid=0、lqFull=0、replayAllocate=0；释放后无旧 UID 输出，新 UID 完成 alloc→入队→握手→释放全流程；未复位寄存器（uop/vaddr/credit/perf）不作为期望值来源。
  oracle: 独立所有权/状态账本（从驱动输入历史推导）与设计规格 LRQ-RESET 异步复位合同（inferred，LoadQueueReplay.sv L10482-L10905）；不读取 DUT 内部矩阵。
  completion: 观察 reset 断言期间与释放后有限窗口无旧 UID；新 UID 在 replay 握手沿被比较并正常反馈释放，占用归零；未复位寄存器初值按 OBS-RESET 留残余。
  status: active
- id: SC-RESET-OUTSTANDING
  requirement: LRQ-RESET
  stimulus: 分别建立含 pending、阻塞（如 C_TM/C_MA）、s1 保持且 ready=0、连续握手冷却、ROB 头长期驻留（specialMode 进入）等状态的占用前态；在其中一个状态断言异步 reset 并释放，再由生产者提交新
    UID（alloc→入队→握手→反馈）。逐拍采样 replay_valid/payload、lqFull、replayAllocate 与状态输出。
  expected: reset 断言后所有旧 UID 不再出现有效 replay；占用输出清零；被 reset 中断的事务不计正常完成；释放后新 UID 完整走通且不携带旧身份。
  oracle: 独立在途 UID 账本（区分正常完成/取消/复位中止）与异步复位合同（inferred）。
  completion: 覆盖各前态的 reset 断言沿与释放后有限窗口，确认旧 UID 静默、占用为零；新 UID 握手并在反馈后释放，占用归零。
  status: active
- id: SC-CAPACITY-FULL36
  requirement: LRQ-CAPACITY
  stimulus: 复位释放后由生产者按合法 credit/预分配前缀连续驱动 io_alloc_0..2_valid，等待真实 FreeList refill 窗口直到 36 个槽全部被占用；逐拍采样当拍 allocIndex_0..2、后续
    replayQueueIdx、lqFull 与 replayAllocate；随后通过合法完成反馈逐个释放并核对占用归零。
  expected: 全部分配槽号在 0..35 且当拍各有效 lane 互不相同；36 槽全部被拥有时 lqFull=1，任一槽被拥有时 replayAllocate=1；无有效输出引用未拥有槽；释放后 lqFull/replayAllocate
    归零。
  oracle: 独立槽位/容量账本与导出端口实际 36 项（3 bank × 12）及 6-bit 索引合同（inferred，来自导出端口位宽与 AgeDetector 12-bit/FreeList 36-bit 位图）；启动文档 120
    项/3×40、7-bit 差异保持 open。
  completion: 36 槽均被合法分配并观察到满池边界；随后全部合法反馈释放，占用归零且无额外输出。
  status: active
- id: SC-CAPACITY-DOC-BASELINE
  requirement: LRQ-CAPACITY
  stimulus: 若设计负责人确认启动说明的 120 项/3×40、7-bit schedIndex/replayQueueIdx 参数基线为独立合同，则需在对应参数构建上按该容量驱动满池分配与索引边界；当前导出 top 仅有 36 槽与
    6-bit 端口，无法驱动该基线。
  expected: 在独立参数基线确认前无法定义可执行 expected；不得用实际导出 36 槽结果代替 120 项基线结论。
  oracle: 尚无独立确认来源（pending-owner-confirmation）；仅候选启动说明，不构成独立 oracle。
  completion: 设计负责人/用户提供未变独立文档确认参数基线并更新来源后，重开本场景补测；当前保持 deferred 并披露未证明范围。
  status: deferred
  reason: LRQ-CAPACITY 为 open：启动说明 120 项/3×40、7-bit 与实际导出 36 项/3×12、6-bit 冲突；导出 top 不支持该基线，需设计负责人/用户提供独立未变文档后确认并补测。
- id: SC-CAPACITY-OOD-INDEX
  requirement: LRQ-CAPACITY
  stimulus: 域外项：在反馈 schedIndex/replayQueueIdx 上驱动 36..63 或以 36..63 作为正常槽索引。
  expected: 不属于合法激励域，不用于正常功能事务，也不计作通过。
  oracle: 实际导出容量 36 槽、合法索引 0..35；36..63 超出容量域。
  completion: 无需执行；由上游 LDU/设计负责人承担合法索引保证，作为域外记录保留。
  status: out-of-domain
  reason: schedIndex/replayQueueIdx 36..63 超出实际导出 36 槽容量，设计规格列为非法域；不由正常激励驱动，不声称动态验证。
- id: SC-ALLOC-SPARSE
  requirement: LRQ-ALLOC
  stimulus: 复位后由生产者逐拍在 io_alloc_0..2_valid 上施加合法稀疏组合（单 lane、任一两 lane、三 lane、无效 lane 间隔），携带合法 robIdx/lqIdx；当拍采样 allocIndex_0..2
    组合输出，沿后采样 replayAllocate/lqFull，并在后续入队/replay 中核对与 UID 对应的 robIdx/lqIdx。
  expected: 每个有效 alloc lane 得到合法且互不相同的槽号 0..35，rank 按 lane 顺序压紧（无效 lane 不占槽）；时钟沿后对应槽被占用且绑定该 robIdx/lqIdx，无效 alloc 不产生占用。
  oracle: 独立槽位/容量/UID 绑定账本（不读 FreeList 内部窗口/位图）；allocIndex 当拍组合语义与沿后占用更新来自 LRQ-ALLOC inferred 合同。
  completion: 所有合法接受的 alloc UID 被入队、握手并完成释放或取消；占用归零，无幽灵分配。
  status: active
- id: SC-ALLOC-CONTIG-REFILL
  requirement: LRQ-ALLOC
  stimulus: 复位释放后由生产者连续多拍驱动满前缀 io_alloc_0..2_valid（3 lane 连续压力），等待真实 FreeList refill 窗口；随后对部分 UID 发完成反馈释放并再次分配，覆盖分配与释放交替边界。每拍采样
    allocIndex_0..2、replayAllocate、lqFull 与最终完成。
  expected: allocIndex 随真实窗口/refill 逐拍给出合法且当拍不同的槽；已占用数不超过 36；rank 压紧；释放后的槽按真实回收延迟重新可用，不假设同拍立即可分配；replayAllocate/lqFull 与独立账本逐拍一致。
  oracle: 独立容量/窗口/refill 账本（依据真实外部 allocIndex 序列与反馈历史，不复制 FreeList 内部寄存器）；回收延迟标记为待运行确认。
  completion: 所有接受 UID 逐身份完成释放，占用归零；连续分配、等待 refill 与复用序列均被核对。
  status: active
- id: SC-OWNER-LIFECYCLE
  requirement: LRQ-OWNER
  stimulus: 合法 alloc 得到槽 s 与 UID U；生产者以 valid=1、isLoadReplay=0、need_rep=1、单 hot cause、schedIndex=s 在上升沿完成首次入队；在 replay_i_valid&&ready
    上升沿完成握手；随后在反馈 lane 以 isLoadReplay=1、need_rep=1、schedIndex=s 更新同槽元信息/原因并再次调度握手；最后以 isLoadReplay=1、need_rep=0、schedIndex=s
    提交完成反馈。逐拍采样 replay_valid/ready 握手、replayQueueIdx、replayAllocate 与 payload。
  expected: 首次入队仅在 valid&&!cancelEnq&&allocated(schedIndex) 时被接受；replay 握手不释放槽（replayAllocate 仍为 1）；need_rep=1 反馈更新元信息/原因且不新增槽；need_rep=0
    反馈恰好释放一次，槽不再产生有效输出；该 UID 不重复调度。
  oracle: 独立 UID/槽位所有权账本（从 alloc/enq/反馈输入历史与握手输出推导）；LRQ-OWNER inferred 合同。
  completion: 该 UID 逐身份结清（每次握手被比较、最终释放恰好一次）；占用归零；无重复调度或释放。
  status: active
- id: SC-OWNER-REFEEDBACK-AGE
  requirement: LRQ-OWNER
  stimulus: 同一 bank 内分配两个槽 a、b，使 a 首次分配早于 b；先握手 a，再以同槽 isLoadReplay=1、need_rep=1 的反馈更新 a 的 cause/元信息；随后令 a、b 均成为可调度项并保持 ready，观察选择顺序。
  expected: 同槽再反馈不新增槽且不改变 a 的首次分配年龄；a 仍比 b 年长并在同组同窗口下先被选择；a 的元信息/原因按新反馈更新。
  oracle: 独立首次分配顺序年龄账本 + 反馈历史；不读 DUT AgeDetector/allocated 内部状态。
  completion: a、b 按期望顺序各握手一次并完成释放；观察证明再反馈后年龄保持；占用归零。
  status: active
- id: SC-OWNER-OOD-FEEDBACK
  requirement: LRQ-OWNER
  stimulus: 域外项：对未分配/未调度槽提交反馈，对同一槽重复反馈，同拍多 lane 对同一槽反馈或释放，或以 isLoadReplay/need_rep 与 cause 不一致的编码提交。
  expected: 不属于合法行为域，不计作通过；不能用于正常激励凑覆盖。
  oracle: 上游 LDU 单 owner 与同拍互斥反馈合法域；DUT 源 XSError 已在生成 SV 中删除，不能作为运行时保护。
  completion: 无需正常执行；由上游 LDU/ROB 与设计负责人承担合法反馈身份与互斥，作为域外残余记录。
  status: out-of-domain
  reason: 未调度/未分配槽反馈、重复反馈、同拍多 lane 同槽反馈/释放与原因不一致超出合法域；源 XSError 未保留；由上游 LDU 与设计负责人承接，不计合法通过。
- id: SC-BANK-MOD3-ALL36
  requirement: LRQ-BANK
  stimulus: 合法分配覆盖 0..35 全部 36 个槽（含三个 mod3 余数），令每 bank 12 项均具备可调度候选；在 replay 握手沿采样 lane 0..2 的 valid、ready 与 payload/replayQueueIdx；逐项核对后被反馈释放。
  expected: lane i 的有效输出只携带 replayQueueIdx % 3 == i 的槽号；每 bank 覆盖 12 项（i, i+3, ..., i+33）；槽号始终在 0..35；多个槽可在同一拍由不同 lane 输出。
  oracle: 独立 slot→bank 映射（slot%3）与容量账本（依据合同；不读 AgeDetector 内部或 allocated 矩阵）。
  completion: 36 个槽均至少一次在对应 lane 的真实握手被观察到并逐身份释放；每 bank 12 项边界核对完成，占用归零。
  status: active
- id: SC-BANK-PARALLEL-3LANE
  requirement: LRQ-BANK
  stimulus: 在三个 bank 各放置至少一个可调度项；分别驱动 ready_0..2 为全高、单 lane 低其余高、全低再恢复，逐拍采样各 lane 的 valid/ready/fire 与 replayQueueIdx。
  expected: 三个 bank 的选择与握手彼此独立，单 lane 背压不阻塞其他 bank；每个 lane 只输出本 bank 槽；在 ready 恢复的上升沿完成对应握手；无跨 bank 串槽或重复调度。
  oracle: 独立 bank 映射 + 逐 lane 握手历史账本。
  completion: 三 bank 项均在独立 ready 模式下被真实握手并释放；各拍 valid 与 fire 与独立握手历史一致；占用归零。
  status: active
- id: SC-ORDER-GROUP-PRIORITY
  requirement: LRQ-ORDER
  stimulus: 在同一 bank 内放置已解除阻塞的低组 cause 候选（如 C_DR）与高组 cause 候选（C_DM/C_FF/C_UNCACHE），均处于可调度状态且年龄不同；保持 ready，观察被选 replayQueueIdx
    序列；再做成对控制：把同一槽的 cause 在高/低组间翻转，观察选择结果变化。
  expected: 存在高组可调度项时先选高组，低组即使更老也不抢先；高组内部再按头窗口/年龄规则；成对翻转 cause 后选择结果随之改变（区分“只按最老”错误算法）。
  oracle: 独立优先/头窗口/年龄参考模型（不读 DUT 内部掩码/年龄矩阵）；LRQ-ORDER inferred 合同。
  completion: 所有候选按期望顺序被真实握手并释放；成对控制展示可检查差异；占用归零。
  status: active
- id: SC-ORDER-WINDOW
  requirement: LRQ-ORDER
  stimulus: 同一 bank 内构造 lqIdx 等于 ldWbPtr 的精确项、处于 ldWbPtr+1/+2/+3 窗口的候选、以及窗口外候选（可调度同组）；覆盖 LQ 120 项环形指针 119→0 回绕边界与同掩码多候选取 bank
    内低索引；保持 ready 观察选择顺序，再用头指针移动成对控制翻转期望赢家。
  expected: 组内优先匹配 ldWbPtr 精确项；无精确项时 +1..+3 任一项优先于窗口外项（窗口内同掩码取 bank 内低索引，不按 +1/+2/+3 或年龄细分）；无头/窗口匹配时才使用首次年龄；回绕按 120 项环形语义而非
    2 幂截断。
  oracle: 独立 120 项环形 LqPtr 与头窗口优先模型；不读 DUT 内部匹配掩码。
  completion: 精确/窗口/非窗口与回绕样本均按预期被选并释放；头指针移动成对控制产生不同赢家；占用归零。
  status: active
- id: SC-ORDER-AGE-FIRST-ALLOC
  requirement: LRQ-ORDER
  stimulus: 同一 bank、同组、无头/窗口匹配下放置多个候选：不同拍分配的年龄顺序与槽号顺序相反，并包含同拍多 alloc（端口顺序）；对较老槽做同槽 need_rep=1 再反馈（不改变首次年龄）后保持 ready 观察顺序。
  expected: 选择更老者优先；同拍多分按 alloc 端口小者更老；不以槽号/ROB 数值/最近反馈时间作年龄；再反馈不重置首次分配年龄。
  oracle: 独立分配顺序年龄模型（按 alloc 有效 lane 端口顺序与首次分配拍）；不读 DUT AgeDetector 或 allocated 矩阵。
  completion: 各候选按首次年龄顺序真实握手并逐个释放；同拍多 alloc 与再反馈控制均被区分；占用归零。
  status: active
- id: SC-HOLD-BACKPRESSURE-STABLE
  requirement: LRQ-HOLD
  stimulus: 令某槽被选中进入 s1 并由生产者观察 replay_i_valid=1；在接收侧保持 io_replay_i_ready=0 多个连续周期（其他 lane 独立），每个上升沿采样 valid 与全部导出 payload
    字段并记录 UID/replayQueueIdx；随后在某一上升沿置 ready=1 完成握手，继续保持后续拍观察。
  expected: ready=0 期间 valid 保持 1 且 UID、replayQueueIdx 与全部适用 payload 字段逐位稳定，不重复调度；ready=1 的上升沿完成一次握手；握手后该槽不重复输出，槽位保持占用直到反馈释放。
  oracle: 独立握手/UID 历史与保存的合法入队 payload 记录。
  completion: 每个进入 s1 的 UID 在有限窗口内完成握手或被取消；背压期 payload 稳定且无重复调度；所有被接受 UID 最终释放，占用归零。
  status: active
- id: SC-HOLD-SEND-AND-RELOAD
  requirement: LRQ-HOLD
  stimulus: 连续放置多个可调度候选项；逐拍切换 ready 使同一上升沿发生 replay fire 与新 s0 选择换入 s1；期间对另一处于保持状态的 lane 的 s1 UID 施加匹配 redirect（以及非匹配控制），并保持
    ready=0 观察 valid 取消。
  expected: fire 沿时原 s1 清空并按规则换入正确的新 UID（不重复旧 UID）；匹配 redirect 取消保持中的 s1，使其不再输出；非匹配 redirect 不影响保持项；每次握手/取消的 UID 唯一。
  oracle: 独立握手/UID 账本 + redirect flush 模型 + 选择优先模型。
  completion: 所有进入 s1 的 UID 均被恰好一次握手或取消；fire+换入同拍与 redirect 取消均被观察；占用归零。
  status: active
- id: SC-COOLDOWN-THRESHOLD
  requirement: LRQ-COOLDOWN
  stimulus: 准备充足可调度项，逐拍保持 io_replay_ready=1 使单 lane 连续多次握手跨越 coldCounter 11→12 边界并进入冷却；观察握手后 valid 是否清空、冷却期间是否禁新选择；随后在冷却前/后改变
    ready 打断连续握手并再恢复，另施加 redirect 恢复；逐拍采样 valid/ready/fire 序列。
  expected: 连续握手使计数递增；计数>=12（阈值 12）时禁止接入新选择，但已有效 s1 在握手后仍必须清空（valid 下降，不重复保留旧请求）；无连续握手时计数回到 0 允许再选；4-bit 计数与 16 循环饱和/回绕边沿按
    inferred 合同核查并以波形确认；每次 fire 唯一。
  oracle: 独立握手历史推导的冷却计数模型（阈值 12、4-bit 回绕；不读 DUT coldCounter 寄存器）；精确边沿另列待波形确认。
  completion: 12/16 边界与冷却窗口被真实握手序列覆盖，已握手 s1 清空而非重复；打断后计数归零与恢复可观察；所有 UID 恰好一次握手或取消并释放。
  status: active
- id: SC-CAUSE-MA-STORE-READY
  requirement: LRQ-CAUSE-MA
  stimulus: 入队单 hot C_MA(2) 槽，记录 blockSqIdx=addr_inv_sq_idx 与 strict=loadWaitStrict；正例分别施加：stAddrReadySqPtr 越过 blockSqIdx；非
    strict 下 stAddrReadyVec[blockSqIdx.value]=1 且 blockSqIdx<physicalUpperSqIdx；sqEmpty=1。反例成对：strict=1 仅 ready 位/向量变化、ready
    向量错位、physicalUpper 未覆盖、错 flag/value、后续释放条件不满足。逐拍采样目标槽 replay_valid 出现拍与触发条件。
  expected: 正例在相应合法条件成立拍后解除阻塞并可被选择输出；strict=1 时 ready 位/向量路径不解除；错误 SQ/flag、窗口/upper 不满足与无关 ready 不解除；解除仅由合法输入与合同延迟推导。
  oracle: 独立 store 地址依赖模型（SqPtr 64 项×flag 环形比较、ready 向量、physicalUpper 窗口、strict 门控）；不读 DUT blocking/strict 寄存器。
  completion: 每个正例槽在预期窗口内握手并释放；每个反例先在完整延迟/窗口内保持阻塞，再用合法条件清理；占用归零。
  status: active
- id: SC-CAUSE-MA-WAKEUP
  requirement: LRQ-CAUSE-MA
  stimulus: 入队单 hot C_MA(2) 阻塞槽；在 storeAddrWakeup_0/1 端口驱动 valid 与 sqIdx（full SqPtr：两 flag+value），覆盖与 blockSqIdx 匹配且位于 sqDeqPtr
    物理队列窗口内、以及匹配但窗口外、错 flag/value、无效 lane、禁用 payload 反例；按本地一级延迟后判断释放。逐拍采样 replay_valid 时机。
  expected: 匹配且在物理队列窗口内的延迟 addr wakeup 经本地一级延迟后解除阻塞；窗口外/错 SQ/错 flag/无效 lane 不解除；解除不得提前到输入当拍（除合法组合条件外）。
  oracle: 独立 SqPtr 物理窗口与本地延迟模型（withInPhysicalQueue 语义）；不读 DUT blocking。
  completion: 正例在合同延迟后握手；反例在完整延迟链内保持阻塞后被合法条件清理；占用归零。
  status: active
- id: SC-CAUSE-FF-ENQ-FAST
  requirement: LRQ-CAUSE-FF
  stimulus: 在同一个上升沿完成 C_FF(4) 首次入队（isLoadReplay=0、need_rep=1、data_inv_sq_idx）与快路径条件之一：延迟 storeDataWakeup 匹配 data_inv_sq_idx，或当拍
    storeDataWrite 匹配 data_inv_sq_idx；反例：错 SQ/flag、错误 lane、无效 valid、禁用 payload、无关 sqIdx。随后保持 ready 观察该槽是否无需再等待即可被选择。
  expected: 入队当拍匹配的延迟 data wakeup 或当拍 storeDataWrite 使 C_FF 槽直接非阻塞，可在后续选择中被输出；错误 SQ/flag/禁用 payload 不触发快路径，保持阻塞。
  oracle: 独立 store data 依赖模型（区分入队当拍快路径与驻留延迟路径；延迟 wakeup 与当拍 write 语义）；不读 DUT blocking。
  completion: 正例 UID 在预期窗口内握手并完成释放；反例在完整延迟窗口内保持阻塞后由合法条件清理；占用归零。
  status: active
- id: SC-CAUSE-FF-RESIDENT
  requirement: LRQ-CAUSE-FF
  stimulus: 入队 C_FF(4) 但不满足入队快路径，使槽驻留阻塞；随后分别施加合法解除：stDataReadySqPtr 越过 blockSqIdx、stDataReadyVec[blockSqIdx.value]=1、sqEmpty=1、延迟
    storeDataWakeup 匹配 blockSqIdx；反例：错 SQ/flag、错误 ready 位、无效 lane 与未匹配 wakeup。逐拍采样 replay_valid 时机。
  expected: 驻留 C_FF 槽仅在上述合法 data ready 条件成立后解除（延迟 wakeup 经本地一级延迟）；错误身份/未就绪不解除；入队快路径与驻留路径在观察上可区分。
  oracle: 独立 store data 依赖模型（ready 指针/向量、sqEmpty、延迟 wakeup）；不读 DUT blocking。
  completion: 正例在预期窗口内握手并释放；反例保持阻塞后在合法条件下清理；占用归零。
  status: active
- id: SC-CAUSE-TM-HINT-SLOW
  requirement: LRQ-CAUSE-TM
  stimulus: 入队单 hot C_TM(3) 槽并记录 tlb_id/tlb_full/rep_from_unalign_head；分别施加：tlb_full=1；慢 tlb_hint_resp.valid 且 id 匹配（或 replay_all=1）经本地一级延迟；rep_from_unalign_head=1
    时使用再前一拍历史慢 hint；反例：错 id、replay_all=0 且错 id、过期历史 hint、普通 load（rep_from_unalign_head=0）遇到再前一拍 hint、无 hint。逐拍采样 replay_valid
    时机。
  expected: tlb_full=1 入队即不阻塞；匹配慢 hint 经本地一级延迟解除；额外历史 hint 仅对 rep_from_unalign_head 有效，普通 load 不消费；错 id/过期 hint 不解除。
  oracle: 独立 TLB 身份/延迟/历史窗口模型（tlb_hint_resp 一级延迟与再前一拍历史；普通/非对齐头差异）；不读 DUT blocking/tlbHintId。
  completion: 正例在预期延迟内握手；反例在完整历史链内保持阻塞后由合法 hint 清理；占用归零。
  status: active
- id: SC-CAUSE-TM-FAST-AND-SPECIALREQ
  requirement: LRQ-CAUSE-TM
  stimulus: 阻塞 C_TM 槽处于可选集合时，在选择拍驱动 fast_tlb_hint.valid 且 id 匹配（及错 id 对照），观察其能否当拍进入低组候选并被选择；另在入队 C_TM 拍驱动 specialModeRequest=1
    与 0 对照（并含 specialMode 有效时 lqIdx==ldWbPtr 的情形），观察是否等待 TLB/常规 hint。
  expected: 匹配 fast_tlb_hint 可在选择拍直接唤醒阻塞 C_TM 并参与选择；错 id 无效；入队当拍 specialModeRequest=1 的 C_TM 不阻塞、无需 TLB 唤醒，普通 C_TM（标记为 0）仍需等待匹配
    hint；标记仅由特定来源请求合法产生。
  oracle: 独立 fast hint 当拍选择唤醒模型与 specialModeRequest 来源门控模型（inferred）；不读 DUT 内部 mask。
  completion: fast hint 正例与错 id 控制、specialModeRequest 正反例均被真实输出/等待行为区分；所有正例握手并释放，反例后续由合法 hint 清理；占用归零。
  status: active
- id: SC-CAUSE-DM-REFILL
  requirement: LRQ-CAUSE-DM
  stimulus: 入队 C_DM(6) 且 handledByMSHR=1、mshr_id=m 的槽；在 loadWakeup_0/1 驱动 valid+mshrId，覆盖当前拍、前一拍（本地一级延迟）以及 rep_from_unalign_head=1
    时再前一拍历史匹配；反例：错 mshrId、过旧孤立 refill（历史窗口外）、普通 load 仅遇再前一拍 refill、无 refill。逐拍采样目标槽 replay_valid 时机与握手拍 mshrId。
  expected: handledByMSHR=1 的 C_DM 在当前/上一拍匹配 loadWakeup 时按延迟解除；rep_from_unalign_head 额外允许再前一拍；错 ID/过旧孤立 refill/普通 load 不消费额外历史；握手拍
    mshrId 保留。
  oracle: 独立 MSHR refill 历史窗口与延迟模型（当前/前/前前）；不读 DUT blocking/missMSHRId。
  completion: 正例在对应窗口内握手并完成释放；反例保持阻塞至合法条件后清理；占用归零；full_fwd 删除边界按残余记录。
  status: active
- id: SC-CAUSE-DM-L2HINT
  requirement: LRQ-CAUSE-DM
  stimulus: 入队 C_DM(6) 且 handledByMSHR=1、保存 last_beat 属性的槽；在 l2_hint_0/1 驱动 valid、sourceId 与 isKeyword，覆盖匹配 sourceId 的当前 beat
    与另一 beat、last_beat 两取值 × isKeyword 两取值的组合；反例：错 sourceId、错误 beat/过旧 hint、未匹配 keyword。逐拍采样 replay_valid 时机。
  expected: 按 isKeyword 与已保存 dataInLastBeat 选中的当前 beat 可当拍解除；另一 beat 的解除经一拍寄存延迟；错 id/beat/旧 hint 不解除；两 channel 同一 MSHR 重复命中属源断言域外，不作为合法激励。
  oracle: 独立 L2 hint beat/keyword 选择与一拍延迟模型；不读 DUT blocking/dataInLastBeat 寄存器。
  completion: 两 channel × lastBeat × keyword 正例与错身份反例被区分；正例握手并释放，反例阻塞后清理；占用归零。
  status: active
- id: SC-CAUSE-DM-NONMSHR
  requirement: LRQ-CAUSE-DM
  stimulus: 入队 C_DM(6) 且 handledByMSHR=0 的槽，随后驱动匹配该 mshr_id 的 loadWakeup 与 L2 hint（含两 channel）；无 full_fwd 输入可驱动；观察一段完整延迟窗口后通过合法
    redirect 清理该槽。
  expected: handledByMSHR=0 的 C_DM 保持阻塞，匹配 refill/L2 hint 不解除（导出配置无 full_fwd，等价恒 false）；随后 redirect 取消该槽并释放，不产生有效 replay 输出。
  oracle: 导出配置合同：full_fwd 输入已删除（OBS-FULLFWD），非 handled C_DM 保持阻塞；redirect needFlush 取消模型。
  completion: 在完整延迟/hint 窗口内观察该槽无有效输出；redirect 后占用归零且旧 UID 不再出现。
  status: active
- id: SC-CAUSE-DIRECT
  requirement: LRQ-CAUSE-OTHER
  stimulus: 分别入队单 hot 的 C_DR(5)、C_WF(7)、C_BC(8)、C_NK(11) 槽（各自合法 payload）；保持 ready，观察入队沿后何时可被选择输出，并完成 replay 握手、同槽再反馈与 need_rep=0
    释放。
  expected: 四种直接 cause 入队即 blocking=false，下一拍起可参与选择；输出顺序遵循优先/头窗口/年龄规则；握手不释放，反馈完成后恰好释放一次。
  oracle: 独立 cause 直通模型 + 选择/所有权账本（inferred）；不读 DUT blocking。
  completion: 四种 cause 均被真实握手并正常反馈释放；占用归零，无重复调度。
  status: active
- id: SC-CAUSE-RAR-RAW
  requirement: LRQ-CAUSE-OTHER
  stimulus: C_RAR(9)：入队时 rarFull=1 且 uop.lqIdx 晚于 ldWbPtr 保持阻塞；正例分别令 rarFull=0 或 lqIdx 不晚于 ldWbPtr 解除；反例保持 rarFull=1 且 lqIdx
    晚于 ldWbPtr、以及仅其他 LQ 进展/lqIdx 更晚时不解除。C_RAW(10)：入队时 rawFull=1 且 blockSqIdx 晚于 stAddrReadySqPtr 保持阻塞；正例令 rawFull=0 或 blockSqIdx
    不晚于 stAddrReadySqPtr 解除；反例保持条件不满足。逐拍采样目标槽 replay_valid。
  expected: C_RAR 仅由 !rarFull 或自身 lqIdx 不晚于 ldWbPtr 解除；C_RAW 仅由 !rawFull 或 blockSqIdx 不晚于 stAddrReadySqPtr 解除；指针按 120 项 LQ
    / 64 项×四圈 SQ 环形比较，不把另一身份进展当许可。
  oracle: 独立指针环形顺序 + full 标志模型；不读 DUT blocking。
  completion: 每个正例在相应条件拍后握手并释放；反例保持阻塞后由合法条件清理；占用归零。
  status: active
- id: SC-CAUSE-SMF
  requirement: LRQ-CAUSE-OTHER
  stimulus: 入队单 hot C_SMF(1) 槽，blockSqIdx 取自 uop.sqIdx；初始 sqDeqPtr 落后使槽阻塞；正例令 sqDeqPtr 到达/越过 blockSqIdx（含 SQ 四圈 flag 回绕边界）解除；反例
    sqDeqPtr 仍落后或仅不相关指针变化时保持阻塞。逐拍采样 replay_valid 时机。
  expected: C_SMF 仅在 blockSqIdx 不晚于 sqDeqPtr 时解除；物理 SQ 指针按 64 项×flag 环形语义比较；无关前移不解除。
  oracle: 独立物理 SQ 指针环形顺序模型；不读 DUT blocking。
  completion: 正例按预期延迟握手并释放；反例阻塞后由合法 sqDeqPtr 条件清理；占用归零。
  status: active
- id: SC-CAUSE-UNCACHE
  requirement: LRQ-CAUSE-OTHER
  stimulus: 入队单 hot C_UNCACHE(0) 槽并记录 uop.lqIdx 与 nc 属性；经本地一级延迟后驱动 mmioWakeup 或 ncWakeup（valid+完整 LqPtr flag/value）匹配 lqIdx
    解除；反例：错 flag、错 value、其他 LQ id、过期/无效 wakeup、错误类型；握手拍采样 uncacheReplay/ncReplay/entrance 与其余 payload。
  expected: 匹配完整 LqPtr 的 mmio 或 nc wakeup 经一级本地延迟解除；错 flag/value/旧 wakeup 不解除；输出 uncacheReplay=1、entrance=0x02、ncReplay=(cause==C_UNCACHE
    && 保存 isNC)，nc 属性不捏造类型门控。
  oracle: 独立 LqPtr 完整身份匹配 + 本地延迟模型 + 派生标志规则（inferred）。
  completion: mmio 与 nc 两种正例均握手并完成释放；反例在完整延迟窗口内阻塞后被合法 wakeup 清理；占用归零。
  status: active
- id: SC-CAUSE-OOD-MF
  requirement: LRQ-CAUSE-OTHER
  stimulus: 域外项：入队单 hot C_MF(12)，或多 hot cause，或 need_rep=1 且 cause 全零。
  expected: 不属于合法行为域，不计作通过；不得用其凑覆盖或构造正常事务。
  oracle: 候选说明与源实现注明 C_MF 含 assert(false)/TODO；上游 LDU 使用 PriorityEncoderOH 单 hot 生成 cause，多 hot/零 cause 域外。
  completion: 无需正常执行；由上游 LDU/设计负责人承接，域外记录保留。
  status: out-of-domain
  reason: C_MF(12) 源码含 assert(false)/TODO，不作为普通支持流程；多 hot 与 need_rep=1 零 cause 违背上游单 hot 生产者语义；域外记录不计合法通过。
- id: SC-PAYLOAD-SCALAR
  requirement: LRQ-PAYLOAD
  stimulus: 入队合法标量（isvec=0）load 并在 replay 握手沿采样全部导出 payload；输入覆盖导出 uop 子集（isRVC、ftqPtr flag/value、ftqOffset、fuOpType、四类写使能、pdest、robIdx、storeSetHit、waitSqIdx、loadWaitBit/Strict、lqIdx、sqIdx）、vaddr（含跨
    16B 边界）、mask、nc 与异常位输入（置位后应被清零）；在握手沿逐字段采样。
  expected: 导出 uop 字段与入队保存值一致；fullva={14'b0,vaddr}；标量 size 由 fuOpType 派生、mask 由 vaddr/size 独立生成；导出 exceptionVec 5 位为 0；replayQueueIdx=槽号、mshrId
    保留；instrType=3'b001；entrance/flags 按 cause 派生。
  oracle: 独立保存的合法 enq 记录 + 独立标量字段派生规则（零扩展、size/mask 生成、5 位清零、entrance/flags 映射）；不读取 DUT 内部 uop/vaddr 寄存器作为答案。
  completion: 每个被接受且握手的标量 UID 在 fire 沿完成一次逐字段比较并正常释放；所有导出字段被至少一个区分性样本覆盖；占用归零。
  status: active
- id: SC-PAYLOAD-VECTOR
  requirement: LRQ-PAYLOAD
  stimulus: 入队合法向量 load（isvec=1）覆盖 alignedType[2:0] 与保存 mask[15:0] 的不同组合、以及导出 uop 子集字段和 vaddr；在 replay 握手沿逐字段采样。
  expected: instrType=3'b010（vector）；size=alignedType；mask=入队保存的 mask（不由 vaddr/size 重算）；其余导出 uop 字段、fullva 零扩展、exceptionVec
    5 位清零、mshrId/replayQueueIdx/entrance/flags 按规则保留/派生。
  oracle: 独立保存的合法向量 enq 记录 + 独立向量派生规则；未导出向量元数据不参与。
  completion: 向量 UID 在 fire 沿逐字段比较一次并正常释放；alignedType/mask 边界被区分性样本覆盖；占用归零。
  status: active
- id: SC-PAYLOAD-ENTRANCE-FLAGS
  requirement: LRQ-PAYLOAD
  stimulus: 分别以 C_DM、C_UNCACHE（isNC=0/1）、C_FF 及普通低组 cause 入队并使其被调度握手；每次采样 entrance[7:0]、forwardDChannel、uncacheReplay、ncReplay
    与 mshrId。对 C_DM/C_UNCACHE 在不同反馈轮次更新 mshrId 后核对握手拍值。
  expected: entrance 仅在 cause 为 C_DM 或 C_UNCACHE 时为 0x02（8'h02），其余（含选择高优先的 C_FF）为 0x08；forwardDChannel = cause==C_DM；uncacheReplay
    = cause==C_UNCACHE；ncReplay = cause==C_UNCACHE && 保存 isNC；mshrId 保持至再次反馈更新。
  oracle: 独立 cause→标志映射表与保存的 enq/isNC/mshrId 记录；成对控制（C_FF 与 C_DM 互换）区分“高选择组即高 entrance”错误算法。
  completion: 每种 cause/flags 组合在真实握手拍被比较并正常释放；成对控制显示可区分差异；占用归零。
  status: active
- id: SC-REDIRECT-CANCEL-STATES
  requirement: LRQ-REDIRECT
  stimulus: 分别建立槽位处于 pending（已 alloc 未首次入队）、阻塞 cause、s0 已选择/即将入 s1、s1 保持且 ready=0、已握手等待反馈、同拍 alloc+redirect 等前态；施加与 robIdx
    匹配的 io_redirect_valid/bits（覆盖 RobPtr needFlush 的 former/latter/level 与 ROB 8-bit 回绕、当前拍与上一拍 redirect），并保留若干不匹配幸存者。逐拍采样
    replay_valid/payload、replayAllocate/lqFull 与后续新 UID。
  expected: 匹配 UID 在所有在途状态均被取消：当前 redirect 组合抑制 s1（valid=0）、已释放 s1 在下一拍仍被 s1_flushed 抑制；释放仅在时钟沿生效一次；同拍 alloc 在下一拍因 lastRedirect
    被取消且旧 UID 不复现；不匹配幸存者继续正常调度完成；无重复释放。
  oracle: 独立 RobPtr needFlush/回绕模型 + 在途 UID/所有权账本；不读 DUT 内部 allocated/needCancel 矩阵。
  completion: 所有被取消 UID 在后续有限窗口不再出现；幸存者逐身份握手并释放；同拍 alloc 旧 UID 消失；占用归零；s1_flushed 精确相位由波形确认。
  status: active
- id: SC-REDIRECT-RELEASE-OVERLAP
  requirement: LRQ-REDIRECT
  stimulus: 在同一上升沿对同一槽同时施加匹配 redirect 与合法 isLoadReplay=1/need_rep=0 完成反馈；另在 redirect 有效拍对匹配 UID 提交 enq 与 alloc；并含多槽/多 lane
    独立反馈与不匹配 redirect 对照。逐拍采样占用、释放效果与输出。
  expected: 同拍 release+redirect 同槽仅释放一次，无重复释放/状态异常；redirect 有效拍匹配 UID 的 enq 被 cancelEnq 拒绝且不受污染；再分配在下一拍被 lastRedirect 取消；不匹配
    redirect 不影响正常反馈释放。
  oracle: 独立所有权/释放一次账本 + cancelEnq/lastRedirect 模型；不读 DUT 内部 releaseMask。
  completion: 观察同拍重叠后占用归零且无额外输出/重复释放；对照槽正常完成；dut 无残留有效 UID。
  status: active
- id: SC-RECYCLE-MULTI-ROUND
  requirement: LRQ-RECYCLE
  stimulus: 合法填满 36 槽后，分别通过 need_rep=0 反馈与 redirect 释放子集（覆盖不同数量使 FreeList 尾对齐变化），等待真实 refill 窗口，再用全新 UID 分配复用槽并完整走 alloc→首次入队→握手→完成反馈；重复多轮使全部槽位置多圈重用，并在同一拍边界尝试释放与再次分配。
  expected: 释放槽在真实回收延迟后重新可分配（不假设同拍可用）；新 UID 的 allocIndex 可复用旧槽但身份/payload 全来自新事务，无旧 robIdx/lqIdx/mshrId/状态残留；36 项非 2 幂不截断，占用输出与独立账本一致；无重复分配/丢失槽。
  oracle: 独立池/窗口/UID 复用账本（不读 FreeList 内部位图）；真实外部 allocIndex 序列与释放历史。
  completion: 完成多轮整池重用：每轮所有接受 UID 被握手并正常反馈释放，占用归零，旧身份无污染；回收延迟以实测记录。
  status: active
- id: SC-SPECIAL-ENTRY-EXIT
  requirement: LRQ-SPECIAL
  stimulus: 复位后驱动 robHeadPtr 保持同一槽（含 flag/isFormer 不变）、robHeadIsLoad=1、无 redirect，连续跨越 2047/2048 个上升沿并逐拍采样 io_specialMode；分别施加退出条件：robHeadPtr
    移动（含回绕与 former/latter 变化）、robHeadIsLoad=0、匹配 redirect flush；另有未满周期前移动/非 load/redirect 的反例，以及中途同槽反馈更新 cause 的对照。
  expected: 连续满足 2048 周期后 specialMode 经寄存输出置位并保持；头移动/非 load/redirect flush 使其清零退出；同槽反馈不重置驻留计数；反例不进入 specialMode；输出精确可观察拍数与阈值按波形确认。
  oracle: 独立 ROB 头驻留计数与头身份模型（同槽、isLoad、flush；阈值 2048 与输出一级寄存为 inferred）；不读 DUT specialCounter/specialModeReg。
  completion: 观察到 2047/2048 边界置位与各退出条件清零；反例确认不误触发；specialMode 最终回到 0，无残留。
  status: active
- id: SC-SPECIAL-SELECTION-LIMIT
  requirement: LRQ-SPECIAL
  stimulus: 令 specialMode=1 后在同一/多 bank 内放置若干可调度槽，其中仅一个 lqIdx==ldWbPtr，其余为更老/更年轻或高组槽；保持 ready 观察被选 replayQueueIdx 序列；随后移动/推进
    ROB 头与 ldWbPtr 并对照无 specialMode 的正常选择。
  expected: specialMode 有效期间仅 lqIdx==ldWbPtr 的槽可被选择，其他可调度项暂不输出；头/ldWbPtr 推进后符合条件的下一项可被选择；退出 specialMode 后恢复正常高低组/窗口/年龄选择。
  oracle: 独立 specialMode 选择限制模型（!specialMode || lqIdx==ldWbPtr）+ 选择规则；不读 DUT 内部 mask。
  completion: 模式期间仅允许槽被观察到握手；模式退出/头推进后其余项正常握手并释放；占用归零。
  status: active
- id: SC-SPECIAL-REQUEST-CTM
  requirement: LRQ-SPECIAL
  stimulus: 在 specialMode 有效且 lqIdx==ldWbPtr（以及特殊模式外）情况下，入队 C_TM 并置 enq.specialModeRequest=1（不提供任何匹配 TLB hint）；成对对照入队普通 C_TM（specialModeRequest=0，不提供
    hint）；保持 ready 观察是否可被选择。
  expected: specialModeRequest=1 的 C_TM 入队不阻塞，无需 TLB 唤醒即可进入可选集合并被输出（在 specialMode 下仍需满足 lqIdx==ldWbPtr）；普通 C_TM 保持阻塞直到合法 TLB
    hint；该标记仅特定来源请求可置。
  oracle: 独立 specialModeRequest 门控模型 + TLB 依赖模型（inferred）；不读 DUT blocking。
  completion: 标记请求真实握手并释放；普通对照观察阻塞后由合法 hint 清理；占用归零。
  status: active
- id: SC-STATUS-PERF
  requirement: LRQ-STATUS
  stimulus: 逐拍构造并采样 io_perf_0..12_value：新输入事件（io_enq enq.fire&&!isLoadReplay 的各 lane 组合与独立/重叠拍）、replay 握手（fire 数 0..3）、输出阻塞（valid&&!ready
    0..3）、lqFull 事件、以及分别以 cause_9(RAR)/10(RAW)/11(NK)/2(MA)/3(TM)/8(BC)/5(DR)/4(FF)/6(DM) 入队的事件；含同拍多事件重叠。
  expected: perf_0=三路 enq valid&&!isLoadReplay 计数、perf_1=replay fire 数、perf_2=valid&&!ready 数、perf_3=lqFull(0/1)、perf_4..12
    依次为 cause RAR/RAW/NK/MA/TM/BC/DR/FF/DM 的 enq valid&&!isLoadReplay 计数；均为每拍 0..3 事件计数并高位置零；经两级寄存后输出（相位以波形确认）；不按 allocated/cancelEnq
    门控。
  oracle: 独立逐拍事件历史计数 + 两级寄存相位模型（inferred，对照导出 SV L20942-L21047 映射）；不读 DUT perf 寄存器；错误算法“累计值/错误 cause 映射 SMF→index12”可被区分。
  completion: 13 个输出均在对应事件正反/重叠拍被观察到并与独立事件账本核对；相位经波形确认；未复位初值按 OBS-PERF 留残余。
  status: active
- id: SC-STATUS-CREDIT
  requirement: LRQ-STATUS
  stimulus: 逐拍构造并采样 creditUpdate_returned[1:0]、creditUpdate_snapshot_valid、snapshot_bits[5:0]、creditUpdate_borrowAllowed：合法完成反馈
    0..3 lane（0..3 计数）、无完成拍、redirect 拍（含被取消/存活槽、subsequent 拍）、robHeadIsLoad/robHeadPtr 保持与移动、当前/上一拍 redirect 组合。
  expected: creditUpdate_returned 为上一拍合法完成反馈（acceptResult&&!need_rep）数量（0..3，2 bit）；snapshot_valid 在 redirect 后按寄存相位有效（约两拍），snapshot_bits
    为排除被取消槽后的存活占用数；borrowAllowed 为上一拍 robHeadIsLoad && 头未移动 && 无当前/上一拍 redirect && 存在未释放 ldWbPtr 所有者的寄存结果；相位以波形确认。
  oracle: 独立完成/redirect/头历史与占用账本 + 寄存相位模型（inferred）；不读 DUT creditMessage 寄存器；错误算法“累计 returned/计入被取消槽/忽略头移动或 redirect”被区分。
  completion: 各输出在所有正反与重叠拍被比较；相位由波形确认；所有槽合法释放，占用归零。
  status: active
- id: SC-STATUS-OCCUPANCY
  requirement: LRQ-STATUS
  stimulus: 从复位后空状态逐拍采样 lqFull 与 replayAllocate：逐槽合法分配至满、部分完成释放、仅剩余一个槽、全部释放、redirect 释放、同拍 alloc+release 边界，以及复位清零。
  expected: lqFull=全部 36 槽 allocated 的与归约；replayAllocate=任一槽 allocated 的或归约；随分配沿置位、随完成释放/redirect/复位清除；同拍边界与独立占用账本逐拍一致。
  oracle: 独立占用槽集合账本（从 alloc/enq/反馈/redirect/reset 历史推导）；不读 DUT allocated 矩阵。
  completion: 空/部分/满/释放/复位各阶段输出均被核对；最终占用归零，无漂移。
  status: active
- id: SC-IDLE-EMPTY
  requirement: LRQ-IDLE
  stimulus: 复位后保持无可调度/已分配槽；驱动 replay_0..2_ready 全部组合、io_alloc_valid=0、io_enq_valid=0 的固定合法 payload、无匹配 hint/wakeup 的旧/无效输入（错
    id、过期历史拍），持续覆盖全部本地延迟/历史窗口后逐拍采样 replay_valid、(lqFull, replayAllocate) 与输出。
  expected: 空窗口内 replay_0..2_valid 保持 0，无任何有效 payload 输出；无幽灵分配，lqFull=0、replayAllocate=0；负向输入不改变状态；valid=0 时 payload 不作观察。
  oracle: 独立空状态/负向隔离账本；不读 DUT 内部状态。
  completion: 覆盖完整本地延迟与历史窗口的有限观察期内无有效 replay 输出、占用保持 0；与后续正例成对。
  status: active
- id: SC-IDLE-NEGATIVE-ISOLATION
  requirement: LRQ-IDLE
  stimulus: 先合法分配并阻塞一个槽（如 C_TM/C_MA/C_UNCACHE），再注入错 id/错 flag/错值/过期/无效 lane/禁用 payload 的 hint、wakeup 与旧反馈（含已释放槽的旧反馈和指向活动槽的
    valid=0 enq 切换 isLoadReplay/schedIndex）；观察完整延迟/历史窗口；最后用匹配的合法条件解除并完成。另释放一个槽后继续驱动旧提示/旧反馈观察其不重现。
  expected: 不匹配/过期/无效提示不解除阻塞，禁用 payload 与无效 lane 不改变活动槽状态，不产生伪造 replay_valid；已释放槽不被旧提示/旧反馈污染或重新占用；随后合法正例解除并握手释放。
  oracle: 独立所有权/依赖账本 + 合法/非法输入域区分；成对正例区分“负向未触发”与“根本未连接”。
  completion: 负向窗口内目标槽保持阻塞且无多余输出；已释放槽保持静默；合法正例最终握手并释放，占用归零。
  status: active
```
