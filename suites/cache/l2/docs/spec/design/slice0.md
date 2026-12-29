# slice0 设计规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `Slice` · [来源与回归证据](../../../manifest/slice0.json)

新增 A 通道 echo_isKeyword 输入。通过当前实例的 SinkA 原生信号检查 valid 和关键字的四种组合及撤销，期望空闲时清零、有效时按输入传递。保留原目录、仲裁、数据和回压场景。此局部检查不能推导跨切片一致性。

## 历史合同与证据范围（task-40）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 范围与版本

本次受验 DUT 为 `dut:l2/slice0`，工作区映射到 `Slice`（RTL 顶层，Python 导出名
`SliceDut`）。RTL 来源为 node009 XiangShan 提交
`5c80ed989e73627875fc0d7ff03516daee0aec84` 的 staged RTL，全部由 CIRCT
firtool-1.149.0 生成，共 87 个 `.sv` 文件、70,052 物理行；逐文件 SHA-256 与路径清单见
`ut_project/results/input_inventory.json`（本轮已核对，保持原样不覆盖）。工程登记入口为
`ut_project`，pytest 夹具根为 `ut_project/conftest.py`，环境与用例路径为
`ut_project/env/__init__.py` 与 `ut_project/tests`，设计/验证规格为
`ut_project/docs/spec/design/slice0.md` 与 `ut_project/docs/spec/verification/slice0.md`。
登记构建配方为 `source_file=inputs/rtl/Slice.sv`、`top=Slice`、`filelist` 列出其余
86 个源文件、`jobs=2`、`timing=false`、`build_timeout=3600`、无 `rtl_defines`/`include_dirs`。
盘点未报告缺失构建输入，`outside_review_files` 为空，即无审阅范围外的构建依赖。

从 RTL 端口与实例层次可读出的固定配置（均待设计文档确认）：L1 侧为 TileLink 风格
A/B/C/D/E 通道（48-bit 地址、256-bit 数据，A 的 source 8-bit、opcode 4-bit、size 3-bit）；
出站为 CHI 风格 TXREQ/TXRSP/TXDAT，入站为 RXSNP/RXRSP/RXDAT；pCrd 为 16 路
（`io_pCrd_0..15_query/grant`）；阵列几何为 8 way（`way[2:0]`）、1024 set
（`set[9:0]`，取地址 `[17:8]`）、64B 行（`off[5:0]`，地址 `[5:0]`）、30-bit tag
（地址 `[47:18]`）、512-bit 内部数据；`MSHRCtl` 实例化 16 个 `MSHR`（`mshrs_0..15`）。
顶层性能端口为 `io_perf_0/1/3..16_value`（没有 `io_perf_2_value`），其中
`io_perf_0/1/3` 来自 `MSHRCtl`，`io_perf_4..16` 来自 `MainPipe_1`，且顶层做两级打拍。
`Slice` 直接实例化 `SinkA`、`SinkC`、`GrantBuffer`、`TXREQ`、`TXDAT`、`TXRSP`、
`RXSNP`、`RXDAT`、`RXRSP`、`Directory`、`DataStorage`、`MSHRBuffer(refillBuf)`、
`MSHRBuffer_1(releaseBuf)`、`RequestArb`、`MainPipe_1`、`RequestBuffer`、`MSHRCtl`
与 `L2Slice(mbistPl)`；`Directory`/`DataStorage` 内部再实例化 `SplittedSRAM`/
`GatedSplittedSRAM`、`SRAMTemplate`、`L2Directory`/`L2DataStorage`、`Array_*`/`ram_*`
以及 `MbistClockGateCell_255`。

所有子模块均无 Verilog 参数列表，配置由生成 RTL 固定；运行时可变状态由端口激励与
寄存器决定，不存在参数变体扫描。

## 时钟、复位与端口清单（RTL 核对）

以下端口事实直接来自 `inputs/rtl/Slice.sv#L46-L446` 及子模块端口声明，用于校正和
支撑后续行为分组、检查点与覆盖设计；端口形状不是语义合同，不能单独作为 oracle。

- **时钟**：顶层唯一时钟输入 `clock`，所有时序逻辑在 `posedge clock` 采样；`ClockGate`、
  `ClockMux`、`MbistClockGateCell_255` 只服务于 SRAM bore 时钟/门控网络（见 FC-BIST），
  不改变顶层 A/B/C/D/E 与 CHI 通道的采样沿。
- **复位**：顶层唯一复位输入 `reset`，在 53/87 个 RTL 文件中以
  `always @(posedge clock or posedge reset)` 异步高有效实现，并由 `Slice` 分发到全部子模块；
  存储阵列 `array_*.sv`、`ram_*.sv`、`sram_array_*.sv` 无复位端口；`Slice` 顶层仅
  `mainPipe_io_releaseBufResp_s3_valid_REG` 与 `io_error_valid_REG` 异步复位为 0，
  `io_error_bits_REG_*` 与 `io_perf_*_REG*` 为无复位打拍寄存器。
- **握手约定**：带 valid/ready 的通道（A/B/C/D/E、l1Hint、prefetch_req/resp、CHI
  TXREQ/TXRSP/TXDAT、CHI RXSNP）以 `valid && ready` 的上升沿作为唯一接受/交付事件；
  `io_out_rx_rsp_valid`、`io_out_rx_dat_valid` 无 ready，DUT 不能反压；`prefetch_train`、
  `cdp_triggers`、`dataRefill`、`error`、`l2Miss`、`perf` 为无 ready 的输出，
  各自的有效与保持时序在对应 FC 中注明。

| 端口组 | 信号与位宽（方向） | 说明与当前观察限制 |
|---|---|---|
| 时钟/复位 | `clock`(in,1)、`reset`(in,1) | 单时钟；异步高有效复位；SRAM 存储宏无复位 |
| L1 A | `io_in_a_ready`(out)；`io_in_a_valid`、`opcode[3:0]`、`param[2:0]`、`size[2:0]`、`source[7:0]`、`address[47:0]`、`user_reqSource[4:0]`、`user_alias[1:0]`、`user_vaddr[43:0]`、`user_needHint`、`corrupt`(in) | 请求准入；任务 `set=address[17:8]`、`tag=address[47:18]`、`off=address[5:0]`，`address[7:6]` 未进入任务字段（见 OP-ADDR-76） |
| L1 B | `io_in_b_ready`(in)；`io_in_b_valid`、`opcode[2:0]`、`param[1:0]`、`address[47:0]`、`data[255:0]`(out) | 由 `MSHRCtl` 内 `SourceB` 驱动；`address={2'h0,tag,set,6'h0}`，`data={253'h0,alias[1:0],1'h0}` |
| L1 C | `io_in_c_ready`(out)；`io_in_c_valid`、`opcode[2:0]`、`param[2:0]`、`size[2:0]`、`source[7:0]`、`address[47:0]`、`data[255:0]`、`corrupt`(in) | 4 项任务缓冲与每项 2 拍数据缓冲；`r_beats1`/`r_counter`/`last` 控制多拍；无 `io_in_c_bits_user_*` 端口 |
| L1 D | `io_in_d_ready`(in)；`io_in_d_valid`、`opcode[3:0]`、`param[1:0]`、`source[7:0]`、`sink[7:0]`、`denied`、`echo_isKeyword`、`data[255:0]`、`corrupt`(out) | 由 `GrantBuffer` 驱动；`sink=grantid`，对应 16 项 `inflightGrant` 与 grant 队列 |
| L1 E | `io_in_e_valid`(in)、`io_in_e_bits_sink[7:0]`(in) | 仅 `sink[3:0]` 与 16 项 `inflightGrant` 匹配清零，`sink[7:4]` 未使用；不产生新 D 响应（见 OP-E-SINK） |
| l1Hint | `io_l1Hint_ready`(in)；`io_l1Hint_valid`、`sourceId[7:0]`、`isKeyword`、`hasData`、`isDcache`(out) | `sourceId` 输出为内部 source 减 `8'h40`；`isDcache=(source[7:6]==2'b01 && source[5:0]<6'h24)`；16 项 hintQueue + 2 项 s1Queue |
| prefetch_req | `io_prefetch_req_ready`(out)；`valid`、`tag[31:0]`、`set[9:0]`、`vaddr[43:0]`、`needT`、`source[7:0]`、`pfSource[4:0]`、`cdpPfDepth[1:0]`(in) | 与 A 共用入口；`task tag=tag[31:2]`、`task set={tag[1:0],set[9:2]}`（见 OP-PF-TAG） |
| prefetch_train / resp | `io_prefetch_resp_ready`(in)、`io_prefetch_resp_valid`(out)；`io_prefetch_train_valid`、`tag[31:0]`、`set[9:0]`、`needT`、`source[7:0]`、`vaddr[43:0]`、`hit`、`prefetched`、`pfsource[3:0]`、`reqsource[4:0]`、`evict_tag[31:0]`、`evict_set[9:0]`、`cdp_vpn_train_valid`、`cdp_filter_train_hit`、`cdp_filter_train_evict`、`is_cdp_train`、`is_other_train`(out) | 来自 `MainPipe_1`；`prefetchTrain_valid=is_other_train|is_cdp_train` |
| dataRefill / error / l2Miss | `io_dataRefill_valid`、`latency[15:0]`、`io_error_valid`、`bits_valid`、`bits_address[45:0]`、`io_l2Miss`(out) | `dataRefill`/`l2Miss` 来自 `MSHRCtl` 的 16 个 MSHR；`error` 来自 `MainPipe_1` 打拍（见 OP-ERR-ADDR、OP-PERF） |
| CHI TXREQ | `io_out_tx_req_ready`(in)；`valid`、`qos[3:0]`、`txnID[11:0]`、`returnNID[10:0]`、`stashNIDValid`、`returnTxnID[11:0]`、`opcode[6:0]`、`addr[47:0]`、`ns`、`likelyshared`、`allowRetry`、`order[1:0]`、`pCrdType[3:0]`、`memAttr_allocate/cacheable/device/ewa`、`snpAttr`、`lpIDWithPadding[7:0]`、`snoopMe`、`expCompAck`、`tagOp[1:0]`、`traceTag`、`mpam_perfMonGroup`、`mpam_partID[8:0]`、`mpam_mpamNS`、`rsvdc[3:0]`(out) | `addr={deq_addr[45:6],2'h00,deq_addr[5:0]}`（`sliceId=2'h0`）；16 项队列；`pipeReq` 优先于 `mshrReq` |
| CHI TXRSP | `io_out_tx_rsp_ready`(in)；`valid`、`qos[3:0]`、`tgtID[10:0]`、`txnID[11:0]`、`opcode[4:0]`、`respErr[1:0]`、`resp[2:0]`、`fwdState[2:0]`、`cBusy[2:0]`、`dbID[11:0]`、`pCrdType[3:0]`、`tagOp[1:0]`、`traceTag`(out) | 16 项响应队列；与 `pipeStatusVec` 在途计数联动 |
| CHI TXDAT | `io_out_tx_dat_ready`(in)；`valid`、`tgtID[10:0]`、`txnID[11:0]`、`homeNID[10:0]`、`opcode[3:0]`、`respErr[1:0]`、`resp[2:0]`、`dataSource[3:0]`、`dbID[11:0]`、`ccID[1:0]`、`dataID[1:0]`、`traceTag`、`be[31:0]`、`data[255:0]`、`dataCheck[31:0]`、`poison[3:0]`(out) | 16 项数据拍队列；`be`/`data`/`poison` 语义待 CHI 合同 |
| CHI RXSNP | `io_out_rx_snp_ready`(out)；`valid`、`qos[3:0]`、`srcID[10:0]`、`txnID[11:0]`、`fwdNID[10:0]`、`fwdTxnID[11:0]`、`opcode[4:0]`、`addr[44:0]`、`ns`、`doNotGoToSD`、`retToSrc`、`traceTag`、`mpam_perfMonGroup`、`mpam_partID[8:0]`、`mpam_mpamNS`(in) | `tag=addr[44:15]`、`set=addr[14:5]`、`off={addr[2:0],3'h0}`；`addr[4:3]` 未使用（见 OP-SNP-ADDR） |
| CHI RXRSP | `io_out_rx_rsp_valid`(in)、`srcID[10:0]`、`txnID[11:0]`、`opcode[4:0]`、`respErr[1:0]`、`resp[2:0]`、`dbID[11:0]`、`pCrdType[3:0]`、`traceTag`(in) | 无 ready，DUT 不能反压；`mshrId=txnID[7:0]` |
| CHI RXDAT | `io_out_rx_dat_valid`(in)、`txnID[11:0]`、`homeNID[10:0]`、`opcode[3:0]`、`respErr[1:0]`、`resp[2:0]`、`dbID[11:0]`、`dataID[1:0]`、`traceTag`、`data[255:0]`、`dataCheck[31:0]`、`poison[3:0]`(in) | 无 ready，DUT 不能反压；`first=(dataID==0)`、`last=(dataID==2)`；`mshrId=txnID[7:0]` |
| pCrd 0..15 | 每路 `io_pCrd_k_query_valid`、`bits_pCrdType[3:0]`、`bits_srcID[10:0]`(out)、`io_pCrd_k_grant`(in) | 每路对应 `MSHRCtl` 中一个 MSHR（`mshrs_k`），共 16 路 |
| cdp_triggers | `io_cdp_triggers_valid`、`bits_data[511:0]`、`bits_pfDepth[1:0]`、`bits_pfSource[3:0]`、`bits_isHit`(out) | `valid=is_hit_trigger_s5|is_refill_trigger_s5`，无 ready |
| perf | `io_perf_0/1/3..16_value[5:0]`(out) | 无 `perf_2`；顶层 2 级打拍，`MSHRCtl`/`MainPipe_1` 内部各另有 2 级（见 OP-PERF） |
| SRAM bore | `sigFromSrams_bore[0..17]_*`(in，7 信号/组：`ram_hold/bypass/bp_clken/aux_clk/aux_ckbp/mcp_hold/cgen`)；`boreChildrenBd_bore_array[5:0]`、`all`、`req`、`writeen`、`be[7:0]`、`addr[12:0]`、`indata[147:0]`、`readen`、`addr_rd[12:0]`(in)、`ack`、`outdata[147:0]`(out) | 18 组 bore；`mbist_array` 选通 `0x11..0x22`；`pipeline_0` 截断 `addr[9:0]`/`array[4:0]`（见 OP-BIST-PIPE0） |

## 依据与限制

本次资料模式为 `derive`，`UTProject(action="inspect")` 返回 `documents: {}`、
`document_paths: null`，任务启动时未提供任何独立规格/协议/MBIST 文档。工作区根目录
`docs/spec/design/slice0.md`、`docs/spec/verification/slice0.md` 与
`testbenches/slice0/README.md` 是套件脚手架，只登记了逻辑身份、生成 top、Scala 源位置
（`XSCache/src/main/scala/coupledL2/Slice.scala:31`）、实例样本
（`XSTop.core_with_l2.l2top.inner_l2cache.slices_0`）和绑定样本，正文仍为 TODO 草稿；
按任务约定，脚手架不构成独立规格证据。`inputs/` 下仅有 87 个 RTL 文件，没有接口或
微架构合同。

因此本规格中的行为要求全部来自对当前 RTL 的推导，`basis` 只能是 `inferred`（可从
RTL 结构核对的候选行为）或 `open`（关键规则缺失、无法从 RTL 单独确定的语义）。
没有任何要求可标为 `confirmed`；升级为 `confirmed` 需要操作者提供并登记、且内容一致的
独立资料，例如：XiangShan coupledL2 / CHI 接口合同、TileLink 兼容规则、目录一致性状态机、
MSHR/仲裁/替换策略、复位与取消边界、pCrd credit 规则、DFT/MBIST 与 SRAM 时钟网络合同。
这些资料的缺失不阻塞候选行为的整理与后续环境建设，但阻塞把 `inferred`/`open` 当作
正确性依据，也阻塞硬件通过交付。

## 参考模型与性质 oracle（阶段 10）

当前配置启用 `runtime_options.ut_reference_model`。实现入口为
`ut_project/env/model.py::SliceReferenceModel` 与
`ut_project/env/checker.py::expected_response_identity`，公共判据入口为
`ut_project/env/transaction.py::expectation_from_accepted`；代码中的
`ORACLE_BASIS` 与本节共同声明适用范围。

| 项目 | 合同与边界 |
|---|---|
| 独立依据 | 输入侧在接受前建立的 offered 历史、`valid && ready` 接受事件、不可变监视快照，以及当前端口位宽声明；不读取 DUT 实例、内部层次或响应实际值来生成 expected。没有外部协议文档，因此整体 `basis: inferred`，不是 `confirmed` 架构 golden。 |
| 适用配置 | 顶层 `Slice`、单时钟、当前 `ut_reference_model` 环境；只定义 D 通道与 `fromL2pft` 预取完成的最小性质，不覆盖完整命中/缺失、CHI、目录、refill 或复位取消语义。 |
| 身份与单位 | 环境本地 UID 仅标记逐笔义务；D 关联身份是输入 `bits_source` 的原始 8-bit 整数值。`tick` 是监视器整数时钟沿索引，不是时间单位或固定延迟承诺。 |
| 粒度与状态 | 逐事务记录 offered、accepted、completed、cancelled、outstanding；逐字段保存快照值，同时比较所有命名端口字段的采样宽度与声明宽度。 |
| 时序性质 | offer 早于或等于接受沿，完成不早于接受沿；每笔 accepted D 义务由一条同 source 的 D 握手消耗一次，窗口超时由调用者上界判定，不虚构响应或自动清债。 |
| 比较性质 | D 完成要求 `valid=1`、`bits_source` 等于已接受输入 source、全部 D 字段保持声明宽度；错 source、重复、无义务响应、倒序时钟和未结清义务失败。 |
| OPEN 语义 | `opcode`、`param`、`sink`、`echo_isKeyword`、`data`、`denied`、`corrupt` 仅记录不比较；候选路由、同 source 的 UID 关联顺序、精确延迟、B/E/CHI payload、refill/一致性/复位取消均不作为已确认正确性要求。 |

聚焦模型自检位于 `ut_project/tests/test_reference_model.py`，使用
`selftest + modelcheck` 标记，包含手算 source 正例、忽略 source 的错误规则对照、
因果时序/重复完成、取消不造响应、OPEN 字段不误判以及宽度/X 值拒绝。自检只证明模型与
比较器具有区分性，不计作 DUT 功能覆盖或硬件通过。

阶段 11 在根 `ut_project/conftest.py` 注册唯一 `reference_model` fixture，并沿用既有
`runtime_options.ut_reference_model` 开关；关闭时节点跳过，不另建配置。每例创建新的
`SliceReferenceModel`，fixture 在 `try/finally` 中调用 `clear()`，正常和失败 teardown 都
清空 offered/accepted/outstanding 等逐例账本，不伪造完成，也不跨用例共享状态。

## 责任边界

| 行为域 | 本层 `Slice` 负责 | 上层/环境承接 | 当前观察限制 |
|---|---|---|---|
| L1 请求接入 | A/C 通道及 `prefetch_req` 的 valid/ready 接受、任务字段合成与优先级 | L1/预取器提供合法 opcode/param/size/sourceId 与稳定激励，负责自身协议重发 | 内部 SinkA/SinkC 任务、hint 队列不可直接导出，只能由 B/D/CHI 输出间接观察 |
| L1 响应交付 | B/D 通道字段与唯一交付、E GrantAck 的 grant 记账 | L1 负责在 ready 时消费，并按 sourceId/sink 匹配 | 内部队列深度、分配/回收时机不可直接观察 |
| 阵列命中/缺失 | Directory/DataStorage 查找、meta/data 更新、MSHR 分配合并、refill/release 写回与 replacer | 实际内存数据供给、CHI home 的响应与保序、SRAM 宏仿真模型 | 内部 meta/tag/data/MSHR 状态不可直接导出，须建立独立参考模型或层次观察并经确认后使用 |
| CHI 出站 | TXREQ/TXRSP/TXDAT 的字段生成、valid/ready 背压与 pCrd 查询/grant | CHI 互连负责链路协议、credit 回流、路由与远端完成 | CHI opcode/字段编码与 credit 语义无独立依据，期望值只能候选 |
| CHI 入站 | RXSNP/RXRSP/RXDAT 的接受、按 txnID/dbID/source 匹配、回填与错误/poison 传播 | 远端正向请求方保证合法 CHI 帧与重试语义 | 仅有端口帧，缺协议时序与重试合同 |
| 预取/hint/统计 | `l1Hint`、`prefetch_train`、`prefetch_resp`、`cdp_triggers`、`dataRefill`、`io_error`、`io_l2Miss`、`io_perf_*` 输出 | 上层消费者决定 hint/预取训练的使用策略与 prefetch_resp 的消费时机 | hint 与训练语义、perf 事件定义、prefetch_resp 交付判据待确认 |
| 复位 | `reset` 异步高有效并分发到子模块；53/87 文件含复位块（控制/流水/队列寄存器清零），顶层仅 `io_error_valid_REG`、`mainPipe_io_releaseBufResp_s3_valid_REG` 复位，SRAM 存储阵列无复位 | 系统复位控制器负责复位类型、生效沿与初始化序列 | 多数阵列/MSHR/在途状态无完整取消语义，复位后初值未知（见 FC-RESET） |
| SRAM 时钟/MBIST | 18 组 `sigFromSrams_bore_*` 的透传、顶层 `L2Slice mbistPl` 对 array `0x11..0x22` 的选通与一级流水 | 完整 SRAM 宏、时钟门控/旁路生成与 MBIST 控制器、DFT 序列由外部环境提供 | `mbistPl` 只在模块内部实例化，无法确认整片 BIST 行为；BIST 数据比对未定义 |

DUT 不负责：CHI/TileLink 对端协议一致性、系统级内存一致性、真实 SRAM 时序/功耗模型、
上电内容初始化、MBIST 算法与故障覆盖。以上属于邻近层或环境职责，不能凭本 DUT 通过
声明其正确。

## 设计行为分组与要求

以下分组与要求是后续验证规格、场景矩阵和覆盖模型的起点，全部为候选依据（`inferred`
或 `open`），尚未执行任何仿真或比较，不构成 PASS 证据。

检查点约定（3.3 设计，未执行）：所有带 ready 的通道只在 `valid && ready` 的上升沿作为
接受/交付事件，未握手拍不产生接受或响应副作用；无 ready 的输出（`rx_snp` 之外的无 ready
通道、`prefetch_train`、`cdp_triggers`、`dataRefill`、`error`、`l2Miss`、`perf`）按各自 FC
的拍关系在对应时钟沿采样。每个检查点的 `comparison` 同时写明独立比较依据与完成义务：对
已接受事务在约定的有界窗口（由队列深度/流水级数推导，或由合同给出）内必须观察到恰好一次
对应响应，窗口结束仍无响应或出现额外/重复/错身份响应即判失败；尚未取得独立依据的字段
只记录候选期望并保持 OPEN，不因记录检查方案而视为已检查。观察字段同时对照真实端口与
`OP-*` 观察精度表，端口装不下或没有导出点的行为保留为未决。

```yaml
kind: design
dut: slice0
behavior_groups:
  - id: FG-ACCEPT
    behavior: L1 A/C 通道与预取请求在 valid/ready 握手沿被接受并形成内部任务，A 优先于 prefetch_req
    source: inputs/rtl/SinkA.sv#L42-L68
    responsibility: 本层 Slice 负责请求准入与任务字段合成；L1/预取器负责合法字段与协议时机
    requirements: [FC-A-MAP, FC-PF-ARB, FC-C-ACCEPT]
  - id: FG-L1-RESP
    behavior: 对已接受请求通过 B/D 通道返回响应，通过 E 通道接收 GrantAck 并结清 grant
    source: inputs/rtl/GrantBuffer.sv#L46-L110
    responsibility: 本层 Slice 负责响应字段、唯一交付与 grant 记账；L1 负责 ready 消费与按 sourceId/sink 匹配
    requirements: [FC-B-RESP, FC-D-RESP, FC-E-ACK]
  - id: FG-HIT-MISS
    behavior: 对 8-way x 1024-set x 64B 阵列执行查找、命中读写、缺失合并、refill 与 release/replacement
    source: inputs/rtl/Slice.sv#L3793-L4753
    responsibility: 本层 Slice 维护目录/数据/MSHR 状态并在允许时完成事务；外部内存与 CHI home 负责数据供给
    requirements: [FC-HIT, FC-MISS-MERGE, FC-REFILL, FC-RELEASE]
  - id: FG-CHI-TX
    behavior: 经 TXREQ/TXRSP/TXDAT 与 16 路 pCrd 向 CHI 互连发出请求/响应/数据并遵守背压
    source: inputs/rtl/Slice.sv#L128-L186
    responsibility: 本层 Slice 生成 CHI 出站字段与 pCrd 查询；互连负责路由、保序与 credit 回流
    requirements: [FC-TX-REQ, FC-TX-RSP-DAT, FC-PCRD]
  - id: FG-CHI-RX
    behavior: 接收 RXSNP/RXRSP/RXDAT 并按身份匹配、回填或产生后续响应与错误传播
    source: inputs/rtl/Slice.sv#L187-L223
    responsibility: 本层 Slice 处理入站帧并更新内部状态；远端发起者保证合法 CHI 帧与重试语义
    requirements: [FC-RX-SNP, FC-RX-RSP, FC-RX-DAT]
  - id: FG-PF-HINT-STATS
    behavior: 输出 L1 hint、prefetch_train/prefetch_resp、cdp_triggers、dataRefill、错误与性能统计
    source: inputs/rtl/Slice.sv#L88-L127；inputs/rtl/GrantBuffer.sv#L976-L985
    responsibility: 本层 Slice 产生并打拍输出这些事件；上层消费者决定其使用策略
    requirements: [FC-L1HINT, FC-PF-TRAIN, FC-PF-RESP, FC-STATUS-PERF]
  - id: FG-RESET
    behavior: 复位期间可复位寄存器回到初值，复位释放后继续响应新事务
    source: inputs/rtl/Slice.sv#L2143-L2152
    responsibility: 系统复位控制器提供复位；本层在途事务的取消边界待设计确认
    requirements: [FC-RESET]
  - id: FG-BIST
    behavior: 顶层 bore 控制透传到子 SRAM，mbistPl 按 array 选择把请求/数据分发到两级子管线并回传 ack/outdata
    source: inputs/rtl/L2Slice.sv#L84-L215
    responsibility: 本层只含选通与打拍管线；完整 MBIST 控制器、SRAM 宏与 DFT 序列由外部环境承接
    requirements: [FC-BIST]
requirements:
  - id: FC-A-MAP
    statement: 当 io_in_a_valid 有效且 io_in_a_ready 为高时在上升沿接受 A 事务；任务 set=address[17:8]、tag=address[47:18]、off=address[5:0]，opcode/param/size/sourceId(8-bit)/alias/vaddr/reqSource 透传，corrupt=a_valid&a_corrupt、needHint=a_valid&needHint、cdpPfDepth=0、fromL2pft=0，prefetch 字段不污染 A 事务；address[7:6] 未进入任务字段（见 OP-ADDR-76）
    precondition: reset 已释放，A 通道按 valid/ready 合法驱动，无非法编码假设；合法地址对齐与 opcode/param/size 取值范围待合同确认
    observation: io_in_a_ready 与 io_in_a_* 的握手沿，以及由此触发的 D/B/CHI 输出与 error/status 输出
    timing: 组合上 io_a_ready=io_task_ready（来自 RequestBuffer）；仅在 valid&&ready 上升沿计为接受
    source: inputs/rtl/SinkA.sv#L42-L68；inputs/rtl/Slice.sv#L2248-L2270
    basis: inferred
    next_action: 取得 coupledL2/TileLink 接口合同，确认地址位段与 address[7:6] 语义、合法 opcode/param/size 与背压要求
  - id: FC-PF-ARB
    statement: prefetch_req 与 A 共用任务入口；A valid 时优先 A（io_prefetch_req_ready=io_task_ready&~io_a_valid），prefetch 仅在 A 无效且 task_ready 时被接受，并以固定 opcode=4'h5、size=3'h6、off=0、alias=0、param={2'b0,needT} 合成任务，tag=prefetch tag[31:2]、set={prefetch tag[1:0],prefetch set[9:2]}、vaddr=prefetch vaddr、sourceId=prefetch source、cdpPfDepth=prefetch cdpPfDepth、reqSource=pfSource、corrupt=0、needHint=0，pfSource 为 8 或 9 时置 fromL2pft
    precondition: prefetch_req 按 valid/ready 驱动，A 与 prefetch 可能同拍有效；pfSource 编码与预取地址格式待合同确认
    observation: io_in_a_ready、io_prefetch_req_ready 与后续响应/hint/训练输出
    timing: 组合仲裁；接受沿为上升沿 valid&&ready；A 有效同拍时 prefetch 必须保持未被接受
    source: inputs/rtl/SinkA.sv#L42-L68
    basis: inferred
    next_action: 确认预取请求编码、优先级、地址折叠（见 OP-PF-TAG）和 fromL2pft 判据是否与微架构合同一致
  - id: FC-C-ACCEPT
    statement: C 通道请求在 io_in_c_valid && io_in_c_ready 的上升沿被接受并进入 4 项任务缓冲（每项含 2 拍数据缓冲，r_beats1=opcode[0]&~size_decode[5]、r_counter/last 控制多拍）；opcode==3'h5 且 last 时写 releaseBuf，refillBufWrite 为寄存有效；respInfo denied/corrupt 由 opcode 与 corrupt 组合生成（opcode 4/6 为 denied，5/7 为 corrupt）
    precondition: C 通道合法驱动，reset 已释放；C 的 opcode/param/size 编码与多拍规则待合同确认
    observation: io_in_c_ready 与 C 握手沿，以及后续 D/CHI/refill/release 缓冲写入与响应
    timing: 握手沿接受；数据拍按 r_counter 计数，last 为末拍；内部写使能须与接受事件对应
    source: inputs/rtl/SinkC.sv#L248-L252；inputs/rtl/SinkC.sv#L589-L597；inputs/rtl/SinkC.sv#L967-L1010；inputs/rtl/SinkC.sv#L3102-L3126
    basis: inferred
    next_action: 取得 C 通道合同，确认 opcode/param 处理、数据/字节使能与 refill/release 缓冲写入口语义
  - id: FC-B-RESP
    statement: B 通道由 MSHRCtl 内 SourceB 驱动；4 项 probe 槽（probes_0..3）在收到匹配 grantStatus（set/tag）后置 rdy 并经 4 路仲裁输出，B 在 io_in_b_valid && io_in_b_ready 握手沿交付；opcode/param 来自 probe 任务，address={2'h0,tag,set,6'h0}，data={253'h0,alias[1:0],1'h0}，每笔 probe 恰好交付一次
    precondition: 存在已发出且已获 grant 的 probe 任务，B 通道按 ready/valid 消费；probe 响应数据语义待合同确认
    observation: io_in_b_valid、io_in_b_bits_* 与 io_in_b_ready 握手沿
    timing: 仅在 B 握手沿消费；probe 槽满（4 项）时反压 task 入口；允许对端背压
    source: inputs/rtl/SourceB.sv#L151-L205；inputs/rtl/SourceB.sv#L487-L490；inputs/rtl/MSHRCtl.sv#L11439
    basis: inferred
    next_action: 确认 B 通道触发条件、probe 数据字段（data 仅含 alias）与顺序约束，建立独立期望（见 OP-B-DATA）
  - id: FC-D-RESP
    statement: D 通道由 GrantBuffer 驱动，d_valid=grantBufValid|grantQueue_deq_valid；响应 opcode/param/source/denied/echo_isKeyword/data/corrupt 来自 grant 任务与 grant 队列，sink=grantid 对应 16 项 inflightGrant；每笔已接受请求恰好返回一次，不向错误 source/sink 返回
    precondition: 已接受请求并具备完成条件（命中或 refill 完成），D 通道按 ready/valid 消费
    observation: io_in_d_valid、io_in_d_bits_* 与 io_in_d_ready 握手沿
    timing: 仅在 D 握手沿消费；延迟允许背压，完成义务须在有界窗口内结清
    source: inputs/rtl/GrantBuffer.sv#L239-L286；inputs/rtl/GrantBuffer.sv#L467-L562；inputs/rtl/GrantBuffer.sv#L986-L1000
    basis: inferred
    next_action: 取得 TileLink/D 通道合同确认 denied、corrupt、echo_isKeyword、sink 与顺序/完成规则
  - id: FC-E-ACK
    statement: io_in_e_valid 有效时仅以 io_in_e_bits_sink[3:0] 匹配 16 项 inflightGrant 中对应项并清零其 valid，sink[7:4] 未参与解码；E 不产生新的 L1 响应；未匹配 sink 或重复 GrantAck 的影响待确认
    precondition: 存在已发出且等待 GrantAck 的响应
    observation: io_in_e_valid/sink 与后续 grant/response 行为
    timing: 在 E 有效沿记账（组合匹配、上升沿清零）；与 D 响应和 probe 序列的关系待确认
    source: inputs/rtl/GrantBuffer.sv#L467-L562
    basis: inferred
    next_action: 确认 E 通道 sink 编码（8-bit 中高 4 位语义）、匹配规则与乱序/重复 GrantAck 的处理（见 OP-E-SINK）
  - id: FC-HIT
    statement: 命中时按 opcode/param 完成数据读写与 meta 更新（dirty/state/clients/alias/prefetch/prefetchSrc/accessed/tagErr/dataErr/cdpPfDepth），D/CHI 响应数据与存储内容一致；不得破坏未访问 way。目录侧为 8 way x 1024 set 的 tag（每 way 37-bit，30-bit tag+7-bit ECC）/meta（每 way 16-bit 字段）/replacer（16-bit，2-bit/way）/origin bit（8-bit）阵列，数据侧为 2 bank x 4 个 4096x137 阵列（512-bit 数据+ECC，内部 548-bit）
    precondition: 目标 line 位于 Directory tag 阵列且命中，阵列状态已由合法流量建立；冷启动未初始化内容不作为确定期望
    observation: Directory/DataStorage 端口行为（查找 s2/s3 流水、metaWReq/tagWReq、replResp）与最终 D/B/CHI 输出；必要时在确认后使用层次观察
    timing: Directory 读请求在 s2/s3 两拍后出 tag/meta；写回与响应时序待合同确认；响应须满足有界完成
    source: inputs/rtl/Directory.sv#L994-L1000；inputs/rtl/Directory.sv#L1441-L1447；inputs/rtl/Directory.sv#L2034-L2069；inputs/rtl/SplittedSRAM_3.sv#L46-L85；inputs/rtl/DataStorage.sv#L307-L339
    basis: open
    next_action: 需要 coupledL2 一致性状态机与目录/数据阵列合同，确认 meta 状态转移、写回时机、ECC 语义与合法观察点
  - id: FC-MISS-MERGE
    statement: 缺失时在 16 项 MSHR（MSHRCtl 内 mshrs_0..15 + MSHRSelector）中分配或合并同一 line 的请求；无空闲 MSHR 时背压而不静默丢弃，合并请求在 refill 后按身份获得响应；MSHRCtl 向 SinkC/Directory/RXSNP/TXREQ 等分发内部 io_msInfo_0..15（valid/channel/set/way/reqTag/blockRefill 等），该总线不是顶层端口
    precondition: Directory 查找未命中，MSHR 有空闲或已存在同 line 事务；MSHR 分配与合并规则待合同确认
    observation: 经确认的层次观察（MSHRCtl/MSHR 状态、msInfo 总线）与最终 D/CHI 输出、背压
    timing: MSHR 分配/合并/释放时序与同一 line 的 hazard 处理待确认
    source: inputs/rtl/MSHRCtl.sv#L3230-L3713；inputs/rtl/MSHRCtl.sv#L11021；inputs/rtl/SinkC.sv#L173-L236
    basis: open
    next_action: 需 MSHR 管理合同确认分配策略、合并条件、同 line 排序、无空闲时行为与释放边界
  - id: FC-REFILL
    statement: 收到 RX 数据/响应后写入 refill 缓冲（MSHRBuffer）并回填目录/数据阵列，向所有合并请求方返回完整响应；RXDAT 以 dataID==0 为 first、dataID==2 为 last，refillBufWrite_valid=rx_dat_valid 且 beatMask={last,first}；io_dataRefill_valid/latency 由 MSHRCtl 对 16 个 MSHR 的 dataRefill 做 OR 与优先级选择
    precondition: 缺失事务已通过 TX 发出并收到对应 RXDAT/RXRSP
    observation: RX 输入握手（无 ready）、refill 缓冲写入、最终 D/B 响应与 io_dataRefill 输出
    timing: 回填完成与响应发出的先后、latency 计数定义待确认
    source: inputs/rtl/MSHRCtl.sv#L14100-L14114；inputs/rtl/RXDAT.sv#L31-L33；inputs/rtl/RXDAT.sv#L77-L80；inputs/rtl/MSHRBuffer.sv
    basis: open
    next_action: 需 refill 协议与 latency 定义，确认多拍数据/字节使能/poison 与回填完成条件
  - id: FC-RELEASE
    statement: 替换或 release 时把需要写回的数据经 release 缓冲（MSHRBuffer_1）和 TXDAT 发出，更新 replacer/way 状态，不复用尚未完成写回的 line；SinkC 仅在 opcode==3'h5 且 last 时写 releaseBuf，数据为 {c_data, probeAckDataBuf}
    precondition: 替换/释放流程被触发且目标 line 处于需要写回状态
    observation: TXDAT 输出、replacer 更新、后续命中/替换行为
    timing: 写回与 way 复用的先后约束待确认
    source: inputs/rtl/SinkC.sv#L3118-L3119；inputs/rtl/MSHRBuffer_1.sv；inputs/rtl/TXDAT.sv
    basis: open
    next_action: 需替换策略与 release/writeback 合同，确认选择算法、写回完成判据与 way 释放时机
  - id: FC-TX-REQ
    statement: 出站请求经 16 项 TXREQ 队列和 io_out_tx_req_valid/ready 握手交付；pipeReq 优先于 mshrReq（mshrReq_ready=~pipeReq_valid&~inflight[4]），addr={deq_addr[45:6],2'h00,deq_addr[5:0]}（Slice 内 sliceId=2'h0），qos/txnID/NID/opcode/attr/order/pCrdType/tagOp/trace/MPAM/rsvdc 等字段按内部请求生成，背压时不丢包、不重复
    precondition: 存在待发出的缺失/写回/维护请求，TXREQ 按 ready/valid 驱动；CHI 字段编码与队列深度待合同确认
    observation: io_out_tx_req_valid、io_out_tx_req_bits_* 与 io_out_tx_req_ready 握手沿
    timing: 仅在握手沿计为交付；允许 CHI 对端背压；队列满与 inflight 满时反压内部入口
    source: inputs/rtl/TXREQ.sv#L103-L176；inputs/rtl/Slice.sv#L2875-L2877
    basis: inferred
    next_action: 取得 CHI 协议与字段编码表，确认 opcode/order/attr/txnID 生成规则、sliceId 插入与保序义务
  - id: FC-TX-RSP-DAT
    statement: TXRSP 与 TXDAT 各经 16 项队列（Queue16_CHIRSP/Queue16_DSBeat）按 ready/valid 握手交付，tgtID/txnID/dbID/dataSource/dataID/traceTag/be/data/dataCheck/poison 等字段与事务身份和内部状态对应，响应与数据身份一致且不重复；TXRSP 另受 pipeStatusVec 在途计数约束
    precondition: 存在需要发送的 CHI 响应或数据写回
    observation: io_out_tx_rsp_* 与 io_out_tx_dat_* 的握手沿和字段
    timing: 握手沿交付；多拍数据与响应的相对时序待确认
    source: inputs/rtl/TXRSP.sv#L2-L54；inputs/rtl/TXDAT.sv#L46-L70；inputs/rtl/Queue16_CHIRSP.sv；inputs/rtl/Queue16_DSBeat.sv
    basis: inferred
    next_action: 取得 CHI 响应/数据通道合同，确认字段映射、poison/dataCheck 语义与多拍顺序
  - id: FC-PCRD
    statement: 16 路 pCrd 查询与 16 个 MSHR 一一对应（MSHRCtl 内 mshrs_k 驱动 io_pCrd_k_query_valid/bits_pCrdType[3:0]/bits_srcID[10:0] 并接收 io_pCrd_k_grant）；在 valid/grant 协议下 credit 消耗与 grant 回流守恒，不超额使用、不丢失 grant；查询类型与 srcID 与待发请求对应
    precondition: 使用 pCrd 的事务发出，对端按 grant 回流；credit 规则待合同确认
    observation: io_pCrd_0..15_query_valid/bits_* 与 io_pCrd_k_grant
    timing: 查询与 grant 的时序/是否可流水待确认
    source: inputs/rtl/MSHRCtl.sv#L3689-L3713；inputs/rtl/MSHRCtl.sv#L11017-L11020
    basis: inferred
    next_action: 取得 CHI pCrd credit 合同，确认 pCrdType 编码、每事务消耗数、grant 对应与超时/重试规则
  - id: FC-RX-SNP
    statement: RXSNP 请求经队列在 valid/ready 下被接受（io_out_rx_snp_ready 为输出），按 srcID/txnID/fwdNID/fwdTxnID/opcode/addr/ns/doNotGoToSD/retToSrc 处理并产生所需的转发或响应；addr[44:0] 映射 tag=addr[44:15]、set=addr[14:5]、off={addr[2:0],3'h0}，addr[4:3] 未使用；内部以 msInfo 的 set/reqTag 匹配在途项生成 snpHitRelease 等掩码
    precondition: 远端按 CHI 发出合法 snoop 帧，且目标 line 状态允许处理；地址对齐与 opcode 编码待合同确认
    observation: io_out_rx_snp_* 握手沿、后续 TXRSP/TXDAT 与 L1 响应
    timing: snoop 到响应的时序与 retToSrc 义务待确认
    source: inputs/rtl/RXSNP.sv#L853-L855；inputs/rtl/RXSNP.sv#L1173-L1198；inputs/rtl/Queue2_CHISNP.sv
    basis: open
    next_action: 需 CHI snoop 协议合同，确认各类 snoop 的响应义务、转发路径、retToSrc、地址对齐与并发 snoop 处理
  - id: FC-RX-RSP
    statement: RXRSP 为无 ready 的 valid-only 输入（DUT 不能反压），按 txnID[7:0] 作为 mshrId、opcode/respErr/resp/dbID/pCrdType/traceTag 与 srcID 更新在途 MSHR，并经协议路径转发或结束；respErr/resp 传播到最终响应
    precondition: 存在与响应身份匹配的在途事务，RXRSP 合法驱动且不超出 DUT 无 ready 通道的接受能力
    observation: io_out_rx_rsp_* 输入事件、最终 D/B 响应与错误标志
    timing: 响应匹配、重试与完成时序待确认；无 ready 时的合法驱动约束待合同确认
    source: inputs/rtl/RXRSP.sv#L1-L32
    basis: open
    next_action: 需 CHI 响应/重试合同，确认 opcode/respErr 语义、txnID 到 mshrId 的映射、身份匹配和未匹配响应的处理
  - id: FC-RX-DAT
    statement: RXDAT 为无 ready 的 valid-only 输入（DUT 不能反压），按 txnID[7:0] 作为 mshrId、dataID 区分拍（first=dataID==0、last=dataID==2，io_in_valid=(first|last)&valid），把 256-bit 数据拍经 refillBufWrite（beatMask={last,first}）写入对应 refill 缓冲；corrupt 由 respErr==2/3、逐字节 dataCheck 校验或 poison 组合生成
    precondition: 存在等待数据的在途事务，远端按 CHI 发送数据拍且不超出无 ready 通道的接受能力
    observation: io_out_rx_dat_* 输入事件与后续回填/响应结果
    timing: 多拍数据顺序、dataID/be 组合与完成判据待确认
    source: inputs/rtl/RXDAT.sv#L31-L80
    basis: inferred
    next_action: 取得 CHI 数据通道合同，确认拍序（dataID 0/2 与中间拍）、be/dataID、dataCheck 与 poison 传播规则
  - id: FC-L1HINT
    statement: io_l1Hint_valid 仅与 io_l1Hint_ready 握手时交付一次；hint 由 CustomL1Hint 从 channel[0] 且 opcode 为 1/4/5/8 的任务（含 mergeA 的 opcode 4/5 路径与 sinkC hint）产生，经 2 项 s1Queue、16 项 hintQueue 与 3 路仲裁入队，retry_s2 时抑制；输出 sourceId=内部 source-8'h40，isKeyword/hasData 来自队列项，isDcache=(source[7:6]==2'b01 && source[5:0]<6'h24)
    precondition: 产生 hint 的请求/响应事件发生，L1 按 ready 消费；hint 编码与队列规则待合同确认
    observation: io_l1Hint_valid/ready 与 sourceId/isKeyword/hasData/isDcache
    timing: hint 相对原事务的延迟与队列满/retry 时的合并或丢弃规则待确认
    source: inputs/rtl/CustomL1Hint.sv#L96-L149；inputs/rtl/CustomL1Hint.sv#L173-L238；inputs/rtl/MainPipe_1.sv#L2969-L3001
    basis: inferred
    next_action: 确认 L1 hint 合同：哪些事件产生 hint、队列合并/丢弃规则、sourceId 偏移与字段编码、延迟
  - id: FC-PF-TRAIN
    statement: io_prefetch_train_valid=is_other_train|is_cdp_train，字段 tag={2'h0,task_s3_bits_tag}/set/needT/source/vaddr/hit/prefetched/pfsource/reqsource/evict*/cdp 标志来自 MainPipe_1 的 s3/s5 训练逻辑；io_cdp_triggers_valid=is_hit_trigger_s5|is_refill_trigger_s5，data 取 hit 时的 out_data_s5 或 refill 时的 refill_trigger_data_s5
    precondition: 发生预取训练或 CDP 触发事件；训练/触发事件定义待合同确认
    observation: io_prefetch_train_* 与 io_cdp_triggers_* 输出
    timing: 训练/触发相对请求的时机与保持条件待确认（均无 ready）
    source: inputs/rtl/MainPipe_1.sv#L4415-L4447；inputs/rtl/MainPipe_1.sv#L2153-L2184
    basis: open
    next_action: 需预取训练与 CDP 合同，确认事件定义、字段语义、触发条件与输出时序
  - id: FC-PF-RESP
    statement: io_prefetch_resp_valid/ready 是独立的预取响应握手通道：GrantBuffer 内 10 项 pftRespQueue 在 io_d_task_valid 且 task_opcode==4'h2 且 task_fromL2pft 为真时入队，仅在 io_prefetch_resp_valid && io_prefetch_resp_ready 的上升沿出队交付一次；opcode==2 且非 mergeA 的预取响应不进入 D 通道 grantQueue（grantQueue_io_enq_valid 排除该组合），其队列计数与 pipeStatusVec 在途计数合计 >9（或 >8 的对应分支）时阻塞 sink 请求入口
    precondition: 存在经 prefetch_req 接受并完成、pfSource∈{8,9} 置 fromL2pft 的预取请求；预取器按 valid/ready 消费 prefetch_resp
    observation: io_prefetch_resp_valid 与 io_prefetch_resp_ready 的握手沿及次数，并对照对应 D 任务（opcode=2、fromL2pft）是否被 D 通道错误交付
    timing: 入队发生在 D 任务生成沿，出队仅在 prefetch_resp 握手沿；允许对端背压，队列满时由上游准入阻塞
    source: inputs/rtl/GrantBuffer.sv#L318-L319；inputs/rtl/GrantBuffer.sv#L976-L985；inputs/rtl/GrantBuffer.sv#L1009-L1019；inputs/rtl/GrantBuffer.sv#L1097-L1100；inputs/rtl/Slice.sv#L2743-L2744
    basis: inferred
    next_action: 确认 prefetch_resp 协议：每笔预取响应的交付次数、与 D 通道的关系（是否完全不重复交付）、入队判据（opcode=2 & fromL2pft）与队列占用对 A/B/C 入口的背压语义
  - id: FC-STATUS-PERF
    statement: io_error_valid 为主管线 error_valid 的单级打拍（异步复位为 0），io_error_bits_valid/address 为单级打拍但无复位，address={task tag[29:0],set[9:0],off[5:0]}（46-bit）；io_dataRefill_valid/latency 来自 MSHRCtl 对 16 个 MSHR 的 OR 与优先级选择；io_l2Miss=16 个 MSHR 中任一 status_valid&channel[0]&reqSource∈{2,3}；io_perf_0/1/3 来自 MSHRCtl、io_perf_4..16 来自 MainPipe_1（无 io_perf_2），每路在内部已有 2 级打拍，顶层再加 2 级（共 4 拍延迟）
    precondition: 对应事件发生且 reset 已释放；perf 事件定义与采样窗口待合同确认
    observation: 顶层 io_error*、io_dataRefill*、io_l2Miss 与 io_perf_* 输出相对内部事件的拍关系
    timing: perf 顶层两级寄存器（内部两级共 4 拍）；error_valid 复位清零、error_bits 不复位；其余延迟待确认
    source: inputs/rtl/MSHRCtl.sv#L14115-L14166；inputs/rtl/MainPipe_1.sv#L2155-L2183；inputs/rtl/MainPipe_1.sv#L4442-L4444；inputs/rtl/Slice.sv#L2143-L2187；inputs/rtl/Slice.sv#L10630-L10648
    basis: inferred
    next_action: 确认 perf 事件定义、采样窗口、l2Miss 与 error 触发条件及输出延迟合同（见 OP-ERR-ADDR、OP-PERF）
  - id: FC-RESET
    statement: reset 为顶层输入，在 53/87 个 RTL 文件中以异步高有效实现并分发到全部子模块；Slice 顶层仅 io_error_valid_REG 与 mainPipe_io_releaseBufResp_s3_valid_REG 复位为 0，L2Slice 内部请求寄存器（arrayReg/reqReg/allReg/wenReg/beReg/addrReg/dataInReg/renReg/addrRdReg）复位为 0，Directory/DataStorage/GrantBuffer/MSHRCtl/MSHR/MainPipe_1/SinkC/SourceB 等的 valid/流水/队列控制寄存器均有异步复位；SRAM 存储阵列（array_*.sv、ram_*.sv、sram_array_*.sv）无复位；复位释放后新事务可正常处理；在途请求/MSHR/缓存状态的取消边界尚未确定
    precondition: reset 有效并在业务流量前后施加；复位脉宽与释放沿待合同确认
    observation: reset 沿前后输出、可复位寄存器（如 L2Slice 内部寄存器、io_error_valid_REG）与复位后新事务响应
    timing: reset 为异步高有效（always @(posedge clock or posedge reset)）；释放沿与在途取消时机待确认
    source: inputs/rtl/Slice.sv#L2143-L2152；inputs/rtl/L2Slice.sv#L111-L144；inputs/rtl/Directory.sv#L1441-L1447；inputs/rtl/DataStorage.sv#L307-L321
    basis: open
    next_action: 向设计 owner 确认复位类型、生效/释放沿、在途请求与 MSHR 处理、缓存/阵列初值及复位后不变量
  - id: FC-BIST
    statement: 外部 bore 时钟控制信号按实例透传到 18 组 SRAM；L2Slice mbistPl 在 mbist_all 或 mbist_array∈0x11..0x22 时置 activated，并把请求/地址/数据分发到 pipeline_0（array 0x11..0x1A，arrayReg[4:0]、addr[9:0]/addr_rd[9:0] 截断）或 pipeline_1（0x1B..0x22，保留 6-bit array、13-bit addr、137-bit indata/be[0]）；mbist_ack=reqReg&(ack0|ack1)，outdata 为 pipelineDataOutReg（仅 activated 时更新、无复位）；reset 清零 mbist 控制寄存器
    precondition: 外部 DFT/BIST 环境驱动 boreChildrenBd_bore_* 与 sigFromSrams_*，时钟/复位合法；array 编号映射与 bore 协议待合同确认
    observation: boreChildrenBd_bore_ack/outdata、内部 childBd_* 与子 SRAM bore 端口；需确认后层次观察
    timing: 选通/打拍与 ack 回传时序以 RTL 两级流水为准，完整 BIST 序列待确认
    source: inputs/rtl/L2Slice.sv#L84-L215；inputs/rtl/Slice.sv#L10593-L10629
    basis: open
    next_action: 取得 DFT/MBIST 合同与 array 编号映射，确认 bore 协议、脉宽/握手、pipeline_0 截断与 MBIST 数据比对判据
checkpoints:
  - id: CK-A-MAP
    requirement: FC-A-MAP
    stimulus: 合法 A 通道事务（覆盖不同 opcode/param/size/address/alias/sourceId/needHint/reqSource 组合）并施加 io_in_a_ready 背压
    observation: 在 io_in_a_valid && io_in_a_ready 的真实上升沿记录请求字段与后续响应对应的身份/地址
    comparison: 由独立输入历史与已确认的 TileLink/接口合同推导任务字段与响应，逐字段比较；未握手拍不得产生任务或响应副作用；每笔被接受请求须在队列深度加有界窗口内得到对应响应，窗口结束无响应或出现未接受请求的响应即判失败；未获合同前只记录候选期望
  - id: CK-PF-ARB
    requirement: FC-PF-ARB
    stimulus: 分别单独驱动 A、单独驱动 prefetch_req、以及同拍同时有效
    observation: io_in_a_ready 与 io_prefetch_req_ready 的握手沿及后续响应/hint
    comparison: 核对 A 优先、prefetch 合成字段（opcode/size/off/alias/param/fromL2pft）与接受次数，禁止未被接受却产生副作用
  - id: CK-C-ACCEPT
    requirement: FC-C-ACCEPT
    stimulus: 合法 C 通道请求（覆盖写数据/释放/响应等 opcode 与多拍 last 拍）并施加 io_in_c_ready 背压
    observation: 在 io_in_c_valid && io_in_c_ready 上升沿及后续数据拍记录握手、refill/release 缓冲写入事件与最终 D/CHI 输出
    comparison: 依据独立输入历史核对接受次数、数据/字节使能写入与响应义务，未被接受不产生写入；每笔已接受 C 请求在 4 项任务缓冲深度加有界窗口内产生对应写入/响应，窗口结束未结清即判失败
  - id: CK-B-RESP
    requirement: FC-B-RESP
    stimulus: 触发需要 B 响应的合法请求，覆盖 B ready 背压后恢复
    observation: io_in_b_valid && io_in_b_ready 握手沿上的 opcode/param/address/data 与对应请求身份
    comparison: 与独立期望比较字段和顺序，核对每笔恰好一次；在 4 项 probe 槽加有界窗口内结清全部已接受 probe，窗口结束无响应、重复或错身份响应即判失败；禁止提前/重复/错身份响应
  - id: CK-D-RESP
    requirement: FC-D-RESP
    stimulus: 合法读/写/原子等请求完成（含命中与 refill），覆盖 D ready 背压与 denied/corrupt 场景
    observation: io_in_d_valid && io_in_d_ready 握手沿的 opcode/param/source/sink/denied/echo_isKeyword/data/corrupt
    comparison: 与独立请求历史和一致性命中/回填结果逐字段比较，并核对无未响应请求与额外响应；在 16 项 grant 队列/inflightGrant 深度加有界窗口内每笔请求恰好返回一次，窗口结束未结清或出现重复/错 source/sink 即判失败
  - id: CK-E-ACK
    requirement: FC-E-ACK
    stimulus: 在已发出需 GrantAck 的响应后按 sink 驱动 E 通道（含背压/延迟）
    observation: E 有效沿与后续 grant/响应行为
    comparison: 核对对应 grant 状态被释放且不产生新响应、不误释放其他 sink；规则未确认处保留候选
  - id: CK-HIT
    requirement: FC-HIT
    stimulus: 先以合法写请求建立指定 line 的已知数据与 meta，再发起同地址读/写/原子及相邻 way 操作
    observation: 独立输入历史推导的命中数据、meta 状态与 D/CHI 输出（必要时确认后的层次观察）
    comparison: 由独立参考模型给出数据与 meta 期望，逐字段比较；禁止以读取 DUT 内部值作为期望，未经确认的 meta 转移不计通过
  - id: CK-MISS-MERGE
    requirement: FC-MISS-MERGE
    stimulus: 冷启动未命中、同 line 连续多请求合并、占满 16 MSHR 后继续请求
    observation: MSHR 分配/合并/背压行为与各请求最终响应
    comparison: 核对每笔请求获且仅获一次响应、无静默丢弃、合并不重复取数；无空闲时的背压/拒绝判据待合同确认
  - id: CK-REFILL
    requirement: FC-REFILL
    stimulus: 对缺失事务按 CHI 驱动合法 RXDAT/RXRSP 回填（含多拍/partial be/poison 场景待合同确认）
    observation: refill 缓冲写入、目录/数据更新、最终 D/B 响应与 io_dataRefill
    comparison: 由独立内存模型提供数据期望，核对回填后数据、响应字段与 dataRefill 事件/延迟；poison/corrupt 传播按合同比较
  - id: CK-RELEASE
    requirement: FC-RELEASE
    stimulus: 建立脏 line 后触发替换/释放，覆盖写回完成前后新的访问
    observation: TXDAT 写回内容、replacer/way 状态与后续访问结果
    comparison: 核对写回数据与独立脏数据一致、写回完成前不复用 way、replacer 更新符合已确认策略；策略未确认处只作候选
  - id: CK-TX-REQ
    requirement: FC-TX-REQ
    stimulus: 产生缺失/写回/维护请求，覆盖 io_out_tx_req_ready 背压与多请求并发
    observation: io_out_tx_req_valid && io_out_tx_req_ready 握手沿的 opcode/addr/attr/txnID/NID/order/pCrdType 等字段，以及背压期间 valid 与字段保持稳定
    comparison: 依据独立事务与 CHI 编码合同核对字段、次数与顺序，背压期间保持有效数据稳定；在 16 项 TXREQ 队列深度加有界窗口内每笔待发请求恰好交付一次，窗口结束未交付或重复交付即判失败；编码未确认前只记录候选
  - id: CK-TX-RSP-DAT
    requirement: FC-TX-RSP-DAT
    stimulus: 触发 TXRSP 响应与 TXDAT 数据写回/转发，覆盖 ready 背压与多拍数据
    observation: io_out_tx_rsp_valid && io_out_tx_rsp_ready 与 io_out_tx_dat_valid && io_out_tx_dat_ready 握手沿的 tgtID/txnID/dbID/dataSource/dataID/be/data/poison 等字段
    comparison: 对照独立事务身份与数据期望逐字段比较，核对响应与数据身份一致、无重复/丢失、多拍顺序符合合同；在 16 项队列深度加有界窗口内全部已接受事务的响应与数据拍恰好交付一次，窗口结束未结清即判失败
  - id: CK-PCRD
    requirement: FC-PCRD
    stimulus: 并发使用多类 pCrd 事务，覆盖 grant 立即/延迟回流与 16 路同时查询
    observation: io_pCrd_0..15 的 query_valid/bits_* 与 grant 握手
    comparison: 由独立 credit 账本核对每路查询与 grant 配对、类型/srcID 正确、不超额不泄漏；credit 规则待合同确认
  - id: CK-RX-SNP
    requirement: FC-RX-SNP
    stimulus: 按 CHI 驱动各类合法 snoop（含 retToSrc/doNotGoToSD 及与本地请求并发）
    observation: RXSNP 握手沿与后续转发/响应
    comparison: 由独立一致性模型给出 snoop 响应义务与数据期望，核对响应、转发路径与并发处理；snoop 语义待合同确认
  - id: CK-RX-RSP
    requirement: FC-RX-RSP
    stimulus: 对在途事务驱动匹配/不匹配的合法 RXRSP 与不同 respErr（含背压）
    observation: RXRSP 握手、事务状态变化与最终 D/B 响应
    comparison: 核对身份匹配、错误传播与结束条件，未匹配响应不破坏在途事务；规则未确认处保留候选
  - id: CK-RX-DAT
    requirement: FC-RX-DAT
    stimulus: 对在途事务驱动多拍合法 RXDAT（含不同 dataID/be 与 poison 组合）
    observation: RXDAT 握手、refill 缓冲写入与最终响应数据
    comparison: 按独立内存模型比对写入数据/字节使能、poison 传播与完成判据；多拍与 dataCheck 规则待确认
  - id: CK-L1HINT
    requirement: FC-L1HINT
    stimulus: 触发带 hint 语义的请求/响应（含 l1Hint ready 背压）
    observation: io_l1Hint_valid/ready 与 sourceId/isKeyword/hasData/isDcache
    comparison: 核对仅在握手时交付一次且字段与事件对应；hint 触发/合并规则待合同确认
  - id: CK-PF-TRAIN
    requirement: FC-PF-TRAIN
    stimulus: 触发预取训练与 CDP 相关事件（含命中/缺失/不同 pfSource）
    observation: io_prefetch_train_* 与 io_cdp_triggers_* 字段
    comparison: 按独立预取训练合同比对字段与事件对应；当前仅记录候选事件映射
  - id: CK-PF-RESP
    requirement: FC-PF-RESP
    stimulus: 经 prefetch_req 发起 pfSource∈{8,9}（fromL2pft）与 pfSource∉{8,9} 的预取请求，分别覆盖 prefetch_resp_ready 背压与恢复，并同时发起普通 A 请求作对照
    observation: io_prefetch_resp_valid 与 io_prefetch_resp_ready 的握手沿及次数；对照同拍 io_in_d_valid/io_in_d_bits_opcode/source 是否误交付 opcode=2 且 fromL2pft 的预取响应
    comparison: 由独立输入历史核对每笔 fromL2pft 预取请求恰好在 prefetch_resp 握手沿交付一次、非 fromL2pft 请求不进入该通道、D 通道不重复交付；在队列深度 10 加有界窗口内未交付即判丢失；队列占用导致 sink 入口背压时不得静默丢弃已接受请求；规则未确认处保留候选
  - id: CK-STATUS-PERF
    requirement: FC-STATUS-PERF
    stimulus: 制造错误、dataRefill、l2Miss 与 perf 计数的已知事件序列
    observation: io_error_valid/bits_valid/address、io_dataRefill_valid/latency、io_l2Miss 与 io_perf_* 相对事件的拍延迟
    comparison: 核对寄存器打拍关系（perf 两级延迟、error reset 清零）与事件计数；事件定义待合同确认
  - id: CK-RESET
    requirement: FC-RESET
    stimulus: 在空载与有在途请求/MSHR 时施加并释放 reset，随后发起新事务
    observation: reset 沿前后可复位寄存器、outputs 与复位后新事务
    comparison: 仅对 RTL 明确可复位的寄存器核对初值；在途取消与阵列初值待设计确认前不得计为通过
  - id: CK-BIST
    requirement: FC-BIST
    stimulus: 按候选协议驱动 boreChildrenBd_bore_* 及 sigFromSrams_*，覆盖 array 命中 0x11..0x22 与非选通值
    observation: boreChildrenBd_bore_ack/outdata、子管线 childBd_* 与 SRAM bore 端口
    comparison: 核对选通条件、管道打拍与 ack/outdata 关系；完整 BIST 数据比对与 array 映射待 DFT 合同确认
```

## 观察点精度与未证明义务

按 observation-precision 方法，逐项对照“语义宽度—源码读写者—实际导出端口”。下表 ID
与需求/观察引用一致；`留下` 表示正确性尚未建立，不是已确认缺陷。

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OP-ADDR-76 | L1 地址到任务/CHI 地址映射 | L1 address[47:0]；任务 set[9:0]=addr[17:8]、tag[29:0]=addr[47:18]、off[5:0]=addr[5:0]；CHI TX addr={2'h0,tag,set,6'h0} 且 sliceId=2'h0 | L1 A/C 输入与 CHI TXREQ addr[47:0]、error_bits_address[45:0] | 协议要求完整 48-bit 地址一致或对齐语义 | 留下 | 取得 TileLink/CHI 地址映射合同，确认 address[7:6] 与 [47:46] 的合法值/含义 | 协议合同（缺） | 无法断言地址往返一致与 aliasing；需用合法对齐激励 |
| OP-SNP-ADDR | CHI snoop 地址映射 | addr[44:0]；tag=addr[44:15]、set=addr[14:5]、off={addr[2:0],3'h0} | io_out_rx_snp_bits_addr[44:0] | CHI snoop 地址对齐与位段 | 留下 | 取得 CHI snoop 地址格式合同，确认 addr[4:3] 与低 3 位对齐 | CHI 协议合同（缺） | 不能把任意 45-bit 地址当作合法 snoop 激励 |
| OP-E-SINK | E 通道 sink 编码 | L1 E sink[7:0]；GrantBuffer 仅解码 sink[3:0] 到 16 项 inflightGrant | io_in_e_bits_sink[7:0] | L1 需要 8-bit sink 完整语义 | 留下 | 取得 TileLink E/GrantAck 合同，确认 sink[7:4] 语义与是否必须为 0 | 协议合同（缺） | sink[7:4] 非零时行为未证明，不能作为 PASS |
| OP-B-DATA | B 通道数据字段 | SourceB 仅输出 {253'h0, alias[1:0], 1'h0} | io_in_b_bits_data[255:0] | probe 响应是否需要数据 | 留下 | 取得 probe/B 通道合同，确认 data 字段语义 | 协议合同（缺） | B data 高 253 位恒 0，不能声称支持完整数据响应 |
| OP-PF-TAG | 预取 tag/set 折叠 | prefetch tag[31:0]+set[9:0] → task tag=tag[31:2]、set={tag[1:0],set[9:2]} | io_prefetch_req_bits_tag/set 与后续地址输出 | 预取地址格式合同 | 留下 | 取得预取接口合同，确认 tag[1:0] 与 set 低位折叠语义 | 微架构/预取合同（缺） | 预取地址期望不能仅按直觉拼接 |
| OP-ERR-ADDR | error 地址宽度 | error_bits_address[45:0]={tag[29:0],set[9:0],off[5:0]}；L1 地址为 48-bit | io_error_bits_address[45:0] | 错误上报需要定位完整地址 | 留下 | 确认 error address 编码与是否合法要求 address[7:6]=0 | 接口合同（缺） | 46-bit 输出不含 address[7:6]，不能推断完整 48-bit 地址 |
| OP-BIST-PIPE0 | MBIST pipeline_0 截断 | pipeline_0 array[4:0]、addr[9:0]、addr_rd[9:0]；pipeline_1 保留 array[5:0]、addr[12:0]、137-bit indata | boreChildrenBd_bore_* 与内部 childBd_* | 完整 SRAM 地址/array 覆盖 | 留下 | 取得 DFT/MBIST 合同确认 array 0x11..0x1A 只寻址 10-bit addr 的合法性 | DFT 合同（缺） | 高地址位在 pipeline_0 被截断，BIST 覆盖结论未建立 |
| OP-INTERNAL-STATE | 内部状态 | Directory/DataStorage 阵列、MSHRCtl/MSHR、refill/release buffer、RequestArb/Buffer、MainPipe_1 中间流水 | 无直接导出端口 | 内部状态正确性 | 留下 | 建立独立参考模型；或经确认的层次探针（仅诊断，不作 expected） | 本层验证环境（待建） | 黑盒只能经 D/B/CHI/统计间接观察，错误归因需跨拍身份对账 |
| OP-PERF | perf/error 拍关系 | 顶层 perf 2 级 + MSHRCtl/MainPipe_1 内部 2 级；error_valid 有复位、error_bits 无复位；无 perf_2 | io_perf_0/1/3..16_value、io_error_* | 性能计数与错误事件时序 | 留下 | 确认 perf 事件定义、采样窗口与 error 配对语义 | 微架构合同（缺） | 事件与输出存在多拍延迟，不能按同拍对齐比较 |

## 可观察性与剩余范围

顶层可完整观察的端口包括：L1 A/B/C/D/E 通道、`l1Hint`、`prefetch_train`、`prefetch_req`、
`prefetch_resp_valid/ready`、`dataRefill`、`error`、`l2Miss`、CHI TXREQ/TXRSP/TXDAT、CHI
RXSNP/RXRSP/RXDAT、16 路 pCrd、`cdp_triggers`、`perf_0/1/3..16`、外部 SRAM bore 控制与
`boreChildrenBd_bore_*`。内部 `SinkA/SinkC`、`Directory`/`DataStorage` 阵列、`MSHRCtl`
（16 MSHR）、`RequestArb`/`RequestBuffer`、`MainPipe_1`、refill/release buffer 与顶层
`L2Slice mbistPl` 不在导出端口，不能直接作为黑盒观测点；若后续确认允许层次探针，只用于
诊断，不得替代输出端口比较，且不得用 DUT 内部值构造独立期望。观察点精度与未证明义务见
`OP-*` 表；其中 OP-ADDR-76、OP-SNP-ADDR、OP-E-SINK、OP-B-DATA、OP-PF-TAG、OP-ERR-ADDR、
OP-BIST-PIPE0、OP-PERF 均受限于缺失的协议/微架构合同。

当前无法独立证明或尚未确认的范围：
- 所有要求的独立 expected：仅 RTL 推导，无协议/微架构文档。
- 目录一致性状态机、MSHR 合并与替换策略、CHI opcode/字段编码与 credit 语义、snoop/重试
  规则、预取训练/hint 语义、复位在途取消与阵列初值、DFT/MBIST 完整行为。
- 上电时 SRAM 内容未初始化（`array_*.sv`/`ram_*.sv`/`sram_array_*.sv` 无复位），冷启动
  命中结果不可作为确定期望。
- `io_perf_2_value` 端口不存在、顶层 `io_error_bits_*` 为无复位打拍寄存器；其与
  `io_error_valid` 的配对含义需确认（见 OP-PERF）。
- 内部语义宽于或不同于导出端口：`io_in_e_bits_sink` 仅低 4 位解码、B data 仅含 alias、
  `io_out_rx_snp_bits_addr[44:0]` 与 48-bit 地址的映射、error 地址 46-bit 裁剪，均需合同关闭。

## 主要风险

1. **无独立规格依据**：`derive` 模式下所有行为均为 `inferred`/`open`，若后续误把 RTL 推导
   当作 oracle，会把实现缺陷塑造成“正确行为”；必须保留 basis 并在报告中披露。
2. **规模与覆盖压力**：87 文件、70,052 行、16 MSHR、18 组 SRAM bore、宽数据/地址总线与多种
   背压/并发组合，行 99%/分支 99%/toggle 90% 的零命中点会很多；需以合法激励与精确 selector
   复核，区分缺需求、缺用例、缺观察与不适用。
3. **内部状态不可直接观察**：阵列、MSHR、重复请求合并、替换与 snoop 的中间状态只能经输出
   间接推断；错误归因需要独立参考模型、跨拍身份对账和波形观察，不能以覆盖计数代替结果正确。
4. **复位与初值边界不清**：53/87 文件有异步复位（控制/流水/队列寄存器），但 SRAM 存储阵列无复位，异步复位释放与在途事务取消未定义；错误
   使用复位可能产生不确定激励或掩盖问题。
5. **协议字段多且部分未独立确认**：CHI/TileLink 字段语义、pCrd credit、`denied`/`corrupt`/
   `poison`/`respErr` 传播与 `txnID`/`dbID`/`sourceId` 匹配规则需要合同支撑。
6. **环境职责易越界**：SRAM 宏、时钟门控/MBIST 控制器、CHI/TileLink 对端与内存模型由上层/
   环境承接；不能把这些层的行为算作本 DUT 功能证据，也不能用环境缺陷冒充 RTL 失败。
7. **响应唯一性与完成义务**：并发请求与背压下易出现重复/丢失/错身份响应；必须逐笔核对
   accepted→response 的完成义务和有界窗口，不能只统计功能 bin 命中。
8. **既有入口为骨架**：`ut_project/env/__init__.py`、`conftest.py`、`tests` 当前尚未实现
   （套件 `testbenches/slice0` 为显式失败骨架），需在后续阶段补齐真实环境、独立 oracle、
   checker 与覆盖。

## 覆盖目标

按 `COVERAGE-POLICY.json`（`ucagent-default-coverage-v1`）执行，不降低阈值、不删 bin、
不缩小交叉、不靠扩大排除范围取得绿色结果：
- 原生覆盖：line ≥ 99%，branch ≥ 99%，toggle ≥ 90%，以当前输入与当前原生构建的有效完整
  运行（`RunToffee` full）为准；所有零命中点需用 `CoverageInfo` 取得精确 selector 并逐项
  审阅处置，必验零点保持 `gap` 并阻塞，只有具备独立依据的 `justified`/`optional` 才可关闭。
- 功能覆盖：每个正权重 cover group、cover point 与 cross 的目标均为 100%（默认
  `toffee-default-goals`）；覆盖 bin 必须有合法激励入口、真实采样沿和对应比较/断言。
- 必验场景与缺口复核：保留验证规格中的 active 场景与行为矩阵，不因工作流结束或登记残余
  而豁免未完成项。

## 退出条件与交付

本阶段只完成输入盘点与范围约定，不执行构建/仿真，不提前写全量用例，也不声称任何功能
已验证。后续阶段按 Check/Complete 逐阶段推进，并以真实运行记录收尾。交付区分两种：

**A. 硬件通过交付（必须真实硬件满足验收条件）**。只有同时满足下列条件才可声明：
1. 每项必验要求具备独立依据（升级为可核对的 `confirmed` 规格或等效独立合同），不得以
   `inferred`/`open` 或 RTL 自身作为正确性 oracle。
2. 全部 active 场景在已构建的原生 `Slice` 包上，通过签名的完整 `RunToffee`（声明的 seed
   与完整选择）真实执行；所有 planned 矩阵单元经 `ut_check` 与独立期望比较通过；无未归因
   FAIL/ERROR，所有已接受事务完成义务结清（无丢失/重复/错身份响应）。
3. 当前构建的原生覆盖达到 line 99% / branch 99% / toggle 90%，全部零点审阅并仅有具备独立
   依据的 `justified`/`optional`；功能覆盖每个正权重组/点/交叉达 100%。
4. 真实失败已保留并归因（或修复后按影响范围复验），报告与 `UTProject(action="summary")`
   一致，残余范围明确且不阻塞必验项。
当前 `derive` 模式缺少独立资料，满足条件 1 前 A 类交付不可达，相关要求保持 OPEN/INCOMPLETE。

**B. 如实披露的报告交付（有限范围，不声明硬件通过）**。在不满足 A 类条件或范围受限时，
可交付一份如实、可复现的报告：
1. 说明已实现并真实执行了哪些用例、多少通过/失败、每个结论对应的 run ID/精确 nodeid/波形
   窗口；哪些仍未运行或阻塞。
2. 保留真实 FAIL 与原始证据，不删除/覆盖已发布运行与波形；区分 RTL 缺陷、设施错误与
   依据不足（UNCERTAIN/INCOMPLETE）。
3. 列出全部 OPEN 要求、未确认规则、覆盖零点与精确 selector、残余责任方与关闭条件、下一步
   需要的独立资料或实验。
4. 明确声明本轮不是硬件通过，不能外推为“Slice 全部正确”或“整个系统已验收”。

阶段级退出：每个阶段按当前 Check 诊断修复、记录阶段日志并通过检查；最终以
`UTProject(action="summary")` 与当前有效完整运行对账后向用户汇报。若遇到工具/环境阻塞且
无授权恢复路径，保留证据与具体诊断，不跳过或放宽验收。


## 规格复核记录（3.4.2）

本轮为 `derive` 模式：`UTProject(action="inspect")` 返回 `documents: {}`，工作区只有 87 个
RTL 文件与脚手架草稿，没有可逐行审阅的接口/协议/MBIST 文本资料，因此不建立
`docs/spec/verification/slice0-line-map.md`，也不补造逐行映射（符合 `guide_doc/ut_stages.md`
“没有可映射资料时跳过逐行映射”）。复核对象为 8 个 FG、22 条 FC、22 条 CK 与
`inputs/rtl/*.sv` 的真实对应关系。

复核方法与结论：

- **结构一致性**：22 条 FC 各自只归入一个 FG、无“其他”组；8 个 FG 均有来源与本层责任；
  22 条 CK 与 22 条 FC 一一对应，`requirement` 均指向存在的 FC；无孤立 CK 或未覆盖 FC。
- **RTL 语义复核（逐条对照实现，仅证明“规格与实现描述一致”，不证明实现正确）**：
  - `inputs/rtl/SinkA.sv#L42-L68`：`io_a_ready=io_task_ready`、
    `io_prefetchReq_ready=io_task_ready&~io_a_valid`、prefetch 合成 `opcode=4'h5`/`size=3'h6`/
    `off=0`/`alias=0`/`param={2'h0,needT}`、`set={tag[1:0],set[9:2]}`、`tag=tag[31:2]`、
    `fromL2pft=(pfSource==8|9)`、`needHint/corrupt=a_valid&…`、`cdpPfDepth`/`reqSource` 选择，
    与 FC-A-MAP、FC-PF-ARB 一致。
  - `inputs/rtl/SourceB.sv#L487-L490`：`address={2'h0,tag,set,6'h0}`、
    `data={253'h0,alias,1'h0}`，与 FC-B-RESP 一致；OP-B-DATA 观察缺口保留。
  - `inputs/rtl/GrantBuffer.sv#L318-L319`、`#L976-L985`、`#L986`、`#L1009-L1019`、
    `#L1097-L1100`：`d_valid=grantBufValid|grantQueue_deq_valid`；`grantQueue` 排除
    `opcode==2` 非 `mergeA`；`pftRespQueue` 在 `io_d_task_valid & opcode==2 & fromL2pft`
    入队、按 `prefetchResp_ready` 出队；队列计数计入 sink 入口阻塞阈值（>9 / >8）。据此在
    3.2 回补 FC-PF-RESP、在 3.3 新增 CK-PF-RESP。
  - `inputs/rtl/CustomL1Hint.sv#L233-L238`：`sourceId=source-8'h40`、
    `isDcache=(source[7:6]==2'b01 && source[5:0]<6'h24)`，与 FC-L1HINT 一致。
  - `inputs/rtl/MSHRCtl.sv#L14115-L14166`：`io_l2Miss` 为 16 个 MSHR 的
    `status_valid&channel[0]&reqSource∈{2,3}` 之 OR；`perf_0/1/3` 来自 MSHRCtl 打拍，与
    FC-STATUS-PERF 一致。
  - `inputs/rtl/TXREQ.sv#L173-L176`：`mshrReq_ready=~pipeReq_valid&~inflight[4]`、
    `addr={deq_addr[45:6],sliceId,deq_addr[5:0]}`，与 FC-TX-REQ 一致。
  - `inputs/rtl/Slice.sv#L2143-L2188`：`io_error_valid_REG` 与
    `mainPipe_io_releaseBufResp_s3_valid_REG` 异步复位为 0，`io_error_bits_REG_*` 与
    `io_perf_*_REG*` 无复位且两级打拍，顶层无 `io_perf_2_value`，与 FC-STATUS-PERF、FC-RESET 一致。

本轮修正：

1. 3.2 发现顶层 `io_prefetch_resp_valid/ready` 通道未被原 21 条 FC 覆盖，回补 FC-PF-RESP 并
   归入 FG-PF-HINT-STATS，同时同步 FG 行为/来源、责任边界表与可观察性端口清单。
2. 3.3 新增 CK-PF-RESP；补充检查点约定（握手相位、有界完成义务、未确认字段保持 OPEN）；
   为 CK-A-MAP、CK-C-ACCEPT、CK-B-RESP、CK-D-RESP、CK-TX-REQ、CK-TX-RSP-DAT 补充观察端口、
   握手沿与有界完成义务。

待确认项与残余：

- 全部 22 条 FC 仍为 `inferred` 或 `open`，无任何 `confirmed`；升级需操作者提供并登记独立
  接口/协议/微架构合同后重启任务核对。
- OP-ADDR-76、OP-SNP-ADDR、OP-E-SINK、OP-B-DATA、OP-PF-TAG、OP-ERR-ADDR、OP-BIST-PIPE0、
  OP-PERF 与 OP-INTERNAL-STATE 的关闭条件与承接方不变，均保持“留下”。
- 本阶段未运行 DUT、未写激励、未做比较；Check 通过仅表示设计规格结构自洽，不构成硬件 PASS。
