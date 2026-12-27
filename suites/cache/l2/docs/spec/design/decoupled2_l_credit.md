
# decoupled2_l_credit 设计规格

## 本次范围与版本

本次验证对象是香山公开主线 `public-9b0eeb0a5`、`DefaultConfig` 下的 `l2/decoupled2_l_credit`，实际 RTL 顶层为 `Decoupled2LCredit`。版本与输入绑定来自启动时提供的 `baseline.json`：

| 项目 | 已核对值 | 依据与结论 |
| --- | --- | --- |
| DUT | `l2/decoupled2_l_credit` | `baseline.json`；本工程 DUT 名登记为 `decoupled2_l_credit` |
| RTL top | `Decoupled2LCredit` | `baseline.json` 与当前 RTL 声明一致 |
| 基线 | 香山公开主线 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，`DefaultConfig` | `baseline.json` |
| RTL 输入 | `inputs/rtl/Decoupled2LCredit.sv` | 只读输入；实际 SHA-256 为 `02df95b4b20db5bf9457998b26f9e1f173bc87c4279ae7ef5f6430c3c57522c9`，与 `baseline.json` 一致 |
| 生成形式 | CIRCT firtool `1.162.0-param`，188 个物理行 | 当前 RTL 文件头与只读文件盘点 |
| 参数与宏 | 顶层没有模块参数；本轮未提供额外 RTL 宏、include 或 filelist 依赖 | 当前 RTL 与 `ut_project/results/input_inventory.json` |
| 构建配方 | 后续阶段由受管构建确认并记录；当前阶段不创建或沿用原生包 | 本阶段范围约定 |

当前 RTL 有 38 个端口：34 个输入和 4 个输出。请求侧由 `io_in_valid`、`io_in_ready` 和 29 个具名 `io_in_bits_*` 字段组成；29 个字段按固定顺序拼接为 162 位 `io_out_flit[161:0]`。控制侧还包含 2 位 `io_state_state`、单比特信用流入 `io_out_lcrdv`、时钟与高有效异步复位；发送侧输出 `io_out_flitpend`、`io_out_flitv` 和 162 位 flit。内部 `lcreditPool` 为 4 位，表示范围为 0 到 15；该表示上界不是已经确认的协议信用额度。

## 来源权威与依据状态

`UTProject(action="inspect")` 生成并由 `UTProject(action="scaffold")` 保留的 `ut_project/results/input_inventory.json` 记录了当前工程映射：工程 `ut_project`、testbench `decoupled2_l_credit`、环境入口 `env/__init__.py`、测试根 `tests`、设计规格与验证规格路径，以及唯一活动 RTL 文件及其 SHA-256。`document_mode` 为 `derive`，没有启动时提供的独立协议、微架构或接口文档。

| 来源 | 可确认内容 | 不能确认内容 |
| --- | --- | --- |
| `baseline.json` | 当前 DUT、top、commit、配置、RTL 指纹、历史任务标识和 `prior_verdict: INCOMPLETE`。这些是本次版本身份事实。 | 信用算法、字段语义、状态可达性、时序协议或当前运行结论。 |
| `COVERAGE-POLICY.json` | 原生目标 line 99、branch 99、toggle 90；功能覆盖对每个正权重 group、point、cross 默认要求 100%；必须保留场景和缺口复核。 | 任一功能行为的正确性，或对协议合法输入域的确认。 |
| `inputs/rtl/Decoupled2LCredit.sv` | 当前实现的结构事实：38 个端口、方向与位宽、组合表达式、寄存器写者、固定 29 字段打包顺序和复位连线。 | 独立正确性。由 RTL 反推的行为只能作为 `inferred` 候选，不能作为协议 oracle。 |
| `previous_project/` | 只读历史交付参考；关键文件 SHA-256 与 `baseline.json.prior_files` 一致。 | 当前基线的构建、运行或覆盖信用；也不能充当独立协议依据。 |
| 独立协议与集成资料 | 当前未提供。 | 字段语义与精度、合法状态轨迹、信用额度与授还许可、空 flit 规则、父级接线、消费者采样及系统复位边界继续保持 `open`。 |

本规格严格区分三类信息：

- **confirmed**：仅指启动输入直接确认的版本身份与覆盖门槛；`baseline.json` 和 `COVERAGE-POLICY.json` 不确认任何 DUT 行为要求。
- **inferred**：从当前 188 行生成 RTL 的结构与写者关系推导出的候选行为，供后续 characterization、检查点设计和差异定位使用，不是独立正确性证明。
- **open**：缺少独立合同而无法确认的合法输入域、字段语义、父级责任、系统复位和当前执行证据；每项保留关闭条件与承接方。

历史工程与当前基线的已核实差异如下。历史工程没有携带旧 RTL 原件，因此当前只能完成身份、规格记载和生成形态的对照，不能声称已经完成字节级 RTL diff。

| 项目 | 历史参考 | 当前输入 | 处置 |
| --- | --- | --- | --- |
| 香山提交与配置 | `public-292ba8ef6`，`DefaultConfig` | `public-9b0eeb0a5`，`DefaultConfig` | 基线变化；所有旧构建、旧收据和旧包均不得作为当前证据 |
| RTL 指纹 | 历史设计规格记载 `62208083fbfc90e7c861ad2fc1fe58415276a49ed150031092812d42a6e5c1ba` | 当前为 `02df95b4b20db5bf9457998b26f9e1f173bc87c4279ae7ef5f6430c3c57522c9` | RTL 输入已变化，后续必须基于新指纹重新构建与执行 |
| 生成器与规模 | firtool `1.149.0-param`，186 个物理行 | firtool `1.162.0-param`，188 个物理行 | 存在生成形式差异；具体功能差异须在实现阶段以新旧节点对照确认 |
| 历史结论 | 33 个已执行测试为 PASS，其中 12 个功能用例、21 个自检用例；整体 verdict 为 `INCOMPLETE` | 当前尚无执行结果 | 保留历史 `INCOMPLETE` 及全部 OPEN，不把历史 PASS 迁移为当前通过 |
| 历史覆盖 | 历史摘要的原生 line 96.49% 等数据绑定到生成的 `decoupled2_l_credit_top.sv`（57 个可计行），不是当前 188 行原始 RTL | 当前尚未采集 | 当前验收另行要求原始 RTL 行覆盖率严格大于 60%，历史 wrapper 覆盖不能代替 |

历史交付摘要列出的未确认要求为 `P-READY`、`P-POOL`、`P-FLIT`、`P-RESET` 与四个 `OPEN-*`，并排除了 `SC-OPEN-PROTOCOL`、`SC-OPEN-PARENT`、`SC-OPEN-RESET`、`SC-OPEN-EXEC` 和静态候选 `S-RESET-RAW-01`。当前规格原样保留这些未完成状态；后续只有在取得独立依据并完成实际比较后才能关闭。

## 接口、位宽与字段映射

以下端口表覆盖当前模块声明的全部 38 个端口。方向、宽度和位段是对当前生成 RTL 的结构观察，不是独立接口合同。

| 端口 | 方向 | 宽度 | 当前 RTL 位置 | 叶端作用与外部责任 |
| --- | --- | ---: | --- | --- |
| `clock` | 输入 | 1 | L47 | 仅上升沿触发寄存器更新；未声明最小周期或占空比合同 |
| `reset` | 输入 | 1 | L48 | 高有效异步复位；复位合同仍为 `OPEN-RESET-01` |
| `io_in_valid` | 输入 | 1 | L50 | 上游请求有效；在 `io_in_ready` 为高时表示普通请求交接资格 |
| `io_in_ready` | 输出 | 1 | L49, L93, L183 | 由旧余额和实时状态组合产生；上游实际采样及保持义务待确认 |
| `io_state_state` | 输入 | 2 | L84 | 父级状态编码；本层按编码参与准入、信用入账和空 flit 选择，可达轨迹待确认 |
| `io_out_lcrdv` | 输入 | 1 | L83 | 单比特信用流入；信用来源、单位、额度和授还许可待确认 |
| `io_out_flitpend` | 输出 | 1 | L80, L94, L110, L184 | 异步复位清零；每个非复位上升沿后置 1 并保持到复位；具体协议含义待确认 |
| `io_out_flitv` | 输出 | 1 | L81, L95, L111, L185 | 发送事件的寄存有效输出；没有下游 ready 或确认端口 |
| `io_out_flit` | 输出 | 162 | L82, L96, L186 | 普通请求或空 flit 的寄存载荷；无异步复位直接赋值 |

29 个 `io_in_bits_*` 字段全部为输入。RTL 在 L118-L146 从高位到低位拼接，物理位段如下：

| 输入字段 | 宽度 | RTL 输入行 | `io_out_flit` 位段 | 拼接行 |
| --- | ---: | ---: | --- | ---: |
| `io_in_bits_qos` | 4 | L51 | `[3:0]` | L146 |
| `io_in_bits_tgtID` | 11 | L52 | `[14:4]` | L145 |
| `io_in_bits_srcID` | 11 | L53 | `[25:15]` | L144 |
| `io_in_bits_txnID` | 12 | L54 | `[37:26]` | L143 |
| `io_in_bits_returnNID` | 11 | L55 | `[48:38]` | L142 |
| `io_in_bits_stashNIDValid` | 1 | L56 | `[49]` | L141 |
| `io_in_bits_returnTxnID` | 12 | L57 | `[61:50]` | L140 |
| `io_in_bits_opcode` | 7 | L58 | `[68:62]` | L139 |
| `io_in_bits_size` | 3 | L59 | `[71:69]` | L138 |
| `io_in_bits_addr` | 48 | L60 | `[119:72]` | L137 |
| `io_in_bits_ns` | 1 | L61 | `[120]` | L136 |
| `io_in_bits_likelyshared` | 1 | L62 | `[121]` | L135 |
| `io_in_bits_allowRetry` | 1 | L63 | `[122]` | L134 |
| `io_in_bits_order` | 2 | L64 | `[124:123]` | L133 |
| `io_in_bits_pCrdType` | 4 | L65 | `[128:125]` | L132 |
| `io_in_bits_memAttr_allocate` | 1 | L66 | `[132]` | L128 |
| `io_in_bits_memAttr_cacheable` | 1 | L67 | `[131]` | L129 |
| `io_in_bits_memAttr_device` | 1 | L68 | `[130]` | L130 |
| `io_in_bits_memAttr_ewa` | 1 | L69 | `[129]` | L131 |
| `io_in_bits_snpAttr` | 1 | L70 | `[133]` | L127 |
| `io_in_bits_lpIDWithPadding` | 8 | L71 | `[141:134]` | L126 |
| `io_in_bits_snoopMe` | 1 | L72 | `[142]` | L125 |
| `io_in_bits_expCompAck` | 1 | L73 | `[143]` | L124 |
| `io_in_bits_tagOp` | 2 | L74 | `[145:144]` | L123 |
| `io_in_bits_traceTag` | 1 | L75 | `[146]` | L122 |
| `io_in_bits_mpam_perfMonGroup` | 1 | L76 | `[157]` | L119 |
| `io_in_bits_mpam_partID` | 9 | L77 | `[156:148]` | L120 |
| `io_in_bits_mpam_mpamNS` | 1 | L78 | `[147]` | L121 |
| `io_in_bits_rsvdc` | 4 | L79 | `[161:158]` | L118 |

位宽合计为 162。该表只确认当前 RTL 的物理映射；字段语义宽度、地址单位与对齐、ID 别名、填充和保留位规则均无独立依据。

## 时钟、复位与同沿语义

后续描述把沿前旧 `lcreditPool` 记为 `P`，把沿前 `io_state_state` 记为 `S`，把沿前 `io_in_valid` 记为 `V`，把 `io_out_lcrdv` 记为 `L`。RTL 内部组合线 `flitv`（L91-L92）是**沿前发送选择器**；输出 `io_out_flitv` 是它在上升沿后的寄存结果（L95、L111、L185），两者不能混作同一时点信号。

沿前组合关系由 L88-L93 给出：

- `io_in_ready = (P != 0) && (S == 2 || S == 3)`。
- 内部发送选择器 `flitv = (P != 0) && (S == 3 || (S == 2 && V))`。
- 因而 `S=3` 且 `P!=0` 时，无论 `V` 为何都产生一次发送：`V=1` 为普通请求，`V=0` 为零载荷空 flit。
- `S=3` 且 `V=0` 时 `io_in_ready` 仍为 1，但没有普通请求握手；该沿的发送类别是空 flit。
- `S=2` 且 `V=0` 时不发送；`S=0` 或 `S=1` 时，无论 `P` 和 `V` 为何都不开放入口且不发送。
- 首份信用只更新旧余额，不在同一沿旁路形成 `P!=0`。因此 `P=0`、`S in {2,3}`、`V=1`、`L=1` 时，沿前 ready 仍为 0，请求不被接受；该沿后可形成一份信用。

非复位上升沿的状态更新由 L104-L112 和 L115-L147 给出：

| 沿前条件 | 沿后 `lcreditPool` | 沿后 `io_out_flitv` | 沿后 `io_out_flit` | 沿后 `io_out_flitpend` |
| --- | --- | --- | --- | --- |
| `L=1` 且 `S!=0` 且 `flitv=0` | `(P+1) mod 16` | 0 | 保持旧值 | 1 |
| `L=1` 且 `S!=0` 且 `flitv=1` | 保持 `P`，净变化为 0 | 1 | 按普通/空 flit 更新 | 1 |
| 非上述流入条件且 `flitv=1` | `P-1`，不会从 0 下溢 | 1 | 按普通/空 flit 更新 | 1 |
| 其余非复位沿 | 保持 `P` | 0 | 保持旧值 | 1 |

其中：

- 当沿前 `flitv=1` 且 `V=1` 时，沿后 `io_out_flit` 是上表 29 字段的固定打包结果；即使所有字段均为 0，也仍是普通请求，不由载荷数值判定为空 flit。
- 当沿前 `flitv=1` 且 `V=0` 时，只可能发生在 `S=3` 且 `P!=0`，沿后载荷为 162 位全零。
- 当沿前 `flitv=0` 时，沿后 `io_out_flitv=0`，`io_out_flit` 保持上一个被写入的原始值。
- `io_out_flitpend` 不是每次发送的脉冲或应答：复位释放后的每个非复位上升沿后都置 1，并在后续无复位沿继续保持 1。
- `S=0` 只屏蔽入口/发送并忽略 `L`，不会清除既有 `lcreditPool`；若此前已有余额，切换到 `S=2` 或 `S=3` 后余额重新参与准入。
- `S=1` 屏蔽入口/发送但允许 `L=1` 累计余额；余额按 4 位回绕。`P=15` 且再次只收一份时沿后为 0，这仅是端口诊断事实，协议是否允许待确认。

高有效异步复位由 L97-L113 给出：

- 两上升沿之间断言 `reset` 并传播稳定后，`lcreditPool`、`io_out_flitpend` 和 `io_out_flitv` 清零；`io_in_ready` 与内部 `flitv` 随零余额组合变为 0。
- `out_flit_r` 只在 `always @(posedge clock)` 块中写入，没有直接复位赋值；因此在无时钟沿的稳定复位窗中，已有 `io_out_flit` 原始值保持。
- 复位保持为高时，后续上升沿执行复位分支，`io_out_lcrdv`、状态、`valid` 和字段均不登记。
- 复位在两个上升沿之间释放时，控制寄存器不会立即改变。首个非复位上升沿因旧 `P=0` 而不发送，但会将 `io_out_flitpend` 置 1；若 `S!=0` 且 `L=1`，该沿也可把余额从 0 增为 1。随后允许沿才可能产生普通或空 flit。
- 复位与上升沿同刻、上电未知态和四态传播不由二值稳定窗推断，保持 `OPEN-RESET-01`。尤其载荷过程没有 `reset` 门控，同刻调度下的原始载荷行为必须由独立复位合同和四态观察裁定。

## 责任边界

本 DUT 是一个叶级信用与发送选择块。它消费上游提出的普通请求、父级给出的两位状态和信用流入，维护本地 4 位信用计数，并产生发送有效、发送提示与 162 位载荷。它不导出远端目标 ready、目标接受、响应、取消、错误、flush 或 replay 通道，因此不能单独证明端到端事务完成、字段协议语义或跨复位在途事务归宿。

| 行为族 | 本层责任与可观察边界 | 合法输入前提与外部承接 |
| --- | --- | --- |
| `G-READY` | 根据沿前旧信用余额和当前状态组合决定 `io_in_ready`；普通请求在非复位上升沿前 `io_in_valid && io_in_ready` 时视为接受，并在该沿后观察发送登记。 | 上游负责未接受请求的保持与真实编码；父级负责合法状态轨迹。当前没有独立协议资料，生产保持和状态许可保持 `OPEN-PROTOCOL-01` / `OPEN-PARENT-01`。 |
| `G-POOL` | 根据当前沿的信用流入、状态、入口请求和发送事件更新本地 4 位信用余额；发送消费与符合条件的同时流入按候选规则抵消。 | 协议层负责信用单位、总额度、授还资格、并发许可和编码可达性；父级及对端负责真实授还与同步。4 位回绕只可作为端口诊断。 |
| `G-FLIT` | 普通接受沿登记完整 162 位载荷并保持输入顺序；状态 3、有旧信用时，按 `valid` 选择普通请求或全零空 flit；无发送时保持原载荷；`flitpend` 在每个非复位沿后置 1。 | 远端采样、有效门控、字段语义、空 flit 解释、`flitpend` 含义及消费精度由协议和消费者承担，当前保持 `OPEN-PARENT-01`。 |
| `G-RESET` | 两上升沿之间断言高有效异步复位并等待传播稳定后，观察本地控制与信用清零；释放后的首沿、首信用和新请求恢复分别检查。 | 上电未知态、复位与时钟同刻、无效载荷屏蔽、系统释放及跨复位在途信用同步由复位与集成合同承担，当前保持 `OPEN-RESET-01`。 |

上下游责任如下：

- 上游请求生产者提供 `io_in_valid` 和 29 个字段；是否必须在 ready 前保持、何时允许撤回、字段合法组合和身份唯一性均为 `OPEN-PROTOCOL-01`。
- 父级状态/信用端提供 `io_state_state` 和 `io_out_lcrdv`；状态编码及可达轨迹、信用产生、额度、授还时机和同拍许可均为 `OPEN-PROTOCOL-01` / `OPEN-PARENT-01`。
- 本层只负责组合准入、本地 4 位信用表示、同沿发送登记、固定字段打包和本地异步控制清零。
- 下游消费者接收 `io_out_flitpend`、`io_out_flitv`、`io_out_flit`；本层没有下游 backpressure 输入。远端接受、字段切片、响应、超时、取消、重试、跨复位在途归宿和有限进展由父级及对端承接，保持 `OPEN-PARENT-01`。

## 合法输入域与候选行为

当前没有任何启动时提供且独立于 RTL 的协议文档，因此下列叶级行为均为 `inferred`，仅用于约束后续 characterization 和设施实现，不构成独立正确性证明。版本身份来自 `baseline.json`，覆盖门槛来自 `COVERAGE-POLICY.json`；这些文件不确认信用算法或字段协议。

验证侧可控制的二值稳定窗仅采用以下最小环境假设，不把它冒充协议合法性：

- `clock` 上升沿可识别，所有被采样的输入在沿前稳定；纯异步复位窗在时钟沿之间断言和释放。
- `reset`、`io_in_valid`、`io_out_lcrdv`、`io_state_state` 和有效请求字段均为已知二值；普通请求字段全部已知。
- 控制状态和信用前史由测试侧显式记录，不从 DUT 输出反推 expected。端口压力组合可作诊断，但若没有协议依据，不标为合法生产场景。

候选行为如下：

- 状态 0 和 1 不开放普通入口；状态 2 和 3 只有在旧信用余额非零时才将 `io_in_ready` 置高。首份信用到达的同一沿不能旁路形成旧信用。
- 普通请求在非复位上升沿前完成 valid/ready 握手后，于同一上升沿登记发送；没有入口请求且状态为 3、旧信用非零时，候选产生零载荷空 flit。
- 当状态非零且 `io_out_lcrdv` 有效时，若本沿没有发送则信用加一；若有发送则不发生净变化。其余发送沿扣减一份信用。状态 0 不接收信用，状态 1 可累计信用但屏蔽入口。4 位余额可能回绕，不能据此推断协议额度。
- 普通发送按固定字段顺序打包全部 29 个字段；空 flit 为零载荷；无发送时 `io_out_flitv` 落低且已有原始载荷保持不变。
- `io_out_flitpend` 在每个非复位上升沿后为 1，并保持到下一次复位；它不随 `io_out_flitv` 逐拍清零。
- 高有效异步复位将信用余额、`io_out_flitpend` 和 `io_out_flitv` 清零；原始载荷寄存器没有直接复位赋值。释放后的首个非复位沿不发送，置位 `io_out_flitpend`，且可在状态非零时接收首份信用。

以下缺口不能从 RTL 自动确认：

- `OPEN-PROTOCOL-01`：缺少版本化 TXREQ 字段语义与宽度/单位、状态编码及可达轨迹、信用总额度、授还资格、同拍并发规则、producer 保持/撤回规则、空 flit 协议含义和 `flitpend` 语义。
- `OPEN-PARENT-01`：缺少当前实例的父级赋值与切片、真实消费者采样、目标接受、响应消费、有限进展和跨复位在途终态。
- `OPEN-RESET-01`：缺少系统复位断言/释放合同、上电与同沿四态语义、无效载荷消费者屏蔽和跨复位信用同步。
- `OPEN-EXEC-01`：当前阶段尚未完成本基线的受管构建、冒烟、定向、稳定全量和同轮证据审查。

## 观察精度与未证明义务

下表把独立语义、RTL 写者/读者和实际导出端口逐项对照。物理端口可见只说明该位能被读取，不说明消费者需要该位或协议含义正确。

| ID | 字段或行为 | 内部语义宽度 | 实际观察端口 | 消费者需要与当前判断 | 关闭条件 | 承接方与影响 |
| --- | --- | --- | --- | --- | --- | --- |
| `OBS-READY` | 入口准入 | 由 4 位 `lcreditPool` 是否非零与 2 位状态组合 | `io_in_ready` 1 位；沿前配合 `io_in_valid` 判定接受 | 上游真实保持/撤回与采样沿未确认；当前仅能观察布尔准入 | 独立 producer 合同与父级状态轨迹 | 上游、父级；不能单凭 ready 声称请求已接受 |
| `OBS-POOL` | 本地信用余额 | 4 位，0 到 15，模 16 | 无直接端口；仅能通过 `io_in_ready`、发送次数和有限排空间接观察 | 单拍只能观察余额是否非零；状态 0/1 时余额被屏蔽，精确值与回绕不可直接读出 | 协议额度/授还合同加可区分输入历史；必要时仅作端口诊断 | 协议、父级；不能把表示上界当协议额度 |
| `OBS-FLITV` | 本地发送事件 | 内部沿前 `flitv` 1 位，寄存为 `io_out_flitv` | `io_out_flitv` 1 位，沿后观察 | 无下游 ready/确认；仅证明本层登记，不证明远端接受 | 父级/消费者采样合同和远端接受证据 | 父级、对端；端到端完成仍 OPEN |
| `OBS-FLITPEND` | 发送提示状态 | 1 位寄存，复位清零，每非复位沿置 1 并保持 | `io_out_flitpend` 1 位 | 协议含义未知；不能当作逐 flit 脉冲、计数或确认 | 独立接口条款说明其语义和采样条件 | 协议、父级；当前只可 characterization |
| `OBS-FLIT` | 162 位发送载荷 | 29 个输入字段的固定物理拼接 | `io_out_flit[161:0]` 全部可见 | 物理位保持可全量比较；字段语义、有效窗与消费者消费精度未确认 | 字段表、真实消费者切片/重拼接/采样证据和反例 | 协议、父级；全位可见不等于语义正确 |
| `OBS-FIELD-ID` | `tgtID`11、`srcID`11、`txnID`12、`returnNID`11、`returnTxnID`12、`stashNIDValid`1 | 当前仅知物理宽度 | 全部在 `io_out_flit` 固定位段 | ID 唯一性、别名、路由、返回身份和 stash 关系未知 | 协议字段合同与父级连接 | 协议、父级；不能以 `txnID` 代替测试侧独立 UID |
| `OBS-FIELD-ADDR` | `addr[47:0]` | 当前仅知物理 48 位 | `io_out_flit[119:72]` | 地址单位、对齐、高位用途和消费者实际截取未知 | 协议地址合同与消费者解包证据 | 协议、父级；不能推断系统地址精度 |
| `OBS-FIELD-PROTO` | `qos`4、`opcode`7、`size`3、`order`2、`pCrdType`4、`tagOp`2 | 当前仅知物理宽度 | 固定位段 `[3:0]`、`[68:62]`、`[71:69]`、`[124:123]`、`[128:125]`、`[145:144]` | 合法枚举、组合约束和保留编码未知 | 协议字段表及错误编码对照 | 协议；不能把任意端口压力当合法激励 |
| `OBS-FIELD-FLAGS` | `ns`、`likelyshared`、`allowRetry`、四个 `memAttr_*`、`snpAttr`、`snoopMe`、`expCompAck`、`traceTag` | 各为当前物理 1 位 | 固定位段 `[120]`、`[121]`、`[122]`、`[129:133]`、`[142]`、`[143]`、`[146]` | 属性含义、互斥和消费者用途未知 | 协议字段合同与真实消费者证据 | 协议、父级；不能从位名推断协议正确性 |
| `OBS-FIELD-MPAM` | `mpam_perfMonGroup`1、`mpam_partID`9、`mpam_mpamNS`1 | 当前仅知物理宽度 | `[157]`、`[156:148]`、`[147]` | 分组/分区编码与消费者精度未知 | MPAM 字段合同与消费证据 | 协议、父级；叶端全位保留不代表系统使用 |
| `OBS-FIELD-RSVD` | `lpIDWithPadding`8、`rsvdc`4 | 当前仅知物理宽度 | `[141:134]`、`[161:158]` | 填充值、保留位合法性和消费者要求未知 | 协议保留位合同 | 协议、父级；不能按现有端口宽度关闭语义缺口 |
| `OBS-RESET-RAW` | 无效窗原始载荷 | `out_flit_r` 162 位，无异步复位 | `io_out_flit[161:0]` | 稳定复位窗保持可诊断；上电值、同沿行为和消费者屏蔽未知 | 系统复位合同、四态观察与消费者门控 | 复位、集成；不能把二值保持当系统有效载荷证明 |
| `OBS-SYSTEM` | 目标接受、响应、取消、重试、flush、进展 | 叶端无对应端口或内部状态 | 无 | 本层没有合法观察路径 | 父级/对端集成合同和系统级观察 | 父级、对端；不能声明端到端完成 |
| `OBS-POWER-EDGE` | 上电与复位同刻 | 2 位状态/4 位余额/控制寄存器可异步清零；载荷无直接复位 | 二值仿真端口不能完整表示四态与调度竞争 | 当前缺少四态设施和同刻合同 | 四态环境、独立复位合同与波形证据 | 复位、集成；`OPEN-RESET-01` 保持未证明 |

## 主要风险

1. **缺少独立 oracle。** 若模型直接复刻当前 RTL，只能得到 characterization；必须把输入历史、身份账本和验证设施自检的独立部分，与依赖协议的候选规则分开，不能以 DUT 自证。
2. **生成基线已变化。** 新 commit、RTL 指纹、生成器版本和物理行数均与历史不同，旧包、旧签名、旧 nodeid 结论和旧覆盖均无当前信用。
3. **信用边界与并发。** 4 位余额、状态 0/1/2/3、同沿流入与发送、最后一份信用、上界 15 的回绕及状态切换是高风险边界；缺少协议额度时只能保留诊断性质。
4. **载荷与字段精度。** 29 个字段到 162 位的位段、顺序、保留位、ID 语义和地址单位均需后续逐项核对；消费者若只取部分位，叶端可见性不等于系统消费已证明。
5. **复位与无效载荷。** 异步复位不直接清除载荷，复位同刻、上电未知和无效窗屏蔽均未确认；不能用二值稳定窗推断四态行为。
6. **`flitpend` 语义误读。** 当前 RTL 只将其作为复位清零、非复位沿置一并保持的状态位；在协议合同确认前不能解释为逐拍有效、完成确认或信用计数。
7. **覆盖统计对象错误。** 历史摘要把 96.49% 行覆盖绑定到 57 行 wrapper；当前明确要求原始 188 行 RTL 的行覆盖率严格大于 60%，必须由同轮原生覆盖工具核对精确 source。
8. **未确认与失败状态被误报。** 历史结论已是 `INCOMPLETE`；当前必须保留真实 FAIL、ERROR、XFAIL、SKIP、UNCERTAIN、未确认项与 OPEN，不能以工作流完成替代硬件通过。

## 覆盖目标与验收约定

本阶段只完成输入准备与范围约定，不产生任何构建、仿真或覆盖信用。后续执行与最终结论遵守以下固定门槛：

| 目标 | 固定要求 | 当前状态 |
| --- | --- | --- |
| 原始 RTL 行覆盖 | 当前 `inputs/rtl/Decoupled2LCredit.sv` 的原始行覆盖率严格大于 60% | 未执行 |
| 原生覆盖 | 按 `COVERAGE-POLICY.json`：line 至少 99%、branch 至少 99%、toggle 至少 90% | 未执行 |
| 功能覆盖 | 每个正权重 cover group、point 和 cross 默认 100%；本任务未授权降低目标 | 未定义/未执行 |
| 功能与完成义务 | 每个必验行为具有合法激励、独立依据、实际采样、实际比较、有限窗口结清和可区分错误对照 | 未实现/未执行 |
| 证据与变更控制 | 使用本工作区新结果目录；受管构建、冒烟、定向、稳定全量及证据审查完整；禁止沿用旧收据或旧包判当前通过 | 未执行 |

允许的排除只能基于独立合同、结构常量或明确不适用依据，并逐项记录影响、承接方和关闭条件。禁止降低目标、删除分箱、缩小交叉、扩大豁免、把 DUT 输出回填 expected 或用历史结果替代当前运行。

验收结论分为两个层次：

- **报告交付**：完成授权阶段要求的受管构建与运行审查后，如实交付实际用例、通过/失败/错误/跳过/不确定数量、未测范围、精确 nodeid、种子、构建与结果位置。真实 FAIL、ERROR、XFAIL、SKIP、UNCERTAIN 和 OPEN 必须保留；报告交付本身不等于硬件通过。
- **硬件通过**：只有所有必验行为与完成义务闭合、独立判据成立、无未处置的真实失败或必验缺口，并同时满足原始 RTL 行覆盖严格大于 60%、原生 99/99/90 与功能 100% 目标，才可声明本 DUT 范围硬件通过。缺少独立协议、父级或复位资料而保持 OPEN 时，结论必须为 `INCOMPLETE`，不得通过残余登记自行豁免。

## 结构化设计合同

```yaml
kind: design
dut: decoupled2_l_credit
behavior_groups:
  - id: G-READY
    behavior: 旧信用非零且状态编码为 2 或 3 时开放入口；普通请求在 valid 与 ready 同时为高的非复位上升沿被接受，首份信用不在同一沿旁路形成旧信用
    source: inputs/rtl/Decoupled2LCredit.sv#L87-L93
    responsibility: 本层负责叶端组合准入和同沿普通登记；上游请求保持、状态可达轨迹与协议许可由上游及父级承担
    requirements: [P-READY]
  - id: G-POOL
    behavior: 合格的信用流入增加余额，发送消耗余额，同沿合格流入与发送净额为零；余额为 4 位表示，状态 0 忽略流入但不清除余额，状态 1 可累计但屏蔽入口
    source: inputs/rtl/Decoupled2LCredit.sv#L87-L111
    responsibility: 本层维护本地信用表示并输出发送结果；协议额度、授还资格、并发许可与父级同步不属于叶端可独立确认范围
    requirements: [P-POOL]
  - id: G-FLIT
    behavior: 普通接受同沿登记完整 162 位请求；状态 3 且有旧信用时按 valid 选择普通请求或零载荷空 flit；无发送时 flitv 为低并保持已存原始载荷；flitpend 在非复位沿后置一并保持
    source: inputs/rtl/Decoupled2LCredit.sv#L91-L96,L110-L147
    responsibility: 本层负责固定字段打包、发送有效和 flitpend 状态；字段协议语义、远端采样、空 flit 及 flitpend 解释和消费精度由协议与对端承担
    requirements: [P-FLIT]
  - id: G-RESET
    behavior: 高有效异步复位清零信用、flitpend 与 flitv；原始载荷寄存器无直接复位；释放后首个非复位沿不发送、置位 flitpend，并可在状态非零时接收首份信用
    source: inputs/rtl/Decoupled2LCredit.sv#L97-L113,L114-L148
    responsibility: 本层负责局部控制清零和释放后候选恢复；系统复位时序、四态、消费者屏蔽与跨复位在途信用同步由集成层承担
    requirements: [P-RESET]
  - id: G-OPEN-PROTOCOL
    behavior: 协议字段、状态、信用、空 flit 和 flitpend 规则仍待独立确认
    source: pending-owner-confirmation
    responsibility: 协议与接口负责人提供版本化合同；验证侧不得从 RTL 自证
    requirements: [OPEN-PROTOCOL-01]
  - id: G-OPEN-PARENT
    behavior: 目标接受、响应、进展与跨复位系统义务仍待集成确认
    source: pending-owner-confirmation
    responsibility: 父级、对端和集成负责人提供真实连线与消费者证据
    requirements: [OPEN-PARENT-01]
  - id: G-OPEN-RESET
    behavior: 上电、同沿复位、四态和消费者无效窗屏蔽仍待确认
    source: pending-owner-confirmation
    responsibility: 复位与集成负责人提供系统复位合同及四态观察
    requirements: [OPEN-RESET-01]
  - id: G-EVIDENCE
    behavior: 当前基线的受管构建、运行、独立判据、覆盖和残余审查仍待执行
    source: COVERAGE-POLICY.json
    responsibility: 验证侧在后续阶段以本工作区新证据关闭
    requirements: [OPEN-EXEC-01]
requirements:
  - id: P-READY
    statement: 旧余额非零且状态为 2 或 3 时 ready 为高；普通请求只在非复位上升沿前 valid 与 ready 同时为高时接受；首份信用不在同一沿旁路形成旧信用
    precondition: 非复位上升沿前 reset、状态、信用流入、valid 和请求字段已知且稳定；旧余额由测试侧输入历史建立
    observation: 比较沿前 io_in_ready、io_in_valid、io_state_state、io_out_lcrdv 与沿后 io_out_flitv，并在后续允许沿核对接受和登记
    timing: ready 由旧余额和实时状态组合变化；以沿前 valid 与 ready 同时为高确定接受，该沿稳定后观察登记
    source: inputs/rtl/Decoupled2LCredit.sv#L87-L93,L104-L111
    basis: inferred
    next_action: 取得版本化状态准入、producer 保持和信用生效合同，并以合法正反对照确认候选规则
  - id: P-POOL
    statement: 状态非零的信用流入在无发送时计一份，发送消耗一份；同沿合格流入与发送净额为零；状态 0 忽略流入但不清除旧余额，状态 1 可累计但屏蔽入口；4 位表示模 16 回绕
    precondition: 复位后由外部输入历史建立旧余额，非复位沿前状态、入口和信用流入稳定；回绕与编码切换在缺少协议许可时仅作诊断
    observation: 在编码 2 无新信用的有限排空窗比较可发送次数与最终 ready，并交叉记录只收、只发、同沿收发、无事件和状态 0 屏蔽
    timing: 资格和发送使用同一沿前快照，余额在沿后生效；复位优先清零；状态 0 保留旧余额
    source: inputs/rtl/Decoupled2LCredit.sv#L87-L111
    basis: inferred
    next_action: 取得独立信用额度、授还资格、并发规则和状态轨迹，并确认 15 上界及回绕是否为协议允许
  - id: P-FLIT
    statement: 普通接受按固定映射登记保留全部 29 个字段的 162 位 flit；状态 3 且有旧信用且无入口 valid 时登记全零空 flit；两类发送互斥；无发送时 flitv 为低且原始载荷保持；flitpend 在每个非复位沿后为 1 并保持到复位
    precondition: 非复位沿前控制已知稳定，普通请求字段全部已知；原始载荷保持检查先写入已知值
    observation: 按沿后 io_out_flitv 判定发送窗，逐位比较 io_out_flit 与 29 个字段映射，并在连续有效时逐拍计数；同时核对 flitpend 的置位和保持
    timing: 沿前事件决定发送类别，有效与载荷在同一上升沿更新；io_out_flitv 是沿前发送选择的寄存结果；下一沿可继续登记新事件
    source: inputs/rtl/Decoupled2LCredit.sv#L91-L96,L110-L147
    basis: inferred
    next_action: 取得版本化 TXREQ 字段、空 flit 和 flitpend 规则及实际消费者切片和采样证据，复核完整字段语义
  - id: P-RESET
    statement: 高有效异步复位清零信用余额、flitpend 和 flitv，ready 随零余额落低；释放本身不登记；首个未复位沿不发送、置位 flitpend，且可在状态非零时接收首份信用；载荷寄存器不直接复位
    precondition: 分别从空闲和有已知非零载荷及信用的前史开始，两上升沿之间断言并跨沿保持复位，释放与时钟沿分开
    observation: 比较断言前与传播稳定后的 ready、flitpend、flitv，并单独记录已知原始载荷；再检查首个未复位沿、首信用沿和恢复后的新请求
    timing: 控制清零在异步断言传播稳定后可见；flitpend 在首个未复位上升沿后置位；载荷保持只在指定的无时钟沿窗诊断
    source: inputs/rtl/Decoupled2LCredit.sv#L97-L113,L114-L147
    basis: inferred
    next_action: 取得当前基线的复位断言、释放、无效窗屏蔽和系统恢复合同，分开确认稳定窗、同刻边界与跨复位同步
  - id: OPEN-PROTOCOL-01
    statement: TXREQ 字段语义与精度、状态编码及可达轨迹、信用额度、授还资格、同拍并发、producer 保持/撤回、空 flit 和 flitpend 规则需要独立确认
    precondition: 对任意位型、四种状态编码、信用表示上界、空 flit、flitpend 或同时收发作协议级裁决
    observation: 将字段表、上游真实编码和合法轨迹与叶端端口及消费者解码逐项对照
    timing: 独立条款需给出允许的状态转换、信用生效沿、发送/归还时序和 flitpend 语义
    source: pending-owner-confirmation
    basis: open
    next_action: 由协议与接口负责人提供对应版本的独立合同，再按条款构造合法正反对照
  - id: OPEN-PARENT-01
    statement: 目标接受、空 flit 与 flitpend 解释、响应消费、有限进展以及跨复位在途和信用重同步由父级及对端负责
    precondition: 在绑定 TXREQ 实例上经过真实 producer、父级状态和对端链路完成集成事务，包含停顿和在途复位
    observation: 对照同基线父级连线与消费者实际解包，观测字段消费、目标接受、响应身份和复位前后信用同步
    timing: 远端采样、有效门控、完成窗口和取消边界需要集成合同
    source: pending-owner-confirmation
    basis: open
    next_action: 由父级及对端负责人提供当前实例连接、采样和进展合同，再用同基线集成证据核对
  - id: OPEN-RESET-01
    statement: 上电、复位与时钟同刻的四态行为、无效载荷消费者屏蔽以及系统断言/释放边界需要确认
    precondition: 上电后载荷未知、复位与上升沿重合、系统释放或消费者恢复采样
    observation: 分别记录异步稳定窗、同刻四态波形、控制与原始载荷，以及父级实际屏蔽和释放门控
    timing: 稳定窗与同刻窗分别评估，首个合法系统采样沿由复位与集成合同确定
    source: pending-owner-confirmation
    basis: open
    next_action: 由复位及父级负责人提供当前配置的复位与屏蔽合同并配套四态环境取证
  - id: OPEN-EXEC-01
    statement: 当前基线的受管构建、真实 DUT 运行、独立判据自检、稳定全量和同轮覆盖审查待建立
    precondition: 按当前 RTL 构建原生包，并在明确合法域和判据来源后执行授权范围
    observation: 记录构建身份、精确 nodeid、实际种子、结果状态、覆盖、必要波形和负对照
    timing: 先核验输入和构建，再执行定向与稳定全量，最后审查同轮覆盖及残余
    source: COVERAGE-POLICY.json
    basis: open
    next_action: 后续验证阶段使用本工作区新结果目录完成构建、冒烟、定向、稳定全量及证据审查
checkpoints:
  - id: CK-READY
    requirement: P-READY
    stimulus: 从稳定复位后的零余额和已建立旧信用的前态出发，交叉四种状态、入口 valid 与同沿信用流入，并保持同一余额作对照
    observation: 取沿前状态、信用流入、valid、ready 和同沿后的 flitv，必要时检查后续允许沿
    comparison: 按旧余额和状态矩阵比较准入，再核对实际握手与同沿登记；缺少协议时仅作 inferred characterization
    completion: 每个预定普通接受在对应沿后恰有一笔普通登记，阻塞窗无提前接受或额外发送，首信用不在同沿旁路
  - id: CK-POOL
    requirement: P-POOL
    stimulus: 从稳定复位及小额信用前史出发，覆盖只收、只发、无事件、同沿收发、状态 0 保留旧余额、状态 1 累计、最后一份信用和 15 上界诊断
    observation: 沿前同时采信用流入、状态、valid、ready，沿后采 flitv、flitpend 和稳定后的 ready
    comparison: 用外部事件账核对每份流入和发送的净额；实际余额只在允许时作差异定位，协议额度仍保持 OPEN
    completion: 固定排空计划逐沿结清，末次扣减后检查耗尽，额外请求不再产生发送，状态 0/1 与回绕诊断分别结清
  - id: CK-FLIT
    requirement: P-FLIT
    stimulus: 预置信用后连续发送至少两笔字段差异化请求，并覆盖状态 3 的普通全零请求、无请求空 flit、状态 2 无请求、无发送静默窗和连续无发送沿的 flitpend
    observation: 比较沿后 flitv 与 162 位 flit，按输入侧身份和 29 字段映射逐位核对；静默窗另查原始载荷；每个非复位沿后查 flitpend
    comparison: 输入字段由测试侧独立保存；位段映射来自 inferred RTL，须以设施负对照验证比较器能拒绝错位、截断、错沿、重复和空/普通类别混淆
    completion: 普通身份按序恰好结清一次，空 flit 与普通事件互斥，静默窗无额外有效且后续新身份正常登记，flitpend 行为与候选一致
  - id: CK-RESET
    requirement: P-RESET
    stimulus: 分别从空闲和有已知载荷及信用的前态开始，在两上升沿之间断言 reset 并跨沿保持，复位持有期给信用脉冲，再分相释放并送入新请求
    observation: 取断言前与稳定后的 ready、flitpend、flitv 和原始载荷，另取复位持有沿、首个未复位沿、首信用沿及恢复窗
    comparison: 稳定窗比较控制清零和原始载荷保持；释放窗比较无自行发送、首信用可入账但不旁路、flitpend 置位和后续新身份登记
    completion: 空闲、非空、复位内流入、首沿恢复和新请求登记分别结清；系统四态、同沿和跨复位同步保持 OPEN
  - id: CK-OPEN-PROTOCOL
    requirement: OPEN-PROTOCOL-01
    stimulus: 取得独立协议后，以真实 producer 编码和许可构造合法历史及可区分错误控制
    observation: 核对上游写值、叶端 29 字段与控制，以及消费者要求的字段精度和协议状态轨迹
    comparison: 按独立条款裁定字段、状态、信用额度、授还资格、并发、空 flit 和 flitpend
    completion: 每个约束绑定条款、实际驱动和正反对照；缺资料时保持 OPEN
  - id: CK-OPEN-PARENT
    requirement: OPEN-PARENT-01
    stimulus: 取得父级和消费者合同后，在真实实例层次构造停顿、普通/空发送和在途复位
    observation: 监视字段消费、目标接受、响应身份、信用同步和跨复位终态
    comparison: 以消费者独立合同逐身份对账叶端登记至系统完成
    completion: 每笔系统义务有独立规则、实际观察和明确终态；缺连线或消费者证据时保持 OPEN
  - id: CK-OPEN-RESET
    requirement: OPEN-RESET-01
    stimulus: 取得系统复位合同和四态设施后，分开安排上电、两沿间断言、同刻断言和释放
    observation: 同步记录四态控制、原始载荷、调度相位、父级无效窗屏蔽及首个真实消费者采样沿
    comparison: 依独立复位条款逐窗裁定，不把二值稳定窗扩展为四态证明
    completion: 各复位相位及外部在途归宿均有独立证据；当前保持 OPEN
  - id: CK-OPEN-EXEC
    requirement: OPEN-EXEC-01
    stimulus: 后续阶段按登记配方构建当前 RTL，并执行冒烟、定向、稳定全量、负对照和覆盖审查
    observation: 收集构建指纹、精确 nodeid、实际种子、结果状态、必要波形、功能与原始 RTL 原生覆盖
    comparison: 对照当前输入、构建、选择和同轮回执，分别核对到达、有效比较、独立判据、完成义务与覆盖目标
    completion: 所有必验执行项由当前基线的新证据关闭；历史收据和旧包不产生信用
```
