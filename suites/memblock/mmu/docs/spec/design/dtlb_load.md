# TLB_1 设计规格

基线 `public-9b0eeb0a5`，DefaultConfig，单核。真实顶层 `TLB_1`。RTL 文件 `TLB_1.sv`，SHA-256 为 `95db6d89f437e015a7e81747bcd5219a82c1f9b6fed0d39628552f422bcc69ca`。

| 参考规格 | 输入文件 SHA-256 |
|---|---|
| `TLB_1_design_document_zh.md` | `a7c42f1ae46a791ce82b09ab1bedb38970fed37f588e44165a322713690ea7b9` |

## 文档摘要

**模块职责**

TLB_1 为四路访存请求并行查询地址翻译，给出物理地址、内存类型、异常和重放提示。未命中时可向页表遍历器（PTW）发请求；遍历和最终物理保护判定由外部完成。

**输入与生产者**

- 访存单元送入 `Query`，控制侧提供 `Context`、`Fence` 和 `Recover`，PTW 广播 `Return`。

**输出与消费者**

- 请求方采样 `Result` 与 `Retry`，PTW 接收 `Walk`，保护单元使用 `Protect`，性能模块读取 `Count`。

**关键概念**

- **响应有效**只表示一次查询有结果；缺页、未命中与可直接使用物理地址要分别判断。
- **返回旁路**让匹配的 PTW 数据参与同拍查询，独立于是否准许写入表项。

**关键延迟与容量**

每拍最多四个查询，下一拍各路独立响应；48 项全相联存储，共享一路返回。外部遍历时延和在途容量见 OPEN-ENV。

**验证范围**

计划检查接受、预检、查表、旁路、权限、回填竞争、GPA 补取、重放、保护与计数。执行证据见 OPEN-RUN。

**开放项**

OPEN-ENV、OPEN-RUN。

## 设计概览

### 职责与边界

P-ISSUE 描述入口和结果有效性，P-LOOKUP 解释地址与错误，P-FILL 规定共享表更新，P-WALK 区分未命中与发出遍历，P-SIDE 解释保护和性能接口。模块没有遍历完成队列，也没有保护结果输入。

### 事务模型

1. **产生**：请求方在采样沿前给出有效载荷和随包取消位；控制侧连续提供上下文。
2. **接受**：每路 valid 即采样，未复位且未随包取消才形成有效响应义务。无 ready 和等待保持协议。
3. **处理**：预检与表查询并行；匹配的返回可在下拍覆盖表读数据。需要遍历时独立发出请求，目标接受依赖外部采样。
4. **完成**：请求方在响应有效拍消费，包括 miss；没有应答保持或自动将晚到返回变成原请求的第二个响应。有效返回另行采样，可供后续重查。
5. **取消与恢复**：异步复位清有效性；晚取消参与重放，重定向参与 GPA 记录清理。栅栏限制回填并按范围失效，不直接取消所有已采样响应。

### 数据与控制通路

| 逻辑接口 | 生产者 / 消费者 | 方向 | 事务阶段 | 有效与背压约束 |
| --- | --- | --- | --- | --- |
| `Timing` | 系统 / DUT | 输入 | 全程 | 上升沿，高有效异步复位部分寄存器 |
| `Query` | 访存 / DUT | 输入 | 接受 | 四路 valid，无 ready，晚取消仅路0至2 |
| `Context` | CSR / DUT | 输入 | 配置 | 每拍采样，无握手 |
| `Fence` | 控制侧 / DUT | 输入 | 失效 | valid 随参数延迟两级 |
| `Recover` | ROB / DUT | 输入 | 恢复 | 重定向有 valid，待处理指针连续提供 |
| `Result` | DUT / 访存 | 输出 | 消费 | 各路 valid 当拍取走 |
| `Walk` | DUT / PTW | 输出 | 目标请求 | 各路 valid 无接受反馈 |
| `Return` | PTW / DUT | 输入 | 返回 | 单路 valid，无反压 |
| `Retry` | DUT / 调度侧 | 输出 | 恢复 | 逐拍指示，无确认 |
| `Protect` | DUT / PMP | 输出 | 检查 | 独立 valid，无 ready |
| `Count` | DUT / 计数侧 | 输出 | 观测 | 连续数值，无 valid |

Query 的页号查表，页内偏移随请求保留；Return 同时送匹配与写入路径。权限和预检决定 Result 异常，内部缺失原因决定 Walk 或 Retry。

### 关键资源与冲突

| 资源 | 类型 / 容量 | 写入 / 产生 | 读取 / 消费 | 冲突 / 优先级 | 观测点 |
| --- | --- | --- | --- | --- | --- |
| 请求历史 | 每路一级 | 有效请求更新数据 | 下一拍给出结果 | 旧结果消费同时可收新请求 | Result |
| 翻译表 | 48 项，四读一回填 | 合格返回 | 以页号和上下文查询 | 满时按替换索引写，失效见 P-FILL | 重查命中 |
| GPA 补取记录 | 共享一组页号与翻译类型 | 符合条件的客体异常 | 匹配补取后重查使用 | 冲突可重放，清理见 P-WALK | Retry、Walk |

### 时序与状态

本文以沿前为第 n 拍、该沿更新后为 n+1 拍。请求结果同路顺序输出，跨路可并行，无公开忙状态。复位断言清响应有效，释放后首沿即可采样；数据、直通选择、延迟配置与性能流水并非全部复位，环境应先用空请求、零直通、无返回和无栅栏灌入稳定配置至少两拍，再启用业务。无效数据不作零值比较。

```mermaid
flowchart LR
  Q[Query] --> A[预检和四路查表]
  C[Context] --> A
  R[Return] --> B[返回匹配]
  R --> W[回填门控]
  F[Fence] --> W
  W --> A
  A --> M[地址与权限选择]
  B --> M
  M --> O[Result 和 Protect]
  M --> T[Walk 或 Retry]
  H[Recover] --> T
```

## 功能行为

### P-ISSUE：入口采样与响应资格

**激励条件**：Timing 上升沿分别观察四路 Query 的 valid、随包取消和地址、命令；复位可在两沿之间断言。

**处理过程**：valid 使能地址、有效完整地址和命令等请求寄存，并驱动表查询；每沿重新计算每路响应资格为 valid 且未随包取消。空拍允许旧数据留存。

**输出与状态结果**：Result 有效位直接取对应资格，命中与否不参与。路0给出读写异常，路1、2只公开读异常，路3仅一路物理地址、类型、miss 和读异常等精简结果。

**时延与顺序**：n 拍采样，n+1 拍消费，无背压；连续有效是多个请求，无下游确认或排队等待。

**边界与恢复**：复位异步清四路资格，优先于采样。释放后空拍无有效结果。随包取消不阻止载荷采样，晚取消不撤销 Result，有关副带分别见 P-WALK、P-SIDE。

**配置裁剪**：地址翻译关闭仍按原节奏发结果；路3没有独立晚取消输入，不引入该路径。

**证据**：E-RTL-PORTS、E-REG、E-OUT、E-LINK。

### P-LOOKUP：预检、地址旁路与权限

**激励条件**：Query 给出虚址、完整地址检查位、访问类型及虚拟化属性；Context 两级延迟后的值参与预检，Return 可与查询同时有效。

**处理过程**：按普通数据特权或虚拟访问特权、模式8/9与虚拟化选择翻译。查表页号取虚址49至12位。指针屏蔽编码2、3分别保留57、48位，有一级虚址翻译时按符号扩展，否则补零；HLVX 禁用该屏蔽。有效且要求完整检查时，一级按39/48位规范地址查 PF，仅二级按41/50位上界查 GPF，未启用翻译按48位上界查 AF。Return 有效、翻译类型一致且对应级别标签、子页及适用的 ASID/global、VMID 比较通过时寄存旁路命中；下拍与表命中取或，旁路页号优先，再拼入原低12位。检查器按访问种类、U/S、SUM、MXR、HLVX、读写执行及 A/D 位判定，AF 抑制页故障，一级有效 PF 抑制 GPF，伪或非叶项不作普通一级 PF。

**输出与状态结果**：以路0为例，快速缺失为翻译开启且两源均未命中；内部 miss 还含 P-WALK 的 GPA 补取原因。预检故障优先选择对应异常并屏蔽公开 miss，但不直接屏蔽快速缺失。双级翻译优先非零一级 PBMT，否则用二级；仅二级取二级，普通或仅一级取一级。

**时延与顺序**：预检标记和返回命中随沿记录，n+1 拍组合选择结果。访问检查仍使用当时延迟后的配置，不保证整笔上下文随入口冻结。

**边界与恢复**：复位清旁路命中资格而非全部数据；空表也可旁路，失配不使用旧旁路。跨页时路0构造客体地址的基址在指令类或完整地址与请求位12不同时选零扩展请求地址。无有效响应时不消费异常。

**配置裁剪**：禁查完整地址则不产生该预检故障。翻译关闭时检查器 PBMT 为零，物理地址取原低48位或直通实时地址，表内容不决定该地址。

**证据**：E-READ、E-REG、E-OUT、E-LINK、E-REL-C4946BB640FD、E-REL-67A196900A22、E-REL-1B87BFA6E26B。

### P-FILL：共享回填、替换与栅栏

**激励条件**：每拍采样 Context、Fence，检查 Return 有效、补取属性、共享补取占用与当拍新需求。

**处理过程**：只有有效非补取返回、既无占用也无新补取需求、延迟栅栏无效且延迟的三类页表变化和虚拟化变化均未置位时才发写使能。包装层按47位替换历史产生路索引，有触碰时更新历史；表项按选路写标签、地址和权限。有效位另受清除掩码及多命中掩码控制。

**输出与状态结果**：合格写入供后续 Query 重查；失效释放有效项。以第0项为例，多命中掩码强制清除，普通清除掩码在未选写时清除；客体物理栅栏优先于虚拟栅栏再于普通栅栏，按类别和范围匹配。客体物理栅栏在第二范围位为1时清有二级翻译的项，否则再比较标识；按 ASID 的普通失效分支保护全局项。

**时延与顺序**：两级延迟后的 Fence 和 Context 在生效拍参与写入判定，表在沿更新。Return 不排队，禁止写入时不保留待写义务；同拍查询是否使用旁路另按 P-LOOKUP 判断。

**边界与恢复**：复位异步清48个有效位并将替换历史置零，不要求表数据清零。满表仍按索引替换，无入口反压；变化标记阻断回填不能推导出全表清空。

**配置裁剪**：无栅栏时不触发该类失效；补取返回不经普通写口。延迟链无复位，释放后需满足 OPEN-ENV 的配置历史约束。

**证据**：E-READ、E-LINK、E-REL-113D35DB71F3、E-REL-1B87BFA6E26B、E-REL-23A0F6502983、E-REL-2FB74F83778C。

### P-WALK：遍历发出、补取冲突与重放

**激励条件**：以路0为例，候选为有效响应资格与内部 miss 同时成立。另检查本拍晚取消与前拍原始 valid、当前和前拍 Return、Recover 及共享 GPA 记录。

**处理过程**：除翻译未命中外，客体页故障在无旁路、无匹配补取结果、非仅二级、非硬件预取且无相应前拍重定向时也引起内部 miss。补取资格比较请求与当前 ROB 待处理指针的标志、值和前序位；三者相同或命令低两位为2即满足该项，路3还允许来自 MABUF 的请求。阻塞包括当前或上一拍匹配返回、需要重试的补取、已有不同页号或翻译类型的补取且未有补取回填。晚取消命中前拍 valid 时单独请求重放。

**输出与状态结果**：无晚取消且候选成立且无阻塞才发 Walk；Retry 等于晚取消命中或候选且阻塞。发出载荷为已收虚址页号、翻译类型、客体故障补取标志和硬件预取属性。公开 miss 被预检屏蔽不能代替内部候选判断。

**时延与顺序**：在响应拍组合产生，无目标 ready，无本地等待队列；外部 PTW 是否接收和何时返回不可由发出证明。Retry 要求外部重新调度，模块不自动再次受理。

**边界与恢复**：共享记录由匹配补取结果被使用、适用的 ROB 重定向、多命中、旁路清理或计数满等条件清理。9 位计数在占用且收到有效补取返回时递增，新需求或清理等优先清零，不能当作周期超时。复位清占用及返回历史。

**配置裁剪**：路3无晚取消重放项；仅二级或硬件预取排除上述附加 miss 原因，不排除普通未命中。

**证据**：E-READ、E-DECIDE、E-REG、E-OUT。

### P-SIDE：保护地址与性能采样

**激励条件**：Query 每拍提供直通选择，Protect 地址源还包括当拍外部保护地址；Count 观察翻译使能、请求历史与 Walk 发出数。

**处理过程**：直通选择无条件寄存。Protect 有效等于响应资格或已寄存直通，直通时取实时外部地址，否则取第一物理地址；寄存的 HLVX 选择命令7，否则用寄存命令。预取或非特殊虚拟访问选择延迟数据特权，否则按虚拟特权选择。

**输出与状态结果**：四路保护有效可独立于 Result。两项 Count 分别累加各路翻译使能与前拍原始 valid 的交集、各路 Walk 有效，均为当次四路求和后零扩至6位。

**时延与顺序**：Protect 在响应拍组合输出，外部地址需在该拍对齐；两种计数从各自求和输入起延迟两级，不跨拍累积。

**边界与恢复**：空拍或取消拍若直通为1仍可使下拍保护有效，命令可能来自旧载荷。直通和计数流水无异步清零保证，复位时不能断言所有副带为零。

**配置裁剪**：直通为0时实时地址不通过该选择支路；Count 不用目标接受确认，不代表完成量。

**证据**：E-REG、E-OUT、E-READ。

## 验证策略与 Testplan

### 验证策略

按路维护一拍历史，独立建模表项和上下文；用定向竞争检查回填与重放，用断言逐拍比较控制，记分板比较地址、权限和副带。仅在检查通过后累计功能覆盖。

**优先级原则**

- P0：防止错误地址、越权、丢请求和错误重放。
- P1：检查替换、配置切换及副带对齐。
- P2：补充分布统计和低频组合。

### 验证架构与采样点

| 组件 | 责任 | 输入 / 输出 | 采样点或工件 |
| --- | --- | --- | --- |
| stimulus | 生成四路请求和返回竞争 | Query、Return、Fence | 沿前向量 |
| monitor | 分记请求、发出和消费 | Result、Walk、Retry | 逐拍日志 |
| checker | 比较翻译和副带 | 参考表、Protect、Count | 差异记录 |
| formal harness | 定义复位和历史窗口 | Timing、Context | 属性计划 |

### 功能分组

`<FG-API>`

- FC-PIPE：采样与对齐。

`<FG-CORE>`

- FC-MAP：地址与权限选择。

`<FG-RECOVERY>`

- FC-RETRY：回填冲突与重新调度。

### Testplan

| 优先级 | FC | CK | Style | 关联行为 | 检查机制 | 激励 / 前置条件 | 可观察结果 | Coverage / 场景 | 关闭标准 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | FC-PIPE | CK-ENV | Assume | P-ISSUE | 输入监视 | 复位释放后灌入两拍空请求 | 上下文稳定且直通为零 | COV-PIPE / CASE-NORMAL | 每次启动满足约束 |
| P0 | FC-PIPE | CK-VALID | Seq | P-ISSUE | Assertion | 四路连续有效穿插取消和异步复位 | 下拍资格逐路匹配，复位立即清除 | COV-PIPE / CASE-NORMAL | 全部沿零不符 |
| P0 | FC-MAP | CK-ADDR | Seq | P-LOOKUP | Scoreboard | 标签同异、预检越界、权限冲突 | 页号、偏移、类型、异常与两种缺失符合模型 | COV-MAP / CASE-NORMAL | 各源及异常零差异 |
| P1 | FC-RETRY | CK-WRITE | Seq | P-FILL | 影子表 | 空表至满表，返回与延迟栅栏重叠 | 隔开旁路后重查，仅允许写的项可命中 | COV-FILL / CASE-BOUNDARY | 替换及禁写重查一致 |
| P0 | FC-RETRY | CK-WALK | Seq | P-WALK | Assertion | 未命中叠加匹配返回、晚取消、补取冲突和重定向 | 发出与重放按候选和阻塞互斥，页号正确 | COV-WALK / CASE-RECOVERY | 每拍符合且无重复发出 |
| P1 | FC-PIPE | CK-PMP | Seq | P-SIDE | Scoreboard | 交替直通与普通地址，改变发出路数 | 实时地址、命令、特权和两级计数对齐 | COV-SIDE / CASE-BOUNDARY | 所有有效样本零差异 |
| P1 | FC-RETRY | CK-CONFLICT | Cover | P-WALK | Coverage | 占用期间不同页候选被阻塞 | 观察 Retry 且无 Walk | COV-WALK / CASE-RECOVERY | 冲突箱至少一次 |

### Coverage Summary

| Coverage ID | 目标行为 | 观察事件 | 重要取值 / 分箱 | 依赖 / 交叉 | 非法 / 忽略条件 | 有效性保护 | 关闭标准 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| COV-PIPE | P-ISSUE | 启动、采样沿及复位沿 | 空、单路、四路、取消、复位 | 路号与连续请求 | 无历史不比旧载荷 | CK-ENV、CK-VALID 对应检查通过 | 每箱至少一次 | Planned |
| COV-MAP | P-LOOKUP | 有效 Result | 直出、表、旁路、PF、GPF、AF | 模式与权限 | miss 不比最终地址 | CK-ADDR 通过 | 每箱至少一次 | Planned |
| COV-FILL | P-FILL | 返回沿及后续重查 | 空、满、禁写、替换 | 栅栏与返回 | 排除旁路干扰重查 | CK-WRITE 通过 | 每箱至少一次 | Planned |
| COV-WALK | P-WALK | 候选、晚取消或占用冲突拍 | 发出、冲突等待、返回匹配、取消、清理后重试 | 同异页与补取 | 等待不要求发出或返回 | CK-WALK 通过后采集 CK-CONFLICT | 每箱至少一次 | Planned |
| COV-SIDE | P-SIDE | 保护有效或计数历史齐备 | 直通、普通、零至四路 | 命令与地址源 | 忽略未灌满计数 | CK-PMP 通过 | 每箱至少一次 | Planned |

## 形式化属性契约

### 契约边界与执行条件

| 项目 | 约束或定义 | 依据 / 状态 |
| --- | --- | --- |
| 时钟与复位 | 上升沿采样并监测异步高复位 | E-REG |
| X 态与未知值 | 禁止有效输入未知，屏蔽无效数据 | OPEN-ENV |
| 公平性与等待界限 | 不设外部返回期限 | OPEN-ENV |
| Harness 边界 | 顶层接口，历史模型重建候选 | OPEN-RUN |

### 属性实现状态

| CK | 类型 | 契约 | 当前实现 | 属性状态 | 签核状态 |
| --- | --- | --- | --- | --- | --- |
| CK-ENV | Assume | P-ISSUE 启动约束 | 文字契约 | Planned | OPEN |
| CK-VALID | Assert | P-ISSUE 一拍资格 | 文字契约 | Planned | OPEN |
| CK-WALK | Assert | P-WALK 发出与重放 | 文字契约 | Planned | OPEN |
| CK-CONFLICT | Cover | P-WALK 异页占用冲突 | 文字契约 | Planned | OPEN |

### Assume

CK-ENV 对 P-ISSUE 假设 Timing 连续，释放避开采样沿，前两拍 Query 无效、直通为零、Context 稳定且 Fence、Return 无效；随后有效输入满足建立保持，返回内容合法。该启动约束仅用于业务场景。

### Assert

CK-VALID 对 P-ISSUE 要求复位立即压低 Result 有效，否则历史完整且期间无复位时各路有效等于前拍 Query 有效且未随包取消。CK-WALK 对 P-WALK 要求同路 Walk 和 Retry 不并存，晚取消命中优先重放，否则候选按阻塞分流，无候选且无晚取消命中时两者均低。

### Cover

CK-CONFLICT 对 P-WALK 在有共享补取、异页候选、无补取回填且无晚取消时观察 Retry，按路号交叉，CK-WALK 一致后将波形计入 COV-WALK，不等待 PTW 接受。

## Sign-off 与开放项

### 开放项

| ID | 缺口或问题 | 影响 | 关闭动作与所需证据 | 状态 |
| --- | --- | --- | --- | --- |
| OPEN-ENV | 外部采样保证、遍历容量和时限、重试调度、配置稳定窗口及直通地址对齐未提供 | 端到端活性与跨拍数据归属 | 获取系统接口契约和集成波形，核对启动与切换时序 | Open |
| OPEN-RUN | 缺少动态与形式验证工件 | 功能签核 | 执行仿真、综合、回归、断言编译、证明及覆盖，归档报告 | Open |

### 签核状态

| 项目 | 状态 | 依据 |
| --- | --- | --- |
| I/O mapping | Pass | 附录 A 对照 E-RTL-PORTS |
| Testplan | Review | 附录 D |
| Formal / assertion | Unrun | OPEN-RUN |
| Regression / coverage | Unrun | OPEN-RUN |
| 当前文档状态 | Review | OPEN-ENV、OPEN-RUN |

## 附录 A：I/O 定义与接口约束

下表编号对应 ports.csv 的零基索引。查询、结果、遍历和保护各自按本组 valid 采样，无 ready、无背压保持；晚取消和直通地址按 P-WALK、P-SIDE 单独对齐。配置、指针、计数和重放连续观察。

| IO-ID | 正文逻辑接口 | 源字段 / 端口分组 | 定义位置 | 方向 / 位宽 | 配置状态 | 精确 RTL I/O | 协议 / 对端 | 证据 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
|IO-000|Timing|时钟|inputs/TLB_1/TLB_1.sv:47|I/1|Generated|clock|上升沿|E-RTL-PORTS|
|IO-001|Timing|复位|inputs/TLB_1/TLB_1.sv:48|I/1|Generated|reset|高有效|E-RTL-PORTS|
|IO-002|Fence|失效|inputs/TLB_1/TLB_1.sv:49|I/1|Generated|io_sfence_valid|控制侧|E-RTL-PORTS|
|IO-003|Fence|范围|inputs/TLB_1/TLB_1.sv:50|I/1|Generated|io_sfence_bits_rs1|控制侧|E-RTL-PORTS|
|IO-004|Fence|范围|inputs/TLB_1/TLB_1.sv:51|I/1|Generated|io_sfence_bits_rs2|控制侧|E-RTL-PORTS|
|IO-005|Fence|范围|inputs/TLB_1/TLB_1.sv:52|I/50|Generated|io_sfence_bits_addr|控制侧|E-RTL-PORTS|
|IO-006|Fence|范围|inputs/TLB_1/TLB_1.sv:53|I/16|Generated|io_sfence_bits_id|控制侧|E-RTL-PORTS|
|IO-007|Fence|类别|inputs/TLB_1/TLB_1.sv:54|I/1|Generated|io_sfence_bits_hv|控制侧|E-RTL-PORTS|
|IO-008|Fence|类别|inputs/TLB_1/TLB_1.sv:55|I/1|Generated|io_sfence_bits_hg|控制侧|E-RTL-PORTS|
|IO-009|Context|satp|inputs/TLB_1/TLB_1.sv:56|I/4|Generated|io_csr_satp_mode|CSR|E-RTL-PORTS|
|IO-010|Context|satp|inputs/TLB_1/TLB_1.sv:57|I/16|Generated|io_csr_satp_asid|CSR|E-RTL-PORTS|
|IO-011|Context|satp|inputs/TLB_1/TLB_1.sv:58|I/1|Generated|io_csr_satp_changed|CSR|E-RTL-PORTS|
|IO-012|Context|vsatp|inputs/TLB_1/TLB_1.sv:59|I/4|Generated|io_csr_vsatp_mode|CSR|E-RTL-PORTS|
|IO-013|Context|vsatp|inputs/TLB_1/TLB_1.sv:60|I/16|Generated|io_csr_vsatp_asid|CSR|E-RTL-PORTS|
|IO-014|Context|vsatp|inputs/TLB_1/TLB_1.sv:61|I/1|Generated|io_csr_vsatp_changed|CSR|E-RTL-PORTS|
|IO-015|Context|hgatp|inputs/TLB_1/TLB_1.sv:62|I/4|Generated|io_csr_hgatp_mode|CSR|E-RTL-PORTS|
|IO-016|Context|hgatp|inputs/TLB_1/TLB_1.sv:63|I/16|Generated|io_csr_hgatp_vmid|CSR|E-RTL-PORTS|
|IO-017|Context|hgatp|inputs/TLB_1/TLB_1.sv:64|I/1|Generated|io_csr_hgatp_changed|CSR|E-RTL-PORTS|
|IO-018|Context|mbmc|inputs/TLB_1/TLB_1.sv:65|I/1|Generated|io_csr_mbmc_BME|CSR|E-RTL-PORTS|
|IO-019|Context|mbmc|inputs/TLB_1/TLB_1.sv:66|I/1|Generated|io_csr_mbmc_CMODE|CSR|E-RTL-PORTS|
|IO-020|Context|特权|inputs/TLB_1/TLB_1.sv:67|I/1|Generated|io_csr_priv_mxr|CSR|E-RTL-PORTS|
|IO-021|Context|特权|inputs/TLB_1/TLB_1.sv:68|I/1|Generated|io_csr_priv_sum|CSR|E-RTL-PORTS|
|IO-022|Context|特权|inputs/TLB_1/TLB_1.sv:69|I/1|Generated|io_csr_priv_vmxr|CSR|E-RTL-PORTS|
|IO-023|Context|特权|inputs/TLB_1/TLB_1.sv:70|I/1|Generated|io_csr_priv_vsum|CSR|E-RTL-PORTS|
|IO-024|Context|特权|inputs/TLB_1/TLB_1.sv:71|I/1|Generated|io_csr_priv_virt|CSR|E-RTL-PORTS|
|IO-025|Context|特权|inputs/TLB_1/TLB_1.sv:72|I/1|Generated|io_csr_priv_virtChanged|CSR|E-RTL-PORTS|
|IO-026|Context|特权|inputs/TLB_1/TLB_1.sv:73|I/1|Generated|io_csr_priv_fenceVirt|CSR|E-RTL-PORTS|
|IO-027|Context|特权|inputs/TLB_1/TLB_1.sv:74|I/1|Generated|io_csr_priv_spvp|CSR|E-RTL-PORTS|
|IO-028|Context|特权|inputs/TLB_1/TLB_1.sv:75|I/2|Generated|io_csr_priv_imode|CSR|E-RTL-PORTS|
|IO-029|Context|特权|inputs/TLB_1/TLB_1.sv:76|I/2|Generated|io_csr_priv_dmode|CSR|E-RTL-PORTS|
|IO-030|Context|刷新|inputs/TLB_1/TLB_1.sv:77|I/1|Generated|io_csr_pfRefresh_enable|CSR|E-RTL-PORTS|
|IO-031|Context|PMM|inputs/TLB_1/TLB_1.sv:78|I/2|Generated|io_csr_pmm_mseccfg|CSR|E-RTL-PORTS|
|IO-032|Context|PMM|inputs/TLB_1/TLB_1.sv:79|I/2|Generated|io_csr_pmm_menvcfg|CSR|E-RTL-PORTS|
|IO-033|Context|PMM|inputs/TLB_1/TLB_1.sv:80|I/2|Generated|io_csr_pmm_henvcfg|CSR|E-RTL-PORTS|
|IO-034|Context|PMM|inputs/TLB_1/TLB_1.sv:81|I/2|Generated|io_csr_pmm_hstatus|CSR|E-RTL-PORTS|
|IO-035|Context|PMM|inputs/TLB_1/TLB_1.sv:82|I/2|Generated|io_csr_pmm_senvcfg|CSR|E-RTL-PORTS|
|IO-036|Query|路0|inputs/TLB_1/TLB_1.sv:83|I/1|Generated|io_requestor_0_req_valid|访存|E-RTL-PORTS|
|IO-037|Query|路0|inputs/TLB_1/TLB_1.sv:84|I/50|Generated|io_requestor_0_req_bits_vaddr|访存|E-RTL-PORTS|
|IO-038|Query|路0|inputs/TLB_1/TLB_1.sv:85|I/64|Generated|io_requestor_0_req_bits_fullva|访存|E-RTL-PORTS|
|IO-039|Query|路0|inputs/TLB_1/TLB_1.sv:86|I/1|Generated|io_requestor_0_req_bits_checkfullva|访存|E-RTL-PORTS|
|IO-040|Query|路0|inputs/TLB_1/TLB_1.sv:87|I/3|Generated|io_requestor_0_req_bits_cmd|访存|E-RTL-PORTS|
|IO-041|Query|路0|inputs/TLB_1/TLB_1.sv:88|I/1|Generated|io_requestor_0_req_bits_hyperinst|访存|E-RTL-PORTS|
|IO-042|Query|路0|inputs/TLB_1/TLB_1.sv:89|I/1|Generated|io_requestor_0_req_bits_hlvx|访存|E-RTL-PORTS|
|IO-043|Query|路0|inputs/TLB_1/TLB_1.sv:90|I/1|Generated|io_requestor_0_req_bits_kill|随包|E-RTL-PORTS|
|IO-044|Query|路0|inputs/TLB_1/TLB_1.sv:91|I/1|Generated|io_requestor_0_req_bits_fromHwPrefetch|访存|E-RTL-PORTS|
|IO-045|Query|路0|inputs/TLB_1/TLB_1.sv:92|I/1|Generated|io_requestor_0_req_bits_no_translate|逐拍|E-RTL-PORTS|
|IO-046|Query|路0|inputs/TLB_1/TLB_1.sv:93|I/48|Generated|io_requestor_0_req_bits_pmp_addr|实时|E-RTL-PORTS|
|IO-047|Query|路0|inputs/TLB_1/TLB_1.sv:94|I/1|Generated|io_requestor_0_req_bits_debug_robIdx_flag|访存|E-RTL-PORTS|
|IO-048|Query|路0|inputs/TLB_1/TLB_1.sv:95|I/8|Generated|io_requestor_0_req_bits_debug_robIdx_value|访存|E-RTL-PORTS|
|IO-049|Query|路0|inputs/TLB_1/TLB_1.sv:96|I/1|Generated|io_requestor_0_req_bits_debug_robIdx_isFormer|访存|E-RTL-PORTS|
|IO-050|Query|路0|inputs/TLB_1/TLB_1.sv:97|I/1|Generated|io_requestor_0_req_kill|晚取消|E-RTL-PORTS|
|IO-051|Result|路0|inputs/TLB_1/TLB_1.sv:98|O/1|Generated|io_requestor_0_resp_valid|访存|E-RTL-PORTS|
|IO-052|Result|路0|inputs/TLB_1/TLB_1.sv:99|O/48|Generated|io_requestor_0_resp_bits_paddr_0|访存|E-RTL-PORTS|
|IO-053|Result|路0|inputs/TLB_1/TLB_1.sv:100|O/48|Generated|io_requestor_0_resp_bits_paddr_1|访存|E-RTL-PORTS|
|IO-054|Result|路0|inputs/TLB_1/TLB_1.sv:101|O/64|Generated|io_requestor_0_resp_bits_gpaddr_0|访存|E-RTL-PORTS|
|IO-055|Result|路0|inputs/TLB_1/TLB_1.sv:102|O/64|Generated|io_requestor_0_resp_bits_fullva|访存|E-RTL-PORTS|
|IO-056|Result|路0|inputs/TLB_1/TLB_1.sv:103|O/2|Generated|io_requestor_0_resp_bits_pbmt_0|访存|E-RTL-PORTS|
|IO-057|Result|路0|inputs/TLB_1/TLB_1.sv:104|O/1|Generated|io_requestor_0_resp_bits_miss|访存|E-RTL-PORTS|
|IO-058|Result|路0|inputs/TLB_1/TLB_1.sv:105|O/1|Generated|io_requestor_0_resp_bits_fastMiss|访存|E-RTL-PORTS|
|IO-059|Result|路0|inputs/TLB_1/TLB_1.sv:106|O/1|Generated|io_requestor_0_resp_bits_isForVSnonLeafPTE|访存|E-RTL-PORTS|
|IO-060|Result|路0|inputs/TLB_1/TLB_1.sv:107|O/1|Generated|io_requestor_0_resp_bits_excp_0_vaNeedExt|访存|E-RTL-PORTS|
|IO-061|Result|路0|inputs/TLB_1/TLB_1.sv:108|O/1|Generated|io_requestor_0_resp_bits_excp_0_isHyper|访存|E-RTL-PORTS|
|IO-062|Result|路0|inputs/TLB_1/TLB_1.sv:109|O/1|Generated|io_requestor_0_resp_bits_excp_0_gpf_ld|访存|E-RTL-PORTS|
|IO-063|Result|路0|inputs/TLB_1/TLB_1.sv:110|O/1|Generated|io_requestor_0_resp_bits_excp_0_gpf_st|访存|E-RTL-PORTS|
|IO-064|Result|路0|inputs/TLB_1/TLB_1.sv:111|O/1|Generated|io_requestor_0_resp_bits_excp_0_pf_ld|访存|E-RTL-PORTS|
|IO-065|Result|路0|inputs/TLB_1/TLB_1.sv:112|O/1|Generated|io_requestor_0_resp_bits_excp_0_pf_st|访存|E-RTL-PORTS|
|IO-066|Result|路0|inputs/TLB_1/TLB_1.sv:113|O/1|Generated|io_requestor_0_resp_bits_excp_0_af_ld|访存|E-RTL-PORTS|
|IO-067|Result|路0|inputs/TLB_1/TLB_1.sv:114|O/1|Generated|io_requestor_0_resp_bits_excp_0_af_st|访存|E-RTL-PORTS|
|IO-068|Query|路1|inputs/TLB_1/TLB_1.sv:115|I/1|Generated|io_requestor_1_req_valid|访存|E-RTL-PORTS|
|IO-069|Query|路1|inputs/TLB_1/TLB_1.sv:116|I/50|Generated|io_requestor_1_req_bits_vaddr|访存|E-RTL-PORTS|
|IO-070|Query|路1|inputs/TLB_1/TLB_1.sv:117|I/64|Generated|io_requestor_1_req_bits_fullva|访存|E-RTL-PORTS|
|IO-071|Query|路1|inputs/TLB_1/TLB_1.sv:118|I/1|Generated|io_requestor_1_req_bits_checkfullva|访存|E-RTL-PORTS|
|IO-072|Query|路1|inputs/TLB_1/TLB_1.sv:119|I/3|Generated|io_requestor_1_req_bits_cmd|访存|E-RTL-PORTS|
|IO-073|Query|路1|inputs/TLB_1/TLB_1.sv:120|I/1|Generated|io_requestor_1_req_bits_hyperinst|访存|E-RTL-PORTS|
|IO-074|Query|路1|inputs/TLB_1/TLB_1.sv:121|I/1|Generated|io_requestor_1_req_bits_hlvx|访存|E-RTL-PORTS|
|IO-075|Query|路1|inputs/TLB_1/TLB_1.sv:122|I/1|Generated|io_requestor_1_req_bits_kill|随包|E-RTL-PORTS|
|IO-076|Query|路1|inputs/TLB_1/TLB_1.sv:123|I/1|Generated|io_requestor_1_req_bits_fromHwPrefetch|访存|E-RTL-PORTS|
|IO-077|Query|路1|inputs/TLB_1/TLB_1.sv:124|I/1|Generated|io_requestor_1_req_bits_no_translate|逐拍|E-RTL-PORTS|
|IO-078|Query|路1|inputs/TLB_1/TLB_1.sv:125|I/48|Generated|io_requestor_1_req_bits_pmp_addr|实时|E-RTL-PORTS|
|IO-079|Query|路1|inputs/TLB_1/TLB_1.sv:126|I/1|Generated|io_requestor_1_req_bits_debug_robIdx_flag|访存|E-RTL-PORTS|
|IO-080|Query|路1|inputs/TLB_1/TLB_1.sv:127|I/8|Generated|io_requestor_1_req_bits_debug_robIdx_value|访存|E-RTL-PORTS|
|IO-081|Query|路1|inputs/TLB_1/TLB_1.sv:128|I/1|Generated|io_requestor_1_req_bits_debug_robIdx_isFormer|访存|E-RTL-PORTS|
|IO-082|Query|路1|inputs/TLB_1/TLB_1.sv:129|I/1|Generated|io_requestor_1_req_kill|晚取消|E-RTL-PORTS|
|IO-083|Result|路1|inputs/TLB_1/TLB_1.sv:130|O/1|Generated|io_requestor_1_resp_valid|访存|E-RTL-PORTS|
|IO-084|Result|路1|inputs/TLB_1/TLB_1.sv:131|O/48|Generated|io_requestor_1_resp_bits_paddr_0|访存|E-RTL-PORTS|
|IO-085|Result|路1|inputs/TLB_1/TLB_1.sv:132|O/48|Generated|io_requestor_1_resp_bits_paddr_1|访存|E-RTL-PORTS|
|IO-086|Result|路1|inputs/TLB_1/TLB_1.sv:133|O/64|Generated|io_requestor_1_resp_bits_gpaddr_0|访存|E-RTL-PORTS|
|IO-087|Result|路1|inputs/TLB_1/TLB_1.sv:134|O/64|Generated|io_requestor_1_resp_bits_fullva|访存|E-RTL-PORTS|
|IO-088|Result|路1|inputs/TLB_1/TLB_1.sv:135|O/2|Generated|io_requestor_1_resp_bits_pbmt_0|访存|E-RTL-PORTS|
|IO-089|Result|路1|inputs/TLB_1/TLB_1.sv:136|O/1|Generated|io_requestor_1_resp_bits_miss|访存|E-RTL-PORTS|
|IO-090|Result|路1|inputs/TLB_1/TLB_1.sv:137|O/1|Generated|io_requestor_1_resp_bits_fastMiss|访存|E-RTL-PORTS|
|IO-091|Result|路1|inputs/TLB_1/TLB_1.sv:138|O/1|Generated|io_requestor_1_resp_bits_isForVSnonLeafPTE|访存|E-RTL-PORTS|
|IO-092|Result|路1|inputs/TLB_1/TLB_1.sv:139|O/1|Generated|io_requestor_1_resp_bits_excp_0_vaNeedExt|访存|E-RTL-PORTS|
|IO-093|Result|路1|inputs/TLB_1/TLB_1.sv:140|O/1|Generated|io_requestor_1_resp_bits_excp_0_isHyper|访存|E-RTL-PORTS|
|IO-094|Result|路1|inputs/TLB_1/TLB_1.sv:141|O/1|Generated|io_requestor_1_resp_bits_excp_0_gpf_ld|访存|E-RTL-PORTS|
|IO-095|Result|路1|inputs/TLB_1/TLB_1.sv:142|O/1|Generated|io_requestor_1_resp_bits_excp_0_pf_ld|访存|E-RTL-PORTS|
|IO-096|Result|路1|inputs/TLB_1/TLB_1.sv:143|O/1|Generated|io_requestor_1_resp_bits_excp_0_af_ld|访存|E-RTL-PORTS|
|IO-097|Query|路2|inputs/TLB_1/TLB_1.sv:144|I/1|Generated|io_requestor_2_req_valid|访存|E-RTL-PORTS|
|IO-098|Query|路2|inputs/TLB_1/TLB_1.sv:145|I/50|Generated|io_requestor_2_req_bits_vaddr|访存|E-RTL-PORTS|
|IO-099|Query|路2|inputs/TLB_1/TLB_1.sv:146|I/64|Generated|io_requestor_2_req_bits_fullva|访存|E-RTL-PORTS|
|IO-100|Query|路2|inputs/TLB_1/TLB_1.sv:147|I/1|Generated|io_requestor_2_req_bits_checkfullva|访存|E-RTL-PORTS|
|IO-101|Query|路2|inputs/TLB_1/TLB_1.sv:148|I/3|Generated|io_requestor_2_req_bits_cmd|访存|E-RTL-PORTS|
|IO-102|Query|路2|inputs/TLB_1/TLB_1.sv:149|I/1|Generated|io_requestor_2_req_bits_hyperinst|访存|E-RTL-PORTS|
|IO-103|Query|路2|inputs/TLB_1/TLB_1.sv:150|I/1|Generated|io_requestor_2_req_bits_hlvx|访存|E-RTL-PORTS|
|IO-104|Query|路2|inputs/TLB_1/TLB_1.sv:151|I/1|Generated|io_requestor_2_req_bits_kill|随包|E-RTL-PORTS|
|IO-105|Query|路2|inputs/TLB_1/TLB_1.sv:152|I/1|Generated|io_requestor_2_req_bits_fromHwPrefetch|访存|E-RTL-PORTS|
|IO-106|Query|路2|inputs/TLB_1/TLB_1.sv:153|I/1|Generated|io_requestor_2_req_bits_no_translate|逐拍|E-RTL-PORTS|
|IO-107|Query|路2|inputs/TLB_1/TLB_1.sv:154|I/48|Generated|io_requestor_2_req_bits_pmp_addr|实时|E-RTL-PORTS|
|IO-108|Query|路2|inputs/TLB_1/TLB_1.sv:155|I/1|Generated|io_requestor_2_req_bits_debug_robIdx_flag|访存|E-RTL-PORTS|
|IO-109|Query|路2|inputs/TLB_1/TLB_1.sv:156|I/8|Generated|io_requestor_2_req_bits_debug_robIdx_value|访存|E-RTL-PORTS|
|IO-110|Query|路2|inputs/TLB_1/TLB_1.sv:157|I/1|Generated|io_requestor_2_req_bits_debug_robIdx_isFormer|访存|E-RTL-PORTS|
|IO-111|Query|路2|inputs/TLB_1/TLB_1.sv:158|I/1|Generated|io_requestor_2_req_kill|晚取消|E-RTL-PORTS|
|IO-112|Result|路2|inputs/TLB_1/TLB_1.sv:159|O/1|Generated|io_requestor_2_resp_valid|访存|E-RTL-PORTS|
|IO-113|Result|路2|inputs/TLB_1/TLB_1.sv:160|O/48|Generated|io_requestor_2_resp_bits_paddr_0|访存|E-RTL-PORTS|
|IO-114|Result|路2|inputs/TLB_1/TLB_1.sv:161|O/48|Generated|io_requestor_2_resp_bits_paddr_1|访存|E-RTL-PORTS|
|IO-115|Result|路2|inputs/TLB_1/TLB_1.sv:162|O/64|Generated|io_requestor_2_resp_bits_gpaddr_0|访存|E-RTL-PORTS|
|IO-116|Result|路2|inputs/TLB_1/TLB_1.sv:163|O/64|Generated|io_requestor_2_resp_bits_fullva|访存|E-RTL-PORTS|
|IO-117|Result|路2|inputs/TLB_1/TLB_1.sv:164|O/2|Generated|io_requestor_2_resp_bits_pbmt_0|访存|E-RTL-PORTS|
|IO-118|Result|路2|inputs/TLB_1/TLB_1.sv:165|O/1|Generated|io_requestor_2_resp_bits_miss|访存|E-RTL-PORTS|
|IO-119|Result|路2|inputs/TLB_1/TLB_1.sv:166|O/1|Generated|io_requestor_2_resp_bits_fastMiss|访存|E-RTL-PORTS|
|IO-120|Result|路2|inputs/TLB_1/TLB_1.sv:167|O/1|Generated|io_requestor_2_resp_bits_isForVSnonLeafPTE|访存|E-RTL-PORTS|
|IO-121|Result|路2|inputs/TLB_1/TLB_1.sv:168|O/1|Generated|io_requestor_2_resp_bits_excp_0_vaNeedExt|访存|E-RTL-PORTS|
|IO-122|Result|路2|inputs/TLB_1/TLB_1.sv:169|O/1|Generated|io_requestor_2_resp_bits_excp_0_isHyper|访存|E-RTL-PORTS|
|IO-123|Result|路2|inputs/TLB_1/TLB_1.sv:170|O/1|Generated|io_requestor_2_resp_bits_excp_0_gpf_ld|访存|E-RTL-PORTS|
|IO-124|Result|路2|inputs/TLB_1/TLB_1.sv:171|O/1|Generated|io_requestor_2_resp_bits_excp_0_pf_ld|访存|E-RTL-PORTS|
|IO-125|Result|路2|inputs/TLB_1/TLB_1.sv:172|O/1|Generated|io_requestor_2_resp_bits_excp_0_af_ld|访存|E-RTL-PORTS|
|IO-126|Query|路3|inputs/TLB_1/TLB_1.sv:173|I/1|Generated|io_requestor_3_req_valid|访存|E-RTL-PORTS|
|IO-127|Query|路3|inputs/TLB_1/TLB_1.sv:174|I/50|Generated|io_requestor_3_req_bits_vaddr|访存|E-RTL-PORTS|
|IO-128|Query|路3|inputs/TLB_1/TLB_1.sv:175|I/64|Generated|io_requestor_3_req_bits_fullva|访存|E-RTL-PORTS|
|IO-129|Query|路3|inputs/TLB_1/TLB_1.sv:176|I/1|Generated|io_requestor_3_req_bits_checkfullva|访存|E-RTL-PORTS|
|IO-130|Query|路3|inputs/TLB_1/TLB_1.sv:177|I/3|Generated|io_requestor_3_req_bits_cmd|访存|E-RTL-PORTS|
|IO-131|Query|路3|inputs/TLB_1/TLB_1.sv:178|I/1|Generated|io_requestor_3_req_bits_hyperinst|访存|E-RTL-PORTS|
|IO-132|Query|路3|inputs/TLB_1/TLB_1.sv:179|I/1|Generated|io_requestor_3_req_bits_hlvx|访存|E-RTL-PORTS|
|IO-133|Query|路3|inputs/TLB_1/TLB_1.sv:180|I/1|Generated|io_requestor_3_req_bits_kill|随包|E-RTL-PORTS|
|IO-134|Query|路3|inputs/TLB_1/TLB_1.sv:181|I/1|Generated|io_requestor_3_req_bits_fromHwPrefetch|访存|E-RTL-PORTS|
|IO-135|Query|路3|inputs/TLB_1/TLB_1.sv:182|I/1|Generated|io_requestor_3_req_bits_no_translate|逐拍|E-RTL-PORTS|
|IO-136|Query|路3|inputs/TLB_1/TLB_1.sv:183|I/48|Generated|io_requestor_3_req_bits_pmp_addr|实时|E-RTL-PORTS|
|IO-137|Query|路3|inputs/TLB_1/TLB_1.sv:184|I/1|Generated|io_requestor_3_req_bits_frm_mabuf|访存|E-RTL-PORTS|
|IO-138|Query|路3|inputs/TLB_1/TLB_1.sv:185|I/1|Generated|io_requestor_3_req_bits_debug_robIdx_flag|访存|E-RTL-PORTS|
|IO-139|Query|路3|inputs/TLB_1/TLB_1.sv:186|I/8|Generated|io_requestor_3_req_bits_debug_robIdx_value|访存|E-RTL-PORTS|
|IO-140|Query|路3|inputs/TLB_1/TLB_1.sv:187|I/1|Generated|io_requestor_3_req_bits_debug_robIdx_isFormer|访存|E-RTL-PORTS|
|IO-141|Result|路3|inputs/TLB_1/TLB_1.sv:188|O/1|Generated|io_requestor_3_resp_valid|访存|E-RTL-PORTS|
|IO-142|Result|路3|inputs/TLB_1/TLB_1.sv:189|O/48|Generated|io_requestor_3_resp_bits_paddr_0|访存|E-RTL-PORTS|
|IO-143|Result|路3|inputs/TLB_1/TLB_1.sv:190|O/2|Generated|io_requestor_3_resp_bits_pbmt_0|访存|E-RTL-PORTS|
|IO-144|Result|路3|inputs/TLB_1/TLB_1.sv:191|O/1|Generated|io_requestor_3_resp_bits_miss|访存|E-RTL-PORTS|
|IO-145|Result|路3|inputs/TLB_1/TLB_1.sv:192|O/1|Generated|io_requestor_3_resp_bits_excp_0_gpf_ld|访存|E-RTL-PORTS|
|IO-146|Result|路3|inputs/TLB_1/TLB_1.sv:193|O/1|Generated|io_requestor_3_resp_bits_excp_0_pf_ld|访存|E-RTL-PORTS|
|IO-147|Result|路3|inputs/TLB_1/TLB_1.sv:194|O/1|Generated|io_requestor_3_resp_bits_excp_0_af_ld|访存|E-RTL-PORTS|
|IO-148|Recover|重定向|inputs/TLB_1/TLB_1.sv:195|I/1|Generated|io_redirect_valid|ROB|E-RTL-PORTS|
|IO-149|Recover|重定向|inputs/TLB_1/TLB_1.sv:196|I/1|Generated|io_redirect_bits_level|ROB|E-RTL-PORTS|
|IO-150|Recover|重定向|inputs/TLB_1/TLB_1.sv:197|I/1|Generated|io_redirect_bits_robIdx_flag|ROB|E-RTL-PORTS|
|IO-151|Recover|重定向|inputs/TLB_1/TLB_1.sv:198|I/8|Generated|io_redirect_bits_robIdx_value|ROB|E-RTL-PORTS|
|IO-152|Recover|重定向|inputs/TLB_1/TLB_1.sv:199|I/1|Generated|io_redirect_bits_robIdx_isFormer|ROB|E-RTL-PORTS|
|IO-153|Walk|路0|inputs/TLB_1/TLB_1.sv:200|O/1|Generated|io_ptw_req_0_valid|PTW|E-RTL-PORTS|
|IO-154|Walk|路0|inputs/TLB_1/TLB_1.sv:201|O/38|Generated|io_ptw_req_0_bits_vpn|PTW|E-RTL-PORTS|
|IO-155|Walk|路0|inputs/TLB_1/TLB_1.sv:202|O/2|Generated|io_ptw_req_0_bits_s2xlate|PTW|E-RTL-PORTS|
|IO-156|Walk|路0|inputs/TLB_1/TLB_1.sv:203|O/1|Generated|io_ptw_req_0_bits_getGpa|PTW|E-RTL-PORTS|
|IO-157|Walk|路0|inputs/TLB_1/TLB_1.sv:204|O/1|Generated|io_ptw_req_0_bits_fromHwPrefetch|PTW|E-RTL-PORTS|
|IO-158|Walk|路1|inputs/TLB_1/TLB_1.sv:205|O/1|Generated|io_ptw_req_1_valid|PTW|E-RTL-PORTS|
|IO-159|Walk|路1|inputs/TLB_1/TLB_1.sv:206|O/38|Generated|io_ptw_req_1_bits_vpn|PTW|E-RTL-PORTS|
|IO-160|Walk|路1|inputs/TLB_1/TLB_1.sv:207|O/2|Generated|io_ptw_req_1_bits_s2xlate|PTW|E-RTL-PORTS|
|IO-161|Walk|路1|inputs/TLB_1/TLB_1.sv:208|O/1|Generated|io_ptw_req_1_bits_getGpa|PTW|E-RTL-PORTS|
|IO-162|Walk|路1|inputs/TLB_1/TLB_1.sv:209|O/1|Generated|io_ptw_req_1_bits_fromHwPrefetch|PTW|E-RTL-PORTS|
|IO-163|Walk|路2|inputs/TLB_1/TLB_1.sv:210|O/1|Generated|io_ptw_req_2_valid|PTW|E-RTL-PORTS|
|IO-164|Walk|路2|inputs/TLB_1/TLB_1.sv:211|O/38|Generated|io_ptw_req_2_bits_vpn|PTW|E-RTL-PORTS|
|IO-165|Walk|路2|inputs/TLB_1/TLB_1.sv:212|O/2|Generated|io_ptw_req_2_bits_s2xlate|PTW|E-RTL-PORTS|
|IO-166|Walk|路2|inputs/TLB_1/TLB_1.sv:213|O/1|Generated|io_ptw_req_2_bits_getGpa|PTW|E-RTL-PORTS|
|IO-167|Walk|路2|inputs/TLB_1/TLB_1.sv:214|O/1|Generated|io_ptw_req_2_bits_fromHwPrefetch|PTW|E-RTL-PORTS|
|IO-168|Walk|路3|inputs/TLB_1/TLB_1.sv:215|O/1|Generated|io_ptw_req_3_valid|PTW|E-RTL-PORTS|
|IO-169|Walk|路3|inputs/TLB_1/TLB_1.sv:216|O/38|Generated|io_ptw_req_3_bits_vpn|PTW|E-RTL-PORTS|
|IO-170|Walk|路3|inputs/TLB_1/TLB_1.sv:217|O/2|Generated|io_ptw_req_3_bits_s2xlate|PTW|E-RTL-PORTS|
|IO-171|Walk|路3|inputs/TLB_1/TLB_1.sv:218|O/1|Generated|io_ptw_req_3_bits_getGpa|PTW|E-RTL-PORTS|
|IO-172|Walk|路3|inputs/TLB_1/TLB_1.sv:219|O/1|Generated|io_ptw_req_3_bits_fromHwPrefetch|PTW|E-RTL-PORTS|
|IO-173|Return|公共|inputs/TLB_1/TLB_1.sv:220|I/1|Generated|io_ptw_resp_valid|PTW|E-RTL-PORTS|
|IO-174|Return|公共|inputs/TLB_1/TLB_1.sv:221|I/2|Generated|io_ptw_resp_bits_s2xlate|PTW|E-RTL-PORTS|
|IO-175|Return|S1|inputs/TLB_1/TLB_1.sv:222|I/35|Generated|io_ptw_resp_bits_s1_entry_tag|PTW|E-RTL-PORTS|
|IO-176|Return|S1|inputs/TLB_1/TLB_1.sv:223|I/16|Generated|io_ptw_resp_bits_s1_entry_asid|PTW|E-RTL-PORTS|
|IO-177|Return|S1|inputs/TLB_1/TLB_1.sv:224|I/14|Generated|io_ptw_resp_bits_s1_entry_vmid|PTW|E-RTL-PORTS|
|IO-178|Return|S1|inputs/TLB_1/TLB_1.sv:225|I/1|Generated|io_ptw_resp_bits_s1_entry_n|PTW|E-RTL-PORTS|
|IO-179|Return|S1|inputs/TLB_1/TLB_1.sv:226|I/2|Generated|io_ptw_resp_bits_s1_entry_pbmt|PTW|E-RTL-PORTS|
|IO-180|Return|S1|inputs/TLB_1/TLB_1.sv:227|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_d|PTW|E-RTL-PORTS|
|IO-181|Return|S1|inputs/TLB_1/TLB_1.sv:228|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_a|PTW|E-RTL-PORTS|
|IO-182|Return|S1|inputs/TLB_1/TLB_1.sv:229|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_g|PTW|E-RTL-PORTS|
|IO-183|Return|S1|inputs/TLB_1/TLB_1.sv:230|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_u|PTW|E-RTL-PORTS|
|IO-184|Return|S1|inputs/TLB_1/TLB_1.sv:231|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_x|PTW|E-RTL-PORTS|
|IO-185|Return|S1|inputs/TLB_1/TLB_1.sv:232|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_w|PTW|E-RTL-PORTS|
|IO-186|Return|S1|inputs/TLB_1/TLB_1.sv:233|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_r|PTW|E-RTL-PORTS|
|IO-187|Return|S1|inputs/TLB_1/TLB_1.sv:234|I/2|Generated|io_ptw_resp_bits_s1_entry_level|PTW|E-RTL-PORTS|
|IO-188|Return|S1|inputs/TLB_1/TLB_1.sv:235|I/1|Generated|io_ptw_resp_bits_s1_entry_v|PTW|E-RTL-PORTS|
|IO-189|Return|S1|inputs/TLB_1/TLB_1.sv:236|I/41|Generated|io_ptw_resp_bits_s1_entry_ppn|PTW|E-RTL-PORTS|
|IO-190|Return|S1|inputs/TLB_1/TLB_1.sv:237|I/3|Generated|io_ptw_resp_bits_s1_addr_low|PTW|E-RTL-PORTS|
|IO-191|Return|S1|inputs/TLB_1/TLB_1.sv:238|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_0|PTW|E-RTL-PORTS|
|IO-192|Return|S1|inputs/TLB_1/TLB_1.sv:239|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_1|PTW|E-RTL-PORTS|
|IO-193|Return|S1|inputs/TLB_1/TLB_1.sv:240|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_2|PTW|E-RTL-PORTS|
|IO-194|Return|S1|inputs/TLB_1/TLB_1.sv:241|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_3|PTW|E-RTL-PORTS|
|IO-195|Return|S1|inputs/TLB_1/TLB_1.sv:242|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_4|PTW|E-RTL-PORTS|
|IO-196|Return|S1|inputs/TLB_1/TLB_1.sv:243|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_5|PTW|E-RTL-PORTS|
|IO-197|Return|S1|inputs/TLB_1/TLB_1.sv:244|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_6|PTW|E-RTL-PORTS|
|IO-198|Return|S1|inputs/TLB_1/TLB_1.sv:245|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_7|PTW|E-RTL-PORTS|
|IO-199|Return|S1|inputs/TLB_1/TLB_1.sv:246|I/1|Generated|io_ptw_resp_bits_s1_valididx_0|PTW|E-RTL-PORTS|
|IO-200|Return|S1|inputs/TLB_1/TLB_1.sv:247|I/1|Generated|io_ptw_resp_bits_s1_valididx_1|PTW|E-RTL-PORTS|
|IO-201|Return|S1|inputs/TLB_1/TLB_1.sv:248|I/1|Generated|io_ptw_resp_bits_s1_valididx_2|PTW|E-RTL-PORTS|
|IO-202|Return|S1|inputs/TLB_1/TLB_1.sv:249|I/1|Generated|io_ptw_resp_bits_s1_valididx_3|PTW|E-RTL-PORTS|
|IO-203|Return|S1|inputs/TLB_1/TLB_1.sv:250|I/1|Generated|io_ptw_resp_bits_s1_valididx_4|PTW|E-RTL-PORTS|
|IO-204|Return|S1|inputs/TLB_1/TLB_1.sv:251|I/1|Generated|io_ptw_resp_bits_s1_valididx_5|PTW|E-RTL-PORTS|
|IO-205|Return|S1|inputs/TLB_1/TLB_1.sv:252|I/1|Generated|io_ptw_resp_bits_s1_valididx_6|PTW|E-RTL-PORTS|
|IO-206|Return|S1|inputs/TLB_1/TLB_1.sv:253|I/1|Generated|io_ptw_resp_bits_s1_valididx_7|PTW|E-RTL-PORTS|
|IO-207|Return|S1|inputs/TLB_1/TLB_1.sv:254|I/1|Generated|io_ptw_resp_bits_s1_pteidx_0|PTW|E-RTL-PORTS|
|IO-208|Return|S1|inputs/TLB_1/TLB_1.sv:255|I/1|Generated|io_ptw_resp_bits_s1_pteidx_1|PTW|E-RTL-PORTS|
|IO-209|Return|S1|inputs/TLB_1/TLB_1.sv:256|I/1|Generated|io_ptw_resp_bits_s1_pteidx_2|PTW|E-RTL-PORTS|
|IO-210|Return|S1|inputs/TLB_1/TLB_1.sv:257|I/1|Generated|io_ptw_resp_bits_s1_pteidx_3|PTW|E-RTL-PORTS|
|IO-211|Return|S1|inputs/TLB_1/TLB_1.sv:258|I/1|Generated|io_ptw_resp_bits_s1_pteidx_4|PTW|E-RTL-PORTS|
|IO-212|Return|S1|inputs/TLB_1/TLB_1.sv:259|I/1|Generated|io_ptw_resp_bits_s1_pteidx_5|PTW|E-RTL-PORTS|
|IO-213|Return|S1|inputs/TLB_1/TLB_1.sv:260|I/1|Generated|io_ptw_resp_bits_s1_pteidx_6|PTW|E-RTL-PORTS|
|IO-214|Return|S1|inputs/TLB_1/TLB_1.sv:261|I/1|Generated|io_ptw_resp_bits_s1_pteidx_7|PTW|E-RTL-PORTS|
|IO-215|Return|S1|inputs/TLB_1/TLB_1.sv:262|I/1|Generated|io_ptw_resp_bits_s1_pf|PTW|E-RTL-PORTS|
|IO-216|Return|S1|inputs/TLB_1/TLB_1.sv:263|I/1|Generated|io_ptw_resp_bits_s1_af|PTW|E-RTL-PORTS|
|IO-217|Return|S2|inputs/TLB_1/TLB_1.sv:264|I/38|Generated|io_ptw_resp_bits_s2_entry_tag|PTW|E-RTL-PORTS|
|IO-218|Return|S2|inputs/TLB_1/TLB_1.sv:265|I/14|Generated|io_ptw_resp_bits_s2_entry_vmid|PTW|E-RTL-PORTS|
|IO-219|Return|S2|inputs/TLB_1/TLB_1.sv:266|I/1|Generated|io_ptw_resp_bits_s2_entry_n|PTW|E-RTL-PORTS|
|IO-220|Return|S2|inputs/TLB_1/TLB_1.sv:267|I/2|Generated|io_ptw_resp_bits_s2_entry_pbmt|PTW|E-RTL-PORTS|
|IO-221|Return|S2|inputs/TLB_1/TLB_1.sv:268|I/38|Generated|io_ptw_resp_bits_s2_entry_ppn|PTW|E-RTL-PORTS|
|IO-222|Return|S2|inputs/TLB_1/TLB_1.sv:269|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_d|PTW|E-RTL-PORTS|
|IO-223|Return|S2|inputs/TLB_1/TLB_1.sv:270|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_a|PTW|E-RTL-PORTS|
|IO-224|Return|S2|inputs/TLB_1/TLB_1.sv:271|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_x|PTW|E-RTL-PORTS|
|IO-225|Return|S2|inputs/TLB_1/TLB_1.sv:272|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_w|PTW|E-RTL-PORTS|
|IO-226|Return|S2|inputs/TLB_1/TLB_1.sv:273|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_r|PTW|E-RTL-PORTS|
|IO-227|Return|S2|inputs/TLB_1/TLB_1.sv:274|I/2|Generated|io_ptw_resp_bits_s2_entry_level|PTW|E-RTL-PORTS|
|IO-228|Return|S2|inputs/TLB_1/TLB_1.sv:275|I/1|Generated|io_ptw_resp_bits_s2_gpf|PTW|E-RTL-PORTS|
|IO-229|Return|S2|inputs/TLB_1/TLB_1.sv:276|I/1|Generated|io_ptw_resp_bits_s2_gaf|PTW|E-RTL-PORTS|
|IO-230|Return|公共|inputs/TLB_1/TLB_1.sv:277|I/1|Generated|io_ptw_resp_bits_getGpa|PTW|E-RTL-PORTS|
|IO-231|Return|公共|inputs/TLB_1/TLB_1.sv:278|I/1|Generated|io_ptw_resp_bits_fromHwPrefetch|PTW|E-RTL-PORTS|
|IO-232|Protect|路0|inputs/TLB_1/TLB_1.sv:279|O/1|Generated|io_pmp_0_valid|PMP|E-RTL-PORTS|
|IO-233|Protect|路0|inputs/TLB_1/TLB_1.sv:280|O/48|Generated|io_pmp_0_bits_addr|PMP|E-RTL-PORTS|
|IO-234|Protect|路0|inputs/TLB_1/TLB_1.sv:281|O/3|Generated|io_pmp_0_bits_cmd|PMP|E-RTL-PORTS|
|IO-235|Protect|路1|inputs/TLB_1/TLB_1.sv:282|O/1|Generated|io_pmp_1_valid|PMP|E-RTL-PORTS|
|IO-236|Protect|路1|inputs/TLB_1/TLB_1.sv:283|O/48|Generated|io_pmp_1_bits_addr|PMP|E-RTL-PORTS|
|IO-237|Protect|路1|inputs/TLB_1/TLB_1.sv:284|O/3|Generated|io_pmp_1_bits_cmd|PMP|E-RTL-PORTS|
|IO-238|Protect|路2|inputs/TLB_1/TLB_1.sv:285|O/1|Generated|io_pmp_2_valid|PMP|E-RTL-PORTS|
|IO-239|Protect|路2|inputs/TLB_1/TLB_1.sv:286|O/48|Generated|io_pmp_2_bits_addr|PMP|E-RTL-PORTS|
|IO-240|Protect|路2|inputs/TLB_1/TLB_1.sv:287|O/3|Generated|io_pmp_2_bits_cmd|PMP|E-RTL-PORTS|
|IO-241|Protect|路3|inputs/TLB_1/TLB_1.sv:288|O/1|Generated|io_pmp_3_valid|PMP|E-RTL-PORTS|
|IO-242|Protect|路3|inputs/TLB_1/TLB_1.sv:289|O/48|Generated|io_pmp_3_bits_addr|PMP|E-RTL-PORTS|
|IO-243|Protect|路3|inputs/TLB_1/TLB_1.sv:290|O/3|Generated|io_pmp_3_bits_cmd|PMP|E-RTL-PORTS|
|IO-244|Protect|路0|inputs/TLB_1/TLB_1.sv:291|O/2|Generated|io_pmpMode_0|PMP|E-RTL-PORTS|
|IO-245|Protect|路1|inputs/TLB_1/TLB_1.sv:292|O/2|Generated|io_pmpMode_1|PMP|E-RTL-PORTS|
|IO-246|Protect|路2|inputs/TLB_1/TLB_1.sv:293|O/2|Generated|io_pmpMode_2|PMP|E-RTL-PORTS|
|IO-247|Protect|路3|inputs/TLB_1/TLB_1.sv:294|O/2|Generated|io_pmpMode_3|PMP|E-RTL-PORTS|
|IO-248|Retry|路0|inputs/TLB_1/TLB_1.sv:295|O/1|Generated|io_tlbreplay_0|调度|E-RTL-PORTS|
|IO-249|Retry|路1|inputs/TLB_1/TLB_1.sv:296|O/1|Generated|io_tlbreplay_1|调度|E-RTL-PORTS|
|IO-250|Retry|路2|inputs/TLB_1/TLB_1.sv:297|O/1|Generated|io_tlbreplay_2|调度|E-RTL-PORTS|
|IO-251|Retry|路3|inputs/TLB_1/TLB_1.sv:298|O/1|Generated|io_tlbreplay_3|调度|E-RTL-PORTS|
|IO-252|Recover|指针|inputs/TLB_1/TLB_1.sv:299|I/1|Generated|io_robPendingPtr_flag|ROB|E-RTL-PORTS|
|IO-253|Recover|指针|inputs/TLB_1/TLB_1.sv:300|I/8|Generated|io_robPendingPtr_value|ROB|E-RTL-PORTS|
|IO-254|Recover|指针|inputs/TLB_1/TLB_1.sv:301|I/1|Generated|io_robPendingPtr_isFormer|ROB|E-RTL-PORTS|
|IO-255|Count|翻译|inputs/TLB_1/TLB_1.sv:302|O/6|Generated|io_perf_0_value|性能|E-RTL-PORTS|
|IO-256|Count|发出|inputs/TLB_1/TLB_1.sv:303|O/6|Generated|io_perf_1_value|性能|E-RTL-PORTS|

## 附录 B：参数、编码、状态与复位

### 参数与配置

| 参数 ID | 参数 / 派生常量 | 配置值 | 约束或裁剪 | 证据 |
| --- | --- | --- | --- | --- |
| PARAM-LANES | 查询数 | 4 | 路3精简 | E-RTL-PORTS |
| PARAM-DEPTH | 表项数 | 48 | 固定展开 | E-REL-2FB74F83778C |
| PARAM-PAGE | 基页偏移 | 12位 | 地址拼接保留 | E-READ |

### 编码、状态与复位

| 状态/编码 ID | 名称或编码 | 进入条件 | 退出条件 | reset 值 / 复位行为 | 证据 |
| --- | --- | --- | --- | --- | --- |
| STATE-VALID | Result 有效 | 前拍有效且未随包取消 | 下一个空拍或取消的结果拍 | 异步清零 | E-REG、E-OUT |
| STATE-XLATE | Walk 类型0普通、1仅虚拟一级、2仅二级、3双级 | 有效遍历携带 | 遍历无效时不解释 | 复位无有效遍历，载荷不指定 | E-DECIDE、E-OUT、E-REL-C4946BB640FD |

## 附录 C：范围、文档控制、证据与版本变更

### 范围与文档控制

| 项目 | 内容 |
| --- | --- |
| 使用模板版本 | v6.0.0 |
| DUT / 顶层模块 | TLB_1 |
| Elaborated RTL 顶层 | TLB_1 |
| 文档状态 | Review |
| RTL/source 基线 | 888ded5a31a62f15d1a6d1ba4f7c0f5507bf0fd7073bfd9affdaad80b6dcb0a7 |
| 适用配置 | Generic |
| RTL 生成状态 | provided |
| RTL 证据 | outputs/evidence/manifest.json，95db6d89f437e015a7e81747bcd5219a82c1f9b6fed0d39628552f422bcc69ca，257 ports |
| Mermaid 图形源码 | 1 |
| 生成日期 | 2026-12-23 |

| 范围或条件 | 裁定 | 理由 / 证据 |
| --- | --- | --- |
| DUT 边界 | included | E-RTL-PORTS |
| 相关模块源码（支撑正文的） | DelayN_3、DelayN_5、TlbRequestPrepare_1、TlbAccessCheck、TlbStorageWrapper_1、TLBFA_1 | 下表六项相关源码 |
| 未覆盖验证 | 外部集成、执行签核 | OPEN-ENV、OPEN-RUN |
| 特性门控 | applied | E-READ、E-LINK |

### 证据与版本变更

| Evidence ID | 类型 | 来源位置 | Commit / 配置 | 支持内容 |
| --- | --- | --- | --- | --- |
| E-RTL-PORTS | RTL/ports | inputs/TLB_1/TLB_1.sv:47-303 | Generic | 端口声明 |
| E-READ | RTL | outputs/evidence/TLB_1.preprocessed.sv:30629-31781 | Generic | 翻译、旁路、补取、缺失 |
| E-DECIDE | RTL | outputs/evidence/TLB_1.preprocessed.sv:31782-32609 | Generic | 返回比较和遍历门控 |
| E-REG | RTL | outputs/evidence/TLB_1.preprocessed.sv:32753-33366 | Generic | 请求、计数、复位和补取历史 |
| E-LINK | RTL | outputs/evidence/TLB_1.preprocessed.sv:33731-34843 | Generic | 预检、存储写使能和权限连接 |
| E-OUT | RTL | outputs/evidence/TLB_1.preprocessed.sv:34844-35065 | Generic | 公开结果、保护及重放 |
| E-REL-113D35DB71F3 | Related source | inputs/TLB_1/DelayN_3.sv:78-93 | 7473ee71fedf255b5041b5dccb772b9a9c9241b2cdef802bfb9ac7e54d2213ce | 栅栏延迟 |
| E-REL-1B87BFA6E26B | Related source | inputs/TLB_1/DelayN_5.sv:158-213 | 97c7a96a503ee70ba57bf8963c81f8ff14c16af5fa89b9a19c5a9956d36e067e | 配置延迟 |
| E-REL-C4946BB640FD | Related source | inputs/TLB_1/TlbRequestPrepare_1.sv:33-105 | 3e077de385c63830cfc762c14f92bd28a7ea1d4160ed6973b629955fac6a2d49 | 预检与模式 |
| E-REL-67A196900A22 | Related source | inputs/TLB_1/TlbAccessCheck.sv:43-102 | 6d896872fd11f29ee378c7284e31832e11763ea1b09362f4b215606ecc3c659c | 权限和类型 |
| E-REL-23A0F6502983 | Related source | inputs/TLB_1/TlbStorageWrapper_1.sv:721-1100 | afefb0442d9702b503618d8cf4a1bf4924c53b701660348c7ffbdbdfa7979164 | 替换和写入连接 |
| E-REL-2FB74F83778C | Related source | inputs/TLB_1/TLBFA_1.sv:16441-19220 | a1863f51c5143add0953f328344ab695fdaafcbe6b639e82c344ab6121c6dfcb | 有效位失效和表项写入 |

| 版本变更 ID | 变更类型 | 本次变更 | 影响范围 | 依据 |
| --- | --- | --- | --- | --- |
| CHANGE-01 | Initial | 建立四路翻译行为及检测点 | 全文 | E-RTL-PORTS、E-OUT |

## 附录 D：CK 追溯矩阵

### 功能组与 FC

| FC | 所属 FG | 验证目标 | 关联行为 | Testplan 行 |
| --- | --- | --- | --- | --- |
| FC-PIPE | FG-API | 接受及副带时序 | P-ISSUE、P-SIDE | 1,2,6 |
| FC-MAP | FG-CORE | 地址与异常 | P-LOOKUP | 3 |
| FC-RETRY | FG-RECOVERY | 回填与重放 | P-FILL、P-WALK | 4,5,7 |

### CK 追溯

| CK | FC | 检查目标 | Style | 属性状态 | Test Case | Coverage | 签核状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CK-ENV | FC-PIPE | 启动 | Assume | Planned | CASE-NORMAL | COV-PIPE | OPEN |
| CK-VALID | FC-PIPE | 响应 | Seq | Planned | CASE-NORMAL | COV-PIPE | OPEN |
| CK-ADDR | FC-MAP | 翻译 | Seq | Planned | CASE-NORMAL | COV-MAP | OPEN |
| CK-WRITE | FC-RETRY | 写入 | Seq | Planned | CASE-BOUNDARY | COV-FILL | OPEN |
| CK-WALK | FC-RETRY | 遍历 | Seq | Planned | CASE-RECOVERY | COV-WALK | OPEN |
| CK-PMP | FC-PIPE | 保护与统计 | Seq | Planned | CASE-BOUNDARY | COV-SIDE | OPEN |
| CK-CONFLICT | FC-RETRY | 异页等待 | Cover | Planned | CASE-RECOVERY | COV-WALK | OPEN |

## 附录 E：场景视角 Test Case

### CASE-NORMAL：连续查询

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| 访存、DUT、PTW | 复位释放 | 四路 Query 和 Return | 逐路响应与异常 | FC-PIPE、CK-ENV、CK-VALID、FC-MAP、CK-ADDR |

**参与者与前置条件**：请求方先灌入空拍，PTW 准备已知页映射。

1. 交替发单路与四路请求，穿插随包取消。
2. 对相同和不同标签送返回，切换权限并构造越界地址。
3. 对照模型消费结果，再于连续请求间插入复位。

**验收标准**：P-ISSUE、P-LOOKUP 对应 CK-ENV、CK-VALID、CK-ADDR 无违例，COV-PIPE、COV-MAP 各箱命中。

### CASE-BOUNDARY：满表与直通

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| PTW、DUT、PMP | 空表起步 | Return、Fence、Query | 重查结果与保护地址 | FC-RETRY、CK-WRITE、FC-PIPE、CK-PMP |

**参与者与前置条件**：PTW 提供互异页，保护侧按拍记录地址。

1. 填至满表后再送新页，另使返回与生效栅栏重叠，隔开返回后重查。
2. 交替直通和普通访问，改变实时地址及并行发出数，记录保护和统计。

**验收标准**：P-FILL、P-SIDE 对应 CK-WRITE、CK-PMP 与模型一致，COV-FILL、COV-SIDE 各箱命中。

### CASE-RECOVERY：补取冲突后重新请求

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| 调度、DUT、PTW | 已发起补取 | 异页请求、晚取消、Recover | 重放或重新发出 | FC-RETRY、CK-WALK、CK-CONFLICT |

**参与者与前置条件**：调度侧保存可重发请求，PTW 暂不返回补取。

1. 施加异页冲突，记录未发出拍；分轮施加晚取消和匹配返回。
2. 用重定向清理被取消记录，区分仍需服务的请求。
3. 外部重送存活请求，核对页号和发出资格。

**验收标准**：P-WALK 对应 CK-WALK 无差异，CK-CONFLICT 取得有效冲突样本，COV-WALK 各箱命中。

<!-- rtl2spec: {"config": "Generic", "date": "2026-12-23", "generation_status": "provided", "module": "TLB_1", "rtl_sha256": "95db6d89f437e015a7e81747bcd5219a82c1f9b6fed0d39628552f422bcc69ca", "source_baseline": "888ded5a31a62f15d1a6d1ba4f7c0f5507bf0fd7073bfd9affdaad80b6dcb0a7", "template_version": "v6.0.0"} -->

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
| `io_requestor_0_req_bits_hlvx` | input | 1 |
| `io_requestor_0_req_bits_kill` | input | 1 |
| `io_requestor_0_req_bits_fromHwPrefetch` | input | 1 |
| `io_requestor_0_req_bits_no_translate` | input | 1 |
| `io_requestor_0_req_bits_pmp_addr` | input | 48 |
| `io_requestor_0_req_bits_debug_robIdx_flag` | input | 1 |
| `io_requestor_0_req_bits_debug_robIdx_value` | input | 8 |
| `io_requestor_0_req_bits_debug_robIdx_isFormer` | input | 1 |
| `io_requestor_0_req_kill` | input | 1 |
| `io_requestor_0_resp_valid` | output | 1 |
| `io_requestor_0_resp_bits_paddr_0` | output | 48 |
| `io_requestor_0_resp_bits_paddr_1` | output | 48 |
| `io_requestor_0_resp_bits_gpaddr_0` | output | 64 |
| `io_requestor_0_resp_bits_fullva` | output | 64 |
| `io_requestor_0_resp_bits_pbmt_0` | output | 2 |
| `io_requestor_0_resp_bits_miss` | output | 1 |
| `io_requestor_0_resp_bits_fastMiss` | output | 1 |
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
| `io_requestor_1_req_bits_hlvx` | input | 1 |
| `io_requestor_1_req_bits_kill` | input | 1 |
| `io_requestor_1_req_bits_fromHwPrefetch` | input | 1 |
| `io_requestor_1_req_bits_no_translate` | input | 1 |
| `io_requestor_1_req_bits_pmp_addr` | input | 48 |
| `io_requestor_1_req_bits_debug_robIdx_flag` | input | 1 |
| `io_requestor_1_req_bits_debug_robIdx_value` | input | 8 |
| `io_requestor_1_req_bits_debug_robIdx_isFormer` | input | 1 |
| `io_requestor_1_req_kill` | input | 1 |
| `io_requestor_1_resp_valid` | output | 1 |
| `io_requestor_1_resp_bits_paddr_0` | output | 48 |
| `io_requestor_1_resp_bits_paddr_1` | output | 48 |
| `io_requestor_1_resp_bits_gpaddr_0` | output | 64 |
| `io_requestor_1_resp_bits_fullva` | output | 64 |
| `io_requestor_1_resp_bits_pbmt_0` | output | 2 |
| `io_requestor_1_resp_bits_miss` | output | 1 |
| `io_requestor_1_resp_bits_fastMiss` | output | 1 |
| `io_requestor_1_resp_bits_isForVSnonLeafPTE` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_vaNeedExt` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_isHyper` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_gpf_ld` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_pf_ld` | output | 1 |
| `io_requestor_1_resp_bits_excp_0_af_ld` | output | 1 |
| `io_requestor_2_req_valid` | input | 1 |
| `io_requestor_2_req_bits_vaddr` | input | 50 |
| `io_requestor_2_req_bits_fullva` | input | 64 |
| `io_requestor_2_req_bits_checkfullva` | input | 1 |
| `io_requestor_2_req_bits_cmd` | input | 3 |
| `io_requestor_2_req_bits_hyperinst` | input | 1 |
| `io_requestor_2_req_bits_hlvx` | input | 1 |
| `io_requestor_2_req_bits_kill` | input | 1 |
| `io_requestor_2_req_bits_fromHwPrefetch` | input | 1 |
| `io_requestor_2_req_bits_no_translate` | input | 1 |
| `io_requestor_2_req_bits_pmp_addr` | input | 48 |
| `io_requestor_2_req_bits_debug_robIdx_flag` | input | 1 |
| `io_requestor_2_req_bits_debug_robIdx_value` | input | 8 |
| `io_requestor_2_req_bits_debug_robIdx_isFormer` | input | 1 |
| `io_requestor_2_req_kill` | input | 1 |
| `io_requestor_2_resp_valid` | output | 1 |
| `io_requestor_2_resp_bits_paddr_0` | output | 48 |
| `io_requestor_2_resp_bits_paddr_1` | output | 48 |
| `io_requestor_2_resp_bits_gpaddr_0` | output | 64 |
| `io_requestor_2_resp_bits_fullva` | output | 64 |
| `io_requestor_2_resp_bits_pbmt_0` | output | 2 |
| `io_requestor_2_resp_bits_miss` | output | 1 |
| `io_requestor_2_resp_bits_fastMiss` | output | 1 |
| `io_requestor_2_resp_bits_isForVSnonLeafPTE` | output | 1 |
| `io_requestor_2_resp_bits_excp_0_vaNeedExt` | output | 1 |
| `io_requestor_2_resp_bits_excp_0_isHyper` | output | 1 |
| `io_requestor_2_resp_bits_excp_0_gpf_ld` | output | 1 |
| `io_requestor_2_resp_bits_excp_0_pf_ld` | output | 1 |
| `io_requestor_2_resp_bits_excp_0_af_ld` | output | 1 |
| `io_requestor_3_req_valid` | input | 1 |
| `io_requestor_3_req_bits_vaddr` | input | 50 |
| `io_requestor_3_req_bits_fullva` | input | 64 |
| `io_requestor_3_req_bits_checkfullva` | input | 1 |
| `io_requestor_3_req_bits_cmd` | input | 3 |
| `io_requestor_3_req_bits_hyperinst` | input | 1 |
| `io_requestor_3_req_bits_hlvx` | input | 1 |
| `io_requestor_3_req_bits_kill` | input | 1 |
| `io_requestor_3_req_bits_fromHwPrefetch` | input | 1 |
| `io_requestor_3_req_bits_no_translate` | input | 1 |
| `io_requestor_3_req_bits_pmp_addr` | input | 48 |
| `io_requestor_3_req_bits_frm_mabuf` | input | 1 |
| `io_requestor_3_req_bits_debug_robIdx_flag` | input | 1 |
| `io_requestor_3_req_bits_debug_robIdx_value` | input | 8 |
| `io_requestor_3_req_bits_debug_robIdx_isFormer` | input | 1 |
| `io_requestor_3_resp_valid` | output | 1 |
| `io_requestor_3_resp_bits_paddr_0` | output | 48 |
| `io_requestor_3_resp_bits_pbmt_0` | output | 2 |
| `io_requestor_3_resp_bits_miss` | output | 1 |
| `io_requestor_3_resp_bits_excp_0_gpf_ld` | output | 1 |
| `io_requestor_3_resp_bits_excp_0_pf_ld` | output | 1 |
| `io_requestor_3_resp_bits_excp_0_af_ld` | output | 1 |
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
| `io_ptw_req_3_valid` | output | 1 |
| `io_ptw_req_3_bits_vpn` | output | 38 |
| `io_ptw_req_3_bits_s2xlate` | output | 2 |
| `io_ptw_req_3_bits_getGpa` | output | 1 |
| `io_ptw_req_3_bits_fromHwPrefetch` | output | 1 |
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
| `io_pmp_2_valid` | output | 1 |
| `io_pmp_2_bits_addr` | output | 48 |
| `io_pmp_2_bits_cmd` | output | 3 |
| `io_pmp_3_valid` | output | 1 |
| `io_pmp_3_bits_addr` | output | 48 |
| `io_pmp_3_bits_cmd` | output | 3 |
| `io_pmpMode_0` | output | 2 |
| `io_pmpMode_1` | output | 2 |
| `io_pmpMode_2` | output | 2 |
| `io_pmpMode_3` | output | 2 |
| `io_tlbreplay_0` | output | 1 |
| `io_tlbreplay_1` | output | 1 |
| `io_tlbreplay_2` | output | 1 |
| `io_tlbreplay_3` | output | 1 |
| `io_robPendingPtr_flag` | input | 1 |
| `io_robPendingPtr_value` | input | 8 |
| `io_robPendingPtr_isFormer` | input | 1 |
| `io_perf_0_value` | output | 6 |
| `io_perf_1_value` | output | 6 |
