
# WritebackQueue 验证规格

本文件维护 WritebackQueue 在 `functional_specification_refine` 阶段的验证合同：场景、合法边界与历史、响应结果域、独立 oracle 来源、完成义务和残余缺口。设计侧来源为 `ut_project/docs/spec/design/WritebackQueue.md`（6 个 behavior_groups、11 条 requirement、11 个 checkpoint）。本阶段只定义计划与处置，不运行 DUT，不填写 PASS/FAIL；实际结果由后续同轮运行与报告给出。

## 1. 依据、范围与合法输入域

### 1.1 独立 oracle 来源与边界

本次输入模式为 `derive`，`UTProject(action="inspect")` 未返回独立设计文档（`documents: {}`），因此设计规格中的 requirement 均为 `inferred` 或 `open`，没有 `confirmed`。验证侧的 expected 必须按来源分别标注，不得从 DUT 输出或内部信号反推答案。

| 来源 | 定位/版本 | 适用内容 | basis | 限制与不能证明的范围 |
|---|---|---|---|---|
| `WritebackQueue/design__functional-points-writeback-queue.md` | 本次输入；WQ-FP-001..005 与覆盖组 | opcode 映射、param 独立、地址/corrupt 透传、size=6、addr[6] 通道选择、生命周期、miss 阻塞、覆盖组 | inferred | 来自固定基线 RTL/Chisel 与既有验证合同，无设计 owner 逐条确认；未定义 io.req 冲突粒度、voluntary=0 是否等待 ack、仲裁优先级、perf 阈值与复位取消语义 |
| `WritebackQueue/verification__README.md` | 本次输入 | 事务入口/采样边界与既有验证范围说明 | inferred | 既有验证合同，不是独立设计确认；其中的历史 PASS/覆盖数字不属于本轮证据 |
| `WritebackQueue/verification__writeback-probe-20261024.md` | 本次输入 | 历史实测参考（两拍 ReleaseData、source 捕获、addr[6]、miss 阻塞等） | 参考，不是 oracle | 历史运行报告，不独立确认粒度或协议；不能作为本轮通过依据 |
| `WritebackQueue/WritebackQueue.sv`、`WritebackEntry.sv`、`WritebackEntry_15.sv`、`WritebackQueue.scala`、`DCacheWrapper.scala` | 本次生成 RTL/Chisel | 端口形状、位宽、时序实现观察、上下游接线 | 实现观察（characterization） | 不能作为 expected 的独立来源；不按 RTL 改平文档冲突 |
| TileLink C/D 协议原文 | 未提供 | C 背压期间 payload 稳定性、D 通道完整性 | open | 工作区无协议原文条款；OBS-WQ-C-STABLE 与 D 通道其余字段保留 open/out-of-domain |
| 用户/设计 owner 独立规格 | 未提供 | io.req 冲突粒度、miss 阻塞粒度、复位取消/覆盖范围、仲裁优先级/公平性、perf 事件与初值 | open | 需外部资料确认；确认前保持 gap/deferred |

身份与粒度映射：`source` 由接受时的最低空闲条目索引独立计算（index 0..14 → `0x11..0x1F`，index 15..17 → `0x20..0x22`），不得从返回标签反推；地址按 48-bit 完整保留，冲突/阻塞比较粒度未确认前不得按 `addr[47:6]` 或完整地址擅自改平；数据按 512-bit 行、256-bit beat、先低半后高半、`size=6`（64B）解释；通道身份由保存地址的 `addr[6]` 决定，不由 source 决定；D ack 身份按 `bits_source` 匹配，通道关联义务保持 open。

### 1.2 合法输入域与前态历史

- 复位：`reset` 高有效异步置位（`posedge clock or posedge reset`），释放沿未同步；正常事务只在复位释放后送入；复位期间不把组合 `io_req_ready` 当作可接受事务。
- 上游写回请求：`io_req_valid=1` 时由上游 MainPipe 接口角色提供稳定 `{param, voluntary, hasData, corrupt, addr[48-bit], data[512-bit]}`；仅在上升沿 `io_req_valid && io_req_ready` 记为接受；`io_req_ready=0` 期间保持 payload 稳定（DecoupledIO 合法输入）。`io_req_ready` 为组合输出，不依赖 `io_req_valid`，但依赖当前 `io_req_bits_addr`。
- 字段合法域：`param` 为任意 3-bit（不要求 0）；`voluntary`/`hasData`/`corrupt` 为 1-bit；`addr` 全 48-bit，无独立对齐约束；`data` 512-bit。
- C 接收端：下游 TileLink C 消费者可在任意拍给出 `io_mem_release_{0,1}_ready=0` 背压，无独立超时/公平性合同；握手沿为 `io_mem_release_{0,1}_valid && ready` 的上升沿；`valid=1` 且 `ready=0` 期间 payload 稳定性存在 OBS-WQ-C-STABLE 候选缺口（见 deferred 场景）。
- D 接收端：父层只在 D opcode==ReleaseAck 时置位 `io_mem_grant_{0,1}_valid`；本 DUT 只导出/读取 `valid`、`bits_source[5:0]` 与 `ready`；合法 ack 的 `bits_source` 应对应某个在途条目 id（0x11..0x22）；其余 D 字段不由本 DUT 观察。
- miss 冲突检查：`io_miss_req_conflict_check_{0..3}` 为 Valid+48-bit，无 ready 握手；输出 `io_block_miss_req_{0..3}` 为组合电平；上游如何响应由上层承接。
- 禁止副作用：未接受请求不得占用条目或产生 C 响应；响应不得出现在非 `addr[6]` 选择的通道；不得重复、丢失或乱序 beat；不得在 C 全部 beat 完成且必要 D ack 前释放/复用条目；不得阻塞无关地址的 miss 请求；`voluntary=0` 完成后不得产生 D ack 等待或遗漏释放。

## 2. 行为等价类与来源映射

下表把行为族/场景 ID 对应到合法前提与历史、合并或拆分依据、可区分正误的差异、后续比较位置与当前状态。`断言/nodeid` 在后续实现阶段由 tests/checker 绑定；本阶段只登记计划，不伪造 nodeid。

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异（区分样本） | 断言/nodeid | 状态 |
|---|---|---|---|---|---|
| WQ-SC-REQ-HANDSHAKE | 复位释放后，合法 valid/ready 握手与 ready=0 保持、valid=0 空闲 | 同一接受规则的不同背压/空闲历史；最低空闲分配与字段保持共用同一 oracle | 正确仅在握手沿接受并分配最低空闲；错误若忽略 ready 或按高索引分配则 source/响应数不同 | 待实现（tests+checker） | active |
| WQ-SC-REQ-CAPACITY | 18 条目全占用、第 19 请求阻塞、释放后复用 | 资源边界与身份边界合并为容量类；与普通握手分开避免大状态混入 | 正确 source 覆盖 0x11..0x22 且第 19 条阻塞；错误若少/多条目或 source 越界/重复可区分 | 待实现（tests+checker） | active |
| WQ-SC-ADDR-GRANULARITY | 在途地址 A 时给出 A、同块不同偏移、不同块、valid=0 改地址 | 冲突粒度未确认，单独 deferred，不并入普通握手 | 正确行为取决于独立裁决；RTL 完整 48-bit 相等与文档同块写法冲突 | 待确认后实现 | deferred |
| WQ-SC-RESP-OPCODE | (hasData,voluntary) 四种合法组合 | 四种 opcode 结果域各成一格，共用响应编码规则 | 正确 opcode 7/5/6/4；错误若交换位或依赖 param 可区分 | 待实现（tests+checker） | active |
| WQ-SC-RESP-PARAM-BOUNDARY | param 0/1/7、corrupt 0/1、48-bit 地址边界、size 固定 | 字段透传边界与 opcode 分开，便于独立定位 | 正确 param/corrupt/address 原样且 size=6；错误若固定 param/截断地址/改 size 可区分 | 待实现（tests+checker） | active |
| WQ-SC-CHANNEL-SELECT | addr[6]=0/1 单独与两通道并发 | 通道选择与并发合并；非选中通道静默作为否定结果域 | 正确仅在选中通道出现；错误若固定通道或广播可区分 | 待实现（tests+checker） | active |
| WQ-SC-LIFECYCLE-ACK | voluntary=1，C 完成后匹配/错误/提前 D ack | 生命周期核心路径；错 source/valid=0/提前 ack 作为否定结果域 | 正确等待匹配 ack 后释放；错误若错 source 释放或提前释放可区分 | 待实现（tests+checker） | active |
| WQ-SC-LIFECYCLE-PROBE | voluntary=0，C 完成后不给 D ack | 与 voluntary=1 分开，因 ack 义务不同；保留 inferred 标记 | 正确 C 完成后直接释放、grant_ready=0；错误若等待 ack 或遗漏释放可区分 | 待实现（tests+checker） | active |
| WQ-SC-LIFECYCLE-HOLD | C 未完成/等待 ack 期间保持占用与字段，释放后复用 | 身份保持与复用历史单独成类 | 正确不复用/不重复且释放后可复用；错误若同 source 并发或旧字段泄漏可区分 | 待实现（tests+checker） | active |
| WQ-SC-LIFECYCLE-DACK-CHANNEL | C 通道 0 完成后从 D 通道 1 给匹配 source，反向亦然 | 通道关联义务未确认，单独 deferred | 正确取决于独立通道关联合同；RTL 只按 source 匹配 | 待确认后实现 | deferred |
| WQ-SC-MULTIBEAT-ORDER | hasData=1/0，data 低/高半可区分，alloc 到首拍延迟 | 拍数/数据映射与首拍延迟合并；背压另列 | 正确 2 拍低后高或 1 拍 data=0；错误若交换半区/重复/非零可区分 | 待实现（tests+checker） | active |
| WQ-SC-MULTIBEAT-STALL | hasData=1 在拍前/拍间 C ready=0 多拍 | 背压历史单独成类，避免与正常顺序混同 | 正确不丢/不重且不提前释放；错误若背压丢拍或提前释放可区分 | 待实现（tests+checker） | active |
| WQ-SC-ARB-LOCK | 同通道多条目（含 hasData=1），首拍后锁定 | 不交错/锁定可与优先级拆分：本类不断言顺序，只断言锁与数据完整 | 正确同 source 连续两拍不交错；错误若交错 beat 可区分 | 待实现（tests+checker） | active |
| WQ-SC-ARB-PRIORITY | 多条目同通道、ready=0 未锁定加入更低索引、长期背压 | 优先级/公平性/稳定性无独立 oracle，单独 deferred | 正确取决于独立仲裁规格；RTL TLArbiter.lowest 仅为观察 | 待确认后实现 | deferred |
| WQ-SC-MISS-BLOCK-GRANULARITY | 占用地址 A 时 4 路同地址/同块不同偏移/不同块/valid=0 | 粒度冲突单独 deferred；上游响应为出域 | 正确取决于设计 owner 裁决；文档同块与 RTL 全地址相等冲突 | 待确认后实现 | deferred |
| WQ-SC-RESET-RECOVER | 空闲复位与完成后复位、释放后新请求 | 复位恢复与在途取消分开；perf/非复位寄存器单列缺口 | 正确复位后状态空闲且新事务 source 从 0x11 开始；错误若悬留旧响应可区分 | 待实现（tests+checker） | active |
| WQ-SC-RESET-INFLIGHT | C 未完成或等待 ack 时异步复位 | 取消语义 open，单独 deferred，不把清空现象当证明 | 正确取决于复位取消合同；RTL 清零仅为观察 | 待确认后实现 | deferred |
| WQ-SC-PERF-EVENTS | 占用数 0..18、阈值边界、count==4、reset 前后 | perf 辅助观察且无独立合同，单独 deferred | 正确取决于独立 perf 合同；RTL 阈值/延迟仅为观察 | 待确认后实现 | deferred |

## 3. 类别 × 结果域矩阵

下表为行为类 × 结果域的高层视图；逐格的状态与理由以本文件 YAML `behavior_matrix` 为准。本阶段 `planned` 只表示计划，不代表 PASS；`gap` 表示独立判据或观察不足，需在关闭条件满足后补测；`na` 表示该结果域不适用；`out-of-domain` 表示由上层/协议/父层承接。

| 场景 ID | 正常完成 | 背压/多拍保持 | 边界/资源与身份 | 否定/忽略输入 | 复位 | 未确认判据/出域 |
|---|---|---|---|---|---|---|
| WQ-SC-REQ-HANDSHAKE | planned | planned | planned | planned | na（单列复位场景） | out-of-domain（req_ready_dup/Scala-only 字段） |
| WQ-SC-REQ-CAPACITY | planned | planned | planned | na | na | na |
| WQ-SC-ADDR-GRANULARITY | gap | na | gap | gap | na | gap（粒度 open） |
| WQ-SC-RESP-OPCODE | planned | na | planned | na | na | na |
| WQ-SC-RESP-PARAM-BOUNDARY | planned | na | planned | na | na | out-of-domain（D 其余字段） |
| WQ-SC-CHANNEL-SELECT | planned | na | planned | planned | na | na |
| WQ-SC-LIFECYCLE-ACK | planned | planned | planned | planned | na | out-of-domain（D 其余字段） |
| WQ-SC-LIFECYCLE-PROBE | planned | na | na | planned | na | na |
| WQ-SC-LIFECYCLE-HOLD | planned | planned | planned | planned | na | na |
| WQ-SC-LIFECYCLE-DACK-CHANNEL | gap | na | na | gap | na | gap（通道关联 open） |
| WQ-SC-MULTIBEAT-ORDER | planned | na | planned | na | na | na |
| WQ-SC-MULTIBEAT-STALL | planned | planned | na | planned | na | na |
| WQ-SC-ARB-LOCK | planned | planned | planned | na | na | na |
| WQ-SC-ARB-PRIORITY | gap | gap | gap | gap | na | gap（优先级/稳定性 open） |
| WQ-SC-MISS-BLOCK-GRANULARITY | gap | na | gap | gap | na | gap（粒度 open）+ out-of-domain（上游响应） |
| WQ-SC-RESET-RECOVER | planned | na | planned | na | planned | gap（perf/非复位寄存器/时序） |
| WQ-SC-RESET-INFLIGHT | gap | gap | gap | gap | gap | gap（取消语义 open） |
| WQ-SC-PERF-EVENTS | gap | na | gap | na | gap | gap（perf 合同缺失） |

## 4. 硬件事务场景与完成义务

以下按硬件事务描述 stimulus 与 completion：上游 MainPipe 在单元测试中由测试环境按 `io_req` 的 DecoupledIO 接口角色代驱，下游 C/D 侧同理；这里只描述 DUT 公开端口上的信号、前态、生效沿与接收端检查点，不使用测试 API 名代替信号，也不把上游整机行为当成本层观察。所有场景均为计划，未执行。

### 4.1 WQ-SC-REQ-HANDSHAKE（active，WQ-REQ-ACCEPT）

- 生产者与端口：上游 MainPipe 接口角色在 `io_req_valid=1` 时驱动 `io_req_bits_param`、`io_req_bits_voluntary`、`io_req_bits_hasData`、`io_req_bits_corrupt`、`io_req_bits_addr[47:0]`、`io_req_bits_data[511:0]`，并保持到握手；`io_req_ready=0` 时保持全部 payload 不变。
- 前态与生效条件：复位释放后所有条目空闲、无在途同地址请求；接受事件仅为上升沿 `io_req_valid && io_req_ready`。`io_req_ready` 是组合输出，不依赖 `io_req_valid`，但依赖 `io_req_bits_addr`。
- 接收端与检查沿：下游 C 接收端在 `io_mem_release_{0,1}_valid && io_mem_release_{0,1}_ready` 的上升沿采样 `bits_opcode/param/size/source/address/data/corrupt`；本场景检查 source 与最低空闲条目映射（0x11..0x22）以及字段与输入一致。
- 边界/历史：单条、连续两条不同地址、`io_req_valid=0` 空闲段、`ready=0` 多拍保持段。
- 完成义务：每个被接受请求观察到完整 C 响应（按 hasData 拍数），voluntary=1 时完成匹配 source 的 D ack；接受数与完成数逐身份对账；有限窗口内无多余响应。
- 独立 oracle：输入请求历史 + 设计规格 WQ-REQ-ACCEPT + 功能点 WQ-FP-001（inferred）；source 由独立最低空闲索引映射计算，不读取 DUT 内部状态。

### 4.2 WQ-SC-REQ-CAPACITY（active，WQ-REQ-ACCEPT）

- 生产者与端口：上游在连续上升沿通过 `io_req_valid && io_req_ready` 提交 18 条地址互不相同的请求，并保持占用（C 接收端 `ready=0` 或暂不提供 D ack）；随后保持第 19 条 `io_req_valid=1` 与稳定 payload 观察 `io_req_ready`；释放一个条目后再提交新请求。
- 前态与生效条件：复位释放后；18 个 release 条目；地址互不相同以避免未确认的冲突粒度混入；占用条件由 C/D 未完成维持。
- 接收端与检查沿：在两个 C 通道的 `io_mem_release_{0,1}_valid && ready` 上升沿读取 `bits_source`；核对 index 0..14（5-bit `io_id` 零扩展 0x11..0x1F）与 index 15..17（6-bit 0x20..0x22）的边界；核对 18 个 source 唯一且对应最低空闲索引。
- 边界/历史：满占用、第 19 条阻塞、释放后最低空闲复用、source 身份边界。
- 完成义务：18 条占用与释放逐 source 对账；第 19 条阻塞段无 C 响应；释放后新请求被接受并完成；所有接受最终有对应完成或按场景保持到结束。
- 独立 oracle：功能点文档的 18 个 release 条目 + 设计规格 source 映射（inferred）；独立占用表与最低空闲索引计算，不读取 DUT `state_*`。

### 4.3 WQ-SC-ADDR-GRANULARITY（deferred，WQ-ADDR-CONFLICT）

- 计划 stimulus：在途条目保存 48-bit 地址 A（`state!=s_invalid`）时，上游在 `io_req_bits_addr` 依次给出 A、同块不同偏移 A'（`bits[47:6]` 相同）、不同块 B，并在 `io_req_valid=0` 时改变 addr，观察组合 `io_req_ready`。
- 期望：待设计 owner 独立规格裁决 io.req 地址冲突粒度；文档未定义该粒度，RTL 对完整 48-bit 相等阻塞仅为实现观察；粒度确认前不定义 PASS/FAIL 期望。
- 关闭条件/承接方：设计 owner 用独立规格裁决完整 48-bit 地址 vs `addr[47:6]` 同块，并确认是否与 WQ-FP-005 的 miss 阻塞粒度一致；确认后补定向比较。当前保留 gap/deferred，不计验证信用。

### 4.4 WQ-SC-RESP-OPCODE（active，WQ-RESP-TYPE）

- 生产者与端口：上游分别提交 `io_req_bits_hasData`/`io_req_bits_voluntary` = (1,1)、(1,0)、(0,1)、(0,0) 四条合法请求，地址与数据可区分，`param` 取合法值；接受沿为上升沿 `io_req_valid && io_req_ready`。
- 前态与生效条件：复位释放后；经过数据装载拍后在 `io_mem_release_{0,1}_valid` 有效拍观察组合输出；仅 valid 拍字段有语义。
- 接收端与检查沿：C 接收端在 `io_mem_release_{0,1}_valid && ready` 的上升沿读取 `bits_opcode`，与独立映射 `{1'b1, voluntary, hasData}` 比较，期望分别为 7(ReleaseData)、5(ProbeAckData)、6(Release)、4(ProbeAck)。
- 完成义务：四条响应均在 C 握手沿完成比较；按 hasData 结清拍数（1 或 2）；voluntary=1 完成匹配 D ack，voluntary=0 不等待 ack；无多余响应。
- 独立 oracle：功能点 WQ-FP-002 的 opcode 映射表（inferred，与 RTL 输出分开记录）+ 输入 (hasData,voluntary) 历史；错误算法如把 param 编入 opcode、交换位序或把 5/6 互换可被区分。

### 4.5 WQ-SC-RESP-PARAM-BOUNDARY（active，WQ-RESP-TYPE）

- 生产者与端口：上游对四种 opcode 分别选择不同 `io_req_bits_param`（含 0、1、7 边界值）、`io_req_bits_corrupt=0/1`、48-bit `io_req_bits_addr`（含最高位/bit6/低位不同）和可区分 512-bit `io_req_bits_data`。
- 接收端与检查沿：C 握手沿比较 `bits_param == 输入 param`（与 opcode 无关）、`bits_corrupt == 输入 corrupt`、`bits_address == 输入 addr`（全 48-bit）、`bits_size == 3'h6`；idle 输出不作有效响应要求。
- 边界/历史：param=0/7、corrupt=0/1、地址高位/低位/bit6、size 固定 6；每条请求完成对应拍数。
- 完成义务：每条请求在 C 握手沿逐字段比较通过并结清；覆盖 param 边界、corrupt 两值、地址边界；无多余响应。
- 独立 oracle：功能点 WQ-FP-002 的字段透传与 size=6 规则（inferred）+ 输入字段历史；错误算法若固定 param=0、截断地址高位或改 size 可被区分。D 通道其余字段由父层/总线层承接（OBS-WQ-GRANT，out-of-domain）。

### 4.6 WQ-SC-CHANNEL-SELECT（active，WQ-CHANNEL）

- 生产者与端口：上游分别提交 `io_req_bits_addr[6]=0` 与 `=1` 的请求；随后同时保持在途两条不同地址请求（一条 bit6=0、一条 bit6=1），两个 C 接收端分别驱动 `io_mem_release_{0,1}_ready`。
- 前态与生效条件：通道由 alloc 时保存的 `req_addr[6]` 组合选择；C 响应只在选中通道出现 valid，另一通道该条目 valid 恒 0。
- 接收端与检查沿：在两个通道的 `io_mem_release_{0,1}_valid && ready` 上升沿采样 source/字段；核对 bit6=0 只在 `io_mem_release_0`、bit6=1 只在 `io_mem_release_1`；两通道可同时 valid 并各自独立握手；非选中通道无该 source。
- 完成义务：每条响应在期望通道完成并释放；并发段两通道各自全部结清，无跨通道重复/丢失。
- 独立 oracle：功能点 WQ-FP-003 的 addr[6] 通道映射（inferred）+ 输入 addr[6]/source 历史；错误算法若固定通道 0、忽略 bit6 或广播到两通道可被区分。

### 4.7 WQ-SC-LIFECYCLE-ACK（active，WQ-LIFECYCLE）

- 生产者与端口：上游接受 voluntary=1 请求（覆盖 hasData=0/1）；下游 C 接收端完成全部 beat 后，下游 D 接收端驱动 `io_mem_grant_ch_valid=1` 且 `io_mem_grant_ch_bits_source` 等于 C 响应 source；另构造错 source、`valid=0`、以及 C 未完成时提前 ack 的负例。
- 前态与生效条件：C 全部 beat 握手后条目进入等待 ack（s_release_resp）；D ack 仅在 `io_mem_grant_ch_valid && io_mem_grant_ch_ready` 的上升沿被接受；匹配条件为 `bits_source` 等于条目 id。
- 接收端与检查沿：D 接收端观察 `io_mem_grant_ch_ready` 仅在等待 ack 且 `valid && source` 匹配时为 1；C 未完成、错 source、valid=0 时应为 0。C 接收端观察 C 全部 beat 完成后该 source 不再出现新响应；释放后同 source/地址可复用且 `io_req_ready` 恢复。
- 时序：C 最后一拍握手沿后下一拍进入等待 ack；ack 握手沿后下一拍条目回 `s_invalid`；未提供 ack 时条目保持占用、C valid 撤销、grant_ready 在 state=resp 且 valid 匹配前为 0。
- 完成义务：每条 voluntary=1 请求完成全部 C beat、经历匹配 ack 握手并释放；负例 ack 不改变状态；最终无在途条目，同 source 不被重复释放。
- 独立 oracle：功能点 WQ-FP-004 的 C 完成→匹配 source ReleaseAck→释放规则（inferred）+ 输入历史；独立状态机跟踪 accepted/release_req/release_resp/released，不读取 DUT state。

### 4.8 WQ-SC-LIFECYCLE-PROBE（active，WQ-LIFECYCLE）

- 生产者与端口：上游接受 voluntary=0 请求（hasData=0/1，对应 ProbeAck/ProbeAckData）；下游 C 接收端完成全部 beat，全程不驱动任何 D ack。
- 前态与生效条件：C 最后一拍握手沿后下一拍条目直接释放回 s_invalid，不等待 D ack；`io_mem_grant_ch_ready` 对该 source 保持 0；`io_req_ready` 恢复。
- 接收端与检查沿：C 接收端核对响应完成；上游侧观察后续 `io_req_ready` 及新请求分配；D 接收端 ready 保持 0。
- 完成义务：每条 voluntary=0 请求完成 C 全部 beat 后立即释放并可复用；无 D ack 需求；有限窗口内无悬留响应。
- 独立 oracle：设计规格 WQ-LIFECYCLE 与功能点 WQ-FP-004（inferred；文档未明确 voluntary=0 是否等待 ack，按 inferred 标记待确认）+ 输入历史。

### 4.9 WQ-SC-LIFECYCLE-HOLD（active，WQ-LIFECYCLE）

- 生产者与端口：上游接受请求后，在 C 未完成（`io_mem_release_ch_ready=0` 或未到拍）以及 voluntary=1 等待 ack 期间不提供 ack；期间尝试提交新请求，待释放后再提交新请求；使用单条目在途或已锁定多拍，避免 OBS-WQ-C-STABLE 混入。
- 前态与生效条件：在途条目 `state!=s_invalid` 时保持占用；未完成/未 ack 前不得复用；本场景不把同地址 `io_req_ready` 阻塞粒度作为 expected（粒度见 WQ-SC-ADDR-GRANULARITY）。
- 接收端与检查沿：C 接收端在 valid 拍核对 source 与已接受 payload/address 保持不变；D 接收端核对 ack 前 grant_ready=0；释放后新请求的响应携带新字段且旧 source 不被并发占用。
- 完成义务：在途期间与释放后逐身份核对无重复/丢失；释放后新请求完整完成；最终无未结清条目。
- 独立 oracle：输入请求历史 + 设计规格 WQ-LIFECYCLE 禁止副作用（inferred）；独立跟踪在途身份集合，不读取内部 state。

### 4.10 WQ-SC-LIFECYCLE-DACK-CHANNEL（deferred，WQ-LIFECYCLE）

- 计划 stimulus：条目在 C 通道 0 完成并等待 ack 时，从 D 通道 1 驱动匹配 source 的 `io_mem_grant_1_valid`；反向从 C 通道 1 完成后由 D 通道 0 给匹配 source。
- 期望：D ack 通道关联义务未确认；RTL 只按 source 匹配、不检查 grant 通道与 C 发送通道一致；独立协议/设计 owner 未确认是否要求同通道，当前不定义 PASS/FAIL。
- 关闭条件/承接方：独立 TileLink/DCacheWrapper 通道关联合同或设计 owner 确认；确认后定义 expected 并补定向比较。当前保留 gap/deferred，不计验证信用。

### 4.11 WQ-SC-MULTIBEAT-ORDER（active，WQ-MULTIBEAT）

- 生产者与端口：上游接受 hasData=1 请求且 `io_req_bits_data[511:0]` 设置可区分低/高 256-bit 半区；另接受 hasData=0 请求；C 接收端始终 ready=1 按拍采样。
- 前态与生效条件：首拍 C valid 不在 alloc 同拍出现（经过数据装载拍后有效）；hasData=1 在两次 `io_mem_release_ch_valid && ready` 上升沿依次输出 `data[255:0]`、`data[511:256]`；hasData=0 在一次握手输出 `data=0`；最后一拍握手沿后下一拍 valid 撤销（无其他在途条目时）。
- 接收端与检查沿：C 接收端在每个握手上升沿采样 `bits_data`，按 source 合并 beats；核对两拍顺序/内容或单拍 data=0；核对 alloc 沿到首个 valid 沿的装载拍间隔与末拍撤销。
- 完成义务：hasData=1 恰好 2 拍且低/高半正确，hasData=0 恰好 1 拍 data=0；按 voluntary 完成/跳过 ack 并释放；无丢失/重复/错序。
- 独立 oracle：功能点 WQ-FP-002（64B=2×256-bit、data 输出规则）与设计规格 WQ-MULTIBEAT（inferred）+ 输入 data 历史；错误算法如先高后低、重复低半、hasData=0 输出非零、alloc 同拍首拍可被区分。

### 4.12 WQ-SC-MULTIBEAT-STALL（active，WQ-MULTIBEAT）

- 生产者与端口：上游接受 hasData=1 请求；C 接收端在第一拍前或两拍之间将 `io_mem_release_ch_ready=0` 保持多个上升沿后恢复 `ready=1`；单条目在途，期间上游保持请求相关输入稳定。
- 前态与生效条件：`ready=0` 期间 C valid 保持、payload/data 稳定、remain/beat 不推进；恢复后继续下一拍；最后一拍握手前不释放条目、不提前进入 D ack 等待（grant_ready=0）。
- 接收端与检查沿：C 接收端在 `valid=1 && ready=0` 的每个上升沿采样 payload 稳定性；在 `ready=1` 握手沿采样 data 顺序；观察释放/ack 时序。
- 完成义务：两拍最终全部握手且数据正确，无重复/丢失；释放或 ack 仅在最后一拍之后发生；场景结束后无在途条目。
- 独立 oracle：输入 data 历史 + 功能点 WQ-FP-002/WQ-FP-004（inferred）；错误算法若 ready=0 时丢拍/重复/提前释放/改变拍序可被区分。

### 4.13 WQ-SC-ARB-LOCK（active，WQ-ARB）

- 生产者与端口：同一 `addr[6]` 通道先后接受至少 2 个（建议 3 个）条目，其中至少两个 hasData=1；C 接收端在首拍握手后继续 ready=1；另一通道可选放条目观察独立并行。
- 前态与生效条件：每通道独立仲裁；hasData=1 首拍握手后锁定该 source，剩余 beat 在下一/后续握手沿继续，期间不切换到其他 source；hasData=0 单拍后不锁定。本场景不规定哪一条目优先。
- 接收端与检查沿：C 接收端按 source 记录 beat 序列，核对每个 hasData=1 source 的两拍连续（中间无其他 source 的 beat）、每 source 数据完整；两通道各自独立完成。
- 完成义务：所有在途条目完成 C（及必要 ack/释放）；逐 source 无交错、无丢失/重复；允许任一合法条目顺序（优先级见 deferred 的 WQ-SC-ARB-PRIORITY）。
- 独立 oracle：功能点 WQ-FP-002 两拍组成一行语义 + 设计规格 WQ-MULTIBEAT/WQ-ARB 锁定行为（inferred）；不读取内部 winner/state；不把最低索引顺序作为本场景 expected。

### 4.14 WQ-SC-ARB-PRIORITY（deferred，WQ-ARB）

- 计划 stimulus：多个条目同通道同时 valid，覆盖 index 0..17、单拍/多拍；构造首拍尚未握手时 `ready=0` 期间加入更低索引条目、以及长期背压/持续高负载观察公平性。
- 期望：待独立仲裁规格确认最低索引优先（0..17）、hasData=1 锁定范围、hasData=0 不锁定、`ready=0` 未锁定期间 winner 是否允许重仲裁/输出稳定性（OBS-WQ-C-STABLE）、公平性/超时；RTL TLArbiter.lowest 结构仅为实现观察。
- 关闭条件/承接方：设计 owner 提供独立仲裁优先级/公平性/多拍锁定与 ready 等待稳定性规格，并确认是否允许未锁定重仲裁；确认后补定向比较（含反转优先级的区分样本）。当前保留 gap/deferred，不计验证信用。

### 4.15 WQ-SC-MISS-BLOCK-GRANULARITY（deferred，WQ-MISS-BLOCK）

- 计划 stimulus：占用条目地址 A 时，4 路 `io_miss_req_conflict_check_i_valid/bits` 分别驱动同 48-bit 地址、同块不同偏移（`bits[47:6]` 相同）、不同块、`valid=0`；观察组合 `io_block_miss_req_i`；条目释放后重复；4 路独立组合。
- 期望：独立规格裁决前不定义 PASS/FAIL；功能点 WQ-FP-005 写同块 `addr[47:6]` 阻塞，RTL 对完整 48-bit 相等匹配；粒度冲突 open，仅记录现象。valid=0 与不同块放行、占用期间阻塞保持、释放后解除等待确认。
- 关闭条件/承接方：设计 owner 用独立规格裁决粒度并确认 valid 门控与释放解除语义；确认后定义 expected 并补定向比较。当前保留 gap/deferred，不计验证信用；上游如何响应阻塞由上层承接（out-of-domain）。

### 4.16 WQ-SC-RESET-RECOVER（active，WQ-RESET-RECOVER）

- 生产者与端口：系统复位源在空闲状态驱动 `reset=1` 异步置位，保持若干拍后释放（释放沿未同步）；释放后上游提交新请求；另覆盖完成事务后再复位并提交新请求。
- 前态与生效条件：`reset` 异步高有效；复位释放后 `io_req_ready=1`（无冲突）、`io_mem_release_{0,1}_valid=0`、`io_mem_grant_{0,1}_ready=0`、`io_block_miss_req_i=0`；新请求被接受且 source 从最低空闲 0x11 开始；复位期间组合 `io_req_ready` 可能为 1，但不作为接受事务。
- 接收端与检查沿：上游/下游在复位释放后观察上述输出电平；新请求 C 握手沿比较字段/source；有限窗口内核对无复位前悬留响应；perf 值仅记录、不作清零判据。
- 完成义务：复位后新请求完整完成并释放，无悬留响应；复位期间不发送事务；非复位寄存器残留与 perf 缺口保留。
- 独立 oracle：设计规格 WQ-RESET-RECOVER（inferred）+ 输入历史；独立复位模型只断言已推导的状态机与占用恢复，不把非复位寄存器残留或 perf 值作为清零判据。

### 4.17 WQ-SC-RESET-INFLIGHT（deferred，WQ-RESET-INFLIGHT）

- 计划 stimulus：条目处于 C 未完成（`valid=1/ready=0` 或部分 beat 已握手）或等待 D ack（s_release_resp）时，驱动 `reset=1` 异步置位并释放；观察复位前后 C valid/D ready/source 与后续新事务分配。
- 期望：取消语义 open：是否允许静默丢弃已接受请求、是否需要补发/取消回报、复位生效沿与释放时序均未确认；RTL 清零 state/remain/arbiter 仅为实现观察，不作为正确性证明。
- 关闭条件/承接方：用户/设计 owner 提供复位取消合同（是否允许丢弃、补发/取消规则、assert/deassert 时序）；确认后定义 expected 并补定向比较。当前保留 gap/deferred，不把清空现象计为通过。

### 4.18 WQ-SC-PERF-EVENTS（deferred，WQ-PERF）

- 计划 stimulus：接受请求并改变占用条目数覆盖 0..18，含阈值边界 3/4/5/9/10/13/14 与 count==4 空档；观察 reset 前后 `io_perf_0..4_value`（6-bit，仅 bit0 有效）。
- 期望：独立 perf 合同缺失前不定义 PASS/FAIL；RTL 显示 perf_0 为 `io_req_valid && io_req_ready` 事件、perf_1..4 按 perfValidCount 阈值分段、两级寄存延迟、无 reset 初值；均仅实现观察，不作为主功能判据。
- 关闭条件/承接方：设计 owner 提供 perf 事件定义、阈值边界（尤其 count==4）、段延迟与 reset/初值语义；确认后定义 expected 并补定向观察。当前保留 gap/deferred。

## 5. 独立 oracle、错误算法与成对控制

本阶段定义后续模型/checker 必须保持的独立性约束，不实现或运行模型。

- expected 必须来自输入请求历史、功能点合同与独立状态机/映射表；不得读取 DUT 内部 `state_*`、`remain`、`beatsLeft`、`req_addr`、`winner_*` 或直接从 DUT 输出反推。
- 身份：source 由接受顺序/最低空闲条目索引计算，不按返回值倒推；同一 source 在释放前不得被第二个在途事务占用。
- 粒度：地址 48-bit 全宽透传；请求冲突与 miss 阻塞粒度分别保持 open，不得用整体块号或物理槽号代替；确认后同步更新 expected。
- 单位：data 512-bit 行 → 2×256-bit beat（低半先、高半后）；`size=6` 表示 64B；hasData=0 单拍 data=0。
- 代表性错误算法（后续模型自检/成对控制使用）：opcode 依赖 param 或交换 voluntary/hasData；data 半区交换/重复/非零；固定通道 0 或广播；按错 source/valid=0/提前 ack 释放；按最高索引分配 source；按块号而非完整地址判断冲突；复位清空所有寄存器（含 perf）。
- 成对控制：对同一合法刺激，分别用正确算法与上述错误算法计算 expected，要求独立检查拒绝错误算法；翻转读数只能证明受检路径，不证明 RTL mutation coverage。当前只登记计划，未执行。

### 5.1 事务 API 阶段划分与可观察条件

- `env.issue(request)`（发射/issue）：校验负载并把合法请求驱动到 io_req valid/payload；不推进时钟、不产生接受。可观察条件为 `env.pending_issued` 非空且 `checker.accepted_count` 未变；测试不直接写物理引脚。
- `env.accept(timeout_cycles)`（接受/accept）：只通过共享 Execution 的单一时钟推进等待，接受事件为上升沿 `io_req_valid && io_req_ready`；接受时 checker 按最低空闲条目分配 source，随后撤销 payload。超时抛错并保留 pending offer，由 finish 报告未接受，不伪造接受；测试不在 Execution 内另装 Step。
- `env.next_release_response` / `env.next_grant_ack`（响应/response）：只返回 checker 在 C/D 握手上升沿完成字段与生命周期比较后记录的事件（cycle_index、channel、source、beat_index、final_beat、字段），不读取 idle 电平、不合成响应；`env.wait_for_ack_waiter` 等待已接受条目进入等待 D ack 的可观察状态。
- `env.finish(timeout_cycles, observe_cycles)`（结束/finish）：有界等待在途义务归零并核对 accepted==completed 且无未接受 offer；不自动复位、清空或补响应。
- 测试侧仅调用上述事务 API；物理引脚驱动与采样由 env driver/monitor 唯一持有，时钟推进由 env.step_cycle/advance 统一实现。

### 5.2 最小合法事务与独立判据

以下固定最小事务由 `transactions.py` 提供，expected 仅由输入字段与 inferred 映射表（WQ-FP-001..004）计算，不读取 DUT 输出或内部 state；可在可选模型阶段关闭时承担后续基础 API 测试的独立判据。

| 事务 ID | 输入字段 | 独立 expected |
|---|---|---|
| WQ-MIN-PROBE | param=0, voluntary=0, hasData=0, corrupt=0, addr=0x1000, data=0 | source=0x11（空态最低空闲 index 0），channel=0（addr[6]=0），opcode=4（ProbeAck），size=6，address=0x1000，corrupt=0，单拍 data=0，无 D ack 义务，完成后释放条目 |
| WQ-MIN-RELEASE-DATA | param=7, voluntary=1, hasData=1, corrupt=1, addr=0x0040, low=(1<<255)|0x1234, high=(1<<254)|0xABCD, data=(high<<256)|low | source=0x11（空态最低空闲），channel=1（addr[6]=1），opcode=7（ReleaseData），size=6，param=7，address=0x0040，corrupt=1，两拍依次 data[255:0]=low、data[511:256]=high，需匹配 source 的 D ReleaseAck 握手后释放 |

- 判据实现：`transactions.expected_release_fields`、`expected_release_stream` 与 `requires_grant_ack` 为唯一独立 expected 来源，checker 与自检共用；用例在 C 握手事件逐 beat 比较并在 finish 核对 completion。
- 输入合法域与错误边界：`validate_payload` 与 `WritebackRequest` 拒绝缺失字段、未知字段、越界或非整数字段并抛出 `TransactionFieldError`，不以默认零补齐。
- 本阶段只确定 API 与最小合法事务判据，不运行未实现的功能模板；基础 API 功能用例与场景执行留待后续阶段，未运行行为不标记 PASS。

## 6. 覆盖组与后续实现映射

- `writeback_queue.release`：响应类型（ReleaseData/Release/ProbeAck/ProbeAckData）、通道 0/1、voluntary 0/1；计划由 WQ-SC-RESP-OPCODE、WQ-SC-RESP-PARAM-BOUNDARY、WQ-SC-CHANNEL-SELECT 与 WQ-SC-LIFECYCLE-PROBE 提供行为比较后的采样。
- `writeback_queue.ack`：释放完成/未完成；计划由 WQ-SC-LIFECYCLE-ACK、WQ-SC-LIFECYCLE-PROBE、WQ-SC-LIFECYCLE-HOLD 提供；错 source/valid=0/提前 ack 作为未完成结果域。
- `writeback_queue.block`：同块阻塞/其他块放行；受 WQ-MISS-BLOCK 粒度 open 影响，确认前只作为待裁决观察，不得把 RTL 当前行为当作已确认 expected 或据此宣称覆盖达标。
- 覆盖 bin 仅在行为比较成功后采样；行/分支/toggle 为后续原生覆盖审阅输入，不单一追求 100%，不得靠删 bin、降低 goal 或扩大排除取得绿色。
- 后续 tests 使用 `@pytest.mark.scenario("<场景 ID>")` 关联本文件场景；标签只声明关联，真实比较与完成性由环境和用例执行。新增类别/结果域时同步 coverage 与 tests 一致性自检。

## 7. 残余、未分类项与退出义务

- 保持 gap/deferred 的残余：
  - WQ-ADDR-CONFLICT 粒度（WQ-SC-ADDR-GRANULARITY）：文档未定义 io.req 冲突粒度，RTL 完整 48-bit 相等仅为观察；需设计 owner 独立规格裁决。
  - WQ-MISS-BLOCK 粒度（WQ-SC-MISS-BLOCK-GRANULARITY）：文档 `addr[47:6]` 同块与 RTL 完整 48-bit 冲突；需设计 owner 裁决。
  - WQ-RESET-INFLIGHT 取消语义（WQ-SC-RESET-INFLIGHT）：是否允许静默丢弃/补发/取消回报及复位时序未确认；需用户/设计 owner 提供合同。
  - WQ-ARB 优先级与稳定性（WQ-SC-ARB-PRIORITY）：最低索引优先、公平性、未锁定重仲裁与 C payload 稳定性（OBS-WQ-C-STABLE）仅由 RTL 推断；需独立仲裁/TileLink 合同。
  - WQ-PERF（WQ-SC-PERF-EVENTS）：阈值边界（count==4 空档）、两级寄存延迟与无 reset 初值仅由 RTL 推断；需设计 owner 提供独立 perf 合同。
  - WQ-LIFECYCLE D ack 通道关联（WQ-SC-LIFECYCLE-DACK-CHANNEL）：RTL 只按 source 匹配；需独立协议/设计 owner 确认是否要求同通道。
  - WQ-RESET-RECOVER 内 perf 初值、非复位 data/req/paddr 寄存器残留与 assert/deassert 时序合同仍为 gap；不作为清零判据。
  - 出域项：D 通道其余字段（OBS-WQ-GRANT）由父层/总线层承接；上游对 miss 阻塞的响应由 MainPipe/LoadPipe/StorePipe/MissQueue 承接；`req_ready_dup` 本配置不存在（OBS-WQ-REQREADYDUP）；Scala-only `dirty`/`delay_release`/`miss_id` 未导出；内部状态不可直接观察。
- 未分类项：除上述出域项外无未分类输入/字段/历史；新增类别或结果域前必须先分类并同步本文件、coverage 与 tests 自检，不得放入“其他”兜底。
- 退出义务：全部 active 场景需在后续实现阶段有测试入口、合法刺激、独立 expected、实际比较和 completion，并在真实运行中逐身份结清；deferred/gap 项保持未证明，确认前不得标 PASS；不得为追覆盖率扩大非法激励或删除难验行为。本阶段未运行 DUT，本文件不包含任何已执行结论。

```yaml
kind: verification
dut: WritebackQueue
behavior_matrix:
- scenario: WQ-SC-REQ-HANDSHAKE
  outcome: 正常完成：valid&&ready 接受并按最低空闲条目分配 source
  status: planned
- scenario: WQ-SC-REQ-HANDSHAKE
  outcome: 背压保持：ready=0 期间 payload 稳定且不接受
  status: planned
- scenario: WQ-SC-REQ-HANDSHAKE
  outcome: 否定输入：valid=0 不分配条目且无响应
  status: planned
- scenario: WQ-SC-REQ-HANDSHAKE
  outcome: 复位域：本场景不施加复位
  status: na
  reason: 复位与恢复由 WQ-SC-RESET-RECOVER 单列；本场景只定义正常接受/背压/空闲历史。
- scenario: WQ-SC-REQ-HANDSHAKE
  outcome: req_ready_dup 重复 ready 输出
  status: out-of-domain
  reason: 本配置生成顶层无 io_req_ready_dup 端口（推测 nDupWbReady=0），功能点未要求该字段（OBS-WQ-REQREADYDUP）；由父层配置/后续生成版本承接。
- scenario: WQ-SC-REQ-HANDSHAKE
  outcome: Scala-only dirty/delay_release/miss_id 字段
  status: out-of-domain
  reason: 生成顶层未导出这些输入，不属本次可验证接口；若后续生成版本导出应新增 requirement。
- scenario: WQ-SC-REQ-CAPACITY
  outcome: 资源边界：18 条目满占用、第 19 请求 ready=0
  status: planned
- scenario: WQ-SC-REQ-CAPACITY
  outcome: 身份边界：source 0x11..0x22 与 index 14/15 的 5-bit→6-bit 边界
  status: planned
- scenario: WQ-SC-REQ-CAPACITY
  outcome: 释放后复用：最低空闲条目与 source 重新分配
  status: planned
- scenario: WQ-SC-REQ-CAPACITY
  outcome: 背压保持：占用期间 C ready=0 不推进
  status: planned
- scenario: WQ-SC-ADDR-GRANULARITY
  outcome: 同 48-bit 地址阻塞
  status: gap
  reason: WQ-ADDR-CONFLICT 粒度 open：文档未定义 io.req 冲突粒度，RTL 完整 48-bit 相等仅为观察；关闭条件为设计 owner 用独立规格裁决，承接方设计 owner。
- scenario: WQ-SC-ADDR-GRANULARITY
  outcome: 同块不同偏移放行/阻塞
  status: gap
  reason: WQ-ADDR-CONFLICT 粒度 open：文档未定义 io.req 冲突粒度，RTL 完整 48-bit 相等仅为观察；关闭条件为设计 owner 用独立规格裁决，承接方设计 owner。
- scenario: WQ-SC-ADDR-GRANULARITY
  outcome: 不同块放行
  status: gap
  reason: WQ-ADDR-CONFLICT 粒度 open：文档未定义 io.req 冲突粒度，RTL 完整 48-bit 相等仅为观察；关闭条件为设计 owner 用独立规格裁决，承接方设计 owner。
- scenario: WQ-SC-ADDR-GRANULARITY
  outcome: valid=0 时地址驱动的组合 ready 变化
  status: gap
  reason: WQ-ADDR-CONFLICT 粒度 open：文档未定义 io.req 冲突粒度，RTL 完整 48-bit 相等仅为观察；关闭条件为设计 owner 用独立规格裁决，承接方设计 owner。
- scenario: WQ-SC-ADDR-GRANULARITY
  outcome: 条目释放后冲突解除
  status: gap
  reason: WQ-ADDR-CONFLICT 粒度 open：文档未定义 io.req 冲突粒度，RTL 完整 48-bit 相等仅为观察；关闭条件为设计 owner 用独立规格裁决，承接方设计 owner。
- scenario: WQ-SC-RESP-OPCODE
  outcome: 正常完成：ReleaseData (hasData=1,voluntary=1) opcode=7
  status: planned
- scenario: WQ-SC-RESP-OPCODE
  outcome: 正常完成：ProbeAckData (hasData=1,voluntary=0) opcode=5
  status: planned
- scenario: WQ-SC-RESP-OPCODE
  outcome: 正常完成：Release (hasData=0,voluntary=1) opcode=6
  status: planned
- scenario: WQ-SC-RESP-OPCODE
  outcome: 正常完成：ProbeAck (hasData=0,voluntary=0) opcode=4
  status: planned
- scenario: WQ-SC-RESP-OPCODE
  outcome: 复位域：本场景不施加复位
  status: na
  reason: 复位恢复由 WQ-SC-RESET-RECOVER 单列；本场景只定义响应编码结果域。
- scenario: WQ-SC-RESP-PARAM-BOUNDARY
  outcome: 正常完成：param 任意 3-bit（0/1/7 边界）与 opcode 无关透传
  status: planned
- scenario: WQ-SC-RESP-PARAM-BOUNDARY
  outcome: 正常完成：corrupt 0/1 与 48-bit address 全宽透传
  status: planned
- scenario: WQ-SC-RESP-PARAM-BOUNDARY
  outcome: 正常完成：size=6（valid 拍），idle 0 不作有效要求
  status: planned
- scenario: WQ-SC-RESP-PARAM-BOUNDARY
  outcome: D 通道其余字段（opcode/param/size/data 等）
  status: out-of-domain
  reason: 本 DUT 未导出且不读取这些字段，由父层 DCacheWrapper/总线层承接（OBS-WQ-GRANT）。
- scenario: WQ-SC-CHANNEL-SELECT
  outcome: 正常完成：addr[6]=0 仅在通道 0 响应
  status: planned
- scenario: WQ-SC-CHANNEL-SELECT
  outcome: 正常完成：addr[6]=1 仅在通道 1 响应
  status: planned
- scenario: WQ-SC-CHANNEL-SELECT
  outcome: 边界并发：两通道同时存在不同条目响应
  status: planned
- scenario: WQ-SC-CHANNEL-SELECT
  outcome: 否定输入：非选中通道无该条目响应
  status: planned
- scenario: WQ-SC-CHANNEL-SELECT
  outcome: 复位域：本场景不施加复位
  status: na
  reason: 复位恢复由 WQ-SC-RESET-RECOVER 单列；本场景只定义通道选择与并发结果域。
- scenario: WQ-SC-LIFECYCLE-ACK
  outcome: 正常完成：voluntary=1 C 完成后匹配 source D ack 才释放
  status: planned
- scenario: WQ-SC-LIFECYCLE-ACK
  outcome: 背压保持：C 未完成或 ack 未到期间保持占用且不提前释放
  status: planned
- scenario: WQ-SC-LIFECYCLE-ACK
  outcome: 否定输入：错 source/valid=0/C 未完成提前 ack 被忽略（grant_ready=0）
  status: planned
- scenario: WQ-SC-LIFECYCLE-ACK
  outcome: 释放时序：ack 握手沿后下一拍释放并恢复 ready
  status: planned
- scenario: WQ-SC-LIFECYCLE-ACK
  outcome: D 通道其余字段（opcode/param/size/data 等）
  status: out-of-domain
  reason: 本 DUT 只读 valid/source；其余 D 字段由父层/总线层承接（OBS-WQ-GRANT）。
- scenario: WQ-SC-LIFECYCLE-PROBE
  outcome: 正常完成：voluntary=0 C 完成后直接释放、不等待 D ack
  status: planned
- scenario: WQ-SC-LIFECYCLE-PROBE
  outcome: 否定输入：voluntary=0 后 grant_ready 保持 0，无悬留 ack 义务
  status: planned
- scenario: WQ-SC-LIFECYCLE-HOLD
  outcome: 正常完成：在途未完成/未 ack 前条目不复用且身份/字段保持
  status: planned
- scenario: WQ-SC-LIFECYCLE-HOLD
  outcome: 边界复用：释放后重新分配最低空闲条目并携带新请求字段
  status: planned
- scenario: WQ-SC-LIFECYCLE-DACK-CHANNEL
  outcome: 跨通道 D ack（grant 通道与 C 发送通道不一致）
  status: gap
  reason: D ack 通道关联义务未确认：RTL 仅按 source 匹配、不检查通道一致性；关闭条件为独立 TileLink/DCacheWrapper 合同或设计 owner 确认，承接方设计 owner/协议负责人。
- scenario: WQ-SC-MULTIBEAT-ORDER
  outcome: 正常完成：hasData=1 两拍先低半 data[255:0] 后高半 data[511:256]
  status: planned
- scenario: WQ-SC-MULTIBEAT-ORDER
  outcome: 正常完成：hasData=0 单拍 data=0
  status: planned
- scenario: WQ-SC-MULTIBEAT-ORDER
  outcome: 边界时序：首拍不在 alloc 同拍（经装载拍）；末拍握手后下一拍 valid 撤销
  status: planned
- scenario: WQ-SC-MULTIBEAT-ORDER
  outcome: 复位域：本场景不施加复位
  status: na
  reason: 复位恢复由 WQ-SC-RESET-RECOVER 单列；本场景只定义拍序/数据/首拍延迟。
- scenario: WQ-SC-MULTIBEAT-STALL
  outcome: 背压保持：ready=0 多拍不丢拍/不重复且 payload 稳定
  status: planned
- scenario: WQ-SC-MULTIBEAT-STALL
  outcome: 完成边界：最后一拍握手前不释放/不进入 ack 等待
  status: planned
- scenario: WQ-SC-ARB-LOCK
  outcome: 正常完成：同通道多条目 hasData=1 首拍后锁定 source，不交错 beat
  status: planned
- scenario: WQ-SC-ARB-LOCK
  outcome: 正常完成：多条目逐 source 数据完整、无丢失/重复
  status: planned
- scenario: WQ-SC-ARB-LOCK
  outcome: 边界并发：两通道独立仲裁并并发完成
  status: planned
- scenario: WQ-SC-ARB-LOCK
  outcome: 复位域：本场景不施加复位
  status: na
  reason: 复位恢复由 WQ-SC-RESET-RECOVER 单列；本场景只定义多条目锁定与数据完整性。
- scenario: WQ-SC-ARB-PRIORITY
  outcome: 最低索引优先（index 0..17）
  status: gap
  reason: 仅由 RTL TLArbiter.lowest 推断，无独立仲裁规格（WQ-ARB basis=inferred）；关闭条件为设计 owner 提供独立仲裁规格，承接方设计 owner。
- scenario: WQ-SC-ARB-PRIORITY
  outcome: ready=0 未锁定期间更低索引出现时的重仲裁与输出稳定性
  status: gap
  reason: OBS-WQ-C-STABLE inferred/open：TileLink C 稳定性条款未提供；关闭条件为独立协议/设计 owner 确认，承接方协议负责人/设计 owner。
- scenario: WQ-SC-ARB-PRIORITY
  outcome: hasData=0 单拍不锁定与公平性/饥饿
  status: gap
  reason: 锁定范围与公平性/超时仅由 RTL 推断，无独立仲裁规格；关闭条件为设计 owner 确认，承接方设计 owner。
- scenario: WQ-SC-MISS-BLOCK-GRANULARITY
  outcome: 同 48-bit 地址阻塞
  status: gap
  reason: WQ-MISS-BLOCK 粒度冲突 open：文档 WQ-FP-005 写同块 addr[47:6]，RTL 比较完整 48-bit 地址；关闭条件为设计 owner 用独立规格裁决并确认 valid 门控/释放解除，承接方设计
    owner。
- scenario: WQ-SC-MISS-BLOCK-GRANULARITY
  outcome: 同块不同偏移阻塞/放行
  status: gap
  reason: WQ-MISS-BLOCK 粒度冲突 open：文档 WQ-FP-005 写同块 addr[47:6]，RTL 比较完整 48-bit 地址；关闭条件为设计 owner 用独立规格裁决并确认 valid 门控/释放解除，承接方设计
    owner。
- scenario: WQ-SC-MISS-BLOCK-GRANULARITY
  outcome: 不同块放行
  status: gap
  reason: WQ-MISS-BLOCK 粒度冲突 open：文档 WQ-FP-005 写同块 addr[47:6]，RTL 比较完整 48-bit 地址；关闭条件为设计 owner 用独立规格裁决并确认 valid 门控/释放解除，承接方设计
    owner。
- scenario: WQ-SC-MISS-BLOCK-GRANULARITY
  outcome: valid=0 放行与 4 路独立性
  status: gap
  reason: WQ-MISS-BLOCK 粒度冲突 open：文档 WQ-FP-005 写同块 addr[47:6]，RTL 比较完整 48-bit 地址；关闭条件为设计 owner 用独立规格裁决并确认 valid 门控/释放解除，承接方设计
    owner。
- scenario: WQ-SC-MISS-BLOCK-GRANULARITY
  outcome: C 完成并 ack 后阻塞解除
  status: gap
  reason: WQ-MISS-BLOCK 粒度冲突 open：文档 WQ-FP-005 写同块 addr[47:6]，RTL 比较完整 48-bit 地址；关闭条件为设计 owner 用独立规格裁决并确认 valid 门控/释放解除，承接方设计
    owner。
- scenario: WQ-SC-MISS-BLOCK-GRANULARITY
  outcome: 上游如何响应阻塞
  status: out-of-domain
  reason: 本层只输出组合阻塞电平，上游 MainPipe/LoadPipe/StorePipe/MissQueue 的响应由上层承接（DCacheWrapper.scala#L1595-L1609）。
- scenario: WQ-SC-RESET-RECOVER
  outcome: 复位恢复：空闲复位释放后 ready=1、C valid=0、grant ready=0、block_miss_req=0
  status: planned
- scenario: WQ-SC-RESET-RECOVER
  outcome: 复位后新事务：可接受、source 从 0x11 开始且无悬留响应
  status: planned
- scenario: WQ-SC-RESET-RECOVER
  outcome: perf 复位初值
  status: gap
  reason: perf 寄存器不在异步复位分支，无 reset/初值合同（OBS-WQ-PERF-REG）；关闭条件为设计 owner 提供 perf 复位合同，承接方设计 owner；当前不作为清零判据。
- scenario: WQ-SC-RESET-RECOVER
  outcome: 非复位 data/req/paddr 寄存器残留与复位时序合同
  status: gap
  reason: 无独立复位覆盖范围与 assert/deassert 时序合同（OBS-WQ-RESET-REGS）；关闭条件为用户/设计 owner 提供复位合同，承接方用户/设计 owner。
- scenario: WQ-SC-RESET-INFLIGHT
  outcome: C 未完成时异步复位
  status: gap
  reason: WQ-RESET-INFLIGHT 取消语义 open：是否允许静默丢弃已接受请求、补发/取消回报及复位生效/释放时序未确认；关闭条件为用户/设计 owner 提供复位取消合同，承接方用户/设计 owner。
- scenario: WQ-SC-RESET-INFLIGHT
  outcome: 等待 D ack 时异步复位
  status: gap
  reason: WQ-RESET-INFLIGHT 取消语义 open：是否允许静默丢弃已接受请求、补发/取消回报及复位生效/释放时序未确认；关闭条件为用户/设计 owner 提供复位取消合同，承接方用户/设计 owner。
- scenario: WQ-SC-RESET-INFLIGHT
  outcome: 复位后新事务与旧事务残留/可观察后果
  status: gap
  reason: WQ-RESET-INFLIGHT 取消语义 open：是否允许静默丢弃已接受请求、补发/取消回报及复位生效/释放时序未确认；关闭条件为用户/设计 owner 提供复位取消合同，承接方用户/设计 owner。
- scenario: WQ-SC-PERF-EVENTS
  outcome: perf_0 请求接受事件（两级寄存延迟）
  status: gap
  reason: WQ-PERF 独立判据缺失：阈值边界（count==4 不落入任何 bin）、两级寄存延迟与无 reset 初值仅由 RTL 推断；关闭条件为设计 owner 提供独立 perf 事件与复位合同，承接方设计 owner。
- scenario: WQ-SC-PERF-EVENTS
  outcome: perf_1..4 占用阈值分段（<4、5..9、10..13、14..18）
  status: gap
  reason: WQ-PERF 独立判据缺失：阈值边界（count==4 不落入任何 bin）、两级寄存延迟与无 reset 初值仅由 RTL 推断；关闭条件为设计 owner 提供独立 perf 事件与复位合同，承接方设计 owner。
- scenario: WQ-SC-PERF-EVENTS
  outcome: count==4 不落入任何 bin 空档
  status: gap
  reason: WQ-PERF 独立判据缺失：阈值边界（count==4 不落入任何 bin）、两级寄存延迟与无 reset 初值仅由 RTL 推断；关闭条件为设计 owner 提供独立 perf 事件与复位合同，承接方设计 owner。
- scenario: WQ-SC-PERF-EVENTS
  outcome: reset/初值语义
  status: gap
  reason: WQ-PERF 独立判据缺失：阈值边界（count==4 不落入任何 bin）、两级寄存延迟与无 reset 初值仅由 RTL 推断；关闭条件为设计 owner 提供独立 perf 事件与复位合同，承接方设计 owner。
scenarios:
- id: WQ-SC-REQ-HANDSHAKE
  requirement: WQ-REQ-ACCEPT
  stimulus: 复位释放后，上游 MainPipe 接口角色在 io_req_valid=1 时驱动稳定的 io_req_bits_param/voluntary/hasData/corrupt/addr/data，仅在上升沿 io_req_valid&&io_req_ready
    时记为接受；构造 ready=0 期间保持全部 payload 的背压段，以及 io_req_valid=0 的空闲段；请求使用互不相同地址。
  expected: 仅握手沿接受并分配最低空闲条目；随后 C 响应 source 按条目索引映射 0x11..0x22，字段与输入一致；ready=0 期间不接受、不改变占用且不产生 C 响应；valid=0 不产生分配或响应；被接受请求的
    C 拍数符合 hasData，voluntary=1 时在匹配 source 的 D ack 后释放。
  oracle: 输入请求历史记录 + 设计规格 WQ-REQ-ACCEPT + 功能点 WQ-FP-001（inferred）；source 由独立最低空闲索引映射计算，不读取 DUT 内部状态
  completion: 每个被接受请求观察到完整 C 响应并在需要时完成匹配 D ack，全部结清；有限观察窗口内无多余响应；接受数与完成数逐身份对账一致。
  status: active
- id: WQ-SC-REQ-CAPACITY
  requirement: WQ-REQ-ACCEPT
  stimulus: 复位释放后上游连续在上升沿 io_req_valid&&io_req_ready 提交 18 条地址互不相同的请求并保持条目占用（C 通道 ready=0 或暂不提供 D ack）；随后保持第 19 条请求 io_req_valid=1
    与稳定 payload 观察 io_req_ready；再完成或释放一个条目后重新提交新请求。
  expected: 18 条均被接受且 source 覆盖 0x11..0x22（index 0..14 为 5-bit 零扩展 0x11..0x1F，index 15..17 为 6-bit 0x20..0x22），source 唯一且对应最低空闲索引；第
    19 条在无空闲条目时 io_req_ready=0 且不被接受；释放后新请求被接受并复用释放出的最低空闲 source，旧条目不再产生响应。
  oracle: 功能点文档的 18 个 release 条目 + 设计规格 source 映射规则（inferred）；独立维护占用表与最低空闲索引，不读取 DUT state
  completion: 18 条占用与释放逐 source 对账，第 19 条阻塞段无 C 响应；释放后新请求完成并结清；所有接受最终有对应完成或按场景保持到结束。
  status: active
- id: WQ-SC-ADDR-GRANULARITY
  requirement: WQ-ADDR-CONFLICT
  stimulus: 在途条目保存 48-bit 地址 A（state!=s_invalid）时，上游在 io_req_bits_addr 依次给出 A、同块不同偏移 A'（bits[47:6] 相同）、不同块 B，并在 io_req_valid=0
    时改变 addr 观察组合 io_req_ready。
  expected: 待独立规格裁决 io.req 地址冲突粒度：文档未定义该粒度，RTL 对完整 48-bit 相等阻塞；在粒度确认前不定义 PASS/FAIL 期望，仅记录组合 ready 现象。
  oracle: 独立设计规格缺失（WQ-ADDR-CONFLICT basis=open）；功能点 WQ-FP-001/WQ-FP-005 未定义 io.req 冲突粒度；RTL 比较仅为实现观察
  completion: 设计 owner 确认粒度并补充独立 expected 后，才能执行定向比较并关闭；当前保留为 gap/deferred，不计验证信用。
  status: deferred
  reason: WQ-ADDR-CONFLICT 粒度 open：文档未定义 io.req 冲突粒度，RTL 完整 48-bit 相等只是实现观察；关闭条件为设计 owner 用独立规格裁决粒度，承接方设计 owner；当前不扩大非法激励、不判
    PASS/FAIL。
- id: WQ-SC-RESP-OPCODE
  requirement: WQ-RESP-TYPE
  stimulus: 复位释放后上游分别提交 (hasData,voluntary)=(1,1)、(1,0)、(0,1)、(0,0) 四条合法请求，地址与数据可区分；接受沿为上升沿 io_req_valid&&io_req_ready，在 C
    有效拍观察响应。
  expected: C 握手沿 bits_opcode 分别为 7(ReleaseData)、5(ProbeAckData)、6(Release)、4(ProbeAck)，等于独立映射 {1'b1,voluntary,hasData}；仅
    valid 拍有语义；每条完成对应拍数（hasData=1 两拍、hasData=0 一拍），voluntary=1 等待匹配 D ack，voluntary=0 不等待。
  oracle: 功能点 WQ-FP-002 的 opcode 映射表（inferred，与 RTL 输出分开记录）+ 输入 (hasData,voluntary) 历史；错误算法如把 param 编入 opcode、交换位序或把 5/6 互换可被区分
  completion: 四条响应均在其 C 握手沿完成比较，按 hasData 结清拍数并按 voluntary 完成或跳过 ack，无多余响应。
  status: active
- id: WQ-SC-RESP-PARAM-BOUNDARY
  requirement: WQ-RESP-TYPE
  stimulus: 上游对四种 opcode 分别选择不同 io_req_bits_param（含 0、1、7 等边界值）、corrupt=0/1、48-bit addr（含最高位/bit6/低位不同）、可区分 512-bit data；接受后在
    C valid 拍采样输出字段。
  expected: C 握手沿 bits_param 等于输入 param 且与 opcode 无关；bits_corrupt 等于输入 corrupt；bits_address 等于输入 48-bit addr 全宽；bits_size=3'h6；source
    为条目 id；idle 时输出字段不作有效响应要求（size=0 仅作 idle 现象）。
  oracle: 功能点 WQ-FP-002 的字段透传与 size=6 规则（inferred）+ 输入字段历史；错误算法若固定 param=0、截断地址高位或把 size 写成其他值会被区分
  completion: 每条请求在 C 握手沿逐字段比较通过并结清；覆盖 param 边界、corrupt 两值、地址边界，无多余响应。
  status: active
- id: WQ-SC-CHANNEL-SELECT
  requirement: WQ-CHANNEL
  stimulus: 上游分别提交 addr[6]=0 与 addr[6]=1 的请求；随后同时保持在途两条不同地址请求（一条 bit6=0、一条 bit6=1），两个 C 接收端分别给出 ready。
  expected: addr[6]=0 的条目只在 io_mem_release_0 出现 valid/响应，addr[6]=1 只在 io_mem_release_1；非选中通道该条目 valid 恒 0；两通道可同时有效并各自独立握手完成，无跨通道重复/丢失。
  oracle: 功能点 WQ-FP-003 的 addr[6] 通道映射（inferred）+ 输入 addr[6]/source 历史；错误算法若固定通道 0、忽略 bit6 或广播到两通道会被区分
  completion: 每条响应在期望通道完成并释放；并发段两通道各自全部结清，非选中通道无该 source 响应。
  status: active
- id: WQ-SC-LIFECYCLE-ACK
  requirement: WQ-LIFECYCLE
  stimulus: 上游接受 voluntary=1 请求（覆盖 hasData=0/1）；下游 C 接收端完成全部 beat 后，下游 D 接收端驱动 io_mem_grant_ch_valid=1 且 bits_source 为 C 响应
    source；另构造错 source、valid=0、以及 C 未完成时提前 ack 的负例。
  expected: C 全部 beat 完成后条目等待匹配 source 的 D ack；仅在 io_mem_grant_ch_valid&&io_mem_grant_ch_ready 上升沿接受 ack；错 source/valid=0/提前
    ack 时 grant_ready=0 且条目不释放；ack 握手沿后下一拍条目释放，后续可复用该 source/地址，io_req_ready 恢复；释放前 C 不再产生该 source 新响应。
  oracle: 功能点 WQ-FP-004 的 C 完成→匹配 source ReleaseAck→释放规则（inferred）+ 输入历史；独立状态机跟踪 accepted/release_req/release_resp/released，不读取
    DUT state
  completion: 每条 voluntary=1 请求完成全部 C beat、经历匹配 ack 握手并释放；负例 ack 不改变状态；最终无在途条目，同 source 不被重复释放。
  status: active
- id: WQ-SC-LIFECYCLE-PROBE
  requirement: WQ-LIFECYCLE
  stimulus: 上游接受 voluntary=0 请求（hasData=0/1，对应 ProbeAck/ProbeAckData）；下游 C 接收端完成全部 beat，全程不驱动任何 D ack。
  expected: C 最后一拍握手沿后下一拍条目直接释放回 s_invalid，不等待 D ack；io_mem_grant_ch_ready 对该 source 保持 0；io_req_ready 恢复且可重新接受请求；无悬留响应。
  oracle: 设计规格 WQ-LIFECYCLE 与功能点 WQ-FP-004（inferred；文档未明确 voluntary=0 是否等待 ack，按 inferred 标记待确认）+ 输入历史
  completion: 每条 voluntary=0 请求完成 C 全部 beat 后立即释放并被观察到可复用；无 D ack 需求，无悬留响应。
  status: active
- id: WQ-SC-LIFECYCLE-HOLD
  requirement: WQ-LIFECYCLE
  stimulus: 上游接受请求后在 C 未完成（ready=0 或未到拍）以及 voluntary=1 等待 ack 期间不提供 ack；期间尝试提交新请求，待释放后再提交新请求；使用单条目在途或已锁定多拍以避免 OBS-WQ-C-STABLE
    混入。
  expected: 在途条目未完成/未 ack 前不复用、不重复产生响应，其 source 与已接受 payload/address 保持不变；C 完成后未 ack 前保持占用；释放后条目可重新分配，新响应携带新请求字段且不复用旧事务身份；同一
    source 不会被两个在途事务同时占用。
  oracle: 输入请求历史 + 设计规格 WQ-LIFECYCLE 禁止副作用（inferred）；独立跟踪在途身份集合，不读取内部 state
  completion: 在途期间与释放后逐身份核对无重复/丢失；释放后新请求完整完成；最终无未结清条目。
  status: active
- id: WQ-SC-LIFECYCLE-DACK-CHANNEL
  requirement: WQ-LIFECYCLE
  stimulus: 条目在 C 通道 0 完成并等待 ack 时，从 D 通道 1 驱动匹配 source 的 io_mem_grant_1_valid；反向从 C 通道 1 完成后由 D 通道 0 给匹配 source。
  expected: D ack 通道关联义务未确认：RTL 只按 source 匹配、不检查 grant 通道与 C 发送通道一致；独立协议/设计 owner 未确认是否要求同通道，当前不定义 PASS/FAIL。
  oracle: 独立 TileLink/DCacheWrapper 通道关联合同缺失；RTL source 匹配逻辑仅为实现观察（WQ-LIFECYCLE/OBS-WQ-GRANT inferred）
  completion: 独立合同确认通道关联规则后定义 expected 并补定向比较；当前保留 gap/deferred，不计验证信用。
  status: deferred
  reason: D ack 通道关联义务未确认：RTL 仅按 source 匹配，不检查 grant 所在通道与 C 发送通道是否一致；关闭条件为独立 TileLink/DCacheWrapper 合同或设计 owner 确认通道关联，承接方设计
    owner/协议负责人；当前不把 RTL 行为当作 expected。
- id: WQ-SC-MULTIBEAT-ORDER
  requirement: WQ-MULTIBEAT
  stimulus: 上游接受 hasData=1 请求且 io_req_bits_data 设置可区分低/高 256-bit 半区；另接受 hasData=0 请求；C 接收端始终 ready=1 按拍采样。
  expected: 首拍 C valid 不在 alloc 同拍出现（经过数据装载拍后有效）；hasData=1 在两次 io_mem_release_ch_valid&&ready 上升沿依次输出 data[255:0]、data[511:256]；hasData=0
    在一次握手输出 data=0；最后一拍握手沿后下一拍 valid 撤销（无其他在途条目时）；无丢失/重复/错序。
  oracle: 功能点 WQ-FP-002（64B=2×256-bit、data 输出规则）与设计规格 WQ-MULTIBEAT（inferred）+ 输入 data 历史；错误算法如先高后低、重复低半、hasData=0 输出非零、alloc
    同拍首拍会被区分
  completion: hasData=1 收到恰好 2 拍且低/高半正确，hasData=0 恰好 1 拍 data=0；首拍延迟与末拍撤销均被观察；按 voluntary 结清 ack/释放。
  status: active
- id: WQ-SC-MULTIBEAT-STALL
  requirement: WQ-MULTIBEAT
  stimulus: 上游接受 hasData=1 请求；C 接收端在第一拍前或两拍之间将 io_mem_release_ch_ready=0 保持多个上升沿后恢复 ready=1；单条目在途，期间上游保持请求相关输入稳定。
  expected: ready=0 期间 C valid 保持、payload/data 稳定、remain/beat 不推进；恢复后继续下一拍，两拍顺序与数据不变；最后一拍握手前不释放条目、不提前进入 D ack 等待（grant_ready=0）；最后一拍后按
    voluntary 进入释放或等待 ack。
  oracle: 输入 data 历史 + 功能点 WQ-FP-002/WQ-FP-004（inferred）；错误算法若 ready=0 时丢拍/重复/提前释放/改变拍序会被区分
  completion: 两拍最终全部握手且数据正确，无重复/丢失；释放或 ack 仅在最后一拍之后发生；场景结束后无在途条目。
  status: active
- id: WQ-SC-ARB-LOCK
  requirement: WQ-ARB
  stimulus: 同一 addr[6] 通道先后接受至少 2 个（建议 3 个）条目，其中至少两个 hasData=1；C 接收端在首拍握手后继续 ready=1；另一通道可选放条目观察独立并行。
  expected: hasData=1 首拍握手后锁定该 source，剩余 beat 连续完成，不与另一 source 的 beat 交错；hasData=0 单拍后可重新仲裁；每个条目两拍低/高半数据完整、无丢失/重复；两通道各自独立完成。本场景不规定哪一条目优先（优先级见
    deferred 的 WQ-SC-ARB-PRIORITY）。
  oracle: 功能点 WQ-FP-002 的两拍组成一行语义与设计规格 WQ-MULTIBEAT/WQ-ARB 锁定行为（inferred）；不读取内部 winner/state；不把最低索引顺序作为本场景 expected
  completion: 所有在途条目完成 C（及必要 ack/释放）；逐 source 核对无交错、无丢失/重复；允许任一合法条目顺序。
  status: active
- id: WQ-SC-ARB-PRIORITY
  requirement: WQ-ARB
  stimulus: 多个条目同通道同时 valid，覆盖 index 0..17、单拍/多拍；构造首拍尚未握手时 ready=0 期间加入更低索引条目、以及长期背压/持续高负载观察公平性。
  expected: 待独立仲裁规格确认：最低索引优先（0..17）、hasData=1 锁定范围、hasData=0 不锁定、ready=0 未锁定期间 winner 是否允许重仲裁/输出稳定性（OBS-WQ-C-STABLE）、公平性/超时；RTL
    TLArbiter.lowest 结构仅为实现观察。
  oracle: 独立仲裁/公平性与 TileLink C 稳定性合同缺失；RTL 结构观察不足以作 confirmed oracle（WQ-ARB basis=inferred，OBS-WQ-C-STABLE inferred/open）
  completion: 独立规格确认后定义 expected 并补定向比较（含反转优先级的区分样本）；当前保留 gap/deferred，不计验证信用。
  status: deferred
  reason: WQ-ARB 优先级与未锁定重仲裁仅由 RTL TLArbiter.lowest 结构推断，无独立仲裁/公平性/TileLink C 稳定性条款（OBS-WQ-C-STABLE open）；关闭条件为设计 owner 提供独立仲裁与
    ready 等待稳定性规格，承接方设计 owner；当前不把 RTL 结构当作 expected。
- id: WQ-SC-MISS-BLOCK-GRANULARITY
  requirement: WQ-MISS-BLOCK
  stimulus: 占用条目地址 A 时，4 路 io_miss_req_conflict_check_i_valid/bits 分别驱动同 48-bit 地址、同块不同偏移（bits[47:6] 相同）、不同块、valid=0；观察组合
    io_block_miss_req_i；条目释放后重复；4 路独立组合。
  expected: 独立规格裁决前不定义 PASS/FAIL：功能点 WQ-FP-005 写同块 addr[47:6] 阻塞，RTL 对完整 48-bit 相等匹配；粒度冲突 open，仅记录现象。valid=0 与不同块放行、阻塞在条目占用期间保持、释放后解除等待确认。
  oracle: 独立设计规格缺失（WQ-MISS-BLOCK basis=open，OBS-WQ-GRANULARITY）；功能点 WQ-FP-005 与 RTL 冲突，既有 probe 报告不是独立确认
  completion: 设计 owner 裁决粒度并确认 valid 门控/释放解除语义后，定义 expected 并补定向比较；当前保留 gap/deferred，不计验证信用。
  status: deferred
  reason: WQ-MISS-BLOCK 粒度冲突 open：文档 WQ-FP-005 写同块 addr[47:6]，RTL 比较完整 48-bit 地址；关闭条件为设计 owner 用独立规格裁决并确认 valid 门控与释放解除，承接方设计
    owner；当前不按 RTL 改平文档。
- id: WQ-SC-RESET-RECOVER
  requirement: WQ-RESET-RECOVER
  stimulus: 系统复位源在空闲状态驱动 reset=1 异步置位，保持若干拍后释放（释放沿未同步）；释放后上游提交新请求；另覆盖完成事务后再复位并提交新请求。
  expected: 复位释放后 io_req_ready=1（无冲突）、io_mem_release_{0,1}_valid=0、io_mem_grant_{0,1}_ready=0、io_block_miss_req_i=0；新请求被接受且
    source 从最低空闲 0x11 开始，无复位前悬留响应；复位期间组合 io_req_ready 可能为 1 但不作为接受事务；perf 值不假定复位为 0。
  oracle: 设计规格 WQ-RESET-RECOVER（inferred）+ 输入历史；独立复位模型只断言已确认/推导的状态机与占用恢复，不把非复位寄存器残留或 perf 值作为清零判据
  completion: 复位后新请求完整完成并释放，无悬留响应；复位期间不发送事务；perf 仅记录不判 PASS/FAIL；复位时序/覆盖范围缺口保留。
  status: active
- id: WQ-SC-RESET-INFLIGHT
  requirement: WQ-RESET-INFLIGHT
  stimulus: 条目处于 C 未完成（valid=1/ready=0 或部分 beat 已握手）或等待 D ack（s_release_resp）时，驱动 reset=1 异步置位并释放；观察复位前后 C valid/D ready/source
    与后续新事务分配。
  expected: 取消语义 open：是否允许静默丢弃已接受请求、是否需要补发/取消回报、复位生效沿与释放时序均未确认；RTL 清零 state/remain/arbiter 仅为实现观察，不作为正确性证明。
  oracle: 独立复位取消合同缺失（WQ-RESET-INFLIGHT basis=open，OBS-WQ-RESET-REGS）；RTL 复位分支仅为实现观察
  completion: 用户/设计 owner 提供复位取消合同后定义 expected 并补定向比较；当前保留 gap/deferred，不把清空现象计为通过。
  status: deferred
  reason: WQ-RESET-INFLIGHT 取消语义 open：是否允许静默丢弃已接受请求、补发/取消回报及复位生效/释放时序未确认；关闭条件为用户/设计 owner 提供复位取消合同，承接方用户/设计 owner；当前不把 RTL
    清空现象当作正确性证明。
- id: WQ-SC-PERF-EVENTS
  requirement: WQ-PERF
  stimulus: 接受请求并改变占用条目数覆盖 0..18，含阈值边界 3/4/5/9/10/13/14 与 count==4 空档；观察 reset 前后 io_perf_0..4_value（6-bit，仅 bit0 有效）。
  expected: 独立 perf 合同缺失前不定义 PASS/FAIL：RTL 显示 perf_0 为 io_req_valid&&io_req_ready 事件、perf_1..4 按 perfValidCount 阈值分段、两级寄存延迟、无
    reset 初值；均仅实现观察，不作为主功能判据。
  oracle: 独立 perf 事件/阈值/复位合同缺失（WQ-PERF basis=inferred，OBS-WQ-PERF-REG）；RTL perf 分支仅实现观察
  completion: 设计 owner 提供 perf 事件定义、阈值边界（尤其 count==4）、段延迟与 reset/初值语义后定义 expected 并补定向观察；当前保留 gap/deferred。
  status: deferred
  reason: WQ-PERF 独立判据缺失：阈值边界（count==4 不落入任何 bin）、两级寄存延迟与无 reset 初值仅由 RTL 推断；关闭条件为设计 owner 提供独立 perf 事件与复位合同，承接方设计 owner；当前不作为主功能
    oracle。
```
