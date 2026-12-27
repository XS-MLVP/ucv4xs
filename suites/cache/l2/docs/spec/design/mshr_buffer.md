
# mshr_buffer 设计规格

## DUT、基线与输入身份

本规格绑定 `dut:l2/mshr_buffer`、实际 top `MSHRBuffer`、香山公开主线 `public-9b0eeb0a5`、commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab` 与 `DefaultConfig`。当前工作区输入为 `inputs/rtl/MSHRBuffer.sv`，SHA-256 为 `4e6019bc255c744a21407ade75420814576138f24b20c9341205b00834855930`，共 608 行；文件头标识生成器为 `CIRCT firtool-1.162.0-param`。`ut_project/results/input_inventory.json` 记录的 RTL 路径、工程入口和 DUT 映射与本规格一致。RTL 没有可覆盖的 SystemVerilog 参数，容量与位宽固定。

`previous_project` 是只读的原交付参考，不是本基线的运行证据。其设计规格和开放问题报告记录旧基线 `public-292ba8ef6`、commit `292ba8ef6aa8095595a480d08030cbfbd1947259`、旧 RTL SHA-256 `4c8454a080c3aeba71b13d1b701ad7ace75b52787c419104da9d4a1d0117db29` 与生成器 `CIRCT firtool-1.149.0`；其历史交付结论为 `INCOMPLETE`。当前 RTL 与旧参考的哈希、生成器版本均不同，当前工作区未提供旧 RTL 文件，因此本阶段不能声称完成字节级或节点级差分，只能登记可核对的结构对应：两者均为 `MSHRBuffer`，端口集合、16 个物理槽及双 256 位半行、写路径、读路径、复位路径和输出寄存器位置均对应 `inputs/rtl/MSHRBuffer.sv` 的 46–279、606 行。该对应只用于复用验证思路和识别风险，不能把旧构建、旧运行或旧覆盖当成当前基线的通过证据。

## 接口、容量与采样边界

DUT 消费两路写请求和一路读请求，维护 16 个物理槽及一份 512 位响应寄存器。每个槽由两个 256 位半行组成：低半行对应 `data[255:0]`，高半行对应 `data[511:256]`。下表列出当前 RTL 的 11 个输入和 1 个输出；写端口 `w1` 没有独立掩码，命中时按整行写入。读写请求都是 valid-only，没有 ready、fire、响应 valid、响应 ID、写应答、错误、占用、满空、释放、flush 或 redirect 端口。

| 端口 | 方向 | 位宽 | 本层含义与当前 RTL 位置 |
| --- | --- | ---: | --- |
| `clock` | 输入 | 1 | 上升沿提交槽写和响应捕获，174–239、274–279 行 |
| `reset` | 输入 | 1 | 高有效；异步清响应，并在时钟沿优先于读，274–278 行 |
| `io_r_valid` | 输入 | 1 | 非复位时使能一次响应捕获，277–278 行 |
| `io_r_bits_id` | 输入 | 8 | 读选择器使用低四位，240–278 行 |
| `io_resp_data_data` | 输出 | 512 | 响应寄存器连续输出，93、274–279、606 行 |
| `io_w_0_valid` | 输入 | 1 | w0 请求有效，94–173 行 |
| `io_w_0_bits_id` | 输入 | 8 | w0 以完整 8 位精确匹配 0–15，94–173 行 |
| `io_w_0_bits_data_data` | 输入 | 512 | w0 命中的写入负载，94–238 行 |
| `io_w_0_bits_beatMask` | 输入 | 2 | bit 0 写低半行，bit 1 写高半行，94–238 行 |
| `io_w_1_valid` | 输入 | 1 | w1 请求有效，94–173 行 |
| `io_w_1_bits_id` | 输入 | 8 | w1 以完整 8 位精确匹配 0–15，94–173 行 |
| `io_w_1_bits_data_data` | 输入 | 512 | w1 命中时整行写入的负载，94–238 行 |

验证侧在每个上升沿前稳定驱动输入，并保存 `reset`、全部 valid、三个原始 8 位 ID、写负载和 w0 掩码；在寄存器更新及端口传播稳定后读取 512 位响应。写效果通过后续有效读回核对。复位断言和释放还须在相邻时钟沿之间观察传播稳定窗口。由于端口没有响应 valid/ID 或消费使能，叶块只能证明响应寄存器的采样值，不能证明父级请求接受、槽生命周期或消费者实际消费。

## 行为族、责任与观察精度

以下叶块行为从当前生成 RTL 反查得到，均为 `inferred` 候选，不冒充独立产品合同。责任边界遵循两条方向：从 L2 refill/release 用途推导 DUT 应维护的槽数据、写裁决、读捕获和响应保持，再从端口和状态变化反查遗漏。父级对合法 ID、掩码、槽分配与复用、双写许可、读响应归属和消费、复位隔离及恢复的规则缺失，保留为 `open`。

| 行为族 | 来源与依据 | 本层责任与输入前提 | 观察点与禁止副作用 | 上层承接 | 状态 |
| --- | --- | --- | --- | --- | --- |
| `G-MSHR-WRITE` | 当前 RTL 94–239，inferred | 在已知前态下，按 w0 掩码更新对应半行；w1 命中时写整行；无效请求和未使能半行保持 | 通过后续有效读比较目标及对照槽；写不得直接改响应，不得在空闲沿重放 | 父级保证合法 ID、掩码和覆盖前态 | inferred；生产规则见 `OPEN-DOMAIN-01` |
| `G-MSHR-COLLISION` | 当前 RTL 94–239，inferred | 同槽双写时整个数据与掩码选 w0，w1 不补写；不同槽可分别提交 | 读回区分同槽 w0 优先、异槽并行及空闲后无延迟补写 | 父级定义双写许可、资源归属和是否重试 | inferred；许可见 `OPEN-OWNER-01` |
| `G-MSHR-ADDRESS` | 当前 RTL 94–279，inferred | 写端口以完整 8 位 ID 命中 0–15，16–255 不命中；读选择器只取低四位 | 原始 ID 与全槽哨兵对照；高位非零写不得截断命中，读别名不改变槽 | 父级定义逻辑事务身份、编码和复用 | inferred；身份语义见 `OPEN-DOMAIN-01` |
| `G-MSHR-READ` | 当前 RTL 240–279，inferred | 非复位有效读捕获沿前槽值，同沿写不旁路；读无效时响应保持；未写半行没有已知值 | 比较沿前快照、沿后响应、连续读覆盖和读无效保持；读不得清槽或隐式重放 | 父级定义读前资格、响应归属和消费时点 | inferred；时序与消费见 `OPEN-OWNER-01` |
| `G-MSHR-RESET` | 当前 RTL 174–279，inferred | 高有效复位异步清响应并抑制读；槽写不受复位门控，仍按原掩码、命中与逐槽裁决提交 | 离沿、复位高、释放、空闲和恢复读各窗口分别比较；不得由响应清零推定槽清空 | 父级定义复位隔离、复位内写许可及恢复后旧槽资格 | inferred；隔离规则见 `OPEN-RESET-01` |
| `G-MSHR-EXEC` | 当前任务与 `COVERAGE-POLICY.json`，open | 后续阶段必须用当前基线真实原生构建、实际刺激、独立输入历史和完成义务取得执行证据 | 核对构建身份、精确 nodeid、字段比较、覆盖缺口和真实失败；不得以旧包或旧收据代替 | 验证负责人及合同提供方 | open；见 `OPEN-EXEC-01` |

当前 RTL 的关键观察边界如下：

- 写端口命中是逐槽比较完整 8 位 ID 与常量 0–15；读端口只索引 `io_r_bits_id[3:0]`。`0x00`/`0x0F` 与 `0x10`/`0xFF` 只作为边界和端口压力样本，不能自动视为父级合法事务编码。
- w0 命中某槽时，该槽选择 w0 的 512 位数据与 2 位掩码，即使掩码为 `00`；w1 只有在该槽未命中 w0 时才使用其数据并固定为整行写入。
- 读响应在 `reset=1` 时异步清零；`reset=0` 且 `io_r_valid=1` 时在上升沿捕获所选槽的两个半行；`io_r_valid=0` 时保持上次响应。读与写同沿时比较的是沿前槽值。
- 复位高时槽写仍按写守卫执行；没有独立证据证明父级允许这种交叠，也没有独立证据证明恢复后旧槽数据仍可被消费者使用。
- 仿真初始化或随机初始化不构成槽数据有效的证据；只有实际写入历史能建立对应半行的已知值。

## 结构化要求与检查点

以下结构化条目把上述候选行为与后续验证检查点绑定。`basis: inferred` 表示仅由当前 RTL 和可复现输入历史支持表征；`basis: open` 表示缺少启动时已提供且内容未变化的独立合同或执行证据，不能升级为 `confirmed`。

```yaml
kind: design
dut: mshr_buffer
behavior_groups:
  - id: G-MSHR-WRITE
    behavior: "w0 按两位掩码更新对应半行，w1 命中时更新整行；无效输入、零掩码和未使能半行保持"
    source: "inputs/rtl/MSHRBuffer.sv#L94-L239"
    responsibility: "DUT 负责槽存储效果；父级负责合法 ID、掩码和覆盖前态"
    requirements: [MSHR-WRITE, OPEN-DOMAIN-01]
  - id: G-MSHR-COLLISION
    behavior: "同槽双写以 w0 的数据和掩码裁决且不补写落选 w1；异槽分别提交"
    source: "inputs/rtl/MSHRBuffer.sv#L94-L239"
    responsibility: "DUT 负责逐槽更新；父级负责两路写许可和资源归属"
    requirements: [MSHR-COLLISION, OPEN-OWNER-01]
  - id: G-MSHR-ADDRESS
    behavior: "写以完整八位 ID 命中 0–15，十六以上不命中；读只用低四位选择槽"
    source: "inputs/rtl/MSHRBuffer.sv#L94-L279"
    responsibility: "DUT 负责物理槽索引；父级负责逻辑事务身份和复用"
    requirements: [MSHR-ADDRESS, OPEN-DOMAIN-01]
  - id: G-MSHR-READ
    behavior: "非复位有效读捕获沿前槽值，同沿写不旁路；读无效保持响应，未知半行无确定值"
    source: "inputs/rtl/MSHRBuffer.sv#L240-L279"
    responsibility: "DUT 负责响应寄存与呈现；父级负责读资格和消费"
    requirements: [MSHR-READ, OPEN-DOMAIN-01, OPEN-OWNER-01]
  - id: G-MSHR-RESET
    behavior: "高有效复位异步清响应并抑制读，槽写按原守卫提交，已知半行保留"
    source: "inputs/rtl/MSHRBuffer.sv#L174-L279"
    responsibility: "DUT 负责响应与存储效果；父级负责复位隔离和恢复规则"
    requirements: [MSHR-RESET, OPEN-RESET-01]
  - id: G-MSHR-EXEC
    behavior: "用当前基线的真实 DUT、独立输入历史和完整执行义务形成可审计证据"
    source: "COVERAGE-POLICY.json"
    responsibility: "验证负责人及独立合同提供方按后续阶段交付证据"
    requirements: [OPEN-EXEC-01]
requirements:
  - id: MSHR-WRITE
    statement: "命中且获选时，w0 的掩码 00、01、10、11 分别保持、写低半、写高半、写整行；w1 命中时写整行；每个上升沿独立采用当沿输入"
    precondition: "reset=0，输入在采样窗内已知稳定，目标槽和对照槽具有由写入建立的已知半行；单写分类时另一端无效"
    observation: "在后续有效读的稳定窗口比较目标和对照槽的 512 位响应，并观察读无效时的响应保持"
    timing: "槽写于 clock 上升沿提交，N 沿效果从下一次未被覆盖的有效读可见"
    forbidden_side_effects: "无效写、零掩码、未使能半行和非目标槽不得改变存储；写不得直接改写响应寄存器或产生写应答"
    responsibility: "DUT 负责提交效果；父级负责稳定驱动、合法 ID 与掩码及覆盖前态"
    source: "inputs/rtl/MSHRBuffer.sv#L94-L239"
    basis: inferred
    next_action: "取得父级独立掩码和槽前态合同后，执行四种掩码、无效写和连续提交对照，并关联 OPEN-DOMAIN-01"
  - id: MSHR-COLLISION
    statement: "同槽双写时数据和两位掩码整体选择 w0，即使 w0 掩码为 00；不同槽同时命中时分别应用各自写规则"
    precondition: "同一上升沿两路写有效且完整 ID 在 0–15，目标与对照槽已有可区分的已知历史；并发许可见 OPEN-OWNER-01"
    observation: "分别读回同槽、异槽和邻接槽，在竞争沿后立即读并经过空闲沿后复读"
    timing: "逐槽在该沿完成选择，落选 w1 不保留到后续空闲沿"
    forbidden_side_effects: "同槽落选者不得补写、越过零掩码或延迟写入；异槽不得互相抑制；叶块不定义公平性或自动重试"
    responsibility: "DUT 负责逐槽选择；父级负责双写许可、资源归属和重试"
    source: "inputs/rtl/MSHRBuffer.sv#L94-L239"
    basis: inferred
    next_action: "取得并发写和落选处理合同，完成同槽/异槽配对和延迟副作用对照，并关联 OPEN-OWNER-01"
  - id: MSHR-ADDRESS
    statement: "写端口以完整八位 ID 命中 0–15，16–255 不命中；读端口以低四位选择槽，非零高位读编码与同低位编码读同一物理槽"
    precondition: "有效请求的原始八位 ID 已知，十六个槽由可区分的写入历史建立；高位编码的生产含义待确认"
    observation: "保存原始 ID，逐槽比较越界写前后哨兵，并比较同低位读编码的响应"
    timing: "请求在各自采样沿使用 ID；写效果由后续读回观察，读响应在捕获沿后观察"
    forbidden_side_effects: "高位写不得截断到低位别名槽，不得阻挡另一端口合法命中，也不得在空闲沿产生延迟更新"
    responsibility: "DUT 负责物理索引与隔离；父级负责完整 ID 的意义、分配和复用"
    source: "inputs/rtl/MSHRBuffer.sv#L94-L279"
    basis: inferred
    next_action: "取得父级 ID 编码和复用规则，区分合法边界与端口压力，并关联 OPEN-DOMAIN-01"
  - id: MSHR-READ
    statement: "非复位有效读捕获沿前槽值，高半为 511:256、低半为 255:0；同沿写不旁路；读无效时响应保持；未写半行没有已知值"
    precondition: "reset=0，读 ID 稳定；按已采样写历史区分无已知、仅低、仅高和双半行已知，读资格待确认"
    observation: "比较每个有效读沿后的已知响应位、同址读写时的沿前值、连续读覆盖以及读无效和离沿扰动保持"
    timing: "N 沿非阻塞更新传播稳定后观察本次捕获，后续有效沿才可覆盖响应"
    forbidden_side_effects: "读不得清槽或改变其他槽，不得透传同沿写或离沿 ID；未知半行不得由仿真初值或 DUT 响应生成期望"
    responsibility: "DUT 负责捕获和保持；父级负责读前资格、响应归属和消费时点"
    source: "inputs/rtl/MSHRBuffer.sv#L240-L279"
    basis: inferred
    next_action: "取得父级读时序与消费合同，完成已知位对照和读写同沿检查，并关联 OPEN-DOMAIN-01、OPEN-OWNER-01"
  - id: MSHR-RESET
    statement: "高有效复位异步清响应并优先于读；复位高时槽写仍按原命中、掩码和逐槽裁决提交，已知无写半行保持"
    precondition: "先建立非零响应和不同已知槽数据，再在离沿断言、保持、释放并恢复读；复位内写许可待确认"
    observation: "分别采样断言传播、复位高时钟沿、释放传播、首个无读空闲沿和恢复有效读后的 512 位响应，并读回保留和更新槽"
    timing: "reset 上升沿异步清零；高电平期间时钟沿保持零；reset 下降本身不捕获读；恢复读需新的非复位有效上升沿"
    forbidden_side_effects: "复位不得额外清槽，被覆盖读不得排队或重放，离沿输入变化不得改变槽；响应清零不授予槽数据有效性"
    responsibility: "DUT 负责响应和存储效果；父级负责复位连接、隔离、释放和旧数据消费规则"
    source: "inputs/rtl/MSHRBuffer.sv#L174-L279"
    basis: inferred
    next_action: "取得父级复位隔离与恢复合同，完成各相位和存储保留对照，并关联 OPEN-RESET-01"
  - id: OPEN-DOMAIN-01
    statement: "父级合法 ID、掩码、槽分配与复用、首次或部分写后的读资格尚无独立依据"
    precondition: "涉及非零高位 ID、部分或零掩码、槽复用、首次读或部分初始化"
    observation: "父级 producer 的原始 ID、掩码、槽分配与复用状态、写入历史和 consumer 读资格"
    timing: "核对分配、写入、消费和复用的时钟沿先后关系"
    forbidden_side_effects: "不得从物理槽索引、压力输入或仿真初值推定已分配、可复用或可消费"
    responsibility: "Slice 请求方、槽管理方及实际消费方"
    source: "pending-independent-contract"
    basis: open
    next_action: "由请求方和槽管理方提供当前基线签收的 ID、掩码、分配复用和读前初始化规则及轨迹"
  - id: OPEN-OWNER-01
    statement: "实际写 producer、读 consumer、双写许可和响应归属及消费时点尚未确认"
    precondition: "以当前 Slice 内 refillBuf、release 路径、两路写和读响应为范围"
    observation: "父级实例连线、写请求来源、读提交沿、响应消费使能及请求身份轨迹"
    timing: "核对同沿双写许可、连续读覆盖边界和响应实际消费沿"
    forbidden_side_effects: "不得把叶块选口效果或保持的响应电平计作父级许可、重试或已消费"
    responsibility: "L2 集成负责人及父级仲裁和消费逻辑"
    source: "pending-independent-contract"
    basis: open
    next_action: "由 L2 集成负责人提供 refillBuf 和 release 路径的真实连线、许可条款及带身份的时序轨迹"
  - id: OPEN-RESET-01
    statement: "父级复位隔离、复位内写许可、释放边界及恢复后旧槽可用性尚未确认"
    precondition: "存在已知槽值和在途父级请求时发生复位及恢复"
    observation: "父级复位连接、写许可、槽释放或复用、恢复读及旧数据消费轨迹"
    timing: "对齐复位断言、保持、释放、恢复许可和槽复用顺序"
    forbidden_side_effects: "不得由响应清零推定槽被清空、父级已隔离或旧槽重新有效"
    responsibility: "复位负责人和 L2 集成负责人"
    source: "pending-independent-contract"
    basis: open
    next_action: "由复位及 L2 集成负责人提供当前基线的复位连接、独立规则和相位轨迹"
  - id: OPEN-EXEC-01
    statement: "当前基线的真实原生构建、受管执行、独立比较、完整场景和覆盖审阅证据尚待建立"
    precondition: "当前 RTL 和登记构建配方可用，测试入口与工程结构可被工具核验"
    observation: "当前构建回执、精确 nodeid、输入历史、响应采样、真实失败、功能覆盖和原生覆盖缺口"
    timing: "在后续阶段按登记配方构建并执行冒烟、定向、稳定全量和证据审查"
    forbidden_side_effects: "不得沿用 previous_project 的旧收据、旧包或旧覆盖，不得以退出码、标签或 DUT 响应自证"
    responsibility: "验证负责人、独立合同提供方及阶段 Checker"
    source: "pending-execution-evidence"
    basis: open
    next_action: "按当前工程登记配方完成受管构建、执行和逐阶段 Check，保留所有真实 FAIL、ERROR、XFAIL、SKIP、UNCERTAIN 与 OPEN"
checkpoints:
  - id: C-MSHR-WRITE
    requirement: MSHR-WRITE
    stimulus: "重建目标与对照槽的已知半行；扫描 w0 掩码 00/01/10/11，加入 w1 整行和两路无效的扰动对照"
    observation: "在每个有效读的稳定窗口记录 512 位响应，并在读无效窗口观察响应保持"
    comparison: "按固定输入历史拼接四个目标值和对照槽原值，检查未使能半行及非目标槽未变化"
    completion: "结清每个写沿对应的目标、对照和保持读回；保留错误掩码或错误槽的配对对照结果"
  - id: C-MSHR-COLLISION
    requirement: MSHR-COLLISION
    stimulus: "重建多个可区分槽；同沿施加同槽双写和异槽双写，覆盖四种 w0 掩码并加入单口正对照"
    observation: "竞争沿后立即读回，再经过无写空闲沿复读目标、邻槽和对照槽"
    comparison: "同槽必须只呈现 w0 数据与掩码的结果；异槽必须分别呈现两端结果，空闲后不得出现落选补写"
    completion: "逐例对账竞争输入、立即读回、空闲复读和单口对照，所有义务在覆盖前结清"
  - id: C-MSHR-ADDRESS
    requirement: MSHR-ADDRESS
    stimulus: "用十六个槽哨兵覆盖写命中边界 0/15、非零高位写压力 16/255、读低位别名和近邻对照"
    observation: "保留原始八位 ID，逐槽读取响应并核对同低位读编码对应的槽"
    comparison: "按输入哨兵表比较命中槽和其余槽；非零高位写必须无效果，读别名必须只由低四位决定"
    completion: "完成两口、边界、越界、别名、近邻和空闲复读的逐项对账"
  - id: C-MSHR-READ
    requirement: MSHR-READ
    stimulus: "构造无已知、仅低、仅高、双半行已知历史；施加同沿写、连续有效读、读无效和离沿 ID 扰动"
    observation: "保存沿前槽历史，在更新传播后比较完整或已知位响应，并检查后续读回"
    comparison: "有效读必须匹配沿前快照；同沿写不得旁路；无效读保持；未知半行只登记采样事件而不比较确定值"
    completion: "逐沿结清捕获、保持、已知位和禁止副作用，核对读写同沿及连续覆盖边界"
  - id: C-MSHR-RESET
    requirement: MSHR-RESET
    stimulus: "建立非零响应和已知槽数据，分别观察离沿断言、复位高时钟沿、释放、无读空闲和恢复有效读，并覆盖复位内写"
    observation: "在断言传播、复位高沿、释放窗口、空闲沿和恢复读后采样响应；随后读回保留和更新槽"
    comparison: "复位期间响应必须全零且不捕获读；恢复前不得偷捕获；复位内写按候选写规则提交，已知槽不得因复位被清空"
    completion: "逐相位结清输入和响应，再以新有效读结清存储保留、复位内写和恢复同沿写"
  - id: C-MSHR-OPEN-DOMAIN
    requirement: OPEN-DOMAIN-01
    stimulus: "取得当前基线独立的槽生命周期、ID 和掩码合同后，按实际 producer 构造首次、部分、全行和复用历史"
    observation: "记录原始八位字段、w0 掩码、分配与复用身份、写前已知半行和消费者资格"
    comparison: "按独立条款对账编码、掩码、生命周期和消费许可；叶块数据按物理槽及沿前已知位比较"
    completion: "由请求和槽管理方确认规则及轨迹，缺证时保持 OPEN，不将其计作硬件通过"
  - id: C-MSHR-OPEN-OWNER
    requirement: OPEN-OWNER-01
    stimulus: "核实当前基线 refillBuf 与 release 路径连接后，构造允许的同槽、异槽并发和连续读"
    observation: "记录两路写 producer、仲裁使能、完整请求身份、读提交沿、消费者实际使能和采样沿"
    comparison: "按独立父级合同检查仲裁、请求与消费对应、有效时窗和连续读覆盖边界；叶块响应保持不等于消费"
    completion: "由 L2 集成方提供连线、许可条款和带身份轨迹，缺证时保持 OPEN"
  - id: C-MSHR-OPEN-RESET
    requirement: OPEN-RESET-01
    stimulus: "取得当前基线复位隔离合同后，在在途状态、断言、保持、释放、恢复和槽复用中施加允许及禁止交叠"
    observation: "对齐叶块与父级复位端点、读写许可、槽释放或复用、恢复读和旧数据消费时点"
    comparison: "按独立复位合同核对每个阶段的隔离与恢复效果；叶块读回保留数据不能授予父级旧槽有效性"
    completion: "由复位和 L2 集成负责人提供连线、规则及相位轨迹，缺证时保持 OPEN"
  - id: C-MSHR-OPEN-EXEC
    requirement: OPEN-EXEC-01
    stimulus: "在后续阶段按登记配方构建当前 RTL，执行冒烟、定向、稳定全量及缺口审查"
    observation: "核对构建身份、精确 nodeid、原生种子、字段比较、完成义务、实际覆盖和真实失败"
    comparison: "以当前签名工件核对独立来源、实际结果和覆盖目标；旧包、旧收据和旧覆盖不得充抵"
    completion: "保留真实 FAIL、ERROR、XFAIL、SKIP、UNCERTAIN 和 OPEN，只有当前完整证据满足门限才可声称硬件通过"
```

## 来源与检查点复核

`ut_project/results/input_inventory.json` 的 `documents` 为空，输入模式为 `derive`；本轮没有可逐物理行审阅的独立文本功能规格，因此不创建 `mshr_buffer-line-map.md`，也不以当前 RTL 或本轮设计规格伪造逐行来源映射。复核范围是当前基线 `inputs/rtl/MSHRBuffer.sv`、`baseline.json`、`COVERAGE-POLICY.json`、只读 `previous_project` 历史规格和本规格的结构化条目。

| 当前 RTL/任务依据 | 分组 | 要求 | 检查点 | 复核结论 |
| --- | --- | --- | --- | --- |
| `inputs/rtl/MSHRBuffer.sv#L94-L239` | `G-MSHR-WRITE` | `MSHR-WRITE` | `C-MSHR-WRITE` | 掩码半行写、w1 整行写、无效/未使能保持与禁止副作用均已落入激励、观察和完成义务 |
| `inputs/rtl/MSHRBuffer.sv#L94-L239` | `G-MSHR-COLLISION` | `MSHR-COLLISION` | `C-MSHR-COLLISION` | 同槽 w0 裁决、异槽并行、零掩码落选和空闲后无补写均有独立读回对照 |
| `inputs/rtl/MSHRBuffer.sv#L94-L279` | `G-MSHR-ADDRESS` | `MSHR-ADDRESS` | `C-MSHR-ADDRESS` | 写端口完整八位匹配与读端口低四位选择已分开描述，未把高位压力当作已确认生产规则 |
| `inputs/rtl/MSHRBuffer.sv#L240-L279`, `#L606` | `G-MSHR-READ` | `MSHR-READ` | `C-MSHR-READ` | 沿前捕获、同沿写不旁路、无效读保持、未知半行及连续覆盖边界均已纳入检查 |
| `inputs/rtl/MSHRBuffer.sv#L174-L279` | `G-MSHR-RESET` | `MSHR-RESET` | `C-MSHR-RESET` | 离沿清零、复位高抑制读、释放不偷捕获、槽写与恢复读相位均已分别定义 |
| `COVERAGE-POLICY.json` 与当前任务 | `G-MSHR-EXEC` | `OPEN-EXEC-01` | `C-MSHR-OPEN-EXEC` | 只规定后续真实构建、执行、比较、覆盖与失败审查义务，当前阶段不计作运行证据 |

九个 requirements 均已归属至少一个 behavior group，并各有一个唯一 checkpoint；九个 checkpoints 均引用已声明 requirement，没有孤立条目。五项叶块要求保持 `inferred`，四项父级合同/执行要求保持 `open`；这些未确认项不是实现豁免，后续阶段必须保留 `OPEN` 并在取得独立材料或当前签名执行证据后关闭。

## 覆盖目标与退出约定

`COVERAGE-POLICY.json` 与 `ucagent-ut.yaml` 登记的原生目标为行覆盖至少 99%、分支覆盖至少 99%、toggle 覆盖至少 90%；本任务还明确要求最终原始行覆盖率严格大于 60%。Toffee 每个正权重 group、point 和 cross 的默认功能目标为 100%，除非验证合同以后给出独立且明确的不同目标。本阶段没有降低目标、删除分箱、缩小交叉或扩大豁免的依据，禁止用 DUT 响应自证，禁止读取 DUT 内部状态生成期望。

退出按以下层级记录，不能混为一谈：

- `reached`：当前基线真实 DUT 上观察到满足前提的合法输入事件及应检查的响应窗口；端口压力单独标记。
- `checked`：在约定相位取得实际字段并运行有区分力的比较；独立 oracle 来自当前基线适用的合同和输入历史，不能来自 DUT 内部或同源自证。
- 完成义务：所有应比较的写回读、落选或无效请求的禁止副作用、读保持、复位窗口和恢复读均在覆盖前结清；未结清或未观察项保持 OPEN。
- 完整复验的硬件 PASS 需要适用必验行为有独立依据、真实构建与运行、字段比较、完成义务和覆盖缺口审查均满足上述目标。当前阶段没有运行证据，不能声称已通过。
- 若独立合同、合法输入域或动态证据缺失，允许按任务约定交付如实披露的 `INCOMPLETE` 报告，并列出真实失败、未测范围和关闭条件；这不等于硬件通过，也不授权降低门限或把未确认项改写为 PASS。

`previous_project/docs/bugs/open/BUG-001-CASE-001-w1-slot3-read-zero/report.md` 记录的历史首个读响应差异及其同构建 clock-mode 对照只作为历史参考保留。该报告记录旧 RTL、旧构建和旧运行，且原交付结论为 `INCOMPLETE`；本基线不得复用旧构建或旧收据判定通过。后续阶段必须在新结果目录重新执行受管构建、冒烟、定向、稳定全量和覆盖审阅，并按真实结果更新问题状态。
