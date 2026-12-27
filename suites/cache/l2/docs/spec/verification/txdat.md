
# txdat 验证规格

## 基线与适用范围

本规格承接 [TXDAT 设计规格](../design/txdat.md)、`baseline.json`、`COVERAGE-POLICY.json` 和 `ut_project/results/input_inventory.json`。当前基线为香山公开主线 `public-9b0eeb0a5` 的 `DefaultConfig`，RTL 为 `inputs/rtl/TXDAT.sv`、`Queue16_TaskBundle.sv`、`Queue16_DSBeat.sv`、`ram_16x256.sv` 和 `ram_16x67.sv` 五文件闭包。当前 `document_mode=derive`，输入盘点没有独立设计、协议或消费者文档，因此本规格中的所有本地 expected 均保持 `inferred`，外部合同缺口保持 `open`。

`previous_project` 只用于复用行为划分、场景命名、固定答案和代表性错误算法；旧 RTL、旧模型、旧测试结果和旧收据都不构成本轮证据。尤其历史模型把四路同时命中折返为 `4→0`，与当前 RTL 的普通整数和 `0..4` 冲突，本规格按当前 RTL 候选行为写明 `0..4` 并继续保留 `OPEN-DOMAIN-01`，不把该差异改写成 PASS 或 RTL 缺陷。

| 接口角色 | 实际端口与硬件事务 | 本层责任 |
|---|---|---|
| 平台时钟与复位源 | 驱动 `clock` 与高有效 `reset`。复位在两个时钟上升沿之间异步断言，检查点位于传播稳定后且下一上升沿之前。 | 本地仅覆盖已知 0/1、单上升沿和避开采样沿的复位；CDC、竞争和父层复位域由 `OPEN-ENV-01` 承接。 |
| 上游任务与同批数据生产者 | 在 `io_in_valid`、98 个 `io_in_bits_task_*` 字段和 `io_in_bits_data_data[511:0]` 上送一笔完整任务。仅在 `io_in_valid && io_in_ready` 的上升沿接受。等待接受期间保持全部入口位直到接受或复位。 | 这是接口代驱前提；父层是否保证源端保持及何时撤销由 `OPEN-ENV-01` 确认。 |
| DAT 消费者 | 驱动 `io_out_ready`，观察 `io_out_valid` 与 15 项 `io_out_bits_*`。仅在实际 `io_out_valid && io_out_ready` 的上升沿消费当前一拍。 | TXDAT 负责低、高两拍及背压保持；系统服务公平性、重试和最终响应由父层承接。 |
| 四路流水线状态生产者 | 在 `io_pipeStatusVec_{1..4}_*` 组合呈现 `valid`、`mshrTask`、`channel[2:0]`、`txChannel[2:0]` 等已知位，无接受握手。 | TXDAT 实时分类；四路编码和并发可达性由父层承接。 |
| 请求入口控制方 | 观察 `io_toReqArb_blockMSHRReqEntrance` 与 `io_toReqArb_blockSinkBReqEntrance` 两个组合提示。 | TXDAT 只产生提示；提示采样和采纳策略由父层承接。 |

## 硬件事务、观察沿与完成语义

- `N-` 是第 `N` 个 `clock` 上升沿前的稳定快照，`N+` 是同沿更新且组合传播稳定后的快照。驱动、事件记账和 expected 以 `N-` 为准，沿后有效拍和 ready/valid 以 `N+` 观察。状态输入变化时另在下一沿前的组合稳定点采样。
- 非复位时定义 `A = io_in_valid && io_in_ready` 和 `F = io_out_valid && io_out_ready`。一次 `A` 原子接受一笔任务及完整 512 位数据；一次 `F` 只消费当前 32 字节 DAT 拍。`A` 与 `F` 可在同一上升沿独立发生。
- `Q` 是三个锁步深度 16 FIFO 的共同逻辑占用，范围为 `0..16`，由复位后的实际 `A`、`F` 和装载规则重建，不从 DUT 内部或可见 ID 反推。非复位关系为 `Q_next = Q + A - L`。`io_in_ready = (Q < 16)`，不由发送槽、`io_out_ready` 或两个提示门控。
- 发送槽有 `空`、`低拍`、`高拍` 三种状态。`L` 是沿前发送槽为空且存在可装载候选时的装载事件：`Q>0` 时装载最旧队列项；`Q=0` 且 `io_in_valid=1` 时空直装当前接受项；无候选不装载。装载沿不产生 `F`，沿后才呈现低拍。高拍 `F` 的同一沿不能装载下一笔。
- 握手和事件语义必须分开：`A/F` 是上升沿握手事件；`L` 是由握手历史和槽状态推导的沿事件；DAT 当前拍在 `io_out_valid=1 && io_out_ready=0` 时是整拍电平保持；两个入口提示是随四路状态和逻辑 `Q` 实时变化的组合传播电平，无确认或 credit 握手；`reset` 是异步电平，断言和释放本身不产生 `A/F`。
- 每笔被接受事务必须以独立接受序号和 epoch 追踪，不能只用可能重复的 `txnID` 识别。终态分为正常完成两拍、被复位取消未消费拍、未接受候选撤销或未结欠账。低拍已消费后发生复位，已消费历史保留，只取消未消费部分。
- 所有场景在有效复位释放后的已知状态开始。正常排空时停止新输入并持续 `io_out_ready=1`；从排空起点存在 `U` 笔未结非取消事务时，以最多 `3*U` 个非复位上升沿作为本地有界完成窗口，再采两个无输入服务沿确认静默。没有消费者服务时不得施加无条件进度上限。

## 整拍映射与独立判据

### 整拍映射

每个有效拍的 expected 均取该接受序号在 `A` 沿前冻结的输入快照和当前拍位置。

| 输出后缀 | 本地 expected |
|---|---|
| `tgtID[10:0]`、`txnID[11:0]`、`homeNID[10:0]`、`dbID[11:0]`、`resp[2:0]`、`traceTag` | 与对应入口任务字段逐位相同。 |
| `opcode[3:0]`、`ccID[1:0]`、`dataSource[3:0]` | 分别为 `chiOpcode[3:0]`、`off[5:4]`、`{1'b0, fwdState}`。 |
| `respErr[1:0]`、`poison[3:0]` | `corrupt=0` 时为 `0` 与 `0`，`corrupt=1` 时为 `2` 与 `15`，与屏蔽和拍位置无关。 |
| `dataID[1:0]` | 低拍为 `0`，高拍为 `2`。 |
| `be[31:0]`、`data[255:0]`、`dataCheck[31:0]` | 令 `deassertBE = ((chiOpcode == 7'h02 && resp == 3'h00) || chiOpcode == 7'h07)`。为真时三者为 `be=0`、`data=0`、`dataCheck=32'hFFFF_FFFF`；为假时 `be=全一`、`data` 为当前低或高 256 位半块，且 `dataCheck[j] = ~(^data[8*j+7:8*j])`。另独立核对每个最终字节加对应校验位的 1 个数为奇数。 |

### 判据来源与局限

当前没有启动时提供的独立输入文档，所以以下判据都是由设计规格和当前 RTL 候选行为推导的 characterization oracle，不是 `confirmed` 协议证明。固定表、代数不变量和配对控制用于区分代表性错误算法，不能消除与 RTL 同源的语义风险。

| 判据 | 计算与适用范围 | 来源与限制 |
|---|---|---|
| `O-FIFO` | 有序接受身份队列、一个当前发送槽、`Q/L` 关系、低高拍相位、容量 16 加 1 和复位 epoch。 | 设计 `R-TXDAT-INGRESS/CAPACITY/LOAD/BEAT/STALL/RESET` 与检查点 `CK-INGRESS/CAPACITY/LOAD/BEATS/STALL/RESET`，`inferred`。只证明公开握手后果；物理指针归 `OPEN-OBS-01`。 |
| `O-FMT` | 按接受快照、拍位置和 64 字节输入计算整拍 15 项输出及逐字节奇校验。 | 设计 `R-TXDAT-HEADER/DAMAGE/DATA` 与 `CK-HEADER/DAMAGE/DATA`，`inferred`。不证明 CHI 合法域、字段裁剪和消费者精度，见 `OPEN-DOMAIN-01`。 |
| `O-PAIR` | 两条仅改变一个未留存任务字段或 `off[3:0]` 的等价历史，公开握手、提示、整拍和时序必须相同；阳性对照只改变已读字段并必须改变对应观察。 | 设计 `R-TXDAT-UNUSED` 与 `CK-UNUSED`，`inferred`。只覆盖当前闭包内读写者，不证明消费者无需这些字段。 |
| `O-HINT` | 按四路真值表计算每路 0/1 贡献，普通整数求和得到 `C∈0..4`，再算 `S=Q+C∈0..20` 和两个提示。 | 设计 `R-TXDAT-CLASSIFY/HINTS` 与 `CK-CLASSIFY/HINTS`，`inferred`。逐路贡献无公开端口；历史 `4→0` 与当前 `0..4` 的冲突保持 `OPEN-DOMAIN-01`。 |
| `O-RST` | 异步复位后固定检查 `io_out_valid=0`、`io_in_ready=1`、两个提示为 0；按 epoch 取消未消费拍并撤销未接受候选。 | 设计 `R-TXDAT-RESET` 与 `CK-RESET`，`inferred`。只覆盖已知位、避开时钟沿的本地逻辑隔离；平台 CDC、半事务和 RAM 残值保持开放。 |

### 四路分类与提示判据

令每路 `v_i=valid`、`m_i=mshrTask`、`c_i=channel[1]`、`t_i=txChannel[2]`。`v_i=0` 时贡献为 0；`v_i=1` 时，路 1 和路 2 的贡献为 `m_i ? t_i : c_i`，路 3 和路 4 的贡献为 `t_i && (c_i || m_i)`。四路贡献按普通整数求和 `C=ΣC_i`，范围为 `0..4`，当前候选不做模四折返。

`S=Q+C`，发送槽占用不计入 `S`。两个提示均为实时组合输出：`blockMSHR = (S > 13)`，`blockSinkB = S[4]`。因此 `S=0..13` 输出 `(0,0)`，`S=14..15` 输出 `(1,0)`，`S=16..20` 输出 `(1,1)`。两个提示不门控 `io_in_ready`，也不产生确认或 credit 事件。

关键冲突样本是 `Q=13` 且四路同时命中：当前候选 `S=17`，期望 `(1,1)`；历史模四错误算法给出 `S=13` 和 `(0,0)`。该样本能区分两种算法，但在独立协议或设计裁定前只能作为本地候选刻画，不能据此宣称当前 RTL 正确或历史算法错误。

### 代表性错误算法与成对控制

| 规则或场景 | 错误算法 | 区分性观察 |
|---|---|---|
| 全宽屏蔽 | 只看 `chiOpcode[3:0]` | `chiOpcode=0x12, resp=0` 与 `0x02, resp=0` 低四位相同，但前者必须未屏蔽。 |
| `resp` 参与屏蔽 | 忽略 `resp` | `0x02, resp=0` 必须屏蔽，`0x02, resp=1` 必须未屏蔽；`0x07` 在任意 `resp` 都必须屏蔽。 |
| 屏蔽后的校验 | 用屏蔽前字节计算校验 | 屏蔽拍固定 `dataCheck=全一`；屏蔽前奇字节会让错误算法输出 0。 |
| 字节坐标与校验极性 | lane 倒排或偶校验 | 全零、全一、混合及逐 lane 单比特样本给出固定 `dataCheck` 字面量，并核对最终字节加校验位为奇数。 |
| 队列满边界 | 在满装载沿预支 `ready` | `Q=16` 且槽空时，装载沿必须 `A=F=0`，沿后 ready 才回升；下一沿才可接受新候选。 |
| 四路分类 | 将 `C=4` 折返为 0 | `Q=13` 四路命中当前候选为 `(1,1)`，模四错误算法为 `(0,0)`；`Q=10` 三中与四中为 `(0,0)` 与 `(1,0)`。 |
| 无效路门控 | 忽略 `valid` | 保留 `mshrTask/channel/txChannel` 只翻转 `valid`，贡献和提示必须随之变化。 |
| 发送槽计数 | 将发送槽计入 `S` | 同样 `Q=0` 时，仅占用发送槽不得改变提示；`Q=16` 空槽与占槽均保持满阈值。 |
| 复位 epoch | 同步才清或按 `txnID` 合并 | 异步复位后旧拍不得重放；释放后相同可见 `txnID` 但不同数据标记的新任务必须重新从空状态交付。 |
| 未读字段隔离 | 从等待任务或任务入口 `opcode` 污染输出 | 只改变 88 个未留存字段或 `off[3:0]` 必须轨迹等价；阳性改变 `traceTag` 必须只改变对应任务的两拍。 |

## 本地事务 API 与基础自检判据

### 来源与合法域

当前基线只提供本地 RTL 闭包，父层任务源、四路状态源和消费者合同仍由 `OPEN-BIND-01`、`OPEN-DOMAIN-01`、`OPEN-ENV-01` 承接。以下 API 约束只限定本地已知位驱动边界，不把端口形状升级为独立协议正确性证明。

- `Offer.local(uid, block, **fields)` 是正式请求入口：`uid` 必须为非空同例唯一字符串，`block` 为无符号 512 位整数，且必须显式给出 `off`、`corrupt`、`tgtID`、`txnID`、`homeNID`、`dbID`、`chiOpcode`、`resp`、`fwdState`、`traceTag` 十项保留字段，包括取值为零的字段。其余 88 项可按完整端口名显式覆盖，省略时只对当前闭包未读取引脚填已知零，并由 `R-TXDAT-UNUSED` 约束。
- `invalid_payload(block, **fields)` 只构造 `uid=None`、有效位为低的已知位入口探针，供 `env.cycle(inactive=...)` 在无 offer、无 reset 时使用；不得用它塑造正常事务或替换满等待候选。
- 未知字段、缺少必需字段、非整数或超宽任务/数据/状态字段、空 UID、非布尔 `ready/reset`、缺失或非法四路状态、`offer+reset` 以及非法 inactive 组合必须在驱动和时钟推进前拒绝。
- 同一事务 UID 在单个 `TxdatEnv` 中全程唯一。已呈现但未接受的完整请求必须原样保持，直到实际 `A`、复位撤销或检查器拒绝；不允许改变载荷、无 reset 撤下 valid 或复用已完成/取消 UID。父层能否保证这些 producer 前置条件仍归 `OPEN-ENV-01`。

### 生命周期与事件边界

`env.offer`、`env.cycle`、`env.status`、`env.reset`、`env.drain` 是唯一时序入口；测试不得直接写物理引脚或在 `Execution` 内额外 `Step`。每笔请求由 `env.transaction(uid)` 返回不可变 `TransactionTrace`，并区分以下事件：

| 字段或属性 | 语义 |
|---|---|
| `emitted` / `request` | API 验证通过并提交给驱动器的不可变 `Offer` 请求；不代表 DUT 已看到引脚或已接受。 |
| `offered` | 首次稳定采样到该请求已驱动的原始 `Snapshot`；驱动失败时可以为空。 |
| `accepted` / `sequence` | 实际 `A` 所在 `N-minus` 快照及全局接受序号；未接受时二者为空。 |
| `first_presentation` | 接受身份首次在当前 epoch 以低拍有效呈现的 `N-plus` 或组合稳定快照；排队项在轮到它前为空。 |
| `deliveries` / `completed` / `completion` | 两个按 `dataID=0,2` 顺序实际比较通过的 `F` 快照；只有两拍均完成且无取消/复位时 `completed=True`，`completion` 指向高拍 `F` 快照。 |
| `cancelled` / `withdrawn` | 复位对已接受事务取消的未消费位置，以及对尚未接受候选的撤销；二者分别记录，未接受撤销不伪造取消拍或 `accepted`。 |
| `reset` / `reset_at` | 解析该终态的异步复位快照及其观察键；已完成的更早事务不因后续复位改写。 |
| `outstanding` / `phase` | 已接受但尚未解析的位置，以及由上述事件归并的 `emitted`、`offered`、`accepted`、`presented`、`partial`、`completed`、`cancelled`、`withdrawn` 状态。 |

`env.transactions` 按首次发射顺序返回全部不可变轨迹；`env.outstanding` 只列出仍有已接受位置未结清、且未得到终态的 UID。读取这些接口不写引脚、不推进时钟。`finish` 仍要求两个显式静默服务沿，不能由轨迹对象或 `completion` 属性替代完成义务。

### 最小合法事务与固定答案

采用 `SC-TXDAT-LOAD-DIRECT` 的最小本地历史：先以 `await env.reset()` 建立 epoch 1 且四路状态全零，再在第一个非复位沿 `N` 以 ready=1 调用正式入口。固定请求为：

```python
fields = dict(off=0x20, corrupt=0, tgtID=0x421, txnID=0xB19, homeNID=0x335,
              dbID=0x817, chiOpcode=0x03, resp=1, fwdState=5, traceTag=1)
block = (1 << 511) | 1
```

`chiOpcode=0x03` 不触发屏蔽；低半 lane 0 为 `0x01`，高半 lane 31 为 `0x80`，其余字节为零。由本地整拍映射独立得到的固定答案如下，不读取 DUT 实际值生成 expected：

| 观测 | 固定 expected |
|---|---|
| `N+` 首个有效低拍 | `tgtID=0x421, txnID=0xB19, homeNID=0x335, opcode=3, respErr=0, resp=1, dataSource=5, dbID=0x817, ccID=2, dataID=0, traceTag=1, be=0xffffffff, data=1, dataCheck=0xfffffffe, poison=0`。 |
| 下一服务沿 `N+1` 的 `F` | 消费上述低拍；`N+` 立即呈现高拍 `dataID=2, data=1<<255, dataCheck=0x7fffffff`，其余字段逐项相同。 |
| 再下一服务沿 `N+2` 的 `F` | 消费高拍，`N+` 无有效拍。 |
| 事件与终态 | `N` 为唯一实际 `A`，`N+1`、`N+2` 为两个连续实际 `F`；`emitted/offered/accepted` 区分请求、首次 pin 快照及 `A` 快照，`completion` 指向 `N+2` 的沿前快照，终态 `consumed=(0,2), cancelled=(), withdrawn=False, reset_at=None`；随后两个无输入服务沿静默。 |

### 代表性准入错误与正负自检

- 缺任一保留字段、把 `txnID` 写为未知键 `txnid`、`chiOpcode=0x80`、可选 `size=8`、512 位块溢出、`txChannel=8`、非布尔 ready/reset、`offer+reset` 及带 UID/offer/reset 的 inactive 载荷都必须局部拒绝。拒绝不得改变时钟半拍、当前 drive plan 或 checker 边记录。
- 满等待时改变任务/数据、无 reset 撤下 valid，以及接受后或复位后复用同一 UID，必须由 `CK-SOURCE` 在驱动前拒绝；合法的同载荷重复等待和复位撤销则必须被接受并保留原 `offered` 身份。
- `tests/test_transaction_api_env.py` 对这些正负边界及最小固定答案、部分交付后复位、未接受候选撤销、新 epoch 完成做 `selftest + envcheck`。这些自检不关联 active 场景、不产生 DUT 功能覆盖信用，也不替代后续基础 API 场景执行。

## 组合空间与抽样理由

本层完整笛卡尔积不可穷举：任务有 98 个字段和 512 位数据，四路状态各有多个位，`Q` 有 17 个值，背压长度和事务序列无界。采用定向等价类、边界值、关键交叉和后续约束随机补充，不要求全笛卡尔积。

- **入口与容量：** 定向覆盖 `Q=0/1/15/16`、发送槽空/低/高、同沿 `A/L`、满沿 `A=0`、高拍后装载空拍、连续回卷 15 与 16 次存储。身份用接受序号和不同头部/半块哨兵区分。
- **拍与时序：** 定向覆盖低拍和高拍连续服务、暂停 0/1/2 沿、低拍后立即阻塞高拍、受阻期间同沿 `A` 或状态变化、排空后静默。随机序列只补充这些类别之外的交叉。
- **格式与数据：** 全宽 `chiOpcode` 与 `resp` 的屏蔽空间按等价类划分：`0x02, resp=0`；`0x02, resp!=0`；`0x07, resp=任意`；其余 opcode。再用 `0x12/0x17` 低位别名检出窄化错误。数据侧使用全零、全一、混合和逐 lane 单比特模式，逐字节性质检查覆盖所有 32 lane。
- **分类与提示：** 四路真值表按路 1/2 与路 3/4 两组分别覆盖相关位组合和 `valid` 门控；随后定向覆盖 `C=0..4` 与 `Q=9..16` 的阈值边界、`Q=13/C=4` 折返冲突、发送槽排除和 `ready` 解耦。不展开四路全部输入位与全部 `Q` 的笛卡尔积。
- **复位：** 定向覆盖空闲、满且低拍受阻、已消费低拍且高拍受阻三个前态，并覆盖满等待未接受候选。其他序列由后续随机场景补充。
- **未留存字段：** 对设计规格列出的 88 个未留存任务字段和 `off[3:0]` 逐项或可定位分组做配对，另设已读字段阳性对照，避免把整体翻转噪声误当等价性证明。

## 行为矩阵与检查点对账

下表的 `planned` 是待执行计划，不是 PASS；`gap` 表示缺少外部依据或当前执行证据；`na` 表示该历史无此义务；`out-of-domain` 表示由父层或平台承接。本阶段不填写未执行的 pass/fail。

| 行为族 | 历史类与适用结果域 | 状态与场景 ID | 检查点 |
|---|---|---|---|
| `G-TXDAT-ADMIT` | 无效入口不接收；两笔可区分有效任务原子接受并按序完成 | planned `SC-TXDAT-INGRESS` | `CK-INGRESS` |
| `G-TXDAT-ADMIT` | 满等待第 18 候选在首个允许沿接受；接受前复位撤销候选 | planned `SC-TXDAT-SOURCE-ACCEPT` / `SC-TXDAT-SOURCE-CANCEL` | `CK-SOURCE`、`CK-INGRESS` |
| `G-TXDAT-ADMIT` | 槽忙且 `Q=0` 时入队；`Q=1/15` 空槽时同沿接受与装载且旧头优先 | planned `SC-TXDAT-CAP-BUSY-EMPTY` / `SC-TXDAT-CAP-REPLACE` | `CK-CAPACITY` |
| `G-TXDAT-ADMIT`、`G-TXDAT-SELECT` | 17 笔占用且 `Q=16` 时拒绝并在释放后恢复；跨模 16 回卷保持顺序和半块对齐 | planned `SC-TXDAT-CAP-FULL` / `SC-TXDAT-CAP-WRAP` | `CK-CAPACITY`、`CK-WAIT-COVER` |
| `G-TXDAT-SELECT` | 空槽无候选静默；空队列空直装；非空队列装载空拍后呈现旧头 | planned `SC-TXDAT-LOAD-IDLE` / `SC-TXDAT-LOAD-DIRECT` / `SC-TXDAT-LOAD-QUEUED` | `CK-LOAD`、`CK-WAIT-COVER` |
| `G-TXDAT-SELECT` | 空槽无候选时的在途取消 | na `SC-TXDAT-LOAD-IDLE`；该历史没有已接受身份，真实取消由 `SC-TXDAT-RESET` 承接。 | `CK-WAIT-COVER` |
| `G-TXDAT-DELIVER` | 连续服务及同沿接受的两拍顺序；低/高拍背压整拍保持 | planned `SC-TXDAT-BEATS` / `SC-TXDAT-STALL` | `CK-BEATS` / `CK-STALL` |
| `G-TXDAT-FORMAT` | 直装与存储路径的头部映射；损坏位与屏蔽交叉；全宽屏蔽和逐 lane 校验；未留存字段等价 | planned `SC-TXDAT-HEADER` / `SC-TXDAT-DAMAGE` / `SC-TXDAT-DATA` / `SC-TXDAT-UNUSED` | `CK-HEADER` / `CK-DAMAGE` / `CK-DATA` / `CK-UNUSED` |
| `G-TXDAT-PRESSURE` | 四路普通和 `0..4` 的分类后果；阈值、槽排除和 ready 解耦 | planned `SC-TXDAT-CLASSIFY` / `SC-TXDAT-HINTS` | `CK-CLASSIFY` / `CK-HINTS` |
| `G-TXDAT-RECOVER` | 空闲、满且低拍受阻、已消费低拍且高拍受阻时异步复位和新 epoch 隔离 | planned `SC-TXDAT-RESET` | `CK-RESET`、`CK-SOURCE` |
| `G-TXDAT-PEER` | 同版本父层绑定、协议合法域、消费者精度和系统时序 | gap `SC-TXDAT-OPEN-BIND` / `SC-TXDAT-OPEN-DOMAIN` / `SC-TXDAT-OPEN-ENV` | `CK-OPEN-BIND` / `CK-OPEN-DOMAIN` / `CK-OPEN-ENV` |
| `G-TXDAT-PEER` | 系统协议响应、重试、一致性、系统进度和最终完成 | out-of-domain `SC-TXDAT-PEER-RESPONSE`；由父层协议和平台验证承接。 | `CK-OPEN-BIND`、`CK-OPEN-ENV` |
| `G-TXDAT-EVIDENCE` | 内部物理观察和当前基线真实执行、比较、覆盖证据 | gap `SC-TXDAT-OPEN-OBS` / `SC-TXDAT-OPEN-VERIFY` | `CK-OPEN-OBS` / `CK-OPEN-VERIFY` |

## 未分类项、外部承接与残余

- 本地已知位范围内，入口任务、同批数据、发送槽、DAT 输出、四路相关位、复位和两类提示均已归入上述行为族；没有使用“其他”作为兜底。
- 98 个任务字段中，当前闭包只读取 10 项共 67 位；其余 88 个字段和 `off[3:0]` 的本地无影响已由 `R-TXDAT-UNUSED` 承接，但这些字段是否应被真实消费者使用仍未证明，归 `OPEN-DOMAIN-01`。
- `chiOpcode[6:4]` 不直接出现在输出 `opcode` 中，`off[3:0]` 不直接出现在 `ccID` 中，`dataSource` 为零扩展；协议裁剪和 offset 单位归 `OPEN-DOMAIN-01`。
- X/Z、复位与时钟沿竞争、跨时钟域、父层四路生产可达性、提示采纳、服务公平性、已消费低拍后的系统半事务归 `OPEN-ENV-01`。系统响应、重试、一致性和最终完成另作为 `SC-TXDAT-PEER-RESPONSE` 出域。
- `Q`、`L`、三个 FIFO 指针、`do_enq/do_deq`、RAM `W0_en` 和复位后 RAM 残值不能由公开端口直接签核，归 `OPEN-OBS-01`；公开轨迹只能证明外部后果。
- 当前基线已有受管原生构建及环境/API 自检，但全部 active 功能场景、稳定全量和原生覆盖仍未完成；这些自检不产生场景功能信用，完整执行证据仍归 `OPEN-VERIFY-01`。

```yaml
kind: verification
dut: txdat
behavior_matrix:
  - {scenario: SC-TXDAT-INGRESS, outcome: 无效入口不接收且两笔有效任务原子接受并按序完成, status: planned}
  - {scenario: SC-TXDAT-SOURCE-ACCEPT, outcome: 满等待候选在首个允许沿接受且不预支容量, status: planned}
  - {scenario: SC-TXDAT-SOURCE-CANCEL, outcome: 满等待未接受候选在复位时撤销, status: planned}
  - {scenario: SC-TXDAT-CAP-BUSY-EMPTY, outcome: 槽忙且 Q=0 时入队且不覆盖当前拍, status: planned}
  - {scenario: SC-TXDAT-CAP-REPLACE, outcome: Q=1 或 15 时空槽同沿接受与装载且旧头优先, status: planned}
  - {scenario: SC-TXDAT-CAP-FULL, outcome: Q=16 时拒绝且装载沿不借 ready, status: planned}
  - {scenario: SC-TXDAT-CAP-WRAP, outcome: 跨模 16 回卷后顺序和两半仍对齐, status: planned}
  - {scenario: SC-TXDAT-LOAD-IDLE, outcome: 无候选时不装载且出端静默, status: planned}
  - {scenario: SC-TXDAT-LOAD-IDLE, outcome: 无在途身份时的取消义务, status: na, reason: 该历史没有已接受事务，真实取消由 SC-TXDAT-RESET 承接}
  - {scenario: SC-TXDAT-LOAD-DIRECT, outcome: 空直装沿后呈现低拍且不依赖出端 ready, status: planned}
  - {scenario: SC-TXDAT-LOAD-QUEUED, outcome: 高拍后装载空拍并优先呈现旧队首, status: planned}
  - {scenario: SC-TXDAT-BEATS, outcome: 连续服务及同沿接受时每笔按低高两拍完成, status: planned}
  - {scenario: SC-TXDAT-STALL, outcome: 低拍和高拍背压时整拍保持且恢复后推进, status: planned}
  - {scenario: SC-TXDAT-HEADER, outcome: 直装和存储路径的头部字段及裁剪映射一致, status: planned}
  - {scenario: SC-TXDAT-DAMAGE, outcome: corrupt 与屏蔽交叉时错误编码独立且拍数不变, status: planned}
  - {scenario: SC-TXDAT-DATA, outcome: 全宽屏蔽谓词及每半块 32 lane 奇校验正确, status: planned}
  - {scenario: SC-TXDAT-UNUSED, outcome: 未留存字段变化保持公开轨迹且阳性对照可观察, status: planned}
  - {scenario: SC-TXDAT-CLASSIFY, outcome: 四路真值表和普通和 0 到 4 改变提示且不污染 DAT, status: planned}
  - {scenario: SC-TXDAT-HINTS, outcome: 两阈值、发送槽排除和 ready 解耦符合固定向量, status: planned}
  - {scenario: SC-TXDAT-RESET, outcome: 三种前史异步复位、取消未消费拍并隔离新 epoch, status: planned}
  - {scenario: SC-TXDAT-OPEN-BIND, outcome: 同版本父层实例、端口赋值和闭包绑定, status: gap, reason: 缺同 commit 和 DefaultConfig 的父层 RTL、实例路径及原始闭包收据，由集成交付负责人补齐}
  - {scenario: SC-TXDAT-OPEN-DOMAIN, outcome: CHI 合法域、字段精度和四路分类语义裁定, status: gap, reason: 缺版本化 CHI 条款和真实消费者合同，由协议、设计和消费方负责人确认}
  - {scenario: SC-TXDAT-OPEN-ENV, outcome: 父层源保持、提示采纳、服务、复位和半事务合同, status: gap, reason: 缺同版本父层调度及平台轨迹，由父层和平台负责人提供}
  - {scenario: SC-TXDAT-OPEN-OBS, outcome: 内部物理占用、读写、指针和 RAM 残值证据, status: gap, reason: 顶层无必要内观口，由设计与验证负责人确认范围并批准同基线结构或属性证据}
  - {scenario: SC-TXDAT-OPEN-VERIFY, outcome: 当前基线构建、执行、比较和覆盖证据, status: gap, reason: 缺本工作区当前原生构建、smoke、定向、稳定全量及覆盖回执，由验证负责人后续补齐}
  - {scenario: SC-TXDAT-PEER-RESPONSE, outcome: 系统响应、重试、一致性和最终完成, status: out-of-domain, reason: TXDAT 只逐拍交付 DAT 并输出提示，系统终态由父层协议和平台验证承接}
scenarios:
  - id: SC-TXDAT-INGRESS
    requirement: R-TXDAT-INGRESS
    status: active
    stimulus: 任务源从复位空态在 io_in_valid=0 的两个上升沿前改变 io_in_bits_task_* 与 io_in_bits_data_data[511:0]，随后连续两沿在 io_in_valid=1 下呈现同 txnID 但头部和半块哨兵不同的两笔任务。DAT 消费者保持 io_out_ready=1，记录各沿 N- 与 N+。
    expected: 前两沿 A=F=0 且 io_out_valid=0，不建立事务义务。第一个有效沿 A=1、F=0，N+ 呈现第一笔低拍；下一沿第二笔 A=1 且第一笔低拍 F=1，N+ 呈现第一笔高拍；再下一沿第一笔高拍 F=1 后槽空；随后出现一次无 F 的装载沿，N+ 才呈现第二笔低拍，再各消费低、高拍。禁止无效输入制造有效拍、同沿消费新呈现拍、混用两笔数据或产生额外拍。
    oracle: O-FIFO 按实际 A 顺序建立两笔义务，O-FMT 从各 A 前快照独立计算低高整拍，CK-INGRESS。入口 valid=0 不产生身份是本地握手刻画。
    completion: 两笔实际 A 各对应两次成功比较的 F，排空后额外两个无输入服务沿均无 A/F，所有身份结清且无额外输出。
  - id: SC-TXDAT-SOURCE-ACCEPT
    requirement: R-TXDAT-INGRESS
    status: active
    stimulus: 任务源先直装 T0 并在 io_out_ready=0 下积压 T1 到 T16，使发送槽忙且 Q=16。第 18 个候选 T17 在 io_in_valid=1 下保持全部任务位与 512 位数据至少两个受阻沿，DAT 消费者随后持续拉高 io_out_ready 直到接受和排空。
    expected: 满等待各沿 io_in_ready=0、A=0，候选位逐沿不变。消费者放行后前两沿依次消费 T0 低拍和高拍；记 H 为消费 T0 高拍的沿，则 H+1 沿前仍 Q=16 且 A=F=0，沿后装载 T1、io_in_ready 回升；H+2 才以 A=1 接受原 T17，同时 F=1 消费 T1 低拍。T17 不得提前接受、被替换或排在新事务之前，后续所有拍保持接受顺序。
    oracle: O-FIFO 的 Q/L 关系和容量边界，O-FMT 的整拍映射，CK-SOURCE、CK-CAPACITY、CK-WAIT-COVER。源端保持是代驱前提。
    completion: 确认等待期无 A、H+1 无 A/F 且 ready 沿后恢复、H+2 出现唯一 T17 接受；最终 18 笔均有两次成功比较的 F，按共用排空界结清并采静默尾窗。
  - id: SC-TXDAT-SOURCE-CANCEL
    requirement: R-TXDAT-INGRESS
    status: active
    stimulus: 建立发送槽忙加 Q=16 的满状态，任务源在 io_in_valid=1 与完整入口载荷上保持第 18 候选至少两个受阻沿，DAT 消费者保持 io_out_ready=0。平台仍在满状态且接受前、两个时钟上升沿之间异步断言 reset；任务源只在复位期间撤销旧候选，释放后空闲两沿，再送带不同数据标记的新任务。
    expected: 复位前各满沿 A=0 且候选稳定，撤销只结清未接受 offer，不形成取消拍。复位传播稳定后 io_out_valid=0、io_in_ready=1、两提示为 0；原 17 笔未消费拍全部取消，reset 高沿不计 A/F。释放后的静默窗口不得出现旧拍、取消应答或重放；新任务只在新 epoch 下接受并交付两个正确拍。
    oracle: O-RST 的固定复位控制与 epoch 账本，O-FIFO/O-FMT 核对旧取消和新交付，CK-SOURCE、CK-RESET。只限本地逻辑隔离，不证明父层撤销规则。
    completion: 沿间完成复位传播检查并跨一个 reset 高上升沿；释放后先完成两个无输入服务沿，再完成新任务一次 A 和两次成功 F，旧身份均终态取消或撤销且无额外输出。
  - id: SC-TXDAT-CAP-BUSY-EMPTY
    requirement: R-TXDAT-CAPACITY
    status: active
    stimulus: 任务源从复位空态接受 T0 并由 DAT 消费者保持 io_out_ready=0，使发送槽忙且 Q=0。下一上升沿在 io_in_valid=1 下送头部和半块不同的 T1，采沿前后 ready、valid 和完整有效拍，随后持续服务。
    expected: T1 所在沿 A=1、F=0，参考 Q 从 0 到 1；N+ 仍呈现 T0 低拍，T1 不得直通覆盖。放行后依次 F 消费 T0 低、高拍，再经无 F 装载沿呈现 T1 低拍并完成其高拍。所有有效拍属于正确接受身份，半块不交换。
    oracle: O-FIFO 的槽忙入队规则和 O-FMT 整拍映射，CK-CAPACITY。
    completion: T1 首个呈现沿即被接受，放行后在共用界内两笔各完成两次成功 F，额外两个静默服务沿且无欠账。
  - id: SC-TXDAT-CAP-REPLACE
    requirement: R-TXDAT-CAPACITY
    status: active
    stimulus: 分别建立 T0 直装后 Q=1 和 Q=15 的积压前态。DAT 消费者放行 T0 两拍，使高拍在 H 沿被消费；H+1 任务源在 io_in_valid=1 下送头部和半块不同的新尾，同时消费者在 io_out_ready=0 与 1 两个变体中交叉采样。
    expected: H 沿后发送槽空。H+1 沿前 io_out_valid=0、io_in_ready=1；该沿 A=1、L=1、F=0，沿后仍 ready=1 且呈现旧队首低拍，参考 Q 不变。无论 io_out_ready 为 0 还是 1，装载沿都不能消费新呈现拍；新尾排在所有旧项之后，不得被误选为旧头。
    oracle: O-FIFO 以经比较的握手历史定位旧队首并核 Q/L，O-FMT 核新旧项整拍，CK-CAPACITY、CK-LOAD。
    completion: 两个 Q 变体和 ready 交叉都核对指定 H+1 的 A=L=1、F=0；全部接受项各两次成功 F，按 3U 界排空并采静默尾窗。
  - id: SC-TXDAT-CAP-FULL
    requirement: R-TXDAT-CAPACITY
    status: active
    stimulus: DAT 消费者保持 io_out_ready=0，任务源先直装 T0 再连续接受 T1 到 T16，形成 17 笔在途且 Q=16。任务源持续呈现第 18 候选 T17 两个满等待沿，随后消费者拉高 io_out_ready 并连续服务。
    expected: 前 17 笔每沿一次 A，此后 io_in_ready=0；拉高出端 ready 的当沿仍不能预支入口容量。T0 低、高拍分别在放行前两沿消费；H 为高拍沿，H+1 沿前满且 A=F=0，沿后装载 T1、Q=15、ready=1；H+2 接受 T17 并同时消费 T1 低拍，Q 回到 16。18 笔最终按 T0 到 T17 顺序各交付两拍，无提前接受、丢拍或错位。
    oracle: O-FIFO/O-FMT 与 Q=16 边界定值，CK-CAPACITY、CK-WAIT-COVER。
    completion: 核对两个满等待沿、H+1 装载沿和 H+2 恢复接受沿；共 18 次实际 A 和 36 次成功比较的 F，最终静默且无未结身份。
  - id: SC-TXDAT-CAP-WRAP
    requirement: R-TXDAT-CAPACITY
    status: active
    stimulus: 同一 reset epoch 内执行两轮。每轮任务源先直装一笔并保持 DAT 背压，再分别连续存储 15 笔和 16 笔，使参考 Q 到达 15 和 16；停止入口并持续服务排空。两轮使用不重复的接受序号、头部和半块哨兵，中间不复位。
    expected: 第一轮 Q=15 时 ready 保持高，第二轮 Q=16 时 ready 变低；两轮共 31 次存储入队加 2 次直装，跨模 16 后公开轨迹仍按接受顺序每笔低、高两拍各一次。不得重复旧存储项、错配相邻任务、交换半块或因回卷提前/延迟装载。
    oracle: O-FIFO 的序号队列与 O-FMT 整拍映射，CK-CAPACITY。物理指针不直接观察，归 OPEN-OBS-01。
    completion: 两轮共 33 次实际 A 与 66 次成功 F，分别按 U=16 和 U=17 的 3U 界排空，每轮后采两个静默服务沿。
  - id: SC-TXDAT-LOAD-IDLE
    requirement: R-TXDAT-LOAD
    status: active
    stimulus: 复位释放后发送槽空且 Q=0，任务源保持 io_in_valid=0，同时改变 io_in_bits_task_* 与 io_in_bits_data_data[511:0]。DAT 消费者分别保持 io_out_ready=1 和 0 各两个上升沿，在 N- 与 N+ 采样。
    expected: 各沿 io_in_ready=1、io_out_valid=0、两提示为 0，A=F=0。无有效候选时不得装载，无效入口 payload 与数据不形成身份或输出义务，出端 ready 也不能制造有效拍。
    oracle: O-FIFO 的空状态规则与 O-HINT 的零贡献固定值，CK-LOAD、CK-WAIT-COVER。
    completion: 四个受控沿均无事件且控制电平符合预期，末尾再给两个无输入服务沿仍无 A/F 和欠账。
  - id: SC-TXDAT-LOAD-DIRECT
    requirement: R-TXDAT-LOAD
    status: active
    stimulus: 复位后发送槽空且 Q=0，任务源在 io_in_valid=1 下提供一个非零完整任务和 512 位数据。分别以 N 沿 io_out_ready=0 和 1 做配对，记录 N- 与 N+，随后保持无新输入并连续服务两沿。
    expected: N 沿前 ready=1、valid=0，N 沿 A=1、F=0；N+ 立即呈现该任务低拍，参考 Q 仍为 0。无论 N 沿 ready 取何值，下一服务沿才首次消费低拍，再下一沿消费高拍；之后 valid=0。禁止同沿直通消费、按 ready 门控装载或延迟一拍呈现。
    oracle: O-FIFO 的空直装相位和 O-FMT 整拍映射，CK-LOAD。物理旁路是否推进留 OPEN-OBS-01。
    completion: 每个 ready 变体恰有一次实际 A 和两次相邻成功 F，随后两个无输入服务沿静默且终态完成。
  - id: SC-TXDAT-LOAD-QUEUED
    requirement: R-TXDAT-LOAD
    status: active
    stimulus: 先使发送槽忙并构造 Q=1，另取 Q=15 且提示置位的变体。DAT 消费者先给两次服务，使当前高拍在 H 沿被消费；H+1 分别组合无新 offer 与有新 offer，以及 io_out_ready=0 与 1，新 offer 与旧队首使用不同头部和半块。
    expected: H 后槽空。H+1 沿前 io_out_valid=0、io_in_ready=1，F=0；该沿装载旧队首，不受 io_out_ready 或提示门控。无新 offer 时 A=0，有新 offer 时 A=1 且新项入尾；沿后呈现旧队首低拍。禁止在 H 同沿抢装、直通消费、误选新尾或丢失旧头。
    oracle: O-FIFO 旧队首规则、O-FMT 整拍和 O-HINT 组合值，CK-LOAD、CK-WAIT-COVER。
    completion: 每个交叉核对 H+1 的装载空拍与 N+ 整拍；后续全部身份按接受顺序各完成两次成功 F，按 3U 界排空并采静默尾窗。
  - id: SC-TXDAT-BEATS
    requirement: R-TXDAT-BEAT
    status: active
    stimulus: 发送槽空时任务源接受 T0，DAT 消费者持续 io_out_ready=1。分别在 T0 低拍 F 沿和高拍 F 沿从 io_in_* 送可区分的 T1 和 T2，记录两个通道同沿的 N- 与 N+。
    expected: T0 低拍 F 比较低半和 dataID=0，N+ 立即呈现高拍 dataID=2；高拍 F 比较高半，N+ 撤销 valid。低拍 F 沿接受的 T1 与高拍 F 沿接受的 T2 均入队，不覆盖当前拍；之后经装载空拍按 T1、T2 顺序各完成低高两拍，无交错、重复、跳过或额外 F。
    oracle: O-FIFO 逐身份两拍账本和 O-FMT 整拍映射，CK-BEATS。
    completion: 共三次实际 A 和六次成功比较的 F；T0 两沿完成，T1/T2 在共用 3U 界内完成，末尾两个静默服务沿。
  - id: SC-TXDAT-STALL
    requirement: R-TXDAT-STALL
    status: active
    stimulus: 任务源接受具有不同低高半块的任务。DAT 消费者在低拍和高拍分别制造一沿、连续两沿暂停，并包含低拍 F 后立即停止服务高拍的变体。暂停期间改变 io_pipeStatusVec_* 并继续从入口送可接受的新任务；另在 Q=13 的高拍受阻前态翻转一路 valid，使提示发生真实变化。每个受阻沿前后和组合稳定点采完整 15 项输出。
    expected: 每个受阻沿 io_out_valid=1、F=0，低拍或高拍的全部 15 项 payload 与当前接受身份和拍位置一致，并在保持期间逐字段不变。入口 A、队列变化和提示组合变化都不得污染当前拍或推进 dataID。释放后的首个服务沿消费被保持的拍，低拍后立即转到高拍，高拍后槽空；无重放或丢失。
    oracle: O-FIFO 冻结当前呈现身份，O-FMT 计算当前整拍，O-HINT 单独核对提示，CK-STALL。
    completion: 所有暂停长度与拍位置组合都核对受阻沿和释放沿，随后按共用排空界结清全部身份并采两个静默服务沿。
  - id: SC-TXDAT-HEADER
    requirement: R-TXDAT-HEADER
    status: active
    stimulus: 任务源通过 io_in_bits_task_* 和 io_in_bits_data_data 送字段边界样本，分别走空直装和槽忙入队。覆盖 tgtID、txnID、homeNID、dbID 边界，off[5:4] 四个值及不同 off[3:0]，chiOpcode 高低位不同的同低四位对照，resp 与 traceTag 0/1，fwdState=0/7。DAT 消费者在呈现 N+ 与两拍 F 沿前采全部头部。
    expected: 两拍均对应同一接受任务，六项字段逐位直传；opcode 为 chiOpcode[3:0]，ccID 为 off[5:4]，dataSource 为 {1'b0,fwdState}。同低四位而高位不同的 opcode 具有相同 4 位输出 opcode，但数据屏蔽结果由完整 7 位决定。不得串用等待任务头部、把 off 低位映射为 ccID、输出任务入口 opcode 或错扩展 dataSource。
    oracle: O-FMT 头部与屏蔽映射、O-FIFO 两拍归属，CK-HEADER。全宽和裁剪的协议充分性归 OPEN-DOMAIN-01。
    completion: 每个直装与存储样本两次成功 F 都逐字段比较通过，辅助占槽事务也按顺序结清，最终静默且无欠账。
  - id: SC-TXDAT-DAMAGE
    requirement: R-TXDAT-DAMAGE
    status: active
    stimulus: 对 corrupt=0/1 与屏蔽开/关构造四格交叉，并令 resp 在可区分值间变化。屏蔽开使用 chiOpcode=0x07 或 0x02/resp=0，屏蔽关使用 0x02/resp=1 与普通操作码。DAT 消费者在两拍呈现及 F 沿采 respErr、poison、resp、dataID 与拍数。
    expected: 两拍中 corrupt=0 期望 respErr=0、poison=0；corrupt=1 期望 respErr=2、poison=15。resp 始终直传。corrupt 与屏蔽交叉不改变屏蔽判断、不取消事务、不增加或减少拍数，也不产生额外错误响应。屏蔽拍仍按 data 规格输出全零数据、零 BE 和全一校验。
    oracle: O-FMT 损坏与屏蔽独立映射，O-FIFO 完成义务，CK-DAMAGE。denied 和协议错误粒度归 OPEN-DOMAIN-01。
    completion: 四格样本各有一次实际 A 和两次成功比较的 F，错误字段与 dataID 0/2 均正确，排空后两个静默沿。
  - id: SC-TXDAT-DATA
    requirement: R-TXDAT-DATA
    status: active
    stimulus: 任务源构造完整 512 位数据，包含全零、全一、奇偶混合字节和逐位置单比特 lane 模式。chiOpcode/resp 覆盖 0x02/resp=0、0x02/resp=1、0x02/resp=7、0x07/resp=0、0x07/resp=1、0x07/resp=7、0x12/resp=0、0x17/resp=1 和普通 0x03，并分别走直装与存储路径。DAT 消费者在两拍采 be、data、dataCheck。
    expected: 只有完整 7 位满足 (0x02 且 resp=0) 或 0x07 时屏蔽，屏蔽拍固定 be=0、data=0、dataCheck=全一；其余样本 be=全一并输出正确低或高 256 位半块。未屏蔽拍逐 lane 核对 dataCheck=~(^byte)，并对实际输出独立检查每个字节加对应校验位为奇数。低位别名 0x12 和 0x17 不得被误屏蔽，0x02/resp!=0 不得被误屏蔽，0x07/resp!=0 不得被误放行；lane 不得倒排或跨半错位。
    oracle: O-FMT 的全宽谓词、半块索引和逐字节校验性质，O-FIFO 拍位置，CK-DATA。协议合法性及裁剪意义归 OPEN-DOMAIN-01。
    completion: 每个样本两拍都完整比较 32 位 BE、256 位 data 和 32 位 dataCheck，实际奇数性质检查通过，辅助占槽项按界结清并采静默尾窗。
  - id: SC-TXDAT-UNUSED
    requirement: R-TXDAT-UNUSED
    status: active
    stimulus: 对同一复位、状态、服务和输入计划做配对，每次只改变设计清单中一个未留存任务字段或 off[3:0]，保持 io_in_bits_data_data 与其余入口位。分别走空直装和槽忙存储。另做只改变已读取 traceTag 的阳性对照，并分别观察入口 ready、两提示、有效整拍和时序。
    expected: 每对历史的 A/F 时刻、装载空拍、ready/valid、两提示以及所有有效 DAT 字段逐项相同，并由 O-FIFO/O-FMT 独立正向核对。阳性对照只改变目标身份两拍的 traceTag，不改变交付相位。任务入口 opcode、denied、mshrTask 等未读字段不得污染本地输出或四路分类；消费者是否需要这些字段仍保持开放。
    oracle: O-PAIR 配对等价、O-FIFO/O-FMT/O-HINT 正向比较，CK-UNUSED。只覆盖当前五文件闭包内的本地读者。
    completion: 88 个未留存字段和 off[3:0] 均有配对记录，直装和存储路径按规定覆盖，阳性对照可观察，所有配对身份按界结清并采静默尾窗。
  - id: SC-TXDAT-CLASSIFY
    requirement: R-TXDAT-CLASSIFY
    status: active
    stimulus: 任务源先建立发送槽忙且 DAT 背压，并分别构造 Q=10、12、13；io_in_valid=0，DAT 消费者保持 io_out_ready=0。四路状态源在 io_pipeStatusVec_* 上逐路覆盖 valid 门控、mshrTask/channel[1]/txChannel[2] 的相关真值组合、无关位变化以及 C=0..4 的代表性组合。入口控制方在下一沿前组合稳定点采两提示，消费者同点采完整有效拍。
    expected: '路 1/2 按 valid && (mshrTask ? txChannel[2] : channel[1])，路 3/4 按 valid && txChannel[2] && (channel[1] || mshrTask) 计算贡献，普通求和 C=0..4 且不折返。固定 Q=10 时 C=3 与 C=4 分别给出 (0,0) 与 (1,0)；Q=12 时 C=3 与 C=4 分别给出 (1,0) 与 (1,1)；Q=13 且 C=4 时当前候选给出 (1,1)，不得使用历史模四的 (0,0)。分类变化时 io_in_ready 保持 1，A=F=0，当前 DAT 的 valid 和 15 项 payload 不变。'
    oracle: O-HINT 真值表、普通整数和与固定阈值向量，O-FIFO/O-FMT 核对状态隔离，CK-CLASSIFY。逐路贡献无公开端口，历史模四冲突归 OPEN-DOMAIN-01。
    completion: 逐路真值表、无效门控和指定 Q/C 向量均取得下一沿前组合比较，随后持续服务在 3U 界内结清并采静默尾窗。
  - id: SC-TXDAT-HINTS
    requirement: R-TXDAT-HINTS
    status: active
    stimulus: 任务源从复位历史分别构造 Q=0、13、14、15、16；状态源在 io_pipeStatusVec_* 上送 C=0、1、2、3、4 的阈值样本，入口控制方在下一沿前采两提示与 io_in_ready。另构造 Q=0 空槽与仅发送槽占用对照，以及 Q=13 在放行高拍 F 前后的窗口；在 Q=13/C=3 与 Q=16/C=0 两个前态呈现有效入口 offer 以比较本地准入。
    expected: Q=0 时 C=0..4 均为 (0,0)；Q=13 时 C=0..4 依次为 (0,0)、(1,0)、(1,0)、(1,1)、(1,1)；Q=14 的 C=0/2 为 (1,0)/(1,1)；Q=15 的 C=0/1 为 (1,0)/(1,1)；Q=16 的 C=0..4 均为 (1,1)。仅发送槽占用不改变 S，高拍归还槽也不改变 Q。Q=13/C=3 与 Q=16/C=0 虽同为 (1,1)，ready 分别为 1 和 0；提示不门控非满入口，也不产生确认或 credit 事件。
    oracle: O-HINT 固定区间表、O-FIFO 的 Q 历史与准入关系，CK-HINTS。提示采纳和四路生产合法性归 OPEN-ENV-01。
    completion: 所有固定 Q/C 组合电平与槽排除窗口比较通过；非满 offer 在首个允许沿接受，满 offer 按 SC-TXDAT-CAP-FULL 有界接受，所有 DAT 身份结清并采静默尾窗。
  - id: SC-TXDAT-RESET
    requirement: R-TXDAT-RESET
    status: active
    stimulus: 平台在两个 clock 上升沿之间异步断言 reset，前态分别为空闲、发送槽低拍受阻且 Q=16 并持有第 18 offer、以及已消费低拍后高拍受阻且 Q>0。至少一个前态在 io_pipeStatusVec_* 上保持 C=4。消费者和入口控制方在复位传播稳定后且下一上升沿前采公开控制，reset 跨一个上升沿后释放。释放前任务源撤销旧候选；释放后先空闲两沿，再从 io_in_* 送相同可见 txnID 但头部与半块标记不同的新任务。
    expected: 复位传播稳定后 io_out_valid=0、io_in_ready=1、两提示为 (0,0)，即使四路仍有 C=4 也因 Q 已清零而低于提示阈值；reset 高沿无 A/F 入账。旧未消费拍和排队项取消，未接受 offer 只撤销，已消费低拍历史保持已消费；释放时不重放旧拍、不产生取消应答或额外有效拍。新任务在新 epoch 中从空路径接受，仅按新输入交付两拍。
    oracle: O-RST 固定控制与 epoch 取消账本，O-FIFO/O-FMT/O-HINT 核对旧取消和新交付，CK-RESET、CK-SOURCE。平台 CDC、系统半事务和 RAM 残值保持开放。
    completion: 异步传播检查和 reset 高沿检查完成，释放后两个静默服务沿无旧事件，新任务一次 A 后两连续服务沿完成两次成功 F；消费、取消和撤销三类终态逐身份对账且末尾静默。
  - id: SC-TXDAT-OPEN-BIND
    requirement: OPEN-BIND-01
    status: deferred
    reason: 缺同 commit 和 DefaultConfig 的父层 RTL、真实实例路径、逐端口赋值及原始闭包收据；由集成交付负责人提供后复审，当前仅能绑定本地顶层。
    stimulus: 取得同版本父层资料后，追踪 TXDAT 实例路径、任务和四路状态生产者、DAT 与提示消费者以及 clock/reset 连接。
    expected: 同版本实例、位宽、连接和闭包收据逐项一致；旧实例路径和历史收据不能作为本轮绑定证据。
    oracle: CK-OPEN-BIND、同版本生成层次和原始闭包收据；当前无独立资料。
    completion: 集成交付负责人保存同版本引用，逐连接对账并关闭 OPEN-BIND-01；在此之前不声称系统绑定已验证。
  - id: SC-TXDAT-OPEN-DOMAIN
    requirement: OPEN-DOMAIN-01
    status: deferred
    reason: 缺版本化 CHI 条款和同版本真实消费者合同，无法确认合法 opcode/resp/offset/ID、字段裁剪、dataSource、corrupt/poison 粒度以及四路普通和 0..4 与历史模四折返的正确语义；由协议、设计和消费方负责人裁定。
    stimulus: 取得独立条款与消费者读写路径后，为合法和非法组合、低位别名、缺失输出位、屏蔽与损坏交叉以及 C=4 两类算法构造正反例。
    expected: 独立合同明确合法前态、消费者所需位、字段重拼接、错误粒度和分类语义；当前 0..4 与历史 4→0 的双方依据均保留。
    oracle: CK-OPEN-DOMAIN、版本化协议与消费者合同；当前不可用。
    completion: 协议和设计负责人核准适用条款与预期，验证方核对正反例及消费者实际读取后关闭 OPEN-DOMAIN-01；确认前本地场景只作 inferred 刻画。
  - id: SC-TXDAT-OPEN-ENV
    requirement: OPEN-ENV-01
    status: deferred
    reason: 缺同版本父层源端保持、四路生产可达性、提示采纳、消费者服务、reset/CDC 和已消费低拍后半事务合同或轨迹；由父层和平台负责人提供。
    stimulus: 取得生产与消费赋值、调度约束和平台轨迹后，核对四路状态并发可达、满等待候选保持、提示采样、ready 服务、复位传播和半事务终态。
    expected: 父层和平台合同明确合法生产域、服务窗口、提示采纳时机和复位终态；当前代驱合同只限定本地有界试验。
    oracle: CK-OPEN-ENV、同版本父层与平台合同或轨迹；当前不可用。
    completion: 父层和平台负责人提交适用轨迹或等效证明，验证方逐项对账并关闭 OPEN-ENV-01；在此之前不宣称系统可达性或进度。
  - id: SC-TXDAT-OPEN-OBS
    requirement: OPEN-OBS-01
    status: deferred
    reason: 顶层不暴露 Q、L、三个 FIFO 指针、do_enq/do_deq、RAM W0_en 或残值；由设计与验证负责人确定必要内观范围并批准同基线 bind、结构或属性证据。
    stimulus: 对空直装、满装载、并发、跨回卷和复位前态，取得获批的同基线直接观察或属性证据，区分沿前控制与沿后状态。
    expected: 物理写使能、指针、锁步队列和 RAM 残值由独立直接证据核对；公开轨迹只提供逻辑后果，不能用端口现状关闭物理义务。
    oracle: CK-OPEN-OBS 与获批的同基线直接证据；当前不可用。
    completion: 设计验证负责人核准观察范围，验证方关联源码读写者和实际执行证据后关闭 OPEN-OBS-01，或逐项记录获准承接。
  - id: SC-TXDAT-OPEN-VERIFY
    requirement: OPEN-VERIFY-01
    status: deferred
    reason: 当前工作区尚无本基线受管构建、smoke、定向、稳定全量、逐节点比较、原生覆盖和失败复核证据；由验证负责人按后续阶段补齐。
    stimulus: 在登记的真实原生 DUT 上按本规格驱动合法场景，记录构建身份、精确 nodeid、seed、实际比较、完成义务、波形和覆盖。
    expected: 当前构建可追溯，active 场景真实执行并独立判定，原生 line >=99%、branch >=99%、toggle >=90%、原始行覆盖率严格 >60%，每个正权重功能项 100%；真实 FAIL/ERROR/XFAIL/SKIP/UNCERTAIN 均保留。
    oracle: CK-OPEN-VERIFY、COVERAGE-POLICY.json 和本规格各场景判据；当前只有计划。
    completion: 完成当前基线构建、smoke、定向和稳定全量，逐场景对账比较与覆盖，复核失败和所有缺口后关闭 OPEN-VERIFY-01；在此之前不报告硬件 PASS。
  - id: SC-TXDAT-PEER-RESPONSE
    requirement: OPEN-ENV-01
    status: out-of-domain
    reason: TXDAT 只输出 DAT 拍和入口提示，不产生系统最终响应、重试、一致性或系统完成确认；这些结果由父层协议和平台验证承接。
    stimulus: 由父层生产和消费完整系统事务并按其合同建立响应、重试和一致性场景；本层仅在真实 DAT F 沿消费拍并观察提示。
    expected: 系统响应、重试和最终完成由父层合同定义；本层场景只核对可观察 DAT 拍、两提示、ready/valid 和本地完成义务。
    oracle: 设计责任边界、CK-OPEN-BIND 和 CK-OPEN-ENV；系统判据待父层提供。
    completion: 由父层协议和平台负责人完成系统级验收并保留承接关系；本场景不计入本地 TXDAT 执行覆盖或硬件通过结论。
```

## 后续实现与结果约束

后续环境应直接使用上述场景 ID 作为 `@pytest.mark.scenario(...)` 关联，并从同一设计块、验证块和 pytest collection 做一致性自检，检查重复或未知 ID、每条 requirement 的承接、矩阵无遗漏、`planned/gap/na/out-of-domain` 与 `active/deferred/out-of-domain` 对应以及非计划状态具备 reason。场景标签和机械对账只证明资料关联一致，不证明实际硬件行为。

执行阶段必须先取得当前基线的受管原生构建，再按 smoke、定向、稳定全量和证据审查推进。实际结果只从同轮签名回执、精确 nodeid、原生波形和 `CoverageInfo` 取得；本阶段所有 active 场景保持 `planned`，不预填 PASS/FAIL。最终必须保持 `COVERAGE-POLICY.json` 的 line >=99%、branch >=99%、toggle >=90%、原始行覆盖率严格 >60% 和每个正权重功能项 100%，不得删除分箱、缩小交叉、降低目标或扩大豁免。

真实 FAIL、ERROR、XFAIL、XPASS、SKIP、UNCERTAIN、INCOMPLETE 和所有 open 项必须原样保留并归因。合法输入下的 RTL 失败不能被改写成环境豁免；设施问题先修复。即使报告交付完成，只要独立协议、父层绑定、物理观察或当前执行证据仍有缺口，就不得把本规格改写为硬件 PASS。
