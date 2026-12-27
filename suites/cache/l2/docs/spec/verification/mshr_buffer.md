
# mshr_buffer 验证规格

## 版本、范围与来源

本规格细化设计规格中 `dut:l2/mshr_buffer`、实际 top `MSHRBuffer` 的九项要求及九个检查点，绑定香山公开主线 `public-9b0eeb0a5`、commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`、`DefaultConfig`、当前单文件闭包 `inputs/rtl/MSHRBuffer.sv`（SHA-256 `4e6019bc255c744a21407ade75420814576138f24b20c9341205b00834855930`，608 行）和 `COVERAGE-POLICY.json`。`ut_project/results/input_inventory.json` 的输入模式为 `derive`，`documents` 为空；本阶段没有启动时已提供且内容未变化的独立功能合同，因此五项叶块行为均为 **characterization**，`confirmed` 依据保持空缺。

`previous_project` 仅作为只读的历史交付参考，其基线为 `public-292ba8ef6`、旧 RTL SHA-256 `4c8454a080c3aeba71b13d1b701ad7ace75b52787c419104da9d4a1d0117db29`、生成器 `CIRCT firtool-1.149.0`，且原交付结论为 `INCOMPLETE`。当前 RTL 的哈希和生成器版本均不同，当前工作区也没有旧 RTL 文件；本规格只复核并复用其行为划分、场景结构和检查思路，不把旧行号、旧构建、旧收据或旧覆盖当成本基线的证据，也不声称完成字节级或节点级差分。

下表给出当前要求、检查点、适用边界和独立构造的数据比较。正确规则尚未获独立合同确认时，expected 只表示对固定输入历史与候选规则的 characterization 对照，不能据此宣称硬件功能通过。

| 要求 / 检查点 | 当前规则来源与适用范围 | 比较依据与待确认事项 |
| --- | --- | --- |
| `MSHR-WRITE` / `C-MSHR-WRITE` | 当前 RTL 94–239 行；非复位、端口命中且沿前字段稳定 | 由固定新负载和沿前已知半行组成四种掩码预期值；比较目标及非目标槽。掩码含义、合法掩码和覆盖前态由 `OPEN-DOMAIN-01` 确认 |
| `MSHR-COLLISION` / `C-MSHR-COLLISION` | 当前 RTL 94–239 行；双路同沿写同一或不同命中槽 | 固定落选者负载与单口对照，区分整槽选口、逐半补写、全局屏蔽和延迟补写。真实并发许可及优先级由 `OPEN-OWNER-01` 确认 |
| `MSHR-ADDRESS` / `C-MSHR-ADDRESS` | 当前 RTL 94–279 行；全宽写 ID 和读低位别名 | 固定 16 槽哨兵与原始 8 位 ID，成对改变高位；父级逻辑身份和合法编码由 `OPEN-DOMAIN-01` 确认 |
| `MSHR-READ` / `C-MSHR-READ` | 当前 RTL 240–279、606 行；非复位捕获沿前已知半行、响应保持及逐沿覆盖 | 由已采样写历史和固定值维护沿前已知位，比较沿后响应；首次读资格、消费和相位由 `OPEN-DOMAIN-01`、`OPEN-OWNER-01` 确认 |
| `MSHR-RESET` / `C-MSHR-RESET` | 当前 RTL 174–279、606 行；离沿异步清响应、复位高抑制读、槽写仍按守卫执行 | 固定全零与已知非零响应成对，恢复读对照复位前、复位内和恢复沿的输入历史；父级隔离及旧槽可用性由 `OPEN-RESET-01` 确认 |
| `OPEN-DOMAIN-01` / `C-MSHR-OPEN-DOMAIN` | 父级合法 ID、掩码、槽分配/复用和读前资格；`pending-independent-contract` | 当前无独立依据；须由 Slice 请求、槽管理及实际消费方提供版本化合同和带身份轨迹 |
| `OPEN-OWNER-01` / `C-MSHR-OPEN-OWNER` | 当前 Slice 中真实写/读 producer、consumer、双写许可和响应归属；`pending-independent-contract` | 当前无完整连线和许可；须由 L2 集成方提供端口连线、仲裁规则及消费时序 |
| `OPEN-RESET-01` / `C-MSHR-OPEN-RESET` | 父级复位隔离、复位内写许可、释放边界和恢复后旧槽资格；`pending-independent-contract` | 当前无独立依据；须由复位及 L2 集成负责人提供复位树、规则和相位轨迹 |
| `OPEN-EXEC-01` / `C-MSHR-OPEN-EXEC` | 当前基线受管构建、执行、比较和覆盖证据；`pending-execution-evidence` | 本阶段只形成计划；后续阶段必须用当前签名构建与同轮运行证据，不得引用历史结果 |

## 硬件事务、沿相位与数据记账

| 上游接口角色 | DUT 精确端口 | 事件与本层观察 |
| --- | --- | --- |
| 写端口 `w0` producer，由验证侧代驱 | `io_w_0_valid`、`io_w_0_bits_id[7:0]`、`io_w_0_bits_data_data[511:0]`、`io_w_0_bits_beatMask[1:0]` | 每个 `clock` 上升沿分别保存 valid、原始 8 位 ID、512 位负载和 2 位掩码。valid 高表示该沿提供一次请求，连续高表示逐沿重新提供；写效果由后续有效读回观察 |
| 写端口 `w1` producer，由验证侧代驱 | `io_w_1_valid`、`io_w_1_bits_id[7:0]`、`io_w_1_bits_data_data[511:0]` | 每个 `clock` 上升沿保存 valid、原始 8 位 ID 和 512 位负载；该端口没有独立掩码，命中时按整行写入 |
| 读端口 producer，由验证侧代驱 | `io_r_valid`、`io_r_bits_id[7:0]` | `reset=0` 且 `io_r_valid=1` 的上升沿登记一次捕获义务；`io_r_valid=0` 时登记响应保持窗口。读 ID 只从沿前输入取得 |
| 复位控制接口，由验证侧代驱 | `reset`、`clock` | `reset` 高有效。离沿断言后待组合传播稳定、在下一次上升沿前观察清零；高电平跨时钟沿观察读抑制；离沿释放时先在任何上升沿前观察响应 |
| 响应数据 consumer 接口角色，由验证侧监视器采样 | `io_resp_data_data[511:0]` | 每个上升沿先冻结全部输入，在寄存器更新和端口传播稳定后、下一次可能更新响应前消费该次验证采样。离沿只用于复位或保持相位；连续有效读须先结清第 N 沿采样，再在 N+1 沿采集新响应 |

叶块请求为 valid-only，响应为持续电平。写效果通过后续有效读回核对；DUT 没有 ready、写应答、响应 valid/ID、消费使能、错误、满空或释放端口。用「沿号、请求端口、原始 ID」归属观测，配对复读和异步窗口再带观察序号。验证侧在采样窗内驱动已知且稳定的字段；无效请求也驱动确定值，任何离沿扰动都单独记录。监视器对账逐沿实际输入与固定刺激，保存读场景用到的沿前槽历史，随后才把同沿写计入下一历史。

参考历史按物理槽和两个 256 位半行维护：低半为 `[255:0]`，高半为 `[511:256]`。全未写、仅低已写、仅高已写、两半已写分别对应 0、256、256、512 位可比较值。仿真初值、随机初始化和响应复位值都不赋予槽半行已知性；有效读更新响应期望及已知位，复位把响应期望设为 512 位全零，保持窗口沿用响应上次的期望与已知位。预置读回只用于校验环境和已登记前态，期望数据只来自输入负载、固定关系和已采样输入历史。

按前述相位将实际值与预期分别登记。数值比较和采样事件分账，0 个已知位的读只结清事件及采样义务。每个 active 场景完成前，对账所有驱动沿、应捕获和保持窗口、目标及对照读回、正反对照和禁止副作用窗口。任一写效果尚未复读、被其他写覆盖、采样漏失或对照未执行，都留下待结义务。错误实际样本和原始样本使用相同字段比较路径；错误算法对照使用同一固定输入，这些对照只定位比较能力，正式运行必须保留实际差异。

### 固定输入与配对基准

记 `{H,L}` 为高、低两个 256 位半行的连接。w1 预置槽 3 为 `{H,L}`、槽 4 为 `{J,I}`、槽 5 为 `{K,G}`，全部来自实际采样的初始化写。使用如下 32 位字各重复八次生成对应半行，确保高低、槽间、原值、两路新值均可区分；每个子例重新建立所需已知前态。

| 半行记号 | 每 32 位的固定输入 |
| --- | --- |
| H / L | `0x935AC60F` / `0x28D74BE1` |
| J / I | `0x760B91DE` / `0xD32CA578` |
| K / G | `0x5AF068B3` / `0xB714D926` |
| B / A（w0） | `0x4C1FB769` / `0xE5A3248D` |
| D / C（w1 或第二次独立写刺激） | `0xADC83652` / `0x1739F4B6` |

地址例改用全槽哨兵。槽号 `s=0…15` 时，将 `0x6E310000 + s`、`0xB4CA0100 + s` 分别复制八次作为高、低半。用逐槽输入快照核对每一读回，并用 `{B,A}` 与 `{D,C}` 区分两路更新。锚点 ID 固定为 `(0x00,0x10)→0`、`(0x0F,0xFF)→15`，槽 1 和 14 提供近邻对照。低位命中锚点和非零高位探针分别记录；候选地址映射不从实际响应倒推。用写 ID 截断到低四位的错误变体，验证非零高位写探针确实会区分保留与覆盖，避免复用读侧索引掩盖写路径错误。

### 大空间定向与抽样理由

- 四种掩码 × 同槽/异槽只构成有限的端口交互组合，全部定向执行；另做独立单写、竞争后空闲和新发 w1 对照，以区分同沿优先级与延迟补写。这里的笛卡尔积只覆盖会改变应比较数据或相位的交叉，不机械扩张到所有槽对。
- 16 个槽适合逐槽建立哨兵并核对写隔离；8 位 ID 的 256 个值不逐一枚举，定向覆盖两端口的 `0x00`/`0x0F` 命中边界、`0x10`/`0xFF` 越界，以及高四位各单比特置位的写压力。该抽样能区分全宽匹配、低位截断、邻槽误命中和端口间错误屏蔽，剩余高位组合记录为采样范围而非已证明全集。
- 512 位负载空间采用固定异值向量，跨半行、字位置和端口互相可区分；后续补充补码、单比特扰动及带固定种子的受约束样本，只用于数据路径转换和检查器敏感性。约束保持目标槽、对照槽、旧值、新值、错误选口值和已知性可区分，不把任意数据组合声称为穷举。
- 独立 oracle 由输入历史、固定半行和显式槽哨兵构造，不能读取 DUT 内部状态、响应回填或复制 RTL 表达式。代表性错误算法包括忽略掩码、交换掩码位、将写 ID 截断到低四位、让 w1 越过 w0、允许落选端补写、同沿写旁路读、按沿后历史读、错误保持和复位清槽。每个 active 场景至少保留一个能把候选正确规则与相应错误算法区分开的观察；错误对照不替代真实 DUT 结果。
- 连续读、读无效、离沿扰动和复位相位按时间窗口定向安排；任意长随机历史只作后续扩展，不替代上述确定性的边界、历史和义务结清。

## 类别 × 适用结果域矩阵

E1 为写更新与隔离，E2 为读捕获与别名，E3 为抑制及保持，E4 为复位响应与恢复，E5 为合法域与集成合同，E6 为当前执行证据。每格列出主要结果域和稳定场景 ID；E1 至 E6 同时作为结构化 `outcome`。场景的精确刺激、采样比较、错误对照、禁止副作用和结清规则见下方场景定义。伴随义务在该场景内对账，例如 E3 的空闲后复读、E4 的保留槽比较。`planned` 表示尚未执行；`gap` 表示等待独立合同或当前执行证据；`na` 表示该结果域不适用于该主事务；`out-of-domain` 表示由父级或验证交付方承接。

| 主类别与区分历史 | E1 写更新与隔离 | E2 读捕获与别名 | E3 抑制及保持 | E4 复位响应与恢复 | E5 合法域/集成合同 | E6 当前执行证据 |
| --- | --- | --- | --- | --- | --- | --- |
| 单口写。已知两半，扫描掩码、扰动无效端、连续逐沿提交 | `planned`：`S-W-MASK`、`S-W-STREAM` | `na` | `planned`：`S-W-INVALID` | `na` | `na` | `na` |
| 双口写。同槽裁决和异槽并行须分别核对 | `planned`：`S-C-DISTINCT` | `na` | `planned`：`S-C-SAME` | `na` | `na` | `na` |
| 全宽地址。合法写边界及非零高位压力，16 槽哨兵 | `planned`：`S-A-HIT` | `planned`：`S-A-ALIAS` | `planned`：`S-A-MISS` | `na` | `na` | `na` |
| 非复位读。交叠写、连续替换、仅部分或无已知历史、保持 | `na` | `planned`：`S-R-OLD`、`S-R-STREAM`、`S-R-KNOWN` | `planned`：`S-R-HOLD` | `na` | `na` | `na` |
| 异步复位。先建立非零响应及已知槽，分别检验信号相位和存储恢复 | `na` | `na` | `na` | `planned`：`S-Z-RESPONSE`、`S-Z-STORAGE` | `na` | `na` |
| 生产编码、槽分配/复用与首次或部分写后资格 | `out-of-domain`：父级生命周期与请求方 | `out-of-domain`：父级消费资格 | `out-of-domain`：父级抑制规则 | `na` | `gap`：`S-OPEN-DOMAIN` | `na` |
| 实际写方、仲裁许可与读响应消费者 | `out-of-domain`：L2 集成方 | `out-of-domain`：L2 消费方 | `out-of-domain`：L2 仲裁方 | `na` | `gap`：`S-OPEN-OWNER` | `na` |
| 父级复位隔离及旧槽恢复资格 | `out-of-domain`：复位/L2 负责人 | `out-of-domain`：复位/L2 负责人 | `out-of-domain`：复位/L2 负责人 | `out-of-domain`：复位/L2 负责人 | `gap`：`S-OPEN-RESET` | `na` |
| 当前基线的独立证据与执行结清 | `na` | `na` | `na` | `na` | `na` | `gap`：`S-OPEN-EXEC` |

父级逻辑事务身份、槽释放、分配、仲裁许可、重试及消费归属由 Slice 请求/槽管理和 L2 集成方承接；父级复位隔离由复位及 L2 集成负责人承接。它们在叶块结果列的 `out-of-domain` 只标示责任层次，不表示该行为已通过。当前输入未定义可另列的错误响应、握手背压或分配失败结果端口。尚未归类的生产历史包括高位语义、可用掩码、槽重用、写前消费保证、并发许可与复位恢复顺序；取得独立来源后按 OPEN 项补分类和反例。

## 结构化场景

下方场景的 `stimulus` 继承「硬件事务、沿相位与数据记账」的端口、时序与采样约定。`checkpoint` 连到设计规格，`classification: characterization` 标明采用候选语义；`classification: open` 标明仍需外部依据。`counterexample` 是拟供后续自检使用的配对对照，`forbidden_side_effects` 给出必须独立对账的禁止效果。本阶段不填写任何尚未执行的 `pass` 或 `fail`。

```yaml
kind: verification
dut: mshr_buffer
behavior_matrix:
  - scenario: S-W-MASK
    outcome: E1
    status: planned
  - scenario: S-W-INVALID
    outcome: E3
    status: planned
  - scenario: S-W-STREAM
    outcome: E1
    status: planned
  - scenario: S-C-SAME
    outcome: E3
    status: planned
  - scenario: S-C-DISTINCT
    outcome: E1
    status: planned
  - scenario: S-A-HIT
    outcome: E1
    status: planned
  - scenario: S-A-MISS
    outcome: E3
    status: planned
  - scenario: S-A-ALIAS
    outcome: E2
    status: planned
  - scenario: S-R-OLD
    outcome: E2
    status: planned
  - scenario: S-R-STREAM
    outcome: E2
    status: planned
  - scenario: S-R-HOLD
    outcome: E3
    status: planned
  - scenario: S-R-KNOWN
    outcome: E2
    status: planned
  - scenario: S-Z-RESPONSE
    outcome: E4
    status: planned
  - scenario: S-Z-STORAGE
    outcome: E4
    status: planned
  - scenario: S-OPEN-DOMAIN
    outcome: E5
    status: gap
    reason: "缺少独立 ID、掩码、槽生命周期和初始化保证，阻塞生产合法域、复用和读资格判定；待 Slice 请求、槽管理及实际消费方提供规则和带身份轨迹。"
  - scenario: S-OPEN-OWNER
    outcome: E5
    status: gap
    reason: "实际写/读 producer、consumer、双写许可和响应归属未知，阻塞生产可达性与消费结论；待 L2 集成方提供当前基线连线和时序。"
  - scenario: S-OPEN-RESET
    outcome: E5
    status: gap
    reason: "父级复位隔离、复位内写许可和恢复后旧槽消费规则缺失；待复位及 L2 集成负责人提供适用规则和相位证据。"
  - scenario: S-OPEN-EXEC
    outcome: E6
    status: gap
    reason: "本阶段只有验证计划，尚无当前基线的受管构建、真实 DUT 运行、比较与覆盖证据；待后续授权阶段按登记配方补齐。"
scenarios:
  - id: S-W-MASK
    requirement: MSHR-WRITE
    checkpoint: C-MSHR-WRITE
    classification: characterization
    stimulus: "reset=0。按固定输入预置槽 3/4/5。非复位上升沿 N 仅令 w0 有效、ID=3，送 {B,A}，逐子例重建前态后分别取 beatMask=00/01/10/11。N 沿前先以有效读槽 5 建立已知响应，N 沿令 io_r_valid=0 以核对保持。全写正对照只令 w1 有效、ID=3，送同一 {B,A}。"
    expected: "验证侧在 N+1 起逐个有效读的稳定窗口消费 512 位读回。w0 的四种目标依次为 {H,L}/{H,A}/{B,L}/{B,A}，w1 为 {B,A}。槽 4、5 始终等于各自预置值。"
    oracle: "固定四值表和预置刺激。使用写候选规则，独立掩码合同待 OPEN-DOMAIN-01。"
    counterexample: "01 与 10 成对，对 01 注入交换掩码位得到的 {B,L}；对 00 注入 {B,A}，对槽 4 注入任一新半，比较必须识别差异。11 与 w1 单写同负载应逐位相同。"
    forbidden_side_effects: "未使能半行与对照槽不得更新；无新有效读时保持此前已知响应。"
    completion: "逐项对账五个独立写沿、目标及两个对照槽各自读回、保持观察和错样本，读回先于任何覆盖写。"
    status: active
  - id: S-W-INVALID
    requirement: MSHR-WRITE
    checkpoint: C-MSHR-WRITE
    classification: characterization
    stimulus: "reset=0，预置 3/4/5，并从槽 5 捕获非零响应。N 沿两路 valid=0，其他字段指向 3/4 且数据不同于哨兵，w0 掩码为 11。另在两个时钟沿之间分别短暂置两路 valid 并送不同负载，随后在下个上升沿前恢复为无效。正对照单独在真实沿打开每个 valid。"
    expected: "扰动窗口和无有效读的上升沿后响应为槽 5 的已知原值。空闲沿后以有效读核对槽 3/4/5 均为原值。正对照对应槽依次为 {B,A} 和 {D,C}。"
    oracle: "无请求序列输入历史的保留关系，以同载荷时钟沿有效写得到区分值；使用写候选规则，生产合同待 OPEN-DOMAIN-01。"
    counterexample: "把 valid=0 的负载用于更新，或将离沿 valid 脉冲视为提交，均使读回区别于原值。把任一写刺激直接送往响应应触发保持比较差异。"
    forbidden_side_effects: "离沿或无效写不得改写槽或响应；后续空闲沿不得出现延迟更新。"
    completion: "记录实际沿 valid 与离沿窗口，完成沿前后保持、空闲后复读三槽和逐端口有效对照。"
    status: active
  - id: S-W-STREAM
    requirement: MSHR-WRITE
    checkpoint: C-MSHR-WRITE
    classification: characterization
    stimulus: "预置槽 3/4/5。reset=0 连续 N、N+1 沿仅 w0 有效且 ID 均为 3，分别送 {B,A}/01 与 {D,C}/10。N+1 同沿读槽 3，N+2 写空闲再读槽 3，随后读两个对照槽。"
    expected: "N+1 的稳定响应为第一写形成的 {H,A}。N+2 的稳定响应为第二写形成的 {D,A}，另两槽保持原哨兵。"
    oracle: "用两个输入事件拼接高低半行并保留沿前值，适用两条写候选提交规则及读候选捕获相位，独立合同待 OPEN-DOMAIN-01、OPEN-OWNER-01。"
    counterexample: "互斥控制将第二沿 valid 清零，终值仍为 {H,A}；若第二沿复用首沿掩码或数据可分别得到 {H,C} 或 {B,A}；N+1 读写穿透会过早显示 {D,A}。"
    forbidden_side_effects: "连续有效不得合并为一次请求或重复一次旧请求。对照槽与 N+1 沿读的历史不可被第二写污染。"
    completion: "分开登记两个写沿及 N+1、N+2 两个读义务，核对空闲和对照槽读回、有效/无效第二写的差异。"
    status: active
  - id: S-C-SAME
    requirement: MSHR-COLLISION
    checkpoint: C-MSHR-COLLISION
    classification: characterization
    stimulus: "分四个子例预置槽 3/4/5。reset=0 的 N 沿，两写端都有效且 ID=3，w0 送 {B,A}、分别取 beatMask=00/01/10/11，w1 送 {D,C}。N+1 和 N+2 双写无效且均读槽 3，N+3 复读槽 3，再读 4、5。独立正对照在前述空闲和读回结束后新发 w1 单写槽 3。"
    expected: "验证侧在每个有效读沿后比较槽 3 的 512 位响应，四格始终为 {H,L}/{H,A}/{B,L}/{B,A}。对照槽保留。新发 w1 的下一有效读得到 {D,C}。"
    oracle: "固定同槽期望表来自写入历史和单口实验的四格关系，同槽整体选口为候选规则；实际并发及仲裁合同待 OPEN-OWNER-01。"
    counterexample: "01 若允许落选端补高半，会得到 {D,A}；00 若掩码被误当作让权，会得到 {D,C}。N+1 正常而 N+2/N+3 出现落选数据可区分延迟补写。改变 w1 新负载应不改变原双写效果，但可改变后发单写响应。"
    forbidden_side_effects: "同槽落选 w1 不得补写、越过零掩码或延迟写入；双写无效后不得重放 w1。"
    completion: "每格对账竞争沿、立即与空闲复读、两对照槽及新发 w1 正对照，所有读回先于后续覆盖写。"
    status: active
  - id: S-C-DISTINCT
    requirement: MSHR-COLLISION
    checkpoint: C-MSHR-COLLISION
    classification: characterization
    stimulus: "分别重建槽 3/4/5 哨兵。N 沿 reset=0 且两写有效，w0 指 3、送 {B,A} 并扫描 beatMask=00/01/10/11，w1 指 4、送 {D,C}。N+1 起空闲写并读回两目标与槽 5。保持其他输入，仅将 w1 ID 改为 3，形成同槽配对。"
    expected: "按两个目标各自有效读的稳定响应比较，槽 3 为四格掩码结果，槽 4 为 {D,C}，槽 5 为原哨兵。配对同槽时槽 4 保持 {J,I}。"
    oracle: "由端口独立的单写输入历史给定两个目标值；异槽互不屏蔽为候选规则，实际双发许可待 OPEN-OWNER-01。"
    counterexample: "错误全局优先级会把槽 4 留为 {J,I}，即使 w0 掩码为 00。错误跨槽共用掩码可让槽 4 只写部分。比较同槽配对后槽 4 须恢复单独预置结果。"
    forbidden_side_effects: "异槽写不得互相取消或共享掩码；槽 5 不更新。空闲复读不得显示额外的延迟写效果。"
    completion: "每个双写沿核对三槽与空闲后的目标复读，逐项对比四格及同槽对照，覆盖结果挂回原双写沿。"
    status: active
  - id: S-A-HIT
    requirement: MSHR-ADDRESS
    checkpoint: C-MSHR-ADDRESS
    classification: characterization
    stimulus: "每个子例用采样到的 w1 写重建 16 个不同哨兵。在 reset=0 的 N 沿，分别只开 w0（beatMask=11）或 w1，独立给 ID 0x00 与 0x0F，新负载分别为 {B,A} 与 {D,C}。与同端口的 0x10/0xFF 未命中探针对照。"
    expected: "逐个有效读沿比较全部 16 槽。仅指定槽匹配该端完整新负载，其余哨兵逐项保持。"
    oracle: "由显式物理槽哨兵表和刺激的目标锚点取预期，命中边界为候选规则；生产编码待 OPEN-DOMAIN-01。"
    counterexample: "将边界槽 15 错看成无匹配或将槽 0 改写至槽 1 中任一项，都与哨兵表不同。相同低位的高位写探针应与各自合法命中结果有别。"
    forbidden_side_effects: "禁止相邻、别名和其它槽同时改变；写不得越过无有效读响应保持窗。"
    completion: "按两个端口 × 两个边界对账，结清 16 槽读回和边界/未命中配对。"
    status: active
  - id: S-A-MISS
    requirement: MSHR-ADDRESS
    checkpoint: C-MSHR-ADDRESS
    classification: characterization
    stimulus: "重建 16 槽哨兵。两个写口分别单独用 0x10、0x20、0x40、0x80、0xFF 送不同新负载，w0 掩码为 11。并发时成对互换 w0/w1 的 0x00 和 0x10，再用 0x10、0xFF 构造双未命中。每个子例的字段在 reset=0 的写沿稳定。"
    expected: "监视器保留原始 8 位 ID 并消费全部 16 槽的后续有效读回。单口高位探针和双未命中逐槽保留。混合命中只更新槽 0，负载取合法命中的端口。"
    oracle: "固定哨兵集合、合法 0 的单写正对照和只改高位的配对关系；写地址候选域适用于端口压力，生产含义待 OPEN-DOMAIN-01。"
    counterexample: "错误将全宽写 ID 截断会修改槽 0 或 15。w0 高位非零却抢占 w1 合法 0 会缺失应有更新或写成 {B,A}；角色对换区分端口相关的屏蔽错误。"
    forbidden_side_effects: "高位写不能更新低位别名槽、阻挡另一端命中或在后续空闲沿产生延迟更新。"
    completion: "逐条核对两路原始 ID、四个高位单比特及 0xFF、混合角色及双未命中。立即开始全槽读回，空闲后复读 0 和 15 结清延迟效果。"
    status: active
  - id: S-A-ALIAS
    requirement: MSHR-ADDRESS
    checkpoint: C-MSHR-ADDRESS
    classification: characterization
    stimulus: "重建 16 槽哨兵。reset=0，双写无效，分别读 0x00、0x0F 取锚点。随后每次别名读之前先读取不同的近邻哨兵：在 0x10、0x20、0x40、0x80 各次读之前读 0x01；在 0xFF 前读 0x0E。各请求分别落在确定的上升沿。"
    expected: "每沿传播稳定后消费完整响应。各锚点对均逐位等于该槽的固定哨兵，两个锚点和近邻之间保持不同。按原始沿 ID 关联响应。"
    oracle: "以固定锚点映射分别对照刺激哨兵并验证同低位配对相等。使用读候选规则，非零高位为端口压力，逻辑身份意义待 OPEN-DOMAIN-01。"
    counterexample: "错误全宽匹配造成的未更新响应通过在每组别名前插入不同近邻或另一锚点读区分；固定槽响应、错误高位进索引亦由锚点和近邻比较区分。"
    forbidden_side_effects: "别名探针不得改变存储或造成额外捕获。物理槽相同不能推定父级事务身份相同。"
    completion: "对每个原始 8 位编码独立结清沿后响应，核对近邻分辨及双写无效；再用合法锚点复读确认无槽副作用。"
    status: active
  - id: S-R-OLD
    requirement: MSHR-READ
    checkpoint: C-MSHR-READ
    classification: characterization
    stimulus: "预置槽 3/4/5，先读槽 5 使响应不同于槽 3。N 沿读槽 3，分开交叠 w0 同址 beatMask=01、w1 同址整行、同址双写且 w0 beatMask=10。配对为 w1 异址 4、w0 同址 00、完全无写。N+1 或稍后无新写时复读槽 3/4/5。"
    expected: "N 沿稳定响应均为 {H,L}。后续读槽 3 依序得到 {H,A}/{D,C}/{B,L}/{H,L}/{H,L}/{H,L}。异址对照仅槽 4 更新为 {D,C}，槽 5 保持。"
    oracle: "固定沿前输入历史与逐子例下一读值，沿前捕获及选口属于候选规则。父级请求时序和消费待 OPEN-DOMAIN-01、OPEN-OWNER-01。"
    counterexample: "同址透传将 N 沿响应提前改为三种新值之一。晚一沿会读到槽 5 旧响应。高低互换给出不同于 {H,L} 的数据。异址、零掩码及无写给读门控错误提供对照。"
    forbidden_side_effects: "当沿写及裁决不得门控或替换该沿旧值；读不得清槽、改写对照槽或产生额外响应事件。"
    completion: "对账 N 的完整快照与沿后响应、下次有效读数据、两个对照槽。各子例先核对实际交叠和初始响应再消费比较。"
    status: active
  - id: S-R-STREAM
    requirement: MSHR-READ
    checkpoint: C-MSHR-READ
    classification: characterization
    stimulus: "reset=0，预置槽 3/4/5，先让响应为槽 5。双写无效，N、N+1、N+2 沿一直令 io_r_valid=1，依次给 io_r_bits_id=3/4/3。配对无效间隔版本将中间沿的 io_r_valid 置 0，地址和其它刺激相同。"
    expected: "验证侧在每沿稳定窗口依次消费 {H,L}/{J,I}/{H,L}。无效间隔版本中间窗口保持 {H,L}。最后复读槽 4、5 核对在读序列期间未被改变。"
    oracle: "固定请求序列与不同槽输入哨兵。每沿独立捕获为候选规则，父级实际消费边沿待 OPEN-OWNER-01。"
    counterexample: "若只在 valid 首次置高的沿捕获，N+1 会保留 {H,L}。固定选槽和晚一拍也会在连续转移中产生不同数据。与无效间隔对照区分中间沿读取和保持。"
    forbidden_side_effects: "叶块不生成隐式重试、消费确认或队列等待。连续读不应清槽或在相邻沿之间因 ID 改变透传。"
    completion: "逐沿核对三次请求输入、三份稳定窗口数据、无效对照及两槽复读；N 的验证采样在 N+1 覆盖之前结清。"
    status: active
  - id: S-R-HOLD
    requirement: MSHR-READ
    checkpoint: C-MSHR-READ
    classification: characterization
    stimulus: "预置 3/4/5，先读 3 建立 {H,L}。reset=0，在时钟沿之间将 io_r_bits_id 改为 4 并短暂置 io_r_valid 后在沿前清除。随后三个上升沿均令 io_r_valid=0，读 ID 依次为 4/5/3。第一个沿仅 w1 有效、向槽 3 写 {D,C}，第二个沿仅 w0 有效、向槽 4 写 {B,A} 且 beatMask=11，第三个沿双写空闲。最后以新的有效沿读 3、4、5。"
    expected: "逐个离沿传播窗口和无效沿后比较 512 位保持值 {H,L}。恢复后分别取得槽 3 的 {D,C}、槽 4 的 {B,A} 和槽 5 原值。"
    oracle: "固定已知响应和已采样写历史，使用候选响应保持规则；持续数据对应的系统级消费资格待 OPEN-OWNER-01。"
    counterexample: "离沿直接透传 ID 会取得槽 4，按无效沿错误捕获会取得该沿指定的槽数据，响应追踪写入会取新值。恢复有效读是允许改变的正对照。"
    forbidden_side_effects: "读无效、离沿读字段变化及交叠写均不应替换既有响应。恢复前后按写历史核对存储，无其它槽副作用。"
    completion: "按窗口计数结清离沿有效脉冲与 ID 扰动、所有无效沿保持、恢复读取和目标/对照槽读回。"
    status: active
  - id: S-R-KNOWN
    requirement: MSHR-READ
    checkpoint: C-MSHR-READ
    classification: characterization
    stimulus: "使用不同、受控写历史的槽 6/7/8/9。6 未写，7 只以 w0/01 写 A，8 只以 w0/10 写 B，9 用 w1 写 {D,C}。reset=0 逐一有效读。另在从未写过的槽 10 做第一次 w0/01 写与读同沿，下一沿无写且再读 10。"
    expected: "逐沿冻结已知位集合。槽 6 只登记事件，7 只比较低半 A，8 只比较高半 B，9 比较两半 {D,C}。槽 10 首次写同沿只登记采样，后一次有效读比较新增的低半 A。"
    oracle: "已知位由已采样写入历史建立。输入载荷给出对应半行的确定值。未知位不约束的比较关系可独立检查，读前有效性和相位合同待 OPEN-DOMAIN-01、OPEN-OWNER-01。"
    counterexample: "同一实际样本的已知位翻转须产生差异；仅翻未知位应得到同一比较结果。按沿后历史比较槽 10 会多出 256 位比较，需由已知位掩码和计数对照识别。"
    forbidden_side_effects: "禁止将复位清响应、仿真初始化或 DUT 返回填入未写槽的期望；读与比较过程均不推进槽写入历史。"
    completion: "六个有效读各结清捕获采样并逐次对账 0/256/256/512/0/256 位适用域。把首次写的低半效果结到下一沿，完成已知/未知位反对照及已知槽复读。"
    status: active
  - id: S-Z-RESPONSE
    requirement: MSHR-RESET
    checkpoint: C-MSHR-RESET
    classification: characterization
    stimulus: "预置槽 3/4/5 为不同非零值，先读槽 3 建立非零响应。双写无效时离沿断言 reset，保持 io_r_valid=1、读 ID=4 经过高电平时钟沿。离沿释放时保持读请求到传播稳定窗口，随后在首个上升沿前关闭 io_r_valid，经过空闲沿。再新发读槽 5。"
    expected: "断言传播后且上升沿前、高电平有效读沿后、释放传播后且首沿前、首个无读空闲沿后均比较 512 位全零。恢复新读的沿后窗口才比较槽 5 的非零哨兵。另读槽 3、4 核对存储。"
    oracle: "固定非零预置和全零响应的相位对照；异步清响应、读被覆盖及恢复时间来自候选规则，父级复位合同待 OPEN-RESET-01。"
    counterexample: "需要等时钟的同步清零错误在断言窗口保留非零；高电平读未抑制或释放偷捕获将出现槽 4；无读首沿若重放也会拿到槽 4。不施复位时同一个有效读槽 4 应取得非零值。"
    forbidden_side_effects: "复位断言不得额外清槽；高电平有效读不得在释放或空闲沿补发，离沿释放不得触发捕获。"
    completion: "按断言前、assert、高电平读、release、idle、recover 相位结清实际输入与响应，验证无读空闲和恢复新读，核对原来三个槽及配对对照。"
    status: active
  - id: S-Z-STORAGE
    requirement: MSHR-RESET
    checkpoint: C-MSHR-RESET
    classification: characterization
    stimulus: "每子例预置 3/4/5 并建立非零响应。离沿断言后 reset=1，时钟沿读槽 5 并针对槽 3 分别做无写、w1 整行、w0/01、同槽双写且 w0/00、异槽双写且 w0/10。异槽例令 w1 指 4。增加 w0/11 高位 0x13 和 w1 合法 3 的混合地址对照。离沿释放并经空闲后有效读回各槽。"
    expected: "高电平各读沿响应全零。恢复读的槽 3 依序为 {H,L}/{D,C}/{H,A}/{H,L}/{B,L}/{D,C}，槽 4 只在异槽双写时为 {D,C}，槽 5 始终保留。以复位内无写子例作恢复配对：离沿释放并历经无读空闲沿后，首个有效读槽 3 与 w1 同址全写 {D,C} 同沿。首读比较 {H,L}，下一次无写读比较 {D,C}。"
    oracle: "固定复位前后输入历史及无写对照。复位高时写、命中与选口采用各候选规则；生产许可、槽复用及旧数据消费待 OPEN-RESET-01。"
    counterexample: "无写变零检出误清存储；w1 整写不变检出复位门控写；同槽 00 出现 {D,C} 检出让权或补写。异槽以及高位/合法命中对照区分全局屏蔽和错误截断。恢复沿穿透会提前出现新写数据。"
    forbidden_side_effects: "不可把清响应传播到槽；复位内写仍受掩码、全宽命中与逐槽裁决限制，不出现落选补写、空闲重放或离沿写入。"
    completion: "逐例对账复位内写沿、零响应窗口、恢复空闲与目标/对照槽读回。空闲后再读同槽零掩码例，恢复交叠分别结清沿前及后续响应。"
    status: active
  - id: S-OPEN-DOMAIN
    requirement: OPEN-DOMAIN-01
    checkpoint: C-MSHR-OPEN-DOMAIN
    classification: open
    stimulus: "由 Slice 请求和槽管理方提供当前基线独立合同后，按真实 producer 记录原始 8 位 ID、w0 掩码、分配和复用身份、时钟沿及写前半行历史。逐项核对首次、部分、全行及复用前后消费资格。"
    expected: "在实际选择和消费沿，对照独立条款比较编码、掩码、槽生命周期和消费许可。叶块数据仍按物理槽和沿前已知位比较。"
    oracle: "独立依据缺失。适用条款由 Slice 请求、槽管理及消费方提供，不能从当前 RTL 或物理槽压力输入自证。"
    counterexample: "允许/禁止掩码、完整 ID 匹配/仅低位相同、复用前后不同身份成对；合规流与压力输入分开记录。"
    forbidden_side_effects: "禁止把物理槽相等、压力探针结果或仿真初值登记成分配、复用或可消费的证明。"
    completion: "请求、槽管理及实际消费方交付当前基线版本化合同和带身份时序，验证团队对账合法历史、已知半行和端口压力分类。"
    status: deferred
    reason: "缺少独立 ID、掩码、槽生命周期和初始化保证，阻塞生产合法域、复用和读资格判定；待 Slice 请求、槽管理及实际消费方提供规则和轨迹。"
  - id: S-OPEN-OWNER
    requirement: OPEN-OWNER-01
    checkpoint: C-MSHR-OPEN-OWNER
    classification: open
    stimulus: "确认当前 Slice 中 refillBuf 与 release 实例的真实连线后，用合同允许的双写和连续读记录两个写 producer、读 producer、仲裁许可和 consumer。"
    expected: "比较关联逻辑请求身份的当沿写和读请求、仲裁决策、响应数据以及消费者实际使能与采样沿。验证连续读覆盖边界。"
    oracle: "独立父级接口合同和完整连线缺失。实际许可、归属和时序由 L2 集成方提供。"
    counterexample: "对比允许和禁止的竞争、同槽与异槽、允许连续消费与已被新读覆盖的请求；观察父级是否另发而非将晚响应记作原请求。"
    forbidden_side_effects: "禁止把叶块选口、端口并发或保持的响应电平计作父级授权、重试或消费。"
    completion: "L2 集成方提供实际连线、许可合同和带身份轨迹，逐项结清生产许可、仲裁、响应归属和消费沿。"
    status: deferred
    reason: "实际写/读 producer、consumer、双写许可和响应归属未知，阻塞生产可达性与消费结论；待 L2 集成方提供当前基线连线和时序。"
  - id: S-OPEN-RESET
    requirement: OPEN-RESET-01
    checkpoint: C-MSHR-OPEN-RESET
    classification: open
    stimulus: "确认当前基线复位树和独立隔离合同后，以真实许可构造有在途身份的断言、保持、释放、恢复和读写交叠。"
    expected: "对齐叶块及父级复位端点、读写许可、槽释放和复用时序、恢复后读回及实际 consumer 的使能与身份。按复位合同逐相位比较。"
    oracle: "独立父级复位合同和连线缺失。复位及 L2 集成方确认适用条款。"
    counterexample: "有/无在途请求、允许/禁止的复位内交叠、恢复前旧身份和恢复后新身份成对核对。叶块保留数据和已获允许消费分别观察。"
    forbidden_side_effects: "禁止从响应清零推出槽被清空或父级已隔离，也不得从读回保留数据推定旧槽有效。"
    completion: "复位及 L2 集成方提供连线、许可规则和相位轨迹，验证释放前后隔离、槽身份和恢复消费并完成逐项对账。"
    status: deferred
    reason: "父级隔离、复位内写许可和恢复后旧槽消费规则缺失；待复位及 L2 集成负责人提供适用规则和相位证据。"
  - id: S-OPEN-EXEC
    requirement: OPEN-EXEC-01
    checkpoint: C-MSHR-OPEN-EXEC
    classification: open
    stimulus: "后续授权阶段按登记配方构建当前真实 DUT，核对包装、导出端口与宏，执行 active 场景和错误对照。独立合同确认后补适用硬件检查。"
    expected: "检查当前基线签名构建、原生种子、精确 nodeid、采样相位、实际字段比较、未结义务和实际覆盖。需要归因时绑定波形窗口。"
    oracle: "当前阶段尚无独立执行证据。后续必须使用当前基线受管构建和同轮运行原件，记录各合同的实际适用范围。"
    counterexample: "对同一输入实施已知正确字段与单错误字段、错误算法和错位采样对照；错误差异应在相同检查路径上可区分。"
    forbidden_side_effects: "禁止以 previous_project 的旧收据、旧包、旧覆盖、标签、bin 命中或退出码抵充当前构建、实际比较、完成性和覆盖。"
    completion: "验证及合同提供方建立独立依据、当前签名构建/冒烟/定向/稳定全量和逐节点比较，并完成覆盖审阅；保留真实 FAIL、ERROR、XFAIL、SKIP、UNCERTAIN 和 OPEN。"
    status: deferred
    reason: "本阶段只有验证计划，尚无当前基线的受管构建、真实 DUT 运行、比较与覆盖证据；待后续授权阶段按登记配方补齐。"
```

## 覆盖、开放项与退出边界

`COVERAGE-POLICY.json` 要求原生行覆盖至少 99%、分支覆盖至少 99%、toggle 覆盖至少 90%，且本任务最终原始行覆盖率必须严格大于 60%；Toffee 每个正权重 group、point 和 cross 的默认功能目标为 100%。本阶段没有降低目标、删除分箱、缩小交叉或扩大豁免的依据，禁止用 DUT 响应自证，禁止读取 DUT 内部状态生成期望。后续阶段应按真实签名全量审阅精确缺口，区分缺要求、缺用例、缺观察和有依据的不适用。

本阶段的 `planned` 只表示已经定义的 characterization 计划，不代表动态通过；`gap` 和 `deferred` 不因工作流推进自动关闭。只有后续阶段在合法前态、真实 DUT、独立输入历史比较和完成义务均满足，并取得当前基线同轮签名证据时，才可更新对应结果。四条 `OPEN-*` 的承接方、影响和关闭条件保持在对应 deferred 场景中；取得独立合同前不得把叶块数据比较计作父级生产合法性、仲裁许可、实际消费或复位隔离的证明。

退出约定分层记录：`reached` 指当前基线真实 DUT 上观察到满足前提的输入事件及响应窗口；`checked` 指在约定相位取得实际字段并运行有区分力的比较；完成义务指所有应比较的写回读、禁止副作用、保持和复位恢复窗口均已结清。未执行或依据不足的范围保持 `gap`、`deferred`、`OPEN` 或 `INCOMPLETE`，不能冒充硬件 PASS。
