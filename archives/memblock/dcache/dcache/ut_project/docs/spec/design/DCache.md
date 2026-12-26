
# DCache 设计规格

## 范围与输入盘点

本文件是 DCache 的设计范围、DUT 功能与端口理解记录，供后续行为分组、检查点与验证场景设计使用。本次 DUT 为 `DCache` 顶层，源码位于工作区 `DCache/DCache.sv`（`module DCache`），由 CIRCT `firtool-1.162.0-param` 生成。RTL 闭包为 `DCache/filelist.f` 列出的 61 个 `.sv` 文件加上同目录的 `DCache/DCacheWrapper.scala`；`ut_project/results/input_inventory.json` 登记 62 个文件（61 个 `.sv` 与 1 个 `.scala`），与 `filelist.f` 逐项核对无缺失、无多余，SHA-256 由盘点工具记录。工作区不存在 `inputs/` 或 `DCache_RTL/` 目录，`document_mode=derive`，`documents={}`。

工程入口由 `ut_project/workspace.json` 登记：testbench 为 `dcache`，environment 为 `env/__init__.py`（尚未创建），tests 为 `tests`（当前为空），设计规格为 `docs/spec/design/DCache.md`，验证规格为 `docs/spec/verification/DCache.md`。`UTProject(action=inspect)` 与 `UTProject(action=scaffold)` 已完成；输入盘点文件按工具结果保留，不手工覆盖。当前没有环境实现、测试用例或运行结果，本阶段不声称任何行为已验证。

工作区 `DCache/` 下另有 7 份历史派生文档（`design__README.md`、`design__hierarchy.md`、`design__functional-points-dcache.md`、`design__l2-transport-contract.md`、`verification__README.md`、`verification__dcache-top-20261025.md`、`verification__coverage-20261025.md`）。它们引用 `public-893e1580b`、`public-a0c2a26cb`、`public-e716c7658`、`public-9b0eeb0a5` 等旧基线与 `firtool-1.149.0`，并自述未取得设计 owner 逐条确认。当前 RTL 生成器版本与模块结构与这些文档不一致（例如 `DCache.sv` 顶层实例列表中已无 `CtrlUnit`；`WritebackQueue` 有 18 个 `WritebackEntry` 实例，其中 `entries_15..17` 使用 `WritebackEntry_15`；ECC 检测/纠错模块实例位于 `BankedDataArray`、`LoadPipe`、`MainPipe`）。因此这些文档只能作为候选来源，不能作为 `confirmed` 独立依据，历史 PASS 数与覆盖率数字不能外推到本次 RTL。

本次 `document_mode=derive` 且没有启动时提供的独立输入文件，因此本文不存在可用的 `confirmed` 来源；结构化合同中的 `basis` 只使用 `inferred`（从当前 RTL/候选资料推断）或 `open`（关键规则未确定）。任何条目的独立依据都需要由设计/接口 owner 提供本次版本的文档后重新确认。

## 版本、参数与时钟/复位

### 参数与版本（从当前 RTL 核对，仍待独立确认）

`DCache.sv` 没有模块参数声明，生成 RTL 固定了配置。当前 RTL 可核对到的结构参数如下，均属于从实现推断的 `inferred` 信息：

| 项 | 观察值 | 证据 |
|---|---|---|
| 容量几何 | 256 set × 4 way，64B cache line | `DCache/array_256x86.sv`、`DCache/array_256x88.sv`、`DCache/BankedDataArray.sv` 的 `way_en[3:0]`；`DCache/DCacheWrapper.scala` 中 `DCacheSets=nSets`、`DCacheWays=nWays` |
| 数据阵列 | 32 bank × 16-bit SRAM 行宽，`wmask[31:0]`、`data_0..31` | `DCache/BankedDataArray.sv:46-610` 端口与 32 个 `DataSRAMBank*` 实例 |
| 标签阵列 | 4 份 `TagArray`（4 读端口），`TagSRAMBank` 内接 `sram_array_1p256x86` | `DCache/DuplicatedTagArray.sv:46-101` 的 `array_0..3`；`DCache/filelist.f` |
| L2 通道 | 2 条 TileLink 通道（`auto_client_nodes_out_0/1_*`） | `DCache/DCache.sv:49-126` 端口与通道实例 |
| LSU load 流水 | 3 条（`io_lsu_load_0/1/2_*`、`ldu_0..2`） | `DCache/DCache.sv:164-241` 端口与 `LoadPipe ldu_0/1/2` 实例（23236/23384/23532） |
| MSHR / Probe / Release / MissTrack | 16 个 `MissEntry`；8 个 `ProbeEntry`；18 个 `WritebackEntry`；`MissTrack` 实例存在；另有 4 个 MissQueue parallel pipe regs | `DCache/MissQueue.sv` `entries_0..15`（io_id 4'h0..4'hF，8856..12797）；`DCache/ProbeQueue.sv` `entries_0..7`；`DCache/WritebackQueue.sv` `entries_0..17`（io_id 0x11..0x22，1069..1712）；`DCache/DCache.sv` `misstrack`（25726） |
| 数据宽度 | store data 512 bit（64B）、store mask 64 bit；TileLink D/B data 256 bit（32B beat，每行 2 beat）；load resp 128 bit（16B 窗口）；atomic data 128 bit | `DCache/DCache.sv:250-251,263-265,64,103,83,122` |
| ECC | 数据 ECC 检测在 `BankedDataArray`；标签 ECC 检测在 `LoadPipe`、`MainPipe`；`DCacheEccCorrect` 在 `MainPipe` | `DCache/BankedDataArray.sv`、`LoadPipe.sv`、`MainPipe.sv` 实例；具体 SECDED 模式与错误注入合同待确认 |
| 预取 | `io_prefetch_req`（paddr/vaddr/pf_source_value）与 `PrefetcherMonitor`、`CounterFilter` 实例 | `DCache/DCache.sv:555-559` 端口与实例（23171/23211） |
| 侧带/性能 | 42 个 6-bit `io_perf_0..41_value`；3 组 `auto_spec_fabric_source_out_candidate_0..2` 与 `resolve_0..2`；2 组 `io_l2_hint_0/1`；40 组 `sigFromSrams_bore_0..39`；2 组 `boreChildrenBd_bore*` | `DCache/DCache.sv:127-162,540-543,560-903` |
| 复位 | 异步高有效 `always @(posedge clock or posedge reset)`；顶层与子模块均接 `reset` | `DCache/DCache.sv:13998` 与子模块实例；`DCache/LoadPipe.sv:391`、`DCache/ProbeEntry.sv:84`、`DCache/WritebackEntry.sv:96`、`DCache/CMOUnit.sv:94`、`DCache/L1CohMetaArray.sv:1167` |

版本风险：工作区不是 git 仓库，RTL 文件头只给出 `firtool-1.162.0-param`，没有 XiangShan commit/配置字符串。历史文档记录的 `893e1580b` 等基线不能当作本次版本。需要负责人提供本次 RTL 的源码基线、配置名和独立微架构规格后，才能把版本与参数从 `inferred` 提升为 `confirmed`。

### 时钟与复位（从当前 RTL 核对，仍待独立确认）

| 项 | 当前 RTL 事实 | 证据 | 依据状态 |
|---|---|---|---|
| 时钟 | 单时钟域，仅一个 `clock` 输入；所有子模块实例接同一 `clock`。`sigFromSrams_bore_*` 的 `ram_aux_clk`/`cgen` 等是 SRAM 侧带引脚，不是 DUT 功能时钟输入。 | `DCache/DCache.sv:47`；子模块实例 `.clock(clock)` | inferred |
| 复位 | 单 `reset` 输入，异步高有效；顶层控制/状态寄存器与子模块控制状态均用 `always @(posedge clock or posedge reset)`。 | `DCache/DCache.sv:13998`；`LoadPipe.sv:391`；`ProbeEntry.sv:84`；`WritebackEntry.sv:96`；`CMOUnit.sv:94`；`L1CohMetaArray.sv:1167` | inferred |
| 复位清零 | 顶层 `state_vec_0..255`（每 set 替换状态）、控制/valid 状态；`LoadPipe` 的 `s1_valid/s2_valid/s2_valid_dup`；`ProbeEntry` 的 `state/replaying`；`WritebackEntry` 的 `state/remain/s_data_override/r_counter`；`CMOUnit` 的 `state/no_pending`（no_pending 复位为 1）；`L1CohMetaArray` 全部 256×4×2-bit `coh_state` 复位为 0。 | `DCache.sv:13998-14269`；`LoadPipe.sv:391-401`；`ProbeEntry.sv:84-97`；`WritebackEntry.sv:96-119`；`CMOUnit.sv:94-121`；`L1CohMetaArray.sv:1167` 起 | inferred |
| 复位不清零 | tag/data SRAM 阵列（`array_256x86.sv:73`、`array_256x88.sv:73`、`TagArray.sv`、`BankedDataArray.sv` 的存储体无 reset，仅 posedge clock 写）以及多数数据通路 payload 寄存器（如 `ProbeEntry.req_addr` 只写不复位，`WritebackEntry.data/paddr/req_*` 只写不复位）。 | `array_256x86.sv:73`；`array_256x88.sv:73`；`ProbeEntry.sv:98-104`；`WritebackEntry.sv:120-133` | inferred |
| 仿真初始化 | `initial` 块仅在 `ifdef ENABLE_INITIAL_REG_` 与 `RANDOMIZE_REG_INIT` 下随机初始化寄存器；这不是功能复位合同，不能作为复位后状态依据。 | `DCache.sv:21526-22321`；`LoadPipe.sv:618-700` 等 | inferred |
| 复位清扫 | 当前 RTL 未找到历史派生文档 DC-FP-001 所述的 256 拍逐 set 清零计数器或清扫状态机，也未找到“复位释放后必须等待 300 拍”的 RTL 依据。`coh_state` 复位为 0 候选使全部行无效，但编码含义待独立确认。 | 全文件检索 `reset/init/256/sweep` 仅见上述复位寄存器与 initial 块 | open |
| 复位后准入 | 复位释放后第一笔请求的合法拍位与是否需要额外等待窗口未在 RTL 中体现为显式协议；不得把历史 300 拍等待写成合同。 | `DCache.sv` 端口与 LoadPipe s0 逻辑 | open |

## 端口方向与位宽清单（当前 RTL）

以下按接口组列出 `DCache.sv:46-904` 的导出端口，只记录当前物理面，不把端口形状当作需求。方向均相对 DUT：`in` 为 DUT 输入，`out` 为 DUT 输出。

| 接口组 | 方向与位宽（当前 RTL 导出） | 握手/时序形态 | 备注 |
|---|---|---|---|
| 时钟/复位 | `clock` in 1b；`reset` in 1b | 单时钟；复位异步高有效 | 见时钟/复位表 |
| L2 通道 0/1（`auto_client_nodes_out_0/1_*`） | A：`a_ready` in；`a_valid` out，`opcode[3:0]`、`param[2:0]`、`size[2:0]`、`source[5:0]`、`address[47:0]`、`user_alias[1:0]`、`user_vaddr[43:0]`、`user_reqSource[4:0]`、`user_needHint` out。B：`b_ready` out；`b_valid` in，`param[1:0]`、`address[47:0]`、`data[255:0]` in。C：`c_ready` in；`c_valid` out，`opcode[2:0]`、`param[2:0]`、`size[2:0]`、`source[5:0]`、`address[47:0]`、`data[255:0]`、`corrupt` out。D：`d_ready` out；`d_valid` in，`opcode[3:0]`、`param[1:0]`、`size[2:0]`、`source[5:0]`、`sink[9:0]`、`denied`、`echo_isKeyword`、`data[255:0]`、`corrupt` in。E：`e_ready` in；`e_valid` out，`sink[9:0]` out | valid/ready 握手 | DCache 为 TileLink client；通道选择见正文（候选 paddr[6]） |
| Spec fabric | candidate 0..2：`ready` in；`valid`、`vaddr[49:0]`、`paddr[47:0]`、`grow[1:0]`、`id[3:0]`、`alias[49:0]`、`prefetch`、`channel[1:0]` out。resolve 0..2：`valid`、`id[3:0]`、`commit` out（无 ready） | candidate valid/ready；resolve 仅单向 valid | 合同 open（DC-R-019） |
| LSU load 0..2 | `req_ready` out；`req_valid`、`cmd[4:0]`、`vaddr[49:0]`、`vaddr_dup[49:0]`、`mask[15:0]`、`instrtype[3:0]`、`lqIdx_flag`、`lqIdx_value[6:0]` in；`resp_bits_data[127:0]`、`resp_bits_miss`、`resp_bits_mshr_id[3:0]`、`resp_bits_meta_prefetch[2:0]`、`resp_bits_handled`、`resp_bits_error_delayed`、`resp_bits_ecc_replay_delayed`、`resp_bits_tl_error_delayed_tl_denied`、`resp_bits_tl_error_delayed_tl_corrupt` out；`s1_kill`、`s2_kill`、`is128Req`、`s1_paddr_dup_lsu[47:0]`、`s1_paddr_dup_dcache[47:0]` in；`s2_bank_conflict`、`s2_rr_bank_conflict`、`s2_mq_nack` out | 请求 req_valid/req_ready 握手；响应无 resp_valid/ready（固定流水拍候选 s2 数据/s3 delayed） | 3 lane 独立端口；见 DC-R-002/003/004/016 |
| LSU loadWakeup 0/1 | `valid` out；`bits_mshrId[3:0]` out | 仅 valid，无 ready | 合同 open（DC-R-017） |
| LSU store | `req_ready` out；`req_valid`、`vaddr[49:0]`、`addr[47:0]`、`data[511:0]`、`mask[63:0]`、`id[5:0]` in；`main_pipe_hit_resp_valid`、`main_pipe_hit_resp_bits_id[5:0]` out；`replay_resp_valid`、`replay_resp_bits_id[5:0]` out | 请求握手；hit/replay 响应仅 valid 无 ready | DC-R-009 |
| LSU atomics | `req_ready` out；`req_valid`、`cmd[4:0]`、`vaddr[49:0]`、`addr[47:0]`、`word_idx[2:0]`、`amo_data[127:0]`、`amo_mask[15:0]`、`amo_cmp[127:0]` in；`resp_valid`、`resp_bits_data[127:0]`、`resp_bits_miss`、`resp_bits_replay`、`resp_bits_error`、`resp_bits_tl_error_tl_denied`、`resp_bits_tl_error_tl_corrupt`、`resp_bits_id[5:0]`、`block_lr` out | 请求握手；响应仅 valid 无 ready | DC-R-012 |
| LSU release | `valid` out；`bits_paddr[47:0]` out | 仅 valid 无 ready | 候选：MainPipe 发往 WritebackQueue 的 wb 请求时寄存输出（DCache.sv:21434-21440）；与 LR/SC 预留相关，合同 open |
| LSU forward_D_{0..2}_{0,1} | `s0Req_valid`、`s0Req_bits_mshrId[3:0]`、`s1Req_paddr[47:0]` in；`s2Resp_valid`、`s2Resp_bits_forwardData_0..15[7:0]`、`s2Resp_bits_denied`、`s2Resp_bits_corrupt` out | 无 ready；无 forwardMask | 合同 open（DC-R-018） |
| LSU forward_mshr_{0..2} | 同 forward_D，另 `s2Resp_bits_forwardMask_0..15` out（各 1b） | 无 ready | 合同 open（DC-R-018） |
| LSU forward_mshrStData_{0..2} | `s0Req_valid`、`s1Req_paddr[47:0]` in | 无响应 | 合同 open（DC-R-018） |
| Error | `valid` out；`bits_errorPaddr[47:0]`、`bits_severity[1:0]`、`bits_errorSource` out | 仅 valid 无 ready | DC-R-014；编码 open |
| CMO | `cmoOpReq_ready` out；`cmoOpReq_valid`、`cmoOpReq_bits_opcode[2:0]`、`cmoOpReq_bits_address[63:0]` in；`cmoOpResp_ready` in；`cmoOpResp_valid`、`cmoOpResp_bits_denied`、`cmoOpResp_bits_corrupt` out | 请求/响应均有 valid/ready | DC-R-013；opcode 映射冲突见正文 |
| Prefetch | `prefetch_req_ready` out；`prefetch_req_valid`、`prefetch_req_bits_paddr[47:0]`、`prefetch_req_bits_vaddr[49:0]`、`prefetch_req_bits_pf_source_value[2:0]` in | valid/ready | DC-R-008；编码 open |
| L2 hint/control | `io_l2_pf_store_only` in；`io_l2_hint_0/1_valid` in，`bits_sourceId[3:0]` in；`io_pf_ctrl_0/1_enable`、`io_pf_ctrl_0/1_confidence` out | 无握手（level） | DC-R-021；合同 open |
| Status/control | `io_mshr_store_empty`、`io_l1Miss` out；`io_wfi_wfiReq` in；`io_wfi_wfiSafe` out；`io_sms_agt_evict_req_valid`、`bits_vaddr[49:0]` out | 无握手（level/valid） | DC-R-020/022；合同 open |
| Perf | `io_perf_0..41_value[5:0]` out（42 组） | 连续输出 | DC-R-023；语义映射 open |
| boreChildrenBd | `bore`：`array[4:0]`、`all`、`req`、`writeen`、`be[87:0]`、`addr[8:0]`、`indata[87:0]`、`readen`、`addr_rd[8:0]` in；`ack`、`outdata[87:0]` out。`bore_1`：`array[5:0]`、`all`、`req`、`writeen`、`be[1:0]`、`addr[8:0]`、`indata[85:0]`、`readen`、`addr_rd[8:0]` in；`ack`、`outdata[85:0]` out | req/ack 形态，但语义未提供 | DC-R-023；合同 open；必须给合法空闲值 |
| SRAM bore sideband | 40 组 `sigFromSrams_bore_0..39_*`：`ram_hold`、`ram_bypass`、`ram_bp_clken`、`ram_aux_clk`、`ram_aux_ckbp`、`ram_mcp_hold`、`cgen`，均为 in（各 1b） | 静态/时钟侧带输入 | DC-R-023；合同 open；必须给合法空闲值 |


## 生产者/消费者与责任边界

| 接口/行为域 | 方向与生产者/消费者 | 本层 DCache 责任 | 本层之外或未确认 |
|---|---|---|---|
| LSU load 0/1/2 | 生产者 LSU/core，消费者 DCache（请求）；DCache 向 LSU 返回响应 | 在 `req_valid && req_ready` 接受合法 load；按候选 s0/s1/s2/s3 流水返回 `resp_bits_data/miss/mshr_id/meta_prefetch/handled/error_delayed/ecc_replay_delayed/tl_error_*`；3 lane 独立与同拍冲突处理；按掩码窗口给出数据；s1_kill/s2_kill 取消边界与 is128Req 处理 | LSU 的指令合法性、物理地址翻译、kill 生成时序、响应采样拍与 `vaddr_dup`/`s1_paddr_dup_*` 的一致性由上层承接；未确认的 kill/取消与响应有效语义保持 open |
| LSU loadWakeup 0/1 | DCache 输出给 LSU；DCache 在 L2 D 通道收到 Grant/GrantData 时置位 | 候选在对应通道 D 通道 opcode 4/5 有效时输出 valid 与 `mshrId=D.source[3:0]`（`DCache.sv:2135-2138,25893-25898`） | 触发条件、与 LSU 等待队列的对应关系与消费语义待确认，保持 open |
| LSU store | 生产者 LSU/core，消费者 DCache | 接受 store；命中时按 64-bit 字节掩码写入数据阵列并更新标签；返回 `main_pipe_hit_resp` 或 `replay_resp`（带 id）；miss 时走 refill/合并；`full_overwrite = &mask`（`MainPipe.sv:9033-9034`） | 上游 Sbuffer 转发与 store buffer 提交语义不属于本层；store 错误如何交付 LSU/BEU 未确认 |
| LSU atomics | 生产者 LSU/core，消费者 DCache | 接受 `io_lsu_atomics_req`；命中/refill 后完成读-改-写并返回旧值、miss/replay/error/id 与 `block_lr`；候选 SC 结果 `resp_data[0]=s3_sc_fail`、`resp_id={5'h0,lrsc_valid}`（`MainPipe.sv:9060-9073`） | LR/SC 完整协议与原子命令编码合法性待确认；不把未确认命令当合法激励 |
| LSU release | DCache 输出给 LSU | 输出 `io_lsu_release_valid/paddr`；候选在 MainPipe 发往 WritebackQueue 的 wb 请求时寄存输出（`DCache.sv:21434-21440`），并与 LR/SC locked block 比较 | 与 LR/SC 预留/LSU 消费的确切语义待确认（历史文档称为 ld-ld violation 提示，与当前 RTL 证据不完全一致，保留两侧） |
| LSU forward（forward_D / forward_mshr / forward_mshrStData） | 生产者 LSU/Sbuffer，消费者 DCache（s0Req/s1Req）；DCache 向 LSU 返回 s2Resp | 候选 `forward_D` 响应由 D 通道 GrantData beat、mshrId source 匹配、echo_isKeyword 与 `forwardS1PAddrMatch` 生成（`DCache.sv:21231-21236`）；`forward_mshr` 另带 forwardMask；`forward_mshrStData` 只有请求输入 | 完整转发合同、掩码语义、forward_D 无 mask 的原因与各请求触发条件未提供，保持 open |
| CMO | 生产者上层（CSR/CMO 发起方），消费者 DCache；响应回上层 | 接受 `io_cmoOpReq`（opcode/address），映射到 TileLink A 通道 clean/flush/inval 语义，并通过 `io_cmoOpResp` 返回 denied/corrupt；CMOUnit 状态 0 idle→1 A→2 D→3 resp→0；`channel_sel=(state==1)&address[6]` | CMO 的软件语义、地址范围检查与上层串行化策略不属于本层；opcode 映射与 address 高位合法性待确认 |
| 硬件预取 | 生产者外部预取请求 `io_prefetch_req`；DCache 输出 `io_pf_ctrl_0/1_*` 给预取控制；`io_l2_hint_0/1` 来自 L2 | 接受预取请求、走 miss/refill 路径并在 `L1PrefetchSourceArray` 记录 `pf_source`；demand load 命中时按合同清除预取标记并回显 `meta_prefetch`；`CounterFilter` 抑制重复清除 | 预取算法/stride/stream 决策、L2 hint 的生成与 `pf_ctrl` 的消费策略由上层承接；编码与过滤窗口待确认 |
| TileLink L2 通道 0/1 | DCache 是 TileLink client：输出 A/C/E，输入 B/D；L2 manager 为环境侧消费者/生产者 | 发起合法 Acquire（opcode 6/7）/Release（6/7）/ProbeAck（4/5）；在 D 通道接收 Grant/GrantData/Ack；在 B 通道接收 Probe；保持 source、地址、opcode/param/size、数据 beat 与完成语义；候选通道选择 paddr[6] | L2 manager 的存储阵列、目录、QoS 与响应延迟由验证环境按协议提供；协议监视器/响应器不是 DUT 功能，不能把环境自检算作硬件通过 |
| 错误上报 | DCache 输出 `io_error_*` 给 BEU/上层 | 将 refill denied/corrupt、ECC 等错误按合同上报；给出 errorPaddr/severity/errorSource | BEU/上层错误消费与恢复策略不属于本层；错误地址与 severity/source 编码待独立确认 |
| Speculative fabric | DCache 输出 candidate 0..2 与 resolve 0..2；输入 candidate ready 与 spec_query grant 0..2 | 产生 candidate/resolve 并遵守 candidate ready 握手与 commit 语义；resolve 无 ready | spec fabric 消费者的匹配/回滚合同未提供，保持 open；未确认前不作为功能通过依据 |
| 侧带/状态/DFT | `io_mshr_store_empty`、`io_l1Miss`、`io_wfi_wfiReq/Safe`、`io_sms_agt_evict_req_*`、`io_l2_hint_*`、`io_l2_pf_store_only`、`io_pf_ctrl_*`、`boreChildrenBd_bore*`、`sigFromSrams_bore_*`、`io_perf_*` | 公开端口上按实际合同驱动/观察；DFT/SRAM bore 引脚必须给出合法静态/空闲值；候选 wfiSafe = CMOUnit no_pending&wfiReq 与所有 MissEntry wfiSafe 合取（`MissQueue.sv:14641-14647`） | 这些端口的完整合同未提供；性能计数与 DFT/MBIST 语义不默认作为功能必验项，但不能被静默忽略或随意接常量 |

明确不纳入本次 DUT 范围的对象：`DCacheWrapper`（其边界映射、Uncache 仲裁、flush/drain、perf 两级延迟属于 wrapper/上层）、Uncache、WPU、CSR/中断、完整 MemBlock、核心流水线、L2 manager/内存模型本身。若后续需要验证这些对象，应作为独立 DUT 或独立任务确认，不在本次 DCache UT 中暗中扩展。

## 握手与观察形态（不虚构义务）

- 明确存在的握手（valid/ready 对）：LSU load 0..2 请求、LSU store 请求、LSU atomics 请求、`io_prefetch_req`、`io_cmoOpReq`、`io_cmoOpResp`、TileLink A/B/C/D/E 各通道、spec fabric candidate 0..2、`boreChildrenBd_bore`/`bore_1` 的 req/ack。
- 不存在 ready/valid 对的输出（只有 valid 或电平/计数）：load 响应字段、loadWakeup 0/1、store `main_pipe_hit_resp`/`replay_resp`、atomics 响应、`io_lsu_release`、forward s2Resp、`io_error`、spec fabric resolve 0..2、`io_sms_agt_evict_req`、`io_l1Miss`、`io_mshr_store_empty`、`io_wfi_wfiSafe`、`io_pf_ctrl_*`、`io_perf_*`、`io_cmoOpResp` 的 ready 是输入（响应 valid 输出无额外 ready）。不得在规格或环境中为这些输出虚构 `resp_valid`/`resp_ready` 握手。
- Load 流水候选时序（`inferred`）：`io_lsu_req_ready = io_tag_read_ready`（`LoadPipe.sv:733`），接受条件 `s0_valid = io_tag_read_ready & io_lsu_req_valid`（204）；`s1_valid <= s0_valid`（398）；`s2_valid <= s1_valid & ~io_lsu_s1_kill`（399）；`s2_request_cancel = io_lsu_s2_kill | s2_tag_error | s2_btot_occupy_fail`（333-334）；`resp_bits_data` 直接来自 s2 的 banked data resp（734-742）；`error_delayed/ecc_replay_delayed/tl_error_delayed_*` 来自 s3（749-757）。s0/s1/s2/s3 是 RTL 寄存器命名，不是独立时序合同。
- 预取/清除候选时序：`s2_is_prefetch = (s2_req_instrtype == 4'h3)`（`LoadPipe.sv:344`）；`io_lsu_resp_bits_meta_prefetch = s2_hit_prefetch`（745）；prefetch flag 写与 counter filter 查询在 s3（824-842）；历史派生文档称清除值为 CLEAR=1、当次命中仍看到旧值、受 CounterFilter 过滤，均为候选。
- Store/atomic 候选时序：`io_store_replay_resp_valid = s3_store_replay_from_s2 | s3_store_replay_from_ecc`（`MainPipe.sv:9048`）；`io_store_hit_resp_valid = s3_normal_fire & s3_store_can_go | mshr_handled_store_miss_s3`（9051）；`io_miss_req_bits_full_overwrite = _io_store_block_req_valid_T & (&s2_req_store_mask)`（9033-9034）；atomic resp 见 9055-9073。
- TileLink 候选时序：Acquire 由 `io_channel_sel = req_valid & req_addr[6]` 选通道（`MissEntry.sv:1344`）；A 通道 opcode = `{3'h3, full_overwrite}`（1322），即 6/7；size 恒为 6（`MissQueue.sv:13484-13490`）；C 通道多拍：`remain_set = alloc ? {hasData,1'h1} : 2'h0`（`WritebackEntry.sv:89`），有数据 2 beat、无数据 1 beat；Release（voluntary=1）在 C 完成后进 state 2 等 D 通道 grant/ack（106-109），ProbeAck（voluntary=0）在 C 完成后直接回 idle（108-109）；Release/ProbeAck source 为 0x11..0x22（`WritebackQueue.sv:1069-1712`），Acquire source 为 miss entry id 0..15（`MissEntry.sv:1324`）或 CMO 0x11（`MissQueue.sv:13492`）。
- CMO 候选时序：CMOUnit state 0 idle（`io_req_ready = state==0`，79）→ 1 发 A（`chanA_valid = (state==1) & ~wfiReq`，80-81）→ 2 等 D（82）→ 3 回 `resp_to_lsq_valid = &state`（84）→ 0；`req_channel = address[6]`（119）；`io_channel_sel = (state==1) & req_channel`（174）；`io_wfi_wfiSafe = no_pending & wfiReq` 寄存一拍（120）。
- 复位候选：顶层与子模块控制状态异步高有效复位；`L1CohMetaArray` 的 256×4×2-bit `coh_state` 复位为 0（`L1CohMetaArray.sv:1167` 起）；tag/data SRAM 与 payload 寄存器不复位；未发现 256 拍清扫计数器。

## 合法输入域（候选，待独立确认）

以下条件由当前端口、协议常识和历史派生文档推导，均保持 `inferred` 或 `open`；未确认前不得把更宽的激励当作正常功能反例：

- 复位：`reset` 为异步高有效，输入 `clock` 为单时钟域；`coh_state` 复位为 0 候选使全部行无效；复位释放后功能请求的准入拍位与是否需要等待窗口未确认。历史派生文档声称 256 拍逐 set 清扫并等待 300 拍，当前 RTL 未见对应计数器，不得照抄为合同。
- Load：`io_lsu_load_N_req_valid/ready` 在上升沿握手；`cmd[4:0]`、`vaddr[49:0]`、`vaddr_dup[49:0]`、`mask[15:0]`、`instrtype[3:0]`、`lqIdx_flag`、`lqIdx_value[6:0]`、`is128Req`、`s1_kill`/`s2_kill`、`s1_paddr_dup_lsu/dcache[47:0]` 来自 LSU。RTL 候选：`instrtype==4'h3` 为 prefetch（`LoadPipe.sv:344`）；`cmd==5'h0` 与 `instrtype==4'h0` 用于 mtrack（763-765）；`is128Req` 将 vaddr 低 4 位清零并扩展 bank mask（205-206,505-514）；`s1_kill` 清 s2_valid、`s2_kill` 取消 miss 请求。合法地址对齐、掩码形态、`is128Req` 与掩码关系、kill 允许拍位、重复地址字段关系未提供独立合同，保持 open。
- Store：`io_lsu_store_req_valid/ready` 握手；`vaddr[49:0]`、`addr[47:0]`、`data[511:0]`、`mask[63:0]`、`id[5:0]`。RTL 候选 `full_overwrite` 由 `&mask` 判定（`MainPipe.sv:9033-9034`）。合法 mask（是否要求连续/整行覆盖）、同 id 在途与重放约束待确认。
- Atomics：`cmd[4:0]`、`vaddr[49:0]`、`addr[47:0]`、`word_idx[2:0]`、`amo_data[127:0]`、`amo_cmp[127:0]`、`amo_mask[15:0]`。RTL 候选 SC 结果经 `resp_data[0]=s3_sc_fail`、`resp_id={5'h0,lrsc_valid}`（`MainPipe.sv:9060-9073`）。合法命令集合、对齐、mask、CAS 与 LR/SC 语义待确认。
- CMO：`opcode[2:0]`、`address[63:0]`；RTL 映射候选为 opcode 2→4'hE，opcode 0/1→4'h6/4'h7（`CMOUnit.sv:166-167`）；历史派生文档 DC-FP-013 称 clean/flush/inval 0/1/2 映射为 A 通道 12/13/14（0xC/0xD/0xE）。两侧证据冲突，合法 opcode 域与映射待 owner 确认；A 地址为 `address[47:0]`（`CMOUnit.sv:168`），输入高 16 位语义与块对齐约束待确认。
- Prefetch：`paddr[47:0]`、`vaddr[49:0]`、`pf_source_value[2:0]`；历史派生文档列出 0=NULL、1=CLEAR、2=STRIDE、3=STREAM、4=STORE、5=BERTI 并称 `isFromL1Prefetch(v)=v>1`、`isDemand(v)=v<=1`；6/7 编码合法性、清除值、请求撤销与背压约束待确认。`io_l2_pf_store_only` 的过滤语义待确认。
- TileLink：A/C/E 输出必须满足 valid/ready 稳定性与多拍保持；D/B 输入由验证环境按协议提供 Grant/GrantData/Ack/Probe；历史派生文档要求 C 多拍头稳定、beat 只在 valid&&ready 接受沿计数、GrantData denied 同时置 corrupt、AcquirePerm 允许 Grant 或 GrantData、source 回显一致。上述要求来自派生文档与协议常识，缺少启动时独立输入文件，保持 inferred，需独立协议检查器与负责人确认。
- Speculative fabric 与侧带：candidate ready 输入、resolve 输出（无 ready）、spec_query 0..2 与 grant、l2 hint、wfi、sms 驱逐、perf 与 DFT/SRAM bore 引脚的合法值/时序未定义，保持 open。测试平台必须为 bore/DFT 引脚提供合法空闲 tie-off，但不得把未确认的 tie-off 当成功能合同。
- 明确出域/非法输入：未知 opcode/编码、跨行或非对齐请求（若合同不允许）、违反 valid/ready 稳定性的输入、X/Z 传播、未请求的 L2 响应、source 不匹配、非法 CMO/prefetch 编码、复位期间事务、违反 DUT 允许的并发上限、未知/未确认的 forward/spec fabric 字段组合。此类输入只能作为明确标注的负对照或保持 out-of-domain，不能伪装成正常功能场景。

## 观察精度清单（三向核对：规格语义 / 源码读写者 / 导出端口）

以下按 observation-precision 方法对当前 RTL 的内部语义、源码读写者与导出端口做三向核对；关闭条件未满足的条目保持未证明，不用端口形状替代需求。

| ID | 字段/行为 | 内部语义与源码读写者 | 当前导出观察端口 | 消费者需要/判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|
| OBS-01 | load 响应窗口与 mask | 内部 64B 行/32 bank（`BankedDataArray.sv`），16b 字节 mask 转 bankMask（`LoadPipe.sv:505-514`）；响应 128b 窗口 | `io_lsu_load_N_resp_bits_data[127:0]` + `req_bits_mask[15:0]` | LSU 需 mask 选中字节；未选字节保留陈旧值 → 留下（未证明） | 独立 load 窗口/掩码合同确认 stale 字节不参与比较 | LSU 接口 owner | 不能整窗比较，只能按 mask 字节比较 |
| OBS-02 | load 响应有效与拍位 | 内部 `s2_valid`/`s3_valid`（`LoadPipe.sv:391-401,566`），无导出 valid | `resp_bits_*` 无 valid/ready | LSU 依赖固定流水拍采样 → 留下（未证明） | 确认 s0/s1/s2/s3 与 delayed 字段的采样拍，确认是否有隐式 valid | LSU/DCache owner | 不能断言响应有效，只能按候选拍位观察 |
| OBS-03 | load handled/mshr_id | 内部 `io_miss_resp_handled`、`io_miss_resp_id[3:0]`（`LoadPipe.sv:744-748`） | `resp_bits_mshr_id[3:0]`、`resp_bits_handled` | 仅 miss/handled 时有意义，非 miss 时值未定义 → 留下 | 确认字段有效条件 | LSU owner | 不能把非 miss 的 mshr_id 当合同 |
| OBS-04 | store 完成与错误 | 内部 s3 hit/replay/error（`MainPipe.sv:9048-9054,3541-3593`） | store 仅 `main_pipe_hit_resp_valid/id`、`replay_resp_valid/id` | 无 error 字段；错误可能经 `io_error`/BEU → 留下 | 确认 store 错误如何交付 LSU/BEU | LSU/BEU owner | 不能从 store resp 断言 store 错误 |
| OBS-05 | atomics 与 LR/SC | 内部 `s3_sc_fail`、`lrsc_valid`（`MainPipe.sv:9060-9073`） | `resp_bits_data[127:0]`、`resp_bits_id[5:0]`、`block_lr` | 消费者需旧值/SC 结果/身份 → 留下 | 确认 AMO 命令集合、word_idx 映射、LR/SC 编码 | LSU/atomic owner | 未确认前不得把 LR/SC 当合法激励或预期 |
| OBS-06 | CMO 地址截断 | 内部 `req_address[63:0]`；A 地址 `req_address[47:0]`（`CMOUnit.sv:168`） | `cmoOpReq_bits_address[63:0]` vs L2 A `address[47:0]` | 高位语义未知 → 留下 | 确认高 16 位合法性/别名 | CMO/L2 owner | 地址 >48b 的请求合法性 open |
| OBS-07 | CMO opcode 映射冲突 | `CMOUnit.sv:166-167` 给 0/1→0x6/0x7、2→0xE；历史 DC-FP-013 称 12/13/14 | L2 A `opcode[3:0]` | 两侧证据冲突 → 冲突/留下 | owner 确认本次版本合法映射 | CMO owner | 不能把任一映射写成 confirmed 期望 |
| OBS-08 | forward_D 无 mask | `forward_mshr` 有 `forwardMask_0..15`，`forward_D` 无（`DCache.sv:277-408`） | `s2Resp_valid` + `forwardData` + denied/corrupt | 消费者是否需要 mask 未确认 → 留下 | 确认 Sbuffer forward 合同 | LSU/Sbuffer owner | 不能假设 forward_D 未选字节语义 |
| OBS-09 | io_error 编码与 errorPaddr | 内部 refill/ECC 错误；历史 DC-FP-009 称 paddr=Cat(tag,vaddr)、report_to_beu 语义 | `errorPaddr[47:0]`、`severity[1:0]`、`errorSource` | BEU 消费合同未提供 → 留下 | 确认地址/severity/source 编码与何时有效 | BEU owner | 不能仅凭字段存在判定错误上报正确 |
| OBS-10 | spec fabric | candidate 字段 50/48/2/4/50/1/2；resolve `id`/`commit`；resolve 无 ready | candidate valid/ready；resolve valid | fabric 消费者合同未提供 → 留下 | 提供 fabric 匹配/提交/回滚合同 | spec fabric owner | 不得作为功能通过依据 |
| OBS-11 | 预取编码 | `pf_source_value[2:0]` / `meta_prefetch[2:0]`；历史 0..5 | prefetch req + `meta_prefetch` | 编码与清除值未独立确认 → 留下 | 确认 0..7 合法性、CLEAR 值、CounterFilter 窗口 | prefetch owner | 不能写死 CLEAR=1 等期望 |
| OBS-12 | wfi | `CMOUnit.sv:120` `wfiSafe = no_pending & wfiReq`（寄存一拍）；`no_pending` 复位 1；MissQueue 合取所有 MissEntry wfiSafe（`MissQueue.sv:14641-14647`） | `io_wfi_wfiReq` in / `io_wfi_wfiSafe` out | 语义（drain 安全）待确认 → 留下 | 确认 wfiReq/wfiSafe 合同 | CMO/upper owner | 不能把 wfiSafe 当已证明的 drain 保证 |
| OBS-13 | perf 42×6b | 内部计数器；语义映射未导出 | `io_perf_0..41_value[5:0]` | 非功能必验，但不得静默忽略 → 出域/待确认 | owner 提供映射或确认出域 | perf owner | 不作为功能通过依据 |
| OBS-14 | bore/DFT | 40×7 SRAM sideband + 2 `boreChildrenBd` 接口 | bore 端口与 sideband 输入 | 合同未提供；测试平台须合法空闲 tie-off → 出域/待确认 | owner 提供 tie-off 合法值，确认非功能范围 | SRAM/DFT owner | 不能把任意常量当功能合同，不得静默悬空 |
| OBS-15 | l2_hint / l2_pf_store_only | `MissQueue.sv:228-231,412` 输入；`pf_ctrl` 输出来自 `PrefetcherMonitor` | `sourceId[3:0]`、1b flags、`pf_ctrl_*` | L2/预取策略合同未提供 → 留下 | 确认 hint 编码与 store_only 过滤语义 | L2/prefetch owner | 不能据此判功能正确 |
| OBS-16 | atomic word_idx/mask | `word_idx[2:0]`、`amo_mask[15:0]`、`amo_data/cmp[127:0]` | atomics req/resp | 映射与合法域未确认 → 留下 | 确认 AMO 命令与窗口映射 | atomic owner | 不能构造未确认 AMO 组合作为正常反例 |
| OBS-17 | load128 | `is128Req` 使 vaddr 低 4 位清零并扩 bankMask（`LoadPipe.sv:205-206,505-514`） | `is128Req` in，resp 128b | 128b load 合同未确认 → 留下 | 确认 is128Req 与 mask/地址对齐关系 | LSU owner | 不能假定 128b load 任意地址合法 |
| OBS-18 | 源码/断言层 | `DCacheWrapper.scala` 仅 wrapper 边界；生成 RTL 未见设计者 SVA/verification layer | 无 | 设计意图/断言不可用 → 留下 | 提供 Scala 源码基线/独立规格 | design owner | 不能从实现反推需求全集 |

## 双向行为清单（需求推导 ↔ 端口/状态反查）

### 从规格/协议/历史候选推导的行为族

| 行为族 | 应有行为（从规格/协议/历史候选推导） | 关联要求 | 依据状态 |
|---|---|---|---|
| G-RESET | 复位后进入可用初始态；在途取消/清扫边界；复位后请求准入 | DC-R-001 | open |
| G-LOAD | load 接受、固定拍响应、16B 窗口 mask、3 lane 并发与冲突、kill、is128Req | DC-R-002, DC-R-003, DC-R-004, DC-R-016 | inferred |
| G-MISS-REFILL | 冷 miss AcquireBlock/GrantData、full_overwrite AcquirePerm、双通道、miss 池满、loadWakeup | DC-R-005, DC-R-006, DC-R-007, DC-R-017, DC-R-024 | inferred/open |
| G-PREFETCH | prefetch 装入、标记清除、meta_prefetch、CounterFilter | DC-R-008 | inferred |
| G-STORE | store hit/miss/merge、hit/replay 响应 | DC-R-009 | inferred |
| G-EVICT | 4-way 替换、victim Release/ReleaseData、写回阻塞与 source 关联 | DC-R-010 | inferred |
| G-PROBE | B probe → C ProbeAck/ProbeAckData | DC-R-011 | inferred |
| G-ATOMIC | AMO 读改写、LR/SC block_lr、miss 后完成 | DC-R-012 | inferred/open |
| G-CMO | CMO clean/flush/inval 映射、denied/corrupt、wfi | DC-R-013, DC-R-020 | inferred/open |
| G-ERROR-ECC | refill denied/corrupt、ECC detect/correct、io_error | DC-R-014 | inferred |
| G-FORWARD | Sbuffer forward 查询响应 | DC-R-018 | open |
| G-SPEC-FABRIC | speculative candidate/resolve | DC-R-019 | open |
| G-SIDEBAND | l2 hint/pf_ctrl/l2_pf_store_only、状态、perf、bore、未定侧带 | DC-R-015, DC-R-021, DC-R-022, DC-R-023 | open |

### 从端口/状态反查的归属（确保无静默遗漏）

| 端口组 | 反查归属 | 说明 |
|---|---|---|
| clock/reset | G-RESET（DC-R-001） | 单时钟异步高有效复位；清扫/准入 open |
| L2 A/B/C/D/E | G-MISS-REFILL（DC-R-005/006/007）、G-EVICT（DC-R-010）、G-PROBE（DC-R-011）、G-CMO（DC-R-013） | A=Acquire/Release/CMO；B=Probe；C=Release/ProbeAck；D=Grant/GrantData/Ack；E=GrantAck |
| LSU load 0..2 | G-LOAD（DC-R-002/003/004/016），并涉及 G-MISS-REFILL（DC-R-024）、G-PREFETCH（DC-R-008）、G-ERROR-ECC（DC-R-014） | 响应字段、冲突/kill、miss/refill、prefetch 回显、delayed 错误 |
| LSU loadWakeup 0/1 | G-MISS-REFILL（DC-R-017） | 候选由 D 通道 Grant/GrantData 触发 |
| LSU store | G-STORE（DC-R-009） | hit/replay 响应；错误交付 open |
| LSU atomics + block_lr | G-ATOMIC（DC-R-012） | 读改写与 LR/SC 候选 |
| LSU release | G-ATOMIC（DC-R-012 关联）/ G-EVICT（候选 wb 触发） | RTL 候选在 wb 请求时输出并与 LR/SC locked block 比较；语义 open |
| LSU forward_D / forward_mshr / forward_mshrStData | G-FORWARD（DC-R-018） | 合同 open |
| io_error | G-ERROR-ECC（DC-R-014） | 编码与 errorPaddr open |
| CMO + wfi | G-CMO（DC-R-013/020） | CMOUnit 映射与 wfiSafe 候选 |
| prefetch + l2_hint + l2_pf_store_only + pf_ctrl | G-PREFETCH（DC-R-008）/ G-SIDEBAND（DC-R-021） | 编码与过滤语义 open |
| l1Miss / mshr_store_empty / sms_agt_evict_req | G-SIDEBAND（DC-R-022） | 状态/驱逐合同 open |
| perf 0..41 | G-SIDEBAND（DC-R-023） | 语义映射 open，非功能必验 |
| boreChildrenBd_bore/bore_1 + sigFromSrams_bore_0..39 | G-SIDEBAND（DC-R-023） | DFT/SRAM 侧带，必须合法空闲 tie-off，不计功能通过 |

## 主要风险与未决项

| 风险/缺口 | 影响 | 当前处理与下一步 |
|---|---|---|
| 无独立设计文档，`document_mode=derive`、`documents={}`；所有行为只能从 RTL 与派生笔记推断 | 不能形成 `confirmed` 要求；即使测试通过，整体验收也保持 INCOMPLETE，不能宣称硬件通过 | 保留 inferred/open 与 next_action；请用户/设计 owner 提供本次版本的独立微架构规格、接口协议与参数确认，重启后复核 |
| 历史派生文档与当前 RTL 基线不一致（`firtool-1.149.0` vs `1.162.0-param`；CtrlUnit 已不在顶层；WritebackQueue 条目结构不同；复位清扫描述未在 RTL 直接找到；CMO opcode 映射历史 0xC/0xD/0xE vs 当前 0x6/0x7/0xE） | 直接照抄历史功能点、等待拍数、CMO 映射或已知缺陷会制造错误期望或漏测 | 以当前 RTL 与真实运行重建候选行为；历史报告仅作线索，不继承 PASS/覆盖/缺陷结论；冲突两侧保留在观察精度表 OBS-07 |
| 当前 RTL 未见历史 256 拍复位清扫计数器；`coh_state` 复位为 0 的编码含义待确认 | 若错误假设需要 300 拍等待会浪费预算或掩盖真实准入条件；若 `coh_state=0` 不是 invalid 则可能残留命中 | 保留 open；请 owner 确认 `coh_state` 编码与复位后准入条件；不把 300 拍等待写成合同 |
| Load 响应 16B 窗口掩码合同：只有被 mask 选中的字节新鲜，其余字节可能为陈旧值；且 load 响应无 resp_valid/ready | 若按整窗比较或等待 resp_valid 会误判或超时；若忽略未选字节又可能漏掉真实错误 | 环境模型按字节/掩码记录期望并只比较适用字节；采样按候选 s2/s3 拍位并请 LSU owner 确认；见 OBS-01/02 |
| 历史已知缺陷 `MQ-STORE-MERGE-DATA-PENDING`（同 line 第二笔部分 store 合并字节丢失） | 当前 RTL 是否仍有该缺陷未验证；若复现必须保留 FAIL 并归因，不得用 xfail 当 PASS | 设计 store merge 场景与独立字节账本；发现失败时保留证据并建 bug 记录；不预设修复/存在 |
| 复位清扫/在途取消/背压/并发上限/响应采样拍/字段有效条件合同不清 | 合法前态构造错误会造成假失败或把非法激励当正常功能 | 已逐端口登记观察精度清单 OBS-01..OBS-18 与 open 要求；后续按 owner 确认补齐 |
| TileLink L2 协议检查缺少启动时独立协议文件 | 环境响应器或 DUT 协议违规可能被漏检 | 需要独立协议检查器和成对控制；派生 L2 合同只作线索，不作为 confirmed 依据 |
| 构建配方未登记（`ut_native_build_recipe=null`），RTL 闭包含 61 个文件与 Scala 源 | 后续构建可能缺文件/宏/包含路径；错误配方会产生假构建或遗漏 | 后续阶段调用 `BuildToffeeDUT` 显式传入 `source_file=DCache/DCache.sv`、`top=DCache` 与 `DCache/filelist.f` 的显式文件列表，核对构建回执；需要用户确认是否登记配方 |
| 公开端口之外的内部状态、SRAM 内容、DFT/MBIST 与 spec fabric 内部行为不可直接观察 | 部分行为只能间接推断，可能被误报为已证明 | 只把公开端口可观察且有独立 oracle 的行为列为可检查；不可观察项保留未证明/出域，说明关闭条件与承接方；见 OBS-10/13/14/18 |
| 运行预算 `ut_workers=1`、`ut_timeout=1200`，DCache 规模大 | 全量运行可能超时或无法覆盖全部组合 | 分阶段定向运行后再完整选择；保留失败与覆盖缺口；不通过删减必验项换取绿色 |
| 退出政策未在用户指令中明确 | 可能把“可交付报告”误解成“硬件通过”或反之 | 见下节；当前按硬件验收目标推进，同时允许如实披露未完成范围的报告交付，但报告交付不等于 PASS |

## 覆盖目标与退出约定

### 覆盖目标（暂定，按工作流默认值，未执行）

- 功能覆盖：按 `guide_doc/ut_coverage.md` 默认目标 100% 核对当前声明的 active 覆盖组和覆盖点；不删除 bin、不缩小交叉、不无依据扩大排除。缺口必须区分缺要求、缺用例、缺观察或有依据的不适用/出域；`out-of-domain` 或 `na` 必须有非空 reason。
- 原生覆盖：`runtime_options.ut_line_coverage=true`，行覆盖必须采集；默认阈值使用 `ut_native_coverage_thresholds=default`（行/分支/翻转各 90%）。每个未命中零点需在覆盖审阅中逐项归因（`gap`/`justified`/`optional`），不得用改阈值、删点或改 selector 取得绿色。Toggle 不作为唯一通过标准；行覆盖达标不能替代行为比较。
- 场景执行：所有 active 场景必须通过登记测试在真实 native DUT 上执行，具备合法 stimulus、独立 expected、实际比较和完成义务；测试 PASS 与覆盖命中分开判定，不能用标签、退出码 0 或目录完整替代。

### 硬件通过与报告交付的区别

| 交付类型 | 允许的内容 | 不允许的推断 |
|---|---|---|
| 要求硬件通过（hardware acceptance） | 只有在要求具有独立 `confirmed` 依据、所有必验场景真实执行并通过独立 oracle/完成义务、覆盖目标达成且缺口有依据、无未解决 FAIL/ERROR/INCOMPLETE、证据绑定当前输入/构建/运行后，才能声明该范围硬件通过 | 不能用 inferred/open 要求、覆盖率百分比、旧基线历史 PASS、单个测试通过或环境自检代替硬件通过；不能用“残余已登记”自动豁免必验缺口 |
| 允许披露未完成范围/残余的报告交付（report delivery） | 可以提交报告，明确列出已执行用例、PASS/FAIL/未执行范围、未确认要求、覆盖缺口、残余责任/承接方、关闭条件、已知问题和下一步；可交付有证据的真实 FAIL 或 INCOMPLETE | 报告交付不等于硬件通过或缺陷关闭；不能把 FAIL/INCOMPLETE/UNCERTAIN/排除范围写成 PASS，不能以“已披露”取得硬件签核 |

当前用户指令只要求按 toffee-ut 工作流构建环境、运行仿真并验证功能正确性与覆盖，未明确同意以“允许披露未完成范围的报告”替代硬件通过，也未提供独立设计规格。因此：

1. 本次最终目标按硬件验收要求推进，但受 `derive` 模式与缺少独立文档限制，任何整体结论在独立要求确认前必须保持 INCOMPLETE/未硬件通过，不能仅凭测试 PASS 升级。
2. 报告可以如实交付并披露未完成范围与残余，但必须明确标注“报告交付，不是硬件通过”；残余项不得自行豁免。
3. 请用户确认：（a）最终交付是否接受带明确残余/未完成披露的报告，还是必须补齐独立规格后取得硬件通过；（b）提供本次 RTL 的独立规格/版本/配置与合法输入域确认；（c）确认 `DCacheWrapper`、Uncache、WPU、CSR/中断、spec fabric、L2 manager 等对象是否全部出域；（d）确认构建配方或授权按 `filelist.f` 显式构建；（e）确认历史缺陷 `MQ-STORE-MERGE-DATA-PENDING` 是否需要在当前 RTL 上复验。

## 当前阶段状态

本阶段（DUT 功能与端口理解）已核对当前 RTL 的时钟/复位、端口方向与位宽、生产者/消费者责任边界、握手形态、合法输入域候选、观察精度清单（OBS-01..OBS-18）与双向行为清单，并回补了结构化设计合同中的 `behavior_groups`、`requirements`（DC-R-001..DC-R-024）与 `checkpoints`（C-R-001..C-R-024）。所有条目仍为 `inferred` 或 `open`（无独立输入文件，`document_mode=derive`）。尚未创建环境、模型、checker、coverage 或测试用例，未构建 native DUT，未运行任何仿真，未产生任何 PASS/FAIL 结论；后续阶段依据本文件继续分组、检查点与场景设计。

## 结构化设计合同

```yaml
kind: design
dut: DCache
behavior_groups:
  - id: G-RESET
    behavior: 复位后的初始化状态与功能请求准入边界
    source: 'DCache/DCache.sv#L13998'
    responsibility: 本层 DCache 的异步复位与 coh_state 清零；tag/data SRAM 与 payload 不复位，清扫/准入合同待确认
    requirements: [DC-R-001]
  - id: G-LOAD
    behavior: load 接受、固定拍响应、16B 窗口掩码与 3 lane 并发、kill、is128Req
    source: 'DCache/LoadPipe.sv#L204-L206'
    responsibility: 本层 DCache 的 load 接受、响应与冲突/取消信号；LSU 指令语义、地址翻译与采样拍由上层承接
    requirements: [DC-R-002, DC-R-003, DC-R-004, DC-R-016]
  - id: G-MISS-REFILL
    behavior: 冷 miss、Acquire/GrantData refill、双 L2 通道、miss 池满与 loadWakeup
    source: 'DCache/MissQueue.sv#L13445-L13524'
    responsibility: 本层 DCache 的 miss 请求、refill 安装、通道选择与唤醒；L2 manager 行为由环境按协议承接
    requirements: [DC-R-005, DC-R-006, DC-R-007, DC-R-017, DC-R-024]
  - id: G-PREFETCH
    behavior: 预取装入与 demand 命中清预取标记
    source: 'DCache/LoadPipe.sv#L824-L842'
    responsibility: 本层 DCache 的公开预取请求端口与标记回显；预取算法由上层承接
    requirements: [DC-R-008]
  - id: G-STORE
    behavior: store 命中更新、miss 合并与已知缺陷复验
    source: 'DCache/MainPipe.sv#L9033-L9054'
    responsibility: 本层 DCache 的 store 主流水与字节合并；Sbuffer 转发由上层承接
    requirements: [DC-R-009]
  - id: G-EVICT
    behavior: 4-way 替换、脏/干净 victim 写回与写回阻塞
    source: 'DCache/WritebackEntry.sv#L96-L119'
    responsibility: 本层 DCache 的 victim 选择、C 通道 Release/ReleaseData 与 block 级阻塞
    requirements: [DC-R-010]
  - id: G-PROBE
    behavior: B 通道 probe 与 C 通道 ProbeAck/ProbeAckData
    source: 'DCache/ProbeQueue.sv#L46-L95'
    responsibility: 本层 DCache 的 probe 生命周期与响应；L2 manager 发起 probe 的协议由环境承接
    requirements: [DC-R-011]
  - id: G-ATOMIC
    behavior: AMO 读-改-写命中与 miss 后完成、LR/SC block_lr
    source: 'DCache/MainPipe.sv#L9055-L9073'
    responsibility: 本层 DCache 的 atomics 请求、ALU 写回与响应；LR/SC 上层协议待确认
    requirements: [DC-R-012]
  - id: G-CMO
    behavior: CMO clean/flush/inval 与响应状态、wfi
    source: 'DCache/CMOUnit.sv#L79-L120'
    responsibility: 本层 DCache 的 CMO 请求到 TileLink 映射与响应、wfiSafe；上层 CMO 策略由上层承接
    requirements: [DC-R-013, DC-R-020]
  - id: G-ERROR-ECC
    behavior: refill denied/corrupt 错误上报与 ECC 检测/纠错
    source: 'DCache/DCache.sv#L529-L532'
    responsibility: 本层 DCache 的 io_error 输出与 ECC 模块行为；BEU 消费由上层承接
    requirements: [DC-R-014]
  - id: G-FORWARD
    behavior: LSU/Sbuffer forward 查询与响应
    source: 'DCache/DCache.sv#L277-L528'
    responsibility: 本层 DCache 的 forward 响应端口；转发协议与掩码语义未提供，保持 open
    requirements: [DC-R-018]
  - id: G-SPEC-FABRIC
    behavior: speculative fabric candidate/resolve 与 spec_query
    source: 'DCache/MissQueue.sv#L126-L179'
    responsibility: 本层 DCache 的 candidate/resolve 端口；fabric 匹配/提交/回滚合同未提供，保持 open
    requirements: [DC-R-019]
  - id: G-SIDEBAND
    behavior: l2 hint、l2_pf_store_only、pf_ctrl、状态输出、perf、bore/DFT 与未定侧带合同
    source: 'DCache/DCache.sv#L533-L903'
    responsibility: 本层 DCache 的公开侧带端口；具体生产者/消费者合同与合法值尚未提供，保持 open
    requirements: [DC-R-015, DC-R-021, DC-R-022, DC-R-023]
requirements:
  - id: DC-R-001
    statement: 复位（异步高有效）清除控制/valid 状态与 L1CohMetaArray 的 coh_state（候选：256×4×2-bit 全置 0），复位释放后 DUT 可接受合法功能请求；复位清扫拍数与请求准入窗口尚未独立确认
    precondition: reset 异步高有效，clock 正常；复位释放后按确认的初始化/准入时序施加请求
    observation: reset 期间输出与复位释放后 load/store/atomics 请求的接受/响应；L1CohMetaArray 复位值
    timing: 复位沿异步生效；释放后初始化窗口待确认；当前 RTL 未见 256 拍清扫计数器或 300 拍等待依据
    source: 'DCache/DCache.sv#L13998; DCache/L1CohMetaArray.sv#L1167'
    basis: open
    next_action: 向设计 owner 确认复位后准入条件与历史 256 拍清扫描述是否仍适用；不把历史 300 拍等待当合同
  - id: DC-R-002
    statement: 合法 load 在 req_valid && req_ready 的上升沿被接受，随后在响应口给出 data/miss/handled/mshr_id/meta_prefetch 及 delayed 错误字段（候选：数据在 s2，delayed 在 s3；无 resp_valid/ready）
    precondition: 合法 load 请求、复位完成、无冲突/无 kill 的输入域
    observation: req_valid&&req_ready 接受沿；resp_bits_data[127:0]/miss/mshr_id[3:0]/meta_prefetch[2:0]/handled/error_delayed/ecc_replay_delayed/tl_error_delayed_*
    timing: 候选 s0 接受、s1 tag/data 读、s2 响应数据、s3 delayed 字段；具体拍位与隐式有效条件待确认，不虚构 resp_valid
    source: 'DCache/LoadPipe.sv#L204-L206,L391-L401,L733-L760'
    basis: inferred
    next_action: 从当前 RTL 与 LSU 消费者确认 s0/s1/s2/s3 采样拍和响应有效条件
  - id: DC-R-003
    statement: load 响应为 16B 对齐窗口，只有 mask 选中的字节是本次读出的新鲜数据，其余字节可能为陈旧值，不构成合同
    precondition: 合法地址与 mask；区分 64-bit load 与 is128Req
    observation: resp_bits_data 中 mask 覆盖字节与窗口偏移；不比较未选字节
    timing: 在响应有效/候选 s2 拍观察
    source: 'DCache/LoadPipe.sv#L505-L514,L734-L742'
    basis: inferred
    next_action: 用独立字节模型确认窗口/掩码/陈旧字节语义，并确认 is128Req 合同
  - id: DC-R-004
    statement: 3 条 load 流水可独立接受并返回响应，同拍访问同一行/冲突时按 s2_bank_conflict/s2_rr_bank_conflict/s2_mq_nack 处理
    precondition: 合法多 lane 请求与允许的并发条件
    observation: 各 lane 的 req_ready/resp 字段与 s2_bank_conflict/s2_rr_bank_conflict/s2_mq_nack
    timing: 同拍与相邻拍的仲裁结果待确认
    source: 'DCache/LoadPipe.sv#L758-L762'
    basis: inferred
    next_action: 核对 3 lane 并发与冲突信号的独立语义并确认合法并发域
  - id: DC-R-005
    statement: 冷 load miss 发起 AcquireBlock（opcode 6，size 6），接收 GrantData beat 完成 refill 后重放命中且数据与 refill 拼接一致；miss 源 id 来自 miss entry 0..15
    precondition: 合法冷 miss 地址、L2 通道可接受请求并按协议返回 GrantData
    observation: A 通道 opcode/param/size/address/source 与 D 通道 beat；后续 load 数据
    timing: 请求/响应拍序与 2 beat 完成边界
    source: 'DCache/MissEntry.sv#L1322-L1325,L1344; DCache/MissQueue.sv#L13484-L13490'
    basis: inferred
    next_action: 核对当前 RTL 的 AcquireBlock/GrantData 编码与 beat 数并建立独立协议检查器
  - id: DC-R-006
    statement: store miss 在 full_overwrite（全部 64 bit mask=1）时使用 AcquirePerm（opcode 7），部分掩码时走 AcquireBlock（opcode 6）路径
    precondition: 合法 store miss 与 mask；full_overwrite 判定成立或不成立
    observation: A 通道 opcode/grow/param 与后续 refill/store 响应
    timing: miss 请求发起与 refill 完成时序待确认
    source: 'DCache/MissEntry.sv#L1322; DCache/MainPipe.sv#L9033-L9034'
    basis: inferred
    next_action: 核对 full_overwrite 判定与 AcquirePerm/Grant 合同并确认部分 store 合并语义
  - id: DC-R-007
    statement: 两条 L2 通道按 paddr[6] 选择并可独立完成 Acquire/Grant/refill
    precondition: 合法地址与两条通道均可响应
    observation: 被选中的 auto_client_nodes_out_0/1 通道与响应回填
    timing: 通道选择与背压下的完成时序
    source: 'DCache/MissEntry.sv#L1344; DCache/MissQueue.sv#L4554-L4558'
    basis: inferred
    next_action: 从当前 RTL 核对通道选择位与两通道独立完成条件
  - id: DC-R-008
    statement: io_prefetch_req 装入的行记录 pf_source；demand load 命中后按合同清除预取标记并在 meta_prefetch 观察；清除受 CounterFilter 过滤
    precondition: 合法预取请求与 demand load；满足 CounterFilter 与过滤窗口条件
    observation: 预取请求握手、响应 meta_prefetch、后续 demand 命中后的 meta_prefetch 值
    timing: 清除发生在后续命中，具体拍位与过滤窗口待确认
    source: 'DCache/LoadPipe.sv#L344,L745,L824-L842,L889-L892'
    basis: inferred
    next_action: 核对 pf_source 编码、清除值与 CounterFilter 抑制的独立语义
  - id: DC-R-009
    statement: store 命中按 64-bit 字节掩码更新数据并可被 load 读回；store miss 按 refill/合并路径处理；第二笔部分 store 合并行为需在当次 RTL 上实测
    precondition: 合法 store 请求、mask 与地址；refill 环境按协议响应
    observation: store hit/replay 响应 id、后续 load 字节、A/D 通道请求与 refill 行内容
    timing: 命中写回与 miss 合并的完成时序待确认
    source: 'DCache/MainPipe.sv#L9048-L9054; DCache/MissEntry.sv#L728-L735'
    basis: inferred
    next_action: 以独立字节账本复验 store merge；若复现历史缺陷则保留 FAIL 并建问题记录
  - id: DC-R-010
    statement: set 的 4 way 占满后新行触发 victim 替换；脏 victim 发 ReleaseData、干净 victim 发 Release，C 通道背压与 D 通道 ReleaseAck 按 source 关联；未完成 release 阻塞同 block 新 miss；release/probeack source 为 0x11..0x22（18 个 WritebackEntry）
    precondition: 合法填充 4 way 后的替换请求；C 通道可背压并按协议返回 Ack
    observation: C 通道 opcode/param/address/data/corrupt、c_ready 握手、D 通道 Ack source，以及阻塞期间 load miss=1/handled=0 或 store replay=1
    timing: release 接受与 Ack 后恢复的时序
    source: 'DCache/WritebackEntry.sv#L96-L119,L193-L203; DCache/WritebackQueue.sv#L1069-L1712'
    basis: inferred
    next_action: 核对 Release/ReleaseData 完整行数据与阻塞恢复合同并建立独立 C 事务检查
  - id: DC-R-011
    statement: B 通道 probe 在缓存行上产生 C 通道 ProbeAck（opcode 4）或 ProbeAckData（opcode 5），地址回显；probe ack（voluntary=0）在 C 握手后完成，不等 D 通道 ack
    precondition: 合法 probe 请求与命中/未命中状态
    observation: B 通道接受、C 通道 opcode/address/param/data 与完成语义
    timing: probe 生命周期与响应拍数待确认
    source: 'DCache/ProbeQueue.sv#L46-L95; DCache/ProbeEntry.sv#L72-L97; DCache/WritebackEntry.sv#L108-L109,L194'
    basis: inferred
    next_action: 核对 probe 参数编码、ProbeAckData 数据来源与命中/未命中差异
  - id: DC-R-012
    statement: atomics swap/add 命中返回目标窗口旧数据并写回结果，miss 在 refill 后完成 ALU 写回，响应只产生一次；LR/SC 结果候选经 resp_data[0]=s3_sc_fail 与 id={5'h0,lrsc_valid} 回传，block_lr 输出
    precondition: 合法 atomics 命令、对齐地址与合法 amo_data/mask/cmp
    observation: atomics resp data/miss/replay/error/id、block_lr、后续 load 数据与 A/D 事务
    timing: 命中与 miss 后响应时序待确认
    source: 'DCache/MainPipe.sv#L9055-L9073; DCache/DCache.sv#L274'
    basis: inferred
    next_action: 核对 atomics 命令集合、ALU 语义与 miss 完成路径；LR/SC 编码保持 open
  - id: DC-R-013
    statement: CMO clean/flush/inval 映射为合法 TileLink A 通道请求（RTL 候选 opcode 0/1→0x6/0x7、2→0xE；历史派生文档称 0xC/0xD/0xE，冲突），响应 denied/corrupt 经 cmoOpResp 回传且后续 CMO 可继续接受；A 地址为输入 address[47:0]
    precondition: 合法 cmoOpReq opcode/address 与响应端 ready
    observation: A 通道 opcode/address、cmoOpResp denied/corrupt 与请求完成
    timing: 响应与下一次请求接受的顺序待确认（候选 CMOUnit state 0→1→2→3→0）
    source: 'DCache/CMOUnit.sv#L79-L120,L165-L174'
    basis: inferred
    next_action: 核对 CMO opcode 映射冲突、通道选择与 denied/corrupt 回传语义
  - id: DC-R-014
    statement: refill denied/corrupt 与 ECC 错误按合同上报 io_error，错误地址/severity/errorSource 与数据/标签 ECC 行为一致
    precondition: 合法 L2 denied/corrupt 响应或合法 ECC 触发条件
    observation: io_error_valid/errorPaddr/severity/errorSource 与响应错误字段
    timing: 错误上报拍位与后续恢复行为待确认
    source: 'DCache/DCache.sv#L529-L532; DCache/LoadPipe.sv#L749-L757'
    basis: inferred
    next_action: 核对 denied/corrupt 映射、errorPaddr 语义与 ECC 检测/纠错配置
  - id: DC-R-015
    statement: 尚未确定合同的侧带端口（l2 hint/pf_ctrl/wfi/status/perf/bore 等，具体条目见 DC-R-020..023）不能作为已确认功能要求；各端口按实际 RTL 形状登记并保留 open
    precondition: 需先由负责人定义各侧带端口的合法输入域与时序
    observation: 公开侧带端口在合法空闲/活动条件下的行为
    timing: 未定义
    source: 'DCache/DCache.sv#L529-L903'
    basis: open
    next_action: 请设计 owner 确认侧带/DFT/perf 合同，或将其中对象明确列为出域并说明承接方
  - id: DC-R-016
    statement: load 流水候选时序为 s0 接受、s1 读 tag/meta+data、s2 给出响应数据、s3 给出 delayed 错误字段；s1_kill 在 s1→s2 清 s2_valid，s2_kill 取消 miss 请求；is128Req 将 vaddr 低 4 位清零并扩展 bank mask；无 resp_valid 端口
    precondition: 合法 load 与合法 kill 拍位；is128Req 与地址/mask 关系符合合同
    observation: req_ready/req_valid、s1_kill/s2_kill 后的响应与 miss 请求、is128Req 下 resp 数据与 bank 访问
    timing: s0/s1/s2/s3 候选拍位；kill 拍位与 delayed 字段采样拍待独立确认
    source: 'DCache/LoadPipe.sv#L204-L206,L333-L334,L391-L401,L566,L584,L733-L760'
    basis: inferred
    next_action: 确认 kill 合法拍位、is128Req 合同与 s2/s3 响应采样关系
  - id: DC-R-017
    statement: io_lsu_loadWakeup_0/1_valid 与 mshrId[3:0] 在对应 L2 通道 D 通道收到 Grant/GrantData 时置位，mshrId 取 D source[3:0]（候选）
    precondition: 存在未完成 miss 且 L2 返回 Grant/GrantData；具体唤醒条件与拍位待确认
    observation: loadWakeup_N_valid 与 bits_mshrId；与 D 通道 opcode/source 对应关系
    timing: 候选在 D valid 的 Grant/GrantData 拍；无 ready 握手
    source: 'DCache/DCache.sv#L2135-L2138,L25893-L25898'
    basis: open
    next_action: 请 LSU/DCache owner 确认 loadWakeup 的触发条件、mshrId 身份与消费语义
  - id: DC-R-018
    statement: LSU forward 接口（forward_D_0..2_0/1、forward_mshr_0..2、forward_mshrStData_0..2）按 s0Req/s1Req/s2Resp 形态提供转发数据/掩码/denied/corrupt；forward_D 无 forwardMask，forward_mshr 有 forwardMask_0..15；具体触发与匹配合同未确认
    precondition: Sbuffer/LSU 提供合法 forward 请求与 mshrId/paddr；L2/MSHR 存在对应数据
    observation: forward s2Resp_valid/forwardData_0..15/forwardMask/denied/corrupt 与 forwardS1PAddrMatch
    timing: 候选 s0/s1/s2 阶段；无 ready 握手
    source: 'DCache/DCache.sv#L277-L528; DCache/MissQueue.sv#L289-L411'
    basis: open
    next_action: 请 LSU/Sbuffer owner 确认 forward 接口合同、掩码语义与 D/mshr 差异
  - id: DC-R-019
    statement: spec fabric 输出 candidate_0..2（valid/ready 握手，vaddr[49:0]/paddr[47:0]/grow[1:0]/id[3:0]/alias[49:0]/prefetch/channel[1:0]）与 resolve_0..2（valid/id[3:0]/commit，无 ready）；内部 spec_query 0..2 与 grant 输入
    precondition: spec fabric 消费者按协议提供 candidate ready 与 spec_query grant；合法域未确认
    observation: candidate/resolve 端口与 spec_query 0..2
    timing: candidate valid/ready；resolve 仅单向 valid；语义与拍位未确认
    source: 'DCache/MissQueue.sv#L126-L179; DCache/DCache.sv#L127-L162'
    basis: open
    next_action: 请 spec fabric owner 提供匹配/提交/回滚合同与合法值
  - id: DC-R-020
    statement: io_wfi_wfiReq 输入与 io_wfi_wfiSafe 输出；RTL 候选为 wfiSafe = no_pending & wfiReq（CMOUnit）与所有 MissEntry wfiSafe 合取，wfiReq 时 CMO 的 chanA_valid 被屏蔽
    precondition: wfiReq 由上层按合法时序驱动；pending 状态定义待确认
    observation: wfiReq/wfiSafe；wfiReq 期间 A 通道 valid
    timing: 候选寄存一拍；具体语义与保证待确认
    source: 'DCache/CMOUnit.sv#L81,L120; DCache/MissQueue.sv#L14641-L14647'
    basis: open
    next_action: 请 CMO/上层 owner 确认 wfiReq/wfiSafe 合同与 drain 保证
  - id: DC-R-021
    statement: io_l2_hint_0/1（valid + sourceId[3:0]）、io_l2_pf_store_only 与 io_pf_ctrl_0/1（enable/confidence）为 L2/预取侧带端口；其编码与过滤语义未提供
    precondition: 需先由 L2/预取 owner 定义合法输入域与时序
    observation: l2_hint、l2_pf_store_only、pf_ctrl 端口
    timing: 未定义
    source: 'DCache/MissQueue.sv#L228-L231,L412; DCache/PrefetcherMonitor.sv#L46-L74'
    basis: open
    next_action: 请 L2/预取 owner 确认 hint 编码、store_only 过滤与 pf_ctrl 语义
  - id: DC-R-022
    statement: io_l1Miss、io_mshr_store_empty、io_sms_agt_evict_req_valid/vaddr 为状态/驱逐请求输出；RTL 候选 mshr_store_empty 表示 16 个 MissEntry 与 4 个 pipe 均无 hasStore，l1Miss 为寄存事件，sms_agt_evict 来自 MissQueue；语义与消费者合同未确认
    precondition: 需由消费者/上层定义合法观察条件
    observation: l1Miss、mshr_store_empty、sms_agt_evict_req_valid/vaddr
    timing: 未定义
    source: 'DCache/MissQueue.sv#L14599-L14648; DCache/DCache.sv#L533-L539'
    basis: open
    next_action: 请上层确认状态输出语义、sms_agt_evict_req 合同或明确出域
  - id: DC-R-023
    statement: io_perf_0..41_value[5:0]（42 组）与 boreChildrenBd_bore/bore_1、sigFromSrams_bore_0..39_*（40 组 ×7）为性能/DFT/SRAM 侧带端口；无功能合同，必须提供合法空闲 tie-off 且不得静默忽略
    precondition: 需由 owner 提供 perf 映射与 SRAM/DFT 合法空闲值
    observation: perf 输出、bore 接口与 SRAM sideband 输入
    timing: 未定义
    source: 'DCache/DCache.sv#L560-L903'
    basis: open
    next_action: 请 owner 提供 perf/bore/DFT 合同与合法空闲值，或确认出域
  - id: DC-R-024
    statement: 16 个 MissEntry（+4 个 parallel pipe regs）构成 miss 资源；池满时后续 miss 返回 miss=1/handled=0 或 replay，store 返回 replay_resp，load 置 s2_mq_nack；并行 pipe 路径也可发 Acquire（source=mshr_id）
    precondition: 合法连续不同行 miss 与允许的并发上限；具体满判定与恢复条件待确认
    observation: miss 响应 handled/miss/mshr_id、s2_mq_nack、store replay_resp、io_mshr_store_empty、A 通道 source
    timing: 池满与恢复拍位待确认
    source: 'DCache/LoadPipe.sv#L746-L762; DCache/MainPipe.sv#L9048-L9054; DCache/MissQueue.sv#L2066-L2098,L14599-L14619'
    basis: inferred
    next_action: 确认 miss 池满阈值、并行 pipe 路径语义与恢复条件
checkpoints:
  - id: C-R-001
    requirement: DC-R-001
    stimulus: 施加异步高有效复位并在复位释放后按确认的初始化窗口发送合法功能请求
    observation: 复位期间输出、coh_state 复位值与复位释放后请求接受/响应
    comparison: 与独立初始化合同比较；当前复位清扫/等待拍数未确认，不得算作已完成检查
  - id: C-R-002
    requirement: DC-R-002
    stimulus: 在合法输入域发送 load 请求并等待真实响应
    observation: 握手沿与响应字段快照（data/miss/mshr_id/meta_prefetch/handled/delayed）
    comparison: 与独立 load 模型按字段和候选 s2/s3 拍位比较；延迟合同确认前保持候选
  - id: C-R-003
    requirement: DC-R-003
    stimulus: 覆盖不同地址偏移、掩码形态与 is128Req 的合法 load
    observation: 响应窗口中被 mask 覆盖字节与偏移
    comparison: 仅比较 mask 适用字节，与独立字节模型和输入历史对账；未选字节不比较
  - id: C-R-004
    requirement: DC-R-004
    stimulus: 3 条 load lane 独立及同拍访问同行的合法组合
    observation: 各 lane 响应与冲突信号
    comparison: 与独立并发模型核对接受、响应和冲突；待确认的并发组合保持 open
  - id: C-R-005
    requirement: DC-R-005
    stimulus: 冷 load miss 后由环境按协议返回两个 GrantData beat
    observation: A 通道请求、D 通道 beat 与 refill 后 load 数据
    comparison: 与独立行模型和协议检查器核对地址/opcode/size/source/beat 拼接
  - id: C-R-006
    requirement: DC-R-006
    stimulus: 整行覆盖与部分掩码的 store miss
    observation: A 通道 opcode/grow/param 与 refill/store 响应
    comparison: 与独立 full_overwrite 判定和协议期望比较；待确认项不计完成
  - id: C-R-007
    requirement: DC-R-007
    stimulus: 分别选择两条 L2 通道的合法地址请求
    observation: 两条通道的 A/D 事务与回填结果
    comparison: 与独立地址选择模型核对通道与完成；不能只看单个通道
  - id: C-R-008
    requirement: DC-R-008
    stimulus: io_prefetch_req 装入后执行 demand load 命中，控制过滤窗口条件
    observation: 预取请求、meta_prefetch 与后续命中回显
    comparison: 与独立预取标记模型比较；编码/清除时序未确认前保持候选
  - id: C-R-009
    requirement: DC-R-009
    stimulus: store 命中、store miss 与同 line 连续部分 store 的合法序列
    observation: store 响应、后续 load 字节、refill 行内容与 L2 事务
    comparison: 与独立字节账本逐字节比较；复现历史缺陷时保留 FAIL 并归因
  - id: C-R-010
    requirement: DC-R-010
    stimulus: 填满同一 set 4 way 后触发替换，覆盖脏/干净 victim、C 通道背压与 Ack
    observation: C 通道完整消息、c_ready 握手、D Ack source 与阻塞响应
    comparison: 与独立 victim/账本和 TileLink 协议检查器比较；阻塞恢复需逐身份核对
  - id: C-R-011
    requirement: DC-R-011
    stimulus: 对缓存行发起合法 B 通道 probe
    observation: B 接受与 C 通道 ProbeAck/ProbeAckData 消息
    comparison: 与独立 probe 模型核对 opcode/address/param/data 与完成
  - id: C-R-012
    requirement: DC-R-012
    stimulus: 合法 swap/add 命中与 miss 请求
    observation: atomics 响应、block_lr、后续 load 数据与 L2 事务
    comparison: 与独立 ALU 模型和输入历史比较，核对单次响应与旧值/新值；LR/SC 合同确认前不纳入正常激励
  - id: C-R-013
    requirement: DC-R-013
    stimulus: 合法 clean/flush/inval CMO 请求与响应背压
    observation: A 通道请求、cmoOpResp 与后续请求
    comparison: 与独立 CMO 映射和响应模型比较；opcode 映射冲突未确认前不写 confirmed 期望，非法 opcode 不纳入正常场景
  - id: C-R-014
    requirement: DC-R-014
    stimulus: 合法 denied/corrupt refill 与合法 ECC 触发条件
    observation: io_error 字段与响应错误位
    comparison: 与独立错误模型核对地址/severity/source；ECC 配置确认前保持候选
  - id: C-R-015
    requirement: DC-R-015
    stimulus: 待负责人确认侧带端口合同后再定义
    observation: 当前仅登记公开端口组，不执行功能判定
    comparison: 合同未确认，不能算作已完成检查；先确认范围或列为出域
  - id: C-R-016
    requirement: DC-R-016
    stimulus: 覆盖 load 流水 s0/s1/s2/s3、s1_kill/s2_kill 与 is128Req 的合法组合
    observation: 各拍响应数据、delayed 字段与 miss 请求取消
    comparison: 与独立流水/kill 合同和字节模型比较；kill 拍位与采样拍未确认前保持候选
  - id: C-R-017
    requirement: DC-R-017
    stimulus: 在未完成 miss 上由 L2 返回 Grant/GrantData
    observation: loadWakeup_N_valid/bits_mshrId 与 D 通道 opcode/source
    comparison: 与独立 miss 身份和 D 通道事务核对；触发条件未确认前保持 open
  - id: C-R-018
    requirement: DC-R-018
    stimulus: 按 Sbuffer 合同发出 forward_D/forward_mshr/forward_mshrStData 请求
    observation: s2Resp_valid/forwardData/forwardMask/denied/corrupt
    comparison: 与独立转发账本核对；合同未提供前不算完成
  - id: C-R-019
    requirement: DC-R-019
    stimulus: 在合法 spec fabric 合同下发出 spec_query 并观察 candidate/resolve
    observation: candidate valid/ready 字段与 resolve valid/id/commit
    comparison: 与独立 fabric 合同核对；合同未确认前不执行功能判定
  - id: C-R-020
    requirement: DC-R-020
    stimulus: 在 pending 与空闲状态下驱动 wfiReq 并观察 wfiSafe 与 A 通道
    observation: wfiReq/wfiSafe 与 chanA_valid
    comparison: 与独立 wfi/drain 合同比较；合同未确认前保持 open
  - id: C-R-021
    requirement: DC-R-021
    stimulus: 按 L2/预取合同驱动 l2_hint 与 l2_pf_store_only 并观察 pf_ctrl
    observation: l2_hint、l2_pf_store_only、pf_ctrl 端口
    comparison: 与独立 L2/预取合同比较；合同未确认前不算完成
  - id: C-R-022
    requirement: DC-R-022
    stimulus: 在合法状态下观察 l1Miss/mshr_store_empty/sms_agt_evict_req
    observation: 三个状态输出及其条件
    comparison: 与独立状态模型比较；语义未确认前保持 open
  - id: C-R-023
    requirement: DC-R-023
    stimulus: 提供合法空闲 tie-off 并观察 perf/bore 端口
    observation: perf 输出与 bore/SRAM sideband 交互
    comparison: 无功能合同，仅核对合法 tie-off 与非 X；不计入功能通过
  - id: C-R-024
    requirement: DC-R-024
    stimulus: 连续发起不同行 miss 至资源占满后再请求
    observation: handled/miss/mshr_id、s2_mq_nack、store replay_resp 与 io_mshr_store_empty
    comparison: 与独立资源计数/身份账本比较；满阈值与恢复条件确认前保持候选
```

