
# DCacheWrapper static_review

## 逐源与待确认事项

本轮对照 `ut_project/docs/spec/design/DCacheWrapper.md` 与真实 RTL（`UTProject(action="inspect")` 盘点 64 份 RTL：62 份 `.sv` + 2 份 `.scala`）逐文件审阅控制、状态、位宽与时序。已核对 wrapper 对外 857 端口（437 输入 + 420 输出）与 857 条 DCache 实例连接（779 identity + 36 spec fabric 改名 + 42 perf 内部 wire），无重复或悬空；wrapper 唯一自有逻辑是 42 组两级 perf 寄存器且无 reset。阶段 16 对 9 个候选完成动态复核：复用当前签名全量 `results/20261225T165609Z-16630d09`（57 nodeid：55 PASS / 2 FAIL）及其中已录制波形（`dut-1.fst` 的 S-RESET-IDLE、`dut-33.fst` 的 S-PREFETCH-HINT-LEVEL、`dut-34.fst` 的 S-WFI-PATH）与相关 nodeid 逐项核对；S-PFM-REG-1 被实际波形反证为 `ruled-out`，其余 8 项保持 `unconfirmed`（逐项写明已核对原件、缺失 owner 合同/独立要求与下一实验）。本轮未新增定向仿真，未改动测试、规格或 RTL，当前全量签名不变；不声称已确认 RTL 缺陷，R-BASELINE-CONFLICT、perf 复位/延迟、WFI、CMO 地址域、SRAM/bore 合同等 open 项未由 owner 确认，不作为独立正确性依据。

```yaml
kind: static_review
dut: "DCacheWrapper"
sources:
- path: DCacheWrapper/AMOALU.sv
  review: 114 行纯组合 AMO 运算单元（5 位 cmd、64 位 lhs/rhs、8 位 mask）：mask 计数决定 1/2/4/8 字节粒度，wmask 按字节展开；cmd 0x8 加法、0x9/0xA 逻辑 XOR、0xA/0xB
    AND、0xC/0xD 有符号、0xE/0xF 比较与最小/最大，结果再按 wmask 合并。无 always/寄存器，无状态与时序路径；位宽一致，未发现控制或状态候选。
- path: DCacheWrapper/Arbiter16_MainPipeReq.sv
  review: 757 行纯组合 16 路固定优先级仲裁（in0 最高）：ready 按前缀 valid 逐级屏蔽（io_in_k_ready = ~(|in_0..k-1_valid) & io_out_ready），out_valid
    为全部 valid 或，bits 由三级 mux 选出；无寄存器/复位，因此无轮转公平保证。候选 S-ARB16-STARVE-1。
- path: DCacheWrapper/Arbiter1_L1BankedDataWriteReq.sv
  review: 108 行纯组合 1:1 直通（68 端口、34 条 assign）：valid/addr/way_en/wmask 与 32 个 data 分片全部直连 io_in_0→io_out，无状态、无位宽裁剪。
- path: DCacheWrapper/Arbiter1_L1BankedDataWriteReqCtrl.sv
  review: 15 行纯组合直通 valid/way_en[3:0]/addr[47:0]，无状态与复位。
- path: DCacheWrapper/Arbiter1_TagWriteReq.sv
  review: 18 行纯组合直通 valid/idx[7:0]/way_en[3:0]/tag[35:0]，无状态。
- path: DCacheWrapper/Arbiter2_ProbeResp.sv
  review: 19 行组合 2 路仲裁：in0 固定优先，in1 仅在 in0 无效时 ready；out_valid=in0|in1，id 按 in0 优先 mux；无寄存器。
- path: DCacheWrapper/Arbiter5_MainPipeReq.sv
  review: 191 行组合 5 路固定优先级仲裁（in0 最高）；未选中源的 source/cmd/id 使用常量默认编码（in2 source=3/cmd=2，in3 source=1/cmd=1，其余 source=2/cmd=4，id
    默认 0），非选中字段被常量填充；无寄存器/复位。
- path: DCacheWrapper/BankedDataArray.sv
  review: 9712 行、563 端口：实例化多组 DataSRAMBank（32 bank × 4 way 路由）。写请求在 always @(posedge clock) 捕获 write_bank_mask 与 write_data_reg_*（无复位分支）；读路径按
    way_addr 选择 raw_data 并经 ECC detect/correct 与 delayed 标志输出；wen_reg 管线带异步复位；另有 bank_conflict_slow/rr_bank_conflict 输出与 bore
    MBIST 端口。
- path: DCacheWrapper/CMOUnit.sv
  review: 176 行 4 状态 FSM（0 idle→1 A 请求→2 等 D→3 LSQ 响应）。请求时锁存 opcode/address/channel=address[6]；A 通道 opcode 映射为 opcode==2?4'hE:{3'h6,opcode==1}，address
    输出 req_address[47:0]；D 的 denied/corrupt 锁存到 resp；no_pending 在 A 接受时清 0，wfiSafe 由 no_pending&wfiReq 寄存输出。候选 S-CMO-ADDR-1
    与 S-CMO-WFI-1。
- path: DCacheWrapper/ClockGate.sv
  review: 16 行低电平锁存型 ICG：always_latch 在 !CK 时 EN=TE|E，Q=CK&EN；无复位，属标准时钟门控原语。
- path: DCacheWrapper/CounterFilter.sv
  review: 846 行：15 项 idx/way 历史与 valids，异步复位清空 entries/valids；3 个查询口并行比较并 OR 输出命中；last3CycleAlloc_REG/_1/_2 为 3 拍无复位移位寄存器（608-612
    行），复位后前 3 拍内容未定义。候选 S-CF-NORST-1。
- path: DCacheWrapper/DCache.sv
  review: 26083 行顶层：实例化 bankedDataArray、metaArray(L1Coh)、errorArray、prefetchArray、latencyArray、accessArray、tagArray(DuplicatedTagArray)、prefetcherMonitor、counterFilter、3×LoadPipe(ldu_0..)、mainPipe、missQueue、probeQueue、wb(WritebackQueue)、tagEvictArb、tag_write_arb、dataWriteArb、dataWriteArb_dup、misstrack、missReadyGen；4
    个 always 块，异步复位，未发现 assert/TODO。双 L2 通道与 wrapper 857 端口对应，控制/位宽按子块逐项核对。
- path: DCacheWrapper/DCacheEccCorrect.sv
  review: 264 行：tag_0..3 与 tagErrorMask 在 io_tagEnable 时寄存（异步复位清 0）；correctedTag=tag^mask；32 个 16 位数据分片组合 XOR 纠错；无状态候选。
- path: DCacheWrapper/DCacheEccDetect.sv
  review: 43 行组合 SECDED 检测：22 位编码（16 数据+6 校验）生成 5 位 syndrome；correctable=valid&parity&~syndrome，uncorrectable=valid&parity&|syndrome；errorMask
    仅 correctable 时非零。errorMask 表达式含 io_encoded[15:0] 自 XOR（冗余但等价）；无状态。
- path: DCacheWrapper/DCacheEccDetect_160.sv
  review: 47 行组合 SECDED 检测：43 位编码（36 数据+7 校验）生成 6 位 syndrome；errorMask 36 位，仅 correctable 时非零；无状态。
- path: DCacheWrapper/DCacheWrapper.scala
  review: 1943 行 Chisel 源：DCacheParameters（numMemChannels=2、channelSelByAddr=true 按 block 地址低位选通道）、DCacheIO、SpecMissFabricIO（3
    candidate Decoupled + 3 resolve Valid，无 committed 输入）、DCacheImp 子模块接线与 42 perf 事件；DCacheWrapperImp 在 1936 行 io <> dcache.module.io
    直连并 generatePerfEvent。无 Uncache/仲裁逻辑，与设计规格边界一致；旧文档 861 端口/cacheCtrlOpt/committed 属基线差异（R-BASELINE-CONFLICT）。
- path: DCacheWrapper/DCacheWrapper.sv
  review: 2123 行；实测 857 端口（437 输入+420 输出）与 857 条 DCache 实例连接（779 identity+36 spec fabric 改名+42 perf 内部 wire），无重复/悬空；唯一自有逻辑是
    1032-1117 行 42 组 6 位两级 posedge clock 寄存器（无 reset 分支），输出在 2080-2121 行赋值。端口与改名与规格逐项一致。候选 S-PERF-RST-1。
- path: DCacheWrapper/DataSRAMBank.sv
  review: 72 行：实例化 SRAMTemplate_246，将 88 位读数据切成 4×22 位 way 输出；写数据 {4{io_w_data}}、bitmask 按 4 个 22 位 way_en 展开；bore/SRAM sideband
    直连。无自有状态。
- path: DCacheWrapper/DataSRAMBank_2.sv
  review: 72 行，与 DataSRAMBank 同构，仅实例化 SRAMTemplate_248 且 bore_array 宽度 [1:0]；逻辑无差异。
- path: DCacheWrapper/DataSRAMBank_4.sv
  review: 72 行，与 DataSRAMBank 同构，仅实例化 SRAMTemplate_250 且 bore_array 宽度 [2:0]；逻辑无差异。
- path: DCacheWrapper/DataSRAMBank_8.sv
  review: 72 行，与 DataSRAMBank 同构，仅实例化 SRAMTemplate_254 且 bore_array 宽度 [3:0]；逻辑无差异。
- path: DCacheWrapper/DataSRAMBank_16.sv
  review: 72 行，与 DataSRAMBank 同构，仅实例化 SRAMTemplate_262 且 bore_array 宽度 [4:0]；逻辑无差异。
- path: DCacheWrapper/DuplicatedTagArray.sv
  review: 592 行：4 个 TagArray 实例（array_0..3）提供 4 读端口，各含 2 个 TagSRAMBank；mbistPl 为 MbistPipeDcacheTag；8 组 boreChildrenBd 直连子
    SRAM；ack/outdata 由 mbistPl 输出直连。无自有 always 块。
- path: DCacheWrapper/EccEvictEntry.sv
  review: 141 行 4 状态 FSM（0 idle→1 pipe req→2 wait done→req_probe?3 done:0）；锁存 addr/vaddr/way_en/clean_only/probe/probe_id；pipe
    请求地址低 6 位清零、id={3'h0,probe_id}；done_resp id=probe_id。reset 只清 state；数据寄存器无复位但在 req 接受时写入。
- path: DCacheWrapper/EccEvictEntry_1.sv
  review: 141 行，与 EccEvictEntry.sv 逐行相同（仅模块名带 _1）。
- path: DCacheWrapper/L1CohMetaArray.sv
  review: 7597 行：256 set×4 way×2 位 coh_state 寄存器阵列（1024 个）；异步复位全清 0；4 写端口×4 way+4 读端口，含 s0/s1 写地址匹配 bypass；输出按 io_resp_*_r
    与 _GEN 选择。无候选。
- path: DCacheWrapper/L1ErrorMetaArray.sv
  review: 14910 行：256×4×(tl_denied,tl_corrupt) 共 2048 位寄存器；异步复位全清；4 读端口（每口 4 way×2 位）与 4 写端口，带 s0/s1 bypass；输出 32 条 assign。无候选。
- path: DCacheWrapper/L1FlagMetaArray.sv
  review: 11554 行：256×4×1 位 access/flag 阵列（1024 位）；异步复位全清；4 写端口×4 way、5 读端口（resp_0..4）带 bypass 与输出 mux。无候选。
- path: DCacheWrapper/L1PrefetchMonitor.sv
  review: 210 行：9 个寄存器（enable/confidence 初值 1，各计数器初值 0），异步复位；validity_reset=(hit_pf_in_cache_cnt+pf_useless_cnt)==0x3E8，pf_source
    匹配 3'h3；组合计算 enable/confidence 更新。
- path: DCacheWrapper/L1PrefetchMonitor_1.sv
  review: 210 行，与 L1PrefetchMonitor 仅 12 行差异：validity_reset 阈值 0x320、pf_source 匹配 3'h2（StrideMonitor 参数化）；其余控制/位宽/时序一致。
- path: DCacheWrapper/L1PrefetchSourceArray.sv
  review: 11882 行：256×4×3 位 prefetch source 阵列（1024×3 位）；异步复位全清 0；4 写端口、5 读端口，s1 写地址 bypass，输出 io_resp=_r?bypass:_GEN[idx]；与
    L1PrefetchMonitor 的 3 位 source 匹配。
- path: DCacheWrapper/L1RefillLatencyArray.sv
  review: 11578 行：256×4×16 位 refill latency 阵列（1024×16）；异步复位全清 0；4 写端口、4 读端口，s1 bypass；输出 4 组 resp。
- path: DCacheWrapper/LoadPipe.sv
  review: 922 行：s1/s2 两级 load 流水，异步复位 s1_valid/s2_valid/s2_valid_dup；s1 锁存 req 字段、bank_oh 由 128b/normal mask 与 vaddr[5:1]
    计算；4 个 DCacheEccDetect_160 做 tag ECC；tag/meta/data 读、hit/miss/handled/kill 与 s1/s2 输出字段；无 assert/TODO。
- path: DCacheWrapper/MainPipe.sv
  review: 10841 行：实例化 DCacheEccCorrect、Arbiter5_MainPipeReq、4×DCacheEccDetect_160、AMOALU；4 个 always 块，s1/s2 流水寄存器异步复位清 0；处理
    store/atomic/refill 写回、tag/data/meta 写请求、probe/evict、ECC 检测纠错与 miss 请求；无 assert/TODO。
- path: DCacheWrapper/MbistClockGateCell.sv
  review: 19 行：实例化 ClockGate，TE=dft_cgen，E=mbist_req?(mbist_readen|mbist_writeen):E；仅时钟门控路由。
- path: DCacheWrapper/MbistPipeDCacheData.sv
  review: 897 行：MBIST 数据管道，寄存器 arrayReg[4:0]/req/all/wen/be[87:0]/addr[8:0]/dataIn[87:0]/ren/addrRd，异步复位清 0；activated 时按 mbist
    输入采样；322 条 assign 将请求/数据/be/addr 路由到 5 组 bank 并回读 rdata。
- path: DCacheWrapper/MbistPipeDcacheTag.sv
  review: 333 行：MBIST tag 管道，arrayReg[5:0]/be[1:0]/dataIn[85:0]/addr[8:0]，异步复位清 0；82 条 assign 路由到 8 组 tag SRAM bank 并回读。
- path: DCacheWrapper/MemBlock.scala
  review: 1638 行：MemBlockInlined 在 330-331 行平级实例化 DCacheWrapper 与 Uncache，并在 MemBlock 层完成 uncache/ICache buffer/仲裁/CSR 接线；含
    fenceFlush/atomicsFlush/cmoFlush 互斥等 assert（不在 wrapper 内）。确认 DCacheWrapper 不含 Uncache 仲裁逻辑。
- path: DCacheWrapper/MissEntry.sv
  review: 1512 行：MSHR 条目状态机（acquire/grantack/refill/mainpipe/l2hint），异步复位清控制位；store merge 在 714-1034 行：alloc 加载 refill_and_store_data_*，merge
    时按新 store_mask 选新数据并与 grant 数据/旧数据合并，req_store_mask 按位 OR（729 行）。已知 MQ-STORE-MERGE-DATA-PENDING 位于该 store merge 路径，列候选
    S-MERGE-STORE-1 待动态复核。
- path: DCacheWrapper/MissQueue.sv
  review: 14655 行：16 个 MissEntry 实例 entries_0..15、CMOUnit cmo_unit、Arbiter16_MainPipeReq main_pipe_req_arb；4 个 always 块，异步复位清
    parallel_pipe_regs 等；负责 miss alloc/merge、refill、release、probe 冲突与 CMO 路由；无 assert/TODO。
- path: DCacheWrapper/MissReadyGen.sv
  review: 195 行纯组合 4 路直通：io_in_i_ready=io_queryMQ_i_ready，queryMQ_i_req.valid/bits=in_i.valid/bits；各通道字段集合与端口一致（in0 含 pf_source/full_overwrite/word_idx/amo/store
    字段）。无状态/复位。
- path: DCacheWrapper/MissTrack.sv
  review: 1402 行：16 项 MissTrack 表项（valid/idx/src_vline/way_index），异步复位全清；insert 使用 RRArbiter4_MissTrackEntry；含 spec miss 查询与
    owner/invalidate 逻辑；2 个 always 块，无 assert/TODO。
- path: DCacheWrapper/PrefetcherMonitor.sv
  review: 312 行：实例化 L1PrefetchMonitor StreamMonitor 与 L1PrefetchMonitor_1 StrideMonitor；输出 prefetch_info 寄存器组在 always @(posedge
    clock)（114 行）采样，无复位分支（随机初始化）；组合汇总两 monitor 的 loadinfo/maininfo。候选 S-PFM-REG-1。
- path: DCacheWrapper/ProbeEntry.sv
  review: 150 行 3 状态 FSM（0 idle→1 等待/发起 pipe req→2 等待 resp）；replaying 标志在 resp replay 时置位；io_pipe_req_valid 受 ~io_pipe_req_valid_REG
    与 (~replaying|retry_ready) 控制；lrsc_locked_block 匹配结果寄存到 io_pipe_req_valid_REG；block_addr_valid=|state。
- path: DCacheWrapper/ProbeQueue.sv
  review: 728 行：8 个 ProbeEntry entries_0..7、EccEvictEntry tagEvict/dataEvict、RRArbiter10_MainPipeReq pipe_req_arb、Arbiter2_ProbeResp
    evictRespArb；selected_req_valid 异步复位清 0，其余请求字段寄存器无复位；resvsetProbeBlock 跟踪 lrsc 锁块；输出 perfValidCount。
- path: DCacheWrapper/RRArbiter10_MainPipeReq.sv
  review: 446 行：10 路轮转仲裁，lastGrant[3:0] 无复位（随机初始化）；chosen_choice 按 lastGrant 掩码选最高优先级，越界索引由 in_0 字段填充；in8/in9 为 evict 请求，probe_param
    强制 2、probe_need_data 强制 1；ready/valid 组合输出。
- path: DCacheWrapper/RRArbiter4_EccEvictReq.sv
  review: 150 行：4 路轮转仲裁，lastGrant[1:0] 无复位；仅在 io_out_ready&out_valid 时更新；仅 in0 带 probe/probe_id，in1..3 的 probe/probe_id 强制
    0；clean_only in0..3 直通。
- path: DCacheWrapper/RRArbiter4_MissTrackEntry.sv
  review: 122 行：4 路轮转仲裁，lastGrant[1:0] 无复位；io_out_valid=valid[chosen]，bits 用 4 选 1 mux；无 ready 输出（下游总接受）。
- path: DCacheWrapper/SRAMTemplate_246.sv
  review: 158 行：256×88 单口 SRAM 模板+MBIST bore。io_r_req_ready=~io_w_req_valid；rckEn/wckEn 按 mbist ack 切换；finalRamWen=wckEn&~ram_hold；respReg
    异步复位，rdataReg 无复位；array 实例读写地址/掩码/数据选择；bore rdata 来自 rdataReg。
- path: DCacheWrapper/SRAMTemplate_248.sv
  review: 158 行，与 SRAMTemplate_246 仅模块名与 boreChildrenBd_bore_array 宽度（2 位）不同；逻辑与 256×88 SRAM 一致。
- path: DCacheWrapper/SRAMTemplate_250.sv
  review: 158 行，与 SRAMTemplate_246 仅模块名与 boreChildrenBd_bore_array 宽度（3 位）不同；逻辑与 256×88 SRAM 一致。
- path: DCacheWrapper/SRAMTemplate_254.sv
  review: 158 行，与 SRAMTemplate_246 仅模块名与 boreChildrenBd_bore_array 宽度（4 位）不同；逻辑与 256×88 SRAM 一致。
- path: DCacheWrapper/SRAMTemplate_262.sv
  review: 158 行，与 SRAMTemplate_246 仅模块名与 boreChildrenBd_bore_array 宽度（5 位）不同；逻辑与 256×88 SRAM 一致。
- path: DCacheWrapper/SRAMTemplate_278.sv
  review: 159 行：256×43×2（双 way）tag SRAM 模板，实例化 sram_array_1p256x86m43s1h0l1b_dcsh_tag 与 array_256x86；写 waymask[1:0] 映射到两路
    43 位；输出 r_resp_data_0/1 两路；MBIST bore 与 SRAM 模板同上。
- path: DCacheWrapper/TagArray.sv
  review: 116 行：2 个 TagSRAMBank（tag_arrays_0/1）各管 2 way，way_en 拆 [1:0]/[3:2]；io_read_ready 只接 tag_arrays_1（bank0 的 ready 悬空），两
    bank 内部逻辑相同；8 组 bore 直连。
- path: DCacheWrapper/TagSRAMBank.sv
  review: 142 行：9 位 rst_cnt 复位后从 0 计到 256（rst_cnt[8]=1 停止），期间 wen=1 且 wdata=0，对 set 0..255 双 way 写 0 完成 256 拍清扫；io_read_ready=~wen（清扫期间为
    0）；之后外部 write_valid 生效。候选 S-TAGSCRUB-1。
- path: DCacheWrapper/WritebackEntry.sv
  review: 206 行：3 状态 FSM（0 idle→1 release→2 等 grant），remain/remain_dup_0/1 记录 2 beat，异步复位清 state/remain/s_data_override/r_counter；data
    512 位在 ~s_data_override&(req_hasData|REG) 时锁存；Release opcode={1'b1,voluntary,hasData}，source={1'b0,io_id}，data 按 remain_dup_0[0]
    选低/高 256 位；paddr_dup_1/2 同值。
- path: DCacheWrapper/WritebackEntry_15.sv
  review: 206 行，与 WritebackEntry 仅 io_id 为 6 位且 source 直接输出 io_id（不补零）不同。
- path: DCacheWrapper/WritebackQueue.sv
  review: 2232 行：18 个 WritebackEntry entries_0..17；always @(posedge clock)（764 行）锁存 req_data_data 与 perfValidCount，无复位分支；always
    @(posedge clock or posedge reset)（811 行）清 beatsLeft/state_0..17 等；组合生成 release 请求与 C 通道选择。
- path: DCacheWrapper/array_256x86.sv
  review: 106 行：256×86 存储数组（2 个 43 位写掩码），地址/模式寄存器在 RW0_clk 上采样，RW0_rdata 由已寄存地址异步读出；无复位（SRAM 语义），初始内容仅 RANDOMIZE_MEM_INIT。
- path: DCacheWrapper/array_256x88.sv
  review: 278 行：256×88 存储数组，88 位逐位写掩码；地址/模式寄存器在 RW0_clk 采样，rdata 异步读出；无复位（SRAM 语义）。
- path: DCacheWrapper/skidBufferConnect.sv
  review: 301 行：1 项 skid buffer。occupied_state 异步复位清 0；io_in_ready=~occupied_state；输出在 occupied_state 时选数据缓冲、否则直通输入；当 ~io_out_ready
    且输入有效时把全部 25 个字段锁存到 occupied_dataBuffer_*（无复位）；valid=occupied|~occupied&in_valid。
- path: DCacheWrapper/sram_array_1p256x86m43s1h0l1b_dcsh_tag.sv
  review: 28 行：包装 array_256x86；wmask={wmode&wmask[1], wmode&wmask[0]}；mbist_dft_ram_bypass 与 mbist_dft_ram_bp_clken 端口未在模块内使用。候选
    S-SRAM-DFT-1。
- path: DCacheWrapper/sram_array_1p256x88m1s1h0l1b_dcsh_dat.sv
  review: 288 行：包装 array_256x88，88 位 wmask=wmode&wmask；mbist_dft_ram_bypass/bp_clken 端口未使用。候选 S-SRAM-DFT-1。
candidates:
- id: S-CMO-ADDR-1
  source: DCacheWrapper/CMOUnit.sv
  line: 168
  hypothesis: CMO 请求的 64 位 address 在 A 通道被截断为 req_address[47:0]，地址位 [63:48] 被静默丢弃；若合法 CMO 地址超出 48 位物理域，会命中错误缓存行/块。
  status: unconfirmed
  evidence: 已核对源码 CMOUnit.sv:52,74,126,168：io_req_bits_address 为 64 位并在请求接受时锁存 req_address，A 通道输出仅取 req_address[47:0]。当前签名全量
    results/20261225T165609Z-16630d09 的 S-CMO-NORMAL（tests/test_api_functional.py::test_api_cmo_request_response_flow，PASS）仅发送
    address=0x1000，S-CMO-DENIED-CORRUPT（tests/test_case_templates.py::test_template_s_cmo_denied_corrupt，PASS）仅发送 0xB000/0xB080，均小于
    2^48，且测试 expected 使用 address & ((1<<48)-1) 掩码，未验证 address[63:48]!=0 的合法域与期望行为。缺失证据：设计 owner 对 CMO 64 位 address 合法域及高位约定的独立合同（R-ADDR-DOMAIN/O-PADDR-48
    仍 open）；未运行高位地址实验。下一实验：owner 确认高位地址合法性与期望后，经 io_cmoOpReq 发送 address[63:48]!=0 的请求，同拍观察 A 通道 address/opcode 与后续 C/D 行为并对照独立地址域模型。
- id: S-CMO-WFI-1
  source: DCacheWrapper/CMOUnit.sv
  line: 120
  hypothesis: io_wfi_wfiSafe 由 no_pending & io_wfi_wfiReq 寄存 1 拍生成，仅在 wfiReq=1 时可能为 1；若消费者期望 wfiSafe 表示缓存空闲且不依赖 wfiReq 或要求同拍组合，则永远不成立/延迟
    1 拍。
  status: unconfirmed
  evidence: 已核对源码 CMOUnit.sv:77,99,116,120,173：no_pending 复位为 1、A 接受时清 0、D 完成时恢复；io_wfi_wfiSafe 由 io_wfi_wfiSafe_last_REG
    寄存输出，D 输入为 no_pending & io_wfi_wfiReq。复用当前全量 S-WFI-PATH（tests/test_case_templates.py::test_template_s_wfi_path，PASS，波形
    results/20261225T165609Z-16630d09/waveforms/main/dut-34.fst，窗口 613..627）：t=615 clock=1 时 wfiReq=1、wfiSafe=0；t=617 时 wfiReq=1、wfiSafe=1；t=625
    时 wfiReq=0、wfiSafe=1；t=627 时 wfiReq=0、wfiSafe=0，实测为 1 拍寄存且仅在 wfiReq=1 时置 1，与该静态假设一致；现有测试只断言 wfiSafe∈{0,1} 且保持期间稳定，未定义语义期望。缺失证据：owner
    对 wfiReq/wfiSafe 语义与安全判定窗口的独立合同（R-WFI-PATH basis inferred/open）；未在有在途 CMO（no_pending=0）时观察 wfiReq=1。下一实验：owner 确认组合/寄存及是否依赖
    wfiReq 后，构造在途 CMO 请求并采样 wfiSafe 与 CMO/流水空闲状态。
- id: S-PERF-RST-1
  source: DCacheWrapper/DCacheWrapper.sv
  line: 1032
  hypothesis: wrapper 42 组 perf 两级寄存器无 reset 分支（仅随机初始化），reset 断言时 io_perf_* 不会立即清零，需等待内部源经 2 拍传播；若设计承诺复位后立即为 0，则违背。
  status: unconfirmed
  evidence: 已核对源码 DCacheWrapper.sv:1032-1117 与 2080-2121：42 组 6 位两级 posedge clock 寄存器无 reset 分支，仅 initial RANDOMIZE_REG_INIT
    赋值。复用当前全量 S-RESET-IDLE（tests/test_api_functional.py::test_api_reset_idle_invariants，PASS，波形 results/20261225T165609Z-16630d09/waveforms/main/dut-1.fst，窗口
    0..14）：reset 在 t=1..4 断言，io_perf_0..5 在 t=1 为 101000/010101/010001/001111/100010/000110（非零），t=3 为 111110/111110/001011/001011/100011/011110，reset
    释放后 t=7 才变为 000001/000001/000001/000000/000000/000001，t=11 全 000000，实测复位断言不会立即清零、需等待源值经两级传播。缺失证据：owner 对复位值承诺与 42 路 perf
    事件语义的独立合同（R-PERF-LATENCY basis open）；未逐通道采样全部 42 路及事件触发窗口。下一实验：owner 确认复位值合同后，对 42 路逐拍采样复位断言/释放与合法 perf 事件并对比独立事件模型。
- id: S-CF-NORST-1
  source: DCacheWrapper/CounterFilter.sv
  line: 608
  hypothesis: last3CycleAlloc_REG/_1/_2 为 3 拍无复位流水，复位释放后前 3 拍内容未定义，可能污染预取过滤/分配历史输出。
  status: unconfirmed
  evidence: 已核对源码 CounterFilter.sv:146-148,235-253,500-574,605,608-612,681-684：last3CycleAlloc_REG/_1/_2 为 2 位×3 级无复位 posedge
    流水（仅 RANDOMIZE_REG_INIT），last3CycleAlloc 复位清 0 后每拍取 last3CycleAlloc_REG_2，并在复位释放后前 3 拍参与 valids_0..14 与 deqPtrExt 更新；CounterFilter
    输出未导出为 wrapper 公开端口。复用当前全量 S-RESET-IDLE（tests/test_api_functional.py::test_api_reset_idle_invariants，PASS）仅在释放后 4 拍检查公开空闲不变量（A/C/E
    valid=0、l1Miss=0），未在复位释放后前 3 拍发起预取/查询，也未观察内部过滤历史。缺失证据：复位后未初始化流水的独立要求与可观察判据；未运行复位释放后立即查询实验。下一实验：复位释放后 0..3 拍内发起合法预取/load
    查询并对照独立过滤模型，观察是否受随机历史影响；同时请 owner 确认 CounterFilter 流水复位语义。
- id: S-PFM-REG-1
  source: DCacheWrapper/PrefetcherMonitor.sv
  line: 114
  hypothesis: prefetch_info 输出寄存器组（always @(posedge clock)）无复位分支，复位后直到首次采样前输出为未定义/随机值。
  status: ruled-out
  evidence: 原假设在合法复位序列下被当前全量反证：S-PREFETCH-HINT-LEVEL（tests/test_case_templates.py::test_template_s_prefetch_hint_level，PASS，波形
    results/20261225T165609Z-16630d09/waveforms/main/dut-33.fst，窗口 0..20）显示 reset 在 t=1..4 断言并伴随时钟沿，t=1 起 io_pf_ctrl_0/1_enable/confidence
    全部为 1（源 L1PrefetchMonitor.sv:98-102 将 enable/confidence 异步复位为 1，无复位 prefetch_info 寄存器在首个 posedge 采样到确定值），t=2..19 保持 1；仅
    t=0（reset=0 且首个时钟沿前）为 Verilator 随机初值（pf_ctrl_0 enable=1/conf=0、pf_ctrl_1 enable=0/conf=1）。适用范围内无复位后随机/未定义输出。残余：若 owner
    另行要求复位断言后无时钟沿也须立即清零，则属未确认的复位值合同（R-PREFETCH-HINT 语义 open），不是原假设。
- id: S-TAGSCRUB-1
  source: DCacheWrapper/TagSRAMBank.sv
  line: 80
  hypothesis: 复位清扫期间（rst_cnt<256）wen 恒为 1 且 wdata=0，外部 io_write_valid 被忽略、io_read_ready=0；若清扫完成前有合法写请求会被静默丢弃。
  status: unconfirmed
  evidence: 已核对源码 TagSRAMBank.sv:78-88,112-120,140：rst_cnt 复位为 0 后计至 256（rst_cnt[8]=1 停止），rst_cnt<256 时 wen=~(rst_cnt[8])|io_write_valid=1、写地址取
    rst_cnt[7:0]、wdata=0、waymask=2'h3、io_r_req_valid=~wen&io_read_valid=0、io_read_ready=~wen=0，期间外部 io_write_valid 被忽略且读不可用。当前全量
    S-RESET-IDLE（tests/test_api_functional.py::test_api_reset_idle_invariants，PASS）在释放后 4 拍仅检查公开空闲不变量，未在清扫期发起 tag 写；S-PERF-STRUCT/S-CLOCK-RESET
    仅静态结构。缺失证据：owner 对清扫周期数、复位生效沿及清扫期请求合法性的独立确认（R-RESET-SCRUB-IDLE basis open；S-RESET-SCRUB-FIRST-LOAD deferred）。下一实验：owner
    确认清扫窗口后，在复位释放后 0..255 拍内发起合法 tag 写/读并检查后续读回与响应，记录实际丢失/阻塞窗口。
- id: S-MERGE-STORE-1
  source: DCacheWrapper/MissEntry.sv
  line: 796
  hypothesis: 同一 cache line 第二笔部分 store 在 merge 时按新 store_mask 选择新数据并与旧/grant 数据合并，merge 与 grant/refill 同拍或部分字节组合下可能丢失字节（既有文档已知
    MQ-STORE-MERGE-DATA-PENDING）。
  status: unconfirmed
  evidence: 已核对源码 MissEntry.sv:299-649,714-1034：store miss alloc 时加载 512 位 refill_and_store_data_0..31（761-794），merge 时按新
    store_mask 选新数据并与 refill_and_store_data_update_N（按旧 req_store_mask 与 grant 数据合并）组合（795-1020），无 merge 时 grant 更新（1021-1086），req_store_mask
    在 729 行按位 OR；merge 与 grant 同拍/两拍 refill 的字节选择是候选风险点。当前全量 S-STORE-MERGE-PARTIAL（tests/test_case_templates.py::test_template_s_store_merge_partial，PASS，run
    results/20261225T165609Z-16630d09）先 _fill_line 预热 0x9000 再以 _store_hit 发两笔命中 store（测试 2157-2186 行并断言无 A acquire），只覆盖命中路径字节合并，未触发
    MissEntry store-miss merge；S-STORE-MISS-REPLAY（tests/test_api_functional.py::test_api_store_response_identity，PASS）仅发单笔冷
    store 且未送 D refill/读回。缺失证据：MissEntry 合并路径的动态字节比较（merge 在 grant 前/同拍及两拍 refill 对齐）。下一实验：对冷 line 先发第一笔部分 store 触发 A Acquire，在
    D grant 前发第二笔同 line 部分 store 触发 merge，覆盖 merge 与 grant 同拍/错拍，再送合法 D refill 并 load 读回按独立字节行模型比较，保留任何 FAIL。
- id: S-SRAM-DFT-1
  source: DCacheWrapper/sram_array_1p256x86m43s1h0l1b_dcsh_tag.sv
  line: 3
  hypothesis: sram_array 叶模块的 mbist_dft_ram_bypass 与 mbist_dft_ram_bp_clken 输入未被引用，SRAM 宏 bypass/clken sideband 合同在该叶模块未实现；合法激励需
    DFT/MBIST 控制，可能属宏模型占位。
  status: unconfirmed
  evidence: 已核对源码 sram_array_1p256x86m43s1h0l1b_dcsh_tag.sv:2-27 与 sram_array_1p256x88m1s1h0l1b_dcsh_dat.sv:2-30：两个叶模块声明 mbist_dft_ram_bypass/mbist_dft_ram_bp_clken
    输入但在模块体中未被引用，仅使用 RW0_* 驱动 array_256x86/array_256x88；SRAMTemplate_278.sv:139-141 将 io_broadcast_ram_bypass/bp_clken 连接到该叶模块。当前全量
    S-BORE-SRAM-STRUCT（tests/test_case_templates.py::test_template_s_bore_sram_struct，PASS）仅核对 wrapper 302 个 bore/SRAM 端口静态直连与方向位宽，不覆盖宏内部
    bypass/clken 行为。缺失证据：owner 的 SRAM 宏 sideband/DFT bypass 时序合同与合法 MBIST/DFT 激励定义（R-BORE-SRAM/O-BORE-SRAM basis open；S-BORE-SRAM-DYNAMIC
    deferred）。下一实验：owner 提供 bypass/bp_clken 合同后，在合法 DFT/MBIST 控制下观察读写/bypass 时序并对照宏合同；在此之前不能判定为缺陷或出域。
- id: S-ARB16-STARVE-1
  source: DCacheWrapper/Arbiter16_MainPipeReq.sv
  line: 291
  hypothesis: 16 路固定优先级仲裁（in0 最高，无轮转状态）；低号入口持续 valid 时高号入口可能长期得不到 ready，导致 MissEntry 饥饿。
  status: unconfirmed
  evidence: 已核对源码 Arbiter16_MainPipeReq.sv:277-307：in0..in15 的 ready 由前缀 valid 逐级屏蔽（in0 最高、in15 最低），out_valid 为全部 valid 或，模块无寄存器/轮转状态；因此低号入口持续
    valid 时高号入口可能长期无 ready。当前全量没有驱动多入口并发持续请求的节点（S-LOAD-MISS-REFILL/S-STORE-MISS-REPLAY 等为单笔或少量并发，不构成 16 路竞争）；设计/验证规格 R-* 中未定义
    MainPipeReq 仲裁公平性要求或等待上界。缺失证据：owner 对固定优先级是否允许及最大等待/公平性合同；未运行多入口并发持续请求实验。下一实验：在 owner 确认公平性要求后，合法构造 in0/in1 持续有效并同时置 in15
    请求，统计各入口授权等待与超时，再对照独立仲裁合同。
```

## 后续实验

9 个候选的逐项结论与下一实验已写入上方 candidates 的 evidence：S-PFM-REG-1 在合法复位序列（reset 在 t=1..4 断言并伴随时钟沿）下由 `results/20261225T165609Z-16630d09/waveforms/main/dut-33.fst` 的 t=1..19 输出全 1 反证为 `ruled-out`，残余的无时钟立即清零要求仍属 open 合同；其余 8 项因缺少 owner 合同/独立要求或未执行对应定向实验保持 `unconfirmed`。后续按各候选 evidence 所列下一实验，在 owner 确认地址域、WFI 语义、perf 复位值/事件、CounterFilter 流水复位、清扫窗口、SRAM bypass/clken 合同、MainPipeReq 公平性后，构造合法激励与独立判据定向复核；在取得当前原生运行、精确 nodeid 与失败波形/判据前不转为 `rtl`，也不以换标签消除残余。

