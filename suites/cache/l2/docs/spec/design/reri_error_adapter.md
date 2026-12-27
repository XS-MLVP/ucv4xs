# reri_error_adapter 设计规格

## public-9b0eeb0a5 · DefaultConfig

`TLRERIErrorAdapter` · [来源和运行证据](../../../manifest/reri_error_adapter.json)

本项独立绑定当前的 TLRERIErrorAdapter。BEU 与 RERI 的接口、寄存器和错误源定义不同，不继承 BEU 验收结论。检查 TL 请求的首个响应和停顿保持，按输入历史预测槽位、控制字段、状态寄存器与中断。对尚未确认的地址拒绝、同拍竞争及未导出的路径保留合同缺口。

## 原工程合同与历史边界（task-000057）

旧基线的路径、端口与结论仅适用于记录版本。当前行为及变化以上文为准。

## 目标、版本与来源边界

本规格覆盖固定快照中的 `l2/reri_error_adapter`，独立验证顶层 `TLRERIErrorAdapter`。`baseline.json` 记录基线提交为 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`（公开标识 `public-9b0eeb0a5`）、配置 `DefaultConfig`、模块身份 `M-d334deac2642`。`ut_project/results/input_inventory.json` 记录本次实际 RTL 路径与 44 个逐文件 SHA-256；`reri_error_adapter_RTL/SHA256SUMS` 与该盘点一致。

本次 RTL 闭包不含 Verilog 参数声明。`DefaultConfig` 的配置选择已固化在生成网表中，顶层端口宽度固定为：TL 请求地址 30 bit、掩码 8 bit、数据 64 bit、源 ID 5 bit；4 路错误输入均携带 48 bit 物理地址和 2 bit severity；顶层提供 64 bit 寄存器读数据、1 bit NMI 与 1 bit 外部中断输出。工程入口沿用 `ut_project/workspace.json`、`ut_project/toffee.toml` 和 `ucagent-ut.yaml` 中登记的构建配方，不另建平行配置。

工作空间未提供独立的需求文档、接口协议文档、寄存器手册或上游生产者/下游消费者合同；`UTProject(action="inspect")` 的 `document_mode` 为 `derive` 且 `documents` 为空。`operator_inputs/reri-9b0/` 提供同一冻结提交的生成前设计源码，`operator_inputs/reri-upstream-contract-20261227/` 提供 PR #6821 与锁定 Rocket Chip 依赖说明；这些资料只用于核对实现待办、配置限制和观察边界，不是独立需求合同，不能把候选行为升级为 `confirmed` 或作为 expected oracle。因此，本规格中的功能语义仍为 `inferred` 或 `open`。RTL 能证明物理驱动关系、位宽和状态更新表达式，但不能单独证明这些行为就是架构正确要求，也不能作为独立正确性 oracle。本阶段没有构建或运行 DUT，以下检查点均为后续验证设计入口，不代表任何场景已通过。

| 项目 | 固定值或入口 |
|---|---|
| DUT | `l2/reri_error_adapter` |
| 顶层模块 | `TLRERIErrorAdapter` |
| 基线 | `public-9b0eeb0a5`, commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab` |
| 配置 | `DefaultConfig` |
| RTL 输入 | `inputs/rtl/`，44 个文件，清单 `reri_error_adapter_RTL/SHA256SUMS` |
| 工程入口 | `ut_project/workspace.json`, `ut_project/toffee.toml`, `ut_project/tests/` |
| 输入盘点 | `ut_project/results/input_inventory.json` |
| 原生构建配方 | `TLRERIErrorAdapter.sv` 为 source，其余 43 个文件为显式 filelist，无宏与 include 参数 |
| 独立需求资料 | 当前缺失；功能要求保持 `inferred/open` |
| 本阶段运行状态 | 仅静态核对；未执行 DUT，不形成 PASS 结论 |

## 顶层端口、时钟与复位

### 端口清单

“有效条件”列区分协议推导与当前 RTL 物理行为；无 ready 的端口不得补造握手义务。

| 端口 | 方向 | 位宽 | 实际生产者/消费者 | 有效或使用条件 | 当前依据状态 |
|---|---|---|---|---|---|
| `clock` | input | 1 | SoC 时钟源 / 全部状态寄存器 | 上升沿触发时间戳、控制、状态、地址、时间戳与通知状态更新 | RTL 事实；时钟频率和域关系 `open` |
| `reset` | input | 1 | 平台复位源 / 顶层与全部子模块 | RTL 在 `posedge reset` 异步置位初始态；DUT 不提供同步释放 | RTL 事实；平台复位合同 `open` |
| `auto_in_a_ready` | output | 1 | DUT / 外部 TL 请求生产者 | 当前恒等于 `auto_in_d_ready`；未由 `reset` 门控 | `inferred`；TL 合同 `open` |
| `auto_in_a_valid` | input | 1 | 外部 TL 请求生产者 / DUT | 与 `auto_in_d_ready` 同时为 1 时形成请求接受；同时直接驱动 `auto_in_d_valid` | `inferred`；上游保持规则 `open` |
| `auto_in_a_bits_opcode` | input | 4 | 外部 TL 请求生产者 / DUT | 当前仅精确等于 `4'h4` 被视为读，其余值走写路径 | `inferred`；合法 opcode 集 `open` |
| `auto_in_a_bits_size` | input | 2 | 外部 TL 请求生产者 / DUT | 当前原样镜像至 `auto_in_d_bits_size`，不参与窗口或寄存器译码 | `inferred`；合法 size 域 `open` |
| `auto_in_a_bits_source` | input | 5 | 外部 TL 请求生产者 / DUT | 当前原样镜像至 `auto_in_d_bits_source` | `inferred`；源 ID 合法域与复用规则 `open` |
| `auto_in_a_bits_address` | input | 30 | 外部 TL 请求生产者 / DUT | 当前仅用 `[11:10]` 与 `[9:3]` 选择窗口与字的索引；`[29:12]` 和 `[2:0]` 未进入该译码 | RTL 事实；别名、对齐和窗口基址 `open` |
| `auto_in_a_bits_mask` | input | 8 | 外部 TL 请求生产者 / DUT | 写时逐字节决定是否更新；读地址选择表达式也把“mask 任一位置位”并入目标选择条件 | RTL 事实；读/写 mask 合同 `open` |
| `auto_in_a_bits_data` | input | 64 | 外部 TL 请求生产者 / DUT | 写时按 mask 与当前读值按字节合并；读时未用于响应 | `inferred`；非法 opcode 与写许可 `open` |
| `auto_in_d_ready` | input | 1 | 外部 TL 响应消费者 / DUT | 当前直接成为 `auto_in_a_ready`；同时参与请求被接受条件 | `inferred`；组合环和背压合同 `open` |
| `auto_in_d_valid` | output | 1 | DUT / 外部 TL 响应消费者 | 当前恒等于 `auto_in_a_valid`，没有寄存器延迟，也未被 `reset` 或非法地址门控 | `inferred`；同拍完成与取消语义 `open` |
| `auto_in_d_bits_opcode` | output | 4 | DUT / 外部 TL 响应消费者 | 当前为 `{3'b000, auto_in_a_bits_opcode == 4'h4}`，即读返回 `4'h1`、其余返回 `4'h0` | `inferred`；错误/非法请求响应 `open` |
| `auto_in_d_bits_size` | output | 2 | DUT / 外部 TL 响应消费者 | 当前直接镜像 `auto_in_a_bits_size` | `inferred`；是否需要截断或错误处理 `open` |
| `auto_in_d_bits_source` | output | 5 | DUT / 外部 TL 响应消费者 | 当前直接镜像 `auto_in_a_bits_source` | `inferred`；源 ID 配对规则 `open` |
| `auto_in_d_bits_data` | output | 64 | DUT / 外部 TL 响应消费者 | 对候选地址窗口返回所选 CSR 读值，否则返回 64 位零；无 D error 字段 | `inferred`；非法地址必须返回零还是报错 `open` |
| `io_errors_source_0_valid` | input | 1 | 外部错误事件生产者 / DUT | 与 `severity != 0`、`errorSource` 和记录使能共同形成记录事件；无 ready | `inferred`；有效脉冲与在场规则 `open` |
| `io_errors_source_0_bits_errorPaddr` | input | 48 | 外部错误事件生产者 / DUT | 事件时零扩展为 64 bit 写入所选槽 AddressInfo | `inferred`；地址单位、对齐和高位规则 `open` |
| `io_errors_source_0_bits_severity` | input | 2 | 外部错误事件生产者 / DUT | 候选编码 `0=不记录`、`1=CE`、`2=UED`、`3=UEC` | `inferred`；编码语义 `open` |
| `io_errors_source_0_bits_errorSource` | input | 1 | 外部错误事件生产者 / DUT | 当前选择槽 0（值 1）或槽 1（值 0） | `inferred`；拓扑语义 `open` |
| `io_errors_source_1_valid` | input | 1 | 外部错误事件生产者 / DUT | 与 `severity != 0` 和 `errorSource` 共同形成记录事件；无 ready | `inferred`；有效规则 `open` |
| `io_errors_source_1_bits_errorPaddr` | input | 48 | 外部错误事件生产者 / DUT | 事件时零扩展写入所选槽 AddressInfo | `inferred`；地址语义 `open` |
| `io_errors_source_1_bits_severity` | input | 2 | 外部错误事件生产者 / DUT | 候选 severity 编码同 source 0 | `inferred`；编码语义 `open` |
| `io_errors_source_1_bits_errorSource` | input | 1 | 外部错误事件生产者 / DUT | 当前选择槽 2（值 1）或槽 3（值 0） | `inferred`；拓扑语义 `open` |
| `io_errors_source_2_valid` | input | 1 | 外部错误事件生产者 / DUT | 与 `severity != 0` 形成事件；无 ready，且无 `errorSource` 位 | `inferred`；是否应能区分 L2 data/tag `open` |
| `io_errors_source_2_bits_errorPaddr` | input | 48 | 外部错误事件生产者 / DUT | 当前指向上层适配器第 5 号内部硬件写地址，但槽 5 未把它写入 CSR；仅槽 4 捕获该来源 | RTL 事实；是否缺失接线 `open` |
| `io_errors_source_2_bits_severity` | input | 2 | 外部错误事件生产者 / DUT | 候选 severity 编码同 source 0 | `inferred`；编码语义 `open` |
| `io_errors_source_3_valid` | input | 1 | 外部错误事件生产者 / DUT | 与 `severity != 0` 和 `errorSource` 共同形成记录事件；无 ready | `inferred`；有效规则 `open` |
| `io_errors_source_3_bits_errorPaddr` | input | 48 | 外部错误事件生产者 / DUT | 事件时零扩展写入所选槽 AddressInfo | `inferred`；地址语义 `open` |
| `io_errors_source_3_bits_severity` | input | 2 | 外部错误事件生产者 / DUT | 候选 severity 编码同 source 0 | `inferred`；编码语义 `open` |
| `io_errors_source_3_bits_errorSource` | input | 1 | 外部错误事件生产者 / DUT | 当前选择槽 7（值 1）或槽 6（值 0） | `inferred`；拓扑语义 `open` |
| `io_nmi` | output | 1 | DUT / 外部 NMI 消费者 | 当前等于 8 个记录槽 UEC 通知的合并结果；没有应答端口 | RTL 连接事实；电平/撤销/优先级合同 `open` |
| `io_extern_interrupt` | output | 1 | DUT / 外部中断消费者 | 当前等于 8 个记录槽 CE 或 UED 通知的合并结果；没有应答端口 | RTL 连接事实；合并与清除合同 `open` |

### 时钟、复位与接受边界

- `TLRERIErrorAdapter`、`RERIErrorAdapter`、`ErrorRecordInterface`、8 个 `ErrorRecordInfo*` 及其 CSR 状态均使用 `always @(posedge clock or posedge reset)`。因此当前候选是“上升沿更新状态、异步高有效复位”。
- `reset=1` 时，候选初态为：`timestampCounter=0`、各记录 Control/Status/AddressInfo/Timestamp/`eid`/informational-notification 清零，其中 Control 的 `ELSE` 位置 1。RTL 只覆盖寄存器复位；顶层 TL 的 ready/valid/data 路径是组合逻辑，未按 `reset` 屏蔽。
- `timestampCounter` 在 `reset=0` 的每个上升沿加 1；复位释放后的第一个上升沿是否把 1 还是 0 采入同拍记录，必须以后续时钟采样模型和平台复位合同共同确认，不能仅凭表达式假定。
- 错误源 `*_valid` 没有 ready、ack 或 backpressure 端口。当前候选每拍直接采样并可能写记录，不以响应作为完成条件；不能虚构源端握手或重试协议。
- `io_nmi` 与 `io_extern_interrupt` 同样没有 ack/clear 端口；它们由记录状态、Control 配置和内部状态组合驱动，只能通过后续软件操作、同拍事件或复位改变。没有独立合同时，不得把单拍观察结果外推为完整中断协议。
- 请求接受候选条件为 `auto_in_a_valid && auto_in_a_ready`，而 RTL 中 `auto_in_a_ready = auto_in_d_ready`，所以接受同拍等价于 `auto_in_a_valid && auto_in_d_ready`。`auto_in_d_valid` 直接镜像 `auto_in_a_valid`；若消费者在 `d_ready=0` 时假设 D 必须保持或 A 必须撤销，当前组合路径没有缓冲器，该假设需由协议层确认。

## 层次、责任与槽位路由

当前只读闭包的候选连接层次为：`TLRERIErrorAdapter` 解释 TL 窗口并组合响应，实例化 `RERIErrorAdapter`；后者把 4 路错误输入转换为内部硬件写通道，实例化 `ErrorRecordInterface`；后者维护自由运行的时间戳，选出 `ErrorRecordHead` 与 8 个 `ErrorRecordInfo*`；每个记录再包含 Control、Status、AddressInfo、Timestamp 四个 CSR 子模块。该层次证明责任归属和物理连接，不证明位定义或业务语义正确。

### 记录槽位与来源责任

| 槽 | `ErrorRecordInfo` / CSR 变体 | CSR 内部基址 | 候选硬件来源 | 路由条件 | 观察与未决点 |
|---|---|---|---|---|---|
| 0 | dcachedata | `0x0040` | `io_errors_source_0` | `valid && severity!=0 && errorSource==1` | 地址、状态、时间戳可经 TL 读回；来源编码语义待确认 |
| 1 | dcachetag | `0x0080` | `io_errors_source_0` | `valid && severity!=0 && errorSource==0` | 同上 |
| 2 | icachedata | `0x00C0` | `io_errors_source_1` | `valid && severity!=0 && errorSource==1` | 同上 |
| 3 | icachetag | `0x0100` | `io_errors_source_1` | `valid && severity!=0 && errorSource==0` | 同上 |
| 4 | l2cachedata | `0x0140` | `io_errors_source_2` | `valid && severity!=0` | source 2 无 `errorSource`；只覆盖该槽 |
| 5 | l2cachetag | `0x0180` | 无硬件写 valid/ce/ued/uec 端口 | 仅在接口上保留 `io_hwWrite_5_address`，但 `ErrorRecordInfo_5` 不使用硬件地址写 | 可能是有意保留槽，也可能是 `l2 cache tag` 丢失硬件捕获；不得静态判为缺陷或正确 |
| 6 | uncachedenied | `0x01C0` | `io_errors_source_3` | `valid && severity!=0 && errorSource==0` | 名称是上下文线索，不能替代生产者合同 |
| 7 | uncachecorrupt | `0x0200` | `io_errors_source_3` | `valid && severity!=0 && errorSource==1` | 同上 |

### 寄存器地址候选与观察路径

- 顶层只对 `auto_in_a_bits_address[11:10]==2'b00` 且 `[9:3]` 属于候选字索引集合的请求建立寄存器选择。索引集合为 `0..13`、`16..21`、`24..29`、`32..37`、`40..45`、`48..53`、`56..61`、`64..69`，对应长度 0x400 窗口中的偶数 8-byte 槽；其余 8-byte 槽没有目标寄存器。
- `ErrorRecordHead` 在内部地址 `0x0000`、`0x0008`、`0x0010` 被匹配，分别返回固定常量 `64'h86F`、固定常量 `64'h100000000080000`，以及 `{55'h0, recordValid[7:0], 1'b1}`。固定常量的字段含义必须从独立寄存器手册确认。
- 每个记录槽相对基址提供 `+0x00` Control、`+0x08` Status、`+0x10` AddressInfo、`+0x28` Timestamp；`+0x18` 与 `+0x20` 被 `io_addressMatch` 接受但读值恒为 0，写操作无内部状态后果。这些保留偏移是否符合手册仍是 `open`。
- 候选窗口额外选择内部地址 `0x0018..0x0038` 的 5 个 8-byte 槽，但当前闭包内没有任何 `ErrorRecordHead` 或记录槽匹配这些地址，因此候选读值为 0、写没有状态后果。它们是否应被拒绝、返回错误或保留零值尚无合同。
- 顶层写路径把 `auto_in_a_bits_mask[7:0]` 逐位与数据字节绑定；未选字节通过当前读值保持。读路径的 `io_reg_addr` 选择表达式中又要求对应 `out_roready` 与 mask 任意位为非零，因此 **mask=0 的读请求与 mask 非零的同一地址可能得到不同的内部地址选择**。这是静态观察到的候选行为，不是在证明它正确。
- 候选访问端口没有独立的字节使能或写入响应错误字段；非法 opcode、越界地址、未对齐低三位和高位别名都仍会收到 D 响应。实现和测试不得把“端口存在”解释为这些访问已定义。
- 8 个记录的 Control、Status、AddressInfo、Timestamp 变体结构相同；槽 5 的控制/状态/地址/时间戳子模块名使用 `l2cachetag` 变体。CSR 字段位宽在 `RERIControl_*Module` 与 `RERIStatus_*Module` 中固定，不能按仿真方便裁剪。

## 行为责任矩阵

| 行为 ID / 语义 | 来源版本/条款 | 本层责任与输入前提 | 观察点/禁止副作用 | 上游/下游承接与未决 | 状态与证据 |
|---|---|---|---|---|---|
| `R-TL-CHANNEL`：A/D 通道接受与响应配对 | `inputs/rtl/TLRERIErrorAdapter.sv` 的组合 assign | DUT 候选在同拍以 `d_ready` 反传 `a_ready`，以 `a_valid` 驱动 `d_valid`；合法 TL 历史待确认 | 逐拍观察 A 与 D 的 valid/ready、size/source/opcode/data；每次已接受读/写最多一个响应，未接受的请求不得产生可观察副作用 | 外部 TL 生产者与消费者承接协议合法性；无驱动/消费者源码 | `inferred`；仅静态核对，未执行 |
| `R-TL-DECODE`：窗口与地址选择 | `inputs/rtl/TLRERIErrorAdapter.sv` 的 bit select | DUT 负责把候选地址索引映射到 head 或 8 个记录；合法地址、对齐和别名行为未知 | 检查 D 数据与后续读回，区分 head、记录、保留偏移、越界和别名访问 | 系统地址解码和访问权限由上层承接，当前未确认 | `open`；保留地址、别名与错误响应待确认 |
| `R-TL-WRITE`：mask 写合并与禁止越界写 | `inputs/rtl/TLRERIErrorAdapter.sv` 的 byte merge | DUT 候选仅在目标写被接受时按 mask 更新字节，其他字节保持；非目标地址不得改变状态 | 检查请求前值、逐字节 mask 写后值以及所有非目标记录/head 状态 | 上游必须给出合法 opcode/size/mask；非法写处理制度未知 | `inferred`；只读 RTL，未执行 |
| `R-ERR-ENABLE`：事件过滤 | `inputs/rtl/RERIErrorAdapter.sv` | 候选在源 valid、severity 非零及槽级 Control `ELSE` 允许时记录；source 0/1/3 还要求 `errorSource` 选择 | 逐事件沿后在所有 8 槽读回状态、地址、时间戳；零 severity 与禁用时不得写槽 | 上游负责事件产生和 severity 编码；合法性未确认 | `inferred`；需独立错误事件合同 |
| `R-ERR-ROUTE`：4 路来源到 8 个槽的路由 | `inputs/rtl/RERIErrorAdapter.sv`、`ErrorRecordInterface.sv`、`operator_inputs/reri-9b0/Parameters.scala.txt:595-610`、`RERIErrorAdapter.scala.txt:73-80`、`L2Top.scala.txt:369-373` | 适配器声明 `l2cache-data`→slot 4、`l2cache-tag`→slot 5；但 `DefaultConfig` 的 L2 生产者在 `L2Top.scala:373` 固定 `errorSource=dataError`，当前提取实例没有 source2 `errorSource` 端口，slot 5 无硬件写通道 | 单路、多路、同拍组合时同时观察所有槽；禁止一个来源误写另一记录域，必须显式记录 slot 5 的零命中 | 上游 PR #6821 说明区分标签与数据并填充 `l2cache-tag` 仍是待办；slot 5 当前配置不可达不等于可删分母，仍由 `OPEN-04` 承接 | `open`；保留 `G-ERR-EVENT.route.routed_slot.slot_5` 普通 bin |
| `R-ERR-PRIORITY`：严重度覆盖与同拍冲突 | `inputs/rtl/ErrorRecordInfo*.sv` 的 `eventSeverity`、`canOverwrite`、`logHardwareEvent` | 候选对当前记录以 CE < UED < UEC 比较，仅在空槽或新事件更严重时覆盖地址/时间戳；空槽同拍软件写地址/时间戳会抑制硬件记录 | 事件历史后读回状态、地址、时间戳与计数；覆盖/降级/同拍事件和软件写必须与独立合同逐项比较 | 严重度优先级、覆盖允许和软硬件冲突归属无独立合同 | `inferred/open`；当前只可作为候选模型 |
| `R-ERR-COUNT`：CE 计数与饱和 | `inputs/rtl/ErrorRecordInfo*.sv`、`operator_inputs/reri-9b0/ErrorRecord.scala.txt:152-162` | 独立候选要求仅在 CE 且 Control 使能时递增，到 `0xFFFF` 饱和并保持，溢出后继续 CE 仍保持全一并置 CECO；当前生成实现采用 16 bit 回绕加法 | 连续 CE、与 UED/UEC 交替、饱和边界后读回 CEC/CECO；禁止错误槽增计数 | 计数的软件可读原子性、清除和饱和语义待手册确认；原始饱和 expected 不回退为 RTL 回绕行为 | `inferred`；保留真实回绕 FAIL |
| `R-CSR-MAP`：head/记录 CSR 映射与保留偏移 | `inputs/rtl/ErrorRecordInterface.sv` 和 `inputs/rtl/ErrorRecordHead.sv` | DUT 负责候选地址匹配、优先级选择和 64 bit 读数据 mux；保留偏移当前返回零 | 读每个基址、偏移、保留和越界地址；写后检查只有目标 CSR 变化 | 外部软件和寄存器手册承接字段地址定义；当前缺失 | `open`；需寄存器地址表 |
| `R-CSR-FIELDS`：Control/Status/AddressInfo/Timestamp 字段语义 | `inputs/rtl/ErrorRecordInfo*.sv`、`operator_inputs/reri-9b0/ErrorRecord.scala.txt:39-44,200-203,243-260`、`Bundle.scala.txt:154-164` | 原始候选要求 Control 保存 CUSTOM、SRDP/SINV、EID 与 `[7:0]` 并执行 RDIP/V 边带；当前生成实现将 SRDP/SINV 当作写一命令且不回存 | 读前/写后逐位比较，覆盖全零/全一/逐位翻转、保留位和状态控制副作用；不得按端口形状改小字段或读取 RTL 自证 | 寄存器负责人需提供字段位图与访问权限；`Control[49:48]` 原始 readback expected 保持 open | `open`；保留 `0xF003FFFF000000FF` 对 `0xF000FFFF000000FF` 的真实 FAIL |
| `R-CSR-INJECT`：EID 递减和软件注入/完成 | `inputs/rtl/ErrorRecordInfo*.sv` 的 `eid` 与 `injectionCompletes` | 候选写 Control 的 `[47:32]` 装载 EID，非 Control 周期递减，到 1 且空槽时置 RDIP/V 候选状态 | 检查 EID 装载、递减、与事件/Control 写竞争、完成后状态与通知；禁止非目标槽变化 | 注入计数含义、完成与清除协议无独立手册 | `open`；需负责人确认 |
| `R-IRQ-OUTPUT`：CE/UED/UEC 到中断输出 | `inputs/rtl/RERIErrorAdapter.sv` 与 `inputs/rtl/ErrorRecordInfo*.sv` | DUT 候选把任何记录 UEC 合并到 `io_nmi`，把 CE/UED 合并到 `io_extern_interrupt`，受 V/状态/Control 选择位影响 | 逐拍同时采样中断输出、相关 Status/Control、新事件、清除和复位；禁止漏报或重复报的判据待合同确认 | 中断控制器/软件确认和屏蔽策略由消费者承接；当前未知 | `open`；不能以电平瞬间替代完整协议 |
| `R-RESET-STATE`：复位初态 | `inputs/rtl/ErrorRecordInterface.sv` 与 `inputs/rtl/ErrorRecordInfo*.sv` | DUT 候选异步清零时间戳、记录状态、地址、计数与通知，Control `ELSE` 复位为 1 | 复位期间与释放后通过 head/记录读回确认初态，并检查中断撤销 | 平台复位域与同步释放由集成层承接；当前 `open` | `inferred`；未执行 |
| `R-RESET-CANCEL`：复位期间在途请求/事件取消 | `inputs/rtl/TLRERIErrorAdapter.sv` 与记录时钟块 | 当前顶层组合响应未由 reset 门控，状态块在 reset 分支清零；复位期间同拍请求/事件是否算取消须由合同定义 | 在空闲、在途 A/D、valid 记录和同拍事件时施加 reset，检查前后公开响应与释放后首个请求 | 平台取消边界未提供；不得仅凭清零结果宣称协议正确 | `open`；需复位时序合同 |
| `R-ADDR-ALIAS`：地址高位/低位裁剪与别名 | `inputs/rtl/TLRERIErrorAdapter.sv` 的 `[11:10]`、`[9:3]` 译码 | 当前候选忽略 `auto_in_a_bits_address[29:12]` 与 `[2:0]`，不同完整地址可落到同一槽；是否允许别名未知 | 对同一低 12 bit、不同高位和不同低三位的访问成对比较 D 响应、副作用和读回 | 系统地址窗口/对齐合同由集成层承接；当前缺失 | `open`；不得把端口宽 30 bit 当作已完整译码 |
| `R-RESERVED-ACCESS`：保留与未匹配访问 | `inputs/rtl/TLRERIErrorAdapter.sv`、`ErrorRecordHead.sv`、`operator_inputs/reri-9b0/RERIErrorAdapter.scala.txt:161-174`、`operator_inputs/reri-upstream-contract-20261227/RegisterRouter.scala.txt:82-100`、`Edges.scala.txt:808-822` | 当前适配器让保留头偏移完成普通 D 响应（读零写忽略）；锁定 Rocket Chip 的 `RegisterRouter` 仅赋 `AccessAck`/`AccessAckData`，`Edges` 默认 `denied/corrupt=false`，本叶无 error response 输出 | 覆盖 `0x18..0x38`、`0x58/0x60`、窗口外、非法 opcode、mask=0；检查 D 字段、副作用与后续状态 | 上游包装层可能拦截越界访问，但不是本叶 error response；保留 `response_class.error_response` 普通 bin 并保持 `OPEN-01/05` | `open`；当前配置不可达不等于可删除该覆盖点 |

## 同拍、优先级与禁止副作用候选

以下均为 RTL 候选，不是已确认的架构要求；后续必须用独立合同或白盒性质逐项确认后再写 expected。

1. 严重度映射在当前顶层适配器中被压成 CE/UED/UEC 三个布尔事件：`severity=1` 为 CE，`2` 为 UED，`3` 为 UEC，`0` 不形成事件；槽级逻辑进一步按 UEC > UED > CE 处理互斥优先级。
2. 记录槽级硬件写先受 Control 的 `ELSE` 使能约束；空槽或新事件严重度高于当前严重度时才允许覆盖 AddressInfo 与 Timestamp。当前状态逻辑在合法事件到来时仍可能更新 CE 计数/状态，即使不覆盖旧地址。
3. 空槽同拍收到软件 AddressInfo/Timestamp 写与合法硬件事件时，硬件记录候选被抑制；已有有效记录时，软件对 AddressInfo/Timestamp 的写候选被抑制，直到状态 V 清零。该软硬件优先级没有独立合同。
4. 写状态 CSR 的直接写入候选仅在记录 V=0 时生效；Control 写的状态控制位可对 V 及 RDIP 产生边带影响；保留位是否必须读回 0 需按字段合同确认。
5. 每次按字节写必须只改变 mask 选中的字节；译码失败、保留偏移和另一个记录槽的所有状态必须保持不变。读请求不得改变任何记录状态。
6. 记录槽 5 没有硬件 `valid/ce/ued/uec` 通路，因此任何合法 source 事件都不应被本规格假定会写入槽 5；该缺失必须保留为未证明项，直到确认其为配置设计还是实现缺口。

## 观察精度与未证明语义

| ID | 字段/行为 | 内部语义宽度 | 当前公开观察端口 | 消费者需要 | 判断与分类 | 关闭条件 | 承接方 | 对结论的影响 |
|---|---|---|---|---|---|---|---|---|
| `OBS-01` | TL source/size 身份 | source 5 bit、size 2 bit | A 输入镜像到 D 的 `source[4:0]`、`size[1:0]` | 下游需要与请求一一配对 | 端口可观察，但合法域和同拍/背压关系未证实；保留 | 提供当前基线 TL 接口合同 | TL 协议/集成层 | 不能宣称背压与非法请求已正确 |
| `OBS-02` | 错误物理地址 | 输入 48 bit，内部 AddressInfo 64 bit | TL 64 bit AddressInfo 读 | 错误处理软件需要完整物理地址 | 高位由 RTL 零扩展；地址单位/对齐/高位语义未证实；保留 | 确认 paddr 位域、单位和高 16 bit 预期 | 微架构/寄存器负责人 | 不能把零扩展直接当最终正确性 |
| `OBS-03` | 错误来源到槽位的精度 | source 0/1/3 各有 1 bit `errorSource`，source 2 无该位 | 仅经 8 个槽的 CSR 读回间接观察 | 需区分 dcache/icache/l2/uncache 错误对象 | source 2 只能路由槽 4，槽 5 无硬件写通道；保留为缺口候选 | 核对生成前 RERI 接线和 l2cachetag 预期；确认是否应为合法不可达 | RERI 微架构/上游生产者 | 不能宣称 8 槽硬件捕获全部正确 |
| `OBS-04` | severity 编码与丢弃 | 输入 2 bit、记录三个严重度位 | Status 位与中断输出 | 软件需知道 CE/UED/UEC 分类与计数 | 0 被静默丢弃，1/2/3 映射为三类；真实编码域未给出；保留 | 取得 severity 枚举和 0 值语义 | 错误事件生产者 | 不能把 0 值当作非法或合法；需保留 |
| `OBS-05` | 时间戳 | 64 bit 自由计数器 | 记录 Timestamp 读回 | 软件需关联故障时间 | 递增、复位和采样相位仅从 RTL 推断；保留 | 确认时钟节拍、复位相位、溢出和同拍采样规则 | CSR/平台时钟负责人 | 不能仅凭计数值上升宣称时间戳正确 |
| `OBS-06` | 中断语义与聚合 | 每记录三类 1 bit 通知，顶层压缩为两路输出 | `io_nmi`、`io_extern_interrupt` | 中断控制器需要确认、屏蔽、去抖或逐源信息 | 无 ack/clear 端口；记录详细原因需回读 CSR；保留 | 提供中断协议和消费者合同，明确电平/脉冲、合并和清除 | 中断消费者/软件 | 不能由单拍 1 值证明中断协议 |
| `OBS-07` | TL mask 对读译码的影响 | A mask 8 bit | D data、后续读回 | 合法请求需要确定 mask 是否参与读译码 | RTL 地址选择把任一 mask 位并入条件，mask=0 的读可能选错内部地址；保留 | 提供 TL mask 合法域并要求验证读/写 mask 配对 | TL 协议/集成层 | 不能静默把 mask 当写专用 |
| `OBS-08` | opcode 与非法请求响应 | A opcode 4 bit | D opcode/data，无 error 字段 | 消费者需要识别非法请求 | RTL 仅把 `4'h4` 当读，其余当写且 D 不报错；保留 | 确认合法 opcode 集合、非法访问是否允许与错误响应要求 | TL 协议/集成层 | 不能把 4 bit 端口全编码当功能 |
| `OBS-09` | 地址全面性 | A address 30 bit | D data / CSR 副作用 | 上层需要完整地址窗口与别名规则 | RTL 只看 `[11:10]`、`[9:3]`，高位和低三位可能被忽略；保留 | 获取基址/窗口/对齐/别名合同 | 系统地址解码/集成层 | 高分地址请求和未对齐请求必须另列，不可算已验证 |
| `OBS-10` | 记录槽 5 的软件/硬件观察 | 状态 V 与六 CSR 可读；硬件写通道缺失 | TL 读回、状态 bitmap | 需要确认 l2cachetag 错误能否被硬件记录 | 目前无可证明的硬件写入；保留为候选缺口，不判缺陷 | 核对生成前 RerI 拓扑、槽 5 是否只供软件、源 2 的合法性 | 微架构/上游生产者 | 会让“8 槽已覆盖”结论保持未完成 |
| `OBS-11` | 保留窗口和非法访问副作用 | CSR 地址 16 bit；顶层组合译码 | D data 与后续读回 | 软件需要知道保留地址行为 | 0x18..0x38 被顶层选择却无接收者，0x58/0x60 有匹配但读零；保留 | 提供寄存器 map；确认保留访问是否应报错 | 寄存器/总线负责人 | 不能把零读值当作已确认保留语义 |
| `OBS-12` | 记录 Soft/硬件写竞争 | 状态、地址、时间戳和通知状态 | 后续 CSR 读回、中断输出 | 错误处理软件需要确定性最终状态 | 同拍优先级、抑制和状态副作用无独立依据；保留 | 确认同拍软件/硬件冲突与 EID 注入完成规则 | CSR 微架构负责人 | 必须作为 open/gap，不可按 RTL 巧合判 PASS |

## 主要未决事项与关闭动作

| 编号 | 缺口 | 影响 | 关闭条件与负责方 |
|---|---|---|---|
| `OPEN-01` | 当前输入无 TileLink/系统总线合同；A/D 组合关系、opcode/size/mask/source、非法请求和背压均未确认 | 无法形成独立 TL oracle，可能把端口压力误认为合法功能 | 提供当前基线 TL 协议/包装器合同，或由集成负责人确认合法请求域、响应时序和错误行为 |
| `OPEN-02` | 无错误事件生产者合同；4 个 source 与 8 个记录域、severity 编码、同拍关系和 errorSource 拓扑未确认 | 无法确认事件过滤、丢失、优先级和 slot 5 缺失是否预期 | 提供 RERI 微架构接口/上游 producer 说明，确认每路 source 的合法编码、同拍互斥和路由 |
| `OPEN-03` | 无 Control/Status/AddressInfo/Timestamp 寄存器手册；字段、保留位、注入 EID、计数饱和、清除和状态转移未确认 | 不能用独立 expected 判断 CSR 行为 | 由 RERI 负责人提供寄存器位图和软件访问序列；在此之前字段测试只能标为候选/inferred |
| `OPEN-04` | `l2cachetag` 槽 5 没有硬件写 valid/ce/ued/uec，且 source 2 无 `errorSource` | 可能丢失一类硬件错误，也可能是有意的保留槽 | 核对生成前 RERI 配置与消费者要求；确认槽 5 是否有硬件生产者及 source 2 应如何区分 |
| `OPEN-05` | 顶层地址译码忽略高位与低三位，部分地址只匹配但无 CSR 接收者 | 可能出现别名、零读和无错误响应 | 取得地址窗口、对齐和保留访问合同；将其纳入负面访问和副作用检查 |
| `OPEN-06` | `io_nmi` / `io_extern_interrupt` 只有无握手输出，没有消费者确认合同 | 无法确定脉冲/电平、保持、合并、清除和优先级 | 由中断控制器/软件负责人提供通知与清除合同；确认聚合是否足够 |
| `OPEN-07` | 高有效异步复位与组合 TL 响应未由契约说明，`reset` 期间请求和事件取消边界未知 | 可能产生在途响应、状态泄漏或错误预期 | 提供平台复位域、同步释放、在途取消和首个恢复请求的合同 |
| `OPEN-08` | RTL-only 行为没有独立正确性依据，模型若照抄 RTL 会形成同源 oracle | 不能把自洽仿真误报为硬件验证通过 | 取得独立规格/协议/寄存器依据后建立 oracle；在此之前保留 `inferred/open`、真实 FAIL 与未证明范围 |

## 后续验证设计约束

后续阶段只能把上表中有明确独立来源的条目标为 `confirmed`；缺少来源的 TL、错误事件、CSR、中断、地址窗口与复位语义继续保持 `inferred/open`，并在验证规格中显式写明 gap 或未证明范围。检查点应优先覆盖：

1. A/D 同拍、背压、连续请求、读/写与 mask 边界，并逐项核对不越界副作用；
2. 4 路 source、severity 0/1/2/3、单路/多路同拍、所有 8 个记录槽和 slot 5 缺口；
3. 同拍软/硬件写、严重度升降级、CE 计数饱和、EID 注入、状态/地址/时间戳清除；
4. 每个 head/记录偏移、保留窗口、高位别名、低位未对齐、mask=0 读和非法 opcode；
5. CE/UED/UEC 通知、两路中断输出、清除与复位；
6. 空闲/在途/TL 与事件同拍时复位，以及释放后首个合法请求。

上述列表是待后续场景/检查器实现的验证边界，不是本阶段的运行结果或硬件验收结论。

```yaml
kind: design
dut: reri_error_adapter
behavior_groups:
- id: G-TL-INTERFACE
  behavior: 接收 TL 风格 A 请求并以候选同拍组合关系产生 D 响应，对候选读窗口执行地址选择、读数据和字节写合并
  source: inputs/rtl/TLRERIErrorAdapter.sv
  responsibility: 本层 TLRERIErrorAdapter 负责端口接受条件、候选窗口译码与 D 字段生成；协议合法域和非法请求处理由外部 TL 合同承接，当前未提供
  requirements:
  - R-TL-CHANNEL
  - R-TL-DECODE
  - R-TL-WRITE
- id: G-ERR-EVENT
  behavior: 采样 4 路错误事件，按 valid、severity、errorSource 与槽级配置选择性写入 8 个记录槽，并维护严重度、CE 计数和覆盖规则
  source: inputs/rtl/RERIErrorAdapter.sv
  responsibility: 本层 RERIErrorAdapter 与 ErrorRecordInfo* 负责候选过滤、路由、覆盖和计数；真实错误生产条件、severity 编码及 slot 5 拓扑由上游微架构承接
  requirements:
  - R-ERR-ENABLE
  - R-ERR-ROUTE
  - R-ERR-PRIORITY
  - R-ERR-COUNT
- id: G-RECORD-CSR
  behavior: 由 ErrorRecordInterface、ErrorRecordHead 与 8 个记录变体提供候选寄存器地址匹配、读回、字节写、字段控制、EID 注入和软件访问限制
  source: inputs/rtl/ErrorRecordInterface.sv
  responsibility: 本层记录接口和各 CSR 子模块负责寄存器选择与状态保存；完整字段位图、访问权限和软件序列需由寄存器手册承接
  requirements:
  - R-CSR-MAP
  - R-CSR-FIELDS
  - R-CSR-INJECT
- id: G-NOTIFY
  behavior: 把记录槽的 CE、UED、UEC 候选状态和配置选择合并为 io_nmi 与 io_extern_interrupt
  source: inputs/rtl/RERIErrorAdapter.sv
  responsibility: 本层负责中断电平候选生成；中断消费者的确认、清除、屏蔽和优先级由中断协议承接
  requirements:
  - R-IRQ-OUTPUT
- id: G-RESET
  behavior: 异步高有效 reset 清零记录、控制、状态、地址、时间戳与通知状态，并定义在途请求和同拍事件的候选取消边界
  source: inputs/rtl/ErrorRecordInterface.sv
  responsibility: 本层负责寄存器复位响应；平台复位域、同步释放和在途取消由 SoC 集成合同承接
  requirements:
  - R-RESET-STATE
  - R-RESET-CANCEL
- id: G-ACCESS-BOUNDARY
  behavior: 对地址高位/低位裁剪、保留偏移、未匹配窗口、非法 opcode 和 mask 对读译码的候选行为形成可执行访问边界
  source: inputs/rtl/TLRERIErrorAdapter.sv
  responsibility: 本层暴露候选译码限制；完整地址窗口、对齐、别名和保留访问响应由系统总线/集成合同承接
  requirements:
  - R-ADDR-ALIAS
  - R-RESERVED-ACCESS
requirements:
- id: R-TL-CHANNEL
  statement: 候选实现令 auto_in_a_ready 等于 auto_in_d_ready、auto_in_d_valid 等于 auto_in_a_valid，并在 auto_in_a_valid 且 auto_in_d_ready
    的同拍形成请求接受与一个 D 响应，镜像 size/source 并给出读/写候选 opcode
  precondition: reset 语义由 R-RESET-CANCEL 单独约束；请求生产者满足待确认的 TL 合法编码、保持与响应消费规则
  observation: 逐拍采样 auto_in_a_valid、auto_in_a_ready、auto_in_d_valid、auto_in_d_ready 及 D opcode/size/source/data；未接受请求不得产生
    CSR 副作用
  timing: 当前 RTL 为无缓冲的组合同拍响应；背压期间输出稳定和请求撤销行为尚无独立协议依据
  source: inputs/rtl/TLRERIErrorAdapter.sv
  basis: inferred
  next_action: 取得当前基线 TileLink/包装器协议，确认合法 opcode/size、背压稳定、组合 ready 环和非法请求响应后再升级要求依据
- id: R-TL-DECODE
  statement: 候选仅把 auto_in_a_bits_opcode==4'h4 视为读，并按 address[11:10]==0 与 address[9:3] 的候选字索引选择 head 或记录 CSR；其余 opcode 进入写路径
  precondition: 合法读/写 opcode、地址窗口、对齐和 mask 域待 TL 合同确认
  observation: 真实 D opcode/data、后续 CSR 读回与非目标地址状态；每个已接受访问应只产生一个同拍 D 响应
  timing: 读数据由当前 CSR 状态组合生成，写状态在请求接受时钟沿更新
  source: inputs/rtl/TLRERIErrorAdapter.sv
  basis: inferred
  next_action: 由集成/协议负责人确认合法 opcode、窗口基址和非法访问是否必须返回错误；在此之前保留非法编码为 open 验证域
- id: R-TL-WRITE
  statement: 候选写请求按 auto_in_a_bits_mask[7:0] 选择 auto_in_a_bits_data 的对应字节并与当前 64 bit 读值合并；未选字节和所有非目标 CSR 不得变化
  precondition: 合法写请求及待确认的 mask 编码；同一时钟沿可能发生硬件事件时按 R-ERR-PRIORITY 另行处理
  observation: 写前记录、逐字节 mask 写后的所有目标字段及非目标槽读回，并在 D 握手后核对无未授权副作用
  timing: 目标寄存器在请求接受时钟上升沿更新
  source: inputs/rtl/TLRERIErrorAdapter.sv
  basis: inferred
  next_action: 取得寄存器字节写合同和软硬件同拍优先级后，建立逐字节独立期望
- id: R-ERR-ENABLE
  statement: 候选仅在来源 valid 为 1、severity 非零且目标记录 Control 的对应事件使能位允许时记录事件；severity==0 不形成记录事件，来源无 ready 应答
  precondition: 错误生产者遵循待确认的 valid 脉冲/在场规则和 severity 编码；Control 复位初态可能使事件使能开启
  observation: 逐事件采样前后全部 8 槽的 Status、AddressInfo、Timestamp、CE 计数和中断输出；禁用或 severity==0 时目标槽不得改变
  timing: 事件在 clock 上升沿采样，reset 有效时由复位分支覆盖
  source: inputs/rtl/RERIErrorAdapter.sv
  basis: inferred
  next_action: 由错误生产者提供 severity 枚举、valid 脉冲/在场和同拍合法性；确认无 ready 情况下的事件完成定义
- id: R-ERR-ROUTE
  statement: 候选路由为：source0 的 errorSource=1/0 到槽 0/1，source1 的 1/0 到槽 2/3，source2 到槽 4，source3 的 0/1 到槽 6/7；槽 5（l2cachetag）没有硬件
    valid/ce/ued/uec 写端口
  precondition: 4 路来源和 errorSource 编码合法性待确认；多路同拍事件是否互斥或允许并发未知
  observation: 单路和同拍组合事件后同时读取 8 个槽，记录实际写集合、非目标槽和 slot 5 行为；通过中断输出辅助核验
  timing: 各来源在同一时钟上升沿独立采样；slot 5 不得被假定会收到硬件事件
  source: inputs/rtl/RERIErrorAdapter.sv
  basis: open
  next_action: 向 RERI 微架构/上游生产者确认错误域拓扑和 source2 缺少 errorSource、slot5 无硬件通道是配置保留还是接线缺口；取得依据后再设独立期望
- id: R-ERR-PRIORITY
  statement: 候选把 severity 1/2/3 解释为 CE/UED/UEC 且按 UEC>UED>CE 处理；空槽或新事件更严重时允许覆盖 AddressInfo/Timestamp，较低或同级事件仅按候选规则更新状态与计数；空槽同拍软件写
    Address/Timestamp 会抑制硬件记录
  precondition: 当前记录状态、Control 使能、软件写和合法事件历史已知；严重度优先级与覆盖规则尚未独立确认
  observation: 逐拍保留事件历史，事件后读回 Status、AddressInfo、Timestamp、CEC/CECO 及中断；禁止覆盖旧事件时的地址/时间戳被改写
  timing: 事件、软件写和计数在同一个 clock 上升沿竞争，候选优先级需按 RTL 与合同核对
  source: inputs/rtl/ErrorRecordInfo.sv
  basis: inferred
  next_action: 取得严重度优先级、覆盖策略和同拍软硬件冲突合同；在此之前只形成候选 oracle 与成对反例，不宣称正确
- id: R-ERR-COUNT
  statement: 候选仅在事件类别为 CE 且 Control 对应计数使能位置位时递增 16 bit CEC；达到全 1 后保持并置位 CECO 溢出指示，其他事件类别不递增 CE 计数
  precondition: 合法 CE 事件序列、Control 计数使能和 Status 初态已知；计数清除与写访问规则待手册确认
  observation: 连续 CE、混合 UED/UEC 与达到饱和边界后的 CEC/CECO 读回，并检查非目标槽不变
  timing: 计数在事件采样上升沿更新，同拍状态/Clear 优先级需合同确认
  source: inputs/rtl/ErrorRecordInfo.sv
  basis: inferred
  next_action: 取得 CE 计数使能、饱和、溢出标志清除和并发事件合同后建立独立计数模型
- id: R-CSR-MAP
  statement: 候选 head 地址 0x00/0x08/0x10 分别返回固定常量和 record-valid bitmap；8 个记录槽基址为 0x40、0x80、0xC0、0x100、0x140、0x180、0x1C0、0x200，相对偏移
    +0x00 Control、+0x08 Status、+0x10 AddressInfo、+0x18/+0x20 接受但不存状态、+0x28 Timestamp
  precondition: 合法 TL 读写给定向候选地址；完整寄存器地址表和保留偏移预期待独立资料确认
  observation: 对每个基址与偏移执行读、mask 写和越界访问，比较 D data 与后续读回，确保仅目标字段变化
  timing: 读为组合，写在接受上升沿提交；head 固定值和 valid bitmap 随后续状态即时变化
  source: inputs/rtl/ErrorRecordInterface.sv
  basis: inferred
  next_action: 取得寄存器 map 和保留偏移规则；核对各槽变体基址、head 常量和未匹配地址行为
- id: R-CSR-FIELDS
  statement: 候选 Control、Status、AddressInfo、Timestamp 保存固定 64 bit 字段并提供掩码写；直接 Status 写仅在记录 V=0 时生效，Control 写可边带改变状态控制位，保留位和
    W1C 行为须按独立字段合同定义
  precondition: 字段位图、合法复位/清除/重启序列和同拍事件优先级待提供
  observation: 对每个字段执行全零、全一、逐位翻转、保留位和组合写，读回目标字段及关联 State/IRQ 副作用
  timing: 字段可在接受写上升沿更新；软件写与硬件事件、EID 完成同拍的胜负待确认
  source: inputs/rtl/ErrorRecordInfo.sv
  basis: open
  next_action: 向 RERI 负责人取得寄存器位图和访问语义；在关闭前保留字段级 gap，禁止按 RTL 读回反推 expected
- id: R-CSR-INJECT
  statement: 候选 Control 写把位 [47:32] 装载为 EID，非 Control 周期逐拍递减，EID 到 1 且记录 V=0 时由 injectionCompletes 边带置位 Status 的候选 RDIP/V
    状态
  precondition: 注入命令位、EID 编码、记录占用条件和完成清除序列尚未由独立手册确认
  observation: 依次检查 Control 写后 EID 读值、逐拍递减、与事件/其它 CSR 写竞争以及完成后 Status、Address、Timestamp 和中断输出
  timing: EID 与完成边带在 clock 上升沿更新；同拍 Control 写优先于递减候选规则
  source: inputs/rtl/ErrorRecordInfo.sv
  basis: open
  next_action: 请求寄存器负责人确认 EID 注入目的、完成条件、状态位含义和清除方式；无依据前不将 RTL 完成行为作为正确 oracle
- id: R-IRQ-OUTPUT
  statement: 候选将任一记录的 UEC 通知合并到 io_nmi，将 CE 或 UED 通知合并到 io_extern_interrupt；各记录通知由 Status V、CE/UED/UEC 位、Control 选择位及 CE 计数/溢出状态共同决定
  precondition: 记录状态、Control 通知选择位、清除写和复位历史已知；中断电平/脉冲与屏蔽协议待确认
  observation: 逐时钟同时采样两路输出与每个槽的 Status/Control、新事件、清除动作和复位；核对无漏报、重复报和无关槽影响
  timing: 候选输出为记录通知的组合聚合，状态在上升沿变化；无 ack 端口，撤销相位由后续状态操作决定
  source: inputs/rtl/RERIErrorAdapter.sv
  basis: open
  next_action: 取得中断消费者/软件合同，确认聚合、使能、保持/脉冲、确认和清除语义后再建立中断 checker
- id: R-RESET-STATE
  statement: 候选在 reset 高有效时异步清零 timestampCounter、各记录 Status/AddressInfo/Timestamp/eid/informationalNotification，并把 Control
    的 ELSE 复位为 1；io_nmi 与 io_extern_interrupt 应随候选复位状态撤回
  precondition: 平台可施加高有效异步复位脉冲并在释放后发出首个合法访问；复位实际极性和释放同步要求待平台合同确认
  observation: 复位期间及释放后读取 head 与所有记录 CSR、采样两路中断输出，随后以新身份事件/请求检查初态
  timing: RTL 在 posedge reset 立即进入复位状态，在 clock 上升沿且 reset=0 后恢复更新
  source: inputs/rtl/ErrorRecordInterface.sv
  basis: inferred
  next_action: 确认 SoC 复位域、同步释放和初态字段后，将候选复位值与首拍采样建立独立 expected
- id: R-RESET-CANCEL
  statement: 复位与在途 TL 请求或同拍错误事件并发时的取消语义尚待定义；当前 RTL 的 TL ready/valid/data 组合路径未被 reset 门控，而寄存器时钟块以 reset 分支清零
  precondition: reset 可在空闲、TL valid/ready 受阻、已有有效记录或错误事件 valid 的同拍施加
  observation: 在每种前态施加 reset，记录同拍 D valid/ready/data、中断输出、复位释放前后 CSR 读回和首个新请求
  timing: 组合 TL 输出可随输入即时变化；寄存器取消在 posedge reset 生效，恢复更新在 reset=0 的上升沿
  source: inputs/rtl/TLRERIErrorAdapter.sv
  basis: open
  next_action: 取得平台复位与总线在途取消合同，明确复位期间是否允许 A/D 握手及错误事件是否丢弃；再覆盖成对前后态场景
- id: R-ADDR-ALIAS
  statement: 候选 TL 译码只使用 address[11:10] 和 address[9:3]，忽略 address[29:12] 与 address[2:0]，因此不同高位或不同低三位的完整 30 bit 地址可能命中同一 CSR
  precondition: 地址窗口、基址、对齐和别名规则未提供；需要系统总线/集成合同定义合法地址域
  observation: 对相同低 12 bit 而不同高位、以及相同字索引而不同低位（[2:0]）的读写成对采样 D 响应、CSR 副作用和后续读回
  timing: 组合译码在请求 valid 与 d_ready 同拍决定目标，写在上升沿作用于共享槽
  source: inputs/rtl/TLRERIErrorAdapter.sv
  basis: open
  next_action: 请求集成负责人确认完整地址映射、所需对齐和允许别名；获取合同后为每次访问加入独立地址合法性判断
- id: R-RESERVED-ACCESS
  statement: 候选对窗口外或未匹配地址给出零读数据/无写副作用且不返回 D error；窗口内 0x18..0x38 被顶层选择却无记录接收者，0x58/0x60 被 addressMatch 接受但读值为零；mask=0 的读还可能选不到目标内部地址
  precondition: 保留地址、非法 opcode/address、读 mask 与错误响应要求均待外部合同确认
  observation: 覆盖 0x18..0x38、0x58/0x60、窗口外、非法 opcode 和 mask=0 的读写，采样完整 D 字段、后续 CSR 及中断状态，并对照合法目标作负对照
  timing: 非法/保留读为组合 D 响应，候选写可能在请求被接受沿发生；若合同要求拒绝，则必须无副作用
  source: inputs/rtl/TLRERIErrorAdapter.sv
  basis: open
  next_action: 取得系统总线错误响应和寄存器保留策略；在确认前保留这些访问为 open/gap，不把候选零值当 PASS
checkpoints:
- id: C-TL-CHANNEL
  requirement: R-TL-CHANNEL
  stimulus: reset 释放后覆盖 d_ready 高/低、a_valid 持续/撤销、读与写 opcode、不同 size/source 以及连续请求
  observation: 逐拍采样 A/D 全部端口，记录每个接受、背压和响应配对
  comparison: 待 TL 合同确认后逐字段比较 D opcode/size/source/data，核对每个接受请求恰有一个响应且未接受请求无副作用
- id: C-TL-DECODE
  requirement: R-TL-DECODE
  stimulus: 对 head、8 个记录槽、保留偏移、未匹配字和非法 opcode 发读写请求
  observation: 采样真实 D opcode/data 及后续 CSR 读回
  comparison: 按独立地址映射与 opcode 合同比较目标选择和错误/默认响应，不以 RTL 当前输出作为唯一 oracle
- id: C-TL-WRITE
  requirement: R-TL-WRITE
  stimulus: 先建立非零目标状态，再以 0x00、0x01、0x80、0xFF、交替字节和随机单字节 mask 写入不同数据
  observation: 写后逐字节读取目标 CSR，并读取所有其它记录和 head 状态
  comparison: 用写入前值、mask 和 writeData 推导逐字节 expected，确认未选字节及非目标槽完全不变
- id: C-ERR-ENABLE
  requirement: R-ERR-ENABLE
  stimulus: 对每个来源覆盖 valid=0/1、severity=0/1/2/3、Control 事件使能开/关和恢复
  observation: 事件上升沿前后采样目标与全部槽的 Status/Address/Timestamp/CEC/CECO 和中断
  comparison: 按独立事件合法性/使能规则判断是否记录；禁用与 0 severity 不得改动；异常值结果待合同定义
- id: C-ERR-ROUTE
  requirement: R-ERR-ROUTE
  stimulus: 对 source0..3 分别驱动 errorSource 各值并注入单发与同拍多路组合，分别检查每个可路由槽和 slot5
  observation: 同时读取 8 槽的状态、地址、时间戳、计数和中断
  comparison: 与已确认的来源拓扑逐槽比较；slot5 缺失必须显式列 gap，不能用槽 0..4/6/7 的通过替代
- id: C-ERR-PRIORITY
  requirement: R-ERR-PRIORITY
  stimulus: 在空槽和已有 CE/UED/UEC 状态上注入同级、升级、降级及同拍软硬件写组合
  observation: 逐事件后采样 Status、AddressInfo、Timestamp、CEC/CECO 与中断
  comparison: 按独立优先级/覆盖合同核对保持或覆盖字段并禁止非目标槽变化；合同未确认前保持 open
- id: C-ERR-COUNT
  requirement: R-ERR-COUNT
  stimulus: 覆盖计数使能开关、连续 CE、CE 与 UED/UEC 交替、达到 0xFFFF 饱和和溢出后继续 CE
  observation: 每拍或事件后读取 CEC/CECO 与对应 Status/中断
  comparison: 用独立饱和计数器核对递增、保持和溢出标志，并确认非 CE 事件不递增
- id: C-CSR-MAP
  requirement: R-CSR-MAP
  stimulus: 遍历 head 三个地址、8 个记录槽六个偏移及相邻/越界地址，分别读写且穿插其它槽访问
  observation: 采样 D 读数据、后续目标读回及全部非目标状态
  comparison: 按独立寄存器地址表核对返回值和副作用；保留偏移与未知常量保持 open
- id: C-CSR-FIELDS
  requirement: R-CSR-FIELDS
  stimulus: 对各 Control/Status/Address/Timestamp 字段使用全零、全一、逐位翻转、保留位和 W1C/清除序列，并与事件穿插
  observation: 逐次写后读取目标与控制/中断关联状态
  comparison: 与独立字段权限/优先级合同逐位比较；未确认字段不得以 RTL 读回自证
- id: C-CSR-INJECT
  requirement: R-CSR-INJECT
  stimulus: 在空/满记录、已有事件及同拍硬件事件条件下写不同 EID 值，并观察递减、达到 1、取消/重装及清除
  observation: 逐拍读取或通过允许的观察路径记录 EID 影响、Status 位、地址/时间戳和中断
  comparison: 待注入合同确认后核对完成和边带副作用；未确认前检查点保持 open
- id: C-IRQ-OUTPUT
  requirement: R-IRQ-OUTPUT
  stimulus: 分别及组合产生 CE、UED、UEC，覆盖多记录共存、Control 选择位变更、状态清除和复位
  observation: 每个时钟沿同步采样 io_nmi、io_extern_interrupt 及相关 Status/Control
  comparison: 按独立中断合同比较产生、保持、合并与撤销；检查无漏报和重复报，合同缺失时保留 open
- id: C-RESET-STATE
  requirement: R-RESET-STATE
  stimulus: 先建立非零时间戳、记录、计数、配置和中断状态，再施加高有效 reset 并释放后发首个合法读/写
  observation: 复位前、复位中、释放后采样全部公开输出与 CSR 读回
  comparison: 逐字段比较独立确认的复位初态和中断撤销，禁止旧状态泄漏
- id: C-RESET-CANCEL
  requirement: R-RESET-CANCEL
  stimulus: 在空闲、A valid 被背压、有效记录、同拍错误事件及软件写等前态施加 reset
  observation: 记录同拍 A/D 握手与数据、两路中断、复位前后 CSR 及释放后新请求
  comparison: 按平台取消合同核对在途响应和事件终态；合同未确认前明确为 open，不以清零结果直接判通过
- id: C-ADDR-ALIAS
  requirement: R-ADDR-ALIAS
  stimulus: 对同一字索引分别改变 address[29:12] 和 address[2:0]，并执行合法窗口内外的配对读写
  observation: 逐对采样 D 响应、目标 CSR 副作用和中断状态
  comparison: 依据独立地址/对齐合同判断是否别名或拒绝；当前合同缺失时记录差异为 gap
- id: C-RESERVED-ACCESS
  requirement: R-RESERVED-ACCESS
  stimulus: 访问 0x18..0x38、0x58/0x60、窗口外、非法 opcode、mask=0 读以及合法目标负对照
  observation: 采样完整 D 字段、所有记录/head 状态与中断输出
  comparison: 按独立保留/错误响应合同核对拒绝、零值和禁止副作用；当前仅记录候选行为，不预判 PASS
```


## 上游边界与设计待办

- `operator_inputs/reri-9b0/` 与冻结提交一致：`Parameters.scala` 配置 `l2cache-data`/`l2cache-tag`，`RERIErrorAdapter.scala:73-80` 分别选择 slot 4/5，但 `L2Top.scala:369-373` 将 L2 生产者的 `errorSource` 固定为 `dataError`。因此 slot 5 的 `addressError` 路由在当前 `DefaultConfig` 实例中不可达；官方 PR #6821 的作者说明也把标签/数据区分与 `l2cache-tag` 填充列为待办。这是配置限制和设计待办，不是删除 `G-ERR-EVENT.route.routed_slot.slot_5` 的依据。
- `RERIErrorAdapter.scala:161-174` 对保留头偏移返回正常 D 响应（读零、写忽略）。锁定 Rocket Chip `905f59a355d85e94e95e3d1f9fd3b612deb769c8` 的 `RegisterRouter.scala:82-100` 只生成 `AccessAck`/`AccessAckData`，`Edges.scala:808-822` 默认 `denied=false`、`corrupt=false`，所以本叶可观察 D opcode 不包含 error response。上游包装层可以拦截越界访问，但那不是本叶响应；`G-ACCESS-BOUNDARY.reserved.response_class.error_response` 仍保留为普通零命中 bin 和 `OPEN-01/05`。
- 两项原始 FAIL 继续保留：`Control[49:48]` 候选 expected `0xF003FFFF000000FF`、当前 RTL actual `0xF000FFFF000000FF`；CE 饱和计数在 `0xFFFF` 后候选 expected 保持 `0xFFFF`，当前生成实现回绕为 `0x0000`。生成前源码可解释当前实现，但不构成独立正确性 oracle，不能用其行为回改 expected 或 Checker。
- 所有正式功能点均为 `normal`、目标保持 100%，交叉域不增加 slot 5 的虚假合法组合，也不使用 `ignore`/`illegal`。曾尝试把上述两个 bin 改为 `ignore` 并放宽交叉/自检的改动已撤销；当前功能覆盖只能按原始 100% 目标报告未达标，且未以新运行覆盖历史证据。

## 规格闭合复核记录

本次复核覆盖 `ut_project/results/input_inventory.json` 登记的 44 个 RTL 文件、6 个 `behavior_groups`、15 个 requirements 与 15 个 checkpoints。工作空间没有独立需求或协议文档（`document_mode=derive`、`documents={}`），因此按 `guide_doc/ut_stages.md` 不补造逐行映射；RTL 仅作为候选实现来源，不能把其行为标为 `confirmed`。

核对结果如下：

- TL 路径：`TLRERIErrorAdapter` 的 ready/valid、opcode、size/source、读数据选择与字节写合并分别归入 `G-TL-INTERFACE`、`G-ACCESS-BOUNDARY`；高位和低位地址裁剪、mask 参与读译码、保留偏移及非法 opcode 均对应独立要求与检查点。
- 错误路径：`RERIErrorAdapter` 的 4 路 producer 到记录槽拓扑、slot 5 无硬件 valid/ce/ued/uec 写通道、`ErrorRecordInfo*` 的 severity 过滤/覆盖、CE 饱和计数与软硬件同拍竞争均归入 `G-ERR-EVENT`，没有被“其他”兜底掩盖。
- CSR 与通知路径：`ErrorRecordInterface`、`ErrorRecordHead`、8 个记录变体和对应 Control/Status/AddressInfo/Timestamp 模块的地址、字段、注入、状态通知与中断聚合分别归入 `G-RECORD-CSR`、`G-NOTIFY`，每个要求均有一个检查点承接。
- 复位与访问边界：异步高有效 reset、组合 TL 输出未门控、地址别名及保留访问分别归入 `G-RESET`、`G-ACCESS-BOUNDARY`，并保留平台取消合同缺口。

闭合检查未发现未知 requirement 引用、缺失检查点的 requirement 或未归属的 behavior group；因此本次不更改既有 ID 或分组。复核中确认全部 15 项要求仍为 `inferred` 或 `open`，没有任何项因上游生成前源码或本轮纠偏升级为 `confirmed`。`OPEN-01` 至 `OPEN-08` 仍须由对应合同、生产者/消费者说明或寄存器资料关闭；在取得独立依据前，本规格不能作为硬件正确性验收结论。本次纠偏未构建或运行 DUT，运行证据与残余见 `ut_project/docs/reviews/reri_error_adapter-stage-evidence.md`。
