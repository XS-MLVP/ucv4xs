# PTWFilterEntry_1 设计规格

基线 `public-9b0eeb0a5`，DefaultConfig，单核。真实顶层 `PTWFilterEntry_1`。RTL 文件 `PTWFilterEntry_1.sv`，SHA-256 为 `63033f35f14068cea76ddbb9717d7b98592c74fd880321f6df5c79d25d2be5d6`。

| 参考规格 | 输入文件 SHA-256 |
|---|---|
| `PTWFilterEntry_design_document_zh.md` | `3981c58a235cce65a9ac3937da9ea1e52c7404b2c2d74cd7ae47c444b70f52fa` |

> 模板结构版本：v6.0.0

## 文档摘要

**模块职责**

在 TLB 与页表遍历器 PTW 之间合并重复请求，保存待匹配的页号与来源信息，串行发出查询，并将返回的匹配结果转换为条目提示。模块不产生物理地址，也不执行重放。

**输入与生产者**

- TLB 通过 `Ingress` 提交四路请求，控制侧通过 `Context` 和 `Control` 提供地址空间与恢复信号。
- PTW 在 `Issue` 给出接收能力，通过 `Reply`、`Early` 提供普通与快速响应。

**输出与消费者**

- PTW 接收 `Issue` 上的页号和翻译模式。
- TLB 侧通过 `Ticket` 查询分配提示，通过 `Result`、`Notice` 观察回填与快速提示。

**关键概念**

- **重复键**：38 位 VPN 和 2 位翻译模式同时相等；来源属性不参与去重。
- **占用**：从成功分配到匹配释放或取消，包含已送达 PTW 的记录。

**关键延迟与容量**

- 典型时延：新记录最快下一拍发出；普通命中当拍可见，快速提示延迟一拍。目标等待及响应时延无确定上限。
- 吞吐与容量：四组各四项，每拍最多新增四项，PTW 最多接受一项，一次普通响应可释放多项。

**验证范围**

计划检查分组容量、重复与旁路、背压重选、页粒度和上下文、提示时序与取消。未执行动态验证和证明。

**开放项**

OPEN-ENV 涉及对端采样及旧响应隔离，OPEN-RUN 涉及可执行验证工件。

## 设计概览

### 职责与边界

P-ALLOC 决定新记录和提示编号，P-ISSUE 根据尚未被目标接受的记录发出请求。P-RETURN 独立比较返回内容，P-FAST 提前提示，P-CLEAR 定义取消范围。外部负责响应合法性、消费和重试；本模块没有响应确认、异常码或超时端口。

### 事务模型

1. **产生**：每路 valid 标识本拍候选，环境在采样沿提供确定载荷。没有入口 ready，连续有效逐拍评估。
2. **接受**：入口新增以去重、普通响应抑制和本组空位检查通过且未复位或冲刷的上升沿为准。重复只关联已有编号；未获分配者没有独立等待缓冲。
3. **处理**：已保存记录参与优先选择。目标仅在 Issue 的 valid 与 ready 同高的上升沿接受；等待时保留未取消记录，输出选择可变。接受只移出待发集合。
4. **完成**：Reply 有效即参与当拍消费，无响应 FIFO；Result 命中提示供对端当拍采样，不等外部确认就释放。Notice 不构成完成。原请求者实际消费不可观测。
5. **取消与恢复**：异步复位清除占用及提示历史；冲刷沿使全部占用失效。二者均不负责撤销外部已接收的查询。释放后按空表重新接受。

### 数据与控制通路

| 逻辑接口 | 生产者 / 消费者 | 方向 | 事务阶段 | 有效与背压约束 |
| --- | --- | --- | --- | --- |
| `Control` | 时钟及恢复控制 / DUT | 输入 | 采样与取消 | 上升沿时钟，高有效异步复位，同步冲刷 |
| `Context` | CSR / DUT | 输入 | 响应比较 | 实时 ASID 与 VMID，无握手 |
| `Ingress` | TLB / DUT | 输入 | 产生 | 四路独立 valid，无 ready |
| `Ticket` | DUT / TLB | 输出 | 入口提示 | 仅路 0 至 2，组合编号与满提示 |
| `Issue` | DUT / PTW | 输出及反向输入 | 目标接受 | valid 与 ready 同拍；等待可重选 |
| `Reply` | PTW / DUT | 输入 | 普通响应 | valid 当拍比较，不可背压 |
| `Result` | DUT / TLB | 输出 | 回填与重放提示 | 以回填有效限定属性，无 ready |
| `Early` | 快速返回侧 / DUT | 输入 | 预提示 | valid 时采样，无 ready |
| `Notice` | DUT / TLB | 输出 | 预提示消费 | 延迟一拍，有效时读取编号 |

Ingress 经分组存储后才到 Issue。Reply 同时比较存量和新候选，前者决定 Result，后者抑制写入。Early 只查存量；控制侧可丢弃占用。未匹配响应没有错误回报。

### 关键资源与冲突

| 资源 | 类型 / 容量 | 写入 / 产生 | 读取 / 消费 | 冲突 / 优先级 | 观测点 |
| --- | --- | --- | --- | --- | --- |
| 请求记录 | 16 项寄存存储，每项键 40 位及两位属性 | 各路本组最低空位 | 全表去重、发出与响应匹配 | 同拍同键靠前路优先，冲刷覆盖新增 | Ticket、Issue、Result |
| 发送历史 | 每项一位 | 目标接受标记，新分配重置 | 排除已发项 | 低编号优先，不保证公平 | Issue |
| 快速比较结果 | 16 位掩码及有效位 | Early 有效采样 | 次拍提示 | 当前冲刷也屏蔽输出 | Notice |

### 时序与状态

以相邻上升沿间为一拍，组合输出按沿前稳定值判读。空表时目标、回填和快速提示均无效；无效载荷不保证清零。复位释放后首沿可以新增，沿后才能参与发出。请求编号是可复用槽号，不表示先后次序。普通返回与目标接受可同拍，冲刷当拍仍须单独观察这两个事件。

```mermaid
flowchart LR
    T[TLB] -->|Ingress| A[分组去重]
    A -->|Ticket| T
    A --> B[16 项记录]
    B --> S[最低编号选择]
    S -->|Issue| W[PTW]
    W -->|Reply| M[页粒度匹配]
    C[Context] --> M
    B --> M
    M -->|抑制新增| A
    M -->|释放| B
    M -->|Result| T
    W -->|Early| F[精确比较并寄存]
    B --> F
    F -->|Notice| T
    R[Control] -.-> B
    R -.-> F
```

## 功能行为

### P-ALLOC：分组分配与重复关联

**激励条件**：Ingress 第 i 路有效，使用本拍沿前的占用和 Reply。Ticket 是组合提示，不是接受握手。

**处理过程**：查全部有效记录的重复键；若同拍有同键的较低编号有效路，沿用其编号与容量判断，递归到最早一路，即使该路已满也不改投其他组。否则已有键取最低匹配编号；无重复、无 P-RETURN 所述有效响应覆盖且本组有空才新增，选 4i 至 4i+3 中最低空位。保存 VPN、模式、取 GPA 请求位和硬件预取来源，重复不更新属性。

**输出与状态结果**：Ticket 给出所选编号；无新分配且无旧匹配时默认编号零。full 等于所用组无空位或有效响应覆盖候选，不按本路 valid 门控，已有匹配也可能报满。第 3 路无外显 Ticket。新增占用一项并清除其已发历史。

**时延与顺序**：组合提示、上升沿写入，四路不同键可并行。普通响应直接抑制同拍候选，不把候选直送目标；同拍释放的旧槽下一拍才可分配。

**边界与恢复**：组满时其他组空闲也不能借位；入口无效不新增。冲刷或复位使新增不成为有效记录，载荷写入本身无复位门控。未接受请求的重试依赖环境。

**配置裁剪**：四组固定；CSR 不随记录保存，仅通过普通响应比较影响抑制。无动态扩容开关。

**证据**：E-ALLOC、E-WRITE、E-UPDATE、E-OUT、E-MATCH。

### P-ISSUE：目标接受与背压重选

**激励条件**：存在仍占用且自最近分配以来未被目标接受的记录。

**处理过程**：每拍重新选择最低槽号，读出保存的 VPN 与模式。目标 ready 不参与有效性生成。

**输出与状态结果**：Issue 有候选即 valid；仅 valid 且 ready 时标记所选项已发，保留占用等待返回。无候选时 valid 为零，索引默认零，载荷不可用。

**时延与顺序**：每拍最多接受一项；等待时不因背压修改记录。若候选集合不变则载荷保持；若低号新增或原项被释放，可替换或撤销输出，无锁定和 FIFO 顺序保证。

**边界与恢复**：已发项不重复发出。普通响应可以清除未发项；与接受同沿时该项不再占用。冲刷未组合屏蔽 Issue，复位清空候选。持续低号竞争下无等待上界。

**配置裁剪**：固定单出口，实时 Context 不改变已存请求载荷，不能用 ready 低代替取消。

**证据**：E-ISSUE、E-UPDATE、E-OUT。

### P-RETURN：普通响应覆盖与回填

**激励条件**：Reply 有效时，分别检查所有有效存量和入口候选，要求模式相等，不要求已发。比较使用当拍 Context。

**处理过程**：下表定义比较地址、有效层级 L、低位放宽标志 N 与上下文门限。A 为一级 tag 拼接三位地址低位，B 为二级 tag；一级、二级层级和 n 位分别记作 L1、L2 和 N1、N2。响应的 14 位 VMID 补两个高零再比较 16 位当前值。

| 模式 | 地址 | L | N | 上下文条件 |
| --- | --- | --- | --- | --- |
| 0 | A | L1 | N1 | 一级 ASID 等于普通 ASID 或一级全局位有效 |
| 1 | A | L1 | N1 | 一级 VMID 相符，且（一级 ASID 等于虚拟 ASID 或一级全局位有效） |
| 2 | B | L2 | N2 | 二级 VMID 相符 |
| 3 | A | 两级较小值 | N1 且 L2 非零，或 N2 且 L1 非零，或两者 n 均置位 | 与模式 1 相同，VMID 必须匹配 |

L 为 1、2、3 时分别比较 VPN 从位 37 到位 9、18、27 的前缀。L 为 0 且 N 置位时比较到位 4；否则模式 0 比较到位 3 并要求 VPN 低三位选中的 valididx 置位，其余模式比较完整 38 位。全局位从不豁免 VMID。

**输出与状态结果**：有效响应命中至少一项时 Result 的回填与普通提示同时有效，编号取最低命中项，属性取该项，命中数至少二则提示全部重放。所有命中项一并释放。只有入口被覆盖时抑制新增，不单独回填。

**时延与顺序**：无响应存储或 ready，当拍组合给出结果，沿上释放，不等待消费者确认。返回顺序不依赖发出顺序。

**边界与恢复**：无匹配时编号退回零；两项属性只与响应 valid 相与，因此有效但未命中时可读出槽零旧值。编号和重放位不由响应 valid 单独屏蔽，消费须看提示有效。无效响应不释放；冲刷同拍仍可见旧命中，沿后全部取消。

**配置裁剪**：地址空间实时比较，切换 CSR 可改变同一返回的命中；模式 2 忽略一级字段，模式 0 不检查 VMID。无独立响应禁用开关。

**证据**：E-MATCH、E-ALLOC、E-COUNT、E-UPDATE、E-OUT。

### P-FAST：快速返回的延迟提示

**激励条件**：Early 有效且存在沿前有效记录，允许已发或未发。

**处理过程**：模式 2 采用二级 tag，其余采用一级 tag 拼三位地址低位。对模式和完整 VPN 作精确相等比较，寄存命中掩码；无效拍不更新掩码但清除对应提示资格。

**输出与状态结果**：Notice 有效要求前拍 Early 有效且未冲刷、掩码非空、本拍未冲刷且期间未复位。编号为命中槽号逐位或，单命中时就是该槽号。此路径不释放、不标记已发、不抑制入口。

**时延与顺序**：固定一拍，无背压，可连续采样。只看采样时的记录，不复查输出时占用；同沿普通释放仍可在次拍看到提示。

**边界与恢复**：同沿新分配不参与首次比较；空匹配无提示，历史编号不可单独消费。复位清空历史，冲刷屏蔽当前并阻止本拍样本产生下拍提示。

**配置裁剪**：不使用 CSR、页层级或全局豁免；Early 无效时不会推送旧命中。

**证据**：E-FAST、E-UPDATE、E-OUT。

### P-CLEAR：复位和冲刷的可见边界

**激励条件**：Control 高有效复位异步到达，或在正常时钟上升沿采到冲刷。

**处理过程**：复位优先，清除全部占用、已发历史及快速掩码和有效历史。冲刷对所有占用清零优先于分配，不统一清除发送历史或载荷，重用时以新写入为准。

**输出与状态结果**：复位生效后 Issue、Result 回填和普通提示、Notice 均无效；不保证 Ticket、属性和无效载荷全零。冲刷立即屏蔽 Notice，其他组合接口仍按沿前记录判读。

**时延与顺序**：异步清除不等时钟，冲刷清表在沿后生效。解除后首个无冲刷沿允许分配，不恢复被取消记录。

**边界与恢复**：冲刷同拍目标可能接受旧请求，普通响应也可能提示回填；沿后无存活项。不存在代际标识，迟到返回若与新项同键仍按普通规则比较，隔离责任见 OPEN-ENV。

**配置裁剪**：复位与冲刷不受翻译模式控制；无载荷初始化保证，消费者必须按有效位采样。

**证据**：E-UPDATE、E-WRITE、E-OUT、E-ISSUE。

## 验证策略与 Testplan

### 验证策略

用逐拍参考表记录槽号、请求内容和接受历史，在同一沿先比较组合接口，再提交释放及写入。用断言检查局部时序，用交叉覆盖找出并发遗漏。

**优先级原则**

- P0：丢请求、重复发出、错误释放与恢复污染。
- P1：快速提示错拍与资源边界。
- P2：提示无效期间的诊断观测，不用无效载荷判错。

### 验证架构与采样点

| 组件 | 责任 | 输入 / 输出 | 采样点或工件 |
| --- | --- | --- | --- |
| stimulus | 构造同键、页边界和取消竞争 | Ingress、Reply、Early、Control、Context | 沿前输入向量 |
| monitor | 分离入口、目标和返回事件 | Ticket、Issue、Result、Notice | 上升沿快照及异步复位时间戳 |
| checker | 独立维护分组表并比较 | 快照与预期事务 | 逐周期差异日志 |
| formal harness | 约束有效输入并建立历史 | 全部逻辑接口 | 属性清单及反例轨迹 |

### 功能分组

`<FG-API>`

- FC-INPUT：输入采样与分配。

`<FG-CORE>`

- FC-SEND：发送选择与等待。
- FC-HIT：普通匹配及快速提示。

`<FG-RECOVERY>`

- FC-CLEAR：取消隔离。

### Testplan

| 优先级 | FC | CK | Style | 关联行为 | 检查机制 | 激励 / 前置条件 | 可观察结果 | Coverage / 场景 | 关闭标准 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | FC-INPUT | CK-ENV | Assume | P-ALLOC | 输入检查器 | 解除复位后各路有效 | 采样沿有效键及来源已知 | COV-ALLOC / CASE-NORMAL | 有效向量零未知 |
| P0 | FC-INPUT | CK-ALLOC | Seq | P-ALLOC | Scoreboard | 四路并发、同键异属性、组满同拍释放、响应覆盖 | Ticket 编号和满位、后续发出数及返回属性符合模型 | COV-ALLOC / CASE-NORMAL | 各路分配及抑制零差异 |
| P0 | FC-SEND | CK-ISSUE | Seq | P-ISSUE | Scoreboard | 高号等待时插入低号再拉高 ready | Issue 重选，握手后不重复，未返回仍占位 | COV-SEND / CASE-BOUNDARY | 所有选择与接受日志一致 |
| P1 | FC-SEND | CK-WAIT | Cover | P-ISSUE | Coverage | 空表、全部已发或目标背压 | 分别观察无候选和有效等待 | COV-SEND / CASE-BOUNDARY | 空选与连续等待均命中 |
| P0 | FC-HIT | CK-RETURN | Seq | P-RETURN | 页掩码参考模型 | 改变 Context、模式、层级、低位与有效索引，包含未发项 | Result 有效、首编号、属性、重放及后续释放一致 | COV-HIT / CASE-NORMAL | 命中集合及提示零差异 |
| P1 | FC-HIT | CK-FAST | Seq | P-FAST | 延迟断言 | Early 精确或差一位，叠加普通命中或冲刷 | 次拍 Notice 资格与编号对应采样历史 | COV-FAST / CASE-RECOVERY | 每个样本时序零差异 |
| P0 | FC-CLEAR | CK-CLEAR | Seq | P-CLEAR | Assertion + scoreboard | 非空时异步复位或冲刷并发接受与返回 | 区分沿前输出、清空与首个新请求 | COV-CLEAR / CASE-RECOVERY | 无旧记录复活且新请求可发 |

### Coverage Summary

| Coverage ID | 目标行为 | 观察事件 | 重要取值 / 分箱 | 依赖 / 交叉 | 非法 / 忽略条件 | 有效性保护 | 关闭标准 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| COV-ALLOC | P-ALLOC | 入口有效采样 | 新增、同拍重复、存量重复、组满、响应覆盖 | 路号与组占用、异属性 | 忽略取消拍 | CK-ENV 与 CK-ALLOC 检查一致 | 各可达箱至少一次 | Planned |
| COV-SEND | P-ISSUE | 无候选拍、valid 且非 ready 拍、握手拍分别采样 | 空表、全已发、等待两拍、重选、接受 | 低号插入与背压 | 忽略复位 | CK-ISSUE 逐拍一致，等待和空选无需握手 | 每箱至少一次 | Planned |
| COV-HIT | P-RETURN | Reply 有效拍 | 零、一、多项；四模式和四层级 | n、全局位、有效索引、上下文切换与已发历史 | 无回填不比较属性 | CK-RETURN 命中集合一致 | 各模式覆盖命中与未命中且出现多项 | Planned |
| COV-FAST | P-FAST | Early 样本及下一拍 | 精确、差一位、冲刷屏蔽、连续命中 | 普通释放与采样同沿 | 忽略历史未知 | CK-FAST 时序一致 | 每箱至少一次 | Planned |
| COV-CLEAR | P-CLEAR | 复位生效或冲刷沿及恢复首拍 | 异步清空、冲刷竞争、重用 | 已发与未发共存 | 忽略无效载荷 | CK-CLEAR 前后快照一致 | 两种取消均覆盖重用 | Planned |

## 形式化属性契约

### 契约边界与执行条件

| 项目 | 约束或定义 | 依据 / 状态 |
| --- | --- | --- |
| 时钟与复位 | 上升沿采样，异步高复位，环境避开沿解除 | E-UPDATE、OPEN-ENV |
| X 态与未知值 | 控制及有效输入已知，无效输出载荷不比较 | E-WRITE、OPEN-ENV |
| 公平性与等待界限 | 不假定 ready 必到，不断言有限拍完成 | E-ISSUE、OPEN-ENV |
| Harness 边界 | 顶层端口与事务历史模型，外部消费不在证明内 | E-RTL-PORTS、OPEN-RUN |

### 属性实现状态

| CK | 类型 | 契约 | 当前实现 | 属性状态 | 签核状态 |
| --- | --- | --- | --- | --- | --- |
| CK-ENV | Assume | P-ALLOC 有效入口确定 | 文字约束 | Planned | OPEN |
| CK-ALLOC | Assert | P-ALLOC 重复不新增 | 参考表契约 | Planned | OPEN |
| CK-ISSUE | Assert | P-ISSUE 只接受最低待发项 | 历史契约 | Planned | OPEN |
| CK-WAIT | Cover | P-ISSUE 等待及空选可达 | 采样契约 | Planned | OPEN |
| CK-RETURN | Assert | P-RETURN 全部命中释放 | 集合契约 | Planned | OPEN |
| CK-FAST | Assert | P-FAST 一拍延迟 | 历史契约 | Planned | OPEN |
| CK-CLEAR | Assert | P-CLEAR 取消优先 | 恢复契约 | Planned | OPEN |

### Assume

CK-ENV 对 P-ALLOC 的 Ingress 有效样本要求键和属性在采样沿确定。以复位建立历史，要求控制、有效返回及相关 Context 在采样窗口确定，不假设跨拍 CSR 恒定或 DUT 输出正确。

### Assert

- CK-ALLOC 对 P-ALLOC：若 Ingress 与旧键或此前有效路相同，则无额外占用，Ticket 按关联规则给出。
- CK-ISSUE 对 P-ISSUE：Issue 有效等价于历史表存在待发项，握手内容等于最低号候选；未握手且未取消或命中时保留该项。
- CK-RETURN 对 P-RETURN：Reply 有效且匹配集合非空时 Result 报首项，重放等价于集合大小大于一，沿后集合内无存活旧项；无冲刷时其余旧项保持。
- CK-FAST 对 P-FAST：有完整前拍历史时 Notice 有效等价于上拍 Early 命中且两拍均无冲刷、期间无复位。
- CK-CLEAR 对 P-CLEAR：Control 复位立即取消全部历史；冲刷沿后无旧项或同沿新增，随后仅新分配可产生 Issue。

### Cover

CK-WAIT 对 P-ISSUE 记录 Issue 空选择与连续两拍 valid 且 ready 低的轨迹，交叉等待时低号插入。COV-SEND 按逐拍比较通过的快照计数，保存可达轨迹，不要求等待期间接受。

## Sign-off 与开放项

### 开放项

| ID | 缺口或问题 | 影响 | 关闭动作与所需证据 | 状态 |
| --- | --- | --- | --- | --- |
| OPEN-ENV | 缺少上下游协议、取消代际及上下文切换约束 | 背压重选兼容性、满时重试、提示消费和迟到响应归属 | 核查集成端采样、清除与排空协议，提供跨冲刷和 CSR 切换波形 | Open |
| OPEN-RUN | 尚无可执行验证结果 | 功能和覆盖无法签核 | 提交测试、综合、断言编译、证明和覆盖报告 | Open |

### 签核状态

| 项目 | 状态 | 依据 |
| --- | --- | --- |
| I/O mapping | Pass | 附录 A 与 E-RTL-PORTS 逐项对照 |
| Testplan | Review | 附录 D 的检查追溯 |
| Formal / assertion | Unrun | OPEN-RUN |
| Regression / coverage | Unrun | OPEN-RUN |
| 当前文档状态 | Review | OPEN-ENV、OPEN-RUN |

## 附录 A：I/O 定义与接口约束

| IO-ID | 正文逻辑接口 | 源字段 / 端口分组 | 定义位置 | 方向 / 位宽 | 配置状态 | 精确 RTL I/O | 协议 / 对端 | 证据 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
|IO-000|Control|时钟|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:47|I/1|Generated|clock|上升沿|E-RTL-PORTS|
|IO-001|Control|复位|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:48|I/1|Generated|reset|异步高有效|E-RTL-PORTS|
|IO-002|Context|普通|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:49|I/16|Generated|io_csr_satp_asid|CSR 实时|E-RTL-PORTS|
|IO-003|Context|虚拟|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:50|I/16|Generated|io_csr_vsatp_asid|CSR 实时|E-RTL-PORTS|
|IO-004|Context|虚机|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:51|I/16|Generated|io_csr_hgatp_vmid|CSR 实时|E-RTL-PORTS|
|IO-005|Ingress|路0|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:52|I/1|Generated|io_tlb_req_0_valid|TLB 有效|E-RTL-PORTS|
|IO-006|Ingress|路0|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:53|I/38|Generated|io_tlb_req_0_bits_vpn|TLB 页号|E-RTL-PORTS|
|IO-007|Ingress|路0|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:54|I/2|Generated|io_tlb_req_0_bits_s2xlate|TLB 模式|E-RTL-PORTS|
|IO-008|Ingress|路0|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:55|I/1|Generated|io_tlb_req_0_bits_getGpa|TLB 取址|E-RTL-PORTS|
|IO-009|Ingress|路0|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:56|I/1|Generated|io_tlb_req_0_bits_fromHwPrefetch|TLB 来源|E-RTL-PORTS|
|IO-010|Ingress|路1|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:57|I/1|Generated|io_tlb_req_1_valid|TLB 有效|E-RTL-PORTS|
|IO-011|Ingress|路1|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:58|I/38|Generated|io_tlb_req_1_bits_vpn|TLB 页号|E-RTL-PORTS|
|IO-012|Ingress|路1|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:59|I/2|Generated|io_tlb_req_1_bits_s2xlate|TLB 模式|E-RTL-PORTS|
|IO-013|Ingress|路1|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:60|I/1|Generated|io_tlb_req_1_bits_getGpa|TLB 取址|E-RTL-PORTS|
|IO-014|Ingress|路1|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:61|I/1|Generated|io_tlb_req_1_bits_fromHwPrefetch|TLB 来源|E-RTL-PORTS|
|IO-015|Ingress|路2|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:62|I/1|Generated|io_tlb_req_2_valid|TLB 有效|E-RTL-PORTS|
|IO-016|Ingress|路2|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:63|I/38|Generated|io_tlb_req_2_bits_vpn|TLB 页号|E-RTL-PORTS|
|IO-017|Ingress|路2|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:64|I/2|Generated|io_tlb_req_2_bits_s2xlate|TLB 模式|E-RTL-PORTS|
|IO-018|Ingress|路2|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:65|I/1|Generated|io_tlb_req_2_bits_getGpa|TLB 取址|E-RTL-PORTS|
|IO-019|Ingress|路2|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:66|I/1|Generated|io_tlb_req_2_bits_fromHwPrefetch|TLB 来源|E-RTL-PORTS|
|IO-020|Ingress|路3|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:67|I/1|Generated|io_tlb_req_3_valid|TLB 有效|E-RTL-PORTS|
|IO-021|Ingress|路3|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:68|I/38|Generated|io_tlb_req_3_bits_vpn|TLB 页号|E-RTL-PORTS|
|IO-022|Ingress|路3|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:69|I/2|Generated|io_tlb_req_3_bits_s2xlate|TLB 模式|E-RTL-PORTS|
|IO-023|Ingress|路3|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:70|I/1|Generated|io_tlb_req_3_bits_getGpa|TLB 取址|E-RTL-PORTS|
|IO-024|Ingress|路3|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:71|I/1|Generated|io_tlb_req_3_bits_fromHwPrefetch|TLB 来源|E-RTL-PORTS|
|IO-025|Issue|接收|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:72|I/1|Generated|io_ptw_req_0_ready|PTW 就绪|E-RTL-PORTS|
|IO-026|Issue|请求|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:73|O/1|Generated|io_ptw_req_0_valid|PTW 请求有效|E-RTL-PORTS|
|IO-027|Issue|请求|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:74|O/38|Generated|io_ptw_req_0_bits_vpn|PTW 握手采样|E-RTL-PORTS|
|IO-028|Issue|请求|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:75|O/2|Generated|io_ptw_req_0_bits_s2xlate|PTW 握手采样|E-RTL-PORTS|
|IO-029|Reply|普通|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:76|I/1|Generated|io_ptw_resp_valid|PTW 返回有效|E-RTL-PORTS|
|IO-030|Reply|普通|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:77|I/2|Generated|io_ptw_resp_bits_s2xlate|PTW 返回模式|E-RTL-PORTS|
|IO-031|Reply|一级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:78|I/35|Generated|io_ptw_resp_bits_s1_entry_tag|PTW 标签|E-RTL-PORTS|
|IO-032|Reply|一级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:79|I/16|Generated|io_ptw_resp_bits_s1_entry_asid|PTW 地址空间|E-RTL-PORTS|
|IO-033|Reply|一级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:80|I/14|Generated|io_ptw_resp_bits_s1_entry_vmid|PTW 虚机|E-RTL-PORTS|
|IO-034|Reply|一级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:81|I/1|Generated|io_ptw_resp_bits_s1_entry_n|PTW 粒度|E-RTL-PORTS|
|IO-035|Reply|一级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:82|I/1|Generated|io_ptw_resp_bits_s1_entry_perm_g|PTW 全局|E-RTL-PORTS|
|IO-036|Reply|一级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:83|I/2|Generated|io_ptw_resp_bits_s1_entry_level|PTW 层级|E-RTL-PORTS|
|IO-037|Reply|一级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:84|I/3|Generated|io_ptw_resp_bits_s1_addr_low|PTW 低位|E-RTL-PORTS|
|IO-038|Reply|一级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:85|I/1|Generated|io_ptw_resp_bits_s1_valididx_0|PTW 索引0|E-RTL-PORTS|
|IO-039|Reply|一级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:86|I/1|Generated|io_ptw_resp_bits_s1_valididx_1|PTW 索引1|E-RTL-PORTS|
|IO-040|Reply|一级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:87|I/1|Generated|io_ptw_resp_bits_s1_valididx_2|PTW 索引2|E-RTL-PORTS|
|IO-041|Reply|一级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:88|I/1|Generated|io_ptw_resp_bits_s1_valididx_3|PTW 索引3|E-RTL-PORTS|
|IO-042|Reply|一级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:89|I/1|Generated|io_ptw_resp_bits_s1_valididx_4|PTW 索引4|E-RTL-PORTS|
|IO-043|Reply|一级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:90|I/1|Generated|io_ptw_resp_bits_s1_valididx_5|PTW 索引5|E-RTL-PORTS|
|IO-044|Reply|一级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:91|I/1|Generated|io_ptw_resp_bits_s1_valididx_6|PTW 索引6|E-RTL-PORTS|
|IO-045|Reply|一级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:92|I/1|Generated|io_ptw_resp_bits_s1_valididx_7|PTW 索引7|E-RTL-PORTS|
|IO-046|Reply|二级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:93|I/38|Generated|io_ptw_resp_bits_s2_entry_tag|PTW 标签|E-RTL-PORTS|
|IO-047|Reply|二级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:94|I/14|Generated|io_ptw_resp_bits_s2_entry_vmid|PTW 虚机|E-RTL-PORTS|
|IO-048|Reply|二级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:95|I/1|Generated|io_ptw_resp_bits_s2_entry_n|PTW 粒度|E-RTL-PORTS|
|IO-049|Reply|二级|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:96|I/2|Generated|io_ptw_resp_bits_s2_entry_level|PTW 层级|E-RTL-PORTS|
|IO-050|Ticket|路0|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:97|O/4|Generated|io_hint_req_0_id|TLB 编号|E-RTL-PORTS|
|IO-051|Ticket|路0|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:98|O/1|Generated|io_hint_req_0_full|TLB 满提示|E-RTL-PORTS|
|IO-052|Ticket|路1|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:99|O/4|Generated|io_hint_req_1_id|TLB 编号|E-RTL-PORTS|
|IO-053|Ticket|路1|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:100|O/1|Generated|io_hint_req_1_full|TLB 满提示|E-RTL-PORTS|
|IO-054|Ticket|路2|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:101|O/4|Generated|io_hint_req_2_id|TLB 编号|E-RTL-PORTS|
|IO-055|Ticket|路2|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:102|O/1|Generated|io_hint_req_2_full|TLB 满提示|E-RTL-PORTS|
|IO-056|Result|普通提示|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:103|O/1|Generated|io_hint_resp_valid|TLB 提示有效|E-RTL-PORTS|
|IO-057|Result|普通提示|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:104|O/4|Generated|io_hint_resp_bits_id|TLB 首项|E-RTL-PORTS|
|IO-058|Result|普通提示|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:105|O/1|Generated|io_hint_resp_bits_replay_all|TLB 全重放|E-RTL-PORTS|
|IO-059|Notice|快速提示|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:106|O/1|Generated|io_fastHint_valid|TLB 提示有效|E-RTL-PORTS|
|IO-060|Notice|快速提示|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:107|O/4|Generated|io_fastHint_bits_id|TLB 快速编号|E-RTL-PORTS|
|IO-061|Control|冲刷|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:108|I/1|Generated|io_flush|沿上清表|E-RTL-PORTS|
|IO-062|Result|回填|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:109|O/1|Generated|io_refill|TLB 回填有效|E-RTL-PORTS|
|IO-063|Result|回填|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:110|O/1|Generated|io_getGpa|TLB 回填时读取|E-RTL-PORTS|
|IO-064|Result|回填|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:111|O/1|Generated|io_fromHwPrefetch|TLB 回填时读取|E-RTL-PORTS|
|IO-065|Early|快速|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:112|I/1|Generated|io_fastResp_valid|快速返回有效|E-RTL-PORTS|
|IO-066|Early|快速|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:113|I/2|Generated|io_fastResp_bits_s2xlate|快速模式|E-RTL-PORTS|
|IO-067|Early|快速|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:114|I/35|Generated|io_fastResp_bits_s1_entry_tag|一级标签|E-RTL-PORTS|
|IO-068|Early|快速|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:115|I/3|Generated|io_fastResp_bits_s1_addr_low|一级低位|E-RTL-PORTS|
|IO-069|Early|快速|inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:116|I/38|Generated|io_fastResp_bits_s2_entry_tag|二级标签|E-RTL-PORTS|

只有 Issue 有反向 ready；PTW 应以握手拍的载荷为准。四路 Ingress 与两类返回均按各自 valid 采样，提示不能背压。

## 附录 B：参数、编码、状态与复位

### 参数与配置

| 参数 ID | 参数 / 派生常量 | 配置值 | 约束或裁剪 | 证据 |
| --- | --- | --- | --- | --- |
| PARAM-01 | 分组数及组深 | 4 × 4 | 固定展开，编号 0 至 15 | E-ALLOC |
| PARAM-02 | 请求宽度 | VPN 38、模式 2、属性 2 | 仅键送 PTW，入口提示三路 | E-RTL-PORTS |
| PARAM-03 | 顶层覆盖 | 无 | 单一编译文件，无额外宏和包含目录 | E-REL-CED2DBF14A6F、E-REL-832CBF7E45A0 |

### 编码、状态与复位

| 状态/编码 ID | 名称或编码 | 进入条件 | 退出条件 | reset 值 / 复位行为 | 证据 |
| --- | --- | --- | --- | --- | --- |
| STATE-01 | s2xlate 0、1、2、3 | 有效事务携带 | 该次采样结束 | 输入不受复位赋值，输出模式随请求有效 | E-MATCH、E-OUT |
| STATE-02 | replay_all 为 1 | 有效提示且多项命中 | 本拍提示结束 | 清空后无匹配，提示无效 | E-COUNT、E-UPDATE、E-OUT |

## 附录 C：范围、文档控制、证据与版本变更

### 范围与文档控制

| 项目 | 内容 |
| --- | --- |
| 使用模板版本 | v6.0.0 |
| DUT / 顶层模块 | PTWFilterEntry_1 |
| Elaborated RTL 顶层 | PTWFilterEntry_1 |
| 文档状态 | Review |
| RTL/source 基线 | 62020016a118086595a9e53171423b354fa3269b2169f3d1fe0fe6ac02bf5def |
| 适用配置 | Generic |
| RTL 生成状态 | provided |
| RTL 证据 | outputs/evidence/manifest.json，63033f35f14068cea76ddbb9717d7b98592c74fd880321f6df5c79d25d2be5d6，70 ports |
| Mermaid 图形源码 | 1 |
| 生成日期 | 2026-12-23 |

| 范围或条件 | 裁定 | 理由 / 证据 |
| --- | --- | --- |
| DUT 边界 | included | E-RTL-PORTS 顶层端口及内部记录 |
| 相关模块源码（支撑正文的） | 无其他行为模块，仅配置和文件清单 | E-REL-CED2DBF14A6F、E-REL-832CBF7E45A0 |
| 未覆盖验证 | 集成与可执行验证 | OPEN-ENV、OPEN-RUN |
| 特性门控 | 固定接口 | E-RTL-PORTS 无第四路入口提示 |

### 证据与版本变更

| Evidence ID | 类型 | 来源位置 | Commit / 配置 | 支持内容 |
| --- | --- | --- | --- | --- |
| E-RTL-PORTS | RTL/ports | inputs/PTWFilterEntry_1/PTWFilterEntry_1.sv:47-116 | Generic | 53 入 17 出 |
| E-MATCH | RTL | outputs/evidence/PTWFilterEntry_1.preprocessed.sv:226-1837 | Generic | 分层比较、首命中与回填 |
| E-ALLOC | RTL | outputs/evidence/PTWFilterEntry_1.preprocessed.sv:1838-2348 | Generic | 分组和跨路重复、末路响应抑制 |
| E-ISSUE | RTL | outputs/evidence/PTWFilterEntry_1.preprocessed.sv:2349-2447 | Generic | 优先选择与载荷 |
| E-COUNT | RTL | outputs/evidence/PTWFilterEntry_1.preprocessed.sv:2448-2508 | Generic | 属性选择源及匹配数 |
| E-FAST | RTL | outputs/evidence/PTWFilterEntry_1.preprocessed.sv:2509-2514 | Generic | 快速地址重构 |
| E-UPDATE | RTL | outputs/evidence/PTWFilterEntry_1.preprocessed.sv:2515-2734 | Generic | 接受、清除及快速历史 |
| E-WRITE | RTL | outputs/evidence/PTWFilterEntry_1.preprocessed.sv:2735-3120 | Generic | 分配载荷写入 |
| E-OUT | RTL | outputs/evidence/PTWFilterEntry_1.preprocessed.sv:3274-3301 | Generic | 顶层组合驱动 |
| E-REL-CED2DBF14A6F | Related source | inputs/PTWFilterEntry_1/rtl2spec.json:1-8 | aa8613bda9ec232477f3904ff256523e84649fbe3fb03c57e56005df3ec1bba7 | 编译配置 |
| E-REL-832CBF7E45A0 | Related source | `../inputs/PTWFilterEntry_1/filelist.f#L1-L1` | 19a3093041b26e62b91abdcf9d0e0b2b6dad462fe123582a599b0c96072dbaac | 文件清单核对 |

| 版本变更 ID | 变更类型 | 本次变更 | 影响范围 | 依据 |
| --- | --- | --- | --- | --- |
| CHANGE-01 | Initial | 建立分配、发出、双返回和取消契约 | 全文 | E-RTL-PORTS、E-UPDATE、E-OUT |

## 附录 D：CK 追溯矩阵

### 功能组与 FC

| FC | 所属 FG | 验证目标 | 关联行为 | Testplan 行 |
| --- | --- | --- | --- | --- |
| FC-INPUT | FG-API | 输入有效性与去重 | P-ALLOC | 1,2 |
| FC-SEND | FG-CORE | 发出及等待 | P-ISSUE | 3,4 |
| FC-HIT | FG-CORE | 返回提示 | P-RETURN、P-FAST | 5,6 |
| FC-CLEAR | FG-RECOVERY | 恢复隔离 | P-CLEAR | 7 |

### CK 追溯

| CK | FC | 检查目标 | Style | 属性状态 | Test Case | Coverage | 签核状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CK-ENV | FC-INPUT | 输入确定 | Assume | Planned | CASE-NORMAL | COV-ALLOC | OPEN |
| CK-ALLOC | FC-INPUT | 去重分配 | Seq | Planned | CASE-NORMAL | COV-ALLOC | OPEN |
| CK-ISSUE | FC-SEND | 目标接受 | Seq | Planned | CASE-BOUNDARY | COV-SEND | OPEN |
| CK-WAIT | FC-SEND | 等待可达 | Cover | Planned | CASE-BOUNDARY | COV-SEND | OPEN |
| CK-RETURN | FC-HIT | 回填匹配 | Seq | Planned | CASE-NORMAL | COV-HIT | OPEN |
| CK-FAST | FC-HIT | 延迟提示 | Seq | Planned | CASE-RECOVERY | COV-FAST | OPEN |
| CK-CLEAR | FC-CLEAR | 清空重用 | Seq | Planned | CASE-RECOVERY | COV-CLEAR | OPEN |

## 附录 E：场景视角 Test Case

### CASE-NORMAL：合并与普通回填

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| TLB、DUT | 空表起步 | 同键异属性和不同键并发 | Ticket 与分配历史相符 | FC-INPUT、CK-ENV、CK-ALLOC |
| PTW、DUT、TLB | 存量包含相邻页 | 普通响应及 Context 变化 | Result 首编号和重放准确 | FC-HIT、CK-RETURN |

**参与者与前置条件**：TLB 提供确定向量，PTW 可控制返回时机。

1. 四路同时提交不同键，再以两路同键重复，记录首次属性。
2. 填满一组，同拍返回一个旧键并提交新键，下一拍重试；另测响应覆盖新候选。
3. 在四种模式下改变层级、索引及上下文，构造零、单和多项覆盖，保留一项尚未发出。

**验收标准**：P-ALLOC、P-RETURN 对应 CK-ENV、CK-ALLOC、CK-RETURN 无差异，COV-ALLOC、COV-HIT 达到计划分箱。

### CASE-BOUNDARY：背压期间重选

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| TLB、PTW、DUT | 空表且目标暂停 | 先路 3 后路 0 | 等待中重选，恢复后各接受一次 | FC-SEND、CK-ISSUE、CK-WAIT |

**参与者与前置条件**：PTW 暂缓接受且不返回，TLB 提交不同键。

1. 采空选择，让路 3 请求等待两拍，期间插入路 0 请求。
2. 恢复 ready，记录两次接受和全部已发后的空选择。

**验收标准**：按 P-ISSUE 核对 CK-ISSUE、CK-WAIT，COV-SEND 保留未握手的等待样本。

### CASE-RECOVERY：快速提示与取消竞争

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| 快速返回侧、DUT | 存量键已知 | Early 与普通返回并发 | 次拍提示与采样历史一致 | FC-HIT、CK-FAST |
| 控制侧、DUT、TLB | 已发未发并存 | 冲刷或异步复位后新请求 | 无旧项重新发出 | FC-CLEAR、CK-CLEAR |

**参与者与前置条件**：构造不同槽号，分别记录已接受与未接受请求。

1. 连续给出精确和差一位样本，另在精确命中时同步普通释放。
2. 分别在采样拍和输出拍冲刷，叠加目标接受及普通返回；独立试验在两沿之间复位。
3. 解除取消并重用槽号，确认新载荷可发出。

**验收标准**：P-FAST、P-CLEAR 对应 CK-FAST、CK-CLEAR 无差异，COV-FAST、COV-CLEAR 各恢复箱有轨迹。

<!-- rtl2spec: {"config": "Generic", "date": "2026-12-23", "generation_status": "provided", "module": "PTWFilterEntry_1", "rtl_sha256": "63033f35f14068cea76ddbb9717d7b98592c74fd880321f6df5c79d25d2be5d6", "source_baseline": "62020016a118086595a9e53171423b354fa3269b2169f3d1fe0fe6ac02bf5def", "template_version": "v6.0.0"} -->

## 当前 RTL 端口核对表

| 引脚 | 方向 | 位宽 |
|---|---|---:|
| `clock` | input | 1 |
| `reset` | input | 1 |
| `io_csr_satp_asid` | input | 16 |
| `io_csr_vsatp_asid` | input | 16 |
| `io_csr_hgatp_vmid` | input | 16 |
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
| `io_ptw_resp_bits_s1_entry_perm_g` | input | 1 |
| `io_ptw_resp_bits_s1_entry_level` | input | 2 |
| `io_ptw_resp_bits_s1_addr_low` | input | 3 |
| `io_ptw_resp_bits_s1_valididx_0` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_1` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_2` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_3` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_4` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_5` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_6` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_7` | input | 1 |
| `io_ptw_resp_bits_s2_entry_tag` | input | 38 |
| `io_ptw_resp_bits_s2_entry_vmid` | input | 14 |
| `io_ptw_resp_bits_s2_entry_n` | input | 1 |
| `io_ptw_resp_bits_s2_entry_level` | input | 2 |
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
| `io_flush` | input | 1 |
| `io_refill` | output | 1 |
| `io_getGpa` | output | 1 |
| `io_fromHwPrefetch` | output | 1 |
| `io_fastResp_valid` | input | 1 |
| `io_fastResp_bits_s2xlate` | input | 2 |
| `io_fastResp_bits_s1_entry_tag` | input | 35 |
| `io_fastResp_bits_s1_addr_low` | input | 3 |
| `io_fastResp_bits_s2_entry_tag` | input | 38 |
