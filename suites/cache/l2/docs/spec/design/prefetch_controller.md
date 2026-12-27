
# prefetch_controller 设计规格

## DUT、版本与工程入口

本轮验证对象是香山公开主线 `public-9b0eeb0a5`、`DefaultConfig` 下的 `dut:l2/prefetch_controller`，SystemVerilog top 为 `PrefetchController`。`baseline.json` 记录 commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`、DUT、top 和当前 RTL 摘要；本轮基线记录以这些启动输入身份为准，不以历史交付结论代替。[baseline.json](../../../manifest/prefetch_controller.json) · [输入盘点](../../../manifest/prefetch_controller.json)

当前唯一 RTL 输入为 `inputs/rtl/PrefetchController.sv`，由 `CIRCT firtool-1.162.0-param` 生成，543 个物理行，SHA-256 为 `ff3ba9529aef781f817da210c9bfac42a41a32d1f4047d8d268db07bfaa7262e`。模块没有可配置参数；所有端口宽度和常量均为当前 DefaultConfig 闭包的固定实现。登记的构建配方为单文件、top `PrefetchController`、空附加文件列表、空宏和空 include 目录、`timing=false`，后续只认可按该配方生成并经受管构建核对的新回执。[RTL](../../../manifest/prefetch_controller.json) · [构建配置](../../../manifest/prefetch_controller.json)

工程入口使用 `ut_project/workspace.json` 登记的 schema 2 布局：DUT 键 `prefetch_controller`、fixture `conftest.py`、环境入口 `env/__init__.py`、测试根 `tests`、设计规格 `docs/spec/design/prefetch_controller.md` 和验证规格 `docs/spec/verification/prefetch_controller.md`。本阶段只完成输入盘点和范围约定，不把骨架生成、文档完成或后续计划记作 RTL 功能通过。[workspace.json](../../../workspace.json) · [pytest.ini](../../../pytest.ini)

## 历史节点对应与真实变更

旧交付对象为 `public-292ba8ef6`、commit `292ba8ef6aa8095595a480d08030cbfbd1947259`，其他顶层键仍为 `prefetch_controller` / `PrefetchController`。`previous_project` 是只读参考：其中旧设计规格记录旧 RTL SHA-256 `8fac9684de2e69338711efd15eb34382f8a2a0a9d04cabcded25eaf9c719698b` 与 `firtool-1.149.0-param`，旧交付结论为 `INCOMPLETE`。本工作区没有保留旧 RTL 文件，不能从旧规格伪作逐字节 diff。[previous_project 设计规格](../../../manifest/prefetch_controller.json) · [baseline.json](../../../manifest/prefetch_controller.json)

当前规格已直接复核：当前 RTL 与旧规格所记载的旧节点保持相同 top、端口面和 543 行规模，因此沿用下列语义 ID 作为可比节点：行为族 `G-RESET`、`G-DEMAND`、`G-FEEDBACK`、`G-LATENCY`、`G-UPDATE`、`G-DEGREE`、`G-INTEGRATION`，实现表征 `P-RESET`、`P-DEMAND`、`P-FEEDBACK`、`P-LATENCY`、`P-UPDATE`、`P-DEGREE`，开放项 `OPEN-*` 与检查点 `CK-*`。本工作区没有旧 RTL 文件，不能独立复核旧节点字节或断言旧实现与新实现语义相同；ID 仅作历史定位，不代表新 RTL 功能相同。已确认的真实变更是 RTL 字节摘要由旧 SHA 变为当前 SHA、生成器版本由 `1.149.0` 变为 `1.162.0`；所有要求都重新对当前 543 行 RTL 定位，所有旧构建、旧运行、旧波形和旧覆盖均不作为当前基线证据。

旧交付保留的未决事实也继续保留：当前端口只能直接观察六个恒值候选输出，内部统计、窗口、切片、等级及非零增量和没有导出；旧问题 `BUG-001-CASE-001-coverage-requirement-consistency` 和原 `INCOMPLETE` 不因基线更新而自动关闭。后续必须用新工作区 `results/` 下的受管构建、真实定向与完整运行重新确认，保留任何真实 FAIL、ERROR、XFAIL、SKIP、UNCERTAIN 与 OPEN。[旧问题](../../../manifest/prefetch_controller.json)

## 输入依据与责任边界

当前 `document_mode=derive`，启动输入中没有独立接口协议、微架构算法条款、父级接线材料或消费者合同。因而：

- `baseline.json`、`COVERAGE-POLICY.json` 和当前 RTL 的物理身份可确认，但不能证明 DUT 功能正确。
- 从当前 RTL 归纳的 `P-*` 行为只标记为 `inferred`，用于确定观察面、激励和检查方案；它们不是已签核的正确性要求。
- 缺少独立依据的接口、策略、位置编码、可达性、系统承接、可观察性、oracle 和环境证据均标记为 `open`，写明关闭动作。
- 历史规格、旧测试、旧模型和旧覆盖只能提示复用位置或缺口，不能升级为 `confirmed`，也不能代替本轮执行。

| 范围 | 本 DUT 观察与责任 | 本层外或尚未证明 |
|---|---|---|
| 输入采样 | 每个上升沿采样 `io_isDemandTrain`、四路 `valid` 与四路 16 位 `latency`。主过程另响应高有效异步 `reset`。 | 输入没有 `ready`、队列或逐笔回执。训练与反馈的合法并发、连续高语义、无效 payload 约束及父级连线均待独立证据。 |
| 需求窗口统计 | 8 位计数器累计沿前训练高样本；沿前计数为 255 且本沿训练高时形成窗口边界并清零。 | 256 高样本窗口是 RTL 归纳；没有独立算法条款，也没有窗口或边界导出。 |
| 反馈延迟暂存 | 四组 16 位切片在独立时钟过程内更新，不受主过程异步复位分支门控；要求保留有效位、阈值、舍入和跨沿相位。 | 16 位编码的物理单位、计量起止、四 lane 合法域及真实生产者映射未知。 |
| 延迟估计与比较 | 非复位沿把四份旧切片做 16 位模和并逻辑右移两位得到估计；边界保存旧估计快照，并按旧估计、旧快照和严格半降幅计算下降谓词。 | 算法正确性、回卷、阈值、舍入及快照时序无独立合同；估计和谓词不直接导出。 |
| 控制更新与输出 | 六路各有 20 位模增量链、2 位等级和活跃位；边界按二补码符号和下降谓词更新，六个具名 2 位输出为 `{0, active}` 连续输出。 | 从有效复位和公开输入能否到达非零增量、非活跃、等级变化及 `00` 尚未证明；六路同值低位身份和真实消费者语义未知。 |
| 系统行为 | 本闭包没有预取请求、完成、取消、重放、刷新、排空或错误端口。 | 是否适用、应由哪一层承接、完成期限和效果均未证明；不得把无端口写成不适用，也不得由本叶块测试宣称系统行为已验证。 |

### 端口与采样精度

顶层共有 11 个输入和 6 个输出：输入是 `clock`、`reset`、`io_isDemandTrain`、四路 `io_pfFeedbackVec_<lane>_dataRefill_valid` 和四路 16 位 `io_pfFeedbackVec_<lane>_dataRefill_bits_latency`；输出是 `io_l2PfFbCtrl_streamDegree`、`io_l2PfFbCtrl_strideDegree`、`io_l2PfFbCtrl_bertiDegree`、`io_l2PfFbCtrl_smsDegree`、`io_l2PfFbCtrl_vbopDegree`、`io_l2PfFbCtrl_pbopDegree`，均为 2 位。[RTL 声明](../../../manifest/prefetch_controller.json) (L46-L64)

采样计划必须把复位变化、时钟上升沿、沿前激励和沿后稳定输出分开记录；四路 `valid` 与 16 位 payload 按 lane 身份完整保留，无效 lane 的 payload 也不能丢弃。六路输出分别按名称、完整 2 位值比较，不以标签命中、目录结构或运行退出码代替比较。[RTL 起始/复位](../../../manifest/prefetch_controller.json) (L146-L199) · [RTL 更新](../../../manifest/prefetch_controller.json) (L200-L364) · [RTL 切片](../../../manifest/prefetch_controller.json) (L366-L408) · [RTL 输出](../../../manifest/prefetch_controller.json) (L536-L541)

### 观察精度对账

以下清单补充 `OPEN-OBSERVABILITY-01`，把规格语义、源码读写者与生成端口放在同一张表中；内部状态没有导出不等于需要导出，但在缺少独立消费者合同、结构性质或合法观察证据前，均不能宣称对应行为已检查。

| 字段/行为 | 内部语义宽度与源码读/写者 | 实际公开观察面 | 消费者/合法域 | 当前判断与关闭条件 | 对结论的影响 |
|---|---|---|---|---|---|
| 需求窗口与 `epochEnd` | `demandCnt[7:0]`；L142 与 L318-L321 写，L142/L201-L206 读 | 无计数或边界端口；只能记录训练输入与六输出 | 真实训练事件、连续高语义和窗口长度未知 | 保持未决；需 producer/策略合同，以及能区分第 255/256 个高样本的允许内部观察、性质或消费者证据 | 恒值输出不能证明计数偏一、清零或错拍正确 |
| 四路反馈切片 | 四份 16 位 `latencyAvgSliceVecReg_*`；L375-L407 在独立时钟过程写，L143-L145 读 | 四路输入完整可见，切片无输出 | 四 lane 物理单位、掩码组合与无效 payload 约束未知 | 保持未决；需合法生产域和切片更新的独立观察或适用性质 | valid 门控、500 阈值、模加右移及独立覆盖不能仅由引脚签核 |
| 延迟估计与下降谓词 | `latencyAvg`、`latencyLastEpoch` 各 16 位，`latencyDown` 1 位；L121-L145/L207-L209 写读 | 无内部状态或谓词端口；外部历史与六输出可见 | 算法策略、模回卷、严格半降幅及快照相位未知 | 保持未决；需批准算法、独立手算算例和可区分内部观察或性质 | 六输出同为 01 时不能证明除四、回卷、快照或谓词正确 |
| 六路更新链 | 每路 20 位累积量、四份 20 位增量切片、20 位增量和、1 位 active、2 位 level；L66-L119、L200-L364 写读 | 仅经 L536-L541 导出 active 低位；其余字段不可见 | 零增量角色、非零/非活跃/等级语义和真实消费者未知 | 非零、非活跃和等级路径保持未决；00 若可由公开输入到达则可直接比较，其余需公开见证或受约束证明 | 正常 reset 后保持 01 不能证明完整更新链和等级迁移 |
| 六路 degree 输出 | 六个 2 位端口，连续取 `{1'b0, activeVec_i}`；L536-L541 | 输出值、位宽和名称完整可见 | 消费者编码、预算与控制语义未知；当前六路同值时路由身份不可区分 | 输出值可比，通道身份和消费者语义保持未决；需消费者合同或可区分集成证据 | 只能签核实际观察到的输出值，不能签核同值通道映射和预算效果 |
| 复位覆盖与跨过程相位 | `reset` 驱动主过程异步分支 L146-L199；反馈切片在 L375-L408 同步推进且不被该分支门控 | reset/clock/输入及六输出可见；内部状态与切片不可见 | 复位源、断言/释放窗口、训练与反馈并发合法性未知 | 保持未决；需当前基线复位合同和覆盖四种相位的内部观察或结构证据 | 复位稳定后 01 不能证明主状态逐项清零或反馈切片被清除 |

这些观察项继续由 `OPEN-PROTOCOL-01`、`OPEN-PARENT-BINDING`、`OPEN-PHYSICAL-01`、`OPEN-POLICY-01`、`OPEN-REACH-01`、`OPEN-APPLICABILITY-01`、`OPEN-OBSERVABILITY-01`、`OPEN-ORACLE-01` 与 `OPEN-ENV-01` 承接，检查点只规定拟比较内容和完成义务，不把结构占位当作已执行证据。

## 主要风险与未决项

1. **实现描述被误当合同。** 当前只有 RTL，所有 `P-*` 都是实现表征；若后续测试只复制 RTL 算法作为 expected，会把同源错误当通过，只能用独立带来源条款或明确标记的 `inferred` 表征，不得宣称架构正确。
2. **公开输出可区分力不足。** 六路从有效复位起候选恒为 `01`，无法单靠引脚验证 256 拍窗口、四 lane 门控、阈值 500、右移、严格半降幅、内部等级或同值通道映射。必须区分实际公开比较、结构性质、独立观察和残余缺口。
3. **复位跨过程。** 主状态异步清零，而四个反馈切片只在 `posedge clock` 更新且不由 `reset` 门控；无上升沿异步复位、复位高沿和释放首沿可能保留或覆盖切片。当前没有独立复位合同，不能按偏好定义唯一预期。
4. **无效或非法端口压力。** 端口压力可检验实现表征，但若尚无 producer 合法域，不能把任意位型压力当成正常功能证据。
5. **构建与启动初始化。** 现阶段没有当前基线原生包或运行回执。初始化分支与随机寄存器初始化只用于后续环境审计，不得以内部强写、修改 RTL、改宏或未绑定构建身份的方式制造覆盖或成功。
6. **旧结论污染。** 旧 `INCOMPLETE`、旧问题、旧通配路径与旧收据都属于旧 RTL；当前重新绑定后才能比较节点，未重跑节点必须保持未测或残余。

## 覆盖目标与退出约定

覆盖合同来自 `COVERAGE-POLICY.json`：单个 RTL 文件共 543 个物理行；最终原始原生覆盖目标为 line `99`、branch `99`、toggle `90`（百分数），同时任务还要求最终原始行覆盖率严格大于 `60%`。严格大于 60% 是额外最低门槛，不能替代 99% 行目标；functional coverage 采用 Toffee 默认目标，每个正权重 cover group、point 和 cross 目标 100%，不得删除分箱、降低目标、缩小交叉、扩大豁免或用场景标签代替真实采样。禁止用旧覆盖、未签名或不匹配构建的计数补齐当前结果。[COVERAGE-POLICY.json](../../../manifest/prefetch_controller.json)

本任务要求两类结论分别表述：

| 结论类型 | 成立条件 | 不成立时如何交付 |
|---|---|---|
| 报告交付 | 当前工作区有真实输入盘点、设计/验证规格、受管构建与运行记录、逐例结果、覆盖审计和残余清单；每项结论绑定当前 RTL、构建、种子、精确 nodeid 或波形窗口。 | 可以如实交付 `INCOMPLETE` 或带已归因 FAIL 的报告，但不得写成硬件通过；保留原始失败和未确认项。 |
| 硬件验收 | 所有必验行为有独立依据和实际比较，所有 active 场景真实执行且完成义务结清，无未偿还会阻塞的真实失败，原生覆盖达到 99/99/90 且原始行严格大于 60%，功能覆盖达到 100%，残余无阻塞项，最终 Checker 通过。 | 未达到即保持 `INCOMPLETE`；OPEN、UNCERTAIN、未运行、环境阻塞、覆盖缺口以及真实 FAIL 不因工作流结束自动变成 PASS。 |

开工前每个要求都要有行为归属和检查点，实施后逐项对账 `reached`、`checked`、独立 oracle 与完成义务；覆盖缺口必须反馈到需求或用例，不以登记残余代替补测。缺失的独立资料不能伪造为 `confirmed`。若只能构造 RTL 表征，则只能报告已观察到的引脚行为和残余，不能宣称相应 `OPEN-*` 已关闭或整个 PrefetchController 已硬件验收。

## 设计要求与检查方案

以下 `P-*` 是当前 RTL 的 `inferred` 行为表征，定义后续如何观察和区分实现差异；`OPEN-*` 记录缺少独立确认的合同。它们用于本阶段范围约定，不表示后续场景已经实现或执行。

```yaml
kind: design
dut: prefetch_controller
behavior_groups:
  - id: G-RESET
    behavior: "CTX-RESET: 高有效复位优先建立主统计状态起点，四路反馈切片由其独立时钟过程推进。"
    source: "inputs/rtl/PrefetchController.sv#L146-L199,L366-L408"
    responsibility: "本层负责异步主复位、沿门控和输出复位表征；复位来源、释放时序及生产并发由 OPEN-PROTOCOL-01 与 OPEN-PARENT-BINDING 承接。"
    requirements: [P-RESET, OPEN-PROTOCOL-01, OPEN-PARENT-BINDING, OPEN-APPLICABILITY-01, OPEN-OBSERVABILITY-01, OPEN-ENV-01]
  - id: G-DEMAND
    behavior: "CTX-DEMAND: 8 位计数累计非复位训练高样本，在沿前计数 255 且本沿训练高时形成边界。"
    source: "inputs/rtl/PrefetchController.sv#L120,L142,L146-L206,L318-L321"
    responsibility: "本层负责训练采样、8 位计数和边界条件；真实训练事件、窗口长度和合法电平由 OPEN-PROTOCOL-01 与 OPEN-POLICY-01 承接。"
    requirements: [P-DEMAND, OPEN-PROTOCOL-01, OPEN-POLICY-01, OPEN-OBSERVABILITY-01]
  - id: G-FEEDBACK
    behavior: "CTX-FEEDBACK: 四路反馈分别按 valid、共享旧估计、500 阈值、模加右移和独立覆盖规则更新 16 位切片。"
    source: "inputs/rtl/PrefetchController.sv#L366-L408"
    responsibility: "本层负责四 lane 同时采样、门控、截断和暂存；延迟单位、合法掩码及真实回填映射由 OPEN-PROTOCOL-01、OPEN-PARENT-BINDING 与 OPEN-PHYSICAL-01 承接。"
    requirements: [P-FEEDBACK, OPEN-PROTOCOL-01, OPEN-PARENT-BINDING, OPEN-PHYSICAL-01, OPEN-POLICY-01, OPEN-OBSERVABILITY-01]
  - id: G-LATENCY
    behavior: "CTX-LATENCY: 非复位沿对四份旧切片作 16 位模和右移两位；边界保存旧估计快照并按旧估计严格半降幅计算谓词。"
    source: "inputs/rtl/PrefetchController.sv#L121-L145,L207-L209"
    responsibility: "本层负责有限位宽算术、跨沿使用和比较；算法意图、物理计量及独立 expected 由 OPEN-POLICY-01、OPEN-PHYSICAL-01 与 OPEN-ORACLE-01 承接。"
    requirements: [P-LATENCY, OPEN-PHYSICAL-01, OPEN-POLICY-01, OPEN-OBSERVABILITY-01, OPEN-ORACLE-01]
  - id: G-UPDATE
    behavior: "CTX-UPDATE: 六条状态链用 20 位模增量、二补码符号、下降谓词与 2 位等级在边界迁移活跃位。"
    source: "inputs/rtl/PrefetchController.sv#L66-L119,L124-L141,L200-L364"
    responsibility: "本层负责六路候选状态更新和边界清零；零增量策略、非零及非活跃可达性和独立算法由 OPEN-POLICY-01、OPEN-REACH-01 与 OPEN-ORACLE-01 承接。"
    requirements: [P-UPDATE, OPEN-POLICY-01, OPEN-REACH-01, OPEN-OBSERVABILITY-01, OPEN-ORACLE-01]
  - id: G-DEGREE
    behavior: "CTX-DEGREE: 六个具名 2 位 output 以常零高位和各自活跃位连续导出控制码。"
    source: "inputs/rtl/PrefetchController.sv#L536-L541"
    responsibility: "本层负责输出位型、连续传播和逐端口比较；消费者编码、预算语义与常值通道身份由 OPEN-PHYSICAL-01、OPEN-PARENT-BINDING 和 OPEN-OBSERVABILITY-01 承接。"
    requirements: [P-DEGREE, OPEN-PARENT-BINDING, OPEN-PHYSICAL-01, OPEN-REACH-01, OPEN-OBSERVABILITY-01, OPEN-ORACLE-01]
  - id: G-INTEGRATION
    behavior: "CTX-INTEGRATION: 上游提供训练、反馈与复位，下游读取六个 degree；预取请求、逐事务完成、取消、重放、刷新、排空和错误恢复均不在当前端口。"
    source: "inputs/rtl/PrefetchController.sv#L46-L64,L146-L408,L536-L541"
    responsibility: "本层责任止于实际端口采样和连续输出；父级接线、消费者语义、系统事务与适用性由 OPEN-PROTOCOL-01、OPEN-PARENT-BINDING、OPEN-PHYSICAL-01、OPEN-APPLICABILITY-01、OPEN-ENV-01 承接。"
    requirements: [OPEN-PROTOCOL-01, OPEN-PARENT-BINDING, OPEN-PHYSICAL-01, OPEN-APPLICABILITY-01, OPEN-ENV-01]
requirements:
  - id: P-RESET
    statement: "当前 RTL 表征为：高有效 reset 异步将主过程的需求计数、当前估计与上一窗口快照、24 个增量切片、6 个增量和、6 个 20 位累积量及 6 个等级置零，并将 6 个活跃位置一；独立 always @(posedge clock) 的四个反馈切片不被 reset 清零。该实现表征不等于已确认复位合同。"
    precondition: "在独立合法域尚未确认时，仅以有效 reset 和公开端口构造复位前反馈前缀、无沿脉冲、高电平跨沿、边界重叠及释放首沿；不得以内部强写建立前态。"
    observation: "记录 reset 与 clock 的相对时刻、沿前全部输入及沿后稳定六输出；复位稳定后的 01 只能观察输出起点，不能证明反馈切片或未导出主状态逐项清除。"
    timing: "当前 RTL 中 reset 拉高即异步复位主过程，无需时钟沿；反馈切片只在下一次 posedge 更新，并在该沿读取沿前 latencyAvg。reset 高期间主过程每沿保持复位值，释放后首个正常 posedge 才推进主状态；独立合同须确认断言、释放及反馈并发相位。"
    source: "inputs/rtl/PrefetchController.sv#L146-L199,L366-L408; inferred-only-not-contract"
    basis: inferred
    next_action: "由接口/设计负责人提供当前基线复位合同；否则只保留 P-RESET 的 RTL 表征，不关闭 OPEN-PROTOCOL-01。"
  - id: P-DEMAND
    statement: "当前 RTL 表征为：非复位上升沿用 8 位 demandCnt 累计 io_isDemandTrain 为高的样本；沿前 demandCnt 全为 1 且本沿训练为高时形成 epochEnd，同沿清零 demandCnt 与六路累积量，否则高训练样本加一、低样本保持。按该表征，窗口在第 256 个非复位高训练沿形成。"
    precondition: "需独立确认训练高/低语义、连续或非连续累计、无效周期、窗口长度以及与反馈、复位并发的合法性；当前只可按公开输入历史施加候选激励。"
    observation: "demandCnt 与 epochEnd 未导出；记录每沿完整输入、由外部历史派生的候选边界标签和六输出，单靠公开恒值不能区分计数偏一或边界错拍。"
    timing: "当前候选在有效复位后的第 256 个非复位高训练沿使用沿前计数形成 epochEnd，其清零与状态后果从该沿稳定后观察；有效复位优先于训练。合同须确认采样沿与优先级。"
    source: "inputs/rtl/PrefetchController.sv#L120-L146,L200-L206,L318-L321; inferred-only-not-contract"
    basis: inferred
    next_action: "设计负责人提供窗口策略和批准算例，关闭 OPEN-POLICY-01 对应部分。"
  - id: P-FEEDBACK
    statement: "当前 RTL 表征为四 lane 各在 posedge 独立更新 16 位 slice：valid=0 时写入沿前 latencyAvg；valid=1 且 latencyAvg=0 时直接写入输入 latency；valid=1、latencyAvg!=0 且 latency>500 时写入 latencyAvg；其余 valid 样本写入 (latencyAvg+latency) mod 2^16 的逻辑右移一位结果。"
    precondition: "16 位 latency 的计量单位、501 以上编码及特殊值、四路 valid 掩码组合和与训练/复位的合法并发均未确认；必须保留无效 lane 的原始 payload，但不得把任意端口压力当正常反例。"
    observation: "四个 slice 与 latencyAvg 未导出；公开运行须保留四路 valid/payload 和跨沿输入历史，内部语义只能由允许的内部观察、适用结构性质或独立消费者证据支持。"
    timing: "四 slice 在独立 posedge 过程更新，不受 reset 主分支门控；主过程也在同一 posedge 由沿前 slice 更新 latencyAvg，因此当沿写入的 slice 最早由下一次 posedge 的估计消费。与复位边沿重合时需按实际调度记录沿前 latencyAvg。"
    source: "inputs/rtl/PrefetchController.sv#L366-L408; inferred-only-not-contract"
    basis: inferred
    next_action: "回填生产者提供物理计量与掩码合同，关闭 OPEN-PROTOCOL-01、OPEN-PHYSICAL-01 对应部分。"
  - id: P-LATENCY
    statement: "当前 RTL 表征为：每个非复位 posedge 用四份沿前 slice 的 16 位模和取 [15:2] 并补两位零得到新 latencyAvg；epochEnd 同沿将沿前 latencyAvg 写入 latencyLastEpoch，并用沿前 latencyAvg 与 latencyLastEpoch 判定 latencyDown。latencyDown 为 latencyAvg<latencyLastEpoch 且 (latencyLastEpoch-latencyAvg)>floor(latencyLastEpoch/2)。"
    precondition: "需独立确认滚动平均、16 位模回卷、固定除四、严格半降幅、阈值边界和快照窗口；当前只对候选表征构造可区分历史，不把 RTL 公式当正确性 oracle。"
    observation: "latencyAvg、latencyLastEpoch 与 latencyDown 未导出；记录外部历史、边界标签和六输出，且只有配合可区分内部观察或独立性质时才能签核算术或快照语义。"
    timing: "latencyAvg 在非复位沿由沿前 slice 更新；epochEnd 的边界快照及 latencyDown 对 active/level 的使用均取沿前值，同时累积量清零，相关公开输出后果从该沿稳定后观察。"
    source: "inputs/rtl/PrefetchController.sv#L121-L145,L207-L209; inferred-only-not-contract"
    basis: inferred
    next_action: "设计负责人提供平均、回卷、严格半降幅和快照独立合同与正反算例。"
  - id: P-UPDATE
    statement: "当前 RTL 表征为六路各自维护 20 位累积量、四份 20 位增量切片、20 位增量和、1 位 active 与 2 位 level。非复位沿先用沿前增量和更新累积量，epochEnd 时改为清零；24 份增量切片每沿无条件清零，增量和取沿前四份切片的 20 位模和。epochEnd 根据沿前累积量的二补码符号、active、level 与 latencyDown 迁移：active=1 时仅负累积且 level=0 会失活，否则保持；active=0 时正累积或 level=0 且 latencyDown 为真会激活。level 在 active 时对正累积饱和增、对负累积在 level=0 时置三否则减一、对零累积保持；在 inactive 时对正累积置一、对非零等级递减，其余保持。"
    precondition: "需独立确认零增量角色、非零及负累积、非活跃、等级饱和和下降恢复的策略与可达域；候选可达性分析须从有效 reset、当前 DefaultConfig 和公开端口出发，不把内部强写或随机初始化当正常前态。"
    observation: "累积量、增量链、active 与 level 均不直接导出；六路两位输出仅观察 active 的低位编码。非零、非活跃或等级路径需公开见证、适用约束下的结构证明或明确残余，三者不得混写。"
    timing: "普通与边界更新均发生在 posedge 并使用沿前状态；epochEnd 的 active/level 判断同时使用沿前累积量、等级和 latencyDown，累积清零覆盖普通加和。输出经连续赋值传播，无额外输出寄存沿。"
    source: "inputs/rtl/PrefetchController.sv#L66-L141,L200-L364; inferred-only-not-contract"
    basis: inferred
    next_action: "设计负责人批准状态迁移和代表算例，并关闭 OPEN-REACH-01 的受约束可达性问题。"
  - id: P-DEGREE
    statement: "当前 RTL 将 stream、stride、berti、sms、vbop、pbop 六路两位输出分别连续赋值为对应 activeVec 的 {1'b0, active}，因此实现候选编码仅为 00 或 01；在有效 reset 且仅公开输入下，按当前清零/保持链六路均保持 01。"
    precondition: "该候选不变量以有效 reset、当前 DefaultConfig 和仅公开输入为边界；消费者身份、2 位编码、无事件时含义以及是否存在输出接受义务均待独立合同确认。"
    observation: "六个输出可逐名称读取完整两位值和位宽，能拒绝候选外的码、未知值或异常变化；六路同为 01 时不能区分低位通道对调，也不能观察窗口、切片或等级状态。"
    timing: "输出为 activeVec 的连续传播，无输出寄存器、输出 valid、ready 或逐事件完成期限；复位稳定后和每个生效沿稳定后均可读取，但下游采样相位未确认。"
    source: "inputs/rtl/PrefetchController.sv#L146-L364,L536-L541; inferred-only-not-contract"
    basis: inferred
    next_action: "消费者负责人提供编码与路由合同，或用独立集成证据确认通道身份。"
  - id: OPEN-PROTOCOL-01
    statement: "缺少训练、四路反馈、clock 和 reset 的父级合法输入域与发射时序合同。"
    precondition: "需要从当前基线实际 producer 到叶块的路径和可重放历史。"
    observation: "公开引脚可记录 1 位训练、4 位 valid 和 4 个 16 位 payload；生产许可与前序事务无法由叶块证明。"
    timing: "需确认稳态、连续高、复位断言/释放、并发以及无效 payload 的合法条件。"
    source: "pending-independent-producer-contract"
    basis: open
    next_action: "接口负责人提供当前基线合法域和时序，登记为启动输入后再关闭。"
  - id: OPEN-PARENT-BINDING
    statement: "缺少当前基线 Prefetcher 到叶块的输入绑定和六个 degree 的真实消费者映射。"
    precondition: "需要当前 commit/config 的实际实例层次、连线和读写位置。"
    observation: "叶块端口可见，父级 pin 等价关系、时钟/复位源及消费转换未提供。"
    timing: "需列出各输入发出沿、叶块采样沿和消费者有效观察相位。"
    source: "pending-current-parent-integration"
    basis: open
    next_action: "父级负责人提供当前基线连线与消费者证据；不得沿用旧 commit 的连接结论。"
  - id: OPEN-PHYSICAL-01
    statement: "缺少 16 位延迟的计量定义、单位、特殊编码及六路 degree 的预算/控制语义。"
    precondition: "需定位实际回填延迟 producer 和六个具名输出的消费者。"
    observation: "端口可给出原始位型和控制码，物理时间、性能与预算效果需外部合同。"
    timing: "需定义计量起止、转换沿和控制生效时刻。"
    source: "pending-physical-measurement-and-consumer-contract"
    basis: open
    next_action: "测量与消费者负责人提供独立定义和边界样例。"
  - id: OPEN-POLICY-01
    statement: "缺少 256 样本窗口、500 阈值、门控/截断/回卷、除四、严格半降幅和等级迁移的独立算法条款。"
    precondition: "需要适用于当前 DefaultConfig 且区分正常、边界、复位和并发状态的批准规范。"
    observation: "当前只能观察外部候选编码，需独立 expected 和内部状态的可区分证据。"
    timing: "规范必须规定沿前/沿后取值、跨沿流动和边界清零优先级。"
    source: "pending-approved-algorithm-contract"
    basis: open
    next_action: "设计负责人提供批准算法与正反算例，登记后复核 P-DEMAND、P-FEEDBACK、P-LATENCY、P-UPDATE。"
  - id: OPEN-REACH-01
    statement: "缺少当前 RTL 在有效复位和公开输入下非零增量、非活跃、等级变化及 00 的可达性结论。"
    precondition: "从当前 RTL、DefaultConfig 和公开端口出发，区分正常可达、仅强制内部态可达和不可达。"
    observation: "六路 00 若出现可直接观察；其余状态迁移需适用约束证明或真实公开见证。"
    timing: "结论需覆盖复位后任意长度历史与每一条边界路径。"
    source: "pending-current-closure-reachability"
    basis: open
    next_action: "验证方在静态/原生覆盖阶段建立当前源码绑定证明或可重放公开见证；旧基线不变量不作为当前证据。"
  - id: OPEN-APPLICABILITY-01
    statement: "缺少系统层流控、逐事务完成、取消、重放、刷新、排空和错误恢复的责任划分与适用性裁定。"
    precondition: "需确认本聚合 DUT 是否承载这些系统义务以及由哪一层实际实现。"
    observation: "当前端口没有对应请求、完成或恢复事件，不能据此宣称不适用或已通过。"
    timing: "跨层合同须定义许可、取消优先级和完成期限。"
    source: "pending-system-responsibility-decision"
    basis: open
    next_action: "系统/集成负责人给出适用性矩阵和实际承接证据。"
  - id: OPEN-OBSERVABILITY-01
    statement: "缺少对窗口、四路门控/暂存、估计/等级内部状态及六路同值通道身份有区分力的观察或证明。"
    precondition: "从明确复位和公开输入历史选择能区别错拍、偏一、lane 交换、阈值与映射错误的成对样本。"
    observation: "可记录全部输入和六路两位输出；未导出状态需额外观察路径、结构性质或消费者不敏感证明。"
    timing: "观察对齐异步复位、各沿沿前值、沿后稳定输出和首个正常沿。"
    source: "pending-discriminating-observation-plan"
    basis: open
    next_action: "验证与设计负责人逐项批准可区分观察、性质或明确残余，不以恒值命中替代内部语义。"
  - id: OPEN-ORACLE-01
    statement: "缺少独立于当前 RTL 的期望来源及 checker 正反鉴别力证据。"
    precondition: "先取得独立接口/策略合同，再建立不读取 DUT 内部状态的 expected 或性质。"
    observation: "模型自测和 checker 自测只能证明设施可拒绝错误，不证明硬件正确；需绑定真实 DUT 对照。"
    timing: "expected 必须与实际采样沿、复位事件、边界和完成义务逐项一致。"
    source: "pending-independent-oracle"
    basis: open
    next_action: "设计负责人提供批准条款/算例；验证方建立独立模型并进行合法与代表性错误对照。"
  - id: OPEN-ENV-01
    statement: "当前尚未产生当前基线的受管原生构建、真实 fixture 绑定、种子和执行证据。"
    precondition: "使用当前单文件配方构建，不沿用旧包或旧收据。"
    observation: "后续核对 build receipt、实际 native class/source、输入指纹、测试 nodeid、seed、波形和覆盖原件。"
    timing: "驱动稳定、异步复位、上升沿和输出传播必须在同一时间调度中记录。"
    source: "pending-current-build-and-run-evidence"
    basis: open
    next_action: "在构建和环境阶段按受管工具完成并绑定当前证据；本阶段不提前宣称通过。"
checkpoints:
  - id: CK-RESET
    requirement: P-RESET
    stimulus: "在已知反馈前缀后安排无沿异步复位、复位高跨沿、边界附近复位及 release 首沿，保留并发训练和反馈对照。"
    observation: "记录 reset/clock 事件和沿前后全部输入输出，分别检查复位稳定点、release、首个正常沿及后续沿。"
    comparison: "逐相位比较 P-RESET 候选表征：沿前完整输入、异步 reset 传播后稳定六输出、跨沿复位保持、释放后首沿及后续至少一沿均按名称和 2 位全宽对账；每个计划相位必须取得有界且完整的输入/输出快照。反馈切片与主内部态在无允许内部观察、结构性质或独立复位合同时保持 OPEN-OBSERVABILITY-01/OPEN-PROTOCOL-01，不能以输出回到 01 关闭。"
  - id: CK-INPUT
    requirement: P-DEMAND
    stimulus: "从已知相位重放确定训练与四路 valid/payload，令同一监视器同时记录异步事件和普通上升沿。"
    observation: "按 lane 保存全部 9 个数据输入及 clock/reset（共 11 个输入），核对宽度、边沿时间和顺序。"
    comparison: "与外部计划历史逐字段对账 clock/reset/训练/四 lane valid 与 16 位 payload；缺项、重复、乱序、错宽、X/Z 或相位偏移作为设施/输入差异，不能读取 DUT 值补齐。完成义务：覆盖低/高训练、全部 lane 的 valid 与 payload 以及至少一个复位相位，每条观测窗口起止明确；该项只证明采样记录准确，不替代行为检查。"
  - id: CK-BOUNDARY
    requirement: P-DEMAND
    stimulus: "从 reset 构造连续和插低训练历史，覆盖第 254、255、256 个高样本、低间隔和下一组首高，并交叉反馈掩码。"
    observation: "用外部历史派生候选边界标签，记录每沿完整输入和六个输出。"
    comparison: "由独立外部历史手算候选 epochEnd 标签并按沿前/沿后相位于每沿对账，保留计数偏一、清零错误和错拍的不可区分性。完成义务：至少重放第 254/255/256 个高样本、低间隔、下一组首高、反馈掩码交叉及 reset 重叠，并核对每例完整输入输出。因 demandCnt/epochEnd 无公开端口，只有恒值输出时保持未观察，独立窗口合同、允许内部观察或适用性质到位后才能关闭。"
  - id: CK-MASK
    requirement: P-FEEDBACK
    stimulus: "建立确定估计前态，对 16 种 valid 掩码、无效非零 payload、同沿训练和复位构造可区分历史，并覆盖 499/500/501。"
    observation: "保存每 lane 的沿前 valid/payload、沿后输出和后续至少一个消费机会。"
    comparison: "按 lane 和沿前估计分别独立手算 valid=0、valid=1 且估计为零、valid=1 且输入大于 500、其余模加右移分支，核对 499/500/501 的严格边界以及无效 payload 不改变有效判据。完成义务：覆盖全部 16 种 valid 掩码、规定阈值三点、至少一个无效非零 payload、训练/复位并发，并为每例保留沿前值与至少一个后续消费机会。切片未公开且无独立观察/性质时保持 OPEN-OBSERVABILITY-01 缺口，不能以六输出恒值签核。"
  - id: CK-LATENCY
    requirement: P-LATENCY
    stimulus: "构造四路模和回卷、固定除四、零/非零估计、严格半降幅、快照和边界重叠的正反历史。"
    observation: "由独立手算标签与实际输入历史对齐，记录每个边界及后续空拍的六路输出。"
    comparison: "用独立手算的 16 位模和、逻辑右移两位和严格半降幅标签，与实际外部历史及边界沿对应；同时保留会区分非模回卷、错误舍入、错误阈值和沿前/沿后快照的对照。完成义务：至少覆盖模和回卷、估计为零/非零、严格半降幅的相等与非下降对照、epochEnd 与更新重叠，并记录边界沿前后及后续至少一沿。因 latencyAvg、latencyLastEpoch 与 latencyDown 未公开，无允许内部观察、结构性质或批准合同时保持 P-LATENCY 未关闭，不能用恒值输出签核统计语义。"
  - id: CK-UPDATE
    requirement: P-UPDATE
    stimulus: "从有效复位运行普通、边界和复位重叠历史，区分零增量可达域与被约束的非零/非活跃/等级路径。"
    observation: "记录每沿输入、边界标签和六路完整输出；结构或性质观察覆盖内部状态读写义务。"
    comparison: "用独立二补码/20 位模迁移表逐路由沿前累积量、增量和、active、level 与 latencyDown 推导新状态，再比较允许观察的公开六输出或已绑定的结构性质；分别检查普通累加、边界清零/迁移、零增量、饱和与下降恢复。完成义务：每个相关状态分支必须有从有效复位和公开输入获得的见证，或有明确适用约束的证明；强制内部写、随机初始化或旧基线证明不算正常前态。内部 20/2 位状态未公开时保留 OPEN-REACH-01/OPEN-OBSERVABILITY-01 缺口。"
  - id: CK-DEGREE
    requirement: P-DEGREE
    stimulus: "在有效复位、保持、释放、普通沿和边界历史下观察六个具名输出。"
    observation: "按名称记录每个输出完整 2 位值并与实际采样沿对齐。"
    comparison: "在复位稳定、保持、释放后首个正常沿、候选边界沿及边界后至少一沿，将六个输出逐名称、按完整 2 位值与候选 {0, active} 比较；若有消费者合同，再逐路对照其批准编码/路由。完成义务：六路每个计划相位均有定义、可观测的完整位值，拒绝候选外值和未知值；若六路始终同为 01，则只关闭可见值检查，通道身份与预算语义继续由 OPEN-PARENT-BINDING/OPEN-PHYSICAL-01 保持未决。"
  - id: CK-PROTOCOL
    requirement: OPEN-PROTOCOL-01
    stimulus: "基于当前 producer 路径安排正常、并发、无效 payload、复位断言/释放和恢复历史。"
    observation: "用 producer 发出记录与叶块沿前采样逐事务对账。"
    comparison: "把实际 producer 发出记录、叶块沿前完整输入与批准合法域逐事务对账，并保留正常、并发、无效 payload、复位断言/释放和恢复各相位；缺项或时序差异作为证据缺口。完成义务：合法域来源获批且所有计划相位有可重放 producer/叶块记录后才能关闭；当前资料缺失时保持 open，不用端口压力替代。"
  - id: CK-PARENT
    requirement: OPEN-PARENT-BINDING
    stimulus: "绑定当前 commit/config 的 Prefetcher 实例，选择可区分四 lane 和六路消费者的历史。"
    observation: "对照 RTL 层次、pin 连接、时钟/复位源、输入源和下游采样。"
    comparison: "按当前 commit/config 的实际层次逐项核对 pin 等价关系、clock/reset 源、输入 producer 发出沿和六个输出的消费者采样沿，并在可区分历史中对照四 lane 与六路身份。完成义务：每条声明绑定均须由当前基线可定位的连线或消费证据支撑，旧基线记录不能关闭；父级材料缺失时保持 open。"
  - id: CK-PHYSICAL
    requirement: OPEN-PHYSICAL-01
    stimulus: "选取计量起止、单位、特殊编码及六路控制预算均有区分力的输入和消费观测。"
    observation: "把原始 16 位延迟、物理时间、2 位 degree 和消费者行为关联。"
    comparison: "把原始 16 位 latency、实际计量起止/单位、特殊编码、2 位 degree 的预算含义以及消费者响应关联到同一批次和采样相位，并用独立测量/消费者条款核对。完成义务：每个字段的单位、合法域、边界编码和消费效果都有可定位来源并有区分样本；仅凭当前位型或 RTL 编码不能关闭，资料缺失时保持 open。"
  - id: CK-POLICY
    requirement: OPEN-POLICY-01
    stimulus: "为窗口、阈值、舍入、回卷、严格半降幅及等级迁移各安排边界和代表性错误算例。"
    observation: "记录实际历史、独立 expected 和任何当前闭包允许的状态观察。"
    comparison: "用批准算法分别生成正确标签与代表性错误算法标签，确认正确算法接受且错误算法在窗口偏一、500 阈值、舍入/回卷、严格半降幅或等级迁移处被拒绝。完成义务：每类策略均有正反算例、沿前/沿后边界和可定位公开或允许内部观察；独立批准条款与可执行比较均到位前保持 open，不以 RTL 公式自证。"
  - id: CK-REACH
    requirement: OPEN-REACH-01
    stimulus: "在当前 RTL/config 及复位后可驱动域下尝试公开见证，并单独建立适用状态约束或结构性质。"
    observation: "记录公开六路输出、边界历史及证明绑定的精确状态集合。"
    comparison: "对零增量、非零增量、非活跃、等级变化及 00 逐项归类为公开可达、仅强制内部态可达、由证明不可达或未决；公开可达项须有从有效复位起可重放的输入见证，不可达/受约束项须绑定当前 RTL/config 的精确状态集合与结构证明。完成义务：五类均得到有证据分类，禁止用内部强写或旧基线不变量补证；未决项保持 open。"
  - id: CK-APPLICABILITY
    requirement: OPEN-APPLICABILITY-01
    stimulus: "追踪实际父级请求、完成、取消、重放、刷新、排空和错误处理接口。"
    observation: "记录系统层交接和最终事务结清。"
    comparison: "对照系统/集成责任矩阵，逐项记录请求、完成、取消、重放、刷新、排空和错误处理是由本叶块、父级还是外部层承接，并核对每个适用接口的许可、优先级和最终结清。完成义务：每项都有明确适用性决定及当前基线承接证据；本 DUT 无对应端口只证明本层不予实施，不证明不适用或系统行为已通过，缺决定时保持 open。"
  - id: CK-OBSERVABILITY
    requirement: OPEN-OBSERVABILITY-01
    stimulus: "为每个不可见状态选择候选差异历史，并保留同值通道对调和内部强写作为禁止捷径。"
    observation: "记录公开输入输出、允许的签名波形和精确内部信号窗口，注明可观察层级。"
    comparison: "按观察精度表逐项对照规格语义、源码读写者和实际端口，把窗口、反馈切片、估计/谓词、更新链、六路路由及复位覆盖分别判为公开值检查、结构性质可关闭、独立观察可关闭或未决；同值通道对调和内部强写禁止作为关闭捷径。完成义务：每个不可见项都有具体消费者合同、独立性质、允许观察或明确残余，且不得把无端口直接写成不适用；缺依据时保持 open。"
  - id: CK-ORACLE
    requirement: OPEN-ORACLE-01
    stimulus: "用独立条款/手算构造合法样本，再用一个合法对照和至少一个代表性错误算法做 checker 自检。"
    observation: "保存独立 expected、实际模型/checker 读取路径、真实 DUT 样本及自检结果。"
    comparison: "保存并复核独立 expected 的条款/手算推导、模型与 checker 的实际读取路径、代表性错误算法被拒绝的结果，以及同轮当前 native 构建中的真实 DUT 比较和覆盖。完成义务：模型自检只证明可判别性，真实 DUT 运行必须绑定当前回执、精确 nodeid/seed/相位和失败保留；任一独立依据、同轮绑定或负对照缺失时保持 open。"
  - id: CK-ENV
    requirement: OPEN-ENV-01
    stimulus: "按登记配方执行当前 RTL 的受管构建，并由根 fixture 实例化真实 native DUT。"
    observation: "核对 build receipt、输入/输出身份、native class/source、实际 seed、nodeid、日志、波形和覆盖。"
    comparison: "逐项核对当前单文件配方的 build receipt 与输入摘要、真实 native class/source、根 fixture 绑定、精确 nodeid、实际 seed、时钟/复位调度相位、日志、波形与覆盖原件；任一身份或相位不匹配即拒绝沿用证据。完成义务：至少完成受管构建、真实实例化、一次稳定执行及产物闭环，分别报告构建成功、用例通过和硬件通过；本阶段不执行也不提前宣称，证据缺失时保持 open。"
```

## 规格复核记录

本轮按 `inputs/rtl/PrefetchController.sv` 当前 543 行实现重新核对行为族、要求、观察精度表和检查点，不以旧交付结论或已有测试标题反推需求。

- 核对范围：11 个输入、6 个 2 位输出；异步复位主过程；四路独立时钟反馈切片；8 位需求计数与 `epochEnd`；16 位切片/估计/窗口快照；六路 20 位累积、增量链、活跃位和等级迁移；六条连续输出赋值。7 个行为族覆盖全部 6 条 `P-*` 表征与 9 条 `OPEN-*` 项，16 个检查点均回指至少一条要求。
- 实际修正：将系统行为中“由父级或消费者承接”的未证实断言改为“是否适用及承接层待证”；补全集成组未列出的重放、刷新、排空和错误恢复行为；收窄 G-FEEDBACK 的来源为 L366-L408，移除无关的 `latencyDown` 行；扩展 G-DEMAND 来源以覆盖复位优先级、边界清零与递增；补写观察精度对账、各检查点完成义务，并把 CK-INPUT 的输入计数修正为 9 个数据输入加 clock/reset 共 11 个输入。
- 来源映射边界：`input_inventory.json` 的 `documents` 为空且 `document_mode=derive`，不存在可逐物理行审阅的原始需求文档，因此按流程不新建 `*-line-map.md`，也不补造外部原文映射；当前定位仅为 RTL 推断与待确认来源。所有 `P-*` 保持 `inferred`，所有 `OPEN-*` 保持 `open`。
- 待确认项：当前基线 producer 合法域与信号时序、父级实例和六路消费者接线、16 位延迟/2 位 degree 的物理与预算语义、窗口/阈值/回绕/舍入/等级策略、公开输入下的可达性、内部状态可观察性、独立 oracle、受管当前构建及运行证据。关闭条件已分别写在各 `OPEN-*` 的 `next_action` 和对应 `CK-*` 中；本阶段未运行构建或仿真，不宣称任何功能要求已通过。
