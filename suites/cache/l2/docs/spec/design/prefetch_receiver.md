

## 跨基线复用范围

本工程绑定 `public-9b0eeb0a5 / DefaultConfig`。以下正文保留 `public-292ba8ef6` 上 `task-000090` 的原始规格及结论。两个基线的 `PrefetchReceiver.sv` 仅首行生成器版本注释不同，顶层与原生构建选项一致。复用仅覆盖该叶级 RTL，父级行为和产品合同仍需独立确认。

原任务全选 31 PASS，原始行覆盖率 3/5（60%），验证结论为 **INCOMPLETE**，保留 7 项未确认要求。该覆盖率来自旧任务。原件哈希、收据及用例映射见[来源清单](../../../manifest/prefetch_receiver.json)。

# prefetch_receiver 设计规格

## 本轮对象与输入盘点

本轮对象为 `dut:l2/prefetch_receiver`，DUT 键为 `prefetch_receiver`，稳定模块 ID 为 `M-689ee6454274`，生成 RTL top 为 `PrefetchReceiver`，`ucv.json` 登记的 Python 导出名为 `PrefetchReceiverDut`。适用基线为 `public-292ba8ef6 / DefaultConfig`，香山提交为 `292ba8ef6aa8095595a480d08030cbfbd1947259`。身份与基线分别由 `workspace.json`、`ucv.json`、`INPUT-PROVENANCE.json`、`inputs/context/assignment.md` 和 `inputs/context/baseline.json` 交叉核对。闭包记录为单文件，供给文件头记录 CIRCT `firtool-1.149.0`。

外层 schema2 `workspace.json` 登记的 Chisel 声明位于 `XSCache/src/main/scala/coupledL2/prefetch/PrefetchReceiver.scala:36`，现行绑定记录中的父实例为 `Prefetcher.pfRcv`，实例路径为 `XSTop.core_with_l2.l2top.inner_l2cache.prefetcher.pfRcv`。`inputs/context/current_design_spec.md` 中的 `public-e716c7658 / DefaultConfig` 和其单核、CHI E.b、OpenLLC 及生成选项来自历史绑定样本。当前单文件闭包提供叶级端口和赋值证据。父级连线、采样和接受规则仍需当期证据。

受理的 RTL2Spec 使用 `Generic` 与 `provided` 标记，以 `pyslang 9.1.0` 对供给的单文件建档，宏和参数覆盖均为空。其 `source_baseline` `5b5c248a6b03a28576c3d4d33e26afba49f6bfb3407ef474b5b212f41dc4331c` 标识该文档取证输入集合。项目构建身份以 `public-292ba8ef6 / DefaultConfig` 的派工和闭包记录为准。

### 受控工程入口

| 检查项 | 实际记录 |
| --- | --- |
| 当前 ToffeeUT 工程 | `UTProject(inspect)` 返回 `project=ut_project`、`testbench=prefetch_receiver`、`bench=.`、`document_mode=provided`。 |
| 骨架结果 | `UTProject(scaffold)` 返回 `ok=true`、`adopted=false`、`preserved=[]`，绑定 `workspace.ut_project`，生成独立工程骨架。 |
| 工作流实际入口 | `ut_project/workspace.json` 为 schema2，登记根 fixture `conftest.py`、环境 `env/__init__.py` 和测试目录 `tests`，均相对于 `ut_project`。`ut_project/pytest.ini` 的 `testpaths` 为 `tests`。fixture、环境与用例在后续阶段实现。 |
| 工作流规格路径 | 盘点中的 `docs/spec/design/prefetch_receiver.md` 和 `docs/spec/verification/prefetch_receiver.md` 均相对于 `ut_project`。前者解析为本阶段规定产物 `ut_project/docs/spec/design/prefetch_receiver.md`。 |
| 外层 ucv4xs 入口 | 外层 `workspace.json` 原有 `testbenches/prefetch_receiver/env.py`、`testbenches/prefetch_receiver/tests` 与根 `conftest.py`。该环境与 smoke 是接入占位。外层 `docs/spec/design/prefetch_receiver.md` 的摘要与受理 RTL2Spec 设计原件一致。保留外层登记和原件，后续 ToffeeUT 实现使用当前已登记的 `ut_project`。 |
| 原生构建输入 | `ucagent-ut.yaml` 登记 `inputs/rtl/PrefetchReceiver.sv` 和 top `PrefetchReceiver`，附加文件、include 目录与宏均为空，`timing=false`。本阶段的盘点与后续原生构建证据分别验收。 |

### 受理材料与指纹

- `ut_project/results/input_inventory.json` 记录实际供给的 RTL 文件及两份 `ut_documents`。`inputs/rtl/PrefetchReceiver.sv` 共 18 个物理行，SHA-256 为 `5ed9a74b51099d8684c70c98b1dcdef1740c1a3dfe5d7c3e014404588f8af4b9`，与 `INPUT-PROVENANCE.json`、捕获副本和证据 manifest 的 RTL 摘要一致。
- `inputs/rtl2spec/validation.json` 的九项工件摘要与本工作区原件逐项一致，其签名字段与来源记录的 `validation_signature` 一致。本次核对覆盖文件字节和记录字段。收据中的 `semantic_proof`、`simulation`、`formal` 均为 `Unrun`。
- 查阅设计原文、文档质量复核、`semantic_review.json`，以及 `evidence/` 下的原始和预处理 RTL、`manifest.json`、`source_map.json`、`ports.csv` 与 `ports.md`。语义复核绑定当前文档与 manifest 摘要，原始与预处理视图的有效行同号，端口声明位于第 3 至 10 行，四条连续赋值位于第 13 至 16 行。实际 manifest SHA-256 为 `e13521fa8784c6e93eb715315530947743c073d13b4c1f56a50f5b65ed21f5e6`，与收据和质量复核一致。受理正文附录 C 的 RTL 证据行将 manifest 摘要写成了 RTL 摘要，取证以原件和收据为准。
- `inputs/context/` 下五份派工、基线、设计草稿、验证草稿及 testbench README 的摘要均与 manifest 对应的 `related_sources` 一致。它们用于工程绑定、历史状态和责任定位。独立产品行为依据仍缺，`P-VALID`、`P-ADDRESS`、`P-SOURCE` 是来自供给 RTL 的候选行为（`inferred`）。

## 叶级责任与稳定采样

当前组合叶模块无可覆盖的 RTL 参数。地址输入为 64 位，标签输出为 32 位，组索引输出为 10 位，来源输入与输出各 5 位。两个控制输入和请求有效输出各 1 位。下列端口均为无符号，向量均为单一 packed 维度。参考 `inputs/rtl/PrefetchReceiver.sv` 第 3 至 16 行及 `inputs/rtl2spec/evidence/ports.csv`。

| 方向 | 精确端口 | 位宽 | 叶级可驱动或观察内容 |
| --- | --- | ---: | --- |
| 输入 | `io_enable` | 1 | 集成侧实时使能 |
| 输入 | `io_recv_addr_valid` | 1 | 上游入口有效声明 |
| 输入 | `io_recv_addr_bits_addr` | 64 | 上游地址位向量 |
| 输入 | `io_recv_addr_bits_pfSource` | 5 | 上游来源编码位向量 |
| 输出 | `io_req_valid` | 1 | 当前请求资格，二态控制仅双高时为 1 |
| 输出 | `io_req_bits_tag` | 32 | 当前地址 `[47:16]` |
| 输出 | `io_req_bits_set` | 10 | 当前地址 `[15:6]` |
| 输出 | `io_req_bits_pfSource` | 5 | 当前输入来源原样透传 |

驱动完整已知二态向量，允许组合传播稳定后，在同一观察窗口记录输入和全部四个输出。每个样本都比较三个载荷字段，含请求有效为低的样本。地址 `[63:48]` 与 `[5:0]` 在当前实现中无输出影响。相邻稳定窗可独立更换输入，控制撤销或重开后比较当前载荷。传播瞬态、物理字段到达次序和父级采样边沿均超出该观察窗口的证据范围。输出 X/Z 在已知稳定输入下如能观测到，按比较失败处理。

完整叶模块只有连续赋值，接口没有时钟、复位、ready、响应或错误端口。叶级没有存储和在途条目。排队、仲裁、背压、flush、重放、接受及响应消费在叶级无对应事件，等待、空选择和握手完成也无叶级分箱。稳定样本以同窗四项输出比较结清。可直接施加的二态位型属于叶级结构激励，产品准入与生产可达性由 `OPEN-CONTRACT-01` 跟踪，实际集成交接由 `OPEN-PARENT-01` 跟踪。

### 父级结构与生产者边界

`workspace.json#L17-L33` 登记了当前基线的 `Prefetcher.pfRcv` 及完整实例路径。下表引用操作者对同基线的定位与结构说明。受理 RTL 只有叶文件，父级和生产者原文未随本轮提供。这些定位供集成侧取证使用，产品语义和实际事件继续待确认。[当前版本实例绑定](../../../manifest/prefetch_receiver.json) (L17) · [操作者旁证记录](../../../manifest/prefetch_receiver.json) (public-292ba8ef6-父级结构旁证)

| 交接 | 操作者提供的结构定位 | 待确认的规则或现象 |
| --- | --- | --- |
| 生产与上游入口 | `PrefetcherWrapper.sv:441–453,757–776` 连接 L1 stream/stride、Berti、SMS，并将地址高 16 位补零。路径经 `MemBlock.sv:23681–23685`、`XSCore.sv:5376–5381`、`XSTile.sv:1357–1362`、`L2Top.sv:2240–2245`、`CoupledL2.sv:2882–2884` 到达 L2。 | 补零只描述所指生产路径，待核对产品地址范围、单位、对齐、其他生产路径及消费者所需地址精度。叶级低 6 位无输出影响，系统对齐须由合同确认。 |
| 来源生成 | `Arbiter3_L2PrefetchReq.sv:17–26` 与 `MutiLevelPrefetchFilter.sv:8311–9129` 给出的 16 路来源结构上界为 `{0x0A,0x0B,0x0C,0x0E,0x11}`，依次对应 `MemReqSource` 的 SMS、Stream、Stride、Berti 和 Unknown fallback。端口名中的 `pfSource` 承载五位原值，`PfSource` 是另一套枚举。 | 各码在合法生产历史中的实际可达性、fallback 的适用条件及合法性、其他码的外部处置仍待独立合同及产消证据。叶级四种门控下仍扫描全部 32 个二态位型。 |
| 父级采样与复位 | `Prefetcher.sv:547–569` 指向两级随 valid 捕获、复位清 valid 以及使能的复位值为 1。 | 核对两级各自的采样沿、有效条件、有效时载荷配对、无效期间保持、复位隔离及首笔恢复。叶级稳定输出只提供交接面的资格与载荷。 |
| 父级选择与实际交付 | `Prefetcher.sv:515–544,1647–1814` 指向 `pfRcv` 优先送入由 `set[1:0]` 选定 bank 的 `OverwriteQueue`。 | 分别取证仲裁选择、目标 bank 的实际入队接受、竞争或覆盖的后果，以及后续消费者收到和消费同一请求的事件。时序、保持及交付保证依当前集成合同。 |

## 主要风险与覆盖目标

- **资格和载荷耦合**。检查门控完整真值表、使能与入口有效各自的撤销和恢复、低 valid 下的载荷更新，避免只在有效样本比较载荷而漏掉错误清零或冻结。
- **地址边界和来源截断**。检查地址位 `5/6`、`15/16`、`47/48` 两侧及忽略位，核对两个输出字段完整位宽和所有来源编码。全编码扫描提供叶级结构覆盖，产品合法性仍待确认。
- **同窗采样和历史残留**。在相邻样本同时更新控制、地址和来源，观察当前向量决定的输出。对照检查器应检出错误门控、切片偏移、来源改写及旧载荷。只有满足采样前提并通过相应比较的样本进入功能覆盖。输出错误仍保留为失败。
- **静态与动态证据混淆**。受理的设计文档和语义复核用于追溯来自 RTL 的结构观察与候选行为。独立 expected 的产品来源、合法域和当前原生运行分别建立证据。

[覆盖策略](../../../manifest/prefetch_receiver.json)和 `ucagent-ut.yaml` 规定原生覆盖门槛为 **line 99%、branch 99%、toggle 90%**。功能覆盖默认目标为**每个正权重的组、点和交叉各 100%**，验证合同明确另定的目标按该条款执行。四类功能分箱的采样条件和检查归属见本规格下文。

归档全量及同构建定向的原生数据都有行与翻转计数。行计数来自导出 wrapper，供给叶级四条赋值无各自的行计数，逐行处置见已有原生审阅。分支在该精确构建中为 `not_collected`，有效百分比为空。操作者使用 Verilator 5.020 对供给叶 RTL 和实际 wrapper 进行生成复核，得到 line 和 toggle 计数器、零个 branch 计数器。同工具的 if/else 正对照在启用覆盖时生成分支计数，关闭覆盖的对照无计数，Verilator 5.052 的生成记录结果一致。该证据支持对此构建的分支采集适用性判断。显式 99% 目标的正式适用裁定、当前全量发布及对应 Checker 路径仍在 `OPEN-EXEC-01`，分支无可供引用的计数 selector。[原生覆盖审阅](../../../manifest/prefetch_receiver.json) (原生覆盖与全量发布复核) · [Verilator 5.020 记录](../../../manifest/prefetch_receiver.json) (L30) · [Verilator 5.052 记录](../../../manifest/prefetch_receiver.json) (L30)

## 未决项与退出条件

| 未决 ID | 影响 | 承接与关闭证据 |
| --- | --- | --- |
| `OPEN-CONTRACT-01` | 产品资格规则、地址单位与准入、对齐、来源编码可达性、fallback 及其他非法值的处置、独立预期仍未确认。 | 产品或接口负责人提供现行版本合同、编码表和可独立核对的 expected，核对操作者所指生产者约束的适用范围。 |
| `OPEN-PARENT-01` | 叶级稳定观察缺少父级两级捕获、复位隔离、优先选择与目标 bank 实际接受、后续交付和消费证据。 | 集成侧核对当前基线父级原文及对端，并取得逐事件观察与复位恢复轨迹。 |
| `OPEN-X-01` | 本轮叶级结构范围为已知二态，系统四态语义和比较规则仍未确认。 | 接口负责人提供四态约定，验证侧取得能区分 X/Z 的未知控制、载荷和采样证据。 |
| `OPEN-EXEC-01` | 已有叶级构建及已签名运行。当前完整选择的重新发布、分支目标适用性与当前原生覆盖验收待处理。综合、断言编译及 formal 留待适用范围和证据确认。 | 引用已有回执及原生交接清单。由覆盖策略负责人和操作者裁定分支适用及发布路径，取得当前全量与相关审阅。适用的综合、断言与 formal 各自取得工件。 |

本阶段以来源、行为组、要求、检查点、覆盖适用范围与未决项的逐项复核退出。覆盖缺口须追到缺要求、缺用例、缺观察或有可复核依据的不适用范围。当前叶级验证证据及后续签核职责见下文的规格复核记录。

本轮允许据实交付验证报告并披露未完成范围。报告绑定实际源码指纹、构建、用例选择、种子和结果，保留真实 FAIL、ERROR、XFAIL、XPASS、SKIP 与相关证据。硬件签核单独判定，需要独立确认的必验合同、实际合法激励、逐字段比较与完成义务、适用覆盖和缺口复核，任何必验缺项保持 INCOMPLETE，真实设计失败保持 FAIL。输入盘点、文档受理、结构核对与设定目标的信用限于本阶段。

## 功能要求与证据依据

供给 RTL 第 3 至 10 行、端口表八条记录与 RTL2Spec 附录 A 一致。第 13 至 16 行分别给出资格、标签、组索引和来源的唯一驱动，和设计正文的 `P-VALID`、`P-ADDRESS`、`P-SOURCE` 及 `semantic_review.json` 的三条行为记录对应。`workspace.json` 的 `binding` 定位 `Prefetcher.pfRcv`，派工与基线记录确定本轮身份。`control` 由集成侧提供，`ingress` 由上游提供，叶级监视器可读取完整 `egress`。当前闭包的可观察面到这四个输出为止，父级实际读写关系、采样时机、接受与消费规则见 `OPEN-PARENT-01`。

`confirmed` 需要可追溯到启动时已受理、内容未变且适用于当前基线的独立产品合同。受理设计文档、质量复核、结构化语义复核和端口表均派生自供给 RTL，只支持 `inferred` 的候选关系和可观察性。派工约束和历史设计草稿提供身份、证据要求与已知缺口。当前没有可将三项候选升级为 `confirmed` 的产品条款。可用候选关系度量实现一致性，正确性 oracle 仍须从独立产品合同建立。

两控制位各取 0 或 1，地址可驱动任意 64 位二态位型，来源可驱动 0 至 31。驱动完整输入并等待组合传播稳定，在同一窗口记录输入快照和全部四个输出。这里的合法前提限于叶级可编码的结构激励。产品地址域、对齐、合法来源、异常处置和生产可达性由 `OPEN-CONTRACT-01` 跟踪。

沿用三项稳定行为 ID。`FC-CONCURRENT` 将相邻稳定窗的控制和载荷更新共同追溯到三者。例如按 `(io_enable, io_recv_addr_valid)` 依次驱动 `11 → 01 → 11 → 10 → 11`，每次替换地址与来源，使标签、组索引和来源都与上一窗可区分。逐窗观察全部四个输出。撤销窗仍检查当前载荷，恢复窗检查恢复时的输入，期间无排队、重放或旧载荷保持。此序列描述待执行的稳定窗口比较。传播瞬态、物理到达先后和父级采样需各自的证据。

```yaml
kind: design
dut: prefetch_receiver
behavior_groups:
  - id: FC-VALID
    behavior: 当前使能与入口有效共同决定请求资格
    source: 'inputs/rtl2spec/PrefetchReceiver_design_document_zh.md#L90-L104'
    responsibility: 集成侧提供实时使能，上游声明入口有效，叶级呈现稳定请求资格。产品门控规则见 OPEN-CONTRACT-01，父级 valid 捕获、实际接受及交付见 OPEN-PARENT-01。
    requirements: [P-VALID]
  - id: FC-ADDRESS
    behavior: 从当前 64 位地址呈现标签与组索引，切片外位无可观察影响
    source: 'inputs/rtl2spec/PrefetchReceiver_design_document_zh.md#L106-L120'
    responsibility: 上游产生地址位向量，叶级在高低资格下呈现完整导出字段。产品地址域及消费者精度分别由 OPEN-CONTRACT-01 和 OPEN-PARENT-01 跟踪。
    requirements: [P-ADDRESS]
  - id: FC-SOURCE
    behavior: 在所有已知门控组合下按位呈现当前来源
    source: 'inputs/rtl2spec/PrefetchReceiver_design_document_zh.md#L122-L136'
    responsibility: 叶级呈现当前五位原值。操作者提供的生产来源上界、协议编码、各码可达性与 fallback 处置由 OPEN-CONTRACT-01 跟踪。
    requirements: [P-SOURCE]
  - id: FC-CONCURRENT
    behavior: 撤销和重开期间，四个稳定输出跟随各窗的当前控制及载荷
    source: 'inputs/rtl2spec/PrefetchReceiver_design_document_zh.md#L387-L399'
    responsibility: 叶级组合呈现，无在途条目或跨窗保持。集成侧承接父级的捕获、复位隔离、实际入队及后续交付。
    requirements: [P-VALID, P-ADDRESS, P-SOURCE]
  - id: G-CONTRACT
    behavior: 产品准入域、独立结果和非法输入处置待确认
    source: 'inputs/rtl2spec/PrefetchReceiver_document_quality_review.md#L39'
    responsibility: 产品和接口负责人提供当前基线的独立合同，确认上游约束与消费所需字段。叶级直接驱动限于可编码结构激励。
    requirements: [OPEN-CONTRACT-01]
  - id: G-PARENT
    behavior: 两级 valid 捕获与载荷配对、优先选择、目标 bank 接受、后续交付消费及复位隔离待确认
    source: 'inputs/rtl2spec/PrefetchReceiver_document_quality_review.md#L40'
    responsibility: 集成验证沿当前 Prefetcher.pfRcv 绑定取得生产者和消费者证据。叶级仅观察资格和载荷。
    requirements: [OPEN-PARENT-01]
  - id: G-X
    behavior: 未知控制和载荷的系统许可、传播与采样比较约定待确认
    source: 'inputs/rtl2spec/PrefetchReceiver_document_quality_review.md#L41'
    responsibility: 接口负责人定义四态契约，验证侧取得能分辨 X/Z 的观察。当前叶级计划使用已知二态结构激励。
    requirements: [OPEN-X-01]
  - id: G-EXEC
    behavior: 当前基线的构建、运行、属性与覆盖证据待取得
    source: 'inputs/rtl2spec/PrefetchReceiver_document_quality_review.md#L42-L56'
    responsibility: 按登记入口复核绑定源、构建和实际选择的签名证据。当前全量与分支适用性待处理，综合及属性按适用范围取证。
    requirements: [OPEN-EXEC-01]
requirements:
  - id: P-VALID
    statement: >-
      当前使能与入口有效共同决定请求资格。按使能、入口有效的顺序，00、01、10 输出低，11 输出高。
      地址和来源变化不影响资格。从双高撤销任一控制时资格变低，两路恢复双高时重新呈现当前输入的请求资格及载荷。
    precondition: >-
      完整输入向量为已知二态并在观察窗稳定。两个一位控制独立取值，撤销和恢复各从相应的稳定前窗开始，
      允许地址和来源在相邻窗口间随控制一同更新。
    observation: >-
      记录 io_enable、io_recv_addr_valid 与 io_req_valid，覆盖四种控制组合，并在固定控制时改变载荷以验证资格独立性。
      各窗同步观察 io_req_bits_tag、io_req_bits_set、io_req_bits_pfSource，
      以区分低 valid 下的当前载荷及恢复后是否误用旧载荷。
    timing: 每个输入向量传播稳定后观察本窗结果。稳定输出资格由当前控制决定。叶级无时钟边沿或跨窗延迟交付义务。
    source: 'inputs/rtl2spec/PrefetchReceiver_design_document_zh.md#L90-L104'
    basis: inferred
    next_action: 获取当前基线独立的资格条件、撤销与恢复条款，关联 OPEN-CONTRACT-01，再确认 expected 与适用域。
  - id: P-ADDRESS
    statement: >-
      当前地址的 [47:16] 映射为 32 位标签，[15:6] 映射为 10 位组索引。
      地址位 16、47 分别映射到标签位 0、31，位 6、15 分别映射到组索引位 0、9。
      位 5 与 48 位于切片外。单独改变 [63:48] 或 [5:0] 不影响四个输出。控制与来源不改变地址字段映射。
    precondition: >-
      改变完整已知的 64 位地址，覆盖 5/6、15/16、47/48 边界、全零、全一及逐位独热。
      四种控制组合均可施加，判断忽略位的影响时固定其他输入。
    observation: >-
      同窗读取 io_recv_addr_bits_addr、io_req_bits_tag、io_req_bits_set 和 io_req_valid，
      在高、低 valid 下逐位比较完整标签及组索引。检查忽略位时固定其余输入，并对照两个窗口的全部四个输出。固定地址改变控制或来源时，比较两个完整地址字段以验证其独立性。
    timing: 每次替换地址并传播稳定后读取本窗字段。相邻窗口允许同时更新控制与载荷，低 valid 下字段仍随当前地址更新。
    source: 'inputs/rtl2spec/PrefetchReceiver_design_document_zh.md#L106-L120'
    basis: inferred
    next_action: >-
      获取现行地址域、单位、对齐和标签及索引划分的产品依据，并核对消费者是否需要叶级未导出的地址位，
      追踪 OPEN-CONTRACT-01 与 OPEN-PARENT-01。
  - id: P-SOURCE
    statement: >-
      当前 5 位来源按位透传，无截断、重编码、筛选或默认值。控制不改变来源透传，来源变化不改变请求资格或地址字段。
    precondition: 完整输入为已知二态。独立驱动 5 位来源编码 0 至 31，并组合两控制位的四种取值。
    observation: 在高、低 valid 下比较同窗 io_recv_addr_bits_pfSource 与 io_req_bits_pfSource 的全部 5 位。固定地址和控制扫描来源，并观察资格和地址字段的稳定值。
    timing: 在本窗传播稳定后读取。控制撤销期间及恢复窗口仍输出当时输入的来源。
    source: 'inputs/rtl2spec/PrefetchReceiver_design_document_zh.md#L122-L136'
    basis: inferred
    next_action: 获取当前版本产品来源编码表、透明传递规则及未分配编码的处置，追踪 OPEN-CONTRACT-01。
  - id: OPEN-CONTRACT-01
    statement: 当前基线的独立产品预期、资格规则、地址单位与合法域、对齐、来源编码、单码生产可达性及 fallback 与非法值处置待确认。
    precondition: 要将叶级可编码向量用于产品正确性判定，须确认上游生产约束与产品合同的适用配置。
    observation: 核对版本化生产者与接口条款、所指生产路径的地址高位补零和 MemReqSource 结构上界、独立 expected 以及消费者所需精度。全位型扫描只提供叶级观察证据。
    timing: 产品侧的输入资格和生效时点待确认。在产品正确性判定前补齐独立依据。
    source: 'inputs/rtl2spec/PrefetchReceiver_design_document_zh.md#L225'
    basis: open
    next_action: 由产品或接口负责人提供当前基线的合同、编码表、需求条款和可独立核对的 expected，随后更新候选要求和关联场景。
  - id: OPEN-PARENT-01
    statement: 父级入口及两级 valid 捕获、载荷配对和保持、优先选择与目标 bank 实际接受、后续交付和消费及复位隔离和恢复仍待集成侧确认。
    precondition: 取得 public-292ba8ef6 / DefaultConfig 的实际父级连线、生产者和消费者约定，沿 Prefetcher.pfRcv 核对。
    observation: >-
      叶级提供请求资格和三个载荷的稳定观察。集成侧分别记录入口和两级采样、pfRcv 优先选择与 bank 实际入队、
      后续交付和适用的消费事件，并观察复位隔离及恢复，核实消费者对地址精度和来源的需求。
    timing: 父级采样沿、建立保持、接受与消费条件及复位次序由集成合同确定。
    source: 'inputs/rtl2spec/PrefetchReceiver_design_document_zh.md#L226'
    basis: open
    next_action: 由集成侧提供当前基线父级及对端实现、版本化合同与对应观测，核对真实连接、采样、接受、消费及复位轨迹。
  - id: OPEN-X-01
    statement: 系统四态输入许可、传播与比较规则待确认。
    precondition: 已知稳定二态是叶级结构激励范围。未知控制或载荷试验需适用的四态约定和观察能力。
    observation: 四态验证须能辨识控制、载荷和四个输出中的 X/Z。若可观测到已知稳定输入下的未知输出，记为比较失败。
    timing: 区分未知传播的稳定观察、传播过程和父级采样时点，分别由适用规则约束。
    source: 'inputs/rtl2spec/PrefetchReceiver_design_document_zh.md#L227'
    basis: open
    next_action: 由接口负责人提供四态输入、采样及比较合同，验证侧补充未知控制与载荷的适用证据。
  - id: OPEN-EXEC-01
    statement: 按当前源与构建核对冒烟、功能比较、回归及覆盖。已有签名叶级证据，当前全量发布、原生分支适用性及适用的综合、断言编译和 formal 仍待关闭。
    precondition: 沿用受理的构建配方和 ut_project 测试入口，绑定当前 RTL、构建和实际用例选择。
    observation: 核对实际构建回执、精确 nodeid、种子、四字段比较、完成义务、真实失败和同轮功能及原生覆盖。
    timing: 构建及运行后按签名回执复核动态证据。组合用例结束前完成当窗四个输出的观察和比较。
    source: 'inputs/rtl2spec/PrefetchReceiver_design_document_zh.md#L228'
    basis: open
    next_action: 复用归档全量和当前精确选跑的签名工件，按正式分支适用裁定发布并复核当前全量。对综合、断言编译和 formal 按适用范围独立取证。
checkpoints:
  - id: CK-VALID
    requirement: P-VALID
    stimulus: >-
      分别驱动 (io_enable, io_recv_addr_valid) 为 00、01、10、11。每格至少使用两个完整的已知地址与来源组合，
      使标签、组索引与来源均变化，控制保持不变。也用同一非零载荷跨四格对照。
    observation: 每个稳定窗按下面的共同约定取得四个输入和 valid、tag、set、pfSource 四个输出。
    comparison: >-
      资格按书面四格表比较为 0、0、0、1。同格两种载荷的资格相等。用地址位对应表和来源输入快照比较全部三项载荷，
      输出 valid 为低时同样执行。错误对照至少区分两种只取单路、OR、常量资格与错误载荷依赖。
    completion: 各格的预定窗口均已逐字段判定，四格各有通过比较的样本才计入 COV-VALID，资格错误对照被捕获，并保存四格记录。
  - id: CK-ADDRESS
    requirement: P-ADDRESS
    stimulus: >-
      四格控制各固定来源并施加 64 位全零、全一及位 0 至 63 的逐位独热地址；
      以同格零地址作忽略位对照，另在固定非零保留位的背景上单独翻转高段或低段忽略位。
      用同一个非零地址跨四格比较，并用 CK-SOURCE 的固定地址输入检查来源独立性。
    observation: 每个稳定窗采集全部输入及 valid、32 位 tag、10 位 set、5 位 pfSource，适用于低 valid。
    comparison: >-
      全零地址使 tag 和 set 均为全零，全一地址使两字段均为各自位宽的全一。独热地址位 b 若在 16 至 47，只有 tag 位 b−16 为 1；
      若在 6 至 15，只有 set 位 b−6 为 1。明确核对 5/6、15/16、47/48 两侧。
      [63:48] 与 [5:0] 的变化要求同配对窗口四项输出均相等。每窗资格按 CK-VALID，
      来源按输入五位比较。切片偏移、两字段串接或互换、截断、忽略位泄漏和低 valid 清零或保持均有区分样本。
    completion: 四格各 66 个基本组合的四字段比较均须通过，保存 COV-ADDRESS 的 264 个分箱比较凭据。所有忽略位配对和边界对照均已判定，切片偏移错误对照被捕获。
  - id: CK-SOURCE
    requirement: P-SOURCE
    stimulus: 固定产生非零且不互同的标签和组索引的已知地址，四格控制分别遍历全部 5 位来源编码 0 至 31。
    observation: 每个稳定窗采集四个输入和 valid、tag、set、pfSource，含低 valid 窗口。
    comparison: >-
      来源输出逐位等于当前输入的 5 位，明确区分例如 0 与 16。用四格表比较资格、用固定位对应比较 tag 和 set，
      同格内改变来源时三项非来源输出须相等。检测高位截断、位序或编码改写、默认值、低 valid 冻结以及来源串扰。
    completion: 全部 128 个组合的四字段比较均须通过才计入 COV-SOURCE，来源改写或截断错误对照被捕获，并保存分箱记录。
  - id: CK-COVER-CONCURRENT
    requirement: P-VALID
    stimulus: >-
      从 11 起步，保持入口有效撤销及恢复使能，再保持使能撤销及恢复入口有效，得到 11、01、11、10、11。
      每步同时替换 64 位地址及 5 位来源，使输入推得的 tag、set、pfSource 均不同于相邻前窗。
    observation: 五个窗口逐组稳定后按索引采集四个输入和全部稳定输出，转换两端均保留，包括两个低 valid 窗。
    comparison: >-
      逐窗比较 1、0、1、0、1 的资格、P-ADDRESS 的两个完整字段及 P-SOURCE 的全五位来源。
      撤销时核对当前更新的载荷，重开时核对本窗新载荷。可区分跨窗延迟、旧值保持或重放、低 valid 清零、
      单字段未更新及混合配对。以正确的五窗记录作正对照，再分别替换低 valid 窗或重开窗的任一载荷为上一窗对应值，确认能报告具体窗口和字段。载荷变化的分箱资格只用输入推得的预期确定。
    completion: 五个窗口均完成四字段比较、保存前后快照，四个计划转换各在双端比较通过后计入 COV-CONCURRENT。
  - id: CK-OPEN-CONTRACT
    requirement: OPEN-CONTRACT-01
    stimulus: 待产品或接口负责人提供适用合同，按确认的地址单位、范围、对齐、来源枚举、准入和非法值处置选择区分性对照。
    observation: 核对实际生产者的地址补零及地址域、MemReqSource 编码和单码可达性、fallback 与其他编码处置，以及消费者对来源和未导出地址位的需求。
    comparison: 以版本化的独立条款确认资格、数据字段以及产消双方准入域。当前结构位型只用于候选关系追踪。
    completion: 取得独立合同、规则和适用配置，补充合法输入正反对照及观察证据后再关闭。
  - id: CK-OPEN-PARENT
    requirement: OPEN-PARENT-01
    stimulus: 取得当前 Prefetcher.pfRcv 父级与对端合同后，按规则驱动来件、有效与无效间隔、竞争、撤销及恢复，并检查复位及复位后首笔。
    observation: >-
      沿实际连接定位上游与叶级四输出。分别记录父级两级 valid 和捕获载荷、arbiter 选择、set[1:0] 选 bank、
      目标队列实际接受及后续交付和消费，并观察复位隔离、恢复及适用的地址位重拼接。
    comparison: >-
      按父级合同关联同笔请求的两级有效和载荷，核对采样与保持、优先和 bank 选择、入队接受、覆盖影响、交付与消费。
      针对竞争、连续来件及复位区分误采样、重复接受、漏交付和复位泄漏。叶级稳定样本仅量到切点的资格与字段。
    completion: 集成侧取得版本绑定的父级原文及合同，逐项核对捕获、选择、实际接受、交付消费和复位恢复记录后再关闭。
  - id: CK-OPEN-X
    requirement: OPEN-X-01
    stimulus: 四态约定及观察能力就绪后，施加合同允许的已知/未知控制及含 X/Z 的载荷，与已知稳定窗成对比较。
    observation: 以能保留 X/Z 的方式记录输入及全部输出的逐位状态、稳定采样时点和适用的父级相位。
    comparison: >-
      一位按位与的语言性质可独立限定有已知 0 时结果为 0，无已知 0 且有 X/Z 时为 X。
      系统输入许可、载荷未知位传播与采样比较依赖四态合同。任何可观测的已知稳定输入下的输出 X/Z 均按失败记录。
    completion: 接口负责人确认系统四态约定，并取得能区分未知、四态与二态折叠的实际取证；当前为 OPEN。
  - id: CK-OPEN-EXEC
    requirement: OPEN-EXEC-01
    stimulus: 沿用登记配方与测试入口，复用归档全量和当前定向的签名证据，取得适用于当前选择的全量。
    observation: 检查源与构建指纹、精确 nodeid、选择、种子、四字段比较、完成义务、真实结果和同轮功能及原生覆盖。
    comparison: >-
      对账签名回执、实际选择、逐例结果和覆盖；真实 FAIL、ERROR、XFAIL、XPASS、SKIP 依原记录处置，结论不足的 UNCERTAIN 保留原分类。
      缺失的分支计数按精确构建确认采集适用性，依据正式策略裁定判断目标。
      适用的综合、断言编译与 formal 各自核对原始工件。
    completion: 当前选择的全量回执和同轮覆盖验收齐备，并核对适用的综合、断言编译和 formal 工件后再关闭。
```

## 稳定窗口的共同约定

关联 `CK-VALID`、`CK-ADDRESS`、`CK-SOURCE` 与 `CK-COVER-CONCURRENT`。每窗驱动 `io_enable`、`io_recv_addr_valid`、`io_recv_addr_bits_addr[63:0]`、`io_recv_addr_bits_pfSource[4:0]`，等待组合传播稳定，再以窗序号关联输入快照和 `io_req_valid`、`io_req_bits_tag[31:0]`、`io_req_bits_set[9:0]`、`io_req_bits_pfSource[4:0]`。保持驱动至采样和全部比较完成。以四个实测字段分别完成比较作为窗口结清条件，包含资格为低的窗口。没有叶级握手、响应或跨窗待偿项。缺字段、错配窗口或无法建立稳定采样时记录验证设施或证据问题。满足采样前提后，字段不符和可观察的 X/Z 均记录为失败。四态能力不足由 `OPEN-X-01` 跟踪。功能覆盖在比较通过后记入，覆盖未命中不代替比较判定。

资格真值表和地址位对应表来自受理 RTL2Spec 与当前 RTL，提供可与 DUT 输出分开计算的候选期望。来源等值用输入快照，成对不变性用固定的输入前提。这些关系的产品适用性、例外和合法域继续由 `OPEN-CONTRACT-01` 跟踪。检查器反对照拟在保留匹配样本的基础上逐字段改一个候选实际值或输入预期，核实报告字段、窗口和失败。规范所需但当前叶级未导出的地址位，待独立需求及父级实际重拼接或其他观察路径核实。传播瞬态、物理同时到达、父级沿和消费证据分别保留其未证明范围。

下表给出 `CK-COVER-CONCURRENT` 的一组二态结构向量，均按各自稳定窗比较。

| 窗 | 使能/入口 valid | 地址输入 | 来源输入 | 预期 valid | 预期 tag | 预期 set | 预期来源 |
| ---: | --- | --- | --- | ---: | --- | --- | --- |
| 0 | `11` | `0x0123800000010055` | `0x01` | 1 | `0x80000001` | `0x001` | `0x01` |
| 1 | `01` | `0x4567400000024082` | `0x12` | 0 | `0x40000002` | `0x102` | `0x12` |
| 2 | `11` | `0xABCD2000000480FF` | `0x03` | 1 | `0x20000004` | `0x203` | `0x03` |
| 3 | `10` | `0x432110000008C100` | `0x14` | 0 | `0x10000008` | `0x304` | `0x14` |
| 4 | `11` | `0x8000080000100173` | `0x05` | 1 | `0x08000010` | `0x005` | `0x05` |

## 功能规格复核

3.4.2 复核覆盖受理设计正文 401 行、质量复核 100 行以及已验收映射处置的 336 条非空原文。由原文的事务、数据、门控、Testplan、覆盖、属性和签核条款出发，核对了下表的八个行为组、七条要求和八个检查点，再从供给 RTL 第 2–17 行和端口表反查四个输入、四个输出、四条连续驱动及无状态边界。已验收映射仍按原件物理行定位，复合行的次要承诺沿用映射中的补充关联。父级生产与消费的定位来自操作者旁证，未纳入 RTL2Spec 的逐行映射。[设计正文](../../../manifest/prefetch_receiver.json) · [质量复核](../../../manifest/prefetch_receiver.json) · [已验收逐行映射](../../../manifest/prefetch_receiver.json) · [端口表](../../../manifest/prefetch_receiver.json)

| 行为组与要求 | 原文语义及所核对检查点 | 边界与待确认项 |
| --- | --- | --- |
| `FC-VALID` / `P-VALID` | 正文 90–104、171、180、202、345–357 行及质量复核第 16 行。 `CK-VALID` 比较两路实时控制的四格表、同格载荷独立性，并以固定载荷跨格核对三项载荷。正文第 96 行的四态性质、第 98 行的实际接受、第 100–102 行的撤销及恢复分别关联 `CK-OPEN-X`、`CK-OPEN-PARENT`、`CK-COVER-CONCURRENT`。 | 资格为组合电平。产品门控和实际接受条件分别待产品、集成侧确认。 |
| `FC-ADDRESS` / `P-ADDRESS` | 正文 106–120、172、181、203、359–371 行及质量复核第 17 行。 `CK-ADDRESS` 核对两个完整切片、三对边界、全零全一及独热映射，改变忽略位时成对比对四个输出，也检查低 valid 更新。 | 地址单位、范围、对齐、切片规则的独立依据及消费所需精度待确认。上游高位补零旁证仅适用于所指生产路径。 |
| `FC-SOURCE` / `P-SOURCE` | 正文 122–136、173、182、204、373–385 行及质量复核第 18 行。 `CK-SOURCE` 在四格比较 32 个结构位型的五位等值及非来源三项的独立性，含低 valid 和高位截断对照。 | 操作者所给的 `MemReqSource` 结构上界、合法生产可达性及系统编码合同拥有不同的证据要求。 |
| `FC-CONCURRENT` / 三项叶级要求 | 正文 49–75、142、174、183、205、213–217、387–399 行及质量复核 20–22 行。 `CK-COVER-CONCURRENT` 以输入预期判定载荷三项是否均变化，双端比较全部四项输出，检查低 valid 的当前载荷及重开的新载荷，识别上一窗残留。重新按位计算规格五窗表，四项预期均与表一致。 | 已归档的稳定轨迹只覆盖实际采样窗。物理到达先后、毛刺和父级采样还需合同及额外观察。 |
| `G-CONTRACT` / `OPEN-CONTRACT-01` | 正文 15、116、132、209、225、294 行、质量复核第 39 行及派工约束。 `CK-OPEN-CONTRACT` 对照叶级结构位型、操作者给出的生产路径和当前产品准入。 | 产品或接口负责人需提供独立资格规则、合法地址域与对齐、逐码可达性、fallback 和非法值处置及 expected。 |
| `G-PARENT` / `OPEN-PARENT-01` | 正文 19、45、50–53、60–75、196、226、253、271 行及质量复核第 40 行。 `CK-OPEN-PARENT` 核对从叶级交接到两级捕获、选择、入队接受、交付消费及复位隔离的各独立义务。 | 集成侧需取得同基线父级原文与对端合同，再逐事件证明捕获与接受及最终交付。 |
| `G-X` / `OPEN-X-01` | 正文 96、142、180–183、194、209、227 行及质量复核 16、22、41 行。 `CK-OPEN-X` 分别核对已知零压制未知、无已知零时未知传播的语言级性质，以及系统四态许可与比较条件。验证矩阵中的 `G-FOUR-STATE` 经 `OPEN-X-01` 和 `CK-OPEN-X` 对应此组。 | X/Z 许可、载荷传播及父级采样待接口合同和保真观测。已知稳定输入下可观察的输出 X/Z 仍判失败。 |
| `G-EXEC` / `OPEN-EXEC-01` | 正文 156、187–217、228、234–238、284–286、297、303–321 行及质量复核 8–10、22、33、42、44、50–56、62–68、92–98 行。 `CK-OPEN-EXEC` 区分静态 I/O 核对、计划的属性、受理收据和独立 ToffeeUT 运行回执。 | 当前全量发布、分支目标适用性及对应 Checker 仍待处理。综合、断言编译与 formal 的适用范围和执行证据仍待确认。 |

| 功能分箱 | 比较与计入条件 |
| --- | --- |
| `COV-VALID` / `CK-VALID` | 四格门控各有完整同窗四字段比较通过的样本。 |
| `COV-ADDRESS` / `CK-ADDRESS` | 全零、全一及 64 个逐位独热向量与门控四格交叉，合计 264 个组合。比较通过后计入，非零背景的忽略位配对用于附加不变性检查。 |
| `COV-SOURCE` / `CK-SOURCE` | 32 个结构位型与四格交叉，合计 128 个组合，含低 valid，四字段比较通过后计入。 |
| `COV-CONCURRENT` / `CK-COVER-CONCURRENT` | `11→01`、`01→11`、`11→10`、`10→11` 四种有方向的转换各自计入。标签、组索引及来源都须按输入预期发生变化，转换双端均须通过四字段比较。 |

输入未知、传播未稳定或未满足分箱激励的样本没有该分箱信用。已知稳定窗口的输出字段不符或可观察的 X/Z 保留失败。叶级无公平性、等待上界、入出队、资源冲突或复位状态属性。待编译和证明的 Assert/Cover 仍需对应属性工件。

此次补正了候选要求与原文章节、OPEN 条款与原文单行、四类分箱的通过条件，以及生产、捕获、入队和消费的责任及取证位置。RTL 精确声明和赋值仍以供给文件第 3–10 和 13–16 行为准。正文附录 C 第 286 行仍把 RTL 摘要标作 manifest，虽正文第 321 行和质量复核第 22 行称已区分。实际两个摘要以受理验证收据第 21–22 行和取证原件为准。质量复核第 33 行描述当时已有收据版本，当前受理收据第 18–19 行准确绑定两份原件，其第 14–16 行仍记载 `semantic_proof`、`simulation` 和 `formal` 为 `Unrun`。[受理验证收据](../../../manifest/prefetch_receiver.json) (L14) · [证据 manifest](../../../manifest/prefetch_receiver.json)

独立 ToffeeUT 证据中，已发布的归档全量 `results/20261208T042636Z-1dbd4502` 报告 29 PASS，其中四个正式叶级场景和一个局部 API 节点共 5 PASS，其余 24 个为设施自检。之后的 `results/20261208T050711Z-d28379e8` 为定向选择，16 PASS，与归档全量有重叠，两个结果分别按各自的选择及输入指纹解释。归档全量回执第 95 行绑定复核前的设计规格 SHA-256 `7d7ef61c35fe1f9a2bde7ded2ef48b4e9ae551e4a884e37b5c31fab951cc859f`。本次规格修订后的证据新鲜度须随当前全量审核。受理资料中的 smoke 显式失败占位是项目接入记录，未在本复核执行，也未归因为 RTL 缺陷。归档与定向证据均支持已测叶级候选关系。硬件验收保持 `INCOMPLETE`，三项候选保持 `inferred`，四项 OPEN 继续跟踪。本阶段没有新执行，已有真实 FAIL 或 UNCERTAIN 的判定与证据依原记录保留。[归档全量回执](../../../manifest/prefetch_receiver.json) · [定向回执](../../../manifest/prefetch_receiver.json) · [场景复核](../../../manifest/prefetch_receiver.json) (静态候选动态复核) · [覆盖交接清单](../../../manifest/prefetch_receiver.json)
