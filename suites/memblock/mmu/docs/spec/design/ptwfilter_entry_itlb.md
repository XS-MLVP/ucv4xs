# PTWFilterEntry 设计规格

基线 `public-9b0eeb0a5`，DefaultConfig，单核。真实顶层 `PTWFilterEntry`。RTL 文件 `PTWFilterEntry.sv`，SHA-256 为 `4e3d2539af31f933134894bf808f28658299efe37480df3f109377ea45e03218`。

| 参考规格 | 输入文件 SHA-256 |
|---|---|
| `PTWFilterEntry_design_document_zh.md` | `3981c58a235cce65a9ac3937da9ea1e52c7404b2c2d74cd7ae47c444b70f52fa` |

## 文档摘要

**模块职责**

PTWFilterEntry 在 TLB 与 PTW 之间保存最多八个不同的页号和翻译模式组合，过滤重复请求，并用返回的页范围同时释放匹配项。它只通知命中及取 GPA 需求，不返回翻译数据。

**输入与生产者**

- TLB 通过 `lookup` 提交候选；PTW 提供 `walk` 的就绪位及 `reply`。
- CSR 侧提供 `context`，控制侧提供 `timing` 和 `purge`。

**输出与消费者**

- PTW 在 `walk` 握手时接收页号与模式。
- 回填逻辑按 `notice` 的回填指示采样取 GPA 标志。

**关键概念**

- **重复键**：完整 VPN 和模式相同；取 GPA 标志不参与去重。
- **响应覆盖**：按实时上下文和页粒度比较，可覆盖尚未发出的请求。

**关键延迟与容量**

- 典型时延：空表写入后下一上升沿最早可握手，响应到通知为组合路径。
- 吞吐与容量：每拍最多分配一项、发出一笔、比较一份响应；八项可同时等待返回。

**验证范围**

规划检查分配、仲裁、四种模式、通知及取消竞争；不包含页表遍历算法或系统级重试验证。

**开放项**

`OPEN-ENV-01` 涉及系统协议，`OPEN-VERIFY-01` 涉及执行证据。

## 设计概览

### 职责与边界

入口没有接收反馈。分配成功才建立记录，目标接受只结束待发资格，响应命中才正常归还容量。未命中的响应没有错误出口。模块没有响应队列、原请求者编号或消费确认接口。

### 事务模型

1. **产生**：TLB 每拍可给一个有效候选，采样沿提供有效载荷。
2. **接受**：按 P-ALLOC 检查沿前空位、重复和当拍响应；入口不受目标 ready 直接门控，也没有等待保持协议。
3. **处理**：按 P-ISSUE 从已记录且尚未握手的项选择；valid 与 ready 同高的沿才被目标接受。背压不锁定选择。
4. **完成**：按 P-MATCH，响应 valid 即参与比较；命中时同拍给出通知，消费者需当拍采样，原请求方是否消费不可观测。
5. **取消与恢复**：按 P-CLEAR，异步复位或同步冲刷取消表中事务；已送到外部的请求没有撤回通道。

### 数据与控制通路

| 逻辑接口 | 生产者 / 消费者 | 方向 | 事务阶段 | 有效与背压约束 |
| --- | --- | --- | --- | --- |
| `timing` | 时钟复位源 / DUT | 输入 | 采样与恢复 | 上升沿，异步高有效复位 |
| `context` | CSR / DUT | 输入 | 比较 | 实时，无握手 |
| `lookup` | TLB / DUT | 输入 | 提交 | 仅 valid，无 ready |
| `walk` | DUT / PTW | 双向 | 发射 | PTW 反向给 ready，握手采样 |
| `reply` | PTW / DUT | 输入 | 响应 | valid 限定，无反压 |
| `purge` | 控制侧 / DUT | 输入 | 取消 | 高电平在上升沿生效 |
| `notice` | DUT / 回填侧 | 输出 | 通知 | 回填为高才解释标志，无 ready |

候选先查重再写表，发射只读表。响应同时比较候选与旧记录：前者只抑制分配，后者产生通知和释放。没有专用异常码或重放出口。

### 关键资源与冲突

| 资源 | 类型 / 容量 | 写入 / 产生 | 读取 / 消费 | 冲突 / 优先级 | 观测点 |
| --- | --- | --- | --- | --- | --- |
| 请求表 | 八项寄存存储 | 新键占最低空位 | 发射读键，响应读标志 | 满时不借用当拍释放项 | walk、notice |
| 发射口 | 单路组合选择 | 已存未发项 | 目标握手 | 最低编号优先，无锁 | walk |
| 响应比较器 | 八项及入口并行 | 实时响应与上下文 | 一份通知 | 全部命中项释放，标志取最低编号 | notice |

### 时序与状态

无公开占用状态。沿前表决定本拍发射和响应；沿后才反映新项和释放。握手与分配可并行，非 FIFO，无等待上界。复位生效后请求有效和回填均低，载荷不保证清零；释放后首个上升沿即可接受新项。

```mermaid
flowchart LR
    T[TLB] -->|lookup| A[候选过滤]
    A --> B[八项请求表]
    B --> S[最低编号选择]
    S -->|walk| W[PTW]
    W -->|reply| M[页范围比较]
    C[CSR] -->|context| M
    B --> M
    M -->|抑制| A
    M -->|释放| B
    M -->|notice| R[回填侧]
    F[控制侧] -->|purge| B
```

## 功能行为

### P-ALLOC：过滤与分配

**激励条件**：lookup 有效，沿前至少一项空闲，所有有效项均与候选键不同，且有效 reply 未按 P-MATCH 覆盖候选。

**处理过程**：在编号 0 至 7 中取首个空位。重复比较用 38 位 VPN 与 2 位模式，不看握手历史、上下文或取 GPA 位。

**输出与状态结果**：上升沿保存键与一位取 GPA 标志，正常时建立未发记录。重复提交不合并标志，保留首次值；没有分配确认输出。

**时延与顺序**：没有入口到 walk 的组合旁路。reply 到入口的同拍抑制无需命中旧记录，单独覆盖新候选不会触发回填。

**边界与恢复**：满表即使同拍释放也不接纳新键；非满时可写其他空位。复位或冲刷优先阻止记录存活，未接纳项无内部重试。

**配置裁剪**：固定八项，无深度开关；lookup 无效时不写载荷。实时 context 只通过响应覆盖影响过滤。

**证据**：`E-ALLOC`、`E-STORE`、`E-MATCH`。

### P-ISSUE：发射仲裁和目标接受

**激励条件**：存在仍有效且自本次分配以来未被目标接受的记录。

**处理过程**：在这些记录中选最低编号，组合输出 walk 的 valid、VPN 与模式；ready 只参与握手判定。

**输出与状态结果**：上升沿 valid 且 ready 时仅选中项记为已发，仍占表且参与去重；无候选时 valid 低，数据选择默认项 0，不可当作事务。

**时延与顺序**：每拍最多一次握手。背压时不记已发；候选集合不变则载荷保持。若项 1 等待时空位 0 被写入，下一拍可改选项 0，不能假设持续稳定或公平。

**边界与恢复**：等待项可被响应清除，握手与命中或冲刷同拍时仍可能对外成交，沿后被清项不再发射。空表无直通。

**配置裁剪**：固定优先级，未提供轮转开关；实时 CSR 不改写已存发射载荷。

**证据**：`E-ISSUE`、`E-STORE`、`E-OUT`。

### P-MATCH：响应覆盖与回填通知

**激励条件**：reply 有效，分别比较每个有效旧项和当前有效候选；模式必须与响应相等，旧项无须已发。

**处理过程**：记 S1、S2 的层级为 L1、L2，范围位为 N1、N2。以候选或旧项 VPN 为比较对象。S1 比较字为 35 位标签拼接 3 位地址低位，S2 比较字为 38 位标签。VMID 一律把响应的 14 位前补两零，与当前 16 位 HGATP 标识全宽比较。

| 模式 | 上下文条件 | 比较字 | 有效层级 L 与范围位 N |
| --- | --- | --- | --- |
| 0 | S1 ASID 等于 SATP ASID 或全局位为 1 | S1 | L1，N1 |
| 1 | S1 VMID 匹配且（S1 ASID 等于 VSATP ASID 或全局位为 1） | S1 | L1，N1 |
| 2 | S2 VMID 匹配 | S2 | L2，N2 |
| 3 | 同模式 1 | S1 | L 取两级最小值；N 为 (N1 且 L2 非零) 或 (N2 且 L1 非零) 或 (N1 且 N2) |

L 为 3、2、1 时分别比较 `[37:27]`、`[37:18]`、`[37:9]`。L 为 0 且 N 置位时比较 `[37:4]`；L 为 0 且 N 清零时，模式 0 比较 `[37:3]` 并要求 VPN 低三位索引的有效位为 1，其他模式比较全部 38 位。其余情形忽略索引位图。

**输出与状态结果**：notice 回填等于响应有效且至少一个旧项命中。取 GPA 输出等于响应有效与所选标志的逻辑与，多命中取最低编号，无命中默认选项 0，故可能在无回填时为高或未知。

**时延与顺序**：当拍组合通知，沿上同时释放全部命中项，不等消费者确认；连续响应逐拍独立比较。

**边界与恢复**：无效响应既不释放也不抑制分配，两通知位均低。冲刷不屏蔽沿前通知。旧响应若覆盖重用键仍可能清新项，隔离依赖环境。

**配置裁剪**：模式随请求保存，三个 CSR 标识均实时使用，不随项锁存。全局位不能绕过 VMID 条件，模式 2 不看 S1 标识。

**证据**：`E-MATCH`、`E-ALLOC`、`E-STORE`、`E-OUT`。

### P-CLEAR：复位和冲刷隔离

**激励条件**：timing 的复位置高或上升沿采到 purge 高，可与入口、发射和返回并发。

**处理过程**：复位异步清全部有效和已发记录，优先于同步更新。冲刷同步清全部有效性，不单独清已发历史；再分配会清对应已发历史。

**输出与状态结果**：清空后 walk 无效且 notice 不回填。键与标志没有复位清零，仍可按分配写使能在沿上写入，不能要求无效载荷或有效响应下的未命中标志为零。

**时延与顺序**：冲刷沿前仍按旧表组合输出，沿后无存活项。释放复位并撤销冲刷后首沿允许分配，下一沿最早握手。

**边界与恢复**：冲刷与写入同拍不保留新键；无自动重放或排空确认。外部迟到响应没有世代识别，见 `OPEN-ENV-01`。

**配置裁剪**：复位极性和冲刷时序固定，冲刷低时不强制释放；无配置可屏蔽复位。

**证据**：`E-STORE`、`E-OUT`、`E-ISSUE`。

## 验证策略与 Testplan

### 验证策略

以端口历史重建八个槽，先比较沿前输出再更新参考表。用独立页掩码模型预测覆盖集合，借后续发射和探测响应验证释放。

**优先级原则**

- P0：误发、漏发、误清及复位残留由逐拍断言和记分板检查。
- P1：竞争和等待按事件覆盖，区分未成交与已成交。
- P2：无效载荷只记录波形，不作为有效数据判错。

### 验证架构与采样点

| 组件 | 责任 | 输入 / 输出 | 采样点或工件 |
| --- | --- | --- | --- |
| stimulus | 生成键、页范围和冲突 | lookup、reply、context、purge、ready | 沿前驱动序列 |
| monitor | 记录握手和回填 | walk、notice | 沿前及异步复位稳定后 |
| checker | 比较参考表和输出 | 事务历史、差异 | 逐拍日志 |
| formal harness | 约束输入已知性 | timing 与顶层端口 | 属性及反例轨迹 |

### 功能分组

`<FG-API>`

- FC-ENTRY：入口采样及容量过滤。

`<FG-CORE>`

- FC-SEND：发射顺序与等待。
- FC-HIT：响应覆盖和标志选择。

`<FG-RECOVERY>`

- FC-CANCEL：取消与重用。

### Testplan

| 优先级 | FC | CK | Style | 关联行为 | 检查机制 | 激励 / 前置条件 | 可观察结果 | Coverage / 场景 | 关闭标准 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | FC-ENTRY | CK-INPUT | Assume | P-ALLOC | Assertion | 有效候选到沿 | 键与标志已知 | COV-ENTRY / CASE-NORMAL | 合法轨迹无未知输入 |
| P0 | FC-ENTRY | CK-ALLOC | Seq | P-ALLOC | Scoreboard | 重复改标志、满表同时释放、候选被覆盖 | 后续发射无多余键且首次标志保留 | COV-ENTRY / CASE-NORMAL | 逐键比对零差异 |
| P0 | FC-SEND | CK-SEND | Seq | P-ISSUE | Scoreboard | 多项待发并改变 ready | 每次成交键符合最低编号且无重复 | COV-SEND / CASE-BOUNDARY | 全部握手一致 |
| P1 | FC-SEND | CK-WAIT | Cover | P-ISSUE | Coverage | 空选、背压保持或背压时填低号空位 | 无成交，观察空选、保持或改选 | COV-WAIT / CASE-BOUNDARY | 三类事件均命中 |
| P0 | FC-HIT | CK-HIT | Seq | P-MATCH | Reference model | 四模式下切换 CSR、范围及有效位图 | 回填、选中标志及再探测结果一致 | COV-HIT / CASE-MATCH | 所有分箱零差异 |
| P0 | FC-CANCEL | CK-CLEAR | Seq | P-CLEAR | Assertion | 有在途项时复位或冲刷 | 清空后无旧键发射，新键可握手 | COV-CLEAR / CASE-RECOVERY | 两类恢复无残留 |

### Coverage Summary

| Coverage ID | 目标行为 | 观察事件 | 重要取值 / 分箱 | 依赖 / 交叉 | 非法 / 忽略条件 | 有效性保护 | 关闭标准 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| COV-ENTRY | P-ALLOC | 有效提交沿 | 新键、重复、满、同拍覆盖 | 满与释放交叉 | 排除取消 | 输入检查及后续记分板一致 | 每类至少一次 | Planned |
| COV-SEND | P-ISSUE | valid 且 ready | 首末编号、中间编号 | 候选数 | 排除复位 | 成交键比对通过 | 各类至少一次 | Planned |
| COV-WAIT | P-ISSUE | valid 低或 valid 高且 ready 低 | 空选、保持、改选 | 低号空位写入 | 排除成交与复位 | 选择检查通过 | 三类各一次以上 | Planned |
| COV-HIT | P-MATCH | 有效响应当拍 | 零、单、多命中 | 模式与层级交叉，N、全局、索引和上下文变化 | 忽略未知旧标志的未命中数据 | 回填及参考掩码检查通过 | 16 种模式层级组合及各边界均命中 | Planned |
| COV-CLEAR | P-CLEAR | 异步清空后或冲刷沿后 | 复位、冲刷 | 已发与未发历史 | 排除无历史样本 | 清空和再发检查通过 | 两类各覆盖两种历史 | Planned |

## 形式化属性契约

### 契约边界与执行条件

| 项目 | 约束或定义 | 依据 / 状态 |
| --- | --- | --- |
| 时钟与复位 | 上升沿采样，异步高复位，释放避开采样沿 | E-STORE、OPEN-ENV-01 |
| X 态与未知值 | 控制和有效输入已知，屏蔽无效请求数据 | OPEN-ENV-01 |
| 公平性与等待界限 | 不限 ready 低的时长，不推导有界完成 | E-ISSUE |
| Harness 边界 | 顶层端口与历史参考表 | OPEN-VERIFY-01 |

### 属性实现状态

| CK | 类型 | 契约 | 当前实现 | 属性状态 | 签核状态 |
| --- | --- | --- | --- | --- | --- |
| CK-INPUT | Assume | P-ALLOC 有效输入已知 | 计划绑定输入 | Planned | OPEN |
| CK-ALLOC | Assert | P-ALLOC 过滤后键集合 | 计划绑定参考表 | Planned | OPEN |
| CK-SEND | Assert | P-ISSUE 选择与成交 | 计划比较输出 | Planned | OPEN |
| CK-WAIT | Cover | P-ISSUE 空选和等待改选 | 计划采集轨迹 | Planned | OPEN |
| CK-HIT | Assert | P-MATCH 通知与释放 | 计划绑定页掩码 | Planned | OPEN |
| CK-CLEAR | Assert | P-CLEAR 取消隔离 | 计划比较清空结果 | Planned | OPEN |

### Assume

CK-INPUT 对 P-ALLOC 要求 lookup 有效时采样窗口内键与标志稳定已知。以一次有效复位建立历史；reply 有效时相关字段和 context 已知，ready 和 purge 可逐拍变化。对端能否接受背压改选、如何重试和隔离迟到响应待系统确认，不约束 DUT 输出。

### Assert

- CK-ALLOC 对 P-ALLOC：无取消时仅合格候选加入预测表；重复键改变标志后用回填核查原值，满表释放沿不增加候选。
- CK-SEND 对 P-ISSUE：walk 有效等价于预测待发集合非空，载荷等于最低编号键；仅握手从待发集合扣除该项，另计命中和取消。
- CK-HIT 对 P-MATCH：reply 有效时 notice 回填等价于旧项覆盖集合非空；命中核对首项标志，未命中且项 0 标志历史已知时核对默认值。沿后所有命中项失效，其余旧项在无取消时保留。
- CK-CLEAR 对 P-CLEAR：异步复位稳定后或 purge 沿后 walk 无效且 notice 不回填，即使同沿分配；清空前已发生的握手仍计入对外记录。

### Cover

CK-WAIT 对 P-ISSUE 分别捕获空选、背压保持以及连续背压中填入低号孔导致改选的轨迹。按 COV-WAIT 在选择检查一致时保存波形，无须最终握手。

## Sign-off 与开放项

### 开放项

| ID | 缺口或问题 | 影响 | 关闭动作与所需证据 | 状态 |
| --- | --- | --- | --- | --- |
| OPEN-ENV-01 | 缺少上层重试、背压改选、上下文切换和旧响应隔离协议 | 无法保证端到端不丢失、响应归属和进展 | 提供上下游协议、复位时序及冲刷重用波形，核实通知采样 | Open |
| OPEN-VERIFY-01 | 未执行硬件验证 | 无功能或时序签核 | 补充仿真回归、综合、断言编译、证明与覆盖报告 | Open |

### 签核状态

| 项目 | 状态 | 依据 |
| --- | --- | --- |
| I/O mapping | Pass | 附录 A 对照 37 项声明 |
| Testplan | Review | 附录 D 追溯 |
| Formal / assertion | Unrun | OPEN-VERIFY-01 |
| Regression / coverage | Unrun | OPEN-VERIFY-01 |
| 当前文档状态 | Review | OPEN-ENV-01 |

## 附录 A：I/O 定义与接口约束

| IO-ID | 正文逻辑接口 | 源字段 / 端口分组 | 定义位置 | 方向 / 位宽 | 配置状态 | 精确 RTL I/O | 协议 / 对端 | 证据 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `IO-000` | `timing` | 时钟 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:47` | `I/1` | Generated | `clock` | 上升沿 | `E-RTL-PORTS` |
| `IO-001` | `timing` | 复位 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:48` | `I/1` | Generated | `reset` | 异步高有效 | `E-RTL-PORTS` |
| `IO-002` | `context` | SATP | `inputs/PTWFilterEntry/PTWFilterEntry.sv:49` | `I/16` | Generated | `io_csr_satp_asid` | 实时 ASID | `E-RTL-PORTS` |
| `IO-003` | `context` | VSATP | `inputs/PTWFilterEntry/PTWFilterEntry.sv:50` | `I/16` | Generated | `io_csr_vsatp_asid` | 实时 ASID | `E-RTL-PORTS` |
| `IO-004` | `context` | HGATP | `inputs/PTWFilterEntry/PTWFilterEntry.sv:51` | `I/16` | Generated | `io_csr_hgatp_vmid` | 实时 VMID | `E-RTL-PORTS` |
| `IO-005` | `lookup` | 有效 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:52` | `I/1` | Generated | `io_tlb_req_0_valid` | TLB 提交 | `E-RTL-PORTS` |
| `IO-006` | `lookup` | 页号 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:53` | `I/38` | Generated | `io_tlb_req_0_bits_vpn` | TLB 键 | `E-RTL-PORTS` |
| `IO-007` | `lookup` | 模式 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:54` | `I/2` | Generated | `io_tlb_req_0_bits_s2xlate` | TLB 键 | `E-RTL-PORTS` |
| `IO-008` | `lookup` | 标志 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:55` | `I/1` | Generated | `io_tlb_req_0_bits_getGpa` | 分配时保存 | `E-RTL-PORTS` |
| `IO-009` | `walk` | 就绪 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:56` | `I/1` | Generated | `io_ptw_req_0_ready` | PTW 反压 | `E-RTL-PORTS` |
| `IO-010` | `walk` | 有效 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:57` | `O/1` | Generated | `io_ptw_req_0_valid` | 与就绪同高成交 | `E-RTL-PORTS` |
| `IO-011` | `walk` | 页号 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:58` | `O/38` | Generated | `io_ptw_req_0_bits_vpn` | PTW 握手采样 | `E-RTL-PORTS` |
| `IO-012` | `walk` | 模式 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:59` | `O/2` | Generated | `io_ptw_req_0_bits_s2xlate` | PTW 握手采样 | `E-RTL-PORTS` |
| `IO-013` | `reply` | 有效 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:60` | `I/1` | Generated | `io_ptw_resp_valid` | PTW 无反压 | `E-RTL-PORTS` |
| `IO-014` | `reply` | 模式 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:61` | `I/2` | Generated | `io_ptw_resp_bits_s2xlate` | 响应模式比较 | `E-RTL-PORTS` |
| `IO-015` | `reply` | S1 标签 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:62` | `I/35` | Generated | `io_ptw_resp_bits_s1_entry_tag` | 响应高位 | `E-RTL-PORTS` |
| `IO-016` | `reply` | S1 ASID | `inputs/PTWFilterEntry/PTWFilterEntry.sv:63` | `I/16` | Generated | `io_ptw_resp_bits_s1_entry_asid` | 对照实时标识 | `E-RTL-PORTS` |
| `IO-017` | `reply` | S1 VMID | `inputs/PTWFilterEntry/PTWFilterEntry.sv:64` | `I/14` | Generated | `io_ptw_resp_bits_s1_entry_vmid` | 补零比较 | `E-RTL-PORTS` |
| `IO-018` | `reply` | S1 范围 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:65` | `I/1` | Generated | `io_ptw_resp_bits_s1_entry_n` | 范围选择 | `E-RTL-PORTS` |
| `IO-019` | `reply` | S1 全局 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:66` | `I/1` | Generated | `io_ptw_resp_bits_s1_entry_perm_g` | 放宽 ASID | `E-RTL-PORTS` |
| `IO-020` | `reply` | S1 层级 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:67` | `I/2` | Generated | `io_ptw_resp_bits_s1_entry_level` | 页粒度 | `E-RTL-PORTS` |
| `IO-021` | `reply` | S1 低位 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:68` | `I/3` | Generated | `io_ptw_resp_bits_s1_addr_low` | 标签拼接 | `E-RTL-PORTS` |
| `IO-022` | `reply` | S1 位图 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:69` | `I/1` | Generated | `io_ptw_resp_bits_s1_valididx_0` | 索引 0 | `E-RTL-PORTS` |
| `IO-023` | `reply` | S1 位图 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:70` | `I/1` | Generated | `io_ptw_resp_bits_s1_valididx_1` | 索引 1 | `E-RTL-PORTS` |
| `IO-024` | `reply` | S1 位图 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:71` | `I/1` | Generated | `io_ptw_resp_bits_s1_valididx_2` | 索引 2 | `E-RTL-PORTS` |
| `IO-025` | `reply` | S1 位图 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:72` | `I/1` | Generated | `io_ptw_resp_bits_s1_valididx_3` | 索引 3 | `E-RTL-PORTS` |
| `IO-026` | `reply` | S1 位图 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:73` | `I/1` | Generated | `io_ptw_resp_bits_s1_valididx_4` | 索引 4 | `E-RTL-PORTS` |
| `IO-027` | `reply` | S1 位图 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:74` | `I/1` | Generated | `io_ptw_resp_bits_s1_valididx_5` | 索引 5 | `E-RTL-PORTS` |
| `IO-028` | `reply` | S1 位图 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:75` | `I/1` | Generated | `io_ptw_resp_bits_s1_valididx_6` | 索引 6 | `E-RTL-PORTS` |
| `IO-029` | `reply` | S1 位图 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:76` | `I/1` | Generated | `io_ptw_resp_bits_s1_valididx_7` | 索引 7 | `E-RTL-PORTS` |
| `IO-030` | `reply` | S2 标签 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:77` | `I/38` | Generated | `io_ptw_resp_bits_s2_entry_tag` | 页号比较 | `E-RTL-PORTS` |
| `IO-031` | `reply` | S2 VMID | `inputs/PTWFilterEntry/PTWFilterEntry.sv:78` | `I/14` | Generated | `io_ptw_resp_bits_s2_entry_vmid` | 补零比较 | `E-RTL-PORTS` |
| `IO-032` | `reply` | S2 范围 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:79` | `I/1` | Generated | `io_ptw_resp_bits_s2_entry_n` | 范围选择 | `E-RTL-PORTS` |
| `IO-033` | `reply` | S2 层级 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:80` | `I/2` | Generated | `io_ptw_resp_bits_s2_entry_level` | 页粒度 | `E-RTL-PORTS` |
| `IO-034` | `purge` | 冲刷 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:81` | `I/1` | Generated | `io_flush` | 同步高有效 | `E-RTL-PORTS` |
| `IO-035` | `notice` | 回填 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:82` | `O/1` | Generated | `io_refill` | 当拍采样 | `E-RTL-PORTS` |
| `IO-036` | `notice` | 标志 | `inputs/PTWFilterEntry/PTWFilterEntry.sv:83` | `O/1` | Generated | `io_getGpa` | 回填限定 | `E-RTL-PORTS` |

全部端口为无符号逻辑量。请求通道 0 在背压期间可改选；响应及入口没有 ready。位图按 VPN 低三位从 0 至 7 寻址。

## 附录 B：参数、编码、状态与复位

### 参数与配置

| 参数 ID | 参数 / 派生常量 | 配置值 | 约束或裁剪 | 证据 |
| --- | --- | --- | --- | --- |
| PARAM-01 | 固定槽数 | 8 | 无顶层参数覆盖 | E-STORE、E-ALLOC |
| PARAM-02 | 键宽 | 40 | VPN 38 加模式 2 | E-RTL-PORTS |

### 编码、状态与复位

| 状态/编码 ID | 名称或编码 | 进入条件 | 退出条件 | reset 值 / 复位行为 | 证据 |
| --- | --- | --- | --- | --- | --- |
| STATE-01 | 翻译模式 0、1、2、3 | 有效请求或响应携带 | 事务无效或更换 | 输入无复位值，发射无效时忽略 | E-MATCH、E-OUT |
| STATE-02 | 层级 0 至 3 | 响应有效 | 响应失效或更换 | 输入不复位，空表无回填 | E-MATCH、E-STORE |

## 附录 C：范围、文档控制、证据与版本变更

### 范围与文档控制

| 项目 | 内容 |
| --- | --- |
| 使用模板版本 | v6.0.0 |
| DUT / 顶层模块 | PTWFilterEntry |
| Elaborated RTL 顶层 | PTWFilterEntry |
| 文档状态 | Review |
| RTL/source 基线 | a4be179a251d98b2447552871ec8a505518d915cf65e74a4afff482e07452938 |
| 适用配置 | Generic |
| RTL 生成状态 | provided |
| RTL 证据 | outputs/evidence/manifest.json，4e3d2539af31f933134894bf808f28658299efe37480df3f109377ea45e03218，37 ports |
| Mermaid 图形源码 | 1 |
| 生成日期 | 2026-12-23 |

| 范围或条件 | 裁定 | 理由 / 证据 |
| --- | --- | --- |
| DUT 边界 | included | E-RTL-PORTS 单顶层 |
| 相关模块源码（支撑正文的） | 无其他模块 | E-REL-42ACF213934D、E-REL-2C50C6B2A594 仅确认输入清单 |
| 未覆盖验证 | 硬件执行与系统联调 | OPEN-VERIFY-01、OPEN-ENV-01 |
| 特性门控 | 无外部覆盖 | E-REL-42ACF213934D |

### 证据与版本变更

| Evidence ID | 类型 | 来源位置 | Commit / 配置 | 支持内容 |
| --- | --- | --- | --- | --- |
| E-RTL-PORTS | RTL | `inputs/PTWFilterEntry/PTWFilterEntry.sv:46-84` | Generic | 接口声明 |
| E-MATCH | RTL | `outputs/evidence/PTWFilterEntry.preprocessed.sv:88-794` | Generic | 存储字段、响应上下文及范围比较 |
| E-ALLOC | RTL | `outputs/evidence/PTWFilterEntry.preprocessed.sv:795-936` | Generic | 候选覆盖、去重和空位选择 |
| E-ISSUE | RTL | `outputs/evidence/PTWFilterEntry.preprocessed.sv:937-986` | Generic | 仲裁与成交 |
| E-STORE | RTL | `outputs/evidence/PTWFilterEntry.preprocessed.sv:987-1066` | Generic | 清空、写入及已发历史 |
| E-OUT | RTL | `outputs/evidence/PTWFilterEntry.preprocessed.sv:1144-1172` | Generic | 请求与回填驱动 |
| E-REL-42ACF213934D | 配置 | `inputs/PTWFilterEntry/rtl2spec.json:1-8` | 039a21ce1981000008ab60b9250b10475154a2b3066981dd0aa6cafd25ec8817 | 单文件、无宏与参数覆盖 |
| E-REL-2C50C6B2A594 | 清单 | `../inputs/PTWFilterEntry/filelist.f#L1-L1` | 2b7eccd27d3c4f635f58318e32de5e8e74e50067c313c21676d4df1c91dd68be | 文件名交叉核对 |

| 版本变更 ID | 变更类型 | 本次变更 | 影响范围 | 依据 |
| --- | --- | --- | --- | --- |
| CHANGE-01 | Initial | 建立八项过滤及响应比较契约 | 全文 | E-ALLOC、E-MATCH、E-OUT |

## 附录 D：CK 追溯矩阵

### 功能组与 FC

| FC | 所属 FG | 验证目标 | 关联行为 | Testplan 行 |
| --- | --- | --- | --- | --- |
| FC-ENTRY | FG-API | 采样与分配 | P-ALLOC | 1,2 |
| FC-SEND | FG-CORE | 选择与背压 | P-ISSUE | 3,4 |
| FC-HIT | FG-CORE | 命中集合 | P-MATCH | 5 |
| FC-CANCEL | FG-RECOVERY | 清空与重用 | P-CLEAR | 6 |

### CK 追溯

| CK | FC | 检查目标 | Style | 属性状态 | Test Case | Coverage | 签核状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CK-INPUT | FC-ENTRY | 输入已知 | Assume | Planned | CASE-NORMAL | COV-ENTRY | OPEN |
| CK-ALLOC | FC-ENTRY | 过滤分配 | Seq | Planned | CASE-NORMAL | COV-ENTRY | OPEN |
| CK-SEND | FC-SEND | 握手键 | Seq | Planned | CASE-BOUNDARY | COV-SEND | OPEN |
| CK-WAIT | FC-SEND | 等待改选 | Cover | Planned | CASE-BOUNDARY | COV-WAIT | OPEN |
| CK-HIT | FC-HIT | 页范围和标志 | Seq | Planned | CASE-MATCH | COV-HIT | OPEN |
| CK-CLEAR | FC-CANCEL | 取消后隔离 | Seq | Planned | CASE-RECOVERY | COV-CLEAR | OPEN |

## 附录 E：场景视角 Test Case

### CASE-NORMAL：入口去重与满表

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| TLB、DUT、PTW | 空表 | 同键异标志及不同页号 | 首次标志保留，无重复发射 | FC-ENTRY、CK-INPUT、CK-ALLOC |

**参与者与前置条件**：TLB 在复位释放后驱动已知键，PTW 可延后响应。

1. 提交 A 并翻转标志重复提交，再补七个不同键。
2. 返回只覆盖 A 的响应，同拍提交第九键；排查后续发射。清空后另测响应只覆盖当拍候选。
3. 核对 A 的通知与握手清单，第九键和被当拍覆盖的候选均不应自行出现。

**验收标准**：按 P-ALLOC，CK-INPUT、CK-ALLOC 无差异且 COV-ENTRY 各类命中。

### CASE-BOUNDARY：等待期间低号重用

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| TLB、PTW、DUT | 空选后依次记录 A、B | 对 A 成交并返回，阻塞 B，再写 C | 改选 C 后再发 B | FC-SEND、CK-SEND、CK-WAIT |

**参与者与前置条件**：PTW 只返回精确覆盖 A 的响应，B、C 与 A 不同。

1. 记录空选，等待 B 连续两拍，随后在低号空位写 C。
2. 观察改选后恢复 ready；另以八个不同键连续成交覆盖末项。

**验收标准**：P-ISSUE 的 CK-SEND、CK-WAIT 检查一致，COV-SEND 与 COV-WAIT 分别按成交及等待事件计数。

### CASE-RECOVERY：清空后重用

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| 控制侧、TLB、PTW | 有已发及未发键 | 冲刷或异步复位 | 清空后仅新键可发 | FC-CANCEL、CK-CLEAR |

**参与者与前置条件**：建立两类历史，控制侧分别执行两轮取消。

1. 冲刷沿叠加提交、握手及命中；另一轮在两沿之间复位。
2. 分开记录清空前通知与清空后的空选，探测旧键不得回填。
3. 撤销控制，首沿提交新键并使目标就绪。

**验收标准**：按 P-CLEAR 核对 CK-CLEAR，旧项不再发射，新键下一沿握手，COV-CLEAR 交叉齐全。

### CASE-MATCH：跨页粒度及上下文比较

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| CSR、PTW、DUT、TLB | 相邻页标志相反 | 改变上下文、层级与低位 | 回填及优先标志符合预测 | FC-HIT、CK-HIT |

**参与者与前置条件**：每轮 TLB 写入两个同模式相邻键，项 0 标志为 1。

1. 先以模式不符的有效响应观察未命中默认标志；再逐轮扫描模式与层级，翻转比较边界位、范围位、全局位和索引位。
2. 写入后切换 CSR，包括仅 VMID 高两位不同的输入；在适用轮次制造多命中并重复响应探测释放。

**验收标准**：依 P-MATCH 核对 CK-HIT，未命中不回填，多命中后相同响应不再回填，COV-HIT 达到计划分箱。

<!-- rtl2spec: {"config": "Generic", "date": "2026-12-23", "generation_status": "provided", "module": "PTWFilterEntry", "rtl_sha256": "4e3d2539af31f933134894bf808f28658299efe37480df3f109377ea45e03218", "source_baseline": "a4be179a251d98b2447552871ec8a505518d915cf65e74a4afff482e07452938", "template_version": "v6.0.0"} -->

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
| `io_flush` | input | 1 |
| `io_refill` | output | 1 |
| `io_getGpa` | output | 1 |
