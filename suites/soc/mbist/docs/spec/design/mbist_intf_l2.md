

## 跨基线复用范围

本工程绑定 `public-9b0eeb0a5 / DefaultConfig`。以下正文保留 `public-292ba8ef6` 上 `task-000091` 的原始规格及结论。两个基线的 `MbistIntfL2.sv` 仅首行生成器版本注释不同，顶层与原生构建选项一致。复用仅覆盖该叶级 RTL，父级行为和产品合同仍需独立确认。

原任务全选 62 PASS，原始行覆盖率 3/5（60%），验证结论为 **INCOMPLETE**，保留 14 项未确认要求。该覆盖率来自旧任务。原件哈希、收据及用例映射见[来源清单](../../../manifest/mbist_intf_l2.json)。

# mbist_intf_l2 设计规格

## 本轮对象与绑定

本阶段确认实际输入和验证范围。工作项为 `dut:mbist/mbist_intf_l2`，模块 ID 为 `M-f0b261da2e6d`，验收对象为 `public-292ba8ef6 / DefaultConfig`（XiangShan 提交 `292ba8ef6aa8095595a480d08030cbfbd1947259`）。派工、基线记录与输入来源指向同一提交，DUT 和 top 与根 ucv 配置相符。根 ucv 配置登记 Python 导出名 `MbistIntfL2Dut`，实际原生包及其导出由后续构建验证。[派工](../../../manifest/mbist_intf_l2.json) · [基线记录](../../../manifest/mbist_intf_l2.json) · [输入来源](../../../manifest/mbist_intf_l2.json) · [ucv.json](../../../manifest/mbist_intf_l2.json)

原始 RTL 是本轮唯一编译源，39 个物理行，由 CIRCT firtool 1.149.0 生成。其 SHA-256 为 `ddd7d740c59880261551946eb24744194eea820b8b77af6d29dd9f2a39fdeabf`，与来源记录、工具盘点和受理的原样副本一致。基线记录声明闭包共一个文件，并提供闭包回执位置和缓存键。本轮可核对已交付的闭包文件、top 和固定端口形状。配置名称及提交归属来自派工和来源记录，完整香山 elaboration 与完整层次未随此切片提供。RTL2Spec 清单中的 `Generic / provided` 是捕获模式，`a3320e4fcd22fe52cd8dda454134cc4e718e354b8ab752736dc2e54c2ab841f3` 是文档源集摘要。[原始 RTL](../../../manifest/mbist_intf_l2.json)

根 workspace.json 的历史观察 `observed_baseline=public-e716c7658` 提供实例定位线索 `XSTop.core_with_l2.l2top.inner_l2cache.l2MbistIntf`，直接父级为 `CoupledL2`，源码声明线索为 `utility/src/main/scala/utility/mbist/MbistPipeline.scala:52`。历史设计草稿中的单核、CHI E.b、OpenLLC 及 `--fpga-platform --reset-gen` 随旧观察保存。该完整层次路径、生成参数和配置变体在当前提交下仍需复核。[根 workspace.json](../../../manifest/mbist_intf_l2.json) · [历史设计草稿](../../../manifest/mbist_intf_l2.json)

### 当前父级连线旁证

操作员提供的版本锁定旁证为 `public-292ba8ef6 / DefaultConfig` 的 `CoupledL2.sv`，SHA-256 `ff61fd5984cae38c6fcf79c80df19417f2976a3c72f5777cbfc684c966eec4d7`，第 6353–6376 行的 `l2MbistIntf` 实例。按该旁证，九个控制侧输入 `mbist_array`、`mbist_all`、`mbist_req`、`mbist_writeen`、`mbist_be`、`mbist_addr`、`mbist_indata`、`mbist_readen`、`mbist_addr_rd` 全部绑 0，`mbist_ack` 和 `mbist_outdata` 无控制端消费者，反向输入 `toPipeline_0_ack` 和 `toPipeline_0_outdata` 由 `_mbistPl` 提供。

授权工作区未找到该父级原件，文件行和 SHA-256 均按操作员给出的出处记录，待可读原件复核。旁证给出了这一实例的静态端接边界，零绑输入无法在该连线中形成活动的控制端请求，直接驱动叶端所得的非零向量及电平交叉属于结构探针。完整层次、其他配置的可达性、流水线的实际接受和存储操作、响应归属与消费仍依 `OPEN-PROTOCOL-01` 和 `OPEN-PARENT-01` 的关闭证据。

## 工程入口与资料用途

| 项目 | 实际入口与证据 |
| --- | --- |
| Toffee UT 工程 | `ut_project`，DUT 键和 testbench 为 `mbist_intf_l2`，bench 为工程根。[输入盘点](../../../manifest/mbist_intf_l2.json) · [工程登记](../../../manifest/mbist_intf_l2.json) |
| pytest 与环境 | 工程 pytest.ini 选择 `tests`，fixture 入口登记为工程根 `conftest.py`，环境登记为 `env/__init__.py`。本轮验收骨架和路径，环境与 fixture 接通属于后续阶段。根 ucv 的 `testbenches/mbist_intf_l2/` 与历史 smoke 记录供原工程定位。[工程 pytest.ini](../../../manifest/mbist_intf_l2.json) |
| 构建与运行 | 运行配方登记 `inputs/rtl/MbistIntfL2.sv`、top `MbistIntfL2`、空 filelist、宏和 include 目录，`timing: false`。工程 toffee.toml 指向 `dut`。运行配置登记 seed 1、单 worker，实际构建、执行及实际种子待对应回执。[ucagent-ut.yaml](../../../manifest/mbist_intf_l2.json) · [toffee.toml](../../../manifest/mbist_intf_l2.json) |
| 受理文档 | `provided` 模式登记 RTL2Spec 设计文档和质量复核。质量复核第 38 行记录撰写时的待签发状态。本地已提供的 `validation.json` 为 `final` 回执，其中两份 Markdown 的摘要与本轮盘点和实读一致，回执中的语义证明、仿真和形式验证均为 `Unrun`。[设计文档](../../../manifest/mbist_intf_l2.json) · [质量复核](../../../manifest/mbist_intf_l2.json) (L38) · [文档验收回执](../../../manifest/mbist_intf_l2.json) |
| 静态与上下文证据 | 语义评审、清单、原样及预处理 RTL、端口表与行映射在 `inputs/rtl2spec/`。`inputs/context/` 的派工和基线记录支持对象选择，设计草稿、验证草稿和 testbench README 提供历史上下文。 |

## DUT 职责、可观察面与合法域

受理文档描述的逻辑方向是 MBIST 控制侧产生正向字段、L2 流水线侧接收，流水线侧产生反向字段、控制侧观察。当前实例的实际端接按上节旁证登记。阵列寻址与掩码解释、流水线采样与确认生成、存储读写、算法、仲裁及复位隔离由对端或父级承担。受理行为描述和语义评审与叶级 RTL 同源，支持 `inferred` 的结构候选。独立、版本匹配的协议或产品行为依据仍待提供，当前没有可记为 `confirmed` 的产品行为。

原始 RTL 第 2–25 行声明 11 个输入和 11 个输出，第 27–37 行给出全部连续赋值。固定端口为阵列 7 位、读写地址各 13 位、掩码 64 位、写数据和返回数据各 256 位，控制与确认各 1 位。顶层无可覆盖的 Verilog 参数、时钟、复位、ready、错误输出或本地存储。当前公开端口足以观察以下结构，原生 wrapper 需另行核对端口映射和高位完整性。

| 方向与字段 | RTL 可观察事实及本层责任边界 |
| --- | --- |
| 控制端到流水线 | `mbist_` 到 `toPipeline_0_` 的九条同名后缀通路为 `array`、`all`、`req`、`writeen`、`be`、`addr`、`indata`、`readen`、`addr_rd`。组合稳定后可观察完整字段及通路间的独立变化。 |
| 流水线到控制端 | `toPipeline_0_ack`、`toPipeline_0_outdata` 分别直达 `mbist_ack`、`mbist_outdata`。叶端可观察同一稳定窗口内的传播。确认归属、数据有效和请求完成在外部确定。 |

叶级结构激励域为各端口位宽内的已知二值向量。两侧输入由各自生产者或测试驱动，全部输入在读取输出前稳定。结构可观察性包括请求低时字段变化、未确认时字段变化，以及读写使能同时为高。它们可用于辨别本地状态依赖或错误门控。阵列和地址的单位及合法编码、全选解释、掩码粒度、读写可并发性、请求保持及确认消费仍依赖 `OPEN-PROTOCOL-01`。叶端输入变化无需时钟或事务接受即可观察，准确取样应使用同一向量稳定后的完整端口快照。叶端无在途资源、背压、取消或复位操作，父级事务时序和副作用由 `OPEN-PARENT-01` 承接。启动未知值和 X/Z 语义由 `OPEN-X-01` 跟踪。

主要风险为同宽读写地址互换、正反向宽数据串线、高位截断或位序反转、控制字段耦合或门控、输入变更后采样到陈旧输出，以及把叶端端口传播误判为设备接受或存储访问完成。后续需按完整宽度比较，选取可区分的字段值，检查改变一个输入后的全部输出，验证稳定观察及检查器正反对照。独立合同缺失时，结构比较的结论限于已驱动和比较的叶端映射。

## 验证范围与退出约定

本轮总体工作范围为当前单一叶级切片的真实原生构建、冒烟、功能判定和覆盖。3.4.2 复核两份受理文档、分组、需求与拟定检查点。场景、环境、预期实现、检查器及实测证据由对应阶段补齐。父级端到端事务、多阵列策略、四态、其他配置和完整芯片时序签核各需对应的合同及证据。

本轮覆盖策略规定原生行覆盖 **99%**、分支覆盖 **99%**、翻转覆盖 **90%**，与登记的执行配置一致。每个正权重功能覆盖**组、点及交叉**默认目标为 **100%**，仅验证合同的显式约定可改变相应功能目标。按当前签名全量核对采集指标、功能场景及缺口，保留实际选择和逐项依据。未采集的指标和仍待解释的零点须明确列出。功能覆盖以稳定观察后的实际比较为依据。[COVERAGE-POLICY.json](../../../manifest/mbist_intf_l2.json)

报告交付可以记录有证据的设计失败和明确的未完成范围，保留实际 `FAIL`、`ERROR`、`UNCERTAIN` 及各项 `OPEN`，附对应的执行、归因和剩余义务。未运行或不可观察的范围在规格中列明。硬件验收须分别核对当前基线的构建身份、实际节点与种子、合法前态和激励、独立预期、实际比较、完成义务、同轮覆盖及已处置缺口。必验项存在真实失败、未决独立要求、比较或完成义务缺失、覆盖未达标时，按证据保留 `FAIL` 或 `INCOMPLETE`。本阶段无 DUT 动态执行、覆盖数据或硬件通过结论。

## 开放项与关闭条件

| ID | 当前影响 | 承接及关闭证据 |
| --- | --- | --- |
| `OPEN-PROTOCOL-01` | 缺当前版本独立产品合同。阵列编码和全选优先级、地址范围与单位、位掩码粒度、生产合法域、读写并发和非法请求处理、请求保持、响应归属与时限及数据有效条件仍待确认。 | MBIST 接口负责人提供版本匹配的独立产品或 producer/consumer 合同，登记为受理输入后，补齐合法历史、独立预期和可区分的正反对照。 |
| `OPEN-PARENT-01` | 版本锁定旁证记录该实例的零绑输入、未消费的控制端返回以及 `_mbistPl` 返回来源。完整实例层次、可达配置、真实接受、存储读写副作用、响应归属和消费、复位或取消后的恢复仍待核对。 | L2 集成负责人提供可校验 SHA-256 的父级原件、当前完整 elaboration 和生产者/消费者路径。对合同规定应可达的配置提供实际接受、存储操作、响应及恢复的端到端证据，按请求身份对账。若合同指定当前配置禁用该链路，用合同与可核验连线确认该配置的适用性。 |
| `OPEN-X-01` | 二值结构结果的范围限于已知向量，启动和运行中的 X/Z 合法性、采样与传播仍待确认。 | 接口负责人提供适用的四态合同，验证方用支持四态的执行证据逐位比较。 |
| `OPEN-EXEC-01` | 当前规格复核使用输入和静态证据，构建、smoke、功能、原生/功能覆盖及文档中提及的综合、断言和形式属性均待各自证据。 | 后续授权阶段绑定当前构建与签名全量、精确测试节点和种子、比较及完成义务、覆盖和必要波形。综合、断言和形式属性使用各自的执行记录，区分计划、未运行与实际结果。 |

## 可追踪需求

下表沿用受理文档的四个行为条款，为后续分组提供来源映射。附录 A 和生成端口表中的 22 个条目与当前原始 RTL 第 3–24 行在方向、位宽和声明位置上一致。每条连续赋值的输入和输出宽度相等，赋值使用完整向量。当前切片的直接连线可观察到 `be[63]`、两个地址的 `[12]`、两条数据路径的 `[255]` 以及阵列字段的 `[6]`。受理文档、语义复核和端口表均来自同一切片。能由它们建立的上限是当前叶端的端口形状、逐位映射及本地组合语义。[受理设计文档](../../../manifest/mbist_intf_l2.json) · [生成端口表](../../../manifest/mbist_intf_l2.json) · [原始 RTL](../../../manifest/mbist_intf_l2.json) (L3)

| 受理条款 | 稳定需求 ID | 本层读写关系及观察边界 |
| --- | --- | --- |
| `P-SELECT` · 原始 RTL 27–29 | `REQ-FWD-ARRAY`、`REQ-FWD-ALL`、`REQ-FWD-REQ` | 控制端提供阵列、全选、请求，流水线侧观察传递值。选中哪个阵列及何时接受请求由外部合同定义。 |
| `P-WRITE` · 原始 RTL 30–33 | `REQ-FWD-WRITEEN`、`REQ-FWD-BE`、`REQ-FWD-ADDR`、`REQ-FWD-INDATA` | 控制端提供写控制和载荷，流水线侧观察原始位向量。掩码解释、地址变换和写副作用需要以实际消费者为据。 |
| `P-READ` · 原始 RTL 34–35 | `REQ-FWD-READEN`、`REQ-FWD-ADDR-RD` | 控制端提供读使能和独立的读地址，流水线侧观察传递值。读采样、读写并发的许可和仲裁由外部定义。 |
| `P-RETURN` · 原始 RTL 36–37 | `REQ-RET-ACK`、`REQ-RET-OUTDATA` | 流水线侧提供确认与返回数据，控制端侧观察两者的传递值。数据有效、响应归属、完成及消费由外部合同定义。 |

当前基线清单的闭包只有该叶文件，RTL2Spec 清单的 `related_sources` 为空。本层的 11 个输入各经连续赋值驱动对应输出。当前父级的端接线索见[当前父级连线旁证](#当前父级连线旁证)。流水线内部读写点、消费者采样以及地址、掩码和数据的实际语义宽度仍依 `OPEN-PROTOCOL-01` 与 `OPEN-PARENT-01` 验证，原生封装位宽检查依 `OPEN-EXEC-01` 追踪。[当前基线记录](../../../manifest/mbist_intf_l2.json) · [源集清单](../../../manifest/mbist_intf_l2.json)

叶级取样在驱动两侧输入并完成组合求值后进行，同一稳定窗口内记录全体输入与输出。拓扑没有时钟、复位、ready/valid 握手对、错误端口或事务状态。`req` 和 `ack` 各自传播电平，叶端无接受或完成事件，也无背压、取消、重放或复位义务。稳定窗口是验证采样条件，物理传播延时、毛刺及外部时序保证需各自证据。请求低时的变化、确认低时的数据和读写使能同高可作为端口级探针，其生产可达性由 OPEN 条款约束。

以下结构化候选仅用于当前叶级结构比较。开放项的外部证据及执行证据关闭条件沿用上节，`OPEN-EXEC-01` 对应验证与执行证据。行为归属和检查点见下方结构化条目及检查点执行约定。

```yaml
kind: design
dut: mbist_intf_l2
behavior_groups:
  - id: G-SELECT
    behavior: P-SELECT，组合稳定时把阵列选择、全选和请求独立交给流水线
    source: inputs/rtl/MbistIntfL2.sv#L27-L29
    basis: inferred
    responsibility: 叶级逐位转发三字段；阵列解释、全选优先级和请求接受由对端及父级承接。
    requirements: [REQ-FWD-ARRAY, REQ-FWD-ALL, REQ-FWD-REQ]
  - id: G-WRITE
    behavior: P-WRITE，组合稳定时把写使能、掩码、写地址及写数据独立交给流水线
    source: inputs/rtl/MbistIntfL2.sv#L30-L33
    basis: inferred
    responsibility: 叶级逐位转发四字段；掩码解释、地址单位和存储写副作用由流水线与存储器承接。
    requirements: [REQ-FWD-WRITEEN, REQ-FWD-BE, REQ-FWD-ADDR, REQ-FWD-INDATA]
  - id: G-READ
    behavior: P-READ，组合稳定时把读使能和专用读地址交给流水线
    source: inputs/rtl/MbistIntfL2.sv#L34-L35
    basis: inferred
    responsibility: 叶级逐位转发两字段；读写许可、采样时序和读结果产生由对端及父级承接。
    requirements: [REQ-FWD-READEN, REQ-FWD-ADDR-RD]
  - id: G-RETURN
    behavior: P-RETURN，组合稳定时把流水线确认和返回数据各自交给控制端
    source: inputs/rtl/MbistIntfL2.sv#L36-L37
    basis: inferred
    responsibility: 叶级逐位反向转发两字段；确认生成、载荷有效性、请求归属与消费由对端及父级承接。
    requirements: [REQ-RET-ACK, REQ-RET-OUTDATA]
  - id: G-PROTOCOL
    behavior: 生产者合法输入、对端字段解释和事务交接仍待独立合同确认
    source: inputs/rtl2spec/MbistIntfL2_design_document_zh.md#L227
    basis: open
    responsibility: MBIST 接口负责人承接，缺当前版本的编码、单位、许可、请求保持和返回协议。
    requirements: [OPEN-PROTOCOL-01]
  - id: G-PARENT
    behavior: 当前实例有静态端接旁证，完整层次、生产可达性、实际采样、存储副作用、返回归属和恢复仍待核对
    source: inputs/rtl2spec/MbistIntfL2_design_document_zh.md#L228
    basis: open
    responsibility: L2 集成负责人承接，按当前父级连线旁证的版本复核原件和生产者及消费者链路，按合同核对端到端义务。
    requirements: [OPEN-PARENT-01]
  - id: G-X
    behavior: 四态合法域及逐位 X/Z 语义仍待确认
    source: inputs/rtl2spec/MbistIntfL2_design_document_zh.md#L229
    basis: open
    responsibility: MBIST 接口负责人确认适用四态合同，验证方提供相应逐位观测。
    requirements: [OPEN-X-01]
requirements:
  - id: REQ-FWD-ARRAY
    statement: 控制端 → L2 流水线，逐位转发阵列选择值，7 位 [6:0]，mbist_array → toPipeline_0_array。即使全选或请求电平变化也保持映射。
    precondition: 两侧输入均为对应位宽内的已知二值且在取样前稳定。其余字段独立驱动，全选可取 0 或 1，作为叶级结构激励。
    observation: 对比 toPipeline_0_array 与同一稳定窗口记录的 mbist_array 的全部 7 位。单字段变化时同步比对其他输出及其输入。
    timing: 当前输入组合求值稳定后取样，无本地时钟沿、握手事件或跨向量保持。
    source: inputs/rtl/MbistIntfL2.sv#L27
    basis: inferred
    next_action: 按 P-SELECT 在真实 DUT 上验证叶端映射及全位宽。依 OPEN-PROTOCOL-01 确认阵列编号的合法编码、保留值及全选优先级，依 OPEN-PARENT-01 核对当前基线对端连线。
  - id: REQ-FWD-ALL
    statement: 控制端 → L2 流水线，转发全选控制位，1 位，mbist_all → toPipeline_0_all。全选位的变化不改写阵列选择输出。
    precondition: 两侧输入均为对应位宽内的已知二值且在取样前稳定。阵列字段可独立变化，作为叶级结构激励。
    observation: 对比 toPipeline_0_all 与同一稳定窗口记录的 mbist_all 的全部 1 位。单字段变化时同步比对其他输出及其输入。
    timing: 当前输入组合求值稳定后取样，无本地时钟沿、握手事件或跨向量保持。
    source: inputs/rtl/MbistIntfL2.sv#L28
    basis: inferred
    next_action: 按 P-SELECT 在真实 DUT 上验证叶端映射及全位宽。依 OPEN-PROTOCOL-01 确认全选的目标范围及其与阵列编号的关系，依 OPEN-PARENT-01 核对当前基线对端连线。
  - id: REQ-FWD-REQ
    statement: 控制端 → L2 流水线，转发请求电平，1 位，mbist_req → toPipeline_0_req。两种请求电平均直接传播，反向确认不门控请求。
    precondition: 两侧输入均为对应位宽内的已知二值且在取样前稳定。确认位可为 0 或 1，作为叶级结构激励。
    observation: 对比 toPipeline_0_req 与同一稳定窗口记录的 mbist_req 的全部 1 位。单字段变化时同步比对其他输出及其输入。
    timing: 当前输入组合求值稳定后取样，无本地时钟沿、握手事件或跨向量保持。
    source: inputs/rtl/MbistIntfL2.sv#L29
    basis: inferred
    next_action: 按 P-SELECT 在真实 DUT 上验证叶端映射及全位宽。依 OPEN-PROTOCOL-01 确认请求编码、保持、撤销及外部接受条件，依 OPEN-PARENT-01 核对当前基线对端连线。
  - id: REQ-FWD-WRITEEN
    statement: 控制端 → L2 流水线，转发写使能电平，1 位，mbist_writeen → toPipeline_0_writeen。请求低及读写使能同时为高时仍保持本字段映射。
    precondition: 两侧输入均为对应位宽内的已知二值且在取样前稳定。请求和读使能独立于写使能，作为叶级结构激励。
    observation: 对比 toPipeline_0_writeen 与同一稳定窗口记录的 mbist_writeen 的全部 1 位。单字段变化时同步比对其他输出及其输入。
    timing: 当前输入组合求值稳定后取样，无本地时钟沿、握手事件或跨向量保持。
    source: inputs/rtl/MbistIntfL2.sv#L30
    basis: inferred
    next_action: 按 P-WRITE 在真实 DUT 上验证叶端映射及全位宽。依 OPEN-PROTOCOL-01 确认写使能的资格条件及读写冲突处理，依 OPEN-PARENT-01 核对当前基线对端连线。
  - id: REQ-FWD-BE
    statement: 控制端 → L2 流水线，逐位转发写掩码，64 位 [63:0]，mbist_be → toPipeline_0_be。请求或写使能为低时仍转发，叶端不把掩码应用到写数据。
    precondition: 两侧输入均为对应位宽内的已知二值且在取样前稳定。掩码可独立于写数据及写使能变化，作为叶级结构激励。
    observation: 对比 toPipeline_0_be 与同一稳定窗口记录的 mbist_be 的全部 64 位。单字段变化时同步比对其他输出及其输入。
    timing: 当前输入组合求值稳定后取样，无本地时钟沿、握手事件或跨向量保持。
    source: inputs/rtl/MbistIntfL2.sv#L31
    basis: inferred
    next_action: 按 P-WRITE 在真实 DUT 上验证叶端映射及全位宽。依 OPEN-PROTOCOL-01 确认有效掩码、位序及掩码位对应的写入粒度，依 OPEN-PARENT-01 核对当前基线对端连线。
  - id: REQ-FWD-ADDR
    statement: 控制端 → L2 流水线，逐位转发写地址，13 位 [12:0]，mbist_addr → toPipeline_0_addr。请求或写使能为低时仍转发，读地址不参与选路。
    precondition: 两侧输入均为对应位宽内的已知二值且在取样前稳定。写地址可与读地址使用不同值，作为叶级结构激励。
    observation: 对比 toPipeline_0_addr 与同一稳定窗口记录的 mbist_addr 的全部 13 位。单字段变化时同步比对其他输出及其输入。
    timing: 当前输入组合求值稳定后取样，无本地时钟沿、握手事件或跨向量保持。
    source: inputs/rtl/MbistIntfL2.sv#L32
    basis: inferred
    next_action: 按 P-WRITE 在真实 DUT 上验证叶端映射及全位宽。依 OPEN-PROTOCOL-01 确认写地址单位、对齐、范围及父级所需高位，依 OPEN-PARENT-01 核对当前基线对端连线。
  - id: REQ-FWD-INDATA
    statement: 控制端 → L2 流水线，逐位转发写数据，256 位 [255:0]，mbist_indata → toPipeline_0_indata。请求、写使能和掩码均不修改写数据。
    precondition: 两侧输入均为对应位宽内的已知二值且在取样前稳定。写数据可与返回数据使用不同值，作为叶级结构激励。
    observation: 对比 toPipeline_0_indata 与同一稳定窗口记录的 mbist_indata 的全部 256 位。单字段变化时同步比对其他输出及其输入。
    timing: 当前输入组合求值稳定后取样，无本地时钟沿、握手事件或跨向量保持。
    source: inputs/rtl/MbistIntfL2.sv#L33
    basis: inferred
    next_action: 按 P-WRITE 在真实 DUT 上验证叶端映射及全位宽。依 OPEN-PROTOCOL-01 确认写数据布局、消费者位宽及有效期，依 OPEN-PARENT-01 核对当前基线对端连线。
  - id: REQ-FWD-READEN
    statement: 控制端 → L2 流水线，转发读使能电平，1 位，mbist_readen → toPipeline_0_readen。请求低及读写使能同时为高时仍保持本字段映射。
    precondition: 两侧输入均为对应位宽内的已知二值且在取样前稳定。请求和写使能独立于读使能，作为叶级结构激励。
    observation: 对比 toPipeline_0_readen 与同一稳定窗口记录的 mbist_readen 的全部 1 位。单字段变化时同步比对其他输出及其输入。
    timing: 当前输入组合求值稳定后取样，无本地时钟沿、握手事件或跨向量保持。
    source: inputs/rtl/MbistIntfL2.sv#L34
    basis: inferred
    next_action: 按 P-READ 在真实 DUT 上验证叶端映射及全位宽。依 OPEN-PROTOCOL-01 确认读使能的资格条件及读写并发要求，依 OPEN-PARENT-01 核对当前基线对端连线。
  - id: REQ-FWD-ADDR-RD
    statement: 控制端 → L2 流水线，逐位转发读地址，13 位 [12:0]，mbist_addr_rd → toPipeline_0_addr_rd。请求或读使能为低时仍转发，写地址不参与选路。
    precondition: 两侧输入均为对应位宽内的已知二值且在取样前稳定。读地址可与写地址使用不同值，作为叶级结构激励。
    observation: 对比 toPipeline_0_addr_rd 与同一稳定窗口记录的 mbist_addr_rd 的全部 13 位。单字段变化时同步比对其他输出及其输入。
    timing: 当前输入组合求值稳定后取样，无本地时钟沿、握手事件或跨向量保持。
    source: inputs/rtl/MbistIntfL2.sv#L35
    basis: inferred
    next_action: 按 P-READ 在真实 DUT 上验证叶端映射及全位宽。依 OPEN-PROTOCOL-01 确认读地址单位、对齐、范围及父级所需高位，依 OPEN-PARENT-01 核对当前基线对端连线。
  - id: REQ-RET-ACK
    statement: L2 流水线 → 控制端，转发确认电平，1 位，toPipeline_0_ack → mbist_ack。请求低时仍可观察输入确认的当前值。
    precondition: 两侧输入均为对应位宽内的已知二值且在取样前稳定。请求与确认独立驱动，作为叶级结构激励。
    observation: 对比 mbist_ack 与同一稳定窗口记录的 toPipeline_0_ack 的全部 1 位。单字段变化时同步比对其他输出及其输入。
    timing: 当前输入组合求值稳定后取样，无本地时钟沿、握手事件或跨向量保持。
    source: inputs/rtl/MbistIntfL2.sv#L36
    basis: inferred
    next_action: 按 P-RETURN 在真实 DUT 上验证叶端映射及全位宽。依 OPEN-PROTOCOL-01 确认反馈电平或脉冲含义、归属、时限及消费条件，依 OPEN-PARENT-01 核对当前基线对端连线。
  - id: REQ-RET-OUTDATA
    statement: L2 流水线 → 控制端，逐位转发读返回数据，256 位 [255:0]，toPipeline_0_outdata → mbist_outdata。请求或确认为低时仍保持映射，叶端不生成载荷有效性。
    precondition: 两侧输入均为对应位宽内的已知二值且在取样前稳定。返回数据可在确认低时变化，且可与写数据使用不同值，作为叶级结构激励。
    observation: 对比 mbist_outdata 与同一稳定窗口记录的 toPipeline_0_outdata 的全部 256 位。单字段变化时同步比对其他输出及其输入。
    timing: 当前输入组合求值稳定后取样，无本地时钟沿、握手事件或跨向量保持。
    source: inputs/rtl/MbistIntfL2.sv#L37
    basis: inferred
    next_action: 按 P-RETURN 在真实 DUT 上验证叶端映射及全位宽。依 OPEN-PROTOCOL-01 确认返回数据布局、消费者位宽、有效窗口和请求配对规则，依 OPEN-PARENT-01 核对当前基线对端连线。
  - id: OPEN-PROTOCOL-01
    statement: MBIST 控制端与 L2 流水线之间的生产合法域及请求和响应语义仍待确认。
    precondition: 当前基线实际端点按待确认的协议发起、接收或并发操作。
    observation: 实际生产者驱动、消费者采样及完整字段解释。叶端端口只能提供 11 条映射的位向量。
    timing: 请求保持和撤销界限、接受与响应有效窗口、应答时限待确认。
    source: inputs/rtl2spec/MbistIntfL2_design_document_zh.md#L227
    basis: open
    next_action: MBIST 接口负责人提供版本匹配的独立合同，涵盖编码、宽度、地址单位、掩码粒度、合法组合与非法处理、保持以及返回规则。把资料登记为本地输入后重启，并据此补齐合法历史和独立对照。
  - id: OPEN-PARENT-01
    statement: 当前实例静态端接按操作员提供的旁证登记，完整层次、生产可达性、实际接受、存储读写生效、返回归属和消费、复位或取消恢复仍待核对。
    precondition: 先在当前完整 elaboration 中核对本实例端接，再依据独立合同定位应可达配置的真实控制端、流水线与目标存储器。
    observation: 核对父级原件中的零绑输入和返回驱动及消费者，对合同规定应可达的路径取得实际采样、存储副作用、请求和返回身份及恢复观测。
    timing: 在父级实际采样和返回消费事件取证，按合同对账跨周期响应及恢复前后事务。
    source: inputs/rtl2spec/MbistIntfL2_design_document_zh.md#L228
    basis: open
    next_action: L2 集成负责人提供 SHA-256 可校验的父级原件、当前完整实例、生成配置与消费者路径。按合同确认禁用途径的适用性，并按事务身份核对适用的接受、读写结果、响应和恢复。
  - id: OPEN-X-01
    statement: 启动与运行时未知态、高阻态的合法性、采样与传播要求仍待确认。
    precondition: 适用的四态合同定义允许出现 X/Z 的端口与初始或运行条件。
    observation: 按合同观察相应端口逐位四态结果及外部有效控制。二值快照不能判断未知值或高阻行为。
    timing: 启动及运行采样窗口由四态合同定义，当前闭包无叶级复位事件。
    source: inputs/rtl2spec/MbistIntfL2_design_document_zh.md#L229
    basis: open
    next_action: 接口负责人提供当前基线的独立四态合同，验证方使用保有 X/Z 的执行和逐位比较证据核对关闭。
checkpoints:
  - id: C-FWD-ARRAY
    requirement: REQ-FWD-ARRAY
    stimulus: 分别改变阵列选择（含第 6 位），保持并切换全选与请求背景。驱动两侧完整二值向量，包含单字段对照和同窗并行变化。
    observation: 组合求值稳定后一次采齐全体输入与输出；本点 mbist_array（输入）与 toPipeline_0_array（输出）各 7 位 [6:0]。
    comparison: 从冻结的驱动向量取 mbist_array 的全 7 位作 expected，核对采样输入与驱动一致，再以无符号全宽度精确相等比较 toPipeline_0_array。
    completion: 每个有效向量窗口此点恰好观察并比较一次，并与同窗其余十个检查点对账；窗口中缺项、重复项或跨窗项为错误。
    source: inputs/rtl/MbistIntfL2.sv#L27
    basis: inferred
  - id: C-FWD-ALL
    requirement: REQ-FWD-ALL
    stimulus: 翻转全选，保持一组可区分的阵列选择及请求背景。驱动两侧完整二值向量，包含单字段对照和同窗并行变化。
    observation: 组合求值稳定后一次采齐全体输入与输出；本点 mbist_all（输入）与 toPipeline_0_all（输出）各 1 位（单比特）。
    comparison: 从冻结的驱动向量取 mbist_all 的全 1 位作 expected，核对采样输入与驱动一致，再以无符号全宽度精确相等比较 toPipeline_0_all。
    completion: 每个有效向量窗口此点恰好观察并比较一次，并与同窗其余十个检查点对账；窗口中缺项、重复项或跨窗项为错误。
    source: inputs/rtl/MbistIntfL2.sv#L28
    basis: inferred
  - id: C-FWD-REQ
    requirement: REQ-FWD-REQ
    stimulus: 分别在确认低、高时翻转请求，其他字段保持可区分。驱动两侧完整二值向量，包含单字段对照和同窗并行变化。
    observation: 组合求值稳定后一次采齐全体输入与输出；本点 mbist_req（输入）与 toPipeline_0_req（输出）各 1 位（单比特）。
    comparison: 从冻结的驱动向量取 mbist_req 的全 1 位作 expected，核对采样输入与驱动一致，再以无符号全宽度精确相等比较 toPipeline_0_req。
    completion: 每个有效向量窗口此点恰好观察并比较一次，并与同窗其余十个检查点对账；窗口中缺项、重复项或跨窗项为错误。
    source: inputs/rtl/MbistIntfL2.sv#L29
    basis: inferred
  - id: C-FWD-WRITEEN
    requirement: REQ-FWD-WRITEEN
    stimulus: 分别在读使能低、高时翻转写使能，包含请求低的组合。驱动两侧完整二值向量，包含单字段对照和同窗并行变化。
    observation: 组合求值稳定后一次采齐全体输入与输出；本点 mbist_writeen（输入）与 toPipeline_0_writeen（输出）各 1 位（单比特）。
    comparison: 从冻结的驱动向量取 mbist_writeen 的全 1 位作 expected，核对采样输入与驱动一致，再以无符号全宽度精确相等比较 toPipeline_0_writeen。
    completion: 每个有效向量窗口此点恰好观察并比较一次，并与同窗其余十个检查点对账；窗口中缺项、重复项或跨窗项为错误。
    source: inputs/rtl/MbistIntfL2.sv#L30
    basis: inferred
  - id: C-FWD-BE
    requirement: REQ-FWD-BE
    stimulus: 改变掩码含第 63 位，覆盖请求或写使能为低以及写数据固定。驱动两侧完整二值向量，包含单字段对照和同窗并行变化。
    observation: 组合求值稳定后一次采齐全体输入与输出；本点 mbist_be（输入）与 toPipeline_0_be（输出）各 64 位 [63:0]。
    comparison: 从冻结的驱动向量取 mbist_be 的全 64 位作 expected，核对采样输入与驱动一致，再以无符号全宽度精确相等比较 toPipeline_0_be。
    completion: 每个有效向量窗口此点恰好观察并比较一次，并与同窗其余十个检查点对账；窗口中缺项、重复项或跨窗项为错误。
    source: inputs/rtl/MbistIntfL2.sv#L31
    basis: inferred
  - id: C-FWD-ADDR
    requirement: REQ-FWD-ADDR
    stimulus: 改变写地址含第 12 位，保持一个不同的读地址，覆盖写使能低。驱动两侧完整二值向量，包含单字段对照和同窗并行变化。
    observation: 组合求值稳定后一次采齐全体输入与输出；本点 mbist_addr（输入）与 toPipeline_0_addr（输出）各 13 位 [12:0]。
    comparison: 从冻结的驱动向量取 mbist_addr 的全 13 位作 expected，核对采样输入与驱动一致，再以无符号全宽度精确相等比较 toPipeline_0_addr。
    completion: 每个有效向量窗口此点恰好观察并比较一次，并与同窗其余十个检查点对账；窗口中缺项、重复项或跨窗项为错误。
    source: inputs/rtl/MbistIntfL2.sv#L32
    basis: inferred
  - id: C-FWD-INDATA
    requirement: REQ-FWD-INDATA
    stimulus: 改变写数据含第 255 位，保持不同的返回数据，覆盖写使能低与不同掩码。驱动两侧完整二值向量，包含单字段对照和同窗并行变化。
    observation: 组合求值稳定后一次采齐全体输入与输出；本点 mbist_indata（输入）与 toPipeline_0_indata（输出）各 256 位 [255:0]。
    comparison: 从冻结的驱动向量取 mbist_indata 的全 256 位作 expected，核对采样输入与驱动一致，再以无符号全宽度精确相等比较 toPipeline_0_indata。
    completion: 每个有效向量窗口此点恰好观察并比较一次，并与同窗其余十个检查点对账；窗口中缺项、重复项或跨窗项为错误。
    source: inputs/rtl/MbistIntfL2.sv#L33
    basis: inferred
  - id: C-FWD-READEN
    requirement: REQ-FWD-READEN
    stimulus: 分别在写使能低、高时翻转读使能，包含请求低的组合。驱动两侧完整二值向量，包含单字段对照和同窗并行变化。
    observation: 组合求值稳定后一次采齐全体输入与输出；本点 mbist_readen（输入）与 toPipeline_0_readen（输出）各 1 位（单比特）。
    comparison: 从冻结的驱动向量取 mbist_readen 的全 1 位作 expected，核对采样输入与驱动一致，再以无符号全宽度精确相等比较 toPipeline_0_readen。
    completion: 每个有效向量窗口此点恰好观察并比较一次，并与同窗其余十个检查点对账；窗口中缺项、重复项或跨窗项为错误。
    source: inputs/rtl/MbistIntfL2.sv#L34
    basis: inferred
  - id: C-FWD-ADDR-RD
    requirement: REQ-FWD-ADDR-RD
    stimulus: 改变读地址含第 12 位，保持一个不同的写地址，覆盖读使能低。驱动两侧完整二值向量，包含单字段对照和同窗并行变化。
    observation: 组合求值稳定后一次采齐全体输入与输出；本点 mbist_addr_rd（输入）与 toPipeline_0_addr_rd（输出）各 13 位 [12:0]。
    comparison: 从冻结的驱动向量取 mbist_addr_rd 的全 13 位作 expected，核对采样输入与驱动一致，再以无符号全宽度精确相等比较 toPipeline_0_addr_rd。
    completion: 每个有效向量窗口此点恰好观察并比较一次，并与同窗其余十个检查点对账；窗口中缺项、重复项或跨窗项为错误。
    source: inputs/rtl/MbistIntfL2.sv#L35
    basis: inferred
  - id: C-RET-ACK
    requirement: REQ-RET-ACK
    stimulus: 保持非零返回数据，分别在请求低、高时翻转流水线确认。驱动两侧完整二值向量，包含单字段对照和同窗并行变化。
    observation: 组合求值稳定后一次采齐全体输入与输出；本点 toPipeline_0_ack（输入）与 mbist_ack（输出）各 1 位（单比特）。
    comparison: 从冻结的驱动向量取 toPipeline_0_ack 的全 1 位作 expected，核对采样输入与驱动一致，再以无符号全宽度精确相等比较 mbist_ack。
    completion: 每个有效向量窗口此点恰好观察并比较一次，并与同窗其余十个检查点对账；窗口中缺项、重复项或跨窗项为错误。
    source: inputs/rtl/MbistIntfL2.sv#L36
    basis: inferred
  - id: C-RET-OUTDATA
    requirement: REQ-RET-OUTDATA
    stimulus: 分别在确认低、高时改变返回数据含第 255 位，保持不同的写数据，包含请求低。驱动两侧完整二值向量，包含单字段对照和同窗并行变化。
    observation: 组合求值稳定后一次采齐全体输入与输出；本点 toPipeline_0_outdata（输入）与 mbist_outdata（输出）各 256 位 [255:0]。
    comparison: 从冻结的驱动向量取 toPipeline_0_outdata 的全 256 位作 expected，核对采样输入与驱动一致，再以无符号全宽度精确相等比较 mbist_outdata。
    completion: 每个有效向量窗口此点恰好观察并比较一次，并与同窗其余十个检查点对账；窗口中缺项、重复项或跨窗项为错误。
    source: inputs/rtl/MbistIntfL2.sv#L37
    basis: inferred
  - id: C-OPEN-PROTOCOL-01
    requirement: OPEN-PROTOCOL-01
    stimulus: 登记当前版本独立协议后确定合法历史、编码、掩码、并发与响应场景。
    observation: 实际生产者编码及实际消费者采样与字段解释。
    comparison: 待独立合同定义预期及对照，当前保持 OPEN。
    completion: 取得外部依据及对应执行证据后，按开放项与关闭条件对账。
    source: inputs/rtl2spec/MbistIntfL2_design_document_zh.md#L227
    basis: open
  - id: C-OPEN-PARENT-01
    requirement: OPEN-PARENT-01
    stimulus: 取得父级原件和完整连线后识别合同规定应可达的配置，再发起允许的读写及恢复场景。
    observation: 父级实例的实际驱动和消费，以及应可达配置的实际接受、存储结果和同身份返回。
    comparison: 以原件复核已登记的端接旁证，按合同核对可达性和适用的事务结果，当前保持 OPEN。
    completion: 核对原件、完整连线和适用合同，按请求身份对账实际接受、存储副作用、响应和恢复，确认合同规定应禁用的路径。
    source: inputs/rtl2spec/MbistIntfL2_design_document_zh.md#L228
    basis: open
  - id: C-OPEN-X-01
    requirement: OPEN-X-01
    stimulus: 取得四态合同后用支持四态的环境施加允许的 X/Z。
    observation: 合同指定窗口内的逐位四态输入和输出。
    comparison: 等待四态规则，再做完整四态比较，当前保持 OPEN。
    completion: 外部依据和相应执行证据到位后，按开放项与关闭条件对账；叶级结构观测不计入此项。
    source: inputs/rtl2spec/MbistIntfL2_design_document_zh.md#L229
    basis: open
```


## 检查点执行约定

下表的左右端口分别是 DUT 输入和输出。前九条从 MBIST 控制端传到 L2 流水线，后两条从流水线返回控制端。逐行来源给出最低层的当前静态依据，受理条款及端口表由同一 RTL 派生，证据等级均为 `inferred`。expected 取自测试驱动向量，路径配对来自表中 RTL 行，可用于当前实现一致性比较。独立协议正确性需 `OPEN-PROTOCOL-01` 的版本匹配合同，实际端点和消费行为需 `OPEN-PARENT-01` 的当前实例及执行证据。

| 受理条款 | 行为组 | 需求 | 检查点 | DUT 输入 → DUT 输出 | 位宽 | 原始 RTL |
| --- | --- | --- | --- | --- | --- | --- |
| `P-SELECT` | `G-SELECT` | `REQ-FWD-ARRAY` | `C-FWD-ARRAY` | `mbist_array` → `toPipeline_0_array` | 7 [6:0] | [27](../../../manifest/mbist_intf_l2.json) (L27) |
| `P-SELECT` | `G-SELECT` | `REQ-FWD-ALL` | `C-FWD-ALL` | `mbist_all` → `toPipeline_0_all` | 1 | [28](../../../manifest/mbist_intf_l2.json) (L28) |
| `P-SELECT` | `G-SELECT` | `REQ-FWD-REQ` | `C-FWD-REQ` | `mbist_req` → `toPipeline_0_req` | 1 | [29](../../../manifest/mbist_intf_l2.json) (L29) |
| `P-WRITE` | `G-WRITE` | `REQ-FWD-WRITEEN` | `C-FWD-WRITEEN` | `mbist_writeen` → `toPipeline_0_writeen` | 1 | [30](../../../manifest/mbist_intf_l2.json) (L30) |
| `P-WRITE` | `G-WRITE` | `REQ-FWD-BE` | `C-FWD-BE` | `mbist_be` → `toPipeline_0_be` | 64 [63:0] | [31](../../../manifest/mbist_intf_l2.json) (L31) |
| `P-WRITE` | `G-WRITE` | `REQ-FWD-ADDR` | `C-FWD-ADDR` | `mbist_addr` → `toPipeline_0_addr` | 13 [12:0] | [32](../../../manifest/mbist_intf_l2.json) (L32) |
| `P-WRITE` | `G-WRITE` | `REQ-FWD-INDATA` | `C-FWD-INDATA` | `mbist_indata` → `toPipeline_0_indata` | 256 [255:0] | [33](../../../manifest/mbist_intf_l2.json) (L33) |
| `P-READ` | `G-READ` | `REQ-FWD-READEN` | `C-FWD-READEN` | `mbist_readen` → `toPipeline_0_readen` | 1 | [34](../../../manifest/mbist_intf_l2.json) (L34) |
| `P-READ` | `G-READ` | `REQ-FWD-ADDR-RD` | `C-FWD-ADDR-RD` | `mbist_addr_rd` → `toPipeline_0_addr_rd` | 13 [12:0] | [35](../../../manifest/mbist_intf_l2.json) (L35) |
| `P-RETURN` | `G-RETURN` | `REQ-RET-ACK` | `C-RET-ACK` | `toPipeline_0_ack` → `mbist_ack` | 1 | [36](../../../manifest/mbist_intf_l2.json) (L36) |
| `P-RETURN` | `G-RETURN` | `REQ-RET-OUTDATA` | `C-RET-OUTDATA` | `toPipeline_0_outdata` → `mbist_outdata` | 256 [255:0] | [37](../../../manifest/mbist_intf_l2.json) (L37) |

- 每个向量先由驱动端登记唯一窗口 ID 和完整输入期望，共 11 项。写齐两侧输入，完成组合求值，再于输入继续保持的稳定窗口保存一次快照，采齐 11 个输入和 11 个输出。采样以组合稳定为界，无本地时钟沿或握手触发。求值后的读取须有界，未取得稳定窗口即报采样错误。驱动和原生端口绑定须复核符号、方向与完整导出位宽。
- 比较器以窗口 ID 和检查点 ID 对账。每窗预期一次包含 22 个字段的快照和 11 条不同检查点的输出比较。先核对实际输入与冻结的驱动值一致，再用未裁剪、未掩蔽的同宽无符号位向量作精确相等比较。绑定缺失、越宽、驱动与采样输入不符、提前或滞后取样均须保留诊断。只有驱动和取样有效时，稳定输出的比较差异才成为 DUT 不一致候选。
- 对计划的 `N` 个窗口应得到 `N` 个唯一快照与 `11 × N` 个唯一的窗口、检查点配对，每点恰好 `N` 次。到窗口截止仍未收到快照或比较项则记缺失，同一键再现则记重复，未登记窗口或检查点则记意外；分别保留窗口 ID、检查点、原始两侧位值和差异位。样本计数不依赖信号变化，同值的两个已登记窗口各有一次义务，单窗中持续的 ack 电平也只比较一次。结束时核对无未结论的已登记窗口。
- 每个字段做独变对照。只改变该输入，同窗比较其对应输出与新驱动值，并确认其余十个输出各等于相应的未变驱动值。对读写地址和正反向数据使用互异的非对称值，两者分别独变，再在同窗给出不同的新值或对换码型。五个 1 位字段 `all`、`req`、`writeen`、`readen` 和 `ack` 分别翻转，其余控制位保持能区分错接的值。并行向量检查路径耦合，相邻窗口交替向量检查陈旧输出。
- 选择组在 `req × all` 四格各改变阵列值，同时比较三个选择字段。写组在 `req × writeen` 四格各独立改变掩码、写地址和写数据，两种写使能下均检查原样透传及掩码与写数据互不修改。读组在 `req` 两档各覆盖 `readen × writeen` 四格，每格改变可与写地址区分的读地址，包含两个使能同高以及读使能为低的情形。上述各组在 `req=0` 时仍按完整位宽比较所有输出。
- 返回组在 `req × ack` 四格各独立改变 256 位返回数据，包含 `req=1, ack=0`。固定非零返回数据，在两个请求背景分别翻转 `ack`，同时比较返回数据。在读、写使能各自改变及同高时核对两个反向字段。每次反向输入变化均同步比较九条正向输出，每次正向输入变化均同步比较两条反向输出。各电平组合在本层为结构探针，生产合法性由 `OPEN-PROTOCOL-01` 确认。
- 单比特字段各取 0 和 1。7、13、64 和 256 位字段各使用全零、全一、以全零为基准从最低到最高位逐位单置一的向量，以及非对称混合码型。仅对已知、稳定且完成预期比较并通过的结构样本计功能覆盖。保存窗口输入输出和比较差异，场景与分箱实现留待后续阶段。
- 检查器的拟正反对照含正确快照、最高位被清零、同宽地址交换、写数据和返回数据交换、控制位错接、`req=0` 时错误清零正向载荷、`ack=0` 时错误清零返回数据，以及陈旧、缺失、重复和跨窗记录。四态、父级事务与独立协议的检查依各 OPEN 关闭条件执行，`OPEN-EXEC-01` 保留原生端口读写、实际比较和动态执行证据。



## 来源逐行审阅

本轮逐行审阅采用 input_inventory 中的两份受理原件。设计文档 399 个物理行中有 265 个非空行，158 行关联检查点，107 行标为 `IGNORE`。质量复核 62 个物理行中有 37 个非空行，15 行关联检查点，22 行标为 `IGNORE`。空行无映射义务。逐行表保留每条 `IGNORE` 的原因，包括章节导航、表格结构、生成元数据和仍需外部执行证据的状态行。两份原件均与已盘点版本绑定。[输入盘点](../../../manifest/mbist_intf_l2.json) · [逐行映射](../../../manifest/mbist_intf_l2.json)

### 3.4.2 复核范围与修正

使用 requirements-boundary 方法向两个方向核对。先从受理设计文档的 `P-*`、Testplan、覆盖和场景逐项展开义务，与质量复核所述的 3 + 4 + 2 + 2 条赋值对照。再从原始 RTL 第 3–24 行、预处理对应行和端口表回查附录 A 的 22 个端口，从第 27–37 行反查 11 个稳定需求、检查点及行为归属。两个方向均复核输入/输出方向、完整位宽和每项驱动、稳定观察、比较、完成义务。当前闭包的已知二值结构候选保持 `inferred`。四项 OPEN 的承接方和关闭证据见[开放项与关闭条件](#开放项与关闭条件)。[原始 RTL](../../../manifest/mbist_intf_l2.json) · [预处理 RTL](../../../manifest/mbist_intf_l2.json) · [行号对应](../../../manifest/mbist_intf_l2.json) · [端口表](../../../manifest/mbist_intf_l2.json)

本步补齐代表行背后的联合义务，明确一位同宽字段错接正反对照、使能同高时的双向检查、请求低时的完整正向比较，以及只在稳定比较通过后计覆盖。将协议和父级分组、要求、检查点的来源从派工标题或基线模块 ID 改指原文第 227 和 228 行的对应条款。补记当前实例的版本锁定端接旁证和待取得的父级证据，并按本地最终回执核对质量复核第 38 行的历史状态。字段 ID、方向、宽度、检查点 ID 及已验收逐行映射范围沿用。

| 受理原件与行号 | 代表索引背后的全部义务及承接 |
| --- | --- |
| 设计文档 8、12–30、40–48、54–65、69–70、162、303、306、319 | 九条正向及两条反向各自组合传播，第 12、21、69 行指向正向三组，第 13、22、70 行指向返回组。第 44、46、65 行覆盖两侧独立驱动、无门控、请求低时变化、使能同高及稳定观察。第 45、47–48、54–55、65 行同时承接本地无接受、背压、缓存、复位、仲裁和本地错误处理的结构边界。外部合法性、接受、返回有效/归属、消费和恢复分别由 `C-OPEN-PROTOCOL-01` 和 `C-OPEN-PARENT-01` 跟踪。 |
| 设计文档 75–89、164、173、182、204、327、336、343–355，质量复核 10 | `G-SELECT` 包含 `C-FWD-ARRAY`、`C-FWD-ALL`、`C-FWD-REQ`，分别为 7、1、1 位正向比较。全选和阵列分别及同时变化，在 `req × all` 四格比较三项。第 85 行的全选解释交 `C-OPEN-PROTOCOL-01`。 |
| 设计文档 91–105、165、174、183、205、328、337、357–369，质量复核 11 | `G-WRITE` 包含 `C-FWD-WRITEEN`、`C-FWD-BE`、`C-FWD-ADDR`、`C-FWD-INDATA`，分别为 1、64、13、256 位正向比较。在 `req × writeen` 四格分别改变三个载荷，包含写使能低时的透传。第 101 行的存储写副作用交 `C-OPEN-PARENT-01`。 |
| 设计文档 107–121、166、175、184、206、329、338、371–383，质量复核 12 | `G-READ` 包含 `C-FWD-READEN`、`C-FWD-ADDR-RD`，分别为 1、13 位正向比较。在请求两档下扫描读写使能四格，读写地址分别独变且同窗可区分。第 117 行的生产并发合法性及外部仲裁交 `C-OPEN-PROTOCOL-01` 和 `C-OPEN-PARENT-01`。 |
| 设计文档 123–137、167、176、185、207、330、339、385–397，质量复核 13 | `G-RETURN` 包含 `C-RET-ACK`、`C-RET-OUTDATA`，分别为 1、256 位反向比较，与 `C-FWD-REQ` 以及读写使能检查点联合检查双向独立性。第 133 行的响应归属、时限、有效采样随 `C-OPEN-PROTOCOL-01` 和 `C-OPEN-PARENT-01` 承接。 |
| 设计文档 145–147、153–158、187、195–198、211、215、219，质量复核 15 | 共享的全位宽、同宽字段错接、双向稳定、逐字段对照与完成义务适用于 11 个本层点。第 147、196、198、211 行的外部合法历史、四态或父级可观察性各归对应 OPEN。第 156、215、219 行的形式化 harness 应在已知稳定的完整公开端口上绑定四组共 11 个等价式，保存原窗口与反例，属性及覆盖执行状态归 `OPEN-EXEC-01`。 |
| 设计文档 34、225–240、246–267、275、282、291–297、303–306、312–315，质量复核 6、21–24、28、32、36–38、44、54、58–60 | 附录 A 每行索引唯一检查点，每点对应两条端口声明。第 275、297、312 行的位宽或接口证据对应 22 端口，第 313、314 行分别承接九条正向与两条反向检查。身份、版本和验收收据用于证据绑定。静态 I/O Pass 只覆盖端口映射。两份原文中的协议、父级、四态和执行状态逐项落到现有四个 OPEN，父级实际端接同时引用本规格的版本锁定旁证。 |

### IGNORE 理由复核

两份原文的 129 个 `IGNORE` 逐项与原文核过。章节导航的语义由正文承担，表头和分隔行由表格数据行承担，Mermaid 围栏和方向声明由第 69–70 行的边承担，生成及文档控制元数据用于身份与证据定位。设计文档第 156、230、238–239、305 行含形式化观察、验收或未执行范围，义务保留于上述共享检查和 `OPEN-EXEC-01`，其中第 305 行的父级操作另归 `OPEN-PARENT-01`。质量复核第 32、60 行的 `Unrun` 归 `OPEN-EXEC-01`，第 38、54 行的收据时点及静态验收范围见工程入口与资料用途。设计文档第 315 行的派工元数据对应本轮对象与绑定。已验收代表索引继续承担逐行定位，独立条款通过本节及检查点执行约定展开。

生成包的路径写法沿用在原文。当前工作区的编译证据路径为 `inputs/rtl/MbistIntfL2.sv`，端口与预处理证据位于 `inputs/rtl2spec/evidence/`。本步只形成规格复核结论。动态检查、覆盖、形式化和集成判定各以对应执行证据为准。[受理设计文档](../../../manifest/mbist_intf_l2.json) · [质量复核](../../../manifest/mbist_intf_l2.json)
