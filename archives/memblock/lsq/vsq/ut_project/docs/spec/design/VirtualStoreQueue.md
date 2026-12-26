
# VirtualStoreQueue 设计规格

## 1. 本次 DUT、版本与输入盘点

- DUT key：`VirtualStoreQueue`；唯一 top：`VirtualStoreQueue`（SV 单模块，模块声明 `VirtualStoreQueue/VirtualStoreQueue.sv:46-151`）。
- 工程与入口：`ut_project`、testbench `virtualstorequeue`、environment `env/__init__.py`、tests `tests`、fixture `conftest.py`；登记见 `ut_project/workspace.json`。实际输入盘点见 `ut_project/results/input_inventory.json`。
- 本轮实际 RTL 输入（`UTProject(action="inspect")` 记录）：
  - `VirtualStoreQueue/VirtualStoreQueue.sv`（sha256 `4ba84294ca1e9e829f116dc0cff3fa7fbd9c3d3c4a7a5dbfc25920b66935277f`），由 CIRCT firtool-1.162.0-param 生成；端口声明在第 46–151 行，组合输出赋值在第 17676–17707 行，异步复位块在第 14465–14776 行，无复位同步块在第 5999–14392 行。
  - `VirtualStoreQueue/VirtualStoreQueue.scala`（定义与行为逻辑，第 43–409 行；`VirtualStoreQueueMain` 第 411–429 行）。
  - `VirtualStoreQueue/NewStoreQueue.scala`（父级 `StoreQueue` 在第 2208 行实例化 `VirtualStoreQueue`；第 2233–2245 行连接 `redirect/fromRob/enq/toPhysicalQueue` 与 `fromPhysicalQueue`）。
  - `VirtualStoreQueue/filelist.f` 仅列出 `VirtualStoreQueue.sv`。
- 工程维护的内部参考资料（**不作为原始独立依据**）：`VirtualStoreQueue/design__virtual-store-queue.md`、`design__README.md`、`verification__plan.md`、`verification__README.md`。
- 文档模式：`runtime_config.json` 的 `ut_document_mode=derive`，`UTProject(action="inspect")` 返回 `documents={}`、`document_mode=derive`。因此本规格所有行为依据只能为 `inferred`（从实现与工程内部资料推断）或 `open`（关键合同未确认），**不得标为 confirmed**；取得启动时已提供且未变化的独立规格或负责人确认后才能升级依据。

### 1.1 参数与配置推断

- 父级 `StoreQueue` 以 `new VirtualStoreQueue(PhysicalQueueSize, MultipleSize, SnapshotInterval, new SqPtr)` 实例化（`NewStoreQueue.scala:2200-2202,2208`）；工程内部验证计划记录 `StoreQueuePhysicalSize=64`、`StoreQueueMultiple=2`、`SnapshotInterval=1`（`verification__plan.md:76`）。
- 与当前 SV 一致的结构证据：`dataEntries_0..127` 共 128 个虚拟槽（`Size = PhysicalQueueSize * Multiple`，`VirtualStoreQueue.scala:59`）；`io_enq_req_0..7` 共 8 个 EnqLength lane（`VirtualStoreQueue.scala:60`、SV 端口）；`deqPtrVec_0..7` 共 8 个 CommitWidth 槽（`VirtualStoreQueue.scala:94`、SV 寄存器）；SV 中无 SnapshotInterval>1 的跨项 end 加法重建路径（`VirtualStoreQueue.scala:104-121` 的循环上界在 SnapshotInterval=1 时为空），快照与 128 槽一一对应。
- 源码 `require(SnapshotInterval == 1)`（`VirtualStoreQueue.scala:54`）和 `require(PhysicalQueueSize * Multiple % SnapshotInterval == 0)`（:55）。独立 `VirtualStoreQueueMain` 使用 `new VirtualStoreQueue(32, 2, 4, ...)`（:423）违反该 require，**不得用作本次构建配方**。
- 以上参数/版本与父实例行为的独立确认仍是 `inferred`；内部资料提到的 ROB 160 entries 双 slot former/latter（`design__virtual-store-queue.md:16`）不在当前提供的 RTL 文件中独立可证，保持推断。

### 1.2 提供源码之间的版本冲突（保留两侧证据）

当前提供的 SV 与 Scala/父实例源码不是同一接口版本，不能互相当作已确认合同：

- Scala 读取/驱动 `io.enq.canAccept`（`VirtualStoreQueue.scala:154-155,311`），而 SV 端口表和内部寄存器均无 `canAccept`，SV 内部以 `allowEnqueue` 直接门控 `canEnqueue_0..7`（SV 1276–1284、15897–15899）。
- Scala 驱动 `io.enq.resp(i).physicalQueuePtr := io.enq.req(i).bits.reqStartPtr.sqIdx`（`VirtualStoreQueue.scala:158`）；SV 既无 `enq.resp` 输出也无 `reqStartPtr` 输入（SV 只有 `reqEndPtr_sqIdx_*` 输入）。
- Scala 保存 `dataEntries(i).uopIdx := enqBits.uop.uopIdx`（`VirtualStoreQueue.scala:176`）并定义 debugUop（:36,192–196）；SV 无 `uopIdx`、无 debugUop 端口/寄存器。
- 父实例连接 `virtualStoreQueue.io.fromPhysicalQueue.deqCount := physicalQueue.io.sqDeq`（`NewStoreQueue.scala:2241`）；SV 没有 `deqCount` 任何端口，只有 `io_fromPhysicalQueue_deqPtr_{first_flag,second_flag,value[5:0]}`。
- Scala 中的 `XSError`（`VirtualStoreQueue.scala:303-308,326-329,405-408`）在提供的 release SV 中没有任何对应断言/信号（搜索无 `XSError`/assert）。
- 结论：当前唯一可编译的 top 是所提供 SV（85 输入/19 输出）；Scala 与父实例片段仅用于理解设计意图和识别接口差异。涉及缺失字段的行为保持 `open`，不虚构端口，也不按现有端口缩小应有要求。`design__virtual-store-queue.md:3,59` 记录的旧 SV SHA（`61685efc...`）和父实例行号 `:2137` 也与本次不同（实际为 `2208`，`:2137` 是 `deqCanDoCbo`）。

## 2. 实际端口、位宽与接口合同

SV 顶层共 **85 个输入、19 个输出**（`VirtualStoreQueue.sv:46-151`）。

### 2.1 输入（85）

- `clock`、`reset`（2）：单时钟；`reset` 为高有效异步断言（SV 14465 `always @(posedge clock or posedge reset)`）。
- `io_redirect_valid`、`io_redirect_bits_level`、`io_redirect_bits_robIdx_flag`、`io_redirect_bits_robIdx_value[7:0]`、`io_redirect_bits_robIdx_isFormer`（5）。ROB 指针位宽固定为 flag(1)+value(8)+isFormer(1)；`level` 为 1 bit，参与 `needCancel` 同条目匹配（SV 1300–1308）。
- 8 个 `io_enq_req_<0..7>_` lane，每 lane 9 个字段（共 72）：`valid`、`bits_needAlloc`、`bits_uop_robIdx_flag`、`bits_uop_robIdx_value[7:0]`、`bits_uop_robIdx_isFormer`、`bits_uop_numLsElem[4:0]`（5 bit，内部资料称合法 0–16，但 RTL 不自行裁剪）、`bits_reqEndPtr_sqIdx_first_flag`、`bits_reqEndPtr_sqIdx_second_flag`、`bits_reqEndPtr_sqIdx_value[5:0]`。物理 SQ 指针为 8-bit：first_flag(1)+second_flag(1)+value(6)（SV 使用 `{first_flag,second_flag,value}` 作 8-bit 计数，SV 5428–5431、5832–5836）。
- `io_fromRob_robHeadPtr_flag`、`io_fromRob_robHeadPtr_value[7:0]`、`io_fromRob_robHeadPtr_isFormer`（3）。
- `io_fromPhysicalQueue_deqPtr_first_flag`、`io_fromPhysicalQueue_deqPtr_second_flag`、`io_fromPhysicalQueue_deqPtr_value[5:0]`（3）。没有 `deqCount` 端口（见 1.2）。

### 2.2 输出（19）与实际驱动条件

- `io_toPhysicalQueue_redirectPtr_{valid, bits_first_flag, bits_second_flag, bits_value[5:0]}`（4）：`valid` 来自寄存器 `toPhysicalQueueRedirectValid`（异步复位 0，SV 14775）；`bits` 为 8-bit 物理指针，仅在 `valid=1` 时有意义（寄存器 `toPhysicalQueueRedirectPtr_*` 不在复位块内，SV 5825–5827,14378–14391）。
- `io_toPhysicalQueue_preCommitPtr_{valid, bits_first_flag, bits_second_flag, bits_value[5:0]}`（4）：`valid = preCommitValid_REG & ~redirectReg_valid`（SV 17682）；`bits` 来自 `physicalQueuePreCommitPtr_*`，只在 `preCommitMoveValid` 边沿更新，复位块不覆盖（SV 14370–14373）。
- `io_toPhysicalQueue_retiredPtr_{first_flag, second_flag, value[5:0]}`（3）：无 valid；输出 `_toPhysicalQueueRetirePtrNext_new_ptr_T_2`（SV 17688–17693），是内部指针 `toPhysicalQueueRetirePtr` 加当前退休增量（SV 5428–5431）；内部指针在异步复位块清零（SV 14771–14773），但 `retireValidReg/retireReqNumReg` 不在复位块，复位断言瞬间输出可能仍保留旧增量，见 R-RESET-ASYNC/R-RESET-CONVERGE。
- `io_toPhysicalQueue_physicalQueueEnqPtr_{first_flag, second_flag, value[5:0]}`（3）：异步复位 0（SV 14631–14633）；更新优先级 `redirectPtr.valid` 高于当拍入队（SV 15910–15964）。
- `io_toPhysicalQueue_headRobIdx_{flag, value[7:0], isFormer}`（3）：10-bit ROB 身份；**没有 valid 限定**，仅在 `preCommitMoveValid` 时从 `dataEntries(preCommitPtr.value).robIdx` 更新（SV 14374–14376, 17699–17702）；未复位，首次许可前/复位后可能保持旧值，为 don't-care。
- `io_sqRecoverStall`（1）：组合输出 `(|state) | needCancelRegValid | redirectLastValidPtrValid | toPhysicalQueueRedirectValid`（SV 17703–17705）；复位时这四个分量均为 0，故异步复位后为 0。
- `io_empty`（1）：组合输出，比较完整 8-bit 虚拟头尾指针 `{deqPtrVec_0_flag,deqPtrVec_0_value} == {enqPtrVec_0_flag,enqPtrVec_0_value}`（SV 1234–1236,17706–17707）；异步复位下两者均为初始值 0，故 `empty=1`。

### 2.3 时钟、复位与观察限制

- 只有 `clock` 一个时钟；无 ready/valid 握手端口，dispatch 是 valid-only 输入，无 `enq.canAccept` 或 `enq.resp` 输出（SV 端口表）。
- SV 同时存在无 reset 的同步块 `always @(posedge clock)`（5999–14392）与异步复位块 `always @(posedge clock or posedge reset)`（14465–16110）：`dataEntries`、`snapshotQueue`、`robHeadPtr`、`redirectReg_valid_REG/redirectReg_bits_r_*`、`retireReqNumVec/retireReqNumReg/retireValidReg`、`preCommitValid_REG/physicalQueuePreCommitPtr_*`、`headRobIdx_r_*`、`redirectLastValidPtr` 等不在异步复位支路中，需时钟边沿后在合法空闲输入下收敛；不能把这些寄存器当作异步清零或独立 oracle。
- 不虚构握手/时钟义务：本 DUT 没有 ready/accept 反馈；所有接受判定和容量控制由上游合法 producer 约束（推断自内部资料，待独立确认）。

## 3. 本层责任边界与上下游承接

- 本 DUT 负责（均以所给 SV 行为为候选实现）：
  - 8 lane dispatch 请求的压紧（按 lane 顺序接受 `valid && needAlloc` 且内部 `allowEnqueue=1` 的 store uop），把每 uop 的 ROB 身份（flag/value[7:0]/isFormer）、`numLsElem` 与独占物理 `reqEndPtr` 8-bit 快照写入 128 项虚拟队列（SV 1275–1284, 5999–14317；Scala 151–197）。
  - 基于 `reqEndPtr` 维护 `physicalQueueEnqPtr` 公开的物理队列尾（Scala 199–211；SV 15910–15964）。
  - 按 `io_fromRob_robHeadPtr` 与 ROB slot/former-latter 比较执行已分配前缀的退休、preCommit 指针与前向输出 `retiredPtr/preCommitPtr/headRobIdx`（Scala 254–335,378；SV 5369–5407,5422–5424,14367–14376,15882–15896,17682–17702）。
  - 基于 `io_fromPhysicalQueue_deqPtr` 的 8-slot 释放比较 `preCommitRelease_0..7`（SV 5831–5864）和 `empty` 维护。
  - `redirect` 的取消集合统计、release/walk 状态机、`redirectPtr` 与 `sqRecoverStall` 相位（Scala 218–252,337–382；SV 1229,1296–1308,15900–15909,16094–16108,17676–17707）。
  - `reset` 对异步块寄存器/指针的清零（SV 14465–14776）及同步块状态在时钟边沿后的收敛。
- 上游承接（不由本 DUT 验证/保证）：
  - dispatch/ROB 顺序、ROB head 合法前进时机、`isFormer` 语义与 flush/redirect 判定范围（ROB 侧）。
  - 外部 producer 的容量/恢复阻塞管理：128 虚拟 uop 容量、64 物理 flow 窗口、避免同拍 dispatch 与 raw `io.redirect.valid`、避免 `sqRecoverStall=1` 时继续 dispatch；工程内部设计说明第 2.2/2.6 条提到的生产者时序属于 `inferred` 候选，其引用的 `LSQWrapper.scala/CtrlBlock.scala/Backend.scala/XSCore.scala/MemBlock.scala` 不在本次工作区，无法独立核对。
  - PSQ 真实消费产生的合法 `deqPtr` 前进（完整物理前缀、排除半圈歧义）；PSQ 内部 `deqCount/sbuffer` 细节不在本 DUT 端口上；父实例形成的连接差异见 1.2。
- 下游/出域：
  - `PhysicalStoreQueue`、`StoreQueue`、`LsqWrapper` 的组合连接与数据/Sbuffer/转发行为不在本轮单 DUT 范围；父实例源码（`NewStoreQueue.scala:2233-2245`）只用于核对真实接口：`redirect/fromRob/enq` 直连，`toPhysicalQueue` 接 `physicalQueue.io.fromVirtualStoreQueue`，`fromPhysicalQueue.deqPtr` 来自 `physicalQueue.io.sqDeqPtr`，`redirectPtr` 送 `toLsqEnqCtrl.sqRedirectPtr`，`sqRecoverStall` 送 `toLsqEnqCtrl.sqRecoverStall`；缺失的 `deqCount` 连接保持 open 冲突记录。
  - `XSError` 断言只在 Scala 中，release SV 未保留/未启用，不能把源码断言当作已启用检查；其失败报告不属于本 DUT 端口状态。

## 4. 初步行为族与来源映射

下表由阶段 3.1/3.2 维护为行为族与来源归属总览（含 4.1 来源分类、4.2 功能点拆分）：17 个独立要求均已归入 9 个行为族并关联检查点初稿，检查点细化见 YAML。本项目 `documents={}` 无原始输入文档，逐行映射不适用；场景矩阵在验证规格后续阶段补齐。所有来源为工程内部设计说明或实现源码，因此状态仅 `inferred`/`open`。

| 行为族 | 来源（当前工作区文件） | 本层责任/观察 | 当前依据状态 |
|---|---|---|---|
| G-ADMIT | `VirtualStoreQueue.scala:151-197`；`VirtualStoreQueue.sv:1275-1284,5999-14317`；`design__virtual-store-queue.md:14-15` | 8 lane 压紧与接受快照 | inferred |
| G-ENDPTR | `VirtualStoreQueue.scala:199-211`；`VirtualStoreQueue.sv:15910-15964`；`design__virtual-store-queue.md:14,25` | 末 lane 的 `physicalQueueEnqPtr` 与每 uop end 快照 | inferred |
| G-RETIRE | `VirtualStoreQueue.scala:254-284,318-329`；`VirtualStoreQueue.sv:5369-5431,14333-14366,16103-16106,17688-17693` | 按 ROB 前缀退休、最多 8 项、`retiredPtr` 按 flow 总数推进 | inferred |
| G-PRECOMMIT | `VirtualStoreQueue.scala:286-335,378`；`VirtualStoreQueue.sv:5422-5424,14367-14376,15882-15896,17682-17702`；`design__virtual-store-queue.md:17,27` | 仅与 ROB head 同 slot（含 isFormer）推进 preCommit，输出 valid/end/headRobIdx 相位 | inferred |
| G-RELEASE | `VirtualStoreQueue.scala:384-388`；SV `:5831-5864`；`design__virtual-store-queue.md:9,18` | `deqPtr` 达到条目 end 且 allocated 的释放；`deqCount` 端口缺失冲突 | open |
| G-REDIRECT | `VirtualStoreQueue.scala:140-145,218-252,337-382`；SV `:1229,1296-1308,15900-15909,16094-16108,17676-17681,17703-17705`；`design__virtual-store-queue.md:19,28-29` | 取消年轻后缀、release/walk 恢复、redirectPtr 与 stall 相位 | open |
| G-RESET | `VirtualStoreQueue.sv:5999-14392,14465-14776,17676-17707`；`design__virtual-store-queue.md:30` | 异步清空控制/指针与同步块空闲收敛 | inferred |
| G-CAPACITY | `VirtualStoreQueue.scala:59,94,214-215,405-408`；SV `:1275-1284,15897-15899`；`design__virtual-store-queue.md:15,19` | 128 虚拟槽/物理尾域与生产者容量约束；无公开 ready | open |
| G-EMPTY | `VirtualStoreQueue.scala:147-149,312`；SV `:1234-1236,17706-17707` | `empty` 比较完整 8-bit 虚拟头尾指针 | inferred |

### 4.1 来源分类与未分类留项

所有当前工作区输入均已显式归类，不用“其他”兜底；没有能支撑唯一行为族的来源保留为未分类/非行为依据，不给予验证信用：

| 来源路径 | 分类与归属 | 状态/下一确认动作 |
|---|---|---|
| `VirtualStoreQueue/VirtualStoreQueue.sv` | 已分类：直接映射到 G-ADMIT/G-ENDPTR/G-RETIRE/G-PRECOMMIT/G-RELEASE/G-REDIRECT/G-RESET/G-CAPACITY/G-EMPTY 的实现观察与端口驱动条件 | 仅 RTL 实现，不能单独作为独立 oracle；保持 inferred/open |
| `VirtualStoreQueue/VirtualStoreQueue.scala` | 已分类：行为意图参考，映射到全部 G-* 族；与当前 SV 的接口差异（canAccept/resp/reqStartPtr/uopIdx/debugUop/XSError）作为冲突留项见 1.2 节 | 非独立规格且与 SV 版本不一致；保持 inferred/open |
| `VirtualStoreQueue/NewStoreQueue.scala` | 已分类（上层边界）：只用于核对父实例连接与 G-RELEASE/G-REDIRECT 的接口假设（fromRob/enq/toPhysicalQueue/fromPhysicalQueue/deqCount 缺失） | deqCount 等父实例组合与上层承接未确认；不并入本 DUT 功能通过范围 |
| `VirtualStoreQueue/filelist.f` | 未分类（非行为来源）：仅列出构建文件，不含可验证行为 | 不参与行为族映射，无行为信用 |
| `VirtualStoreQueue/design__virtual-store-queue.md` | 部分已分类（候选）：参数/生产者约束/复位与 redirect 描述被 G-CAPACITY/G-RESET/G-REDIRECT 记为候选来源；旧 SV SHA/行号/deqCount.valid 与本轮文件冲突 | 工程内部资料，非独立依据；冲突处保留两侧证据，保持 open |
| `VirtualStoreQueue/design__README.md` | 未分类（说明性资料）：未见可独立落到唯一 G-* 的行为条款；摘要性设计描述不建立新行为族 | 如需纳入须提供固定版本独立合同；当前无行为信用 |
| `VirtualStoreQueue/verification__plan.md` | 未分类（计划性资料）：仅记录计划参数/测试设想，不作为行为来源；其中 StoreQueuePhysicalSize=64 等只作为参数推断线索 | 不从测试计划反推需求全集；保持 inferred/open |
| `VirtualStoreQueue/verification__README.md` | 未分类（说明性资料）：历史验证说明，不含本轮可独立确认的行为契约 | 不作为已执行或通过证据；保持 open |

### 4.2 独立要求/可观察功能点拆分（初稿）

为便于独立判定，阶段 3.2 将原 9 个粗粒度要求拆成 17 个可独立判定的承诺（均继承原来源与 inferred/open 状态；没有新增 confirmed 依据）：

| 行为族 | 独立要求（功能点） | 可独立判定的核心承诺 | 检查点初稿 |
|---|---|---|---|
| G-ADMIT | R-ADMIT-ORDER | lane 0..7 压紧顺序与 valid/needAlloc 门控、不占槽 | C-ADMIT-ORDER |
| G-ADMIT | R-ADMIT-SNAPSHOT | 接受 uop 的 ROB 身份/numLsElem/end 写入虚拟槽 | C-ADMIT-SNAPSHOT |
| G-ADMIT | R-ADMIT-REDIRECT-GUARD | raw redirect.valid 抑制 enqSet 与 enqPtrVec 推进风险（open） | C-ADMIT-REDIRECT-GUARD |
| G-ENDPTR | R-ENDPTR-SNAPSHOT | 独占物理 end 快照保存与后续读取 | C-ENDPTR-SNAPSHOT |
| G-ENDPTR | R-ENDPTR-TAIL | physicalQueueEnqPtr 的 redirectPtr 优先/末 lane/保持规则 | C-ENDPTR-TAIL |
| G-RETIRE | R-RETIRE-PREFIX | 早于 ROB head 的连续已分配前缀、最多 8 槽与 carry 链 | C-RETIRE-PREFIX |
| G-RETIRE | R-RETIRE-ADVANCE | popcount 推进与 retiredPtr 按 numLsElem 总和的多级输出 | C-RETIRE-ADVANCE |
| G-PRECOMMIT | R-PRECOMMIT-MATCH | robIdx flag/value/isFormer 全等 ROB head 且 allocated | C-PRECOMMIT-MATCH |
| G-PRECOMMIT | R-PRECOMMIT-STATE | preCommitPtr 更新/valid 屏蔽/payload/headRobIdx 捕获、不自动退休 | C-PRECOMMIT-STATE |
| G-RELEASE | R-RELEASE | deqPtr≥end 且 allocated 的释放判定与 deqCount 缺失冲突（open） | C-RELEASE |
| G-REDIRECT | R-REDIRECT-CAPTURE | redirect 锁存、needCancel、回退 enqPtrVec 与最后幸存指针（open） | C-REDIRECT-CAPTURE |
| G-REDIRECT | R-REDIRECT-RECOVER | 幸存 end/退休指针选择、redirectPtr 输出与 stall 相位（open） | C-REDIRECT-RECOVER |
| G-RESET | R-RESET-ASYNC | 异步清零集合与断言瞬间组合输出 | C-RESET-ASYNC |
| G-RESET | R-RESET-CONVERGE | 同步寄存器空闲边沿收敛与 don't-care 窗口（open） | C-RESET-CONVERGE |
| G-CAPACITY | R-CAPACITY-BOUNDS | 128 虚拟槽 / 64 物理 flow 指针宽度与跨圈比较 | C-CAPACITY-BOUNDS |
| G-CAPACITY | R-CAPACITY-DOMAIN | 无公开 ready/响应与合法 producer 域（open） | C-CAPACITY-DOMAIN |
| G-EMPTY | R-EMPTY | 完整 8-bit 虚拟头尾指针相等的组合输出与相位 | C-EMPTY |

以上为 3.2 的功能点与检查点初稿；激励、观察相位与比较器在 3.3 细化，不视为已执行或已通过。

## 5. 主要风险与未决项

1. **无独立设计依据**：`document_mode=derive`、`documents={}`，工程维护设计/验证文档不是原始独立依据；所有 expected 目前均为 `inferred` 或 `open`。下一步：请用户/设计负责人提供固定版本的独立 VirtualStoreQueue 接口与行为合同（含参数配置、复位、flush/redirect、容量与 PSQ 反馈语义），然后重启流程确认 `confirmed` 依据。
2. **提供源码与 SV 版本不一致**：`VirtualStoreQueue.scala` 含 `io.enq.canAccept/io.enq.resp/reqStartPtr/uopIdx/debugUop`，`NewStoreQueue.scala:2241` 连接 `deqCount`，而当前 SV 无这些端口/寄存器；内部设计文档引用的旧 SV SHA、父实例行号和 `deqCount.valid` 描述也与本次文件不符。不能照抄旧文档结论或旧 PASS/覆盖计数。
3. **PSQ 反馈合同未确认**：实际 SV 只有 `deqPtr`，没有 `deqCount`；SV 在每个时钟周期用 `deqPtr >= entryEnd && allocated` 组合比较产生 `preCommitRelease`（SV 5831–5864），不要求消费脉冲。该静态电平比较是否等价于“真实消费事件/合法物理前缀”需独立确认，测试不能把任意静态 `deqPtr` 当合法消费序列。
4. **无 `canAccept`/ready/`enq.resp` 公开端口**：容量与恢复阻塞由外部 producer 负责；SV 内部 `allowEnqueue` 仅在内部更新（SV 15897–15899）；Scala 中 `io.enq.canAccept`/`enq.resp`/`reqStartPtr` 不在 SV。测试不得伪造 ready 或响应，必须按合法 producer 约束提供输入，并在规格中明确该域。
5. **异步复位与同步状态混合**：SV 同时存在 `always @(posedge clock or posedge reset)`（14465 行）与不带 reset 的同步块（5999 行）。异步复位清零 `ctrlEntries.allocated` 等控制/指针，但不清零 `dataEntries`、`snapshotQueue`、`robHeadPtr`、`redirectReg_valid_REG/redirectReg_bits_r_*`、`retireValidReg/retireReqNumReg`、`preCommitValid_REG`、`headRobIdx_r_*`、`toPhysicalQueueRedirectPtr_*`；复位断言瞬间 `retiredPtr` 可能仍含旧 `retireValidReg*retireReqNumReg` 增量，`preCommitPtr.valid` 可能仍为旧 `preCommitValid_REG & ~redirectReg_valid`，需时钟边沿后收敛。不能把未初始化数据当答案。
6. **相位与延迟**：`retiredPtr/preCommitPtr/redirectPtr/sqRecoverStall/empty` 都有寄存器与流水延迟；期望必须来自独立参考模型与事务生命周期，不能通过读取内部 `dataEntries/snapshotQueue/deqPtrVec/retireVec` 等寄存器拼答案。
7. **`headRobIdx` 无 valid**：`io_toPhysicalQueue_headRobIdx_*` 只在 `preCommitMoveValid` 时更新且未复位；首次许可前、复位后及无效相位属于 don't-care/不可比较，不能把它当总有效的当前 ROB head。
8. **指针多 flag 与容量边界**：虚拟指针 8-bit = `{flag, value[6:0]}`（128 槽、2 圈），物理指针 8-bit = `{first_flag, second_flag, value[5:0]}`（64 项、2 flags/256 空间）；跨圈/半圈比较易错；`numLsElem` 5-bit（内部资料合法域 0–16）与物理 64 flow 窗口不同，多 uop 共享 ROB 时需独立 flow 账本。
9. **同类生产时序限制**：内部说明称正常生产者不会产生 dispatch 与 raw redirect 同拍（设计说明第 2.6 条），且 SV 在 raw `io.redirect.valid=1` 时抑制 `enqSet` 写entry（SV 所有 `enqSet_*` 末尾）但 `enqPtrVecNext` 仍可能按 `enqNumber` 增加（SV 14398–14437,15858–15865），故该同拍组合是非法/接口压力边界；内部资料为推断，需独立确认。
10. **无 parent 组合证据**：本阶段仅单 DUT `VirtualStoreQueue`；`StoreQueue`/`PhysicalStoreQueue` 的真实连接（含缺失的 deqCount 接口）、Sbuffer/转发/提交行为由上层承接，未验证。Scala `XSError` 在 SV 不存在，不能把 RTL 自身断言当检查。

## 6. 覆盖目标与退出约定

- 用户任务原文：Build the Toffee unit test environment for DUT VirtualStoreQueue, run simulation, and verify functional correctness and coverage. Report verified outcomes and limitations.
- **退出类型判定**：任务要求交付可运行 Toffee UT 环境、真实仿真结果与“已验证结果及局限”报告；没有要求所有用例必须全绿或给出硬件全量验收结论。因此本轮允许在**如实披露**未完成范围、`inferred/open` 依据和真实 FAIL 的前提下交付验证报告与局限；但工作流自身的阶段门禁、断言/比较要求、覆盖审阅和真实 FAIL 归因仍必须满足，不能靠登记残余或降低断言取得通过。
- **未决关键条件（保持 open）**：是否存在必须由负责人另行要求的外部硬件全量通过标准、独立规格与复位/redirect/PSQ 反馈合同、提供源码与 SV 接口版本对齐。下一步动作：由用户/设计负责人提供固定版本独立资料或明确接受“仅报告已验证结果与局限”的范围。
- **覆盖目标**：
  - 功能侧：`ut_line_coverage=true`；后续阶段按 `guide_doc/ut_coverage.md` 建立覆盖组与语义 bin，覆盖实际观察且已比较的行为；所有已声明 active 场景须真实执行，PASS/FAIL/INCOMPLETE 分别记录，失败保留并归因。
  - 原生覆盖：使用当前签名全量的真实原生行覆盖计数；逐零点按责任与依据分类（gap/optional），不得通过删 bin、降低 goal、缩小交叉或扩大排除取得绿色结果；覆盖数字只引用同轮实际运行。
  - 退出时必须核对：实际原生 DUT 构建身份与输入哈希、实际仿真节点与种子、独立 oracle 与比较证据、未覆盖/未证明范围清单；不把 smoke、退出码 0、目录完整或历史 PASS 当作功能正确性证明。
- **最终结论边界**：即使所有 active 场景通过且覆盖达标，在缺少独立 `confirmed` 设计依据、缺失接口字段独立合同与上层组合验证时仍不能宣称整个 VirtualStoreQueue/StoreQueue 硬件已全部验收；只能报告本次单 DUT 在列明前提与局限下的结果。

## 7. 可观察性与剩余范围

- 可直接观察：19 个输出端口提供 `redirectPtr`（valid+8-bit 物理指针）、`preCommitPtr`（valid+8-bit 物理指针）、`retiredPtr`（8-bit 物理指针，无 valid）、`physicalQueueEnqPtr`（8-bit）、`headRobIdx`（flag+value[7:0]+isFormer，无 valid）、`sqRecoverStall`、`empty`；结合输入历史与真实相位可核对大部分公开行为。
- 不可直接观察/未证明：
  - 内部 128 虚拟槽内容与状态仅通过公开生命周期结果间接核对，不能读内部寄存器当 oracle。
  - PSQ 实际消费脉冲（`deqCount`）未导出为本 SV 端口；真实消费与释放的等价性待独立合同确认。
  - `preCommitPtr/redirectPtr` 在 `valid=0` 时的 payload、`headRobIdx` 在首次 `preCommitMoveValid` 之前的初始/旧值属于 don't-care；`retiredPtr` 与 `preCommitPtr.valid` 在异步复位断言瞬间可能保留同步寄存器旧值、需时钟边沿后比较；不比较未初始化数据，也不计作功能通过。
  - `io_redirect_bits_level` 对同条目取消的精确边界、`sqRecoverStall` 起始相位与 `redirectReg.valid` 的关系、`empty` 是否包含物理在途 flow 属于待独立确认项。
  - 上层 StoreQueue/LsqWrapper 组合、Sbuffer 写出、物理队列数据通路不在本 DUT 范围；`XSError` 未在 SV 保留。

### 7.1 观察精度与未证明义务清单

按 observation-precision 方法三向核对规格语义、源码读写者与实际 85 输入/19 输出端口；无法观察或无独立判据的字段保留 open，不以端口现状关闭义务：

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| O-CANACCEPT | 是否可接受 dispatch | Scala 1 bit `io.enq.canAccept`（SV 无对应输出，仅内部 allowEnqueue） | 无公开端口 | 上游 dispatch 许可控制 | 未验证/保留交接面限制 | 取得独立接口合同对齐 Scala/SV 版本并确认公开可见性 | 上游 producer/设计负责人 | 不能比较接受 backpressure 或断言满队列阻塞响应 |
| O-RESP | 每 uop 接受响应/物理指针 | Scala `io.enq.resp(i).physicalQueuePtr`（8-bit） | 无公开端口 | 上游 uop 响应关联 | 未验证/裁剪候选 | 独立合同确认是否需要响应字段及对齐版本 | 上游/设计负责人 | 无法直接做逐 uop 接受响应比较，只能经后续公开生命周期间接推断 |
| O-REQSTARTPTR | uop 物理起始指针 | Scala `reqStartPtr.sqIdx`（8-bit） | 仅 `reqEndPtr_sqIdx_*` 输入，无 start 输入 | 上游区间描述 | 裁剪/未确认 | 确认 start 是否被消费或本 SV 版本故意移除 | 设计负责人 | 起始地址区间无法独立核对；end 快照可核对 |
| O-DEQCOUNT | PSQ 消费脉冲 | 父实例连接 `deqCount`；SV 无端口 | 仅 `fromPhysicalQueue_deqPtr_*` 8-bit | PhysicalStoreQueue 真实消费事件 | 保留交接面限制/未证明 | 确认 PSQ 消费合同及 deqPtr 静态电平是否等价 | PhysicalStoreQueue/设计负责人 | release 事件与真实消费的等价性无法证明，C-RELEASE 保持 open |
| O-UOPIDX-DEBUG | uop 索引/调试输出 | Scala `uopIdx`、debugUop | SV 无 uopIdx/debugUop 端口或寄存器 | 调试/上层关联 | 裁剪候选/未确认 | 确认无消费者需要 debug 字段或提供独立版本 | 设计负责人 | 调试字段不可观察，不进入功能通过范围 |
| O-XSERROR | 不变量断言 | Scala `XSError` | SV 无断言/信号（搜索无 XSError/assert） | 设计者检查义务 | 未启用/未验证 | 在构建中启用独立检查属性或由上层合同确认 | 构建/操作者 | 不能把 Scala 断言当作已启用检查信用 |
| O-HEADROBIDX | 预提交 ROB 身份输出 | flag+value[7:0]+isFormer（10-bit，无 valid、未复位） | `io_toPhysicalQueue_headRobIdx_*` | 下游/PSQ 身份关联 | 可观察但相位未定义 | 确认 preCommitMoveValid 前的 don't-care 窗口 | 设计负责人 | 仅在许可更新后比较；首次许可前不比较 |
| O-RETIREDPTR | 已退休物理指针 | 8-bit `{first_flag,second_flag,value[5:0]}`，无 valid | `io_toPhysicalQueue_retiredPtr_*` | PSQ/恢复账本 | 可观察但异步断言瞬间含 sync 旧增量 | 确认复位收敛窗口与相位 | 设计负责人 | 复位断言瞬间不比较，时钟边沿后按合同核对 |
| O-EMPTY | 虚拟队列空 | 8-bit 虚拟头尾指针相等（128 槽、2 圈） | `io_empty` | 上层控制 | 可观察但语义范围 open | 确认是否包含物理在途/已预提交未释放条目 | 设计负责人 | 不能从 empty=1 推定物理在途 flow 已清空 |
| O-SQ-RECOVER-STALL | 恢复阻塞相位 | 组合项 state/needCancel/redirectLastValid/redirectReg | `io_sqRecoverStall` | 上游 dispatch 阻塞控制 | 可观察但起止相位与 redirectReg.valid 关系 open | 确认 P0-P4 各相位与 stall 覆盖关系 | 设计负责人 | 只比较已确认相位，未确认窗口不判 PASS |
| O-INTERNAL-STATE | 内部槽/掩码状态 | dataEntries/snapshotQueue/ctrlEntries/deqPtrVec/retireVec（128/8 项） | 无公开直接端口 | 仅内部记账 | 仅实现线索，禁止作 oracle | 不需要关闭；通过公开生命周期间接核对 | 本层验证 | 与公开输出差异只能间接定位，需波形辅助 |

### 7.2 规格复核记录（阶段 3.4.2）

- **核对范围**：3 个实际 RTL 输入（VirtualStoreQueue.sv / VirtualStoreQueue.scala / NewStoreQueue.scala）、4 个内部参考文档与 filelist.f；9 个 behavior_groups、17 个 requirements、17 个 checkpoints、7.1 的 11 项观察精度条目。`UTProject(action="inspect")` 返回 `documents={}`、`document_mode=derive`，无原始输入文档，故不补造逐行映射，来源缺口保持。
- **双向核对**：从端口/状态反查——85 输入/19 输出均能落到 9 个行为族及对应公开观察字段，无越域未归类输入；从要求/来源正查——17 个 requirements 均唯一归属 behavior_group 并各关联 1 个 checkpoint，无孤立或错链 ID；内部资料中未形成独立行为的来源已在 4.1 明确留项且不给信用。
- **实际修正**：① 将 9 个粗粒度要求拆为 17 个可独立判定功能点，并同步 behavior_groups.requirements 与 17 个 checkpoints（3.2/3.3）；② 补齐检查点的真实端口字段、合法刺激、有效相位、独立比较与完成义务；③ 新增 4.1 来源分类与未分类留项、4.2 功能点拆分表、7.1 观察精度与未证明义务清单；④ 修正正文旧引用“见 R-RESET”为 R-RESET-ASYNC/R-RESET-CONVERGE，并更新第 4 节总览说明。
- **待确认项**：所有 inferred/open 依据保持不升级（无 confirmed）；open 功能点为 R-ADMIT-REDIRECT-GUARD、R-RELEASE、R-REDIRECT-CAPTURE、R-REDIRECT-RECOVER、R-RESET-CONVERGE、R-CAPACITY-DOMAIN；Scala/SV 接口版本冲突与 deqCount 缺失保留两侧证据；观察盲区见 7.1。
- **结论边界**：本阶段仅完成设计规格内部一致性与来源追溯复核（Check phase=checkpoints 通过），未运行 DUT，不构成硬件或功能验证通过。

```yaml
kind: design
dut: VirtualStoreQueue
behavior_groups:
  - id: G-ADMIT
    behavior: 在 idle 且内部 allowEnqueue 允许时按 lane 0..7 顺序压紧 valid 且 needAlloc 的 8 lane dispatch，接受项按虚拟槽写入 ROB 身份（flag/value[7:0]/isFormer）、numLsElem 与 end 快照；raw io.redirect.valid=1 时抑制 enqSet 写
    source: VirtualStoreQueue/VirtualStoreQueue.scala#151-197
    responsibility: 本层 VirtualStoreQueue；上游 ROB/dispatch 合法性与容量约束由外部 producer 承接；无公开 canAccept/ready 或 enq.resp 输出
    requirements: [R-ADMIT-ORDER, R-ADMIT-SNAPSHOT, R-ADMIT-REDIRECT-GUARD]
  - id: G-ENDPTR
    behavior: 每接受 uop 保存独占物理 end 快照 snapshotQueue[slot].entryEndSqIdx = reqEndPtr.sqIdx；physicalQueueEnqPtr 在 redirectPtr.valid 时优先取 redirectPtr.bits，否则取当拍最后被接受 lane 的 reqEndPtr.sqIdx
    source: VirtualStoreQueue/VirtualStoreQueue.scala#199-211
    responsibility: 本层 VirtualStoreQueue；物理区间真实分配由上游分配器与 PhysicalStoreQueue 承接；SV 无 enq.resp/reqStartPtr
    requirements: [R-ENDPTR-SNAPSHOT, R-ENDPTR-TAIL]
  - id: G-RETIRE
    behavior: 仅 ROB head 之前连续已分配虚拟前缀可退休，最多 8 项；retireCarry 前缀链与 release 命中生成 retire 掩码，deqPtrVec 推进 popcount，retiredPtr 按被退休 uop 的 numLsElem 总和推进
    source: VirtualStoreQueue/VirtualStoreQueue.scala#254-284
    responsibility: 本层 VirtualStoreQueue 退休记账与公开 retiredPtr；ROB 顺序与 isFormer slot 语义由 fromRob 承接；SV 中 XSError 未保留
    requirements: [R-RETIRE-PREFIX, R-RETIRE-ADVANCE]
  - id: G-PRECOMMIT
    behavior: preCommitMoveValid 要求 preCommitPtr 槽 allocated 且 robIdx 的 flag/value/isFormer 与 robHeadPtr 相等；仅此可推进 preCommitPtr 并输出 preCommitPtr.valid/end 与 headRobIdx；恰在 ROB head 的条目只预提交不自动退休
    source: VirtualStoreQueue/VirtualStoreQueue.scala#286-335
    responsibility: 本层 VirtualStoreQueue preCommit 输出相位；ROB former/latter 语义由上游 ROB 承接；headRobIdx 无 valid 且未复位
    requirements: [R-PRECOMMIT-MATCH, R-PRECOMMIT-STATE]
  - id: G-RELEASE
    behavior: 已分配条目的物理 end 被 fromPhysicalQueue.deqPtr 按完整 8-bit 物理指针顺序达到后产生 preCommitRelease 并参与退休/释放；实际 SV 无 deqCount 端口，父源码却连接 deqCount
    source: VirtualStoreQueue/VirtualStoreQueue.scala#384-388
    responsibility: 本层 VirtualStoreQueue 释放判定；PSQ 真实消费由 PhysicalStoreQueue 承接，消费脉冲与静态 deqPtr 语义未确认
    requirements: [R-RELEASE]
  - id: G-REDIRECT
    behavior: redirect 锁存并经 release/walk 状态机取消年轻后缀；needCancel 按锁存 redirect 与 allocated 生成，回退 enqPtrVec 后选幸存末项 end 或已退休物理指针，输出 redirectPtr.valid/bits 与恢复后的 physicalQueueEnqPtr，sqRecoverStall 覆盖恢复流水
    source: VirtualStoreQueue/VirtualStoreQueue.scala#218-252
    responsibility: 本层 VirtualStoreQueue 恢复状态机与公开输出；外部合法 redirect/dispatch 时序由生产者承接；连续 redirect/同拍组合未确认
    requirements: [R-REDIRECT-CAPTURE, R-REDIRECT-RECOVER]
  - id: G-RESET
    behavior: reset 异步清零 ctrlEntries 分配位、虚拟/预提交指针、allowEnqueue=1、state=idle、physicalQueueEnqPtr、needCancelReg、retireVec、retired 内部指针与 redirect 恢复 valid；empty=1、stall=0；同步寄存器与输出需空闲时钟边沿收敛
    source: VirtualStoreQueue/VirtualStoreQueue.sv#14465-14776
    responsibility: 本层 VirtualStoreQueue 复位响应；复位断言时刻、最小保持时长与同步输出收敛合同待独立确认
    requirements: [R-RESET-ASYNC, R-RESET-CONVERGE]
  - id: G-CAPACITY
    behavior: 虚拟队列容量为 128 uop（8-bit {flag,value[6:0]}），物理 SQ 指针为 8-bit {first_flag,second_flag,value[5:0]}；内部 allowEnqueue 限制 enqPtr>=deqPtr 且 state idle；无公开 canAccept/ready/resp 端口
    source: VirtualStoreQueue/VirtualStoreQueue.scala#214-215
    responsibility: 本层 VirtualStoreQueue 容量边界；容量、恢复阻塞与合法 producer 域由上游 producer/LsqEnqCtrl 承接
    requirements: [R-CAPACITY-BOUNDS, R-CAPACITY-DOMAIN]
  - id: G-EMPTY
    behavior: io_empty 为组合输出，当完整 8-bit 虚拟头尾指针 deqPtrVec_0 与 enqPtrVec_0 相等时为 1；异步复位后为 1，随 enqueue/retire/release/redirect 回退更新
    source: VirtualStoreQueue/VirtualStoreQueue.sv#1234-1236
    responsibility: 本层 VirtualStoreQueue 空状态公开观察；与物理在途 flow 的关系由上层承接，是否包含未 release 条目待确认
    requirements: [R-EMPTY]
requirements:
  - id: R-ADMIT-ORDER
    statement: 在 state==idle 且内部 allowEnqueue=1 时按 lane 0..7 升序压紧 valid && needAlloc 的 dispatch lane 到连续虚拟槽；valid=false 或 needAlloc=false 的 lane 不占槽且不推进 enqPtrVec
    precondition: reset 释放后处于 idle；无同拍 raw io_redirect_valid；不在 sqRecoverStall/needCancelRegValid 恢复期发 dispatch；满足上游合法 dispatch 序列与容量域；不假设公开 canAccept/ready
    observation: 通过后续公开输出 physicalQueueEnqPtr/preCommitPtr/retiredPtr/redirectPtr/empty 与独立接受账本间接核对；SV 无 enq.resp 或接受计数端口
    timing: 接受项与 enqPtrVec 在有效 dispatch 边沿更新（needCancelRegValid=0 分支）；公开响应相位由独立参考与波形核对
    source: VirtualStoreQueue/VirtualStoreQueue.scala#151-197
    basis: inferred
    next_action: 取得独立接口/行为规格确认 8 lane 压紧顺序、needAlloc/valid 门控与无公开 ready 的合法输入域
  - id: R-ADMIT-SNAPSHOT
    statement: 每个被接受 uop 在 enqSet 写 ctrlEntries.allocated=1、dataEntries 的 ROB 身份（flag/value[7:0]/isFormer）、numLsElem[4:0] 与 snapshotQueue 的 reqEndPtr.sqIdx；SnapshotInterval=1 下 getEntryEndSqIdx 直接读该槽
    precondition: 同 R-ADMIT-ORDER 的合法 dispatch 与已分配物理 end（8-bit first_flag/second_flag/value）；numLsElem 满足确认后的合法域
    observation: 后续公开 preCommitPtr/retiredPtr/redirectPtr/empty 与独立身份/flow 账本；内部 dataEntries/snapshotQueue 不可作 oracle
    timing: 在 dispatch 接受边沿写入；后续按公开输出相位核对
    source: VirtualStoreQueue/VirtualStoreQueue.scala#151-197
    basis: inferred
    next_action: 独立规格确认保存字段、Scala uopIdx 在本 SV 缺失的语义与 numLsElem 合法域
  - id: R-ADMIT-REDIRECT-GUARD
    statement: raw io.redirect.valid=1 时所有 enqSet 写被抑制、不写 entry/snapshot；同时 enqPtrVecNext 仍可能按 enqNumber 增加（SV 实现风险，作为接口压力边界保留）
    precondition: 至少一拍 raw redirect.valid=1 与 dispatch lane 相交；该同拍组合是否属于合法 producer 域未确认
    observation: 后续槽内容/生命周期与 empty/指针输出；内部 enqSet 条件仅作实现证据而非 oracle
    timing: 组合于当拍 enqSet，边沿后可见指针是否推进
    source: VirtualStoreQueue/VirtualStoreQueue.sv#5999-14317
    basis: open
    next_action: 请规格/设计负责人确认同拍 raw redirect+dispatch 是否合法及 enqSet 抑制与 enqPtrVec 推进不一致的期望行为
  - id: R-ENDPTR-SNAPSHOT
    statement: 每接受 uop 将独占物理 end 快照 reqEndPtr.sqIdx 写入 snapshotQueue[slot].entryEndSqIdx；后续 preCommit/redirect 恢复读取该 end
    precondition: 合法 dispatch 与合法 reqEndPtr 物理分配结果（8-bit first_flag/second_flag/value）
    observation: 后续 preCommitPtr.bits/redirectPtr.bits/retiredPtr 与独立 end 账本
    timing: 接受边沿写入；后续相位随 preCommit/redirect 公开输出
    source: VirtualStoreQueue/VirtualStoreQueue.scala#199-211
    basis: inferred
    next_action: 确认 end 快照与 numLsElem=0/1/2/16、0-flow uop 及跨 SnapshotInterval 的合同
  - id: R-ENDPTR-TAIL
    statement: physicalQueueEnqPtr 在 redirectPtr.valid 时优先取 redirectPtr.bits；否则当存在可接受 lane 且 raw redirect.valid=0 时取当拍最后被接受 lane 的 reqEndPtr.sqIdx；否则保持
    precondition: 合法 reqEndPtr 分配；同拍 redirectPtr.valid 与 enq 优先级未独立确认
    observation: io_toPhysicalQueue_physicalQueueEnqPtr_* 公开输出及后续 redirect/preCommit 输出
    timing: 在有效 dispatch 或 redirectPtr.valid 边沿后更新；异步复位清零
    source: VirtualStoreQueue/VirtualStoreQueue.scala#199-211
    basis: inferred
    next_action: 独立规格确认 redirectPtr.valid 同拍优先级与末 lane reqEndPtr 规则
  - id: R-RETIRE-PREFIX
    statement: 仅按程序顺序早于 ROB head 的连续已分配虚拟前缀可退休；retireBaseVec 由 isBeforeSlot（含 isFormer）与 allocated 生成，retireCarryVec 以前缀链传递并受 preCommitRelease 命中或入，每拍最多 8 个 deqPtrVec 槽
    precondition: 合法递增 ROB head（idle 每拍捕获、release/walk 保持）、已分配条目与合法 deqPtr 释放序列；不越过未退休 head
    observation: retiredPtr、empty 与后续 preCommit/redirect 公开输出；内部 retireVec/deqPtrVec 不可作 oracle
    timing: retireBase/retireCarry 组合，retireVec 寄存；与 ROB head 同拍关系待独立确认
    source: VirtualStoreQueue/VirtualStoreQueue.scala#254-284
    basis: inferred
    next_action: 确认 ROB slot/isFormer 比较语义、8 槽前缀上限与 preCommitRelease 旁路条件
  - id: R-RETIRE-ADVANCE
    statement: deqPtrVec 按已寄存 retireVec 掩码 popcount 推进，retiredPtr 按被退休 uop 的 numLsElem 总和推进而非 uop 数；retireReqNumVec/retireReqNumReg 再寄存后经 retireValidReg 驱动 retiredPtr
    precondition: 合法 retire 掩码与条目 numLsElem；合法 flow 总账
    observation: io_toPhysicalQueue_retiredPtr_* 真实沿、empty 及后续公开输出
    timing: 多级寄存延迟（Scala 254-284,318-324；SV 14333-14366,16103-16106）；确切公开延迟待独立确认
    source: VirtualStoreQueue/VirtualStoreQueue.scala#254-284
    basis: inferred
    next_action: 确认 retiredPtr 多级延迟与按 flow 总和的输出相位
  - id: R-PRECOMMIT-MATCH
    statement: preCommitMoveValid 仅在 dataEntries(preCommitPtr.value).robIdx 的 flag/value[7:0]/isFormer 全等 robHeadPtr 且 ctrlEntries.allocated=1 时为真
    precondition: 合法 ROB head 与已分配 preCommitPtr 条目；headRobIdx 只在有效更新后比较
    observation: preCommitPtr.bits 推进与 headRobIdx_* 公开输出
    timing: 组合于当前寄存器状态；preCommitMoveValid 边沿触发 payload/headRobIdx 捕获
    source: VirtualStoreQueue/VirtualStoreQueue.scala#286-335
    basis: inferred
    next_action: 确认 isSameSlot 是否含 isFormer 相等与 ROB head 合法语义
  - id: R-PRECOMMIT-STATE
    statement: preCommitPtr 在 redirectReg.valid 时取 deqPtrVecNext.head，在 preCommitMoveValid 且不等于 enqPtrVec.head 时加 1，否则在 preCommitPtr<=deqPtrHead 时跟随 deqPtrVecNext.head；preCommitPtr.valid=preCommitValid_REG&~redirectReg_valid；payload 与 headRobIdx 在 preCommitMoveValid 边沿由 end 快照与条目 robIdx 捕获；恰在 ROB head 仅预提交不自动退休
    precondition: 合法 ROB head、已分配条目与合法 redirect 序列
    observation: io_toPhysicalQueue_preCommitPtr_{valid,bits} 与 headRobIdx_*；valid=0 时 payload 不比较；首次许可前/复位后 headRobIdx 不计作有效
    timing: preCommitValid_REG 对前拍 (preCommitPtr>deqPtrHead || preCommitMoveValid) 寄存；payload/headRobIdx 在 preCommitMoveValid 边沿寄存；redirectReg.valid 当拍屏蔽 valid
    source: VirtualStoreQueue/VirtualStoreQueue.scala#286-335
    basis: inferred
    next_action: 确认 preCommit valid 保持/重复观察语义、headRobIdx 无 valid 的 don't-care 窗口与追赶规则
  - id: R-RELEASE
    statement: 对 deqPtrVec 的 8 个槽，preCommitRelease(i) = (fromPhysicalQueue.deqPtr 按完整 8-bit {first_flag,second_flag,value} 顺序 >= getEntryEndSqIdx(deqPtrVec_i)) && ctrlEntries[deqPtrVec_i.value].allocated；命中参与 retireCarryVec 并允许清除分配/释放；当前 SV 无 deqCount 消费脉冲端口，父源码却连接 deqCount
    precondition: 合法 PSQ 消费/物理指针前进且完整物理前缀；与内部文档 deqCount.valid 描述的关系待确认；不向未许可/未预提交条目制造任意 deqPtr 静态值
    observation: 后续槽复用、retiredPtr/preCommit/redirect/empty 公开结果；SV 无直接释放事件或 deqCount 端口
    timing: 比较为组合，使用当前寄存器 deqPtrVec 槽与快照，作用到退休/分配清除边沿
    source: VirtualStoreQueue/VirtualStoreQueue.scala#384-388
    basis: open
    next_action: 请设计负责人确认 SV 缺少 deqCount 端口时 deqPtr 是否成为消费事件合同、合法 deqPtr 前进规则及 preCommitRelease 可旁路前缀的条件；核对父实例 deqCount 连接
  - id: R-REDIRECT-CAPTURE
    statement: redirect 在 io.redirect.valid 时锁存 redirect.bits（level/robIdx flag/value/isFormer）于 redirectReg；redirectReg.valid 在 idle 取 RegNext(io.redirect.valid)、在 walk 恒有效；needCancel 按锁存 redirect 与 allocated 生成，needCancelRegValid 时按 cancelCount 回退 enqPtrVec 并捕获 redirectLastValidPtr
    precondition: 合法 ROB flush/redirect 与 dispatch 序列，含可取消后缀、已退休未释放项与空队列情形；不假设同拍 raw redirect+dispatch 合法；连续 redirect 语义待确认
    observation: redirectPtr.valid、physicalQueueEnqPtr、sqRecoverStall、empty 的逐拍公开输出
    timing: 按源码注释 P0 redirectReg.valid → P1 needCancelRegValid/回退；确切相位待独立确认
    source: VirtualStoreQueue/VirtualStoreQueue.scala#218-252
    basis: open
    next_action: 取得独立规格确认 redirect 各相位、level=0/1 同条目取消边界、连续 redirect 与合法相邻拍 dispatch
  - id: R-REDIRECT-RECOVER
    statement: redirectLastValidPtrValid 时若幸存非空选 getEntryEndSqIdx(redirectLastValidPtr)，否则选 toPhysicalQueueRetirePtrNext，形成 redirectPtr.bits 并寄存 valid；redirectPtr.valid 时优先更新 physicalQueueEnqPtr；若 idle 存在 headIsRetired 先经 release 状态等 head 退休再 walk；sqRecoverStall=|state|needCancelRegValid|redirectLastValidPtrValid|toPhysicalQueueRedirectValid
    precondition: 合法 redirect 锁存后恢复历史，含幸存/空恢复与已退休未释放项
    observation: io_toPhysicalQueue_redirectPtr_*、physicalQueueEnqPtr_*、sqRecoverStall、empty 逐拍输出；redirectPtr.valid=0 时 payload 不比较
    timing: 按 P2 redirectLastValidPtrValid/选恢复 end → P3 redirectPtr.valid → P4 PSQ；sqRecoverStall 不含单独 P0 redirectReg.valid；确切相位待确认
    source: VirtualStoreQueue/VirtualStoreQueue.scala#218-252
    basis: open
    next_action: 取得独立规格确认恢复选择优先级、release/walk 转移与 sqRecoverStall 起止相位
  - id: R-RESET-ASYNC
    statement: reset 高有效异步清零 ctrlEntries.allocated、enqPtrVec/deqPtrVec 初始槽位、preCommitPtr、allowEnqueue=1、state=idle、physicalQueueEnqPtr、needCancelReg/needCancelRegValid、retireVec_REG、toPhysicalQueueRetirePtr、redirectLastValidPtrValid、toPhysicalQueueRedirectValid
    precondition: 在空闲、活动或恢复中施加 reset 并保持至少覆盖所需时钟边沿；合法空闲输入下复位释放后新事务
    observation: reset 断言沿前后 19 个公开输出；比较 empty=1、sqRecoverStall=0、redirectPtr.valid=0、physicalQueueEnqPtr=0
    timing: 异步断言立即生效于异步复位寄存器，输出组合项同步反映
    source: VirtualStoreQueue/VirtualStoreQueue.sv#14465-14776
    basis: inferred
    next_action: 确认 reset 断言时刻、保持时长与异步清零集合
  - id: R-RESET-CONVERGE
    statement: retireValidReg/retireReqNumReg/preCommitValid_REG/headRobIdx_r_*/redirectReg_*/toPhysicalQueueRedirectPtr/dataEntries/snapshotQueue 等不在异步复位支路；需至少一个空闲时钟边沿后 retiredPtr=0、preCommitPtr.valid=0，旧 payload/headRobIdx 保持 don't-care，dataEntries/snapshotQueue 旧值不得被当作答案
    precondition: reset 释放后提供合法空闲输入并经历至少一个时钟边沿
    observation: 边沿后 retiredPtr/preCommitPtr.valid/redirectPtr payload 收敛；不比较未初始化/旧 headRobIdx 或 valid=0 payload
    timing: 同步块在 posedge clock 收敛；最小保持/释放合同与 3 拍经验值待独立确认
    source: VirtualStoreQueue/VirtualStoreQueue.sv#14465-14776
    basis: open
    next_action: 确认同步寄存器收敛窗口、复位是否应清除 sync-only payload/headRobIdx 及复位后首个合法事务
  - id: R-CAPACITY-BOUNDS
    statement: 虚拟队列容量为 128 uop，虚拟指针 8-bit = {flag,value[6:0]}（enqPtrVec/deqPtrVec 各 8 槽）；物理 SQ 指针 8-bit = {first_flag,second_flag,value[5:0]} 对应 64 项×2 flags；跨圈/半圈比较需按完整指针
    precondition: 上游合法容量约束与物理 end 完整 SQ 比较无半圈歧义
    observation: 接近容量边界及回绕时的真实接受、退休、恢复与 empty 输出；无公开 occupancy/canAccept 输出
    timing: 随合法运行时序与独立参考账本对齐
    source: VirtualStoreQueue/VirtualStoreQueue.scala#59,94,214-215
    basis: inferred
    next_action: 确认 128/64 容量、指针位宽与跨圈比较合同
  - id: R-CAPACITY-DOMAIN
    statement: 内部 allowEnqueue=(enqPtr>=deqPtr && state==idle) 非公开端口；SV 无公开 canAccept/ready/enq.resp 与 Scala XSError；合法 producer 须避免满队列 dispatch、state!=idle/恢复期 dispatch、同拍 raw redirect+dispatch
    precondition: 按推断的上游合法 producer 约束构造输入，不伪造 ready/响应
    observation: 接近满/恢复阻塞时的真实接受与公开生命周期结果；容量满阻塞不可由端口直接观察
    timing: 与合法 producer 约束和独立参考账本对齐
    source: VirtualStoreQueue/VirtualStoreQueue.scala#214-215
    basis: open
    next_action: 请设计负责人提供容量与恢复阻塞的公开可见性说明与合法 producer 合同，并确认 Scala/SV 接口版本差异
  - id: R-EMPTY
    statement: io_empty 是完整 8-bit 虚拟头尾指针 {deqPtrVec_0_flag,deqPtrVec_0_value[6:0]}=={enqPtrVec_0_flag,enqPtrVec_0_value[6:0]} 的组合相等比较；异步复位后为 1，dispatch/redirect/release/retire 使指针变化后逐拍反映
    precondition: 任意合法运行状态；以独立未退休虚拟条目账本核对
    observation: io_empty 每个时钟周期的值，并与 preCommit/retired/redirect 公开输出联合核对
    timing: 组合于当前已寄存指针；异步复位立即为 1；enqPtrVec/deqPtrVec 在 posedge clock 更新后下一拍反映
    source: VirtualStoreQueue/VirtualStoreQueue.sv#1234-1236
    basis: inferred
    next_action: 确认 empty 只表示虚拟队列头尾相等还是需包含物理在途/已预提交未释放条目语义，以及 reset/redirect 回退后的期望相位
checkpoints:
- id: C-ADMIT-ORDER
  requirement: R-ADMIT-ORDER
  stimulus: 合法 producer 域内，reset 释放后 idle 时通过 io_enq_req_0..7_* 逐 lane 构造混合 valid/needAlloc：覆盖单 lane、稀疏/密集 lane、needAlloc=0
    且 valid=1、valid=0 带非零旧 payload；同拍不置 io_redirect_bits_valid（不构造非法同拍 redirect+dispatch）；不超容量域。
  observation: 在 dispatch 接受沿及随后空闲沿快照公开输出 io_toPhysicalQueue_physicalQueueEnqPtr_{first_flag,second_flag,value[5:0]}、io_empty、io_toPhysicalQueue_retiredPtr_*、io_toPhysicalQueue_preCommitPtr_*；接受沿前后各一拍窗口，posedge
    clock 后读取。不读 enqPtrVec/dataEntries 作 oracle。
  comparison: 独立软件账本按 lane 0..7 压紧 valid&&needAlloc，记录每 uop 身份/end；比较公开尾指针、empty 等可观察后果及未接受 lane 无占槽副作用；完成义务：逐 uop 对账接受集合与无额外推进，空队列保持；当前未执行。
- id: C-ADMIT-SNAPSHOT
  requirement: R-ADMIT-SNAPSHOT
  stimulus: 合法 idle dispatch 不同 ROB 身份（io_enq_req_*_bits_uop_robIdx_{flag,value[7:0],isFormer} 取可区分值）与 numLsElem[4:0]（含 0/1/2/多
    flow；16 仅合同确认后），每 uop 唯一递增 reqEndPtr.sqIdx；随后合法前移 ROB head 或 redirect 使保存值经公开输出暴露。
  observation: 在真实 preCommitMoveValid 后的 preCommitPtr.bits_{first_flag,second_flag,value[5:0]}（end）、redirectPtr.valid 时的 redirectPtr.bits、retiredPtr
    增量及 headRobIdx_{flag,value[7:0],isFormer} 上读取；相位按对应公开有效沿；不读 dataEntries/snapshotQueue 作答案。
  comparison: 独立账本保存每 uop 身份/numLsElem/end 快照，按身份对应比较公开输出字段；完成义务：每个接受 uop 的快照至少经一条公开消费路径核对，无法暴露项明确列 gap；当前未执行。
- id: C-ADMIT-REDIRECT-GUARD
  requirement: R-ADMIT-REDIRECT-GUARD
  stimulus: 仅在规则/合法域确认后构造 raw io_redirect_bits_valid=1 与 dispatch valid 同拍，并以无 redirect 的同类 dispatch 作成对控制；触发前保持合法 idle，记录同拍
    lane valid/needAlloc 与 redirect 全字段。
  observation: 同拍沿前后逐拍公开输出：io_empty、physicalQueueEnqPtr_*、retiredPtr_*、preCommitPtr.valid/bits、redirectPtr.valid/bits；区分 enqSet
    抑制与 enqPtrVec 是否仍推进。内部 enqSet 仅线索，不当 oracle。
  comparison: 当前规则 open，未独立确认期望前不得判定 PASS；完成义务：负责人确认同拍合法性/期望后，建立独立预期并执行成对控制比较 enqSet 抑制与指针推进是否一致；当前保留 open 未执行。
- id: C-ENDPTR-SNAPSHOT
  requirement: R-ENDPTR-SNAPSHOT
  stimulus: 合法 dispatch 多个 uop，每 uop reqEndPtr.sqIdx 唯一并覆盖 numLsElem=0/1/2/多 flow/16（域确认后）；随后使最老条目到 ROB head 触发 preCommit，另做幸存非空
    redirect 暴露 end。
  observation: 在 preCommitMoveValid 后读取 preCommitPtr.bits_{first_flag,second_flag,value[5:0]}；在 redirectPtr.valid 时读取 redirectPtr.bits_*
    的 8-bit 物理 end；按有效输出相位采样，不读 snapshotQueue。
  comparison: 独立 flow/end 账本按 uop 身份保存 reqEndPtr 快照并计算期望 end；比较有效相位公开 bits；完成义务：每个被及条目的 end 至少经 preCommit 或 redirect 公开输出核对一次，未观测路径留
    gap；当前未执行。
- id: C-ENDPTR-TAIL
  requirement: R-ENDPTR-TAIL
  stimulus: 合法 idle dispatch 序列使 physicalQueueEnqPtr 推进并回绕（value[5:0] 进位到 first_flag/second_flag），覆盖保持、更新与 redirectPtr.valid
    同拍 enq 优先级边界（合法性待确认）；输入含稀疏 lane。
  observation: 逐拍 io_toPhysicalQueue_physicalQueueEnqPtr_{first_flag,second_flag,value[5:0]}，以及 redirectPtr.valid 输出的同拍/下一拍公开输出；时钟沿采样。
  comparison: 独立物理尾账本：redirectPtr.valid 优先取 redirectPtr.bits，否则取最后被接受 lane 的 reqEndPtr.sqIdx，否则保持；比较全部 8 bit 并核对 empty 等后果；完成义务：覆盖保持/更新/优先级三路径；当前未执行。
- id: C-RETIRE-PREFIX
  requirement: R-RETIRE-PREFIX
  stimulus: reset 后合法 dispatch ≥8 个 uop，逐步前移 io_fromRob_robHeadPtr_{flag,value[7:0],isFormer}，覆盖部分批次、满 8 项批次、恰在 ROB head、isFormer
    不同 slot、未分配项与已预提交未退休项；合法 PSQ deqPtr 前进序列按合同确认构造。
  observation: 逐拍 io_toPhysicalQueue_retiredPtr_*、io_empty、io_toPhysicalQueue_preCommitPtr_* 及后续 redirectPtr 输出；posedge clock
    寄存链采样；内部 deqPtrVec/retireVec 仅线索。
  comparison: 独立 ROB 顺序/allocated 前缀账本（isBeforeSlot 含 isFormer 比较），核对不越过未退休 head、每拍 ≤8 槽、preCommitRelease 命中旁路；完成义务：每个前缀边界（含
    head 恰同 slot、空/满批次）有公开观察或明确 gap；当前未执行。
- id: C-RETIRE-ADVANCE
  requirement: R-RETIRE-ADVANCE
  stimulus: 多 uop 且 numLsElem 混合（0/1/2/多 flow）连续退休，区分 uop 计数与 numLsElem 总和；含部分/满批次并保持合法 deqPtr 释放序列；采集多拍窗口覆盖寄存链。
  observation: 逐拍 io_toPhysicalQueue_retiredPtr_{first_flag,second_flag,value[5:0]} 与 io_empty，多 posedge clock 窗口采样；内部 retireReqNumReg/retiredPtr
    信号不作 oracle。
  comparison: 独立 flow 总账计算每拍退休 uop 的 numLsElem 总和并预测公开 retiredPtr 相对增量与相位，核对按 flow 总和而非 uop 数；完成义务：覆盖 0 增量、正增量、多级延迟窗口并记录确认后的相位；当前未执行。
- id: C-PRECOMMIT-MATCH
  requirement: R-PRECOMMIT-MATCH
  stimulus: 合法 dispatch 构造 ROB head 同 slot 多 uop（flag/value/isFormer 全等或仅 isFormer 不同）、非 head 条目、未分配槽条目；改变 robHeadPtr 比较边界，reset
    后保持合法 idle 输入。
  observation: 逐拍 io_toPhysicalQueue_preCommitPtr_valid/bits_{first_flag,second_flag,value[5:0]} 与 io_toPhysicalQueue_headRobIdx_{flag,value[7:0],isFormer}；posedge
    clock 后采样；valid=0 payload 不比较。
  comparison: 独立 ROB 身份顺序账本（flag+value+isFormer 全等且 allocated）判断 preCommitMoveValid，核对仅全等且 allocated 时 bits 推进；完成义务：覆盖全等/isFormer
    不同/未分配三类，缺少可观察后果时留 gap；当前未执行。
- id: C-PRECOMMIT-STATE
  requirement: R-PRECOMMIT-STATE
  stimulus: 合法序列覆盖 preCommitPtr 追赶 deqPtr、恰在 ROB head（只预提交不退休）、redirectReg.valid 屏蔽与 preCommitMoveValid 捕获 end/headRobIdx；在合法边界操作
    robHeadPtr/redirect。
  observation: 逐拍 preCommitPtr.valid 与 bits_*、headRobIdx_*；只在 valid=1 时比较 payload/headRobIdx，valid=0 payload 与首次许可前 headRobIdx
    明示不比较；时钟沿后采样。
  comparison: 独立 preCommit 状态/end 账本预测 bits 更新规则（redirect 取 deqPtr head、move 加 1、追 deqPtrHead）、valid=preCommitValid_REG&~redirectReg_valid
    与捕获相位，核对不自动退休；完成义务：valid 屏蔽/保持/捕获/追赶路径均有观察或 gap；当前未执行。
- id: C-RELEASE
  requirement: R-RELEASE
  stimulus: 已退休/预提交条目后，在合同确认的合法 deqPtr 前进序列中覆盖部分多 flow、deqPtr 到达/越过 entryEnd、8-slot 窗口；禁止任意静态 deqPtr 值；每条序列附独立物理前缀。
  observation: 后续槽复用、io_toPhysicalQueue_retiredPtr_*、preCommitPtr、redirectPtr、io_empty 的公开输出；SV 无 deqCount，无法直接观察释放事件。
  comparison: 独立物理前缀账本比较 preCommitRelease 组合条件 (deqPtr>=end && allocated) 及后果；因 deqPtr/deqCount 合同 open，当前只能保留未决；完成义务：负责人确认合同后补齐事件/副作用比较并核对父实例
    deqCount 缺失影响；当前未执行 open。
- id: C-REDIRECT-CAPTURE
  requirement: R-REDIRECT-CAPTURE
  stimulus: 合法 redirect/flush 覆盖零/部分/全部可取消后缀、level=0/1、已退休未释放项、空队列恢复与连续恢复边界；dispatch 放在 redirect 前一拍（不同拍 raw redirect+dispatch）；配合法
    ROB head/fromRob 序列。
  observation: 逐拍 io_toPhysicalQueue_redirectPtr_valid、physicalQueueEnqPtr_*、io_sqRecoverStall、io_empty；相位按 P0 redirectReg.valid
    → P1 needCancelRegValid/回退；内部 redirectReg/needCancelReg 仅作实现线索。
  comparison: 独立取消集合/回退指针账本计算需取消的 allocated 年轻后缀及回退 enqPtrVec；与公开输出逐拍比较；因相位与 level 边界 open 当前保留未决；完成义务：确认后覆盖所有取消集合与 level
    边界；当前未执行 open。
- id: C-REDIRECT-RECOVER
  requirement: R-REDIRECT-RECOVER
  stimulus: 在上述合法 redirect 后构造幸存非空/空恢复、release 后 walk、idle 下 headIsRetired 先 release 再 walk；覆盖恢复流水全窗口。
  observation: 逐拍 redirectPtr.valid/bits_*、physicalQueueEnqPtr_*、io_sqRecoverStall、io_empty、headRobIdx 与 preCommitPtr 屏蔽；valid=0
    时 payload 不比较；按 P2-P4 相位窗口采样。
  comparison: 独立幸存 end/已退休物理指针/物理尾账本和 recovery 状态相位比较；核对 redirectPtr 优先更新 physicalQueueEnqPtr 及 stall 覆盖；完成义务：覆盖每条恢复路径并核对空/非空选择；当前未执行
    open。
- id: C-RESET-ASYNC
  requirement: R-RESET-ASYNC
  stimulus: 分别在空闲、活动（有已分配项）、恢复中（state!=idle）施加高有效 reset 并保持覆盖至少一个时钟沿；记录断言沿时刻与前后输入。
  observation: reset 断言沿前后 19 个公开输出；重点 io_empty=1、io_sqRecoverStall=0、redirectPtr.valid=0、physicalQueueEnqPtr=0、preCommitPtr.valid；无
    valid 的 payload/headRobIdx 不比较。
  comparison: 独立异步复位合同定义清零集合与断言瞬间组合输出，核对异步块寄存器与组合输出；完成义务：三种状态均观察断言瞬间，未确认保持时长/清零集合列 open；当前未执行。
- id: C-RESET-CONVERGE
  requirement: R-RESET-CONVERGE
  stimulus: reset 释放后提供合法空闲输入并经历至少一个（及 3 拍边界）时钟沿；随后发起新 UID 合法事务。
  observation: 边沿后逐拍 retiredPtr=0、preCommitPtr.valid=0、redirectPtr payload 收敛；sync-only 旧 dataEntries/snapshotQueue/headRobIdx_r_*
    不比较；新事务公开生命周期。
  comparison: 独立收敛窗口合同（待确认）与空闲输入后公开输出比较；旧 payload/headRobIdx 明示不比较；完成义务：确认收敛窗口并核对新事务不被旧 sync 状态污染；当前未执行 open。
- id: C-CAPACITY-BOUNDS
  requirement: R-CAPACITY-BOUNDS
  stimulus: 合法 producer 约束下逼近虚拟 128 槽（跨 8-bit {flag,value[6:0]} 回绕）与物理 64 flow（跨 {first_flag,second_flag,value[5:0]} 回绕）边界，含跨圈与半圈比较边界；不发非法满队列
    dispatch。
  observation: 真实接受/退休/恢复与 io_empty 公开输出；无 occupancy 端口，仅从公开生命周期推断；时钟沿后采样。
  comparison: 独立容量/flow 账本验证指针位宽与跨圈比较语义；完成义务：覆盖容量上下界与回绕，缺直接观察处用公开生命周期间接核对并记录盲区；当前未执行。
- id: C-CAPACITY-DOMAIN
  requirement: R-CAPACITY-DOMAIN
  stimulus: 在推断合法 producer 约束内运行（避免满队列 dispatch、state!=idle/恢复期 dispatch、同拍 raw redirect+dispatch）；不伪造 ready/响应；非法输入仅作压力边界标注。
  observation: 接近满/恢复阻塞时真实接受与公开生命周期输出；容量阻塞无直接端口，记录不可观察范围。
  comparison: 独立合法域账本比较，不得用未公开 ready 作为期望；完成义务：确认合法 producer 合同后落地合法域检查，未确认约束保留 open；当前未执行。
- id: C-EMPTY
  requirement: R-EMPTY
  stimulus: 从 reset 空态出发执行 dispatch→retire→release 与 redirect 回退至空，再进入新 UID 生命周期；覆盖非空到空、活动保持与回绕后等空。
  observation: 每时钟周期 io_empty，并与 preCommitPtr/retiredPtr/redirectPtr 公开快照联合采集；async reset 立即为 1，posedge 后下一拍更新。
  comparison: 独立未结清虚拟条目账本（完整 8-bit 头尾相等）逐拍预测 io_empty；核对 reset 后为 1 与回退相位；完成义务：覆盖空/非空/回退至空/回绕等空全路径并联合核对；当前未执行。
```
