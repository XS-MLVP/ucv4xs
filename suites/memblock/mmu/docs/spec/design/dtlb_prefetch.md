# TLB_3 设计规格

基线 `public-9b0eeb0a5`，DefaultConfig，单核。真实顶层 `TLB_3`。RTL 文件 `TLB_3.sv`，SHA-256 为 `dee6961fb1e1dfa712cfeb58e11229c162bf4fa5f06c93e01be139cd1151f1e5`。

| 参考规格 | 输入文件 SHA-256 |
|---|---|
| `TLB_3_design_document_zh.md` | `46f8c54338fc1d1cc8bb0fdbe16c578753a5240e0cc24b26b5c6330ff9ecd70d` |

## 文档摘要

**模块职责**

TLB_3 并行处理三路数据地址查询，返回物理地址、内存类型、缺失和读异常，向页表遍历器（PTW）提出补查，并向物理保护检查器（PMP）提供地址与模式。

**输入与生产者**

- 请求方提供虚拟地址和硬件预取标志；PTW 广播翻译结果。
- 特权控制端提供配置与栅栏，提交端提供重定向及待处理指针。

**输出与消费者**

- 原请求方按路读取结果，PMP 同拍取址；PTW 采样各路有效补查。

**关键概念**

- **缺失**：一次查询已经响应，但可能还需补查或重发。缺失不保证 PTW 请求有效。
- **旁路**：查询与返回同时匹配时，下一拍可直接使用返回数据，不依赖表项写入成功。

**关键延迟与容量**

- 典型时延：查询到响应一拍；配置、栅栏经两级寄存。外部遍历时延未定。
- 吞吐与容量：每拍最多三查、三响应、一路返回；48 项全相联存储，共享一个客户物理地址（GPA）跟踪记录。

**验证范围**

计划检查并发、配置时序、地址与异常、补查去重、回填竞争及复位恢复。未执行动态验证或证明。

**开放项**

OPEN-ENV、OPEN-VERIFY 分别跟踪系统配合条件和执行证据。

## 设计概览

### 职责与边界

模块只完成本地查询并给出补查指示。页表遍历、缺失重发、保护裁决和错误处置由外部承担。三路编号贯穿入口和输出，单一返回广播给三路比较器。没有事务 ID 回送或完成确认。

### 事务模型

1. **产生**：请求方在采样沿前建立各路有效、地址和来源；返回方独立建立有效及页表数据。
2. **接受**：非复位上升沿以每路有效直接接受，表读也在该沿取样。没有 ready、排队等待或跨拍保持义务；连续有效代表连续请求。
3. **处理**：查询表项并比对并发返回，按翻译配置选择地址、检查权限；缺失再检查是否已有返回或需要重放。
4. **完成**：下一拍原请求方与 PMP 按有效消费，目标 PTW 只在补查有效时取样；对端实际接受不可回读。PTW 返回另行按有效采集，不自动向原请求方再送一次响应。
5. **取消与恢复**：异步复位优先清有效。重定向影响 GPA 和故障项，栅栏影响表项和回填，两者均不截断常规响应有效流水。外部负责丢弃错误路径结果并重试存活缺失。

### 数据与控制通路

| 逻辑接口 | 生产者 / 消费者 | 方向 | 事务阶段 | 有效与背压约束 |
| --- | --- | --- | --- | --- |
| `clk` | 时钟源 / DUT | 输入 | 采样 | 上升沿 |
| `rst` | 复位源 / DUT | 输入 | 恢复 | 高有效异步清控制 |
| `fence` | 特权端 / DUT | 输入 | 失效 | 有效随参数延迟，无应答 |
| `cfg` | CSR / DUT | 输入 | 配置 | 每拍采集，无握手 |
| `query` | 请求方 / DUT | 输入 | 接受 | 各路独立有效，无背压 |
| `result` | DUT / 请求方 | 输出 | 消费 | 有效即取，无保持 |
| `redirect` | 提交端 / DUT | 输入 | 恢复 | 有效及索引组合判断 |
| `walk` | DUT / PTW | 输出 | 目标接受 | 有效即发，无确认 |
| `fill` | PTW / DUT | 输入 | 返回 | 有效即采，写入另判 |
| `protect` | DUT / PMP | 输出 | 检查 | 按路有效，模式连续驱动 |
| `pending` | ROB / DUT | 输入 | 重放 | 实时指针，无有效位 |

query 的页号同时送表读及 fill 比较，偏移随请求保存。result 和 protect 共享选址。walk 只携带页号、阶段和来源等元数据；异常随 result 返回，不由 protect 反馈。

### 关键资源与冲突

| 资源 | 类型 / 容量 | 写入 / 产生 | 读取 / 消费 | 冲突 / 优先级 | 观测点 |
| --- | --- | --- | --- | --- | --- |
| 请求记录 | 三路各一拍 | 有效采样 | 下拍输出 | 旧结果消费与新请求并行，空拍撤有效 | result |
| 返回历史 | 一拍有效及数据 | fill 有效 | 旁路和去重 | 连续返回逐拍替换，空拍不延长有效 | result、walk |
| 翻译表 | 48 路，三读一写 | 允许回填 | 按阶段和标签读 | 满时按树形替换，不阻塞读；多命中拒绝 | 重查缺失 |
| GPA 记录 | 单个 VPN 及阶段 | 符合条件的客户故障 | 匹配重查或清除 | 同时申请按路2、1、0优先 | walk 抑制 |

### 时序与状态

按沿前采样计，周期 t 的查询对应 t+1 的结果；输出无可停顿缓冲。配置在 t 采样后于 t+2 供逻辑使用，故相邻请求跨配置变化时读表和响应可能看到不同版本。复位清结果、保护及补查有效来源，不保证无效数据为零。释放后首沿即可采样；建议复位期间先送至少两拍稳定配置和无效栅栏。外部可观察阶段码见附录 B。

```mermaid
flowchart LR
    Q[query] --> T[并行查表]
    F[fill] --> B[返回比对]
    F --> W[写入门控] --> T
    C[cfg 与 fence] --> W
    C --> T
    T --> M[选址与权限]
    B --> M
    M --> R[result 与 protect]
    M --> D[缺失去重]
    B --> D
    G[redirect 与 pending] --> D
    D --> P[walk]
```

## 功能行为

### P-PIPE：三路采样和结果交付

**激励条件**：复位低，在任意路建立 query 有效，允许同拍三路和连续拍不同地址。

**处理过程**：仅有效路保存地址、预取标志和当时延迟后的虚拟化位；每路有效每拍更新。查询 VPN 取地址高38位，读表无需目标许可。

**输出与状态结果**：result 与 protect 有效均为对应入口有效延迟一拍，地址一致，即使缺失或异常也发出有效。消费者须另判结果是否可用。

**时延与顺序**：每路按拍保序，下一拍旧结果可与新接受重叠；无出队等待，输出不为慢消费者保留。

**边界与恢复**：空拍后有效撤销，旧载荷可能保留。复位异步取消三路有效，无历史请求自动恢复；重定向和栅栏不直接屏蔽有效。

**配置裁剪**：无响应反压接口；protect 模式统一取实时的两级延迟数据特权模式，不随每笔请求锁存。

**证据**：E-PRE、E-PIPE、E-RESET、E-OUT、E-CONNECT、E-REL-BBE8745045CA、E-REL-E3D4DF7F4F85。

### P-XLATE：地址、内存类型和读异常

**激励条件**：有效查询，分别配置普通、虚拟化和直达访问，提供已知页表权限与内存类型。

**处理过程**：非机器数据模式且普通访问的主机页表模式为8或9，或非机器数据模式且虚拟访问的 VS、G 至少一个模式为8或9，才启用翻译。以请求保存的虚拟化位配合响应时延迟配置判定。启用时选旁路优先的36位物理页号拼低12位偏移。一级读要求 A 和可读或 MXR 许可执行页，用户访问要求 U，监督访问用户页要求 SUM；虚拟访问用 VS 的 SUM，一级 MXR 可合并虚拟 MXR。二级也查 A、读或主机 MXR 许可的执行权限。

**输出与状态结果**：有效阶段的访问故障 AF 优先，其次一级页故障 PF，再次客户页故障 GPF；一级假项和非叶项抑制一级 PF。阶段码0、1取一级 PBMT，2取二级，3优先非零一级否则取二级。翻译开启而表和旁路都未命中时报缺失；另有 P-WALK 的 GPF 补查路径。

**时延与顺序**：权限与地址在一拍响应窗口组合给出。比较物理地址须保护有效且非缺失、无异常，不能把未命中时的载荷当作成功翻译。

**边界与恢复**：权限或页表模式变化并非逐请求快照；跨配置事务的外部隔离见 OPEN-ENV。复位后仅检查新有效结果。

**配置裁剪**：翻译关闭时地址取原地址低48位，PBMT 为零，翻译异常和普通缺失不生效。命令固定读，完整地址预检、特殊虚拟指令和取指关闭；PMM 不会经完整地址预检产生故障。

**证据**：E-PRE、E-RESET、E-SELECT、E-PIPE、E-CONNECT、E-OUT、E-REL-C311470C3E07、E-REL-E3D4DF7F4F85。

### P-WALK：返回旁路、补查去重与 GPA 竞争

**激励条件**：query 与 fill 同拍或相邻拍出现，或有效查询缺失、命中但产生 GPF。pending、redirect 按当前输入及已采历史参与判断。

**处理过程**：有效返回与入口阶段一致才可能旁路。按页级、N 位和标签比较地址，普通翻译核 ASID 或全局位及子页选择，仅 G 阶段核 VMID，虚拟一级或联合路径核 VMID 和虚拟 ASID 或全局位。下一拍匹配返回覆盖表读数据。补查则用已保存请求与当前和前一拍有效返回分别比较，任一覆盖或需要重放都抑制发送。

**输出与状态结果**：walk 有效要求该路结果有效且缺失，并通过去重及 GPA 限制；发出原 VPN、阶段、来源和以命中 GPF 指示的取 GPA 标志。命中 GPF 在非仅 G、非硬件预取、无旁路、无匹配 GPA 回应且未被上一拍相关重定向排除时也报缺失。缺失可与 walk 无效同时出现。

**时延与顺序**：响应拍可同时发补查；当前返回能抑制补查但不直接改写该拍结果。fill 按有效保存一拍，独立于写表许可。没有内部等待队列，之后由请求方重试。

**边界与恢复**：新 GPA 候选还要求无占用、无相关当前重定向；无清除条件时 pending 各位全零可登记，否则请求重放并抑制发送。占用且无 GPA 回应标志时阻挡不同 VPN 或阶段的补查。匹配 GPF 重查使用已到的 GPA、相关重定向、多命中、登记伴随快速旁路后的清理或计数满可释放记录。9 位计数在占用且有效取 GPA 返回时累加，登记、清理或满时优先清零，不能当作周期超时。异步复位清占用和历史有效。

**配置裁剪**：硬件预取不走上述 GPF 追加缺失与登记路径，普通未命中仍可发出。外部 PTW 接受能力及重试进展见 OPEN-ENV。

**证据**：E-PRE、E-SELECT、E-PIPE、E-RESET、E-OUT、E-CONNECT。

### P-STORE：表项回填、失效与复位恢复

**激励条件**：有效 fill、查询命中、栅栏、配置变化或重定向，可与三路读并发。

**处理过程**：只在返回非取 GPA、没有现存或当拍新 GPA 需求、延迟栅栏无效且延迟的三个页表变化及虚拟化变化标志均低时允许写。存储按阶段、上下文、页级标签和子页匹配。47 位树形替换信息按触碰更新，路0触碰在登记回填时优先使用回填路，后续触碰在前者结果上更新。

**输出与状态结果**：后续查询可见新映射。多命中不作为正常表命中，并用多命中掩码清理冲突项。普通栅栏按地址、标识及虚拟化范围选择，虚拟和客户物理栅栏有独立筛选；客户物理栅栏的全标识分支清含虚拟阶段的项，指定标识时还比对 VMID。

**时延与顺序**：栅栏和配置连续经过两级寄存后参与写入沿判断。返回拍的即时数据可由 P-WALK 旁路；要验证持久写入，应隔开返回历史再查。变化标志阻止当次写入，不能据此推断所有旧项清空。

**边界与恢复**：同路写可避开普通清除掩码，不能绕过多命中掩码。复位异步清48个有效位和替换信息，不承诺载荷擦零；延迟链无复位，释放前需排空旧控制。空表正常接收，满表替换而非等待。

**配置裁剪**：关闭故障刷新时，重定向故障清理掩码不生效，仍可栅栏失效。开启时，无 GPA 占用且无新需求的重定向或占用时满足索引冲刷条件的重定向可触发该掩码。

**证据**：E-PRE、E-SELECT、E-CONNECT、E-RESET、E-REL-B5D3B9438FC6、E-REL-BBE8745045CA、E-REL-6065BABEB03A、E-REL-108C6FA92EFF。

## 验证策略与 Testplan

### 验证策略

用逐拍断言捕捉有效错位，按路记分板比对参考翻译，另存两拍返回窗口及表项模型，避免将瞬时旁路误判为持续命中。

**优先级原则**

- P0：错址、漏故障、丢请求及失效后旧映射复活。
- P1：多路竞争、重复补查和配置边界。
- P2：稀有组合的分箱分析。

### 验证架构与采样点

| 组件 | 责任 | 输入 / 输出 | 采样点或工件 |
| --- | --- | --- | --- |
| stimulus | 构造合法页表及相邻返回 | query、fill、cfg | 沿前向量 |
| monitor | 按路记录输入输出及复位 | result、protect、walk | 每沿和异步复位事件 |
| checker | 比较页号、异常和重放 | 参考模型与记录 | 逐拍差异表 |
| formal harness | 限定已知历史并绑定局部属性 | 顶层接口 | 证明及反例报告 |

### 功能分组

`<FG-API>`

- FC-PIPE：接口与周期关系。

`<FG-CORE>`

- FC-DATA：地址翻译和权限。
- FC-WALK：补查与竞争。

`<FG-RECOVERY>`

- FC-TABLE：持久映射与失效。

### Testplan

| 优先级 | FC | CK | Style | 关联行为 | 检查机制 | 激励 / 前置条件 | 可观察结果 | Coverage / 场景 | 关闭标准 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | FC-PIPE | CK-ENV | Assume | P-PIPE | 输入监视 | 配置预热，三路独立激励 | 沿前有效输入已知 | COV-PIPE / CASE-NORMAL | 输入违规零次 |
| P0 | FC-PIPE | CK-PIPE | Assert | P-PIPE | 时序断言 | 连续三路后插空拍 | 次拍有效向量及保护地址一致 | COV-PIPE / CASE-NORMAL | 各路零错拍 |
| P0 | FC-DATA | CK-DATA | Seq | P-XLATE | 翻译模型 | 改变模式、权限、偏移和 PBMT | 比对直达、翻译地址与异常优先级 | COV-DATA / CASE-NORMAL | 所有有效样本零差异 |
| P0 | FC-WALK | CK-WALK | Seq | P-WALK | 历史记分板 | 同页返回错开零到两拍，注入 GPF 和重定向 | 比对旁路页号、缺失、补查及来源 | COV-WALK / CASE-BOUNDARY | 零漏发或重复发出 |
| P1 | FC-WALK | CK-BLOCK | Cover | P-WALK | 交叉覆盖 | 占用时送异页或并发返回 | 有效缺失但补查受抑 | COV-WALK / CASE-BOUNDARY | 每种抑制样本至少一次 |
| P0 | FC-TABLE | CK-TABLE | Seq | P-STORE | 表项模型 | 预填后加入延迟栅栏、变化、复位 | 隔拍重查与模型一致 | COV-TABLE / CASE-RECOVERY | 无旧命中及误写 |

### Coverage Summary

| Coverage ID | 目标行为 | 观察事件 | 重要取值 / 分箱 | 依赖 / 交叉 | 非法 / 忽略条件 | 有效性保护 | 关闭标准 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| COV-PIPE | P-PIPE | 每个历史有效的采样沿 | 零至三路 | 连续与空拍 | 忽略复位跨度 | CK-ENV、CK-PIPE 通过 | 每箱至少一次 | Planned |
| COV-DATA | P-XLATE | 有效直达或已知命中响应 | 直达、成功、AF、PF、GPF | 阶段与 MXR | 忽略无关数据 | CK-DATA 通过 | 合法箱全命中 | Planned |
| COV-WALK | P-WALK | 有效查询响应，受抑箱按有效缺失且 walk 无效采样 | 旁路、发出、返回去重、GPA 冲突、重放 | 返回间隔与预取 | 排除无效响应 | CK-WALK 通过 | 各箱一次并留波形 | Planned |
| COV-TABLE | P-STORE | 隔离返回后的有效重查 | 空、满、失效、复位、禁止写 | 回填与控制重叠 | 排除旁路污染 | CK-TABLE 通过 | 各箱至少一次 | Planned |

## 形式化属性契约

### 契约边界与执行条件

| 项目 | 约束或定义 | 依据 / 状态 |
| --- | --- | --- |
| 时钟与复位 | clk 上升沿，rst 高异步，释放避开边沿 | E-RESET |
| X 态与未知值 | 预热两拍，禁止有效输入未知，屏蔽无效载荷 | OPEN-ENV |
| 公平性与等待界限 | 不假定遍历有固定返回界限 | OPEN-ENV |
| Harness 边界 | 顶层输入约束，观察三类输出 | OPEN-VERIFY |

### 属性实现状态

| CK | 类型 | 契约 | 当前实现 | 属性状态 | 签核状态 |
| --- | --- | --- | --- | --- | --- |
| CK-ENV | Assume | P-PIPE 输入合法 | 文字约束 | Planned | OPEN |
| CK-PIPE | Assert | P-PIPE 逐路延迟及复位 | 周期契约 | Planned | OPEN |
| CK-BLOCK | Cover | P-WALK 受抑可达 | 事件定义 | Planned | OPEN |

### Assume

CK-ENV 对 P-PIPE 假设时钟连续，复位期间配置已建立且无旧栅栏，query 和 fill 有效拍字段稳定且已知。保证页表返回上下文合法；不约束输出有效或命中。

### Assert

CK-PIPE 对 P-PIPE 要求 rst 置位后稳定观察时 result、protect、walk 均无效；否则自上次采样未复位时，逐路 result 与 protect 有效等于前拍 query 有效，且有效时二者地址相同。连续请求、缺失和栅栏均不豁免。

### Cover

CK-BLOCK 对 P-WALK 在有效缺失且无补查时按返回覆盖、非零指针重放、异页 GPA 阻挡分箱，交叉来源并保存可达轨迹，与 COV-WALK 核对，无须等待 PTW 完成。

## Sign-off 与开放项

### 开放项

| ID | 缺口或问题 | 影响 | 关闭动作与所需证据 | 状态 |
| --- | --- | --- | --- | --- |
| OPEN-ENV | 未提供对端接收、返回合法性、配置切换隔离及重试协议 | 无法保证端到端进展及跨配置一致性 | 获取集成时序契约和并发重试波形，确认复位预热 | Open |
| OPEN-VERIFY | 尚无执行工件 | 复杂竞争及异常组合未证明 | 实现检查，归档仿真、综合、回归、属性编译、证明及覆盖报告 | Open |

### 签核状态

| 项目 | 状态 | 依据 |
| --- | --- | --- |
| I/O mapping | Pass | 附录 A 与 E-RTL-PORTS |
| Testplan | Review | 附录 D 追溯 |
| Formal / assertion | Unrun | OPEN-VERIFY |
| Regression / coverage | Unrun | OPEN-VERIFY |
| 当前文档状态 | Review | OPEN-ENV、OPEN-VERIFY |

## 附录 A：I/O 定义与接口约束

| IO-ID | 正文逻辑接口 | 源字段 / 端口分组 | 定义位置 | 方向 / 位宽 | 配置状态 | 精确 RTL I/O | 协议 / 对端 | 证据 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
|IO-000|clk|时基|inputs/TLB_3/TLB_3.sv:47|I/1|Generated|clock|上升沿|E-RTL-PORTS|
|IO-001|rst|复位|inputs/TLB_3/TLB_3.sv:48|I/1|Generated|reset|异步高|E-RTL-PORTS|
|IO-002|fence|栅栏|inputs/TLB_3/TLB_3.sv:49|I/1|Generated|io_sfence_valid|有效脉冲|E-RTL-PORTS|
|IO-003|fence|范围|inputs/TLB_3/TLB_3.sv:50|I/1|Generated|io_sfence_bits_rs1|随栅栏|E-RTL-PORTS|
|IO-004|fence|范围|inputs/TLB_3/TLB_3.sv:51|I/1|Generated|io_sfence_bits_rs2|随栅栏|E-RTL-PORTS|
|IO-005|fence|地址|inputs/TLB_3/TLB_3.sv:52|I/50|Generated|io_sfence_bits_addr|随栅栏|E-RTL-PORTS|
|IO-006|fence|标识|inputs/TLB_3/TLB_3.sv:53|I/16|Generated|io_sfence_bits_id|随栅栏|E-RTL-PORTS|
|IO-007|fence|类型|inputs/TLB_3/TLB_3.sv:54|I/1|Generated|io_sfence_bits_hv|随栅栏|E-RTL-PORTS|
|IO-008|fence|类型|inputs/TLB_3/TLB_3.sv:55|I/1|Generated|io_sfence_bits_hg|随栅栏|E-RTL-PORTS|
|IO-009|cfg|主机|inputs/TLB_3/TLB_3.sv:56|I/4|Generated|io_csr_satp_mode|CSR逐拍|E-RTL-PORTS|
|IO-010|cfg|主机|inputs/TLB_3/TLB_3.sv:57|I/16|Generated|io_csr_satp_asid|CSR逐拍|E-RTL-PORTS|
|IO-011|cfg|主机|inputs/TLB_3/TLB_3.sv:58|I/1|Generated|io_csr_satp_changed|变化指示|E-RTL-PORTS|
|IO-012|cfg|VS|inputs/TLB_3/TLB_3.sv:59|I/4|Generated|io_csr_vsatp_mode|CSR逐拍|E-RTL-PORTS|
|IO-013|cfg|VS|inputs/TLB_3/TLB_3.sv:60|I/16|Generated|io_csr_vsatp_asid|CSR逐拍|E-RTL-PORTS|
|IO-014|cfg|VS|inputs/TLB_3/TLB_3.sv:61|I/1|Generated|io_csr_vsatp_changed|变化指示|E-RTL-PORTS|
|IO-015|cfg|G级|inputs/TLB_3/TLB_3.sv:62|I/4|Generated|io_csr_hgatp_mode|CSR逐拍|E-RTL-PORTS|
|IO-016|cfg|G级|inputs/TLB_3/TLB_3.sv:63|I/16|Generated|io_csr_hgatp_vmid|CSR逐拍|E-RTL-PORTS|
|IO-017|cfg|G级|inputs/TLB_3/TLB_3.sv:64|I/1|Generated|io_csr_hgatp_changed|变化指示|E-RTL-PORTS|
|IO-018|cfg|MBMC|inputs/TLB_3/TLB_3.sv:65|I/1|Generated|io_csr_mbmc_BME|CSR逐拍|E-RTL-PORTS|
|IO-019|cfg|MBMC|inputs/TLB_3/TLB_3.sv:66|I/1|Generated|io_csr_mbmc_CMODE|CSR逐拍|E-RTL-PORTS|
|IO-020|cfg|权限|inputs/TLB_3/TLB_3.sv:67|I/1|Generated|io_csr_priv_mxr|CSR逐拍|E-RTL-PORTS|
|IO-021|cfg|权限|inputs/TLB_3/TLB_3.sv:68|I/1|Generated|io_csr_priv_sum|CSR逐拍|E-RTL-PORTS|
|IO-022|cfg|权限|inputs/TLB_3/TLB_3.sv:69|I/1|Generated|io_csr_priv_vmxr|CSR逐拍|E-RTL-PORTS|
|IO-023|cfg|权限|inputs/TLB_3/TLB_3.sv:70|I/1|Generated|io_csr_priv_vsum|CSR逐拍|E-RTL-PORTS|
|IO-024|cfg|虚拟化|inputs/TLB_3/TLB_3.sv:71|I/1|Generated|io_csr_priv_virt|CSR逐拍|E-RTL-PORTS|
|IO-025|cfg|虚拟化|inputs/TLB_3/TLB_3.sv:72|I/1|Generated|io_csr_priv_virtChanged|变化指示|E-RTL-PORTS|
|IO-026|cfg|虚拟化|inputs/TLB_3/TLB_3.sv:73|I/1|Generated|io_csr_priv_fenceVirt|CSR逐拍|E-RTL-PORTS|
|IO-027|cfg|特权|inputs/TLB_3/TLB_3.sv:74|I/1|Generated|io_csr_priv_spvp|CSR逐拍|E-RTL-PORTS|
|IO-028|cfg|特权|inputs/TLB_3/TLB_3.sv:75|I/2|Generated|io_csr_priv_imode|CSR逐拍|E-RTL-PORTS|
|IO-029|cfg|特权|inputs/TLB_3/TLB_3.sv:76|I/2|Generated|io_csr_priv_dmode|CSR逐拍|E-RTL-PORTS|
|IO-030|cfg|刷新|inputs/TLB_3/TLB_3.sv:77|I/1|Generated|io_csr_pfRefresh_enable|CSR逐拍|E-RTL-PORTS|
|IO-031|cfg|PMM|inputs/TLB_3/TLB_3.sv:78|I/2|Generated|io_csr_pmm_mseccfg|CSR逐拍|E-RTL-PORTS|
|IO-032|cfg|PMM|inputs/TLB_3/TLB_3.sv:79|I/2|Generated|io_csr_pmm_menvcfg|CSR逐拍|E-RTL-PORTS|
|IO-033|cfg|PMM|inputs/TLB_3/TLB_3.sv:80|I/2|Generated|io_csr_pmm_henvcfg|CSR逐拍|E-RTL-PORTS|
|IO-034|cfg|PMM|inputs/TLB_3/TLB_3.sv:81|I/2|Generated|io_csr_pmm_hstatus|CSR逐拍|E-RTL-PORTS|
|IO-035|cfg|PMM|inputs/TLB_3/TLB_3.sv:82|I/2|Generated|io_csr_pmm_senvcfg|CSR逐拍|E-RTL-PORTS|
|IO-036|query|路0|inputs/TLB_3/TLB_3.sv:83|I/1|Generated|io_requestor_0_req_valid|有效即收|E-RTL-PORTS|
|IO-037|query|路0|inputs/TLB_3/TLB_3.sv:84|I/50|Generated|io_requestor_0_req_bits_vaddr|随请求|E-RTL-PORTS|
|IO-038|query|路0|inputs/TLB_3/TLB_3.sv:85|I/1|Generated|io_requestor_0_req_bits_fromHwPrefetch|随请求|E-RTL-PORTS|
|IO-039|result|路0|inputs/TLB_3/TLB_3.sv:86|O/1|Generated|io_requestor_0_resp_valid|有效即取|E-RTL-PORTS|
|IO-040|result|路0|inputs/TLB_3/TLB_3.sv:87|O/48|Generated|io_requestor_0_resp_bits_paddr_0|随响应|E-RTL-PORTS|
|IO-041|result|路0|inputs/TLB_3/TLB_3.sv:88|O/2|Generated|io_requestor_0_resp_bits_pbmt_0|随响应|E-RTL-PORTS|
|IO-042|result|路0|inputs/TLB_3/TLB_3.sv:89|O/1|Generated|io_requestor_0_resp_bits_miss|随响应|E-RTL-PORTS|
|IO-043|result|路0|inputs/TLB_3/TLB_3.sv:90|O/1|Generated|io_requestor_0_resp_bits_excp_0_gpf_ld|随响应|E-RTL-PORTS|
|IO-044|result|路0|inputs/TLB_3/TLB_3.sv:91|O/1|Generated|io_requestor_0_resp_bits_excp_0_pf_ld|随响应|E-RTL-PORTS|
|IO-045|result|路0|inputs/TLB_3/TLB_3.sv:92|O/1|Generated|io_requestor_0_resp_bits_excp_0_af_ld|随响应|E-RTL-PORTS|
|IO-046|query|路1|inputs/TLB_3/TLB_3.sv:93|I/1|Generated|io_requestor_1_req_valid|有效即收|E-RTL-PORTS|
|IO-047|query|路1|inputs/TLB_3/TLB_3.sv:94|I/50|Generated|io_requestor_1_req_bits_vaddr|随请求|E-RTL-PORTS|
|IO-048|query|路1|inputs/TLB_3/TLB_3.sv:95|I/1|Generated|io_requestor_1_req_bits_fromHwPrefetch|随请求|E-RTL-PORTS|
|IO-049|result|路1|inputs/TLB_3/TLB_3.sv:96|O/1|Generated|io_requestor_1_resp_valid|有效即取|E-RTL-PORTS|
|IO-050|result|路1|inputs/TLB_3/TLB_3.sv:97|O/48|Generated|io_requestor_1_resp_bits_paddr_0|随响应|E-RTL-PORTS|
|IO-051|result|路1|inputs/TLB_3/TLB_3.sv:98|O/2|Generated|io_requestor_1_resp_bits_pbmt_0|随响应|E-RTL-PORTS|
|IO-052|result|路1|inputs/TLB_3/TLB_3.sv:99|O/1|Generated|io_requestor_1_resp_bits_miss|随响应|E-RTL-PORTS|
|IO-053|result|路1|inputs/TLB_3/TLB_3.sv:100|O/1|Generated|io_requestor_1_resp_bits_excp_0_gpf_ld|随响应|E-RTL-PORTS|
|IO-054|result|路1|inputs/TLB_3/TLB_3.sv:101|O/1|Generated|io_requestor_1_resp_bits_excp_0_pf_ld|随响应|E-RTL-PORTS|
|IO-055|result|路1|inputs/TLB_3/TLB_3.sv:102|O/1|Generated|io_requestor_1_resp_bits_excp_0_af_ld|随响应|E-RTL-PORTS|
|IO-056|query|路2|inputs/TLB_3/TLB_3.sv:103|I/1|Generated|io_requestor_2_req_valid|有效即收|E-RTL-PORTS|
|IO-057|query|路2|inputs/TLB_3/TLB_3.sv:104|I/50|Generated|io_requestor_2_req_bits_vaddr|随请求|E-RTL-PORTS|
|IO-058|query|路2|inputs/TLB_3/TLB_3.sv:105|I/1|Generated|io_requestor_2_req_bits_fromHwPrefetch|随请求|E-RTL-PORTS|
|IO-059|result|路2|inputs/TLB_3/TLB_3.sv:106|O/1|Generated|io_requestor_2_resp_valid|有效即取|E-RTL-PORTS|
|IO-060|result|路2|inputs/TLB_3/TLB_3.sv:107|O/48|Generated|io_requestor_2_resp_bits_paddr_0|随响应|E-RTL-PORTS|
|IO-061|result|路2|inputs/TLB_3/TLB_3.sv:108|O/2|Generated|io_requestor_2_resp_bits_pbmt_0|随响应|E-RTL-PORTS|
|IO-062|result|路2|inputs/TLB_3/TLB_3.sv:109|O/1|Generated|io_requestor_2_resp_bits_miss|随响应|E-RTL-PORTS|
|IO-063|result|路2|inputs/TLB_3/TLB_3.sv:110|O/1|Generated|io_requestor_2_resp_bits_excp_0_gpf_ld|随响应|E-RTL-PORTS|
|IO-064|result|路2|inputs/TLB_3/TLB_3.sv:111|O/1|Generated|io_requestor_2_resp_bits_excp_0_pf_ld|随响应|E-RTL-PORTS|
|IO-065|result|路2|inputs/TLB_3/TLB_3.sv:112|O/1|Generated|io_requestor_2_resp_bits_excp_0_af_ld|随响应|E-RTL-PORTS|
|IO-066|redirect|冲刷|inputs/TLB_3/TLB_3.sv:113|I/1|Generated|io_redirect_valid|有效即判|E-RTL-PORTS|
|IO-067|redirect|级别|inputs/TLB_3/TLB_3.sv:114|I/1|Generated|io_redirect_bits_level|随重定向|E-RTL-PORTS|
|IO-068|redirect|索引|inputs/TLB_3/TLB_3.sv:115|I/1|Generated|io_redirect_bits_robIdx_flag|随重定向|E-RTL-PORTS|
|IO-069|redirect|索引|inputs/TLB_3/TLB_3.sv:116|I/8|Generated|io_redirect_bits_robIdx_value|随重定向|E-RTL-PORTS|
|IO-070|redirect|索引|inputs/TLB_3/TLB_3.sv:117|I/1|Generated|io_redirect_bits_robIdx_isFormer|随重定向|E-RTL-PORTS|
|IO-071|walk|路0|inputs/TLB_3/TLB_3.sv:118|O/1|Generated|io_ptw_req_0_valid|有效即发|E-RTL-PORTS|
|IO-072|walk|路0|inputs/TLB_3/TLB_3.sv:119|O/38|Generated|io_ptw_req_0_bits_vpn|随补查|E-RTL-PORTS|
|IO-073|walk|路0|inputs/TLB_3/TLB_3.sv:120|O/2|Generated|io_ptw_req_0_bits_s2xlate|随补查|E-RTL-PORTS|
|IO-074|walk|路0|inputs/TLB_3/TLB_3.sv:121|O/1|Generated|io_ptw_req_0_bits_getGpa|随补查|E-RTL-PORTS|
|IO-075|walk|路0|inputs/TLB_3/TLB_3.sv:122|O/1|Generated|io_ptw_req_0_bits_fromHwPrefetch|随补查|E-RTL-PORTS|
|IO-076|walk|路1|inputs/TLB_3/TLB_3.sv:123|O/1|Generated|io_ptw_req_1_valid|有效即发|E-RTL-PORTS|
|IO-077|walk|路1|inputs/TLB_3/TLB_3.sv:124|O/38|Generated|io_ptw_req_1_bits_vpn|随补查|E-RTL-PORTS|
|IO-078|walk|路1|inputs/TLB_3/TLB_3.sv:125|O/2|Generated|io_ptw_req_1_bits_s2xlate|随补查|E-RTL-PORTS|
|IO-079|walk|路1|inputs/TLB_3/TLB_3.sv:126|O/1|Generated|io_ptw_req_1_bits_getGpa|随补查|E-RTL-PORTS|
|IO-080|walk|路1|inputs/TLB_3/TLB_3.sv:127|O/1|Generated|io_ptw_req_1_bits_fromHwPrefetch|随补查|E-RTL-PORTS|
|IO-081|walk|路2|inputs/TLB_3/TLB_3.sv:128|O/1|Generated|io_ptw_req_2_valid|有效即发|E-RTL-PORTS|
|IO-082|walk|路2|inputs/TLB_3/TLB_3.sv:129|O/38|Generated|io_ptw_req_2_bits_vpn|随补查|E-RTL-PORTS|
|IO-083|walk|路2|inputs/TLB_3/TLB_3.sv:130|O/2|Generated|io_ptw_req_2_bits_s2xlate|随补查|E-RTL-PORTS|
|IO-084|walk|路2|inputs/TLB_3/TLB_3.sv:131|O/1|Generated|io_ptw_req_2_bits_getGpa|随补查|E-RTL-PORTS|
|IO-085|walk|路2|inputs/TLB_3/TLB_3.sv:132|O/1|Generated|io_ptw_req_2_bits_fromHwPrefetch|随补查|E-RTL-PORTS|
|IO-086|fill|返回|inputs/TLB_3/TLB_3.sv:133|I/1|Generated|io_ptw_resp_valid|有效即采|E-RTL-PORTS|
|IO-087|fill|阶段|inputs/TLB_3/TLB_3.sv:134|I/2|Generated|io_ptw_resp_bits_s2xlate|随返回|E-RTL-PORTS|
|IO-088|fill|一级|inputs/TLB_3/TLB_3.sv:135|I/35|Generated|io_ptw_resp_bits_s1_entry_tag|随返回|E-RTL-PORTS|
|IO-089|fill|一级|inputs/TLB_3/TLB_3.sv:136|I/16|Generated|io_ptw_resp_bits_s1_entry_asid|随返回|E-RTL-PORTS|
|IO-090|fill|一级|inputs/TLB_3/TLB_3.sv:137|I/14|Generated|io_ptw_resp_bits_s1_entry_vmid|随返回|E-RTL-PORTS|
|IO-091|fill|一级|inputs/TLB_3/TLB_3.sv:138|I/1|Generated|io_ptw_resp_bits_s1_entry_n|随返回|E-RTL-PORTS|
|IO-092|fill|一级|inputs/TLB_3/TLB_3.sv:139|I/2|Generated|io_ptw_resp_bits_s1_entry_pbmt|随返回|E-RTL-PORTS|
|IO-093|fill|一级权限|inputs/TLB_3/TLB_3.sv:140|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_d|随返回|E-RTL-PORTS|
|IO-094|fill|一级权限|inputs/TLB_3/TLB_3.sv:141|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_a|随返回|E-RTL-PORTS|
|IO-095|fill|一级权限|inputs/TLB_3/TLB_3.sv:142|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_g|随返回|E-RTL-PORTS|
|IO-096|fill|一级权限|inputs/TLB_3/TLB_3.sv:143|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_u|随返回|E-RTL-PORTS|
|IO-097|fill|一级权限|inputs/TLB_3/TLB_3.sv:144|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_x|随返回|E-RTL-PORTS|
|IO-098|fill|一级权限|inputs/TLB_3/TLB_3.sv:145|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_w|随返回|E-RTL-PORTS|
|IO-099|fill|一级权限|inputs/TLB_3/TLB_3.sv:146|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_r|随返回|E-RTL-PORTS|
|IO-100|fill|一级|inputs/TLB_3/TLB_3.sv:147|I/2|Generated|io_ptw_resp_bits_s1_entry_level|随返回|E-RTL-PORTS|
|IO-101|fill|一级|inputs/TLB_3/TLB_3.sv:148|I/1|Generated|io_ptw_resp_bits_s1_entry_v|随返回|E-RTL-PORTS|
|IO-102|fill|一级|inputs/TLB_3/TLB_3.sv:149|I/41|Generated|io_ptw_resp_bits_s1_entry_ppn|随返回|E-RTL-PORTS|
|IO-103|fill|一级|inputs/TLB_3/TLB_3.sv:150|I/3|Generated|io_ptw_resp_bits_s1_addr_low|随返回|E-RTL-PORTS|
|IO-104|fill|子页|inputs/TLB_3/TLB_3.sv:151|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_0|随返回|E-RTL-PORTS|
|IO-105|fill|子页|inputs/TLB_3/TLB_3.sv:152|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_1|随返回|E-RTL-PORTS|
|IO-106|fill|子页|inputs/TLB_3/TLB_3.sv:153|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_2|随返回|E-RTL-PORTS|
|IO-107|fill|子页|inputs/TLB_3/TLB_3.sv:154|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_3|随返回|E-RTL-PORTS|
|IO-108|fill|子页|inputs/TLB_3/TLB_3.sv:155|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_4|随返回|E-RTL-PORTS|
|IO-109|fill|子页|inputs/TLB_3/TLB_3.sv:156|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_5|随返回|E-RTL-PORTS|
|IO-110|fill|子页|inputs/TLB_3/TLB_3.sv:157|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_6|随返回|E-RTL-PORTS|
|IO-111|fill|子页|inputs/TLB_3/TLB_3.sv:158|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_7|随返回|E-RTL-PORTS|
|IO-112|fill|有效位|inputs/TLB_3/TLB_3.sv:159|I/1|Generated|io_ptw_resp_bits_s1_valididx_0|随返回|E-RTL-PORTS|
|IO-113|fill|有效位|inputs/TLB_3/TLB_3.sv:160|I/1|Generated|io_ptw_resp_bits_s1_valididx_1|随返回|E-RTL-PORTS|
|IO-114|fill|有效位|inputs/TLB_3/TLB_3.sv:161|I/1|Generated|io_ptw_resp_bits_s1_valididx_2|随返回|E-RTL-PORTS|
|IO-115|fill|有效位|inputs/TLB_3/TLB_3.sv:162|I/1|Generated|io_ptw_resp_bits_s1_valididx_3|随返回|E-RTL-PORTS|
|IO-116|fill|有效位|inputs/TLB_3/TLB_3.sv:163|I/1|Generated|io_ptw_resp_bits_s1_valididx_4|随返回|E-RTL-PORTS|
|IO-117|fill|有效位|inputs/TLB_3/TLB_3.sv:164|I/1|Generated|io_ptw_resp_bits_s1_valididx_5|随返回|E-RTL-PORTS|
|IO-118|fill|有效位|inputs/TLB_3/TLB_3.sv:165|I/1|Generated|io_ptw_resp_bits_s1_valididx_6|随返回|E-RTL-PORTS|
|IO-119|fill|有效位|inputs/TLB_3/TLB_3.sv:166|I/1|Generated|io_ptw_resp_bits_s1_valididx_7|随返回|E-RTL-PORTS|
|IO-120|fill|PTE|inputs/TLB_3/TLB_3.sv:167|I/1|Generated|io_ptw_resp_bits_s1_pteidx_0|随返回|E-RTL-PORTS|
|IO-121|fill|PTE|inputs/TLB_3/TLB_3.sv:168|I/1|Generated|io_ptw_resp_bits_s1_pteidx_1|随返回|E-RTL-PORTS|
|IO-122|fill|PTE|inputs/TLB_3/TLB_3.sv:169|I/1|Generated|io_ptw_resp_bits_s1_pteidx_2|随返回|E-RTL-PORTS|
|IO-123|fill|PTE|inputs/TLB_3/TLB_3.sv:170|I/1|Generated|io_ptw_resp_bits_s1_pteidx_3|随返回|E-RTL-PORTS|
|IO-124|fill|PTE|inputs/TLB_3/TLB_3.sv:171|I/1|Generated|io_ptw_resp_bits_s1_pteidx_4|随返回|E-RTL-PORTS|
|IO-125|fill|PTE|inputs/TLB_3/TLB_3.sv:172|I/1|Generated|io_ptw_resp_bits_s1_pteidx_5|随返回|E-RTL-PORTS|
|IO-126|fill|PTE|inputs/TLB_3/TLB_3.sv:173|I/1|Generated|io_ptw_resp_bits_s1_pteidx_6|随返回|E-RTL-PORTS|
|IO-127|fill|PTE|inputs/TLB_3/TLB_3.sv:174|I/1|Generated|io_ptw_resp_bits_s1_pteidx_7|随返回|E-RTL-PORTS|
|IO-128|fill|一级异常|inputs/TLB_3/TLB_3.sv:175|I/1|Generated|io_ptw_resp_bits_s1_pf|随返回|E-RTL-PORTS|
|IO-129|fill|一级异常|inputs/TLB_3/TLB_3.sv:176|I/1|Generated|io_ptw_resp_bits_s1_af|随返回|E-RTL-PORTS|
|IO-130|fill|二级|inputs/TLB_3/TLB_3.sv:177|I/38|Generated|io_ptw_resp_bits_s2_entry_tag|随返回|E-RTL-PORTS|
|IO-131|fill|二级|inputs/TLB_3/TLB_3.sv:178|I/14|Generated|io_ptw_resp_bits_s2_entry_vmid|随返回|E-RTL-PORTS|
|IO-132|fill|二级|inputs/TLB_3/TLB_3.sv:179|I/1|Generated|io_ptw_resp_bits_s2_entry_n|随返回|E-RTL-PORTS|
|IO-133|fill|二级|inputs/TLB_3/TLB_3.sv:180|I/2|Generated|io_ptw_resp_bits_s2_entry_pbmt|随返回|E-RTL-PORTS|
|IO-134|fill|二级|inputs/TLB_3/TLB_3.sv:181|I/38|Generated|io_ptw_resp_bits_s2_entry_ppn|随返回|E-RTL-PORTS|
|IO-135|fill|二级权限|inputs/TLB_3/TLB_3.sv:182|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_d|随返回|E-RTL-PORTS|
|IO-136|fill|二级权限|inputs/TLB_3/TLB_3.sv:183|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_a|随返回|E-RTL-PORTS|
|IO-137|fill|二级权限|inputs/TLB_3/TLB_3.sv:184|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_x|随返回|E-RTL-PORTS|
|IO-138|fill|二级权限|inputs/TLB_3/TLB_3.sv:185|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_w|随返回|E-RTL-PORTS|
|IO-139|fill|二级权限|inputs/TLB_3/TLB_3.sv:186|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_r|随返回|E-RTL-PORTS|
|IO-140|fill|二级|inputs/TLB_3/TLB_3.sv:187|I/2|Generated|io_ptw_resp_bits_s2_entry_level|随返回|E-RTL-PORTS|
|IO-141|fill|二级异常|inputs/TLB_3/TLB_3.sv:188|I/1|Generated|io_ptw_resp_bits_s2_gpf|随返回|E-RTL-PORTS|
|IO-142|fill|二级异常|inputs/TLB_3/TLB_3.sv:189|I/1|Generated|io_ptw_resp_bits_s2_gaf|随返回|E-RTL-PORTS|
|IO-143|fill|用途|inputs/TLB_3/TLB_3.sv:190|I/1|Generated|io_ptw_resp_bits_getGpa|随返回|E-RTL-PORTS|
|IO-144|fill|来源|inputs/TLB_3/TLB_3.sv:191|I/1|Generated|io_ptw_resp_bits_fromHwPrefetch|随返回|E-RTL-PORTS|
|IO-145|protect|路0|inputs/TLB_3/TLB_3.sv:192|O/1|Generated|io_pmp_0_valid|有效即取|E-RTL-PORTS|
|IO-146|protect|路0|inputs/TLB_3/TLB_3.sv:193|O/48|Generated|io_pmp_0_bits_addr|随响应|E-RTL-PORTS|
|IO-147|protect|路1|inputs/TLB_3/TLB_3.sv:194|O/1|Generated|io_pmp_1_valid|有效即取|E-RTL-PORTS|
|IO-148|protect|路1|inputs/TLB_3/TLB_3.sv:195|O/48|Generated|io_pmp_1_bits_addr|随响应|E-RTL-PORTS|
|IO-149|protect|路2|inputs/TLB_3/TLB_3.sv:196|O/1|Generated|io_pmp_2_valid|有效即取|E-RTL-PORTS|
|IO-150|protect|路2|inputs/TLB_3/TLB_3.sv:197|O/48|Generated|io_pmp_2_bits_addr|随响应|E-RTL-PORTS|
|IO-151|protect|路0|inputs/TLB_3/TLB_3.sv:198|O/2|Generated|io_pmpMode_0|连续模式|E-RTL-PORTS|
|IO-152|protect|路1|inputs/TLB_3/TLB_3.sv:199|O/2|Generated|io_pmpMode_1|连续模式|E-RTL-PORTS|
|IO-153|protect|路2|inputs/TLB_3/TLB_3.sv:200|O/2|Generated|io_pmpMode_2|连续模式|E-RTL-PORTS|
|IO-154|pending|指针|inputs/TLB_3/TLB_3.sv:201|I/1|Generated|io_robPendingPtr_flag|ROB实时|E-RTL-PORTS|
|IO-155|pending|指针|inputs/TLB_3/TLB_3.sv:202|I/8|Generated|io_robPendingPtr_value|ROB实时|E-RTL-PORTS|
|IO-156|pending|指针|inputs/TLB_3/TLB_3.sv:203|I/1|Generated|io_robPendingPtr_isFormer|ROB实时|E-RTL-PORTS|

路号为0至2，一级子页编号为0至7。有效拍载荷满足建立保持；没有 ready，下一拍可替换。输入112、输出45，均无非打包数组。

## 附录 B：参数、编码、状态与复位

### 参数与配置

| 参数 ID | 参数 / 派生常量 | 配置值 | 约束或裁剪 | 证据 |
| --- | --- | --- | --- | --- |
| PARAM-01 | 查询路数及地址 | 3 路，VA 50、PA 48 位 | 固定读，无写异常输出 | E-RTL-PORTS、E-CONNECT |
| PARAM-02 | 表容量 | 48 项 | 47 位替换信息，非外部可调参数 | E-REL-6065BABEB03A、E-REL-108C6FA92EFF |
| PARAM-03 | 普通栅栏范围 | 延迟后的 rs1 或 fenceVirt 或 BME 且非 CMODE | 三条件任一满足走不比较地址的分支，否则按页级和地址筛选；rs2 为1表示不限定标识 | E-REL-6065BABEB03A |
| PARAM-04 | 完整地址检查 | 固定关闭 | 不产生预检异常，仍做权限检查 | E-CONNECT、E-REL-E3D4DF7F4F85 |

### 编码、状态与复位

| 状态/编码 ID | 名称或编码 | 进入条件 | 退出条件 | reset 值 / 复位行为 | 证据 |
| --- | --- | --- | --- | --- | --- |
| STATE-01 | walk 阶段0 | 非虚拟 | 有效拍结束 | 有效清零，编码忽略 | E-SELECT、E-RESET、E-OUT |
| STATE-02 | 阶段1，仅VS | 虚拟且 VS 非零、G 零 | 有效拍结束 | 无有效补查 | E-SELECT、E-RESET |
| STATE-03 | 阶段2，仅G编码 | 虚拟且 VS 零，翻译使能另判 | 有效拍结束 | 无有效补查 | E-SELECT、E-RESET |
| STATE-04 | 阶段3，联合 | 虚拟且两模式均非零 | 有效拍结束 | 无有效补查 | E-SELECT、E-RESET |

## 附录 C：范围、文档控制、证据与版本变更

### 范围与文档控制

| 项目 | 内容 |
| --- | --- |
| 使用模板版本 | v6.0.0 |
| DUT / 顶层模块 | TLB_3 |
| Elaborated RTL 顶层 | TLB_3 |
| 文档状态 | Review |
| RTL/source 基线 | 05dbd197dba5ea23a9b1fd66a2f1ad408ee84b684d41cf4a0255cfe0af6bc2e8 |
| 适用配置 | Generic |
| RTL 生成状态 | provided |
| RTL 证据 | outputs/evidence/manifest.json，dee6961fb1e1dfa712cfeb58e11229c162bf4fa5f06c93e01be139cd1151f1e5，157 ports |
| Mermaid 图形源码 | 1 |
| 生成日期 | 2026-12-23 |

| 范围或条件 | 裁定 | 理由 / 证据 |
| --- | --- | --- |
| DUT 边界 | 包括顶层及依赖，外部 PTW 和 PMP 除外 | E-RTL-PORTS |
| 相关模块源码（支撑正文的） | DelayN_3、DelayN_5、TlbAccessCheck、TlbRequestPrepare_1、TLBFA_3、TlbStorageWrapper_3 | 下表六项 Related source |
| 未覆盖验证 | 动态、综合、形式化及覆盖 | OPEN-VERIFY |
| 特性门控 | 固定读、预检关闭 | E-CONNECT |

### 证据与版本变更

| Evidence ID | 类型 | 来源位置 | Commit / 配置 | 支持内容 |
| --- | --- | --- | --- | --- |
| E-RTL-PORTS | RTL/ports | inputs/TLB_3/TLB_3.sv:47-203 | Generic | 顶层声明 |
| E-PRE | RTL | outputs/evidence/TLB_3.preprocessed.sv:21825-23849 | Generic | 当拍回填阻挡21825–21827、请求采样22241–22256、响应23477–23503、补查23611–23614及保护23841–23849 |
| E-SELECT | RTL | outputs/evidence/TLB_3.sv:352-950 | Generic | 模式、旁路、缺失、GPA 与选址 |
| E-PIPE | RTL | outputs/evidence/TLB_3.sv:1288-1504 | Generic | 请求及返回采样 |
| E-RESET | RTL | outputs/evidence/TLB_3.sv:1632-1700 | Generic | 有效、复位和竞争 |
| E-CONNECT | RTL | outputs/evidence/TLB_3.sv:1900-2532 | Generic | 延迟、读写门控和权限连接 |
| E-OUT | RTL | outputs/evidence/TLB_3.sv:2533-2905 | Generic | 响应、补查去重和保护 |
| E-REL-B5D3B9438FC6 | Related source | inputs/TLB_3/DelayN_3.sv:78-127 | 7473ee71fedf255b5041b5dccb772b9a9c9241b2cdef802bfb9ac7e54d2213ce | 栅栏延迟 |
| E-REL-BBE8745045CA | Related source | inputs/TLB_3/DelayN_5.sv:158-307 | 97c7a96a503ee70ba57bf8963c81f8ff14c16af5fa89b9a19c5a9956d36e067e | 配置两级寄存 |
| E-REL-C311470C3E07 | Related source | inputs/TLB_3/TlbAccessCheck.sv:45-102 | 6d896872fd11f29ee378c7284e31832e11763ea1b09362f4b215606ecc3c659c | 权限及异常 |
| E-REL-E3D4DF7F4F85 | Related source | inputs/TLB_3/TlbRequestPrepare_1.sv:33-105 | 3e077de385c63830cfc762c14f92bd28a7ea1d4160ed6973b629955fac6a2d49 | 页号与预检 |
| E-REL-6065BABEB03A | Related source | inputs/TLB_3/TLBFA_3.sv:2708-19308 | 8cef7e530bde168395ec9482fbaf249e25efed134243c040bf0f125160942495 | 匹配2708–2899、5132–5135，有效位与清理9287–9800，触碰15125及19304–19308 |
| E-REL-108C6FA92EFF | Related source | inputs/TLB_3/TlbStorageWrapper_3.sv:486-672 | 9a022bd539446ef0db78eb3bc9bab6b6d24869437830e9e699983d448bebce2a | 替换更新 |

| 版本变更 ID | 变更类型 | 本次变更 | 影响范围 | 依据 |
| --- | --- | --- | --- | --- |
| CHANGE-01 | Initial | 建立三路查询及检测点基线 | 全文 | E-RTL-PORTS、E-OUT |

## 附录 D：CK 追溯矩阵

### 功能组与 FC

| FC | 所属 FG | 验证目标 | 关联行为 | Testplan 行 |
| --- | --- | --- | --- | --- |
| FC-PIPE | FG-API | 周期及接口 | P-PIPE | 1,2 |
| FC-DATA | FG-CORE | 翻译及权限 | P-XLATE | 3 |
| FC-WALK | FG-CORE | 去重与冲突 | P-WALK | 4,5 |
| FC-TABLE | FG-RECOVERY | 回填与恢复 | P-STORE | 6 |

### CK 追溯

| CK | FC | 检查目标 | Style | 属性状态 | Test Case | Coverage | 签核状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CK-ENV | FC-PIPE | 合法采样 | Assume | Planned | CASE-NORMAL | COV-PIPE | OPEN |
| CK-PIPE | FC-PIPE | 对齐 | Assert | Planned | CASE-NORMAL | COV-PIPE | OPEN |
| CK-DATA | FC-DATA | 权限选址 | Seq | Planned | CASE-NORMAL | COV-DATA | OPEN |
| CK-WALK | FC-WALK | 发送判定 | Seq | Planned | CASE-BOUNDARY | COV-WALK | OPEN |
| CK-BLOCK | FC-WALK | 受抑可达 | Cover | Planned | CASE-BOUNDARY | COV-WALK | OPEN |
| CK-TABLE | FC-TABLE | 持久性 | Seq | Planned | CASE-RECOVERY | COV-TABLE | OPEN |

## 附录 E：场景视角 Test Case

### CASE-NORMAL：并行读与权限

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| 请求方、DUT、PMP | 配置预热，已知映射 | 三路查询 | 逐路响应和保护地址 | FC-PIPE、CK-ENV、CK-PIPE、FC-DATA、CK-DATA |

**参与者与前置条件**：请求方准备不同偏移，PTW 预填允许读、拒绝读和故障样本。

1. 直达模式连续查询并插入空拍。
2. 隔离配置切换，再按阶段送入命中及权限冲突样本。
3. 对齐两类消费者记录并核对异常。

**验收标准**：按 P-PIPE、P-XLATE 检查，CK-ENV、CK-PIPE、CK-DATA 零差异，COV-PIPE、COV-DATA 合法箱齐备。

### CASE-BOUNDARY：返回与补查竞争

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| 请求方、DUT、PTW | 空表或已有 GPF 项 | 交错返回与异页请求 | 命中或受抑缺失 | FC-WALK、CK-WALK、CK-BLOCK |

**参与者与前置条件**：PTW 准备与表项页号不同的同标签新翻译，提交端控制指针。

1. 在查询拍及响应拍分别给匹配返回，再以错阶段返回作对照。
2. 触发客户故障并变化指针，登记后插入异页请求，重定向后重试。
3. 保存受抑拍及恢复后的发出记录。

**验收标准**：按 P-WALK 核对 CK-WALK，CK-BLOCK 取得各类受抑轨迹，COV-WALK 目标箱齐备。

### CASE-RECOVERY：回填冲突与复位

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| 控制端、PTW、DUT、请求方 | 已知表项及替换历史 | 栅栏重叠回填、复位 | 重查不见旧映射 | FC-TABLE、CK-TABLE |

**参与者与前置条件**：控制端保持稳定配置，PTW 从空表填充到满并再送一个新页。

1. 对齐栅栏生效拍与回填，分别改变配置变化标志；隔开返回后重查。
2. 在请求后拉高复位，丢弃复位前未消费记录；保持配置预热。
3. 释放后重新查询，再合法填入新映射并复查。

**验收标准**：P-STORE 对应 CK-TABLE 无旧项复活或错误更新，COV-TABLE 获取各项重查记录。

<!-- rtl2spec: {"config": "Generic", "date": "2026-12-23", "generation_status": "provided", "module": "TLB_3", "rtl_sha256": "dee6961fb1e1dfa712cfeb58e11229c162bf4fa5f06c93e01be139cd1151f1e5", "source_baseline": "05dbd197dba5ea23a9b1fd66a2f1ad408ee84b684d41cf4a0255cfe0af6bc2e8", "template_version": "v6.0.0"} -->

## 当前 RTL 端口核对表

| 引脚 | 方向 | 位宽 |
|---|---|---:|
| `clock` | input | 1 |
| `reset` | input | 1 |
| `io_sfence_valid` | input | 1 |
| `io_sfence_bits_rs1` | input | 1 |
| `io_sfence_bits_rs2` | input | 1 |
| `io_sfence_bits_addr` | input | 50 |
| `io_sfence_bits_id` | input | 16 |
| `io_sfence_bits_hv` | input | 1 |
| `io_sfence_bits_hg` | input | 1 |
| `io_csr_satp_mode` | input | 4 |
| `io_csr_satp_asid` | input | 16 |
| `io_csr_satp_changed` | input | 1 |
| `io_csr_vsatp_mode` | input | 4 |
| `io_csr_vsatp_asid` | input | 16 |
| `io_csr_vsatp_changed` | input | 1 |
| `io_csr_hgatp_mode` | input | 4 |
| `io_csr_hgatp_vmid` | input | 16 |
| `io_csr_hgatp_changed` | input | 1 |
| `io_csr_mbmc_BME` | input | 1 |
| `io_csr_mbmc_CMODE` | input | 1 |
| `io_csr_priv_mxr` | input | 1 |
| `io_csr_priv_sum` | input | 1 |
| `io_csr_priv_vmxr` | input | 1 |
| `io_csr_priv_vsum` | input | 1 |
| `io_csr_priv_virt` | input | 1 |
| `io_csr_priv_virtChanged` | input | 1 |
| `io_csr_priv_fenceVirt` | input | 1 |
| `io_csr_priv_spvp` | input | 1 |
| `io_csr_priv_imode` | input | 2 |
| `io_csr_priv_dmode` | input | 2 |
| `io_csr_pfRefresh_enable` | input | 1 |
| `io_csr_pmm_mseccfg` | input | 2 |
| `io_csr_pmm_menvcfg` | input | 2 |
| `io_csr_pmm_henvcfg` | input | 2 |
| `io_csr_pmm_hstatus` | input | 2 |
| `io_csr_pmm_senvcfg` | input | 2 |
| `io_requestor_0_req_valid` | input | 1 |
| `io_requestor_0_req_bits_vaddr` | input | 50 |
| `io_requestor_0_req_bits_fromHwPrefetch` | input | 1 |
| `io_requestor_0_resp_valid` | output | 1 |
| `io_requestor_0_resp_bits_paddr_0` | output | 48 |
| `io_requestor_0_resp_bits_pbmt_0` | output | 2 |
| `io_requestor_0_resp_bits_miss` | output | 1 |
| `io_requestor_0_resp_bits_excp_0_gpf_ld` | output | 1 |
| `io_requestor_0_resp_bits_excp_0_pf_ld` | output | 1 |
| `io_requestor_0_resp_bits_excp_0_af_ld` | output | 1 |
| `io_requestor_1_req_valid` | input | 1 |
| `io_requestor_1_req_bits_vaddr` | input | 50 |
| `io_requestor_1_req_bits_fromHwPrefetch` | input | 1 |
| `io_requestor_1_resp_valid` | output | 1 |
| `io_requestor_1_resp_bits_paddr_0` | output | 48 |
| `io_requestor_1_resp_bits_pbmt_0` | output | 2 |
| `io_requestor_1_resp_bits_miss` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_gpf_ld` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_pf_ld` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_af_ld` | output | 1 |
| `io_requestor_2_req_valid` | input | 1 |
| `io_requestor_2_req_bits_vaddr` | input | 50 |
| `io_requestor_2_req_bits_fromHwPrefetch` | input | 1 |
| `io_requestor_2_resp_valid` | output | 1 |
| `io_requestor_2_resp_bits_paddr_0` | output | 48 |
| `io_requestor_2_resp_bits_pbmt_0` | output | 2 |
| `io_requestor_2_resp_bits_miss` | output | 1 |
| `io_requestor_2_resp_bits_excp_0_gpf_ld` | output | 1 |
| `io_requestor_2_resp_bits_excp_0_pf_ld` | output | 1 |
| `io_requestor_2_resp_bits_excp_0_af_ld` | output | 1 |
| `io_redirect_valid` | input | 1 |
| `io_redirect_bits_level` | input | 1 |
| `io_redirect_bits_robIdx_flag` | input | 1 |
| `io_redirect_bits_robIdx_value` | input | 8 |
| `io_redirect_bits_robIdx_isFormer` | input | 1 |
| `io_ptw_req_0_valid` | output | 1 |
| `io_ptw_req_0_bits_vpn` | output | 38 |
| `io_ptw_req_0_bits_s2xlate` | output | 2 |
| `io_ptw_req_0_bits_getGpa` | output | 1 |
| `io_ptw_req_0_bits_fromHwPrefetch` | output | 1 |
| `io_ptw_req_1_valid` | output | 1 |
| `io_ptw_req_1_bits_vpn` | output | 38 |
| `io_ptw_req_1_bits_s2xlate` | output | 2 |
| `io_ptw_req_1_bits_getGpa` | output | 1 |
| `io_ptw_req_1_bits_fromHwPrefetch` | output | 1 |
| `io_ptw_req_2_valid` | output | 1 |
| `io_ptw_req_2_bits_vpn` | output | 38 |
| `io_ptw_req_2_bits_s2xlate` | output | 2 |
| `io_ptw_req_2_bits_getGpa` | output | 1 |
| `io_ptw_req_2_bits_fromHwPrefetch` | output | 1 |
| `io_ptw_resp_valid` | input | 1 |
| `io_ptw_resp_bits_s2xlate` | input | 2 |
| `io_ptw_resp_bits_s1_entry_tag` | input | 35 |
| `io_ptw_resp_bits_s1_entry_asid` | input | 16 |
| `io_ptw_resp_bits_s1_entry_vmid` | input | 14 |
| `io_ptw_resp_bits_s1_entry_n` | input | 1 |
| `io_ptw_resp_bits_s1_entry_pbmt` | input | 2 |
| `io_ptw_resp_bits_s1_entry_perm_d` | input | 1 |
| `io_ptw_resp_bits_s1_entry_perm_a` | input | 1 |
| `io_ptw_resp_bits_s1_entry_perm_g` | input | 1 |
| `io_ptw_resp_bits_s1_entry_perm_u` | input | 1 |
| `io_ptw_resp_bits_s1_entry_perm_x` | input | 1 |
| `io_ptw_resp_bits_s1_entry_perm_w` | input | 1 |
| `io_ptw_resp_bits_s1_entry_perm_r` | input | 1 |
| `io_ptw_resp_bits_s1_entry_level` | input | 2 |
| `io_ptw_resp_bits_s1_entry_v` | input | 1 |
| `io_ptw_resp_bits_s1_entry_ppn` | input | 41 |
| `io_ptw_resp_bits_s1_addr_low` | input | 3 |
| `io_ptw_resp_bits_s1_ppn_low_0` | input | 3 |
| `io_ptw_resp_bits_s1_ppn_low_1` | input | 3 |
| `io_ptw_resp_bits_s1_ppn_low_2` | input | 3 |
| `io_ptw_resp_bits_s1_ppn_low_3` | input | 3 |
| `io_ptw_resp_bits_s1_ppn_low_4` | input | 3 |
| `io_ptw_resp_bits_s1_ppn_low_5` | input | 3 |
| `io_ptw_resp_bits_s1_ppn_low_6` | input | 3 |
| `io_ptw_resp_bits_s1_ppn_low_7` | input | 3 |
| `io_ptw_resp_bits_s1_valididx_0` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_1` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_2` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_3` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_4` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_5` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_6` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_7` | input | 1 |
| `io_ptw_resp_bits_s1_pteidx_0` | input | 1 |
| `io_ptw_resp_bits_s1_pteidx_1` | input | 1 |
| `io_ptw_resp_bits_s1_pteidx_2` | input | 1 |
| `io_ptw_resp_bits_s1_pteidx_3` | input | 1 |
| `io_ptw_resp_bits_s1_pteidx_4` | input | 1 |
| `io_ptw_resp_bits_s1_pteidx_5` | input | 1 |
| `io_ptw_resp_bits_s1_pteidx_6` | input | 1 |
| `io_ptw_resp_bits_s1_pteidx_7` | input | 1 |
| `io_ptw_resp_bits_s1_pf` | input | 1 |
| `io_ptw_resp_bits_s1_af` | input | 1 |
| `io_ptw_resp_bits_s2_entry_tag` | input | 38 |
| `io_ptw_resp_bits_s2_entry_vmid` | input | 14 |
| `io_ptw_resp_bits_s2_entry_n` | input | 1 |
| `io_ptw_resp_bits_s2_entry_pbmt` | input | 2 |
| `io_ptw_resp_bits_s2_entry_ppn` | input | 38 |
| `io_ptw_resp_bits_s2_entry_perm_d` | input | 1 |
| `io_ptw_resp_bits_s2_entry_perm_a` | input | 1 |
| `io_ptw_resp_bits_s2_entry_perm_x` | input | 1 |
| `io_ptw_resp_bits_s2_entry_perm_w` | input | 1 |
| `io_ptw_resp_bits_s2_entry_perm_r` | input | 1 |
| `io_ptw_resp_bits_s2_entry_level` | input | 2 |
| `io_ptw_resp_bits_s2_gpf` | input | 1 |
| `io_ptw_resp_bits_s2_gaf` | input | 1 |
| `io_ptw_resp_bits_getGpa` | input | 1 |
| `io_ptw_resp_bits_fromHwPrefetch` | input | 1 |
| `io_pmp_0_valid` | output | 1 |
| `io_pmp_0_bits_addr` | output | 48 |
| `io_pmp_1_valid` | output | 1 |
| `io_pmp_1_bits_addr` | output | 48 |
| `io_pmp_2_valid` | output | 1 |
| `io_pmp_2_bits_addr` | output | 48 |
| `io_pmpMode_0` | output | 2 |
| `io_pmpMode_1` | output | 2 |
| `io_pmpMode_2` | output | 2 |
| `io_robPendingPtr_flag` | input | 1 |
| `io_robPendingPtr_value` | input | 8 |
| `io_robPendingPtr_isFormer` | input | 1 |
