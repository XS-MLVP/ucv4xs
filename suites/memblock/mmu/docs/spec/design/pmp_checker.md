# PMPChecker 设计规格

基线 `public-9b0eeb0a5`，DefaultConfig，单核。真实顶层 `PMPChecker`。RTL 文件 `PMPChecker.sv`，SHA-256 为 `5eb1cd4630f39856f801ee82ac00efd5f6b33dbdf6c4d19b7bc112e04715da9f`。

| 参考规格 | 输入文件 SHA-256 |
|---|---|
| `PMPChecker_design_document_zh.md` | `78354d6b66a934e04d16e30cdc5867828a54226d5f442bacaea6eeaa8cdb3df0` |

> 模板结构版本：v6.0.0

## 文档摘要

**模块职责**

PMPChecker 对单个物理地址并行查找保护表 PMP 和属性表 PMA，按命令输出读、写、取指拒绝位，并给出 MMIO 和原子能力标志。它不发起访存。

**输入与生产者**

- 请求方提供 `REQ` 的地址和命令。
- 配置方提供 `ENV` 的模式、调试开关和两张实时表。

**输出与消费者**

- `RESP` 供访问控制方同时采样五位结果。拒绝位为高表示该类检查失败；原子位为高表示区域具备该能力。

**关键概念**

- **首命中**：每张表独立选最小命中索引，权限不跨条目合并。
- **调试窗口**：窗口内非调试访问使两表均按未命中处理。

**关键延迟与容量**

- 组合直通，零级寄存；一个稳定输入组对应一组输出，内部在途容量为零。

**验证范围**

计划核对地址边界、重叠、无命中、权限旁路、实时更新和全部命令。无事务恢复通路。动态验证尚未执行。

**开放项**

`OPEN-ENV-01` 涉及系统采样与编码约定；`OPEN-VERIFY-01` 涉及验证工件。

## 设计概览

### 职责与边界

`P-MATCH` 给出两张表的选项和有效权限，`P-RESP` 定义五个结果。检查只针对给定地址；没有长度、跨界拆分、异常提交或数据传输接口。

### 事务模型

1. **产生**：请求方驱动一个地址和命令，配置方提供同一观察窗口的环境。
2. **接受**：入口没有 valid/ready，输入直接参与运算，无锁存事件；没有下游目标请求，因此目标接受不适用。
3. **处理**：双表分别比较、按优先级选值，结合命令产生拒绝位。
4. **完成**：响应消费由外部在组合稳定后采样定义，模块没有完成脉冲、背压或结果保持承诺。
5. **取消与恢复**：撤换输入即重新求值。无复位、冲刷、取消或重放端口，无存活事务要恢复；外部应丢弃不再需要的样本。

### 数据与控制通路

| 逻辑接口 | 生产者 / 消费者 | 方向 | 事务阶段 | 有效与背压约束 |
| --- | --- | --- | --- | --- |
| REQ | 请求方 / DUT | 输入 | 产生 | 地址与命令保持至采样，无反压 |
| ENV | 配置方 / DUT | 输入 | 处理 | 两表及控制实时生效，采样期间须一致 |
| RESP | DUT / 访问控制方 | 输出 | 完成 | 稳定后读取，不能阻塞 |

地址同时送双表，模式只改变保护权限。调试门控作用于两表匹配；拒绝和属性共用输出边界，拒绝不抹去属性。

### 关键资源与冲突

| 资源 | 类型 / 容量 | 写入 / 产生 | 读取 / 消费 | 冲突 / 优先级 | 观测点 |
| --- | --- | --- | --- | --- | --- |
| 双表选择器 | 各32路组合输入 | ENV 持续驱动 | 当前地址比较 | 表内低索引优先 | RESP 权限与属性 |
| 请求路径 | 无存储，0槽 | REQ 变化 | 外部采样 | 不排队，无占用释放、满空或出入队旁路 | RESP 全部位 |

### 时序与状态

`E-RTL-PORTS`、`E-MATCH`、`E-RESULT` 表明无时钟和公开持久状态。输入改变后经过组合传播产生新结果；若系统每周期提供并采样一组稳定值，则每周期可观察一组，实际周期未定。系统复位释放后也须等输入已知且稳定，无固定复位输出或恢复气泡。

```mermaid
flowchart LR
    Q[请求方] -->|REQ 地址| M[双表比较]
    F[配置方] -->|ENV| M
    M --> P[各表首命中与默认值]
    F -->|模式与锁| P
    Q -->|REQ 命令| D[拒绝译码与属性输出]
    P --> D
    D -->|RESP| C[访问控制方]
```

## 功能行为

### P-MATCH：区域匹配和有效权限

**激励条件**：给定 REQ 的48位无符号地址 A 及 ENV 的两组32项配置。每项用46位地址字段的高36位拼接12个零形成 Bᵢ。

**处理过程**：两表均按下表求候选，再应用公共门控。若 `0x38020000 ≤ A < 0x38021000` 且 debug 为0，所有候选失效；debug 为1仅解除此限制。各表分别取最小有效索引。

| a | 候选条件 |
| --- | --- |
| 0 | 禁用，本项不命中 |
| 1 | 前项 B ≤ A < 本项 B；第0项下界为0 |
| 2、3 | `(A & ~mask) == (Bᵢ & ~mask)`，mask 为1的位不比较 |

**输出与状态结果**：记 H 为 mode 的高位。PMP 命中时，所选项的 r、w、x 分别与 `H && !l` 做逻辑或；未命中时三权均取 H。PMA 命中取所选项 r、w、x、c、atomic，未命中五位全零。对应权限逐位相与得到 R、W、X；C、T 分别表示 PMA 的 c、atomic。通过 RESP 的拒绝位和属性观察这些结果，不输出索引。

**时延与顺序**：组合选择，同一输入组内优先级先于权限判断；首项拒绝也不改选后项。两表可选不同索引。

**边界与恢复**：上下界倒置或相等时区间为空；前项即使禁用，其地址仍提供下界。全一掩码使掩码比较恒等。没有历史命中缓存或复位恢复操作。

**配置裁剪**：固定展开两表。禁用项的权限、属性和掩码不参与选值；地址字段低10位及模式低位不影响比较或授权。旁路只放宽未锁定的 PMP 权限，不绕过 PMA。配置不随请求保存。

**证据**：`E-MATCH`、`E-RESULT`、`E-RTL-PORTS`。

### P-RESP：命令拒绝和区域属性

**激励条件**：REQ 的三位命令及 `P-MATCH` 在同一输入组上得到的 R、W、X、C、T 已稳定。

**处理过程**：表内1表示拒绝，逻辑非记为 ¬。命令4和5额外要求原子能力。

| 命令（十进制） | ld | st | instr |
| --- | --- | --- | --- |
| 0 | ¬R | 0 | 0 |
| 1 | 0 | ¬W | 0 |
| 2、6 | 0 | 0 | ¬X |
| 3 | 0 | 0 | 0 |
| 4 | ¬R 或 ¬T | 0 | 0 |
| 5 | 0 | ¬W 或 ¬T | 0 |
| 7 | ¬R | 0 | ¬X |

**输出与状态结果**：RESP 同时输出表中三位及 `mmio=¬C`、`atomic=T`。后两位与命令无关，即使访问被拒绝也保留。PMA 空选时 mmio 为1，atomic 为0。

**时延与顺序**：五位均为当前输入的组合函数，无跨周期顺序或响应队列；消费方须在传播稳定后一次取样。

**边界与恢复**：命令7可能同时报读和取指拒绝；命令3即使双表空选也不报这三类拒绝。新输入不继承旧拒绝，无需清错或重放。

**配置裁剪**：无输出使能；未被命令选择的拒绝位恒为0，普通命令不因 T 单独为0而增加拒绝。改变 ENV 立即重新计算，即使 REQ 不变。

**证据**：`E-RESULT`、`E-RTL-PORTS`。

## 验证策略与 Testplan

### 验证策略

计划用按索引线性扫描的参考模型独立核对组合选择树，用逐位断言核对命令译码，覆盖以稳定输入组为单位。

**优先级原则**

- P0：错误授权或拒绝位错配，逐样本比较。
- P1：窗口端点、锁和配置竞争，定向覆盖。
- P2：等价编码及无关位翻转，补充差分检查。

### 验证架构与采样点

| 组件 | 责任 | 输入 / 输出 | 采样点或工件 |
| --- | --- | --- | --- |
| stimulus | 构造区域和命令 | REQ、ENV | 输入向量 |
| monitor | 同组记录 | 三接口 | 组合稳定后快照 |
| checker | 独立扫描和比较 | 快照与期望 | 五位差异日志 |
| formal harness | 约束已知输入 | 顶层输入输出 | 组合命题与见证 |

### 功能分组

`<FG-CORE>`

- FC-REGION：匹配、首选和实时配置。
- FC-DECODE：命令与属性输出。

### Testplan

| 优先级 | FC | CK | Style | 关联行为 | 检查机制 | 激励 / 前置条件 | 可观察结果 | Coverage / 场景 | 关闭标准 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | FC-REGION | CK-SELECT | Assert | P-MATCH | Reference model | 两表重叠，切换锁和模式，轮换读写取指 | RESP 与首命中模型一致 | COV-REGION / CASE-BOUNDARY | 全部向量零差异 |
| P0 | FC-DECODE | CK-BITS | Assert | P-RESP | Assertion | 固定地址扫描权限、属性和8码 | RESP 五位等于真值表及属性式 | COV-CMD / CASE-NORMAL | 每个组合逐位相等 |
| P1 | FC-REGION | CK-WINDOW | Cover | P-MATCH | Coverage | 窗口两端内外切换调试 | RESP 呈现空选或配置属性 | COV-REGION / CASE-BOUNDARY | 四地址与两调试值交叉均命中 |

### Coverage Summary

| Coverage ID | 目标行为 | 观察事件 | 重要取值 / 分箱 | 依赖 / 交叉 | 非法 / 忽略条件 | 有效性保护 | 关闭标准 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| COV-REGION | P-MATCH | 配置变化后稳定快照含空选 | 禁用、区间端点、两种掩码模式、首末项、重叠、空选 | 窗口四地址×debug；H×锁 | 忽略输入未知 | CK-SELECT 比对一致 | 各箱及所列交叉至少一次 | Planned |
| COV-CMD | P-RESP | 每个稳定命令样本 | 0至7 | 命令×R/W/X/C/T 的32种组合 | 忽略过渡值 | CK-BITS 一致 | 256组各至少一次 | Planned |

## 形式化属性契约

### 契约边界与执行条件

| 项目 | 约束或定义 | 依据 / 状态 |
| --- | --- | --- |
| 时钟与复位 | 无时钟复位，按组合求值 | E-RTL-PORTS |
| X 态与未知值 | 假定采样输入二值且稳定 | OPEN-ENV-01 |
| 公平性与等待界限 | 无仲裁等待，无公平性要求 | E-RESULT |
| Harness 边界 | 顶层任意输入，对比五个输出 | OPEN-VERIFY-01 |

### 属性实现状态

| CK | 类型 | 契约 | 当前实现 | 属性状态 | 签核状态 |
| --- | --- | --- | --- | --- | --- |
| CK-SELECT | Assert | P-MATCH 首选一致 | 文字契约 | Planned | OPEN |
| CK-BITS | Assert | P-RESP 五位一致 | 文字契约 | Planned | OPEN |
| CK-WINDOW | Cover | P-MATCH 门控分界 | 文字契约 | Planned | OPEN |

### Assume

仅假设观察时 REQ、ENV 已知并保持至组合稳定；不限制表项互斥、地址递增或命令取值，不预设 RESP。无历史有效条件。

### Assert

`CK-SELECT`：任一稳定样本按 `P-MATCH` 从小到大扫描，代入当次命令的结果必须与 RESP 相等，包括无命中默认值。`CK-BITS`：按 `P-RESP` 对每个命令同时比较三拒绝位和两个属性，不允许前次输入影响当前值。

### Cover

`CK-WINDOW`：`P-MATCH` 两表配置全域命中且 C=T=1 时，在窗口首尾及紧邻外侧各取两种 debug；只记录比对一致的 RESP，保留八组见证及覆盖表。

## Sign-off 与开放项

### 开放项

| ID | 缺口或问题 | 影响 | 关闭动作与所需证据 | 状态 |
| --- | --- | --- | --- | --- |
| OPEN-ENV-01 | 未提供上层采样时刻和命令合法性 | 无法确认系统时序和全部编码用途 | 核对集成接口规范和时序约束 | Open |
| OPEN-VERIFY-01 | 无执行验证工件 | 硬件功能与时序未签核 | 提交仿真回归、综合、属性编译、证明和覆盖报告 | Open |

### 签核状态

| 项目 | 状态 | 依据 |
| --- | --- | --- |
| I/O mapping | Pass | 附录 A、E-RTL-PORTS |
| Testplan | Review | 附录 D |
| Formal / assertion | Unrun | OPEN-VERIFY-01 |
| Regression / coverage | Unrun | OPEN-VERIFY-01 |
| 当前文档状态 | Review | OPEN-ENV-01 |

## 附录 A：I/O 定义与接口约束

P 为 PMP，A 为 PMA，各索引0至31。实时表示配置方连续驱动，直送表示请求方组合输入，采样表示访问控制方读取稳定结果。所有接口均无握手和背压，环境负责采样前保持。

| IO-ID | 正文逻辑接口 | 源字段 / 端口分组 | 定义位置 | 方向 / 位宽 | 配置状态 | 精确 RTL I/O | 协议 / 对端 | 证据 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
|IO-000|ENV|控制|inputs/PMPChecker/PMPChecker.sv:3|I/2|Generated|io_check_env_mode|实时|E-RTL-PORTS|
|IO-001|ENV|控制|inputs/PMPChecker/PMPChecker.sv:4|I/1|Generated|io_check_env_debug|实时|E-RTL-PORTS|
|IO-002|ENV|P|inputs/PMPChecker/PMPChecker.sv:5|I/1|Generated|io_check_env_pmp_0_cfg_l|实时|E-RTL-PORTS|
|IO-003|ENV|P|inputs/PMPChecker/PMPChecker.sv:6|I/2|Generated|io_check_env_pmp_0_cfg_a|实时|E-RTL-PORTS|
|IO-004|ENV|P|inputs/PMPChecker/PMPChecker.sv:7|I/1|Generated|io_check_env_pmp_0_cfg_x|实时|E-RTL-PORTS|
|IO-005|ENV|P|inputs/PMPChecker/PMPChecker.sv:8|I/1|Generated|io_check_env_pmp_0_cfg_w|实时|E-RTL-PORTS|
|IO-006|ENV|P|inputs/PMPChecker/PMPChecker.sv:9|I/1|Generated|io_check_env_pmp_0_cfg_r|实时|E-RTL-PORTS|
|IO-007|ENV|P|inputs/PMPChecker/PMPChecker.sv:10|I/46|Generated|io_check_env_pmp_0_addr|实时|E-RTL-PORTS|
|IO-008|ENV|P|inputs/PMPChecker/PMPChecker.sv:11|I/48|Generated|io_check_env_pmp_0_mask|实时|E-RTL-PORTS|
|IO-009|ENV|P|inputs/PMPChecker/PMPChecker.sv:12|I/1|Generated|io_check_env_pmp_1_cfg_l|实时|E-RTL-PORTS|
|IO-010|ENV|P|inputs/PMPChecker/PMPChecker.sv:13|I/2|Generated|io_check_env_pmp_1_cfg_a|实时|E-RTL-PORTS|
|IO-011|ENV|P|inputs/PMPChecker/PMPChecker.sv:14|I/1|Generated|io_check_env_pmp_1_cfg_x|实时|E-RTL-PORTS|
|IO-012|ENV|P|inputs/PMPChecker/PMPChecker.sv:15|I/1|Generated|io_check_env_pmp_1_cfg_w|实时|E-RTL-PORTS|
|IO-013|ENV|P|inputs/PMPChecker/PMPChecker.sv:16|I/1|Generated|io_check_env_pmp_1_cfg_r|实时|E-RTL-PORTS|
|IO-014|ENV|P|inputs/PMPChecker/PMPChecker.sv:17|I/46|Generated|io_check_env_pmp_1_addr|实时|E-RTL-PORTS|
|IO-015|ENV|P|inputs/PMPChecker/PMPChecker.sv:18|I/48|Generated|io_check_env_pmp_1_mask|实时|E-RTL-PORTS|
|IO-016|ENV|P|inputs/PMPChecker/PMPChecker.sv:19|I/1|Generated|io_check_env_pmp_2_cfg_l|实时|E-RTL-PORTS|
|IO-017|ENV|P|inputs/PMPChecker/PMPChecker.sv:20|I/2|Generated|io_check_env_pmp_2_cfg_a|实时|E-RTL-PORTS|
|IO-018|ENV|P|inputs/PMPChecker/PMPChecker.sv:21|I/1|Generated|io_check_env_pmp_2_cfg_x|实时|E-RTL-PORTS|
|IO-019|ENV|P|inputs/PMPChecker/PMPChecker.sv:22|I/1|Generated|io_check_env_pmp_2_cfg_w|实时|E-RTL-PORTS|
|IO-020|ENV|P|inputs/PMPChecker/PMPChecker.sv:23|I/1|Generated|io_check_env_pmp_2_cfg_r|实时|E-RTL-PORTS|
|IO-021|ENV|P|inputs/PMPChecker/PMPChecker.sv:24|I/46|Generated|io_check_env_pmp_2_addr|实时|E-RTL-PORTS|
|IO-022|ENV|P|inputs/PMPChecker/PMPChecker.sv:25|I/48|Generated|io_check_env_pmp_2_mask|实时|E-RTL-PORTS|
|IO-023|ENV|P|inputs/PMPChecker/PMPChecker.sv:26|I/1|Generated|io_check_env_pmp_3_cfg_l|实时|E-RTL-PORTS|
|IO-024|ENV|P|inputs/PMPChecker/PMPChecker.sv:27|I/2|Generated|io_check_env_pmp_3_cfg_a|实时|E-RTL-PORTS|
|IO-025|ENV|P|inputs/PMPChecker/PMPChecker.sv:28|I/1|Generated|io_check_env_pmp_3_cfg_x|实时|E-RTL-PORTS|
|IO-026|ENV|P|inputs/PMPChecker/PMPChecker.sv:29|I/1|Generated|io_check_env_pmp_3_cfg_w|实时|E-RTL-PORTS|
|IO-027|ENV|P|inputs/PMPChecker/PMPChecker.sv:30|I/1|Generated|io_check_env_pmp_3_cfg_r|实时|E-RTL-PORTS|
|IO-028|ENV|P|inputs/PMPChecker/PMPChecker.sv:31|I/46|Generated|io_check_env_pmp_3_addr|实时|E-RTL-PORTS|
|IO-029|ENV|P|inputs/PMPChecker/PMPChecker.sv:32|I/48|Generated|io_check_env_pmp_3_mask|实时|E-RTL-PORTS|
|IO-030|ENV|P|inputs/PMPChecker/PMPChecker.sv:33|I/1|Generated|io_check_env_pmp_4_cfg_l|实时|E-RTL-PORTS|
|IO-031|ENV|P|inputs/PMPChecker/PMPChecker.sv:34|I/2|Generated|io_check_env_pmp_4_cfg_a|实时|E-RTL-PORTS|
|IO-032|ENV|P|inputs/PMPChecker/PMPChecker.sv:35|I/1|Generated|io_check_env_pmp_4_cfg_x|实时|E-RTL-PORTS|
|IO-033|ENV|P|inputs/PMPChecker/PMPChecker.sv:36|I/1|Generated|io_check_env_pmp_4_cfg_w|实时|E-RTL-PORTS|
|IO-034|ENV|P|inputs/PMPChecker/PMPChecker.sv:37|I/1|Generated|io_check_env_pmp_4_cfg_r|实时|E-RTL-PORTS|
|IO-035|ENV|P|inputs/PMPChecker/PMPChecker.sv:38|I/46|Generated|io_check_env_pmp_4_addr|实时|E-RTL-PORTS|
|IO-036|ENV|P|inputs/PMPChecker/PMPChecker.sv:39|I/48|Generated|io_check_env_pmp_4_mask|实时|E-RTL-PORTS|
|IO-037|ENV|P|inputs/PMPChecker/PMPChecker.sv:40|I/1|Generated|io_check_env_pmp_5_cfg_l|实时|E-RTL-PORTS|
|IO-038|ENV|P|inputs/PMPChecker/PMPChecker.sv:41|I/2|Generated|io_check_env_pmp_5_cfg_a|实时|E-RTL-PORTS|
|IO-039|ENV|P|inputs/PMPChecker/PMPChecker.sv:42|I/1|Generated|io_check_env_pmp_5_cfg_x|实时|E-RTL-PORTS|
|IO-040|ENV|P|inputs/PMPChecker/PMPChecker.sv:43|I/1|Generated|io_check_env_pmp_5_cfg_w|实时|E-RTL-PORTS|
|IO-041|ENV|P|inputs/PMPChecker/PMPChecker.sv:44|I/1|Generated|io_check_env_pmp_5_cfg_r|实时|E-RTL-PORTS|
|IO-042|ENV|P|inputs/PMPChecker/PMPChecker.sv:45|I/46|Generated|io_check_env_pmp_5_addr|实时|E-RTL-PORTS|
|IO-043|ENV|P|inputs/PMPChecker/PMPChecker.sv:46|I/48|Generated|io_check_env_pmp_5_mask|实时|E-RTL-PORTS|
|IO-044|ENV|P|inputs/PMPChecker/PMPChecker.sv:47|I/1|Generated|io_check_env_pmp_6_cfg_l|实时|E-RTL-PORTS|
|IO-045|ENV|P|inputs/PMPChecker/PMPChecker.sv:48|I/2|Generated|io_check_env_pmp_6_cfg_a|实时|E-RTL-PORTS|
|IO-046|ENV|P|inputs/PMPChecker/PMPChecker.sv:49|I/1|Generated|io_check_env_pmp_6_cfg_x|实时|E-RTL-PORTS|
|IO-047|ENV|P|inputs/PMPChecker/PMPChecker.sv:50|I/1|Generated|io_check_env_pmp_6_cfg_w|实时|E-RTL-PORTS|
|IO-048|ENV|P|inputs/PMPChecker/PMPChecker.sv:51|I/1|Generated|io_check_env_pmp_6_cfg_r|实时|E-RTL-PORTS|
|IO-049|ENV|P|inputs/PMPChecker/PMPChecker.sv:52|I/46|Generated|io_check_env_pmp_6_addr|实时|E-RTL-PORTS|
|IO-050|ENV|P|inputs/PMPChecker/PMPChecker.sv:53|I/48|Generated|io_check_env_pmp_6_mask|实时|E-RTL-PORTS|
|IO-051|ENV|P|inputs/PMPChecker/PMPChecker.sv:54|I/1|Generated|io_check_env_pmp_7_cfg_l|实时|E-RTL-PORTS|
|IO-052|ENV|P|inputs/PMPChecker/PMPChecker.sv:55|I/2|Generated|io_check_env_pmp_7_cfg_a|实时|E-RTL-PORTS|
|IO-053|ENV|P|inputs/PMPChecker/PMPChecker.sv:56|I/1|Generated|io_check_env_pmp_7_cfg_x|实时|E-RTL-PORTS|
|IO-054|ENV|P|inputs/PMPChecker/PMPChecker.sv:57|I/1|Generated|io_check_env_pmp_7_cfg_w|实时|E-RTL-PORTS|
|IO-055|ENV|P|inputs/PMPChecker/PMPChecker.sv:58|I/1|Generated|io_check_env_pmp_7_cfg_r|实时|E-RTL-PORTS|
|IO-056|ENV|P|inputs/PMPChecker/PMPChecker.sv:59|I/46|Generated|io_check_env_pmp_7_addr|实时|E-RTL-PORTS|
|IO-057|ENV|P|inputs/PMPChecker/PMPChecker.sv:60|I/48|Generated|io_check_env_pmp_7_mask|实时|E-RTL-PORTS|
|IO-058|ENV|P|inputs/PMPChecker/PMPChecker.sv:61|I/1|Generated|io_check_env_pmp_8_cfg_l|实时|E-RTL-PORTS|
|IO-059|ENV|P|inputs/PMPChecker/PMPChecker.sv:62|I/2|Generated|io_check_env_pmp_8_cfg_a|实时|E-RTL-PORTS|
|IO-060|ENV|P|inputs/PMPChecker/PMPChecker.sv:63|I/1|Generated|io_check_env_pmp_8_cfg_x|实时|E-RTL-PORTS|
|IO-061|ENV|P|inputs/PMPChecker/PMPChecker.sv:64|I/1|Generated|io_check_env_pmp_8_cfg_w|实时|E-RTL-PORTS|
|IO-062|ENV|P|inputs/PMPChecker/PMPChecker.sv:65|I/1|Generated|io_check_env_pmp_8_cfg_r|实时|E-RTL-PORTS|
|IO-063|ENV|P|inputs/PMPChecker/PMPChecker.sv:66|I/46|Generated|io_check_env_pmp_8_addr|实时|E-RTL-PORTS|
|IO-064|ENV|P|inputs/PMPChecker/PMPChecker.sv:67|I/48|Generated|io_check_env_pmp_8_mask|实时|E-RTL-PORTS|
|IO-065|ENV|P|inputs/PMPChecker/PMPChecker.sv:68|I/1|Generated|io_check_env_pmp_9_cfg_l|实时|E-RTL-PORTS|
|IO-066|ENV|P|inputs/PMPChecker/PMPChecker.sv:69|I/2|Generated|io_check_env_pmp_9_cfg_a|实时|E-RTL-PORTS|
|IO-067|ENV|P|inputs/PMPChecker/PMPChecker.sv:70|I/1|Generated|io_check_env_pmp_9_cfg_x|实时|E-RTL-PORTS|
|IO-068|ENV|P|inputs/PMPChecker/PMPChecker.sv:71|I/1|Generated|io_check_env_pmp_9_cfg_w|实时|E-RTL-PORTS|
|IO-069|ENV|P|inputs/PMPChecker/PMPChecker.sv:72|I/1|Generated|io_check_env_pmp_9_cfg_r|实时|E-RTL-PORTS|
|IO-070|ENV|P|inputs/PMPChecker/PMPChecker.sv:73|I/46|Generated|io_check_env_pmp_9_addr|实时|E-RTL-PORTS|
|IO-071|ENV|P|inputs/PMPChecker/PMPChecker.sv:74|I/48|Generated|io_check_env_pmp_9_mask|实时|E-RTL-PORTS|
|IO-072|ENV|P|inputs/PMPChecker/PMPChecker.sv:75|I/1|Generated|io_check_env_pmp_10_cfg_l|实时|E-RTL-PORTS|
|IO-073|ENV|P|inputs/PMPChecker/PMPChecker.sv:76|I/2|Generated|io_check_env_pmp_10_cfg_a|实时|E-RTL-PORTS|
|IO-074|ENV|P|inputs/PMPChecker/PMPChecker.sv:77|I/1|Generated|io_check_env_pmp_10_cfg_x|实时|E-RTL-PORTS|
|IO-075|ENV|P|inputs/PMPChecker/PMPChecker.sv:78|I/1|Generated|io_check_env_pmp_10_cfg_w|实时|E-RTL-PORTS|
|IO-076|ENV|P|inputs/PMPChecker/PMPChecker.sv:79|I/1|Generated|io_check_env_pmp_10_cfg_r|实时|E-RTL-PORTS|
|IO-077|ENV|P|inputs/PMPChecker/PMPChecker.sv:80|I/46|Generated|io_check_env_pmp_10_addr|实时|E-RTL-PORTS|
|IO-078|ENV|P|inputs/PMPChecker/PMPChecker.sv:81|I/48|Generated|io_check_env_pmp_10_mask|实时|E-RTL-PORTS|
|IO-079|ENV|P|inputs/PMPChecker/PMPChecker.sv:82|I/1|Generated|io_check_env_pmp_11_cfg_l|实时|E-RTL-PORTS|
|IO-080|ENV|P|inputs/PMPChecker/PMPChecker.sv:83|I/2|Generated|io_check_env_pmp_11_cfg_a|实时|E-RTL-PORTS|
|IO-081|ENV|P|inputs/PMPChecker/PMPChecker.sv:84|I/1|Generated|io_check_env_pmp_11_cfg_x|实时|E-RTL-PORTS|
|IO-082|ENV|P|inputs/PMPChecker/PMPChecker.sv:85|I/1|Generated|io_check_env_pmp_11_cfg_w|实时|E-RTL-PORTS|
|IO-083|ENV|P|inputs/PMPChecker/PMPChecker.sv:86|I/1|Generated|io_check_env_pmp_11_cfg_r|实时|E-RTL-PORTS|
|IO-084|ENV|P|inputs/PMPChecker/PMPChecker.sv:87|I/46|Generated|io_check_env_pmp_11_addr|实时|E-RTL-PORTS|
|IO-085|ENV|P|inputs/PMPChecker/PMPChecker.sv:88|I/48|Generated|io_check_env_pmp_11_mask|实时|E-RTL-PORTS|
|IO-086|ENV|P|inputs/PMPChecker/PMPChecker.sv:89|I/1|Generated|io_check_env_pmp_12_cfg_l|实时|E-RTL-PORTS|
|IO-087|ENV|P|inputs/PMPChecker/PMPChecker.sv:90|I/2|Generated|io_check_env_pmp_12_cfg_a|实时|E-RTL-PORTS|
|IO-088|ENV|P|inputs/PMPChecker/PMPChecker.sv:91|I/1|Generated|io_check_env_pmp_12_cfg_x|实时|E-RTL-PORTS|
|IO-089|ENV|P|inputs/PMPChecker/PMPChecker.sv:92|I/1|Generated|io_check_env_pmp_12_cfg_w|实时|E-RTL-PORTS|
|IO-090|ENV|P|inputs/PMPChecker/PMPChecker.sv:93|I/1|Generated|io_check_env_pmp_12_cfg_r|实时|E-RTL-PORTS|
|IO-091|ENV|P|inputs/PMPChecker/PMPChecker.sv:94|I/46|Generated|io_check_env_pmp_12_addr|实时|E-RTL-PORTS|
|IO-092|ENV|P|inputs/PMPChecker/PMPChecker.sv:95|I/48|Generated|io_check_env_pmp_12_mask|实时|E-RTL-PORTS|
|IO-093|ENV|P|inputs/PMPChecker/PMPChecker.sv:96|I/1|Generated|io_check_env_pmp_13_cfg_l|实时|E-RTL-PORTS|
|IO-094|ENV|P|inputs/PMPChecker/PMPChecker.sv:97|I/2|Generated|io_check_env_pmp_13_cfg_a|实时|E-RTL-PORTS|
|IO-095|ENV|P|inputs/PMPChecker/PMPChecker.sv:98|I/1|Generated|io_check_env_pmp_13_cfg_x|实时|E-RTL-PORTS|
|IO-096|ENV|P|inputs/PMPChecker/PMPChecker.sv:99|I/1|Generated|io_check_env_pmp_13_cfg_w|实时|E-RTL-PORTS|
|IO-097|ENV|P|inputs/PMPChecker/PMPChecker.sv:100|I/1|Generated|io_check_env_pmp_13_cfg_r|实时|E-RTL-PORTS|
|IO-098|ENV|P|inputs/PMPChecker/PMPChecker.sv:101|I/46|Generated|io_check_env_pmp_13_addr|实时|E-RTL-PORTS|
|IO-099|ENV|P|inputs/PMPChecker/PMPChecker.sv:102|I/48|Generated|io_check_env_pmp_13_mask|实时|E-RTL-PORTS|
|IO-100|ENV|P|inputs/PMPChecker/PMPChecker.sv:103|I/1|Generated|io_check_env_pmp_14_cfg_l|实时|E-RTL-PORTS|
|IO-101|ENV|P|inputs/PMPChecker/PMPChecker.sv:104|I/2|Generated|io_check_env_pmp_14_cfg_a|实时|E-RTL-PORTS|
|IO-102|ENV|P|inputs/PMPChecker/PMPChecker.sv:105|I/1|Generated|io_check_env_pmp_14_cfg_x|实时|E-RTL-PORTS|
|IO-103|ENV|P|inputs/PMPChecker/PMPChecker.sv:106|I/1|Generated|io_check_env_pmp_14_cfg_w|实时|E-RTL-PORTS|
|IO-104|ENV|P|inputs/PMPChecker/PMPChecker.sv:107|I/1|Generated|io_check_env_pmp_14_cfg_r|实时|E-RTL-PORTS|
|IO-105|ENV|P|inputs/PMPChecker/PMPChecker.sv:108|I/46|Generated|io_check_env_pmp_14_addr|实时|E-RTL-PORTS|
|IO-106|ENV|P|inputs/PMPChecker/PMPChecker.sv:109|I/48|Generated|io_check_env_pmp_14_mask|实时|E-RTL-PORTS|
|IO-107|ENV|P|inputs/PMPChecker/PMPChecker.sv:110|I/1|Generated|io_check_env_pmp_15_cfg_l|实时|E-RTL-PORTS|
|IO-108|ENV|P|inputs/PMPChecker/PMPChecker.sv:111|I/2|Generated|io_check_env_pmp_15_cfg_a|实时|E-RTL-PORTS|
|IO-109|ENV|P|inputs/PMPChecker/PMPChecker.sv:112|I/1|Generated|io_check_env_pmp_15_cfg_x|实时|E-RTL-PORTS|
|IO-110|ENV|P|inputs/PMPChecker/PMPChecker.sv:113|I/1|Generated|io_check_env_pmp_15_cfg_w|实时|E-RTL-PORTS|
|IO-111|ENV|P|inputs/PMPChecker/PMPChecker.sv:114|I/1|Generated|io_check_env_pmp_15_cfg_r|实时|E-RTL-PORTS|
|IO-112|ENV|P|inputs/PMPChecker/PMPChecker.sv:115|I/46|Generated|io_check_env_pmp_15_addr|实时|E-RTL-PORTS|
|IO-113|ENV|P|inputs/PMPChecker/PMPChecker.sv:116|I/48|Generated|io_check_env_pmp_15_mask|实时|E-RTL-PORTS|
|IO-114|ENV|P|inputs/PMPChecker/PMPChecker.sv:117|I/1|Generated|io_check_env_pmp_16_cfg_l|实时|E-RTL-PORTS|
|IO-115|ENV|P|inputs/PMPChecker/PMPChecker.sv:118|I/2|Generated|io_check_env_pmp_16_cfg_a|实时|E-RTL-PORTS|
|IO-116|ENV|P|inputs/PMPChecker/PMPChecker.sv:119|I/1|Generated|io_check_env_pmp_16_cfg_x|实时|E-RTL-PORTS|
|IO-117|ENV|P|inputs/PMPChecker/PMPChecker.sv:120|I/1|Generated|io_check_env_pmp_16_cfg_w|实时|E-RTL-PORTS|
|IO-118|ENV|P|inputs/PMPChecker/PMPChecker.sv:121|I/1|Generated|io_check_env_pmp_16_cfg_r|实时|E-RTL-PORTS|
|IO-119|ENV|P|inputs/PMPChecker/PMPChecker.sv:122|I/46|Generated|io_check_env_pmp_16_addr|实时|E-RTL-PORTS|
|IO-120|ENV|P|inputs/PMPChecker/PMPChecker.sv:123|I/48|Generated|io_check_env_pmp_16_mask|实时|E-RTL-PORTS|
|IO-121|ENV|P|inputs/PMPChecker/PMPChecker.sv:124|I/1|Generated|io_check_env_pmp_17_cfg_l|实时|E-RTL-PORTS|
|IO-122|ENV|P|inputs/PMPChecker/PMPChecker.sv:125|I/2|Generated|io_check_env_pmp_17_cfg_a|实时|E-RTL-PORTS|
|IO-123|ENV|P|inputs/PMPChecker/PMPChecker.sv:126|I/1|Generated|io_check_env_pmp_17_cfg_x|实时|E-RTL-PORTS|
|IO-124|ENV|P|inputs/PMPChecker/PMPChecker.sv:127|I/1|Generated|io_check_env_pmp_17_cfg_w|实时|E-RTL-PORTS|
|IO-125|ENV|P|inputs/PMPChecker/PMPChecker.sv:128|I/1|Generated|io_check_env_pmp_17_cfg_r|实时|E-RTL-PORTS|
|IO-126|ENV|P|inputs/PMPChecker/PMPChecker.sv:129|I/46|Generated|io_check_env_pmp_17_addr|实时|E-RTL-PORTS|
|IO-127|ENV|P|inputs/PMPChecker/PMPChecker.sv:130|I/48|Generated|io_check_env_pmp_17_mask|实时|E-RTL-PORTS|
|IO-128|ENV|P|inputs/PMPChecker/PMPChecker.sv:131|I/1|Generated|io_check_env_pmp_18_cfg_l|实时|E-RTL-PORTS|
|IO-129|ENV|P|inputs/PMPChecker/PMPChecker.sv:132|I/2|Generated|io_check_env_pmp_18_cfg_a|实时|E-RTL-PORTS|
|IO-130|ENV|P|inputs/PMPChecker/PMPChecker.sv:133|I/1|Generated|io_check_env_pmp_18_cfg_x|实时|E-RTL-PORTS|
|IO-131|ENV|P|inputs/PMPChecker/PMPChecker.sv:134|I/1|Generated|io_check_env_pmp_18_cfg_w|实时|E-RTL-PORTS|
|IO-132|ENV|P|inputs/PMPChecker/PMPChecker.sv:135|I/1|Generated|io_check_env_pmp_18_cfg_r|实时|E-RTL-PORTS|
|IO-133|ENV|P|inputs/PMPChecker/PMPChecker.sv:136|I/46|Generated|io_check_env_pmp_18_addr|实时|E-RTL-PORTS|
|IO-134|ENV|P|inputs/PMPChecker/PMPChecker.sv:137|I/48|Generated|io_check_env_pmp_18_mask|实时|E-RTL-PORTS|
|IO-135|ENV|P|inputs/PMPChecker/PMPChecker.sv:138|I/1|Generated|io_check_env_pmp_19_cfg_l|实时|E-RTL-PORTS|
|IO-136|ENV|P|inputs/PMPChecker/PMPChecker.sv:139|I/2|Generated|io_check_env_pmp_19_cfg_a|实时|E-RTL-PORTS|
|IO-137|ENV|P|inputs/PMPChecker/PMPChecker.sv:140|I/1|Generated|io_check_env_pmp_19_cfg_x|实时|E-RTL-PORTS|
|IO-138|ENV|P|inputs/PMPChecker/PMPChecker.sv:141|I/1|Generated|io_check_env_pmp_19_cfg_w|实时|E-RTL-PORTS|
|IO-139|ENV|P|inputs/PMPChecker/PMPChecker.sv:142|I/1|Generated|io_check_env_pmp_19_cfg_r|实时|E-RTL-PORTS|
|IO-140|ENV|P|inputs/PMPChecker/PMPChecker.sv:143|I/46|Generated|io_check_env_pmp_19_addr|实时|E-RTL-PORTS|
|IO-141|ENV|P|inputs/PMPChecker/PMPChecker.sv:144|I/48|Generated|io_check_env_pmp_19_mask|实时|E-RTL-PORTS|
|IO-142|ENV|P|inputs/PMPChecker/PMPChecker.sv:145|I/1|Generated|io_check_env_pmp_20_cfg_l|实时|E-RTL-PORTS|
|IO-143|ENV|P|inputs/PMPChecker/PMPChecker.sv:146|I/2|Generated|io_check_env_pmp_20_cfg_a|实时|E-RTL-PORTS|
|IO-144|ENV|P|inputs/PMPChecker/PMPChecker.sv:147|I/1|Generated|io_check_env_pmp_20_cfg_x|实时|E-RTL-PORTS|
|IO-145|ENV|P|inputs/PMPChecker/PMPChecker.sv:148|I/1|Generated|io_check_env_pmp_20_cfg_w|实时|E-RTL-PORTS|
|IO-146|ENV|P|inputs/PMPChecker/PMPChecker.sv:149|I/1|Generated|io_check_env_pmp_20_cfg_r|实时|E-RTL-PORTS|
|IO-147|ENV|P|inputs/PMPChecker/PMPChecker.sv:150|I/46|Generated|io_check_env_pmp_20_addr|实时|E-RTL-PORTS|
|IO-148|ENV|P|inputs/PMPChecker/PMPChecker.sv:151|I/48|Generated|io_check_env_pmp_20_mask|实时|E-RTL-PORTS|
|IO-149|ENV|P|inputs/PMPChecker/PMPChecker.sv:152|I/1|Generated|io_check_env_pmp_21_cfg_l|实时|E-RTL-PORTS|
|IO-150|ENV|P|inputs/PMPChecker/PMPChecker.sv:153|I/2|Generated|io_check_env_pmp_21_cfg_a|实时|E-RTL-PORTS|
|IO-151|ENV|P|inputs/PMPChecker/PMPChecker.sv:154|I/1|Generated|io_check_env_pmp_21_cfg_x|实时|E-RTL-PORTS|
|IO-152|ENV|P|inputs/PMPChecker/PMPChecker.sv:155|I/1|Generated|io_check_env_pmp_21_cfg_w|实时|E-RTL-PORTS|
|IO-153|ENV|P|inputs/PMPChecker/PMPChecker.sv:156|I/1|Generated|io_check_env_pmp_21_cfg_r|实时|E-RTL-PORTS|
|IO-154|ENV|P|inputs/PMPChecker/PMPChecker.sv:157|I/46|Generated|io_check_env_pmp_21_addr|实时|E-RTL-PORTS|
|IO-155|ENV|P|inputs/PMPChecker/PMPChecker.sv:158|I/48|Generated|io_check_env_pmp_21_mask|实时|E-RTL-PORTS|
|IO-156|ENV|P|inputs/PMPChecker/PMPChecker.sv:159|I/1|Generated|io_check_env_pmp_22_cfg_l|实时|E-RTL-PORTS|
|IO-157|ENV|P|inputs/PMPChecker/PMPChecker.sv:160|I/2|Generated|io_check_env_pmp_22_cfg_a|实时|E-RTL-PORTS|
|IO-158|ENV|P|inputs/PMPChecker/PMPChecker.sv:161|I/1|Generated|io_check_env_pmp_22_cfg_x|实时|E-RTL-PORTS|
|IO-159|ENV|P|inputs/PMPChecker/PMPChecker.sv:162|I/1|Generated|io_check_env_pmp_22_cfg_w|实时|E-RTL-PORTS|
|IO-160|ENV|P|inputs/PMPChecker/PMPChecker.sv:163|I/1|Generated|io_check_env_pmp_22_cfg_r|实时|E-RTL-PORTS|
|IO-161|ENV|P|inputs/PMPChecker/PMPChecker.sv:164|I/46|Generated|io_check_env_pmp_22_addr|实时|E-RTL-PORTS|
|IO-162|ENV|P|inputs/PMPChecker/PMPChecker.sv:165|I/48|Generated|io_check_env_pmp_22_mask|实时|E-RTL-PORTS|
|IO-163|ENV|P|inputs/PMPChecker/PMPChecker.sv:166|I/1|Generated|io_check_env_pmp_23_cfg_l|实时|E-RTL-PORTS|
|IO-164|ENV|P|inputs/PMPChecker/PMPChecker.sv:167|I/2|Generated|io_check_env_pmp_23_cfg_a|实时|E-RTL-PORTS|
|IO-165|ENV|P|inputs/PMPChecker/PMPChecker.sv:168|I/1|Generated|io_check_env_pmp_23_cfg_x|实时|E-RTL-PORTS|
|IO-166|ENV|P|inputs/PMPChecker/PMPChecker.sv:169|I/1|Generated|io_check_env_pmp_23_cfg_w|实时|E-RTL-PORTS|
|IO-167|ENV|P|inputs/PMPChecker/PMPChecker.sv:170|I/1|Generated|io_check_env_pmp_23_cfg_r|实时|E-RTL-PORTS|
|IO-168|ENV|P|inputs/PMPChecker/PMPChecker.sv:171|I/46|Generated|io_check_env_pmp_23_addr|实时|E-RTL-PORTS|
|IO-169|ENV|P|inputs/PMPChecker/PMPChecker.sv:172|I/48|Generated|io_check_env_pmp_23_mask|实时|E-RTL-PORTS|
|IO-170|ENV|P|inputs/PMPChecker/PMPChecker.sv:173|I/1|Generated|io_check_env_pmp_24_cfg_l|实时|E-RTL-PORTS|
|IO-171|ENV|P|inputs/PMPChecker/PMPChecker.sv:174|I/2|Generated|io_check_env_pmp_24_cfg_a|实时|E-RTL-PORTS|
|IO-172|ENV|P|inputs/PMPChecker/PMPChecker.sv:175|I/1|Generated|io_check_env_pmp_24_cfg_x|实时|E-RTL-PORTS|
|IO-173|ENV|P|inputs/PMPChecker/PMPChecker.sv:176|I/1|Generated|io_check_env_pmp_24_cfg_w|实时|E-RTL-PORTS|
|IO-174|ENV|P|inputs/PMPChecker/PMPChecker.sv:177|I/1|Generated|io_check_env_pmp_24_cfg_r|实时|E-RTL-PORTS|
|IO-175|ENV|P|inputs/PMPChecker/PMPChecker.sv:178|I/46|Generated|io_check_env_pmp_24_addr|实时|E-RTL-PORTS|
|IO-176|ENV|P|inputs/PMPChecker/PMPChecker.sv:179|I/48|Generated|io_check_env_pmp_24_mask|实时|E-RTL-PORTS|
|IO-177|ENV|P|inputs/PMPChecker/PMPChecker.sv:180|I/1|Generated|io_check_env_pmp_25_cfg_l|实时|E-RTL-PORTS|
|IO-178|ENV|P|inputs/PMPChecker/PMPChecker.sv:181|I/2|Generated|io_check_env_pmp_25_cfg_a|实时|E-RTL-PORTS|
|IO-179|ENV|P|inputs/PMPChecker/PMPChecker.sv:182|I/1|Generated|io_check_env_pmp_25_cfg_x|实时|E-RTL-PORTS|
|IO-180|ENV|P|inputs/PMPChecker/PMPChecker.sv:183|I/1|Generated|io_check_env_pmp_25_cfg_w|实时|E-RTL-PORTS|
|IO-181|ENV|P|inputs/PMPChecker/PMPChecker.sv:184|I/1|Generated|io_check_env_pmp_25_cfg_r|实时|E-RTL-PORTS|
|IO-182|ENV|P|inputs/PMPChecker/PMPChecker.sv:185|I/46|Generated|io_check_env_pmp_25_addr|实时|E-RTL-PORTS|
|IO-183|ENV|P|inputs/PMPChecker/PMPChecker.sv:186|I/48|Generated|io_check_env_pmp_25_mask|实时|E-RTL-PORTS|
|IO-184|ENV|P|inputs/PMPChecker/PMPChecker.sv:187|I/1|Generated|io_check_env_pmp_26_cfg_l|实时|E-RTL-PORTS|
|IO-185|ENV|P|inputs/PMPChecker/PMPChecker.sv:188|I/2|Generated|io_check_env_pmp_26_cfg_a|实时|E-RTL-PORTS|
|IO-186|ENV|P|inputs/PMPChecker/PMPChecker.sv:189|I/1|Generated|io_check_env_pmp_26_cfg_x|实时|E-RTL-PORTS|
|IO-187|ENV|P|inputs/PMPChecker/PMPChecker.sv:190|I/1|Generated|io_check_env_pmp_26_cfg_w|实时|E-RTL-PORTS|
|IO-188|ENV|P|inputs/PMPChecker/PMPChecker.sv:191|I/1|Generated|io_check_env_pmp_26_cfg_r|实时|E-RTL-PORTS|
|IO-189|ENV|P|inputs/PMPChecker/PMPChecker.sv:192|I/46|Generated|io_check_env_pmp_26_addr|实时|E-RTL-PORTS|
|IO-190|ENV|P|inputs/PMPChecker/PMPChecker.sv:193|I/48|Generated|io_check_env_pmp_26_mask|实时|E-RTL-PORTS|
|IO-191|ENV|P|inputs/PMPChecker/PMPChecker.sv:194|I/1|Generated|io_check_env_pmp_27_cfg_l|实时|E-RTL-PORTS|
|IO-192|ENV|P|inputs/PMPChecker/PMPChecker.sv:195|I/2|Generated|io_check_env_pmp_27_cfg_a|实时|E-RTL-PORTS|
|IO-193|ENV|P|inputs/PMPChecker/PMPChecker.sv:196|I/1|Generated|io_check_env_pmp_27_cfg_x|实时|E-RTL-PORTS|
|IO-194|ENV|P|inputs/PMPChecker/PMPChecker.sv:197|I/1|Generated|io_check_env_pmp_27_cfg_w|实时|E-RTL-PORTS|
|IO-195|ENV|P|inputs/PMPChecker/PMPChecker.sv:198|I/1|Generated|io_check_env_pmp_27_cfg_r|实时|E-RTL-PORTS|
|IO-196|ENV|P|inputs/PMPChecker/PMPChecker.sv:199|I/46|Generated|io_check_env_pmp_27_addr|实时|E-RTL-PORTS|
|IO-197|ENV|P|inputs/PMPChecker/PMPChecker.sv:200|I/48|Generated|io_check_env_pmp_27_mask|实时|E-RTL-PORTS|
|IO-198|ENV|P|inputs/PMPChecker/PMPChecker.sv:201|I/1|Generated|io_check_env_pmp_28_cfg_l|实时|E-RTL-PORTS|
|IO-199|ENV|P|inputs/PMPChecker/PMPChecker.sv:202|I/2|Generated|io_check_env_pmp_28_cfg_a|实时|E-RTL-PORTS|
|IO-200|ENV|P|inputs/PMPChecker/PMPChecker.sv:203|I/1|Generated|io_check_env_pmp_28_cfg_x|实时|E-RTL-PORTS|
|IO-201|ENV|P|inputs/PMPChecker/PMPChecker.sv:204|I/1|Generated|io_check_env_pmp_28_cfg_w|实时|E-RTL-PORTS|
|IO-202|ENV|P|inputs/PMPChecker/PMPChecker.sv:205|I/1|Generated|io_check_env_pmp_28_cfg_r|实时|E-RTL-PORTS|
|IO-203|ENV|P|inputs/PMPChecker/PMPChecker.sv:206|I/46|Generated|io_check_env_pmp_28_addr|实时|E-RTL-PORTS|
|IO-204|ENV|P|inputs/PMPChecker/PMPChecker.sv:207|I/48|Generated|io_check_env_pmp_28_mask|实时|E-RTL-PORTS|
|IO-205|ENV|P|inputs/PMPChecker/PMPChecker.sv:208|I/1|Generated|io_check_env_pmp_29_cfg_l|实时|E-RTL-PORTS|
|IO-206|ENV|P|inputs/PMPChecker/PMPChecker.sv:209|I/2|Generated|io_check_env_pmp_29_cfg_a|实时|E-RTL-PORTS|
|IO-207|ENV|P|inputs/PMPChecker/PMPChecker.sv:210|I/1|Generated|io_check_env_pmp_29_cfg_x|实时|E-RTL-PORTS|
|IO-208|ENV|P|inputs/PMPChecker/PMPChecker.sv:211|I/1|Generated|io_check_env_pmp_29_cfg_w|实时|E-RTL-PORTS|
|IO-209|ENV|P|inputs/PMPChecker/PMPChecker.sv:212|I/1|Generated|io_check_env_pmp_29_cfg_r|实时|E-RTL-PORTS|
|IO-210|ENV|P|inputs/PMPChecker/PMPChecker.sv:213|I/46|Generated|io_check_env_pmp_29_addr|实时|E-RTL-PORTS|
|IO-211|ENV|P|inputs/PMPChecker/PMPChecker.sv:214|I/48|Generated|io_check_env_pmp_29_mask|实时|E-RTL-PORTS|
|IO-212|ENV|P|inputs/PMPChecker/PMPChecker.sv:215|I/1|Generated|io_check_env_pmp_30_cfg_l|实时|E-RTL-PORTS|
|IO-213|ENV|P|inputs/PMPChecker/PMPChecker.sv:216|I/2|Generated|io_check_env_pmp_30_cfg_a|实时|E-RTL-PORTS|
|IO-214|ENV|P|inputs/PMPChecker/PMPChecker.sv:217|I/1|Generated|io_check_env_pmp_30_cfg_x|实时|E-RTL-PORTS|
|IO-215|ENV|P|inputs/PMPChecker/PMPChecker.sv:218|I/1|Generated|io_check_env_pmp_30_cfg_w|实时|E-RTL-PORTS|
|IO-216|ENV|P|inputs/PMPChecker/PMPChecker.sv:219|I/1|Generated|io_check_env_pmp_30_cfg_r|实时|E-RTL-PORTS|
|IO-217|ENV|P|inputs/PMPChecker/PMPChecker.sv:220|I/46|Generated|io_check_env_pmp_30_addr|实时|E-RTL-PORTS|
|IO-218|ENV|P|inputs/PMPChecker/PMPChecker.sv:221|I/48|Generated|io_check_env_pmp_30_mask|实时|E-RTL-PORTS|
|IO-219|ENV|P|inputs/PMPChecker/PMPChecker.sv:222|I/1|Generated|io_check_env_pmp_31_cfg_l|实时|E-RTL-PORTS|
|IO-220|ENV|P|inputs/PMPChecker/PMPChecker.sv:223|I/2|Generated|io_check_env_pmp_31_cfg_a|实时|E-RTL-PORTS|
|IO-221|ENV|P|inputs/PMPChecker/PMPChecker.sv:224|I/1|Generated|io_check_env_pmp_31_cfg_x|实时|E-RTL-PORTS|
|IO-222|ENV|P|inputs/PMPChecker/PMPChecker.sv:225|I/1|Generated|io_check_env_pmp_31_cfg_w|实时|E-RTL-PORTS|
|IO-223|ENV|P|inputs/PMPChecker/PMPChecker.sv:226|I/1|Generated|io_check_env_pmp_31_cfg_r|实时|E-RTL-PORTS|
|IO-224|ENV|P|inputs/PMPChecker/PMPChecker.sv:227|I/46|Generated|io_check_env_pmp_31_addr|实时|E-RTL-PORTS|
|IO-225|ENV|P|inputs/PMPChecker/PMPChecker.sv:228|I/48|Generated|io_check_env_pmp_31_mask|实时|E-RTL-PORTS|
|IO-226|ENV|A|inputs/PMPChecker/PMPChecker.sv:229|I/1|Generated|io_check_env_pma_0_cfg_c|实时|E-RTL-PORTS|
|IO-227|ENV|A|inputs/PMPChecker/PMPChecker.sv:230|I/1|Generated|io_check_env_pma_0_cfg_atomic|实时|E-RTL-PORTS|
|IO-228|ENV|A|inputs/PMPChecker/PMPChecker.sv:231|I/2|Generated|io_check_env_pma_0_cfg_a|实时|E-RTL-PORTS|
|IO-229|ENV|A|inputs/PMPChecker/PMPChecker.sv:232|I/1|Generated|io_check_env_pma_0_cfg_x|实时|E-RTL-PORTS|
|IO-230|ENV|A|inputs/PMPChecker/PMPChecker.sv:233|I/1|Generated|io_check_env_pma_0_cfg_w|实时|E-RTL-PORTS|
|IO-231|ENV|A|inputs/PMPChecker/PMPChecker.sv:234|I/1|Generated|io_check_env_pma_0_cfg_r|实时|E-RTL-PORTS|
|IO-232|ENV|A|inputs/PMPChecker/PMPChecker.sv:235|I/46|Generated|io_check_env_pma_0_addr|实时|E-RTL-PORTS|
|IO-233|ENV|A|inputs/PMPChecker/PMPChecker.sv:236|I/48|Generated|io_check_env_pma_0_mask|实时|E-RTL-PORTS|
|IO-234|ENV|A|inputs/PMPChecker/PMPChecker.sv:237|I/1|Generated|io_check_env_pma_1_cfg_c|实时|E-RTL-PORTS|
|IO-235|ENV|A|inputs/PMPChecker/PMPChecker.sv:238|I/1|Generated|io_check_env_pma_1_cfg_atomic|实时|E-RTL-PORTS|
|IO-236|ENV|A|inputs/PMPChecker/PMPChecker.sv:239|I/2|Generated|io_check_env_pma_1_cfg_a|实时|E-RTL-PORTS|
|IO-237|ENV|A|inputs/PMPChecker/PMPChecker.sv:240|I/1|Generated|io_check_env_pma_1_cfg_x|实时|E-RTL-PORTS|
|IO-238|ENV|A|inputs/PMPChecker/PMPChecker.sv:241|I/1|Generated|io_check_env_pma_1_cfg_w|实时|E-RTL-PORTS|
|IO-239|ENV|A|inputs/PMPChecker/PMPChecker.sv:242|I/1|Generated|io_check_env_pma_1_cfg_r|实时|E-RTL-PORTS|
|IO-240|ENV|A|inputs/PMPChecker/PMPChecker.sv:243|I/46|Generated|io_check_env_pma_1_addr|实时|E-RTL-PORTS|
|IO-241|ENV|A|inputs/PMPChecker/PMPChecker.sv:244|I/48|Generated|io_check_env_pma_1_mask|实时|E-RTL-PORTS|
|IO-242|ENV|A|inputs/PMPChecker/PMPChecker.sv:245|I/1|Generated|io_check_env_pma_2_cfg_c|实时|E-RTL-PORTS|
|IO-243|ENV|A|inputs/PMPChecker/PMPChecker.sv:246|I/1|Generated|io_check_env_pma_2_cfg_atomic|实时|E-RTL-PORTS|
|IO-244|ENV|A|inputs/PMPChecker/PMPChecker.sv:247|I/2|Generated|io_check_env_pma_2_cfg_a|实时|E-RTL-PORTS|
|IO-245|ENV|A|inputs/PMPChecker/PMPChecker.sv:248|I/1|Generated|io_check_env_pma_2_cfg_x|实时|E-RTL-PORTS|
|IO-246|ENV|A|inputs/PMPChecker/PMPChecker.sv:249|I/1|Generated|io_check_env_pma_2_cfg_w|实时|E-RTL-PORTS|
|IO-247|ENV|A|inputs/PMPChecker/PMPChecker.sv:250|I/1|Generated|io_check_env_pma_2_cfg_r|实时|E-RTL-PORTS|
|IO-248|ENV|A|inputs/PMPChecker/PMPChecker.sv:251|I/46|Generated|io_check_env_pma_2_addr|实时|E-RTL-PORTS|
|IO-249|ENV|A|inputs/PMPChecker/PMPChecker.sv:252|I/48|Generated|io_check_env_pma_2_mask|实时|E-RTL-PORTS|
|IO-250|ENV|A|inputs/PMPChecker/PMPChecker.sv:253|I/1|Generated|io_check_env_pma_3_cfg_c|实时|E-RTL-PORTS|
|IO-251|ENV|A|inputs/PMPChecker/PMPChecker.sv:254|I/1|Generated|io_check_env_pma_3_cfg_atomic|实时|E-RTL-PORTS|
|IO-252|ENV|A|inputs/PMPChecker/PMPChecker.sv:255|I/2|Generated|io_check_env_pma_3_cfg_a|实时|E-RTL-PORTS|
|IO-253|ENV|A|inputs/PMPChecker/PMPChecker.sv:256|I/1|Generated|io_check_env_pma_3_cfg_x|实时|E-RTL-PORTS|
|IO-254|ENV|A|inputs/PMPChecker/PMPChecker.sv:257|I/1|Generated|io_check_env_pma_3_cfg_w|实时|E-RTL-PORTS|
|IO-255|ENV|A|inputs/PMPChecker/PMPChecker.sv:258|I/1|Generated|io_check_env_pma_3_cfg_r|实时|E-RTL-PORTS|
|IO-256|ENV|A|inputs/PMPChecker/PMPChecker.sv:259|I/46|Generated|io_check_env_pma_3_addr|实时|E-RTL-PORTS|
|IO-257|ENV|A|inputs/PMPChecker/PMPChecker.sv:260|I/48|Generated|io_check_env_pma_3_mask|实时|E-RTL-PORTS|
|IO-258|ENV|A|inputs/PMPChecker/PMPChecker.sv:261|I/1|Generated|io_check_env_pma_4_cfg_c|实时|E-RTL-PORTS|
|IO-259|ENV|A|inputs/PMPChecker/PMPChecker.sv:262|I/1|Generated|io_check_env_pma_4_cfg_atomic|实时|E-RTL-PORTS|
|IO-260|ENV|A|inputs/PMPChecker/PMPChecker.sv:263|I/2|Generated|io_check_env_pma_4_cfg_a|实时|E-RTL-PORTS|
|IO-261|ENV|A|inputs/PMPChecker/PMPChecker.sv:264|I/1|Generated|io_check_env_pma_4_cfg_x|实时|E-RTL-PORTS|
|IO-262|ENV|A|inputs/PMPChecker/PMPChecker.sv:265|I/1|Generated|io_check_env_pma_4_cfg_w|实时|E-RTL-PORTS|
|IO-263|ENV|A|inputs/PMPChecker/PMPChecker.sv:266|I/1|Generated|io_check_env_pma_4_cfg_r|实时|E-RTL-PORTS|
|IO-264|ENV|A|inputs/PMPChecker/PMPChecker.sv:267|I/46|Generated|io_check_env_pma_4_addr|实时|E-RTL-PORTS|
|IO-265|ENV|A|inputs/PMPChecker/PMPChecker.sv:268|I/48|Generated|io_check_env_pma_4_mask|实时|E-RTL-PORTS|
|IO-266|ENV|A|inputs/PMPChecker/PMPChecker.sv:269|I/1|Generated|io_check_env_pma_5_cfg_c|实时|E-RTL-PORTS|
|IO-267|ENV|A|inputs/PMPChecker/PMPChecker.sv:270|I/1|Generated|io_check_env_pma_5_cfg_atomic|实时|E-RTL-PORTS|
|IO-268|ENV|A|inputs/PMPChecker/PMPChecker.sv:271|I/2|Generated|io_check_env_pma_5_cfg_a|实时|E-RTL-PORTS|
|IO-269|ENV|A|inputs/PMPChecker/PMPChecker.sv:272|I/1|Generated|io_check_env_pma_5_cfg_x|实时|E-RTL-PORTS|
|IO-270|ENV|A|inputs/PMPChecker/PMPChecker.sv:273|I/1|Generated|io_check_env_pma_5_cfg_w|实时|E-RTL-PORTS|
|IO-271|ENV|A|inputs/PMPChecker/PMPChecker.sv:274|I/1|Generated|io_check_env_pma_5_cfg_r|实时|E-RTL-PORTS|
|IO-272|ENV|A|inputs/PMPChecker/PMPChecker.sv:275|I/46|Generated|io_check_env_pma_5_addr|实时|E-RTL-PORTS|
|IO-273|ENV|A|inputs/PMPChecker/PMPChecker.sv:276|I/48|Generated|io_check_env_pma_5_mask|实时|E-RTL-PORTS|
|IO-274|ENV|A|inputs/PMPChecker/PMPChecker.sv:277|I/1|Generated|io_check_env_pma_6_cfg_c|实时|E-RTL-PORTS|
|IO-275|ENV|A|inputs/PMPChecker/PMPChecker.sv:278|I/1|Generated|io_check_env_pma_6_cfg_atomic|实时|E-RTL-PORTS|
|IO-276|ENV|A|inputs/PMPChecker/PMPChecker.sv:279|I/2|Generated|io_check_env_pma_6_cfg_a|实时|E-RTL-PORTS|
|IO-277|ENV|A|inputs/PMPChecker/PMPChecker.sv:280|I/1|Generated|io_check_env_pma_6_cfg_x|实时|E-RTL-PORTS|
|IO-278|ENV|A|inputs/PMPChecker/PMPChecker.sv:281|I/1|Generated|io_check_env_pma_6_cfg_w|实时|E-RTL-PORTS|
|IO-279|ENV|A|inputs/PMPChecker/PMPChecker.sv:282|I/1|Generated|io_check_env_pma_6_cfg_r|实时|E-RTL-PORTS|
|IO-280|ENV|A|inputs/PMPChecker/PMPChecker.sv:283|I/46|Generated|io_check_env_pma_6_addr|实时|E-RTL-PORTS|
|IO-281|ENV|A|inputs/PMPChecker/PMPChecker.sv:284|I/48|Generated|io_check_env_pma_6_mask|实时|E-RTL-PORTS|
|IO-282|ENV|A|inputs/PMPChecker/PMPChecker.sv:285|I/1|Generated|io_check_env_pma_7_cfg_c|实时|E-RTL-PORTS|
|IO-283|ENV|A|inputs/PMPChecker/PMPChecker.sv:286|I/1|Generated|io_check_env_pma_7_cfg_atomic|实时|E-RTL-PORTS|
|IO-284|ENV|A|inputs/PMPChecker/PMPChecker.sv:287|I/2|Generated|io_check_env_pma_7_cfg_a|实时|E-RTL-PORTS|
|IO-285|ENV|A|inputs/PMPChecker/PMPChecker.sv:288|I/1|Generated|io_check_env_pma_7_cfg_x|实时|E-RTL-PORTS|
|IO-286|ENV|A|inputs/PMPChecker/PMPChecker.sv:289|I/1|Generated|io_check_env_pma_7_cfg_w|实时|E-RTL-PORTS|
|IO-287|ENV|A|inputs/PMPChecker/PMPChecker.sv:290|I/1|Generated|io_check_env_pma_7_cfg_r|实时|E-RTL-PORTS|
|IO-288|ENV|A|inputs/PMPChecker/PMPChecker.sv:291|I/46|Generated|io_check_env_pma_7_addr|实时|E-RTL-PORTS|
|IO-289|ENV|A|inputs/PMPChecker/PMPChecker.sv:292|I/48|Generated|io_check_env_pma_7_mask|实时|E-RTL-PORTS|
|IO-290|ENV|A|inputs/PMPChecker/PMPChecker.sv:293|I/1|Generated|io_check_env_pma_8_cfg_c|实时|E-RTL-PORTS|
|IO-291|ENV|A|inputs/PMPChecker/PMPChecker.sv:294|I/1|Generated|io_check_env_pma_8_cfg_atomic|实时|E-RTL-PORTS|
|IO-292|ENV|A|inputs/PMPChecker/PMPChecker.sv:295|I/2|Generated|io_check_env_pma_8_cfg_a|实时|E-RTL-PORTS|
|IO-293|ENV|A|inputs/PMPChecker/PMPChecker.sv:296|I/1|Generated|io_check_env_pma_8_cfg_x|实时|E-RTL-PORTS|
|IO-294|ENV|A|inputs/PMPChecker/PMPChecker.sv:297|I/1|Generated|io_check_env_pma_8_cfg_w|实时|E-RTL-PORTS|
|IO-295|ENV|A|inputs/PMPChecker/PMPChecker.sv:298|I/1|Generated|io_check_env_pma_8_cfg_r|实时|E-RTL-PORTS|
|IO-296|ENV|A|inputs/PMPChecker/PMPChecker.sv:299|I/46|Generated|io_check_env_pma_8_addr|实时|E-RTL-PORTS|
|IO-297|ENV|A|inputs/PMPChecker/PMPChecker.sv:300|I/48|Generated|io_check_env_pma_8_mask|实时|E-RTL-PORTS|
|IO-298|ENV|A|inputs/PMPChecker/PMPChecker.sv:301|I/1|Generated|io_check_env_pma_9_cfg_c|实时|E-RTL-PORTS|
|IO-299|ENV|A|inputs/PMPChecker/PMPChecker.sv:302|I/1|Generated|io_check_env_pma_9_cfg_atomic|实时|E-RTL-PORTS|
|IO-300|ENV|A|inputs/PMPChecker/PMPChecker.sv:303|I/2|Generated|io_check_env_pma_9_cfg_a|实时|E-RTL-PORTS|
|IO-301|ENV|A|inputs/PMPChecker/PMPChecker.sv:304|I/1|Generated|io_check_env_pma_9_cfg_x|实时|E-RTL-PORTS|
|IO-302|ENV|A|inputs/PMPChecker/PMPChecker.sv:305|I/1|Generated|io_check_env_pma_9_cfg_w|实时|E-RTL-PORTS|
|IO-303|ENV|A|inputs/PMPChecker/PMPChecker.sv:306|I/1|Generated|io_check_env_pma_9_cfg_r|实时|E-RTL-PORTS|
|IO-304|ENV|A|inputs/PMPChecker/PMPChecker.sv:307|I/46|Generated|io_check_env_pma_9_addr|实时|E-RTL-PORTS|
|IO-305|ENV|A|inputs/PMPChecker/PMPChecker.sv:308|I/48|Generated|io_check_env_pma_9_mask|实时|E-RTL-PORTS|
|IO-306|ENV|A|inputs/PMPChecker/PMPChecker.sv:309|I/1|Generated|io_check_env_pma_10_cfg_c|实时|E-RTL-PORTS|
|IO-307|ENV|A|inputs/PMPChecker/PMPChecker.sv:310|I/1|Generated|io_check_env_pma_10_cfg_atomic|实时|E-RTL-PORTS|
|IO-308|ENV|A|inputs/PMPChecker/PMPChecker.sv:311|I/2|Generated|io_check_env_pma_10_cfg_a|实时|E-RTL-PORTS|
|IO-309|ENV|A|inputs/PMPChecker/PMPChecker.sv:312|I/1|Generated|io_check_env_pma_10_cfg_x|实时|E-RTL-PORTS|
|IO-310|ENV|A|inputs/PMPChecker/PMPChecker.sv:313|I/1|Generated|io_check_env_pma_10_cfg_w|实时|E-RTL-PORTS|
|IO-311|ENV|A|inputs/PMPChecker/PMPChecker.sv:314|I/1|Generated|io_check_env_pma_10_cfg_r|实时|E-RTL-PORTS|
|IO-312|ENV|A|inputs/PMPChecker/PMPChecker.sv:315|I/46|Generated|io_check_env_pma_10_addr|实时|E-RTL-PORTS|
|IO-313|ENV|A|inputs/PMPChecker/PMPChecker.sv:316|I/48|Generated|io_check_env_pma_10_mask|实时|E-RTL-PORTS|
|IO-314|ENV|A|inputs/PMPChecker/PMPChecker.sv:317|I/1|Generated|io_check_env_pma_11_cfg_c|实时|E-RTL-PORTS|
|IO-315|ENV|A|inputs/PMPChecker/PMPChecker.sv:318|I/1|Generated|io_check_env_pma_11_cfg_atomic|实时|E-RTL-PORTS|
|IO-316|ENV|A|inputs/PMPChecker/PMPChecker.sv:319|I/2|Generated|io_check_env_pma_11_cfg_a|实时|E-RTL-PORTS|
|IO-317|ENV|A|inputs/PMPChecker/PMPChecker.sv:320|I/1|Generated|io_check_env_pma_11_cfg_x|实时|E-RTL-PORTS|
|IO-318|ENV|A|inputs/PMPChecker/PMPChecker.sv:321|I/1|Generated|io_check_env_pma_11_cfg_w|实时|E-RTL-PORTS|
|IO-319|ENV|A|inputs/PMPChecker/PMPChecker.sv:322|I/1|Generated|io_check_env_pma_11_cfg_r|实时|E-RTL-PORTS|
|IO-320|ENV|A|inputs/PMPChecker/PMPChecker.sv:323|I/46|Generated|io_check_env_pma_11_addr|实时|E-RTL-PORTS|
|IO-321|ENV|A|inputs/PMPChecker/PMPChecker.sv:324|I/48|Generated|io_check_env_pma_11_mask|实时|E-RTL-PORTS|
|IO-322|ENV|A|inputs/PMPChecker/PMPChecker.sv:325|I/1|Generated|io_check_env_pma_12_cfg_c|实时|E-RTL-PORTS|
|IO-323|ENV|A|inputs/PMPChecker/PMPChecker.sv:326|I/1|Generated|io_check_env_pma_12_cfg_atomic|实时|E-RTL-PORTS|
|IO-324|ENV|A|inputs/PMPChecker/PMPChecker.sv:327|I/2|Generated|io_check_env_pma_12_cfg_a|实时|E-RTL-PORTS|
|IO-325|ENV|A|inputs/PMPChecker/PMPChecker.sv:328|I/1|Generated|io_check_env_pma_12_cfg_x|实时|E-RTL-PORTS|
|IO-326|ENV|A|inputs/PMPChecker/PMPChecker.sv:329|I/1|Generated|io_check_env_pma_12_cfg_w|实时|E-RTL-PORTS|
|IO-327|ENV|A|inputs/PMPChecker/PMPChecker.sv:330|I/1|Generated|io_check_env_pma_12_cfg_r|实时|E-RTL-PORTS|
|IO-328|ENV|A|inputs/PMPChecker/PMPChecker.sv:331|I/46|Generated|io_check_env_pma_12_addr|实时|E-RTL-PORTS|
|IO-329|ENV|A|inputs/PMPChecker/PMPChecker.sv:332|I/48|Generated|io_check_env_pma_12_mask|实时|E-RTL-PORTS|
|IO-330|ENV|A|inputs/PMPChecker/PMPChecker.sv:333|I/1|Generated|io_check_env_pma_13_cfg_c|实时|E-RTL-PORTS|
|IO-331|ENV|A|inputs/PMPChecker/PMPChecker.sv:334|I/1|Generated|io_check_env_pma_13_cfg_atomic|实时|E-RTL-PORTS|
|IO-332|ENV|A|inputs/PMPChecker/PMPChecker.sv:335|I/2|Generated|io_check_env_pma_13_cfg_a|实时|E-RTL-PORTS|
|IO-333|ENV|A|inputs/PMPChecker/PMPChecker.sv:336|I/1|Generated|io_check_env_pma_13_cfg_x|实时|E-RTL-PORTS|
|IO-334|ENV|A|inputs/PMPChecker/PMPChecker.sv:337|I/1|Generated|io_check_env_pma_13_cfg_w|实时|E-RTL-PORTS|
|IO-335|ENV|A|inputs/PMPChecker/PMPChecker.sv:338|I/1|Generated|io_check_env_pma_13_cfg_r|实时|E-RTL-PORTS|
|IO-336|ENV|A|inputs/PMPChecker/PMPChecker.sv:339|I/46|Generated|io_check_env_pma_13_addr|实时|E-RTL-PORTS|
|IO-337|ENV|A|inputs/PMPChecker/PMPChecker.sv:340|I/48|Generated|io_check_env_pma_13_mask|实时|E-RTL-PORTS|
|IO-338|ENV|A|inputs/PMPChecker/PMPChecker.sv:341|I/1|Generated|io_check_env_pma_14_cfg_c|实时|E-RTL-PORTS|
|IO-339|ENV|A|inputs/PMPChecker/PMPChecker.sv:342|I/1|Generated|io_check_env_pma_14_cfg_atomic|实时|E-RTL-PORTS|
|IO-340|ENV|A|inputs/PMPChecker/PMPChecker.sv:343|I/2|Generated|io_check_env_pma_14_cfg_a|实时|E-RTL-PORTS|
|IO-341|ENV|A|inputs/PMPChecker/PMPChecker.sv:344|I/1|Generated|io_check_env_pma_14_cfg_x|实时|E-RTL-PORTS|
|IO-342|ENV|A|inputs/PMPChecker/PMPChecker.sv:345|I/1|Generated|io_check_env_pma_14_cfg_w|实时|E-RTL-PORTS|
|IO-343|ENV|A|inputs/PMPChecker/PMPChecker.sv:346|I/1|Generated|io_check_env_pma_14_cfg_r|实时|E-RTL-PORTS|
|IO-344|ENV|A|inputs/PMPChecker/PMPChecker.sv:347|I/46|Generated|io_check_env_pma_14_addr|实时|E-RTL-PORTS|
|IO-345|ENV|A|inputs/PMPChecker/PMPChecker.sv:348|I/48|Generated|io_check_env_pma_14_mask|实时|E-RTL-PORTS|
|IO-346|ENV|A|inputs/PMPChecker/PMPChecker.sv:349|I/1|Generated|io_check_env_pma_15_cfg_c|实时|E-RTL-PORTS|
|IO-347|ENV|A|inputs/PMPChecker/PMPChecker.sv:350|I/1|Generated|io_check_env_pma_15_cfg_atomic|实时|E-RTL-PORTS|
|IO-348|ENV|A|inputs/PMPChecker/PMPChecker.sv:351|I/2|Generated|io_check_env_pma_15_cfg_a|实时|E-RTL-PORTS|
|IO-349|ENV|A|inputs/PMPChecker/PMPChecker.sv:352|I/1|Generated|io_check_env_pma_15_cfg_x|实时|E-RTL-PORTS|
|IO-350|ENV|A|inputs/PMPChecker/PMPChecker.sv:353|I/1|Generated|io_check_env_pma_15_cfg_w|实时|E-RTL-PORTS|
|IO-351|ENV|A|inputs/PMPChecker/PMPChecker.sv:354|I/1|Generated|io_check_env_pma_15_cfg_r|实时|E-RTL-PORTS|
|IO-352|ENV|A|inputs/PMPChecker/PMPChecker.sv:355|I/46|Generated|io_check_env_pma_15_addr|实时|E-RTL-PORTS|
|IO-353|ENV|A|inputs/PMPChecker/PMPChecker.sv:356|I/48|Generated|io_check_env_pma_15_mask|实时|E-RTL-PORTS|
|IO-354|ENV|A|inputs/PMPChecker/PMPChecker.sv:357|I/1|Generated|io_check_env_pma_16_cfg_c|实时|E-RTL-PORTS|
|IO-355|ENV|A|inputs/PMPChecker/PMPChecker.sv:358|I/1|Generated|io_check_env_pma_16_cfg_atomic|实时|E-RTL-PORTS|
|IO-356|ENV|A|inputs/PMPChecker/PMPChecker.sv:359|I/2|Generated|io_check_env_pma_16_cfg_a|实时|E-RTL-PORTS|
|IO-357|ENV|A|inputs/PMPChecker/PMPChecker.sv:360|I/1|Generated|io_check_env_pma_16_cfg_x|实时|E-RTL-PORTS|
|IO-358|ENV|A|inputs/PMPChecker/PMPChecker.sv:361|I/1|Generated|io_check_env_pma_16_cfg_w|实时|E-RTL-PORTS|
|IO-359|ENV|A|inputs/PMPChecker/PMPChecker.sv:362|I/1|Generated|io_check_env_pma_16_cfg_r|实时|E-RTL-PORTS|
|IO-360|ENV|A|inputs/PMPChecker/PMPChecker.sv:363|I/46|Generated|io_check_env_pma_16_addr|实时|E-RTL-PORTS|
|IO-361|ENV|A|inputs/PMPChecker/PMPChecker.sv:364|I/48|Generated|io_check_env_pma_16_mask|实时|E-RTL-PORTS|
|IO-362|ENV|A|inputs/PMPChecker/PMPChecker.sv:365|I/1|Generated|io_check_env_pma_17_cfg_c|实时|E-RTL-PORTS|
|IO-363|ENV|A|inputs/PMPChecker/PMPChecker.sv:366|I/1|Generated|io_check_env_pma_17_cfg_atomic|实时|E-RTL-PORTS|
|IO-364|ENV|A|inputs/PMPChecker/PMPChecker.sv:367|I/2|Generated|io_check_env_pma_17_cfg_a|实时|E-RTL-PORTS|
|IO-365|ENV|A|inputs/PMPChecker/PMPChecker.sv:368|I/1|Generated|io_check_env_pma_17_cfg_x|实时|E-RTL-PORTS|
|IO-366|ENV|A|inputs/PMPChecker/PMPChecker.sv:369|I/1|Generated|io_check_env_pma_17_cfg_w|实时|E-RTL-PORTS|
|IO-367|ENV|A|inputs/PMPChecker/PMPChecker.sv:370|I/1|Generated|io_check_env_pma_17_cfg_r|实时|E-RTL-PORTS|
|IO-368|ENV|A|inputs/PMPChecker/PMPChecker.sv:371|I/46|Generated|io_check_env_pma_17_addr|实时|E-RTL-PORTS|
|IO-369|ENV|A|inputs/PMPChecker/PMPChecker.sv:372|I/48|Generated|io_check_env_pma_17_mask|实时|E-RTL-PORTS|
|IO-370|ENV|A|inputs/PMPChecker/PMPChecker.sv:373|I/1|Generated|io_check_env_pma_18_cfg_c|实时|E-RTL-PORTS|
|IO-371|ENV|A|inputs/PMPChecker/PMPChecker.sv:374|I/1|Generated|io_check_env_pma_18_cfg_atomic|实时|E-RTL-PORTS|
|IO-372|ENV|A|inputs/PMPChecker/PMPChecker.sv:375|I/2|Generated|io_check_env_pma_18_cfg_a|实时|E-RTL-PORTS|
|IO-373|ENV|A|inputs/PMPChecker/PMPChecker.sv:376|I/1|Generated|io_check_env_pma_18_cfg_x|实时|E-RTL-PORTS|
|IO-374|ENV|A|inputs/PMPChecker/PMPChecker.sv:377|I/1|Generated|io_check_env_pma_18_cfg_w|实时|E-RTL-PORTS|
|IO-375|ENV|A|inputs/PMPChecker/PMPChecker.sv:378|I/1|Generated|io_check_env_pma_18_cfg_r|实时|E-RTL-PORTS|
|IO-376|ENV|A|inputs/PMPChecker/PMPChecker.sv:379|I/46|Generated|io_check_env_pma_18_addr|实时|E-RTL-PORTS|
|IO-377|ENV|A|inputs/PMPChecker/PMPChecker.sv:380|I/48|Generated|io_check_env_pma_18_mask|实时|E-RTL-PORTS|
|IO-378|ENV|A|inputs/PMPChecker/PMPChecker.sv:381|I/1|Generated|io_check_env_pma_19_cfg_c|实时|E-RTL-PORTS|
|IO-379|ENV|A|inputs/PMPChecker/PMPChecker.sv:382|I/1|Generated|io_check_env_pma_19_cfg_atomic|实时|E-RTL-PORTS|
|IO-380|ENV|A|inputs/PMPChecker/PMPChecker.sv:383|I/2|Generated|io_check_env_pma_19_cfg_a|实时|E-RTL-PORTS|
|IO-381|ENV|A|inputs/PMPChecker/PMPChecker.sv:384|I/1|Generated|io_check_env_pma_19_cfg_x|实时|E-RTL-PORTS|
|IO-382|ENV|A|inputs/PMPChecker/PMPChecker.sv:385|I/1|Generated|io_check_env_pma_19_cfg_w|实时|E-RTL-PORTS|
|IO-383|ENV|A|inputs/PMPChecker/PMPChecker.sv:386|I/1|Generated|io_check_env_pma_19_cfg_r|实时|E-RTL-PORTS|
|IO-384|ENV|A|inputs/PMPChecker/PMPChecker.sv:387|I/46|Generated|io_check_env_pma_19_addr|实时|E-RTL-PORTS|
|IO-385|ENV|A|inputs/PMPChecker/PMPChecker.sv:388|I/48|Generated|io_check_env_pma_19_mask|实时|E-RTL-PORTS|
|IO-386|ENV|A|inputs/PMPChecker/PMPChecker.sv:389|I/1|Generated|io_check_env_pma_20_cfg_c|实时|E-RTL-PORTS|
|IO-387|ENV|A|inputs/PMPChecker/PMPChecker.sv:390|I/1|Generated|io_check_env_pma_20_cfg_atomic|实时|E-RTL-PORTS|
|IO-388|ENV|A|inputs/PMPChecker/PMPChecker.sv:391|I/2|Generated|io_check_env_pma_20_cfg_a|实时|E-RTL-PORTS|
|IO-389|ENV|A|inputs/PMPChecker/PMPChecker.sv:392|I/1|Generated|io_check_env_pma_20_cfg_x|实时|E-RTL-PORTS|
|IO-390|ENV|A|inputs/PMPChecker/PMPChecker.sv:393|I/1|Generated|io_check_env_pma_20_cfg_w|实时|E-RTL-PORTS|
|IO-391|ENV|A|inputs/PMPChecker/PMPChecker.sv:394|I/1|Generated|io_check_env_pma_20_cfg_r|实时|E-RTL-PORTS|
|IO-392|ENV|A|inputs/PMPChecker/PMPChecker.sv:395|I/46|Generated|io_check_env_pma_20_addr|实时|E-RTL-PORTS|
|IO-393|ENV|A|inputs/PMPChecker/PMPChecker.sv:396|I/48|Generated|io_check_env_pma_20_mask|实时|E-RTL-PORTS|
|IO-394|ENV|A|inputs/PMPChecker/PMPChecker.sv:397|I/1|Generated|io_check_env_pma_21_cfg_c|实时|E-RTL-PORTS|
|IO-395|ENV|A|inputs/PMPChecker/PMPChecker.sv:398|I/1|Generated|io_check_env_pma_21_cfg_atomic|实时|E-RTL-PORTS|
|IO-396|ENV|A|inputs/PMPChecker/PMPChecker.sv:399|I/2|Generated|io_check_env_pma_21_cfg_a|实时|E-RTL-PORTS|
|IO-397|ENV|A|inputs/PMPChecker/PMPChecker.sv:400|I/1|Generated|io_check_env_pma_21_cfg_x|实时|E-RTL-PORTS|
|IO-398|ENV|A|inputs/PMPChecker/PMPChecker.sv:401|I/1|Generated|io_check_env_pma_21_cfg_w|实时|E-RTL-PORTS|
|IO-399|ENV|A|inputs/PMPChecker/PMPChecker.sv:402|I/1|Generated|io_check_env_pma_21_cfg_r|实时|E-RTL-PORTS|
|IO-400|ENV|A|inputs/PMPChecker/PMPChecker.sv:403|I/46|Generated|io_check_env_pma_21_addr|实时|E-RTL-PORTS|
|IO-401|ENV|A|inputs/PMPChecker/PMPChecker.sv:404|I/48|Generated|io_check_env_pma_21_mask|实时|E-RTL-PORTS|
|IO-402|ENV|A|inputs/PMPChecker/PMPChecker.sv:405|I/1|Generated|io_check_env_pma_22_cfg_c|实时|E-RTL-PORTS|
|IO-403|ENV|A|inputs/PMPChecker/PMPChecker.sv:406|I/1|Generated|io_check_env_pma_22_cfg_atomic|实时|E-RTL-PORTS|
|IO-404|ENV|A|inputs/PMPChecker/PMPChecker.sv:407|I/2|Generated|io_check_env_pma_22_cfg_a|实时|E-RTL-PORTS|
|IO-405|ENV|A|inputs/PMPChecker/PMPChecker.sv:408|I/1|Generated|io_check_env_pma_22_cfg_x|实时|E-RTL-PORTS|
|IO-406|ENV|A|inputs/PMPChecker/PMPChecker.sv:409|I/1|Generated|io_check_env_pma_22_cfg_w|实时|E-RTL-PORTS|
|IO-407|ENV|A|inputs/PMPChecker/PMPChecker.sv:410|I/1|Generated|io_check_env_pma_22_cfg_r|实时|E-RTL-PORTS|
|IO-408|ENV|A|inputs/PMPChecker/PMPChecker.sv:411|I/46|Generated|io_check_env_pma_22_addr|实时|E-RTL-PORTS|
|IO-409|ENV|A|inputs/PMPChecker/PMPChecker.sv:412|I/48|Generated|io_check_env_pma_22_mask|实时|E-RTL-PORTS|
|IO-410|ENV|A|inputs/PMPChecker/PMPChecker.sv:413|I/1|Generated|io_check_env_pma_23_cfg_c|实时|E-RTL-PORTS|
|IO-411|ENV|A|inputs/PMPChecker/PMPChecker.sv:414|I/1|Generated|io_check_env_pma_23_cfg_atomic|实时|E-RTL-PORTS|
|IO-412|ENV|A|inputs/PMPChecker/PMPChecker.sv:415|I/2|Generated|io_check_env_pma_23_cfg_a|实时|E-RTL-PORTS|
|IO-413|ENV|A|inputs/PMPChecker/PMPChecker.sv:416|I/1|Generated|io_check_env_pma_23_cfg_x|实时|E-RTL-PORTS|
|IO-414|ENV|A|inputs/PMPChecker/PMPChecker.sv:417|I/1|Generated|io_check_env_pma_23_cfg_w|实时|E-RTL-PORTS|
|IO-415|ENV|A|inputs/PMPChecker/PMPChecker.sv:418|I/1|Generated|io_check_env_pma_23_cfg_r|实时|E-RTL-PORTS|
|IO-416|ENV|A|inputs/PMPChecker/PMPChecker.sv:419|I/46|Generated|io_check_env_pma_23_addr|实时|E-RTL-PORTS|
|IO-417|ENV|A|inputs/PMPChecker/PMPChecker.sv:420|I/48|Generated|io_check_env_pma_23_mask|实时|E-RTL-PORTS|
|IO-418|ENV|A|inputs/PMPChecker/PMPChecker.sv:421|I/1|Generated|io_check_env_pma_24_cfg_c|实时|E-RTL-PORTS|
|IO-419|ENV|A|inputs/PMPChecker/PMPChecker.sv:422|I/1|Generated|io_check_env_pma_24_cfg_atomic|实时|E-RTL-PORTS|
|IO-420|ENV|A|inputs/PMPChecker/PMPChecker.sv:423|I/2|Generated|io_check_env_pma_24_cfg_a|实时|E-RTL-PORTS|
|IO-421|ENV|A|inputs/PMPChecker/PMPChecker.sv:424|I/1|Generated|io_check_env_pma_24_cfg_x|实时|E-RTL-PORTS|
|IO-422|ENV|A|inputs/PMPChecker/PMPChecker.sv:425|I/1|Generated|io_check_env_pma_24_cfg_w|实时|E-RTL-PORTS|
|IO-423|ENV|A|inputs/PMPChecker/PMPChecker.sv:426|I/1|Generated|io_check_env_pma_24_cfg_r|实时|E-RTL-PORTS|
|IO-424|ENV|A|inputs/PMPChecker/PMPChecker.sv:427|I/46|Generated|io_check_env_pma_24_addr|实时|E-RTL-PORTS|
|IO-425|ENV|A|inputs/PMPChecker/PMPChecker.sv:428|I/48|Generated|io_check_env_pma_24_mask|实时|E-RTL-PORTS|
|IO-426|ENV|A|inputs/PMPChecker/PMPChecker.sv:429|I/1|Generated|io_check_env_pma_25_cfg_c|实时|E-RTL-PORTS|
|IO-427|ENV|A|inputs/PMPChecker/PMPChecker.sv:430|I/1|Generated|io_check_env_pma_25_cfg_atomic|实时|E-RTL-PORTS|
|IO-428|ENV|A|inputs/PMPChecker/PMPChecker.sv:431|I/2|Generated|io_check_env_pma_25_cfg_a|实时|E-RTL-PORTS|
|IO-429|ENV|A|inputs/PMPChecker/PMPChecker.sv:432|I/1|Generated|io_check_env_pma_25_cfg_x|实时|E-RTL-PORTS|
|IO-430|ENV|A|inputs/PMPChecker/PMPChecker.sv:433|I/1|Generated|io_check_env_pma_25_cfg_w|实时|E-RTL-PORTS|
|IO-431|ENV|A|inputs/PMPChecker/PMPChecker.sv:434|I/1|Generated|io_check_env_pma_25_cfg_r|实时|E-RTL-PORTS|
|IO-432|ENV|A|inputs/PMPChecker/PMPChecker.sv:435|I/46|Generated|io_check_env_pma_25_addr|实时|E-RTL-PORTS|
|IO-433|ENV|A|inputs/PMPChecker/PMPChecker.sv:436|I/48|Generated|io_check_env_pma_25_mask|实时|E-RTL-PORTS|
|IO-434|ENV|A|inputs/PMPChecker/PMPChecker.sv:437|I/1|Generated|io_check_env_pma_26_cfg_c|实时|E-RTL-PORTS|
|IO-435|ENV|A|inputs/PMPChecker/PMPChecker.sv:438|I/1|Generated|io_check_env_pma_26_cfg_atomic|实时|E-RTL-PORTS|
|IO-436|ENV|A|inputs/PMPChecker/PMPChecker.sv:439|I/2|Generated|io_check_env_pma_26_cfg_a|实时|E-RTL-PORTS|
|IO-437|ENV|A|inputs/PMPChecker/PMPChecker.sv:440|I/1|Generated|io_check_env_pma_26_cfg_x|实时|E-RTL-PORTS|
|IO-438|ENV|A|inputs/PMPChecker/PMPChecker.sv:441|I/1|Generated|io_check_env_pma_26_cfg_w|实时|E-RTL-PORTS|
|IO-439|ENV|A|inputs/PMPChecker/PMPChecker.sv:442|I/1|Generated|io_check_env_pma_26_cfg_r|实时|E-RTL-PORTS|
|IO-440|ENV|A|inputs/PMPChecker/PMPChecker.sv:443|I/46|Generated|io_check_env_pma_26_addr|实时|E-RTL-PORTS|
|IO-441|ENV|A|inputs/PMPChecker/PMPChecker.sv:444|I/48|Generated|io_check_env_pma_26_mask|实时|E-RTL-PORTS|
|IO-442|ENV|A|inputs/PMPChecker/PMPChecker.sv:445|I/1|Generated|io_check_env_pma_27_cfg_c|实时|E-RTL-PORTS|
|IO-443|ENV|A|inputs/PMPChecker/PMPChecker.sv:446|I/1|Generated|io_check_env_pma_27_cfg_atomic|实时|E-RTL-PORTS|
|IO-444|ENV|A|inputs/PMPChecker/PMPChecker.sv:447|I/2|Generated|io_check_env_pma_27_cfg_a|实时|E-RTL-PORTS|
|IO-445|ENV|A|inputs/PMPChecker/PMPChecker.sv:448|I/1|Generated|io_check_env_pma_27_cfg_x|实时|E-RTL-PORTS|
|IO-446|ENV|A|inputs/PMPChecker/PMPChecker.sv:449|I/1|Generated|io_check_env_pma_27_cfg_w|实时|E-RTL-PORTS|
|IO-447|ENV|A|inputs/PMPChecker/PMPChecker.sv:450|I/1|Generated|io_check_env_pma_27_cfg_r|实时|E-RTL-PORTS|
|IO-448|ENV|A|inputs/PMPChecker/PMPChecker.sv:451|I/46|Generated|io_check_env_pma_27_addr|实时|E-RTL-PORTS|
|IO-449|ENV|A|inputs/PMPChecker/PMPChecker.sv:452|I/48|Generated|io_check_env_pma_27_mask|实时|E-RTL-PORTS|
|IO-450|ENV|A|inputs/PMPChecker/PMPChecker.sv:453|I/1|Generated|io_check_env_pma_28_cfg_c|实时|E-RTL-PORTS|
|IO-451|ENV|A|inputs/PMPChecker/PMPChecker.sv:454|I/1|Generated|io_check_env_pma_28_cfg_atomic|实时|E-RTL-PORTS|
|IO-452|ENV|A|inputs/PMPChecker/PMPChecker.sv:455|I/2|Generated|io_check_env_pma_28_cfg_a|实时|E-RTL-PORTS|
|IO-453|ENV|A|inputs/PMPChecker/PMPChecker.sv:456|I/1|Generated|io_check_env_pma_28_cfg_x|实时|E-RTL-PORTS|
|IO-454|ENV|A|inputs/PMPChecker/PMPChecker.sv:457|I/1|Generated|io_check_env_pma_28_cfg_w|实时|E-RTL-PORTS|
|IO-455|ENV|A|inputs/PMPChecker/PMPChecker.sv:458|I/1|Generated|io_check_env_pma_28_cfg_r|实时|E-RTL-PORTS|
|IO-456|ENV|A|inputs/PMPChecker/PMPChecker.sv:459|I/46|Generated|io_check_env_pma_28_addr|实时|E-RTL-PORTS|
|IO-457|ENV|A|inputs/PMPChecker/PMPChecker.sv:460|I/48|Generated|io_check_env_pma_28_mask|实时|E-RTL-PORTS|
|IO-458|ENV|A|inputs/PMPChecker/PMPChecker.sv:461|I/1|Generated|io_check_env_pma_29_cfg_c|实时|E-RTL-PORTS|
|IO-459|ENV|A|inputs/PMPChecker/PMPChecker.sv:462|I/1|Generated|io_check_env_pma_29_cfg_atomic|实时|E-RTL-PORTS|
|IO-460|ENV|A|inputs/PMPChecker/PMPChecker.sv:463|I/2|Generated|io_check_env_pma_29_cfg_a|实时|E-RTL-PORTS|
|IO-461|ENV|A|inputs/PMPChecker/PMPChecker.sv:464|I/1|Generated|io_check_env_pma_29_cfg_x|实时|E-RTL-PORTS|
|IO-462|ENV|A|inputs/PMPChecker/PMPChecker.sv:465|I/1|Generated|io_check_env_pma_29_cfg_w|实时|E-RTL-PORTS|
|IO-463|ENV|A|inputs/PMPChecker/PMPChecker.sv:466|I/1|Generated|io_check_env_pma_29_cfg_r|实时|E-RTL-PORTS|
|IO-464|ENV|A|inputs/PMPChecker/PMPChecker.sv:467|I/46|Generated|io_check_env_pma_29_addr|实时|E-RTL-PORTS|
|IO-465|ENV|A|inputs/PMPChecker/PMPChecker.sv:468|I/48|Generated|io_check_env_pma_29_mask|实时|E-RTL-PORTS|
|IO-466|ENV|A|inputs/PMPChecker/PMPChecker.sv:469|I/1|Generated|io_check_env_pma_30_cfg_c|实时|E-RTL-PORTS|
|IO-467|ENV|A|inputs/PMPChecker/PMPChecker.sv:470|I/1|Generated|io_check_env_pma_30_cfg_atomic|实时|E-RTL-PORTS|
|IO-468|ENV|A|inputs/PMPChecker/PMPChecker.sv:471|I/2|Generated|io_check_env_pma_30_cfg_a|实时|E-RTL-PORTS|
|IO-469|ENV|A|inputs/PMPChecker/PMPChecker.sv:472|I/1|Generated|io_check_env_pma_30_cfg_x|实时|E-RTL-PORTS|
|IO-470|ENV|A|inputs/PMPChecker/PMPChecker.sv:473|I/1|Generated|io_check_env_pma_30_cfg_w|实时|E-RTL-PORTS|
|IO-471|ENV|A|inputs/PMPChecker/PMPChecker.sv:474|I/1|Generated|io_check_env_pma_30_cfg_r|实时|E-RTL-PORTS|
|IO-472|ENV|A|inputs/PMPChecker/PMPChecker.sv:475|I/46|Generated|io_check_env_pma_30_addr|实时|E-RTL-PORTS|
|IO-473|ENV|A|inputs/PMPChecker/PMPChecker.sv:476|I/48|Generated|io_check_env_pma_30_mask|实时|E-RTL-PORTS|
|IO-474|ENV|A|inputs/PMPChecker/PMPChecker.sv:477|I/1|Generated|io_check_env_pma_31_cfg_c|实时|E-RTL-PORTS|
|IO-475|ENV|A|inputs/PMPChecker/PMPChecker.sv:478|I/1|Generated|io_check_env_pma_31_cfg_atomic|实时|E-RTL-PORTS|
|IO-476|ENV|A|inputs/PMPChecker/PMPChecker.sv:479|I/2|Generated|io_check_env_pma_31_cfg_a|实时|E-RTL-PORTS|
|IO-477|ENV|A|inputs/PMPChecker/PMPChecker.sv:480|I/1|Generated|io_check_env_pma_31_cfg_x|实时|E-RTL-PORTS|
|IO-478|ENV|A|inputs/PMPChecker/PMPChecker.sv:481|I/1|Generated|io_check_env_pma_31_cfg_w|实时|E-RTL-PORTS|
|IO-479|ENV|A|inputs/PMPChecker/PMPChecker.sv:482|I/1|Generated|io_check_env_pma_31_cfg_r|实时|E-RTL-PORTS|
|IO-480|ENV|A|inputs/PMPChecker/PMPChecker.sv:483|I/46|Generated|io_check_env_pma_31_addr|实时|E-RTL-PORTS|
|IO-481|ENV|A|inputs/PMPChecker/PMPChecker.sv:484|I/48|Generated|io_check_env_pma_31_mask|实时|E-RTL-PORTS|
|IO-482|REQ|地址|inputs/PMPChecker/PMPChecker.sv:485|I/48|Generated|io_req_bits_addr|直送|E-RTL-PORTS|
|IO-483|REQ|命令|inputs/PMPChecker/PMPChecker.sv:486|I/3|Generated|io_req_bits_cmd|直送|E-RTL-PORTS|
|IO-484|RESP|读拒绝|inputs/PMPChecker/PMPChecker.sv:487|O/1|Generated|io_resp_ld|采样|E-RTL-PORTS|
|IO-485|RESP|写拒绝|inputs/PMPChecker/PMPChecker.sv:488|O/1|Generated|io_resp_st|采样|E-RTL-PORTS|
|IO-486|RESP|取指拒绝|inputs/PMPChecker/PMPChecker.sv:489|O/1|Generated|io_resp_instr|采样|E-RTL-PORTS|
|IO-487|RESP|区域分类|inputs/PMPChecker/PMPChecker.sv:490|O/1|Generated|io_resp_mmio|采样|E-RTL-PORTS|
|IO-488|RESP|原子能力|inputs/PMPChecker/PMPChecker.sv:491|O/1|Generated|io_resp_atomic|采样|E-RTL-PORTS|

## 附录 B：参数、编码、状态与复位

### 参数与配置

| 参数 ID | 参数 / 派生常量 | 配置值 | 约束或裁剪 | 证据 |
| --- | --- | --- | --- | --- |
| PARAM-01 | PMP / PMA 项数 | 各32 | 顶层固定，无参数覆盖 | E-RTL-PORTS、E-REL-8DDAC35D8A1A |
| PARAM-02 | 地址宽度 | 48 | 区间界限低12位补零 | E-MATCH |

### 编码、状态与复位

| 状态/编码 ID | 名称或编码 | 进入条件 | 退出条件 | reset 值 / 复位行为 | 证据 |
| --- | --- | --- | --- | --- | --- |
| STATE-01 | 匹配编码0至3 | 当前项驱动对应值 | 编码变化 | 无复位，见 P-MATCH | E-MATCH |
| STATE-02 | 命令0至7 | REQ 给出对应值 | 命令变化 | 无复位，见 P-RESP | E-RESULT |

## 附录 C：范围、文档控制、证据与版本变更

### 范围与文档控制

| 项目 | 内容 |
| --- | --- |
| 使用模板版本 | v6.0.0 |
| DUT / 顶层模块 | PMPChecker |
| Elaborated RTL 顶层 | PMPChecker |
| 文档状态 | Review |
| RTL/source 基线 | d729e06bb7c391c7ecb083ade083327886bd337830f759a734c98b868412d8aa |
| 适用配置 | Generic |
| RTL 生成状态 | provided |
| RTL 证据 | outputs/evidence/manifest.json，5eb1cd4630f39856f801ee82ac00efd5f6b33dbdf6c4d19b7bc112e04715da9f，489 ports |
| Mermaid 图形源码 | 1 |
| 生成日期 | 2026-12-23 |

| 范围或条件 | 裁定 | 理由 / 证据 |
| --- | --- | --- |
| DUT 边界 | 仅顶层组合检查 | E-RTL-PORTS，无恢复接口，故不设恢复场景 |
| 相关模块源码（支撑正文的） | 无其他模块，仅核对输入清单 | E-REL-8DDAC35D8A1A、E-REL-CAA48AD32513 |
| 未覆盖验证 | 动态和形式验证、综合 | OPEN-VERIFY-01 |
| 特性门控 | 实时匹配配置 | E-MATCH |

### 证据与版本变更

| Evidence ID | 类型 | 来源位置 | Commit / 配置 | 支持内容 |
| --- | --- | --- | --- | --- |
| E-RTL-PORTS | RTL/ports | outputs/evidence/PMPChecker.sv:2-492 | Generic | 全部接口声明 |
| E-MATCH | RTL | outputs/evidence/PMPChecker.sv:494-1131 | Generic | 窗口、候选、组合分组与旁路 |
| E-RESULT | RTL | outputs/evidence/PMPChecker.sv:1132-1659 | Generic | 优先选择、缺省值和输出驱动 |
| E-REL-8DDAC35D8A1A | Related source | inputs/PMPChecker/rtl2spec.json:1-8 | 1ecbc5eaf93055bd463ea3ba112b48ccac93a2e5e7123b39f5e1e63a21ace008 | 单文件无覆盖 |
| E-REL-CAA48AD32513 | Related source | `../inputs/PMPChecker/filelist.f#L1-L1` | 7f78d134b453a4d6b8877c9a63c880f809ead0539f39aa7a57e985f61d653097 | 清单与配置一致 |

| 版本变更 ID | 变更类型 | 本次变更 | 影响范围 | 依据 |
| --- | --- | --- | --- | --- |
| CHANGE-01 | Initial | 建立组合检查规格和验证计划 | 全文 | E-RTL-PORTS、E-MATCH、E-RESULT |

## 附录 D：CK 追溯矩阵

### 功能组与 FC

| FC | 所属 FG | 验证目标 | 关联行为 | Testplan 行 |
| --- | --- | --- | --- | --- |
| FC-REGION | FG-CORE | 首选与门控 | P-MATCH | 1,3 |
| FC-DECODE | FG-CORE | 五位响应 | P-RESP | 2 |

### CK 追溯

| CK | FC | 检查目标 | Style | 属性状态 | Test Case | Coverage | 签核状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CK-SELECT | FC-REGION | 首命中 | Assert | Planned | CASE-BOUNDARY | COV-REGION | OPEN |
| CK-BITS | FC-DECODE | 命令译码 | Assert | Planned | CASE-NORMAL | COV-CMD | OPEN |
| CK-WINDOW | FC-REGION | 窗口端点 | Cover | Planned | CASE-BOUNDARY | COV-REGION | OPEN |

## 附录 E：场景视角 Test Case

### CASE-NORMAL：同址轮换命令

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| 请求方、配置方、DUT、采样方 | 窗口外两表各唯一命中 | REQ、ENV | RESP 符合 P-RESP | FC-DECODE、CK-BITS |

**参与者与前置条件**：配置方使 PMP 全许可，PMA 属性可独立改变。

1. 请求方固定地址0x1000，逐一施加八种命令。
2. 配置方遍历五个 PMA 权限及属性位的32种取值，每次稳定后采样方记录五位响应。

**验收标准**：按 P-RESP 比较，CK-BITS 零差异，COV-CMD 计入256种组合。

### CASE-BOUNDARY：重叠、空选和窗口端点

| 参与者 | 前置条件 | 输入 | 预期输出 | 关联 FC / CK |
| --- | --- | --- | --- | --- |
| 配置方、请求方、DUT、监视器 | 同表首末项属性相反 | ENV、REQ | RESP 符合 P-MATCH 的选择 | FC-REGION、CK-SELECT、CK-WINDOW |

**参与者与前置条件**：两表第0及31项用全一掩码重叠，其余禁用；首项 C=T=1，末项相反。

1. 请求方访问 0x3801FFFF、0x38020000、0x38020FFF、0x38021000，配置方在每个地址切换 debug。监视器检查窗口内关闭调试时 mmio=1、atomic=0，其余样本两位反向。
2. 窗口外令首项 PMP 三权为零、PMA 三权为一，交叉 H 和锁并轮换命令0、1、2；切换掩码模式2和3，再依次禁用首末项，记录各组响应。
3. 将第0项设为禁用且界限为0x1000，第1项配置区间上界0x2000，分别采集上下界及两界前一地址。

**验收标准**：P-MATCH 参考选择与 CK-SELECT 观测一致，CK-WINDOW 留下八组见证，COV-REGION 各箱命中。

<!-- rtl2spec: {"config": "Generic", "date": "2026-12-23", "generation_status": "provided", "module": "PMPChecker", "rtl_sha256": "5eb1cd4630f39856f801ee82ac00efd5f6b33dbdf6c4d19b7bc112e04715da9f", "source_baseline": "d729e06bb7c391c7ecb083ade083327886bd337830f759a734c98b868412d8aa", "template_version": "v6.0.0"} -->

## 当前 RTL 端口核对表

| 引脚 | 方向 | 位宽 |
|---|---|---:|
| `io_check_env_mode` | input | 2 |
| `io_check_env_debug` | input | 1 |
| `io_check_env_pmp_0_cfg_l` | input | 1 |
| `io_check_env_pmp_0_cfg_a` | input | 2 |
| `io_check_env_pmp_0_cfg_x` | input | 1 |
| `io_check_env_pmp_0_cfg_w` | input | 1 |
| `io_check_env_pmp_0_cfg_r` | input | 1 |
| `io_check_env_pmp_0_addr` | input | 46 |
| `io_check_env_pmp_0_mask` | input | 48 |
| `io_check_env_pmp_1_cfg_l` | input | 1 |
| `io_check_env_pmp_1_cfg_a` | input | 2 |
| `io_check_env_pmp_1_cfg_x` | input | 1 |
| `io_check_env_pmp_1_cfg_w` | input | 1 |
| `io_check_env_pmp_1_cfg_r` | input | 1 |
| `io_check_env_pmp_1_addr` | input | 46 |
| `io_check_env_pmp_1_mask` | input | 48 |
| `io_check_env_pmp_2_cfg_l` | input | 1 |
| `io_check_env_pmp_2_cfg_a` | input | 2 |
| `io_check_env_pmp_2_cfg_x` | input | 1 |
| `io_check_env_pmp_2_cfg_w` | input | 1 |
| `io_check_env_pmp_2_cfg_r` | input | 1 |
| `io_check_env_pmp_2_addr` | input | 46 |
| `io_check_env_pmp_2_mask` | input | 48 |
| `io_check_env_pmp_3_cfg_l` | input | 1 |
| `io_check_env_pmp_3_cfg_a` | input | 2 |
| `io_check_env_pmp_3_cfg_x` | input | 1 |
| `io_check_env_pmp_3_cfg_w` | input | 1 |
| `io_check_env_pmp_3_cfg_r` | input | 1 |
| `io_check_env_pmp_3_addr` | input | 46 |
| `io_check_env_pmp_3_mask` | input | 48 |
| `io_check_env_pmp_4_cfg_l` | input | 1 |
| `io_check_env_pmp_4_cfg_a` | input | 2 |
| `io_check_env_pmp_4_cfg_x` | input | 1 |
| `io_check_env_pmp_4_cfg_w` | input | 1 |
| `io_check_env_pmp_4_cfg_r` | input | 1 |
| `io_check_env_pmp_4_addr` | input | 46 |
| `io_check_env_pmp_4_mask` | input | 48 |
| `io_check_env_pmp_5_cfg_l` | input | 1 |
| `io_check_env_pmp_5_cfg_a` | input | 2 |
| `io_check_env_pmp_5_cfg_x` | input | 1 |
| `io_check_env_pmp_5_cfg_w` | input | 1 |
| `io_check_env_pmp_5_cfg_r` | input | 1 |
| `io_check_env_pmp_5_addr` | input | 46 |
| `io_check_env_pmp_5_mask` | input | 48 |
| `io_check_env_pmp_6_cfg_l` | input | 1 |
| `io_check_env_pmp_6_cfg_a` | input | 2 |
| `io_check_env_pmp_6_cfg_x` | input | 1 |
| `io_check_env_pmp_6_cfg_w` | input | 1 |
| `io_check_env_pmp_6_cfg_r` | input | 1 |
| `io_check_env_pmp_6_addr` | input | 46 |
| `io_check_env_pmp_6_mask` | input | 48 |
| `io_check_env_pmp_7_cfg_l` | input | 1 |
| `io_check_env_pmp_7_cfg_a` | input | 2 |
| `io_check_env_pmp_7_cfg_x` | input | 1 |
| `io_check_env_pmp_7_cfg_w` | input | 1 |
| `io_check_env_pmp_7_cfg_r` | input | 1 |
| `io_check_env_pmp_7_addr` | input | 46 |
| `io_check_env_pmp_7_mask` | input | 48 |
| `io_check_env_pmp_8_cfg_l` | input | 1 |
| `io_check_env_pmp_8_cfg_a` | input | 2 |
| `io_check_env_pmp_8_cfg_x` | input | 1 |
| `io_check_env_pmp_8_cfg_w` | input | 1 |
| `io_check_env_pmp_8_cfg_r` | input | 1 |
| `io_check_env_pmp_8_addr` | input | 46 |
| `io_check_env_pmp_8_mask` | input | 48 |
| `io_check_env_pmp_9_cfg_l` | input | 1 |
| `io_check_env_pmp_9_cfg_a` | input | 2 |
| `io_check_env_pmp_9_cfg_x` | input | 1 |
| `io_check_env_pmp_9_cfg_w` | input | 1 |
| `io_check_env_pmp_9_cfg_r` | input | 1 |
| `io_check_env_pmp_9_addr` | input | 46 |
| `io_check_env_pmp_9_mask` | input | 48 |
| `io_check_env_pmp_10_cfg_l` | input | 1 |
| `io_check_env_pmp_10_cfg_a` | input | 2 |
| `io_check_env_pmp_10_cfg_x` | input | 1 |
| `io_check_env_pmp_10_cfg_w` | input | 1 |
| `io_check_env_pmp_10_cfg_r` | input | 1 |
| `io_check_env_pmp_10_addr` | input | 46 |
| `io_check_env_pmp_10_mask` | input | 48 |
| `io_check_env_pmp_11_cfg_l` | input | 1 |
| `io_check_env_pmp_11_cfg_a` | input | 2 |
| `io_check_env_pmp_11_cfg_x` | input | 1 |
| `io_check_env_pmp_11_cfg_w` | input | 1 |
| `io_check_env_pmp_11_cfg_r` | input | 1 |
| `io_check_env_pmp_11_addr` | input | 46 |
| `io_check_env_pmp_11_mask` | input | 48 |
| `io_check_env_pmp_12_cfg_l` | input | 1 |
| `io_check_env_pmp_12_cfg_a` | input | 2 |
| `io_check_env_pmp_12_cfg_x` | input | 1 |
| `io_check_env_pmp_12_cfg_w` | input | 1 |
| `io_check_env_pmp_12_cfg_r` | input | 1 |
| `io_check_env_pmp_12_addr` | input | 46 |
| `io_check_env_pmp_12_mask` | input | 48 |
| `io_check_env_pmp_13_cfg_l` | input | 1 |
| `io_check_env_pmp_13_cfg_a` | input | 2 |
| `io_check_env_pmp_13_cfg_x` | input | 1 |
| `io_check_env_pmp_13_cfg_w` | input | 1 |
| `io_check_env_pmp_13_cfg_r` | input | 1 |
| `io_check_env_pmp_13_addr` | input | 46 |
| `io_check_env_pmp_13_mask` | input | 48 |
| `io_check_env_pmp_14_cfg_l` | input | 1 |
| `io_check_env_pmp_14_cfg_a` | input | 2 |
| `io_check_env_pmp_14_cfg_x` | input | 1 |
| `io_check_env_pmp_14_cfg_w` | input | 1 |
| `io_check_env_pmp_14_cfg_r` | input | 1 |
| `io_check_env_pmp_14_addr` | input | 46 |
| `io_check_env_pmp_14_mask` | input | 48 |
| `io_check_env_pmp_15_cfg_l` | input | 1 |
| `io_check_env_pmp_15_cfg_a` | input | 2 |
| `io_check_env_pmp_15_cfg_x` | input | 1 |
| `io_check_env_pmp_15_cfg_w` | input | 1 |
| `io_check_env_pmp_15_cfg_r` | input | 1 |
| `io_check_env_pmp_15_addr` | input | 46 |
| `io_check_env_pmp_15_mask` | input | 48 |
| `io_check_env_pmp_16_cfg_l` | input | 1 |
| `io_check_env_pmp_16_cfg_a` | input | 2 |
| `io_check_env_pmp_16_cfg_x` | input | 1 |
| `io_check_env_pmp_16_cfg_w` | input | 1 |
| `io_check_env_pmp_16_cfg_r` | input | 1 |
| `io_check_env_pmp_16_addr` | input | 46 |
| `io_check_env_pmp_16_mask` | input | 48 |
| `io_check_env_pmp_17_cfg_l` | input | 1 |
| `io_check_env_pmp_17_cfg_a` | input | 2 |
| `io_check_env_pmp_17_cfg_x` | input | 1 |
| `io_check_env_pmp_17_cfg_w` | input | 1 |
| `io_check_env_pmp_17_cfg_r` | input | 1 |
| `io_check_env_pmp_17_addr` | input | 46 |
| `io_check_env_pmp_17_mask` | input | 48 |
| `io_check_env_pmp_18_cfg_l` | input | 1 |
| `io_check_env_pmp_18_cfg_a` | input | 2 |
| `io_check_env_pmp_18_cfg_x` | input | 1 |
| `io_check_env_pmp_18_cfg_w` | input | 1 |
| `io_check_env_pmp_18_cfg_r` | input | 1 |
| `io_check_env_pmp_18_addr` | input | 46 |
| `io_check_env_pmp_18_mask` | input | 48 |
| `io_check_env_pmp_19_cfg_l` | input | 1 |
| `io_check_env_pmp_19_cfg_a` | input | 2 |
| `io_check_env_pmp_19_cfg_x` | input | 1 |
| `io_check_env_pmp_19_cfg_w` | input | 1 |
| `io_check_env_pmp_19_cfg_r` | input | 1 |
| `io_check_env_pmp_19_addr` | input | 46 |
| `io_check_env_pmp_19_mask` | input | 48 |
| `io_check_env_pmp_20_cfg_l` | input | 1 |
| `io_check_env_pmp_20_cfg_a` | input | 2 |
| `io_check_env_pmp_20_cfg_x` | input | 1 |
| `io_check_env_pmp_20_cfg_w` | input | 1 |
| `io_check_env_pmp_20_cfg_r` | input | 1 |
| `io_check_env_pmp_20_addr` | input | 46 |
| `io_check_env_pmp_20_mask` | input | 48 |
| `io_check_env_pmp_21_cfg_l` | input | 1 |
| `io_check_env_pmp_21_cfg_a` | input | 2 |
| `io_check_env_pmp_21_cfg_x` | input | 1 |
| `io_check_env_pmp_21_cfg_w` | input | 1 |
| `io_check_env_pmp_21_cfg_r` | input | 1 |
| `io_check_env_pmp_21_addr` | input | 46 |
| `io_check_env_pmp_21_mask` | input | 48 |
| `io_check_env_pmp_22_cfg_l` | input | 1 |
| `io_check_env_pmp_22_cfg_a` | input | 2 |
| `io_check_env_pmp_22_cfg_x` | input | 1 |
| `io_check_env_pmp_22_cfg_w` | input | 1 |
| `io_check_env_pmp_22_cfg_r` | input | 1 |
| `io_check_env_pmp_22_addr` | input | 46 |
| `io_check_env_pmp_22_mask` | input | 48 |
| `io_check_env_pmp_23_cfg_l` | input | 1 |
| `io_check_env_pmp_23_cfg_a` | input | 2 |
| `io_check_env_pmp_23_cfg_x` | input | 1 |
| `io_check_env_pmp_23_cfg_w` | input | 1 |
| `io_check_env_pmp_23_cfg_r` | input | 1 |
| `io_check_env_pmp_23_addr` | input | 46 |
| `io_check_env_pmp_23_mask` | input | 48 |
| `io_check_env_pmp_24_cfg_l` | input | 1 |
| `io_check_env_pmp_24_cfg_a` | input | 2 |
| `io_check_env_pmp_24_cfg_x` | input | 1 |
| `io_check_env_pmp_24_cfg_w` | input | 1 |
| `io_check_env_pmp_24_cfg_r` | input | 1 |
| `io_check_env_pmp_24_addr` | input | 46 |
| `io_check_env_pmp_24_mask` | input | 48 |
| `io_check_env_pmp_25_cfg_l` | input | 1 |
| `io_check_env_pmp_25_cfg_a` | input | 2 |
| `io_check_env_pmp_25_cfg_x` | input | 1 |
| `io_check_env_pmp_25_cfg_w` | input | 1 |
| `io_check_env_pmp_25_cfg_r` | input | 1 |
| `io_check_env_pmp_25_addr` | input | 46 |
| `io_check_env_pmp_25_mask` | input | 48 |
| `io_check_env_pmp_26_cfg_l` | input | 1 |
| `io_check_env_pmp_26_cfg_a` | input | 2 |
| `io_check_env_pmp_26_cfg_x` | input | 1 |
| `io_check_env_pmp_26_cfg_w` | input | 1 |
| `io_check_env_pmp_26_cfg_r` | input | 1 |
| `io_check_env_pmp_26_addr` | input | 46 |
| `io_check_env_pmp_26_mask` | input | 48 |
| `io_check_env_pmp_27_cfg_l` | input | 1 |
| `io_check_env_pmp_27_cfg_a` | input | 2 |
| `io_check_env_pmp_27_cfg_x` | input | 1 |
| `io_check_env_pmp_27_cfg_w` | input | 1 |
| `io_check_env_pmp_27_cfg_r` | input | 1 |
| `io_check_env_pmp_27_addr` | input | 46 |
| `io_check_env_pmp_27_mask` | input | 48 |
| `io_check_env_pmp_28_cfg_l` | input | 1 |
| `io_check_env_pmp_28_cfg_a` | input | 2 |
| `io_check_env_pmp_28_cfg_x` | input | 1 |
| `io_check_env_pmp_28_cfg_w` | input | 1 |
| `io_check_env_pmp_28_cfg_r` | input | 1 |
| `io_check_env_pmp_28_addr` | input | 46 |
| `io_check_env_pmp_28_mask` | input | 48 |
| `io_check_env_pmp_29_cfg_l` | input | 1 |
| `io_check_env_pmp_29_cfg_a` | input | 2 |
| `io_check_env_pmp_29_cfg_x` | input | 1 |
| `io_check_env_pmp_29_cfg_w` | input | 1 |
| `io_check_env_pmp_29_cfg_r` | input | 1 |
| `io_check_env_pmp_29_addr` | input | 46 |
| `io_check_env_pmp_29_mask` | input | 48 |
| `io_check_env_pmp_30_cfg_l` | input | 1 |
| `io_check_env_pmp_30_cfg_a` | input | 2 |
| `io_check_env_pmp_30_cfg_x` | input | 1 |
| `io_check_env_pmp_30_cfg_w` | input | 1 |
| `io_check_env_pmp_30_cfg_r` | input | 1 |
| `io_check_env_pmp_30_addr` | input | 46 |
| `io_check_env_pmp_30_mask` | input | 48 |
| `io_check_env_pmp_31_cfg_l` | input | 1 |
| `io_check_env_pmp_31_cfg_a` | input | 2 |
| `io_check_env_pmp_31_cfg_x` | input | 1 |
| `io_check_env_pmp_31_cfg_w` | input | 1 |
| `io_check_env_pmp_31_cfg_r` | input | 1 |
| `io_check_env_pmp_31_addr` | input | 46 |
| `io_check_env_pmp_31_mask` | input | 48 |
| `io_check_env_pma_0_cfg_c` | input | 1 |
| `io_check_env_pma_0_cfg_atomic` | input | 1 |
| `io_check_env_pma_0_cfg_a` | input | 2 |
| `io_check_env_pma_0_cfg_x` | input | 1 |
| `io_check_env_pma_0_cfg_w` | input | 1 |
| `io_check_env_pma_0_cfg_r` | input | 1 |
| `io_check_env_pma_0_addr` | input | 46 |
| `io_check_env_pma_0_mask` | input | 48 |
| `io_check_env_pma_1_cfg_c` | input | 1 |
| `io_check_env_pma_1_cfg_atomic` | input | 1 |
| `io_check_env_pma_1_cfg_a` | input | 2 |
| `io_check_env_pma_1_cfg_x` | input | 1 |
| `io_check_env_pma_1_cfg_w` | input | 1 |
| `io_check_env_pma_1_cfg_r` | input | 1 |
| `io_check_env_pma_1_addr` | input | 46 |
| `io_check_env_pma_1_mask` | input | 48 |
| `io_check_env_pma_2_cfg_c` | input | 1 |
| `io_check_env_pma_2_cfg_atomic` | input | 1 |
| `io_check_env_pma_2_cfg_a` | input | 2 |
| `io_check_env_pma_2_cfg_x` | input | 1 |
| `io_check_env_pma_2_cfg_w` | input | 1 |
| `io_check_env_pma_2_cfg_r` | input | 1 |
| `io_check_env_pma_2_addr` | input | 46 |
| `io_check_env_pma_2_mask` | input | 48 |
| `io_check_env_pma_3_cfg_c` | input | 1 |
| `io_check_env_pma_3_cfg_atomic` | input | 1 |
| `io_check_env_pma_3_cfg_a` | input | 2 |
| `io_check_env_pma_3_cfg_x` | input | 1 |
| `io_check_env_pma_3_cfg_w` | input | 1 |
| `io_check_env_pma_3_cfg_r` | input | 1 |
| `io_check_env_pma_3_addr` | input | 46 |
| `io_check_env_pma_3_mask` | input | 48 |
| `io_check_env_pma_4_cfg_c` | input | 1 |
| `io_check_env_pma_4_cfg_atomic` | input | 1 |
| `io_check_env_pma_4_cfg_a` | input | 2 |
| `io_check_env_pma_4_cfg_x` | input | 1 |
| `io_check_env_pma_4_cfg_w` | input | 1 |
| `io_check_env_pma_4_cfg_r` | input | 1 |
| `io_check_env_pma_4_addr` | input | 46 |
| `io_check_env_pma_4_mask` | input | 48 |
| `io_check_env_pma_5_cfg_c` | input | 1 |
| `io_check_env_pma_5_cfg_atomic` | input | 1 |
| `io_check_env_pma_5_cfg_a` | input | 2 |
| `io_check_env_pma_5_cfg_x` | input | 1 |
| `io_check_env_pma_5_cfg_w` | input | 1 |
| `io_check_env_pma_5_cfg_r` | input | 1 |
| `io_check_env_pma_5_addr` | input | 46 |
| `io_check_env_pma_5_mask` | input | 48 |
| `io_check_env_pma_6_cfg_c` | input | 1 |
| `io_check_env_pma_6_cfg_atomic` | input | 1 |
| `io_check_env_pma_6_cfg_a` | input | 2 |
| `io_check_env_pma_6_cfg_x` | input | 1 |
| `io_check_env_pma_6_cfg_w` | input | 1 |
| `io_check_env_pma_6_cfg_r` | input | 1 |
| `io_check_env_pma_6_addr` | input | 46 |
| `io_check_env_pma_6_mask` | input | 48 |
| `io_check_env_pma_7_cfg_c` | input | 1 |
| `io_check_env_pma_7_cfg_atomic` | input | 1 |
| `io_check_env_pma_7_cfg_a` | input | 2 |
| `io_check_env_pma_7_cfg_x` | input | 1 |
| `io_check_env_pma_7_cfg_w` | input | 1 |
| `io_check_env_pma_7_cfg_r` | input | 1 |
| `io_check_env_pma_7_addr` | input | 46 |
| `io_check_env_pma_7_mask` | input | 48 |
| `io_check_env_pma_8_cfg_c` | input | 1 |
| `io_check_env_pma_8_cfg_atomic` | input | 1 |
| `io_check_env_pma_8_cfg_a` | input | 2 |
| `io_check_env_pma_8_cfg_x` | input | 1 |
| `io_check_env_pma_8_cfg_w` | input | 1 |
| `io_check_env_pma_8_cfg_r` | input | 1 |
| `io_check_env_pma_8_addr` | input | 46 |
| `io_check_env_pma_8_mask` | input | 48 |
| `io_check_env_pma_9_cfg_c` | input | 1 |
| `io_check_env_pma_9_cfg_atomic` | input | 1 |
| `io_check_env_pma_9_cfg_a` | input | 2 |
| `io_check_env_pma_9_cfg_x` | input | 1 |
| `io_check_env_pma_9_cfg_w` | input | 1 |
| `io_check_env_pma_9_cfg_r` | input | 1 |
| `io_check_env_pma_9_addr` | input | 46 |
| `io_check_env_pma_9_mask` | input | 48 |
| `io_check_env_pma_10_cfg_c` | input | 1 |
| `io_check_env_pma_10_cfg_atomic` | input | 1 |
| `io_check_env_pma_10_cfg_a` | input | 2 |
| `io_check_env_pma_10_cfg_x` | input | 1 |
| `io_check_env_pma_10_cfg_w` | input | 1 |
| `io_check_env_pma_10_cfg_r` | input | 1 |
| `io_check_env_pma_10_addr` | input | 46 |
| `io_check_env_pma_10_mask` | input | 48 |
| `io_check_env_pma_11_cfg_c` | input | 1 |
| `io_check_env_pma_11_cfg_atomic` | input | 1 |
| `io_check_env_pma_11_cfg_a` | input | 2 |
| `io_check_env_pma_11_cfg_x` | input | 1 |
| `io_check_env_pma_11_cfg_w` | input | 1 |
| `io_check_env_pma_11_cfg_r` | input | 1 |
| `io_check_env_pma_11_addr` | input | 46 |
| `io_check_env_pma_11_mask` | input | 48 |
| `io_check_env_pma_12_cfg_c` | input | 1 |
| `io_check_env_pma_12_cfg_atomic` | input | 1 |
| `io_check_env_pma_12_cfg_a` | input | 2 |
| `io_check_env_pma_12_cfg_x` | input | 1 |
| `io_check_env_pma_12_cfg_w` | input | 1 |
| `io_check_env_pma_12_cfg_r` | input | 1 |
| `io_check_env_pma_12_addr` | input | 46 |
| `io_check_env_pma_12_mask` | input | 48 |
| `io_check_env_pma_13_cfg_c` | input | 1 |
| `io_check_env_pma_13_cfg_atomic` | input | 1 |
| `io_check_env_pma_13_cfg_a` | input | 2 |
| `io_check_env_pma_13_cfg_x` | input | 1 |
| `io_check_env_pma_13_cfg_w` | input | 1 |
| `io_check_env_pma_13_cfg_r` | input | 1 |
| `io_check_env_pma_13_addr` | input | 46 |
| `io_check_env_pma_13_mask` | input | 48 |
| `io_check_env_pma_14_cfg_c` | input | 1 |
| `io_check_env_pma_14_cfg_atomic` | input | 1 |
| `io_check_env_pma_14_cfg_a` | input | 2 |
| `io_check_env_pma_14_cfg_x` | input | 1 |
| `io_check_env_pma_14_cfg_w` | input | 1 |
| `io_check_env_pma_14_cfg_r` | input | 1 |
| `io_check_env_pma_14_addr` | input | 46 |
| `io_check_env_pma_14_mask` | input | 48 |
| `io_check_env_pma_15_cfg_c` | input | 1 |
| `io_check_env_pma_15_cfg_atomic` | input | 1 |
| `io_check_env_pma_15_cfg_a` | input | 2 |
| `io_check_env_pma_15_cfg_x` | input | 1 |
| `io_check_env_pma_15_cfg_w` | input | 1 |
| `io_check_env_pma_15_cfg_r` | input | 1 |
| `io_check_env_pma_15_addr` | input | 46 |
| `io_check_env_pma_15_mask` | input | 48 |
| `io_check_env_pma_16_cfg_c` | input | 1 |
| `io_check_env_pma_16_cfg_atomic` | input | 1 |
| `io_check_env_pma_16_cfg_a` | input | 2 |
| `io_check_env_pma_16_cfg_x` | input | 1 |
| `io_check_env_pma_16_cfg_w` | input | 1 |
| `io_check_env_pma_16_cfg_r` | input | 1 |
| `io_check_env_pma_16_addr` | input | 46 |
| `io_check_env_pma_16_mask` | input | 48 |
| `io_check_env_pma_17_cfg_c` | input | 1 |
| `io_check_env_pma_17_cfg_atomic` | input | 1 |
| `io_check_env_pma_17_cfg_a` | input | 2 |
| `io_check_env_pma_17_cfg_x` | input | 1 |
| `io_check_env_pma_17_cfg_w` | input | 1 |
| `io_check_env_pma_17_cfg_r` | input | 1 |
| `io_check_env_pma_17_addr` | input | 46 |
| `io_check_env_pma_17_mask` | input | 48 |
| `io_check_env_pma_18_cfg_c` | input | 1 |
| `io_check_env_pma_18_cfg_atomic` | input | 1 |
| `io_check_env_pma_18_cfg_a` | input | 2 |
| `io_check_env_pma_18_cfg_x` | input | 1 |
| `io_check_env_pma_18_cfg_w` | input | 1 |
| `io_check_env_pma_18_cfg_r` | input | 1 |
| `io_check_env_pma_18_addr` | input | 46 |
| `io_check_env_pma_18_mask` | input | 48 |
| `io_check_env_pma_19_cfg_c` | input | 1 |
| `io_check_env_pma_19_cfg_atomic` | input | 1 |
| `io_check_env_pma_19_cfg_a` | input | 2 |
| `io_check_env_pma_19_cfg_x` | input | 1 |
| `io_check_env_pma_19_cfg_w` | input | 1 |
| `io_check_env_pma_19_cfg_r` | input | 1 |
| `io_check_env_pma_19_addr` | input | 46 |
| `io_check_env_pma_19_mask` | input | 48 |
| `io_check_env_pma_20_cfg_c` | input | 1 |
| `io_check_env_pma_20_cfg_atomic` | input | 1 |
| `io_check_env_pma_20_cfg_a` | input | 2 |
| `io_check_env_pma_20_cfg_x` | input | 1 |
| `io_check_env_pma_20_cfg_w` | input | 1 |
| `io_check_env_pma_20_cfg_r` | input | 1 |
| `io_check_env_pma_20_addr` | input | 46 |
| `io_check_env_pma_20_mask` | input | 48 |
| `io_check_env_pma_21_cfg_c` | input | 1 |
| `io_check_env_pma_21_cfg_atomic` | input | 1 |
| `io_check_env_pma_21_cfg_a` | input | 2 |
| `io_check_env_pma_21_cfg_x` | input | 1 |
| `io_check_env_pma_21_cfg_w` | input | 1 |
| `io_check_env_pma_21_cfg_r` | input | 1 |
| `io_check_env_pma_21_addr` | input | 46 |
| `io_check_env_pma_21_mask` | input | 48 |
| `io_check_env_pma_22_cfg_c` | input | 1 |
| `io_check_env_pma_22_cfg_atomic` | input | 1 |
| `io_check_env_pma_22_cfg_a` | input | 2 |
| `io_check_env_pma_22_cfg_x` | input | 1 |
| `io_check_env_pma_22_cfg_w` | input | 1 |
| `io_check_env_pma_22_cfg_r` | input | 1 |
| `io_check_env_pma_22_addr` | input | 46 |
| `io_check_env_pma_22_mask` | input | 48 |
| `io_check_env_pma_23_cfg_c` | input | 1 |
| `io_check_env_pma_23_cfg_atomic` | input | 1 |
| `io_check_env_pma_23_cfg_a` | input | 2 |
| `io_check_env_pma_23_cfg_x` | input | 1 |
| `io_check_env_pma_23_cfg_w` | input | 1 |
| `io_check_env_pma_23_cfg_r` | input | 1 |
| `io_check_env_pma_23_addr` | input | 46 |
| `io_check_env_pma_23_mask` | input | 48 |
| `io_check_env_pma_24_cfg_c` | input | 1 |
| `io_check_env_pma_24_cfg_atomic` | input | 1 |
| `io_check_env_pma_24_cfg_a` | input | 2 |
| `io_check_env_pma_24_cfg_x` | input | 1 |
| `io_check_env_pma_24_cfg_w` | input | 1 |
| `io_check_env_pma_24_cfg_r` | input | 1 |
| `io_check_env_pma_24_addr` | input | 46 |
| `io_check_env_pma_24_mask` | input | 48 |
| `io_check_env_pma_25_cfg_c` | input | 1 |
| `io_check_env_pma_25_cfg_atomic` | input | 1 |
| `io_check_env_pma_25_cfg_a` | input | 2 |
| `io_check_env_pma_25_cfg_x` | input | 1 |
| `io_check_env_pma_25_cfg_w` | input | 1 |
| `io_check_env_pma_25_cfg_r` | input | 1 |
| `io_check_env_pma_25_addr` | input | 46 |
| `io_check_env_pma_25_mask` | input | 48 |
| `io_check_env_pma_26_cfg_c` | input | 1 |
| `io_check_env_pma_26_cfg_atomic` | input | 1 |
| `io_check_env_pma_26_cfg_a` | input | 2 |
| `io_check_env_pma_26_cfg_x` | input | 1 |
| `io_check_env_pma_26_cfg_w` | input | 1 |
| `io_check_env_pma_26_cfg_r` | input | 1 |
| `io_check_env_pma_26_addr` | input | 46 |
| `io_check_env_pma_26_mask` | input | 48 |
| `io_check_env_pma_27_cfg_c` | input | 1 |
| `io_check_env_pma_27_cfg_atomic` | input | 1 |
| `io_check_env_pma_27_cfg_a` | input | 2 |
| `io_check_env_pma_27_cfg_x` | input | 1 |
| `io_check_env_pma_27_cfg_w` | input | 1 |
| `io_check_env_pma_27_cfg_r` | input | 1 |
| `io_check_env_pma_27_addr` | input | 46 |
| `io_check_env_pma_27_mask` | input | 48 |
| `io_check_env_pma_28_cfg_c` | input | 1 |
| `io_check_env_pma_28_cfg_atomic` | input | 1 |
| `io_check_env_pma_28_cfg_a` | input | 2 |
| `io_check_env_pma_28_cfg_x` | input | 1 |
| `io_check_env_pma_28_cfg_w` | input | 1 |
| `io_check_env_pma_28_cfg_r` | input | 1 |
| `io_check_env_pma_28_addr` | input | 46 |
| `io_check_env_pma_28_mask` | input | 48 |
| `io_check_env_pma_29_cfg_c` | input | 1 |
| `io_check_env_pma_29_cfg_atomic` | input | 1 |
| `io_check_env_pma_29_cfg_a` | input | 2 |
| `io_check_env_pma_29_cfg_x` | input | 1 |
| `io_check_env_pma_29_cfg_w` | input | 1 |
| `io_check_env_pma_29_cfg_r` | input | 1 |
| `io_check_env_pma_29_addr` | input | 46 |
| `io_check_env_pma_29_mask` | input | 48 |
| `io_check_env_pma_30_cfg_c` | input | 1 |
| `io_check_env_pma_30_cfg_atomic` | input | 1 |
| `io_check_env_pma_30_cfg_a` | input | 2 |
| `io_check_env_pma_30_cfg_x` | input | 1 |
| `io_check_env_pma_30_cfg_w` | input | 1 |
| `io_check_env_pma_30_cfg_r` | input | 1 |
| `io_check_env_pma_30_addr` | input | 46 |
| `io_check_env_pma_30_mask` | input | 48 |
| `io_check_env_pma_31_cfg_c` | input | 1 |
| `io_check_env_pma_31_cfg_atomic` | input | 1 |
| `io_check_env_pma_31_cfg_a` | input | 2 |
| `io_check_env_pma_31_cfg_x` | input | 1 |
| `io_check_env_pma_31_cfg_w` | input | 1 |
| `io_check_env_pma_31_cfg_r` | input | 1 |
| `io_check_env_pma_31_addr` | input | 46 |
| `io_check_env_pma_31_mask` | input | 48 |
| `io_req_bits_addr` | input | 48 |
| `io_req_bits_cmd` | input | 3 |
| `io_resp_ld` | output | 1 |
| `io_resp_st` | output | 1 |
| `io_resp_instr` | output | 1 |
| `io_resp_mmio` | output | 1 |
| `io_resp_atomic` | output | 1 |
