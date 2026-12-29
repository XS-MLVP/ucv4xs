# slice3 设计规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `Slice_3` · [来源与回归证据](../../../manifest/slice3.json)

新增 A 通道 echo_isKeyword 输入。通过当前实例的 SinkA 原生信号检查 valid 和关键字的四种组合及撤销，期望空闲时清零、有效时按输入传递。保留原目录、仲裁、数据和回压场景。此局部检查不能推导跨切片一致性。

## 历史合同与证据范围（task-43）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 范围、版本与输入盘点

本规格针对单元验证 DUT `dut:l2/slice3`，RTL 顶层为 `Slice_3`（`ucv.json` 登记 `top: Slice_3`、`export_name: Slice_3Dut`）。
RTL 来源为 XiangShan node009 提交 `5c80ed989e73627875fc0d7ff03516daee0aec84` 的 staged RTL，全部位于 `inputs/rtl/`
（85 个 `.sv` 文件，共 69,600 物理行，见 `COVERAGE-POLICY.json`）。

本次资料模式为 `derive`：`UTProject(action="inspect")` 返回 `documents: {}`，没有任何独立规格、协议或微架构文档；
`testbenches/slice3/` 中的 README、`env.py`、`transactions.py` 只是套件脚手架，不作为需求或预期来源。
因此本规格所有要求均标为 `inferred`（由 RTL 及端口形状推导的候选行为），关键规则未定处标为 `open`；不存在可标 `confirmed` 的条目。
需求确认前，任何仅靠 `inferred` 预期得到的 PASS 都只是候选一致性结论，不等同于硬件通过验收。

输入盘点结果保存在 `ut_project/results/input_inventory.json`（由 `UTProject(action="inspect")` 生成，保持原样）：

- DUT 映射：`slice3` → 顶层 `Slice_3`，测试入口 `tests`，环境 `env/__init__.py`，设计与验证规格路径有效。
- 构建配方：`ucagent-ut.yaml` 的 `runtime_options.ut_native_build_recipe` 指定 `source_file: inputs/rtl/Slice_3.sv`、
  `top: Slice_3`、`jobs: 2`、`timing: false`、`build_timeout: 3600`、`rtl_defines: []`、`include_dirs: []`；
  `filelist` 列出其余 84 个 RTL 文件，与 `inputs/rtl/` 的 85 个文件一一对应。
- 无 `outside_review_files` / `outside_review_count`（当前盘点未登记审阅范围外构建依赖），构建输入完整。
- 清单未包含 PDF / 纯文档资料，故本阶段不做逐行原文映射。

## 参数与版本

RTL 由 CIRCT firtool-1.149.0 生成，全部 85 个文件均不含 `parameter` 或 `localparam` 声明，配置由生成时硬编码决定。
从端口与子模块位宽可推断的实际配置（`inferred`，非独立参数表）：

| 项 | 推断值 | 依据 |
| --- | --- | --- |
| 地址 | 48 bit 输入 `io_in_a/c_bits_address[47:0]`；slice 内部分为 tag[47:18]（30）、set[17:8]（10）、off[5:0]（6），bits[7:6] 在内部任务中不承载；TXREQ 以固定 `io_sliceId=2'h3` 回填为 `{addr[45:6], 2'h3, addr[5:0]}`；`io_error_bits_address[45:0]` 为 `{tag,set,off}`（即丢弃 bits[7:6]） | `Slice_3.sv` L55、L73、L126、L2876；`SinkA.sv` L45-L51；`SinkC.sv` L973-L975；`TXREQ.sv` L174-L175；`MainPipe_2.sv` L4444 |
| 组数 × 路数 | 1024 sets × 8 ways | `set[9:0]`、`way[2:0]`、`Directory_3.sv`、`DataStorage_3.sv` |
| 数据宽度 | 512 bit cache line，CHI beat 256 bit；TXDAT 以 `dataID={~beatValids_0,1'h0}` 只输出半行 beat 0/2，因此一个完整 cache line 为两个 256-bit 输出拍 | `io_in_b_bits_data[255:0]`、`DataStorage_3.sv io_rdata_data[511:0]`、`TXDAT.sv` L491-L494 |
| 数据阵列 | 4096×137 单端口 SRAM 模型（12-bit 地址、无 wmask 全字写、读地址寄存一拍、无 reset） | `array_4096x137.sv` L60-L78；`sram_array_1p4096x137m137s1h1l2b_l2_dat.sv`；`GatedSplittedSRAM_5.sv` |
| 标签/元数据/替换/原始位阵列 | 512×148（4×37-bit 写掩码）、512×128（8-bit wmask）、512×16（无 wmask）、512×8（8-bit wmask）；均无 reset | `array_512x148.sv` L60-L85；`array_512x128.sv` L60-L68；`array_512x16.sv` L60-L68；`array_512x8.sv` L60-L68 |
| 客户端 | 8 bit TileLink source（`source[7:0]`）；CHI 侧 srcID/tgtID/homeNID 为 11 bit，来自 CHI 响应（如 RetryAck 响应的 srcID）而非 8-bit source 直接扩展 | `Slice_3.sv` L54、L72、L90；`MSHR.sv` L556、L1498、L1823 |
| MSHR | 16 个 MSHR 实例（`mshrs_0..15`，`io_id=8'h0..8'hF`），每个绑定一个 `io_pCrd_i` 槽；MSHR 发起 CHI txnID=`{4'h0, io_id}`（高 4 位为 0），RXDAT/RXRSP 以 `txnID[7:0]` 作为 mshrId 并只匹配 0..15 | `MSHRCtl_1.sv` L3645-L3712（及同类实例）；`MSHR.sv` L556、L1499；`RXDAT.sv` L34；`RXRSP.sv` L24 |
| 协议 credit 槽 | 16 个 `io_pCrd_0..15`，第 i 槽对应 MSHR i；query 的 srcID 来自 CHI 响应的 srcID | `Slice_3.sv` L224-L287；`MSHRCtl_1.sv` L3709-L3712；`MSHR.sv` L1821-L1823 |
| CHI 字段 | txnID[11:0]、srcID/tgtID/homeNID[10:0]、dbID[11:0]、opcode[6:0]/[4:0]、dataID[1:0]、dataCheck[31:0]、poison[3:0] | `Slice_3.sv` L128-L223 |
| SRAM 广播控制组 | 18 组 `sigFromSrams_bore*`（0..17）+ 1 组 `boreChildrenBd_bore*` | `Slice_3.sv` L309-L445 |
| 性能计数器 | 16 个 6-bit 输出：`io_perf_{0,1,3..16}_value`（无 perf_2）；perf_0/1/3 来自 MSHRCtl，perf_4..16 来自 MainPipe_2 的 perf_0..12 | `Slice_3.sv` L293-L308、L2156-L2187 |
| MBIST 阵列映射 | 数组 7'h47..7'h58 共 18 个，分两条流水：0x47..0x50（10 个）走 pipeline0（addr[9:0]），0x51..0x58（8 个）走 pipeline1（addr[12:0]、be[0]、indata[136:0]）；`mbist_all` 同时走两路 | `L2Slice_3.sv` L84-L110、L196-L215 |

## 责任边界

`Slice_3` 是 XiangShan L2 缓存的一个 slice：向北接收 L1 侧 TileLink A/C 请求与预取请求，向南通过 CHI 与 LLC/内存交互，
内部维护目录（Directory）、数据存储（DataStorage）、MSHR 控制（MSHRCtl_1）、主流水（MainPipe_2）、请求仲裁/缓冲
（RequestArb、RequestBuffer）和 refill/release 缓冲，并通过 `L2Slice_3` 转发 MBIST 访问。以下责任矩阵按行为族划分。

| 行为族 | 来源/推断依据 | 本层责任与合法输入前提 | 观察点 / 禁止副作用 | 上层/下游承接 | 状态与证据 |
| --- | --- | --- | --- | --- | --- |
| FG-L1TL：L1 侧 TileLink A/C→B/D/E | `Slice_3.sv` L46-L127、L2248-L2799；`SinkA.sv`、`SinkC.sv`、`GrantBuffer.sv` | 在 A/C valid 且本层 ready 时接受请求；A 通道合法 TileLink opcode/param/size/对齐/地址；预取请求仅在 A 空闲时接受（`SinkA.sv` L42-L44）；B/D/E 遵守 ready/valid 保持语义 | `io_in_a_ready`、`io_in_c_ready`、`io_in_b_*`、`io_in_d_*`、`io_in_e_*`；禁止在无请求时产生未请求响应或丢失已接受请求 | 上游 L1 负责合法 TileLink 编码与 source 唯一性；下游由本层 CHI 通道承接 | 待测（inferred） |
| FG-MISS：缺失、MSHR、refill 与写回 | `Slice_3.sv` L3793-L10592；`Directory_3.sv`、`DataStorage_3.sv`、`MSHRBuffer*.sv`、`MSHRCtl_1.sv` | 命中/缺失判定、MSHR 分配/合并/重试/释放、refill 缓冲写入与释放缓冲回收、eviction 选择与写回；MSHR 生命周期结束后不得泄漏或重复释放 | `io_in_d_*`、`io_out_tx_req_*`、`io_out_tx_dat_*`、`io_l2Miss`；禁止同一标识重复分配/丢失完成义务 | SRAM 阵列由本层通过 bore 接口访问；上层不补救内部 MSHR 一致性 | 待测（inferred） |
| FG-CHI-TX：CHI 出向 REQ/RSP/DAT | `Slice_3.sv` L2800-L3167；`TXREQ.sv`、`TXRSP.sv`、`TXDAT.sv` | 将仲裁后请求/响应/数据经 CHI 发出，维护 txnID↔MSHR 映射（MSHR 源 txnID=`{4'h0,mshrId}`）、opcode/addr/tgtID/homeNID/dbID/order/pCrdType/memAttr/snpAttr/MPAM 等字段；TXREQ 地址以 `io_sliceId=2'h3` 回填 bits[7:6]；16 深 TXREQ 队列且按 inflight 计数阻塞 MSHR 请求入口；按 ready/valid 握手且背压不丢包 | `io_out_tx_req_*`、`io_out_tx_rsp_*`、`io_out_tx_dat_*`；禁止未分配 txnID 复用、提前弹出未握手条目 | 下游 NoC/LLC 负责接受与返回；本层不保证外部响应延迟 | 待测（inferred） |
| FG-CHI-RX：CHI 入向 RSP/DAT/SNP 与 credit | `Slice_3.sv` L3168-L3791；`RXSNP.sv`、`RXDAT.sv`、`RXRSP.sv` | 解析按 `txnID[7:0]` 匹配 MSHR 0..15 的入向响应；DAT 仅 dataID==0（first）或 ==2（last）进入 MSHR 响应，而 refillBuf 在每个 valid beat 写入（`data={2{beat_data}}`、`beatMask={last,first}`）（`RXDAT.sv` L31-L33、L77-L80）；snoop 命中/未命中与 retToSrc/data 中转；credit 查询（srcID 来自 CHI 响应）与 grant 配对 | `io_out_rx_snp_ready`、`io_pCrd_*_query_*`、`io_pCrd_*_grant`，以及经 D/TX 通道外显的结果；RXDAT 由 dataCheck/poison/respErr 推导 corrupt 标记 | 上游内存/LLC 负责 CHI 响应合法性；本层负责费用与数据完整性传播 | 待测（inferred） |
| FG-PREFETCH-HINT：预取、CDP 与 L1 hint | `Slice_3.sv` L88-L121、L8123-L8176；`SinkA.sv`、`CustomL1Hint_1.sv` | 接受预取请求并参与仲裁；输出 prefetch_train 与 CDP trigger；通过 L1 hint 队列向 L1 通知 hint（sourceId/isKeyword/hasData/isDcache） | `io_prefetch_req_ready/valid/bits_*`、`io_prefetch_train_*`、`io_prefetch_resp_*`、`io_cdp_triggers_*`、`io_l1Hint_*`；禁止 hint 在未 ready 时丢失 | L1/预取训练模型消费 hint 与 train；上层决定训练策略 | 待测（inferred） |
| FG-ERROR-PERF：错误、miss、延迟与性能计数 | `Slice_3.sv` L122-L127、L2107-L2188、L10630-L10648；`MainPipe_2.sv` L4442-L4447；`MSHRCtl_1.sv` L14073-L14119 | 输出 error/error_bits（`{tag,set,off}` 46-bit）、`io_l2Miss`（16 个 MSHR 的 valid&channel[0]&reqSource∈{2,3} 之或）、`io_dataRefill_*`（latency[15:0]，16 MSHR 优先级选择）与 16 个 6-bit 性能计数（两级寄存器） | `io_error_*`、`io_l2Miss`、`io_dataRefill_*`、`io_perf_*_value`；事件计数定义未在资料中给出，不得臆造精确数值判据 | 由独立性能/错误规格定义计数与错误报告合同；当前仅可按 RTL 推断 | 待测（inferred，计数语义 open） |
| FG-MBIST-RESET：MBIST/SRAM 广播与复位 | `Slice_3.sv` L309-L445、L10593-L10650；`L2Slice_3.sv` L46-L216；`sram_array_*.sv`、`array_*.sv` | MBIST 请求按 `mbist_array`（7'h47..7'h58）选择 `toNextPipeline_0/1` 阵列并回传 `mbist_ack`/`mbist_outdata`；`sigFromSrams_bore*` 控制输入原样下发到 SRAM 子层；复位移除各寄存器状态并保持通道无虚假响应 | `boreChildrenBd_bore_ack/outdata`、`mbist_ack` 经内部路径、`io_*_valid/ready` 复位后状态；SRAM 阵列内容不受 `reset` 清零（阵列内无 reset 端口） | SRAM 宏模型/DFT 包装由外部提供；`sigFromSrams_*` 的时钟/旁路含义由上层时钟与电源管理定义 | 待测（inferred） |

## 端口、时钟与复位契约

以下由 `Slice_3.sv` 端口声明（L46-L446）及子模块实例连接核对，全部为 `inferred`：

- **时钟与复位**：单一时钟 `clock`（时序均为 `posedge clock`）；`reset` 为高有效异步复位，出现在 `always @(posedge clock or posedge reset)` 中。并非所有寄存器都接 `reset`：`Slice_3.sv` 顶层只有 `mainPipe_io_releaseBufResp_s3_valid_REG` 与 `io_error_valid_REG` 由 `reset` 清零（L2143-L2152），`io_error_bits_REG_*`、全部 `io_perf_*_REG*` 为纯 `posedge clock`（L2153-L2188），`L2Slice_3.pipelineDataOutReg` 与 SRAM 阵列（`array_*.sv`）也无复位。因此复位后未复位寄存器/阵列内容不可假定为 0，需由测试初态驱动或由行为合同明确。
- **复位后启动门控**：`RequestArb` 在复位时把 `resetFinish` 清 0、把 10-bit `resetIdx` 置为 `10'h3ff`；复位释放后 `resetFinish` 只在 `resetIdx==0` 后置 1，期间 `io_sinkA/B/C_ready` 全部保持 0。因此从复位释放起需要 1024 个上升沿才允许请求离开 `RequestBuffer` 进入目录流水；环境 `reset()` 默认等待该推断窗口，显式探测复位窗口的用例可传 `post_reset_cycles=0`。依据：`inputs/rtl/RequestArb.sv#L1432-L1435,L1562-L1571,L1742-L1747,L1946-L1951`（`inferred`）。
- **上游（L1 侧，TileLink）**：输入 A（opcode[3:0]、param[2:0]、size[2:0]、source[7:0]、address[47:0]、user_reqSource[4:0]、user_alias[1:0]、user_vaddr[43:0]、user_needHint、corrupt；`valid` 入 / `ready` 出）；输入 C（opcode[2:0]、param[2:0]、size[2:0]、source[7:0]、address[47:0]、data[255:0]、corrupt；`valid` 入 / `ready` 出）；输入 E（`valid` 入、sink[7:0] 入，无 `ready`）；输出 B（opcode[2:0]、param[1:0]、address[47:0]、data[255:0]；`ready` 入 / `valid` 出）；输出 D（opcode[3:0]、param[1:0]、source[7:0]、sink[7:0]、denied、echo_isKeyword、data[255:0]、corrupt；`ready` 入 / `valid` 出）。观察边界：B 通道不导出 corrupt/denied，D 通道导出 denied/corrupt 但没有更细的错误原因码。
- **预取/L1 hint 接口**：`io_prefetch_req`（tag[31:0]、set[9:0]、vaddr[43:0]、needT、source[7:0]、pfSource[4:0]、cdpPfDepth[1:0]；`valid` 入 / `ready` 出；向内任务映射时 tag/set 发生重排，见 OP-02）；`io_prefetch_resp`（`ready` 入 / `valid` 出）；`io_prefetch_train_*`（tag[31:0]、set[9:0]、needT、source[7:0]、vaddr[43:0]、hit、prefetched、pfsource[3:0]、reqsource[4:0]、evict_tag[31:0]、evict_set[9:0] 与 cdp 标志，均出）；`io_l1Hint`（`ready` 入；valid、sourceId[7:0]、isKeyword、hasData、isDcache 出）；`io_cdp_triggers_*`（valid、data[511:0]、pfDepth[1:0]、pfSource[3:0]、isHit 出）。
- **错误/性能接口**：`io_dataRefill_valid` 与 `io_dataRefill_bits_latency[15:0]`（出，无 ready/valid 配对）；`io_error_valid`、`io_error_bits_valid`、`io_error_bits_address[45:0]`（出）；`io_l2Miss`（出）；`io_perf_{0,1,3..16}_value[5:0]`（出）。
- **下游（CHI）**：TXREQ（`ready` 入；valid 与 qos[3:0]、txnID[11:0]、returnNID[10:0]、stashNIDValid、returnTxnID[11:0]、opcode[6:0]、addr[47:0]、ns、likelyshared、allowRetry、order[1:0]、pCrdType[3:0]、memAttr_{allocate,cacheable,device,ewa}、snpAttr、lpIDWithPadding[7:0]、snoopMe、expCompAck、tagOp[1:0]、traceTag、mpam_perfMonGroup、mpam_partID[8:0]、mpam_mpamNS、rsvdc[3:0]）；TXRSP（`ready` 入；valid、qos[3:0]、tgtID[10:0]、txnID[11:0]、opcode[4:0]、respErr[1:0]、resp[2:0]、fwdState[2:0]、cBusy[2:0]、dbID[11:0]、pCrdType[3:0]、tagOp[1:0]、traceTag）；TXDAT（`ready` 入；valid、tgtID[10:0]、txnID[11:0]、homeNID[10:0]、opcode[3:0]、respErr[1:0]、resp[2:0]、dataSource[3:0]、dbID[11:0]、ccID[1:0]、dataID[1:0]、traceTag、be[31:0]、data[255:0]、dataCheck[31:0]、poison[3:0]）。RXRSP/RXDAT 为纯输入（无 ready 反馈）：RXRSP（valid、srcID[10:0]、txnID[11:0]、opcode[4:0]、respErr[1:0]、resp[2:0]、dbID[11:0]、pCrdType[3:0]、traceTag）；RXDAT（valid、txnID[11:0]、homeNID[10:0]、opcode[3:0]、respErr[1:0]、resp[2:0]、dbID[11:0]、dataID[1:0]、traceTag、data[255:0]、dataCheck[31:0]、poison[3:0]）；RXSNP（`ready` 出；valid 与 qos[3:0]、srcID[10:0]、txnID[11:0]、fwdNID[10:0]、fwdTxnID[11:0]、opcode[4:0]、addr[44:0]、ns、doNotGoToSD、retToSrc、traceTag、mpam_* 入）。
- **credit 接口**：16 组 `io_pCrd_i_query_{valid,bits_pCrdType[3:0],bits_srcID[10:0]}`（出）与 `io_pCrd_i_grant`（入），i=0..15。
- **MBIST/SRAM 控制面**：18 组 `sigFromSrams_bore*`（每组 `ram_hold/bypass/bp_clken/aux_clk/aux_ckbp/mcp_hold` + `cgen`，均输入，原样下发 SRAM 子层）与 `boreChildrenBd_bore_*`（array[6:0]、all、req、writeen、be[7:0]、addr[12:0]、indata[147:0]、readen、addr_rd[12:0] 入；ack、outdata[147:0] 出）。`L2Slice_3` 内部将 18 路阵列压缩为两条广播流水（pipeline0 承载 0x47..0x50，pipeline1 承载 0x51..0x58），地址/字节使能位宽分别截断为 10-bit/8-bit 与 13-bit/1-bit。
- **DUT 内断言**：全部 85 个 RTL 文件不含 `assert`/`$error`/`$fatal`/`$display`/`$stop`，即没有可在仿真中直接采信的源码内检查。

## 主要风险

1. **无独立规格与 oracle**：`documents: {}`，全部行为只能从 RTL 推导；若直接把 RTL 语义抄进模型，会形成同源错误。
   独立预期必须来自 TileLink/CHI 协议规则、输入历史和可区分正误的对照实验，并把待确认项保持 `inferred`/`open`。
2. **RTL 规模与生成代码**：85 文件、69,600 行、多级流水（`RequestArb`、`MainPipe_2`、`RequestBuffer`、`MSHRCtl_1` 等）由 firtool 压缩生成，
   可读性低、组合路径深；仅靠端口级 smoke 无法证明缓存一致性、MSHR 生命周期与并发顺序。
3. **协议与标识映射复杂**：TileLink A/B/C/D/E 与 CHI TX/RX REQ/RSP/DAT/SNP 并存；txnID、mshrId、dbID、srcID/tgtID/homeNID、
   pCrdType、MPAM、dataID、beat 顺序、cBusy/fwdState 等字段跨层传递，易出现映射错位或宽度裁剪。
4. **并发、背压与阻塞**：A/C/B/D/E 五通道 + CHI 三出三入 + 预取/L1 hint 可同时活跃；背压、合并（mergeA）、重试（mshrRetry）、
   同一 cache line 的读写冲突和 MSHR 容量耗尽都可能导致死锁或活锁，需要带超时/有界完成义务的检查。
5. **复位与 SRAM 初态**：寄存器使用 `posedge clock or posedge reset` 异步复位，但 SRAM 阵列模型（`array_*.sv`）无复位端口，
   初始内容为未定义/随机；`RANDOMIZE_REG_INIT` 与 `INIT_RANDOM` 宏可能影响仿真初态；复位期间与复位后首个事务的行为需单独确认。
6. **错误与数据完整性传播**：`RXDAT.sv` 用 32 个 `dataCheck` 位、`poison`、`respErr` 推导 corrupt；`io_error_bits_valid/address`
   与 `io_l2Miss`/`io_dataRefill_bits_latency`/性能计数语义缺少独立定义，容易错误断言数值或漏测错误路径。
7. **MBIST 与 SRAM 广播边界**：`L2Slice_3` 仅覆盖 18 个数组（7'h47..7'h58），`sigFromSrams_bore*` 只是顶层控制输入，
   其真实时序依赖外部 SRAM/DFT 包装；阵列读写出错、写使能/字节使能、Ecc/奇偶位（148/137 bit）语义未文档化。
8. **覆盖达标压力**：本任务要求原生行 99%、分支 99%、toggle 90%（69,600 行）且功能覆盖每个正权重 group/point/cross 默认 100%；
   生成代码中的防御路径、SRAM 模型、MBIST/时钟控制与未用端口可能造成大量零点，必须以 `CoverageInfo` 实测并逐项给出 gap/justified/optional 依据，
   不得靠删 bin、降 goal 或扩大排除范围取绿。
9. **观察精度缺口**：许多内部状态（目录内容、MSHR 分配表、流水级）未直接导出；只有外部握手/响应、错误/性能输出与覆盖计数可观察，
   需要按 `observation-precision` 方法登记盲区与消费者承接，不能把“端口未体现”当作“不适用”。

## 覆盖目标

依据 `COVERAGE-POLICY.json`（`ucagent-default-coverage-v1`）与 `ucagent-ut.yaml`：

- 原生覆盖阈值：行覆盖 ≥ 99%、分支覆盖 ≥ 99%、toggle 覆盖 ≥ 90%（`ut_native_coverage_thresholds`）。
- 功能覆盖：`toffee-default-goals`，每个正权重 cover group、cover point 与 cross 的默认目标 100%，
  除非验证规格明确声明并经确认的其它目标。
- 必测场景与缺口复核要求保持不变：所有 `active` 场景必须在真实 `Slice_3` 原生 DUT 上执行并逐 `planned` 单元比较；
  原生零点与功能未命中项需按 `guide_doc/ut_coverage.md` 给出 `justified`/`optional`/`gap` 依据，未证实的缺口不能通过登记残余变为 PASS。
- 本阶段尚未实现覆盖模型与用例，覆盖目标只是合同约定，不代表已有计数或达标结果。

## 退出条件

本任务区分两种交付，验收时分别判定：

1. **硬件通过交付（hardware pass）**：必须同时满足
   - 所有 `active` 需求/场景在真实 `Slice_3` 原生构建上完整运行，原始运行回执、精确 nodeid、构建输入与固定 seed 均可追溯；
   - 每个 `planned` 行为矩阵单元都在真实比较位置经 `ut_check` 对照独立预期（非读取 DUT/RTL 自证），无 `assert False` 或空模板；
   - 原生覆盖行 ≥ 99%、分支 ≥ 99%、toggle ≥ 90%，功能覆盖所有正权重 group/point/cross 达到政策目标，缺口复核完成且无阻塞性 `gap`；
   - 全部必需测试 PASS，无未归因 FAIL/ERROR；`open` 要求必须已由用户/负责人补齐权威依据并重新核对，真实设计失败按 CASE 记录且阻塞硬件通过；
   - 通过原始 `RunToffee` 完整运行与 `Check`/`Complete` 门禁，不得跳阶段、绕过检查或放宽阈值。
2. **报告交付（honest report delivery）**：当硬件通过条件无法全部满足时，按任务约定交付如实披露范围的验证报告，但必须
   - 明确区分已执行且通过的检查、出现真实 FAIL 的用例、以及未运行/未验证/依据不足的范围；
   - 逐项披露 `open`/`inferred` 要求、覆盖缺口、尚未确认的根因及其影响、承接方与下一动作；
   - 不把 `inferred`、未运行、不可观察或未确认项写成 PASS，不宣称硬件通过；摘要保持 INCOMPLETE，保留全部失败证据与原始波形。

关键条件不明确时（如独立规格缺失、`io_perf_*` 计数定义、错误语义、MBIST/时钟控制合同）以 `open` 记录并写明 `next_action`，
不以假设替代确认，也不因条件不明暂停可执行的盘点与范围分析。

## 设计规格

```yaml
kind: design
dut: slice3
behavior_groups:
  - id: FG-L1TL
    behavior: L1 侧 TileLink A/C 请求接受与 B/D/E 响应返回（含预取复用 A 通道与背压/握手保持）
    source: inputs/rtl/Slice_3.sv#L46-L127,L2248-L2799; inputs/rtl/SinkA.sv; inputs/rtl/SinkC.sv; inputs/rtl/GrantBuffer.sv
    responsibility: 本层 Slice_3 负责 A/C 入向接受、B/D/E 出向生成与握手；上游 L1 负责合法 TileLink 编码与 source 分配
    requirements: [FC-A-ACCEPT, FC-A-HIT-RESP, FC-A-C-CHANNEL]
  - id: FG-MISS
    behavior: 命中/缺失判定、MSHR 生命周期、refill/release 缓冲与 eviction 写回
    source: inputs/rtl/Slice_3.sv#L3793-L10592; inputs/rtl/Directory_3.sv; inputs/rtl/DataStorage_3.sv; inputs/rtl/MSHRBuffer.sv; inputs/rtl/MSHRBuffer_1.sv; inputs/rtl/MSHRCtl_1.sv
    responsibility: 本层负责目录/数据阵列语义、MSHR 分配合并重试释放与 refill/eviction 顺序；不承接上层重试策略
    requirements: [FC-M-ALLOC, FC-M-REFILL, FC-M-EVICT]
  - id: FG-CHI-TX
    behavior: CHI 出向 REQ/RSP/DAT 通道生成与字段/标识映射
    source: inputs/rtl/Slice_3.sv#L128-L186,L2800-L3167; inputs/rtl/TXREQ.sv; inputs/rtl/TXRSP.sv; inputs/rtl/TXDAT.sv
    responsibility: 本层负责出向 CHI 事务的排队、字段装配与 ready/valid 握手；下游 NoC/LLC 负责接收与延迟保证
    requirements: [FC-T-REQ, FC-T-DAT-RSP]
  - id: FG-CHI-RX
    behavior: CHI 入向 RSP/DAT/SNP 处理与协议 credit 查询/授予
    source: inputs/rtl/Slice_3.sv#L187-L287,L3168-L3791; inputs/rtl/RXSNP.sv; inputs/rtl/RXDAT.sv; inputs/rtl/RXRSP.sv
    responsibility: 本层负责按 txnID 关联响应、DAT 首末 beat 过滤与 corrupt 传播、snoop 响应、credit 配对；上游负责响应合法性
    requirements: [FC-R-RSP-DAT, FC-R-SNP, FC-R-CRED]
  - id: FG-PREFETCH-HINT
    behavior: 预取请求/训练响应、CDP 触发与 L1 hint 通知
    source: inputs/rtl/Slice_3.sv#L88-L121,L8123-L8176; inputs/rtl/SinkA.sv; inputs/rtl/CustomL1Hint_1.sv
    responsibility: 本层负责预取请求仲裁、train/CDP 输出与 L1 hint 队列输出；训练策略与 CDP 参数由上层/模型决定
    requirements: [FC-P-REQ, FC-P-TRAIN, FC-P-HINT]
  - id: FG-ERROR-PERF
    behavior: 错误上报、l2Miss、数据 refill 延迟与性能计数输出
    source: inputs/rtl/Slice_3.sv#L122-L127,L2107-L2188,L10630-L10648
    responsibility: 本层负责按 RTL 时序寄存器化输出；各性能计数与错误字段的精确定义由独立规格/负责人确认
    requirements: [FC-E-ERROR, FC-E-PERF]
  - id: FG-MBIST-RESET
    behavior: MBIST 阵列转发与 SRAM 广播控制，以及复位期间/复位后状态与通道静默
    source: inputs/rtl/Slice_3.sv#L309-L445,L10593-L10650; inputs/rtl/L2Slice_3.sv; inputs/rtl/sram_array_1p4096x137m137s1h1l2b_l2_dat.sv; inputs/rtl/sram_array_1p512x148m37s1h0l1b_l2_tag.sv
    responsibility: 本层负责 L2Slice_3 的阵列选择/转发和寄存器异步复位；SRAM 宏内容与时钟/DFT 控制由外部 SRAM 包装承接
    requirements: [FC-S-MBIST, FC-S-RESET]
requirements:
  - id: FC-A-ACCEPT
    statement: 在 A 通道 valid 且本层 ready 的上升沿接受请求，不丢失或重复；io_in_a_ready=task_ready，预取 ready=task_ready & ~io_in_a_valid，故 A 有效时优先于预取；A 任务映射为 tag=address[47:18]、set=address[17:8]、off=address[5:0]（bits[7:6] 不进入内部任务），source[7:0]→sourceId，alias/vaddr/opcode/param/size/needHint/corrupt/reqSource 按输入传递；预取字段映射见 FC-P-REQ
    precondition: reset 已释放；A 通道输入满足 TileLink 合法编码；输入在 valid&&!ready 期间保持稳定；预取请求仅在 A 无效时被接受
    observation: io_in_a_ready、io_in_a_valid 与进入内部任务（SinkA→RequestBuffer/MainPipe）的接受关系；A 与预取同时 valid 时的仲裁结果
    timing: 接受发生在上升沿 valid&&ready；io_a_ready 组合等于 task_ready，预取 ready 由 a_valid 组合屏蔽；内部流水延迟由实现决定但必须有界
    source: inputs/rtl/Slice_3.sv#L49-L60,L2248-L2286; inputs/rtl/SinkA.sv#L42-L68
    basis: inferred
    next_action: 提供 L2 接口规格或上游 TileLink 合同，确认合法 opcode/对齐/并发约束及地址 bits[7:6] 语义后升级依据
  - id: FC-A-HIT-RESP
    statement: 对在 L2 命中的读/写/原子等 A 请求，在 D 通道返回对应数据/opcode/param/source/sink/denied/echo_isKeyword/corrupt，且每个已接受请求恰好返回一次；B 通道用于需要 B 响应的 CMO/evict 类操作，握手遵守 ready/valid
    precondition: reset 已释放；请求已被接受；存在合法目录命中状态；下游 D/B ready 可按背压变化
    observation: io_in_d_valid/bits_*、io_in_b_valid/bits_* 与已接受请求身份、数据、顺序的对照
    timing: 响应可在任意延迟后出现，但在 valid&&!ready 期间必须保持稳定；背压恢复后不得丢失或重复
    source: inputs/rtl/Slice_3.sv#L61-L85,L2504-L2799; inputs/rtl/GrantBuffer.sv
    basis: inferred
    next_action: 确认 L2 响应 opcode/param/denied/corrupt 语义与顺序要求；当前仅按端口和实现推断
  - id: FC-A-C-CHANNEL
    statement: C 通道请求（release/probe ack 等）在 ready&&valid 时被接受，地址同样映射为 tag=address[47:18]、set=address[17:8]、off=address[5:0]、source[7:0]→sourceId，并解析 opcode/param/size/data/corrupt 进入 4 项任务缓冲（taskBuf_0..3）；C 响应路径在 c_valid && (~r_counter | last) && ~opcode[1] 时产生 resp；E 通道（valid/sink[7:0]，无 ready）用于释放确认回收，不得产生虚假释放或丢失回收
    precondition: reset 已释放；C 输入满足合法编码；对应在途事务身份存在
    observation: io_in_c_ready、io_in_c_valid 接受沿及后续 B/D/E 行为；io_in_e_valid/bits_sink 的回收效果
    timing: C 接受、resp 与释放/回收在上升沿计入，具体延迟由流水决定
    source: inputs/rtl/Slice_3.sv#L67-L87,L2287-L2503; inputs/rtl/SinkC.sv#L46-L120,L972-L1035,L1797-L1824,L3103-L3112
    basis: inferred
    next_action: 提供 C/E 通道协议合同，确认 grant/cancel 边界、r_counter/last 语义与 sink 编码
  - id: FC-M-ALLOC
    statement: L2 缺失请求在 16 个 MSHR 容量允许时分配 MSHR 并记录请求属性；MSHR 实例为 mshrs_0..15（io_id 0..15），MSHR 发起的 CHI txnID={4'h0,io_id}，响应以 txnID[7:0] 匹配同一索引；同一 cache line 的合法请求可按实现合并（mergeA）或重试（mshrRetry）；完成后释放且不泄漏、不重复完成；容量耗尽或 inflight 满时对 MSHR 请求入口/A/C 产生阻塞或背压
    precondition: reset 已释放；输入合法；存在/不存在可用 MSHR 槽
    observation: 经 IO 可见的响应完成顺序、重复/缺失响应、周期内的背压行为；内部 MSHR 分配表为不可直接观察项
    timing: 分配/释放发生在上升沿流水推进；完成义务需在有限步内满足（假设下游最终响应）
    source: inputs/rtl/Slice_3.sv#L4784-L10592; inputs/rtl/MSHRCtl_1.sv#L3645-L3712; inputs/rtl/MSHR.sv#L556,L1497-L1499; inputs/rtl/RequestArb.sv
    basis: inferred
    next_action: 确认 MSHR 数量/合并/重试规则与公平性；需要独立微架构或协议文档
  - id: FC-M-REFILL
    statement: 从 CHI 收到的 refill 数据经 refillBuf 写入数据/目录阵列，并按 MSHR 身份完成挂起请求；RXDAT 中 first=dataID==0、last=dataID==2，每个 valid beat 都会置起 refillBuf 写（data={2{beat_data}}、beatMask={last,first}），仅 first|last 产生 MSHR 响应（中间 dataID=1/3 的 beatMask=2'b00）；首末 beat 的 256-bit 拼成 512-bit cache line；releaseBuf 回收释放数据
    precondition: 对应 MSHR 已分配并已发出请求；CHI 响应按 txnID[7:0] 关联 MSHR 0..15；SRAM 阵列可写
    observation: 后续命中 D 通道返回的数据与 refill 输入数据逐字段对照；io_dataRefill_valid/latency 的完成通知
    timing: refill 在 RXDAT/refillBuf 流水完成后的有限周期内生效；D 响应在数据就绪后发出
    source: inputs/rtl/Slice_3.sv#L3736-L3763,L4754-L4783; inputs/rtl/RXDAT.sv#L31-L80
    basis: inferred
    next_action: 确认 refill 写入时序、beat 顺序/字节序与 MSHR 完成定义
  - id: FC-M-EVICT
    statement: 目录替换选出的脏行经 eviction 路径写回 CHI（TXDAT），非脏行无效化；替换信息（channel/opcode/reqSource/prefetch）影响选路；写回完成后释放路资源
    precondition: 存在可替换行且目录/替换器状态合法；写回通道 ready 可用
    observation: io_out_tx_dat_* 的写回数据/opcode/addr/txnID/be 与目录命中转移导致后续请求 miss 或新数据可见
    timing: 写回在替换流水阶段发出；未完成写回不阻塞后续不冲突事务（按实现）
    source: inputs/rtl/Slice_3.sv#L2878-L3114,L3793-L4674; inputs/rtl/Directory_3.sv; inputs/rtl/TXDAT.sv
    basis: inferred
    next_action: 确认替换策略、脏行写回顺序与写回完成/释放合同
  - id: FC-T-REQ
    statement: 将 pipe 请求与 MSHR 请求仲裁后经 16 深 TXREQ 队列输出（pipe 优先；pipe 路径强制 qos=4'hE、size=3'h0、order=2'h0、snpAttr=1，srcID/tgtID 取自 pipe；MSHR 路径保留 mshrReq 字段，txnID={4'h0,mshrId}，tgtID/srcID 来自 RetryAck）；在 TXREQ 通道输出完整字段（qos、txnID、returnNID、returnTxnID、opcode、addr、ns、likelyshared、allowRetry、order、pCrdType、memAttr、snpAttr、lpIDWithPadding、snoopMe、expCompAck、tagOp、traceTag、MPAM 等），addr 输出时以 io_sliceId=2'h3 回填 bits[7:6]；inflight 计数满时阻塞 MSHR 请求入口；ready/valid 下不丢包
    precondition: reset 已释放；上游有合法请求且 credit/资源允许；下游 ready 可变
    observation: io_out_tx_req_valid/bits_* 与请求身份、地址、属性逐字段对照
    timing: 握手上升沿计入；valid&&!ready 保持稳定；有限窗口内完成
    source: inputs/rtl/Slice_3.sv#L128-L155,L2800-L2877; inputs/rtl/TXREQ.sv#L103-L176; inputs/rtl/MSHR.sv#L556,L1497-L1499
    basis: inferred
    next_action: 提供 CHI 字段编码/credit/order 合同，确认各属性位默认与来源
  - id: FC-T-DAT-RSP
    statement: TXRSP 与 TXDAT 在 ready/valid 下输出 snoop 响应、数据写回与压缩/数据检查字段（respErr/resp/fwdState/cBusy/dbID/pCrdType/tagOp；tgtID/txnID/homeNID/opcode/dataSource/dbID/ccID/dataID/be/data/dataCheck/poison）；同一数据包 beat 顺序与 dataID 一致
    precondition: 存在待发送响应或写回数据；下游 ready 可变
    observation: io_out_tx_rsp_*、io_out_tx_dat_* 字段与触发事务身份、数据、beat 序号对照
    timing: 握手上升沿计入；背压期间保持；完成顺序与协议要求一致
    source: inputs/rtl/Slice_3.sv#L156-L186,L2878-L3167; inputs/rtl/TXDAT.sv; inputs/rtl/TXRSP.sv
    basis: inferred
    next_action: 确认 CHI RSP/DAT opcode、dataID、cBusy/fwdState 与 dataCheck 计算规则
  - id: FC-R-RSP-DAT
    statement: RXRSP 以 valid 无条件接受（无 ready），以 txnID[7:0] 作为 mshrId（只匹配 0..15）并更新响应状态，chiOpcode={2'h0,opcode}；RXDAT 仅 dataID==0(first)/==2(last) 产生 MSHR 响应，而 refillBuf 写使能对每个 valid beat 置起（data={2{beat_data}}、beatMask={last,first}；中间 beat dataID=1/3 的 beatMask=2'b00），chiOpcode={3'h0,opcode}，corrupt=OR(respErr==2 | &respErr | poison[3:0] | 32 字节奇偶失配(dataCheck[i] ^ ~^data[8i+7:8i]))；homeNID/dbID/resp/respErr/traceTag 透传；不匹配或多余响应不得破坏在途状态
    precondition: reset 已释放；入向 RSP/DAT 满足 CHI 编码；存在对应 txnID（低 8 位 0..15）
    observation: 经 D/TX/错误通道外显的响应结果、refill 后数据命中结果；匹配失败的副作用不可直接观察但必须不破坏已接受请求
    timing: RXRSP valid 当拍计入；RXDAT 首/末 beat 在 valid 上升沿触发 MSHR 响应，refillBuf 每拍写入随后续流水生效
    source: inputs/rtl/Slice_3.sv#L187-L207,L3736-L3791; inputs/rtl/RXDAT.sv#L31-L80; inputs/rtl/RXRSP.sv#L23-L31
    basis: inferred
    next_action: 确认 RXDAT beat 语义、corrupt 计算与错误响应处理；需独立协议文档
  - id: FC-R-SNP
    statement: RXSNP 在 ready&&valid 时接受 snoop 请求，解析 srcID/txnID/fwdNID/fwdTxnID/opcode/addr[44:0]/ns/doNotGoToSD/retToSrc/traceTag/MPAM 等；snoop 地址映射为 tag=addr[44:15]、set=addr[14:5]、off={addr[2:0],3'h0}（addr[4:3] 未使用）；按 MSHR/目录匹配结果及 retToSrc 生成 snoop 响应与 release 动作，不产生重复释放或错误数据
    precondition: reset 已释放；snoop 输入合法；目标行可能在/不在 L2
    observation: io_out_rx_snp_ready 的接受、经 TXRSP/TXDAT 与外显 D 行为的响应结果
    timing: 按 RXSNP 队列/流水延迟；snoop 期间不得破坏无关地址状态
    source: inputs/rtl/Slice_3.sv#L208-L223,L3168-L3735; inputs/rtl/RXSNP.sv#L528-L533,L851-L858,L1169-L1199
    basis: inferred
    next_action: 确认 snoop 命中状态机、doNotGoToSD/retToSrc 语义与 MPAM 传递
  - id: FC-R-CRED
    statement: 对 16 个 pCrd 槽（第 i 槽绑定 MSHR i），当收到 RetryAck 且尚未获得 grant 时置起 query_valid（gotRetryAck & ~gotPCrdGrant），输出 pCrdType 与 CHI 源 srcID（RetryAck 的 srcid_retryack），grant 到达后完成对应请求；query/grant 配对无丢失、无错误类型或源 ID
    precondition: reset 已释放；请求需要 credit；外部 grant 最终到达
    observation: io_pCrd_0..15_query_valid/bits_pCrdType/bits_srcID 与 io_pCrd_0..15_grant 的配对
    timing: query 保持到 grant 或释放；grant 在握手上升沿消费
    source: inputs/rtl/Slice_3.sv#L224-L287,L10457-L10585; inputs/rtl/MSHRCtl_1.sv#L3709-L3712; inputs/rtl/MSHR.sv#L1821-L1823
    basis: inferred
    next_action: 确认 pCrdType 编码、grant 保持规则与超时策略
  - id: FC-P-REQ
    statement: 预取请求仅在 A 无效且 task_ready 时被接受（io_prefetch_req_ready=task_ready & ~io_a_valid）；任务映射固定 opcode=4'h5、param={2'h0,needT}、size=3'h6、off=0、alias=0、tag=tag[31:2]（30 bit）、set={tag[1:0],set[9:2]}（10 bit，丢弃 set[1:0]）、vaddr、source→sourceId、fromL2pft=(pfSource∈{5'h8,5'h9})、corrupt=0、needHint=0，cdpPfDepth 与 reqSource=pfSource 透传；与 A 请求共享仲裁，预取优先级不高于 A；预取响应 io_prefetch_resp 由 GrantBuffer 驱动
    precondition: reset 已释放；预取输入合法；A 通道可能同时有效
    observation: io_prefetch_req_ready/valid 接受、后续预取响应与命中/缺失行为
    timing: 预取按仲裁流水延迟；A 有效时预取 ready 被组合屏蔽
    source: inputs/rtl/Slice_3.sv#L111-L121,L2261-L2269,L2743-L2745; inputs/rtl/SinkA.sv#L42-L68
    basis: inferred
    next_action: 确认预取请求 tag/set 编码（set[1:0] 去向）、与 A 的仲裁优先级和响应合同
  - id: FC-P-TRAIN
    statement: 预取训练与 CDP 触发在对应事件发生时经 io_prefetch_train_* 与 io_cdp_triggers_* 输出，字段包括 tag/set/needT/source/vaddr/hit/prefetched/pfsource/reqsource/evict_tag/evict_set 及 cdp 标志；不产生无事件触发
    precondition: reset 已释放；发生命中/缺失/预取训练或 CDP 事件
    observation: io_prefetch_train_valid/bits_*、io_cdp_triggers_valid/bits_* 与触发请求/地址/命中结果对照
    timing: 输出为寄存器化/流水输出，事件与输出的延迟关系按实现推断
    source: inputs/rtl/Slice_3.sv#L94-L110,L8110-L8185
    basis: inferred
    next_action: 提供预取训练/CDP 规格，确认各字段和触发条件
  - id: FC-P-HINT
    statement: L1 hint 经 hint_s1Queue（2 深）与 hintQueue（16 深）及三输入仲裁（MainPipe s3 task channel0 opcode 4/5/1、s1 队列、SinkC hint 来源）后，在 ready&&valid 下输出 sourceId/isKeyword/hasData/isDcache；isDcache=(source[7:6]==2'h0 && source[5:0]<6'h24)；hasData 在 GrantData/AccessAckData 或 SinkC store-data 场景置起；在含数据响应握手（respWithDataFire）后经 io_l1Hint_valid_REG/deq_ready_REG 插入一拍抑制；队列满时经 io_hint_s1QueueFull 向上游反馈背压，不丢弃未发送 hint
    precondition: reset 已释放；存在合法 hint 事件；io_l1Hint_ready 可变
    observation: io_l1Hint_valid/bits_* 与触发请求的身份/关键字/数据来源对照
    timing: valid&&!ready 期间保持字段稳定；接受沿消费；respWithDataFire 后一拍内 valid/deq_ready 抑制
    source: inputs/rtl/Slice_3.sv#L88-L93,L8123-L8126; inputs/rtl/CustomL1Hint_1.sv#L46-L241
    basis: inferred
    next_action: 确认 hint 队列深度/优先级、hasData 与 isDcache 语义及一拍抑制的时序合同
  - id: FC-E-ERROR
    statement: MainPipe_2 在 task_s5 阶段产生 io_error_valid=task_s5_valid、io_error_bits_valid=l2TagError_s5|io_toDS_error_s5、io_error_bits_address={task_s5_tag[29:0],set[9:0],off[5:0]}（46-bit，丢弃地址 bits[7:6]）；Slice_3 将 error_valid 寄存一拍（带异步 reset），error_bits_valid/address 寄存一拍（无 reset）；io_l2Miss = 16 个 MSHR 的 valid & channel[0] & (reqSource==5'h2|5'h3) 之或（电平）；io_dataRefill_valid = 16 个 MSHR dataRefill_valid 之或，latency 由优先选择的一个 MSHR 给出
    precondition: reset 已释放；发生对应错误/缺失/refill 事件
    observation: io_error_valid/bits_valid/bits_address、io_l2Miss、io_dataRefill_valid/bits_latency
    timing: error_valid 与 error_bits 由寄存器输出（`Slice_3.sv` L2143-L2188），具体拍数关系按实现推断；l2Miss 由 MSHR 状态组合/或产生
    source: inputs/rtl/Slice_3.sv#L122-L127,L2107-L2188,L10630-L10632; inputs/rtl/MainPipe_2.sv#L4442-L4447; inputs/rtl/MSHRCtl_1.sv#L14073-L14119
    basis: inferred
    next_action: 向负责人确认 error/L2 miss/refill latency 的精确事件定义与地址语义；当前计数/错误语义保持 open
  - id: FC-E-PERF
    statement: 16 个性能计数器 io_perf_{0,1,3..16}_value 为 6-bit 输出（两级寄存器），按内部事件累计；perf_0/1/3 取自 MSHRCtl，perf_4..16 取自 MainPipe_2 的 perf_0..12；寄存器无 reset，6-bit 自然回绕；具体事件映射未在资料中定义
    precondition: reset 已释放；内部事件发生
    observation: io_perf_0/1/3..16_value 的 6-bit 输出变化；无 perf_2 输出端口
    timing: 两级寄存器后输出
    source: inputs/rtl/Slice_3.sv#L293-L308,L2156-L2187,L10633-L10648
    basis: open
    next_action: 缺少性能计数器事件映射与回绕/清零规格；需负责人提供独立文档后再定义 expected 与验收判据
  - id: FC-S-MBIST
    statement: L2Slice_3 在 mbist_all 或 (mbist_req & mbist_array∈7'h47..7'h58) 时激活；arrayReg/allReg/wenReg/renReg 仅在 activated 时锁存，reqReg 每拍 <= mbist_req，be/addr/indata/addr_rd 仅在 activated&(readen|writeen) 时锁存；pipeline0 覆盖 0x47..0x50（array=arrayReg、addr[9:0]、be[7:0]），pipeline1 覆盖 0x51..0x58（array=arrayReg、addr[12:0]、be=beReg[0]、indata[136:0]）；doSpread=selected|allReg、doSpread_1=selected_1|allReg；mbist_ack=reqReg&(pipe0_ack|pipe1_ack)；mbist_outdata=pipelineDataOutReg（仅 activated 时更新且无 reset）；toNextPipeline_*_req=reqReg（不按 selected 门控，由子阵列按 array 选择）
    precondition: reset 已释放；MBIST 输入合法；目标阵列为 18 个之一或 all 置起
    observation: 经 L2Slice_3 的内部转发及最终 mbist_ack/outdata（顶层通过 bore/子模块路径可观察）；非目标 array 不产生转发
    timing: 激活与地址/数据在上升沿寄存后在下一拍呈现；ack 需子阵列响应
    source: inputs/rtl/Slice_3.sv#L10593-L10629; inputs/rtl/L2Slice_3.sv#L84-L216
    basis: inferred
    next_action: 确认 MBIST 时序、ack 握手、be/addr 截断与 SRAM 宏读回合同；需 DFT/SRAM 包装资料
  - id: FC-S-RESET
    statement: reset 为高有效异步复位：L2Slice_3 复位 arrayReg/reqReg/allReg/wenReg/beReg/addrReg/dataInReg/renReg/addrRdReg（pipelineDataOutReg 无复位且仅在 activated 时更新）；Slice_3 顶层仅 mainPipe_io_releaseBufResp_s3_valid_REG 与 io_error_valid_REG 由 reset 清零，io_error_bits_REG_*、全部 io_perf_*_REG* 为纯 posedge clock（不复位）；CustomL1Hint 的 hintQueue_io_deq_ready_REG/io_l1Hint_valid_REG 由 reset 清零；SRAM 阵列（array_*.sv）无 reset 端口，其内容不属本层复位保证。reset 释放后首个合法事务按正常路径接受；复位期间不得产生虚假 valid/响应
    precondition: 任意时刻施加 reset（脉宽与同步/异步关系按 RTL posedge reset）；输入可处于任意稳定值
    observation: 复位期间与释放后 io_*_valid/ready 输出、首个事务响应；SRAM 阵列内容无复位端口，其初态不属本层复位保证
    timing: 异步复位立即生效于接入 reset 的寄存器；未接入 reset 的寄存器/存储保持原值；释放后按各自流水延迟恢复
    source: inputs/rtl/Slice_3.sv#L2143-L2152,L10593-L10629; inputs/rtl/L2Slice_3.sv#L111-L144; inputs/rtl/CustomL1Hint_1.sv#L140-L149
    basis: inferred
    next_action: 确认复位合同：生效沿、最小脉宽、在途事务取消边界及未复位寄存器/阵列初态责任；当前仅按 RTL 复位分支推断
checkpoints:
  - id: CK-A-ACCEPT
    requirement: FC-A-ACCEPT
    stimulus: 复位后在不同地址 set/tag/source/alias 上发起合法 A 请求，并在 A 有效时同时给出预取请求，覆盖 ready 背压与连续请求
    observation: io_in_a_ready 与接受沿、预取接受条件、内部任务派生字段；比较源为输入请求历史与 SinkA 字段映射规则
    comparison: 逐请求比较被接受次数、地址拆分与字段传递；核对 A 优先时预取未丢失且随后被接受
  - id: CK-A-HIT-RESP
    requirement: FC-A-HIT-RESP
    stimulus: 构造命中同一行的读/写/原子请求并施加 D/B ready 背压与恢复
    observation: io_in_d_valid/bits_*、io_in_b_valid/bits_* 握手沿及稳定期字段
    comparison: 与独立输入请求身份/数据/顺序模型逐项比较；验证一个请求恰好一个响应且背压不丢不重
  - id: CK-A-C-CHANNEL
    requirement: FC-A-C-CHANNEL
    stimulus: 对在途行发起合法 C 通道请求（release/CMO 类）与 E 通道回收，包含背压与并发 B/D
    observation: io_in_c_ready/valid 接受与后续 B/D/E 响应、sink 回收
    comparison: 对照请求历史与协议响应规则，检查接受、释放与数据一致、无虚假回收
  - id: CK-M-ALLOC
    requirement: FC-M-ALLOC
    stimulus: 对冷地址发起缺失请求，覆盖同 line 重复请求、多 MSHR 占用与容量压力、不同 source 并发
    observation: D 通道完成顺序/数量、A/C 背压与 io_l2Miss；内部 MSHR 为不可直接观察项
    comparison: 独立 track 每个请求的完成义务（有界窗口内恰好一次），检查无泄漏/重复/死锁
  - id: CK-M-REFILL
    requirement: FC-M-REFILL
    stimulus: 对缺失行注入合法 CHI refill 首末 beat（dataID=0/2 及中间 beat），随后命中读取该行
    observation: D 通道返回数据与 refill 输入数据、io_dataRefill_valid/latency
    comparison: 以独立输入数据/协议映射计算期望 cache line 与响应数据，逐字节比较
  - id: CK-M-EVICT
    requirement: FC-M-EVICT
    stimulus: 填充/弄脏一个 set 的所有 way 后触发替换，观察写回与后续访问
    observation: io_out_tx_dat_* 的写回数据/地址/opcode/be 与后续命中/缺失结果
    comparison: 对照独立写回内容/地址模型与目录转移，检查脏行被写回且无额外写回
  - id: CK-T-REQ
    requirement: FC-T-REQ
    stimulus: 触发多类缓存缺失与 snoop 转发请求，施加 tx_req ready 背压并覆盖多 txnID 并发
    observation: io_out_tx_req_valid/bits_* 全字段与握手沿
    comparison: 与独立 CHI 字段映射/请求历史比较 txnID 唯一/复用规则与地址属性；检查背压保持与无丢包
  - id: CK-T-DAT-RSP
    requirement: FC-T-DAT-RSP
    stimulus: 触发 snoop 响应、脏行写回与数据转发，覆盖多 beat dataID 与 ready 背压
    observation: io_out_tx_rsp_* 与 io_out_tx_dat_* 全字段
    comparison: 与独立数据/响应模型逐 beat 比较 opcode/addr/dbID/txnID/be/data/dataCheck/poison 与顺序
  - id: CK-R-RSP-DAT
    requirement: FC-R-RSP-DAT
    stimulus: 注入合法 RXRSP 与 RXDAT 首/末/中间 beat，覆盖 respErr/poison/dataCheck 错误组合
    observation: 后续 D/TX/错误输出与 refill 后数据读取结果
    comparison: 以独立 CHI beat 解码与数据完整性模型计算结果，核对首末 beat 触发与 corrupt 传播
  - id: CK-R-SNP
    requirement: FC-R-SNP
    stimulus: 对已缓存与未缓存地址注入合法 snoop（含 retToSrc、doNotGoToSD 不同取值），覆盖与并发 A 请求
    observation: io_out_rx_snp_ready 接受、TXRSP/TXDAT 响应与 D 通道后果
    comparison: 与独立 snoop 期望（命中状态、响应类型、数据）比较；检查无关地址状态未被破坏
  - id: CK-R-CRED
    requirement: FC-R-CRED
    stimulus: 在需要 credit 的操作上观察 query 并为各 pCrd 槽返回 grant（含延迟与并发）
    observation: io_pCrd_*_query_valid/bits_pCrdType/bits_srcID 与 grant 握手
    comparison: 对照独立 credit 请求表检查类型/源 ID 与配对，无丢失或错误 grant 消费
  - id: CK-P-REQ
    requirement: FC-P-REQ
    stimulus: 在 A 空闲/忙两种情况下发送合法预取请求并触发缓存命中与缺失
    observation: io_prefetch_req_ready/valid、后续响应与缓存后果
    comparison: 与独立预取请求历史比较接受、优先级（A 优先）与响应完成义务
  - id: CK-P-TRAIN
    requirement: FC-P-TRAIN
    stimulus: 触发预取命中/缺失与 CDP 训练事件，覆盖不同 pfSource/reqSource/evict 信息
    observation: io_prefetch_train_valid/bits_* 与 io_cdp_triggers_valid/bits_*
    comparison: 对照独立事件模型比较 tag/set/vaddr/hit/prefetched/evict 与 cdp 字段；核对无无事件触发
  - id: CK-P-HINT
    requirement: FC-P-HINT
    stimulus: 触发 MSHR 与 SinkC 两类 hint 来源并施加 l1Hint ready 背压，覆盖 hint 队列压力
    observation: io_l1Hint_valid/bits_* 握手沿与稳定期
    comparison: 对照独立 hint 队列模型检查 sourceId/isKeyword/hasData/isDcache 与顺序，无丢失/重复
  - id: CK-E-ERROR
    requirement: FC-E-ERROR
    stimulus: 触发 L2 缺失、错误响应与 refill 完成事件
    observation: io_error_valid/bits_valid/bits_address、io_l2Miss、io_dataRefill_valid/bits_latency
    comparison: 对照事件历史核对置位时机/持续与地址；事件语义未确认部分标为 open，不作数值猜测
  - id: CK-E-PERF
    requirement: FC-E-PERF
    stimulus: 在确认性能计数定义前仅计划观察计数输出是否随事件变化；不设无依据的精确期望
    observation: io_perf_0/1/3..16_value 变化
    comparison: 需独立事件映射后才能逐事件比较；当前保持 open，不作为通过证据
  - id: CK-S-MBIST
    requirement: FC-S-MBIST
    stimulus: 对 18 个目标 array（7'h47..7'h58）及非目标 array、mbist_all 置起组合发起 MBIST 读写请求
    observation: MBIST 转发、ack 与 outdata 读回结果
    comparison: 对照独立 MBIST 地址/数据模型检查选择、写使能/be/addr 与读回；非目标 array 不产生转发
  - id: CK-S-RESET
    requirement: FC-S-RESET
    stimulus: 在空闲与有在途事务时施加 reset，释放后发起首个合法事务
    observation: 复位期间/释放后各 valid/ready 输出与首个事务及后续响应
    comparison: 对照复位合同检查无虚假 valid/响应、状态清零与首个事务正确；在途取消边界待确认
```

## 独立参考模型实现与依据边界

- **实现位置与接线**：`ut_project/model.py` 提供纯 Python 的 `Slice3ReferenceModel`、`TaggedSetCacheModel`、`RefillLineModel`、`MshrObligationChecker`、`CreditQueryModel` 及地址/奇偶/分类函数；`ut_project/env/__init__.py` 创建 `Slice3Env.reference_model`（别名 `model`），不导入 Picker，不读取 DUT actual 或顶层采样值来生成 expected。
- **固定配置与依据域**：48-bit A 地址、1024 sets、8 resident lines/set、512-bit cache line、256-bit CHI beat、16 MSHR 槽、32 个 dataCheck byte lane、`sliceId=2'h3`。这些值只适用于当前 staged `Slice_3`；全部规则状态为 `inferred`，性能/错误时序规则为 `open`，没有升级为 `confirmed`。
- **身份、单位与粒度绑定**：A source 是 8-bit 事务身份并原样返回 D；内部行坐标为 `tag[29:0]/set[9:0]/off[5:0]`；预取输入 `tag[31:0]/set[9:0]` 重排后丢弃 `set[1:0]`；RXDAT 用 `txnID[7:0]` 匹配 0..15，`dataID=0` 为 first、`1/3` 为 middle、`2` 为 last；refill 低半行取 first、高半行取 last；dataCheck 是每 byte 一个奇校验位；credit 槽 i 绑定 MSHR i，srcID 来自 RetryAck；缓存模型按 tag 记录驻留行，不以物理 way 号作为架构身份。
- **规范允许的实现自由度**：目录物理 way、满 8 行时的 replacement victim、MSHR 槽分配次序、允许的 merge/retry 次序、以及未确认的响应延迟不被固化为 expected。`TaggedSetCacheModel.fill` 在满集且调用方未独立选择 victim 时抛出 `ModelGapError`；`MshrObligationChecker` 只核验容量、占用唯一性和完成义务，不预测具体分配槽；缓存行结果按驻留/数据/脏位不变量比较。
- **规则来源表**：`MODEL_RULES` 为每条模型规则记录 design clause、`inferred/open`、适用域和限制；关键项包括 `RM-A-ADDRESS`（FC-A-ACCEPT/FC-E-ERROR/FC-T-REQ）、`RM-P-ADDRESS`（FC-P-REQ）、`RM-R-DAT`（FC-M-REFILL/FC-R-RSP-DAT）、`RM-R-SNP-ADDRESS`（FC-R-SNP/OP-04）、`RM-R-CRED`（FC-R-CRED）、`RM-T-TXNID`（FC-M-ALLOC/FC-T-REQ/OP-05）、`RM-E-L2MISS`（FC-E-ERROR）、`RM-P-HINT-CLASS`（FC-P-HINT）与 `RM-M-LINE-HISTORY`（FC-M-REFILL/FC-M-EVICT）。
- **关键已知样本与错误规则对照**：`ut_project/tests/test_reference_model.py` 标为 `selftest` + `modelcheck`。已知样本覆盖地址压缩/回填、预取重排与 A 优先、32-lane 奇校验固定向量、RXDAT 0/1/3/2 序列与低半/高半拼接、clean/respErr=01/10/11/poison/奇偶错误、snoop 坐标、8-way 驻留数据、credit 查询/grant、l2Miss 过滤、txnID 槽义务、hint D-cache 分类和 A source 唯一完成义务。每组同时构造单点错误规则（保留 bits[7:6]、错误 set 重排、忽略 A 优先、把奇校验改成偶校验、交换首末半行、把任意非零 respErr 判 corrupt、把 snoop ignored bits 混入 offset、用 source 扩展 srcID、忽略 channel/source 过滤、仅看 hint 低 6 bit 等），要求 `ut_check` 拒绝。
- **当前自检证据**：`RunToffee(targets=["tests/test_reference_model.py"])` 产出 `results/20261226T142139Z-bf04007c`，17 个模型自检节点全部 PASS；其中预取优先级用例直接调用 `Slice3ReferenceModel.expected_prefetch_ready`，奇校验用例以固定期望拒绝偶校验错误规则。此前 `results/20261226T141551Z-108c0d3f`（16 PASS）与 `results/20261226T085246Z-48c40cb1`（15 PASS）仅保留为历史记录。结果只证明模型函数和成对控制可执行，不证明真实 DUT 行为、功能覆盖或硬件通过。
- **仍未证明**：RXDAT 高 txnID nibble 的匹配规则、late/duplicate beat、D 响应 opcode/param/顺序、replacement victim、错误脉冲持续与 refill latency、性能计数事件映射、MBIST 精确宏时序、复位后在途事务取消边界，以及所有缺少独立协议文档的 inferred 要求。对应场景在后续阶段保持待测/open，不以模型自检替代真实 DUT 比较。

## 可观察性与剩余范围

- 直接可观察的顶层端口：TileLink `io_in_a/b/c/d/e_*`、`io_l1Hint_*`、`io_prefetch_req/train/resp_*`、`io_dataRefill_*`、
  `io_error_*`、`io_l2Miss`、CHI `io_out_tx_req/rsp/dat_*` 与 `io_out_rx_rsp/dat/snp_*`、`io_pCrd_0..15_query/grant`、
  `io_cdp_triggers_*`、`io_perf_*`、`boreChildrenBd_bore_*` 及 `sigFromSrams_*`/`mbist` 控制面。
- 不可直接观察项：目录/元数据/数据阵列内部内容、MSHR 分配表与流水级信号（需通过外部行为或覆盖计数间接推断）、
  SRAM 宏内部写时序与时钟/旁路效果（`array_*.sv` 为行为模型）、内部测试断言（全套 RTL 未包含 `assert`/`$error`/`$display`）。
- 依据状态：本规格全部 18 项 requirement 基于 staged RTL 与端口形状，17 项标为 `inferred`，仅 `FC-E-PERF` 标为 `open`（缺少性能事件/回绕定义）；不存在可标 `confirmed` 的条目。在用户提供独立接口/微架构/协议文档并重启盘点前，所有 PASS 只是候选一致性结果，报告交付必须保留这些未确认范围。
- 行为分组、场景矩阵与独立 oracle 设计已在前面阶段形成；参考模型已在 `ut_project/model.py` 实现并接入 `Slice3Env.reference_model`（别名 `model`），模型静态自检结果见 `results/20261226T142139Z-bf04007c`（17 PASS，仅 `selftest`/`modelcheck`，不计 DUT 功能覆盖或硬件通过）。全量场景用例、真实 DUT 比较与覆盖模型仍由后续阶段补齐，不声称任何行为已验证。

### 观察点精度清单

按 `observation-precision` 方法登记“内部语义宽度 / 实际导出端口 / 消费者需求”的差集；本表为后续分组与检查点设计输入，不表示任何项已验证。

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| OP-01 | 地址 bits[7:6] 与 48→46 压缩 | A/C 输入 address[47:0]；内部 tag[47:18]/set[17:8]/off[5:0]，bits[7:6] 不入任务；TXREQ 以 `io_sliceId=2'h3` 回填；`io_error_bits_address`={tag,set,off}（46-bit） | `io_in_a/c_bits_address[47:0]`、`io_out_tx_req_bits_addr[47:0]`、`io_error_bits_address[45:0]` | L1 按 48-bit 地址寻址；CHI 下游期望含 slice id 的 48-bit 地址；上层错误处理需还原原始地址 | 留下（inferred） | 独立 L2 地址映射/哈希规格确认 bits[7:6]∈slice id、本 slice 固定 2'h3 且 error 地址丢弃 bits[7:6] 符合合同 | 上层/系统地址映射负责人；未确认 | 不能把 error_bits_address 当作 address[45:0]，也不能断言任意 48-bit 地址的切片归属 |
| OP-02 | 预取 tag/set 重排与位宽 | 输入 tag[31:0]+set[9:0]；任务 tag[29:0]=tag[31:2]、set[9:0]={tag[1:0],set[9:2]}；set[1:0] 丢弃 | `io_prefetch_req_bits_tag/set`、`io_prefetch_train_bits_tag/set`、内部任务 | 预取 producer 按 tag/set 定位行；训练消费地址与命中结果需一致 | 留下（inferred） | 独立预取接口规格确认 tag/set 位域、set[1:0] 语义或合法输入约束（如必须为 0） | 上层预取模型/接口负责人；未确认 | 不能直接把预取输入 set 当期望行号，否则会伪造或掩盖命中 |
| OP-03 | TileLink source 与 CHI srcID | L1 source[7:0]（D 返回 source[7:0]）；CHI srcID/tgtID/homeNID 为 11-bit；pCrd query srcID 来自 RetryAck 的 srcid_retryack，不是 source 扩展 | `io_in_a/c_bits_source[7:0]`、`io_in_d_bits_source[7:0]`、`io_out_tx_req_bits_returnNID[10:0]`、`io_pCrd_i_query_bits_srcID[10:0]` | L1 用 source 区分事务；CHI 用 11-bit node id 路由；credit 需回填发起者 srcID | 留下（inferred） | 独立 TileLink/CHI node-ID 映射合同确认 8-bit source 与 11-bit srcID 无恒等关系、RetryAck srcID 来源与 grant 配对 | CHI/NoC 接口负责人；未确认 | 不能用 source==srcID 构造期望；credit 配对必须取自实际 RetryAck 观测 |
| OP-04 | snoop 地址编码 | snoop addr[44:0]；task tag=addr[44:15]、set=addr[14:5]、off={addr[2:0],3'h0}；addr[4:3] 未使用 | `io_out_rx_snp_bits_addr[44:0]`、内部 snoop task、后续 TXRSP/TXDAT | CHI snoop 发起者定位行；本层需与 A/C 的 tag/set 匹配 | 留下（inferred） | 独立 CHI snoop 地址编码/对齐合同确认位域与 bits[4:3] 合法值 | CHI 协议/LLC 负责人；未确认 | 不能把 snoop 地址直接当 A 地址或忽略对齐；命中期望需按确认编码构造 |
| OP-05 | txnID ↔ mshrId | CHI txnID[11:0]；MSHR 发出 txnID={4'h0,io_id[7:0]}；RXRSP/RXDAT 用 txnID[7:0] 匹配 MSHR 0..15 | `io_out_tx_req_bits_txnID[11:0]`、`io_out_rx_rsp/dat_bits_txnID[11:0]`、内部 MSHR | CHI 服务端原样回传 txnID；本层用低 8 位定位 MSHR；外部可能检查全 12 位唯一性 | 留下（inferred） | 独立 CHI txnID 分配合同确认高 4 位恒 0、低 8 位有效域 0..15 及复用规则 | 本层 MSHR 控制/CHI 协议负责人；未确认 | 不能假设任意 12-bit txnID 回传能匹配；高 4 位非零应判为不匹配 |
| OP-06 | 错误输出与 l2Miss/refill 语义 | `io_error_bits_valid`=l2TagError_s5\|toDS_error_s5；`io_error_valid`=task_s5_valid；地址 46-bit；无更细错误类别 | `io_error_valid/bits_valid/bits_address`、`io_l2Miss`、`io_dataRefill_valid/bits_latency` | 错误处理/RAS 需错误类别、持续时序与完整地址；上层分析需 miss/refill 事件语义 | 留下/承接 | 独立错误与性能规格确认 error 时序/持续、地址压缩、l2Miss 电平语义、refill latency 选取规则 | 负责人提供错误/性能规格；当前 open | 不能臆测 error 脉冲宽度或把 46-bit 地址直接当原始地址；l2Miss 不能当单拍脉冲 |
| OP-07 | 性能计数事件映射 | 16 个 6-bit 寄存器（无 reset），perf_0/1/3 来自 MSHRCtl，perf_4..16 来自 MainPipe；事件语义未知；无 perf_2 | `io_perf_{0,1,3..16}_value[5:0]` | 性能分析软件与上层依赖事件计数；验收需精确事件定义 | 承接（open） | 独立性能计数器事件映射、回绕与清零规格；缺少时只记录变化不作数值判据 | 负责人提供独立性能规格；状态 open | 不能声称性能计数正确或有意义，`FC-E-PERF` 保持 open |
| OP-08 | 内部目录/MSHR/数据与流水不可直接观察 | 目录 1024×8 行、512×148/128/16/8 阵列、4096×137 数据阵列、16 MSHR 状态、MainPipe/RequestArb/RequestBuffer 流水级 | 无直接顶层端口；只能经 D/B/TX/DAT/错误/性能/背压与覆盖计数间接体现 | 一致性验证需确认行状态、MSHR 分配与数据内容；上层消费者依赖命中/缺失/数据正确 | 留下 | 以外部行为（响应、顺序、数据、错误、背压）与成对控制间接验证，并用覆盖证据支撑；若合同要求更强可观察性则登记导出需求 | 本层验证环境 + 上层；未确认 | 内部错误可能仅表现为后续外部行为错误，检查点必须能区分顺序、数据与错误 |
| OP-09 | SRAM 与未复位寄存器初态 | SRAM 阵列无 reset；L2Slice.pipelineDataOutReg、error_bits_REG_*、perf REGs 无 reset；存在 RANDOMIZE_MEM_INIT/RANDOMIZE_REG_INIT 宏 | 无直接初态观测；仅经首个 MBIST/缓存访问结果与 io_* 输出体现 | 测试需可预测初态；架构/软件可能依赖复位后缓存为空且一致 | 留下 | 独立复位/初始化合同确认阵列初态、镜像加载或 MBIST/清零流程及未复位寄存器责任 | 系统/DFT/复位负责人；未确认 | 复位后首个访问的期望必须基于受控初态，不能假定阵列清零 |

## 规格复核记录

- 复核范围：本次资料模式为 `derive`，`UTProject(action="inspect")` 返回 `documents: {}`，没有可逐行映射的独立文本资料，故按 `guide_doc/ut_stages.md` 跳过逐行原文映射，仅对 staged RTL（`inputs/rtl/` 85 个文件）与分组、要求、检查点做一致性复核。
- 一致性核对：7 个 `behavior_groups`（FG-L1TL、FG-MISS、FG-CHI-TX、FG-CHI-RX、FG-PREFETCH-HINT、FG-ERROR-PERF、FG-MBIST-RESET）各自列出所属 FC，18 条 `requirements`（FC-*）每条只归一组且均含前提/行为/观察/时序/来源/依据；18 条 `checkpoints`（CK-*）各以 `requirement` 指向一条 FC，并给出合法刺激、观察端口与相位、独立比较规则及完成义务。
- 原文与文本对照：抽查 `inputs/rtl/RXDAT.sv`（first=dataID==0、last=dataID==2、mshrId=txnID[7:0]、corrupt 公式、refillBufWrite 每拍 data={2{data}}/beatMask={last,first}）、`inputs/rtl/TXREQ.sv`（addr 以 `io_sliceId` 回填 bits[7:6]、inflight 满阻塞 MSHR 入口）、`inputs/rtl/Slice_3.sv` L2143-L2188（仅 releaseBufResp_s3_valid 与 error_valid 接 reset，error_bits 与 perf 寄存无 reset），与规格陈述一致；被引用 RTL 文件及行号范围均在文件实际行数内。
- 本轮实际修正：未发现新的错链或遗漏需改动；阶段 2 已修正的地址 bits[7:6] 语义、预取 tag/set 重排、RXDAT beat/refill 语义与复位覆盖范围均已体现在当前正文。
- 待确认项：全部 18 条要求仍为 `inferred`（17）或 `open`（1，FC-E-PERF），无 `confirmed` 条目；观察点精度清单 OP-01..OP-09 的关闭条件、承接方与影响保持不变，需负责人提供独立接口/协议/微架构/性能文档后再升级依据。当前不得宣称硬件通过。
