
# l2_slice0_pipeline 设计规格

## 验证对象与工程入口

本轮验证 `dut:mbist/l2_slice0_pipeline`，模块 ID 为 `M-d4e79a1206d1`。生成 RTL top 为
`L2Slice`，`ucv.json` 登记的 Python 导出名为 `L2SliceDut`。本切点是 Slice 0 下的
`XSTop.core_with_l2.l2top.inner_l2cache.slices_0.mbistPl`。仓库 `workspace.json`
记录其直接父级为 `Slice.mbistPl`，并指向 `utility/src/main/scala/utility/mbist/MbistPipeline.scala:164`。
其中 `observed_baseline: public-e716c7658` 是历史实例绑定样本；当前执行基线按
`inputs/context/assignment.md`、`inputs/context/baseline.json` 和来源清单确定为
`public-292ba8ef6 / DefaultConfig`，XiangShan commit `292ba8ef6aa8095595a480d08030cbfbd1947259`。
本轮补充结构旁证在当前基线上给出同一切片实例。历史 Excel 状态和 PASS 无本轮运行信用。

仓库 schema2 登记的 testbench 为 `testbenches/l2_slice0_pipeline/`，由根 `conftest.py` 注册
fixture，登记的旧冒烟节点为 `testbenches/l2_slice0_pipeline/tests/test_l2_slice_smoke.py::test_smoke`，
其源码是显式失败占位。本轮 ToffeeUT 依 `ucagent-ut.yaml` 使用 `ut_project` 下的 schema2 入口，
`testbench` 键为 `l2_slice0_pipeline`，环境登记为 `env/__init__.py`，fixture 登记为
`conftest.py`，测试根为 `ut_project/tests`，设计与验证规格在该工程的 `docs/spec/`。
登记构建配方使用 `inputs/rtl/L2Slice.sv` 和 top `L2Slice`，无附加 RTL 文件、include 目录、
宏或参数覆盖，`timing=false`，原生构建预算 1800 秒、2 jobs。当前配方仅登记，构建和 fixture 绑定待后续阶段。

## 输入盘点与依据

`ut_project/results/input_inventory.json` 记录 `provided` 模式、三份登记文档、一个 RTL 文件及工程入口。
当前唯一 RTL 闭包文件 `inputs/rtl/L2Slice.sv` 共 217 个物理行，SHA-256 为
`bee598806e028be9fde6fb8749e6d8173b1d7c7c518a840eb853bcf8a5e37cbd`。该哈希与
`INPUT-PROVENANCE.json`、盘点结果和 RTL2Spec 原始副本一致。盘点中三份文档的哈希与实际文件一致。
源 RTL 端口声明第 47–81 行与接收的端口 CSV 在名称、方向和位宽上逐项匹配。

| 资料 | 适用证据 |
| --- | --- |
| `INPUT-PROVENANCE.md`、`INPUT-PROVENANCE.json` 和 `inputs/context/` | 核对交付范围、当前身份与基线、历史规格和测试入口。RTL2Spec 清单中实际接收的原始 RTL 和五份上下文副本均与声明摘要一致。清单中的旧工具配置仅作为历史记录引用。 |
| `inputs/rtl2spec/` | 核对 `task-000024` 接收的设计文档、质量复核、语义复核和证据包。九项工件摘要及回执中记录的签名值与来源清单及接收件对应。该回执记录 `semantic_proof`、`simulation`、`formal` 为 `Unrun`。`Generic / provided` 是 RTL2Spec 捕获配置。五项 P-* 行为及预处理视图为同源实现观察，保留为 `inferred` 的候选依据。 |
| `inputs/docs/l2-slice0-mbist-boundary.md` | 摘要与来源清单一致。该文档按当前 release 引用 `CoupledL2.sv`、`Slice.sv`、`Directory.sv`、`DataStorage.sv` 及其下一级流水，支持结构、路号、对端和绑零边界的交叉核对。对应父子 RTL 位于本次叶级闭包之外。 |
| `COVERAGE-POLICY.json` 和 `ucagent-ut.yaml` | 给出覆盖目标、原生构建及运行配置，适用于本次 ToffeeUT。 |

产品行为的 `confirmed` 期望须由启动时已接收且未变化的独立本地需求、协议或对端合同支撑，并明确适用的合法域和观察点。
当前接收件可核对身份、结构和可观察面。控制器命令规则、目标操作提交、读回消费、平台复位和四态策略仍缺独立合同。
后续可用输入历史、位宽及可区分的输入值构造叶级预期，与公开输出比较并标明依据类别。来自同版本 RTL 的预期仅支持相应的实现一致性结论。

## 局部流水责任、配置与风险

本 DUT 接收 L2Cache MBIST 流水第 1 路经 Slice 0 转入的公共命令，向 Directory（路 0）和
DataStorage（路 1）呈现寄存后的命令和裁剪载荷，向父端呈现组合 ACK 和寄存读字。补充结构旁证记载
当前配置中 `CoupledL2.sv:6353–6376` 将 MbistIntfL2 的九个控制命令输入绑零，控制侧 ACK
与读回无消费者。测试可在独立叶端驱动非零组合，生产可达性及命令合法性仍须由上游证明。
全局 MBIST 策略与 L2Cache 多路分发归上游，目标阵列实际读写和提交归下游，结果有效性与消费归对端协议。
完整 L2、其他 slice 或启用 MBIST 的其他配置由各自合同和集成证据覆盖。

本版 `L2Slice` 由 CIRCT firtool 1.149.0 生成，固定两路且无可覆盖的 SV 参数。端口共有 35 个，
其中 15 个输入和 20 个输出。数组为 6 位编号，地址为两条独立的读/写字段。
以下位宽单位均为 bit，叶端按无符号位图取值。数组是裁剪前的 6 位选择编码，路 0 和路 1
均以该编码译码。读地址与写地址各自传递，端口级预期只比较相应位图。地址步长、目标字布局和
掩码位到存储单元的映射由 OPEN-CTRL-01、OPEN-ACK-01 的对端合同确定。

| 接口 | 数组 | 读/写地址各自宽度 | 写掩码 | 写入数据 | 返回数据 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 父端 `mbist_*` | 6 | 13 | 8 | 148 | 148 |
| Directory `toNextPipeline_0_*`，数组 0x11–0x1a | 5 | 10 | 8 | 148 | 148 |
| DataStorage `toNextPipeline_1_*`，数组 0x1b–0x22 | 6 | 13 | 1 | 137 | 137 |

各接口的请求、广播、读写使能和 ACK 均为一位。DUT 以时钟上升沿采样，高有效复位异步清除命令与载荷。
以下是叶级观察，据原始 RTL 第 84–144、196–215 行及接收的 P-* 说明整理，供后续设计检查使用。

| 本地观察 | 主要风险与后续核对 |
| --- | --- |
| 当前广播为高或当前请求命中数组时，活动沿采样数组、广播和读写使能。活动且至少一个读写使能为高时才采样共用载荷。请求每个非复位上升沿独立采样并向两路扇出。 | 核对数组首末和相邻域外值、单路与广播历史、非活动保持和活动但无读写时的旧载荷。可驱动的域外广播、持续请求和读写同高是叶端探测，产品合法性待确认。 |
| 由已采样数组或广播确定命令资格，数组、地址、广播和操作使能按路门控，掩码和写数据持续呈现相应切片。窄字段保留低位。 | 用可区分的读写地址、掩码和数据核对门控与裁剪，区分请求扇出与操作使能，区分非选路常显字段与阵列副作用。 |
| 组合 ACK 为已采样请求与两路实时 ACK 的或结果相与。入口没有 ready 或 ACK 反压，未选路 ACK 也可改变汇聚电平。 | 比较沿间 ACK 与沿后请求的不同生效时间，并覆盖单 ACK、双 ACK、未选路及请求撤销。实际下一级 ACK 由其采样请求产生。目标操作提交、身份与广播完成条件须另有见证。 |
| 上游读字在活动沿按沿前数组选取本路返回。路 1 的高 11 位补零，沿前空选写零，非活动沿保持。读字无返回 valid 或消费反馈。 | 先建立已知历史，使用不同两路返回值判别换路错拍、高位污染、空选和保持。在 ACK 均低或无读使能时区分本地采样和对端消费。 |
| 命令域异步清零，读字没有复位赋值。沿前数组已清零时，复位期间的活动沿可写零，非活动沿保持。 | 在稳定低相位断言和释放复位，先建立非零读字以辨别误清，再观察恢复活动沿。初值、并发边沿、旧操作取消与四态仍有明确缺口。 |

## 检查点的预期与观察边界

检查器以驱动前史、输入位图和固定区间表单独计算本地预期。沿前冻结命令、返回和相关输入，沿后同时采两路输出；ACK 另在时钟无采样沿的稳定窗比较。预期不得读取 DUT 内部寄存器或复用 DUT 输出。固定区间、切片、沿前选路和复位预期来自原 RTL 与同源接收件，适用于本实现的特征化比较，产品 oracle 仍由各 OPEN 所列独立合同提供。每组正反对照均用满足所列叶端稳定窗及位宽的输入，改变输入或前史使代表性错误产生可辨的输出。生产许可尚未建立的组合在相应检查点单列。

| 观察范围 | 写者、读者与导出边界 | 当前可比较的范围与缺证 |
| --- | --- | --- |
| 数组与两地址 | RTL 49、55、58 行为入口，103–110 行完整数组译码，125、133、135 行采样，198、203、206、207、212、215 行呈现。Directory 接收 5 位数组和两条 10 位地址，DataStorage 接收 6 位数组和两条 13 位地址。 | CK-SELECT 与 CK-PAYLOAD 可区分译码和裁剪。Directory 是否可以舍弃数组位 5 和两个地址的位 12:10，需生产者编码与目标地址合同（OPEN-CTRL-01、OPEN-ACK-01）。 |
| 掩码与写数据 | RTL 54、56 行为入口，132、134 行采样，202、204、211、213 行常显。Directory 可见 8/148 位，DataStorage 可见 1/137 位。 | CK-PAYLOAD 比较保留位和裁剪影响。DataStorage 是否可舍掩码 7:1 与数据 147:137，以及无资格路是否产生副作用，要对照目标字布局、选择或提交见证（OPEN-CTRL-01、OPEN-ACK-01）。 |
| 请求、ACK 与读字 | RTL 130、139–144、196–200、209 行定义本地呈现。集成旁证第 9–20 行给出子端 ACK 来源、返回连接和当前控制侧无消费者。公开端口缺少接受、提交、有效和消费身份。 | CK-ACK、CK-RETURN 与 CK-COVER-WAIT 比较局部电平及位图。目标提交与上游消费分别需要实际接收方见证（OPEN-ACK-01、OPEN-RETURN-01）。 |
| 复位、初值和未知态 | RTL 111–144 行给出两个更新过程，145–195 行含宏条件初始化。当前接收的预处理视图未激活随机赋值；读字的条件初值只在原 RTL 的随机宏分支中出现。 | CK-RESET 按稳定相位和已建立历史比较。并发边沿、宏或基线变化、真实在途处置及 X/Z 由 OPEN-RESET-01、OPEN-X-01 承接。 |

本阶段只定义未来比较与覆盖门控。断言编译、形式化和仿真状态沿用 OPEN-EXEC-01，检查点的完成义务只有实际执行后才能对账。

## OPEN 项与关闭证据

| ID | 当前证据边界 | 承接与关闭条件 |
| --- | --- | --- |
| `OPEN-CTRL-01` | 当前基线的控制器入口绑零。域外数组、单独广播、连续命令、读写并发与保持约束的产品合法性未知。 | 控制器及 L2 集成方提供本配置命令合同、许可和连接证据，核对生产可达的合法激励及相应对照。 |
| `OPEN-ACK-01` | 叶端可比较请求扇出和组合 ACK。目标提交、ACK 归属、合法窗口、等待上限和广播完成规则待定。 | Directory、DataStorage 及接口负责人提供接受/提交协议，使用目标阵列选择、写使能或可区分结果做单路、双路和等待对照。 |
| `OPEN-RETURN-01` | 可观察本地读字更新。有效窗口、请求关联和上游对 ACK/读字的实际消费待证。 | 下游与控制器提供返回时序、请求关联和消费合同，以标签或等价消费见证核对换路、广播及低 ACK。 |
| `OPEN-RESET-01` | 稳定相位下可观察本地清零及读字保持/更新。复位与时钟同沿、在途命令的取消或保留、旧返回隔离和首个有效消费待证。 | 平台与对端提供复位时序和在途处置合同，联合观察复位前后的接受、撤销、恢复及首个有效消费。 |
| `OPEN-X-01` | 确定性叶级比较限定为已知输入、已建立历史与稳定采样窗。 | 平台及接口负责人明确 X/Z 允许域和采样判据，提供四态验证与独立预期。 |
| `OPEN-EXEC-01` | 本阶段证据为盘点、静态核对和范围约定。当前原生构建、功能、断言/形式化和覆盖均未执行。 | 后续验证阶段接通真实 DUT、合法场景和独立判据，补正反对照、构建与冒烟、签名全量、逐例结果、覆盖审阅和阶段验收。签核所需属性证据按适用合同补齐。 |

## 来源与规格复核（3.4.2）

当前三份登记来源与原始 RTL 的实际 SHA-256 经文件工具复查均等于盘点值，保持接收件不变。
逐行追溯见 l2_slice0_pipeline-line-map.md (归档路径：`../verification/l2_slice0_pipeline-line-map.md`)，覆盖 449 条非空物理行，
其中 283 行归属检查点、166 行具具体 IGNORE 理由。多语义行在映射正文补充其余检查点和开放项。
源设计第 372 行的清单摘要标签与原始 RTL 摘要混用，质量复核第 11–12 行区分两者；引用以盘点和来源清单为准。

| 需求 / 检查点 | 原始语义核对及端口反查 | 结论与剩余承接 |
| --- | --- | --- |
| P-SELECT / CK-SELECT | 源设计 97–113、222、233、454–458 行及 RTL 84–138、198–215 行。数组分段、入口活动、旧命令保持、广播资格、两路独立呈现；与 CK-PAYLOAD 共同比较两地址。 | 叶端推断一致；当前控制器绑零且产品许可待 OPEN-CTRL-01。 |
| P-PAYLOAD / CK-PAYLOAD | 源设计 115–131、223、234、468–472 行及 RTL 131–136、198–215 行。四字段同时采样、地址与常显字段门控不同、保留位与裁剪位、活动 00 换路关联旧载荷。 | 叶端推断一致；舍位和阵列提交/无副作用由 OPEN-CTRL-01、OPEN-ACK-01 承接。 |
| P-ACK / CK-ACK | 源设计 133–149、224、235、482–486 行及 RTL 130、196、200、209 行。两路 req 独立采样、资格不参与、实时 ACK 或汇聚；各资格历史需独立维持，交叉请求样本与四 ACK 组合。 | 叶端推断一致；下游接受和上游消费见 OPEN-ACK-01、OPEN-RETURN-01。 |
| P-RETURN / CK-RETURN、CK-COVER-WAIT | 源设计 151–167、225、227、236、275、496–500 行及 RTL 139–144、197 行。沿前选路、137 位零扩展、连续换路、沿间保持、低 ACK 下非零保持与活动空选。后两者以可辨旧读字和输入为前提。 | 叶端推断一致；有效窗及消费见 OPEN-RETURN-01，未知态见 OPEN-X-01，等待分箱只在实际读字比较后采样。 |
| P-RESET / CK-RESET | 源设计 169–185、226、237、508–514 行及 RTL 111–144、145–195 行。复位前建立双路非零对照，稳定断言、非活动与活动沿、释放及恢复首两活动沿分别观察。 | 叶端推断一致；并发边沿、在途终态、恢复消费和四态分别见 OPEN-RESET-01、OPEN-RETURN-01、OPEN-X-01。 |

回查全部 35 个声明端口与附录 A，输入和输出均有检查点归属：clock/reset 由 CK-RESET 及各沿比较承担；
数组/广播/使能由 CK-SELECT，地址/掩码/数据由 CK-PAYLOAD，请求及 ACK 由 CK-ACK，子返回和上游读字由
CK-RETURN、CK-COVER-WAIT。实际写入、接受、消费和取消的观察面缺失，须由上述对端证据关闭。
结构旁证 9–20 行证实当前连接、绑零与下游请求寄存 ACK 的来源，仅支撑责任和可观察面。
五个 P-* 均保持 inferred，六个 OPEN 均未关闭，当前规格复核未实现或执行任何检查点，OPEN-EXEC-01 继续跟踪。
后续场景细化按这些稳定 ID 区分确定性叶端特征化、独立产品合法域及未证明义务。

## 计划、覆盖目标与退出约定

后续按既有工程职责接通 env、transactions、model、checker、coverage 和 tests。场景、检查点和行为分组由相应阶段建档。
计划以沿前输入历史和沿后稳定端口做逐字段比较，另取 ACK 沿间稳定窗，明确每项观察与完成义务，保存正常对照与能暴露代表性错误的反对照。
检查完成与覆盖采样都须来自实际观察。对外部提交或消费的通过判定须有独立预期及相应见证。

按 `COVERAGE-POLICY.json`（`ucagent-default-coverage-v1`），原生 line **99%**、branch **99%**、
toggle **90%**。各正权重功能 group、point 和 cross 的目标分别默认为 **100%**，仅采用验证合同明示的功能目标例外。
必验场景与缺口复核仍按原策略。缺口审阅区分缺需求、缺用例、缺观察和有依据的不适用，逐项保留影响、承接方和关闭条件。

工作流完成以启用阶段的 Checker 和正式回执为准，允许交付准确披露残余的报告。报告分别列原生构建、冒烟、功能和覆盖，
记录实际选择、源码与构建身份、运行回执、精确节点、种子和必要的波形窗口，保留真实 FAIL、ERROR、UNCERTAIN 与未执行项。
硬件通过要求必验范围具有适用的独立合同、合法激励、已执行的比较、结清的完成义务和达标覆盖。
仍有真实设计失败时按证据保留 FAIL，必验项缺证时保留 INCOMPLETE。已执行但依据不足的结论按 UNCERTAIN 记录。
五项协议与平台 OPEN 以及执行 OPEN 只在取得对应关闭证据后处置。

```yaml
kind: design
dut: l2_slice0_pipeline
behavior_groups:
  - id: G-SELECT
    behavior: 活动沿更新命令历史，已采样数组与广播决定两路命令资格
    source: inputs/rtl/L2Slice.sv#L84-L138、#L198-L215；inputs/rtl2spec/L2Slice_design_document_zh.md#L97-L113；inputs/docs/l2-slice0-mbist-boundary.md#L9-L12
    responsibility: 本层呈现分支命令。控制器的编码、许可和稳定要求以及 L2Cache 路 1 至 Slice 0 的可达性由控制器与 L2 集成承担，见 OPEN-CTRL-01。
    requirements: [P-SELECT]
  - id: G-PAYLOAD
    behavior: 依据活动和使能装载一组共用载荷，按字段适配两路接口
    source: inputs/rtl/L2Slice.sv#L47-L81、#L124-L138、#L198-L215；inputs/rtl2spec/L2Slice_design_document_zh.md#L115-L131
    responsibility: 本层负责采样、两地址按路资格门控、掩码和数据常显及位宽适配。地址单位、掩码语义、舍位许可和阵列副作用由生产者及目标确认，见 OPEN-CTRL-01、OPEN-ACK-01。
    requirements: [P-PAYLOAD]
  - id: G-ACK
    behavior: 独立采样并扇出请求，按实时子 ACK 汇聚本地应答
    source: inputs/rtl/L2Slice.sv#L130、#L196-L215；inputs/rtl2spec/L2Slice_design_document_zh.md#L133-L149；inputs/docs/l2-slice0-mbist-boundary.md#L14-L20
    responsibility: 本层负责扇出和组合电平。各子流水的请求采样和目标阵列接受、提交、ACK 归属与广播完成由 Directory、DataStorage 及接口方承担，上游消费由控制器承担，见 OPEN-ACK-01、OPEN-RETURN-01。
    requirements: [P-ACK]
  - id: G-RETURN
    behavior: 当前活动沿使用沿前数组选择子返回并寄存宽度适配后的读字
    source: inputs/rtl/L2Slice.sv#L84-L110、#L139-L144、#L197；inputs/rtl2spec/L2Slice_design_document_zh.md#L151-L167；inputs/docs/l2-slice0-mbist-boundary.md#L11-L12
    responsibility: 本层负责采样、保持、空选写零和窄路补零。返回数据有效窗归目标，事务关联及实际消费归控制器和接口方，见 OPEN-RETURN-01、OPEN-X-01。
    requirements: [P-RETURN]
  - id: G-RESET
    behavior: 命令与载荷异步清零，读字在复位期间和恢复后仍按活动沿规则更新
    source: inputs/rtl/L2Slice.sv#L111-L195、#L196-L215；inputs/rtl2spec/L2Slice_design_document_zh.md#L169-L185；inputs/rtl2spec/L2Slice_document_quality_review.md#L28
    responsibility: 本层负责公开端口的清零、读字保留及重建。复位相位约束、在途处置、旧返回隔离与首个有效消费由平台、控制器和两路目标共同承担，见 OPEN-RESET-01、OPEN-X-01。
    requirements: [P-RESET]
requirements:
  - id: P-SELECT
    statement: >-
      以当前入口的 6 位数组号、广播和请求判定活动。广播为 1，或请求为 1 且数组号命中
      Directory（路 0，0x11–0x1a）或 DataStorage（路 1，0x1b–0x22）时，采样数组、
      广播和读写使能。否则这四个命令字段保持。每路的呈现资格由已采样数组命中本路
      或已采样广播为 1 决定。广播可使两路同时具资格。
    precondition: >-
      叶级确定性比较要求 reset 已稳定释放，相关输入在 clock 上升沿前已知且稳定，
      并先用复位或活动沿建立可辨的命令历史。当前 DefaultConfig 中控制器命令入口绑零。
      单独广播、域外数组、连续请求及读写同高可在独立叶端驱动，其产品许可和保持约束见 OPEN-CTRL-01。
    observation: >-
      沿前记录 mbist_array[5:0] 及一位的 mbist_all、mbist_req、mbist_writeen 和 mbist_readen。
      沿后同时比较 toNextPipeline_0_* 与 toNextPipeline_1_* 的 array、all、writeen、readen，
      并按 P-PAYLOAD 比较两个地址。有资格路输出采样值，路 0 array 取 [4:0]、路 1 取全 6 位。
      无资格路上述字段和两个地址为零。请求及常显字段分别按 P-ACK、P-PAYLOAD 比较。
      用已知单路和双路历史区分非活动保持、广播扇出和错误清零。选通电平只界定本级的命令呈现。
    timing: >-
      当前数组命中是固定编码判定，单路选择互斥。每个活动沿可覆盖上一组控制字段，接口没有运行时重配。
      在上升沿前取当拍输入，在寄存和组合传播完成后取两路输出。沿间改变当前输入不改已呈现命令。
      非活动沿维持上一活动沿的资格，当前请求撤销仍可独立改变已采样请求。
      广播采入域外数组时沿后两路具命令资格，读回仍按 P-RETURN 的沿前数组取值。
    source: >-
      inputs/rtl/L2Slice.sv#L47-L81、#L84-L138、#L198-L215；
      inputs/rtl2spec/L2Slice_design_document_zh.md#P-SELECT 及 semantic_review.json 的同名行为为同源实现复核。
      inputs/docs/l2-slice0-mbist-boundary.md#L7-L12 支持当前配置的绑零、两路连接及数组分段，
      对广播许可、域外处置和命令保持语义仍缺控制器合同。
    basis: inferred
    next_action: >-
      按 OPEN-CTRL-01 请控制器和 L2 集成方提供本配置的数组编码、许可、保持及配置可达证据。
      核对两个分段的首末、相邻域外值、单路与双路历史，并按 OPEN-X-01 确认未知态的适用域。

  - id: P-PAYLOAD
    statement: >-
      活动沿且当前读或写至少一项使能为 1 时，同沿采样写掩码、写地址、写数据及读地址这四个字段。
      单读和单写都采样完整的一组载荷，活动且使能 00 或非活动时四字段保持。
      两种地址随 P-SELECT 的路资格门控，掩码和写数据持续呈现采样值的本路切片。
    precondition: >-
      reset 已稳定释放，沿前活动、使能和载荷均已知且稳定。检查保持时先装入可区分的新旧载荷，
      为读写地址各用独立图案。读写 11、电气可驱动的高位图案和连续覆盖可用于叶端区分，
      其产品许可、地址单位、掩码含义与目标字布局需对端合同确认。
    observation: >-
      沿前记录 mbist_be[7:0]、mbist_addr[12:0]、mbist_indata[147:0]、mbist_addr_rd[12:0]。
      沿后比较两路同名后缀端口：路 0 两个地址取各自 [9:0]（舍 [12:10]），
      be 和 indata 保留全宽；路 1 地址保留 13 位，be 取 [0]（舍 [7:1]），
      indata 取 [136:0]（舍 [147:137]）。数组适配见 P-SELECT，路 0 舍位 5，
      译码仍使用裁剪前的 6 位。无资格路两地址为零，其掩码和写数据仍常显。
      翻转裁剪边界上下各位并比较两条独立地址，常显字段只反映接口值，实际写副作用由阵列端见证。
    timing: >-
      沿前取输入，沿后在两路命令与载荷稳定后比较。活动且使能 00 的换路沿可在新资格路看到旧地址，
      因为命令更新而载荷保持。低 ACK 不冻结采样，沿间没有从当前入口载荷直达子端的组合旁路。
      本层存一组共用载荷，无 FIFO、满标志或 ACK 释放动作。目标吞吐、在途数量和保持义务由对端协议确定。
    source: >-
      inputs/rtl/L2Slice.sv#L47-L81、#L84-L110、#L111-L138、#L198-L215；
      inputs/rtl2spec/L2Slice_design_document_zh.md#P-PAYLOAD 及 semantic_review.json 的同名行为为同源实现复核。
      inputs/docs/l2-slice0-mbist-boundary.md#L11-L12 支持 Directory 与 DataStorage 的交接方向，
      对舍去位是否属于合法载荷、换路期间的旧载荷可否消费及阵列写入含义无独立条款。
    basis: inferred
    next_action: >-
      按 OPEN-CTRL-01 与 OPEN-ACK-01 获取生产者编码、目标地址/掩码/数据合同及目标采样见证。
      核对裁掉的高位在合法命令中是否可忽略，以及无资格常显和活动 00 换路时的写使能及阵列选择。

  - id: P-ACK
    statement: >-
      每个非复位上升沿独立采样 mbist_req，两路 req 均呈现这个样本。
      上游 mbist_ack 等于已采样请求与两路实时 ACK 的或值相与。
      请求扇出及 ACK 汇聚均独立于命令资格、广播和读写使能。
    precondition: >-
      复位已释放，请求和两路 ACK 已知。叶端可以独立驱动 ACK 电平以区分单路、双路、未选路、
      两路均无资格以及广播仅一路应答。实际对端 ACK 的早到、迟到、多拍和未选路合法窗口见 OPEN-ACK-01。
    observation: >-
      比较一位的 mbist_req、toNextPipeline_0_req、toNextPipeline_1_req，
      以及一位的 toNextPipeline_0_ack、toNextPipeline_1_ack 和 mbist_ack。
      请求样本为 0 时屏蔽所有 ACK。为 1 时，子 ACK 00 给 0，01、10、11 均给 1，
      包括仅无资格路 ACK 或广播中仅一路 ACK。接口缺少 ready、请求标识和完成计数，
      低 ACK 期间仍按 P-SELECT、P-PAYLOAD 规则采样。ACK 电平只给出本级组合应答。
    timing: >-
      非复位时比较请求沿前输入与沿后稳定的扇出，包括请求撤销后的下一上升沿。
      保持请求样本不变并在两沿之间切换子 ACK，传播稳定后立即比较 mbist_ack，
      沿间改变当前 mbist_req 则须等下一上升沿才改变该门控。复位时按 P-RESET 比较异步屏蔽。
    source: >-
      inputs/rtl/L2Slice.sv#L111-L138、#L196-L209；
      inputs/rtl2spec/L2Slice_design_document_zh.md#P-ACK 及 semantic_review.json 的同名行为为同源实现复核。
      inputs/docs/l2-slice0-mbist-boundary.md#L9-L20 旁证实际下级 L2Directory、L2DataStorage 各自每沿采样
      req 并从自身请求样本形成 ACK。独立叶端的沿间 ACK 变化用于检查组合路径，
      实际接入的 ACK 时序由对端产生，资料未提供命令归属和阵列完成协议。
    basis: inferred
    next_action: >-
      按 OPEN-ACK-01 获取两路目标接受、阵列提交、ACK 归属/窗口、等待上限及广播完成合同，
      用阵列选择、写使能或可区分读回核对单路、双路和等待。上游应答消费仍由 OPEN-RETURN-01 承接。

  - id: P-RETURN
    statement: >-
      当前入口活动控制本次读字是否更新，同一沿的取值路由使用沿前已保存的完整数组号。
      沿前命中路 0 时取 Directory 的 148 位，命中路 1 时取 DataStorage 的 137 位并将高 11 位补零，
      沿前空选且当前活动时写 148 位零，非活动沿保持。已采样广播只影响命令资格，
      读回仍只按数组译码，已知数组时两路互斥。当前 ACK 和读写使能不参与读字写条件。
    precondition: >-
      在稳定复位相位外先建立已知沿前数组历史。被选返回和当前活动相关输入在上升沿前已知且稳定，
      两路返回使用不同图案。保持和空选择对照先建立非零读字，再分别驱动非活动和活动空选。
      ACK 低、读写使能均低及广播换路为可比较的叶端条件，返回有效与消费许可见 OPEN-RETURN-01。
    observation: >-
      沿前记录当前入口活动条件、两路输入 toNextPipeline_0_outdata[147:0] 和
      toNextPipeline_1_outdata[136:0] 及由输入采样历史确定的旧数组，沿后比较 mbist_outdata[147:0]。
      路 1 检查 [147:137] 全零及 [136:0] 原样，路 0 比较全宽。
      连续 0→1→0 时同一沿可见新命令选路和按旧路采样的读字。
      广播采入域外数组的当沿仍可能取旧路，下一活动沿若沿前数组域外才写零。
      非活动沿与沿间返回变化应保留旧读字。公开端口只呈现寄存字，缺有效位、请求标识和消费反馈。
    timing: >-
      上升沿前取得活动输入、旧数组和子返回，沿后稳定取命令和读字的同次快照。
      当前数组可参与当沿的活动判定，同时用于随后更新命令历史，取数路由仍从更新前的历史得出。
      读字无子端数据的组合直通；本层只保留一组读字，下一活动沿可覆盖，且无消费清除动作。
      当前请求为 0 时，高广播仍可使读字更新。复位相关沿单按 P-RESET 的已知相位判定。
    source: >-
      inputs/rtl/L2Slice.sv#L84-L110、#L124-L144、#L197；
      inputs/rtl2spec/L2Slice_design_document_zh.md#P-RETURN 及 semantic_review.json 的同名行为为同源实现复核。
      inputs/docs/l2-slice0-mbist-boundary.md#L9-L12 旁证两条返回路径、路 1 宽度及当前配置控制侧无消费者。
      文档中对旧数组采样与补零的记载是实现描述，未给独立的返回窗口、请求关联或消费义务。
    basis: inferred
    next_action: >-
      按 OPEN-RETURN-01 获取两路返回有效窗口、请求关联及控制器 ACK/读字消费合同，
      用标签或等价消费见证核对连续换路、广播及低 ACK。未知选择和未知返回的比较策略见 OPEN-X-01。

  - id: P-RESET
    statement: >-
      一位高有效 reset 异步清零九个命令和载荷寄存字段。清零稳定后，两路命令字段、请求和上游 ACK 为零，
      即使子 ACK 保持为 1。读字没有异步复位赋值，仍由 clock 上升沿及入口活动控制。
      稳定复位时若沿前数组已清零，活动沿写零，非活动沿保留已建立的读字。
    precondition: >-
      用已知非零命令、载荷、读字和子 ACK 建立复位前历史。在 clock 低相位断言和释放 reset，
      留出在下一上升沿前稳定的观察窗。复位期间分别给已知非活动与活动输入。
      初值不作为预期，复位同沿及外部在途处置的合法条件见 OPEN-RESET-01，四态见 OPEN-X-01。
    observation: >-
      在无时钟上升沿的复位断言后检查两路 18 个命令输出及 mbist_ack 清零，
      并比较 mbist_outdata 保持。分别比较稳定复位中非活动沿的保持和活动沿的清零。
      释放本身只解除复位，释放后的非活动沿仍按各字段采样规则处理。
      首个活动沿可呈现新命令，但读字按清零的沿前数组取零；第二个活动沿按首沿建立的数组取相应路或空选。
      读字保持、清零和恢复仅说明本地状态，对端旧请求取消、旧返回隔离及首个有效消费需要独立观察。
    timing: >-
      非复位采样位于 clock 上升沿，命令清零由 reset 上升沿异步触发，高电平在时钟沿也使清零优先。
      reset 下降沿本身不触发状态更新。复位断言与时钟上升沿同现时，读字过程仍按当沿采样到的活动
      和沿前数组求值，命令清零通过非阻塞赋值生效，不能预设读字采样前数组已清零。
      释放同沿也不套用稳定释放的期望，平台的采样、恢复和撤销规则待确认。
      接口无 flush、replay、cancel 或错误输出，需由系统见证取消或保留和后续首个有效消费。
    source: >-
      inputs/rtl/L2Slice.sv#L47-L48、#L111-L195、#L196-L215；
      inputs/rtl2spec/L2Slice_design_document_zh.md#P-RESET 及 semantic_review.json 的同名行为为同源实现复核。
      原 RTL 中条件初始块受宏控制，所接收的预处理视图也不能给出产品读字初值保证。
      inputs/docs/l2-slice0-mbist-boundary.md#L18-L20 仅提示需要确认复位和合法激励，未给平台复位或取消合同。
    basis: inferred
    next_action: >-
      按 OPEN-RESET-01 请平台、控制器及目标方给出允许的断言/释放相位、同沿采样规则和在途处置，
      联合核对接受、取消或保留、旧返回隔离以及首个有效消费。按 OPEN-X-01 取得四态输入和判定策略。
checkpoints:
  - id: CK-SELECT
    requirement: P-SELECT
    stimulus: >-
      先完成低相位复位并稳定释放。用已知段内命令建立路 0、路 1 单路历史，再用段内广播建立双路历史。
      请求高、广播低时逐值检查 0x11–0x22，特别是首末及 0x1a→0x1b，并以 0x10、0x23、0x00、0x3f 对照。
      从单路和双路分别施加非广播未命中及段内低请求。低请求高广播分别采入段内与域外数组；
      这些域外和单独广播输入限定为叶端特征化，生产许可由 OPEN-CTRL-01 承接。
    observation: >-
      沿前记录 mbist_array[5:0]、mbist_all、mbist_req、mbist_writeen、mbist_readen 和历史。
      同一沿后稳定窗取得两路 array、all、writeen、readen、addr、addr_rd 快照。单改当前数组或广播时另取无沿稳定窗。
    comparison: >-
      按两个固定区间查表并依据当前入口和先前输入样本选择新旧命令。两路独立比较各字段，
      有资格路数组、广播和使能取采样值，路 0 array 取低 5 位，路 1 保留 6 位。
      无资格路这四字段及两地址均为零，有资格路两地址按 CK-PAYLOAD 比较。
      资格以采样的完整 6 位数组或广播判定，req、be、indata 另按关联检查点比较。
    controls: >-
      以 0x1a/0x1b 检出端点错误。对相同非活动输入分别预置单路与双路，检出误清或误采；
      比较同一域外数组无广播保持与高广播双路呈现，检出把活动条件用于输出门控、漏广播及先裁剪再译码。
    completion: >-
      按数组、输入类别及旧历史逐项对账，要求每个指定沿都完成两路比较，沿间对照亦须比较。
      只有比较成功的观察可计入相应覆盖。目标是否接受仍由 OPEN-ACK-01 承接。

  - id: CK-PAYLOAD
    requirement: P-PAYLOAD
    stimulus: >-
      稳定释放后以段内活动沿装入可辨的新旧载荷。两个 13 位地址用独立图案，
      分别翻转各自的位 9、10、12；掩码翻转位 0、1、7；数据翻转位 136、137、147，另取全零、全一。
      交叉入口活动与使能 00/01/10/11（顺序为读、写）。用广播下 0x11 与 0x31 观察数组位 5，
      用单路及活动 00 换路观察地址门控。连续装入时保持 ACK 00。双使能、域外广播和裁剪高位属叶端特征化，
      产品并发、地址含义与可舍位由 OPEN-CTRL-01 和 OPEN-ACK-01 承接。
    observation: >-
      沿前记录 mbist_addr[12:0]、mbist_addr_rd[12:0]、mbist_be[7:0]、mbist_indata[147:0]、
      入口活动和使能。沿后同拍采两路 addr、addr_rd、be、indata 以及用于关联的 array、all、readen、writeen。
      在无采样沿的载荷输入变化前后各取稳定快照。
    comparison: >-
      从驱动历史取最近一个活动且至少一项使能为高的完整四字段样本。比较有资格路两地址：
      路 0 各取 [9:0]，路 1 各取 [12:0]；无资格路两地址为零。逐位比较常显 be、indata，
      路 0 分别取全 8、148 位，路 1 分别取 [0]、[136:0]，两路均不受资格门控。
      路 0 数组位 5 的裁剪与路 1 全宽按 CK-SELECT 联合比较。沿间输入变化时输出仍取已采样历史。
    controls: >-
      单读与单写分别改变四项输入并观察全组更新，活动 00 或非活动对照保留旧载荷；
      活动 00 换路应把旧地址呈现给新资格路。对同一保留位与裁剪位分别翻转，配以非零无资格路载荷，
      检出反向切片、读写地址串线、只锁存单方向和误屏蔽常显字段。
    completion: >-
      每个样本结清两地址、掩码和数据在两路的比较，记录条件、历史及首个差异位；沿间稳定要有独立记录。
      舍位定义与无资格路无写副作用的产品判断需生产者及实际目标证据。

  - id: CK-ACK
    requirement: P-ACK
    stimulus: >-
      稳定释放后由已知段内单路、段内广播和复位清零建立各资格历史。沿前分别给请求 0/1，
      交叉子 ACK 00、01、10、11，两位分别对应路 0、路 1。用非广播域外高请求维持复位后的双路无资格；
      另用域外广播形成双路资格且读回空选。沿间单改 ACK 或入口 req，下一沿采样撤销。
      每种资格历史均在低广播、域外当前数组的非活动沿分别采样请求 0/1，使已有资格保持，
      然后遍历四类子 ACK；双路无资格从稳定复位历史建立。仅无资格路 ACK、单 ACK 广播和任意沿间
      ACK 电平是可驱动叶端对照，实际时序许可见 OPEN-ACK-01。
    observation: >-
      沿前记录 mbist_req，沿后稳定采 toNextPipeline_0_req、toNextPipeline_1_req 及 mbist_ack。
      在同一请求样本下，于两沿间实时 ACK 切换并稳定后记录 toNextPipeline_0_ack、
      toNextPipeline_1_ack 和 mbist_ack；跨下一沿核对 req 撤销，复位组合屏蔽另见 CK-RESET。
    comparison: >-
      两路 req 逐位等于最近非复位沿的请求样本。该样本为 0 时 ACK 恒 0；为 1 时仅子 ACK 00 对应 0。
      同步核对持续低 ACK 的连续活动沿按 CK-SELECT、CK-PAYLOAD 覆盖旧值；局部等值没有 ACK 到达上限。
    controls: >-
      对同一组子 ACK 切换采样请求，区别当前 req 门控与已采样 req 门控。
      对同一高样本分别使用仅路 0、仅路 1、高双路和低双路 ACK，交叉单路及广播资格，
      检出选路 ACK 门控、两路都须 ACK 和错加寄存拍。低 ACK 保持与连续新命令并行对照，检出假反压。
    completion: >-
      对账请求样本与两路扇出、八类组合快照、沿间变化及撤销后的比较，保留两路资格上下文。
      目标事务关闭须有独立协议定义的接受与提交事件、归属、窗口和单路、双路及等待对照。
      阵列选择、写使能或可区分读回用于见证目标事件；上游是否消费另按 OPEN-RETURN-01 判定。

  - id: CK-RETURN
    requirement: P-RETURN
    stimulus: >-
      稳定释放后从可追踪活动沿建立沿前路 0 或路 1。两路提供不同已知图案，
      使路 0 [147:137] 非零、两路低位不同，路 1 位 136 置 1。连续 0→1→0，同时改变两路返回；
      另比较广播开关、广播高且请求低、读写 00 和 ACK 00。沿间单改两路返回。
      实际目标有效窗、请求关联和低 ACK 时的消费许可由 OPEN-RETURN-01 承接。
    observation: >-
      在沿前快照记录当前入口活动、从驱动历史确定的旧数组、toNextPipeline_0_outdata[147:0]
      和 toNextPipeline_1_outdata[136:0]。沿后稳定同拍对比新命令选路与 mbist_outdata[147:0]，
      无沿窗口另记读字保持。读字初值在首次确定采样前无比较信用。
    comparison: >-
      用旧数组的固定区间在沿前返回中选值：路 0 全宽，路 1 分别比较高 11 位为零和低 137 位原样，
      已知空选返回全零。以本沿活动选择更新或旧字保持，再更新预期命令历史。
      广播只改变命令资格，读字选择不扇出。ACK、操作使能和已采样广播均不门控读字写入。
    controls: >-
      对相同当前命令用两种旧数组历史分别比较，检出提前一拍使用新数组；
      串接 0→1→0，检出选错路和延后一拍。高位图案检出路 1 符号扩展、污染和路 0 截断。
      从相同旧数组比较广播关闭与开启，配不同非零返回检出广播双路合并。沿间变化对照检出组合直通。
    completion: >-
      结清每个计划活动沿的读字和同拍命令对账，并比较已知旧字的非活动及沿间保持。
      空选与等待按 CK-COVER-WAIT 单独记录；控制器完成义务须由协议及可关联的消费见证关闭。

  - id: CK-RESET
    requirement: P-RESET
    stimulus: >-
      先用确定活动沿建立非零已知读字；复位前采入段内数组、广播=1、请求=1、读写使能=11，
      使两路均具命令资格。选取两地址低 10 位非零、掩码最低位非零、数据低 137 位非零且两地址不同，
      保证各路待清字段在复位前均有非零对照；令至少一个子 ACK 为高。
      在时钟低相位断言和释放 reset，各留稳定窗。复位保持中先给非活动沿、再给活动沿，
      释放后插入非活动沿并连续给两个命中活动沿，使后两沿可辨地换路。复位期间活动是叶端探测；
      同沿时序、合法断言窗口及在途处置由 OPEN-RESET-01 承接。
    observation: >-
      分别记录断言前、断言后无时钟上升沿的稳定窗、复位中两类上升沿后、释放后无沿窗、
      释放后的非活动及首个和次个活动沿。逐项观察两路 array、all、req、writeen、be、addr、
      indata、readen、addr_rd 与上游 mbist_ack、mbist_outdata，并保存沿前入口和两路 ACK、返回。
    comparison: >-
      异步断言后两路 18 个输出和上游 ACK 全零，已知读字仍保持；稳定复位的非活动沿保留旧字，
      活动沿在已清零旧数组前提下写全零，命令域仍清零。释放本身无采样，后续非活动沿按入口规则。
      首个活动沿按清零旧数组写零且同时呈现新命令，次个活动沿按首沿建立的数组取回。
    controls: >-
      用非零旧字对照非活动保持与活动写零，检出读字误加异步复位或误加复位期间禁止采样。
      两路返回均非零且有区别，首个活动沿若误取新数组会与零字不同；次沿若仍用空选也可区分。
      子 ACK 保持高用于区分复位时请求门控是否已清零。
    completion: >-
      无沿窗和每个计划上升沿均须比较并保留相位记录，区分首个活动沿与首个产品可消费结果。
      复位同沿及旧请求取消、保留或重取和旧返回隔离须得到平台合同及跨端事务见证后方可关闭。

  - id: CK-COVER-WAIT
    requirement: P-RETURN
    stimulus: >-
      在稳定释放、ACK 为 00 的条件下先造段内历史和非零旧读字。分两组：
      一组用无广播的域外高请求并把原选路返回改为与旧读字不等的已知值，另一组用广播装入域外数组且当沿旧路仍给非零，
      随后一沿给段内命中请求。广播采入域外和域外未命中均限叶端特征化。
    observation: >-
      对两组记录沿前当前活动及旧数组、两路 ACK 与返回，沿后观察非零旧字的保持或由非零转零；
      同时记录广播装入域外当沿的旧路读字和下一沿的命令资格。
    comparison: >-
      非活动未命中保留旧字；广播采入域外的当沿取段内旧路，后续活动沿基于域外历史写零，
      此时新命令可见且 ACK 仍为 00。判断来自输入历史与实际端口逐位比较。
    controls: >-
      从非零历史分别比较保持和清零；在空选组对照采入域外的活动沿与随后命中沿，
      检出未命中即清零、同沿提前空选和以低 ACK 禁止更新。
    completion: >-
      两组分别保留完整快照及位比较，成功后才记录保持与活动空选分箱；
      这两个分箱仅结清本地读字比较，系统等待和在途完成仍归 OPEN-ACK-01、OPEN-RETURN-01。
```


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### L2Slice — Design spec

状态：`public-292ba8ef6 / DefaultConfig` 的 RTL2Spec 已由 Master 验收；
当前为静态设计与检测计划，不是产品合同签核。验收回执与范围见[验证规格](../verification/l2_slice0_pipeline.md)。

#### 职责与上下游

该切点只中继 Slice 0 的 MBIST 命令、两路请求和应答。路 0 接 Directory，
路 1 接 DataStorage。不执行存储访问，不保证下游已接受或上游已消费，
也不替代 L2Cache 五路分发级。本版生产控制输入绑定见
[MBIST 命令与应答边界](l2-slice0-mbist-boundary.md)。

#### 接口、配置与合法输入

确切 RTL 为 `L2Slice.sv`（SHA-256
`bee598806e028be9fde6fb8749e6d8173b1d7c7c518a840eb853bcf8a5e37cbd`）。
公开接口包含时钟、高有效复位、上游命令和两路双向子接口，无独立 ready、
flush 或返回有效位。活动条件为广播，或 req 且命中数组域。两路数组域
分别为 `0x11–0x1a`、`0x1b–0x22`；广播可使两路具备命令资格，
但不能据此判定双读返回合并。端口可驱动的读写并发、域外数组和独立广播
不等于控制器协议授权。

#### 行为要求、时序与并发

| ID | 叶级可观察行为 |
|---|---|
| `P-SELECT` | 活动沿更新选择与命令资格；未活动时保留旧资格。广播开放两路分发。 |
| `P-PAYLOAD` | 活动且读写至少一项有效时装入载荷。路 0 的地址、掩码、数据为 10/8/148 位，路 1 为 13/1/137 位。地址封锁随分支资格，掩码和数据常显；活动 00 可换路而保留旧载荷。 |
| `P-ACK` | 两路 req 都来自上一采样沿的 req，与数组选择无关；上游 ACK 为采样 req 与实时两路 ACK 之或的交。ACK 为零不阻止新命令采样。 |
| `P-RETURN` | 活动沿按沿前数组取路 0 全宽读字、路 1 零扩展读字或空选择零值，不按本沿新数组取数。非活动时保持旧字，不把读字更新当作消费。 |
| `P-RESET` | 异步复位清请求、命令资格和载荷；读字没有独立复位。低相位断言、稳定后有无活动沿以及释放后的头两个活动沿须分开判定。 |

#### 依据与待确认问题

[本版 MBIST 命令与应答边界](l2-slice0-mbist-boundary.md)定位 L2Cache、
Directory 和 DataStorage 的连接，并区分 ACK 电平与实际阵列操作。
当前规格不以该结构旁证关闭父级协议待验证项。

当前生成 RTL 用于确认可驱动/观察面和实现关系。历史 Chisel 位置只保留为
设计溯源；控制器协议、目标提交、返回消费、复位并发和四态政策仍缺独立依据。

#### 切分与硬件绑定（2026-11-16）

逻辑身份：`mbist/l2_slice0_pipeline`；生成 top：`L2Slice`。

源码位置：`utility/src/main/scala/utility/mbist/MbistPipeline.scala:164`。

实例样本：`XSTop.core_with_l2.l2top.inner_l2cache.slices_0.mbistPl`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
