# TXDAT 验证合同

## 当前接入（2026-12-06）

本 DUT 为 `l2/txdat`，top `TXDAT`，采用 `public-292ba8ef6 / DefaultConfig`。UCAgent task82 的已验收规格、场景及六职责实现接入现有 `testbenches/txdat/`，通过仓库受管构建重新生成原生包。任务交付状态、原签名、仓库新运行和逐构建覆盖处置以[来源与验收索引](../../../manifest/txdat-ucagent-v2.json)为准。

原任务正文的 `inputs/`、`ut_project/`、`tests/` 和阶段性的“未运行”描述保留原时间与路径含义。当前测试位于 `testbenches/txdat/tests/`；事务、模型与 checker 归各自职责根，环境负责驱动、采样和时钟。工程唯一 conftest 注册带 `txdat_` 前缀的 fixture，功能用例只使用事务入口及只读证据接口，纯设施自检保留 selftest 分类。原端口表按原 SHA-256 并入统一[来源与验收索引](../../../manifest/txdat-ucagent-v2.json)的 `port_contract`，不再依赖旧工作区绝对路径或额外任务文件。

`Offer.local` 的 width-valid opcode 对照只验证推断的叶级端口关系，不等于批准 CHI 生产编码。五项独立 OPEN、两项 unconfirmed 静态候选、生产者/消费者和系统签核边界保持原结论。原始 full 与仓库新 build 分别记录，不把旧覆盖计数搬到新工具分母。

## UCAgent 接受正文

当前仓库完整回归为 `results/l2-txdat-task82-final-20261206`：seed1，116 PASS，保留原110节点；功能六组100%。原生 branch60/60；line原始103/105，两个 wrapper DPI终止行逐点审阅后103/103；toggle原始7314/7328，14个固定常量转移逐点审阅后7314/7314。相同 build 对比首次接入新增23个计数命中，原命中回零0。新增四个事务ID bit6/7 direct/stored A/B/A、一个静默首评估后复位对照及公开事务冒烟，原场景和 selftest 的比较未缩减。UCAgent 工作流为 succeeded/accepted；叶级测试通过范围和五项系统 OPEN 以验收索引为准。


# TXDAT 验证规格

## 基线、角色与适用域

本规格沿用已验收设计的 8 个行为族、17 条要求（12 `inferred`、5 `open`）和 19 个检查点。追溯链为来源物理行 → 检查点 → 要求及行为族 → 场景 ID 与参数实例 → 后续实际节点、比较及终态。基线为 `public-292ba8ef6 / DefaultConfig` 的五文件 provided 快照，RTL2Spec 的本地捕获标记为 `Generic`。同版本父实例及完整协议域继续开放。来源见 [设计规格](../design/txdat.md)、[逐行映射](txdat-line-map.md) 和 `ut_project/results/input_inventory.json`。

| 接口角色 | 实际端口与事务 |
|---|---|
| 平台时钟与复位源 | 驱动 `clock`、高有效 `reset`。本地只计划已知位、单上升沿和避开该沿的异步复位。 |
| 上游 TXDAT 任务及同批数据生产者 | 在 `io_in_valid`、98 个 `io_in_bits_task_*` 及 `io_in_bits_data_data[511:0]` 送整笔任务。等待时保持 valid、全部任务及 64 B，直到接受或复位撤销。`io_in_ready` 由 TXDAT 返回。 |
| DAT 消费者 | 驱动 `io_out_ready`，观察 `io_out_valid` 及 15 个 `io_out_bits_*`。可暂停服务，只有实际出端握手才消费。 |
| 四路流水线状态生产者 | 在 `io_pipeStatusVec_{1..4}_valid`、`io_pipeStatusVec_{1..4}_bits_mshrTask`、`io_pipeStatusVec_{1..4}_bits_channel[2:0]`、`io_pipeStatusVec_{1..4}_bits_txChannel[2:0]` 组合呈现已知状态。无接受握手。 |
| 请求入口控制方 | 观察 `io_toReqArb_blockMSHRReqEntrance`、`io_toReqArb_blockSinkBReqEntrance` 的稳定组合值。提示采纳与调度证据由父层承接。 |

任务源、DAT 消费者、状态源和平台均在本层代驱其接口角色。所有 active 行仅覆盖本地已知位和按握手可构造的历史。窄别名 `0x12/0x17`、未读字段翻转和四路同中均记为本地端口刻画样本。对应编码的父层生产合法性、CHI 合法性和系统并发可达仍需 `OPEN-BIND-01`、`OPEN-DOMAIN-01`、`OPEN-ENV-01` 的材料。X/Z 及复位与时钟竞争不属于本地已知位模型。其适用的平台语义和复验方法归 `OPEN-ENV-01`。

## 所有 active 场景共用的判定和完成条件

- 每例先施加有效复位，经稳定释放后从空状态开始。除指定变体外，四路状态取零、任务位取固定已知值。驱动在上升沿前稳定。记录 `N−`（沿前稳定）、`N+`（同沿更新后稳定）。同拍先取全部端口，再更新账本。状态源改变时另外取下一沿之前的组合稳定点。异步复位的第一次检查在断言传播稳定后且下一时钟上升沿之前。
- 非复位时用实际 `N−` 定义 `A=io_in_valid && io_in_ready`、`F=io_out_valid && io_out_ready`。每沿保存完整入口实际快照并核对驱动计划。按 actual A 的顺序分配接受序号，另保留不随复位或可见 ID 重用的 offer UID 与 epoch。无握手的 offer 无已接受义务。actual F 一律取 `N−` 整拍。先对账预期 `A/F` 与实际资格，再提交参考状态和成功比较的拍义务。`N+` 的 ready 或 valid 用于后续沿。
- 参考状态用待发送的有序接受序号列表和一个两拍呈现身份。`Q` 为列表长度。先按沿前参考前态推导入口 ready、出端 valid 和预期事件。`Q<16` 才可接收。槽空且队列非空时装载旧队首，槽空且 Q=0 时可直接装载当沿接受项。其余新接受均进队尾。装载沿 `L` 无 F，首次低拍在沿后呈现。槽忙时 F 只推进当前已呈现拍，低拍后立即呈现高拍，高拍后槽空。非复位 `Q+ = Q− + A − L`，空直装时 `A=L`。L、Q 和回卷来自历史，禁止内部信号或 DUT 返回 ID 选择、校准 expected。所有有效呈现、受阻和 F 都比较完整下表，所有检查窗口比较入口 ready、出端 valid 和两个实时提示。无效拍只比较控制电平。
- 每个已接受身份恰为完成、复位取消或欠账之一。正常完成须两次不同位置且成功比较的 F。释放后若再服务，当前受阻拍先消费。同沿 A 与 F 分别记账，F 属于此前的呈现身份。复位只取消未消费拍，已消费低拍留账，未接受候选只撤销 offer。不补发、不以超时清账，无重复、交错、幽灵拍或额外可见事件。
- 完成界从实际服务条件确定。空直装 N 后若连续 ready，低/高拍最早 N+1/N+2。已呈现低拍的身份在连续两个服务沿结清，高拍已呈现的在一个服务沿结清。下一身份若仍排队，多一个无 F 的装载沿。在规定动作完成后，停止新入口，持续 `io_out_ready=1`，以排空窗口起点的未结非取消身份数 U 计，最多 `3*U` 个非复位沿结清。再采至少两个无输入服务沿的沿前、沿后静默。若超过时限，记录首个缺失事件、阶段和最早欠账身份。各场景的有界受阻/接受窗口是附加义务。

### 整拍映射与独立计算

| `io_out_bits_` 输出后缀 | 每个有效拍的 expected（输入均取该序号的 A 快照） |
|---|---|
| `tgtID[10:0]`、`txnID[11:0]`、`homeNID[10:0]`、`dbID[11:0]`、`resp[2:0]`、`traceTag` | 对应 `io_in_bits_task_` 同名字段直传。 |
| `opcode[3:0]`、`ccID[1:0]`、`dataSource[3:0]` | 分别取 `chiOpcode[3:0]`、`off[5:4]`、`fwdState` 的无符号数值（3 位到 4 位零扩展）。 |
| `respErr[1:0]`、`poison[3:0]` | `corrupt=0` 时为 `0,0`，`corrupt=1` 时为 `2,15`。与 `resp`、屏蔽、拍位置无关。 |
| `dataID[1:0]` | 预期拍位置低/高分别为 `0/2`，与 offset 无关。 |
| `be[31:0]`、`data[255:0]`、`dataCheck[31:0]` | 将输入按字节下标 0..63 拆分，低拍取 0..31，高拍取 32..63。屏蔽表仅含 `(0x02, resp=0)` 及 `(0x07, resp=0..7)`，匹配输入七位 `chiOpcode`。命中则 BE=0、期望字节全零，否则 BE=0xffffffff、输出期望半块。校验位 j 对应期望字节 j（`data[8*j+7:8*j]`），字节置位数为偶时置 1，为奇时置 0。屏蔽时为 0xffffffff。额外用实际有效字节与实际校验位验证总置位数为奇，且保留逐位对 expected 的比较。 |

### 判据来源和观察界限

| 标记 | 计算或定值 | 条款与适用域 |
|---|---|---|
| `O-FIFO` | 参考槽、接受序号队列和握手事件，固定容量 16+1，双拍和阶段时间表。 | 同一 provided 快照的 RTL2Spec `P-INGRESS/P-LOAD/P-BEAT`，设计规格 `CK-INGRESS/CK-SOURCE/CK-CAPACITY/CK-LOAD/CK-WAIT-COVER/CK-BEATS/CK-STALL`。本地握手刻画 `inferred`。源端保持是 harness 前提。 |
| `O-FMT` | 按输入字段、字节和位置计算整拍，固定屏蔽表、损坏对照和逐字节补为奇数。 | RTL2Spec `P-HEADER/P-DATA` 与附录 A，设计 `CK-HEADER/CK-DAMAGE/CK-DATA`。本地数据、位宽及单位刻画 `inferred`，仅使用导出字段，协议粒度和裁剪依 `OPEN-DOMAIN-01`。 |
| `O-PAIR` | 两次运行同一已知输入历史的公开轨迹等价，配合 `O-FIFO/O-FMT` 的独立正向比较。 | 设计 `CK-UNUSED`、RTL2Spec `P-INGRESS/P-HEADER` 和任务 FIFO 读写者。本地非影响 `inferred`，消费者字段义务开放。 |
| `O-HINT` | 用已驱动计划的状态输入查真值表，并独立核对实际状态回读。分类匹配数 n 用 `[0,1,2,3,0][n]`，与参考 Q 相加得 S。`S=0..13` 对应提示 `(0,0)`，`14..15` 对应 `(1,0)`，`16..19` 对应 `(1,1)`。顺序始终为 MSHR、SinkB。 | RTL2Spec `P-PRESSURE`，设计 `CK-CLASSIFY/CK-HINTS`。本地组合刻画 `inferred`。逐路贡献和实际 Q 无顶层读口。 |
| `O-RST` | 异步传播后固定 `valid/ready/提示=0/1/(0,0)`，账本按 epoch 取消尚未消费拍，随后独立核对新接受项。 | RTL2Spec `P-RESET`，设计 `CK-RESET`。适用于已知分类及边沿分离的本地 `inferred` 刻画。物理 RAM、CDC 和已消费半事务的系统终态开放。 |

`O-HINT` 的每路输入元组按 `(mshrTask, channel[1], txChannel[2])` 编码。`valid=0` 时两组均无贡献。`valid=1` 时路 1/2 匹配集合 `{010,011,101,111}`，路 3/4 匹配集合 `{011,101,111}`，其余元组无贡献。每次组合稳定点同时核对入口 ready。若此时有有效 DAT，仍用独立接受历史核对 valid 和全部 15 项。

### 现有模型和比较器接线审计

| 判据 | 设计条款 | 当前实现及核对结果 |
|---|---|---|
| `O-FIFO` | `R-TXDAT-INGRESS/CAPACITY/LOAD/BEAT/STALL`（P-INGRESS/LOAD/BEAT） | `model.py` 的 `FifoState` 持有有序等待事务和一个当前呈现。`ready_valid` 只用沿前 Q 和槽资格判断正常 ready/valid。`predict_edge` 先固定 `A/F`，再处理直装、旧头优先、尾部追加或当前拍推进。满装载沿无 A，正满恢复的 ready 只在沿后可见。装载沿无 F，高拍 F 当沿不能装下一项，等待期间保持当前拍。物理地址、指针、RAM 残值及 RTL 拍位编码没有进入模型。 |
| `O-FMT` | `R-TXDAT-HEADER/DAMAGE/DATA/UNUSED`（P-HEADER/DATA/INGRESS） | `format_beat` 从已接受的驱动计划中取字段及 64 B。用十个保留字段映射首部、查七位操作码和 resp 的屏蔽表，再以最终的 32 B 计算逐字节校验。`off[5:4]` 是本地两位编码，`dataID` 为低/高的 0/2。BE 和校验各有 32 位，与本拍字节索引一一对应。checker 比较全部 15 项，另在 actual 上检查每个字节加其校验位为奇。 |
| `O-HINT` | `R-TXDAT-CLASSIFY/HINTS`（P-PRESSURE） | `hints` 用分路匹配集合分类，按总匹配数查五项折返表，再比较 S 的两个门限。Q 排除发送槽，提示与 DAT、准入隔离。组合、沿前与沿后均按各自逻辑历史比较，四路全中仍只具有本地位级资格。 |
| `O-RST` | `R-TXDAT-RESET`（P-RESET） | `after_reset` 生成空状态并增加 epoch。checker 比较异步断言后的固定控制值，再提交清除状态和取消记录。已消费位置留账，接受但未消费的位置取消，未接受候选仅撤销。复位高沿预测 `A=F=0`，不增加 epoch。`finish` 依据同一状态及逐 UID 账本检查静默和守恒。 |

工程根 `model.py` 保存原 `env/oracle.py` 中的唯一预测实现。`env.oracle` 保留兼容导入，checker 沿用该入口。`env/runtime.py` 从冻结的 `DrivePlan` 驱动入口、服务、复位和四路状态。它在组合稳定后采 `N−`，用唯一的上升沿 monitor 采 `N+`。`env/checker.py` 从 `N−` 的实际握手计算 actual A/F，逐项核对驱动回读、A/F 和沿前输出之后，才将预测转移提交至参考状态。`N+` 校验转移后的呈现，首呈现证据在比较通过后登记。A/F 的实际快照键为账本提供证据。槽身份取接受队首的 `(epoch, UID)`，待发位置从经对账的服务历史推进，与可重复的 `txnID` 和物理槽号无关。actual 的数据、标号、提示及内部观察不参与 expected 的选择或修正。任一比较失败终止正常命令流，保留首错。出端 DAT 无效时不比较其 payload，未承诺的物理实现细节也不作比较。入口不论 valid 均回读比较计划中的 98 项及 512 位块。

上表计算与 DUT 读数独立。P-* 来源仍为同快照 RTL2Spec 的本地 `inferred` 刻画。协议/消费者精度、同版本父层及平台时序、必要物理内观和完整验证签核分别由设计规格的五项 OPEN 承接。取得独立本地资料并定位适用条款后才可升级依据。出现冲突时保留两侧来源、适用前态和真实差异。

## 本地事务 API 与基础定向判据

### 来源与准入

当前 `public-292ba8ef6 / DefaultConfig` 只提供 TXDAT、任务/数据 FIFO 及 RAM。实际任务/数据 producer 的同版本生成逻辑、四路状态赋值和父层调度合同待 `OPEN-BIND-01`、`OPEN-ENV-01`。根登记的 `public-e716c7658` 层次仅供索引。`TXDAT.sv:239–275,340–481` 与 `Queue16_TaskBundle.sv:222–245` 确定本地原子准入和读取范围。`P-INGRESS` 说明无按任务类型拒绝的本地分支。`P-DATA` 的 `chiOpcode × resp` 表决定内容屏蔽，即使屏蔽也有两次逐拍交付。上层编码、`size`/地址/对齐关系、许可约束及协议语义仍由 `OPEN-BIND-01`、`OPEN-DOMAIN-01`、`OPEN-ENV-01` 承担。

- 正式本地入口为 `await env.offer(uid, block, **fields)`。`Offer.local(uid, block, **fields)` 可在发射前构造同一请求，供 `env.cycle(offer, ...)` 调度。必须显式给出 UID、整数 512 位整块，以及 RAM 和空直装都保留的 10 项 `off`、`corrupt`、`tgtID`、`txnID`、`homeNID`、`dbID`、`chiOpcode`、`resp`、`fwdState`、`traceTag`，包括取值为零的项。
- 其余 88 项可按完整绑定名显式覆盖。省略时驱动已知零，依据为 `P-INGRESS`、`R-TXDAT-UNUSED` 和任务 FIFO 的实际写入与旁路读者范围。该填充值只适用本地未留存引脚。`Offer.known_bits()` 继续用于端口刻画，其简写对所有省略字段置零，含本地正式入口的必需项。基础用例使用正式入口。
- `invalid_payload(block, **fields)` 构造无 UID 的已知位入口探针，省略任务位填零。只允许通过 `env.cycle(inactive=...)` 在无 offer、无 reset 时驱动，入口 valid 保持低，完整位序和位宽仍校验。用于 `INGRESS`、`LOAD-IDLE` 的非法接受对照，不形成 offer、UID 或 A 义务，也不允许替换满等待候选。
- 未知键、缺少必需项、任务/数据/状态位宽越界在写入前拒绝。完整计划要求四路 `Status`、布尔 ready/reset，禁止同时带 offer 和 reset。UID 在同一 `TxdatEnv` 中全程唯一，包含取消和跨复位历史。遇到满等待，应以相同 UID 重复完整任务及 64 B，直至实际 `A` 或 reset 撤销。服务 ready 和状态向量可独立改变。保持或 UID 冲突在驱动前由 checker 拒绝。测试中的拒绝探针用于检查 API 边界。

### 推进和证据

| 调用 | 合同 |
|---|---|
| `await env.offer(uid, block, ready=False, status=None, **fields)` | 严格构造后授权一沿，返回 `EdgeRecord`。阻塞时 `a=False` 且已经记录 offer。空直装时 `a=True`、`f=False`，并在同沿 `after` 观察首个有效低拍。并发 `f` 时 `previous_uid` 归属原发送槽。 |
| `await env.cycle(offer=None, *, ready=False, status=None, inactive=None)` | 一沿并返回同一类型的记录，其中 `before/after` 为实际 `N−/N+`，`tick` 为上升沿的半拍计数，`a/f` 由 `N−` 决定。省略 `status` 沿用上次向量。无待接受项时可直接以 `ready=True` 逐拍服务；`inactive` 可指定 valid 低时的已知位入口，不得与 `offer` 同用。 |
| `env.transaction(uid)` | 读取不可变 `TransactionTrace`。含 epoch、首个实际 `offered` 快照、actual A 的 `accepted` 快照及序号、首个有效且比较通过的 `first_presentation`、实际且成功比较的 `deliveries`，以及结清/取消时的 `terminal`。未发生的事件为 `None` 或空 tuple，未知 UID 抛 `KeyError`。快照沿用 checker 中的原对象和键。 |
| `await env.status(status)` | 只推进组合稳定点并返回快照，保留仍在等待的 offer，撤去引脚上已接受的旧 offer，并重置静默窗口计数。 |
| `await env.reset(status=None, hold_cycle=False)` | 异步断言并采样，按 epoch 取消未消费拍或撤销等待 offer，然后释放，返回首次 reset-high 快照。`hold_cycle=True` 另外授权一个 reset-high 沿。取消依据 `terminal.reset_at/cancelled/withdrawn`，已消费拍历史保留。 |
| `await env.drain()` | 无等待 offer 时，持续 ready 并在 `3*U` 沿内排空，再检查两个静默服务沿，返回终态元组。有待接受 offer 时拒绝自动撤回。 |
| `env.finish(min_accepted=...)` | 用已有比较、两个静默沿和账本结账，返回终态元组。无驱动和时钟推进。仅有 terminal 或首个呈现时仍须检查用例级接受下限和静默窗口。 |

`cycle/offer/reset/status/drain` 由现有单一 `Execution` 和命令锁管理，同拍快照由唯一消费者送入 checker。已经发起的命令失败时保留首错。字段构造失败发生在 `env.offer()` 授权 `cycle` 之前，可更正后继续。设施定向对照见 `tests/test_transaction_api_env.py`，兼容性与比较器负对照沿用 `tests/test_env.py`。

### 基础 API 固定答案

最小历史取 `SC-TXDAT-LOAD-DIRECT` 的一笔本地请求，四路状态全零。进入新环境后用 `await env.reset()` 建立 epoch 1，断言返回快照为 `reset=1`、`in_valid=0`、`in_ready=1`、`out_valid=0`、`dat=None`、两提示为 0。随后在第一个非复位沿 N 调用 `await env.offer('api-direct', (1 << 511) | 1, ready=True, **fields)`，字段取以下固定值。

```python
fields = dict(off=0x20, corrupt=0, tgtID=0x421, txnID=0xB19, homeNID=0x335,
              dbID=0x817, chiOpcode=0x03, resp=1, fwdState=5, traceTag=1)
```

`0x03` 来自本规格的本地未屏蔽对照，整块数据低半 lane 0 为 `0x01`、高半 lane 31 为 `0x80`，其余字节全零。依据上文整拍映射及 `P-INGRESS/P-LOAD/P-BEAT/P-HEADER/P-DATA/P-RESET`，使用如下固定答案直接比对有效快照全部 15 项。

```python
low = dict(tgtID=0x421, txnID=0xB19, homeNID=0x335, opcode=3, respErr=0,
           resp=1, dataSource=5, dbID=0x817, ccID=2, dataID=0, traceTag=1,
           be=0xFFFFFFFF, data=1, dataCheck=0xFFFFFFFE, poison=0)
high = dict(low, dataID=2, data=1 << 255, dataCheck=0x7FFFFFFF)
```

| 实际上升沿 | `A/F` | `N−` 与 `N+` |
|---|---|---|
| N | `1/0` | `N−` 入口 valid/ready 均高，完整实际入口匹配 UID、98 项和 512 位块，出端无效。`N+` 有效且等于 `low`。 |
| N+1 | `0/1` | `env.cycle(ready=True)`；消费沿前 `low`，沿后有效且等于 `high`。 |
| N+2 | `0/1` | `env.cycle(ready=True)`；消费沿前 `high`，沿后无效。 |
| N+3、N+4 | `0/0` | 两次 `env.cycle(ready=True)`，沿前与沿后入口无有效候选、出端无效且两提示低。 |

检查两个 F 沿相邻，且 `previous_uid` 都为 `api-direct`。`env.transaction('api-direct')` 的 `offered` 与 `accepted` 都指向 N 的沿前快照，接受序号为 1，首个呈现指向 N 的沿后快照，两次交付分别指向 N+1、N+2 的沿前快照。预期 `env.finish(min_accepted=1)` 返回唯一终态，UID 与 epoch 匹配，`accepted_at` 指向 N 的沿前快照，`consumed=(0,2)`、`cancelled=()`、`withdrawn=False`、`reset_at=None`，完成键指向第二次 F。结账前后边沿数相同。该样本的计时和字节固定答案由表和常量独立给出，直接约束首个允许沿与两次实际 F。

## 模型自检固定样本

以下样本供后续 `selftest` + `modelcheck` 使用，每个对照从规定的计划或输入开始。表内数值由列明的本地条款和字节坐标人工固定。可将模型的结果与这些数值直接比较，或用固定观察喂入同一个 checker。负对照在相同输入上替换一条预测规则，要求在表中指定的事件、字段或终态首次拒绝。不得用被测模型、实时 DUT 或历史回执生成固定答案。此处登记的是设施自检输入，实际 DUT 场景仍按各自的 N−、N+ 和终态取证。

### MF-DIRECT · 空直装的相位与整拍

复用 §基础 API 固定答案的 `SC-TXDAT-LOAD-DIRECT`，包括原字段、输入块、两拍 15 项字面量、接受及两个静默沿。两条历史只在 N 的 ready 取 1 或 0，后续都连续服务。固定 N 的 `A/F=1/0`、`N−` 无有效拍、`N+` 呈现低拍。N+1 和 N+2 的 F 分别消费 `dataID=0/2`，唯一终态 `consumed=(0,2)`。可拒绝把 N+ 新拍算成 N 的 F、以 ready 门控装载、低高半互换和高拍后额外呈现。来源为 `P-INGRESS/P-LOAD/P-BEAT/P-HEADER/P-DATA`，对账 `CK-LOAD/BEATS/HEADER/DATA`。

### MF-FULL · 满装载与非满替换

沿用 `api-direct` 的字段和已知零状态，令 `T0..T17` 的 UID 分别为字符串 `T0` 到 `T17`，`dbID=i`、整块整数为 `i+1`，其余字段相同。每条历史从空态按序驱动，ready=0，接受 T0 后让低拍保持。满历史继续接受 T1..T16，非满对照只接受 T1..T15。然后各给两个无 offer 的 ready=1 服务沿，第二沿 H 消费 T0 高拍。两条历史的 H 都是 `A/F=0/1`、`N+` 无有效拍。H+1 驱动 T17、ready=1，固定结果如下。

| 历史 | H+1 的 `N− (Q, ready, valid)` | `A/F` | 同沿 `N+ (Q, ready, valid, UID, dataID)` |
|---|---|---|---|
| 满 | `(16,0,0)` | `0/0` | `(15,1,1,T1,0)` |
| 非满 | `(15,1,0)` | `1/0` | `(15,1,1,T1,0)` |

H+2 满历史原样重复 T17，非满历史撤下已接受的候选。两边都保持 ready=1。固定满历史 `A/F=1/1`、非满 `0/1`，两者都消费 T1 低拍（固定 `dbID=1`、`data=2`）并呈现 T1 高拍。继续服务时分别按 T1..T16、T17 和 T1..T15、T17 的原顺序消费剩余拍，最后两沿静默。可在 H+1 拒绝用当沿条目归还预支满队列 ready、满装载沿误记 F、将非满并发拒绝或取新尾替代 T1。H+2 可拒绝 ready 恢复晚一沿。来源为 `P-INGRESS/P-LOAD/P-BEAT`，对账 `CK-CAPACITY/LOAD` 和 `SC-TXDAT-CAP-FULL/REPLACE`。Q 是样本的参考状态坐标。

### MF-MASK · 全宽操作码与字节校验

复用 `MF-DIRECT` 的块和时间表。三个独立复位空态样本分别用 `(chiOpcode, resp)` 为 `(0x12,0)`、`(0x02,0)`、`(0x02,1)`，且 `corrupt=1`。所有有效拍固定 `opcode=2`、`respErr=2`、`poison=15`、`resp` 等于表中输入，其他基础首部字段沿用 `low/high`。固定低拍和高拍的 `dataID=0/2`，仍各消费一次。

| 输入 | 两拍 BE | 低拍 `(data, dataCheck)` | 高拍 `(data, dataCheck)` |
|---|---|---|---|
| `0x12,0` | `0xffffffff` | `(1,0xfffffffe)` | `(1 << 255,0x7fffffff)` |
| `0x02,0` | `0` | `(0,0xffffffff)` | `(0,0xffffffff)` |
| `0x02,1` | `0xffffffff` | `(1,0xfffffffe)` | `(1 << 255,0x7fffffff)` |

只用四位 opcode 会错遮 `0x12`，忽略 resp 会错遮 `0x02,1`，用屏蔽前数据计算会错清屏蔽样本的低拍 bit 0 和高拍 bit 31。偶校验和 lane 倒序在未屏蔽样本也会被固定字面量拒绝。样本在首个有效 N+ 即约束 BE、数据和校验，随后两次 F 都检查。来源为 `P-HEADER/P-DATA`，对账 `CK-DATA/DAMAGE/BEATS` 和 `SC-TXDAT-DATA`。

### MF-HINT · Q=13 的三中与四中

从空态按 `MF-FULL` 的方法直装 T0 并暂停服务，再接受 T1..T13，固定 Q=13，T0 低拍保持。四路字段按 `(valid, mshrTask, channel, txChannel)` 排列。令 H 为 `(1,1,0,4)`，Z 为 `(0,1,0,4)`。在不前进时钟、无 offer、ready=0 的同一历史中施加 `(H,H,H,Z)`、`(H,H,H,H)`、`(H,H,H,Z)`，固定 `(MSHR,SinkB)` 为 `(1,1)`、`(0,0)`、`(1,1)`。入口 ready 始终为 1，输出保持 T0 的完整有效低拍，`dbID=0`、`data=1`、`dataCheck=0xfffffffe`，无 A/F。三中阶段的无效 Z 保留命中分类位，可拒绝忽略 valid，同时检查两个门限及 ready 与提示分离。四中阶段可拒绝计四路为 4 或饱和为 3、误计发送槽和仅在上升沿更新提示。来源为 `P-PRESSURE/P-BEAT`，对账 `CK-CLASSIFY/HINTS/STALL` 和 `SC-TXDAT-CLASSIFY/HINTS` 的折返窗口。四中对照属于本地端口刻画。

### MF-RESET · 已消费低拍后的 epoch 与取消

从显式复位的 epoch 1 开始，保持 ready=0，依次接受 `MF-FULL` 的 T0..T16。给同一 T17 候选连续驱动两沿，首沿 ready=1 消费 T0 的低拍，次沿 ready=0 保持 T0 高拍。两沿都无 A，T17 保持原样。此时配对选择继续暂停一沿且保持 T17，或在两沿间断言 reset。无复位对照仍为 epoch 1、Q=16，T0 高拍保持，T0 账上仅消费 `(0,)`，没有终态，T17 无 A。复位对照使用 `MF-HINT` 的三中输入，传播后且下一沿前固定 `in_ready=1`、`out_valid=0`、两提示 `(0,0)`，逻辑状态为空、epoch=2。一次 reset-high 沿的 `A/F=0/0`，epoch 仍为 2。终态固定如下。

| 旧 UID | epoch | 消费位置 | 取消位置 | 是否撤销 | 是否有 A |
|---|---|---|---|---|---|
| T0 | 1 | `(0,)` | `(2,)` | 否 | 是 |
| T1..T16 | 1 | `()` | `(0,2)` | 否 | 是 |
| T17 | 1 | `()` | `()` | 是 | 否 |

三个终态类别都引用同一 reset-high 快照。释放后先给两个无输入服务沿，均 `A/F=0/0`，前后无有效拍。再用 UID `T-new`、原 `txnID=0xB19`、`dbID=0x817` 接受 `MF-DIRECT` 的块，复用其两拍固定答案、相位和尾窗。`T-new` 为 epoch 2、接受序号 18，完成两位置，旧终态和已消费低拍留账。可拒绝同步才清、重算或取消已消费低拍、把等待候选记成已接受取消、复位高沿重复增加 epoch、丢失旧账、按 `txnID` 合并及复位后回放。来源为 `P-RESET/P-INGRESS/P-LOAD/P-BEAT`，对账 `CK-RESET/SOURCE/BEATS` 和 `SC-TXDAT-RESET/SOURCE-CANCEL`。

## 有限行为矩阵与检查点对账

每行的历史类与适用结果用稳定场景 ID 登记。表中斜线连接可分别核对的结果或参数单元。空字段、无独立完成端口等适用性按本层接口判定。`planned` 是计划。`gap` 暂缺证据。`na` 无此义务。`out-of-domain` 有明确外部承接。

| 行为族 | 历史类与适用响应结果 | 状态与场景 ID | 检查点 |
|---|---|---|---|
| `G-TXDAT-ADMIT` | 无效入口 → 不接受 / 两个可区分的有效任务 → 原子接受及完整交付 | planned `SC-TXDAT-INGRESS` | `CK-INGRESS` |
| `G-TXDAT-ADMIT` | 满时持有第 18 offer → 首个允许沿接受 / 接受前复位撤销 | planned `SC-TXDAT-SOURCE-ACCEPT` / `SC-TXDAT-SOURCE-CANCEL` | `CK-SOURCE`、`CK-INGRESS` |
| `G-TXDAT-ADMIT` | 槽忙 Q=0 → 入队 / Q=1 或 15 的空槽 → A 与 L 并行且旧头先呈现 | planned `SC-TXDAT-CAP-BUSY-EMPTY` / `SC-TXDAT-CAP-REPLACE` | `CK-CAPACITY` |
| `G-TXDAT-ADMIT`、`G-TXDAT-SELECT` | 17 笔占用且 Q=16 → 满拒绝、装载只出及恢复接受 / 连续储存出入跨模 16 → 顺序和两半对齐 | planned `SC-TXDAT-CAP-FULL` / `SC-TXDAT-CAP-WRAP` | `CK-CAPACITY`，满等待亦属 `CK-WAIT-COVER` |
| `G-TXDAT-SELECT` | 空槽 Q=0 无 offer → 静默 / 有 offer → 空直装 / 非空有旧头（无或有新 offer）→ 装载空拍后呈现旧头 | planned `SC-TXDAT-LOAD-IDLE` / `SC-TXDAT-LOAD-DIRECT` / `SC-TXDAT-LOAD-QUEUED` | `CK-LOAD`、`CK-WAIT-COVER`，满等待引用上一行 |
| `G-TXDAT-SELECT` | 空槽 Q=0 无 offer → 已接受身份取消 | na `SC-TXDAT-LOAD-IDLE`。该前态没有已接受在途身份，真实取消见 `SC-TXDAT-RESET`。 | `CK-WAIT-COVER` |
| `G-TXDAT-DELIVER` | 连续服务，含 A 并发低/高 F → 两拍消费及装载间隙 / 低拍或高拍被阻 1 或 2 沿 → 保持后恢复 | planned `SC-TXDAT-BEATS` / `SC-TXDAT-STALL` | `CK-BEATS` / `CK-STALL` |
| `G-TXDAT-FORMAT` | 旁路及存储字段映射 / 损坏位 × 屏蔽 → 随拍编码 / 全宽屏蔽、窄别名及逐 lane → 掩码与校验 / 未读位扰动 → 等价轨迹 | planned `SC-TXDAT-HEADER` / `SC-TXDAT-DAMAGE` / `SC-TXDAT-DATA` / `SC-TXDAT-UNUSED` | `CK-HEADER` / `CK-DAMAGE` / `CK-DATA` / `CK-UNUSED` |
| `G-TXDAT-PRESSURE` | 固定历史 Q 下实时分类有效、无效及模四 → 组合提示且 DAT 隔离 / S 两阈值、槽归还和满非满 → 提示与准入独立 | planned `SC-TXDAT-CLASSIFY` / `SC-TXDAT-HINTS` | `CK-CLASSIFY` / `CK-HINTS` |
| `G-TXDAT-RECOVER` | 空闲 / 满加低拍受阻 / 积压且低拍已消费高拍受阻 → 异步隔离、取消未消费、释放后仅新身份有效 | planned `SC-TXDAT-RESET` | `CK-RESET`，满候选交叉 `CK-SOURCE` |
| `G-TXDAT-PEER` | 父层接线及角色 / 协议合法域及消费者位精度 / 父层时序、状态可达及半事务 | gap `SC-TXDAT-OPEN-BIND` / `SC-TXDAT-OPEN-DOMAIN` / `SC-TXDAT-OPEN-ENV`。缺证与关闭见开放项表。 | `CK-OPEN-BIND` / `CK-OPEN-DOMAIN` / `CK-OPEN-ENV` |
| `G-TXDAT-PEER` | 上层事务 → CHI 响应、重试、一致性、系统进度或完成确认 | out-of-domain `SC-TXDAT-PEER-RESPONSE`。由父层协议/平台承担，本层只有逐拍交付和连续提示。 | `CK-OPEN-BIND`、`CK-OPEN-ENV` |
| `G-TXDAT-EVIDENCE` | 逻辑历史 → 必需的内部物理观察 / 本地场景 → 当前真实执行、判定及覆盖 | gap `SC-TXDAT-OPEN-OBS` / `SC-TXDAT-OPEN-VERIFY`。缺证与关闭见开放项表。 | `CK-OPEN-OBS` / `CK-OPEN-VERIFY` |

### 定向样本与代表性错误

- **身份与历史。** 同一有界前史内为源任务分配不同 `(tgtID, dbID)`，低/高半写入不同的序号哨兵，例如 lane 5 和 lane 21 使用 `0x80+序号` 与 `0x40+序号`，两半其余 lane 用非对称模式。重复 `txnID` 项仍用这些独立标记区分。队列压力使用 `chiOpcode=0x03` 的本地未屏蔽对照。槽忙 Q=0 与槽空 Q=0 的同一入口压力有不同呈现时点。旧队首与新 offer 的区分输入用于 Q=1/15 下 `A/L`，以及 Q=16 满出不入。预支 ready 的模型会在满装载沿误记 A，抢选新尾的模型会在装载后给错头部和两半。回卷用同一 epoch 内先存储并排空 15 笔，再存储并排空 16 笔。每轮先占用一个发送槽，第二轮保持旧项在队内跨过预计的模 16 边界。抽象模型不做模 16 索引，跨回卷的外部行为用两轮的存储操作数及顺序来区分，指针本身归 `OPEN-OBS-01`。
- **拍与时相。** 用相同任务对照 ready 连续为 1、只暂停一沿、暂停连续两沿。低 F 后即时高拍和高 F 后的一沿装载空拍可区分组合直通、晚一沿推进、同沿错误重装和把两个 F 合为一个完成。暂停时改变有效新输入和分类，第二个暂停沿仍逐字段比较。只比较 ID 的 checker 会漏过同 ID 字节或校验漂移。用有积压的异步复位、已消费低拍和新 epoch 同 `txnID` 不同字节，区分同步才清、回放低拍、泄露高拍及旧 RAM 残留误呈现。清当下有效资格和新事务隔离有公开判据，物理复位义务留在 `OPEN-OBS-01`。
- **格式与字节。** 固定两半不同，其中低 lane 0 为 `0x01`、高 lane 31 为 `0x80`，另混入 `0x00/0xff/0x03`。取 `0x02/resp=0,1,7`、`0x07/resp=0,1,7`、`0x12/resp=0`、`0x17/resp=1`、`0x03/resp=0`。输出 opcode 相同的两组成对别名检出用低四位做屏蔽的错误。`0x02/resp≠0` 仍传数据，`0x07/resp≠0` 仍屏蔽，检出忽略或错用 resp。两半预置奇置位 lane，屏蔽前算校验会在这些位误为 0。另以未屏蔽全零、全 `0xff` 与逐位置只放一个置位字节的样本分辨 BE、偶校验、倒排、跨半和广播校验。逐位置选取下标 0..63，每次选中字节只置一位（可轮换 bit 0..7）。固定答为该拍仅该 lane 的校验位为 0，另一拍全一。边界起始 bit 为 0、248、256、504。固定 resp=1，取 `0x07/0x03 × corrupt 0/1` 验证四格，检查 `respErr=1`、单比特 poison、掩码清错字段或损坏即丢拍所造成的差异。
- **字段与实时提示。** 首部用旁路和队列各覆盖 `off[5:4]=0..3`、`off[3:0]` 不同于高位、`fwdState=0/7`、`traceTag=0/1`、ID 高位和 `chiOpcode/opcode` 反差。未读字段按单字段配对（全零对全一，`off` 只翻低四位），以已读 `traceTag` 单独翻转的阳性控制验证可见性。分类在 Q=13 单路逐路穷举 `valid,m,c,t`，`010` 区分两组，`101` 是两组正对照，`001/110` 排除只看 t 或混淆 m，命中元组的 valid 单位翻转专查有效门控。对每路未读 `channel[2,0]`、`txChannel[1:0]` 单独扰动。Q=13 覆盖四路命中子集的 16 种掩码，0/1/2/3/4 中的提示依次为 `(0,0)/(1,0)/(1,0)/(1,1)/(0,0)`，显式做三中→四中→三中。Q=14 的同组及跨组任意两中均是 SinkB=1，对照一中 SinkB=0，能检出组内 OR 合并和漏计。Q=13 的零贡献且槽忙/高 F 后空槽两次提示均低，能检出把槽计入 Q。分类变化在同一时钟沿前生效，可区分寄存提示或提示绑定 ready 的错误。
- **组合规模。** 容量边界、同沿竞争、两个暂停位置、复位取消、别名 × resp、损坏 × 屏蔽、分类表与两个阈值均定向安排。其余 64 B 字节内容、可见字段值和调度组合的大空间，后续可用受约束的 pairwise 或固定种子补样。抽样保留实际前态、输入、比较范围和 seed，所得证据限于到达的实例。随机样本不替代定向交叉、逐拍时相或未证合法域。若新增编码、消费者读者或时序历史，登记对应未分类项、适用结果及收敛动作后同步矩阵。已知待分类项是未补证的父层编码、缺字段和系统历史，归开放项表。

## 五项 OPEN 的执行交接

| 需求 / 场景 | 缺证与影响 | 关闭条件和承接方 |
|---|---|---|
| `OPEN-BIND-01` / `SC-TXDAT-OPEN-BIND` | 缺同 commit、`DefaultConfig` 父 RTL、层次、连接和外部闭包收据。阻塞同版本实际生产/消费绑定。历史 `public-e716c7658` 路径仅供索引。 | 集成/交付负责人补原件，核对 TXDAT 实例、任务源、四路状态源、DAT/提示读者及 clock/reset，记录版本关联和差异。 |
| `OPEN-DOMAIN-01` / `SC-TXDAT-OPEN-DOMAIN` | 缺独立 CHI 版本与合法 opcode/resp/损坏合同、ID/offset 单位与对齐、`chiOpcode[6:4]` 等裁剪、零扩展、`denied` 和其余缺字段精度或补齐路径，以及错误、poison、校验粒度。阻塞协议域及所需位正确性。 | 协议、设计与消费方提供条款及当前实际读者，核准合法正反例和有效采样，逐项确认承接或补齐。冲突保留双方源证据，获支持后才升格。 |
| `OPEN-ENV-01` / `SC-TXDAT-OPEN-ENV` | 缺源端保持、四路编码和并发可达、提示采纳、ready 服务、复位/CDC 与已消费半事务处置合同。阻塞系统可达性、进度、提示效果及半事务签核。 | 父层/平台负责人提供同版本赋值、调度及复位时序，核对生产、采纳、服务前提和半事务终态，补适用父层轨迹或等效证明。 |
| `OPEN-OBS-01` / `SC-TXDAT-OPEN-OBS` | 缺内部资源、三 FIFO 指针、精确 Q、L、写使能、空直装不推进及 RAM 残值的直接证据。顶层历史只能支持选定后果。 | 设计/验证负责人先确定必需物理义务，审批同版本结构/属性证明或 bind，关联三 FIFO 的出入、指针和 RAM `W0_en`，区分沿前写使能、沿后逻辑状态与物理残值。 |
| `OPEN-VERIFY-01` / `SC-TXDAT-OPEN-VERIFY` | 缺真环境、原生构建/smoke、实际定向和完整回归、逐检查比较及覆盖。此时没有硬件执行判定。 | 验证负责人接通登记环境，取得当前签名全量和适用定向回执，逐场景核对实际采样、比较、终态、覆盖和失败归因。综合/formal 按各自实际证据记录。 |

## 后续一致性自检与覆盖退出

- 后续在 `tests` 中实现规格对账自检，从同一设计块、验证块、逐行映射和 pytest collection 读取 ID。查找重复/未知 ID、遗漏的 8 族、17 要求、19 点关联，以及矩阵中无 disposition、无场景、无适用结果或缺少 reason 的单元。核对 active 与 planned、deferred 与 gap、外部承接与 out-of-domain 的对应。`na` 作为该历史的非适用结果单元可与 active 的 planned 单元共用场景 ID，无用例执行义务。场景实例和关键交叉逐个挂载 `@pytest.mark.scenario(...)` 并核对实际 nodeid。共享历史只有分别采集并判定各场景义务时才可共享节点。
- 环境及模型自检用冻结固定答案、配对正反刺激和错误算法验证首错。例如对于 `0x12/resp=0` 加奇置位字节，窄位错误 oracle 给出 BE=0，固定表及字节性质均要求 BE 全一且原数据保留。以满装载沿预支 ready、输出 lane 倒排、忽略 valid、错误包含槽、屏蔽前校验、无复位 epoch 和字段漂移等注入验证同一比较路径能拒绝差异。翻转单字段检验采样可见与比较路径。自检只证明设施及规格对账。
- 覆盖组、点及定向交叉绑定各场景的实际相关事件和已比较字段。分别记录 reached、checked、oracle 版本与适用域、逐身份 completion 和原生覆盖。交叉示例为 `Q × A/L`、`拍位置 × 暂停长度 × 同沿活动`、`复位前史 × 未接受/已接受/首拍已消费终态`、`opcode/resp 分区 × 掩码结果`、`corrupt × mask`、`lane × 拍位置`、`路组 × valid × 门限/模四`。空等、装载空拍、满等待分别用参考历史与实测控制分箱。超时、前置断言挡住检查或无独立适用依据的项分别登记原因。实际判定附同轮签名 run、精确 nodeid、实际 seed 及比较和终态定位。缺采集、未到达、未比较、设施错误、用例缺口及待确认域分别报告。
- 保留操作员恢复的原生 line ≥99%、branch ≥99%、toggle ≥90%，每个正权重功能 group、point、cross 均须 100%。原生分母取当前实际构建计数器，逐项处理零点与可达依据。保持必验场景和缺口审阅，范围或目标变更按原审批。已签发回执、输入及失败证据按原路径引用，实际运行判定只从后续回执取得。政策来源为 `COVERAGE-POLICY.json` 和 `TASK-SUPERSESSION.json`。

```yaml
kind: verification
dut: txdat
behavior_matrix:
  - {scenario: SC-TXDAT-INGRESS, outcome: 无效入口暂不接收与有效整笔接受交付, status: planned}
  - {scenario: SC-TXDAT-SOURCE-ACCEPT, outcome: 满等待同一候选在首个机会接受, status: planned}
  - {scenario: SC-TXDAT-SOURCE-CANCEL, outcome: 满等待的未接受候选被复位撤销, status: planned}
  - {scenario: SC-TXDAT-CAP-BUSY-EMPTY, outcome: 槽忙且 Q=0 时入队保存且不覆盖, status: planned}
  - {scenario: SC-TXDAT-CAP-REPLACE, outcome: Q=1 或 15 时同沿接受与装载且旧头优先, status: planned}
  - {scenario: SC-TXDAT-CAP-FULL, outcome: Q=16 时拒绝且满装载沿只出及下一沿接受, status: planned}
  - {scenario: SC-TXDAT-CAP-WRAP, outcome: 跨回卷再用存储位置仍有序对齐, status: planned}
  - {scenario: SC-TXDAT-LOAD-IDLE, outcome: 无候选时不装载，出端静默, status: planned}
  - {scenario: SC-TXDAT-LOAD-IDLE, outcome: 无候选且无已有义务时取消已接受项, status: na, reason: 该历史没有已接受的在途事务，真实取消见 SC-TXDAT-RESET}
  - {scenario: SC-TXDAT-LOAD-DIRECT, outcome: 空直装且最早沿后呈现，独立于 ready, status: planned}
  - {scenario: SC-TXDAT-LOAD-QUEUED, outcome: 装载空拍后呈现存储旧头，独立于 ready 和新 offer, status: planned}
  - {scenario: SC-TXDAT-BEATS, outcome: 两拍连续服务及同沿独立接收，按接受顺序完成, status: planned}
  - {scenario: SC-TXDAT-STALL, outcome: 低和高拍有界暂停时整拍保持，放行后推进, status: planned}
  - {scenario: SC-TXDAT-HEADER, outcome: 旁路和队列均有正确可见字段，窄别名同输出 opcode, status: planned}
  - {scenario: SC-TXDAT-DAMAGE, outcome: 正常和损坏编码在屏蔽和未屏蔽两种情况下均随两拍输出, status: planned}
  - {scenario: SC-TXDAT-DATA, outcome: 全宽屏蔽或未屏蔽输出及按半块逐 lane 校验, status: planned}
  - {scenario: SC-TXDAT-UNUSED, outcome: 未读位不同的等价历史公开结果相同, status: planned}
  - {scenario: SC-TXDAT-CLASSIFY, outcome: 组合分类与模四改变提示但保持在途 DAT, status: planned}
  - {scenario: SC-TXDAT-HINTS, outcome: 两阈值跨越与发送槽排除，本地准入独立, status: planned}
  - {scenario: SC-TXDAT-RESET, outcome: 三种前史的异步失效、取消和新身份交付, status: planned}
  - {scenario: SC-TXDAT-OPEN-BIND, outcome: 同版本父层绑定与闭包追溯, status: gap, reason: 缺同版父 RTL 与收据，集成交付负责人提供并核对路径和连接}
  - {scenario: SC-TXDAT-OPEN-DOMAIN, outcome: 协议合法域与消费者字段精度, status: gap, reason: 缺独立协议条款和真实消费者合同，协议及设计负责人确认角色和合法正反例}
  - {scenario: SC-TXDAT-OPEN-ENV, outcome: 生产可达性、服务、复位及半事务系统轨迹, status: gap, reason: 缺同版调度及平台约束，父层与平台负责人补合同和轨迹}
  - {scenario: SC-TXDAT-OPEN-OBS, outcome: 内部物理占用、读写和复位事件证明, status: gap, reason: 顶层无必要内观口，设计验证负责人确认必要范围并审批结构或属性证据}
  - {scenario: SC-TXDAT-OPEN-VERIFY, outcome: 真实节点执行、判定和覆盖证据, status: gap, reason: 缺当前构建和执行回执，验证负责人实施并逐场景复核}
  - {scenario: SC-TXDAT-PEER-RESPONSE, outcome: 系统响应或重试、一致性与最终完成, status: out-of-domain, reason: TXDAT 接口只逐拍交付 DAT 及给出提示，系统终态归父层协议及平台负责人}
scenarios:
  - id: SC-TXDAT-INGRESS
    requirement: R-TXDAT-INGRESS
    status: active
    stimulus: 上游任务源从复位空态在 io_in_valid=0 的两个沿前改变 io_in_bits_task_* 和 512 位 io_in_bits_data_data，随后连续两沿呈现同 txnID 但独立哨兵的两笔，DAT 消费者保持 io_out_ready=1，记录 N−/N+。
    expected: 无效的两沿均无 A/F 且 valid 低。随后每沿一次 A，第一笔沿后呈现低拍，第二笔沿并发第一笔的低拍 F；按接受序号完整比较两笔各自首部与不同半块。无效输入禁止产生身份或残余有效拍。
    oracle: O-FIFO 与 O-FMT 的已知位本地刻画，CK-INGRESS。入口 actual 快照按接受序号冻结。
    completion: 两个实际 A 与四个已比较 F 对账，两个静默服务沿，共用排空界适用。
  - id: SC-TXDAT-SOURCE-ACCEPT
    requirement: R-TXDAT-INGRESS
    status: active
    stimulus: 上游任务源在槽忙加 Q=16 之后将第 18 笔放在 io_in_valid、io_in_bits_task_*、io_in_bits_data_data 上，DAT 消费者令 io_out_ready=0 再采两个沿，随后持续放行，至接受沿始终呈现原候选。
    expected: 两个暂停沿到接受前的 N− 每项候选位均等于首次满等待快照，且所有满沿 A=0。若 H 消费原槽高拍，H+1 装载且 A=F=0，沿后 ready 恢复。H+2 的 A 仅增加该候选一次，最终排在先前 17 项之后。全部有效拍按整拍映射核对。
    oracle: CK-SOURCE 本地 harness 保持前提与 O-FIFO/O-FMT。候选保持违例与 DUT 资格或服务违例分别诊断。
    completion: H 是放行的第二沿，H+2 是第四沿。完成首个允许沿的实际 A、候选两个 F 与全账排空。等待期更换 payload 或撤 valid 的设施负对照须指出首个违规沿。
  - id: SC-TXDAT-SOURCE-CANCEL
    requirement: R-TXDAT-INGRESS
    status: active
    stimulus: 槽忙加 Q=16，DAT 消费者保持 io_out_ready=0。任务源在 io_in_valid 和整笔入口载荷维持第 18 候选至少两个受阻沿。平台在仍满且接受前、两上升沿之间断言 reset。任务源只在复位撤销该 offer，释放后送具有不同标记的新 offer。
    expected: 满等待的实际入口位稳定且无 A，撤销只结候选账。复位稳定时 valid=0、ready=1、两提示为零。原 17 笔取消未消费拍。释放的静默窗口无任何旧输出，之后只接受并交付新任务的两个独立期望拍。禁止自动补发、产生候选 F 或取消应答。
    oracle: CK-SOURCE 和 O-RST/O-FIFO/O-FMT 的本地合用，不证明父层撤销规则。
    completion: 沿间检查复位传播，保持高一个上升沿，释放后先观察两个空服务沿。新 offer 首个空沿 A，两连续服务沿 F，余账全清并采静默尾窗。
  - id: SC-TXDAT-CAP-BUSY-EMPTY
    requirement: R-TXDAT-CAPACITY
    status: active
    stimulus: 任务源从空态经 io_in_valid 和入口任务/数据装载 T0，DAT 消费者保持 io_out_ready=0。在槽忙 Q=0 时下一沿送不同头部和半块的 T1，采入口 ready 和出端沿前后完整有效拍，随后持续服务。
    expected: T1 当沿 A=1、F=0、Q 从 0 到 1，仍呈现 T0 低拍。T0 的低高 F 先完成，随后装载空拍，无新 A 的 L 沿后才见 T1 低拍。禁止 T1 直通覆盖或半块错配。槽空 Q=0 对照见 SC-TXDAT-LOAD-DIRECT。
    oracle: O-FIFO 与 O-FMT，CK-CAPACITY 的公开历史刻画。
    completion: T1 提供后的首个沿接受，放行后五个沿内按顺序结清两个 UID，另采两个静默沿。
  - id: SC-TXDAT-CAP-REPLACE
    requirement: R-TXDAT-CAPACITY
    status: active
    stimulus: 分别以任务源在 io_in_* 先直装 T0 再积压 1 或 15 笔，DAT 消费者通过 io_out_ready 放行 T0 两拍。紧接高拍 F 的下一装载沿呈现不同头部和半块的新尾；分别在沿前后采样并持续服务。
    expected: 两种参考 Q 的装载沿前 ready=1、valid=0，A=L=1 且 F=0，沿后仍 ready=1，旧头低拍有效，参考 Q 不变。其余旧项先于新尾交付。禁止当沿消费、误满或选择新尾。
    oracle: O-FIFO 由经比较的握手历史定位旧队首，O-FMT 核两半与头部。CK-CAPACITY。
    completion: 指定 L 沿实测 A，所有接受项在共用界内各有两个比较成功的 F，两个静默沿。
  - id: SC-TXDAT-CAP-FULL
    requirement: R-TXDAT-CAPACITY
    status: active
    stimulus: DAT 消费者以 io_out_ready=0 建前史，任务源在 io_in_* 一笔直装加十六笔入队后持续呈现第 18 候选。满等两个沿后将 io_out_ready 拉高并连续服务。入口控制方与 DAT 消费者采 N−/N+ 的满等待和释放窗口。
    expected: 前 17 笔每沿一次 A，此后 ready=0，即使初拉高出端 ready 仍拒绝。H 为首笔高拍 F 沿，H+1 沿前满，A=F=0，沿后 ready=1 且旧头低拍有效，推断 Q=15。H+2 接受原候选同时消费旧头低拍，参考 Q 回 16。最终所有 18 笔各两拍按序，禁止提前接受或丢拍。
    oracle: O-FIFO/O-FMT 加满阈值定值，CK-CAPACITY。满等待窗口也提供 CK-WAIT-COVER 的比较。
    completion: 从放行第四沿已对账第 18 笔实际 A，最终 18 个完成身份和 36 个已比较 F，按共用界和静默尾窗检查。
  - id: SC-TXDAT-CAP-WRAP
    requirement: R-TXDAT-CAPACITY
    status: active
    stimulus: 同一 reset epoch 两轮。各轮任务源在 io_in_* 先装满发送槽，再在 io_out_ready=0 时分别存 15 与 16 笔，后令 io_in_valid=0、io_out_ready=1 排空。跨轮身份和两半哨兵不重复，采整段沿前沿后结果。
    expected: 第一轮 Q 到 15 时入口 ready 高，第二轮到 16 时低。31 次存储入队和 31 次存储装载的外部后果仍是接受顺序的完整两拍，无旧槽重读、头部与数据错邻或生效时点变化。
    oracle: O-FIFO/O-FMT 的序号队列，CK-CAPACITY。存储操作由历史判定，物理指针归 OPEN-OBS-01。
    completion: 两轮分别按 U=16、17 的 3U 排空界和静默尾窗。共 33 个实际 A 与 66 个成功比较的 F，对账跨轮且不中途复位。
  - id: SC-TXDAT-LOAD-IDLE
    requirement: R-TXDAT-LOAD
    status: active
    stimulus: 平台复位释放后槽空 Q=0，任务源在 io_in_valid=0 时可改变 io_in_bits_task_* 和 512 位数据。DAT 消费者分别保持 io_out_ready=1 和 0 各两沿，于 N−/N+ 采控制。
    expected: ready=1、valid=0，两提示为零，全程无 A/F，无候选即不装载。无效 payload 无比较义务。禁止因出端放行或入口位活动制造有效拍。
    oracle: O-FIFO 的空历史与 O-HINT 的零状态，CK-LOAD 和 CK-WAIT-COVER。
    completion: 四沿均无事件，尾部再给两个无输入服务沿且无欠账。
  - id: SC-TXDAT-LOAD-DIRECT
    requirement: R-TXDAT-LOAD
    status: active
    stimulus: 空槽 Q=0，任务源在 io_in_* 提供一个非零整笔，DAT 消费者取 io_out_ready=0 或 1 的配对 N 沿，在 N−/N+ 观察之后提供两连续服务沿。
    expected: N− ready=1、valid=0，实际 A=1、F=0，N+ 即出现该 UID 低拍、Q 逻辑仍为 0。下一沿最早消费低拍，再下一沿消费高拍，之后无额外 valid。禁止直通消费、延迟装载或依 ready 才呈现。
    oracle: O-FIFO/O-FMT 的接受历史和相位表，CK-LOAD。物理旁路不推进留 OPEN-OBS-01。
    completion: 每实例一个 A，紧接 N 的两个服务沿两次 F，退回空态后两个静默沿。
  - id: SC-TXDAT-LOAD-QUEUED
    requirement: R-TXDAT-LOAD
    status: active
    stimulus: 槽忙时任务源在 io_in_* 构造 Q=1，另取 Q=15 且提示置位的配对变体。消费者在 io_out_ready 上给两次服务令当前高拍在 H 消费。H+1 按新 offer 有或无与 io_out_ready=0/1 做定向交叉，新 offer 与旧头的任务和半块不同。
    expected: H 后槽空。H+1 沿前 valid=0、ready=1，F=0。参考装载旧头，与 ready 和提示无关。沿后旧头低拍有效，有新 offer 则当沿 A 且作新尾，无则不接受。无在 H 同沿抢装、直通、误选新尾或丢旧头。
    oracle: O-FIFO/O-FMT/O-HINT，CK-LOAD、CK-WAIT-COVER。装载只由外部历史推断。
    completion: H+1 按规定出现装载空拍与沿后整拍，H+2 起连续服务结清已有账，按 3U 上界并采静默尾窗。
  - id: SC-TXDAT-BEATS
    requirement: R-TXDAT-BEAT
    status: active
    stimulus: 槽空时上游任务源在 io_in_* 接受 T0。消费者持续 io_out_ready=1。分别在 T0 的低拍 F 沿与高拍 F 沿从 io_in_* 送可辨 T1、T2，记录同沿两通道 N−/N+。
    expected: 低 F 比 T0 的低半与 dataID=0，沿后立即高拍编号 2。高 F 比 T0 高半，沿后 valid 低。低和高 F 两沿的 A 分属 T1 与 T2，不覆盖当前拍。新身份之间有装载空拍，按接受顺序各两个完整 F，无交错、重复或超出两拍的事务完成事件。
    oracle: O-FIFO/O-FMT，CK-BEATS。按实际握手推进账本且期望位置独立预测。
    completion: 第一次装载后两沿先结 T0，T1/T2 各至多三个服务沿完成，总计三个 A、六个 F，外加静默尾窗。
  - id: SC-TXDAT-STALL
    requirement: R-TXDAT-STALL
    status: active
    stimulus: 任务源经 io_in_* 装载有互异两个半块的任务。消费者经 io_out_ready 按拍位置分别取零、一、连续两沿暂停。高拍暂停从实际低 F 后立即开始。暂停中变更 io_pipeStatusVec_*，并在尚可接收时通过入口送相异后项。另取已构造 Q=13 的高拍暂停变体，用一路 valid 翻转实际 MSHR 提示。沿前后、组合稳定点与释放沿前均采全拍。
    expected: 暂停沿 valid=1、F=0，全部 15 项等于当前接受身份及当前拍位置的整拍 expected；低 F 后冻结的是高拍。新任务 A 与分类提示变化独立，均不得污染受阻拍或推进位置。放行时先消费被暂停的拍，无重放或额外事件。
    oracle: O-FIFO 加 O-FMT，O-HINT 单独比提示。CK-STALL。
    completion: 逐个规定暂停沿都检查，首个允许沿发生当前 F，再按连续服务界排空且静默两个沿。
  - id: SC-TXDAT-HEADER
    requirement: R-TXDAT-HEADER
    status: active
    stimulus: 任务源经 io_in_bits_task_* 与 io_in_bits_data_data 送字段表的定向样本，分别空直装与槽忙排队；比较 off 高位四值、不同低位、fwdState=0/7、traceTag=0/1 和高位 ID，加入同低四位的两组 opcode 对照，消费者在 io_out_ready 服务后的 N− 和呈现 N+ 采 io_out_bits_*。
    expected: 两拍均按整拍表核对六项直传、opcode 低四位、ccID 高二位和 dataSource 零扩展，以及其余输出和阶段，两组别名各具有相同输出 opcode 但按 O-FMT 得到不同 BE 与数据。禁止串用等待任务头部、把 stage 当 off 或误选普通任务 opcode。
    oracle: O-FMT 与 O-FIFO，CK-HEADER，别名对照只具本地位级资格。
    completion: 每样本两次成功比较的 F，辅助占槽事务也正常结清，然后按共用界和尾窗检查。
  - id: SC-TXDAT-DAMAGE
    requirement: R-TXDAT-DAMAGE
    status: active
    stimulus: 从空态由任务源在 io_in_bits_task_corrupt 送 0 或 1，交叉 io_in_bits_task_chiOpcode=0x07 或 0x03，固定 io_in_bits_task_resp=1，入口整块两半有异。DAT 消费者经 io_out_ready 连续服务并在呈现、F 沿前采整拍。
    expected: 每格两拍均逐字段比较，resp 保持 1，respErr 为 0/2、poison 为 0/15。0x07 的 BE 与 data 为零、校验为全一，0x03 保留数据及逐 lane 校验。损坏禁止触发本地取消、重试、丢拍、附加响应或更改 resp。
    oracle: O-FMT 的双值及屏蔽表与 O-FIFO，CK-DAMAGE。独立协议损坏粒度仍开放。
    completion: 四格各一个实际 A 及两连续服务沿的两个已比较 F，另核静默尾窗。
  - id: SC-TXDAT-DATA
    requirement: R-TXDAT-DATA
    status: active
    stimulus: 任务源用 io_in_bits_task_chiOpcode、io_in_bits_task_resp 和 io_in_bits_data_data 呈现定向样本节的 opcode/resp、混合字节、全零/全一及 64 个单 lane 实例。空直装及存储路径配对至少两组别名，DAT 消费者经 io_out_ready 服务，沿前后采完整有效拍。
    expected: 七位屏蔽表命中时 BE=0、输出本拍零字节、校验全一。未命中则 BE 全一，输出所属半块及逐字节奇校验。单 lane 实例在目标拍只翻对应校验位，另一拍全一。两组同窄 opcode 的 BE 可区分。保持整拍其余映射和正常两次 F，不因数据全零或屏蔽缩拍，不跨半索引或反转 lane。
    oracle: CK-DATA 与 O-FMT 的全宽查表、64 字节索引和固定单 lane 预期，配合实际奇数性质检查和 O-FIFO。
    completion: 每样本两拍都采齐 32 个校验位、BE、256 位 data 与其余字段并在实际 F 比较，队列辅助任务按界结清并采静默尾窗。
  - id: SC-TXDAT-UNUSED
    requirement: R-TXDAT-UNUSED
    status: active
    stimulus: 配对执行同一复位、状态源、服务与输入计划。任务源经 io_in_bits_task_* 每次只改变设计清单中一个未留存字段或 off 低四位，保持 io_in_bits_data_data 与其余字段。分别走空直装、槽忙存储，另做只翻已读 traceTag 的阳性对照。采对应 N−/N+ 和提示稳定点。
    expected: 每对按接受序号对齐，A/F、装载空拍、ready/valid、两提示和所有有效 DAT 字段均等价，并独立通过 O-FIFO/O-FMT。阳性控制仅改变目标 UID 两拍的 traceTag，仍按原时间交付。禁止任务 opcode、denied 或任务 mshrTask 污染本地输出或分类。
    oracle: O-PAIR/O-FIFO/O-FMT/O-HINT，CK-UNUSED，限本地读者与所选历史。
    completion: 88 个未留存字段及 off 低位各有配对记录和规定的有效比较，每对和阳性控制均结清所有身份并采静默尾窗。
  - id: SC-TXDAT-CLASSIFY
    requirement: R-TXDAT-CLASSIFY
    status: active
    stimulus: 任务源建发送槽忙及 Q=13 或 14 后令 io_in_valid=0，消费者维持 io_out_ready=0。四路状态源在 io_pipeStatusVec_* 逐路送真值表、单独翻 valid 和未读位，并送定向样本节的命中组合。入口控制方在每次组合传播稳定且下一沿前采两个提示，消费者同点采有效整拍。
    expected: 单路匹配或无贡献按 O-HINT 在固定 Q 下给出提示，Q=13 的三中到四中再三中产生 (1,1) 到 (0,0) 再 (1,1)，Q=14 的两中不论同组或跨组均为 (1,1)。ready 保持高，valid 及 15 项出端字段不变，且无 A/F。禁止锁存状态、无效路贡献和分类渗入 DAT。
    oracle: O-HINT 真值表、固定提示向量及 O-FIFO/O-FMT 的接受拍。CK-CLASSIFY。内部贡献与生产可达性未直接证明。
    completion: 有限的逐路表、掩码和成对样本均取得下一沿前的比较记录，随后连续放行在 3U 界内结清，采静默尾窗。
  - id: SC-TXDAT-HINTS
    requirement: R-TXDAT-HINTS
    status: active
    stimulus: 任务源从已复位历史构造 Q=0/13/14/15/16。状态源在 io_pipeStatusVec_* 送零贡献及阈值变化，入口控制方在下一沿前采两提示与 io_in_ready。DAT 消费者用 io_out_ready 分别保持、放行，取 Q=13 零贡献下高 F 沿前后；分别在 Q=13 三路命中与 Q=16 零贡献时由任务源呈现有效 offer。两组沿前提示均为 (1,1)，保持相同的出端 ready 对照本地准入。
    expected: 零贡献取 (0,0)/(0,0)/(1,0)/(1,0)/(1,1)，Q=16 加三中仍为 (1,1)。Q=13 的四个 S=13/14/15/16 依次取 (0,0)/(1,0)/(1,0)/(1,1)。Q=0 空槽和仅占槽同提示和 ready，高 F 归还槽前后 Q=13 零贡献仍均低。Q<16 提示高仍准入，Q=16 拒绝直至规定释放沿后。禁止提示门控 A/F 或产生确认、credit 事件。
    oracle: O-HINT 固定区间和 O-FIFO/O-FMT，CK-HINTS。提示采纳归父层。
    completion: 完成固定 Q 的组合电平对照，非满 offer 一沿接受、满 offer 按 SC-TXDAT-CAP-FULL 有界接受，所有 DAT 比较并结清，另采静默尾窗。
  - id: SC-TXDAT-RESET
    requirement: R-TXDAT-RESET
    status: active
    stimulus: 平台在两个 clock 上升沿之间断言 reset。前态分别为空闲、Q=16 且低拍受阻与第 18 offer 等待、Q>0 且低 F 后高拍受阻。至少一例由状态源在 io_pipeStatusVec_* 保持非零贡献。消费者采断言后下一沿前及 reset 高沿的公开控制。释放前任务源撤销旧候选，释放后先空闲再从 io_in_* 送同可见 txnID 而标记不同的新任务。
    expected: 传播稳定后 valid=0、ready=1、两提示为零，reset 高沿无 A/F 入账。无效首部和 RAM 内容无比较义务。满变体撤销未接受 offer，接受项只取消未消费拍，首拍已消费的历史原样保留。释放时无重放、应答或幽灵拍，新 offer 只能按新 epoch 从空路径装载并交付两个正确拍。
    oracle: O-RST 的定值及 epoch 账本、O-FIFO/O-FMT/O-HINT，CK-RESET。限本地逻辑隔离。
    completion: 断言后的第一检查在下一沿前完成，复位跨一个上升沿。释放后给两个无入口服务沿，新笔在首个空入口沿 A、紧接两连续服务沿 F，终态分消费、取消及撤 offer 对账且有静默尾窗。
  - id: SC-TXDAT-OPEN-BIND
    requirement: OPEN-BIND-01
    status: deferred
    reason: 缺同版本父 RTL、实例及外部闭包收据，当前只能绑定本地顶层。集成与交付负责人承接。
    stimulus: 取得同 commit 和 DefaultConfig 的父层资料，再追踪实际任务源、DAT 和提示消费者、状态源及平台端口。
    expected: 待补同版实例路径及逐连接证据，历史实例不可作当前绑定。
    oracle: 待同版生成层次与原始闭包收据，CK-OPEN-BIND。
    completion: 集成交付负责人逐项对账并保存同版引用和差异。
  - id: SC-TXDAT-OPEN-DOMAIN
    requirement: OPEN-DOMAIN-01
    status: deferred
    reason: 缺版本化 CHI 合同和实际读者，阻塞生产合法性与精度签核。协议、设计和消费方承接。
    stimulus: 取得条款与同版实际读者后，为输入 opcode、resp、损坏、ID 和 offset 构造获认可的有效正反例。
    expected: 待确认合法组合、应观察位、缺字段承接、对齐以及错误、校验和 poison 粒度。现有本地别名和逐位压力仅供刻画。
    oracle: 待独立适用协议和消费者合同，CK-OPEN-DOMAIN。
    completion: 核准适用前态和正反例，核对消费者所需位与实际读者及采样，保存双方证据和冲突。
  - id: SC-TXDAT-OPEN-ENV
    requirement: OPEN-ENV-01
    status: deferred
    reason: 缺父层源保持、提示采纳、四路可达、服务、复位和半事务合同。父层和平台负责人承接，系统进度及半事务签核待补。
    stimulus: 待同版本生产和消费赋值、平台时序及调度约束，核对四路组合、被阻 offer 和已消费低拍后的复位历史。
    expected: 待同版本来源定义可达状态、服务窗口和半事务终态。代驱合同只限定本地试验。
    oracle: 待父层与平台合同和轨迹，CK-OPEN-ENV。
    completion: 提交生产、采纳、服务与复位闭合所需的适用轨迹或等效证明。
  - id: SC-TXDAT-OPEN-OBS
    requirement: OPEN-OBS-01
    status: deferred
    reason: 公开端口缺必要物理读数，直接签核受限。设计与验证负责人确认必要范围和获批观测路径。
    stimulus: 对空直装、满装载、并发、跨回卷及复位历史，待批的同版属性或 bind 核查三 FIFO、指针及 W0_en 的沿前后事件。
    expected: 物理写、精确 Q 与 L、指针和 RAM 残值按独立结构或属性证据接受审查。公共轨迹提供逻辑层后果。
    oracle: CK-OPEN-OBS 与待批的同基线直接证据。
    completion: 关联源码读写者、沿前控制和沿后状态，保留物理断言及执行证据，或记录各物理项的获准承接。
  - id: SC-TXDAT-OPEN-VERIFY
    requirement: OPEN-VERIFY-01
    status: deferred
    reason: 缺当前登记环境、真实构建和执行工件，所有执行判定待回执。验证负责人承接。
    stimulus: 后续在登记原生 DUT 对所有适用场景驱动真实端口，采同轮实际握手、比较、终态与覆盖。
    expected: 当前只定义比对和签核义务。按后续签名回执保存真实运行、覆盖、设施问题及失败证据。
    oracle: CK-OPEN-VERIFY、覆盖策略和各实际执行场景的适用判据。
    completion: 当前构建、smoke、定向与完整回归逐场景对账，复核功能与原生覆盖、失败和任何未执行义务。
  - id: SC-TXDAT-PEER-RESPONSE
    requirement: OPEN-ENV-01
    status: out-of-domain
    reason: TXDAT 只交付 DAT 拍与连续提示，系统协议响应、重试、一致性、进度及独立完成由父层协议和平台验证承接。
    stimulus: 父层生产和消费完整系统事务，应依其合同建立场景；本层消费者只在实际 DAT F 沿取拍。
    expected: 系统最终响应及半事务处置由父层定义。本层关联场景描述可观察 DAT 拍和提示。
    oracle: 设计规格责任边界及 CK-OPEN-BIND/CK-OPEN-ENV，外部系统判据待父层提供。
    completion: 由父层协议与平台负责人建立独立系统验收，保留承接，禁止计入本地执行或覆盖。
```


## 2026-11-16 骨架记录（历史）

# TXDAT — Verification spec

状态：草稿，尚未实现验证。

## 范围与假设

TODO

## 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|

## 完成条件与缺口

TODO
## 接入状态（2026-11-16）

`l2/txdat` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。
