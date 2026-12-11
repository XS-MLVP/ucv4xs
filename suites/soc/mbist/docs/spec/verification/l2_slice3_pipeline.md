
# l2_slice3_pipeline 验证规格

## 对象、来源与判据

本轮规划针对 `dut:mbist/l2_slice3_pipeline`（`M-d4e79a1206d1`），基线为 `public-292ba8ef6 / DefaultConfig`，XiangShan commit `292ba8ef6aa8095595a480d08030cbfbd1947259`。沿用设计主规格的六个行为组、17 项 inferred、五项 OPEN 及 22 个检查点。场景 `S-L2S3-<后缀>` 与同后缀的 `C-L2S3-<后缀>` 关联，`S-L2S3-ARRAY-INTERNAL` 另关联 `C-L2S3-OPEN-ACK-01` 的边界。RTL2Spec 的 P、FC、CK、COV、CASE 和物理行沿现有映射追溯。本文的场景和矩阵记录计划，运行结论来自后续真实执行。[设计主规格](../design/l2_slice3_pipeline.md#requirements) · 逐行来源映射 (归档路径：`l2_slice3_pipeline-line-map.md`) · 输入盘点 (归档路径：`../../../results/input_inventory.json`) · 派工 (归档路径：`../../../../inputs/context/assignment.md`)

| 依据 | 绑定、用途与适用边界 |
| --- | --- |
| 端口、固定向量与独立性质 | 端口表定义二值诊断向量可表达的位宽，地址粒度为一个 13 位原始编码，ID 粒度为一个 7 位编码，掩码按位，写字及读字按完整端口字比较。测试端预先给定向量、沿号和位位置。整数按位投影的结果、单比特变化所能区分的位位置、固定输入历史重放的一致性，均可由公开快照和输入向量核对。重放只比较已通过可控历史建立的字段，同一错误若稳定重现仍可能通过一致性检查。位投影的算术独立于 DUT，选取哪些位和何时投影的规则仍由结构证据提出。 |
| 结构候选 | 选择表、活动触发、请求广播、载荷门控、ACK 真值及捕获相位、复位分支来自已读的原始 RTL 与 RTL2Spec 静态核对。预先冻结分路表、真值表和样本答案，按输入历史计算。实际端口用于核对前态到达与比较结果。端口返回值、DUT 内部寄存器和 RTL 译本均不能为期望值提供答案。单独检查固定字、差分和时序对照可揭示代表性结构偏差。 |
| 产品预期 | 当前输入提供身份、基线与生产绑零旁证。命令许可、地址单位与语义位、目标接受/提交/完成、读回归属/消费及平台复位恢复没有匹配的独立合同。所有 active 非零命令均为叶级诊断。域外 ID、全选无请求、读写同高、空选或未选路 ACK、任意位边界和复位持高期间活动均可驱动，生产许可未确认。对应产品 expected 与必要观察保留 gap。 |
| 捕获初始化 | RTL2Spec 的 `Generic` 采集由 pyslang 9.1.0 处理交付的 `L2Slice_3.sv`，manifest 中外加 defines 为空，include 为 `.`，parameters 为空。预处理视图 SHA-256 为 `3d281723fc867eb9bb6ead7ee6d1fc0c5f8618e22c4e0c0cc8c7a7b42fb3212f`。该视图保留起始 reset 为高时的九个命令寄存器零赋值，随机化分支未激活，读字无此零赋值。 |
| 登记的原生构建 | ToffeeUT 配方顶层 `L2Slice_3`，只使用 `inputs/rtl/L2Slice_3.sv`（SHA-256 `7369067edd8a0238229a9e0c9ee34396218fc71099db0f798ce91c1569fa0fb1`）。filelist、外部宏和 include 目录为空，`timing: false`，构建 jobs 为 2，运行种子和 worker 数均登记为 1。后续依据真实构建回执、实际有效宏、初始化能力和时间零 reset 控制核对运行分支。空的外部宏列表本身不足以证明初始化分支相同。 |

端口 CSV (归档路径：`../../../../inputs/rtl2spec/evidence/ports.csv`) · 原始 RTL (归档路径：`../../../../inputs/rtl/L2Slice_3.sv`) · RTL2Spec 附录 C (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_design_document_zh.md#L375`) · 质量复核 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_document_quality_review.md`) · 采集 manifest (归档路径：`../../../../inputs/rtl2spec/evidence/manifest.json`) · 预处理视图 (归档路径：`../../../../inputs/rtl2spec/evidence/L2Slice_3.preprocessed.sv`) · 构建和运行配置 (归档路径：`../../../../ucagent-ut.yaml`)

## 端口角色与有限观察协议

| 角色 | 叶端信号与输入粒度 | 采样或比较事件 |
| --- | --- | --- |
| 平台代理 | 驱动 `clock/reset` 各 1 位。用时钟低相位隔离复位断言和释放。 | 上升沿用于采样命令和活动读字。高有效 reset 另有沿间断言窗口和持高跨沿窗口。 |
| 控制器代理 | 每个命令样本同时驱动 `mbist_array[6:0]`、`mbist_all`、`mbist_req`、`mbist_readen`、`mbist_writeen`、`mbist_be[7:0]`、`mbist_addr[12:0]`、`mbist_addr_rd[12:0]`、`mbist_indata[147:0]`。 | 用稳定的沿前输入检查采样。入口无 ready，`mbist_req` 是可保持的电平。连续高电平跨不同沿按不同标号记录。 |
| 路 0 的 Directory_3 代理、路 1 的 DataStorage_3 代理 | 两路分别驱动 `toNextPipeline_0_ack`、`toNextPipeline_1_ack`，并独立给出 `toNextPipeline_0_outdata[147:0]`、`toNextPipeline_1_outdata[136:0]`。每路目标侧监视同前缀的 `array/all/req/readen/writeen/be/addr/addr_rd/indata`。 | 监视器在沿前和沿后稳定窗口比较命令呈现。路 0 的两种地址为 10 位，掩码和写字为 8/148 位。路 1 的两种地址为 13 位，掩码和写字为 1/137 位。两路 ID 均 7 位，四个控制位各 1 位。实际目标接收时点待合同。 |
| 控制器侧监视器 | 同时观察 `mbist_ack` 及 `mbist_outdata[147:0]`，连同两路反馈、请求与选择证据记录。 | ACK 在无时钟扰动后组合稳定时读，并在相关沿前沿后复查。读字在活动上升沿后稳定时取样，也检查沿间和非活动沿保持。公开接口无返回 valid、标签或消费握手。 |

下文命令使用 `(ID, all, req, RW, P)`，其中 `RW` 的顺序为 `(readen, writeen)`，`P` 的顺序为 `(be, addr, addr_rd, indata)`。除特别指定外，两子 ACK 均为 0，子读字采用下表 `U0/U1`，运行时复位清除后置 `reset=0`。每次驱动完整命令向量，未变化字段按示例保持。反馈子读字和命令在时钟低相位赋值，经过非零稳定间隔后记录沿前快照，并保持到沿后观察完成。使用三个公开采样事件。

- **沿前 E−、沿后 E+**。E− 记录完整命令、反馈、当前输出及沿号。推进一次上升沿后，E+ 在寄存器和组合传播稳定时采全部相关字段。未观察到已知的前态或计划的沿时，样本保持未完成。
- **沿间 I**。在低相位安排单一改动，稳定后于下一上升沿前取样。ACK 表的四种反馈及撤回占不同稳定窗口且其间无上升沿。比较读回保持时同步记录子读字和 ACK。复位另记录断言前、断言稳定、释放稳定三个同相位样本。
- **完成与禁止副作用**。以“场景、子例、沿号、相位”标识观察义务，不把内部槽位或请求位当作产品身份。记录实驱、前态、预期、实际、比较时点及首个差异。下文窗口从前态建立后计，复位清命令用一次沿间断言和释放，已选建立用一个采样沿，已知读字再加一个活动沿。各子例的相位与沿数固定，超出窗口仍缺规定事件、字段或对照即留未完成。对被要求保持的字段，以及未获传播资格的门控字段，逐项检查无多余变化。ACK 任意额外跃迁和读字在错误相位变化均需记录。窗口是叶级观察预算，无产品时限含义。

## 定向输入与历史

| 名称 | 具体向量或构造 |
| --- | --- |
| `H∅` | 在时钟低相位从 reset 低断言到高，稳定后核对两路所有公开命令字段和上游 ACK 为零，再沿间释放。这建立空选择和零载荷，首个已知读字建立之前不比较冷启动 `mbist_outdata`。 |
| `H0/H1/H*` | 从 H∅ 分别送 `(0x50,0,1,10,A)`、`(0x51,0,1,01,A)`、`(0x51,1,1,11,A)` 经一个 E，E+ 核对实际 ID、all、req、两个资格位及地址。需要已存全选从路 0 取读字时，用 ID `0x50` 建立 H*。 |
| `A/B/C/D` | `A=(0xA5,0x1555,0x0AAA,(1<<147)+(1<<136)+0x25)`，`B=(0x5A,0x1A56,0x03AB,(1<<137)+0x4A)`，`C=(0x81,0x0401,0x1C02,(1<<146)+0x93)`，`D=(0x3C,0x1387,0x1123,(1<<135)+0xE4)`。四组掩码、两地址和字均相互可区分。高位掩码与低位常量没有重叠，相加给出固定无符号位型。 |
| `U0/U1 → V0/V1` | 子读字初值为 `U0=(1<<147)+(1<<142)+0x15`、`U1=(1<<136)+0x2A`，替代字为 `V0=U0^(1<<140)^0x60`、`V1=U1^(1<<136)^0x55`。四值非零且互异。路 0 上 11 位可见，路 1 位 136 两值间翻转。 |
| 已知读字 `R0/R1` | 先建立 H0 或 H1，再重复该 ID 的活动命令并给 `U0/U1`。E+ 比较上游完整字为 `U0` 或低 137 位 `U1` 加高 11 位零。后续保持对照使用固定向量期望，前态比较也必须成立。 |

当前结构将入口全选为 1，或请求为 1 且 ID 命中，分类为活动样本。请求位每个非复位上升沿单独采样。活动沿区分两种行为，选择和资格更新，载荷仅在至少一个读写资格为高时更新。读字的活动判断取当前入口，选源取沿前 ID。上游 ACK 取已采样请求与实时子反馈，组合快照独立于读字沿。以上均为静态来源的结构候选。后续用 H0 和 H1 各重放一次 PAY-HOLD 的完整序列，同一历史及相位下已建立的端口字段应逐位一致，形成不依赖路由算法的重放检查。

定向覆盖小域的主要类别和关键交叉。两路命中码只有 18 个，逐值取样，再做 `0x50↔0x51` 双向切换。域外空间代表选 `0x46/0x59`（相邻拒绝）和 `0x00/0x7F`（两端、全零/全一），交叉空、单路和全选历史，另用独立无请求命中对照。剩余域外码并入当前结构候选的“未命中”类，未逐码验证，后续可在同一类补定向别名检查。两地址分开测试 `0x000/0x3ff/0x400/0x1fff` 和低位固定，仅翻转位 10、11 或 12 的对照，另一个地址固定且可区分。掩码分别翻转位 0 与每个高位，写字取位 136、137、147 及低位非零样本。这样能识别坐标互换、跨边界裁剪和别名，同时保留其余数据组合未逐值评价的范围。规划遍历四种选择历史 × 两种已采样请求 × 四种子 ACK，读回和复位用定向交叉：相位错误先由双向换路检出，资格错误用固定沿前 ID 的单因素对照，复位下两种活动来源独立比较。剩余多维组合可在后续有明确判据及种子时补测。生产命令、目标响应和复位语义的未分类组合由 OPEN 跟踪。

## 行为类与结果域

表中每格给出适用结果及状态。机器矩阵按场景登记，当前所有计划比较均待执行。结构候选差异保留为实际比较差异，产品结论按独立合同与可观察性审阅。

| 设计行为组 | 公开事件或结构结果 | 边界、保持或替代结果 | 产品义务或其他范围 |
| --- | --- | --- | --- |
| `G-L2S3-SELECT` | planned，SEL-HIT 的单路门控与 SEL-ALL 的全选呈现 | planned，SEL-EMPTY、SEL-HOLD 的同向量不同前态与全选退出 | gap，OPEN-CTRL-01 的真实发射、输入许可和接受 |
| `G-L2S3-PAYLOAD` | planned，OP-SAMPLE、PAY-SAMPLE 的资格与整组采样，含无请求全选 | planned，PAY-HOLD 的活动 00、非活动与更新对照，PAY-WIDTH-0/1 的可见/去除位 | gap，OPEN-CTRL-01 和 OPEN-ACK-01 承接地址、掩码、数据位用途和提交 |
| `G-L2S3-ACK` | planned，REQ-BROADCAST 和 ACK-LIVE 的广播请求及组合真值 | planned，ACK-LIVE 的撤销和有限等待。na，公开 ACK 无错误或重放编码 | gap，OPEN-ACK-01 的真实接受、提交及活性。out-of-domain，目标内部阵列算法由 ARRAY-INTERNAL 承接 |
| `G-L2S3-RETURN` | planned，RETURN-PHASE 的沿前路由和两路位宽 | planned，RETURN-EMPTY 的零字及 RETURN-HOLD 的沿间/非活动保持 | gap，OPEN-RETURN-01 的有效、归属、真实数据与消费 |
| `G-L2S3-RESET` | planned，RESET-CMD 的异步清除和首沿重采样 | planned，RESET-RETURN 的断言保持、持高沿差异及释放后的两沿 | gap，RESET-INIT 的构建/时间零证据及 OPEN-RESET-01 的平台和在途义务 |
| `G-L2S3-EXEC` | gap，OPEN-EXEC-01 的真实构建、冒烟、功能及覆盖 | gap，OPEN-EXEC-01 的对照及逐项复核 | gap，OPEN-EXEC-01 保留独立执行项目及未执行状态 |

## 与代表性错误的正反对照

| 场景 | 有区分力的配对与可见结果 | 代表性错误 |
| --- | --- | --- |
| SEL-HIT、SEL-ALL、SEL-EMPTY、SEL-HOLD | 边界跨路时 ID 和资格换路，相邻未命中在 H∅ 保持零门控，在 H0/H1/H* 保持原门控。同一命中 ID 和 req=0 下用 all=0/1 对照，在起初仅路 0 时分别保持路 0 或打开双路。 | 比较区间偏一位、沿间直通、未命中清零、全选依赖 req。 |
| OP-SAMPLE、PAY-SAMPLE、PAY-HOLD | A 在活动 00 换路后两资格为零，新路地址仍来自 A。用同一个 B 在非活动沿和合资格活动沿对照，只有后者得到 B。分别用只读和只写改变四项。 | 资格交叉、读写必须同时为高、活动 00 覆盖为 B 或清零、读写分开更新载荷。 |
| PAY-WIDTH-0/1 | 低十位相同、地址高位不同仅在路 1 可辨。改变 be[0]、写字 [136] 两路均可见，改变 be[7:1] 或写字 [137]/[147] 仅路 0 可见。地址可被门控清零，连续呈现的掩码和写字仍可比较。 | 选错位段、地址互换、裁剪边界偏移、错误门控写字或掩码。 |
| REQ-BROADCAST、ACK-LIVE、RETURN-HOLD | 固定 req 已采样为 1，单个未选路 ACK 可在无沿窗口抬高上游 ACK，读字保持。维持子 ACK 高，撤销原始 req 后 E− 仍高，E+ 才归零。全选两路各单独给 ACK 均可抬高输出。 | 以当前 req 门控、注册 ACK、按选路过滤 ACK 或全选等待两路，读字组合直通。 |
| RETURN-PHASE、RETURN-EMPTY | 双向切路时上游读字来自旧路，新路命令 E+ 已改变。取路 0 时高位非零，取路 1 时高 11 位全零。已存全选即使两子字均非零，也仅按旧 ID 取一路或零。 | 同沿误取新路、全选混合、读回依赖 ACK 或读写资格、高位符号扩展或残留。 |
| RESET-CMD、RESET-RETURN | 带非零命令及历史读字，在同一低相位断言复位后命令清零而读字仍为旧值。重建相同前态后，持高的非活动 E+ 保持字，两种活动 E+ 均为零，接着检验释放自身与前两次活动沿。 | 命令同步清除、遗漏字段、复位直接清读字、持高一律冻结读字、释放直通。 |

计划实现时用固定输入历史及事件标号重放关键对照，模型或测试侧预先冻结各期待值，监视器同时采公开端口，比较器保留相位及字段义务。后续用相同真实比较入口注入代表性错误候选（例如错误的返回沿或位段）验证其可拒绝性，并保留对应正常样本。单独翻转读数只用于确认字段确实被检查。计划后续对账行为组、要求、检查点、场景、结果域、实际采样和精确 nodeid，检查缺行、孤立 ID 和未处置组合。对账只提供追溯证据。

## 场景与机读矩阵

```yaml
kind: verification
dut: l2_slice3_pipeline
behavior_matrix:
  - scenario: S-L2S3-REQ-BROADCAST
    outcome: "两路请求沿采样、沿间保持及撤销"
    status: planned
  - scenario: S-L2S3-SEL-HIT
    outcome: "两路比较域、边界及双向切换"
    status: planned
  - scenario: S-L2S3-SEL-ALL
    outcome: "全选广播与保持、退出"
    status: planned
  - scenario: S-L2S3-SEL-EMPTY
    outcome: "清零历史下未命中与无传播"
    status: planned
  - scenario: S-L2S3-SEL-HOLD
    outcome: "相同未命中在已选历史保持及无请求命中"
    status: planned
  - scenario: S-L2S3-OP-SAMPLE
    outcome: "四个 RW 样本、活动 00 切路及非活动对照"
    status: planned
  - scenario: S-L2S3-PAY-SAMPLE
    outcome: "资格活动沿整组更新及无请求全选"
    status: planned
  - scenario: S-L2S3-PAY-HOLD
    outcome: "活动 00、非活动有资格及载荷更新对照"
    status: planned
  - scenario: S-L2S3-PAY-WIDTH-0
    outcome: "路 0 地址裁剪与未开路载荷持续呈现"
    status: planned
  - scenario: S-L2S3-PAY-WIDTH-1
    outcome: "路 1 全地址、最低掩码位、数据截断和关闭路门控"
    status: planned
  - scenario: S-L2S3-ACK-LIVE
    outcome: "真值交叉、沿间传播、撤销及有限等待"
    status: planned
  - scenario: S-L2S3-ACK-LIVE
    outcome: "叶端错误码或重放响应码"
    status: na
    reason: "公开反馈只有子 ACK 和上游 ACK 电平及读字，没有错误码和重放码接口。产品是否有对应语义由 OPEN-ACK-01 的目标合同确定。"
  - scenario: S-L2S3-RETURN-PHASE
    outcome: "同路连续、双向切换及沿前选源"
    status: planned
  - scenario: S-L2S3-RETURN-EMPTY
    outcome: "空选等待、域外已存全选及有选非零对照"
    status: planned
  - scenario: S-L2S3-RETURN-HOLD
    outcome: "沿间 ACK 与读字独立、非活动沿保持及活动更新"
    status: planned
  - scenario: S-L2S3-RESET-CMD
    outcome: "异步命令清除、跨沿压采样及恢复首沿"
    status: planned
  - scenario: S-L2S3-RESET-RETURN
    outcome: "复位断言保持、持高活动差异及释放后两活动沿"
    status: planned
  - scenario: S-L2S3-RESET-INIT
    outcome: "登记捕获分支与实际构建的时间零证据"
    status: gap
    reason: "现有预处理捕获不能绑定实际编译器宏、初始化能力及平台时间零 reset。验证构建方补当前回执与前沿观测，平台负责人确认上电时序。时间零不可控则仍保留观察缺口。"
  - scenario: S-L2S3-OPEN-CTRL-01
    outcome: "生产合法性、字段语义及入口接受"
    status: gap
    reason: "生产绑零旁证下叶级激励不能证明可达性或许可。控制器、集成及两目标接口负责人提供相应协议、配置接线和对齐观测，经合同确认与逐项比较后关闭。"
  - scenario: S-L2S3-OPEN-ACK-01
    outcome: "目标真实接受、提交、阵列完成及活性"
    status: gap
    reason: "叶端可见 ACK 电平，缺目标实际接受和阵列终态观察。两目标及控制器接口负责人提交合法反馈、完成和活性合同并给逐笔证据。"
  - scenario: S-L2S3-OPEN-RETURN-01
    outcome: "目标返回有效、事务归属与消费者真实消费"
    status: gap
    reason: "无公开 valid、标签或消费者握手，且缺独立产品 expected。两目标与控制器补返回规则、位语义及真实数据与采样证据。"
  - scenario: S-L2S3-OPEN-RESET-01
    outcome: "平台复位释放、在途处置与首笔有效消费"
    status: gap
    reason: "平台释放与在途规则、消费者有效事件未确认。平台和三方接口负责人提交合同和对齐观测，由集成验证逐事务比较。"
  - scenario: S-L2S3-OPEN-EXEC-01
    outcome: "登记构建、同轮比较、覆盖与执行证据"
    status: gap
    reason: "当前为规划，缺当前基线设施、构建及实际运行。验证方在相应授权阶段补齐真实回执、正反对照、覆盖和逐例归因。需独立规格的义务仍由其他四项 OPEN 承接。"
  - scenario: S-L2S3-ARRAY-INTERNAL
    outcome: "目标模块内部阵列算法与故障注入"
    status: out-of-domain
    reason: "闭包只有 MBIST Pipeline，阵列算法、内建测试故障覆盖和修复状态由两个目标及系统 MBIST 验证承接，需各自合同及实际阵列观察。"
scenarios:
  - id: S-L2S3-REQ-BROADCAST
    requirement: L2S3-REQ-BROADCAST
    stimulus: "在 H∅、H0、H1 及 H* 各自先经 req=0、all=0 的沿收低请求，保持原选路。I 把 mbist_req 置 1，同时给 ID=0x46、all=0、RW=00 和 B，经 E1。随后 I 把 mbist_req 置 0 并让子 ACK0=1，经 E2。另发 (0x51,1,0,00,B) 经 E3，观察全选源变化而请求仍低。"
    expected: "E1 前两路 req 都是 0，E1+ 都是 1。撤销的 I/E2− 两路仍是 1 且上游 ACK=1，E2+ 两路及上游 ACK=0。E3+ 两路 all=1 且 req=0。"
    oracle: "C-L2S3-REQ-BROADCAST 的结构候选。由输入事件表直接给两路各自的位值，按同源样本的相等关系交叉检查，固定 req=0/1 的答案独立于实际输出。"
    completion: "每历史在三个上升沿及各相邻 I/E−、E+ 比较两路 req 和上游 ACK，至少核对一次未选路请求随样本改变。"
    status: active
  - id: S-L2S3-SEL-HIT
    requirement: L2S3-SEL-HIT
    stimulus: "从 H∅ 给 all=0、req=1，逐沿遍历 0x47–0x50 和 0x51–0x58，令 RW=10/01 交替并用 A/B 保证两地址都非零可区分。包含 0x50→0x51，再给 0x50 实现逆向。每次 I 改 ID 后、E 前留足稳定时间。0x46/0x59 用 SEL-EMPTY 与 SEL-HOLD 的相同前态回查。"
    expected: "E− 仍呈现上一沿门控字段，E+ 只有该编码对应路呈现完整 ID、采样 RW 与适配后的两地址，未开路的这些字段均为零，两路 all=0、req=1。"
    oracle: "C-L2S3-SEL-HIT 和设计附录 B 的结构路由表，预先按编码列出路，不从运行端口归类。逐字段地址坐标和位算术按输入定值。"
    completion: "遍历 18 个命中样本及一次逆切共 19 沿，逐沿在 E−/E+ 比较两路 array、all、req、RW、addr、addr_rd。两个邻接点另外各完成空选及已选相位比较。"
    status: active
  - id: S-L2S3-SEL-ALL
    requirement: L2S3-SEL-ALL
    stimulus: "从 H0 起先经 E1 送 (0x51,0,0,10,B) 作非活动对照，E2 仅改 all=1。再按 ID=0x51/0x59 与 req=0/1 配齐四种全选，包括 E2。各送 RW=10 或 01 和可辨 A/B。随后给 (0x50,0,0,01,D) 经非活动沿保持全选，再给 (0x50,0,1,01,D) 经活动沿退出。"
    expected: "E1 两路仍为原路 0 门控，E2 两路呈现 0x51、all=1、req=0。各全选沿两路 ID 和采样 RW 相同，两地址按各宽度取当沿输入，各自 req 按采样位。非活动沿保持已存全选，退出时两路 all=0 且仅路 0 命中。"
    oracle: "C-L2S3-SEL-ALL 的结构候选。固定输入 ID 与 RW 的两路相等关系以及同输入只翻转 all 的对照。"
    completion: "七个 E 的固定序列中，核对四个全选组合及其 E−/E+，另比较非活动保持、活动退出。同拍读取两路 req、array、all、RW 和两地址。"
    status: active
  - id: S-L2S3-SEL-EMPTY
    requirement: L2S3-SEL-EMPTY
    stimulus: "每个子例重建 H∅。分别给 ID=0x46/0x59/0x00/0x7F、all=0、req=1、RW=11、P=B。双方子 ACK=00。与 SEL-HOLD 使用相同向量。"
    expected: "E+ 两路 req=1，array、all、RW、addr、addr_rd、be、indata 全零，上游 ACK=0。驱动 B 的非零位与被清零的可见前态独立。"
    oracle: "C-L2S3-SEL-EMPTY 的结构候选。期望由复位建立的零样本及当前 req=1 的固定答案给出。"
    completion: "四个子例各在一个 E 前后比较所有两路命令字段和 ACK，记录复位已清前态、命令确实非零且未传播。"
    status: active
  - id: S-L2S3-SEL-HOLD
    requirement: L2S3-SEL-HOLD
    stimulus: "从 H0、H1、H* 分别用一个 E 更新成同 ID/all、req=1、RW=11、P=A 以明确旧资格。对每个历史依次送与 SEL-EMPTY 完全相同的四个向量。再给 (0x47,0,0,00,C)，故意改变旧 ID、资格、载荷与可能的旧全选。"
    expected: "未命中及无请求命中时两路 array、all、RW、addr、addr_rd 按旧命令逐项保持。be、indata 保持 A 的各路位宽。req 前四沿为 1，最后沿转 0。与空选相同输入仍应呈现已知旧选路。"
    oracle: "C-L2S3-SEL-HOLD 的结构候选。以预先给定的 A 和旧 ID/all/RW 构成保持基准，实际旧端口仅验证到达。"
    completion: "每历史五个挑战沿，逐沿 E−/E+ 核对两路门控、连续载荷和请求，覆盖全选仍保持的可见历史。"
    status: active
  - id: S-L2S3-OP-SAMPLE
    requirement: L2S3-OP-SAMPLE
    stimulus: "H* 后 E1 给 (0x50,0,1,10,A)，E2 给 (0x51,0,1,00,B)。保持新路为 1，再送 (0x51,0,1,01,C) 与 (0x51,1,0,11,D)，最后 E5 给 (0x51,0,0,00,B) 作非活动对照。每次命令改动在 I 驱动。"
    expected: "E1 路 0 读高写低。E2 路 1 两资格为零且两地址仍为 A，未开路门控字段归零。E3 路 1 读低写高。E4 两路资格均 11 且 req=0。E5 保持 E4 资格。I/E− 保留此前采样资格。"
    oracle: "C-L2S3-OP-SAMPLE 的结构候选。RW 对应两个独立输入坐标，00 的已知旧地址与 B 可区分。"
    completion: "五沿逐次比较两路读写位、ID、all、两地址及请求，在 E2 比较地址仍非零且来自 A。"
    status: active
  - id: S-L2S3-PAY-SAMPLE
    requirement: L2S3-PAY-SAMPLE
    stimulus: "从 H∅ 依次给 (0x50,1,1,10,A)、(0x51,1,1,01,B)、(0x51,1,0,11,C)、(0x50,1,0,10,D)、(0x51,1,0,01,A)，再给单选 (0x50,0,1,01,B)，全序列 ACK=00。"
    expected: "每个 E+ 被采的四字段均为当沿新样本。前五沿两路地址均可见并按各宽度比较。E3–E5 两路 req=0，仍捕获载荷。最后单选未开路地址归零，但其 be、indata 也来自 B。"
    oracle: "C-L2S3-PAY-SAMPLE 的结构候选。根据实驱四字段和预先列定的宽度投影比较。只读时写字段也变，只写时读地址也变，区分局部更新。"
    completion: "六沿 E−/E+ 同拍验两路 be、indata、两地址、资格与 ACK，确认每个规定的字段变化已实际到达。"
    status: active
  - id: S-L2S3-PAY-HOLD
    requirement: L2S3-PAY-HOLD
    stimulus: "从 H0 且已知载荷 A 起，E1 给 (0x51,0,1,00,B) 切到路 1，E2 给 (0x51,0,0,11,B) 保持，E3 给 (0x51,0,1,10,B) 更新。反向子例从 H1 起，把这三个样本的目标 ID 改为 0x50。"
    expected: "E1 新开路地址来自 A，旧路地址为零，资格为 00。E1/E2 两路 be/indata 都保留 A 的适配值，新开路地址仍为 A。E3 才呈现 B 的 be/indata 与该路两地址。"
    oracle: "C-L2S3-PAY-HOLD 的结构候选。A/B 的已知位型在所有被比较端口均有可观察差异，固定对照区分清零、全活动采载和非活动误采载。"
    completion: "每方向三个 E。在 E−/E+ 查两路地址、写载荷、array、all 与资格，分别复核活动 00 和非活动变化无意外写载荷。"
    status: active
  - id: S-L2S3-PAY-WIDTH-0
    requirement: L2S3-PAY-WIDTH-0
    stimulus: "从 H* 用 all=1、req=1、RW=11 和 A 的 be/indata。依次只改一种地址为 0x000、0x3ff、0x400、0x1fff、0x0155、0x0555、0x0955、0x1155，另一种地址固定为 0x02a6。分别跑写地址和读地址两个系列。每个系列末用 (0x51,0,1,00,B) 转单路。"
    expected: "两路地址逐字段比较。路 0 的前四个预期是 0x000、0x3ff、0x000、0x3ff，最后四个均为 0x155。路 1 全宽随各输入变化，固定地址在两个端口都仍为 0x2a6。切路后路 0 两地址均为零，be=0xA5 且 indata 为 A 的完整 148 位。"
    oracle: "独立位型算术给定投影与对应位变化，采用低 10 位以及门控的依据为 C-L2S3-PAY-WIDTH-0 的结构候选，实际消费者如何解释高位由 OPEN-CTRL-01 承接。"
    completion: "每个地址系列八个采样沿加一切路沿，E+ 同拍比较两路地址及 be、indata，E− 核对旧样本。"
    status: active
  - id: S-L2S3-PAY-WIDTH-1
    requirement: L2S3-PAY-WIDTH-1
    stimulus: "从 H*，以 A 两地址和独立非零低位的基准向量全选采样。分别相对于同一基准单独翻转写地址和读地址各自的位 10、11、12，be 的位 0–7，以及 indata 的低位 0 和位 136、137、147。每个向量用 all=1、req=1、RW=11 经 E。保持最后已采样向量，再经 (0x50,0,1,00,B) 切到路 0。"
    expected: "路 1 两地址保留全 13 位且对应地址只有目标位翻转。路 1 be 只随位 0，indata 只随位 0 或 136，位 137 和 147 去除。路 0 同拍证明任一掩码和写字位变化曾进入。切路后路 1 两地址归零，be/indata 保持最后投影。"
    oracle: "C-L2S3-PAY-WIDTH-1 的结构候选及预先计算的一位异或差值。基准 A 的路 1 低位非零，关闭路时可区分持续呈现和错误清零。"
    completion: "基准加 18 个翻位及一个切路沿。逐沿观察两地址、掩码、数据和门控，固定其余字段作对照。"
    status: active
  - id: S-L2S3-ACK-LIVE
    requirement: L2S3-ACK-LIVE
    stimulus: "分别建立 H∅、H0、H1、H*。空选用 (0x46,0,1,00,B) 采到 req=1，其他已有 req=1。核对公开前态后无沿依次驱动 (ACK0,ACK1)=00、01、11、10、00 并在各 I 稳定后观察。再保持 ACK0=1、ACK1=0，从 I 置 (0x51,0,0,00,B) 经 E 撤销 req，保留选择。重复同一无沿 ACK 序列。等待子例分别从 H0/H1 先验证选中路 req=1、至少一个资格高，再令 ACK=00。三沿内保持历史（每沿给 0x46、all=0、req=1、RW=00 和 D），或按该历史的命中 ID、all=0、req=1、RW=10 重发 B/C/D。比较首沿及持续第三沿。"
    expected: "req 采样为 1 时 ACK 序列结果为 0、1、1、1、0，单独未选路/空选反馈同样起效，双路全选无需等两输入高。撤销前 ACK 保持高，E+ 为零，之后五个组合稳定样本均为零。等待时两路 req=1、子 ACK=00、上游 ACK=0，保持组沿用 A，更新组可观察为 B/C/D。"
    oracle: "C-L2S3-ACK-LIVE 的结构真值表和实际驱动相位用于预期。由两子反馈可独立构造单因素变化及不推进时钟的观察，目标完成及其时限无独立判据。"
    completion: "四种历史各结清两组五个无沿快照、撤销 E−/E+。等待四个子例各结清连续三个上升沿的反馈、请求、选路资格与载荷比较。"
    status: active
  - id: S-L2S3-RETURN-PHASE
    requirement: L2S3-RETURN-PHASE
    stimulus: "先建 R0，E1/E2 连续给 (0x50,0,1,10,A)，子读字 U0/U1、V0/V1 交替。E3 改给 (0x51,0,1,10,B) 和 U0/U1，E4/E5 留路 1 并交替 V0/V1、U0/U1，E6 改回路 0 且给 V0/V1。另固定沿前 ID=0x50 或 0x51，重建单选或同 ID 全选（前序均用相同 ID、req=1、RW=10、P=A）。挑战沿给另一命中 ID，固定子读字 U0/U1 和 P=B。对照已存全选时用相同挑战命令。对照当前全选时只从 (all,req)=(0,1) 改为 (1,1)。对照当前 req 时只从 (1,1) 改为 (1,0)。对照 RW=10/00 或子 ACK=00/11 时固定 (all,req)=(1,0)。另各用同 ID 的全选前态，只改预置 req=0/1 或预置 RW=00/10，挑战沿统一给 all=1、req=0、RW=00、ACK=00。这样覆盖沿前和当前请求均为 0、沿前和当前资格均为 00 的活动历史。"
    expected: "主序列六个 E+ 的上游字依次为 U0、V0、U0、零扩展 V1、零扩展 U1、零扩展 V1。E3/E6 新命令已换路。对照组在同一沿前 ID 下固定返回相同字，即使两路因全选均开或 ACK/RW 变化。路 0 比较完整 148 位，路 1 另查高 11 位全零。E− 保持上一捕获字。"
    oracle: "C-L2S3-RETURN-PHASE 的结构相位/选源候选，字来自预给的子反馈。固定字和零扩展按位算术可独立核对，沿号在驱动侧分配。无依据把该字关联到目标产品操作。"
    completion: "主序列六沿。每个因素各取两臂，每臂重建一个沿前命中历史后只推进一个挑战沿。E−/E+ 同时比较新旧选路、两子读字、ACK、RW 和上游整字，必须观察两次同路连续及双向切换。"
    status: active
  - id: S-L2S3-RETURN-EMPTY
    requirement: L2S3-RETURN-EMPTY
    stimulus: "每个空选子例从 H∅ 起，经 E0 发 (0x46,0,1,00,A) 建空选请求，ACK=00。子读字均非零（U0/U1）。E1 分别送 (0x50,0,1,10,B) 或 (0x59,1,1,10,B)。第二个子例再给 (0x51,0,1,10,C) 经 E2，观察沿前 ID=0x59 且沿前两路均开。另从 H0 给同一 (0x50,0,1,10,B) 用 U0 对照。"
    expected: "E0+ 两路 req=1、门控字段为零、上游 ACK=0。E1+ 上游 ACK=0 且读字全零，沿后已可见新单路或全选。E2+ 读字亦为零，沿后路 1 已打开。H0 对照的同一活动命令取 U0。"
    oracle: "C-L2S3-RETURN-EMPTY 的结构候选。全零与不同非零子字提供独立可区分位型。零字的产品消费含义未知。"
    completion: "第一空选子例两沿、第二个三沿、H0 对照一个挑战沿。E0 只检查空选请求前态。E1/E2 同时确认两子 ACK=00、两路 req=1、上游 ACK=0、新传播及整字比较。"
    status: active
  - id: S-L2S3-RETURN-HOLD
    requirement: L2S3-RETURN-HOLD
    stimulus: "从 R0 和 R1 各起一次。当前保持 req 已采样为 1，在第一个 I 仅将子读字 U0/U1 改 V0/V1，随后分两个 I 使 ACK0=1 并撤回，始终保持新子读字且无上升沿。E1 送 (0x46,0,1,10,B)，E2 送 (0x51,0,0,10,C)，皆非活动。E3 用原选路命中 req=1、all=0、RW=10 采 V0/V1，子 ACK=00。"
    expected: "I 可看到上游 ACK 0→1→0，而上游整字在 I、E1+ 和 E2+ 均保持预植 R0 或 R1。E3 才改为原选路的 V0 或零扩展 V1，此时上游 ACK=0。"
    oracle: "C-L2S3-RETURN-HOLD 的结构候选。预设 U/V 的差异以及保持关系从输入向量取得，反馈与时钟分别改变可区分组合读回和 ACK 门控读回。"
    completion: "每原选路在三个 E 及三个沿间反馈样本比较 148 位读字，同时核对所用活动条件、两个反馈口和 ACK 变化。"
    status: active
  - id: S-L2S3-RESET-CMD
    requirement: L2S3-RESET-CMD
    stimulus: "从 H* 确认 (0x51,1,1,11,A) 使两路全部需要清的公开字段各有非零位，子 ACK0=1。驱动新 (0x50,1,1,11,D)，在低相位比较旧命令后断言 reset，观察无时钟的清除。保持新命令和 ACK0 高，经一个 reset=1 上升沿，沿间释放并等下个上升沿。"
    expected: "断言后下沿前、持高沿后与释放尚未跨沿时，两路 req/array/all/readen/writeen/be/addr/addr_rd/indata 逐项为零，上游 ACK=0。首个 reset=0 沿后，两路按 D 恢复，req=1 且上游 ACK=1。"
    oracle: "C-L2S3-RESET-CMD 的结构候选，以固定非零字段前态、预期零字和可区分的新 D 比较。复位前后的两种采样相位独立可测。"
    completion: "核对断言前及稳定后 I、持高一沿 E+、释放后的 I、恢复一沿 E+，确认没有用隐含时钟推进替代断言观测。"
    status: active
  - id: S-L2S3-RESET-RETURN
    requirement: L2S3-RESET-RETURN
    stimulus: "每个子例独立建立 R0，沿间从低到高断言 reset 并确认命令已清，持续驱动子读字 V0/V1。持高的一次 E 分别送 (0x51,0,0,10,B)、(0x59,1,0,00,B)、(0x51,0,1,00,B)，形成非活动、全选无请求、命中请求三种。沿间释放后连续两个 E 给 (0x51,0,1,10,C)。"
    expected: "断言稳定且无沿时上游字保持 U0。持高的非活动 E+ 保持 U0，两种活动 E+ 均取零，两路命令仍清零。释放自身保持该读字。首次活动沿仍用沿前空选取零，第二次活动沿取零扩展 V1，命令首沿即可见路 1。"
    oracle: "C-L2S3-RESET-RETURN 的结构候选。用同一个已知非零历史和同一反馈位型做三组，分别检验断言相位和活动相位。冷启动读字和首笔产品有效返回无独立依据。"
    completion: "每子例预置后观察断言前、无沿断言后、一个持高 E+、无沿释放后和连续两个活动 E+，同时采读字、两子读字、reset 和选择证据。"
    status: active
  - id: S-L2S3-RESET-INIT
    requirement: L2S3-RESET-INIT
    stimulus: "验证构建方取得当前原生构建的有效宏、可观察初态和时间零复位控制后，按 C-L2S3-RESET-INIT 分开预置 reset 高与低，在首个时钟沿前观察公开信号。"
    expected: "静态捕获分支只支持 reset 高时九项命令零赋值和读字无此赋值。当前实际初始值、宏分支及平台承诺均未独立确定。"
    oracle: "采集 manifest 及预处理视图支持结构描述。实际配方和启动语义需当前构建证据及平台合同。"
    completion: "核对构建分支、假定条件、可控时间零及首沿前采样，并以独立平台合同界定初始化承诺。"
    status: deferred
    reason: "现有预处理捕获不能绑定实际编译器宏、初始化能力及平台时间零 reset。验证构建方补当前回执与前沿观测，平台负责人确认上电时序。时间零不可控则仍保留观察缺口。"
  - id: S-L2S3-OPEN-CTRL-01
    requirement: OPEN-CTRL-01
    stimulus: "控制器与集成负责人先提供与基线匹配的生产绑定和控制器合同，确认启用配置后沿真实接口发允许命令，并观察目标收到的位。"
    expected: "按独立协议定义允许 ID、地址单位/范围、字段组合、保持义务、接受时点和各目标语义位。"
    oracle: "现有旁证，仅绑定绑零连接及端口结构。生产 expected 待控制器、集成与目标合同。"
    completion: "将适用合同登记为启动输入并复核，取得真实发射及入口接受证据，逐命令核对允许编码、区域与消费者所需位。"
    status: deferred
    reason: "生产绑零旁证下叶级激励不能证明可达性或许可。控制器、集成及两目标接口负责人提供相应协议、配置接线和对齐观测，经合同确认与逐项比较后关闭。"
  - id: S-L2S3-OPEN-ACK-01
    requirement: OPEN-ACK-01
    stimulus: "按目标及控制器合同发真实单路和全选命令，含合法等待。把各目标请求、接受、提交和阵列事件与子 ACK、控制器观察对齐。"
    expected: "每个必需目标的终态、ACK 含义、提交及允许响应期限由独立合同逐笔定义。"
    oracle: "等待 Directory_3、DataStorage_3 及控制器接口合同和实际目标观测。"
    completion: "取得适用合同和实现连接，按同一操作身份核对所有目标接受到终态和上游解释，验证合同约定的时限及禁止副作用。"
    status: deferred
    reason: "叶端可见 ACK 电平，缺目标实际接受和阵列终态观察。两目标及控制器接口负责人提交合法反馈、完成和活性合同并给逐笔证据。"
  - id: S-L2S3-OPEN-RETURN-01
    requirement: OPEN-RETURN-01
    stimulus: "按真实目标合同发可区分的连续同路和跨路读，把目标数据/有效事件与控制器实际采样、身份及消费对齐。"
    expected: "独立合同定义同一读的期望字、消费者所需位、有效区间、归属及唯一消费义务。"
    oracle: "待两路目标返回合同及上游消费合同，叶级相位或 ACK 样本不提供身份。"
    completion: "核对真实读操作的源、字、有效和逐事务消费，取得同笔对齐观察后关闭。"
    status: deferred
    reason: "无公开 valid、标签或消费者握手，且缺独立产品 expected。两目标与控制器补返回规则、位语义及真实数据与采样证据。"
  - id: S-L2S3-OPEN-RESET-01
    requirement: OPEN-RESET-01
    stimulus: "取得平台合同后，在真实目标有在途操作时触发平台复位并在许可窗口释放，安排恢复首笔命令与消费者取样。"
    expected: "按独立复位规则给出各在途身份应取消、排空或重试的终态和允许的阵列副作用，以及首笔有效返回。"
    oracle: "待平台、控制器及两目标对当前基线的恢复、取消或重试合同。"
    completion: "按操作身份核对复位窗口、在途终态、副作用和恢复后首笔实际有效消费。"
    status: deferred
    reason: "平台释放与在途规则、消费者有效事件未确认。平台和三方接口负责人提交合同和对齐观测，由集成验证逐事务比较。"
  - id: S-L2S3-OPEN-EXEC-01
    requirement: OPEN-EXEC-01
    stimulus: "验证方在后续授权阶段按配方接通真实 DUT、场景、比较器和覆盖，执行正反对照、冒烟及规定回归。"
    expected: "实际终态和覆盖取自当前带签名证据，产品签核另需独立判据。综合、断言编译和形式化分别核对独立执行状态。"
    oracle: "已验收设计主规格、签名运行回执与原覆盖政策。RTL2Spec 的执行项记录为 Unrun。"
    completion: "逐项核对输入指纹、构建身份、实际种子、精确 nodeid、比较/完成义务、覆盖、波形及差异归因，保留实际结果和未执行项。"
    status: deferred
    reason: "当前为规划，缺当前基线设施、构建及实际运行。验证方在相应授权阶段补齐真实回执、正反对照、覆盖和逐例归因。需独立规格的义务仍由其他四项 OPEN 承接。"
  - id: S-L2S3-ARRAY-INTERNAL
    requirement: OPEN-ACK-01
    stimulus: "目标模块或系统 MBIST 套件按其独立规格安排阵列故障注入、测试序列及修复。"
    expected: "预期由目标或系统合同给出，叶端只能见命令和外部反馈。"
    oracle: "设计主规格的 DUT 边界及 RTL2Spec 附录 C 的连接旁证。"
    completion: "交由目标模块或系统 MBIST 套件以故障、序列和目标状态证据关闭其义务。实际阵列完成与 ACK 的关联仍在 OPEN-ACK-01。"
    status: out-of-domain
    reason: "闭包只有 MBIST Pipeline，阵列算法、内建测试故障覆盖和修复状态由两个目标及系统 MBIST 验证承接，需各自合同及实际阵列观察。"
```

## 覆盖与退出

Native 覆盖目标沿用 **line 99%、branch 99%、toggle 90%**。Functional 默认 **每个正权重 group、point、cross 100%**。必验场景和缺口审阅按原政策执行。功能采样要求前态已实际到达、规定事件已观察且相应字段已比较并匹配。组合分箱枚举场景适用的组合，ACK 真值包含完整 32 格。Toffee 的目标、每个 bin 最小命中数和权重沿用默认，覆盖项无忽略 bin。原生缺口逐项保留精确选择器、证据、影响与关闭条件。原覆盖政策 (归档路径：`../../../../COVERAGE-POLICY.json`) · [设计规格的退出约定](../design/l2_slice3_pipeline.md#覆盖目标与退出约定)

### Monitor 与比较器接入

按上表 `S-L2S3-*` 场景驱动，使用同后缀的 `C-L2S3-*` 检查点关联字段比较。Monitor 通过 `Snapshot` 记录完整公开端口、稳定相位、唯一采集序号和已完成上升沿数。沿前沿后配对时保持入口命令、子反馈和 reset 不变。沿间先记录改动前的低相位快照，再记录改动后稳定快照。复位断言与释放均保留这对低相位快照，恢复沿引用实际释放快照。

| 组 | 检查点后缀 | 物理样本与组合 |
| --- | --- | --- |
| `select` | SEL-HIT、SEL-ALL、SEL-EMPTY、SEL-HOLD | 两路公开 array/all、资格和地址。比较沿前保持、逐码捕获和 `0x50↔0x51`，以及全选的 ID 类×req、同域外输入的空选和已选历史。 |
| `payload` | OP-SAMPLE、PAY-SAMPLE、PAY-HOLD、PAY-WIDTH-0、PAY-WIDTH-1 | 实驱 RW、两路四字段及先后载荷。合资格活动按场景列出的模式×RW 分类。保留方向×步骤交叉。宽度 0 的两种地址单独枚举边界和等低位对照，宽度 1 使用全选基准与挑战向量的单字段、单比特差分。 |
| `ack` | REQ-BROADCAST、ACK-LIVE | 两路实际已采样 req、公开选择、实时子 ACK 和上游 ACK。真值分箱使用四种历史×两种 req×四种反馈。撤销分沿间、沿前和沿后。等待覆盖首沿、第三沿及两个连续的历史快照，比较旧载荷保持或新载荷更新。 |
| `return` | RETURN-PHASE、RETURN-EMPTY、RETURN-HOLD | E− 的旧 ID、两子读字与控制位同 E+ 的新选路及完整上游字关联。分别分箱双向切换、旧路×控制对照、位 136 取值和空选历史。沿间及非活动沿检查已知字保持，活动沿检查可辨识字更新。冷启动旧字不作为 RETURN-EMPTY 的比较前提。 |
| `reset` | RESET-CMD、RESET-RETURN | 低相位 reset 实际跳变、持高的上升沿，以及释放后的前两沿。对照已知非零命令、已知读字、全选无请求和单路命中请求两种活动来源、持高非活动和释放自身。 |

用 `ComparedSnapshot.matched_fields` 传递比较器实际核对并匹配的整字段值。将当前和相关历史比较记录装成 `CheckpointObservation`，每次采集只由一个消费者调用 `SliceCoverage.sample(snapshot, comparisons)`。同次采集的多个检查点按组汇合。PAY-HOLD 的参考为建立初始载荷的已检查 E+，PAY-WIDTH-1 的参考为固定基准 E+，ACK 第三等待沿包含前两个已检查 E+。未观察或未完成字段比较的条目留在 checker 的义务账本，匹配失败仍由 checker 报告。这里的分类只记录达到比较条件的分箱，oracle 依据与逐场景完成窗口仍按前文合同判定。

根 `env` fixture 使用一个带真实 XClock 的 Toffee Execution。原生时钟归 Execution，其他 14 个输入由同一 SignalDriver 领取。Driver 在低相位发射完整 `Command` 与两路 `Feedback`，等待 `CombStable`；`SamplingMonitor` 捕获首个稳定上升沿。单个事务消费者在送覆盖前用 Scoreboard 比较已发射输入与指定输出，并以 UID、稳定相位、沿号、采集序号及预期来源关联比较。两个阶段共用一次实驱向量。这里的 UID 标识叶级观察，产品接受、完成与读字有效仍由 OPEN 合同约束。

### 模型来源、输入身份与适用范围

下表绑定 `public-292ba8ef6 / DefaultConfig` 的 `L2Slice_3` 叶级切点，来源为启动时登记的 RTL2Spec 文档及本轮原始端口。先由场景的输入事件表写定传播路、头部样本、载荷样本、采样请求和沿前读字来源。模型只做给定前提下的投影、真值和整数位型计算。活动沿、路由、采样时序与复位值沿用设计主规格的 inferred 条目。独立算术支持这些前提下的位型答案，前提的产品正确性仍待相应合同确认。[基线与输入证据](../design/l2_slice3_pipeline.md#已验收输入与可用证据) · 模型实现 (归档路径：`../../../model.py`)

| 实现与检查点 | 显式前态和相位 | 判据与适用边界 |
| --- | --- | --- |
| `project_commands`，SEL、OP、PAY、REQ-BROADCAST | `lanes` 为当前比较点已知的传播路集合，`header` 为该点的已知 ID、全选和读写资格来源，`payload` 为最后一次已知的合资格载荷，`sampled_req` 为该点已采样的请求。E− 使用旧历史，E+ 按输入事件表选用已更新或保留的历史。 | 路由与保持为结构候选。两地址分别以原始无符号编码计算，路 0 取各地址对 1024 的余数，路 1 保留 13 位。路 1 掩码和写字分别取对 2 和 2 的 137 次幂的余数。掩码与写字在两路持续呈现。地址的产品单位、实际消费位、掩码与字节的对应关系由 OPEN-CTRL-01、OPEN-ACK-01 承接。P-SELECT (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_design_document_zh.md#L111`) · P-PAYLOAD (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_design_document_zh.md#L129`) |
| `live_ack`，ACK-LIVE | 传入该相位已采样的请求位和该稳定点的两路反馈。I 和 E− 可见新的子 ACK，同时仍使用旧请求。 | ACK 映射采用结构真值表，输出为单个电平位。产品身份、接受、提交及阵列完成均归 OPEN-ACK-01。P-ACK (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_design_document_zh.md#L147`) |
| `sampled_return`，RETURN-PHASE/EMPTY/HOLD | 仅在写定的捕获沿使用该沿子读字和已知沿前路。用 `old_lane=None` 表示已知空读源。保持窗口使用此前按输入计算的答案；来源未知时省略读字输出预期。 | 子口是路 0 的 148 位字或路 1 的 137 位字。按无符号数嵌入上游 148 位字，路 1 高 11 位为零。选源与时序为结构候选，返回身份、有效及消费归 OPEN-RETURN-01。P-RETURN (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_design_document_zh.md#L165`) |
| `RESET_COMMANDS`，RESET-CMD/RETURN | 用于低相位稳定断言和释放后的命令及 ACK 清零比较。已知历史的读字保持或更新由调用场景单独给定。 | 固定零命令是结构候选。冷读字、平台恢复、在途和首笔有效读回按 OPEN-RESET-01 和 OPEN-RETURN-01 处理。P-RESET (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_design_document_zh.md#L183`) |

`Expected` 以来源和依据等级标记预期，构造时核对所有指定输出的位宽。场景通过 `input_levels` 从计划命令、反馈和复位构造 `input_fields`，再附上计划 `phase`；已选输入绑定在构造时复制并冻结。Checker 先核对 UID 的相位及沿号，并校验模型绑定的输入和相位；随后比较同一快照中的实驱输入、时钟及全部指定输出。两路 `Command` 向量每路比较九项，声明读字时比较完整 148 位。产品要求尚无独立来源的输出只在明确的结构样本窗口中比较，冷启动未知读字留空。物理路号和本地 UID 分别表示输出索引和观察义务，实际输出不参与构造预期。每个已计划相位必须完成规定的比较；`finish` 对账且不推进时钟。异常时账本保留未完成义务，释放顺序仍为 Execution、Backend、DUT。输入编码 (归档路径：`../../../transactions.py`) · 比较和义务账本 (归档路径：`../../../checker.py`)

### 后续模型自检的固定样本

以下样本以字面答案核对模型输出，并用相同输入只替换一条错误规则验证区分力。样本用于后续 `modelcheck`，当前阶段无该类执行证据。

| 样本 | 固定答案 | 应拒绝的错误规则 |
| --- | --- | --- |
| 从 H0 的 A 切到路 1。E1 送 `array=0x51, all=0, req=1, readen=0, writeen=0` 与 B。E2 保持其余输入，只将 `readen` 升为 1。两沿 ACK 为 00。 | E1+ 路 0 地址均零、掩码为 `0xA5`、写字为 A 之字；路 1 两资格为零，写/读地址为 `0x1555/0x0AAA`，掩码为 1，写字为 `(1<<136)+0x25`。E2+ 路 1 对应地址为 `0x1A56/0x03AB`，掩码为 0、写字为 `0x4A`。两沿两路 req 均为 1。 | 活动 00 强制采 B 或清零；只读时只更新读地址；未选路错误清掩码或写字。 |
| 用全选 A 同时投影两路。分别只把写地址改成 `0x1556`，只把读地址改成 `0x0AAB`。 | 原样本路 0 写/读地址为 `0x155/0x2AA`，路 1 为 `0x1555/0x0AAA`。两变体分别只把对应低位值改成 `0x156` 与 `0x2AB`，路 1 保留变体全宽。全选 A 的路 1 写字为 `(1<<136)+0x25`。 | 互换两地址；路 0 多保留一位；路 1 写字裁到 136 位。 |
| 固定 H0，在 I 令 ACK 对依次为 00、01、10、11，随后保持 01，沿前撤销输入 req 并推进一沿。 | 已采样 req 为 1 的四个答案为 0、1、1、1；已采样 req 为 0 的四个答案均为 0。撤销时 E− 为 1、E+ 为 0。 | 只用已选路 ACK、等待两路、用原始 req 提前撤销或仅在上升沿更新 ACK。 |
| 固定非零 U0/U1，分别从 H0 切路 1、从 H1 切路 0，再从 H∅ 送相同路 1 历史的首个活动命令。 | 两个切路 E+ 分别为 `(1<<147)+(1<<142)+0x15` 与 `(1<<136)+0x2A`，后者高 11 位均零。H∅ 的首个活动 E+ 为 0。取已知读字后，在 I 换成 V0/V1 时保持相应 U0/U1。 | 用沿后新路或实时子读字、对路 1 符号扩展、把已知空读源与未知冷读字合并为同一规则。 |

自检准备使用独立的固定值构造正确快照，比较冻结的错误规则生成的预期。输入错配与相位错配对照只替换绑定中的一个输入或 `phase`，保持其余向量与输出一致，要求 Checker 拒绝且 `finish` 留下该 UID 的未结义务。另用正确绑定和完整交付结清，再用漏交付样本验证完成门槛。模型与比较器自检均为设施证据。

### 公共事务 API、相位和完成预算

`Command` 和 `Feedback` 分别要求九个命令字段和四个反馈字段。两者均可由完整构造参数或 `from_mapping` 构造，`drive` 和 `edge` 也接受对应的完整映射。映射入口复制并核对键集合，拒绝缺失或未知字段。每个值必须为相应位宽的非负 Python `int`，包括复位的一位值。`bool`、字符串和字段内的 `None` 均无效。全零向量通过 `Command.idle()`、`Feedback.idle()` 显式创建，定向变化可用 `dataclasses.replace` 基于该向量构造。调用时省略整个 `command`、`feedback` 或 `reset` 参数（或传 `None`）表示保留该通道此前的完整电平，初始电平为空闲、复位低。空映射和部分映射会在驱动和登记观察之前报错。

| API 或观察事件 | 本地义务与预算 |
| --- | --- |
| `drive` | 在低相位发射一次完整端口向量，组合稳定后取得 I 快照并比较，预算为零个上升沿。可只改变反馈并比较组合 ACK 与读字保持。 |
| `edge` | 发射一次，E− 比较实驱输入及指定前态，保持这些输入到第一个稳定 E+ 并再次比较。以同一调用的 `/before` 和 `/after` 两条记录区分两个观察，预算为恰好一个上升沿。采样证据为两份真实快照和规定 E+ 的输出字段比较。 |
| `reset` | 在零个上升沿内完成断言前、断言后、释放后三次低相位观察，显式发射空闲命令和反馈。断言及释放后比较双路命令与 ACK，冷读字无预期。 |
| ACK 和返回 | ACK 在指定 I/E−/E+ 稳定点核对。读字按场景在 E+ 核对完整 148 位，或在 I/E− 核对既知字保持。两项分别比较，ACK 高与读字有效、目标接受或提交之间仍缺独立合同。 |
| `finish` | 每个已登记相位的实际输入、指定输出、相位及沿号都须结清，且至少进行一次输出比较。一次调用的时间预算为零沿；缺交付、错相位或字段失败保留在账本。 |

调用方法固定相位，输入入口不接受 `phase` 覆盖。驱动要求时钟处于低相位，Checker 校验实际快照的时钟、采样相位和沿号。等待低相位及组合稳定与等待首个上升沿交付各用 5 秒模拟器看门狗。场景的观察预算仍采用零沿、单沿及规格规定的有限历史，产品 ACK 和返回的期限由各自合同确定。覆盖沿用当前实现，只消费完成比较的快照，覆盖目标见上文。

已提供的生产旁证是该基线下命令绑零，父级、控制器及目标实现不在闭包内。域外 ID、全选无请求、读写同高、未选路 ACK 及位宽边界值适用于已记录的叶级结构区分，按场景建立前态和观察相位。控制器与集成负责人在 OPEN-CTRL-01 补合法组合、发射历史和入口许可。目标与控制器接口负责人在 OPEN-ACK-01 补与目标身份关联的接受、提交及阵列完成证据，在 OPEN-RETURN-01 补数据归属、有效和消费证据。平台复位及时序恢复承接 OPEN-RESET-01。当前设施复验和后续功能回执承接 OPEN-EXEC-01。 生产旁证 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_design_document_zh.md#L404`) · [OPEN 条目与责任](../design/l2_slice3_pipeline.md#主要验证风险与独立规格待决项)

### 后续基础 API 用例的最小诊断序列

取前文 H∅、H0、U0/U1 的一个已选路读历史，对应 SEL-HIT、REQ-BROADCAST、ACK-LIVE、RETURN-EMPTY、RETURN-PHASE 及 RETURN-HOLD 的代表性样本。整套场景、分箱与配对仍按各自规格执行。

| 操作 | 固定比较或独立性质 |
| --- | --- |
| `reset()` 建立 H∅ | 比较断言和释放后的两路全部命令字段及 ACK 为零。核对三份同沿号的 I 快照，冷读字留空。 |
| `edge()` 发 H0 的命令 A，给两子字 U0/U1、ACK 为 00 | E− 比较清零命令/ACK。首个 E+ 上两路 `req=1`、上游 ACK=0、上游读字为 0（沿前空选）。路 0 其余字段为 `array=0x50, all=0, readen=1, writeen=0, be=0xA5, addr=0x155, addr_rd=0x2AA, indata=A.indata`。路 1 的掩码为 1、写字为 `(1<<136)+0x25`，其余选路字段为零。 |
| `drive()` 仅把路 0 ACK 改为 1 | I 仍在第一沿后，比较两路命令保持、上游 ACK 为 1、上游完整读字仍为 0。该步区分 ACK 快照与读回捕获，也可检出提前推进时钟。 |
| `edge()` 保持命令和反馈 | E− 全部上述值保持，第二次 E+ 命令与 ACK 保持，上游完整字固定为 `U0=(1<<147)+(1<<142)+0x15`。两路子字可区分，临时用 U1 作为错误期望应在第二次 E+ 的读字比较失败。 |
| `finish()` | 对账八份比较记录（复位三份、两次沿操作各两份、沿间一份），上升沿总数恰为二。每次沿操作的两份快照都核对相同实驱输入。 |

命令呈现、ACK 和读回时点采用前文来源的结构候选。固定结果由输入向量和已知历史预先给定，裁剪结果用独立整数位投影核对。沿间零上升沿、成对输入不变与快照记录守恒可直接核验；产品正确性仍依赖对应 OPEN 的独立来源。本表承接后续授权的基础 API 用例，本阶段只执行设施准入与观察对照。

环境自检用相同的字段比较和覆盖入口。根 fixture 根据 `selftest` 标记创建 `capture=False` 的组。正式回归据同轮功能覆盖 JSON 核对五个行为组的计数。当前原生封装的 SWIG 迭代器在 Toffee 读取事件向量时中止，错误记录见 `results/20261209T110250Z-545ff363/stderr.log`。工程内的 `SliceClockBackend` 使用该向量的索引接口把真实事件交给 Toffee；时钟推进、事件处理和相位仍由 Toffee 和原生 XClock 管理。更换生成包时需重验此适配。

后续执行引用当前构建和签名 run、精确 nodeid、实际种子、比较日志、波形窗口与覆盖记录，保留真实终态。RESET-INIT 仍需有效构建与时间零观察，五项 OPEN 分别依赖对应的独立合同或签名执行证据。


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### L2Slice_3 — Verification spec

状态：`public-292ba8ef6 / DefaultConfig` 的 RTL2Spec 已由 Master 验收
（`task-000027`，`output-master-20261208/validation.json` SHA-256
`450592e7cf4131c063897a8fe9e06f2a6da6d05697308d10984c95135e4456da`）。
正式 ToffeeUT 尚未启动。

#### 范围与假设

[设计规格](../design/l2_slice3_pipeline.md)记录公开端口及当前配置。
driver 分别驱动父命令和两路子反馈；monitor 区分沿前、沿后和沿间
稳定窗口；checker 从已知输入历史建立预期，不以内部寄存器替代 oracle。
在合资格场景通过比较后再记功能覆盖。

#### 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|
| `P-SELECT` / `FC-SELECT` | 覆盖 128 个 ID，交叉 req/all 与空选、两路和旧选择；重点 0x46/47/50/51/58/59 | 本版比较域和公开位宽；生产合法域待确认 | `CK-SELECT`：检查传播资格和状态保持 | `CASE-SELECT` / `COV-SELECT` |
| `P-PAYLOAD` / `FC-PAYLOAD` | 读写四组合，地址高位、掩码位 0 及高位、写字宽度分界 | 端口位宽和已知输入历史；并发合法性待确认 | `CK-PAYLOAD`：核对成组更新、截断和地址门控 | `CASE-PAYLOAD` / `COV-PAYLOAD` |
| `P-ACK` / `FC-ACK` | 子 ACK 四组合、未选路应答、撤请求、有限等待 | 采样 req 与 ACK 真值表，非提交合同 | `CK-ACK`、`CK-COVER-WAIT`：沿间组合传播及双路请求历史 | `CASE-ACK` / `COV-ACK`、`COV-WAIT` |
| `P-RETURN` / `FC-RETURN`、`FC-INPUT-CONTRACT` | 明确建立沿前空选与两路历史，切换、全选、ACK 00、沿间扰动 | 已知输入历史与零扩展，不证明事务归属 | `CK-RETURN`、`CK-COVER-EMPTY`、`CK-API-INPUT`：检查旧选择、保持及对照 | `CASE-RETURN` / `COV-RETURN`、`COV-EMPTY` |
| `P-RESET` / `FC-RESET` | 非零命令和读字，沿间断言，分别跨活动及非活动沿，再释放 | 已知历史和稳定采样窗口；平台首返回待确认 | `CK-RESET`：分开比较异步清命令和沿更新读字 | `CASE-RESET` / `COV-RESET` |

#### 完成条件与缺口

- `OPEN-CTRL-01`、`OPEN-ACK-01`、`OPEN-RETURN-01`：需独立依据
  确定生产命令域、目标接受与阵列提交、返回归属和控制器消费。
- `OPEN-RESET-01`：需平台复位释放、在途取消、首个有效返回与四态观察证据。
- `OPEN-EXEC-01`：原显式失败 smoke 为 `test_l2_slice3_pipeline_smoke.py`；
  本次规格验收未执行原生构建、仿真、覆盖或产品 Checker。

#### 接入状态（2026-11-16）

`mbist/l2_slice3_pipeline` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。

## Schema2 入库与复验

- [RTL2Spec 来源逐行映射](l2_slice3_pipeline-line-map.md) 保留规格段落与原证据的对应关系。
- 来源：Master `8801` / `task-000002` / `13876e6bcab8427cb8d5688866a21ca4`，签名全量 `results/20261210T051930Z-c338f33f`。
- Master 项目语义：`INCOMPLETE`；功能覆盖 100.0% 仅适用于已登记计分范围。未确认要求和排除项保持原结论。
- [来源清单](../../../manifest/l2_slice3_pipeline-ucagent.json) 保存收据哈希、逐节点结果和迁移关系。测试入口为当前 suite 的 `ucv run --dut`，历史单项目入口仅用于说明原运行。
