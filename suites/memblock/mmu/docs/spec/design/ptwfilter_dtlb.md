# PTWFilter_1 设计规格

基线 `public-9b0eeb0a5`，DefaultConfig，单核。真实顶层 `PTWFilter_1`。RTL 文件 `PTWFilter_1.sv`，SHA-256 为 `51fe69cd89f980e807ae0418c7a8092093e5ad4f983bed10111af119be455d30`。

| 参考规格 | 输入文件 SHA-256 |
|---|---|
| `PTWFilter_design_document_zh.md` | `3607818694f3fe55fbca1ff09b6fc367a8dca4e147fac3b16b760b1e71c54138` |

> 模板结构版本：v6.0.0

## 文档摘要

**模块职责**

在 TLB 与页表遍历器（PTW）之间按组过滤重复翻译请求，把九路请求汇聚成单路发射，并把返回的翻译结果广播给命中的组。

**输入与生产者**

- TLB 提交页号、翻译模式和来源属性；PTW 提供接收许可和返回数据。
- 控制端提供地址空间标识、变更事件、时钟和复位。

**输出与消费者**

- PTW 接收选中的页号和模式。TLB 消费回填数据及组向量，重放逻辑接收首组提示。

**关键概念**

- **分配**：新键占用一个槽；仅观察到有效请求不能推断分配成功。
- **回填**：寄存后的响应命中有效槽。相同响应可释放多个槽。

**关键延迟与容量**

- 新分配最早下一拍参与目标握手；PTW 返回后一拍可回填，普通响应提示再晚一拍。
- 三组共 16+8+16 个槽，每拍至多发射一笔、采入一份响应。槽数不规定外部 PTW 的在途上限。

**验证范围**

计划检查重复、分区满、仲裁、地址匹配、提示与清空竞态；本次为静态复核。

**开放项**

OPEN-LINK、OPEN-EPOCH、OPEN-RUN 分别涉及对端义务、跨清空隔离和验证执行。

## 设计概览

### 职责与边界

模块保存请求键与来源，按响应覆盖的地址范围释放条目。页表访问、权限判定、上游重新提交和下游实际写入不在本模块内。组 A、B、C 分别服务通道 0–3、4–5、6–8，对外用 0、4、6 标识。

### 事务模型

1. **产生**：TLB 在提交有效拍给出完整字段，每拍独立判断。
2. **接受**：入口无 ready；在有效沿观察提交，只有满足 P-ALLOC 的新键才写入。满时没有跨拍保存失败输入的缓冲。
3. **处理**：已占用未发射的槽参与 P-ISSUE。目标 valid 与 ready 同时为真才发射；等待时组合选择可变。
4. **完成**：返回有效沿采入数据，下一拍按 P-RETURN 产生回填。接收者须在有效拍消费，模块没有确认输入。
5. **取消与恢复**：P-CLEAR 清除本地占用，不能撤销已被目标接收的事务。迟到返回需系统隔离。

### 数据与控制通路

| 逻辑接口 | 生产者 / 消费者 | 方向 | 事务阶段 | 有效与背压约束 |
| --- | --- | --- | --- | --- |
| tick | 时钟源 / DUT | 输入 | 采样 | 上升沿 |
| rst | 复位源 / DUT | 输入 | 恢复 | 高有效异步清关键有效位 |
| ctx | 控制端 / DUT | 输入 | 匹配与取消 | 标识实时，事件延迟 |
| submit | TLB / DUT | 输入 | 提交 | 每路独立 valid，无 ready |
| walk | DUT / PTW | 双向 | 目标接受 | ready 反向，握手沿采样 |
| reply | PTW / DUT | 输入 | 响应进入 | valid 即采入，无反压 |
| fill | DUT / TLB | 输出 | 响应消费 | valid 和组位限定，无 ready |
| hint | DUT / 重放逻辑 | 输出 | 分配与响应提示 | 请求按历史对齐，普通与快速响应各有 valid |

submit 经槽阵列和仲裁送 walk。reply 的故障位随数据送 fill，原始地址另送快速提示比较。ctx 同时影响匹配和后续清空；取消不生成单独错误包。

### 关键资源与冲突

| 资源 | 类型 / 容量 | 写入 / 产生 | 读取 / 消费 | 冲突 / 优先级 | 观测点 |
| --- | --- | --- | --- | --- | --- |
| 分组槽 | 40 个寄存条目 | 新键分配 | 发射读键，回填读属性 | 分区取低空位，清除优先 | walk、fill、hint |
| 共享出口 | 单路组合选择 | 每组一个候选 | PTW 握手 | 组内低号、组间轮询 | walk |
| 返回寄存 | 一份载荷及有效位 | reply 有效 | 三组并行比较 | 连续有效逐拍覆盖 | fill |
| 提示寄存 | 三路请求、一普通响应、一快速匹配向量 | A 组 | 重放端采样 | 快速路径受清空抑制 | hint |

### 时序与状态

以 t 表示采样沿，t+1 表示下一采样沿。空表在 t 分配，t+1 才可握手；等待无固定上限。返回在 r 采入，r+1 观察回填并在该沿清命中，r+2 观察普通提示。复位清占用后无有效发射与回填；提示和数据不能一概按零检查。释放后无额外就绪信号，须先保证清空延迟链已知。没有独立完成计数输出。

```mermaid
flowchart LR
 T[TLB] -->|submit| S[分区槽]
 S --> A[轮询] -->|walk| W[PTW]
 W -->|reply| R[返回寄存] --> M[组匹配]
 S --> M -->|fill| T
 M -->|释放| S
 W --> F[快速比较] -->|hint| H[重放端]
 M -->|普通提示| H
 C[控制端] -->|ctx| M
 C --> D[两级延迟] --> S
```

## 功能行为

### P-ALLOC：入口去重与分区分配

**激励条件**：submit 任一路有效，按沿前占用、同组更低路有效键和当前已寄存返回判断。

**处理过程**：键为 38 位 VPN 与 2 位翻译模式。先排除同组已有有效键、同拍更低有效路同键及被当前有效返回覆盖的请求。其余请求在本路分区选最低空槽。A 各路各四槽，B 各四槽，C 依次五、五、六槽，组内从零连续编号。查重跨本组分区，不跨组。低路即使满也能抑制同拍高路同键。

**输出与状态结果**：写入键、取 GPA 标志和硬件预取标志，标记有效且未发送。重复不会用新属性覆盖原槽。A 的前三路 hint 下一拍给出分配编号或匹配编号，同拍重复沿用前路选择；full 表示所用分区无空间或返回覆盖，不能当作成功确认。无有效历史或无匹配且未分配时不依赖编号。

**时延与顺序**：空表没有 submit 到 walk 的同拍直通。已寄存响应对新请求的覆盖可阻止分配，但新请求自身不能使 fill 有效；原始 reply 在采入沿尚不参与这一路过滤。

**边界与恢复**：满分区不借用其他空槽，同沿返回释放不能预支。不同空槽可并行写。清空沿即使写载荷也不保留有效占用。没有通用失败重试输出，见 OPEN-LINK。

**配置裁剪**：分区固定；模式随键锁存，来源位不参与去重，未提供其余六路的请求提示。无效路不申请槽。

**证据**：E-PP-ALLOC、E-RTL-LINK、E-RTL-REG、E-REL-F23D7B3AF076、E-REL-9E2A73B27029、E-REL-455C26A93278。

### P-ISSUE：候选选择与目标接受

**激励条件**：至少一组存在已分配且未被 walk 握手取走发射资格的槽。

**处理过程**：每组取最低编号候选。组间从最近接受组的下一组开始循环跳过空组；复位后首次三组竞争按 B、C、A 优先。选中组同时提供 VPN 和模式。

**输出与状态结果**：有候选则 walk 有效；仅 valid 且 ready 同沿为目标接受。该槽退出待发集合但继续占用，直至命中返回、清空或复位。所有组均无候选时 payload 无意义。

**时延与顺序**：选择为组合逻辑，每拍最多接受一个。背压时不推进轮询历史，不因等待置已发送；候选集合不变时输出保持，新低号槽、其他组到达或旧槽释放均可能改变选择，无锁定寄存。PTW 仅在握手取数。

**边界与恢复**：非 FIFO。持续竞争按成功握手轮转，组内高号可能长期等待。清空或返回与握手同沿不屏蔽沿前候选，沿后失效优先；无内部重发保证。

**配置裁剪**：固定三选一；实时标识不直接改写发射载荷，ready 低时不发生目标接受。

**证据**：E-PP-ISSUE、E-RTL-OUT、E-REL-D8F71311F879、E-REL-F23D7B3AF076、E-REL-9E2A73B27029、E-REL-455C26A93278。

### P-RETURN：返回匹配、回填与重放提示

**激励条件**：reply 有效即采入，不依赖 walk 同拍握手。正式匹配使用下一拍的有效槽与实时 ctx，不要求槽已发送。

**处理过程**：要求模式相等。级别 3、2、1 分别比较 VPN 从位 37 到位 27、18、9 的前缀；级别 0 还比较低段。模式 0 用一级标签和普通 ASID（全局位可豁免 ASID），零级非 N 比到位 3 且按 VPN 低三位查有效向量，N 时比到位 4。模式 2 用二级标签及二级 VMID，零级非 N 比全页号，N 比到位 4。模式 1、3 以一级标签拼地址低三位，要求一级 VMID 与虚拟 ASID（全局仅豁免 ASID）；模式 1 用一级级别和 N，模式 3 取较小级别，零级时另一阶段级别非零的零级 N 或两级 N 同真才缩短至位 4，否则比全页号。响应 VMID 零扩展到 16 位比较。

**输出与状态结果**：fill 有效等于三组命中位之或，组位可多热。各命中组取最低命中槽的 GPA 标志；跨组预取属性按 C、B、A 取首个命中组的值，不能对属性求或。翻译字段、权限及故障原样随寄存数据返回。所有命中槽一并释放。A 普通响应提示给出首个命中编号，命中数至少二时指示全部重放。

**时延与顺序**：r 有效采入，r+1 回填供 TLB 当拍消费，r+2 给普通提示；没有消费确认或等待队列。无效拍返回数据寄存保持而有效标志跟随输入。A 快速旁路在 r 对沿前有效槽比完整 VPN 和模式（模式 2 取二级标签，否则一级标签拼低位），r+1 在采入和输出两拍均无清空且存在匹配时给快速编号。它不检查上下文和大页掩码，不等价于正式回填。

**边界与恢复**：未命中无回填，忽略未命中组 GPA 和无效载荷。连续响应按拍覆盖，故障不单独取消匹配。与清空同沿的正式命中仍可见，普通提示可延后到达。

**配置裁剪**：ASID、VMID 不随提交保存；只改标识就可能改变比较结果。无快速路径的两组不产生快速提示。

**证据**：E-PP-FILL、E-RTL-REG、E-RTL-LINK、E-RTL-OUT、E-REL-F23D7B3AF076、E-REL-9E2A73B27029、E-REL-455C26A93278。

### P-CLEAR：延迟清空与复位恢复

**激励条件**：ctx 的栅栏有效、普通页表变更、虚拟页表变更、二阶段页表变更、虚拟化切换任一为真，或 rst 断言。

**处理过程**：五事件求或，经两个无复位寄存级广播。rst 高异步清各组占用、已发标记、快速匹配有效信息、返回有效和轮询历史。清空仅按时钟沿取消槽，不重置轮询历史。

**输出与状态结果**：事件在 t 采样，t+2 沿清除所有组，包括窗口内新分配；无后续输入时 t+3 无候选。复位后 walk、fill 和快速提示无效。载荷、普通提示寄存和延迟链没有异步清零保证。

**时延与顺序**：清空前可发射；清空沿优先于占用保留或新增，不直接拦截 reply 采入。连续事件逐拍延长清除。普通响应提示有效每沿采样，数据仅有效时更新。

**边界与恢复**：环境应在复位期间将事件与业务置低并提供至少两个干净上升沿，释放后可重新提交。无代际标签，旧返回可能命中新同键槽；跨代隔离见 OPEN-EPOCH。

**配置裁剪**：无清空旁路开关；标识值变化本身不触发清空，须有事件。事件全低且延迟链排空时不再清除存活槽。

**证据**：E-PP-DELAY、E-RTL-REG、E-RTL-LINK、E-RTL-OUT、E-REL-87260C5B30EA、E-REL-D8F71311F879、E-REL-F23D7B3AF076、E-REL-9E2A73B27029、E-REL-455C26A93278。

## 验证策略与 Testplan

### 验证策略

使用独立分区记分板重建占用与轮询历史，逐沿先比较输出再更新模型。用定向竞态和随机并发补足单事务难以触发的分支；用短时序断言区分有效窗口。

**优先级原则**

- P0：错发、漏回填、跨代污染。
- P1：分区竞争、等待、实时配置与多命中。
- P2：无效载荷可观测性，仅诊断不比较数值。

### 验证架构与采样点

| 组件 | 责任 | 输入 / 输出 | 采样点或工件 |
| --- | --- | --- | --- |
| stimulus | 构造同键、满载和迟到响应 | submit、reply、ctx、rst | 逐拍激励日志 |
| monitor | 区分等待和握手 | walk、fill、hint | 沿前快照与复位事件 |
| checker | 计算命中和存活集 | 历史快照 / 差异 | 每拍比较记录 |
| formal harness | 管理有效历史与约束 | tick、rst / 契约 | 属性编译与反例 |

### 功能分组

`<FG-API>`

- FC-INPUT：检查环境采样约束。

`<FG-CORE>`

- FC-SEND：检查去重、分配与发射。
- FC-MATCH：检查回填和提示。

`<FG-RECOVERY>`

- FC-CANCEL：检查复位与清空。

### Testplan

| 优先级 | FC | CK | Style | 关联行为 | 检查机制 | 激励 / 前置条件 | 可观察结果 | Coverage / 场景 | 关闭标准 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | FC-INPUT | CK-ENV | Assume | P-ALLOC | Assertion | 复位排空后有效提交 | 提交键与属性已知 | COV-IN / CASE-NORMAL | 输入日志零违规 |
| P0 | FC-SEND | CK-SEND | Seq | P-ALLOC、P-ISSUE | Scoreboard | 并行同键、异键及三组竞争 | 分配提示、握手键与轮转顺序符合模型 | COV-SEND / CASE-NORMAL | 逐笔零差异 |
| P1 | FC-SEND | CK-WAIT | Cover | P-ALLOC、P-ISSUE | Coverage + scoreboard | 空表、分区满、背压再加低号键 | 空选无效，等待未取走，满时无新键 | COV-WAIT / CASE-BOUNDARY | 各箱有一致快照 |
| P0 | FC-MATCH | CK-FILL | Seq | P-RETURN | Scoreboard | 连续返回、变更标识、大页多命中与故障 | 组向量、载荷、来源与两种提示对齐 | COV-FILL / CASE-NORMAL | 逐拍零差异 |
| P0 | FC-CANCEL | CK-CLEAR | Assert | P-CLEAR | Assertion | 在途时复位或五类事件与返回交叠 | 清空后旧候选消失，新提交可见 | COV-CLEAR / CASE-RECOVERY | 所有清除窗口零违反 |

### Coverage Summary

| Coverage ID | 目标行为 | 观察事件 | 重要取值 / 分箱 | 依赖 / 交叉 | 非法 / 忽略条件 | 有效性保护 | 关闭标准 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| COV-IN | P-ALLOC | 有效提交沿 | 九路 | 路号×模式 | 复位期忽略 | CK-ENV 合法 | 每路每模式一次 | Planned |
| COV-SEND | P-ALLOC、P-ISSUE | walk 握手 | 单组、三组、重复合并 | 胜者×竞争历史 | 忽略未接受 | CK-SEND 一致 | 每组胜出且合并命中 | Planned |
| COV-WAIT | P-ALLOC、P-ISSUE | 无候选拍、有效未就绪拍或满分区提交拍 | 空、满、连续等待、改选 | 槽占用×新增键 | 不以完成作条件 | CK-WAIT 快照一致 | 四箱各一次 | Planned |
| COV-FILL | P-RETURN | 有效返回后两拍窗口 | 未中、单中、多中、故障、快慢分歧 | 模式×级别、全局位×标识变化 | 忽略无返回历史 | CK-FILL 比对通过 | 各箱及合法交叉命中 | Planned |
| COV-CLEAR | P-CLEAR | 复位或延迟清除沿及后拍 | 异步复位、五事件、连续事件 | 取消源×待发或已发 | 历史不足不判延迟 | CK-CLEAR 无违反 | 每源两类历史均命中 | Planned |

## 形式化属性契约

### 契约边界与执行条件

| 项目 | 约束或定义 | 依据 / 状态 |
| --- | --- | --- |
| 时钟与复位 | tick 上升沿，rst 高异步断言，释放避开采样沿 | E-RTL-REG、OPEN-LINK |
| X 态与未知值 | 控制和有效输入已知，屏蔽未限定载荷 | OPEN-LINK |
| 公平性与等待界限 | 安全性不假设 ready 必达；无固定等待界 | OPEN-LINK |
| Harness 边界 | 顶层接口及外部历史模型，正常流隔离旧返回 | OPEN-EPOCH、OPEN-RUN |

### 属性实现状态

| CK | 类型 | 契约 | 当前实现 | 属性状态 | 签核状态 |
| --- | --- | --- | --- | --- | --- |
| CK-ENV | Assume | P-ALLOC 有效提交字段确定 | 文字契约 | Planned | OPEN |
| CK-SEND | Assert | P-ALLOC、P-ISSUE 发射键与历史一致 | 模型契约 | Planned | OPEN |
| CK-WAIT | Cover | P-ALLOC、P-ISSUE 空满与等待可达 | 采样契约 | Planned | OPEN |
| CK-FILL | Assert | P-RETURN 回填向量与提示延迟 | 模型契约 | Planned | OPEN |
| CK-CLEAR | Assert | P-CLEAR 清除与恢复 | 时序契约 | Planned | OPEN |

### Assume

CK-ENV：按 P-ALLOC，tick 有效沿且 rst 低时，submit 有效蕴含键与来源已知。正常流令控制已知、复位期间事件静默两沿，reply 有效时字段合法；隔离试验单独放宽旧返回限制。不得约束输出命中。

### Assert

- CK-SEND：按 P-ALLOC、P-ISSUE，walk 握手键必须等于沿前参考候选；未握手不扣发射资格，命中或取消除外。
- CK-FILL：按 P-RETURN，reply 后一拍 fill 的组位等于实时匹配集合，非空才有效，A 的普通提示再延一拍；快速提示按原始采样历史检查。
- CK-CLEAR：按 P-CLEAR，事件后第二沿即使同时提交也清除全部旧占用，下一拍 walk 无效；复位异步断言后检查稳定输出，普通提示按有效历史另判。

### Cover

CK-WAIT 按 P-ALLOC、P-ISSUE 在空选、分区满或 walk 有效且 ready 低时采样 COV-WAIT，保留候选切换前后两拍及记分板结果作为关闭证据。

## Sign-off 与开放项

### 开放项

| ID | 缺口或问题 | 影响 | 关闭动作与所需证据 | 状态 |
| --- | --- | --- | --- | --- |
| OPEN-LINK | 未提供对端重试、可变候选采样、提示使用和等待约束 | 无损与活性不能保证 | 核对两端协议及满槽、改选和连续消费波形 | Open |
| OPEN-EPOCH | 清空后迟到返回与上下文切换隔离不明 | 同键跨代匹配 | 获取系统排空契约及跨代试验记录 | Open |
| OPEN-RUN | 尚无执行工件 | 功能未签核 | 执行仿真、综合、回归、断言编译、证明和覆盖并归档 | Open |

### 签核状态

| 项目 | 状态 | 依据 |
| --- | --- | --- |
| I/O mapping | Pass | 附录 A、E-RTL-PORTS |
| Testplan | Review | 附录 D 追溯 |
| Formal / assertion | Unrun | OPEN-RUN |
| Regression / coverage | Unrun | OPEN-RUN |
| 当前文档状态 | Review | OPEN-LINK、OPEN-EPOCH |

## 附录 A：I/O 定义与接口约束

表中 A/B/C 为请求分组，S1/S2 为两级翻译字段。提交与返回按各自有效沿取数，walk 只在双高沿采样，等待时不得预取；回填按有效和组位消费。请求提示对齐上一拍提交。

| IO-ID | 正文逻辑接口 | 源字段 / 端口分组 | 定义位置 | 方向 / 位宽 | 配置状态 | 精确 RTL I/O | 协议 / 对端 | 证据 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
|IO-000|tick|时钟|inputs/PTWFilter_1/PTWFilter_1.sv:47|I/1|Generated|clock|上升沿|E-RTL-PORTS|
|IO-001|rst|复位|inputs/PTWFilter_1/PTWFilter_1.sv:48|I/1|Generated|reset|高有效|E-RTL-PORTS|
|IO-002|ctx|栅栏|inputs/PTWFilter_1/PTWFilter_1.sv:49|I/1|Generated|io_sfence_valid|事件|E-RTL-PORTS|
|IO-003|ctx|SATP|inputs/PTWFilter_1/PTWFilter_1.sv:50|I/16|Generated|io_csr_satp_asid|实时|E-RTL-PORTS|
|IO-004|ctx|SATP|inputs/PTWFilter_1/PTWFilter_1.sv:51|I/1|Generated|io_csr_satp_changed|事件|E-RTL-PORTS|
|IO-005|ctx|VSATP|inputs/PTWFilter_1/PTWFilter_1.sv:52|I/16|Generated|io_csr_vsatp_asid|实时|E-RTL-PORTS|
|IO-006|ctx|VSATP|inputs/PTWFilter_1/PTWFilter_1.sv:53|I/1|Generated|io_csr_vsatp_changed|事件|E-RTL-PORTS|
|IO-007|ctx|HGATP|inputs/PTWFilter_1/PTWFilter_1.sv:54|I/16|Generated|io_csr_hgatp_vmid|实时|E-RTL-PORTS|
|IO-008|ctx|HGATP|inputs/PTWFilter_1/PTWFilter_1.sv:55|I/1|Generated|io_csr_hgatp_changed|事件|E-RTL-PORTS|
|IO-009|ctx|虚拟化|inputs/PTWFilter_1/PTWFilter_1.sv:56|I/1|Generated|io_csr_priv_virtChanged|事件|E-RTL-PORTS|
|IO-010|submit|A0|inputs/PTWFilter_1/PTWFilter_1.sv:57|I/1|Generated|io_tlb_req_0_valid|TLB有效|E-RTL-PORTS|
|IO-011|submit|A0|inputs/PTWFilter_1/PTWFilter_1.sv:58|I/38|Generated|io_tlb_req_0_bits_vpn|TLB载荷|E-RTL-PORTS|
|IO-012|submit|A0|inputs/PTWFilter_1/PTWFilter_1.sv:59|I/2|Generated|io_tlb_req_0_bits_s2xlate|TLB载荷|E-RTL-PORTS|
|IO-013|submit|A0|inputs/PTWFilter_1/PTWFilter_1.sv:60|I/1|Generated|io_tlb_req_0_bits_getGpa|TLB载荷|E-RTL-PORTS|
|IO-014|submit|A0|inputs/PTWFilter_1/PTWFilter_1.sv:61|I/1|Generated|io_tlb_req_0_bits_fromHwPrefetch|TLB载荷|E-RTL-PORTS|
|IO-015|submit|A1|inputs/PTWFilter_1/PTWFilter_1.sv:62|I/1|Generated|io_tlb_req_1_valid|TLB有效|E-RTL-PORTS|
|IO-016|submit|A1|inputs/PTWFilter_1/PTWFilter_1.sv:63|I/38|Generated|io_tlb_req_1_bits_vpn|TLB载荷|E-RTL-PORTS|
|IO-017|submit|A1|inputs/PTWFilter_1/PTWFilter_1.sv:64|I/2|Generated|io_tlb_req_1_bits_s2xlate|TLB载荷|E-RTL-PORTS|
|IO-018|submit|A1|inputs/PTWFilter_1/PTWFilter_1.sv:65|I/1|Generated|io_tlb_req_1_bits_getGpa|TLB载荷|E-RTL-PORTS|
|IO-019|submit|A1|inputs/PTWFilter_1/PTWFilter_1.sv:66|I/1|Generated|io_tlb_req_1_bits_fromHwPrefetch|TLB载荷|E-RTL-PORTS|
|IO-020|submit|A2|inputs/PTWFilter_1/PTWFilter_1.sv:67|I/1|Generated|io_tlb_req_2_valid|TLB有效|E-RTL-PORTS|
|IO-021|submit|A2|inputs/PTWFilter_1/PTWFilter_1.sv:68|I/38|Generated|io_tlb_req_2_bits_vpn|TLB载荷|E-RTL-PORTS|
|IO-022|submit|A2|inputs/PTWFilter_1/PTWFilter_1.sv:69|I/2|Generated|io_tlb_req_2_bits_s2xlate|TLB载荷|E-RTL-PORTS|
|IO-023|submit|A2|inputs/PTWFilter_1/PTWFilter_1.sv:70|I/1|Generated|io_tlb_req_2_bits_getGpa|TLB载荷|E-RTL-PORTS|
|IO-024|submit|A2|inputs/PTWFilter_1/PTWFilter_1.sv:71|I/1|Generated|io_tlb_req_2_bits_fromHwPrefetch|TLB载荷|E-RTL-PORTS|
|IO-025|submit|A3|inputs/PTWFilter_1/PTWFilter_1.sv:72|I/1|Generated|io_tlb_req_3_valid|TLB有效|E-RTL-PORTS|
|IO-026|submit|A3|inputs/PTWFilter_1/PTWFilter_1.sv:73|I/38|Generated|io_tlb_req_3_bits_vpn|TLB载荷|E-RTL-PORTS|
|IO-027|submit|A3|inputs/PTWFilter_1/PTWFilter_1.sv:74|I/2|Generated|io_tlb_req_3_bits_s2xlate|TLB载荷|E-RTL-PORTS|
|IO-028|submit|A3|inputs/PTWFilter_1/PTWFilter_1.sv:75|I/1|Generated|io_tlb_req_3_bits_getGpa|TLB载荷|E-RTL-PORTS|
|IO-029|submit|A3|inputs/PTWFilter_1/PTWFilter_1.sv:76|I/1|Generated|io_tlb_req_3_bits_fromHwPrefetch|TLB载荷|E-RTL-PORTS|
|IO-030|submit|B4|inputs/PTWFilter_1/PTWFilter_1.sv:77|I/1|Generated|io_tlb_req_4_valid|TLB有效|E-RTL-PORTS|
|IO-031|submit|B4|inputs/PTWFilter_1/PTWFilter_1.sv:78|I/38|Generated|io_tlb_req_4_bits_vpn|TLB载荷|E-RTL-PORTS|
|IO-032|submit|B4|inputs/PTWFilter_1/PTWFilter_1.sv:79|I/2|Generated|io_tlb_req_4_bits_s2xlate|TLB载荷|E-RTL-PORTS|
|IO-033|submit|B4|inputs/PTWFilter_1/PTWFilter_1.sv:80|I/1|Generated|io_tlb_req_4_bits_getGpa|TLB载荷|E-RTL-PORTS|
|IO-034|submit|B4|inputs/PTWFilter_1/PTWFilter_1.sv:81|I/1|Generated|io_tlb_req_4_bits_fromHwPrefetch|TLB载荷|E-RTL-PORTS|
|IO-035|submit|B5|inputs/PTWFilter_1/PTWFilter_1.sv:82|I/1|Generated|io_tlb_req_5_valid|TLB有效|E-RTL-PORTS|
|IO-036|submit|B5|inputs/PTWFilter_1/PTWFilter_1.sv:83|I/38|Generated|io_tlb_req_5_bits_vpn|TLB载荷|E-RTL-PORTS|
|IO-037|submit|B5|inputs/PTWFilter_1/PTWFilter_1.sv:84|I/2|Generated|io_tlb_req_5_bits_s2xlate|TLB载荷|E-RTL-PORTS|
|IO-038|submit|B5|inputs/PTWFilter_1/PTWFilter_1.sv:85|I/1|Generated|io_tlb_req_5_bits_getGpa|TLB载荷|E-RTL-PORTS|
|IO-039|submit|B5|inputs/PTWFilter_1/PTWFilter_1.sv:86|I/1|Generated|io_tlb_req_5_bits_fromHwPrefetch|TLB载荷|E-RTL-PORTS|
|IO-040|submit|C6|inputs/PTWFilter_1/PTWFilter_1.sv:87|I/1|Generated|io_tlb_req_6_valid|TLB有效|E-RTL-PORTS|
|IO-041|submit|C6|inputs/PTWFilter_1/PTWFilter_1.sv:88|I/38|Generated|io_tlb_req_6_bits_vpn|TLB载荷|E-RTL-PORTS|
|IO-042|submit|C6|inputs/PTWFilter_1/PTWFilter_1.sv:89|I/2|Generated|io_tlb_req_6_bits_s2xlate|TLB载荷|E-RTL-PORTS|
|IO-043|submit|C6|inputs/PTWFilter_1/PTWFilter_1.sv:90|I/1|Generated|io_tlb_req_6_bits_getGpa|TLB载荷|E-RTL-PORTS|
|IO-044|submit|C6|inputs/PTWFilter_1/PTWFilter_1.sv:91|I/1|Generated|io_tlb_req_6_bits_fromHwPrefetch|TLB载荷|E-RTL-PORTS|
|IO-045|submit|C7|inputs/PTWFilter_1/PTWFilter_1.sv:92|I/1|Generated|io_tlb_req_7_valid|TLB有效|E-RTL-PORTS|
|IO-046|submit|C7|inputs/PTWFilter_1/PTWFilter_1.sv:93|I/38|Generated|io_tlb_req_7_bits_vpn|TLB载荷|E-RTL-PORTS|
|IO-047|submit|C7|inputs/PTWFilter_1/PTWFilter_1.sv:94|I/2|Generated|io_tlb_req_7_bits_s2xlate|TLB载荷|E-RTL-PORTS|
|IO-048|submit|C7|inputs/PTWFilter_1/PTWFilter_1.sv:95|I/1|Generated|io_tlb_req_7_bits_getGpa|TLB载荷|E-RTL-PORTS|
|IO-049|submit|C7|inputs/PTWFilter_1/PTWFilter_1.sv:96|I/1|Generated|io_tlb_req_7_bits_fromHwPrefetch|TLB载荷|E-RTL-PORTS|
|IO-050|submit|C8|inputs/PTWFilter_1/PTWFilter_1.sv:97|I/1|Generated|io_tlb_req_8_valid|TLB有效|E-RTL-PORTS|
|IO-051|submit|C8|inputs/PTWFilter_1/PTWFilter_1.sv:98|I/38|Generated|io_tlb_req_8_bits_vpn|TLB载荷|E-RTL-PORTS|
|IO-052|submit|C8|inputs/PTWFilter_1/PTWFilter_1.sv:99|I/2|Generated|io_tlb_req_8_bits_s2xlate|TLB载荷|E-RTL-PORTS|
|IO-053|submit|C8|inputs/PTWFilter_1/PTWFilter_1.sv:100|I/1|Generated|io_tlb_req_8_bits_getGpa|TLB载荷|E-RTL-PORTS|
|IO-054|submit|C8|inputs/PTWFilter_1/PTWFilter_1.sv:101|I/1|Generated|io_tlb_req_8_bits_fromHwPrefetch|TLB载荷|E-RTL-PORTS|
|IO-055|fill|广播|inputs/PTWFilter_1/PTWFilter_1.sv:102|O/1|Generated|io_tlb_resp_valid|TLB有效|E-RTL-PORTS|
|IO-056|fill|模式|inputs/PTWFilter_1/PTWFilter_1.sv:103|O/2|Generated|io_tlb_resp_bits_data_s2xlate|TLB载荷|E-RTL-PORTS|
|IO-057|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:104|O/35|Generated|io_tlb_resp_bits_data_s1_entry_tag|TLB载荷|E-RTL-PORTS|
|IO-058|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:105|O/16|Generated|io_tlb_resp_bits_data_s1_entry_asid|TLB载荷|E-RTL-PORTS|
|IO-059|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:106|O/14|Generated|io_tlb_resp_bits_data_s1_entry_vmid|TLB载荷|E-RTL-PORTS|
|IO-060|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:107|O/1|Generated|io_tlb_resp_bits_data_s1_entry_n|TLB载荷|E-RTL-PORTS|
|IO-061|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:108|O/2|Generated|io_tlb_resp_bits_data_s1_entry_pbmt|TLB载荷|E-RTL-PORTS|
|IO-062|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:109|O/1|Generated|io_tlb_resp_bits_data_s1_entry_perm_d|TLB载荷|E-RTL-PORTS|
|IO-063|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:110|O/1|Generated|io_tlb_resp_bits_data_s1_entry_perm_a|TLB载荷|E-RTL-PORTS|
|IO-064|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:111|O/1|Generated|io_tlb_resp_bits_data_s1_entry_perm_g|TLB载荷|E-RTL-PORTS|
|IO-065|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:112|O/1|Generated|io_tlb_resp_bits_data_s1_entry_perm_u|TLB载荷|E-RTL-PORTS|
|IO-066|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:113|O/1|Generated|io_tlb_resp_bits_data_s1_entry_perm_x|TLB载荷|E-RTL-PORTS|
|IO-067|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:114|O/1|Generated|io_tlb_resp_bits_data_s1_entry_perm_w|TLB载荷|E-RTL-PORTS|
|IO-068|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:115|O/1|Generated|io_tlb_resp_bits_data_s1_entry_perm_r|TLB载荷|E-RTL-PORTS|
|IO-069|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:116|O/2|Generated|io_tlb_resp_bits_data_s1_entry_level|TLB载荷|E-RTL-PORTS|
|IO-070|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:117|O/1|Generated|io_tlb_resp_bits_data_s1_entry_v|TLB载荷|E-RTL-PORTS|
|IO-071|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:118|O/41|Generated|io_tlb_resp_bits_data_s1_entry_ppn|TLB载荷|E-RTL-PORTS|
|IO-072|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:119|O/3|Generated|io_tlb_resp_bits_data_s1_addr_low|TLB载荷|E-RTL-PORTS|
|IO-073|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:120|O/3|Generated|io_tlb_resp_bits_data_s1_ppn_low_0|TLB载荷|E-RTL-PORTS|
|IO-074|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:121|O/3|Generated|io_tlb_resp_bits_data_s1_ppn_low_1|TLB载荷|E-RTL-PORTS|
|IO-075|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:122|O/3|Generated|io_tlb_resp_bits_data_s1_ppn_low_2|TLB载荷|E-RTL-PORTS|
|IO-076|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:123|O/3|Generated|io_tlb_resp_bits_data_s1_ppn_low_3|TLB载荷|E-RTL-PORTS|
|IO-077|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:124|O/3|Generated|io_tlb_resp_bits_data_s1_ppn_low_4|TLB载荷|E-RTL-PORTS|
|IO-078|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:125|O/3|Generated|io_tlb_resp_bits_data_s1_ppn_low_5|TLB载荷|E-RTL-PORTS|
|IO-079|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:126|O/3|Generated|io_tlb_resp_bits_data_s1_ppn_low_6|TLB载荷|E-RTL-PORTS|
|IO-080|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:127|O/3|Generated|io_tlb_resp_bits_data_s1_ppn_low_7|TLB载荷|E-RTL-PORTS|
|IO-081|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:128|O/1|Generated|io_tlb_resp_bits_data_s1_valididx_0|TLB载荷|E-RTL-PORTS|
|IO-082|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:129|O/1|Generated|io_tlb_resp_bits_data_s1_valididx_1|TLB载荷|E-RTL-PORTS|
|IO-083|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:130|O/1|Generated|io_tlb_resp_bits_data_s1_valididx_2|TLB载荷|E-RTL-PORTS|
|IO-084|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:131|O/1|Generated|io_tlb_resp_bits_data_s1_valididx_3|TLB载荷|E-RTL-PORTS|
|IO-085|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:132|O/1|Generated|io_tlb_resp_bits_data_s1_valididx_4|TLB载荷|E-RTL-PORTS|
|IO-086|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:133|O/1|Generated|io_tlb_resp_bits_data_s1_valididx_5|TLB载荷|E-RTL-PORTS|
|IO-087|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:134|O/1|Generated|io_tlb_resp_bits_data_s1_valididx_6|TLB载荷|E-RTL-PORTS|
|IO-088|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:135|O/1|Generated|io_tlb_resp_bits_data_s1_valididx_7|TLB载荷|E-RTL-PORTS|
|IO-089|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:136|O/1|Generated|io_tlb_resp_bits_data_s1_pteidx_0|TLB载荷|E-RTL-PORTS|
|IO-090|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:137|O/1|Generated|io_tlb_resp_bits_data_s1_pteidx_1|TLB载荷|E-RTL-PORTS|
|IO-091|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:138|O/1|Generated|io_tlb_resp_bits_data_s1_pteidx_2|TLB载荷|E-RTL-PORTS|
|IO-092|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:139|O/1|Generated|io_tlb_resp_bits_data_s1_pteidx_3|TLB载荷|E-RTL-PORTS|
|IO-093|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:140|O/1|Generated|io_tlb_resp_bits_data_s1_pteidx_4|TLB载荷|E-RTL-PORTS|
|IO-094|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:141|O/1|Generated|io_tlb_resp_bits_data_s1_pteidx_5|TLB载荷|E-RTL-PORTS|
|IO-095|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:142|O/1|Generated|io_tlb_resp_bits_data_s1_pteidx_6|TLB载荷|E-RTL-PORTS|
|IO-096|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:143|O/1|Generated|io_tlb_resp_bits_data_s1_pteidx_7|TLB载荷|E-RTL-PORTS|
|IO-097|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:144|O/1|Generated|io_tlb_resp_bits_data_s1_pf|TLB故障|E-RTL-PORTS|
|IO-098|fill|S1|inputs/PTWFilter_1/PTWFilter_1.sv:145|O/1|Generated|io_tlb_resp_bits_data_s1_af|TLB故障|E-RTL-PORTS|
|IO-099|fill|S2|inputs/PTWFilter_1/PTWFilter_1.sv:146|O/38|Generated|io_tlb_resp_bits_data_s2_entry_tag|TLB载荷|E-RTL-PORTS|
|IO-100|fill|S2|inputs/PTWFilter_1/PTWFilter_1.sv:147|O/14|Generated|io_tlb_resp_bits_data_s2_entry_vmid|TLB载荷|E-RTL-PORTS|
|IO-101|fill|S2|inputs/PTWFilter_1/PTWFilter_1.sv:148|O/1|Generated|io_tlb_resp_bits_data_s2_entry_n|TLB载荷|E-RTL-PORTS|
|IO-102|fill|S2|inputs/PTWFilter_1/PTWFilter_1.sv:149|O/2|Generated|io_tlb_resp_bits_data_s2_entry_pbmt|TLB载荷|E-RTL-PORTS|
|IO-103|fill|S2|inputs/PTWFilter_1/PTWFilter_1.sv:150|O/38|Generated|io_tlb_resp_bits_data_s2_entry_ppn|TLB载荷|E-RTL-PORTS|
|IO-104|fill|S2|inputs/PTWFilter_1/PTWFilter_1.sv:151|O/1|Generated|io_tlb_resp_bits_data_s2_entry_perm_d|TLB载荷|E-RTL-PORTS|
|IO-105|fill|S2|inputs/PTWFilter_1/PTWFilter_1.sv:152|O/1|Generated|io_tlb_resp_bits_data_s2_entry_perm_a|TLB载荷|E-RTL-PORTS|
|IO-106|fill|S2|inputs/PTWFilter_1/PTWFilter_1.sv:153|O/1|Generated|io_tlb_resp_bits_data_s2_entry_perm_x|TLB载荷|E-RTL-PORTS|
|IO-107|fill|S2|inputs/PTWFilter_1/PTWFilter_1.sv:154|O/1|Generated|io_tlb_resp_bits_data_s2_entry_perm_w|TLB载荷|E-RTL-PORTS|
|IO-108|fill|S2|inputs/PTWFilter_1/PTWFilter_1.sv:155|O/1|Generated|io_tlb_resp_bits_data_s2_entry_perm_r|TLB载荷|E-RTL-PORTS|
|IO-109|fill|S2|inputs/PTWFilter_1/PTWFilter_1.sv:156|O/2|Generated|io_tlb_resp_bits_data_s2_entry_level|TLB载荷|E-RTL-PORTS|
|IO-110|fill|S2|inputs/PTWFilter_1/PTWFilter_1.sv:157|O/1|Generated|io_tlb_resp_bits_data_s2_gpf|TLB故障|E-RTL-PORTS|
|IO-111|fill|S2|inputs/PTWFilter_1/PTWFilter_1.sv:158|O/1|Generated|io_tlb_resp_bits_data_s2_gaf|TLB故障|E-RTL-PORTS|
|IO-112|fill|来源|inputs/PTWFilter_1/PTWFilter_1.sv:159|O/1|Generated|io_tlb_resp_bits_data_fromHwPrefetch|TLB载荷|E-RTL-PORTS|
|IO-113|fill|A|inputs/PTWFilter_1/PTWFilter_1.sv:160|O/1|Generated|io_tlb_resp_bits_vector_0|组命中|E-RTL-PORTS|
|IO-114|fill|B|inputs/PTWFilter_1/PTWFilter_1.sv:161|O/1|Generated|io_tlb_resp_bits_vector_4|组命中|E-RTL-PORTS|
|IO-115|fill|C|inputs/PTWFilter_1/PTWFilter_1.sv:162|O/1|Generated|io_tlb_resp_bits_vector_6|组命中|E-RTL-PORTS|
|IO-116|fill|A|inputs/PTWFilter_1/PTWFilter_1.sv:163|O/1|Generated|io_tlb_resp_bits_getGpa_0|组有效|E-RTL-PORTS|
|IO-117|fill|B|inputs/PTWFilter_1/PTWFilter_1.sv:164|O/1|Generated|io_tlb_resp_bits_getGpa_4|组有效|E-RTL-PORTS|
|IO-118|fill|C|inputs/PTWFilter_1/PTWFilter_1.sv:165|O/1|Generated|io_tlb_resp_bits_getGpa_6|组有效|E-RTL-PORTS|
|IO-119|walk|许可|inputs/PTWFilter_1/PTWFilter_1.sv:166|I/1|Generated|io_ptw_req_0_ready|PTW就绪|E-RTL-PORTS|
|IO-120|walk|候选|inputs/PTWFilter_1/PTWFilter_1.sv:167|O/1|Generated|io_ptw_req_0_valid|PTW有效|E-RTL-PORTS|
|IO-121|walk|候选|inputs/PTWFilter_1/PTWFilter_1.sv:168|O/38|Generated|io_ptw_req_0_bits_vpn|握手采样|E-RTL-PORTS|
|IO-122|walk|候选|inputs/PTWFilter_1/PTWFilter_1.sv:169|O/2|Generated|io_ptw_req_0_bits_s2xlate|握手采样|E-RTL-PORTS|
|IO-123|reply|返回|inputs/PTWFilter_1/PTWFilter_1.sv:170|I/1|Generated|io_ptw_resp_valid|PTW有效|E-RTL-PORTS|
|IO-124|reply|模式|inputs/PTWFilter_1/PTWFilter_1.sv:171|I/2|Generated|io_ptw_resp_bits_s2xlate|PTW载荷|E-RTL-PORTS|
|IO-125|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:172|I/35|Generated|io_ptw_resp_bits_s1_entry_tag|PTW载荷|E-RTL-PORTS|
|IO-126|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:173|I/16|Generated|io_ptw_resp_bits_s1_entry_asid|PTW载荷|E-RTL-PORTS|
|IO-127|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:174|I/14|Generated|io_ptw_resp_bits_s1_entry_vmid|PTW载荷|E-RTL-PORTS|
|IO-128|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:175|I/1|Generated|io_ptw_resp_bits_s1_entry_n|PTW载荷|E-RTL-PORTS|
|IO-129|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:176|I/2|Generated|io_ptw_resp_bits_s1_entry_pbmt|PTW载荷|E-RTL-PORTS|
|IO-130|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:177|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_d|PTW载荷|E-RTL-PORTS|
|IO-131|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:178|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_a|PTW载荷|E-RTL-PORTS|
|IO-132|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:179|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_g|PTW载荷|E-RTL-PORTS|
|IO-133|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:180|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_u|PTW载荷|E-RTL-PORTS|
|IO-134|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:181|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_x|PTW载荷|E-RTL-PORTS|
|IO-135|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:182|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_w|PTW载荷|E-RTL-PORTS|
|IO-136|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:183|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_r|PTW载荷|E-RTL-PORTS|
|IO-137|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:184|I/2|Generated|io_ptw_resp_bits_s1_entry_level|PTW载荷|E-RTL-PORTS|
|IO-138|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:185|I/1|Generated|io_ptw_resp_bits_s1_entry_v|PTW载荷|E-RTL-PORTS|
|IO-139|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:186|I/41|Generated|io_ptw_resp_bits_s1_entry_ppn|PTW载荷|E-RTL-PORTS|
|IO-140|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:187|I/3|Generated|io_ptw_resp_bits_s1_addr_low|PTW载荷|E-RTL-PORTS|
|IO-141|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:188|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_0|PTW载荷|E-RTL-PORTS|
|IO-142|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:189|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_1|PTW载荷|E-RTL-PORTS|
|IO-143|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:190|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_2|PTW载荷|E-RTL-PORTS|
|IO-144|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:191|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_3|PTW载荷|E-RTL-PORTS|
|IO-145|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:192|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_4|PTW载荷|E-RTL-PORTS|
|IO-146|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:193|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_5|PTW载荷|E-RTL-PORTS|
|IO-147|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:194|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_6|PTW载荷|E-RTL-PORTS|
|IO-148|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:195|I/3|Generated|io_ptw_resp_bits_s1_ppn_low_7|PTW载荷|E-RTL-PORTS|
|IO-149|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:196|I/1|Generated|io_ptw_resp_bits_s1_valididx_0|PTW载荷|E-RTL-PORTS|
|IO-150|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:197|I/1|Generated|io_ptw_resp_bits_s1_valididx_1|PTW载荷|E-RTL-PORTS|
|IO-151|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:198|I/1|Generated|io_ptw_resp_bits_s1_valididx_2|PTW载荷|E-RTL-PORTS|
|IO-152|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:199|I/1|Generated|io_ptw_resp_bits_s1_valididx_3|PTW载荷|E-RTL-PORTS|
|IO-153|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:200|I/1|Generated|io_ptw_resp_bits_s1_valididx_4|PTW载荷|E-RTL-PORTS|
|IO-154|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:201|I/1|Generated|io_ptw_resp_bits_s1_valididx_5|PTW载荷|E-RTL-PORTS|
|IO-155|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:202|I/1|Generated|io_ptw_resp_bits_s1_valididx_6|PTW载荷|E-RTL-PORTS|
|IO-156|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:203|I/1|Generated|io_ptw_resp_bits_s1_valididx_7|PTW载荷|E-RTL-PORTS|
|IO-157|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:204|I/1|Generated|io_ptw_resp_bits_s1_pteidx_0|PTW载荷|E-RTL-PORTS|
|IO-158|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:205|I/1|Generated|io_ptw_resp_bits_s1_pteidx_1|PTW载荷|E-RTL-PORTS|
|IO-159|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:206|I/1|Generated|io_ptw_resp_bits_s1_pteidx_2|PTW载荷|E-RTL-PORTS|
|IO-160|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:207|I/1|Generated|io_ptw_resp_bits_s1_pteidx_3|PTW载荷|E-RTL-PORTS|
|IO-161|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:208|I/1|Generated|io_ptw_resp_bits_s1_pteidx_4|PTW载荷|E-RTL-PORTS|
|IO-162|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:209|I/1|Generated|io_ptw_resp_bits_s1_pteidx_5|PTW载荷|E-RTL-PORTS|
|IO-163|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:210|I/1|Generated|io_ptw_resp_bits_s1_pteidx_6|PTW载荷|E-RTL-PORTS|
|IO-164|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:211|I/1|Generated|io_ptw_resp_bits_s1_pteidx_7|PTW载荷|E-RTL-PORTS|
|IO-165|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:212|I/1|Generated|io_ptw_resp_bits_s1_pf|PTW故障|E-RTL-PORTS|
|IO-166|reply|S1|inputs/PTWFilter_1/PTWFilter_1.sv:213|I/1|Generated|io_ptw_resp_bits_s1_af|PTW故障|E-RTL-PORTS|
|IO-167|reply|S2|inputs/PTWFilter_1/PTWFilter_1.sv:214|I/38|Generated|io_ptw_resp_bits_s2_entry_tag|PTW载荷|E-RTL-PORTS|
|IO-168|reply|S2|inputs/PTWFilter_1/PTWFilter_1.sv:215|I/14|Generated|io_ptw_resp_bits_s2_entry_vmid|PTW载荷|E-RTL-PORTS|
|IO-169|reply|S2|inputs/PTWFilter_1/PTWFilter_1.sv:216|I/1|Generated|io_ptw_resp_bits_s2_entry_n|PTW载荷|E-RTL-PORTS|
|IO-170|reply|S2|inputs/PTWFilter_1/PTWFilter_1.sv:217|I/2|Generated|io_ptw_resp_bits_s2_entry_pbmt|PTW载荷|E-RTL-PORTS|
|IO-171|reply|S2|inputs/PTWFilter_1/PTWFilter_1.sv:218|I/38|Generated|io_ptw_resp_bits_s2_entry_ppn|PTW载荷|E-RTL-PORTS|
|IO-172|reply|S2|inputs/PTWFilter_1/PTWFilter_1.sv:219|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_d|PTW载荷|E-RTL-PORTS|
|IO-173|reply|S2|inputs/PTWFilter_1/PTWFilter_1.sv:220|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_a|PTW载荷|E-RTL-PORTS|
|IO-174|reply|S2|inputs/PTWFilter_1/PTWFilter_1.sv:221|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_x|PTW载荷|E-RTL-PORTS|
|IO-175|reply|S2|inputs/PTWFilter_1/PTWFilter_1.sv:222|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_w|PTW载荷|E-RTL-PORTS|
|IO-176|reply|S2|inputs/PTWFilter_1/PTWFilter_1.sv:223|I/1|Generated|io_ptw_resp_bits_s2_entry_perm_r|PTW载荷|E-RTL-PORTS|
|IO-177|reply|S2|inputs/PTWFilter_1/PTWFilter_1.sv:224|I/2|Generated|io_ptw_resp_bits_s2_entry_level|PTW载荷|E-RTL-PORTS|
|IO-178|reply|S2|inputs/PTWFilter_1/PTWFilter_1.sv:225|I/1|Generated|io_ptw_resp_bits_s2_gpf|PTW故障|E-RTL-PORTS|
|IO-179|reply|S2|inputs/PTWFilter_1/PTWFilter_1.sv:226|I/1|Generated|io_ptw_resp_bits_s2_gaf|PTW故障|E-RTL-PORTS|
|IO-180|hint|A0|inputs/PTWFilter_1/PTWFilter_1.sv:227|O/4|Generated|io_hint_req_0_id|前拍请求|E-RTL-PORTS|
|IO-181|hint|A0|inputs/PTWFilter_1/PTWFilter_1.sv:228|O/1|Generated|io_hint_req_0_full|前拍请求|E-RTL-PORTS|
|IO-182|hint|A1|inputs/PTWFilter_1/PTWFilter_1.sv:229|O/4|Generated|io_hint_req_1_id|前拍请求|E-RTL-PORTS|
|IO-183|hint|A1|inputs/PTWFilter_1/PTWFilter_1.sv:230|O/1|Generated|io_hint_req_1_full|前拍请求|E-RTL-PORTS|
|IO-184|hint|A2|inputs/PTWFilter_1/PTWFilter_1.sv:231|O/4|Generated|io_hint_req_2_id|前拍请求|E-RTL-PORTS|
|IO-185|hint|A2|inputs/PTWFilter_1/PTWFilter_1.sv:232|O/1|Generated|io_hint_req_2_full|前拍请求|E-RTL-PORTS|
|IO-186|hint|普通|inputs/PTWFilter_1/PTWFilter_1.sv:233|O/1|Generated|io_hint_resp_valid|重放有效|E-RTL-PORTS|
|IO-187|hint|普通|inputs/PTWFilter_1/PTWFilter_1.sv:234|O/4|Generated|io_hint_resp_bits_id|重放编号|E-RTL-PORTS|
|IO-188|hint|普通|inputs/PTWFilter_1/PTWFilter_1.sv:235|O/1|Generated|io_hint_resp_bits_replay_all|全部重放|E-RTL-PORTS|
|IO-189|hint|快速|inputs/PTWFilter_1/PTWFilter_1.sv:236|O/1|Generated|io_fastHint_valid|快速有效|E-RTL-PORTS|
|IO-190|hint|快速|inputs/PTWFilter_1/PTWFilter_1.sv:237|O/4|Generated|io_fastHint_bits_id|快速编号|E-RTL-PORTS|

## 附录 B：参数、编码、状态与复位

### 参数与配置

| 参数 ID | 参数 / 派生常量 | 配置值 | 约束或裁剪 | 证据 |
| --- | --- | --- | --- | --- |
| PARAM-01 | 提交路数 / 发射路数 | 9 / 1 | 已展开，未覆盖参数 | E-RTL-PORTS |
| PARAM-02 | 组容量 | 16、8、16 | 固定分区 | E-REL-F23D7B3AF076、E-REL-9E2A73B27029、E-REL-455C26A93278 |
| PARAM-03 | 清空延迟 | 2 拍 | 无复位端 | E-REL-87260C5B30EA |

### 编码、状态与复位

| 状态/编码 ID | 名称或编码 | 进入条件 | 退出条件 | reset 值 / 复位行为 | 证据 |
| --- | --- | --- | --- | --- | --- |
| STATE-01 | 翻译模式 0、1、2、3 | 提交或返回有效 | 该笔有效窗口结束 | 载荷无保证，仅有效时解释，见 P-RETURN | E-REL-F23D7B3AF076 |
| STATE-02 | 组位 0、4、6 | 对应组回填 | 不再命中 | 清占用后全低 | E-RTL-OUT、E-RTL-REG |

## 附录 C：范围、文档控制、证据与版本变更

### 范围与文档控制

| 项目 | 内容 |
| --- | --- |
| 使用模板版本 | v6.0.0 |
| DUT / 顶层模块 | PTWFilter_1 |
| Elaborated RTL 顶层 | PTWFilter_1 |
| 文档状态 | Review |
| RTL/source 基线 | cdca0cf5d5fa68ff6f00e8e3f7a07193199d6652914e50ac99c80c088c68436e |
| 适用配置 | Generic |
| RTL 生成状态 | provided |
| RTL 证据 | outputs/evidence/manifest.json，51fe69cd89f980e807ae0418c7a8092093e5ad4f983bed10111af119be455d30，191 ports |
| Mermaid 图形源码 | 1 |
| 生成日期 | 2026-12-23 |

| 范围或条件 | 裁定 | 理由 / 证据 |
| --- | --- | --- |
| DUT 边界 | included | E-RTL-PORTS；外部 TLB、PTW 不在范围内 |
| 相关模块源码（支撑正文的） | PTWFilterEntry_1、PTWFilterEntry_2、PTWFilterEntry_3、RRArbiterInit_4、DelayN_6 | E-REL-F23D7B3AF076、E-REL-9E2A73B27029、E-REL-455C26A93278、E-REL-D8F71311F879、E-REL-87260C5B30EA |
| 未覆盖验证 | 动态、综合及形式化 | OPEN-RUN |
| 特性门控 | 固定展开 | E-RTL-LINK 仅 A 接提示 |

### 证据与版本变更

| Evidence ID | 类型 | 来源位置 | Commit / 配置 | 支持内容 |
| --- | --- | --- | --- | --- |
| E-RTL-PORTS | RTL | inputs/PTWFilter_1/PTWFilter_1.sv:46-238 | Generic | 顶层声明 |
| E-PP-ALLOC | RTL | outputs/evidence/PTWFilter_1.preprocessed.sv:2103-2115 | Generic | 前路重复与入槽许可 |
| E-PP-ISSUE | RTL | outputs/evidence/PTWFilter_1.preprocessed.sv:7761-7806 | Generic | 选择与握手历史 |
| E-PP-FILL | RTL | outputs/evidence/PTWFilter_1.preprocessed.sv:8502-8579 | Generic | 回填与提示输出 |
| E-PP-DELAY | RTL | outputs/evidence/PTWFilter_1.preprocessed.sv:46-77 | Generic | 清空事件延迟 |
| E-RTL-REG | RTL | outputs/evidence/PTWFilter_1.sv:268-410 | Generic | 返回和提示寄存 |
| E-RTL-LINK | RTL | outputs/evidence/PTWFilter_1.sv:498-673 | Generic | 分组、上下文、快速旁路及清空源 |
| E-RTL-OUT | RTL | outputs/evidence/PTWFilter_1.sv:674-771 | Generic | 目标、回填与提示 |
| E-REL-F23D7B3AF076 | Related source | inputs/PTWFilter_1/PTWFilterEntry_1.sv:119-3301 | 63033f35f14068cea76ddbb9717d7b98592c74fd880321f6df5c79d25d2be5d6 | A 匹配226–341、分配1838–2332、发射2349–2414、提示3277–3301 |
| E-REL-9E2A73B27029 | Related source | inputs/PTWFilter_1/PTWFilterEntry_2.sv:100-1436 | 8dcd4fa28aad7756141923b39f9d1de56ee9fbff42e51ce3eff5d8659d12ee89 | B 分区884–1095、清除1171–1214及回填 |
| E-REL-455C26A93278 | Related source | inputs/PTWFilter_1/PTWFilterEntry_3.sv:100-2861 | 4c06702a7eb6a5f80ed56035b1134d09f05f044b290114721ff7bc2f788765ce | C 分区1618–2100、复位2267–2300及回填 |
| E-REL-D8F71311F879 | Related source | inputs/PTWFilter_1/RRArbiterInit_4.sv:68-123 | 181d3a606b45d68d040d77221043eb26d0fa823b06e02ae87e1f37859dd5c25a | 轮询及反压 |
| E-REL-87260C5B30EA | Related source | inputs/PTWFilter_1/DelayN_6.sv:46-77 | ee6058fa8ad187c5088f0d8c273dcdbcc1cd6b3bd04648e75a99b61f290a3f45 | 两级延迟 |

| 版本变更 ID | 变更类型 | 本次变更 | 影响范围 | 依据 |
| --- | --- | --- | --- | --- |
| CHANGE-01 | Initial | 建立九路请求到回填的检查链 | 全文 | E-RTL-PORTS、E-RTL-LINK、E-RTL-OUT |

## 附录 D：CK 追溯矩阵

### 功能组与 FC

| FC | 所属 FG | 验证目标 | 关联行为 | Testplan 行 |
| --- | --- | --- | --- | --- |
| FC-INPUT | FG-API | 有效输入 | P-ALLOC | 1 |
| FC-SEND | FG-CORE | 分配与发射 | P-ALLOC、P-ISSUE | 2,3 |
| FC-MATCH | FG-CORE | 返回对齐 | P-RETURN | 4 |
| FC-CANCEL | FG-RECOVERY | 取消隔离 | P-CLEAR | 5 |

### CK 追溯

| CK | FC | 检查目标 | Style | 属性状态 | Test Case | Coverage | 签核状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CK-ENV | FC-INPUT | 输入合法 | Assume | Planned | CASE-NORMAL | COV-IN | OPEN |
| CK-SEND | FC-SEND | 发射顺序 | Seq | Planned | CASE-NORMAL | COV-SEND | OPEN |
| CK-WAIT | FC-SEND | 空满等待 | Cover | Planned | CASE-BOUNDARY | COV-WAIT | OPEN |
| CK-FILL | FC-MATCH | 回填与提示 | Seq | Planned | CASE-NORMAL | COV-FILL | OPEN |
| CK-CLEAR | FC-CANCEL | 清空窗口 | Assert | Planned | CASE-RECOVERY | COV-CLEAR | OPEN |

## 附录 E：场景视角 Test Case

### CASE-NORMAL：并发翻译与返回

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| TLB、DUT、PTW | 初始空表，标识已知 | 同键和跨组异键 | 请求提示和目标键 | FC-INPUT、CK-ENV、FC-SEND、CK-SEND |
| PTW、DUT、TLB | 已有有效槽 | 连续返回 | 回填与重放提示 | FC-MATCH、CK-FILL |

**参与者与前置条件**：复位排空，PTW 可接收，TLB 逐拍记录回填。

1. 通道 0、1 提交相同键，4、6 提交不同键，轮换各路与模式。
2. 记录握手，返回精确页、大页及带故障的结果；另组改变实时标识并切换全局位。
3. 比较响应后两拍向量、来源及提示。

**验收标准**：按 P-ALLOC、P-ISSUE、P-RETURN，CK-ENV、CK-SEND、CK-FILL 零差异且 COV-IN、COV-SEND、COV-FILL 达标。

### CASE-BOUNDARY：背压下改选

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| TLB、DUT、PTW | 空表，目标暂停 | 高路连续新键后插低路 | 候选变化及满提示 | FC-SEND、CK-WAIT |

**参与者与前置条件**：PTW 保持未就绪，期间无返回。

1. 采集空表拍，通道 2 连发五个不同键。
2. 通道 0 再提交新键，记录等待期间候选与提示，最后恢复许可核查存活集合。

**验收标准**：按 P-ALLOC、P-ISSUE，CK-WAIT 在无握手时完成 COV-WAIT 四箱采样，额外键不出现在存活集合。

### CASE-RECOVERY：在途清空

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| 控制端、DUT、PTW | 待发与已发并存 | 变更、栅栏或复位 | 旧请求消失，可再次提交 | FC-CANCEL、CK-CLEAR |

**参与者与前置条件**：控制端逐项触发，PTW 可控制返回时点。

1. 分别注入单次、连续事件及异步复位。
2. 令返回与清空重叠，核对沿前可见结果及沿后取消集合。
3. 排空旧返回后提交独立新键并恢复许可。

**验收标准**：按 P-CLEAR，CK-CLEAR 所有窗口一致，新键可发射，COV-CLEAR 各类历史齐全。

<!-- rtl2spec: {"config": "Generic", "date": "2026-12-23", "generation_status": "provided", "module": "PTWFilter_1", "rtl_sha256": "51fe69cd89f980e807ae0418c7a8092093e5ad4f983bed10111af119be455d30", "source_baseline": "cdca0cf5d5fa68ff6f00e8e3f7a07193199d6652914e50ac99c80c088c68436e", "template_version": "v6.0.0"} -->

## 当前 RTL 端口核对表

| 引脚 | 方向 | 位宽 |
|---|---|---:|
| `clock` | input | 1 |
| `reset` | input | 1 |
| `io_sfence_valid` | input | 1 |
| `io_csr_satp_asid` | input | 16 |
| `io_csr_satp_changed` | input | 1 |
| `io_csr_vsatp_asid` | input | 16 |
| `io_csr_vsatp_changed` | input | 1 |
| `io_csr_hgatp_vmid` | input | 16 |
| `io_csr_hgatp_changed` | input | 1 |
| `io_csr_priv_virtChanged` | input | 1 |
| `io_tlb_req_0_valid` | input | 1 |
| `io_tlb_req_0_bits_vpn` | input | 38 |
| `io_tlb_req_0_bits_s2xlate` | input | 2 |
| `io_tlb_req_0_bits_getGpa` | input | 1 |
| `io_tlb_req_0_bits_fromHwPrefetch` | input | 1 |
| `io_tlb_req_1_valid` | input | 1 |
| `io_tlb_req_1_bits_vpn` | input | 38 |
| `io_tlb_req_1_bits_s2xlate` | input | 2 |
| `io_tlb_req_1_bits_getGpa` | input | 1 |
| `io_tlb_req_1_bits_fromHwPrefetch` | input | 1 |
| `io_tlb_req_2_valid` | input | 1 |
| `io_tlb_req_2_bits_vpn` | input | 38 |
| `io_tlb_req_2_bits_s2xlate` | input | 2 |
| `io_tlb_req_2_bits_getGpa` | input | 1 |
| `io_tlb_req_2_bits_fromHwPrefetch` | input | 1 |
| `io_tlb_req_3_valid` | input | 1 |
| `io_tlb_req_3_bits_vpn` | input | 38 |
| `io_tlb_req_3_bits_s2xlate` | input | 2 |
| `io_tlb_req_3_bits_getGpa` | input | 1 |
| `io_tlb_req_3_bits_fromHwPrefetch` | input | 1 |
| `io_tlb_req_4_valid` | input | 1 |
| `io_tlb_req_4_bits_vpn` | input | 38 |
| `io_tlb_req_4_bits_s2xlate` | input | 2 |
| `io_tlb_req_4_bits_getGpa` | input | 1 |
| `io_tlb_req_4_bits_fromHwPrefetch` | input | 1 |
| `io_tlb_req_5_valid` | input | 1 |
| `io_tlb_req_5_bits_vpn` | input | 38 |
| `io_tlb_req_5_bits_s2xlate` | input | 2 |
| `io_tlb_req_5_bits_getGpa` | input | 1 |
| `io_tlb_req_5_bits_fromHwPrefetch` | input | 1 |
| `io_tlb_req_6_valid` | input | 1 |
| `io_tlb_req_6_bits_vpn` | input | 38 |
| `io_tlb_req_6_bits_s2xlate` | input | 2 |
| `io_tlb_req_6_bits_getGpa` | input | 1 |
| `io_tlb_req_6_bits_fromHwPrefetch` | input | 1 |
| `io_tlb_req_7_valid` | input | 1 |
| `io_tlb_req_7_bits_vpn` | input | 38 |
| `io_tlb_req_7_bits_s2xlate` | input | 2 |
| `io_tlb_req_7_bits_getGpa` | input | 1 |
| `io_tlb_req_7_bits_fromHwPrefetch` | input | 1 |
| `io_tlb_req_8_valid` | input | 1 |
| `io_tlb_req_8_bits_vpn` | input | 38 |
| `io_tlb_req_8_bits_s2xlate` | input | 2 |
| `io_tlb_req_8_bits_getGpa` | input | 1 |
| `io_tlb_req_8_bits_fromHwPrefetch` | input | 1 |
| `io_tlb_resp_valid` | output | 1 |
| `io_tlb_resp_bits_data_s2xlate` | output | 2 |
| `io_tlb_resp_bits_data_s1_entry_tag` | output | 35 |
| `io_tlb_resp_bits_data_s1_entry_asid` | output | 16 |
| `io_tlb_resp_bits_data_s1_entry_vmid` | output | 14 |
| `io_tlb_resp_bits_data_s1_entry_n` | output | 1 |
| `io_tlb_resp_bits_data_s1_entry_pbmt` | output | 2 |
| `io_tlb_resp_bits_data_s1_entry_perm_d` | output | 1 |
| `io_tlb_resp_bits_data_s1_entry_perm_a` | output | 1 |
| `io_tlb_resp_bits_data_s1_entry_perm_g` | output | 1 |
| `io_tlb_resp_bits_data_s1_entry_perm_u` | output | 1 |
| `io_tlb_resp_bits_data_s1_entry_perm_x` | output | 1 |
| `io_tlb_resp_bits_data_s1_entry_perm_w` | output | 1 |
| `io_tlb_resp_bits_data_s1_entry_perm_r` | output | 1 |
| `io_tlb_resp_bits_data_s1_entry_level` | output | 2 |
| `io_tlb_resp_bits_data_s1_entry_v` | output | 1 |
| `io_tlb_resp_bits_data_s1_entry_ppn` | output | 41 |
| `io_tlb_resp_bits_data_s1_addr_low` | output | 3 |
| `io_tlb_resp_bits_data_s1_ppn_low_0` | output | 3 |
| `io_tlb_resp_bits_data_s1_ppn_low_1` | output | 3 |
| `io_tlb_resp_bits_data_s1_ppn_low_2` | output | 3 |
| `io_tlb_resp_bits_data_s1_ppn_low_3` | output | 3 |
| `io_tlb_resp_bits_data_s1_ppn_low_4` | output | 3 |
| `io_tlb_resp_bits_data_s1_ppn_low_5` | output | 3 |
| `io_tlb_resp_bits_data_s1_ppn_low_6` | output | 3 |
| `io_tlb_resp_bits_data_s1_ppn_low_7` | output | 3 |
| `io_tlb_resp_bits_data_s1_valididx_0` | output | 1 |
| `io_tlb_resp_bits_data_s1_valididx_1` | output | 1 |
| `io_tlb_resp_bits_data_s1_valididx_2` | output | 1 |
| `io_tlb_resp_bits_data_s1_valididx_3` | output | 1 |
| `io_tlb_resp_bits_data_s1_valididx_4` | output | 1 |
| `io_tlb_resp_bits_data_s1_valididx_5` | output | 1 |
| `io_tlb_resp_bits_data_s1_valididx_6` | output | 1 |
| `io_tlb_resp_bits_data_s1_valididx_7` | output | 1 |
| `io_tlb_resp_bits_data_s1_pteidx_0` | output | 1 |
| `io_tlb_resp_bits_data_s1_pteidx_1` | output | 1 |
| `io_tlb_resp_bits_data_s1_pteidx_2` | output | 1 |
| `io_tlb_resp_bits_data_s1_pteidx_3` | output | 1 |
| `io_tlb_resp_bits_data_s1_pteidx_4` | output | 1 |
| `io_tlb_resp_bits_data_s1_pteidx_5` | output | 1 |
| `io_tlb_resp_bits_data_s1_pteidx_6` | output | 1 |
| `io_tlb_resp_bits_data_s1_pteidx_7` | output | 1 |
| `io_tlb_resp_bits_data_s1_pf` | output | 1 |
| `io_tlb_resp_bits_data_s1_af` | output | 1 |
| `io_tlb_resp_bits_data_s2_entry_tag` | output | 38 |
| `io_tlb_resp_bits_data_s2_entry_vmid` | output | 14 |
| `io_tlb_resp_bits_data_s2_entry_n` | output | 1 |
| `io_tlb_resp_bits_data_s2_entry_pbmt` | output | 2 |
| `io_tlb_resp_bits_data_s2_entry_ppn` | output | 38 |
| `io_tlb_resp_bits_data_s2_entry_perm_d` | output | 1 |
| `io_tlb_resp_bits_data_s2_entry_perm_a` | output | 1 |
| `io_tlb_resp_bits_data_s2_entry_perm_x` | output | 1 |
| `io_tlb_resp_bits_data_s2_entry_perm_w` | output | 1 |
| `io_tlb_resp_bits_data_s2_entry_perm_r` | output | 1 |
| `io_tlb_resp_bits_data_s2_entry_level` | output | 2 |
| `io_tlb_resp_bits_data_s2_gpf` | output | 1 |
| `io_tlb_resp_bits_data_s2_gaf` | output | 1 |
| `io_tlb_resp_bits_data_fromHwPrefetch` | output | 1 |
| `io_tlb_resp_bits_vector_0` | output | 1 |
| `io_tlb_resp_bits_vector_4` | output | 1 |
| `io_tlb_resp_bits_vector_6` | output | 1 |
| `io_tlb_resp_bits_getGpa_0` | output | 1 |
| `io_tlb_resp_bits_getGpa_4` | output | 1 |
| `io_tlb_resp_bits_getGpa_6` | output | 1 |
| `io_ptw_req_0_ready` | input | 1 |
| `io_ptw_req_0_valid` | output | 1 |
| `io_ptw_req_0_bits_vpn` | output | 38 |
| `io_ptw_req_0_bits_s2xlate` | output | 2 |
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
| `io_hint_req_0_id` | output | 4 |
| `io_hint_req_0_full` | output | 1 |
| `io_hint_req_1_id` | output | 4 |
| `io_hint_req_1_full` | output | 1 |
| `io_hint_req_2_id` | output | 4 |
| `io_hint_req_2_full` | output | 1 |
| `io_hint_resp_valid` | output | 1 |
| `io_hint_resp_bits_id` | output | 4 |
| `io_hint_resp_bits_replay_all` | output | 1 |
| `io_fastHint_valid` | output | 1 |
| `io_fastHint_bits_id` | output | 4 |
