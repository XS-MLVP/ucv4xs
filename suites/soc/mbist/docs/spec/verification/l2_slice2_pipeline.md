
# l2_slice2_pipeline 验证规格

## 范围、依据与版本

本规格面向 `public-9b0eeb0a5 / DefaultConfig` 的 `mbist/l2_slice2_pipeline`（叶级 top `L2Slice_2`，当前 RTL SHA-256 `ebaba4af45fb99bdfab0a2151765a438d32efdbfc8ab12f5d790c69b53ba918b`，217 个物理行）。当前输入盘点为 `derive` 且没有独立设计/协议文档，`confirmed` 依据为 0；下述 `P-*` 预期全部是来自当前设计规格与 RTL 的 `inferred` 候选关系，只能定义已知值叶级诊断，不能作为独立产品正确性 oracle。六个 `OPEN-*` 项继续保留为未证明范围。

本规格覆盖当前设计规格的 9 个行为族、12 条要求和 12 个检查点。所有场景均以真实硬件端口、沿前历史、上升沿采样或组合传播、以及可观察输出描述；`SC-*` 是验证合同中的场景身份，不是测试 API 名。`planned` 只表示后续必须执行和比较，不等于 `PASS`；本阶段没有运行 DUT，也没有动态通过结论。

## 历史复用与当前 RTL 复核

`previous_project` 仅作只读参考，其基线为 `public-292ba8ef6 / DefaultConfig`，旧 RTL 哈希与当前不同，旧回执、旧包和旧覆盖不能作为当前基线证据。旧交付记录 25 个 PASS，但整体终态为 `INCOMPLETE`：11 条旧要求均未获独立确认，6 个 OPEN 和 6 个静态候选保留；旧交付中没有真实 `FAIL`、`ERROR`、`XFAIL`、`SKIP` 或 `UNCERTAIN` 用例，不能据此补造失败。

按当前 217 行 RTL 重新核实后，沿用以下稳定候选身份，均保持“未确认”，不转为当前 PASS：

| 稳定候选 | 当前 RTL 位置 | 当前场景承接 | 复核结论 |
| --- | --- | --- | --- |
| `S-RETAINED-CMD` | `inputs/rtl/L2Slice_2.sv#L124-L136` | `SC-SELECT-KNOWN`、`SC-PAYLOAD-KNOWN` | `activated=0` 的非复位沿保持命令和载荷历史；是否等同产品合法保持仍由 `OPEN-CTRL-01` 承接。 |
| `S-LANE0-ADDR` | `inputs/rtl/L2Slice_2.sv#L198-L206` | `SC-PAYLOAD-KNOWN` | 路 0 导出数组低 6 位、两个地址低 10 位；高 3 位消费者语义未证明，归 `OPEN-DATA-01`。 |
| `S-LANE1-PAYLOAD` | `inputs/rtl/L2Slice_2.sv#L207-L215` | `SC-PAYLOAD-KNOWN` | 路 1 只导出 `be[0]`、`indata[136:0]` 和完整 13 位地址；裁剪位语义归 `OPEN-DATA-01`。 |
| `S-OTHER-ACK` | `inputs/rtl/L2Slice_2.sv#L196,L200,L209` | `SC-ACK-KNOWN` | 两路实时 ACK 的 OR 与采样 `req` 相与，未取得传播资格的路仍可贡献；真实接受和消费归 `OPEN-ACK-01`。 |
| `S-RETURN-PHASE` | `inputs/rtl/L2Slice_2.sv#L139-L144,L197` | `SC-RETURN-KNOWN` | 活动上升沿用沿前 `arrayReg` 选路，同沿新命令只影响后续沿；返回有效性和身份归 `OPEN-DATA-01`。 |
| `S-RESET-RETURN` | `inputs/rtl/L2Slice_2.sv#L111-L144,L180-L190` | `SC-RESET-KNOWN` | 异步 `reset` 清零命令寄存器但不清除 `pipelineDataOutReg`；平台取消与恢复归 `OPEN-RESET-01`，初值规则归 `OPEN-X-01`。 |

相对旧交付，当前设计规格新增固定接口要求 `P-INTERFACE`，并明确 `all=1` 且 `req=0` 仍可形成活动沿、广播两路命令传播，但 `all` 不改变沿前数组对回读来源的选择。本规格相应新增 `SC-INTERFACE-KNOWN`，并把该交叉纳入选择、载荷、ACK、回读和复位场景；旧 `SC-*` ID、OPEN ID 与静态候选 ID 均保留。

## 角色、真实信号与观察窗

| 角色 | 真实端口与职责 |
| --- | --- |
| 平台替代端 | 独占驱动 `clock` 和 `reset`。复位断言、保持与释放安排在可区分的非采样相位，不把测试调度解释为产品复位合同。 |
| 父侧 MBIST 控制器替代端 | 驱动 `mbist_array[6:0]`、`mbist_all`、`mbist_req`、`mbist_writeen`、`mbist_readen`、`mbist_be[7:0]`、`mbist_addr[12:0]`、`mbist_addr_rd[12:0]`、`mbist_indata[147:0]`。父侧监视器观察 `mbist_ack` 与 `mbist_outdata[147:0]`。 |
| 两路目标侧替代端与监视器 | 分别驱动 `toNextPipeline_0_ack`、`toNextPipeline_1_ack` 及 `toNextPipeline_0_outdata[147:0]`、`toNextPipeline_1_outdata[136:0]`；分别观察本路 `array/all/req/writeen/readen/be/addr/addr_rd/indata` 全部 9 个输出。路 0 的数组为 6 位、两地址各 10 位、掩码 8 位、数据 148 位；路 1 的数组为 7 位、两地址各 13 位、掩码 1 位、数据 137 位。 |

`PRE` 指上升沿前、时钟低且全部输入求稳后的输入快照；`POST` 指同一上升沿后寄存器更新和组合输出求稳后的全通道输出快照。`MID` 指不跨时钟沿的沿间变化窗，用于区分组合传播与寄存保持。`ASSERT` 和 `RELEASE` 分别记录 `reset` 0→1、1→0 前后的稳定窗。每个计划窗绑定唯一相位和边沿序号；先完整采样再比较，禁止用 live DUT 输出生成 expected。未特别说明的相关输入均驱动为已知零；回读在首个活动沿建立已知历史前保持未指定，由 `OPEN-X-01` 承接。

## 等价类、合法历史与抽样策略

当前没有独立控制器合同，因此下文“合法历史”指端口可表示、输入稳定且由已知沿构造的诊断历史，不声称它是产品可达事务。已知历史分为空传播（复位后）、旧路 0、旧路 1、旧广播；采样请求历史分为 `q=0/1`；回读历史分为空选、旧路 0、旧路 1 和旧广播。`all=1/req=0`、`all=1/req=1`、`all=0/req=1`、`all=0/req=0` 分别覆盖广播、命中活动、无命中请求和非活动保持。

小空间穷举：7 位 `mbist_array` 只有 128 个物理编码，对活动解码与传播类别穷举全部编码，并显式标记 `0x34/0x35/0x3E/0x3F/0x46/0x47`、`0x00/0x7F`；对四种 `mbist_all×mbist_req` 做完整交叉。`mbist_writeen×mbist_readen` 取 `00/10/01/11`，子 ACK 取 `00/10/01/11`，在单路、广播、空选和旧历史代表点上交叉，不对所有历史做无依据笛卡尔积。

大空间定向：148 位数据、13 位地址和 8 位掩码不枚举全值域。数据取全零、全一及单独翻转 bit `0/136/137/147` 的签名；地址取 `0x0000/0x03FF/0x0400/0x1FFF` 并让写地址与读地址独立；掩码取 `0x00/0x01/0x80/0x81/0xFF`。这些点同时区分两路裁剪边界、高低位污染、字段互换和资格门控；未列高位组合由定向控制与独立波形复核覆盖，不宣称枚举全部 2 的幂值。

## 行为族与结果域矩阵

| 行为族 | 已知值诊断结果域 | 产品/外部证据结果域 |
| --- | --- | --- |
| `G-INTERFACE` | `planned` `SC-INTERFACE-KNOWN`：固定 35 端口的方向、位宽、无参数和绑定。 | `gap` `SC-CTRL-OPEN`、`SC-ACK-OPEN`、`SC-DATA-OPEN`、`SC-RESET-OPEN`：真实父级/目标接线与协议。 |
| `G-SELECT` | `planned` `SC-SELECT-KNOWN`：128 个数组编码、边界、四种 `all/req`、更新/保持及两路传播；`na`：产品合法编码判定不属于本层已知值诊断。 | `gap` `SC-CTRL-OPEN`：真实生产者准入、撤销和可达性；`out-of-domain` `SC-ENCODING-WIDTH`：超过 7 位的数组编码无物理端口。 |
| `G-PAYLOAD` | `planned` `SC-PAYLOAD-KNOWN`：活动更新、非活动/无使能保持、两路宽度适配和地址资格；`na`：活动更新后零路传播在本层候选关系中不可构造。 | `gap` `SC-DATA-OPEN`：裁剪位消费者、地址/掩码单位、真实提交和读写并发。 |
| `G-ACK` | `planned` `SC-ACK-KNOWN`：`q` 采样、两路 `req`、四组 ACK、沿间组合传播、撤销和定长等待窗。 | `gap` `SC-ACK-OPEN`：接受、占用、释放、等待界、背压和父端消费。 |
| `G-RETURN` | `planned` `SC-RETURN-KNOWN`：沿前空/路 0/路 1、零扩展、保持、跨路和同沿新命令；`na`：同一沿前数组不能同时命中两路回读。 | `gap` `SC-DATA-OPEN`、`SC-ACK-OPEN`：返回有效窗口、数据身份和父端消费。 |
| `G-RESET` | `planned` `SC-RESET-KNOWN`：异步命令清零、复位内活动/非活动沿、释放及恢复窗。 | `gap` `SC-RESET-OPEN`：真实在途取消/保留和副作用；`gap` `SC-X-OPEN`：未初始化与四态历史。 |
| `G-LIFECYCLE` | `gap` `SC-CTRL-OPEN`、`SC-ACK-OPEN`、`SC-DATA-OPEN`、`SC-RESET-OPEN`：当前叶级端口没有生命周期见证。 | 同上；真实接受、提交、释放、消费与恢复均待独立合同。 |
| `G-X` | `gap` `SC-X-OPEN`：未知当前值、未知沿前历史和未初始化回读。 | `gap` `SC-X-OPEN`：实际初始化宏、四态保真设施与正反对照。 |
| `G-EXEC` | `gap` `SC-EXEC-OPEN`：当前基线的受管构建、冒烟、功能、稳定全量、完成性和覆盖。 | `gap` `SC-EXEC-OPEN`：断言编译、formal 与综合如需结论另行取证。 |

## 场景细化

### `SC-INTERFACE-KNOWN`

- **生产者与前置条件。** 受管构建以固定 `L2Slice_2` top 和零参数绑定当前 RTL；测试侧在首个观察窗驱动全部 15 个输入，并由两路目标替代端提供 ACK 与回读数据。
- **激励与事件。** 该场景是静态/native 绑定检查：核对父侧、平台侧和两路目标侧全部端口名称、方向、位宽，不施加产品事务。
- **观察与预期。** 父侧输出为 `mbist_ack` 1 位、`mbist_outdata` 148 位；两路各 9 个输出，位宽按当前设计规格逐项匹配。不得出现缺口、增口、重命名、双向口或模块参数。
- **Oracle 与完成。** 以冻结的 35 端口清单和受管构建导出元数据比较；该结构 oracle 不证明生产者或消费者协议。完成义务是 35 个端口和零参数面逐项结清。

### `SC-SELECT-KNOWN`

- **生产者、前态与激励。** 父侧在低相位稳定驱动 `mbist_array[6:0]`、`mbist_all`、`mbist_req`、`mbist_writeen` 和 `mbist_readen`。先由已知复位和后续沿建立空传播、旧路 0（`0x35`）、旧路 1（`0x46`）和旧广播（`all=1`）四种历史，再穷举 128 个当前数组编码与四种 `all/req` 组合；边界显式包含 `0x34/0x35/0x3E/0x3F/0x46/0x47`，读写使能做 `00/10/01/11` 代表交叉，子 ACK 取 `00` 与非零对照。另在 `MID` 窗改变父侧数组、`all`、`req` 和使能但不跨上升沿。
- **采样沿与预期。** 非复位上升沿按当前 `mbist_all` 或 `mbist_req && array∈0x35..0x46` 决定活动。活动沿同时采样数组、`all` 和两使能，非活动沿保持；活动沿后路 0 在采样数组 `0x35..0x3E` 或采样 `all=1` 时传播，路 1 在 `0x3F..0x46` 或采样 `all=1` 时传播。未传播路的 `array/all/writeen/readen` 全零；`all=1/req=0` 仍活动且两路均传播。父输入在沿间改变不得穿透到这些寄存输出。
- **观察端口与 oracle。** 观察两路 `toNextPipeline_*_array`、`_all`、`_writeen`、`_readen`（路 0 数组 6 位，路 1 数组 7 位）。expected 来自冻结输入历史、已知前态和当前设计规格的候选关系表，并由原生波形按精确端口与边沿独立复核；不是独立产品 oracle。负对照包括错误端点 `0x34/0x47`、误要求 `all` 必须伴随 `req`、非活动沿清旧历史、沿间直通、路 0 高位丢失和错把 `req` 当传播资格。
- **完成与禁止副作用。** 每个计划 `PRE/POST/MID` 窗均须唯一匹配并比较 8 个字段，同沿联合核对载荷地址和两路 `req`；全部负对照必须被拒绝，禁止漏比较无命中或 `q=0` 窗。产品合法编码与 `array[6]` 裁剪语义仍由 `OPEN-CTRL-01` 保留。

### `SC-PAYLOAD-KNOWN`

- **生产者、前态与激励。** 父侧以独立写地址、读地址、8 位掩码和 148 位数据建立已知非零载荷历史，例如 `(mbist_addr, mbist_addr_rd, mbist_be, mbist_indata)=(0x1401,0x0BFE,0x81,(1<<147)|(1<<136)|5)`，再用互补签名 `(0x1BFF,0x1002,0x80,(1<<137)|2)`。覆盖活动/非活动、路 0/路 1/广播、`all=1/req=0`、`writeen×readen=00/10/01/11`、子 ACK `00/非零`，并分别翻转地址低 10 位与高 3 位、掩码 bit 0 与高 7 位、数据 bit 0/136/137/147。`MID` 只改变一个父载荷字段，确认不跨沿穿透。
- **采样沿与预期。** 非复位上升沿仅在活动且 `mbist_readen|mbist_writeen` 为一时，四个父载荷字段同时更新；活动但两使能均零，或非活动沿，均保持旧历史。路 0 输出 `be[7:0]`、`indata[147:0]` 和两地址 `[9:0]`；路 1 输出 `be[0]`、`indata[136:0]` 和完整两地址 `[12:0]`。`be` 与 `indata` 不按传播资格清零；两地址分别按本路传播资格输出原值或零。
- **观察端口与 oracle。** 同时观察两路 `_be`、`_addr`、`_addr_rd`、`_indata` 和联合 `_writeen/_readen`。expected 由冻结字段位计划、已知沿前历史和当前设计候选关系计算，原生波形独立复核输入、相位与全字段输出；负对照拒绝地址互换、截错位、只采读地址或写地址、ACK 阻断更新、非活动误更新、未传播路清数据及错宽度。该候选 oracle 不证明真实写提交。
- **完成与禁止副作用。** 每窗对账全部载荷字段、使能和保持义务；活动更新后零路传播在候选关系中不存在，记为 `na`，空传播保持单独比较。真实地址/掩码单位、裁剪位消费者、并发与提交由 `OPEN-DATA-01` 保留。

### `SC-ACK-KNOWN`

- **生产者、前态与激励。** 父侧驱动 `mbist_req`，两路目标替代端独立驱动 `toNextPipeline_0_ack`、`toNextPipeline_1_ack`。先建立 `q=0` 与 `q=1` 的采样请求历史，覆盖空传播、路 0、路 1、广播和 `all=1/req=0`；在非采样 `MID` 窗依次驱动 ACK `00→10→11→01→00`，并在一路子 ACK 为高时沿间撤销父 `mbist_req`，随后跨下一上升沿确认撤销被采样。另保留 `q=1` 且双 ACK 为低的一拍和多拍定长窗。
- **采样沿与预期。** 每个非复位上升沿独立于 `activated` 采样 `mbist_req` 为 `q`，两路 `toNextPipeline_*_req` 均等于 `q`。父侧 `mbist_ack = q && (ack0 || ack1)`：`q=0` 时四组 ACK 均为零；`q=1` 时仅 `00` 为零，`10/01/11` 为一，未取得传播资格的路仍可贡献。沿间 ACK 翻转求稳后立即影响 `mbist_ack`；沿间父 `mbist_req` 变化只在下一非复位上升沿生效；不累积 ACK，也不等待两路同时为高。
- **观察端口与 oracle。** 观察两路 `toNextPipeline_*_req` 与父 `mbist_ack`，并保留 `PRE/POST/MID` 相位。expected 来自冻结输入时序、真值表与已知 `q` 历史，原生波形复核三字段；负对照包括错误 AND、只合并传播路、直接使用当前 `mbist_req`、ACK 寄存/累积和沿间漏采。
- **完成与禁止副作用。** 每个计划窗的三输出及 ACK 序列、撤销前后和双低等待窗均须结清；有限等待窗只验证电平，不推导接受、释放、背压或完成界，这些由 `OPEN-ACK-01` 保留。

### `SC-RETURN-KNOWN`

- **生产者、前态与激励。** 两路目标替代端分别提供可区分回读签名 `R0=(1<<147)|(1<<137)|0x15`（148 位）和 `R1=(1<<136)|0x2A`（137 位），并在后续沿前换成不同签名。先由已知活动沿建立沿前空选、路 0、路 1 和旧广播历史；对旧选择与可达新数组选择做跨路、`all=1` 但旧数组无命中、同沿采样新数组、非活动沿和 `MID` 子数据变化交叉。读使能、写使能和子 ACK 取不同值，以证明它们不额外门控回读。
- **采样沿与预期。** 活动上升沿用沿前 `arrayReg` 选择：路 0 取完整 148 位；路 1 取低 137 位且高 11 位补零；空选取零。`all` 只参与当前活动与命令传播，不把两路回读相或，也不改变沿前选择。非活动沿保持最后已知 `mbist_outdata`；沿间子 `outdata` 变化无直通；同沿新数组只影响后续沿的回读来源。
- **观察端口与 oracle。** 观察父侧 `mbist_outdata[147:0]` 全宽，并与两路子命令快照关联。expected 来自冻结旧数组、子数据签名和候选选择表，原生波形复核沿前与沿后；负对照拒绝新数组误选、`all` 混合两路、空选不归零、非活动误更新、ACK/`readen` 阻断、高位污染和沿间直通。同一沿前数组不能同时命中两路，记 `na`。
- **完成与禁止副作用。** 所有旧选择、跨路、广播、同沿新命令、非活动与沿间保持窗均比较完整 148 位且唯一结清。该场景只证明本地选择与保持，返回有效窗口、身份和父端消费由 `OPEN-DATA-01`、`OPEN-ACK-01` 保留。

### `SC-RESET-KNOWN`

- **生产者、前态与激励。** 先由已知活动沿建立非零两路命令、`q=1`、两路 ACK 非零和已知 `mbist_outdata` 签名；随后在时钟低且输入稳定的非采样相位将 `reset` 0→1。复位保持期间分别跨越 `activated=0`（无命中、`all=0`）和 `activated=1`（`all=1`，含 `req=0`）的上升沿；在独立于上升沿的低相位释放 `reset`，随后先经过非活动沿，再施加路 1 新命令和不同子数据观察首个及后续活动沿。
- **采样沿与预期。** `reset` 高有效异步清零 9 个命令寄存字段，使两路 18 个命令派生输出和 `mbist_ack` 为零；`mbist_outdata` 不由异步复位清除，断言瞬间保持旧值。复位保持为高时，非活动上升沿保持回读，活动上升沿因沿前 `arrayReg` 已清零而采零。释放本身不采样命令；释放后首个活动沿仍按旧空选采零，同时采样新命令供后续活动沿使用，后续沿再按新选路更新回读。
- **观察端口与 oracle。** 在 `ASSERT` 前后、复位内沿、`RELEASE` 后和恢复沿采集全部 20 个输出，并记录 `clock/reset`、沿前历史和输入。expected 来自冻结事件序列、已知历史与候选复位关系；负对照拒绝同步才清命令、直接清 `mbist_outdata`、复位高禁止回读、释放即采样以及后续恢复不更新。
- **完成与禁止副作用。** 每个复位事件和恢复窗的 20 个输出及负对照均须结清；未初始化回读由 `OPEN-X-01`、真实平台取消与恢复由 `OPEN-RESET-01` 保留。

### 开放与出域场景

`SC-CTRL-OPEN`、`SC-ACK-OPEN`、`SC-DATA-OPEN`、`SC-RESET-OPEN`、`SC-X-OPEN` 与 `SC-EXEC-OPEN` 均为 `deferred`，不创建虚假的产品 stimulus 或 expected；其关闭条件分别需要同基线父控制器协议/接线与真实发射、目标接受与父消费事件、存储提交/返回身份与裁剪位合同、平台在途复位终态、四态设施/宏配置，以及当前基线受管构建和同轮执行证据。`SC-ENCODING-WIDTH` 为 `out-of-domain`：`mbist_array` 物理宽度固定 7 位，超出 `0x00..0x7F` 的数值由父生产者和端口绑定处理；7 位以内仍由 `SC-SELECT-KNOWN` 诊断，产品合法性仍归 `SC-CTRL-OPEN`。

## 未分类项、覆盖与退出

当前 35 个端口均已分派：`clock/reset` 归 `SC-INTERFACE-KNOWN` 与 `SC-RESET-KNOWN`，父侧命令归选择/载荷/ACK 场景，子侧 ACK 归 `SC-ACK-KNOWN`，子侧回读数据归 `SC-RETURN-KNOWN`，全部 20 个输出均在相应场景观察。尚未分类的是产品合法命令编码、真实目标生命周期、存储位语义、平台复位终态和四态语义，已分别归入六个 OPEN 场景；没有用“其他”兜底，也没有把未测范围写成出域。

原生覆盖门槛仍为 line 99%、branch 99%、toggle 90%，最终原始行覆盖率必须严格大于 60%；每个正权重功能 cover group、point 和 cross 默认目标 100%。本阶段不降低目标、不删分箱、不扩大豁免，也不产生覆盖通过结论。后续实现和运行阶段必须把每个 active 场景关联到真实 DUT 测试与比较，并保留实际 `PASS/FAIL/ERROR/XFAIL/SKIP/UNCERTAIN`；`planned` 只有在当前基线真实运行、独立比较和完成义务结清后才能更新为实际结果。

本阶段交付的是场景与等价类计划，不是硬件验收。所有 `P-*` 仍是 `inferred`，六个 `OPEN-*` 仍为 `open/deferred`，`SC-ENCODING-WIDTH` 仍为 `out-of-domain`；在独立合同、当前基线真实执行和覆盖审阅完成前，整体结论只能保持 `INCOMPLETE`。

```yaml
kind: verification
dut: l2_slice2_pipeline
behavior_matrix:
- scenario: SC-INTERFACE-KNOWN
  outcome: 固定 35 端口、方向位宽与零参数绑定
  status: planned
- scenario: SC-SELECT-KNOWN
  outcome: 活动沿更新数组与使能并按路别或广播传播
  status: planned
- scenario: SC-SELECT-KNOWN
  outcome: 非活动沿和沿间保持旧命令历史
  status: planned
- scenario: SC-PAYLOAD-KNOWN
  outcome: 活动且有读写使能时四载荷字段同沿更新
  status: planned
- scenario: SC-PAYLOAD-KNOWN
  outcome: 活动无使能或非活动沿保持旧载荷
  status: planned
- scenario: SC-PAYLOAD-KNOWN
  outcome: 两路宽度适配、地址资格与未传播路归零
  status: planned
- scenario: SC-PAYLOAD-KNOWN
  outcome: 活动更新后零路传播
  status: na
  reason: 候选活动定义为 all=1 或 req=1 且数组命中；all=1 传播两路，数组命中传播对应一路，因此活动更新后至少一路传播，空传播仅能作为保持对照。
- scenario: SC-ACK-KNOWN
  outcome: 采样 req、两路 req 与实时 ACK OR 汇聚
  status: planned
- scenario: SC-ACK-KNOWN
  outcome: 沿间 ACK 与 req 变化、撤销和双低定长窗
  status: planned
- scenario: SC-RETURN-KNOWN
  outcome: 沿前路 0、路 1、空选、零扩展及广播不混合
  status: planned
- scenario: SC-RETURN-KNOWN
  outcome: 同沿新命令、非活动沿与沿间保持
  status: planned
- scenario: SC-RETURN-KNOWN
  outcome: 同一沿前数组同时命中两路回读
  status: na
  reason: 沿前数组对路 0 的 0x35..0x3E 与路 1 的 0x3F..0x46 互斥；all 只影响当前活动与命令传播，不构成第二路回读来源。
- scenario: SC-RESET-KNOWN
  outcome: 异步清命令、复位内活动与非活动沿、释放和恢复
  status: planned
- scenario: SC-CTRL-OPEN
  outcome: 真实生产者合法域、许可、接线与发射
  status: gap
  reason: 缺同基线父控制器协议、真实父级连接及发射/到达见证；需父控制器与集成负责人补证后复验。
- scenario: SC-ACK-OPEN
  outcome: 真实接受、占用释放、等待界与父端消费
  status: gap
  reason: 缺目标与父控制器生命周期合同及逐身份接受/释放/消费事件；叶端 req/ack 电平不能关闭。
- scenario: SC-DATA-OPEN
  outcome: 真实存储提交、读返回身份、裁剪位与并发
  status: gap
  reason: 缺地址/掩码/位语义、裁剪位消费者、并发合同及目标存储提交或有效返回见证；需存储与接口负责人补证。
- scenario: SC-RESET-OPEN
  outcome: 在途取消保留、已提交副作用与恢复
  status: gap
  reason: 缺平台复位优先级、在途终态和恢复首响应合同与真实事件；需平台及父子接口负责人补证。
- scenario: SC-X-OPEN
  outcome: 四态输入、未知历史、未初始化与宏配置
  status: gap
  reason: 缺四态合同、实际初始化宏与保真设施证据；需平台和验证负责人提供正反控制后复验。
- scenario: SC-EXEC-OPEN
  outcome: 当前基线构建、执行、完成性和覆盖
  status: gap
  reason: 本阶段未运行 DUT；需后续以当前 RTL 新构建和新结果完成冒烟、定向、稳定全量及覆盖审阅，旧收据不可复用。
- scenario: SC-ENCODING-WIDTH
  outcome: 超过七位的数组输入
  status: out-of-domain
  reason: mbist_array 物理宽度固定为 7 位，超过 0x7F 的值无叶端编码，由父生产者和端口驱动绑定承接；七位以内仍按 SC-SELECT-KNOWN 诊断。
scenarios:
- id: SC-INTERFACE-KNOWN
  requirement: P-INTERFACE
  stimulus: 受管构建以 top=L2Slice_2、零模块参数绑定当前 RTL；平台/父侧替代端驱动全部 15 个输入，两路目标替代端提供 ack 与 outdata，不施加产品事务。
  expected: 固定导出 15 输入、20 输出且无双向口：父侧 mbist_ack(1) 与 mbist_outdata(148)；每路 array/all/req/writeen/readen/be/addr/addr_rd/indata
    的方向与宽度逐项匹配，路 0 为 6/1/1/1/1/8/10/148/10，路 1 为 7/1/1/1/1/1/13/137/13。
  oracle: 冻结的 P-INTERFACE 35 端口清单与受管构建导出元数据；该结构 oracle 仅核对接口形状，不证明父控制器或目标协议。
  completion: 35 个端口的名称、方向、位宽与零参数面逐项比较并唯一结清，无缺口、增口、重命名、错向、错宽或双向口；本场景为后续结构检查计划，不是当前 PASS。
  status: active
- id: SC-SELECT-KNOWN
  requirement: P-SELECT
  stimulus: reset=0 且相关输入已知；父侧在上升沿前稳定驱动 mbist_array[6:0]、mbist_all、mbist_req、mbist_writeen、mbist_readen。先建立空传播、旧路 0(0x35)、旧路
    1(0x46) 和旧广播(all=1) 历史，再穷举 128 个当前数组编码与四种 all/req，显式包含 0x34/0x35/0x3E/0x3F/0x46/0x47/0x00/0x7F；读写使能做 00/10/01/11 交叉，子
    ACK 取 00 与非零，并在无上升沿的沿间改变父输入。
  expected: 非复位上升沿按 mbist_all 或 (mbist_req 且 mbist_array 在 0x35..0x46) 决定活动；活动沿同时采样 mbist_array/all/writeen/readen，非活动沿保持。沿后路
    0 在采样数组 0x35..0x3E 或采样 all=1 时传播，路 1 在 0x3F..0x46 或采样 all=1 时传播；未传播路的 array/all/writeen/readen 均为零；all=1/req=0 仍活动并传播两路；沿间父输入不穿透。
  oracle: 冻结输入历史、已知前态与当前设计规格的候选关系表，并由原生波形按精确端口和边沿独立复核；它是非 live-DUT 的候选 oracle，不是独立产品依据。负对照覆盖错误端点、误要求 all 伴随 req、非活动清旧历史、沿间直通、路
    0 高位丢失和错把 req 当传播资格。
  completion: 所有计划的沿前、沿后与沿间窗均唯一匹配，逐路比较 toNextPipeline_*_array/all/writeen/readen 八个字段并联合载荷地址与两路 req；负对照均被拒绝，无命中或 q=0 窗不得跳过。产品合法编码和
    array[6] 裁剪语义仍由 OPEN-CTRL-01 保留。
  status: active
- id: SC-PAYLOAD-KNOWN
  requirement: P-PAYLOAD
  stimulus: 父侧驱动独立 mbist_addr[12:0]、mbist_addr_rd[12:0]、mbist_be[7:0] 和 mbist_indata[147:0]，先以活动沿建立非零历史 A=(0x1401,0x0BFE,0x81,(1<<147)|(1<<136)|5)，再换互补签名
    B=(0x1BFF,0x1002,0x80,(1<<137)|2)。交叉非活动、路 0、路 1、广播、all=1/req=0、writeen×readen=00/10/01/11 与子 ACK=00/非零；分别翻转地址低 10 位/高
    3 位、掩码 bit 0/高 7 位、数据 bit 0/136/137/147，并在无上升沿的沿间只改变一个父载荷字段。
  expected: 仅在非复位活动上升沿且 mbist_readen|mbist_writeen 为一时，be、addr、addr_rd、indata 四字段同沿整体更新；活动无使能或非活动沿保持。路 0 输出 be[7:0]、indata[147:0]
    和两地址[9:0]；路 1 输出 be[0]、indata[136:0] 和两地址[12:0]。be 与 indata 不按传播资格清零，两地址分别按本路资格输出原值或零；沿间父载荷无直通。
  oracle: 冻结的字段位计划、已知沿前历史和当前设计候选关系表，由原生波形独立复核输入、相位与全字段输出；负对照拒绝地址互换、截错位、只采单一地址、ACK 阻断更新、非活动误更新、未传播路清数据及错宽度。该候选 oracle 不证明真实写提交。
  completion: 每个计划窗逐字段结清两路 be/addr/addr_rd/indata 及联合 writeen/readen，核对更新、保持、位宽适配、未传播路地址归零和禁止副作用；所有负对照均被拒绝。真实地址/掩码单位、裁剪位消费者、并发和提交由
    OPEN-DATA-01 保留。
  status: active
- id: SC-ACK-KNOWN
  requirement: P-ACK
  stimulus: 父侧驱动 mbist_req，两路目标替代端独立驱动 toNextPipeline_0_ack 与 toNextPipeline_1_ack。建立 q=0/1 的采样请求历史，覆盖空传播、路 0、路 1、广播和 all=1/req=0；在无上升沿的沿间依次驱动
    ACK 00->10->11->01->00，并在任一路 ACK 为高时沿间撤销 mbist_req 后再跨下一上升沿；保留 q=1 且两路 ACK 均为低的一拍与多拍定长窗。
  expected: 每个非复位上升沿独立于 activated 采样 mbist_req 为 q，两路 toNextPipeline_*_req 均等于 q。父侧 mbist_ack = q && (toNextPipeline_0_ack
    || toNextPipeline_1_ack)：q=0 时四组 ACK 均为零；q=1 时仅 00 为零，10/01/11 为一，未取得传播资格的路仍可贡献。沿间 ACK 变化求稳后即时影响 mbist_ack；沿间 mbist_req
    变化只在下一非复位沿生效；不累积 ACK，不等待两路同时为高。
  oracle: 冻结输入时序、q 历史与 ACK 真值表，由原生波形独立复核三个输出字段；负对照包括错误 AND、只合并传播路、使用实时父 mbist_req、寄存或累积 ACK 以及沿间漏采。
  completion: 每个计划窗唯一比较两路 toNextPipeline_*_req 与 mbist_ack，结清 ACK 序列、父 req 撤销前后、双低等待和沿间组合传播，并拒绝全部负对照。有限等待窗只证明电平，不推导接受、释放、背压或完成界；这些由
    OPEN-ACK-01 保留。
  status: active
- id: SC-RETURN-KNOWN
  requirement: P-RETURN
  stimulus: 两路目标替代端分别驱动可区分回读签名 R0=(1<<147)|(1<<137)|0x15（148 位）和 R1=(1<<136)|0x2A（137 位），并在后续沿前换成不同签名。先由活动沿建立沿前空选、路 0、路 1
    和旧广播历史；交叉跨路、all=1 但旧数组无命中、同沿采样新数组、非活动沿和无上升沿时的子数据变化，并令 mbist_readen、mbist_writeen、子 ACK 取不同值。
  expected: 活动上升沿用沿前 arrayReg 选择：路 0 取完整 148 位；路 1 取低 137 位且高 11 位补零；空选取零。all 只参与当前活动与命令传播，不相或两路回读，也不改变沿前选择。非活动沿保持最后已知 mbist_outdata；沿间子
    outdata 无直通；同沿新数组只影响后续沿。
  oracle: 冻结旧数组、子数据签名与候选选择表，由原生波形复核沿前和沿后的完整 148 位；负对照拒绝新数组误选、all 混合两路、空选不归零、非活动误更新、ACK/readen 阻断、高位污染和沿间直通。同一沿前数组不能同时命中两路。
  completion: 所有旧选择、跨路、广播、同沿新命令、非活动与沿间保持窗均比较完整 mbist_outdata[147:0] 并唯一结清，负对照均被拒绝。该场景只证明本地选择与保持，返回有效窗口、身份和父端消费由 OPEN-DATA-01
    与 OPEN-ACK-01 保留。
  status: active
- id: SC-RESET-KNOWN
  requirement: P-RESET
  stimulus: 先由已知活动沿建立非零两路命令、q=1、两路 ACK 非零和已知 mbist_outdata 签名；在时钟低且输入稳定的非采样相位使 reset 0->1。复位保持期间分别跨越 activated=0（无命中、all=0）和
    activated=1（all=1，含 req=0）的上升沿；在独立于上升沿的低相位释放 reset，随后先经过非活动沿，再施加路 1 新命令和不同子数据观察首个及后续活动沿。
  expected: reset 高有效异步清零九个命令寄存字段，使两路 18 个命令派生输出与 mbist_ack 为零；mbist_outdata 不由异步复位清除，断言瞬间保持旧值。复位保持时非活动上升沿保持回读，活动上升沿因沿前 arrayReg
    已清零而采零。释放本身不采样命令；释放后首个活动沿仍按旧空选采零，同时采样新命令供后续沿使用，后续沿再按新选路更新回读。
  oracle: 冻结事件序列、已知历史与当前候选复位关系，由原生波形独立复核事件相位和全部 20 个输出；负对照拒绝同步才清命令、直接清 mbist_outdata、复位高禁止回读、释放即采样以及后续恢复不更新。
  completion: 断言前后、复位内活动/非活动沿、释放、首活动沿和后续恢复窗均逐次比较全部 20 个输出并唯一结清，负对照均被拒绝。未初始化回读由 OPEN-X-01 保留，真实平台取消/保留与恢复由 OPEN-RESET-01 保留。
  status: active
- id: SC-CTRL-OPEN
  requirement: OPEN-CTRL-01
  stimulus: 取得同基线父控制器准入、编码、许可、撤销和真实接线合同后，由真实生产者覆盖合法许可、无许可、边界/非法数组或地址编码及撤销窗口。
  expected: 依据独立父控制器合同判定入口合法性、发射约束、字段稳定/保持、非法处置以及到达 L2Slice_2 的真实传播或阻断。
  oracle: 尚缺同基线父控制器协议、真实父级接线和可追溯发射/到达见证，当前没有独立产品 oracle。
  completion: 核对每个真实发射事件、许可状态、命令字段和叶端到达或合同规定阻断，拒绝未发射却视为合法或错误编码样本；父控制器与集成负责人补证并复验后方可关闭。
  status: deferred
  reason: 当前输入盘点没有独立控制器协议和真实父级连接，不能由 0x35..0x46 的叶端解码反推产品合法域或可达性。
- id: SC-ACK-OPEN
  requirement: OPEN-ACK-01
  stimulus: 取得目标与父控制器生命周期合同后，构造真实单路和广播的接受、占用、背压、合法等待、释放及完成异常历史。
  expected: 按独立生命周期逐事务身份核对目标接受、ACK 归属、资源占用/释放、等待上界、最大在途、广播完成条件和父端消费或合法终态。
  oracle: 尚缺两路目标与父控制器生命周期协议、事务身份映射和真实事件；当前 req/ack 电平不是独立产品 oracle。
  completion: 按实际接受身份对账每路义务与父端消费，拒绝漏响应、重响应、错身份、越界 ACK 和非法晚响应；目标及父控制器负责人补证并复验后方可关闭。
  status: deferred
  reason: 当前端口没有 ready、valid、tag、resource 或消费见证，无法把叶端 ACK 电平提升为真实事务完成。
- id: SC-DATA-OPEN
  requirement: OPEN-DATA-01
  stimulus: 取得存储与接口合同后，建立可区分存储前态，覆盖合法容量/地址单位/掩码粒度、裁剪位消费者、读写并发和允许取消，并构造错地址、错掩码与错身份负对照。
  expected: 按独立存储合同计算受影响位、未写位保留、读写优先级、真实提交、读返回身份/值和有效窗口，并确认被裁剪位是否被消费者需要。
  oracle: 尚缺目标地址/掩码/位语义、并发与提交/返回合同及真实存储状态或有效返回见证；当前叶端字段与回读值不能自证。
  completion: 逐身份结清每个已接受访问的写提交或合法取消、读返回或合法取消、并发两项义务与禁止副作用，并拒绝错地址、错掩码、错字、错相位和未提交误报；存储与接口负责人补证并复验后方可关闭。
  status: deferred
  reason: 当前没有真实目标存储状态、valid/tag、裁剪位消费者合同或提交/返回身份证据。
- id: SC-RESET-OPEN
  requirement: OPEN-RESET-01
  stimulus: 取得平台和接口复位合同后，在真实已接收、已提交未消费等合法在途状态断言和释放 reset，并用不同身份的新事务恢复，配对未复位历史与非法晚响应对照。
  expected: 按独立平台复位优先级和取消/保留合同逐身份核对旧事务终态、资源释放、允许或禁止的已提交副作用、返回/消费以及恢复后首个有效响应。
  oracle: 尚缺平台复位/取消/恢复合同及真实在途、提交、返回、消费事件；叶端命令清零与回读历史不能证明产品事务终态。
  completion: 复位前后每个身份的资源、提交、返回、消费与恢复首响应均结清且无禁止副作用，拒绝晚响应、重复释放和错误取消；平台与父子接口负责人补证并复验后方可关闭。
  status: deferred
  reason: 当前只可观察本地命令清零和回读历史，缺少在途取消/保留、副作用及恢复首响应的独立合同与事件。
- id: SC-X-OPEN
  requirement: OPEN-X-01
  stimulus: 取得四态合同与保真设施后，设置已知值正对照、单个未知当前位、未知沿前数组/req 历史、未初始化回读以及复位/保持历史分别施加 X/Z，并记录实际构建初始化宏。
  expected: 按独立四态语义比较已知/未知位掩码的传播、采样、保持和复位行为，拒绝把未知压成 0 或用未知历史推出确定值。
  oracle: 尚缺平台四态规则、实际初始化宏配置、能保真表示 X/Z 的设施和独立正反控制。
  completion: 四态合同、实际宏、设施保真与已知/未知正反对照逐项结清并复验后方可关闭；二态运行不能替代四态见证。
  status: deferred
  reason: 当前输入没有四态合同，RTL 仅含条件初始化宏且导出端口为二态，无法证明 X/Z 保真和未初始化语义。
- id: SC-EXEC-OPEN
  requirement: OPEN-EXEC-01
  stimulus: 后续实现与执行阶段使用登记配方对当前 public-9b0eeb0a5 RTL 做受管构建，接通真实原生 fixture，执行冒烟、定向、稳定全量、checker 正反对照和当前覆盖审阅；断言编译、formal 与综合如需结论另行取证。
  expected: 取得绑定当前 RTL 哈希与构建身份的构建回执、实际 native seed、精确 nodeid、完整选择、独立比较、完成性、波形窗口和当前原生/功能覆盖；旧回执不得复用。
  oracle: 本任务、COVERAGE-POLICY.json 与登记配方定义执行核对规则；独立产品 expected 分别依各 OPEN 项，当前尚无动态证据。
  completion: 当前基线全部选择节点、完成性、原始覆盖和逐零点审阅均有同轮签名证据，并保留真实 FAIL/ERROR/XFAIL/SKIP/UNCERTAIN；对应专项另有证据时分别处置。
  status: deferred
  reason: 本阶段禁止运行 DUT；当前基线尚未取得受管构建、真实执行和覆盖证据，不能把旧 25 个 PASS 或旧收据当作本轮结果。
- id: SC-ENCODING-WIDTH
  requirement: OPEN-CTRL-01
  stimulus: 设想超过 0x00..0x7F 的 mbist_array 数值；真实端口绑定只能接收 7 位编码。
  expected: 超宽数值由父生产者和端口驱动绑定在到达叶端前拒绝或处理；L2Slice_2 无对应物理编码，7 位以内仍由 SC-SELECT-KNOWN 逐码诊断。
  oracle: 固定顶层端口宽度与父侧驱动输入域；产品含义和合法 7 位编码仍由 OPEN-CTRL-01 保留。
  completion: 核对超宽输入不会作为叶端合法编码，并确认父侧输入范围检查承接该出域情形；不据此关闭七位以内的产品合法性。
  status: out-of-domain
  reason: mbist_array 物理端口只有 7 位，超过 0x7F 的值没有叶端编码，归父生产者与绑定设施处理。
```


## 参考模型与性质合同

`ut_project/model.py` 在原生端口实测之外提供一套输入历史驱动的候选参考模型和窗口坐标性质。`reference_model` fixture 保持返回无 DUT 依赖的窗口坐标性质，`leaf_model` fixture 返回显式状态模型类。模型只接受完整的 `Inputs` 与显式模型状态，不读取 DUT actual 生成 expected；`ORACLE_SCOPE` 固化适用配置、来源、身份、单位、状态边界和仍保留的 OPEN 项。由于当前设计规格中的 `P-*` 全部仍为 `inferred`，该模型是独立于 live DUT 读数的叶级诊断 oracle，不是已确认的产品正确性 oracle。

| 性质 / 模型入口 | 来源与适用配置 | 输入身份与粒度 | 状态与适用边界 |
| --- | --- | --- | --- |
| 观察窗坐标 `window_clock_position` | 本规格观察窗定义；`public-9b0eeb0a5 / DefaultConfig` 初始化后的 `XClock` | 输入为相位名和原生 half-tick 坐标；输出为上升沿序号与 clock 电平，不读取任何 MBIST 引脚 | `PRE/POST` 必须成对对应下一真实上升沿；`MID/ASSERT/RELEASE` 位于低相位。该性质只核对采样坐标。 |
| 命令历史与复位 `ReferenceModel.after_reset`、`reset_asserted`、`step(reset=1)` | 当前设计规格 `P-RESET`，`inferred`，固定 `L2Slice_2` | 七个端口原始编码逐字段建模，不做单位换算；子路输出仍为原始 array/address 编码 | `reset=1` 在沿前异步清空九个命令历史字段且禁止命令写入；回读不被断言清除。`after_reset` 令回读保持未知 `None`，只有后续活动沿才产生已知回读。 |
| 选择与传播 `ReferenceModel.step`、`outputs` | 当前设计规格 `P-SELECT`，`inferred` | 输入身份是端口电平，不是事务 UID；`array` 为 7 位原始编码，资格为每路 1 位 | 非复位活动沿采样 array/all/writeen/readen，非活动沿保持；`all=1/req=0` 可活动并广播，路 0 array 取低 6 位。`0x35..0x46` 只作叶级诊断区间，不提升为产品合法域。 |
| 载荷更新与适配 `ReferenceModel.step`、`outputs` | 当前设计规格 `P-PAYLOAD`，`inferred` | 地址为未缩放 13 位端口编码，mask 为 8 位，data 为 148 位；逐位适配 | 仅活动沿且 `readen\\|writeen` 时四字段同沿整体更新，其余保持；路 0 输出完整 be/data 和低 10 位地址，路 1 输出 be bit 0 和低 137 位 data。不证明地址容量、掩码粒度、存储提交或并发。 |
| 请求采样与 ACK `ReferenceModel.step`、`outputs` | 当前设计规格 `P-ACK`，`inferred` | `req` 与两路 ACK 均为 1 位列；没有 tag、source、resource 或消费身份 | 每个非复位沿独立于活动条件采样 q，两路 req 等于 q；父 ACK 是 q 与两路实时 ACK OR 的 AND。该电平性质不证明接受、占用、释放、背压或完成界。 |
| 回读选择与保持 `ReferenceModel.outputs`、`step` | 当前设计规格 `P-RETURN`，`inferred` | 沿前 array 历史选择路 0 的 148 位或路 1 的 137 位；路 1 高位补零，返回端无 valid/tag | 活动沿使用沿前 array 选路，同沿新命令只影响后续沿；非活动沿保持，`all` 不参与旧来源选择。不证明返回身份、有效窗或父端消费。 |

模型自检使用固定已知答案和单一错误规则对照，最少包括：初始化后未知回读、128 个数组编码 × 四种 `all/req` 的状态转移、`all=1/req=0`、两路位宽裁剪、沿间输入与实时 ACK、沿前选路、异步复位保持回读、复位内活动沿与释放恢复。负对照分别拒绝“`all` 必须伴随 `req`”、ACK 错用 AND、回读错用当前输入选路、未传播路地址未清零、复位直接清回读、路 1 高位污染和遗漏边界 `0x35`。`@pytest.mark.modelcheck` 自检不取得 DUT 功能覆盖信用，模型预测也不能关闭 `OPEN-CTRL-01`、`OPEN-ACK-01`、`OPEN-DATA-01`、`OPEN-RESET-01`、`OPEN-X-01` 或 `OPEN-EXEC-01`。

## 基础事务 API 合同与准入边界

本节定义第 9 阶段落地的叶端事务 API。调用方只通过 `open_agent` / `env` 获取 `L2SliceAgent`，并传递完整的 `Inputs` 与独立给定的 `Outputs`；测试不直接持有或写入物理引脚，也不在 `Execution` 内调用额外 `Step`。该 API 只封装当前叶端的已知值诊断合同，不能把输入电平提升为已确认的产品事务协议。

| 生命周期边界 | API 入口 | 本 API 能证明的事实 | 明确不能证明的事实 |
| --- | --- | --- | --- |
| 请求发射 | `issue_request`（兼容低级入口 `cycle`） | 完整 typed request level 在 PRE 被驱动并在同一上升沿后的 POST 被同拍采样和逐字段比较 | 真实父控制器已发射、目标已接受、许可/身份/资源占用；这些由 `OPEN-CTRL-01`、`OPEN-ACK-01` 承接 |
| 接受 | 无接受 API；`RequestIssue.acceptance` 固定为 `not-observable` | 显式承认当前端口没有 ready、valid、tag、resource 或消费见证 | 任何 `mbist_ack` 或子侧 `ack` 电平都不等于接受 |
| 响应 | `issue_request(...).response` 或 `observe_response_level` | 某个真实观察窗上的 `mbist_ack` 与 `mbist_outdata` 电平/数值 | 返回有效窗、事务身份、ACK 归属、父端消费；`ResponseLevel.valid` 与 `identity` 固定为 `not-observable` |
| 结束 | `finish` | 所有已计划观察窗均已比较，返回仅覆盖观察台账的 `CompletionReceipt` | 产品事务终态、取消或硬件验收；`scope=observation-ledger-only` 且 `product_completion=not-proven` |

最小后续诊断事务使用一个完整九字段 `ParentCommand`、两路 `ChildResponse` 和完整 35 端口对应的 `Inputs`；当前可用的最小形状为全宽合法的已知零输入 `IDLE_INPUTS`，配合显式 `Outputs(..., outdata=None)` 说明首个活动沿前回读未证明。非零最小命令可作为后续 API 场景，但只能标为叶端端口诊断输入，不能声称是真实 producer 可达事务：当前输入没有 `public-9b0eeb0a5` 父控制器协议、许可位和真实接线，真实 producer 前置条件仍是 `OPEN-CTRL-01` 的未关闭缺口。

独立 expected 由调用方在每个 API 入口显式提供：`before`、`after` 或 `expected` 不得缺省，环境不得从实际输出回填答案。后续基础 API 测试可以使用静态固定答案或独立性质作为 expected；即使参考模型阶段关闭，也仍须保留这一显式 oracle 参数及逐字段比较。当前所有 `P-*` 关系仍来自当前 RTL/设计候选，故这些动态比较只能支持 inferred 叶端诊断，不能消除六个 `OPEN-*` 项。

准入校验在驱动前完成并显式失败：typed dataclass 拒绝缺失字段、未知关键字、布尔值冒充整数及超宽编码；`Outputs` 额外拒绝路 0 数组/地址和路 1 掩码/数据的裁剪越界；`WindowPlan` 与 agent 拒绝输入或输出字段缺失、额外字段、未知相位和超位宽值。验证规格不把 `0x35..0x46` 的 RTL 解码反推为产品合法域，7 位数组端口内的其余编码仍是已知值诊断输入，超出 7 位的值在绑定边界拒绝。`envcheck` 自检仅证明接口准入、生命周期标记和观察台账结束，不运行或替代后续基础 API 功能场景。
