
# l2_slice3_pipeline 设计规格

## 本轮对象与基线

| 项目 | 本轮绑定与出处 |
| --- | --- |
| 派工与逻辑身份 | `dut:mbist/l2_slice3_pipeline`，MBIST Pipeline（L2Slice 族），模块 ID `M-d4e79a1206d1`。派工 (归档路径：`../../../../inputs/context/assignment.md`) · 基线上下文 (归档路径：`../../../../inputs/context/baseline.json`) |
| 本轮运行基线 | `public-292ba8ef6 / DefaultConfig`，XiangShan commit `292ba8ef6aa8095595a480d08030cbfbd1947259`。上下文登记的闭包包含一个文件，cache key 为 `e2118cb647cfadd65a639df9ce4c1e9938aa8acd11c40b32b32515022f896e9e`。外部缓存收据和完整生成链沿用来源记录，当前盘点以交付副本的字节指纹核对。来源 (归档路径：`../../../../INPUT-PROVENANCE.json`) · 基线上下文 (归档路径：`../../../../inputs/context/baseline.json`) |
| 实际 RTL | 单模块 `L2Slice_3`，CIRCT firtool `1.149.0`，217 个物理行，顶层无可覆盖参数。运行原件为 `inputs/rtl/L2Slice_3.sv`，SHA‑256 为 `7369067edd8a0238229a9e0c9ee34396218fc71099db0f798ce91c1569fa0fb1`。RTL (归档路径：`../../../../inputs/rtl/L2Slice_3.sv`) · 工具盘点 (归档路径：`../../../results/input_inventory.json`) |
| 构建与运行登记 | 顶层 `L2Slice_3`，仓库登记的 Python 导出名 `L2Slice_3Dut`。ToffeeUT 配方仅使用上述原始文件，filelist、外部宏及 include 目录为空，`timing: false`，构建 jobs 为 2。任务运行种子及 worker 数均为 1。导出登记 (归档路径：`../../../../ucv.json`) · 运行配置 (归档路径：`../../../../ucagent-ut.yaml`) |
| 历史绑定 | 根 `workspace.json` 的 schema2 记录相同模块 ID 和 top，`observed_baseline` 为 `public-e716c7658`，`verification_state` 为 `scaffold`。观察日期为 2026-11-16，配置为 DefaultConfig、单核、CHI E.b、OpenLLC，带 `--fpga-platform --reset-gen`。实例样本为 `XSTop.core_with_l2.l2top.inner_l2cache.slices_3.mbistPl`，直接父级为 `Slice_3`（`mbistPl`，第 10593 行），声明登记在 `utility/src/main/scala/utility/mbist/MbistPipeline.scala:164`。该记录支持历史身份与切点追溯，其配置细节、观测和执行结论仅适用于原基线。派工中另列的 2026-11-17 Excel 证据点及旧 PASS 同样保留原有适用范围。仓库绑定 (归档路径：`../../../../workspace.json`) · 历史设计规格 (归档路径：`../../../../inputs/context/current_design_spec.md`) · 派工 (归档路径：`../../../../inputs/context/assignment.md`) |

`UTProject(inspect)` 返回 `provided`、单 DUT `l2_slice3_pipeline`、工程 `ut_project`、bench `.`，以及两份登记文档和一个 RTL 文件的指纹。`UTProject(scaffold)` 在原输出目录建立了本 DUT 的 schema2 骨架。当前 ToffeeUT 的项目相对入口为 `tests` 和 `env/__init__.py`，pytest 根为 `ut_project`，项目 fixture 登记为 `conftest.py`，原生包目录登记为 `dut`。根 `workspace.json`、历史 README 与历史验证规格描述仓库中的 `testbenches/l2_slice3_pipeline/` 布局及显式失败占位，供集成追溯。当前 fixture 与冒烟状态须由后续授权阶段建立证据。工具盘点 (归档路径：`../../../results/input_inventory.json`) · [ToffeeUT 工程](../../../workspace.json) · [pytest 配置](../../../pytest.ini) · Toffee 配置 (归档路径：`../../../toffee.toml`) · 仓库布局 (归档路径：`../../../../workspace.json`) · 历史 testbench README (归档路径：`../../../../inputs/context/current_testbench_README.md`) · 历史验证规格 (归档路径：`../../../../inputs/context/current_verification_spec.md`)

## 已验收输入与可用证据

- 来源记录指向 RTL2Spec 任务 `task-000027`（client `c65274c1569d47faa0cd967966eae0d0`）。本地验收收据的 signature 字段与来源记录相同，九条 `artifact_sha256` 均与实际读取指纹相符。2026-12-08 文档验收覆盖结构、精确端口、证据和源码复核记录。收据中 semantic proof、simulation、formal 均为 `Unrun`。来源说明 (归档路径：`../../../../INPUT-PROVENANCE.md`) · 来源记录 (归档路径：`../../../../INPUT-PROVENANCE.json`) · 本地验收记录 (归档路径：`../../../../inputs/rtl2spec/validation.json`)
- 设计文档及质量复核使用模板 `v6.0.0` 和插件 `0.7.0`。采集由 pyslang `9.1.0` 完成。RTL2Spec 的 `Generic` 是 provided 采集标签，实际运行配置来源为派工和基线上下文。manifest 的 source-state 摘要 `05171a23078d29ed3cf3fe88ce27ed7756c748799c30c41f3bc51143f17ff224` 标识源树，五份本地 context 副本逐个匹配其原始条目。设计文档 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_design_document_zh.md`) · 质量复核 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_document_quality_review.md`) · manifest (归档路径：`../../../../inputs/rtl2spec/evidence/manifest.json`)
- RTL2Spec 原始副本与运行原件字节一致。预处理视图具有独立指纹 `3d281723fc867eb9bb6ead7ee6d1fc0c5f8618e22c4e0c0cc8c7a7b42fb3212f`。source map 的 217 条记录与原始物理行同号，精确端口逐项核对源文件第 47–81 行与 CSV 的名称、方向、位宽和行号。端口 Markdown 为同一采集的表格视图。原始副本 (归档路径：`../../../../inputs/rtl2spec/evidence/L2Slice_3.sv`) · 预处理视图 (归档路径：`../../../../inputs/rtl2spec/evidence/L2Slice_3.preprocessed.sv`) · source map (归档路径：`../../../../inputs/rtl2spec/evidence/source_map.json`) · 端口 CSV (归档路径：`../../../../inputs/rtl2spec/evidence/ports.csv`) · 端口 Markdown (归档路径：`../../../../inputs/rtl2spec/evidence/ports.md`)
- 语义复核覆盖选择、载荷、ACK、读回和复位五个既有条目，登记 28 条赋值事实。质量报告原样记录 `SPEC_ARTIFACT_INVALID` 曾限制两类赋值事实的机器表达（活动式 `activated`、含异步复位事件过程中的 `arrayReg` 采样），对应段落由其人工复核支撑。最终收据记录文档检查通过。独立正确性预期须来自已提供且字节未变化、适用于本配置的独立需求或协议。本阶段资料支持身份、接口与结构推断。经 RTL 推导的行为保持候选（inferred），缺少独立规则的义务保持 OPEN。语义复核 (归档路径：`../../../../inputs/rtl2spec/semantic_review.json`) · 质量复核 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_document_quality_review.md`) · 来源判据 (归档路径：`../../../../guide_doc/ut_contracts.md`)

## DUT 接口与责任

实际边界是一个 MBIST 命令与反馈切点，共 35 个 unsigned logic 端口，15 入、20 出、0 inout。以下方向均相对 DUT。地址表中的宽度按端口位数计，地址单位、合法范围及编码由控制器和目标合同确认。RTL 声明 (归档路径：`../../../../inputs/rtl/L2Slice_3.sv#L46`) · 精确端口表 (归档路径：`../../../../inputs/rtl2spec/evidence/ports.csv`)

| 接口 | 实际信号与宽度 | 边界责任 |
| --- | --- | --- |
| 平台 | 输入 `clock`、`reset` 各 1 位 | 平台提供时钟及复位协调。叶端可在公开端口观察上升沿采样及高有效复位的本地效果。 |
| 上游 `mbist_*` | 输入 `array` 7 位，`all/req/writeen/readen` 各 1 位，`be` 8 位，`addr/addr_rd` 各 13 位，`indata` 148 位。输出 `ack` 1 位、`outdata` 148 位 | 控制器负责合法命令及消费。DUT 采样入口、呈现上游 ACK 与读回字。公开端口可观察各自的时序，入口无 ready，读回无独立 valid、标签或消费者握手。 |
| 路 0 `toNextPipeline_0_*` | 输出 `array` 7 位，`all/req/writeen/readen` 各 1 位，`be` 8 位，`addr/addr_rd` 各 10 位，`indata` 148 位。输入 `ack` 1 位、`outdata` 148 位 | DUT 负责子路命令呈现及位宽适配。捕获实现的比较域为 `0x47–0x50`，父级旁证对应 Directory_3。 |
| 路 1 `toNextPipeline_1_*` | 输出 `array` 7 位，`all/req/writeen/readen/be` 各 1 位，`addr/addr_rd` 各 13 位，`indata` 137 位。输入 `ack` 1 位、`outdata` 137 位 | DUT 负责子路命令呈现及位宽适配。捕获实现的比较域为 `0x51–0x58`，父级旁证对应 DataStorage_3。 |

两路目标承担真实接受、提交和阵列存取。RTL2Spec 附录 C 转述的当前生产结构旁证记录了 CoupledL2 到 Slice_3 内 `mbistPl` 的连接、两个子目标以及九个上游命令输入在当前生产集成绑零。父级、控制器、子目标源码在本轮闭包之外，旁证沿用原有证据边界。叶级端口可驱动性与生产入口合法性分别记录。当前生产结构旁证 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_design_document_zh.md#L404`) · 采集范围 (归档路径：`../../../../inputs/rtl2spec/evidence/manifest.json`)

## 主要验证风险与独立规格待决项

规划优先检查沿前与沿后采样的区分、命令选择与载荷保持的不同条件、两路地址和数据位宽差、实时 ACK 与读回时间的关系，以及复位下命令字段和读字的不同观测时点。端口可驱动的域外 ID、广播无请求、读写同高、未选路应答等仅支持其明确标注的叶级结构对照。后续检查应保留可区分的输入历史、公开端口快照、逐项比较及完成义务。叶级有限观察窗口的长度与产品应答期限各自需要依据。验证策略 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_design_document_zh.md#L202`) · 风险复核 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_document_quality_review.md#L13`)

| 待决项 | 证据与对验收的影响 | 关闭所需材料或动作 |
| --- | --- | --- |
| `OPEN-CTRL-01` | 当前生产绑零旁证与叶级端口结构均已记录。命令合法 ID、地址单位和范围、读写/全选组合、保持义务、入口接受时点仍未确认。阻塞生产可达性与合法命令的独立判据。 | 控制器及集成负责人提供适用本基线的协议和生产绑定证据。若使用启用 MBIST 的其他配置，其执行结论按该配置记录。 |
| `OPEN-ACK-01` | 叶端可观察组合 ACK。子 ACK 来自采样请求的旁证与真实接受、提交、阵列完成之间仍缺合同和对应观测。阻塞端到端完成判定。 | Directory_3、DataStorage_3 及控制器接口负责人确认各路 ACK 的合法来源、活性及完成规则，补实际目标提交和阵列操作的独立观察。 |
| `OPEN-RETURN-01` | 叶端读字无有效标签或消费握手，切换沿的结构证据使用沿前选择。响应归属、数据有效时点及控制器消费仍未确认。 | 子目标和上游消费者负责人提供数据有效、事务归属与消费合同，并对齐目标数据与控制器采样证据。 |
| `OPEN-RESET-01` | 叶端命令侧异步清除及读回保持有静态证据。平台释放、在途取消/排空/重试、首笔有效返回仍未确认。 | 平台及接口负责人提供复位时序与恢复义务，补对齐上下游的在途和首笔有效读回证据。 |
| `OPEN-EXEC-01` | 本阶段已完成静态功能与端口核对。当前验证设施、原生构建、冒烟、功能执行及覆盖均待后续阶段证明。RTL2Spec 中综合、断言编译和形式化亦为 Unrun。 | 由验证方在后续授权阶段接通环境、判据、checker 与覆盖，归档当前基线构建、实际运行选择、种子、比较结果及正反对照。 |

上述四条独立规格缺口对应的判据和硬件验收有具体外部依赖。已有输入足以继续叶级设计依据与可观察范围的整理。独立依据须由相应负责人交付，经适用性审查并作为启动输入登记后，相关要求方可重新定级。原开放项 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_design_document_zh.md#L299`) · 质量复核的限制 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_document_quality_review.md#L33`)

## 覆盖目标与退出约定

- Native 覆盖目标为 **line 99%、branch 99%、toggle 90%**。Functional 默认目标为 **每个正权重 group、point、cross 100%**。任何例外须由验证合同明确说明依据和范围影响。必验场景和缺口审阅按原政策执行。原生缺口逐项保留选择器、证据、影响与关闭条件。功能覆盖由达到真实采样事件且完成比较的样本支撑。覆盖政策 (归档路径：`../../../../COVERAGE-POLICY.json`) · 运行配置 (归档路径：`../../../../ucagent-ut.yaml`)
- **工作流完成与报告交付**依赖所选阶段的 Checker 验收及相应交付物。报告允许披露真实 FAIL、ERROR、UNCERTAIN、其他原始用例终态、独立规格 OPEN、未执行与未证明范围。报告引用当前适用的构建和运行回执、精确 nodeid、采样或波形及覆盖记录，并保留真实反例和归因状态。历史材料仅支持其原版本结论。
- **硬件验收**要求当前 RTL 与原生构建、实际选择、种子及同轮证据对齐，必验要求具备合法激励、独立 expected、可观察比较、完成义务和必要正反对照，并满足覆盖目标和缺口审阅。真实设计失败支持 FAIL 结论。必验 OPEN、依据不足、未完成义务和覆盖缺口保留相应未完成状态。只有端口结构一致性的结果单列适用范围，不能代替产品协议或端到端通过。
- 输入盘点与范围约定已在需求规划阶段验收。本规格记录功能要求、端口观察、行为分组与检查点。实施及运行证据由后续授权阶段建立。

## 功能要求的适用前提与观测

- **生产可达性**见当前基线的父级绑零旁证。按该旁证，九个入口命令输入在已记录的生产连接均为 0，因而该连接不给此叶端提供活动命令。启用 MBIST 的接线及非零命令历史需要适用生产绑定和控制器证据。两路目标的实际源文件仍在当前闭包之外。生产连接记录 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_design_document_zh.md#L404`)
- **协议合法性**由控制器、Directory_3、DataStorage_3 与平台合同确定。两个比较区间属于当前叶端解码，地址位宽属于物理形状。允许的 ID、地址单位及范围、全选与请求关系、读写同高、保持和取消条件、反馈有效性的协议规则见对应 OPEN。入口采样、下游命令呈现、目标接受、提交、阵列完成和上游消费分别记录。历史规格待审项 (归档路径：`../../../../inputs/context/current_design_spec.md#L9`) · 基线派工 (归档路径：`../../../../inputs/context/assignment.md#L30`) · 本轮质量复核 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_document_quality_review.md#L32`)
- **叶级可驱动性**以端口无符号位宽、可复现历史和采样相位为前提。对已知二值输入，可用域外 ID、全选无请求、读写同高、无选择或未选路子 ACK 做结构区分。调用这些对照前先用复位或前序采样建立指定历史，随后在上升沿前稳定入口与子读字，并在沿后寄存更新和组合传播稳定时读取全部相关公开端口。沿间 ACK 扰动单独采样。复位断言和释放安排在沿间以避开零时间竞态，平台要求继续见 OPEN-RESET-01。端口表 (归档路径：`../../../../inputs/rtl2spec/evidence/ports.csv`) · 采样说明 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_design_document_zh.md#L80`)
- **活动与历史**使用当前入口条件 `mbist_all || (mbist_req && mbist_array ∈ [0x47, 0x58])`。选择历史由较早的活动沿采样得到，以沿前已存 ID 判断返回来源，以沿后已存 ID 或全选判断各路命令传播。空历史通过命令清零建立，此时已存 ID 为 0、全选为 0。已选历史通过明确的活动采样建立，并用路口 ID、全选或操作资格复核。相同的未命中请求可在空历史只抬高两路请求，也可在已选历史维持原传播。空选择只约束按传播资格门控的字段，掩码与写字仍可呈现既有值。活动、选择与采样 (归档路径：`../../../../inputs/rtl/L2Slice_3.sv#L84`) · 公开输出 (归档路径：`../../../../inputs/rtl/L2Slice_3.sv#L196`)

## 位宽校对及证据边界

本轮将端口 CSV 的 35 条记录与原始 RTL 的名称、方向、声明位宽和源行逐项对照，一致为 15 入、20 出。以下裁剪由 DUT 本地赋值解释。上游的语义位宽、两个目标实际消费的位和高位用途仍需各自合同与连接证据。端口 CSV (归档路径：`../../../../inputs/rtl2spec/evidence/ports.csv`) · RTL 接口 (归档路径：`../../../../inputs/rtl/L2Slice_3.sv#L46`)

| 字段及责任 | 公开观察与可区分边界 | 仍需的消费者证据 |
| --- | --- | --- |
| 路 0 的写地址及读地址，分别从 13 位保存值取低 10 位 | 选中路 0 时用低 10 位相同而位 10–12 不同的地址对照。路 0 无法观察高 3 位，路 1 有传播资格时保留两种地址的完整 13 位。两路未获传播资格时各自地址为零。 | Directory_3 与命令生产者确认地址单位、合法范围、上游高 3 位的约束与截断用途，见 OPEN-CTRL-01。 |
| 路 1 的掩码及写字，分别从 8 位、148 位保存值取最低 1 位、低 137 位 | 比较 `be[0]` 与 `be[7:1]` 的独立变化，分别改变写字位 136、137 和 147。路 0 的全宽掩码及写字可作为高位输入历史的结构对照，两路掩码与写字均持续呈现。 | DataStorage_3 与命令生产者确认掩码语义、数据编码、高位用途及实际提交字段，见 OPEN-CTRL-01 与 OPEN-ACK-01。 |
| 路 1 的 137 位子读字至 148 位上游口，路 0 为 148 位原宽路径 | 路 1 样本比较低 137 位并单独检查 `mbist_outdata[147:137]` 为零。用路 0 非零高位对照，核实采样沿及上游口能够呈现高位。 | 两个目标与控制器确认返回身份、有效时间、消费者所需位及采样条件，见 OPEN-RETURN-01。 |

RTL2Spec 的 P-SELECT、P-PAYLOAD、P-ACK、P-RETURN、P-RESET 提供结构复核线索。公开接口的命令呈现可以核对字段和时间，入口缺 ready 及目标缺提交观测使协议接受和完成仍待独立来源。组合 ACK 可以在空选、未选路反馈或全选只有一路反馈时为高。读字捕获可与 ACK 独立发生，切换沿的返回来源可能与沿后新命令分支不同。复位只对命令状态提供直接清除，读回在复位稳定后仍可能按活动沿更新。当前启动资料的独立内容支撑身份与基线绑定，详细行为条款仍待提供，因此下列行为的依据为 `inferred` 或 `open`。后续用相同 ID 关联分组及检查点。行为与时序 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_design_document_zh.md#L109`) · 语义事实边界 (归档路径：`../../../../inputs/rtl2spec/L2Slice_3_document_quality_review.md#L21`) · 依据约定 (归档路径：`../../../../guide_doc/ut_contracts.md#L21`)

## Requirements

```yaml
kind: design
dut: l2_slice3_pipeline
behavior_groups:
  - id: G-L2S3-SELECT
    behavior: "选择采样、单路门控与全选传播，区分空选和已选历史"
    source: "inputs/rtl2spec/L2Slice_3_design_document_zh.md#L111"
    responsibility: "本层按已存 ID 与全选呈现两路资格。控制器承接生产绑定、可达命令和地址域。"
    requirements: [L2S3-SEL-HIT, L2S3-SEL-ALL, L2S3-SEL-EMPTY, L2S3-SEL-HOLD, OPEN-CTRL-01]
  - id: G-L2S3-PAYLOAD
    behavior: "读写资格、载荷更新及保持、门控地址与持续写载荷的位宽适配"
    source: "inputs/rtl2spec/L2Slice_3_design_document_zh.md#L129"
    responsibility: "本层采样、保留及适配两路字段。控制器和两个目标承接合法组合、位用途与实际消费。"
    requirements: [L2S3-OP-SAMPLE, L2S3-PAY-SAMPLE, L2S3-PAY-HOLD, L2S3-PAY-WIDTH-0, L2S3-PAY-WIDTH-1, OPEN-CTRL-01]
  - id: G-L2S3-ACK
    behavior: "独立请求广播与实时应答汇聚，包含空选、未选路和等待"
    source: "inputs/rtl2spec/L2Slice_3_design_document_zh.md#L147"
    responsibility: "本层呈现采样请求及组合反馈。Directory_3、DataStorage_3 和控制器承接 ACK 合法来源、接受、提交、完成与活性。"
    requirements: [L2S3-REQ-BROADCAST, L2S3-ACK-LIVE, OPEN-ACK-01]
  - id: G-L2S3-RETURN
    behavior: "沿前选择的读字捕获、空选取零与保持"
    source: "inputs/rtl2spec/L2Slice_3_design_document_zh.md#L165"
    responsibility: "本层捕获并扩展公开读字。目标与消费者承接返回身份、有效时点、位语义及消费。"
    requirements: [L2S3-RETURN-PHASE, L2S3-RETURN-EMPTY, L2S3-RETURN-HOLD, OPEN-RETURN-01]
  - id: G-L2S3-RESET
    behavior: "命令异步清除、读字保持及恢复边沿"
    source: "inputs/rtl2spec/L2Slice_3_design_document_zh.md#L183"
    responsibility: "本层清本地命令状态并维持独立读回采样。平台与上下游承接时序、取消、排空、重试及首笔有效返回。"
    requirements: [L2S3-RESET-CMD, L2S3-RESET-RETURN, L2S3-RESET-INIT, OPEN-RESET-01]
  - id: G-L2S3-EXEC
    behavior: "当前基线各行为的验证证据与签核义务"
    source: "inputs/rtl2spec/L2Slice_3_design_document_zh.md#L309"
    responsibility: "验证方负责归档后续执行证据与未执行范围。RTL2Spec 的静态验收与运行证明分别记录。"
    requirements: [OPEN-EXEC-01]
requirements:
  - id: L2S3-REQ-BROADCAST
    statement: "DUT 将每次采样到的入口请求同时呈现在两路。请求采样独立于 ID 命中、全选、读写资格及子 ACK。"
    responsibility: "DUT 负责请求呈现，两个目标负责各自接受。"
    precondition: "reset=0，沿前改变 mbist_req，并选用已知空选或已选历史。"
    observation: "同时比较 toNextPipeline_0_req 和 toNextPipeline_1_req，包含域外请求置位和子 ACK 高时的请求撤销。"
    timing: "沿间改变入口 req 时两输出保持。每个非复位上升沿采样，沿后两输出均为该样本。"
    source: "inputs/rtl/L2Slice_3.sv#L124-L131"
    basis: inferred
    next_action: "后续以相同请求序列交叉空选和已选历史，按 OPEN-CTRL-01 与 OPEN-ACK-01 核对入口协议及目标接受。"
  - id: L2S3-SEL-HIT
    statement: "入口未全选且请求命中时，DUT 采入该 ID 并仅向命中子路呈现采样 ID 和对应传播资格。路 0 为 0x47–0x50，路 1 为 0x51–0x58。"
    responsibility: "DUT 解码和传播，控制器负责提供协议允许的 ID。"
    precondition: "reset=0，mbist_all=0，mbist_req=1，当前 ID 在比较域内。"
    observation: "比较两路 array、all、readen、writeen、addr 与 addr_rd。未获传播资格的路对应字段为零，两个 req 仍按请求广播。"
    timing: "上升沿采入 ID，沿后传播到命中路。沿间输入 ID 变化时命令输出继续使用已存历史。"
    source: "inputs/rtl/L2Slice_3.sv#L84-L110"
    basis: inferred
    next_action: "后续检查两区间端点、路间边界 0x50/0x51、相邻未命中 0x46/0x59 和 7 位域边界 0x00/0x7F，并核对 OPEN-CTRL-01 的合法域。"
  - id: L2S3-SEL-ALL
    statement: "DUT 在全选输入为高时采入当前 ID 和全选，即使请求为低或 ID 未命中。采样后的全选将两路命令传播资格均置高。"
    responsibility: "DUT 负责双路呈现，控制器和目标负责全选命令语义。"
    precondition: "reset=0，沿前 mbist_all=1，分别构造 ID 命中与域外，并改变 mbist_req。"
    observation: "两路 array 都呈现同一采样 ID，两路 all 均高。两路 readen/writeen 与地址按已采样字段呈现，req 各自等于采样请求。"
    timing: "入口全选与 ID 在沿间变化时保持原传播，活动沿后才呈现新两路命令。"
    source: "inputs/rtl/L2Slice_3.sv#L84-L129"
    basis: inferred
    next_action: "后续对照全选无请求与命中无请求，按 OPEN-CTRL-01 取得全选组合及接收规则。"
  - id: L2S3-SEL-EMPTY
    statement: "从命令清零的空选历史施加未命中请求时，DUT 保持空选，仍向两路广播已采样请求。"
    responsibility: "DUT 负责空选下的公开呈现，目标是否接收由子目标合同决定。"
    precondition: "先建立已知空选，reset=0，mbist_all=0，mbist_req=1，当前 ID 未命中。"
    observation: "沿后两路 req=1，两路 array、all、readen、writeen、addr、addr_rd 为零。"
    timing: "未命中的上升沿更新 req，同时保留原 ID 与全选。"
    source: "inputs/rtl/L2Slice_3.sv#L84-L130"
    basis: inferred
    next_action: "后续与 L2S3-SEL-HOLD 使用相同域外请求进行配对。读回对照需要时建立子 ACK=00 的空选请求窗口。"
  - id: L2S3-SEL-HOLD
    statement: "非活动沿保持已选 ID、全选及读写资格。新请求样本可改变广播而旧命令仍呈现。"
    responsibility: "DUT 保持本地选择和操作资格，目标负责解释持续呈现的字段。"
    precondition: "先通过活动沿建立可识别的单选或全选且至少一项操作资格为高。reset=0，mbist_all=0，之后给未命中请求，或给命中 ID 且 req=0。"
    observation: "比较沿前沿后两路 array、all、readen、writeen 与地址，配合两路 req 检查选择保持及单独的请求更新。"
    timing: "入口不活动的上升沿保持四个选择与资格字段，沿后组合输出继续使用原历史。"
    source: "inputs/rtl/L2Slice_3.sv#L84-L137"
    basis: inferred
    next_action: "后续以不同前史对照同一非活动向量，并用 OPEN-CTRL-01 确认生产可达性与字段保持义务。"
  - id: L2S3-OP-SAMPLE
    statement: "DUT 在非复位活动沿独立采样入口的读资格与写资格，并按各路传播资格分别呈现。活动 00 可清掉旧操作资格，同时允许选择变化及已存地址在新选路呈现。"
    responsibility: "DUT 负责资格采样和输出，控制器与目标负责定义读写组合有效性。"
    precondition: "reset=0 且入口活动。建立非零前态并对照 readen/writeen 的 00、01、10、11，后者属于可驱动结构对照。"
    observation: "逐路比较 readen、writeen、array 和两个地址。无传播资格的一路两种操作资格为零。"
    timing: "活动上升沿后反映两个新资格，非活动沿与沿间入口变化保持旧资格。"
    source: "inputs/rtl/L2Slice_3.sv#L124-L136"
    basis: inferred
    next_action: "后续核对活动 00 切路与非活动读写变化，按 OPEN-CTRL-01 明确读写同高和无请求资格的协议适用性。"
  - id: L2S3-PAY-SAMPLE
    statement: "入口活动且任一操作资格为高时，DUT 将 be、addr、indata、addr_rd 四个字段成组更新。只读也采样写载荷，只写也采样读地址。"
    responsibility: "DUT 维护一组命令载荷，生产者保证所需字段，子目标负责实际使用。"
    precondition: "reset=0 且入口活动，readen/writeen 至少一项为高，四字段与已存样本可区分。"
    observation: "按两路位宽适配比较 be、indata 以及有传播资格子路的两地址。可在两路 ACK=0 时覆盖旧样本。"
    timing: "资格及载荷在同一上升沿采样，沿后新值稳定呈现。"
    source: "inputs/rtl/L2Slice_3.sv#L123-L136"
    basis: inferred
    next_action: "后续比较只读、只写和可驱动的同高输入，并用 OPEN-CTRL-01 核对非本操作载荷约束。"
  - id: L2S3-PAY-HOLD
    statement: "入口不活动或入口活动但读写均为 0 时，DUT 保持四个载荷字段。选择可以在活动 00 沿独立更新，令旧地址在新选路呈现。"
    responsibility: "DUT 负责载荷保持和地址门控。"
    precondition: "先采样一组可区分的非零载荷。reset=0，送活动 00 切路或不活动但读写为高的向量，入口载荷改为另一组。"
    observation: "比较两路 be、indata 保持旧值，并比较两地址是否随沿后传播资格呈现旧值或零。"
    timing: "沿间入口载荷变化无直通。未满足载荷条件的上升沿后仍使用原样本。"
    source: "inputs/rtl/L2Slice_3.sv#L124-L136"
    basis: inferred
    next_action: "后续与满足载荷条件的更新做成对控制，按两个地址和两种操作分别核对。"
  - id: L2S3-PAY-WIDTH-0
    statement: "路 0 有传播资格时，两地址各呈现保存值 [9:0]，无传播资格时两地址为零。路 0 的 8 位 be、148 位 indata 持续呈现完整保存值。"
    responsibility: "DUT 负责路 0 的位宽适配，Directory_3 和命令生产者确认地址及载荷消费。"
    precondition: "已建立已知载荷，分别让路 0 获得及失去传播资格。比较两地址的高 3 位和低 10 位变化。"
    observation: "比较 toNextPipeline_0_addr、addr_rd、be、indata。高 3 位不可从路 0 地址直接观察，可用传播资格有效的路 1 对照。"
    timing: "采样或异步清除后组合稳定时观察。地址随传播资格变化，掩码和写字保持已存值的呈现。"
    source: "inputs/rtl/L2Slice_3.sv#L198-L206"
    basis: inferred
    next_action: "后续对照 0x3ff/0x400 和相同低位不同高位，向生产者及 Directory_3 取得高位用途与合法范围。"
  - id: L2S3-PAY-WIDTH-1
    statement: "路 1 有传播资格时，两地址各呈现完整 13 位保存值，无传播资格时两地址为零。路 1 的 1 位 be 对应保存掩码的最低位，137 位 indata 对应保存写字 [136:0]，两者持续呈现。"
    responsibility: "DUT 负责路 1 位宽适配，DataStorage_3 和命令生产者确认高位用途及消费。"
    precondition: "建立已知载荷，改变地址高 3 位，并区分掩码位 0 与位 7:1、写字位 136 与位 137–147。"
    observation: "比较 toNextPipeline_1_addr、addr_rd、be、indata，配合路 0 全宽掩码和写字核对样本。"
    timing: "采样或异步清除后组合稳定时观察。读写资格为 0 时，地址仍由传播资格门控。"
    source: "inputs/rtl/L2Slice_3.sv#L207-L215"
    basis: inferred
    next_action: "后续配对比较裁剪边界，向 DataStorage_3 与生产者核对所需字段及其语义位宽。"
  - id: L2S3-ACK-LIVE
    statement: "DUT 将两路实时子 ACK 作逻辑或，再与已采样请求相与。空选、未选路单独应答、全选仅一路应答可令上游 ACK 为高，请求样本为 0 时上游 ACK 为低。"
    responsibility: "DUT 汇聚公开反馈。目标实际接受、提交、阵列完成及控制器对 ACK 的解释由边界外接口承担。"
    precondition: "建立已知请求和选择历史，在两沿间独立切换两个子 ACK。等待对照先观察所选路的 req 与操作资格。"
    observation: "同时记录两个子 ACK 输入、两路 req 及 mbist_ack。比较 00、01、10、11 及沿间撤回，观察 ACK=00 时新的合资格命令仍可被采样。"
    timing: "子 ACK 变化在沿间组合稳定后可见，无锁存、选路过滤或等待两路齐备。请求撤销在下个非复位上升沿后反映。"
    source: "inputs/rtl/L2Slice_3.sv#L196"
    basis: inferred
    next_action: "后续以空选、单选和全选做结构对照，按 OPEN-ACK-01 获取与目标事务绑定的接受、提交及完成证据。"
  - id: L2S3-RETURN-PHASE
    statement: "DUT 在活动沿按沿前 ID 采样命中子路读字。路 0 保留 148 位，路 1 的 137 位高补 11 个零。当前全选参与活动使能，已存全选、请求样本、读写资格及 ACK 均不选择返回来源。"
    responsibility: "DUT 负责公开读字的捕获和位宽适配，源目标和控制器负责有效、归属与消费。"
    precondition: "沿前已知 ID 命中一路，子读字已稳定且两路数据可区分，当前入口活动。可在同沿切路或改变全选。"
    observation: "同时记录沿前子读字和沿后两路命令字段、mbist_outdata。路 0 使用非零高位，路 1 同时比较低 137 位和 [147:137] 的高零。"
    timing: "上升沿捕获沿前选中快照，沿后才看到新选择的命令输出和已捕获读字。"
    source: "inputs/rtl/L2Slice_3.sv#L139-L144"
    basis: inferred
    next_action: "后续比较双向切路及全选下单一路数据来源，按 OPEN-RETURN-01 取得独立返回有效和消费者采样合同。"
  - id: L2S3-RETURN-EMPTY
    statement: "沿前已知 ID 未命中两路时，当前入口活动使 DUT 采样全零。该沿可建立新的单路选择或全选传播。"
    responsibility: "DUT 负责无 ID 命中时的结构输出，产品意义及有效性由目标和控制器合同确定。"
    precondition: "先建立沿前空选或已存域外全选，驱动可区分的非零子读字，再施加活动沿。空请求窗口可用未命中请求且双路 ACK=0 建立。"
    observation: "比较沿前命令历史、两子读字与沿后 148 位 mbist_outdata 全零，并同时观察沿后新命令传播。"
    timing: "空选择只按活动沿前的 ID 判断。复位后的首次活动沿也可采零，下一个活动沿可使用本次更新的 ID。"
    source: "inputs/rtl/L2Slice_3.sv#L102-L110"
    basis: inferred
    next_action: "后续以沿前命中并捕获非零字做对照，按 OPEN-RETURN-01 明确零读字的可消费条件。"
  - id: L2S3-RETURN-HOLD
    statement: "DUT 在非活动沿保持已建立的上游读字，两沿间子读字变化也保持该输出。"
    responsibility: "DUT 维护读回寄存器，消费者决定历史读字是否仍有效。"
    precondition: "先用活动上升沿捕获一份已知读字。使入口不活动，并在沿间改变一个或两个子读字。"
    observation: "比较沿前、沿间及沿后的 mbist_outdata 与已建立的读字样本，包含子 ACK 变化的对照。"
    timing: "仅活动上升沿可覆盖读字。非活动上升沿以及沿间反馈变化保持原值。"
    source: "inputs/rtl/L2Slice_3.sv#L139-L144"
    basis: inferred
    next_action: "后续同向量分别比较活动与非活动条件，并核对 ACK 和读字各自的证据时点。"
  - id: L2S3-RESET-CMD
    statement: "高有效复位异步清除 DUT 的请求、ID、全选、读写资格和四个载荷字段。复位保持期间压住命令采样。"
    responsibility: "DUT 负责本地命令清除，平台及上下游负责复位协作与事务处置。"
    precondition: "建立非零命令和请求，可令子 ACK=1。在两上升沿之间断言复位。"
    observation: "复位后两路 req、array、all、readen、writeen、be、addr、addr_rd、indata 全零，mbist_ack 为零。"
    timing: "断言后、下一上升沿前即观察清除。复位高时命令持续清零，沿间释放后到下一非复位上升沿才重新采样。"
    source: "inputs/rtl/L2Slice_3.sv#L111-L138"
    basis: inferred
    next_action: "后续用已知非零命令和高子 ACK 复核异步清除，按 OPEN-RESET-01 获取平台释放、取消与恢复合同。"
  - id: L2S3-RESET-RETURN
    statement: "读回寄存器没有直接复位赋值。异步复位断言保持已知读字，复位稳定清空沿前 ID 后仍由入口活动决定后续时钟沿采全零或保持旧字。"
    responsibility: "DUT 负责本地读回规则，跨边界首笔有效返回由平台、两目标及上游合同确定。"
    precondition: "先捕获已知非零字，在两上升沿间断言复位并等待命令清除。随后分别提供入口活动和不活动的复位保持沿。"
    observation: "比较复位断言前和下个沿前的 mbist_outdata，并在两种复位期间的上升沿后比较保持旧字或全零。冷启动未建立样本时不预设零字。"
    timing: "读字不随复位边沿直接更新。复位持高且选择已清时，活动上升沿采零，非活动上升沿保持。"
    source: "inputs/rtl/L2Slice_3.sv#L139-L144"
    basis: inferred
    next_action: "后续分开采样断言、复位保持时钟沿和释放后首次活动沿，按 OPEN-RESET-01 确认首笔有效返回。"
  - id: L2S3-RESET-INIT
    statement: "在登记 RTL2Spec 预处理视图中，初始化块仅在起始 reset 为高时清九个命令寄存器，没有为读字赋值。随机化分支未激活。"
    responsibility: "DUT 的生成分支负责该初始化行为。构建方负责确认实际编译分支，平台负责上电复位合同。"
    precondition: "与输入指纹匹配的捕获预处理视图。实际构建对照须另核初始化宏、仿真初态及 reset 的时间零可控性。"
    observation: "对照原始与预处理文本中的初始化宏、触发条件和完整赋值清单。冷启动的读字在建立有效历史之前无可断言的值。"
    timing: "初始化块与运行期异步复位分别审阅。执行检查若可控，需观察初始化稳定后、首个上升沿前。"
    source: "inputs/rtl2spec/evidence/L2Slice_3.preprocessed.sv"
    basis: inferred
    next_action: "按 OPEN-EXEC-01 核对实际构建预处理和环境初态。向平台获取起始复位保证，并按 OPEN-RESET-01 复核适用边界。"
  - id: OPEN-CTRL-01
    statement: "生产可达命令、入口合法域、字段保持与协议接受时点待确认。"
    responsibility: "上游控制器与集成负责人主责，目标接口负责人补 ID、地址及字段消费含义。"
    precondition: "针对 public-292ba8ef6 / DefaultConfig 的真实生产接线，或明确另行登记的启用 MBIST 配置。"
    observation: "当前入口可观察驱动与派生子路输出，入口没有 ready。需要生产发射、配置许可、绑定及目标字段接收证据。"
    timing: "叶级三个采样条件已知，协议认可的发射及入口接受时点、保持区间和重发义务仍待确认。"
    source: "inputs/rtl2spec/L2Slice_3_design_document_zh.md#L305"
    basis: open
    next_action: "取得与配置匹配的控制器协议和生产绑定，列出合法 ID、地址单位及范围、读写和全选组合、保持和接受事件。作为启动输入重核后方可定级。"
  - id: OPEN-ACK-01
    statement: "各路合法 ACK 的来源、目标实际接受、提交、阵列完成及活性义务待确认。"
    responsibility: "Directory_3、DataStorage_3 与控制器接口负责人承接目标侧证据和上游解释。"
    precondition: "分别考虑实际送达的单路和双路命令，及目标尚无反馈的合法历史。"
    observation: "叶端只能观察命令呈现、两个子 ACK 和组合 mbist_ack。旁证关联子 ACK 与子目标采样 reqReg，缺目标接受、提交和阵列操作的独立观测。"
    timing: "组合传播时点可知，协议确认、提交、阵列完成的事件关系及最迟应答时间未定。"
    source: "inputs/rtl2spec/L2Slice_3_design_document_zh.md#L306"
    basis: open
    next_action: "提交适用的目标协议和实现连接，提供请求至真实接受、提交及阵列操作的对齐观测，并明确全选应答与活性义务。"
  - id: OPEN-RETURN-01
    statement: "读回有效时点、请求归属、返回位语义及控制器消费待确认。"
    responsibility: "Directory_3、DataStorage_3 负责返回定义，上游控制器承接消费。"
    precondition: "真实目标读操作及可区分的连续或跨路命令。"
    observation: "叶端可取上游读字、子读字和 ACK，没有读回 valid、标签、消费者 ready 或消费事件。需要可独立识别同一读操作的目标及消费观察。"
    timing: "沿前 ID 决定物理采样来源，产品响应有效、关联和消费者采样时点仍待确认。"
    source: "inputs/rtl2spec/L2Slice_3_design_document_zh.md#L307"
    basis: open
    next_action: "取得两路返回有效及归属合同，补目标数据与控制器采样对齐的证据，确认消费者所需高位与有效周期。"
  - id: OPEN-RESET-01
    statement: "平台复位释放、在途请求的取消或排空或重试及第一笔有效返回待确认。"
    responsibility: "平台、控制器和两个目标负责人承接跨边界复位与恢复。"
    precondition: "存在在途请求且发生平台复位，包含恢复后第一笔命令和反馈。"
    observation: "叶端可观察命令清除、ACK 与读字。需补上下游真实在途、取消或重试、阵列操作终态和首个有效消费观察。"
    timing: "叶级复位断言和读回时点已知，平台释放窗口、在途处理顺序与首笔有效完成时点待确认。"
    source: "inputs/rtl2spec/L2Slice_3_design_document_zh.md#L308"
    basis: open
    next_action: "提交适用平台复位时序与上下游恢复合同，补在途命令和首笔有效读回的对齐证据。"
  - id: OPEN-EXEC-01
    statement: "本基线设施、构建、冒烟、功能比较、运行归因与覆盖仍需后续执行证据。已验收输入中的综合、断言编译与形式化状态为 Unrun。"
    responsibility: "验证方在已授权的后续阶段取得当前基线证据。"
    precondition: "依赖已登记的项目、原始 RTL、构建配方及后续要求与场景绑定。"
    observation: "以当前原生构建身份、已签名 run、精确 nodeid、实际种子、比较日志、波形及计数支撑对应结论。"
    timing: "在相关设施接入和正式执行后逐项检查当前证据，覆盖与退出目标沿用本规格约定。"
    source: "inputs/rtl2spec/L2Slice_3_design_document_zh.md#L309"
    basis: open
    next_action: "后续接通真实 DUT、独立 expected、checker 与覆盖，按阶段执行并保留实际结果、正反对照及未证明范围。"
checkpoints:
  - id: C-L2S3-REQ-BROADCAST
    requirement: L2S3-REQ-BROADCAST
    stimulus: "reset=0，在空选和已选两种历史分别沿间切换 mbist_req 0→1→0。置位时送域外 ID、all=0，撤销时使一个子 ACK 保持高。另交叉全选且 req=0、读写资格=00。"
    observation: "每次沿间改动后、上升沿前、沿后稳定时同时读取两路 1 位 req 和 mbist_ack。"
    comparison: "两路 req 在相邻上升沿之间等于前一请求样本，每个非复位上升沿后各自等于该沿前的 mbist_req。撤销后即使子 ACK 高，mbist_ack 仍为 0。两种历史均完成置位与撤销比较后结清本地窗口。"
  - id: C-L2S3-SEL-HIT
    requirement: L2S3-SEL-HIT
    stimulus: "reset=0、all=0、req=1。覆盖 0x47–0x58 两个固定比较域的各编码，包含 0x50→0x51 及逆向切换。构造非零、可区分的两地址和读写资格，沿间另换 ID。以 0x46/0x59 接相同历史做邻接反查。"
    observation: "沿间及沿后稳定时逐路读取 array[6:0]、all、req、readen、writeen、addr、addr_rd。"
    comparison: "按比较域表逐编码检查沿后仅命中路输出 ID、已采样资格与该路位宽的两地址。另一侧的阵列和资格及地址为零，两路 all=0 且 req=1。沿间仍用旧 ID。域外对照按 SEL-EMPTY 或 SEL-HOLD 的前态比较。"
  - id: C-L2S3-SEL-ALL
    requirement: L2S3-SEL-ALL
    stimulus: "reset=0，依次以命中、域外 ID 开启全选，各扰动 req=0/1。用相同命中 ID、req=0、all=0 对照非活动保持。最后以单选活动样本清除全选。"
    observation: "上升沿前和稳定后，逐路读取 array[6:0]、all、req、readen、writeen 及两种地址，分别确认沿间无直通。"
    comparison: "全选沿之后两路各等于同一采样 ID，all=1，读写与地址按实际样本适配，req 各取采样位。对照非活动样本不撤旧全选，最后活动单选把两路 all 清零并恢复单路门控。"
  - id: C-L2S3-SEL-EMPTY
    requirement: L2S3-SEL-EMPTY
    stimulus: "用复位清九个命令字段，沿间释放，驱动 0x46、0x59、0x00 或 0x7F，all=0、req=1，给非零地址、掩码、写字和读写资格。"
    observation: "确认复位后的端口前态。未命中沿后，同时观察两子路 req、array[6:0]、all、readen、writeen、各宽度两地址、be 与 indata。"
    comparison: "比较两路 req=1 而选择、全选、资格及地址全零。经过清零且未写载荷的此历史还应保留零 be 与 indata。相同输入用于已选对照。若为返回空选对照，另记录该窗口内两子 ACK 和上游 ACK 均为零。"
  - id: C-L2S3-SEL-HOLD
    requirement: L2S3-SEL-HOLD
    stimulus: "分别建立路 0、路 1 与全选旧历史，保留非零资格和可识别载荷。给与空选对照相同的各域外 ID，req=1、all=0，再给命中但 req=0、all=0 的向量，二者均改变读写与载荷输入。"
    observation: "记录历史建立后的两路 array、all、readen、writeen、addr、addr_rd 和 req，比较各非活动沿前后稳定样本。"
    comparison: "已存 ID、全选、资格和两地址对外位型逐字段保持，各路 req 各等于当前沿前请求位。空选历史用同一个域外向量核对无传播，以识别未命中清除或误用当前输入。"
  - id: C-L2S3-OP-SAMPLE
    requirement: L2S3-OP-SAMPLE
    stimulus: "建立非零旧操作，reset=0，施加活动 00、01、10、11 与非活动变化。活动 00 使用另一命中路并改变入口地址；11 和无请求全选属于叶级结构向量。"
    observation: "沿前记录 mbist_readen 与 mbist_writeen。沿后逐路比较 readen/writeen 各 1 位，加 array、两地址作为传播和保持佐证。"
    comparison: "两资格按各自输入位采样并独立门控。活动 00 使资格均零，新选路地址仍按旧载荷呈现。非活动沿及沿间的变化保持旧资格。对照读写互换、错误的读写相与及误清旧地址。"
  - id: C-L2S3-PAY-SAMPLE
    requirement: L2S3-PAY-SAMPLE
    stimulus: "每个只读、只写和同高的活动沿使用相互可区分的 be[7:0]、addr[12:0]、indata[147:0]、addr_rd[12:0]。用全选同时观察两路，包含 all=1、req=0 且读写任一为高的明确采样对照。配单选及 ACK=00 继续覆盖旧样本。"
    observation: "取沿前四字段输入快照。沿后读取两路 be、indata 和两地址，记录 array/读写资格和两个子 ACK。"
    comparison: "同一个合资格活动沿后，四个字段都取该沿新值，按两路位宽逐项比较。全选无请求时四字段同样更新，两个子 req 保持为 0。只读也更新写字、掩码与写地址，只写也更新读地址，未开路的地址为零且其 be/indata 仍更新。完成上述观察后结清叶级样本。"
  - id: C-L2S3-PAY-HOLD
    requirement: L2S3-PAY-HOLD
    stimulus: "先采样具有非零且各字段可区分的载荷 A。以不同 B 先发活动 00 并切换路，再发非活动但读写高的向量。最后施加合资格活动命令作为更新对照。"
    observation: "比较沿间和每个沿后两路 be、indata、addr、addr_rd，记录新旧传播资格与读写位。"
    comparison: "两种保持条件下，逐路 be、indata 等于 A 的对应适配。活动 00 允许新选路的两个地址呈现 A，未开路两个地址为零。仅更新对照可呈现 B。"
  - id: C-L2S3-PAY-WIDTH-0
    requirement: L2S3-PAY-WIDTH-0
    stimulus: "通过双路全选采样不同的写地址与读地址，覆盖各自 0x000、0x3ff、0x400、0x1fff 及等低位不同高位的对照，分别翻转高三位。用非零全宽掩码、数据，再以另一单选路保留历史。"
    observation: "在沿后读取路 0 的 addr/addr_rd 各 10 位、be 8 位、indata 148 位，同时读取路 1 的两个 13 位地址确认高位样本曾到达。"
    comparison: "路 0 逐地址只比较 [9:0]，不投影成 13 位全地址。同低位的高位变化只应在路 1 显现。路 0 失去传播后的地址为零，be/indata 仍逐字段等于原全宽样本。高位用途由 OPEN-CTRL-01 承接。"
  - id: C-L2S3-PAY-WIDTH-1
    requirement: L2S3-PAY-WIDTH-1
    stimulus: "保持可观察传播，分别翻转地址位 10–12、掩码位 0 和 7:1 的位以及写字位 136、137、147。以全选并行全宽对照，再以活动 00 转为仅路 0。"
    observation: "沿后观察路 1 两个 13 位地址、1 位 be 和 137 位 indata，同拍取路 0 的 8 位 be、148 位 indata。"
    comparison: "路 1 两地址逐位比较全 13 位，失去传播时为零。be 只取位 0，indata 只取 [136:0]，持续呈现。分别验证可见位变化与裁去位无影响。高位真实消费与提交待 OPEN-CTRL-01 和 OPEN-ACK-01。"
  - id: C-L2S3-ACK-LIVE
    requirement: L2S3-ACK-LIVE
    stimulus: "分别建立空选、路 0 单选、路 1 单选和全选。每种历史先确认请求样本 1，在沿间独立施加 (ACK0, ACK1)=00、01、10、11 并撤回。以 req=0、all=0 的非活动沿撤销请求，保留相同选择历史并重复四种 ACK。等待对照先在所选路证实 req=1 及至少一个读写资格高，随后保持两子 ACK 为 0 一拍及多拍，分别保留旧命令或送可辨认的合资格新命令。另保持单个子 ACK 高，比较撤销请求前后的相位。"
    observation: "按相位同拍采两子 ACK 输入、两路 req 和上游 mbist_ack 各 1 位，沿间记录 ACK 独立变化。等待窗口另取所选路资格与新旧载荷。"
    comparison: "请求样本为 1 时任一路实时 ACK 即产生 1，未选路单独反馈、空选反馈及全选单路反馈都须比较。请求样本为 0 时对每种历史的四种 ACK 均比较上游为 0。撤回两子 ACK 后组合稳定即回落，req 撤销须等采样沿。等待中逐拍确认两子 ACK=00、两子 req=1、上游 ACK=0，并比较分别保持或更新的命令字段。完成预定有限窗口即可完成本地比较，接受、活性及阵列提交仍 OPEN。"
  - id: C-L2S3-RETURN-PHASE
    requirement: L2S3-RETURN-PHASE
    stimulus: "建立路 0 及路 1 旧选路，在各路分别测试同路连续采样，再双向切换。沿前让两子返回不同且路 0 高 11 位非零，路 1 翻转位 136。固定沿前命中路，分别改变已存全选、当前全选、请求、读写位及两子 ACK，包含当前全选且 req=0 和 ACK、读写位均为 0 的活动对照。"
    observation: "上升沿前记录已存选择的公开证据与子 outdata 148/137 位。沿后同拍采新命令传播和 mbist_outdata[147:0]。"
    comparison: "沿前路 0 命中时比较完整 148 位。沿前路 1 命中时分别比较低 137 位与高 [147:137] 的零。捕获随旧 ID，沿后命令随新样本。已存全选时也只取命中 ID 的一路。在可控样本中排除按新 ID、按全选混合、按 ACK 或资格过滤。"
  - id: C-L2S3-RETURN-EMPTY
    requirement: L2S3-RETURN-EMPTY
    stimulus: "复位释放后先以未命中 req=1、all=0 建立空选等待，双方 ACK 为 00。分别重建空选前态，再以 req=1 的命中或 req=1 的域外全选触发活动沿。保持两子 ACK=00，子读字均非零且互异。另以已存域外全选构造两路均开但 ID 不命中，及沿前命中非零对照。"
    observation: "先确认空选请求史的两路 req=1、门控字段为零、上游 ACK=0。保存活动沿前的两子读字，沿后记录新传播、两子 req、两子 ACK、上游 ACK 与上游 148 位读字。"
    comparison: "沿前 ID 未命中时整字为零，即使沿后一路或双路打开。沿前已存域外全选且再满足当前活动条件仍取零。已命中对照取可区分非零字。须同时满足前态、活动沿、沿后上游 ACK=0 及读字比较才完成空选等待窗口。"
  - id: C-L2S3-RETURN-HOLD
    requirement: L2S3-RETURN-HOLD
    stimulus: "先用活动沿获得已知非零字。沿间改变双方数据和至少一路 ACK，再送未命中或无请求且未全选的非活动沿。随后活动采入新字，保持可区分子返回。"
    observation: "在沿间变化前后与非活动沿后取 mbist_outdata 的完整 148 位，同拍留两子读字、当前入口活动条件及 ACK 快照。"
    comparison: "每个沿间及非活动样本仍等于历史字。活动对照才更新到适配后的沿前子数据。ACK 变化单独评价，不作为返回的完成事件。"
  - id: C-L2S3-RESET-CMD
    requirement: L2S3-RESET-CMD
    stimulus: "先采全选且 req=1 的命令，使两路全部需清除的字段具有非零位，包括各路适配后的掩码、写字和两个地址。置一路或两路子 ACK 为高。保持可识别的活动命令输入，在时钟低相位的两上升沿之间断言 reset，跨持高上升沿，沿间释放，再推进首个非复位上升沿。"
    observation: "断言前、断言稳定且下个沿前、持高沿后、释放沿间和首个非复位沿后，读取两路 req、array、all、readen、writeen、be、addr、addr_rd、indata 及上游 ACK。各字段按端口表宽度采样。"
    comparison: "断言后及持高沿后每个命令字段均零，上游 ACK=0。释放沿间仍保持零，下一上升沿才重新采样新命令并按子 ACK 等反馈比较。前态和恢复对照须有非零位，区分同步清除、漏清、释放直通。"
  - id: C-L2S3-RESET-RETURN
    requirement: L2S3-RESET-RETURN
    stimulus: "每次从可辨认的非零读字历史开始，在时钟低相位断言 reset 并等待命令清除。复位持高的上升沿分别给非活动、全选无请求、命中请求且未全选三种输入，并保持子读字非零。沿间释放后以命中命令建立选择，再在第二个活动沿捕获非零子字。"
    observation: "取复位前、断言后但上升沿前、复位持高上升沿后、释放后第一及下一活动沿的 148 位上游读字及对应子返回和选路证据。"
    comparison: "复位断言本身保留历史字。复位稳定且沿前 ID 已清时，非活动沿保持，活动沿取全零。释放后首个活动沿旧 ID 仍空，第二个活动沿用已建立的旧 ID 取子字。冷启动缺历史时不比较初始读字。"
  - id: C-L2S3-RESET-INIT
    requirement: L2S3-RESET-INIT
    stimulus: "核对已盘点原始 RTL 和 E-RTL-INIT 捕获视图。对实际构建拟补审编译宏、初态及时间零 reset 控制，区分持高与为低两条件。"
    observation: "定位初始化块及其 reset 守卫、九个命令赋值、可选随机化和读字寄存器的写入。实际构建若可控，再采初始化后、首个时钟沿前的公开信号。"
    comparison: "当前静态检查仅比较捕获分支，reset 高时九项命令寄存器有零赋值而读字无赋值，随机化不活跃。实际构建的初始化能力和平台承诺需对应证据，缺时间零观察则保持范围边界。"
  - id: C-L2S3-OPEN-CTRL-01
    requirement: OPEN-CTRL-01
    stimulus: "控制器负责人先交付适用配置的生产接线、合法 ID/地址单位及范围、读写/全选许可与稳定区间，再按规则发命令。"
    observation: "绑定配置下的实际发射和入口接受事件，记录上游九字段与目标接收的地址、掩码及数据语义位。"
    comparison: "待独立合同逐命令比较发射、合法域、保持与接受。没有已登记的匹配合同和生产可达证据，当前不能完成。"
  - id: C-L2S3-OPEN-ACK-01
    requirement: OPEN-ACK-01
    stimulus: "取得两目标及控制器 ACK/完成合同后，对单路、全选及合法等待施加真实目标操作。"
    observation: "同事务的目标接受、提交、阵列读写、各子 ACK 及控制器解释事件。"
    comparison: "按独立合同对齐必需目标的接受至完成、ACK 含义与期限，核对每个目标终态。叶端反馈不足以关闭。"
  - id: C-L2S3-OPEN-RETURN-01
    requirement: OPEN-RETURN-01
    stimulus: "独立合同确认后发可区分的目标读，覆盖同路连续与双向切路。"
    observation: "记录目标有效事件、身份、返回位宽与字，并与控制器实际采样和消费对齐。"
    comparison: "以独立响应归属与有效时序逐笔比较数据、上游需要的位与唯一消费。缺产品 oracle 或内部消费观测时不能闭合。"
  - id: C-L2S3-OPEN-RESET-01
    requirement: OPEN-RESET-01
    stimulus: "按平台合同在真实目标在途时复位，控制释放窗口并给恢复首笔命令。"
    observation: "对齐平台复位、生产者发射、每个在途身份的取消/排空/重试、阵列副作用和首笔有效消费。"
    comparison: "按独立复位规则逐事务确认终态及不得出现的副作用。叶端清零或保留读字仅完成本地检查。"
  - id: C-L2S3-OPEN-EXEC-01
    requirement: OPEN-EXEC-01
    stimulus: "后续按登记配方与授权场景实施真实 DUT、比较器和正反控制并执行。"
    observation: "归档基线、构建身份、签名 run、精确节点、种子、比较、覆盖、异常与波形。综合、断言编译和形式化单列执行状态。"
    comparison: "逐项核对原验收要求及证据，保留实际终态与未执行范围，缺任何必需证据则维持相应未完成结论。"
```

## 检查协议与完成条件

检查点是待实施设计。入口与子读数据使用上升沿前已稳定的已知二值快照，沿后于寄存器及组合输出稳定时比较。沿间扰动使用单独时间窗口，复位断言和释放避开时钟竞态。逐拍监视同时采集相关输入和两路输出，保持相位、沿号、端口名、期望和实际值可回查。位宽按端口表校验。计划窗口内每个规定的前态、触发和正反对照都应实际到达并逐项比较，遗漏或读不到时保留未完成。记录额外的非预期输出和首次差异，测试时间上限只限定叶级观察窗口。

结构比较使用由捕获证据整理的固定路由表、明确驱动历史和可辨认的字段向量，期待样本不得从被比较的 DUT 输出回填。使用未选路过滤、同沿取新路、资格误耦合、裁剪边界偏移或同步清除等错误对照验证检查区分力。产品独立 oracle 及所需消费者观测分别由各 OPEN 负责人提供。未落实独立来源前，叶级结构结果仅支持当前捕获一致性。没有 ready、事务标签和显式完成信号的地方，以已定义的端口观察窗口结清本地比较，保留协议与事务完成义务。

## 来源与规格复核

逐项对照盘点中两份 RTL2Spec 文档、原始 RTL、端口 CSV 和语义复核。原设计文档的 P、FC、CK、COV、CASE 与本站检查点的关系见逐行映射。35 项公开端口保留各自方向、位宽与采样相位。叶级功能保留 inferred，独立合同及执行义务维持 5 项 OPEN。逐行映射 (归档路径：`../verification/l2_slice3_pipeline-line-map.md`) · 端口 CSV (归档路径：`../../../../inputs/rtl2spec/evidence/ports.csv`) · 语义复核 (归档路径：`../../../../inputs/rtl2spec/semantic_review.json`)

| 来源问题 | 本次落点 |
| --- | --- |
| 选择比较域、未命中及保持的不同前态 | 明确 7 位端点 `0x00` 和 `0x7F`，与相邻未命中 `0x46`、`0x59` 一起交叉空选和已选历史。 |
| 载荷与已存选择可独立变化 | 明确全选无请求仍能更新合资格载荷、活动 00 的资格归零和旧地址换路、两路不门控写载荷的适配。 |
| 请求、子 ACK 与上游 ACK 的关系 | 四种选择历史均交叉请求样本 0/1 与四种子 ACK，单独比较撤销和已建立所选资格的有限等待。真实接受和完成仍待目标及控制器证据。 |
| 返回源、空选历史与等待组合 | 补充同路连续采样、双向切路、空选窗口两端的 ACK 与 148 位零字比较。返回归属、有效位与消费仍待合同。 |
| 复位观测和初始化边界 | 复位前建立可见非零命令与读字。区分断言无时钟、持高跨沿与释放后的采样，持高时交叉两种活动原因和非活动。另登记捕获初始化分支，后续核对运行构建与平台合同。 |
| 质量复核的静态证据范围 | 保留 `SPEC_ARTIFACT_INVALID` 涉及活动式和 `arrayReg` 条件赋值的两处限制。相应人工复核支持当前候选，执行状态按原文为 Unrun。 |





## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### L2Slice_3 — Design spec

状态：`public-292ba8ef6 / DefaultConfig` 的 RTL2Spec 已由 Master 验收；
[验证规格](../verification/l2_slice3_pipeline.md)记录回执与未证明范围。

#### 职责与上下游

本切点转发 L2Cache 路 4 的双路 MBIST 命令、ACK 和返回数据，
不承担阵列读写、目标提交或控制器消费。当前版结构旁证定位于
`CoupledL2.sv:5275–5285,6337–6347` 和 `Slice_3.sv:10593–10628`；
子路 0 接 Directory，子路 1 接 DataStorage。

#### 接口、配置与合法输入

`L2Slice_3.sv` SHA-256
`7369067edd8a0238229a9e0c9ee34396218fc71099db0f798ce91c1569fa0fb1`。
三侧阵列字段均为 7 位；路 0 比较 `0x47–0x50`，路 1 比较
`0x51–0x58`。公开上升沿和高有效复位用于采样与清命令。
端口没有 ready、flush、返回 valid 或消费反馈。域外和全选能在
叶端驱动，但不因此认定生产命令合法。

#### 行为要求、时序与并发

| ID | 叶级可观察行为 |
|---|---|
| `P-SELECT` | all 或 req 且命中时采样选择与读写资格，非活动保持。all 开放两路传播，读回仍用沿前 ID。 |
| `P-PAYLOAD` | 活动且至少一项读写有效时成组采样地址、掩码和写字；两路分别为 10/8/148 和 13/1/137 位。地址按传播资格门控，掩码和数据常显。 |
| `P-ACK` | 两路请求同为采样 req，父 ACK 为采样 req 与实时子 ACK 或值的交。既不等待两路 ACK，也不按选路过滤。 |
| `P-RETURN` | 活动沿按沿前 ID 采样读字，空选写零，路 1 补 11 位零；非活动沿保持。ACK 与返回存储独立。 |
| `P-RESET` | 异步清请求、选择和命令载荷，不直接清返回字；沿前选择清空后，复位中的活动沿采零，非活动沿保持。 |

#### 依据与待确认问题

`CoupledL2.sv:6353–6376` 的九个上游命令输入在当前生产配置绑零。
`L2Directory_3.sv:236,290` 和 `L2DataStorage_3.sv:205,267` 的
ACK 源于 reqReg，不证明阵列操作完成。以上为当前结构旁证；
合法命令域、返回消费和系统复位仍需独立依据。

#### 切分与硬件绑定（2026-11-16）

逻辑身份：`mbist/l2_slice3_pipeline`；生成 top：`L2Slice_3`。

源码位置：`utility/src/main/scala/utility/mbist/MbistPipeline.scala:164`。

实例样本：`XSTop.core_with_l2.l2top.inner_l2cache.slices_3.mbistPl`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
