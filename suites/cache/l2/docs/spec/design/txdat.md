
# TXDAT 设计规格与验证范围

## 本轮对象与版本

- 本轮 DUT 为 XiangShan `l2/txdat`，工程 DUT 键和 testbench 为 `txdat`，实际 RTL top 为 `TXDAT`。
- 基线为香山公开主线 `public-9b0eeb0a5`、`DefaultConfig`，完整 commit 为 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，来源为 `baseline.json`。
- 本轮输入是五文件 RTL 闭包。`UTProject(action="inspect")` 返回的资料列表为空，`document_mode=derive`；当前没有独立设计、协议或消费者规格，因此由 RTL 直接观察到的行为只能标为 `inferred`，不能冒充 `confirmed`。
- `baseline.json` 记录 `prior_task=task-000082` 和 `prior_verdict=INCOMPLETE`。`previous_project` 仅是只读历史交付参考，其规格、110 个历史 PASS、收据和结论均无本轮验收信用。
- 当前 RTL 的生成头均为 `CIRCT firtool-1.162.0-param`。`previous_project/docs/spec/design/txdat.md` 记录的历史快照来自 `public-292ba8ef6 / DefaultConfig`，生成头为 `firtool-1.149.0`，`TXDAT.sv` 为 532 行、闭包总计 1080 行。本轮 `TXDAT.sv` 为 526 行、闭包总计 1074 行，其他四文件行数相同。历史工作区没有旧 RTL 字节快照，因此当前阶段只能登记版本、行数和文档差异，不能在本地完成逐字节 delta；后续必须按当前 RTL 重新构建、映射节点并复验受影响行为，不能沿用旧收据或旧包判定本轮通过。

## 输入盘点与构建映射

`ut_project/results/input_inventory.json` 由 `UTProject(action="inspect")` 与 `UTProject(action="scaffold")` 生成。盘点结果与当前文件 SHA-256 逐一一致：

| 角色 | 工作区路径 | 物理行数 | SHA-256 | 当前实例/职责 |
|---|---|---:|---|---|
| `source_file` | `inputs/rtl/TXDAT.sv` | 526 | `e65a342659b61723ec722e97dd13be631f985ff26f3361e9a94c057f039b1b01` | top `TXDAT`，实例化任务队列和两个数据队列，维护发送槽、输出格式和两路提示 |
| `filelist[0]` | `inputs/rtl/Queue16_DSBeat.sv` | 116 | `e0e38aed9fb42a488edf6131f056657b9fc6b3cc437e1f8781a6027e7d07c5bd` | `queueData0`、`queueData1` 各一个深度 16 的 256 位数据队列 |
| `filelist[1]` | `inputs/rtl/Queue16_TaskBundle.sv` | 248 | `d121e3167da68c5c3c947c95cffae5666b1e9e4fcb9b8b82bb385a3a8bf6c7ea` | `queue` 深度 16 的任务字段队列，仅保存输出实际使用的 67 位 |
| `filelist[2]` | `inputs/rtl/ram_16x256.sv` | 92 | `c4f3278910dfffe0464390eaf28cb943aa6a19da72ff98c05394582df2e95750` | 两个 16x256 数据存储 |
| `filelist[3]` | `inputs/rtl/ram_16x67.sv` | 92 | `07f2ddec4a482e6c80825174ea4bf53531b62f8b0ddabe25f04740846d396dd7` | 一个 16x67 任务存储 |

五个文件共 1074 个物理行，没有 `` `include ``、`parameter` 或 `localparam` 声明。顶层没有可覆盖参数，深度 16、一个发送槽、任务 67 位和数据 256+256 位均为当前源码固定结构。`ucagent-ut.yaml` 已登记当前构建配方：top 为 `TXDAT`、`timing=false`、`jobs=2`、`build_timeout=14400`、无宏与 include 目录；本阶段未执行构建，后续由受管 `BuildToffeeDUT` 取得当前基线原生包和构建身份。

## DUT 接口与结构边界

`TXDAT.sv:46-185` 声明 138 个扁平端口，其中 119 个输入、19 个输出。端口组和本层可见关系如下：

| 接口组 | 方向与宽度概况 | 本层可见作用 |
|---|---|---|
| 时钟复位 | `clock`、`reset` 输入 | 同步上升沿与高有效异步复位 |
| 任务入口 | `io_in_valid` 输入、`io_in_ready` 输出，以及 `io_in_bits_task_*` 多字段 | 每沿最多接受一笔任务；任务字段中的多数仅参与入口形状或未被导出路径读取 |
| 同批数据 | `io_in_bits_data_data[511:0]` 输入 | 与任务同次接受，后续拆成两个 256 位 DAT 拍 |
| DAT 出口 | `io_out_ready` 输入，`io_out_valid` 与 15 项 `io_out_bits_*` 输出 | 逐拍交付；低拍和高拍以 `dataID=0/2` 区分，只有真实握手消费 |
| 四路流水线状态 | `io_pipeStatusVec_{1..4}_*` 输入 | 四路 `valid`、`channel[2:0]`、`txChannel[2:0]`、`mshrTask` 实时参与分类，无接受握手 |
| 请求入口提示 | `io_toReqArb_blockMSHRReqEntrance`、`io_toReqArb_blockSinkBReqEntrance` 输出 | 组合输出两路入口阻断提示；是否采纳由外部控制方负责 |

当前闭包内的结构为：

1. `queue`（`TXDAT.sv:342-458`、`Queue16_TaskBundle.sv:164-246`）保存 `off`、`corrupt`、`tgtID`、`txnID`、`homeNID`、`dbID`、`chiOpcode`、`resp`、`fwdState`、`traceTag` 共 67 位。
2. `queueData0` 和 `queueData1`（`TXDAT.sv:459-474`、`Queue16_DSBeat.sv:55-114`）分别保存输入数据低 256 位和高 256 位，与任务队列由相同入口 valid 和发送槽装载条件驱动。
3. 发送槽由 `beatValids_0/1` 和 `taskR_*` 寄存器构成（`TXDAT.sv:224-277`）。空槽时从队列或入口直装；槽忙时逐拍推进低、高半。
4. 有效出口组合映射位于 `TXDAT.sv:475-524`。`chiOpcode` 只有低四位输出为 `opcode`，`off[5:4]` 输出为 `ccID`，`fwdState` 零扩展为四位 `dataSource`；`be/data/dataCheck/poison/respErr` 由锁存任务和当前半块计算。
5. 四路分类与提示位于 `TXDAT.sv:202-223` 和 `TXDAT.sv:523-524`。四路贡献均为 0/1，按普通整数相加得到 `C∈0..4`（当前 RTL 不做模四折返），再加任务 FIFO 的逻辑 `io_count` 得 `S∈0..20`；发送槽不计入该计数。MSHR 提示由 `S>13` 产生，SinkB 提示取 `S[4]`。四路同时命中时当前 RTL 贡献 4，与历史规格/模型中的 `4→0` 折返假设不同，详见“历史规格差异与保留项”。
6. 顶层寄存状态与三个队列指针、`maybe_full` 由高有效 `reset` 异步清零；RAM 阵列没有 reset 端口，写使能独立受控。

上述行号只说明当前 RTL 的读写者与观察候选，不构成独立正确性证明。

## 责任边界与合法域

| 行为域 | 本层 TXDAT 责任 | 上层或外部承接 |
|---|---|---|
| 入口接受与容量 | 根据本地队列状态产生 `io_in_ready`；同沿接受完整任务与 512 位数据；固定容量和回卷 | 上游任务源在等待期间保持 valid、任务和数据的保证；系统调度和最长等待时间 |
| 排队与装载 | 深度 16 的三队列同序保存，并在空槽时按旧队首或空直通路径装载 | 物理 RAM/FIFO 指针、写使能和精确内部状态若超出公开端口，需独立观察路径或结构证明 |
| DAT 两拍交付 | 每笔未取消事务按低、高半各交付一次；背压时保持当前有效拍；只在实际 `valid && ready` 时消费 | 消费者服务公平性、系统事务完成、重试、一致性、响应合并和半事务处置 |
| 字段与数据格式 | 当前导出位宽下的头部映射、屏蔽规则、损坏编码、32 lane 数据和奇校验 | CHI 版本、opcode/offset/ID 合法组合、字段裁剪是否满足真实消费者，以及协议错误粒度 |
| 分类与提示 | 对四路实时状态计算 0..4 的普通整数贡献并输出两路组合提示 | 四路生产编码、互斥/并发可达性、提示采样和采纳策略 |
| 复位与取消 | 逻辑上清空发送资格、锁存内容和三队列占用；取消未消费义务 | 平台复位/CDC、复位与时钟竞争、已消费低拍后的系统级处理、RAM 物理残值语义 |

本层验证仅使用已知 0/1 输入和可构造的握手历史。X/Z、复位与采样沿竞争、跨时钟域行为、父层具体实例连接以及系统级最终响应不在当前本地推断范围内。`denied`、任务 `opcode`、`mshrTask`、`aMergeTask_*`、`snpHitRelease*` 等大量入口字段在当前 RTL 中没有通向有效 DAT 或提示的读者；这只能记录为当前端口下的实现事实，不能据此断言协议上无需这些字段。

## 事务模型与观察时点

为后续模型、监视器、检查器和覆盖定义统一术语，以下关系只描述当前闭包的候选行为，不是独立协议证明：

- `N−` 是第 N 个 `clock` 上升沿前的稳定快照，`N+` 是同沿更新后且组合传播稳定的快照。驱动、期望和事件记账以 `N−` 为准；复位后的组合电平单独观察。
- 非复位时 `A = io_in_valid && io_in_ready`，每次 A 原子接受一笔完整任务和 `io_in_bits_data_data[511:0]` 的 64 B 数据；`F = io_out_valid && io_out_ready`，每次 F 只消费当前一个 32 B DAT 拍。A 与 F 可在同一沿独立发生。
- `Q` 表示三个锁步深度 16 FIFO 的共同逻辑占用，范围为 0..16；顶层没有 Q 端口，后续只能由复位后的实际 A/F 和装载规则重建。`io_in_ready = (Q < 16)`，不由发送槽、`io_out_ready` 或提示门控。
- `L` 表示发送槽在沿前为空且存在可装载候选时的装载事件。槽空且 Q 非零时装载最早排队项并归还一个 FIFO 条目；槽空且 Q=0 且 `io_in_valid=1` 时空直装当前 A；无候选则不装载。`L` 沿不产生 F，沿后才呈现低拍。
- 发送槽有三种可达状态：空、低拍 `dataID=0`、高拍 `dataID=2`。低拍 F 后立即呈现高拍，高拍 F 后槽为空；高拍 F 的同一沿不能装载下一笔。若持续服务，空直装后的低、高拍最早分别在 `N+1`、`N+2` 消费；有积压时每笔之间至少有一个无 F 的装载沿。
- 非复位参考关系为 `Q_next = Q + A - L`。Q=16 且槽空时，装载沿 `L=1`、`A=0`、`F=0`，沿后 ready 才回升；0<Q<16 且槽空时 A 与 L 可同沿而 Q 不变；槽忙且 Q=0 时新接受进入队列。
- 四路分类记 `v_i=valid`、`c_i=channel[1]`、`t_i=txChannel[2]`、`m_i=mshrTask`。路 1/2 的贡献为 `C_i=v_i && (m_i ? t_i : c_i)`，路 3/4 为 `C_i=v_i && t_i && (c_i || m_i)`。当前 RTL 将四个 0/1 贡献按普通整数求和为 `C∈0..4`，不折返；`S=Q+C∈0..20`，发送槽不计入 S。`blockMSHR=(S>13)`，`blockSinkB=S[4]`，二者均为组合输出且无握手。

## 观察精度与字段责任

顶层写者/读者核对基于 `TXDAT.sv:46-185`、`224-277`、`342-524`，`Queue16_TaskBundle.sv:164-246`、`Queue16_DSBeat.sv:55-114` 和两个 RAM 文件。当前行为没有独立消费者合同，因此下表将“本地可见”与“协议上足够”分开：

| 观察 ID | 字段/行为 | 语义或内部宽度 | 实际公开观察 | 当前判断与关闭条件 | 影响/承接 |
|---|---|---|---|---|---|
| `OP-CLOCK-RESET` | 时钟、异步复位和逻辑取消 | `clock`、`reset` 各 1 位 | 顶层直接输入；复位后的 ready/valid/提示可采 | 本地候选：高有效异步复位清槽和 FIFO 指针；需用后续复位前史确认，平台 CDC/竞争不在闭包 | 平台与父层提供复位域约束 |
| `OP-INGRESS-TASK` | 任务入口及同批 512 位数据 | 98 个任务字段加 512 位数据；仅 10 个任务字段共 67 位被保留读取 | 入口 valid/ready 与 A 沿前完整输入可采 | 其余 88 个任务字段在当前闭包无公开读者；这是实现事实，不能据此确认协议不需要 | 协议/设计/消费者合同需确认缺失字段承接，见 `OPEN-DOMAIN-01` |
| `OP-HEADER-OPCODE` | 七位 `chiOpcode` | 7 位保留；公开 `opcode` 仅 4 位 | `io_out_bits_opcode=chiOpcode[3:0]` | `chiOpcode[6:4]` 不直接导出，但全七位参与屏蔽谓词；消费者是否需要高位未证明 | 保留历史 `S-TXDAT-OPCODE-LOSS` 线索；`OPEN-DOMAIN-01` 关闭 |
| `OP-HEADER-OFF` | 六位 offset 与 `ccID` | 6 位保留；仅 `off[5:4]` 映射 2 位 `ccID` | `io_out_bits_ccID` | `off[3:0]` 无公开 DAT 效果；offset 单位和消费者对齐要求未确认 | 协议/消费者合同确认，见 `OPEN-DOMAIN-01` |
| `OP-HEADER-FWD` | `fwdState` 到 `dataSource` | 3 位输入、4 位输出 | `io_out_bits_dataSource={1'b0,fwdState}` | 当前位级映射可比较；零扩展是否满足消费者未确认 | 协议/消费者合同确认，见 `OPEN-DOMAIN-01` |
| `OP-DAMAGE` | `corrupt`、`denied` 与错误输出 | `corrupt` 1 位映射为 `respErr[1:0]`、`poison[3:0]`；`denied` 无本地读者 | 可采 `respErr`、`poison`、`resp` | 损坏编码本地可比较；`denied` 无公开路径，协议错误粒度和是否需要其他字段未确认 | 保留缺口，见 `OPEN-DOMAIN-01` |
| `OP-DATA` | 512 位数据、两拍、BE 与校验 | 两半各 256 位，32 个字节 lane | `be[31:0]`、`data[255:0]`、`dataCheck[31:0]` 全量导出 | 对当前公开映射可做逐字节比较；协议对掩码、校验和 poison 的要求仍待独立条款 | 本地可验证，协议正确性见 `OPEN-DOMAIN-01` |
| `OP-PRESSURE` | 四路状态分类和两提示 | 每路 4 个相关位；无逐路贡献端口 | 仅两路提示与 `io_in_ready` 可观察 | 固定 Q 时可由两提示反推阈值后果；当前 RTL 四路贡献 0..4，与历史 `4→0` 冲突，且父层状态可达/采纳未知 | 保留冲突；`OPEN-DOMAIN-01` 与 `OPEN-ENV-01` 共同关闭 |
| `OP-INTERNAL` | Q、L、FIFO 指针、`do_enq/do_deq`、RAM `W0_en` 和残值 | 内部寄存器/RAM，无顶层端口 | 公开端口只能观察外部后果 | 不能由公开轨迹直接证明物理指针、写使能、锁步写入或 RAM 残值；需获批同基线 bind 或结构/属性证据 | `OPEN-OBS-01`，由设计与验证负责人承接 |

## 行为族、独立来源与责任交接

当前 `document_mode=derive`，没有独立设计、协议或消费者资料。下表的“独立来源”列均为空；当前 RTL 只支持 `inferred` 候选，不提供 `confirmed` 行为要求。

| 行为族 | 当前候选行为 | 当前 RTL 节点 | 独立来源 | 本层责任与外部承接 |
|---|---|---|---|---|
| `G-TXDAT-ADMIT` | 原子接受任务与 512 位数据；三队列锁步；深度 16 加发送槽共 17 笔容量 | `TXDAT.sv:342-474`，两队列模块 | 无；当前 RTL 推断 | TXDAT 负责本地接受、顺序和容量；父层负责源端合法调度 |
| `G-TXDAT-SELECT` | 空槽优先旧队首或空直装；无候选空闲；高拍 F 后留装载空拍 | `TXDAT.sv:241-275`、`445-474` | 无；当前 RTL 推断 | TXDAT 负责选路；物理旁路和指针证据由获批观察路径承接 |
| `G-TXDAT-DELIVER` | 每笔低高两拍各一次；背压整拍保持；高拍 F 结清槽 | `TXDAT.sv:224-277`、`475-524` | 无；当前 RTL 推断 | TXDAT 负责 DAT 交付；系统响应、重试和半事务由父层负责 |
| `G-TXDAT-FORMAT` | 头部映射、损坏编码、全宽屏蔽、32 lane 数据和校验、未读字段隔离 | `TXDAT.sv:475-524`，任务/数据队列 | 无；当前 RTL 推断 | TXDAT 负责当前位宽映射；协议合法域与消费者精度待独立合同 |
| `G-TXDAT-PRESSURE` | 四路贡献普通和 0..4，加 Q 后产生两路阈值提示；无提示握手 | `TXDAT.sv:202-223`、`523-524` | 无；当前 RTL 推断 | TXDAT 计算组合提示；父层负责状态生产合法性和采纳 |
| `G-TXDAT-RECOVER` | 高有效异步复位清槽与 FIFO 逻辑状态；取消未消费义务并隔离新事务 | `TXDAT.sv:244-277`，两队列复位分支 | 无；当前 RTL 推断 | TXDAT 负责本地逻辑取消；平台/父层负责 CDC 和系统半事务 |
| `G-TXDAT-PEER` | 同版本父层实例、生产/消费合同、CHI 合法域和系统可达性未确认 | 当前闭包只到顶层端口 | 无；缺父层/协议/平台资料 | 集成、协议、父层和平台负责人补齐后复审 |
| `G-TXDAT-EVIDENCE` | 内部物理可观察性和当前基线执行证据未取得 | 当前只有五文件与输入盘点 | 无；尚未构建/运行 | 设计与验证负责人后续补当前构建、测试、覆盖和审查证据 |

## 历史规格差异与保留项

- **四路分类折返冲突。** 历史只读模型 `previous_project/model.py:91-95` 以 `(0,1,2,3,0)` 映射 0..4 路命中，历史设计规格也写明模四折返，并在 `previous_project/coverage.py:236-240` 保留 `S-TXDAT-PRESSURE-WRAP` 候选。当前 `inputs/rtl/TXDAT.sv:202-223` 将两组 0..2 的贡献和以 3 位相加为 0..4，再加 5 位 `_queue_io_count`，没有 `4→0` 截断。因此按当前 RTL 推导，Q=13 且四路同时命中时 `S=17`，两提示为 `(1,1)`；历史模型期望 `(0,0)`。旧 RTL 字节不在工作区，不能声称已完成旧/新 RTL 逐字节 delta，但历史交付工件与当前 RTL 存在明确行为冲突，后续必须用当前构建重新判定并保留双方依据。
- **不把冲突改写成通过或缺陷。** 没有独立协议/设计条款，无法判断四路同时命中应贡献 4 还是折返为 0；`S-TXDAT-PRESSURE-WRAP` 继续作为 OPEN 静态候选，当前 RTL 的 0..4 只标为 `inferred`，不得沿用旧 `(0,0)` expected，也不得宣称该候选已修复。
- **字段裁剪候选继续保留。** 当前 `io_out_bits_opcode` 仍只输出 `chiOpcode[3:0]`，`chiOpcode[6:4]` 只参与屏蔽比较；`S-TXDAT-OPCODE-LOSS` 的消费者影响仍缺独立依据，保持 OPEN。
- **其余本地行为的复用边界。** 对五文件逐行复核后，队列容量、空直装、两拍顺序、整拍保持、头部映射、损坏编码、数据屏蔽/校验及逻辑复位的本地候选与历史规格在文字层面对齐，但历史 110 PASS、旧收据和旧模型均不能作为本轮构建或运行信用；后续仍须在当前基线重新执行并逐节点核对。

## 主要风险与未确认项

1. **独立依据缺失。** 当前 `UTProject(inspect)` 没有设计或协议文档，所有 RTL 行为均为候选。没有本地独立条款时，关键 expected 只能用于一致性刻画，不能升级为 `confirmed`。
2. **基线已变化。** 当前 commit、生成工具和 `TXDAT.sv` 行数均不同于历史交付。旧规格中的行号和 110 个历史 PASS 不能直接迁移；需在当前包上重新建立节点对应、执行 smoke、定向和完整回归。
3. **历史结论为 INCOMPLETE。** `previous_project/docs/delivery-summary.json` 的 110 项全部 PASS，但整体状态仍为 `INCOMPLETE`，17 条历史要求均列为未确认，且保留 `S-TXDAT-PRESSURE-WRAP`、`S-TXDAT-OPCODE-LOSS` 两个未确认静态候选。当前 RTL 与历史模型在四路分类折返上冲突，进一步说明旧结果不能迁移；这两个候选继续保留，不能删除或改写成 PASS。
4. **字段裁剪与协议精度。** `chiOpcode[6:4]` 不直接导出，`off[3:0]` 不影响当前输出，任务入口 `opcode` 与发送 `chiOpcode` 不是同一字段，`dataSource` 为三位零扩展。需要后续对照真实消费者和独立协议，防止把当前端口形状误当作完整协议合同。
5. **数据格式边界。** 数据屏蔽由七位 `chiOpcode` 和 `resp` 决定，输出按低、高半各 32 lane 组织；校验是对最终有效字节补为奇数。低位宽别名、屏蔽与损坏交叉、lane 索引反转、屏蔽前校验和偶校验错误都必须有区分性样本。
6. **容量与时序交叉。** 发送槽与 16 深队列可共同保留 17 笔未结事务；满时 `ready`、同沿接受/消费、装载空拍、高拍释放后下一沿恢复和模 16 回卷容易产生 off-by-one、提前接收、丢拍或半块错配。
7. **提示与内部状态。** 分类只取每路 `valid`、`channel[1]`、`txChannel[2]`、`mshrTask` 的相关组合；当前 RTL 四路贡献普通相加为 0..4，历史规格/模型假设四路折返为 0，二者在 Q=13 四路命中时分别得到 `(1,1)` 与 `(0,0)`。该冲突没有独立合同，`S-TXDAT-PRESSURE-WRAP` 保持 OPEN。提示排除发送槽但不门控入口 ready；四路真实并发合法性和父层采纳不在当前闭包中。
8. **复位与物理可观察性。** 顶层没有 `L`、精确 `Q`、FIFO 指针、RAM 写使能或残值端口。公开握手和输出只能证明外部后果；物理写使能、空直装是否推进、RAM 未复位残值等仍缺直接证据，需后续设计或获批观察路径。
9. **父层绑定缺失。** 本轮只提供 TXDAT 五文件闭包，没有同 commit、DefaultConfig 的父 RTL、真实实例路径、任务/状态生产者、DAT/提示消费者及 clock/reset 连接。系统级行为保持 `OPEN`。
10. **执行与覆盖证据尚未产生。** 本阶段不构建、不运行、不声称验证通过；当前原生覆盖、功能覆盖、失败和剩余缺口均待后续阶段取得新结果。

## 覆盖目标

- **原始行覆盖率：** 最终当前基线完整运行的原始行覆盖率必须严格大于 60%。该要求是下限，不替代更高原生门限。
- **原生覆盖门限：** 保持 `COVERAGE-POLICY.json` 的 line >= 99%、branch >= 99%、toggle >= 90%，不降目标、不删分箱、不缩小交叉、不扩大排除或以局部命中替代完整运行。
- **功能覆盖门限：** 每个正权重 cover group、point 和 cross 均须 100%，并逐项对账必验场景；只有实际合法激励、真实 DUT 采样、独立 expected、实际比较和完成义务可计功能信用，场景标签和模型自测不计硬件功能覆盖。
- **缺口处置：** 区分缺要求、缺场景、缺观察、设施错误、合法不适用和未确认外部条件。暂未命中不能自动视为不适用；任何范围或目标变更须有明确依据，不能通过删减分箱或豁免取得绿色结果。
- **结果真实性：** 保留实际 FAIL、ERROR、XFAIL、XPASS、SKIP、UNCERTAIN、INCOMPLETE 和未确认项，保留原始波形、构建、运行和覆盖回执。不得以 DUT 输出或内部实现反推 expected，不得修改输入或外部仓库。

## 退出约定

本任务区分两类结论：

- **报告交付：** 在完成当前配置允许的受管构建、smoke、定向、稳定全量、覆盖与证据审查后，可交付如实报告。真实 RTL 失败、设施问题、未确认协议或父层条件、未达门限和残余缺口必须原样披露，报告不得写成硬件通过。`baseline.json` 的历史 `INCOMPLETE` 不因本轮执行自动关闭。
- **硬件 PASS：** 只有当前基线原生包和完整签名运行可追溯，全部登记 active 场景真实执行并通过独立判据，所有必验要求具有适用独立依据，无真实 FAIL/ERROR/UNCERTAIN/未偿还事务，功能覆盖 100%，原生 line >= 99%、branch >= 99%、toggle >= 90%，且原始行覆盖率严格大于 60% 时，才能宣称对应范围硬件 PASS。

后续阶段按以下顺序补齐证据，不提前把规划当验证：

1. 本阶段已基于当前 RTL 建立 8 个候选行为族、17 条要求和 19 个检查点；后续按独立来源升级或继续保留 `inferred`/`open`，不得把实现刻画写成协议证明。
2. 登记并核对原生 DUT 包、fixture、唯一驱动、逐拍监视、独立参考模型、比较器和覆盖采样点。
3. 先在当前基线执行受管构建和 smoke，再执行定向、随机和完整稳定回归；所有运行使用本工作区新结果目录。
4. 对每个真实失败使用当前构建和精确 nodeid 定位，保留波形与日志；能用验证设施修复的先修，合法输入下的 RTL 失败保持 FAIL 并归因。
5. 用 `CoverageInfo` 逐项审查原生零点，用当前签名全量更新功能覆盖、残余和问题报告；最终用 `UTProject(action="summary")` 与阶段门禁核对后才能提交交付结论。

## 结构化设计合同

当前阶段已完成功能理解并写入 8 个行为族、17 条要求（12 条 `inferred`、5 条 `open`）和 19 个检查点。所有行为来源仍是当前五文件 RTL 与输入盘点的实现推断；由于 `document_mode=derive` 且没有独立设计、协议或消费者资料，本阶段没有 `confirmed` 行为要求，也没有执行或验证通过结论。历史规格中的模四折返与当前 RTL 的 0..4 普通求和冲突，已作为保留差异登记，不能由旧模型直接覆盖。

```yaml
kind: design
dut: txdat
behavior_groups:
- id: G-TXDAT-ADMIT
  behavior: 在合法握手沿原子接受完整任务与 512 位同批数据，三个深度 16 FIFO 锁步保存并限制总容量
  source: inputs/rtl/TXDAT.sv#L342-L474; inputs/rtl/Queue16_TaskBundle.sv#L164-L246; inputs/rtl/Queue16_DSBeat.sv#L55-L114
  responsibility: TXDAT 负责本地入口接受、队列顺序、容量与数据/任务锁步；上游源端稳定性和父层调度合法性待确认
  requirements:
  - R-TXDAT-INGRESS
  - R-TXDAT-CAPACITY
- id: G-TXDAT-SELECT
  behavior: 发送槽为空时优先装载旧队首或空直装，无候选时保持空闲
  source: inputs/rtl/TXDAT.sv#L241-L275; inputs/rtl/TXDAT.sv#L445-L474; inputs/rtl/Queue16_TaskBundle.sv#L171-L173; inputs/rtl/Queue16_TaskBundle.sv#L234-L245
  responsibility: TXDAT 完成选路与装载；物理旁路、指针和 RAM 写使能的直接证据由后续获批观察路径承接
  requirements:
  - R-TXDAT-LOAD
  - R-TXDAT-CAPACITY
- id: G-TXDAT-DELIVER
  behavior: 按接受顺序逐拍交付低、高半 DAT，背压时保持当前整拍，高拍消费后归还发送槽
  source: inputs/rtl/TXDAT.sv#L224-L277; inputs/rtl/TXDAT.sv#L475-L524
  responsibility: TXDAT 维护发送槽和两拍义务；DAT 消费者提供服务机会，系统完成、重试、一致性和半事务处置由父层承接
  requirements:
  - R-TXDAT-BEAT
  - R-TXDAT-STALL
- id: G-TXDAT-FORMAT
  behavior: 有效拍头部、损坏编码、32 lane 掩码与校验映射，以及未留存任务字段的本地非影响
  source: inputs/rtl/TXDAT.sv#L237-L243; inputs/rtl/TXDAT.sv#L475-L524; inputs/rtl/Queue16_TaskBundle.sv#L214-L246
  responsibility: TXDAT 输出当前实际位宽编码；CHI 合法域、字段裁剪是否满足消费者及协议错误粒度由协议/设计负责人承接
  requirements:
  - R-TXDAT-HEADER
  - R-TXDAT-DAMAGE
  - R-TXDAT-DATA
  - R-TXDAT-UNUSED
- id: G-TXDAT-PRESSURE
  behavior: 四路实时状态贡献按普通整数相加为 0..4，再加逻辑 FIFO 占用形成两路入口提示
  source: inputs/rtl/TXDAT.sv#L202-L223; inputs/rtl/TXDAT.sv#L523-L524; inputs/rtl/Queue16_TaskBundle.sv#L246
  responsibility: TXDAT 计算并输出组合提示；四路生产者编码、并发可达性及提示采纳由父层和请求入口控制方承接
  requirements:
  - R-TXDAT-CLASSIFY
  - R-TXDAT-HINTS
- id: G-TXDAT-RECOVER
  behavior: 高有效异步复位清除本地逻辑待发状态，取消未消费义务并隔离后续新事务
  source: inputs/rtl/TXDAT.sv#L244-L277; inputs/rtl/Queue16_TaskBundle.sv#L174-L187; inputs/rtl/Queue16_DSBeat.sv#L64-L78
  responsibility: TXDAT 清除逻辑状态；平台负责复位/CDC，父层处置已消费低拍后的系统半事务，RAM 物理残值另见开放观察项
  requirements:
  - R-TXDAT-RESET
- id: G-TXDAT-PEER
  behavior: 同版本父层绑定、协议合法域、消费者精度和系统时序尚待独立材料确认
  source: ut_project/results/input_inventory.json#documents
  responsibility: 集成、协议、父层与平台负责人提供独立合同；当前只刻画五文件闭包内的可观察候选行为
  requirements:
  - OPEN-BIND-01
  - OPEN-DOMAIN-01
  - OPEN-ENV-01
- id: G-TXDAT-EVIDENCE
  behavior: 内部物理状态的可观察性及当前基线真实执行证据尚待补齐
  source: inputs/rtl/TXDAT.sv#L46-L185; ut_project/results/input_inventory.json#document_mode
  responsibility: 设计与验证负责人确定必要内观范围并完成当前构建、比较、覆盖和运行审查
  requirements:
  - OPEN-OBS-01
  - OPEN-VERIFY-01
requirements:
- id: R-TXDAT-RESET
  statement: 高有效异步复位清除发送槽资格、锁存内容和三个 FIFO 的逻辑占用，取消全部未消费排队/发送义务，不产生重放、取消应答或额外响应；复位稳定后 io_out_valid=0、io_in_ready=1、两提示为 0。已经消费的拍不因复位变为未消费。
  precondition: 平台提供单上升沿 clock 和高有效 reset；所有输入为已知 0/1；复位断言不与会改变结果的时钟沿竞争；分类输入为已知位值。
  observation: 在 posedge reset 传播稳定后且下一 clock 上升沿前直接采 io_out_valid、io_in_ready 和两提示；释放后在无新输入窗口确认无旧拍，再由新接受历史核对两拍只匹配新身份。无效拍
    payload 与 RAM 未复位残值不比较。
  timing: reset 高有效异步生效；reset 为高期间不计 A/F；释放本身不产生事务，下一有效接受沿按空槽/空队列路径运行。
  source: inputs/rtl/TXDAT.sv#L244-L277; inputs/rtl/Queue16_TaskBundle.sv#L174-L187; inputs/rtl/Queue16_DSBeat.sv#L64-L78
  basis: inferred
  next_action: 后续用空闲、满队列低拍受阻、已消费低拍且高拍受阻等前史核对异步时点、取消与隔离；系统半事务归 OPEN-ENV-01，RAM 物理残值归 OPEN-OBS-01。
- id: R-TXDAT-INGRESS
  statement: 在非复位上升沿，io_in_valid 与 io_in_ready 同时为 1 时原子接受一个完整任务和 io_in_bits_data_data[511:0] 的 64 B 数据；同一次接受拥有低 [255:0]、高
    [511:256] 两半。未握手沿不产生已接受事务或后续拍义务。
  precondition: 已完成有效复位且当前非复位；所有位已知；本地事务模型假定源端在 valid=1 且 ready=0 等待期间保持任务和数据直到接受或复位，该保持条件是否由父层保证待确认。
  observation: 直接记录沿前 io_in_valid、io_in_ready，以及实际 A 沿前的任务字段和 512 位数据；以接受序号而非可见 ID 唯一性追踪两拍与输出任务。
  timing: 只按 clock 上升沿前的稳定样本判定 A；每沿至多一次，A 可与 F 同沿并独立记账。
  source: inputs/rtl/TXDAT.sv#L342-L474; inputs/rtl/Queue16_TaskBundle.sv#L164-L246; inputs/rtl/Queue16_DSBeat.sv#L55-L114
  basis: inferred
  next_action: 后续构造无效入口、等待窗口和接受后逐拍历史并核对未接受候选不残留；父层源端保持条件见 OPEN-ENV-01。
- id: R-TXDAT-CAPACITY
  statement: 任务队列与两个数据队列各深 16 并锁步保存任务及两半数据；io_in_ready 仅由任务 FIFO 是否满决定，即 Q<16 时为 1，不依赖 io_out_ready 或两提示。发送槽再容纳 1 笔，故最多 17
    笔未结事务；第 18 笔在 Q=16 时不被接受，直到一次装载释放队列条目。
  precondition: 从共同复位建立已知历史；Q 为 0..16 的待发队列占用；保持未接受候选或给出明确服务机会。
  observation: 观察沿前/沿后 io_in_ready、实际 A/F 和按接受序号排空的完整两拍结果；Q、L 与模 16 指针由公开握手历史重建，顶层没有直接 Q/指针端口。
  timing: 非复位时 Q_next=Q+A-L。Q=16 且槽空时，装载沿 L=1、A=0、F=0，沿后 ready 回升；0<Q<16 且槽空时 A 与 L 可同沿而 Q 不变；槽忙且 Q=0 时新接受进入队列。满时同沿释放不接纳新候选，最早下一沿接受。
  source: inputs/rtl/TXDAT.sv#L342-L474; inputs/rtl/Queue16_TaskBundle.sv#L164-L246; inputs/rtl/Queue16_DSBeat.sv#L55-L114
  basis: inferred
  next_action: 后续构造 17 笔容量、满沿释放、非满并发及跨模 16 回卷并逐身份对账；物理指针、写使能和锁步的直接证据见 OPEN-OBS-01。
- id: R-TXDAT-LOAD
  statement: 发送槽为空时，若队列非空则装载最早排队的事务及两半；若队列为空且 io_in_valid=1 则空直装同一沿接受项；若两者都无候选则保持空闲。装载不受 io_out_ready 门控，槽忙时即使同沿消费高拍也不装载下一笔。
  precondition: 非复位；槽状态、Q 和输入候选由沿前历史确定；所有位已知。
  observation: 比较装载沿前后 io_out_valid 与首个有效拍的身份和 payload；结合历史区分无候选、空直装和队列旧队首装载。
  timing: 装载沿 L 不产生 F；沿后才呈现低拍。空直装时 A=L。高拍 F 的沿不能装载，下一事务最早在下一沿装载且该沿无 F，再下一沿才可消费其低拍；若连续服务，空直装后低/高拍最早分别在 N+1/N+2 被消费。
  source: inputs/rtl/TXDAT.sv#L241-L275; inputs/rtl/TXDAT.sv#L445-L474; inputs/rtl/Queue16_TaskBundle.sv#L171-L173; inputs/rtl/Queue16_TaskBundle.sv#L234-L245
  basis: inferred
  next_action: 后续区分三类装载窗口并核对高拍 F 后的装载空拍与旧队首优先；空直装不推进物理 FIFO 的直接证据见 OPEN-OBS-01。
- id: R-TXDAT-BEAT
  statement: 每个未被复位取消的已接受事务按接受顺序恰交付两拍：先低半 dataID=0，再高半 dataID=2；不交错、跳过、重复或产生额外拍。高拍被消费后发送槽结清；屏蔽、损坏或空 BE 均不减少拍数。
  precondition: 非复位且发送槽已装载；消费者按自身策略提供 io_out_ready 服务机会。
  observation: 在每个 F 的沿前采完整有效拍和实际 ready，沿后采 valid 与有效 dataID；以接受序号逐拍结账，排空后无新输入窗口确认无额外 F。
  timing: 低拍 F 沿后立即呈现高拍；高拍 F 沿后 valid 撤销。A 与 F 可在同一沿分别记账。无消费者服务时没有无条件进度上限。
  source: inputs/rtl/TXDAT.sv#L224-L277; inputs/rtl/TXDAT.sv#L475-L486
  basis: inferred
  next_action: 后续核对低高拍顺序、并发接受与排空静默；系统响应、重试、一致性和服务公平性见 OPEN-ENV-01。
- id: R-TXDAT-STALL
  statement: 非复位时若 io_out_valid=1 且 io_out_ready=0，则 io_out_valid 和当前有效拍的全部 15 项 payload 保持不变，低拍和高拍均适用；后续入口接受、队列/提示变化或新输入不得污染当前受阻拍。
  precondition: 沿前 io_out_valid=1、io_out_ready=0，且当前及保持期间无复位。
  observation: 比较受阻沿前后及保持期间所有有效 payload：tgtID、txnID、homeNID、opcode、respErr、resp、dataSource、dbID、ccID、dataID、traceTag、be、data、dataCheck、poison。
  timing: 保持到该拍发生 F 或 reset；低拍 F 后高拍立即成为新的当前拍，若随后受阻则保持高拍。
  source: inputs/rtl/TXDAT.sv#L224-L277; inputs/rtl/TXDAT.sv#L475-L524
  basis: inferred
  next_action: 后续分别检查低拍、高拍和低拍消费后立即阻塞高拍的整拍保持；背压最长时间与取消系统后果见 OPEN-ENV-01。
- id: R-TXDAT-HEADER
  statement: 每个有效拍头部对应同一已接受任务：tgtID、txnID、homeNID、dbID、resp、traceTag 直传；opcode=chiOpcode[3:0]，ccID=off[5:4]，dataSource={1'b0,fwdState}。chiOpcode
    高三位不直接导出，off[3:0] 不影响公开 DAT。
  precondition: 任务已经由 A 接受，当前拍 io_out_valid=1，所有对应字段已知。
  observation: 直接采 io_out_bits_tgtID、txnID、homeNID、opcode、resp、dataSource、dbID、ccID、traceTag；两拍分别比较同一任务映射。
  timing: 任务在装载沿锁存，低高两拍共用；受阻时按 R-TXDAT-STALL 保持。
  source: inputs/rtl/TXDAT.sv#L475-L524
  basis: inferred
  next_action: 后续按当前位宽逐字段比较并覆盖高位/低位差异；全宽 opcode、offset 和 dataSource 的消费者精度见 OPEN-DOMAIN-01。
- id: R-TXDAT-DAMAGE
  statement: 每个有效拍中 respErr={corrupt,1'b0}（即 0 或 2），poison={4{corrupt}}（即 0 或 15），resp 原样直传；这些编码与拍位置和数据屏蔽无关。corrupt 不触发本地取消、重试或额外响应，入口
    denied 没有本地公开输出路径。
  precondition: 有效拍对应的 corrupt 和 resp 已知；屏蔽谓词可为真或假。
  observation: 在低高两拍直接比较 io_out_bits_respErr、io_out_bits_poison、io_out_bits_resp，并按 R-TXDAT-BEAT 核对拍数与完成义务。
  timing: 随任务在装载沿锁存，两拍均有效；背压时按整拍保持。
  source: inputs/rtl/TXDAT.sv#L480-L522
  basis: inferred
  next_action: 后续做 corrupt×屏蔽四格和两拍对照；denied 与协议错误粒度的独立语义见 OPEN-DOMAIN-01。
- id: R-TXDAT-DATA
  statement: 定义 deassertBE = ((chiOpcode==7'h02 && resp==3'h00) || chiOpcode==7'h07)。为真时 be=0、data=0、dataCheck=32'hFFFF_FFFF；为假时
    be=32'hFFFF_FFFF、data 为当前低/高半块，且对 j=0..31，dataCheck[j]=~(^data[8*j+7:8*j])，使每个最终数据字节加对应校验位为奇数个 1。
  precondition: 有效拍对应的完整 7 位 chiOpcode、3 位 resp、锁存 512 位数据和拍位置已知。
  observation: 在两拍直接采 io_out_bits_be[31:0]、data[255:0]、dataCheck[31:0]，独立按全宽谓词和最终字节计算期望。
  timing: 屏蔽判断来自锁存任务并作用于两拍；当前半块决定 data 和校验。屏蔽拍仍有完整有效拍与正常 F 时序。
  source: inputs/rtl/TXDAT.sv#L237-L243; inputs/rtl/TXDAT.sv#L487-L521
  basis: inferred
  next_action: 后续覆盖 0x02/resp=0、0x02/resp!=0、0x07、其他操作码和低位别名及奇偶字节；CHI 合法性与低四位别名意义见 OPEN-DOMAIN-01。
- id: R-TXDAT-UNUSED
  statement: 98 个任务输入中，当前闭包只保留并读取 off、corrupt、tgtID、txnID、homeNID、dbID、chiOpcode、resp、fwdState、traceTag 共 10 项；其余 88 项对公开握手、有效
    DAT 和提示均无本地影响。off[3:0] 虽被保留但无公开 DAT 映射；任务入口 opcode 与输出 opcode（chiOpcode 低四位）不同，任务入口 mshrTask 与四路分类的 pipeStatus.mshrTask
    不同。
  precondition: 在已知位历史和等价控制下，只改变待测未留存字段或 off[3:0]，其余任务、数据、分类、握手和复位历史保持相同。
  observation: 比较入口握手、两提示、有效拍完整 payload、有效时序；同时用确认被读取的字段作阳性对照。
  timing: 在入口接受前、沿前后以及有效拍呈现期间比较公开轨迹。
  source: inputs/rtl/TXDAT.sv#L342-L458; inputs/rtl/Queue16_TaskBundle.sv#L214-L246
  basis: inferred
  next_action: 后续做逐字段或可定位配对非影响检查；这些字段是否应被消费者或协议需要仍属 OPEN-DOMAIN-01，不能由当前端口裁剪关闭。
- id: R-TXDAT-CLASSIFY
  statement: '对四路 pipeStatus，记 v_i=valid、c_i=channel[1]、t_i=txChannel[2]、m_i=mshrTask。路 1/2 的贡献为 C_i = v_i && (m_i ? t_i :
    c_i)；路 3/4 的贡献为 C_i = v_i && t_i && (c_i || m_i)。四路贡献按普通整数求和 C=ΣC_i，取值范围 0..4，当前 RTL 不做模 4 折返；四路同时命中贡献 4，而不是 0。'
  precondition: 四路状态位均为已知 0/1；逻辑 FIFO 占用 Q 由复位后接受/装载历史确定；比较时不改变 Q。
  observation: 顶层无逐路贡献端口；固定 Q 并控制其他路后，通过 io_toReqArb_blockMSHRReqEntrance 和 io_toReqArb_blockSinkBReqEntrance 观察分类后果。
  timing: 状态输入到提示为实时组合传播，无需时钟沿、入口接受、装载或 DAT 消费；Q 仅在队列边沿或复位后变化。
  source: inputs/rtl/TXDAT.sv#L202-L223
  basis: inferred
  next_action: 后续按当前 0..4 贡献表核对逐路真值、无效门控和四路同时命中；历史规格/模型假设 4->0，与本 RTL 冲突，需在 OPEN-DOMAIN-01 下取得独立依据，不得直接沿用旧预期。
- id: R-TXDAT-HINTS
  statement: 五位 S=Q+C，其中 Q 是任务 FIFO 逻辑占用 0..16，C 是四路贡献普通和 0..4，发送槽不计入 S，故 S 范围 0..20。io_toReqArb_blockMSHRReqEntrance=(S>13)，io_toReqArb_blockSinkBReqEntrance=S[4]。因此
    S<=13 输出 (0,0)，S=14..15 输出 (1,0)，S>=16 输出 (1,1)。提示不门控 io_in_ready，也没有确认/credit 握手。
  precondition: Q 由复位后历史确定在 0..16；四路分类输入已知；测试可通过控制入口/输出和状态独立改变 Q 与 C。
  observation: 在组合稳定且下一沿前直接采两提示与 io_in_ready；在发生 A/F 的沿前/沿后核对 Q 变化和提示。
  timing: 分类变化实时组合反映；Q 在任务队列入/出沿或复位后变化。高拍 F 后到下一装载沿前 Q 不变，发送槽占用或归还本身不改变 S。
  source: inputs/rtl/TXDAT.sv#L202-L223; inputs/rtl/TXDAT.sv#L523-L524; inputs/rtl/Queue16_TaskBundle.sv#L246
  basis: inferred
  next_action: 后续覆盖 S=13/14、15/16、槽排除和 ready 解耦；特别按当前 RTL 核对 Q=13 四路命中为 S=17、(1,1)，而非历史模型 (0,0)；父层提示采纳见 OPEN-ENV-01。
- id: OPEN-BIND-01
  statement: 当前同 commit、DefaultConfig 的真实父层实例路径、任务与状态生产者、DAT/提示消费者、clock/reset 连接及外部闭包溯源尚未核实；五文件本地 top 不能替代系统集成绑定。
  precondition: 需要把本地行为连接到真实香山父层或完成集成签核。
  observation: 在同版本父 RTL/生成层次中追踪实例、每路生产者/消费者赋值、提示采纳和 clock/reset 连接，并对照闭包收据。
  timing: 在任何父层可达性或系统级结论之前确认。
  source: ut_project/results/input_inventory.json#documents
  basis: open
  next_action: 集成/交付负责人提供同 commit 与 DefaultConfig 的父层 RTL、实例路径、端口赋值和原始闭包收据后复审；当前只继续本地闭包工作。
- id: OPEN-DOMAIN-01
  statement: 缺少独立 CHI 协议与消费者合同，因而全宽 opcode、offset 单位/对齐、ID、dataSource、未留存/裁剪字段、数据屏蔽、校验、corrupt/poison 粒度以及四路贡献应为 0..4 还是历史模
    4 折返均未确认。
  precondition: 需要把位级 RTL 刻画用于协议正确性，或关闭字段裁剪、别名和分类和语义。
  observation: 对照版本化 CHI 条款、同版本消费者实际读取/重拼接路径以及当前五文件端口，保留冲突两侧。
  timing: 独立条款需明确合法前态、每事务/每拍义务及字段精度后再确认。
  source: ut_project/results/input_inventory.json#documents
  basis: open
  next_action: 协议/设计负责人提供适用 CHI 版本、合法 opcode/resp/offset/ID/corrupt 组合、消费者所需位及对当前 0..4 与历史模 4 冲突的裁定；确认前保持 inferred/open。
- id: OPEN-ENV-01
  statement: 父层源端等待保持、四路状态编码与并发可达性、提示采纳时机、消费者服务公平性、reset/CDC 以及已消费低拍后的系统半事务处置均无同版本独立合同。
  precondition: 需要从本地已知位有界测试扩展到系统可达性、进度或半事务结论。
  observation: 核对父层生产和消费赋值、调度/平台合同及实际轨迹，确认合法状态、服务窗口和复位交互。
  timing: 需明确源端保持期限、提示采样/采纳、ready 服务窗口、复位传播与释放及半事务终态。
  source: ut_project/results/input_inventory.json#documents
  basis: open
  next_action: 父层/平台负责人提供同版本调度、源端保持、提示采纳、ready 服务、复位/CDC 和半事务合同或轨迹；当前只声明本地有界行为。
- id: OPEN-OBS-01
  statement: 公开顶层端口不暴露逻辑占用 Q、装载事件 L、三个 FIFO 指针、RAM 写使能或 RAM 残值，故物理指针、锁步写入、空直装是否推进以及复位后 RAM 残值不能由公开轨迹直接签核。
  precondition: 验收需要证明内部物理实现义务，而不只是公开端口后果。
  observation: 顶层只可观察握手、DAT 和提示；如需直接证据，须取得同基线获批 bind、结构证明或形式属性，检查 `_GEN`、各 FIFO `do_enq/do_deq`、指针与 RAM `W0_en`。
  timing: 明确区分沿前组合控制、沿后寄存状态、装载沿和第二拍消费沿。
  source: inputs/rtl/TXDAT.sv#L46-L185
  basis: open
  next_action: 设计与验证负责人确定必要内观范围并批准同基线 bind/结构或属性证据；未取得前仅报告公开可观察结论并保留该缺口。
- id: OPEN-VERIFY-01
  statement: 当前基线尚无本工作区新原生构建、smoke、定向、稳定全量、实际比较、覆盖采集或失败归因证据；历史 previous_project 的 110 项 PASS 与旧收据不能作为本轮信用。
  precondition: 进入后续授权实现与执行阶段，并保持当前基线/配方固定。
  observation: 记录当前构建身份、完整选择、精确 nodeid、种子、波形、真实比较、终态、功能/原生覆盖和审查结论。
  timing: 按后续阶段顺序完成构建、smoke、定向、完整回归与证据审查。
  source: ut_project/results/input_inventory.json#document_mode
  basis: open
  next_action: 验证负责人后续按当前配方建立原生包与环境，执行必要测试并审查覆盖/失败；任何未运行、真实 FAIL 或未确认项必须原样保留。
checkpoints:
- id: CK-INGRESS
  requirement: R-TXDAT-INGRESS
  stimulus: 呈现身份和半块可区分的任务，包含 valid=0 以及 valid=1 但 ready=0 的未接受窗口。
  observation: 记录沿前入口 valid/ready、完整任务与 512 位数据，以及后续有效出拍和实际 F。
  comparison: 按接受序号为每笔建立两拍义务，确认未接受窗口不新增义务、同一次 A 的数据与任务不可拆分。
- id: CK-SOURCE
  requirement: R-TXDAT-INGRESS
  stimulus: 在满等待后连续放行，并在首个允许接受前分别制造复位和继续等待变体。
  observation: 连续记录沿前 valid/ready、任务与数据快照，并关联实际 A 或 reset。
  comparison: 核对同一候选在首个允许沿被接受，或在复位时取消且不残留为后续拍。
- id: CK-CAPACITY
  requirement: R-TXDAT-CAPACITY
  stimulus: 填满发送槽加 16 深队列形成 17 笔在途，放行前项并另构造非满同沿接受/装载与跨模 16 回卷。
  observation: 记录沿前/沿后 ready、A/F 和按身份排空的两拍结果；由历史重建 Q/L。
  comparison: 用 Q_next=Q+A-L、满时不接纳新候选及最旧队首优先规则核对容量、顺序和任务/两半对齐。
- id: CK-LOAD
  requirement: R-TXDAT-LOAD
  stimulus: 分别构造无候选空窗、空队列空直装、队列非空槽空装载，以及高拍 F 后仍有积压的下一沿。
  observation: 采装载沿前后 valid 和首个有效拍身份，并记录 io_out_ready 是否同时为高。
  comparison: 确认无候选不装载、空直装 A=L、非空优先旧队首、装载沿无 F，且高拍 F 后至少出现一次无 F 的装载空拍。
- id: CK-WAIT-COVER
  requirement: R-TXDAT-LOAD
  stimulus: 构造无候选、积压装载间隙和满队列等待三种无 F 窗口。
  observation: 采沿前 valid/ready 和由历史推导的 Q/槽状态。
  comparison: 以 CK-LOAD 和 CK-CAPACITY 区分等待原因；窗口本身不产生虚假握手或事务义务。
- id: CK-BEATS
  requirement: R-TXDAT-BEAT
  stimulus: 在连续服务、随机背压及同沿并发接受下排空多笔任务。
  observation: 采每个 F 的沿前整拍与有效 dataID，并采沿后 valid；按接受身份逐拍记账。
  comparison: 确认每笔严格按低 dataID=0、高 dataID=2 各一次交付，无交错、重复、丢拍、额外拍，所有未取消身份最终结清。
- id: CK-STALL
  requirement: R-TXDAT-STALL
  stimulus: 分别阻塞低拍和高拍，包含低拍 F 后立即停止服务高拍，以及受阻期间接受新任务或改变分类输入。
  observation: 在受阻沿前后和保持期间采集 io_out_valid 与全部 15 项 payload。
  comparison: 当前整拍逐字段保持不变直到 F 或 reset；允许后续活动但不能污染当前拍。
- id: CK-HEADER
  requirement: R-TXDAT-HEADER
  stimulus: 改变各 ID、off[5:4]、chiOpcode 高低位、fwdState、resp 和 traceTag，并覆盖空直装与队列存储两条路径。
  observation: 在两拍有效态采全部头部输出字段。
  comparison: 按直传、opcode=chiOpcode[3:0]、ccID=off[5:4]、dataSource 零扩展规则逐项比较；高位未直接导出的限制保持登记。
- id: CK-DAMAGE
  requirement: R-TXDAT-DAMAGE
  stimulus: 交叉 corrupt=0/1 与屏蔽开/关，并保持 resp 可区分，同时覆盖低高两拍。
  observation: 采 respErr、poison、resp 以及实际拍数和完成状态。
  comparison: corrupt 0/1 分别期望 respErr=0/2、poison=0/15，resp 直传，拍数不因 corrupt 改变且无额外错误响应。
- id: CK-DATA
  requirement: R-TXDAT-DATA
  stimulus: 覆盖 chiOpcode=0x02 且 resp=0、0x02 且 resp!=0、0x07、其他操作码及低位别名 0x12/0x17；原始字节包含全零、全一、奇偶混合和边界 lane 单比特。
  observation: 在两拍采 be、data 和 dataCheck，并保留对应接受任务与原始 512 位数据。
  comparison: 按当前全宽谓词预测屏蔽；未屏蔽时比较对应半块及每 lane dataCheck=~(^byte)，屏蔽时比较 be=0、data=0、dataCheck=全一，并核对每个最终字节加校验位为奇数个 1。
- id: CK-UNUSED
  requirement: R-TXDAT-UNUSED
  stimulus: 在等价历史下成对改变 88 个未留存任务字段或 off[3:0]，并加入改变已读取字段的阳性对照；覆盖空直装和队列路径。
  observation: 比较公开入口握手、两提示、有效整拍和时序。
  comparison: 未留存字段变化不得改变本地公开轨迹，阳性对照必须改变观察；消费者是否需要这些字段仍由 OPEN-DOMAIN-01 承接。
- id: CK-CLASSIFY
  requirement: R-TXDAT-CLASSIFY
  stimulus: 固定 Q 和当前受阻 DAT，逐路改变 valid 与 (mshrTask, channel[1], txChannel[2])，覆盖两组真值表、无效门控以及 0/1/2/3/4 路同时命中。
  observation: 在下一沿前的组合稳定点采两提示，并核对无 A/F、Q 不变且当前 DAT 整拍不受污染。
  comparison: 按当前 RTL 对路 1/2 使用 m?t:c、路 3/4 使用 t&&(c||m)，并对四路贡献普通求和 0..4；明确核对四路命中贡献 4，不沿用历史 4->0 预期。
- id: CK-HINTS
  requirement: R-TXDAT-HINTS
  stimulus: 构造 S=13、14、15、16 及 S=17 的四路命中样本，并比较仅发送槽占用、Q 相同和槽释放窗口；同时检查提示置位时 ready 是否仍由 Q 决定。
  observation: 采两提示和 io_in_ready，沿前/沿后核对 Q 变化。
  comparison: 核对 blockMSHR=(S>13)、blockSinkB=S[4]、S 不包含发送槽、提示不门控 ready；Q=13 四路命中按当前 RTL 期望 (1,1)。
- id: CK-RESET
  requirement: R-TXDAT-RESET
  stimulus: 分别在空闲、满且低拍受阻、已消费低拍且积压且高拍受阻前态，于两个时钟沿之间断言 reset；至少一个前态保持非零分类输入。
  observation: 传播稳定后且下一沿前采 valid、ready、两提示；释放后无输入观察旧拍，再由新事务采两拍。
  comparison: 复位后 valid=0、ready=1、两提示=0；未消费拍和排队项被取消，无重放或额外响应；新事务只匹配新输入。已消费拍保持已消费，RAM 残值不比较。
- id: CK-OPEN-BIND
  requirement: OPEN-BIND-01
  stimulus: 待取得同 commit、DefaultConfig 的父 RTL/实例层次与闭包收据后，追踪任务/状态源、DAT/提示消费者和 clock/reset。
  observation: 记录实际实例路径、每路赋值、握手与提示采纳连接。
  comparison: 集成/交付负责人按当前基线逐项对账；旧实例路径和旧收据不作本轮绑定证据。
- id: CK-OPEN-DOMAIN
  requirement: OPEN-DOMAIN-01
  stimulus: 待取得版本化 CHI 与消费者合同后，针对字段宽度、合法组合、offset/对齐、corrupt/poison、校验及四路贡献语义构造正反例。
  observation: 核对当前输出位、缺失位、消费者实际读取/重拼接，以及当前 0..4 与历史模 4 冲突两侧。
  comparison: 协议/设计负责人核准适用条款和预期后复审；确认前不把端口形状或 RTL 实现当作协议正确性证明。
- id: CK-OPEN-ENV
  requirement: OPEN-ENV-01
  stimulus: 待取得同版本父层调度、源端保持、提示采纳、服务、复位/CDC 和半事务合同或轨迹。
  observation: 检查四路生产可达性、提示采样、ready 服务、复位传播及已消费低拍的后续处置。
  comparison: 父层/平台负责人逐项对账系统可达性、进度和半事务；当前仅保留本地有界测试范围。
- id: CK-OPEN-OBS
  requirement: OPEN-OBS-01
  stimulus: 针对空直装、满装载、并发、跨回卷和复位前态，待取得同基线获批 bind 或结构/属性证据。
  observation: 检查 `_GEN`、三个 FIFO 的 do_enq/do_deq、指针、maybe_full、RAM `W0_en` 与残值，并区分沿前控制/沿后状态。
  comparison: 设计/验证负责人确认物理义务范围并核对直接证据；公开端口不能观察的项保持 OPEN，不用端口现状关闭。
- id: CK-OPEN-VERIFY
  requirement: OPEN-VERIFY-01
  stimulus: 后续在当前基线执行受管构建、smoke、定向、稳定全量及失败复核。
  observation: 记录当前构建身份、精确 nodeid、seed、波形、实际比较、终态和覆盖回执。
  comparison: 逐场景核对功能覆盖与原生 line/branch/toggle，保留真实 FAIL/ERROR/XFAIL/SKIP/UNCERTAIN/INCOMPLETE；历史 110 PASS 不迁移。
```

## 规格复核记录

- 复核日期：2026-12-26。
- 核对范围：逐条对照 `inputs/rtl/TXDAT.sv`、`Queue16_TaskBundle.sv`、`Queue16_DSBeat.sv` 的实际读写与复位路径，复核 8 个 behavior groups、17 条 requirements、19 个 checkpoints 及 `input_inventory.json`、`baseline.json`、`COVERAGE-POLICY.json` 的范围约束。
- 实际修正：为 admit/select/deliver/format/pressure/recover/evidence 行为族及 reset/ingress/capacity/load/beat/stall/header/data/unused/hints 要求补齐此前遗漏的队列实现、顺序保持、两拍输出、屏蔽校验和复位来源行；未改变任何行为目标或验收门限。
- 追溯一致性：17 条 requirements 均归属 behavior_groups，且每条至少有一个 checkpoint；19 个 checkpoints 均仅关联已声明 requirement。五个 open 项继续停留在外部父层、协议、环境、物理观察与当前运行证据边界，未改写成 confirmed 或 PASS。
- 复核结论：当前 `document_mode=derive`，没有可逐物理行审阅的独立输入文档，因此不补造逐行来源映射；现有来源均指向实际 RTL 或输入盘点，保持 `inferred`/`open`，待后续实现与执行阶段取得当前基线新证据。
