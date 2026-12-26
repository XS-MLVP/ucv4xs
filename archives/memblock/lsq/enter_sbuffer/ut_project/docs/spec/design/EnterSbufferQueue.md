
# EnterSbufferQueue 设计规格

## 范围与输入身份

本 DUT 是 XiangShan Store 分支中 DeqModule 与 Sbuffer 之间的两项保序缓冲 EnterSbufferQueue，负责保存已提交 store 写请求、按接受顺序输出到 Sbuffer，并记录每个请求的 SQ dequeue 消费标记。本次实际顶层与编译输入为 `EnterSbufferQueue/EnterSbufferQueue.sv`（firtool-1.162.0-param 生成，298 行，sha256 `ba82175bb4d6d9829c09c729c931bfa37f4a0d0d6f1ad1e52a3d1c15edc07601`）；`EnterSbufferQueue/filelist.f` 仅包含该文件。`EnterSbufferQueue/NewStoreQueue.scala`（sha256 `4a073d45faa202ca8a608c85de8555b679c6308535c093899322ecdb1cbbdf4d`）是源码出处与上下游依据，不是本次编译输入。来源版本为设计文档记录的 XiangShan commit `893e1580b705d81f113c30c7a05734e09a08050e`；设计资料记 `NewStoreQueue.scala:727-845`，而工作区实际文件的类注释/定义为 `:724-867`（类体 `:749-867`），并在 `DeqModule` 内于 `:923` 实例化，二者行号差异属于基线版本不同，行为核对以工作区文件和已记录哈希为准。RTL 没有可配置参数，固定为 2 个物理 entry、2 路输入、2 路输出。

本阶段为 `document_mode=derive`，`UTProject(action="inspect")` 返回 `documents={}`，工作区中 `design__enter-sbuffer-queue.md`、`design__README.md`、`verification__README.md`、`verification__plan.md` 是随任务提供的验证侧整理材料，设计 README 明确“未声明设计 owner 批准”；RTL 和端口形状也不能作为独立确认来源。因此本规格不写任何 `confirmed` 要求，所有行为保持 `inferred`，关键接口边界保持 `open` 并列出下一确认动作。取得设计 owner 或上游接口合同确认后再升级依据。

## 端口、单位与可观察性

### 时钟、复位与端口清单

本 DUT 有单一时钟 `clock`（上升沿采样并更新状态寄存器）和异步高有效 `reset`（RTL 为 `always @(posedge clock or posedge reset)`）；`reset` 是唯一中止全部在途请求的输入，没有 redirect 端口。顶层共有 17 个输入（含 `clock`、`reset`）和 17 个输出，方向与位宽如下（与 `EnterSbufferQueue/EnterSbufferQueue.sv#L46-L81` 逐项核对）：

| 端口 | 方向 | 位宽 | 说明 |
|---|---|---|---|
| `clock` | 输入 | 1 | 上升沿采样并更新状态寄存器 |
| `reset` | 输入 | 1 | 异步高有效；清除 allocated 与读写指针 |
| `io_fromDeqModule_0_ready` / `io_fromDeqModule_1_ready` | 输出 | 1 | 输入容量 ready；`ready1` 受 `ready0` 门控 |
| `io_fromDeqModule_0_valid` / `io_fromDeqModule_1_valid` | 输入 | 1 | 合法前缀输入 valid（lane1 为真时 lane0 必须为真） |
| `io_fromDeqModule_0_bits_addr` / `io_fromDeqModule_1_bits_addr` | 输入 | 48 | 字节物理地址 |
| `io_fromDeqModule_0_bits_wline` / `io_fromDeqModule_1_bits_wline` | 输入 | 1 | 写整 cacheline 标记 |
| `io_fromDeqModule_0_bits_vaddr` / `io_fromDeqModule_1_bits_vaddr` | 输入 | 50 | 虚拟地址 |
| `io_fromDeqModule_0_bits_data` / `io_fromDeqModule_1_bits_data` | 输入 | 128 | 写数据 |
| `io_fromDeqModule_0_bits_mask` / `io_fromDeqModule_1_bits_mask` | 输入 | 16 | 字节写掩码 |
| `io_fromDeqModule_0_bits_deqPtrMove` | 输入 | 1 | lane0 请求的 SQ 消费 credit 标记 |
| `io_fromDeqModule_1_bits_deqPtrMove` | 不存在 | - | 源码固定为 true 并被优化删除，不能绑定 |
| `io_toSbuffer_req_0_ready` / `io_toSbuffer_req_1_ready` | 输入 | 1 | 下游 Sbuffer ready（合法域要求前缀） |
| `io_toSbuffer_req_0_valid` / `io_toSbuffer_req_1_valid` | 输出 | 1 | 输出 valid；lane1 为真时 lane0 必须为真 |
| `io_toSbuffer_req_0_bits_*` / `io_toSbuffer_req_1_bits_*` | 输出 | 同输入 5 字段 | `addr[47:0]`、`vaddr[49:0]`、`data[127:0]`、`mask[15:0]`、`wline` |
| `io_deqPtrMove_0` / `io_deqPtrMove_1` | 输出 | 1 | 组合消费脉冲，仅在对应输出真实 fire 且该请求 credit 为真时为 1 |
| `io_empty` | 输出 | 1 | 当前排队请求数为 0 时为 1 |

### 单位、可观察性与未证明观察面

输入来自 `io_fromDeqModule_0/1`，每路有效 payload 为 `addr[47:0]`、`vaddr[49:0]`、`data[127:0]`、`mask[15:0]`、`wline`；只有输入 0 带 `bits_deqPtrMove`，输入 1 的该字段被常量 true 优化删除，不能绑定不存在的引脚。输出到 `io_toSbuffer_req_0/1` 的 payload 为同样的 5 个字段，另有 `io_deqPtrMove_0/1` 组合消费脉冲和 `io_empty`。地址单位为字节地址，`vaddr` 为 50 位虚拟地址，`data` 为 128 位写数据，`mask` 为 16 位字节掩码。`full/freeCount`、`prefetch`、`vecValid` 未保留为当前 top 端口，按观察缺口登记，不按端口现状改小需求：

| 字段/行为 | 源码语义宽度与位置 | 实际导出端口 | 消费者需要 | 处置 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|
| 请求 payload 5 字段 | `WriteToSbufferReqEntry`，`NewStoreQueue.scala:178-187`；`ToSbufferConnect` `:758-768` | 两路输入与两路输出均导出 48/50/128/16/1 位 | Sbuffer 写请求需要这 5 字段 | 本层逐位保存与比较 | 独立合同确认字段定义 | 本 DUT；字段生成归上游 | 无导出缺口，字段正确性仍为 inferred |
| `bits_deqPtrMove`（lane0） | `WriteToSbufferReqEntry.deqPtrMove`，`NewStoreQueue.scala:186` | 仅 `io_fromDeqModule_0_bits_deqPtrMove` 与 `io_deqPtrMove_0/1` | SQ dequeue credit 计数（`NewStoreQueue.scala:1327-1341`） | 本层保存并按真实 fire 门控输出 | 独立合同确认 credit 门控规则 | 本 DUT；credit 生成归 DeqModule/CBO | 输入 1 credit 固定 true 为推断，需合同确认 |
| `full`/`freeCount` | `NewStoreQueue.scala:755-756,854` | 未导出 | 当前 DeqModule 只消费 `dataQueue.io.empty`（`:1003,1237,1401`）；`freeCount` 仅出现在注释（`:1251-1252`） | 保留源码需求，登记观察缺口 | 取得上层消费者合同或导出新 top 后补测 | DeqModule 组合层 | 不能以端口缺失宣称该功能已验证或不适用 |
| `prefetch`/`vecValid` | `WriteToSbufferReqEntry` `NewStoreQueue.scala:180-181`；`ToSbufferConnect` `:765-766`；DeqModule 赋值 `:1296-1297` | 未导出 | Sbuffer 接口合同未随工作区提供 | 保留源码透传需求，登记观察缺口 | 提供 Sbuffer 接口合同或导出含该字段的新 top | 上层 Sbuffer/DeqModule 或设计 owner | 本 DUT 不能证明 prefetch/vecValid 传递 |
| 无效输出 lane payload | `entries` 无复位，`NewStoreQueue.scala:773`；`EnterSbufferQueue.sv#L130-L163` | 两路 payload 始终导出 | 合法消费者只消费 valid lane | 只比较 valid lane payload，无效 lane 不比较 | 取得设计 owner 对未初始化 lane 的约定 | 设计 owner | 无效 lane 正确性保持 open |

### 上下游责任边界

- 上游 `DeqModule`：提供 `io_fromDeqModule_0/1`，其 valid 按顺序前缀发出；`NewStoreQueue.scala:1255-1283` 给出 `toSbufferValid` 的前缀与 cross16B 双路条件；`:1312-1314` 将 `writeSbufferWire` 与 `dataQueue.io.fromDeqModule` 直连。`deqPtrMove` 由 DeqModule 在 `NewStoreQueue.scala:1298-1305` 生成（lane0 为 `!headCross16B && !headIsCboZero`，lane1 固定 true）。本 DUT 不重新实现 ROB 退休、地址旋转、跨页拆分、CBO FSM 或 Sbuffer 内部合并。
- 下游 `Sbuffer`：接收 `io_toSbuffer_req_0/1`，其 ready 按前缀使用（工作区 `NewStoreQueue.scala:1472` 有 `writeToSbuffer.req(i).fire -> req(i-1).fire` 的源码断言；设计资料另引 `sbuffer/Sbuffer.scala:380-381`，但 Sbuffer 源码未随工作区提供，保持 open）。本 DUT 不证明 Sbuffer 内部接收、合并和写回时序。
- 复位：`reset` 是唯一取消在途请求的条件；本 DUT 的复位行为在 R-RESET-STATE/R-RESET-EDGE 中描述，上游分配和下游 Sbuffer 的复位由各自层承接。

可观察性以公开端口为准：输出 valid、payload、`io_deqPtrMove_*`、`io_empty` 和输入 ready 均可从端口观察。内部 `allocated_*`、`entries_*`、`enqPtrVec_*`、`deqPtrVec_*` 只能作为 RTL 结构阅读，不得作为独立 expected 来源；独立参考应按已接受请求的 UID、payload 和 credit 顺序建模。无效输出 lane 的 payload 不比较，因为数据 entry 无复位初始化。

## 行为族与责任边界

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| G-RESET | 设计文档第 3 节与 RTL 状态寄存器；本层负责复位清除排队状态与消费义务 | R-RESET-STATE、R-RESET-EDGE、R-RESET-DATA-OPEN | 复位有效沿与无效 payload 约定为 open；上游分配与下游 Sbuffer 复位行为由各自层承接 |
| G-ADMIT | 设计文档第 2、3 节与 RTL ready/写入口；本层负责合法前缀输入的容量判断与保存 | R-DOMAIN-LEGAL、R-ADMIT-READY、R-ADMIT-ACCEPT | Sbuffer ready 前缀约束的原始来源未随工作区提供，保持 open |
| G-ORDER | 设计文档第 2、3 节；本层负责接受顺序、输出 lane 语义、无组合直通与空标志 | R-ORDER-FIFO、R-ORDER-COMPACT、R-ORDER-NO-BYPASS、R-ORDER-EMPTY | 上游重排未接受后项的责任在 DeqModule |
| G-HOLD | 设计文档第 3 节；本层负责背压期间保持有效内容和延迟消费 | R-HOLD-BACKPRESSURE | Sbuffer 内部合并与接收时序不由本 DUT 证明 |
| G-REUSE | 设计文档第 3 节与 RTL ready/allocated 更新；本层负责同拍出队释放槽位供新输入使用 | R-REUSE-CAPACITY、R-REUSE-FULL-BLOCK | 满队列同拍出入的旧新 payload 隔离须逐拍比较 |
| G-CREDIT | 设计文档第 3 节与 RTL `entries_*_deqPtrMove`；本层只保存并输出真实 credit 脉冲 | R-CREDIT-PRESERVE、R-CREDIT-SPLIT、R-CREDIT-SAME-CYCLE | DeqModule 跨页拆分与 CBO.zero 生成 credit 的算法不由本 DUT 证明 |
| G-PAYLOAD | 设计文档第 1、4 节；本层负责 5 个字段完整保存与输出 lane 选择 | R-PAYLOAD-FIELDS | 无效 lane payload 不比较；上游字段生成规则不在本层 |
| G-IDLE | 设计文档第 2、4 节；本层负责无有效输入与空队列时无隐藏副作用 | R-IDLE-NOISE | 无 |
| G-CONCURRENT | 设计文档第 4 节；本层负责持续合法前缀流量下的守恒与公平消费 | R-CONCURRENT-CONSERVE、R-CONCURRENT-THROUGHPUT | 随机种子与每拍 UID 守恒须在真实运行中记录 |

```yaml
kind: design
dut: EnterSbufferQueue
behavior_groups:
  - id: G-RESET
    behavior: 复位清除在途写请求并恢复空队列状态，旧请求不产生消费脉冲
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3
    responsibility: 本层 EnterSbufferQueue 负责复位状态与消费义务清除；上游分配和下游 Sbuffer 复位由各自层负责
    requirements: [R-RESET-STATE, R-RESET-EDGE, R-RESET-DATA-OPEN]
  - id: G-ADMIT
    behavior: 按合法前缀输入与当前实际容量接受请求，未握手尝试不获得 UID
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-2
    responsibility: 本层 EnterSbufferQueue 负责 ready 容量判断与握手保存；未接受后项的重排由 DeqModule 承接
    requirements: [R-DOMAIN-LEGAL, R-ADMIT-READY, R-ADMIT-ACCEPT]
  - id: G-ORDER
    behavior: 已接受请求按 FIFO 顺序输出，旧请求压紧到 lane0，新请求不在同拍组合直通，empty 准确反映排队数
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3
    responsibility: 本层 EnterSbufferQueue 负责顺序、lane 选择、同拍可见性和 empty；Sbuffer 内部处理不由本层证明
    requirements: [R-ORDER-FIFO, R-ORDER-COMPACT, R-ORDER-NO-BYPASS, R-ORDER-EMPTY]
  - id: G-HOLD
    behavior: Sbuffer 背压期间保持有效输出与内容稳定且不提前报告消费
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3
    responsibility: 本层 EnterSbufferQueue 负责背压保持与延迟消费；Sbuffer 接收侧时序由下游负责
    requirements: [R-HOLD-BACKPRESSURE]
  - id: G-REUSE
    behavior: 同拍真实输出消费释放的槽位可立即为新输入提供容量且新旧身份隔离
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3
    responsibility: 本层 EnterSbufferQueue 负责同拍容量复用和槽位更新；上游输入重排由 DeqModule 负责
    requirements: [R-REUSE-CAPACITY, R-REUSE-FULL-BLOCK]
  - id: G-CREDIT
    behavior: 每个接受请求保存真实 credit，仅在真实输出消费且 credit 为真时产生对应 io_deqPtrMove 脉冲
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3
    responsibility: 本层 EnterSbufferQueue 负责 credit 保存、lane 跟随与消费门控；credit 生成算法在 DeqModule 与 CBO 逻辑
    requirements: [R-CREDIT-PRESERVE, R-CREDIT-SPLIT, R-CREDIT-SAME-CYCLE]
  - id: G-PAYLOAD
    behavior: 地址、虚拟地址、128 位数据、16 位 mask 和 wline 在保存与输出中完整保留
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-1
    responsibility: 本层 EnterSbufferQueue 负责字段完整保存和输出选择；字段生成由上游负责
    requirements: [R-PAYLOAD-FIELDS]
  - id: G-IDLE
    behavior: 无有效输入或空队列时任意 payload 变化不产生占用、有效输出或消费脉冲
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-2
    responsibility: 本层 EnterSbufferQueue 负责禁用输入的副作用隔离和空态输出
    requirements: [R-IDLE-NOISE]
  - id: G-CONCURRENT
    behavior: 持续合法前缀流量在公平消费下不乱序、不丢失、不重复且可真实排空
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-4
    responsibility: 本层 EnterSbufferQueue 负责并发流量守恒；上游随机生产者与下游公平消费者由测试环境建模
    requirements: [R-CONCURRENT-CONSERVE, R-CONCURRENT-THROUGHPUT]
requirements:
  - id: R-RESET-STATE
    statement: 复位有效时清除 allocated 与读写指针；io_empty 为 1、两路输出 valid 为 0、两路输入 ready 为 1，已排队旧请求不产生 io_deqPtrMove 消费脉冲
    precondition: reset 断言；允许队列非空时断言
    observation: 复位期间与释放后首拍的 io_empty、io_toSbuffer_req_0_valid、io_toSbuffer_req_1_valid、io_fromDeqModule_0_ready、io_fromDeqModule_1_ready、io_deqPtrMove_0、io_deqPtrMove_1
    timing: 复位生效沿清除状态；释放后以新 UID 重新接受、输出并真实消费
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3
    basis: inferred
    next_action: 提供设计 owner 确认的复位接口合同，确认复位有效沿、持续拍数及在途请求的取消记账
  - id: R-RESET-EDGE
    statement: RTL 使用异步高有效 reset；复位是否必须异步、持续拍数及释放相位尚未由独立合同确认
    precondition: 在空闲或存在在途请求时施加复位
    observation: reset 断言与释放沿前后的 io_empty、ready、valid 和 deqPtrMove
    timing: 待独立合同确认复位生效沿与最小持续拍数
    source: EnterSbufferQueue/EnterSbufferQueue.sv#L170-L201
    basis: open
    next_action: 向设计 owner 确认 reset 的同步或异步语义、最小保持拍数和释放后可用拍
  - id: R-RESET-DATA-OPEN
    statement: 数据 entry 没有复位初始化；复位后未分配槽位的输出 payload 是否要求确定值尚未确认，本计划只比较 valid lane payload
    precondition: 复位后或存在无效输出 lane
    observation: 无效输出 lane 的 payload 不作为比较依据，仅记录 open 范围
    timing: 复位后任意无效 lane
    source: EnterSbufferQueue/EnterSbufferQueue.sv#L130-L163
    basis: open
    next_action: 向设计 owner 确认无效 lane payload 是否允许未初始化；确认前不比较无效 lane 且不据此宣称正确性
  - id: R-DOMAIN-LEGAL
    statement: 合法输入域为前缀 valid 与前缀 ready：输入侧 io_fromDeqModule_1_valid 为真时 io_fromDeqModule_0_valid 必须为真；输出侧作为输入合同的 io_toSbuffer_req_1_ready 为真时 io_toSbuffer_req_0_ready 必须为真；非法前缀和越宽 payload 由适配层静态拒绝
    precondition: 所有动态场景的输入生成
    observation: 适配层静态输入域检查、非法前缀拒绝自检，以及真实输出侧 ready 前缀约束记录
    timing: 每拍输入与输出握手
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-2
    basis: open
    next_action: 提供 Sbuffer.scala 或 Sbuffer 接口合同以确认 ready 前缀约束并确认 DeqModule 合法前缀定义
  - id: R-ADMIT-READY
    statement: 入队 ready 基于旧排队数 n 与本拍实际输出 fire 数 d 计算容量 2-n+d；ready0 表示至少 1 个可用槽，ready1 表示至少 2 个可用槽且受 ready0 门控，不以输入 valid 假设出队
    precondition: 任意合法旧状态与任意合法输出 ready 组合
    observation: io_fromDeqModule_0_ready、io_fromDeqModule_1_ready 与独立模型按旧长度和实际输出 fire 计算的容量
    timing: 组合 ready 在本拍输入握手前有效，可用同拍实际输出 fire 释放的槽
    source: EnterSbufferQueue/EnterSbufferQueue.sv#L109-L125
    basis: inferred
    next_action: 取得独立接口合同确认 ready 容量公式与组合时序
  - id: R-ADMIT-ACCEPT
    statement: 在上升沿以 valid 与 ready 同时为真记为接受并保存请求；未握手尝试不分配 UID、不写入、不产生 credit；仅 1 个容量时只接受 lane0，未接受后项须由上游重排到 lane0
    precondition: 合法前缀输入与合法 ready
    observation: 输入握手事件、后续输出 payload 身份与独立接受队列
    timing: 仅在上升沿接受；未接受项下一拍由上游重新呈现
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-2
    basis: inferred
    next_action: 取得上游 DeqModule 接口合同确认前缀重排与接受身份规则
  - id: R-ORDER-FIFO
    statement: 已接受请求按接受顺序输出；输出 0 为队头，输出 1 为第二个；只有 1 项时输出 1 valid 为 0；每个 UID 恰好消费一次且不重复不丢失
    precondition: 合法入队与合法消费序列
    observation: io_toSbuffer_req_0/1_valid、payload 与输出握手沿
    timing: 状态在上升沿更新，输出顺序跨拍保持
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3
    basis: inferred
    next_action: 取得独立 FIFO 合同确认输出 lane 与顺序定义
  - id: R-ORDER-COMPACT
    statement: 输出接口为 Decoupled 语义；旧 lane0 已消费而旧 lane1 未消费时，剩余请求下一拍移动到 lane0，不要求继续固定在 lane1
    precondition: 旧队列有 2 项且仅输出 0 真实消费
    observation: 下一拍 io_toSbuffer_req_0_valid 与 payload 是否对应旧第二项，io_toSbuffer_req_1_valid 是否为 0
    timing: 上升沿后下一拍完成压紧
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-2
    basis: inferred
    next_action: 取得独立接口合同确认 Decoupled 压紧语义
  - id: R-ORDER-NO-BYPASS
    statement: 新接受请求不在同拍组合直通输出；满队列同拍出入时输出仍为旧 payload，新 payload 仅在边沿后可见
    precondition: 空队列接受新项或满队列同拍出队并接受新项
    observation: 接受拍输出 valid 与 payload，以及边沿后下一拍输出 payload
    timing: 组合输出只反映旧状态；新项在上升沿后可见
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3
    basis: inferred
    next_action: 取得独立时序合同确认无组合直通与同拍隔离
  - id: R-ORDER-EMPTY
    statement: io_empty 当且仅当排队请求数为 0 时为真；满队列消费并等量补充后不产生伪空拍，最后一次真实输出消费后才为空
    precondition: 任意合法流量包括满队列同拍出入与最后一项消费
    observation: io_empty 与独立模型排队数
    timing: 上升沿后按更新后的排队数反映
    source: EnterSbufferQueue/EnterSbufferQueue.sv#L295-L296
    basis: inferred
    next_action: 取得独立合同确认 empty 的定义和时序
  - id: R-HOLD-BACKPRESSURE
    statement: 输出 valid 为真且 ready 为假时保持 valid 与 payload 稳定，不丢失请求，不产生 io_deqPtrMove 脉冲，之后真实消费时恰好返回一次
    precondition: 存在至少 1 项且下游施加单拍或多拍背压
    observation: 背压各拍输出 valid、payload、io_deqPtrMove 与后续真实消费
    timing: 背压期间逐拍保持，恢复 ready 后的握手沿消费
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3
    basis: inferred
    next_action: 取得 Sbuffer 接口合同确认背压保持与消费时序
  - id: R-REUSE-CAPACITY
    statement: 同拍真实输出 fire 释放的槽位立即计入输入容量，支持 one_to_one、two_to_two、one_to_two、two_to_one 复用；旧消费与新分配使用独立 UID，新 payload 不在旧输出拍出现
    precondition: 旧队列长度 1 或 2 且同拍有 1 或 2 路输出 fire
    observation: 同拍 ready、输入接受事件、旧输出 payload 与边沿后新队列内容
    timing: 同拍 ready 组合使用输出 fire；新项在上升沿写入
    source: EnterSbufferQueue/EnterSbufferQueue.sv#L109-L123
    basis: inferred
    next_action: 取得独立接口合同确认同拍容量复用语义
  - id: R-REUSE-FULL-BLOCK
    statement: 满队列无输出 fire 时两路 ready 为 0 且不接受；满队列仅 1 路输出 fire 时最多接受 1 路；满队列两路输出 fire 时最多接受 2 路
    precondition: 旧队列满 2 项，输出 fire 数为 0、1 或 2
    observation: 对应拍 ready0、ready1 与接受事件
    timing: 组合 ready 在本拍决定，不依赖输入 valid
    source: EnterSbufferQueue/EnterSbufferQueue.sv#L117-L123
    basis: inferred
    next_action: 取得独立接口合同确认满队列阻塞与同拍释放规则
  - id: R-CREDIT-PRESERVE
    statement: 每个接受请求保存 credit；输入 0 的 credit 来自 bits_deqPtrMove，输入 1 的 credit 固定为 true；io_deqPtrMove_i 仅在对应输出真实 fire 且该请求 credit 为真时为 1，无 valid、背压或 credit 为假时必须为 0；credit 随请求压紧与槽位复用
    precondition: 合法接受与消费序列，包含 credit 为假和真的请求
    observation: 输入接受时的 credit 标记、输出有效拍、输出 fire 与 io_deqPtrMove_0/1
    timing: 输出脉冲与本拍输出 fire 组合对齐，credit 在上升沿随请求保存
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3
    basis: inferred
    next_action: 取得独立接口合同确认 credit 保存和输出脉冲门控规则
  - id: R-CREDIT-SPLIT
    statement: 输入 0 credit 为假是合法情形；跨 16B store 或 CBO.zero 的第一半写请求不贡献 SQ dequeue，第二半输入 1 credit 固定为真；两半可分拍消费但总 credit 精确为 1，credit 为假的消费不产生脉冲
    precondition: 接受 lane0 credit=false 与可选 lane1 credit=true 的请求
    observation: 两半分别输出消费时的 io_deqPtrMove_0/1 与总脉冲数
    timing: 每半按自身真实输出 fire 拍产生或不产生脉冲
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3
    basis: inferred
    next_action: 取得 DeqModule 与 CBO 接口合同确认半写请求 credit 分配
  - id: R-CREDIT-SAME-CYCLE
    statement: 同拍消费旧请求并使用其释放槽位接受新请求时，旧输出脉冲使用旧请求保存的 credit，新请求的 credit 仅在上升沿后生效
    precondition: 同拍输出 fire 与接受复用同一物理槽位且新旧 credit 不同
    observation: 该拍 io_deqPtrMove 脉冲与下一拍新请求输出消费时的脉冲
    timing: 组合输出使用旧状态；新 credit 上升沿后生效
    source: EnterSbufferQueue/EnterSbufferQueue.sv#L145-L162
    basis: inferred
    next_action: 取得独立时序合同确认同拍新旧 credit 隔离
  - id: R-PAYLOAD-FIELDS
    statement: addr48、vaddr50、data128、mask16、wline1 在入队、存储、输出 lane 选择和槽位回绕中逐位保留，不得重新生成；不同输入 lane 与不同物理槽均保持正确
    precondition: 接受包含可区分位模式和 walking one/zero 的请求
    observation: 每次输出握手拍的 payload 与独立保存的输入字段逐位比较
    timing: 从接受后的可见拍开始到真实消费拍
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-1
    basis: inferred
    next_action: 取得独立字段位宽合同确认所有 payload 位均属于本层责任
  - id: R-IDLE-NOISE
    statement: 两路输入 valid 为 0 时 payload 任意变化不写入、不改变占用、不产生 credit；空队列时两路 ready 为 1、输出 valid 为 0、deqPtrMove 为 0
    precondition: 空队列或禁用输入且 payload 随机翻转
    observation: io_fromDeqModule_*_ready、io_toSbuffer_req_*_valid、io_deqPtrMove_*、io_empty
    timing: 禁用拍与后续拍均无隐藏副作用
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-2
    basis: inferred
    next_action: 取得独立接口合同确认无 valid 时 payload 不参与行为
  - id: R-CONCURRENT-CONSERVE
    statement: 持续合法前缀流量在公平消费下不乱序、不丢失、不重复；记录种子并逐拍核对已接受 UID 等于已消费 UID 加仍存活 UID，最终真实排空且 empty 为真
    precondition: 带种子的合法前缀随机输入与公平合法消费
    observation: 每拍接受与输出事件、UID 账本、最终 empty 和输出 valid
    timing: 整个随机窗口及排空窗口
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-4
    basis: inferred
    next_action: 取得独立随机场景合同确认合法流量分布与公平消费定义
  - id: R-CONCURRENT-THROUGHPUT
    statement: 下游持续 ready 且上游保持合法前缀流量时能够连续接受和消费，不出现无依据的停顿；每拍接受数、消费数与剩余数守恒
    precondition: 持续 ready 与连续合法前缀输入
    observation: 逐拍 ready、valid、fire 与独立模型计数
    timing: 连续多拍窗口
    source: EnterSbufferQueue/design__enter-sbuffer-queue.md#section-4
    basis: inferred
    next_action: 取得独立性能或吞吐合同确认持续流量的期望
checkpoints:
  - id: C-RESET
    requirement: R-RESET-STATE
    stimulus: 空闲复位及存在 1 或 2 项在途请求时施加复位，释放后接受新 UID
    observation: 复位期间与释放后首拍及新请求消费拍的 io_empty、valid、ready、io_deqPtrMove
    comparison: 核对复位后输出为空、旧 UID 不输出且不记消费，新 UID 与独立账本逐项比较
    completion: 复位释放后观察至少一个新 UID 的接受、输出握手与消费脉冲，核对独立账本无旧 UID 残留且 empty=1；复位中止旧 UID 单独记账
  - id: C-RESET-EDGE
    requirement: R-RESET-EDGE
    stimulus: 确认合同后按约定相位断言与释放复位
    observation: 复位断言和释放沿前后的状态端口
    comparison: 以确认的复位合同核对生效沿和保持拍数，未确认前不计完成
    completion: 独立合同确认后按约定相位执行并核对生效沿与保持拍数；合同未确认前保持 open，不计入通过
  - id: C-RESET-DATA
    requirement: R-RESET-DATA-OPEN
    stimulus: 复位后检查未分配槽位的输出
    observation: 无效 lane payload 记录为不比较项
    comparison: 仅对 valid lane 比较 payload，无效 lane 保持 open 并记录残余
    completion: 仅对 valid lane 完成 payload 比较并记录无效 lane 未比较范围；未取得设计 owner 对无效 lane 的约定前保持 open 残余
  - id: C-DOMAIN-STATIC
    requirement: R-DOMAIN-LEGAL
    stimulus: 适配层生成合法前缀输入和合法前缀 ready，并准备非法前缀静态拒绝自检
    observation: 静态输入域记录与非法前缀拒绝结果
    comparison: 核对非法 valid 或 ready 前缀被适配层拒绝，不把非法探针计入 DUT 动态反例
    completion: 静态自检确认合法域生成并拒绝非法前缀样本，DUT 动态运行仅使用合法输入；ready 前缀合同未确认前记录 open
  - id: C-ADMIT
    requirement: R-ADMIT-READY
    stimulus: 在 0、1、2 项占用和不同输出 ready 组合下驱动合法输入，包含同拍输出 fire
    observation: 每拍 ready0、ready1 与独立模型容量 2-n+d
    comparison: 逐拍比较 ready 与容量预测并核对未握手尝试不计入接受账本
    completion: 覆盖 0/1/2 项占用与各 ready 组合的逐拍 ready 比较，并确认未握手项未进入接受账本
  - id: C-ADMIT-ACCEPT
    requirement: R-ADMIT-ACCEPT
    stimulus: 单路、双路、部分接受和仅 lane0 接受场景，随后由上游重排未接受项
    observation: 输入握手沿、接受 UID 顺序和后续输出 payload
    comparison: 与独立接受队列逐 UID 比较，核对未握手项不产生输出或 credit
    completion: 每个已握手 UID 在后续输出真实消费一次，未握手尝试无输出、无 credit，最终队列排空
  - id: C-ORDER
    requirement: R-ORDER-FIFO
    stimulus: 连续接受多个不同 UID 请求并在合法时机消费
    observation: 每次输出握手拍的 lane0、lane1 payload 与 valid
    comparison: 与独立 FIFO 按 UID 和顺序逐项比较，核对无重复无丢失
    completion: 所有已接受 UID 均按序真实消费且恰好一次，最终 empty=1 且无多余输出
  - id: C-COMPACT
    requirement: R-ORDER-COMPACT
    stimulus: 队列含 2 项时仅消费 lane0，保持 lane1 背压后恢复
    observation: 消费后下一拍 lane0、lane1 的 valid 与 payload
    comparison: 核对旧第二项移动到 lane0 且 lane1 为空，随后消费该 UID 恰好一次
    completion: 观察压紧后旧第二项从 lane0 消费恰好一次，lane1 无残留
  - id: C-NO-BYPASS
    requirement: R-ORDER-NO-BYPASS
    stimulus: 空队列接受新项及满队列同拍出队并接受新项
    observation: 接受拍的输出 valid 与 payload，以及上升沿后下一拍输出
    comparison: 核对接受拍不出现新 payload，边沿后新 payload 才可见
    completion: 核对新项在边沿后才可见且后续真实消费，最终账本结清
  - id: C-EMPTY
    requirement: R-ORDER-EMPTY
    stimulus: 从空队列入队、满队列同拍等量出入、逐步排空到最后一项
    observation: io_empty 与独立模型排队数逐拍对比
    comparison: 核对仅排队数为 0 时 empty 为真，满队列等量补充不产生伪空拍
    completion: 全程 empty 与独立排队数逐拍一致，排空后 empty=1 且无额外输出
  - id: C-HOLD
    requirement: R-HOLD-BACKPRESSURE
    stimulus: 对队头、双项和尾项施加多拍输出背压后恢复消费
    observation: 背压各拍 valid、payload、io_deqPtrMove 与恢复后消费拍
    comparison: 核对背压期间内容稳定、无消费脉冲、恢复后逐字段比较并结清 UID
    completion: 背压期间无消费且内容稳定，恢复后各 UID 各消费一次并真实排空
  - id: C-REUSE
    requirement: R-REUSE-CAPACITY
    stimulus: 覆盖 one_to_one、two_to_two、one_to_two、two_to_one 同拍出入组合
    observation: 同拍 ready、接受事件、旧输出 payload 与下一拍队列
    comparison: 用独立新旧 UID 账本核对容量、顺序和 payload 隔离
    completion: 每种同拍组合的新旧 UID 都在各自时序真实消费一次，账本守恒且最终排空
  - id: C-REUSE-FULL
    requirement: R-REUSE-FULL-BLOCK
    stimulus: 满队列下输出 fire 数为 0、1、2 的三组场景
    observation: 对应拍 ready0、ready1 与接受数
    comparison: 核对 ready 与允许接受数与独立容量模型一致
    completion: 三组 fire 数场景均核对 ready 与接受上限，并用后续消费结清所有新 UID
  - id: C-CREDIT
    requirement: R-CREDIT-PRESERVE
    stimulus: 接受 credit 为真和假的普通请求，经过背压、压紧和槽位复用后消费
    observation: 每拍输出 fire 与 io_deqPtrMove_0、io_deqPtrMove_1
    comparison: 用独立请求 credit 账本核对仅在真实 fire 且 credit 为真时脉冲为 1
    completion: 所有请求真实输出后总消费脉冲等于独立 credit 为真的请求数，背压/无效/credit=false 拍均无脉冲
  - id: C-CREDIT-SPLIT
    requirement: R-CREDIT-SPLIT
    stimulus: 覆盖 split_pair、split_separate 和 zero_credit 场景
    observation: 两半分别消费时的两个 io_deqPtrMove 输出与总脉冲数
    comparison: 核对两半总 credit 精确为 1 或 0，credit 为假的消费无脉冲
    completion: 两半各自真实消费后总脉冲等独立 credit 总和（split=1，zero_credit=0），不提前不遗漏
  - id: C-CREDIT-SAME-CYCLE
    requirement: R-CREDIT-SAME-CYCLE
    stimulus: 同拍消费旧请求并复用槽位接受不同 credit 的新请求
    observation: 旧消费拍与下一拍新请求消费的 io_deqPtrMove
    comparison: 核对旧拍使用旧 credit 且新 credit 仅在边沿后生效
    completion: 旧消费拍与下一拍新请求消费的脉冲分别与新旧 credit 匹配，账本结清
  - id: C-PAYLOAD
    requirement: R-PAYLOAD-FIELDS
    stimulus: 使用 walking one/zero 与不同 lane、不同物理槽回绕的可区分 payload
    observation: 每个真实输出握手拍的 5 个 payload 字段
    comparison: 与独立保存的输入字段逐位比较，核对无字段丢失、错 lane 或重新生成
    completion: 每个有效输出握手拍 5 字段逐位比较通过，所有接受 UID 真实消费并排空
  - id: C-IDLE
    requirement: R-IDLE-NOISE
    stimulus: 空队列或输入 valid 为 0 时持续随机翻转 payload
    observation: ready、输出 valid、io_deqPtrMove 与 io_empty
    comparison: 核对无占用变化、无有效输出、无消费脉冲且 empty 保持正确
    completion: 观察窗口内无占用变化、valid 与消费脉冲均为 0，随后合法事务仍能正常接受并消费
  - id: C-CONCURRENT
    requirement: R-CONCURRENT-CONSERVE
    stimulus: 带记录种子的持续合法前缀随机流量与公平消费，最后排空
    observation: 每拍接受与消费事件、UID 账本、最终 empty
    comparison: 逐拍核对 UID 守恒、顺序和最终排空，保留种子与失败节点
    completion: 记录种子与每拍 UID 守恒直至排空，所有接受 UID 恰好消费一次且最终 empty=1
  - id: C-THROUGHPUT
    requirement: R-CONCURRENT-THROUGHPUT
    stimulus: 下游持续 ready 时驱动连续合法前缀流量
    observation: 逐拍 ready、valid、fire 与独立计数
    comparison: 核对连续接受与消费守恒且无无依据停顿
    completion: 连续窗口内核对每拍接受/消费/剩余守恒且无无依据停顿，窗口后所有在途 UID 排空
```

## 主要风险

1. 合法输入域风险：DeqModule 的 valid 前缀与 Sbuffer 的 ready 前缀若在测试中被随机独立驱动，会把非法输入当作功能反例；需要适配层静态拒绝并记录域边界。Sbuffer 原始源码未随工作区提供，ready 前缀仍为 open。
2. 观察精度风险：只有输入 0 有 `deqPtrMove` 引脚，输入 1 的 credit 固定为 true；无效输出 lane 的 payload 来自未复位数据 entry。不能绑定不存在引脚，也不能比较无效 lane payload。
3. 同拍时序风险：ready 依赖同拍实际输出 fire 释放槽位；新请求不组合直通；满队列同拍出入必须保持旧输出 payload 与新 credit 隔离。
4. 身份与记账风险：两项队列存在 lane 压紧、槽位复用与指针回绕，必须用独立 UID 账本核对接受、输出、消费与复位中止，不能读取内部指针作为 oracle。
5. 消费语义风险：`io_deqPtrMove` 是 SQ dequeue 消费脉冲而不是每次写请求消费都必然产生；lane0 credit 为假、lane1 credit 固定为真以及半写请求分拍消费必须独立建模。
6. 复位风险：数据 entry 无复位；异步 reset 生效沿和释放后首拍行为缺少独立合同，保持 open。
7. 范围风险：full/freeCount、prefetch、vecValid 未导出；本 DUT 验收不能替代 DeqModule、PSQ、StoreQueue 或 LSQ 的验收。

## 覆盖目标与退出约定

覆盖目标分为功能覆盖与原生覆盖。功能覆盖要求 G-RESET、G-ADMIT、G-ORDER、G-HOLD、G-REUSE、G-CREDIT、G-PAYLOAD、G-IDLE、G-CONCURRENT 中所有 active 场景都在真实原生 DUT 上执行并完成独立比较与结束义务；尚未执行的场景不得标 PASS。原生覆盖以当前签名运行的 `EnterSbufferQueue.sv` 行覆盖为基线，目标覆盖全部可执行行；任何零命中行必须逐条审阅，区分缺场景、缺观察、依据不适用或真实缺口，不得通过删 bin、降低目标或扩大排除取得绿色结果；branch 和 toggle 零点按 `guide_doc/ut_coverage.md` 逐项处置，不默认要求全部 100%。

退出约定按用户指令“Report verified outcomes and limitations”执行：本任务允许以报告形式交付已验证结果与局限，不要求以硬件全部通过作为交付前提；但必须如实区分已确认范围、未验证范围、inferred/open 项和残余，不得把规划或未运行场景写成已验证。所有已接受请求必须在正常场景中真实排空；复位中止的旧 UID 独立记账。发现真实设计失败时保留 FAIL 并归因，不通过放宽断言、占位断言或改标 PASS 消除。若最终存在未关闭的 open 项、未执行场景或覆盖缺口，报告必须逐项列出原因、影响、承接方与下一动作，不能宣称整个 EnterSbufferQueue 已通过。当前阶段只完成输入盘点与范围约定，不声称任何行为已经验证。

## 规格复核记录

本阶段无原始独立物理文档（document_mode=derive，input_inventory.documents 为空），按 guide_doc/ut_stages.md 不生成逐行映射，仍对来源、行为分组、要求与检查点做语义复核。

- 复核范围：EnterSbufferQueue/design__enter-sbuffer-queue.md 第 1–4 节与 EnterSbufferQueue/EnterSbufferQueue.sv 状态/ready/输出赋值；9 个 behavior_groups、20 条 requirements 与 20 个 checkpoints 的一致性。
- 核对结论：来源中的前缀 valid/ready 合法域、Decoupled 压紧、ready 容量 2-n+d、无组合直通、empty 定义、credit 保存与门控、复位清除状态与数据无初始化，均分别落入 G-RESET/G-ADMIT/G-ORDER/G-HOLD/G-REUSE/G-CREDIT/G-PAYLOAD/G-IDLE/G-CONCURRENT 及其 requirements 和 checkpoints；每条要求均有唯一检查点与 completion 义务。
- 实际修正：3.3 阶段为 20 个 checkpoints 补齐 completion 完成义务；本条记录复核结论，无其他引用需修正。
- 待确认项：R-RESET-EDGE、R-RESET-DATA-OPEN、R-DOMAIN-LEGAL 保持 open；full/freeCount、prefetch/vecValid 观察缺口保留在可观察性表，尚未关闭，不计入已验证范围。
