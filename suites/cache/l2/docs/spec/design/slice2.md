# slice2（Slice_2）设计规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `Slice_2` · [来源与回归证据](../../../manifest/slice2.json)

新增 A 通道 echo_isKeyword 输入。通过当前实例的 SinkA 原生信号检查 valid 和关键字的四种组合及撤销，期望空闲时清零、有效时按输入传递。保留原目录、仲裁、数据和回压场景。此局部检查不能推导跨切片一致性。

## 历史合同与证据范围（task-42）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 1. 范围与资料盘点

本次验证 DUT 为 `l2/slice2`，RTL top 为 `Slice_2`（`inputs/rtl/Slice_2.sv`，10652 行）。RTL 由 CIRCT firtool-1.149.0 生成，任务基线为 node009 XiangShan `5c80ed989e73627875fc0d7ff03516daee0aec84`。

输入盘点已通过 `UTProject(action="inspect")` 与 `UTProject(action="scaffold")` 完成，结果记录在 `ut_project/results/input_inventory.json`：共 87 个 RTL 源文件、约 70053 条物理行，`document_mode=derive`，`documents={}`，`environment=env/__init__.py`，`tests=[tests]`，`design_spec=docs/spec/design/slice2.md`，`verification_spec=docs/spec/verification/slice2.md`。输入指纹已登记，全部输入保持只读。

本次没有随任务提供任何独立规格、协议或微架构文档（`documents` 为空）。套件骨架 `docs/spec/design/slice2.md`、`docs/spec/verification/slice2.md` 和 `testbenches/slice2/README.md` 只提供切分与绑定线索，不构成独立规格证据。因此本规格中所有行为要求只能标记 `inferred`（从 staged RTL 推断）或 `open`（关键规则未定，需负责人确认），不存在可标记 `confirmed` 的要求。后续任何 `confirmed` 判定都必须有启动时已提供且内容未变化的独立资料，否则保持 `inferred` 或 `open`。

构建映射：`ucv.json` 登记 `duts.slice2.top = Slice_2`、Python 导出名 `Slice_2Dut`；`ucagent-ut.yaml` 的 `ut_native_build_recipe` 以 `inputs/rtl/Slice_2.sv` 为 `source_file`，`filelist` 列出其余 86 个 `.sv` 依赖（含 `L2Directory_2.sv`、`L2DataStorage_2.sv`、`L2Slice_2.sv`、各 SRAM 宏与 `array_*`/`ram_*`/`sram_array_*` 模型），`jobs=2`、`timing=false`、`build_timeout=3600`。87 个 staged RTL 文件均已存在并与 `filelist` 一一对应，盘点未报告缺失构建输入或额外范围外依赖。

工程入口：`ut_project/workspace.json` 登记 `fixtures=conftest.py`、`environment=env/__init__.py`、`tests=[tests]`、设计/验证规格路径；`ut_project/toffee.toml` 指定 `dut_package = "dut"`；`ut_project/pytest.ini` 配置 `testpaths=tests` 与 `scenario`/`selftest` 标记。当前 `ut_project/` 尚未创建 `conftest.py`、`env/__init__.py`（目录为空）与任何测试；`testbenches/slice2/env.py` 与 `transactions.py` 仍是占位实现。这些属于后续阶段工作，本阶段不实现全量用例，也不声称任何硬件功能已经验证。

## 2. DUT 身份、参数与版本

- 逻辑身份：`l2/slice2`。
- 生成 top：`Slice_2`；生成器：CIRCT firtool-1.149.0。
- 版本基线：node009 XiangShan `5c80ed989e73627875fc0d7ff03516daee0aec84`。
- 套件绑定线索（非独立规格证据）：源码位置 `XSCache/src/main/scala/coupledL2/Slice.scala:31`，实例 `XSTop.core_with_l2.l2top.inner_l2cache.slices_2`，绑定样本 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`（含 `--fpga-platform --reset-gen`）。
- 参数与配置：`Slice_2` 顶层没有 Verilog module parameter，是固定展开的配置。由端口宽度、地址切片和 SRAM 组织推断（`inferred`）：
  - 单时钟 `clock` 与复位 `reset`；顶层寄存器使用 `always @(posedge clock or posedge reset)`，为异步高有效复位；SRAM 阵列内容不随 `reset` 清零。
  - 1024 sets（`SinkA` 取 `address[17:8]` 为 `set[9:0]`）、8 ways（way 索引 3 bit、wayOH/wayMask 8 bit）、64B cache line（数据通路读写 512 bit；每 line 由 4 个 128-bit 片段组成，SRAM 字宽 137 bit 对应 128 bit 数据加 9 bit 校验类开销）。tag 位宽 30 bit（`address[47:18]`，目录阵列每路 37 bit 存储宽度）。
  - 目录元数据每路 16 bit：`dirty`、`state[1:0]`、`clients`、`alias[1:0]`、`prefetch`、`prefetchSrc[3:0]`、`accessed`、`tagErr`、`dataErr`、`cdpPfDepth[1:0]`；replacer 16 bit/set；origin bit 8 bit/set。
  - 16 个 MSHR（`MSHRCtl.sv` 中 `mshrs_0..15`，`Directory_2` 对应 `io_msInfo_0..15`）；请求/授权/发送队列多为 16 项（`Queue16_*`），指示响应队列为 2 项（`Queue2_*`），chosenQ 为 1 项（`Queue1_*`），prefetch 授权队列为 10 项（`Queue10_GrantBuffer_Anon`）。
  - SRAM 阵列共 18 个 bank：Directory_2 侧 10 个（tag 4×`512x148`、meta 2×`512x128`、replacer 2×`512x16`、origin 2×`512x8`，由 `SplittedSRAM_7..10` 及 `L2Directory_2` 组织），DataStorage_2 侧 8 个（2×`GatedSplittedSRAM_4/5`，每块 4×`4096x137`，由 `L2DataStorage_2` 组织）。顶层 `L2Slice_2` 把 `boreChildrenBd_bore_*` 请求打拍后按 `array` 编号 `0x35..0x3E`（Directory 10 个）和 `0x3F..0x46`（DataStorage 8 个）分发到两条子管线，并以 `reqReg & (toNextPipeline_0_ack | toNextPipeline_1_ack)` 产生 `boreChildrenBd_bore_ack`。

## 3. 顶层接口与责任边界

`Slice_2` 是 XiangShan 的 L2 cache slice，核心职责是：接收来自 L1/一致性客户端的入向 CHI 类请求与 snoop 响应，完成目录/数据查表、命中与缺失处理、MSHR 跟踪、替换与回写、向 L1 返回响应/数据/提示、向 NoC（下一级）发出 tx 请求/响应/数据并接收 rx 响应/数据/snoop，同时提供预取训练、CDP 触发、credit 查询/授予、错误上报、`l2Miss`、性能计数以及 SRAM 宏控制与 MBIST bore 通路。以下按接口分组列出本层责任与外部承接；所有语义均为从 RTL 端口/连接推断（`inferred`），未见独立协议文档。

| 接口组 | 端口要点 | 本层责任 | 上游/下游承接（不在本 DUT 证明） |
|---|---|---|---|
| 时钟/复位 | `clock`、`reset` | 复位后内部寄存器进入登记初值；异步复位生效沿见 RTL | 复位生成时序、复位脉冲长度与在途事务取消语义由上层/复位源承接（`open`） |
| 入向请求 A | `io_in_a_valid/ready`、opcode[3:0]、param[2:0]、size[2:0]、source[7:0]、address[47:0]、user_reqSource[4:0]、user_alias[1:0]、user_vaddr[43:0]、user_needHint、corrupt | 在 `valid && ready` 握手接收请求；与 `io_prefetch_req` 经 `SinkA` 合流进入任务通路 | 请求编码合法性、地址对齐、来源与 alias 编码、请求重试/撤销由生产者（L1/客户端）承接 |
| 入向 snoop 响应 C | `io_in_c_valid/ready`、opcode[2:0]、param[2:0]、size[2:0]、source[7:0]、address[47:0]、data[255:0]、corrupt | 经 `SinkC` 接收 C 通道事务并进入任务通路 | C 通道事务编码与数据一致性由客户端承接 |
| 出向响应 B/D、E | `io_in_b_valid/ready`、opcode[2:0]、param[1:0]、address[47:0]、data[255:0]；`io_in_d_valid/ready`、opcode[3:0]、param[1:0]、source[7:0]、sink[7:0]、denied、echo_isKeyword、data[255:0]、corrupt；`io_in_e_valid`、sink[7:0] | 经 `MSHRCtl`/`GrantBuffer`/`MainPipe_1` 产生 B/D 通道响应与数据，并接收 E 通道授权确认 | `ready` 背压行为由接收端；txnID/source/sink 端到端唯一性由上层保证 |
| L1 Hint | `io_l1Hint_valid/ready`、sourceId[7:0]、isKeyword、hasData、isDcache | `MainPipe_1`/`CustomL1Hint` 产生提示事务 | 提示消费与是否采用由 L1 决定 |
| 预取训练/请求/响应 | `io_prefetch_train_*`（tag[31:0]、set[9:0]、needT、source[7:0]、vaddr[43:0]、hit、prefetched、pfsource[3:0]、reqsource[4:0]、evict_tag[31:0]、evict_set[9:0]、cdp_*）；`io_prefetch_req_*`（tag/set/vaddr/needT/source/pfSource[4:0]/cdpPfDepth[1:0]）；`io_prefetch_resp_valid/ready` | 接收预取请求并把预取训练/响应结果输出 | 预取策略、训练采信与过滤由上层训练器/预取器承接 |
| 数据回填/错误/缺失指示 | `io_dataRefill_valid`、`io_dataRefill_bits_latency[15:0]`；`io_error_valid`、`io_error_bits_valid`、`io_error_bits_address[45:0]`；`io_l2Miss` | `MSHRCtl` 报告 refill 与 l2Miss，`MainPipe_1` 产生 error，经顶层寄存器输出 | 错误处理策略、性能观测消费由上层承接 |
| 出向 NoC tx | `io_out_tx_req_*`（ready/valid、qos、txnID、returnNID、stashNIDValid、returnTxnID、opcode[6:0]、addr[47:0]、ns、likelyshared、allowRetry、order、pCrdType、memAttr_*、snpAttr、lpIDWithPadding、snoopMe、expCompAck、tagOp、traceTag、mpam_*、rsvdc）；`io_out_tx_rsp_*`（qos、tgtID、txnID、opcode[4:0]、respErr、resp、fwdState、cBusy、dbID、pCrdType、tagOp、traceTag）；`io_out_tx_dat_*`（tgtID、txnID、homeNID、opcode[3:0]、respErr、resp、dataSource、dbID、ccID、dataID、traceTag、be[31:0]、data[255:0]、dataCheck[31:0]、poison[3:0]） | `TXREQ/TXRSP/TXDAT` 向 NoC 发出请求、响应与数据，并在 `valid && ready` 完成传输 | NoC 侧路由、保序、重试、ID 分配与反压由下游承接 |
| 入向 NoC rx | `io_out_rx_rsp_*`（valid、srcID、txnID、opcode[4:0]、respErr、resp、dbID、pCrdType、traceTag）；`io_out_rx_dat_*`（valid、txnID、homeNID、opcode[3:0]、respErr、resp、dbID、dataID、traceTag、data[255:0]、dataCheck[31:0]、poison[3:0]）；`io_out_rx_snp_*`（ready/valid、qos、srcID、txnID、fwdNID、fwdTxnID、opcode[4:0]、addr[44:0]、ns、doNotGoToSD、retToSrc、traceTag、mpam_*） | `RXRSP/RXDAT/RXSNP` 接收 NoC 返回的响应、数据与 snoop，并处理其流控 | NoC 侧响应配对、错误注入与 snoop 生成由下游/一致性控制器承接 |
| 信用查询/授予 | `io_pCrd_0..15_query_valid`、`query_bits_pCrdType[3:0]`、`query_bits_srcID[10:0]`；`io_pCrd_0..15_grant` | `MSHRCtl` 查询并消费 credit 授予 | credit 生成节奏与拥塞控制由 NoC/credit 管理方承接 |
| CDP 触发 | `io_cdp_triggers_valid`、`bits_data[511:0]`、`bits_pfDepth[1:0]`、`bits_pfSource[3:0]`、`bits_isHit` | `MainPipe_1` 产生 CDP 触发事件 | CDP 数据消费与训练由上层承接 |
| 性能计数 | `io_perf_0,1,3..16_value[5:0]`（共 16 个，无 `io_perf_2`） | `MSHRCtl` 维护 6-bit 计数器，经两级寄存器输出 | 计数器语义、采样周期与上层聚合由上层承接（具体事件定义 `open`） |
| SRAM 宏控制 | `sigFromSrams_bore_0..17_{ram_hold,ram_bypass,ram_bp_clken,ram_aux_clk,ram_aux_ckbp,ram_mcp_hold,cgen}`（18×7 输入） | 透传到 18 个 SRAM bank 的时钟门控/旁路/保持/测试控制 | SRAM 宏行为与时钟树/电源管理由 SRAM wrapper 与上层承接 |
| MBIST/bore | `boreChildrenBd_bore_{array[6:0],all,req,ack,writeen,be[7:0],addr[12:0],indata[147:0],readen,addr_rd[12:0],outdata[147:0]}` | `L2Slice_2` 对 bore 请求打拍并分发到 Directory/DataStorage 子管线；子管线把 bore 访问落到对应 SRAM bank | 外部 MBIST 控制器与测试算法由上层承接；bore 与正常访问的互斥/仲裁规则未确认（`open`） |

内部层次：`Slice_2` 实例化为 `SinkA`、`SinkC`、`GrantBuffer`、`TXREQ`、`TXDAT`、`TXRSP`、`RXSNP`、`RXDAT`、`RXRSP`、`Directory_2`、`DataStorage_2`、`MSHRBuffer`、`MSHRBuffer_1`、`RequestArb`、`MainPipe_1`、`RequestBuffer`、`MSHRCtl`、`L2Slice_2`；其下含 `CustomL1Hint`、`SourceB`、`MSHRSelector`、16×`MSHR`、`TwoLevelRRArbiter_*`/`FastArbiter_*`/`Arbiter3_*` 仲裁器、`Queue16_*`/`Queue2_*`/`Queue1_*`/`Queue10_*` 队列及 SRAM 模板。除顶层端口外，内部状态（MSHR 表、替换器、请求缓冲、MainPipe 流水、SRAM 内容）不可在端口直接观察；后续如需用波形观察内部信号，只作为失败归因证据，不作为独立预期来源。

### 3.1 顶层端口方向与位宽清单

以下逐项核对 `inputs/rtl/Slice_2.sv` 第 46–446 行的全部顶层端口（`in`/`out` 为端口方向，括号内为位宽）。位宽与方向来自生成 RTL，作为物理接口事实；其语义仍需独立资料确认。

| 通道/组 | 端口（方向:位宽） |
|---|---|
| 时钟/复位 | `clock`(in:1)、`reset`(in:1) |
| A 通道 | `io_in_a_ready`(out:1)、`io_in_a_valid`(in:1)、`io_in_a_bits_opcode`(in:4)、`io_in_a_bits_param`(in:3)、`io_in_a_bits_size`(in:3)、`io_in_a_bits_source`(in:8)、`io_in_a_bits_address`(in:48)、`io_in_a_bits_user_reqSource`(in:5)、`io_in_a_bits_user_alias`(in:2)、`io_in_a_bits_user_vaddr`(in:44)、`io_in_a_bits_user_needHint`(in:1)、`io_in_a_bits_corrupt`(in:1) |
| B 通道 | `io_in_b_ready`(in:1)、`io_in_b_valid`(out:1)、`io_in_b_bits_opcode`(out:3)、`io_in_b_bits_param`(out:2)、`io_in_b_bits_address`(out:48)、`io_in_b_bits_data`(out:256) |
| C 通道 | `io_in_c_ready`(out:1)、`io_in_c_valid`(in:1)、`io_in_c_bits_opcode`(in:3)、`io_in_c_bits_param`(in:3)、`io_in_c_bits_size`(in:3)、`io_in_c_bits_source`(in:8)、`io_in_c_bits_address`(in:48)、`io_in_c_bits_data`(in:256)、`io_in_c_bits_corrupt`(in:1) |
| D 通道 | `io_in_d_ready`(in:1)、`io_in_d_valid`(out:1)、`io_in_d_bits_opcode`(out:4)、`io_in_d_bits_param`(out:2)、`io_in_d_bits_source`(out:8)、`io_in_d_bits_sink`(out:8)、`io_in_d_bits_denied`(out:1)、`io_in_d_bits_echo_isKeyword`(out:1)、`io_in_d_bits_data`(out:256)、`io_in_d_bits_corrupt`(out:1) |
| E 通道 | `io_in_e_valid`(in:1)、`io_in_e_bits_sink`(in:8) |
| L1 Hint | `io_l1Hint_ready`(in:1)、`io_l1Hint_valid`(out:1)、`io_l1Hint_bits_sourceId`(out:8)、`io_l1Hint_bits_isKeyword`(out:1)、`io_l1Hint_bits_hasData`(out:1)、`io_l1Hint_bits_isDcache`(out:1) |
| 预取训练 | `io_prefetch_train_valid`(out:1)、`bits_tag`(out:32)、`bits_set`(out:10)、`bits_needT`(out:1)、`bits_source`(out:8)、`bits_vaddr`(out:44)、`bits_hit`(out:1)、`bits_prefetched`(out:1)、`bits_pfsource`(out:4)、`bits_reqsource`(out:5)、`bits_evict_tag`(out:32)、`bits_evict_set`(out:10)、`bits_cdp_vpn_train_valid`(out:1)、`bits_cdp_filter_train_hit`(out:1)、`bits_cdp_filter_train_evict`(out:1)、`bits_is_cdp_train`(out:1)、`bits_is_other_train`(out:1) |
| 预取请求/响应 | `io_prefetch_req_ready`(out:1)、`io_prefetch_req_valid`(in:1)、`bits_tag`(in:32)、`bits_set`(in:10)、`bits_vaddr`(in:44)、`bits_needT`(in:1)、`bits_source`(in:8)、`bits_pfSource`(in:5)、`bits_cdpPfDepth`(in:2)、`io_prefetch_resp_ready`(in:1)、`io_prefetch_resp_valid`(out:1) |
| 回填/错误/缺失 | `io_dataRefill_valid`(out:1)、`io_dataRefill_bits_latency`(out:16)、`io_error_valid`(out:1)、`io_error_bits_valid`(out:1)、`io_error_bits_address`(out:46)、`io_l2Miss`(out:1) |
| 出向 tx_req | `io_out_tx_req_ready`(in:1)、`io_out_tx_req_valid`(out:1)，bits 均 out：`qos`(4)、`txnID`(12)、`returnNID`(11)、`stashNIDValid`(1)、`returnTxnID`(12)、`opcode`(7)、`addr`(48)、`ns`(1)、`likelyshared`(1)、`allowRetry`(1)、`order`(2)、`pCrdType`(4)、`memAttr_allocate`(1)、`memAttr_cacheable`(1)、`memAttr_device`(1)、`memAttr_ewa`(1)、`snpAttr`(1)、`lpIDWithPadding`(8)、`snoopMe`(1)、`expCompAck`(1)、`tagOp`(2)、`traceTag`(1)、`mpam_perfMonGroup`(1)、`mpam_partID`(9)、`mpam_mpamNS`(1)、`rsvdc`(4) |
| 出向 tx_rsp | `io_out_tx_rsp_ready`(in:1)、`io_out_tx_rsp_valid`(out:1)，bits 均 out：`qos`(4)、`tgtID`(11)、`txnID`(12)、`opcode`(5)、`respErr`(2)、`resp`(3)、`fwdState`(3)、`cBusy`(3)、`dbID`(12)、`pCrdType`(4)、`tagOp`(2)、`traceTag`(1) |
| 出向 tx_dat | `io_out_tx_dat_ready`(in:1)、`io_out_tx_dat_valid`(out:1)，bits 均 out：`tgtID`(11)、`txnID`(12)、`homeNID`(11)、`opcode`(4)、`respErr`(2)、`resp`(3)、`dataSource`(4)、`dbID`(12)、`ccID`(2)、`dataID`(2)、`traceTag`(1)、`be`(32)、`data`(256)、`dataCheck`(32)、`poison`(4) |
| 入向 rx_rsp | `io_out_rx_rsp_valid`(in:1)，bits 均 in：`srcID`(11)、`txnID`(12)、`opcode`(5)、`respErr`(2)、`resp`(3)、`dbID`(12)、`pCrdType`(4)、`traceTag`(1) |
| 入向 rx_dat | `io_out_rx_dat_valid`(in:1)，bits 均 in：`txnID`(12)、`homeNID`(11)、`opcode`(4)、`respErr`(2)、`resp`(3)、`dbID`(12)、`dataID`(2)、`traceTag`(1)、`data`(256)、`dataCheck`(32)、`poison`(4) |
| 入向 rx_snp | `io_out_rx_snp_ready`(out:1)、`io_out_rx_snp_valid`(in:1)，bits 均 in：`qos`(4)、`srcID`(11)、`txnID`(12)、`fwdNID`(11)、`fwdTxnID`(12)、`opcode`(5)、`addr`(45)、`ns`(1)、`doNotGoToSD`(1)、`retToSrc`(1)、`traceTag`(1)、`mpam_perfMonGroup`(1)、`mpam_partID`(9)、`mpam_mpamNS`(1) |
| 信用 pCrd | 16 组 `io_pCrd_{0..15}_query_valid`(out:1)、`query_bits_pCrdType`(out:4)、`query_bits_srcID`(out:11)、`grant`(in:1) |
| CDP | `io_cdp_triggers_valid`(out:1)、`bits_data`(out:512)、`bits_pfDepth`(out:2)、`bits_pfSource`(out:4)、`bits_isHit`(out:1) |
| 性能 | `io_perf_{0,1,3..16}_value`(out:6 each，共 16 个，无 `io_perf_2`) |
| SRAM 宏控制 | 18 组 `sigFromSrams_bore_{,1..17}_{ram_hold,ram_bypass,ram_bp_clken,ram_aux_clk,ram_aux_ckbp,ram_mcp_hold,cgen}`(in:1 each，共 126 个输入) |
| MBIST/bore | `boreChildrenBd_bore_array`(in:7)、`all`(in:1)、`req`(in:1)、`ack`(out:1)、`writeen`(in:1)、`be`(in:8)、`addr`(in:13)、`indata`(in:148)、`readen`(in:1)、`addr_rd`(in:13)、`outdata`(out:148) |

### 3.2 行为族与责任矩阵

下表把本 DUT 的行为族（FG）与功能点（FC）对应到本层责任、观察点、上层承接和依据状态；结构化 ID 见文末 `kind: design` 块。所有要求均为从 staged RTL 推断的候选（`inferred`）或关键规则未定的待确认项（`open`），本轮没有 `confirmed` 要求。

| 行为族 | 本层责任与合法前提 | 观察点/禁止副作用 | 上层承接与未证明 | 关联要求 |
|---|---|---|---|---|
| FG-A-ACCEPT | SinkA 在 A 通道 `valid&&ready` 接受请求并形成任务；`io_in_a_valid` 时优先 A，预取请求仅在 A 空闲时接受 | A 通道握手字段映射到任务；不修改上游字段 | A 通道 opcode/param/size/地址合法编码、source 唯一性、重试/撤销由上游承接（`open`） | FC-A-HANDSHAKE、FC-PREFETCH-REQ |
| FG-C-ACCEPT | SinkC 接收 C 通道多拍事务，按拍缓存数据并在末拍形成任务 | C 通道握手与数据缓冲；corrupt→corrupt/denied 映射 | C 通道事务编码与数据一致性由客户端承接（`open`） | FC-C-HANDSHAKE、FC-C-DATA、FC-C-CORRUPT |
| FG-PIPE | MainPipe_1 查 Directory_2/DataStorage_2，判定命中/缺失并驱动 MSHR、替换、错误、提示、预取训练与 CDP | D/B/tx 输出、l2Miss、dataRefill、error、l1Hint、prefetch_train、cdp 触发；内部 MSHR/SRAM 状态不可直接观察 | 目录/数据内容一致性、MSHR 重试/取消、替换算法、ECC/poison 规则未独立确认（`open`） | FC-HIT-MISS、FC-MSHR、FC-REPLACE、FC-ERROR、FC-HINT、FC-PREFETCH-RESP、FC-CDP |
| FG-RESP | SourceB 产生 B 通道响应，GrantBuffer 产生 D 通道响应/数据并接收 E 通道完成确认 | B/D 握手与 bits；E 输入对 sink/credit 的影响 | `io_in_b_ready`/`io_in_d_ready` 背压由 L1 承接；B/D 编码与 sink 分配规则未确认（`open`） | FC-B-RESP、FC-D-RESP、FC-E-ACK |
| FG-NOC | TXREQ/TXRSP/TXDAT 向 NoC 发出请求/响应/数据；RXSNP/RXDAT/RXRSP 接收 NoC 返回 | tx 握手与 bits；rx 输入对 MSHR/回填/响应路径的后果 | NoC 路由、保序、重试、ID 分配由下游承接；rx_rsp/rx_dat 无 ready，需下游保证节奏（`open`） | FC-TX-REQ、FC-TX-RSP、FC-TX-DAT、FC-RX-RSP、FC-RX-DAT、FC-RX-SNP |
| FG-CRED | MSHRCtl 在 16 个端口查询 credit 并消费 grant | pCrd query/grant 对 tx 请求推进的影响 | credit 生成节奏与拥塞控制由 NoC/credit 管理方承接（`open`） | FC-PCRD |
| FG-STAT | MSHR/MSHRCtl/MainPipe 产生 dataRefill、l2Miss 与 16 个 6-bit perf 计数器 | dataRefill、l2Miss、perf 输出 | 计数器事件定义与采样周期由上层承接（`open`） | FC-STAT-REFILL、FC-STAT-MISS、FC-STAT-PERF |
| FG-SRAM | 透传 18×7 SRAM 宏控制；L2Slice_2 把 bore 请求打拍并按 array 分发到两条子管线 | SRAM 控制连接关系；bore ack/outdata；SRAM 内容不可直接观察 | SRAM 宏行为、时钟树、外部 MBIST 算法由 wrapper/上层承接；bore 与正常访问互斥未确认（`open`） | FC-BORE-CTRL、FC-BORE-MBIST |
| FG-RESET | 单时钟上升沿；寄存器异步高有效复位；SRAM 不复位 | 复位期间/释放后寄存器初值、SRAM 读回 | 复位脉冲长度、同步释放、在途事务取消语义由复位源/上层承接（`open`） | FC-RESET、FC-RESET-CANCEL |
| FG-LEGAL | 合法输入域与上游前提的边界定义 | 不把端口压力当正常功能反例 | CHI 编码、握手保持、ID 唯一性、credit 合法性缺少独立资料（`open`） | FC-LEGAL-DOMAIN |

### 3.3 观察点精度与未证明义务

下表按 observation-precision 方法三向核对内部语义宽度、实际导出端口与消费者需要；`留下` 项保持未证明，不因“端口只有这么多位”而关闭。

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OP-01 | MSHR 延迟计时 | `MSHR.sv:352` `reg [63:0] timer` | `io_dataRefill_bits_latency[15:0]`（`MSHR.sv:1455`）、`io_msInfo_*_bits_reqTimer[15:0]`（`MSHR.sv:1462`） | 性能/回填监控需要延迟 | 留下：仅导出低 16 位，高 48 位不可见 | 独立合同说明 latency 只需低 16 位，或提供完整位宽观察 | MSHR/性能接口 | 无法从端口判断 16 位回绕后的真实延迟 |
| OP-02 | 预取请求 tag/set 折叠 | 输入 `io_prefetch_req_bits_tag[31:0]`、`bits_set[9:0]` | `SinkA.sv:48,50` 取 `tag[31:2]` 入 30-bit task tag，`tag[1:0]` 拼入 set；`MainPipe_1.sv:4416` 输出 `prefetch_train_bits_tag = {2'h0, tag}` | 预取训练/响应消费 tag | 留下：低 2 位被折叠进 set 并在 train 输出补零 | 预取接口合同确认 tag/set 拼接与 train 输出语义 | 预取接口/训练器 | 无法确认原始 tag[1:0] 是否被消费者需要 |
| OP-03 | RXRSP txnID 高位 | 输入 `io_out_rx_rsp_bits_txnID[11:0]` | `RXRSP.sv:24` `io_in_mshrId = txnID[7:0]` | MSHR 响应匹配 | 留下：匹配只用低 8 位，高 4 位被丢弃 | CHI/微架构合同确认 txnID 编码与 MSHR 匹配位段 | 一致性协议/MSHR | 仅高 4 位不同的响应会被当作同一 MSHR |
| OP-04 | RXDAT 数据 256→512 | 输入 `io_out_rx_dat_bits_data[255:0]` | `RXDAT.sv:79` `io_refillBufWrite_bits_data_data = {2{data}}` | 数据回填缓冲 | 留下：同一 256-bit 拍复制成 512-bit，是否为设计意图未确认 | 回填接口合同确认 beat 拼接与字节序 | 数据通路/回填 | 可能把重复数据当作两个半行 |
| OP-05 | RXDAT dataID 编码 | 输入 `io_out_rx_dat_bits_dataID[1:0]` | `RXDAT.sv:31-33,77-80`：dataID==0 为 first、==2 为 last，`io_in_valid=(first|last)&valid`；dataID==1 仅写 refillBuf，dataID==3 被忽略 | 数据拍排序与完成判定 | 留下：0/1/2 与 3 的语义未独立确认 | CHI 数据拍编码合同 | 一致性数据通道 | 无法判定 dataID==3 是否合法或被静默丢弃 |
| OP-06 | rx_rsp/rx_dat 无 ready | 输入 valid 无对应 ready | `Slice_2.sv:187-207` 仅有 valid 输入；对比 rx_snp 有 ready（208） | 下游/NoC 保证节奏 | 环境前提：本层不可反压 rx_rsp/rx_dat；非缺陷但需合法前提 | NoC 协议确认无背压语义 | NoC 接口 | 若下游无法保证节奏则本层会丢事件 |
| OP-07 | l1Hint source 编码 | 内部 `_hintQueue_io_deq_bits_source[7:0]` | `CustomL1Hint.sv:234` `io_l1Hint_bits_sourceId = source - 8'h40` | L1 提示消费者 | 留下：减 0x40 的合法域与回绕行为未证明 | 提示接口合同确认 source 编码 | L1 提示接口 | source<0x40 时输出会回绕 |
| OP-08 | B 通道 data 内容 | 内部 alias[1:0] | `SourceB.sv:489` `io_sourceB_bits_data = {253'h0, alias[1:0], 1'h0}` | L1 B 通道消费者 | 留下：256-bit data 仅承载 alias 与常量 | B 通道协议合同确认 data 字段语义 | B 通道接口 | 无法确认其余位是否需要透传 |
| OP-09 | error/perf 无复位位 | 寄存器无复位 | `Slice_2.sv:2143-2188`：`io_error_valid_REG` 异步复位为 0，`io_error_bits_REG_*` 与 perf 两级寄存器在 `always @(posedge clock)` 中无复位 | 错误/性能消费者 | 留下：复位后未初始化位可能为 X/随机 | 复位/验证环境合同确认复位后首次采样时机 | 复位/验证环境 | 复位后首拍 bits 不可信 |
| OP-10 | MSHR/内部状态不可观察 | MSHR 表、替换器、请求缓冲、MainPipe 流水、SRAM 内容 | 顶层仅有外部后果端口 | 验证需要内部行为证据 | 未验证：无直接端口 | 设计确认可观察性方案或提供内部断言/探针 | 设计/验证 | 内部缺陷只能靠外部区分输入与波形归因 |

### 3.4 单位、身份、顺序、背压与取消边界

- **单位/地址域**（`inferred`，`inputs/rtl/SinkA.sv:45-51`、`inputs/rtl/Slice_2.sv`）：`set = address[17:8]`（10 bit）、`tag = address[47:18]`（30 bit）、`off = address[5:0]`（6 bit）；cache line 64 B（数据通路 512 bit），单拍数据 32 B（256 bit）。预取请求使用 `tag[31:2]` 与 `{tag[1:0], set[9:2]}` 折叠，见 OP-02。
- **身份**（`inferred`）：A/C 通道 `source[7:0]`；NoC `txnID[11:0]`，MSHR 匹配使用其低 8 位（OP-03）；`sink[7:0]`；`pCrd` 的 `srcID[10:0]`；`tgtID/returnNID/homeNID[10:0]`。端到端唯一性由上层/下游承接，不在本层证明。
- **参数**（`inferred`，见第 2 节）：1024 sets × 8 ways × 64 B；16 个 MSHR；队列深度 16/2/1/10；18 个 SRAM bank（Directory 10 + DataStorage 8）。
- **复位**（`open` 取消语义）：顶层与子模块寄存器异步高有效复位到登记初值；SRAM 阵列无复位、内容保持（`inputs/rtl/array_512x148.sv:73-80`）；`RANDOMIZE_REG_INIT` 在仿真中的随机初值需核实。在途事务在复位时是否取消、重放或丢弃尚无独立依据（FC-RESET-CANCEL）。
- **背压/握手**（`inferred`）：A/B/C/D、l1Hint、prefetch_req、prefetch_resp、tx_req/tx_rsp/tx_dat、rx_snp 均有 `valid/ready`；`io_prefetch_train_valid`、`io_cdp_triggers_valid`、`io_dataRefill_valid`、`io_error_valid`、`io_l2Miss`、`io_pCrd_*_query_valid`、`io_perf_*` 无 ready（单向指示）；`io_out_rx_rsp_valid`、`io_out_rx_dat_valid` 无 ready（OP-06）。
- **同拍顺序**（`inferred`）：`SinkA` 中 A 通道优先于预取请求（`io_prefetch_req_ready = io_task_ready & ~io_in_a_valid`）；C 通道多拍按拍缓存、末拍提交；其余仲裁优先级（RequestArb/TX 仲裁）尚未独立确认。
- **flush/redirect**：本 DUT 无 flush/redirect 端口，该概念不适用于本层；复位取消语义单列为 FC-RESET-CANCEL（`open`）。
- **异常优先级**（`open`）：错误（tagErr/dataErr/ECC/poison/corrupt/denied）与正常响应的优先级、以及多错误同时发生时的上报规则未从独立资料确认。
- **可取消边界与时间保证**（`open`）：MSHR 重试、退避（`backoffTimer==5'h14`，`inputs/rtl/MSHR.sv:542`）、取消与释放边界未确认；本层无固定延迟保证，流水级 s1..s5 与 64-bit timer 仅作实现线索（OP-01）。

## 4. 主要风险

1. **无独立规格依据**：`document_mode=derive` 且 `documents` 为空，opcode/param 编码、合法输入域、响应错误码、排序/重放、取消/撤销点、复位语义、ECC/poison、prefetch/CDP、credit 与 MBIST 规则均只能从 RTL 推断；关键 expected 无法独立确定时必须保持 `inferred`/`open`，不得伪造 `confirmed`。
2. **规模与状态空间大**：87 个源文件、约 70053 行；`MSHRCtl.sv` 约 731 KB、`MainPipe_1.sv` 约 238 KB、`RequestBuffer.sv` 约 185 KB、`SinkC.sv` 约 143 KB、`Directory_2.sv` 约 146 KB；16 MSHR × 8 ways × 1024 sets 的大状态空间；顶层端口达数百个位域，握手组合多，覆盖 line 99%/branch 99%/toggle 90% 的目标很高。
3. **合法激励域依赖外部合同**：CHI 类事务编码、信用授予（`io_pCrd_*_grant`）、tx/rx 通道响应配对、prefetch/CDP 配置、复位与 SRAM 门控控制信号都依赖上游/下游合法行为；语义确认前必须区分“生产可达”与“端口压力”，不能把非法探针当作正常功能反例。
4. **观察盲区**：MSHR 分配/合并/重放、目录命中/替换、请求缓冲状态、MainPipe 内部流水与 SRAM 内容没有完整顶层观察口，仅凭端口输出难以区分内部缺陷；需要设计可区分输入组合，并在后续阶段明确哪些行为缺少观察证据（保持未证明）。
5. **存储器模型与复位**：SRAM 模型（`array_512x*`、`array_4096x137`、`SRAMTemplate_340/372` 等）含字节/路掩码、数据校验字段与初始化语义；复位不清除 SRAM；`RANDOMIZE_REG_INIT` 在仿真中的随机初值行为需核实，避免把未知初值当作 DUT 错误或正确。
6. **MBIST/bore 与正常访问共享 SRAM**：`L2Slice_2` 的 bore 请求与正常 cache 访问落向同一批 SRAM bank；pipeline 延迟与 ack 条件（`reqReg & (ack0 | ack1)`）需动态核对，避免把 bore 测试激励误用于功能路径或反之。
7. **覆盖口径硬性**：`COVERAGE-POLICY.json` 要求原生 line 99、branch 99、toggle 90，功能覆盖默认每正权重 group/point/cross 100%；大规模 RTL 很难在有限时间内完全命中，缺口必须逐项给出精确 selector 与独立依据（`gap` 不得当作通过，`justified`/`optional` 需独立依据），不得通过删 bin、降低 goal、缩小交叉或扩大排除获取绿色结果。

## 5. 覆盖目标

- **原生覆盖**（`COVERAGE-POLICY.json`、`ucagent-ut.yaml`）：line ≥ 99%、branch ≥ 99%、toggle ≥ 90%，由 Verilator 原生覆盖（`ut_line_coverage: true`）在当前真实全量运行上采集；缺口用 `CoverageInfo` 审阅并逐项处置，本轮不得放宽阈值或删除计数。
- **功能覆盖**：Toffee 默认目标，每个正权重 cover group、cover point 和 cross 均达到 100%（`default_goal: 100`），除非验证合同明确声明另一目标并经用户确认；覆盖计数只回答哪些情况出现过，正确性需由断言、独立 oracle 的比较和波形共同证明。
- **必测场景与缺口复核**：保持 `required_scenarios_and_gap_review: unchanged`，所有 active 场景须有真实运行与逐例结论，缺口逐项复核。

## 6. 退出条件与两种交付

必须区分两种交付，不能混同：

**A. 硬件通过交付（hardware-pass delivery）**：只有同时满足以下条件才能声称硬件通过——

1. 适用需求均有独立依据（`confirmed` 或经用户明确接受的来源）与对应 active 场景/检查点；`inferred`/`open` 要求不静默计入通过。
2. 所有 `planned` 矩阵单元在真实构建的 `Slice_2`（本次 seed=1、登记配方）上由真实用例执行，`ut_check` 对独立 oracle 结果比较，逐例记录 PASS/FAIL；环境/模型/自检整体 PASS；不存在未偿还事务义务；设施错误已修复；真实 RTL FAIL 保留并归因（归因不等于通过）。
3. 功能覆盖达到每正权重 cover group/point/cross 100%（或经用户确认的合同目标）；native line/branch/toggle 达标且零点均完成审阅处置、必验缺口为 0。
4. 规格、报告与证据一致：`UTProject(action="summary")` 生成的交付摘要与 `docs/Report.md` 如实反映通过/失败；所有适用阶段通过原始 Check 门禁，不跳过阶段、不绕过检查或降低标准。

**B. 报告交付（report-disclosure delivery）**：在缺失关键外部规格、行为不可观察、工具/环境受限或存在真实 FAIL/INCOMPLETE 时，允许交付如实披露未完成范围的报告，但必须——

1. 明确列出已测用例、通过/失败数量、未测/未证明范围、未确认要求与覆盖缺口（含精确 selector）。
2. 保留真实 FAIL、OPEN、INCOMPLETE；不得把“已登记残余”或“工作流结束”写成硬件通过。
3. 每项残余写明原因、影响、证据位置、承接方/负责人、下一动作与关闭条件；阻塞项需显式标记。
4. 不删除或降低覆盖阈值、不隐瞒失败、不伪造确认依据；若用户要求的是硬件通过，则报告交付不等于任务完成，需补齐证据或由用户调整授权范围。
5. 本阶段只完成输入盘点与范围约定，不实现全量用例、不声称已验证；后续若发现构建输入缺失或关键口径冲突，按阶段规则如实报告并请操作者处理。

## 7. 工程入口与证据位置

- 输入清单：`ut_project/results/input_inventory.json`（由 inspect/scaffold 生成并核对）。
- 本设计规格：`ut_project/docs/spec/design/slice2.md`。
- 验证规格：`ut_project/docs/spec/verification/slice2.md`（后续独立阶段填充）。
- 运行结果、回执与覆盖产物：`ut_project/results/`。
- 交付报告与摘要：`ut_project/docs/Report.md` 与 `ut_project/docs/delivery-summary.json`（由 `UTProject(action="summary")` 在运行后生成）。
- 问题记录：`ut_project/docs/bugs/open/` 或 `closed/`。
- 套件参考（非独立规格证据）：`docs/spec/design/slice2.md`、`docs/spec/verification/slice2.md`、`testbenches/slice2/README.md`。

## 8. 来源追溯、缺口与规格复核

本次 `documents={}`，没有可逐行审阅的独立文本资料；按 `guide_doc/ut_stages.md`，不补造逐行文本映射（`functional_line_mapping_gap_analysis` 不适用），改为以 staged RTL 关键行段核对 FG/FC/CK 的一致性和缺口。以下核对仅证明规格内部与候选来源的一致性，不代表硬件已验证。

### 8.1 RTL 来源行段对照

| RTL 来源（文件与行段） | 对应 FG | 对应 FC | 对应 CK |
|---|---|---|---|
| `inputs/rtl/SinkA.sv:42-68` | FG-A-ACCEPT | FC-A-HANDSHAKE、FC-PREFETCH-REQ | CK-A-HANDSHAKE、CK-PREFETCH-REQ |
| `inputs/rtl/SinkC.sv:248-259,582,589-596,906-927,1849,3108-3125` | FG-C-ACCEPT | FC-C-HANDSHAKE、FC-C-DATA、FC-C-CORRUPT | CK-C-HANDSHAKE、CK-C-DATA、CK-C-CORRUPT |
| `inputs/rtl/MainPipe_1.sv:1094-1109,1368-1378,2144-2149,4414-4445` | FG-PIPE | FC-HIT-MISS、FC-REPLACE、FC-ERROR、FC-HINT、FC-PREFETCH-RESP、FC-CDP | CK-HIT-MISS、CK-REPLACE、CK-ERROR、CK-HINT、CK-PREFETCH-RESP、CK-CDP |
| `inputs/rtl/RequestBuffer.sv:613-761,3263-3380` | FG-PIPE | FC-MSHR（mergeA 条件） | CK-MSHR |
| `inputs/rtl/MSHR.sv:711,829-834,1150-1155,1453-1455` | FG-PIPE、FG-STAT | FC-MSHR、FC-STAT-REFILL | CK-MSHR、CK-STAT-REFILL |
| `inputs/rtl/MSHRCtl.sv:14115-14166,3708-3712,11014-11019` | FG-CRED、FG-STAT | FC-PCRD、FC-STAT-MISS、FC-STAT-PERF | CK-PCRD、CK-STAT-MISS、CK-STAT-PERF |
| `inputs/rtl/SourceB.sv:487-490` | FG-RESP | FC-B-RESP | CK-B-RESP |
| `inputs/rtl/CustomL1Hint.sv:100-134,233-237` | FG-PIPE | FC-HINT、FC-PREFETCH-RESP | CK-HINT、CK-PREFETCH-RESP |
| `inputs/rtl/TXREQ.sv`、`inputs/rtl/TXRSP.sv`、`inputs/rtl/TXDAT.sv` | FG-NOC | FC-TX-REQ、FC-TX-RSP、FC-TX-DAT | CK-TX-REQ、CK-TX-RSP、CK-TX-DAT |
| `inputs/rtl/RXRSP.sv:23-31`、`inputs/rtl/RXDAT.sv:31-80`、`inputs/rtl/RXSNP.sv` | FG-NOC | FC-RX-RSP、FC-RX-DAT、FC-RX-SNP | CK-RX-RSP、CK-RX-DAT、CK-RX-SNP |
| `inputs/rtl/Slice_2.sv:2504-2718`（GrantBuffer 与 E 通道接线） | FG-RESP | FC-D-RESP、FC-E-ACK | CK-D-RESP、CK-E-ACK |
| `inputs/rtl/Slice_2.sv:2143-2188,10630-10633`（error/perf 寄存器与输出） | FG-PIPE、FG-STAT、FG-RESET | FC-ERROR、FC-STAT-PERF、FC-RESET | CK-ERROR、CK-STAT-PERF、CK-RESET |
| `inputs/rtl/Slice_2.sv:2800-3167,3736-3765`（tx/rx 实例与顶层接线） | FG-NOC | FC-TX-REQ、FC-TX-RSP、FC-TX-DAT、FC-RX-RSP、FC-RX-DAT | CK-TX-REQ、CK-TX-RSP、CK-TX-DAT、CK-RX-RSP、CK-RX-DAT |
| `inputs/rtl/L2Slice_2.sv:84-110,196-210` | FG-SRAM | FC-BORE-CTRL、FC-BORE-MBIST | CK-BORE-CTRL、CK-BORE-MBIST |
| `inputs/rtl/Slice_2.sv:10593`（L2Slice_2 实例） | FG-SRAM | FC-BORE-MBIST | CK-BORE-MBIST |

### 8.2 本轮规格复核修正

- FC-C-DATA / CK-C-DATA：原表述“4 个 256-bit dataBuf 槽”与 `SinkC.sv:252-259` 不符，实际为 4 个缓冲条目（bufIdx 0..3），每项含 `dataBuf_i_0` 与 `dataBuf_i_1` 两个 256-bit 拍槽（合成 512-bit 行）并各自带 `beatValids_i_*`；已修正，并补充 opcode==3'h5 时首拍写 `probeAckDataBuf`、末拍 `io_releaseBufWrite_bits_data_data = {io_c_bits_data, probeAckDataBuf}`（`SinkC.sv:1849,3118-3119`）。
- FC-C-HANDSHAKE：明确 `io_c_ready = ~opcode[1] | r_counter | (bufValids != 4'hF)`（`SinkC.sv:582`），并明确 `r_beats1 = opcode[0] & ~(_r_beats1_decode_T[5])`、`r_counter` 为 1-bit 故最多 2 拍（`SinkC.sv:248-251`）。
- FC-RESET：原文“顶层与子模块寄存器使用异步复位到初值”与同句“error bits/perf 两级寄存器无复位”存在表述矛盾；已改为“多数寄存器异步复位；`io_error_bits_*` 与 perf 两级寄存器为无复位 always @(posedge clock)”（`Slice_2.sv:2143-2188`）。
- FC-MSHR：补充 mergeA 的 RTL 观测条件（set/tag 相同、opcode 为 4'h6/4'h7、既有 MSHR `isPrefetch=1`、`~dirHit`、`~(w_grantlast&w_grant)`、`~mergeA`、非（新 param==3'h1 且原 param==3'h0））与 `backoffTimer` 上限 5'h14（`RequestBuffer.sv:613-761`、`MSHR.sv:1152`）。

### 8.3 一致性复核与未确认项

- 分组-要求：10 个 FG 恰好覆盖 30 个 FC，每个 FC 唯一归属，无“其他”兜底组（已核对 `behavior_groups[].requirements` 与 `requirements[].id` 集合）。
- 要求-检查点：30 个 FC 与 30 个 CK 一一对应，CK 均含 stimulus/observation/comparison；A/C/B/D/E、hit/miss、MSHR/merge/retry、replace、error、hint、prefetch train/resp、CDP、tx rx、pCrd、dataRefill/l2Miss/perf、SRAM/MBIST、reset/cancel、legal 域均有对应写法。
- 未确认项：`documents={}` 下无 confirmed 依据，30 个 FC 全为 inferred/open；OP-01..OP-10 观察精度缺口继续保留；CHI/微架构合同（合法输入域、响应编码、替换/取消/bore 互斥、校验算法）缺失，需用户提供独立资料或确认候选后才能关闭。
- 逐行文本映射：因无独立文本资料不适用，未生成 `docs/spec/verification/slice2.md` 行映射；本条复核结论不等于硬件通过。

### 8.4 独立参考模型与检查器契约

- 实现位置：`ut_project/model.py`，模型版本 `slice2-contract-model/1.0`；只依赖本文档、验证规格、固定配置和输入历史，不导入生成 DUT、driver、monitor 或 actual 采样值。
- 适用配置：固定 `Slice_2`，1024 sets × 8 ways × 64 B line、32 B data beat、16 MSHR、4 个 C 缓冲条目（每项 2×256-bit 拍槽）、10 个 Directory SRAM bank（`0x35..0x3E`）与 8 个 DataStorage SRAM bank（`0x3F..0x46`）。
- 身份与粒度：48-bit 字节地址拆成 `tag[47:18]`、`set[9:0]=address[17:8]`、`off[5:0]=address[5:0]`，并把未进入任务的 `address[7:6]` 单独保留；A/C/D 请求身份是 `source[7:0]`，NoC `txnID[11:0]` 保留全宽而候选 MSHR 匹配仅使用低 8 位；C/D 数据粒度为 256-bit 拍，完整 line 为 512 bit；hint 源以 8-bit 编码表示。
- 可计算候选规则：A/prefetch 任务字段映射、C 单/双拍候选公式与 `{beat1,beat0}` 拼接、C corrupt/denied 候选映射、hint `source-0x40` 与 `isDcache` 边界、RXRSP 低 8 位匹配/opcode 零扩展、RXDAT dataID/beatMask/复制与逐字节反相奇偶、bore 范围内路由与 `reqReg&(ack0|ack1)`、A 接受历史的逐 source D 完成守恒。以上均标 `inferred`，不是 confirmed 协议。
- 未证明范围：CHI opcode/param/size/响应编码、`source<0x40`、C 未知 opcode 的错误映射、RXDAT dataID=3 与 256→512 复制意图、RXRSP 高 4 位语义、bore `all` 广播/范围外选择/与正常访问互斥、固定延迟与复位取消均保持 `OPEN`。范围外 bore 即使观察到 `ack`，模型检查结果仍为 `OPEN`，不转成 PASS。
- 已知答案与错误规则对照：`ut_project/tests/test_slice2_model.py` 使用固定手算样本核对地址切片、预取折叠、C 拍公式/拼接、hint 边界、RXRSP/RXDAT 校验、bore 真值表与 source 守恒；同时用“仅按 size 判 C 拍数”“普通奇偶而非反相奇偶”“把 0x34..0x47 当连续合法 bank”“忽略 source 高位的 dcache 规则”等错误算法作反例，要求与独立模型给出不同结果。
- 边界：模型自检只证明预期计算与负对照可区分，不证明 RTL 实现正确；后续真实 DUT 用例仍须由 `ut_check`、Scoreboard 和逐例证据验收。

```yaml
kind: design
dut: slice2
behavior_groups:
- id: FG-A-ACCEPT
  behavior: SinkA 在 A 通道 valid&&ready 时接受请求并形成任务；A 有效时优先 A，预取请求仅在 A 空闲时接受
  source: inputs/rtl/SinkA.sv
  responsibility: 本层 Slice_2/SinkA；A 通道合法编码、source 唯一性与请求重试/撤销由上游客户端承接
  requirements:
  - FC-A-HANDSHAKE
  - FC-PREFETCH-REQ
- id: FG-C-ACCEPT
  behavior: SinkC 接收 C 通道多拍事务，按拍缓存 256-bit 数据并在末拍形成内部任务
  source: inputs/rtl/SinkC.sv
  responsibility: 本层 Slice_2/SinkC；C 通道事务编码与数据一致性由客户端承接
  requirements:
  - FC-C-HANDSHAKE
  - FC-C-DATA
  - FC-C-CORRUPT
- id: FG-PIPE
  behavior: MainPipe_1 查 Directory_2/DataStorage_2，判定命中/缺失并驱动 MSHR、替换、错误、提示、预取训练与 CDP
  source: inputs/rtl/MainPipe_1.sv
  responsibility: 本层 Slice_2 及子模块；目录/数据一致性、MSHR 重试/取消与替换算法由本层维护，NoC 侧响应由下游承接
  requirements:
  - FC-HIT-MISS
  - FC-MSHR
  - FC-REPLACE
  - FC-ERROR
  - FC-HINT
  - FC-PREFETCH-RESP
  - FC-CDP
- id: FG-RESP
  behavior: SourceB 产生 B 通道响应，GrantBuffer 产生 D 通道响应/数据并接收 E 通道完成确认
  source: inputs/rtl/SourceB.sv
  responsibility: 本层 Slice_2/SourceB/GrantBuffer；io_in_b_ready/io_in_d_ready 背压与 E 通道完成由 L1 承接
  requirements:
  - FC-B-RESP
  - FC-D-RESP
  - FC-E-ACK
- id: FG-NOC
  behavior: TXREQ/TXRSP/TXDAT 向 NoC 发出请求/响应/数据；RXSNP/RXDAT/RXRSP 接收 NoC 返回的 snoop/数据/响应
  source: inputs/rtl/TXREQ.sv
  responsibility: 本层 Slice_2 及 TX*/RX*；NoC 路由、保序、重试、ID 分配由下游承接
  requirements:
  - FC-TX-REQ
  - FC-TX-RSP
  - FC-TX-DAT
  - FC-RX-RSP
  - FC-RX-DAT
  - FC-RX-SNP
- id: FG-CRED
  behavior: MSHRCtl 在 16 个端口查询 credit 并消费 grant
  source: inputs/rtl/MSHRCtl.sv
  responsibility: 本层 MSHRCtl 发出查询并消费 grant；credit 生成节奏与拥塞控制由 NoC/credit 管理方承接
  requirements:
  - FC-PCRD
- id: FG-STAT
  behavior: MSHR/MSHRCtl/MainPipe 产生 dataRefill、l2Miss 与 16 个 6-bit perf 计数器
  source: inputs/rtl/MSHR.sv
  responsibility: 本层产生指示；消费与聚合由上层性能/监控承接
  requirements:
  - FC-STAT-REFILL
  - FC-STAT-MISS
  - FC-STAT-PERF
- id: FG-SRAM
  behavior: 透传 18×7 SRAM 宏控制；L2Slice_2 把 bore 请求打拍并按 array 分发到 Directory/DataStorage 两条子管线
  source: inputs/rtl/L2Slice_2.sv
  responsibility: 本层透传控制与 bore 分发；SRAM 宏行为、时钟树与外部 MBIST 算法由 wrapper/上层承接
  requirements:
  - FC-BORE-CTRL
  - FC-BORE-MBIST
- id: FG-RESET
  behavior: 单时钟上升沿；寄存器异步高有效复位到登记初值；SRAM 阵列不复位
  source: inputs/rtl/Slice_2.sv
  responsibility: 本层寄存器复位行为；复位脉冲长度、同步释放与在途事务取消语义由上层/复位源承接
  requirements:
  - FC-RESET
  - FC-RESET-CANCEL
- id: FG-LEGAL
  behavior: 合法输入域与上游前提的边界定义
  source: pending-owner-confirmation
  responsibility: 本层仅声明前提边界；CHI 编码、握手保持、ID 唯一性、credit 与 MBIST 合法性需独立资料确认
  requirements:
  - FC-LEGAL-DOMAIN
requirements:
- id: FC-A-HANDSHAKE
  statement: A 通道请求在 io_in_a_valid && io_in_a_ready 的时钟沿被接受；io_in_a_ready 等于内部任务接收 ready；任务字段映射为 set=address[17:8]、tag=address[47:18]、off=address[5:0]、alias=user_alias、vaddr=user_vaddr、opcode/param/size/sourceId
    直传、corrupt=valid&corrupt、needHint=valid&needHint、reqSource=user_reqSource、cdpPfDepth=0、fromL2pft=0
  precondition: 复位已释放；A 通道字段满足上游合法域(具体 opcode/param/size/地址编码待 FC-LEGAL-DOMAIN 确认)
  observation: io_in_a_ready、io_in_a_valid 及握手沿输入字段；后续 io_in_d_valid、io_in_b_valid、io_out_tx_* 上的可观察后果
  timing: 在 posedge clock 采样握手；接受后的响应/转发时序由 MSHR/MainPipe 决定，精确延迟未确认
  source: inputs/rtl/Slice_2.sv
  basis: inferred
  next_action: 获取 CHI/微架构接口合同确认 A 通道合法编码、握手保持与接受后时序；当前仅作候选 oracle
- id: FC-PREFETCH-REQ
  statement: io_prefetch_req_ready = io_task_ready & ~io_in_a_valid，即 A 通道有效时优先 A；预取请求被接受后映射为 opcode=4'h5、size=3'h6、off=0、alias=0、tag=prefetch_tag[31:2]、set={prefetch_tag[1:0],
    prefetch_set[9:2]}、fromL2pft=(pfSource==8|9)、reqSource=pfSource、cdpPfDepth=prefetch_cdpPfDepth、corrupt=0
  precondition: 复位已释放；io_in_a_valid=0；预取请求字段满足上游合法域
  observation: io_prefetch_req_ready/valid 握手；内部任务在 io_prefetch_train_valid、io_prefetch_resp_valid 及后续响应上的可观察后果
  timing: 在 posedge clock 采样；与 A 通道的互斥由组合逻辑保证
  source: inputs/rtl/SinkA.sv
  basis: inferred
  next_action: 确认预取 tag[1:0]/set 拼接语义与合法 pfSource 取值；确认 A 与预取互斥符合上游协议
- id: FC-C-HANDSHAKE
  statement: SinkC 在 io_in_c_valid && io_in_c_ready 时逐拍接收 C 通道事务；io_c_ready = ~io_in_c_bits_opcode[1] | r_counter | (bufValids != 4'hF)，单拍或缓冲未满时允许接收；多拍仅在 opcode[1]=1 时发生，r_beats1 = io_in_c_bits_opcode[0] & ~(_r_beats1_decode_T[5])（size<=5 时为 0，size>=6 时等于 opcode[0]），r_counter 为 1-bit 故最多 2 拍，末拍形成任务，任务含
    set=address[17:8]、tag=address[47:18]、opcode/param/size/source、bufIdx 与 snp 相关字段
  precondition: 复位已释放；C 通道编码与多拍顺序合法(待 FC-LEGAL-DOMAIN 确认)
  observation: 在 io_in_c_valid && io_in_c_ready 的时钟沿保存输入；追踪末拍任务在 io_in_d_valid、io_out_tx_rsp、io_out_tx_dat 上的可观察后果
  timing: 多拍数据在多个 posedge clock 累积；r_counter 为 1-bit，最多 2 拍形成任务
  source: inputs/rtl/SinkC.sv
  basis: inferred
  next_action: 获取 CHI 接口合同确认 C 通道多拍拍数公式与合法 opcode 编码
- id: FC-C-DATA
  statement: SinkC 将 C 通道 256-bit 数据按拍写入 4 个缓冲条目（bufIdx 0..3，每个含 dataBuf_i_0 与 dataBuf_i_1 两个 256-bit 拍槽，合成 512-bit 行）并置对应 beatValids；当 opcode==3'h5 时首拍暂存 probeAckDataBuf，末拍输出 io_releaseBufWrite_valid 且 data={io_c_bits_data, probeAckDataBuf}；数据供后续响应/回填/释放路径使用
  precondition: C 通道合法多拍数据；未发生复位
  observation: io_in_c_bits_data 输入，io_bufResp_data_0/1、io_refillBufWrite_bits_data_data、io_releaseBufWrite_bits_data_data 及后续 io_in_d_bits_data、io_out_tx_dat_bits_data 的可观察结果
  timing: 每拍数据在握手沿写入；opcode==3'h5 时首拍写 probeAckDataBuf、末拍写 release buffer；任务提交后经 MainPipe/MSHR 处理
  source: inputs/rtl/SinkC.sv
  basis: inferred
  next_action: 确认 4 条目×2 拍槽 dataBuf 与 release buffer 的地址/身份映射及数据字节序
- id: FC-C-CORRUPT
  statement: C 通道 corrupt 在 opcode==3'h5 或 opcode==3'h7 时映射为 task_corrupt；在 opcode==3'h4 或 3'h6 时映射为 task_denied
  precondition: C 通道事务携带 corrupt=1 且 opcode 属于上述集合
  observation: 后续 io_in_d_bits_corrupt、io_in_d_bits_denied、io_out_tx_dat_bits_poison 等可观察字段
  timing: 随任务在响应路径上输出
  source: inputs/rtl/SinkC.sv
  basis: inferred
  next_action: 确认 corrupt/denied 的 opcode 映射及错误传播目标通道
- id: FC-HIT-MISS
  statement: Directory_2 按 set/tag 查表返回 hit 与 meta/tag 字段；DataStorage_2 按 way/set 读取 512-bit 数据；MainPipe 根据命中/缺失决定直接响应或发起
    MSHR 缺失处理
  precondition: 复位已释放；SRAM 已按合法历史初始化(复位不清 SRAM)
  observation: io_in_d_valid/bits_*、io_in_b_valid/bits_*、io_out_tx_req_valid/bits_* 及 io_l2Miss 等输出
  timing: 多级流水 s1..s5 后产生响应；精确周期未确认
  source: inputs/rtl/MainPipe_1.sv
  basis: inferred
  next_action: 获取微架构资料确认目录命中判定、meta 状态编码与命中/缺失响应类型
- id: FC-MSHR
  statement: MSHRCtl 维护 16 个 MSHR(mshrs_0..15)，为缺失请求分配空闲 MSHR；RequestBuffer 对 set/tag 相同、opcode 为 4'h6/4'h7 且匹配既有 MSHR（isPrefetch=1、~dirHit、~(w_grantlast&w_grant)、~mergeA、非(新 param==3'h1 且原 param==3'h0)）的请求置 mergeA；MSHR 状态机跟踪授权、重试(retryTimes/backoffTimer，backoffTimer 上限 5'h14)、回填、释放与取消
  precondition: 复位已释放；A/C/NoC 通道输入合法
  observation: io_l2Miss、io_dataRefill_valid/bits_latency、io_out_tx_req_valid 等；MSHR 内部状态仅在失败归因时以波形观察
  timing: MSHR 分配/合并/重试为多周期状态机；重试含 retryTimes(2-bit) 与 backoffTimer(5-bit，上限 5'h14)
  source: inputs/rtl/MSHRCtl.sv
  basis: inferred
  next_action: 确认 MSHR 分配策略、merge 条件、重试上限/退避与取消边界
- id: FC-REPLACE
  statement: Directory_2 维护 replacer(16-bit/set) 与 origin(8-bit/set)，在缺失/冲突时选择替换 way 并返回 replResp 供 MainPipe/MSHR 生成写回/清理动作
  precondition: 目录状态合法；缺失或需要替换时触发
  observation: io_out_tx_req_valid(写回请求)、io_in_d_valid 等可观察后果；replResp 内部信号仅作归因
  timing: 替换选择与回写为多周期；具体时序未确认
  source: inputs/rtl/Directory_2.sv
  basis: inferred
  next_action: 确认替换算法、origin 语义与回写/清理条件
- id: FC-ERROR
  statement: MainPipe 在 s5 级输出 io_error_valid=task_s5_valid、io_error_bits_valid=l2TagError_s5|io_toDS_error_s5、io_error_bits_address={tag[29:0],
    set[9:0], off[5:0]}；顶层再经一级寄存器输出(valid 异步复位清零，bits 无复位)
  precondition: 任务到达 s5；目录/数据存储报告 tagErr/dataErr 或错误
  observation: io_error_valid、io_error_bits_valid、io_error_bits_address 输出
  timing: MainPipe s5 组合输出后经顶层 io_error_valid_REG 一拍寄存；bits 经 io_error_bits_REG_* 一拍寄存
  source: inputs/rtl/MainPipe_1.sv
  basis: inferred
  next_action: 确认错误触发条件(tagErr/dataErr/ECC/poison)与错误上报协议；确认 valid 复位后 bits 未复位的可观察影响
- id: FC-HINT
  statement: MainPipe/CustomL1Hint 在命中/授权数据/访问确认等事件时产生 io_l1Hint_valid 及 sourceId/isKeyword/hasData/isDcache；io_l1Hint_bits_sourceId=hintQueue_source-8'h40
  precondition: 存在满足提示条件的任务(如 GrantData/AccessAckData 或 SinkC 提示)
  observation: io_l1Hint_valid/ready 握手及 bits 字段
  timing: 经 hint 队列(Queue16_HintQueueEntry/Queue2_*)与仲裁后输出；受 io_l1Hint_ready 背压
  source: inputs/rtl/CustomL1Hint.sv
  basis: inferred
  next_action: 确认提示触发条件、source 编码(减 0x40)与 isDcache 判定
- id: FC-PREFETCH-RESP
  statement: MainPipe 在 s3 级生成 io_prefetch_train_valid=is_other_train|is_cdp_train 及 tag/set/needT/source/vaddr/hit/prefetched/pfsource/reqsource/evict_tag/evict_set/cdp_*
    字段；io_prefetch_resp_valid 由预取路径输出
  precondition: 存在 needHint/mergeA 等满足训练条件的任务
  observation: io_prefetch_train_valid/bits_*、io_prefetch_resp_valid/ready
  timing: s3 级组合生成；prefetch_train 无 ready，仅 valid；prefetch_resp 受 ready 背压
  source: inputs/rtl/MainPipe_1.sv
  basis: inferred
  next_action: 确认训练事件条件、tag 高位补零({2'h0,tag})是否丢失信息及 prefetch_resp 语义
- id: FC-CDP
  statement: MainPipe 在 s5 级产生 io_cdp_triggers_valid=is_hit_trigger_s5|is_refill_trigger_s5，输出 512-bit data、pfDepth、pfSource、isHit
  precondition: 发生命中或回填触发事件
  observation: io_cdp_triggers_valid/bits_*
  timing: s5 级组合输出；无 ready
  source: inputs/rtl/MainPipe_1.sv
  basis: inferred
  next_action: 确认 CDP 触发条件与数据选择(命中数据 vs 回填数据)
- id: FC-B-RESP
  statement: SourceB 在 io_in_b_ready 允许时输出 B 通道 valid/opcode/param/address/data；address={2'h0, tag[29:0], set[9:0], 6'h0}，data={253'h0,
    alias[1:0], 1'h0}；并依据 MSHR grantStatus 避免冲突
  precondition: 存在待返回的 B 通道响应任务(如 snoop/probe 响应)；复位已释放
  observation: io_in_b_valid/ready 握手及 bits 字段
  timing: 受 io_in_b_ready 背压；在握手沿完成传输
  source: inputs/rtl/SourceB.sv
  basis: inferred
  next_action: 确认 B 通道 opcode/param 编码、data 仅承载 alias 的语义及冲突避免规则
- id: FC-D-RESP
  statement: GrantBuffer 接收任务并产生 D 通道 valid/opcode/param/source/sink/denied/echo_isKeyword/data/corrupt，在 io_in_d_valid &&
    io_in_d_ready 完成传输；同时接收 E 通道 sink 完成
  precondition: 存在可返回的 D 通道响应任务；复位已释放
  observation: io_in_d_valid/ready 握手及 bits 字段
  timing: 受 io_in_d_ready 背压；数据/响应多拍由 opcode/size 决定
  source: inputs/rtl/GrantBuffer.sv
  basis: inferred
  next_action: 确认 D 通道响应类型、数据拍数与 sink 分配规则
- id: FC-E-ACK
  statement: 顶层 io_in_e_valid 与 io_in_e_bits_sink[7:0] 输入接入 GrantBuffer，用于释放已分配的 sink/credit
  precondition: 存在已分配 sink 的 D 通道响应；上游发出 E 通道确认
  observation: E 通道输入对后续 D 通道 sink 分配与 credit 的影响
  timing: 在 posedge clock 采样；无 ready 握手
  source: inputs/rtl/Slice_2.sv
  basis: open
  next_action: 需确认 E 通道 sink 编码与完成语义；当前仅从连接推断，缺少独立协议文档
- id: FC-TX-REQ
  statement: TXREQ 在 io_out_tx_req_ready 允许时发出 io_out_tx_req_valid 及 qos/txnID/returnNID/opcode/addr/pCrdType/memAttr 等字段；在
    valid && ready 握手完成传输
  precondition: MSHR 产生缺失/写回/清理等请求；复位已释放
  observation: io_out_tx_req_valid/ready 握手及 bits 字段
  timing: 受 io_out_tx_req_ready 背压；在握手沿完成
  source: inputs/rtl/TXREQ.sv
  basis: inferred
  next_action: 获取 CHI 协议合同确认 tx 请求编码、pCrdType 与 memAttr 映射
- id: FC-TX-RSP
  statement: TXRSP 在 io_out_tx_rsp_ready 允许时发出 io_out_tx_rsp_valid 及 qos/tgtID/txnID/opcode/respErr/resp/fwdState/cBusy/dbID/pCrdType/tagOp/traceTag
    等字段
  precondition: MSHR 产生响应；复位已释放
  observation: io_out_tx_rsp_valid/ready 握手及 bits 字段
  timing: 受 io_out_tx_rsp_ready 背压；在握手沿完成
  source: inputs/rtl/TXRSP.sv
  basis: inferred
  next_action: 获取 CHI 协议合同确认 tx 响应编码与 respErr/resp 映射
- id: FC-TX-DAT
  statement: TXDAT 在 io_out_tx_dat_ready 允许时发出 io_out_tx_dat_valid 及 tgtID/txnID/homeNID/opcode/respErr/resp/dataSource/dbID/ccID/dataID/traceTag/be/data/dataCheck/poison
    等字段
  precondition: 存在数据回写/响应数据；复位已释放
  observation: io_out_tx_dat_valid/ready 握手及 bits 字段
  timing: 受 io_out_tx_dat_ready 背压；多拍由 opcode/size 决定
  source: inputs/rtl/TXDAT.sv
  basis: inferred
  next_action: 获取 CHI 协议合同确认 tx 数据通道拍数、be/dataCheck/poison 生成规则
- id: FC-RX-RSP
  statement: RXRSP 接收 io_out_rx_rsp_valid(无 ready，始终接受)，将 txnID[7:0] 映射为 mshrId、opcode[4:0] 零扩展为 7-bit chiOpcode，并传递 srcID/dbID/resp/pCrdType/respErr/traceTag
  precondition: MSHR 已发出对应请求；NoC 返回响应
  observation: io_out_rx_rsp_valid 输入及 MSHR/响应路径后果；io_out_rx_rsp_valid 无 ready，无法反压
  timing: 在 posedge clock 采样；无握手背压
  source: inputs/rtl/RXRSP.sv
  basis: inferred
  next_action: 确认 txnID 高 4 位是否参与匹配(当前仅用[7:0])及无 ready 的合法前提
- id: FC-RX-DAT
  statement: RXDAT 接收 io_out_rx_dat_valid(无 ready)；dataID==0 为 first、dataID==2 为 last，io_in_valid=(first|last)&valid；将 256-bit
    数据复制为 512-bit 写入 refillBuf，beatMask={last,first}；对 32 字节数据/32 位 dataCheck 做奇偶校验并结合 poison/respErr 生成 corrupt
  precondition: MSHR 已发出数据请求；NoC 返回数据拍
  observation: io_out_rx_dat_* 输入与后续 io_in_d_bits_data/corrupt、io_out_tx_*、io_dataRefill_valid 等后果
  timing: 在 posedge clock 采样；无 ready 背压；dataID 0/1/2 多拍
  source: inputs/rtl/RXDAT.sv
  basis: inferred
  next_action: 确认 dataCheck 奇偶校验算法、dataID 编码、256→512 复制语义及 poison 处理
- id: FC-RX-SNP
  statement: RXSNP 通过 io_out_rx_snp_ready 接收 io_out_rx_snp_valid 及 snoop 字段，按队列容量反压，并在 io_rxsnp_ready 与 MSHR 状态匹配后生成内部任务
  precondition: MSHR/目录存在对应 snoop 目标；复位已释放
  observation: io_out_rx_snp_valid/ready 握手及后续响应/释放可观察后果
  timing: 受 io_out_rx_snp_ready 背压；在握手沿接收
  source: inputs/rtl/RXSNP.sv
  basis: inferred
  next_action: 确认 snoop 类型/响应要求与 MSHR 匹配条件
- id: FC-PCRD
  statement: MSHRCtl 按 pCrdType/srcID 在 16 个端口上发出 io_pCrd_i_query_valid 及 bits，并接收 io_pCrd_i_grant；grant 用于推进 MSHR 授权流程
  precondition: MSHR 需要 credit；外部 credit 管理方返回 grant
  observation: io_pCrd_i_query_valid/bits_* 与 io_pCrd_i_grant 对 io_out_tx_req_valid 的影响
  timing: 查询/授予跨多周期；无 ready/valid 握手，仅 valid/grant 脉冲
  source: inputs/rtl/MSHRCtl.sv
  basis: inferred
  next_action: 确认 credit 查询/授予时序与 pCrdType/srcID 编码
- id: FC-STAT-REFILL
  statement: MSHR 在 io_resps_rxdat_valid & (beatCnt...) & state_w_grantfirst 时输出 io_dataRefill_valid，并给出 io_dataRefill_bits_latency=timer[15:0]；MSHRCtl
    汇总各 MSHR 输出
  precondition: MSHR 处于等待 grantfirst 且收到 rxdat；复位已释放
  observation: io_dataRefill_valid 与 io_dataRefill_bits_latency[15:0]
  timing: 随 rxdat 事件在时钟沿产生；latency 为 16-bit 截断值
  source: inputs/rtl/MSHR.sv
  basis: inferred
  next_action: 确认 dataRefill 触发条件与 latency 单位/宽度；timer 为 64-bit 内部值但端口仅 16-bit
- id: FC-STAT-MISS
  statement: MSHRCtl 通过 io_l2Miss = |{mshrs_i_io_status_valid & channel[0] & (reqSource==5'h2 ...)} 组合多个 MSHR 状态生成 l2Miss
  precondition: 至少一个 MSHR 处于有效且满足 reqSource 条件
  observation: io_l2Miss 输出
  timing: 组合逻辑输出(无寄存器)
  source: inputs/rtl/MSHRCtl.sv
  basis: inferred
  next_action: 确认 l2Miss 的精确事件条件(reqSource 枚举与 channel 含义)及是否为性能计数输入
- id: FC-STAT-PERF
  statement: 16 个 6-bit 性能计数器 io_perf_{0,1,3..16}_value 由 MSHRCtl(perf 0/1/3)与 MainPipe(perf 4..16)产生，顶层经两级寄存器 _REG→_REG_1
    输出；无 io_perf_2
  precondition: 复位已释放；相关事件发生
  observation: io_perf_*_value[5:0] 输出
  timing: 两级寄存器延迟(2 个 clock 沿)
  source: inputs/rtl/Slice_2.sv
  basis: open
  next_action: 需确认各 perf 计数器的事件定义、计数周期与上限回绕语义；当前仅从连接/位宽推断
- id: FC-BORE-CTRL
  statement: 18 组 sigFromSrams_bore_{,1..17}_{ram_hold,ram_bypass,ram_bp_clken,ram_aux_clk,ram_aux_ckbp,ram_mcp_hold,cgen}
    输入分别透传到对应 SRAM bank；本层不修改其值
  precondition: 复位已释放；外部时钟/电源管理提供合法控制
  observation: SRAM bank 内部控制效果(不可从顶层端口直接观察)及正常访问行为是否受影响
  timing: 组合/时钟门控级透传；具体时序由 SRAM 宏定义
  source: inputs/rtl/Slice_2.sv
  basis: open
  next_action: 需确认 SRAM 宏控制信号语义、门控时序及功能验证中的合法取值；当前仅确认连接关系
- id: FC-BORE-MBIST
  statement: L2Slice_2 在 activated=mbist_all|mbist_req&(array in 0x35..0x46) 时寄存请求；mbist_ack=reqReg&(toNextPipeline_0_ack|toNextPipeline_1_ack)；按
    selected(0x35..0x3E)/selected_1(0x3F..0x46) 分发到两条子管线；mbist_outdata 寄存 toNextPipeline_0_outdata 或 toNextPipeline_1_outdata
  precondition: 外部 MBIST 控制器驱动合法 mbist_* 与 boreChildrenBd_bore_* 输入；bore 与正常访问的互斥未确认
  observation: boreChildrenBd_bore_ack、boreChildrenBd_bore_outdata[147:0]；内部 SRAM 内容不可直接观察
  timing: 请求/数据经 1 拍寄存器；ack 为组合 reqReg&(ack0|ack1)
  source: inputs/rtl/L2Slice_2.sv
  basis: inferred
  next_action: 确认 bore 访问与正常 cache 访问的互斥/仲裁规则、array 编号映射与子管线延迟
- id: FC-RESET
  statement: 所有时序逻辑由 clock 上升沿驱动；多数顶层与子模块寄存器使用 always @(posedge clock or posedge reset) 异步高有效复位到登记初值；例外是顶层 io_error_bits_* 与 perf 两级寄存器使用无复位 always @(posedge clock)。MainPipe 复位释放后由 resetFinish/resetIdx 执行 1024 拍扫描，对所有 set 的 8 way 写回零 meta，因此复位后的原缓存行按逻辑失效处理；底层 tag/data SRAM 阵列本身无复位，但正常访问不提供原始字保持的可观察证明
  precondition: 复位脉冲满足上层时序；复位释放后合法输入
  observation: 复位期间/释放后各输出与内部寄存器初值；SRAM 读回值
  timing: 异步复位在 reset 上升沿生效；释放后在 posedge clock 采样
  source: inputs/rtl/Slice_2.sv
  basis: inferred
  next_action: 确认复位脉冲宽度、同步释放要求与复位后首次采样时机；取消语义单列 FC-RESET-CANCEL
- id: FC-RESET-CANCEL
  statement: 在途事务在复位时的取消/重放/丢弃语义尚未确定
  precondition: 存在在途 MSHR/请求/响应时发生复位
  observation: 复位前后各通道握手、MSHR 状态与后续新事务
  timing: 复位生效沿与释放后行为待确认
  source: inputs/rtl/Slice_2.sv
  basis: open
  next_action: 需独立复位/接口合同确认在途事务取消语义；RTL 仅显示寄存器异步复位与 SRAM 不清零
- id: FC-LEGAL-DOMAIN
  statement: A/B/C/D/E、tx/rx、prefetch、credit、MBIST 的合法输入域与上游前提(包括 opcode/param/size/地址编码、握手保持、source/txnID/sink 唯一性、credit
    生成节奏、bore 与正常访问互斥)尚未独立确定
  precondition: 所有端口由上游/下游按合法协议驱动
  observation: 各通道握手与字段；非法输入域不计入正常功能反例
  timing: 各通道时序前提待确认
  source: pending-owner-confirmation
  basis: open
  next_action: 需提供 CHI/微架构接口合同或等效独立资料；确认前不得把端口压力当作正常功能反例
checkpoints:
- id: CK-A-HANDSHAKE
  requirement: FC-A-HANDSHAKE
  stimulus: 合法复位后，在 A 通道以不同 opcode/param/size/address/source/alias/corrupt 驱动 io_in_a_valid，并遵守 valid/ready 保持
  observation: 在 io_in_a_valid && io_in_a_ready 的时钟沿保存输入快照与 io_in_a_ready；追踪后续 D/B/tx 输出
  comparison: 与独立输入历史逐字段核对任务映射(set/tag/off/alias/vaddr/opcode/param/size/source/corrupt/needHint/reqSource)，并确认无额外副作用；独立 oracle
    待合同确认
- id: CK-PREFETCH-REQ
  requirement: FC-PREFETCH-REQ
  stimulus: 在 io_in_a_valid=0 时提交预取请求，覆盖 pfSource=8/9 与其他值；再与 A 通道同时有效以检查优先级
  observation: io_prefetch_req_ready/valid 握手、io_in_a_ready 与后续 prefetch_train/resp 输出
  comparison: 核对 ready 仅在 A 无效时拉高、任务字段折叠规则及 fromL2pft 条件；结果与独立预取合同比较，当前仅作候选
- id: CK-C-HANDSHAKE
  requirement: FC-C-HANDSHAKE
  stimulus: 合法复位后，以单拍(opcode[1]=0)与多拍(opcode[1]=1,不同 size) C 通道事务驱动 io_in_c_valid
  observation: io_in_c_ready/valid 握手沿、内部末拍提交及后续 D/tx 输出
  comparison: 按 size/opcode 核对拍数与任务形成时机，与独立 CHI 合同比较；多拍拍数公式待确认
- id: CK-C-DATA
  requirement: FC-C-DATA
  stimulus: 以多拍 C 通道事务送入可区分的 256-bit 数据，覆盖 opcode==3'h5(release)与其他 opcode
  observation: 握手沿输入数据与后续 D/tx 输出数据、io_refillBufWrite 与 io_releaseBufWrite 的可观察后果
  comparison: 核对数据按拍写入 4 条目×2 拍槽缓冲并正确出现在后续数据路径；对 opcode==3'h5 核对 release buffer 的拼接与有效时机；与独立输入数据比较，不读内部缓冲作为答案
- id: CK-C-CORRUPT
  requirement: FC-C-CORRUPT
  stimulus: 对 opcode 3'h4/3'h5/3'h6/3'h7 分别设置 io_in_c_bits_corrupt=0/1
  observation: 后续 io_in_d_bits_corrupt/denied 与 io_out_tx_dat_bits_poison 等字段
  comparison: 核对 corrupt/denied 映射表；映射依据待独立合同确认
- id: CK-HIT-MISS
  requirement: FC-HIT-MISS
  stimulus: 在已知 SRAM 状态(经合法历史填充)下发起命中与缺失地址请求，覆盖不同 set/way/tag
  observation: io_in_d_valid/bits_*、io_in_b_valid/bits_*、io_out_tx_req_valid/bits_*、io_l2Miss
  comparison: 命中返回预期数据/响应，缺失触发 tx 请求与回填；与独立地址/数据模型比较，SRAM 初值需先确认
- id: CK-MSHR
  requirement: FC-MSHR
  stimulus: 对同一 set/tag 连续发起多个 A 请求以触发 mergeA，并填满 16 个 MSHR 观察分配/重试
  observation: io_l2Miss、io_dataRefill_valid/bits_latency、io_out_tx_req_valid 及后续 D/B 响应
  comparison: 核对每笔缺失有对应 tx 请求与完成、合并请求不重复分配；MSHR 内部状态以波形仅作归因
- id: CK-REPLACE
  requirement: FC-REPLACE
  stimulus: 填满某 set 的全部 8 way 后发起新缺失以触发替换，覆盖 replacer/origin 不同初态
  observation: io_out_tx_req_valid(写回)、io_in_d_valid 及后续目录状态的可观察后果
  comparison: 核对被替换 way 与写回地址；替换算法与 origin 语义待确认，当前不得作为已完成检查
- id: CK-ERROR
  requirement: FC-ERROR
  stimulus: 构造触发 tagErr/dataErr 的任务并使其到达 s5 级
  observation: io_error_valid、io_error_bits_valid、io_error_bits_address
  comparison: 核对错误 valid 与地址={tag,set,off}；错误触发条件待确认，且需注意 bits 无复位
- id: CK-HINT
  requirement: FC-HINT
  stimulus: 触发命中/授权数据/访问确认等提示事件，并覆盖不同 source
  observation: io_l1Hint_valid/ready 握手与 sourceId/isKeyword/hasData/isDcache
  comparison: 核对提示触发与 source 编码(source-0x40)；触发条件与 isDcache 判定待确认
- id: CK-PREFETCH-RESP
  requirement: FC-PREFETCH-RESP
  stimulus: 提交带 needHint 或触发 mergeA 的请求以产生 prefetch_train；在 io_prefetch_resp_ready 背压下观察响应
  observation: io_prefetch_train_valid/bits_* 与 io_prefetch_resp_valid/ready
  comparison: 核对训练事件与字段(tag 高位补零)；训练条件与 prefetch_resp 语义待确认
- id: CK-CDP
  requirement: FC-CDP
  stimulus: 构造命中与回填两类触发事件
  observation: io_cdp_triggers_valid/bits_data/pfDepth/pfSource/isHit
  comparison: 核对触发条件与数据来源(命中数据 vs 回填数据)；触发条件待确认
- id: CK-B-RESP
  requirement: FC-B-RESP
  stimulus: 触发需要 B 通道响应的任务，并在 io_in_b_ready=0/1 下观察背压
  observation: io_in_b_valid/ready 握手与 opcode/param/address/data
  comparison: 核对 address={2'h0,tag,set,6'h0}、data 承载 alias 及无重复/丢失；B 通道编码待确认
- id: CK-D-RESP
  requirement: FC-D-RESP
  stimulus: 触发需要 D 通道响应/数据的任务，覆盖 io_in_d_ready 背压与多拍数据
  observation: io_in_d_valid/ready 握手与 opcode/param/source/sink/denied/echo_isKeyword/data/corrupt
  comparison: 核对响应类型、数据拍数与 sink 分配；D 通道编码与 sink 规则待确认
- id: CK-E-ACK
  requirement: FC-E-ACK
  stimulus: 在 D 通道分配 sink 后向 io_in_e_valid/bits_sink 发送完成确认，覆盖不同 sink
  observation: E 输入后 D 通道 sink 复用与 credit 相关行为
  comparison: 待确认 E 通道 sink 编码与完成语义后才能定义判据；当前不得算作已完成检查
- id: CK-TX-REQ
  requirement: FC-TX-REQ
  stimulus: 触发缺失/写回/清理请求，覆盖 io_out_tx_req_ready 背压
  observation: io_out_tx_req_valid/ready 握手与 bits 字段
  comparison: 核对 txnID/addr/opcode/pCrdType/memAttr 等字段与请求类型；CHI 编码待确认
- id: CK-TX-RSP
  requirement: FC-TX-RSP
  stimulus: 触发 tx 响应，覆盖 io_out_tx_rsp_ready 背压
  observation: io_out_tx_rsp_valid/ready 握手与 bits 字段
  comparison: 核对 tgtID/txnID/opcode/respErr/resp/fwdState/cBusy 等字段；CHI 编码待确认
- id: CK-TX-DAT
  requirement: FC-TX-DAT
  stimulus: 触发数据回写/响应数据，覆盖 io_out_tx_dat_ready 背压与多拍
  observation: io_out_tx_dat_valid/ready 握手与 bits 字段
  comparison: 核对 txnID/be/data/dataCheck/poison 与数据拍数；CHI 编码与校验算法待确认
- id: CK-RX-RSP
  requirement: FC-RX-RSP
  stimulus: 向 io_out_rx_rsp_* 注入合法响应(不同 txnID 低 8 位与高 4 位)
  observation: io_out_rx_rsp_valid 输入与后续 MSHR 响应路径
  comparison: 核对 mshrId=txnID[7:0] 与 chiOpcode 零扩展；高 4 位语义待确认，注入需区分合法域
- id: CK-RX-DAT
  requirement: FC-RX-DAT
  stimulus: 按 dataID 0/1/2 注入多拍 rxdat 数据，覆盖合法 dataCheck/poison 与错误 dataCheck
  observation: 后续回填数据、io_in_d_bits_data/corrupt、io_dataRefill_valid
  comparison: 核对 dataID 排序、beatMask、256→512 复制与奇偶校验结果；校验算法与复制语义待确认
- id: CK-RX-SNP
  requirement: FC-RX-SNP
  stimulus: 向 io_out_rx_snp_* 注入合法 snoop，覆盖 io_out_rx_snp_ready 背压与不同 opcode/addr
  observation: io_out_rx_snp_valid/ready 握手与后续响应/释放后果
  comparison: 核对 snoop 匹配与响应/释放行为；snoop 类型与匹配条件待确认
- id: CK-PCRD
  requirement: FC-PCRD
  stimulus: 在 MSHR 需要 credit 时观察 query 输出，并按合法节奏驱动 io_pCrd_i_grant
  observation: io_pCrd_i_query_valid/bits_pCrdType/bits_srcID 与 io_pCrd_i_grant 对 io_out_tx_req_valid 的影响
  comparison: 核对查询与授予的对应关系及对 tx 请求推进的影响；credit 时序待确认
- id: CK-STAT-REFILL
  requirement: FC-STAT-REFILL
  stimulus: 在 MSHR 等待 grantfirst 时注入 rxdat 以触发回填
  observation: io_dataRefill_valid 与 io_dataRefill_bits_latency[15:0]
  comparison: 核对触发条件与 latency 值；timer 64-bit 到 16-bit 截断的语义待确认
- id: CK-STAT-MISS
  requirement: FC-STAT-MISS
  stimulus: 产生不同 reqSource 的 MSHR 活动，观察 io_l2Miss
  observation: io_l2Miss 输出
  comparison: 核对 l2Miss 组合条件与 reqSource 枚举；精确事件定义待确认
- id: CK-STAT-PERF
  requirement: FC-STAT-PERF
  stimulus: 触发 MSHR/MainPipe 事件并观察 16 个 perf 计数器
  observation: io_perf_{0,1,3..16}_value 在连续 clock 沿的变化
  comparison: 核对两级寄存器延迟与计数增量；事件定义与回绕语义待确认，当前不得算作已完成检查
- id: CK-BORE-CTRL
  requirement: FC-BORE-CTRL
  stimulus: 驱动 18×7 SRAM 宏控制输入的不同合法组合
  observation: SRAM bank 内部控制效果及正常访问行为(顶层端口不可直接观察)
  comparison: 待确认控制语义与合法取值后才能定义判据；当前不得算作已完成检查
- id: CK-BORE-MBIST
  requirement: FC-BORE-MBIST
  stimulus: 驱动合法 mbist_req/writeen/readen/addr/array 组合，覆盖 Directory(0x35..0x3E) 与 DataStorage(0x3F..0x46) 两条子管线及 array 范围外
  observation: boreChildrenBd_bore_ack、boreChildrenBd_bore_outdata[147:0]
  comparison: 核对 ack=reqReg&(ack0|ack1)、array 分发与 outdata 选择；与正常访问的互斥规则待确认
- id: CK-RESET
  requirement: FC-RESET
  stimulus: 施加异步高有效 reset 并释放，覆盖复位前有活动与无活动两种状态
  observation: 复位期间/释放后寄存器初值、io_error_valid 与 SRAM 读回值
  comparison: 核对寄存器异步复位初值、SRAM 保持及无复位位的可观察影响；复位后首次采样时机待确认
- id: CK-RESET-CANCEL
  requirement: FC-RESET-CANCEL
  stimulus: 在途 MSHR/请求存在时施加复位，随后发起新事务
  observation: 复位前后各通道握手、MSHR 状态与后续新事务
  comparison: 待确认复位取消语义后才能定义判据；当前不得算作已完成检查
- id: CK-LEGAL-DOMAIN
  requirement: FC-LEGAL-DOMAIN
  stimulus: 按拟确认的合法编码驱动各通道；在合同确认前不把端口压力当正常功能反例
  observation: 各通道握手与字段
  comparison: 待提供独立接口合同后逐通道定义合法域与判据；当前不得算作已完成检查
```
