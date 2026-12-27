# l2top 设计规格

## public-9b0eeb0a5 · DefaultConfig

`L2Top` · [来源和运行证据](../../../manifest/l2top.json)

当前顶层的错误报告接口已切换到 RERI。原 BEU 地址窗口沿用，但掩码、记录及中断语义需要独立核对。新版用例在顶层实际访问 RERI 头部和记录槽，检查写掩码、阻塞期间的响应保持、复位清除和三个外部错误源的双路选择。内部源 2 沿用真实连线。旧用例名称为追溯保留，BEU 专属预期不能证明 RERI 行为。历史回放只接受旧错误输入均未激活的向量，新增错误输入明确置零。

## 原工程合同与历史边界（task-000062）

旧基线的路径、端口与结论仅适用于记录版本。当前行为及变化以上文为准。

## 范围与来源

本规格描述本次增量续验的 DUT `l2top`。RTL 顶层模块为 `L2Top`，对应
public-9b0eeb0a5（commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，`DefaultConfig`）的生成 RTL
（CIRCT firtool-1.162.0-param）。本次输入相对 task-4 旧基线存在 RTL 变化；旧规格和旧结论只作为
历史线索，不能直接作为本次输入的有效证据。

- 输入盘点：`ut_project/results/input_inventory.json`；基线：`baseline.json`；增量差异：`rtl-delta.json`。
- RTL 来源：`inputs/rtl/`，共 324 个 `.sv` 文件、197,969 物理行（见 `COVERAGE-POLICY.json`）。
- 资料模式：`document_mode = derive`；`documents = {}`，工作区没有启动时提供的独立设计/协议文档，也没有 PDF 或 `outside_review` 依赖字段。
- 因此本轮**没有任何 `confirmed` 来源**：所有要求都从 RTL 推断（`inferred`）或保持待确认（`open`），不得把本规格、测试骨架或 RTL 头文件当作独立依据。后续取得独立接口/协议/微架构合同后，须重新启动盘点并复核 `basis`。
- 主要 RTL 依据：`inputs/rtl/L2Top.sv`（顶层封装，L46-L501 端口、L932-L1033 顶层寄存器、L1105-L2423 实例与直通）、`inputs/rtl/ResetGen.sv`、`inputs/rtl/DelayN_242.sv`、`inputs/rtl/DelayNWithValid_167.sv`、`inputs/rtl/IntBuffer.sv`、`inputs/rtl/TLRERIErrorAdapter.sv`、`inputs/rtl/RERIErrorAdapter.sv`、`inputs/rtl/ErrorRecordInterface.sv`、`inputs/rtl/ErrorRecordInfo.sv`、`inputs/rtl/ErrorRecordHead.sv`、`inputs/rtl/CoupledL2.sv`、`inputs/rtl/CustomL1L2Fabric.sv`、`inputs/rtl/TLXbar_5.sv`。
- 旧静态审查 `ut_project/docs/reviews/l2top-static-review.md` 基于 task-4 输入，仍含已删除文件引用；本阶段只作为历史线索，待 `static_bug_analysis` 阶段按本次输入复核。

## DUT、参数与版本

- DUT：`l2top`（RTL top `L2Top`，Python 导出名 `L2TopDut`）。
- 版本：public-9b0eeb0a5，commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，`DefaultConfig`；RTL 由 CIRCT firtool-1.162.0-param 生成。
- 参数：`L2Top` 及内层生成模块均**无 `parameter` 声明**，配置在生成期固定；以下位宽/实例数即本次唯一配置。
- 顶层实例层次（均在 `L2Top.sv` 内直接实例化）：

| 实例 | 模块 | 行号 | 顶层角色 |
|---|---|---|---|
| `inner_l1_l2_fabric` | `CustomL1L2Fabric` | L1105-L1421 | L1/PTW 请求汇聚与投机跟踪，输出 0..3 到 CoupledL2 |
| `inner_xbar` | `TLXbar_5` | L1422-L1530 | MMIO/RERI 地址译码与路由（2 入 3 出） |
| `inner_reri` | `TLRERIErrorAdapter` | L1531-L1565 | xbar out_0 的 RERI 寄存器接口与错误记录/中断适配 |
| `inner_ptw_to_l2_buffer` | `TLBuffer_6` | L1566-L1613 | PTW→fabric 缓冲（输入 3） |
| `inner_i_mmio_buffer` | `TLBuffer_11` | L1614-L1661 | I-MMIO→xbar 缓冲（in_0 侧） |
| `inner_intBuffer` | `IntBuffer` | L1662-L1667 | RERI NMI 1 拍寄存 |
| `inner_l2cache` | `CoupledL2` | L1668-L1994 | L2 缓存核心与 CHI 链路 |
| `inner_buffers` | `TLBuffer_11` | L1995-L2042 | xbar in_0 前缓冲 |
| `inner_buffers_1` | `TLBuffer_11` | L2043-L2090 | i_mmio→inner_buffers 缓冲 |
| `inner_buffers_2` | `TLBuffer_7` | L2091-L2138 | auto_inner_buffers_in→xbar in_1 后缓冲 |
| `inner_buffers_3` | `TLBuffer_7` | L2139-L2186 | auto_inner_buffers_in 前缓冲 |
| `inner_buffers_4` | `TLBuffer_16` | L2187-L2230 | xbar out_0→RERI 缓冲 |
| `inner_buffers_5` | `TLBuffer_16` | L2231-L2274 | xbar out_1→auto_inner_buffers_out 缓冲 |
| `inner_buffer` | `TLBuffer_18` | L2275-L2322 | xbar out_2→CoupledL2 mmioBridge 缓冲 |
| `inner_resetDelayN` | `DelayN_242` | L2323-L2327 | 复位向量 5 级移位延迟 |
| `inner_io_clintTime_toCore_pipMod` | `DelayNWithValid_167` | L2328-L2335 | CLINT time 1 拍流水 |
| `resetGen` | `ResetGen` | L2336-L2343 | 内部复位生成 |

## 时钟与复位

- **时钟**：全模块单一 `clock`，所有时序逻辑在 `posedge clock` 采样；`DelayN_242`、顶层寄存器块、`ResetGen`、`DelayNWithValid_167`、`IntBuffer`、`TLRERIErrorAdapter`、`RERIErrorAdapter`、`ErrorRecordInterface` 及各 TL 缓冲均使用该时钟。顶层无时钟门控/时钟分频逻辑（`io_dft_cgen` 只送给 `CoupledL2`）。
- **外部复位**：`reset` 为高有效输入。`ResetGen` 产生内部 `_resetGen_o_reset`（`ResetGen.sv` L55-L83）：
  - 功能模式（`io_dft_reset_mode=0`、`io_dft_reset_scan_mode=0`）：复位源 `_real_reset_T_1 = reset`。`reset=1` 时异步置位 `pipe_reset=3'b111`，此后每个 `posedge clock` 左移 `{pipe_reset[1:0], 1'b0}`；`o_reset = pipe_reset[2]`，故 `reset` 撤销后还需 **3 个时钟上升沿** 才撤销内部复位。
  - DFT 复位模式：`io_dft_reset_mode=1` 时复位源改为 `~io_dft_reset_lgc_rst_n`（异步）；`io_dft_reset_scan_mode=1` 时 `o_reset` 直接组合等于 `~io_dft_reset_lgc_rst_n`（绕过移位链）。两种 DFT 控制同时为 0 才是功能模式。
- **复位分发**：`_resetGen_o_reset` 同时驱动 `reset_core` 输出（L2423）和全部内层实例的 `reset` 端口（`CoupledL2`、`CustomL1L2Fabric`、`TLXbar_5`、`TLRERIErrorAdapter`、各 `TLBuffer`、`IntBuffer`、`DelayNWithValid_167`）。因此外部 `reset` 有效后，`reset_core` 与内层复位同相；`reset` 撤销后它们仍保持有效约 3 拍。
- **有复位值的寄存器**（推断值）：`inner_io_cpu_critical_error_toTile_REG=0`、trace `groups_{0,1,2}_valid_REG=0`、`inner_hartIsInReset=1`（L1015-L1032）；`IntBuffer.REG_0=0`（`IntBuffer.sv` L53-L80）；`DelayNWithValid_167.valid_REG=0`（`DelayNWithValid_167.sv` L55-L66）；RERI 记录控制寄存器的 `ELSE` 复位为 1、其余控制位为 0，记录 status/address/timestamp 与 `timestampCounter` 复位为 0（`RERIControl_dcachedataModule.sv` L71-L93；`RERIStatus_dcachedataModule.sv` L88-L107；`ErrorRecordInterface.sv` L144-L150）。复位值来自 RTL 推断，尚无独立合同确认。
- **无复位（不可复位）寄存器**：`inner_io_msiInfo_toCore_valid_REG/bits_r`、`inner_io_cpu_wfi_toTile_REG`、`inner_io_l3Miss_toCore_REG`、trace `fromEncoder_REG_enable/stall`、trace `priv_r/mstatus_REG/trap_r_cause/trap_r_tval/iretire_REG/itype_REG/ilastsize_r/iaddr_r`（L932-L1013）以及 `DelayN_242` 的 5 级流水（`DelayN_242.sv` L52-L63）均无复位。合法前提：复位释放后必须先驱动输入并经过相应拍数，否则这些输出/内部状态在仿真中可能为随机初值（`RANDOMIZE_REG_INIT`）或 X，不能直接断言为 0。
- **复位向量**：`io_reset_vector_fromTile[47:0]` 经 `DelayN_242` 的 5 个串联寄存器（`REG`→`REG_1`→…→`REG_4`）输出到 `io_reset_vector_toCore`，延迟 **5 拍**，且该延迟链不被 `_resetGen_o_reset` 清零（L2323-L2327；`DelayN_242.sv` L46-L89）。复位释放后前 5 拍 `toCore` 值不可信。

### 接口与位宽（方向、规模）

所有 `auto_inner_*` 端口都是 L2Top 顶层物理导出端口，方向以 L2Top 为视角（`input`=外部驱动进入 L2Top）。下表中 TL 通道按 TileLink 命名：A（请求，入）、B/C（探测/释放，出/入）、D（响应，出）、E（授权，入），握手为 `valid/ready`，仅在 `valid && ready` 的时钟上升沿记一次传输。

| 接口组 | 方向/规模 | 关键位宽与备注 |
|---|---|---|
| `clock` / `reset` / `reset_core` | 输入 / 输入 / 输出 | 各 1 bit；`reset_core` 等于内部复位 |
| `auto_inner_l1_l2_fabric_in_0`、`_1` | L1 端口 0/1，A/B/C/D/E | A：opcode 4b、param 3b、size 3b、source 6b、address 48b、user_alias 2b、user_vaddr 44b、reqSource 5b、needHint 1b；B：param 2b、address 48b、data 256b；C：opcode 3b、param 3b、size 3b、source 6b、address 48b、data 256b、corrupt；D：opcode 4b、param 2b、size 3b、source 6b、sink 10b、denied、echo_isKeyword、data 256b、corrupt；E：sink 10b |
| `auto_inner_l1_l2_fabric_in_2` | L1 端口 2，仅 A/D | A：opcode 4b、param 3b、size 3b、source 4b、address 48b、user_alias 2b、reqSource 5b、corrupt；D：opcode 4b、param 2b、size 3b、source 4b、sink 10b、denied、data 256b、corrupt；**无 B/C/E** |
| `auto_inner_l1_l2_fabric_spec_sink_in_*` | candidate 0..2（入）、resolve 0..2（入） | candidate：valid、vaddr 50b、paddr 48b、grow 2b、id 4b、alias 50b、prefetch、channel 2b，ready 输出；resolve：valid、id 4b、commit。**当前顶层和 fabric 均无 committed 输出端口** |
| `auto_inner_l2cache_l3_pf_recv_in_*` | 入 | addr 64b、addr_valid、pf_en |
| `auto_inner_l2cache_pf_recv_in_*` | 入 | addr 64b、pf_source 5b、addr_valid |
| `auto_inner_ptw_to_l2_buffer_in_*` | PTW→fabric，A（入）/D（出） | A：opcode 4b、param 3b、size 3b、source 4b、address 48b、reqSource 5b、mask 32b、data 256b、corrupt；D：opcode 4b、param 2b、size 3b、source 4b、sink 10b、denied、data 256b、corrupt。**mask/data 在 L2Top 内未转发到 fabric**（L1600-L1601） |
| `auto_inner_i_mmio_buffer_in_*` | I-MMIO→xbar，A（入）/D（出） | A 输入仅 param 3b、address 48b、memPageType_NC 1b、memBackType_MM 1b、corrupt；opcode/size/source/mask/data 在 L2Top 内固定为 `4'h4`(Get)、`2'h3`、`1'h0`、`8'hFF`、`64'h0`（L1619-L1627）。D 输出：opcode 4b、param 2b、size 2b、source 1b、sink 1b、denied、data 64b、corrupt |
| `auto_inner_buffers_in_*` | 外部→xbar in_1，A（入）/D（出） | A：opcode 4b、param 3b、size 2b、source 4b、address 48b、memBackType_MM 1b、memPageType_NC 1b、mask 8b、data 64b、corrupt；D：opcode 4b、param 2b、size 2b、source 4b、sink 1b、denied、data 64b、corrupt |
| `auto_inner_buffers_out_*` | xbar out_1→外部，A（出）/D（入） | A：opcode 4b、param 3b、size 2b、source 5b、address 30b、mask 8b、data 64b、corrupt；D：opcode 4b、param 2b、size 2b、source 5b、sink 1b、denied、data 64b、corrupt |
| `auto_inner_intBuffer_out_0` | 输出 | 1 bit，`RERIErrorAdapter.io_nmi`（UEC notification）经 `IntBuffer` 寄存 1 拍；内部复位值为 0 |
| `auto_inner_reri_extern_interrupt_source_out_0` | 输出 | 1 bit，`RERIErrorAdapter.io_extern_interrupt`（CE 或 UED notification）组合直出，无顶层寄存 |
| `auto_inner_{nmi,plic,debug,clint}_int_*` | 中断直通 | nmi 2 路、plic 2 路（`plic_int_in_{0,1}_0`→`out_{0,1}_0`）、debug 1 路、clint 2 路；均与 RERI 中断输出分开 |
| `io_reri_errors_source_{0,1,3}_*` | 错误输入 | 每路 valid 1b、errorPaddr 48b、severity 2b、errorSource 1b（L285-L296）；source 2 由 `CoupledL2.io_error_valid/io_error_address[45:0]` 内部提供，valid 时 severity 强制为 `2'b11`、paddr 零扩展为 `{2'h0, address}`（L1556-L1558） |
| `io_reset_vector_fromTile` / `_toCore` | 入 / 出 | 各 48b，经 `DelayN_242` 延迟 5 拍 |
| `io_hartId_fromTile` / `_toCore` | 入 / 出 | 各 64b，组合直通 |
| `io_msiInfo_fromTile_{valid,bits}` / `_toCore_*` | 入 / 出 | valid 1b、bits 12b；寄存 1 拍，bits 仅在 valid 时更新 |
| `io_msiAck_fromCore` / `_toTile` | 入 / 出 | 1b，组合直通 |
| `io_cpu_wfi_fromCore` / `_toTile` | 入 / 出 | 1b，寄存 1 拍（无复位） |
| `io_cpu_critical_error_fromCore` / `_toTile` | 入 / 出 | 1b，寄存 1 拍（复位值 0） |
| `io_hartIsInReset_resetInFrontend` / `_toTile` | 入 / 出 | 1b，寄存 1 拍（复位值 1） |
| `io_traceCoreInterface_*` | core 编码器侧，双向 | `fromCore_toEncoder_{priv 3b, mstatus 64b, trap_cause 64b, trap_tval 50b, groups_0..2}`；每组 `valid、iaddr 50b、itype 4b、iretire 8b、ilastsize`。`fromEncoder_{enable,stall}` 为入→1 拍延迟输出到 `fromCore_fromEncoder_*` |
| `io_l2Miss` | 输出 | 1b，`CoupledL2.io_l2Miss` 直出 |
| `io_l3Miss_fromTile` / `_toCore` | 入 / 出 | 1b，寄存 1 拍（无复位） |
| `io_clintTime_fromTile_{valid,bits}` / `_toCore_*` | 入 / 出 | valid 1b、bits 64b；经 `DelayNWithValid_167` 延迟 1 拍，valid 复位 0，bits 仅在 valid 时更新 |
| `io_chi_*` | CHI 链路，双向 | req flit 162b、rsp flit 73b、dat flit 422b、snp flit 115b；每通道 flitv/flitpend/lcrdv；另 `txsactive/rxsactive`、`syscoreq/syscoack`、`tx_linkactivereq/tx_linkactiveack`。全部直通到 `CoupledL2` |
| `io_nodeID` | 输入 | 11b，直通 `CoupledL2` |
| `io_pfCtrlFromCore_*` | 输入 | 5 个 1b 使能（l2_pf_master_en、l2_pf_recv_en、l2_pbop_en、l2_vbop_en、l2_cdp_en）+ `l2_pf_delay_latency` 10b |
| `io_l2_tlb_req_*` | TLB 请求/响应 | req：valid、vaddr 50b、fromHwPrefetch（接 `CoupledL2.isPrefetch`）；resp：valid、paddr_0 48b、pbmt_0 2b、miss、excp_0_{gpf,pf,af}_ld |
| `io_l2_pmp_resp_{ld,mmio}` | 输入 | 各 1b，接 `CoupledL2.io_l2_tlb_req_pmp_resp_{ld,mmio}` |
| `io_l2_hint_{0,1}_*` | 输出 | valid、sourceId 4b（内部 8b 截断为 `[3:0]`）、isKeyword |
| `io_l2_fdbk_pf_ctrl_*Degree` | 输出 | streamDegree/strideDegree/bertiDegree/smsDegree，各 2b |
| `io_perfEvents_1..68_value` | 输出 | 各 6b；其中 3/20/37/54 恒 `6'h0`（L2419-L2422），其余来自 `CoupledL2.io_perf_N_value` |
| `io_dft_ram_*` / `io_dft_cgen` | 输入 | hold、bypass、bp_clken、aux_clk、aux_ckbp、mcp_hold、cgen，各 1b，直通 `CoupledL2` |
| `io_dft_reset_*` | 输入 | lgc_rst_n、mode、scan_mode，各 1b，接 `ResetGen` |

## 内部数据通路与责任边界

本 DUT 是瓦片 L2 子系统的顶层封装，既包含 L2 顶层自有逻辑（复位生成、跨核/瓦片寄存级、组合直通、常量与位宽裁剪、各内层模块互连），也通过实例化把大量缓存与协议语义委托给内层模块。验证须区分“L2Top 自有逻辑”与“内层模块行为”。

### 连通拓扑（由 L2Top.sv 实例端口连接推断）

- **L1/PTW 路径**：`auto_inner_l1_l2_fabric_in_{0,1,2}` 直接接 `CustomL1L2Fabric.auto_in_{0,1,2}`；`auto_inner_ptw_to_l2_buffer_in_*` 经 `TLBuffer_6 inner_ptw_to_l2_buffer` 接 `CustomL1L2Fabric.auto_in_3`。`CustomL1L2Fabric.auto_out_{0,1,2,3}` 直接接 `CoupledL2.auto_in_{0,1,2,3}` 的 A/B/C/D/E 对应通道（L1105-L1421、L1566-L1613、L1668-L1994）。`spec_sink_in_{candidate,resolve}_*` 直接接 `CustomL1L2Fabric.auto_spec_sink_in_*`（L1385-L1420）；当前接口没有 `committed` 输出端口。
- **MMIO/RERI xbar 路径**：`inner_i_mmio_buffer`（TLBuffer_11）→`inner_buffers_1`（TLBuffer_11）→`inner_buffers`（TLBuffer_11）→`TLXbar_5.auto_in_0`；`auto_inner_buffers_in_*`→`inner_buffers_3`（TLBuffer_7）→`inner_buffers_2`（TLBuffer_7）→`TLXbar_5.auto_in_1`。xbar 三个输出：`out_0`→`inner_buffers_4`（TLBuffer_16）→`TLRERIErrorAdapter`；`out_1`→`inner_buffers_5`（TLBuffer_16）→`auto_inner_buffers_out_*`；`out_2`→`inner_buffer`（TLBuffer_18）→`CoupledL2.auto_mmioBridge_mmio_in_*`（L1422-L1530、L1995-L2322）。地址译码规则在 `TLXbar_5.sv` 内（L170-L309），本规格不重述其全部位模式，只登记为协议/地址映射合同缺口。
- **RERI/中断路径**：`TLRERIErrorAdapter`（`inner_reri`）接收 xbar out_0（A/D）与顶层 `io_reri_errors_source_{0,1,3}`，并由 `CoupledL2` 内部提供 source 2（`io_error_valid/io_error_address[45:0]`，valid 时 severity 强制为 `2'b11`）。适配器把事件写入 8 个记录中的对应记录：source 0 的 `errorSource=1/0` 对应 record 0/1，source 1 的 `errorSource=1/0` 对应 record 2/3，source 2 对应 record 4，source 3 的 `errorSource=0/1` 对应 record 6/7，record 5 没有硬件事件输入。`RERIErrorAdapter.io_nmi`（UEC notification）经 `IntBuffer` 寄存 1 拍输出到 `auto_inner_intBuffer_out_0`；`io_extern_interrupt`（CE 或 UED notification）直出到 `auto_inner_reri_extern_interrupt_source_out_0`（L1531-L1565、L1662-L1667）。
- **CHI 与 TLB/预取/性能/DFT**：`CoupledL2` 的 `io_lcreditCHI_*`、`io_l2_tlb_req_*`、`io_l2_fdbk_*`、`io_l2_hint_*`、`io_pfCtrlFromCore_*`、`io_dft_*`、`io_perf_*` 与顶层同名端口直连（L1853-L1994、L2401-L2418）；顶层 `io_l2_tlb_req_req_bits_fromHwPrefetch` 接 `CoupledL2.io_l2_tlb_req_req_bits_isPrefetch`，`io_l2_tlb_req_resp_bits_pbmt_0` 接 `CoupledL2.io_l2_tlb_req_resp_bits_pbmt`。
- **已知连线注意点**：`auto_inner_buffers_in_a_bits_user_memBackType_MM` 与 `..._memPageType_NC` 在 `inner_buffers_3` 入口被交换（L2149-L2150），在 `TLXbar_5.auto_in_1` 入口再次交换（L1432-L1433）；两次交换净效果为恒等映射，已按观察精度清单 `OP-BUFFERS-MEMTYPE` 关闭为结构证明，但后续改动须重新核对。

### 责任矩阵

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明 / 上层承接 |
|---|---|---|---|
| 行为族（FG） | 来源与本层责任 | 关联 FC | 尚未证明 / 上层承接 |
|---|---|---|---|
| 复位生成与复位向量 | `ResetGen` 生成内部复位并驱动 `reset_core` 与内层复位；`DelayN_242` 5 级延迟复位向量 | FC-RESETGEN, FC-RSTVEC | 复位源/释放时序、DFT 模式优先级、复位向量延迟与是否清空缺少独立合同 |
| 核-瓦片寄存级 | `L2Top.sv` 对 MSI、WFI、critical_error、hartIsInReset、l3Miss、CLINT time 做 1 拍寄存/流水，含使能保持与复位值 | FC-MSI-STAGE, FC-WFI-STAGE, FC-CRITERR-STAGE, FC-HARTRESET-STAGE, FC-L3MISS-STAGE, FC-CLINT-STAGE | 握手/valid 保持、无复位字段初值与复位值缺少独立接口合同 |
| trace 编码器 | `L2Top.sv` 寄存 fromEncoder enable/stall、mstatus、groups valid/iretire/itype，并按 valid/itype 条件捕获 iaddr/ilastsize/priv/trap | FC-TRACE-ENC, FC-TRACE-REG, FC-TRACE-CAPTURE | trace 接口合同确认 valid 保持、trap 捕获条件与复位值 |
| 组合直通与裁剪 | `L2Top.sv` 直通 hartId、msiAck、中断；hint valid/isKeyword 直通并截断 sourceId 为 4b | FC-TOPPASS, FC-HINT | 直通极性与 hint 4b 裁剪是否为预期未确认；高 4 位不可观察 |
| CHI 链路 | `L2Top.sv` 把 CHI flit/credit/linkactive/sysco 与 nodeID 接到 `CoupledL2` | FC-CHI-FLIT, FC-CHI-CTRL, FC-NODEID | CHI 协议握手、credit、linkactive 与 nodeID 编码缺少独立合同 |
| L1-L2 数据通路 | `L2Top.sv` 集成 `CustomL1L2Fabric`、`TLBuffer_6`、`CoupledL2`，连接 L1 三端口与 PTW | FC-L1L2-0, FC-L1L2-1, FC-L1L2-2, FC-PTW-PATH | TileLink 协议语义、响应完成上界与 PTW mask/data 未转发需合同确认 |
| MMIO 与 RERI 路由 | `i_mmio_buffer` 固定 64 位 Get，`buffers_in/out` 经 `TLXbar_5` 路由到 RERI/外部/mmioBridge | FC-IMMIO-0, FC-BUFFERS-1, FC-XBAR-ROUTE, FC-MMIO-BRIDGE | xbar 地址映射、TLBuffer 背压行为、RERI 寄存器与 mmioBridge 语义缺少独立合同 |
| 投机执行接口 | `spec_sink_in_{candidate,resolve}_*` 直连 `CustomL1L2Fabric`；当前无 `committed` 输出 | FC-SPECSINK | candidate/resolve 语义、接受/撤销时序与完成可观察性缺少独立合同 |
| L2 缓存核心 | 实例化 `CoupledL2`；导出响应、错误与 l2Miss | FC-L2-RW, FC-L2-ERR, FC-L2-MISS | 缓存一致性/协议 oracle、错误上报与 miss 定义缺少独立合同 |
| RERI 与中断（ID 保留 FG-BEU） | 实例化 `TLRERIErrorAdapter`、`RERIErrorAdapter`、`ErrorRecordInterface` 与 `IntBuffer`；错误记录、寄存器映射、CE/UED/UEC 通知与 NMI 1 拍寄存 | FC-BEU-ERR, FC-BEU-REG, FC-INTBUF | RERI 寄存器/通知/错误事件与中断语义缺少独立合同；旧 BEU 行为不再适用 |
| 预取控制与 TLB | `L2Top.sv` 导出 `pfCtrlFromCore_*`、`pf_recv`、`fdbk`、`l2_tlb_req`、`pmp_resp` | FC-PF-CTRL, FC-PF-RECV, FC-PF-FDBK, FC-TLB-IF | 预取与 TLB 合同缺少独立依据；`pf_recv` 无 ready 握手 |
| DFT 与 SRAM 控制 | `L2Top.sv` 将 `io_dft_ram_*`/`io_dft_cgen` 直通到 `CoupledL2`；复位 DFT 由 `ResetGen` 处理 | FC-DFT-SRAM | DFT/测试模式合同未提供；功能模式默认非激活 |
| 性能事件 | `L2Top.sv` 导出 68 路 perfEvents；3/20/37/54 恒 0 | FC-PERF-CONST, FC-PERF-EVENTS | 事件定义与采样时刻合同未提供，仅常量 0 可直接判定 |

### 不在本 DUT 责任内

- L1 核心/缓存侧合法请求的产生与合法性（由 L1 producer 承担）。
- L3/内存侧与 CHI 对端响应（由下游内存/互联环境承担）。
- TLB/PMP 查询结果（由 TLB/PMP 提供）。
- 时钟生成与外部复位源；DFT 扫描控制器的测试模式行为。
- `CoupledL2`/`CustomL1L2Fabric`/`TLRERIErrorAdapter`/`RERIErrorAdapter`/`ErrorRecordInterface`/`TLXbar_5` 的内部算法本身不由 L2Top 顶层“重新证明”，但顶层连通与接口契约仍是本 DUT 责任。
- `TLXbar_5` 的完整地址译码位模式与 `CustomL1L2Fabric` 的内部仲裁/投机跟踪算法由对应子模块合同承接，顶层只证明连通与可观察端口行为。

## 时序与寄存器行为（逐项）

下表均由 `L2Top.sv` L932-L1033 的 `always` 块、L1531-L1667 的 RERI/IntBuffer 连接与各子模块源码推断；`复位值` 一栏的“无”表示该寄存器不在复位块内，仿真初值取决于 `RANDOMIZE_REG_INIT`。

| 输出/内部寄存器 | 输入 | 更新条件 | 复位值 | 延迟 | 来源 |
|---|---|---|---|---|---|
| `io_msiInfo_toCore_valid` / `_bits` | `io_msiInfo_fromTile_valid` / `_bits` | valid 每拍更新；bits 仅当 `fromTile_valid=1` 更新 | 无 | 1 拍 | L932-L933、L963-L965、L2352-L2353 |
| `io_cpu_wfi_toTile` | `io_cpu_wfi_fromCore` | 每拍 | 无 | 1 拍 | L934-L935、L966、L2355 |
| `io_cpu_critical_error_toTile` | `io_cpu_critical_error_fromCore` | 每拍 | 0 | 1 拍 | L936-L938、L1015-L1017、L1024、L2356 |
| `io_l3Miss_toCore` | `io_l3Miss_fromTile` | 每拍 | 无 | 1 拍 | L939、L967、L2400 |
| `io_hartIsInReset_toTile` | `io_hartIsInReset_resetInFrontend` | 每拍 | 1 | 1 拍 | L961、L1015-L1021、L1031、L2357 |
| `fromCore_fromEncoder_enable` / `_stall` | `toTile_fromEncoder_enable` / `_stall` | 每拍 | 无 | 1 拍 | L940-L941、L968-L971、L2358-L2361 |
| `toTile_toEncoder_trap_cause` / `_tval` | `fromCore_toEncoder_trap_cause` / `_tval` | 仅当同拍输入 `groups_0_valid=1` 且 `fromCore groups_0_bits_itype∈{1,2}` | 无 | 1 拍（未捕获时保持） | L942-L943、L972-L979、L2366-L2369 |
| `toTile_toEncoder_priv` | `fromCore_toEncoder_priv` | 仅当 `groups_0_valid` | 无 | 1 拍（未捕获时保持） | L944、L980-L982、L2362-L2363 |
| `toTile_toEncoder_groups_0_bits_iaddr` / `_ilastsize` | 对应输入 | 仅当 `groups_0_valid` | 无 | 1 拍（未捕获时保持） | L949-L950、L983-L986、L2372-L2379 |
| `toTile_toEncoder_groups_1_bits_iaddr` / `_ilastsize` | 对应输入 | 仅当 `groups_1_valid` | 无 | 1 拍（未捕获时保持） | L954-L955、L998-L1002、L2382-L2389 |
| `toTile_toEncoder_groups_2_bits_iaddr` / `_ilastsize` | 对应输入 | 仅当 `groups_2_valid` | 无 | 1 拍（未捕获时保持） | L959-L960、L1008-L1012、L2392-L2399 |
| `toTile_toEncoder_mstatus` | `fromCore_toEncoder_mstatus` | 每拍 | 无 | 1 拍 | L945、L988-L989、L2364-L2365 |
| `toTile_toEncoder_groups_{0,1,2}_bits_iretire` / `_itype` | 对应输入 | 每拍 | 无 | 1 拍 | L947-L948、L952-L953、L957-L958、L990-L1007、L2374-L2378、L2384-L2388、L2394-L2398 |
| `toTile_toEncoder_groups_{0,1,2}_valid` | `fromCore_toEncoder_groups_*_valid` | 每拍 | 0 | 1 拍 | L946、L951、L956、L1015-L1020、L1025-L1030、L2370、L2380、L2390 |
| `io_clintTime_toCore_valid` / `_bits` | `fromTile_valid` / `_bits` | valid 每拍；bits 仅当 `fromTile_valid=1` | valid=0；bits 无 | 1 拍 | L2328-L2335；`DelayNWithValid_167.sv` L55-L91 |
| `io_reset_vector_toCore` | `io_reset_vector_fromTile` | 每拍移位 | 无 | 5 拍 | L2323-L2327；`DelayN_242.sv` L52-L63 |
| `auto_inner_intBuffer_out_0` | `_inner_reri_io_nmi`（RERI UEC notification） | 每拍 | 0 | 1 拍 | L1662-L1666；`IntBuffer.sv` L53-L80 |
| `auto_inner_reri_extern_interrupt_source_out_0` | `RERIErrorAdapter.io_extern_interrupt`（CE 或 UED notification） | 无顶层寄存器；由 RERI 记录状态与控制寄存器组合产生 | RERI 记录复位后为 0（推断） | 组合（同拍） | L1563-L1565；`RERIErrorAdapter.sv` L103-L109；`ErrorRecordInfo.sv` L370-L379 |
| RERI 记录状态/地址/时间戳 | `io_reri_errors_source_{0,1,2,3}` 或 xbar out_0 寄存器写 | 事件在上升沿按 record 映射捕获；寄存器写按字节 mask 更新 | status/address/timestamp=0；control ELSE=1、其余位=0 | 事件后下一拍可读；通知组合可见 | L1531-L1565；`RERIErrorAdapter.sv` L28-L109；`ErrorRecordInterface.sv` L144-L401；`ErrorRecordInfo.sv` L102-L379 |
| `reset_core` | `ResetGen.o_reset` | 异步置位 + 3 拍移位撤销（功能模式） | 复位时 1 | 组合（随内部复位） | L2336-L2343、L2423；`ResetGen.sv` L55-L83 |

## 观察点精度清单

三向核对：规格语义（当前无独立文档，仅以 RTL 推断作候选）／源码读写者（`L2Top.sv` 赋值与实例连接）／实际导出端口。分类与关闭条件按 observation-precision 方法记录；“保持”表示正确性尚未建立，不表示已确认缺陷。

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OP-RESETCORE | 内部复位与 `reset_core` | 1b | `reset_core`、`_resetGen_o_reset`（内部） | core 复位与内层复位 | 保持（inferred） | 独立复位/DFT 合同确认生效沿、3 拍释放与 DFT 旁路 | SoC 复位/DFT 规格 | 不能宣称复位时序已确认 |
| OP-RSTVEC | 复位向量延迟 | 48b，5 级无复位移位 | `io_reset_vector_toCore` | core 复位向量 | 保持（inferred） | 确认延迟拍数、复位是否应清空流水 | SoC 复位规格 | 复位释放后前 5 拍不可直接断言 |
| OP-HINT-SRCID | L2 hint sourceId | 内部 8b → 端口 4b（`[3:0]`） | `io_l2_hint_{0,1}_bits_sourceId` | tile 侧 hint 消费者 | 保持（裁剪候选，缺消费者合同） | 确认消费者只需低 4 位或改为导出全宽 | tile 侧 hint 接口负责人 | 高 4 位不可观察，不能断言完整 sourceId 正确 |
| OP-PERF-CONST | 4 路 perfEvents 恒 0 | 6b 常量 | `io_perfEvents_{3,20,37,54}_value` | 性能监控 | 保持（inferred） | 性能事件定义合同确认这 4 路未实现 | 性能事件规格 | 不能声称这 4 路事件计数被验证 |
| OP-PERF-OTHER | 其余 64 路 perfEvents | 6b | `io_perfEvents_*_value` | 性能监控 | 保持（inferred） | 事件定义与采样时刻合同 | 性能事件规格 | 数值可观察但事件映射未证明 |
| OP-IMMIO-CONST | I-MMIO 固定请求字段 | opcode 4b、size 2b、source 1b、mask 8b、data 64b 内部常量 | `auto_inner_i_mmio_buffer_in_*`（无对应输入端口） | `CoupledL2` mmioBridge | 保持（结构证明：端口不接收这些字段） | 确认 i_mmio 只发 64 位 Get，或增加输入字段 | I-MMIO 接口负责人 | 无法通过该端口测试写/其它 size/source |
| OP-PTW-MASKDATA | PTW A 通道 mask/data | 输入 32b/256b，未接到 fabric（fabric `auto_in_3` 无该字段） | `auto_inner_ptw_to_l2_buffer_in_a_bits_mask/data` | `CustomL1L2Fabric.auto_in_3` | 保持（结构证明：消费者无此端口） | 确认 PTW 不发起带写数据/掩码的请求 | PTW/fabric 接口负责人 | 无法测试 PTW 写数据/掩码语义 |
| OP-BUFFERS-MEMTYPE | buffers_in 的 MM/NC 属性 | 各 1b，两次交换 | `auto_inner_buffers_in_a_bits_user_{memBackType_MM,memPageType_NC}` | `TLXbar_5.auto_in_1` | 关闭（结构证明：两处交换净恒等） | 已由 L2149-L2150 与 L1432-L1433 对消；若改连线须重开 | 本层连线 | 无信息丢失；中间线名相反，测试应同时翻转两位以捕获单交换回归 |
| OP-L2ERR-ADDR | L2 错误地址上报 RERI | `CoupledL2.io_error_address` 46b → `{2'h0, addr}` 48b | RERI source 2 的 `errorPaddr`（非顶层直出；可经 RERI 记录窗口与探针观察） | `RERIErrorAdapter`/`ErrorRecordInterface` | 关闭（无损零扩展：46b 物理地址装满 48b 有效位） | 宽度证明已成立；若 `CoupledL2` 地址加宽须重开 | 本层连线 | RERI source 2 看到的 l2 错误地址高 2 位恒 0；记录/中断语义仍为 open |
| OP-CHI-CREDIT | CHI flit/credit/linkactive/sysco | 多通道多比特直通 | `io_chi_*` | CHI 对端与 `CoupledL2` | 保持（inferred） | CHI 协议合同确认握手/credit/linkactive 语义 | CHI 协议规格 | 不能宣称 CHI 协议握手已验证 |
| OP-RERI-INT | RERI 两路中断输出 | 1b | `auto_inner_reri_extern_interrupt_source_out_0`、`auto_inner_intBuffer_out_0` | 中断控制器/核心 | 保持（inferred） | RERI 记录/通知与 IntBuffer 合同确认 CE/UED/UEC 编码、使能条件及 NMI 1 拍寄存关系 | RERI 接口负责人 | `io_nmi` 是 UEC notification 的 1 拍寄存输出；`io_extern_interrupt` 是 CE 或 UED notification 的组合输出，二者不是同一信号的延迟副本 |
| OP-L2MISS | L2 miss 指示 | 1b | `io_l2Miss` | 上层/性能/状态 | 保持（inferred） | 独立定义 miss 判定与可见时刻 | `CoupledL2` 微架构规格 | 不能仅凭 `io_l2Miss` 断言命中/未命中算法正确 |
| OP-TRACE-GATING | trace 捕获条件 | 64b/50b/4b/8b 等 | `io_traceCoreInterface_toTile_toEncoder_*` | core trace 编码器 | 保持（inferred） | trace 接口合同确认 valid 保持、trap 捕获与复位值 | trace 接口负责人 | `valid=0` 时保持、itype∈{1,2} 捕获条件未经独立确认 |
| OP-PF-RECV | 预取接收输入 | addr 64b、pf_source 5b、pf_en 1b | `auto_inner_l2cache_{l3_,}pf_recv_in_*`（仅输入，无 ready/直接响应） | `CoupledL2` 预取器 | 保持（观察不足：无直接可观察完成） | 预取合同给出可观察效果与接受条件 | 预取微架构规格 | 只能通过缓存/预取副作用间接观察，不能直接确认接受 |
| OP-SPECSINK | 投机执行 sink | vaddr 50b、paddr 48b、alias 50b、id 4b 等 | `auto_inner_l1_l2_fabric_spec_sink_in_{candidate,resolve}_*` | `CustomL1L2Fabric` | 保持（inferred + 观察不足） | 投机执行合同确认 candidate/resolve 语义与时序；若需要 committed 完成义务须有独立端口或可观察替代 | `CustomL1L2Fabric` 规格 | 当前顶层/fabric 无 committed 输出，提交/完成语义不可直接观察，不能宣称已验证 |
| OP-NODEID | CHI node ID | io_nodeID 11b | 无顶层输出端口；影响 CHI tx flit 内部字段 | CHI 对端/内存 | 保持（观察不足 + 合同缺失） | CHI 合同给出 node ID 位域与 tx flit 可观察映射 | CHI 协议规格 | 不能独立断言 nodeID 编码正确 |
| OP-DFT-SRAM | DFT SRAM/时钟门控控制 | 7×1b | `io_dft_ram_*`、`io_dft_cgen`（输入到 CoupledL2） | SRAM/时钟测试 | 保持（合同缺失） | DFT 合同给出测试模式序列与可观察内部效果 | DFT/测试规格 | 功能模式仅能验证非激活不干扰；DFT 模式未验证 |
| OP-PF-CTRL | 预取使能与延迟控制 | 5×1b + 10b | `io_pfCtrlFromCore_*`（输入到 CoupledL2） | CoupledL2 预取器 | 保持（观察不足） | 预取合同给出各使能语义与可观察预取副作用 | 预取微架构规格 | 仅能通过预取请求/缓存副作用间接观察 |
| OP-PF-FDBK | 预取 degree 反馈 | 4×2b | `io_l2_fdbk_pf_ctrl_*` | 上层预取控制 | 保持（合同缺失） | 预取合同定义编码、更新条件与预期 | 预取微架构规格 | 数值可观察但反馈定义未证明 |
| OP-TLB-IF | TLB/PMP 请求/应答 | vaddr 50b、paddr 48b、pbmt 2b、异常 3b、pmp 2b | `io_l2_tlb_req_*`、`io_l2_pmp_resp_*` | CoupledL2 TLB/PMP 消费者 | 保持（合同缺失） | TLB/PMP 合同给出字段、异常/miss 与延迟语义 | TLB/PMP 接口规格 | 端口全宽可观察但语义未确认；顶层字段名为 `fromHwPrefetch`/`pbmt_0` |

## 主要风险

1. **缺少独立依据**：`documents = {}`，全部要求只能 `inferred`/`open`。任何 oracle 都须明确标注为 RTL 推断，不能宣称已确认规格。
2. **规模巨大**：324 个 RTL 文件、197,969 物理行；`CoupledL2` 单文件约 345.7 KB、6,013 行，状态深、通道多，难以在有限时间内穷尽所有行为与覆盖。
3. **原生覆盖策略已调整**：`COVERAGE-POLICY.json`（`ut49-raw-line60-v2`）要求原始行覆盖率 `line ≥ 60%`（恰好 60% 达标）；branch/toggle 仅采集并报告，不设百分比阈值，也不为提升比例追加重跑。功能覆盖仍为 `toffee-default-goals`，每个正权重 group/point/cross 默认 `100%`，除非验证合同显式声明其他 goal。
4. **协议驱动复杂**：TileLink-C（A/B/C/D/E）、CHI（req/rsp/dat/snp flit + credit/linkactive）、TLB/PMP、预取控制、RERI 错误记录与寄存器访问均需合法激励与历史；非法探针不能当作正常功能反例。
5. **本轮结构变化**：`BusErrorUnit` 已从输入闭包删除，当前为 `TLRERIErrorAdapter`/`RERIErrorAdapter`/`ErrorRecordInterface`；`spec_sink` 当前无 `committed` 输出；`io_l2_tlb_req_req_bits_fromHwPrefetch` 与 `pbmt_0` 为当前顶层字段名。旧规格、旧测试或旧静态审查中的 BEU/committed/旧模块引用不得直接沿用。
6. **观察点与裁剪**：`io_l2_hint_*_bits_sourceId` 从内部 8 位截为 4 位；`auto_inner_*` 端口暴露内层信号；4 个 perfEvents 恒 0；`i_mmio` 与 PTW 存在固定/未转发字段；RERI 的 `source 2` 由 CoupledL2 内部驱动、`record 5` 无硬件事件输入。需按观察精度清单区分“端口现状”与“需求”，不得把裁剪当需求或把常量 0 当功能覆盖。
7. **无复位寄存器初值**：多个顶层寄存器和复位向量流水无复位，复位后需先驱动再观察，否则初值不确定会导致假失败或假通过。
8. **内层模块可能被误计为顶层通过**：`CoupledL2`、`TLRERIErrorAdapter` 等子块行为不等于 L2Top 顶层封装行为的完整证明；反之顶层连通正确也不能替代子块语义验证。
9. **构建与仿真成本**：首次需 `BuildToffeeDUT` 原生构建；大规模 SRAM 模型与长仿真可能受时间/预算限制，失败须保留原件并归因。

## 覆盖目标

严格按 `COVERAGE-POLICY.json`（`policy_id = ut49-raw-line60-v2`）：

- 原生覆盖：`line ≥ 60%`；恰好 `60%` 达标。branch/toggle 只采集和报告，不设百分比门槛；不得为提高比例追加重跑。
- 功能覆盖：`toffee-default-goals`，默认 `100%`，范围是每个正权重 cover group、cover point 和 cross（除非验证规格显式声明其他 goal 并经用户确认）。
- 必测场景与缺口复核要求保持不变；不得通过删除 bin、降低 goal、缩小交叉或扩大排除来取得绿色结果。
- 覆盖缺口须用 `CoverageInfo` 给出精确 selector，并区分：缺要求、缺用例、缺观察、有依据的不适用（optional）。

## 退出条件

### 交付 A：硬件通过（hardware-pass）

只有全部满足才可宣称硬件通过：

1. 全部 `active` 必验场景在真实原生 DUT 上执行，每个 `planned` 单元都有 `ut_check` 的真实比较，无占位/放宽断言。
2. 每条需求至少有一个 `active` 场景与已检查的 CK；无未处理 `gap`/`deferred` 阻塞必验行为。
3. 无未确认的 `open`/`inferred` 关键判据；推断要求已取得独立依据并复核，或被用户明确接受为范围。
4. 真实运行无未归因 FAIL；设计失败保留 FAIL 并有根因证据，设施错误已修复。
5. 原始行覆盖率 `line ≥ 60%`；branch/toggle 已采集并完成报告审阅；功能覆盖达到上述目标；低于阈值或存在必验缺口时逐项说明，否则保持 gap 并阻塞。
6. `UTProject(action="summary")` 报告与 `docs/reviews/` 证据一致，未变部分复用有效证据，无越权修改历史证据。

### 交付 B：如实披露未完成范围的报告交付（honest partial-scope report）

仅当用户/合同接受有限范围时成立，且必须：

1. 如实列出本轮实际执行的用例、通过/失败数、未执行/未验证范围。
2. 保留所有真实 FAIL、INCOMPLETE、`inferred`/`open` 要求与覆盖缺口（含精确 selector）。
3. 不宣称硬件通过或“没有 bug”；不删场景、不降低阈值、不伪造 PASS。
4. 明确残余责任、关闭条件与下一实验。
5. 该交付是报告交付，**不等同于硬件验收**。

## 设计合同

```yaml
kind: design
dut: l2top
behavior_groups:
  - id: FG-RESET
    behavior: "ResetGen 生成内部复位并分发到内层模块与 reset_core；DelayN_242 提供 5 级复位向量延迟"
    source: "inputs/rtl/L2Top.sv#L2323-L2343,L2423; inputs/rtl/ResetGen.sv#L55-L83; inputs/rtl/DelayN_242.sv#L46-L89"
    responsibility: "本层 L2Top 复位生成、复位向量延迟；外部复位源与 DFT 扫描控制器行为由上层承担"
    requirements: [FC-RESETGEN, FC-RSTVEC]
  - id: FG-CORE-STAGE
    behavior: "MSI、WFI、critical_error、hartIsInReset、l3Miss、CLINT time 在 L2Top 内做 1 拍寄存/流水，含使能保持与复位值"
    source: "inputs/rtl/L2Top.sv#L932-L967,L1015-L1032,L2328-L2335,L2344-L2400; inputs/rtl/DelayNWithValid_167.sv#L55-L91"
    responsibility: "本层寄存器时序、保持与复位值；输入事务合法性由 core/tile producer 承担"
    requirements: [FC-MSI-STAGE, FC-WFI-STAGE, FC-CRITERR-STAGE, FC-HARTRESET-STAGE, FC-L3MISS-STAGE, FC-CLINT-STAGE]
  - id: FG-TRACE
    behavior: "trace 编码器侧寄存器与条件捕获：fromEncoder enable/stall、mstatus、groups valid/iretire/itype 拍寄存；iaddr/ilastsize/priv/trap 按 valid/itype 条件捕获"
    source: "inputs/rtl/L2Top.sv#L940-L1013,L1015-L1030,L2358-L2399"
    responsibility: "本层寄存器与捕获条件；trace 编码器协议语义由 trace 接口合同承担"
    requirements: [FC-TRACE-ENC, FC-TRACE-REG, FC-TRACE-CAPTURE]
  - id: FG-TOP-PASS
    behavior: "hartId、msiAck、nmi/plic/debug/clint 中断组合直通；l2 hint valid/isKeyword 直通且 sourceId 截为低 4 位"
    source: "inputs/rtl/L2Top.sv#L912,L931,L2344-L2354,L2417-L2418; inputs/rtl/CoupledL2.sv#L247-L252,L5794-L5830,L5944-L5945"
    responsibility: "本层连线与位宽裁剪；消费者是否需要完整 sourceId 由 hint 接口合同确认"
    requirements: [FC-TOPPASS, FC-HINT]
  - id: FG-CHI
    behavior: "CHI flit/credit/linkactive/sysco 信号与 nodeID 在顶层端口与 CoupledL2 之间直通"
    source: "inputs/rtl/L2Top.sv#L915-L930,L1897-L1929,L2401-L2416; inputs/rtl/CoupledL2.sv#L275-L307"
    responsibility: "本层直通连线；CHI 协议握手、credit 与 linkactive 语义由 CHI 合同与 CoupledL2 承担"
    requirements: [FC-CHI-FLIT, FC-CHI-CTRL, FC-NODEID]
  - id: FG-L1L2
    behavior: "L1 三个端口与 PTW 经 CustomL1L2Fabric、TLBuffer_6 与 CoupledL2 互连，传输请求与响应"
    source: "inputs/rtl/L2Top.sv#L1105-L1421,L1566-L1613,L1668-L1994; inputs/rtl/CustomL1L2Fabric.sv#L46-L326"
    responsibility: "本层集成、缓冲与端口连通；TileLink 协议语义、fabric 仲裁与缓存一致性由对应合同/子模块承担"
    requirements: [FC-L1L2-0, FC-L1L2-1, FC-L1L2-2, FC-PTW-PATH]
  - id: FG-MMIO
    behavior: "i_mmio 固定 64 位 Get 与 auto_inner_buffers_in/out 经 TLXbar_5 路由到 RERI、外部 out 与 CoupledL2 mmioBridge"
    source: "inputs/rtl/L2Top.sv#L1422-L1661,L1995-L2322; inputs/rtl/TLXbar_5.sv#L168-L309,L611-L758"
    responsibility: "本层缓冲、xbar 实例化、固定字段与连线；xbar 地址映射、RERI 寄存器与 mmioBridge 语义由对应合同/子模块承担"
    requirements: [FC-IMMIO-0, FC-BUFFERS-1, FC-XBAR-ROUTE, FC-MMIO-BRIDGE]
  - id: FG-SPECSINK
    behavior: "投机执行 candidate/resolve 端口直通 CustomL1L2Fabric；当前接口无 committed 输出"
    source: "inputs/rtl/L2Top.sv#L234-L269,L1385-L1420; inputs/rtl/CustomL1L2Fabric.sv#L326-L361"
    responsibility: "本层直通；投机跟踪语义、接受/提交时序与缺失的 committed 观察由 CustomL1L2Fabric 合同和上层承担"
    requirements: [FC-SPECSINK]
  - id: FG-L2CORE
    behavior: "CoupledL2 对 L1/CHI 请求产生响应，上报 ECC 错误与 l2Miss"
    source: "inputs/rtl/L2Top.sv#L1668-L1994; inputs/rtl/CoupledL2.sv#L46-L372,L5745-L6012"
    responsibility: "本层实例化并导出端口；缓存一致性、协议与替换算法由 CoupledL2 承担"
    requirements: [FC-L2-RW, FC-L2-ERR, FC-L2-MISS]
  - id: FG-BEU
    behavior: "FG-BEU 为兼容既有 requirement ID 的保留组 ID；当前 RTL 由 TLRERIErrorAdapter/RERIErrorAdapter/ErrorRecordInterface 记录错误并产生 CE/UED/UEC 通知，IntBuffer 寄存 NMI 1 拍"
    source: "inputs/rtl/L2Top.sv#L1531-L1565,L1662-L1667,L2187-L2230; inputs/rtl/TLRERIErrorAdapter.sv#L2505-L3848; inputs/rtl/RERIErrorAdapter.sv#L28-L109; inputs/rtl/ErrorRecordInterface.sv#L144-L401; inputs/rtl/ErrorRecordInfo.sv#L94-L379; inputs/rtl/IntBuffer.sv#L53-L80"
    responsibility: "本层集成 RERI 与 IntBuffer；错误事件、记录寄存器与中断通知语义缺少独立合同"
    requirements: [FC-BEU-ERR, FC-BEU-REG, FC-INTBUF]
  - id: FG-PREFETCH
    behavior: "预取控制 pfCtrlFromCore_*、pf_recv/l3_pf_recv、fdbk、l2_tlb_req 与 pmp_resp 在 L2Top 导出并交互"
    source: "inputs/rtl/L2Top.sv#L1853-L1886; inputs/rtl/CoupledL2.sv#L231-L264,L2761-L2775,L2841-L2876"
    responsibility: "本层导出与连通；预取算法、TLB/PMP 应答语义与反馈定义由对应合同/子模块承担"
    requirements: [FC-PF-CTRL, FC-PF-RECV, FC-PF-FDBK, FC-TLB-IF]
  - id: FG-DFT
    behavior: "io_dft_ram_* 与 io_dft_cgen 直通到 CoupledL2；复位 DFT 控制由 ResetGen 处理"
    source: "inputs/rtl/L2Top.sv#L1890-L1896,L2336-L2343; inputs/rtl/CoupledL2.sv#L268-L274"
    responsibility: "本层直通；DFT 扫描/SRAM 测试模式行为由外部 DFT 合同承担"
    requirements: [FC-DFT-SRAM]
  - id: FG-PERF
    behavior: "68 路 perfEvents 由 CoupledL2 导出，其中 3/20/37/54 恒为 0"
    source: "inputs/rtl/L2Top.sv#L1930-L1993,L2419-L2422; inputs/rtl/CoupledL2.sv#L308-L371,L1960-L2274,L5948-L6011"
    responsibility: "本层导出与常量；事件定义与采样时刻由性能合同承担"
    requirements: [FC-PERF-CONST, FC-PERF-EVENTS]
requirements:
  - id: FC-RESETGEN
    statement: "功能模式（dft_mode=0, scan_mode=0）下外部 reset 有效时 _resetGen_o_reset 与 reset_core 异步置 1；reset 撤销后每个 clock 上升沿移出 1 位，在第 3 个上升沿后变 0。dft_mode=1 且 scan_mode=0 时复位源为 ~dft_lgc_rst_n 且释放仍经 3 拍移位；dft_scan_mode=1 时 o_reset=~dft_lgc_rst_n 组合旁路移位链。reset_core 始终等于 _resetGen_o_reset。"
    precondition: "clock 运行；外部 reset、io_dft_reset_mode、io_dft_reset_scan_mode、io_dft_reset_lgc_rst_n 取合法电平；功能模式须 dft_mode=0 且 scan_mode=0"
    observation: "reset_core 输出；内层有复位寄存器（如 auto_inner_intBuffer_out_0）在复位期间的确定值；DFT 模式下 reset_core 逐拍值"
    timing: "异步置位；功能/DFT 模式释放滞后 3 个 clock 上升沿；scan_mode 旁路为组合"
    source: "inputs/rtl/L2Top.sv#L2336-L2343,L2423; inputs/rtl/ResetGen.sv#L55-L83"
    basis: inferred
    next_action: "需独立复位/DFT 接口合同确认异步置位、3 拍释放、dft_mode 与 dft_scan_mode 优先级及 reset_core 极性"
  - id: FC-RSTVEC
    statement: "io_reset_vector_fromTile[47:0] 经 5 个串联寄存器延迟 5 个 clock 后输出到 io_reset_vector_toCore；该延迟链不被内部复位清零，复位释放后前 5 拍输出为已驱动历史或仿真初值，不可假定为 0。"
    precondition: "复位释放；io_reset_vector_fromTile 已按合法值驱动至少 5 拍"
    observation: "io_reset_vector_toCore 逐拍值"
    timing: "输入在上升沿 T 采样，输出在 T+5 拍可见（固定 5 拍延迟）"
    source: "inputs/rtl/L2Top.sv#L2323-L2327; inputs/rtl/DelayN_242.sv#L46-L89"
    basis: inferred
    next_action: "需独立 SoC 复位合同确认延迟拍数、复位是否应清空延迟链及复位释放后有效窗口"
  - id: FC-MSI-STAGE
    statement: "io_msiInfo_toCore_valid 是 io_msiInfo_fromTile_valid 的 1 拍寄存；io_msiInfo_toCore_bits 仅在 io_msiInfo_fromTile_valid=1 时于上升沿捕获并保持，valid=0 时保持上一值；该寄存器无复位。"
    precondition: "复位释放后已驱动至少 1 拍；无复位字段不得假设初值为 0"
    observation: "io_msiInfo_toCore_valid、io_msiInfo_toCore_bits 逐拍值"
    timing: "输入在上升沿 T 采样，输出在 T+1 拍可见"
    source: "inputs/rtl/L2Top.sv#L932-L933,L963-L965,L2352-L2353"
    basis: inferred
    next_action: "需接口合同确认 MSI valid/ready 语义、bits 保持规则与复位要求；当前端口无 ready 握手"
  - id: FC-WFI-STAGE
    statement: "io_cpu_wfi_toTile 是 io_cpu_wfi_fromCore 的 1 拍寄存，无复位；复位释放后未驱动前输出不可假定为 0。"
    precondition: "复位释放后已驱动至少 1 拍"
    observation: "io_cpu_wfi_toTile 逐拍值"
    timing: "1 拍延迟"
    source: "inputs/rtl/L2Top.sv#L934-L935,L966,L2355"
    basis: inferred
    next_action: "需接口合同确认 WFI 是否应无复位及复位后的期望值"
  - id: FC-CRITERR-STAGE
    statement: "io_cpu_critical_error_toTile 是 io_cpu_critical_error_fromCore 的 1 拍寄存；内部复位有效时异步复位为 0，释放后按输入更新。"
    precondition: "复位释放；输入合法"
    observation: "io_cpu_critical_error_toTile"
    timing: "异步复位到 0；释放后 1 拍延迟"
    source: "inputs/rtl/L2Top.sv#L936-L938,L1015-L1017,L1024,L2356"
    basis: inferred
    next_action: "需接口合同确认 error 上报复位值与时序"
  - id: FC-HARTRESET-STAGE
    statement: "io_hartIsInReset_toTile 是 io_hartIsInReset_resetInFrontend 的 1 拍寄存；内部复位有效时异步复位为 1，释放后按输入更新。"
    precondition: "复位释放；输入合法"
    observation: "io_hartIsInReset_toTile"
    timing: "异步复位到 1；释放后 1 拍延迟"
    source: "inputs/rtl/L2Top.sv#L961,L1015-L1021,L1031,L2357"
    basis: inferred
    next_action: "需接口合同确认复位值 1 与前端复位语义"
  - id: FC-L3MISS-STAGE
    statement: "io_l3Miss_toCore 是 io_l3Miss_fromTile 的 1 拍寄存，无复位。"
    precondition: "复位释放后已驱动至少 1 拍"
    observation: "io_l3Miss_toCore"
    timing: "1 拍延迟"
    source: "inputs/rtl/L2Top.sv#L939,L967,L2400"
    basis: inferred
    next_action: "需接口合同确认 l3Miss 定义、延迟与复位要求"
  - id: FC-CLINT-STAGE
    statement: "io_clintTime_toCore_valid 是 io_clintTime_fromTile_valid 的 1 拍寄存且复位值为 0；io_clintTime_toCore_bits 仅在输入 valid=1 时捕获并保持，无复位。"
    precondition: "复位释放；io_clintTime_fromTile_valid/bits 合法"
    observation: "io_clintTime_toCore_valid、io_clintTime_toCore_bits"
    timing: "valid 异步复位到 0，释放后 1 拍延迟；bits 在 valid=1 的上升沿更新后下一拍可见"
    source: "inputs/rtl/L2Top.sv#L2328-L2335; inputs/rtl/DelayNWithValid_167.sv#L55-L91"
    basis: inferred
    next_action: "需接口合同确认 CLINT time 保持语义、复位值与延迟"
  - id: FC-TRACE-ENC
    statement: "io_traceCoreInterface_fromCore_fromEncoder_enable/stall 是 io_traceCoreInterface_toTile_fromEncoder_enable/stall 的 1 拍寄存，无复位。"
    precondition: "复位释放后已驱动至少 1 拍"
    observation: "io_traceCoreInterface_fromCore_fromEncoder_enable、stall"
    timing: "1 拍延迟"
    source: "inputs/rtl/L2Top.sv#L940-L941,L968-L971,L2358-L2361"
    basis: inferred
    next_action: "需 trace 接口合同确认 enable/stall 时序与复位要求"
  - id: FC-TRACE-REG
    statement: "toTile_toEncoder_mstatus 是 fromCore_toEncoder_mstatus 的 1 拍寄存；groups_{0,1,2}_valid 是输入 valid 的 1 拍寄存且复位为 0；groups_{0,1,2}_bits_iretire/itype 是输入的 1 拍寄存，均无复位（valid 除外）。"
    precondition: "复位释放；输入合法"
    observation: "toTile_toEncoder_mstatus、groups_{0,1,2}_{valid,bits_iretire,bits_itype}"
    timing: "1 拍延迟；groups valid 异步复位到 0"
    source: "inputs/rtl/L2Top.sv#L945-L958,L988-L1013,L1015-L1030,L2364-L2399"
    basis: inferred
    next_action: "需 trace 接口合同确认 groups valid/itype/iretire 的保持规则与复位值"
  - id: FC-TRACE-CAPTURE
    statement: "toTile_toEncoder_priv 仅在输入 groups_0_valid=1 时捕获并保持；groups_0 的 iaddr/ilastsize 仅在输入 groups_0_valid=1 时捕获，groups_1/2 的 iaddr/ilastsize 仅在输入各自 valid=1 时捕获；trap_cause/trap_tval 仅在输入 groups_0_valid=1 且输入 groups_0_bits_itype∈{4'h1,4'h2} 时捕获（门控使用同拍输入 valid/itype，而非已寄存的 toTile 输出），其余拍保持；上述寄存器均无复位。"
    precondition: "复位释放后已置位过相应字段；输入合法"
    observation: "toTile_toEncoder_priv、groups_{0,1,2}_bits_{iaddr,ilastsize}、trap_cause/trap_tval"
    timing: "捕获条件成立后的下一拍可见；条件不成立时保持"
    source: "inputs/rtl/L2Top.sv#L942-L950,L972-L1003,L2362-L2363,L2366-L2369,L2372-L2379,L2382-L2389,L2392-L2399"
    basis: inferred
    next_action: "需 trace 接口合同确认 trap/priv/iaddr 捕获条件与 valid=0 保持规则"
  - id: FC-TOPPASS
    statement: "io_hartId_toCore 与 io_hartId_fromTile 同拍相等；io_msiAck_toTile 与 io_msiAck_fromCore 同拍相等；nmi_{0,1}、plic_{0,1}_0、debug_0、clint_{0,1} 中断输入同拍直通到同名输出；RERI 中断输出不在此直通集合内。"
    precondition: "复位释放；输入合法"
    observation: "io_hartId_toCore、io_msiAck_toTile、auto_inner_{nmi,plic,debug,clint}_int_out_*"
    timing: "组合同拍"
    source: "inputs/rtl/L2Top.sv#L912,L931,L2344-L2354"
    basis: inferred
    next_action: "需系统接口合同确认直通极性与连接完整性"
  - id: FC-HINT
    statement: "io_l2_hint_0/1 的 valid 与 bits_isKeyword 来自 CoupledL2 同名输出直通；bits_sourceId 仅输出内部 8 位 sourceId 的低 4 位 [3:0]，高 4 位不可观察。"
    precondition: "复位释放；CoupledL2 产生合法 hint 输出"
    observation: "io_l2_hint_{0,1}_{valid,bits_sourceId,bits_isKeyword}"
    timing: "与 CoupledL2 输出同拍；sourceId 为组合截断"
    source: "inputs/rtl/L2Top.sv#L1869-L1874,L2417-L2418; inputs/rtl/CoupledL2.sv#L247-L252,L5944-L5945"
    basis: inferred
    next_action: "需 hint 消费者合同确认 4 位裁剪是否为预期；高 4 位正确性在端口不可观察，保持缺口"
  - id: FC-CHI-FLIT
    statement: "tx req/rsp/dat 的 flit、flitv、flitpend 与 rx rsp/dat/snp 的 flit、flitv、flitpend，以及 tx/rx lcrdv 在 L2Top 端口与 CoupledL2 对应端口之间直接连通，无逻辑变换。"
    precondition: "复位释放；CHI 对端按协议驱动 rx；合法序列待 CHI 合同"
    observation: "io_chi_tx_{req,rsp,dat}_{flit,flitv,flitpend}、io_chi_rx_{rsp,dat,snp}_{flit,flitv,flitpend}、io_chi_{tx,rx}_*_lcrdv"
    timing: "组合连通，不插入寄存"
    source: "inputs/rtl/L2Top.sv#L915-L930,L1897-L1928,L2401-L2416"
    basis: inferred
    next_action: "需 CHI 协议合同确认通道信号列表、握手合法序列与完成上界"
  - id: FC-CHI-CTRL
    statement: "io_chi_txsactive/rxsactive、syscoreq/syscoack、tx_linkactivereq/tx_linkactiveack、rx_linkactivereq/rx_linkactiveack 在顶层端口与 CoupledL2 对应端口之间直接连通，无逻辑变换。"
    precondition: "复位释放；CHI 对端按协议驱动 rx/linkactiveack/syscoack"
    observation: "io_chi_txsactive、rxsactive、syscoreq、syscoack、tx/rx_linkactivereq/ack"
    timing: "组合连通；协议握手时序待 CHI 合同"
    source: "inputs/rtl/L2Top.sv#L915-L930,L1897-L1928,L2401-L2416"
    basis: inferred
    next_action: "需 CHI 协议合同确认 linkactive 与 sysco 的合法序列及完成上界"
  - id: FC-NODEID
    statement: "io_nodeID[10:0] 直连 CoupledL2.io_nodeID；其取值对 CHI 事务 node ID 编码的影响由 CoupledL2/CHI 合同定义。"
    precondition: "复位释放；io_nodeID 取合法 node ID"
    observation: "io_nodeID 到 CoupledL2 的连接不可直接端口观测；可通过 CHI tx flit 中 node ID 字段间接观察"
    timing: "组合输入；对 CHI 事务的影响时机待合同"
    source: "inputs/rtl/L2Top.sv#L394,L1929; inputs/rtl/CoupledL2.sv#L307"
    basis: open
    next_action: "需 CHI 合同给出 node ID 位域映射及合法值域，才能确定可观察的预期响应"
  - id: FC-L1L2-0
    statement: "L1 端口 0 的 A/B/C/D/E 通道直连 CustomL1L2Fabric.auto_in_0，并经由 fabric 与 CoupledL2.auto_in_0 交互；顶层承诺请求/响应经缓冲传输、背压下不丢不重、每个已接受请求恰好得到一次响应；CoupledL2 的 B/C 通道按 opcode/param 规则转发。"
    precondition: "复位释放；端口 0 合法 TileLink-C 事务；CoupledL2 与 CHI 对端提供合法响应"
    observation: "auto_inner_l1_l2_fabric_in_0_{a,b,c,d,e} 的 valid/ready 与 payload"
    timing: "经 fabric 与内部缓冲，允许背压；完成时间待协议合同给出上界"
    source: "inputs/rtl/L2Top.sv#L1105-L1421,L1668-L1994; inputs/rtl/CustomL1L2Fabric.sv#L46-L326"
    basis: inferred
    next_action: "需 TileLink/CHI 协议合同与 Cache 一致性合同确认 opcode/param/size 语义、响应完成上界与顺序规则"
  - id: FC-L1L2-1
    statement: "L1 端口 1 的 A/B/C/D/E 通道（含 user_alias、user_vaddr、user_needHint）直连 CustomL1L2Fabric.auto_in_1，并经由 fabric 与 CoupledL2.auto_in_1 交互；顶层承诺请求/响应经缓冲传输、背压下不丢不重、每个已接受请求恰好得到一次响应。"
    precondition: "复位释放；端口 1 合法 TileLink-C 事务；CoupledL2 与 CHI 对端提供合法响应"
    observation: "auto_inner_l1_l2_fabric_in_1_{a,b,c,d,e} 的 valid/ready 与 payload"
    timing: "经 fabric 与内部缓冲，允许背压；完成时间待协议合同给出上界"
    source: "inputs/rtl/L2Top.sv#L1105-L1421,L1668-L1994"
    basis: inferred
    next_action: "需 TileLink/CHI 协议合同确认 opcode/param/size 语义、user 字段与响应完成上界"
  - id: FC-L1L2-2
    statement: "L1 端口 2 仅含 A/D 通道，直连 CustomL1L2Fabric.auto_in_2，并经由 fabric 与 CoupledL2.auto_in_2 交互；顶层承诺请求/响应经缓冲传输、背压下不丢不重、每个已接受请求恰好得到一次响应。"
    precondition: "复位释放；端口 2 合法 A/D 事务；CoupledL2 与 CHI 对端提供合法响应"
    observation: "auto_inner_l1_l2_fabric_in_2_{a,d} 的 valid/ready 与 payload"
    timing: "经 fabric 与内部缓冲，允许背压；完成时间待协议合同给出上界"
    source: "inputs/rtl/L2Top.sv#L1105-L1421,L1668-L1994"
    basis: inferred
    next_action: "需 TileLink 协议合同确认端口 2 仅 A/D 的约束及响应完整语义"
  - id: FC-PTW-PATH
    statement: "PTW 的 A/D 事务经 TLBuffer_6（Queue2）进入 CustomL1L2Fabric.auto_in_3 并到达 CoupledL2；A 通道的 opcode/param/size/source/address/user_reqSource/corrupt 被转发，mask 与 data 在 L2Top 内未连接到 fabric；D 响应返回至顶层 PTW 端口。"
    precondition: "复位释放；PTW 发起合法 A/D 事务；PTW 不依赖被丢弃的 mask/data"
    observation: "auto_inner_ptw_to_l2_buffer_in_{a,d} 的 valid/ready 与 payload；fabric auto_in_3 的 A/D 可见信号"
    timing: "经 Queue2 缓冲，允许背压；完成时间待协议合同"
    source: "inputs/rtl/L2Top.sv#L1105-L1126,L1566-L1613; inputs/rtl/TLBuffer_6.sv#L47-L96; inputs/rtl/CustomL1L2Fabric.sv#L50-L58"
    basis: inferred
    next_action: "需 PTW/TileLink 合同确认 PTW 不发起带 mask/data 的请求，以及被丢弃字段的预期处理"
  - id: FC-IMMIO-0
    statement: "auto_inner_i_mmio_buffer_in 的 A 通道请求进入 TLBuffer_11（i_mmio_buffer）时，opcode 固定为 4'h4(Get)、size 固定为 2'h3(8B)、source 固定为 1'h0、mask 固定为 8'hFF、data 固定为 64'h0；param/address/user_memPageType_NC/user_memBackType_MM/corrupt 取自输入；D 响应经同一缓冲返回顶层端口。"
    precondition: "复位释放；i_mmio 输入合法的 A/D 握手；输入不依赖被固定覆盖的字段"
    observation: "auto_inner_i_mmio_buffer_in_{a,d} 的 valid/ready、payload 与顶层固定字段实际发出的请求"
    timing: "经 Queue2 缓冲，允许背压；具体延迟待 TileLink/缓冲合同"
    source: "inputs/rtl/L2Top.sv#L1614-L1661; inputs/rtl/TLBuffer_11.sv#L51-L102"
    basis: inferred
    next_action: "需 I-MMIO 接口合同确认该接口只发起 64 位 Get，固定字段与响应格式符合消费者要求"
  - id: FC-BUFFERS-1
    statement: "auto_inner_buffers_in 经 internal buffers_3/buffers_2（TLBuffer_7）进入 TLXbar_5.auto_in_1；xbar 响应经 buffers_5（TLBuffer_16）返回 auto_inner_buffers_out；4 位 source 在进入 xbar 时零扩展为 5 位；MM/NC 属性在 buffers_3 入口与 xbar in_1 入口各交换一次，净效果恒等。"
    precondition: "复位释放；buffers_in 发起合法 64 位 A/D 事务；xbar 目标就绪"
    observation: "auto_inner_buffers_in_{a,d}、auto_inner_buffers_out_{a,d} 的 valid/ready 与 payload"
    timing: "经两级 TLBuffer，允许背压；具体延迟待缓冲合同"
    source: "inputs/rtl/L2Top.sv#L1422-L1530,L2043-L2274; inputs/rtl/TLBuffer_7.sv#L51-L102; inputs/rtl/TLBuffer_16.sv#L47-L94"
    basis: inferred
    next_action: "需 buffers 接口与 TLBuffer 背压合同确认 source 扩展、MM/NC 属性与延迟语义"
  - id: FC-XBAR-ROUTE
    statement: "TLXbar_5 依据地址前缀把 auto_in_0（I-MMIO）与 auto_in_1（buffers_in）的请求路由到三个出口：out_0→RERI、out_1→auto_inner_buffers_out、out_2→CoupledL2 mmioBridge；in_0 的 source 在 xbar 内加前缀 4'h8 变为 5 位，in_1 的 source 零扩展为 5 位；out_0/out_1 的输出 address 取输入 address[29:0]，out_2 保留完整 48 位；响应按 source 回到发起端口。out_0 窗口为 0x38010000 起 4KB；out_1 条件为 addr[47:30]==0 且 addr[29:7]==23'h700441（基址 0x38022080，128B）；out_2 覆盖低地址与 TLXbar_5.sv 所列前缀窗口。"
    precondition: "复位释放；合法 A/D 握手；请求地址命中三个 requestAIO 窗口之一"
    observation: "xbar in_0/in_1 与 out_0/out_1/out_2 的 valid/ready 与 payload；顶层对应端口响应"
    timing: "组合地址译码加缓冲流水；每个请求仅路由到一个出口；完成时间待合同"
    source: "inputs/rtl/TLXbar_5.sv#L168-L309,L611-L758; inputs/rtl/L2Top.sv#L1422-L1530,L1995-L2322"
    basis: inferred
    next_action: "需 SoC 地址映射与 TileLink 路由合同确认全部地址窗口、source 编码与响应 demux 规则"
  - id: FC-MMIO-BRIDGE
    statement: "xbar out_2 的 A 通道经 TLBuffer_18（inner_buffer）到达 CoupledL2.auto_mmioBridge_mmio_in_a，D 响应经同一缓冲返回 xbar out_2；A/D 的 opcode/param/size/source/address/user_memBackType_MM/user_memPageType_NC/mask/data/corrupt 保持。"
    precondition: "复位释放；请求地址命中 xbar out_2 窗口；CoupledL2 mmioBridge 就绪"
    observation: "xbar out_2 与 auto_mmioBridge_mmio_in 的 A/D 端口；顶层 buffers_out 或 i_mmio 响应"
    timing: "经 Queue2 缓冲，允许背压；完成时间待 mmioBridge 合同"
    source: "inputs/rtl/L2Top.sv#L1668-L1692,L2275-L2322; inputs/rtl/TLBuffer_18.sv#L51-L102"
    basis: inferred
    next_action: "需 CoupledL2 mmioBridge 合同确认 MMIO 完成语义、错误响应与地址范围"
  - id: FC-SPECSINK
    statement: "auto_inner_l1_l2_fabric_spec_sink_in_candidate_{0,1,2} 与 resolve_{0,1,2} 和 CustomL1L2Fabric.auto_spec_sink_in_* 一一对应直连：candidate valid/bits 与 ready、resolve valid/bits 无顶层逻辑变换；当前顶层与 fabric 均无 committed 输出端口，提交/完成语义不可直接观察。"
    precondition: "复位释放；candidate/resolve 输入合法且 id 与候选对应"
    observation: "auto_inner_l1_l2_fabric_spec_sink_in_candidate_{0,1,2}_ready、resolve_{0,1,2}_*；committed 端口不存在"
    timing: "端口到实例直连；接受/提交延迟待 fabric 合同；完成观察缺失"
    source: "inputs/rtl/L2Top.sv#L234-L269,L1385-L1420; inputs/rtl/CustomL1L2Fabric.sv#L326-L361"
    basis: open
    next_action: "需 CustomL1L2Fabric 投机执行合同确认 candidate/resolve 语义、id 匹配与延迟；若需 committed 完成义务须提供独立端口或可观察替代"
  - id: FC-L2-RW
    statement: "CoupledL2 对经 L1 三端口与 PTW 路径进入的合法请求产生符合 TileLink/CHI 与缓存一致性语义的响应；B/C 探测/释放通道与 CHI tx/rx 按协议交互；命中/未命中、写回、替换与目录一致性语义在 CoupledL2 内实现。"
    precondition: "复位释放；合法 TileLink/CHI 事务；CHI 对端与内存模型按协议响应"
    observation: "L1 端口 D/B/C 响应、io_chi_tx/rx 通道、CoupledL2 内部 slice 输出（仅探针）"
    timing: "待缓存一致性与协议合同给出完成上界"
    source: "inputs/rtl/L2Top.sv#L1668-L1994; inputs/rtl/CoupledL2.sv#L46-L372,L5745-L6012"
    basis: open
    next_action: "需独立缓存一致性/CHI/TileLink 合同确认 expected、顺序、完成义务与错误响应规则"
  - id: FC-L2-ERR
    statement: "CoupledL2 产生 ECC 错误时输出 io_error_valid 与 46 位 io_error_address；L2Top 将其作为 RERI source 2，valid 时 severity 强制为 2'b11（UEC），errorPaddr 零扩展为 {2'h0, io_error_address}，RERIErrorAdapter 将 source 2 映射到 record 4。"
    precondition: "复位释放；CoupledL2 发生可上报的 ECC 错误事件（需错误注入合同）"
    observation: "CoupledL2.io_error_valid/io_error_address（内部探针）与 RERI record 4 寄存器读回；顶层无直接 error_valid 端口"
    timing: "io_error_valid 来自 CoupledL2 仲裁组合输出；RERI 在后续时钟写入记录状态；通知组合可见"
    source: "inputs/rtl/L2Top.sv#L1556-L1558,L1888-L1889; inputs/rtl/CoupledL2.sv#L266-L267,L5745-L5773,L5947; inputs/rtl/RERIErrorAdapter.sv#L48-L50,L87-L92"
    basis: inferred
    next_action: "需 CoupledL2 错误注入与 RERI 合同确认错误事件定义、上报时机、record 4 映射与地址对齐"
  - id: FC-L2-MISS
    statement: "io_l2Miss 是 CoupledL2 内四个 slice 的 io_l2Miss 之或的 1 拍寄存输出；该寄存器无复位，复位后未发生事件前不可假定为 0。"
    precondition: "复位释放后已运行至少 1 拍或已发生可判定 miss 的事件"
    observation: "io_l2Miss 逐拍值"
    timing: "slice 组合 miss 结果在下一拍出现在 io_l2Miss"
    source: "inputs/rtl/L2Top.sv#L1887; inputs/rtl/CoupledL2.sv#L2102,L2272-L2274,L2463-L2466,L5946"
    basis: inferred
    next_action: "需 CoupledL2 微架构合同定义 miss 判定规则、复位值与可见时刻"
  - id: FC-BEU-ERR
    statement: "FG-BEU 为保留的历史组 ID，当前错误适配为 RERI。RERIErrorAdapter 接收 source 0/1/3 与内部 source 2；每个有效且 severity!=0 的事件按映射写入记录：source 0 的 errorSource=1/0→record 0/1，source 1 的 errorSource=1/0→record 2/3，source 2→record 4，source 3 的 errorSource=0/1→record 6/7，record 5 无硬件事件输入。severity=1/2/3 分别对应 CE/UED/UEC。每记录控制寄存器复位时 ELSE=1、其余位=0，status/address/timestamp 与 timestampCounter 复位为 0；事件在记录无效或新 severity 高于已记录 severity 且控制允许时写入，记录 status V 置位。RERIErrorAdapter.io_nmi 输出 UEC notification，io_extern_interrupt 输出 CE 或 UED notification；notification 受记录 valid 与控制使能字段门控，精确 CE informational 条件仍需独立合同。"
    precondition: "复位释放；io_reri_errors_source_{0,1,3} 与 CoupledL2 source 2 为合法事件；severity 取 0..3，errorSource 取 0/1；无独立 RERI 合同"
    observation: "RERI record 0..7 的控制/状态/地址/时间戳寄存器（经 xbar out_0 读回或内部探针）；auto_inner_reri_extern_interrupt_source_out_0 与 auto_inner_intBuffer_out_0"
    timing: "错误事件在上升沿写入记录；下一拍可读回；CE/UED/UEC notification 由记录状态与控制组合产生；NMI 经 IntBuffer 再延后 1 拍"
    source: "inputs/rtl/RERIErrorAdapter.sv#L28-L109; inputs/rtl/ErrorRecordInterface.sv#L144-L401; inputs/rtl/ErrorRecordInfo.sv#L102-L379; inputs/rtl/L2Top.sv#L1531-L1565,L1662-L1667"
    basis: inferred
    next_action: "需独立 RERI/错误记录合同确认 source→record 映射、severity/errorSource 编码、覆盖规则、CE/UED/UEC 通知与中断极性"
  - id: FC-BEU-REG
    statement: "TLXbar_5 out_0 经 TLBuffer_16（buffers_4）接到 TLRERIErrorAdapter。适配器在 addr[11:10]==0 时按 addr[9:3] 选择稀疏寄存器字；未映射字读 0、写无效。Header 地址为 0x00/0x08/0x10，其中 0x10 返回记录有效位图；record i（i=0..7）基址为 0x40+0x40*i，控制/状态/地址/时间戳分别在 +0x00/+0x08/+0x10/+0x28，+0x18/+0x20 读 0。Get(opcode=4'h4) 读数据并在 D 返回 opcode=4'h1；非 Get 写按 byte mask 更新；D valid=A valid、A ready=D ready，size/source 回显，param/sink/denied/corrupt 在 TLBuffer_16 边界固定为 0。"
    precondition: "复位释放；经 xbar out_0 发起合法 64 位寄存器访问；地址落在 0x38010000 起的 4KB 窗口且命中稀疏寄存器映射"
    observation: "发起请求的顶层 D 响应（auto_inner_i_mmio_buffer_in_d_* 或 auto_inner_buffers_in_d_*）；TLRERIErrorAdapter 的 A/D 与记录寄存器读回（探针）"
    timing: "适配器读为组合、D valid=A valid；经 TLBuffer_16 允许背压；写仅在 A valid 且 D ready 时生效"
    source: "inputs/rtl/TLRERIErrorAdapter.sv#L2505-L2506,L3473-L3846; inputs/rtl/ErrorRecordHead.sv#L16-L36; inputs/rtl/ErrorRecordInterface.sv#L321-L401; inputs/rtl/ErrorRecordInfo.sv#L102-L379; inputs/rtl/L2Top.sv#L1422-L1530,L2187-L2230"
    basis: inferred
    next_action: "需 RERI/ErrorRecord 合同确认寄存器偏移、字段位定义、byte mask 语义、未映射响应与读写完成规则"
  - id: FC-INTBUF
    statement: "auto_inner_intBuffer_out_0 是 RERIErrorAdapter.io_nmi（UEC notification）经 IntBuffer 的 1 拍寄存输出；内部复位有效时复位为 0。auto_inner_reri_extern_interrupt_source_out_0 不经过 IntBuffer，直接输出 RERI io_extern_interrupt。"
    precondition: "复位释放；RERI UEC/CE/UED notification 已按合同产生"
    observation: "auto_inner_intBuffer_out_0 与 auto_inner_reri_extern_interrupt_source_out_0；内部 io_nmi/io_extern_interrupt 探针"
    timing: "IntBuffer 异步复位到 0；释放后相对 io_nmi 滞后 1 拍；extern_interrupt 为组合直出"
    source: "inputs/rtl/L2Top.sv#L1531-L1565,L1662-L1667; inputs/rtl/IntBuffer.sv#L53-L80; inputs/rtl/RERIErrorAdapter.sv#L103-L109"
    basis: inferred
    next_action: "需 RERI/中断接口合同确认 NMI 与外部中断的用途、极性与 1 拍寄存是否符合系统要求"
  - id: FC-PF-CTRL
    statement: "io_pfCtrlFromCore_{l2_pf_master_en,l2_pf_recv_en,l2_pbop_en,l2_vbop_en,l2_cdp_en,l2_pf_delay_latency} 直连 CoupledL2 同名输入；其使能与延迟值对预取行为的实际影响由预取合同定义。"
    precondition: "复位释放；控制输入合法；功能模式下预取使能按合同配置"
    observation: "io_pfCtrlFromCore_* 到 CoupledL2 的连接不可直接端口观测；可通过预取请求/缓存副作用观察"
    timing: "组合输入；对预取行为影响时机待合同"
    source: "inputs/rtl/L2Top.sv#L1859-L1864; inputs/rtl/CoupledL2.sv#L237-L242,L2871-L2872"
    basis: inferred
    next_action: "需预取微架构合同确认各使能语义、延迟单位与可观察效果"
  - id: FC-PF-RECV
    statement: "auto_inner_l2cache_l3_pf_recv_in_{addr,addr_valid,pf_en} 与 auto_inner_l2cache_pf_recv_in_{addr,pf_source,addr_valid} 分别直连 CoupledL2 对应预取接收输入；该接口无 ready/完成信号，接受条件与可观察效果待合同确认。"
    precondition: "复位释放；预取接收输入按合法地址/flag 驱动"
    observation: "仅能通过 CoupledL2 后续预取请求、缓存内容或性能事件间接观察；无直接完成端口"
    timing: "输入到 CoupledL2 为组合连接；接受/生效延迟待合同"
    source: "inputs/rtl/L2Top.sv#L1853-L1858; inputs/rtl/CoupledL2.sv#L231-L236,L2841-L2846"
    basis: open
    next_action: "需预取合同给出 pf_recv/l3_pf_recv 的接受条件、重复/丢弃规则与可观察副作用"
  - id: FC-PF-FDBK
    statement: "io_l2_fdbk_pf_ctrl_{streamDegree,strideDegree,bertiDegree,smsDegree} 为 CoupledL2 对应输出的直通；各 2 位反馈值语义与更新时机由预取合同定义。"
    precondition: "复位释放；CoupledL2 产生合法预取反馈"
    observation: "io_l2_fdbk_pf_ctrl_* 逐拍值"
    timing: "与 CoupledL2 输出同拍；更新时机待合同"
    source: "inputs/rtl/L2Top.sv#L1865-L1868; inputs/rtl/CoupledL2.sv#L243-L246,L2873-L2876"
    basis: open
    next_action: "需预取合同定义四路 degree 反馈的编码、更新条件与消费者义务"
  - id: FC-TLB-IF
    statement: "io_l2_tlb_req_req_{valid,bits_vaddr,bits_fromHwPrefetch} 与 CoupledL2 同名输出直连，其中顶层 fromHwPrefetch 接 CoupledL2 isPrefetch；io_l2_tlb_req_resp_{valid,bits_paddr_0,bits_pbmt_0,bits_miss,bits_excp_0_{gpf,pf,af}_ld} 与 io_l2_pmp_resp_{ld,mmio} 直连 CoupledL2 对应输入；TLB/PMP 应答语义待合同确认。"
    precondition: "复位释放；TLB 请求由 CoupledL2 发出；外部 TLB/PMP 返回合法应答"
    observation: "io_l2_tlb_req_req_*、io_l2_tlb_req_resp_*、io_l2_pmp_resp_*"
    timing: "顶层端口与 CoupledL2 直连；请求/应答时序待 TLB/PMP 合同"
    source: "inputs/rtl/L2Top.sv#L1875-L1886; inputs/rtl/CoupledL2.sv#L253-L264,L2763-L2774"
    basis: open
    next_action: "需 TLB/PMP 接口合同确认地址/权限/异常字段语义、fromHwPrefetch 编码、应答延迟与 miss 处理"
  - id: FC-DFT-SRAM
    statement: "io_dft_ram_{hold,bypass,bp_clken,aux_clk,aux_ckbp,mcp_hold} 与 io_dft_cgen 直连 CoupledL2 同名输入；功能模式下这些输入取非激活值时不改变功能行为；DFT 模式下的 SRAM/时钟门控测试语义待合同。"
    precondition: "功能模式：DFT 输入为非激活值；DFT 模式：需外部 DFT 控制序列"
    observation: "功能模式下正常请求/响应不受干扰；DFT 模式效果需内部 SRAM/时钟探针或测试模式合同"
    timing: "端口直连；SRAM/时钟响应时序取决于 CoupledL2 内部 DFT 逻辑"
    source: "inputs/rtl/L2Top.sv#L1890-L1896; inputs/rtl/CoupledL2.sv#L268-L274"
    basis: open
    next_action: "需 DFT/测试模式合同确认各控制信号语义、合法序列与非激活值"
  - id: FC-PERF-CONST
    statement: "io_perfEvents_3_value、io_perfEvents_20_value、io_perfEvents_37_value、io_perfEvents_54_value 恒为 6'h0，不随任何输入或内部事件变化。"
    precondition: "任意运行状态（复位释放后）"
    observation: "io_perfEvents_{3,20,37,54}_value"
    timing: "组合常量，每个时钟采样均为 0"
    source: "inputs/rtl/L2Top.sv#L2419-L2422"
    basis: inferred
    next_action: "需性能事件合同确认这 4 路未实现是否为预期；若要求计数则需修改设计"
  - id: FC-PERF-EVENTS
    statement: "除 3/20/37/54 外的 64 路 io_perfEvents_*_value 为 CoupledL2 对应 io_perf_*_value 的直通；CoupledL2 在内部将 slice 事件经两级寄存器后输出，事件定义与计数时刻待性能合同确认。"
    precondition: "复位释放；合法运行产生对应事件"
    observation: "io_perfEvents_*_value（除常量 4 路）"
    timing: "与 CoupledL2 输出同拍；CoupledL2 内部相对事件有两级寄存延迟"
    source: "inputs/rtl/L2Top.sv#L1930-L1993; inputs/rtl/CoupledL2.sv#L308-L371,L1960-L2274,L5948-L6011"
    basis: open
    next_action: "需性能监控合同定义 64 路事件的映射、计数规则、溢出行为与预期值"
checkpoints:
  - id: CK-RESETGEN
    requirement: FC-RESETGEN
    stimulus: "复位释放后依次驱动：功能模式（dft_mode=0,scan_mode=0）reset 拉高再撤销；dft_mode=1,scan_mode=0 时 dft_lgc_rst_n 拉低再释放；scan_mode=1 时翻转 dft_lgc_rst_n；每段至少覆盖 6 个 clock 上升沿并检查撤销后的连续 4 拍。"
    observation: "每个 clock 上升沿后采样 reset_core；功能/DFT 模式下另采样 auto_inner_intBuffer_out_0 等带复位输出核对内层复位效果。"
    comparison: "与独立 ResetGen 时序模型比较：功能模式 reset=1 时 reset_core=1；reset 撤销后第 1、2 个上升沿仍为 1，第 3 个上升沿生效后为 0；dft_mode=1,scan_mode=0 时以 ~dft_lgc_rst_n 为复位源且释放滞后 3 拍；scan_mode=1 时 reset_core==~dft_lgc_rst_n 组合成立。完成义务：覆盖三种模式与异步置位/3 拍释放，等待 6 拍；复位期间内层带复位输出取复位值。当前比较模型为 RTL 推断，待独立复位/DFT 合同确认。"
  - id: CK-RSTVEC
    requirement: FC-RSTVEC
    stimulus: "复位释放后连续 8 拍向 io_reset_vector_fromTile 驱动互不相同的 48 位值 A0..A7；其中在 A3 拍附近注入一次内部复位，观察延迟链是否保持；复位释放后再驱动 5 拍新值。"
    observation: "逐拍在 clock 上升沿后采样 io_reset_vector_toCore。"
    comparison: "与独立 5 级移位寄存器模型比较：io_reset_vector_toCore(T+5)==io_reset_vector_fromTile(T)；内部复位注入期间及释放后前 5 拍延迟链不清零、不出现被强制为 0 的项。完成义务：覆盖 5 拍前导无效区、至少 3 个不同值的延迟传递与一次复位注入，总观察不少于 12 拍；复位释放后前 5 拍不直接断言为 0。"
  - id: CK-MSI-STAGE
    requirement: FC-MSI-STAGE
    stimulus: "复位释放后先驱动 fromTile_valid=1,bits=A 建立确定值，再连续驱动 (valid=1,bits=B)、(valid=0,bits=C)、(valid=0,bits=D)、(valid=1,bits=E)、(valid=0,bits=F) 共 8 拍。"
    observation: "每个上升沿后采样 io_msiInfo_toCore_valid 与 io_msiInfo_toCore_bits。"
    comparison: "与独立 1 拍寄存模型比较：valid(T+1)==fromTile_valid(T)；bits(T+1)==fromTile_valid(T)?fromTile_bits(T):bits(T)。在首次驱动前不比较无复位初值。完成义务：覆盖 valid=1 更新、连续 valid=0 保持与再次更新，观察 8 拍。"
  - id: CK-WFI-STAGE
    requirement: FC-WFI-STAGE
    stimulus: "复位释放后驱动 io_cpu_wfi_fromCore 序列 0→1→1→0→1→0→1→0，共 8 拍。"
    observation: "每个上升沿后采样 io_cpu_wfi_toTile。"
    comparison: "与独立 1 拍寄存模型比较：toTile(T+1)==fromCore(T)。首次驱动前不比较无复位初值。完成义务：观察 8 拍覆盖 0→1→0 与连续保持。"
  - id: CK-CRITERR-STAGE
    requirement: FC-CRITERR-STAGE
    stimulus: "内部复位有效时保持 2 拍观察输出；释放后驱动 fromCore 序列 0→1→1→0→1→0，共 7 拍。"
    observation: "每个上升沿后采样 io_cpu_critical_error_toTile。"
    comparison: "与独立模型比较：复位有效时输出为 0；释放后 toTile(T+1)==fromCore(T)。完成义务：覆盖复位值 0、复位后首次更新与 0→1→0 转换，观察 7 拍。"
  - id: CK-HARTRESET-STAGE
    requirement: FC-HARTRESET-STAGE
    stimulus: "内部复位有效时保持 2 拍观察输出；释放后驱动 resetInFrontend 序列 0→1→0→0→1→0，共 7 拍。"
    observation: "每个上升沿后采样 io_hartIsInReset_toTile。"
    comparison: "与独立模型比较：复位有效时输出为 1；释放后 toTile(T+1)==resetInFrontend(T)。完成义务：覆盖复位值 1、1→0 与 0→1 转换，观察 7 拍。"
  - id: CK-L3MISS-STAGE
    requirement: FC-L3MISS-STAGE
    stimulus: "复位释放后驱动 io_l3Miss_fromTile 序列 0→1→1→0→1→0→1→0，共 8 拍。"
    observation: "每个上升沿后采样 io_l3Miss_toCore。"
    comparison: "与独立 1 拍寄存模型比较：toCore(T+1)==fromTile(T)。首次驱动前不比较无复位初值。完成义务：观察 8 拍覆盖 0→1→0 与连续保持。"
  - id: CK-CLINT-STAGE
    requirement: FC-CLINT-STAGE
    stimulus: "内部复位有效时观察 valid 2 拍；释放后向 io_clintTime_fromTile 驱动 (valid=1,bits=A)、(valid=0,bits=B)、(valid=1,bits=C)、(valid=0,bits=D)、(valid=1,bits=E)、(valid=0,bits=F) 共 7 拍。"
    observation: "每个上升沿后采样 io_clintTime_toCore_valid 与 io_clintTime_toCore_bits。"
    comparison: "与独立模型比较：复位有效时 valid=0；释放后 valid(T+1)==fromTile_valid(T)；bits(T+1)==fromTile_valid(T)?fromTile_bits(T):bits(T)。完成义务：覆盖复位值、valid=1 捕获与 valid=0 保持，观察 7 拍。"
  - id: CK-TRACE-ENC
    requirement: FC-TRACE-ENC
    stimulus: "复位释放后驱动 toTile_fromEncoder_{enable,stall} 的 00→01→10→11→00→10 共 6 拍。"
    observation: "每个上升沿后采样 fromCore_fromEncoder_{enable,stall}。"
    comparison: "与独立 1 拍寄存模型比较：输出(T+1)==输入(T)。首次驱动前不比较无复位初值。完成义务：覆盖 4 种输入组合，观察 7 拍。"
  - id: CK-TRACE-REG
    requirement: FC-TRACE-REG
    stimulus: "内部复位有效时观察 groups_{0,1,2}_valid；释放后连续 10 拍驱动 mstatus 与 groups_{0,1,2}_{valid,iretire,itype} 为互异值，覆盖三组 valid 独立变化与 itype 取值 0/1/2/3。"
    observation: "每个上升沿后采样 toTile_toEncoder_mstatus、groups_{0,1,2}_{valid,iretire,itype}。"
    comparison: "与独立模型比较：groups valid 复位为 0；释放后 mstatus、iretire、itype、valid 均为输入 1 拍寄存，out(T+1)==in(T)。无复位字段在首次驱动前不比较。完成义务：覆盖三组 valid 的 0/1 与 itype 变化，观察 10 拍。"
  - id: CK-TRACE-CAPTURE
    requirement: FC-TRACE-CAPTURE
    stimulus: "复位释放后先在各 valid=1 条件下给 iaddr/ilastsize/priv/trap 各写入一次确定初值，再按序列覆盖：groups_0_valid=0 时改输入应保持；同拍输入 groups_0_valid=1 且 groups_0_bits_itype=0/3 时检查 iaddr/ilastsize/priv 捕获与 trap 不捕获；同拍输入 valid=1 且 itype=1/2 时检查 trap_cause/tval 捕获（使用同拍输入 valid/itype，不是已寄存的 toTile 输出）；groups_1/2 在 valid=0/1 时检查各自 iaddr/ilastsize；总计不少于 18 拍。"
    observation: "每个上升沿后采样 toTile_toEncoder_priv、groups_{0,1,2}_bits_{iaddr,ilastsize}、trap_cause、trap_tval。"
    comparison: "与独立条件捕获模型比较：捕获条件成立时 out(T+1)==in(T)，不成立时 out(T+1)==out(T)。完成义务：覆盖每组 valid=0/1、itype=1/2/其他及 trap 不捕获条件，观察不少于 18 拍；无复位字段先经一次有效捕获建立确定初值。"
  - id: CK-TOPPASS
    requirement: FC-TOPPASS
    stimulus: "复位释放后驱动 io_hartId_fromTile 为 3 个互异 64 值、io_msiAck_fromCore 交替 0/1，并逐一翻转 nmi_{0,1}、plic_{0,1}_0、debug_0、clint_{0,1} 每路输入 0/1，共不少于 10 拍。"
    observation: "同拍采样 io_hartId_toCore、io_msiAck_toTile 与全部 auto_inner_{nmi,plic,debug,clint}_int_out_*。"
    comparison: "与独立直通模型比较：同一拍 out==in，逐字段逐位相等，无延迟、反相或通道错接。完成义务：覆盖 7 路中断各一次翻转、msiAck 0/1 与 3 个 hartId 值，观察不少于 10 拍。"
  - id: CK-HINT
    requirement: FC-HINT
    stimulus: "在合法 L2 操作产生 hint 的序列下，令 CoupledL2 内部 sourceId 覆盖高 4 位非零、低 4 位变化的至少 4 组值，并让 valid 与 isKeyword 取 0/1；两路 hint 均覆盖。"
    observation: "同拍采样 io_l2_hint_{0,1}_{valid,bits_sourceId,bits_isKeyword}，并记录 CoupledL2 内部 sourceId（仅用于核对截断，不作为独立语义来源）。"
    comparison: "与独立层次/裁剪模型比较：valid、isKeyword 与 CoupledL2 输出同拍相等；sourceId==内部 sourceId[3:0]。高 4 位不可观察，保留为观察不足，需 hint 消费者合同确认 4 位裁剪是否足够。完成义务：两路 hint 各覆盖 valid=0/1 与高 4 位非零样本；有界观察窗口 8 拍，超时无 hint 则保留未决而非判通道缺失。"
  - id: CK-CHI-FLIT
    requirement: FC-CHI-FLIT
    stimulus: "复位释放后在 CHI 合法序列下驱动 rx rsp/dat/snp 的 flit/flitv/flitpend 与 tx req/rsp/dat 的 lcrdv，并接收 tx flit/flitv/flitpend 与 rx lcrdv；每类通道至少一次不同 flit 字段与 flitv/flitpend 组合。"
    observation: "每拍采样 io_chi_tx_{req,rsp,dat}_{flit,flitv,flitpend}、io_chi_rx_{rsp,dat,snp}_{flit,flitv,flitpend} 与 tx/rx *_lcrdv；探针记录 CoupledL2 侧对应信号以核对直通关系。"
    comparison: "与独立 CHI 协议模型比较通道合法性、flit 字段、credit 消耗/返回与 link 状态，并与 CoupledL2 侧对应信号同拍一致。当前 CHI 合同缺失，合法序列、字段语义与完成上界未决。完成义务：三类 tx 与三类 rx 通道各至少完成一次传输；在合同确认前以显式窗口（候选 256 拍）记录超时并保留未决。"
  - id: CK-CHI-CTRL
    requirement: FC-CHI-CTRL
    stimulus: "复位释放后按 CHI link 协商序列驱动 rxsactive、syscoack、tx_linkactiveack、rx_linkactivereq，并观察 txsactive、syscoreq、tx_linkactivereq、rx_linkactiveack；覆盖 link up/down 与一次 sysco 请求/应答。"
    observation: "每拍采样 io_chi_txsactive/rxsactive、syscoreq/syscoack、tx_linkactivereq/ack、rx_linkactivereq/ack。"
    comparison: "与独立 CHI linkactive/sysco 状态机比较请求→应答握手顺序与 link 状态；当前合法序列与超时上界待 CHI 合同。完成义务：覆盖 linkactive 升/降与一次完整 sysco 握手；显式窗口（候选 256 拍）内未完成应答记为未决/设施待确认，不直接归为设计缺陷。"
  - id: CK-NODEID
    requirement: FC-NODEID
    stimulus: "在合法 CHI 事务中令 io_nodeID 依次取 0、1、0x7FF 等不同合法值，观察发出的 CHI tx flit。"
    observation: "io_nodeID 输入与 io_chi_tx 各 flit 中待合同定义的 node ID 字段。"
    comparison: "当前未决：缺 CHI 合同对 node ID 位域、编码方式（原样透传或重编码）和合法值域的定义，无法形成独立预期。完成义务：先记录三组 io_nodeID 取值下 tx flit 的候选映射并保留 open；合同补齐后逐字段核对。"
  - id: CK-L1L2-0
    requirement: FC-L1L2-0
    stimulus: "复位释放后从 auto_inner_l1_l2_fabric_in_0 发起合法 TileLink A 请求（覆盖该接口支持的 Get/Put 等 opcode、多种 size/address/source），按协议返回 B/C/D/E；对 D ready 施加 0/1 背压并交错至少 2 个请求。"
    observation: "在 A/B/C/D/E 的 valid&&ready 上升沿采样 payload；同拍记录 fabric 与 CoupledL2 边界（探针）用于核对路由。"
    comparison: "与独立 TileLink/内存模型比较：每个已接受 A 请求得到对应 D 响应（source/opcode/param/size/address/data/denied/corrupt 一致），无丢失、重复或错误顺序；B/C/E 按协议握手。完成义务：覆盖至少 3 种 opcode、2 种 size、背压恢复与多请求交错；完成上界待协议合同给出，在合同前以显式窗口（候选 512 拍）记录未完成响应并保留未决。"
  - id: CK-L1L2-1
    requirement: FC-L1L2-1
    stimulus: "复位释放后从 auto_inner_l1_l2_fabric_in_1 发起合法 TileLink A 请求，覆盖 user_alias、user_vaddr、user_needHint 取不同值，opcode/size/address/source 变化，并对 D ready 施加背压与多请求交错。"
    observation: "在 A/B/C/D/E 的 valid&&ready 上升沿采样 payload，重点记录 user_alias、user_vaddr、user_needHint 与 source。"
    comparison: "与独立 TileLink/内存模型比较：每个已接受 A 请求得到唯一 D 响应，user 字段按协议传递，B/C/E 握手正确且无丢失/重复。完成义务：覆盖 user 字段变化、背压与至少 2 个交错请求；完成上界待协议合同，候选观察窗口 512 拍。"
  - id: CK-L1L2-2
    requirement: FC-L1L2-2
    stimulus: "复位释放后从 auto_inner_l1_l2_fabric_in_2 发起合法 A 请求（仅 A/D 端口），覆盖多种 opcode/size/address/source，并对 D ready 施加背压。"
    observation: "auto_inner_l1_l2_fabric_in_2_{a,d} 的 valid&&ready 上升沿与 payload。"
    comparison: "与独立 TileLink 模型比较：每个已接受 A 请求得到唯一 D 响应，字段一致，无丢失/重复；该端口不存在 B/C/E，不对其做断言。完成义务：覆盖至少 3 种 opcode、2 种 size 与背压恢复；完成上界待协议合同，候选观察窗口 512 拍。"
  - id: CK-PTW-PATH
    requirement: FC-PTW-PATH
    stimulus: "复位释放后从 auto_inner_ptw_to_l2_buffer_in 发起合法 A 请求，mask/data 取合法值，覆盖连续 2 个请求与 D 侧背压，同时让 fabric in_3 短暂反压。"
    observation: "auto_inner_ptw_to_l2_buffer_in_{a,d} 的 valid&&ready 与 payload；fabric auto_in_3 的 A/D 端口（探针）记录 opcode/param/size/source/address/user_reqSource/corrupt 与 mask/data。"
    comparison: "与独立 PTW/TileLink 模型比较：A 的 opcode/param/size/source/address/user_reqSource/corrupt 原样到达 fabric in_3；mask/data 未连接（需 PTW 合同确认丢弃预期）；每个 A 得到一次 D 响应并经 TLBuffer_6 返回。完成义务：覆盖背压与连续请求；丢弃 mask/data 的预期在合同确认前保留未决；候选完成窗口 512 拍。"
  - id: CK-IMMIO-0
    requirement: FC-IMMIO-0
    stimulus: "复位释放后从 auto_inner_i_mmio_buffer_in 发起合法 A 请求，param/address/user_memPageType_NC/user_memBackType_MM/corrupt 取不同值，施加 D ready 背压并覆盖 2 个连续请求。"
    observation: "auto_inner_i_mmio_buffer_in_{a,d} 与 xbar in_0 的 A/D 端口（探针），记录固定字段与输入字段。"
    comparison: "与独立 I-MMIO 接口模型比较：进入 xbar 的 A 中 opcode==4'h4、size==2'h3、source==1'h0、mask==8'hFF、data==64'h0；param/address/MM/NC/corrupt 与输入一致；D 响应返回顶层。完成义务：覆盖背压与至少 2 组地址/user 属性；固定字段是否符合 I-MMIO 合同待独立确认，候选完成窗口 256 拍。"
  - id: CK-BUFFERS-1
    requirement: FC-BUFFERS-1
    stimulus: "复位释放后从 auto_inner_buffers_in 发起合法 64 位 A 请求，地址分别命中 xbar 三个出口；对 user_memBackType_MM 与 user_memPageType_NC 覆盖 00/01/10/11 四种组合；对 D ready 施加背压。"
    observation: "auto_inner_buffers_in_{a,d}、auto_inner_buffers_out_{a,d} 及 xbar in_1/out_1（探针）的 valid&&ready 与 payload。"
    comparison: "与独立模型比较：source 4b 进入 xbar 时零扩展为 5b（高位 0）；MM/NC 两位经两次交换后到达 xbar in_1 时与顶层输入同值（净恒等）；每个请求恰好一次响应；路由到 out_1 的响应出现在 buffers_out。完成义务：覆盖 4 组 MM/NC、3 个出口与背压恢复；候选完成窗口 512 拍。"
  - id: CK-XBAR-ROUTE
    requirement: FC-XBAR-ROUTE
    stimulus: "复位释放后分别从 auto_in_0（I-MMIO）和 auto_in_1（buffers_in）发起覆盖 out_0（0x38010000+4KB 窗口）、out_1（0x38022080+128B 窗口）、out_2（低地址及 TLXbar_5.sv 前缀窗口）的请求，包括窗口边界与窗口外地址；对各出口 ready 施加背压。"
    observation: "xbar in_0/in_1 与 out_0/out_1/out_2 的 valid&&ready 与 payload（探针）；顶层可观察的 buffers_out/RERI 寄存器响应。"
    comparison: "与独立 TLXbar 地址映射模型比较：requestAIO_x_0 路由到 out_0、x_1 到 out_1、x_2 到 out_2，同一请求不命中多个出口；in_0 的 source[4:0]={4'h8, in_source[0]}（5'b1000x），in_1 的 source[4:0]={1'b0, in_source[3:0]}；out_0/out_1 的 address==输入 address[29:0]，out_2 保留完整 address[47:0]；响应按 source 返回发起端口，每请求恰好一次。完成义务：覆盖三类出口、两入口、窗口边界与背压；全部地址窗口需独立地址映射合同确认，候选完成窗口 512 拍。"
  - id: CK-MMIO-BRIDGE
    requirement: FC-MMIO-BRIDGE
    stimulus: "复位释放后发起命中 out_2 的请求，覆盖不同 opcode/size/source/mask/data 与 MM/NC 属性，并对 CoupledL2 mmioBridge ready 施加背压。"
    observation: "xbar out_2 与 CoupledL2.auto_mmioBridge_mmio_in_{a,d}（探针）及顶层对应响应的 valid&&ready 与 payload。"
    comparison: "与独立 MMIOBridge 模型比较：A 通道字段保持、D 响应按 source 返回且每请求恰好一次；错误/denied 语义待 mmioBridge 合同。完成义务：覆盖背压、连续请求与 MM/NC 变化；候选完成窗口 512 拍，超时或响应不符保留真实结果与归因。"
  - id: CK-SPECSINK
    requirement: FC-SPECSINK
    stimulus: "复位释放后按 fabric 合法序列提交 3 路 candidate（id 互异，覆盖不同 vaddr/paddr/grow/alias/channel），再按 id 发起 resolve（commit=0/1）；当前不存在 committed 输出。"
    observation: "auto_inner_l1_l2_fabric_spec_sink_in_candidate_{0,1,2}_ready 与 resolve_{0,1,2}_{valid,id,commit}；明确记录 committed 端口缺失。"
    comparison: "当前未决：缺 CustomL1L2Fabric 合同对候选接受条件、id 匹配、重复/撤销处理、resolve 时序与提交语义的定义；顶层无 committed 完成信号，不能形成独立完成判据。完成义务：记录 3 路 candidate/resolve 的有界窗口（候选 256 拍）行为候选与 ready 接受情况；合同补齐并具备可观察完成点后逐 id 判定，在此之前不声称通过。"
  - id: CK-L2-RW
    requirement: FC-L2-RW
    stimulus: "复位释放后通过 L1 三端口发起合法读/写/原子/探测事务，在 CHI 侧模拟合法内存响应，覆盖命中、未命中、写回、替换与多请求交错。"
    observation: "L1 端口 D/B/C 响应、io_chi_tx/rx 通道与 CoupledL2 可见状态（探针）。"
    comparison: "当前 open：缺独立缓存一致性/CHI/TileLink 合同、内存模型与完成上界，不能形成完整预期。完成义务：先执行单个读与单个写作为连通性探针并记录观察；待合同与参考模型就绪后覆盖命中/未命中/写回/替换/探测并逐拍比较。候选观察窗口 1024 拍，未完成不冒充 PASS。"
  - id: CK-L2-ERR
    requirement: FC-L2-ERR
    stimulus: "在 CoupledL2 中注入可上报 ECC 错误（具体注入机制待错误合同），观察 io_error_valid/io_error_address 到 RERI source 2 的传递、record 4 捕获与通知。"
    observation: "CoupledL2.io_error_valid、io_error_address、RERI source 2 输入（内部探针）以及 RERI record 4 寄存器读回。"
    comparison: "与独立错误模型比较：error_valid 有效时 source 2 的 severity=2'b11、errorPaddr={2'h0, io_error_address}；RERI 将事件映射到 record 4，status/address/timestamp 按 RERI 规则更新。当前错误注入与独立合同缺失，完成义务：先记录一次可产生的 l2 错误事件并读回 record 4；合同补齐后按拍比较。"
  - id: CK-L2-MISS
    requirement: FC-L2-MISS
    stimulus: "复位释放后先运行至少 1 拍建立无复位寄存器确定值，再制造已知 hit 与 miss 场景（需独立 miss 定义），逐拍观察 io_l2Miss。"
    observation: "io_l2Miss 逐拍值，并记录 CoupledL2 四 slice 的 io_l2Miss（探针）。"
    comparison: "与独立模型比较：io_l2Miss(T+1)==OR(slice_io_l2Miss(T))；复位后首次事件前不比较无复位初值。hit/miss 判定规则待微架构合同。完成义务：覆盖至少一次 hit 与一次 miss；若事件定义未确认则保留未决，不以初值 0 作为通过依据。"
  - id: CK-BEU-ERR
    requirement: FC-BEU-ERR
    stimulus: "复位释放后分别驱动 io_reri_errors_source_0/1/3，覆盖 errorSource=0/1、severity=0/1/2/3 与不同 errorPaddr；另通过 CoupledL2 内部事件覆盖 source 2；按合法序列观察 record 0/1/2/3/4/6/7 写入、覆盖优先级与通知。"
    observation: "经 xbar out_0 读回 RERI header/record 控制、状态、地址、时间戳（探针）；逐拍采样 auto_inner_reri_extern_interrupt_source_out_0 与 auto_inner_intBuffer_out_0。"
    comparison: "与独立 RERI 模型比较：source 0 errorSource=1/0→record 0/1；source 1 errorSource=1/0→record 2/3；source 2→record 4；source 3 errorSource=0/1→record 6/7；record 5 无硬件事件输入；severity 0 不产生事件，1/2/3 分别对应 CE/UED/UEC；记录 status/address/timestamp 与复位值按 RTL 推断；UEC notification 经 IntBuffer 延后 1 拍输出，CE/UED notification 直接输出。当前 RERI 合同缺失，覆盖规则、CE informational 条件与通知极性均待确认，不能把推断行为当 confirmed PASS。"
  - id: CK-BEU-REG
    requirement: FC-BEU-REG
    stimulus: "复位释放后经 xbar out_0 对 0x38010000+偏移发起 Get（opcode=4'h4）与非 Get 写，覆盖 header 0x00/0x08/0x10、8 个 record 的 +0x00/+0x08/+0x10/+0x18/+0x20/+0x28 偏移、未映射偏移、不同 byte mask 与 D ready 背压。"
    observation: "TLXbar out_0、buffers_4 与 TLRERIErrorAdapter 的 A/D 端口（探针）；发起请求的顶层 D 响应（auto_inner_i_mmio_buffer_in_d_* 或 auto_inner_buffers_in_d_*）；RERI 记录读回。"
    comparison: "与独立 RERI 寄存器模型比较：addr[11:10]==0 且 addr[9:3] 命中稀疏寄存器字；header 0x10 返回记录有效位图；record i 基址 0x40+0x40*i，控制/状态/地址/时间戳分别在 +0x00/+0x08/+0x10/+0x28，+0x18/+0x20 读 0；Get 返回 opcode=4'h1，非 Get 写按 byte mask 更新；D valid=A valid、A ready=D ready，size/source 回显，param/sink/denied/corrupt 在 TLBuffer_16 边界为 0。完成义务：覆盖 header、record、未映射、mask、读写与背压；字段语义需独立 RERI 合同确认。"
  - id: CK-INTBUF
    requirement: FC-INTBUF
    stimulus: "内部复位有效时观察 auto_inner_intBuffer_out_0 2 拍；释放后通过 RERI UEC 事件使 io_nmi 产生 0→1→0，同时通过 CE/UED 事件使 io_extern_interrupt 产生独立变化，以区分两路。"
    observation: "逐拍采样 auto_inner_intBuffer_out_0、auto_inner_reri_extern_interrupt_source_out_0 以及内部 io_nmi/io_extern_interrupt 探针。"
    comparison: "与独立 IntBuffer/RERI 模型比较：复位有效时 IntBuffer 输出 0；释放后 auto_inner_intBuffer_out_0(T+1)==io_nmi(T)；auto_inner_reri_extern_interrupt_source_out_0 直接等于 io_extern_interrupt，不假定二者是同一信号的延迟副本。完成义务：覆盖复位值、UEC NMI 上升/下降与 CE/UED 外部中断变化；通知条件为 RTL 推断，待合同确认。"
  - id: CK-PF-CTRL
    requirement: FC-PF-CTRL
    stimulus: "复位释放后逐项翻转 io_pfCtrlFromCore_* 的 5 个使能与 l2_pf_delay_latency 的不同值，在相同合法 L2 请求/预取场景下做开关对比。"
    observation: "io_pfCtrlFromCore_* 输入；通过 CoupledL2 后续预取请求、缓存响应或性能事件间接观察效果。"
    comparison: "当前未决：需预取合同定义各使能对预取算法的影响、延迟单位与可观察效果。完成义务：每种使能至少一次开/关对照并在候选窗口（512 拍）内记录差异；合同补齐前仅保留候选，不判定正确性。"
  - id: CK-PF-RECV
    requirement: FC-PF-RECV
    stimulus: "复位释放后驱动 auto_inner_l2cache_pf_recv_in 的 addr/pf_source/addr_valid 与 auto_inner_l2cache_l3_pf_recv_in 的 addr/addr_valid/pf_en 合法组合，并施加相邻 L2 请求作为观测锚点。"
    observation: "预取接收输入端口（输入）；通过后续预取请求、缓存数据或性能事件间接观察效果；无 ready/完成端口。"
    comparison: "当前未决：缺接受条件、重复/丢弃规则与可观察副作用合同；不能因无 ready 而默认已接受。完成义务：记录候选窗口（512 拍）内输入引起的可观察副作用并保留 open；合同补齐后定义预期。"
  - id: CK-PF-FDBK
    requirement: FC-PF-FDBK
    stimulus: "复位释放后运行合法 L2/预取请求序列，覆盖不同预取触发与反馈场景，逐拍观察四路 degree 输出。"
    observation: "io_l2_fdbk_pf_ctrl_{streamDegree,strideDegree,bertiDegree,smsDegree} 逐拍值。"
    comparison: "当前未决：需预取合同定义四路反馈的编码、更新条件与预期值；当前仅能核对顶层与 CoupledL2 对应输出同拍直通。完成义务：记录至少 3 组不同场景的反馈值并保留 open，待合同确认后比对。"
  - id: CK-TLB-IF
    requirement: FC-TLB-IF
    stimulus: "复位释放后触发 CoupledL2 发出 io_l2_tlb_req_req（fromHwPrefetch=0/1，不同 vaddr），由外部 TLB/PMP 返回合法 resp（valid/miss/excp/paddr/pbmt_0）与 pmp_resp_ld/mmio 组合。"
    observation: "逐拍采样 io_l2_tlb_req_req_*、io_l2_tlb_req_resp_*、io_l2_pmp_resp_*。"
    comparison: "当前未决：需 TLB/PMP 合同定义请求/应答字段、miss/异常组合、延迟与重试规则；当前仅能验证引脚直连与握手存在。完成义务：覆盖正常翻译、miss、gpf/pf/af 与 pmp 拒绝各一次，记录候选窗口（512 拍）行为，待合同后判定。"
  - id: CK-DFT-SRAM
    requirement: FC-DFT-SRAM
    stimulus: "功能模式下将 io_dft_ram_* 与 io_dft_cgen 固定为非激活值，运行一条完整 L2 读写；DFT 模式需外部 DFT 合同定义合法测试序列。"
    observation: "功能模式下正常请求/响应与内部 SRAM/时钟无异常；DFT 模式需内部探针与合同预期。"
    comparison: "当前未决：仅能对照功能模式非激活不干扰；DFT SRAM/时钟门控语义缺合同。完成义务：功能模式完成一次读写作为非干扰基线；DFT 模式待合同后补测，本轮保留 open。"
  - id: CK-PERF-CONST
    requirement: FC-PERF-CONST
    stimulus: "复位释放后在空闲、合法请求活动与错误事件三种状态下逐拍观察四路常量输出。"
    observation: "逐拍采样 io_perfEvents_{3,20,37,54}_value。"
    comparison: "与独立常量模型比较：每个上升沿采样均为 6'h0，且不随任何输入或事件变化。完成义务：覆盖空闲、活动与错误状态，观察不少于 12 拍；4 路均检查。"
  - id: CK-PERF-EVENTS
    requirement: FC-PERF-EVENTS
    stimulus: "复位释放后运行合法 L2 请求、命中/未命中、写回、错误与预取事件，逐拍观察除 3/20/37/54 外的 64 路 perfEvents。"
    observation: "逐拍采样 io_perfEvents_*_value（除常量 4 路）与 CoupledL2 侧对应输出（探针）。"
    comparison: "当前未决：需性能合同定义每路事件映射、计数/清零规则与延迟；当前仅能核对顶层与 CoupledL2 输出同拍直通及已知初值后无 X/Z。完成义务：记录至少 3 类事件下的候选计数并保留 open，合同补齐后逐事件形成预期并比较。"
```
