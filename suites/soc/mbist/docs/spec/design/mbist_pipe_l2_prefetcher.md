# mbist_pipe_l2_prefetcher 设计规格

## public-9b0eeb0a5 · DefaultConfig

`MbistPipeL2Prefetcher` · [来源和运行证据](../../../manifest/mbist_pipe_l2_prefetcher.json)

该工程保留 17 路 SRAM 对接、零时钟边沿身份检查，以及生产入口闲置时读写使能的受限断言。逐项核对历史合同、旧 RTL 和父级连线，再独立验证本次闭包与原生包的源文件、实际加载路径及哈希。两版叶级 RTL 除生成器版本首行外相同。生产入口绑低，主动测试位型无法证明真实产品授权或阵列活动，未将其计为生产功能命中。

## 原工程合同与历史边界（task-000079）

旧基线的路径、端口与结论仅适用于记录版本。当前行为及变化以上文为准。

## 范围、身份与输入版本

本规格记录 DUT 的已接受身份、当前配置的结构绑定、功能候选、接口观察能力和独立合同缺口。本阶段核对静态证据，并为后续分组和检查点提供可追溯的前态与采样位置。实际原生构建、仿真、功能比较和覆盖取证由后续阶段执行。

本次对象为工作项 `dut:mbist/mbist_pipe_l2_prefetcher`、模块 ID `M-5159a0e4adcc`、生成 RTL top `MbistPipeL2Prefetcher`。派工基线为 XiangShan `public-292ba8ef6` / `DefaultConfig`，commit `292ba8ef6aa8095595a480d08030cbfbd1947259`。本轮使用已登记的单文件闭包，构建配方未声明额外宏、参数覆盖或依赖文件。实际原生构建身份待后续构建回执核验。

沿用已保存的 `UTProject(action="inspect")`、`UTProject(action="scaffold")` 及 [输入清单](../../../manifest/mbist_pipe_l2_prefetcher.json)。输入模式为 `provided`，环境入口为 `env/__init__.py`，pytest 入口为 `tests`。按 [接受范围](../../../manifest/mbist_pipe_l2_prefetcher.json) 和 [来源记录](../../../manifest/mbist_pipe_l2_prefetcher.json) 核对，`inputs/rtl/MbistPipeL2Prefetcher.sv` 与 RTL2Spec 原始证据副本均为 SHA-256 `0d63e9bb99b99afcf68f0726b806f68cb526e64c0df24f40414dd304661ef8bd`。两份已接受文档的本地指纹与原输入清单及 `inputs/rtl2spec/validation.json` 一致。该文件的 `signature` 与来源记录的 `validation_signature` 一致，签收范围为 RTL2Spec 文档，语义证明、仿真及形式化均为 `Unrun`。RTL2Spec 的 `Generic` / `provided` 标签描述文档捕获视图。当前 `DefaultConfig` 的结构对应由下面的操作员观察限定，完整 RTL 生成回执另见 `OPEN-PROVENANCE`。

## 当前基线的结构观察

操作员在固定发行版和 Chisel 检出上记录了下列位置与指纹。工作区可直接复核已接受 DUT 副本的字节，其余父级 RTL 与 Chisel 指纹引自操作员只读记录。证据来源见 [当前绑定记录](../../../manifest/mbist_pipe_l2_prefetcher.json)。

| 源码 | 版本与位置 | SHA-256 |
|---|---|---|
| `L2Top.sv` | 1877 行，实例化 `CoupledL2 inner_l2cache` | `5d215ce4c592f680463c4a94e8a4523f94e15c7b21d6cbfa5b96757e2ee315c4` |
| `CoupledL2.sv` | 2688 行，实例化 `Prefetcher prefetcher` | `ff61fd5984cae38c6fcf79c80df19417f2976a3c72f5777cbfc684c966eec4d7` |
| `Prefetcher.sv` | 1461–1645 行，`MbistPipeL2Prefetcher mbistPl` 的实例及连接 | `ad88add39c2def8caf5f087e974e7f28c976acd95c679455a23c58a05c5c4aed` |
| `MbistPipeL2Prefetcher.sv` | 与接受的 `inputs/rtl/` 副本字节一致 | `0d63e9bb99b99afcf68f0726b806f68cb526e64c0df24f40414dd304661ef8bd` |
| XSCache `Prefetcher.scala` | `a041f0750e8aa2a831298977e3fac3fbdde7c93b`，`src/main/scala/coupledL2/prefetch/Prefetcher.scala:457` | `f8238e083cecf8f80ab776c6498c906181b71f2e3d5ed390ea481e201ee56a04` |
| utility `MbistPipeline.scala` | `eb8e12b00a33e4716e7778175f6dd45b7a3a9ede`，`src/main/scala/utility/mbist/MbistPipeline.scala:101–156` | `4ea5512e1430dd5a78c7a349f43146137608489601f3ecabe0d71b1df713c19d` |

当前 `L2Top` 下的实例层次为 `inner_l2cache.prefetcher.mbistPl`。Prefetcher 接入该实例的时钟、复位，并通过 `bd_*` 连接上游 MBIST 命令与读回。`toSRAM_0` 到 `toSRAM_16` 这 17 路分别连接 `childBd` 和 `childBd_1` 到 `childBd_16`，各路含地址、读地址、写数据、写掩码、读写使能、返回数据、ack、select 与 array。Chisel 中 level-2 pipeline 的实例化条件为 `hasMbist` 且 BOP、TP、CDP 至少一个启用。旧 `public-e716c7658` 样本仅供历史追溯。上述证据的效力限于当前基线的实例与接线观察，事务行为、覆盖命中和负责人签核仍须相应证据。

## DUT 责任边界与证据等级

`inputs/context/assignment.md` 确认工作对象、版本和验证任务。RTL2Spec 的 P-* 是源码行为候选。RTL2Spec、Chisel、RTL 和操作员的新记录用于定位结构及待核假设，独立 expected 必须来自适用于当前基线的独立合同。

候选责任分配仍待设计与集成负责人确认。本层候选职责为命令采样历史、目标分发/字段映射及目标读数回传。MBIST 生产者与上游消费者承接命令合法性和回显/读数消费，目标 wrapper/SRAM 承接请求接受、存储副作用、掩码、仲裁及响应。单 DUT 能观察登记端口。RTL 声明无独立的 ready/valid、完成或错误端口，上游及目标的协议条件与完成义务仍待明确。

## 固定配置端口核对

以 DUT 为方向参照。对 [RTL 声明第 46–230 行](../../../manifest/mbist_pipe_l2_prefetcher.json)、[端口 CSV](../../../manifest/mbist_pipe_l2_prefetcher.json) 和 [已接受设计文档附录 A 第 335–523 行](../../../manifest/mbist_pipe_l2_prefetcher.json) 逐项核对端口名、方向、位宽，并将 CSV 源码行号对回声明。三者的 183 项一致，共 28 输入、155 输出。DUT 声明没有参数列表。父级对端来自当前绑定记录，以下称“观察”均指静态可观察点。

| 端口或字段 | 方向和位宽 | 写方 → 读方及本闭包观察位置 |
|---|---|---|
| `clock`、`reset` | 入，各 1 位 | Prefetcher → DUT 本地命令寄存器。RTL 第 317–344 行使用时钟上升沿与高有效异步复位。 |
| `mbist_array`、`mbist_all`、`mbist_req` | 入，分别 5、1、1 位 | 上游经 `bd_*` → DUT。当前阵列、广播和请求参与激活译码，原始请求另有独立采样路径。 |
| `mbist_writeen`、`mbist_readen` | 入，各 1 位 | 上游经 `bd_*` → DUT。译码后的控制更新与操作负载更新使用不同条件。 |
| `mbist_addr`、`mbist_addr_rd`、`mbist_be`、`mbist_indata` | 入，分别 9、9、64、256 位 | 上游经 `bd_*` → DUT。写侧地址和读地址各有历史寄存器，另外存掩码及写入数据。 |
| `mbist_ack`、`mbist_outdata` | 出，分别 1、256 位 | DUT → 上游 `bd_*`。前者由请求寄存器驱动，后者为组合读数。 |
| `toSRAM_i_re`、`toSRAM_i_we`、`toSRAM_i_ack`、`toSRAM_i_selectedOH` | 出，各 1 位，每路均有 | DUT → 对应 `childBd` bundle。读写使能、请求回显及选择旁带分别观察。 |
| `toSRAM_i_addr`、`toSRAM_i_addr_rd`、`toSRAM_i_wdata`、`toSRAM_i_wmask`、`toSRAM_i_array` | 出，逐路宽度见下表 | DUT → 对应 `childBd` bundle。两地址由分发门控，数据、掩码和阵列旁带为已采样字段切片。 |
| `toSRAM_i_rdata` | 入，13、64、100 或 256 位 | 对应 `childBd` bundle → DUT。每路唯一返回输入，参与上游读数的组合选择。 |

| 路 `i` | 父级 bundle | `addr` / `addr_rd` 位 | `wdata` / `rdata` 位 | `wmask` 位 | `array` 位 | RTL 声明行 |
|---|---|---|---|---|---|---|
| 0 | `childBd` | 9 / 9 | 13 / 13 | 1 | 1 | 60–69 |
| 1 | `childBd_1` | 6 / 6 | 64 / 64 | 64 | 1 | 70–79 |
| 2 | `childBd_2` | 6 / 6 | 64 / 64 | 64 | 2 | 80–89 |
| 3 | `childBd_3` | 6 / 6 | 64 / 64 | 64 | 2 | 90–99 |
| 4 | `childBd_4` | 6 / 6 | 64 / 64 | 64 | 3 | 100–109 |
| 5 | `childBd_5` | 6 / 6 | 64 / 64 | 64 | 3 | 110–119 |
| 6 | `childBd_6` | 6 / 6 | 64 / 64 | 64 | 3 | 120–129 |
| 7 | `childBd_7` | 6 / 6 | 64 / 64 | 64 | 3 | 130–139 |
| 8 | `childBd_8` | 6 / 6 | 64 / 64 | 64 | 4 | 140–149 |
| 9 | `childBd_9` | 9 / 9 | 13 / 13 | 1 | 4 | 150–159 |
| 10 | `childBd_10` | 7 / 7 | 64 / 64 | 64 | 4 | 160–169 |
| 11 | `childBd_11` | 7 / 7 | 64 / 64 | 64 | 4 | 170–179 |
| 12 | `childBd_12` | 7 / 7 | 64 / 64 | 64 | 4 | 180–189 |
| 13 | `childBd_13` | 7 / 7 | 64 / 64 | 64 | 4 | 190–199 |
| 14 | `childBd_14` | 7 / 7 | 100 / 100 | 4 | 4 | 200–209 |
| 15 | `childBd_15` | 7 / 7 | 256 / 256 | 4 | 4 | 210–219 |
| 16 | `childBd_16` | 7 / 7 | 256 / 256 | 4 | 5 | 220–229 |

[输出赋值第 393–551 行](../../../manifest/mbist_pipe_l2_prefetcher.json) 显示，两地址分别从本源取低位，分发时可见，否则两者为零。写数据、写掩码和阵列字段各取对应历史值的低位，位段为 `[N-1:0]`，单比特为 `[0]`，全宽字段直连。三者对所有目标持续导出，因此未分发路仍可见非零切片。`toSRAM_i_array` 是所存全局阵列码的切片。目标 wrapper 如何解释截断后的地址和阵列码、可达地址单位与范围、掩码每位对应的写单元，以及消费者是否需要上游高位，均由 `OPEN-TARGET` 承接。读回的零扩展只说明导出的数据形状，读数据语义及有效位仍由响应合同确定。

## 采样与组合观察点

- **沿前输入。** 后续本地检查以可复现的已知复位历史为起点，在非复位时钟上升沿前记录命令字段。仿真驱动应在沿前稳定，并与采样事件错开。系统许可条件、保持窗口及复位释放前提由 `OPEN-CONTRACT`、`OPEN-PARENT` 和 `OPEN-RESET` 定义。
- **沿后命令输出。** 在该沿的寄存更新及组合传播稳定后，同一快照读取 18 路回显、17 路两地址、读写使能、写数据、掩码和旁带。沿间只改上游命令可用于区分端口直通与寄存历史。后续用可区分的两地址、数据、掩码和路由建立前态，逐路观察保留、替换和未分发路的变化。
- **沿间组合读数。** 保持已采样选择，分别改变命中路和未命中路输入，传播稳定后于下一沿前观察 `mbist_outdata`，同时记录返回输入与命令历史。换码时另取沿后稳定快照。消费者实际使用的时窗须独立取得。
- **本地复位。** 在有可区分历史的情况下分别定位沿外断言后、复位保持的采样沿后、释放后首沿前和首沿后。读数仍按组合通路观察。明确复位事件可建立本地比较前态，系统释放安全、恢复约束和跨域同步须用集成证据。

## 候选行为与检查依据

下表的 `inferred` 描述由当前 RTL、[已接受设计文档第 102–213 行](../../../manifest/mbist_pipe_l2_prefetcher.json) 和 [质量复核第 10–37 行](../../../manifest/mbist_pipe_l2_prefetcher.json) 交叉定位的候选行为。复核里的 `asserted` 表示赋值对照。当前绑定补足了质量复核中父级接线的版本疑问，独立协议缺口继续保留。候选用于规划辨别性样本，独立 expected 和功能通过仍须适用的独立合同及实际比较证据。

| 候选及关联 | 当前实现线索（`inferred`） | 拟区分的前态和观察 | 功能确认所需依据（`open`） |
|---|---|---|---|
| `P-SAMPLE` · `REQ-INGRESS` | RTL 309–344、393、405–549 行。每个非复位上升沿独立采 `req`，驱动上游和 17 路回显。控制激活条件为 `all ∨ (req ∧ 阵列码命中 0–16)`。 | 从已建立的历史对照请求沿间变化与沿后 18 路回显。未匹配单选请求仍可回显高，无请求广播仍可激活且回显低。 | MBIST 生产者和消费者确认许可组合、边界编码、有效前态、稳定窗及回显消费规则。见 `OPEN-CONTRACT`、`OPEN-PARENT`。 |
| `P-CAPTURE` · `REQ-CAPTURE`、`REQ-INGRESS`、`REQ-EGRESS` | RTL 317–344、399–551 行。激活更新阵列、广播和两使能。有任一读写使能的激活沿才更新两个地址、掩码和全部写数据。未激活保留控制与负载。已激活而无操作时切换路由、清使能并保留负载。 | 先建立非零单选或广播历史，分别对照未激活、无操作激活和操作激活，观察同一沿后的控制及负载。单读或单写也可能更新两地址和其余全部负载。 | 生产者确认各场景能否发出、撤请求后旧使能的预期、连续命令及双使能许可。目标负责人确认旧使能和旧负载的使用约束。见 `OPEN-CONTRACT`、`OPEN-PARENT`、`OPEN-TARGET`。 |
| `P-SPREAD` · `REQ-EGRESS` | RTL 258–308、399–551 行。逐路分发取已采广播或该路命中，两地址和读写使能随分发门控。逐路 `selectedOH` 还取反相的已采请求，可能在回显低时全一。 | 对照无请求广播和回显低的历史单路，两者均可见旁带全一而实际地址及使能分布不同。已捕获的未匹配广播仍分发到全路。沿后对账全部 17 路。 | 生产者确认广播、无请求与双使能的合法性。wrapper 确认旁带和使能各自的消费条件，并提供期望与禁止的接受和副作用证据。见 `OPEN-CONTRACT`、`OPEN-TARGET`。 |
| `P-SLICE` · `REQ-FIELD-PRECISION`、`REQ-EGRESS` | RTL 399–551 行。路由门控两地址，写数据、掩码和阵列低位直接导出。路 9 的 9 位地址、13 位数据、1 位掩码及 4 位阵列需分别对照。 | 以不同读写地址、宽窄边界两侧独立变化的位图和不同阵列历史，沿后观察分发及未分发路的门控和切片。 | 目标映射、地址单位和可用位、写数据及掩码语义须按各 wrapper 合同确认。关闭需要消费者对截断或高位需求的独立依据。见 `OPEN-TARGET`。 |
| `P-LIVE` · `REQ-READ` | RTL 258–308、394–398 行。已采阵列码只选一路实时 `rdata`，按原宽补 243、192、156 或 0 个高位零后按位或。已捕获的 17–31 码无匹配，结果为零，即使广播分发全路。读数式中无读写使能、回显或广播门控。 | 保持匹配历史，沿间分别扰动匹配与未匹配路，跨四种读宽观察组合稳定值。空选择对照需先建立已捕获的未匹配广播历史，端口上暂放未匹配码不足以建立该前态。 | wrapper 与上游消费方确认响应身份、宽度、有效窗、空选择语义与消费时点，再绑定目标返回到实际消费的证据。见 `OPEN-PARENT`、`OPEN-TARGET`。 |
| `P-RESET` · `REQ-RESET` | RTL 317–344、345–392、393–407 行。高有效异步复位优先清九个历史寄存器。释放沿自身无采样，首个非复位时钟上升沿使用正常采样条件。清除后回显和使能为零、旁带全一，组合读数选择路 0，可非零。条件仿真初始化另见原 RTL。 | 先建立非零历史并给路 0 可辨识读数，按四个复位相位观察。首拍对照可激活命令与仅更新回显的未匹配单选请求，检查旧历史与首拍输出。 | SoC/L2 集成确认断言及释放、首个合法沿、CDC、初始化和 X/Z 比较域。wrapper 及消费者确认在途操作的命运与重启交接。见 `OPEN-RESET`、`OPEN-TARGET`。 |

上述前态和对照尚未执行。0/16 与 17/31、无请求广播、无操作、双使能、撤请求后保留、复位邻近活动均是候选边界，生产可达范围须由生产者合同确认。仅有端口激励条件的样本可记录为结构探针，功能用例要另有认可的合法激励、独立判据和可核对的完成义务。RTL2Spec 的 `CK-*` 保留为检查线索。

## 行为族与来源边界

结构化行为族将 P-SAMPLE、P-CAPTURE、P-SPREAD、P-SLICE、P-LIVE、P-RESET 分开。P-CAPTURE 同时影响输入采样和目标驱动，以 REQ-CAPTURE 单列更新与保持，同时关联 REQ-INGRESS 和 REQ-EGRESS。上游命令、时钟与复位、17 路返回输入以及全部命令驱动、回显和读数输出均有对应族。身份组单列工程归属与版本证据。

双方资料仍有待分类内容。生产者的保留码、同拍读写与历史延续许可待 `OPEN-CONTRACT`，回显用法和上游消费待 `OPEN-PARENT`，目标地址单位、有效位、接受、仲裁和存储终态待 `OPEN-TARGET`，系统复位及 CDC 待 `OPEN-RESET`。这些缺口决定未来哪些历史和结果进入各行为族。质量复核中的赋值核对、文档过程和编译捕获信息归结构证据或资料状态，动态执行待 `OPEN-VERIFICATION`，完整生成链待 `OPEN-PROVENANCE`。

## 观察能力与责任交接

| 义务 | 本层可直接观察 | 承接方及关闭证据 |
|---|---|---|
| 请求回显 | 看 `mbist_ack` 与 17 路输出 `ack` 及其相对输入沿的变化。请求驻留可导致回显连续维持。 | 控制器和回显消费者确认是否、何时以及按什么规则消费回显。需输入许可、采样相位及消费合同，见 `REQ-INGRESS`、`OPEN-PARENT`。 |
| 选择旁带和目标驱动 | 同时观察 `selectedOH`、`array`、两地址、读写使能和字段切片。旁带与地址、使能有各自的驱动条件。 | L2 目标集成与 wrapper 确认阵列映射、有效条件及截断位的需求，见 `REQ-EGRESS`、`OPEN-TARGET`。 |
| 目标接受与存储副作用 | 只有 DUT 方向的目标驱动和输入读数可见。没有携带目标接受、仲裁结果或存储提交的独立输入。 | wrapper/SRAM 提供接收事件、有效相位、冲突/同址规则、掩码及应有/禁止的副作用，并在对应层观察真实接受和存储结果，见 `REQ-EGRESS`、`OPEN-TARGET`。 |
| 读数消费 | DUT 可比对各路输入读数与上游输出的稳定值。闭包无响应有效、事务 ID 或消费信号。 | wrapper 与 MBIST 消费者提供读响应身份、返回时延、有效窗口和实际消费事件，见 `REQ-READ`、`OPEN-PARENT`、`OPEN-TARGET`。 |
| 操作完成、释放和复位取消 | 可见使能、回显和读数变化。闭包无独立完成、错误、取消、ready/valid 或背压端口。 | 控制器、wrapper 与集成方定义目标接受到终态的时间关系、目标/上游对账、复位时在途处置和可验证终态，见 `REQ-EGRESS`、`REQ-READ`、`REQ-RESET`。 |

## 参数、版本与范围限制

登记闭包暴露 17 路 SRAM 接口及 5 位上游阵列字段，阵列码合法域、地址空间、SRAM 容量、掩码粒度、目标实现、实际时钟频率及系统复位拓扑仍缺独立依据。父级集成、目标 SRAM 的真实读写、仲裁、完成及系统级 MBIST 由对应集成层承接。后续原生构建与冒烟可核验本闭包的编译、装载及基本可驱动/可观察性，并记录实际回执。可审计的静态工作和有独立依据的检查可按各自阶段开展。依赖未确认协议的场景保留 OPEN，等待可区分正误的独立判据。

## 风险与未决项

| ID | 当前证据与待决条件 | 受影响要求、检查点和关闭所需材料 |
|---|---|---|
| OPEN-CONTRACT | P-* 记录当前实现的候选行为。命令合法组合和阵列码域仍待批准。 | `REQ-INGRESS` / `CP-INGRESS-CONTRACT` 与 `REQ-CAPTURE` / `CP-CAPTURE-HISTORY`。请 MBIST 控制器与 DUT 接口设计负责人提供 `req/all/readen/writeen` 许可组合表，以及匹配、未匹配、保留码、无请求广播、无操作、同拍读写和历史延续的定义。对应 RTL2Spec 候选 `CK-INPUT`、`CK-SAMPLE`、`CK-HISTORY`。 |
| OPEN-PARENT | 当前父实例、时钟/复位连接和上游 `bd_*` 路径已有结构观察。输入采样、稳定/保持和回显及读数消费合同仍 OPEN。 | `REQ-INGRESS` / `CP-INGRESS-CONTRACT` 与 `REQ-READ` / `CP-READ-CONTRACT`。请 MBIST 控制器及 L2 Prefetcher 集成负责人提供有效前态、采样事件及稳定窗口，以及 ack/select 含义、读数何时有效、消费相位、关联身份和完成条件。 |
| OPEN-TARGET | 17 个 `toSRAM_i` 到对应 `childBd` bundle 的连接已定位。端点的阵列/地址语义、接受、仲裁、存储副作用和响应仍 OPEN。 | `REQ-EGRESS` / `CP-EGRESS-CONTRACT`、`REQ-FIELD-PRECISION` / `CP-FIELD-PRECISION`、`REQ-READ` / `CP-READ-CONTRACT` 及 `REQ-CAPTURE` / `CP-CAPTURE-HISTORY`。请各目标 wrapper/SRAM 及 L2 目标集成负责人提供目标与阵列编码映射、字段单位及掩码粒度、应接受/禁止的操作、同址/双使能优先级、读返回身份/位宽/延迟/有效窗口、应有和禁止的存储副作用、接受/释放/完成观察点。对应候选 `CK-ROUTE`、`CK-LIVE`、`CK-COVER-EMPTY`。 |
| OPEN-RESET | 本地复位端口与父级连接可定位。系统复位释放、上电默认与 CDC/X/Z 规则仍 OPEN。 | `REQ-RESET` / `CP-RESET-CONTRACT`。请 SoC/L2 时钟复位与 CDC 集成负责人提供复位拓扑和时钟域、断言/释放及同步规则、首个合法采样沿、在途操作命运、上电初始化与 X/Z 比较域。对应候选 `CK-RESET`。 |
| OPEN-PROVENANCE | 只读发布原件记录 `public-292ba8ef6 / DefaultConfig` 的生成配置、工具及单文件闭包。本地接受字节与闭包和登记原生构建输入指纹一致。 | `REQ-IDENTITY` / `CP-IDENTITY` 的当前身份可按原件和实际加载对账。全量 RTL 重现、完整归档的独立验签依赖 RTL 生成/发布方的完整归档及对应发布验签原件。 [发布原件索引](../../../manifest/mbist_pipe_l2_prefetcher.json) |
| OPEN-VERIFICATION | 已有原生构建、冒烟、有限空闲和当前固定配置身份的执行证据。 | 六项产品检查点的独立合同、活动与复位功能和覆盖验收仍需相应接口负责人及验证方补齐。 |
| OPEN-ACCEPTANCE-MODE | 已由操作员明确退出约定并关闭模式待决项。 | 硬件验收须最终 Checker 同时返回 `ok=true` 和 `verification_status=PASS`。允许准确交付 `INCOMPLETE` 工程报告，保留真实 FAIL/ERROR 和全部必验缺口。 |

阶段 2 已定位本地观察点及合同缺口，功能义务仍保留 `open`。阶段 3.2/3.3 可登记功能点和待确认检查点。阶段 4「边界与等价类细化」是首个需要将合法刺激、独立 expected 和完成义务落实到 active 功能场景的门槛，受影响场景只能登记为 gap/deferred。派工身份由只读 assignment 和接受清单核对。阶段检查 `UT_STAGE_EVIDENCE_MISSING` 指出 `inputs/context/assignment.md` 未进入本轮可接受的启动独立来源集合，因此 `REQ-IDENTITY` 中的执行归属要求以 `inferred` 登记，静态身份核对仍作工程证据。后续须取得构建回执绑定实际 DUT 版本。端口行为仍须独立合同才能进入 active 功能场景。上述为后续门槛的影响定位，尚未调用后续 Checker。收到有版本的独立条款后，由操作者在启动输入中登记，验证侧再按受影响 ID 补核与复验。

## 覆盖政策与退出约定

依据只读输入 `COVERAGE-POLICY.json`（`ucagent-default-coverage-v1`），原生 RTL coverage 门槛为 line 99%、branch 99%、toggle 90%。Toffee 默认功能覆盖目标为每个正权重 cover group、point、cross 各 100%。只有验证合同明确写出不同目标时才采用该特定目标。缺口须区分缺要求、缺场景、缺观察或有独立依据的不适用，并记录责任人与关闭动作。保留必验场景、bin、目标和交叉范围。覆盖排除沿用原政策及适用的独立依据。

规格准备、验证运行和硬件验收分别依据各自的证据。本阶段 Check 核对功能理解、结构证据与合同登记。硬件验收须最终 Checker 同时返回 `ok=true` 且 `verification_status=PASS`。必验项未检查、真实 FAIL/ERROR、必需覆盖未达标或关键 OPEN 未关闭，均阻止硬件验收。操作员允许提交 `INCOMPLETE` 工程报告，按签名运行披露通过、失败、未测范围及缺口的责任方和关闭条件。硬件验收结论仍以最终 Checker 为准。

运行证据须绑定当前输入和构建、实际 nodeid、seed、独立比较及完成义务。未运行、不可观察或缺少独立判据的场景保持未证明。出现真实设计失败保留 FAIL 和归因证据，验证设施错误先修复。结构观察支持版本绑定、端口核对和候选行为定位。

## 本组规格复核

按 [原文逐行映射](../../../manifest/mbist_pipe_l2_prefetcher.json) 对照输入清单的两份原始文档、行为族、要求和检查点，再从每个检查点反查原文条款、RTL 声明和父级对端。共核对 572 个非空物理行，其中 458 行对应检查点，114 行为有理由的非规范性项。下表中的设计行号和复核行号分别来自所接受的 RTL2Spec 设计文档与质量复核。

| 原文对照 | 功能要求、检查点与复核结果 |
|---|---|
| 设计 23、47–50、104–136、255–257、621–637；复核 14–15 | `REQ-INGRESS` / `CP-INGRESS-CONTRACT` 对账 18 路原始回显及沿前/沿后/沿间观察，`REQ-CAPTURE` / `CP-CAPTURE-HISTORY` 对账控制和四项操作字段各自的更新、保持及连续覆盖。第 624 行的未匹配单选对照沿前已采请求和当前请求均为 1，可检查历史控制和字段。若要检查回显确有重新采样，可在许可的非零单选历史上先撤请求，再给未匹配单选请求，观察回显从 0 到 1 与控制/字段保持是否同时成立。第 255、298、625 行的已知二值条件和 64 组合是探测计划，生产许可、稳定窗与消费仍依 `OPEN-CONTRACT`、`OPEN-PARENT`。 |
| 设计 49、138–152、258、269、539、648–649；复核 16 | `REQ-EGRESS` / `CP-EGRESS-CONTRACT` 检查同一快照的全部 17 路。回显低的历史单路和无请求广播可有相同 `selectedOH`，通过两地址及读写使能的分布区分。禁止的目标接受、同拍读写仲裁、存储副作用和终态由 wrapper/SRAM 侧按 `OPEN-TARGET` 取证。 |
| 设计 154–181、258、339–523、647–648；复核 17 | `REQ-FIELD-PRECISION` / `CP-FIELD-PRECISION` 对照两地址各自来源与门控、持续导出的写数据/掩码/阵列切片及路 9。第 647 行的固定地址对用来区分两地址来源，针对具体截界还需在合法域内分别改变截界两侧的位，区分保留与裁剪。消费者高位需求、地址单位及实际掩码效果由 `OPEN-TARGET` 承接。 |
| 设计 24、28、50、183–197、259–260、310、657–663；复核 18 | `REQ-READ` / `CP-READ-CONTRACT` 比较 256 位输出、四种返回宽度、沿间正反扰动与换码。第 659 行的 0、1、14、16 路样本分别代表四种宽度，其他路身份须有各自的对照证据。第 260、310、660 行的空选择以前序采入未匹配广播码为比较条件，插入未被采入的单选码用于继续选用旧路的对照。读数有效、返回身份、上游消费及有界完成由 `OPEN-PARENT`、`OPEN-TARGET` 承接。 |
| 设计 51、80、199–213、279–280、533、669–674；复核 19、36 | `REQ-RESET` / `CP-RESET-CONTRACT` 对账沿外断言、跨沿保持、释放至首沿前及首沿后，比较旧历史消失和首沿两类候选。复位期间路 0 的宽度与实时性同时由 `CP-READ-CONTRACT` 观察。条件仿真初始化与显式复位比较各有前提，系统释放、CDC、X/Z 及在途处置须依 `OPEN-RESET`、`OPEN-TARGET` 取证。 |
| 设计 319、322、329、523、550–555、562–583；复核 6–8、34、37、74 | `REQ-IDENTITY` / `CP-IDENTITY` 对照接受指纹、派工和 183 端口。操作员记录为原文第 319 行和复核第 34 行补足本基线父实例及 17 路对端的结构位置。上下游时序及事务合法性仍待合同，生成记录、闭包提取回执与实际运行归属依 `OPEN-PROVENANCE` 闭合。 |
| 设计 219、273–310、323、329–333；复核 25–29、38–54、70–76 | 源文的 4 项 `asserted` 表示赋值对照，2 项时序行为由人工读源码支持。Testplan、属性及 CASE 是待实现的候选检查。验证规格中的场景与执行证据留待相应阶段按独立条款和实际运行填写，`OPEN-VERIFICATION` 保持构建和执行待办。 |

### 待确认条款与下一门槛

| 待决项及具体条款 | 责任方与关闭材料 | 下一门槛的影响 |
|---|---|---|
| `OPEN-CONTRACT` · 设计 104–116、124–134、255–257、298、318、621–637；复核 33 | MBIST 控制器与 DUT 接口设计负责人提交当前基线许可表，给出码域 0/16/17/31、无请求广播、无操作、同拍读写、撤请求、连续覆盖和历史延续的生产可达条件及独立期望。 | 阶段 4 须为 `REQ-INGRESS`、`REQ-CAPTURE` 与受影响的路由、空选择场景确定合法类别与期望。相应功能格保持 gap/deferred。 |
| `OPEN-PARENT` · 设计 47–50、59–62、73、319、523；复核 34 | 控制器、L2 Prefetcher 集成及回显/读数消费者提供稳定和采样许可窗口、ack 或选择旁带的用法、有效读数的消费相位、响应身份及完成时限。 | 阶段 4 需定义真实消费义务；后续事务 API 和 checker 需能对账消费及完成。已核对的当前接线支持端口定位。 |
| `OPEN-TARGET` · 设计 49–50、63–65、142–179、187–195、320、645–651；复核 16–18、35 | 各目标 wrapper/SRAM 与 L2 目标集成提交逐路阵列与地址映射、地址单位、需用位与掩码粒度，规定同址和双使能、接受、读返回及有效相位、提交、禁止副作用、仲裁、释放与有界终态的观察事件。 | 阶段 4 需为 `REQ-EGRESS`、`REQ-FIELD-PRECISION`、`REQ-READ` 定义结果域与对账规则；后续目标及消费者层需实际取证。本层可先规划逐端口比较。 |
| `OPEN-RESET` · 设计 199–213、279–280、321、533、669–674；复核 19、36 | SoC/L2 时钟复位及 CDC 负责人提供拓扑、断言/释放、同步、首个合法沿、X/Z 和上电初始化条款；wrapper/SRAM 与上游共同给出在途操作的取消、完成或恢复规则。 | 阶段 4 需区分合法复位历史和终态，集成验证需取证释放与 CDC。局部复位采样方案可继续保留。 |
| `OPEN-PROVENANCE` · 设计 322、550–556、580–583；复核 6–8、37 | RTL 生成/发布负责人交付所指 `source.json` 和生成记录以复核完整 RTL、配置、工具与闭包提取；验证负责人使用登记配方取得当前构建及实际执行回执。 | 阶段 6.1 核验原生来源和构建产物，后续运行结果须绑定该产物。静态派工及当前导出指纹可继续使用。 |
| `OPEN-VERIFICATION` · 设计 323、329–333、564；复核 38–54、76 | 验证侧按选中阶段完成构建、fixture、执行及覆盖证据，取得独立条款后实现功能比较并按要求保留真实结果。 | 后续 Checker 分别验收原生构建、功能、覆盖和交付；当前可完成规格分析与追溯。 |

静态阶段可确定本层职责、可观察字段、候选对照、证据级别及尚缺的条款。建立 active 功能场景时须有适用的独立来源、合法激励、比较规则和完成义务。继续按当前基线分级保存证据，先执行可独立验收的工作，待获得有版本的条款后由操作者按启动约定登记，再补核受影响要求及检查点。

## 比较器输入与结清规则

先冻结同一事件的整组输入和输出，再由独立条款及可追溯的输入历史生成 expected。记录采样相位、前态来源、路号、字段名、位宽、期望、实际与差异。沿前、沿后与沿间各取稳定窗口，回显低、使能低或读数为零的样本仍在检查范围内。没有独立规则时可登记端口观察和候选对照，待获合同后再作产品比较。事件序号用于本地采样追溯，端到端身份由上下游合同确定。

| 检查点 | 本地结清范围 | 仍须独立取证的事项 |
|---|---|---|
| `CP-IDENTITY` | 派工、接受闭包和父级结构静态对照。 | 当前构建及运行的实际归属；完整生成及闭包提取见 `OPEN-PROVENANCE`。 |
| `CP-INGRESS-CONTRACT`、`CP-CAPTURE-HISTORY` | 对账每个纳入的采样沿、沿间保持、18 路回显及三层历史，区分提前变化、错更新和错保持。 | 合法组合与历史、回显消费和旧控制是否产生目标操作见 `OPEN-CONTRACT`、`OPEN-PARENT`、`OPEN-TARGET`。 |
| `CP-EGRESS-CONTRACT`、`CP-FIELD-PRECISION` | 逐路比较门控、旁带和导出的整字段，观察落在截界两侧的扰动；路 9 单独核对。 | wrapper/SRAM 的位需求、地址单位、掩码效果、真实接受、禁止的额外操作和存储终态见 `OPEN-TARGET`。 |
| `CP-READ-CONTRACT` | 对账匹配、允许的空选择、沿间正反扰动、换码和整个 256 位读数。 | 返回有效、身份、消费时窗及完成时限见 `OPEN-PARENT`、`OPEN-TARGET`。 |
| `CP-RESET-CONTRACT` | 比较沿外断言、跨沿保持、释放至首沿前及首沿后，并复核路 0 实时读数。 | 系统释放及 CDC、上电与 X/Z 比较域、在途操作结局和恢复窗口见 `OPEN-RESET`、`OPEN-TARGET`。 |

## 结构化需求与检查点

```yaml
kind: design
dut: mbist_pipe_l2_prefetcher
behavior_groups:
  - id: BG-INPUT-IDENTITY
    behavior: 派工身份、已接受闭包与当前配置的版本绑定
    source: inputs/context/assignment.md#L3-L10
    responsibility: 验证侧核对工作项、top、基线及接受指纹；RTL 发布方提供完整生成和闭包提取记录，后续原生构建回执绑定实际执行产物。
    requirements: [REQ-IDENTITY]
  - id: BG-INGRESS-CANDIDATE
    behavior: 原始请求历史独立采样并传播到上游及各目标回显
    source: inputs/rtl2spec/MbistPipeL2Prefetcher_design_document_zh.md#L106-L120
    responsibility: DUT 暴露 18 路回显；控制器和回显消费者定义采样许可及实际消费，目标接受与完成另外取证。
    requirements: [REQ-INGRESS]
  - id: BG-CAPTURE-CANDIDATE
    behavior: 激活控制与操作字段分层更新，保留各自历史并连续覆盖
    source: inputs/rtl2spec/MbistPipeL2Prefetcher_design_document_zh.md#L122-L136
    responsibility: DUT 的局部历史以后续端口输出取证；生产者确认允许的控制组合与历史，目标 wrapper 确认旧使能和负载的使用。
    requirements: [REQ-INGRESS, REQ-CAPTURE, REQ-EGRESS]
  - id: BG-EGRESS-CANDIDATE
    behavior: 逐路地址/使能分发与选择旁带各自求值
    source: inputs/rtl2spec/MbistPipeL2Prefetcher_design_document_zh.md#L138-L152
    responsibility: DUT 提供 17 路驱动；L2 目标集成和 wrapper 承接旁带解释、实际接受、仲裁、存储副作用和终态。
    requirements: [REQ-EGRESS]
  - id: BG-FIELD-PRECISION-CANDIDATE
    behavior: 两地址分别取源并随分发门控，写数据、掩码及阵列低位持续导出
    source: inputs/rtl2spec/MbistPipeL2Prefetcher_design_document_zh.md#L154-L181
    responsibility: DUT 提供逐路位段；wrapper/SRAM 确定目标映射、地址单位、掩码粒度、有效数据精度与高位需求。
    requirements: [REQ-EGRESS, REQ-FIELD-PRECISION]
  - id: BG-READ-CANDIDATE
    behavior: 已采阵列码选择实时读数，区分异宽零扩展、空选择和上游消费
    source: inputs/rtl2spec/MbistPipeL2Prefetcher_design_document_zh.md#L183-L197
    responsibility: DUT 提供组合读数；wrapper 产生并标定合法读数，上游消费者确认有效窗口、关联身份和消费终态。
    requirements: [REQ-READ]
  - id: BG-RESET-CANDIDATE
    behavior: 异步清除本地历史、复位保持与释放后首拍
    source: inputs/rtl2spec/MbistPipeL2Prefetcher_design_document_zh.md#L199-L213
    responsibility: DUT 提供本地端口响应；SoC/L2 集成定义系统释放、初始化与 CDC，wrapper 和上游承接在途处置。
    requirements: [REQ-RESET]
requirements:
  - id: REQ-IDENTITY
    statement: 派工、已接受闭包和当前父级结构可以静态核对；实际构建及执行归属须绑定原生回执。
    precondition: 使用登记的工程、输入和构建配方。
    observation: 工作项、模块 ID、top、基线、输入指纹和 183 端口及 17 路绑定；后续核对实际 native class、构建源指纹和运行回执。
    timing: 构建前核对静态身份，构建及执行后分别核对实际产物；输入变化后重新绑定受影响证据。
    source: inputs/context/assignment.md#L3-L10
    basis: inferred
    next_action: 依 OPEN-PROVENANCE 补生成及提取原件，并对账已登记配方与实际原生回执。独立身份条款须由操作者在启动时登记。
    status: active
  - id: REQ-INGRESS
    statement: 定义原始请求在何种许可下采样、何时透过 18 路回显可见，以及回显的消费含义。P-SAMPLE 为实现候选。
    precondition: 已知复位态及至少一种合法非零历史；许可的 req/all/array/readen/writeen 组合、连续命令与沿前稳定窗待生产者确认。
    observation: 沿前记录五个控制字段，沿间观察输入扰动，沿后同一快照读取 mbist_ack 和 17 路 ack，随同控制输出区分原始请求与采样许可。
    timing: 分别记录沿前、沿后稳定和沿间稳定；实际许可和上游消费事件待合同定义。
    source: inputs/rtl2spec/MbistPipeL2Prefetcher_design_document_zh.md#L106-L120
    basis: open
    next_action: 按 OPEN-CONTRACT 和 OPEN-PARENT 取得合法码及组合、采样与回显消费条件，并验证观测窗口内规定的回显变化和消费事件。
    status: deferred
  - id: REQ-CAPTURE
    statement: 定义激活控制与操作字段分别应更新或保留的历史规则，包含连续操作与无操作激活。P-CAPTURE 为实现候选。
    precondition: 先建立可区分的非零单选和广播历史；按生产者许可对照抑制、无操作和有操作，读、写、双使能分别判定合法性。
    observation: 沿前记录 array/all/readen/writeen 与 addr/addr_rd/be/indata；沿后对照 17 路 re/we、两地址及各负载切片，另记录回显和旁带区分控制历史。
    timing: 每个相邻沿分别对账输入和稳定输出，沿间扰动用于定位提前更新；可接受的保持长度、撤请求和覆盖条件待合同。
    source: inputs/rtl2spec/MbistPipeL2Prefetcher_design_document_zh.md#L122-L136
    basis: open
    next_action: 按 OPEN-CONTRACT、OPEN-PARENT、OPEN-TARGET 取得控制与操作更新规则、字段有效期及旧使能消费约束，闭合每个受理沿的更新或保留义务。
    status: deferred
  - id: REQ-EGRESS
    statement: 定义选路、分发、选择旁带以及实际目标交接；P-SPREAD 只描述 DUT 的局部驱动候选。
    precondition: 生产者许可的单选、广播、回显低与历史保留前态；target wrapper 的受理、冲突及同址约束待确认。
    observation: 沿后对照 17 路 addr、addr_rd、re、we、ack、selectedOH 与 array；目标接受、仲裁和存储效果须在 wrapper/SRAM 侧观察。
    timing: 同一沿后稳定点比较本层端口；目标接受、释放、提交及终态的时限和观察事件待目标合同。
    source: inputs/rtl2spec/MbistPipeL2Prefetcher_design_document_zh.md#L138-L152
    basis: open
    next_action: 按 OPEN-CONTRACT 和 OPEN-TARGET 确认目标映射、旁带条件和合法路由历史，取得接受及副作用合同后按操作身份对账应有及禁止的接受和终态。
    status: deferred
  - id: REQ-FIELD-PRECISION
    statement: 定义每个目的端点必须保留的地址、数据、掩码及阵列编码位和单位；P-SLICE 仅说明当前端口切片。
    precondition: 已知有效历史，经许可送独立的读写地址、数据和掩码图样；阵列映射、有效地址及高位压力是否属于生产域待确认。
    observation: 使用 17 路绑定位宽对照 addr、addr_rd、wdata、wmask、array；本闭包只能观察已导出的位及未分发路的门控，消费者精度与掩码效果在目标层核对。
    timing: 沿后在同一稳定快照对账所有路，另取保留历史与换路后的快照；目标实际消费时点依接口合同。
    source: inputs/rtl2spec/MbistPipeL2Prefetcher_design_document_zh.md#L154-L181
    basis: open
    next_action: 按 OPEN-TARGET 取得逐路地址单位与范围、字段映射、掩码粒度、有效数据位及高位需求，核验字段到真实目标结果的传递。
    status: deferred
  - id: REQ-READ
    statement: 定义匹配、空选择、异宽读回及上游消费；P-LIVE 为已采阵列码对应的组合读数候选。
    precondition: 从许可的匹配历史开始；空选择须先建立合同允许的未匹配采样历史；各路读数可区分并可追溯到返回身份。
    observation: 同一快照记录 17 路 rdata 和 256 位 mbist_outdata，区分命中路扰动、非命中路扰动、换码和空选择；响应有效、身份及消费须在目标和上游层取得。
    timing: 沿间扰动后和换码沿后分别采稳定值；目标返回延迟、上游消费有效窗及终结时限待合同。
    source: inputs/rtl2spec/MbistPipeL2Prefetcher_design_document_zh.md#L183-L197
    basis: open
    next_action: 按 OPEN-PARENT 和 OPEN-TARGET 取得读源与位宽、空选择语义、响应时限和身份、消费事件，核对已接受操作的响应和终态。
    status: deferred
  - id: REQ-RESET
    statement: 定义本地清历史、复位期间读数及释放后首拍；系统释放、CDC、上电初态和在途操作另由集成及目标负责。P-RESET 为实现候选。
    precondition: 建立可区分的非零历史和路 0 读数；系统允许的断言、释放、在途状态及 X/Z 比较域待确认。
    observation: 分相位观察所有回显、17 路两地址、使能、字段及旁带和 256 位读数；系统释放、跨域与在途终态在集成层取证。
    timing: 分别定位沿外断言、复位跨沿、释放至首沿前、首个非复位沿及其后的稳定点；首个合法采样沿待系统合同。
    source: inputs/rtl2spec/MbistPipeL2Prefetcher_design_document_zh.md#L199-L213
    basis: open
    next_action: 按 OPEN-RESET 与 OPEN-TARGET 确认断言、释放、CDC、初始化及在途处置；对账复位期观察、首个合法命令、旧历史及在途终态。
    status: deferred
checkpoints:
  - id: CP-IDENTITY
    requirement: REQ-IDENTITY
    stimulus: 静态核对接受清单、派工与当前绑定；实际原生归属在登记配方构建及执行后核对回执。
    observation: DUT/top、模块 ID、基线与配置、RTL 字节指纹、183 项端口、17 路父级结构对端；后续读取构建源清单、配方、产物身份和实际运行绑定。
    comparison: 静态部分按接受指纹及派工约束逐项一致；实际归属须另由当前构建和运行回执闭合，生成来源依 OPEN-PROVENANCE。
  - id: CP-INGRESS-CONTRACT
    requirement: REQ-INGRESS
    stimulus: 生产者确认合法后，对照 req 跳变及连续为高、无请求广播、未匹配单选、匹配码边界，并从先前非零控制历史观察。
    observation: pre(n) 记录 req/all/array/readen/writeen 与复位；post(n) 同步记录 mbist_ack 和 17 路 ack，并带同拍使能和 selectedOH；沿间仅扰动命令并复读稳定快照。
    comparison: 从独立许可和采样合同计算何时应回显、哪些目标可见以及何时应保持；每个已纳入的沿及沿间对照都须核对 18 路，实际回显消费按 OPEN-PARENT 在上游另行对账。
  - id: CP-CAPTURE-HISTORY
    requirement: REQ-CAPTURE
    stimulus: 由许可的单选及广播非零历史出发，给不同的新旧字段，分别对照撤请求、未匹配抑制、无操作激活、读、写、合法双使能及连续覆盖。
    observation: 记录相邻沿的 pre(n) 控制与四项操作字段、post(n) 的 17 路 addr/addr_rd/re/we/wdata/wmask/array/selectedOH 和全部回显；沿间读取稳定值以判别命令直通。
    comparison: 按独立许可和保持表逐沿对账请求、控制及负载三层更新，检查应变和不应变字段、无操作时的旧字段及连续操作的覆盖；旧使能触发的目标效果依 OPEN-TARGET 跟踪。
  - id: CP-EGRESS-CONTRACT
    requirement: REQ-EGRESS
    stimulus: 只对独立合同许可的 17 路单选、匹配及未匹配广播、历史延续和读写组合定义功能样本；以回显低的历史单路和广播作对照。
    observation: post(n) 同一稳定快照逐路记录 addr、addr_rd、re、we、selectedOH、ack、array，辅以字段检查点；wrapper/SRAM 处另观测接受、冲突、提交及释放事件。
    comparison: 按独立目标映射及旁带消费约束核对所有路的应有和禁止驱动。完成须按操作身份逐目标对账合同规定的接受、应有或禁止副作用及有界终态；本层端口只能闭合驱动比较。
  - id: CP-FIELD-PRECISION
    requirement: REQ-FIELD-PRECISION
    stimulus: 在合法操作和历史保持中分别编码两地址，从 6/7/9 位地址、13/64/100/256 位写数据、1/4/64 位掩码及 1–5 位阵列各截界选取可区分的位图；仅在获准域内驱动高位。
    observation: post(n) 逐路保存两地址和 wdata/wmask/array 全部导出位，含路 9，覆盖分发及未分发；目标端记录解码地址、有效字位和实际掩码效果。
    comparison: 依据独立的读写地址单位、位映射、目标需用位和掩码粒度逐字段对账，不填补未导出位。完成包括应保留位可送达、禁改存储位置保持；若消费者需上游高位，OPEN-TARGET 保留交接缺口。
  - id: CP-READ-CONTRACT
    requirement: REQ-READ
    stimulus: 合同确认后建立匹配、广播匹配及可达的已采空选择历史；选择不同的 13/64/100/256 位返回图样，沿间分别两次扰动命中和未命中路，另对照换码与未被采入的暂态码。
    observation: 沿间组合稳定时和换码 post(n) 同时取 17 路 rdata 及 256 位 mbist_outdata；在目标与上游独立有效窗口另记返回身份和实际消费事件。
    comparison: 按独立选路、有效位及空选择条款比较全部 256 位，含高位和不应影响输出的返回。按操作身份连接目标返回与上游消费，核对所需响应及有界终态；闭包须保留无有效位、事务 ID 和消费信号的边界。
  - id: CP-RESET-CONTRACT
    requirement: REQ-RESET
    stimulus: 按集成允许的复位历史，从非零两地址、负载、使能与不同路 0 和旧选路读数起步，对照沿外断言、跨沿保持、许可释放及首沿匹配与未匹配候选。
    observation: 逐相位同拍记录 reset/clock、18 路回显、17 路两地址、使能、数据、掩码、array、selectedOH、路 0 rdata 与上游读数；另在集成层记录同步释放和在途操作状态。
    comparison: 按独立复位条款对账优先级、清历史、保持、首沿和复位时读数；逐相位检查旧字段是否重现并按系统合同核对允许或禁止的在途响应及规定的终态。条件仿真初始化和 X/Z 规则单独取证。
```
