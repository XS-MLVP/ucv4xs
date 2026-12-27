
# TXREQ 验证规格

## 范围、版本与依据

本规格承接当前设计主规格 [txreq.md](../design/txreq.md) 的六个行为族、15 个 requirement 和 15 个唯一主 checkpoint，面向 `dut:l2/txreq`、真实顶层 `TXREQ`、配置 `DefaultConfig`、基线 `public-9b0eeb0a5`（commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`）。实例闭包为 `TXREQ`、`Queue16_CHIREQ`、`ram_16x137`，登记的测试入口为 `ut_project/tests`；沿用 `workspace.json`、根 fixture、唯一驱动、监视器与既有构建配方。

| 项目 | 本规格核对结果 |
| --- | --- |
| 设计合同 | 6 个互斥行为族、15 个 requirement、15 个 checkpoint；`TXREQ-R-ORACLE` 与 `TXREQ-R-VERIFY` 是横切控制，不另立“其他”行为族 |
| 当前 RTL | `TXREQ.sv` 178 行、SHA-256 `a2182bf71e12a38333e84406f81c70bd53fb43b4b9b0a38492509c0f0642f61f`；`Queue16_CHIREQ.sv` 206 行、`adbde22c1ee9fcc40c768362ea91d6c2f9dc7e9662475c53d0a21037bf836bf0`；`ram_16x137.sv` 92 行、`3392659ca95c99dcc216ce6ae31eae40147692f41c4921490041ef8db38dd20c` |
| 输入来源 | `UTProject(action="inspect")` 的文档清单为空；没有启动时已提供且后续不变的独立设计文档 |
| 依据等级 | 0 `confirmed`、7 `inferred`、8 `open`；本规格、当前 RTL、只读 `previous_project` 与旧运行均不能把候选规则升级为产品 oracle |
| 本阶段边界 | 只维护场景、等价类、独立判据来源和完成义务；不构建、不运行 DUT，不填写未执行的 `pass/fail` |

`previous_project` 仅用于复用场景 ID、模型、checker、覆盖、测试入口与上一交付已冻结的 producer/CHI 输入派生记录，并保留历史节点对应。三份当前 RTL 的字节摘要均不同于上一交付记录，旧 `public-292ba8ef6` 运行、收据、覆盖计数和 `INCOMPLETE` 结论不能绑定到当前基线。操作员补入的 Python 源码与测试起初与 `baseline.json.prior_files` 一致；当前实现阶段已按本基线调整 `model.py` 的依据文字，并在核对当前 `TXREQ.sv` 接口/字段投影与 `Queue16_CHIREQ.sv` 写读布局后，为复位收敛绑定继承的已审阅首发 profile。该复用不关闭产品级 `OPEN-PROTOCOL-01`/`OPEN-RESET-01`，也不替代当前签名运行回执。

### 当前范围与退出边界

本规格声明的 active 场景是后续应当执行的候选叶级检查，不是已经通过的验证结果。只有 7 项 `inferred` 检查具有当前实现可核对的有界候选判据；8 项 `open` 保持缺口。缺少独立协议、生产者许可、消费者观察或当前签名回执时，不得宣称产品通过、硬件验收或完整 DUT 验证完成。

最终执行必须使用本工作区新的受管构建和结果目录，保留真实 `FAIL/ERROR/XFAIL/SKIP/UNCERTAIN`，并保持原始 RTL 行覆盖率严格大于 **60%**、原生 line **99%**、branch **99%**、toggle **90%** 与功能覆盖正权重项 **100%** 的原目标。不得删分箱、降低目标、扩大豁免或使用 DUT 实际输出生成 expected。

## 硬件事务与接口切点

本规格以实际顶层端口描述事务，不以测试 API 代替硬件事件。`q` 表示由已观察入口事件与出口握手独立推导的本地在途项数，单位是队列项，范围 `0..16`；它是参考历史，不是内部 `io_count` 的直接观察。非复位沿前的 `valid/ready`、四槽、`block`、`sliceId` 与旧队首决定当沿行为；沿后才核对更新后的下一队首与组合响应。

| 接口切点与真实端口 | 生产者与接收者 | 类型、生效时点与比较义务 |
| --- | --- | --- |
| `io_pipeReq_valid`、`io_pipeReq_bits_*` | MainPipe → TXREQ | MainPipe 在有效窗口呈请求；TXREQ 没有 pipe ready 或接受回执。当前候选在非满沿前形成写资格，上升沿提交，本地接受只能通过后续唯一有效交付间接对账。产品提交许可与满态语义仍为 `OPEN-PIPE-01`。 |
| `io_mshrReq_valid`、`io_mshrReq_ready`、`io_mshrReq_bits_*` | MSHR → TXREQ；TXREQ 以 ready 回应 | `io_mshrReq_ready` 是组合许可电平；仅在非复位且 `io_mshrReq_valid && io_mshrReq_ready` 的上升沿前同高时记一次接受。等待、撤回、重提由 MSHR 合同定义，当前缺失。 |
| `io_pipeStatusVec_{1..4}_valid`、`..._bits_mshrTask`、`..._bits_txChannel[2:0]` | MainPipe 槽状态 → TXREQ | 四个状态槽是组合电平，不是事务握手。沿前快照参与候选压力；任意状态改变不直接构成入队、交付或信用事件。第 1 槽与第 2–4 槽按设计合同区分资源贡献，生产可达性仍为 OPEN。 |
| `io_toReqArb_blockMSHRReqEntrance` | TXREQ → 上游请求仲裁端 | 预测压力组合阻断电平，不等于物理满，也不表示禁止 pipe。必须在稳定组合窗口与沿前 `q`、四槽、两源 valid、`io_mshrReq_ready` 同时核对。 |
| `io_out_valid`、`io_out_ready`、`io_out_bits_*` | TXREQ → Slice/下游请求接收端；下游以 ready 回应 | 有效请求是保持电平；只在非复位上升沿前 `io_out_valid && io_out_ready` 时交付旧队首并结清一个本地 UID。停顿保持同一有效队首；沿后切换下一队首。远端接收、响应和完成不在本层直接观察。 |
| `io_sliceId[1:0]` | Slice/SAM 配置 → TXREQ | `io_sliceId` 当前组合写入有效输出的地址位 `[7:6]`，不经时钟锁存。固定配置用于稳定字段比较；停顿期间变化仅作组合探针，配置有效期与合法性为 `OPEN-SLICE-01`。 |
| `clock`、`reset` | 时钟与复位集成 → TXREQ/内部 FIFO | 正常事务在 `clock` 上升沿提交。`reset` 高有效，并在 `posedge reset` 异步撤销本地控制资格；不得虚构同步释放握手。RAM 无 reset 端口、仅同步写、组合读；复位期组合 `ready` 不构成接受。 |

### 采样和完成性规则

1. 每个被计划的事务沿必须先在沿前采完整端口快照，再执行一次时钟上升，并在稳定后采下一状态；当前环境通过 `env/monitor.py` 读取 76 个顶层端口，不读取 FIFO 指针、count 或 RAM 内部值。
2. `io_out_valid=0` 时 payload 不承担请求字段比较义务；只有有效展示和真实握手沿比较全部 26 个可见字段。`tgtID`、`srcID`、`size` 等未导出字段不得用零值、内部状态或 DUT 输出补成 expected。
3. 组合窗口不推进时钟：四槽压力、`block`、`io_mshrReq_ready` 以及 `io_sliceId` 对有效地址的组合传播在稳定后采样，不能算作事务接受或交付。
4. 异步复位断言在两条时钟沿之间制造，并在传播后、下一上升沿前检查 `io_out_valid` 撤销；释放后的首个新代次 UID 必须独立对账。RAM 内容和活跃复位副作用不按清零或拒绝语义猜测。
5. 每个 `active` 场景都要以独立输入 UID 历史完成：每个已接受 UID 只展示和交付一次，等待但未接受不计入队，取消只作用于本地未交付项，终止后观察至少两个 `io_out_ready=1` 的静默沿并确认无额外有效展示。

### 响应结果域

本 DUT 可定义的响应结果域为：本地接受并排队、有效展示、`valid && ready` 本地交付、停顿保持或阻断等待、异步本地资格撤销与恢复；系统远端响应、回收与信用属于外部合同。TXREQ 没有响应、故障、credit-return 或远端消费输入，因此不能为所有族强加 fault/refill 列，也不能把直接注入这些不存在的响应当作本层反例。外部义务保持为 gap 或出域并由上层承接。

## 等价类、边界与抽样策略

完整空间包含 `q=0..16`、四槽每槽有效/任务/通道组合、两入口四种 valid 组合、下游 ready、四个配置切片、字段位型与跨多轮回绕历史。没有必要穷举笛卡尔积：本规格对改变可观察规则的单维做穷举或边界覆盖，对高风险交互做定向组合，其余大空间只说明抽样依据并保留残余。

| 等价类 | 合法前态与历史 | 合并或拆分依据 | 正确规则与代表性错误差异 | 关联场景 |
| --- | --- | --- | --- | --- |
| 空选/单源/双源竞争 | 显式复位后的 `q=0` 或一个已知旧项；两源 payload 用不同 UID | 输入源和历史是否已有可交付旧头会改变事件，不能合并 | pipe 优先、MSHR 仅在握手时接受、至多一写；错误模型会出现 MSHR 优先、双写或同沿空态直通 | `SELECT-IDLE/PIPE/MSHR/BOTH` |
| 压力阈值与四槽贡献 | 由真实接受/交付历史建立 `q=10..16`；第一槽与其余槽分别变化 | 第一槽有效未命中、第一槽匹配、其余槽匹配、同沿释放带来不同结果 | 核对 `q+1+Σai-d`、第 5 位阈值与沿前容量；错误模型会漏扣首槽、误读通道高位或预扣同沿出队 | `PRESSURE-FIRST/OTHER-SLOTS/ALL/FULL-RELEASE/PIPE-BLOCK` |
| FIFO 空/并发/满/回绕 | 空、1、15、16 项及累计 36 次接受，并含停顿和并发 | 物理满与预测阻断不同；总数相同但顺序不同仍不合并 | 空态无直通，非满非空可一入一出，满态同沿不复用，序为入口顺序；错误模型会覆盖旧头、提前消费或丢项 | `QUEUE-EMPTY/CONCURRENT/FULL-PIPE-PROBE/WRAP` |
| 下游停顿与服务间隙 | 多个可区分 UID 已入队，ready 仅高、valid 仅高、连续或间歇服务 | 是否真实握手决定唯一交付，停顿长度检验保持而非相同结果 | 仅 `valid && ready` 沿结清旧头；错误模型会 ready-only 伪造交付、valid-only 重复消费或沿后错采下一头 | `DELIVERY-STALL/GAPS` |
| 字段投影 | 两源、逐字段位差分、四项 memAttr 与 12 个零字段 | 所有字段必须在同一写入沿冻结，字段名和宽度不可因数值巧合合并 | 共享字段取选中源，pipe 的 `qos/order/snpAttr=14/0/1`，M 取输入，12 项固定零；错误模型会串源、交换属性或截位 | `FIELDS-SOURCES/BITS/HISTORY` |
| 固定地址与 slice 组合传播 | 固定 `sliceId=0..3`、地址 bit 5/6/45 与高位 bit 46/47 差分 | 固定配置验证位映射，动态 slice 只验证组合跟随，二者响应域不同 | 当前候选投影保留 bit45、输入低六位和固定 slice；错误模型会保留 `[47:46]`、错移位或锁存 slice | `ADDRESS-FIXED/HIGH-PROBE/LIVE-PROBE` |
| 异步复位与恢复 | 空、1/4/16 项、已本地交付与未交付并存；首次 reset 高/低各 50 周期 | 异步资格撤销、本地取消、已出站终态和 RAM 副作用不是同一结果 | 断言传播后本地 `out.valid` 清除，恢复新代次不重现旧项；错误模型会同步清零、保留旧头或错误取消已出站事务 | `RESET-EMPTY/OCCUPIED/CONVERGENCE` |
| 外部合同未闭合 | 远端接受、响应、回收、信用；独立协议字段合法域；SAM 映射 | 当前端口和独立来源不足，不与本地候选混为同一结果域 | 本地握手只结清本地账；错误模型会把本地释放当系统完成或把 RTL 可接受当协议合法 | `PIPE-PERMISSION/CREDIT-SYSTEM/OBSERVE-*/PROTOCOL-LEGAL/SLICE-CONTRACT/RESET-WINDOW/RESET-OUTSTANDING/ORACLE-INDEPENDENT/VERIFY-EVIDENCE` |

定向抽样依据如下：

- 临界容量穷举 `q=10,11,12,14,15,16`，覆盖第一槽三类贡献、第 2–4 槽单独贡献、四槽全匹配和满态释放。`q=15` 的标签 16 与 17 必须同时保留 `q=14` 对照，不能只凭 `block` 区分预测原因。
- 两源竞争与旧头、ready、压力阻断交叉抽样；已验证的区分点是空态无直通、有旧头时先交付旧头、双源时 MSHR ready 撤销，以及 pipe 在非满且预测阻断时仍可能写。
- FIFO 顺序使用 36 次不同身份接受跨过 16 与 32 两个端口里程碑，并在连续/间歇服务间比较；内部指针值不进入判据。
- 字段样本对每个命名输出字段至少做一次可产生不同观察的位差分；地址除固定 slice 外，另用 bit46/47 对照和停顿中组合变化探针。
- 复位覆盖空、部分、满、已交付+未交付并存与首次高低初值。50 周期是仿真收敛实验前提，不是已确认的产品上电合同。
- 状态槽仅做与当前候选规则可区分的最小组合；任意组合属于受控端口实验，不宣称四槽生产可达。

## 要求、检查点与场景对账

| Requirement | Checkpoint | 设计行为族 | 依据 | 场景处置 |
| --- | --- | --- | --- | --- |
| `TXREQ-R-SELECT` | `TXREQ-CK-SELECT` | `G-SELECT` | inferred | active：`SELECT-IDLE/PIPE/MSHR/BOTH` |
| `TXREQ-R-PIPE` | `TXREQ-CK-PIPE` | `G-SELECT`、`G-PRESSURE` | open | deferred：`PIPE-PERMISSION` |
| `TXREQ-R-PRESSURE` | `TXREQ-CK-PRESSURE` | `G-PRESSURE` | inferred | active：`PRESSURE-FIRST/OTHER-SLOTS/ALL/FULL-RELEASE/PIPE-BLOCK` |
| `TXREQ-R-DELIVERY` | `TXREQ-CK-DELIVERY` | `G-DELIVERY` | inferred | active：`DELIVERY-STALL/GAPS` |
| `TXREQ-R-CREDIT` | `TXREQ-CK-CREDIT` | `G-DELIVERY` | open | deferred：`CREDIT-SYSTEM`；out-of-domain：`CREDIT-RESPONSE-DIRECT` |
| `TXREQ-R-QUEUE` | `TXREQ-CK-QUEUE` | `G-QUEUE`、`G-DELIVERY` | inferred | active：`QUEUE-EMPTY/CONCURRENT/FULL-PIPE-PROBE/WRAP` |
| `TXREQ-R-FIELDS` | `TXREQ-CK-FIELDS` | `G-FIELDS` | inferred | active：`FIELDS-SOURCES/BITS/HISTORY` |
| `TXREQ-R-ADDRESS` | `TXREQ-CK-ADDRESS` | `G-FIELDS` | inferred | active：`ADDRESS-FIXED/HIGH-PROBE/LIVE-PROBE` |
| `TXREQ-R-OBSERVE` | `TXREQ-CK-OBSERVE` | `G-QUEUE`、`G-FIELDS` | open | deferred：`OBSERVE-PAYLOAD/STORAGE` |
| `TXREQ-R-RESET` | `TXREQ-CK-RESET` | `G-RESET` | inferred | active：`RESET-EMPTY/OCCUPIED/CONVERGENCE` |
| `TXREQ-R-RESET-CONTRACT` | `TXREQ-CK-RESET-CONTRACT` | `G-RESET` | open | deferred：`RESET-WINDOW/OUTSTANDING` |
| `TXREQ-R-PROTOCOL` | `TXREQ-CK-PRODUCT` | `G-FIELDS`、`G-DELIVERY` | open | deferred：`PROTOCOL-LEGAL` |
| `TXREQ-R-SLICE` | `TXREQ-CK-SLICE` | `G-FIELDS` | open | deferred：`SLICE-CONTRACT` |
| `TXREQ-R-ORACLE` | `TXREQ-CK-ORACLE` | 横切 | open | deferred：`ORACLE-INDEPENDENT` |
| `TXREQ-R-VERIFY` | `TXREQ-CK-VERIFY` | 横切 | open | deferred：`VERIFY-EVIDENCE` |

场景前缀均为 `TXREQ-S-`。24 个 active 场景、10 个 deferred 场景与 1 个 out-of-domain 场景合计承接全部 15 个 requirement；deferred 与 out-of-domain 均有明确 reason，active 只表示后续执行义务，不表示已通过。

## 独立 oracle、单位与固定候选样本

### 来源与适用域

当前没有任何 `confirmed` 独立输入文档。可从当前设计合同引用的 7 项候选规则只支持 characterization 和区分性检查：选源、压力公式、FIFO 顺序、握手交付、字段投影、地址投影与本地异步复位资格。它们与当前 RTL 结构一致，但不能独立证明产品正确。协议合法域、pipe 生产许可、系统信用、SAM 映射、缺失观察、跨层复位终态和完整当前执行证据分别保持 8 个 OPEN。

身份单位必须分开：参考身份采用 `Uid(generation, source, sequence)`，在输入侧建立并随准入、等待、交付或本地取消转移；`txnID` 是 12 位线上字段，不是唯一身份。`q` 的单位是 FIFO 项，四槽不是字节数或系统信用；地址单位在当前候选中是按 64 字节分组的 48 位地址，低 6 位偏移保留，但 CHI/SAM 的字节/粒度解释仍为 OPEN。

### 当前候选字段投影

| 字段组 | pipe 选中时 | MSHR 选中时 | 证据状态与限制 |
| --- | --- | --- | --- |
| `qos`、`order`、`snpAttr` | 候选固定为 `14`、`0`、`1` | 分别取输入 | 实现/设计推断，不是已确认协议常量 |
| `txnID`、`opcode`、`addr` | 取 pipe 输入，当前 addr 经下述投影 | 取 MSHR 输入，当前 addr 经下述投影 | 位宽可核对，合法 opcode、对齐与地址域 OPEN |
| `likelyshared`、`allowRetry`、`pCrdType`、四项 `memAttr_*`、`expCompAck` | 取 pipe 输入 | 取 MSHR 输入 | 当前候选逐字段投影，生产组合 OPEN |
| 12 个固定零输出 | `returnNID`、`stashNIDValid`、`returnTxnID`、`ns`、`lpIDWithPadding`、`snoopMe`、`tagOp`、`traceTag`、`mpam_perfMonGroup`、`mpam_partID`、`mpam_mpamNS`、`rsvdc` | 同左 | 仅确认当前候选输出值，不能据此证明 CHI RES0 或常有零值 |
| 未导出输入 | `tgtID`、pipe `srcID` | `tgtID`、`size` | 顶层无对应输出；不得静默补零或用内部读写证明 |

### 地址字面候选表

下表由设计合同 `TXREQ-R-ADDRESS` 的候选投影预先冻结，用于检查位坐标和区分错误算法；不是当前 DUT 实测结果，也不证明 SAM 路由。输入和预期均为 48 位十六进制值。

| 输入 `io_*Req_bits_addr` | `io_sliceId` | 候选 `io_out_bits_addr` | 区分点 |
| --- | ---: | --- | --- |
| `0x000000000000` | 0 | `0x000000000000` | 零值基线 |
| `0x000000000001` | 0 | `0x000000000001` | 最低位保留探针 |
| `0x000000000020` | 0 / 1 | `0x000000000020` / `0x000000000060` | 输入 bit 5 保留，slice 不混入低 6 位 |
| `0x000000000040` | 0 / 1 / 2 / 3 | `0x000000000100` / `0x000000000140` / `0x000000000180` / `0x0000000001C0` | bit 6 → bit 8，slice 写 `[7:6]` |
| `0x00000000003F` | 3 | `0x0000000000FF` | 低 6 位与 slice 相邻边界 |
| `0x200000000000` | 0 / 3 | `0x800000000000` / `0x8000000000C0` | bit 45 → bit 47 |
| `0x400000000040`、`0x800000000040`、`0xC00000000040` | 2 | `0x000000000180` | 输入 `[47:46]` 丢弃的高位探针，合法性 OPEN |

### 代表性错误模型与负对照

- 选源错误：令 MSHR 覆盖 pipe、双源同沿各写一次，或把空态 ready 当直通；不同 UID 的后续首展和握手顺序应能区分。
- 压力错误：遗漏第一槽返还或预留、读取 `txChannel[2:1]`、把 `block` 当物理满、在满态预扣同沿出队；`q=14/15/16` 两侧及后续真实接受应产生不同观察。
- FIFO 错误：以上升沿后的队首追认沿前交付、满态同沿复用、按物理槽号而非入口顺序返回；并发和 36 项回绕会暴露丢项或乱序。
- 字段错误：交换 `memAttr` 位、用 pipe 常量污染 MSHR、只比较 `txnID` 而漏其余字段、将任一固定零字段置为非零；同一写入沿保存的完整字典应拒绝。
- 地址错误：保留输入 `[47:46]`、错误移位低 6 位、把 slice 写入其他位或锁存进入时的 slice；字面表和停顿组合传播探针应拒绝。
- 复位/完成错误：把异步复位模型化为同步沿、要求 RAM 清零、把 reset 期 ready 当接受、取消已本地交付项，或只用 valid/ready 单边结案；非空复位与新代次清账应拒绝。

模型或 checker 与 RTL 给出相同结果只能说明当前 characterization 一致，不能证明独立正确性。真正的产品 oracle 必须引用已确认适用合同，并先用上述错误算法证明比较路径能拒绝差异。

## 当前实现入口与节点对应

| 职责 | 当前实现 | 规划用途与边界 |
| --- | --- | --- |
| 端口、事务 | `env/bundle.py`、`transactions.py` | 严格绑定 47 输入/29 输出及位宽；`Cycle`、`Request`、`Uid`、`Expected` 表达输入侧事务和身份 |
| 唯一驱动与采样 | `env/driver.py`、`env/monitor.py` | 单写入者；沿前全通道快照、`block/ready`、四槽、slice 与 26 字段；不读内部状态 |
| 模型与比较 | `model.py`、`checker.py`、`env/agent.py` | 以输入历史和沿前期望核对旧/下一队首、逐 UID 账目与排空；属同源候选模型 |
| 覆盖 | `coverage.py` | 保留 `select/pressure/queue/fields/delivery/reset` 六组、正权重 point/cross，不增加 open 义务的假分箱 |
| 测试 | `tests/test_txreq_scenarios.py`、`tests/test_api.py`、`tests/test_envcheck.py`、`tests/test_modelcheck.py` | 24 个 active 场景都已登记入口或对应检查；自检只证明设施/一项正负对照，不能替代真实 DUT 全量 |

| 场景 | 当前登记入口或关联节点（仅静态映射） |
| --- | --- |
| `SELECT-IDLE` | `test_txreq_scenarios.py::test_select_idle` |
| `SELECT-PIPE` | `test_api.py::test_pipe_presentation_and_local_delivery` |
| `SELECT-MSHR` | `test_api.py::test_mshr_acceptance_and_backpressure` |
| `SELECT-BOTH` | `test_api.py::test_source_selection_with_old_head`、`test_empty_competition_no_bypass` |
| `PRESSURE-FIRST` | `test_pressure_first`、`test_first_slot_at_fourteen`、`test_slot_return_without_service` |
| `PRESSURE-OTHER-SLOTS` | `test_pressure_other_slots` |
| `PRESSURE-ALL` | `test_pressure_all` |
| `PRESSURE-FULL-RELEASE` | `test_pressure_full_release` |
| `PRESSURE-PIPE-BLOCK` | `test_pressure_pipe_block` |
| `QUEUE-EMPTY` | `test_queue_empty` |
| `QUEUE-CONCURRENT` | `test_queue_concurrent`、`test_random_queue_history` |
| `QUEUE-FULL-PIPE-PROBE` | `test_queue_full_pipe_probe` |
| `QUEUE-WRAP` | `test_queue_wrap`、`test_full_queue_forward_progress`、`test_random_queue_history` |
| `DELIVERY-STALL` | `test_mshr_acceptance_and_backpressure`、`test_one_stall_then_two_deliveries` |
| `DELIVERY-GAPS` | `test_delivery_gaps` |
| `FIELDS-SOURCES` | `test_fields_sources` |
| `FIELDS-BITS` | `test_fields_bits`、`test_random_queue_history` |
| `FIELDS-HISTORY` | `test_fields_history` |
| `ADDRESS-FIXED` | `test_address_fixed` |
| `ADDRESS-HIGH-PROBE` | `test_address_high_probe` |
| `ADDRESS-LIVE-PROBE` | `test_address_live_probe` |
| `RESET-EMPTY` | `test_reset_empty` |
| `RESET-OCCUPIED` | `test_api.py::test_occupied_reset_local_obligations`、`test_occupied_reset_depth_variants` |
| `RESET-CONVERGENCE` | `test_reset_convergence[high/low]`，绑定继承的已审阅 Slice 0 首发 profile，执行复位后真实接受、交付与排空路径 |

历史映射保持：上一交付的 `test_reset_convergence[high]` 与 `[low]` 在 isolated、full、refine 运行中均因 `_REVIEWED_FIRST_ISSUES` 查不到首发条目而抛出 `LookupError: PROTOCOL-LEGAL`，没有进入 TXREQ，不是 DUT 输出失败。当前测试保留历史 `public-292ba8ef6` 键，并新增 `public-9b0eeb0a5` 键，复用 `previous_project/docs/spec/verification/txreq.md#slice-0-冷态首发的条件与字段` 中已冻结的 producer 前置条件与 26 字段输入派生答案；在当前 RTL 的 16 项 MSHR 接口和写读投影核对一致后才执行。该 profile 是当前候选复位收敛检查的受控输入，不代表产品级 `OPEN-PROTOCOL-01`/`OPEN-RESET-01` 已关闭；任何缺少该来源的新基线仍须在进入 TXREQ 前保留 `LookupError`。

## 覆盖与 OPEN 承接

当前覆盖实现保持原分母与正权重定义。`COVERAGE-POLICY.json` 要求原始 line > 60%、line 99%、branch 99%、toggle 90%，功能覆盖所有正权重 group/point/cross 100%。本阶段不产生计数，也不把候选分箱命中当作独立正确性。后续全量必须在当前构建、当前选择、实际种子、逐用例比较和完成账上复核；真实缺口按缺要求、缺用例、缺观察或有依据不适用分别归因。

| OPEN | 场景缺口与影响 | 关闭条件和承接者 |
| --- | --- | --- |
| `OPEN-PROTOCOL-01` | `PROTOCOL-LEGAL`：opcode、对齐、字段组合、等待/撤回/重提及下游握手合法域未知 | CHI/TXREQ、MainPipe/MSHR、下游负责人提供本基线适用本地原件与逐字段规则 |
| `OPEN-PIPE-01` | `PIPE-PERMISSION`：pipe 无回执、满态尝试语义和父级接受身份未知 | MainPipe/Slice 负责人提供提交、保留、满态终态及可绑定父级身份观察 |
| `OPEN-CREDIT-01` | `CREDIT-SYSTEM`：远端接受、响应、回收、信用与进展不可见 | 系统/MSHR/下游负责人提供逐 UID 守恒、事件和进展合同及观察 |
| `OPEN-SLICE-01` | `SLICE-CONTRACT`：地址高位取舍、SAM 映射和停顿期配置生命周期未知 | Slice/SAM 负责人提供位坐标、对齐、地址域、配置有效期和稳定条款 |
| `OPEN-OBSERVE-01` | `OBSERVE-PAYLOAD/STORAGE`：缺失字段、count/RAM 回执、内部读写不可观察 | 消费者/设计与验证负责人明确必要性，并给同基线认可观察或结构证明 |
| `OPEN-RESET-01` | `RESET-WINDOW/OUTSTANDING`：上电许可、同步释放、活跃复位和已出站终态未知 | 复位集成与下游/MSHR 负责人提供生产窗口、释放规则、跨层终态及观察 |
| `OPEN-ORACLE-01` | `ORACLE-INDEPENDENT`：当前仅 7 项 inferred，无 confirmed 产品规则 | 设计负责人提供评审过的本基线独立条款；验证侧派生 expected 和正负控制 |
| `OPEN-VERIFY-01` | `VERIFY-EVIDENCE`：当前阶段无本基线构建、执行、比较和覆盖回执 | 后续受管执行当前构建、定向与稳定全量，完成原生覆盖审阅并保留真实失败 |

## 类别与结果域矩阵

下表是场景计划及残余的正文视图；机器条目见文末 `behavior_matrix`。`planned` 只表示后续执行义务，`gap`、`na` 与 `out-of-domain` 均不代表通过。

| 行为族及等价类 | 本地接受、展示、交付 | 等待、阻断、保持 | 异步本地复位 | 外部合同与未证明 |
| --- | --- | --- | --- | --- |
| `G-SELECT` 空选、单源、双源 | planned：`SELECT-PIPE/MSHR/BOTH` | planned：`SELECT-IDLE/BOTH` | na：普通择源要求非 reset；取消由 `RESET` 承接 | gap：`PIPE-PERMISSION/PROTOCOL-LEGAL/ORACLE-INDEPENDENT` |
| `G-PRESSURE` 阈前/阈后、四槽、满态释放 | planned：`PRESSURE-PIPE-BLOCK/FULL-RELEASE` | planned：`PRESSURE-FIRST/OTHER-SLOTS/ALL/FULL-RELEASE/PIPE-BLOCK` | na：压力比较在稳定非 reset 窗口；复位另列 | gap：`PIPE-PERMISSION/CREDIT-SYSTEM/ORACLE-INDEPENDENT` |
| `G-QUEUE` 空、并发、满、回绕 | planned：`QUEUE-EMPTY/CONCURRENT/WRAP` | planned：`QUEUE-FULL-PIPE-PROBE/CONCURRENT/WRAP/DELIVERY-STALL` | planned 关联项：`RESET-OCCUPIED` 撤销本地资格 | gap：`OBSERVE-STORAGE/ORACLE-INDEPENDENT` |
| `G-FIELDS` 源、位、地址、slice | planned：`FIELDS-SOURCES/BITS/HISTORY/ADDRESS-FIXED/HIGH-PROBE` | planned：`FIELDS-HISTORY/ADDRESS-FIXED/LIVE-PROBE` | na：只对有效旧队首比较；复位后首项由 `RESET` 承接 | gap：`OBSERVE-PAYLOAD/PROTOCOL-LEGAL/SLICE-CONTRACT` |
| `G-DELIVERY` 停顿、连续/间歇服务 | planned：`DELIVERY-STALL/GAPS/QUEUE-CONCURRENT` | planned：`DELIVERY-STALL/GAPS` 保持旧头 | planned 关联项：`RESET-OCCUPIED` 区分已交付与待交付 | gap：`CREDIT-SYSTEM/RESET-OUTSTANDING/PROTOCOL-LEGAL`；直接响应注入 out-of-domain |
| `G-RESET` 空/部分/满、首次高低 | planned：`RESET-EMPTY/OCCUPIED/CONVERGENCE` 恢复新 UID | planned：`RESET-EMPTY/OCCUPIED` 复位窗无接受 | planned：异步资格撤销、恢复与两沿静默 | gap：`RESET-WINDOW/OUTSTANDING/ORACLE-INDEPENDENT` |
| 全六族横切 | gap：`ORACLE-INDEPENDENT`、`VERIFY-EVIDENCE` | gap：无产品许可下不判完整 | gap：当前无本基线签名执行 | gap：尚需当前受管执行与覆盖审阅 |

## 结构化场景与矩阵

以下 YAML 是当前基线的计划、缺口和出域登记；未填写任何未执行的 `pass/fail`。所有 active 场景均需在未来执行阶段用实际节点、输入历史、独立/候选判据和逐 UID 完成账核对。

```yaml
kind: verification
dut: txreq
behavior_matrix:
- scenario: TXREQ-S-SELECT-IDLE
  outcome: 空选/无输入时不产生新 UID，非空旧头仍可在握手沿交付
  status: planned
- scenario: TXREQ-S-SELECT-PIPE
  outcome: 非满 pipe 候选排队后唯一展示并本地交付
  status: planned
- scenario: TXREQ-S-SELECT-MSHR
  outcome: MSHR valid && ready 握手接受、总线变化不破坏已存字段
  status: planned
- scenario: TXREQ-S-SELECT-BOTH
  outcome: 双源争用仅选 pipe，旧头先交付，等待 MSHR 后接受
  status: planned
- scenario: TXREQ-S-PIPE-PERMISSION
  outcome: pipe 发射的产品提交许可、满态拒绝/重试与父级终态
  status: gap
  reason: OPEN-PIPE-01：缺 MainPipe/Slice 当前基线的提交、保留、满态规则及父级身份观察，当前结构只能作候选刻画。
- scenario: TXREQ-S-PRESSURE-FIRST
  outcome: 第一槽三类贡献、q=14/15 阈值与等待项组合解阻后接受
  status: planned
- scenario: TXREQ-S-PRESSURE-OTHER-SLOTS
  outcome: 第 2/3/4 槽匹配与非匹配及通道低位选择
  status: planned
- scenario: TXREQ-S-PRESSURE-ALL
  outcome: 四槽叠加、逐槽缺失及 q=10/11/12/16 阈值
  status: planned
- scenario: TXREQ-S-PRESSURE-FULL-RELEASE
  outcome: 满态同沿不预扣释放，第 1 槽返还与否决定下一沿准入
  status: planned
- scenario: TXREQ-S-PRESSURE-PIPE-BLOCK
  outcome: 预测阻断仍允许非满 pipe 候选，同时阻断 MSHR
  status: planned
- scenario: TXREQ-S-QUEUE-EMPTY
  outcome: 空态无直通，接受后最早下一沿交付
  status: planned
- scenario: TXREQ-S-QUEUE-CONCURRENT
  outcome: 非满非空同沿入口与旧头交付并发
  status: planned
- scenario: TXREQ-S-QUEUE-FULL-PIPE-PROBE
  outcome: 物理满态 pipe 端口尝试、同沿出队与不复用刻画
  status: planned
- scenario: TXREQ-S-QUEUE-FULL-PIPE-PROBE
  outcome: 满态 pipe 尝试的产品合法拒绝、重试或丢项终态
  status: gap
  reason: OPEN-PIPE-01：候选探针只能观察当前满态无本地写，不能决定无 ready 提交是否允许静默丢弃。
- scenario: TXREQ-S-QUEUE-WRAP
  outcome: 超过 16 与 32 项里程碑后的 FIFO 顺序、停顿和满态第 17 项
  status: planned
- scenario: TXREQ-S-DELIVERY-STALL
  outcome: 单拍/多拍背压保持旧头，恢复后按旧新顺序交付
  status: planned
- scenario: TXREQ-S-DELIVERY-GAPS
  outcome: 连续与间歇 ready 下仅在 valid && ready 沿按序结清
  status: planned
- scenario: TXREQ-S-CREDIT-SYSTEM
  outcome: 本地握手后的远端接受、响应、回收、信用与有界进展
  status: gap
  reason: OPEN-CREDIT-01、OPEN-PROTOCOL-01：缺少系统事件、信用守恒规则与逐 UID 上层观察。
- scenario: TXREQ-S-CREDIT-RESPONSE-DIRECT
  outcome: 直接向 TXREQ 注入 CHI 响应、fault 或 credit-return
  status: out-of-domain
  reason: TXREQ 顶层没有响应、故障或 credit-return 输入；该义务由上层系统/MSHR 承接，不能作为叶级直接刺激。
- scenario: TXREQ-S-FIELDS-SOURCES
  outcome: pipe/MSHR 选源、固定三项、共享字段及 12 个零字段完整投影
  status: planned
- scenario: TXREQ-S-FIELDS-BITS
  outcome: 逐命名字段位宽、memAttr 单置与非置位后的字段保真
  status: planned
- scenario: TXREQ-S-FIELDS-HISTORY
  outcome: 多项历史与停顿下字段按准入沿冻结并按序交付
  status: planned
- scenario: TXREQ-S-ADDRESS-FIXED
  outcome: 固定 sliceId 下地址 bit5/6/45、低六位及 slice 位投影
  status: planned
- scenario: TXREQ-S-ADDRESS-HIGH-PROBE
  outcome: 输入地址 [47:46] 高位差分的候选可见投影刻画
  status: planned
- scenario: TXREQ-S-ADDRESS-LIVE-PROBE
  outcome: 同一停顿有效旧头对 io_sliceId 组合变化的地址跟随
  status: planned
- scenario: TXREQ-S-OBSERVE-PAYLOAD
  outcome: tgtID、srcID、size 等未导出字段的消费者必要性与观察
  status: gap
  reason: OPEN-OBSERVE-01：当前顶层无这些输出，消费者格式与必要性未确认；不得静默补零或删义务。
- scenario: TXREQ-S-OBSERVE-STORAGE
  outcome: 内部 count、指针、RAM 读写资格与回执的必要观察
  status: gap
  reason: OPEN-OBSERVE-01：当前只允许采 76 个顶层端口；内部义务是否必验及认可观察点未提供。
- scenario: TXREQ-S-PROTOCOL-LEGAL
  outcome: CHI 与本地接口 opcode、对齐、保留值、字段组合和握手合法域
  status: gap
  reason: OPEN-PROTOCOL-01：缺当前基线适用的独立协议原件、真实生产许可与消费者字段规则。
- scenario: TXREQ-S-SLICE-CONTRACT
  outcome: SAM 地址位映射、合法地址域、配置生命周期及停顿稳定
  status: gap
  reason: OPEN-SLICE-01：当前固定字面表和动态组合探针不能证明系统地址映射或重配合法。
- scenario: TXREQ-S-RESET-EMPTY
  outcome: 空态无上升沿的异步资格撤销与释放后首新 UID 恢复
  status: planned
- scenario: TXREQ-S-RESET-OCCUPIED
  outcome: 非空本地项异步取消，已交付身份保留，新代次无旧项重现
  status: planned
- scenario: TXREQ-S-RESET-WINDOW
  outcome: 上电初值、活跃输入、异步释放相位和 RAM 写副作用的产品规则
  status: gap
  reason: OPEN-RESET-01、OPEN-OBSERVE-01：复位集成窗口、非静默许可、RAM/父级观察未提供。
- scenario: TXREQ-S-RESET-OUTSTANDING
  outcome: 已本地出站 D、仍待交付 U 和复位后 N 的跨层终态
  status: gap
  reason: OPEN-RESET-01、OPEN-CREDIT-01：缺已出站请求的存续、取消、重试规则与父级观察。
- scenario: TXREQ-S-ORACLE-INDEPENDENT
  outcome: 七项候选升级为独立产品 expected 及可拒绝同源错误的控制
  status: gap
  reason: OPEN-ORACLE-01：当前 0 confirmed，缺评审后的独立微架构/协议/上下游条款。
- scenario: TXREQ-S-VERIFY-EVIDENCE
  outcome: 当前基线受管构建、执行、逐 UID 比较、覆盖与失败证据闭环
  status: gap
  reason: OPEN-VERIFY-01：本阶段不运行 DUT；需后续在当前新结果目录取得签名 full 与原生/功能覆盖审阅。
- scenario: TXREQ-S-RESET-CONVERGENCE
  outcome: 首次 reset 高/低经 50 周期后空态、同一新代次 UID 唯一交付及两侧历史一致
  status: planned
- scenario: TXREQ-S-SELECT-PIPE
  outcome: 把 pipe 或等待 MSHR 当作额外完成握手
  status: na
  reason: pipe 没有 ready/拒绝回执，四槽和 MSHR 等待电平本身不是事务接受；产品许可另由 PIPE-PERMISSION gap 承接。
- scenario: TXREQ-S-PRESSURE-ALL
  outcome: 仅改变四槽组合即创建事务接受、完成或信用事件
  status: na
  reason: 四槽是组合状态输入，无独立握手；压力响应只能是组合 block/ready，真实接受仍须 valid && ready 上升沿。
- scenario: TXREQ-S-FIELDS-BITS
  outcome: 对 io_out_valid=0 的无效 payload 强制逐字段相等
  status: na
  reason: 设计合同明确 invalid payload 不承担请求字段比较义务；有效展示和握手沿才比较全部可见字段。
- scenario: TXREQ-S-RESET-EMPTY
  outcome: 要求 ram_16x137 在 reset 时清零
  status: na
  reason: RAM 无 reset 端口，当前本地复位合同只撤销控制资格；活跃 reset 写副作用仍保留 OPEN-RESET-01，不把清零或禁止写推成已确认要求。
scenarios:
- id: TXREQ-S-SELECT-IDLE
  requirement: TXREQ-R-SELECT
  stimulus: 显式复位后建立 q=0，或有已知旧 UID 的 q=1；四槽静默、io_out_ready=1，MainPipe io_pipeReq_valid=0、MSHR io_mshrReq_valid=0，并改变两路无效 payload。沿前记录输入；在
    q=1 段沿上保持无源，观察旧头交付。该历史是受控候选前态，生产许可仍 OPEN。
  expected: 响应域为无新接受及旧头本地交付。空态 io_out_valid=0，即使 io_mshrReq_ready=1 也不记接受；q=1 无源时只交付原旧 UID。错误地以 ready、无效 payload 或组合变化生成 UID
    会产生额外展示或错误交付。
  oracle: inferred，非独立产品 oracle：当前设计合同 TXREQ-CK-SELECT 与 TXREQ-CK-DELIVERY，沿前 q 和输入 UID 历史推导；inputs/rtl/TXREQ.sv#L103-L175。
  completion: 逐沿核对 io_mshrReq_ready、block、io_out_valid/ready 和旧头字段；空态零接受零交付，非空段仅结清原旧 UID，再查两个 ready 高静默沿。
  status: active
- id: TXREQ-S-SELECT-PIPE
  requirement: TXREQ-R-SELECT
  stimulus: 从显式复位后的 q=0、四槽静默、MSHR valid=0 开始；MainPipe 在一个上升沿前驱动 io_pipeReq_valid=1 和完整 io_pipeReq_bits_*，沿后撤销；下游先 io_out_ready=0，后持续为
    1。发出者为 MainPipe，接收者为本地下游，pipe 无 ready 回执。
  expected: 响应域为 pipe 候选排队和本地交付。沿前 MSHR ready=0、block=0；非满 pipe 形成唯一候选，沿后先展示该 UID，下一真实握手交付且字段来自 pipe。错误地把 MSHR ready 当写许可、漏写或空态直通会改变后续首展/交付沿。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-SELECT 与 TXREQ-CK-FIELDS 的当前候选规则，结合输入 UID；pipe 生产许可受 OPEN-PIPE-01 限制。
  completion: 冻结 pipe payload，检查沿后首展和一次唯一 io_out_valid && io_out_ready 交付，逐字段比较，排空后两个静默沿无额外 UID。
  status: active
- id: TXREQ-S-SELECT-MSHR
  requirement: TXREQ-R-SELECT
  stimulus: 从 q=0、四槽静默、pipe valid=0 建立受控前态；MSHR 在沿前驱动 io_mshrReq_valid=1 与完整 payload，且 io_mshrReq_ready=1。下游先 io_out_ready=0；接受后
    MSHR 撤销 valid 并改变无效 payload，随后下游 ready=1。
  expected: 响应域为 MSHR 握手接受和旧请求保持。仅在非复位上升沿前 valid && ready 同高时接受一次；沿后展示该 M，总线撤销或变化不改变已队列字段，恢复 ready 后唯一交付。错误地以 valid 单边或采出队时总线字段会多计或错值。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-SELECT 与 TXREQ-CK-FIELDS；MSHR 等待/撤回规则仍受 OPEN-PROTOCOL-01 限制。
  completion: 核对接受沿、完整字段和一次交付，M UID 恰好结清一次；排空后两个静默沿无额外展示/握手。
  status: active
- id: TXREQ-S-SELECT-BOTH
  requirement: TXREQ-R-SELECT
  stimulus: 一组先由 MSHR 握手建立旧头 H，再在同沿让 MainPipe 呈不同 UID 的 P、MSHR 呈不同 UID 的 M；沿前非满、固定 sliceId，io_out_ready=1。下一沿撤 pipe，MSHR 在受控实验中保持
    M 至可接受沿。另一组从空态重复双源竞争并令 ready=1。
  expected: 响应域为竞争择源、旧头交付和等待。有旧头竞争沿先交付 H，候选只入 P，io_mshrReq_ready=0，M 不记接受；下一非争用沿接受并交付 P，随后交付 M。空态竞争无交付且无直通，沿后首展 P。错误反优先、双写、提前接受
    M 或用新头替代 H 会改变顺序。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-SELECT、TXREQ-CK-QUEUE 与输入 UID 历史；MSHR 保持和 MainPipe 提交合法性待 OPEN-PROTOCOL-01/OPEN-PIPE-01。
  completion: 有旧头组依次结清 H、P、M，空态组依次结清 P、M；每 UID 只接受/交付一次，等待不改账，末尾两个静默沿无额外输出。
  status: active
- id: TXREQ-S-PIPE-PERMISSION
  requirement: TXREQ-R-PIPE
  stimulus: 取得 MainPipe/Slice 对当前基线的提交、保留、满态和父级身份规则后，构造合法非满预测阻断、双源争用以及获准满态 pipe 发射（含同沿出队）历史。当前没有该独立许可，不能仅靠端口可驱动性建立产品场景。
  expected: 响应域为 pipe 每次实际发射的本地终态或合同允许的拒绝/重试。expected 须由父级提交身份和独立规则确定；不得把没有 ready 的 pipe.valid 直接称握手，也不得把 RTL 满时不写自动认作产品合法丢弃。
  oracle: open：OPEN-PIPE-01。现有 inferred 结构仅显示 pipe 无回执及满态不复用，不能确定产品终态。
  completion: 逐发射绑定父级许可和 UID，检查后续本地交付或合同指定终态；无父级观察和终态定义前不得关闭。
  status: deferred
  reason: MainPipe/Slice 负责人需提供当前基线的提交/保留许可、满态可达性与父级身份观察；缺此证据时 pipe 发射和满态样本仅能作端口探针。
- id: TXREQ-S-PRESSURE-FIRST
  requirement: TXREQ-R-PRESSURE
  stimulus: 由可追踪 MSHR 握手与停顿历史建立 q=15 或 q=14，四槽第 1 槽分别设为无效、有效未命中、有效匹配，并差分 mshrTask 与 txChannel 低位/高位；另一个 q=15 样本保持同一等待 M，先把第
    1 槽置无效等待，再改为有效未命中但不服务。所有组合是声明的受控状态实验。
  expected: 响应域为组合 block、MSHR ready 与等待恢复。按当前候选公式，q=15 三类首槽贡献对应预测 16/15/17，block 与 M.ready 分别翻转；q=14 区分预测 15/16 以排除漏计匹配。槽改为主机组合解阻后，只在下一上升沿接受一次，不能由组合变化创建
    UID。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-PRESSURE 的资源分类和沿前 q；状态生产可达性及信用含义 OPEN。
  completion: 核对每个稳定组合窗口与后续真实接受；分别排空原 14 或 15 项及末项，按 UID 顺序唯一交付，随后两个静默沿无多余输出。
  status: active
- id: TXREQ-S-PRESSURE-OTHER-SLOTS
  requirement: TXREQ-R-PRESSURE
  stimulus: 从 q=14、第 1 槽无效、io_out_ready=0、两入口 valid=0 起始，依次单独驱动第 2、3、4 槽为匹配，再对照 valid=0、mshrTask=0、txChannel=2 或 3 的组合；其余槽静默。每项从独立复位历史或已知恢复点开始。
  expected: 响应域为组合压力。每个稳定匹配槽把候选从阈前推到 block=1/ready=0；无效、非 mshrTask 或 txChannel 低位为 0 时仍允许。错误忽略某槽、使用高位通道或要求完整通道等于 1 会产生不同电平。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-PRESSURE；四槽编码与生产可达性未确认。
  completion: 逐一稳定采样 block/ready，期间不记 status 为事务；各段排空 14 个旧 UID，确保每身份一次交付和末尾静默。
  status: active
- id: TXREQ-S-PRESSURE-ALL
  requirement: TXREQ-R-PRESSURE
  stimulus: 由真实 MSHR 接受历史建立 q=10、11、12、16，保持下游不服务；先令四槽全匹配，再从全匹配中各去掉一个槽形成对照。q=16 以 FILL16 建立，所有样本记录沿前 q 与四槽组合。
  expected: 响应域为阈值和满态阻断。按当前候选，全匹配时 q=10/11/12/16 的预测分别跨过相应阈界；逐槽去掉贡献后 q=11 降为不阻断而 q=12 保持阻断，q=16 仍不因低位回绕变成空。错误累加、丢槽或忽略第 5 位会产生不同组合电平。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-PRESSURE；只验证当前候选压力函数，不证明四槽生产合法性或系统信用。
  completion: 核对全匹配与逐槽缺失时沿前/沿后 block、ready 和零交付副作用；撤下状态后按 10/11/12/16 项排空并查清账与两个静默沿。
  status: active
- id: TXREQ-S-PRESSURE-FULL-RELEASE
  requirement: TXREQ-R-PRESSURE
  stimulus: 从两个 FILL16 历史开始，pipe valid=0，MSHR 保持同一未接受 M，io_out_ready 从低恢复。一组第 1 槽为有效未匹配，另一组四槽静默；每个服务沿先冻结旧头，释放后分别停一沿或连续服务。
  expected: 响应域为满态释放、等待和下一沿准入。首释放沿 q=16，两组都只交付旧头且不接受 M；第 1 槽未匹配时 q=15 即解阻，M 在下一沿接受；四槽静默时 q=15 仍阻断，到 q=14 才接受。错误预扣同沿出队或沿后回填会提前接受。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-PRESSURE 与 TXREQ-CK-QUEUE；FILL16 和首槽类别是受控候选历史。
  completion: 按相对服务沿核对 block/ready、实际 M 接受与旧头交付，原 16 UID 加末尾 M 按序各一次；停止注入后排空并查两个静默沿。
  status: active
- id: TXREQ-S-PRESSURE-PIPE-BLOCK
  requirement: TXREQ-R-PRESSURE
  stimulus: 以 FILL15 建立 q=15，四槽静默使预测阻断，io_out_ready=0；MainPipe 在一沿呈 P，MSHR 同时呈不同 UID 的 M，block=1。随后撤 pipe、把第 1 槽改为有效未匹配，并在服务一个旧头后停顿；无
    pipe 的同前态作配对。
  expected: 响应域为 pipe 写候选、MSHR 阻断和释放后接受。预测 block 只使 MSHR ready 低；物理非满时 pipe 候选仍可写入，使 q 到 16，释放旧头后 q 回 15 并解除对应阻断，M 在允许沿接受。错误把
    block 当 pipe 禁止、同沿接受 M 或提前复用释放槽都会改变 UID 序列。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-PRESSURE、TXREQ-CK-SELECT 与独立 FIFO 历史；产品 pipe 许可仍 OPEN-PIPE-01。
  completion: 逐沿核对 block、MSHR ready、旧头交付与竞争；原 15 项和 P/M 各一次按序交付，无 pipe 对照不出现 P，末查两个静默沿。
  status: active
- id: TXREQ-S-QUEUE-EMPTY
  requirement: TXREQ-R-QUEUE
  stimulus: 从显式复位后的 q=0、四槽静默、pipe valid=0、io_out_ready=1，MSHR 在沿前送 M；沿后撤 valid。配对从 q=1 且有旧头 H 的同输入开始，区分空态和已占用前态。
  expected: 响应域为空态无直通和本地完成。空态接受沿前 io_out_valid=0，M 被接受但不直通；沿后首展 M，最早下一上升沿握手交付。已有 H 时沿前交付 H。错误同沿展示/交付 M 会在空态配对产生多一次交付。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-QUEUE 与 TXREQ-CK-DELIVERY；输入 UID 历史不读取内部 count。
  completion: 分别记录接受沿前后状态；空态只交付 M 一次，已占用态 H/M 按序各一次，结束后两个 ready 高静默沿无输出。
  status: active
- id: TXREQ-S-QUEUE-CONCURRENT
  requirement: TXREQ-R-QUEUE
  stimulus: 先由 MSHR 连续握手 A、B 建立 q=2，固定 sliceId、四槽静默。io_out_ready=1 时在同一上升沿前送新 MSHR C；配对令 ready=0 但仍接受 C。随后两入口静默连续服务。
  expected: 响应域为非满非空同沿入队与旧头交付。ready=1 沿先交付 A 并接受 C，沿后下一头为 B，继续交付 B、C；停顿对照只入 C 不交付 A。错误用沿后队首比较、丢并发事件或覆盖旧头会改变顺序/账目。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-QUEUE 与 TXREQ-CK-DELIVERY，输入历史从实际 M 握手建立。
  completion: 核对两个入口/出口真实握手和沿前旧头；每个 A/B/C UID 一次交付，停顿对照无提前消费，末尾两个静默沿。
  status: active
- id: TXREQ-S-QUEUE-FULL-PIPE-PROBE
  requirement: TXREQ-R-QUEUE
  stimulus: 由 16 个不同 MSHR UID 建立 FILL16；MainPipe 仅在一沿驱动 io_pipeReq_valid=1 和不同 UID P，MSHR valid=0。分别在 io_out_ready=0 和 1 的独立历史执行，并做非满
    q=15 pipe 对照。该满态 pipe 发射明确标为非产品许可探针。
  expected: 响应域为物理满边界刻画。当前候选显示 q=16 时 pipe 尝试无本地写资格；若 ready=1 仅交付旧头，不能同沿复用释放槽，最终只出现原 16 UID；q=15 对照可出现 P。错误同沿满槽复用、覆盖旧头或隐式延迟接受
    P 会产生第 17 个 UID 或丢旧项。
  oracle: inferred characterization，非独立产品 oracle：TXREQ-CK-QUEUE 与当前队列结构；满态 pipe 产品终态仍归 OPEN-PIPE-01。
  completion: 从满态沿前快照逐沿排空原 16 UID，确认 P 未交付，并验证非满对照出现 P；末尾两个静默沿，不将无 P 推断为产品合法拒绝。
  status: active
- id: TXREQ-S-QUEUE-WRAP
  requirement: TXREQ-R-QUEUE
  stimulus: 固定 sliceId、四槽静默，由 MSHR 实际握手在一段不复位历史中接受 36 个不同 UID，分别采用连续服务与含停顿/单入单出/并发的间歇服务。另一组先 FILL16，保持第 17 项 M.valid，停顿一沿后连续服务。递增
    opcode 仅作端口刻画。
  expected: 响应域为跨回绕的顺序、满态等待和局部完成。第一类两种服务均按接受顺序交付 36 项，在第 15–17 与 31–33 项检查相邻身份；停顿不推进队首。第二类前两次只为旧头，第三服务沿接受第 17 项并继续按序交付。错误按物理槽号、提前消费、覆盖或遗留尾项会显现。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-QUEUE、TXREQ-CK-DELIVERY 和输入 UID 序列；内部指针读数不参与判据。
  completion: 第一类各核对 36 次真实接受与 36 次交付，第二类核对 17 次接受与交付；每个 UID 恰好一次，最后连续两个 ready 高沿无有效输出。
  status: active
- id: TXREQ-S-DELIVERY-STALL
  requirement: TXREQ-R-DELIVERY
  stimulus: 从空态、固定 sliceId、MSHR 连续握手 A、B 建立队列，pipe/四槽静默。A 接受时下游停；以 A 有效且接受 B 的沿为首个停顿沿，分别停一拍或至少三拍。B 后撤 MSHR valid 并改变无效 payload，再恢复连续
    ready。
  expected: 响应域为保持、背压和恢复后的本地交付。空态 ready 单高不消费；每个停顿沿前后 A 有效且 26 字段不变，未发生交付；恢复后先结清 A 再 B。错误按 valid-only 消费、沿后采下一头或多拍后丢 A 会改变交付身份/次数。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-DELIVERY、TXREQ-CK-QUEUE 与冻结输入字段；下游服务窗口合同仍 OPEN。
  completion: 核对两个接受、精确停顿长度、每次有效展示及两次握手；A/B 各结清一次，排空后两个静默沿无展示或握手。
  status: active
- id: TXREQ-S-DELIVERY-GAPS
  requirement: TXREQ-R-DELIVERY
  stimulus: 从许可的候选 MSHR 历史建立 A/B/C 三项，固定 sliceId、无新输入，分别用连续 ready=1 与 ready 序列 1,0,1,0,1 服务。每个上升沿前采 valid/ready 与完整旧头。
  expected: 响应域为连续与间歇本地交付。两种服务都只在 valid && ready 沿按 A、B、C 结清；ready 低沿保持当前有效项不变。错误 ready-only 交付、valid-only 重复、握手后错采下一头或按固定时间完成会改变序列或字段归属。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-DELIVERY 与输入 UID 历史；只证明本地有界服务，不推断远端完成。
  completion: 三次真实握手逐 UID 比较全字段，之后无待交付本地 UID，并观察两个 ready 高静默沿无额外输出。
  status: active
- id: TXREQ-S-CREDIT-SYSTEM
  requirement: TXREQ-R-CREDIT
  stimulus: 在系统/MSHR 与下游合同确认后，由合法生产者发两个同信用类别但不同 UID 的请求；TXREQ 本地握手后，一个远端响应延迟，另一个正常。须同时采本地交付、下游接收、远端响应、MSHR 回收和信用事件。
  expected: 响应域为本地释放与系统终态分离。独立合同应定义远端接受、响应归属、回收、信用返还及有界进展；延迟对照须区分把本地 out 握手当远端完成或信用归还的错误。
  oracle: open：OPEN-CREDIT-01 与 OPEN-PROTOCOL-01；现有 TXREQ 端口没有响应、回收或信用观察。
  completion: 父级/系统逐 UID 对账本地交付、远端接受、响应、回收和信用守恒；单个本地握手只关闭本地义务，其余保持缺口。
  status: deferred
  reason: 系统/MSHR 与下游负责人需给出当前基线的信用类别、延迟响应、回收/信用事件、守恒关系和可绑定观察。
- id: TXREQ-S-CREDIT-RESPONSE-DIRECT
  requirement: TXREQ-R-CREDIT
  stimulus: 不向 TXREQ 直接注入不存在的 CHI RSP、DAT、响应 fault 或 credit-return 信号；当前顶层没有这些输入。远端义务由 TXREQ-S-CREDIT-SYSTEM 在上层承接。
  expected: 响应域不适用于本层直接刺激；本规格不定义没有端口的响应预期，也不把缺失响应解释为无需验证。
  oracle: inputs/rtl/TXREQ.sv#L2-L79 的 76 个顶层端口与当前设计责任边界。
  completion: 由系统/MSHR/实际下游按独立接口合同执行；TXREQ 只完成本地入口与请求握手范围内的对账。
  status: out-of-domain
  reason: TXREQ 没有响应、故障或信用返回输入；直接注入超出叶级 DUT 责任，但不能排除上层响应/信用验证义务。
- id: TXREQ-S-FIELDS-SOURCES
  requirement: TXREQ-R-FIELDS
  stimulus: 在非满候选前态分别由 MainPipe 与 MSHR 发送不同 UID 的 P/M，令 txnID、opcode、memAttr 等共享字段有差异；MSHR 用 qos/order/snpAttr=3/2/0，pipe
    候选常量为 14/0/1，未选源填不同位型。下游先停后服务；字段位型仅作候选刻画。
  expected: 响应域为有效展示与本地交付的完整字段投影。pipe 的三项用 14/0/1，MSHR 三项取输入，共享字段按选中源冻结，12 个固定零字段逐项为零，地址按候选映射。错误串源、把 M 也固定或从当前总线重建会改变全字段字典。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-FIELDS 与 TXREQ-CK-ADDRESS 的当前候选表；CHI 字段合法性 OPEN。
  completion: 各源一次真实准入，停顿和握手沿比较全部 26 个可见字段；每个 UID 恰好交付一次，末尾两个静默沿。
  status: active
- id: TXREQ-S-FIELDS-BITS
  requirement: TXREQ-R-FIELDS
  stimulus: 分别从 pipe/MSHR 非满入口发送单项位差分，覆盖 txnID 高低位、7 位 opcode、pCrdType、likelyshared、allowRetry、expCompAck、MSHR qos/order/snpAttr，以及
    memAttr 全零和四个单置位；固定 sliceId，其他字段保持可区分基线。
  expected: 响应域为逐命名字段保真。只有目标输出位和对应字段随输入改变，其余可见字段保持；四项 memAttr 不得互换，txnID/opcode 不得截位，12 个零字段保持零。字段串位或漏字段会改变完整字典。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-FIELDS；非法字段组合不作协议拒绝判定。
  completion: 每个样本从实际入口到有效展示和一次交付比较 26 字段，核对输入变化与输出变化对应，排空后无额外 UID。
  status: active
- id: TXREQ-S-FIELDS-HISTORY
  requirement: TXREQ-R-FIELDS
  stimulus: 先由 pipe 再 MSHR 建立两个不同字段的 UID，保持 io_out_ready=0 至少两沿；在不阻断时再由 MSHR 接受第三项 C，并改变未选源和无效 payload。固定 sliceId，随后连续服务。
  expected: 响应域为历史保持与顺序字段。停顿中的旧队首字段不随当前入口变化；P、M、C 在各自准入沿冻结，按顺序逐字段交付。错误用当前选源重建旧头、后写覆盖前写或只比 txnID 会造成不同字典。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-FIELDS 与输入历史；不证明 CHI 组合合法。
  completion: 每个有效沿比较旧头完整字典，三个 UID 按序且各交付一次，地址与非地址字段均无计划外变化，结束为空。
  status: active
- id: TXREQ-S-ADDRESS-FIXED
  requirement: TXREQ-R-ADDRESS
  stimulus: 从 pipe/MSHR 非满候选分别写入地址字面候选表样本，io_sliceId 固定为 0、1、2、3 直至握手，使用不同 UID；接受后先 io_out_ready=0 再恢复。地址合法性未确认的样本保持探针分类。
  expected: 响应域为固定配置下的 48 位候选投影。按字面表核对 bit5、bit6、bit45、低 6 位和 slice [1:0]；固定 slice 的停顿与握手地址一致。错误移位、遗漏 bit45、低六位覆盖或 slice 放错位都与固定答案不同。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-ADDRESS 冻结字面表；SAM 地址域和映射仍 OPEN-SLICE-01。
  completion: 每个有效展示和真实握手比较输入地址、固定 slice、完整 48 位输出及其余 25 字段，按 UID 清账并查两个静默沿。
  status: active
- id: TXREQ-S-ADDRESS-HIGH-PROBE
  requirement: TXREQ-R-ADDRESS
  stimulus: 固定 io_sliceId=2，其余低 46 位相同，由 MSHR 依次发送输入地址 0x40、0x400000000040、0x800000000040、0xC00000000040，并使用不同 UID；另用 bit6
    清零样本作区分。高位组合是否生产合法未证。
  expected: 响应域为输入高两位的候选投影刻画。当前候选四个高位差分均输出 0x180，而 bit6 清零样本输出 0x80；输出不得透传输入 [47:46]，也不得因全部忽略地址而相同。该结果不证明丢弃高位在系统中正确。
  oracle: inferred characterization，非独立产品 oracle：TXREQ-CK-ADDRESS 冻结字面表与当前 RTL 映射；SAM 高地址域 OPEN。
  completion: 四个探针 UID 在有效展示和实际握手均完整比较地址及余字段，各交付一次，末尾两个静默沿；记录其非产品合法域。
  status: active
- id: TXREQ-S-ADDRESS-LIVE-PROBE
  requirement: TXREQ-R-ADDRESS
  stimulus: 由 MSHR 接受地址 0x40 的一项，其他输入固定，io_out_ready=0 且 io_out_valid=1。在两个上升沿之间依次把 io_sliceId 从 0 改到 1、3、2，每次保持无时钟沿并待组合稳定后采样；最终保持
    2 并使 ready=1。
  expected: 响应域为组合传播探针。当前候选同一旧 UID 地址依次为 0x100、0x140、0x1C0、0x180，其他 25 字段和 valid 保持；最终握手地址为 0x180。错误锁存进入时 slice 会表现为变化前后地址不变。
  oracle: inferred characterization，非独立产品 oracle：TXREQ-CK-ADDRESS 与 TXREQ-CK-SLICE；动态重配合法性 OPEN。
  completion: 记录每次组合窗口、时钟相位与同一 UID，组合变化期间零消费，最终仅一次握手；不把跟随现象认作配置合同。
  status: active
- id: TXREQ-S-OBSERVE-PAYLOAD
  requirement: TXREQ-R-OBSERVE
  stimulus: 待消费者合同确认后，构造带非零 tgtID、srcID、size 的两源对照，并在父级实际路由/改写点和最终下游观察这些字段；不得向 TXREQ 缺端口处自行补观测。
  expected: 响应域为缺失可观察字段的消费者义务。独立合同应说明每个字段是否必需、由何层承接、何时比较；错误缺失、串位或补零须由父级实际消费者定义区分。
  oracle: open：OPEN-OBSERVE-01。TXREQ 顶层没有 tgtID/srcID/size 输出，源码写包也不直接导出它们。
  completion: 逐字段记录必要性、承接层、同基线观察或结构证明与影响；无消费者依据时保持 OPEN。
  status: deferred
  reason: Slice/下游消费者需给出完整格式、字段必要性及同基线观察；验证侧随后绑定，不以缺端口删除义务。
- id: TXREQ-S-OBSERVE-STORAGE
  requirement: TXREQ-R-OBSERVE
  stimulus: 由设计/父级明确内部 count、指针、RAM 读写是否为必要验证义务后，构造空、并发、满、回绕和活跃复位历史；只有取得认可观察点时才采内部事件并与 UID 关联。
  expected: 响应域为内部观察缺口。顶层仅允许通过入口/出口事件推导 q 与队首；若内部读写有独立义务，其 expected 必须来自认可观察或结构证明，不能用独立模型的 q 冒充实际 count。
  oracle: open：OPEN-OBSERVE-01；当前 monitor 只采 76 个顶层端口。
  completion: 明确内部观察单元、位宽、相位、来源及必要性，逐项核对或提供同基线证明；不可观察义务继续保留 gap。
  status: deferred
  reason: 设计/验证负责人需确认内部义务是否必验，并提供经评审的观察点或同基线结构证明；当前不得读取内部 RAM/指针自证。
- id: TXREQ-S-PROTOCOL-LEGAL
  requirement: TXREQ-R-PROTOCOL
  stimulus: 取得当前基线适用的 CHI 与本地接口条款后，按 opcode、对齐、固化值、字段组合、等待/撤回/重提及下游握手规则建立真实生产和接收历史，并为每条合法规则构造正例和错误 expected 对照。
  expected: 响应域为协议合法性。expected 仅由适用条款与真实生产者历史确定；当前 RTL 能接受任意位型不能证明合法，非法请求也不能冒充缺少拒绝规则的正例。
  oracle: open：OPEN-PROTOCOL-01；当前没有可独立确认的本地协议原件。
  completion: 逐 opcode/字段/握手绑定来源、生产者许可和消费者观察，运行可区分正负对照；缺条款的字段保持 OPEN。
  status: deferred
  reason: CHI/TXREQ、MainPipe/MSHR 与下游负责人需补足当前适用协议条款、真实生产状态、等待规则及完整消费者观察。
- id: TXREQ-S-SLICE-CONTRACT
  requirement: TXREQ-R-SLICE
  stimulus: Slice/SAM 明确地址域、slice 位映射和配置生命周期后，在实际可达实例与地址边界建立两源历史；如果周期内允许变化，选择合同指定的停顿/握手时相，否则保持固定配置。
  expected: 响应域为地址映射与配置生命周期。完整地址由独立位映射和有效窗口确定，并在有效展示、实际握手和消费者接收处比较；错误未定义的高位丢弃、配置锁存或变化不应靠本层现象裁定。
  oracle: open：OPEN-SLICE-01；当前字面表只刻画候选投影，不能证明 SAM 正确。
  completion: 逐 UID 绑定地址、slice、有效与握手，核对消费者接收；高位承接与配置稳定规则有独立来源后才关闭。
  status: deferred
  reason: Slice/SAM 与下游负责人需提供地址位坐标、对齐、合法地址域、配置单位和停顿期稳定条款。
- id: TXREQ-S-RESET-EMPTY
  requirement: TXREQ-R-RESET
  stimulus: 先以复位建立空态，再在两条时钟沿之间断言 reset，保持两入口 valid=0、四槽静默、io_out_ready=0；传播后、下一上升沿前采输出。随后静默释放，建立一个恢复沿，再由 MSHR 发送新代次 UID；配对运行不复位版本。
  expected: 响应域为异步本地资格撤销与恢复。传播后 out.valid=0，静默组合应为 block=0/ready=1，但复位窗不能记接受或交付；释放后新 UID 正常首展并于下一握手沿交付一次。错误用同步复位模型会留下 valid
    或误记复位期握手。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-RESET 的本地控制异步断言规则和输入代次历史；产品复位释放窗口 OPEN。
  completion: 记录断言相位、传播后样本、释放相位与新 UID 唯一交付，随后两个静默沿；不复位且不提前消费。
  status: active
- id: TXREQ-S-RESET-OCCUPIED
  requirement: TXREQ-R-RESET
  stimulus: 分别从 q=1、q=4 和 FILL16 建立旧 UID；部分占用组先让一个已本地交付 UID D 出站，再保留未交付 U，两入口和四槽静默、io_out_ready=0，在两上升沿之间异步断言 reset。静默释放后发新代次
    UID N，并以不复位历史作对照。
  expected: 响应域为本地取消与恢复。非空断言前 out.valid=1，异步传播后、下一沿前撤销为 0；尚在本地的 U 被取消，已交付 D 保留历史，复位后 N 唯一展示和交付且不重现旧项。错误同步清零、保留旧头或取消已交付 D 会改变逐
    UID 终态。
  oracle: inferred，非独立产品 oracle：TXREQ-CK-RESET 的本地资格撤销和输入 UID 代次账；RAM 清零与已出站系统终态不在该 oracle 内。
  completion: 将旧 UID 逐一归为已本地交付或本地复位取消，断言窗零握手，N 唯一交付并排空；末尾两个静默沿无旧项。
  status: active
- id: TXREQ-S-RESET-WINDOW
  requirement: TXREQ-R-RESET-CONTRACT
  stimulus: 集成合同确认后，对照静默复位与合同允许的非静默输入历史，在定义的上电/断言/释放窗口驱动两入口、四槽与 ready，并在首个许可沿提交新请求；当前非静默组合只作待确认端口探针。
  expected: 响应域为产品复位窗口。预期须明确上电初值许可、复位期输入是否允许、组合 ready/block 含义、释放同步要求和 RAM 写副作用；当前不能从控制异步清零推导这些产品规则。
  oracle: open：OPEN-RESET-01、OPEN-OBSERVE-01；50 周期仿真收敛不替代产品上电与活跃复位合同。
  completion: 逐许可窗口绑定首沿、输入、RAM/父级必要观察与 UID 终态；无合同范围保持 gap，不凭空声明拒绝或允许。
  status: deferred
  reason: Slice/复位集成负责人需提供初始电平、断言/释放时相、活跃输入许可、恢复规则及必要内部或父级观察。
- id: TXREQ-S-RESET-OUTSTANDING
  requirement: TXREQ-R-RESET-CONTRACT
  stimulus: 取得跨层复位规则后，让 D 通过 io_out_valid && io_out_ready 真实出站，U 留在本地待交付；随后复位并发新代次 N，同时与不复位历史及合同定义的重试/响应情形对照。
  expected: 响应域为已出站和本地待交付的分离终态。D 的存续/取消/重试和 U 的本地取消必须由独立跨层合同确定；错误撤回 D、遗留 U 或重复重试应由父级真实事件区分。
  oracle: open：OPEN-RESET-01、OPEN-CREDIT-01；TXREQ 没有跨层取消、响应或重试观察。
  completion: 本地账与系统账分别关闭 D、U、N，逐项核对实际终态和时点；仅有本地 valid 撤销不得结清系统义务。
  status: deferred
  reason: 复位集成、下游与 MSHR 负责人需提供已出站请求的存续/取消/重试规则及同基线父级观察。
- id: TXREQ-S-ORACLE-INDEPENDENT
  requirement: TXREQ-R-ORACLE
  stimulus: 取得独立微架构、协议与上下游条款后，对六族关键样本逐项固定来源、配置、合法历史、身份、事件相位和 expected，并构造代表性错误算法和错误 expected 对照。
  expected: 响应域为独立 oracle 与比较器有效性。expected 只能来自已确认来源和输入事件；比较路径必须拒绝错误优先级、压力、顺序、字段、地址、复位和完成算法，不能读取 DUT 输出调答案。
  oracle: open：OPEN-ORACLE-01；当前 7 项 inferred 只能 characterization，没有 confirmed 独立规则。
  completion: 逐关键 expected 留下版本/条款、适用域、正负控制、实际比较及残余；若仍无独立来源不得宣称产品验证通过。
  status: deferred
  reason: 设计负责人需提供当前基线评审过的独立规则；验证负责人据此派生判据并以错误算法反查同源错误。
- id: TXREQ-S-VERIFY-EVIDENCE
  requirement: TXREQ-R-VERIFY
  stimulus: 在后续授权执行阶段，以当前 public-9b0eeb0a5 基线执行受管构建、冒烟、定向和稳定全量，绑定真实 seed、精确 nodeid、当前源码/构建身份，并复核原生与功能覆盖。
  expected: 响应域为当前执行证据。逐场景保留真实 PASS/FAIL/ERROR/XFAIL/SKIP/UNCERTAIN、实际比较和完成账；旧 public-292ba8ef6 收据、覆盖和结论不得沿用。最终原始 line 必须严格大于
    60%，line/branch/toggle 与功能目标不放宽。
  oracle: open：OPEN-VERIFY-01；baseline.json、COVERAGE-POLICY.json 和当前设计/验证合同规定身份与目标。
  completion: 发布当前签名 full、精确选择、所有原始结果、逐缺口覆盖审阅和可追溯日志；任何未执行或真实缺口保留并阻止硬件通过声明。
  status: deferred
  reason: 当前阶段不运行 DUT；需后续受管构建与执行团队在当前新结果目录完成证据闭环，且不降低覆盖或功能目标。
- id: TXREQ-S-RESET-CONVERGENCE
  requirement: TXREQ-R-RESET
  stimulus: 仅仿真：两个同构建同种子实例初始 clock=0、两入口 valid=0、四槽静默、io_out_ready=0；首次无沿求值令 reset 分别为高、低，再按环境约定保持高复位 50 周期并同步释放。之后先静默一沿，再由
    MSHR 呈同一新代次 UID 的首发请求，出口先停后恢复。首发输入与 26 字段答案继承自 `previous_project/docs/spec/verification/txreq.md#slice-0-冷态首发的条件与字段` 的已冻结记录，并在驱动前核对当前 TXREQ/Queue 接口与投影；产品级 producer/CHI 合法域仍为 OPEN。
  expected: 响应域为仿真初始高低位的复位后收敛。两侧释放后都应为空，首个允许沿接受 N 一次且无直通，沿后首展 N，下一握手沿交付一次并全字段匹配；两侧有效历史相同。当前 profile 的 expected 在驱动前冻结，不读取 DUT actual；缺少来源的新基线仍必须在进入 TXREQ 前保留 LookupError/协议缺口，不能猜
    payload。
  oracle: inferred 本地复位/输入守恒，非独立产品 oracle；当前测试保留旧基线键并绑定继承的已审阅 Slice 0 首发 profile。产品上电、协议首发和跨层复位仍需 OPEN-PROTOCOL-01/OPEN-RESET-01。
  completion: 分别核对 50 周期、释放相位、空态、首新 UID 唯一接受与交付及两个静默沿，再比较高低历史；若当前 profile 查找失败，保留真实失败且不声称收敛通过。
  status: active
```
