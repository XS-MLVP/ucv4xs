

# InstrUncacheBuffer 设计规格

## 范围与来源

本次 DUT 为 `InstrUncacheBuffer`（生成 top 为 `InstrUncacheBuffer`），逻辑身份 `frontend_bridge/instr_uncache_buffer`，源码位置 `InstrUncacheBuffer/MemBlock.scala:272-290`，生成 RTL 为 `InstrUncacheBuffer/InstrUncacheBuffer.sv`。同目录包含两个 2 深度队列模板实例 `Queue2_TLBundleA_11`（A 通道）与 `Queue2_TLBundleD_12`（D 通道），以及两个 2 项 RAM `ram_2x133`、`ram_2x76`。绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`（含 `--fpga-platform --reset-gen`），见输入草稿 `InstrUncacheBuffer/design__instr_uncache_buffer.md` 的切分与硬件绑定章节。

本次任务处于 `ut_document_mode=derive`，`UTProject(action="inspect")` 返回的 `documents` 为空；工作区提供的 `InstrUncacheBuffer/design__instr_uncache_buffer.md` 与 `InstrUncacheBuffer/verification__instr_uncache_buffer.md` 均为含 TODO 的草稿，没有独立接口、协议或微架构合同。因此所有行为要求的 `basis` 只能为 `inferred` 或 `open`，`source` 仅记录推断来源与位置，不构成独立 oracle；不得把本份文档、RTL 端口形状或源码注释当作 `confirmed` 依据。

## 时钟、复位与接口清单

### 时钟与复位语义

- **时钟**：唯一时钟 `clock`，四个 `Queue2_*` 实例共用；状态在 `posedge clock` 更新，RAM 写端口也在 `posedge W0_clk`（同 `clock`）写入，读端口为组合读 `Memory[deq_ptr_value]`。无多时钟域、无 CDC、无时钟使能端口。
- **复位**：唯一复位 `reset`，异步高有效：`Queue2_TLBundleA_11.sv:84-98` 与 `Queue2_TLBundleD_12.sv:80-94` 使用 `always @(posedge clock or posedge reset)`，`if (reset)` 分支把 `enq_ptr_value`、`deq_ptr_value`、`maybe_full` 清为 `1'h0`。复位不需要同步释放（推断）；`reset` 上升即可异步清状态。
- **RAM 不复位**：`ram_2x133.sv:71-75,90` 与 `ram_2x76.sv:71-75,90` 的 `Memory[0:1]` 只受 `W0_en` 写使能控制，没有复位分支。复位期间 `do_enq=~full & io_enq_valid` 在 `full=0` 时仍可能写 `Memory[0]`；队列指针已清空，因此复位期间输出 `valid=0`，payload 不保证（保留旧值或被写入值），释放后新事务写入后再由有效握手观察。
- **常量参数**：生成 RTL 没有顶层参数端口；地址宽度 48、D `data` 64、A `param` 3、D `opcode` 4 / `param` 2 / `size` 2、其余控制位 1 位，均由生成常量固化（推断）。

### 顶层端口与方向位宽

| 通道/分组 | 端口 | 方向 | 位宽 | 说明 |
|---|---|---|---|---|
| 全局 | `clock` / `reset` | 入 | 1 / 1 | 单时钟；异步高有效复位 |
| 上游 A 请求 | `auto_in_a_ready` | 出 | 1 | 首级 A 队列 `~full`；无输入寄存器 |
| 上游 A 请求 | `auto_in_a_valid` | 入 | 1 | `valid && ready` 的上升沿记为接受 |
| 上游 A 请求 | `auto_in_a_bits_address` | 入 | 48 | 与 `auto_out_a_bits_address` 逐位对应 |
| 上游 A 请求 | `auto_in_a_bits_user_memPageType_NC` | 入 | 1 | 与输出逐位对应 |
| 上游 A 请求 | `auto_in_a_bits_user_memBackType_MM` | 入 | 1 | 与输出逐位对应 |
| 下游 A 请求 | `auto_out_a_ready` | 入 | 1 | 外部消费者背压输入 |
| 下游 A 请求 | `auto_out_a_valid` | 出 | 1 | 第二级 A 队列 `~empty`；`valid && ready` 的上升沿记为交付 |
| 下游 A 请求 | `auto_out_a_bits_param` | 出 | 3 | 内部常量 `3'h0` 导出 |
| 下游 A 请求 | `auto_out_a_bits_address` | 出 | 48 | 条目顺序读出 |
| 下游 A 请求 | `auto_out_a_bits_user_memPageType_NC` | 出 | 1 | 条目顺序读出 |
| 下游 A 请求 | `auto_out_a_bits_user_memBackType_MM` | 出 | 1 | 条目顺序读出 |
| 下游 A 请求 | `auto_out_a_bits_corrupt` | 出 | 1 | 内部常量 `1'h0` 导出；A 其余字段未导出 |
| 下游 D 响应 | `auto_out_d_ready` | 出 | 1 | 首级 D 队列 `~full`；推断所有可达状态下恒 1 |
| 下游 D 响应 | `auto_out_d_valid` | 入 | 1 | `valid && ready` 的上升沿记为接受 |
| 下游 D 响应 | `auto_out_d_bits_opcode` | 入 | 4 | 存入 RAM 但顶层不导出 |
| 下游 D 响应 | `auto_out_d_bits_param` | 入 | 2 | 存入 RAM 但顶层不导出 |
| 下游 D 响应 | `auto_out_d_bits_size` | 入 | 2 | 存入 RAM 但顶层不导出 |
| 下游 D 响应 | `auto_out_d_bits_source` | 入 | 1 | 导出到 `auto_in_d_bits_source` |
| 下游 D 响应 | `auto_out_d_bits_sink` | 入 | 1 | 存入 RAM 但顶层不导出 |
| 下游 D 响应 | `auto_out_d_bits_denied` | 入 | 1 | 导出到 `auto_in_d_bits_denied` |
| 下游 D 响应 | `auto_out_d_bits_data` | 入 | 64 | 导出到 `auto_in_d_bits_data` |
| 下游 D 响应 | `auto_out_d_bits_corrupt` | 入 | 1 | 导出到 `auto_in_d_bits_corrupt` |
| 上游 D 响应 | `auto_in_d_valid` | 出 | 1 | 第二级 D 队列 `~empty`；无 `auto_in_d_ready` |
| 上游 D 响应 | `auto_in_d_bits_source` | 出 | 1 | 条目顺序读出 |
| 上游 D 响应 | `auto_in_d_bits_denied` | 出 | 1 | 条目顺序读出 |
| 上游 D 响应 | `auto_in_d_bits_data` | 出 | 64 | 条目顺序读出 |
| 上游 D 响应 | `auto_in_d_bits_corrupt` | 出 | 1 | 条目顺序读出 |

### 常量覆盖与负载映射

- A 通道第一级队列入队端固定：`opcode=4'h4`（Get）、`param=3'h0`、`size=2'h3`、`source=1'h0`、`mask=8'hFF`、`data=64'h0`、`corrupt=1'h0`（`InstrUncacheBuffer.sv:61-70`）；`address`、`user_memPageType_NC`、`user_memBackType_MM` 来自顶层输入（`InstrUncacheBuffer.sv:65-67`）。与 `MemBlock.scala:281-287` 的 `data:=0`、`mask:=Fill(MmioBusBytes,1.U)`、`opcode:=4.U`、`size:=log2Ceil(MmioBusBytes).U`、`source:=0` 一致（`MmioBusBytes=8` 为推断，因而 `size=3`、`mask=8'hFF`）；`param`/`corrupt` 的 0 常量由生成顶层与默认 `BufferParams` 推断。
- A 通道各级 RAM 存 133 位完整 bundle（`Queue2_TLBundleA_11.sv:132-142`），读出后仅 `param`、`address`、两个 user 位、`corrupt` 被顶层导出（`InstrUncacheBuffer.sv:102,105-107,110`）；`opcode`、`size`、`source`、`mask`、`data` 在顶层标记 `/* unused */`（`InstrUncacheBuffer.sv:101,103,104,108,109`），属于观察缺口而非要求被删除。
- D 通道各级 RAM 存 76 位完整 bundle（`Queue2_TLBundleD_12.sv:128-136`），读出后仅 `source`、`denied`、`data`、`corrupt` 被顶层导出（`InstrUncacheBuffer.sv:154,156-158`）；`opcode`、`param`、`size`、`sink` 在顶层标记 `/* unused */`（`InstrUncacheBuffer.sv:151-153,155`），同样属于观察缺口。
- **无 `auto_in_d_ready`**：顶层把第二级 D 队列 `io_deq_ready` 硬连为 `1'h1`（`InstrUncacheBuffer.sv:149`），故 `auto_in_d_valid=1` 的每个时钟上升沿（或周期）即视为一次交付，**不存在** `valid/ready` 握手义务，不得虚构 `auto_in_d_ready`。D 输出端恒消费也使两级 D 队列各至多驻留 1 项，`auto_out_d_ready` 在所有可达状态恒为 1（见 R-D-READY/观察表 O-B-CAPACITY-D）。
- **上游/下游责任边界**：本层只做 A/D 通道两级 2 深度缓冲、常量覆盖、背压/有效传递和导出字段保序转发；上游 A/D 请求的协议合法性（opcode、通道相位、权限）、地址解码与 MMIO 路由、D 响应与 A 请求的 source/sink 匹配、错误/异常处理由上下游或父级 `MemBlock` 承接，不在本 DUT 证明范围。

## 观察精度与未证明义务

下表按 observation-precision 方法三向核对规格语义、源码读写者和实际导出端口；字段未导出时保留完整行为要求并登记观察缺口，不以端口现状把要求缩小为仅导出字段。

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| O-A-ADDR | A address | 48 | `auto_in_a_bits_address` / `auto_out_a_bits_address` | 下游地址解码与 MMIO 路由 | 可观察，纳入动态比较；合同 inferred | 独立 A/MMIO 合同确认映射后升级 confirmed | 设计 owner / 上游 | 比较结果仅 inferred 证据 |
| O-A-USER-NC | A memPageType_NC | 1 | 输入/输出同名端口 | 下游属性判断 | 可观察，纳入动态比较；合同 inferred | 同上 | 设计 owner / 下游 | 仅 inferred 证据 |
| O-A-USER-MM | A memBackType_MM | 1 | 输入/输出同名端口 | 下游属性判断 | 可观察，纳入动态比较；合同 inferred | 同上 | 设计 owner / 下游 | 仅 inferred 证据 |
| O-A-PARAM | A param | 3 | `auto_out_a_bits_param` | TileLink A 通道字段（当前生成常量 0） | 可观察常量，纳入检查；合同 inferred | 设计 owner 确认 Get/MMIO 常量合同 | 设计 owner | 仅 inferred 常量检查 |
| O-A-CORRUPT | A corrupt | 1 | `auto_out_a_bits_corrupt` | TileLink A 通道字段（当前生成常量 0） | 可观察常量，纳入检查；合同 inferred | 同上 | 设计 owner | 仅 inferred 常量检查 |
| O-A-OPCODE | A opcode | 4 | 无（`/* unused */`） | TL 下游需要 opcode；当前顶层不导出 | 无端口/未验证（观察缺口），仅按 RTL 推断为 `4'h4` | 取得消费者合同证明不需要，或在更上层/绑定路径提供观察后补核对 | 顶层端口生成 / 父级 | 不能声称 opcode 动态透传已验证 |
| O-A-SIZE | A size | 2 | 无（`/* unused */`） | 下游访问粒度判断；顶层不导出 | 无端口/未验证（观察缺口），推断 `2'h3` | 同上 | 顶层端口生成 / 父级 | 不能声称 size 动态透传已验证 |
| O-A-SOURCE | A source | 1 | 无（`/* unused */`） | TL 请求标识；顶层不导出 | 无端口/未验证（观察缺口），推断 `1'h0` | 同上 | 顶层端口生成 / 父级 | 不能声称 source 动态透传已验证 |
| O-A-MASK | A mask | 8 | 无（`/* unused */`） | 字节使能；顶层不导出 | 无端口/未验证（观察缺口），推断 `8'hFF` | 同上 | 顶层端口生成 / 父级 | 不能声称 mask 动态透传已验证 |
| O-A-DATA | A data | 64 | 无（`/* unused */`） | 写数据（Get 无数据）；顶层不导出 | 无端口/未验证（观察缺口），推断 `64'h0` | 同上 | 顶层端口生成 / 父级 | 不能声称 data 动态透传已验证 |
| O-D-SOURCE | D source | 1 | `auto_in_d_bits_source` | 上游响应匹配 | 可观察，纳入动态比较；合同 inferred | 独立 D 通道合同确认后升级 confirmed | 设计 owner / 上游 | 仅 inferred 证据 |
| O-D-DENIED | D denied | 1 | `auto_in_d_bits_denied` | 上游错误处理 | 可观察，纳入动态比较；合同 inferred | 同上 | 设计 owner / 上游 | 仅 inferred 证据 |
| O-D-DATA | D data | 64 | `auto_in_d_bits_data` | 上游读取数据 | 可观察，纳入动态比较；合同 inferred | 同上 | 设计 owner / 上游 | 仅 inferred 证据 |
| O-D-CORRUPT | D corrupt | 1 | `auto_in_d_bits_corrupt` | 上游数据完整性 | 可观察，纳入动态比较；合同 inferred | 同上 | 设计 owner / 上游 | 仅 inferred 证据 |
| O-D-OPCODE | D opcode | 4 | 无（`/* unused */`） | 上游需区分响应类型；顶层不导出 | 无端口/未验证（观察缺口） | 取得响应消费者合同证明不需要，或添加观察路径后补核对 | 顶层端口生成 / 上游 | 不能声称 opcode 动态透传已验证 |
| O-D-PARAM | D param | 2 | 无（`/* unused */`） | 上游协议字段；顶层不导出 | 无端口/未验证（观察缺口） | 同上 | 顶层端口生成 / 上游 | 不能声称 param 动态透传已验证 |
| O-D-SIZE | D size | 2 | 无（`/* unused */`） | 上游响应粒度；顶层不导出 | 无端口/未验证（观察缺口） | 同上 | 顶层端口生成 / 上游 | 不能声称 size 动态透传已验证 |
| O-D-SINK | D sink | 1 | 无（`/* unused */`） | 上游响应路由；顶层不导出 | 无端口/未验证（观察缺口） | 同上 | 顶层端口生成 / 上游 | 不能声称 sink 动态透传已验证 |
| O-B-VALID-READY | valid/ready 控制 | 1 | `auto_in_a_valid/ready`、`auto_out_a_valid/ready`、`auto_out_d_valid/ready`、`auto_in_d_valid` | 上下游流控与交付计数 | 可观察，纳入动态检查；inferred | 独立接口合同确认后升级 confirmed | 设计 owner | 控制行为仅 inferred 证据 |
| O-B-CAPACITY-A | A 两级容量/背压阈值 | 结构 4 项（2×2） | 间接：`auto_in_a_ready` 与握手接受计数 | 上游背压与吞吐 | 间接可观察（由 ready/接受计数推断）；inferred | 设计 owner 确认 BufferParams.default 容量合同 | 设计 owner | 容量 4 为推断，动态只能核对现象 |
| O-B-CAPACITY-D | D 有效在途/ready 行为 | 结构 4 项，但推断有效在途 ≤2（每级 ≤1） | `auto_out_d_ready` 恒 1 与 `auto_in_d_valid` 序列 | 下游输入吞吐/无背压 | 间接可观察（推断结构性满不可达）；inferred | 设计 owner 确认无背压意图或未来背压端口 | 设计 owner / 顶层生成 | 不得以“填满 4 项并拉低 ready”作为可达检查 |
| O-B-RESET-PAYLOAD | 复位期间/无效周期 payload | RAM 133/76 位未复位 | 无（valid=0 时顶层仍输出 RAM 旧值） | 消费者仅在有 valid 时采样 | 未证明（RAM 不复位，payload 无保证） | 独立合同定义复位期间 payload 或提供观察路径 | 设计 owner / 协议 | 不把复位后无效周期 payload 当作错误或正确性依据 |

源码位置对照：A 槽写入者 `Queue2_TLBundleA_11.sv:132-142`、读者 `146-155`、顶层入队常量 `InstrUncacheBuffer.sv:61-70`、顶层未导出 `101,103,104,108,109`；D 槽写入者 `Queue2_TLBundleD_12.sv:128-136`、读者 `140-147`、顶层未导出 `151-153,155`；控制状态 `Queue2_TLBundleA_11.sv:76-98,144-145` 与 `Queue2_TLBundleD_12.sv:72-94,138-139`；RAM 无复位 `ram_2x133.sv:71-75,90`、`ram_2x76.sv:71-75,90`。

## 责任边界与行为族

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| A 通道缓冲与转发 | 本层负责 `in.a` 到 `out.a` 的两级 2 深度 FIFO、顺序、字段映射、容量 4 背压、输出稳定与边界/回绕；来源为 `InstrUncacheBuffer.sv:56-111`、`Queue2_TLBundleA_11.sv`、`MemBlock.scala:278-288` 推断 | R-A-ORDER、R-A-FIELDS、R-A-BACKPRESSURE、R-A-STABLE、R-A-EDGE | 独立 A 通道合同缺失；A 未导出字段透传不可观察 |
| D 通道缓冲与转发 | 本层负责 `out.d` 到 `in.d` 的两级 2 深度 FIFO、顺序、导出字段透传、无 ready 恒消费和边界/回绕；推断 D 通道无上游背压（ready 恒 1）；来源为 `InstrUncacheBuffer.sv:112-159`、`Queue2_TLBundleD_12.sv` 推断 | R-D-ORDER、R-D-FIELDS、R-D-READY、R-D-EDGE | 独立 D 通道合同缺失；D 未导出字段无端口；无背压意图待确认 |
| 复位与在途事务 | 本层异步复位清空 A/D 四个队列的指针与 `maybe_full`，释放输出 valid、恢复 ready；RAM 不复位；来源为 `Queue2_TLBundleA_11.sv:84-98`、`Queue2_TLBundleD_12.sv:80-94` 推断 | R-RESET-STATE、R-RESET-CANCEL | 取消语义、复位生效沿约定与 payload 保证未确认（open） |
| 通道独立性 | A 与 D 通道各用独立队列，仅共享 clock/reset；无跨通道匹配或仲裁；来源为顶层连线推断 | R-CHANNEL-INDEP | 跨通道协议配对与响应匹配由上下游/父级负责 |
| 完成性与公平性 | 下游最终恢复 ready 后已接受 A 事务应最终完成；D 输出恒消费；来源为协议常识与 RTL 推断 | R-LIVENESS | 延迟上界与公平性假设未确认（open） |

未分类来源留项：当前所有可定位的输入来源均已归入上述行为族或显式承接项——生成顶层与两个队列模板、两个 RAM（`ram_2x133.sv`/`ram_2x76.sv` 的 RAM 不复位与无效周期 payload 观察缺口见 O-B-RESET-PAYLOAD，并入 G-RESET 未证明范围）、`MemBlock.scala:272-290` 切分来源，以及 `design__instr_uncache_buffer.md`/`verification__instr_uncache_buffer.md` 两份 TODO 草稿（无独立行为条款，不产生额外行为族）。不属于本 DUT 责任的上下游协议合法性、地址解码/MMIO 路由与 A/D 响应匹配列在“不适用与出域项”，不以“其他”兜底。

## 主要风险

1. 缺少独立设计合同：字段覆盖、容量、延迟、复位取消语义均只能从 RTL/Scala 推断，不能作为独立正确性证明。
2. 观测精度受限：A 的 `opcode/size/source/mask/data` 与 D 的 `opcode/param/size/sink` 在顶层未导出，直接逐位检查存在盲区；不得用 RAM 内部结构推断冒充动态比较。
3. 队列边界：空/满判定、1 位指针回绕（每级 2 项后指针在 0/1 间回绕）、同拍 enq/deq 竞争、两级串联容量与背压传播；A 容量推断 4 项。
4. D 通道背压不可达：第二级 `io_deq_ready=1` 恒消费，两级 D 队列各至多驻留 1 项，`auto_out_d_ready` 推断恒 1；若按“填满 4 项触发背压”构造用例会得到与推断不符的错误假设。
5. 复位为异步有效且 RAM 不复位，复位期间/无效周期 payload 可能保留旧值或被写入，需区分 valid 与 payload。
6. A/D 通道共享 clock/reset 之外应相互独立，需验证一侧满/背压不干扰另一侧。
7. 上下游协议合法性（opcode、权限、响应匹配、地址解码）不在本 DUT 责任内，合法输入域尚未由独立 producer/consumer 合同确认。

## 覆盖目标与退出约定

- 本次任务范围：full configured scope，`ut_line_coverage=true`，按 `toffee-ut:ut` 工作流完成 InstrUncacheBuffer 的 Toffee UT 功能正确性与覆盖验证。
- 覆盖目标：功能场景覆盖全部 `active` 场景并真实比较；原生行覆盖按工作流逐零点审阅，不默认要求所有指标 100%，未覆盖或不可观察项须在验证规格逐项说明依据。
- 交付约定：user_instruction 要求功能正确性与覆盖验证，未提供独立合同。当前交付须如实区分已执行动态比较的 inferred 行为、未证明的 open 项（取消语义、延迟上界）和观测缺口；缺少独立依据时不得宣称整个 DUT 硬件功能已通过。若后续提供独立接口/协议合同或设计 owner 确认，可升级相应要求为 `confirmed` 并补齐定向检查；在此之前保持 `inferred`/`open` 与 `next_action`。

```yaml
kind: design
dut: InstrUncacheBuffer
behavior_groups:
  - id: G-A-BUFFER
    behavior: "A 通道（auto_in_a 到 auto_out_a）按序缓冲已接受请求，执行字段映射与常量覆盖，容量 4 背压、输出稳定及空/满/同拍/指针回绕边界正确"
    source: "InstrUncacheBuffer/InstrUncacheBuffer.sv#L56-L111"
    responsibility: "本层 InstrUncacheBuffer 的 A 通道两级 Queue2 缓冲；上游请求合法性与下游消费由外部负责"
    requirements: [R-A-ORDER, R-A-FIELDS, R-A-BACKPRESSURE, R-A-STABLE, R-A-EDGE]
  - id: G-D-BUFFER
    behavior: "D 通道（auto_out_d 到 auto_in_d）按序缓冲已接受响应，导出字段透传，输出端无 ready 恒消费且 ready 恒 1，边界/回绕正确"
    source: "InstrUncacheBuffer/InstrUncacheBuffer.sv#L112-L159"
    responsibility: "本层 InstrUncacheBuffer 的 D 通道两级 Queue2 缓冲；响应合法性与请求匹配由外部负责"
    requirements: [R-D-ORDER, R-D-FIELDS, R-D-READY, R-D-EDGE]
  - id: G-RESET
    behavior: "异步复位清空 A/D 队列状态并释放输出 valid、恢复输入 ready，释放后新事务正常转发"
    source: "InstrUncacheBuffer/Queue2_TLBundleA_11.sv#L84-L98"
    responsibility: "本层队列复位状态；在途事务取消语义待独立合同确认"
    requirements: [R-RESET-STATE, R-RESET-CANCEL]
  - id: G-CHANNEL-INDEP
    behavior: "A 与 D 通道的缓冲、背压和输出互不干扰（共享 clock/reset 除外）"
    source: "InstrUncacheBuffer/InstrUncacheBuffer.sv#L34-L159"
    responsibility: "本层两通道独立队列；跨通道协议配对由上下游/父级承接"
    requirements: [R-CHANNEL-INDEP]
  - id: G-LIVENESS
    behavior: "在下游最终恢复 ready 的公平条件下，已接受 A 事务最终完成；D 通道输出恒消费不永久阻塞"
    source: "InstrUncacheBuffer/Queue2_TLBundleA_11.sv#L79-L96"
    responsibility: "本层缓冲的完成性；公平性与延迟上界假设待确认"
    requirements: [R-LIVENESS]
requirements:
  - id: R-A-ORDER
    statement: "在复位已释放且无复位的条件下，上游以 auto_in_a_valid && auto_in_a_ready 提交的每个合法 A 请求，应按接受顺序且恰好一次在 auto_out_a_valid && auto_out_a_ready 交付；禁止丢失、重复、乱序、空队列时 auto_out_a_valid=1 或交付多余响应"
    precondition: "reset 已释放；上游仅在 valid=1 时提供 address/user；下游可任意背压但最终可接收"
    observation: "auto_in_a 与 auto_out_a 握手沿采样的 address、user_memPageType_NC、user_memBackType_MM 及接受/交付序号"
    timing: "两级 2 深度队列串联；首个请求最快在输入接受后 2 个时钟上升沿完成输出握手；背压可增加延迟且无固定上界"
    source: "InstrUncacheBuffer/InstrUncacheBuffer.sv#L56-L111"
    basis: inferred
    next_action: "向设计 owner 获取独立的 A 通道缓冲/排序与 MMIO 接口合同并核对后再升级为 confirmed"
  - id: R-A-FIELDS
    statement: "在无复位且 A 请求被接受并最终交付的条件下，输出 address、user_memPageType_NC、user_memBackType_MM 与对应输入逐位相同，输出 param 恒为 3'b000、corrupt 恒为 0；内部条目同时应保存 opcode=4'h4(Get)、size=2'h3、source=1'h0、mask=8'hFF、data=64'h0；禁止字段错位、串扰或覆盖已存字段。未导出字段当前无顶层观察端口，保留为观察缺口"
    precondition: "无复位；合法 A 请求被接受并最终交付"
    observation: "auto_out_a 握手沿的 param、address、user_memPageType_NC、user_memBackType_MM、corrupt；内部 opcode/size/source/mask/data 无顶层端口"
    timing: "每次 A 交付握手时成立；内部字段在条目存储至交付期间保持不变（端口不可观察）"
    source: "InstrUncacheBuffer/MemBlock.scala#L281-L287, InstrUncacheBuffer/InstrUncacheBuffer.sv#L61-L70,L102-L110"
    basis: inferred
    next_action: "向设计 owner 确认 MMIO 请求字段映射与常量覆盖合同；未导出的 opcode/size/source/mask/data 需消费者合同或观察路径后关闭"
  - id: R-A-BACKPRESSURE
    statement: "在无复位且下游 auto_out_a_ready 持续为 0 使两级 A 队列填满的条件下，已接受 4 项未交付（首级满）时 auto_in_a_ready 为 0，容量未满（含复位后为空）时为 1；禁止背压期间覆盖、丢失或乱序已接受条目，禁止在 auto_in_a_ready=0 时把 auto_in_a_valid 请求视为接受"
    precondition: "无复位；合法 A 请求流；下游可任意拉低 auto_out_a_ready"
    observation: "auto_in_a_ready、auto_in_a_valid 握手计数、auto_out_a_ready 与输出序列及累计接受-交付计数"
    timing: "auto_in_a_ready 随首级 full 状态组合更新；容量推断 4 项（两级 Queue2 各 2 项）；下游恢复后按级排空，推断首级 ready 在释放后 2 拍恢复"
    source: "InstrUncacheBuffer/InstrUncacheBuffer.sv#L56-L111, InstrUncacheBuffer/Queue2_TLBundleA_11.sv#L79-L98,L144-L145"
    basis: inferred
    next_action: "向设计 owner 确认缓冲容量与背压合同；当前容量 4 为 RTL 结构推断"
  - id: R-A-STABLE
    statement: "在无复位且 auto_out_a_valid 为 1、auto_out_a_ready 为 0 的每个周期，auto_out_a_valid 应保持为 1，且 param、address、user_memPageType_NC、user_memBackType_MM、corrupt 保持与首次置起时相同，直至交付握手；禁止输出撤销、payload 改变或跳项"
    precondition: "无复位；存在待交付 A 请求且下游暂不 ready"
    observation: "每个时钟上升沿的 auto_out_a_valid 与输出 payload 快照"
    timing: "自输出 valid 首次置起至交付握手沿的连续周期"
    source: "InstrUncacheBuffer/Queue2_TLBundleA_11.sv#L79-L96,L144-L155"
    basis: inferred
    next_action: "向设计 owner 确认 TileLink Decoupled 输出保持合同"
  - id: R-A-EDGE
    statement: "在无复位、覆盖空队列、满队列、同拍入队与出队（任意级）以及 1 位指针回绕（连续超过 2 项/级、累计 >4 项）的条件下，两级 A 队列应保持精确 FIFO 语义：未读条目不被新写入覆盖或丢失，接受与交付计数一致，auto_in_a_ready 仅在首级满时为 0；禁止空队列产生 valid、满队列接受写入或重复输出未交付条目"
    precondition: "无复位；合法 A 请求流与任意下游 ready 组合，含持续背压后恢复、持续流和间歇流"
    observation: "连续 A 握手序列、auto_in_a_ready 快照及输出顺序；推断由握手接受/交付计数核对"
    timing: "状态仅在 posedge clock 更新；非满且非空时同拍 do_enq 与 do_deq 均可发生且净计数不变"
    source: "InstrUncacheBuffer/Queue2_TLBundleA_11.sv#L79-L98,L144-L145"
    basis: inferred
    next_action: "向设计 owner 确认边界/同拍与指针回绕合同；动态以连续序列和计数对账验证"
  - id: R-D-ORDER
    statement: "在复位已释放且无复位的条件下，经 auto_out_d_valid && auto_out_d_ready 接受的每个 D 响应，应按接受顺序在 auto_in_d_valid=1 的周期逐一交付且恰好一次；禁止丢失、重复、乱序或无待交付响应时 auto_in_d_valid=1"
    precondition: "无复位；下游按有效握手提交 D 响应；上游输出端无 ready 恒消费"
    observation: "auto_in_d_valid=1 的每个时钟上升沿（隐式交付）采样的 source、denied、data、corrupt 与接受序号"
    timing: "两级串联；首个响应最快在输入接受后 2 个时钟上升沿以 auto_in_d_valid=1 可见；输出端 deq_ready 恒为 1，连续输入可逐拍连续交付"
    source: "InstrUncacheBuffer/InstrUncacheBuffer.sv#L112-L159, InstrUncacheBuffer/Queue2_TLBundleD_12.sv#L78-L94,L138-L147"
    basis: inferred
    next_action: "向设计 owner 获取独立的 D 通道缓冲/排序接口合同并核对后再升级为 confirmed"
  - id: R-D-FIELDS
    statement: "在无复位且 D 响应被接受并交付的条件下，导出字段 source、denied、data、corrupt 与对应输入逐位相同，无待交付响应时 auto_in_d_valid=0；内部条目同时应保存 opcode[3:0]、param[1:0]、size[1:0]、sink；禁止字段错位、串扰或覆盖已存字段。未导出字段当前无顶层观察端口，保留为观察缺口"
    precondition: "无复位；D 响应被接受并最终交付"
    observation: "auto_in_d_valid 有效沿的 source、denied、data、corrupt；内部 opcode/param/size/sink 无顶层端口"
    timing: "每次 D 交付有效周期成立；内部字段在条目存储至交付期间保持不变（端口不可观察）"
    source: "InstrUncacheBuffer/InstrUncacheBuffer.sv#L136-L159, InstrUncacheBuffer/Queue2_TLBundleD_12.sv#L140-L147"
    basis: inferred
    next_action: "向设计 owner 确认 D 响应字段透传合同；未导出的 opcode/param/size/sink 需消费者合同或观察路径后关闭"
  - id: R-D-READY
    statement: "在无复位、第二级 D 队列 io_deq_ready 恒为 1 的当前生成顶层下，两级 D 队列各至多驻留 1 项（总在途 ≤2）、输入吞吐 1 项/拍，auto_out_d_ready 在所有可达状态恒为 1；禁止对 D 上游施加背压或把结构 4 项满状态当作可达行为"
    precondition: "无复位；任意合法 auto_out_d_valid 流；D 输出端无 ready 恒消费"
    observation: "每拍 auto_out_d_ready 取值、auto_out_d 握手/接受计数与 auto_in_d_valid 序列"
    timing: "每拍组合成立；reset 期间与释放后 auto_out_d_ready 均为 1；结构满状态在单时钟可达域内不可达"
    source: "InstrUncacheBuffer/InstrUncacheBuffer.sv#L112-L159, InstrUncacheBuffer/Queue2_TLBundleD_12.sv#L78-L94,L138-L139"
    basis: inferred
    next_action: "向设计 owner 确认期望 D 通道恒无背压还是未来需要可背压；若需背压须改变顶层 deq_ready 连线"
  - id: R-D-EDGE
    statement: "在无复位、持续或突发 D 响应、空队列及指针回绕（连续超过 2 项/级）的条件下，两级 D 队列应保持精确 FIFO 语义，不丢失、重复或乱序，auto_in_d_valid 仅在非空时为 1；禁止同拍入队/出队覆盖未读条目或产生多余有效周期"
    precondition: "无复位；合法 D 响应流，含单拍/背靠背/间歇输入与复位后新事务"
    observation: "auto_out_d_ready/valid 接受序列、auto_in_d_valid 有效周期与导出字段顺序"
    timing: "状态仅在 posedge clock 更新；输出端每拍若有条目则 deq 一次"
    source: "InstrUncacheBuffer/Queue2_TLBundleD_12.sv#L72-L94,L138-L147"
    basis: inferred
    next_action: "向设计 owner 确认 D 边界/同拍/指针回绕合同；动态以连续序列与计数对账验证"
  - id: R-RESET-STATE
    statement: "在任意队列占用状态下拉高 reset（产生 posedge reset 异步事件）并释放的条件下，A/D 四个队列的指针与 maybe_full 清空为 0，输出为空：auto_out_a_valid=0、auto_in_d_valid=0、auto_in_a_ready=1、auto_out_d_ready=1；释放后新提交的 A/D 事务按序正常转发；禁止复位后继续输出旧在途条目的 valid 或保留满/空错误状态"
    precondition: "任意队列占用状态下拉高 reset 若干拍（含队列非空/满）再释放"
    observation: "reset 期间与释放后各拍的 valid/ready 及随后新 A/D 事务输出；复位期间 payload 不保证"
    timing: "reset 为异步高有效（posedge reset 立即清状态）；释放后下一上升沿按新状态工作"
    source: "InstrUncacheBuffer/Queue2_TLBundleA_11.sv#L84-L98, InstrUncacheBuffer/Queue2_TLBundleD_12.sv#L80-L94"
    basis: inferred
    next_action: "向设计 owner 确认复位有效沿、复位期间 payload 保证与释放后行为"
  - id: R-RESET-CANCEL
    statement: "复位对已在途的 A 请求与 D 响应的取消/保留语义尚未由独立合同确定"
    precondition: "队列中存在已接受但未交付的事务时发生复位"
    observation: "复位前后已接受事务是否被交付，以及复位后新事务身份"
    timing: "复位生效沿与取消边界待确认"
    source: "pending-owner-confirmation"
    basis: open
    next_action: "向设计 owner 确认在途事务在复位时是取消还是保留，以及生效沿；确认前不将该行为判为 PASS"
  - id: R-CHANNEL-INDEP
    statement: "在无复位且 A 与 D 通道同时存在流量或其中一侧背压的条件下，A 通道的接受、背压、输出顺序和 valid 行为与 D 通道的 ready/valid/顺序互不影响（共享 clock/reset 除外）；禁止一侧满/背压改变另一侧可观察控制或序列"
    precondition: "无复位；A 与 D 通道同时存在流量或其中一侧背压"
    observation: "两通道各自握手与输出序列，及另一侧控制信号快照"
    timing: "同一时钟域内逐拍独立"
    source: "InstrUncacheBuffer/InstrUncacheBuffer.sv#L34-L159"
    basis: inferred
    next_action: "向设计 owner 确认 A/D 通道独立性要求"
  - id: R-LIVENESS
    statement: "在无复位且下游在有限或公平延迟后恢复 auto_out_a_ready 的条件下，所有已接受 A 事务最终完成交付；D 通道输出恒消费使已接受响应最终交付；禁止永久阻塞或死锁"
    precondition: "无复位；下游在有限或公平延迟后恢复 ready"
    observation: "有限观察窗口内已接受与已交付数量对账及在途项清单"
    timing: "延迟上界与公平性假设未由合同规定"
    source: "InstrUncacheBuffer/Queue2_TLBundleA_11.sv#L79-L96, InstrUncacheBuffer/InstrUncacheBuffer.sv#L149"
    basis: open
    next_action: "向设计 owner 确认完成性与公平性/延迟上界假设；当前仅能按有限观察窗口检查"
checkpoints:
  - id: C-A-ORDER
    requirement: R-A-ORDER
    stimulus: "合法复位后按握手提交多条 address/user 可区分的 A 请求，穿插 auto_out_a_ready 背压与连续流"
    observation: "在 auto_out_a_valid && auto_out_a_ready 握手沿采样 payload、接受序号及空队列时 auto_out_a_valid"
    comparison: "与独立输入 FIFO 按身份和顺序逐项比较，检查每项恰好一次、无多余响应，并结清在途项；记录推断的最小 2 拍延迟"
  - id: C-A-FIELDS
    requirement: R-A-FIELDS
    stimulus: "提交 address 与 user_memPageType_NC/user_memBackType_MM 覆盖 0/1 组合的 A 请求"
    observation: "每个 A 交付握手沿的 param、address、user 两位与 corrupt"
    comparison: "与独立预期字段映射比较：address/user 逐位相等，param==0，corrupt==0；内部未导出 opcode/size/source/mask/data 仅登记观测缺口，不宣称动态已验证"
  - id: C-A-BACKPRESSURE
    requirement: R-A-BACKPRESSURE
    stimulus: "保持 auto_out_a_ready=0 连续提交直到 auto_in_a_ready 拉低并记录可接受数量，随后恢复下游"
    observation: "auto_in_a_ready、auto_in_a_valid 握手计数、auto_out_a_ready 与输出序列"
    comparison: "核对背压前接受数量为推断容量 4、背压期间未接受项不丢失、恢复后全部按序交付；容量按推断值记录并标注同源风险"
  - id: C-A-STABLE
    requirement: R-A-STABLE
    stimulus: "auto_out_a_valid 置起后保持 auto_out_a_ready=0 若干拍再释放"
    observation: "等待期间每拍的 auto_out_a_valid 与导出 payload"
    comparison: "断言 valid 保持为 1 且导出 payload 稳定，直至交付握手"
  - id: C-A-EDGE
    requirement: R-A-EDGE
    stimulus: "连续提交超过 4 项 A 请求并组合空/满边界、同拍 enq/deq、背压后恢复与指针回绕（每级 >2 项）"
    observation: "每拍 auto_in_a_ready、握手接受/交付序列与输出 payload 快照"
    comparison: "逐身份核对无覆盖、丢失、重复或乱序，接受与交付计数一致，auto_in_a_ready 仅在首级满时为 0"
  - id: C-D-ORDER
    requirement: R-D-ORDER
    stimulus: "合法复位后向下游提交多条 source/denied/data/corrupt 可区分的 D 响应，含单拍、背靠背与间歇输入"
    observation: "auto_in_d_valid 为 1 的每个上升沿采样 source、denied、data、corrupt 与接受序号；无 auto_in_d_ready 时每个 valid 周期记为一次交付"
    comparison: "与独立输入 FIFO 按身份和顺序逐项比较，检查每项恰好一次、无多余有效周期，并结清在途项"
  - id: C-D-FIELDS
    requirement: R-D-FIELDS
    stimulus: "提交 source/denied/data/corrupt 覆盖不同取值的 D 响应"
    observation: "auto_in_d_valid 有效沿的 source、denied、data、corrupt"
    comparison: "与对应接受响应的导出字段逐位比较，并检查空队列时 auto_in_d_valid=0；未导出 opcode/param/size/sink 仅登记观测缺口"
  - id: C-D-READY
    requirement: R-D-READY
    stimulus: "在复位后及持续/突发 auto_out_d_valid 流下观察 auto_out_d_ready，覆盖任意背靠背输入"
    observation: "每拍 auto_out_d_ready 与 auto_out_d 握手/auto_in_d_valid 序列"
    comparison: "核对 auto_out_d_ready 在所有可达周期恒为 1，D 输入吞吐 1 项/拍且无上游背压；不以结构 4 项满状态作为可达检查"
  - id: C-D-EDGE
    requirement: R-D-EDGE
    stimulus: "持续及突发提交超过 2 项/级的 D 响应，覆盖空队列、背靠背与指针回绕后的新事务"
    observation: "auto_out_d 接受序列、auto_in_d_valid 有效周期与导出字段顺序"
    comparison: "逐身份核对无丢失、重复或乱序，auto_in_d_valid 仅在非空时为 1，计数对账一致"
  - id: C-RESET-STATE
    requirement: R-RESET-STATE
    stimulus: "在 A/D 队列有在途条目时异步拉高 reset 若干拍后释放，再提交新的 A/D 事务"
    observation: "reset 期间与释放后的 auto_out_a_valid、auto_in_d_valid、auto_in_a_ready、auto_out_d_ready 及新事务输出"
    comparison: "核对 reset 期间 valid=0、ready=1，释放后新事务按序正常；旧在途项去向按 R-RESET-CANCEL 单独记录"
  - id: C-RESET-CANCEL
    requirement: R-RESET-CANCEL
    stimulus: "在有在途条目时施加复位，并在复位前后观察输出"
    observation: "复位前已接受项是否在复位后交付，以及复位后新事务身份"
    comparison: "取消/保留语义待设计 owner 确认，当前不判定为 PASS，仅保留观察与证据"
  - id: C-CHANNEL-INDEP
    requirement: R-CHANNEL-INDEP
    stimulus: "同时在 A 与 D 通道注入可区分流量，并分别对一侧施加背压"
    observation: "两通道各自的握手与输出序列及另一侧控制信号"
    comparison: "两通道分别与独立 FIFO 比较，核对一侧满/背压不改变另一侧的顺序、有效与 ready 行为"
  - id: C-LIVENESS
    requirement: R-LIVENESS
    stimulus: "提交有限批量 A/D 事务并在下游恢复 ready 后继续运行有限窗口"
    observation: "已接受与已交付计数及在途项"
    comparison: "有限窗口内核对全部已接受事务结清；公平性与延迟上界未确认，保持 open 记录"
```

## 未证明范围与不适用项

### 未证明范围与残余

- 所有要求当前均为 `inferred`/`open`，缺少启动时提供的独立合同；本规格不构成 `confirmed` 依据。
- 未导出字段的逐位透传（A 的 opcode/size/source/mask/data，D 的 opcode/param/size/sink）在顶层不可观察，保持观测缺口，不以源码推断冒充动态比较。
- 复位期间与无效周期的 payload 未由 RAM 复位，保持未证明；复位生效沿与在途取消语义保持 `open`。
- D 通道恒无背压（`auto_out_d_ready` 恒 1）与结构 4 项满状态不可达均为 RTL 结构推断，需设计 owner 确认是否为预期合同；当前不能以“D 满背压”作为可达检查。
- 后续阶段应在验证规格中把上述要求映射到 active 场景与检查点，并在真实运行后区分已执行 inferred 行为、open 残余与观测缺口。

### 不适用与出域项

- 多时钟域/CDC：单 `clock` 输入，不适用。
- 参数化配置：顶层无参数端口，常量已固化，不适用参数组合覆盖。
- A 输入缺失字段（opcode/param/size/source/mask/data/corrupt）：顶层没有对应输入端口，生成时以常量覆盖（`InstrUncacheBuffer.sv:61-70`），不虚构输入驱动义务；这些字段的输出可观察性见观察表 O-A-*。
- `auto_in_d_ready`：顶层无该端口且第二级 `deq_ready=1`，不虚构输出握手义务；以 `auto_in_d_valid` 有效周期作为交付。
- 地址解码、MMIO 路由、opcode/权限合法性、A/D 响应匹配与错误注入：由上下游或父级承接，不在本 DUT 责任内。
- D 满背压：结构容量 4 但输出恒消费下不可达，按 R-D-READY 检查恒 ready，不作为可达背压场景。
