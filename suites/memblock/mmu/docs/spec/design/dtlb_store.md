# TLB_2 设计规格

基线 `public-9b0eeb0a5`，DefaultConfig，单核。真实顶层 `TLB_2`。RTL 文件 `TLB_2.sv`，SHA-256 为 `7207ae6c0f703ad8ce51ef86a90de3f95a9b8e370632a2567aad51fe2913f0fd`。

| 参考规格 | 输入文件 SHA-256 |
|---|---|
| `TLB_2_design_document_zh.md` | `6ac26fa1ba3bb18da05b555a4697fc740b017dd867292fd412565bca4f7991ca` |

## 文档摘要

**模块职责**

TLB_2 并行查询两路地址，向请求方返回物理地址、缺失和异常，同时向保护检查端提供地址与命令。页表遍历、请求重发及最终访问许可由外部完成。

**输入与生产者**

- 访存单元通过 Query 给出地址、命令、ROB 标识和取消指示；控制端通过 Config、Fence、Order 提供翻译上下文、失效和顺序信息。
- 页表遍历器通过 Return 广播页表结果。

**输出与消费者**

- Reply 送原请求方，Protect 送 PMP，Walk 送遍历器，Events 送性能监视端。

**关键概念**

- **缺失**：本拍结果可能需要重试；是否另发遍历取决于取消、返回匹配和共享资源。
- **旁路**：查询与广播匹配时，下一拍优先选广播结果，即使该广播不写表。

**关键延迟与容量**

- 典型时延：入口到 Reply 为一拍；Config、Fence 各经两级寄存。
- 吞吐与容量：每拍两路查询、一路广播，共享 48 个表项和一份补取客户物理地址（GPA）的记录。

**验证范围**

覆盖接口节拍、地址和权限、命中来源、失效与并发恢复的检测计划；未执行硬件验证。

**开放项**

OPEN-ENV、OPEN-VERIFY 分别涉及系统约束与验证工件。

## 设计概览

### 职责与边界

P-PIPE 定义逐拍交付；P-LOOKUP 定义预检、查表与异常选择；P-WALK 定义缺失后的请求、回填和清理。响应出现只代表本次查询有结果，不能据此推断遍历已结束或 PMP 已放行。

### 事务模型

1. **产生**：每路独立置有效并提供该拍负载；广播可与查询同时出现。
2. **接受**：非复位上升沿按入口有效采样，无 ready、排队或满反馈；连续有效代表连续事务，无跨拍保持义务。
3. **处理**：入口并行形成预检、表查询和广播比较；寄存后选地址、权限并判断是否发 Walk。
4. **完成**：原请求方须逐拍采走有效 Reply；遍历器须另按各路 Walk 有效采走请求。两端都没有接受回执。Return 独立采入，无响应 FIFO，不能代替原请求方重发。
5. **取消与恢复**：复位优先清有效；响应拍取消可挡住 Walk。重定向参与 GPA 清理，Fence 约束表项，二者均不直接撤回 Reply；外部丢弃被冲刷结果。

### 数据与控制通路

| 逻辑接口 | 生产者 / 消费者 | 方向 | 事务阶段 | 有效与背压约束 |
| --- | --- | --- | --- | --- |
| Time | 时钟复位源 / DUT | 输入 | 全程 | 上升沿、高有效异步清有效位 |
| Config | CSR / DUT | 输入 | 配置 | 逐拍移入，无握手 |
| Fence | 控制端 / DUT | 输入 | 失效 | 有效携带范围，无应答 |
| Query | 访存端 / DUT | 输入 | 接受 | 每路有效即采，取消针对响应拍 |
| Order | ROB / DUT | 输入 | 恢复 | 指针实时，重定向按有效解释 |
| Reply | DUT / 访存端 | 输出 | 交付 | 每路有效即消费，无停顿 |
| Walk | DUT / 遍历器 | 输出 | 目标请求 | 逐路有效，无 ready |
| Return | 遍历器 / DUT | 输入 | 广播 | 单路有效，不反压 |
| Protect | DUT / PMP | 输出 | 检查 | 与对应 Reply 同拍有效 |
| Events | DUT / 监视端 | 输出 | 统计 | 连续采样，无有效端 |

Query 的页号用于匹配，页内偏移随原请求送出；Return 可同时服务两路。预检失败改选异常，Order 控制补取资格，Events 分别统计翻译和遍历发出。

### 关键资源与冲突

| 资源 | 类型 / 容量 | 写入 / 产生 | 读取 / 消费 | 冲突 / 优先级 | 观测点 |
| --- | --- | --- | --- | --- | --- |
| 查询寄存 | 每路一份 | 有效入口 | 下拍交付 | 旧结果消费与新请求采入并行 | Reply |
| 全相联表 | 48 项，双读单写 | 合格广播 | 两路查找 | 旁路优先，失效限制写入，替换覆盖旧项 | Reply 缺失 |
| 替换历史 | 47 位树形选择 | 两路触碰 | 生成六位写路号 | 双触碰时第二路在第一路更新基础上选择分支 | 后续重查 |
| GPA 记录 | 单份页号、阶段、ROB 与返回信息 | 合格客户页故障 | 匹配重查或清理释放占用 | 双候选时路 1 优先写标识 | Walk、Reply |

### 时序与状态

以沿前输入为第 n 拍、该沿后稳定值为第 n+1 拍。两路各自保序，无跨路完成排序保证。复位异步拉低两路结果有效，释放本身不产生结果；首个非复位沿可采入。数据寄存、配置延迟和统计未全面复位，环境应先送稳定配置、无效失效及空闲输入至少两拍，再使用结果。无公开忙闲状态。

```mermaid
flowchart LR
    Query --> A[预检和双路查表]
    Config --> D[两级延迟]
    Fence --> D
    D --> A
    Return --> B[匹配旁路和条件写表]
    B --> A
    A --> C[地址及异常选择]
    C --> Reply
    C --> Protect
    C --> M[缺失与补取判断]
    Order --> M
    M --> Walk
    M --> Events
```

## 功能行为

### P-PIPE：双路逐拍响应和保护侧带

两条通路各自维护一次查询的上下文。

**激励条件**：非复位沿 Query 任一路或两路有效，地址、命令及来源在该沿确定。

**处理过程**：按路保存虚址、修整后的完整地址、命令、虚拟化位、特殊指令、预取和 ROB 信息。每拍更新有效位；无效时上下文可保留旧值。普通访问或硬件预取的保护模式取延迟后的数据特权级，非预取特殊访问取零扩展的 SPVP。

**输出与状态结果**：Reply 与 Protect 的有效均等于对应上拍请求有效，二者物理地址相同，保护命令随原请求；缺失、异常和取消都不单独屏蔽保护有效。Events 第一值统计两路有效且开启翻译的数量，第二值统计有效 Walk 数量，均为零扩展的 0 至 2。

**时延与顺序**：每路一拍，无保持重试；统计从上述响应拍条件再经两级寄存输出，不累加。空泡逐路传播。

**边界与恢复**：满带宽下两路各自覆写，不能因消费者忙而保留旧结果。异步复位优先清有效，不保证地址及统计立即为零；释放后空拍无有效结果。

**配置裁剪**：固定双路，无动态关闭入口的配置；关闭翻译仅排除相应翻译计数，不取消响应。保护模式仍读取当拍延迟配置。

**证据**：E-RTL-PORTS、E-MODE、E-REG、E-OUT、E-REL-28DF45AFF680。

### P-LOOKUP：地址、命中来源与异常优先级

从同一请求区分原始查询地址和预检使用的完整地址。

**激励条件**：Query 有效，按延迟配置查询；同拍 Return 可选。完整地址检查另需检查使能。

**处理过程**：页号取虚址位 49:12。非虚拟使用 SATP，虚拟或特殊指令使用 VSATP/HGATP，模式 8、9 分别启用 39、48 位族，有效特权级 3 禁用翻译。指针掩码选值 2、3 分别保留低 57、48 位，在普通翻译或启用 VS 地址翻译时符号扩展，否则零扩展。检查开启时，一级非规范扩展报 PF，仅二级时高于 41 或 50 位的非零部分报 GPF，未翻译时高 16 位非零报 AF。广播有效且阶段相等时按页级、连续页标记、标签以及适用的 ASID（全局可豁免）与 VMID 比较；仅二级使用二级标签。匹配结果寄存后优先于表命中，翻译地址为所选物理页号拼原低 12 位。

**输出与状态结果**：预检任一故障优先，按命令选读写异常，压低公开缺失、非叶指示和地址扩展请求。否则扩展请求为高；权限检查按阶段启用，AF 抑制页故障，一级 PF 抑制二级 GPF。普通读检查 R 或 MXR 允许的 X 和 A，写检查 W、A、D；一级还检查 U 与 SUM，伪页项或非叶项抑制一级 PF。双阶段 PBMT 优先非零一级，否则取二级。翻译开启且两种来源均未命中形成内部缺失；另有 P-WALK 的 GPA 补取缺失。

**时延与顺序**：预检与查询并行，下一拍按路输出有效完整地址和结果。预检时使用入口所见配置；响应拍重新用延迟后的模式、特权与权限控制，并非整组快照。

**边界与恢复**：同拍写表并非旁路必要条件；无有效广播不产生新旁路。复位清除旁路命中历史，空拍或缺失时不得把物理地址当作已授权结果。配置切换跨越请求时需按两拍实际值建模。

**配置裁剪**：检查关闭不产生预检故障；翻译关闭时物理地址直取虚址低 48 位、PBMT 为零、常规翻译权限故障关闭，仍可有完整地址 AF。

**证据**：E-MODE、E-MATCH、E-REG、E-LINK、E-OUT、E-REL-24FF453B0578、E-REL-0C0BA7364AD6、E-REL-28DF45AFF680。

### P-WALK：遍历抑制、GPA 补取与表项恢复

遍历请求、广播命中和表写入有各自的有效条件。

**激励条件**：有效响应对应内部缺失，或 Return 有效，或延迟 Fence 到达。补取标志要求命中且读、写或内部指令检查至少一项报 GPF；冷缺失本身不置该标志。该标志在无旁路、无已补回的匹配 GPA、非仅二级、非硬件预取且未被上拍重定向命中时也形成内部缺失。

**处理过程**：响应拍取消、当前或前一拍广播按阶段及地址上下文匹配、需重放、或者已有未补回的异页或异阶段 GPA 占用均可挡住 Walk。补取候选还需无占用、无取消、未被当前重定向冲刷；ROB 三字段须匹配实时待处理指针或命令低两位为 2，否则对应候选需重放。两路均合格时取路 1 的记录。广播按保存的阶段及页号匹配补取，匹配重查带 GPF 时释放；命中清理条件的重定向、多重命中、快速命中后的清理和九位计数全满也参与释放。计数在占用期间按有效补取广播递增，新分配或清理优先清零，不是周期超时。

**输出与状态结果**：Walk 携带原页号、阶段、GPF 补取标志和预取来源；未发出时仍可交付缺失。GPA 在预检故障时取处理后的完整地址（指令取低 51 位零扩展），仅二级取跨页修正地址；其余由旁路或补回页号拼叶项偏移或非叶页表索引乘八。跨页修正在指令或两地址位 12 不同时改用零扩展查询地址。普通广播写使能要求非补取、无既有或本拍新 GPA 需求，且延迟 Fence 无效、三个页表根变化位和虚拟化变化位均低。

**时延与顺序**：Walk 与对应 Reply 同拍组合给出，使用内部缺失而非预检屏蔽后的公开值。广播独立到达，写使能在沿上作用，Fence 和 CSR 经两个上升沿后参与判断。等待返回不阻塞入口，也没有自动保留到目标确认的机制。

**边界与恢复**：失效与普通回填冲突时阻止写入。表内按 HG、HV、普通失效的选择顺序及标识、地址、全局属性等条件保留或清除有效位，另受清除及多命中掩码限制；不把每次 Fence 等同清空全表。复位异步清 48 个有效位、替换历史、补取占用和返回历史，未复位数据须受有效位保护。复位后旧广播须由环境隔离。

**配置裁剪**：仅二级和硬件预取排除上述额外 GPA 缺失项，不排除普通翻译未命中；补取广播不能作为普通写入。系统重试与返回界限见 OPEN-ENV。

**证据**：E-MATCH、E-WALK、E-REG、E-LINK、E-OUT、E-REL-C83A02980C7F、E-REL-28DF45AFF680、E-REL-6372981511F4、E-REL-2AC5E7936E16。

## 验证策略与 Testplan

### 验证策略

短延迟关系用逐拍断言；命中和权限用独立页表模型，保存广播历史、延迟配置和有效项，按路比较；长序列用定向重放和覆盖交叉。

**优先级原则**

- P0：防止错址、误授权、漏响应和陈旧映射。
- P1：检查取消、并发竞争及模式边界。
- P2：检查事件计数和低频组合。

### 验证架构与采样点

| 组件 | 责任 | 输入 / 输出 | 采样点或工件 |
| --- | --- | --- | --- |
| stimulus | 构造并发和冲刷 | Query、Config、Return、Fence、Order | 沿前向量 |
| monitor | 按路记录接受与交付 | Reply、Protect、Walk、Events | 周期日志 |
| checker | 比较地址、异常及回填 | 参考模型与日志 | 首个偏差及历史 |
| formal harness | 界定有效历史 | Time 和输入约束 | 属性与反例 |

### 功能分组

`<FG-API>`

- FC-PIPE：请求与响应对应。

`<FG-CORE>`

- FC-ADDR：地址和异常来源。

`<FG-RECOVERY>`

- FC-REFILL：遍历、占用与失效。

### Testplan

| 优先级 | FC | CK | Style | 关联行为 | 检查机制 | 激励 / 前置条件 | 可观察结果 | Coverage / 场景 | 关闭标准 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | FC-PIPE | CK-INPUT | Assume | P-PIPE | Assertion | 复位释放并预热两拍 | Query 有效字段已知，接收端持续采样 | COV-PIPE / CASE-NORMAL | 环境违约零次 |
| P0 | FC-PIPE | CK-ALIGN | Seq | P-PIPE | Scoreboard | 双路连续、空泡、复位穿插 | 下一拍 Reply 和 Protect 对齐，复位清有效，统计按延迟对应 | COV-PIPE / CASE-NORMAL | 全序列零错拍、零计数差 |
| P0 | FC-ADDR | CK-SELECT | Seq | P-LOOKUP | Reference model | 同页不同返回页号、非规范地址、A/D 缺失 | 比较物理地址、PBMT、缺失与异常优先级 | COV-ADDR / CASE-BOUNDARY | 各来源与异常逐位一致 |
| P0 | FC-REFILL | CK-FENCE | Seq | P-WALK | Scoreboard | 冷缺失后分别取消、正常回填、延迟失效撞回填 | 比较 Walk 有效及等待旁路消退后重查的命中 | COV-RETRY / CASE-RECOVERY | 发出及重查零差异 |
| P1 | FC-REFILL | CK-GPA | Cover | P-WALK | Coverage + model | 冷缺失对照双路表命中客户故障、改变 ROB 匹配及重定向 | 核对冷缺失补取位低，区分命中后补取发出、冲突抑制、释放后重试 | COV-GPA / CASE-RECOVERY | 三类事件均命中且模型一致 |

### Coverage Summary

| Coverage ID | 目标行为 | 观察事件 | 重要取值 / 分箱 | 依赖 / 交叉 | 非法 / 忽略条件 | 有效性保护 | 关闭标准 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| COV-PIPE | P-PIPE | 入口沿及下一拍、复位沿 | 空、单、双、清除 | 路号与预取 | 忽略未预热统计 | CK-INPUT 和 CK-ALIGN 检查通过 | 各箱至少一次 | Planned |
| COV-ADDR | P-LOOKUP | 有效 Reply | 直通、表、旁路、PF、GPF、AF | 模式与读写 | 缺失忽略地址比较 | CK-SELECT 通过 | 各箱至少一次 | Planned |
| COV-RETRY | P-WALK | 有效内部缺失对应响应拍及重查 | 发出、取消、写入受阻 | Fence 与 Return | 忽略复位期 | CK-FENCE 通过 | 各箱至少一次 | Planned |
| COV-GPA | P-WALK | 有效 Walk、占用时异页缺失或释放后重发 | 发出（冷缺失与命中补取分别采样）、受阻、重试 | ROB 匹配与重定向 | 空拍不计，受阻不要求 Walk 有效 | CK-GPA 模型通过 | 三箱各一次以上 | Planned |

## 形式化属性契约

### 契约边界与执行条件

| 项目 | 约束或定义 | 依据 / 状态 |
| --- | --- | --- |
| 时钟与复位 | Time 上升沿采样，异步高复位截断历史 | E-REG |
| X 态与未知值 | 约束有效输入已知，无效负载不比对 | OPEN-ENV |
| 公平性与等待界限 | 不假定广播固定返回期限 | OPEN-ENV |
| Harness 边界 | 顶层输入约束、公开输出观察 | OPEN-VERIFY |

### 属性实现状态

| CK | 类型 | 契约 | 当前实现 | 属性状态 | 签核状态 |
| --- | --- | --- | --- | --- | --- |
| CK-INPUT | Assume | P-PIPE 输入历史有效 | 文字契约 | Planned | OPEN |
| CK-ALIGN | Assert | P-PIPE 同路一拍对应 | 文字契约 | Planned | OPEN |
| CK-SELECT | Assert | P-LOOKUP 预检和地址优先 | 文字契约 | Planned | OPEN |
| CK-FENCE | Assert | P-WALK 取消与写入隔离 | 文字契约 | Planned | OPEN |
| CK-GPA | Cover | P-WALK 占用竞争可达 | 文字契约 | Planned | OPEN |

### Assume

CK-INPUT：提供连续时钟，复位释放避开采样沿；预热时不给请求和广播。有效载荷在采样窗口稳定，广播与上下文合法，目标和请求方可逐拍接收。跨配置测试单独记录两级历史，不预设输出正确。

### Assert

CK-ALIGN：无跨拍复位时每路结果有效和保护有效均等于上一拍入口有效；复位优先清除，取消不删响应。CK-SELECT：有效预检故障蕴含公开缺失低；翻译开启且广播匹配时优先使用对应旁路页号。CK-FENCE：有效响应被取消则该路不发遍历；冷表且仅一次普通广播与延迟失效相撞，排除后续写入及旁路后重查仍缺失。

### Cover

CK-GPA：在双路候选存在时交叉指针匹配与重定向；记录补取、等待异页被挡和释放后重发三段波形，按 COV-GPA 条件核验，不以返回握手作为等待采样条件。

## Sign-off 与开放项

### 开放项

| ID | 缺口或问题 | 影响 | 关闭动作与所需证据 | 状态 |
| --- | --- | --- | --- | --- |
| OPEN-ENV | 对端吞吐、旧广播隔离、配置切换窗口与重放期限缺少系统契约 | 无法承诺端到端完成 | 核对上层接口规范及并发波形 | Open |
| OPEN-VERIFY | 未执行硬件验证 | 正确性和覆盖未签核 | 实现检测点并归档综合、仿真、断言、证明和覆盖报告 | Open |

### 签核状态

| 项目 | 状态 | 依据 |
| --- | --- | --- |
| I/O mapping | Pass | 附录 A 与 E-RTL-PORTS |
| Testplan | Review | 附录 D 追溯 |
| Formal / assertion | Unrun | OPEN-VERIFY |
| Regression / coverage | Unrun | OPEN-VERIFY |
| 当前文档状态 | Review | OPEN-ENV |

## 附录 A：I/O 定义与接口约束

两路编号 0、1 独立。Query、Reply、Walk、Return、Protect 均无 ready；有效拍采样对应负载，不提供等待保持。表内位置为原始声明行。

| IO-ID | 正文逻辑接口 | 源字段 / 端口分组 | 定义位置 | 方向 / 位宽 | 配置状态 | 精确 RTL I/O | 协议 / 对端 | 证据 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
|IO-000|Time|时钟|inputs/TLB_2/TLB_2.sv:47|I/1|Generated|clock|上升沿|E-RTL-PORTS|
|IO-001|Time|复位|inputs/TLB_2/TLB_2.sv:48|I/1|Generated|reset|异步高|E-RTL-PORTS|
|IO-002|Fence|失效|inputs/TLB_2/TLB_2.sv:49|I/1|Generated|io_sfence_valid|控制端|E-RTL-PORTS|
|IO-003|Fence|范围|inputs/TLB_2/TLB_2.sv:50|I/1|Generated|io_sfence_bits_rs1|控制端|E-RTL-PORTS|
|IO-004|Fence|范围|inputs/TLB_2/TLB_2.sv:51|I/1|Generated|io_sfence_bits_rs2|控制端|E-RTL-PORTS|
|IO-005|Fence|地址|inputs/TLB_2/TLB_2.sv:52|I/50|Generated|io_sfence_bits_addr|控制端|E-RTL-PORTS|
|IO-006|Fence|标识|inputs/TLB_2/TLB_2.sv:53|I/16|Generated|io_sfence_bits_id|控制端|E-RTL-PORTS|
|IO-007|Fence|类型|inputs/TLB_2/TLB_2.sv:54|I/1|Generated|io_sfence_bits_hv|控制端|E-RTL-PORTS|
|IO-008|Fence|类型|inputs/TLB_2/TLB_2.sv:55|I/1|Generated|io_sfence_bits_hg|控制端|E-RTL-PORTS|
|IO-009|Config|SATP|inputs/TLB_2/TLB_2.sv:56|I/4|Generated|io_csr_satp_mode|CSR|E-RTL-PORTS|
|IO-010|Config|SATP|inputs/TLB_2/TLB_2.sv:57|I/16|Generated|io_csr_satp_asid|CSR|E-RTL-PORTS|
|IO-011|Config|SATP|inputs/TLB_2/TLB_2.sv:58|I/1|Generated|io_csr_satp_changed|CSR|E-RTL-PORTS|
|IO-012|Config|VSATP|inputs/TLB_2/TLB_2.sv:59|I/4|Generated|io_csr_vsatp_mode|CSR|E-RTL-PORTS|
|IO-013|Config|VSATP|inputs/TLB_2/TLB_2.sv:60|I/16|Generated|io_csr_vsatp_asid|CSR|E-RTL-PORTS|
|IO-014|Config|VSATP|inputs/TLB_2/TLB_2.sv:61|I/1|Generated|io_csr_vsatp_changed|CSR|E-RTL-PORTS|
|IO-015|Config|HGATP|inputs/TLB_2/TLB_2.sv:62|I/4|Generated|io_csr_hgatp_mode|CSR|E-RTL-PORTS|
|IO-016|Config|HGATP|inputs/TLB_2/TLB_2.sv:63|I/16|Generated|io_csr_hgatp_vmid|CSR|E-RTL-PORTS|
|IO-017|Config|HGATP|inputs/TLB_2/TLB_2.sv:64|I/1|Generated|io_csr_hgatp_changed|CSR|E-RTL-PORTS|
|IO-018|Config|MBMC|inputs/TLB_2/TLB_2.sv:65|I/1|Generated|io_csr_mbmc_BME|CSR|E-RTL-PORTS|
|IO-019|Config|MBMC|inputs/TLB_2/TLB_2.sv:66|I/1|Generated|io_csr_mbmc_CMODE|CSR|E-RTL-PORTS|
|IO-020|Config|权限|inputs/TLB_2/TLB_2.sv:67|I/1|Generated|io_csr_priv_mxr|CSR|E-RTL-PORTS|
|IO-021|Config|权限|inputs/TLB_2/TLB_2.sv:68|I/1|Generated|io_csr_priv_sum|CSR|E-RTL-PORTS|
|IO-022|Config|权限|inputs/TLB_2/TLB_2.sv:69|I/1|Generated|io_csr_priv_vmxr|CSR|E-RTL-PORTS|
|IO-023|Config|权限|inputs/TLB_2/TLB_2.sv:70|I/1|Generated|io_csr_priv_vsum|CSR|E-RTL-PORTS|
|IO-024|Config|虚拟化|inputs/TLB_2/TLB_2.sv:71|I/1|Generated|io_csr_priv_virt|CSR|E-RTL-PORTS|
|IO-025|Config|虚拟化|inputs/TLB_2/TLB_2.sv:72|I/1|Generated|io_csr_priv_virtChanged|CSR|E-RTL-PORTS|
|IO-026|Config|虚拟化|inputs/TLB_2/TLB_2.sv:73|I/1|Generated|io_csr_priv_fenceVirt|CSR|E-RTL-PORTS|
|IO-027|Config|特权|inputs/TLB_2/TLB_2.sv:74|I/1|Generated|io_csr_priv_spvp|CSR|E-RTL-PORTS|
|IO-028|Config|特权|inputs/TLB_2/TLB_2.sv:75|I/2|Generated|io_csr_priv_imode|CSR|E-RTL-PORTS|
|IO-029|Config|特权|inputs/TLB_2/TLB_2.sv:76|I/2|Generated|io_csr_priv_dmode|CSR|E-RTL-PORTS|
|IO-030|Config|刷新|inputs/TLB_2/TLB_2.sv:77|I/1|Generated|io_csr_pfRefresh_enable|CSR|E-RTL-PORTS|
|IO-031|Config|PMM|inputs/TLB_2/TLB_2.sv:78|I/2|Generated|io_csr_pmm_mseccfg|CSR|E-RTL-PORTS|
|IO-032|Config|PMM|inputs/TLB_2/TLB_2.sv:79|I/2|Generated|io_csr_pmm_menvcfg|CSR|E-RTL-PORTS|
|IO-033|Config|PMM|inputs/TLB_2/TLB_2.sv:80|I/2|Generated|io_csr_pmm_henvcfg|CSR|E-RTL-PORTS|
|IO-034|Config|PMM|inputs/TLB_2/TLB_2.sv:81|I/2|Generated|io_csr_pmm_hstatus|CSR|E-RTL-PORTS|
|IO-035|Config|PMM|inputs/TLB_2/TLB_2.sv:82|I/2|Generated|io_csr_pmm_senvcfg|CSR|E-RTL-PORTS|
|IO-036|Query|有效|inputs/TLB_2/TLB_2.sv:83|I/1|Generated|io_requestor_0_req_valid|访存0|E-RTL-PORTS|
|IO-037|Query|地址|inputs/TLB_2/TLB_2.sv:84|I/50|Generated|io_requestor_0_req_bits_vaddr|访存0|E-RTL-PORTS|
|IO-038|Query|地址|inputs/TLB_2/TLB_2.sv:85|I/64|Generated|io_requestor_0_req_bits_fullva|访存0|E-RTL-PORTS|
|IO-039|Query|预检|inputs/TLB_2/TLB_2.sv:86|I/1|Generated|io_requestor_0_req_bits_checkfullva|访存0|E-RTL-PORTS|
|IO-040|Query|命令|inputs/TLB_2/TLB_2.sv:87|I/3|Generated|io_requestor_0_req_bits_cmd|访存0|E-RTL-PORTS|
|IO-041|Query|属性|inputs/TLB_2/TLB_2.sv:88|I/1|Generated|io_requestor_0_req_bits_hyperinst|访存0|E-RTL-PORTS|
|IO-042|Query|属性|inputs/TLB_2/TLB_2.sv:89|I/1|Generated|io_requestor_0_req_bits_fromHwPrefetch|访存0|E-RTL-PORTS|
|IO-043|Query|ROB|inputs/TLB_2/TLB_2.sv:90|I/1|Generated|io_requestor_0_req_bits_debug_robIdx_flag|访存0|E-RTL-PORTS|
|IO-044|Query|ROB|inputs/TLB_2/TLB_2.sv:91|I/8|Generated|io_requestor_0_req_bits_debug_robIdx_value|访存0|E-RTL-PORTS|
|IO-045|Query|ROB|inputs/TLB_2/TLB_2.sv:92|I/1|Generated|io_requestor_0_req_bits_debug_robIdx_isFormer|访存0|E-RTL-PORTS|
|IO-046|Query|取消|inputs/TLB_2/TLB_2.sv:93|I/1|Generated|io_requestor_0_req_kill|响应拍|E-RTL-PORTS|
|IO-047|Reply|有效|inputs/TLB_2/TLB_2.sv:94|O/1|Generated|io_requestor_0_resp_valid|访存0|E-RTL-PORTS|
|IO-048|Reply|地址|inputs/TLB_2/TLB_2.sv:95|O/48|Generated|io_requestor_0_resp_bits_paddr_0|访存0|E-RTL-PORTS|
|IO-049|Reply|地址|inputs/TLB_2/TLB_2.sv:96|O/64|Generated|io_requestor_0_resp_bits_gpaddr_0|访存0|E-RTL-PORTS|
|IO-050|Reply|地址|inputs/TLB_2/TLB_2.sv:97|O/64|Generated|io_requestor_0_resp_bits_fullva|访存0|E-RTL-PORTS|
|IO-051|Reply|属性|inputs/TLB_2/TLB_2.sv:98|O/2|Generated|io_requestor_0_resp_bits_pbmt_0|访存0|E-RTL-PORTS|
|IO-052|Reply|缺失|inputs/TLB_2/TLB_2.sv:99|O/1|Generated|io_requestor_0_resp_bits_miss|访存0|E-RTL-PORTS|
|IO-053|Reply|非叶|inputs/TLB_2/TLB_2.sv:100|O/1|Generated|io_requestor_0_resp_bits_isForVSnonLeafPTE|访存0|E-RTL-PORTS|
|IO-054|Reply|扩展|inputs/TLB_2/TLB_2.sv:101|O/1|Generated|io_requestor_0_resp_bits_excp_0_vaNeedExt|访存0|E-RTL-PORTS|
|IO-055|Reply|属性|inputs/TLB_2/TLB_2.sv:102|O/1|Generated|io_requestor_0_resp_bits_excp_0_isHyper|访存0|E-RTL-PORTS|
|IO-056|Reply|异常|inputs/TLB_2/TLB_2.sv:103|O/1|Generated|io_requestor_0_resp_bits_excp_0_gpf_ld|访存0|E-RTL-PORTS|
|IO-057|Reply|异常|inputs/TLB_2/TLB_2.sv:104|O/1|Generated|io_requestor_0_resp_bits_excp_0_gpf_st|访存0|E-RTL-PORTS|
|IO-058|Reply|异常|inputs/TLB_2/TLB_2.sv:105|O/1|Generated|io_requestor_0_resp_bits_excp_0_pf_ld|访存0|E-RTL-PORTS|
|IO-059|Reply|异常|inputs/TLB_2/TLB_2.sv:106|O/1|Generated|io_requestor_0_resp_bits_excp_0_pf_st|访存0|E-RTL-PORTS|
|IO-060|Reply|异常|inputs/TLB_2/TLB_2.sv:107|O/1|Generated|io_requestor_0_resp_bits_excp_0_af_ld|访存0|E-RTL-PORTS|
|IO-061|Reply|异常|inputs/TLB_2/TLB_2.sv:108|O/1|Generated|io_requestor_0_resp_bits_excp_0_af_st|访存0|E-RTL-PORTS|
|IO-062|Query|有效|inputs/TLB_2/TLB_2.sv:109|I/1|Generated|io_requestor_1_req_valid|访存1|E-RTL-PORTS|
|IO-063|Query|地址|inputs/TLB_2/TLB_2.sv:110|I/50|Generated|io_requestor_1_req_bits_vaddr|访存1|E-RTL-PORTS|
|IO-064|Query|地址|inputs/TLB_2/TLB_2.sv:111|I/64|Generated|io_requestor_1_req_bits_fullva|访存1|E-RTL-PORTS|
|IO-065|Query|预检|inputs/TLB_2/TLB_2.sv:112|I/1|Generated|io_requestor_1_req_bits_checkfullva|访存1|E-RTL-PORTS|
|IO-066|Query|命令|inputs/TLB_2/TLB_2.sv:113|I/3|Generated|io_requestor_1_req_bits_cmd|访存1|E-RTL-PORTS|
|IO-067|Query|属性|inputs/TLB_2/TLB_2.sv:114|I/1|Generated|io_requestor_1_req_bits_hyperinst|访存1|E-RTL-PORTS|
|IO-068|Query|属性|inputs/TLB_2/TLB_2.sv:115|I/1|Generated|io_requestor_1_req_bits_fromHwPrefetch|访存1|E-RTL-PORTS|
|IO-069|Query|ROB|inputs/TLB_2/TLB_2.sv:116|I/1|Generated|io_requestor_1_req_bits_debug_robIdx_flag|访存1|E-RTL-PORTS|
|IO-070|Query|ROB|inputs/TLB_2/TLB_2.sv:117|I/8|Generated|io_requestor_1_req_bits_debug_robIdx_value|访存1|E-RTL-PORTS|
|IO-071|Query|ROB|inputs/TLB_2/TLB_2.sv:118|I/1|Generated|io_requestor_1_req_bits_debug_robIdx_isFormer|访存1|E-RTL-PORTS|
|IO-072|Query|取消|inputs/TLB_2/TLB_2.sv:119|I/1|Generated|io_requestor_1_req_kill|响应拍|E-RTL-PORTS|
|IO-073|Reply|有效|inputs/TLB_2/TLB_2.sv:120|O/1|Generated|io_requestor_1_resp_valid|访存1|E-RTL-PORTS|
|IO-074|Reply|地址|inputs/TLB_2/TLB_2.sv:121|O/48|Generated|io_requestor_1_resp_bits_paddr_0|访存1|E-RTL-PORTS|
|IO-075|Reply|地址|inputs/TLB_2/TLB_2.sv:122|O/64|Generated|io_requestor_1_resp_bits_gpaddr_0|访存1|E-RTL-PORTS|
|IO-076|Reply|地址|inputs/TLB_2/TLB_2.sv:123|O/64|Generated|io_requestor_1_resp_bits_fullva|访存1|E-RTL-PORTS|
|IO-077|Reply|属性|inputs/TLB_2/TLB_2.sv:124|O/2|Generated|io_requestor_1_resp_bits_pbmt_0|访存1|E-RTL-PORTS|
|IO-078|Reply|缺失|inputs/TLB_2/TLB_2.sv:125|O/1|Generated|io_requestor_1_resp_bits_miss|访存1|E-RTL-PORTS|
|IO-079|Reply|非叶|inputs/TLB_2/TLB_2.sv:126|O/1|Generated|io_requestor_1_resp_bits_isForVSnonLeafPTE|访存1|E-RTL-PORTS|
|IO-080|Reply|扩展|inputs/TLB_2/TLB_2.sv:127|O/1|Generated|io_requestor_1_resp_bits_excp_0_vaNeedExt|访存1|E-RTL-PORTS|
|IO-081|Reply|属性|inputs/TLB_2/TLB_2.sv:128|O/1|Generated|io_requestor_1_resp_bits_excp_0_isHyper|访存1|E-RTL-PORTS|
|IO-082|Reply|异常|inputs/TLB_2/TLB_2.sv:129|O/1|Generated|io_requestor_1_resp_bits_excp_0_gpf_ld|访存1|E-RTL-PORTS|
|IO-083|Reply|异常|inputs/TLB_2/TLB_2.sv:130|O/1|Generated|io_requestor_1_resp_bits_excp_0_gpf_st|访存1|E-RTL-PORTS|
|IO-084|Reply|异常|inputs/TLB_2/TLB_2.sv:131|O/1|Generated|io_requestor_1_resp_bits_excp_0_pf_ld|访存1|E-RTL-PORTS|
|IO-085|Reply|异常|inputs/TLB_2/TLB_2.sv:132|O/1|Generated|io_requestor_1_resp_bits_excp_0_pf_st|访存1|E-RTL-PORTS|
|IO-086|Reply|异常|inputs/TLB_2/TLB_2.sv:133|O/1|Generated|io_requestor_1_resp_bits_excp_0_af_ld|访存1|E-RTL-PORTS|
|IO-087|Reply|异常|inputs/TLB_2/TLB_2.sv:134|O/1|Generated|io_requestor_1_resp_bits_excp_0_af_st|访存1|E-RTL-PORTS|
|IO-088|Order|重定向|inputs/TLB_2/TLB_2.sv:135|I/1|Generated|io_redirect_valid|ROB|E-RTL-PORTS|
|IO-089|Order|重定向|inputs/TLB_2/TLB_2.sv:136|I/1|Generated|io_redirect_bits_level|ROB|E-RTL-PORTS|
|IO-090|Order|重定向|inputs/TLB_2/TLB_2.sv:137|I/1|Generated|io_redirect_bits_robIdx_flag|ROB|E-RTL-PORTS|
|IO-091|Order|重定向|inputs/TLB_2/TLB_2.sv:138|I/8|Generated|io_redirect_bits_robIdx_value|ROB|E-RTL-PORTS|
|IO-092|Order|重定向|inputs/TLB_2/TLB_2.sv:139|I/1|Generated|io_redirect_bits_robIdx_isFormer|ROB|E-RTL-PORTS|
|IO-093|Walk|有效|inputs/TLB_2/TLB_2.sv:140|O/1|Generated|io_ptw_req_0_valid|PTW|E-RTL-PORTS|
|IO-094|Walk|页号|inputs/TLB_2/TLB_2.sv:141|O/38|Generated|io_ptw_req_0_bits_vpn|PTW|E-RTL-PORTS|
|IO-095|Walk|阶段|inputs/TLB_2/TLB_2.sv:142|O/2|Generated|io_ptw_req_0_bits_s2xlate|PTW|E-RTL-PORTS|
|IO-096|Walk|补取|inputs/TLB_2/TLB_2.sv:143|O/1|Generated|io_ptw_req_0_bits_getGpa|PTW|E-RTL-PORTS|
|IO-097|Walk|来源|inputs/TLB_2/TLB_2.sv:144|O/1|Generated|io_ptw_req_0_bits_fromHwPrefetch|PTW|E-RTL-PORTS|
|IO-098|Walk|有效|inputs/TLB_2/TLB_2.sv:145|O/1|Generated|io_ptw_req_1_valid|PTW|E-RTL-PORTS|
|IO-099|Walk|页号|inputs/TLB_2/TLB_2.sv:146|O/38|Generated|io_ptw_req_1_bits_vpn|PTW|E-RTL-PORTS|
|IO-100|Walk|阶段|inputs/TLB_2/TLB_2.sv:147|O/2|Generated|io_ptw_req_1_bits_s2xlate|PTW|E-RTL-PORTS|
|IO-101|Walk|补取|inputs/TLB_2/TLB_2.sv:148|O/1|Generated|io_ptw_req_1_bits_getGpa|PTW|E-RTL-PORTS|
|IO-102|Walk|来源|inputs/TLB_2/TLB_2.sv:149|O/1|Generated|io_ptw_req_1_bits_fromHwPrefetch|PTW|E-RTL-PORTS|
|IO-103|Return|有效|inputs/TLB_2/TLB_2.sv:150|I/1|Generated|io_ptw_resp_valid|PTW|E-RTL-PORTS|
|IO-104|Return|阶段|inputs/TLB_2/TLB_2.sv:151|I/2|Generated|io_ptw_resp_bits_s2xlate|PTW|E-RTL-PORTS|
|IO-105|Return|S1|inputs/TLB_2/TLB_2.sv:152|I/35|Generated|io_ptw_resp_bits_s1_entry_tag|PTW|E-RTL-PORTS|
|IO-106|Return|S1|inputs/TLB_2/TLB_2.sv:153|I/16|Generated|io_ptw_resp_bits_s1_entry_asid|PTW|E-RTL-PORTS|
|IO-107|Return|S1|inputs/TLB_2/TLB_2.sv:154|I/14|Generated|io_ptw_resp_bits_s1_entry_vmid|PTW|E-RTL-PORTS|
|IO-108|Return|S1|inputs/TLB_2/TLB_2.sv:155|I/1|Generated|io_ptw_resp_bits_s1_entry_n|PTW|E-RTL-PORTS|
|IO-109|Return|S1|inputs/TLB_2/TLB_2.sv:156|I/2|Generated|io_ptw_resp_bits_s1_entry_pbmt|PTW|E-RTL-PORTS|
|IO-110|Return|一级权限|inputs/TLB_2/TLB_2.sv:157|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_d|PTW|E-RTL-PORTS|
|IO-111|Return|一级权限|inputs/TLB_2/TLB_2.sv:158|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_a|PTW|E-RTL-PORTS|
|IO-112|Return|一级权限|inputs/TLB_2/TLB_2.sv:159|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_g|PTW|E-RTL-PORTS|
|IO-113|Return|一级权限|inputs/TLB_2/TLB_2.sv:160|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_u|PTW|E-RTL-PORTS|
|IO-114|Return|一级权限|inputs/TLB_2/TLB_2.sv:161|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_x|PTW|E-RTL-PORTS|
|IO-115|Return|一级权限|inputs/TLB_2/TLB_2.sv:162|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_w|PTW|E-RTL-PORTS|
|IO-116|Return|一级权限|inputs/TLB_2/TLB_2.sv:163|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_r|PTW|E-RTL-PORTS|
|IO-117|Return|S1|inputs/TLB_2/TLB_2.sv:164|I/2|Generated|io_ptw_resp_bits_s1_entry_level|PTW|E-RTL-PORTS|
|IO-118|Return|S1|inputs/TLB_2/TLB_2.sv:165|I/1|Generated|io_ptw_resp_bits_s1_entry_v|PTW|E-RTL-PORTS|
|IO-119|Return|S1|inputs/TLB_2/TLB_2.sv:166|I/41|Generated|io_ptw_resp_bits_s1_entry_ppn|PTW|E-RTL-PORTS|
|IO-120|Return|S1|inputs/TLB_2/TLB_2.sv:167|I/3|Generated|io_ptw_resp_bits_s1_addr_low|PTW|E-RTL-PORTS|
|IO-121|Return|页号低位|inputs/TLB_2/TLB_2.sv:168|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_0|PTW|E-RTL-PORTS|
|IO-122|Return|页号低位|inputs/TLB_2/TLB_2.sv:169|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_1|PTW|E-RTL-PORTS|
|IO-123|Return|页号低位|inputs/TLB_2/TLB_2.sv:170|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_2|PTW|E-RTL-PORTS|
|IO-124|Return|页号低位|inputs/TLB_2/TLB_2.sv:171|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_3|PTW|E-RTL-PORTS|
|IO-125|Return|页号低位|inputs/TLB_2/TLB_2.sv:172|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_4|PTW|E-RTL-PORTS|
|IO-126|Return|页号低位|inputs/TLB_2/TLB_2.sv:173|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_5|PTW|E-RTL-PORTS|
|IO-127|Return|页号低位|inputs/TLB_2/TLB_2.sv:174|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_6|PTW|E-RTL-PORTS|
|IO-128|Return|页号低位|inputs/TLB_2/TLB_2.sv:175|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_7|PTW|E-RTL-PORTS|
|IO-129|Return|有效索引|inputs/TLB_2/TLB_2.sv:176|I/1|Generated|io_ptw_resp_bits_s1_valididx_0|PTW|E-RTL-PORTS|
|IO-130|Return|有效索引|inputs/TLB_2/TLB_2.sv:177|I/1|Generated|io_ptw_resp_bits_s1_valididx_1|PTW|E-RTL-PORTS|
|IO-131|Return|有效索引|inputs/TLB_2/TLB_2.sv:178|I/1|Generated|io_ptw_resp_bits_s1_valididx_2|PTW|E-RTL-PORTS|
|IO-132|Return|有效索引|inputs/TLB_2/TLB_2.sv:179|I/1|Generated|io_ptw_resp_bits_s1_valididx_3|PTW|E-RTL-PORTS|
|IO-133|Return|有效索引|inputs/TLB_2/TLB_2.sv:180|I/1|Generated|io_ptw_resp_bits_s1_valididx_4|PTW|E-RTL-PORTS|
|IO-134|Return|有效索引|inputs/TLB_2/TLB_2.sv:181|I/1|Generated|io_ptw_resp_bits_s1_valididx_5|PTW|E-RTL-PORTS|
|IO-135|Return|有效索引|inputs/TLB_2/TLB_2.sv:182|I/1|Generated|io_ptw_resp_bits_s1_valididx_6|PTW|E-RTL-PORTS|
|IO-136|Return|有效索引|inputs/TLB_2/TLB_2.sv:183|I/1|Generated|io_ptw_resp_bits_s1_valididx_7|PTW|E-RTL-PORTS|
|IO-137|Return|PTE索引|inputs/TLB_2/TLB_2.sv:184|I/1|Generated|io_ptw_resp_bits_s1_pteidx_0|PTW|E-RTL-PORTS|
|IO-138|Return|PTE索引|inputs/TLB_2/TLB_2.sv:185|I/1|Generated|io_ptw_resp_bits_s1_pteidx_1|PTW|E-RTL-PORTS|
|IO-139|Return|PTE索引|inputs/TLB_2/TLB_2.sv:186|I/1|Generated|io_ptw_resp_bits_s1_pteidx_2|PTW|E-RTL-PORTS|
|IO-140|Return|PTE索引|inputs/TLB_2/TLB_2.sv:187|I/1|Generated|io_ptw_resp_bits_s1_pteidx_3|PTW|E-RTL-PORTS|
|IO-141|Return|PTE索引|inputs/TLB_2/TLB_2.sv:188|I/1|Generated|io_ptw_resp_bits_s1_pteidx_4|PTW|E-RTL-PORTS|
|IO-142|Return|PTE索引|inputs/TLB_2/TLB_2.sv:189|I/1|Generated|io_ptw_resp_bits_s1_pteidx_5|PTW|E-RTL-PORTS|
|IO-143|Return|PTE索引|inputs/TLB_2/TLB_2.sv:190|I/1|Generated|io_ptw_resp_bits_s1_pteidx_6|PTW|E-RTL-PORTS|
|IO-144|Return|PTE索引|inputs/TLB_2/TLB_2.sv:191|I/1|Generated|io_ptw_resp_bits_s1_pteidx_7|PTW|E-RTL-PORTS|
|IO-145|Return|一级异常|inputs/TLB_2/TLB_2.sv:192|I/1|Generated|io_ptw_resp_bits_s1_pf|PTW|E-RTL-PORTS|
|IO-146|Return|一级异常|inputs/TLB_2/TLB_2.sv:193|I/1|Generated|io_ptw_resp_bits_s1_af|PTW|E-RTL-PORTS|
|IO-147|Return|S2|inputs/TLB_2/TLB_2.sv:194|I/38|Generated|io_ptw_resp_bits_s2_entry_tag|PTW|E-RTL-PORTS|
|IO-148|Return|S2|inputs/TLB_2/TLB_2.sv:195|I/14|Generated|io_ptw_resp_bits_s2_entry_vmid|PTW|E-RTL-PORTS|
|IO-149|Return|S2|inputs/TLB_2/TLB_2.sv:196|I/1|Generated|io_ptw_resp_bits_s2_entry_n|PTW|E-RTL-PORTS|
|IO-150|Return|S2|inputs/TLB_2/TLB_2.sv:197|I/2|Generated|io_ptw_resp_bits_s2_entry_pbmt|PTW|E-RTL-PORTS|
|IO-151|Return|S2|inputs/TLB_2/TLB_2.sv:198|I/38|Generated|io_ptw_resp_bits_s2_entry_ppn|PTW|E-RTL-PORTS|
|IO-152|Return|二级权限|inputs/TLB_2/TLB_2.sv:199|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_d|PTW|E-RTL-PORTS|
|IO-153|Return|二级权限|inputs/TLB_2/TLB_2.sv:200|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_a|PTW|E-RTL-PORTS|
|IO-154|Return|二级权限|inputs/TLB_2/TLB_2.sv:201|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_x|PTW|E-RTL-PORTS|
|IO-155|Return|二级权限|inputs/TLB_2/TLB_2.sv:202|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_w|PTW|E-RTL-PORTS|
|IO-156|Return|二级权限|inputs/TLB_2/TLB_2.sv:203|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_r|PTW|E-RTL-PORTS|
|IO-157|Return|S2|inputs/TLB_2/TLB_2.sv:204|I/2|Generated|io_ptw_resp_bits_s2_entry_level|PTW|E-RTL-PORTS|
|IO-158|Return|二级异常|inputs/TLB_2/TLB_2.sv:205|I/1|Generated|io_ptw_resp_bits_s2_gpf|PTW|E-RTL-PORTS|
|IO-159|Return|二级异常|inputs/TLB_2/TLB_2.sv:206|I/1|Generated|io_ptw_resp_bits_s2_gaf|PTW|E-RTL-PORTS|
|IO-160|Return|补取|inputs/TLB_2/TLB_2.sv:207|I/1|Generated|io_ptw_resp_bits_getGpa|PTW|E-RTL-PORTS|
|IO-161|Return|来源|inputs/TLB_2/TLB_2.sv:208|I/1|Generated|io_ptw_resp_bits_fromHwPrefetch|PTW|E-RTL-PORTS|
|IO-162|Protect|有效|inputs/TLB_2/TLB_2.sv:209|O/1|Generated|io_pmp_0_valid|PMP|E-RTL-PORTS|
|IO-163|Protect|地址|inputs/TLB_2/TLB_2.sv:210|O/48|Generated|io_pmp_0_bits_addr|PMP|E-RTL-PORTS|
|IO-164|Protect|命令|inputs/TLB_2/TLB_2.sv:211|O/3|Generated|io_pmp_0_bits_cmd|PMP|E-RTL-PORTS|
|IO-165|Protect|有效|inputs/TLB_2/TLB_2.sv:212|O/1|Generated|io_pmp_1_valid|PMP|E-RTL-PORTS|
|IO-166|Protect|地址|inputs/TLB_2/TLB_2.sv:213|O/48|Generated|io_pmp_1_bits_addr|PMP|E-RTL-PORTS|
|IO-167|Protect|命令|inputs/TLB_2/TLB_2.sv:214|O/3|Generated|io_pmp_1_bits_cmd|PMP|E-RTL-PORTS|
|IO-168|Protect|模式|inputs/TLB_2/TLB_2.sv:215|O/2|Generated|io_pmpMode_0|PMP|E-RTL-PORTS|
|IO-169|Protect|模式|inputs/TLB_2/TLB_2.sv:216|O/2|Generated|io_pmpMode_1|PMP|E-RTL-PORTS|
|IO-170|Order|指针|inputs/TLB_2/TLB_2.sv:217|I/1|Generated|io_robPendingPtr_flag|ROB|E-RTL-PORTS|
|IO-171|Order|指针|inputs/TLB_2/TLB_2.sv:218|I/8|Generated|io_robPendingPtr_value|ROB|E-RTL-PORTS|
|IO-172|Order|指针|inputs/TLB_2/TLB_2.sv:219|I/1|Generated|io_robPendingPtr_isFormer|ROB|E-RTL-PORTS|
|IO-173|Events|翻译数|inputs/TLB_2/TLB_2.sv:220|O/6|Generated|io_perf_0_value|监视端|E-RTL-PORTS|
|IO-174|Events|遍历数|inputs/TLB_2/TLB_2.sv:221|O/6|Generated|io_perf_1_value|监视端|E-RTL-PORTS|

## 附录 B：参数、编码、状态与复位

### 参数与配置

| 参数 ID | 参数 / 派生常量 | 配置值 | 约束或裁剪 | 证据 |
| --- | --- | --- | --- | --- |
| PARAM-01 | 查询路数 | 2 | 固定展开，无 ready | E-RTL-PORTS |
| PARAM-02 | 表项数 | 48 | 有效位分别清除 | E-REL-6372981511F4 |
| PARAM-03 | 页内偏移 | 12 位 | 物理地址共 48 位 | E-MATCH |

### 编码、状态与复位

| 状态/编码 ID | 名称或编码 | 进入条件 | 退出条件 | reset 值 / 复位行为 | 证据 |
| --- | --- | --- | --- | --- | --- |
| STATE-01 | Walk 阶段 0/1/2/3 | 非虚拟为 0；虚拟时仅 VS 非零为 1，VS 为零取 2，两者非零为 3 | 请求无效不解释 | 有效清零，编码不保证 | E-MODE、E-WALK、E-OUT |
| STATE-02 | Reply 有效 | 前拍入口有效 | 前拍空泡或复位 | 异步清零 | E-REG、E-OUT |

## 附录 C：范围、文档控制、证据与版本变更

### 范围与文档控制

| 项目 | 内容 |
| --- | --- |
| 使用模板版本 | v6.0.0 |
| DUT / 顶层模块 | TLB_2 |
| Elaborated RTL 顶层 | TLB_2 |
| 文档状态 | Review |
| RTL/source 基线 | 4aef242b6b9c1b84185af94e068b75a0d5fb146a60bb52690a7ca66891ce3a54 |
| 适用配置 | Generic |
| RTL 生成状态 | provided |
| RTL 证据 | outputs/evidence/manifest.json，7207ae6c0f703ad8ce51ef86a90de3f95a9b8e370632a2567aad51fe2913f0fd，175 个端口 |
| Mermaid 图形源码 | 1 个 Markdown 围栏 |
| 生成日期 | 2026-12-23 |

| 范围或条件 | 裁定 | 理由 / 证据 |
| --- | --- | --- |
| DUT 边界 | included | E-RTL-PORTS，外部遍历及许可除外 |
| 相关模块源码（支撑正文的） | DelayN_3、DelayN_5、TlbRequestPrepare_1、TlbAccessCheck、TLBFA_2、TlbStorageWrapper_2 | 下表六项独立摘要 |
| 未覆盖验证 | 综合、仿真、回归、断言、证明和覆盖 | OPEN-VERIFY |
| 特性门控 | 无外部宏和参数覆盖 | E-MODE 运行时模式选择 |

### 证据与版本变更

| Evidence ID | 类型 | 来源位置 | Commit / 配置 | 支持内容 |
| --- | --- | --- | --- | --- |
| E-RTL-PORTS | RTL/ports | inputs/TLB_2/TLB_2.sv:46-222 | Generic | 扁平端口 |
| E-MODE | RTL | outputs/evidence/TLB_2.preprocessed.sv:18898-18960 | Generic | 翻译与 ROB 条件 |
| E-MATCH | RTL | outputs/evidence/TLB_2.preprocessed.sv:18961-19510 | Generic | 双路匹配、地址、GPA 候选 |
| E-WALK | RTL | outputs/evidence/TLB_2.preprocessed.sv:19511-20005 | Generic | 遍历请求及抑制 |
| E-REG | RTL | outputs/evidence/TLB_2.preprocessed.sv:20006-20329 | Generic | 入口、返回历史、统计和复位 |
| E-LINK | RTL | outputs/evidence/TLB_2.preprocessed.sv:20535-21003 | Generic | 延迟、表写入和检查连接 |
| E-OUT | RTL | outputs/evidence/TLB_2.preprocessed.sv:21004-21123 | Generic | 地址、异常与侧带 |
| E-REL-C83A02980C7F | Related source | inputs/TLB_2/DelayN_3.sv:46-133 | 7473ee71fedf255b5041b5dccb772b9a9c9241b2cdef802bfb9ac7e54d2213ce | 失效延迟 |
| E-REL-28DF45AFF680 | Related source | inputs/TLB_2/DelayN_5.sv:46-313 | 97c7a96a503ee70ba57bf8963c81f8ff14c16af5fa89b9a19c5a9956d36e067e | CSR 延迟 |
| E-REL-0C0BA7364AD6 | Related source | inputs/TLB_2/TlbAccessCheck.sv:45-102 | 6d896872fd11f29ee378c7284e31832e11763ea1b09362f4b215606ecc3c659c | 权限和 PBMT |
| E-REL-24FF453B0578 | Related source | inputs/TLB_2/TlbRequestPrepare_1.sv:32-105 | 3e077de385c63830cfc762c14f92bd28a7ea1d4160ed6973b629955fac6a2d49 | 地址预检 |
| E-REL-6372981511F4 | Related source | inputs/TLB_2/TLBFA_2.sv:8014-10652 | daa44150c4e66858e353b1c522afe245acbfbd3eb613765f5907c966b69c4d39 | 有效位和失效 |
| E-REL-2AC5E7936E16 | Related source | inputs/TLB_2/TlbStorageWrapper_2.sv:176-590 | 75ab080da027d6e3bfe97171ed59e3aa0ab1c057d2daea5969b49e51bf3b792f | 替换历史与写路选择 |

| 版本变更 ID | 变更类型 | 本次变更 | 影响范围 | 依据 |
| --- | --- | --- | --- | --- |
| CHANGE-01 | Initial | 建立双路翻译行为及检查矩阵 | 全文 | E-RTL-PORTS、E-OUT |

## 附录 D：CK 追溯矩阵

### 功能组与 FC

| FC | 所属 FG | 验证目标 | 关联行为 | Testplan 行 |
| --- | --- | --- | --- | --- |
| FC-PIPE | FG-API | 入口和交付对齐 | P-PIPE | 1-2 |
| FC-ADDR | FG-CORE | 地址异常选择 | P-LOOKUP | 3 |
| FC-REFILL | FG-RECOVERY | 抑制和恢复 | P-WALK | 4-5 |

### CK 追溯

| CK | FC | 检查目标 | Style | 属性状态 | Test Case | Coverage | 签核状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CK-INPUT | FC-PIPE | 输入约束 | Assume | Planned | CASE-NORMAL | COV-PIPE | OPEN |
| CK-ALIGN | FC-PIPE | 逐拍对齐 | Seq | Planned | CASE-NORMAL | COV-PIPE | OPEN |
| CK-SELECT | FC-ADDR | 选择优先级 | Seq | Planned | CASE-BOUNDARY | COV-ADDR | OPEN |
| CK-FENCE | FC-REFILL | 遍历与失效 | Seq | Planned | CASE-RECOVERY | COV-RETRY | OPEN |
| CK-GPA | FC-REFILL | 补取竞争 | Cover | Planned | CASE-RECOVERY | COV-GPA | OPEN |

## 附录 E：场景视角 Test Case

### CASE-NORMAL：两路连续交付

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| 访存端、DUT、PMP | 预热结束 | 两路不同命令 | 逐路对齐 | FC-PIPE、CK-INPUT、CK-ALIGN |

**参与者与前置条件**：访存端完成空拍预热，监视端记录基准周期。

1. 交替发送单路、双路与空泡，再在有效期间复位。
2. 对照请求日志检查两端交付与延迟统计，并观察释放后首笔请求。

**验收标准**：依 P-PIPE 核对 CK-INPUT、CK-ALIGN 无违约，COV-PIPE 各箱命中。

### CASE-BOUNDARY：同页广播与权限边界

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| 遍历器、访存端、DUT | 已写入可读页 | 新页号广播与同页查询 | 选新页号及对应权限 | FC-ADDR、CK-SELECT |

**参与者与前置条件**：模型与 DUT 预置一致映射，准备不同的返回页号。

1. 先重查旧页，再同时广播和查询；分别改变写脏位、访问位及完整地址高位。
2. 切换至仅二级及直通配置，稳定两拍后重测，记录异常及地址。

**验收标准**：按 P-LOOKUP 比较 CK-SELECT，COV-ADDR 各来源及故障均有正确样本。

### CASE-RECOVERY：回填冲突与补取释放

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| 控制端、ROB、遍历器、DUT | 冷表或已构造客户故障 | 取消、失效、重定向 | 抑制与重发符合模型 | FC-REFILL、CK-FENCE、CK-GPA |

**参与者与前置条件**：控制端能精确安排失效生效拍，遍历器可延后广播。

1. 对冷页分别取消和正常回填；另用冷页令广播与延迟失效相撞，隔两个空拍重查。
2. 对比冷缺失的普通遍历与双路命中客户故障后的补取标志，改变指针匹配，在占用期间发送异页请求，记录受阻拍。
3. 用匹配重定向清理后重试，比较存活请求与被取消请求的遍历输出。

**验收标准**：按 P-WALK 核对 CK-FENCE、CK-GPA，COV-RETRY 与 COV-GPA 分箱齐全且无陈旧命中。

<!-- rtl2spec: {"config": "Generic", "date": "2026-12-23", "generation_status": "provided", "module": "TLB_2", "rtl_sha256": "7207ae6c0f703ad8ce51ef86a90de3f95a9b8e370632a2567aad51fe2913f0fd", "source_baseline": "4aef242b6b9c1b84185af94e068b75a0d5fb146a60bb52690a7ca66891ce3a54", "template_version": "v6.0.0"} -->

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
| `io_requestor_0_req_bits_fullva` | input | 64 |
| `io_requestor_0_req_bits_checkfullva` | input | 1 |
| `io_requestor_0_req_bits_cmd` | input | 3 |
| `io_requestor_0_req_bits_hyperinst` | input | 1 |
| `io_requestor_0_req_bits_fromHwPrefetch` | input | 1 |
| `io_requestor_0_req_bits_debug_robIdx_flag` | input | 1 |
| `io_requestor_0_req_bits_debug_robIdx_value` | input | 8 |
| `io_requestor_0_req_bits_debug_robIdx_isFormer` | input | 1 |
| `io_requestor_0_req_kill` | input | 1 |
| `io_requestor_0_resp_valid` | output | 1 |
| `io_requestor_0_resp_bits_paddr_0` | output | 48 |
| `io_requestor_0_resp_bits_gpaddr_0` | output | 64 |
| `io_requestor_0_resp_bits_fullva` | output | 64 |
| `io_requestor_0_resp_bits_pbmt_0` | output | 2 |
| `io_requestor_0_resp_bits_miss` | output | 1 |
| `io_requestor_0_resp_bits_isForVSnonLeafPTE` | output | 1 |
| `io_requestor_0_resp_bits_excp_0_vaNeedExt` | output | 1 |
| `io_requestor_0_resp_bits_excp_0_isHyper` | output | 1 |
| `io_requestor_0_resp_bits_excp_0_gpf_ld` | output | 1 |
| `io_requestor_0_resp_bits_excp_0_gpf_st` | output | 1 |
| `io_requestor_0_resp_bits_excp_0_pf_ld` | output | 1 |
| `io_requestor_0_resp_bits_excp_0_pf_st` | output | 1 |
| `io_requestor_0_resp_bits_excp_0_af_ld` | output | 1 |
| `io_requestor_0_resp_bits_excp_0_af_st` | output | 1 |
| `io_requestor_1_req_valid` | input | 1 |
| `io_requestor_1_req_bits_vaddr` | input | 50 |
| `io_requestor_1_req_bits_fullva` | input | 64 |
| `io_requestor_1_req_bits_checkfullva` | input | 1 |
| `io_requestor_1_req_bits_cmd` | input | 3 |
| `io_requestor_1_req_bits_hyperinst` | input | 1 |
| `io_requestor_1_req_bits_fromHwPrefetch` | input | 1 |
| `io_requestor_1_req_bits_debug_robIdx_flag` | input | 1 |
| `io_requestor_1_req_bits_debug_robIdx_value` | input | 8 |
| `io_requestor_1_req_bits_debug_robIdx_isFormer` | input | 1 |
| `io_requestor_1_req_kill` | input | 1 |
| `io_requestor_1_resp_valid` | output | 1 |
| `io_requestor_1_resp_bits_paddr_0` | output | 48 |
| `io_requestor_1_resp_bits_gpaddr_0` | output | 64 |
| `io_requestor_1_resp_bits_fullva` | output | 64 |
| `io_requestor_1_resp_bits_pbmt_0` | output | 2 |
| `io_requestor_1_resp_bits_miss` | output | 1 |
| `io_requestor_1_resp_bits_isForVSnonLeafPTE` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_vaNeedExt` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_isHyper` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_gpf_ld` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_gpf_st` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_pf_ld` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_pf_st` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_af_ld` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_af_st` | output | 1 |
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
| `io_pmp_0_bits_cmd` | output | 3 |
| `io_pmp_1_valid` | output | 1 |
| `io_pmp_1_bits_addr` | output | 48 |
| `io_pmp_1_bits_cmd` | output | 3 |
| `io_pmpMode_0` | output | 2 |
| `io_pmpMode_1` | output | 2 |
| `io_robPendingPtr_flag` | input | 1 |
| `io_robPendingPtr_value` | input | 8 |
| `io_robPendingPtr_isFormer` | input | 1 |
| `io_perf_0_value` | output | 6 |
| `io_perf_1_value` | output | 6 |
