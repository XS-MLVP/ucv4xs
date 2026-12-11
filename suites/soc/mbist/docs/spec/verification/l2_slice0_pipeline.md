
# l2_slice0_pipeline 验证规格

## 范围与来源映射

本规格适用于 `public-292ba8ef6 / DefaultConfig` 的 `L2Slice`（`Slice 0.mbistPl`），沿用
[设计主规格](../design/l2_slice0_pipeline.md)和逐行映射 (归档路径：`l2_slice0_pipeline-line-map.md`)中的稳定 ID。
输入盘点绑定 `inputs/rtl/L2Slice.sv` 和启动时接收的 RTL2Spec 设计、质量复核及
`inputs/docs/l2-slice0-mbist-boundary.md`。下表承接设计中五条已验收、依据为 `inferred` 的要求和六个检查点。

| 硬件来源与接收者 | 本级比较与关联 | 证据及适用范围 |
| --- | --- | --- |
| L2Cache MBIST 流水路 1 经 Slice 0 将数组、广播、请求、读写使能及四个载荷字段送到 `mbist_*`。Directory 接路 0，DataStorage 接路 1 | `G-SELECT / P-SELECT / CK-SELECT` 比较控制及资格。`G-PAYLOAD / P-PAYLOAD / CK-PAYLOAD` 比较载荷采样和适配 | 边界文档 9–12 行给出绑零和角色。命令采样、资格及裁剪的候选值取自源设计 97–131 行、RTL 84–138、198–215 行。当前配置的控制器端命令绑零。叶端非零探测与配置可达性分别记账。 |
| Directory、DataStorage 局部返回路径送 `toNextPipeline_0_ack`、`toNextPipeline_1_ack`。两路接收各自 `req`。父级路径接 `mbist_ack` | `G-ACK / P-ACK / CK-ACK` 比较独立采样、扇出与沿间应答 | 边界文档 14–20 行旁证子级 ACK 来自子级采样的 req。源设计 133–149 行、RTL 130、196、200、209 行用于本级电平特征化。阵列提交与上游消费的协议未提供。 |
| Directory 送 `toNextPipeline_0_outdata[147:0]`，DataStorage 送 `toNextPipeline_1_outdata[136:0]`。父级路径接 `mbist_outdata[147:0]` | `G-RETURN / P-RETURN / CK-RETURN` 比较换路及零扩展。`CK-COVER-WAIT` 检查低 ACK 的非活动保持和活动空选 | 边界文档 9–12 行给出宽度、走向及控制器侧无消费者。源设计 151–167 行、RTL 139–144、197 行给出本实现更新规则。返回有效窗、归属和实际消费未证明。 |
| Slice 的时钟、复位网驱动 `clock/reset`。命令清零呈现给 Directory、DataStorage，ACK 和读字呈现给 L2Cache 父级路径 | `G-RESET / P-RESET / CK-RESET` 比较异步断言、复位电平保持和恢复沿 | 源设计 169–185 行、RTL 111–195、196–215 行支撑稳定叶端相位下的清零与读字行为。平台同沿、在途处置与初值策略待确认。 |

控制器许可、L2Cache 多路分发及其他切片属于上游或集成范围。叶端只代驱上表的接口角色。当前配置的实体 ACK、
读回连接可定位至父级路径，控制器侧无人消费。对本级端口的读数仅结清本地比较。

## 采样协议与判据

- **沿前快照 (E_n^-)**：在 `clock=0` 驱动全部输入，保持至上升沿并给传播留出稳定窗。冻结入口字段、
  两路 ACK 和返回，以及从驱动记录导出的沿前状态。上升沿是每次命令、请求或读字的采样事件。
  接口只有采样条件，无 ready 握手、完成脉冲或返回 valid。连续两个采样沿可以覆盖上一组值。
- **沿后快照 (E_n^+)**：待寄存与组合传播稳定，一次采齐 20 个输出和采样标识，再比较。下文两路端口
  后缀均指 `toNextPipeline_{0,1}_*`。该快照记录送给 Directory、DataStorage 和父级路径的稳定电平。
  同时钟的子流水在其上升沿取沿前已呈现的 req，本级刚更新的端口值可供下一上升沿采样。其余字段的实际
  接受或消费时刻按对端合同另验。`req` 或 ACK 高电平按电平比较。单沿请求在下一沿前撤销，
  连续请求则跨两个以上采样沿保持。
- **无沿稳定窗 (W)**：固定 `clock=0`，单改指定输入后取传播稳定读数。单改子 ACK 时只有
  `mbist_ack` 可随先前请求样本组合变化。单改当前请求、数组、广播、使能、入口载荷或子返回，
  命令和寄存读字保持，ACK 仍以已采样请求为门控。reset 上升沿在本窗口异步清命令域并屏蔽 ACK，
  reset 下降沿本身不采样。复位保持用单独的时钟沿检查。
- **合法前态和身份**：输入按端口宽度给定已知二态值。命令域由稳定复位或已逐字段比较的预置沿建立，
  读字保持检查从确定活动沿产生的已知读字起算。每份输入以场景、变体、复位代次及沿序号标识，
  不把数组编号、截短的字段或 ACK 电平当作事务 ID。地址按两份独立位图比较，单位及掩码位的产品意义
  留待目标合同。先冻结本沿预期和读字取值，再把本沿输入加入下一沿的历史。DUT 输出与内部寄存器均不参与计算。
- **判据来源和限制**：下表的查表、固定向量和输入事件历史是独立计算路径。相位和字段规则来自本版
  RTL 及同源接收件，只用于实现特征化（characterization）。结构旁证仅作对端及走向依据。目标许可、
  阵列副作用、ACK 归属和读字消费均需要额外的独立产品依据。

| 比较 | 独立计算方法 | 样本或固定答案 |
| --- | --- | --- |
| 命令与载荷 | 用路归属表 `0x11..0x1a → 0, 0x1b..0x22 → 1` 查完整 6 位编号，其余为空选。输入事件账分别维护最近活动命令、最近活动且非 00 载荷及最近非复位请求。先确定命令资格，再投影字段。无资格路的 array、all、readen、writeen、addr、addr_rd 为零。be、indata 始终按本路宽度可见。 | 广播输入数组 `0x31` 时，路 0 数组呈现 `0x11`，路 1 呈现 `0x31`。无广播且当前仅请求 `0x31` 无法采入。固定载荷见 SC-PAYLOAD-WIDTH。 |
| 请求与 ACK | 按请求样本及当前子 ACK 查真值表。以 `(ack0,ack1)=00,01,10,11` 为列，样本 0 对应 `0,0,0,0`，样本 1 对应 `0,1,1,1`。两路 req 始终等于同一请求样本。 | 样本 1、路 0 单路资格下给 `01`，沿间应答为 1。保持 `01`、仅拉低入口请求时仍为 1。下一沿采样撤销后应答为 0。 |
| 寄存读字 | 先从沿前命令账取数组，再从当前冻结的输入返回快照选一路。当前活动时写宽路的全位图、窄路的无符号零扩展或空选零。非活动时延用独立读字账。没有消费清除、ACK 或使能门槛。 | 示例返回 `D=(1<<147)\|0x55`、`S=(1<<136)\|0xaa`。沿前为路 1 时期待 `S`，其高 11 位为零，即使当前数组已经切到路 0。 |
| 复位 | 用复位事件将三份命令域历史设为零。不写读字账，后续上升沿在命令域已清零时按入口是否活动决定保持或空选写零。 | 已知非零读字、子 ACK 为高时，无沿断言应只清命令域及 ACK。释放后首个活动沿写零，次个活动沿读取首沿数组对应的当前返回。 |

## 参考模型状态与比较域

`LeafModel` 和 `LeafChecker` 共用本规格的 `public-292ba8ef6 / DefaultConfig` 范围。
`inputs/context/baseline.json` 绑定当前 commit 和 top，设计主规格列出本次生成配置与源摘要。
入口和两路返回均准备为已知二态输入，复位先在低相位稳定；初始命令域由原生 fixture 的空闲复位建立。
模型自检从同一命令前提起步，未建立的读字以内部 `None` 表示。

| 依据类别 | 可用作的预期和适用条件 |
| --- | --- |
| 结构旁证 | `inputs/docs/l2-slice0-mbist-boundary.md:9–20` 确认当前 release 的绑零边界、路号、返回连接和 ACK 的对端来源。地址步长、掩码语义、命令许可和目标完成仍需对端合同。 |
| 独立性质与固定答案 | 端口投影按无符号位图交叉核对。仅翻转被某路裁掉的输入位时，该路的相应字段保持，保留该位的一路应变化。137 位无符号量嵌入 148 位时高 11 位为零。对同一条已核对的输入前史改变观测输出只会改变比较结果，模型期望保持固定。这些性质分别以正确的位宽、输入完整性和既定相位域为前提。 |
| 同源特征化 | 入口活动、控制与载荷的更新、请求采样、ACK 汇聚、读字选路、空选和稳定复位，沿用 P-SELECT 至 P-RESET 的 RTL2Spec 条款及源 RTL 位置。固定答案从输入事件及上表归属、位图规则手算，提供独立于执行的对照。产品规则的依据仍为 `inferred` 或 `open`。 |

每一观察的身份在驱动前建立，为测试变体、复位代次、沿序号、相位和连续观察序号。它用于对账本地
观察，数组编码可在任意多个沿重复。checker 在 W 和 E- 核对端口输入与计划驱动一致，在 E+ 核对
沿前、沿后均与同一完整驱动帧一致。只有输入核对成功后才把计划驱动值交给模型。子 ACK 和子返回
是该帧的受控输入。实际输出只进入比较、已比较观察和覆盖路径。

状态分为最近的活动命令、最近的活动且有使能的整组载荷、最近的非复位请求样本和本地读字。
W 的稳定高复位清前三项，保留读字。E- 仅比较旧状态及实时子 ACK。E+ 的活动沿先用旧数组和
该帧的子返回确定读字，再在非复位状态更新命令、载荷和请求。非活动沿保持读字及命令载荷，
非复位时仍采请求。稳定高复位期间只有活动 E+ 能把已清空选择对应的零写入读字，释放窗口本身无采样。

20 个输出每次均采齐。首个活动 E+ 之前只比较其余 19 个输出，读字期望中省略 `mbist_outdata`。
首个活动 E+ 即使写入空选零也建立读字历史。自该观察起，读字在保持、复位和恢复相位都按
148 位比较，checker 单独核对模型返回字段是否符合该域。此域表达测试前史已确定的寄存值。
产品 valid、命令许可、提交、消费、并发复位及四态依次由设计主规格的
`OPEN-RETURN-01`、`OPEN-CTRL-01`、`OPEN-ACK-01`、`OPEN-RESET-01`、`OPEN-X-01` 承接。

## 后续模型自检的手算样本

按下表顺序向新建模型给出明确的 W、E-、E+；同一 E- 和 E+ 使用完全相同的输入。
除注明外，reset=0、all=0、两路 ACK=00，活动采样用 req=1。
固定载荷 `P = Payload(0x16a5, 0x0d3c, 0xa5, (1 << 147) + (1 << 136) + 0x53)`。
E1 写读使能均为 1。E2 和 E3 均为 00 并驱动与 P 不同的全零载荷。
对第 n 个沿，Directory 返回 `D_n = (1 << 147) + 0x10 + n`，
DataStorage 返回 `S_n = (1 << 136) + 0x80 + n`。

| 输入历史 | 手算预期 | 可证伪的错误 |
| --- | --- | --- |
| 初始 W，复位断言和释放 W，以及 E1-。E1 计划采入 `0x1a` 和 P。 | 两路 18 个命令载荷输出和父端 ACK 均为零。四份期望均缺少 `mbist_outdata`。 | 将模拟器初始零写成有效期望、W 或 E- 提前采样。 |
| E1+ | 数组 `(0x1a, 0)`，两路 req=1，ACK=0。路 0 为 `Payload(0x2a5, 0x13c, 0xa5, P.write_data)`，路 1 为 `Payload(0, 0, 1, (1 << 136) + 0x53)`。读字字段首次出现，值为 0。 | 将 ACK=0 当反压、交换两地址、资格屏蔽窄路常显字段，或等到非零读字才扩大比较域。 |
| E2 换 `0x1b`，E3 换回 `0x1a`。 | E2- 仍呈现路 0 和读字 0。E2+ 呈现数组 `(0, 0x1b)`，路 1 呈现 P 的两条全宽地址，读字为 `D_2 = (1 << 147) + 0x12`。E3- 保持 E2+ 的数组和读字，E3+ 呈现 `(0x1a, 0)`，读字为 `S_3 = (1 << 136) + 0x83`，高 11 位全零。 | 取新路会依次得到 S_2、D_3，取上一拍返回会得到 D_1、S_2。低 ACK 或读使能门控会继续给 0。窄路符号扩展会置位高 11 位。 |
| E4 仅请求 `0x31`，再在 W 单抬路 1 ACK，随后在 W 撤销输入 req。 | E4+ 数组仍为 `(0x1a, 0)`，读字保持 S_3，ACK=0。两个 W 的两路 req 均为 1，ACK 均为 1，读字仍保持。 | 域外请求被低 5 位误译码后会把路 0 数组换成 `0x11`，选路过滤 ACK 或直接用入口 req 会误得 ACK=0。 |
| 延续上一行，W 断言 reset，E5 保持 reset 且入口空闲，维持路 1 ACK 高。 | W、E5-、E5+ 的命令域和 ACK 均为零，读字均保持 S_3，并继续比较读字字段。 | 同步清命令会在 W 保留旧值，异步清读字给 0，掩蔽复位读字会遗漏该字段。 |
| 从 E5+ 分成两个历史。甲直接 W 释放。乙先在复位持续时给一个 req=0、all=1、数组 `0x31` 的活动沿，再 W 释放。两路返回均非零。 | 甲释放 W 仍为 S_3。乙活动沿的 E- 为 S_3、E+ 为 0，释放 W 保持 0。两个释放 W 的命令域均为零。释放后依次给活动数组 `0x1b`、`0x1a`，首个 E+ 读字为 0，次个 E+ 取该沿的窄路返回。 | 复位期间禁止更新读字会令乙保持 S_3。释放窗口提前采样或恢复首沿取新路在甲中产生可区分差异。 |
| 另从新模型给 req=0、all=1、数组 `0x31`、载荷 P、双使能，子 ACK=11。用 P 的数据位 137 单翻转作成对对照。 | E+ 数组为 `(0x11, 0x31)`，两路 all=1、req=0、ACK=0，读字为 0。翻转只改变 Directory 的写数据位 137，DataStorage 写数据仍为 `(1 << 136) + 0x53`。 | 仅 req 激活会保留空态，裁剪错端会污染窄路或漏掉宽路的单比特变化。 |

后续模型自检应逐相位与固定答案比较，包含读字字段的存在性。checker 负对照可复用
`tests/test_env.py::test_wrong_expected_rejected` 的域外别名、未选路 ACK、新路返回和异步误清四项，
并补核早期多报读字、定义后漏报读字、输入不符先于预测被拒绝。固定答案由该表及位宽表给出，
与模型预测分别取值。模型自检和受控错误拒绝待后续阶段执行，真实 DUT 对应场景及 `finish()`
对账随各自执行阶段核对。

## 公开事务 API

场景从 `ut_project.transactions` 构造不可变的 `LeafInputs`、`Command`、`Payload` 和
`ChildResponse`，用根 fixture 提供的 `env` 操作真实 DUT。命令字段对应
`mbist_{array,all,req,writeen,readen}` 和四个载荷端口。两个 `ChildResponse` 分别驱动
Directory、DataStorage 的 ACK 与返回。父子连线与控制侧绑零见接收的边界文档第 9–20 行。
事务比较覆盖独立叶端的已知二态电平。配置内运行的产品命令仍需 `OPEN-CTRL-01` 的许可证据。

| 入口 | 准入和默认值 |
| --- | --- |
| `Payload(write_address, read_address, byte_enable, write_data)` | 两地址各 13 位、掩码 8 位、写数据 148 位。填写任意字段即须填齐四个字段。用 `Payload()` 明确构造全零组。 |
| `Command(array, broadcast, request, write_enable, read_enable, payload)` | 数组 6 位，四个控制位默认低。请求或广播为高时须显式给数组，无请求且无广播时可用默认数组 0。任一使能为高时须显式给 `Payload`，两使能均低时未填写载荷表示全零输入。 |
| `ChildResponse(ack, read_data)` | ACK 是 1 位，Directory 读字为 148 位，DataStorage 为 137 位。两个字段各自默认零，ACK 和返回字可独立变化。 |
| `LeafInputs(command, directory, data_storage, reset)` | 缺省是全零命令和两路全零响应，以及已释放的 1 位复位。已提供的分组须是相应的事务类型。每次提交都驱动完整帧，省略的空闲字段会驱动零电平。 |

未知关键字、错误类型和缺失必需项报 `TypeError`，超出无符号位宽报 `ValueError`。数字字段接受
Python 整数，`False/True` 作为 `0/1`。全部 64 个数组编码、低请求广播、双使能、未选路 ACK
和稳定复位期间的活动输入仍可用于既有叶端场景。命令构造中的字段完整性只约束测试激励的显式表达。

| 操作 | 发射、比较与义务 |
| --- | --- |
| `await env.window(frame)` | 校验后登记一个 W 观察。Driver 发射全部 14 个非时钟输入，并等待 `CombStable`。Monitor 冻结首个稳定样本，Checker 比较驱动到达和输出，返回 W 的 `LeafObservation`。该窗口无时钟沿。 |
| `await env.edge(frame)` | 校验帧类型及已建立的稳定复位电平后才登记 E- 与 E+。Driver 发送，Monitor 先取 E- 供比较。Execution 推进一个上升沿，随后取首个稳定 E+。Checker 核对跨沿输入稳定，使用沿前输入历史比较输出。回到低相位后返回 E+ 观察。 |
| `await env.reset(idle)` | 默认用 `LeafInputs()`。在同一次串行操作中分别以 reset=1 和 reset=0 取两个 W 观察，其他电平来自 `idle`。复位保持期间的时钟沿显式用 `edge`。尝试直接用 `edge` 切换 reset 会在发射及登记前报 `ValueError`。 |
| `await env.finish()` | 检查所有登记观察是否按序比较并结清。遗留义务报 `IncompleteObservations`。本操作无驱动、复位或推进时钟。 |

本级发射由实测输入快照确认，上升沿采样与各字段是否更新由比较判定。两路 req、局部 ACK 与寄存读字
均为电平。目标接受和提交继续追踪 `OPEN-ACK-01`，返回有效窗、归属和上游消费继续追踪
`OPEN-RETURN-01`。观察身份只用于本地对账。原生引脚、稳定触发器和时钟操作由环境设施承担，
场景等待上述 API 并检查返回的不可变观察。首个差异或超时保留原有异常。只有通过比较的约定相位
可送功能覆盖，读字尚未建立时为 `None`。

## 后续基础 API 用例的固定输入与判据

阶段 12 从已复位的空选择起步，使用下表连续执行，无需任何额外时钟调用或完整功能模板。
设 `D = (1 << 147) | 0x175`，`S = (1 << 136) | 0x25a`，
`payload = Payload(0x16a5, 0x1a39, 0xa5, D)`。
`d` 为 `LeafInputs(command=Command(array=0x1a, request=1, write_enable=1, read_enable=1, payload=payload),
directory=ChildResponse(read_data=D), data_storage=ChildResponse(read_data=S))`。
用 `dataclasses.replace` 从 `d` 派生 `s`，只改命令数组为 `0x1b`。
`quiet` 从 `s` 换成 `Command()`，保留两路返回；`one_ack` 从 `quiet` 只把 Directory 的
ACK 改为 1。预期由固定值和已发射的输入历史确定，来源适用范围见上面的采样协议。

| 步骤及关联 | 固定答案、合法对照和完成义务 |
| --- | --- |
| `reset()` 后 `window(d)` · SC-RESET-RECOVER / SC-ACK-PHASE | 依次结清两个复位 W 和一个发射 W，沿序号均为 0。两路命令和 ACK 为零，首次活动沿前读字为 `None`。用接下来的 E1 区分稳定发射和采样。 |
| `edge(d)` · SC-SELECT-RANGE / SC-PAYLOAD-WIDTH | E1 结清 E- 和 E+。数组 `(0x1a, 0)`，两路 req 均为 1，ACK 为 0。Directory 载荷为 `Payload(0x2a5, 0x239, 0xa5, D)`，DataStorage 为 `Payload(0, 0, 1, 0x175)`。沿前空选使读字为 0。 |
| `edge(s)`，再 `edge(s)` · SC-RETURN-SWAP | E2 数组切换为 `(0, 0x1b)`，读字为 D。E3 数组保持，读字为补零的 S。每沿均结清 E- 和 E+。新路取值、旧路取值和不更新分别在 E2/E3 有不同结果。 |
| `window(quiet)`，`window(one_ack)`，`edge(one_ack)` · SC-ACK-QUAL / SC-ACK-PHASE | W 均停在 E3，两个 W 的两路 req 均为 1，ACK 分别为 0、1，选择 `(0, 0x1b)` 和读字 S 保持。两个 W 只改变未选路的 ACK。E4 采到撤销后两路 req 和 ACK 均为 0，选择和读字保持。结清两个 W 和 E4 的两份观察，再调用 `finish()`。 |

准入负对照沿用环境自检。以有效 `LeafInputs` 与错误入口类型成对，以显式零字段与省略必需字段
成对，并以 `window` 先改变 reset 的合法历史对照直接用 `edge` 改变 reset。拒绝后的合法操作
应取得连续的观察序号，`finish()` 应没有额外待账。此表引用既有场景和检查点，其中代表样本安排在后续
API 阶段执行，功能覆盖矩阵仍由完整场景承担。

## 定向样本与区分性对照

每组在合法的叶端电气域内重新建立前态。高 ACK、低 ACK、双使能、域外数组、单独广播、未选路 ACK、
沿间人为变化与复位中活动输入均按表列适用范围使用。涉及产品许可的结论由残余项承接。

| 场景及检查点 | 定向样本、历史与相位 | 固定差异及反对照 |
| --- | --- | --- |
| SC-SELECT-RANGE · CK-SELECT | 无广播高请求扫全部 64 个数组编码。每个编码先用另一段的已知非零命令预置。域外样本交替预置路 0 和路 1，固定让 `0x31` 的别名对照从路 1 起步。单独连续跑 `0x19→0x1a→0x1b→0x1c→0x1b→0x1a`，另对照 `0x10/0x11`、`0x22/0x23`、`0x00/0x3f` 及别名 `0x11/0x31`。同拍看两路控制与地址，控制图案取有使能且两地址低位非零。 | 段内有且仅有对应一路呈现，域外保持预置命令。边界排除错误会保留旧路。先裁剪再译码会把 `0x31` 当路 0。独立地包含路 1 的 `0x1f→0x20`，检出错截高位。 |
| SC-SELECT-HOLD · CK-SELECT | 对路 0、路 1、段内广播、域外广播四种已知历史，各重置同一前态后给非广播域外高请求、段内低请求两类非活动沿。当前使能与历史相反、当前数组不等于历史。无沿窗先改数组和广播，随后沿前恢复该样本。 | 两路控制和地址在 (W) 和非活动沿后按历史保持。域外高请求的两路 req 可为 1。误将当前输入直接门控或非活动清零均改变至少一路，其中广播历史会暴露误撤销双路资格。 |
| SC-SELECT-BROADCAST · CK-SELECT | `req=0` 时分别以 `all=1` 装入路 0 段内、路 1 段内和非零域外数组。各取同一当前数组及旧历史的 `all=0` 对照，旧态为与新数组不同的单路命令。 | 高广播沿后两路呈现广播、数组及当前使能，req 均为 0。低广播沿保留旧命令。仅以 req 激活、仅所选一路广播、或将域外广播视为无资格均可区分。 |
| SC-PAYLOAD-ENABLE · CK-PAYLOAD | 使能顺序固定为 `(readen,writeen)`。把 00、01、10、11 分别交叉段内高请求、低请求高广播、域外高请求低广播、段内低请求低广播。每格重新预置四个非零的旧载荷，换用四个字段均不同的新载荷，两路 ACK 一直为 00。活动 00 做双向换路。无沿窗另改四个输入字段。 | 活动 01 和 10 均换整组（单写也换读地址，单读也换写侧字段），11 同样换整组。活动 00 用新资格呈现旧地址，非活动仍呈现旧命令和旧载荷。逐字段采样、ACK 冻结或无沿旁路均有异值对照。 |
| SC-PAYLOAD-WIDTH · CK-PAYLOAD，联合 CK-SELECT | 用广播放开两路，固定向量写址 `0x16a5`、读址 `0x0d3c`、掩码 `0xa5`、数据 `(1<<147)\|(1<<136)\|0x53`。逐次只翻转单字段一位：两地址各自 9、10、12，掩码 0、1、7，数据 136、137、147。另取各字段全零和全一。广播下对照 `0x11/0x31`，末尾关广播做两种单路资格且载荷切片非零。 | 基准路 0 地址 `0x2a5/0x13c`，掩码 `0xa5`、数据全宽。路 1 地址全宽、掩码 1、数据 `(1<<136)\|0x53`。每次翻位仅改变保留该位的输出字段。无资格路地址归零而 be、indata 仍非零。高位截到错误端、两地址串线、资格误屏蔽常显字段均可区分。 |
| SC-ACK-QUAL · CK-ACK | 五份命令历史为路 0、路 1、段内广播双路、域外广播双路、稳定复位后空资格。每份保持当前 `all=0`、当前数组域外，用非活动上升沿分别采请求 0 和 1。每个请求样本在 (E_n^+) 比较扇出和资格，再在 (W) 遍历 ACK 00→01→11→10→00，共 5×2×4 个不同格，末尾 00 再检查下降。 | 本级期望见真值表。保持某个高 ACK 组合再取一次无沿稳定读数以区分保持电平和误整形成脉冲。路 0 的 01、路 1 的 10、空资格的任一单 ACK、广播仅一路 ACK 检出 ACK 资格门控和误用 AND。沿间变高、变低检查组合路径及无累计。 |
| SC-ACK-PHASE · CK-ACK，联合 CK-SELECT/CK-PAYLOAD | 在保持同一单路命令历史时，以 ACK=01 对比入口请求先拉低的无沿窗与非活动撤销沿。然后反向比较重新拉高的无沿窗和再采样沿。另以 ACK=00 连续给两个不同段内活动命令和不同全组载荷。 | 在撤销沿前 ACK/两路 req 保持高，沿后全低。拉高入口在沿前仍低，沿后才恢复。低 ACK 的连续活动沿各自呈现本沿命令和载荷。误用当前请求或将 ACK 当反压均有辨别。 |
| SC-RETURN-SWAP · CK-RETURN | 先以活动沿建立路 0 历史和已知读字，随后 ACK=00 下连续给 `0x1a→0x1b→0x1a→0x1b`，每沿两路用带不同低位序号的已知非零返回。对四个比较沿取 `i=0..3`，路 0 给 `(1<<147)\|(0x10+i)`，路 1 给 `(1<<136)\|(0x80+i)`。换路可用读写 00，另在无沿窗单改两路返回。 | 两次方向转换均在同一快照看到新命令和旧路读字。三步以上带序号使新路、正确旧路、延迟一个返回样本分别可辨。高位图案辨别窄路符号扩展和宽路误截断。无沿窗读字保持。 |
| SC-RETURN-BROADCAST · CK-RETURN | 对旧数组分别属路 0、路 1，重建同一旧数组和不同的非零子返回。用同一命中数组比较正常请求和请求低而广播高的活动沿，读写均取 00。另只改变上一活动沿的广播标记，建立同一旧数组下单路与双路资格，随后以同一活动输入比较。 | 两种活动来源采到同一份旧路返回，新命令资格可不同。样本让选中值、非选路值和两路按位并的结果均不同，检出按广播合并或用读使能、req 门控读字。 |
| SC-RETURN-WAIT-EMPTY · CK-COVER-WAIT，联合 CK-RETURN | 两组均以 ACK=00、已知段内旧路和非零读字起步，各对两旧路执行。保持组的当前 `req=1,all=0` 且数组域外，原选路新返回要与旧读字和零不同。空选组先以广播采入非零域外数组，旧路同时给与旧字不同的非零返回，下一沿改为非广播段内活动输入，两路仍给不同非零返回。 | 保持组仍得旧字并保留原命令资格。广播采入当沿读取旧路非零字且两路命令有资格。下一活动沿写零并呈现新单路命令。检出未命中即清零、提前使用新数组，及以低 ACK 冻结读字。两种结果分别采样。 |
| SC-RESET-CLEAR · CK-RESET | 以段内广播、高请求、使能 11、ACK 至少一路高建立两路命令输出全字段非零（两地址低 10 位非零且不同、be 位 0 高、低 137 位数据非零），并经已知活动沿建立非零读字。低相位拉高 reset，随后在稳定高电平下先走非活动沿，再走活动沿。 | (W) 中 18 个下游命令/载荷输出及父端 ACK 清零，读字保持。复位中非活动沿保持非零字，活动沿写零且命令域仍为零。两路返回保持不同非零。以同样活动输入但未复位的已知旧路对照本地读字。可区分同步才清零、读字误加异步清零与复位期间禁止采样。 |
| SC-RESET-RECOVER · CK-RESET | 从同样的非零前态再跑两组复位历史：一组断言后只经非活动沿以保留非零读字，一组经历活动沿得到零。低相位释放时入口改为活动且新载荷各异，保留高子 ACK，先观测无沿窗。再给域外高请求低广播的非活动沿以独立采样 req，接两次连续命中活动沿。首个命中分别试路 0 和路 1，次沿换路。 | 释放窗口无抢先清字、采样或 ACK 解屏蔽。非活动沿按独立请求与保持规则处理。首活动沿呈现新命令并从沿前空选取零（非零组能区分漏更新）。次沿读首沿建立的路，返回不等于零或当前路。比较只覆盖局部恢复。 |

除 64 个数组值、输入类别×使能及资格×请求×ACK 的小空间逐格定向外，跨字段数据空间用固定端点位、
逐位成对翻转、全零/全一和同拍各路不同图案取样。选位聚焦窄路的保留边界和裁剪高位。
宽字段其余位的任意值组合、长历史和多字段并发不作穷举承诺。后续约束采样记录原生种子、
实际样本和方向，并保留异值、非零预置与旧/新路区分条件。随机抽中与未比较样本均不给覆盖信用。


## 行为类 × 结果域矩阵

`planned` 表示已定义待执行的本级比较。带 `gap` 的格需要下文列出的证据。`na` 按结果由其他行为类承担
或本端口没有这种输出判定。`out-of-domain` 给出承接层。矩阵中的 ID 对应下方机器块。

| 行为类 | 本级更新或呈现 | 本级保持或屏蔽 | 特殊相位与宽度 | 产品或集成终态 |
| --- | --- | --- | --- | --- |
| G-SELECT / 入口活动与已存资格 | planned · SC-SELECT-RANGE、SC-SELECT-BROADCAST：两段、双路及跨段 | planned · SC-SELECT-HOLD：非活动和无沿保持 | planned · SC-SELECT-RANGE、SC-PAYLOAD-WIDTH：完整 6 位分类，两路数组呈现宽度 | gap · SC-GAP-CTRL：许可与舍位合同。out-of-domain · SC-SCOPE-L2：多路分发和其他切片 |
| G-PAYLOAD / 共用载荷 | planned · SC-PAYLOAD-ENABLE：三种非零使能均采整组 | planned · SC-PAYLOAD-ENABLE：非活动、活动 00 与无沿保持 | planned · SC-PAYLOAD-WIDTH：两地址门控、掩码和数据常显、位宽边界 | gap · SC-GAP-CTRL、SC-GAP-ACK：合法布局与目标接受或副作用。out-of-domain · SC-SCOPE-ARRAY：目标实际读写算法 |
| G-ACK / 请求保持与实时子 ACK | planned · SC-ACK-QUAL、SC-ACK-PHASE：扇出、单路与双路 ACK | planned · SC-ACK-QUAL、SC-ACK-PHASE：零样本屏蔽、低 ACK、撤销 | planned · SC-ACK-PHASE：沿间 ACK 传播与跨沿请求。异步屏蔽见 SC-RESET-CLEAR | gap · SC-GAP-ACK、SC-GAP-RETURN：接受、提交、等待及上游消费 |
| G-RETURN / 旧路、读字与空选 | planned · SC-RETURN-SWAP、SC-RETURN-BROADCAST：按旧路采样 | planned · SC-RETURN-SWAP、SC-RETURN-WAIT-EMPTY：无沿、低 ACK 非活动保持 | planned · SC-RETURN-SWAP、SC-RETURN-WAIT-EMPTY：全宽、补零与低 ACK 活动空选 | gap · SC-GAP-RETURN：有效窗、归属及实际消费 |
| G-RESET / 断言、维持及恢复 | planned · SC-RESET-CLEAR、SC-RESET-RECOVER：异步清命令、复位活动沿清读字、恢复重建 | planned · SC-RESET-CLEAR、SC-RESET-RECOVER：已知读字无沿及非活动保持，高子 ACK 屏蔽 | planned · SC-RESET-RECOVER：低相位释放、首沿空选、次沿恢复。gap · SC-GAP-RESET：并发边沿规则 | gap · SC-GAP-RESET、SC-GAP-RETURN：取消或保留、旧返回隔离、首个有效消费 |
| 全部五类 / 未确认相位或执行证据 | gap · SC-GAP-X：四态传播或屏蔽的合法预期未知 | gap · SC-GAP-X：读字未建立前的初值和未知值保持策略未知 | gap · SC-GAP-EXEC：原生执行、覆盖与独立属性证据待后续阶段 | na：本级没有故障、重放或取消输出。相关事务结果由 SC-GAP-ACK、SC-GAP-RESET 等对端观察承接 |

## 完成义务、覆盖门控与一致性核对

1. 每份脚本化样本为预置沿、采样沿和无沿窗分别登记义务。以变体、复位代次、沿序号和观察相位逐项对账，
   一份全通道稳定快照只结清本次对应义务。先验前态，再在同一快照比较应更新和应保持字段、非资格路零值及常显字段。
   预期为保持的位也要实际比较。窗口按各场景规定的沿数和稳定传播窗口有界结束。缺快照、重复相位或漏字段
   均使该样本无法结清，首个差异保留相位、字段和位。等不到未知协议中的提交或消费不设虚构时限。
2. 冻结输入及真实输出快照，沿用同一比较路径做成对自检。正确期望可结清。只替换为表列代表性错误期望时，
   同一个合法样本必须被拒绝，并核对差异字段、相位及覆盖计数无增量。优先固定四个对照：数组 `0x31` 误入路 0，
   仅未选路 ACK 被错误屏蔽，`0x1a→0x1b` 按新数组取读字，复位断言误清已知非零读字。
   这些对照验证比较路径对错误敏感，也用于防止参考模型和预期共同使用裁剪后数组或错误的采样相位。
   真实 DUT 与正确期望不符时保留真实观察，错误期望对照不能给它补信用。
3. 功能覆盖从实际监测到且比较成功的快照采样。输入分箱须先证明该输入及合法前态已到达，响应分箱还要求相应字段
   和阶段义务结清。沿间 ACK 比较在无沿窗采样，其余时序类使用实际沿后或复位无沿快照。同一义务不重复计数。
   对 CK-COVER-WAIT 的非活动保持和活动空选分别记箱，要求 ACK=00、可辨非零历史和正确的 148 位比较。
   初始零、两路返回碰巧相同、预置失败及仅置场景标签均不能记箱。
4. 覆盖目标沿用 `COVERAGE-POLICY.json`：原生 line **99%**、branch **99%**、toggle **90%**。
   正权重功能 group、point、cross 分别默认 **100%**，此规格未声明目标例外。未来功能点应能追到
   数组编码及边界、活动来源×使能、资格历史×请求样本×ACK、换路方向及更新/保持/空选、复位相位及恢复次序。
   场景处置和缺口复核沿用既定策略。真实运行后再审阅实际原生与功能点，不删箱或放宽目标跨过缺口。
5. 后续在既有 `coverage` 或 `tests` 中做一致性自检，从本规格核对五个要求、六个检查点、场景和结果域双向关联，
   验证场景 ID 唯一、矩阵无孤儿、`gap`/`out-of-domain` 有证据缺项或承接方、六项 OPEN 均有处置。
   逐一核对实际收集的 `@pytest.mark.scenario` 和比较/完成记录。结果引用精确 nodeid、同轮签名 run、
   构建身份及种子。自检与标签只提供关联，实际证据由后续执行和审阅阶段产生。

## 保留的 OPEN 与未分类范围

| OPEN | 验证场景和关联检查点 | 缺项、承接方、关闭证据与影响 |
| --- | --- | --- |
| OPEN-CTRL-01 | SC-GAP-CTRL · CK-SELECT、CK-PAYLOAD、CK-ACK、CK-RETURN | 控制器及 L2 集成方提供配置可达、数组编码和许可、连续请求/广播/读写并发、稳定约束及目标舍位合同。按实际生产者复做合法/拒绝对照，才能从电气探测扩大到产品命令结论。 |
| OPEN-ACK-01 | SC-GAP-ACK · CK-ACK、CK-PAYLOAD、CK-COVER-WAIT | Directory、DataStorage 与接口方给出接受/提交、ACK 归属、窗口、等待上限及广播规则。用阵列选择、写使能或可区分读回见证单路、双路和等待情形，另证无资格路无副作用。局部 ACK 电平只关闭本地比较。 |
| OPEN-RETURN-01 | SC-GAP-RETURN · CK-RETURN、CK-COVER-WAIT、CK-ACK、CK-RESET | 下游和控制器提供返回有效窗、请求关联及消费条件，并观察实际接收者以可关联标签或等价见证消费。需覆盖换路、广播、低 ACK 及恢复首个有效消费，当前只能比较读字位图和本地 ACK。 |
| OPEN-RESET-01 | SC-GAP-RESET · CK-RESET、CK-ACK、CK-RETURN | 平台及接口方提供断言/释放合法相位、并发边沿及旧事务的取消或保留规则。跨端对比旧请求、旧返回与新事务，记录撤销、隔离和恢复见证。稳定叶端比较无法裁定整机复位终态。 |
| OPEN-X-01 | SC-GAP-X · CK-SELECT、CK-PAYLOAD、CK-ACK、CK-RETURN、CK-RESET、CK-COVER-WAIT | 平台及接口方定义 X/Z 允许域、未初始化读字和相关初始化宏的适用策略、传播及采样准则，补独立判据与四态见证。首次确定采样前的读字不计值比较。当前只计划已知且稳定的二态样本。 |
| OPEN-EXEC-01 | SC-GAP-EXEC · 全部六个检查点 | 后续执行与审阅阶段完成真实构建和冒烟、参考模型及环境自检、正反对照、逐例义务结清、签名全量和原生/功能覆盖审阅。适用的断言或形式化证据按合同补齐。本阶段只记录场景和计划。 |

当前接收件无法枚举启用配置中生产可达的非零命令、其他广播规则、跨端事务身份及并发复位政策，
这些未分类范围由上述 OPEN 承接。取到独立依据后先更新来源映射与相应矩阵格，再增加可实际核对的场景。
交付时保留真实失败和仍缺证据的范围，硬件验收需要实际执行、适用的独立产品依据、消费者见证及既定覆盖目标。

## 阶段 13 的 pytest 场景映射

每个 active ID 对应一个独立的模板入口，节点位于已登记的 `tests` 测试根，使用真实
`@pytest.mark.scenario` 标记。第三列所有实际观察均来自单个基础节点
`tests/test_api.py::test_fixed_leaf_history` 的阶段 12 定向回执。该节点请求种子为 1，实测结清
5 个 W、4 个 E- 和 4 个 E+，结果 1 PASS。表中的代表步骤仅按该回执的原始选择和输入版本计入基础子集。
同节点首次运行的 FAIL/call 来自手算期望构造缺少显式 `array=0`。原失败与更正后的结果均保留。
阶段 12 定向回执 (归档路径：`../../../results/20261209T105209Z-03cdf459/receipt.json`) ·
初次失败记录 (归档路径：`../../../results/20261209T105110Z-d716f8be/cases.json`)

| Active 场景 | 阶段 13 模板节点 | 阶段 12 已观察的基础子集 | 14.1 批量实现责任 |
| --- | --- | --- | --- |
| `SC-SELECT-RANGE` | `tests/test_leaf_scenarios.py::test_select_array_ranges` | E1/E2 的 `0x1a→0x1b` 单路呈现 | 扫 64 编码，补两方向相邻换路、其它端点、`0x31` 别名及 `0x1f→0x20`。 |
| `SC-SELECT-HOLD` | `tests/test_leaf_scenarios.py::test_select_holds_four_histories` | — | 四种旧命令历史 × 两类非活动输入，比较 W 和上升沿后的两路保持。 |
| `SC-SELECT-BROADCAST` | `tests/test_leaf_scenarios.py::test_select_broadcast_with_low_request` | — | 低请求时逐个对照两段和域外数组的高、低广播，检查资格及控制投影。 |
| `SC-PAYLOAD-ENABLE` | `tests/test_leaf_scenarios.py::test_payload_enable_cross_and_zero_enable_switches` | — | 四类活动条件 × 四种使能，补活动 00 双向换路及无沿载荷变化。 |
| `SC-PAYLOAD-WIDTH` | `tests/test_leaf_scenarios.py::test_payload_width_bit_pairs_and_unqualified_route` | E1/E2 的双使能定值、两路地址选择及常显字段 | 逐字段单翻位、零/全一、高数组位及两种单路资格对照。 |
| `SC-ACK-QUAL` | `tests/test_leaf_scenarios.py::test_ack_truth_table_across_qualification_histories` | 路 1 单路历史下，W 比较 `00→10` 的未选路 ACK | 五种资格 × 两个请求样本 × 四个 ACK 值，补高电平重复及下降。 |
| `SC-ACK-PHASE` | `tests/test_leaf_scenarios.py::test_ack_request_edges_and_low_ack_updates` | W 撤销入口 req 后保持两路 req，未选路 ACK 拉高可传递。E4 采样撤销。低 ACK 的 E1/E2 换数组，载荷输入相同 | 补请求恢复 W/采样沿，并用两份不同载荷检查连续低 ACK 更新。 |
| `SC-RETURN-SWAP` | `tests/test_leaf_scenarios.py::test_return_uses_old_route_and_current_tagged_frame` | E2 `0x1a→0x1b` 取 D，E3 同路取补零 S。子返回输入未换标签 | 连续双向换路、每沿两路返回字异值带序号，以及只改子返回的 W。 |
| `SC-RETURN-BROADCAST` | `tests/test_leaf_scenarios.py::test_return_broadcast_uses_one_old_array_route` | — | 旧数组取两路，分别比较新活动来源和旧广播状态，区分单路返回与合并。 |
| `SC-RETURN-WAIT-EMPTY` | `tests/test_leaf_scenarios.py::test_return_low_ack_nonactivity_holds_then_active_empty_clears` | — | 从两路非零旧字分别比较低 ACK 非活动保持和活动空选写零，中间核对广播采入沿。 |
| `SC-RESET-CLEAR` | `tests/test_leaf_scenarios.py::test_reset_clears_command_and_retains_or_updates_read_word` | — | 非零命令和读字前态，比较稳定复位断言、非活动和活动沿及未复位对照。 |
| `SC-RESET-RECOVER` | `tests/test_leaf_scenarios.py::test_reset_release_recovers_from_held_and_cleared_words` | 初始空闲复位断言/释放 W，普通首个活动沿读字为 0 | 复位前已知非零读字，交叉复位中保留或清零、活动释放 W、非活动请求沿、首两活动沿及双向换路。 |

阶段 14.1 按模板的确定性边界、矩阵和历史参数化，保留变体身份。逐份用 `LeafInputs` 调用根
`env` fixture 的 `window`、`edge`，把固定答案同实际采样对齐，通过既有 `LeafChecker`
结清 W、E-、E+ 后调用 `finish()`。以同一份合法快照验证正确预期结清、错误预期在指定比较点被拒绝且不给覆盖信用。
实施这些比较后移除相应的 `assert False, "Not implemented"`，用真实收集和运行回执核对参数化节点、选择与结果。
阶段 13 的模板、标记及收集只提供关联。六项 OPEN 及原有 deferred、out-of-domain 的处置沿用前文和下方机器块。

```yaml
kind: verification
dut: l2_slice0_pipeline
behavior_matrix:
  - scenario: SC-SELECT-RANGE
    outcome: "无广播数组段内单路、域外保持与相邻跨路"
    status: planned
  - scenario: SC-SELECT-HOLD
    outcome: "非活动上升沿和无沿窗口保持沿前命令资格"
    status: planned
  - scenario: SC-SELECT-BROADCAST
    outcome: "低请求广播装入段内或域外数组并同时呈现两路"
    status: planned
  - scenario: SC-PAYLOAD-ENABLE
    outcome: "活动非零使能整组装载，活动 00 换路及非活动保留旧组"
    status: planned
  - scenario: SC-PAYLOAD-WIDTH
    outcome: "两路裁剪边界与无资格路常显字段"
    status: planned
  - scenario: SC-ACK-QUAL
    outcome: "五种资格历史下两路请求扇出与四个实时 ACK 组合"
    status: planned
  - scenario: SC-ACK-PHASE
    outcome: "请求撤销及恢复跨沿采样，低 ACK 不阻拦相邻活动沿"
    status: planned
  - scenario: SC-RETURN-SWAP
    outcome: "连续双向换路读取旧路，低 ACK 宽窄适配及沿间保持"
    status: planned
  - scenario: SC-RETURN-BROADCAST
    outcome: "广播与命令资格不改变沿前数组对应的实际取值"
    status: planned
  - scenario: SC-RETURN-WAIT-EMPTY
    outcome: "低 ACK 下非活动保持、广播装入域外及活动空选写零"
    status: planned
  - scenario: SC-RESET-CLEAR
    outcome: "复位无沿清命令，稳定高电平的非活动保持与活动写零"
    status: planned
  - scenario: SC-RESET-RECOVER
    outcome: "低相位释放无采样，首个活动沿空选，第二活动沿按新历史读回"
    status: planned
  - scenario: SC-GAP-CTRL
    outcome: "生产可达的命令编码、时序及裁剪许可"
    status: gap
    reason: "当前绑零配置缺独立命令合同。OPEN-CTRL-01 由控制器及 L2 集成方提供启动时可核验的本地合同、配置激活证据与目标布局。"
  - scenario: SC-GAP-ACK
    outcome: "目标接受或提交、ACK 归属及广播完成"
    status: gap
    reason: "OPEN-ACK-01 缺 Directory、DataStorage 及接口方的目标接受与提交见证、归属窗口、等待及广播规则。"
  - scenario: SC-GAP-RETURN
    outcome: "返回有效窗、事务关联与接收方消费"
    status: gap
    reason: "OPEN-RETURN-01 缺上下游返回有效、请求关联和消费依据。当前基线的控制侧 ACK 和读回无消费者。"
  - scenario: SC-GAP-RESET
    outcome: "并发复位、生效窗、在途处置及旧返回隔离"
    status: gap
    reason: "OPEN-RESET-01 缺平台和上下游的复位相位及在途处置合同。"
  - scenario: SC-GAP-X
    outcome: "四态及首次确定采样前的读字"
    status: gap
    reason: "OPEN-X-01 缺各检查点适用的 X/Z、初始化配置及采样规则，需平台和接口方确认并提供四态见证。"
  - scenario: SC-GAP-EXEC
    outcome: "六检查点的真实运行、覆盖与适用属性证据"
    status: gap
    reason: "OPEN-EXEC-01 涉及全部五条要求和六个检查点，后续构建、执行与审阅阶段承接。当前为场景计划。"
  - scenario: SC-SCOPE-L2
    outcome: "L2Cache 五路分发、其他 Slice 与不同启用配置"
    status: out-of-domain
    reason: "L2 集成和相应 Slice 验证承接，本级切点只见已到 Slice 0 的一路命令。生产可达许可仍保留 OPEN-CTRL-01。"
  - scenario: SC-SCOPE-ARRAY
    outcome: "Directory 与 DataStorage 内部阵列读写算法"
    status: out-of-domain
    reason: "目标方承担实际阵列读写算法与数据保持。本级已呈现字段的接受和副作用证据仍见 OPEN-ACK-01。"
scenarios:
  - id: SC-SELECT-RANGE
    requirement: P-SELECT
    stimulus: "L2Cache 路 1 在稳定释放后驱动 mbist_array[5:0]、mbist_req=1、mbist_all=0 和非零使能载荷。由可辨旧路预置后扫 64 编码，另给连续边界换路。"
    expected: "段内按完整编号选一路并呈现宽度适配后的命令和地址。域外保持已预置命令。两路 req 都取当前沿样本。"
    oracle: "CK-SELECT。用固定区间表、沿前入口事件账及位宽投影计算，限本实现特征化。"
    completion: "每个预置及扫值或跨路上升沿后比较 Directory 和 DataStorage 两路命令、地址及 req，核对每个 6 位编码、端点和跨路次序的义务。"
    status: active
  - id: SC-SELECT-HOLD
    requirement: P-SELECT
    stimulus: "L2Cache 路 1 分别建立两种单路和两种广播历史。在低时钟相位改 mbist_array 和 mbist_all 取无沿快照，再以域外高请求或段内低请求、低广播及相反使能形成非活动上升沿。"
    expected: "控制和地址仍来自旧历史。独立请求样本只在上升沿更新。"
    oracle: "CK-SELECT 与 CK-ACK。用上个活动命令、载荷与当前请求沿前输入计算。"
    completion: "按四份旧历史及两类非活动输入对账，在无沿窗和上升沿后检查 Directory、DataStorage 端口。"
    status: active
  - id: SC-SELECT-BROADCAST
    requirement: P-SELECT
    stimulus: "L2Cache 路 1 在已有可辨单路前态后，给 mbist_req=0、分别取两段及非零域外的 mbist_array。其余入口固定，以 mbist_all=1 和 0 重建同一前态做上升沿对照。"
    expected: "高广播采样使两路有资格，数组按 5/6 位呈现，两路 req 仍为零。低广播保留旧命令。"
    oracle: "CK-SELECT。按广播活动及预置输入事件计算，限叶端电气可驱动探测。"
    completion: "两路接收端稳定窗比较 array、all、readen、writeen、addr、addr_rd 及 req。逐一结清段内两路和域外对照。"
    status: active
  - id: SC-PAYLOAD-ENABLE
    requirement: P-PAYLOAD
    stimulus: "L2Cache 路 1 在四字段非零旧载荷上交叉入口活动来源与读写 00/01/10/11。mbist_be、mbist_addr、mbist_indata、mbist_addr_rd 换异值，低子 ACK 下将活动 00 双向换路，另单改沿间载荷。"
    expected: "活动 01/10/11 更新四字段。活动 00 按新资格显示旧地址，非活动保持旧组。常显字段保持宽度投影且无沿间旁路。"
    oracle: "CK-PAYLOAD。按输入事件找最近活动且非 00 的完整样本，双使能及连续覆盖属于叶端特征化。"
    completion: "每一交叉点及无沿对照收齐 Directory、DataStorage 的两地址、be、indata 和命令资格比较，核对双向 00 换路。"
    status: active
  - id: SC-PAYLOAD-WIDTH
    requirement: P-PAYLOAD
    stimulus: "L2Cache 路 1 广播并给已知读或写使能。对两地址位 9/10/12、掩码位 0/1/7、写数据位 136/137/147 做单字段逐位对照，加全零、全一、数组 0x11/0x31 和两种单路资格。"
    expected: "固定向量投影符合两路各自位宽，保留位变化精确反映到对应字段。无资格路地址为零、be 和 indata 仍呈现所保留位。"
    oracle: "CK-PAYLOAD 联合 CK-SELECT。固定基准向量加输入位图投影，限物理位宽特征化，产品舍位见 SC-GAP-CTRL。"
    completion: "每次采样沿后同时比较 Directory、DataStorage 各自阵列编号、两地址、掩码和写数据，明确翻位前后的差异。"
    status: active
  - id: SC-ACK-QUAL
    requirement: P-ACK
    stimulus: "L2Cache 路 1 依次用稳定复位、单路和两种广播建立五种历史。用非活动上升沿分别采 mbist_req=0/1 并保持资格。Directory 与 DataStorage 的 ACK 返回角色在无沿窗送 00、01、11、10、00。"
    expected: "两路 req 等于上升沿请求。采样请求为 0 时汇聚为 0，为 1 时任一子 ACK 可使父端 ACK 为 1，资格不改变电平规则。"
    oracle: "CK-ACK。独立请求事件账与两行固定真值表，沿间及未选路 ACK 的产品时序待确认。"
    completion: "每种历史结清两路请求及资格对账和八个父端 mbist_ack 组合，另核对回到 00 的下降，无沿窗比较后才记有关覆盖。"
    status: active
  - id: SC-ACK-PHASE
    requirement: P-ACK
    stimulus: "Directory 和 DataStorage 返回端保持 ACK=01。L2Cache 路 1 在已知单路历史下先沿间拉低 mbist_req，再走非活动采样沿，反向重做。另在 ACK=00 送两组不同活动命令及载荷。"
    expected: "当前请求只在上升沿改变两路 req 和 ACK 门控。低 ACK 两个活动沿仍依次呈现两份命令和载荷。"
    oracle: "CK-ACK，联合 CK-SELECT 与 CK-PAYLOAD。用输入相位账、真值表和独立事件序列判定。"
    completion: "父端稳定窗核对 ACK 撤销/恢复，Directory 和 DataStorage 在相同窗口核对 req，低 ACK 连续沿核对两路全部相关命令和载荷。"
    status: active
  - id: SC-RETURN-SWAP
    requirement: P-RETURN
    stimulus: "L2Cache 路 1 预置路 0 后连续驱动数组跨 0x1a/0x1b。子端在各沿前稳定提供不同带序号返回，ACK=00，读写可为 00。另在无沿窗单改子返回。"
    expected: "沿后新命令和旧路读字同时出现。路 0 保留 148 位，路 1 高 11 位为零且低 137 位原样。沿间返回变化保持旧读字。"
    oracle: "CK-RETURN。用旧命令账和沿前返回输入标签选值，以固定高位图案区分错路和扩展。"
    completion: "每个预置和跨路采样沿后核对两路命令及父端 mbist_outdata，结清两个切换方向、位宽和无沿保持。"
    status: active
  - id: SC-RETURN-BROADCAST
    requirement: P-RETURN
    stimulus: "给定旧数组分属两路及不同子返回。L2Cache 路 1 以同一命中数组对照非广播高请求、低请求高广播，在两个前史中再单独改变所采旧广播状态。读写均为 00。"
    expected: "相同旧数组和返回产生相同父端读字。有广播时可改变两路命令资格。读字来自单路，和两路拼合结果不同。"
    oracle: "CK-RETURN。按沿前数组账从两条子输入取一个带标签的值，限本地采样。"
    completion: "在各活动上升沿后，比较 Directory、DataStorage 的命令资格及父端读字，四类前提须在各自对照中显现。"
    status: active
  - id: SC-RETURN-WAIT-EMPTY
    requirement: P-RETURN
    stimulus: "ACK 均低，从两种已知段内旧路与非零读字分别取前态。L2Cache 路 1 先用无广播域外高请求对照保持，另用高广播采入域外数组并接段内活动沿。子端给与旧读字不同的非零返回。"
    expected: "第一组保持旧字。第二组广播沿先读旧路，下一活动沿从旧空选写零并呈现新命令。"
    oracle: "CK-COVER-WAIT 联合 CK-RETURN。用旧命令账和返回快照计算，以同一低 ACK 及非零历史区分。"
    completion: "父端逐位核对非零保持、广播沿旧路与下一沿写零，并核对两路资格。局部义务完成后分别给保持、空选记箱。"
    status: active
  - id: SC-RESET-CLEAR
    requirement: P-RESET
    stimulus: "L2Cache 路 1 与两子端分别建立双路非零命令和非零读字及高 ACK。Slice 复位网在 clock=0 拉高 reset，在稳定高电平中分别施加非活动与活动上升沿。"
    expected: "断言后向两个子端的 18 项输出及父端 ACK 清零。读字在断言窗口和非活动沿保持，活动沿从空选写零。"
    oracle: "CK-RESET。命令零常量与独立读字账，稳定相位下的实现特征化。"
    completion: "收齐断言前后、复位保持的两个上升沿及未复位对照的端口快照，比较规定清零、保持和活动写零。"
    status: active
  - id: SC-RESET-RECOVER
    requirement: P-RESET
    stimulus: "Slice 复位网在 clock=0 稳定释放，分别从读字保持非零和复位活动沿已写零的历史出发。L2Cache 路 1 给非活动沿及连续两个跨路活动沿，子端保持高 ACK 并提供异值返回。"
    expected: "释放无沿窗无采样，非活动沿处理独立请求并保持命令和读字。首活动沿呈现新命令且读字为零，第二活动沿读首沿数组对应的返回。"
    oracle: "CK-RESET。零命令初态与释放后输入序列计算恢复，限本地恢复观察。"
    completion: "检查 Directory、DataStorage 的所有命令输出和父端 ACK/读字。在释放窗口、非活动沿及首尾两个活动沿逐一结清，并覆盖两种恢复方向。"
    status: active
  - id: SC-GAP-CTRL
    requirement: P-SELECT
    stimulus: "取得配置合同后从真实 L2Cache 路 1 发出可核对的受许可命令并设计拒绝对照。"
    expected: "等待完整编码、许可和可舍位规则后定义。"
    oracle: "缺独立控制器及目标字段合同。"
    completion: "对生产者、DUT 与目标的实际采样逐项追溯，核对合法及拒绝场景与字段含义。"
    status: deferred
    reason: "当前绑零配置缺独立命令合同。OPEN-CTRL-01 由控制器及 L2 集成方提供启动时可核验的本地合同、配置激活证据与目标布局。"
  - id: SC-GAP-ACK
    requirement: P-ACK
    stimulus: "合同确认后以被许可的单路、双路、延迟及拒绝条件驱动父端与实际目标。"
    expected: "待定义可关联的接受、提交与无副作用预期。"
    oracle: "缺独立对端协议和目标观测。"
    completion: "核对实际目标选择、写使能或可区分读回与本级端口，同时检查无资格路和等待对照。"
    status: deferred
    reason: "OPEN-ACK-01 缺 Directory、DataStorage 及接口方的目标接受与提交见证、归属窗口、等待及广播规则。"
  - id: SC-GAP-RETURN
    requirement: P-RETURN
    stimulus: "上下游确认配置、合法换路/等待/恢复及返回条件后，用可区分请求和返回形成对照。"
    expected: "待定义由实际接收者消费的字、关联及相位。"
    oracle: "缺独立有效性合同及实际消费者见证。"
    completion: "使用标签或等价见证结清换路、广播、低 ACK 与复位后首个有效消费。"
    status: deferred
    reason: "OPEN-RETURN-01 缺上下游返回有效、请求关联和消费依据。当前基线的控制侧 ACK 和读回无消费者。"
  - id: SC-GAP-RESET
    requirement: P-RESET
    stimulus: "平台、控制器、Directory 与 DataStorage 确认并发断言/释放合法窗口和在途历史后构造对照。"
    expected: "待区分接受、取消或保留，以及合法恢复行为。"
    oracle: "缺独立平台复位及对端终态规则。"
    completion: "实际观察旧请求、旧返回和新事务的生效相位及终态，补跨端隔离与恢复证据。"
    status: deferred
    reason: "OPEN-RESET-01 缺平台和上下游的复位相位及在途处置合同。"
  - id: SC-GAP-X
    requirement: P-RESET
    stimulus: "确认允许的四态输入或初始化组合与有效相位后建立对应前史。"
    expected: "等待 X/Z 和未初始化读字的独立期望。"
    oracle: "缺平台和接口方四态策略，现有特征化仅比较已知二态。"
    completion: "用四态执行证据进行全端口及相关相位对照，覆盖确认的传播与屏蔽条件。"
    status: deferred
    reason: "OPEN-X-01 缺各检查点适用的 X/Z、初始化配置及采样规则，需平台和接口方确认并提供四态见证。"
  - id: SC-GAP-EXEC
    requirement: P-RETURN
    stimulus: "按 active 场景在登记的真实 DUT 接口施加定向样本与正反对照。"
    expected: "逐项产生实际可核对的比较、义务、功能覆盖和原生覆盖记录，保留真实失败。"
    oracle: "用各场景注明的期望依据，产品通过判据受相应 OPEN 约束。"
    completion: "登记真实构建、冒烟和签名全量、精确节点、覆盖及 gap 审阅，适用属性证据按合同补齐。"
    status: deferred
    reason: "OPEN-EXEC-01 涉及全部五条要求和六个检查点，后续构建、执行与审阅阶段承接。当前为场景计划。"
  - id: SC-SCOPE-L2
    requirement: P-SELECT
    stimulus: "由 L2 集成环境在生产者侧触发各目标切片命令。"
    expected: "按各配置合同核对端到端分发及对应切片。"
    oracle: "需 L2Cache 配置合同及真实层次采样。"
    completion: "由 L2 集成在各目标接口取证。"
    status: out-of-domain
    reason: "L2 集成和相应 Slice 验证承接，本级切点只见已到 Slice 0 的一路命令。生产可达许可仍保留 OPEN-CTRL-01。"
  - id: SC-SCOPE-ARRAY
    requirement: P-PAYLOAD
    stimulus: "由 Directory 与 DataStorage 的目标验证驱动合法读写。"
    expected: "按目标存储布局及操作合同判定阵列读写。"
    oracle: "需目标阵列规格及独立数据或选通信号。"
    completion: "由目标验证取得选通、写使能及可区分读回证据。"
    status: out-of-domain
    reason: "目标方承担实际阵列读写算法与数据保持。本级已呈现字段的接受和副作用证据仍见 OPEN-ACK-01。"
```


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### L2Slice — Verification spec

状态：`public-292ba8ef6 / DefaultConfig` 的 RTL2Spec 已由 Master 验收
（`task-000024`，`output-master-20261208/validation.json` SHA-256
`c0bada52044a409c00be7cd2c0264e4279dab6b2eeaddefd5f277fe693cbf9d5`）。
正式 ToffeeUT 尚未启动。

#### 范围与假设

[设计规格](../design/l2_slice0_pipeline.md)给出公开端口与采样相位。
driver 分别驱动父端命令和两个子端应答；monitor 记录复位传播窗及沿前/沿后
的稳定快照；checker 从输入历史计算选择、载荷和读字，不读 DUT 寄存器作预期。
用对照区分新旧选路、组合 ACK 和真正提交。下表的 RTL 观察是检测假设，
不作为独立产品规范。

#### 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|
| `P-SELECT` / `FC-SELECT` | 两路数组首末、相邻越界、请求撤销和广播优先；明确先前选路 | 本版路由与选择式；产品输入域待确认 | `CK-SELECT`：对照两路资格与非活动保持 | `CASE-SELECT` / `COV-SELECT` |
| `P-PAYLOAD` / `FC-PAYLOAD` | 00/01/10/11、两类地址边界、掩码 0/1/7 位和数据 136/137/147 位 | 端口位宽与输入账；11 的产品合法性待确认 | `CK-PAYLOAD`：核对截断、地址门控及常显字段 | `CASE-PAYLOAD` / `COV-PAYLOAD` |
| `P-ACK` / `FC-ACK` | 两路 ACK 四组合、未选路、广播双选、沿间变换和跨沿撤销 | 公开请求样本及 OR 真值；提交协议待确认 | `CK-ACK`：分开检查请求扇出与组合汇聚 | `CASE-ACK` / `COV-ACK` |
| `P-RETURN` / `FC-RETURN` | 两路返回值可区分、切换历史、非活动保持、广播写入空选择后再给活动沿 | 沿前输入历史及位宽零扩展；消费窗口待确认 | `CK-RETURN`、`CK-COVER-WAIT`：比较沿前来源与沿后读字后计覆盖 | `CASE-RETURN` / `COV-RETURN` |
| `P-RESET` / `FC-RESET` | 先建立非零命令与读字，低相位断言/释放，交叉活动并观察恢复首两沿 | 稳定相位的命令复位语义；并发边沿平台规则待确认 | `CK-RESET`：观察资格清除、旧读字保持和恢复取样 | `CASE-RESET` / `COV-RESET` |

#### 完成条件与缺口

- `OPEN-CTRL-01`：本版绑零不是独立叶级合法域；控制器命令、广播和并发仍待确认。
- `OPEN-ACK-01`、`OPEN-RETURN-01`：需要目标提交、返回关联和上游消费的协议与见证。
- `OPEN-RESET-01`、`OPEN-X-01`：需要平台复位并发、在途撤销和四态判定策略。
- `OPEN-EXEC-01`：原显式失败 smoke 为 `test_l2_slice_smoke.py`。
  增量还需原生构建、合法定向、签名全量、覆盖审阅和最终 Checker；
  规格验收与 schema2 结构检查都不关闭此项。

#### 接入状态（2026-11-16）

`mbist/l2_slice0_pipeline` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。

## Schema2 入库与复验

- [RTL2Spec 来源逐行映射](l2_slice0_pipeline-line-map.md) 保留规格段落与原证据的对应关系。
- 来源：Master `8800` / `task-000097` / `dee2ca122f8d4f7aae4b684ca0efa156`，签名全量 `results/20261210T014128Z-09f7119d`。
- Master 项目语义：`INCOMPLETE`；功能覆盖 100.0% 仅适用于已登记计分范围。未确认要求和排除项保持原结论。
- [来源清单](../../../manifest/l2_slice0_pipeline-ucagent.json) 保存收据哈希、逐节点结果和迁移关系。测试入口为当前 suite 的 `ucv run --dut`，历史单项目入口仅用于说明原运行。
