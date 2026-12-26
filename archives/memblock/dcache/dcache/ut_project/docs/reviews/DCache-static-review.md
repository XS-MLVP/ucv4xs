
# DCache 静态候选审查

## 逐源与待确认事项

本文件按 Check 批次逐份记录真实 RTL 的静态审阅。所有候选仅表示基于当前源码的可证伪怀疑，
尚未经过动态复核，不声称已确认缺陷；没有候选的文件也保留逐源审阅记录。

### 批次 1：仲裁器、AMO ALU、BankedDataArray、CMOUnit 与 ClockGate

已逐份阅读并核对控制、位宽、状态与时序路径，候选见下方 YAML。重点关注固定优先级仲裁的
ready/valid 对应关系、AMO 字节掩码与比较位宽、BankedDataArray 的 bank 冲突与 lqIdx 顺序、
CMOUnit 的状态机/opcode 映射/wfi 安全条件，以及 ClockGate 的锁存行为。

```yaml
kind: static_review
dut: DCache
sources:
- path: DCache/AMOALU.sv
  review: 逐项检查 io_mask[7:0] 字节掩码计数、cmd[4:0] 操作选择、64-bit 数据通路的位宽与比较时序。ADD(cmd=8) 按 byteCount 1/2/>=4 选择 8/16/32-bit 加；XOR(9)/OR(A)/AND(B)
    组合正确；cmd C/D/E/F 为有符号/无符号 min/max，结果经 wmask 写回。观察点：byteCount>=4 时 wideAdderOut_mask 使用 io_mask[3] 控制 bit31，非连续 mask 下可能影响进位；cmd
    非 8..F 时默认走比较分支，未定义命令行为待确认。
- path: DCache/Arbiter16_MainPipeReq.sv
  review: 逐项检查 16 路固定优先级仲裁。io_in_N_ready 仅在更高优先级均无效时随 io_out_ready 有效；io_out_valid 为前 15 路或第 16 路有效；各输出字段（miss_id/occupy_way/source/cmd/vaddr/addr/amo/id
    等）均按相同优先级链选择，末级回退到 in15，未发现位宽裁剪或字段错位。输出数据在无有效请求时回退到 in15 值，属未选中 payload，不构成功能合同。
- path: DCache/Arbiter1_L1BankedDataWriteReq.sv
  review: 检查 32 组 16-bit data 与 wmask 直通。io_out_valid 与 32 组 data/wmask 均逐项等于 io_in_0，位宽 31:0/15:0 与输入一致；无状态与复位逻辑。
- path: DCache/Arbiter1_L1BankedDataWriteReqCtrl.sv
  review: 检查 way_en[3:0]、addr[47:0] 与 valid 直通。无状态、无位宽变化；未发现裁剪或控制遗漏。
- path: DCache/Arbiter1_TagWriteReq.sv
  review: 检查 idx[7:0]、way_en[3:0]、tag[35:0] 与 valid 直通。tag 宽度 36-bit 与 256-set 标签域一致；无状态逻辑。
- path: DCache/Arbiter2_ProbeResp.sv
  review: 检查两路 Probe 响应固定优先级仲裁。in0 优先，in1_ready=~in0_valid&out_ready；out_valid=in0_valid|in1_valid；out_bits_id 按 in0_valid
    选择。输入 valid 稳定时输出身份稳定，无状态与复位。
- path: DCache/Arbiter5_MainPipeReq.sv
  review: 检查 5 路请求固定优先级仲裁。0..4 路 ready 逐级屏蔽更高优先级；miss/probe/evict 字段主要来自 0/1 路，prefetch/store 来自 2/3 路，atomics 来自 4 路。发现 io_out_bits_id
    在仅第 4 路有效时回退为 6'h0 而非 io_in_4_bits_id，记录候选；其余字段（cmd/vaddr/addr/word_idx/amo_*）回退正确。
- path: DCache/BankedDataArray.sv
  review: 检查 3 lane load 读与 readline/write 的 bank 冲突、set 哈希、32 bank 写缓冲与 ECC 检测路径。set_addrs 与 line_set_addr 使用相同 XOR 哈希；wr_bank_conflict
    以 write_bank_mask_reg 与读 bankMask 判冲突；rr 冲突用 set_addrs 不等与 bankMask 交叠判定；lqIdx 比较表达式存在运算符优先级疑点，记录候选。write_valid_reg/write_bank_mask_reg/write_data_reg
    等写路径寄存器未在复位块清零，记录候选。readline 输出经 r_32_* 与 ECC 检测寄存器打拍，io_readline_ready=~wrl_bank_conflict。
- path: DCache/CMOUnit.sv
  review: 检查 2-bit 状态机 0 idle→1 A→2 D→3 resp→0。io_req_ready=state==0；chanA_valid=state==1&~wfiReq；state 1 在 chanA_ready 握手后转
    2，state 2 在 chanD_valid 后转 3，state 3 在 resp_ready 后回 0。opcode 映射为 2→0xE、0→0x6、1→0x7、其余→0x6；A 地址截断为 req_address[47:0]；no_pending
    仅在 A 握手时清零，wfiSafe 寄存 no_pending&wfiReq。记录 wfi 门控、no_pending 时序、opcode 映射与地址截断候选。
- path: DCache/ClockGate.sv
  review: 检查锁存型 ICG：CK 低时 EN 跟随 TE|E，Q=CK&EN。无复位、无多驱动；功能为门控时钟，仿真需关注 CK 与 E/TE 的时序竞争但不属于可证伪功能缺陷候选。
- path: DCache/CounterFilter.sv
  review: 检查 15 项环形 FIFO（entries_0..14）、enqPtrExt_0/1/2 与 deqPtrExt_0/1/2 三路指针、valids 更新与三路 query 比较。canAlloc_0/1/2 分别用 enqPtrExt_0/1/2
    与 deqPtrExt_0 判断空间，enqPtrExt_1/2 为 +1/+2 前瞻指针；表达式 (flag^flag)^(value>=deq) 在合法环形状态等价于非满判断。valids 按 last3CycleAlloc 延迟
    3 拍出队，query 组合比较 idx/way。未发现明确位宽裁剪或状态遗漏。
- path: DCache/DCache.sv
  review: 检查顶层 256-set 替换状态复位、TileLink 双通道 A/D/B 仲裁与 ready、forward_D 6 组响应流水、atomics/store replay/release 寄存输出、loadWakeup、perf
    流水与 Misstrack/MissReadyGen 实例连接。复位块清零 state_vec_0..255、state_0/1、delayedInstall 等；forward/atomics/release/perf 寄存器位于无复位
    posedge 块。发现 forward 管线寄存器与 atomics/release 寄存输出未复位、release 在任意 wb 请求触发、loadWakeup 仅按 opcode 与 d_valid 触发（无 ready）等候选；其余字段选择与位宽按端口清单核对。
- path: DCache/DCacheEccCorrect.sv
  review: 检查 4 路 36-bit tag 与 36-bit tagErrorMask 在 io_tagEnable 时寄存并异或输出 correctedTag；32 组 16-bit data 与 dataErrorMask 直接组合异或输出
    correctedData。tag 寄存器有异步复位；data 路径无状态。注意 tagErrorMask 仅在 io_tagEnable 时更新，组合 data 校正不受 enable 门控，消费者须按 enable 语义使用。
- path: DCache/DCacheEccDetect.sv
  review: 检查 22-bit encoded（16 data + 6 check）的 5-bit syndrome、总体奇偶与可纠/不可纠判定。errorMask 将 syndrome one-hot 位 [21:17],[15:9],[7:5],[3]
    重排为 16-bit 数据位掩码，位序与 Hamming 位置映射一致；io_correctable=valid&奇校验&~不可纠，io_uncorrectable=valid&偶校验&syndrome非零。未发现位宽裁剪。
- path: DCache/DCacheEccDetect_160.sv
  review: 检查 43-bit encoded（36 data + 7 check）的 6-bit syndrome、总体奇偶与 36-bit errorMask。errorMask 拼接 [42:33],[31:17],[15:9],[7:5],[3]
    共 36 位，对应 36 个数据位；correctable/uncorrectable 判定与 22-bit 版本同构。未发现位宽裁剪。
- path: DCache/DCacheWrapper.scala
  review: 检查 DCacheParameters 默认参数、DCacheIO/DCacheBundle、模块实例连接、forward_D processChannel、loadWakeup 生成、l2_hint RegNext、wfi/error/mshr_store_empty
    直连与断言。Scala 中 loadWakeup 在 D 通道 opcode 为 Grant/GrantData 时按 d.valid 置位并取 source 低位，与生成 RTL 一致；默认参数（nSets=128,nWays=8,numMemChannels=1）与实际生成配置不同，属参数化差异。断言仅检查
    A/B/C 地址在 PmemRanges，未覆盖其他合同。
- path: DCache/DataSRAMBank.sv
  review: 检查 DataSRAMBank 对 SRAMTemplate_246 的连接：4 路 way 写掩码展开为 88-bit flattened_bitmask，写数据复制 4 份，读响应 88-bit 拆为 4 路 22-bit。bore/SRAM
    侧带引脚直通；未发现位宽或路映射错误。
- path: DCache/DataSRAMBank_16.sv
  review: 检查 DataSRAMBank_16 对 SRAMTemplate_262 的连接，端口与路/字节映射同 DataSRAMBank；boreChildrenBd_bore_array 为 5-bit。位宽与写掩码 4×22
    位一致。
- path: DCache/DataSRAMBank_2.sv
  review: 检查 DataSRAMBank_2 对 SRAMTemplate_248 的连接，boreChildrenBd_bore_array 为 2-bit；4 路写掩码与 4 路读数据拆分一致。
- path: DCache/DataSRAMBank_4.sv
  review: 检查 DataSRAMBank_4 对 SRAMTemplate_250 的连接，boreChildrenBd_bore_array 为 3-bit；4 路写掩码与 4 路读数据拆分一致。
- path: DCache/DataSRAMBank_8.sv
  review: 检查 DataSRAMBank_8 对 SRAMTemplate_254 的连接，boreChildrenBd_bore_array 为 4-bit；4 路写掩码 88-bit 与 4 路 22-bit 读数据拆分与同族模块一致，无状态逻辑。
- path: DCache/DuplicatedTagArray.sv
  review: 检查 4 份 TagArray（array_0..3）与 8 组 bore sideband、共享 4 路读/1 路写、tag ECC 生成（36-bit tag→7-bit ecc，syndrome 掩码与 DCacheEccDetect_160
    一致）及 MbistPipeDcacheTag 连接。发现 read_0/1/2 的 io_read_ready 被丢弃（仅 read_3 导出），而 TagArray 内 TagSRAMBank 的 read_ready 在 256
    拍复位清扫及写冲突时为 0；结合 DCache.sv 对 ldu 的 tag_read_ready 来自 ~mainPipe_tag_write_intend，记录候选。array_2 的 bore 连接与 array_0/1/3 对应关系正确。
- path: DCache/EccEvictEntry.sv
  review: 检查 ECC 驱逐条目状态机 0 idle→1 pipe_req→2 wait done→{2{req_probe}}（probe=1 进 3 发 done_resp，probe=0 直接回 idle）；req_ready=state==0，pipe_req_valid=state==1，done_resp_valid=&state。payload
    寄存器仅在接受时写入且不复位；vaddr/addr 输出清零低 6 位块对齐；id 为 {3'h0,probe_id}。未发现位宽或控制遗漏。
- path: DCache/EccEvictEntry_1.sv
  review: 与 EccEvictEntry.sv 逐行同构：相同状态机、req/done 握手与块对齐地址输出，仅实例后缀不同；未发现额外裁剪或差异。
- path: DCache/L1CohMetaArray.sv
  review: 检查 256×4×2-bit coh_state 寄存器阵列、异步复位全清零、写端口延迟一拍（s0_way_wen→s1 寄存器→meta_array）、4 个读端口的读数据/写旁路（s0 同拍写与 s1 写均按 set 匹配）及输出选择
    r?r_1:r_2。读旁路 _GEN_0 含 s0_way_wen&(write_idx==read_idx)，s1 旁路含 way 匹配；未见位宽裁剪。复位块覆盖全部 1024 项。
- path: DCache/L1ErrorMetaArray.sv
  review: 检查 256×4×2-bit（tl_denied/tl_corrupt）阵列、异步复位清零、单写端口延迟一拍、4 读端口读索引寄存与 s0/s1 写旁路、输出 r?r_1:mux[r_2]。写旁路与输出索引路径与 L1CohMetaArray
    同构；未发现位宽或状态遗漏。
- path: DCache/L1FlagMetaArray.sv
  review: 检查 256×4×1-bit access flag 阵列、复位清零、4 写端口（端口 0..2 置 1，端口 3 写 io_write_3_bits_flag 且优先级最高）、2 读端口（read_3/read_4）仅寄存索引后组合查表输出。未包含写旁路（s0
    同拍写不可见于同拍读），记录候选；位宽与端口映射正确。
- path: DCache/L1PrefetchMonitor.sv
  review: 检查预取监控计数器与 enable/confidence 状态机：total_prefetch_cnt/pf_late_in_cache_cnt/pf_late_in_mshr_cnt/hit_pf_in_cache_cnt/pf_useless_cnt/back_off_cnt/low_conf_cnt
    均为 11/11/11/11/11/18/19-bit；timely_reset/validity_reset/back_off_reset/conf_reset 阈值与源过滤 (pf_source==3)。enable 与 confidence
    更新表达式相同，仅在 back_off_reset/conf_reset 不同阈值时可能分化，记录候选。
- path: DCache/L1PrefetchMonitor_1.sv
  review: 与 L1PrefetchMonitor.sv 同构，差异为 validity_reset 阈值 0x320、pf_source 过滤==2、trigger_disable 阈值 0x2BB；其余计数器位宽、复位值与更新路径一致。同样存在
    enable/confidence 同式更新疑点，归入同一候选。
- path: DCache/L1PrefetchSourceArray.sv
  review: 检查 256×4×3-bit pf_source 阵列、复位清零、4 写端口（0..2 写 3'h1，3 写 source 且优先）、5 读端口索引寄存+组合查表及 s1 写旁路。发现旁路未包含 s0 同拍写（与 L1CohMetaArray
    不同），且端口 3 与端口 0..2 同拍同 set/way 时安装优先于清除，记录候选；其余位宽/索引映射正确。
- path: DCache/L1RefillLatencyArray.sv
  review: 检查 256×4×16-bit refill latency 寄存器阵列、异步复位清零、4 个写端口（0..2 仅 valid/idx/way_en，写 0 清除；3 写 latency 且优先级最高）、单读端口(3)索引寄存与
    s1 写旁路。写逻辑对每个 set/way 先判端口3匹配写数据，否则端口0..2匹配清零。发现读旁路仅含 s1 写寄存器（9340-9398），不含同拍 s0 写匹配；同拍同 set/way 读写可能返回旧 latency，记录候选。阵列
    1024 项复位完整，索引映射/位宽正确。
- path: DCache/LoadPipe.sv
  review: 检查 4 级 load/预取流水：s0_valid=tag_read_ready&lsu_req_valid（204）；s1 捕获 cmd/vaddr/mask/addr/load128；s1 用 4 路 tag ECC 与
    paddr_dup_dcache 判命中/权限/coh grow 表，s2 寄存器传递 miss 请求、bank conflict、replace/prefetch flag 写；s3 生成错误/ECC replay/tl error
    与 flag/counter_filter。复核 bankMask 生成、load128 对齐、set/alias XOR、tag_evict way 映射、miss/tag/meta index 与 flag idx 一致性。发现 s2_grow_perm_btot
    用 io_lsu_s1_paddr_dup_lsu 比较 tag（550-556），其余命中/比较用 paddr_dup_dcache，记录候选。另：s2_valid_dup 与 s2_valid 在现有更新式下等价，属冗余复制，无独立状态遗漏。
- path: DCache/MainPipe.sv
  review: 检查 MainPipe 的 5 路请求仲裁输入（probe/refill/prefetch/store/atomic）、skid buffer、s1 tag 读与 ECC、s2 命中/权限/miss 判定、s3 store/AMO/miss/probe
    写回与响应、32 lane data merge、AMO/SC/LRSC、refill/evict/misstrack/flag 写、prefetch 统计及 perf。重点核对 s2_can_go_to_s3/s2_fire、s3_store/amo/miss_can_go、LRSC
    计数、错误/ECC replay、flag 写条件与 DCache 中 replace=0/refill=miss 的 tie-off。发现 prefetch 命中经 MainPipe 时 access_flag_write_valid
    不排除 source==3 且 flag=~s3_req_miss|s3_req_access 会写 1，与 LoadPipe 预取命中不写 access flag 不一致；记录候选。
- path: DCache/MbistClockGateCell.sv
  review: '19 行组合时钟门控：ClockGate 的 E=mbist_req ? (mbist_readen|mbist_writeen) : E，TE=dft_cgen。检查 mbist_req=1 且读写均无效时 E=0（门控关闭），mbist_req=0
    时直通功能使能；无状态、无位宽问题。'
- path: DCache/MbistPipeDCacheData.sv
  review: 检查 32 路 88-bit data SRAM 的 MBIST 转发：5-bit array、88-bit be/indata、32 路端口；activated 覆盖 0..31，全部 regs 异步复位；selectedVec_i
    与 doSpread/allReg、32 路 wdata/wmask/re/we/ack/selectedOH/array 连接逐路核对（0..15 array 宽度随组裁剪，16..31 为 5-bit）。mbist_outdata
    为 32 路 sramDataOut 的 OR，未发现索引或位宽错误；观察到 allReg 时 re 广播所有阵列但 sramDataOut 仍仅由 arrayReg 选择，归入观察。
- path: DCache/MbistPipeDcacheTag.sv
  review: 检查 8 路 86-bit tag SRAM 的 MBIST 转发：array 6-bit、be 2-bit；activated=mbist_all | mbist_req & array in 0x20..0x27；寄存器对
    array/all/wen/ren 与 addr/be/data/addr_rd 的使能条件；selectedVec 比较 0x20..0x27，doSpread、re/we/selectedOH/array、outdata OR 路径。发现
    mbist_req 指向非 0x20..0x27 阵列时 activated=0 且不捕获地址/不再发出 SRAM 读写，但 reqReg<=mbist_req、mbist_ack=reqReg 仍回 ack；记录候选。
- path: DCache/MissEntry.sv
  review: 检查单个 MSHR entry：请求字段/merge/alloc 捕获、refill 两拍 32 lane store data 合并与 store mask、地址对齐、state flags（s_acquire/s_grantack/s_mainpipe_req/w_grantfirst/w_grantlast/w_mainpipe_resp/w_refill_resp/w_l2hint/no_pending）、refill
    latency 计数、acquire/finish/mainpipe req/refill info 输出、queryME/block match、probe/replace block、forwardInfo 与 wfiSafe。发现
    input_req_is_prefetch 排除 (source==3 & pf_source==0)，与 MainPipe 对 source==3 的 prefetch 判定不一致，归入 MissQueue 候选证据；其余未发现位宽或状态机遗漏。
- path: DCache/MissQueue.sv
  review: 检查 16-entry MSHR 队列：4 路 queryMQ 分配/合并/leader 仲裁、free entry 列表与 alloc_order、同拍 merge 链、reserve/spec fabric、主流水请求/refill
    info、forward 匹配、occupy/BtoT 计数、prefetch 占用上限与统计、CMOUnit、wfiSafe 汇总。发现 (1) mainpipeIsPrefetch 排除 source==3&pf_source==0
    与 MainPipe s2_isPrefetch/Arbiter source=3 不一致；(2) queryMQ_0 对 prefetch 强制 ready 绕过 free/prefetch 上限，allocValid_0=0 时请求被静默丢弃；记录两条候选。其余
    num_valids/wfiSafe/entry 列表覆盖 16 项完整。
- path: DCache/MissReadyGen.sv
  review: 195 行纯组合连接：in_0（MainPipe）与 in_1..3（LoadPipe）到 queryMQ_0..3 的 valid/ready 与所有 bits 直连；核对了 in_0 独有 pf_source/full_overwrite/word_idx/amo/store_data/store_mask
    字段及 in_1..3 的 isSpecMiss 透传。无状态、无位宽裁剪或错误映射。
- path: DCache/MissTrack.sv
  review: 检查 16 项 speculative miss 表：install/3 路 load s2 事件生成（way one-hot、idx、src_vline）、canonical 去重、eventMatches、同拍/次拍 invalidate
    与 previousClear 过滤、victimOH（未满优先空项，满则 nextVictim round-robin）、s1Resident 精确一匹配计算与 io_spec_0..2。发现 s0Matches 仅比较现有 entries，不包含同拍将被插入的
    install/load s2 事件；同拍同 vline 的 s0 load 可能得到 s1Resident=0 并产生 io_spec 脉冲，记录候选。
- path: DCache/PrefetcherMonitor.sv
  review: 检查 PrefetcherMonitor 的两组输入寄存（StreamMonitor/StrideMonitor 各一套）、两级 L1PrefetchMonitor 实例及 clear_flag_1/2 对 loadinfo_1/2_hit_pf_in_cache
    的清零；核对 clear_flag 只作用于 hit_pf_in_cache 寄存、其余字段每拍捕获。发现两处疑点：(1) 两个监控器均把 loadinfo_0/1/2_pf_source 硬连 3'h0，而 L1PrefetchMonitor/
    _1 的 total_prefetch_cnt/pf_late_in_cache_cnt 以 pf_source==3/2 过滤 loadinfo，导致 LoadPipe 的 total/late 统计永久不计入；(2) clear_flag_1/2
    无条件清零 hit_pf_in_cache 寄存器，其来源在 DCache 中由未带 valid 的 ldu idx/way_en 比较生成，可能误清有效命中。均记录候选。
- path: DCache/ProbeEntry.sv
  review: 150 行 ProbeEntry 状态机：state 0 idle（io_req_ready），接受 req 后 state1 等待发出，req_valid=state1 & ~io_pipe_req_valid_REG &
    (~replaying | retry_ready)，握手后 state2；state2 收到 id==io_id 的 pipe_resp 时按 replay 回 state1（replaying=1）或 state0。io_pipe_req_valid_REG
    每拍寄存 LRSC 锁定块与当前/寄存 addr 的匹配，用于阻塞冲突 probe；payload 寄存器仅接受时更新未复位、id 输出{3'h0,io_id}、block_addr_valid=|state。未发现控制/位宽遗漏。
- path: DCache/ProbeQueue.sv
  review: 检查 8 个 ProbeEntry（0..7）+ EccEvictEntry tagEvict/dataEvict + RRArbiter10_MainPipeReq + Arbiter2_ProbeResp + RRArbiter4_EccEvictReq
    的集成：探针分配 alloc_idx 优先 0..7、allocate=任一 ready、vaddr 由 data[2:1] 与 addr[11:0] 重构、needData=data[0]；探针派发前检查 resvsetProbeBlock（LRSC
    锁/LR 新预约），selected_req 捕获与 valid 保持；evict done 响应经 evictRespArb 与 MainPipe probe resp 合并，evict 响应 replay 置 1 使 ProbeEntry
    重放；tag/data evict 请求 ready 由 ProbeQueue EccEvictEntry 状态给出。未发现位宽或优先级遗漏；注意 tag/data evict arb 输入1..3无 ready 的风险另记为 RRArbiter4_EccEvictReq
    候选。
- path: DCache/RRArbiter10_MainPipeReq.sv
  review: 检查 10 路轮询仲裁（0..7 probe entries，8/9 tag/data evict）：lastGrant 4-bit 更新、validMask 比较、io_chosen_choice 优先级、各 io_in_*_ready
    条件与 out_valid/out_bits 选择（cmd：8/9→5'h10、其余→0；local_evict/tag/clean_only/way_en 仅 8/9 有效；probe_param/need_data/id 等 mux）。核对
    ready 掩码与 choice 一致、out_ready 门控所有 ready；未发现遗漏（输入 8/9 的 fallback 顺序与 mask 比较正确）。
- path: DCache/RRArbiter4_EccEvictReq.sv
  review: 检查 4 路轮询仲裁（0=MainPipe tag/data evict，1..3=ldu_0..2 tag/data evict）及字段 mux：probe/probe_id 仅输入0携带，clean_only 输入1..3携带，way/addr/vaddr
    全输入；chosen_choice 轮询优先级正确，lastGrant 在 out_ready&out_valid 时更新。但仅导出 io_in_0_ready，输入1..3没有 ready 端口，而 DCache 中 ldu 的 tag/data
    evict valid 为单拍脉冲且不等待 ready，存在仲裁忙/输掉时请求丢失风险；记录候选。
- path: DCache/RRArbiter4_MissTrackEntry.sv
  review: 122 行 4 路轮询仲裁（MissTrack insert 4 个事件源）：choice 优先级按 lastGrant 轮询，_GEN/_GEN_0..2 展开成 4 路 valid/idx/src_vline/way_index
    mux；无 out_ready（下游 MissTrack 每拍接受），lastGrant 在 out_valid 时更新。逐项检查 0..3 索引映射与优先级，无位宽或回绕错误。
- path: DCache/SRAMTemplate_246.sv
  review: 158 行 1p256x88 SRAM 包装（bore array 1-bit）：功能读写口 wckEn=io_w_req_valid、rckEn=~io_w_req_valid&io_r_req_valid、finalRamWen=wckEn&~ram_hold；MBIST
    时 ack 选择 bore 的 re/we；respReg 寄存 rckEn 并对 rdataReg 采样，功能输出 io_r_resp_data_0 直连 _array_RW0_rdata，MBIST 输出 bore_rdata=rdataReg；RCG
    时钟门控由 wckEn/rckEn 驱动。发现 mbistBd_addr 定义但未使用，RW0_addr 在 mbistBd_ack 时恒用 mbistBd_addr_rd[7:0]（写也用 addr_rd），记录跨 246/248/250/254
    的候选。
- path: DCache/SRAMTemplate_248.sv
  review: 与 SRAMTemplate_246.sv 逐行同构，唯一差异 boreChildrenBd_bore_array 为 [1:0]；读写/ MBIST/RCG 接口、rw 地址 mux、respReg/rdataReg 与
    246 相同。同样存在 mbistBd_addr 未用、mbist ack 时 RW0_addr 恒用 mbistBd_addr_rd 的候选，归入 S-SRAM-ADDR-1。
- path: DCache/SRAMTemplate_250.sv
  review: 与 SRAMTemplate_246.sv 同构，差异 boreChildrenBd_bore_array 为 [2:0]；其余功能/MBIST/时钟门控与 rdata 寄存路径一致。同样归入 S-SRAM-ADDR-1 地址选择候选。
- path: DCache/SRAMTemplate_254.sv
  review: 与 SRAMTemplate_246.sv 同构，差异 boreChildrenBd_bore_array 为 [3:0]；RW0_addr/wmask/wdata/en/wmode 与 MBIST 选择、rdataReg
    采样一致。同样归入 S-SRAM-ADDR-1 地址选择候选。
- path: DCache/SRAMTemplate_262.sv
  review: 158 行 1p256x88 SRAM 包装（DataSRAMBank_16 用，bore array 5-bit）：io_r_req_ready=~io_w_req_valid；wckEn=mbist_ack?we:io_w_req_valid，rckEn=mbist_ack?re:(~wvalid&rvalid)，finalRamWen=wckEn&~ram_hold；MBIST
    ack 时 RW0_addr 取 mbistBd_addr_rd[7:0]，wmask 仅在 selectedOH 时透传、wdata 取 mbistBd_wdata；功能输出 io_r_resp_data_0 直连 array RW0_rdata，bore
    rdata 经 respReg/rdataReg 寄存。mbistBd_addr 声明后未使用（同 S-SRAM-ADDR-1）。
- path: DCache/SRAMTemplate_278.sv
  review: 159 行 1p256x86（2×43-bit 标签 way）包装（TagSRAMBank 用）：接口与读写时序与 262 同构；io_w_req_bits_data_0/1 拼成 86-bit，io_w_req_bits_waymask
    2-bit 作 RW0_wmask，读响应拆回 io_r_resp_data_0=[42:0]、_1=[85:43]；MBIST 时 RW0_addr 同样恒取 mbistBd_addr_rd[7:0]，mbistBd_addr 未用（同
    S-SRAM-ADDR-1）；respReg/rdataReg 仅用于 bore rdata。
- path: DCache/TagArray.sv
  review: 116 行纯结构连接：两个 TagSRAMBank（tag_arrays_0 负责 way0/1，tag_arrays_1 负责 way2/3）共享 read_valid/read_idx/write_valid/write_idx/tag/ecc；io_write_bits_way_en
    低 2 位/高 2 位分给两 bank；读响应 0/1 与 2/3 分别接到 io_resp_0..3；仅 tag_arrays_1 的 io_read_ready 导出，tag_arrays_0 的 ready 标记 unused（两
    bank 同复位同清扫计数器，ready 等价）；bore sideband 分两组直通。无额外状态逻辑。
- path: DCache/TagSRAMBank.sv
  review: 142 行标签 SRAM bank：9-bit rst_cnt 在复位释放后 0→255 计数 256 拍，rst_cnt[8]=0 时 wen=1、wdata=43'h0、setIdx=rst_cnt[7:0]、waymask=2'h3，逐
    set 清两 way 的 {ecc,tag}；rst_cnt[8]=1 后 wdata={io_write_bits_ecc,io_write_bits_tag}、setIdx=io_write_bits_idx、waymask=io_write_bits_way_en、wen=io_write_valid。io_read_ready=~wen，io_r_req_valid=~wen&io_read_valid，清扫期间读被屏蔽且
    ready=0。该清扫与 S-DUP-TAG-SWEEP-1 证据一致；未见额外位宽错误。
- path: DCache/WritebackEntry.sv
  review: 206 行写回条目：state 0 idle/1 发送/2 等 grant；alloc 时 remain<= {hasData,1}（无数据 1 拍、有数据 2 拍），s_data_override<=~alloc 使 alloc
    后一拍才拉高 busy/io_mem_release_valid，并在该拍从 io_req_data_data 捕获 data；每次 release 握手按 remain[0] 清一拍，r_counter 计第 2 beat，state
    1 在最后一拍握手后按 {voluntary,0} 转 0 或 2；grant_ready=state==2 并在 grant_valid 时回 0。opcode={1,voluntary,hasData} 映射 Release/ReleaseData/ProbeAck/ProbeAckData
    正确；数据按 remain_dup_0[0] 选低/高 256-bit；paddr_dup_1/2 均取自同一 io_req_bits_addr，voluntary 地址 mux 冗余但无差异；io_block_addr_valid=|state。payload
    寄存器不复位但 state 0 时 valid=0。未发现新控制/位宽缺陷。
- path: DCache/WritebackEntry_15.sv
  review: 与 WritebackEntry.sv 逐行同构，仅 io_id 为 6-bit 且 io_mem_release_bits_source 直接取 io_id（对应 WritebackQueue entries 15..17
    的 source 0x20..0x22）；状态机、remain/r_counter/s_data_override 时序、grant/block 输出与 5-bit id 版本一致。无新增候选。
- path: DCache/WritebackQueue.sv
  review: 2232 行 18 条目写回队列：entries 0..14 用 WritebackEntry（id 0x11..0x1F）、15..17 用 WritebackEntry_15（0x20..0x22）；alloc 取最低空闲条目且要求
    block 冲突向量为 0；req_data_data 仅在 io_req_valid 时寄存，配合 WritebackEntry 延迟一拍取数可对齐；release 按 block_addr_bits[6] 分流到 0/1 通道（与规格候选
    paddr[6] 通道选择一致），每通道独立优先级仲裁（entry0 最高）并用 beatsLeft 保持 2-beat 突发与 state_*；grant 按 6-bit source 匹配回各条目；io_block_miss_req
    与分配冲突均用 48-bit 全地址比较。发现冲突检查要求对比行对齐的 block_addr_bits，而 MainPipe 送来的 conflict_check_bits=s2_req_addr 未对齐，记录候选 S-MAINPIPE-WBQ-CONFLICT-1。其余
    opcode/source/地址/数据 mux 与 ready 链核对无遗漏。
- path: DCache/array_256x86.sv
  review: 106 行 256×86 1RW 行为级 SRAM：RW0_en 时寄存读地址 _RW0_raddr_d0；写条件 RW0_en & RW0_wmask[k] & RW0_wmode，wmask[0] 写 [42:0]、wmask[1]
    写 [85:43]（偏移 0x2B）；RW0_rdata 组合读 Memory[_RW0_raddr_d0]。_RW0_rmode_d0 每拍寄存但未使用（无害）。写与读地址同拍更新，读数据在写拍后显示新写地址内容，消费者按下一拍采样；未发现位宽/掩码错误。
- path: DCache/array_256x88.sv
  review: 278 行 256×88 1RW 行为级 SRAM：88-bit 逐位 wmask，按位在 RW0_en & wmask[i] & RW0_wmode 时写入 RW0_wdata[i]；RW0_en 时寄存读地址，RW0_rdata
    组合输出；_RW0_rmode_d0 未用。位索引 0..87 与 32'h0..0x57 逐一对应，未见错位或位宽裁剪。
- path: DCache/skidBufferConnect.sv
  review: 301 行单条目 skid buffer：occupied_state=0 且 in_valid 且 out_ready=0 时捕获全部 payload 并置 occupied_state；occupied_state=1
    时 out_valid=1、in_ready=0，out_ready 后清 state；io_out_valid=occupied_state|(~occupied_state&in_valid)，各 bits 按 occupied_state
    选缓存/直通；无复位 payload 但 occupied_state 复位 0 时不被选中。未发现丢失/重复握手；occupied_state=1 且 out_ready=1 时不接受新输入，吞吐降为隔拍但功能正确。
- path: DCache/sram_array_1p256x86m43s1h0l1b_dcsh_tag.sv
  review: 28 行 256×86 标签 SRAM 宏包装：仅把 RW0_addr/en/clk/wmode/wdata/wmask 传给 array_256x86；wmask 两位各自先与 RW0_wmode 相与，再以 {wmask_1,wmask_0}
    接阵列，并把 RW0_wmode&(|RW0_wmask) 作为阵列 wmode（阵列内部再与 wmode 相与，属重复门控但结果一致）。发现 mbist_dft_ram_bypass 与 mbist_dft_ram_bp_clken
    两个输入在模块内未被使用，也未传入 array_256x86，记录候选 S-SRAM-DFT-BYPASS-1。
- path: DCache/sram_array_1p256x88m1s1h0l1b_dcsh_dat.sv
  review: 288 行 256×88 数据 SRAM 宏包装：88 位 wmask 逐位与 RW0_wmode 相与后接 array_256x88，阵列 wmode 同样取 RW0_wmode&(|RW0_wmask)；其余 addr/en/clk/wdata
    直通，wdata/rdata 88-bit 对应。逐位检查 0..87 的 wmask 生成与拼接顺序正确；mbist_dft_ram_bypass / mbist_dft_ram_bp_clken 端口同样未被使用或传递（归入 S-SRAM-DFT-BYPASS-1）。
candidates:
- id: S-ARB5-ID-1
  source: DCache/Arbiter5_MainPipeReq.sv
  line: 189
  hypothesis: 仅第 4 路（atomics）请求有效时，io_out_bits_id 恒为 6'h0 而非 io_in_4_bits_id，可能丢失原子请求身份并导致响应 id 错误
  status: ruled-out
  evidence: '当前受验源码直接否定假设：Arbiter5_MainPipeReq.sv:1-94 的 io_in_4 端口组（58-66 行）不含 bits_id（仅 in_0/in_1/in_3 有 bits_id），184-189
    行在 in0..in3 均无效时因 ~in3_valid=1 输出 6''h0；MainPipe.sv:8878-8886 的 in_4 也只连接 cmd/vaddr/addr/word_idx/amo_data/amo_mask/amo_cmp，8913/8971
    的 arb id 不进入原子响应身份；MainPipe.sv:9073 明确原子响应 id = io_atomic_resp_bits_miss_0 ? 6''h0 : {5''h0, lrsc_valid}，与 Arbiter5 io_out_bits_id
    无连接。故不存在丢失 io_in_4_bits_id 导致响应 id 错误的路径。当前 full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_atomic_hit_swap_add_old_value_and_writeback
    与 test_atomic_miss_refill_alu_and_single_response 均 PASS（单次响应与旧值/写回比较通过）。适用范围仅排除该身份假设，不泛化为其余原子语义已证明。'
- id: S-BANK-LQIDX-1
  source: DCache/BankedDataArray.sv
  line: 1363
  hypothesis: lqIdx_flag 与 lqIdx_value 的比较表达式缺少括号，按 Verilog 优先级解析为 (flag1^flag2)^(value1>value2)，而非 {flag,value} 的最老顺序，可能在三
    lane bank 冲突时选错最老请求
  status: unconfirmed
  evidence: 当前源码确认表达式形式：BankedDataArray.sv:1363-1365 与 1387-1393 为 flag1 ^ flag2 ^ (value1 > value2)，未按 {flag,value} 拼接比较。当前
    full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_load_lane_independent 为 PASS，但其 LoadRequest.minimal
    将 lqIdx_flag=0/lqIdx_value=0（ut_project/transactions.py:155-157），三 lane lqIdx 全相同，未覆盖 flag 不同或 value 回绕组合；缺失证据为 LSU lqIdx_flag/value
    编码与回绕老新判定合同（design 规格合法输入域仅列字段，DC-R-004 冲突语义亦为 gap）。下一实验：owner 确认 lqIdx 编码/回绕合同后，构造两 lane 同 bank 不同 set、lqIdx_flag 不同且
    value 大小关系变化的合法 load 对，观察 io_lsu_load_N_s2_rr_bank_conflict、rr_bank_conflict_oldest 与响应顺序，分别对比拼接比较与当前异或表达式的独立预期。
- id: S-BANK-RESET-1
  source: DCache/BankedDataArray.sv
  line: 3766
  hypothesis: write_valid_reg、write_bank_mask_reg、write_data_reg 等写路径寄存器未在异步复位块清零，复位后首个周期可能残留 write_valid_reg=1 导致 wr_bank_conflict
    误置位并拉低 io_read_N_ready
  status: unconfirmed
  evidence: 当前源码确认：BankedDataArray.sv:3346-3766 的无复位 posedge 块写 write_valid_reg/write_bank_mask_reg/write_data_reg_*（3766
    行 write_valid_reg<=io_write_valid），5709-5778 的异步复位块只清零 wen_reg_REG_0..31；9541-9543 io_read_0/1/2_ready=~wr_bank_conflict_*，1405-1413
    以 write_valid_reg & write_bank_mask_reg 判冲突。当前 full results/20261226T021525Z-587d3352 的 tests/test_basic_api.py::test_reset_idle_and_first_load_after_reset
    为 PASS，但 _reset_and_settle 固定等待 RESET_SETTLE_CYCLES=260（ut_project/tests/test_scenario_templates.py:41,74-83），未覆盖复位释放后首拍读；缺失证据为复位期间在途写/复位跨越时钟沿的合法时序合同（DC-R-001
    open，S-RST-CANCEL gap）。下一实验：owner 确认复位取消/生效沿合同后，先使 io_write_valid=1 并分别构造复位跨/不跨 posedge 的合法序列，释放后首拍发 load，观察 io_read_N_ready、wr_bank_conflict
    与返回字节，区分残留 write_valid_reg=1 与正确清零。
- id: S-CMO-WFI-1
  source: DCache/CMOUnit.sv
  line: 81
  hypothesis: state==1 时 chanA_valid 被 ~io_wfi_wfiReq 组合门控，若请求等待 a_ready 期间拉高 wfiReq，A 通道 valid 会在未握手前撤销，可能违反 valid/ready
    保持约定并使请求悬挂
  status: unconfirmed
  evidence: 当前源码确认：CMOUnit.sv:80-81 chanA_valid=(state==1)&~io_wfi_wfiReq，state 仅在 86 行 chanA_ready&chanA_valid 时由 91 行进到
    2。当前 full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_wfi_safe_and_a_channel_masking（manifest
    标 UNCERTAIN）在 WaveInfo（waveforms/main/dut-20.fst，窗口 580..640）实测：t=611 io_wfi_wfiReq 变为 1，t=613 io_cmoOpReq_valid=1 时 wfiSafe=1，t=613..627
    wfiReq=1 期间 a0/a1_valid 均为 0，t=627 wfiReq 下降后 a0_valid=1，说明 A valid 确被 wfiReq 屏蔽并在撤销后恢复；但该节点同时记录 pending wfiSafe，合同未定。缺失证据：wfiReq
    门控合法性与 A 通道 valid/ready 保持/完成语义合同（DC-R-020 open，OBS-12，S-WFI gap）。下一实验：owner 确认 wfi/drain 合同后，在 state==1 且保持 io_req_chanA_ready=0
    时拉高再撤销 wfiReq，逐拍观察 a_valid/state/wfiSafe 与最终完成，对照合同判断是否允许未握手撤销 valid。
- id: S-CMO-NOPENDING-1
  source: DCache/CMOUnit.sv
  line: 116
  hypothesis: no_pending 仅在 state==1 且 A 握手成功时清零，请求接受时（state 0->1）未清零；若 wfiReq=1 使 chanA_valid 无法握手，wfiSafe 可在 CMO 仍 pending
    时寄存为 1
  status: unconfirmed
  evidence: 当前源码确认：CMOUnit.sv:105-117 在 io_req_ready_0（state==0）分支不更新 no_pending，仅 state!=0 分支按 _GEN/_GEN_3 更新（116 行），120
    行 io_wfi_wfiSafe_last_REG<=no_pending&io_wfi_wfiReq。当前 full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_wfi_safe_and_a_channel_masking（UNCERTAIN）WaveInfo（waveforms/main/dut-20.fst，窗口
    580..640）实测：t=613 io_cmoOpReq_valid=1/io_cmoOpReq_ready=0 且 io_wfi_wfiSafe=1，t=613..627 CMO pending 期间 wfiSafe 保持 1，t=627
    wfiReq=0 后 a0_valid=1，t=629 wfiSafe 才降为 0，支持 pending 时 wfiSafe=1 的候选观察。缺失证据：wfiSafe 语义/pending 定义与寄存拍位合同（DC-R-020 open，OBS-12，S-WFI
    gap）。下一实验：owner 确认 pending 定义与寄存拍位后，wfiReq=1 时接受 CMO 并保持 a_ready=0，逐拍记录 state/no_pending/wfiSafe，对照独立 pending 模型判断 wfiSafe
    是否误报。
- id: S-CMO-OPCODE-1
  source: DCache/CMOUnit.sv
  line: 166
  hypothesis: opcode 3..7 均映射为 4'h6，可能把未定义/非法 CMO 操作码静默当作 clean/inval 发出；且与历史文档 0xC/0xD/0xE 映射冲突
  status: unconfirmed
  evidence: '当前源码确认映射：CMOUnit.sv:166-167 为 req_opcode==3''h2 ? 4''hE : {3''h6, req_opcode==3''h1}，即 opcode 2→0xE、1→0x7、其余（含
    0 与 3..7）→0x6。当前 full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_cmo_basic_handshake_address_and_error_response
    为 PASS，但只发 opcode 0/1/2（测试 2091-2100 行），且测试自述 A opcode 映射为 OBS-07 gap、仅 print 未断言；未发 opcode 3..7。缺失证据：合法 CMO opcode 域与
    A 通道映射合同（OBS-07 冲突未消解，design 规格合法 CMO opcode 待 owner 确认）。下一实验：owner 确认 0..7 合法域与 L2 映射后，向 io_cmoOpReq 驱动边界 opcode 3..7
    并观察 A 通道 opcode/响应；若 3..7 非法则不作为正常功能反例。'
- id: S-CMO-ADDR-1
  source: DCache/CMOUnit.sv
  line: 168
  hypothesis: CMO A 通道地址截断为 req_address[47:0]，输入 address[63:48] 被忽略，高位非零请求可能静默别名
  status: unconfirmed
  evidence: 当前源码确认：CMOUnit.sv:168 assign io_req_chanA_bits_address=req_address[47:0]，而输入 io_req_bits_address 为 64-bit（52 行）。当前
    full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_cmo_basic_handshake_address_and_error_response
    为 PASS，使用地址 0x5000/0x5040/0x5080/0x50C0（高 16 位均为 0），断言 A 地址等于 address & 48'h 掩码，未覆盖 [63:48] 非零。缺失证据：输入 address[63:48]
    合法性/别名/响应合同（OBS-06 open，S-CMO-BASIC gap）。下一实验：owner 确认高位语义后，以 [63:48] 非零且满足确认对齐域的 CMO 请求观察 A 地址与 cmoOpResp，对照独立合同区分截断别名/应拒绝/应保留高位。
- id: S-DCACHE-FWD-RESET-1
  source: DCache/DCache.sv
  line: 21220
  hypothesis: forward_D 的 s1ReqValid/s2Resp_valid_REG/r_* 及 atomics/release 寄存输出位于无复位 posedge 块，复位释放后首拍可能残留有效响应或陈旧数据
  status: unconfirmed
  evidence: 当前源码确认：DCache.sv:21220 的 always @(posedge clock) 无 reset 分支，覆盖 s1ReqValid/s1ReqValid_1..5、io_lsu_forward_D_*_s2Resp_valid_REG/r_*、io_lsu_atomics_resp_*、missQueue
    main_pipe_resp 与 io_lsu_release_*（21228-21440）；异步复位块 13998-14270 未覆盖这些寄存器。当前 full results/20261226T021525Z-587d3352 的
    tests/test_basic_api.py::test_reset_idle_and_first_load_after_reset 为 PASS，但仅空闲复位并等待 260 拍，无在途 forward/atomics/release
    复位；S-FORWARD 场景在规格中 deferred（DC-R-018 open，OBS-08），S-RST-CANCEL 亦 gap。缺失证据：forward 触发/匹配合同与在途复位取消终态/生效沿合同。下一实验：owner 确认两项合同后，先发
    forward_D/atomics/release 请求使其在途再异步复位，释放后首拍检查 s2Resp_valid/atomics_resp_valid/release_valid 与残留数据，按独立终态合同判定。
- id: S-DCACHE-RELEASE-1
  source: DCache/DCache.sv
  line: 21438
  hypothesis: io_lsu_release_valid_REG 在每个 MainPipe wb 请求握手时置位，而非仅在写回地址命中 LR/SC locked block 时置位，可能向 LSU 输出与预留无关的 release
    事件
  status: unconfirmed
  evidence: 当前源码确认：DCache.sv:21194-21195 _io_lsu_release_bits_paddr_T=_wb_io_req_ready & _mainPipe_io_wb_valid，21438 io_lsu_release_valid_REG<=该
    fire，21439-21440 锁存 _mainPipe_io_wb_bits_addr；只有 21434-21437 mainPipe_io_invalid_resv_set_REG 额外比较 lrsc_locked_block_bits/valid。当前
    full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_evict_dirty_release_data_and_ack 为 PASS（测试只做
    load/refill、store hit 与第 5 行替换，未发 LR/SC）；WaveInfo（waveforms/main/dut-12.fst，窗口 0..849）实测 t=789..790 io_lsu_release_valid=1（单拍脉冲），t=791
    回 0，表明无预留测试中也产生 release 事件。缺失证据：io_lsu_release 与 LR/SC 预留的语义合同（OBS-05，S-ATOMIC-LRSC deferred，DC-R-012 open）。下一实验：owner
    确认 release 语义后，做无 LR/SC 预留的脏 victim 写回与带同 block LR 预留的写回成对对照，观察 release_valid/paddr 与 invalid_resv_set，按独立合同区分合法事件/误报。
- id: S-DCACHE-WAKEUP-1
  source: DCache/DCache.sv
  line: 25893
  hypothesis: loadWakeup valid 仅由 D 通道 opcode Grant/GrantData 与 d_valid 组合产生，未要求 d_ready 握手；D 通道背压时 wakeup 可能连续多拍重复有效
  status: unconfirmed
  evidence: 当前源码确认：DCache.sv:1990/2019 _grant_data_fire_T_3/7 仅为 opcode==4'h5，2135-2138 _GEN=opcode==4|5，25893-25898 loadWakeup_N_valid=_GEN_N
    & d_valid，未包含 d_ready。当前 full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_wakeup_load_d_event_and_mshrid（manifest
    标 UNCERTAIN）WaveInfo（waveforms/main/dut-25.fst，窗口 0..653）实测 t=541 与 t=543：auto_client_nodes_out_0_d_valid=1、d_ready=1
    且 io_lsu_loadWakeup_0_valid=1；测试未构造 D 通道背压。缺失证据：loadWakeup 触发条件、有效拍位与重复消费语义合同（DC-R-017 open，S-WAKEUP gap）。下一实验：owner 确认是否须按
    d_ready 握手触发后，保持 D GrantData valid=1 且 d_ready=0 多个周期，逐拍观察 loadWakeup_N_valid/mshrId 是否重复及后续消费者响应，与独立触发合同比较。
- id: S-DUP-TAG-SWEEP-1
  source: DCache/DuplicatedTagArray.sv
  line: 191
  hypothesis: read_0/1/2 的 io_read_ready 被丢弃且 DCache 对 ldu 的 tag_read_ready 仅取 ~mainPipe_tag_write_intend，复位后 256 拍 TagSRAMBank
    清扫期间 load 仍可被接受而 tag 读被阻塞，可能读到陈旧/未初始化 tag
  status: unconfirmed
  evidence: 当前源码确认：TagSRAMBank.sv:78-88 rst_cnt 复位后计数到 256（rst_cnt[8]），80 行 wen=~rst_cnt[8]|io_write_valid 在清扫期为 1，112 行 io_r_req_valid=~wen&io_read_valid
    被屏蔽，140 行 io_read_ready=~wen 清扫期为 0；DuplicatedTagArray.sv:191/272/353 将 array_0/1/2 的 io_read_ready 标 unused，TagArray.sv:87
    只导出 tag_arrays_1 ready；DCache.sv:23296 等 ldu_0/1/2 的 io_tag_read_ready=~mainPipe_tag_write_intend，不看 TagSRAMBank ready。当前
    full results/20261226T021525Z-587d3352 的 tests/test_basic_api.py::test_reset_idle_and_first_load_after_reset 为 PASS，但
    _reset_and_settle 等待 260 拍（超过 256 拍清扫），未覆盖清扫窗口内发 load。缺失证据：复位清扫/准入独立合同（DC-R-001 open，S-RST-CANCEL/S-RST-IDLE gap）。下一实验：owner
    确认清扫拍数与释放后准入窗口后，复位释放后立即于 256 拍内发合法 load，观察 req_ready、tag 读是否被抑制及响应字节/tag 值，对比独立期望区分读到陈旧 tag 或被正确拒绝。
- id: S-PREF-SRC-BYPASS-1
  source: DCache/L1PrefetchSourceArray.sv
  line: 9414
  hypothesis: read_way_bypass 仅检查 s1 写寄存器匹配，未包含 s0_way_wen 同拍写匹配，同拍写同 set 的 pf_source 不会旁路到读响应，可能返回旧 meta_prefetch
  status: unconfirmed
  evidence: 当前源码确认：L1PrefetchSourceArray.sv:9412-9435 的 read_way_bypass/read_way_bypass_1..3 只由 s1_way_wen_*_REG 与 s1_way_waddr_*_r
    构成；阵列更新 3270-3293 等仅从 s1 寄存器写入；对照 L1CohMetaArray.sv:4245-4248 同时含 s0_way_wen&idx 匹配。当前 full results/20261226T021525Z-587d3352
    的 tests/test_scenario_templates.py::test_prefetch_handshake_row_install_and_demand_load 为 PASS，但先完成 prefetch refill 后再发
    demand load（测试 1000-1035 行），不存在同拍读写；且 meta_prefetch 编码/拍位为 OBS-11 gap（测试仅记录 raw 值）。缺失证据：load 读与 prefetch source 写同拍同 set/way
    的合法时序与 meta_prefetch 期望合同（DC-R-008 inferred，OBS-11，S-PREFETCH gap）。下一实验：owner 确认同拍可见性/拍位合同后，构造同一拍 load 读与 prefetch source
    写同 set/way，观察 meta_prefetch 与内部 meta_array 值，对照新值旁路/旧值返回的独立预期。
- id: S-PREF-SRC-PRIO-1
  source: DCache/L1PrefetchSourceArray.sv
  line: 3270
  hypothesis: 端口 3（prefetch 安装 source）优先于端口 0..2（ldu 写 3'h1 清除），同拍同 set/way 时安装覆盖清除，可能保留预取标记
  status: unconfirmed
  evidence: 当前源码确认：L1PrefetchSourceArray.sv:3270-3275（及每个 set/way 同构项）if(s1_way_wen_..._3_REG & 地址匹配) meta<=s1_way_wdata;
    else if(端口0..2 任一匹配) meta<=3'h1，端口3 固定优先；DCache.sv:23005-23017 将端口 3 接 _mainPipe_io_prefetch_flag_write（tag 安装）而端口 0..2
    接 _ldu_*_io_prefetch_flag_write（demand 命中清除），源码未排除同拍同 set/way 并发。当前 full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_prefetch_handshake_row_install_and_demand_load
    为 PASS，但安装与 demand 命中分拍（先 refill 再 demand），未覆盖安装/清除同拍。缺失证据：预取安装与清除同拍语义合同（DC-R-008 inferred，OBS-11，S-PREFETCH gap）。下一实验：owner
    确认优先级合同后，同拍发起 prefetch 安装（MainPipe tag write）与 demand 清除（LoadPipe）到同 set/way，观察后续 meta_prefetch，对照安装优先/清除优先独立模型。
- id: S-FLAG-BYPASS-1
  source: DCache/L1FlagMetaArray.sv
  line: 11545
  hypothesis: L1FlagMetaArray 读输出无写旁路，仅按寄存索引查 meta_array；与 s0 写同拍的读看不到当拍写，可能返回旧 access flag
  status: unconfirmed
  evidence: 当前源码确认：L1FlagMetaArray.sv:11545-11552 io_resp_3/4_* 直接按寄存索引 io_resp_*_r 从 _GEN/_GEN_0..2 选 meta_array，无写旁路；写逻辑
    3200-... 使用 s1 写寄存器，s0_way_wen 在 9345-9378 捕获为 s1；同拍 s0 写不进入阵列也不经旁路。当前 full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_store_hit_mask_update_and_load_readback
    与 test_prefetch_handshake_row_install_and_demand_load 为 PASS，但未比较同拍读写 access flag 时序。缺失证据：access flag 读写同拍可见性/时序合同（DC-R-008
    inferred，OBS-11，S-PREFETCH gap；access flag 用于 pf_useless 语义 OBS-15/DC-R-021 亦 open）。下一实验：owner 确认同拍读写/可见拍位合同后，同拍对同 set
    发 access flag 写与读，观察 io_resp_3/4 与 pf_useless 判定，对比旁路新值/旧值独立预期。
- id: S-MON-CONF-1
  source: DCache/L1PrefetchMonitor.sv
  line: 111
  hypothesis: enable 与 confidence 使用完全相同的更新条件与复位值，二者仅在 back_off_reset(0x186A0) 与 conf_reset(0x30D40) 不同阈值下短暂分化，confidence
    可能不独立反映置信度判据
  status: unconfirmed
  evidence: 当前源码确认：L1PrefetchMonitor.sv:98-113 复位 enable=confidence=1，111-113 两寄存器更新式相同（trigger_late_miss?~trigger_disable&_X_T:~_GEN&_X_T），仅
    _enable_T=back_off_reset|enable（95 行，阈值 back_off_cnt==18'h186A0，87 行）与 _confidence_T=conf_reset|confidence（96 行，阈值 low_conf_cnt==19'h30D40，88
    行）不同；L1PrefetchMonitor_1.sv 同构。当前 full results/20261226T021525Z-587d3352 没有驱动足够预取统计达到 0x186A0/0x30D40 阈值或断言 pf_ctrl 语义的节点；tests/test_scenario_templates.py::test_sideband_idle_nonx_no_spurious_events（UNCERTAIN）仅核对非
    X/无伪事件。缺失证据：pf_ctrl enable/confidence 独立语义合同（DC-R-021 open，OBS-15，S-L2HINT deferred）。下一实验：owner 确认 pf_ctrl 合同后，用合法预取/统计激励使
    enable 关闭，分别记录 enable 与 confidence 恢复拍数及阈值分化行为，对照独立置信度/恢复模型。
- id: S-LOADPIPE-PADDR-1
  source: DCache/LoadPipe.sv
  line: 550
  hypothesis: s2_grow_perm_btot 的 tag 匹配使用 io_lsu_s1_paddr_dup_lsu[47:12]，而 s1 命中判定及其余 tag 比较使用 io_lsu_s1_paddr_dup_dcache[47:12]；两个独立输入若不一致，BtoT
    grow 权限可在命中判定为未命中的 paddr 上置位，导致 isBtoT/权限状态错误
  status: unconfirmed
  evidence: 当前源码确认：LoadPipe.sv:234-245 的 s1_tag_match_way_dup_dc 用 io_lsu_s1_paddr_dup_dcache[47:12] 比较 tag，520 行 s2_paddr<=paddr_dup_dcache，776
    行 spec_query paddr 也用 paddr_dup_dcache；548-556 行 s2_grow_perm_btot 却用 io_lsu_s1_paddr_dup_lsu[47:12] 重做 tag 比较；DCache.sv:23259-23260
    将两字段作为独立顶层输入。当前 full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_load_lane_independent
    与 test_load_basic_miss_refill_and_replay 为 PASS，但 LoadRequest.minimal（transactions.py:158-159）令两字段相等，未覆盖不一致输入。缺失证据：paddr_dup_lsu
    与 paddr_dup_dcache 相等/合法性合同（design 规格合法输入域 110 行明确重复地址字段关系 open）。下一实验：owner 确认两副本约束后（若允许不等则给出合法域），构造 paddr_dup_lsu!=paddr_dup_dcache
    的合法 load，观察 s2_grow_perm_btot/isBtoT 与 miss 请求，对照独立命中/权限预期。
- id: S-MTRACK-S0-EVENT-1
  source: DCache/MissTrack.sv
  line: 571
  hypothesis: s0Matches 只与既有 entries 比较，不含同拍 insert 的 install/load s2 事件；若 load s0 的 vline 与同拍事件相同，则事件在时钟沿才写入表，但 s1Resident
    基于旧表计算为 0，下一拍 io_spec 误报为 speculative miss
  status: unconfirmed
  evidence: 当前源码确认：MissTrack.sv:571-602 s0Matches_0..15 仅比较 entries_i_valid & entries_i_src_vline==io_loads_0_s0_vaddr[49:6]；1087-1112
    s1Resident 由旧 s0Matches 组合寄存；1351-1397 insert 的 events_*（install 与 load s2）只在 clock 沿写入 entries（1075-1082 等），未并入同拍 s0Matches。当前
    full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_load_conflict_same_line_or_bank（UNCERTAIN）同拍发两
    lane 同 line load，但未断言 s0 与同拍 install/s2 事件同 vline 的 io_spec，且 S-SPEC 合同 open（DC-R-019，OBS-10），S-LOAD-CONFLICT 冲突仲裁亦 gap。缺失证据：speculative
    miss/io_spec 与 spec_query 的独立合同（DC-R-019 open，OBS-10）。下一实验：owner 提供 spec fabric 合同后，构造合法同拍 load s0 与 install/load s2 事件同
    vline，通过 WaveInfo 观察 mtrack s1Resident/io_spec 脉冲与 entries 更新，对照独立 resident 判定判断是否误报。
- id: S-LAT-BYPASS-1
  source: DCache/L1RefillLatencyArray.sv
  line: 9340
  hypothesis: 读旁路 read_way_bypass_12..15 仅检查 s1 写寄存器（s0 写的延迟一拍副本），未包含同拍 s0 写匹配；同拍对同 set/way 发起读与 latency 写时读到旧 latency
  status: unconfirmed
  evidence: 当前源码确认：L1RefillLatencyArray.sv:9340-9363 read_way_bypass_12..15 仅由 s1_way_wen_*_REG/s1_way_waddr_*_r 构成；9380-9454
    把 s0_way_wen/addr（含 write_3 latency）寄存为 s1；阵列写入 3200-... 从 s1 寄存器执行，同拍 s0 写不旁路；对照 L1CohMetaArray.sv:4245-4248 有 s0 旁路。当前
    full results/20261226T021525Z-587d3352 无同拍 MainPipe meta 读与 latency 写的节点；test_miss_load_acquire_grantdata_two_beats 等
    PASS 仅覆盖正常 miss/refill 读回。缺失证据：latency 读写同拍/额外观测拍位合同（DC-R-008 inferred，OBS-11，S-PREFETCH gap）。下一实验：owner 确认同拍可见性与 extra_meta_resp
    latency 期望后，同拍对同 set/way 触发 MainPipe meta 读与 MainPipe latency 写，观察 extra_meta_resp latency 返回旧值/新值，对照独立预期。
- id: S-MBIST-TAG-RANGE-1
  source: DCache/MbistPipeDcacheTag.sv
  line: 207
  hypothesis: mbist_req 指向非 0x20..0x27 的 mbist_array 且 mbist_all=0 时 activated=0，地址/使能不被捕获且不驱动任何 SRAM re/we，但 reqReg 仍跟随 mbist_req、mbist_ack=reqReg，向控制器返回成功
    ack 而无实际访问
  status: out-of-domain
  evidence: 独立依据：ut_project/docs/spec/verification/DCache.md 的 S-DFT-OOD（DC-R-023，661-668 行）明确 MBIST/DFT 功能模式与 SRAM bore 协议属
    wrapper/DFT/SRAM 基础设施、由 owner 承接，本层仅提供合法 idle tie-off 并核对非 X；ut_project/docs/spec/design/DCache.md OBS-14（138 行）同样将 bore/DFT
    合同记为待确认/出域，DC-R-023 basis=open（472-479 行）。本候选仅在 mbist_req/mbist_array 路径由 DFT/MBIST 控制器驱动，不属于 DCache 功能 UT 合法激励域。承接范围/owner：wrapper/DFT/SRAM
    owner；关闭条件：owner 提供 MBIST array 合法域与 ack/访问合同并在 DFT 层验证。当前 full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_perf_bore_idle_tieoff_nonx_no_spurious（UNCERTAIN）仅核对
    idle tie-off/非 X，未驱动 MBIST。
- id: S-MQ-PF0-1
  source: DCache/MissQueue.sv
  line: 2361
  hypothesis: MissQueue 的 mainpipeIsPrefetch 与 MissEntry 的 input_req_is_prefetch 均排除 source==3 & pf_source==0，而 Arbiter5_MainPipeReq
    对 prefetch 输入固定 source=3 且 MainPipe s2_isPrefetch 只看 s2_req_source==3；外部 io_prefetch_req 携带 pf_source_value=0 时，MainPipe
    按预取统计/命中处理，MissQueue/MissEntry 却按 demand 处理，prefetch 标志、access/user_reqSource 及统计不一致
  status: unconfirmed
  evidence: 当前源码确认：MissQueue.sv:2356-2364 mainpipeIsPrefetch=source>2 & ~(source==3 & pf_source==0)；MissEntry.sv:1095-1098
    input_req_is_prefetch 同式排除；Arbiter5_MainPipeReq.sv:127-132/176-181 对 in_2 固定 source=4'h3 并透传 io_in_2_bits_pf_source；MainPipe.sv:1618-1619
    s2_isPrefetch=~replace&~probe&~miss&source==3。当前 full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_prefetch_handshake_row_install_and_demand_load
    为 PASS，但 pf_source_value=2（测试 993 行），未覆盖 0。缺失证据：pf_source_value=0 是否合法及编码语义合同（OBS-11 open，S-PREFETCH gap；历史派生文档仅称 0=NULL
    且非独立来源）。下一实验：owner 确认 0..7 合法域后，若 0 合法则 io_prefetch_req_valid 带 pf_source_value=0 且冷 miss，观察 MissEntry prefetch_occupied、io_main_pipe_req_bits_access/user_reqSource
    与统计；若 0 非法则记录为出域，不作为正常激励。
- id: S-MQ-PF-READY-1
  source: DCache/MissQueue.sv
  line: 3031
  hypothesis: io_queryMQ_0_ready_0 对 mainpipeIsPrefetch 直接置 ready，绕过 _can_allocate_vec_0_T_50/_io_queryMQ_0_ready_T_1 与 allocValid_0
    的 prefetch 占用上限；当队列满或已有≥14 个 prefetch_occupied 时 ready=1 但 allocFire_0=0，预取请求被静默丢弃且无背压/记录
  status: unconfirmed
  evidence: 当前源码确认：MissQueue.sv:3029-3032 io_queryMQ_0_ready_0 含 mainpipeIsPrefetch 项直接为真；2750-2790 allocValid_0 仍受 _allocValid_0_T/free
    slot/alloc_order 与 prefetch_occupied<64'hE（2788 行）限制；3848 allocFire_0=ready_0&allocValid_0；8265-8266 parallel_pipe_regs_0_alloc/merge=ready_0&allocValid_0/mergeValid_0，故
    ready=1 时若无 alloc/merge 则请求不被写入条目。当前 full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_misspool_sources_unique_and_capacity_recovery（UNCERTAIN）发
    21 行 demand miss 记录 source 账本/raw pool，不覆盖 queryMQ_0 预取满路径。缺失证据：miss/prefetch 池满阈值与阻塞/静默丢弃合同（DC-R-024 inferred，S-MISSPOOL
    gap；G-PREFETCH 资源满 gap）。下一实验：owner 确认满阈值与期望后，填满 16 MissEntry 或 14 个 prefetch_occupied 后发起 queryMQ_0 prefetch，观察 ready/allocFire/entry
    数/后续 refill，对照独立期望区分允许丢弃或应背压。
- id: S-MAINPIPE-ACCESS-PF-1
  source: DCache/MainPipe.sv
  line: 10119
  hypothesis: MainPipe 对外部预取请求（source==3、miss=0）命中时 io_access_flag_write_valid 未排除 source==3，且 flag=~s3_req_miss|s3_req_access=1，会把预取命中写成
    access=1；LoadPipe 的预取命中不写 access flag，两者对 accessArray/io_replinfo_pf_useless 的语义不一致，可能把预取自身命中当 demand 访问
  status: unconfirmed
  evidence: 当前源码确认：MainPipe.sv:10115-10119 io_access_flag_write_valid=s3_normal_fire & ~s3_req_probe & ~s3_req_replace & ~s3_amo_uec
    & ~s3_terminal_tag_uec（未排除 source==3/s2_isPrefetch），bits_flag=~s3_req_miss|s3_req_access；1618-1619 s2_isPrefetch=~replace&~probe&~miss&source==3；Arbiter5_MainPipeReq.sv:132
    对预取输入 source=3；LoadPipe.sv:371-374/814-815 对 instrtype==3 预取命中排除在 access_flag 写之外；DCache.sv:23191-23196 用 accessArray
    resp_4 生成 pf_useless。当前 full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_prefetch_handshake_row_install_and_demand_load
    为 PASS，但只做 prefetch 安装+demand load，未触发 MainPipe source=3 命中后读 accessArray。缺失证据：预取命中的 access flag/pf_useless 语义合同（DC-R-008
    inferred，OBS-11，S-PREFETCH/S-L2HINT gap）。下一实验：owner 确认预取命中是否计 access 后，构造 MainPipe prefetch 命中并读取 accessArray resp_4/触发淘汰，与
    LoadPipe prefetch 命中成对比较 pf_useless 与 access 值。
- id: S-ARB4-EVICT-READY-1
  source: DCache/RRArbiter4_EccEvictReq.sv
  line: 140
  hypothesis: RRArbiter4_EccEvictReq 只对输入0输出 ready，输入1..3（ldu_0..2 的 tag/data evict 请求）没有 ready；LDUPipe 的 tag_evict/data_evict
    valid 是 s2 单拍脉冲且不保持，当 ProbeQueue 的 EccEvictEntry 忙（out_ready=0）或另一输入获轮询优先时，ldu 的 ECC evict 请求会静默丢失，错误行未被驱逐
  status: unconfirmed
  evidence: 当前源码确认：RRArbiter4_EccEvictReq.sv:46-78 端口仅 io_in_0_ready，140-141 仅赋值 io_in_0_ready；输入 1..3 无 ready 返回。LoadPipe.sv:871-887
    tag_evict_valid/data_evict_valid 组合自 s2_valid/s3_valid 且按周期变化；ProbeQueue 的 EccEvictEntry 仅 state==0 ready。当前 full results/20261226T021525Z-587d3352
    所有节点均未注入 ECC（S-ECC 在 verification 规格 deferred：无公开合法 ECC 注入路径/配置合同，DC-R-014 inferred），因此该路径未动态覆盖。缺失证据：合法 ECC 注入/纠错合同与 ECC
    evict 完成义务（S-ECC gap，DC-R-014；design 合法输入域无公开注入）。下一实验：owner 提供合法 ECC 注入方式与期望后，先令 ProbeQueue tagEvict EccEvictEntry 处于非
    idle 或让另一路获优先，再发带 tag/data CE 的合法 load，观察 evict 请求是否被接受/丢失及错误行是否最终驱逐。
- id: S-PFMON-CLEAR-1
  source: DCache/PrefetcherMonitor.sv
  line: 171
  hypothesis: PrefetcherMonitor 的 clear_flag_1/2 会无条件把 loadinfo_1/2_hit_pf_in_cache 寄存清零，但 DCache 生成 clear_flag 时只比较 ldu 的
    prefetch_flag_write_bits_idx/way_en 而不看对应 valid；当 ldu_0/1 空闲但其 s3 idx/way_en 残留值碰巧与有效命中者相同，会误清真实 prefetch 命中事件，导致 hit_pf_in_cache_cnt
    漏计
  status: unconfirmed
  evidence: 当前源码确认：PrefetcherMonitor.sv:171-190 io_clear_flag_1/2 无条件将 Stream/Stride 两套 loadinfo_1/2_hit_pf_in_cache 清 0；DCache.sv:23198-23205
    io_clear_flag_1/2 仅比较 ldu_1/2 与 ldu_0/1 的 _io_prefetch_flag_write_bits_idx/way_en，无 valid 项；LoadPipe.sv:824-842 的 prefetch_flag_write_bits_idx/way_en
    组合自 s3_vaddr/s3_tag_match_way（s3 寄存器在 s2_valid 时更新，空闲保留旧值）。当前 full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_prefetch_handshake_row_install_and_demand_load
    为 PASS，但只用 lane0，未覆盖 ldu_0 残留 idx/way_en 与 ldu_1 有效命中同 set/way。缺失证据：prefetch 命中统计与 clear_flag 独立语义合同（DC-R-008 inferred，OBS-11，S-PREFETCH
    gap；预取统计语义 OBS-15/DC-R-021 open）。下一实验：owner 确认语义后，先让 ldu_0 完成一次留下 s3 idx/way_en 残值，再令 ldu_1 发生同 set/way 有效 prefetch 命中，观察
    clear_flag_1、hit_pf_in_cache 计数及 pf_ctrl，对照独立命中计数模型。
- id: S-PFMON-LOADINFO-1
  source: DCache/PrefetcherMonitor.sv
  line: 260
  hypothesis: PrefetcherMonitor 把两个监控器的 loadinfo_0/1/2_pf_source 全部硬连 3'h0，而 L1PrefetchMonitor/_1 的 total_prefetch_cnt 与 pf_late_in_cache_cnt
    输入均需 pf_source==3/2 才计入；LoadPipe 三路的 io_prefetch_stat_total_prefetch/pf_late_in_cache 因此永远被过滤掉，预取监控只统计 MainPipe 路径，容易把
    LoadPipe prefetch 统计丢失
  status: unconfirmed
  evidence: 当前源码确认：PrefetcherMonitor.sv:260/265/270（StreamMonitor）与 288/293/298（StrideMonitor）将 loadinfo_0/1/2_pf_source 硬连
    3'h0；L1PrefetchMonitor.sv:89-91/119-134 的 total_prefetch_cnt/pf_late_in_cache_cnt 以 loadinfo_pf_source==3'h3 过滤，L1PrefetchMonitor_1.sv
    对应为 3'h2；LoadPipe.sv:889-890 输出 io_prefetch_stat_total_prefetch/pf_late_in_cache。当前 full results/20261226T021525Z-587d3352
    的 tests/test_scenario_templates.py::test_prefetch_handshake_row_install_and_demand_load 为 PASS 但未检查 pf_ctrl/统计；test_sideband_idle_nonx_no_spurious_events（UNCERTAIN）仅查非
    X。缺失证据：loadinfo pf_source 预期值与预取统计/pf_ctrl 映射合同（DC-R-021 open，OBS-15，S-L2HINT deferred；S-PREFETCH gap）。下一实验：owner 确认 LoadPipe
    三路统计是否应计入及 pf_ctrl 语义后，经 LoadPipe 发 instrtype=3 预取 miss/hit，观察内部 loadinfo pf_source、total/late 计数与 io_pf_ctrl_* 输出，对照独立统计模型。
- id: S-SRAM-ADDR-1
  source: DCache/SRAMTemplate_246.sv
  line: 144
  hypothesis: SRAMTemplate_246/248/250/254 中 bore addr 与 bore addr_rd 都从 MbistPipe 引出，但包装内 mbistBd_addr 被声明后未使用，RW0_addr 在
    mbistBd_ack=1 时恒选择 mbistBd_addr_rd[7:0]，不区分读/写；若 MBIST 控制器为写操作驱动 mbist_addr 而 addr_rd 不同，写操作会落到错误地址
  status: out-of-domain
  evidence: 独立依据：ut_project/docs/spec/verification/DCache.md S-DFT-OOD（DC-R-023，661-668 行）规定 MBIST/DFT 模式与 SRAM bore 协议属 wrapper/DFT/SRAM
    基础设施、由 owner 承接，本层仅提供合法 idle tie-off/非 X；design 规格 OBS-14（138 行）列 bore/DFT 合同未提供/出域，DC-R-023 basis=open（472-479 行）。该候选仅涉及
    mbistBd_ack/mbistBd_addr 的 MBIST 地址选择路径，功能模式下 MBIST idle 不触发；承接 owner=wrapper/DFT/SRAM；关闭条件=owner 给出 MBIST 读写地址/ack 合同并在
    DFT 层验证。当前 full results/20261226T021525Z-587d3352 的 test_perf_bore_idle_tieoff_nonx_no_spurious（UNCERTAIN）只核对 idle tie-off/非
    X，未驱动 MBIST。
- id: S-MAINPIPE-WBQ-CONFLICT-1
  source: DCache/WritebackQueue.sv
  line: 394
  hypothesis: WritebackQueue 的 block 冲突检查用 48-bit 全地址等值比较 entries 的 block_addr_bits（由 MainPipe io_wb_bits_addr={s3_tag,s3_req_vaddr[11:6],6'h0}
    行对齐生成），而 MainPipe 的 io_wbq_conflict_check_bits 直接取 s2_req_addr 未屏蔽低 6 位；store/atomic 请求若 paddr[5:0] 非零，同一 cache line 的
    miss 请求不会与已有 WritebackEntry 冲突，可能在写回/释放同一行期间接受新的 miss 请求并破坏一致性
  status: unconfirmed
  evidence: 当前源码确认：WritebackQueue.sv:393-411 将 entries_0..17 的 io_block_addr_bits 与 io_req_bits_addr 做 48-bit 等值比较；MainPipe.sv:9046-9047
    io_wbq_conflict_check_bits=s2_req_addr（未屏蔽低 6 位），而 9118 io_wb_bits_addr={s3_tag,s3_req_vaddr[11:6],6'h0} 行对齐；LoadPipe.sv:859-860
    的 conflict bits 已用 {s2_paddr[47:6],6'h0} 对齐。当前 full results/20261226T021525Z-587d3352 的 tests/test_scenario_templates.py::test_evict_block_blocks_same_block_miss_until_ack
    为 PASS，但测试地址均行对齐，未覆盖 store/atomic addr[5:0] 非零；design 规格合法输入域未确认 store/atomic 对齐约束（StoreRequest.minimal 仅保守要求 64B 行对齐，transactions.py:199-203；原子对齐
    open）。缺失证据：store/atomic 地址低 6 位合法域与 block 冲突合同（DC-R-010 inferred，S-EVICT-BLOCK gap）。下一实验：owner 确认地址对齐合同后，在 WritebackEntry
    持有行 X 时发 store/atomic 到 X 且 paddr[5:0] 非零（若合法），观察 io_block_miss_req、io_wbq_conflict_check_bits 与是否接受第二笔 miss/A 事务，对照独立
    block 冲突预期。
- id: S-SRAM-DFT-BYPASS-1
  source: DCache/sram_array_1p256x88m1s1h0l1b_dcsh_dat.sv
  line: 190
  hypothesis: sram_array_1p256x88m1s1h0l1b_dcsh_dat 与 sram_array_1p256x86m43s1h0l1b_dcsh_tag 的 mbist_dft_ram_bypass / mbist_dft_ram_bp_clken
    输入在模块内完全未使用也未传给 array_256x88/array_256x86；SRAMTemplate 传来的 ram_bypass/bp_clken 不会改变阵列读路径或时钟使能，若 MBIST/DFT 合同要求 bypass
    模式返回旁路数据或门控时钟，则该功能在行为模型中缺失
  status: out-of-domain
  evidence: 独立依据：ut_project/docs/spec/verification/DCache.md S-DFT-OOD（DC-R-023，661-668 行）将 MBIST/DFT 模式与 SRAM bore 协议划为 wrapper/DFT/SRAM
    基础设施并由 owner 承接，本层仅合法 idle tie-off/非 X；design 规格 OBS-14（138 行）列 bore/DFT 合同未提供/出域，DC-R-023 basis=open（472-479 行）。候选的 mbist_dft_ram_bypass/mbist_dft_ram_bp_clken
    仅属 DFT 旁路/门控引脚，无公开功能合同与合法激励域；承接 owner=wrapper/DFT/SRAM；关闭条件=owner 给出 bypass/bp_clken 行为合同并在 DFT 层验证。当前 full results/20261226T021525Z-587d3352
    的 test_perf_bore_idle_tieoff_nonx_no_spurious（UNCERTAIN）只核对 idle tie-off/非 X。
```

## 后续实验

本阶段已对 28 个候选逐项完成动态复核，依据当前签名 full `results/20261226T021525Z-587d3352`（full_selection=true，34 节点：25 PASS / 8 UNCERTAIN / 1 FAIL；唯一 FAIL 为 S-ERR-REFILL 的 `tests/test_scenario_templates.py::test_err_refill_d_denied_corrupt_error_propagation`，保留 BUG-001-CASE-001 unconfirmed，未修改其原始判定）、源码逐行核对及 WaveInfo 对当前 full 波形的只读观察。

处置统计：1 个 `ruled-out`（S-ARB5-ID-1：当前源码的 in_4 无 bits_id 端口且原子响应 id 来自 lrsc_valid，直接否定身份丢失假设）；3 个 `out-of-domain`（S-MBIST-TAG-RANGE-1、S-SRAM-ADDR-1、S-SRAM-DFT-BYPASS-1：依 verification 规格 S-DFT-OOD 与 design 规格 OBS-14/DC-R-023，归 wrapper/DFT/SRAM owner）；其余 24 个保持 `unconfirmed`，逐项写明当前 run/nodeid 的实测观察或源码事实、缺失合同与下一实验。本阶段没有把任何候选标为 `rtl`：derive 模式下没有 confirmed requirement，不能以源码表象或 inferred/open 合同宣称根因确认。

已登记的定向 WaveInfo 观察（均来自当前 full 原件，不另报 rtl）：test_wfi_safe_and_a_channel_masking（dut-20.fst，窗口 580..640）显示 wfiReq 拉高期间 A valid 被屏蔽且 pending 时 wfiSafe=1；test_evict_dirty_release_data_and_ack（dut-12.fst，窗口 0..849）显示无 LR/SC 预留的写回路径在 t=789..790 产生 io_lsu_release_valid=1；test_wakeup_load_d_event_and_mshrid（dut-25.fst，窗口 0..653）显示 d_valid=1/d_ready=1 时 loadWakeup_0_valid=1，但未覆盖 d_ready=0 背压。

后续工作：不新增全量仿真、不修改 RTL/测试期望/覆盖目标。逐项下一实验与关闭条件已记录在各候选 evidence：先由 owner 确认缺失合同（DC-R-001 复位准入/取消、DC-R-004 lqIdx 与冲突、DC-R-008/OBS-11 预取编码/同拍读写、DC-R-012/OBS-05 release 语义、DC-R-014/OBS-09 错误编码与 S-ECC 注入、DC-R-017 wakeup 触发拍、DC-R-018/OBS-08 forward、DC-R-019/OBS-10 spec fabric、DC-R-020/OBS-12 wfi、DC-R-021/OBS-15 pf_ctrl、DC-R-023/OBS-14 DFT/MBIST、DC-R-024 miss/prefetch 池满），再以合法激励、独立判据和完成义务执行定向比较并更新对应 status；在合同与当前 run 根因证据齐备前，unconfirmed/out-of-domain 不得改写为 rtl 或硬件通过。
