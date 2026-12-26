

# ICacheBuffer 验证规格

本文件记录 ICacheBuffer 的验证场景、行为矩阵、独立预期、观察点、完成义务与未证明范围。当前处于边界与等价类细化阶段：只登记计划与缺口，不填写尚未执行的 pass/fail 运行结果；矩阵状态仅使用 `planned`、`gap`、`na`、`out-of-domain`，其中 `planned` 表示计划而非 PASS。

## 范围、来源与职责边界

- DUT 身份与切点来自启动时提供且未变化的 `ICacheBuffer/design__icache_buffer.md#切分与硬件绑定（2026-11-16）`；行为要求来源文档的接口、行为与验证项仍为 TODO，当前 `ut_document_mode=derive`。
- 本层只负责 A 通道 `auto_in_a` → `auto_out_a` 与 D 通道 `auto_out_d` → `auto_in_d` 的两级队列缓冲、字段透传与 A 通道常量改写；不生成/响应 TL 事务，不维护按 source 的 outstanding 表，不做响应匹配、重排、合并、去重、协议检查或 flush/redirect 处理。
- 除身份定位外，本文件所有行为要求、expected 与 oracle 来源保持 `inferred` 或 `open`，不冒充独立正确性证明。每个场景的激励与完成描述使用硬件事务语义：端口名、接口角色、前态、有效沿与采样沿均为 DUT 端口/时钟语义，不使用测试 API 名代替信号，也不把上游整机行为当作本层观察。

| 行为族 | 关联要求 | 本层责任 | 出域或未证明残余 |
|---|---|---|---|
| A 通道顺序转发（G-A-FORWARD） | R-A-FORWARD | `auto_in_a` 接受请求按接受顺序从 `auto_out_a` 交付且每项恰好一次 | 上游请求合法性、下游响应匹配与 TL 协议语义由 L1I/L2 承接；时延与容量合同待确认 |
| A 通道字段映射（G-A-FIELDS） | R-A-CONST, R-A-PASSTHRU | 五个导出常量字段改写与 source/address/user_alias 逐位透传 | A 内部 mask/data 未导出（O-A-MASK/O-A-DATA），保持未证明 |
| A 通道容量与背压（G-A-BUFFER） | R-A-BUFFER | 仅在握手沿接受、不覆盖已接受项、背压恢复后按序清空 | 精确容量 4 项与满条件为 RTL 推断，待独立合同确认 |
| D 通道顺序转发（G-D-FORWARD） | R-D-FORWARD | `auto_out_d` 接受响应按顺序在 `auto_in_d_valid` 有效拍恰好输出一次 | 下游响应来源语义与 outstanding 管理由 L2/上层承接；时延边界待确认 |
| D 通道字段映射（G-D-FIELDS） | R-D-FIELDS | 五个导出字段逐位透传 | in.d 未导出 param/size/sink（O-D-PARAM/O-D-SIZE/O-D-SINK），保持未证明 |
| D 通道容量与无反压（G-D-BUFFER） | R-D-BUFFER | 仅接受有容量项且不覆盖已接受未交付项；in.d 无 ready，逐拍采样 | 满状态可达性、out.d ready 恒 1 与在途至多 2 项为结构推断，待确认 |
| 双通道独立并发（G-CHANNEL-INDEPENDENCE） | R-CHANNEL-INDEPENDENCE | A/D 各自按本通道输入历史保序，互不阻塞、串扰或重排 | 跨通道上层仲裁或系统级耦合若有，需上层合同确认 |
| 在途复位（G-RESET） | R-RESET | 复位期间与释放后的缓冲状态及在途事务处置 | 复位生效沿、在途取消/保留语义与复位期间 IO 义务均 open，未确认前不算已验证 |

## 硬件事务语义与观察约定

- 上游 L1I 请求侧接口角色（单元测试代驱的上游）在 `auto_in_a` 端口提供 `auto_in_a_valid` 与 `auto_in_a_bits_source/address/user_alias`。A 通道**接受事件**定义为 `posedge clock` 上 `auto_in_a_valid && auto_in_a_ready` 为 1；未到 `auto_in_a_ready=1` 前生产者保持 valid 与 bits 不变，且不把 `valid=1&&ready=0` 的拍计为接受。
- 下游 L2 消费侧接口角色在 `posedge clock` 采样 `auto_out_a_valid`、`auto_out_a_bits_*` 与 `auto_out_a_ready`；A 通道**交付事件**定义为 `auto_out_a_valid && auto_out_a_ready` 为 1，只有该上升沿的 `auto_out_a_bits_*` 被消费。`auto_out_a_ready` 是电平信号，可在多拍保持 0 形成背压，也可保持 1 连续交付；输出有效与字段在背压期间不得被后续项覆盖。
- 下游 L2 响应侧接口角色在 `auto_out_d` 端口提供 `auto_out_d_valid` 与 `auto_out_d_bits_*`。D 通道**接受事件**定义为 `posedge clock` 上 `auto_out_d_valid && auto_out_d_ready` 为 1。
- 上游 L1I 响应消费侧接口角色在 `auto_in_d` 端口采样。`auto_in_d` **没有 ready 端口**：`auto_in_d_valid` 是一个由队列状态经组合逻辑产生、按拍有效的电平/单周期有效事件；消费者在每个 `posedge clock` 只要 `auto_in_d_valid=1` 就采样 `auto_in_d_bits_opcode/source/denied/data/corrupt` 并记一次响应交付，不等待任何 ready。若下一拍 `auto_in_d_valid=0`，该拍数据不再重复出现；若连续多拍 `auto_in_d_valid=1`，每拍对应按序的下一个已接受响应，不能当作同一项的保持电平重复采样。
- 输出 valid 与 bits 由队列状态寄存器经组合逻辑产生，不是输入 valid/bits 的同拍组合直通；状态在 `posedge clock` 更新，这是实现结构推断（`inferred`），不构成独立的精确延迟合同。`reset` 的异步生效沿与在途取消语义保持 `open`。
- 所有比较都在真实端口握手/有效拍上完成；禁止把 DUT 内部 RAM、指针或未导出信号作为 expected 来源。

## 类别 × 适用结果域矩阵

结果域按本 DUT 的接口语义取：正常完成、背压/容量边界、字段映射边界、未导出观察、在途复位、无错误端口的 na 域以及由上下游承接的出域域。每格给出场景 ID 与状态；`planned` 是计划，不是运行通过。

| 行为族 / 场景类别 | 正常完成 | 背压 / 容量边界 | 字段映射 / 边界 | 未导出观察 | 在途复位 | na / 出域 |
|---|---|---|---|---|---|---|
| A 顺序转发（R-A-FORWARD） | planned：A-FWD-SINGLE | planned：A-FWD-BURST-BACKPRESSURE | planned：A-PASSTHRU | — | gap：RESET-INFLIGHT | na：A-FWD-SINGLE 错误/故障结果域；out-of-domain：OOD-UPSTREAM-PROTOCOL |
| A 字段常量（R-A-CONST） | planned：A-CONST | planned：A-CONST（带背压交付沿仍比较常量） | planned：A-CONST 输入身份边界 | gap：A-INTERNAL-MASK-DATA | gap：RESET-INFLIGHT | — |
| A 容量与背压（R-A-BUFFER） | planned：A-BUFFER | planned：A-BUFFER 握手守恒与排空；gap：A-BUFFER 精确容量/满条件 | — | — | gap：RESET-INFLIGHT | — |
| D 顺序转发（R-D-FORWARD） | planned：D-FWD-SINGLE | planned：D-FWD-BURST（连续与间隔混合） | planned：D-FIELDS | — | gap：RESET-INFLIGHT | out-of-domain：OOD-DOWNSTREAM-RESPONSE |
| D 字段透传（R-D-FIELDS） | planned：D-FIELDS | planned：D-FIELDS 背靠背与间隔 | planned：D-FIELDS 边界值与 denied/corrupt=1 | gap：D-INTERNAL-PARAM-SIZE-SINK | gap：RESET-INFLIGHT | — |
| D 容量与无反压（R-D-BUFFER） | planned：D-BUFFER | planned：D-BUFFER 连续流守恒；gap：D-BUFFER 满状态可达性 | — | — | gap：RESET-INFLIGHT | — |
| 双通道独立并发（R-CHANNEL-INDEPENDENCE） | planned：INDEP-CONCURRENT | planned：INDEP-CONCURRENT 交叉背压 | planned：INDEP-CONCURRENT sentinel 字段 | — | gap：RESET-INFLIGHT | out-of-domain：INDEP-CONCURRENT 系统级跨通道仲裁与一致性 |
| 在途复位（R-RESET） | gap：RESET-INFLIGHT | gap：RESET-INFLIGHT | gap：RESET-INFLIGHT | gap：RESET-INFLIGHT | gap：RESET-INFLIGHT 生效沿、取消/保留与释放首拍 | — |

## 大空间与定向/抽样理由

- A 通道输入身份空间为 source(16) × address(2^48) × user_alias(4) ≈ 2^52，D 通道 data 为 2^256 且伴随 opcode/source/denied/corrupt 组合；机械笛卡尔积不可行也不必要。本层判据是保序、每项恰好一次、逐位透传和固定常量，不依赖穷举全部编码值。
- 定向样本按区分力选取：身份字段取全 0、全 1、单比特走 1、交替位模式与互异标签，可区分位宽截断、位序交换、符号扩展、常量误改以及把 source 当作匹配键等代表性错误算法；只要正确规则与错误规则的输出不同即可形成有效检查。
- 时序历史维度取边界与代表性组合：单条、连续背靠背、0/1 拍间隔、多拍下游背压（至少 4 拍）、背压/恢复交替、填满后继续尝试以及 A/D 同拍并发。pairwise 式交叉覆盖高风险的“背压 × 多请求 × 双通道并发”，不枚举所有长度组合；有限定向样本覆盖序列不变量，后续随机阶段如启用可补充大空间组合，但不能替代本阶段定向边界。
- 复位只作为 precondition 用于正常场景；在途复位需要独立合同后才能设计成对实验，不在本阶段用非法探针或扩大激励推进。
- 本 DUT 无 Verilog 参数实例，无参数化配置等价类；无错误/故障响应端口，不虚构故障结果域。

## 独立 Oracle、来源与身份粒度

| 判据 | 独立 oracle 来源与适用范围 | 代表性错误算法 | 成对控制 / 区分样本 | 状态与限制 |
|---|---|---|---|---|
| A 顺序与恰好一次 | 场景构造与端口握手沿独立记录的已接受请求 FIFO，单位为一个 TL beat，身份为 (source, address, user_alias) 及接受序号；不读取 DUT 内部 RAM/指针 | LIFO/任意重排、满时覆盖最旧项、漏交付或重复交付 | 互异身份 6 项 + 交替下游背压 + 排空后空闲窗口 | inferred；原始输入合同 TODO |
| A 常量改写 | 固定答案表 opcode=4'h4、param=3'h0、size=3'h6、user_reqSource=5'h1、corrupt=1'h0；与输入身份无关 | 直接透传输入默认值、写成 0 或其他常量、随背压丢失 | 改变 source/address/user_alias 边界并比较同一常量答案 | inferred；待设计负责人确认 |
| A 字段透传 | 接受沿原始输入位向量（source 4 bit、address 48 bit、user_alias 2 bit）与 FIFO 顺序；逐位比较 | 截断 address 高位、交换 source/alias、符号扩展、按 source 匹配而非 FIFO | 全 0/全 1/单比特走 1/交替位模式 + 多请求背压 | inferred；位宽由端口确认但合法域 open |
| D 顺序与恰好一次 | 端口 auto_out_d 握手沿独立记录的输入响应 FIFO，身份为接受序号加 (opcode, source, denied, data, corrupt)；in.d 按每拍有效采样，不等待 ready | 漏采单周期有效拍、把连续有效拍当重复项、遇背靠背丢项、假设存在 ready 才输出 | 单条、背靠背连续流与 0-2 拍间隔混合、逐拍采样 | inferred；原始合同 TODO |
| D 字段透传 | 接受沿原始位向量与 FIFO 顺序，逐位比较五个导出字段（data 256 bit、source/opcode 4 bit、denied/corrupt 1 bit） | 高位 data 被掩码、denied/corrupt=1 被过滤、source 位序交换 | 全 0/全 1/单比特走 1/交替模式，denied=1 与 corrupt=1 控制样本 | inferred；param/size/sink 未导出 |
| A/D 通道独立性 | 两路各自独立的输入历史 FIFO（不共享答案、不按 source 交叉匹配） | 一路背压阻塞另一路、两路共享存储导致覆盖或串扰 | 两路同拍并发、交叉改变流量与背压、sentinel 字段模式 | inferred；系统级仲裁属出域 |
| 容量/满条件 | 仅端口握手计数与“只在 ready 时接受”的守恒性质；容量=4 与满条件不是已确认 oracle | 无容量限制导致覆盖、满时仍接受、把候选容量当唯一正确值 | 持续背压填满尝试 + 恢复排空；记录 ready 轨迹差异 | inferred/gap；不可用候选容量伪造 PASS |
| 在途复位 | 无独立 oracle（R-RESET open）；RTL 清零观察不能作为 golden | 以复位后队列清空当作正确取消语义 | 合同确认后才可建成对实验 | open/deferred；本阶段不执行不判定 |

所有 oracle 不由 DUT 内部状态或 RTL 边界表达式生成；错误算法与正确算法在区分样本上产生不同的端口观察，才构成有意义的检查。身份与粒度上，A/D 每拍各搬运一个 TL beat；D 的数据 256 bit 与 A 内部 data 256 bit 不得混用，A 内部 mask 32 bit 与 D sink 10 bit 等未导出字段不参与顶层字段等价类合并。

## 场景、行为矩阵与独立判据

下文 `scenarios` 与 `behavior_matrix` 为结构化合同；状态只表示计划/缺口/适用范围，不表示本轮运行结果。每条要求至少由一个场景承接，active 场景是后续实现与运行的承诺，deferred 与 gap 给出关闭条件。

```yaml
kind: verification
dut: ICacheBuffer
behavior_matrix:
  - scenario: A-FWD-SINGLE
    outcome: "单条 A 请求被接受后经缓冲按接受顺序交付恰好一次"
    status: planned
  - scenario: A-FWD-SINGLE
    outcome: "A 通道错误/故障响应结果域"
    status: na
    reason: "A 通道无 fault/error 输入输出端口且固定常量字段不产生错误结果；错误/损坏语义由 D 通道 denied/corrupt 透传承接并由 D-FIELDS 检查"
  - scenario: A-FWD-BURST-BACKPRESSURE
    outcome: "多请求在交替下游背压与恢复下保序且每项恰好一次"
    status: planned
  - scenario: A-CONST
    outcome: "五个导出常量字段不随输入身份、背压或等待周期改变"
    status: planned
  - scenario: A-PASSTHRU
    outcome: "source/address/user_alias 边界值逐位透传"
    status: planned
  - scenario: A-INTERNAL-MASK-DATA
    outcome: "A 通道内部 mask/data 常量写入与传递的观察"
    status: gap
    reason: "mask 与 data 在顶层无导出端口且无消费者合同（O-A-MASK/O-A-DATA），无合法顶层观察路径，不能读取内部信号自证"
  - scenario: A-BUFFER
    outcome: "持续背压时仅握手接受、满时拒绝新项且不覆盖，恢复后按序排空"
    status: planned
  - scenario: A-BUFFER
    outcome: "精确容量 4 项与两级满条件（满时 auto_in_a_ready 拉低）"
    status: gap
    reason: "容量与时延为 RTL 结构推断，缺独立接口合同；当前只记录候选观察，确认前不将容量值作为已确认 oracle"
  - scenario: D-FWD-SINGLE
    outcome: "单条 D 响应被接受后在 auto_in_d_valid 有效拍出现恰好一次"
    status: planned
  - scenario: D-FWD-BURST
    outcome: "连续与间隔混合 D 响应流在 in.d 有效拍保序恰好一次"
    status: planned
  - scenario: D-FIELDS
    outcome: "opcode/source/denied/data/corrupt 边界值逐位透传"
    status: planned
  - scenario: D-INTERNAL-PARAM-SIZE-SINK
    outcome: "D 通道 param/size/sink 未导出字段的采样与传递观察"
    status: gap
    reason: "param/size/sink 在 auto_in_d 无导出端口且无消费者合同（O-D-PARAM/O-D-SIZE/O-D-SINK），无合法顶层观察路径"
  - scenario: D-BUFFER
    outcome: "连续及间隔提交下仅握手接受且每个已接受响应恰好输出一次"
    status: planned
  - scenario: D-BUFFER
    outcome: "满状态（auto_out_d_ready=0）背压路径可达性与容量上界"
    status: gap
    reason: "RTL 结构推断第二级 deq_ready 固定为 1、full 不可达且 auto_out_d_ready 恒 1，无独立合同且无合法顶层可控制下游反压端口；需设计负责人确认容量与满可达性"
  - scenario: INDEP-CONCURRENT
    outcome: "A 背压与 D 流量同拍交叉并发时各自保序、互不阻塞与串扰"
    status: planned
  - scenario: INDEP-CONCURRENT
    outcome: "系统级跨通道仲裁或一致性约束"
    status: out-of-domain
    reason: "本层只验证两条内部缓冲链互不耦合；跨通道系统级仲裁与一致性若有由 L1I/L2 上层承接"
  - scenario: RESET-INFLIGHT
    outcome: "在途事务存在时复位的生效沿、取消或保留语义"
    status: gap
    reason: "R-RESET 为 open，缺独立复位合同；不能把 RTL 异步清零或队列清空现象当作 PASS"
  - scenario: RESET-INFLIGHT
    outcome: "复位释放后首拍接口状态与新事务行为"
    status: gap
    reason: "复位释放语义未由独立合同确认，需设计负责人确认同步/异步沿与复位期间 IO 义务后补成对实验"
  - scenario: OOD-UPSTREAM-PROTOCOL
    outcome: "上游 TL 请求合法性、source 唯一性、地址对齐、flush/redirect 与协议语义"
    status: out-of-domain
    reason: "设计规格将上游请求生成与合法性、TL 协议语义、响应匹配及 flush/redirect 划为 L1I/L2/上层责任，本层无对应端口或逻辑"
  - scenario: OOD-DOWNSTREAM-RESPONSE
    outcome: "下游响应匹配、按 source outstanding、重排/合并/去重与错误处理"
    status: out-of-domain
    reason: "本层不维护按 source 的 outstanding 表，不做响应匹配、重排、合并、去重或协议检查；由 L2 与上层响应消费承接"
scenarios:
  - id: A-FWD-SINGLE
    requirement: R-A-FORWARD
    stimulus: "在 reset 已释放且缓冲为空的时钟周期，上游 L1I 请求侧接口角色在 posedge clock 前将 auto_in_a_valid 置 1，并在 auto_in_a_bits_source/address/user_alias 上送一份可区分的非默认请求（如 source=4'hA、address=48'h0000_0000_00A5、user_alias=2'b10），保持 valid 与 bits 稳定直到 posedge clock 上 auto_in_a_valid&&auto_in_a_ready 为 1 的接受沿后撤销；下游 L2 消费侧接口角色在每个 posedge clock 采样 auto_out_a_*，将 auto_out_a_ready 保持 1，在 auto_out_a_valid&&auto_out_a_ready 的交付沿接收该请求。"
    expected: "接受沿后有限观察窗口内出现且仅出现一次 auto_out_a_valid&&auto_out_a_ready 交付握手；交付沿采样的 source/address/user_alias 与该唯一已接受请求逐位相同，其余导出字段按 A-CONST 与 A-PASSTHRU 判据比较；交付后 auto_out_a_valid 回到 0，后续空闲窗口内无额外交付，已接受数=已交付数=1、在途数归零。"
    oracle: "本场景唯一已接受请求的输入历史记录（由 auto_in_a 握手沿独立获得，inferred；原始合同 TODO）与 FIFO 恰好一次性质；不读取 DUT 内部 RAM/指针。"
    completion: "真实观察到一次接受握手和一次交付握手并完成字段比较；在途计数归零后继续观察至少两个无输入时钟周期，确认 auto_out_a_valid 无额外有效拍。"
    status: active
  - id: A-FWD-BURST-BACKPRESSURE
    requirement: R-A-FORWARD
    stimulus: "reset 释放后，上游 L1I 请求侧角色在多个 posedge clock 上逐一提出 6 个身份互异（source/address/user_alias 各不相同）的请求：在 auto_in_a_ready=1 的周期连续送出，在 auto_in_a_ready=0 的周期保持 auto_in_a_valid=1 且 bits 不变直到接受；下游 L2 消费侧角色在交付阶段令 auto_out_a_ready 先保持 0 持续至少 4 个时钟周期，再以 1/0 交替模式制造多拍背压，最后保持 1 排空；全程不在途复位。"
    expected: "每个 auto_out_a_valid&&auto_out_a_ready 交付沿的输出身份依次等于接受顺序中最早尚未交付的请求（逐位比较 auto_out_a_bits_source/address/user_alias），6 个请求恰好交付 6 次，无丢失、重复、重排，交付输出不对应未接受请求；auto_out_a_ready=0 期间已接受的队头项不得被后续接受项覆盖，恢复后仍先交付队头；排空后 auto_out_a_valid 回到 0 且空闲窗口无额外输出。"
    oracle: "按真实 auto_in_a 握手沿独立记录的输入历史 FIFO（inferred，原始输入合同未确认；不读取 DUT 内部指针/RAM）；比较顺序、字段身份与恰好一次。"
    completion: "6 个已接受请求全部在有限窗口内交付并逐项比较，在途计数归零；排空后再观察至少两个时钟周期确认无额外 auto_out_a_valid。若因候选容量或时序与预期不符则记录观察差异，不以删除请求或放宽顺序比较掩盖。"
    status: active
  - id: A-CONST
    requirement: R-A-CONST
    stimulus: "reset 释放后，上游 L1I 请求侧角色在 auto_in_a_valid&&auto_in_a_ready 握手沿依次送入多个身份取值覆盖边界（source=4'h0/4'hF、user_alias=2'b00/2'b11、address 低位与高位交替模式）的请求，下游 L2 消费侧角色在 auto_out_a_valid&&auto_out_a_ready 交付沿接收；仅改变输入的 source/address/user_alias，不存在输入 opcode/param/size/user_reqSource/corrupt 端口。"
    expected: "每个交付沿采样的 auto_out_a_bits_opcode 恒等于 4'h4、auto_out_a_bits_param 恒等于 3'h0、auto_out_a_bits_size 恒等于 3'h6、auto_out_a_bits_user_reqSource 恒等于 5'h1、auto_out_a_bits_corrupt 恒等于 1'h0，不随已接受请求身份、等待周期或背压历史改变；内部 mask/data 不在顶层端口，不能据其内部值宣称已比较。"
    oracle: "固定常量答案表 opcode=4'h4、param=3'h0、size=3'h6、user_reqSource=5'h1、corrupt=1'h0（design 规格记录、原始来源仍为 RTL 推断，basis=inferred，待设计负责人确认）；不读取 DUT 内部信号。"
    completion: "所有已接受请求的每个交付沿均完成五个导出常量字段逐项比较，全部接受项交付并结清、无额外输出；mask/data 观察缺口保留在 A-INTERNAL-MASK-DATA。"
    status: active
  - id: A-PASSTHRU
    requirement: R-A-PASSTHRU
    stimulus: "reset 释放后，上游 L1I 请求侧角色在多个有效握手沿提交 source/address/user_alias 覆盖 0、全 1、单比特走 1、交替位模式的请求，并在 auto_in_a_ready=0 时保持 valid 与 bits 不变；下游 L2 消费侧角色以 auto_out_a_ready 交替 0/1 制造背压后在交付沿采样 auto_out_a_bits_source/address/user_alias。"
    expected: "每个交付沿的三个输出字段按接受顺序逐位等于对应已接受请求的 auto_in_a_bits_source/address/user_alias：source 4 bit、address 48 bit、user_alias 2 bit 均无截断、扩展或位序改变；请求身份与交付顺序一一对应且无额外输出。"
    oracle: "auto_in_a 接受沿记录的原始输入位向量与 FIFO 顺序历史（inferred，独立于 DUT 内部 RAM/指针）；逐位比较。"
    completion: "所有已接受请求的三字段逐位比较完成并在途归零；空闲窗口确认无额外 auto_out_a_valid。"
    status: active
  - id: A-BUFFER
    requirement: R-A-BUFFER
    stimulus: "reset 释放后，下游 L2 消费侧角色将 auto_out_a_ready 保持 0，上游 L1I 请求侧角色在多个时钟周期逐一提出互异请求并在每次 auto_in_a_ready=0 时保持 auto_in_a_valid/bits 不变，持续尝试直到观察到一次 auto_in_a_ready=0（或至少超过候选容量 4 次尝试仍为 1），再多保持数个周期；随后下游将 auto_out_a_ready 置 1 并持续排空，必要时重复一轮填充与排空。"
    expected: "仅在 posedge clock 上 auto_in_a_valid&&auto_in_a_ready 为 1 的请求记为已接受；auto_in_a_valid&&!auto_in_a_ready 的周期不得接受或覆盖任何已接受项；已接受项在 auto_out_a_ready=0 期间保持保存在缓冲中，恢复后按接受顺序恰好交付一次、不丢失不重复、交付数等于接受数、在途归零且无额外输出。候选观察（inferred，待合同确认）：缓冲容量为 4 项、仅当两级队列均满时 auto_in_a_ready 才为 0；若实测容量/ready 轨迹不同，记录为待确认差异或 gap，不静默判过。"
    oracle: "独立输入历史 FIFO 与握手计数（接受事件只由端口 auto_in_a_valid&&auto_in_a_ready 定义）；容量=4 与满条件不是已确认 oracle，仅作为 inferred 候选观察记录。"
    completion: "至少尝试并观察到一次持续背压下的 auto_in_a_ready 低电平行为（若候选容量下应满），随后所有已接受请求完成排空与逐项比较，在途归零且空闲窗口无额外输出；精确容量/满条件仍写入 A-BUFFER 的 gap 矩阵项等待独立合同。"
    status: active
  - id: D-FWD-SINGLE
    requirement: R-D-FORWARD
    stimulus: "reset 释放后，下游 L2 响应侧接口角色在 posedge clock 前将 auto_out_d_valid=1，并在 auto_out_d_bits_opcode/source/denied/data/corrupt（同时驱动 param/size/sink 为任意候选合法值）上送一份可区分响应，保持 valid/bits 稳定直到某个 posedge clock 上 auto_out_d_valid&&auto_out_d_ready 为 1 的接受沿；接受后下一拍撤销 auto_out_d_valid。上游 L1I 响应消费侧角色在每一个 posedge clock 无条件采样 auto_in_d_valid 与 auto_in_d_bits_*（auto_in_d 无 ready 端口，有效拍即交付，不等待握手）。"
    expected: "在有限窗口内出现且仅出现一个 auto_in_d_valid=1 的上升沿，该拍采样的 auto_in_d_bits_opcode/source/denied/data/corrupt 与该唯一已接受响应逐位相同；此后 auto_in_d_valid 回到 0，后续空闲窗口无重复有效拍；已接受数=已观察数=1、在途数归零。若出现连续有效拍，每拍必须对应一个独立已接受响应，不能把多拍误当同一项。"
    oracle: "该唯一已接受响应的输入历史记录（由 auto_out_d 握手沿捕获，inferred；原始输入合同 TODO）与 FIFO 恰好一次性质；不读取 DUT 内部状态。"
    completion: "观察到一次 out.d 接受握手及恰好一次 in.d 有效拍并完成五个导出字段比较；在途归零后继续观察至少两个时钟周期确认无额外 auto_in_d_valid。"
    status: active
  - id: D-FWD-BURST
    requirement: R-D-FORWARD
    stimulus: "reset 释放后，下游 L2 响应侧角色在多个 auto_out_d_valid&&auto_out_d_ready 接受沿提交 6 个身份可区分响应（opcode/source/denied/data/corrupt 各异），流量包含连续背靠背周期（valid 持续为 1、每接受一项后下一拍更新下一项 bits）与插入 1-3 拍空闲间隔的混合模式；auto_out_d_ready=0 时保持 valid/bits 稳定。上游 L1I 响应消费侧角色在每个 posedge clock 采样 auto_in_d_valid 与 auto_in_d_bits_*，不等待任何 ready。"
    expected: "按接受顺序，每个 auto_in_d_valid=1 上升沿恰好对应最早一个尚未交付的已接受响应，五个导出字段逐位一致；6 个响应恰好观察 6 个有效拍，无丢失、重复或重排；连续有效拍时相邻拍必须对应不同响应身份而非重复同一项；排空后 auto_in_d_valid=0 且空闲窗口无额外有效拍。in.d 无 ready，禁止仅在某外部 ready 条件成立时才采样。"
    oracle: "按真实 auto_out_d 握手沿独立记录的输入历史 FIFO（inferred；不读取 DUT 内部 RAM/指针），逐项比较顺序与字段。"
    completion: "6 个已接受响应全部在有限窗口内被逐拍采样并逐项比较，接受计数=观察计数=6，在途归零；排空后至少两个时钟周期确认 auto_in_d_valid=0。"
    status: active
  - id: D-FIELDS
    requirement: R-D-FIELDS
    stimulus: "reset 释放后，下游 L2 响应侧角色在 auto_out_d_valid&&auto_out_d_ready 接受沿提交覆盖边界的可区分响应：opcode=4'h0/4'hF/4'h4、source=4'h0/4'hF/4'h5、denied=0/1、corrupt=0/1、data 取全 0、全 1、单比特走 1 与交替位模式（param/size/sink 同时取界值但顶层不观察）；上游 L1I 响应消费侧角色在 auto_in_d_valid=1 的每个 posedge clock 采样导出字段。"
    expected: "每个 auto_in_d_valid=1 上升沿的 auto_in_d_bits_opcode、source、denied、data、corrupt 与对应已接受响应的五个输入字段逐位相同，无位宽裁剪、位序变化或常量改写；denied/corrupt 为 1 时也必须原样传递，不把错误/损坏结果误当过滤掉；param/size/sink 无顶层端口，保持未证明残余。"
    oracle: "按 auto_out_d 接受沿记录的五字段原始位向量与 FIFO 顺序历史（inferred，独立于 DUT 内部 RAM/指针）；逐位比较。"
    completion: "所有已接受响应的五个导出字段逐位比较完成，在途归零且空闲窗口无额外有效拍；param/size/sink 的缺口保留在 D-INTERNAL-PARAM-SIZE-SINK。"
    status: active
  - id: D-BUFFER
    requirement: R-D-BUFFER
    stimulus: "reset 释放后，下游 L2 响应侧角色在多个周期连续及间隔提交共 8 个可区分响应（auto_out_d_valid 可连续多拍为 1，也可间隔 0-2 拍），每个周期观察 auto_out_d_ready；当 auto_out_d_ready=0 时保持 valid/bits 稳定等待，不施加违反保持约定的激励；上游 L1I 响应消费侧角色在每个 posedge clock 采样 auto_in_d_valid/bits。"
    expected: "仅当 posedge clock 上 auto_out_d_valid&&auto_out_d_ready 为 1 时响应被接受；每个已接受响应按接受顺序在 auto_in_d_valid=1 的拍恰好出现一次，字段匹配，接受数=观察数=8，无覆盖、丢失、重复或重排；排空后空闲窗口无额外 auto_in_d_valid。候选观察（inferred，待确认）：auto_out_d_ready 在复位后恒为 1、两级队列 full 不可达、总在途至多 2 项；若观察到 auto_out_d_ready=0 或满背压，记录为与候选不符的待确认差异/gap，不静默判过。"
    oracle: "独立输入历史 FIFO 与真实端口握手计数（接受只由 auto_out_d_valid&&auto_out_d_ready 定义；不读取内部指针）；容量/ready 恒 1 仅作为待确认候选观察。"
    completion: "8 个已接受响应全部被逐拍观察并逐项比较，在途归零且空闲窗口无额外有效拍；记录整个观察窗口内 auto_out_d_ready 是否出现过 0，并将满状态可达性结论写入 D-BUFFER 的 gap 矩阵项。"
    status: active
  - id: INDEP-CONCURRENT
    requirement: R-CHANNEL-INDEPENDENCE
    stimulus: "reset 释放后在同一时钟窗口内同时运行 A 与 D 两路：上游 L1I 请求侧角色在 auto_in_a 提交带身份区分的 A 请求并由下游 L2 消费侧角色以变化的 auto_out_a_ready 施加多拍背压，同时下游 L2 响应侧角色在 auto_out_d 提交带身份区分的 D 响应流（含连续与间隔），两路流量与背压相位交叉变化（A 背压期间 D 密集、D 间隔期间 A 放行、两路同拍接受/交付）。消费侧在每个 posedge clock 分别按 A 交付握手沿与 D 的 auto_in_d_valid 有效拍采样。"
    expected: "A 通道输出始终等于 A 输入历史 FIFO 的顺序与字段，D 通道输出始终等于 D 输入历史 FIFO 的顺序与字段；A 的背压或流量不改变 D 的输出顺序、数量或字段，D 的流量不改变 A 的接受/交付顺序或 ready 行为；同拍并发无跨通道顺序约束；使用可区分 sentinel 模式可检查无跨通道字段串扰；两路在途计数分别归零且各自空闲窗口无额外输出。"
    oracle: "两条相互独立的输入历史 FIFO（A 与 D 各自由本通道握手沿记录，inferred；不读取 DUT 内部状态或跨通道共享答案）。"
    completion: "两路所有已接受项均在有限窗口内按各自顺序交付并比较；A 与 D 在途计数分别为 0，各自空闲观察窗口无额外输出；任何一路失败不因另一路通过而豁免。"
    status: active
  - id: A-INTERNAL-MASK-DATA
    requirement: R-A-CONST
    stimulus: "本层顶层无 A 通道 mask/data 可驱动或可观察端口：该二字段由内部 RTL 在入队时写为常量并只经内部 RAM 传递；在缺少消费者合同和导出/观察路径前，不构造绕过顶层端口的内部探测，也不以读取内部信号代替合法观察。"
    expected: "尚无独立预期：mask 与 data 是否属于本层消费者义务及是否正确传递本身未由独立合同定义，因此保持未证明；不得以内部值或常量写入推断作为 PASS。"
    oracle: "无独立 oracle（开放）；需设计负责人或消费者提供 mask/data 是否应导出及期望值的合同。"
    completion: "取得独立合同并明确合法观察路径后补造场景与比较；当前保持 deferred/gap，不作为已完成检查。"
    status: deferred
    reason: "A 通道 mask/data 未在顶层导出且无消费者合同（O-A-MASK/O-A-DATA）；无法通过合法顶层端口观察或独立判定。"
  - id: D-INTERNAL-PARAM-SIZE-SINK
    requirement: R-D-FIELDS
    stimulus: "本层顶层无 D 通道 param/size/sink 可观察端口：三字段在 auto_out_d 输入存在并被采样写入内部队列，但 auto_in_d 未导出；在缺少消费者合同前不读取内部 RAM 或内部信号代替顶层观察。"
    expected: "尚无独立预期：param/size/sink 是否属于本层消费者义务及期望透传行为未由独立合同定义，保持未证明；不以内部值推断 PASS。"
    oracle: "无独立 oracle（开放）；需消费者提供字段裁剪责任与期望值的合同。"
    completion: "取得独立合同并明确观察/导出方式后补造场景与比较；当前保持 deferred/gap，不作为已完成检查。"
    status: deferred
    reason: "D 通道 param/size/sink 未在 auto_in_d 导出且无消费者合同（O-D-PARAM/O-D-SIZE/O-D-SINK）；无合法顶层观察路径。"
  - id: RESET-INFLIGHT
    requirement: R-RESET
    stimulus: "在 A 与 D 通道均存在已接受但未交付事务的状态下（例如保持 auto_out_a_ready=0 已接受至少一个 A 请求、D 通道已接受尚待出现的响应），按待确认的复位合同施加 reset 边沿并观察复位期间与释放后首个周期的新事务；当前复位合同未确认，不把 RTL 的异步清零行为当作合法刺激的独立依据。"
    expected: "待设计负责人确认：复位生效沿（同步/异步）、在途 A/D 事务是取消还是保留、复位期间接口 valid/ready 义务以及释放后首拍是否允许新事务；确认前没有独立 expected，不得把队列清空或 ready 变高现象判为正确。"
    oracle: "无独立 oracle（R-RESET basis=open）；仅有 RTL 实现观察，不能作为 confirmed 正确性依据。"
    completion: "仅在取得独立复位合同后定义成对实验与终态比较；当前保持 deferred/gap，不计为已验证。"
    status: deferred
    reason: "复位生效沿、在途取消/保留与复位期间 IO 义务均缺独立合同（R-RESET open），不能把实现观察当作正确性依据。"
  - id: OOD-UPSTREAM-PROTOCOL
    requirement: R-A-FORWARD
    stimulus: "上游生成违反 TL 协议的 A 请求（非法 opcode/size 编码、地址未对齐、source 唯一性冲突、valid/bits 中途撤销、flush/redirect 取消等）或系统级仲裁/响应匹配动作。"
    expected: "不属于本层 ICacheBuffer 的检查义务：本层只搬运字段并做常量改写，不检查或生成 TL 请求，也不做 outstanding/匹配/flush；不构造此类激励作为本层功能反例。"
    oracle: "无本层 oracle；由 L1I/L2 与协议检查层承接。"
    completion: "不在本层执行；系统级与协议层验证承接，若需纳入须另行要求。"
    status: out-of-domain
    reason: "设计规格将上游请求合法性、TL 协议语义、响应匹配/outstanding 与 flush/redirect 划为上下游责任，本层无对应端口或逻辑。"
  - id: OOD-DOWNSTREAM-RESPONSE
    requirement: R-D-FORWARD
    stimulus: "下游产生需要响应匹配、按 source 重排/合并/去重、重试或错误注入语义的 D 响应；或期望本层根据 outstanding 表过滤响应。"
    expected: "本层不维护按 source 的 outstanding 表，不做响应匹配、重排、合并、去重或错误处理；未由本层定义正确行为，不纳入本层功能检查。"
    oracle: "无本层 oracle；由 L2 与上层响应消费及协议验证承接。"
    completion: "不在本层执行；由上层承接。"
    status: out-of-domain
    reason: "响应匹配、按 source outstanding、重排/合并/去重与协议错误处理属于 L2/上层责任，本层无对应逻辑。"
```

## 未分类项、观察盲区与残余

| 项目 | 类型 | 当前处置与依据 | 关闭条件 / next_action |
|---|---|---|---|
| A 通道 mask/data（O-A-MASK/O-A-DATA） | 未导出字段 / gap | A-INTERNAL-MASK-DATA deferred；顶层无端口，无独立消费者合同，不能读取内部 RAM 自证 | 取得消费者合同并明确是否需导出/观察；否则保留未证明 |
| D 通道 param/size/sink（O-D-PARAM/O-D-SIZE/O-D-SINK） | 未导出字段 / gap | D-INTERNAL-PARAM-SIZE-SINK deferred；顶层无端口，无独立消费者合同 | 取得消费者合同并明确字段裁剪责任与观察方式 |
| 在途复位（R-RESET） | 开放语义 / gap | RESET-INFLIGHT deferred；生效沿、取消/保留与复位期间 IO 义务未确认 | 设计负责人确认同步/异步与在途处置后补成对实验 |
| A 容量与满条件 | RTL 推断 / gap | A-BUFFER 的 active 场景只比较握手守恒与排空；容量=4、两级满条件列为 gap | 设计负责人确认 TLBuffer 容量、时延与背压合同后转 confirmed 或修订 |
| D 容量与满可达性 | RTL 推断 / gap | D-BUFFER 的 active 场景只比较接受/输出守恒；out.d ready 恒 1、full 不可达、在途至多 2 项列为 gap | 设计负责人确认容量与满状态可达性，或提供结构分析依据 |
| 合法输入域 | open | 上游/下游 producer-consumer 合同 TODO；场景使用端口合法保持与任意字段值构造激励，但不把端口形状当作合法域全集证明 | 提供 producer/consumer 接口合同后复核全部场景前置条件 |
| 时延与同拍直通边界 | RTL 推断 | 仅作为候选观察记录（valid 由队列状态产生，无输入同拍直通；每项依次经两级），不作为 confirmed 断言 | 确认时延/背压合同后再决定是否收严完成窗口 |
| 非法协议输入、flush/redirect、系统级仲裁 | out-of-domain | 由 OOD-UPSTREAM-PROTOCOL、INDEP-CONCURRENT 出域项承接；不构造为本层功能反例 | 系统/协议层验证承接 |
| 下游响应匹配、outstanding、重排/合并/去重 | out-of-domain | 由 OOD-DOWNSTREAM-RESPONSE 承接；本层无对应逻辑 | L2/上层响应消费验证承接 |

- 未分类项核对：A/D 导出输入字段均已映射到场景或残余表；A 内部 mask/data、D 内部 param/size/sink 两个观察盲区单列；无“其他”类兜底。除上表列出的开放语义与出域责任外，本轮没有未分类的顶层端口字段。
- 禁止副作用：所有 active 场景的 completion 都要求排空后有限空闲窗口内无额外 auto_out_a_valid 握手或 auto_in_d_valid 有效拍，且不伪造、不覆盖、不重复已接受项；跨通道场景另要求无字段串扰。

## 实现与检查接口（后续阶段）

- 本阶段不编写测试、不运行 DUT、不填写 pass/fail；后续阶段应让每个 active 场景对应真实 Toffee 测试入口与场景标签，并实现独立输入历史 FIFO、逐拍采样与完成义务；deferred/gap 场景不得被误收集为 PASS。
- 后续 coverage 实现与 tests 内的一致性自检需对账：design 规格的 8 个 behavior_groups、9 条 requirements 与本文件的 behavior_matrix/scenarios 全覆盖；matrix 的 scenario 均存在于 scenarios；非 planned 矩阵状态和非 active 场景必须有非空 reason；active 场景有真实运行节点且完成独立比较后才可记录 pass/fail。
- 一致性自检通过只证明账目关联一致，不证明 oracle、实际比较或行为全集正确；实际结果由后续同轮真实运行和报告给出。

## 退出与残余

- 本阶段退出条件：每条要求有场景或明确范围承接，active 场景的 stimulus/expected/oracle/completion 使用硬件事务语义可执行描述，deferred/gap/out-of-domain 给出 reason 与关闭条件，矩阵仅使用 planned/gap/na/out-of-domain。
- 当前所有 active 场景均为 planned，尚未执行；A mask/data、D param/size/sink、在途复位、A 精确容量/满条件与 D 满可达性保持 gap/deferred，未确认前不声称 PASS。
- 后续运行若出现合法激励下真实设计失败，保留 FAIL 并归因；验证设施错误先修复；不得通过删 bin、降低目标、扩大排除或删除难验行为取得绿色结果。
