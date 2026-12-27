
# sink_a 设计规格

## 本轮绑定、输入盘点与变更对应

本规格只绑定本轮启动输入。`UTProject(action="inspect")` 与 `UTProject(action="scaffold")` 返回 `dut: sink_a`、`top: SinkA`、工程 `ut_project`、活动入口 `tests` 和生成规格路径，未发现独立的 `ut_documents`。因此本轮 `document_mode` 为 `derive`，RTL 观察只能形成候选结构合同，不能充当独立正确性证明。

| 项目 | 本轮核对结果 |
| --- | --- |
| 基线与版本 | [baseline.json](../../../manifest/sink_a.json) 绑定 `dut: l2/sink_a`、`top: SinkA`、`config: DefaultConfig`、香山公开主线 commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`；历史 `prior_task` 为 `task-000107`，历史结论为 `INCOMPLETE`。 |
| RTL 实例与参数 | [SinkA.sv](../../../manifest/sink_a.json) 只声明模块 `SinkA`，无 `parameter`、`localparam` 覆盖或生成参数输入。当前 RTL 共 73 个物理行，SHA-256 为 `b4d9ee111bf8d66491c1674862bb42d6ce94aa426f27d351caf20ccbc9ee0226`，与 [input_inventory.json](../../../manifest/sink_a.json) 记录一致。 |
| 工具生成标记 | RTL 第 1 行标记由 CIRCT `firtool-1.162.0-param` 生成。该标记只确定生成来源，不提供接口语义或独立定时合同。 |
| 端口规模 | 当前模块共 39 个端口：21 入、18 出。A 入口 12 个输入和 1 个 ready 输出，prefetch 入口 8 个输入和 1 个 ready 输出，task 出口 1 个 ready 输入、1 个 valid 输出和 15 个载荷输出。 |
| 工程与构建入口 | [workspace.json](../../../workspace.json) 登记 `environment: env/__init__.py`、`tests: [tests]`、唯一根 fixture `conftest.py` 和两份规格路径。[ucagent-ut.yaml](../../../manifest/sink_a.json) 的生产构建配方选择 `source_file: inputs/rtl/SinkA.sv`、`top: SinkA`，无附加 filelist、宏、include 或参数，`timing: false`。本阶段未构建或执行 DUT。 |
| 独立输入缺口 | [input_inventory.json](../../../manifest/sink_a.json) 的 `documents` 为空，工作区没有规范、协议、微架构说明或设计主规格输入。按 `derive` 规则，功能合同只能保持 `inferred` 或 `open`；本轮自写文档不能升格为 `confirmed` 来源。 |

### 节点对应与真实变更

[历史设计规格](../../../manifest/sink_a.json) 是只读参考，不是本轮运行证据。历史文档记录 `public-292ba8ef6`、70 行 RTL、37 个端口（20 入、17 出）和 `firtool-1.149.0`。与本轮实际 RTL 逐端口核对后，登记如下对应关系：

| 节点或对象 | 本轮对应与真实变化 |
| --- | --- |
| `SinkA` 组合叶块 | top 名称和 37 个原有端口的名称、方向、位宽及角色保持不变；本轮 `inputs/rtl/SinkA.sv` 的模块声明与连续赋值覆盖同一 A、prefetch、task 三接口。 |
| 新增 A 字段 | 新增输入 `io_a_bits_echo_isKeyword[0:0]`，位于当前 RTL 第 14 行；本轮 A 载荷输入由历史 11 个增至 12 个。 |
| 新增 task 字段 | 新增输出 `io_task_bits_isKeyword[0:0]`，位于当前 RTL 第 32 行；本轮 task 载荷输出由历史 14 个增至 15 个。 |
| 新字段方程 | 当前 RTL 第 57 行定义 `io_task_bits_isKeyword = io_a_valid & io_a_bits_echo_isKeyword`；A 被选时透传该位，prefetch 被选或无 A valid 时该输出为 0。是否保留、哪些合法输入可置 1 及消费者的含义均未独立确认。 |
| 主要表达式行号 | 历史端口后的连续赋值块从旧规格记录的 42 行起，当前从 44 行起；task 字段映射为 47 至 71 行。差异来自新增 1 个输入端、1 个输出端和对应赋值，以及生成器版本和排版变化。 |
| 参数与状态 | 历史与本轮均无参数覆盖、时钟、复位、存储或响应端口。没有证据支持时钟沿、复位生效沿、跨窗缓存或本地完成状态。 |

上述对应只证明当前生成物的接口和组合表达式关系。变化说明不构成历史结论延续，也不证明原有 37 个端口在本轮基线已经通过动态验证。

## DUT 责任、观察点与边界

`SinkA` 位于两个请求入口与下游 task 入口之间，是一块无状态组合叶块。它根据当前窗口的输入 valid、ready 和载荷，回传两路入口 ready，并选择 A 或 prefetch 的当前载荷映射至 task。一次叶级 `io_task_valid && io_task_ready` 窗口表示 task 出口即时交付；它不证明 `RequestBuffer` 入端之后的分配、合并、直通、重复判定、仲裁、响应或完成。

| 接口角色或责任层 | 本层责任 | 不负责或需外层承接 |
| --- | --- | --- |
| A 生产者 | 按真实协议规则驱动 `io_a_valid` 与原始字段，接收 `io_a_ready`；合法编码、撤回、替换、已开始 burst 的保持规则需独立合同。 | 上游请求生成、并发可达性、公平性和等待上界不由 SinkA 决定。 |
| prefetch 生产者 | 驱动 `io_prefetchReq_valid` 与原始字段，接收 `io_prefetchReq_ready`；背压期间保持、撤回、替换及字段合法性尚未确认。 | prefetch 发起语义、服务保证和可接受的并发现象不由当前 RTL 定义。 |
| SinkA | 在当前二态稳定输入下产生两路 ready、task valid 和 15 个载荷字段；暴露选择、等待、空窗及新 `isKeyword` 位。 | 无时钟、复位、本地状态、A 数据、字节掩码或 burst 拍号，不能独立证明多拍完整性和系统活性。 |
| RequestBuffer 入端及父级 | 提供 `io_task_ready` 并接收 `io_task_valid`/载荷；本叶观察止于该接口握手。 | 后续缓存处置、地址重构、`RequestArb` 派发、响应和最终完成需父级合同及逐请求证据。 |

### 端口清单

方向均相对 SinkA。端口形状来自当前 RTL 第 2 至 41 行；形状只说明可驱动和可观察位宽，不确认字段合法编码。

| 接口 | 输入到 SinkA | 输出自 SinkA |
| --- | --- | --- |
| A `io_a_` | `valid:1`，`bits_opcode:4`，`bits_param:3`，`bits_size:3`，`bits_source:8`，`bits_address:48`，`bits_user_reqSource:5`，`bits_user_alias:2`，`bits_user_vaddr:44`，`bits_user_needHint:1`，`bits_echo_isKeyword:1`，`bits_corrupt:1` | `ready:1` |
| prefetch `io_prefetchReq_` | `valid:1`，`bits_tag:32`，`bits_set:10`，`bits_vaddr:44`，`bits_needT:1`，`bits_source:8`，`bits_pfSource:5`，`bits_cdpPfDepth:2` | `ready:1` |
| task `io_task_` | `ready:1` | `valid:1`，`bits_set:10`，`bits_tag:30`，`bits_off:6`，`bits_alias:2`，`bits_vaddr:44`，`bits_isKeyword:1`，`bits_opcode:4`，`bits_param:3`，`bits_size:3`，`bits_sourceId:8`，`bits_corrupt:1`，`bits_fromL2pft:1`，`bits_needHint:1`，`bits_cdpPfDepth:2`，`bits_reqSource:5` |

### 当前 RTL 推导的控制关系

以下控制表是当前实现的结构观察，不是已确认的协议要求。A 入口接受条件名义上为 `io_a_valid && io_a_ready`，prefetch 接受为 `io_prefetchReq_valid && io_prefetchReq_ready`，task 交付为 `io_task_valid && io_task_ready`。在没有独立输入合同前，不能把当前方程或 ready 行为反写成上游义务。

| `a_valid` | `pf_valid` | `task_ready` | `task_valid` | `a_ready` | `pf_ready` | 同窗结构结果 |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 0 | 0 | 0 | 0 | 0 | 三路均无握手 |
| 0 | 0 | 1 | 0 | 1 | 1 | 两入口 ready 高，但三路均无握手 |
| 0 | 1 | 0 | 1 | 0 | 0 | task 候选有效，三路均无握手 |
| 0 | 1 | 1 | 1 | 1 | 1 | prefetch 与 task 各握手一次 |
| 1 | 0 | 0 | 1 | 0 | 0 | A 候选等待，三路均无握手 |
| 1 | 0 | 1 | 1 | 1 | 0 | A 与 task 各握手一次 |
| 1 | 1 | 0 | 1 | 0 | 0 | A 为候选，三路均无握手 |
| 1 | 1 | 1 | 1 | 1 | 0 | A 与 task 各握手一次，prefetch 零握手 |

当两个 valid 均为 1 时当前实现选 A。当 `io_task_ready=0` 时 task valid 可为 1，但三路握手均为零；prefetch 等待期间 A 到来可改变组合候选。两路 valid 均为 0 时 task valid 为 0，物理 task 载荷不表示有效事务。

### 当前 RTL 推导的 task 字段映射

表中入口列省略各自的 `io_*_bits_` 前缀。当前选择条件为 A 分支 `io_a_valid=1`，prefetch 分支 `io_a_valid=0 && io_prefetchReq_valid=1`。两路无 valid 时部分 task 引脚仍呈现 prefetch 分支的组合值，task valid 为 0，禁止把这些位当作已交付请求。下表可用于后续结构对照的输出追溯，但独立字段语义、合法编码和缺失位的消费者需求保持 OPEN。

| `io_task_bits_` 字段 | 选中 A | 选中 prefetch |
| --- | --- | --- |
| `set[9:0]` | `address[17:8]` | `{tag[1:0], set[9:2]}` |
| `tag[29:0]` | `address[47:18]` | `tag[31:2]` |
| `off[5:0]` | `address[5:0]` | `6'h0` |
| `alias[1:0]` | `user_alias` | `2'h0` |
| `vaddr[43:0]` | `user_vaddr` | `vaddr` |
| `isKeyword` | `echo_isKeyword` | `1'b0` |
| `opcode[3:0]` | `opcode` | `4'h5` |
| `param[2:0]` | `param` | `{2'h0, needT}` |
| `size[2:0]` | `size` | `3'h6` |
| `sourceId[7:0]` | `source` | `source` |
| `corrupt` | `corrupt` | `1'b0` |
| `fromL2pft` | `1'b0` | `pfSource` 为 `5'h8` 或 `5'h9` 时为 1，其余二态编码为 0 |
| `needHint` | `user_needHint` | `1'b0` |
| `cdpPfDepth[1:0]` | `2'h0` | `cdpPfDepth` |
| `reqSource[4:0]` | `user_reqSource` | `pfSource` 原 5 位 |

## 主要风险、观察缺口与残余责任

| 编号或风险 | 影响与观察边界 | 当前处置与关闭条件 |
| --- | --- | --- |
| `OPEN-A-ADDR-01` | A 的 `address[7:6]` 未进入 task 的 tag、set 或 off；叶端无法观察这两位是否被保留或由消费者重构。 | 需 A 生产者和地址消费者提供合法地址布局、对齐或别名约束及父级消费证据。若消费必须区分，须在实际承接路径观察；叶端相同输出不能证明地址完整。 |
| `OPEN-PF-SET-01` | prefetch `set[1:0]` 未进入 task 地址字段；tag 低两位进入 task set 高两位。 | 需 prefetch 生产者、消费者说明 tag/set 布局和低位合法域，并核对真实索引或重构结果。缺证据时不得把截位视为正确。 |
| `OPEN-PROTOCOL-01` | A 撤回、替换、已接受首拍后的 burst、双 valid 的生产可达性、prefetch 背压保持与撤换、公平性和等待上界均无独立合同。 | 由接口与生产者负责人提供当前基线协议和可达性；已有 A 突发和多拍完整性由具备数据、mask、拍号及状态观察的父级承接。 |
| `OPEN-SEMANTICS-01` | opcode、param、size、用户字段、`isKeyword`、`fromL2pft` 分类、`pfSource`、needT、深度和地址布局的业务解释未确认。 | 设计、接口与消费方提供独立编码表和字段消费合同后，才可将结构映射转为语义判据。 |
| `OPEN-FOURSTATE-01` | X/Z 的许可、传播、屏蔽、收敛和有效采样规则未确认；二态 Verilator 结果不能覆盖四态。 | 接口负责人确认四态合同，并由可保留 X/Z 的执行或性质工具在明确相位下检查。 |
| `OPEN-CONSUMER-01` | task 握手之后的 RequestBuffer、RequestArb 和响应义务不在叶端端口内。 | 父级提供各消费路径、服务界限和终态合同，按入端握手身份追踪并核销全部义务。 |
| `OPEN-VALIDATION-01` | 本轮仅完成输入盘点和候选规格；尚无当前基线的受管构建、冒烟、定向、全量、覆盖或签名运行证据。 | 后续阶段按登记配方构建真实 DUT，执行可区分场景并保留实际 nodeid、seed、日志、波形与同轮覆盖；本阶段不得写入 PASS。 |

### 反向检查与合法输入域

从端口反查已发现两类必须保留的缺口。第一，A 的 48 位地址和 prefetch 的 32 位 tag 加 10 位 set 在映射时丢失了上述低位，叶端没有替代观察路径。第二，task 输出只包含元数据，不能证明 A 的数据、字节掩码、多拍顺序或系统完成。即使后续按当前结构方程得到一致结果，这些范围仍不得写成硬件通过。

真实生产者是否允许双 valid、prefetch 在背压中如何保持或撤换、`pfSource=8/9` 等编码是否合法以及下游是否保证 ready，均没有当前独立输入。因此通常的端口压力序列只能记作结构激励；生产可达性、合法单拍或 burst 和等待上界必须等合同确认后单列。若合同明确某类端口组合不可达，应记录依据与影响，而不是从覆盖统计中直接删除。

## 覆盖目标与退出约定

- 冻结目标来自 [COVERAGE-POLICY.json](../../../manifest/sink_a.json) 与 [ucagent-ut.yaml](../../../manifest/sink_a.json)：原生覆盖最低目标为 **line 99%、branch 99%、toggle 90%**；最终原始行覆盖率还必须严格大于 **60%**，后者是额外下限，不能替代或放宽 99/99/90。每个正权重功能覆盖组、点和交叉默认 **100%**，本轮没有已确认的合同例外。
- 覆盖只记录当前 RTL、当前受管构建和当前执行节点的实际观测。不会删除分箱、缩小交叉、降低目标、扩大排除或以 DUT actual 生成预期。行、分支、toggle 和功能零点按需求缺口、用例缺口、观察缺口或有独立依据的不适用逐项处置。
- 强制硬件验收义务包括：关键要求取得当前有效独立依据；当前基线的构建、冒烟、定向、稳定全量均由受管工具产生；所有必验 active 场景使用合法激励、独立 oracle、实际比较和完成义务；真实 FAIL、ERROR、XFAIL、XPASS、SKIP 和 UNCERTAIN 均按原结果保留并归因；覆盖达到上述目标且无阻塞性残余。
- 报告交付可以包含真实 FAIL 或 INCOMPLETE，并如实列出已测、未测、OPEN、残余和下一动作。报告交付不以工作流结束或文件齐全冒充硬件通过。只要独立合同缺失、必验场景未执行、失败未归因到已接受状态或覆盖目标未达成，整体结论必须保持 INCOMPLETE，相关 OPEN 不能自动变成 PASS。

## 结构化设计要求

```yaml
kind: design
dut: sink_a
behavior_groups:
  - id: BG-A-ACCEPT
    behavior: "A 入口握手、接受计数以及未接受请求的撤回和替换边界"
    source: "inputs/rtl/SinkA.sv#L44-L46; pending-independent-protocol-contract"
    responsibility: "SinkA 暴露 io_a_valid/io_a_ready；真实 A 生产者合同及接受后的系统义务由上游和父级承接"
    requirements: [SA-A-ACCEPT-01, SA-A-WITHDRAW-01]
  - id: BG-ARBITRATE
    behavior: "A 与 prefetch 两路 valid 的选择、ready 回传和即时 task 交接"
    source: "inputs/rtl/SinkA.sv#L44-L52"
    responsibility: "SinkA 形成当前组合控制；两路生产者的并发可达性和下游服务保证不由本叶决定"
    requirements: [SA-ARBITRATE-01]
  - id: BG-COMB
    behavior: "无时钟无存储条件下的等待、源切换、空窗和即时组合呈现"
    source: "inputs/rtl/SinkA.sv#L2-L71"
    responsibility: "SinkA 只定义当前稳定输入到当前输出的组合关系；历史保持、复位和跨窗状态承接在外层"
    requirements: [SA-COMB-01]
  - id: BG-A-MAP
    behavior: "A 选路时的 task 元数据字段映射及 A 地址缺位边界"
    source: "inputs/rtl/SinkA.sv#L47-L71"
    responsibility: "SinkA 形成 15 个 task 字段；A 生产者与地址消费者确认 address[7:6] 的合法性和消费需求"
    requirements: [SA-A-MAP-01, OPEN-A-ADDR-01]
  - id: BG-PF-MAP
    behavior: "prefetch 选路时的 task 元数据字段映射及 prefetch set 缺位边界"
    source: "inputs/rtl/SinkA.sv#L47-L71"
    responsibility: "SinkA 形成 15 个 task 字段；prefetch 生产者与地址消费者确认 tag/set 布局和 set[1:0] 消费需求"
    requirements: [SA-PF-MAP-01, OPEN-PF-SET-01]
  - id: BG-PROTOCOL
    behavior: "合法输入域、并发可达性、等待历史、公平性及已开始 A burst 的责任分担"
    source: "pending-independent-protocol-contract"
    responsibility: "接口与生产者确认生产合同；具备数据和 burst 状态的父级承接多拍完整性与进展"
    requirements: [OPEN-PROTOCOL-01]
  - id: BG-SEMANTICS
    behavior: "自定义编码、常量、标志、来源分类和地址字段的业务语义"
    source: "pending-independent-interface-contract"
    responsibility: "设计和接口负责人提供独立编码及消费规范，SinkA 保持结构映射与语义缺口分离"
    requirements: [OPEN-SEMANTICS-01]
  - id: BG-FOURSTATE
    behavior: "X/Z 输入的许可、传播、屏蔽、收敛和采样规则"
    source: "pending-independent-fourstate-contract"
    responsibility: "接口负责人约定四态规则，验证侧使用能保留四态的工具和明确采样相位"
    requirements: [OPEN-FOURSTATE-01]
  - id: BG-CONSUMER
    behavior: "RequestBuffer 入端握手后的处置、派发、响应和最终完成"
    source: "pending-parent-consumer-contract"
    responsibility: "SinkA 只观察到 RequestBuffer.io_in 的即时握手；父级负责人承接其余路径和终态"
    requirements: [OPEN-CONSUMER-01]
requirements:
  - id: SA-A-ACCEPT-01
    statement: "A 接受只在独立合同确认的稳定采样点上按 io_a_valid 与 io_a_ready 的协议握手计数；当前只能从 RTL 提出这一候选规则"
    precondition: "A 请求满足尚未提供的合法编码、并发、撤回和保持合同"
    observation: "同一稳定窗口的 io_a_valid、io_a_ready、A 原始载荷和 task 握手；不得用 task actual 反推 A 身份"
    timing: "当窗组合稳定后观察；有效采样相位和接受后的突发义务待独立合同确认"
    source: "inputs/rtl/SinkA.sv#L44-L46"
    basis: open
    next_action: "提供当前基线的本地独立接口或 TileLink A 合同，确认 valid/ready 采样、合法编码、撤回和接受后义务"
  - id: SA-A-WITHDRAW-01
    statement: "未接受 A 请求能否在后续窗口撤回或由新请求替换尚未确认；当前 RTL 本身不保存请求状态"
    precondition: "A ready 为低且上游提出高级别请求，合法后续行为由生产者合同决定"
    observation: "跨窗口的 A valid、ready、载荷身份、接受计数及同窗 task 事件"
    timing: "撤回或替换窗口与首次可接受窗口的边界待合同确认"
    source: "inputs/rtl/SinkA.sv#L44-L46"
    basis: open
    next_action: "由 A 生产者与协议负责人确认背压期间的保持、撤回、替换和已开始 burst 规则"
  - id: SA-ARBITRATE-01
    statement: "当前 RTL 中 A ready 等于 task ready，prefetch ready 等于 task ready 且 A valid 为低，task valid 为两路 valid 的或，双 valid 时选择 A"
    precondition: "三组控制输入在已知二态窗口稳定且组合输出已收敛；生产可达性待 OPEN-PROTOCOL-01 确认"
    observation: "同一快照的 io_a、io_prefetchReq、io_task 六个控制信号、三路握手和当前 task 选路"
    timing: "当窗组合响应；task ready 为低时三路零握手，task ready 为高且双 valid 时只接受 A"
    source: "inputs/rtl/SinkA.sv#L44-L46"
    basis: inferred
    next_action: "取得独立优先与即时交接合同，并在真实父级中确认双 valid 和等待历史可达性"
  - id: SA-COMB-01
    statement: "当前叶块没有时钟、复位、存储或跨窗口状态，已知二态输出由当前输入组合决定"
    precondition: "当前输入稳定且组合结果已收敛"
    observation: "两路等待、空窗、相同当前输入在不同前史后的控制与有效 task 载荷"
    timing: "无寄存周期；背压等待与源切换边界由外层合同补充"
    source: "inputs/rtl/SinkA.sv#L2-L71"
    basis: inferred
    next_action: "提供当前基线的叶端时序和父级状态边界，确认复位、等待保持和撤销由哪一层承担"
  - id: SA-A-MAP-01
    statement: "A 被选时 task 的 15 个字段按本规格 A 映射列形成，包含 address 切片、直通字段、isKeyword 透传以及 fromL2pft 和 cdpPfDepth 清零"
    precondition: "A valid 为高且输入在已知二态稳定窗口；字段合法性和消费者语义待独立合同确认"
    observation: "A 输入全部字段与有效 task 的 15 个字段，包含新增 io_a_bits_echo_isKeyword 和 io_task_bits_isKeyword"
    timing: "当窗组合呈现；只有 task 握手才计为即时交付"
    source: "inputs/rtl/SinkA.sv#L47-L71"
    basis: inferred
    next_action: "取得独立 A 元数据到 task 字段合同，确认 isKeyword、地址切片、常量编码和消费者解释"
  - id: SA-PF-MAP-01
    statement: "A valid 为低且 prefetch 被选时 task 的 15 个字段按本规格 prefetch 映射列形成，包含 tag/set 拼接、常量、needT 展宽、isKeyword 清零和 pfSource 分类"
    precondition: "A valid 为低、prefetch valid 为高且输入已知稳定；合法编码和消费者语义待独立合同确认"
    observation: "prefetch 输入全部字段与有效 task 的 15 个字段，区分 pfSource 为 8、9 和相邻编码的结构输出"
    timing: "当窗组合呈现；只有 task 握手才计为即时交付"
    source: "inputs/rtl/SinkA.sv#L47-L71"
    basis: inferred
    next_action: "取得独立 prefetch 到 task 字段合同，确认 tag/set、needT、fromL2pft、isKeyword 清零和常量语义"
  - id: OPEN-A-ADDR-01
    statement: "A 的 address[7:6] 未进入当前 task 地址字段，其合法值及消费者是否需要区分仍未知"
    precondition: "A 被选且 address 来自未来确认的合法域"
    observation: "A 的 48 位 address、task 的 tag/set/off 及父级消费者读取或重构结果；当前叶端不输出缺失两位"
    timing: "叶端当窗可核对切片，完整地址正确性需随交付追踪到消费者"
    source: "inputs/rtl/SinkA.sv#L47-L52"
    basis: open
    next_action: "由 A 生产者和地址消费者提供对齐、别名或重构合同，并核对锁定父级数据流"
  - id: OPEN-PF-SET-01
    statement: "prefetch set[1:0] 未进入当前 task 地址字段，其合法值及消费者是否需要区分仍未知"
    precondition: "prefetch 被选且 tag/set 来自未来确认的合法编码"
    observation: "prefetch 的 32 位 tag、10 位 set、task 的 tag/set/off 及父级消费者索引或重构结果"
    timing: "叶端当窗可核对拼接，索引与地址正确性需随有效交付追踪到消费者"
    source: "inputs/rtl/SinkA.sv#L47-L52"
    basis: open
    next_action: "由 prefetch 生产者和地址消费者提供 tag/set 布局、低位约束及父级消费证据"
  - id: OPEN-PROTOCOL-01
    statement: "合法输入域、双 valid 生产可达性、prefetch 背压规则、公平性、等待上界以及已接受 A burst 的多拍责任分担尚未确认"
    precondition: "真实生产者生成请求，可能经历并发、等待、撤回、替换或首拍已接受的 burst"
    observation: "当前叶端握手和字段，以及父级生产者历史、数据、mask、拍序、服务和进展"
    timing: "从提出请求到接受并按协议规定的消息终态逐窗追踪；等待上界尚未定义"
    source: "inputs/rtl/SinkA.sv#L44-L71"
    basis: open
    next_action: "接口和生产者提供当前基线协议、并发可达性、prefetch 等待规则和服务假设；父级补充有状态 burst 观察"
  - id: OPEN-SEMANTICS-01
    statement: "opcode、param、size、用户字段、isKeyword、fromL2pft、pfSource、needT、深度和地址布局的业务语义与合法编码尚未确认"
    precondition: "合法 A 或 prefetch 请求产生有效 task，编码域由当前基线生产者和消费者合同确定"
    observation: "有效 task 的各字段、对应入口字段及独立合同定义的消费结果"
    timing: "结构映射可在当前组合窗口核对，消费语义按父级交付与处理时序确认"
    source: "inputs/rtl/SinkA.sv#L47-L71"
    basis: open
    next_action: "由设计和接口负责人提供独立编码、常量、分类、isKeyword 和字段消费规范"
  - id: OPEN-FOURSTATE-01
    statement: "X/Z 在入口和输出上的许可、传播、屏蔽、收敛与比较规则尚未确认"
    precondition: "接口出现未知值或高阻，是否允许及允许范围由独立四态合同确定"
    observation: "保留四态的入口、task 控制与载荷，并记录收敛和采样相位"
    timing: "允许出现窗口和有效采样条件待确认；二态结构结果不覆盖此项"
    source: "inputs/rtl/SinkA.sv#L44-L71"
    basis: open
    next_action: "接口负责人提供四态规则，随后以支持四态的执行或性质证据检查"
  - id: OPEN-CONSUMER-01
    statement: "task 握手之后 RequestBuffer 的分配、合并、直通、重复判定、RequestArb 派发、响应和最终完成尚未确认"
    precondition: "当前基线 task 与 RequestBuffer.io_in 完成握手，后续路径由父级许可和请求类别决定"
    observation: "叶级 task 即时握手，以及父级 RequestBuffer、RequestArb、响应和完成状态"
    timing: "叶级交付止于当前窗口；后续事件顺序、上界和终态由父级合同定义"
    source: "inputs/rtl/SinkA.sv#L25-L41"
    basis: open
    next_action: "父级负责人提供各消费路径、服务界限和终态合同，按入端握手身份追踪至完成"
checkpoints:
  - id: CK-A-ACCEPT
    requirement: SA-A-ACCEPT-01
    stimulus: "独立合同确认后，构造合法 A 单拍、空窗、背压和恢复窗口，并覆盖相应 valid/ready 组合"
    observation: "稳定窗口中冻结 A 原始字段、io_a_valid、io_a_ready、prefetch 控制及 task 握手"
    comparison: "依据独立协议合同按窗计算预期 A 接受，核对身份和计数；缺少合同前不得建立 confirmed 判定"
  - id: CK-A-WITHDRAW
    requirement: SA-A-WITHDRAW-01
    stimulus: "合同确认后构造未接受请求的保持、撤回和替换历史，并覆盖已开始 burst 的适用边界"
    observation: "逐窗记录 A 身份、载荷、valid、ready、接受和 task 即时交付"
    comparison: "按独立协议核对未接受身份零接受、替换身份只在自身握手窗接受以及接受后义务"
  - id: CK-ARBITRATE
    requirement: SA-ARBITRATE-01
    stimulus: "遍历 A valid、prefetch valid、task ready 的八种二态组合，两入口使用可区分载荷"
    observation: "同窗保存六个控制信号、三个握手和当前有效 task 候选"
    comparison: "与正文八格结构表比较；核对双 valid 时 A 优先、task ready 为低时三路零握手及零额外握手"
  - id: CK-COMB
    requirement: SA-COMB-01
    stimulus: "在等待、空窗、源切换和相同当前输入但不同已接受前史下构造稳定窗口"
    observation: "逐窗比较两路控制、task valid 和有效 task 全字段，并用末尾空窗检查额外事件"
    comparison: "按当前输入到当前输出的候选组合关系比较，检查无状态差异和空窗零事务含义"
  - id: CK-A-MAP
    requirement: SA-A-MAP-01
    stimulus: "A valid 为高时覆盖地址片段、全部直通字段、isKeyword 的 0/1、常量位和混合样本，并搭配 task ready 高低"
    observation: "采集 A 原始字段和同窗有效 task 的 15 个字段，记录有效等待与 task 握手交付"
    comparison: "按正文 A 映射列逐字段对照预登记输入；独立编码和 address[7:6] 消费另归 OPEN 项"
  - id: CK-PF-MAP
    requirement: SA-PF-MAP-01
    stimulus: "A valid 为低时覆盖 tag/set 片段、直通字段、needT、深度边界以及 pfSource 为 7、8、9、10 等分类样本"
    observation: "采集 prefetch 原始字段和同窗有效 task 的 15 个字段，核对 isKeyword 为 0 和 task 握手"
    comparison: "按正文 prefetch 映射列逐字段对照预登记输入；独立编码和 set[1:0] 消费另归 OPEN 项"
  - id: CK-OPEN-A-ADDR
    requirement: OPEN-A-ADDR-01
    stimulus: "待 A 生产者和地址消费者确认 address[7:6] 合法域、对齐和重构规则后构造判别样本"
    observation: "比较原 48 位 address、叶端 task 地址字段和父级消费者可见结果"
    comparison: "按独立地址合同判断是否必须保留或重构缺失位；叶端相同输出不关闭该项"
  - id: CK-OPEN-PF-SET
    requirement: OPEN-PF-SET-01
    stimulus: "待 prefetch 生产者和消费者确认 tag/set 布局及 set[1:0] 合法域后构造判别样本"
    observation: "比较 prefetch tag/set、task tag/set/off 和父级索引或地址消费结果"
    comparison: "按独立布局和消费合同判定缺失位的实际影响；当前叶端结构拼接不能关闭该项"
  - id: CK-OPEN-PROTOCOL
    requirement: OPEN-PROTOCOL-01
    stimulus: "从真实生产者构造合同确认的并发、等待、撤回、替换和已开始 burst 历史"
    observation: "联合观察当前叶握手与父级数据、mask、拍序、服务及终态"
    comparison: "依据独立协议、可达性和父级合同核对合法历史、不得交织、拍序及有界进展"
  - id: CK-OPEN-SEMANTICS
    requirement: OPEN-SEMANTICS-01
    stimulus: "取得独立编码和语义表后，为正例、常量位、isKeyword、来源分类和地址字段构造合法样本"
    observation: "逐窗关联入口字段、有效 task 字段及消费者实际解释结果"
    comparison: "按独立编码和消费合同逐字段比较；仅结构一致不满足语义检查"
  - id: CK-OPEN-FOURSTATE
    requirement: OPEN-FOURSTATE-01
    stimulus: "在四态合同允许时，用能保留 X/Z 的工具和合法驱动施加样本"
    observation: "记录四态输入、task 控制与载荷、收敛过程及采样相位"
    comparison: "按独立四态规则检查传播、屏蔽、有效性和采样；二态运行不能提供该项证据"
  - id: CK-OPEN-CONSUMER
    requirement: OPEN-CONSUMER-01
    stimulus: "由父级在 RequestBuffer.io_in 接受请求并按独立消费者合同覆盖各处置路径"
    observation: "从叶级 task 握手继续追踪 RequestBuffer、RequestArb、响应和最终状态"
    comparison: "按父级合同逐身份核对路径、顺序和有界终态，检查丢失、重复或额外响应"
```

## 功能规格复核记录

- 核对范围：当前 `inputs/rtl/SinkA.sv` 全部 73 行、39 个端口、`input_inventory.json`（`derive` 且无独立文档）、只读 `previous_project` 设计规格，以及本规格全部 9 个 `behavior_groups`、12 条 `requirements` 和 12 个 `checkpoints`。
- 逐行映射处置：3.4.1 的输入盘点 `documents` 为空，没有可审阅的原始文档物理行；按 `guide_doc/ut_stages.md` 不补造行映射，改为核对当前 RTL、设计依据、分组、要求和检查点。
- 一致性结论：每条 requirement 均归入一个 behavior group 并有一一对应的 checkpoint；每个 checkpoint 对同一行为写明前提、合法刺激、同窗观察、独立比较规则及必要完成义务。新增 `io_a_bits_echo_isKeyword` 到 `io_task_bits_isKeyword` 的节点已覆盖，A `address[7:6]` 与 prefetch `set[1:0]` 的观察缺位未被静默关闭。
- 实际修正：将 `OPEN-SEMANTICS-01.source` 从 `inputs/rtl/SinkA.sv#L58-L71` 修正为 `#L47-L71`，使来源覆盖该要求实际提及的 set/tag/off、`isKeyword`、常量及来源分类映射；未发现其他分组、要求或检查点的语义错链。
- 待确认项：`SA-A-ACCEPT-01`、`SA-A-WITHDRAW-01` 与六个 `OPEN-*` 仍缺独立协议、合法域、地址布局、四态或父级消费依据，继续保留 `open`/`inferred`，不把 RTL 或本轮自写规格升格为 `confirmed`。本轮未运行 DUT，构建、动态验证和覆盖结论仍为未执行。

## 本阶段结论

本轮设计规格已完成行为分组、功能定义、检查点方案与来源复核。所有结构化条目基于当前 RTL 结构观察形成候选要求；因输入文档为空，没有 `confirmed` 功能要求，所有动态验证、构建和覆盖结论均为未执行。后续阶段应使用当前 39 端口、15 个 task 字段和新增 `isKeyword` 节点建立新构建与运行证据。
