# slice3 验证规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `Slice_3` · [来源与回归证据](../../../manifest/slice3.json)

新增 A 通道 echo_isKeyword 输入。通过当前实例的 SinkA 原生信号检查 valid 和关键字的四种组合及撤销，期望空闲时清零、有效时按输入传递。保留原目录、仲裁、数据和回压场景。此局部检查不能推导跨切片一致性。

使用 UCV 的原生构建，种子 1，单 worker，选择该 DUT 的全部测试。按物理行汇总原始行及分支计数，门槛 60%，保留分支与翻转原始统计。功能组按原有目标登记。未闭合项保留，资产验收不代表硬件签核。

### 本次 UCV 回归范围

本次保留前次交付摘要中的 63 个用例节点，当前完整选择共 68 个，包含环境自检。相对前次摘要增加 5 个节点，其中包括预置工程已有的增量。原始行命中 7244/7499（96.60%），未排除生成封装。功能覆盖率为 100.00%。用例统计为 45 PASS、23 FAIL。

当前失败节点中，21 个在旧摘要中也曾失败，2 个为本次新增失败节点。节点重叠不能证明根因相同。保留全部比较和反例，硬件归因待确认。逐例结果见来源清单的 `non_pass` 与 `incremental_review`。

## 历史合同与证据范围（task-43）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 范围、依据与当前状态

本规格把 `docs/spec/design/slice3.md` 中已验收的 7 个行为组（FG-*）、18 条要求（FC-*）和 18 个检查点（CK-*）展开为可执行的硬件事务场景（scenarios）与行为矩阵（behavior_matrix）。所有场景都指向真实顶层 DUT `Slice_3` 的端口事务，不引用测试 API 名代替信号，也不把上游整机行为当作本层观察。

本次资料模式为 `derive`：`UTProject(action="inspect")` 返回 `documents: {}`，没有独立规格、协议或微架构文档，`testbenches/slice3/` 只是套件脚手架，不能作为需求或预期来源。因此：

- 所有 FC 的 `basis` 仍为 `inferred`（17 条）或 `open`（1 条，FC-E-PERF），本规格不产生任何 `confirmed` 依据。
- 下文所有 expected 都来自输入历史、TileLink/CHI 协议通用规则或对端口语义的明确推断；凡独立判据或观察不足处保留 `gap`，不臆造常量或时序。
- 本阶段尚未实现测试环境、模型和用例，也尚未在真实 DUT 上运行；矩阵中只有 `planned` 与 `gap`，不填写 `PASS`/`FAIL`。实际运行结果、nodeid、波形窗口写入后续阶段的 `docs/reviews/` 或交付报告。

## 来源到 DUT 的映射

| 输入事务或行为族 | 字段、编码与历史 | 本层映射（Slice_3） | 出域、未证明或残余 |
| --- | --- | --- | --- |
| L1 TileLink A | `io_in_a_bits_{opcode,param,size,source,address,user_*,corrupt}`；按 source 区分事务；valid 保持直到 ready | 接受沿 `io_in_a_valid && io_in_a_ready`；地址拆为 tag[47:18]/set[17:8]/off[5:0]（bits[7:6] 不入任务）；命中走 B/D，缺失分配 MSHR 并走 CHI | 上游保证 TileLink 编码合法、source 唯一、valid 稳定；不证明上游整机行为 |
| L1 TileLink C | `io_in_c_bits_{opcode,param,size,source,address,data,corrupt}`；release/probe ack 类 | 接受沿 `io_in_c_valid && io_in_c_ready`；进入 4 项任务缓冲并按释放/失效路径更新行状态 | 合法 C opcode/param 全集与响应路径待确认（M-A-C-OPCODE-ENC） |
| L1 TileLink B/D | `io_in_b_ready`/`io_in_b_bits_*`、`io_in_d_ready`/`io_in_d_bits_*` | 对本层接受的 A/C 或 snoop 触发给出 B/D 响应，各自恰好一次并遵守 ready/valid 保持 | 哪些事务组合必然触发 B 通道待确认（M-A-HIT-B-TRIGGER）；D.corrupt 与请求/存储错误组合关系待确认（M-A-HIT-D-CORRUPT） |
| L1 TileLink E | `io_in_e_valid` 与 `io_in_e_bits_sink`（无 ready） | 以 sink 匹配 B grant 并完成回收；无显式 ready | E 的内部回收副作用无直接端口，满压力下的丢失只有间接观察（M-A-E-PRESSURE） |
| CHI 入向 RSP/DAT | `io_out_rx_rsp_*`（无 ready）、`io_out_rx_dat_*`（无 ready）；txnID[7:0] 作为 mshrId；DAT dataID 0/1/2/3 | RSP 当拍无条件计入；DAT 仅 dataID==0/2 触发 MSHR 响应，每个 valid beat 都写 refillBuf（data={2{beat_data}}、beatMask={last,first}）；按字节奇偶与 respErr/poison 推导 corrupt | 高 4 位 txnID 是否必须为 0 存在实现/协议解释差异（M-R-RXDAT-TXNID-WIDTH）；RSP opcode 语义待确认（M-R-RXRSP-OPCODE）；迟到/重复 beat 与复用待确认（M-R-RXDAT-LATE） |
| CHI 入向 SNP | `io_out_rx_snp_valid` 与 `io_out_rx_snp_bits_{qos,srcID,txnID,fwdNID,fwdTxnID,opcode,addr,ns,doNotGoToSD,retToSrc,traceTag,mpam_*}`；`io_out_rx_snp_ready` | 握手接受后 addr[44:0] 映射 tag=addr[44:15]/set=addr[14:5]/off={addr[2:0],3'h0}，按命中状态与 retToSrc/doNotGoToSD 生成 TXRSP/TXDAT | snoop 状态机与 doNotGoToSD/retToSrc/MPAM 完整语义待确认（M-R-SNP-SEMANTICS、OP-04） |
| CHI 出向 REQ/RSP/DAT | `io_out_tx_req_*`、`io_out_tx_rsp_*`、`io_out_tx_dat_*` 的 ready/valid 全字段 | 请求经 16 深 TXREQ 队列输出，addr 回填 `io_sliceId=2'h3`；TXRSP/TXDAT 输出响应、写回与校验字段 | 非地址字段编码常量缺独立 CHI 合同（M-T-REQ-FIELDS、M-T-RSP-CODING）；实现把 returnNID/traceTag/MPAM 等置 0 只是观察事实，不作独立期望 |
| 协议 credit | `io_pCrd_i_query_{valid,pCrdType,srcID}`、`io_pCrd_i_grant`（i=0..15，第 i 槽绑定 MSHR i） | 收到 RetryAck 且未获 grant 时置 query_valid 并保持，grant 上升沿消费 | 超时/释放策略与 grant 保持宽度待确认（M-R-CRED-TIMEOUT） |
| 预取请求 | `io_prefetch_req_{valid,ready}`、`io_prefetch_req_bits_{tag,set,vaddr,needT,source,pfSource,cdpPfDepth}`、`io_prefetch_resp_*` | `io_prefetch_req_ready = io_in_a_ready & ~io_in_a_valid`；任务 tag=tag[31:2]、set={tag[1:0],set[9:2]}、off=0、opcode=4'h5、size=3'h6、fromL2pft=(pfSource∈{8,9})、corrupt=0、needHint=0 | 派生字段无直接回显（M-P-REQ-MAP-FIELDS）；预取响应语义待确认（M-P-REQ-RESP） |
| 预取训练与 L1 hint | `io_prefetch_train_*`、`io_cdp_triggers_*`、`io_l1Hint_{valid,ready,bits_*}` | 训练/CDP 按事件输出；hint 经队列仲裁后输出 sourceId/isKeyword/hasData/isDcache，含数据响应握手后一拍抑制 | CDP 子字段语义待确认（M-P-TRAIN-CDP-SEMANTICS）；`io_hint_s1QueueFull` 为内部信号，队列满的上游背压去向未确认（M-P-HINT-S1FULL） |
| 错误、miss、refill 通知 | `io_error_valid`、`io_error_bits_valid/address`、`io_l2Miss`、`io_dataRefill_valid/bits_latency` | l2Miss 为 16 个 MSHR 的 valid & channel[0] & reqSource∈{2,3} 之或（电平）；dataRefill 为 MSHR refill 完成通知；error_valid 异步 reset 寄存一拍，bits 无 reset | 错误触发源与 error 语义 open（OP-06）；refill latency 起止点与选择规则 open（M-E-REFILL-LATENCY） |
| 性能计数 | `io_perf_{0,1,3..16}_value[5:0]`（无 perf_2） | 无 reset 的 6-bit 两级寄存输出 | 缺事件映射、回绕、清零规格，FC-E-PERF 与 CK-E-PERF 保持 open（M-E-PERF-*） |
| MBIST/SRAM 控制面 | `boreChildrenBd_bore_{array,all,req,writeen,be,addr,indata,readen,addr_rd}` 与 `boreChildrenBd_bore_{ack,outdata}`；`sigFromSrams_bore*` | 通过 L2Slice_3 两路流水转发到 18 个阵列（0x47..0x50 与 0x51..0x58），寄存后回传 ack/outdata | 精确时序、be/addr 截断与 SRAM 宏读写语义须 DFT/SRAM 包装合同确认（M-S-MBIST-TIMING）；`sigFromSrams` 时钟/旁路效果未定义 |
| 复位 | `reset`（高有效异步） | 仅部分寄存器接 reset；阵列与 error_bits/perf/pipelineDataOutReg 无 reset | 在途取消边界与复位后未复位阵列初值属 OP-09 未确认项（M-S-RESET-INFLIGHT-CANCEL、M-S-RESET-ARRAY-RESIDUE） |

## 事务与观察约定

- **时钟与采样**：所有时序均以 `posedge clock` 为准。环境在时钟边沿前建立稳定输入，在边沿采样输出；需要检查“保持”时比较相邻周期的有效性与 payload。
- **握手**：`valid && ready` 在上升沿同时成立记为一次接受/传输（A、C、B、D、TXREQ、TXRSP、TXDAT、RXSNP）。`valid && !ready` 期间 valid 与所有 bits 必须逐位稳定，不得重复传输。
- **无 ready 输入**：RXRSP、RXDAT、E 没有 ready 反馈。RXRSP 以 `valid=1` 的每个上升沿计入；RXDAT 以 `valid` 上升沿逐拍计入；E 以 `valid` 上升沿计入并与已观察的 grant sink 配对。
- **单周期事件与寄存器延迟**：`io_dataRefill_valid`、`io_error_valid`、`io_error_bits_valid`、`io_prefetch_train_valid`、`io_cdp_triggers_valid`、`io_l1Hint_valid` 为事件/寄存输出，按事件计数并检查有限窗口内的到达，不把“有限窗口上界”当作允许任意迟到的依据。
- **保持电平**：`io_l2Miss` 是 MSHR 状态组合之或电平，必须在在途区间跨多拍保持，不以单拍脉冲解释。`io_out_tx_req` 等 ready/valid 通道在背压时是保持电平+稳定 payload。
- **组合传播**：`io_prefetch_req_ready` 被 `io_in_a_valid` 组合屏蔽（`io_prefetch_req_ready = io_in_a_ready & ~io_in_a_valid`），必须在同一拍同时观察 A 与预取的 ready/valid；接受仍发生在上升沿。
- **上游代驱角色**：单元测试直接驱动 L1 TileLink A/C/E、CHI RXDAT/RXRSP/RXSNP 和 MBIST bore 端口，角色是这些接口的合法生产者；只检查本层 Slice_3 的端口行为与完成义务，不把上游缓存一致性、协议生成或下游 NoC/LLC 延迟当作本层责任。
- **身份与粒度**：请求以输入侧 `source[7:0]` 与外层地址/请求记录建立身份；MSHR 槽以 CHI `txnID[7:0]`（0..15）和独立请求表建立身份；不能从返回标签反推输入身份，也不能用物理槽号代替数据字节坐标。数据比较按 256-bit beat 与每字节粒度进行，奇偶校验按 byte lane `i=0..31` 核对。

## 类别 × 结果域矩阵

下表按行为族列出本合同适用的结果域与处置；具体 `planned`/`gap` 单元见 `behavior_matrix`。

| 行为族 × 结果域 | 正常完成 | 背压/保持/连续性 | 边界或并发 | 错误/特殊响应 | 不可观察或待确认 |
| --- | --- | --- | --- | --- | --- |
| FG-L1TL（A/C/B/D/E） | S-A-ACCEPT、S-A-HIT-D、S-A-C-RELEASE（`planned`） | S-A-HIT-D 背压、S-A-C-RELEASE 并发（`planned`） | S-A-HIT-MULTI、S-A-E-RECOVER（`planned`） | D/B 响应的 corrupt/触发语义 `gap` | A sideband 字段传递 `gap`（M-A-ACCEPT-SIDEBAND） |
| FG-MISS（MSHR/refill/evict） | S-M-ALLOC-FILL、S-M-REFILL-BEATS、S-M-EVICT-DIRTY/CLEAN（`planned`） | S-M-ALLOC-CAPACITY、S-M-EVICT-CLEAN（`planned`） | S-M-ALLOC-MERGE、S-M-REFILL-BEATS（`planned`） | refill corrupt 传播归 FG-CHI-RX；TXREQ 满阻塞路径 `gap` | 替换策略选路 `gap`；mshrRetry 上界 `gap`；txnID 复用 `gap` |
| FG-CHI-TX（REQ/RSP/DAT） | S-T-REQ-MISS、S-T-RSP-SNOOP、S-T-DAT-WB（`planned`） | S-T-REQ-MISS 的 valid 保持、S-T-RSP-SNOOP 背压（`planned`） | S-T-REQ-FULL、S-T-DAT-WB 多 beat（`planned`） | 字段/opcode 编码常量 `gap` | 非地址字段默认值 `gap`（M-T-REQ-FIELDS、M-T-RSP-CODING） |
| FG-CHI-RX（RSP/DAT/SNP/credit） | S-R-RXDAT-DATA、S-R-RXRSP、S-R-SNP-HIT、S-R-CRED-PAIR（`planned`） | S-R-CRED-PAIR query 保持、S-R-SNP-CONCUR（`planned`） | S-R-RXDAT-DATA 中间 beat、S-R-RXDAT-CORRUPT 单因子（`planned`） | S-R-RXDAT-CORRUPT、S-R-SNP-MISS（`planned`） | 高 4 位 txnID、迟到 beat、RSP opcode、snoop 语义、credit 超时（`gap`） |
| FG-PREFETCH-HINT | S-P-REQ-IDLE、S-P-TRAIN、S-P-HINT（`planned`） | S-P-REQ-PRIO、S-P-HINT 背压与抑制（`planned`） | S-P-TRAIN 命中/缺失、S-P-HINT 队列压力（`planned`） | CDP/其他训练类别 `gap` | 派生字段回显与队列满去向（`gap`） |
| FG-ERROR-PERF | S-E-L2MISS、S-E-DATAREFILL 通知（`planned`） | l2Miss 多拍电平、S-E-DATAREFILL（`planned`） | 多 MSHR 并发 l2Miss（`planned`） | 错误上报 `gap` | S-E-ERROR deferred；S-E-PERF deferred（计数语义 open） |
| FG-MBIST-RESET | S-S-MBIST-PIPE 两路读写、S-S-RESET-IDLE 首事务（`planned`） | S-S-MBIST-PIPE all/非目标、S-S-RESET-IDLE 静默（`planned`） | 18 阵列边界与 all 广播（`planned`） | 复位范围核对（`planned`） | S-S-RESET-INFLIGHT deferred；MBIST 精确时序与 SRAM 残留 `gap` |

## 场景、观察点、禁止副作用与覆盖 bin

以下为每个行为组的观察位置、禁止副作用与计划覆盖 bin；可执行刺激、独立预期、oracle 与完成义务见 YAML 中的 `scenarios`，结果域拆分见 `behavior_matrix`。

### FG-L1TL

- 观察点：A/C 在 `io_in_a_valid && io_in_a_ready`、`io_in_c_valid && io_in_c_ready` 上升沿计接受；D/B 在 `io_in_d_valid && io_in_d_ready`、`io_in_b_valid && io_in_b_ready` 上升沿计响应；E 以 `io_in_e_valid` 上升沿计一次。缺失请求在 `io_out_tx_req_valid && io_out_tx_req_ready` 上升沿核对地址/txnID 映射。
- 禁止副作用：未请求时不产生 D/B 响应；`valid && !ready` 时 payload 不变；C 释放只影响目标行，不改变无关行数据；E 未匹配/重复 sink 不释放其他行；A 与预取同时有效时不得让预取越过 A。
- 覆盖 bin：A opcode（Get/Put/Atomic/CMO 类）、source 多个取值与 0x00/0xFF 边界、address bits[7:6]={0,3} 与 set[0]/set[1023] 边界、D/B ready 背压 0/1/多拍、D 响应源回显、C release 与 invalidate 两类、E 匹配/未匹配/重复、A+预取同时有效与仅预取。
- checker 位置：验证环境按输入 source 建立独立请求表与数据模型，在真实握手沿采样后喂给 `ut_check`；不以 DUT 内部任务或目录信号作为 expected。

### FG-MISS

- 观察点：缺失请求的 CHI `txnID`/`addr` 在 `io_out_tx_req` 握手沿记录；refill 注入点在 `io_out_rx_dat` 有效上升沿逐 beat 记录；完成在 D 握手沿计；替换写回在 `io_out_tx_req`（地址/opcode/txnID）与 `io_out_tx_dat`（txnID/be/data/dataID）配对记录；`io_l2Miss` 按拍电平观察。
- 禁止副作用：无匹配 refill 不得产生 D 完成；中间 beat 不得覆盖 line 半行；满容量时不得越界复用未释放槽；干净行替换不得产生数据写回；一次替换不得额外写回无关 way；写回/refill 交错不得串 txnID 或数据。
- 覆盖 bin：MSHR 槽 0..15 全取（并发 1/2/16 与第 17 条阻塞）、同 line 与不同 line 并发、refill dataID 0/1/2/3 及 first-only/middle-only/full、beatMask 00/01/10/11 标记字、8 way 填满与脏/净 victim、set 边界（0/1/1023）、way 边界（0/7）、tag 边界、TXREQ inflight 满。
- checker 位置：独立 MSHR 槽占用/完成计数表、独立 8-way set/tag 目录与行数据模型、独立 beat 拼行模型；比较位置为 D/TXREQ/TXDAT 握手脚及 `io_l2Miss` 采样。

### FG-CHI-TX

- 观察点：`io_out_tx_req_bits_*` 在 `io_out_tx_req_valid && io_out_tx_req_ready` 上升沿逐字段采样；`io_out_tx_rsp_*` 与 `io_out_tx_dat_*` 在各自握手沿采样；背压期间逐拍比较 payload 稳定性；数据包按 dataID 顺序与 txnID 配对。
- 禁止副作用：无请求时 TXREQ/TXRSP/TXDAT valid 不得虚假置起；背压时不得提前弹出或重复握手；同一 txnID 不得在未释放时重复分配；TXDAT 不得混入其他事务数据或 poison。
- 覆盖 bin：TXREQ pipe 路径（qos=4'hE/order=0/snpAttr=1）与 MSHR 路径、txnID 0x000..0x00F、addr bits[7:6]=0/1/2/3 输入到 2'h3 输出、ready 背压 0/1/多拍、16 深队列满与恢复、TXRSP 单拍与 TXDAT 多 beat（dataID 0/1/2/3）、dataCheck 每字节偶校验与单字节翻转对照、poison 0/非 0。
- checker 位置：独立 CHI 字段映射表（仅对已推导字段）、输入请求历史、独立行数据与字节奇偶校验函数；在对应握手沿比较。

### FG-CHI-RX

- 观察点：RXRSP/RXDAT 无 ready，以 `io_out_rx_rsp_valid`/`io_out_rx_dat_valid` 上升沿并入；RXDAT 每个 beat 的 dataID/dataCheck/poison/respErr 单独记录；RXSNP 在 `io_out_rx_snp_valid && io_out_rx_snp_ready` 上升沿计接受；credit query 在 `io_pCrd_i_query_valid` 每拍观察，grant 在 `io_pCrd_i_grant` 上升沿计消费。
- 禁止副作用：不匹配 RXDAT/RXRSP 不得完成在途请求或破坏其状态；中间 beat 不得覆盖 first/last 半行；snoop 不得修改无关行或重复释放；grant 不得跨槽错配或丢 query。
- 覆盖 bin：RXDAT dataID 0/1/2/3、txnID 低 8 位 0x00/0x0F/0x10/0x20/0xFF、respErr 00/01/10/11、poison 0/单 bit/全 1、dataCheck 干净与 32 个 byte lane 的单 lane 翻转、RXSNP 命中/缺失/retToSrc 0/1/doNotGoToSD 0/1、16 个 pCrd 槽与多槽并发、grant 延迟 0/1/多拍。
- checker 位置：独立 CHI beat 解码器、独立字节奇偶校验器、独立 snoop 命中/响应模型与 credit 请求表；比较位置为 RXDAT 消费后的 D/TX/错误输出、snoop 的 TXRSP/TXDAT 以及 pCrd 端口。

### FG-PREFETCH-HINT

- 观察点：`io_prefetch_req_valid && io_prefetch_req_ready` 上升沿计预取接受；A 与预取同拍观察 ready 组合关系；`io_prefetch_train_valid`、`io_cdp_triggers_valid` 按事件在有限窗口内计数；`io_l1Hint_valid && io_l1Hint_ready` 握手沿计 hint 输出，`valid && !ready` 逐拍检查保持。
- 禁止副作用：A 有效时预取不得被接受或丢失；无事件时不得出现 train/CDP/hint 有效；hint 背压期间字段不得变化、不得丢事件；含数据响应握手后一拍不得重复输出同一 hint。
- 覆盖 bin：预取 A 空闲/A 忙、pfSource 8/9 与其它值、needT 0/1、cdpPfDepth 0..3、tag/set 位边界（tag[1:0] 重排、set[1:0] 丢弃）、hint sourceId 边界 0x23/0x24/0x3F/0x40/0xC0 与高位非零、hasData 0/1、isKeyword 0/1、io_l1Hint_ready 背压 0/1/多拍、hint 队列满压力。
- checker 位置：独立预取请求历史与命中模型、独立 hint 事件表与 isDcache 判定、队列计数守恒检查；比较位置为对应握手沿与训练/CDP 输出事件。

### FG-ERROR-PERF

- 观察点：`io_l2Miss` 按每个上升沿采样（电平）；`io_dataRefill_valid` 与 `io_dataRefill_bits_latency` 在有效拍采样；`io_error_valid`、`io_error_bits_valid`、`io_error_bits_address` 按拍采样；`io_perf_*` 在事件前后采样但不设数值期望。
- 禁止副作用：无 reqSource∈{2,3} 的 channel[0] MSHR 时 `io_l2Miss` 不得误报；无 refill 完成时不得虚假 dataRefill；未确认错误触发条件下不对 error/perf 行为作通过判断。
- 覆盖 bin：miss reqSource 2、3、0/1/4 对照；多 MSHR 并发与依次结清；refill 单发/并发；`io_error_*` 仅保留观察；`io_perf_{0,1,3..16}` 仅做变化性观察且不作为通过。
- checker 位置：独立请求/MSHR 生命周期表与 refill 事件表；l2Miss 按事件区间比较电平，dataRefill 比较事件存在性与拍级延迟记录；error/perf 缺独立依据处保持 gap。

### FG-MBIST-RESET

- 观察点：`boreChildrenBd_bore_{array,all,req,writeen,be,addr,indata,readen,addr_rd}` 输入在上升沿寄存；`boreChildrenBd_bore_ack` 与 `boreChildrenBd_bore_outdata[147:0]` 在后续拍采样；复位期间与释放后逐端口采样所有 valid/ready。
- 禁止副作用：非目标 array（0x47..0x58 之外且 mbist_all=0）不得更新 outdata 或置起 ack；读请求不得返回未写过的伪造值；复位期间不得产生虚假 D/B/TX valid；不假定未复位寄存器/阵列被清零。
- 覆盖 bin：18 个目标数组逐一（0x47..0x50、0x51..0x58）与边界 0x46/0x59；mbist_all=0/1；writeen/readen 组合与仅 req 无读写；be 0x00/0x01/0xFF；addr 低/高边界与 pipeline1 13-bit 高位；indata 走位模式与每字节唯一标记；reset 空闲与复位释放后首事务；未复位寄存器/阵列残留观察。
- checker 位置：独立 MBIST 地址/be/数据写读模型（由输入序列计算，不读取 SRAM 内部）；复位静默与首事务由端口历史比较。

## 边界选择、定向与抽样依据

- **地址与 set/way 空间**：1024 sets × 8 ways × 30-bit tag 不做全笛卡尔积。定向取 set=0、1、2、1023（覆盖低/高边界与相邻 set 串扰），way 填满到 7 再触发替换，tag 取全 0、全 1、单 bit 走位与相邻值；地址 bits[7:6] 取 0..3 验证 sliceId 回填，bits[5:0] 取 0/1/0x3F，bits[17:8] 取上述 set 边界。理由：区分性来自索引/路/标签边界和 bits[7:6] 裁剪，而不是大数量随机。
- **MSHR 与 txnID 空间**：定向覆盖 16 个槽的并发占用与第 17 条阻塞、单发与多源并发；txnID 低 8 位取 0x00/0x0F/0x10/0x20/0xFF，验证 0..15 匹配与越界不匹配；高 4 位是否非零另行 gap。理由：容量边界和身份映射错误会在“恰好 16 槽满/第 17 条/槽释放复用”处暴露。
- **数据与校验空间**：每 beat 256 bit 用每字节唯一标记（byte i 的区分为 8*i 的编码或互补模式）、全 0、全 1、单 bit 走位；dataCheck 覆盖 32 个 byte lane 的单 lane 翻转与 clean 对照；poison 取 0、单 bit、全 1；respErr 取 00/01/10/11。理由：能区分“全字异或替代逐字节奇偶”“只看 respErr==2 不看 poison/parity”“中间 beat 覆盖半行”等错误算法。
- **hint/sourceId 空间**：sourceId 取 0x00、0x23、0x24、0x3F、0x40、0x7F、0xC0、0xFF，专门覆盖 isDcache 的高两位与 6-bit 阈值边界；hint 背压 0/1/多拍并叠加多事件队列压力。理由：阈值与高位判据只在边界值两侧产生可观察差异。
- **MBIST 阵列空间**：18 个数组逐一覆盖并加入 0x46/0x59 非目标对照，数据走位覆盖 137/148 bit 边界；不穷举 SRAM 4096×137 全部单元，而以“写-读回-覆盖写-再读回”的地址/be 边界与唯一标记组合代表。理由：阵列选择/截断错误可由 0x50/0x51 边界与高位地址/be 暴露，全单元穷举不增加判别力。
- **随机与扩展**：本阶段不定义随机策略；后续若使用约束随机，必须继续按上述等价类核对实际到达与比较，不能以随机替代定向边界或未分类结果域。未覆盖的大空间（全目录状态组合、全部并发拍序、全部 SRAM 单元）保留为残余，不宣称穷举完备。

## 独立 oracle 与判别性对照

| Oracle ID | 适用范围 | 独立来源、身份与粒度 | 代表性错误算法（应被拒绝） | 成对控制 |
| --- | --- | --- | --- | --- |
| OR-IDENT | 多 source 请求/响应对账（FC-A-*、FC-M-*） | 输入侧 source/address 请求表；响应按身份唯一计数，允许乱序；不以 DUT 标签反推 | 只按到达顺序配 source，或忽略 source 重复计数 | 两条在读请求顺序完成 vs 倒序完成，响应必须配回各自 source/数据 |
| OR-ADDR | 地址拆分与 sliceId（OP-01、FC-A-ACCEPT、FC-T-REQ） | 输入 address 位域按规格拆分；输出 TXREQ addr bits[7:6] 固定 2'h3 | 直接透传原始 bits[7:6] 或把 error 地址当完整 48-bit | 同 tag/set/off、仅 bits[7:6] 取 0 与 3 的两条请求 |
| OR-BEAT | RXDAT 首/末 beat 与 refillBuf（FC-M-REFILL、FC-R-RSP-DAT） | 每 beat 独立标记字；line 低半行=first、高半行=last；中间 beatMask=00 | 任意 beat 都触发完成，或每个 beat 都覆盖整行 | dataID=0,1,3,2 与 0,2 对照；仅 first/middle 不发 last 的负对照 |
| OR-CORRUPT | corrupt 组合（FC-R-RSP-DAT） | 独立布尔公式：respErr==2 或 respErr==3 或 poison!=0 或任一 byte lane 奇偶失配 | 只看 respErr==2，忽略 poison 或只算整字异或 | clean 与 respErr=01 负对照；respErr=10/11、poison 单 bit、单 lane dataCheck 翻转逐项正对照 |
| OR-PARITY | TXDAT dataCheck（FC-T-DAT-RSP） | 每字节偶校验 `dataCheck[i] == ~^data[8i+7:8i]`，按 32 lane 核对 | 整 256-bit 单一异或或忽略高位 byte | clean 数据 vs 单个 byte 翻转；poison 0 vs 非 0 |
| OR-ISDCACHE | hint isDcache（FC-P-HINT） | `source[7:6]==0 && source[5:0]<0x24` | 用 `<=0x24` 或忽略高位两位 | 0x23 vs 0x24；0x3F vs 0x40；0xC0 |
| OR-CAP | MSHR 容量与完成义务（FC-M-ALLOC） | 独立在途请求计数上限 16、每个 source 恰好完成一次 | 允许第 17 条并发发出或丢失/重复完成 | 16 条满载 + 第 17 条；释放一槽后第 17 条完成 |
| OR-DATA | 缓存行写回/读回（FC-M-EVICT、FC-A-HIT-RESP、FC-M-REFILL） | 独立 8-way 目录与逐字节行模型（由填充/写入/refill 历史计算） | 读回旧行、写回错误 way、或中间 beat 覆盖数据 | 8 way 唯一标记填充 + 脏 victim 写回 + clean victim 对照 |
| OR-CRED | credit 查询/授予（FC-R-CRED） | 由注入 RetryAck 的 mshrId/srcID/pCrdType 建立独立期望表；srcID 取实际 RetryAck 值而非 source 扩展 | 用 source[7:0] 扩成 srcID，或查询错槽/不撤销 | 同槽重试 vs 多槽并发；srcID 取非 source 值 |
| OR-MBIST | MBIST 写读回（FC-S-MBIST） | 独立按 array/addr/be/indata 的写读模型；pipeline0/1 位宽按合同截断 | 忽略 array 选择、把 indata[136:0] 当全宽或漏掉 all 广播 | 0x50/0x51 边界分别写读；0x46/0x59 非目标对照；mbist_all=1 广播对照 |
| OR-RESET | 复位范围（FC-S-RESET） | 对照复位分支清单：仅接入 reset 的寄存器清零，其余保持；无复位初值不假定 | 假定所有寄存器/阵列清零，或把 error_valid 与 error_bits 混为一谈 | 复位前后观察 error_valid 清零 vs error_bits/perf 保持；复位后首事务正常 |

以上 oracle 仍全部为协议/输入历史推导（`inferred`），没有独立资料可标 `confirmed`。当前实现位于 `ut_project/model.py`，通过 `Slice3Env.reference_model`/`env.model` 交给后续真实用例使用；模型不导入 DUT 或读取 actual 生成 expected。

实现与自检对应关系如下：

| Oracle ID | 当前实现 | 模型自检正例与错误规则控制 |
| --- | --- | --- |
| OR-IDENT | `Slice3ReferenceModel.accept_a/expected_d_identity/complete_d_source` | 已知 source 接受、D 身份返回与重复/未知完成拒绝 |
| OR-ADDR / OR-BEAT / OR-CORRUPT / OR-PARITY | `CacheAddress`、`decode_rx_dat_beat`、`compute_chi_data_check`、`RefillLineModel` | bits[7:6]、首/末半行、0/1/3/2 beat、respErr/poison/单 lane parity 的单点错误规则对照 |
| OR-CRED / OR-CAP | `CreditQueryModel`、`MshrObligationChecker`、`predict_l2_miss` | source 扩展 srcID、重复槽/高 txnID nibble、channel/source 过滤错误规则对照 |
| OR-DATA | `TaggedSetCacheModel` | 输入历史决定驻留行数据/脏位/失效；满 8 行时拒绝猜测 replacement victim |
| OR-ISDCACHE | `is_dcache_hint_source` | 0x23/0x24 与 0x63 错误低 6-bit 规则对照 |

`ut_project/tests/test_reference_model.py` 的 15 个 `selftest`/`modelcheck` 节点在 `RunToffee(targets=["tests/test_reference_model.py"])` 中产出 `results/20261226T085246Z-48c40cb1` 并全部 PASS。OR-MBIST、OR-RESET 及其余场景 oracle 尚未在 Python 模型中封装；真实 DUT 场景比较、功能覆盖、open 合同与硬件通过均未因本自检获得信用。

## 基础事务 API 与最小合法事务

本节的依据仍为 `inferred`：字段宽度来自设计规格中的实际顶层端口合同，TileLink A 编码与握手语义来自通用协议规则；没有独立资料把其中任何要求升级为 `confirmed`。

- **统一生命周期**：`env.offer_a(request)` 先做准入校验并由原生 Driver 发出，返回状态为 `offered` 的句柄；`await env.accept_a(handle)` 只等待真实 `io_in_a_valid && io_in_a_ready` 接受并把状态推进到 `accepted`；`await env.recv_d(handle)` 消费首个 D 握手、按 `source` 核对归属并返回状态 `responded` 的不可变 `DResponse`；`env.finish_a(handle, expected=DExpectation(...), checkpoint=...)` 在完整字段和规格宽度比较通过后才推进到 `completed`。`env.finish()` 只检查守恒，不补响应、不复位、不生成尚未授权的激励；仍有 offered/accepted/responded 事务或 unmatched 响应时必须失败。
- **环境初态与复位窗口**：`Slice3Env` 构造时把所有非时钟输入驱动为确定空闲值，再按通道打开默认 sink-ready；`reset()` 在释放后默认等待 1024 拍，越过 `RequestArb.resetFinish/resetIdx` 的推断启动门控。探测复位窗口的用例可显式传 `post_reset_cycles=0`，但普通基本事务不得把请求滞留在 `RequestBuffer` 的复位窗口误判成 TXREQ 缺失。
- **准入规则**：A 映射必须字段齐全且没有未知字段；字段值必须是整数而不是布尔别名，并按规格无符号范围检查。`opcode` 仅允许 0..7，`size` 仅允许 0..6（至多 64-byte L2 line），地址必须满足 `address % (1 << size) == 0`；同一 `source` 的未结清请求不得重号。opcode 与 param 的细粒度组合语义仍缺独立合同，不在本层臆造拒绝规则。测试只调用环境方法，不写 Picker 引脚；公开 `set_ready(channel, value)` 管理输入 ready，调用方无需访问物理引脚。
- **最小合法事务 `MIN-A-GET`**：复位释放后送一条 clean Get：`opcode=4`、`param=0`、`size=3`（8 bytes）、`source=0x23`、`address=0x2000`、`user_reqSource=0`、`user_alias=0`、`user_vaddr=0`、`user_needHint=0`、`corrupt=0`。接受判据是真实 A 握手一次；接受后不把 Driver 返回误记为响应完成，也不在等待期间额外执行 `Step()`。
- **独立判据与精度**：对 `MIN-A-GET`，clean 冷缺失由测试独立注入首/末 RXDAT beat；D 响应 expected 由输入地址、`source=0x23` 和独立保存的 refill 内容计算，不读取 DUT 输出生成。字段判据为 `opcode=AccessAckData(1)`、`param=0`、`source=0x23`、`sink=0`、`denied=0`、`echo_isKeyword=0`、`corrupt=0`，256-bit `data` 与独立 refill 中地址对应的首拍一致。`DExpectation` 固定保留规格宽度 `opcode=4,param=2,source=8,sink=8,denied=1,echo_isKeyword=1,data=256,corrupt=1`；`DResponse.widths` 记录本次实际采样宽度并共同比较，因此响应被截断会失败，调用方不能按 actual 缩小 expected。比较后由 `finish_a` 结清；未返回响应或出现额外响应都保持未完成/FAIL，不以超时或静默拍伪造 PASS。
- **真实 API 节点与完成判据**：`tests/test_basic_api.py::test_minimal_get_round_trip_on_real_dut` 带 `@pytest.mark.api` 与 `@pytest.mark.scenario("S-A-ACCEPT")`，通过公开环境 API 在真实 `DUTslice3` 上完成 A 接受、TXREQ 背压保持与地址检查、RXDAT first/last 注入、首个 D 握手、完整字段/宽度比较和有界结清。该节点只覆盖一条 `inferred` 基本事务，不等同于全部 A 场景或硬件通过；其实际 PASS/FAIL、精确 nodeid 与原始运行记录只保存在 `results/<run>/` 和后续 `docs/reviews/`，不把结果写回本规格以改变测试输入。
- **证据边界**：基础 API 自检只验证准入报错、四态顺序、默认 ready、采样宽度记录和比较路径；其中合成的 D 值不证明真实 D 响应。真实功能结果由上述 `M-A-*` 节点记录；其余 A 场景、B/C/E 路径、并发、背压组合和未确认合同仍按矩阵保持待测或 `gap`。

## 实现、检查与残余边界

- 验证模型、根 fixture、环境事务 API 与 `MIN-A-GET` 基础 API 节点已实现；其余场景测试、功能覆盖组和后续 `ut_check` 调用仍待后续阶段补齐。所有真实 DUT 比较必须使用矩阵 `id` 作为 `ut_check` 第一参数，例如 `ut_check("M-M-REFILL-FIRST-LAST", expected=..., actual=...)`，不得用常量或两份预期代替 DUT 快照。
- 场景标签只声明关联；本规格只保留当前可追溯的节点、run 与矩阵比较索引，正式逐例结果以 `results/<run>/cases.json` 和后续 `docs/reviews/` 或交付报告为准。比较器注错或模型自检不列为 DUT 结果。
- `gap` 单元集中说明：A sideband 传递、D.corrupt 组合、B 通道触发组合、C opcode 全集、E 满压力、TXREQ 满/inflight 具体路径、TXREQ/TXRSP 编码常量、RXDAT 高 4 位/迟到 beat、RXRSP opcode、snoop 语义、credit 超时、预取派生字段与响应语义、CDP 字段语义、hint 队列满去向、error 触发/时序/地址、refill latency 数值、性能计数事件映射与初值、MBIST 精确时序、复位内部寄存器与在途取消/阵列残留。补法均在矩阵 `reason` 中写明所需独立合同或定向实验。
- FC-E-PERF 保持 open；其场景 `S-E-PERF` 与 `S-E-ERROR`、`S-S-RESET-INFLIGHT` 标为 `deferred`，对应矩阵行为 `gap`，不计入通过范围。所有 18 条 requirement 目前仍无 `confirmed` 依据，本轮不宣称硬件通过。

## 结构化验证规格

```yaml
kind: verification
dut: slice3
behavior_matrix:
- id: M-A-ACCEPT-ONCE
  scenario: S-A-ACCEPT
  checkpoint: CK-A-ACCEPT
  outcome: 每个 io_in_a_valid&&io_in_a_ready 上升沿的请求恰好被接受并消费一次，无丢失或重复接受
  status: planned
- id: M-A-ACCEPT-ADDR
  scenario: S-A-ACCEPT
  checkpoint: CK-A-ACCEPT
  outcome: 缺失请求的 io_out_tx_req_bits_addr 保持输入 address[47:8]/[5:0] 且 bits[7:6]=2'h3（bits[7:6] 不进入内部 tag/set/off）
  status: planned
- id: M-A-ACCEPT-HOLD
  scenario: S-A-ACCEPT
  checkpoint: CK-A-ACCEPT
  outcome: io_in_a_ready=0 期间请求端保持 payload 时 DUT 不消费且不产生副作用，首个 ready=1 上升沿一次性接受且字段不变
  status: planned
- id: M-A-ACCEPT-BACKPRESSURE
  scenario: S-A-ACCEPT
  checkpoint: CK-A-ACCEPT
  outcome: 连续合法 A 请求在 ready 间歇或持续为 1 时全部进入，不因 ready 抖动重复或丢弃
  status: planned
- id: M-A-ACCEPT-SIDEBAND
  scenario: S-A-ACCEPT
  checkpoint: CK-A-ACCEPT
  outcome: user_reqSource/user_alias/user_vaddr/user_needHint 随请求进入内部任务并影响下游行为
  status: gap
  reason: 这些 sideband 字段没有独立顶层回显端口，其语义只经 l2Miss/预取训练/hint 等下游间接体现且映射未确认；需确认各字段独立合同后定义间接比较。
- id: M-A-HIT-D-ONCE
  scenario: S-A-HIT-D
  checkpoint: CK-A-HIT-RESP
  outcome: 每个被接受命中请求在 io_in_d_valid&&io_in_d_ready 上升沿恰好一次握手，source/opcode/param 与请求身份一致，读数据逐字节匹配独立行模型
  status: planned
- id: M-A-HIT-D-HOLD
  scenario: S-A-HIT-D
  checkpoint: CK-A-HIT-RESP
  outcome: io_in_d_ready=0 期间 io_in_d_valid 与全部 io_in_d_bits_* 保持稳定，恢复后单次握手且字段与保持前相同
  status: planned
- id: M-A-HIT-D-IDLE
  scenario: S-A-HIT-D
  checkpoint: CK-A-HIT-RESP
  outcome: 无在途命中请求的空闲窗口内 io_in_d_valid 保持 0，不产生虚假响应
  status: planned
- id: M-A-HIT-D-CORRUPT
  scenario: S-A-HIT-D
  checkpoint: CK-A-HIT-RESP
  outcome: 输入 A corrupt 与存储/refill 损坏到 D.bits_corrupt 的组合映射
  status: gap
  reason: D.bits_corrupt 与 A.corrupt、目录/数据错误位和 refill corrupt 的精确组合关系无独立 TileLink 或微架构合同；需确认后构造单因子对照，当前不臆造期望。
- id: M-A-HIT-MULTI-ONCE
  scenario: S-A-HIT-MULTI
  checkpoint: CK-A-HIT-RESP
  outcome: 多 source 并发下每个 source 恰好收到一个匹配响应，无错配、重复或丢失
  status: planned
- id: M-A-HIT-MULTI-IDENTITY
  scenario: S-A-HIT-MULTI
  checkpoint: CK-A-HIT-RESP
  outcome: 不同 source 的 D 响应允许乱序但响应字段/数据始终配回其源请求，不串源
  status: planned
- id: M-A-HIT-B-ONCE
  scenario: S-A-HIT-B
  checkpoint: CK-A-HIT-RESP
  outcome: 每个已触发 B 响应的操作在 io_in_b_valid&&io_in_b_ready 上升沿恰好一次握手，opcode/param/address/data 与独立协议模型一致
  status: planned
- id: M-A-HIT-B-HOLD
  scenario: S-A-HIT-B
  checkpoint: CK-A-HIT-RESP
  outcome: io_in_b_ready=0 期间 io_in_b_valid 与全部 bits 保持稳定，恢复后只握手一次
  status: planned
- id: M-A-HIT-B-TRIGGER
  scenario: S-A-HIT-B
  checkpoint: CK-A-HIT-RESP
  outcome: 哪些合法上游事务组合必然触发 B 通道（probe/grant/releaseAck）及对应 opcode
  status: gap
  reason: B 通道触发事务集合与字段编码未在独立合同中定义，当前只能对已构造触发后核对握手与字段；需确认触发条件全集。
- id: M-A-C-ACCEPT
  scenario: S-A-C-RELEASE
  checkpoint: CK-A-C-CHANNEL
  outcome: 每个 io_in_c_valid&&io_in_c_ready 上升沿恰接受一条 C 请求，ready=0 期间无消费
  status: planned
- id: M-A-C-RELEASE-DATA
  scenario: S-A-C-RELEASE
  checkpoint: CK-A-C-CHANNEL
  outcome: ReleaseData 的 data 经后续 TXREQ/TXDAT 写回或目录更新与输入数据逐字节一致，地址与 be 与请求对应
  status: planned
- id: M-A-C-INVALIDATE
  scenario: S-A-C-RELEASE
  checkpoint: CK-A-C-CHANNEL
  outcome: 释放/失效后同地址 A 访问按独立目录模型表现为失效或重新缺失，无关行数据不变
  status: planned
- id: M-A-C-BACKPRESSURE
  scenario: S-A-C-RELEASE
  checkpoint: CK-A-C-CHANNEL
  outcome: io_in_c_ready=0 时 C 端保持请求，接受前无释放/写回副作用，恢复后只发生一次
  status: planned
- id: M-A-C-CONCURRENT
  scenario: S-A-C-RELEASE
  checkpoint: CK-A-C-CHANNEL
  outcome: C 请求与并发 A 缺失、B/D 响应交错时各自完成义务均结清且不串源串地址
  status: planned
- id: M-A-C-OPCODE-ENC
  scenario: S-A-C-RELEASE
  checkpoint: CK-A-C-CHANNEL
  outcome: 合法 C opcode/param 全集及 c_valid&&(~r_counter|last)&&~opcode[1] 响应路径的精确语义
  status: gap
  reason: C 通道合法 opcode/param 取值集合与响应/释放路径缺独立协议合同；需确认合法输入域后定义完整比较。
- id: M-A-E-MATCH
  scenario: S-A-E-RECOVER
  checkpoint: CK-A-C-CHANNEL
  outcome: 与已发 Grant/GrantData sink 匹配的 E 使对应 grant 义务结清（后续路径可继续完成且无额外响应）
  status: planned
- id: M-A-E-CONTROL
  scenario: S-A-E-RECOVER
  checkpoint: CK-A-C-CHANNEL
  outcome: 未授予或重复 sink 的 E 不产生虚假释放或额外响应，其他在途请求仍完整完成
  status: planned
- id: M-A-E-PRESSURE
  scenario: S-A-E-RECOVER
  checkpoint: CK-A-C-CHANNEL
  outcome: grantBuffer 近满/满时 E 回收丢失或错乱的可观察终态
  status: gap
  reason: E 的内部回收副作用无直接端口且无 grantBuffer 占用计数；需先确认可构造的满压力口径（并发 B grant 数与后续完成）再定义定向实验。
- id: M-M-ALLOC-TXNID
  scenario: S-M-ALLOC-FILL
  checkpoint: CK-M-ALLOC
  outcome: MSHR 缺失请求的 TXREQ txnID 高 4 bit 为 0、低 8 bit 在 0..15 且并发未完成请求互不重号
  status: planned
- id: M-M-ALLOC-ONCE
  scenario: S-M-ALLOC-FILL
  checkpoint: CK-M-ALLOC
  outcome: 每条缺失请求获得匹配 refill 后恰好完成一次 D 响应，数据与独立 refill 输入一致
  status: planned
- id: M-M-ALLOC-NO-REFILL
  scenario: S-M-ALLOC-FILL
  checkpoint: CK-M-ALLOC
  outcome: 未注入匹配 refill 的缺失请求在观察窗口内不产生 D 响应，无伪造完成
  status: planned
- id: M-M-ALLOC-TXNID-REUSE
  scenario: S-M-ALLOC-FILL
  checkpoint: CK-M-ALLOC
  outcome: MSHR 释放后 txnID 的复用时机与迟到 CHI 响应关系
  status: gap
  reason: txnID 复用规则与 CHI 服务端迟到响应约束未确认（OP-05）；当前只核对并发唯一性，不定义复用后迟到响应的期望。
- id: M-M-ALLOC-SAME-LINE
  scenario: S-M-ALLOC-MERGE
  checkpoint: CK-M-ALLOC
  outcome: 同 line 并发多源请求全部按 source 结清且各收到正确 refill 数据，无丢失或重复响应
  status: planned
- id: M-M-ALLOC-DIFF-LINE
  scenario: S-M-ALLOC-MERGE
  checkpoint: CK-M-ALLOC
  outcome: 并发多条不同 line 缺失互不串用 txnID/refill 数据，每个 source 恰好一次正确响应
  status: planned
- id: M-M-ALLOC-RETRY-BOUNDED
  scenario: S-M-ALLOC-MERGE
  checkpoint: CK-M-ALLOC
  outcome: mshrRetry 的触发条件、最大重试次数、公平性与有界收敛
  status: gap
  reason: 重试策略由实现自由度决定且缺独立微架构合同；需确认重试触发与上界后才能设置收敛判据。
- id: M-M-ALLOC-CAPACITY-BLOCK
  scenario: S-M-ALLOC-CAPACITY
  checkpoint: CK-M-ALLOC
  outcome: 16 条在途未完成时第 17 条被阻塞（io_in_a_ready=0 或未出现第 17 个 TXREQ），不越界复用未释放槽
  status: planned
- id: M-M-ALLOC-CAPACITY-RECOVER
  scenario: S-M-ALLOC-CAPACITY
  checkpoint: CK-M-ALLOC
  outcome: 释放 1 个槽后第 17 条被接受并在其 refill 后恰好完成一次，原 16 条数据/完成不受影响
  status: planned
- id: M-M-ALLOC-INFLIGHT-FULL
  scenario: S-M-ALLOC-CAPACITY
  checkpoint: CK-M-ALLOC
  outcome: TXREQ inflight 计数满（pipeStatusVec 计数达 16）时 A/C/RequestArb 具体背压路径
  status: gap
  reason: inflight 计数满载与 MSHR 容量满的阻塞接法（哪一级 ready 被屏蔽）缺独立微架构合同；当前只检查外部阻塞与恢复结果，具体路径待确认。
- id: M-M-REFILL-FIRST-LAST
  scenario: S-M-REFILL-BEATS
  checkpoint: CK-M-REFILL
  outcome: 仅 dataID=0(first) 与 dataID=2(last) 进入 MSHR 响应，last 到达后请求恰好完成一次
  status: planned
- id: M-M-REFILL-BEAT-MASK
  scenario: S-M-REFILL-BEATS
  checkpoint: CK-M-REFILL
  outcome: RXDAT 每拍写 refillBuf 且 beatMask={last,first}：中间 beat(dataID=1/3) 不覆盖半行，first/last 分别写低/高 256-bit 半行，读回行数据匹配标记字
  status: planned
- id: M-M-REFILL-INCOMPLETE
  scenario: S-M-REFILL-BEATS
  checkpoint: CK-M-REFILL
  outcome: 只收到 first 或中间 beat 而未见 last 时请求不得完成，也不返回伪造完整行
  status: planned
- id: M-M-REFILL-NOTIFY
  scenario: S-M-REFILL-BEATS
  checkpoint: CK-M-REFILL
  outcome: 匹配 refill 完成时 io_dataRefill_valid 在有限窗口内出现该 MSHR 的通知（不检查未确认的 latency 数值）
  status: planned
- id: M-M-EVICT-DIRTY-WB
  scenario: S-M-EVICT-DIRTY
  checkpoint: CK-M-EVICT
  outcome: 脏 victim 被逐出时产生一次 TXREQ+TXDAT 写回，地址匹配 victim、512-bit 数据按 beat 拼接且 be 覆盖有效字节与独立脏行模型逐字节一致
  status: planned
- id: M-M-EVICT-DIRTY-REACCESS
  scenario: S-M-EVICT-DIRTY
  checkpoint: CK-M-EVICT
  outcome: 写回后再次访问 victim 地址表现为缺失并重新 TXREQ，新 tag 行命中并返回其数据
  status: planned
- id: M-M-EVICT-NO-EXTRA
  scenario: S-M-EVICT-DIRTY
  checkpoint: CK-M-EVICT
  outcome: 一次替换只为脏 victim 产生写回，不额外写回其他 7 个 way 的数据
  status: planned
- id: M-M-EVICT-CLEAN-NO-WB
  scenario: S-M-EVICT-CLEAN
  checkpoint: CK-M-EVICT
  outcome: 干净 victim 被替换时不产生 TXDAT 数据写回
  status: planned
- id: M-M-EVICT-CLEAN-INVAL
  scenario: S-M-EVICT-CLEAN
  checkpoint: CK-M-EVICT
  outcome: 干净 victim 被无效化（后续读缺失并重新 TXREQ），其余 way 数据不变
  status: planned
- id: M-M-EVICT-WAY-REUSE
  scenario: S-M-EVICT-CLEAN
  checkpoint: CK-M-EVICT
  outcome: 替换释放的 way 可承载新行，后续访问新行命中且 set 未再次填满前不产生额外替换
  status: planned
- id: M-M-EVICT-REPL-POLICY
  scenario: S-M-EVICT-CLEAN
  checkpoint: CK-M-EVICT
  outcome: 替换路选择策略以及 channel/opcode/reqSource/prefetch 对选路的影响
  status: gap
  reason: 替换策略与优先级缺独立微架构规格（设计规格 next_action 待确认）；无法独立判定选中哪一 way，仅能核对最终写回内容与状态。
- id: M-T-REQ-ADDR
  scenario: S-T-REQ-MISS
  checkpoint: CK-T-REQ
  outcome: TXREQ addr 的 bits[47:8]/[5:0] 与已接受请求一致且 bits[7:6]=2'h3，来自输入 bits[7:6]=0..3 的请求均如此
  status: planned
- id: M-T-REQ-TXNID
  scenario: S-T-REQ-MISS
  checkpoint: CK-T-REQ
  outcome: MSHR 缺失请求 TXREQ txnID 高 4 bit 为 0、低 8 bit 在 0..15 且并发不重号
  status: planned
- id: M-T-REQ-HOLD
  scenario: S-T-REQ-MISS
  checkpoint: CK-T-REQ
  outcome: io_out_tx_req_ready=0 期间 io_out_tx_req_valid 与全部 bits 稳定，恢复后仅握手一次
  status: planned
- id: M-T-REQ-ONCE
  scenario: S-T-REQ-MISS
  checkpoint: CK-T-REQ
  outcome: 每个已接受请求恰好出现一次 TXREQ 握手，无丢包/重复；无请求时 valid 不虚假置起
  status: planned
- id: M-T-REQ-PIPE-ATTR
  scenario: S-T-REQ-MISS
  checkpoint: CK-T-REQ
  outcome: pipe 路径请求在 TXREQ 上 qos=4'hE、order=2'h0、snpAttr=1，且 txnID/addr/opcode 与触发事务一致
  status: planned
- id: M-T-REQ-FIELDS
  scenario: S-T-REQ-MISS
  checkpoint: CK-T-REQ
  outcome: qos/memAttr_*/pCrdType/likelyshared/allowRetry/returnNID/returnTxnID/stashNIDValid/ns/lpIDWithPadding/snoopMe/expCompAck/tagOp/traceTag/MPAM/rsvdc
    的编码与默认值
  status: gap
  reason: 这些非地址字段缺独立 CHI/微架构编码合同；实现将其大部分置 0 只是观察事实，不能作为独立期望；需负责人提供字段编码规则。
- id: M-T-REQ-QUEUE-BOUND
  scenario: S-T-REQ-FULL
  checkpoint: CK-T-REQ
  outcome: tx_req_ready=0 时最多 16 个缺失请求被队列/在途容量容纳，第 17 个被阻塞；ready 恢复后已容纳者各握手一次不丢失
  status: planned
- id: M-T-REQ-INFLIGHT-BLOCK
  scenario: S-T-REQ-FULL
  checkpoint: CK-T-REQ
  outcome: 16 个在途 MSHR 请求未获结清时 TXREQ 不发出第 17 个不同 txnID 的 MSHR 请求
  status: planned
- id: M-T-RSP-FIELDS
  scenario: S-T-RSP-SNOOP
  checkpoint: CK-T-DAT-RSP
  outcome: snoop 响应在 TXRSP 上 tgtID/txnID 与 snoop 对应，resp/respErr/fwdState/cBusy 与独立命中模型一致
  status: planned
- id: M-T-DAT-BEATS
  scenario: S-T-RSP-SNOOP
  checkpoint: CK-T-DAT-RSP
  outcome: 需要转发数据的 snoop 在 TXDAT 上按 dataID 顺序输出完整 beat，txnID/homeNID/opcode/be/data 与独立行模型一致
  status: planned
- id: M-T-DAT-PARITY
  scenario: S-T-RSP-SNOOP
  checkpoint: CK-T-DAT-RSP
  outcome: TXDAT 每 beat 的 dataCheck[31:0] 满足每字节偶校验 dataCheck[i]==~^data[8i+7:8i]，clean 数据 poison==0
  status: planned
- id: M-T-RSP-HOLD
  scenario: S-T-RSP-SNOOP
  checkpoint: CK-T-DAT-RSP
  outcome: tx_rsp_ready=0 或 tx_dat_ready=0 期间对应 valid 与全部 bits 保持稳定，恢复后各握手一次
  status: planned
- id: M-T-RSP-IDLE
  scenario: S-T-RSP-SNOOP
  checkpoint: CK-T-DAT-RSP
  outcome: 无 snoop/写回触发时 TXRSP/TXDAT valid 不虚假置起
  status: planned
- id: M-T-RSP-CODING
  scenario: S-T-RSP-SNOOP
  checkpoint: CK-T-DAT-RSP
  outcome: TXRSP/TXDAT opcode/cBusy/fwdState/dataSource/ccID 的精确编码与语义
  status: gap
  reason: CHI opcode、cBusy/fwdState、dataSource/ccID 编码缺独立协议文档；当前只比较可推导字段与数据/校验关系，编码常量待确认。
- id: M-T-DAT-WB-BEATS
  scenario: S-T-DAT-WB
  checkpoint: CK-T-DAT-RSP
  outcome: 写回 TXDAT 的 txnID 与对应 TXREQ 写回请求配对，多 beat 按 dataID 顺序输出、be 覆盖有效字节、data/dataCheck 与独立 victim 行一致
  status: planned
- id: M-R-RXDAT-FIRSTLAST
  scenario: S-R-RXDAT-DATA
  checkpoint: CK-R-RSP-DAT
  outcome: 仅 dataID=0/2 触发 MSHR 响应并在 dataID=2 完成恰好一次，中间 dataID=1/3 不单独完成请求
  status: planned
- id: M-R-RXDAT-EVERYBEAT
  scenario: S-R-RXDAT-DATA
  checkpoint: CK-R-RSP-DAT
  outcome: 每个 valid RXDAT beat 写入 refillBuf，first/last 写对应 256-bit 半行、中间 beat beatMask=00 不覆盖，读回行匹配独立标记字
  status: planned
- id: M-R-RXDAT-INCOMPLETE
  scenario: S-R-RXDAT-DATA
  checkpoint: CK-R-RSP-DAT
  outcome: 仅收到 first 或 middle beat 而未收到 last 时不完成请求、不返回伪造完整行
  status: planned
- id: M-R-RXDAT-UNMATCHED
  scenario: S-R-RXDAT-DATA
  checkpoint: CK-R-RSP-DAT
  outcome: txnID 低 8 位超出 0..15（如 0x20/0xFF）的 RXDAT 不完成或破坏在途 MSHR，随后合法 refill 仍正常完成一次
  status: planned
- id: M-R-RXDAT-TXNID-WIDTH
  scenario: S-R-RXDAT-DATA
  checkpoint: CK-R-RSP-DAT
  outcome: RXDAT txnID 高 4 位非零时应匹配还是判为不匹配
  status: gap
  reason: RTL 仅用 txnID[7:0] 匹配（高 4 位被忽略），而 OP-05 提醒外部可能要求高 4 位为 0；两种解释冲突，需独立 CHI txnID 分配合同确认后再定义期望。
- id: M-R-RXDAT-LATE
  scenario: S-R-RXDAT-DATA
  checkpoint: CK-R-RSP-DAT
  outcome: 请求完成并释放 MSHR 后到达的重复/迟到 RXDAT beat 与后续 MSHR 复用同一 txnID 时的行为
  status: gap
  reason: 迟到 beat 与槽复用之间的隔离责任未在独立合同中定义；需确认后构造复用窗口对照，当前不臆造期望。
- id: M-R-RXDAT-CORRUPT-CLEAN
  scenario: S-R-RXDAT-CORRUPT
  checkpoint: CK-R-RSP-DAT
  outcome: clean 或 respErr=2'b01 注入后读取该行 D.corrupt=0 且数据等于注入行
  status: planned
- id: M-R-RXDAT-CORRUPT-SRC
  scenario: S-R-RXDAT-CORRUPT
  checkpoint: CK-R-RSP-DAT
  outcome: respErr=2'b10、respErr=2'b11、poison 任意非零、任一 byte lane dataCheck 奇偶失配分别使后续读 D.corrupt=1
  status: planned
- id: M-R-RXDAT-ERR-PROP
  scenario: S-R-RXDAT-CORRUPT
  checkpoint: CK-R-RSP-DAT
  outcome: respErr/poison 除 corrupt 外的下游传播（denied、错误上报、TXDAT poison/dataCheck 回传）
  status: gap
  reason: 错误响应是否映射 denied、何时触发错误上报与写回 poison 语义未确认（OP-06）；需独立错误/协议规格。
- id: M-R-RXRSP-ACCEPT
  scenario: S-R-RXRSP
  checkpoint: CK-R-RSP-DAT
  outcome: io_out_rx_rsp_valid=1 的每个上升沿被无条件计入（不依赖 ready），txnID[7:0] 指向的 MSHR 状态被更新且随后合法 refill 正常结清
  status: planned
- id: M-R-RXRSP-UNMATCHED
  scenario: S-R-RXRSP
  checkpoint: CK-R-RSP-DAT
  outcome: txnID 低 8 位=0xFF 的不匹配 RXRSP 不完成/破坏在途请求，无额外 query 或响应，后续合法 refill 仍结清一次
  status: planned
- id: M-R-RXRSP-OPCODE
  scenario: S-R-RXRSP
  checkpoint: CK-R-RSP-DAT
  outcome: RXRSP opcode 编码集合与 RetryAck/PCrdGrant/CompAck 等各码值对应的状态更新语义
  status: gap
  reason: 缺独立 CHI RSP opcode 映射文档；当前仅定义匹配/不匹配与无破坏性比较，具体码值语义待确认。
- id: M-R-SNP-ACCEPT
  scenario: S-R-SNP-HIT
  checkpoint: CK-R-SNP
  outcome: io_out_rx_snp_valid&&io_out_rx_snp_ready 上升沿恰接受一条 snoop；ready=0 期间输入保持时不提前产生响应
  status: planned
- id: M-R-SNP-HIT-RSP
  scenario: S-R-SNP-HIT
  checkpoint: CK-R-SNP
  outcome: 驻留行 snoop 命中时按 retToSrc/doNotGoToSD 生成一次 TXRSP（retToSrc=1 时附 TXDAT 数据），txnID/srcID/tgtID 与 snoop 对应，数据匹配独立行模型
  status: planned
- id: M-R-SNP-UNRELATED
  scenario: S-R-SNP-HIT
  checkpoint: CK-R-SNP
  outcome: snoop 目标行之外的其他行在 snoop 后数据/命中行为不变，无重复释放
  status: planned
- id: M-R-SNP-SEMANTICS
  scenario: S-R-SNP-HIT
  checkpoint: CK-R-SNP
  outcome: doNotGoToSD/retToSrc/MPAM/ns 的完整语义与 snoop 命中状态机（是否转发 SD、是否修改目录状态）
  status: gap
  reason: 缺独立 CHI snoop 协议/微架构合同（OP-04 未闭）；当前只比较可推导的响应与数据，状态机细节待确认。
- id: M-R-SNP-MISS-RSP
  scenario: S-R-SNP-MISS
  checkpoint: CK-R-SNP
  outcome: 未驻留行的 snoop 产生规定的缺失响应一次，不返回其他行数据、不产生虚假写回
  status: planned
- id: M-R-SNP-MISS-STATE
  scenario: S-R-SNP-MISS
  checkpoint: CK-R-SNP
  outcome: 缺失 snoop 后该地址不被错误装入缓存，后续 A 访问按缺失处理
  status: planned
- id: M-R-SNP-CONCUR-ONCE
  scenario: S-R-SNP-CONCUR
  checkpoint: CK-R-SNP
  outcome: snoop 与并发 A 请求各自恰好一次响应且数据/字段正确，交错无死锁、重复或串用
  status: planned
- id: M-R-CRED-QUERY
  scenario: S-R-CRED-PAIR
  checkpoint: CK-R-CRED
  outcome: 匹配 txnID 的 RetryAck 后对应槽 io_pCrd_i_query_valid 置起，pCrdType 与 srcID 等于注入 RetryAck 字段
  status: planned
- id: M-R-CRED-HOLD
  scenario: S-R-CRED-PAIR
  checkpoint: CK-R-CRED
  outcome: io_pCrd_i_grant 未置起时 query_valid 与字段跨多拍保持，不丢失或提前撤销
  status: planned
- id: M-R-CRED-GRANT
  scenario: S-R-CRED-PAIR
  checkpoint: CK-R-CRED
  outcome: io_pCrd_i_grant=1 在上升沿被消费一次，对应 query 撤销/转为完成，其他槽不受影响
  status: planned
- id: M-R-CRED-MULTI
  scenario: S-R-CRED-PAIR
  checkpoint: CK-R-CRED
  outcome: 多槽并发 RetryAck 与错峰 grant 时槽 i 与 MSHR i 一一配对，无跨槽串扰或丢失
  status: planned
- id: M-R-CRED-TIMEOUT
  scenario: S-R-CRED-PAIR
  checkpoint: CK-R-CRED
  outcome: credit 未获 grant 时的超时/释放策略与 grant 保持宽度
  status: gap
  reason: 超时与释放规则无独立合同（设计规格 next_action 待确认）；当前仅检查 query 保持与 grant 消费，不设超时期望。
- id: M-P-REQ-PRIO
  scenario: S-P-REQ-PRIO
  checkpoint: CK-P-REQ
  outcome: A 与预取同时 valid 时 A 被接受且 io_prefetch_req_ready 被 io_in_a_valid 组合屏蔽；A 撤销后预取被接受、不丢失
  status: planned
- id: M-P-REQ-REACCEPT
  scenario: S-P-REQ-PRIO
  checkpoint: CK-P-REQ
  outcome: A 优先导致的预取延后在 A 结清后仍能完成（被接受并产生对应响应/缓存后果）
  status: planned
- id: M-P-REQ-IDLE-ACCEPT
  scenario: S-P-REQ-IDLE
  checkpoint: CK-P-REQ
  outcome: A 无效且 task_ready 时合法预取在 io_prefetch_req_valid&&io_prefetch_req_ready 上升沿被接受并产生对应响应/缓存后果
  status: planned
- id: M-P-REQ-MAP-ADDR
  scenario: S-P-REQ-IDLE
  checkpoint: CK-P-REQ
  outcome: 预取映射后的 tag/set/off 经命中/缺失与 TXREQ 地址可观察：tag=tag[31:2]、set={tag[1:0],set[9:2]}、off=0，set[1:0] 被丢弃
  status: planned
- id: M-P-REQ-MAP-FIELDS
  scenario: S-P-REQ-IDLE
  checkpoint: CK-P-REQ
  outcome: needT/fromL2pft/corrupt=0/needHint=0/cdpPfDepth 等预取派生字段的传递
  status: gap
  reason: 这些派生字段没有独立顶层回显端口，只能经 train/hint/CDP 等下游间接观察；需确认间接映射与期望后再定义比较。
- id: M-P-REQ-RESP
  scenario: S-P-REQ-IDLE
  checkpoint: CK-P-REQ
  outcome: io_prefetch_resp_valid 的响应 opcode/param/data 语义与完成条件
  status: gap
  reason: 预取响应由 GrantBuffer 驱动但响应编码与完成条件未在独立合同中定义；需确认后再设期望。
- id: M-P-TRAIN-ONCE
  scenario: S-P-TRAIN
  checkpoint: CK-P-TRAIN
  outcome: 每次预取命中/缺失事件在有限窗口内产生一次 io_prefetch_train_valid，事件数与输出数一致
  status: planned
- id: M-P-TRAIN-FIELDS
  scenario: S-P-TRAIN
  checkpoint: CK-P-TRAIN
  outcome: train 输出 tag/set/needT/source/vaddr/pfsource/reqsource 与独立请求模型一致，hit 与独立命中状态一致
  status: planned
- id: M-P-TRAIN-IDLE
  scenario: S-P-TRAIN
  checkpoint: CK-P-TRAIN
  outcome: 无预取/访问事件时 io_prefetch_train_valid 与 io_cdp_triggers_valid 保持 0
  status: planned
- id: M-P-TRAIN-CDP
  scenario: S-P-TRAIN
  checkpoint: CK-P-TRAIN
  outcome: CDP 触发事件在 io_cdp_triggers_valid 输出一次，data/pfDepth/pfSource/isHit 与独立事件模型一致
  status: planned
- id: M-P-TRAIN-CDP-SEMANTICS
  scenario: S-P-TRAIN
  checkpoint: CK-P-TRAIN
  outcome: cdp_vpn_train_valid/cdp_filter_train_hit/cdp_filter_train_evict/is_cdp_train/is_other_train 与 evict_tag/evict_set
    的触发条件
  status: gap
  reason: 缺独立预取/CDP 规格，字段触发条件与 evict 选择规则未定义；当前保留 gap，不臆造期望。
- id: M-P-HINT-ONCE
  scenario: S-P-HINT
  checkpoint: CK-P-HINT
  outcome: 每个合法 hint 事件恰好产生一次 io_l1Hint_valid&&io_l1Hint_ready 握手，sourceId/isKeyword/hasData 与独立事件表一致
  status: planned
- id: M-P-HINT-ISDCACHE
  scenario: S-P-HINT
  checkpoint: CK-P-HINT
  outcome: sourceId[7:6]==0 且 sourceId[5:0]<0x24 时 isDcache=1，0x24/0x3F/0x40 及高位非零时为 0
  status: planned
- id: M-P-HINT-HOLD
  scenario: S-P-HINT
  checkpoint: CK-P-HINT
  outcome: io_l1Hint_ready=0 期间 valid 与 bits 稳定，恢复后恰一次握手，无丢失/重复
  status: planned
- id: M-P-HINT-SUPPRESS
  scenario: S-P-HINT
  checkpoint: CK-P-HINT
  outcome: hasData 的响应握手后下一拍抑制 valid/deq_ready，不产生重复 hint
  status: planned
- id: M-P-HINT-PRESSURE
  scenario: S-P-HINT
  checkpoint: CK-P-HINT
  outcome: hint 队列压力下事件计数守恒、背压后按序全部输出不丢失
  status: planned
- id: M-P-HINT-S1FULL
  scenario: S-P-HINT
  checkpoint: CK-P-HINT
  outcome: io_hint_s1QueueFull 触发及队列满背压向上游的具体接口行为
  status: gap
  reason: io_hint_s1QueueFull 为 MainPipe 内部信号、不导出到顶层；其背压传播到 A/C/预取的具体路径未确认，需独立微架构/接口合同。
- id: M-E-L2MISS-LEVEL
  scenario: S-E-L2MISS
  checkpoint: CK-E-ERROR
  outcome: reqSource∈{2,3} 的 channel[0] MSHR 在途期间 io_l2Miss 跨多拍保持电平有效，全部结清后为 0，不以单拍脉冲解释
  status: planned
- id: M-E-L2MISS-SOURCE-FILTER
  scenario: S-E-L2MISS
  checkpoint: CK-E-ERROR
  outcome: 仅 reqSource∉{2,3} 的缺失在途时 io_l2Miss 保持 0，不误报
  status: planned
- id: M-E-L2MISS-MULTI
  scenario: S-E-L2MISS
  checkpoint: CK-E-ERROR
  outcome: 多个目标 MSHR 并发时 io_l2Miss 仍为 OR 电平，单个结清不误降，全部结清才为 0
  status: planned
- id: M-E-REFILL-NOTIFY
  scenario: S-E-DATAREFILL
  checkpoint: CK-E-ERROR
  outcome: 每次 refill 完成对应 MSHR 时 io_dataRefill_valid 在有限窗口内置起，无 refill 的空闲窗口不虚假置起
  status: planned
- id: M-E-REFILL-LATENCY
  scenario: S-E-DATAREFILL
  checkpoint: CK-E-ERROR
  outcome: io_dataRefill_bits_latency 的计时起止、优先级选择规则与多 refill 并发时事件合并/选择
  status: gap
  reason: 缺独立性能/refill 事件规格（OP-06）；当前只记录延迟观测，不设数值期望。
- id: M-E-ERROR-REG
  scenario: S-E-ERROR
  checkpoint: CK-E-ERROR
  outcome: io_error_valid（带异步 reset）与 io_error_bits_valid/address（无 reset）的拍级寄存关系
  status: gap
  reason: 无法在缺少合法错误触发源合同的情况下可靠触发 l2TagError_s5/toDS_error_s5，且 error 持续/重叠语义未定义（OP-06）；需独立错误规格。
- id: M-E-ERROR-ADDR
  scenario: S-E-ERROR
  checkpoint: CK-E-ERROR
  outcome: io_error_bits_address[45:0]={tag[29:0],set[9:0],off[5:0]}（丢弃地址 bits[7:6]）与触发任务对应
  status: gap
  reason: 错误触发任务不可独立构造，地址压缩合同也未确认（OP-01/OP-06）；当前不臆造期望。
- id: M-E-ERROR-PERSIST
  scenario: S-E-ERROR
  checkpoint: CK-E-ERROR
  outcome: error_valid/bits_valid 的脉冲宽度、是否持续/重复与 reset 异步关系
  status: gap
  reason: error 时序语义缺独立规格（OP-06）；需确认后逐拍比较。
- id: M-E-PERF-MAP
  scenario: S-E-PERF
  checkpoint: CK-E-PERF
  outcome: io_perf_{0,1,3..16}_value 每个计数器的事件映射与两级寄存延迟
  status: gap
  reason: 性能计数器事件映射未在资料中定义（OP-07，FC-E-PERF open）；需独立性能规格。
- id: M-E-PERF-WRAP
  scenario: S-E-PERF
  checkpoint: CK-E-PERF
  outcome: 6-bit 计数器回绕与清零规则
  status: gap
  reason: 缺独立性能/清零规格（OP-07）；无 reset 且初态不可假定。
- id: M-E-PERF-INIT
  scenario: S-E-PERF
  checkpoint: CK-E-PERF
  outcome: 复位后性能计数初值及与未复位寄存器责任
  status: gap
  reason: 寄存器无 reset，初态无合同（OP-09）；不能假定为 0，需确认初始化/清零流程。
- id: M-S-MBIST-PIPE0-WR-RD
  scenario: S-S-MBIST-PIPE
  checkpoint: CK-S-MBIST
  outcome: 0x47..0x50 阵列写后读回的 outdata[147:0] 等于独立写读模型，addr 截断为 addr[9:0]、be 用 be[7:0]
  status: planned
- id: M-S-MBIST-PIPE1-WR-RD
  scenario: S-S-MBIST-PIPE
  checkpoint: CK-S-MBIST
  outcome: 0x51..0x58 阵列写后读回低 137 bit 等于独立模型，be 用 be[0]、addr 用 addr[12:0]，高 11 bit 为 0
  status: planned
- id: M-S-MBIST-ALL
  scenario: S-S-MBIST-PIPE
  checkpoint: CK-S-MBIST
  outcome: mbist_all=1 时两条 pipeline 均被激活并广播，覆盖全部 18 个目标数组
  status: planned
- id: M-S-MBIST-NON-TARGET
  scenario: S-S-MBIST-PIPE
  checkpoint: CK-S-MBIST
  outcome: array 非 0x47..0x58 且 mbist_all=0 时不激活：不产生新 ack、不更新 outdata，后续目标请求不受污染
  status: planned
- id: M-S-MBIST-TIMING
  scenario: S-S-MBIST-PIPE
  checkpoint: CK-S-MBIST
  outcome: be/addr/indata/addr_rd 的 activated&(readen|writeen) 锁存门控、reqReg 每拍寄存、ack/outdata 精确延迟与 SRAM 宏读写语义
  status: gap
  reason: 精确时序与 SRAM 宏行为需 DFT/SRAM 包装合同确认（设计规格 FC-S-MBIST next_action）；当前只核对可推导的写读回与 ack 关系。
- id: M-S-RESET-QUIET
  scenario: S-S-RESET-IDLE
  checkpoint: CK-S-RESET
  outcome: 复位期间与释放后的空窗口内无未请求的 D/B/TXREQ/TXRSP/TXDAT/L1Hint/train/CDP/dataRefill/error_valid 有效输出
  status: planned
- id: M-S-RESET-FIRST-TXN
  scenario: S-S-RESET-IDLE
  checkpoint: CK-S-RESET
  outcome: 复位释放后首个合法 A 请求被正常接受并在有限窗口内完成，数据/字段符合独立模型
  status: planned
- id: M-S-RESET-REG-SCOPE
  scenario: S-S-RESET-IDLE
  checkpoint: CK-S-RESET
  outcome: 可观察复位范围：io_error_valid 与 L2Slice 控制经 reset 清零，io_error_bits_*、io_perf_*、bore outdata(pipelineDataOutReg) 不被 reset
    清零
  status: planned
- id: M-S-RESET-INTERNAL
  scenario: S-S-RESET-IDLE
  checkpoint: CK-S-RESET
  outcome: releaseBufResp_s3_valid 等无直接顶层端口的内部寄存器 reset 归属
  status: gap
  reason: 内部寄存器不可直接观察，其 reset 影响只能经间接响应推断；需确认可区分实验后再定义比较。
- id: M-S-RESET-INFLIGHT-CANCEL
  scenario: S-S-RESET-INFLIGHT
  checkpoint: CK-S-RESET
  outcome: 有在途 MSHR/TXREQ/A 请求时 reset 的取消边界与旧响应终态
  status: gap
  reason: 在途取消边界与 reset 生效沿/最小脉宽未确认（FC-S-RESET next_action、OP-09）；需独立复位合同。
- id: M-S-RESET-ARRAY-RESIDUE
  scenario: S-S-RESET-INFLIGHT
  checkpoint: CK-S-RESET
  outcome: 复位后未复位 SRAM 阵列与未复位寄存器残留对首个访问的影响
  status: gap
  reason: 阵列与 pipelineDataOutReg/error_bits/perf 无 reset，初态与责任未确认（OP-09）；需独立复位/初始化合同。
scenarios:
- id: S-A-ACCEPT
  requirement: FC-A-ACCEPT
  stimulus: 复位释放后，L1 请求端在 `io_in_a_valid=1` 时经 `io_in_a_bits_{opcode,param,size,source,address,user_reqSource,user_alias,user_vaddr,user_needHint,corrupt}`
    依次送合法 Get/Put 请求（不同 tag/set/off/source，含 bits[7:6]=0 与 3）；DUT 在 `io_in_a_ready=1` 的上升沿接受，ready=0 期间请求端保持 payload 不变。
  expected: 每个被接受的 A 请求恰好被消费一次；命中时 D 响应回传相同 source；缺失时 `io_out_tx_req_bits_addr` 的 bits[47:8]/[5:0] 等于输入 address 且 bits[7:6]=2'h3；不丢请求、不重复接受；ready
    保持期间不提前产生响应或 CHI 请求。
  oracle: TileLink A 握手语义与输入请求历史（source/address/opcode 逐笔建立身份）；地址 sliceId 回填规则为 inferred（设计规格 OP-01）。
  completion: 逐请求在真实接受沿记录，随后在有限窗口内核对对应 D 响应或 TXREQ 握手次数与字段；所有已接受请求结清后空闲窗口无多余输出。
  status: active
- id: S-A-HIT-D
  requirement: FC-A-HIT-RESP
  stimulus: 先用合法冷缺失并注入 CHI RXDAT 首末 beat 使一行驻留 L2；随后 L1 请求端在 `io_in_a_valid` 上发命中同一行的合法 Get/Put 请求（不同 source），D 接收端在每个上升沿采样
    `io_in_d_valid` 并定向拉低 `io_in_d_ready` 若干拍。
  expected: 每个被接受的命中请求恰好在 `io_in_d_valid && io_in_d_ready` 上升沿返回一次，source/opcode/param 与输入身份一致，读数据等于独立行模型的对应 256-bit；`valid
    && !ready` 期间 valid 与全部 bits 稳定；背压恢复后不丢不重，无未请求 D 响应。
  oracle: 输入请求历史、由注入 refill 数据计算的独立 256-bit 行模型与 TileLink D 通道语义（inferred）。
  completion: 逐 source 对账恰好一次 D 握手与字段/数据，并在最后一次握手后的有限空闲窗口确认 io_in_d_valid=0。
  status: active
- id: S-A-HIT-MULTI
  requirement: FC-A-HIT-RESP
  stimulus: L1 端连续发多条不同 source、不同地址（命中与缺失混合）的合法 A 请求且不等待前一响应；D 接收端按 source 跟踪并允许响应乱序。
  expected: 每个 source 恰好收到一个 D 响应且 opcode/param/data 与该 source 的请求匹配；乱序不导致错配、重复或丢失；所有已接受请求在有限窗口内结清。
  oracle: 输入侧按 source 建立的独立请求/响应身份表与行数据模型（允许乱序，每身份恰好一次，inferred）。
  completion: 逐 source 核对响应计数与字段，确认无未结清项；超时窗口内出现未完成项即判失败。
  status: active
- id: S-A-HIT-B
  requirement: FC-A-HIT-RESP
  stimulus: 对已驻留行构造需要 B 通道响应的操作（C 通道 release/CMO 类请求及 L2 发起的 probe/grant 场景；当前 RTL 推导路径为驻留 A Put 设置 metadata state 2，经一次无关 miss/refill 推进后发驻留 Get，`MainPipe_2.sv:825-829,1386-1393` 产生 SourceB 请求），B 接收端在 `io_in_b_ready`/`io_in_b_valid` 握手沿采样
    `io_in_b_bits_{opcode,param,address,data}` 并施加 ready 背压。
  expected: 每个触发 B 响应的操作恰好一次 `io_in_b_valid && io_in_b_ready` 握手，opcode/param/address/data 与独立协议模型一致；`valid && !ready` 期间字段稳定；无未请求
    B 响应。
  oracle: TileLink B 通道握手与响应语义、触发操作输入历史（inferred）；B 触发事务集合待确认（见 gap M-A-HIT-B-TRIGGER）。
  completion: 对每种已构造触发事务核对恰好一次 B 握手与字段，随后空闲窗口确认无额外 B valid。
  status: active
- id: S-A-C-RELEASE
  requirement: FC-A-C-CHANNEL
  stimulus: 先使一行驻留并处于可释放状态；L1 C 通道在 `io_in_c_valid=1` 时经 `io_in_c_bits_{opcode,param,size,source,address,data,corrupt}` 发送合法
    Release/ReleaseData；DUT 在 `io_in_c_ready=1` 上升沿接受；同时观察 B/D/E 后果并施加 C ready 背压。
  expected: 每个 C 请求在 `io_in_c_valid && io_in_c_ready` 上升沿恰好接受一次；地址按 tag[47:18]/set[17:8]/off[5:0] 拆分（bits[7:6] 不入任务）；ReleaseData
    数据经后续 TXREQ/TXDAT 写回或目录更新与输入逐字节一致；释放后同地址 A 访问按独立目录模型表现为失效或重新缺失，无关行数据不变。
  oracle: TileLink C 通道握手与 Release/ReleaseData 语义、输入 C 历史与独立缓存行/目录模型（inferred）。
  completion: 逐 C 请求核对接受沿、后续写回/响应效果及完成；检查无关行未变且空闲窗口无额外响应。
  status: active
- id: S-A-E-RECOVER
  requirement: FC-A-C-CHANNEL
  stimulus: L2 经 B 通道发出 Grant/GrantData（带 sink）后，L1 在 `io_in_e_valid=1` 时经 `io_in_e_bits_sink` 送回匹配 sink（无 ready）；再用未授予 sink
    与已消费 sink 重复送 E 作对照。
  expected: 匹配 sink 的 E 被消费并结清对应 grant 义务，不产生额外响应；未授予/重复 sink 的 E 不造成其他行释放或错乱，后续访问仍与独立模型一致。
  oracle: TileLink E 通道 sink 配对规则与已观察 B grant sink 历史（inferred）。
  completion: 对每条已发 grant 核对 sink 核销及后续请求可正常完成；对照非法 sink 核对无额外 D/B/TX 响应且其他义务不丢失。
  status: active
- id: S-M-ALLOC-FILL
  requirement: FC-M-ALLOC
  stimulus: 复位后 L1 端对未缓存冷地址发合法 Get；在 `io_out_tx_req_valid && io_out_tx_req_ready` 上升沿记录 txnID/addr；CHI 响应端随后经 `io_out_rx_dat_valid`
    注入匹配该 txnID 的首末 beat（共 512-bit 数据由独立标记字组成）；D 接收端等待完成。
  expected: 每次冷缺失产生一个 MSHR 请求：TXREQ txnID[11:4]=4'h0 且 txnID[3:0] 为互不相同的已分配槽；匹配 refill 完成后 D 端恰好响应一次且数据等于独立注入数据；无未匹配 refill
    时不伪造完成。
  oracle: CHI txnID 与 MSHR 槽映射（inferred，OP-05）、独立 refill 数据与按请求身份跟踪的完成义务。
  completion: 记录 TXREQ 握手与注入响应，核对 D 恰好一次并清空在途表；空闲窗口无额外 D/TXREQ 输出。
  status: active
- id: S-M-ALLOC-MERGE
  requirement: FC-M-ALLOC
  stimulus: 在首个冷缺失已发 TXREQ 但未 refill 时，L1 端再发 1..3 条不同 source 的同地址请求与不同地址请求；随后注入各缺失对应的 refill，观察所有 source 完成。
  expected: 每个被接受请求按 source 恰好获得一个匹配响应，数据与各自 refill 一致；同 line 合并/重试与不同 line 并发均不导致丢失、重复响应或数据串用；实现允许的合并或重试自由度不改变完成义务。
  oracle: 按 source/address 独立跟踪的输入请求表与 refill 数据模型；合并/重试实现自由不用于放宽完成与数据要求（inferred）。
  completion: 跟踪所有已接受 source 的完成次数，全部恰好一次；有限窗口后无挂起或多余响应。
  status: active
- id: S-M-ALLOC-CAPACITY
  requirement: FC-M-ALLOC
  stimulus: 连续发起 16 条互不相同的冷地址缺失并保持 CHI 响应端不返回 refill（占满 16 个 MSHR 槽）；随后在 `io_in_a_valid` 发第 17 条冷缺失，观察 `io_in_a_ready` 与是否出现第
    17 个 TXREQ；再注入任一在途 txnID 的 refill，观察被阻塞请求的接受与完成。
  expected: 16 条在途期间第 17 条被阻塞（io_in_a_ready=0 或未出现第 17 个 TXREQ），原 16 条状态不损坏；释放 1 个槽后第 17 条被接受并在匹配 refill 后恰好完成一次，17 条全部按 identity
    结清。
  oracle: MSHR 容量为 16 槽的合同（inferred）与按请求身份独立跟踪的完成义务；不依赖内部 MSHR 分配指针。
  completion: 核对满载阻塞现象，释放槽后逐 source 结清全部 17 条并确认无丢/重。
  status: active
- id: S-M-REFILL-BEATS
  requirement: FC-M-REFILL
  stimulus: 一条缺失请求已发 TXREQ 后，CHI 响应端在 `io_out_rx_dat_valid=1` 时依次送 4 个 beat：`io_out_rx_dat_bits_dataID`=0,1,3,2，txnID 匹配该
    MSHR，data 为互不相同标记字且 dataCheck 每字节偶校验一致、poison=0、respErr=0；随后 L1 端读取同一行。
  expected: 仅 dataID==0(first)/==2(last) 进入 MSHR 响应（last 在 dataID==2 时完成）；refillBuf 对每个 valid beat 写入且 beatMask={last,first}：dataID=0
    写低半行、dataID=2 写高半行、dataID=1/3 的 beatMask=2'b00 不覆盖半行；完成后读回行数据低半行=first beat、高半行=last beat，中间 beat 标记不出现；仅收到 first/中间 beat
    时请求不完成。
  oracle: CHI DAT dataID 编码与 first/last/中间 beat 语义、独立标记字与 512-bit 行拼接模型（inferred，依据 RXDAT 语义与设计规格）。
  completion: 在 RXDAT 逐拍注入后检查 last 前 D 不完成、last 后恰好一次响应，并读回行数据逐字节比对。
  status: active
- id: S-M-EVICT-DIRTY
  requirement: FC-M-EVICT
  stimulus: 通过 8 次冷缺失加独立 refill 填充同一 set 的 8 个不同 tag 行；用合法的 size-6 两拍 C ReleaseData 将其中 victim 行写为脏（`SinkC.sv` 将两拍拼成 512-bit 行，`MainPipe_2.sv` 在 `wen_c` 路径置 dirty；A Put 仅保留为未确认失败对照）；再对同 set 第 9 个不同 tag 发合法缺失触发替换；CHI 接收端记录
    `io_out_tx_req_*`（txnID/opcode/addr）与 `io_out_tx_dat_*`（txnID/data/be/dataID）。
  expected: 被逐出的脏行产生一次写回：匹配 txnID 的 TXREQ 地址为 victim 地址、opcode 为写回类型，TXDAT 对应 txnID 的多 beat 数据拼成的 512-bit 行与独立脏行模型逐字节一致且 be
    覆盖有效字节；不额外写回其他 way；写回后再次访问 victim 表现为缺失，新 tag 行命中返回其数据。
  oracle: 独立 8-way set/tag 目录与行数据模型（由填充/写入历史计算，不读取 DUT 目录）与输入请求历史（inferred）。
  completion: 逐 txnID 对账 TXREQ/TXDAT 写回地址与数据，随后对 victim 与新行各发一次访问验证 miss/hit，并检查有限窗口无额外写回。
  status: active
- id: S-M-EVICT-CLEAN
  requirement: FC-M-EVICT
  stimulus: 同 set 8 个 way 由 refill 填充但均保持干净（未写入）；再对第 9 个 tag 触发替换，观察 TXREQ/TXDAT 是否出现写回以及 victim/新行/其余 way 的后续访问结果。
  expected: 干净 victim 不产生 TXDAT 数据写回；victim 被无效化（后续读为缺失并重新 TXREQ），新行驻留可命中且数据正确，其余 7 个 way 数据不变；替换后的空余 way 可承载新行且在 set 未再次填满前不产生额外替换。
  oracle: 独立目录/行数据模型（clean/dirty 由输入历史确定）与仅脏行写回的 TileLink/CHI 写回规则（inferred）。
  completion: 确认无 victim txnID 的 TXDAT 数据 beat，验证 victim miss、新行 hit 与其余 way 数据，并核对无额外替换。
  status: active
- id: S-T-REQ-MISS
  requirement: FC-T-REQ
  stimulus: L1 端发冷缺失 A 请求；下游 CHI 接收端在 `io_out_tx_req_valid` 时先保持 `io_out_tx_req_ready=0` 若干拍再置 1，在握手沿采样 `io_out_tx_req_bits_*`
    全字段；另发一条触发 pipe 路径的写回/转发请求作对照。
  expected: 每次 TXREQ 握手对应一个已接受请求且只传一次；地址 bits[47:8]/[5:0] 与输入一致、bits[7:6]=2'h3；MSHR 请求 txnID 高 4 bit 为 0 且低 8 bit 为已分配槽；`valid
    && !ready` 期间 valid 与全部 bits 稳定；pipe 路径请求 qos=4'hE、order=2'h0、snpAttr=1；无请求时不出现虚假 valid。
  oracle: 输入 A/写回请求历史、地址映射与 TXREQ pipe/MSHR 字段推导（inferred）；非地址常量字段见 gap M-T-REQ-FIELDS。
  completion: 逐请求核对 TXREQ 握手次数、地址/txnID/opcode 与输入对应；背压恢复后无漏发/重复，空闲窗口无虚假 valid。
  status: active
- id: S-T-REQ-FULL
  requirement: FC-T-REQ
  stimulus: 下游保持 `io_out_tx_req_ready=0`，L1 端连续发 17 条互不相同的冷地址缺失请求；观察 `io_in_a_ready`、TXREQ valid 与前 16 条队列；随后释放 tx_req_ready
    并注入 refill，观察第 17 条何时发出。
  expected: '`tx_req_ready=0` 时最多 16 个缺失请求可被队列/在途容量容纳，第 17 个被阻塞（io_in_a_ready=0 或未产生第 17 个不同 txnID 的 TXREQ）；ready 恢复后已容纳的
    16 个各握手一次且不丢失；释放槽位后第 17 个才被接受并发出。'
  oracle: 16 深 TXREQ 与 16 MSHR/inflight 容量合同（inferred）与按请求身份跟踪的完成义务。
  completion: 核对背压期间不超过容量、恢复后逐一握手、最终 17 条各结清一次；记录具体阻塞路径待确认项。
  status: active
- id: S-T-RSP-SNOOP
  requirement: FC-T-DAT-RSP
  stimulus: 对已驻留的净行与脏行经 `io_out_rx_snp_valid` 注入合法 snoop（txnID/地址匹配目标行，retToSrc 取 0/1，doNotGoToSD 取 0/1 对照），在 `io_out_tx_rsp_ready`
    与 `io_out_tx_dat_ready` 可变（含背压）下观察 TXRSP/TXDAT 输出。
  expected: 每个需响应的 snoop 恰产生一次 TXRSP 握手（tgtID/txnID 与 snoop 对应，resp/respErr/fwdState/cBusy 与独立命中模型一致）；需要数据时产生完整两拍 TXDAT 序列（半行 dataID 0→2，来源 `TXDAT.sv:491` 的
    `{~beatValids_0,1'h0}`；txnID/homeNID/opcode/be/data 匹配独立行模型，dataCheck 满足每字节偶校验，clean 数据 poison=0）；背压期间 valid/bits 稳定，握手只发生一次；无 snoop
    时无虚假 TXRSP/TXDAT。
  oracle: CHI snoop 响应/数据本层语义、输入 snoop 历史、独立行模型与字节偶校验函数（inferred，snoop 编码 OP-04 待确认）。
  completion: 按 snoop txnID 对账 TXRSP 与 TXDAT（含最后一拍）恰好一次，核对背压保持与每字节校验，空闲窗口无额外输出。
  status: active
- id: S-T-DAT-WB
  requirement: FC-T-DAT-RSP
  stimulus: 由替换写回触发 TXDAT 数据输出（txnID 与对应 TXREQ 写回请求匹配），下游对 `io_out_tx_dat_ready` 施加背压；记录 TXREQ/TXDAT 配对关系。
  expected: 写回数据包的 TXDAT txnID/homeNID/opcode 与对应 TXREQ 写回事务一致；多 beat 按 dataID 顺序输出直至最后拍，be 覆盖应写字节，data/dataCheck 与独立 victim
    行数据一致；无其他 txnID 数据混入。
  oracle: TXREQ 与 TXDAT 的 txnID 配对、输入写回/替换历史与独立脏行数据模型（inferred）。
  completion: 逐 beat 核对 TXDAT 字段/数据与 TXREQ 配对，确认数据包最后一拍后通道空闲且无错配。
  status: active
- id: S-R-RXDAT-DATA
  requirement: FC-R-RSP-DAT
  stimulus: 缺失请求发出后，经 `io_out_rx_dat_valid` 无 ready 输入驱动匹配 txnID 的 beat（dataID=0 first、1/3 middle、2 last）；另注入 txnID 低 8 位=0x20/0xFF
    的不匹配 beat 作对照。
  expected: 仅 dataID==0/2 触发 MSHR 响应并在 dataID==2 完成；每个 valid beat 均写 refillBuf，第一/末 beat 分别写低/高半行，中间 beat 不覆盖；不匹配 txnID（低
    8 位超出 0..15）不完成或破坏在途请求，随后合法 refill 仍正常完成一次。
  oracle: CHI DAT dataID/beat 语义、txnID[7:0] 槽映射（inferred，OP-05）与独立标记数据模型。
  completion: 逐拍注入后检查请求在 last 前不完成、last 后恰一次完成与行数据；对照不匹配 txnID 后验证在途请求仍结清。
  status: active
- id: S-R-RXDAT-CORRUPT
  requirement: FC-R-RSP-DAT
  stimulus: 对同一在途 MSHR 以独立请求分别注入单因子 beat 组合：clean（respErr=00, poison=0, dataCheck 每字节偶校验一致）、respErr=01 对照、respErr=10、respErr=11、poison
    非零（单 bit 与全 1）、dataCheck 单个 byte lane 翻转（覆盖 lane 0 与 lane 31）；每次 refill 完成后读取该行。
  expected: corrupt = OR(respErr==2'b10, &respErr, poison!=0, 任一 i 使 dataCheck[i]^~^data[8i+7:8i]=1)；clean 与 respErr=01 时后续
    D 响应 corrupt=0，respErr=10/11、poison 非零、任意单 lane parity 翻转时 corrupt=1；数据字节仍等于注入 beat 拼成的行。
  oracle: 独立布尔 corrupt 公式、字节偶校验与单因子注入历史（inferred）。
  completion: 对每个单因子样本在 refill 完成后读取行，逐项核对 D.corrupt 与数据，并确认无其他副作用。
  status: active
- id: S-R-RXRSP
  requirement: FC-R-RSP-DAT
  stimulus: 缺失请求发出后，经 `io_out_rx_rsp_valid=1` 无 ready 注入匹配 txnID[7:0]=mshrId 的合法 RXRSP（srcID/respErr/resp/dbID/pCrdType/traceTag
    取合法值）；再用 txnID 低 8 位=0xFF 的不匹配 RXRSP 作对照；随后注入合法 RXDAT 完成请求。
  expected: RXRSP 在 valid 上升沿无条件被计入（无需 ready）并按 txnID[7:0] 关联对应 MSHR；匹配响应不破坏在途请求，随后合法 refill 仍恰好完成一次；不匹配 RXRSP 不产生完成、credit
    query 或状态破坏，最终在途请求仍由合法 refill 完成一次。
  oracle: CHI RSP 无条件接受语义、txnID[7:0] 槽映射与输入响应历史（inferred）；具体 opcode 状态语义见 gap M-R-RXRSP-OPCODE。
  completion: 注入匹配与不匹配 RXRSP 后核对在途请求由后续合法 refill 恰好结清一次，无额外 D 响应或 query；RXRSP 输入当拍计入不等待 ready。
  status: active
- id: S-R-SNP-HIT
  requirement: FC-R-SNP
  stimulus: 先使目标行（干净/脏各一组）驻留 L2；CHI snoop 发起者在 `io_out_rx_snp_valid=1` 时经 `io_out_rx_snp_bits_*`（qos/srcID/txnID/fwdNID/fwdTxnID/opcode/addr/ns/doNotGoToSD/retToSrc/traceTag/mpam_*）送合法
    snoop，DUT 以 `io_out_rx_snp_ready` 握手接受；观察 TXRSP/TXDAT 响应与随后对目标行/无关行的访问。
  expected: snoop 在 `io_out_rx_snp_valid && io_out_rx_snp_ready` 上升沿恰接受一次；addr[44:0] 映射 tag=addr[44:15]/set=addr[14:5]/off={addr[2:0],3'h0}，addr[4:3]
    不使用；命中时按 retToSrc/doNotGoToSD 生成一次对应 TXRSP（retToSrc=1 时附 TXDAT 数据），txnID/srcID/tgtID 对应 snoop、数据匹配独立行模型；无关行状态与数据不变。
  oracle: CHI snoop 地址映射/响应语义（inferred，OP-04）、输入 snoop 历史与独立行数据模型。
  completion: 对每条已接受 snoop 核对一次响应与数据，随后访问目标行与无关行验证状态正确；空闲窗口无多余响应。
  status: active
- id: S-R-SNP-MISS
  requirement: FC-R-SNP
  stimulus: 对未驻留 L2 的合法 snoop 地址经 `io_out_rx_snp_valid` 注入 snoop（覆盖 retToSrc/doNotGoToSD 组合）；握手接受后观察 TXRSP/TXDAT 响应及随后对该地址的
    A 访问。
  expected: 缺失 snoop 按协议产生规定的缺失响应一次（不错误返回其他行数据、不产生虚假写回）；缺失 snoop 后该地址不被错误装入缓存，后续 A 访问按缺失处理。
  oracle: 独立缓存命中模型（由此前填充历史确定目标行未驻留）与 CHI snoop 缺失响应规则（inferred）。
  completion: 按 snoop 身份核对响应次数与字段无错数据，随后对同地址访问验证不命中并结清所有响应。
  status: active
- id: S-R-SNP-CONCUR
  requirement: FC-R-SNP
  stimulus: 对已驻留行注入合法 snoop 的同时，L1 端并发发一条同地址或无关地址的合法 A 读取；在 ready/valid 握手沿分别记录两路事务与响应。
  expected: snoop 与并发 A 读取各自恰好得到一次匹配响应，数据/字段符合独立模型；交错不导致死锁、重复响应或数据串用。
  oracle: 独立请求/响应身份表（分别按 snoop txnID 与 A source）与行数据模型（inferred）。
  completion: 对两路事务分别核对恰好一次响应及数据/字段，所有在途项结清后空闲窗口无额外输出。
  status: active
- id: S-R-CRED-PAIR
  requirement: FC-R-CRED
  stimulus: 缺失请求经 TXREQ 发出后，CHI 响应端经 `io_out_rx_rsp_valid` 送 RetryAck（txnID 低 8 位=mshrId，srcID 取独立选定的非 source 扩展 11-bit 节点号，pCrdType
    取非零值）；在 `io_pCrd_i_query_valid` 每拍观察字段，并在可变延迟后对任意槽 `io_pCrd_i_grant=1` 至少一拍；另构造多槽并发与错误槽对照。
  expected: 收到 RetryAck 且未获 grant 时，对应 MSHR i 的 `io_pCrd_i_query_valid` 置起并保持，`bits_pCrdType` 与 `bits_srcID` 等于注入 RetryAck
    的字段（非 source[7:0] 扩展）；grant 在上升沿被消费一次后 query 撤销/状态推进；其他槽不被误触发；多槽并发时 i 与 MSHR i 一一配对不丢失。
  oracle: 由注入 RetryAck 的 mshrId/srcID/pCrdType 建立的独立 credit 请求表与 `gotRetryAck & ~gotPCrdGrant` 规则（inferred，OP-03）。
  completion: 逐个 RetryAck 核对对应槽 query 置起与字段、保持到 grant，grant 消费后撤销且后续事务继续完成；空闲窗口无未请求 query。
  status: active
- id: S-P-REQ-PRIO
  requirement: FC-P-REQ
  stimulus: 复位释放后，在 A 通道空闲（`io_in_a_valid=0`）时预取端于 `io_prefetch_req_valid=1` 经 `io_prefetch_req_bits_{tag,set,vaddr,needT,source,pfSource,cdpPfDepth}`
    送合法预取请求；另在独立时刻同时令 `io_in_a_valid=1` 与 `io_prefetch_req_valid=1`，同拍观察 `io_prefetch_req_ready`、`io_in_a_ready` 与后续握手。
  expected: A 空闲且内部 task_ready 时预取被接受（io_prefetch_req_ready=1）；A 与预取同时 valid 时 A 先被接受且 `io_prefetch_req_ready` 被 `io_in_a_valid`
    组合屏蔽为 0；A 撤销后预取被接受且不丢失；预取响应在有限窗口内出现并与请求身份对应。
  oracle: SinkA 组合优先级规则 `io_prefetch_req_ready = io_in_a_ready & ~io_in_a_valid` 与输入预取历史（inferred，见 SinkA.sv 与 FC-P-REQ）。
  completion: 同拍记录 A/预取 valid 与 ready；验证 A 优先时预取未丢失并在 A 撤销后被接受、完成；空闲窗口无虚假响应。
  status: active
- id: S-P-REQ-IDLE
  requirement: FC-P-REQ
  stimulus: 在 A 空闲时分别发送命中与缺失目标的合法预取请求（覆盖 pfSource=8/9 与其它值、needT 0/1、cdpPfDepth 0..3、tag[1:0] 与 set[1:0] 边界）；观察接受、后续预取响应/缓存命中缺失与地址映射后果。
  expected: 每个预取请求在 `io_prefetch_req_valid && io_prefetch_req_ready` 上升沿被接受且进入正常缓存路径；映射 tag[29:0]=tag[31:2]、set[9:0]={tag[1:0],set[9:2]}（set[1:0]
    丢弃）、off=0、opcode=4'h5、size=3'h6、param={2'b0,needT}、source→sourceId、fromL2pft=(pfSource∈{8,9})、corrupt=0、needHint=0；命中/缺失结果与独立模型一致。
  oracle: 输入预取历史、独立命中模型与预取任务映射规则（inferred，OP-02）。
  completion: 逐预取请求核对接受、响应/缓存后果与可观察地址映射；所有请求在有限窗口内结清。
  status: active
- id: S-P-TRAIN
  requirement: FC-P-TRAIN
  stimulus: 复位后分别触发预取命中（目标行已驻留）与预取缺失（冷行经 refill 完成），覆盖不同 pfSource/reqSource（含 8/9 与其它）、needT、cdpPfDepth；在无事件空闲窗口同样观察 `io_prefetch_train_valid/bits_*`
    与 `io_cdp_triggers_valid/bits_*`。
  expected: 每次预取/访问事件后在有限窗口内产生一次 `io_prefetch_train_valid`，其 tag/set/needT/source/vaddr/hit/prefetched/pfsource/reqsource
    与独立请求/命中模型一致；每类 CDP 事件在 `io_cdp_triggers_valid` 输出一次，data/pfDepth/pfSource/isHit 与独立源事件一致；无事件窗口无虚假有效输出。
  oracle: 输入访问/预取历史、独立命中模型与训练/CDP 字段语义（inferred，FC-P-TRAIN）。
  completion: 按事件计数核对输出次数与字段，空闲窗口无输出；未确认子字段保留 gap 不参与通过。
  status: active
- id: S-P-HINT
  requirement: FC-P-HINT
  stimulus: 触发 MSHR 含数据响应（GrantData/AccessAckData）与 no-data Grant、SinkC source-only hint，以及 s3 task channel0 opcode 4/5/1 等 hint 来源；`CustomL1Hint_1.sv:104-115` 中 `hasData` 仅由 MSHR GrantData/AccessAckData 置位，纯 SinkC hint 因而保持 0；L1 hint
    接收端通过 `io_l1Hint_ready` 施加背压（多拍 0 后放行）；在 `io_l1Hint_valid && io_l1Hint_ready` 上升沿采样 `io_l1Hint_bits_{sourceId,isKeyword,hasData,isDcache}`。
  expected: 每个合法 hint 事件按队列顺序恰好产生一次握手输出，sourceId/isKeyword/hasData 与独立事件表一致；isDcache=(sourceId[7:6]==2'b00 && sourceId[5:0]<6'h24)；`valid
    && !ready` 期间字段稳定；含数据响应握手（hasData=1）后一拍抑制不重复握手；队列压力下事件不丢失、两侧计数守恒；sink/sourceId 边界（0x23/0x24/0x3F/0x40/0xC0）判定正确。
  oracle: 输入 A/C/CHI 事件推导的独立 hint 事件表、isDcache 公式与队列/抑制时序规则（inferred）；内部 `io_hint_s1QueueFull` 外部不可观察项保留 gap。
  completion: 逐事件核对握手次数、顺序与字段；背压/抑制/压力边界后确认计数守恒、无丢失重复；空闲窗口无虚假 hint。
  status: active
- id: S-E-L2MISS
  requirement: FC-E-ERROR
  stimulus: 在无 refill 返回的情况下，从 A 端分别发起 `io_in_a_bits_user_reqSource`=2、3（目标）与其他值（对照）的冷缺失请求（单发与多条并发）；每个上升沿采样 `io_l2Miss`，随后注入
    refill 并观察其下降。
  expected: 存在 channel[0] 且在途请求 reqSource∈{2,3} 的 MSHR 时 `io_l2Miss` 为 1（跨多拍保持电平，非单拍），全部该类 MSHR 结清后为 0；仅 reqSource∉{2,3} 的缺失在途时
    `io_l2Miss` 保持 0；多个目标 MSHR 并发时仍为 OR 电平，单个结清不误降。
  oracle: 由已接受请求、TXREQ txnID 与注入 refill/完成时间构造的独立 MSHR 生命周期表与规格公式（inferred）。
  completion: 在每次状态切换（请求发出、refill 注入、D 完成）后有限拍内核对 io_l2Miss 电平并与独立区间一致，最终归 0。
  status: active
- id: S-E-DATAREFILL
  requirement: FC-E-ERROR
  stimulus: 发起冷缺失并完成其 refill；另构造两个不同 MSHR 的先后 refill；每个上升沿观察 `io_dataRefill_valid` 与 `io_dataRefill_bits_latency[15:0]`，并与无
    refill 空闲窗口对照。
  expected: 每次匹配 MSHR 的 refill 完成对应一次 `io_dataRefill_valid` 事件，无 refill 完成的窗口不虚假置起；latency 字段伴随事件输出，但其计时起止与选择规则未确认，只记录观测不作数值通过判据。
  oracle: 独立 refill 事件表（由注入首末 beat 与完成时刻形成）；latency 数值语义无独立合同（inferred/open）。
  completion: 核对每次 refill 对应事件存在且无虚假事件；latency 仅记录，补独立规格后再定义数值比较。
  status: active
- id: S-E-ERROR
  requirement: FC-E-ERROR
  stimulus: 在具备合法触发源（l2TagError_s5 或 toDS_error_s5）时于 task_s5 产生错误任务（触发方式待负责人确认）；在错误前后每拍采样 `io_error_valid`、`io_error_bits_valid`、`io_error_bits_address[45:0]`，并测试复位对这些输出的影响。
  expected: error_valid 由带异步 reset 的寄存器输出（reset 清零），error_bits_valid/address 各寄存一拍且无 reset；bits_address={task_s5_tag[29:0],set[9:0],off[5:0]}（丢弃地址
    bits[7:6]）；error 的脉冲/保持宽度与新任务重叠关系等待独立错误规格定义。
  oracle: 独立错误/ RAS 规格缺失（OP-06）；当前仅有 RTL 寄存关系推断，不能作为独立 oracle。
  completion: 负责人提供错误触发条件与 error 语义合同后，构造单因子错误样本并逐拍核对；当前不作为通过证据。
  status: deferred
  reason: 缺少产生 l2TagError_s5/toDS_error_s5 的合法激励合同以及 error_valid/error_bits 持续与地址语义（OP-06）；需独立错误/性能规格后再补定向比较。
- id: S-E-PERF
  requirement: FC-E-PERF
  stimulus: 在确认性能计数事件定义前，仅计划在一段包含/不包含典型事件（命中、缺失、refill、写回）的窗口前后观察 `io_perf_{0,1,3..16}_value[5:0]`；寄存器无 reset，不假定初值。
  expected: 事件映射、两级寄存延迟、回绕与清零规则均未定义；当前不设任何精确数值期望，也不将变化性观察当作通过证据。
  oracle: 无独立性能规格（OP-07，FC-E-PERF basis=open）；寄存器无 reset 且初态不可假定。
  completion: 负责人提供性能计数器事件映射/回绕/清零与初态合同后，再为每个计数器建立独立预期并逐事件比较；当前保留 deferred。
  status: deferred
  reason: 缺少性能计数器事件映射、回绕、清零及无 reset 初值责任（OP-07，FC-E-PERF open）；无法建立独立数值预期。
- id: S-S-MBIST-PIPE
  requirement: FC-S-MBIST
  stimulus: 复位释放后，MBIST 控制端经顶层 `boreChildrenBd_bore_{array,all,req,writeen,be,addr,indata,readen,addr_rd}` 对 18 个目标 array（0x47..0x50
    属 pipeline0，0x51..0x58 属 pipeline1）分别执行写与读（req 脉冲、writeen/readen、be、addr/addr_rd、indata），并另以 mbist_all=1 广播；未激活与 array=0x46/0x59
    非目标作对照；观察 `boreChildrenBd_bore_ack` 与 `boreChildrenBd_bore_outdata[147:0]`。
  expected: 仅 mbist_all=1 或 (mbist_req=1 且 array∈0x47..0x58) 时激活；激活时寄存 array/all/wen/ren 以及（readen|writeen 时）be/addr/indata/addr_rd；pipeline0
    使用 array/addr[9:0]/be[7:0]/indata[147:0]，pipeline1 使用 array/addr[12:0]/be[0]/indata[136:0]，mbist_outdata 仅 activated 时更新（无
    reset）；mbist_ack=reqReg & (p0_ack | p1_ack)；写后读回的独立预期数据与按 be/addr 写入一致，非目标 array 不更新 outdata/不置起新 ack。
  oracle: 由输入 MBIST 写序列与 be/addr 计算的独立写读模型、阵列选择与位宽截断规则（inferred）；SRAM 宏精确读写延迟与门控语义待 DFT 包装合同（gap M-S-MBIST-TIMING）。
  completion: 对每个目标 array 完成 write→read 并核对 ack 与 outdata 读回；核对 all 广播、非目标与非激活窗口；所有请求结清后无额外 ack。
  status: active
- id: S-S-RESET-IDLE
  requirement: FC-S-RESET
  stimulus: 复位释放后保持所有输入 valid=0 若干拍，逐端口采样所有输出 valid/ready（D/B/TXREQ/TXRSP/TXDAT/L1Hint/prefetch_train/cdp_triggers/dataRefill/error/bore
    ack/outdata），然后发起首个合法 A 请求（命中或缺失）并观察完成。
  expected: 复位期间与释放后空窗口内无未请求的有效输出（D/B/TXREQ/TXRSP/TXDAT/L1Hint/train/CDP/dataRefill/error_valid 等按 reset 接入情况）；接入 reset 的寄存器（releaseBufResp_s3_valid、error_valid、L2Slice
    控制寄存器、CustomL1Hint 两个寄存器）清零；未接 reset 的 error_bits/perf/pipelineDataOutReg 保持原值、不被假定清零；复位释放后首个合法 A 请求按正常路径被接受并在有限窗口内完成且数据/字段符合独立模型。
  oracle: 复位合同（inferred）、顶层端口复位接入事实与输入首事务历史；未复位寄存器只做不被 reset 清零的结构核对，不假定初值。
  completion: 在复位保持与释放后的空闲窗口逐端口确认无虚假有效；随后完成首个事务并核对正常响应；记录未复位状态观察。
  status: active
- id: S-S-RESET-INFLIGHT
  requirement: FC-S-RESET
  stimulus: 在存在在途 MSHR/TXREQ 与未结清 A 请求时断言 reset（异步高有效），释放后再发新的合法 A 请求并观察旧事务与新事务的响应与缓存状态。
  expected: 在途事务取消边界、reset 生效沿/最小脉宽及旧响应是否允许到达尚未确认；释放后新请求必须可被正常接受并完成；未复位阵列/寄存器残留对首个访问的影响需按确认合同定义。
  oracle: 独立复位/初始化合同缺失（OP-09 与 FC-S-RESET next_action）；当前无法独立判定在途取消终态。
  completion: 负责人确认复位取消边界与阵列初态责任后，构造在途 reset 单因子实验并逐拍核对；当前保留 deferred。
  status: deferred
  reason: 在途事务取消边界、reset 生效沿/最小脉宽以及未复位 SRAM 阵列/寄存器残留的初态责任未确认（OP-09）；当前只能声明新事务恢复，不足以验证取消语义。
```
