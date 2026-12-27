# reri_error_adapter 验证规格

## public-9b0eeb0a5 · DefaultConfig

`TLRERIErrorAdapter` · [来源和运行证据](../../../manifest/reri_error_adapter.json)

本项独立绑定当前的 TLRERIErrorAdapter。BEU 与 RERI 的接口、寄存器和错误源定义不同，不继承 BEU 验收结论。检查 TL 请求的首个响应和停顿保持，按输入历史预测槽位、控制字段、状态寄存器与中断。对尚未确认的地址拒绝、同拍竞争及未导出的路径保留合同缺口。

### 实测范围

独立构建后用种子 1 和 1 个 worker 运行全部 96 个节点，含环境自检。结果为 91 PASS、3 UNCERTAIN、2 FAIL。原始行命中 1836/1874（97.97%），功能覆盖率 94.2448%，零命中桶 50 个。非通过用例及覆盖缺口见来源清单，资产验收不等同于产品功能签核。

保留两个寄存器差异。Control 位 49 和 48 的读回差为 0x0003000000000000，Status 高 16 位在 CE 饱和历史中的差为 0xffff000000000000。待依据独立寄存器合同核查命令位读回、计数预装及溢出条件。未修改预期来迎合实测值。

## 原工程合同与历史边界（task-000057）

旧基线的路径、端口与结论仅适用于记录版本。当前行为及变化以上文为准。

## 范围、来源与依据边界

本规格针对固定快照 `public-9b0eeb0a5`、`DefaultConfig` 下的 `l2/reri_error_adapter` 顶层 `TLRERIErrorAdapter`，与 `ut_project/docs/spec/design/reri_error_adapter.md` 的 6 个 behavior group、15 个 requirements 和 15 个 checkpoints 一一承接。验证范围仅覆盖本 DUT 的端口事务、CSR 状态、错误记录、通知输出和复位响应；上游错误生产者、TL 互连、系统地址生成、中断控制器以及软件驱动流程均由各自责任层承接，不把整机行为当成本层观察。

`UTProject(action="inspect")` 返回 `document_mode=derive` 且 `documents={}`；当前没有独立需求、TileLink 协议、寄存器手册或上游生产者合同。`operator_inputs/reri-9b0/` 与 `operator_inputs/reri-upstream-contract-20261227/` 仅用于核对同一冻结提交的实现待办、当前配置不可达机制和叶层观察边界，不升级为独立需求合同。设计规格中的功能语义全部为 `inferred` 或 `open`，RTL 只证明物理驱动关系、位宽和候选状态更新，不能作为独立正确性 oracle。本规格因此把“输入历史可独立计算的部分”和“依赖外部合同的候选刻画”分开：后者在矩阵中保持 `gap`，即使后续候选用例运行通过，也不能据此升级为 `confirmed` 或宣称硬件验收通过。

| 行为族 | 来源与本层责任 | 可观察对象 | 当前 oracle 状态 | 主要未决范围 |
|---|---|---|---|---|
| `G-TL-INTERFACE` | `inputs/rtl/TLRERIErrorAdapter.sv`；本层只观察 A/D 端口事务、组合响应和接受沿写入 | `auto_in_a_*`、`auto_in_d_*`、被选中 CSR | 握手历史和字节合并可独立建模；TL 时序与非法请求合同缺失 | `OPEN-01`、`OPEN-05` |
| `G-ERR-EVENT` | `inputs/rtl/RERIErrorAdapter.sv`、`ErrorRecordInfo*.sv`；本层观察 4 路输入事件到 8 个记录槽的候选映射 | 8 槽 Status、AddressInfo、Timestamp、CEC/CECO、两路中断 | 输入事件历史和饱和计数数学可独立建模；拓扑、severity、覆盖和同拍优先级未确认；当前 `DefaultConfig` 的 L2 固定 `dataError`，slot 5 保留为普通零命中 gap | `OPEN-02`、`OPEN-03`、`OPEN-04` |
| `G-RECORD-CSR` | `ErrorRecordInterface.sv`、`ErrorRecordHead.sv`、记录变体及 CSR 子模块；本层观察候选地址译码、字段和注入 | `auto_in_d_bits_data`、目标 CSR、后续读回、边带状态 | 地址表和字段权限无独立手册，只能做候选刻画 | `OPEN-03`、`OPEN-05` |
| `G-NOTIFY` | `RERIErrorAdapter.sv`、`ErrorRecordInterface.sv`；本层观察两路电平候选输出 | `io_nmi`、`io_extern_interrupt` 与相关 Status/Control | 无中断消费者合同，不能确认脉冲/电平、确认和清除协议 | `OPEN-06` |
| `G-RESET` | `ErrorRecordInterface.sv`、`TLRERIErrorAdapter.sv`；本层观察异步复位后的公开状态和恢复请求 | 全部公开输出、CSR、两路中断 | 平台复位域和在途取消合同缺失 | `OPEN-07` |
| `G-ACCESS-BOUNDARY` | `TLRERIErrorAdapter.sv`；本层观察地址裁剪、保留偏移、非法 opcode 和 mask=0 的候选结果 | D 字段、目标 CSR 副作用、非目标状态 | 系统地址窗口、对齐和保留访问策略缺失；本叶正常 D 响应无法观察 error response，但保留普通 bin | `OPEN-01`、`OPEN-05` |

## 硬件事务与采样约定

- **时钟和复位**：所有状态寄存器在 `clock` 上升沿采样；当前候选 RTL 使用高有效异步 `reset`。复位合同尚未确认，因此复位场景同时记录复位前、异步置位后、时钟沿处和释放后的输出，不把“观察到清零”直接当作架构正确性证明。
- **TL A 生产者和 D 消费者**：外部 TL A 生产者驱动 `auto_in_a_valid`、`auto_in_a_bits_opcode/size/source/address/mask/data`；外部 D 消费者驱动 `auto_in_d_ready`。请求接受定义为 `auto_in_a_valid && auto_in_a_ready`，响应完成定义为 `auto_in_d_valid && auto_in_d_ready`。当前候选关系为 `auto_in_a_ready=auto_in_d_ready`、`auto_in_d_valid=auto_in_a_valid`，D 字段在组合稳定窗由 A 输入和当前 CSR 状态产生，写入在同时满足 valid/ready 的上升沿提交。由于没有 TL 合同，背压期间 producer 是否保持、D 是否必须保持以及非法 opcode 的响应均保持未证明。
- **CSR 读和写**：读请求的 D 数据是候选组合读值；写请求在被接受的上升沿更新目标字段，写完成后的读回必须作为新的请求发出，不用同一拍的旧读值自证写入结果。字节 mask 的独立期望来自写前 64 bit 快照、`auto_in_a_bits_mask` 和 `auto_in_a_bits_data`，并同时读取所有非目标槽确认无越界副作用。
- **错误事件生产者**：外部错误生产者直接驱动 `io_errors_source_N_valid`、`bits_errorPaddr`、`bits_severity`，存在时还包括 `bits_errorSource`；错误事件没有 ready/ack。场景把单周期脉冲定义为仅在目标上升沿置高 `valid`，把持续 valid 定义为跨多个上升沿保持高电平，两者必须分开记录，直到上游合同确认事件生命周期。事件完成只能由后续 CSR 读回和中断输出观察，不能从无 ready 推断事件已被接受。
- **中断输出**：`io_nmi` 和 `io_extern_interrupt` 当前为无握手的候选组合聚合输出，状态变化后可在同一时钟沿后的组合稳定窗观察；它们不是可由本层确认的握手事件。多槽共存、Control 选择变化、Status 清除和复位分别形成独立历史。
- **地址与身份**：TL 地址为 30 bit 字节地址；候选实现使用 `[11:10]` 选择窗口、`[9:3]` 选择字索引，并忽略 `[29:12]` 与 `[2:0]`。`auto_in_a_bits_source` 是本层 D 响应的透传身份，错误事件的 `errorSource` 和物理槽号是另一套身份，二者不能互相替代。完整地址窗口和对齐规则缺失时，非规范地址只作为待确认的候选探针，不作为已确认合法功能激励。
- **记录槽和状态历史**：8 个物理槽的候选基址依次为 `0x40`、`0x80`、`0xC0`、`0x100`、`0x140`、`0x180`、`0x1C0`、`0x200`，每个槽有 `+0x00/+0x08/+0x10/+0x18/+0x20/+0x28` 六个偏移。每次事件后必须同时观察目标槽、其他槽、head valid bitmap 和两路中断，不能只看目标寄存器。

## 行为等价类与结果域

场景按“事务类别、合法历史、响应结果域”划分，不按测试 API 名划分。当前结果域包括：候选正常完成、候选过滤/负对照、状态历史边界、合同缺失的保留或非法响应、以及明确由上层承接的出域行为。所有 YAML 矩阵项只使用 `planned`、`gap`、`na`、`out-of-domain`；`planned` 表示待实现和待执行的验证计划，不表示任何用例已经运行或通过。

| 维度 | 等价类 | 合并或拆分依据 | 代表性边界 |
|---|---|---|---|
| TL 握手 | `(a_valid,d_ready)=(0,0)/(0,1)/(1,0)/(1,1)`、连续请求 | 接受条件和 D 配对不同；同拍关系不等于背压稳定 | 背压多拍、请求撤销、连续不同 source/size |
| TL opcode/地址 | 读 `opcode=4`、非读 opcode、head 三地址、8 槽六偏移、保留偏移、窗口外 | 地址和 opcode 改变目标或响应域，不能因读值相同合并 | 0x18..0x38、0x58/0x60、窗口 `[11:10]` 0..3、mask=0 |
| TL 写 mask | 0x00、0x01、0x80、0xFF、0x55、0xAA、单字节和全字节 | 字节独立性允许定向代表而非穷举 256 个 mask | 未选字节保持、非目标槽保持、接受与未接受 |
| 错误来源 | source0..3、存在时的 `errorSource=0/1`、slot 5 | 拓扑身份和缺失硬件通道是不同结果域 | 单路逐源、slot5、source2 无 errorSource |
| severity 与使能 | 0、1、2、3，Control 使能开/关 | 0 为候选无事件；1/2/3 为候选 CE/UED/UEC，语义仍需合同 | 零值、禁用、同槽升级/降级、重复同级 |
| 状态历史 | 空槽、CE、UED、UEC、已有有效记录、计数边界 | 覆盖、优先级和计数依赖历史，不能只用空槽样本 | 空/满、CE→UED→UEC、0xFFFE→0xFFFF、清除 |
| CSR 字段 | Control、Status、AddressInfo、Timestamp、EID、保留位 | 各字段权限和边带副作用不同；字段位图缺失时保留 gap | 全零、全一、walking one、V=0/V=1、W1C 序列 |
| 通知和复位 | CE/UED/UEC 聚合、多槽共存、选择位变化、清除、空闲/在途复位 | 电平保持、清除和取消是不同历史 | 两路中断同时采样、复位异步沿、释放后首个请求 |
| 出域 | 上游事件来源归因、TL 互连仲裁、中断控制器确认 | 本 DUT 没有对应端口或观察点 | 只记录承接方，不伪装成本层 PASS |

## 类 × 结果域矩阵

下表是 YAML `behavior_matrix` 的阅读摘要；逐项状态以 YAML 为准。矩阵不填 `pass` 或 `fail`，因为本阶段没有编写或运行用例。

| 行为族 | 正常完成计划 | 历史/边界计划 | 合同缺失或负对照 | 出域或 `na` |
|---|---|---|---|---|
| TL 通道 | `S-TL-HANDSHAKE`、`S-TL-BACKPRESSURE` 的接受与配对计划 | 连续请求、背压保持、撤销后的无副作用计划 | 背压稳定和非法请求保持 `gap` | 互连仲裁出域；错误事件无 TL 握手为 `na` |
| TL 译码/写 | `S-TL-READ-MAP`、`S-TL-WRITE-MASK` 的候选映射与字节合并计划 | `S-TL-WRITE-NOACCEPT` 的接受边界计划 | 寄存器常量、非法 opcode、保留字段和软硬件同拍保持 `gap` | 上游地址生成出域 |
| 错误使能/路由 | `S-ERR-FILTER`、`S-ERR-ROUTE-SINGLE` 的单源候选计划 | `S-ERR-PULSE-HOLD`、`S-ERR-ROUTE-MULTI` 的多拍/并发保持 `gap` | severity 枚举、slot5、source2 拓扑保持 `gap` | 上游来源归因出域；TL 响应不适用 |
| 错误优先级/计数 | `S-ERR-SEVERITY`、`S-ERR-CE-COUNT` 的候选历史和饱和算术计划 | CE/UED/UEC 转换、0xFFFF 边界计划 | 同拍软硬件竞争、使能/清除/预装权限保持 `gap` | 非本层错误产生过程出域 |
| CSR | `S-CSR-READ-MAP`、`S-CSR-WRITE-MAP`、三组字段场景和 `S-CSR-EID` 的候选观察计划 | V=0/V=1、mask、EID 递减计划 | 字段权限、W1C、注入完成和 EID 竞争保持 `gap` | 软件上层恢复流程出域 |
| 通知 | `S-IRQ-AGGREGATE`、`S-IRQ-CLEAR` 的候选电平计划 | 多槽共存、选择位变化、清除和复位计划 | 脉冲/电平、确认、优先级保持 `gap` | 中断控制器 ack 不适用 |
| 复位/访问边界 | `S-RESET-STATE`、`S-ADDR-CANONICAL` 的候选恢复与规范地址计划 | 规范窗口边界计划 | 在途取消、高位/低位别名、保留访问和 mask=0 保持 `gap` | 平台复位域和系统地址生成出域 |

## 独立 oracle 与区分性负对照

| 规则 | 独立来源或可独立计算的判据 | 适用范围 | 必须能区分的错误算法/负对照 | 当前缺口 |
|---|---|---|---|---|
| TL 接受与配对 | 外部 A/D 生产者历史、valid/ready 布尔关系和每拍接受计数 | 只判断本拍是否接受、是否出现 D 配对；不把同拍组合关系本身当作 TL 合同 | 未接受请求也写 CSR；一个接受请求产生零个或多个 D；把背压误记为接受 | TL 背压和撤销合同 `OPEN-01` |
| 字节写合并 | 写前 64 bit 快照、mask 与 writeData 的逐字节数学合并 | 已确认目标地址和字段许可后的字节保持/覆盖 | 忽略 mask 整字覆盖；把未选字节清零；写错槽 | 字段权限和同拍事件 `OPEN-03` |
| 错误过滤 | 事件输入历史与有效/严重度/使能布尔谓词 | 过滤和零副作用；severity 编码本身仍需合同 | severity=0 或禁用仍记录；所有非零值等价；非目标槽被写 | 生产者有效规则 `OPEN-02` |
| 路由 | 独立的来源到物理槽表；slot5 单独列出 | 单源映射和所有非目标槽检查 | source2 误写 slot5；交换 errorSource 两值；只检查目标槽 | 拓扑合同 `OPEN-02/04` |
| 严重度历史 | 输入事件序列和独立优先级/覆盖不变量 | 仅作为候选刻画；合同未确认前不能把候选排序当正确 | CE 覆盖 UEC；低严重度覆盖旧地址；同一历史模型与 RTL 同源 | 优先级合同 `OPEN-02/03` |
| CE 饱和计数 | 独立 16 bit 饱和计数器数学和事件类别序列 | CE 递增、非 CE 保持、0xFFFF 饱和和溢出标志的算术部分 | UED 也递增；0xFFFF 回绕为 0；忽略使能；溢出标志自清 | 使能、清除和预装语义 `OPEN-03` |
| CSR 地址和字段 | 若提供独立寄存器手册，按地址表和字段权限逐位比较 | 当前只能用候选表做刻画，不作为确认的正确性判据 | 错地址命中、保留位可写、W1C 当作普通写、V=1 仍允许直接字段写 | 寄存器手册 `OPEN-03/05` |
| EID 注入 | 独立注入命令序列和完成不变量；当前缺失 | 只能记录候选装载、递减、完成边带，不能声称注入正确 | 把任何 EID 当作完成；不递减；完成时覆盖已有记录；Control 写与递减同拍误判 | 注入合同 `OPEN-03` |
| 中断聚合 | 各槽 Status/Control 的候选布尔函数；未来以中断合同确认电平/清除 | 两路输出同时采样、保持和撤销；不把无握手当已确认 | UEC 只报外部中断；CE 漏报；清除后仍保持；多槽只检查一个槽 | 中断协议 `OPEN-06` |
| 复位 | 复位前后快照和平台合同；当前复位值只是候选表 | 复位期间和释放后全部公开状态，不用旧状态泄漏掩盖 | 只清目标槽；忽略 Control ELSE；释放后沿用旧计数；组合 D 被误判为已取消 | 平台复位合同 `OPEN-07` |
| 地址边界 | 独立地址窗口/对齐/错误响应合同；当前缺失 | 规范地址可做候选控制，非规范别名和保留访问保持 gap | 高位裁剪当作合法别名；低位忽略当作对齐；保留地址无错误却直接判通过 | 总线合同 `OPEN-01/05` |

以上负对照是后续 checker/model 必须能区分的算法或观察控制，不在本阶段运行，也不构成本阶段结果。对 `S-CSR-*`、`S-ERR-*` 和 `S-RESET-*` 场景，后续实现必须保留“候选刻画”和“合同确认”两个标签，不能用自洽仿真消除同源 oracle 风险。

## 定向抽样与大空间处置

- **TL 通道**：先穷举四组 `(a_valid,d_ready)` 和一次连续请求，再补背压保持/释放；不对全部 A 字段组合做笛卡尔积，因为 D 的 size/source 透传和接受条件可以独立检查。
- **地址空间**：覆盖 head 三个地址、8 槽各六个偏移、相邻地址、`0x18..0x38`、`0x58/0x60`、窗口选择 `[11:10]=0..3` 和 mask=0；不遍历 30 bit 全空间。高位和低位非规范地址在合同确认前只登记为 deferred 探针。
- **写 mask**：使用 0x00、0x01、0x80、0xFF、0x55、0xAA 与单字节 mask，覆盖每个字节的选中/未选中和交替模式；不穷举 256 个 mask，若后续随机补充必须由独立字节模型判定。
- **错误事件**：逐源覆盖 `errorSource`、severity 0/1/2/3、slot 0..7 和 slot5；多源同拍只在生产者合同确认并发合法后执行，不把任意并发当作合法反例。
- **状态历史**：用空槽、CE、UED、UEC、同级重复、升级、降级、CE 与 UEC 交替、0xFFFE/0xFFFF 边界、清除和复位组成有向历史；不以空槽单例替代历史义务。
- **CSR 字段**：用全零、全一、walking one、保留位、V=0/V=1 和事件穿插覆盖字段权限；64 bit 全空间不做穷举，未确认位图保持 gap。
- **通知和复位**：每个严重度类别、多槽共存、Control 选择变化、Status 清除、空闲/背压/同拍事件复位分别记录，输出两路中断与 CSR 同拍采样。

## 未证明范围、OPEN 与关闭条件

| OPEN | 影响的场景/结果域 | 当前处置 | 关闭所需材料与责任方 |
|---|---|---|---|
| `OPEN-01` | `S-TL-HANDSHAKE`、`S-TL-BACKPRESSURE`、`S-TL-READ-MAP`、`S-TL-WRITE-MASK`、`S-RESERVED-ACCESS` 的 TL 结果域 | 接受/配对和字节合并在可独立计算处标 `planned`；背压、非法 opcode 和错误响应保持 `gap` | TL 协议/包装器合同；集成或总线负责人确认合法编码、同拍时序、背压保持和错误响应 |
| `OPEN-02` | `S-ERR-FILTER`、`S-ERR-PULSE-HOLD`、`S-ERR-ROUTE-SINGLE/MULTI`、`S-ERR-SEVERITY`、`S-ERR-SW-HW-RACE`、`S-ERR-CE-COUNT` | 单源候选刻画标 `planned`；severity/并发/事件生命周期保持 `gap` | 上游错误生产者合同；确认 severity、valid 脉冲/保持、errorSource、同拍合法集和路由 |
| `OPEN-03` | 全部 `S-CSR-*`、错误状态字段、EID、计数和复位初态 | 字段/注入只做候选刻画；字段权限、清除、完成和竞争保持 `gap` | 寄存器手册和软件访问序列；RERI 负责人确认位图、W1C、EID 和软硬件优先级 |
| `OPEN-04` | `S-ERR-ROUTE-SINGLE`、`S-ERR-ROUTE-MULTI` 的 slot5 与 source2 结果域 | slot5 缺失和 source2 无 `errorSource` 明确记为 `gap`，不以其它槽通过替代 | 生成前 RERI 配置和消费者说明；确认 slot5 是保留槽还是接线缺口 |
| `OPEN-05` | `S-TL-READ-MAP`、`S-ADDR-CANONICAL`、`S-ADDR-ALIAS`、`S-RESERVED-ACCESS` | 规范对齐地址做候选控制；高位/低位别名和保留访问 deferred | 系统地址窗口、对齐、别名和保留策略；总线/集成负责人确认 |
| `OPEN-06` | `S-IRQ-AGGREGATE`、`S-IRQ-CLEAR` | 两路候选电平聚合和清除观察标 `planned`；脉冲/确认/优先级保持 `gap` | 中断控制器/软件合同；确认输出类型、确认、保持、合并和清除 |
| `OPEN-07` | `S-RESET-STATE`、`S-RESET-CANCEL` | 复位后公开状态做候选观察；在途请求/事件取消保持 `gap` 并 deferred | 平台复位域合同；确认异步/同步、极性和在途取消 |
| `OPEN-08` | 全部结果域 | 全部来源保持 `inferred/open`，不以 RTL 或本轮自写规格提升为 `confirmed` | 独立需求/协议/寄存器资料；验证负责人建立独立 oracle 后再关闭 |

## 基础事务 API 合同与当前边界

当前阶段提供稳定的事务 API，但仍不把尚未执行的功能场景写成 PASS。`transactions.py` 只接纳本验证所需的最小正常域：TL 的七个字段必须显式提供，未知字段、缺失字段、非整数、位宽或范围错误在构造边界拒绝；opcode 限于候选写 `0` 与读 `4`；地址保持 `[29:12]=0`、`[2:0]=0` 的规范对齐，`[11:10]` 仍交由候选窗口译码；读请求固定 `mask=0xFF`、`data=0`，写请求允许任意 8 bit mask；`size` 按 2 bit 端口范围作候选透传，合法 TileLink size 合同仍为 `OPEN-01`。其他 opcode、非规范地址、mask=0 读、保留偏移、窗口外别名和未匹配访问均属于 `OPEN-01/05` 的显式探针范围，不能冒充正常合法事务。`ErrorEvent` 要求 paddr、severity 与来源身份显式合法，source 2 禁止提供不存在的 `errorSource`。

TL API 分开记录四个阶段：`offer` 是驱动完整 A 字段与 D-ready；`accepted` 定义为 `a_valid && a_ready`；`response_observed` 定义为 `d_valid`，即使 D 尚未完成也可观察响应；`completed` 定义为 `d_valid && d_ready`。只有 `completed` 清偿已接受请求的完成义务；背压但未接受的 offer 不形成完成债务，已接受但未完成的请求必须由 `finish` 拒绝退出，不能自动补响应、复位或增加隐藏 Execution step。独立性质 oracle 从请求推导候选 D opcode（读 1、写 0）、size/source 透传以及 `a_ready=d_ready` 候选关系；CSR 数据必须由测试或后续模型显式提供 `TlExpectedResponse.data`，不得从 actual 反推。`OPEN-01/05` 关闭前，上述关系只构成候选性质，不是已确认 TileLink 正确性。本阶段仅运行接口合法性、正反控制与完成边界的局部自检；基础事务 API 功能用例位于 `ut_project/tests/test_basic_api.py`，把 `S-TL-HANDSHAKE` 关联到 `R-TL-CHANNEL`/`C-TL-CHANNEL`，把 `S-TL-WRITE-MASK` 与 `S-TL-WRITE-NOACCEPT` 关联到 `R-TL-WRITE`/`C-TL-WRITE`，并以隔离参考模型提供 expected。这些用例只验证最小规范读写、首个响应、背压未接受零副作用和有界完成，不替代后续场景模板与全面验证；其余未执行场景和 `OPEN-01/05` 合同缺口保持 open。任何实际失败保留真实 FAIL/ERROR，必验场景和 OPEN 未关闭前结论保持 INCOMPLETE/OPEN。

## 独立参考模型与性质 oracle

当前实现位于 `ut_project/model.py` 与 `ut_project/checker.py`，适用于固定快照 `public-9b0eeb0a5`、`DefaultConfig` 的 `TLRERIErrorAdapter`，不继承其他 DUT 或旧版 BusErrorUnit 的结论。模型按一个 `clock` 上升沿推进：每个 TL 事务单位为一次完整 A offer 与一个 D-ready，错误事件单位为每个 source 的单拍显式脉冲；CSR 状态按 64 bit 字和 8 bit 字节 mask 记录，8 个记录槽分别保存 Control、Status、AddressInfo、Timestamp 与 EID 历史。`auto_in_a_bits_source` 是 TL 响应身份，`errorSource` 与物理槽号是另一套事件身份，模型不互相替代。

模型输出只由计划输入和历史状态生成，不读取 live DUT 输出：`ReriErrorAdapterReferenceModel.step` 返回 A-ready、D-valid、响应 opcode/size/source/data、两路中断和更新后的 8 槽状态；`ReriErrorAdapterModelChecker` 先核对捕获输入与计划请求/事件一致，再用独立预测比较同拍快照，后续 CSR 读回通过 `check_read` 对同一模型历史核对。模型的同拍 D data 按监视器采样相位从上升沿提交后的 `state_after` 计算，因此 accepted write 返回合并后的目标读值；背压未接受请求的 D data 语义仍属 `OPEN-01`，不作为数据 oracle。根 `conftest.py` 注册函数级 `reference_model` 与 `model_checker` fixture，二者不依赖 `native_dut` 或 `env`，每个用例获得独立状态；新增自检显式验证 checker 共享同一隔离模型且前一用例的状态变更不会泄漏到下一用例。每条规则在 `MODEL_CLAIMS` 中标明依据：字节 mask 合并是独立算术；CE 饱和计数、TL 接受/响应身份和复位状态属于 `inferred_requirement`；地址常量/别名、路由、严重度覆盖、中断聚合和 EID 完成属于 `open_candidate`。模型不把任何 RTL 派生候选提升为 `confirmed`。

`tests/test_reference_model_selftest.py` 使用 `selftest` 与 `modelcheck` 标记，覆盖固定样本、合法正对照、单字段错误对照、字节 mask 固定答案、事件过滤/路由/严重度历史、0xFFFE→0xFFFF→0xFFFF 饱和、错误回绕算法拒绝、中断聚合以及模型 checker 的响应/输入/读回负对照。复位与在途请求/事件并发（`OPEN-07`）及同拍接受写与硬件事件竞争（`OPEN-02/03/12`）由模型显式抛出 `ModelSemanticsOpen`，不猜测结果。模型自检只证明模型与 checker 的区分能力，不代表任何真实 DUT 功能场景或硬件验收已经通过；上述 OPEN 项仍按本文件后文的 gap/deferred 状态保留。

```yaml
kind: verification
dut: reri_error_adapter
behavior_matrix:
- scenario: S-TL-HANDSHAKE
  outcome: 同拍 A/D 接受与读/写配对
  status: planned
- scenario: S-TL-HANDSHAKE
  outcome: 背压或撤销时 D 稳定性和重放语义
  status: gap
  reason: OPEN-01 缺少 TL 协议，无法确认 producer 撤销/保持和同拍组合响应在背压下的合法语义。
- scenario: S-TL-HANDSHAKE
  outcome: TL 上游仲裁与整机顺序
  status: out-of-domain
  reason: 由外部 TL 生产者/互连承接，本层只观察端口事务。
- scenario: S-TL-HANDSHAKE
  outcome: 错误事件到 TL D 的握手响应
  status: na
  reason: 错误事件没有 ready/ack，也不生成 TL D 响应，不能把两类事务合并。
- scenario: S-TL-BACKPRESSURE
  outcome: d_ready=0 保持期间无请求接受和 CSR 副作用
  status: planned
- scenario: S-TL-BACKPRESSURE
  outcome: 背压释放后的响应稳定、撤销和重复语义
  status: gap
  reason: OPEN-01 未确认背压保持、请求撤销和同拍响应稳定性。
- scenario: S-TL-READ-MAP
  outcome: head、8 槽和候选偏移的规范读遍历
  status: planned
- scenario: S-TL-READ-MAP
  outcome: 寄存器常量、保留偏移、未映射地址和错误响应
  status: gap
  reason: OPEN-03/05 缺少独立寄存器 map 和错误响应合同，候选零值不能作为 confirmed。
- scenario: S-TL-READ-MAP
  outcome: 上游 TL 地址生成与事务排序
  status: out-of-domain
  reason: 地址生成和事务排序由外部互连/生产者承接。
- scenario: S-TL-WRITE-MASK
  outcome: 字节 mask 合并与未选字节/非目标槽保持
  status: planned
- scenario: S-TL-WRITE-MASK
  outcome: 字段权限、保留位和同拍硬件写入优先级
  status: gap
  reason: OPEN-02/03 未确认字段写许可、保留位及软硬件同拍优先级。
- scenario: S-TL-WRITE-NOACCEPT
  outcome: 未接受写请求零副作用与接受沿单次提交
  status: planned
- scenario: S-TL-WRITE-NOACCEPT
  outcome: 非标准 opcode 的合法性和响应域
  status: gap
  reason: OPEN-01 未定义合法 opcode 集合和非法写响应。
- scenario: S-ERR-FILTER
  outcome: valid、severity=0 与使能开关的单源过滤和零副作用
  status: planned
- scenario: S-ERR-FILTER
  outcome: severity 枚举、使能位和 valid 生命周期合同
  status: gap
  reason: OPEN-02/03 缺少生产者与寄存器合同，不能确认编码和 valid 规则。
- scenario: S-ERR-FILTER
  outcome: 上游错误产生、来源归因和错误发现
  status: out-of-domain
  reason: 上游错误生成和物理来源归因不在本层端口责任内。
- scenario: S-ERR-FILTER
  outcome: 错误事件对 TL A/D 的握手响应
  status: na
  reason: 错误事件没有 ready，TL A/D 仅服务 CSR 访问。
- scenario: S-ERR-PULSE-HOLD
  outcome: valid 持续多拍与交替脉冲的事件计数和完成语义
  status: gap
  reason: OPEN-02 未定义 valid 脉冲/保持和重发是否表示独立事件。
- scenario: S-ERR-ROUTE-SINGLE
  outcome: source0..3 到候选槽的单源路由刻画
  status: planned
- scenario: S-ERR-ROUTE-SINGLE
  outcome: slot5 无硬件通道与 source2 无 errorSource 的拓扑正确性
  status: gap
  reason: OPEN-04 未确认 slot5 是保留槽还是接线缺口，也未确认 source2 的路由域。
- scenario: S-ERR-ROUTE-SINGLE
  outcome: 错误事件在上游的物理来源归因
  status: out-of-domain
  reason: 本层只观察 errorSource/物理槽映射，不能证明上游来源身份。
- scenario: S-ERR-ROUTE-MULTI
  outcome: 多源同拍路由、冲突和丢失语义
  status: gap
  reason: OPEN-02 未确认多源同拍合法性及同槽碰撞规则。
- scenario: S-ERR-SEVERITY
  outcome: CE/UED/UEC 顺序历史下的候选优先级与覆盖刻画
  status: planned
- scenario: S-ERR-SEVERITY
  outcome: severity 优先级、Address/Timestamp 覆盖和 MO 合同
  status: gap
  reason: OPEN-02/03 未提供独立优先级、覆盖和 MO 语义。
- scenario: S-ERR-SW-HW-RACE
  outcome: 同拍 TL 软件写与硬件事件的最终状态和通知
  status: gap
  reason: OPEN-02/03/12 未确认同拍竞争合法性和优先级。
- scenario: S-ERR-CE-COUNT
  outcome: CE 递增、非 CE 保持和饱和算术
  status: planned
- scenario: S-ERR-CE-COUNT
  outcome: 使能、清除、CECO 和合法预装路径合同
  status: gap
  reason: OPEN-03 未确认 CECE、清除、CECO 置位/清除和软件预装权限。
- scenario: S-CSR-READ-MAP
  outcome: head 与 8 槽六偏移的候选读地址遍历
  status: planned
- scenario: S-CSR-READ-MAP
  outcome: 固定常量、保留偏移和未映射读值合同
  status: gap
  reason: OPEN-03/05 缺少独立寄存器 map 和保留访问规则。
- scenario: S-CSR-WRITE-MAP
  outcome: 记录槽可写偏移的候选写回读和非目标隔离
  status: planned
- scenario: S-CSR-WRITE-MAP
  outcome: head 写、+0x18/+0x20 与保留访问权限
  status: gap
  reason: OPEN-03/05 未确认 head/保留偏移的写许可和副作用。
- scenario: S-CSR-CONTROL
  outcome: Control 候选位图、mask 和复位初态刻画
  status: planned
- scenario: S-CSR-CONTROL
  outcome: Control 字段权限、保留位与边带副作用合同
  status: gap
  reason: OPEN-03 缺少独立 Control 位图和权限合同。
- scenario: S-CSR-STATUS
  outcome: V=0/V=1 下 Status 直接写候选刻画
  status: planned
- scenario: S-CSR-STATUS
  outcome: W1C、保留位、清除和事件穿插合同
  status: gap
  reason: OPEN-03 未提供 Status 字段权限、W1C 和事件清除优先级。
- scenario: S-CSR-ADDR-TIME
  outcome: V=0/V=1 下 AddressInfo/Timestamp 写与读回候选刻画
  status: planned
- scenario: S-CSR-ADDR-TIME
  outcome: 地址/时间单位、写许可和硬件覆盖合同
  status: gap
  reason: OPEN-03 未确认地址单位、时间粒度和硬件覆盖语义。
- scenario: S-CSR-EID
  outcome: EID 装载、递减、完成和边带候选刻画
  status: planned
- scenario: S-CSR-EID
  outcome: 注入命令、完成条件、状态含义和清除合同
  status: gap
  reason: OPEN-03 缺少独立注入手册和完成序列。
- scenario: S-CSR-EID-RACE
  outcome: EID 完成与 Control/Status/事件同拍竞争
  status: gap
  reason: OPEN-03/12 未定义 EID 完成与软件写/硬件事件的同拍优先级。
- scenario: S-IRQ-AGGREGATE
  outcome: CE/UED/UEC 单槽及多槽候选聚合和保持
  status: planned
- scenario: S-IRQ-AGGREGATE
  outcome: 中断脉冲/电平、确认、合并和优先级合同
  status: gap
  reason: OPEN-06 缺少中断消费者合同，不能确认电平/脉冲和确认语义。
- scenario: S-IRQ-AGGREGATE
  outcome: 中断控制器 ack 与软件处理
  status: na
  reason: DUT 没有中断 ack 端口，消费者处理由上层承接。
- scenario: S-IRQ-CLEAR
  outcome: Control 选择变化、Status 清除和复位后的候选撤销
  status: planned
- scenario: S-IRQ-CLEAR
  outcome: 中断清除与确认时序合同
  status: gap
  reason: OPEN-06 未确认清除与确认时序及保持要求。
- scenario: S-RESET-STATE
  outcome: 异步复位清零、Control ELSE=1 与释放后首个访问候选观察
  status: planned
- scenario: S-RESET-STATE
  outcome: 平台复位极性、释放同步和初态字段合同
  status: gap
  reason: OPEN-07/03 未确认复位域和初态字段合同。
- scenario: S-RESET-CANCEL
  outcome: 空闲/背压/接受沿请求与错误事件并发复位的取消语义
  status: gap
  reason: OPEN-07 未定义在途请求和错误事件在复位期间的取消与恢复语义。
- scenario: S-ADDR-CANONICAL
  outcome: 规范对齐地址和窗口边界的候选译码
  status: planned
- scenario: S-ADDR-CANONICAL
  outcome: 合法地址窗口、对齐和错误响应合同
  status: gap
  reason: OPEN-05 缺少地址窗口、对齐和错误响应合同。
- scenario: S-ADDR-CANONICAL
  outcome: 系统地址生成与上游地址转换
  status: out-of-domain
  reason: 地址生成/转换由外部系统总线或互连承接。
- scenario: S-ADDR-ALIAS
  outcome: 高位 [29:12] 与低位 [2:0] 变化时的别名合法性
  status: gap
  reason: OPEN-05 未确认地址合法域和别名策略，不能把候选裁剪当合法行为。
- scenario: S-RESERVED-ACCESS
  outcome: 保留偏移、窗口外、非法 opcode 和 mask=0 的响应域
  status: gap
  reason: OPEN-01/05 缺少保留访问、非法请求和 mask=0 的错误响应合同。
- scenario: S-RESERVED-ACCESS
  outcome: 保留/非法访问的写副作用禁止义务
  status: gap
  reason: OPEN-01/05 未确认这些访问是否必须拒绝以及写副作用禁止的判据。
scenarios:
- id: S-TL-HANDSHAKE
  requirement: R-TL-CHANNEL
  stimulus: 复位释放后，外部 TL A 生产者在 clock 上升沿前驱动 auto_in_a_valid 与 auto_in_a_bits_opcode/size/source/address/mask/data，外部 D 消费者独立驱动
    auto_in_d_ready；定向覆盖 (a_valid,d_ready)=(0,0),(0,1),(1,0),(1,1)、读写 opcode 和连续两拍不同 source/size。在组合稳定窗与接受沿后同时采样 A/D 全字段和
    CSR 状态。
  expected: 候选关系为 auto_in_a_ready=auto_in_d_ready、auto_in_d_valid=auto_in_a_valid；opcode=4 读返回 d_opcode=1，其余候选返回 0，d_size/d_source
    镜像 A；仅 a_valid 且 d_ready 的上升沿提交写入，未接受请求不改变 CSR。
  oracle: 外部 A/D 生产者历史和 valid/ready 布尔关系可独立计算接受与配对；同拍组合、背压和非法 opcode 的协议正确性无独立 TL 合同，仅作 inferred 候选刻画。
  completion: 覆盖四组握手组合和连续请求，逐拍记录每个接受请求的唯一 D 观察、未接受请求零副作用和全部 D 字段；合同缺口保持 gap，不把无断言当 PASS。
  status: active
- id: S-TL-BACKPRESSURE
  requirement: R-TL-CHANNEL
  stimulus: 外部 TL A 生产者在 auto_in_d_ready=0 时保持 auto_in_a_valid 与完整 A 字段多拍，然后释放 d_ready；另在 a_valid=0,d_ready=1 时观察空闲拍。D 消费者逐拍采样
    auto_in_d_valid 与全部 D 字段，CSR 在所有边沿后读回。
  expected: 候选在 d_ready=0 时不形成接受也不提交写；释放后首个同时 valid/ready 的沿只形成一个同拍 D 响应。背压期间 producer 是否必须保持、D 是否必须稳定以及撤销后的重放规则未由合同确认。
  oracle: 接受历史和未接受零副作用不变量；TL 背压保持/撤销协议缺失，稳定性只作为候选观察。
  completion: 覆盖保持 0 到多拍、释放、空闲拍和撤销后的首个合法请求；接受前后逐字段比较，不能把无副作用单独当作背压协议通过。
  status: active
- id: S-TL-READ-MAP
  requirement: R-TL-DECODE
  stimulus: 在已知复位或写入前态后，外部 TL A 生产者以 opcode=4、d_ready=1 对 head 地址 0x00/0x08/0x10、8 个记录槽六个偏移、保留偏移 0x18..0x38、0x58/0x60 和窗口外字索引发规范读请求；D
    消费者采样同拍 opcode/size/source/data，随后再读全部槽确认无副作用。
  expected: 候选仅当 address[11:10]=0 时按 address[9:3] 选择 head/记录槽；映射地址返回对应 CSR 候选值，未匹配返回 64 位零候选，读写响应不改变 CSR。独立地址表和错误响应尚未确认。
  oracle: 候选地址表来自设计规格与 RTL，缺少独立寄存器/总线合同；用相邻映射和未映射地址作成对控制，不把候选零值当作已确认保留语义。
  completion: 遍历全部规范映射字和边界控制，逐拍比较 D 全字段及后续 CSR 无副作用；任何常量、保留偏移或错误响应差异保留为 gap。
  status: active
- id: S-TL-WRITE-MASK
  requirement: R-TL-WRITE
  stimulus: 先建立非零目标 CSR 快照，再由外部 TL A 生产者以非读 opcode、d_ready=1 向选定可写 CSR 写入数据，mask 依次取 0x00、0x01、0x80、0xFF、0x55、0xAA 和单字节类；D
    消费者采样 D，随后读回目标全部字节、其它偏移、全部其它槽和 head。
  expected: 候选按 auto_in_a_bits_mask[7:0] 将 writeData 对应字节与写前 64 bit 值合并；mask=0 不提交有效字节，未选字节和非目标 CSR 不变化，仅接受沿提交一次。字段权限、保留位和同拍硬件优先级尚待合同。
  oracle: 写前快照、mask 和 writeData 构成独立字节合并数学；目标字段许可与软硬件竞争缺少独立合同。
  completion: 每组 mask 在目标和非目标上完成写前、接受沿和写后读回三方比较；字节合并可形成 planned 证据，权限/保留位/竞争保持 gap。
  status: active
- id: S-TL-WRITE-NOACCEPT
  requirement: R-TL-WRITE
  stimulus: 外部 TL A 生产者对目标 CSR 驱动写请求，先在 a_valid=1,d_ready=0 保持多个上升沿，再在 a_valid=0,d_ready=1 保持空闲，最后令 a_valid=d_ready=1；D 消费者逐拍采样，目标和非目标
    CSR 在每个边沿后读回。
  expected: 候选仅在 a_valid 且 d_ready 的接受上升沿提交一次目标写；未接受周期不得产生 CSR 副作用或额外 D 配对。非读 opcode 的合法集合和非法 opcode 响应未知。
  oracle: 接受历史与未接受请求零副作用不变量；非法 opcode 合法性无 TL 合同。
  completion: 覆盖背压、空闲和首个接受沿，目标前后全量比较并检查非目标槽；非法 opcode 结果保留 gap。
  status: active
- id: S-ERR-FILTER
  requirement: R-ERR-ENABLE
  stimulus: 外部错误生产者对 source0 驱动 io_errors_source_0_valid=0/1、severity=0/1/2/3，并在目标槽 Control 候选事件使能开/关两种前态下各施加一个上升沿脉冲；在事件前、边沿后和下一拍读取全部
    8 槽 Status/AddressInfo/Timestamp/CEC 并采样两路中断。
  expected: 候选仅当 valid=1、severity 非零且目标槽对应事件使能允许时记录事件；severity=0 或禁用时目标和非目标槽均不变；错误事件没有 ready，完成由后续 CSR/中断观察。severity 枚举和 Control
    使能语义未独立确认。
  oracle: 输入事件历史与候选过滤谓词；严重度编码、使能位和 valid 生命周期无上游合同，只能作为候选刻画。
  completion: 覆盖有效/无效/禁用和四种 severity，逐次比较全部槽及中断；过滤零副作用可形成 planned 观察，合同语义保持 gap。
  status: active
- id: S-ERR-PULSE-HOLD
  requirement: R-ERR-ENABLE
  stimulus: 外部错误生产者对同一来源在同一 paddr/severity 下，分别施加单周期 valid 脉冲、交替 valid 脉冲和跨多个上升沿持续 valid=1；错误事件无 ready，逐边沿后读取全部槽、CEC/CECO
    与中断。
  expected: 当前候选会把每个 valid 高电平上升沿作为事件，但上游合同未定义单周期脉冲、持续电平或重发是否代表同一事件；不能在合同确认前确定事件计数和完成语义。
  oracle: 缺少独立生产者接口合同；RTL 候选不能证明事件生命周期。
  completion: 保持 deferred，直到上游确认 valid 脉冲/保持和重发规则；确认后按接受沿计数并逐次核对目标/非目标槽和中断。
  status: deferred
  reason: OPEN-02 未定义错误事件 valid 的脉冲/保持与重发语义，当前无法判断持续 valid 多拍是合法重复事件还是同一在途事件。
- id: S-ERR-ROUTE-SINGLE
  requirement: R-ERR-ROUTE
  stimulus: 复位并建立已知记录前态后，逐次只驱动一个错误来源：source0 errorSource=0/1、source1 errorSource=0/1、source2 固定输入、source3 errorSource=0/1；每个有效来源施加
    severity=1/2/3 的单上升沿事件，随后读取全部 8 槽 Status/AddressInfo/Timestamp/CEC 并采样两路中断。
  expected: 候选路由为 source0 errorSource=1/0 到槽 0/1，source1=1/0 到槽 2/3，source2 到槽 4，source3=0/1 到槽 6/7；槽 5 无硬件 valid/ce/ued/uec
    通道，非目标槽不变化。该拓扑尚未由生产者合同确认。
  oracle: 候选来源拓扑来自设计规格与 RTL；上游来源语义和 slot5 是否有意保留缺少独立依据。
  completion: 每个来源、errorSource 和 severity 至少一次，事件后同时检查全部槽和中断；候选路由可形成 planned 刻画，slot5/source2 拓扑保持 gap。
  status: active
- id: S-ERR-ROUTE-MULTI
  requirement: R-ERR-ROUTE
  stimulus: 仅在生产者合同确认多源同拍合法后，在同一 clock 上升沿驱动两个或多个来源，覆盖不同目标槽、相同目标槽和 source2 与其它来源组合；D 消费者读取全部槽、CEC/CECO 与两路中断。
  expected: 候选为各来源独立采样，但多源同拍是否允许、相同槽碰撞的优先级、丢失或合并结果均未确认；合同确认前不得执行或声明该激励合法。
  oracle: 无独立并发/路由合同，当前不能建立唯一 expected。
  completion: 保持 deferred；取得合法并发集合和碰撞规则后，再按单源历史与多源组合逐槽核对并保留原始失败。
  status: deferred
  reason: OPEN-02 未确认多源同拍是否合法以及同槽碰撞语义，不能把任意并发作为合法功能激励。
- id: S-ERR-SEVERITY
  requirement: R-ERR-PRIORITY
  stimulus: 选择 source0 到槽 0，先复位为空槽，再按 CE、同 severity CE、UED、降级 CE、UEC、降级 UED、再 CE 的顺序各施加单周期事件；在字段许可确认后穿插合法软件预置，每个边沿后读取 Status
    V/CE/UED/UEC/MO、AddressInfo、Timestamp、CEC/CECO 并采样两路中断。
  expected: 候选按 UEC>UED>CE 计算严重度；空槽记录首个事件，更严重的新事件允许覆盖 AddressInfo/Timestamp，较低或同级事件保留旧地址/时间并可能置 MO。该排序和覆盖规则仍为 inferred。
  oracle: 事件顺序历史与候选排序模型；独立优先级/覆盖/MO 合同缺失，不能把候选模型与 RTL 同答当作正确性。
  completion: 覆盖空槽、同级、升级、降级及全部严重度类别，逐次比较目标全部字段和非目标槽；候选刻画为 planned，合同语义保持 gap。
  status: active
- id: S-ERR-SW-HW-RACE
  requirement: R-ERR-PRIORITY
  stimulus: 在空槽、已有 CE/UED/UEC 槽及计数边界前态下，同一上升沿既驱动一个合法硬件事件又接受一次 TL 软件写，分别写 Control、Status、AddressInfo、Timestamp；随后读取全部槽、CEC/CECO
    和两路中断。
  expected: 同拍软硬件写和事件竞争时的最终字段、抑制条件、覆盖与通知均缺少独立合同；当前 RTL 候选优先级只能作为待确认行为。
  oracle: 无独立并发优先级合同；需要分别确认软件写许可和硬件事件优先级。
  completion: 保持 deferred；合同确认同拍合法性及优先级后，按空/满和严重度组合逐字段核对，任何真实差异保留 FAIL。
  status: deferred
  reason: OPEN-02/03/12 未定义同拍软件写与硬件事件是否合法及最终优先级，当前不能构造已确认 expected。
- id: S-ERR-CE-COUNT
  requirement: R-ERR-COUNT
  stimulus: 在已知槽和 Control 计数使能前态下，逐上升沿施加 CE 事件，穿插 UED/UEC，覆盖计数 0、1、2、0xFFFE、0xFFFF 和溢出后的下一次 CE；仅在字段许可确认后通过合法软件写预装计数，逐次读取 CEC/CECO、Status
    和中断。
  expected: 独立饱和计数器模型预期 CE 在使能时递增到 0xFFFF，达到全一后保持并置 CECO，非 CE 不递增，使能关闭时保持；使能位、清除、CECO 置位/清除和软件预装语义尚未确认。
  oracle: 16 bit 饱和计数数学和事件类别历史可独立计算；寄存器使能/清除/预装合同缺失。
  completion: 覆盖递增、混合非 CE、饱和和溢出后保持，逐次比较 CEC/CECO 与目标/非目标状态；算术部分为 planned，合同和预装路径保持 gap。
  status: active
- id: S-CSR-READ-MAP
  requirement: R-CSR-MAP
  stimulus: 在已知复位或写入前态后，外部 TL A 生产者以 opcode=4、d_ready=1 依次读 head 0x00/0x08/0x10、8 个记录槽的 +0x00/+0x08/+0x10/+0x18/+0x20/+0x28、相邻字和未匹配字；D
    消费者采样全部 D 字段，随后读取目标与非目标槽确认无副作用。
  expected: 候选 head 返回固定常量与记录 valid bitmap，8 槽按 0x40+0x40*n 基址读 Control/Status/AddressInfo/Timestamp，+0x18/+0x20 候选读零，未匹配候选读零；精确常量和保留语义待寄存器手册确认。
  oracle: 候选地址表来自设计规格/RTL；缺少独立寄存器 map，不能把 RTL 常量作为 confirmed。
  completion: 完成全部规范地址和未匹配边界读遍历，逐项比较 D 字段和后续无副作用；候选地址遍历为 planned，常量/保留/未映射语义保持 gap。
  status: active
- id: S-CSR-WRITE-MAP
  requirement: R-CSR-MAP
  stimulus: 从已知复位或写入前态，外部 TL A 生产者以非读 opcode、d_ready=1 依次写 head 地址、8 槽的六个偏移和相邻/未匹配字，使用规范 mask；D 消费者采样 D，随后读回全部目标、其它偏移、所有槽和
    head。
  expected: 候选仅 Control/Status/AddressInfo/Timestamp 保存状态，head 写及 +0x18/+0x20 不保存字段，未匹配字无副作用；各偏移的实际写许可和保留访问策略待合同确认。
  oracle: 候选地址表和写前快照；缺少独立字段权限与保留访问合同。
  completion: 覆盖每个候选偏移、head 和未匹配字的写后读回及非目标隔离；可写字段候选计划为 planned，head/保留/权限保持 gap。
  status: active
- id: S-CSR-CONTROL
  requirement: R-CSR-FIELDS
  stimulus: 对每个记录槽 Control 偏移写入全零、全一、walking one、保留位、不同 CUSTOM/SRDP/SINV/UECS/UEDS/CES/CECE/ELSE 和 EID 组合，使用 0x00/0xFF/单字节
    mask；每次写后读回 Control、Status、EID 相关读值和两路中断，并穿插一次合法错误事件。
  expected: 候选 Control 保存 CUSTOM、SRDP/SINV、EID[47:32]、UECS/UEDS/CES/CECE/ELSE，复位 ELSE=1；保留位和部分写行为由候选位图决定，字段权限与边带副作用未确认。
  oracle: 候选字段表来自 RTL/设计规格；缺少独立寄存器位图、权限和副作用合同。
  completion: 覆盖位图、mask、保留位和复位初态，逐次比较 Control 及关联状态；候选刻画为 planned，字段合同保持 gap。
  status: active
- id: S-CSR-STATUS
  requirement: R-CSR-FIELDS
  stimulus: 分别在记录 V=0 和 V=1 的前态下，向 Status 偏移写全零、全一、walking one、保留位和候选 W1C/清除序列，并在部分序列中穿插硬件事件；每次边沿后读取 Status、CEC/CECO、AddressInfo、Timestamp
    与中断。
  expected: 候选直接 Status 写仅在 V=0 时接受，V=1 时忽略普通字段写；硬件事件和清除组合的优先级、W1C 和保留位行为待寄存器手册确认。
  oracle: V 状态和输入历史可记录；独立字段权限、W1C 和事件竞争合同缺失。
  completion: 覆盖两种占用状态、全部字段模式及事件穿插，逐位比较 Status 和关联槽/中断；候选观察为 planned，合同语义保持 gap。
  status: active
- id: S-CSR-ADDR-TIME
  requirement: R-CSR-FIELDS
  stimulus: 分别在记录 V=0 和 V=1 下，对 AddressInfo 与 Timestamp 写入全零、全一、walking one、不同 mask 和合法预置值，随后读取两字段、Status 和中断；再以硬件事件检查候选覆盖和
    timestampCounter 关系。
  expected: 候选 AddressInfo/Timestamp 仅在 V=0 时接受软件写，硬件事件记录事件地址和 timestampCounter，较高严重度可能覆盖旧值；地址单位、时间粒度和覆盖规则未确认。
  oracle: 写前快照和候选占用门控；缺少独立字段许可、单位和硬件覆盖合同。
  completion: 覆盖两种占用状态、mask/位模式与后续事件，逐次比较两字段及非目标状态；候选刻画为 planned，合同语义保持 gap。
  status: active
- id: S-CSR-EID
  requirement: R-CSR-INJECT
  stimulus: 在空记录和已占用记录前态下，向 Control 写 EID=0、1、2、0xFFFF，随后保持非 Control 周期并逐拍读回 EID、Status V/RDIP、AddressInfo、Timestamp 与中断；穿插合法非
    Control 写和硬件事件以观察候选递减/完成边带。
  expected: 候选 Control 写装载 EID[47:32]，非 Control 周期在 EID 非零时逐拍递减，EID==1 且 V=0 时候选产生完成边带并置状态；注入目的、命令、完成条件、状态位和清除序列均未确认。
  oracle: 当前只有候选序列，缺少独立注入合同；不得把候选完成边带当作架构 oracle。
  completion: 观察装载、递减、达到 1、占用时取消/重装及后续清除，逐拍比较 EID/Status/字段/中断；候选刻画为 planned，注入正确性保持 gap。
  status: active
- id: S-CSR-EID-RACE
  requirement: R-CSR-INJECT
  stimulus: 在 EID=1 或 2 的前态下，同一上升沿分别驱动 Control 重写、Status/AddressInfo/Timestamp 软件写或硬件事件；错误事件无 ready，TL 写仅在 valid/ready 同时为真时接受，逐拍读取
    EID、Status、字段和中断。
  expected: EID 完成与软件写、Control 重写、硬件事件的同拍优先级和取消规则未知，候选 RTL 行为不能作为独立 expected。
  oracle: 无独立注入并发合同；需确认 EID 递减、完成边带和软件访问的优先级。
  completion: 保持 deferred；取得合同后覆盖每类同拍组合并逐字段比较，保留任何真实失败。
  status: deferred
  reason: OPEN-03/12 未定义 EID 完成与 Control/Status/事件同拍时的优先级和取消规则。
- id: S-IRQ-AGGREGATE
  requirement: R-IRQ-OUTPUT
  stimulus: 在已知 Control 通知选择位下，分别及组合产生 CE、UED、UEC 记录，覆盖单槽、多槽共存和三类同存；错误事件无 ready，在每个上升沿后与保持拍同时采样 io_nmi、io_extern_interrupt、全部
    Status/Control。
  expected: 候选将任一槽 UEC 通知聚合到 io_nmi，将 CE 或 UED 通知聚合到 io_extern_interrupt；有合格记录状态时输出保持为高，无 ack。脉冲/电平、选择位、合并和优先级仍待中断合同确认。
  oracle: 各槽 Status/Control 到两路输出的候选布尔聚合；缺少独立中断协议，不能把候选电平当已确认消费者语义。
  completion: 覆盖三类事件、单/多槽共存和保持拍，每个边沿同步采样两路输出与全部状态；候选聚合为 planned，协议语义保持 gap。
  status: active
- id: S-IRQ-CLEAR
  requirement: R-IRQ-OUTPUT
  stimulus: 在已有 CE/UED/UEC 有效记录和多槽通知后，分别改变 Control 通知选择位、执行候选 Status 清除、施加复位，并在每个操作后的下一拍及保持拍采样 io_nmi、io_extern_interrupt、Status/Control。
  expected: 候选输出随合格 Status/Control 状态组合撤销或保持，不提供确认握手；中断消费者要求的撤销相位、清除与确认时序未确认。
  oracle: 状态快照与候选布尔函数；缺少独立清除/确认合同。
  completion: 覆盖选择位变化、清除、复位和保持拍，逐次比较两路输出及状态；候选撤销为 planned，清除/确认合同保持 gap。
  status: active
- id: S-RESET-STATE
  requirement: R-RESET-STATE
  stimulus: 先建立非零 timestampCounter、至少一个有效记录、非零 CEC/CECO、非默认 Control 字段和两路中断，再在时钟边沿之间异步拉高 reset 并保持到多个边沿，释放后发出首个合法 TL 读和写；在复位前、异步置位后、释放后采样全部公开输出和
    CSR。
  expected: 候选在 reset 高有效时异步清零 timestampCounter、Status、AddressInfo、Timestamp、EID 和通知状态，Control ELSE 复位为 1，两路中断撤回；释放后从初态更新。平台极性、同步释放和初态字段未确认。
  oracle: 候选复位表与复位历史；缺少平台复位合同，复位值不能仅由 RTL 自证。
  completion: 比较复位前、异步中、边沿处和释放后的全部公开状态及首个新请求；候选序列为 planned，复位合同保持 gap。
  status: active
- id: S-RESET-CANCEL
  requirement: R-RESET-CANCEL
  stimulus: 分别在空闲、auto_in_a_valid=1 且 auto_in_d_ready=0 的背压请求、同时 valid/ready 的写请求、有效错误事件、已有记录和中断前态下，于同一上升沿或边沿之间拉高 reset；记录同拍
    A/D 组合输出、两路中断、复位前后 CSR 和释放后首个请求。
  expected: 当前候选组合 TL 输出未被 reset 门控，而寄存器在 reset 分支清零；在途请求/事件是否取消、复位期间是否允许 A/D 握手和释放后如何恢复均未定义。
  oracle: 无独立平台复位/在途取消合同，不能以清零结果直接判通过。
  completion: 保持 deferred；取得合同后对每种前态核对同拍 A/D、事件、CSR、中断和恢复请求，保留真实差异。
  status: deferred
  reason: OPEN-07 未定义 reset 与在途 TL 请求/错误事件并发时的取消、握手和恢复语义。
- id: S-ADDR-CANONICAL
  requirement: R-ADDR-ALIAS
  stimulus: 外部 TL A 生产者使用规范对齐地址：address[29:12]=0、address[2:0]=0、窗口 [11:10]=0 下覆盖 head、8 槽六偏移和边界字，并对 [11:10]=1..3 发配对读/写；D
    消费者采样 D，随后读取全部 CSR 和中断。
  expected: 候选仅在 address[11:10]=0 时选择记录窗口，并按 address[9:3] 选择字索引；其它窗口候选读零且无写副作用。完整地址窗口、对齐和错误响应尚未由总线合同确认。
  oracle: 候选地址窗口和规范控制；独立地址/对齐合同缺失，非规范别名另行 deferred。
  completion: 覆盖规范字索引、窗口边界和配对控制，逐次比较 D、目标读回和非目标状态；候选译码为 planned，合同语义保持 gap。
  status: active
- id: S-ADDR-ALIAS
  requirement: R-ADDR-ALIAS
  stimulus: 仅在总线合同确认相应地址域合法后，对同一低 12 bit 改变 address[29:12]，并对同一字索引改变 address[2:0]，执行成对读写；D 消费者采样 D，随后读取目标 CSR、非目标槽和中断。
  expected: 当前候选忽略高位 [29:12] 和低位 [2:0]，因此可能别名命中同一 CSR；是否允许别名、是否应拒绝或对齐检查尚无合同，不能预设 PASS。
  oracle: 无独立地址窗口、对齐和别名合同；高位/低位探测不构成合法功能反例。
  completion: 保持 deferred；OPEN-05 关闭后按合法/非法地址配对检查 D、副作用和后续恢复，真实差异保留 FAIL。
  status: deferred
  reason: OPEN-05 未确认 address[29:12] 和 address[2:0] 的合法域及别名策略，当前不能把非规范地址作为已确认合法刺激。
- id: S-RESERVED-ACCESS
  requirement: R-RESERVED-ACCESS
  stimulus: 在总线合同确认访问许可后，外部 TL A 生产者访问保留偏移 0x18..0x38、0x58/0x60、窗口外字、非法 opcode 集合和 mask=0 读，并配对一个合法目标负对照；D 消费者采样全部 D 字段，随后读取所有记录/head
    和中断。
  expected: 候选对未匹配地址返回零读数据、无写副作用且无 D error，保留偏移可能被顶层选择但无 CSR 接收者，mask=0 读可能选不到目标；保留/非法访问应返回何种响应尚未确认。
  oracle: 缺少独立总线错误、保留地址和读 mask 合同；当前只能记录候选行为，不能把零值当 PASS。
  completion: 保持 deferred；取得合同后逐类核对 D opcode/data/size/source、目标与非目标副作用及合法负对照，保留真实失败和 OPEN。
  status: deferred
  reason: OPEN-01/05 未定义保留地址、非法 opcode、窗口外访问和 mask=0 读的合法域与错误响应。
```


## 覆盖语义纠偏与上游证据

- 正式功能覆盖必须与旧 full `results/20261227T123046Z-ab8d9ecd/functional-coverage.json` 的原始定义一致：16 个组的全部已定义点和交叉目标均为 100%，所有正式 bin 都是 `normal`，不使用 `ignore`/`illegal`。`G-ERR-EVENT.route.routed_slot.slot_5` 与 `G-ACCESS-BOUNDARY.reserved.response_class.error_response` 保留原名、原值、原覆盖目标和原正式分母；前者是 slot 5 普通 bin，后者是 response class 值 1 的普通 bin。
- `G-ERR-EVENT.route` 的原交叉域只有七条已定义组合：`source_0/value_1/slot_0`、`source_0/value_0/slot_1`、`source_1/value_1/slot_2`、`source_1/value_0/slot_3`、`source_2/not_present/slot_4`、`source_3/value_0/slot_6`、`source_3/value_1/slot_7`。不加入 slot 5 的虚假合法组合，也不删除已有组合；slot 5 只作为独立普通 point bin 保留零命中。
- 上游资料说明当前配置限制，但不授权排除分母：`operator_inputs/reri-9b0/Parameters.scala.txt:595-610` 配置 `l2cache-data`/`l2cache-tag`，`operator_inputs/reri-9b0/RERIErrorAdapter.scala.txt:73-80` 声明 slot 4/5 路由，而 `operator_inputs/reri-9b0/L2Top.scala.txt:369-373` 在 `DefaultConfig` 固定 `errorSource=dataError`；`operator_inputs/reri-upstream-contract-20261227/README.md` 记录的 PR #6821 也把 `l2cache-tag` 填充列为待办。因此 slot 5 的硬件事件入口在当前提取实例不可达，但仍是待关闭的 `OPEN-04` 与设计待办。
- `operator_inputs/reri-9b0/RERIErrorAdapter.scala.txt:161-174` 对保留头偏移完成正常 D 响应；锁定 Rocket Chip `905f59a355d85e94e95e3d1f9fd3b612deb769c8` 的 `operator_inputs/reri-upstream-contract-20261227/RegisterRouter.scala.txt:82-100` 只赋 `AccessAck`/`AccessAckData`，`Edges.scala.txt:808-822` 默认 `denied/corrupt=false`。上游包装层拦截越界访问不等于本叶输出 error response，因此 `error_response` 仍保留为普通零命中 bin，不能用“当前配置不可达”删除或忽略。
- 两项真实 FAIL 保持原 expected 和原 Checker 强度：`test_template_csr_control_fields_masks_and_event_side_effect` 期望 `Control` 读回 `0xF003FFFF000000FF`，DUT 实际为 `0xF000FFFF000000FF`；`test_template_error_ce_saturating_count_and_overflow_history` 期望 CE 计数在 `0xFFFF` 饱和并保持，DUT 实际回绕到 `0x0000`。生成前源码只用于解释当前实现，不能把 RTL 行为改写为 oracle。
- 曾尝试把上述两个 bin 改为 `Bin.ignore`、改动交叉说明和 coverage contract 自检的改动已全部撤销；`REVIEWED_IGNORED_BINS` 及接受 `ignore` 的分支已删除，自检恢复为静态要求所有正式 bin 为 `normal`、交叉 `ignore/illegal` 为空，并保留原七条交叉 include；不保留要求 `Bin.ignore` 或通过故意失败探测 coverage API 的测试，原模型错误回绕负对照仅用于独立 oracle 区分能力。历史 run、日志和原始证据均未覆盖或删除。
- 本次纠偏未调用 Check、未运行仿真、未创建新 run。`results/20261227T123046Z-ab8d9ecd` 用于逐项对照恢复原始覆盖定义，`results/20261227T132245Z-f5439cce` 保留为历史尝试 run；当前功能覆盖仍按原始 100% 目标报告未达标，不能以历史尝试中的放宽语义或人为保留失败宣称门检通过。

### S-OPEN-TL-REJECTION 请求拒绝边界

对应 OPEN-01 和 OPEN-05。当前导出的叶端没有独立拒绝结果，窗口外地址、非法 opcode 与零掩码读的准入或错误语义还需系统总线合同确认。不能把正常事务的返回值作为上述请求的预期。补齐合同后需分别验证请求是否允许进入、D 响应和异常类别，并在前后读回对照中检查寄存器是否产生副作用。功能覆盖模型继续将该项列为 gap。
