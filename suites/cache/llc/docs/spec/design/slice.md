# slice（Slice_4）设计规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `Slice_4` · [来源与回归证据](../../../manifest/slice.json)

核对目录、访存、响应与重放路径。先清零全部输入，异步复位用立即写入并在组合稳定后检查输出。保留独立的上游返回身份、数据和时序比较。上游源标识与请求目标的合同仍须设计侧确认。

## 历史合同与证据范围（task-48）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 0. 文档状态与依据口径

- 阶段：需求分析与规划（输入盘点与验证范围约定）+ DUT 功能理解 + 功能规格分析（行为分组、功能点定义、检查点设计与来源复核）。本文件确定 DUT 身份、参数与版本、接口与可驱动/可观察边界、本层与父级责任边界、主要风险、覆盖目标与退出条件；第 8–10 节与文末 YAML 块给出 7 个功能组（FG）、25 条功能点（FC）、25 个检查点（CK）、观察点精度表（OBS-01..OBS-14）与规格复核对账。验证场景、事务环境与全量用例留在后续阶段，本阶段不运行 DUT、不声称已验证。
- 资料模式：`derive`。`UTProject(action="inspect")` 返回 `document_mode = "derive"`、`documents = {}`、`document_paths = null`。旧工作区自带的设计和验证模板没有给出独立合同，不能作为当前行为的证明。
- 依据状态：当前真实输入是 `inputs/rtl/` 下 35 个 staged RTL 文件（以及 `workspace.json` / `ucv.json` 的绑定元数据与 `COVERAGE-POLICY.json` / `ucagent-ut.yaml` 的覆盖策略）。因此行为要求只能按 RTL 推断标为 `inferred`，或对关键规则保持 `open`。要标 `confirmed`，必须由操作者在任务启动时提供并登记独立资料（如 CHI E.b 协议文本、OpenLLC/Slice 微架构合同或 `Slice.scala` 源码）后重新盘点。

## 1. 本次 DUT、参数与版本

| 项目 | 值 | 来源 |
|---|---|---|
| 逻辑身份 | `llc/slice`（suite `llc`） | `ucv.json`、`workspace.json` |
| 生成 top | `Slice_4`（Python 导出名 `Slice_4Dut`） | `ucv.json`、`ut_project/results/input_inventory.json` |
| 源码声明位置 | `XSCache/src/main/scala/openLLC/Slice.scala:27` | `workspace.json` 绑定元数据 |
| 基线样本 | `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen` | `workspace.json` 绑定元数据（非行为合同） |
| 上游版本 | XiangShan node009 `5c80ed989e73627875fc0d7ff03516daee0aec84` | 任务说明 |
| 样本实例 | `XSTop.chi_openllc_opt.slices_0` | `workspace.json` |
| 直接父实例 | `OpenLLC.slices_0`（line 2639）、`slices_1`（2752）、`slices_2`（2865）、`slices_3`（2978） | `workspace.json` |
| 验证状态 | `scaffold`（入口 `testbenches/slice/env.py` 仍为 `NotImplementedError`，不构成规格或通过证据） | `workspace.json`、`testbenches/slice` |
| 工程入口 | `ut_project`（`uv_project/workspace.json` 登记 `design_spec` / `verification_spec` / `tests` / `environment`），pytest 根见 `ut_project/pytest.ini` | `UTProject(action="scaffold")` |

### 1.1 RTL 与构建输入清单

- RTL 输入：`inputs/rtl/` 共 35 个 `.sv` 文件，按 `COVERAGE-POLICY.json` 合计 38,269 物理行；所有文件由 `CIRCT firtool-1.149.0` 生成。
- 顶层：`inputs/rtl/Slice_4.sv`（`module Slice_4`，第 46–156 行为端口表，共 3746 行）。
- 子模块（均在同一 35 文件清单内）：`RXREQ`、`TXREQ_4`、`RXRSP_4`、`TXRSP_4`、`RXDAT_4`、`TXDAT_4`、`TXSNP`、`Directory_4`、`SubDirectory`、`SubDirectory_1`、`DataStorage_4`、`RequestBuffer_4`、`RequestArb_4`、`MainPipe_5`、`RefillUnit`、`MemUnit`、`ResponseUnit`、`SnoopUnit`、`FastArbiter_118/119/121`、`MaxPeriodFibonacciLFSR_2`、`SRAMTemplate_397..402`、`array_131072x512`、`array_2048x10`、`array_2048x290`、`array_8192x15`、`array_8192x432`、`array_8192x48`。
- 构建配方（`ucagent-ut.yaml` `runtime_options.ut_native_build_recipe`）：`source_file = inputs/rtl/Slice_4.sv`、`top = Slice_4`、`filelist` 为其余 34 个 RTL 文件（无重复、无缺失）、`jobs = 2`、`timing = false`、`build_timeout = 3600`、`rtl_defines = []`、`include_dirs = []`。
- 缺失构建输入与范围外依赖：`ut_project/results/input_inventory.json` 未列出缺失文件；配方列出的 35 个 RTL 文件在 `inputs/rtl/` 均存在。该盘点结果**不包含** `outside_review_count` / `outside_review_files` 字段（表示未报告审阅范围外的构建依赖）；这不等于已声明无范围外依赖，也不等于这些 RTL 已被独立规格审阅。
- 独立文档：`input_inventory.json` 中 `documents = {}`；`XSCache/src/main/scala/openLLC/Slice.scala` 仅在绑定元数据中引用，未在本次输入中提供，无法作为可读输入证据。

### 1.2 配置与关键几何（从 RTL 推断，basis: inferred）

RTL 为固定配置生成代码，未发现 Verilog `parameter` 或 `localparam`；下列配置由位宽与实例规模推断：

| 项目 | 推断值 | RTL 证据 |
|---|---|---|
| 自目录（self directory） | 16 路 × 8192 sets，27-bit tag；每路 meta 3 bit（valid/dirty/stash）；每 set 15-bit replacer 状态 + LFSR | `Directory_4` / `SubDirectory_1`：`io_read_bits_self_tag[26:0]`、`self_set[12:0]`；`array_8192x432`（16×27）、`array_8192x48`（16×3）、`array_8192x15`（replacer）；`MaxPeriodFibonacciLFSR_2` |
| 客户端目录（client directory） | 10 路 × 2048 sets，29-bit tag；每路 meta 1-bit valid | `SubDirectory`：`clients_tag[28:0]`、`clients_set[10:0]`；`array_2048x290`（10×29）、`array_2048x10`（10×1）；`FastArbiter`/LFSR 替换 |
| 数据存储 | 16 路 × 8192 sets × 512 bit（64B cache line，拆为 2×256-bit beat） | `DataStorage_4`：`readIdx = {way[3:0], set[12:0]}` 17 bit；`SRAMTemplate_402` → `array_131072x512` |
| 地址切分 | `tag = addr[47:21]`（27b）、`set = addr[20:8]`（13b）、`bank = addr[7:6]`（2b）、`off = addr[5:0]`（6b）；客户端视图 `clients_set = addr[18:8]`、`clients_tag = addr[47:19]` | `RXREQ` 118–121 行；`Slice_4` 中 `reqArb` 的 `clients_*` 连接 |
| 请求 ID | `reqID = {1'b0, bank[1:0], id_pool[8:0]}`；`id_pool` 每次 `task_ready & req_valid` 加 1（reset 清 0） | `RXREQ` 89–95、123 行 |
| 内部表/队列深度 | `RequestBuffer_4` 8 项；`MemUnit` / `RefillUnit` / `ResponseUnit` / `SnoopUnit` 各 16 项；`MainPipe_5` 流水 s2→s6（5 级） | 各模块 `buffer_0..7/15` 与 `task_s2..s6`；`respInfo_0..15`、`memInfo_0..15`、`refillInfo_0..15` |
| 复位 | 异步高有效 `reset`（`always @(posedge clock or posedge reset)`）；复位释放后目录 meta/replacer 逐 set 清零：client 2048 拍（`resetIdx` 自 `11'h7FF`）、self 8192 拍（自 `13'h1FFF`），完成后 `resetFinish=1`，此前 `io_read_ready_0 = 0`；数据阵列无复位 | `SubDirectory` 209/244–280/436–448 行；`SubDirectory_1` 341/411–496/849–939 行；`DataStorage_4` 与 `array_*` |

## 2. 接口与可驱动/可观察边界

顶层 `Slice_4` 的全部信号均为 CHI 通道与 2 个 1-bit 边带输出（端口表见 `inputs/rtl/Slice_4.sv:46-156`）：

| 方向 | 前缀 | 类型 | 主要字段（位宽） | 说明 |
|---|---|---|---|---|
| 上游→本层（输入） | `io_in_tx_req_*` | req (valid/ready) | tgtID/srcID(11), txnID(12), opcode(7), size(3), addr(48), allowRetry, order(2), pCrdType(4), memAttr_*(5), snpAttr, expCompAck | 上游请求入口；`io_in_tx_req_ready` 为输出 |
| 上游→本层（输入） | `io_in_tx_rsp_*` | rsp (valid) | srcID(11), txnID(12), opcode(5), dbID(12) | 上游响应/ snoop 完成回执入口（无 ready） |
| 上游→本层（输入） | `io_in_tx_dat_*` | dat (valid) | srcID(11), txnID(12), opcode(4), resp(3), dataID(2), data(256) | 上游写/带数据请求入口（无 ready） |
| 本层→上游（输出） | `io_in_rx_rsp_*` | rsp (valid/ready) | tgtID/srcID(11), txnID(12), opcode(5), resp(3), fwdState(3), dbID(12), pCrdType(4) | 响应通道；`io_in_rx_rsp_ready` 为输入 |
| 本层→上游（输出） | `io_in_rx_dat_*` | dat (valid/ready) | tgtID/srcID(11), txnID(12), homeNID(11), opcode(4), resp(3), dataSource(4), dbID(12), dataID(2), be(32), data(256), dataCheck(32) | 数据通道（64B line 分 2 拍）；`io_in_rx_dat_ready` 为输入 |
| 本层→上游（输出） | `io_in_rx_snp_*` | snp (valid/ready) | txnID(12), fwdNID(11), fwdTxnID(12), opcode(5), addr(45), doNotGoToSD, retToSrc | snoop 通道；`io_in_rx_snp_ready` 为输入 |
| 本层→下游（输出） | `io_out_tx_req_*` | req (valid/ready) | 同 `io_in_tx_req_bits_*`，含 addr(48)/opcode(7)/txnID(12)/tgtID/srcID(11)/order(2)/pCrdType(4)/memAttr_* | 向下游内存的请求；`io_out_tx_req_ready` 为输入 |
| 本层→下游（输出） | `io_out_tx_dat_*` | dat (valid/ready) | 同 `io_in_rx_dat_bits_*` | 向下游写数据（2×256-bit）；`io_out_tx_dat_ready` 为输入 |
| 下游→本层（输入） | `io_out_rx_rsp_*` | rsp (valid) | srcID(11), txnID(12), opcode(5), dbID(12) | 下游响应入口（无 ready） |
| 下游→本层（输入） | `io_out_rx_dat_*` | dat (valid) | srcID(11), txnID(12), opcode(4), resp(3), dataID(2), data(256) | 下游读数据入口（无 ready） |
| 边带输出 | `io_snpMask_0` | 1 bit | 当前 snoop 任务的 `snpVec_0` | `TXSNP` 直通（`TXSNP.sv:36`） |
| 边带输出 | `io_l3Miss` | 1 bit | `|{respInfo_i_valid & respInfo_i_is_miss, i=0..15}` | `Slice_4.sv:3728-3744` 的组合 OR |

### 2.1 内部功能块与数据流（从 RTL 推断）

- 请求入口：`rxreqUp`（`RXREQ`）做地址切分与 `reqID` 分配 → `reqBuf`（`RequestBuffer_4`，8 项）→ `reqArb`（`RequestArb_4`）在 `busTask` 与 `refillTask` 间仲裁，并通过 `blockEntrance` 对新任务做保守阻塞（前级 set[10:0] 相同、后级完整地址相同、reqID 相同或与 `memInfo` 冲突时阻塞），随后发 `dirRead_s1` 与 `taskToPipe_s2`。
- 目录与主流水：`directory`（`Directory_4` = `SubDirectory` client 10 路 + `SubDirectory_1` self 16 路）读延迟到 s3 返回；`mainPipe`（`MainPipe_5`，s2–s6）按 opcode 分类请求（RTL 中 `readUnique`=`7'h7`、`readNotSharedDirty`=`7'h26`、`cleanShared`=`7'h8`、`cleanInvalid`=`7'h9`、`makeInvalid`=`7'hA`、`makeUnique`=`7'hC`、`writeCleanFull`=`7'h17`、`writeBackFull`=`7'h1B`、`stashOnceShared`=`7'h22`、`writeEvictOrEvict`=`7'h42` 等），产生目录写回、snoop、refill、内存操作与响应分配。
- 数据与内存：`dataStorage`（`DataStorage_4`）按 `{way,set}` 读写 512-bit line（读有 s1/s2 流水，写有 write buffer）；`refillUnit`（16 项）接收下游读数据、snoop 响应与 bypass 数据并向 `reqArb` 发起 refill 任务；`memUnit`（16 项）向 `io_out_tx_req/dat` 发下游请求并接收 `io_out_rx_rsp/dat`，对同 `{tag,set}` 且 opcode=`7'h1D` 的请求做冲突屏蔽。
- 响应与 snoop：`responseUnit`（16 项）从主流水 s4/s6、下游 rsp/dat、bypass 汇聚并驱动 `io_in_rx_rsp/dat`；`snoopUnit`（内部 16 项）消费 `snoopTask`、`respInfo_0..15` 与上游 `io_in_tx_rsp` 回执，经 `txsnpUp` 驱动 `io_in_rx_snp`。
- 通道适配：`TXREQ_4` 将内部 `{set,bank,tag}` 还原为 `{tag,set,bank,6'h0}`；`TXSNP` 输出 `opcode[4:0]` 与 `{tag,set,bank,3'h0}`（45 bit 地址）并直通 `snpMask_0`；`TXDAT_4` 将 512-bit line 拆成两拍输出（`dataID = 0` 后 `2`、`be = 32'hFFFFFFFF`、每字节 `dataCheck = ~^byte`、同任务 opcode 恒为 `chiOpcode[3:0]`）；`RXRSP_4`/`RXDAT_4` 把下游 5/4-bit opcode 零扩展到 7-bit。
- 观察限制：除上述顶层端口与 `io_snpMask_0` / `io_l3Miss` 外，内部队列、流水级、目录内容、替换状态不直接导出，只能通过合法外部 CHI 事务间接驱动和观察；覆盖率必须由真实运行的原生计数器与实际比较共同证明。

### 2.2 独立参考模型实现与适用边界（reference_model_implementation）

- 实现位置：`ut_project/env/__init__.py` 的 `SliceOracle`，由 `ORACLE_CONFIG`、`ORACLE_RULES`、`ORACLE_OPEN_BOUNDARIES` 给出机器可读的固定配置、规则来源/适用域与未证明边界；调用输入仅来自已校验 `SliceRequest`、独立数据/状态或路径标志，不读取 DUT actual。
- fixture 入口与生命周期：`ut_project/conftest.py` 注册公开 `oracle` fixture，每次用例激活都新建独立 `SliceOracle` 实例，并在 `finally` 中调用 `close()`，正常退出与异常退出都执行清理；`env` fixture 依赖并把同一实例传入 `SliceEnv`，模型实现仍保留在 `ut_project/env/__init__.py`，不搬入根文件。
- 固定配置：`ORACLE_CONFIG` 记录 self 16 ways × 8192 sets × 27-bit tag、client 10 ways × 2048 sets × 29-bit tag、512-bit line/256-bit beat、64B line/32B beat、9-bit `id_pool`、12-bit `reqID` 与 16 项响应表。该配置与 §1.2 一致，均为 staged RTL 推断。
- 无状态/有状态接口：`split_addr`、`align_addr`、`snoop_addr`、`alloc_req_id`、`next_pool_index`、`data_check`、`expected_data_beat`、`downstream_opcode`、`expected_downstream_request`、`l3_miss` 与 `snp_mask` 形成可调用模型；`mismatches` 只比较调用方传入的 expected/actual 映射，不用 actual 生成 expected；`closed`/`close()` 只记录逐例生命周期，当前公式本身无跨例可变状态。
- 状态含义：`id_pool` 表示复位清零、每次受理后模 512 增加的请求序号；`l3_miss` 是 16 项中任一 `valid && is_miss` 的组合 OR，项目释放后应重算；`snp_mask` 直接取单 peer `snpVec_0`，不由握手 valid 推导。
- 下游路径含义：普通路径使用 `txnID=reqID`、64B 对齐、`size=6`、`allowRetry=1`、`order=0`、属性清零，并按候选动作表给出 opcode `7'h4` 或 `7'h1D`；`data_unready` 的 self-hit urgent-read 路径使用原 `txnID`、`tgtID=srcID`、opcode `7'h4`、`size=6`、`allowRetry=1`、`order=0`，其余属性和 `expCompAck` 清零。
- 未覆盖范围：OR-4 完整目录/一致性状态机、OR-7 跨通道路由配对状态机、OR-8 并发合并模型、OR-9 完整响应义务映射和 OR-12 复位/sweep 时序仍不由此类冒充；这些继续由后续专例或独立台账处理。

| 规则 id | 可调用判据 | staged RTL 来源 | 输入身份/单位 | OPEN 边界 |
|---|---|---|---|---|
| `OR-2-ADDR-PROJECTION` | `split_addr` / `align_addr` / `snoop_addr` | `RXREQ.sv:118-123`、`TXREQ_4.sv:47`、`TXSNP.sv:33` | 48-bit 地址按 bit 切分；下游保留高 42 bit 并清 6 bit；snoop 输出 `{addr[47:6],3'b000}` | O-1 对齐/别名语义；OBS-08 零化 `addr[5:3]` 的合法性 |
| `OR-3-REQ-ID` | `alloc_req_id` / `next_pool_index` | `RXREQ.sv:89-95,123` | `reqID={1'b0,bank[1:0],pool[8:0]}`；pool 为受理序号模 512 | O-1 回绕冲突/合法在途数；OBS-03 完整内部可观察性 |
| `OR-5-DATA-BEAT-CHECK` | `data_check` / `expected_data_beat` | `TXDAT_4.sv:189-268` | 256-bit beat；`dataID` 0 后 2；byte enable 全 1；`dataCheck[i]=~^data_byte[i]` | O-1 校验/fwdState 语义；OBS-10 外部协议合同 |
| `OR-6-DOWNSTREAM-REQUEST` | `downstream_opcode` / `expected_downstream_request` | `MainPipe_5.sv:470-476,801,1386-1390`、`ResponseUnit.sv:3482-3497,8527-8534`、`MemUnit.sv:7395-7418` | 已校验请求 + 已分配 reqID + 路径标志；输出 48-bit 地址、7-bit opcode、12-bit 身份 | O-1/O-2 动作表与字段改写语义；路径前提只在模型内检查 |
| `OR-10-SNPMASK` | `snp_mask` | `TXSNP.sv:36` | 当前任务的 1-bit `snpVec_0` | O-6/OBS-06 消费者采样拍与多 peer 语义 |
| `OR-11-L3MISS` | `l3_miss` | `Slice_4.sv:3728-3744` | 每项 `(valid,is_miss)` 状态对，OR 化简为 1 bit | O-6/OBS-07 外部采样语义与逐项可观察性 |

## 3. 责任边界与上下游

| 行为域 | 本层（Slice_4）责任 | 父级 / 外部承接 | 合法输入前提与观察点 | 依据状态 |
|---|---|---|---|---|
| 地址切分与请求编码 | `RXREQ` 将 `addr` 切为 self/client 视图的 tag/set/bank/off 并分配 12-bit `reqID`；`TXREQ_4` 反向还原地址 | 父级 `OpenLLC`（`slices_0..3`）负责跨切片路由、选择与汇聚；测试环境负责上游 CHI 激励 | 输入满足 ready/valid 保持；本层在 `io_in_tx_req_valid && ready` 接受 | inferred |
| 请求接入、保序与仲裁 | 8 项 `RequestBuffer_4` 缓存；`RequestArb_4` 仲裁 `busTask`/`refillTask`，`blockEntrance` 对同 set/地址/reqID/在途 memInfo 保守阻塞；输出背压由 ready/valid 传递 | 跨 slice 排空与端到端顺序由父级/上层保证；不保证本文件之外的多切片合并 | 端口背压合法；有限窗口内必须查清已接受请求是否完成（有界完成） | inferred；协议级顺序/信用约束 open |
| 目录查找与更新 | `Directory_4` 在 s1 读 self/client 目录、s3 返回命中与 meta；`MainPipe_5` 生成 meta/tag 写回与替换；复位后 sweep 清零 | CHI 一致性、目录语义（self/client 状态定义）、多 client 一致性交互由独立协议/架构合同承接 | 目录结果只在内部可见，须由外部响应/数据/内存行为间接核对；命中/缺失/替换行为须设计可区分激励 | inferred；独立合同 open |
| 数据存取与 refill | `DataStorage_4` 读/写 64B line（含 write buffer bypass 与两拍流水）；`RefillUnit` 汇总下游读数据、snoop 响应与 bypass 数据并回收 refill buffer | 上层缓存/存储一致性（数据正确性的最终仲裁）由系统层承接；下游内存数据由测试环境模型提供 | 读数据须与先前写入/下游返回一致；64B line 拆 2×256-bit，字节覆盖与 `be`/`dataCheck` 可观察；数据阵列无复位，读前须有初始化或写入 | inferred |
| 下游内存访问 | `MemUnit` 生成 `io_out_tx_req/dat`，接收 `io_out_rx_rsp/dat`；同 `{tag,set}` 且 opcode `7'h1D` 冲突屏蔽 | 下游内存/互联模型的响应时序、错误语义与完成义务由环境模型及独立内存合同承接 | 下游模型须按 CHI 语义回复；本层在 `io_out_tx_*` 观察请求，在 `io_out_rx_*` 消费响应；请求/响应匹配需逐身份核对 | inferred；内存语义 open |
| 上游响应与完成 | `ResponseUnit` 汇聚主流水 s4/s6、下游 rsp/dat、bypass，经 `TXRSP_4`/`TXDAT_4` 输出 `io_in_rx_rsp/dat`；维护 `respInfo` 与 `io_l3Miss` | 上游请求者的最终完成判定由系统级/测试预期承接 | 观察 `io_in_rx_rsp_valid && ready`、`io_in_rx_dat_valid && ready`；核对 txnID/dbID/tgtID/srcID/opcode/resp/data 及两拍配对 | inferred |
| Snoop 与回执 | `SnoopUnit` 消费 `snoopTask` 与 `respInfo`，在 `io_in_rx_snp` 发 snoop（`TXSNP` 含 `io_snpMask_0`），接收 `io_in_tx_rsp` 回执（如 `rxrspUp` opcode 匹配） | 被 snoop client 的响应行为由测试环境/上游模型提供；多 client snoop 掩码语义由父级/协议承接 | 当前配置 `snpVec_0`/`snpMask_0` 仅 1 bit（单 snoop 目标）；snoop 地址为 `{tag,set,bank,3'h0}`；须确认回执与 snoop 对应 | inferred；单/多 client 语义 open |
| 状态边带输出 | `io_l3Miss = OR_i(respInfo_i_valid & respInfo_i_is_miss)`；`io_snpMask_0 = snoopTask.snpVec_0` | `io_l3Miss` 是否作为性能统计/上层控制由外部消费者定义 | 仅 1-bit 可观察；其采样时机（pipeline 拍）与是否代表所有 miss 尚缺独立定义 | inferred；外部合同 open |
| 复位与取消 | 异步高有效 `reset`；释放后 self/client 目录 sweep 完成前阻塞目录读（`resetFinish`） | 复位保持时长、复位期间/在途请求取消语义与系统级置位由上层/独立合同承接 | 需验证复位后首请求延迟、无残留响应/数据、sweep 完成后可接受；复位时的在途取消尚未确认 | inferred；取消语义 open |

### 3.1 合法输入域（当前可确定与待确认）

- 可从 RTL 确定：端口位宽与字段编码；通道使用 valid/ready 或仅 valid；`size`/`addr` 的 tag/set/bank/off 切分；`io_in_tx_rsp` 与 `io_in_tx_dat` 无 ready；`snpVec_0`/`snpMask_0` 仅 1 bit；异步高有效 `reset`；复位后 sweep 约 8193 拍（self）后目录读才允许。
- 仍需独立资料确认（`open`）：CHI E.b 的 opcode 合法组合、请求/响应/snoop 的时序与信用约束、地址对齐与 size 语义、多切片交互、在途复位/取消语义、下游内存与 peer 响应的合法时序/错误语义、`io_l3Miss` 与 `io_snpMask_0` 的外部语义。未确认前不得把 RTL 分支反推成“需求全集”，也不得把非法或协议未定义组合当作正常功能反例。

## 4. 主要风险

1. **缺少独立规格资料**：`document_mode = derive` 且 `documents = {}`；`Slice.scala` 未随输入提供，根 `docs/spec/*` 只是套件脚手架。所有行为要求只能 `inferred`/`open`，存在“以 RTL 自身作 oracle”的同源风险，且无独立依据证明与 CHI E.b / OpenLLC 架构一致。
2. **规模大且自动生成**：35 个 RTL 文件、38,269 行，单文件 `ResponseUnit.sv` 约 413 KB、`MemUnit.sv` 约 359 KB、`RefillUnit.sv` 约 281 KB、`Slice_4.sv` 约 194 KB；原生 line 99% / branch 99% / toggle 90% 的覆盖目标对有限顶层端口驱动极难，可能出现大量不可达或难以激活的内部状态/分支。
3. **复位 sweep 与未复位阵列**：目录 meta/replacer 通过 ~8193 拍逐 set 清零，期间 `io_read_ready_0=0`；数据阵列无复位（未初始化读可能为 0/X）。若测试不等待 sweep 就发请求，会误判为功能失败或长期提前结束。
4. **内部不可直接观察**：只有顶层 CHI 通道与 2 个 1-bit 边带；目录命中、替换、队列占用、冲突屏蔽、pipeline 冒险均不可直接采样。检查必须依靠合法外部事务、独立预期与有界完成，不能依赖内部层次探针对齐实现。
5. **保序/冒险与有界完成**：`RequestArb_4` 的 `blockEntrance` 会因同 set[10:0]、同地址、同 reqID、在途 `memInfo` 阻塞新任务；队列 8/16 项且下游/上游背压均可阻塞。若激励不满足流控或未配置下游响应，可能死锁或留下未偿还事务，不能算 PASS。
6. **ID 复用与身份匹配**：`RXREQ` 的 `id_pool` 只有 9 bit，每 512 次请求回绕；同时存在 `txnID` 与 `reqID` 两套身份，snoop/data/response 还需与 `txnID`/`dataID` 配对。需设计不冲突的并发 ID 与回绕测试，避免假通过或误匹配。
7. **64B 分拍与数据校验**：`TXDAT_4` 固定 `dataID=0` 后 `2`、`be=32'hFFFFFFFF`、`dataCheck` 为逐字节反相奇偶校验、`opcode=chiOpcode[3:0]`；两拍顺序、背压保持、`dataCheck` 与数据一致性需要独立检查，不能只看 valid。
8. **Snoop/一致性语义不明**：`peerRNs_hit` 依赖 `|srcID`、client 目录 10 路与 self 目录 16 路的真实语义尚无独立合同；单核配置下 `snpVec_0`/`snpMask_0` 仅 1 bit，多 client/多切片行为不可由本层单独证明。
9. **边带输出定义薄弱**：`io_l3Miss` 是 16 个 `respInfo` 的 OR（带 valid 与 `is_miss`），只在特定拍有效，不能简单当作“任意 miss 事件”；`io_snpMask_0` 仅是当前 snoop 任务的 `snpVec_0`。若上层有其它采样时机约定，当前无独立依据。
10. **构建与覆盖可行性**：Verilator 编译 38k 行且默认 `jobs=2`、`timing=false`；首次构建时间与覆盖插桩成本可能高。`ut_line_coverage=true`，若原生覆盖缺失需先排查采集而不是跳过。

## 5. 覆盖目标与判定口径

- **原生阈值**（`COVERAGE-POLICY.json` / `ucagent-ut.yaml`）：`line >= 99%`、`branch >= 99%`、`toggle >= 90%`。以当前完整运行通过 `CoverageInfo` 读取的原生计数为准，不能用旧运行或估算值代替。
- **功能覆盖**（`COVERAGE-POLICY.json`）：`mode = toffee-default-goals`，`default_goal = 100`，作用于每个正权重 cover group、cover point 与 cross（除非验证合同显式声明其它目标）。
- **必测场景与缺口复核**：保持 `required_scenarios_and_gap_review = unchanged`；行为矩阵中的必测场景、检查点与结果域必须有真实运行与逐项处置，不得删减。
- **判定方式**：覆盖改进使用原生 `coverage_batch` 预检（`ut_coverage_batch_preflight=true`）；正式结果使用带签名的完整 `RunToffee`；验收仍以原始 `Check` 门槛为准。不得绕过检查、手工跳过阶段或放宽阈值。
- **缺口处置**：行/分支/toggle 或功能 bin 的零点必须按 `guide_doc/ut_coverage.md` 区分为 `gap`、`justified` 或 `optional`，并给出独立依据（要求缺失 / 用例缺失 / 观察缺失 / 有据不适用）。不得靠删 bin、降低 goal、缩小 cross 或扩大排除范围取得绿色。必验缺口阻止通过并进入最终报告。
- **可行性说明**：在缺少独立规格、内部不便观察且端口有限的条件下，99/99/90 与功能 100% 可能无法全部达成；若无法达成，应如实报告实际计数与缺口，而不是修改目标或伪造采样。

## 6. 退出条件（两种交付）

### 6.1 (a) 全量硬件验收（必须真实 DUT 仿真通过）

满足以下全部条件才可宣称本 DUT 的全量验证通过：

1. **构建与输入一致**：`BuildToffeeDUT` 按登记配方（`source_file=inputs/rtl/Slice_4.sv`、`top=Slice_4`、34 文件 filelist、`jobs=2`、`timing=false`）产出/复用与当前输入、配方匹配的原生包，构建证据满足要求（如 `package-files`）；输入或配方变更后先重建，旧失败/超时/残留记录保留。
2. **规格与依据完整**：`docs/spec/design/slice.md` 与 `docs/spec/verification/slice.md` 完成并经 Check；每条行为要求具备 `source` 与 `basis`（`confirmed` 只能引用任务启动时已提供且未变化的独立资料，当前若仍无独立资料则只能 `inferred`/`open`）；`inferred`/`open` 要求不得当作已确认通过，关键规则未定应保持 OPEN 并阻止全量验收通过。
3. **场景与比较执行**：所有要求的 active 场景在真实 DUT 上按当前 seed 执行；每个 `planned` 行为矩阵单元都有实际 `ut_check` 比较；独立 oracle 不照抄 RTL；checker 有注错自检且失败保留；不存在 `assert False`/占位/常量断言/不可达激励等空模板。
4. **真实结果判定**：所有必测场景与 `ut_check` 真实通过；任何真实 DUT 失败保留 FAIL 并按 `guide_doc/ut_results.md` 归因（含真实节点、波形窗口/信号、根因证据），不得改判或掩盖；存在必测缺失或真实 FAIL 时不得声明硬件通过。
5. **覆盖达标**：以当前完整原生 `RunToffee` 结果为准，原生 line ≥ 99%、branch ≥ 99%、toggle ≥ 90%；每个正权重 cover group / point / cross 达到合同声明目标（默认 100%）；所有未命中零点有逐项处置且必验缺口为零；保留 required scenarios 与 gap review。
6. **交付汇总与门禁**：`UTProject(action="summary")` 生成的 `docs/Report.md` 与 `docs/delivery-summary.json` 对齐当前证据；所有原始 `Check` 门槛通过；未绕过、跳过或放宽任何门禁；残余项按 closure 要求列明影响、承接方、关闭条件与阻塞状态。

### 6.2 (b) 有限范围报告交付（如实披露未完成范围与残余）

仅当用户/设计负责人明确接受有限范围，且无法在本次预算内完成 (a) 时，可按以下要求交付报告，但**不构成硬件验收通过**：

1. 明确披露已执行与未执行范围：逐例列出实际运行的 nodeid（真实 DUT、seed=1）、PASS/FAIL/UNCERTAIN/未运行计数；未运行或不可观察的范围单列，不能以“登记残余”或“工作流结束”代替已验证。
2. 如实给出覆盖：报告原生 line/branch/toggle 实际值与功能覆盖各正权重 group/point/cross 的实际值及目标差距；逐项列出缺口 selector 及依据（缺要求 / 缺用例 / 缺观察 / 有据不适用），不删除或缩小目标来美化。
3. 保留并归因真实失败：所有 FAIL 保留原始运行/波形/日志证据，按 `ut_results.md` 保存 CASE；未确认根因的保持 OPEN；不得把设施错误伪装为 DUT 通过，也不得把真实失败降级为“残余”而豁免。
4. 残余清单：每项写明原因、影响、证据引用、责任层/承接方（父级 OpenLLC、上游/下游模型、独立规格 owner）、下一实验或关闭条件、是否阻塞。
5. 指出缺少的权威输入：本轮无独立 CHI E.b / OpenLLC / Slice 微架构资料（`documents={}`，`Slice.scala` 未提供），以及需要操作者补齐或确认的事项（见第 7 节）。
6. 声明报告交付与硬件验收的区别，并列出重新进入 (a) 所需的补充输入/工作项。

### 6.3 两种交付的关系

- (b) 是如实披露未完成范围与残余的报告交付方式，不替代 (a)，也不能把 OPEN/inferred 要求或真实 FAIL 宣称为通过。
- 只有在完整满足 6.1 后，才可把本 DUT 的结论写为全量硬件验收通过；否则最终结论保持 INCOMPLETE/FAIL 并明确下一步。
- 任何输入、RTL、配方或规格变化后，按变更影响重新构建、复验受影响项并刷新证据绑定；历史原件不可覆盖或删除。

## 7. 依据、未确认项与下一步

当前唯一可核实的独立输入是 staged RTL（`inputs/rtl/` 35 文件）与覆盖/绑定配置；不存在独立行为规格文档。以下关键项保持 `open`，不得在后续阶段伪装为 `confirmed`：

| 编号 | 缺少的资料/决定 | 影响 | 当前证据/现状 | 关闭条件 / 下一步 |
|---|---|---|---|---|
| O-1 | 独立 CHI E.b 协议规范（opcode 语义、通道时序、信用/顺序、对齐与 size、错误语义） | 无法独立判定请求/响应/snoop 的合法组合与 expected | `input_inventory.json` `documents={}`；仅 RTL 推断 | 操作者提供 CHI E.b 文本并登记 `runtime_options.ut_documents`，重启后 `UTProject(action="inspect")` 复核，再修订 basis |
| O-2 | OpenLLC / Slice 微架构合同（self/client 目录语义、替换、一致性动作选择、跨 slice 责任） | directory hit/miss、client 10 路语义、替换与 snoop 预期只能从 RTL 反推 | `Slice.scala` 未随输入；仅有 35 个生成的 `.sv` | 提供 Slice/OpenLLC 设计文档或 Chisel 源码并重启盘点 |
| O-3 | `XSCache/src/main/scala/openLLC/Slice.scala` 源码 | 无法核对生成 RTL 对应的参数与 Chisel 断言/注释 | `workspace.json` 仅登记路径，工作区无该文件 | 操作者补齐源目录并重新盘点 |
| O-4 | 复位取消/保持合同（在途请求、未完成内存事务在 reset 时的终态；sweep 完成后首请求保证） | reset 场景预期与完成义务无法独立确定 | RTL 显示 ~8193 拍 sweep 与 `resetFinish` 门控；取消语义未定义 | 提供复位/系统合同或由设计 owner 书面确认；先测可观察的复位后延迟与无残留响应 |
| O-5 | 下游内存 / peer 响应模型合同（合法响应时序、错误码、数据粒度、是否允许延迟与重排） | 下游 `io_out_rx_*` 激励合法性与完成判定 | MemUnit/RefillUnit 仅给出内部接口；无外部协议文本 | 提供内存/互联接口合同；在测试环境中实现独立受约束响应模型并核对 |
| O-6 | `io_l3Miss` 与 `io_snpMask_0` 的外部消费者约定（采样拍、语义、是否代表全部 miss） | 边带断言可能过强或过弱 | `io_l3Miss` = 16 个 `respInfo` 的 OR；`io_snpMask_0` = `snpVec_0`；无消费者文档 | 提供上层消费者定义或由 owner 确认；否则只做可证的结构性/条件性观察并保留 open |
| O-7 | 构建与原生覆盖可行性确认（Verilator 配方 jobs=2、timeout=3600、line coverage 开启） | 影响后续构建/覆盖阶段时间预算与采集 | 尚未构建/运行；`ut_line_coverage=true` | 在构建阶段按登记配方执行 `BuildToffeeDUT` 并核查构建证据；如失败按诊断保留日志并请操作者处理配方/窗口 |

## 8. 行为要求与检查点（FG → FC → CK）

本节从 staged RTL 与真实实例层次（`Slice_4` 及其子模块）双向建立候选行为清单，全部按 `guide_doc/ut_contracts.md` 标为 `inferred` 或 `open`；当前无独立行为文档（`documents={}`），不得声称任何一条已 `confirmed` 或已验证。以下为结构化要求的人读摘要，机器字段以文末 `kind: design` YAML 块为准。

### 8.1 时钟、复位与通道时序总览（推断）

- 顶层只有单时钟 `clock` 与异步高有效复位 `reset`（`inputs/rtl/Slice_4.sv:46-48`）；各状态寄存器 `always @(posedge clock or posedge reset)`，复位时同步清零控制/有效状态，`inputs/rtl/RXREQ.sv:90-95` 等可对照。
- 顶层 4 个带 ready 的握手通道：`io_in_tx_req`（ready 由 8 项 `RequestBuffer_4` 占用决定）、`io_in_rx_rsp`（ResponseUnit/TXRSP 驱动）、`io_in_rx_dat`（ResponseUnit/TXDAT 驱动）、`io_in_rx_snp`（SnoopUnit/TXSNP 驱动）、`io_out_tx_req`（MemUnit/TXREQ 驱动）、`io_out_tx_dat`（MemUnit/TXDAT 驱动）。带 ready 通道的 payload 在 `valid=1 && ready=0` 时保持稳定，仅在 `valid && ready` 的上升沿视为一次传输（`TXDAT_4` 的 `beatValids` 与 `io_task_ready_0` 见 `inputs/rtl/TXDAT_4.sv:89-124,269`）。
- 无 ready 的输入通道：`io_in_tx_rsp`、`io_in_tx_dat`、`io_out_rx_rsp`、`io_out_rx_dat` 始终被采样，无背压反馈；对应内部 16 项表（ResponseUnit/RefillUnit/MemUnit/SnoopUnit）用 `freeVec` 选空位，满时 `canAlloc = valid & |freeVec` 为 0 即静默丢弃（`inputs/rtl/ResponseUnit.sv:1441-1445`、`inputs/rtl/MemUnit.sv:1592-1595`）。因此“在途项不超过表容量、下游与 snoop 对端在有限时间内响应、背压可解除”是合法激励前提，不属于 DUT 功能点。
- 复位释放后，client 目录 `resetIdx=11'h7FF` 逐拍扫 2048 项、self 目录 `resetIdx=13'h1FFF` 逐拍扫 8192 项，写无效 meta（waymask 全 1）；sweep 期间目录 `io_read_ready=0`，数据阵列内容不复位（`inputs/rtl/SubDirectory.sv:209,245-280,436-449`、`inputs/rtl/SubDirectory_1.sv:341-342,412-496,848-900`、`inputs/rtl/DataStorage_4.sv:75-106`）。

### 8.2 责任边界与排除项

| 行为域 | 本层 Slice_4 责任（可观察/可判定的部分） | 上层或外部承接（不在本 DUT 功能点内） |
|---|---|---|
| 请求编码与地址合法性 | 按 48-bit 地址切分 set/bank/tag/off，按握手受理并仲裁 | CHI 请求合法性、对齐约束、credit 与允许的 opcode 组合由上游/CHI E.b 合同承担（O-1） |
| 一致性动作选择与替换 | 维护 self/client 目录、replacer、数据阵列并按 opcode 分类推进 | 何种一致性动作、替换策略与 peer 语义为“正确”由 OpenLLC 微架构合同定义（O-2） |
| 下游内存与 peer 响应 | 发出 `io_out_tx_req/dat`，按 txnID 消费 `io_out_rx_rsp/dat` | 下游响应时序、错误码、重排与数据粒度由内存/互联合同承担（O-5） |
| Snoop 与回执 | 发出 `io_in_rx_snp`，消费 `io_in_tx_rsp/dat` 完成收尾 | snoop 对端合法响应时机与回执语义由 CHI 合同/上层模型承担 |
| 边带输出 | 按 RTL 公式驱动 `io_l3Miss` 与 `io_snpMask_0` | 采样拍、是否代表全部 miss 的语义由上层消费者定义（O-6） |
| 复位取消 | 清空控制状态并在 sweep 完成前阻塞目录读 | 在途事务取消终态与 sweep 后首请求保证由系统/设计 owner 承担（O-4） |

### 8.3 关键可观察时序（推断）

- 请求入口：`io_in_tx_req_ready = ~(&buffer_valid[7:0])`（8 项未满即可受理），`io_in_tx_req_ready = io_task_ready` 直通 `RXREQ`；`RXREQ` 在每次 `task_ready & req_valid` 使 9-bit `id_pool` 加 1（`RequestBuffer_4.sv:255-276,1160`、`RXREQ.sv:89-95,116-117`）。
- 目录读延迟：`SubDirectory`/`SubDirectory_1` 的 `io_resp_valid = reqValid_s3`，从 `tagArray` 接受读请求（s1）到 `reqValid_s2`（s2）再到 `reqValid_s3`（s3）共 2 拍（`SubDirectory.sv:103,281-286,470-477`、`SubDirectory_1.sv:145,497,940-946`）。
- 数据阵列读延迟：`DataStorage_4` 的 `readIdx` 经 `rdata_s2` 输出，且对与 `writeBuffer_blockIdx` 同块的读用写缓冲旁路（组合相等时 1 拍旁路），写数据先入写缓冲再写阵列（`DataStorage_4.sv:63-105,200-212`）。
- 主流水：`MainPipe_5` 用例 s2→s6 共 5 级自由推进（无 ready），s3 做目录写回与分类，s4 生成 refill/snoop/DS/alloc 请求，s5/s6 携带结果返回；`pipeInfo` 反馈给 `RequestArb_4` 做阻塞（`MainPipe_5.sv:346-475,1199-1473`）。
- 上游/下游数据通道：`TXDAT_4` 把 512-bit line 拆成两拍，先 `data_0`（`dataID=2'b00`）后 `data_1`（`dataID=2'b10`），`be=32'hFFFFFFFF`，`dataCheck` 为逐字节 `~^`（`TXDAT_4.sv:189-268`）；`TXRSP_4`/`TXSNP`/`TXREQ_4` 为纯组合直通并做字段重排（`TXRSP_4.sv:25-34`、`TXSNP.sv:27-36`、`TXREQ_4.sv:41-57`）。
- 边带：`io_l3Miss = |{respInfo_i_valid & respInfo_i_is_miss, i=0..15}`（组合 OR，`Slice_4.sv:3728-3744`）；`io_snpMask_0 = io_task_bits_snpVec_0` 且不带 valid 门控（`TXSNP.sv:36`）。

## 9. 观察点精度与未证明义务（OBS）

按 `observation-precision` 三向核对（规格语义、源码读写者、实际导出端口）。以下字段要么无导出端口、要么被截位、要么依赖未确认的消费者语义，全部保留为未证明义务；不得用“端口就这么多位”关闭，也不得把要求缩小到现有端口。

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要/影响 | 判断与处置 | 关闭条件 | 承接 |
|---|---|---|---|---|---|---|---|
| OBS-01 | self 目录命中、命中路、valid/dirty/stash、replacer 状态 | 16 路×8192 set×27b tag + 3b meta/way + 15b replacer | 无导出 | 判定命中/替换/写回正确性需要内部状态 | 未验证，仅能经响应与下游行为间接推断 | 独立性质或上层合同允许从可见事务反推 | OpenLLC 合同/checker |
| OBS-02 | client 目录 10 路×2048 set×29b tag、1b valid/meta、命中与路 | 10 路×2048 set | 无导出 | 判定 peer 命中与 snoop 生成需要 | 未验证 | 同上 | OpenLLC 合同/checker |
| OBS-03 | `reqID`（`{1'b0,bank[1:0],id_pool[8:0]}`） | 12-bit 内部身份 | 仅在部分路径投影到下游 `txnID`/snoop `txnID`/`dbID`；`io_in_rx_rsp` 的 txnID 等 | 判定 ID 回绕、冲突与身份匹配需要完整 reqID | 部分可观察；回绕与冲突判定未建立 | 独立 CHI 合同 + 受控物理在途数 | 独立规格/上层合同 |
| OBS-04 | 各表占用：RequestBuffer(8)、MemUnit/RefillUnit/ResponseUnit/SnoopUnit(16)、MainPipe s2..s6 | 8/16 项寄存状态 | 仅经 ready/valid 背压间接可见 | 判定是否满溢、是否阻塞需占用值 | 未验证；满时静默丢弃无错误端口 | 独立合同给出最大在途数并有界验证 | 上层/协议合同 |
| OBS-05 | `io_in_tx_rsp`/`io_in_tx_dat`/`io_out_rx_rsp`/`io_out_rx_dat` 无 ready 满时丢弃 | `canAlloc = valid & |freeVec` 无反馈 | 无错误/丢弃指示端口 | 判定未匹配或满溢响应是否被吞 | 未验证；属合法输入前提 | 合同定义在途上限与超限行为 | 上层/协议合同 |
| OBS-06 | `io_snpMask_0` | 1-bit `snpVec_0` | `io_snpMask_0` 组合输出，无 valid 门控 | 判定采样拍与语义 | 公式可由 RTL 推断；消费者采样约定未定 | 上层消费者书面定义采样拍与掩码语义 | 上层消费者（O-6） |
| OBS-07 | `io_l3Miss` | 16 项 `(valid & is_miss)` 组合 OR | 1-bit `io_l3Miss` | 判定表示何种 miss、何时有效 | 仅能观察 OR，逐项原因不可见；上层约定未定 | 上层消费者确认语义与采样拍 | 上层消费者（O-6） |
| OBS-08 | snoop 地址映射 | 内部 48-bit 请求地址 | `TXSNP` 输出 `io_in_rx_snp_bits_addr[44:0] = {addr[47:6], 3'b000}`（低 3 位固定 0，请求 `addr[5:3]` 不出现） | 判定地址对齐与身份 | 请求 `addr[5:3]` 在 snoop 通道不可观察（被固定 0 覆盖） | CHI 对齐合同证明该强制对齐合法或上层承接 | CHI 合同/上层 |
| OBS-09 | 通道 opcode 位宽 | 输入 req 7-bit；rx rsp 5-bit；dat 4-bit | `TXRSP_4`/`TXSNP` 输出 `chiOpcode[4:0]`；`TXREQ_4` 输出 7-bit 原值；`RXRSP_4`/`RXDAT_4` 零扩展为 7-bit | 判定 opcode 语义是否被截断 | 高位截断为推断行为，正确性未证 | 独立 CHI opcode 表确认高位含义 | CHI 合同 |
| OBS-10 | 数据校验 `dataCheck` | 每字节 `~^` 的 32-bit 结果 | `io_in_rx_dat_bits_dataCheck`、`io_out_tx_dat_bits_dataCheck` | 判定校验算法是否合规 | 可观察但语义未由独立合同确认 | CHI 数据校验合同确认 | CHI 合同 |
| OBS-11 | 源码断言/覆盖保留 | RTL 中无 `assert`/`$fatal`/`$error`（全 35 文件检索无匹配） | 无 | 不能依赖 RTL 内置断言 | 需 checker/覆盖自建性质 | 在测试环境建立独立比较与覆盖 | tests/checker |
| OBS-12 | 目录 sweep 完成 `resetFinish` 与 sweep 时长 | 内部标志 + 11/13-bit 计数器 | 无导出；仅能经首个目录读就绪间接观察 | 判定复位后可用时刻与首请求保证 | 未验证 | 复位合同确认 sweep 时长与首请求保证 | 系统/设计 owner（O-4） |
| OBS-13 | RefillUnit 16 项缓冲、`beatValids`、`w_datRsp`/`w_snpRsp`、`refillInfo_0..15`、`io_task`/`io_read` 仲裁 | 16 项×双拍 256-bit 数据与任务状态 | 无导出 | 判定回填数据汇聚、来源优先级、取消条件与在途上限 | 未验证，仅能经回填后的响应/数据与下游行为间接推断 | 独立性质或上层合同允许从可见事务反推 | OpenLLC 合同/checker |
| OBS-14 | 下游请求 `homeNID` 改写 | `MainPipe_5` 在主流水内令 `task_homeNID=tgtID`；`TXREQ_4`/`Slice_4` 的 `io_out_tx_req` 未导出 `homeNID`（仅数据通道导出） | 无顶层请求端口；仅内部 `MainPipe_5` wire 可见 | 判定请求侧 `homeNID=tgtID` 不能靠顶层快照完成 | 未验证；不得把内部信号或常量 0 当作正式命中，请求侧 `homeNID` 从正式覆盖目标移入 gap | 取得允许的导出观察、内部不变量检查或独立合同 | CHI/OpenLLC 合同与 checker |

## 10. 来源追溯与规格复核

- **逐行映射适用性**：`UTProject(action="inspect")` 与 `ut_project/results/input_inventory.json` 返回 `document_mode = "derive"`、`documents = {}`、`document_paths = null`，本次输入不包含任何可逐行映射的 `.md`/`.txt`/`.rst`/PDF 原文；按 `guide_doc/ut_stages.md` 跳过逐行映射，不伪造原文映射条目。当前可追溯来源仅为 `inputs/rtl/` 下 35 个 staged RTL 文件及 `workspace.json` / `ucv.json` / `COVERAGE-POLICY.json` / `ucagent-ut.yaml` 元数据。
- **双向核对**：(a) 从端口与模块状态反查应有行为，覆盖 `RXREQ` 地址/身份、`RequestBuffer_4`/`RequestArb_4` 受理与阻塞、`Directory_4`/`SubDirectory`/`SubDirectory_1` 的 self/client 查找与写回、`DataStorage_4` 读写与旁路、`MainPipe_5` opcode 分类、`RefillUnit` 回填数据汇聚、`MemUnit` 下游请求/响应与冲突屏蔽、`SnoopUnit`/`ResponseUnit` 响应汇聚、`TXREQ_4`/`TXDAT_4`/`TXRSP_4`/`TXSNP` 通道适配、边带输出与复位 sweep；(b) 从 FG/FC/CK 反查端口与状态转移，确认每条 FC 有对应的可观察后果与唯一 FG 归属，每个 CK 属于同一 FC 且能区分不同实现。
- **本轮修正**：补齐原清单缺失的 RefillUnit 回填行为（新增 `FG-REFILL`/`FC-REFILL`/`CK-REFILL` 与 OBS-13）；修正 snoop 地址描述为 RTL 实际映射 `{addr[47:6],3'b000}`（原“addr[47:3]”表述不准确；请求 `addr[5:3]` 被丢弃并固定为 0）；修正响应/数据 opcode 的 RTL 取值（下游 `io_out_rx_rsp` 7'h4/7'h5/7'h6、`io_out_rx_dat` 7'h1 与 7'h4；上游 `io_in_tx_rsp` 7'h1/7'h2、`io_in_tx_dat` 7'h1）；将 FC-REQ-HS 中“上游必须保持请求”等环境假设移入 precondition；为 FC-SNP-CHAN 补充 SnoopUnit 16 项缓冲/`canFlow` 直通描述。覆盖审查进一步确认 `TXREQ_4`/`Slice_4` 的 `io_out_tx_req` 无 `homeNID` 端口，已将请求侧 `homeNID` 改写从正式字段命中移入 OBS-14 与 `M-REQ-PASS-SEMANTICS` gap，未删除原要求。
- **依据状态**：全部 25 条 FC 仍为 `inferred`（22 条）或 `open`（3 条：FC-OPCODE-UNKNOWN、FC-COMPLETE、FC-RST-INFLIGHT），无 `confirmed`。关键规则保持 `open`：O-1..O-7（CHI E.b、OpenLLC/Slice 微架构合同、Slice.scala、复位取消、内存/peer 合同、边带消费者约定、构建/覆盖可行性）与 OBS-01..OBS-14 未证明义务。`documents={}` 未变，故不把任何 FC 升为 `confirmed`。
- **复核结论**：FG→FC→CK 引用唯一且闭合（7 FG / 25 FC / 25 CK），每条 FC 有可判伪的 CK 方案；未确认的 opcode 语义、refill 来源优先级/取消、复位取消与边带采样拍明确保留 open/未证明，不声称已判定 PASS。
- **3.4.2 复核范围与对账**：对 7 个 FG、25 条 FC、25 个 CK 与原始依据（35 个 staged RTL 文件及工程元数据）逐项对账——每个 FG 的 `requirements` 列表与其 FC 归属一一对应且并集恰为全部 25 条 FC（无遗漏、无重复归属）；每条 FC 的 statement（前提 C + 事件 E → 结果 R/禁止副作用）、precondition、observation、timing、source、basis、next_action 齐全，并与 RTL 端口/状态转移一致；每个 CK 归属同一 FC 且给出可判伪的 stimulus/observation/comparison 及有限窗口完成义务；上游保持请求、在途上限、下游有界响应与背压可解除等环境假设已归入 precondition，不写成 DUT 功能点。3.4.1 因无逐行可映射原文已跳过，本轮复核改按“端口/状态 → 要求 → 检查点”双向核对，不补造行映射。

```yaml
kind: design
dut: slice
behavior_groups:
  - id: FG-REQ-INGRESS
    behavior: 上游请求握手受理、地址与身份解析、8 项缓冲与同 set/同地址/同 reqID/在途内存冲突的保守阻塞，使请求按合法方式进入目录与主流水
    source: inputs/rtl/RXREQ.sv#L89-L127; inputs/rtl/RequestBuffer_4.sv#L255-L285; inputs/rtl/RequestArb_4.sv#L572-L664
    responsibility: 本层 Slice_4 的请求入口与仲裁；上游合法 CHI 请求编码、对齐与唯一性由上游和协议承担
    requirements: [FC-REQ-HS, FC-REQ-DECODE, FC-REQ-ID, FC-REQ-PASS, FC-REQ-HAZARD]
  - id: FG-CACHE-LOOKUP
    behavior: self/client 目录查询与写回、replacer 更新、主流水按 opcode 分类推进，以及 512-bit 数据阵列读写
    source: inputs/rtl/Directory_4.sv#L49-L103; inputs/rtl/SubDirectory.sv#L133-L182; inputs/rtl/SubDirectory.sv#L209; inputs/rtl/SubDirectory_1.sv#L337-L342; inputs/rtl/MainPipe_5.sv#L346-L474; inputs/rtl/DataStorage_4.sv#L63-L212
    responsibility: 本层 Slice_4 缓存目录与数据阵列；CHI opcode 语义与一致性动作正确性待独立规格确认
    requirements: [FC-DIR-READ, FC-DIR-UPDATE, FC-DATA-ARRAY, FC-OPCODE-CLASS, FC-OPCODE-UNKNOWN]
  - id: FG-REFILL
    behavior: miss/stash 回填路径：RefillUnit 16 项缓冲分配、按 txnID 汇聚下游读数据/上游 snoop 数据/MemUnit bypass 数据成两拍 512-bit line、向 RequestArb 发起 refillTask 并在读端口输出组装数据、完成或取消后释放缓冲
    source: inputs/rtl/RefillUnit.sv#L46-L141; inputs/rtl/RefillUnit.sv#L942-L958; inputs/rtl/RefillUnit.sv#L1005-L1031; inputs/rtl/RefillUnit.sv#L1553-L1557; inputs/rtl/RefillUnit.sv#L6164-L6170; inputs/rtl/MainPipe_5.sv#L433-L475; inputs/rtl/Slice_4.sv#L2424-L2449
    responsibility: 本层 Slice_4 回填数据汇聚与 refillTask 发起；下游读数据/协议匹配语义、refill 后一致性动作与替换正确性由 CHI/OpenLLC 合同承接
    requirements: [FC-REFILL]
  - id: FG-MEM-DOWN
    behavior: 向 io_out_tx_req/io_out_tx_dat 发出下游内存请求与两拍写数据，接收 io_out_rx_rsp/io_out_rx_dat 并按 txnID 更新在途记录
    source: inputs/rtl/MainPipe_5.sv#L433-L475; inputs/rtl/MemUnit.sv#L1028-L1198; inputs/rtl/TXREQ_4.sv#L41-L57; inputs/rtl/TXDAT_4.sv#L77-L270
    responsibility: 本层 Slice_4 下游通道生成；下游内存时序、错误码与数据语义由外部模型和协议承担
    requirements: [FC-MEM-REQ, FC-MEM-DAT, FC-MEM-RSP, FC-MEM-BYPASS]
  - id: FG-RSP-UP
    behavior: 通过 io_in_rx_rsp/io_in_rx_dat/io_in_rx_snp 向上游交付响应、两拍数据和 snoop，并经 io_in_tx_rsp/io_in_tx_dat 接收回执后结清请求义务
    source: inputs/rtl/TXRSP_4.sv#L25-L34; inputs/rtl/TXDAT_4.sv#L189-L270; inputs/rtl/TXSNP.sv#L27-L36; inputs/rtl/ResponseUnit.sv#L1310-L1320; inputs/rtl/ResponseUnit.sv#L1715-L1722
    responsibility: 本层 Slice_4 上游输出通道与响应汇聚；CHI 响应码义务映射与上层采样约定待独立规格确认
    requirements: [FC-RSP-CHAN, FC-DAT-CHAN, FC-SNP-CHAN, FC-SNP-RSP, FC-COMPLETE]
  - id: FG-SIDEBAND
    behavior: io_l3Miss 反映当前 16 个 respInfo 有效项的 is_miss OR；io_snpMask_0 直通当前 snoop 任务的 snpVec_0
    source: inputs/rtl/Slice_4.sv#L3728-L3744; inputs/rtl/TXSNP.sv#L36
    responsibility: 本层 Slice_4 边带驱动；外部消费者采样拍与语义未在本轮资料中定义
    requirements: [FC-L3MISS, FC-SNPMASK]
  - id: FG-RESET
    behavior: 异步高有效复位清空控制与队列状态；复位释放后目录 invalid sweep 完成前读就绪保持为低；在途事务复位取消语义待确认
    source: inputs/rtl/RXREQ.sv#L90-L95; inputs/rtl/SubDirectory.sv#L209; inputs/rtl/SubDirectory.sv#L245-L280; inputs/rtl/SubDirectory_1.sv#L341-L342; inputs/rtl/SubDirectory_1.sv#L412-L496
    responsibility: 本层 Slice_4 复位响应；复位取消与首请求保证由系统和设计 owner 承接
    requirements: [FC-CLK-RST, FC-RST-SWEEP, FC-RST-INFLIGHT]
requirements:
  - id: FC-REQ-HS
    statement: 复位释放后，当 io_in_tx_req_valid 为 1 且 io_in_tx_req_ready 为 1 时，在时钟上升沿接受该请求并写入 8 项请求缓冲且不得静默丢弃；当 8 项缓冲全有效时 io_in_tx_req_ready 组合为 0，该拍 valid 请求不被受理（缓冲内容不变）
    precondition: reset 已释放且上游请求满足 CHI 合法性；上游在 ready=0 时保持请求直到握手（协议/环境责任）；缓冲未满时 ready=1；不要求 sweep 期间阻塞入口 ready
    observation: 顶层 io_in_tx_req_ready 与 io_in_tx_req_valid；被接受请求的后续外部结果（io_out_tx_req 与 io_in_rx_rsp/dat/snp）需逐笔对账；缓冲占用无导出端口
    timing: io_in_tx_req_ready 由 8 个缓冲 valid 的组合逻辑产生；请求只在上升沿 valid 与 ready 同时为 1 时被记录，下一拍起可被仲裁发出
    source: inputs/rtl/Slice_4.sv#L1054-L1074; inputs/rtl/RequestBuffer_4.sv#L255-L285; inputs/rtl/RequestBuffer_4.sv#L1160-L1161
    basis: inferred
    next_action: 提供独立 CHI E.b 与 OpenLLC 接口合同并重启盘点后复核 ready 语义与合法流控；当前仅按 RTL 候选行为建立检查点
  - id: FC-REQ-DECODE
    statement: 对已接受请求的 48-bit 地址，切分为 set=addr[20:8]、bank=addr[7:6]、tag=addr[47:21]、off=addr[5:0]；client 目录视图使用 clients_set=addr[18:8] 与 clients_tag=addr[47:19]（29-bit）；目录写回 tag 为 {tag[26:0], set[12:11]}
    precondition: 收到合法 48-bit CHI 请求地址
    observation: 只能经外部结果间接观察（snoop 地址 {addr[47:6],3'b000}、下游请求地址与响应对应的几何）；内部 set/tag 无导出端口
    timing: 请求受理时组合切分，随任务逐级寄存进入主流水
    source: inputs/rtl/RXREQ.sv#L118-L121; inputs/rtl/MainPipe_5.sv#L1229-L1240; inputs/rtl/SubDirectory.sv#L46-L53
    basis: inferred
    next_action: 提供独立地址映射与 CHI 对齐合同核对高位和别名语义；当前从 RTL 推断
  - id: FC-REQ-ID
    statement: 每个被接受请求分配内部 reqID = {1'b0, addr[7:6], id_pool[8:0]}；id_pool 每次 handshake（io_req_ready 且 io_req_valid）加 1 并在复位清 0，因此 512 次受理后回绕；reqID 在内存请求路径投影为下游 txnID，在 snoop 路径投影为 snoop txnID，在数据响应路径投影为 dbID
    precondition: reset 后每次受理事件；同时未结清请求数不超过 512 以避免回绕冲突
    observation: 外部可见投影：io_out_tx_req_bits_txnID、io_in_rx_snp_bits_txnID、io_in_rx_dat_bits_dbID（均为 12-bit，非数据读路径取 reqID；数据读路径下游 txnID 保留原 txnID、响应 dbID 取 reqID）；内部 id_pool 与完整 reqID 无独立观测端口，需经这些投影与响应行为反查
    timing: id_pool 在受理上升沿更新，下一笔受理使用新值；reqID 随任务同步传播
    source: inputs/rtl/RXREQ.sv#L89-L95; inputs/rtl/RXREQ.sv#L123; inputs/rtl/MainPipe_5.sv#L811-L813; inputs/rtl/MainPipe_5.sv#L1283
    basis: inferred
    next_action: 独立合同确认 reqID 回绕与在途上限约定；当前仅作候选
  - id: FC-REQ-PASS
    statement: 已受理请求在缓冲与流水内保留 tgtID/srcID/txnID/chiOpcode/size/allowRetry/order/pCrdType/memAttr_*/snpAttr/expCompAck；进入下游内存路径时，内部主流水显式改写 size=3'h6、txnID=reqID（数据读路径为 dbID=reqID）、homeNID=tgtID、order=0、memAttr 在非数据读路径清零、opcode 取 7'h1D（refill/clean/writeCleanFull）或 7'h4（其余）、地址低 6 位强制为 0；TXREQ_4/Slice_4 的 io_out_tx_req 不导出 homeNID，因此请求侧 homeNID 只能保留为内部候选行为（OBS-14）
    precondition: 请求已接受并推进到 s4→s5；下游通道 ready 可解除背压
    observation: io_out_tx_req 在 valid 且 ready 握手沿可导出的 addr/size/txnID/order/opcode/memAttr 等字段；io_out_tx_dat 与 io_in_rx_rsp/dat 的对应字段；请求侧 homeNID 无顶层端口，保留未证明义务
    timing: 改写发生在 MainPipe s4→s5 的登记拍，之后经 MemUnit 仲裁在 io_out_tx_req 握手沿可见；请求侧 homeNID 未在顶层端口导出
    source: inputs/rtl/MainPipe_5.sv#L795-L831; inputs/rtl/MainPipe_5.sv#L470-L471; inputs/rtl/TXREQ_4.sv#L41-L57; inputs/rtl/Slice_4.sv#L111-L127
    basis: inferred
    next_action: 独立合同确认下游地址对齐与字段改写规则；请求侧 homeNID 需取得可导出观察或允许的内部不变量检查（OBS-14）；当前从 RTL 推断，不得当 confirmed oracle
  - id: FC-REQ-HAZARD
    statement: RequestArb 在以下任一条件下阻塞新任务进入流水（不得丢失、不得并发破坏有序性）：s2..s6 任一有效任务与前级 set[10:0] 相同（s5/s6 比较完整 {tag,set}）；s2..s6 任一 reqID 与新任务相同；respInfo 任一有效项 reqID 相同；memInfo 任一有效项 reqID 相同且非 refillTask；memInfo 有效项 opcode=7'h1D 且 {tag,set} 相同触发冲突屏蔽；目录读未就绪（sweep 未完成或同拍有目录写/替换器写）
    precondition: 存在在途任务或目录写回；新任务位于 s1 等待授权
    observation: 外部可观察为同 set/同地址请求的串行化与不超发；pipeInfo/memInfo/respInfo 无导出端口，只能经结果间接判定
    timing: blockEntrance 为组合判定，在每一个周期阻止 task_s1_valid 与 busTask/refillTask ready
    source: inputs/rtl/RequestArb_4.sv#L560-L664; inputs/rtl/RequestArb_4.sv#L834-L840; inputs/rtl/SubDirectory.sv#L209; inputs/rtl/SubDirectory_1.sv#L341-L342
    basis: inferred
    next_action: 独立微架构合同确认阻塞条件与必需保序性质；后续用定向同地址/同 set 并发场景做有界验证
  - id: FC-DIR-READ
    statement: self 目录（16 路×8192 set×27-bit tag，每路 meta valid/dirty/stash 与 15-bit replacer/LFSR）与 client 目录（10 路×2048 set×29-bit tag，每路 1-bit valid）在读请求被接受后 2 拍返回；命中时 way 为命中路，未命中时优先选无效路、否则由 replacer 选出替换路；读请求仅在目录无同拍写且 resetFinish 为 1 时被接受（self 另要求无 replacer 写）
    precondition: resetFinish 已为 1；无同拍 meta/tag 写请求；请求为合法 tag/set
    observation: 命中/路/meta 无导出端口，仅能经后续响应、数据与下游请求间接观察
    timing: tagArray 读请求在 s1 接受，resp 在 s3 有效（2 拍延迟）；io_read_ready 为组合信号
    source: inputs/rtl/Directory_4.sv#L49-L103; inputs/rtl/SubDirectory.sv#L133-L182; inputs/rtl/SubDirectory.sv#L209; inputs/rtl/SubDirectory_1.sv#L337-L342; inputs/rtl/SubDirectory.sv#L470-L477
    basis: inferred
    next_action: 提供独立 OpenLLC 目录合同与 hid/miss 语义；当前保持未证明
  - id: FC-DIR-UPDATE
    statement: MainPipe s3 根据 opcode 与目录读结果发起目录写回：exclusiveReq（readUnique 7'h7、makeUnique 7'hC、readNotSharedDirty 7'h26 且无 peer 命中）或 invalidReq（7'hA/7'h9）命中时写 self meta（valid 或清零）；cleanReq（7'h9/7'h8）命中且 dirty 时清 dirty；consumeStash（读命中且 stash 位为 1）清 stash；refillTask 写 self meta/tag（未命中时写 tag）；client meta/tag 写回按 shared/exclusive/release/invalid 与 peer/original RN 命中条件；同拍写回阻塞目录读
    precondition: 任务已进入 s3 且目录读响应有效；tag/set 与命中字段合法
    observation: 目录 meta 与 way 无导出；可经后续同地址请求的命中间接行为与下游请求/响应观察
    timing: 目录写使能在 s3 组合产生，于下一拍生效；写使能同拍拉低目录 io_read_ready
    source: inputs/rtl/MainPipe_5.sv#L346-L374; inputs/rtl/MainPipe_5.sv#L1199-L1240
    basis: inferred
    next_action: 独立微架构合同确认各 opcode 的目录 meta 更新与替换规则；当前仅推断
  - id: FC-DATA-ARRAY
    statement: 数据阵列 16 路×8192 set×512-bit（64B line）；读 {way,set} 经 2 拍输出 512-bit（若读地址等于写缓冲块号则用写缓冲旁路 1 拍），写先入写缓冲并在后续周期写阵列；复位清空写缓冲与读流水寄存器但不初始化阵列内容
    precondition: way/set 在合法范围；写数据为 512-bit 完整 line
    observation: 阵列内容无导出；读结果只经响应/数据通道或下游请求间接观察；写后读一致性需通过外部数据比对验证
    timing: 读请求 s1 采样、s2 输出；写缓冲更新在写 valid 拍，阵列写在其后一拍；写后同块读走旁路
    source: inputs/rtl/DataStorage_4.sv#L46-L105; inputs/rtl/DataStorage_4.sv#L200-L212
    basis: inferred
    next_action: 独立合同确认数据阵列一致性预期；当前仅结构推断
  - id: FC-REFILL
    statement: MainPipe s4 为需要回填的任务分配 RefillUnit 16 项缓冲之一（存在空闲项时 canAlloc=1，16 项全满时拒绝新分配）；RefillUnit 按 task_reqID/txnID 匹配并汇聚三方数据——下游读数据（io_out_rx_dat，opcode 7'h1）、上游 snoop 数据（io_in_tx_dat，opcode 7'h1，仅 7'h22 stashRefill）与 MemUnit bypass 数据（txnID 匹配且 stashRefill），按 dataID[1] 累积两拍 beatValids 至齐全后置 w_datRsp；snoop 回执（io_in_tx_rsp opcode 7'h1，或与 io_in_tx_dat 同拍）按 txnID 匹配后更新 snpVec_0 并令 w_snpRsp=~snpVec_0；在 buffer_valid & w_datRsp & ~s_refill & (~replSnp | w_snpRsp) 条件下经内部仲裁向 RequestArb 发起 refillTask（携带原任务 set/bank/tag/off/reqID 等字段与 refillTask=1），io_task 握手沿置位 s_refill（保持至下次分配），并由 io_read_valid/io_read_bits_id 读端口输出 512-bit 组装数据（两路 256-bit）；io_read_valid 命中该缓冲 id 的拍清除 buffer_valid（同拍可重新分配）；非 7'h22、非写、~w_datRsp 且 w_snpRsp 已置位而 beatValids==0 的项被取消
    precondition: 存在经 MainPipe 分配的 refill/回填任务；在途项不超过 16；下游/上游在有限时间内返回匹配 txnID 的数据与回执
    observation: 对外可观察物为回填完成后的上游响应/数据（io_in_rx_rsp/dat）与下游请求/数据（io_out_tx_req/dat）；refillInfo_0..15、缓冲状态、beatValids、w_datRsp/w_snpRsp、io_task 仲裁与 io_read 读端口均无顶层导出
    timing: 分配在 s4 拍；数据按 valid 拍累积并在两拍齐全后置 w_datRsp；refillTask 经仲裁于 io_task_valid & io_task_ready 握手沿发出；读端口在 io_read_valid 拍组合输出 beat；缓冲释放/取消在后续时钟沿生效
    source: inputs/rtl/RefillUnit.sv#L46-L141; inputs/rtl/RefillUnit.sv#L942-L958; inputs/rtl/RefillUnit.sv#L990-L1031; inputs/rtl/RefillUnit.sv#L1553-L1557; inputs/rtl/RefillUnit.sv#L6164-L6170; inputs/rtl/MainPipe_5.sv#L433-L475
    basis: inferred
    next_action: 提供 OpenLLC/CHI 合同确认 refill 数据来源优先级（下游/上游/bypass）、取消条件与 refill 后写回语义；当前保持未证明
  - id: FC-OPCODE-CLASS
    statement: MainPipe 对输入请求按 chiOpcode 分类推进：readUnique 7'h7、readNotSharedDirty 7'h26、makeUnique 7'hC、writeBackFull 7'h1B、makeInvalid 7'hA、cleanInvalid 7'h9、cleanShared 7'h8、writeCleanFull 7'h17、writeEvictOrEvict 7'h42、stashOnceShared 7'h22，以及 releaseReq 包含的 7'hD；分类结果决定目录写、snoop、refill、内存请求与响应分配
    precondition: 请求已进入 MainPipe s3；opcode 属于上述集合
    observation: 仅能经下游请求 opcode/地址、snoop 输出、上游响应与数据等外部结果观察；内部分类信号无导出
    timing: 分类在 s3 组合判定并逐级寄存；在 s4/s5/s6 驱动各下游单元
    source: inputs/rtl/MainPipe_5.sv#L351-L374; inputs/rtl/MainPipe_5.sv#L450-L471
    basis: inferred
    next_action: 提供 CHI E.b opcode 语义与 OpenLLC 动作表后逐条确认分类正确性；当前为候选
  - id: FC-OPCODE-UNKNOWN
    statement: 对不在上述分类集合内的输入 chiOpcode，本层应如何响应（默认无操作、错误响应还是保留）未由任何独立合同定义；RTL 中未分类 opcode 会使各分类信号均为 0，其对外结果不可判定为正确
    precondition: 输入请求 opcode 不属于 7'h7/7'h26/7'hC/7'h1B/7'hA/7'h9/7'h8/7'h17/7'h42/7'h22/7'hD
    observation: 外部响应与下游行为；无专门错误/拒绝端口
    timing: 未定义
    source: inputs/rtl/MainPipe_5.sv#L351-L374; inputs/missing-chi-opcode-contract
    basis: open
    next_action: 向 CHI E.b 或设计 owner 确认保留/未支持 opcode 的合法输入域与预期响应；在此之前不得把未分类 opcode 当作合法激励
  - id: FC-MEM-REQ
    statement: MemUnit 维护 16 项在途内存事务；仅在存在空闲项（|freeVec）时分配新事务；向下游通过 io_out_tx_req 发起请求，valid 与 payload 在 ready 为 0 时保持稳定，仅在 valid 与 ready 同时为 1 的上升沿完成传输；addr 低 6 位恒为 0（64B 对齐）；当 16 项全满时新分配被静默丢弃且无错误反馈
    precondition: 在途内存事务不超过 16 项；请求已由 MainPipe s4/s6 产生；下游在有限时间内 ready
    observation: io_out_tx_req_valid/ready 与全部 payload 字段；MemUnit 占用无导出，只能经背压与响应行为间接观察
    timing: 请求在 io_out_tx_req 握手沿成交；allocate 在 s4/s6 拍尝试且 canAlloc 与 |freeVec 相关
    source: inputs/rtl/MemUnit.sv#L1028-L1198; inputs/rtl/MemUnit.sv#L1592-L1600; inputs/rtl/TXREQ_4.sv#L41-L57
    basis: inferred
    next_action: 提供下游内存接口合同并确认 16 项在途上限与满时行为；当前仅推断
  - id: FC-MEM-DAT
    statement: 对需要写内存的请求，TXDAT_4 把 512-bit line 拆为两拍从 io_out_tx_dat 输出：先 data_0（dataID=2'b00）后 data_1（dataID=2'b10），be=32'hFFFFFFFF，dataCheck 为每字节位异或取反（~^），dataSource={1'b0,fwdState}，opcode=chiOpcode[3:0]；valid 与 payload 在 ready 为 0 时保持稳定；新任务可在缓冲空或最后一拍握手的同一拍被接受；复位清空缓冲有效位
    precondition: 存在需要下游写数据的任务；写数据 512-bit 有效；下游 ready 可解除背压
    observation: io_out_tx_dat_valid/ready 与全部字段（含两拍顺序、dataID、be、dataCheck、tgtID/srcID/txnID/homeNID/dbID）
    timing: 任务在 io_task_ready 拍被采入缓冲；随后两拍依次输出；每拍仅在 valid 且 ready 的上升沿推进
    source: inputs/rtl/TXDAT_4.sv#L77-L124; inputs/rtl/TXDAT_4.sv#L189-L270
    basis: inferred
    next_action: 独立 CHI 数据通道与校验合同确认两拍格式与 dataCheck 算法；当前推断
  - id: FC-MEM-RSP
    statement: io_out_rx_rsp 与 io_out_rx_dat 无 ready 输入、每个 valid 拍都被采样；MemUnit/ResponseUnit/RefillUnit 按 txnID 与缓存项 task_reqID 匹配更新状态——MemUnit 对 io_out_rx_rsp 检查 opcode 7'h4/7'h5/7'h6，ResponseUnit 对 io_out_rx_rsp 检查 7'h4/7'h5、对 io_out_rx_dat 检查 7'h4，RefillUnit 对 io_out_rx_dat 检查 7'h1 并按 dataID[1] 累积两拍；未匹配或表满时不得崩溃但会被静默忽略/丢弃（opcode 数值为 RTL 推断，语义待 CHI 合同确认）
    precondition: 下游在有限时间内返回与在途 txnID 匹配的响应与数据；在途项不超过 16；响应在合法域内
    observation: 下游响应/数据本身为输入；其对上游响应、数据与状态释放的效果经 io_in_rx_rsp/dat/snp 与前景事务完成观察
    timing: 输入 valid 拍即采样，匹配与状态更新在下一拍生效；配对依赖 txnID
    source: inputs/rtl/RXRSP_4.sv#L18-L19; inputs/rtl/RXDAT_4.sv#L19-L25; inputs/rtl/MemUnit.sv#L1251-L1308; inputs/rtl/ResponseUnit.sv#L1312; inputs/rtl/ResponseUnit.sv#L1715-L1722; inputs/rtl/ResponseUnit.sv#L2167-L2172
    basis: inferred
    next_action: 提供下游内存/互联响应合同，确认合法响应时序、错误码、数据粒度与未匹配响应处理；当前推断
  - id: FC-MEM-BYPASS
    statement: MemUnit 对 7'h1D 写内存类在途项建立冲突屏蔽，并在 s4 新任务与既有项的 {tag,set}/opcode 冲突或存在 urgentRead 时走 bypass（canAlloc 被 ~bypass_s4 关闭、复用既有项并发起 fakeRsp 路径）；对外仍应只产生一次下游写请求和一次响应
    precondition: 已存在同 {tag,set} 的 7'h1D 在途项或 urgentRead 竞争；请求为合法写/clean 类
    observation: 下游 io_out_tx_req/io_out_tx_dat 的请求次数与顺序、上游响应次数；bypass 与 fakeRsp 内部信号无导出
    timing: conflictMask_s4/ur 与 bypass_s4 在 s4 组合判定；同拍 canAlloc_s4 被抑制
    source: inputs/rtl/MemUnit.sv#L1028-L1198; inputs/rtl/MemUnit.sv#L1194-L1219; inputs/rtl/MemUnit.sv#L1592-L1595
    basis: inferred
    next_action: 独立合同确认同地址并发合并/串行的期望结果；后续用同地址并发定向场景核对不重复、不丢失
  - id: FC-RSP-CHAN
    statement: ResponseUnit 汇聚主流水 s4/s6 分配、下游响应/数据、bypass 数据与 snoop 回执后，经 TXRSP_4 驱动 io_in_rx_rsp：opcode 取内部 chiOpcode[4:0]，payload（tgtID/srcID/txnID/resp/fwdState/dbID/pCrdType）在 valid 且 ready 为 0 时保持稳定，仅在握手沿成交；复位清空响应状态
    precondition: 存在待交付响应；上游 io_in_rx_rsp_ready 可解除背压；内部响应表未满
    observation: io_in_rx_rsp_valid/ready 与全部字段；内部 16 项响应表无导出
    timing: 响应在 ResponseUnit 状态满足后出现在通道上并保持到握手；opcode 取低 5 位
    source: inputs/rtl/TXRSP_4.sv#L25-L34; inputs/rtl/ResponseUnit.sv#L1310-L1320; inputs/rtl/Slice_4.sv#L977-L998
    basis: inferred
    next_action: 提供 CHI 响应通道与响应码合同，确认各场景应输出的 opcode/resp/fwdState/dbID/pCrdType；当前仅结构推断
  - id: FC-DAT-CHAN
    statement: ResponseUnit 经 TXDAT_4 驱动 io_in_rx_dat 向上游交付读数据：512-bit line 拆两拍先 dataID=2'b00 后 dataID=2'b10，be=32'hFFFFFFFF，dataCheck 为每字节 ~^，dataSource={1'b0,fwdState}，opcode=chiOpcode[3:0]；valid 与 payload 在 ready 为 0 时保持稳定；新任务可在缓冲空或末拍握手同拍接受
    precondition: 存在需向上游返回数据的已完成事务；数据 512-bit 有效；上游 ready 可解除背压
    observation: io_in_rx_dat_valid/ready 与全部字段及两拍顺序、dataCheck、dataID
    timing: 任务在 io_task_ready 拍采入，两拍依次输出，逐拍握手推进
    source: inputs/rtl/TXDAT_4.sv#L77-L124; inputs/rtl/TXDAT_4.sv#L189-L270; inputs/rtl/Slice_4.sv#L999-L1030
    basis: inferred
    next_action: 独立 CHI 数据通道合同确认字段与校验算法；当前推断
  - id: FC-SNP-CHAN
    statement: SnoopUnit 接收 MainPipe s4 的 snoopTask（无冲突且匹配 respInfo 时 canFlow 组合直通，否则缓存入 16 项并经内部仲裁出队）经 TXSNP 驱动 io_in_rx_snp：addr={tag[26:0],set[12:0],bank[1:0],3'h0} = {addr[47:6],3'b000}（snoop 地址低 3 位固定 0，请求 addr[5:3] 被丢弃），opcode 取内部 chiOpcode[4:0]，并转发 txnID/fwdNID/fwdTxnID/doNotGoToSD/retToSrc；valid 与 payload 在 ready 为 0 时保持稳定；io_snpMask_0 组合等于当前任务 snpVec_0 且不受 valid 门控
    precondition: MainPipe s4 判定需要 snoop（replSnp 或 request_snoop）；上游 io_in_rx_snp_ready 可解除背压
    observation: io_in_rx_snp_valid/ready 与全部字段；io_snpMask_0 组合电平（采样约定见 O-6/OBS-06）
    timing: snoop 任务在 s4 产生后进入 SnoopUnit，通道握手沿成交；snpMask 随任务组合变化
    source: inputs/rtl/TXSNP.sv#L27-L36; inputs/rtl/SnoopUnit.sv#L464-L627; inputs/rtl/SnoopUnit.sv#L2252-L2266; inputs/rtl/MainPipe_5.sv#L1276-L1284; inputs/rtl/Slice_4.sv#L1029-L1052
    basis: inferred
    next_action: 独立合同确认 snoop opcode/地址/fwd/snpMask 采样拍以及 snoop 地址强制对齐语义；当前推断
  - id: FC-SNP-RSP
    statement: io_in_tx_rsp 与 io_in_tx_dat 无 ready 被持续采样；SnoopUnit/ResponseUnit/RefillUnit 按 txnID 匹配在途项并更新状态（io_in_tx_rsp opcode 7'h1 标记 w_snpRsp、7'h2 标记 w_compack；io_in_tx_dat opcode 7'h1 按 dataID[1] 标记拍完成）；匹配成功后推进后续响应/comp 交付（opcode 数值为 RTL 推断，语义待 CHI 合同确认）
    precondition: 上游在有限时间内返回与在途 snoop txnID 匹配的合法响应/数据；在途项不超过 16
    observation: 上游输入本身；其效果经后续 io_in_rx_rsp/dat 交付与事务结清观察
    timing: 输入 valid 拍采样，状态在下一拍更新；匹配依赖 txnID
    source: inputs/rtl/RXRSP_4.sv#L15-L19; inputs/rtl/RXDAT_4.sv#L19-L25; inputs/rtl/ResponseUnit.sv#L1715-L1722; inputs/rtl/ResponseUnit.sv#L1812-L1815; inputs/rtl/Slice_4.sv#L3700-L3727
    basis: inferred
    next_action: 提供 CHI snoop 响应与回执合同确认 opcode 语义与匹配规则；当前推断
  - id: FC-COMPLETE
    statement: 每个被接受请求应在有限时间内结清其响应、数据与 snoop 义务（按 opcode 决定是否需向上游发 rsp、是否需要 2 拍 dat、是否需要 snoop 与等待回执、写类是否需向下游发 dat），且不得产生重复、缺失或孤立响应；具体 opcode 到响应码/义务的映射未由独立合同确认
    precondition: 下游与上游在有限时间内响应且背压可解除；在途项不超过各表容量；不复位打断
    observation: 外部对每笔输入请求对账 io_in_rx_rsp/io_in_rx_dat/io_in_rx_snp 与 io_out_tx_req/io_out_tx_dat 的次数与身份；内部状态无导出
    timing: 有界完成窗口取决于下游/上游延迟与队列深度，具体上界由协议合同给出
    source: inputs/rtl/ResponseUnit.sv#L1310-L1320; inputs/rtl/ResponseUnit.sv#L8358-L8527; inputs/missing-chi-obligation-contract
    basis: open
    next_action: 提供 CHI E.b 与 OpenLLC 事务义务表，逐 opcode 定义完成的响应码、数据与 snoop 义务；在此之前仅可验证可观察的有限完成与不超发/不丢失
  - id: FC-L3MISS
    statement: io_l3Miss 为 16 个 respInfo 项 (valid & is_miss) 的组合逻辑 OR；无有效 miss 项时为 0，任一项 valid 且 is_miss 为 1 时为 1；is_miss 由主流水 s4 分配时 ~selfDirResp_s4_hit 决定
    precondition: 存在或不存在活跃 respInfo；外部消费者采样拍未定
    observation: 顶层 io_l3Miss 组合输出；respInfo 逐项状态与 is_miss 无导出，无法从外部定位是哪一个 miss 项
    timing: 跟随 respInfo 寄存器组合更新，无寄存延迟；采样约定待上层定义
    source: inputs/rtl/Slice_4.sv#L3728-L3744; inputs/rtl/MainPipe_5.sv#L1410
    basis: inferred
    next_action: 上层消费者（O-6）确认 io_l3Miss 语义与采样拍；当前仅按 RTL 公式建立条件性观察
  - id: FC-SNPMASK
    statement: io_snpMask_0 组合直通当前 snoop 任务的 snpVec_0；本配置为 1-bit（单 peer），由 MainPipe 在 s4 以 (snp_task_s4_replSnp | (|srcID)) & clientsDirResp_s4_meta_0_valid 计算；该输出不带 valid 门控
    precondition: snoop 任务存在或刚撤销；采样拍未由消费者定义
    observation: 顶层 io_snpMask_0 组合电平；无 valid 限定，单看该位不能判断是否伴随有效 snoop
    timing: 与 snoop 任务同拍组合变化
    source: inputs/rtl/TXSNP.sv#L36; inputs/rtl/MainPipe_5.sv#L1281-L1282
    basis: inferred
    next_action: 上层消费者（O-6）确认 snpMask 采样拍与多 peer 扩展示意；当前仅按 RTL 公式观察
  - id: FC-CLK-RST
    statement: 本层只有单时钟 clock 与异步高有效 reset；复位时 RXREQ id_pool、RequestBuffer、MainPipe 寄存器、各 16 项表、TXDAT_4 缓冲、DataStorage 写缓冲与读流水、目录 resetIdx/resetFinish 清零；复位期间所有由寄存器驱动的输出 valid 为 0；数据阵列内容不复位
    precondition: reset 断言（任意时刻），异步生效，随后释放
    observation: 顶层各输出 valid 与关键状态型输出（io_in_rx_rsp/dat/snp_valid、io_out_tx_req/dat_valid）；数据阵列内容仅能经后续读间接观察
    timing: reset 高有效时异步清寄存器；释放后在时钟上升沿退出复位态
    source: inputs/rtl/Slice_4.sv#L46-L48; inputs/rtl/RXREQ.sv#L90-L95; inputs/rtl/RequestBuffer_4.sv#L286-L308; inputs/rtl/TXDAT_4.sv#L94-L125; inputs/rtl/DataStorage_4.sv#L75-L106
    basis: inferred
    next_action: 独立系统复位合同确认复位期间输出与复位释放相位；当前推断
  - id: FC-RST-SWEEP
    statement: reset 释放后，client 目录 resetFinish 初值 0、resetIdx 自 11'h7FF 每拍减 1 并写无效 meta（waymask 全 1），共约 2048 拍；self 目录 resetIdx 自 13'h1FFF 每拍减 1 并写无效 meta 与复位 replacer，共约 8192 拍；两者完成后 resetFinish 置 1，目录 io_read_ready 才可因写冲突以外的情况为 1；sweep 期间主流水任务因 dir read ready 为 0 而阻塞，但请求入口 ready 仍可能为 1 并缓存请求
    precondition: reset 释放后的初始化阶段；无外部目录写请求干扰
    observation: resetFinish/resetIdx 无导出；仅能经请求开始被推进的时刻与响应延迟间接观察
    timing: 每拍写一个 set；resetFinish <= (resetIdx == 0) | resetFinish；目录读就绪最晚在 resetFinish 置位且无写拍的下一拍可见
    source: inputs/rtl/SubDirectory.sv#L101-L103; inputs/rtl/SubDirectory.sv#L209; inputs/rtl/SubDirectory.sv#L245-L280; inputs/rtl/SubDirectory.sv#L436-L449; inputs/rtl/SubDirectory_1.sv#L143-L145; inputs/rtl/SubDirectory_1.sv#L341-L342; inputs/rtl/SubDirectory_1.sv#L412-L496; inputs/rtl/SubDirectory_1.sv#L848-L939
    basis: inferred
    next_action: 提供复位/系统合同确认 sweep 时长、时序与首请求保证（O-4）；当前推断
  - id: FC-RST-INFLIGHT
    statement: 当已有请求、目录写、下游未完成内存事务或 snoop 在途时断言 reset，本层应如何取消、丢弃或保留这些事务，以及复位释放后其残留终态与对外响应义务，均未由任何独立合同定义；RTL 仅显示寄存器被异步清零
    precondition: 在途事务存在时发生 reset
    observation: 复位前后 io_in_rx_rsp/dat/snp 与 io_out_tx_req/dat 的行为及后续新事务；无取消状态指示端口
    timing: 复位生效沿与取消生效时刻待确认
    source: inputs/rtl/Slice_4.sv#L46-L48; inputs/rtl/ResponseUnit.sv#L1441-L1445; inputs/missing-reset-cancel-contract
    basis: open
    next_action: 由系统/设计 owner 书面确认在途复位取消合同（O-4）；在此之前不得把复位取消行为判定为 PASS
checkpoints:
  - id: CK-REQ-HS
    requirement: FC-REQ-HS
    stimulus: 复位与 sweep 完成后，以合法 CHI 请求连续驱动 io_in_tx_req_valid，覆盖缓冲未满与填满 8 项两种情况并在背压下保持请求
    observation: 逐拍记录 io_in_tx_req_ready 与被接受到的事务身份；后续对其外部结果逐笔对账
    comparison: 与独立输入请求历史比较接受时刻、无丢失无重复，并核对 ready 在满时拉低；全部已接受请求须在有限窗口内结清外部响应/数据，窗口内无额外响应方可判定无丢失；不把内部占用当答案
  - id: CK-REQ-DECODE
    requirement: FC-REQ-DECODE
    stimulus: 用低 11 位 set、bank、高位 tag 各不相同的合法地址发起请求，使 8 位/11 位/13 位边界与 bank 位都被区分
    observation: 外部可见的 snoop 地址（{addr[47:6],3'b000}）、下游请求地址与对应响应；内部 set/tag 不可直接观察
    comparison: 以独立地址切分公式核对可见地址字段与预期几何；观察不到的字段保持未证明
  - id: CK-REQ-ID
    requirement: FC-REQ-ID
    stimulus: 复位后连续受理请求并跨过 512 次回绕，同时保持同时在途数有界，覆盖 bank 0..3 与不同 id_pool 值
    observation: 下游 io_out_tx_req_bits_txnID、io_in_rx_snp_bits_txnID、io_in_rx_dat_bits_dbID 中的投影位与对应事务身份
    comparison: 以独立计数模型预测 reqID 投影并核对无身份碰撞、无错配；完整 reqID 与在途上限保持未证明
  - id: CK-REQ-PASS
    requirement: FC-REQ-PASS
    stimulus: 对每种被分类 opcode 发送带不同 tgtID/srcID/txnID/size/attr 的合法请求，并让下游通道经历 ready 背压
    observation: io_out_tx_req 每次握手沿可导出的 addr/size/txnID/order/opcode/memAttr 等字段与 io_in_rx_rsp/dat 的对应字段；请求侧 homeNID 无顶层端口（OBS-14），不得伪造观测
    comparison: 与独立字段改写模型核对 addr 低 6 位为 0、size/txnID/order/memAttr 改写及 ready 背压保持；请求侧 homeNID 内部候选与 opcode 语义分别保持 gap/open
  - id: CK-REQ-HAZARD
    requirement: FC-REQ-HAZARD
    stimulus: 并发或背靠背发送同 set[10:0]、同完整地址、同 reqID 与不同地址的请求，并在有在途 memInfo/目录写回时提交新请求
    observation: 外部请求的发出顺序、完成顺序与响应/数据身份；内部 pipeInfo/memInfo 不可见
    comparison: 以独立保序与冲突模型核对无并发冲突、无丢失、无错配；观察不到内部阻塞原因时仅保留条件性结论
  - id: CK-DIR-READ
    requirement: FC-DIR-READ
    stimulus: 复位 sweep 完成后先填充若干 line 再到同一 set 发起命中/未命中访问，覆盖 16 路 self 与 10 路 client 的边界，并在目录写回同拍尝试读
    observation: 间接观察命中/未命中导致的响应码、数据、下游读请求与 snoop；内部 way/meta 不可观察
    comparison: 与独立缓存状态模型按可见后果比较（命中/替换路径可由响应与下游请求区分），核对写回同拍读被阻塞，并在有限窗口内确认每笔访问已结清且无额外响应
  - id: CK-DIR-UPDATE
    requirement: FC-DIR-UPDATE
    stimulus: 对已填充的 clean 与 dirty line 分别发送 clean/cleanInvalid/makeInvalid/readUnique/makeUnique/readNotSharedDirty/stashOnceShared 等请求，并核对其后同地址访问
    observation: 后续同地址请求的外部响应、数据与下游写回/清理行为；目录 meta 本身不可见
    comparison: 以独立一致状态预期对照可见后果（是否触发写回、是否产生 snoop、后续命中行为），并在有限窗口内确认每笔请求结清；具体 meta 位正确性保持未证明
  - id: CK-DATA-ARRAY
    requirement: FC-DATA-ARRAY
    stimulus: 先经写路径写入可区分 512-bit line，再在写后不同拍数与同拍旁路条件下读回同一 {way,set}，并覆盖复位后未初始化阵列
    observation: 经上游数据通道或旁路返回的 512-bit 数据与两拍顺序；阵列内部内容不可见
    comparison: 以独立写入历史逐字节比较返回数据，并核对两拍 data_0/data_1 与 dataID；未初始化内容不当作已知值
  - id: CK-REFILL
    requirement: FC-REFILL
    stimulus: 以冷目录/未初始化数据阵列对同一地址先发起 read miss（触发下游读数据回填），再以 stashOnceShared 等触发上游/旁路数据回填；覆盖单拍到达与两拍乱序到达、背压、以及 16 项在途上限附近的连续回填
    observation: 回填完成后同一地址再访问的 io_in_rx_rsp/io_in_rx_dat/io_out_tx_dat 结果、两拍 dataID 顺序与数据内容；内部 refillInfo/beatValids/w_datRsp 不可见
    comparison: 以独立写入/下游数据历史核对回填后的 512-bit 数据逐字节一致、上游响应/数据恰好一次且顺序正确，并在有限窗口内确认无未结清回填或额外响应；数据来源优先级与取消行为保持 open
  - id: CK-OPCODE-CLASS
    requirement: FC-OPCODE-CLASS
    stimulus: 对 7'h7/7'h26/7'hC/7'h1B/7'hA/7'h9/7'h8/7'h17/7'h42/7'h22/7'hD 各至少一个合法请求，配合可控目录初态与下游/对端响应
    observation: 每种请求触发的下游 io_out_tx_req opcode（7'h4/7'h1D）、io_out_tx_dat、io_in_rx_snp 与 io_in_rx_rsp/dat
    comparison: 以独立动作表核对可见请求/响应类别与顺序；分类表本身及响应码正确性待 CHI 合同确认，当前只作候选判定
  - id: CK-OPCODE-UNKNOWN
    requirement: FC-OPCODE-UNKNOWN
    stimulus: 待独立合同确认合法输入域后再定义；当前不将未分类 opcode 作为合法激励
    observation: 无独立依据，暂不观察
    comparison: 待合同确认后再定义；当前不得判定为 PASS
  - id: CK-MEM-REQ
    requirement: FC-MEM-REQ
    stimulus: 触发需要下游内存访问的请求，覆盖背压、连续多笔与最多 16 项在途边界，下游 ready 随机拉低再恢复
    observation: io_out_tx_req_valid/ready 及全部字段，逐笔握手快照与发起次数
    comparison: 与独立预期核对地址低 6 位为 0、payload 在背压下稳定、仅一次握手一次传输、不超过 16 在途，并在有限窗口内确认每笔已握手请求得到对应响应/结清；满时静默丢弃行为保持未验证
  - id: CK-MEM-DAT
    requirement: FC-MEM-DAT
    stimulus: 触发需向下游写数据的请求，对下游 ready 施加背压与恢复，覆盖连续两拍与缓冲空/末拍同拍接受条件
    observation: io_out_tx_dat 每拍 valid/ready 与 dataID/data/be/dataCheck/dataSource/opcode 及身份字段
    comparison: 与独立 512-bit line 历史核对先 dataID=0 后 dataID=2、be 全 1、逐字节 ~^ dataCheck、背压保持、无丢拍或重复拍，并在有限窗口内确认无额外数据拍
  - id: CK-MEM-RSP
    requirement: FC-MEM-RSP
    stimulus: 在下游内存事务在途时按合法时序驱动 io_out_rx_rsp 与 io_out_rx_dat（两拍），覆盖不同 opcode 与 txnID，并包含延迟到达；不含未匹配 txnID（合法域外）
    observation: 下游输入与后续 io_in_rx_rsp/dat/snp 的响应、数据及事务结清时刻
    comparison: 与独立事务模型按 txnID 与 dataID 配对，核对每笔在途事务被正确结清且数据组装顺序正确
  - id: CK-MEM-BYPASS
    requirement: FC-MEM-BYPASS
    stimulus: 创建同 {tag,set} 的 7'h1D 在途写内存项，并在其未完成时提交同地址 clean/write 类请求与读请求，覆盖 bypass 与冲突屏蔽触发条件
    observation: 下游 io_out_tx_req/io_out_tx_dat 的请求次数与顺序、上游响应与数据交付次数
    comparison: 与独立并发模型核对每笔请求仅产生预期次数的下游写与上游响应，无重复、无丢失；内部 fakeRsp 不可直接观察
  - id: CK-RSP-CHAN
    requirement: FC-RSP-CHAN
    stimulus: 触发多类需要响应的请求，并对 io_in_rx_rsp_ready 施加背压与恢复，覆盖同行响应汇聚与不同 resp/fwdState/dbID
    observation: io_in_rx_rsp 握手沿的全部字段与保持行为
    comparison: 与独立事务预期核对 txnID/tgtID/srcID 身份配对、opcode 低 5 位、背压稳定与每笔恰好一次响应，并在有限窗口内确认无额外响应（据此可判定响应丢失/重复）；响应码语义保持 open
  - id: CK-DAT-CHAN
    requirement: FC-DAT-CHAN
    stimulus: 触发需要向上游返回数据的命中读请求，对 io_in_rx_dat_ready 施加背压与恢复，覆盖连续两拍与末拍同拍接受
    observation: io_in_rx_dat 每拍 valid/ready 与 dataID/data/be/dataCheck/dataSource/opcode 及身份字段
    comparison: 与独立写入/内存数据核对两拍顺序、dataID 0/2、be 全 1、逐字节 ~^ dataCheck、背压保持与无丢拍，并在有限窗口内确认无额外数据拍
  - id: CK-SNP-CHAN
    requirement: FC-SNP-CHAN
    stimulus: 建立会触发 snoop 的目录状态（peer 命中或替换/snpTask），再发起相应请求，并对 io_in_rx_snp_ready 施加背压
    observation: io_in_rx_snp 握手沿全部字段（txnID/fwdNID/fwdTxnID/opcode/addr 45 位/doNotGoToSD/retToSrc）与 io_snpMask_0 电平
    comparison: 与独立 snoop 预期核对 snoop 地址 {addr[47:6],3'b000}（低 3 位为 0、请求 addr[5:3] 不出现）、字段与身份配对、背压保持，并在有限窗口内确认每个 snoopTask 恰好一次且无额外 snoop；snpMask 采样约定 open
  - id: CK-SNP-RSP
    requirement: FC-SNP-RSP
    stimulus: 在 snoop 在途时按合法时序驱动 io_in_tx_rsp 与 io_in_tx_dat（含匹配 txnID、响应 opcode 7'h1/7'h2 与数据两拍），观察后续上游交付
    observation: 上游输入与随后 io_in_rx_rsp/dat 的输出及事务结清
    comparison: 与独立 snoop 事务模型按 txnID 配对，核对回执后正确推进并最终交付且无超发
  - id: CK-COMPLETE
    requirement: FC-COMPLETE
    stimulus: 待独立义务表确认后对每类 opcode 定义完整激励组合；当前先覆盖可观察的有限完成与无超发/无丢失
    observation: 每笔输入请求对账 io_in_rx_rsp/dat/snp 与 io_out_tx_req/dat 的次数、身份与顺序
    comparison: 以独立事务账本逐笔结清并检查有限窗口内无额外响应；义务映射未确认前保持 INCOMPLETE
  - id: CK-L3MISS
    requirement: FC-L3MISS
    stimulus: 分别构造仅命中 self、仅 miss 与多个在途命中/miss 混合的请求序列，并在 respInfo 项释放前后观察
    observation: io_l3Miss 组合电平与对应外部响应时刻
    comparison: 以独立模型核对连线关系（存在 valid 且 is_miss 项时为 1，否则为 0），并在 respInfo 全部释放后的窗口确认 io_l3Miss 回到 0；与具体响应采样拍的关系待上层确认
  - id: CK-SNPMASK
    requirement: FC-SNPMASK
    stimulus: 构造需要 snoop 与不需要 snoop 的请求，并覆盖 snoop 任务撤销后的周期
    observation: io_snpMask_0 组合电平与 io_in_rx_snp_valid/ready 的关系
    comparison: 以独立的 snpVec 期望核对公式，并在 snoop 任务撤销后的窗口确认 io_snpMask_0 按公式回落；由于无 valid 门控，需消歧的采样拍保持 open
  - id: CK-CLK-RST
    requirement: FC-CLK-RST
    stimulus: 在空闲与在途两种状态断言异步 reset 并保持若干拍后释放，覆盖复位释放后的首个可观察周期
    observation: 顶层所有输出 valid 与状态型输出在复位期间与释放后的取值
    comparison: 与独立复位预期核对输出 valid 清零及释放后逐渐恢复；数据阵列残留与内部状态不可直接观察
  - id: CK-RST-SWEEP
    requirement: FC-RST-SWEEP
    stimulus: reset 释放后在 sweep 期间与结束后分别提交合法请求，观察请求被推进与首个外部响应出现的时刻
    observation: 外部请求接受时刻、下游/上游首次活动时刻与响应延迟；resetFinish 与 resetIdx 不可见
    comparison: 与独立 sweep 时长模型核对最晚可用时刻与 sweep 期间无目录读活动；精确时长与首请求保证保持 open
  - id: CK-RST-INFLIGHT
    requirement: FC-RST-INFLIGHT
    stimulus: 在存在未完成请求、下游在途内存事务与 snoop 时断言 reset，复位释放后再提交新事务
    observation: 复位前后 io_in_rx_rsp/dat/snp 与 io_out_tx_req/dat 的行为及新事务结果
    comparison: 待复位取消合同确认后定义；当前保留 FAIL/INCOMPLETE，不得宣称通过
```
