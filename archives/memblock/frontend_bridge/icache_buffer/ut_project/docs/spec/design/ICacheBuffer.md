
# ICacheBuffer 设计规格

## 范围与来源

本文件约定本次真实 RTL 单元验证的 DUT 身份、责任边界、候选行为要求、观察点、主要风险、覆盖目标与退出约定。

- 逻辑身份：`frontend_bridge/icache_buffer`；生成 top：`ICacheBuffer`；源码位置：`src/main/scala/xiangshan/mem/MemBlock.scala:298`（本地输入 `ICacheBuffer/MemBlock.scala#L292-L303`）；实例样本：`XSTop.core_with_l2.core.memBlock.inner_frontendBridge.icache`；绑定样本：`public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`（含 `--fpga-platform --reset-gen`）。以上身份信息来自启动时提供且未变化的 `ICacheBuffer/design__icache_buffer.md#切分与硬件绑定（2026-11-16）`。
- 本次使用的是固定生成的 RTL（`ICacheBuffer/ICacheBuffer.sv`、`Queue2_TLBundleA_7.sv`、`Queue2_TLBundleD_7.sv`、`ram_2x281.sv`、`ram_2x358.sv`，CIRCT firtool-1.162.0-param 生成），顶层模块没有可覆盖的 Verilog 参数。行为要求尚无独立成文合同：`ICacheBuffer/design__icache_buffer.md` 与 `ICacheBuffer/verification__icache_buffer.md` 仍是草稿（接口、行为、验证项为 TODO），且当前 `document_mode=derive`，因此除身份定位外，本文件的行为要求均保持 `inferred` 或 `open`，不得当作独立正确性证明。
- 本 DUT 是 L1I 缓存到 L2 之间 TileLink（TL）通路的缓冲器，由四个 2 项排队模块组成：A 通道两级串联的 `Queue2_TLBundleA_7`（`nodeOut_a_q`、`nodeOut_a_q_1`）和 D 通道两级串联的 `Queue2_TLBundleD_7`（`nodeIn_d_q`、`nodeIn_d_q_1`）。它只搬运字段，不生成或响应 TL 事务，不维护按 source 的 outstanding 表，不做响应匹配、重排、合并或去重。

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| A 通道顺序转发 | 根源码 `MemBlock.scala#L293-L303` 与生成 RTL；本层负责 in.a 到 out.a 的两级队列保序与每项恰好一次交付 | R-A-FORWARD | 上游请求合法性、下游响应匹配与协议语义由 L1I/L2 承接 |
| A 通道字段映射 | 生成 RTL `ICacheBuffer.sv#L60-L115`；本层负责常量改写与 source/address/user_alias 透传 | R-A-CONST, R-A-PASSTHRU | a 输出内部 mask/data 未导出，是否属于消费者义务待合同确认 |
| A 通道容量与背压 | 生成 RTL 两级 `Queue2_TLBundleA_7`；本层负责仅在有容量时接受、满时反压且不覆盖已接受项 | R-A-BUFFER | 容量 4 项与满条件为 RTL 推断，待独立合同确认 |
| D 通道顺序转发 | 根源码与生成 RTL；本层负责 out.d 到 in.d 的两级队列保序与每项恰好一次输出 | R-D-FORWARD | 下游响应来源语义与 outstanding 管理由 L2/上层承接 |
| D 通道字段映射 | 生成 RTL `ICacheBuffer.sv#L116-L163`；本层负责可观察字段透传 | R-D-FIELDS | in.d 未导出 param/size/sink，是否属于消费者义务待合同确认 |
| D 通道容量与无反压 | 生成 RTL 两级 `Queue2_TLBundleD_7` 与固定 deq_ready；本层负责仅接受有容量项且不覆盖已接受未交付项 | R-D-BUFFER | 满状态可达性与 out.d ready 恒 1 为结构推断，待确认 |
| 双通道独立并发 | 生成 RTL `ICacheBuffer.sv#L60-L163` 两个独立队列链；本层负责 A/D 通道互不阻塞、互不串扰 | R-CHANNEL-INDEPENDENCE | 两通道间是否存在上层仲裁或耦合约束待合同确认 |
| 在途复位 | 仅有设计身份与 RTL 线索，独立复位合同缺失 | R-RESET | 复位生效沿、在途取消或保留语义待确认；未确认前不算已验证 |

## 接口、单位与合法输入域

### 端口清单（对照 `ICacheBuffer/ICacheBuffer.sv#L2-L36`）

下表按顶层模块端口声明逐项列出方向（相对本 DUT）、位宽与连接关系。顶层无 Verilog 参数，所有端口如下：

| 端口 | 方向 | 位宽 | 连接/说明 |
|---|---|---|---|
| `clock` | input | 1 | 四个 `Queue2_*` 实例与两个 RAM 的公共时钟；所有状态在 `posedge clock` 更新 |
| `reset` | input | 1 | 传给全部四个 `Queue2_*`；各队列在 `posedge reset` 异步清空指针与 `maybe_full`，RAM 内容不复位 |
| `auto_in_a_ready` | output | 1 | 接 `nodeOut_a_q.io_enq_ready`（第一级 A 队列 `~full`） |
| `auto_in_a_valid` | input | 1 | 接 `nodeOut_a_q.io_enq_valid` |
| `auto_in_a_bits_source` | input | 4 | 原样进入 `nodeOut_a_q.io_enq_bits_source` |
| `auto_in_a_bits_address` | input | 48 | 原样进入 `nodeOut_a_q.io_enq_bits_address` |
| `auto_in_a_bits_user_alias` | input | 2 | 原样进入 `nodeOut_a_q.io_enq_bits_user_alias` |
| `auto_in_d_valid` | output | 1 | 接 `nodeIn_d_q_1.io_deq_valid`（第二级 D 队列 `~empty`）；无配套 ready 端口 |
| `auto_in_d_bits_opcode` | output | 4 | `nodeIn_d_q_1.io_deq_bits_opcode` |
| `auto_in_d_bits_source` | output | 4 | `nodeIn_d_q_1.io_deq_bits_source` |
| `auto_in_d_bits_denied` | output | 1 | `nodeIn_d_q_1.io_deq_bits_denied` |
| `auto_in_d_bits_data` | output | 256 | `nodeIn_d_q_1.io_deq_bits_data` |
| `auto_in_d_bits_corrupt` | output | 1 | `nodeIn_d_q_1.io_deq_bits_corrupt` |
| `auto_out_a_ready` | input | 1 | 接 `nodeOut_a_q_1.io_deq_ready` |
| `auto_out_a_valid` | output | 1 | 接 `nodeOut_a_q_1.io_deq_valid`（第二级 A 队列 `~empty`） |
| `auto_out_a_bits_opcode` | output | 4 | `nodeOut_a_q_1.io_deq_bits_opcode`，固定为 `4'h4` |
| `auto_out_a_bits_param` | output | 3 | `nodeOut_a_q_1.io_deq_bits_param`，固定为 `3'h0` |
| `auto_out_a_bits_size` | output | 3 | `nodeOut_a_q_1.io_deq_bits_size`，固定为 `3'h6` |
| `auto_out_a_bits_source` | output | 4 | 随请求透传 |
| `auto_out_a_bits_address` | output | 48 | 随请求透传 |
| `auto_out_a_bits_user_alias` | output | 2 | 随请求透传 |
| `auto_out_a_bits_user_reqSource` | output | 5 | 固定为 `5'h1`（端口名大小写按 RTL：`user_reqSource`） |
| `auto_out_a_bits_corrupt` | output | 1 | 固定为 `1'h0` |
| `auto_out_d_ready` | output | 1 | 接 `nodeIn_d_q.io_enq_ready`（第一级 D 队列 `~full`） |
| `auto_out_d_valid` | input | 1 | 接 `nodeIn_d_q.io_enq_valid` |
| `auto_out_d_bits_opcode` | input | 4 | 进入第一级 D 队列并导出到 `in.d` |
| `auto_out_d_bits_param` | input | 2 | 进入第一级 D 队列，但未在 `in.d` 导出 |
| `auto_out_d_bits_size` | input | 3 | 进入第一级 D 队列，但未在 `in.d` 导出 |
| `auto_out_d_bits_source` | input | 4 | 进入第一级 D 队列并导出到 `in.d` |
| `auto_out_d_bits_sink` | input | 10 | 进入第一级 D 队列，但未在 `in.d` 导出 |
| `auto_out_d_bits_denied` | input | 1 | 进入第一级 D 队列并导出到 `in.d` |
| `auto_out_d_bits_data` | input | 256 | 进入第一级 D 队列并导出到 `in.d` |
| `auto_out_d_bits_corrupt` | input | 1 | 进入第一级 D 队列并导出到 `in.d` |

### 字段映射（A 通道）

`nodeOut_a_q` 与 `nodeOut_a_q_1` 串联；顶层在 `nodeOut_a_q` 的 `io_enq_bits_*` 处对固定字段赋值（`ICacheBuffer.sv#L65-L74`），第二级只传递第一级输出（`ICacheBuffer.sv#L88-L115`）：

| 输出字段 | 宽度 | 输入来源/常量 | 说明 |
|---|---|---|---|
| `opcode` | 4 | `4'h4` | 常量改写，与 `auto_in_a` 无关 |
| `param` | 3 | `3'h0` | 常量改写 |
| `size` | 3 | `3'h6` | 常量改写；协议含义待独立合同确认 |
| `source` | 4 | `auto_in_a_bits_source` | 逐位透传 |
| `address` | 48 | `auto_in_a_bits_address` | 逐位透传 |
| `user_alias` | 2 | `auto_in_a_bits_user_alias` | 逐位透传 |
| `user_reqSource` | 5 | `5'h1` | 常量改写 |
| `mask` | 32 | `32'hFFFFFFFF` | 内部写入两级 RAM，顶层无导出端口 |
| `data` | 256 | `256'h0` | 内部写入两级 RAM，顶层无导出端口 |
| `corrupt` | 1 | `1'h0` | 常量改写，导出为 `auto_out_a_bits_corrupt` |

### 字段映射（D 通道）

`nodeIn_d_q` 与 `nodeIn_d_q_1` 串联；第一级接收 `auto_out_d_*` 全部字段，第二级输出到 `auto_in_d_*`（`ICacheBuffer.sv#L116-L163`）：

| 输出字段 | 宽度 | 输入来源 | 说明 |
|---|---|---|---|
| `opcode` | 4 | `auto_out_d_bits_opcode` | 逐位透传 |
| `param` | 2 | `auto_out_d_bits_param` | 写入两级 RAM，但 `auto_in_d` 未导出 |
| `size` | 3 | `auto_out_d_bits_size` | 写入两级 RAM，但 `auto_in_d` 未导出 |
| `source` | 4 | `auto_out_d_bits_source` | 逐位透传 |
| `sink` | 10 | `auto_out_d_bits_sink` | 写入两级 RAM，但 `auto_in_d` 未导出 |
| `denied` | 1 | `auto_out_d_bits_denied` | 逐位透传 |
| `data` | 256 | `auto_out_d_bits_data` | 逐位透传 |
| `corrupt` | 1 | `auto_out_d_bits_corrupt` | 逐位透传 |

### 队列结构、握手与时序（RTL 推断）

两个队列模块结构相同（`Queue2_TLBundleA_7.sv#L76-L155`、`Queue2_TLBundleD_7.sv#L71-L147`）：`enq_ptr_value`/`deq_ptr_value` 各 1 bit，`maybe_full` 1 bit；`ptr_match = (enq_ptr_value == deq_ptr_value)`，`empty = ptr_match & ~maybe_full`，`full = ptr_match & maybe_full`，`do_enq = ~full & io_enq_valid`，`do_deq = io_deq_ready & ~empty`；`io_enq_ready = ~full`，`io_deq_valid = ~empty`。RAM 为 2 项、组合读（`assign R0_data = Memory[R0_addr]`，`R0_clk`/`R0_en` 未参与逻辑），写入发生在 `do_enq` 的时钟上升沿。因此：

- 每级队列最多保存 2 项；同一拍可同时 `do_enq` 与 `do_deq`（`do_enq != do_deq` 时才更新 `maybe_full`）。
- 从 `in.a` 接受沿到 `out.a` 首次有效至少经过两级队列的转移，输出有效是状态寄存器（经组合 `~empty`）的函数，输入 `valid` 不会组合直通到输出 `valid`；下游 `ready=1` 时稳态吞吐为每拍 1 个 beat。
- A 通道两级 `io_deq_ready`/`io_enq_ready` 级联；当 `auto_out_a_ready=0` 时第二级可先填满 2 项，随后第一级再填满 2 项，因此候选总容量为 4 项，`auto_in_a_ready` 仅在两级均满时拉低（结构推断，待合同确认）。
- D 通道第二级 `io_deq_ready` 固定为 `1'h1`（`ICacheBuffer.sv#L153`）；由上述状态转移可推得第二级与第一级均不会进入 `full`（在已复位且合法时钟驱动下每级最多驻留 1 项），故 `auto_out_d_ready` 恒为 1、总在途至多 2 项。该结论是 RTL 结构推断，不能替代独立合同，且未在本阶段运行验证。
- `in.d` 无 `ready` 端口：`auto_in_d_valid` 有效拍即表示一个响应在 `in.d` 上出现，消费者必须在每个上升沿采样；第二级在 `deq_ready=1` 下于下一拍无条件出队。若消费者漏采，该拍数据将不再重复出现。

### 时钟、复位与合法域

- 时钟：仅 `clock` 一个时钟域；两个 RAM 的写时钟与四个队列的状态时钟均为 `clock`。
- 复位：四个队列均为 `always @(posedge clock or posedge reset)`，`reset=1` 时异步清零 `enq_ptr_value`、`deq_ptr_value`、`maybe_full`（`Queue2_TLBundleA_7.sv#L84-L98`、`Queue2_TLBundleD_7.sv#L80-L94`）。RAM 存储阵列不随复位清零。复位后组合结果为 `empty=1`、`full=0`，因此 `auto_in_a_ready=1`、`auto_out_a_valid=0`、`auto_out_d_ready=1`、`auto_in_d_valid=0`；这是从 RTL 推出的观察，不是独立复位合同。`reset` 释放后的首拍行为与在途事务取消语义见 `R-RESET`（`open`）。
- 单位/身份：每个握手沿（A 通道 `valid && ready`）或 `in.d` 有效拍搬运一个 TL beat；A 通道身份由 `source`/`address`/`user_alias` 区分，D 通道身份由 `source` 与 `opcode`/`data` 等可观察字段区分；`data` 为 256 bit，A 内部 `mask` 为 32 bit。
- 合法输入域：RTL 仅显示输入在 `ready` 为高时被无条件接收并改写/传递字段，不检查 `opcode`/`size`/对齐/`user_alias`/`source` 唯一性、同拍并发或撤销。由于 `ICacheBuffer/design__icache_buffer.md` 与 `ICacheBuffer/verification__icache_buffer.md` 的接口、合法域与行为仍为 TODO，且未提供 producer/consumer 合同，合法输入域保持 `open`；不得把端口形状或 RTL 分支当作合法域依据。
- 上下游责任：`in.a` 来自 L1I 请求侧、`out.a` 去向 L2；`out.d` 来自 L2 响应侧、`in.d` 去向 L1I 响应消费侧。本层只做缓冲与字段传递/常量改写，不做响应匹配、按 source 的 outstanding 管理、重排、合并、去重、协议检查或 flush/redirect 处理；这些由上下游承接。`MemBlock.scala#L292-L303` 显示本模块为 `FrontendBridge` 中的 `icache` 缓冲（同组还有 `icachectrl`、`instr_uncache`），本次只覆盖 `ICacheBuffer` 实例。

## 可观察性与残余

按 observation-precision 方法对内部字段、源码读写者与顶层端口做三向核对；顶层导出情况如下（RTL 行号见上节）：

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 源码读写者 | 消费者需要 | 判断 | 关闭条件 | 承接/影响 |
|---|---|---|---|---|---|---|---|---|
| O-A-MASK | A 通道 `mask` | 32 bit（`nodeOut_a_q` 输出经 `nodeOut_a_q_1` 写入 RAM） | 无顶层端口 | 写：`ICacheBuffer.sv#L72` 常量 `32'hFFFFFFFF`；读：第二级 `io_deq_bits_mask` 为 `/* unused */`（`#L112`） | 未提供 L1I/L2 消费合同 | 未验证：无端口且无合法观察路径；不得从需求删除 | 取得消费者合同并明确是否需要该字段及导出/观察方式 | L1I/L2 消费者；影响 `R-A-CONST` 不能宣称完整证明 |
| O-A-DATA | A 通道 `data` | 256 bit | 无顶层端口 | 写：`#L73` 常量 `256'h0`；读：第二级 `io_deq_bits_data` 为 `/* unused */`（`#L113`） | 未提供 | 未验证：同上 | 同上 | 同上 |
| O-D-PARAM | D 通道 `param` | 2 bit | 无顶层端口 | 写：`#L122` 从 `auto_out_d_bits_param` 采样；第二级 `io_deq_bits_param` 为 `/* unused */`（`#L156`） | 未提供 L1I 消费合同 | 未验证：无端口且无合法观察路径 | 取得消费者合同并明确是否需要导出/观察 | L1I 消费者；影响 `R-D-FIELDS` |
| O-D-SIZE | D 通道 `size` | 3 bit | 无顶层端口 | 写：`#L123`；第二级未导出（`#L157`） | 未提供 | 未验证：同上 | 同上 | 同上 |
| O-D-SINK | D 通道 `sink` | 10 bit | 无顶层端口 | 写：`#L125`；第二级未导出（`#L159`） | 未提供 | 未验证：同上 | 同上 | 同上 |

- 可从顶层观察：`in.a` 的 `ready` 与输入 bits（`valid`、`source`、`address`、`user_alias`）；`out.a` 的 `valid`/`ready` 与全部导出 bits；`in.d` 的 `valid` 与导出 bits；`out.d` 的 `ready` 与全部输入 bits。
- 内部不可从顶层观察：`nodeOut_a_q_io_deq_bits_mask`、`nodeOut_a_q_io_deq_bits_data`（以及第二级对应 RAM 内容）、`nodeIn_d_q*` 的 `param`/`size`/`sink`。这些字段在本层 RTL 中被写入或传递，但未导出；是否属于消费者义务需独立合同确认，取得依据前保持未证明残余，不能按现有端口缩小需求。
- 复位期间与复位释放首拍的行为、D 通道满状态可达性以及 A 通道容量 4 均为 RTL 结构推断；需要后续合法激励与独立合同确认，本阶段不把它们记为已验证结论。

## 主要风险

1. 独立行为规格缺失：两份来源文档仍是待设计确认的草稿，行为依据全为 `inferred`/`open`；未确认前不得宣称功能正确。
2. 固定字段改写与丢失字段：A 通道强制 opcode=4'h4、param=3'h0、size=3'h6、user_reqSource=5'h1、mask=32'hFFFFFFFF、data=256'h0、corrupt=1'h0；mask/data（O-A-MASK/O-A-DATA）与 D 的 param/size/sink（O-D-PARAM/O-D-SIZE/O-D-SINK）未导出，存在观察盲区。
3. D 通道无反压：in.d 没有 ready 且第二级 deq_ready 恒 1，输出有效拍若被消费者漏采即会丢项；验证监视器必须逐拍采样，不得等待 ready。
4. 在途复位未定：复位取消或保留在途事务的语义未确认，不能将任何复位现象当作独立正确性依据。
5. 容量/满条件为推断：A 通道两级总容量候选为 4 项；D 通道第二级 deq_ready 固定为 1，结构推断两级均不会满、auto_out_d_ready 恒为 1、总在途至多 2 项；以上均待独立合同或后续动态确认。
6. 原生覆盖采集：`ram_2x281.sv`、`ram_2x358.sv` 带 VCS coverage exclude_file 注释，可能影响原生行覆盖采集；需在覆盖阶段按实际 CoverageInfo 核对，而不是默认跳过。

## 覆盖目标

- 功能覆盖：按 `guide_doc/ut_coverage.md`，覆盖组与覆盖点默认目标为 100%；每个 active 场景都要真实执行并完成独立比较与完成义务；缺口须区分缺要求、缺用例、缺观察与有依据的排除，不得删 bin、降低 goal、缩小交叉或扩大排除范围来取得绿色结果。
- 原生覆盖：当前配置 `ut_native_coverage_thresholds=default`，即行覆盖 90%、分支覆盖 90%、翻转覆盖 90%（分支/翻转仅针对实际采集到的指标），行覆盖必须采集；未命中零点需逐项审阅并给出 gap 或带独立依据的 justified/optional 处置。
- 本阶段尚未运行任何仿真或覆盖采集，以上是目标与判定口径，不是已达到的覆盖结论。

## 退出约定与残余

- 任务为 `full configured scope` 的完整配置工作流。强制硬件通过验收要求：所有 active 场景在真实原生 DUT 上执行并完成独立 oracle 比较与完成义务；功能覆盖达到默认 100% 目标；原生覆盖满足默认阈值或对每个剩余零点给出经审阅的独立处置；所有必验要求有 confirmed 依据。未确认项保持 `inferred`/`open` 并阻止对应范围记为 PASS。
- 报告交付允许如实披露未完成范围（缺要求、缺用例、缺观察、开放问题、带根因的 FAIL），但报告交付不等于硬件通过，不能把 INCOMPLETE/FAIL/未确认写成 PASS，也不能仅靠登记残余豁免必验缺口。真实设计失败保留 FAIL 并归因；验证设施错误先修复。
- 规格分析阶段只完成行为分组、功能要求、检查点与规格复核，不运行 DUT、不编写或执行用例，也不声称功能已验证；验证规格中的场景矩阵、实现与运行证据由后续阶段补齐。

## 待确认问题

| 问题 | 当前状态与依据 | 影响的验收项 | next_action |
|---|---|---|---|
| 双通道间是否存在仲裁或耦合约束 | 生成 RTL 为两个独立 Queue2 级联，仅共享 clock/reset；无上层合同 | R-CHANNEL-INDEPENDENCE | 请设计负责人确认通道独立性；确认前保持 inferred |
| TLBuffer 合同中的容量、时延与背压语义 | 仅 RTL 推断：两级各 2 项；A 候选总容量 4 项且满时反压；D 第二级 deq_ready=1，候选 full 不可达、out.d_ready 恒 1、总在途至多 2 项；in.d 无 ready | R-A-BUFFER、R-D-BUFFER、R-A-FORWARD、R-D-FORWARD | 请设计负责人确认合同；确认前保持 inferred |
| A 通道字段常量改写与 mask/data 观察责任 | 来自 `ICacheBuffer.sv#L60-L115` 与 O-A-MASK/O-A-DATA 推断 | R-A-CONST, R-A-PASSTHRU | 请设计负责人确认字段改写与 mask/data 是否属于本层义务 |
| 上游/下游合法输入域与字段裁剪责任 | 来源文档 TODO，无 producer/consumer 许可说明 | 全部要求的前置条件 | 请提供 producer/consumer 接口合同或确认输入域 |
| 在途复位语义与生效沿 | 来源文档 TODO，无独立复位合同 | R-RESET | 请设计负责人确认复位合同；确认前保持 open，不计为已验证 |

```yaml
kind: design
dut: ICacheBuffer
behavior_groups:
  - id: G-A-FORWARD
    behavior: 上游 in.a 请求经两级队列缓冲按接受顺序转发到下游 out.a，并且只在有效握手沿交付每一项
    source: ICacheBuffer/ICacheBuffer.sv#L60-L115
    responsibility: 本层 ICacheBuffer 的 A 通道顺序转发；上游请求生成、下游响应匹配与 TL 协议语义不属于本层
    requirements: [R-A-FORWARD]
  - id: G-A-FIELDS
    behavior: A 通道导出字段按固定常量改写（opcode/param/size/user_reqSource/corrupt）并对 source/address/user_alias 逐位透传，内部 mask/data 不导出
    source: ICacheBuffer/ICacheBuffer.sv#L60-L115
    responsibility: 本层 ICacheBuffer 的 A 通道字段映射；mask/data 是否属于消费者义务待独立合同确认
    requirements: [R-A-CONST, R-A-PASSTHRU]
  - id: G-A-BUFFER
    behavior: A 通道仅在容量可用时接受请求，满时反压且不覆盖已接受项，下游恢复后按接受顺序清空
    source: ICacheBuffer/ICacheBuffer.sv#L60-L115；ICacheBuffer/Queue2_TLBundleA_7.sv#L76-L97
    responsibility: 本层 ICacheBuffer 的 A 通道容量与背压；容量值、满条件与时序待合同确认
    requirements: [R-A-BUFFER]
  - id: G-D-FORWARD
    behavior: 下游 out.d 响应经两级队列缓冲按接受顺序转发到上游 in.d，并且每个有效拍恰好输出一次
    source: ICacheBuffer/ICacheBuffer.sv#L116-L163
    responsibility: 本层 ICacheBuffer 的 D 通道顺序转发；响应语义与 outstanding 管理不属于本层
    requirements: [R-D-FORWARD]
  - id: G-D-FIELDS
    behavior: D 通道可观察输出字段逐位透传，param/size/sink 被采样写入但未在 in.d 导出
    source: ICacheBuffer/ICacheBuffer.sv#L116-L163；ICacheBuffer/Queue2_TLBundleD_7.sv#L140-L147
    responsibility: 本层 ICacheBuffer 的 D 通道字段映射；被裁剪字段是否属于本层义务待独立合同确认
    requirements: [R-D-FIELDS]
  - id: G-D-BUFFER
    behavior: D 通道仅在容量可用时接受响应且不覆盖已接受未交付项；第二级 deq_ready 固定为 1，结构上 out.d ready 恒高、在途至多 2 项
    source: ICacheBuffer/ICacheBuffer.sv#L116-L163；ICacheBuffer/Queue2_TLBundleD_7.sv#L71-L93
    responsibility: 本层 ICacheBuffer 的 D 通道容量与无反压行为；满状态可达性待确认
    requirements: [R-D-BUFFER]
  - id: G-CHANNEL-INDEPENDENCE
    behavior: A 与 D 两个通道只共享 clock 与 reset，各自按本通道输入历史保序转发，互不阻塞、互不重排、互不串扰
    source: ICacheBuffer/ICacheBuffer.sv#L60-L163
    responsibility: 本层 ICacheBuffer 的双通道独立并发；跨接口协作与系统级一致性问题不属于本层
    requirements: [R-CHANNEL-INDEPENDENCE]
  - id: G-RESET
    behavior: 复位期间缓冲状态与在途事务处置
    source: pending-owner-confirmation
    responsibility: 本层 ICacheBuffer 的复位响应；生效沿与在途取消边界待确认
    requirements: [R-RESET]
requirements:
  - id: R-A-FORWARD
    statement: 在 auto_in_a_valid 与 auto_in_a_ready 同时有效的上升沿接受的请求，按接受顺序从下游 A 通道输出，并仅在 auto_out_a_valid 与 auto_out_a_ready 同时有效的上升沿交付，每个已接受请求恰好交付一次且不丢失、不重复、不重排
    precondition: reset 已释放且输入满足合法域（合法域为从 RTL 反推的候选，待上游 producer 合同确认）
    observation: auto_out_a_valid、auto_out_a_ready 与 auto_out_a_bits 的握手快照，与独立输入历史 FIFO 逐身份比较，并核对所有在途请求最终结清
    timing: 下游可任意背压，接受与交付可不同拍，仅要求保序与每项恰好一次；候选结构为两级各 2 项串联，每项须依次经两级队列转移，输出 valid 是队列状态的组合函数而非输入 valid 的直通，下游 ready 常高时稳态吞吐每拍 1 项（均为 RTL 推断，待合同确认）
    source: ICacheBuffer/ICacheBuffer.sv#L60-L115；ICacheBuffer/Queue2_TLBundleA_7.sv#L76-L97；ICacheBuffer/MemBlock.scala#L293-L303
    basis: inferred
    next_action: 向设计负责人确认 TLBuffer 的容量、时延、背压与保序合同，确认后再评估转为 confirmed
  - id: R-A-CONST
    statement: 下游 A 通道导出字段中 opcode 恒为 4'h4、param 恒为 3'h0、size 恒为 3'h6、user_reqSource 恒为 5'h1、corrupt 恒为 1'h0，不随输入字段变化；内部 mask 写为 32'hFFFFFFFF、data 写为 256'h0，但二者顶层未导出（见 O-A-MASK/O-A-DATA）
    precondition: 与 R-A-FORWARD 相同
    observation: 在 auto_out_a_valid 与 auto_out_a_ready 握手沿采样 opcode、param、size、user_reqSource、corrupt；mask 与 data 在顶层未导出，保留为未证明残余
    timing: 与 R-A-FORWARD 同拍交付，常量独立于输入字段
    source: ICacheBuffer/ICacheBuffer.sv#L65-L74；ICacheBuffer/ICacheBuffer.sv#L105-L114
    basis: inferred
    next_action: 请设计负责人确认字段常量改写与 mask/data 责任是否属于本层合同，确认前不将常量行为当作独立验收依据
  - id: R-A-PASSTHRU
    statement: 下游 A 通道导出的 source、address、user_alias 与对应已接受请求的 auto_in_a_bits_source、auto_in_a_bits_address、auto_in_a_bits_user_alias 逐位相同，不因缓冲或常量改写而改变
    precondition: 与 R-A-FORWARD 相同
    observation: 在 auto_in_a 接受沿记录 source/address/user_alias，在 auto_out_a 握手沿按请求身份逐位比较
    timing: 与 R-A-FORWARD 同拍交付，字段随请求身份保序对应
    source: ICacheBuffer/ICacheBuffer.sv#L68-L70；ICacheBuffer/ICacheBuffer.sv#L108-L110
    basis: inferred
    next_action: 请上游 producer 合同确认 source/address/user_alias 的位宽与合法编码域；确认前保持 inferred
  - id: R-A-BUFFER
    statement: 仅在有容量时接受新请求，已接受但未交付的请求不得被覆盖；下游背压导致缓冲满时 ready 拉低，下游恢复后继续按接受顺序交付直至清空。RTL 候选容量为两级各 2 项（总 4 项），in.a ready 接第一级 enq_ready（~full），下游 ready=0 时第二级先满、第一级随后满
    precondition: 输入满足合法域且 reset 已释放
    observation: 在握手沿采样 auto_in_a_ready、auto_in_a_valid、auto_out_a_ready、auto_out_a_valid；统计已接受与已交付身份，在满状态施加 valid 检查不丢失已有项
    timing: 下游背压可任意持续；容量 4 项、满条件与背压传播路径均由两级 Queue2 结构推断（A 通道第二级 deq_ready=auto_out_a_ready，第一级 deq_ready=第二级 enq_ready），待合同确认
    source: ICacheBuffer/ICacheBuffer.sv#L60-L115；ICacheBuffer/Queue2_TLBundleA_7.sv#L76-L97
    basis: inferred
    next_action: 请设计负责人确认缓冲深度、满条件与背压合同；确认前容量仅作为候选观察
  - id: R-D-FORWARD
    statement: 在 auto_out_d_valid 与 auto_out_d_ready 同时有效的上升沿接受的下游 D 通道响应，按接受顺序在每个 auto_in_d_valid 有效拍从 in.d 输出，每个已接受响应恰好出现一次且不丢失、不重复、不重排；in.d 无 ready 端口，有效拍即输出一次
    precondition: reset 已释放且下游满足 D 通道 valid/bits 协议
    observation: 逐上升沿采样 auto_out_d_valid、auto_out_d_ready 与 auto_in_d_valid；in.d 有效拍即采样其 bits 并比较，不等待 ready，并核对所有已接受响应最终出现并结清
    timing: out.d 侧理论上由 auto_out_d_ready 反压，但第二级 deq_ready 固定为 1，结构推断两级均不会满、auto_out_d_ready 恒为 1；每项依次经两级队列，输出 valid 最早在 out.d 接受沿后的下一个上升沿之后出现，无后续项时在 in.d 上持续一个时钟拍并在下一沿被第二级无条件出队，需按逐拍采样核对恰好一次
    source: ICacheBuffer/ICacheBuffer.sv#L116-L163；ICacheBuffer/Queue2_TLBundleD_7.sv#L76-L97；ICacheBuffer/MemBlock.scala#L293-L303
    basis: inferred
    next_action: 请设计负责人确认 D 通道无下游反压的时序与延迟边界
  - id: R-D-FIELDS
    statement: in.d 输出的 opcode、source、denied、data、corrupt 与对应已接受下游 D 响应逐位相同；param、size、sink 被采样写入两级队列 RAM 但未在 in.d 导出（见 O-D-PARAM/O-D-SIZE/O-D-SINK）
    precondition: 与 R-D-FORWARD 相同
    observation: 在 auto_in_d_valid 有效拍采样 opcode、source、denied、data、corrupt 并比对；param、size、sink 在顶层不可观察，保留为未证明残余
    timing: 与 R-D-FORWARD 同拍
    source: ICacheBuffer/ICacheBuffer.sv#L116-L163；ICacheBuffer/Queue2_TLBundleD_7.sv#L140-L147
    basis: inferred
    next_action: 请上游消费者合同确认被裁剪字段 param、size、sink 是否在本层责任之外
  - id: R-D-BUFFER
    statement: 缓冲仅在有容量时接受下游 D 响应且不覆盖已接受未交付项；未满时应能继续接受响应，不因内部状态丢失或阻塞已接受项。RTL 中 auto_out_d_ready 接第一级 enq_ready（~full），而第二级 deq_ready 固定 1；结构推断在复位后两级均不会进入 full，auto_out_d_ready 恒为 1、总在途至多 2 项
    precondition: 输入满足 D 通道合法域且 reset 已释放
    observation: 握手沿采样 auto_out_d_valid、auto_out_d_ready 与 auto_in_d_valid 序列；对账已接受和已输出身份；若满状态不可达，记录为可达性观察缺口而非默认通过
    timing: 接受与交付可不同拍，仅按序恰好一次；每级物理容量 2 项属推断，但 D 通道满状态在结构上不可达（候选），需在合同或后续动态验证中确认
    source: ICacheBuffer/ICacheBuffer.sv#L116-L163；ICacheBuffer/Queue2_TLBundleD_7.sv#L71-L93
    basis: inferred
    next_action: 请设计负责人确认 D 通道容量与满状态可达性，或提供结构分析依据
  - id: R-CHANNEL-INDEPENDENCE
    statement: 在合法输入下同时向 A、D 通道施加事务时，两个通道各自保持保序与每项恰好一次；A 通道的背压或流量不改变 D 通道的输出序列，D 通道的流量不改变 A 通道的接受与交付序列（除共享 clock/reset 外无跨通道耦合）
    precondition: reset 已释放，两个通道输入满足各自合法域
    observation: 同拍采样两路接口，各自与本通道独立输入历史 FIFO 比较；检查无跨通道串扰、阻塞或重排
    timing: 双通道可在同拍并发接受/交付，通道间无顺序约束（RTL 为两个独立 Queue2 级联，仅共享 clock/reset）
    source: ICacheBuffer/ICacheBuffer.sv#L60-L163
    basis: inferred
    next_action: 请设计负责人确认两通道间不存在本层仲裁或耦合约束；确认前保持 inferred
  - id: R-RESET
    statement: 在途事务期间施加复位时，已接受未交付的 A 与 D 事务是取消还是保留、复位生效沿以及复位期间和释放后的接口义务尚未由独立规格确定；RTL 显示四个 Queue2 的指针与 maybe_full 被高有效异步 reset 清零、RAM 存储阵列不复位，复位后组合上 auto_in_a_ready=1、auto_out_a_valid=0、auto_out_d_ready=1、auto_in_d_valid=0，但这些仅是实现观察，不能视为独立正确性依据
    precondition: 存在已接受未交付事务时施加 reset
    observation: 复位生效沿前后 auto_in_a_ready、auto_out_a_valid、auto_out_d_ready、auto_in_d_valid 以及复位释放后新事务行为
    timing: 复位生效沿与取消边界待确认
    source: pending-owner-confirmation
    basis: open
    next_action: 请设计负责人确认复位合同（同步或异步、在途取消或保留、复位期间 IO 约束）；确认前不得将复位在途场景计为已验证
checkpoints:
  - id: C-A-FORWARD
    requirement: R-A-FORWARD
    stimulus: 复位释放后在 auto_in_a_valid&&auto_in_a_ready 握手沿提交可区分的多个 A 请求（不同 source/address/user_alias 组合），下游 auto_out_a_ready 交替背压与恢复
    observation: 每个 posedge clock 采样 auto_in_a_valid/ready/bits 与 auto_out_a_valid/ready/bits，在有效交付沿保存输出快照并记录上游接受序列
    fields: [auto_in_a_valid, auto_in_a_ready, auto_out_a_valid, auto_out_a_ready, auto_out_a_bits_opcode, auto_out_a_bits_param, auto_out_a_bits_size, auto_out_a_bits_source, auto_out_a_bits_address, auto_out_a_bits_user_alias, auto_out_a_bits_user_reqSource, auto_out_a_bits_corrupt]
    phase: posedge clock 且 auto_in_a_valid&&auto_in_a_ready 记接受；posedge clock 且 auto_out_a_valid&&auto_out_a_ready 记交付
    comparison: 以独立输入历史 FIFO（按接受顺序保存请求身份）为 oracle，逐身份比较顺序与可观察字段；核对每个已接受请求恰好交付一次、无丢失/重复/重排，且观察窗口内无额外输出
    completion: 所有已接受请求在有限观察窗口内全部交付并比较，在途计数归零，后续无未预期输出
  - id: C-A-CONST
    requirement: R-A-CONST
    stimulus: 复位释放后提交字段取值各不相同的多个 A 请求并完成有效下游握手（形成常量不随输入变化的对照）
    observation: 在 auto_out_a 有效握手沿采样 opcode、param、size、user_reqSource、corrupt
    fields: [auto_out_a_bits_opcode, auto_out_a_bits_param, auto_out_a_bits_size, auto_out_a_bits_user_reqSource, auto_out_a_bits_corrupt]
    phase: posedge clock 且 auto_out_a_valid&&auto_out_a_ready
    comparison: 与独立常量预期（4'h4、3'h0、3'h6、5'h1、1'h0）逐项比较；mask 与 data 无顶层端口，记录为未证明残余，不用内部 RAM 值补齐
    completion: 每个已接受请求的交付沿均完成五个导出字段比较；mask/data 残余保持未证明并在规格中留项
  - id: C-A-PASSTHRU
    requirement: R-A-PASSTHRU
    stimulus: 提交 source、address、user_alias 取值互不相同的多个 A 请求并完成有效下游握手
    observation: 接受沿记录 auto_in_a_bits_source/address/user_alias，交付沿采样 auto_out_a_bits_source/address/user_alias
    fields: [auto_in_a_bits_source, auto_in_a_bits_address, auto_in_a_bits_user_alias, auto_out_a_bits_source, auto_out_a_bits_address, auto_out_a_bits_user_alias]
    phase: posedge clock 且 auto_in_a_valid&&auto_in_a_ready 记录输入；posedge clock 且 auto_out_a_valid&&auto_out_a_ready 比较输出
    comparison: 按独立输入历史 FIFO 将每个输出与最早未交付请求对应，逐位比较三个字段，不读取 DUT 内部状态
    completion: 所有已接受请求的三个字段逐位比较完成，在途结清
  - id: C-A-BUFFER
    requirement: R-A-BUFFER
    stimulus: 下游保持 auto_out_a_ready=0 并持续提交足够多不同 A 请求以观察 auto_in_a_ready 拉低，随后释放背压并继续提交直到清空
    observation: 每个 posedge clock 采样 auto_in_a_ready/valid/bits 与 auto_out_a_ready/valid/bits，统计已接受/已交付集合与 ready 序列
    fields: [auto_in_a_ready, auto_in_a_valid, auto_out_a_ready, auto_out_a_valid, auto_out_a_bits_opcode, auto_out_a_bits_source, auto_out_a_bits_address, auto_out_a_bits_user_alias]
    phase: posedge clock 的握手沿（auto_in_a_valid&&ready 记接受，auto_out_a_valid&&ready 记交付）
    comparison: 以独立容量/顺序模型（候选容量 4 项、按输入历史 FIFO 保序）核对仅 ready 有效时接受、满时不再接受且不覆盖旧项、恢复后全部按序交付；容量值按 inferred 候选记录，不把未确认容量当作唯一正确值
    completion: 观察到 ready 拉低与恢复各至少一次，已接受项全部按序交付并结清；若容量/满条件与候选不符则记录为待确认差异，不静默通过
  - id: C-D-FORWARD
    requirement: R-D-FORWARD
    stimulus: 从下游 auto_out_d 在 auto_out_d_valid&&auto_out_d_ready 握手沿提交可区分的多个响应序列（不同 source/opcode/data/corrupt）
    observation: 每个 posedge clock 采样 auto_out_d_valid/ready/bits 与 auto_in_d_valid/bits；in.d 无 ready，有效拍即采样
    fields: [auto_out_d_valid, auto_out_d_ready, auto_out_d_bits_opcode, auto_out_d_bits_source, auto_out_d_bits_denied, auto_out_d_bits_data, auto_out_d_bits_corrupt, auto_in_d_valid, auto_in_d_bits_opcode, auto_in_d_bits_source, auto_in_d_bits_denied, auto_in_d_bits_data, auto_in_d_bits_corrupt]
    phase: posedge clock 且 auto_out_d_valid&&auto_out_d_ready 记接受；posedge clock 且 auto_in_d_valid 记输出拍（无 ready）
    comparison: 以独立输入历史 FIFO 按接受顺序逐项比较可观察字段；核对每个已接受响应恰好出现一次、无丢失/重复/重排
    completion: 所有已接受响应在有限窗口内出现并比较，在途计数归零，观察窗口后无额外 in.d 有效拍
  - id: C-D-FIELDS
    requirement: R-D-FIELDS
    stimulus: 提交 opcode、source、denied、data、corrupt 取值可区分的多个 D 响应并完成接受
    observation: 在 auto_in_d_valid 有效拍采样 opcode、source、denied、data、corrupt
    fields: [auto_in_d_bits_opcode, auto_in_d_bits_source, auto_in_d_bits_denied, auto_in_d_bits_data, auto_in_d_bits_corrupt]
    phase: posedge clock 且 auto_in_d_valid
    comparison: 按独立输入历史 FIFO 逐响应逐位比较五个导出字段；param、size、sink 无顶层端口，记录为未证明残余
    completion: 所有已接受响应的五个导出字段比较完成；param/size/sink 残余保持未证明
  - id: C-D-BUFFER
    requirement: R-D-BUFFER
    stimulus: 持续提交 D 响应并观察 auto_out_d_ready 与 auto_in_d_valid 序列，尝试覆盖满背压条件（连续提交不同响应并改变间隔）
    observation: 每个 posedge clock 采样 auto_out_d_valid/ready 与 auto_in_d_valid/bits
    fields: [auto_out_d_ready, auto_out_d_valid, auto_in_d_valid, auto_in_d_bits_opcode, auto_in_d_bits_source, auto_in_d_bits_denied, auto_in_d_bits_data, auto_in_d_bits_corrupt]
    phase: posedge clock 的握手沿（auto_out_d_valid&&auto_out_d_ready）与 in.d 有效拍
    comparison: 以独立输入历史 FIFO 核对仅接受时入队、无覆盖、按序恰好输出；若候选 full 条件不可达则记录为可达性观察缺口，不默认通过
    completion: 已接受响应全部输出并结清；满条件可达性结论（可达或结构不可达及依据）记录在复核中
  - id: C-CHANNEL-INDEPENDENCE
    requirement: R-CHANNEL-INDEPENDENCE
    stimulus: 在 A 通道施加带背压的请求流同时在 D 通道施加可区分响应流，并交叉改变两路流量与背压
    observation: 每个 posedge clock 同拍采样两路接口 valid/ready/bits，分别记录各自接受与交付序列
    fields: [auto_in_a_valid, auto_in_a_ready, auto_out_a_valid, auto_out_a_ready, auto_out_d_valid, auto_out_d_ready, auto_in_d_valid, auto_out_a_bits_source, auto_in_d_bits_source]
    phase: posedge clock，两路握手沿同拍记录
    comparison: 分别以本通道独立输入历史 FIFO 为 oracle 按身份比较；确认一路的流量或背压不改变另一路的顺序与恰好一次，且所有在途项结清
    completion: 两路所有已接受项均在有限窗口内按序交付并比较，各自在途计数归零
  - id: C-RESET
    requirement: R-RESET
    stimulus: 在存在已接受未交付事务时施加复位（待复位合同确认后定义具体沿与窗口）
    observation: 复位沿前后两路接口 valid/ready 与输出字段，以及复位释放后的新事务
    fields: [auto_in_a_ready, auto_out_a_valid, auto_out_d_ready, auto_in_d_valid]
    phase: 待复位合同确认（同步/异步生效沿）
    comparison: 待设计负责人确认终态定义后再实现独立判据，当前不得计为已完成检查
    completion: 复位合同确认并实现成对实验前保持未完成；不得用队列清空现象当作正确性依据
```


## 规格复核记录（3.4.2）

- 核对范围：对照启动时提供的 `ICacheBuffer/design__icache_buffer.md`（仅“切分与硬件绑定”已确认，接口/行为为 TODO）、`ICacheBuffer/verification__icache_buffer.md`（范围与验证项 TODO）、`ICacheBuffer/MemBlock.scala#L292-L303` 及生成 RTL `ICacheBuffer.sv`、`Queue2_TLBundleA_7.sv`、`Queue2_TLBundleD_7.sv`，逐项核对 8 个 `behavior_groups`、9 条 `requirements` 与 9 个 `checkpoints` 的含义一致性及双向覆盖。
- 一致性结论：9 条要求各自归属且仅归属一个行为组，并各自关联一个检查点；A 通道导出字段（opcode/param/size/source/address/user_alias/user_reqSource/corrupt）与 D 通道导出字段（opcode/source/denied/data/corrupt）均可从要求追到检查点字段与采样相位；A 内部 mask/data 与 D param/size/sink 在 O-A-*/O-D-* 与对应检查点中保持未证明残余，未按端口现状缩小需求。
- 来源核对：原始来源仅确认设计身份与切点，行为合同为 TODO；所有行为要求保持 `inferred`，`R-RESET` 保持 `open`，未将 RTL 观察或本轮自写文档当作 `confirmed`。
- 实际修正：3.1 拆分为按要求的真实行为族并新增双通道独立族 `G-CHANNEL-INDEPENDENCE`；3.2 将 A 字段要求拆为 `R-A-CONST` 与 `R-A-PASSTHRU`；3.3 为每个检查点补齐 fields、有效相位、独立比较规则与完成义务；本轮同步更新范围表、观察影响与待确认问题引用，并移除过期的“本阶段只完成输入盘点”表述。
- 逐行映射：本次 `document_mode=derive` 且 `ut_project/results/input_inventory.json` 的 `documents` 为空，来源草稿仅有身份与 TODO 行，无适用的独立原始输入文档；按 `guide_doc/ut_stages.md` 跳过逐行映射，不补造行号。
- 未确认项：见“待确认问题”表（TLBuffer 容量/时延/背压、字段改写与裁剪责任、合法输入域、在途复位语义、双通道耦合约束）；确认前保持 `inferred`/`open`，不记为已验证。
