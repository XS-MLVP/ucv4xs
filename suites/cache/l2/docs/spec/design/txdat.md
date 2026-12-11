# TXDAT 设计合同

## 当前接入（2026-12-06）

本 DUT 为 `l2/txdat`，top `TXDAT`，采用 `public-292ba8ef6 / DefaultConfig`。UCAgent task82 的已验收规格、场景及六职责实现接入现有 `testbenches/txdat/`，通过仓库受管构建重新生成原生包。任务交付状态、原签名、仓库新运行和逐构建覆盖处置以[来源与验收索引](../../../manifest/txdat-ucagent-v2.json)为准。

原任务正文的 `inputs/`、`ut_project/`、`tests/` 和阶段性的“未运行”描述保留原时间与路径含义。当前测试位于 `testbenches/txdat/tests/`；事务、模型与 checker 归各自职责根，环境负责驱动、采样和时钟。工程唯一 conftest 注册带 `txdat_` 前缀的 fixture，功能用例只使用事务入口及只读证据接口，纯设施自检保留 selftest 分类。原端口表按原 SHA-256 并入统一[来源与验收索引](../../../manifest/txdat-ucagent-v2.json)的 `port_contract`，不再依赖旧工作区绝对路径或额外任务文件。

`Offer.local` 的 width-valid opcode 对照只验证推断的叶级端口关系，不等于批准 CHI 生产编码。五项独立 OPEN、两项 unconfirmed 静态候选、生产者/消费者和系统签核边界保持原结论。原始 full 与仓库新 build 分别记录，不把旧覆盖计数搬到新工具分母。

## UCAgent 接受正文


# TXDAT 设计规格与验证范围

## 本轮对象与构建输入

本轮对象为 XiangShan `dut:l2/txdat`，模块 ID `M-6b6702798ad2`，ToffeeUT DUT 键和 testbench 为 `txdat`，实际 RTL top 为 `TXDAT`。`inputs/context/assignment.md` 和 `inputs/context/baseline.json` 指定 `public-292ba8ef6 / DefaultConfig`，commit `292ba8ef6aa8095595a480d08030cbfbd1947259`。接受的 RTL2Spec 记录把所供 RTL 的本地捕获配置标为 `Generic`，生成状态为 `provided`，捕获工具为 pyslang 9.1.0。实际顶层 SV 文件头为 CIRCT `firtool-1.149.0`。这里的 `DefaultConfig` 指交付来源，`Generic` 指本地文档捕获配置。本轮直接使用提供的五文件快照，上游重生成和父层绑定待 `OPEN-BIND-01` 核实。

`.ucagent/runtime_config.json` 的 `launch_context` 记录显式加载的 `ucagent-ut.yaml` 和 `toffee-ut:ut` 工作流。运行快照与工作区 YAML 一致：`OUT=ut_project`，提供资料模式 `provided`，`ut_dut_package=null`，参考模型启用、Mock 关闭、原生覆盖及批次预检启用。配置 seed 为 1，worker 为 1，测试预算为 1800 秒。已登记原生构建配方指定 top `TXDAT`、`jobs=2`、`timing=false`、`build_timeout=1800` 秒，外部宏与 include 目录列表均为空，无参数覆盖。后续构建回执记录实际工具版本、输入和生成包身份。

| 角色 | 本轮工作区路径 | 当前闭包中的连接 | 物理行数 |
|---|---|---|---:|
| `source_file` | `inputs/rtl/TXDAT.sv` | 顶层 `TXDAT`，实例化 `queue`、`queueData0`、`queueData1` | 532 |
| `filelist[0]` | `inputs/rtl/Queue16_DSBeat.sv` | 两个数据队列共用此模块，每个内含 `ram_16x256` | 116 |
| `filelist[1]` | `inputs/rtl/Queue16_TaskBundle.sv` | 任务队列，内含 `ram_16x67` | 248 |
| `filelist[2]` | `inputs/rtl/ram_16x256.sv` | 两个 16×256 数据 RAM 实例 | 92 |
| `filelist[3]` | `inputs/rtl/ram_16x67.sv` | 一个 16×67 任务 RAM 实例 | 92 |

`UTProject(inspect)` 与 `ut_project/results/input_inventory.json` 的 DUT、资料、测试入口及五份 RTL 路径和 SHA-256 一致。闭包与登记配方一致，五个 SV 中未见 `include` 指令，共 1,080 个物理行。该数量是输入盘点，覆盖分母取当前原生构建的有效计数器。基线 JSON 的 `closure_cache_key` 为 `58b7b431e3c9a995c5556604258b0747ccea605ea6bf939f284371bf9af48866`，其 `closure_source_receipt` 是交付记录中的上游绝对路径，本轮实查证据为工作区内文件及其摘要。RTL2Spec 中 `inputs/TXDAT/` 和 `output/evidence/` 是其捕获路径，引用实际 SV 时按盘点映射到 `inputs/rtl/`。

## 工程登记与 pytest 入口

| 来源 | 实际入口与状态 |
|---|---|
| 本轮独立 ToffeeUT | `UTProject(inspect)` 返回 `project=ut_project`、`bench=.`。`UTProject(scaffold)` 返回 `package=workspace.ut_project`、`adopted=false`，在原有盘点回执旁初始化 `dut/`、`env/`、`tests/`、规格骨架、问题模板、`workspace.json`、`pytest.ini` 和 `toffee.toml`。盘点回执 SHA-256 在初始化前后均为 `58bbf713f972d50c5fa0d051b5f608908fe577632350175ecd36f836c2c85527`。 |
| 本轮登记与 pytest | `ut_project/workspace.json` 为 schema 2，登记根 fixture `ut_project/conftest.py`、环境 `ut_project/env/__init__.py`、用例 `ut_project/tests`、设计 `ut_project/docs/spec/design/txdat.md` 和验证规格 `ut_project/docs/spec/verification/txdat.md`。`ut_project/pytest.ini` 配置 `testpaths = tests` 和 `scenario`、`selftest` 标记。`ut_project/toffee.toml` 设置 `dut_package = "dut"`。本阶段的 fixture、环境实现、native 包及 DUT 用例尚未建立，后续由对应阶段接通同一登记。 |
| 根 ucv4xs 工程 | 根 `workspace.json` 登记同名模块、`testbenches/txdat/env.py`、`testbenches/txdat/tests` 和根 `docs/spec`。根 `pytest.ini` 选择 `testbenches`，根 `conftest.py` 注册 `ucv.pytest_selftest`，`dut_fixture` 直接 `pytest.fail`。根 `ucv.json` 登记 `TXDAT` 与 `TxdatDut`，实际本轮 native 类及导出由后续构建确认。根 smoke `testbenches/txdat/tests/test_txdat_smoke.py::test_smoke` 直接 `pytest.fail`，根环境构造函数抛出 `NotImplementedError`，均是源码中的显式占位。 |
| 根绑定来源差异 | 根 `workspace.json` 的 `binding.observed_baseline=public-e716c7658`、`verification_state=scaffold`，记录了 `XSTop.core_with_l2.l2top.inner_l2cache.slices_0.txdat`、`Slice`、`Slice_1`、`Slice_2`、`Slice_3` 及 Scala 声明位置。相同模块 ID、top 和名称只支持对象对账，旧层次、Excel 状态和历史 PASS 均无本轮核验信用。根设计正文与已提供 RTL2Spec 设计原件的 SHA-256 相同，当前维护入口取工具返回的 `ut_project/docs/spec/design/txdat.md`。 |

根工程、输入及已有回执均保留在原路径。本阶段仅完成资料、路径和配置核对。`UTProject(runs)` 返回 `full_run=null`、`comparison_run=null`、`latest_attempt=null`、`delta_count=0`。当前构建、DUT smoke、功能、覆盖及真实失败归因为未执行状态。

## 依据与预期的适用范围

- `UTProject(inspect)` 登记的两份规格输入为 `inputs/rtl2spec/TXDAT_design_document_zh.md` 和 `inputs/rtl2spec/TXDAT_document_quality_review.md`。设计原件的 P-* 条款和附录是本轮本地设计依据。质量报告的「源码复核发现」和「OPEN 与限制」用于核对条款来源和观察限制。两份资料和顶层 RTL 的 SHA-256 与 `inputs/rtl2spec/validation.json` 一致，另附的 `inputs/rtl2spec/semantic_review.json` 摘要也与回执一致。
- `INPUT-PROVENANCE.md` 记录了 `task-000040` 的接受与签名出处。`validation.json` 记录 `generic-design-document`、插件 0.7.0、模板 v6.0.0、`checks.ok=true`、`phase=final`、`warnings=[]`，并保有原签名字段。设计原件仍为 Draft，`semantic_proof`、`simulation`、`formal` 均为 `Unrun`。质量报告的端口和复核 PASS 适用于文档验收。
- **独立 expected** 需要独立的规范、协议或经负责人核准的生产者/消费者合同，定位到具体条款与适用前态。派工、覆盖策略和本轮约定确立任务范围与退出门槛。`A`、`F` 及源端保持可按设计 §事务模型、`CK-SOURCE` 用作本地 harness 合同，父层是否提供同样保证仍待核实。后续 expected 从已接受任务历史、输入字节及适用条款单独计算，比较完整有效拍与禁止副作用。
- **`inferred`** 适用于下表中由同一快照 RTL 复核得来的本地行为。单独编写事件账本、字节模型或真值表可以避免读取 actual 自证，来源仍为实现推断。RTL2Spec 接收、确定性源码事实、端口声明和新写模型本身均不足以把这些行为升级为 `confirmed`。若后续独立条款与 RTL 冲突，保留两侧证据及运行结果，分别记录适用前态和影响。
- **`open`** 适用于独立协议合法性、同版本父层行为、不可观察义务和执行证据。关闭要求见下文。补入独立来源时由操作者提供同版本本地资料并按工作流重新盘点，再按条款复核 `confirmed` 的边界。

## 本层责任、可观察接口与主要风险

顶层端口定义见 `inputs/rtl/TXDAT.sv:46-185` 和接受文档附录 A，共 138 个扁平端口（119 入、19 出、0 inout）。本层负责整任务接收、排队、DAT 拍呈现和消费、提示输出，以及逻辑复位隔离。平台给出 `clock/reset`，任务源提供 `io_in_valid`、任务字段和同批 512 位数据，DAT 消费者给出 `io_out_ready`，外部流水线提供四路 `io_pipeStatusVec_*`，请求入口控制方消费两路 `io_toReqArb_block*ReqEntrance`。父层承担调度、提示采纳、系统流控、复位/CDC 和已消费半事务处置。顶层仅以 DAT 握手消费，协议响应、重试、全系统完成和一致性由相应层负责。

## Requirements：事务、时序与本层义务

`N−` 为 `clock` 第 N 个上升沿前稳定快照，`N+` 为同沿更新后组合稳定快照。非复位时按 `N−` 定义 `A=io_in_valid && io_in_ready` 和 `F=io_out_valid && io_out_ready`。入口身份取每次 `A` 的接受序号，`txnID` 等字段本身不保证唯一。沿后新出现的 ready 或 valid 只能用于后续沿。数据与首部只在 `io_out_valid=1` 时有事务意义，`F` 比较取沿前整拍，受阻保持比较取连续稳定快照。组合提示和异步复位各有独立观察时点。

下表中的“设计”指 `inputs/rtl2spec/TXDAT_design_document_zh.md`，“复核”指 `inputs/rtl2spec/TXDAT_document_quality_review.md`，SV 行号以 `inputs/rtl/` 的物理文件为准。P-* 条款定义本地待核对行为，质量报告 27–31、59–71 行区分显式赋值、跨实例人工复核与未执行的验证。下列本地候选均为 `inferred`。各项 `next_action` 见同 ID YAML，五项外部或执行义务为 `open`。

| 稳定 ID / 责任与前提 | 行为、禁止副作用与时点 | 有效观察与来源 |
|---|---|---|
| `R-TXDAT-RESET` · 平台提供单上升沿 `clock` 和高有效 `reset`。可从空闲、有积压、低拍受阻、首拍已消费而高拍受阻进入复位。 | `posedge reset` 异步清发送待发资格及锁存内容和三个 FIFO 的逻辑占用，若采样沿 reset 为高则寄存过程优先复位。复位期间无 `A/F` 记账。复位稳定后 `io_out_valid=0`、`io_in_ready=1`，已知分类输入时两提示为零（Q 清零后 S≤3）。取消尚未消费的拍及排队事务，无重放或取消应答，已消费的首拍不可撤回。释放本身无事务，新有效入口沿走正常空路径。RAM 无阵列复位或直接 reset 门控。 | 两沿之间断言，传播后且下一上升沿前直接采 valid、ready、提示。释放后在无新 `A` 窗口观察无旧拍，再由新 `A/F` 历史核对隔离。无效 `dataID` 可为 2、`be/dataCheck` 可为全一。设计 P-RESET、附录 B STATE-01–04，复核 21，顶层 242–275、481–530，任务 FIFO 164–188，数据 FIFO 55–78，两 RAM 60–90。 |
| `R-TXDAT-INGRESS` · 非复位、已知位值及源端稳定前提。 | 每沿至多接受一个并行呈现的任务和整块 `io_in_bits_data_data[511:0]`（64 B）。同一 `A` 拥有任务及低 `[255:0]`、高 `[511:256]` 两半，无独立半块握手。`valid=0` 或 `ready=0` 时无新事务，禁止该候选残留为后续有效拍。源端等待稳定属于本地 harness 前提。 | 直接记录 `N−` 的入口 valid/ready 和 `A` 的任务及数据，凭出拍历史核对身份。设计 §事务模型、P-INGRESS、CK-SOURCE，复核 15，顶层 340–480，任务 FIFO 171–173、234。 |
| `R-TXDAT-CAPACITY` · 共同复位后构造队列历史。 | `io_in_ready = (Q<16)`，与当前 DAT ready、两个提示或预测同沿释放无关。Q 是三个锁步 FIFO 的共同逻辑占用，加发送槽可保留 17 笔未结事务，禁止接受第 18 笔候选。非复位参考关系 `Q(N+)=Q(N−)+A−L`。满时同沿 `L` 只出不入，该沿无 `A` 也无 `F`，沿后 ready 回升，最早下一沿接受。非空非满可 `A/L` 同沿，旧队首装载、新事务排尾、Q 不变。空但槽忙时 `A` 入队。排队任务与两半在填充、并发和模 16 回卷后仍同序同属一个接受身份。 | 沿前和沿后 ready、接受历史和排空的两拍直接结果可检验容量及对齐。Q、回卷、锁步写读及指针只是历史推断或内部事实。设计 P-INGRESS、CK-CAPACITY、附录 B PARAM-01，复核 15、29，顶层 340–480，任务 FIFO 164–246，数据 FIFO 55–114，两 RAM 60–90。 |
| `R-TXDAT-LOAD` · 非复位，以沿前发送槽和队列历史判定候选。 | 槽空且 Q 非零时 `L` 装最早排队的任务与两半并归还一个 FIFO 条目。槽空且 Q=0 时只有入口有效才空直装，`A=L`，无 FIFO 写或指针推进。槽空无候选则不装载。装载与 `io_out_ready` 无关，`L` 沿前及该沿无 `F`，沿后才有低拍 valid。槽忙时不能装载，即使同沿消费高拍。 | 直接比较 `N−/N+` valid 及有效首拍身份。结合历史区分空直装、队首装载和无候选。若 N 空直装且持续 ready，最早 N+1 取低拍、N+2 取高拍。若 N+2 后有积压，N+2 沿后空，N+3 装载且该沿无 `F`，N+4 最早取下一低拍。设计 P-LOAD、§时序与状态、CK-LOAD，复核 16，顶层 222–275、451–481，两 FIFO 的空选与出入条件。 |
| `R-TXDAT-BEAT` · 非复位且发送槽已装载，消费以真实 `F` 为准。 | 每个未取消任务按接受顺序恰交付低半再高半两个 32 B 有效拍，`dataID=0/2`，不交错、跳过、重复或生成额外拍。首拍 `F` 沿后立即呈现高拍，高拍 `F` 沿后撤销 valid 并归还发送槽。无有效拍时 ready 不消费。`A` 可与任一 `F` 同沿并各自记账。掩码和损坏均不减少拍数，局部完成无另外的握手或脉冲。 | 直接观测沿前 `F`/整拍、沿后 valid 及有效 `dataID`。按历史结清待发义务，排空且无新输入时检查无额外 valid/F。需要明确服务机会，无无条件等待上限。设计 P-BEAT、CK-BEATS，复核 17，顶层 236–275、481–494。 |
| `R-TXDAT-STALL` · `N−` 有效但 `io_out_ready=0`，期间无复位。 | 保持 valid 和当前 15 项有效 payload，低拍和高拍均适用。首拍 `F` 后高拍已成为新拍，后续阻塞保持的是高拍。输入变化、接受新任务、实时分类或提示变化不能改动当前受阻拍。 | 直接比较有效受阻沿前后和后续稳定样本，直到当前拍 `F` 的沿前为止。设计 P-BEAT、P-HEADER、P-DATA，复核 17–19，顶层 222–275、481–528。 |
| `R-TXDAT-HEADER` · 有效拍对应先前 `A` 的任务。 | 按下表逐字段编码。有效两拍共享同一任务头部，拍标识随阶段变化。`chiOpcode` 七位保留到槽，输出 opcode 仅低四位，数据屏蔽仍看全宽。`off` 六位留存，只有 `[5:4]` 映射 `ccID`，`fwdState` 三位零扩展到 `dataSource` 四位。 | 在 valid=1 的呈现态和 `F` 沿前，按接受历史逐字段比较。设计 P-HEADER、附录 A，复核 18，顶层 225–234、261–272、482–492，任务 FIFO 222–245。 |
| `R-TXDAT-DAMAGE` · 有效拍且已接受 `corrupt` 已知。 | 两拍均 `respErr={corrupt,1'b0}`、`poison={4{corrupt}}`，即 0/2、0/15，屏蔽时也照常编码。`resp` 独立传递。没有独立 denied/错误输出或本地损坏触发的取消和重试。 | 在每个有效拍直接采错误字段并对照输入身份，同时按拍账本核对无额外副作用。设计 P-HEADER、P-DATA，复核 18–19，顶层 226、263、486–487、528。 |
| `R-TXDAT-DATA` · 有效拍且已接受的 opcode、resp、数据已知。 | 仅 `(chiOpcode=7'h02 且 resp=0)` 或 `chiOpcode=7'h07` 时屏蔽。该拍 `be=0`、数据为零、`dataCheck` 全一。其余 `be` 全一、数据为该半块，校验位 `j` 为最终输出 `data[8*j+7:8*j]` 的反异或（j=0..31，连同校验位为奇数个 1）。每拍均比较 32 位 BE、256 位数据、32 位校验和独立损坏字段，BE=0 仍有效。 | 在 valid=1 稳定样本和 `F` 沿前直接比较。高半 lane 0/31 起于输入 bit 256/504，低半起于 bit 0/248。全零的未屏蔽拍也有全一校验，以 BE 区分。`0x12/0x17` 是输出低四位相同的位级对照，协议合法性见 OPEN-DOMAIN-01。设计 P-DATA、CK-DATA，复核 19，顶层 236–238、465–480、493–528。 |
| `R-TXDAT-UNUSED` · 本地已知位对照，保持已消费的输入条件、保留字段、数据、四路分类和驱动历史等价。 | 下表所列未留存任务字段接入任务队列声明，但从其控制、RAM 打包及空选的实际读者看，无本地接受、装载、有效 DAT 或提示影响。`off[3:0]` 留存但无本地可见字段作用，任务 `opcode`/`mshrTask` 与 DAT 或提示分类源分别独立。 | 在对应稳定点比较入口握手、提示、有效拍及拍时序。接受历史只能检验本地非影响，其他层的字段义务仍开放。设计 P-INGRESS、P-HEADER、附录 A，复核 15、18，顶层 340–480，任务 FIFO 164–188、214–246。 |
| `R-TXDAT-CLASSIFY` · 四路实时状态已知，Q 从有效复位后的历史建立。 | 令每路 `v/m/c/t` 依次为 `valid`、`bits_mshrTask`、`bits_channel[1]`、`bits_txChannel[2]`。路 1/2 贡献 `v & (m ? t : c)`，路 3/4 贡献 `v & t & (c \| m)`。无效路和未读位不影响结果。分组和组间和为 2 位，总贡献四路同中时从 4 截为 0。分类不锁存，也不进入 DAT。 | 固定参考 Q 后在改变状态的同周期组合稳定点借两路提示核对分类后果，并比较当前完整有效拍以检查隔离。每路贡献及内部和无公开读口。设计 P-PRESSURE、CK-CLASSIFY、CK-HINTS，复核 20，顶层 201–221、529–530，任务 FIFO 246。 |
| `R-TXDAT-HINTS` · 已知状态及可重建的 Q∈[0,16]。 | 五位 `S=Q+(贡献和 mod 4)`，范围 0..19，Q 排除发送槽。`io_toReqArb_blockMSHRReqEntrance=(S>13)`，`io_toReqArb_blockSinkBReqEntrance=S[4]`（即 `S>=16`）。提示只连续导出两类门限，无 credit 交换、确认或本地 `io_in_ready` 门控。 | 直接采两提示和入口 ready，固定 Q 改分类应在下一沿前生效。比较 13/14、15/16。Q=13 时三路到四路使 S 从 16 折至 13，两提示均撤销。零贡献且 Q=13 时，高拍 `F` 沿前及装载前的沿后提示均低，槽释放不改变 Q。设计 P-PRESSURE、CK-HINTS，复核 20，顶层 201–221、343、463、529–530，任务 FIFO 234、246。 |

## 字段、打包与端口精度

以设计附录 A 的 IO-ID 对照 `inputs/rtl2spec/evidence/ports.md:8–145`、`inputs/rtl2spec/evidence/ports.csv:2–139` 与 `inputs/rtl/TXDAT.sv:47–184` 的名字、方向和位宽。CSV `index` 0–137 对应 IO-000–137，CSV 的捕获位置 411–548 由 `inputs/rtl2spec/evidence/source_map.json` 映射到实际原源码 47–184（如 CSV 411 对应 source_map 1642–1645 的原行 47）。这是坐标口径差异，两侧位置均保留。端口是 unsigned 的扁平逻辑量，向量为 `[width-1:0]`，无 unpacked 维度。实际 native 导出仍待构建后对账。端口、参数或基线变动时重查字段存在性、消费精度和源码对应关系。

| 接口 / 声明范围 | 精确顶层名称及方向宽度（`I` 入、`O` 出） | 责任与有效点 |
|---|---|---|
| IO-000–003、102–104 | `clock` I/1、`reset` I/1、`io_in_valid` I/1、`io_in_ready` O/1、`io_in_bits_data_data` I/512、`io_out_ready` I/1、`io_out_valid` O/1 | 平台驱动时钟复位，任务源驱动 valid 与数据，DUT 返回入口 ready，DAT 消费者驱动出口 ready。输入按 `A`、输出按 `F` 计账。 |
| IO-004–101 | 98 个 `io_in_bits_task_` 加字段后缀的输入，宽度见下表和未留存清单。 | 任务源与同批数据一起呈现。任务没有独立于数据的 valid/ready。 |
| IO-105–119 | 15 个 `io_out_bits_*` 输出，见下表。 | DAT 消费者在有效拍取完整 payload 与 `F`。 |
| IO-120–135 | `i=1,2,3,4` 各有 `io_pipeStatusVec_i_valid` I/1、`io_pipeStatusVec_i_bits_channel` I/3、`io_pipeStatusVec_i_bits_txChannel` I/3、`io_pipeStatusVec_i_bits_mshrTask` I/1（名称中 i 替换成实际索引）。 | 流水线状态源组合呈现，读指定 bit 和 valid，无 ready。 |
| IO-136–137 | `io_toReqArb_blockMSHRReqEntrance` O/1、`io_toReqArb_blockSinkBReqEntrance` O/1 | 请求入口控制方观察稳定提示，采样时点和采纳规则待父层证据。 |

任务输入名由 `io_in_bits_task_` 加下表后缀构成，输出栏均为实际端口名。任务 RAM 的 `[66:0]` 坐标来自 `Queue16_TaskBundle.sv:214–246`，用于追踪存储写者与队首读者。空路径绕过该打包，最后由 `TXDAT.sv:261–272` 锁存相同十字段，加数据组合 `{queueData1 数据,queueData0 数据}`。`ram_16x67.sv:60–90` 与 `ram_16x256.sv:60–90` 的写在 `W0_clk` 上升沿并受 `W0_en` 控制，读为 `Memory[R0_addr]`，`R0_en/R0_clk` 没有读门控作用，阵列没有复位端。67 位打包、`beatsOH`、`Q`、`L` 及 `io_out_bits_deassertBE` 都不是对外字段。

| 任务输入后缀 / 宽度 | 任务 RAM 切片 | 有效拍输出端口 / 宽度及取值 |
|---|---|---|
| `off` I/6 | `[66:61]` | `io_out_bits_ccID` O/2 = `off[5:4]` |
| `corrupt` I/1 | `[60]` | `io_out_bits_respErr` O/2 = `{corrupt,1'b0}`，`io_out_bits_poison` O/4 = `{4{corrupt}}` |
| `tgtID` I/11 | `[59:49]` | `io_out_bits_tgtID` O/11，直传 |
| `txnID` I/12 | `[48:37]` | `io_out_bits_txnID` O/12，直传 |
| `homeNID` I/11 | `[36:26]` | `io_out_bits_homeNID` O/11，直传 |
| `dbID` I/12 | `[25:14]` | `io_out_bits_dbID` O/12，直传 |
| `chiOpcode` I/7 | `[13:7]` | `io_out_bits_opcode` O/4 = `chiOpcode[3:0]`，完整七位同时供屏蔽 |
| `resp` I/3 | `[6:4]` | `io_out_bits_resp` O/3，直传且供屏蔽 |
| `fwdState` I/3 | `[3:1]` | `io_out_bits_dataSource` O/4 = `{1'b0,fwdState}` |
| `traceTag` I/1 | `[0]` | `io_out_bits_traceTag` O/1，直传 |
| 拍阶段（内部） | 无 | `io_out_bits_dataID` O/2 = 低半 0 或高半 2，独立于 `off` |
| `io_in_bits_data_data` I/512（独立于任务前缀） | 低/高各入独立 256 位数据 RAM 或同沿空直装 | `io_out_bits_data` O/256 = 屏蔽后的当前半块，`io_out_bits_be` O/32 = 全通或全关，`io_out_bits_dataCheck` O/32 = 最终数据逐字节奇校验 |

其余 88 个 `io_in_bits_task_` 输入的逐项宽度如下。括号表示位数，每个字段方向均为 I。三组元数据后缀按各自前缀展开，保留精确大小写和下划线。

| 类别 | 顶层任务前缀之后的后缀 / 位数 |
|---|---|
| 一般任务 | `channel(3)`, `txChannel(3)`, `set(10)`, `tag(30)`, `alias(2)`, `vaddr(44)`, `isKeyword(1)`, `opcode(4)`, `param(3)`, `size(3)`, `sourceId(8)`, `bufIdx(2)`, `needProbeAckData(1)`, `denied(1)`, `mshrTask(1)`, `mshrId(8)`, `aliasTask(1)`, `useProbeData(1)`, `mshrRetry(1)`, `readProbeDataDown(1)`, `fromL2pft(1)`, `needHint(1)`, `cdpPfDepth(2)`, `dirty(1)`, `way(3)`, `metaWen(1)`, `tagWen(1)`, `dsWen(1)`, `wayMask(8)`, `replTask(1)`, `cmoTask(1)`, `cmoAll(1)`, `reqSource(5)`, `mergeA(1)` |
| 合并任务 | `aMergeTask_off(6)`, `aMergeTask_alias(2)`, `aMergeTask_vaddr(44)`, `aMergeTask_isKeyword(1)`, `aMergeTask_opcode(3)`, `aMergeTask_param(3)`, `aMergeTask_sourceId(8)` |
| 探测释放 | `snpHitRelease(1)`, `snpHitReleaseToInval(1)`, `snpHitReleaseToClean(1)`, `snpHitReleaseWithData(1)`, `snpHitReleaseIdx(8)` |
| 元数据（三组，每组十项） | 分别取 `meta_`、`aMergeTask_meta_`、`snpHitReleaseMeta_` 加 `dirty(1)`, `state(2)`, `clients(1)`, `alias(2)`, `prefetch(1)`, `prefetchSrc(4)`, `accessed(1)`, `tagErr(1)`, `dataErr(1)`, `cdpPfDepth(2)` |
| CHI 附加字段 | `srcID(11)`, `fwdNID(11)`, `fwdTxnID(12)`, `pCrdType(4)`, `retToSrc(1)`, `likelyshared(1)`, `expCompAck(1)`, `allowRetry(1)`, `memAttr_allocate(1)`, `memAttr_cacheable(1)`, `memAttr_device(1)`, `memAttr_ewa(1)` |

## 可观察义务与跨层交接

| 观察类别与关联 ID | 能证明的范围及待关闭项 |
|---|---|
| 直接 · `R-TXDAT-RESET/INGRESS/BEAT/STALL/HEADER/DAMAGE/DATA/HINTS`（同前缀，以下同） | 记录顶层电平、握手及有效字段。按 `A` 保存输入，按有效稳定点及 `F` 核实响应。仅凭无效拍首部、数据、校验或编号无法证明隔离或字段值。`L` 与槽归还无独立端口。 |
| 历史推断 · `CAPACITY/LOAD/BEAT/CLASSIFY/HINTS/RESET` | 依据 `A/F`、复位前史、沿后 valid 和有效身份推断装载空拍、逻辑 Q、顺序、取消、分类门限后果。提示不能解码任意精确占用。有限排空只关闭该历史的本地义务。 |
| 内部证据 · `OPEN-OBS-01` | 锁步指针等值、物理 RAM 无写/残值、精确 Q、旁路不推进和槽释放的物理时点如需直接签核，验证与设计负责人须批准同基线结构/属性证明或 bind，核对读写者并保留证据。顶层隔离不保证物理清零。 |
| 消费者精度 · `OPEN-DOMAIN-01` / `OPEN-BIND-01` | 7 位 `chiOpcode` 的高三位有本地屏蔽效果但未导出，6 位 `off` 仅输出高两位，3 位 `fwdState` 扩为 4 位。`denied`、`srcID`、`fwdNID/fwdTxnID`、`pCrdType` 等虽入端口却无 DAT 对应输出。需同版本上游编码、实际消费者读者及适用 CHI/接口条款说明是否需要这些位、由何处补齐，或为何确实可舍弃。编解码、offset 单位与对齐、差错/校验/poison 粒度及有效条件仍待确认。禁止从窄输出臆造高位或削减消费者义务。缺字段目前是交接面限制，尚无独立证据确认缺陷或不适用。 |
| 父层证据 · `OPEN-BIND-01` / `OPEN-ENV-01` | 核实实际任务源、DAT 消费者、四路状态生产者、提示采纳方及平台。源端阻塞保持、四路并发可达、消费服务、复位/CDC、全系统已消费半事务处理需同版本上下游证据。协议响应/重试/一致性、独立完成确认属于外部责任，本层仅呈现并逐拍交付 DAT。无依据建立 credit、安全余量或系统进度结论。 |

当前适用 P-* 条款、复核报告的对应条目与五文件行为在本地适用域内未发现行为冲突。旧 `public-e716c7658` 层次与当前 `public-292ba8ef6` 父绑定继续分列其来源。若后续独立条款要求导出高位/未留存字段或规定不同语义，按 `OPEN-DOMAIN-01` 保留独立条款、实际生产/消费赋值、当前 RTL/端口位置、冲突前提及影响，由负责人裁定承接或修订。

## 输入域与待确认条件

本地端口测试域以有效复位、已知 0/1 及位宽内取值为前提。单上升沿域按沿前稳定驱动，受阻的测试任务保持 valid 和完整任务/数据至 `A` 或复位，组合信号留传播时间，异步复位验证避开竞争边沿。消费者可有界暂停并提供明确的排空机会。复位期间不记 `A/F`，无效载荷与未复位 RAM 不作 expected。复位传播稳定后，空队列和空发送槽使三路 RAM 写使能为低。这是空选控制的结果，RAM 写过程仍只响应 `W0_clk/W0_en`。X/Z 传播、复位/时钟交会、平台公平性及 native 运行条件各需适用证据。结构可驱动的位级压力与父层生产可达、协议合法正例分别追踪和统计。

| 开放项 | 需确认的材料与承接方 | 影响与可继续范围 |
|---|---|---|
| `OPEN-BIND-01` | 集成/交付负责人提供同 commit、同 `DefaultConfig` 的父 RTL/实例路径、生产者、DAT/提示消费者、复位连接及外部闭包原始收据。 | 阻塞父层绑定和外部溯源签核。可按当前五文件推进顶层规划。 |
| `OPEN-DOMAIN-01` | 协议/设计负责人提供 CHI 版本、合法 DAT opcode/resp/损坏组合、ID 与 offset/对齐约束、字段裁剪及消费者预期，核准适用正反例。 | 阻塞对应协议正确性结论。队列、握手与本地位级刻画可推进。 |
| `OPEN-ENV-01` | 父层/平台负责人确认四路状态来源与互斥/并发，入口提示采纳时点、ready 服务约束、复位/CDC 时序及已消费首拍时的系统处置。 | 阻塞系统可达性、进度与半事务签核。可推进本地有界背压、提示、复位隔离。 |
| `OPEN-OBS-01` | 验证负责人先核对可由公开历史和输出验证的性质。必需内观时由设计/验证负责人确认可接受的结构证明或授权当前基线的 bind 观察点，并提供源码关联及波形/属性证据。 | 阻塞对物理 RAM、写使能、指针和发送槽内部事件的直接观测声明。发布顶层结果时保留观测限制。 |
| `OPEN-VERIFY-01` | 验证负责人在后续阶段建立真实包、环境和独立比较，经当前构建、定向与完整回归、覆盖及失败复核后引用运行工件。综合或 formal 仅按其适用范围报告执行状态。 | 当前无硬件结论。需求细化、静态复核和后续受管构建有可执行工作。 |

用户已明确授权保留真实失败、覆盖缺口及 OPEN，并推进可独立执行部分。以上条目当前不阻塞规划或后续独立工作。外部材料或授权成为具体下一步的必需前提时，按相应条目停在受影响工作并提交所需决定。

## 覆盖目标与退出约定

- **原生覆盖**按显式加载配置和 `COVERAGE-POLICY.json`，以同基线、同构建、同轮完整运行达到 line ≥99%、branch ≥99%、toggle ≥90%。`TASK-SUPERSESSION.json` 记录目标恢复的来源。逐项核对零点、可达证据和覆盖缺口，区分缺要求、缺场景、缺观察和有依据的不适用。缺采集为缺证据，暂未命中不足以排除，保留精确残余和关闭动作。
- **功能覆盖**每个正权重 group、point、cross 均须 100%，并单独对账所有必验场景。按实测有效事件和实际比较采样，分别记录 reached、checked、独立 oracle 来源和完成义务。只命中覆盖箱、仅有场景标记、模型/环境自检、位级别名命中均不能给协议正确性代记信用。任何目标或范围调整依受管审批。
- **完整验证与硬件 PASS**要求当前配置的真实构建和 smoke、全部登记适用用例的签名完整执行、逐要求的合法前态和独立 expected、正反对照及事务结账、功能与原生目标达标、缺口与归因复核完成。必验 OPEN、未偿还事务、真实失败、设施错误或未解决的覆盖缺口阻塞对应硬件验收。固定源码/配方/构建、实际种子、精确 nodeid、结果和同轮覆盖证据，已签发原件留存。
- **证据报告交付**按用户授权可披露真实失败和未完成范围，保留原始 FAIL/ERROR/XFAIL/SKIP、未证预期和遗漏覆盖，记录证据位置、影响、承接方和关闭条件。设施错误先修，合法输入下的 RTL 失败保留并按受管流程归因。报告按真实证据标为 FAIL 或 INCOMPLETE 等适用状态，带缺口报告不得标作硬件 PASS，也不改变后续工作流门禁。

## 行为族与双向责任复核

左向由 accepted RTL2Spec 的生产者/消费者角色及 P-* 条款分配义务，右向从顶层 IO、队列、发送和分类状态反查。当前提供闭包从 TXDAT 边界开始，合同中的角色在此只能定位到实际端口和内部读写者。父层路径与合同状态见最后两行和 OPEN 表。

| 行为族 | 合同 → 本层义务 | 端口或状态 → 对应行为 | 责任交接 |
|---|---|---|---|
| `G-TXDAT-ADMIT` | P-INGRESS：原子接收、FIFO 顺序、容量、并发与满时拒绝 | IO-002–003、004–102，`queue` 与 `queueData0/1` 的共用驱动和复位，任务 FIFO count、满空及两数据 RAM | 任务源提供稳定有效事务及两半。源端保持当前是本地 harness 约束，父层保证待证 |
| `G-TXDAT-SELECT` | P-LOAD：无候选、空直装、旧队首优先与装载空拍 | `_queue_io_deq_valid`、`_GEN`、三个 deq 路径及 `taskR_*` 在 TXDAT:222–275、451–480 汇合 | `L` 和条目归还均由本层控制。物理旁路和各 RAM 事件需内观承接 |
| `G-TXDAT-DELIVER` | P-BEAT：按序交付低/高拍，受阻保持，次拍消费归还槽 | IO-103–104、`beatsOH` 的 11→10→00 及 IO-114 `dataID`，全部有效 payload 的锁存来源 | 消费者提供 ready。本层义务止于逐拍消费，系统响应、重试、进度及一致性由父层承接 |
| `G-TXDAT-FORMAT` | P-HEADER、P-DATA：字段、损坏、掩码和逐字节校验，未读输入非影响兼归 P-INGRESS | IO-004–102 的 67 位保留路径、两半，IO-105–119 及其 TXDAT:482–528 读者 | 消费者所需完整编码和缺字段的补齐位置仍需协议/消费者合同 |
| `G-TXDAT-PRESSURE` | P-PRESSURE：四路实时分类、模四累计、两路门限，与本地准入分离 | IO-120–137，`_queue_io_count` 和 `_inflightCnt_T_30`，TXDAT:201–221、529–530 | 状态生产者给出编码和可达组合。请求入口控制方决定何时采纳提示 |
| `G-TXDAT-RECOVER` | P-RESET：逻辑异步失效、取消、恢复与旧数据隔离 | IO-000–001，顶层待发位、锁存器、FIFO 指针与满空状态。RAM 写时钟/使能独立于 reset 输入 | 平台定义复位/CDC，系统消费者处置已交付的首拍 |
| `G-TXDAT-PEER` | OPEN-BIND/DOMAIN/ENV：尚未证明的生产合法性、消费精度、接线及时序 | 当前快照找不到顶层端口外的同版本源或读者，历史实例名仅用于索引 | 集成、协议及平台负责人补证后逐项归类。保留接口合法域、系统完成/重试和四路并发可达缺口 |
| `G-TXDAT-EVIDENCE` | OPEN-OBS/VERIFY：内部直接证明与动态执行 | 顶层没有 `L`、Q、指针或物理存储观察口，运行工件尚未建立 | 验证/设计负责人承接物理断言、真实环境和执行证据 |

七条 P-* 和各顶层端口/内部状态已有归属。当前发现的外部来源缺口保留在 `G-TXDAT-PEER` 和 `G-TXDAT-EVIDENCE`，外部行为的分类须随来源补证复核。

## 功能点的判定边界

- 接收与容量分别判定。原子输入的正例取一次 `A` 的实际任务和整块，未接受的反例取无效入口及满等待两个窗口。源保持通过 `CK-SOURCE` 判定测试前提，未证的生产者保证归 `OPEN-ENV-01`。正满拒绝、非满并发和回卷对齐由 `CK-CAPACITY` 判定。
- 装载与逐拍交付分别判定。`CK-LOAD` 以沿前历史判定无候选、空直装、存储队首，并检查沿后首拍。`CK-WAIT-COVER` 区分三种无握手窗口。`CK-BEATS` 判定消费与排序，`CK-STALL` 单独判定每个拍位置的保持。
- 首部、损坏、数据与未读位独立判定。`CK-HEADER` 包含字段映射及可见裁剪，`CK-DAMAGE` 包含两种损坏值及对拍数的非影响，`CK-DATA` 包含全宽谓词和按最终字节的奇校验，`CK-UNUSED` 比较配对历史中未读位的本地非影响。协议单位、合法组合及消费者须获得的位归 `OPEN-DOMAIN-01`。
- 分类和门限分别判定。`CK-CLASSIFY` 固定 Q 用可区分两种分类及模四的输入。`CK-HINTS` 在相同或邻接 Q 下判定两种门限、槽排除及本地 ready 独立性。
- `CK-RESET` 判定异步时点、待发取消和新事务隔离。已消费拍仍计入原身份，系统处置和物理 RAM 义务分别由 `OPEN-ENV-01`、`OPEN-OBS-01` 承接。其余 OPEN 检查点对应资料绑定及执行证据。

点拆分沿用 12 条本地候选和 5 项开放要求。源等待归入入口前提，物理 RAM 读写与复位控制只作适用的结构约束及内观承接。当前已识别的独立义务均可在既有要求内定位。

## 检查点共用采样、比较与结账合同

- **入口快照**取稳定 `N−` 的 `clock/reset`、`io_in_valid/io_in_ready`、全部 98 个 `io_in_bits_task_*` 及 `io_in_bits_data_data[511:0]`。资格来自实际引脚。将驱动计划逐项对照实际快照，等待期间比较整笔。`A` 使用沿前快照，不能用 `N+` 的 ready 回填当沿。
- **出端快照**取 `io_out_ready/io_out_valid`，只在 valid 高时加入 `io_out_bits_tgtID/txnID/homeNID/opcode/respErr/resp/dataSource/dbID/ccID/dataID/traceTag/be/data/dataCheck/poison`（每个名称使用完整 `io_out_bits_` 前缀）。沿前整拍供 `F` 比较，沿后有效快照供首次呈现和阶段检查。缺少端口或位宽不符报绑定错误。无效拍只比较 valid 和被检查的其他控制电平。
- **提示快照**同次采 16 个 `io_pipeStatusVec_i_*` 完整输入（`i=1..4`，字段见端口表）、`io_toReqArb_blockMSHRReqEntrance`、`io_toReqArb_blockSinkBReqEntrance`、`io_in_ready` 和输出 valid。状态输入改变后留组合传播时间，在下一上升沿前完成比较。复位异步快照在断言后且下一时钟沿前取这两提示及入口 ready、出端 valid。
- **参考与事件**先收齐同拍端口，再对账 `N−` 的驱动回读、实际 `A/F` 及已呈现的有效拍。P-INGRESS/P-LOAD/P-BEAT 从已驱动计划和经对账的沿前历史推导 ready/valid、逻辑 `L` 和预期 `A/F`。对账通过后提交预测转移，以 `N+` 校验转移后的呈现。Q 为等待列表的逻辑事务数，槽只表示当前 `(epoch, UID, 拍位置)` 的呈现义务。UID 由计划赋予，实际快照关联同一个测试标签及采样键。预期身份按接受历史和拍位置选取。P-HEADER/P-DATA 从该身份已驱动且在 `A` 对账的字段和 64 B 数据计算。P-PRESSURE 从已驱动的四路状态向量、历史 Q 和门限表计算。actual 提供驱动回读、事件、有效载荷和终态所需的比较证据。DUT 返回 ID、提示、内部 Q、RAM、拍位和 mask 均不参与 expected 的选择和修正。上述算法只刻画 accepted RTL2Spec 的本地 `inferred` 条款。独立 CHI 与同版本生产者、消费者和系统合同缺失，证据责任见 `OPEN-BIND-01`、`OPEN-DOMAIN-01`、`OPEN-ENV-01`。
- **逐笔结账**沿输入 offer 分配唯一测试身份并冻结 payload。仅在实际 A 时将该 UID 加入有序接受历史。区分计划、已呈现未接受、接受、低拍已比较消费、高拍已比较消费、完成和复位取消。`txnID` 仅是 payload，重复可见 ID 不合并身份。同沿 `A` 与 `F` 分别记账，当前 `F` 归旧的有效拍。每个已接受身份恰归完成、取消或仍欠三者之一。完整交付有两次不同位置且比较成功的 `F`。复位前已消费低拍保留为已消费，未消费高拍取消。未接受 offer 在复位时撤销且不进入已接受账。任何未比较或额外的有效消费均不得结清为完成。
- **限时与排空**每例事先约定接受、各受阻和释放窗口以及必须出现的时点。满等待、无候选、装载空拍和有效受阻均在约定窗口核对。需要进度时显式给连续 `io_out_ready=1` 且停止新输入，排空起点记录仍欠的非取消身份数 U。对已呈现低拍的单个身份，CK-BEATS 要求连续两个服务沿分别比较并消费低拍和高拍。低拍已消费时只需下一个服务沿。该局部时限对应原文 277 行。整体排空还含排队身份的装载空拍，由 CK-LOAD 核对相位，最多 `3*U` 个非复位沿应结清。另检查至少两个无输入服务沿且沿前后持续无有效输出。接受候选有服务时的首个允许沿按 CK-CAPACITY 对账。到时报告首个缺失事件、最老 UID 和剩余义务。超时不触发自动复位、补发、丢弃或假完成。无服务条件时仅要求规定时窗内的安全性质。
- **设计对照和证据**下列逐点对照是后续可执行的辨别条件。实现比较器时让单错误模型或单字段错误沿同一判定路径失败，记录首错及快照。保留 actually reached、字段比较、expected 来源、身份终态四份记录。检查点和文档验收目前均无执行信用。

## 逐点区分样本与终态

下表细化同 ID YAML。入口、出端、提示快照使用上一节实际端口清单。所有刺激从有效复位与已知位开始，规定的放行和停止输入是测试计划。操作码别名、对未留存位的压力和四路同中仅具有本地位级资格，生产可达性依 OPEN-DOMAIN/ENV 补证。

| 检查点 | 可落地的样本、actual 与 expected | 反例与完成义务 |
|---|---|---|
| `CK-INGRESS` | 先置 `io_in_valid=0` 并改变任务和 512 位可辨半块，后呈现实际任务。记录每个 N− 的入口，再按 A 快照生成两拍。加入重复 `txnID` 但其余字段/半块不同的接受项。 | 取无效输入、收两次或只缓存一半都应由相位或逐拍账识别。拒绝沿不添身份，接受沿只添一次。按共用期限排空，禁止幽灵输出。 |
| `CK-SOURCE` | 满时持续提供同一候选，包括 `io_in_valid` 和全部任务/数据。预先约定有限受阻窗口和释放计划，逐沿与首次等待快照比较，连同实际接受沿一起核对。连续放行后以 CK-CAPACITY 规定的首个允许沿接受同一候选。复位变体在已采满等待后、允许接受前断言 reset。 | 故意更换等待 payload 或撤 valid 的设施自检须报源合同违例。源保持比较与 DUT 的接受期限分别报错。复位撤销未接受的 offer，记录取消且无 A，解除后不自动重发。源保持属于 harness 前提，父层义务见 CK-OPEN-ENV。 |
| `CK-CAPACITY` | 先保持 `io_out_ready=0`，1 笔直装和 16 笔入队。第 18 个候选按 CK-SOURCE 持有。前项第二拍在 H 消费后，H+1 的 N− 必须 `io_in_ready=0` 且无 A/F，N+ 出现 ready=1 和旧队首低拍。H+2 才可接受候选。另分别从 Q=1 和 Q=15 制造非满 A/L，用不同头部及两半标记核对旧队首、新尾和 Q 不变。槽忙且 Q=0 时先接受一个带互异两半的后项，核对其不覆盖当前受阻拍，且只在当前高拍 F 后按存储路径呈现。安排超过 16 次存储入队和出队以跨回卷。 | 杜绝把同沿归还用于预支 ready、误计槽作第 16 条 FIFO 或在非满时抢选新输入。整体按每笔 UID 两拍对账。配对检查 ready 对 `io_out_ready` 及提示的独立性。逻辑顺序证据适用于跨回卷，指针与 RAM 事件另见 CK-OPEN-OBS。 |
| `CK-LOAD` | ready=1 的空闲窗口应连续无 valid。孤立 A 沿无 F，N+ 首次 valid 且低拍身份正确，比较 ready=0 时同样的呈现时点。积压下实际高拍 F 之后，下一沿前 `io_out_valid=0`，下一沿后旧队首低拍有效。存储队首装载分别比较 ready=0/1，且覆盖入口无候选与非满同沿 A 的互异新尾。提示置位时仍按同一选路规则。 | 直通、依赖 ready 装载、提前一沿归还、晚一沿呈现或取新尾均改变采样结果。每个窗口核对有/无候选及实际事件，随后结清两个任务，不等待内部脉冲。 |
| `CK-WAIT-COVER` | 以 `io_out_valid` 与参考空槽/Q/offer 区分空槽无候选和有积压装载空拍。满等待取 N− `io_in_valid=1 && io_in_ready=0`，结合 CK-CAPACITY 确认前态。 | 等待分箱各保留观察和匹配的比较记录。有效受阻拍或任意 valid=0 不可混入三类窗口。窗口内预期无相应事件，后续已有义务仍须结清或显式取消。 |
| `CK-BEATS` | 同一身份未复位时低半 `dataID=0`、高半 `dataID=2` 各有一次真实 F。采同一沿全部通道，分别覆盖 A 与低拍 F、与高拍 F 并发。低拍 F 后 N+ 立即高拍，高拍 F 后 N+ valid 低，按 CK-LOAD 检查间隙。 | 每次 F 先比较完整有效拍，再按预期位置推进，检测反序、跳拍、交错、重复或额外拍。持续放行按界限结清，尾窗即使 ready 高也没有 F。损坏或 BE=0 均走相同终态。 |
| `CK-STALL` | 低拍和高拍各有无背压对照、1 沿及至少 2 个连续受阻沿。安排首拍 F 后立刻停止高拍消费，受阻点在随后两个沿。锁住当前 expected，同时改变新输入和实时分类，条件允许时接受互异后项。所有 valid=1 的 N−、N+ 与释放沿 N− 都比较 15 项。 | 捕捉只保持 ID、第二个受阻沿才漂移、误用新入口或低拍 F 后仍保持低拍。可逐字段注入反对照。受阻不得消费或丢 valid，释放后当前唯一 F 方可推进。随后排空，复位变体按 CK-RESET 终止旧义务。 |
| `CK-HEADER` | 两拍均用接受历史按字段表比较六项直传及三个派生字段。覆盖 ccID 0..3、off 低位变化、前递 0/7、跟踪 0/1、不同 ID 及较高位有效。分别走旁路和存储。`0x02/0x12` 与 `0x07/0x17` 分别看到相同 `io_out_bits_opcode`，联合 CK-DATA 比较不同 BE/数据。 | 低位误选 ccID、符号扩展或读任务 `opcode` 可区别。两拍头部不断言整个字面相同，`dataID` 由拍位置独立判定。无有效拍时无首部义务，窄字段的消费者精度仍见 CK-OPEN-DOMAIN。 |
| `CK-DAMAGE` | 用 `corrupt=0/1` 与 mask 开/关四格、保持同组 `resp`，检查两拍 `io_out_bits_respErr` 的 0/2、`io_out_bits_poison` 的 0/15 和 `io_out_bits_resp` 直传。屏蔽时亦采全部字段。 | 区分 `respErr=1`、poison 只置一位、合并 resp 或掩掉错误编码。损坏不应触发丢拍、重放、取消或额外响应，逐 UID 正常结清。denied 的非影响另交 CK-UNUSED。 |
| `CK-DATA` | 判据取接受快照的七位 opcode、三位 resp 和 64 字节数组。`0x02/resp=0` 与 `0x02/resp!=0` 成对，`0x07` 跨零/非零 resp 都屏蔽；取其他 opcode 和低四位别名 `0x12/0x17`。屏蔽样本的两半分别在不同 lane 含奇数个 1 的原始字节（例如低半 lane 0 为 0x01、高半 lane 31 为 0x80）。期望 BE=0、data=0、dataCheck=全一，且这些 lane 能区分屏蔽前与屏蔽后计算。未屏蔽取指定半块且 BE=全一，对每个 expected 字节按 1 的个数补为奇数。使用全零、0xff、奇偶混合和独立单比特，低/高半 lane 0/31 分别在 bit 0/248、256/504 起检查。 | 低四位误屏蔽、忽略 resp、用原数据给已屏蔽拍算校验、用偶校验或倒排 lane 各有不同结果。全零未屏蔽靠 BE 区分。用 expected 字节算校验，再以 actual 字节和校验做奇数性质交叉检查，双拍均核全 32 lane 并结清。 |
| `CK-UNUSED` | 配对的复位、分类输入、服务和保留字段相同。按字段清单逐项或用可定位扰动改变 88 个输入，另改变 `off[3:0]`。至少给 `denied`、任务 `opcode`、任务 `mshrTask` 单字段对照，旁路与存储均检查。用入口握手和等价的实际接受历史对齐提示及任何有效出端快照。 | 任一时点多接受、少接受、错提示或有效字段漂移均失败。再改变一个确认被读取的位作为设施阳性控制。结果支持选定历史下的非影响。消费者是否另需这些字段仍待证。 |
| `CK-CLASSIFY` | 固定 Q=13 且无入出队，把其他路置零，逐路测 `valid/mshrTask/channel[1]/txChannel[2]` 的正反组合。两类真值表对照取 `v=1,m=0,c=1,t=0` 与 `v=1,m=1,c=0,t=1`，后者两类均命中，再以 `m=0,c=0,t=1` 排除路 3/4 只看 t。以 `v=1,m=1,c=1,t=0` 核对非贡献。每路在其余分类位保持为命中组合时单独将 `v` 从 1 改成 0，核对该路贡献消失，再固定有效分类扰动未读位。Q=13 时以 0/1/2/3/4 命中检查两提示，再做三中→四中→三中恢复。补 Q=14 的 1 中→2 中，SinkB 由 0 变 1，区分误将组内两中计为一中。轮换让两中落在同组和跨组。 | 0/1/2/3/4 对应两提示 `(0,0)/(1,0)/(1,0)/(1,1)/(0,0)`。把两组混同、无 valid 门控、读错位、锁存组合或对 4 饱和都会在配对样本失败。比较须在下一沿前完成且无 A/F。同时固定当前有效拍（ready=0），按 CK-STALL 的整拍清单核对 valid 和所有 15 项 payload，再放行并排空。 |
| `CK-HINTS` | 提示顺序为 MSHR、SinkB。按分类贡献和为零的参考 Q=0/13/14/15/16 检查 `(0,0)/(0,0)/(1,0)/(1,0)/(1,1)`，Q=16 加三中验证 S=19。同 Q=13 由分类变化实现 S=13/14 和 S=15/16，同时比 `io_in_ready=1`。在 Q=13、零贡献、无入口时放行当前高拍，对比 N− 与 N+，两提示均低。 | 检出 `>=13`、错 SinkB 门限、包含发送槽、提示门控 ready 或仅经时钟更新。对照 Q=0 的空槽与仅发送槽占用，零贡献时提示均低且 ready 均高。在提示置位且 Q<16 时仍接受一笔，在满且两提示高时拒绝候选，按 CK-CAPACITY 完成释放与接受对账。核对无提示确认握手和无 DAT 副作用，待发账最终正常结清。 |
| `CK-RESET` | 三类前史为空闲、满加受阻低拍、已消费首拍且积压和受阻高拍。满队列前史在复位之前按 CK-SOURCE 采到第 18 个未接受候选。复位至少使用一个已知非零分类贡献样本。两上升沿之间断言 `reset`，稳定后且下一上升沿前采 `io_out_valid=0/io_in_ready=1`、两提示 0。reset 高的采样沿可预置 valid/ready 电平但不入账。释放后保持无有效输入且给服务窗口，再由新 A 核对两拍和排空。 | 检出同步才清、残留积压、低拍重放、已取消高拍漏出或恢复仍沿用旧身份。取消记录按逐 UID 未消费拍，接受后再复位不允许算完整交付。无效 payload 及 RAM 内容无全零断言，无回放和取消应答端口。旧系统半事务归 CK-OPEN-ENV。 |

| OPEN 检查点 | 缺少的实际证据与承接方 | 关闭条件 |
|---|---|---|
| `CK-OPEN-BIND` | 集成交付缺同 commit/DefaultConfig 父 RTL、实例层次和闭包收据。 | 核对当前实例、每路实际生产/消费赋值、时钟复位和输出提示读者。保留历史差异，给出当前引用才可关闭。 |
| `CK-OPEN-DOMAIN` | 协议及设计缺独立 CHI 版本和消费者读者合同。 | 明确 opcode 高位、offset 单位及对齐、ID、dataSource、denied/缺失字段的需求和承接、错误/校验/poison 的有效粒度。批准独立 expected 和合法正反例，并逐项关联适用的有效采样及比较。 |
| `CK-OPEN-ENV` | 父层及平台缺源保持、四路互斥/并发、提示采纳、ready 服务、复位/CDC 和已消费低拍处置合同。 | 以同版本赋值、调度和时序证据证实适用前态、事件窗口、半事务终态，补充父层轨迹或等效证明。 |
| `CK-OPEN-OBS` | 设计和验证缺必要的内部直接证据。 | 先确定哪些义务需直接证明。批准同版本 bind 或结构/属性证明，联系 TXDAT `_GEN`、各队列 `do_enq/do_deq`、指针与 RAM `W0_en`。对照空直装无物理写、锁步、满沿仅出、复位逻辑隔离、RAM 有条件沿写和组合读，并区分沿前控制、沿后状态和物理残值。 |
| `CK-OPEN-VERIFY` | 验证负责人缺真环境、仿真/构建/smoke、回归、覆盖与相应属性执行。 | 在授权阶段按登记路径和基线取得当前构建与签名执行证据，逐点核对真实采样、比较、终态、覆盖和失败。综合及 formal 仅据各自执行状态报告，保留未执行义务。 |

```yaml
kind: design
dut: txdat
behavior_groups:
  - id: G-TXDAT-ADMIT
    behavior: 原子接受完整任务和两半数据，锁步排队并限制容量
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-ingress
    responsibility: TXDAT 采入口并保持顺序和对齐，任务源负责提供有效稳定事务，父层保证待证
    requirements: [R-TXDAT-INGRESS, R-TXDAT-CAPACITY]
  - id: G-TXDAT-SELECT
    behavior: 空槽时选旧队首或空直装，无候选时保持空闲
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-load
    responsibility: TXDAT 完成选路和装载，物理旁路与归还的直接证据由验证和设计负责人承接
    requirements: [R-TXDAT-LOAD, R-TXDAT-CAPACITY]
  - id: G-TXDAT-DELIVER
    behavior: 低高两拍逐拍接受、受阻整拍保持和高拍结清
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-beat
    responsibility: TXDAT 维护发送槽，DAT 消费者给服务机会，系统进度与响应由父层承接
    requirements: [R-TXDAT-BEAT, R-TXDAT-STALL]
  - id: G-TXDAT-FORMAT
    behavior: 有效拍首部、掩码、损坏和奇校验编码及未映射位隔离
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-header
    responsibility: TXDAT 输出实际位宽编码，协议和消费负责人核实裁剪及缺字段承接
    requirements: [R-TXDAT-HEADER, R-TXDAT-DAMAGE, R-TXDAT-DATA, R-TXDAT-UNUSED]
  - id: G-TXDAT-PRESSURE
    behavior: 四路实时分类及两种入口门限提示
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-pressure
    responsibility: TXDAT 计算导出提示，父层状态源与入口控制方承接合法性、可达性及采纳时点
    requirements: [R-TXDAT-CLASSIFY, R-TXDAT-HINTS]
  - id: G-TXDAT-RECOVER
    behavior: 逻辑复位隔离、取消旧拍和重新接受
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-reset
    responsibility: TXDAT 取消尚未消费拍并隔离残存内容，平台负责复位域，父层处置已消费首拍
    requirements: [R-TXDAT-RESET]
  - id: G-TXDAT-PEER
    behavior: 未证明的父层身份、生产合法域、消费者精度和系统时序
    source: inputs/rtl2spec/TXDAT_document_quality_review.md#open-与限制
    responsibility: 集成、协议及平台负责人提供同版本生产和消费合同，当前仅刻画可观察本地后果
    requirements: [OPEN-BIND-01, OPEN-DOMAIN-01, OPEN-ENV-01]
  - id: G-TXDAT-EVIDENCE
    behavior: 内部物理义务与实际执行证据待补
    source: inputs/rtl2spec/TXDAT_document_quality_review.md#验收范围
    responsibility: 设计与验证负责人关闭必要的内部证据，验证负责人落实真实比较与运行
    requirements: [OPEN-OBS-01, OPEN-VERIFY-01]
requirements:
  - id: R-TXDAT-RESET
    statement: 高有效异步复位优先清发送资格、锁存内容及三个 FIFO 的逻辑占用，取消未消费义务且无回放或应答。已消费拍不可撤回。
    precondition: 平台提供单上升沿时钟。复位断言避开竞争沿并留稳定时间。提示期望限定四路分类为已知 0/1。
    observation: 复位稳定后 io_out_valid=0、io_in_ready=1、两提示为零。释放后无新 A 时无有效旧拍，新 A 的两拍仅匹配新身份。无效载荷不比较，RAM 无阵列复位。
    timing: 在 posedge reset 后且下一 clock 上升沿前采稳定电平。复位高时忽略 A/F。释放本身无事务，下一有效接受沿按空路径运行。
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-reset
    basis: inferred
    next_action: 后续按 CK-RESET 的异步时间点核对空闲、带积压及高低拍受阻前史，半事务系统义务见 OPEN-ENV-01，物理 RAM 见 OPEN-OBS-01。
  - id: R-TXDAT-INGRESS
    statement: 单次 A 原子接受任务和 io_in_bits_data_data 的两个 256 位半块。未握手的沿不新增事务或后续拍义务。
    precondition: 已复位且当前非复位，输入位已知，源端按事务模型及 CK-SOURCE 在等待时保持整笔事务。
    observation: 直接采 io_in_valid、io_in_ready 及 A 沿前的任务和 512 位数据。按接受序号追踪两半与输出任务的对应。
    timing: 只按 clock 上升沿前的稳定样本判定 A，每沿至多一次，可与 F 同沿并独立记账。
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-ingress
    basis: inferred
    next_action: 后续建立公开接受历史和字段快照，对照未接受窗口与接受后排空。源端生产合同见 OPEN-ENV-01。
  - id: R-TXDAT-CAPACITY
    statement: 三个深度 16 FIFO 锁步保存任务与两半。入口 ready 只由 Q 是否为 16 决定，加一个发送槽容纳 17 个未结事务。非空装载优先旧队首，模 16 回卷仍按接受顺序。
    precondition: 从共同复位建立已知历史，采用受阻或给服务机会控制 Q，保持未接受的有效候选。
    observation: 观察满装载沿前 ready=0、沿后 ready=1，非满并发时按身份及不同半块核对排空。物理指针和真实 Q 无独立顶层端口。
    timing: 非复位 Q 后值为 Q 前值加 A 减 L。满时 L 沿无 A/F，最早下一沿接纳候选。非空非满可 A/L 同沿且 Q 不变，槽忙且 Q=0 时 A 入队。
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-ingress
    basis: inferred
    next_action: 后续以齐全事务历史核对第 18 候选、非满替换和跨回卷；物理锁步证据按 OPEN-OBS-01 获取。
  - id: R-TXDAT-LOAD
    statement: 空槽时优先装载非空 FIFO 的旧队首。FIFO 为空且入口有效时空直装，无 FIFO 写和指针推进。无候选时保持无有效拍。
    precondition: 非复位，以沿前待发状态及既有 A/F 历史判定，出端 ready 可任意已知取值。
    observation: 采跨沿 valid 和首拍身份。结合历史区分装载空拍与无候选空窗，L 仅由历史推断。
    timing: 装载沿无 F，沿后才有低拍 valid。空直装 A=L。高拍 F 的沿不能装载下一事务。有积压时再下一沿装载且无 F，此装载沿的后一个沿才可取新低拍。
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-load
    basis: inferred
    next_action: 后续按 CK-LOAD 区分三类窗口及真实高拍 F 后的装载沿，物理旁路见 OPEN-OBS-01。
  - id: R-TXDAT-BEAT
    statement: 每个未取消任务按接受顺序消费低半 dataID=0 和高半 dataID=2 各一次，无交错、丢失、重复或额外响应。掩码和损坏保持两拍义务。高拍 F 结清本地发送。
    precondition: 非复位且已装载事务，完成性观察窗口由消费者实际提供服务机会。
    observation: 沿前有效整拍与 F，沿后 valid 变化，以及接受序号的逐拍结账。排空后无新输入窗口检查无多发，ready 高但 valid 低时无 F。
    timing: 首拍 F 沿后立即呈现高拍，高拍 F 沿后 valid 降低。A 和 F 同沿时分别记账。出端无无条件进度上限。
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-beat
    basis: inferred
    next_action: 后续核对两拍消费顺序及不存在额外有效拍，独立消费者进度合同见 OPEN-ENV-01。
  - id: R-TXDAT-STALL
    statement: 当前拍受阻时保持 io_out_valid 和正文列出的 15 项整拍 payload，后续入口接受及四路分类变化均不污染当前拍。
    precondition: 非复位沿前 io_out_valid=1 且 io_out_ready=0，期间无复位，适用于首拍和次拍。
    observation: 比较有效拍的头部、编号、BE、data、dataCheck、poison 全部输出，而非只比 ID 或数据。首拍已消费后应跟踪新呈现的高拍。
    timing: 受阻沿前和沿后同一拍一致，并保持至该拍 F 沿前。复位取消等待义务。
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-beat
    basis: inferred
    next_action: 后续检查低拍、高拍及首拍消费后立即阻塞高拍的整拍保持。
  - id: R-TXDAT-HEADER
    statement: 有效头部对应同一个已接受任务。tgtID、txnID、homeNID、dbID、resp、traceTag 直传，输出 opcode 为 chiOpcode[3:0]，ccID 为 off[5:4]，dataSource 为 fwdState 三位零扩展至四位。
    precondition: 已知字段经 A 被接受，拍当前 valid=1，位级检查适用。
    observation: 采正文逐字段表对应的实际 io_out_bits_* 端口。chiOpcode 高三位只可核对其对屏蔽的效果，输出 opcode 不提供其原值。
    timing: 两个有效拍均核对头部。沿上取 F 的沿前快照，受阻时按整拍保持。
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-header
    basis: inferred
    next_action: 后续按位宽和接受身份比较两拍。offset、opcode 及 dataSource 的消费者精度和合法域待 OPEN-DOMAIN-01。
  - id: R-TXDAT-DAMAGE
    statement: 有效两拍的 respErr 为 corrupt 左移一位，即 0/2。poison 复制 corrupt 四次，即 0/15。屏蔽时同样适用，损坏不触发本地取消、重试或单独错误事件。
    precondition: 有效拍对应已接受的已知 corrupt，屏蔽或不屏蔽均适用。
    observation: 直接比较 io_out_bits_respErr、io_out_bits_poison、原样 resp 和两拍完成义务。输入 denied 无直接输出观察路径。
    timing: 每个有效拍呈现及 F 沿前均可见，背压时按 R-TXDAT-STALL 保持。
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-header
    basis: inferred
    next_action: 后续核对损坏位正反值与屏蔽独立性，CHI 字段错误语义和粒度见 OPEN-DOMAIN-01。
  - id: R-TXDAT-DATA
    statement: 七位 chiOpcode 为 0x02 且 resp=0，或七位 chiOpcode 为 0x07 时，BE 和 data 全零且 dataCheck 全一。否则 BE 全一并传当前半块，j 位校验为最终输出字节 j 的反异或。
    precondition: 对应有效拍的已接受 opcode、resp 和数据位均已知。0x12/0x17 为仅供本地刻画的低四位别名。
    observation: 在 io_out_bits_be、io_out_bits_data、io_out_bits_dataCheck 直接比较 32、256、32 位。字节 j 取 data[8*j+7:8*j]，j 为 0..31，独立核对错误字段。
    timing: 两拍皆按锁存任务选择和格式化。屏蔽仍有有效拍及正常 F 时序。
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-data
    basis: inferred
    next_action: 后续按原始接受数据分别推导高低半及逐 lane 校验，核对全宽别名，合法性与独立预期见 OPEN-DOMAIN-01。
  - id: R-TXDAT-UNUSED
    statement: 正文未留存清单中的 88 项任务字段无本地接受、装载、有效 DAT 或提示效果。off[3:0] 留存但无可见 DAT 映射。任务 opcode 及 mshrTask 分别独立于发送操作码和实时分类。
    precondition: 可比较的本地已知位历史，除待对照字段外，任务保留字段、数据、分类、握手驱动和复位历史等价。
    observation: 比较公开入口握手、两提示、有效整拍和时序。非影响只适用于本地可观测结果。
    timing: 比较对应组合稳定点、沿前及沿后有效样本。无效拍载荷无行为约束。
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-ingress
    basis: inferred
    next_action: 后续维持逐字段宽度/存在性对账，结合 OPEN-DOMAIN-01 追踪未导出字段需不需要父层承接。
  - id: R-TXDAT-CLASSIFY
    statement: '路 1/2 贡献为 v AND (m ? t2 : c1)，路 3/4 为 v AND t2 AND (c1 OR m)。贡献总和取低两位，四中折为零，无效路及未读位不贡献。'
    precondition: 每路 v、m、c1、t2 分别为该路已知的 valid、mshrTask、channel[1]、txChannel[2]。参考 Q 根据复位后历史构造。
    observation: 在固定参考 Q 下从两个真实提示观察分类后果，无逐路内部贡献读口。
    timing: 状态输入到提示实时组合传播，无需入口接受、装载或输出消费。
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-pressure
    basis: inferred
    next_action: 后续核对两组逐路行为、无效/未读位和四路折返，父层状态可达见 OPEN-ENV-01。
  - id: R-TXDAT-HINTS
    statement: 五位 S 为逻辑 FIFO Q 加截断贡献，排除发送槽。MSHR 提示为 S>13，SinkB 提示为 S[4]。提示不门控本地 ready，也无提示确认或 credit 协议。
    precondition: Q 为已知历史推导的 0..16 且分类已知。固定 Q 可独立改变分类。
    observation: 直接观察 io_toReqArb_blockMSHRReqEntrance、io_toReqArb_blockSinkBReqEntrance 与 io_in_ready。比较 S 为 13/14 和 15/16，Q=13 的三中至四中折返及零贡献下槽释放对照。
    timing: 改分类后在下个沿前的组合稳定点观察，Q 的变化在出入队沿或复位后反映。高拍 F 至下一装载之前不因槽归还而改变 Q。
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#p-pressure
    basis: inferred
    next_action: 后续从公开历史复建 Q 并核对门限，取得 OPEN-ENV-01 的父层提示采纳和采样条件。
  - id: OPEN-BIND-01
    statement: 当前真实父层实例、任务和状态生产者、DAT 与提示消费者、平台连接及外部闭包溯源待核实。
    precondition: 本次五文件为 public-292ba8ef6 的 provided 快照，历史层次样本为 public-e716c7658。
    observation: 在同版本父 RTL 或生成层级中追踪实际实例路径、驱动及消费赋值，对照基线与随附闭包收据。
    timing: 在父层绑定、合法域和集成签核前确认，当前只使用五文件本地行为。
    source: inputs/rtl2spec/TXDAT_document_quality_review.md#open-与限制
    basis: open
    next_action: 由集成或交付负责人补同 commit、DefaultConfig 的父层、编译输入/收据及连接审查。旧层次和新证据出现差异时保留两侧原件及影响。
  - id: OPEN-DOMAIN-01
    statement: CHI 独立语义、合法字段组合及消费者需要的字段和精度尚未证明。包括全宽 opcode、offset 单位/对齐、ID、dataSource、未留存字段、数据掩码、校验与损坏编码。
    precondition: 需要把已刻画的位级行为用于协议合法域，或要关闭截断、零扩展及缺字段限制。
    observation: 依据版本化规范与消费者实际读取及重拼接路径核对所需信息。当前 DAT 导出只能直接比较现有位，窄端口不能定义协议期望。
    timing: 独立条款应明确适用前态、有效条件以及每拍或每事务的义务，取得前保留有疑问的字段域。
    source: inputs/rtl2spec/TXDAT_design_document_zh.md#开放项-1
    basis: open
    next_action: 由协议和设计负责人提供适用 CHI 版本条款、合法组合与同版本接口合同，逐项确认必需位和承接方并核准正反例；若有冲突保留合同条款与本地 RTL 的两侧证据。
  - id: OPEN-ENV-01
    statement: 父层源端持有条件、四路编码及并发可达、提示采纳、消费者服务、复位/CDC 和已消费首拍后的系统处置待确认。
    precondition: 需要从本地已知位和有界运行扩展到同版本父层或系统轨迹。
    observation: 用父层生产和消费赋值、调度和平台合同及相应轨迹，确定可达状态、服务与复位交互。
    timing: 确认源阻塞期限、提示采纳时点、ready 服务窗口、复位传播与解除条件以及半事务处置时序。
    source: inputs/rtl2spec/TXDAT_document_quality_review.md#open-与限制
    basis: open
    next_action: 由父层和平台负责人提供同版本调度、提示使用、复位和服务合同，核对四路同中、消费中断及半事务连续性。
  - id: OPEN-OBS-01
    statement: 精确占用、装载和归还、物理 RAM 写使能与残值、各 FIFO 指针行为仍缺直接观察证据。
    precondition: 验收需要证明内部物理义务，公开历史和输出只能验证外部后果。
    observation: 顶层没有独立 L、Q、RAM 或资源归还信号。通过同基线授权 bind 或结构/属性证明查阅内部读写者。
    timing: 界定复位稳定点、A/L 前后和第二拍消费前后，区别沿前写使能与沿后状态。
    source: inputs/rtl2spec/TXDAT_document_quality_review.md#open-与限制
    basis: open
    next_action: 验证与设计负责人确定必要内观范围，批准同基线 bind 或结构证明并保存源码关联、属性及适用的观测证据。
  - id: OPEN-VERIFY-01
    statement: 当前要求理解缺少原生运行、逐条实际比较及覆盖执行证据，独立 expected 仍受相应 OPEN 条件限制。
    precondition: 进入已授权的构建、验证或硬件签核阶段。
    observation: 当前构建身份与登记范围、真实执行结果、实际比较、结账、覆盖以及失败复核工件。
    timing: 由后续阶段按当前配方及基线执行并与退出约定逐项对账。
    source: inputs/rtl2spec/TXDAT_document_quality_review.md#未执行验证
    basis: open
    next_action: 由验证负责人后续建立原生包、环境、比较和覆盖，取得当前签名运行与证据后复审。
checkpoints:
  - id: CK-INGRESS
    requirement: R-TXDAT-INGRESS
    stimulus: 呈现互异任务与半块，含无效入口和有效但未接受窗口
    observation: 对照沿前入口握手、完整输入和实际消费
    comparison: 用接受序号记每笔两拍，确认未接受窗口无新增义务
  - id: CK-SOURCE
    requirement: R-TXDAT-INGRESS
    stimulus: 有限满等待后连续放行，另测在允许接受前复位
    observation: 连续沿前记录入口 valid、ready、任务和数据
    comparison: 比较首个等待快照与后续候选，核对同一 offer 在首个允许沿接受或在复位时取消
  - id: CK-CAPACITY
    requirement: R-TXDAT-CAPACITY
    stimulus: 填满 17 笔，放行前项，另外构造非满并发并跨回卷
    observation: 记录沿前和沿后 ready、接受与消费历史
    comparison: 以 Q 和 FIFO 次序模型核对满出不入、回卷及两半对齐
  - id: CK-LOAD
    requirement: R-TXDAT-LOAD
    stimulus: 构造无候选、空直装和非空旧队首装载
    observation: 采装载沿前后 valid 和有效首拍身份
    comparison: 用接受与消费历史核对空拍、最早呈现和旧队首优先
  - id: CK-WAIT-COVER
    requirement: R-TXDAT-LOAD
    stimulus: 制造无候选、积压装载间隙、满等待
    observation: 采沿前 valid 和 ready 及参考历史
    comparison: 用 CK-LOAD 和 CK-CAPACITY 判别窗口，等待分箱本身无需握手
  - id: CK-BEATS
    requirement: R-TXDAT-BEAT
    stimulus: 放行低高拍，安排独立并发接受并最终排空
    observation: 采沿前有效拍与 F 及沿后 valid 和有效编号
    comparison: 逐身份核对低高拍和状态推进，检查无额外拍
  - id: CK-STALL
    requirement: R-TXDAT-STALL
    stimulus: 分别受阻低拍与高拍，含首拍消费后立即阻塞高拍
    observation: 采受阻沿前后和其后的完整有效拍
    comparison: 核对当前拍的有效性与整拍保持
  - id: CK-HEADER
    requirement: R-TXDAT-HEADER
    stimulus: 比较不同 ID、高低偏移位、操作码高位、前递状态与跟踪位
    observation: 采两拍有效头部各字段
    comparison: 以接受字段按映射逐项比较
  - id: CK-DAMAGE
    requirement: R-TXDAT-DAMAGE
    stimulus: 交叉损坏位、屏蔽及非屏蔽
    observation: 采两拍 respErr、poison 和 resp
    comparison: 以接受损坏位核对编码和两拍义务
  - id: CK-DATA
    requirement: R-TXDAT-DATA
    stimulus: 覆盖全宽操作码及响应分区与低四位别名，屏蔽样本两半各含奇数个置位的字节
    observation: 采两拍有效 BE、数据和校验
    comparison: 按接受的操作码和响应预测掩码，以屏蔽后的期望字节核对每个 lane 的奇校验
  - id: CK-UNUSED
    requirement: R-TXDAT-UNUSED
    stimulus: 成对改变未留存字段或 off 低位
    observation: 对比握手、有效输出、提示和时点
    comparison: 在等价历史下比较本地公开轨迹
  - id: CK-CLASSIFY
    requirement: R-TXDAT-CLASSIFY
    stimulus: 固定 Q，单独翻转命中路的 valid，逐路及分组改变分类，覆盖三中至四中
    observation: 组合稳定且下一沿前记录两提示和受阻的完整有效 DAT 拍
    comparison: 用分类真值表及模四结果核对提示，与 CK-STALL 共用整拍清单核对 DAT 隔离
  - id: CK-HINTS
    requirement: R-TXDAT-HINTS
    stimulus: 穿越两阈值并比较同占用的槽释放窗口
    observation: 采两提示和入口 ready 的组合稳定值
    comparison: 用历史 Q 与分类贡献对照阈值和本地准入解耦
  - id: CK-RESET
    requirement: R-TXDAT-RESET
    stimulus: 在空闲、满且低拍受阻、积压且高拍受阻时异步复位
    observation: 下一沿前采 valid、ready、提示，随后采释放与新事务
    comparison: 撤销旧账本未消费义务，核对无重放及新身份隔离
  - id: CK-OPEN-BIND
    requirement: OPEN-BIND-01
    stimulus: 待取得同版本父层及闭包收据
    observation: 实例及生产/消费、复位连接
    comparison: 集成交付负责人按 commit 和 DefaultConfig 对账后复审
  - id: CK-OPEN-DOMAIN
    requirement: OPEN-DOMAIN-01
    stimulus: 待取得独立的 CHI 与消费者条款
    observation: 字段位宽、合法组合与实际读者
    comparison: 协议和设计负责人核准适用域及正反例后复审
  - id: CK-OPEN-ENV
    requirement: OPEN-ENV-01
    stimulus: 待取得父层调度与平台约束
    observation: 源保持、服务、提示采纳、四路可达与复位轨迹
    comparison: 父层和平台负责人按当前合同与轨迹核对半事务和进度
  - id: CK-OPEN-OBS
    requirement: OPEN-OBS-01
    stimulus: 待确认物理义务与获批观察路径
    observation: 三 FIFO 读写控制、占用、L 和槽释放
    comparison: 设计和验证负责人取得同基线结构或属性证据后对账
  - id: CK-OPEN-VERIFY
    requirement: OPEN-VERIFY-01
    stimulus: 待实施登记环境与真实包
    observation: 运行身份、当前比较、完成、覆盖与复核工件
    comparison: 验证负责人逐要求按退出约定对账后复审
```


## 2026-11-16 骨架记录（历史）

# TXDAT — Design spec

状态：草稿，待设计确认。基线：由工程 ucv.json 继承。

## 职责与上下游

TODO

## 接口、配置与合法输入

TODO

## 行为要求、时序与并发

为每条要求分配稳定 ID；记录 reset/redirect/异常及不变量。

## 依据与待确认问题

TODO：规格来源、设计 owner 与 review 结论。
## 切分与硬件绑定（2026-11-16）

逻辑身份：`l2/txdat`；生成 top：`TXDAT`。

源码位置：`XSCache/src/main/scala/coupledL2/TXDAT.scala:34`。

实例样本：`XSTop.core_with_l2.l2top.inner_l2cache.slices_0.txdat`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
