
# data_storage 验证规格

## 范围与来源

本轮验证对象为香山公开主线 `public-9b0eeb0a5`、commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`、`DefaultConfig` 下的 `l2/data_storage`，工程 DUT 键为 `data_storage`，RTL top 为 `DataStorage`。基线以 [baseline.json](../../../manifest/data_storage.json) 为准，输入盘点以 [input_inventory.json](../../../manifest/data_storage.json) 为准，设计要求以 [设计主规格](../design/data_storage.md) 为准。当前盘点只提供 11 个 RTL 文件和工程实现，`document_mode=derive`，没有与 `public-9b0eeb0a5` 同版本的独立设计文档；因此当前来源只能分为输入历史、RTL 候选事实、历史参考和外部 OPEN，不能把 RTL 或本轮文档写成 `confirmed` 独立依据。

`previous_project` 仅作为只读历史参考。它对应 `public-292ba8ef6 / DefaultConfig`，其中的旧运行、旧覆盖、旧签名和旧结论均不得作为本轮证据。当前工作区的验证源码虽按原字节从历史实现补入，但这些文件仍未在 `public-9b0eeb0a5` 上构建、复核或执行；其中遗留的 `public-292ba8ef6` 和缺失 `inputs/docs/data_storage.md` 引用也必须在执行前按当前设计规格修正。本规格只定义计划、判据和退出范围，不填写尚未执行的 pass/fail。

设计规格中的 13 个 `behavior_groups`、17 条 `requirements` 和 29 个 `checkpoints` 全部承接。结构化 ID 保持稳定，场景和后继执行必须按当前设计正文中的观察精度复核，尤其是 MBIST 6 位锁存选择与模板侧 5/6 位编号线、`all` 不直接并入公开 OR、读写重叠的写优先规则、`ram_hold` 抑写后的剩余读资格，以及 `set[0]` 与 `{way,set[9:1]}` 的候选地址映射。

## 端口事务与观察相位

| 生产者及入口 | 合法历史与采样边界 | 接收端、观察点与完成义务 |
| --- | --- | --- |
| 系统角色驱动 `clock` 与高有效 `reset` | 正向场景从静默复位释放开始。复位拉高前令普通请求、MBIST 请求、测试时钟和辅助时钟静默；异步复位与主沿错开建立。复位期间仍有目标边沿或组合资格的序列只作受控诊断。 | 复位引起控制资格清除并屏蔽公开输出，但不证明阵列或捕获寄存器被擦除。以真实分片目标沿界定已提交或已捕获事件，复位后新事务必须使用新身份；每个旧义务标为取消、提交或仍待证。 |
| 普通上游接口角色模拟 MainPipe s3，驱动 `io_en`、`io_req_valid`、`io_req_bits_wen`、`io_req_bits_way[2:0]`、`io_req_bits_set[9:0]`，写时驱动 `io_wdata_data[511:0]` | 在主时钟上升沿 N 前稳定字段。普通接口没有 ready；候选入口只在 `io_en=1` 且 `io_req_valid=1` 时接受新请求。连续普通请求采用空拍或交替 bank；`01`、`10` 只作叶级诊断，相邻同 bank 只作当前优先诊断。 | 在 N 前保存完整输入，在 N 后核对唯一 bank 接受、读标记和保持资格。真实访问必须在目标分片上升沿且 `en=1` 时确认；写入用后续合法读回结清，读响应在 N+1 稳定窗同时观察 `io_rdata_data[511:0]` 与 `io_error`。叶端没有消费反馈。 |
| MBIST 控制器角色驱动 `req`、`all`、`array[5:0]`、`readen`、`writeen`、`addr[12:0]`、`addr_rd[12:0]`、`be`、`indata[136:0]` | 在命令采样沿 M 前建立电平。隔离对照先验证唯一单读或单写，再分别构造保持、刷新、撤请求、广播、失配、读写重叠和地址差分。控制器完整命令合法性仍为 OPEN；诊断输入不得冒充生产可达流。 | 公开 ACK 反映采样 `req`，不是目标提交确认。分发须逐片观察；公开 `outdata[136:0]` 只按锁存的 6 位编号选择有效片，`all` 不直接并入选路。实际读写由目标分片有效上升沿确定；R 为局部读使能采样沿，R+2 捕获结果与公开路由分别结清。 |
| DFT 平台角色驱动八组各 7 个一位控制，包括 `ram_hold`、`ram_bypass`、`ram_bp_clken`、`ram_aux_clk`、`ram_aux_ckbp`、`ram_mcp_hold`、`cgen` | 普通和 ECC 功能对照中 DFT 静默。逐片探查只在主时钟或辅助源处于已知低电平时改变控制；`ram_hold` 以目标沿实际电平判定。跨源热切换和实体宏切换窗口未证明。 | 观察控制是否到达对应分片、主门控和辅助选路、目标边沿、`en`、读写模式与地址，再用已知行和邻片哨兵确认副作用。当前行为外壳中的旁路位只用于连接与公开后果对照，不提供实体宏信用。 |

所有测试代驱的上游只表示端口角色，不把上游整机资格、缓存、仲裁或消费行为计入本层结论。每个事务在驱动前确定预期入口、目标分片、允许取消和有界响应窗；观察器必须同时保存沿前输入、沿上采样、沿后公开输出以及逐分片真实目标事件。额外目标边沿、重复访问、误写、错窗和缺少计划有效沿都属于差异。

## 独立判据与区分性对照

| 判据与适用范围 | 独立来源、身份和粒度 | 代表性错误算法与拒绝它的对照 |
| --- | --- | --- |
| 普通载荷、整行和分片隔离 | 从输入历史建立 `(bank, local_address, slice)` 账本，每片载荷 128 位，整行由四段低到高拼接。输入写值和预置哨兵独立于 DUT。 | 同局部地址的两个 bank、相邻局部地址、way/set 端点及四个互异段可拒绝错 bank、地址截断、片重排和缺写。没有真实提交的写不能用读回结果倒推。 |
| 普通入口、保持与读窗 | 输入事务给出身份、方向、地址、载荷和期望读窗。入口资格、一周期呈现、N+1 窗及同 bank 诊断规则来自当前设计规格的 `inferred` 候选，只能作叶级诊断。 | 有效全零与空选择都输出零，必须靠读身份、目标事件和前后非零窗区分。相邻 A/B 的不同方向、地址和载荷可拒绝旧副本优先、前后错拍和重复访问。 |
| MBIST 分发、访问与捕获 | 预写 A/B/C 三个互异 137 位原始字、完整命令、锁存片号和逐片目标事件构成独立账本；候选分发/捕获相位来自 `inferred` 设计规则。 | 保持 ACK 高但阻断目标边沿可拒绝“ACK 即完成”；`all=1` 但公开只选锁存片的非对称字可拒绝八片 OR；`rdataReg` 与阵列不同可发现陈旧捕获；读写重叠及 `ram_hold` 对照可区分规则错误。 |
| ECC 候选规则 | 输入载荷和候选系统化 Hamming 数学关系提供条件判据；公式本身在本轮仍为 `inferred`。产品位序、权威向量、合法整字注入和上层恢复没有独立来源。 | 单位置信息位、Hamming 位和总偶位翻转，以及跨类别双异位组合，可区分只查综合征或只查总偶的错误算法。干净写读和受控原始注入只作叶级诊断，不关闭产品 ECC OPEN。 |
| DFT 与复位历史 | 外部控制、主/辅助时钟边沿、已知 A/B 字和真实目标提交构成因果对照；安全时序和实体宏语义没有独立来源。 | 有无使能、邻片隔离、显式重发及已提交/未提交区分可发现误门控、自动补写、复位误清阵列和重放。复位同刻只按实际采到的旧资格作条件诊断，不把仿真求值顺序当产品约束。 |

所有当前静态行为规则的 `basis` 均为 `inferred` 或 `open`。输入账本可以独立判定“写入什么数据后应读回什么”，但不能单独确认 bank/地址映射、握手相位、MBIST 接管优先级、复位范围和实体宏时序。若后续取得同基线独立接口合同，再更新来源身份和受影响场景；不得用 DUT 自身写回或捕获结果生成并固定正确期望。

## 类别、结果域与检查点对账

下表把每个要求与场景关联。完整结果域在本文 `behavior_matrix` 中逐项列出，共 32 个场景和 52 个结果域：33 个 `planned`、11 个 `gap`、4 个 `na`、4 个 `out-of-domain`。`planned` 只表示已经定义刺激与判据，本轮尚未执行，不表示 PASS。

| 要求 / 检查点 | 场景 | 类别与关键历史 | 证据层级 |
| --- | --- | --- | --- |
| `P-INGRESS` / `C-INGRESS-QUAL` | `S-INGRESS-QUAL` | 00 与 11 资格、双 bank、读写 | 输入账本加叶级诊断 |
| `P-INGRESS` / `C-INGRESS-QUAL` | `S-INGRESS-MIXED` | 01/10 混合资格 | 叶级诊断 |
| `P-INGRESS` / `C-INGRESS-ADDR` | `S-INGRESS-ADDR` | `set[0]`、way/set 边界与局部地址隔离 | 输入账本加候选映射诊断 |
| `P-HOLD` / `C-HOLD-LIFETIME` | `S-HOLD-EXPIRY` | 单拍 A 后空拍到期 | 输入身份加叶级诊断 |
| `P-HOLD` / `C-HOLD-PRIORITY` | `S-HOLD-ALTERNATE` | 相邻异 bank、四种 R/W 方向 | 输入账本加叶级诊断 |
| `P-HOLD` / `C-HOLD-PRIORITY` | `S-HOLD-SAME-BANK` | 相邻同 bank 当前优先诊断 | 叶级诊断 |
| `P-STORAGE` / `C-STORAGE-COMMIT` | `S-STORAGE-COMMIT` | 四片整行提交、地址与 bank 隔离 | 输入账本加叶级诊断 |
| `P-STORAGE` / `C-STORAGE-HOLD` | `S-STORAGE-HOLD` | 单片实时抑写、无自动补写、显式重发 | 输入账本加叶级诊断 |
| `P-READ` / `C-READ-WINDOW` | `S-READ-WINDOW` | 隔离或异 bank 交替读、N+1 窗 | 输入账本加候选相位 |
| `P-READ` / `C-READ-EMPTY` | `S-READ-EMPTY` | 有效全零、写窗与空选择同值 | 输入身份加叶级诊断 |
| `P-READ` / `C-READ-HAZARD` | `S-READ-HAZARD` | 单片缺边沿、同 bank 后继访问 | 条件叶级诊断 |
| `P-ECC-CODE-RULE` / `C-ECC-MATH` | `S-ECC-MATH` | 候选干净、单翻与双异位数学 | 独立数学，不含 DUT |
| `P-ECC` / `C-ECC-CLEAN` | `S-ECC-CLEAN` | 两 bank 四片干净写读 | 输入账本加叶级诊断 |
| `P-ECC` / `C-ECC-FAULT` | `S-ECC-FAULT` | 合法注入、孤立错误与恢复 | 产品前提未确认 |
| `P-ECC` / `C-ECC-FAULT` | `S-ECC-LEAF-AGGREGATION` | 固定片的零、全部单位置和双异位聚合 | 叶级受控实验加数学 |
| `P-MBIST-SELECT` / `C-MBIST-ACK` | `S-MBIST-ACK` | 请求采样、方向延展、刷新与撤回 | 叶级诊断 |
| `P-MBIST-SELECT` / `C-MBIST-SELECT` | `S-MBIST-SELECT` | 八片命中、边界失配、广播和旧锁存 | 叶级诊断 |
| `P-MBIST-SELECT` / `C-MBIST-WAIT` | `S-MBIST-WAIT` | 无选择、等待旧字、真实新字和陈旧值 | 输入账本加叶级诊断 |
| `P-MBIST-TARGET` / `C-MBIST-ADDR` | `S-MBIST-ADDRESS` | 两种模板、地址端点及字段差分 | 输入账本加叶级诊断 |
| `P-MBIST-TARGET` / `C-MBIST-MODE` | `S-MBIST-TAKEOVER` | 单读、单写、写优先、抑写后读及普通重叠 | 输入账本加叶级诊断 |
| `P-MBIST-CAPTURE` / `C-MBIST-CAPTURE` | `S-MBIST-CAPTURE` | R+2 捕获、撤 ACK、未访问和介入地址 | 输入账本加叶级诊断 |
| `P-DFT-CLOCK` / `C-DFT-GATE` | `S-DFT-GATE` | 八片门控的四种控制组合及无请求 | 输入账本加叶级诊断 |
| `P-DFT-CLOCK` / `C-DFT-AUX` | `S-DFT-AUX` | 八片辅助源选择、无/有使能和隔离 | 输入账本加叶级诊断 |
| `P-DFT-BYPASS` / `C-DFT-BYPASS` | `S-DFT-BYPASS` | 八片两位旁路四组合 | 行为外壳诊断 |
| `P-RESET` / `C-RESET-CLEAR` | `S-RESET-CLEAR` | 空闲、普通在途、MBIST 在途和捕获在途 | 叶级诊断 |
| `P-RESET` / `C-RESET-RECOVER` | `S-RESET-RECOVER` | 提交保留、受抑不回放、复位后首笔访问 | 输入账本加叶级诊断 |
| `P-RESET` / `C-RESET-EDGE` | `S-RESET-EDGE` | 捕获取样、非静默资格和辅助边沿 | 受限叶级诊断 |
| `OPEN-PARENT-CONTRACT` / `C-OPEN-PARENT` | `S-OPEN-PARENT` | 真实 s3 发起、s5 消费和返回源 | 父级独立合同待证 |
| `OPEN-ECC-CONTRACT` / `C-OPEN-ECC` | `S-OPEN-ECC` | 产品 ECC 位序、注入、定位和恢复 | ECC/集成合同待证 |
| `OPEN-MBIST-CONTRACT` / `C-OPEN-MBIST` | `S-OPEN-MBIST` | 控制器合法命令、地址/掩码、选择线和消费 | 控制器合同待证 |
| `OPEN-DFT-MACRO` / `C-OPEN-DFT` | `S-OPEN-DFT` | 实体宏旁路、时钟切换和复位安全 | DFT/宏合同待证 |
| `OPEN-EXECUTION` / `C-OPEN-EXEC` | `S-OPEN-EXEC` | 当前构建、签收运行、比较和覆盖 | 本轮动态验收待证 |

### 大空间与抽样依据

- 两个 bank、八个 MBIST 片号、两种 SRAMTemplate、四种相邻 R/W 方向、八个分片的 DFT 抑写和旁路两位组合均可有限枚举并采用定向检查。
- 局部地址空间为 0 到 4095，完整 way/set 空间更大；定向覆盖局部地址 0/4095、way 0/7、set 0/1 与 1022/1023、相邻局部地址及中间扰动，之后可用显式种子的约束随机补较长合法历史。随机只改变已声明合法域，不代替边界、优先级和副作用对照。
- 512 位普通行和 137 位原始字不展开全值空间。采用每段互异、非对称标记字、零字、护卫地址及可区分的 A/B/C 代际字；数学位位置按信息、Hamming 和总偶类别分层，不把任意大笛卡尔积列为计划。
- MBIST 广播、`req=0`、失配、ACK 撤回、读写重叠和模板侧窄编号线属于当前设计规格新明确的观察边界，必须在对应场景中逐项对账，不能用单项命中 bin 代替。

## 缺口、不适用与承接

| 场景 | 未证明或不适用的结果域 | 处置 | 关闭条件与责任 |
| --- | --- | --- | --- |
| `S-INGRESS-QUAL` | X/Z 资格与稳定性 | `gap` | 默认 native 二态不能证明未知态传播。验证负责人需接入支持 X/Z 的仿真或形式环境，并保留实际样本。 |
| `S-INGRESS-MIXED` | 混合输入的 MainPipe 正向发起 | `out-of-domain` | 本层只把混合资格作为诊断。父级负责人需提供 `public-9b0eeb0a5` 同版本发起合同和联动轨迹，由 `S-OPEN-PARENT` 承接。 |
| `S-HOLD-EXPIRY` | 副本出队确认或重试握手 | `na` | 普通接口没有该返回，副本到期由本层资格与目标边沿结算；若父级合同定义重发，由 `S-OPEN-PARENT` 验证。 |
| `S-HOLD-SAME-BANK` | 相邻同 bank 作为合法常规服务 | `out-of-domain` | 当前叶级只验证当前优先诊断。父级需用 RequestArb、MainPipe 和 Hint 轨迹确认生产合法域。 |
| `S-READ-WINDOW` | 叶端 ready/valid 背压 | `na` | 叶端没有输出 valid 或消费反馈。父级 s5 消费资格与返回源由 `S-OPEN-PARENT` 核对。 |
| `S-ECC-MATH` | 数学向量提供 DUT 执行信用 | `na` | 数学自检不含 DUT 事务。DUT 干净路径由 `S-ECC-CLEAN` 和 `S-ECC-LEAF-AGGREGATION` 核对，产品位序仍由 `S-OPEN-ECC` 承接。 |
| `S-ECC-CLEAN` | 137 位产品码字逐位金向量 | `gap` | ECC/集成负责人需提供 `public-9b0eeb0a5` 的位序、码制来源和权威向量，之后逐片比较完整写字。 |
| `S-ECC-FAULT` | 有授权的选中错误、隔离和恢复 | `gap` | ECC/宏及 MBIST 负责人需提供位序、向量、合法注入与退出许可，验证负责人再执行干净、单翻、双翻和重写对照。 |
| `S-MBIST-WAIT` | 控制器对新字的真实消费 | `gap` | 叶端没有外部消费反馈。控制器负责人需在 `S-OPEN-MBIST` 提供协议、消费边沿和逐任务轨迹。 |
| `S-DFT-AUX` | 无独立宏约束的热切换 | `out-of-domain` | 当前实验仅在双源已知低电平时切换。DFT/宏负责人需按 `S-OPEN-DFT` 给出安全窗口和绑定证据。 |
| `S-DFT-BYPASS` | 实体宏旁路功能等价 | `gap` | 当前只有行为外壳。需提供真实宏定义、集成绑定和版本证据，再在宏边界比较旁路与公开后果。 |
| `S-RESET-CLEAR` | 复位擦除阵列或捕获历史 | `na` | 当前合同区分控制清除与存储保留，保留行为由 `S-RESET-RECOVER` 核对；若宏合同定义擦除，由 `S-OPEN-DFT` 承接。 |
| `S-RESET-EDGE` | 不可区分的物理同刻竞争 | `gap` | 当前只比较可观测的有序求值。平台/宏负责人需提供同刻、跨域和复位期间有效目标边沿的独立约束及可观察证据。 |
| `S-OPEN-PARENT` | 真实 s3/s5、Hint、MCP2 与返回源 | `gap` | 父级负责人需提供 `public-9b0eeb0a5 / DefaultConfig` 同版本 RequestArb、MainPipe、Slice、独立合同及阵列/缓冲可区分轨迹。 |
| `S-OPEN-ECC` | 产品 ECC 位序、注入、定位与恢复 | `gap` | ECC/宏、MBIST 与集成负责人需提供准确位映射、权威向量、注入权限、错误分类和恢复合同。 |
| `S-OPEN-MBIST` | 控制器合法命令、字段和消费 | `gap` | 控制器负责人需明确保持/撤回、普通互斥、地址 bit 12、独立写地址、`be`、`selectedOH`、模板侧编号线和外部消费。 |
| `S-OPEN-DFT` | 实体宏旁路、时钟切换与复位安全 | `gap` | DFT/宏负责人需提供 `public-9b0eeb0a5` 实体宏定义、绑定、热切换窗口、复位静默与目标约束。 |
| `S-OPEN-EXEC` | 本轮构建、签收运行、实际比较与覆盖 | `gap` | 后续阶段必须产生当前 native 构建、显式种子签名运行、逐例比较、必要波形、功能覆盖和原生覆盖；旧回执不得复用。 |

## 事务 API、模型与检查器

当前工作区已有从历史实现补入的 `transactions.py`、`env/`、`model.py`、`checker.py`、`coverage.py` 和 `tests/`。这些文件是本阶段之后的待复核实现输入，不是本轮通过证据。执行前必须把其中遗留的旧基线声明和缺失文档路径改为当前设计/验证来源，并重新核对所有节点映射。

| 实现职责 | 当前入口与语义 | 尚需完成 |
| --- | --- | --- |
| 事务与生命周期 | `transactions.py` 定义 `MainRequest`、`MbistCommand`、`SliceControls`，保留原始位宽和 UID；`env/agent.py` 提供普通请求、MBIST 命令、DFT 控制、推进、复位和读窗结清接口。 | 核对当前 RTL 导出端口绑定及 API 接受的合法域；每个已接受 UID 必须有有界完成或显式取消。 |
| 唯一驱动与观察 | `env/driver.py` 驱动端口；`env/monitor.py` 在相关半周期保存输入、目标片事件和公开输出。测试不得直接改写同一物理引脚。 | 复核新基线层名、节点映射、目标沿采样、6 位锁存选择、模板侧窄编号线和四个公开输出；不能把 ACK 或数据变化当作响应 valid。 |
| 独立模型 | `model.py` 以输入账本维护普通视图、原始视图、bank/局部地址/片序列、held 历史和数学码字；不读取 live DUT 生成 golden。 | 将当前设计中的 `inferred` 规则标为诊断来源，不让模型复制 RTL 内部方程掩盖歧义；产品 ECC/MBIST 语义仍由 OPEN 承接。 |
| 检查器 | `checker.py` 按 UID、epoch、phase、checkpoint 和 obligation 核对接受、目标、窗口和响应，并拒绝重复、缺失或未结清义务。 | 对写提交、读窗、MBIST 捕获和复位取消分别计 obligation；只命中覆盖 bin 不能产生 functional credit。 |
| 覆盖 | `coverage.py` 声明 11 个正权功能组、28 个覆盖点和延迟检查点；组目标保持 100%，不删 bin 或缩小交叉。 | 将 monitor 的语义事件与当前设计字段逐项对齐，尤其 `all`、锁存旧选择、读写重叠和抑写后读。覆盖命中仍不等于比较成功。 |
| 一致性自检 | 测试中应双向检查 requirements、checkpoints、scenario ID、结果域、合法域和实际测试收集。 | 在尺寸较大的交叉未展开时登记抽样依据；不能以“其他”兜底或只靠 schema 自检宣称整机正确。 |

普通数据输入和读取历史的独立答案来自测试预先定义的输入账本。当前候选映射为 `bank=set[0]`、`local_address={way,set[9:1]}`，等价于 `local_address=512*way+floor(set/2)`；该映射仍是 `inferred`，必须通过双 bank、相邻局部地址和错位数据对照检验。模型与 RTL 同源于旧实现的字段不得提升为独立确认。

## 场景入口与映射现状

以下测试路径均为 `ut_project` 相对路径。入口存在只表示计划已落地到文件名，不表示已在当前基线执行，也不表示独立 oracle 满足。执行阶段须重新核对收集到的 nodeid、参数实例、native 构建和断言结果。

| 场景 | 当前测试入口 | 观察重点 |
| --- | --- | --- |
| `S-INGRESS-QUAL` | `tests/test_data_storage_scenarios.py::test_qualified_ingress_and_idle_payload_have_exact_targets` | 00/11、双 bank、读写目标与空拍无副作用 |
| `S-INGRESS-MIXED` | `tests/test_data_storage_scenarios.py::test_mixed_qualification_never_creates_new_access` | 01/10 诊断域、无标签和目标 |
| `S-INGRESS-ADDR` | `tests/test_data_storage_scenarios.py::test_bank_way_and_local_address_endpoints` | 地址端点、`set[0]`、way/set 与 bank 隔离 |
| `S-HOLD-EXPIRY` | `tests/test_data_storage_scenarios.py::test_single_request_hold_expires_without_replay` | 一周期保持和到期后无重放 |
| `S-HOLD-ALTERNATE` | `tests/test_data_storage_scenarios.py::test_alternating_banks_all_read_write_direction_pairs` | 异 bank 四方向、两个独立读窗 |
| `S-HOLD-SAME-BANK` | `tests/test_data_storage_scenarios.py::test_adjacent_same_bank_current_request_priority_diagnostic` | 当前同 bank 优先、旧副本不重放 |
| `S-STORAGE-COMMIT` | `tests/test_data_storage_scenarios.py::test_four_slice_commit_and_neighbor_guard_readback` | 四片提交、护卫地址和回读 |
| `S-STORAGE-HOLD` | `tests/test_data_storage_scenarios.py::test_single_slice_write_inhibit_release_and_explicit_reissue` | 单片 `ram_hold`、无自动补写、显式重发 |
| `S-READ-WINDOW` | `tests/test_data_storage_scenarios.py::test_read_tags_target_edges_and_first_response_window` | N+1 读窗、目标事件和空后继窗 |
| `S-READ-EMPTY` | `tests/test_data_storage_scenarios.py::test_read_zero_identity_write_and_idle_selection_windows` | 有效零读与空选择区分 |
| `S-READ-HAZARD` | `tests/test_data_storage_scenarios.py::test_blocked_slice_and_same_bank_interposition_read_diagnostic` | 阻片陈旧值、同 bank 后继介入 |
| `S-ECC-MATH` | `tests/test_data_storage_model.py::test_math_ecc_fixed_vectors`、`test_math_ecc_wrong_error_predicates_are_distinguished` | 候选数学公式、固定向量、错误判据对照 |
| `S-ECC-CLEAN` | `tests/test_data_storage_scenarios.py::test_clean_rows_both_banks_all_slice_write_and_read_observations` | 两 bank 四片干净写读与错误零 |
| `S-ECC-FAULT` | deferred | 缺少产品位序、向量和授权注入 |
| `S-ECC-LEAF-AGGREGATION` | `tests/test_data_storage_ecc_leaf.py::test_ecc_leaf_error_aggregation_and_raw_payload` | 固定片零、全部单位置、双异位及原始载荷 |
| `S-MBIST-ACK` | `tests/test_data_storage_scenarios.py::test_mbist_ack_direction_stretch_refresh_and_miss_controls` | 请求采样、延展、刷新与撤回 |
| `S-MBIST-SELECT` | `tests/test_data_storage_scenarios.py::test_mbist_all_slice_ids_broadcast_and_stale_selection` | 八片命中、`all` 与公开单路、旧锁存 |
| `S-MBIST-WAIT` | `tests/test_data_storage_scenarios.py::test_mbist_ack_while_waiting_or_target_clock_blocked` | ACK 期间的旧值、缺边沿和真实新值 |
| `S-MBIST-ADDRESS` | `tests/test_data_storage_scenarios.py::test_mbist_address_endpoints_and_full_width_differential_fields` | 13 位输入、低 12 位目标、`be`/编号差分 |
| `S-MBIST-TAKEOVER` | `tests/test_data_storage_scenarios.py::test_mbist_direction_conflict_hold_and_ordinary_overlap` | 写优先、`ram_hold` 抑写后读、普通重叠 |
| `S-MBIST-CAPTURE` | `tests/test_data_storage_scenarios.py::test_mbist_capture_phase_with_withdrawal_and_intervening_address` | R+2、撤 ACK、无目标和介入地址 |
| `S-DFT-GATE` | `tests/test_data_storage_scenarios.py::test_slice_main_clock_gate_and_cgen_cross` | 八片门控四组合与无访问使能 |
| `S-DFT-AUX` | `tests/test_data_storage_scenarios.py::test_slice_aux_source_selection_and_independent_pulse` | 辅助源选择、独立脉冲和邻片隔离 |
| `S-DFT-BYPASS` | `tests/test_data_storage_scenarios.py::test_slice_bypass_controls_equivalent_in_behavioral_shell` | 行为外壳两位四组合 |
| `S-RESET-CLEAR` | `tests/test_data_storage_scenarios.py::test_quiet_reset_clears_control_in_each_pending_phase` | 多阶段静默复位、控制清除和公开屏蔽 |
| `S-RESET-RECOVER` | `tests/test_data_storage_scenarios.py::test_reset_keeps_committed_and_suppresses_uncommitted_actions` | 已提交保留、未提交不回放、新访问 |
| `S-RESET-EDGE` | `tests/test_data_storage_scenarios.py::test_reset_and_capture_same_timestamp_order_diagnostic` | 可观测求值顺序、非静默资格和辅助边沿 |
| `S-OPEN-PARENT` | deferred | 父级同基线合同和联动轨迹 |
| `S-OPEN-ECC` | deferred | 产品 ECC 合同与上层恢复 |
| `S-OPEN-MBIST` | deferred | 控制器协议和真实消费 |
| `S-OPEN-DFT` | deferred | 实体宏与安全时钟/复位合同 |
| `S-OPEN-EXEC` | deferred | 当前基线受管构建、全量及覆盖 |

另有已登记随机入口：`tests/test_data_storage_random.py::test_random_ordinary_addresses_rewrites_and_long_history` 关联 `S-INGRESS-ADDR`、`S-HOLD-ALTERNATE`、`S-STORAGE-COMMIT`、`S-READ-WINDOW`、`S-ECC-CLEAN`；`test_random_mbist_isolated_raw_rewrites_and_capture` 关联 `S-MBIST-ADDRESS`、`S-MBIST-CAPTURE`。随机用例必须使用显式 `toffee_ut_seed`，记录 plan 哈希和实际 native seed；种子检查不能替代每个响应的逐身份比较。

## 执行、覆盖与退出

本阶段不构建或运行 DUT，不生成 pass/fail。后续执行必须遵守以下顺序和边界：

1. 在当前 `public-9b0eeb0a5 / DefaultConfig` 上按登记配方执行受管构建，复核 11 个 RTL 文件哈希、实际 top、端口绑定、monitor 节点和 stale basis 引用；旧 native 包和旧回执全部失效。
2. 先运行模型、环境、checker 和 API 自检，再做冒烟、定向场景、随机补样和稳定全量。每个测试必须给出真实 DUT、合法输入、独立预期、持续比较、有界完成和未结义务结清。
3. 保留所有真实 FAIL、ERROR、XFAIL、XPASS、SKIP、UNCERTAIN 和未执行项。未确认产品语义可以登记有依据的诊断结论，但不能因工作流结束改写为硬件 PASS。
4. 功能覆盖保持 100% 目标，不删除分箱、不缩小交叉、不扩大豁免。原生策略目标保持 line 99%、branch 99%、toggle 90%，且最终原始行覆盖率必须严格大于 60%；两项约束同时满足，不能以 >60% 放宽 99/99/90。
5. 每次新全量使用新结果目录和原生回执，核对当前构建、显式种子、精确 nodeid、波形窗口、原始覆盖和逐场景完成账本。场景标签、覆盖 bin 命中和退出码 0 都不能代替独立比较。
6. 五项产品 OPEN 和 deferred 场景必须继续标为未证明。只有取得同基线独立合同、授权输入和对应联动证据后才能关闭；本轮 `S-OPEN-EXEC` 在执行完成前也保持 gap。

猜测性、冲突性或仅由 RTL 推导的规则在当前规格中保留为 `inferred`/`open`。后续任何修订都应同步设计规格、本验证规格、coverage 定义和测试收集；只改标签而不改观察或独立预期不得产生新的验证信用。

```yaml
kind: verification
dut: data_storage
behavior_matrix:
  - scenario: S-INGRESS-QUAL
    outcome: 00 与 11 资格采样且 11 只选中唯一 bank
    status: planned
  - scenario: S-INGRESS-QUAL
    outcome: 空拍没有新入口、保持或额外写
    status: planned
  - scenario: S-INGRESS-QUAL
    outcome: X/Z 资格与稳定性断言
    status: gap
    reason: 默认 native 二态只能核对已知驱动和建立相位；需支持 X/Z 的仿真或形式环境取得实际样本。
  - scenario: S-INGRESS-MIXED
    outcome: 01 与 10 混合输入在叶级不产生新入口或目标访问
    status: planned
  - scenario: S-INGRESS-MIXED
    outcome: 混合输入作为 MainPipe 正向发起
    status: out-of-domain
    reason: 本层只作诊断；父级发起合法性由 S-OPEN-PARENT 凭同基线合同和联动轨迹复核。
  - scenario: S-INGRESS-ADDR
    outcome: 两 bank 局部地址 0 与 4095 和扰动地址按候选映射路由
    status: planned
  - scenario: S-INGRESS-ADDR
    outcome: 同局部地址、相邻 way 和相邻局部地址相互隔离
    status: planned
  - scenario: S-HOLD-EXPIRY
    outcome: 单拍 A 呈现一周期后资格到期且无额外目标访问
    status: planned
  - scenario: S-HOLD-EXPIRY
    outcome: 副本出队确认或重试握手
    status: na
    reason: 普通接口没有该返回；到期由本层资格与目标边沿结算，父级若定义重发则由 S-OPEN-PARENT 验证。
  - scenario: S-HOLD-ALTERNATE
    outcome: 异 bank A/B 并存且只有当前 bank 发生新目标访问
    status: planned
  - scenario: S-HOLD-SAME-BANK
    outcome: 同 bank 当前 B 优先于旧副本 A
    status: planned
  - scenario: S-HOLD-SAME-BANK
    outcome: 相邻同 bank 作为合法常规服务
    status: out-of-domain
    reason: 当前只验证叶级当前优先诊断；生产合法域需由 RequestArb、MainPipe 和 Hint 合同确认。
  - scenario: S-STORAGE-COMMIT
    outcome: 四片整行提交、同地址异 bank 隔离和邻址稳定
    status: planned
  - scenario: S-STORAGE-HOLD
    outcome: 单片受抑、无自动补写且显式重发后四片一致
    status: planned
  - scenario: S-READ-WINDOW
    outcome: 合资格读在 N+1 返回对应 bank 和目标行
    status: planned
  - scenario: S-READ-WINDOW
    outcome: 叶端 ready/valid 背压与保持直到消费
    status: na
    reason: 叶端只有数据与错误且没有消费反馈；真实消费资格由 S-OPEN-PARENT 核对。
  - scenario: S-READ-EMPTY
    outcome: 有效全零读、非零读、写窗与空选择被身份区分
    status: planned
  - scenario: S-READ-HAZARD
    outcome: 阻片陈旧历史及同 bank 后继读或写按实际目标分账
    status: planned
  - scenario: S-ECC-MATH
    outcome: 候选数学对干净、单翻与双异位给出可区分分类
    status: out-of-domain
    reason: 数学自检没有 DUT 事务、目标沿或完成义务；仅验证条件公式和错误判据。
  - scenario: S-ECC-MATH
    outcome: 数学向量单独提供叶级 DUT 执行信用
    status: na
    reason: 数学向量不含 DUT 采样；真实干净读和叶级聚合分别由 S-ECC-CLEAN 与 S-ECC-LEAF-AGGREGATION 承接。
  - scenario: S-ECC-CLEAN
    outcome: 两 bank 四片干净写读返回输入载荷且聚合错误为零
    status: planned
  - scenario: S-ECC-CLEAN
    outcome: 137 位产品码字逐位金向量
    status: gap
    reason: 缺同基线独立位序、码制来源和权威向量；取得后逐片比较完整写字。
  - scenario: S-ECC-FAULT
    outcome: 有授权的选中错误、未选隔离和干净重写恢复
    status: gap
    reason: 需 ECC、宏和 MBIST 负责人提供独立位序、向量、合法注入与退出许可后再执行。
  - scenario: S-ECC-LEAF-AGGREGATION
    outcome: 固定片零、全部 137 个单位置与双异位在同窗聚合
    status: planned
  - scenario: S-MBIST-ACK
    outcome: ACK 随采样 req 建立、延展、刷新和撤回
    status: planned
  - scenario: S-MBIST-SELECT
    outcome: 八个单选命中与 0x1A、0x23 边界失配
    status: planned
  - scenario: S-MBIST-SELECT
    outcome: all 广播分发与公开按锁存 6 位编号单路选择相互独立
    status: planned
  - scenario: S-MBIST-SELECT
    outcome: 失配保留旧选择且 req=0 广播不产生 MBIST 接管
    status: planned
  - scenario: S-MBIST-WAIT
    outcome: 无选择零、等待旧字和真实新字可区分
    status: planned
  - scenario: S-MBIST-WAIT
    outcome: 控制器对真实新字的最终消费
    status: gap
    reason: 叶片没有外部消费反馈；需控制器负责人以同基线协议和联动轨迹在 S-OPEN-MBIST 结清。
  - scenario: S-MBIST-ADDRESS
    outcome: 两种模板的局部地址端点、整字覆盖和邻址隔离
    status: planned
  - scenario: S-MBIST-ADDRESS
    outcome: 完整 13 位输入、be 与模板侧窄编号线的差分诊断
    status: planned
  - scenario: S-MBIST-TAKEOVER
    outcome: 隔离读写接管、实际边沿计数和普通接口隔离
    status: planned
  - scenario: S-MBIST-TAKEOVER
    outcome: 写优先、ram_hold 抑写后保留读资格及普通入口重叠
    status: planned
  - scenario: S-MBIST-CAPTURE
    outcome: R+2 捕获相位、源字和撤 ACK 后兑现
    status: planned
  - scenario: S-MBIST-CAPTURE
    outcome: 缺目标、陈旧值与捕获前介入地址形成不同历史
    status: planned
  - scenario: S-DFT-GATE
    outcome: 八片 mcp_hold 与 cgen 四组合的门控和放行
    status: planned
  - scenario: S-DFT-GATE
    outcome: 有时钟但无访问使能时没有数据副作用
    status: planned
  - scenario: S-DFT-AUX
    outcome: 辅助源选择与访问使能共同决定目标边沿
    status: planned
  - scenario: S-DFT-AUX
    outcome: 无独立宏约束的热切换
    status: out-of-domain
    reason: 当前只允许双源已知低电平时切换；DFT 和宏负责人需按 S-OPEN-DFT 提供安全窗口。
  - scenario: S-DFT-BYPASS
    outcome: 当前行为外壳两位旁路输入到达且公开行为与 00 配对
    status: planned
  - scenario: S-DFT-BYPASS
    outcome: 实体宏旁路路径功能等价
    status: gap
    reason: 行为外壳缺实体宏路径和时序；需真实宏定义、绑定和版本证据。
  - scenario: S-RESET-CLEAR
    outcome: 异步清除待处理控制并屏蔽四个公开输出
    status: planned
  - scenario: S-RESET-CLEAR
    outcome: 复位擦除阵列或捕获寄存器历史
    status: na
    reason: 当前目标区分控制清除和存储保留；保留行为由 S-RESET-RECOVER 核对，宏擦除语义由 S-OPEN-DFT 承接。
  - scenario: S-RESET-RECOVER
    outcome: 已提交保留、未提交无副作用且复位后新访问正常结清
    status: planned
  - scenario: S-RESET-EDGE
    outcome: 可观测求值顺序下的捕获、屏蔽和非静默目标
    status: planned
  - scenario: S-RESET-EDGE
    outcome: 无法区分先后的物理同刻竞争
    status: gap
    reason: 当前只覆盖可观测的有序实例；平台和宏负责人需提供物理同刻、跨域及实际目标边沿约束。
  - scenario: S-OPEN-PARENT
    outcome: 真实 s3 发起、s5 消费、Hint、MCP2 与返回源
    status: gap
    reason: 需父级负责人提交 public-9b0eeb0a5 同版本接口合同和阵列或缓冲可区分的联动轨迹。
  - scenario: S-OPEN-ECC
    outcome: 产品 ECC 位序、合法注入、定位和系统恢复
    status: gap
    reason: 需提供同基线独立位序、权威向量、注入与退出许可、错误语义和恢复合同。
  - scenario: S-OPEN-MBIST
    outcome: 控制器合法命令、交接、掩码、窄编号线和消费
    status: gap
    reason: 需控制器负责人明确保持与撤回、普通互斥、地址高位、独立写地址、be、selectedOH 和消费条件。
  - scenario: S-OPEN-DFT
    outcome: 实体宏旁路、时钟切换和复位安全
    status: gap
    reason: 需 DFT 和宏负责人提供实体宏定义、绑定、热切换窗口、复位静默与目标约束。
  - scenario: S-OPEN-EXEC
    outcome: 当前构建、显式种子运行、实际比较和完整覆盖
    status: gap
    reason: 后续阶段须取得当前 native 构建、签名全量、逐例比较、必要波形和原生覆盖审阅。
scenarios:
  - id: S-INGRESS-QUAL
    requirement: P-INGRESS
    stimulus: MainPipe 接口角色在 clock 上升沿 N 前建立 io_en 与 io_req_valid 的单拍 00 或 11，并驱动 io_req_bits_wen、way[2:0]、set[9:0]，写时带 io_wdata_data[511:0]。每组从静默复位释放、两 bank 无保持副本且 DFT 与 MBIST 静默的前态开始，以已知旧行和互异新写值构造对照。
    expected: 11 在 N 只形成一个目标 bank 的新入口，读请求建立读标记，写请求不建立读标记；00 即使总线上保留地址和写数据也不得产生新入口、保持副本、读窗或写。禁止双 bank 接受和额外写。
    oracle: 输入事务身份、地址、方向和载荷账本独立决定应有数据与无副作用；入口资格、bank 选择和时序取当前设计规格 P-INGRESS 的 inferred 候选，只作叶级诊断。
    completion: N 前快照与沿后入口和 bank 状态对账；逐片目标事件核对 11 的唯一访问与 00 的无访问；写以后续合法读回结算，读在 N+1 稳定窗同时比较 io_rdata_data 与 io_error，并排空所有 UID。
    status: active
  - id: S-INGRESS-MIXED
    requirement: P-INGRESS
    stimulus: 在与 S-INGRESS-QUAL 隔离的干净前态分别驱动 io_en 与 io_req_valid 为 01 和 10，覆盖读写和两 bank，并保留互异合法 11 对照。每笔诊断后留出空拍。
    expected: 01 与 10 在叶级不得创建新入口、保持副本、读标记或目标访问；对应 11 对照必须真实到达目标，以排除驱动失效。混合输入不取得 MainPipe 生产可达信用。
    oracle: 预置哨兵和输入快照决定无副作用；P-INGRESS 入口规则为 inferred 叶级候选。正向发起合法性由 S-OPEN-PARENT 凭父级合同判断。
    completion: 在 N 记录两资格、地址和目标活动，在 N+1 确认无对应读窗，随后合法回读旧行与守卫，并确保所有 UID 显式拒绝或结清。
    status: active
  - id: S-INGRESS-ADDR
    requirement: P-INGRESS
    stimulus: MainPipe 接口角色用一致的单拍请求或交替 bank 请求，在两 bank 读写 way 0 与 7、set 0、1、1022、1023，并补相邻 way、相邻局部地址和 way/set 非对称中间样本。每个目标行和邻址预先写入不同四段数据。
    expected: 目标只更新或读取 set[0] 所选 bank，并按候选局部地址 {way,set[9:1]} 访问四片；同局部地址的另一 bank、相邻 way 和相邻局部地址保持互异护卫值。任何 bank 别名、地址截断或片重排都应改变观察。
    oracle: 输入侧按 bank、way、set、片序维护的账本独立给出数据；候选映射 bank=set[0]、local=512*way+floor(set/2) 来自 P-INGRESS 的 inferred 规则。
    completion: 在 N 记录完整输入，在各片真实目标沿核对 en、模式和 12 位地址，在 N+1 比较目标与护卫行；结清每笔写提交、读响应和末尾空窗。
    status: active
  - id: S-HOLD-EXPIRY
    requirement: P-HOLD
    stimulus: MainPipe 接口角色分别发单拍读和带非对称四段载荷的写 A，在 N+1 撤去 io_en 与 io_req_valid，并对换 A 所在 bank。DFT 与 MBIST 静默，初始内容已知。
    expected: N 采样后 A 的 bank 在 N+1 前保持其地址、方向和载荷呈现；N+1 若未刷新则资格到期。空拍中的旧副本不得形成额外功能目标边沿、读窗或写提交。
    oracle: 输入 A 的身份和载荷独立；一周期保持和到期规则取 P-HOLD 的 inferred 候选。读回只证明存储结果，不能单独证明无重复读。
    completion: 记录 N 后与 N+1 前后的保持字段和两 bank 四片目标事件，确认 A 到期且没有额外边沿；写以后续合法读结清，读仅结清其 N+1 窗及后继空窗。
    status: active
  - id: S-HOLD-ALTERNATE
    requirement: P-HOLD
    stimulus: MainPipe 接口角色在 N 和 N+1 连续向交替 bank 送两笔有效请求，覆盖 bank0 到 bank1 及反向，并枚举 R-R、W-R、R-W、W-W。A 与 B 使用不同局部地址、方向和四段载荷，预置护卫行。
    expected: N+1 前旧 bank 保留 A 呈现，新 bank 呈现 B；N+1 只有 B 形成新的普通目标访问，A 已形成的读窗与 B 的独立读窗都能按输入日程结清。旧副本不得在错误 bank 提交或覆盖 B。
    oracle: A 与 B 两份输入历史独立确定数据和次数；交替 bank 并存及每 bank 独立处理来自 P-HOLD 的 inferred 规则。
    completion: 在 N 与 N+1 对齐两 bank 呈现、各片真实目标沿和读写模式，随后按 UID 比较 N+1、N+2 的对应读窗或写回读，最后排空并检查无额外写。
    status: active
  - id: S-HOLD-SAME-BANK
    requirement: P-HOLD
    stimulus: 同一 bank 的 N 与 N+1 使用不同地址、方向和载荷，枚举四种 R/W 组合，并以隔空拍 A/B 作为合法对照；对两个 bank 分别运行，DFT 与 MBIST 静默。
    expected: N+1 前当前 B 的字段取代旧副本 A；若 N+1 目标沿有效，其地址、模式和载荷必须来自 B，A 不得在该沿重放。若 A 为读，其原读标签仍按候选窗到期；后继读取数据按实际目标历史诊断。
    oracle: 输入侧预先标记 A/B 身份和载荷；同 bank 当前优先来自 P-HOLD 的 inferred 候选。本场景只作叶级诊断，不确认生产可达性。
    completion: 记录 N、N+1 前呈现与沿上目标字段，逐片确认当前优先和 A 不重放；完成相应的 A/B 读窗或后续合法回读，检查邻址与末尾空窗无额外义务。
    status: active
  - id: S-STORAGE-COMMIT
    requirement: P-STORAGE
    stimulus: MainPipe 接口角色先合法预置两 bank 共用局部地址及相邻地址，再以四段互异的 512 位整行覆盖其中一行。每代载荷使用不同分片标记，DFT 与 MBIST 静默。
    expected: 只有所选 bank 四个目标片在同一局部地址被写入并更新对应 128 位段；另一 bank、相邻局部地址、邻片和非目标片保持原值。读写不得发生字截断、片重排或额外写。
    oracle: 输入侧 bank、局部地址、片序和代际载荷账本独立决定结果；128 位分段、四片映射和目标沿语义取 P-STORAGE 的 inferred 规则。
    completion: 在实际目标上升沿记录 en、写模式、12 位地址和 137 位字，对账四个提交且无额外目标；通过合资格 N+1 读将 512 位拆成四段比较，并核对所有守卫地址后结清 UID。
    status: active
  - id: S-STORAGE-HOLD
    requirement: P-STORAGE
    stimulus: 先普通写 A 建立四个已知旧段；DFT 角色在低相位仅置一片 ram_hold，MainPipe 角色提交四段都不同的 B。解除后先空拍并读回，再以新 UID 显式重发 B，轮转八个分片。
    expected: 首次 B 只更新未受抑三片；受抑片保留 A，且不得自动补写。解除后空拍保持混合行，显式重发后四片均为 B；邻址和其他 bank 不变。
    oracle: 独立输入 A、B 与目标片选择决定混合行和重发结果；ram_hold 仅抑制该次 finalRamWen 而不自动重发取 P-STORAGE 的 inferred 规则。
    completion: 在目标沿同时记录 ram_hold、时钟、en、写模式和地址，随后比较首次与重发后的 512 位读回及邻址；确认受抑片无写、解除后无隐式边沿、重发四片完整且 UID 全部结清。
    status: active
  - id: S-READ-WINDOW
    requirement: P-READ
    stimulus: 预写两 bank 的不同非零行，MainPipe 角色先做隔离读，再做交替 bank 的相邻读，最后撤入口形成空拍。N 前稳定 en、valid、wen=0 和完整 way/set，确保两笔读有可区分的 N+1 窗。
    expected: 每个合资格读在 N+1 稳定窗返回 N 时对应 bank 的四段载荷和同窗错误；异 bank 紧邻读各按自身窗口到期，不丢笔、不偏拍、不重报。末尾空选择输出为零。
    oracle: 输入写账本和读取日程独立确定每笔行与身份；N+1 选择相位取 P-READ 的 inferred 规则。不能仅由公开数据非零认定窗口正确。
    completion: 在 N 记录入口和各片读取，在 N+1 后记录读选择、512 位输出和 error；按 UID 逐笔只结清一次，核对异 bank 两个窗口，后继空窗和所有 UID 均无剩余义务。
    status: active
  - id: S-READ-EMPTY
    requirement: P-READ
    stimulus: 普通模式预置一行全零和一行非零，MainPipe 角色依次安排有效零读、非零读、写和 00 空拍，使有效零读窗与空选择窗相邻但可由输入身份区分。
    expected: 有读标记且目标为干净全零行时输出 0 与 error=0，并结清该读；无有效读选择时也必须输出 0 与 error=0，但不得生成本笔响应。写和空拍不得建立新读标记。
    oracle: 输入读日程和预写载荷独立区分有效零与空窗；候选窗和空选择清零来自 P-READ 的 inferred 规则。
    completion: 每个 N+1 稳定窗同时保存输入身份、读选择和四个公开输出；结清一次零读和一次非零读，拒绝把连续 0/0 记为额外响应，并通过合法回读结清写。
    status: active
  - id: S-READ-HAZARD
    requirement: P-READ
    stimulus: 用普通写建立 A/B 两个非零局部地址及分片历史，先做隔离 B 读；再分别用 mcp_hold 阻断单片目标沿，或让 N+1 对同 bank 发起不同地址读或写；另保留正常异 bank 读作为对照。
    expected: N+1 仍按 N 的 bank 标记选择该 bank 当前四片原始值。被阻片保留其实际旧地址值，其他片可见 B；同 bank 后继访问可使已更新的片来自新地址。不得预设整行原子快照，也不得把阻片或后继介入解释成合法完整 B。
    oracle: 输入写历史和对账目标事件确定各片可能地址；本场景只能依据真实目标历史作条件诊断，不能把受限控制当作生产合法域。读窗相位取 P-READ 的 inferred 规则。
    completion: 逐片记录 N 与 N+1 的实际目标沿、地址、模式和持续目标，在 N+1 比较原始段与同窗错误；明确区分成功读、受抑读和陈旧或被替代值，核对无误写并结清所有条件义务。
    status: active
  - id: S-ECC-MATH
    requirement: P-ECC-CODE-RULE
    stimulus: 独立数学模型中放置 128 个信息位、8 个 Hamming 校验位和一个总偶位，对全零与非对称固定向量枚举干净字、信息位单翻、Hamming 位单翻、总偶位单翻以及跨类别双异位。
    expected: 干净候选码字总偶且综合征为零；单翻后总奇，单总偶位翻转仍保持零综合征；双异位总偶且综合征非零。翻信息位改变原始载荷投影，纯校验位翻转保持载荷。
    oracle: 独立集合运算计算总偶、综合征和原始载荷投影，并加入只查总偶或只查综合征的错误判据对照。候选码制本身仍来自当前设计规格 P-ECC-CODE-RULE 的 inferred 规则，不是产品 ECC 确认。
    completion: 固定向量和错误判据逐例结清；错误算法至少在一个定向例中给出错误结果。本场景没有 DUT 事务、目标沿、UID 或硬件完成义务。
    status: out-of-domain
    reason: 数学自检位于叶级 DUT 功能域外；真实干净读由 S-ECC-CLEAN 承接，叶级错误聚合由 S-ECC-LEAF-AGGREGATION 承接，产品 ECC 由 S-OPEN-ECC 承接。
  - id: S-ECC-CLEAN
    requirement: P-ECC
    stimulus: DFT 与 MBIST 静默，MainPipe 角色以一致单拍向两 bank 写入全零行和四段互异的非零行，再按合法相位读回并执行一次干净重写。每份非零行的四段均可区分。
    expected: 每次合资格读返回该代际输入原载荷且聚合 error 为 0；干净重写后新读返回新载荷，另一 bank 和邻址不变。若独立产品位序和向量尚未确认，不得把完整 137 位写字当作已证明码字。
    oracle: 独立输入账本决定原载荷，候选数学来自 P-ECC-CODE-RULE 的 inferred 规则；完整产品码字缺少独立向量，保持 gap。
    completion: 逐片记录真实写沿、地址和 137 位字，N+1 同时比较 512 位载荷、error 和身份；结清所有写读、干净重写、另一 bank 守卫和末尾空窗，并单独保留 137 位金向量缺口。
    status: active
  - id: S-ECC-FAULT
    requirement: P-ECC
    stimulus: 取得同基线合法注入与位序后，先预置干净行，在选中片按确认地址分别提交总偶位单翻、信息位单翻和双异位，再读未选 bank、空窗及目标地址，最后以普通干净写重写并重读。
    expected: 在权威规则适用的前提下，选中读窗聚合报错，返回的原始载荷不被错误改写；未选 bank 与空窗不泄漏错误，真实干净重写后的新读恢复为该代际数据。
    oracle: 需产品码位、独立向量、允许的错误集合、合法注入和恢复合同；当前不能用候选数学或 DUT 自编码充当产品 oracle。
    completion: 取得授权后核对分片实际提交、退出接管、普通读边沿和 N+1 同窗载荷与 error；结清干净重写、邻项、空窗和上层恢复轨迹。本场景保持 deferred。
    status: deferred
    reason: 产品位序、适用向量及合法整字注入前提未确认；由 ECC、宏、MBIST 和集成负责人提供同基线证据后执行。
  - id: S-ECC-LEAF-AGGREGATION
    requirement: P-ECC
    stimulus: 在明示的叶级受控实验域中，用普通事务建立四片全零行和另一 bank 的非对称护卫行。固定一个片和地址，隔离 MBIST 依次写入全零、137 个单位置状态和一个预先选定的双异位字；每次退出接管后读护卫和目标，最后普通重写干净行。
    expected: 全部单位置及双异位样本在选中窗报告 error=1，返回的其余三段保持全零；受测段按位权投影应恰有 128 个互异 one-hot 与 9 个零，双异位样本至多两位。零对照、未选 bank、后续空窗及真实干净重写后新读的载荷和错误均精确匹配。
    oracle: 输入原始字、零基线和位序无关的 Hamming 数学关系提供条件判据；隔离 MBIST 整字写至普通读是叶级候选实验。产品位序、注入合法性和上层恢复仍由 S-OPEN-ECC 承接。
    completion: 核对每次实际 137 位目标提交、接管退出后 ACK 与方向、无额外目标、守卫与目标真实读沿、N+1 同窗 UID、载荷和 error，验证单位置全集及双异位统计，最后结清空窗和干净重写。
    status: active
  - id: S-MBIST-ACK
    requirement: P-MBIST-SELECT
    stimulus: MBIST 控制器角色在普通与 DFT 静默时，于 M 前建立 req、all、6 位 array 和必要地址、方向、be、数据。先用孤立单选读写建立前态，再分别构造请求保持、同方向刷新、方向切换、撤 req 及 0x1A/0x23 失配。
    expected: 公开 ACK 在每个采样沿反映请求资格，与编号是否命中分开；孤立有效方向在候选两周期历史内保持，未刷新则到期，重复同方向命令刷新。撤 req 后 ACK 下降，但旧分发或锁存选择可能保留，不能据此认定新目标或新数据。
    oracle: 输入采样日志独立决定 ACK 期望；请求采样、延展和撤回时间关系取 P-MBIST-SELECT 的 inferred 规则。命中对照与 req=0 广播可拒绝以命中或分发冒替 ACK。
    completion: 从最后一次请求采样到最后义务到期逐沿比较 ACK、分发和实际目标事件，结清保持、刷新与撤回；失配从干净前态证明无目标，旧选择历史单独对账且无多余 UID。
    status: active
  - id: S-MBIST-SELECT
    requirement: P-MBIST-SELECT
    stimulus: 普通与 DFT 静默，MBIST 控制器角色用隔离单选对 0x1B 至 0x22 各片同局部地址写入互异 137 位字并读回；分别在无旧选择和已捕获旧字前态驱动 0x1A、0x23，之后驱动 all=1 配合法片号、all=1 配无效片号，以及 all=1、req=0 广播。
    expected: 八个单选只到达对应片；all 广播可分发给八片，但公开 outdata 只按锁存 6 位编号选择有效片，不把八片 OR 到一起；锁存编号无效时公开零。失配或撤 ACK 后旧锁存可保留，req=0 即使触发广播也不得接管目标访问。
    oracle: 候选片号表和控制历史来自 P-MBIST-SELECT 的 inferred 规则，预置 A/B/C 原始字独立区分错片、合并 OR、错误锁存和误接管。
    completion: M 后记录完整 6 位 array、锁存编号、all、req、ACK、逐片分发以及模板侧 5/6 位编号线；在真实 RW0 上升沿判断接管，并按 R+2 或已确认旧字核对公开 137 位选择，完整结清所有目标与旧选择义务。
    status: active
  - id: S-MBIST-WAIT
    requirement: P-MBIST-SELECT
    stimulus: 控制器角色先用隔离写建立同片 A 与 B 两份不同原始字并捕获 A，再发 B 的隔离读。分别保留正常路径，以及在主时钟低相位仅对该片置 mcp_hold 阻断目标沿的诊断路径；另从复位后发边界失配命令。
    expected: 无选择时即使 ACK 高也可输出零；有旧选择且新捕获未到期时可继续显示 A。只有 B 的真实目标沿和新捕获到期才可观察到 B；受抑历史可保留 A。ACK 或非零数据本身均不等于完成。
    oracle: 预写 A 与 B 及命令日程独立；选择、捕获相位只取 P-MBIST-SELECT 与 P-MBIST-CAPTURE 的 inferred 候选，真实控制器消费仍为 gap。
    completion: 在 ACK 后的每拍记录选片、目标边沿、R 资格及 R+2 前后公开 outdata，按最迟到期的捕获义务逐项判定等待、陈旧或新字；确认受抑路径无写入和额外访问，并保留外部消费缺口。
    status: active
  - id: S-MBIST-ADDRESS
    requirement: P-MBIST-TARGET
    stimulus: 控制器角色在普通和 DFT 静默时，于 M 送隔离单选读写、完整 13 位 addr 与 addr_rd、be 和 137 位 indata。以两路相等且高位为零的局部地址 0 和 4095 起步，随后每次只变 addr_rd bit 12、独立 addr、be 或 selectedOH，并在两模板所属片保留互异邻址。
    expected: 基础序列按输入 12 位目标地址整字写和读回；差分序列记录候选目标是否只使用 addr_rd 低 12 位，以及独立 addr、bit 12、be、selectedOH 和模板侧窄编号线是否不改变访问。所有非目标地址、片和 bank 保持守卫值，产品字段语义仍为 OPEN。
    oracle: 完整输入地址、原始字和预写账本独立确定基本读写数据；低 12 位和字段裁减行为来自 P-MBIST-TARGET 的 inferred 静态候选，只作诊断。
    completion: M 前保留全部字段，分发边界记录 be、selectedOH 和 5/6 位编号线；在真实目标沿核对 12 位地址、模式、整字和实际边沿，再隔离读回目标及差分对照地址，结清全部命令、守卫和旧字。
    status: active
  - id: S-MBIST-TAKEOVER
    requirement: P-MBIST-TARGET
    stimulus: 控制器角色从已知前态分别发隔离 readen、writeen，以及同拍两使能配合所选片 ram_hold=0 或 1；另在 ACK 高时同窗提交普通 io_en=io_req_valid=1 作为诊断。普通地址和 MBIST 地址各预置不同哨兵，并保持足够相位区分相邻与隔拍目标脉冲。
    expected: ACK 有效时目标选择 MBIST 命令源。读写均合资格且真实边沿允许时，若写未被 ram_hold 抑制则进入写模式；写被抑制后剩余读资格仍可使能读。普通入口标签或副本可以形成，但不得以标签认定普通目标完成，更不得误写普通哨兵。
    oracle: P-MBIST-TARGET 的 inferred 写优先和抑写后读规则配合两源输入和预置字；逐拍目标事件作为完成对账，不能只数 ACK 或伸展周期。
    completion: 独立记录 M/N 两源输入、ACK、读写资格、ram_hold，并在每个真实目标上升沿核对模式、地址、数据和实际脉冲次数；分别结清单读、单写、写优先、抑写后读及普通重叠的无副作用。
    status: active
  - id: S-MBIST-CAPTURE
    requirement: P-MBIST-CAPTURE
    stimulus: 控制器和普通接口角色分别建立已捕获 A 后的新读 B，使用 A、B、C 三个互异 137 位字。分别构造无目标沿、R 后撤 req、捕获前真实访问切换到 C、以及 ACK 低时由普通真实读触发局部捕获；另保留已锁存片号观察公开选择。
    expected: 捕获在候选时钟沿采到发生沿前阵列原始值；无目标沿可保留旧 A，捕获前任址被 C 访问时可得到 C，ACK 撤回不妨碍已形成读资格兑现 B。公开 outdata 按锁存片号选择；普通读窗仍独立由 P-READ 结算。
    oracle: 预置 A/B/C 与逐片实际目标历史独立决定各时点阵列值；R 到 R+2 和路由只取 P-MBIST-CAPTURE 的 inferred 规则。
    completion: 对每条命令区分 M、R、实际目标沿和捕获沿，记录沿前阵列值、沿后捕获寄存器和公开 outdata；以有界期限结清成功捕获、旧值、撤 ACK 后兑现及被介入历史，不把旧值或控制器未证消费计为完成。
    status: active
  - id: S-DFT-GATE
    requirement: P-DFT-CLOCK
    stimulus: DFT 角色在主时钟低且辅助时钟为零时，逐片改变 ram_mcp_hold 与 cgen 的四种组合，保持 aux_ckbp 为未选及 ram_hold 固定。分别施加普通读写、无请求或空副本边沿，以及隔离 MBIST 功能脉冲，轮换八片。
    expected: ram_mcp_hold 屏蔽相应普通或接管功能使能，cgen 可通过测试使能放行主时钟；即使出现测试边沿，没有访问使能也不得改变数据。未受控的其他七片遵守各自资格且无串扰。
    oracle: 外部控制、输入事务和预置 A/B 字独立构成因果对照；门控优先级与测试放行来自 P-DFT-CLOCK 的 inferred 候选，不证明实体宏安全。
    completion: 在低相位建立控制，记录主时钟、门控输出、各片实际上升沿及真实 en/wmode/addr；用合法后续读区分无时钟、有时钟无使能和真实访问，结清八片及邻片无多余边沿或误写。
    status: active
  - id: S-DFT-AUX
    requirement: P-DFT-CLOCK
    stimulus: 主时钟和辅助源初始均为低时，DFT 角色逐片设置 ram_aux_ckbp，并分别施加有/无普通或 MBIST 资格、若干 mcp_hold 与 cgen 交叉以及隔离的 aux_clk 脉冲。目标行和邻片预置互异内容，其他片控制静默。
    expected: 被选分片的候选目标时钟跟随辅助源，未选片不跟随；只有目标沿且真实访问使能成立时才读写。主源静止时只应出现计划辅助边沿，受抑或无资格时不得改变数据。
    oracle: 已知双源时间戳、输入资格和 A/B 旧新数据独立；辅助选路只取 P-DFT-CLOCK 的 inferred 行为外壳规则。无宏约束的热切换不在适用域。
    completion: 以统一时间戳对齐主源、辅助源和八个分片目标时钟，在目标沿核对 en、模式和地址；通过后续合法读结清目标更新与邻片守卫，并确认观测窗内无额外目标边沿。
    status: active
  - id: S-DFT-BYPASS
    requirement: P-DFT-BYPASS
    stimulus: DFT 角色从同一已知阵列前态重放相同普通读写历史，每次只改变一个片的 ram_bypass 与 ram_bp_clken，枚举 00、01、10、11 并与 00 配对。固定 ram_hold、mcp_hold、cgen 和辅助时钟，轮转八片和行为外壳实例。
    expected: 两个输入到达对应行为外壳；在候选行为外壳中，另外三种组合与 00 具有相同的目标沿、en、提交和 N+1 读窗，邻片及其他 bank 不变。该等价性不适用于未绑定实体宏。
    oracle: 相同输入与已知地址历史给出跨配置等价关系；当前行为外壳连线是 inferred 静态事实，实体宏要求由 S-OPEN-DFT 承接。
    completion: 检查两位输入到达、真实目标事件和读回；若只能观察公开后果则保留连接证据缺口。结清八片四组合、配对对照、邻片守卫和所有 UID，并明确不计实体宏信用。
    status: active
  - id: S-RESET-CLEAR
    requirement: P-RESET
    stimulus: 系统角色拉高异步 reset，分别从空闲、N 后普通保持和读标记仍在、M 后 MBIST 未访问、以及 R 后等待捕获的历史进入。复位与主沿错开，期间普通/MBIST 请求和测试或辅助时钟保持静默，并保存复位前所有承诺。
    expected: reset 生效后在下一主沿前清除普通保持和读选择、MBIST 分发与 ACK、局部脉冲和未兑现捕获资格；稳定后 io_rdata_data、io_error、MBIST ACK 与 outdata 四个公开输出均为零。已提交阵列写不得回滚，捕获寄存器不假定清零。
    oracle: 复位前输入身份和存储账本独立；控制清除和公开屏蔽范围取 P-RESET 的 inferred 候选，实际保留以真实目标提交记录为准。
    completion: 保存 reset 时间戳、各待处理阶段和沿前状态，在下一主沿前及沿后检查公开输出和控制结果；未到目标义务标取消，已提交写或已捕获历史单列并保留，确认释放后无自动重放。
    status: active
  - id: S-RESET-RECOVER
    requirement: P-RESET
    stimulus: 用普通合法事务预置 A/B，提交 A 的新写并在 B 构造可观察抑写而未提交的动作；再建立一份已知旧 MBIST 捕获。随后在静默条件复位，释放后用新 UID 执行合资格普通首读，并重选片号执行真实新 MBIST 读。
    expected: 复位后 A 保持已提交新值，B 保持旧值；普通首笔新访问按新历史产生 N+1 响应且没有复位前义务重放。重选旧片可能暴露旧捕获，但只有新目标沿及 R+2 捕获才结清新的 MBIST 响应。
    oracle: 复位前后输入账本和可区分目标事件独立决定字；已提交保留、受抑不提交及旧捕获保留来自 P-RESET 的 inferred 候选。
    completion: 区分真实提交、受抑和取消事件，复位释放后逐笔比较普通 N+1 与 MBIST R+2 新结果、公开复用和空窗；证明新读不一忘再放旧响应，且无额外写或捕获。
    status: active
  - id: S-RESET-EDGE
    requirement: P-RESET
    stimulus: 以相同 A/B 历史形成待捕获结果，系统角色在 R+2 之前或与 R+2 同一时间戳驱动 reset，与静默复位配对；另在 reset 高期间保留稳定普通资格或受控辅助脉冲并记录驱动和求值顺序。目标地址与旧值已知。
    expected: 若实际采样点仍含旧捕获资格，则按该沿前阵列值条件性捕获；若先采到清资格，则不产生该捕获。空选择稳定后屏蔽旧字。非静默历史仍以真实有效目标沿决定写入，仿真相位不得升格为产品复位约束。
    oracle: 输入 A/B 与真实目标账本决定数据与副作用；条件式判断取自 P-RESET 的 inferred 候选和实际采样观察，不把这组探针视作合法生产域。
    completion: 记录 reset、主沿和辅助沿时间戳，核对采样时旧资格、目标时钟/en、捕获寄存器沿前后和公开输出；无法确认先后的物理同刻历史保留 gap，不据单次模拟顺序划定硬件语义。
    status: active
  - id: S-OPEN-PARENT
    requirement: OPEN-PARENT-CONTRACT
    stimulus: 待父级负责人提供同基线 RequestArb、MainPipe、Slice 和独立接口合同后，在父级环境驱动同 bank 冲突、Hint 例外、交替与空拍，并让阵列数据与 held 或 release buffer 数据可区分。
    expected: 按同基线合同确定 s3 发起、MCP2 调度、s5 何时有资格以及返回来自阵列还是缓冲。只有真实有资格且选中阵列的消费才关联本层 N+1 窗。
    oracle: 尚缺同基线生产者、调度和消费者独立合同；历史参考与当前 RTL 不能关闭该要求。
    completion: 同步记录 s3 输入、任务身份、MCP2、真实目标、N+1 叶窗、s5 valid、返回源和消费沿，逐任务核对恰好一次发起与消费并检查禁止副作用。合同和轨迹到齐前保持 deferred。
    status: deferred
    reason: 父级负责人需提交 public-9b0eeb0a5 同版本接口合同和可区分阵列或缓冲的联动轨迹。
  - id: S-OPEN-ECC
    requirement: OPEN-ECC-CONTRACT
    stimulus: 待 ECC、宏、MBIST 与集成负责人确认位序和合法注入后，在正确目标提交干净、单翻和双翻码字，退出接管后普通读，并执行干净重写及系统恢复历史。
    expected: 按权威向量核对码字、原始字、同窗聚合 error 和未选隔离；错误类别、定位、修正或恢复结果由上层独立合同定义，不能仅由聚合 error 推断。
    oracle: 需同基线准确位映射、独立向量、合法注入与退出许可、可报告错误集合及系统恢复合同。候选数学只提供条件前提。
    completion: 对齐注入实沿、目标提交、普通读 N+1、干净重写后新读和上层处置轨迹，逐层结清身份、期限、载荷与错误，并检查未选片和 bank 无泄漏。资料未到保持 deferred。
    status: deferred
    reason: ECC、宏、MBIST 和集成负责人需提供独立位序、权威向量、注入权限、错误分类和恢复合同。
  - id: S-OPEN-MBIST
    requirement: OPEN-MBIST-CONTRACT
    stimulus: 待控制器负责人提供合法命令、保持/撤回、普通互斥和模式交接合同后，联合运行边界地址、广播、req=0、失配、读写重叠、ram_hold 和换片历史；构造两路不同 13 位地址和旧、新原始字。
    expected: 在权威协议下判定 13 位地址 bit 12、addr 与 addr_rd 关系、be、selectedOH、模板侧 5/6 位编号线、all 与 req 组合、8 位锁存选择和外部消费时序。ACK、分发、目标提交和消费不得互相替代。
    oracle: 需控制器独立协议、片号与掩码定义、同基线命令轨迹和消费条件；当前叶片候选只作诊断。
    completion: 同轮记录命令采样、ACK、6 位锁存和窄编号线、分发、真实目标 12 位地址及沿、137 位 R+2 捕获、公开路由和控制器采样消费，逐任务结清资格、提交、选择、恰好一次消费及普通隔离。合同未到保持 deferred。
    status: deferred
    reason: 控制器负责人需提供同基线协议与联动证据，明确合法命令、字段语义、接管退出和外部消费。
  - id: S-OPEN-DFT
    requirement: OPEN-DFT-MACRO
    stimulus: 待 DFT 和宏负责人提供匹配基线的实体宏定义、绑定、时钟模式、热切换窗口和复位静默约束后，在已确认安全域比较 ram_bypass、ram_bp_clken、cgen、辅助源、ram_hold、复位与邻片。
    expected: 按实体宏规格判断允许边沿、旁路选择、使能、读写数据、时钟切换和禁止副作用；行为外壳等价不能代替宏语义。
    oracle: 需目标宏资料、固定绑定、平台时序和安全窗口的独立证据，当前行为模型只作受限对照。
    completion: 在实体宏边界同轮捕捉控制、宏时钟、使能、数据、复位前后和邻片影响，按允许窗口结清真实访问及禁止边沿。合同或实体绑定未到保持 deferred。
    status: deferred
    reason: DFT 与宏负责人需提供 public-9b0eeb0a5 实体宏定义、集成绑定、切换与复位约束及实际边界证据。
  - id: S-OPEN-EXEC
    requirement: OPEN-EXECUTION
    stimulus: 后续授权阶段按当前登记配方构建 public-9b0eeb0a5 DefaultConfig 的 DataStorage，以当前事务 API 执行全部 active 场景、定向区分性对照、显式种子随机补样和稳定全量，并保留旧失败和反例。
    expected: 用各场景适用且来源明确的独立判据和完成账本判断真实结果；保留所有 FAIL、ERROR、XFAIL、XPASS、SKIP、UNCERTAIN、未运行项和 OPEN。功能覆盖目标保持 100%，原生 99/99/90 与原始行严格大于 60% 同时保留。
    oracle: 依赖当前同轮构建、签名运行、精确 nodeid、波形窗口、输入账本和适用合同；本阶段规划文档和旧基线回执都不是执行 oracle。
    completion: 验证负责人取得当前构建回执、显式种子签名全量、逐例比较、必要波形、功能覆盖与原生覆盖审阅，逐要求对账完性和残余，分别给出验证报告与硬件验收结论。执行完成前保持 deferred。
    status: deferred
    reason: 后续阶段需产生当前受管构建、稳定全量、实际比较、覆盖和证据审查；旧收据与旧包不得复用。
```
