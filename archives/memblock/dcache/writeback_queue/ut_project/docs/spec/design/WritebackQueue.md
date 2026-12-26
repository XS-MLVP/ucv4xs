
# WritebackQueue 设计规格

## 1. 范围、实例与参数

本 DUT 是 XiangShan DCache 的写回队列顶层 `WritebackQueue`。输入为上游产生的写回请求
`io_req`，输出为两条对称的 C 通道 release/probe-ack 请求（`io_mem_release_0/1`）以及对
D 通道 ReleaseAck 的匹配（`io_mem_grant_0/1`），并向 miss 请求路径提供 4 路冲突阻塞
（`io_miss_req_conflict_check_0..3` / `io_block_miss_req_0..3`）。

本次实际输入为 `WritebackQueue/` 下的生成 RTL（CIRCT firtool-1.162.0-param）与 Chisel
源码：`WritebackQueue.sv`、`WritebackEntry.sv`、`WritebackEntry_15.sv`、
`WritebackQueue.scala`、`filelist.f`、`DCacheWrapper.scala`，以及文档
`design__README.md`、`design__functional-points-writeback-queue.md`、
`verification__README.md`、`verification__writeback-probe-20261024.md`。输入指纹见
`ut_project/results/input_inventory.json`。`filelist.f` 只包含
`WritebackEntry.sv`、`WritebackEntry_15.sv`、`WritebackQueue.sv` 三项，与生成
实例层次一致。`DCacheWrapper.scala` 在本次输入中，用于核对上游生产者和下游消费者接线，
不单独作为 confirmed 设计来源。

当前生成配置（从端口位宽、实例数量、端口清单与 Scala 常量实际核对；仅由 RTL/Chisel 观察，不当作
独立要求的确认）：

| 项目 | 值 | 依据 |
|---|---|---|
| release 条目数 | 18（index 0..14 为 `WritebackEntry`，id 0x11..0x1F；index 15..17 为 6-bit `io_id` 的 `WritebackEntry_15`，id 0x20..0x22；总范围 0x11..0x22，即 17..34） | `WritebackQueue.sv` 实例与 `.io_id` 常数 |
| C/D 通道数 | 2；通道由 `addr[6]` 选择 | `demuxedEntryReleases_*_[01]`、`io_mem_release_0/1`、`io_mem_grant_0/1` |
| 缓存行与 beat | 64B = 512-bit `data`；C 数据 beat 256-bit，`refillCycles=2`（`remain` 为 2-bit） | 端口位宽、`remain`/`remain_clr` |
| `io_req_bits_addr` | 48-bit，完整 48 位参与请求阻塞、miss 阻塞和 C address 输出 | 端口声明与生成 assign |
| `param` / `source` / `size` | 3-bit / 6-bit / 3-bit；`size` 在有效响应时为 6（lgSize=log2(64)），idle 时为 0 | 输出 assign 与 `WritebackQueue.scala` |
| miss 冲突检查端口 | 4 路（`MissReqPortCount=4`），Valid+b 48-bit，无 ready | `io_miss_req_conflict_check_0..3` |
| perf 输出 | 5 路 6-bit，只有 bit0 被驱动，高 5 位恒 0 | `io_perf_0..4_value` assign |
| 重复 ready 端口 | 生成顶层没有 `io_req_ready_dup`；对应 Chisel `Vec(nDupWbReady, Output(Bool()))` 在本配置推测为空 Vec（nDupWbReady=0） | `WritebackQueue.sv` 端口表、`WritebackQueue.scala`、`DCacheWrapper.scala`#L1712 |

Scala 中 `WritebackReq` 还声明了 `dirty`、`delay_release`、`miss_id` 字段，但本次生成的
`WritebackQueue.sv` 端口没有导出这些输入（顶层只输入 param/voluntary/hasData/corrupt/addr/data），
因此它们不属于本 DUT 本次可验证接口；不由 RTL 分支反推其行为。Chisel 顶层声明的
`req_ready_dup` 与 entry 的 `primary_ready_dup`/`state_dup_for_mp` 也未出现在本次生成顶层端口，
按空 Vec 配置处理；若后续生成版本导出它们，应新增要求并重新核对观察面。

本次文档模式为 `derive`，`UTProject(action="inspect")` 未返回独立设计文档
（`documents: {}`）。`design__README.md` 明确说明设计要求主要来自固定基线 RTL/Chisel
与既有验证合同、尚无设计 owner 逐条确认。因此下列 requirement 的 `basis` 全部为
`inferred` 或 `open`，没有 `confirmed`；每个条目的 `next_action` 记录独立确认所需资料。

### 1.1 时钟、复位与端口核对

| 端口 | 方向与位宽 | 字段来源/功能 | 握手与时序 | 上下游责任 |
|---|---|---|---|---|
| `clock` | input 1 | 所有时序寄存器的唯一上升沿时钟；无其他时钟或时钟使能端口 | `posedge clock` | 测试环境提供；本层时钟与复位不含握手 |
| `reset` | input 1 | 高有效异步复位：entry 与 per-channel arbiter 状态用 `always @(posedge clock or posedge reset)`；data/req 字段与 perf 寄存器不在异步复位分支 | 异步置位；释放未同步（无 synchronizer）；正常事务应在释放后送入 | 系统/父层控制；复位取消合同见 WQ-RESET-INFLIGHT |
| `io_req_valid` | input 1 | 上游写回请求有效 | 仅在上升沿 `valid && ready` 接受；valid=1 且 ready=0 时请求须保持稳定（DecoupledIO 合法输入） | MainPipe 通过 `wb.io.req <> mainPipe.io.wb` 驱动（DCacheWrapper.scala#L1717） |
| `io_req_ready` | output 1 | `alloc & ~block_conflict` 的组合输出：`alloc` 为任一 entry `state==s_invalid`，`block_conflict` 为任一占用 entry（state!=0）的 `req_addr === io_req_bits_addr`；不依赖 `io_req_valid`，但依赖 `io_req_bits_addr`（即使 valid=0） | 组合；接受沿为 `io_req_valid && io_req_ready` | 上游必须按 ready 保持请求；本层负责阻塞 |
| `io_req_bits_param` | input [2:0] | 原样存入 entry，作为 C opcode 的 param（任意 3-bit 合法值，不要求 0） | 接受沿采样 | 上游 MainPipe；本层透传 |
| `io_req_bits_voluntary` | input 1 | 决定 opcode bit1 与完成后是否等待 D ack | 接受沿采样 | 上游 |
| `io_req_bits_hasData` | input 1 | 决定 opcode bit0、1/2 beat 及 data 是否输出 | 接受沿采样 | 上游 |
| `io_req_bits_corrupt` | input 1 | 原样存入并透传到 C `corrupt` | 接受沿采样 | 上游 |
| `io_req_bits_addr` | input [47:0] | 原样保存为 `req_addr`/`paddr_dup_*`；`addr[6]` 选 C 通道；全 48 位用于请求阻塞与 miss 阻塞比较 | 接受沿采样；地址对齐要求无独立依据，RTL 保留全部位 | 上游提供完整物理地址 |
| `io_req_bits_data` | input [511:0] | 顶层在 `io_req_valid` 为高时寄存到 `req_data_data`；entry 在分配后的装载拍取 `req_data_data` 到 `data` | 需在 valid 保持期间稳定直到握手 | 上游；本层只用 hasData=1 时的低/高半 |
| `io_mem_release_{0,1}_valid` | output 1 | 各 entry `busy = (|remain) & s_data_override` 经通道 demux 和最低索引仲裁后输出 | `valid&&ready` 为 TL C 握手；valid 在背压下保持（除 OBS-WQ-C-STABLE 所述未锁定重仲裁情形待确认） | 下游 TileLink C 消费者（父层 buses(ch).c） |
| `io_mem_release_{0,1}_ready` | input 1 | 下游 C ready；只连接给 `addr[6]` 选中的通道对应 entry | 可任意拍背压，无超时/公平性独立合同 | 下游；本层不假设 ready 依赖 valid |
| `io_mem_release_{0,1}_bits_opcode` | output [2:0] | `{1'b1, req_voluntary, req_hasData}`：7=ReleaseData、5=ProbeAckData、6=Release、4=ProbeAck | 仅 valid 拍有语义；idle 时 mux 输出 0 | 下游 |
| `io_mem_release_{0,1}_bits_param` | output [2:0] | 原样 `req_param`（Release 的 shrinkPermissions / ProbeAck 的 reportPermissions，与 opcode 无关） | 仅 valid 拍有语义 | 下游 |
| `io_mem_release_{0,1}_bits_size` | output [2:0] | 任一 `muxState` 有效时为 `3'h6`，否则 `3'h0` | 仅 valid 拍有语义 | 下游 |
| `io_mem_release_{0,1}_bits_source` | output [5:0] | 条目 id 0x11..0x22；entry 0..14 为 5-bit `io_id` 零扩展为 `{1'h0, io_id}`，entry 15..17 为 6-bit `io_id` | 仅 valid 拍有语义 | 下游；D ReleaseAck 按该 source 关联 |
| `io_mem_release_{0,1}_bits_address` | output [47:0] | `req_voluntary ? paddr_dup_2 : paddr_dup_1`，两者均在 alloc 时装入同一 `io_req_bits_addr` | 仅 valid 拍有语义 | 下游 |
| `io_mem_release_{0,1}_bits_data` | output [255:0] | `req_hasData ? (remain_dup_0[0] ? data[255:0] : data[511:256]) : 0`：hasData=1 先低半后高半，hasData=0 恒 0 | 每拍一个 beat；2 拍顺序固定 | 下游 |
| `io_mem_release_{0,1}_bits_corrupt` | output 1 | 原样 `req_corrupt` | 仅 valid 拍有语义 | 下游 |
| `io_mem_grant_{0,1}_valid` | input 1 | D 通道 ReleaseAck 有效；父层只在 opcode==ReleaseAck 时置位（DCacheWrapper.scala#L1741-L1751） | 与 entry `mem_grant_ready` 形成 valid/ready 握手；未匹配 source 或 valid=0 时被忽略 | 下游 D 通道/父层 |
| `io_mem_grant_{0,1}_bits_source` | input [5:0] | 用于匹配条目 id（0x11..0x22）；生成顶层未导出 TLBundleD 的 opcode/param/size/data 等其余字段，本 DUT 只读 source 与 valid | 组合参与 ready 选择 | 下游/父层；其余 D 字段不由本 DUT 检查 |
| `io_mem_grant_{0,1}_ready` | output 1 | 仅当该通道 `valid=1` 且 `source` 匹配某占用 entry 时，选择该 entry 的 `mem_grant_ready`（entry `state==s_release_resp` 时为 1）；否则为 0。不是跨条目简单 OR | 组合；`ready=1 && valid=1` 时 entry 回到 `s_invalid` | 下游；父层据此驱动 D ready |
| `io_miss_req_conflict_check_{0..3}_valid` | input 1 each | 上游 miss 请求冲突检查有效；Valid 无 ready，不构成握手 | 组合进入 `io_block_miss_req` 计算 | MainPipe/LoadPipe/StorePipe 等（DCacheWrapper.scala#L1595-L1609） |
| `io_miss_req_conflict_check_{0..3}_bits` | input [47:0] each | 上游提供用于比较的物理地址；各字段宽度 48-bit | 组合比较；无寄存延迟 | 同上 |
| `io_block_miss_req_{0..3}` | output 1 each | `valid_i && OR_entries(block_addr_valid && block_addr_bits == bits_i)`；`block_addr_bits`=entry 保存的 `req_addr`（完整 48-bit） | 组合输出、无握手；4 路各自仅依赖自身 valid/bits 与共享条目状态 | 回送 MainPipe/LoadPipe/StorePipe/MissQueue 等消费者（DCacheWrapper.scala#L1595-L1609） |
| `io_perf_{0..4}_value` | output [5:0] each | 高 5 位恒 0；bit0 为两级寄存器输出的事件/阈值脉冲（详见 WQ-PERF） | 无握手、连续输出；相对事件有约 2 拍寄存延迟 | 辅助观察，非主功能判据 |

端口核对结论：生成顶层共 1 个时钟、1 个异步复位；`io_req` 与 `io_mem_release_*` 为
valid/ready 握手；`io_mem_grant_*` 只有 valid/source/ready 三个字段，只有 valid/ready 握手，
其余 D 字段既未导出也不被本 DUT 读取；`io_miss_req_conflict_check/io_block_miss_req` 为无 ready 的
Valid/组合应答；`io_perf_*` 无握手，不虚构 ready/valid 义务。

### 1.2 复位核对

`reset` 为高有效异步复位：`WritebackEntry.sv` 的 `always @(posedge clock or posedge reset)`
在 reset 置位时清零 `state`、`remain`、`remain_dup_0/1`、`s_data_override`（置 1）与
`r_counter`；`WritebackQueue.sv` 的异步复位分支清零两通道 `beatsLeft`、`beatsLeft_1`
与 `state_0..17`、`state_1_0..17`。entry 的 `data`、`paddr_dup_1/2`、`req_param`、
`req_voluntary`、`req_hasData`、`req_corrupt`、`req_addr`、`REG` 以及顶层的
`req_data_data`、`perfValidCount`、`io_perf_0..4_value_REG/_REG_1` 不在 reset 分支（只在
`posedge clock` 更新）：异步复位不保证清零这些字段，其中 perf 输出和 `req_data_data` 可能保留复位前
值；正常复位后首个新请求会在 alloc/装载拍重新写入所需的请求与 data 字段，但 perf 值不应作为
“复位后为 0”的判据。复位释放后全部 entry 处于 `s_invalid`、`remain=0`、`s_data_override=1`，
因此若输入地址不触发阻塞，`io_req_ready=1`、C `valid=0`、grant `ready=0`、`block_miss_req=0`。
复位为异步置位，释放沿未同步，也未见独立复位时序合同；在复位仍置位时组合 `io_req_ready` 由于
entry 状态被复位为 0 可能为 1，但 entry 状态机保持复位值，不应把复位期间的 ready 当作可接受事务。

## 2. 行为族与责任边界

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| 请求接受与地址冲突 | 本层 WritebackQueue；上游 MainPipe 通过 `wb.io.req <> mainPipe.io.wb` 产生请求 | WQ-REQ-ACCEPT, WQ-ADDR-CONFLICT | 请求冲突与 miss 阻塞的粒度未确认；地址对齐无独立依据 |
| C 响应编码与通道选择 | 本层 WritebackEntry 与顶层 demux/仲裁 | WQ-RESP-TYPE, WQ-CHANNEL | 下游 TileLink C 消费不在本 DUT 内证明；C payload 背压稳定性待独立协议确认 |
| 条目生命周期与多拍数据 | 本层 18 条目状态机与每通道最低索引仲裁器 | WQ-LIFECYCLE, WQ-MULTIBEAT, WQ-ARB | 无逐请求取消端口；仲裁优先级/未锁定重仲裁无独立规范 |
| miss 请求阻塞 | 本层向 4 路 miss 检查输出组合阻塞 | WQ-MISS-BLOCK | 文档 `addr[47:6]` 与 RTL 完整 48-bit 相等冲突；上游如何响应由上层承接 |
| 复位 | 本层异步复位清空 entry/arbiter 状态；data/req/perf 寄存器不在复位分支 | WQ-RESET-RECOVER, WQ-RESET-INFLIGHT | 在途取消语义、释放时序、perf 复位行为未确认 |
| 性能事件输出 | 本层 perf 两级寄存器输出 | WQ-PERF | 阈值/初值/复位语义未确认；仅辅助观察，非主功能判据 |

本层责任边界与合法输入域（按 `requirements-boundary` 方法，从 producer/consumer 与端口核对）：

- 上游 MainPipe 在 `io_req_valid=1` 时提供稳定 `{param, voluntary, hasData, corrupt, addr, data}`，
  以 `io_req_valid && io_req_ready` 在上升沿接受；`io_req_ready=0` 时请求必须保持稳定
  （`DecoupledIO` 合法输入；顶层在 `io_req_valid` 为高时每拍更新 `req_data_data`，
  若在等待期间改变 payload 会破坏 payload 快照）。`io_req_ready` 是由条目状态和当前
  `io_req_bits_addr` 组合产生的：任一 entry 空闲且无占用条目满足 `req_addr === addr` 时为 1；
  它不依赖 `io_req_valid`，在 valid=0 时也可能因地址匹配而变 0。
- 接受时按最低索引空闲 entry 分配（`io_primary_valid` 对 index 0..17 依次屏蔽更早的空闲 entry），
  并写入对应 `io_id`：index 0..14→5-bit 0x11..0x1F，index 15..17→6-bit 0x20..0x22；
  source 由条目索引决定，不是外部输入。`io_req_ready=1` 期间若 `io_req_valid=0` 不产生分配。
- 下游内存侧可对 C 通道长期 `ready=0` 背压，无独立超时/公平性约束；只连接给 `addr[6]` 选中
  通道的 ready 才能推进对应 entry 的 beat。C `valid=1` 时下游应能接受握手；若 ready=0，
  RTL 逐拍保持 entry 状态与 payload（但多条目未锁定期间的组合 winner 选择见 OBS-WQ-C-STABLE）。
- D 通道 `io_mem_grant_*_valid` 的 `source` 应与对应 C 响应的 source（条目 id 0x11..0x22）
  关联；父层 `DCacheWrapper` 只在 D opcode==ReleaseAck 时置位 `wb.io.mem_grant`（DCacheWrapper.scala#L1741-L1751），
  别的 D 消息不送到本 DUT。未被本层条目匹配的 grant（source 非 0x11..0x22 或 valid=0）不产生 ack，
  `io_mem_grant_*_ready` 保持 0；本 DUT 的 ready 组合依赖本通道 `valid` 与 `source`，不检查
  grant 与 C 发送通道是否一致（只按 source 匹配 entry），该通道关联义务需独立确认。
- miss 冲突检查输入为 `Valid(UInt(48))`（valid + 48-bit 地址，无 ready 握手）；
  父层把 MainPipe 的 `wbq_conflict_check`、各 LoadPipe 的 `wbq_conflict_check` 以及可选 StorePipe 的
  `miss_req.valid`/`miss_req.bits.addr` 接到 4 路输入（DCacheWrapper.scala#L1595-L1609），
  并把 `io_block_miss_req` 回送 MainPipe/LoadPipe/StorePipe/MissQueue。上游如何响应阻塞由上层承接；
  本层只组合给出阻塞电平，无握手、无寄存。
- 身份与单位：`source` 由条目索引分配（17..34）；地址 48-bit；数据 512-bit/行、256-bit/beat；
  `size=6` 表示 64B；`param` 是任意 3-bit 权限字段（不要求 0）；`hasData`/`voluntary`/`corrupt`
  均为 1-bit。地址对齐无独立依据：RTL 只用 `addr[6]` 选通道并保留全部 48 位，不推断 64B 对齐约束。
- 复位：`reset` 异步高有效（`always @(posedge clock or posedge reset)`）；正常事务只在释放后送入；
  释放沿未同步；复位期间组合 `io_req_ready` 可能因状态清零为 1，但状态机保持复位值，不能把
  复位期间的 ready 当作接受事务。非复位寄存器（data/req/paddr/perf）的残留值见 1.2 与 WQ-RESET-*。
- 禁止副作用：未接受请求不得占用条目或产生 C 响应；响应不得出现在非 `addr[6]` 选择的通道；
  不得重复、丢失或乱序 beat（hasData=1 低半后高半，hasData=0 仅 1 拍 data=0）；不得对未完成 C
  释放的条目提前 ack 或复用；不得阻塞无关地址的 miss 请求；probe/voluntary=0 完成后不得产生
  D ack 等待或遗漏条目释放。

### 2.1 观察点精度与未证明义务

按 `observation-precision` 的三向核对（规格语义、源码读写者、实际端口）整理如下；关闭项
与未证明项使用同一组观察 ID，后续验证场景引用这些限制，不以“端口只有这么多位”关闭。

| id | 字段/行为 | 内部语义宽度/来源 | 实际观察端口 | 消费者需要/本层义务 | 判断 | 关闭条件/承接 | 影响 |
|---|---|---|---|---|---|---|---|
| OBS-WQ-ADDR | 物理地址 | 48-bit，entry `req_addr`/`paddr_dup_*` 全宽；input `io_req_bits_addr[47:0]` | `io_req_ready` 阻塞比较、C `bits_address[47:0]`、`io_block_miss_req` 比较 | MainPipe/D/消费者需要全 48 位；本层输出全 48 位 | 已证明全宽可得（端口和消费者均为 48-bit，无裁剪） | 无需额外承接 | 可用于完整地址比较；不证明比较粒度（粒度见 OBS-WQ-GRANULARITY） |
| OBS-WQ-DATA | 行数据 | 512-bit `data` 寄存器；entry 由 `req_data_data` 装入 | C `bits_data[255:0]`，每条响应最多 2 拍 | TileLink C 256-bit beat 组成 64B 行；两拍先后可见 | 已证明全宽跨两拍可得（低半先、高半后） | 必须在两拍内完整比较；不能只看第一拍 | 单拍只观察一半；背压/多条目测试需按 source 合并两拍 |
| OBS-WQ-GRANT | D 通道字段 | TLBundleD 含 opcode/param/size/source/sink/denied/data/echo 等；本 DUT 只读 `valid` 与 `bits.source`（WritebackQueue.scala#L374-L378） | 顶层只导出 `io_mem_grant_{0,1}_valid`、`bits_source[5:0]`、`ready` | 父层按 opcode==ReleaseAck 过滤后才送入 wb（DCacheWrapper.scala#L1741-L1751）；本 DUT 不需其他 D 字段 | 本层关闭：其余字段未导出且不被读取；D 消息完整性在父层/总线层承接 | 若要在本 DUT 证明 D 字段完整需父层合同/新增端口；当前不宣称证明 | 不能以本 DUT 端口证明上层 ReleaseAck 解码或 D payload 完整性 |
| OBS-WQ-REQREADYDUP | 重复 ready 输出 | Chisel `req_ready_dup` Vec 与 entry `primary_ready_dup` Vec(nDupWbReady)；生成顶层无 `io_req_ready_dup` 端口，推测 nDupWbReady=0（空 Vec） | 生成 `WritebackQueue.sv` L46-L98 只有 `io_req_ready`；功能文档只定义 `io_req_ready` | 父层 DCacheWrapper.scala#L1712 连接 `wb.io.req_ready_dup`（本配置为空 Vec） | 本配置关闭：空 Vec 与生成端口一致；功能点无该字段要求 | 关闭条件：确认生成配置 nDupWbReady=0；若生成版本出现端口或配置>0，重新打开为观察缺口 | 本配置不验证 duplicate-ready fanout |
| OBS-WQ-PERF-REG | perf 复位/初值 | `perfValidCount`（5-bit）与 `io_perf_*_value_REG/_REG_1` 只在 `posedge clock` 更新，不在 `reset` 分支 | `io_perf_{0..4}_value[5:0]`；高 5 位恒 0，bit0 为两级寄存脉冲 | perf 仅辅助观察，非主功能判据；消费者不在本 DUT | 未证明（open/inferred）：reset 后值可能残留，不能要求 perf=0 | 需独立 perf/reset 合同确认初值、阈值与复位语义；承接方设计 owner | 不能用 perf 值判 reset 清零；只作事件辅助观察 |
| OBS-WQ-C-STABLE | C 通道 payload 稳定性 | 仲裁 winner 在 `beatsLeft=0`（首拍尚未被接受）时直接来自组合最低索引选择；`ready=0` 期间若更低索引条目拉高 valid，`muxState` 可能改变 | `io_mem_release_{0,1}_valid/bits_*` 在 valid=1 且 ready=0 期间是否变化 | TileLink 协议/接口合同要求 valid 与 payload 在握手前稳定（`verification__README.md` 提及 TileLink 协议为独立期望来源，但本次未提供协议原文） | 候选缺口（inferred/open）：RTL 存在可变化路径，尚未确认是否违反独立协议 | 关闭条件：取得独立 TileLink C 稳定性条款或设计 owner 确认；若确认要求，加入背压稳定性检查 | 影响多条目背压场景的 expected；当前不得据此直接判 RTL 缺陷，也不得忽略该路径 |
| OBS-WQ-GRANULARITY | 地址冲突比较粒度 | entry `req_addr` 完整 48-bit 与输入做相等比较（`WritebackQueue.sv` 的 `_block_conflict_T_36` 与 `io_block_miss_req_0..3`）；功能文档 WQ-FP-005 写同块 `addr[47:6]` | `io_req_ready`、`io_block_miss_req_0..3` | 上游需要同块 miss 阻塞；请求冲突粒度文档未定义 | open（关联 WQ-MISS-BLOCK / WQ-ADDR-CONFLICT） | 设计 owner 用独立规格裁决完整 48-bit 地址 vs `addr[47:6]` 块；不按 RTL 改平 | 同块不同偏移样本的 expected 未定，当前不能计通过 |
| OBS-WQ-RESET-REGS | 异步复位覆盖范围 | entry `state/remain/remain_dup_0/1/s_data_override/r_counter` 与 arbiter `beatsLeft/state_*` 在异步复位分支清零；entry `data/paddr/req_*`、顶层 `req_data_data/perf*` 不在该分支 | reset 后只能从公开端口观察行为；内部寄存器不外露 | 独立复位合同未提供（在途取消/perf 复位待确认） | 未证明（inferred/open）：复位只保证状态机/占用状态清零，其他寄存器可能保留旧值 | 需独立复位规格明确清零范围、assert/deassert 时序与在途条目处理；承接方用户/设计 owner | 不能用复位清空现象作为在途取消正确性证明；见 WQ-RESET-* |

## 3. 来源与冲突

- 功能说明 `design__functional-points-writeback-queue.md` 的 WQ-FP-005 把 miss 请求阻塞描述为
  “同块（`addr[47:6]`）”，而生成 RTL（`WritebackQueue.sv` 的 `io_block_miss_req_0..3`
  与请求阻塞 `_block_conflict_T_36`）比较的是完整 48-bit 地址相等；父层实际把完整
  `miss_req.bits.addr` 或 `wbq_conflict_check.bits` 直接接入（DCacheWrapper.scala#L1595-L1609）。两侧证据均保留，不按 RTL
  改平；对应 WQ-MISS-BLOCK 与 WQ-ADDR-CONFLICT 标为 `open`，需设计 owner 用独立规格确认比较粒度。
  `verification__writeback-probe-20261024.md` 的“实测要点 5”也沿用同块写法，但它是既有验证报告，
  不是独立设计确认，不能据此关闭。
- 功能文档 WQ-FP-002 说明 `param` 与 opcode 无关并原样透传；RTL assign 一致（opcode =
  `{1'b1, req_voluntary, req_hasData}`，param = `req_param`）。`hasData=0` 时 `bits_data` 输出 0；
  `hasData=1` 时先 `data[255:0]` 后 `data[511:256]`（`remain_dup_0[0]` 选择），与文档一致。
- 功能文档 WQ-FP-004 描述“C 的所有 beat 完成后，等待 D 通道 ReleaseAck（source 必须匹配释放事务）；
  ack 后条目释放”，对应 RTL 的 `state==s_release_req && release_done` 且 `voluntary`=1→`s_release_resp`、
  `voluntary`=0→`s_invalid`；文档未明确 voluntary=0 的 ProbeAck 是否等待 ack，RTL 不等待且
  `io_mem_grant_ready` 仅 `state==s_release_resp` 时为 1。该差异（若无 ack 要求）保留为 inferred，
  需独立协议/设计 owner 确认，不把文档概括当作 confirmed。
- 生成顶层 `io_mem_grant_*` 只导出 valid/source/ready，不导出 TLBundleD 的其余字段；Chisel
  `WritebackQueue.scala#L318-L319` 声明整个 DecoupledIO(TLBundleD)，但 `WritebackQueue.sv` 端口只有 source。
  父层 `DCacheWrapper.scala#L1741-L1751` 只在 opcode==ReleaseAck 时驱动 wb 的 valid，并把整个
  `buses(ch).d.bits` 接入 Chisel 端口；生成 RTL 只保留被使用的 source。因此本 DUT 对 D 通道的义务
  只到 valid/source/ready 匹配，其余 D 字段的观察属于父层/总线范围（见 OBS-WQ-GRANT）。
- `design__README.md` 指出功能点依据来自固定基线 RTL/Chisel，且尚无设计 owner 逐条确认；
  `UTProject(action="inspect")` 本次返回 `documents: {}`，文档模式为 `derive`。因此不能将本规格条目标为
  `confirmed`；所有独立确认均保留 `next_action`。
- Scala 中声明但本次 RTL 端口未出现的 `dirty`/`delay_release`/`miss_id` 不纳入本次需求；
  Chisel 顶层 `req_ready_dup`/`primary_ready_dup` 也未出现在生成顶层端口（推测本配置
  `nDupWbReady=0` 使 Vec 为空，DCacheWrapper.scala#L1712 的连接因此为空 Vec）。若后续生成版本导出它们，
  应新增 requirement 而非修改现有条目；当前不得凭源码声明虚构未导出端口的握手义务。
- 复位：本次输入无独立复位/初始化合同；RTL 仅对 entry 状态机与 arbiter 状态做异步复位，data/req/paddr/perf
  不在复位分支（见 1.2）。复位生效沿（posedge reset 异步）和释放时序、在途取消语义保持 open/inferred。
- C 通道稳定性：`verification__README.md` 把 TileLink 协议列为独立期望来源之一，但本次工作区未提供
  协议原文条款；RTL 在 `beatsLeft=0` 时由组合最低索引 winner 直接驱动 C 输出，`ready=0` 期间若出现
  更低索引 valid 条目，输出 source/payload 可能变化（OBS-WQ-C-STABLE）。该点保留 inferred/open，需独立
  TileLink C 稳定性合同确认；既不能直接判为 RTL 缺陷，也不能在验证中忽略。

## 4. 覆盖目标与退出约定

- 覆盖目标：沿用功能点文档的覆盖语义（`wbq.release`：响应类型/通道/voluntary；
  `wbq.ack`：释放完成/未完成；`wbq.block`：同块阻塞/其他块放行），按
  `guide_doc/ut_coverage.md` 在行为比较成功后采样；功能点文档的“同块”语义受 §3 粒度冲突影响，
  在 WQ-MISS-BLOCK/WQ-ADDR-CONFLICT 的粒度确认前，只能把该覆盖 bin 作为待裁决观察，不得把
  RTL 当前行为当作已确认 expected。行/toggle 覆盖作为原生审阅输入，不单一追求 100%，不得靠删 bin
  或扩大排除取得绿色。
- 退出约定：用户指令只要求按 toffee-ut:ut 工作流完成功能正确性与覆盖验证，未明确允许
  “仅报告并披露未完成范围”的交付。因此默认按完整验证要求收口：全部 active 场景真实
  执行并完成独立比较与完成义务，必验缺口未关闭时保留 FAIL/INCOMPLETE 并报告，不自行
  放宽标准、不把未执行或未证明范围写成 PASS。若需要有限范围的报告交付，需用户明确确认。
- 本阶段只完成 DUT 功能/端口理解与设计规格补全，不提前编写用例、不运行 DUT，也不声称已验证或已通过。

## 5. 可观察性与剩余范围

- 可从顶层公开端口观察（生成端口清单以 `WritebackQueue.sv` L46-L98 为准）：
  `io_req_ready`、`io_req_valid`；两条 `io_mem_release_{0,1}` 的 valid/ready 与全部字段
  （opcode/param/size/source/address/data[255:0]/corrupt）；`io_mem_grant_{0,1}` 的 ready 与输入
  valid/source；`io_miss_req_conflict_check_{0..3}` 的 valid/bits 与输出 `io_block_miss_req_{0..3}`；
  `io_perf_0..4_value`。没有其它导出端口，`req_ready_dup` 在本配置不存在。
- 内部条目状态、仲裁 winner/beatsLeft/state_*、`remain`、`s_data_override`、`req_addr` 不在端口导出，
  只能通过上述握手/字段行为间接观察，不直接读内部信号作判据，也不能用内部状态作独立 oracle。
- `io_mem_grant_*_ready` 不是跨条目简单 OR：它受该通道 `valid` 和 `source` 匹配门控，仅
  对应 entry `state==s_release_resp` 时为 1；顶层 `io_mem_grant_*` 的其余 D 字段不可观察，且
  不属于本 DUT 的已证明范围（OBS-WQ-GRANT）。
- 未证明/残余（每条含关闭条件，不把登记残余当作通过）：
  - 请求地址冲突与 miss 阻塞的粒度分别仍为 open（WQ-ADDR-CONFLICT / WQ-MISS-BLOCK，
    OBS-WQ-GRANULARITY）：需设计 owner 独立规格裁决完整 48-bit 地址 vs `addr[47:6]` 块；
  - 在途条目复位取消语义、reset 生效/释放时序与复位覆盖范围仍为 open（WQ-RESET-INFLIGHT /
    WQ-RESET-RECOVER / OBS-WQ-RESET-REGS）：需用户/设计 owner 提供复位合同；
  - 仲裁最低索引优先、未锁定 ready 期间选择与锁定范围仅由 RTL `TLArbiter.lowest` 结构推断（WQ-ARB，
    inferred）；C payload 背压稳定性为候选缺口（OBS-WQ-C-STABLE，inferred/open）；
  - D ack 只按 source 匹配、未检查通道一致性；grant 其余字段不在端口（WQ-LIFECYCLE / OBS-WQ-GRANT，inferred）；
  - perf 输出的精确阈值（perfValidCount==4 不落入任何 bin）、两级寄存延迟及无 reset 初值仅由 RTL 推断
    （WQ-PERF / OBS-WQ-PERF-REG，inferred/open），未作为主功能判据；
  - 地址对齐、payload 建立/保持时间、上游在 ready=0 时保持 payload 的具体周期数没有独立时序合同，
    均为 inferred；需接口/设计 owner 确认；
  - 本阶段未执行任何仿真；PASS/FAIL 结论留待后续实际运行，不能把本设计规格或观察表当作已通过证据。

```yaml
kind: design
dut: WritebackQueue
behavior_groups:
  - id: G-REQUEST
    behavior: "在存在空闲条目且无地址冲突（RTL 观察为完整 48-bit 地址相等）时按 valid/ready 握手接受写回请求，按最低空闲条目索引分配 source 0x11..0x22 并保存全部字段"
    source: "WritebackQueue/WritebackQueue.sv#io_req_ready_0,_block_conflict_T_36,entries_*; WritebackQueue/WritebackQueue.scala#WritebackQueue; WritebackQueue/DCacheWrapper.scala#L1717"
    responsibility: "本层 WritebackQueue 接受、阻塞与条目分配；上游 MainPipe 负责在 ready 前保持合法稳定请求"
    requirements: [WQ-REQ-ACCEPT, WQ-ADDR-CONFLICT]
  - id: G-RESPONSE
    behavior: "C 通道响应按 {1'b1, voluntary, hasData} 编码 opcode，原样透传 param/corrupt/address，size 在有效时为 6，source 为条目 id，并按 addr[6] 选择通道"
    source: "WritebackQueue/WritebackEntry.sv#io_mem_release_bits_*; WritebackQueue/WritebackQueue.sv#demuxedEntryReleases,io_mem_release_*_bits_*; WritebackQueue/WritebackQueue.scala#selectChannel"
    responsibility: "本层 WritebackEntry 与顶层通道 demux/arbiter；下游 TileLink C 消费不在本 DUT 内证明"
    requirements: [WQ-RESP-TYPE, WQ-CHANNEL]
  - id: G-LIFECYCLE
    behavior: "条目经 C 响应和必要 D ReleaseAck 完成后释放；hasData 响应为 2 拍且先低半后高半；多条目每通道按最低索引仲裁并在首拍接受后锁定；voluntary=0 不等待 D ack"
    source: "WritebackQueue/WritebackEntry.sv#state,remain,r_counter,io_mem_grant_ready; WritebackQueue/WritebackQueue.sv#beatsLeft,winner,state_*; WritebackQueue/WritebackQueue.scala#TLArbiter.lowest"
    responsibility: "本层条目状态机与每通道仲裁器；上游对在途条目的管理及 D 通道 ReleaseAck 解码不在本 DUT 范围"
    requirements: [WQ-LIFECYCLE, WQ-MULTIBEAT, WQ-ARB]
  - id: G-MISS-BLOCK
    behavior: "miss 冲突检查 valid 且与在途条目地址匹配时输出组合阻塞，valid=0 或地址不匹配时放行；RTL 按完整 48-bit 相等，文档写同块 addr[47:6]"
    source: "WritebackQueue/WritebackQueue.sv#io_block_miss_req_0..3; WritebackQueue/WritebackEntry.sv#io_block_addr_valid,io_block_addr_bits; WritebackQueue/design__functional-points-writeback-queue.md#WQ-FP-005; WritebackQueue/DCacheWrapper.scala#L1595-L1609"
    responsibility: "本层 WritebackQueue 组合阻塞输出；上游如何响应阻塞与比较粒度确认由上层/设计 owner 承接"
    requirements: [WQ-MISS-BLOCK]
  - id: G-RESET
    behavior: "高有效异步复位清零 entry 状态机/remain 与 per-channel arbiter 状态并恢复可接受请求；data/req/paddr/perf 寄存器不在复位分支；在途取消语义待确认"
    source: "WritebackQueue/WritebackEntry.sv#always posedge clock or posedge reset; WritebackQueue/WritebackQueue.sv#always posedge clock or posedge reset; WritebackQueue/WritebackQueue.sv#perf always"
    responsibility: "本层 WritebackQueue 异步复位响应；系统级复位时序/在途取消契约由上层/设计 owner 承接"
    requirements: [WQ-RESET-RECOVER, WQ-RESET-INFLIGHT]
  - id: G-PERF
    behavior: "io_perf_0..4_value 为 6-bit（仅 bit0 驱动）两级寄存的事件/占用阈值输出；perfValidCount 与 perf 寄存器无 reset"
    source: "WritebackQueue/WritebackQueue.sv#io_perf_0..4_value,perfValidCount,io_perf_*_value_REG*; WritebackQueue/WritebackQueue.scala#perfEvents,generatePerfEvent"
    responsibility: "本层 WritebackQueue 辅助性能事件；消费方统计与 perf/reset 合同不在本 DUT 内证明"
    requirements: [WQ-PERF]
requirements:
  - id: WQ-REQ-ACCEPT
    statement: "io_req_valid=1 且 io_req_ready=1 时在上升沿接受请求，按最低索引空闲条目分配 source id（0x11..0x22）并保存 {param,voluntary,hasData,corrupt,addr,data}；io_req_ready = (存在 state==s_invalid 的条目) 且无占用条目满足 req_addr===io_req_bits_addr，组合产生且不依赖 io_req_valid；io_req_ready=0 时不接受且不改变条目状态"
    precondition: "复位释放后；io_req_valid 期间 payload 保持稳定直到握手（DecoupledIO 合法输入，顶层按 io_req_valid 采样 data）；请求字段满足合法域；等待期间请求保持不变"
    observation: "io_req_ready（含由当前 addr 引起的组合阻断）、接受沿、随后 C 响应 source/字段与输入一致且无多余响应；被接受后占用条目使同地址请求 ready=0"
    timing: "接受仅在 valid&&ready 的上升沿；接受后经数据装载拍出现 C valid（见 WQ-MULTIBEAT），允许背压"
    source: "WritebackQueue/WritebackQueue.sv#io_req_ready_0,_block_conflict_T_36,entries_*io_primary_valid; WritebackQueue/WritebackQueue.scala#req.ready,entry_id,primary_ready; WritebackQueue/design__functional-points-writeback-queue.md#WQ-FP-001; WritebackQueue/DCacheWrapper.scala#L1717"
    basis: inferred
    next_action: "请设计 owner 提供独立微架构/接口规格确认接受条件、最低空闲条目分配/source 映射、数据采样时序、字段集与 payload 建立保持要求"
  - id: WQ-ADDR-CONFLICT
    statement: "在途条目占用地址 A（state!=s_invalid）时，RTL 用保存的完整 48-bit req_addr 与新请求 io_req_bits_addr 做相等比较，相等则 io_req_ready=0；同块不同偏移在 RTL 中不阻塞。文档未定义 io.req 冲突粒度，仅 WQ-FP-005 对 miss 阻塞写 addr[47:6] 块粒度；实际要求粒度 open"
    precondition: "已有条目处于占用状态（state!=s_invalid）；新请求地址参与组合比较"
    observation: "同地址、同块不同偏移、不同块请求下的 io_req_ready（ready 为组合量且依赖 req addr，即使 valid=0 也会变化）"
    timing: "阻塞在条目占用期间持续；条目完成 C 与必要 ack 返回 s_invalid 后解除（probe/voluntary=0 完成 C 后解除）"
    source: "WritebackQueue/WritebackQueue.sv#_block_conflict_T_36; WritebackQueue/WritebackQueue.scala#block_conflict; WritebackQueue/design__functional-points-writeback-queue.md#WQ-FP-001,WQ-FP-005"
    basis: open
    next_action: "请设计 owner 用独立规格确认 io.req 地址冲突粒度（完整 48-bit 地址 vs addr[47:6] 同块）以及是否与 WQ-FP-005 的 miss 阻塞粒度一致；不得按 RTL 改平文档冲突"
  - id: WQ-RESP-TYPE
    statement: "C 响应 valid=1 时 opcode={1'b1,voluntary,hasData}（7=ReleaseData,5=ProbeAckData,6=Release,4=ProbeAck）；param=输入 param 原样且与 opcode 无关（任意 3-bit 值）；corrupt 与 address 原样透传；size=6（idle 时生成输出 0）；source 为条目 id（0x11..0x22，0..14 条零扩展、15..17 条 6-bit）。C 通道同一 valid 期间 payload/source 应保持稳定至握手，但多条目未锁定且 ready=0 时 RTL 有切换路径，见 OBS-WQ-C-STABLE"
    precondition: "已接受请求且 C 响应 valid=1"
    observation: "io_mem_release_0/1 的 valid 与 opcode/param/size/source/address/corrupt（仅 valid 拍有语义）"
    timing: "分配后经一拍装载延迟出现首个 C valid；在 valid 拍保持至 ready 握手；多拍期间锁定；背压下不丢拍，稳定性限制见 OBS-WQ-C-STABLE"
    source: "WritebackQueue/WritebackEntry.sv#io_mem_release_bits_opcode,io_mem_release_bits_param,io_mem_release_bits_source,io_mem_release_bits_address,io_mem_release_bits_corrupt; WritebackQueue/WritebackQueue.sv#io_mem_release_*_bits_*; WritebackQueue/design__functional-points-writeback-queue.md#WQ-FP-002"
    basis: inferred
    next_action: "请设计 owner 提供独立 TileLink C/响应编码/权限字段规格确认 opcode/param/corrupt/source/size 语义，以及 ready=0 时 C payload 稳定性义务"
  - id: WQ-CHANNEL
    statement: "C 响应仅在 addr[6] 选择的通道出现：addr[6]=0→io_mem_release_0，addr[6]=1→io_mem_release_1；entry 的 release_ready 只连接所选通道；另一通道不产生该条目 valid；两个通道可同时存在不同条目的响应"
    precondition: "已接受请求（addr[6] 来自 alloc 时保存的 req_addr）"
    observation: "io_mem_release_0_valid 与 io_mem_release_1_valid 及各自字段；同一笔响应不在非选中通道出现"
    timing: "随该请求 C 响应有效拍持续；通道选择由保存的 addr[6] 决定并保持"
    source: "WritebackQueue/WritebackQueue.sv#demuxedEntryReleases_*_[01],io_mem_release_ready,io_mem_release_0/1; WritebackQueue/WritebackQueue.scala#selectChannel,demuxByChannel; WritebackQueue/design__functional-points-writeback-queue.md#WQ-FP-003; WritebackQueue/DCacheWrapper.scala#L1718-L1720"
    basis: inferred
    next_action: "请设计 owner 提供通道映射规格确认 addr[6] 选择规则、双通道配置与两通道响应可并发的语义"

  - id: WQ-LIFECYCLE
    statement: "条目状态机：s_invalid(0) --alloc--> s_release_req(1)；完成所需 C beat（hasData=0 为1拍，hasData=1 为2拍）后：voluntary=1 进入 s_release_resp(2) 等待 D ReleaseAck，voluntary=0 直接回 s_invalid；s_release_resp 仅在匹配 source 的 mem_grant valid&&ready 握手时回 s_invalid；未完成/未 ack 前不得复用条目且条目保持已接受的 {param,voluntary,hasData,corrupt,addr,data} 不变（WQ-FP-001 的地址/载荷保持）；probe(voluntary=0) 不需要 D ack；D ack 身份仅按 source 匹配，DUT 不检查 grant 所在通道与 C 发送通道是否一致"
    precondition: "条目已被接受并完成 C 握手；D ack 输入为父层过滤后的合法 ReleaseAck（DCacheWrapper 只在 opcode==ReleaseAck 时置位 io_mem_grant_valid）"
    observation: "C valid/ready 握手拍数、D grant_ready/valid 与 source、后续 io_req_ready 与同 source 复用/同地址阻塞"
    timing: "C 全部 beat 完成的后一拍按 voluntary 转移（1→s_release_resp，0→s_invalid）；ack 握手沿后下一拍回 s_invalid；释放前 block_addr_valid 保持1；ack 前 entry grant_ready=0；ack 后 io_req_ready 恢复"
    source: "WritebackQueue/WritebackEntry.sv#state,remain,r_counter,io_mem_grant_ready,io_block_addr_valid; WritebackQueue/WritebackQueue.sv#_GEN_0..34,io_mem_grant_*_ready; WritebackQueue/WritebackQueue.scala#s_release_resp; WritebackQueue/design__functional-points-writeback-queue.md#WQ-FP-004; WritebackQueue/DCacheWrapper.scala#L1741-L1751"
    basis: inferred
    next_action: "请设计 owner 提供独立生命周期/ReleaseAck 合同，确认 voluntary=0 不等待 ack、C 完成与释放时点、source 关联、通道关联与释放报告义务"
  - id: WQ-MULTIBEAT
    statement: "hasData=1 的响应发 2 个 256-bit beat（先 data[255:0] 再 data[511:256]），hasData=0 发 1 个 beat 且 data=0；data 在 alloc 后 s_data_override=0 的装载拍从 req_data_data 装入，故首拍 C valid 不会在 alloc 同拍出现（经装载拍后才 busy）；背压下 remain 不变，不丢拍不重复；最后一拍握手后下一拍 valid 撤销"
    precondition: "已接受请求且 C 通道 ready 可背压；请求 data 在 valid 保持期间稳定（顶层按 io_req_valid 采样）"
    observation: "每笔响应 C 握手拍数、每拍 data 内容、valid 保持、hasData=0 时 data=0、alloc 到首拍延迟"
    timing: "hasData=1 为 2 次 valid&&ready（低半后高半）；hasData=0 为 1 次；允许 ready=0 任意停顿；首拍不在 alloc 同拍"
    source: "WritebackQueue/WritebackEntry.sv#remain,remain_clr,busy,io_mem_release_bits_data,data update; WritebackQueue/WritebackQueue.sv#req_data_data; WritebackQueue/design__functional-points-writeback-queue.md#WQ-FP-002"
    basis: inferred
    next_action: "请设计 owner 提供独立数据 beat 顺序/字节序/64B 映射与首拍延迟规格，确认低半先高半后以及 hasData=0 data=0"
  - id: WQ-ARB
    statement: "多个条目竞争同一通道时，每通道 TLArbiter.lowest 选出最低索引 valid 条目（0..17）；hasData=1 首拍握手后 beatsLeft 置位并锁定该条目不交错 beat，hasData=0 单拍不锁定；RTL 在 beatsLeft=0（首拍尚未被接受）时 mux 直接使用组合 winner，若 ready=0 期间出现更低索引 valid 条目，输出 source/payload 可能切换（OBS-WQ-C-STABLE，待独立确认）"
    precondition: "至少两个条目在途且 addr[6] 指向同一通道；每通道独立仲裁"
    observation: "通道上连续响应的 source 与 beat 顺序、ready=0 时 payload/source 是否变化、两通道可并行响应"
    timing: "每次 C 握手沿前组合选 winner；首拍 handshake 后锁定至多拍结束；后续响应可重新仲裁"
    source: "WritebackQueue/WritebackQueue.sv#_readys_T,winners,beatsLeft,state_*,allowed_*,muxState_*; WritebackQueue/WritebackQueue.scala#TLArbiter.lowest; 无独立仲裁文档"
    basis: inferred
    next_action: "请设计 owner 提供独立仲裁优先级/公平性/多拍锁定与 ready 等待期间稳定性规格；确认最低索引规则与未锁定重仲裁是否允许"
  - id: WQ-MISS-BLOCK
    statement: "io_block_miss_req_i = io_miss_req_conflict_check_i.valid && OR_entries(entry.state!=s_invalid && entry.req_addr===io_miss_req_conflict_check_i.bits)（RTL 完整 48-bit 相等）；valid=0 或不匹配输出0；文档 WQ-FP-005 写同块(addr[47:6])与 RTL 冲突；4 路各自仅依赖自身 valid/bits 与共享条目状态；阻塞在条目占用期间（state1或2）有效，条目释放/ack 后解除"
    precondition: "存在占用条目（state!=s_invalid）与合法 conflict_check 输入；4 路 Valid 无 ready，不构成握手"
    observation: "io_block_miss_req_0..3（同地址、同块不同偏移、不同块、valid=0、4 路独立性）"
    timing: "组合反映当前占用条目与当拍输入，无寄存延迟；条目释放后解除"
    source: "WritebackQueue/WritebackQueue.sv#io_block_miss_req_0..3; WritebackQueue/WritebackEntry.sv#io_block_addr_valid,io_block_addr_bits; WritebackQueue/WritebackQueue.scala#miss_req_conflict,block_miss_req; WritebackQueue/design__functional-points-writeback-queue.md#WQ-FP-005; WritebackQueue/DCacheWrapper.scala#L1595-L1609"
    basis: open
    next_action: "请设计 owner 裁决比较粒度（文档 addr[47:6] 块 vs RTL 完整 48-bit 地址）并确认 valid 门控及上游阻塞语义；两侧证据保留不得按 RTL 改平"

  - id: WQ-RESET-RECOVER
    statement: "reset 为高有效异步复位（posedge clock 或 posedge reset）；异步清零 entry state/remain/remain_dup_0/1/s_data_override/r_counter 与每通道 arbiter beatsLeft/state_i/beatsLeft_1/state_1_i；释放后全部条目 s_invalid/remain=0，io_req_ready=1（无 conflict）、C valid=0、grant ready=0、block_miss_req=0，可接受新请求且无复位前悬留响应。data/req/paddr/req_data_data/perfValidCount/perf 寄存器不在异步复位分支（仅 posedge clock），其值不被 reset 清零，perf 输出不保证复位后为0"
    precondition: "reset 按 RTL 异步置位后释放；正常请求在复位释放后送入；独立复位时序/初值合同未提供"
    observation: "复位期间/释放后的 io_req_ready、C valid、grant ready、block_miss_req、新请求响应与 perf 值；注意复位期间组合 io_req_ready 可能为1但状态机保持复位值"
    timing: "reset posedge 异步生效；释放未同步；下一 posedge clock 正常采样；复位后条目状态清零，非复位寄存器可能保留旧值"
    source: "WritebackQueue/WritebackEntry.sv#always posedge clock or posedge reset,initial reset; WritebackQueue/WritebackQueue.sv#always posedge clock or posedge reset; WritebackQueue/WritebackQueue.sv#always posedge clock perf; WritebackQueue/WritebackQueue.scala#RegInit"
    basis: inferred
    next_action: "请设计 owner 提供独立复位规格确认 assert/deassert 时序、同步要求、复位应覆盖的寄存器集合（含 data/req/paddr/perf）以及释放后首个事务规则"
  - id: WQ-RESET-INFLIGHT
    statement: "在途条目（state s_release_req/s_release_resp，C 未完成或等待 ack）存在时施加异步复位，RTL 立即清零 state/remain/arbiter 状态，放弃未完成 C/D 事务（valid/grant ready 撤销，后续从条目0重新分配；非复位 data/paddr/perf 寄存值可能残留但会被后续合法事务覆盖或仅 perf 可观察）。是否允许静默丢弃已接受请求、复位后是否需补发/取消回报、复位是否有效均未确认"
    precondition: "条目占用或 C/D 握手未完成时发生复位（异步 posedge reset）"
    observation: "复位沿前后 C valid/D ready/source、占用状态的可观察效果（后续 ready、是否出现旧响应）、复位后新事务 source 分配与 perf"
    timing: "异步置位后立即清零（不等待时钟）；释放后状态空闲；具体生效沿/取消合同待确认"
    source: "pending-owner-confirmation; WritebackQueue/WritebackEntry.sv#reset; WritebackQueue/WritebackQueue.sv#reset"
    basis: open
    next_action: "请用户/设计 owner 提供复位取消合同（是否允许丢弃已接受请求、assert/deassert 时序、复位后恢复/补发规则）；在此之前不把清空现象计为正确性证明"
  - id: WQ-PERF
    statement: "io_perf_0..4_value 均为6-bit，实际仅 bit0 有效（[5:1]=0），为两级寄存输出（相对事件/占用计数约2拍延迟）：perf_0=io_req_valid&&io_req_ready（req fire）；perf_1..4 基于 RegNext(popcount(entries.block_addr_valid)) 的 perfValidCount 阈值：<4(0..3)、>4且<10(5..9)、>9且<14(10..13)、>13(14..18)；count==4 不落入任何 bin；perfValidCount 与 perf 寄存器无 reset，初始值不受 reset 约束。仅供辅助观察，非主功能判据"
    precondition: "正常 posedge clock；输入事件或占用状态变化后观察"
    observation: "io_perf_0..4_value 与请求接受事件/占用条目数的对应（计入两级寄存延迟）；reset 后值不可假定"
    timing: "事件/计数阈值经两级寄存器延迟输出；无复位初始化合同"
    source: "WritebackQueue/WritebackQueue.sv#io_perf_0..4_value,perfValidCount,io_perf_*_value_REG*; WritebackQueue/WritebackQueue.scala#perfEvents,generatePerfEvent"
    basis: inferred
    next_action: "请设计 owner 提供独立 perf 事件定义、阈值边界（尤其 count==4 空档）、段延迟与 reset/初值语义；确认前不作为主功能 oracle"
checkpoints:
  - id: C-REQ-ACCEPT
    requirement: WQ-REQ-ACCEPT
    stimulus: "合法复位后按 valid/ready 握手提交请求（含 ready=0 背压保持、占用/冲突时 ready=0）并覆盖最低空闲条目 source 分配"
    observation: "接受沿的 io_req_ready；随后 C 响应字段与 source；占用时同地址请求 ready=0"
    comparison: "与独立输入记录逐字段比较，确认仅在握手沿接受、按最低空闲条目分配 source 且无多余响应"
  - id: C-ADDR-CONFLICT
    requirement: WQ-ADDR-CONFLICT
    stimulus: "在途条目地址 A 时提交同地址及同块不同偏移请求"
    observation: "io_req_ready（含 valid=0 时地址变化对 ready 的组合影响）"
    comparison: "按独立确认的粒度比较阻塞/放行；当前粒度未确认，不得据此计通过（RTL 观察为完整48-bit相等，仅作现象记录）"
  - id: C-RESP-TYPE
    requirement: WQ-RESP-TYPE
    stimulus: "覆盖 hasData/voluntary 四种组合与不同 param 值及 corrupt 0/1"
    observation: "C valid 拍的 opcode/param/size/source/address/corrupt"
    comparison: "与独立 opcode 映射表、输入字段及 size=6 规则逐项比较；idle 字段不作要求"
  - id: C-CHANNEL
    requirement: WQ-CHANNEL
    stimulus: "分别提交 addr[6]=0 与 addr[6]=1 的请求，并构造两通道同时存在不同条目"
    observation: "两通道 valid 与字段；非选中通道无该条目响应"
    comparison: "独立规则核对仅 addr[6] 所选通道出现响应且两通道可独立并发"
  - id: C-LIFECYCLE
    requirement: WQ-LIFECYCLE
    stimulus: "voluntary 响应后提供匹配 source 的 D ReleaseAck；probe(voluntary=0) 不提供 ack；含错 source/valid=0/提前 ack 与 C 背压"
    observation: "C valid、D grant_ready/valid/source、释放后 io_req_ready 与 source 复用"
    comparison: "用独立状态机核对 ack 关联、voluntary=0 直接释放、释放时点、在途期间载荷/地址保持及未完成前禁止复用；通道关联待独立确认"
  - id: C-MULTIBEAT
    requirement: WQ-MULTIBEAT
    stimulus: "hasData=1/0 请求及跨拍背压、alloc 到首拍延迟观察"
    observation: "C 握手拍数、每拍 data 内容与 valid 保持、hasData=0 的 data=0"
    comparison: "独立期望比较 2 拍低/高半或 1 拍 data=0、首拍不在 alloc 同拍，且无丢失/重复"
  - id: C-ARB
    requirement: WQ-ARB
    stimulus: "同时占用多个条目竞争同一通道（含 hasData 多拍与 ready=0 等待期间新条目加入）"
    observation: "连续响应的 source 与 beat 序列；ready=0 时 payload/source 是否变化"
    comparison: "与独立仲裁模型比较最低索引选择和多拍锁定、无跨条目交错；未锁定重仲裁稳定性待独立确认"
  - id: C-MISS-BLOCK
    requirement: WQ-MISS-BLOCK
    stimulus: "占用条目地址 A 时驱动 4 路 conflict_check 的同地址/同块不同偏移/不同块/valid=0 组合"
    observation: "io_block_miss_req_0..3（含4路独立性）"
    comparison: "独立规则核对 valid 门控与地址匹配阻塞；粒度未确认前保留 open，不将 RTL 行为作为已确认 expected"
  - id: C-RESET-RECOVER
    requirement: WQ-RESET-RECOVER
    stimulus: "空闲与释放后状态施加异步复位并释放，然后提交新请求；观察复位期间/释放后的 ready、C valid、grant ready、block_miss_req 与 perf"
    observation: "复位后 io_req_ready、新响应字段/source、perf 值"
    comparison: "独立模型核对复位后条目空闲、可接受、无悬留响应；perf 初值不作清零判据，data/req/paddr 等非复位寄存器残留需按合同处置"
  - id: C-RESET-INFLIGHT
    requirement: WQ-RESET-INFLIGHT
    stimulus: "条目在途（C 未完成/等待 ack）时施加异步复位"
    observation: "复位沿前后 C valid/D ready 与后续新事务、perf/残留寄存器可观察后果"
    comparison: "待确认取消语义后定义；当前不计为已完成检查，不把清空现象当作证明"
  - id: C-PERF
    requirement: WQ-PERF
    stimulus: "接受请求并改变占用条目数（覆盖 0..18，含阈值边界与 count==4 空档）；观察 reset 前后"
    observation: "io_perf_0..4_value 与事件/占用数的两级寄存延迟对应"
    comparison: "与独立事件/阈值模型比较（辅助观察）；无 reset 初值合同，未确认前不作为通过判据"
```
