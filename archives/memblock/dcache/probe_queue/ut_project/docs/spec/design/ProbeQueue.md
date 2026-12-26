
# ProbeQueue 设计规格

## 范围、版本与输入盘点

本次独立单元验证的 DUT 为 `ProbeQueue`（顶层模块 `ProbeQueue`，测试工程 `ut_project`，testbench `probequeue`）。设计来源为 `ProbeQueue/Probe.scala` 中的 `ProbeQueue`、`ProbeEntry` 与 `EccEvictEntry`，对应生成 RTL 为 `ProbeQueue/ProbeQueue.sv`、`ProbeQueue/ProbeEntry.sv`、`ProbeQueue/EccEvictEntry.sv`、`ProbeQueue/EccEvictEntry_1.sv`、`ProbeQueue/RRArbiter10_MainPipeReq.sv` 与 `ProbeQueue/Arbiter2_ProbeResp.sv`；文件清单见 `ProbeQueue/filelist.f`，真实输入指纹、DUT 映射与工程入口见 `ut_project/results/input_inventory.json`（已通过 `UTProject(action="inspect")` 与 `scaffold` 核对，未覆盖已有文件）。

| 项 | 当前盘点值 | 依据与状态 |
|---|---|---|
| 顶层与工程入口 | `ProbeQueue`；`workspace.json` 登记 testbench `probequeue`、environment `env/__init__.py`、tests `tests`、design_spec `docs/spec/design/ProbeQueue.md`、verification_spec `docs/spec/verification/ProbeQueue.md` | `UTProject(action="inspect")`、`results/input_inventory.json`、`workspace.json`（已核对） |
| RTL 生成版本 | CIRCT firtool-1.162.0-param；输入源码 `ProbeQueue/Probe.scala` 指纹 `0a6caf41084bf679459c97e43cf84488ddbb4e34adcf9d48a2f2c9ca96fc24ad`；RTL 指纹见盘点文件 | `ProbeQueue.sv` 首行、`results/input_inventory.json`（已核对）；仓库基线版本未由独立输入声明，见 OPEN-002 |
| 条目配置 | 8 个 probe 条目（`entries_0`~`entries_7`）；3-bit 分配索引；MainPipe id 为 6-bit，低 3-bit 为条目号；evict probe_id 为 3-bit | `ProbeQueue.sv` 实例与端口、`Probe.scala#L248-267`（推断） |
| 位宽配置 | 物理地址 48-bit、虚拟地址 50-bit、B.data 256-bit、B.param 2-bit、way_en 4-bit、perf 输出各 6-bit | `ProbeQueue.sv` 端口列表（推断） |
| 地址与别名 | LR/SC 块比较与 evict 对齐使用 `addr[47:6]`（64B block）；probe `vaddr = {36'h0, B.data[2:1], B.address[11:0]}` | `Probe.scala#L228-241`、`ProbeQueue.sv#L227-228`（推断）；别名位含义与配置对应关系待 owner 确认 |
| 仲裁与输出 | `RRArbiter10_MainPipeReq` 10 路（8 probe entry + tagEvict + dataEvict）；`selected_req_*` 单拍输出缓冲；`evictRespArb` 2 路响应仲裁 | `ProbeQueue.sv#L365-449`、`RRArbiter10_MainPipeReq.sv`、`Arbiter2_ProbeResp.sv`（推断） |
| 输入资料状态 | `document_mode=derive`；`UTProject(action="inspect")` 返回 `documents={}`；工作区仅有整理的 `ProbeQueue/design__*.md`、`ProbeQueue/verification__*.md` 与 RTL | `runtime_config.json`、`UTProject(action="inspect")`；本轮没有已签核独立规格，所有要求只可为 `inferred` 或 `open` |

## 时钟、复位与接口采样边界

- 时钟与复位：唯一时钟 `clock`（上升沿采样）；复位 `reset` 为高有效异步复位（`ProbeQueue.sv#L263-269`、`ProbeEntry.sv#L84-97`、`EccEvictEntry.sv#L81-92` 的 `always @(posedge clock or posedge reset)`）。没有额外时钟域、复位同步器或复位握手；复位期间/释放后不虚构 valid/ready 握手义务。
- 异步复位实际清除的寄存器只有：`ProbeQueue.selected_req_valid`（`ProbeQueue.sv#L263-269`）、`ProbeEntry.state`/`replaying`（`ProbeEntry.sv#L84-97`）、`EccEvictEntry.state`（`EccEvictEntry.sv#L81-92`）。不随复位清除：`ProbeEntry.req_*`、`ProbeEntry.io_pipe_req_valid_REG`（实际为 lrsc 阻塞寄存，名称易误解）、`EccEvictEntry.req_*`、`ProbeQueue.selected_req_bits_*`、`resvsetProbeBlock`、`perfValidCount`、`io_perf_*_value_REG*`、`RRArbiter10_MainPipeReq.ctrl_validMask_grantMask_lastGrant`。
- 采样边界：所有 `valid/ready` 在 `clock` 上升沿按沿前组合值判定；`io_mem_probe_ready = allocate`、`io_tag_evict_ready`/`io_data_evict_ready = state==0` 为组合输出（`ProbeQueue.sv#L707-709`、`ProbeEntry.sv#L78`、`EccEvictEntry.sv#L77`）。`io_pipe_req_valid` 与全部 `io_pipe_req_bits_*` 来自 `selected_req_*` 寄存（`ProbeQueue.sv#L263-285,710-721`），不是组合直通；`io_pipe_req_valid = selected_req_valid & ~resvsetProbeBlock`。
- 请求/响应边界：B 通道、tag/data evict 只在 `valid && ready` 的上升沿受理；MainPipe 请求在 `io_pipe_req_valid && io_pipe_req_ready` 的上升沿成交；响应在 `ProbeEntry` 的 `state==2 && io_pipe_resp_valid && io_pipe_resp_bits_id==io_id` 分支按沿前值判断（`ProbeEntry.sv#L89-97`）；`io_evict_done` 仅在 `EccEvictEntry.state==2` 时被消费（`EccEvictEntry.sv#L86-87`）。
- 无端口侧握手：没有 B 通道 source/opcode 端口，没有非法请求错误/冲突输出端口，也没有内部 `block_addr` 的顶层输出；这些观察缺口按观察精度表保持，不按现有端口缩小要求。

## 责任边界

本层 ProbeQueue 消费 B 通道 probe 请求（`io_mem_probe_*`）、tag/data 局部 evict 请求（`io_tag_evict_*`、`io_data_evict_*`）、MainPipe 响应（`io_pipe_resp_*`）、LR/SC 保留块输入（`io_lrsc_locked_block_*`）、`io_update_resv_set` 与 `io_evict_done_*`；对 `io_pipe_req_*` 产生并仲裁 MainPipe 请求，对三个入口反馈 ready，并输出 5 组 perf 事件计数。

本层不负责或未在本层闭合的行为：

- B 通道 `source`/`opcode` 检查：生成 RTL 端口只有 `param/address/data`（无 source/opcode）；`Probe.scala#L309-315` 的 `opcode === TLMessages.Probe` 与同块在途 probe 冲突断言未保留在生成 RTL 中。合法输入域由父块/上游合同保证（见 OPEN-001）。
- MainPipe 对 probe 请求的执行与数据返回、C 通道 ProbeAck/Release 生成：由父块 MainPipe 与 DCache 顶层承接；历史 `test_probe_ack` 属顶层证据，不能直接当作本独立 DUT 的通过依据。
- tag/data evict 的实际淘汰执行与 `io_evict_done` 的产生：由 MainPipe/WBQ/父块驱动，本层只负责 evict 请求的排队与响应回收。
- LR/SC 保留集合的维护：本层只消费 `io_lrsc_locked_block_*`，不修改保留状态；`io_perf_*` 的汇总与 CSR 上报由父块承接。

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| G-PROBE-ACCEPT | `Probe.scala#L221-267`、`ProbeEntry.sv`：本层负责 B 受理、最低空闲条目分配与字段捕获；B source/opcode 由父块保证 | PQ-REQ-001, PQ-REQ-002 | 无独立签核规格；非法 B 请求断言缺失（OPEN-001） |
| G-PROBE-REQ | `ProbeEntry.sv#L142-147`、`RRArbiter10_MainPipeReq.sv`：本层负责 probe MainPipe 请求字段与权限透传 | PQ-REQ-003 | ProbeAck 端到端由 DCache 顶层承接 |
| G-LRSC-BLOCK | `ProbeEntry.sv#L105-109`、`ProbeQueue.sv#L286-293`：本层负责同块 LR/SC 阻塞、`update_resv_set` 次拍全阻塞与释放后继续 | PQ-REQ-004, PQ-REQ-005 | 阻塞生效拍与取消边界待 owner 确认 |
| G-ENTRY-LIFE | `ProbeEntry.sv#L89-97`：本层负责响应匹配、完成释放与 replay 重试；结果依赖 `io_pipe_resp_*`/`io_retry_ready` | PQ-REQ-006 | 功能点文档与生成 RTL 端口存在冲突（OPEN-003） |
| G-EVICT | `EccEvictEntry.sv`、`EccEvictEntry_1.sv`、`ProbeQueue.sv#L650-706`：本层负责 tag/data evict 请求字段、完成回收与响应合并 | PQ-REQ-007 | 现有功能点文档未单列该行为族；需确认责任与期望 |
| G-ARB | `ProbeQueue.sv#L235-293,365-449`、`RRArbiter10_MainPipeReq.sv`：本层负责 10 路 RR 仲裁、单拍输出缓冲与背压保持 | PQ-REQ-008 | 公平性与最大等待时间是否有合同要求待确认 |
| G-PERF | `ProbeQueue.sv#L252-318,722-726`：本层负责 5 组 perf 事件计数的寄存输出 | PQ-REQ-009 | 寄存器延迟口径与父块采样合同待确认 |
| G-RESET | `ProbeQueue.sv#L263-269`、`ProbeEntry.sv#L84-97`：本层复位清除条目状态、replaying 与输出有效位 | PQ-REQ-010 | 在途取消语义与无复位数据寄存器观察边界待确认 |
| G-LEGAL-DOMAIN | `Probe.scala#L309-315` 与 `ProbeQueue.sv`：源码断言未保留在生成 RTL，需明确合法输入前提与非法输入责任 | PQ-REQ-011 | 断言裁剪是否为设计意图、是否要求本层报错待确认 |

### 来源归属与未分类来源留项

下表的来源归属与行为族表双向核对：从来源反查行为族或明确留项，不把未分类来源归入“其他”，也不把文档整理或非本 DUT 源码当作行为证据。

| 来源路径 | 覆盖行为族 / 要求 | 归属判断与未证明边界 |
|---|---|---|
| `ProbeQueue/ProbeQueue.sv` | G-PROBE-ACCEPT（PQ-REQ-001/002）、G-LRSC-BLOCK（PQ-REQ-004/005）、G-ENTRY-LIFE 的响应合并连线（PQ-REQ-006/007）、G-EVICT（PQ-REQ-007）、G-ARB 输出缓冲（PQ-REQ-008）、G-PERF（PQ-REQ-009）、G-RESET（PQ-REQ-010） | 顶层生成 RTL，已归属全部顶层行为；非法 B 请求与断言裁剪见 G-LEGAL-DOMAIN / OPEN-001 |
| `ProbeQueue/ProbeEntry.sv` | G-PROBE-ACCEPT（字段捕获）、G-PROBE-REQ（PQ-REQ-003）、G-LRSC-BLOCK（PQ-REQ-004）、G-ENTRY-LIFE（PQ-REQ-006）、G-RESET（PQ-REQ-010） | 条目叶块；响应完成责任冲突见 OPEN-003 |
| `ProbeQueue/EccEvictEntry.sv`、`ProbeQueue/EccEvictEntry_1.sv` | G-EVICT（PQ-REQ-007）、G-RESET（PQ-REQ-010） | tag/data evict 叶块；现有功能点文档未单列，按 inferred 候选保留 |
| `ProbeQueue/RRArbiter10_MainPipeReq.sv` | G-ARB（PQ-REQ-008）、G-EVICT/G-PROBE-REQ 的固定字段生成（PQ-REQ-003/007） | 10 路 RR 仲裁与输出字段常量；lastGrant 无复位，复位后起点见 OPEN-005 |
| `ProbeQueue/Arbiter2_ProbeResp.sv` | G-EVICT 的 done_resp 合并优先级（PQ-REQ-007） | 2 路响应仲裁；probe_resp 优先与 probe_id 合法域见 OPEN-005 |
| `ProbeQueue/Probe.scala` | 各行为族的源定义，以及 G-LEGAL-DOMAIN（PQ-REQ-011） | 生成 RTL 的来源；源码注释/断言不替代签核规格，且断言未保留在生成 RTL |
| `ProbeQueue/DCacheWrapper.scala` | 未分类留项：不定义 ProbeQueue 内部行为族，仅提供父块连接上下文（`probeArb` 驱动 `mem_probe`，`tagEvictArb/dataEvictArb` 驱动 evict 入口，`mainPipe` 驱动 `lrsc_locked_block/update_resv_set/evict_done/probe_resp`） | 不在 `ProbeQueue/filelist.f` 中；父块连接与合法输入域由上层合同承接，不作为本 DUT 行为来源或覆盖信用；该层次的 ProbeAck/淘汰执行不在本 DUT 证明 |
| `ProbeQueue/design__functional-points-probe-queue.md` | PQ-FP-001→G-PROBE-ACCEPT/G-PROBE-REQ；PQ-FP-002→G-PROBE-REQ；PQ-FP-003→G-LRSC-BLOCK；PQ-FP-004→G-ENTRY-LIFE（责任冲突） | 整理入口、非独立签核规格（R1）；PQ-FP-004 与生成 RTL 的 `io_pipe_resp_*` 冲突按 OPEN-003 保留两侧证据 |
| `ProbeQueue/design__README.md`、`ProbeQueue/verification__README.md`、`ProbeQueue/verification__writeback-probe-20261024.md` | 未分类留项：不归属行为族，仅作基线/整理入口与历史报告 | 声明设计确认待完成并记录历史基线（`public-893e1580b`、`public-a0c2a26cb`、`public-e716c7658`、`public-9b0eeb0a5` 等）；历史 3 PASS/100% 与旧覆盖数字仅作旧基线证据，非本轮独立依据或覆盖信用；版本映射见 OPEN-002 |

## 端口清单与观察精度核对表

### 端口方向、位宽与采样边界

| 端口组 | 方向/位宽 | 语义与采样边界 | 备注 |
|---|---|---|---|
| `clock`, `reset` | in 1/1 | 上升沿采样；`reset` 高有效异步复位 | 无其他时钟、无复位同步器 |
| `io_mem_probe_valid`, `io_mem_probe_ready` | in/out 1 | `valid && ready` 上升沿受理；ready=allocate 组合 | 8 个 probe 条目空闲 OR |
| `io_mem_probe_bits_param` | in 2 | B.param→`probe_param` 透传 | 权限编码待 owner 确认 |
| `io_mem_probe_bits_address` | in 48 | 存 `req_addr`；块比较用 `[47:6]`；probe vaddr 低 12 位取 `address[11:0]` | 全宽保存转发 |
| `io_mem_probe_bits_data` | in 256 | 仅 `data[2:1]` 构造 vaddr 别名位、`data[0]` 作 needData | 其余 253 位未存未转发 |
| `io_tag_evict_*`, `io_data_evict_*` | in/out | `valid && ready` 上升沿受理；字段见 PQ-REQ-007 | 两个独立 EccEvictEntry |
| `io_pipe_req_ready` | in 1 | 下游背压；与 valid 同沿成交 | 可拉低保持载荷 |
| `io_pipe_req_valid` | out 1 | `selected_req_valid & ~resvsetProbeBlock` | 寄存输出 |
| `io_pipe_req_bits_local_evict`/`_tag`/`_clean_only` | out 1 each | probe=0；evict local_evict=1、tag=isTag、clean_only=req | 固定/透传 |
| `io_pipe_req_bits_local_evict_way_en` | out 4 | probe=0；evict=req.way_en | |
| `io_pipe_req_bits_probe_param` | out 2 | probe=req.param；evict=2'h2(toN) | |
| `io_pipe_req_bits_probe_need_data` | out 1 | probe=req.needData；evict=1 | |
| `io_pipe_req_bits_cmd` | out 5 | probe=0；evict=5'h10(M_FLUSH) | |
| `io_pipe_req_bits_vaddr` | out 50 | probe=`{36'b0,data[2:1],addr[11:0]}`；evict=`{req_vaddr[49:6],6'b0}` | 高 36 位恒零/低 6 位清零 |
| `io_pipe_req_bits_addr` | out 48 | probe=req.addr；evict=`{req_addr[47:6],6'b0}` | evict 低 6 位清零 |
| `io_pipe_req_bits_id` | out 6 | `{3'b0, entry/probe_id}` | 高 3 位恒零 |
| `io_pipe_resp_valid`, `bits_id`, `bits_replay` | in 1/3/1 | 仅等待态且 `bits_id==io_id` 消费 | 响应 id 为 3-bit |
| `io_lrsc_locked_block_valid`, `bits` | in 1/48 | 仅比较 `[47:6]` 块地址 | 低 6 位不参与比较 |
| `io_update_resv_set` | in 1 | 下一拍经 `resvsetProbeBlock` 阻塞所有已选请求 | 含 probe 与 evict |
| `io_evict_done_valid`, `bits` | in 1/1 | `bits=1` 选 tag、`bits=0` 选 data | 仅等待态消费 |
| `io_perf_0..4_value` | out 5×6 | `{5'h0,event}` 寄存输出 | 高 5 位恒零 |

### 观察精度与未证明义务

| id | 字段/行为 | 内部语义宽度/读写者 | 实际导出端口 | 消费者需要 | 判断 | 关闭条件 | 承接方 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OP-01 | B.source/opcode 与同块冲突 | Probe.scala ProbeReq 有 source/opcode，断言读 opcode；生成 RTL 未存未转发 | 无导出端口 | 父块保证合法 ProbeBlock 且无同块在途重复 | 缺端口/断言裁剪（OPEN-001） | owner 确认合法域与断言位置 | 父块/DCache 顶层 | 本层不能检查非法 probe，不能把非法输入当反例或覆盖信用 |
| OP-02 | B.data[255:0] | 256-bit；仅读 data[2:1] 与 data[0]（ProbeQueue.sv#L227-228,458） | 输入可见；输出无对应字段 | 本层只消费 3 位 | 其余位未使用；独立确认待 owner | 父块若要求透传/他用需补观察 | 父块 | 不能声称验证了 B.data 其余位 |
| OP-03 | probe vaddr | 50-bit；{36'b0,data[2:1],addr[11:0]}；高 36 位恒零，别名位 [13:12] | io_pipe_req_bits_vaddr[49:0] | MainPipe 需要 index/别名位 | 零扩展/别名含义未独立确认（OPEN-002/R8） | owner 确认构造与高位常量 | 父块/设计 owner | 不能把 50 位都当有效虚拟地址 |
| OP-04 | probe addr | 48-bit PAddrBits 原样保存转发（ProbeEntry.sv#L99-104,143-147） | io_pipe_req_bits_addr[47:0] | MainPipe 需要块地址 | 全宽导出 | 无 | 本层 | 无 |
| OP-05 | evict addr/vaddr | 输入 48/50-bit；输出低 6 位清零：{addr[47:6],6'h0}、{vaddr[49:6],6'h0}（EccEvictEntry.sv#L135-136） | io_pipe_req_bits_addr/vaddr | MainPipe local evict 需要块对齐地址 | 块对齐裁剪；低 6 位不可观察 | owner 确认消费者只需块地址 | 父块/MainPipe | 不能验证 evict 输入低 6 位被保留 |
| OP-06 | evict 请求固定字段 | probe_param=2'h2、need_data=1、cmd=5'h10、local_evict=1、tag=isTag；way_en/clean_only 来自 req（RRArbiter10_MainPipeReq.sv#L133-312,435-444） | io_pipe_req_bits_* | MainPipe 需要请求类型与权限 | 字段齐全；固定编码需独立确认 | owner 确认 M_FLUSH/toN/need_data=1 | 父块/设计 owner | 不能只看 valid 判通过 |
| OP-07 | io_pipe_req_bits_id | 语义条目号 3-bit；导出 6-bit {3'h0,id}（ProbeEntry.sv#L147；EccEvictEntry.sv#L137） | io_pipe_req_bits_id[5:0] | 父块/MainPipe 按 6-bit id 接收 | 零扩展；高 3 位恒零 | owner 确认 id 宽度合同 | 父块 | 不能验证高 3 位非零来源 |
| OP-08 | io_pipe_resp_bits_id | 3-bit 响应 id；与 3-bit io_id 比较（ProbeEntry.sv#L89） | io_pipe_resp_bits_id[2:0] | 父块响应 id | 与 8 条目配置一致 | 条目数增加时复核 | 父块 | 响应只能匹配低 3 位条目号 |
| OP-09 | lrsc_locked_block_bits | 48-bit 输入；仅比较 [47:6]（ProbeEntry.sv#L105-109；ProbeQueue.sv#L286-293） | io_lrsc_locked_block_bits[47:0] | 父块提供锁定块地址 | 低 6 位不参与比较；块粒度 64B | owner 确认 64B 块粒度 | 父块 | 不能声称低 6 位影响阻塞 |
| OP-10 | io_evict_done_bits | 1-bit；1=tag、0=data（ProbeQueue.sv#L668,691） | io_evict_done_bits | 父块按 tag/data 区分 | 编码已核对；合法域由父块保证 | owner 确认编码与到达时序 | 父块 | 错编码会丢完成事件 |
| OP-11 | perf_0..4_value | 每个事件 1-bit 布尔；导出 6-bit {5'h0,event}（ProbeQueue.sv#L309-318,722-726） | io_perf_*_value[5:0] | 父块 perf 汇总 | 零扩展；高 5 位恒零 | owner 确认消费者按事件位使用 | 父块/CSR | 不能把 6 位当多位计数 |
| OP-12 | perfValidCount/阈值 | 内部 4-bit 寄存，只统计 8 个 probe 条目 `|state`，不含 tag/data evict（ProbeQueue.sv#L294-308） | 无导出端口 | 父块 perf 分类 | 内部统计；stage1 曾写“含 evict”已更正 | owner 确认统计范围（OPEN-004） | 父块/设计 owner | 不能以 evict 占用推断 perf 分类 |
| OP-13 | MainPipeReq 常量字段 | miss/probe/replace/source/error/miss_fail_cause_evict_btot 在 Probe.scala 为常量；生成 RTL 未导出 | 无导出端口 | 若父块需要应由上层合同定义 | 裁剪常量；不影响已导出字段 | owner 确认父块不依赖本层观察 | 父块 | 本层不能观察这些字段 |
| OP-14 | ProbeEntry block_addr | Scala 有 Valid(UInt)；生成 RTL 仅内部 io_block_addr_valid 供 perf 与已裁剪冲突断言使用，顶层无端口 | 无顶层端口 | 本层内部使用 | 内部信号/断言裁剪 | 若要求外部观察则补端口/上层承接 | 父块 | 不能验证块地址冲突检测输出 |
| OP-15 | 断言/非法输入 | Probe.scala#L309-315 opcode 与同块冲突断言；生成 RTL 无 assert、无拒绝输出 | 无 | 父块保证合法域 | 断言裁剪（OPEN-001） | owner 确认合法域责任与是否要求报错 | 父块/设计 owner | 非法探针可能被静默受理，不得作为功能反例/覆盖信用 |
| OP-16 | RR lastGrant | 4-bit 内部寄存器；无复位（RRArbiter10_MainPipeReq.sv#L313,393-396） | 无导出 | 本层 RR 顺序 | 无复位；复位后首授权依赖历史/初值 | owner 确认复位后仲裁起点合同（OPEN-003/005） | 本层/设计 owner | 不能假设复位后固定从 0 开始 |
| OP-17 | resvsetProbeBlock | 1-bit 内部寄存器；无复位；影响 io_pipe_req_valid（ProbeQueue.sv#L286-293） | 无导出 | 下游只看到 valid | 无复位；复位后需时钟沿更新 | 同上 | 本层 | 复位后不能假定立即为 0 |
| OP-18 | req_*/selected_req_bits_* | 数据寄存器无复位；只在状态有效/selected_req_valid 时观察 | 输出 bits 在 valid=0 时可能残留旧值 | 下游仅在 valid=1 采样 | 观察边界：不得采样无效载荷 | owner 确认复位取消语义（OPEN-003） | 本层/父块 | 不能把复位后残留 bits 当新请求 |
| OP-19 | evict done_resp 合并 | 输入 probe_resp 优先；~io_pipe_resp_valid 时合入 done_resp 并强制 replay=1；tag 优先于 data（ProbeQueue.sv#L230-234,696-706；Arbiter2_ProbeResp.sv#L14-17） | 通过 io_pipe_resp 路径内部可见；无独立 done_resp 端口 | 父块驱动 probe_resp；本层把 evict 完成注入 replay | 优先级与 id 合法域需确认 | owner 确认语义与 probe_id 合法域（OPEN-003/005） | 父块/设计 owner | 同时到达时 probe_resp 优先；错 id 可能误重放 |
| OP-20 | 输出级 LRSC 阻塞范围 | resvsetProbeBlock 比较 selected/arb 输出 addr，对 probe 与 evict 均生效；条目级 lrsc 仅 ProbeEntry（ProbeQueue.sv#L286-293） | 无独立阻塞状态输出，仅通过 valid=0 观察 | 下游看到请求被抑制 | 输出级阻塞覆盖所有已选请求 | owner 确认 evict 是否应受 lrsc 阻塞 | 父块/设计 owner | 不能只验证 probe 阻塞 |

## 主要风险与观察限制

| 风险 | 现象与证据 | 影响与应对 |
|---|---|---|
| R1 输入依据非独立签核 | `design__README.md` 声明“整理入口，设计确认待完成”；`design__functional-points-probe-queue.md` 标题为功能点整理；`runtime_options.ut_document_mode=derive` | 所有要求仅可 `inferred`/`open`，最终报告不能宣称硬件通过；需 owner 确认后转 `confirmed` |
| R2 文档与生成 RTL 的响应路径冲突 | `design__functional-points-probe-queue.md#PQ-FP-004` 称“本独立 DUT 中 pipe_resp 由父块 perf 事件驱动，单条目响应完成语义在 DCache 顶层验证”；生成 RTL 实际导出 `io_pipe_resp_valid`、`io_pipe_resp_bits_id`、`io_pipe_resp_bits_replay` 输入并驱动条目状态机（`ProbeQueue.sv#L82-84`） | 两侧证据均保留，不按 RTL 擅自改平文档；建为 OPEN-003，独立 DUT 可先做候选验证但需 owner 确认责任归属 |
| R3 源码断言未进入生成 RTL | `Probe.scala#L309-315` 有 probe 冲突与 opcode 断言；`ProbeQueue.sv` 中无对应 assert 语句 | 非法输入可能被静默受理；不得把非法探针当作功能反例或覆盖信用，合法域须由父块保证（OPEN-001） |
| R4 阻塞与输出时序具寄存延迟 | 条目级 `lrsc_blocked` 经 `RegNext`（`ProbeEntry.sv#L105-109`）；输出级 `resvsetProbeBlock` 寄存（`ProbeQueue.sv#L286-293`）；`selected_req_valid` 单拍缓冲（`ProbeQueue.sv#L263-285`） | 同拍/次拍时序易错；checker 需按沿前采样并在真实握手沿比较，不能以组合直觉断言 |
| R5 阻塞期间输出保持 | `io_pipe_req_valid = selected_req_valid & ~resvsetProbeBlock`；阻塞时 `pipe_req_arb.io_out_ready=0`（`ProbeQueue.sv#L250-251`） | 需验证被阻塞的已选请求保持载荷稳定、无丢失/重复，解除后一次成交；不能把阻塞当取消 |
| R6 响应合并优先级 | `evictRespArb.io_out_ready = ~io_pipe_resp_valid`；仅当无 `io_pipe_resp_valid` 时 evict 完成响应合入条目响应路径（`ProbeQueue.sv#L230-234,696-706`） | 同时到达时 probe 响应优先；需覆盖竞争与 id 关联，避免错配条目 |
| R7 复位覆盖不完整 | 复位仅清 `state`/`replaying`/`selected_req_valid`；`req_*`、`selected_req_bits_*`、`io_pipe_req_valid_REG`、`resvsetProbeBlock` 无复位（`ProbeQueue.sv#L263-319`、`ProbeEntry.sv#L84-110`） | 无效状态不得采样载荷；复位取消语义与首拍行为待确认（OPEN-003）；CHECK 需避免以未复位寄存器作期望 |
| R8 vaddr 位构造与位宽裁剪 | `vaddr = {36'h0, data[2:1], addr[11:0]}`（`ProbeQueue.sv#L227-228`）；高 36 位恒零 | 需覆盖 data[2:1] 与 addr[11:0] 组合及高位恒零；不能把导出位宽或别名位含义当作已确认需求 |
| R9 evict 行为缺功能点定义 | `EccEvictEntry.sv`/`EccEvictEntry_1.sv` 与 `Probe.scala#L60-115` 定义局部 evict 状态机，但现有功能点文档只列 PQ-FP-001..004 | 该族只能作为 inferred 候选纳入覆盖与场景，责任与期望需 owner 确认；不能因未列文档而默认不适用 |
| R10 输出依赖非直接端口数据 | `io_pipe_req_bits_cmd` 对 evict 为 5'h10（M_FLUSH）、probe 为 0；`local_evict`/`local_evict_tag` 仅 evict 置位；`probe_param` evict 固定为 toN=2、`probe_need_data` 固定为 1（`RRArbiter10_MainPipeReq.sv#L132-312`） | 请求字段需逐字段与独立期望比较，包括高/低位零扩展与固定值；不得只看 valid 即判通过 |
| R11 perf 统计范围与延迟 | `perfValidCount` 只统计 8 个 probe 条目的 `|state`，不含 tag/data evict（`ProbeQueue.sv#L294-308`）；阈值 0..1/3..4/5..6/7..8，count=2 不命中任何分类；`perf_0` 相对 fire 延迟 2 拍，`perf_1..4` 相对条目状态变化延迟 3 拍；perf 寄存器无复位 | 期望模型必须按 probe-only 范围与 2/3 拍延迟；不能沿用“含 evict”或零延迟假设（已更正 stage1 PQ-REQ-009 表述） |
| R12 多组寄存器无复位 | `RRArbiter10_MainPipeReq.lastGrant`（`RRArbiter10_MainPipeReq.sv#L313,393-396`）、`resvsetProbeBlock`、`selected_req_bits_*`、`ProbeEntry.req_*`/`io_pipe_req_valid_REG`、`EccEvictEntry.req_*`、perf 寄存器均无复位 | 复位后不得假设这些寄存器为 0；观察须等状态有效或时钟沿更新，避免以未复位值作期望 |
| R13 输出级 LRSC 阻塞覆盖 evict | `resvsetProbeBlock` 比较 selected/arb 输出 addr，对 probe 与 evict 已选请求都生效（`ProbeQueue.sv#L286-293`）；条目级 lrsc 仅在 ProbeEntry | 不能只验证 probe 的 lrsc 阻塞；evict 请求也会被输出级抑制，需纳入场景 |
| R14 evict 响应合并优先级与合法域 | `evictRespArb.io_out_ready=~io_pipe_resp_valid`；tag done_resp 优先于 data；done_resp 以 `req_probe_id` 注入 replay=1（`ProbeQueue.sv#L230-234,696-706`；`Arbiter2_ProbeResp.sv#L14-17`） | 同时到达时 probe_resp 优先；上游须保证 probe_id 合法对应等待响应条目，否则可能误重放 |

## 覆盖目标与口径

- 功能覆盖：使用行为族组织的功能覆盖组，默认目标为每组 100% 命中；先围绕已声明行为族建立 `probe_queue.probe`（受理、字段、param、need_data、LRSC 阻塞/放行）及响应/evict/仲裁/perf/reset 等候选组，具体 bin 与采样点在覆盖阶段落实。历史文档中的 `pq.probe` 组名与历史 100% 数字仅作参考，不构成本轮覆盖信用。
- 原生覆盖：`ut_line_coverage=true`，需采集当前构建的原生行计数；按 `guide_doc/ut_coverage.md` 使用 `CoverageInfo` 审阅当前签名全量，默认阈值 line 90%、branch 90%、toggle 90%（有效覆盖率，已独立依据 `justified` 的点排除在分子外但保留分母）。必验零点须补合法激励或用例；`justified`/`optional` 只能依据独立合同/配置/结构证明逐点登记，不能靠整行统一豁免。历史报告的 ProbeQueue line 103/107、branch 60/96、toggle 34.1% 只属旧基线证据，本轮必须重新测量并逐项处置。
- 覆盖口径边界：功能 bin 命中、场景标签、PASS 退出码均不能替代真实字段比较；所有覆盖统计须来自本轮签名运行回执，并在功能覆盖达标复核后进入最终交付。

## 退出约定与残余

本次任务为完整配置的 ProbeQueue 独立 UT 验证（`ut_task` 为空、`ut_document_mode=derive`），至少交付真实环境与场景执行结果、当前签名全量回执、原生覆盖与功能覆盖审阅、问题记录及最终报告。退出分项约定：

- 报告交付（允许披露未完成范围）：可以交付经验证的局部结论与明确残余；必须如实说明 `inferred/open` 项目、未执行/未覆盖范围及数据口径，不得把文档完成、骨架完成或历史结果当作硬件通过。当前 derive 模式下最终整体结论预计带 INCOMPLETE，除非设计 owner 补齐独立确认。
- 硬件通过：要求全部必验要求有 `confirmed` 独立依据和当前基线真实通过证据、全部 active 场景完成独立比较、功能覆盖达到目标、原生覆盖零点全部有依据处置、无未关闭设施错误或未归因 FAIL。本次未收到正式硬件签核要求，也未提供可确认的独立规格；若用户要求“硬件通过”结论，应先补齐 OPEN-001..005 的独立输入与 owner 确认后重启，不得自行把 inferred 升格为 confirmed。
- 必验与排除：必验范围为通过公开端口的本层行为族（见 YAML），出域/承接项（B source/opcode 检查、MainPipe 数据执行、ProbeAck 端到端、evict 执行、LR/SC 状态维护、perf 汇总）必须标注承接方且不得计入本层通过；未运行或不可观察的范围在验证规格中保持 gap/deferred，不伪造 PASS。
- 残余关闭条件：任何 `gap`/`open` 项需写明缺陷类别、影响、证据位置、承接层、关闭条件与下一实验；必要条件缺失时保留证据并交由操作者/负责人确认，不绕过、不删断言、不降低目标。

## 待确认项（open）

| ID | 问题 | 缺失材料 | 关闭条件 | 下一确认动作与影响 |
|---|---|---|---|---|
| OPEN-001 | 生成 RTL 未保留 `Probe.scala#L309-315` 的 opcode/同块 probe 冲突断言；B source/opcode 亦未导出端口 | 父块对 `io_mem_probe` 合法输入域的书面合同，以及断言裁剪是否符合设计意图的说明 | 取得设计 owner 对合法输入前提与断言位置的确认；若要求 DUT 报错则形成独立要求与缺口 | 向 DCache/ProbeQueue 负责人确认；在此之前仅施加合法 ProbeBlock 请求，不将非法探针结果算作功能通过，且记录断言裁剪观察 |
| OPEN-002 | 工作区整理文档提到的基线（`design__README.md`/`verification__README.md` 中不同日期与 git 标识）与当前 RTL 生成版本的一致映射未独立确认；设计要求未签核 | 本轮 RTL 对应的确切上游基线/commit、设计 owner 签核的接口/时序规格 | 取得启动时提供且未变化的独立规格文件或 owner 签核版本，并重新 `UTProject(action="inspect")` 核对指纹 | 向操作者/设计 owner 索取版本映射与规格；在此之前所有行为保持 inferred/open，最终仅可做带披露的报告交付 |
| OPEN-003 | 响应完成与 replay/retry 的验证责任存在冲突：功能点文档 PQ-FP-004 称独立 DUT 无法自闭环、由 DCache 顶层 `test_probe_ack` 验证；生成 RTL 却导出 `io_pipe_resp_*` 并驱动条目状态机；同时复位取消在途请求的语义未确认 | owner 对独立 DUT 是否验证 pipe_resp 完成/replay/replay-retry 及复位取消语义的确认 | 取得书面确认；若本层负责则补完整响应完成/replay 检查，否则明确承接并记录未证明范围 | 向负责人确认；在此之前按 RTL 候选行为建立 inferred 场景与检查点，不将其宣称为已签核要求，也不因文档一句话忽略已导出的端口 |
| OPEN-004 | perf 统计与延迟口径未确认：`perfValidCount` 只统计 probe 条目、不含 tag/data evict；count=2 不命中任何分类；`perf_0` 延迟 2 拍、`perf_1..4` 延迟 3 拍；perf 寄存器无复位 | owner 对 perf 统计范围、阈值边界、延迟与复位行为的确认 | 取得书面合同并更新 PQ-REQ-009/CP-PERF 与覆盖口径 | 向父块/设计 owner 确认；在此之前按 RTL 候选行为建立 inferred 期望并在报告披露，不把 evict 占用计入 perf 分类 |
| OPEN-005 | 观察精度与裁剪项未独立确认：vaddr 高位恒零/别名位、evict 地址低 6 位清零、id/perf 零扩展、MainPipeReq 常量裁剪、输出级 lrsc 对 evict 阻塞、无复位寄存器边界 | owner 对上述字段合同、消费者需求与复位取消语义的确认 | 逐项给出独立消费者合同或确认裁剪；缺失字段保持未证明，不按现有端口改小要求 | 向父块/设计 owner 确认；按 OP-01..OP-20 跟踪，未关闭项在验证规格中保持 gap/open |

## 检查点设计与观察边界

以下逐检查点对照实际导出端口、有效采样相位与独立判据状态；方案本身不等同于 checked，实际场景与范围处置留待验证规格阶段安排。

| checkpoint | 主要可观察字段与有效相位 | 独立判据与未决承接 |
|---|---|---|
| CP-ACCEPT-ALLOC | `io_mem_probe_ready` 沿前组合值；`io_mem_probe_valid && io_mem_probe_ready` 上升沿记接受；`io_pipe_req_bits_id` 真实握手沿 | 独立 8 槽空闲表/最低编号分配；条目数与非法域合同见 OPEN-001/002 |
| CP-VADDR | `io_pipe_req_bits_addr/vaddr/id/probe_param/probe_need_data` 真实握手沿 | 独立位拼接公式与零扩展；别名位/高位常量见 OPEN-005/OP-03 |
| CP-FIELDS | `io_pipe_req_bits_*` 全部字段真实握手沿 | 输入快照+固定常量；权限编码/常量裁剪见 OPEN-005/OP-06 |
| CP-LRSC | `io_pipe_req_valid/bits` 沿前；`io_lrsc_locked_block_valid/bits` 输入 | 独立 [47:6] 块比较模型；生效拍、evict 输出级阻塞见 OPEN-005/OP-09/OP-20 |
| CP-RESVSET | `io_update_resv_set` 沿后次拍起的 `io_pipe_req_valid/bits` | 独立缓冲/阻塞模型；`resvsetProbeBlock` 无复位边界见 OPEN-005/OP-17 |
| CP-RESP-REPLAY | `io_pipe_resp_valid/bits_id/bits_replay` 沿；`io_mem_probe_ready` 与后续 `io_pipe_req` 握手 | 独立条目状态模型；响应完成职责冲突与 retry 合同见 OPEN-003 |
| CP-EVICT | evict `valid&&ready` 上升沿；`io_pipe_req` local_evict 等字段握手沿；done_resp 无独立端口仅经条目行为间接观察 | 独立 evict 状态/字段模型；done_resp 合并优先级与 probe_id 合法域见 OPEN-005/OP-19 |
| CP-ARB-HOLD | 每个真实 `io_pipe_req` 握手沿的 id/字段；背压/阻塞沿的 valid 与字段稳定 | 独立 RR+buffer 模型（复位后起始由实测首个授权建立）；公平性/lastGrant 无复位见 OPEN-005/OP-16 |
| CP-PERF | `io_perf_0..4_value` 沿前；占用数/fire 由公开接受/响应/握手历史推算，不读内部计数 | 独立 probe-only 阈值模型；统计范围/延迟/无复位见 OPEN-004/OP-11/OP-12 |
| CP-RESET | 复位沿与释放后 `ready` 与 `io_pipe_req_valid`；不采样 valid=0 时的 bits 载荷 | 仅候选清 0 观察；在途取消与无复位寄存器边界见 OPEN-003/005/OP-18 |
| CP-LEGAL | 静态对照源码断言与生成端口/结构；动态仅施加合法域输入 | OPEN-001/OP-01/OP-15；非法输入不作反例或覆盖信用，不计通过 |

## 规格复核记录（3.4.2）

- 核对范围：逐项对照 `ut_project/results/input_inventory.json`、`ProbeQueue/Probe.scala`、生成 RTL（`ProbeQueue.sv`、`ProbeEntry.sv`、`EccEvictEntry.sv`、`EccEvictEntry_1.sv`、`RRArbiter10_MainPipeReq.sv`、`Arbiter2_ProbeResp.sv`）、`ProbeQueue/filelist.f` 与整理文档 `design__functional-points-probe-queue.md`、`design__README.md`、`verification__README.md`（以及历史报告 `verification__writeback-probe-20261024.md`），核对 behavior_groups、requirements、checkpoints 与 OP/OPEN 表是否指向同一行为与责任边界。
- 输入文档状态：本次 `document_mode=derive` 且 `UTProject(action="inspect")` 的 `documents={}`，没有可按物理行审阅的原始输入文档；按 `guide_doc/ut_stages.md` 不补造逐行映射文件，仅核对设计依据、功能分组、要求与检查点。
- 实际修正：3.1 新增来源归属与未分类来源留项表并把 `DCacheWrapper.scala`、整理文档/历史报告明确为不归属行为族或仅作上下文；3.2 修正 PQ-REQ-006 响应合并路径表述、PQ-REQ-008 阻塞空缓冲可预选行为并同步 G-ARB；3.3 为 11 个 checkpoint 补齐有效采样相位、实际观察字段、独立比较器来源与 completion 完成义务，新增检查点观察边界表；3.4.2 同步 G-ENTRY-LIFE 与 PQ-REQ-008 timing 的一致性。
- 原文含义核对：功能点 PQ-FP-001/002/003 与生成 RTL 的受理、字段、LRSC 阻塞行为一致并已映射到对应行为族/检查点；PQ-FP-004 称独立 DUT 的 pipe_resp 由父块 perf 驱动、完成语义在顶层验证，但生成 RTL 导出 `io_pipe_resp_valid/bits_id/bits_replay` 并驱动条目状态机，两侧证据按 OPEN-003 保留、未按 RTL 改平；生成 RTL 存在但现有功能点未单列的 evict 行为族按 inferred 保留并登记 OPEN-005；Probe.scala#L309-315 断言未保留且无 source/opcode 端口按 OPEN-001 保留。
- 待确认项：OPEN-001..005 全部保持 open，不把 inferred/open 升格为 confirmed；本阶段未运行 DUT、未编写场景、未声称验证或硬件通过。

```yaml
kind: design
dut: ProbeQueue
behavior_groups:
  - id: G-PROBE-ACCEPT
    behavior: 存在空闲 probe 条目时受理 B 通道 probe 请求并按最低空闲编号分配条目，保存地址、虚拟地址、权限与 needData；ready 为条目空闲的 OR
    source: ProbeQueue/Probe.scala#L221-267
    responsibility: 本层 ProbeQueue；B source/opcode 合法性与同块冲突由父块/上游保证
    requirements: [PQ-REQ-001, PQ-REQ-002]
  - id: G-PROBE-REQ
    behavior: 已接受 probe 条目在 MainPipe 请求通道输出 probe 请求并原样携带 param、need_data、addr、vaddr 与零扩展条目 id；probe 的 local_evict/tag/clean_only/way_en/cmd 固定为 0
    source: ProbeQueue/ProbeEntry.sv#L142-147
    responsibility: 本层 ProbeQueue；MainPipe 响应数据与 C 通道 ProbeAck 由父块/顶层承接
    requirements: [PQ-REQ-003]
  - id: G-LRSC-BLOCK
    behavior: probe 条目在 LR/SC 块匹配时被寄存抑制；输出级对任意已选请求（含 evict）按块匹配阻塞；update_resv_set 在下一拍阻塞所有已选请求输出；释放后可继续
    source: ProbeQueue/ProbeEntry.sv#L105-109
    responsibility: 本层 ProbeQueue；LR/SC 保留状态集合由父块维护
    requirements: [PQ-REQ-004, PQ-REQ-005]
  - id: G-ENTRY-LIFE
    behavior: 条目等待响应时仅消费响应合并路径中匹配自身 id 的响应（直接 io_pipe_resp_valid 优先，无直接响应时合入 evict done_resp，见 PQ-REQ-007）；replay=0 释放，replay=1 回请求态且需 retry_ready（tag/data evict 均空闲）后重发；不匹配/无效响应无影响
    source: ProbeQueue/ProbeEntry.sv#L89-97
    responsibility: 本层 ProbeQueue 的条目状态机；是否由独立 DUT 完整验证响应责任待 owner 确认
    requirements: [PQ-REQ-006]
  - id: G-EVICT
    behavior: tag/data 局部 evict 请求被受理后产生 local_evict 的 MainPipe 请求（块对齐、固定 toN/need_data=1/M_FLUSH、id 零扩展 probe_id）；evict_done 按 bits 选择条目完成；probe=1 时生成 replay done_resp 并在无 probe_resp 时合入响应路径，tag 优先于 data
    source: ProbeQueue/ProbeQueue.sv#L650-706
    responsibility: 本层 ProbeQueue；实际淘汰执行与 evict_done 产生由 MainPipe/WBQ/父块负责
    requirements: [PQ-REQ-007]
  - id: G-ARB
    behavior: 8 个 probe 条目与 2 个 evict 条目经 10 路 RR 仲裁进入单拍输出缓冲，背压/阻塞时保持、无丢失重复；同拍成交与新选入可切换；阻塞时缓冲满则停接新仲裁、缓冲为空仍可预选一拍但输出被抑制；lastGrant 无复位
    source: ProbeQueue/RRArbiter10_MainPipeReq.sv#L313-444
    responsibility: 本层 ProbeQueue 仲裁与输出保持；下游消费时序由父块负责
    requirements: [PQ-REQ-008]
  - id: G-PERF
    behavior: perf_0 统计 io_pipe_req 成交事件；perfValidCount 仅统计 8 个 probe 条目非 invalid 数并经阈值分类为 perf_1..4，全部经寄存后输出 6-bit 零扩展值
    source: ProbeQueue/ProbeQueue.sv#L294-318
    responsibility: 本层 ProbeQueue；perf 汇总与上报由父块/CSR 承接
    requirements: [PQ-REQ-009]
  - id: G-RESET
    behavior: 异步复位清除 probe/evict 条目状态、replaying 与 selected_req_valid；数据/阻塞/perf/RR 指针寄存器无复位，释放后条目恢复可受理
    source: ProbeQueue/ProbeQueue.sv#L263-269
    responsibility: 本层 ProbeQueue 的可观察复位响应；在途请求取消语义待确认
    requirements: [PQ-REQ-010]
  - id: G-LEGAL-DOMAIN
    behavior: 合法 B 请求仅包含 ProbeBlock 且不与在途条目同块；生成 RTL 未保留对应断言，本层没有非法请求拒绝输出
    source: ProbeQueue/Probe.scala#L309-315
    responsibility: 合法输入域由父块/上游保证；本层是否要求报错或保留断言待 owner 确认
    requirements: [PQ-REQ-011]
requirements:
  - id: PQ-REQ-001
    statement: 当至少一个 probe 条目 state==0 时 io_mem_probe_ready 为 1，在 io_mem_probe_valid 与 ready 同时为 1 的上升沿接受请求并分配给编号最低的空闲条目（alloc_idx 优先级编码 0..7）；8 个条目均非空闲时 ready 为 0 且不接受新请求；B 请求的 source/opcode 不在生成端口内
    precondition: 复位释放；B 请求为合法 ProbeBlock 且不与在途条目同块；条目状态按本模块复位初值
    observation: io_mem_probe_ready 在推进沿前采样；接受后条目的地址与字段进入 MainPipe 请求并在后续拍从 io_pipe_req 观察
    timing: 接受沿后条目进入 s_pipe_req，再经仲裁与输出寄存后发请求；ready 组合反映条目空闲情况
    source: ProbeQueue/ProbeQueue.sv#L206-226
    basis: inferred
    next_action: 取得设计 owner 签核的独立接口/微架构规格后核对 ready 与分配规则并转 confirmed
  - id: PQ-REQ-002
    statement: 条目保存 B.address、B.param、B.data[0] 为 needData，并以 vaddr = {36'b0, B.data[2:1], B.address[11:0]} 构造 50-bit 虚拟地址（高 36 位恒零，别名位位于 [13:12]）；条目 id 为分配索引零扩展的 6-bit 值 {3'b0, alloc_idx}
    precondition: 合法 B 请求被接受
    observation: 在对应条目的 MainPipe 请求握手沿比较 addr、vaddr、probe_param、probe_need_data 与 id
    timing: 字段在请求产生期间保持稳定，直到被 MainPipe 接收
    source: ProbeQueue/ProbeQueue.sv#L227-228
    basis: inferred
    next_action: 向 owner 确认别名位来源与 vaddr 高位常量合同后转 confirmed
  - id: PQ-REQ-003
    statement: probe 请求在 io_pipe_req 输出时 probe_param 等于 B.param、probe_need_data 等于 B.data[0]、addr/vaddr 与条目保存值一致；probe 条目的 local_evict=0、local_evict_tag=0、local_evict_clean_only=0、local_evict_way_en=0、cmd=0，id={3'b0,条目号}
    precondition: 存在已接受且未完成的 probe 条目并获得仲裁；未被 LRSC/update_resv_set 阻塞
    observation: io_pipe_req_valid 与 io_pipe_req_ready 同时为 1 的上升沿采样全部请求字段
    timing: 请求字段来自被仲裁条目，输出寄存一拍后在 handshake 时被消费
    source: ProbeQueue/ProbeEntry.sv#L142-147
    basis: inferred
    next_action: 由 owner 确认 param 编码域与固定字段合同；当前按 RTL 候选行为建检查
  - id: PQ-REQ-004
    statement: probe 条目在 s_pipe_req 时若 LR/SC 保留块有效且其块地址 [47:6] 等于目标地址 [47:6] 则请求被寄存抑制，比较成立后的下一拍生效；输出级 resvsetProbeBlock 对任意已选请求（probe 或 evict）按同样的 [47:6] 块比较阻塞；保留块不匹配时可成交，释放后原请求可继续
    precondition: 合法 probe 请求已进入条目/输出路径；io_lrsc_locked_block 输入由父块合法驱动
    observation: 在若干上升沿观察 io_pipe_req_valid 是否被抑制、请求字段是否保持；比较块地址与 [47:6] 关系
    timing: 条目级 io_pipe_req_valid_REG 与输出级 resvsetProbeBlock 均经寄存，阻塞在比较成立后的下一拍生效；解除后下一拍恢复发请求
    source: ProbeQueue/ProbeEntry.sv#L105-109
    basis: inferred
    next_action: 确认阻塞生效拍、跨块边界、evict 是否受输出级 lrsc 阻塞与释放恢复的精确时序合同后转 confirmed（OPEN-005）
  - id: PQ-REQ-005
    statement: io_update_resv_set 为 1 的上升沿使下一拍所有已选请求（probe 与 evict）输出被 resvsetProbeBlock 阻塞，该拍 io_pipe_req_valid=0 不成交且已选请求保持；update_resv_set 撤销且无匹配保留后恢复；resvsetProbeBlock 无复位
    precondition: 有已选待发请求或正在发起新请求；io_update_resv_set 为合法单拍或持续控制
    observation: 在 update_resv_set 采样沿后的下一拍检查 io_pipe_req_valid 为 0、请求字段保持；恢复后首次握手携带原请求
    timing: 阻塞由 resvsetProbeBlock 寄存，严格延后一拍；阻塞期间 pipe_req_arb.io_out_ready = ~selected_req_valid（缓冲满时为 0）
    source: ProbeQueue/ProbeQueue.sv#L286-293
    basis: inferred
    next_action: 向 owner 确认 update_resv_set 阻塞范围（含 evict）与持续时间语义，并确认 resvsetProbeBlock 无复位边界
  - id: PQ-REQ-006
    statement: 条目处于等待响应态（state==2）时，仅当响应合并路径 valid 且 3-bit 响应 id 等于本条目 id 时被消费（无直接 io_pipe_resp_valid 时由 evict done_resp 合入，见 PQ-REQ-007）；replay=0 时条目释放回 state==0，replay=1 时回 state==1 且 replaying 置 1，重发受 ~replaying|retry_ready 约束；retry_ready = tagEvict.ready & dataEvict.ready（两个 evict 条目均空闲）；id 不匹配、valid=0 或不在等待态不影响条目
    precondition: 已发出 probe 请求并处于等待响应态；响应由父块合法驱动；retry 期间 evict 条目状态合法
    observation: 观察对应 id 的响应沿后 io_mem_probe_ready/条目是否释放，或 replay 后 io_pipe_req 是否重新出现且字段保持；检查无多余请求
    timing: 响应在上升沿判断并更新状态；replay 重发受 ~replaying|retry_ready 约束；replaying 仅在 replay=0 响应或复位时清 0
    source: ProbeQueue/ProbeEntry.sv#L89-97
    basis: inferred
    next_action: 解决 OPEN-003：确认独立 DUT 的响应完成/replay 责任与期望，并明确 retry_ready 合同
  - id: PQ-REQ-007
    statement: tag/data evict 条目空闲（state==0）时受理 EccEvictReq，产生 local_evict=1 的 MainPipe 请求：local_evict_tag=isTag（tag=1,data=0）、local_evict_clean_only=req.clean_only、local_evict_way_en=req.way_en、probe_param=2(toN)、probe_need_data=1、cmd=5'h10(M_FLUSH)、addr={req.addr[47:6],6'h0}、vaddr={req.vaddr[49:6],6'h0}、id={3'b0,req.probe_id}；收到对应 io_evict_done（bits=1 选 tag，bits=0 选 data）后若 req.probe=1 则进入 waitRetry 输出 id=req.probe_id 的 done_resp 并等待被接收，否则直接释放；done_resp 仅在 ~io_pipe_resp_valid 时合入条目响应路径并强制 replay=1，tag done_resp 优先于 data
    precondition: evict 条目为空；evict 请求字段合法；io_evict_done 按 bits 区分 tag/data 合法到达
    observation: io_tag_evict_ready/io_data_evict_ready、io_pipe_req 上 local_evict 字段、evict_done 后条目状态与 done_resp 对 ProbeEntry 的重试影响
    timing: 请求受理后下一拍发 MainPipe 请求，等待 io_evict_done 与响应回收；done_resp 与 probe 响应竞争时 probe_resp 优先
    source: ProbeQueue/ProbeQueue.sv#L650-706
    basis: inferred
    next_action: 现有功能点缺该族要求，向 owner 确认 evict 请求字段、io_evict_done bits 编码、done_resp 优先级与 probe_id 合法域（OPEN-005）
  - id: PQ-REQ-008
    statement: 8 个 probe 条目与 2 个 evict 条目（输入 0..7、8 tag、9 data）经 10 路 RR 仲裁；每次 arb 输出成交后 lastGrant 更新为被选索引，仲裁从 lastGrant 之后轮转；被选请求经 selected_req_valid/bits 单拍缓冲后在 io_pipe_req 输出，背压时保持有效载荷不变且不丢失不重复；缓冲可在当前请求成交的同拍接收下一个仲裁结果；阻塞（resvsetProbeBlock=1）期间已选缓冲保持、不成交且不接收新仲裁，缓冲为空时仍可把仲裁结果预选进 selected 缓冲但 io_pipe_req_valid=0；lastGrant 无复位
    precondition: 多个条目同时有合法请求；io_pipe_req_ready 可被下游拉低；无复位
    observation: 记录每次 io_pipe_req 真实握手沿的字段序列与来源 id；检查背压期间 valid 与字段稳定、解除后每请求恰好一次、多个同拍请求按 RR 顺序出现
    timing: RR 仲裁组合选择，输出 selected_req 寄存一拍；同拍成交与新选入可切换；阻塞拍 arb out ready = ~selected_req_valid（缓冲满时为 0，空缓冲时为 1 可预选但 io_pipe_req_valid 仍为 0）
    source: ProbeQueue/RRArbiter10_MainPipeReq.sv#L313-444
    basis: inferred
    next_action: 确认是否存在公平性/有界等待合同及 lastGrant 无复位的复位后仲裁起点合同后转 confirmed（OPEN-003/005）；当前验证 RR 顺序与保持性质
  - id: PQ-REQ-009
    statement: perf_0_value 统计 io_pipe_req 成交事件（含 probe 与 evict 请求），经 2 级寄存器输出；perfValidCount 为 8 个 probe 条目非 invalid 数（|state）的 1 级寄存，不包含 tag/data evict 条目；阈值分类为 perf_1：<2（0..1）、perf_2：3..4、perf_3：5..6、perf_4：>6（7..8），count=2 不命中任何分类；perf_1..4 在 perfValidCount 后经 2 级寄存器输出；所有 perf 输出 6-bit 仅 bit0 有效、高 5 位恒零；perf 寄存器无复位
    precondition: 条目状态变化或 io_pipe_req fire；复位后观察
    observation: 在对应延迟后采样 io_perf_*_value，与独立计算的占用数分类及成交事件比较
    timing: perf_0 相对 fire 延迟 2 拍；perf_1..4 相对条目状态变化延迟 3 拍（perfValidCount 1 拍 + 输出 2 拍）；perf 寄存器无复位
    source: ProbeQueue/ProbeQueue.sv#L294-318
    basis: inferred
    next_action: 向 owner 确认 perf 统计范围（probe-only、count=2 无分类）、延迟（2/3 拍）、6-bit 零扩展与无复位合同后转 confirmed（OPEN-004）
  - id: PQ-REQ-010
    statement: 异步高有效复位清除所有 probe 条目 state→0/replaying→0、所有 evict 条目 state→0、selected_req_valid→0；复位释放后 io_mem_probe_ready 与 evict ready 按空闲条目恢复、io_pipe_req_valid=0；数据寄存器 req_*、io_pipe_req_valid_REG、selected_req_bits_*、resvsetProbeBlock、perfValidCount、perf 输出寄存器与 RR lastGrant 无复位；复位前在途请求是否取消及复位后首拍行为需按确认后的合同判定
    precondition: 存在或不存在在途条目时施加复位；复位释放时无非法输入
    observation: 复位期间与释放后的 ready、io_pipe_req_valid、后续新请求的响应；不采样无复位数据寄存器载荷
    timing: state/replaying/selected_req_valid 在 reset 上升沿立即清 0；其余无复位寄存器只能在状态有效后观察；resvsetProbeBlock 与 lastGrant 需时钟沿更新
    source: ProbeQueue/ProbeQueue.sv#L263-269
    basis: open
    next_action: 向 owner 确认在途请求取消语义、复位生效沿与无复位数据/阻塞/perf/仲裁寄存器的观察边界；确认后补全期望并转 inferred/confirmed（OPEN-003/005）
  - id: PQ-REQ-011
    statement: 合法 B 请求域要求 opcode 为 Probe 且同一块在途时不再发起同块 probe；生成 RTL 不包含 Probe.scala 的对应断言，也没有拒绝非法 B 请求的导出输出，非法输入责任由父块/上游或确认后的新要求承接
    precondition: 观察源码断言与导出 RTL 的差异；动态只施加合法 ProbeBlock 且无同块在途重复的请求
    observation: 静态核对 Probe.scala#L309-315 与生成 RTL 端口/结构；动态检查合法输入下 B ready/接受行为
    timing: 非法输入不用于判定正常功能；若确认需要断言则另立缺口与实验
    source: ProbeQueue/Probe.scala#L309-315
    basis: open
    next_action: 向 owner 确认断言裁剪与非法输入责任；若要求本层检查则登记缺口并补独立观测
checkpoints:
  - id: CP-ACCEPT-ALLOC
    requirement: PQ-REQ-001
    stimulus: 复位释放后保持 B.valid 为 1 连续提交多个合法 ProbeBlock 请求，覆盖按序填充、8 条目全占用（此时 ready 应为 0 且不再接受）与响应释放后再分配；穿插同时有效与空闲变化
    observation: 在 clock 上升沿前（沿前组合值）采样 io_mem_probe_ready；仅在 io_mem_probe_valid && io_mem_probe_ready 的上升沿记录接受；跟踪接受时的 alloc_idx 与后续 io_pipe_req_bits_id 来源（不读取 DUT 内部 state）
    comparison: 与独立 8 槽空闲表/最低编号分配模型比较 ready、接受时刻、alloc_idx 与请求 id；期望来自 B 请求历史与条目状态模型，不读取 DUT 内部寄存器
    completion: 所有已接受请求逐身份结清（无丢失、重复或额外请求），覆盖 0..8 占用与释放后再分配；非法 B 域不纳入，OPEN-001 保留
  - id: CP-VADDR
    requirement: PQ-REQ-002
    stimulus: 构造不同 B.data[2:1]、B.address[11:0] 与地址高位组合的合法 ProbeBlock 请求（覆盖别名位与块内偏移）
    observation: 在对应条目首次真实 io_pipe_req_valid && io_pipe_req_ready 上升沿采样 io_pipe_req_bits_addr/vaddr/id/probe_param/probe_need_data
    comparison: 独立按 {36'b0,data[2:1],addr[11:0]} 计算 50-bit vaddr 并逐字段比较 addr/id；核对 vaddr[49:36] 恒零与别名位 [13:12] 与输入一致
    completion: 每个已接受请求在真实握手沿恰好比较一次并结清；别名位含义与高位常量合同保持 OPEN-005，未确认前仅按 inferred 记录差异
  - id: CP-FIELDS
    requirement: PQ-REQ-003
    stimulus: 覆盖三种 param 编码与 need_data(B.data[0])=0/1 的合法 probe，分别单独及并发提交
    observation: 在 io_pipe_req_valid && io_pipe_req_ready 上升沿采样全部 io_pipe_req_bits_* 字段；仅在真实握手沿消费字段
    comparison: 与输入请求快照逐字段比较 probe_param/probe_need_data/addr/vaddr/id；独立期望另核对 probe 请求 local_evict=0、local_evict_tag=0、local_evict_clean_only=0、local_evict_way_en=0、cmd=0、id 高 3 位为 0
    completion: 所有 param/need_data 组合与并发 accept 均至少完成一次真实握手比较，无字段差异且已接受请求全部结清；固定常量与权限编码合同待 OPEN-005
  - id: CP-LRSC
    requirement: PQ-REQ-004
    stimulus: 对同块与不同块地址（比较 [47:6]）分别设置/清除 io_lrsc_locked_block，提交 probe 与 evict 并观察请求；覆盖块偏移低 6 位不同的同块地址及跨块相邻地址
    observation: 逐沿在上升沿前采样 io_pipe_req_valid、io_pipe_req_bits_* 字段稳定性与真实握手；记录 io_lrsc_locked_block_valid/bits[47:6] 与当前被比较地址；覆盖条目级与输出级（含 evict）阻塞
    comparison: 独立块比较模型预测条目级寄存（下一拍生效）与输出级 resvsetProbeBlock 寄存（下一拍生效）的抑制/放行时刻，核对阻塞拍无成交、字段保持、无丢失及释放后原请求首次握手恰好一次
    completion: 同块/异块、probe/evict、低 6 位差异与释放恢复均覆盖并结清全部已接受请求；生效拍/取消合同与 evict 是否受输出级阻塞保持 OPEN-005
  - id: CP-RESVSET
    requirement: PQ-REQ-005
    stimulus: 在 probe/evict 已选请求、空缓冲发起请求与持续请求期间施加单拍及持续 io_update_resv_set；覆盖缓冲满与缓冲为空的阻塞情形
    observation: 在 update_resv_set 采样沿后的次拍及后续沿按上升沿前值采样 io_pipe_req_valid 与 io_pipe_req_bits_*；检查缓冲满时保持、缓冲空时是否预选新仲裁结果但 io_pipe_req_valid 仍为 0
    comparison: 核对次拍起阻塞、字段保持、每请求恰好成交一次且无额外请求、解除后首次握手携带原请求；resvsetProbeBlock 无复位，复位后初值/阻塞行为不假设为 0 并单列
    completion: 单拍/持续 update_resv_set、已选/空缓冲与解除恢复均覆盖且所有已接受请求最终结清；复位后初值行为保持 OPEN-005
  - id: CP-RESP-REPLAY
    requirement: PQ-REQ-006
    stimulus: 条目发出请求并处于等待响应后，驱动匹配 id 的 io_pipe_resp_valid（replay=0/1）、不匹配 id、valid=0 与非等待态响应；replay 后控制 tag/data evict 条目占用以改变 retry_ready
    observation: 仅在响应采样上升沿与后续 io_pipe_req 握手沿观察公开结果：条目释放后 ready 可用于该槽、重试请求出现的字段与时机、replay 前后字段保持、无匹配/无效响应的无影响；不直接读取内部 state/replaying
    comparison: 独立条目状态模型（由接受/请求握手/响应历史驱动）预测 completion、replay 回请求态、replaying 对重发的约束与 retry_ready=tagEvict.ready & dataEvict.ready；核对不匹配/非等待态响应不改变后续请求序列且无重复请求
    completion: 匹配 replay=0/1、不匹配 id、valid=0 与非等待态覆盖，每次完成/重放后请求序列与已接受请求结清；响应完成/retry 责任按 OPEN-003 保持未决，当前 inferred 不计已确认通过
  - id: CP-EVICT
    requirement: PQ-REQ-007
    stimulus: 向 tag/data evict 入口提交 local evict 请求，覆盖 req.probe 0/1、way_en/clean_only 组合、evict_done bits=1/0、同时 tag/data 完成及与 probe 响应并发；覆盖请求字段低 6 位非零
    observation: 沿前采样 io_tag_evict_ready/io_data_evict_ready 并在 valid&&ready 上升沿记录接受；在 io_pipe_req 握手沿采样 local_evict/tag/way_en/clean_only/cmd/param/need_data/addr/vaddr/id；通过条目后续是否重发/重放间接观察 done_resp 效果（无独立 done_resp 导出端口，OP-19）
    comparison: 独立 evict 模型比对固定字段（local_evict=1、tag=isTag、probe_param=2、need_data=1、cmd=5'h10）、addr/vaddr 低 6 位清零、完成回收及 req.probe 对应的 done_resp 注入；核对 tag 优先于 data、probe_resp 优先于 done_resp、强制 replay=1 与 probe_id 不串 id
    completion: tag/data 每笔请求与一次完成回收一一对应，无串 id/重复/丢失且所有已接受 evict 请求结清；功能点文档未定义该族与优先级/合法域合同保持 OPEN-005，当前 inferred
  - id: CP-ARB-HOLD
    requirement: PQ-REQ-008
    stimulus: 多个 probe/evict 条目同时就绪并随机制造 io_pipe_req_ready 背压与解除；穿插 LRSC/update_resv_set 阻塞（含缓冲满与空缓冲）；覆盖当前请求成交同拍到达新仲裁结果及复位后 lastGrant 未复位起点
    observation: 每个真实 io_pipe_req_valid && io_pipe_req_ready 上升沿记录来源 id 与完整字段序列；背压沿与阻塞沿记录 valid 与字段稳定性；同拍成交/新选入切换由相邻握手沿 id/字段变化观察（不直接观察内部 selected_req_valid 或 lastGrant）
    comparison: 独立 RR 仲裁与 buffered 状态模型预测可成交序列；复位后首个授权因 lastGrant 无复位不假设从 0 开始，先用实测首个授权建立后续轮转预期，再核对 RR 轮转、holding、无丢失重复与字段稳定
    completion: 并发多请求、背压解除、LRSC/update_resv_set 阻塞、同拍切换与复位后起点覆盖，所有已接受且未取消请求恰好成交一次；公平性/最大等待合同保持 OPEN-005
  - id: CP-PERF
    requirement: PQ-REQ-009
    stimulus: 逐步占用/释放 0..8 个 probe 条目并制造/抑制 io_pipe_req fire，在阈值 0..1、count=2、3..4、5..6、7..8 各停留多拍；穿插 tag/data evict 占用以确认不计入 probe 计数
    observation: 在 clock 上升沿前采样 io_perf_0..4_value；由公开接受/响应/握手历史独立计算 probe 占用数与 fire 事件，并按 2 拍（perf_0）与 3 拍（perf_1..4）寄存延迟对齐；不读取内部 perfValidCount/寄存器
    comparison: 独立 probe-only 非 invalid 计数/阈值模型（0..1→perf_1、3..4→perf_2、5..6→perf_3、7..8→perf_4、count=2 不命中任何分类）预测各拍 perf 值，逐项比较并核对延迟边界与 6-bit 零扩展
    completion: 每个阈值区间与 count=2、probe/evict fire、延迟边界均覆盖并比较；perf 寄存器无复位，复位后初值不假设为 0，需以已观测基线对齐；统计范围/延迟合同保持 OPEN-004
  - id: CP-RESET
    requirement: PQ-REQ-010
    stimulus: 在存在与不存在在途 probe/evict 条目、已有已选请求及缓冲阻塞时施加异步高有效复位，复位期间与释放后提交新请求
    observation: 复位沿与释放后按上升沿前值采样 io_mem_probe_ready、io_tag_evict_ready/io_data_evict_ready、io_pipe_req_valid；新请求结果通过后续合法握手观察；不采样 valid=0 时的 io_pipe_req_bits_* 载荷（OP-18）
    comparison: 核对 state/replaying/selected_req_valid 复位清 0 的候选行为（inferred）；不假设 req_*/selected_req_bits_*/io_pipe_req_valid_REG/resvsetProbeBlock/perfValidCount/perf 寄存器/RR lastGrant 为 0；在途请求取消与复位后首拍合同按 OPEN-003/005 保持未决
    completion: 有/无在途条目与已选请求、复位期间/释放后新请求的候选观察均记录；在 OPEN-003 关闭前保持未决，不计为已检查通过
  - id: CP-LEGAL
    requirement: PQ-REQ-011
    stimulus: 静态核对生成 RTL 无对应断言；动态仅提交合法 ProbeBlock 且无同块在途重复的输入并核对其正常受理与请求行为
    observation: 对照 Probe.scala#L309-315 断言文本与 ProbeQueue.sv 端口/结构（无 source/opcode 端口、无拒绝输出、无同块冲突输出）；动态仅使用合法域输入
    comparison: 独立确认断言裁剪与端口差异并登记为 OPEN-001/OP-01/OP-15；不将非法探针作为功能反例、不读取非法域结果作为覆盖信用、不把合法输入通过当作非法域已证明
    completion: 静态差异登记完成且动态只覆盖合法域；若 owner 要求本层报错或保留断言则另立缺口与实验，当前保持 open 不计通过
```
