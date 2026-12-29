# slice1 设计规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `Slice_1` · [来源与回归证据](../../../manifest/slice1.json)

新增 A 通道 echo_isKeyword 输入。通过当前实例的 SinkA 原生信号检查 valid 和关键字的四种组合及撤销，期望空闲时清零、有效时按输入传递。保留原目录、仲裁、数据和回压场景。此局部检查不能推导跨切片一致性。

## 历史合同与证据范围（task-41）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 范围与来源

本次验证对象为 `dut: slice1`，顶层为 `Slice_1`。RTL 来自 node009 XiangShan 提交 `5c80ed989e73627875fc0d7ff03516daee0aec84` 的 `XSCache`（CoupledL2）L2 切片，经 CIRCT `firtool-1.149.0` 展开为 85 个 SystemVerilog 文件，全部位于 `inputs/rtl/`，由 `UTProject(action="inspect")` 登记在 `results/input_inventory.json`。

本文档模式为 `derive`：盘点结果 `documents` 为空，工作区没有独立的接口规格、PDF 或上游合同。`ut_project/workspace.json`、`ucv.json`、`testbenches/slice1/` 属于工程脚手架，按任务约定**不作为独立规格证据**。因此下文所有功能要求均以 `basis: inferred`（从已展开 RTL 推导的候选行为）为主；仅凭 RTL 无法确定的协议编码、时序、取消语义、替换/信用/预取策略等标记为 `basis: open`，并在 `next_action` 写明所缺资料。RTL 中未发现 `assert`/`$fatal`/`$error` 或可引用的文字契约。

本 DUT 是一个 L2 缓存切片：接收 L1 侧一致性请求，完成目录查找、数据访问、MSHR 追踪、缺失回填、写回/替换、监听（probe）、预取/提示/诊断上报，并暴露 SRAM MBIST/时钟门控入口。以下内容不在本 DUT 责任内：L1 缓存实现、Home Node/内存控制器、跨切片仲裁与全局一致性排序（由 `CoupledL2` 父层及各上层承接）、外部 CHI 链路与 DDR。

| 来源类别 | 路径 | 用途与依据状态 |
|---|---|---|
| RTL 源码（唯一 staged 证据） | `inputs/rtl/*.sv`（85 个文件，约 69,599 物理行） | 推导候选行为；`inferred`/`open` |
| 输入盘点 | `ut_project/results/input_inventory.json` | DUT 映射、RTL 指纹与工程入口；不构成行为 oracle |
| 构建配方 | `ucagent-ut.yaml` 的 `ut_native_build_recipe`（`top: Slice_1`，Verilator，`timing: false`） | 仅构建依据，不构成行为 oracle |
| 工程脚手架 | `ut_project/workspace.json`、`testbenches/slice1/` | 仅工程布局，不作独立规格证据 |

盘点未列出 `outside_review_files` 或范围外构建依赖；85 个 RTL 文件均在 `inputs/rtl/` 内并被登记。

## DUT、参数与版本

本 RTL 为固定配置的已展开网表，源文件中没有 `parameter`/`localparam`，参数需由端口位宽与数组规模反推（以下均为 `inferred`）：

| 项目 | 推断值 | 依据 |
|---|---|---|
| 顶层 / 导出名 | `Slice_1` / `Slice_1Dut` | `ucv.json`、`inputs/rtl/Slice_1.sv` |
| 时钟与复位 | 单时钟 `clock`，异步高有效 `reset` | `Slice_1.sv` 时序块 `posedge clock or posedge reset` |
| 物理地址 | 48 位 | `io_in_a_bits_address[47:0]`、`io_out_tx_req_bits_addr[47:0]` |
| 行大小 | 64 B（`off[5:0]`） | `SinkA.sv` 中 `off = address[5:0]` |
| 组数 / 路数 | 512 sets（`set[9:0]`）/ 8 ways（`way[2:0]`，`wayMask[7:0]`） | `Directory_1.sv`、`SinkA.sv` |
| 标签 | 30 位（`address[47:18]`） | `SinkA.sv`、`Directory_1.sv` |
| 数据行 | 512 位（4 × 128 位 + 每段 9 位 ECC，共 548 位阵列） | `DataStorage_1.sv`、`array_4096x137.sv` |
| 别名 / 源 ID | alias 2 位，sourceId 8 位，txnID 12 位，dbID 12 位 | `Slice_1.sv` 端口 |
| MSHR 数量 | 16（`msInfo_0..15`） | `MSHRCtl_1.sv` |
| 信用端口 | 16（`io_pCrd_0..15`） | `Slice_1.sv` |
| 队列深度 | `Queue16_*`（16）、`Queue10_*`（10）、`Queue2_*`（2）、`Queue1_*`（1） | 各 Queue 模块端口与实例 |
| 目录阵列 | tag `512x148`、meta `512x128`、repl `512x16`、orgb `512x8` | `inputs/rtl/sram_array_1p512x*.sv` |
| 数据阵列 | `4096x137` × 4（2 个 `GatedSplittedSRAM_2` 实例，各 2 段） | `DataStorage_1.sv` |
| 片上 SRAM / bore | 18 组 `sigFromSrams_bore_0..17_*`，另有 `boreChildrenBd_bore_*` MBIST 链 | `Slice_1.sv` |

主要子模块（由 `Slice_1.sv` 实例化得到）：`SinkA`、`SinkC`、`GrantBuffer`、`TXREQ`/`TXDAT`/`TXRSP`、`RXSNP`/`RXDAT`/`RXRSP`、`Directory_1`、`DataStorage_1`、`MSHRBuffer`（refill/release）、`RequestArb`、`MainPipe_2`、`RequestBuffer`、`MSHRCtl_1`、`L2Slice_1`（MBIST 包装 `mbistPl`）。

## 接口与观察点

| 接口族 | 方向 | 关键字段（位宽） | 本层推断职责 | 可观察性 |
|---|---|---|---|---|
| `clock` / `reset` | in | 1 / 1 | 时钟与异步复位 | 直接 |
| `io_in_a_*` | L1→slice | valid/ready、opcode[3:0]、param[2:0]、size[2:0]、source[7:0]、address[47:0]、user_reqSource[4:0]、user_alias[1:0]、user_vaddr[43:0]、user_needHint、corrupt | L1 请求入口（含预取分流） | 直接握手 |
| `io_in_b_*` | slice→L1 | ready、valid、opcode[2:0]、param[1:0]、address[47:0]、data[255:0] | 向 L1 发起 probe/请求 | 直接握手 |
| `io_in_c_*` | L1→slice | ready、valid、opcode[2:0]、param[2:0]、size[2:0]、source[7:0]、address[47:0]、data[255:0]、corrupt | L1 的 probe ack / release / writeback | 直接握手 |
| `io_in_d_*` | slice→L1 | ready、valid、opcode[3:0]、param[1:0]、source[7:0]、sink[7:0]、denied、echo_isKeyword、data[255:0]、corrupt | 向 L1 返回数据/完成响应 | 直接握手 |
| `io_in_e_*` | L1→slice | valid、sink[7:0] | L1 对 D 的完成确认 | valid 采样（无 ready 背压） |
| `io_out_tx_req/rsp/dat` | slice→interconnect | tx_req: valid/ready、opcode[6:0]、addr[47:0]、txnID[11:0]、returnNID[10:0]、qos[3:0]、pCrdType[3:0]、memAttr 等；tx_rsp: opcode[4:0]、rsp[2:0] 等；tx_dat: opcode[3:0]、data[255:0]、be[31:0]、poison[3:0] 等 | 向 Home Node/内存侧发 CHI 请求与响应数据 | 直接握手 |
| `io_out_rx_rsp/dat/snp` | interconnect→slice | rx_rsp: srcID[10:0]、txnID[11:0]、opcode[4:0]、resp[2:0]、dbID[11:0] 等；rx_dat: txnID、data[255:0]、dataCheck[31:0] 等；rx_snp: opcode[4:0]、addr[44:0]、ns、doNotGoToSD、retToSrc 等 | 接收 Home Node 响应、监听与回填数据 | rx_rsp/dat 仅 valid 采样（无 ready）；rx_snp 有 ready 输出；rx_snp 地址仅 45 位（OP-6） |
| `io_prefetch_req/resp`、`io_prefetch_train` | in/out | req: tag[31:0]、set[9:0]、vaddr[43:0]、needT、source[7:0]、pfSource[4:0]、cdpPfDepth[1:0]（ready 输出、valid 输入）；resp: 仅 valid（输出）/ready（输入），无 bits；train: valid（输出，无 ready）、tag[31:0]、set[9:0]、needT、source[7:0]、vaddr[43:0]、hit、prefetched、pfsource[3:0]、reqsource[4:0]、evict_tag[31:0]、evict_set[9:0]、cdp train 标志 | 预取请求入口与训练/响应输出 | req 握手；resp 无负载完成（OP-3）；train 为 valid 脉冲无 ready |
| `io_l1Hint_*` | out | valid（输出）/ready（输入）、sourceId[7:0]、isKeyword、hasData、isDcache | 向 L1 的提示通道 | valid/ready 握手 |
| `io_cdp_triggers_*` | out | valid、data[511:0]、pfDepth[1:0]、pfSource[3:0]、isHit | CDP 训练/触发输出 | 直接脉冲 |
| `io_dataRefill_*`、`io_error_*`、`io_l2Miss` | out | dataRefill: valid、latency[15:0]（无地址/身份）；error: valid、bits_valid、address[45:0]={tag[29:0],set[9:0],off[5:0]}（无 txn/source）；l2Miss 1 位 | 回填、错误与缺失诊断 | 时钟沿采样；error 地址为 46 位派生地址（OP-1）；均无 ready |
| `io_pCrd_0..15_*` | out/in | query_valid、query_bits_pCrdType[3:0]、srcID[10:0]（输出）；grant（输入） | 信用查询与授权 | query_valid/bits 与 grant 交互（无 ready） |
| `io_perf_0..16_value` | out | 各 6 位（无 `io_perf_2`） | 性能计数事件 | 直接（定义 `open`） |
| `sigFromSrams_bore_0..17_*` | in | 每组 ram_hold、ram_bypass、ram_bp_clken、ram_aux_clk、ram_aux_ckbp、ram_mcp_hold、cgen（共 18 组） | SRAM 时钟门控/保持控制 | 输入，功能模式需保持安全值（安全值定义 `open`） |
| `boreChildrenBd_bore_*` | in/out | array[5:0]、all、req/ack、writeen、be[7:0]、addr[12:0]、indata[147:0]、readen、addr_rd、outdata[147:0] | 顶层 MBIST/DFT 访问入口（经 `L2Slice_1` 级联到各阵列） | 直接握手 |

观察限制：顶层只导出 CHI/预取/提示/诊断接口，无法直接观察内部 MSHR、目录路、替换状态和数据阵列内容；这些只能通过事务结果、`io_error`、`io_perf_*` 或后续测试的可观察效应间接核对，属残余风险。逐项观察精度对账见下文 OP 表。

## 时钟、复位与端口方向核对

以下事实直接核对自 staged RTL（`inputs/rtl/Slice_1.sv:46-446` 顶层端口与 `inputs/rtl/SinkA.sv`、`MainPipe_2.sv` 等子模块），仅作实现推断（`inferred`），不构成独立合同：

- **时钟**：单时钟 `clock`（`input clock`）。顶层未导出额外功能时钟；`sigFromSrams_bore_<n>_ram_aux_clk` 为 SRAM 门控/DFT 辅助时钟输入。
- **复位**：`reset` 为输入，RTL 中采用异步高有效写法 `always @(posedge clock or posedge reset) if (reset) ...`（`Slice_1.sv:2143-2152`）。该写法只覆盖带复位分支的寄存器；顶层存在大量仅 `always @(posedge clock)` 的寄存器（如 `Slice_1.sv:2153` 起的 `io_error_bits_REG_*` 与 `io_perf_*_REG`），其复位行为不是异步清零，需逐寄存器核对（OP-7）。
- **复位后目录初始化扫描**：`MainPipe_2` 在 `reset` 时将 10 位 `resetIdx` 置为 `10'h3FF`，释放后每个时钟沿递减，直到为零时置位 `resetFinish`；正常目录/元数据写请求由 `resetFinish` 门控（`MainPipe_2.sv:1421-1424,1742-1747,4275-4286`）。因此复位释放后至少需要 1024 个上升沿才进入正常目录查找路径；这是 RTL 推断出的合法前态条件，精确的复位完成信号与上游协议尚未确认。
- **地址分解**：`SinkA` 按 `tag=address[47:18]`（30 位）、`set=address[17:8]`（10 位）、`off=address[5:0]`（6 位）生成内部 task（`SinkA.sv:44-51`），即地址位 `[7:6]` 不在 tag/set/off 中（OP-2）。预取入口按 `tag=prefetch_tag[31:2]`、`set={prefetch_tag[1:0], prefetch_set[9:2]}` 映射（`SinkA.sv:48-51`）。
- **目录/阵列索引**：`Directory_1` 将 10 位 `set` 直接接到 9 位 `setIdx`（`Directory_1.sv:2039,2152,2374,2661`），实际阵列规模为 `512x148/128/16/8`（`inputs/rtl/sram_array_1p512x*.sv`）；`set[9]` 的语义与 `[7:6]` 是否构成有意裁剪需地址映射合同确认（OP-2）。
- **握手方向**：带 `valid/ready` 的通道为 `io_in_a`（ready 输出）、`io_in_b`（ready 输入）、`io_in_c`（ready 输出）、`io_in_d`（ready 输入）、`io_l1Hint`（ready 输入）、`io_prefetch_req`（ready 输出）、`io_prefetch_resp`（ready 输入）、`io_out_tx_req/rsp/dat`（ready 输入）、`io_out_rx_snp`（ready 输出）；`io_in_e`、`io_out_rx_rsp/dat`、`io_prefetch_train`、`io_dataRefill`、`io_error`、`io_l2Miss`、`io_cdp_triggers`、`io_perf_*` 无 ready；`io_pCrd_*` 以 `query_valid/bits` 输出与 `grant` 输入交互。

## 观察精度与未证明义务（observation precision）

下表逐项对照「独立语义需求 → 源码读写者 → 实际导出端口」；判断列只用 留下/承接/关闭 三类。derive 模式下无独立资料，OP 表仍保持 `inferred`/`open`，不新增 `confirmed`。

| id | 字段/行为 | 内部语义宽度（源码位置） | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OP-1 | 错误与回填诊断身份 | 错误地址在 `MainPipe_2.sv:4444` 为 `{tag[29:0],set[9:0],off[5:0]}`（46 位，非原始 48 位字节地址，且无 source/txn 身份）；`io_dataRefill` 仅 `valid+latency[15:0]`（`Slice_1.sv:122-123`），无地址/身份 | `io_error_valid/bits_valid/address[45:0]`、`io_dataRefill_valid/latency`、`io_l2Miss` | 精确定位出错行/回填行及请求方 | 留下 | 独立错误/回填报告合同规定所需地址粒度（尤其 `address[7:6]`）、是否需 txn/source，并确认缺失位的处理 | L2 接口/行为负责人 | 仅凭顶层端口不能宣称完整 48 位地址或按请求者归属的错误/回填归因 |
| OP-2 | A 地址裁剪与目录索引 | `SinkA.sv:44-51` 取 `[47:18]/[17:8]/[5:0]`，地址 `[7:6]` 未进入 task；`Directory_1.sv:2039` 等把 10 位 set 送入 9 位 `setIdx`（`SRAMTemplate_343.sv:51`） | `io_in_a_bits_address[47:0]` 输入、A 接收与后续 D/TX 结果 | 正确区分同一 set/tag/off 但 `[7:6]` 不同的行并确认无错误别名/替换 | 留下 | 取得地址映射/行大小合同，确认 `[7:6]` 是否属于行内扇区偏移、`set[9]` 用途，以及是否存在预期别名/裁剪 | L2 微架构负责人 | 不能从端口假设 48 位地址逐位区分；`[7:6]`/`set[9]` 相关别名与命中行为未建立 |
| OP-3 | 预取响应与训练负载 | `MainPipe_2`/顶层 `io_prefetch_resp` 仅 `valid/ready` 无 bits（`Slice_1.sv:120-121`）；`io_prefetch_train_*` 与 `io_cdp_triggers_*` 为 valid 输出无 ready（`Slice_1.sv:94-110,288-292`） | `io_prefetch_req`（有负载）、`io_prefetch_resp`（无负载）、`io_prefetch_train_*`、`io_cdp_triggers_*` | 预取完成与请求身份/结果的对应，以及训练字段对应真实事件 | 留下 | 确认预取响应是否允许无负载完成（仅计数/顺序），以及训练/CDP 字段事件定义 | 预取/L1 接口负责人 | 无法从 `io_prefetch_resp` 观察完成对应哪个预取请求或返回数据 |
| OP-4 | 目录/数据/MSHR 内部状态 | `Directory_1` meta（dirty/state/clients/alias/prefetch/prefetchSrc/accessed/tagErr/dataErr/cdpPfDepth）、`MSHRCtl_1` 16×`msInfo_*`、`DataStorage_1` 4×`array_4096x137` 均未直接引出到顶层 | 仅经 D/B/TX 结果、`io_error`、`io_perf_*`、`io_l2Miss` 间接观察 | 精确核对命中 way、替换选择、合并集合、ECC/纠错与数据内容 | 留下 | 建立可由端口观察区分的等价行为/不变量，或确认上层承接内部状态检查；缺独立性质时保持未证明 | 本层设计 + 上层验证 | 内部 way/MSHR/ECC 行为不能仅由顶层端口证明；隐藏错误或被掩盖的替换异常仍可能漏检 |
| OP-5 | perf 计数值域 | `MSHRCtl_1`/`MainPipe_2` 输出 `io_perf_*_value[5:0]`（6 位），顶层寄存后导出；`io_perf_2` 不存在（`Slice_1.sv:293-308`） | `io_perf_0..1,3..16_value[5:0]` | 事件计数在长窗口下不丢失/不误判溢出 | 留下 | 取得各 perf 编号事件定义、计数窗口、是否饱和或回绕；确认 `perf_2` 缺失是否预期 | 性能/监控接口负责人 | 长序列下 6 位计数可能被截断；无事件编号定义不能判定计数值语义 |
| OP-6 | RXSNP 地址与 TX/RX 身份 | `io_out_rx_snp_bits_addr[44:0]`（45 位，`Slice_1.sv:216`）对比内部 48 位地址；TX 侧 `txnID[11:0]/dbID[11:0]/tgtID[10:0]/homeNID[10:0]` 全量导出（`Slice_1.sv:131-186`） | `io_out_rx_snp_bits_addr[44:0]`、`io_out_tx_*`、`io_out_rx_rsp/dat` | 监听地址到 48 位内部地址的无损映射与 TX/RX 事务身份匹配 | 留下（RXSNP）/可核对（TX） | 取得 CHI snoop 45 位地址扩展/高位约定；TX 身份匹配仍需 CHI 协议合同 | CHI/外部互连负责人 | 不能假设 RXSNP 覆盖完整 48 位地址；TX 字段虽全量导出，但其合法编码与匹配规则未确认 |
| OP-7 | 复位覆盖范围 | `Slice_1.sv:2143-2152` 使用异步复位分支；`Slice_1.sv:2153+` 多个输出寄存器仅 `always @(posedge clock)` 无复位分支；子模块复位覆盖需逐个核对 | `reset` 输入与各 valid/寄存型输出 | 复位期间/释放后所有输出的确定值及在途事务取消终态 | 留下 | 逐寄存器核对复位分支与复位值，并确认在途取消合同（见 FC-RESET） | RTL 设计 + 接口负责人 | 不能假设 `reset` 会异步清除所有输出/在途状态；复位后初始值可能取决于未复位寄存器 |

## 独立参考模型与性质边界

阶段 10 的独立模型位于 `ut_project/model.py`，入口为
`Slice1ReferenceModel`、`expected_response_properties` 与 `ResponseProperty`。
模型不导入 `env`，也不读取实际 D 输出生成预期；它独立编码固定端口位宽，并只根据
已接受的 A 请求历史建立 D 完成义务。

阶段 11 在 `ut_project/conftest.py` 注册同步 `reference_model` fixture：每个用例创建
一个 `Slice1ReferenceModel` 实例并独占其状态，`finally` 调用模型的 `close()` 清空
accepted/observed/outstanding 历史；模型实现仍留在 `ut_project/model.py`，根 fixture
只承担创建与所有正常、异常退出路径的清理，且不创建或访问 DUT。

| 项目 | 模型约定 | 来源与依据状态 |
|---|---|---|
| 适用配置 | staged `Slice_1` 固定展开配置；A 字段位宽为 opcode 4、param 3、size 3、source 8、address 48、reqSource 5、alias 2、vaddr 44、needHint 1、corrupt 1；D 字段位宽为 opcode 4、param 2、source 8、sink 8、denied 1、echoIsKeyword 1、data 256、corrupt 1 | 设计规格接口表与 FC-HIT-D；`inferred`，不是 `confirmed` 外部合同 |
| 输入身份与粒度 | 接受 A 请求后按 `source[7:0]` 建立一项未完成义务；D 响应消费同一 `source` 的一项义务；同源多笔未决时只核对计数守恒，不把 D 响应强行归属到某一地址请求 | 设计规格 FC-A-ADMIT、FC-HIT-D 与合法历史；D 无地址/txn 标识，精确归属为 `open` |
| 单位与采样 | 所有数值单位为 bit；事件粒度是真实 `valid && ready` 上升沿握手，不假设固定响应延迟 | 设计规格时序与接口观察点；延迟合同为 `open` |
| 状态含义 | 维护 accepted 数、observed 数、逐 source outstanding；`assert_quiescent` 要求每项已接受请求恰好有一项同源响应；失败观察不消费义务 | 禁止丢失/重复/错归属不变量（`inferred`） |
| 字段约束 | 仅从请求独立推出 `D.source == A.source`；D 的 opcode/param/sink/denied/echo/data/corrupt 精确编码仍为 `open`，模型不得从实际输出反推或施加未确认映射 | 设计规格 FC-HIT-D 与 OP-4；缺少 L1-L2 协议合同 |
| 保留的精确判据 | `ut_project/env/__init__.py` 的 `DResponseExpectation` 继续支持完整固定字段或调用方给定的性质；模型可通过其 `fields` 接收该判据，但不会替代或放宽它 | 阶段 9 已实现的独立响应 oracle |
| 失败与负对照 | 模型区分 `M-RESPONSE-WIDTH`、`M-RESPONSE-RANGE`、`M-RESPONSE-UNSOLICITED`、`M-RESPONSE-EXPECTATION`、`M-RESPONSE-OUTSTANDING`；自检包含正确身份、错身份、重复/未接受响应、裁剪位宽、越界字段、非法的 A 请求不得建立义务、同源多笔、跨 source 重排不得串账、冻结错误 source 规则、缺失完成与 fixture 清理 | `ut_project/tests/test_reference_model.py`；仅证明模型/检查器可区分，不证明 DUT 功能通过 |

模型尚不验证目录命中、回填、监听、写回、信用、预取、复位取消、DFT 或任何精确 D
协议编码；这些范围继续由验证规格中的 active 场景、gap 与 deferred 项承接。要提升模型
为完整功能 golden，仍需取得对应的 L1-L2/CHI/MSHR/目录与复位合同，尤其是 D 字段映射、
同源请求归属、合法 opcode/param/data 和取消规则。

## 责任边界、合法输入域与残余分类

- **本层责任**：切片内请求准入与背压、目录命中/缺失判定、命中响应、MSHR 生命周期与合并、refill/写回、probe 响应与一致性状态更新、C 通道处理、pCrd 信用握手、预取/提示/CDP 上报、诊断/错误上报、复位、SRAM MBIST/bore 入口。
- **上层/外部承接**：L1 的请求产生与 probe 响应时序；Home Node 对 TXREQ 的响应与 RXDAT 数据内容；Globally 的跨切片排序、目录一致性和替换/地址哈希；系统复位树、SRAM 物理行为与 MBIST 控制器算法；CHI snoop 45 位地址高位约定（OP-6）。
- **合法输入域（候选，`inferred`）**：A/C/E/RX 请求须为协议合法且与在途事务匹配（C 对应已发 B，E 对应已发 D，RXRSP/RXDAT/RXSNP 对应未决 TX）；`io_pCrd_*_grant` 只对已 query 且未授权的端口给出；预取 tag/set 与地址分解一致。未知 opcode、未匹配响应、越界 alias、同拍冲突、乱序/重试组合、在途复位与取消边界尚未由独立资料定义，属 `open`，不得默认为已覆盖。
- **未证明/缺观察**：内部状态与 ECC 注入不可直接从顶层观测（OP-4）；错误/回填缺少完整地址与事务身份（OP-1）；预取响应无负载（OP-3）；perf 6 位定义未确认（OP-5）；复位覆盖逐寄存器待核（OP-7）；精确协议编码与期望响应字段、信用/替换/预取策略、MBIST 算法与 DFT 保持条件缺少独立合同。

### 生产者 / 消费者责任矩阵

| 接口 | 生产者 | 消费者 | 本层职责 | 上层/外部职责 | 观察点 |
|---|---|---|---|---|---|
| `io_in_a_*` | L1 | Slice_1 | 接受/背压、地址分解与准入 | L1 生成合法请求 | `io_in_a_valid/ready` 握手 + 后续 D/B/TX |
| `io_in_b_*` | Slice_1 | L1 | 发送 probe/请求并保持背压稳定 | L1 接收并回送 C | `io_in_b_valid/ready` 握手 |
| `io_in_c_*` | L1 | Slice_1 | 接收 probe ack/release/writeback | L1 生成匹配 C | `io_in_c_valid/ready` 握手 + 后续完成 |
| `io_in_d_*` | Slice_1 | L1 | 返回数据/完成响应 | L1 消费并按需回送 E | `io_in_d_valid/ready` 握手 |
| `io_in_e_*` | L1 | Slice_1 | 接收 D 完成确认（无 ready） | L1 在消费 D 后发 E | `io_in_e_valid/sink` 采样 |
| `io_out_tx_*` | Slice_1 | Home Node/互连 | 携信用/身份发 CHI 请求与数据/响应 | Home Node 响应并管理内存 | TX 握手/稳定性 |
| `io_out_rx_rsp/dat/snp` | 互连/Home Node | Slice_1 | 匹配未决事务并推进 | 互连提供合法响应/监听 | RX 采样（rx_snp 有 ready） |
| `io_prefetch_*` | L1 / Slice_1 | Slice_1 / L1 | 准入预取并输出训练/响应 | L1 提供请求并消费输出 | 握/valid（resp 无负载，OP-3） |
| `io_l1Hint_*` | Slice_1 | L1 | 输出提示 | L1 提供 ready 并消费 | valid/ready + 字段 |
| `io_cdp_triggers_*`、`io_dataRefill_*`、`io_error_*`、`io_l2Miss`、`io_perf_*` | Slice_1 | 上层监控/软件（消费者未在 RTL 内出现） | 上报真实事件/计数 | 定义事件语义与采集 | 时钟沿采样 |
| `io_pCrd_*` | Slice_1 / 信用授予方 | 信用授予方 / Slice_1 | 发起查询并等待 grant | 授予方按查询返回 grant | query_valid/bits 与 grant |
| `boreChildrenBd_bore_*`、`sigFromSrams_bore_*` | MBIST/DFT 控制器 / 时钟门控 | L2Slice_1 / SRAM | 将 MBIST 与门控控制接入阵列 | 控制器提供合法 MBIST 序列与安全门控值 | bore ack/outdata |

## 主要风险

1. **缺少独立规格**：仅有 CIRCT 生成的 RTL（无注释、无断言），所有 oracle 均为 RTL 推导，协议编码/时序/取消语义可能不完整，必须保持 `inferred`/`open`。
2. **规模与复杂度高**：85 个文件、约 69,599 行、16 MSHR、深度 16 队列、16 信用口、512×8 目录；完整覆盖需要长场景与大量组合，固定 seed=1 的随机覆盖不足。
3. **环境需同时扮演 L1 与 Home Node**：必须生成合法的 A/C/E、B/D 与 TX/RX 交互、信用授权与有界完成窗口，否则易死锁或产生伪失败。
4. **可观察性受限**：内部 MSHR/目录/数据阵列和 ECC 不可直接探针；隐藏行为（retry、alias、CMO、CDP、预取、DFT）难以仅靠顶层端口确认。
5. **复位/取消与并发**：异步复位中途取消、同拍多通道冲突、背压与重试下的有序性和不丢不重义务缺少合同。
6. **高覆盖门槛**：原生 line 99% / branch 99% / toggle 90%，功能覆盖默认每正权重组/点/交叉 100%；若无法达到，必须保留 `gap` 或提供独立依据的 `justified`/`optional`，不得删 bin/降目标。

## 覆盖目标与退出条件

**覆盖目标（按 `COVERAGE-POLICY.json` 与 `ucagent-ut.yaml`）**：

- 原生覆盖阈值：line ≥ 99%，branch ≥ 99%，toggle ≥ 90%（Verilator 原生采集，`ut_line_coverage: true`）。
- 功能覆盖：`toffee-default-goals`，每个正权重 cover group、point、cross 默认目标 100%。
- 必验场景与缺口复核（gap review）保持不变；覆盖目标不降低必验场景的要求。

**两种交付的区分**：

1. **硬件通过交付（hardware-pass）**：全部必验 active 场景已在真实原生 DUT 上执行，每个 `planned` 矩阵单元有 `ut_check` 的真实比较并绑定同轮 `run`/`nodeid`；功能覆盖达标；原生覆盖达到上述阈值（或缺口按合同登记为有独立依据的 `justified`/`optional`）；所有 FAIL/ERROR/XPASS 已处置且不阻塞硬件验收；无阻塞性 `open` 要求；构建/运行/覆盖证据一致。
2. **如实披露的报告交付（report-delivery）**：当必验范围因外部资料缺失、预算或工具限制无法闭合时，交付报告必须如实列出已测、失败、未测与未确认项，保留真实 FAIL 与 `OPEN` 要求，并为每项残余给出原因、影响、证据、承接方与关闭条件；该交付**不得**声明硬件通过，未闭合部分在结果中保持 FAIL/INCOMPLETE 语义。

**阶段与全程退出条件**：

- 本规划阶段：输入盘点已核对，设计规格写明范围、参数版本、责任边界、风险、覆盖目标与两种交付/退出条件，且删除骨架标记；不提前编写全量用例，不声称已验证。
- 后续实现/执行阶段：active 场景在真实原生 DUT 上运行；矩阵 `planned` 单元逐项比较；功能/原生覆盖按上述目标验收；失败保留并在 `docs/bugs/open` 归因；报告由 `UTProject(action="summary")` 生成；不得跳过 Check、放宽阈值或伪造依据。

```yaml
kind: design
dut: slice1
behavior_groups:
  - id: FG-INGRESS
    behavior: "L1 A 通道与预取请求的准入、背压与向流水线的仲裁"
    source: "inputs/rtl/SinkA.sv"
    responsibility: "本层 Slice_1 的请求准入与背压（SinkA/RequestBuffer/RequestArb，见 inputs/rtl/SinkA.sv、RequestBuffer.sv、RequestArb.sv）；L1 侧请求产生与上层仲裁不在本层"
    requirements: [FC-A-ADMIT]
  - id: FG-HIT
    behavior: "目录查找与命中请求的 D 通道响应及状态/数据更新"
    source: "inputs/rtl/Directory_1.sv"
    responsibility: "本层 Slice_1 的命中判定与响应（Directory_1/MainPipe_2/GrantBuffer）；精确响应码与期望字段缺少独立合同（open）"
    requirements: [FC-HIT-D]
  - id: FG-MISS
    behavior: "缺失请求的 MSHR 分配/合并、TX 请求-回填生命周期与完成义务"
    source: "inputs/rtl/MSHRCtl_1.sv"
    responsibility: "本层 Slice_1 的 MSHR 与 TX 交互（MSHRCtl_1/MSHR/MainPipe_2/TXREQ/TXDAT/TXRSP）；Home Node/内存响应内容由外部承接"
    requirements: [FC-MISS-LIFE, FC-TX-PROTO]
  - id: FG-PROBE
    behavior: "RXSNP 监听经 B 探测、C 响应回送到 TX 响应的一致性路径"
    source: "inputs/rtl/RXSNP.sv"
    responsibility: "本层 Slice_1 的监听处理与状态更新（RXSNP/SourceB_1/SinkC/TXRSP/TXDAT）；L1 probe-ack 时序由上层承接"
    requirements: [FC-PROBE]
  - id: FG-RELEASE
    behavior: "C 通道 release/writeback 的接收、状态更新与完成确认"
    source: "inputs/rtl/SinkC.sv"
    responsibility: "本层 Slice_1 的 C 通道接收与写回（SinkC/MSHRCtl_1/MainPipe_2）；精确 C opcode 语义待外部合同确认"
    requirements: [FC-RELEASE]
  - id: FG-CREDIT
    behavior: "pCrd 查询-授权信用握手与 TX 信用使用"
    source: "inputs/rtl/Slice_1.sv"
    responsibility: "本层 Slice_1 的信用查询/授权接口（Slice_1/RequestArb）；全局信用管理由外部承接"
    requirements: [FC-PCRD]
  - id: FG-PREFETCH
    behavior: "预取请求/训练/响应、L1 hint 与 CDP 触发上报"
    source: "inputs/rtl/MainPipe_2.sv"
    responsibility: "本层 Slice_1 的预取/hint/CDP 输出（SinkA/MainPipe_2/CustomL1Hint_1）；预取算法与策略正确性不属本层"
    requirements: [FC-PFT, FC-HINT]
  - id: FG-DIAG
    behavior: "回填、错误、l2Miss 与性能计数诊断上报"
    source: "inputs/rtl/Slice_1.sv"
    responsibility: "本层 Slice_1 的诊断/错误端口（Slice_1/DataStorage_1/Directory_1/MainPipe_2/MSHRCtl_1）；精确计数与错误定义缺少独立合同（open）"
    requirements: [FC-DIAG]
  - id: FG-RESET
    behavior: "异步复位对可观察输出与在途状态的影响"
    source: "inputs/rtl/Slice_1.sv"
    responsibility: "本层 Slice_1 的复位响应（Slice_1/GrantBuffer/RequestBuffer）；在途取消语义缺少独立合同（open）"
    requirements: [FC-RESET]
  - id: FG-DFT
    behavior: "SRAM bore 时钟门控控制与 MBIST 包装访问路径"
    source: "inputs/rtl/L2Slice_1.sv"
    responsibility: "本层 Slice_1 的 SRAM DFT/MBIST 入口（L2Slice_1/DataStorage_1/Directory_1）；物理 SRAM 与 MBIST 控制器由外部承接"
    requirements: [FC-DFT]
requirements:
  - id: FC-A-ADMIT
    statement: "合法 A 请求（io_in_a_valid && io_in_a_ready）与预取请求（io_prefetch_req_valid && io_prefetch_req_ready）仅在时钟上升沿被接受；SinkA 把二者复用为单一 task（io_task_valid = io_a_valid | io_prefetchReq_valid），并按 address[47:18]/address[17:8]/address[5:0] 生成 tag[29:0]/set[9:0]/off[5:0]（SinkA.sv:44-51）；背压期间不丢失、不重复，A 与预取同拍优先级未确认（OP-2）"
    precondition: "复位释放并完成 MainPipe_2 的 1024 拍目录初始化扫描；A 通道与预取输入为协议合法请求且地址对齐满足合同；下游可最终推进"
    observation: "io_in_a_valid/io_in_a_ready 与 io_prefetch_req_valid/io_prefetch_req_ready 握手沿；后续 D/B/TX 与 io_prefetch_train_* 响应；内部 SinkA task 及地址裁剪不可直接观测（OP-2）"
    timing: "在 valid&&ready 的时钟上升沿接受；复位后目录初始化扫描推断为 1024 个上升沿；端到端延迟、背压上限、A 与预取同拍仲裁规则待确认"
    source: "inputs/rtl/SinkA.sv"
    basis: inferred
    next_action: "取得 CoupledL2 L1-L2 接口规格以确认合法 A opcode/param/size 集合、A 与预取同拍仲裁优先级、地址对齐与背压/重试规则"
  - id: FC-HIT-D
    statement: "命中请求经目录查找后由 D 通道返回与请求身份匹配的响应；写命中更新数据/元数据；纯命中不发起 TXREQ；D 响应字段（opcode/param/source/sink/denied/echo_isKeyword/data/corrupt）与目录 meta（dirty/state/clients/alias/prefetch/tagErr/dataErr/cdpPfDepth）语义的精确映射待独立合同确认"
    precondition: "目标行已在目录中命中且一致性状态允许该请求；输入合法"
    observation: "io_in_d_* 握手沿的 opcode/param/source/sink/denied/echo_isKeyword/data/corrupt，以及是否出现对应 TXREQ；目录路与数据阵列内部状态不可直接观测（OP-4）"
    timing: "响应与请求身份匹配；精确延迟、被观察数据何拍有效及 D 响应与 E 完成的关系待确认"
    source: "inputs/rtl/Directory_1.sv"
    basis: inferred
    next_action: "取得 L1-L2 D 通道与目录一致性合同以确定响应 opcode/param/data/denied 映射与 meta 状态转换"
  - id: FC-MISS-LIFE
    statement: "缺失请求分配 16 个 MSHR 之一（同线可合并/共享），向 TX 发起请求并在回填后安装数据/元数据，最后使每个未决请求恰好完成一次并释放 MSHR"
    precondition: "合法请求未命中；存在可用或可合并的在途 MSHR；Home Node 最终响应"
    observation: "TXREQ/TXRSP/TXDAT/RXDAT 交互、D/B 响应与 MSHR 相关 perf/error 输出；MSHR/目录内部状态与合并计数仅可经事务结果与 diag 间接核对（OP-4、OP-5）"
    timing: "合并、重试、回填与释放的精确条件和顺序尚未独立确认"
    source: "inputs/rtl/MSHRCtl_1.sv"
    basis: open
    next_action: "取得 CoupledL2 MSHR/合并/重试合同与 CHI 事务顺序规则"
  - id: FC-TX-PROTO
    statement: "出站 TXREQ/TXDAT/TXRSP 在 valid&&!ready 期间保持载荷稳定，正确携带 txnID/dbID/tgtID/homeNID/returnNID/returnTxnID 与 pCrdType，并在收到匹配的 RXRSP/RXDAT/RXSNP 后推进；错误响应按协议传播；RXSNP 地址端口仅 45 位（OP-6）"
    precondition: "存在活跃 MSHR/监听事务，TX 侧 ready 可变，RX 输入合法且与未决 TX 匹配"
    observation: "io_out_tx_* 握手沿全部导出字段及 valid&&!ready 稳定性；io_out_rx_rsp/dat/snp 输入匹配关系与 respErr/resp 传播结果；TX 侧字段无位宽裁剪（见接口表）"
    timing: "CHI 相位、重试与信用回收时序待确认"
    source: "inputs/rtl/TXREQ.sv"
    basis: open
    next_action: "取得所用 CHI 通道协议与 pCrd 合同以确定载荷稳定、重试与响应匹配规则"
  - id: FC-PROBE
    statement: "收到针对已缓存行的 RXSNP 时，slice 向 L1 发 B 探测，接收对应 C 响应并更新一致性状态与数据，再经 TXRSP/TXDAT 正确回送；监听未命中不破坏无关行状态；RXSNP 地址[44:0]与内部 48 位地址的对应关系待确认（OP-6）"
    precondition: "RXSNP 合法且地址域在本切片；L1 会回送匹配 C 响应"
    observation: "io_in_b_*、io_in_c_*、io_out_tx_rsp/dat 握手沿与返回字段；监听状态机内部状态不可直接观测"
    timing: "探测/响应状态转换表与时序待确认"
    source: "inputs/rtl/RXSNP.sv"
    basis: open
    next_action: "取得监听状态机、B/C/TX 响应字段映射与 45 到 48 位地址扩展规则的独立合同"
  - id: FC-RELEASE
    statement: "合法 C 通道 release/writeback（含 data）被接受并在背压下保持顺序，数据/元数据更新后恰好返回一次完成或 TX 响应，corrupt/denied 标志按 opcode 传播"
    precondition: "C 输入与已发 B/未决事务匹配，输入数据合法"
    observation: "io_in_c_* 握手沿、随后的 D/TX 完成响应与状态变化；内部元数据更新不可直接观测（OP-4）"
    timing: "C 接收与完成响应的顺序/延迟待确认"
    source: "inputs/rtl/SinkC.sv"
    basis: inferred
    next_action: "取得 C 通道 opcode 定义（含 release/releaseData/probeAck）与错误传播合同"
  - id: FC-PCRD
    statement: "每个 io_pCrd_i_query_valid 的查询携带一致的 pCrdType[3:0]/srcID[10:0] 并等待对应 grant 输入；未获授权的查询不越权消耗信用，TX 使用信用与查询/授权一致"
    precondition: "复位释放，信用授予方按查询响应 grant"
    observation: "io_pCrd_0..15 query_valid/query_bits_pCrdType/query_bits_srcID、grant 输入及 TX 发射行为"
    timing: "信用查询/授权/回收与 TX 发射的对应关系待确认"
    source: "inputs/rtl/Slice_1.sv"
    basis: open
    next_action: "取得 pCrd 信用协议文档（查询、授权、回收与每类型额度）"
  - id: FC-PFT
    statement: "预取请求被安全准入且不破坏一致性；io_prefetch_train_*、io_prefetch_resp（仅 valid/ready，无负载，OP-3）与 io_cdp_triggers_*（valid 脉冲，无 ready）的字段与实际预取/命中/替换事件一致；预取 tag[31:0]/set[9:0] 到内部 tag/set 的转换见 SinkA.sv:48-51"
    precondition: "合法预取请求或命中/替换事件发生，prefetch 输出可被接收"
    observation: "io_prefetch_req/resp 握手沿、io_prefetch_train_valid 与 io_cdp_triggers_valid 有效沿字段及对应 D/目录事件；无负载响应端口只能确认完成不能确认识别信息（OP-3）"
    timing: "训练/响应发射时机与策略待确认"
    source: "inputs/rtl/MainPipe_2.sv"
    basis: inferred
    next_action: "确认预取训练/响应事件定义、pfSource/cdpPfDepth 语义与预取 tag/set 编码合同"
  - id: FC-HINT
    statement: "L1 hint 通道（io_l1Hint_valid/ready）在有效时报告与已处理请求/命中一致的 sourceId[7:0]、isKeyword、hasData、isDcache；无关流量不产生误导性 hint"
    precondition: "相关请求命中或带提示属性，io_l1Hint_ready 可变"
    observation: "io_l1Hint_valid 与握手沿字段"
    timing: "hint 发射时机待确认"
    source: "inputs/rtl/CustomL1Hint_1.sv"
    basis: open
    next_action: "取得 L1 hint 接口语义与触发条件合同"
  - id: FC-DIAG
    statement: "回填有效/延迟（布局仅 io_dataRefill_valid+latency[15:0]，无地址/事务身份，OP-1）、错误（valid/bits_valid/address[45:0]={tag[29:0],set[9:0],off[5:0]}，无身份字段，OP-1）、l2Miss 与 io_perf_0..16（无 perf_2，各 6 位寄存）在对应真实事件发生时正确上报，无事件时不产生虚假上报"
    precondition: "发生真实缺失/回填/错误事件；无事件时保持静默"
    observation: "io_dataRefill_valid/latency、io_error_valid/bits_valid/address[45:0]、io_l2Miss、io_perf_0..16_value 在时钟沿的取值；内部事件源不可直接观测（OP-4、OP-5）"
    timing: "寄存器打拍延迟、perf 计数窗口与 6 位溢出/饱和行为待确认"
    source: "inputs/rtl/Slice_1.sv"
    basis: open
    next_action: "取得 perf 事件定义、错误地址 46 位格式（含 address[7:6] 缺失，OP-1）与 dataRefill 延迟口径"
  - id: FC-RESET
    statement: "reset 为异步高有效（Slice_1.sv:2143-2152 使用 posedge clock or posedge reset 的寄存器在 reset 时回到常量复位值）；Slice_1 中并非所有寄存器都带复位分支（如 Slice_1.sv:2153 起的 always @(posedge clock) 寄存器）；复位期间与释放后的可观察输出值和在途事务清理范围需逐寄存器核对（OP-7）"
    precondition: "任意时刻施加/释放 reset"
    observation: "reset 有效期间与释放后各 valid 输出、寄存型 diag/perf 输出及首个新事务行为；无复位分支寄存器的行为无法仅靠端口确认（OP-7）"
    timing: "复位生效沿为异步高有效；在途事务取消语义与具体复位值待确认"
    source: "inputs/rtl/Slice_1.sv"
    basis: open
    next_action: "确认复位期间在途请求/响应（B/C/D/E/TX/RX）的取消与完成义务，以及无复位分支输出的初始值/终止条件"
  - id: FC-DFT
    statement: "boreChildrenBd_bore_*（array[5:0]、all、req/ack、writeen、be[7:0]、addr[12:0]、indata[147:0]、readen、addr_rd[12:0]、outdata[147:0]）与级联的 MBIST 访问按 RTL 行为工作；功能模式下 sigFromSrams_bore_0..17_*（ram_hold/ram_bypass/ram_bp_clken/ram_aux_clk/ram_aux_ckbp/ram_mcp_hold/cgen）保持安全值不破坏数据"
    precondition: "进入 MBIST/DFT 测试模式或功能模式；相应阵列地址合法"
    observation: "boreChildrenBd_bore_ack/outdata 与后续读回数据；18 组 bore 时钟门控控制输入的实际安全值缺少独立合同"
    timing: "MBIST 流水与 ack 延迟待确认"
    source: "inputs/rtl/L2Slice_1.sv"
    basis: open
    next_action: "取得 SRAM/MBIST/DFT 接口与 18 组时钟门控 bore 安全条件合同"
checkpoints:
  - id: CK-A-ADMIT
    requirement: FC-A-ADMIT
    stimulus: "在复位后按合法握手连续/背压提交不同 source 的 A 请求与预取请求"
    observation: "在上升沿保存 valid&&ready 的握手快照与被接受请求身份"
    comparison: "核对每个合法请求被接受且仅一次，背压期间无丢失/重复，prefetch 不与 A 冲突"
    completion: "每个已接受 A/预取请求在有限观察窗口内得到唯一后续响应（D/B/TX 或 train）；窗口结束仍有未响应请求判为丢失，不得因总线静默提前判过。"
  - id: CK-HIT-D
    requirement: FC-HIT-D
    stimulus: "先通过合法路径建立命中行，再发送可区分的读/写命中请求"
    observation: "在 D 握手沿保存 opcode/param/source/sink/denied/data/echo 快照与是否出现 TXREQ"
    comparison: "与独立期望（命中行数据/一致性状态与响应编码合同）逐字段比较，写后回读数据一致且无 TXREQ"
    completion: "每个命中请求恰好收到一次匹配身份的 D 握手，写命中后的回读在有限窗口内完成；窗口内出现对应 TXREQ 或重复/缺失 D 响应判失败。"
  - id: CK-MISS-LIFE
    requirement: FC-MISS-LIFE
    stimulus: "对未缓存行发起缺失请求，并在 MSHR 未决时对同线/异线再发请求，控制回填响应"
    observation: "在 TXREQ/TXRSP/TXDAT/RXDAT 及 D/B 握手沿保存事务身份与完成次数"
    comparison: "核对每个未决请求恰好完成一次、同线合并不丢不重、MSHR 最终释放且无悬挂"
    completion: "每个未决请求恰好完成一次；全部 MSHR 在有限窗口内释放，窗口结束后不得再有该事务的额外 D/TX 完成；悬挂或重复完成判失败。"
  - id: CK-TX
    requirement: FC-TX-PROTO
    stimulus: "在 TX ready 随机背压与 RX 延迟/错误响应下推进缺失与监听事务"
    observation: "在 TX 握手/等待沿保存字段稳定性与 txnID/dbID/tgtID 关联"
    comparison: "核对 valid&&!ready 期间载荷稳定、身份一致、RX 响应匹配正确且错误按合同传播"
    completion: "每笔 TX 事务在有限窗口内收到匹配的 RX 响应并推进或按合同重试/报错；窗口结束仍有未偿还 TX 事务判失败。"
  - id: CK-PROBE
    requirement: FC-PROBE
    stimulus: "对已缓存行注入 RXSNP，驱动匹配的 C 响应（含不同 dirty/state 变体）并观察 TX 回送"
    observation: "在 B/C/TX 握手沿保存地址、opcode、param、data 与状态变化效应"
    comparison: "与独立监听状态转换期望比较 opcode/param/data 与身份；监听未命中不改变无关行"
    completion: "每次 RXSNP 在有限窗口内完成 B→C→TX 闭环且各握手仅一次；窗口结束无未偿还监听判完成，无误改无关行。"
  - id: CK-RELEASE
    requirement: FC-RELEASE
    stimulus: "在合法探测后回送不同数据/标志的 C release/writeback"
    observation: "在 C 握手与后续 D/TX 完成沿保存字段与数据"
    comparison: "核对写回数据更新、完成恰好一次、corrupt/denied 按 opcode 传播"
    completion: "每个被接受的 C release/writeback 在有限窗口内恰好触发一次完成或 TX 响应；窗口内重复完成或始终无完成判失败。"
  - id: CK-PCRD
    requirement: FC-PCRD
    stimulus: "在背压/多 TX 类型下触发信用查询并控制 grant 时序"
    observation: "在 query_valid/grant 与 TX 发射沿保存 pCrdType/srcID 与授权状态"
    comparison: "核对查询-授权-发射一致、未授权不越权，且无多余查询"
    completion: "每次查询在有限窗口内得到对应 grant 或按合同撤销；未授权期间 TX 不发射，窗口后无悬挂查询。"
  - id: CK-PFT
    requirement: FC-PFT
    stimulus: "提交合法预取/A 命中与替换事件，控制 prefetch 输出 ready"
    observation: "在预取握手、prefetch_train 与 cdp_triggers 有效沿保存字段与触发源"
    comparison: "核对训练/响应字段与实际请求/命中/替换事件一致，且不破坏一致性"
    completion: "每个合同要求的预取/hint/CDP 事件在有限窗口内产生对应有效输出；无事件时窗口内保持静默，超窗缺输出判失败。"
  - id: CK-HINT
    requirement: FC-HINT
    stimulus: "在 hint ready 背压下触发带提示属性的命中/未命中请求与无关流量"
    observation: "在 io_l1Hint_valid 沿保存 sourceId/isKeyword/hasData/isDcache"
    comparison: "核对 hint 与实际事件一致，无关流量不产生错误 hint"
    completion: "每个符合条件的事件在有限窗口内产生一次 hint；无关流量窗口内无 hint；ready 背压解除后 hint 不得丢失。"
  - id: CK-DIAG
    requirement: FC-DIAG
    stimulus: "触发真实缺失/回填与（如可构造）错误事件，同时覆盖无事件空窗"
    observation: "在时钟沿保存 dataRefill/l2Miss/error/perf 输出"
    comparison: "核对上报仅在真实事件发生、地址/延迟/计数与独立期望一致，空窗无虚假上报"
    completion: "每个真实事件在有限窗口内对应一次上报，空窗内无上报；perf 计数与独立期望逐次对账，窗口结束仍缺上报判失败。"
  - id: CK-RESET
    requirement: FC-RESET
    stimulus: "在空闲与在途事务期间施加异步 reset 并释放，随后发新事务"
    observation: "reset 期间与释放后各 valid 输出及首个新事务结果"
    comparison: "核对复位值符合 RTL 定义、在途状态被清理且新事务行为正确"
    completion: "reset 有效期间输出回到可确认值；释放后有限窗口内新事务正常完成且无复位前在途事务的残留完成。"
  - id: CK-DFT
    requirement: FC-DFT
    stimulus: "按 RTL 入口发起 MBIST 读写请求并保持功能模式 bore 安全值"
    observation: "boreChildrenBd_bore_ack/outdata 与功能模式数据一致性"
    comparison: "核对 MBIST 读回与写入一致（如合同定义），功能模式不因 bore 控制破坏状态"
    completion: "每个 MBIST 请求在有限窗口内得到 ack/outdata；整个功能模式观察窗口内数据不受 bore 控制破坏；合同未定义前不得判为已检查。"
```
