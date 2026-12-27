
# prefetch_controller 验证规格

## 范围与依据

本规格针对香山公开主线 `public-9b0eeb0a5`、`DefaultConfig` 下的 `dut:l2/prefetch_controller`，设计依据为 [设计主规格](../design/prefetch_controller.md) 与当前 [PrefetchController.sv](../../../manifest/prefetch_controller.json)。当前 `document_mode=derive`，启动输入没有独立接口协议、微架构算法条款、父级接线或消费者合同，因此设计规格中的 `P-*` 只是当前 RTL 的 `inferred` 表征，`OPEN-*` 是尚未关闭的依据缺口。本规格只定义后续事务场景、合法边界候选、独立预期来源、观察义务和残余，不表示任何场景或硬件行为已经通过。

`previous_project` 仅作为只读的原交付结构和激励设计参考。旧基线、旧构建、旧运行、旧波形、旧覆盖和旧证明均不沿用于当前基线；其中可复用的场景思想已重新对照当前 543 行 RTL 核实，并以当前 `P-*` 与 `OPEN-*` 重新表述。

## 硬件事务、端口与采样

| 角色 | 信号、生产者与生效条件 | 接收与完成义务 |
|---|---|---|
| 时钟与复位源 | `clock` 的每个实际上升沿是主过程和四路切片过程的采样沿。`reset` 高有效，主过程在 `reset` 上升时异步清零主状态；四路反馈切片位于独立 `always @(posedge clock)`，不直接受该异步分支清零。当前候选复位历史在时钟低相位断言和释放，禁止把与时钟严格同刻的竞争当作已确认合法输入。 | 记录 `reset` 断言、异步传播稳定、复位高沿、低相位释放、首个正常上升沿及后续沿的时间关系。公开输出在异步复位传播稳定后和每个生效上升沿传播稳定后读取；不确定的竞争相位由 `OPEN-PROTOCOL-01` 和 `OPEN-PARENT-BINDING` 承接。 |
| 需求训练生产者 | `io_isDemandTrain` 必须在 `clock` 上升沿前稳定。当前候选把每个非复位上升沿上的高值记作一个训练样本，低值不使 8 位计数递增；没有 ready、事务编号或逐笔回执。连续高、插低后继续高、等待和复位抢占都只是端口可表达的候选历史，真实 producer 合法域未确认。 | 监视器在 `k−` 帧同时记录 `clock`、`reset` 与 `io_isDemandTrain`。由实际输入历史重数高样本并标记候选第 255、第 256 个高样本和下一窗口首高；公开输出在对应 `k+` 帧检查，内部 `demandCnt`/`epochEnd` 无导出端口。 |
| 四路回填生产者 | 对 `i=0..3`，`io_pfFeedbackVec_<i>_dataRefill_valid` 与 `io_pfFeedbackVec_<i>_dataRefill_bits_latency[15:0]` 在上升沿前稳定。payload 先按原始无符号 16 位位型保留，包括无效 lane 的非零位型；同一拍可同时驱动任意掩码。当前候选阈值、模加、右移、零估计优先和复位并发都没有独立合同。 | 同一 `k−` 输入帧保存四路 valid 与四路完整 payload，不以聚合掩码或聚合和替代逐 lane 身份。每一刺激沿后至少保留一个空沿，并在有定义时继续保留相位递推沿；切片未导出时，内部写入值只能作为候选标签，不能从六路恒值反推。 |
| 六路 degree 接收端 | 六个具名输出均为连续赋值的 2 位电平，没有 `valid`、`ready`、事件脉冲或逐事务完成端口。接收端在异步复位传播稳定后或上升沿更新并传播稳定后的同一时间戳读取六路完整值。 | 按名称分别读取 `stream`、`stride`、`berti`、`sms`、`vbop`、`pbop`，保留完整 2 位位型，拒绝缺字段、缺帧、错位、聚合值与原生可报告的未知。真实消费者身份、编码与采样期限由 `OPEN-PARENT-BINDING-01`、`OPEN-PHYSICAL-01` 承接。 |

### 采样与相位约定

`k−` 表示第 k 个实际 `clock` 上升沿之前最后一个稳定快照，包含 `reset`、训练位、四路 valid 和四路 16 位原始 payload；`k+` 表示该上升沿触发的寄存更新及连续输出传播稳定后的读点。异步复位事件单独记录断言、异步稳定和释放，不借用相邻时钟沿代替。

测试环境代驱训练和反馈，只说明这些信号在本层的源端角色，不证明它们就是当前父级的真实输出。每次观察窗口必须结清全部计划输入帧、异步事件和六个具名输出帧；单纯运行结束、六个输出同值、文件名存在或退出码为零都不能替代逐字段比较。

## 等价类、边界与取样

| 行为族 | 候选等价类、边界和历史 | 定向或抽样理由 | 结果域与判据限制 |
|---|---|---|---|
| `G-RESET` | 首次断言、复位高保持、低相位释放；相对候选第 256 高沿比较无复位、纯异步脉冲、单跨沿和双跨沿；单跨沿交叉全无效与 lane 0 payload 320。 | 固定近边界前缀只保留能区分“主清零”“切片未被复位门控”“复位抢占边界”的历史，不枚举任意复位波形宽度；同刻 clock/reset 竞争不纳入合法前态。 | 公开六路帧可规划比较；主状态、切片保留/覆盖和独立复位优先级为 `gap`。 |
| `G-DEMAND` | 连续高到第 257 沿，或 255 高后插 3 低再高；覆盖第 254、255、256 个高样本、低间隔和下一窗口首高；在候选边界前、同、后位置轮换 `0x0`、`0x1`、`0x7` 三类掩码。 | 连续/间断两类历史和三个边界位置足以区分偏一、低拍清零、边界错拍；三位置使用掩码基数代表交叉。16 个掩码身份在 `G-FEEDBACK` 完整定向，避免无意义的 256 沿 × 16 掩码大笛卡尔积。 | 输入账本与公开六路帧为 `planned`；`demandCnt`、`epochEnd` 内部触发、清零和同拍效果为 `gap`。 |
| `G-FEEDBACK` | 16 个 valid 掩码 × 训练高/低共 32 组；逐 lane 的无效 payload 变化与单 lane 有效翻转成对；零估计和非零估计分别交叉 0、1、499、500、501、502、65535。 | 4 位掩码空间很小，完整枚举可保留掩码与 lane 身份；payload 是 64 位大空间，使用单差异配对、阈值两侧、零/最大编码和零估计优先足量代表不同分支，不对全 payload 空间求笛卡尔积。 | 原始输入帧和公开输出帧可规划；切片门控、分支结果、lane 混接和同源阈值语义为 `gap`。 |
| `G-LATENCY` | 四路和 65535、65536、65537、65540；掩码 `0x5` 和连续空沿；双 256 高窗口下，在旧快照 B=400 时构造旧估计 A=199、200、201。 | 四个和值分别区分 16 位截断与移位顺序；混合掩码和空拍区分固定除四、旧切片消费及相位递推；199/200/201 区分严格半降幅与包含等号。只取样能区分代表性错误规则的边界。 | 输入历史、边界标签和公开帧为 `planned`；内部 A/B、除四、快照相位和 `latencyDown` 为 `gap`，不得用 RTL 公式自证。 |
| `G-UPDATE` | 有效复位后的普通沿、近边界、候选边界及复位重叠。非零累积、非活跃、等级变化和公开 `00` 单独追踪。 | 复用公开重置历史验证能从复位到达的零增量链；不构造任意内部前态凑齐分支。当前公开输入没有增量写入路径，不能把有限回放未见到变化当作不可达证明。 | 公开六路帧为 `planned`；内部零链不变量和所有非零/非活跃/等级迁移为 `gap`，内部强写为出域。 |
| `G-DEGREE` | 复位稳定、复位高沿、释放、普通沿、候选边界沿及反馈历史后的稳定帧；逐名称检查六个完整 2 位值。 | 六个输出是当前唯一完整公开观察面，必须逐路、逐位检查；同值 `01` 不能区分通道互换，需消费者合同或独立路由见证。 | 六路可见值和帧完整性为 `planned`；通道身份、消费者编码与预算为 `gap`；输出握手和排队完成为 `na`，因为端口不存在。 |
| `G-INTEGRATION` | 当前父级 producer、父级实例绑定、六个消费者、物理计量及系统请求/完成/取消/重放/刷新/排空/错误恢复。 | 叶块没有对应系统事务端口，不能把这些行为伪装成端口用例；按上游发出、叶块采样和下游消费三段对账，未知项保持缺口。 | 合法性、绑定、物理语义、系统适用性和独立 oracle 为 `gap`；向叶块直接注入系统事务为 `out-of-domain`。 |

大空间未被穷举的包括完整 16 位 payload 空间、多个窗口的任意组合、任意复位/训练/反馈相位组合及其他配置。上述取样只用于验证当前候选规则的判别力；任何新增结果域或外部合同都必须重新分类并补相应一致性检查，不得归入含糊的“其他”。

## 独立 Oracle 与同源风险

本阶段没有 `confirmed` 行为来源。各类 expected 必须分开标注：

- **输入与调度账本**：由计划生成的实际驱动顺序、复位/时钟时间、逐 lane valid 和原始 payload 构成，独立于 DUT 输出读取，可证明“送出了什么”和“在哪个沿采样”，但不证明 producer 的物理合法性或设计正确。
- **公开输出候选值**：六路具名 2 位值可在引脚完整观察。复位后 `2'b01` 等待检查值来自当前 RTL 的 `P-RESET`/`P-DEGREE` 推断表征，只适用于已经有效复位且未引入内部强写的历史，不是独立产品 oracle。
- **内部候选标签**：`demandCnt`、切片、`latencyAvg`、`latencyLastEpoch`、`latencyDown`、增量链、`active` 与 `level` 的手算值只用于设计有区分力的激励和检查器自检。它们与 RTL 同源，存在复制同一错误规则的风险；没有允许的内部观察、独立性质或批准策略时不得据此关闭行为，矩阵保持 `gap`。
- **代表性错误对照**：窗口偏一、把 500 误判为 `>500`、把严格半降幅误判为 `>=`、忽略 16 位回卷、按有效 lane 数除、错误清零切片、交换 lane、漏一个输出通道或错位采样，均应与正确候选产生不同输入账本或候选标签。错误对照只证明验证设施具有区分力，不证明 RTL 正确。
- **观察禁止项**：不读取 DUT 内部状态作为 expected，不把内部强写或随机初始化当作有效复位前态，不以六路同为 `01` 推导窗口、切片或等级正确，不用同值通道对调制造身份证据。

每个场景的完成义务必须同时结清计划输入帧、计划输出帧和所有注明的事件相位。`active` 只表示本阶段可据此进入后续实现和运行，不表示 PASS；`deferred` 表示独立依据或场景前提缺失，必须写明关闭条件；`out-of-domain` 必须给出承接范围和排除依据。

## 行为族 × 结果域矩阵

| 行为族 | 正常公开观察域 | 边界/并发域 | 独立语义或不可见状态域 | 不适用或出域 |
|---|---|---|---|---|
| `G-RESET` | planned：`SC-RESET-START` | planned：`SC-RESET-BOUNDARY` | gap：复位优先级、主状态和四路切片初值，见 `OPEN-OBSERVABILITY-01`、`OPEN-ORACLE-01` | out-of-domain：与时钟严格同刻的复位竞争和物理 recovery/removal，交由 `OPEN-PROTOCOL-01` 与父级复位合同 |
| `G-DEMAND` | planned：`SC-DEMAND-WINDOW`、`SC-DEMAND-WAIT` | planned：第 256 高、低间隔、边界前后掩码交叉和复位抢占 | gap：`demandCnt`、`epochEnd` 偏一与清零，见 `OPEN-POLICY-01`、`OPEN-OBSERVABILITY-01` | na：逐笔 ready/完成回执，端口不存在 |
| `G-FEEDBACK` | planned：`SC-FEEDBACK-MASK`、`SC-FEEDBACK-THRESHOLD` | planned：全 16 掩码、无效 payload 保持、零/非零估计阈值边界、训练和复位并发 | gap：四路切片值、门控与阈值分支，见 `OPEN-POLICY-01`、`OPEN-OBSERVABILITY-01` | gap：真实 producer 合法域和物理延迟定义，见 `OPEN-PROTOCOL-01`、`OPEN-PHYSICAL-01` |
| `G-LATENCY` | planned：`SC-LATENCY-WRAP`、`SC-LATENCY-MIX` | planned：`SC-LATENCY-HALF` 双窗口和 199/200/201 对照 | gap：模和、固定除四、旧快照、严格半降幅及内部结果 | out-of-domain：物理时间、预算和性能效果，交由 `OPEN-PHYSICAL-01` |
| `G-UPDATE` | planned：`SC-UPDATE-ZERO-HISTORY` | planned：普通沿、候选边界和复位重叠 | gap：零增量链、非零增量、非活跃、等级变化和 `00` 可达性，见 `OPEN-REACH-01` | out-of-domain：内部寄存器强写，见 `SC-OOD-FORCED-STATE` |
| `G-DEGREE` | planned：`SC-DEGREE-FRAMES` | planned：复位、释放、普通和边界后完整帧 | gap：同值通道身份、消费者编码和预算语义 | na：输出 valid/ready 握手、排队完成或超时，端口不存在 |
| `G-INTEGRATION` | gap：当前父级发出、叶块采样和消费者读取无法在后续运行前确认 | gap：复位/时钟来源与实际父级绑定，见 `OPEN-PARENT-BINDING` | gap：独立 oracle、系统适用性与当前环境证据 | out-of-domain：在叶块直接发起系统请求、取消、刷新或完成事务 |

## 场景与结果矩阵

下列 YAML 是待执行计划。`status: active` 的场景可在后续阶段实现和运行，`planned` 不是 PASS；所有尚未执行的内部语义、独立 oracle、系统适用性和环境证据均保持 `gap` 或 `deferred`，未确认项不得因工作流结束而改写为通过。

```yaml
kind: verification
dut: prefetch_controller
behavior_matrix:
- scenario: SC-RESET-START
  outcome: 异步断言、复位高沿、释放及恢复后的六路公开帧
  status: planned
- scenario: SC-RESET-START
  outcome: 主状态与四片切片的逐项初值
  status: gap
  reason: 六路公开值均为 01 无法区分主寄存器是否分别清除、切片是否被错误门控或复位分支是否漏项；需允许内部观察、独立性质或批准复位合同，见 OPEN-OBSERVABILITY-01 与 OPEN-ORACLE-01。
- scenario: SC-RESET-BOUNDARY
  outcome: 边界前复位、单/双跨沿及纯异步/无复位公开帧
  status: planned
- scenario: SC-RESET-BOUNDARY
  outcome: 复位清零优先级与切片在复位高沿的保留或覆盖
  status: gap
  reason: 释放后 A=0 或 80 仅为当前 RTL 手算标签，六路公开输出无法区分复位抢占计数边界、切片未门控保留或末次输入覆盖；关闭需独立复位合同和允许观察或结构性质。
- scenario: SC-DEMAND-WINDOW
  outcome: 连续/间断历史第254、255、256高及下一窗口首高的公开帧
  status: planned
- scenario: SC-DEMAND-WINDOW
  outcome: demandCnt/epochEnd 的偏一、低拍保持与同拍反馈效果
  status: gap
  reason: 输入重数只能产生候选边界标签，demandCnt 与 epochEnd 无公开端口；需批准窗口策略及可区分内部观察或性质，见 OPEN-POLICY-01 与 OPEN-OBSERVABILITY-01。
- scenario: SC-DEMAND-WAIT
  outcome: 255 高等待组与单差异第 256 高对照的输入和公开帧
  status: planned
- scenario: SC-DEMAND-WAIT
  outcome: 无公开回执时内部等待与候选边界更新的区分
  status: gap
  reason: 等待组与正对照在六路输出上预计同值，缺少内部边界观察；需 OPEN-OBSERVABILITY-01 的允许观察或独立状态不变量先到位。
- scenario: SC-FEEDBACK-MASK
  outcome: 16 掩码×训练位及逐 lane 无效 payload/有效翻转对照的输入和公开帧
  status: planned
- scenario: SC-FEEDBACK-MASK
  outcome: 有效门控、lane 身份与四路切片写入分支
  status: gap
  reason: 四份切片没有导出，公开六路恒为 01 不能区分正确门控、单 lane 混接或错误无效 payload 保持；需独立合法域、可区分观察或性质。
- scenario: SC-FEEDBACK-THRESHOLD
  outcome: 零/非零估计×0、1、499、500、501、502、65535 历史及公开帧
  status: planned
- scenario: SC-FEEDBACK-THRESHOLD
  outcome: 零估计直写优先与严格大于 500 分支的内部结果
  status: gap
  reason: 候选切片值只在当前 RTL 公式下可手算，与 RTL 同源；无独立阈值合同和内部观察，见 OPEN-POLICY-01、OPEN-OBSERVABILITY-01 与 OPEN-ORACLE-01。
- scenario: SC-LATENCY-WRAP
  outcome: 四路和 65535、65536、65537、65540 的输入回放和公开帧
  status: planned
- scenario: SC-LATENCY-WRAP
  outcome: 16 位模截断、移位顺序与 latencyAvg 实际值
  status: gap
  reason: 公开端口不导出 latencyAvg，六路输出无法区分先模加再右移、无截断求和或逐路移位等候选错误；需独立算术合同及可区分观察。
- scenario: SC-LATENCY-MIX
  outcome: 掩码 0x5、固定四分之一和连续空沿的输入回放与公开帧
  status: planned
- scenario: SC-LATENCY-MIX
  outcome: 逐槽跨沿、固定分母与空拍递推的内部值
  status: gap
  reason: 需观察四槽与 A 的相位变化才能区分旧片消费、按有效 lane 数除或空拍冻结；当前由 OPEN-POLICY-01 与 OPEN-OBSERVABILITY-01 承接。
- scenario: SC-LATENCY-HALF
  outcome: 双 256 高窗口与 199/200/201 严格半降幅对照的输入和公开帧
  status: planned
- scenario: SC-LATENCY-HALF
  outcome: latencyLastEpoch 快照与严格半下降谓词的实际结果
  status: gap
  reason: latencyAvg、latencyLastEpoch 与 latencyDown 均不导出，且 active=1 的零增量路径掩盖谓词对公开输出的影响；缺少独立策略和内部观察。
- scenario: SC-UPDATE-ZERO-HISTORY
  outcome: 复位后普通、候选边界与复位重叠的六路公开帧
  status: planned
- scenario: SC-UPDATE-ZERO-HISTORY
  outcome: 零增量链、active/level 初值与稳态不变量
  status: gap
  reason: 当前候选仅由 RTL 静态读写推导，公开输入没有增量写入路径；独立策略及当前闭包的结构证明尚未提供，见 OPEN-REACH-01 与 OPEN-OBSERVABILITY-01。
- scenario: SC-UPDATE-ZERO-HISTORY
  outcome: 非零增量、非活跃、等级变化与公开 00 状态迁移
  status: gap
  reason: 有限公开回放未观察到变化不等于不可达；需从有效复位出发的公开见证或精确状态约束证明，禁止内部强写补证。
- scenario: SC-DEGREE-FRAMES
  outcome: 各稳定相位六个具名端口完整 2 位值与帧完整性
  status: planned
- scenario: SC-DEGREE-FRAMES
  outcome: 同值通道路由身份、消费者编码和预算语义
  status: gap
  reason: 六路当前同值，逐名相等无法检出低位通道互换，也没有当前基线消费者合同；需独立路由见证或消费者语义，见 OPEN-PARENT-BINDING 与 OPEN-PHYSICAL-01。
- scenario: SC-DEGREE-FRAMES
  outcome: 输出 valid/ready 握手、排队完成或超时
  status: na
  reason: 六个 degree 均为连续 2 位电平，叶块没有响应 valid/ready、接受或完成端口；本层只承担固定稳定点的电平比较。
- scenario: SC-OPEN-PROTOCOL
  outcome: 当前基线 producer 合法域与合法/非法成对历史
  status: gap
  reason: 缺少发布基线训练、四路反馈、clock 与 reset 的 producer 合同和真实发出记录；端口压力不能替代生产合法性证据。
- scenario: SC-OPEN-PARENT
  outcome: 源、叶块引脚及六路消费者绑定
  status: gap
  reason: 当前输入未提供同基线 Prefetcher 实例连线、clock/reset 来源和消费者采样路径；旧 commit 连接结论不得沿用。
- scenario: SC-OPEN-PHYSICAL
  outcome: 16 位延迟计量与 2 位 degree 的物理和预算含义
  status: gap
  reason: 端口只给原始无符号位型和控制码，缺少计量起止、单位、特殊编码及消费者预算合同；需测量与消费者负责人提供独立定义。
- scenario: SC-OPEN-POLICY
  outcome: 窗口、阈值、算术、快照与等级策略的独立裁决
  status: gap
  reason: 当前 P-* 仅由 RTL 推断；需设计负责人提供批准的 256 样本窗口、500 阈值、模回卷、固定除四、严格半降幅与等级迁移条款及正反算例。
- scenario: SC-OPEN-REACH
  outcome: 公开可达、仅内部强写可达与不可达状态的逐项分类
  status: gap
  reason: 尚未取得当前闭包从有效复位出发的公开见证或精确结构证明；需分别裁决零增量、非零增量、非活跃、等级变化和 00。
- scenario: SC-OPEN-APPLICABILITY
  outcome: 系统流控、完成、取消、重放、刷新、排空与错误恢复的适用性和承接层
  status: gap
  reason: 叶块没有对应端口，不能据此认定不适用；需系统/集成负责人给出责任矩阵和当前基线承接证据。
- scenario: SC-OPEN-OBSERVABILITY
  outcome: 内部状态、跨沿相位与同值通道错误的可区分性
  status: gap
  reason: 公开面只有输入与六个恒值候选输出，无法区分窗口偏一、切片保留、A/B/谓词错误或通道互换；需允许内部观察、结构性质或消费者不敏感证明。
- scenario: SC-OPEN-ORACLE
  outcome: 独立 expected、模型自检与代表性错误算法鉴别
  status: gap
  reason: 缺少独立于当前 RTL 的期望来源；需批准合同或独立算例，并用错误算法与真实 DUT 同轮比较证明 checker 鉴别力。
- scenario: SC-OPEN-ENV
  outcome: 当前基线受管构建、真实 fixture、seed、nodeid 与运行原件
  status: gap
  reason: 本阶段不构建也不运行；后续必须按登记单文件配方生成新 native 包并核对输入摘要、加载入口、种子、波形和覆盖，不能沿用旧收据。
- scenario: SC-OOD-FORCED-STATE
  outcome: 通过内部强写构造非零或非活跃前态
  status: out-of-domain
  reason: 叶块公共接口没有状态加载端口；内部强写属于白盒诊断，不能作为公开事务或公开可达见证，相关义务由 SC-OPEN-REACH 承接。
- scenario: SC-OOD-SYSTEM-TRANSACTION
  outcome: 在叶块直接发起系统请求、取消、刷新、排空或完成事务
  status: out-of-domain
  reason: 叶块端口无法表示这些系统事务或结果；它们在系统层承接，适用性由 SC-OPEN-APPLICABILITY 继续裁决。
scenarios:
- id: SC-RESET-START
  requirement: P-RESET
  stimulus: 测试时钟源保持 clock 低相位稳定，复位源在两个时钟沿之间把 reset 从 0 拉到 1；等待异步复位传播稳定后，在 reset=1、io_isDemandTrain=0、四路 dataRefill_valid 全为
    0 的条件下产生一个实际上升沿；随后在低相位释放 reset，再产生两个训练低、反馈全无效的正常上升沿。复位前不比较未知低位。
  expected: 异步断言稳定点、复位高沿稳定点、释放稳定点及两个正常沿稳定点，六个具名输出各自按完整 2 位值检查为候选 2'b01；主状态、当前估计、上一窗口快照、增量链与切片初值分别记为内部候选标签，不声称已由公开端口分辨。所有期望值均来自当前
    P-RESET/P-DEGREE 推断表征。
  oracle: 输入/复位/沿序由计划账本独立对账；2'b01 公开候选值来自当前 RTL 的 P-RESET 与 P-DEGREE，不是确认合同。主状态逐项清零、切片未被异步清零及复位时序合法性存在同源风险，保持 OPEN-POLICY-01、OPEN-OBSERVABILITY-01
    与 OPEN-ORACLE-01 缺口。
  completion: 在每个列出的稳定点同时记录全部输入和六个输出各 2 位值，逐字段比较并报告缺采、多采或错相位；主状态和切片初值只能作为另需观察的 gap，不能借六路同为 01 关闭。
  status: active
- id: SC-RESET-BOUNDARY
  requirement: P-RESET
  stimulus: 从公共复位前缀开始累计 255 个实际训练高沿，形成近边界前态。分叉历史包括：无复位继续到候选第 256 高沿；第 255 高后、候选第 256 高前在低相位断言又释放的零跨沿纯异步脉冲；在候选第 256 高沿前保持 reset=1
    并跨一个上升沿，反馈全无效或仅 lane 0 valid 且 payload=320；以及让 reset 跨两个高沿后释放，第二沿反馈全无效。所有 reset 变化避开与 clock 同刻竞争。
  expected: 公开候选：所有历史在每个稳定点六路仍为 2'b01。内部候选标签：无复位和纯异步组在末次 lane 0=320 后下一正常沿得到 A=80；单跨沿全无效组释放后 A=0；单跨沿 lane 0=320 组因切片过程不直接受
    reset 异步清零，在复位高沿写入 320，释放后首沿 A=80；双跨沿组第二高沿用旧 A=0 覆盖为 0，释放后 A=0。这些 A/切片数字仅为当前 RTL 手算，不进入公开 PASS 判据。
  oracle: 复位断言、释放和 255/256 高样本由输入时间账本核对；公开 2'b01 与 A=0/80 标签来自 P-RESET、P-FEEDBACK、P-LATENCY 的当前 RTL 推断，存在同源风险。复位优先级、切片独立时钟过程和边缘合法性由
    OPEN-PROTOCOL-01、OPEN-OBSERVABILITY-01、OPEN-ORACLE-01 承接。
  completion: 逐历史记录异步断言和释放时刻、是否跨沿及跨沿数，核对全部训练高样本和反馈输入帧；在释放及后续至少两个正常沿比较六路完整值，并单列主状态清零与切片保留的内部缺口。
  status: active
- id: SC-DEMAND-WINDOW
  requirement: P-DEMAND
  stimulus: 从公共复位前缀后分两种训练生产者历史：连续 257 个实际高沿；以及 255 个高沿、3 个低沿、再 2 个高沿。需求生产者在每个 clock 上升沿前稳定 io_isDemandTrain。反馈生产者在候选边界前、同、后三个物理沿轮换掩码
    0x0、0x1、0x7，使两类历史各覆盖三位置×三类掩码；四路 payload 按 lane 0..3 固定为 40、80、120、160，其余沿反馈全无效。
  expected: 输入账本给出连续组第 256 个高样本位于物理第 256 沿，间断组第 256 个高样本位于物理第 259 沿；并标记第 254、255、256 高、低间隔和下一窗口首高。公开候选在每个稳定点六路均为 2'b01。demandCnt、epochEnd、清零和同拍反馈对内部状态的影响只作候选标签，不能从公开六路分辨偏一或清零错误。
  oracle: 二值训练样本、物理沿和反馈 lane/payload 由输入计划独立对账；候选边界与 2'b01 来自当前 P-DEMAND/P-DEGREE 推断。内部边界策略没有独立条款，保持 OPEN-POLICY-01、OPEN-OBSERVABILITY-01
    与 OPEN-ORACLE-01 缺口。
  completion: 逐沿核对全部输入帧，分别标出第 254、255、256 个高样本、低位等待和下一窗口首高；在候选边界前、同、后及下一组首高稳定点比较六路完整 2 位值，并保留内部未观察项。
  status: active
- id: SC-DEMAND-WAIT
  requirement: P-DEMAND
  stimulus: 从 255 个训练高沿后接 3 个训练低沿的共同前缀分叉。等待组在原定候选第 256 高的分支沿继续保持 io_isDemandTrain=0，并在下一沿也保持低；正对照只在分支沿把训练位改为高，下一沿恢复低。两组此前输入与四路反馈完全相同且全无效。
  expected: 输入账本显示等待组仍只有 255 个高样本，正对照在分支沿得到候选第 256 个高样本；两组公开候选六路均为 2'b01。该单比特差异用于验证回放确实从等待分支走到候选边界，但没有硬件逐笔回执或公开称边界已发生的端口。
  oracle: 共同前缀、唯一分叉位和候选高样本由输入账本核对；2'b01 与边界解释来自当前 P-DEMAND 推断。真实等待语义与内部计数效果仍是 OPEN-POLICY-01、OPEN-OBSERVABILITY-01 与 OPEN-ORACLE-01
    的缺口。
  completion: 确认两组前缀逐样本一致、仅分支训练位不同；记录分支沿、下一沿及后续恢复沿的完整输入和六路输出帧，把等待组单列，不将候选边界标签当作已执行的硬件完成回执。
  status: active
- id: SC-FEEDBACK-MASK
  requirement: P-FEEDBACK
  stimulus: 每次从公共复位前缀开始。在首个正常反馈沿，四路生产者覆盖 16 个 valid 掩码 0x0 到 0xF 与训练位低/高共 32 组，四路 payload 按 lane 依次为 40、80、120、160；其后两个沿反馈全无效。对每个掩码另做配对：先只把一个原本无效
    lane 的 payload 改为 65535，再保持该 payload 但只置该 lane valid；同时保留全无效时四个无效 payload 同改的对照。
  expected: 输入账本完整保留 32 组掩码、训练位、lane 身份和原始 payload，并验证每对只改变预定字段。当前候选在旧 A=0 时对每个 valid lane 直写其 payload，对无效 lane 写旧 A=0；无效
    payload 变化不改有效分支，单 lane valid 翻转只改变该 lane 候选切片；下一空沿用四份旧切片的 16 位模和右移两位，公开六路始终为 2'b01。切片数值只作同源候选标签。
  oracle: 掩码、训练位、lane 和 payload 由输入账本独立核对；门控分支、切片写入和 2'b01 来自当前 P-FEEDBACK/P-DEGREE 推断。独立合法域、阈值/门控策略和内部判别力仍由 OPEN-PROTOCOL-01、OPEN-POLICY-01、OPEN-OBSERVABILITY-01
    与 OPEN-ORACLE-01 承接。
  completion: 对每个掩码与配对逐帧结清原始输入、后续两个空沿和六个输出完整值，并核对配对差异位置；检查器应能指出任何单 lane、单掩码或单沿错误，但内部切片与合法并发仍保留 gap，不能以 32 组公开回放关闭 P-FEEDBACK。
  status: active
- id: SC-FEEDBACK-THRESHOLD
  requirement: P-FEEDBACK
  stimulus: 分零估计和非零估计两组。零估计组从公共复位前缀后在刺激沿令四路全有效且同为 V，V 取 0、1、499、500、501、502、65535，随后三个沿全无效。非零估计组先令四路全有效且均为 400，下一沿全无效以建立 A=400，再令四路全有效且同为上述每个
    V，随后两个沿全无效。训练保持低，所有 lane 原始位型逐拍记录。
  expected: 输入账本核对每拍的 valid 与原始 V。当前候选标签：零估计组在刺激沿把四切片直接写为 V，不因 V>500 先被阈值拦截；次沿 A=((4*V) mod 2^16)>>2，即 V 为 0、1、499、500、501、502
    时 A 分别为原值，V=65535 时 A=16383，同时切片写旧 A=0；再沿 A=0、切片写前一拍 A；下一空沿再把该值经固定模和右移送回 A。非零估计组在刺激前沿 A=400；V<=500 时切片候选为 floor((400+V)/2)，即
    0 和 1 得 200、499 得 449、500 得 450；V>500 即 501、502、65535 时切片保持 400；公开六路所有稳定点均为 2'b01。
  oracle: 阈值三点、零/最大编码及前置 400 由输入账本建立；上述内部数字仅由当前 P-FEEDBACK 与 P-LATENCY 手算，和 RTL 同源。零估计优先与严格大于 500 的独立策略、切片可观察性分别由 OPEN-POLICY-01、OPEN-OBSERVABILITY-01、OPEN-ORACLE-01
    保持开放。
  completion: 覆盖每个 V 的零与非零前态，逐沿记录完整输入和六路输出，直到至少一个后续空沿；对照候选切片标签检查刺激相位和错误规则，但不得用公开 01 代替内部阈值比较。
  status: active
- id: SC-LATENCY-WRAP
  requirement: P-LATENCY
  stimulus: 从公共复位前缀开始在首个反馈沿令四路全有效，lane 1、2、3 均为 16384，lane 0 依次取 16383、16384、16385、16388，形成四路原始整数和 65535、65536、65537、65540；之后两个沿四路全无效，训练保持低。
  expected: 输入账本确认每个和值和 lane 身份。当前候选将四片 16 位模加后逻辑右移两位，因此下一沿 A 候选分别为 16383、0、0、1，再下一空沿 A 候选为 0；公开六路每个稳定点均为 2'b01。若中间和未按 16
    位截断，65536 会得到 16384；若先逐路缩位再相加，也会在边界给出不同值，这些只用于区分候选规则。
  oracle: 原始 payload 和和值由输入账本独立计算；模加、移位顺序、A 标签和 2'b01 来自当前 P-LATENCY/P-DEGREE 推断，不是独立算术合同。回卷、舍入和 16 位语义仍由 OPEN-POLICY-01、OPEN-OBSERVABILITY-01
    与 OPEN-ORACLE-01 承接。
  completion: 对每个和值重放完整四路输入，标出切片写入沿、A 消费沿及末尾空沿，逐点比较六路完整值并记录输入账本；内部 A 端点保持 gap，不能以公开 01 宣称模和已验证。
  status: active
- id: SC-LATENCY-MIX
  requirement: P-LATENCY
  stimulus: 从公共复位前缀后按七个实际沿回放：沿 1 仅 lane 0 valid 且 payload=400，其余无效；沿 2 全无效；沿 3 掩码 0x5，lane 0..3 原始 payload 为 500、65535、501、40；沿
    4 到 7 全无效。训练保持低，每个沿在上升沿前稳定。
  expected: 当前候选标签：沿 2 后 A=100；沿 3 取旧 A=100 写切片 300、100、100、100，因为 lane 0 求平均 300、lane 1 无效写旧 A、lane 2 因 501>500 保持旧 A、lane
    3 无效写旧 A；沿 4 后 A=(300+100+100+100)>>2=150；沿 5 至 7 在固定除四和连续空拍写旧 A 的规则下 A 依次为 0、150、0。公开六路每个稳定点为 2'b01。
  oracle: 沿序、掩码和原始 payload 由输入账本核对；A 与切片数字由当前 P-LATENCY/P-FEEDBACK 手算，存在同源风险。固定除四、旧切片消费和空拍递推的独立性由 OPEN-POLICY-01、OPEN-OBSERVABILITY-01
    与 OPEN-ORACLE-01 承接。
  completion: 记录沿 1 到 7 的完整输入和每个稳定点六路输出，结清 0x5 掩码的逐 lane 写入、沿 4 的旧片消费以及三个空沿相位；内部 A 递推仍为 gap。
  status: active
- id: SC-LATENCY-HALF
  requirement: P-LATENCY
  stimulus: 从公共复位前缀开始运行两个各含 256 个训练高沿的窗口。第一窗口前两沿四路全有效且同为 400，其余至第 256 高沿反馈全无效，使候选边界保存 B=400。第二窗口从 A=400、切片全 400、B=400 出发：用全
    lane 同为 0 后一空沿构造 A=200，用同为 2 后一空沿构造 A=201，用 0、空沿、198、空沿构造 A=199；随后用无效反馈使 A 在目标值和 400 之间交替，并通过一个训练低空沿调整相位，使第 256 个高沿恰在沿前
    A 为目标值 199、200 或 201 时发生。
  expected: 输入账本核对两个窗口各 256 个高训练样本、三步前态构造以及第二个候选边界沿。当前候选以 B=400 计算 16 位差：A=199 时差 201 严格大于 floor(400/2)=200，latencyDown=true；A=200
    时差 200 不大于 200，false；A=201 时差 199 不大于 200，false。边界后候选保存 B=目标 A，公开六路仍为 2'b01；谓词不改变当前 pe=0、active=1 历史下的公开输出。
  oracle: 双窗口输入、低拍相位和目标 A 前态由输入账本对账；严格半降幅手算和 2'b01 来自当前 P-LATENCY/P-DEGREE 推断，与 RTL 同源。独立快照策略、严格比较和内部可观察性仍由 OPEN-POLICY-01、OPEN-OBSERVABILITY-01
    与 OPEN-ORACLE-01 承接。
  completion: 逐沿核对两个 256 高窗口、所有前态构造沿和相位调整低沿，在首个边界、第二边界前后及恢复沿比较六路完整值；内部 A/B/latencyDown 保持 gap，不把公开 01 当作谓词验证。
  status: active
- id: SC-UPDATE-ZERO-HISTORY
  requirement: P-UPDATE
  stimulus: 从公共复位前缀开始，复用公开输入历史覆盖普通空闲沿、连续训练至候选边界、255 高后低拍等待、近边界复位抢占和复位释放后恢复。所有训练、四路 valid 与原始 payload 均在上升沿前稳定，不施加强制内部状态写入。
  expected: 当前候选在有效复位后把增量切片、增量和、累积量与等级置零并把 active 置一；由于公开输入没有向增量切片写入非零的路径，普通沿与候选边界沿的候选内部状态保持 pe=0、active=1、level=0，六路公开输出在全部稳定点为
    2'b01。该零链和 active/level 不变量只作当前 RTL 推断，不由有限回放证明永久不可变。
  oracle: 输入沿序和公开六路值由输入账本与 P-UPDATE/P-DEGREE 推断核对；零增量链、active/level 不变量与非零迁移缺少独立策略、当前闭包可达性证明和内部观察，保持 OPEN-POLICY-01、OPEN-REACH-01、OPEN-OBSERVABILITY-01
    与 OPEN-ORACLE-01 缺口。
  completion: 逐沿结清复位、普通、等待、候选边界和恢复历史的输入与六路输出帧；另行保留内部零链和所有非零/非活跃/等级路径的 gap，不以未见改变宣称不可达。
  status: active
- id: SC-DEGREE-FRAMES
  requirement: P-DEGREE
  stimulus: 复用公共复位前缀、复位高跨沿、低相位释放、两个正常空闲沿、候选边界前一沿与同沿以及反馈有效历史。接收端在异步复位传播稳定后、每个上升沿更新和连续赋值传播稳定后的同一时间戳读取六个具名输出，不假设存在 valid、ready
    或完成脉冲。
  expected: 每个计划稳定点按端口名分别读取 streamDegree、strideDegree、bertiDegree、smsDegree、vbopDegree、pbopDegree 的完整 2 位值；当前候选在有效复位及这些公开历史下六个值均为
    2'b01，高位必须为 0、低位必须为 1。比较器必须把六路作为完整帧逐名比较，能报告缺字段、缺帧、错位、单端口位翻转或未知值。
  oracle: 17 个端口名称、方向与宽度来自当前 RTL 签名；六个 2'b01 来自 P-RESET/P-DEGREE 推断表征，不是消费者合同。同值通道互换、00 可达性、消费者编码和预算语义仍由 OPEN-PARENT-BINDING、OPEN-PHYSICAL-01、OPEN-REACH-01
    与 OPEN-OBSERVABILITY-01 承接。
  completion: 在每个计划相位取得同一时间戳的六路完整值并逐项比较，记录额外采样和比较路径错误对照；本层完成义务止于可见电平帧，不等待不存在的握手或完成，亦不宣称通道身份已证明。
  status: active
- id: SC-OPEN-PROTOCOL
  requirement: OPEN-PROTOCOL-01
  stimulus: 等待接口负责人提供当前基线训练、四路反馈、clock 与 reset 的父级 producer 路径、合法域和发射时序，再按合同选择只改变连续高、同拍掩码、16 位 payload、无效 lane 位型或复位相位之一的合法/非法成对历史，并在叶块上升沿前采样全部输入。
  expected: 对每对历史依据独立 producer 合同区分合法与非法，并定义复位释放后的首个合法恢复样本；当前只能记录端口可表达压力，不能宣称生产可达或正常功能反例。
  oracle: 尚无当前基线 producer 合同和真实发出记录；必须把新批准输入登记为启动来源后才能建立独立 expected，不能引用旧 commit 或端口波形自证。
  completion: 关闭条件是把生产者发出记录与叶块 clock 上升沿前的 reset、训练、四 valid 和四 payload 逐事务对齐，并覆盖正常、并发、无效 payload、复位断言/释放和恢复；资料缺失时保持 deferred，不降低为端口回放替代。
  status: deferred
  reason: 缺少当前基线父级 producer 的合法输入域和时序合同，无法裁决哪些端口压力具有生产合法性。
- id: SC-OPEN-PARENT
  requirement: OPEN-PARENT-BINDING
  stimulus: 等待父级负责人提供 public-9b0eeb0a5 / DefaultConfig 下 Prefetcher 实例、clock/reset 源、训练与四路反馈连接、六个 degree 消费者的当前层次和采样路径；随后安排能区分
    lane 身份与六路通道身份的公开历史。
  expected: 11 个输入源、6 个输出接收者和所有采样相位按当前基线连接逐项一致；同值输出只有在存在可区分路由或消费者证据时才能关闭身份义务。
  oracle: 当前仅有叶块端口，无同基线父级连线或消费者合同；必须提供当前基线材料，旧基线 wire 结论不作为依据。
  completion: 逐条对齐源信号、叶块引脚、消费者读取沿和转换，并在可区分历史中核对 lane 与通道身份；证据缺失时保持 deferred。
  status: deferred
  reason: 缺少当前基线父级实例层次、pin 绑定和六个 degree 消费者映射。
- id: SC-OPEN-PHYSICAL
  requirement: OPEN-PHYSICAL-01
  stimulus: 等待测量与消费者负责人定义 16 位反馈 latency 的计量起点、终点、单位、特殊编码，以及六路 2 位 degree 的预算或控制含义；选取会在不同单位或舍入下产生不同结果的反馈样本和消费者动作。
  expected: 原始 16 位位型正确映射为已批准物理延迟，六个 degree 的编码、生效时刻和消费效果由独立合同裁定；不能由当前 RTL 阈值数字本身推断物理含义。
  oracle: 尚无物理计量、特殊编码或消费者合同；需要外部独立定义和边界样例。
  completion: 把原始输入、物理量、下游采样时刻和动作绑定到同一事务批次，并逐字段对照批准合同；缺项保持 deferred。
  status: deferred
  reason: 当前端口不包含物理单位、计量边界或预算语义，设计与系统负责人尚未提供独立合同。
- id: SC-OPEN-POLICY
  requirement: OPEN-POLICY-01
  stimulus: 等待设计负责人提供适用于当前 DefaultConfig 的批准算法，选择能区分 256 样本窗口偏一、500 阈值等号、零估计优先、门控/截断/16 位回卷、固定除四、严格半降幅以及 active/level 迁移的错误规则对照历史，并规定沿前/沿后相位。
  expected: 用独立条款和正反算例得到窗口、切片、A/B、latencyDown、累积、active 与 level 的批准预期；当前 RTL 手算只能作为候选表征，不能充当正确性 oracle。
  oracle: 等待批准的算法条款、适用配置和可定位正反算例；取得后须登记为启动输入，不能以本轮文档或旧基线结论替代。
  completion: 逐规则保存独立 expected、代表性错误算法、允许的公开或内部观察及其相位，证明错误算法被拒绝且真实 DUT 同轮比较；缺依据时保持 deferred。
  status: deferred
  reason: 缺少独立算法条款，公开六路值无法裁决内部策略，当前 P-DEMAND、P-FEEDBACK、P-LATENCY 与 P-UPDATE 只保留 inferred 表征。
- id: SC-OPEN-REACH
  requirement: OPEN-REACH-01
  stimulus: 在当前 RTL/config、有效复位和公开输入范围内，分别追踪非零增量、非活跃、等级变化与公开 00 的状态历史，同时另行检查是否需要精确状态约束或结构证明；不得用强制内部写、随机初始化和旧基线不变量代替合法前态。
  expected: 四类状态各自得到公开可达见证、仅内部强写可达或由当前闭包约束证明不可达的明确分类；未完成分类的项目保持 open。
  oracle: 需要当前源码绑定的精确状态集合、合法输入约束和结构证明，或从有效复位起可重放的公开见证；有限端口回放和 RTL 零增量公式只是待证线索。
  completion: 逐项记录约束、构建、初态、证明范围和见证的首个变化沿及六路原始输出；没有证据的项目不关闭，并在后续阶段重新对当前签名构建核对。
  status: deferred
  reason: 当前未提供当前闭包的受约束可达性证明或真实公开见证，不能从有限回放判断不可达，也不能 constexpr 内部强写补证。
- id: SC-OPEN-APPLICABILITY
  requirement: OPEN-APPLICABILITY-01
  stimulus: 等待系统/集成负责人给出当前聚合 DUT 的流控、逐事务完成、取消、重放、刷新、排空和错误恢复责任矩阵，按事务身份关联本叶块实际输入采样与连续 degree 输出，以及父级或外部承接层的观察点。
  expected: 每项系统义务都得到适用、不适用或由外部层承接的明确决定，并规定许可、取消优先级、完成期限和禁止副作用；叶块缺少对应端口只说明本层不实施，不证明系统不适用。
  oracle: 等待系统层独立合同和承接证据；叶块连续输出没有逐事务终态，不能单独裁决系统完成。
  completion: 由系统/集成层在实际接受、取消、刷新、恢复或完成点逐义务对账并与叶块输入输出窗口关联；缺少决定或承接证据时保持 deferred。
  status: deferred
  reason: 系统适用性及承接责任尚未确认，当前叶块端口不存在对应请求、完成、取消、刷新或错误事件。
- id: SC-OPEN-OBSERVABILITY
  requirement: OPEN-OBSERVABILITY-01
  stimulus: 为窗口偏一、切片门控/保留、固定除四、旧/新估计、严格半降幅、零增量、等级迁移和同值通道互换分别构造内部或身份不同的成对历史；在允许时取得精确内部信号观察、结构性质或消费者不敏感证明。
  expected: 每项内部或身份差异都有允许的观察路径、适用结构性质或明确消费者不敏感范围，且在同一相位对齐沿前输入、沿后六路公开值和内部候选状态；禁止读取 DUT 内部作为 expected 或同值对调凑证。
  oracle: 当前公开面只有 11 个输入和 6 个连续 2 位输出；端口现状不构成不适用证据，必须取得独立消费者合同、允许内部观察或当前源码绑定性质。
  completion: 逐项列出可区分反例、首个差异相位、允许观察层级和残余；无依据的项目保持 deferred，后续运行只能签核已观察范围。
  status: deferred
  reason: 窗口、切片、估计、谓词、增量链、等级与通道身份均无公开导出，缺少允许的内部观察或独立性质/消费者合同。
- id: SC-OPEN-ORACLE
  requirement: OPEN-ORACLE-01
  stimulus: 取得独立接口/策略合同和批准算例后，从公开输入历史构造不读取 DUT 内部状态的 expected；再以合法正例和至少一个代表性错误算法在同一比较路径上自检，随后在真实 native DUT 上逐节点比较。
  expected: 合法正例结清全部预定义输入和输出义务，错误算法在窗口、阈值、回卷、严格半降幅、lane 或通道等指定位置产生首差；模型自检只证明设施可区分，硬件正确性须由独立依据和真实运行共同建立。
  oracle: 当前没有独立于 RTL 的合同、批准算例或独立模型；需设计负责人提供批准材料，并对真实 DUT 的构建、seed、nodeid、波形和覆盖做同轮绑定。
  completion: 保存独立来源、条件与适用范围，记录 expected 读取路径、错误算法拒绝证据和真实 DUT 同轮比较；任一独立依据或同轮绑定缺失时保持 deferred。
  status: deferred
  reason: 当前 P-* 期望均与 RTL 同源，缺少独立产品 oracle 和真实 DUT 同轮对照；不能把模型/checker 自检当作硬件正确性。
- id: SC-OPEN-ENV
  requirement: OPEN-ENV-01
  stimulus: 在当前阶段的后续实现中按登记的单文件配方构建真实 PrefetchController native DUT，并由根 fixture 实例化；记录 build receipt、实际 native class/source、输入摘要、时钟/复位调度、实际
    seed、精确测试 nodeid、日志、波形和覆盖原件。
  expected: 构建身份与当前 543 行 RTL 摘要一致，真实 fixture 加载当前 native DUT，采样相位和 seed 与请求一致，场景结果由真实逐字段比较而非占位或退出码产生；本阶段不执行也不提前宣称通过。
  oracle: 由登记构建配方、端口绑定、测试计划和受管工具回执对账；不能沿用旧包、旧收据或只看构建退出码。
  completion: 后续完成受管构建、真实实例化、定向和稳定完整运行并绑定同一基线证据；若任一身份、相位、seed、日志或覆盖缺失则保持 deferred。
  status: deferred
  reason: 本规格细化阶段不执行构建或测试，当前尚无 public-9b0eeb0a5 基线的受管构建和真实运行原件，由后续环境与执行阶段承接。
- id: SC-OOD-FORCED-STATE
  requirement: OPEN-REACH-01
  stimulus: 拟通过仿真后门或内部强写设置 20 位累积、增量切片、2 位等级或 active 位，再触发候选迁移；公开测试接口不宣称该类前态合法。
  expected: 后门强写只属于白盒诊断，不构成从有效复位和公开输入可达的见证；公开事务的合法前态必须来自实际引脚历史。
  oracle: 叶块 17 个公共端口和当前 P-UPDATE 的公开输入前提说明没有状态加载接口；可达性由 SC-OPEN-REACH 的独立证明处理。
  completion: 核对没有内部强写进入公开场景、覆盖信用或正常前态账本；相关可达性义务保留在 SC-OPEN-REACH。
  status: out-of-domain
  reason: 本层公共接口没有状态加载端口，强制内部前态不属于合法公开事务，不能用于宣称正常功能反例或可达性。
- id: SC-OOD-SYSTEM-TRANSACTION
  requirement: OPEN-APPLICABILITY-01
  stimulus: 拟在叶块端口直接发出预取请求、ready、取消、重放、刷新、排空或错误事务并等待对应完成响应；实际端口集合没有这些信号。
  expected: 本层无法表示该事务或响应；系统行为由父级、消费者或集成层按独立合同承接，适用性由 SC-OPEN-APPLICABILITY 继续裁定。
  oracle: 当前 RTL 端口签名与叶块责任边界表明这些角色不在本层；不能用叶块连续 degree 输出代替系统完成。
  completion: 核对叶块接口边界和集成承接关系，仅结清本层实际输入与连续输出帧，不将系统中事务计为叶块已执行或已通过。
  status: out-of-domain
  reason: 叶块没有请求、流控、取消、刷新、重放、排空或错误响应端口；这些系统行为不能在当前公开接口上形成合法事务。
```

## 未分类项与完成边界

- 尚未分类或未抽样的范围包括真实 producer 合法编码、无效 lane payload 约束、特殊延迟编码、任意复位相位、长时间多窗口历史、六个输出消费者动作、父级其他配置以及系统级取消/错误恢复。这些都由相应 `OPEN-*` 承接，不写成“其他”或默认为出域。
- 所有 `active` 场景必须由未来真实 DUT 用例执行并保留实际 run、精确 nodeid、seed、输入输出帧和首差；当前规格不填写尚未运行的通过或失败结果。
- 内部状态检查只有在取得允许观察、独立结构性质或消费者不敏感证明后才能关闭。仅凭六路输出恒为 `01`，只能结清公开值观察，不能结清窗口、切片、算术、等级或通道身份。
- 本阶段没有构建或仿真，`OPEN-ENV-01` 保持开放；后续阶段必须用当前基线的新受管构建和新结果目录，不得沿用旧收据或旧包。
