
# data_storage 设计规格

## 当前基线与输入盘点

本轮对象为 `l2/data_storage`，工程 DUT 键为 `data_storage`，RTL top 为 `DataStorage`。版本锁定为 XiangShan 公开主线 `public-9b0eeb0a5`、commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`、`DefaultConfig`，来源为 [baseline.json](../../../manifest/data_storage.json)。本轮不是对历史 `public-292ba8ef6` 结果的复用或重新签发。

[输入盘点](../../../manifest/data_storage.json)登记 11 个 RTL 文件，`document_mode=derive`，未提供独立输入文档。11 个文件的 SHA-256 均与 `baseline.json` 一致；`inputs/rtl/DataStorage.sv` 当前 SHA-256 为 `80e472952d0afb6a9b76fbf7c84f1c8f9363fc666bfcbbfbb6e8703c369504c1`。登记构建配方以 `DataStorage.sv` 为入口，并加入其余 10 个 RTL 依赖，无额外宏、include 目录或 timing 选项。

当前 `DataStorage` 没有 Verilog 参数列表，接口是生成后的静态配置形状：77 个端口（73 入、4 出），包含 512 位普通行数据、3 位 way、10 位 set、13 位 MBIST 地址和 8 组各 7 位 DFT 控制。候选结构解释为 `set[0]` 选择两个 bank，`{way[2:0], set[9:1]}` 形成 12 位片内地址；每个 bank 有 4 个 4096×137 单端口分片，候选数据映射为每片 128 位载荷加 9 位 ECC。上述行为解释仅来自 RTL 与历史参考，属于 `inferred`，不能单独作为独立正确性证明。

## 历史参考与变更边界

`previous_project` 是只读历史参考，不是本轮证据源。旧规格记录基线为 `public-292ba8ef6 / DefaultConfig`，顶层旧 SHA-256 为 `7f14603abd38ff36b4daa70f756d86bc507ef1a8f6d10dfef0d191ab2d2d390d`，与本轮顶层 SHA-256 不同。旧交付摘要为 `INCOMPLETE`，其 84 个历史 PASS、33 个功能节点、51 个自检节点、6 个 `deferred` 场景、5 个 OPEN 要求及 3 个未确认静态候选均不得计入本轮。

脚手架后工作区中出现的 `model.py`、`checker.py`、`coverage.py`、`env/` 与 `tests/` 和 `previous_project` 对应文件哈希一致；本阶段只登记其存在，不把它们视为新基线已验实现。历史 RTL 文件未随工作区提供，因此当前只能确认顶层哈希已变化，不能对 11 个文件逐字节判定变更。后续必须先在当前 RTL 上完成源码差异、内部绑定节点对应、受影响测试与覆盖 bin 审计，再复用或修改代码；旧构建回执、旧 native 包、旧签名运行与旧覆盖均无效。

## DUT 责任边界

| 接口或行为 | 生产者与输入 | DUT 本层责任 | 消费者、上层或残余 |
| --- | --- | --- | --- |
| 普通读写 | L2 上游提供 `clock`、`reset`、`io_en`、`io_req_valid`、way、set、写使能与 512 位写数据 | 采样入口资格，形成 bank 保持与读标记，选通四片 SRAM，编码写入并返回 512 位原始载荷及聚合错误 | 无 ready、输出 valid 或消费反馈；真实 s3 发起、同 bank MCP2 调度、s5 资格、返回源与 release buffer 归父级合同 |
| MBIST | MBIST 控制器提供 6 位片号、广播、请求、读写使能、13 位地址、be 与 137 位原始字 | 采样 ACK，分发至片号 `0x1B-0x22` 对应分片，复用目标地址与命令，捕获并选择 137 位原始字 | 控制器合法命令、保持/撤回、普通互斥、地址 bit 12、独立写地址、be 与外部消费条件未确认 |
| ECC | 普通写载荷或隔离 MBIST 原始字 | 形成每片 137 位码字，读窗汇总每片错误并保留原始载荷 | 精确码位映射、权威向量、合法注入、可检测错误范围及上层纠正/恢复未确认 |
| DFT 与时钟控制 | 外部驱动 8 组 `ram_hold`、旁路位、辅助时钟选择和 `cgen` | 形成分片门控、写保持和辅助时钟选择；当前行为外壳将旁路位连到外壳输入 | 实体 SRAM 宏、安全切换窗口、复位静默及真实宏副作用不在当前闭包内 |
| 复位 | 系统驱动高有效 `reset` | 清除控制历史、保持/读标记、MBIST 分发与捕获资格，并屏蔽空选择输出 | 同刻主沿、复位期间仍有目标边沿及物理宏复位语义需独立诊断或合同 |

父级实现、外部 MBIST 控制器、实体 SRAM 宏、系统 ECC 恢复与跨层签核不属于本 DUT 闭包。叶级输出或行为模型结果不能替代这些责任层的证据。

## 接口、时钟复位与观察面

`DataStorage` 为无 Verilog 参数的静态生成顶层，共 77 个端口（73 个输入、4 个输出）。下表只把顶层导出且源中确有读写者的字段列为公开观察面；内部层次信号用于追溯因果，不因未导出而取消父级需要的行为义务，也不把端口现状本身当成独立正确性依据。

| 接口组 | 方向、位宽与字段 | 本层时序与合法前提 | 观察边界与残余 |
| --- | --- | --- | --- |
| 时钟与复位 | 输入 `clock`（1）、`reset`（1） | `clock` 是主采样沿；`reset` 在普通历史、MBIST 分发和模板控制寄存器上异步高有效，且没有 reset ACK、保持或释放完成信号。正向复位前态先令普通请求、MBIST、测试时钟和辅助时钟静默；复位高期间的同刻目标沿与非静默历史单列为诊断。 | 复位清控制资格并使空选择公开输出稳定为零；`array_4096x137.Memory` 和模板 `rdataReg` 不接复位，已在真实目标沿提交的字不能假定被回滚，旧捕获字也不能假定被清零。 |
| 普通读写 | 输入 `io_en`（1）、`io_req_valid`（1）、`io_req_bits_way`（3）、`io_req_bits_set`（10）、`io_req_bits_wen`（1）、`io_wdata_data`（512）；输出 `io_rdata_data`（512）、`io_error`（1） | `io_en` 与 `io_req_valid` 在上升沿同时为 1 时表示当前入口请求被采样；接口没有 ready、stall、响应 valid 或写完成信号，不得补成握手协议。`set[0]` 选 bank，`{way,set[9:1]}` 是 12 位局部地址；写请求不建立读标记。 | 读结果在请求 N 后的一级、二级读 bank 标记推进后出现，但真正阵列边沿和同 bank 后继访问会影响数据来源；`io_rdata_data` 仅拼回四段原始载荷，`io_error` 仅给选中 bank 的聚合结果。父级 s3 发起资格、s5 消费身份、返回源和 release buffer 仍由 `OPEN-PARENT-CONTRACT` 承接。 |
| MBIST | 输入 `boreChildrenBd_bore_array`（6）、`boreChildrenBd_bore_all`（1）、`boreChildrenBd_bore_req`（1）、`boreChildrenBd_bore_writeen`（1）、`boreChildrenBd_bore_be`（1）、`boreChildrenBd_bore_addr`（13）、`boreChildrenBd_bore_indata`（137）、`boreChildrenBd_bore_readen`（1）、`boreChildrenBd_bore_addr_rd`（13）；输出 `boreChildrenBd_bore_ack`（1）、`boreChildrenBd_bore_outdata`（137） | 候选片号范围为 `0x1B-0x22`，依次映射 bank 0 的 4 个分片和 bank 1 的 4 个分片。`mbist_all` 可独立激活全部分发，`mbist_req` 仅在片号命中时激活；`ack` 是采样后的 `req`，不是目标提交或读数据有效指示。公开 `outdata` 只按锁存的 6 位编号选择命中片，`all` 不直接并入公开 OR。 | 6 位锁存编号用于命中与公开复用；进入模板的编号线在部分分片收窄为 5 位且模板内部未使用。`addr_rd[11:0]` 是当前唯一接到目标阵列地址的字段，`addr[12:0]`、`be` 与 `selectedOH` 当前不改变模板阵列访问；控制器合法命令、保持/撤回、普通互斥、bit 12、掩码、编号线和外部消费窗口未确认，保留为 OPEN。 |
| DFT 与时钟控制 | 8 组、每组 7 个输入，分别对应 `ram_hold`、`ram_bypass`、`ram_bp_clken`、`ram_aux_clk`、`ram_aux_ckbp`、`ram_mcp_hold`、`cgen`（合计 56 个输入） | `cgen` 为门控单元 `TE` 旁路，`ram_aux_ckbp` 组合选择 `ram_aux_clk`，`ram_mcp_hold` 屏蔽门控 `E`，`ram_hold` 抑制 `finalRamWen`；行为外壳中的 `ram_bypass`、`ram_bp_clken` 没有内部消费者。 | 顶层不导出逐片门控/辅助时钟、`RW0_en/wmode` 或写保持状态；安全低相位、禁止热切换、复位静默和实体宏旁路语义由 `OPEN-DFT-MACRO` 承接。 |

后续独立观察按三层记录：顶层公开输出、`DataStorage` 内 `mbistPl`/两 bank 包装与读标记、以及每个 bank 四个模板和承载阵列的真实目标沿。`SRAMTemplate` 的 `rdataReg` 在 `clock` 上升沿按 `respReg[0]` 捕获，阵列存储体则在各自门控后的 `RW0_clk` 上升沿按 `RW0_en` 读写；这两个时钟域不能混成一个“完成”事件。顶层缺少逐片观察端口不缩小 `RAM` 提交、隔离、ECC、MBIST 与复位要求，也不授权把内部候选节点当成已确认设计合同。

## 源码定位与依据状态

当前 `document_mode=derive`，`inputs/` 没有独立的同版本接口或微架构文档，因此本轮没有 `confirmed` 行为要求。`previous_project` 仅用于保留稳定 ID、历史残余主题和待确认来源，不是当前基线的独立 oracle，也不能把旧运行结论带入本轮。结构化条目中的 `source` 使用工作区内可直接解析的源文件路径；精确行位置如下表，主定位与补充定位都指向本工作区当前 RTL。

| 范围 | 当前 RTL 主定位 | 补充定位 | 依据状态 |
| --- | --- | --- | --- |
| `P-INGRESS` | `inputs/rtl/DataStorage.sv:L147-L150`、`L294-L309` | `L46-L124` 为导出端口 | `inferred` |
| `P-HOLD` | `inputs/rtl/DataStorage.sv:L284-L352` | `L470-L549`、`L586-L664` 为两 bank 接线 | `inferred` |
| `P-STORAGE` | `inputs/rtl/SRAMTemplate_335.sv:L90-L162` | `inputs/rtl/array_4096x137.sv:L60-L102`；`inputs/rtl/GatedSplittedSRAM.sv:L102-L283` | `inferred` |
| `P-READ` | `inputs/rtl/DataStorage.sv:L302-L326` | `L760-L887` 为选中 bank 的输出与错误归并 | `inferred` |
| `P-ECC-CODE-RULE`、`P-ECC` | `inputs/rtl/DataStorage.sv:L151-L283` | `L760-L887` 为综合征与错误聚合；独立码制资料缺失 | `inferred`（完整产品规则另列 `open`） |
| `P-MBIST-SELECT` | `inputs/rtl/L2DataStorage.sv:L150-L221` | `L266-L341` 为 ACK、分发、广播和输出选择 | `inferred` |
| `P-MBIST-TARGET` | `inputs/rtl/SRAMTemplate_335.sv:L90-L162` | `inputs/rtl/SRAMTemplate_340.sv:L90-L162` 与之同构；`inputs/rtl/L2DataStorage.sv:L276-L341`、`inputs/rtl/GatedSplittedSRAM.sv:L19-L51,L130-L228` 记录 6→5 位编号线及未使用状态 | `inferred` |
| `P-MBIST-CAPTURE` | `inputs/rtl/SRAMTemplate_340.sv:L90-L116` | `L150-L162` 为目标阵列；`L2DataStorage.sv:L266-L269` 为公开归并 | `inferred` |
| `P-DFT-CLOCK` | `inputs/rtl/MbistClockGateCell_255.sv:L15-L26` | `ClockGate.sv:L10-L13`、`ClockMux.sv:L9`、`SRAMTemplate_335.sv:L90-L162` | `inferred` |
| `P-DFT-BYPASS` | `inputs/rtl/sram_array_1p4096x137m137s1h1l2b_l2_dat.sv:L2-L20` | 两个行为外壳中的旁路端口均无内部调用 | `inferred` |
| `P-RESET` | `inputs/rtl/DataStorage.sv:L320-L352` | `L2DataStorage.sv:L188-L220`、`SRAMTemplate_335.sv:L101-L116`、`array_4096x137.sv:L69-L101` | `inferred` |
| 父级、ECC、MBIST、DFT、执行 OPEN | `previous_project/docs/spec/verification/data_storage.md` 或 `COVERAGE-POLICY.json` | 待同基线独立合同和本轮受管运行 | `open` |

## 主要风险与开放项

| 风险 | 影响 | 处置与关闭条件 |
| --- | --- | --- |
| 缺独立接口/微架构合同 | 不能把 RTL 行为或历史规格升格为 `confirmed` | 所有行为要求保持 `inferred/open`；取得与 `public-9b0eeb0a5` 同版本的独立资料后再确认 |
| 新 RTL 与旧内部绑定可能错位 | 旧 monitor、历史脚本和覆盖观察可能绑定错误或漏采样 | 在当前 native 构建上重新核对层次、位宽、读写者和时钟相位，完成节点对应后再复用 |
| 普通接口无 ready/valid | 入口接受、目标提交与外部消费可能被混为同一完成事件 | 分别记录入口 N、真实分片访问边沿、N+1 公开读窗及父级消费；禁止以 ACK、数据变化或覆盖命中替代完成 |
| 同 bank 紧邻请求与读窗竞争 | 旧副本、新请求或 N+1 同 bank 访问可能改变结果 | 正向域先采用空拍或交替 bank；紧邻同 bank 只作叶级诊断，并由父级合同决定产品合法域 |
| MBIST 13 位地址与目标 12 位地址不等宽 | bit 12、独立 `addr_rd`、be 与片选语义可能被错误推断 | 同步观察完整输入、分发、目标地址、使能和 R+2 捕获；在控制器合同确认前保持 OPEN |
| ECC 仅公开聚合错误 | 无法定位分片、区分纠正类别或证明系统恢复 | 独立数学关系只作条件对照；产品位序、注入权限和上层恢复由 ECC/集成负责人提供 |
| DFT 仅含行为外壳 | 旁路位与 `bp_clken` 的实体宏行为不可由当前模型证明 | 实体宏规格、绑定、安全时钟窗口和复位约束由 DFT/宏负责人提供 |
| 复位同刻与非静默历史 | 控制清除、旧捕获资格和真实目标提交可能具有不同相位 | 常规正向场景先建立静默复位；同刻、非静默和物理跨域事件单列为受限诊断 |
| 原始覆盖不足 | 行覆盖未严格超过 60% 或 99/99/90、功能 100% 未达到时不能宣称目标完成 | 用当前签名全量定位缺口，区分缺要求、缺激励、缺观察和有不适用依据；不得删 bin、降目标或扩大豁免 |

## 覆盖目标与退出约定

覆盖目标保持不变。最终原始行覆盖率必须严格大于 60%，且原生阈值仍为 line 99%、branch 99%、toggle 90%。每个正权重功能 cover group、point 与 cross 默认目标为 100%，本规格未声明例外。覆盖必须以本轮构建和当前签名全量为准；零点或未命中项须逐项给出独立处置，不能以历史覆盖、旧收据、场景标签或自检通过替代。

报告交付与硬件验收分开判定：

- 报告交付可以披露真实 FAIL、ERROR、XFAIL、XPASS、SKIP、UNCERTAIN、未运行项、覆盖缺口和未确认 OPEN，但必须引用本轮构建、种子、精确 nodeid、实际比较、波形窗口和覆盖原件，不得把失败或未完成改写为通过。
- 硬件验收要求本轮受管构建、真实 DUT、合法激励、独立 expected、持续比较、有界完成、无未偿还义务，并同时达到原始行覆盖 >60%、原生 99/99/90、功能 100% 及全部必验功能要求。真实 FAIL、必验缺口或未解决 OPEN 存在时，只能交付如实披露的 `FAIL/INCOMPLETE`，不能以登记残余自动豁免。
- 当前阶段只完成输入盘点与范围约定，不产生当前 DUT 的构建、动态测试或硬件通过结论。`OPEN-EXECUTION` 继续开放，待后续阶段完成环境、模型、用例、覆盖及当前签名执行证据。

## 行为要求与检查点

以下结构化条目沿用历史稳定 ID，便于后续登记节点对应和真实变更。`source` 中当前 RTL 与只读历史规格仅支持 `inferred`；缺少同基线独立资料的行为保持 `open`。本阶段不将任何 DUT 行为标为 `confirmed`。

```yaml
kind: design
dut: data_storage
behavior_groups:
  - id: G-INGRESS
    behavior: 普通请求采样、地址翻译及 bank 选路
    source: inputs/rtl/DataStorage.sv
    responsibility: L2 上游发起，叶级识别 en/valid、读写和 bank/片内地址；采样资格与真实分片访问分别观察，父级发起资格仍开放。
    requirements:
      - P-INGRESS
  - id: G-MCP2
    behavior: 每 bank 当前请求优先、保持副本与到期
    source: inputs/rtl/DataStorage.sv
    responsibility: 叶级保存并呈现前一请求，当前接受与保持资格按 bank 独立处理；同 bank MCP2 调度与 Hint 例外由父级承接。
    requirements:
      - P-HOLD
  - id: G-STORAGE
    behavior: 整行分段、单端口读写和已提交状态
    source: inputs/rtl/SRAMTemplate_335.sv
    responsibility: 八片分别按目标时钟与使能采样，叶级核对地址、整字覆盖、分片隔离、受抑无写入及已提交状态保持。
    requirements:
      - P-STORAGE
  - id: G-READ-WINDOW
    behavior: 读标记传递、原始结果选择和空窗
    source: inputs/rtl/DataStorage.sv
    responsibility: 叶级在 N+1 读窗选择当时 bank 的实际阵列数据与错误；无公开 valid，真实消费身份由父级负责。
    requirements:
      - P-READ
  - id: G-ECC
    behavior: 每片编码及选中 bank 的错误归并
    source: inputs/rtl/DataStorage.sv
    responsibility: 叶级写入候选码字并在读窗返回原始载荷与聚合错误；产品位序、注入、定位和恢复由 ECC/集成负责人确认。
    requirements:
      - P-ECC-CODE-RULE
      - P-ECC
      - OPEN-ECC-CONTRACT
  - id: G-MBIST-DISPATCH
    behavior: 命令选片、广播、采样 ACK 与保留选择
    source: inputs/rtl/L2DataStorage.sv
    responsibility: 叶级分发至八片并公开采样 ACK 与锁存片号选择；公开 outdata 仅按锁存编号选片，all 不直接并入公开 OR；控制器合法命令、互斥和消费协议仍开放。
    requirements:
      - P-MBIST-SELECT
  - id: G-MBIST-ACCESS
    behavior: 接管后的目标地址、写模式与原始字访问
    source: inputs/rtl/SRAMTemplate_335.sv
    responsibility: 叶级模板负责接管复用、12 位目标地址、局部时钟和整字访问；13 位高位、独立写地址、be、selectedOH 及模板侧较窄或未使用的编号线语义开放。
    requirements:
      - P-MBIST-TARGET
      - OPEN-MBIST-CONTRACT
  - id: G-MBIST-RESULT
    behavior: 分片原始字捕获、公开选片与外部消费
    source: inputs/rtl/SRAMTemplate_340.sv
    responsibility: 叶级负责 R+2 捕获当前阵列值及公开复用；控制器必须独立证明有效消费窗口和任务身份。
    requirements:
      - P-MBIST-CAPTURE
      - P-MBIST-SELECT
      - OPEN-MBIST-CONTRACT
  - id: G-DFT-CLOCK
    behavior: 分片门控、实时写保持和辅助时钟访问
    source: inputs/rtl/MbistClockGateCell_255.sv
    responsibility: 叶级核对主门控、cgen、辅助选择、写抑制及邻片隔离；DFT/宏负责人承接安全切换、复位静默和实体时钟约束。
    requirements:
      - P-DFT-CLOCK
      - OPEN-DFT-MACRO
  - id: G-DFT-WRAPPER
    behavior: 旁路位经过外壳连接的行为边界
    source: inputs/rtl/sram_array_1p4096x137m137s1h1l2b_l2_dat.sv
    responsibility: 当前行为外壳只证明连接与模型对照；实体宏旁路选择及 bp_clken 功能等待宏规格绑定。
    requirements:
      - P-DFT-BYPASS
      - OPEN-DFT-MACRO
  - id: G-RESET
    behavior: 取消控制历史、保持已提交字并重新建立访问
    source: inputs/rtl/DataStorage.sv
    responsibility: 叶级区分异步清控制、空选择公开输出、未复位捕获字和已提交阵列状态；环境负责禁止复位期间非预期目标边沿。
    requirements:
      - P-RESET
      - OPEN-DFT-MACRO
  - id: G-PARENT
    behavior: 真实 s3 发起和 s5 有资格消费
    source: previous_project/docs/spec/verification/data_storage.md
    responsibility: 父级承接请求资格、身份、返回源、release buffer 与 Hint 例外，叶级只提供入口和候选输出。
    requirements:
      - OPEN-PARENT-CONTRACT
  - id: G-EVIDENCE
    behavior: 叶级动态比较、覆盖和跨层签核的证据义务
    source: COVERAGE-POLICY.json
    responsibility: 后续受管执行提供当前 native 构建、签名运行、覆盖和逐身份完成，再分别报告验证交付及硬件状态。
    requirements:
      - OPEN-EXECUTION
requirements:
  - id: P-INGRESS
    statement: 复位释放时，普通入口仅在 io_en 与 io_req_valid 同为 1 时采样新请求；io_req_bits_wen 决定读写，set[0] 与 way/set 高位形成 bank 和 12 位片内地址，写请求不建立读标记。
    precondition: reset 已释放；主时钟采样前控制、way、set 和操作稳定，写操作同时提供稳定 512 位写数据；普通正向输入隔离 MBIST 与 DFT，混合资格只作诊断。
    observation: 对照输入引脚快照、入口接受、bank 选路和分片目标地址；顶层无 ready、拒绝或写完成反馈，目标提交另由 P-STORAGE 检查。
    timing: N 为主时钟上升沿；当前请求在 N 前组合呈现，N 采样 bank 保持副本，且仅读请求置一级读 bank 标记；实际目标仍须另查分片时钟和使能。
    source: inputs/rtl/DataStorage.sv
    basis: inferred
    next_action: 取得同基线父级生产者绑定与独立接口合同，并分别核对入口、目标边沿和可区分回读。
  - id: P-HOLD
    statement: 每 bank 保存最近一次本 bank 采样的地址、方向及完整写载荷副本，供下一周期呈现；当前同 bank 请求优先于副本，异 bank 当前请求可与旧 bank 副本并存。
    precondition: 连续正向请求采用空拍或交替 bank；相邻同 bank 只作叶级诊断；启用 DFT 或 MBIST 时另核实际时钟与复用选择。
    observation: 检查 bank 保持资格、呈现地址/方向/写载荷与分片目标边沿；顶层没有保持、出队、重试或重新发射端口。
    timing: N 采样后副本呈现至 N+1；若 N+1 无本 bank 新接受，边沿后有效资格清除；仅保留副本且无其他放行源时不产生功能访问时钟。
    source: inputs/rtl/DataStorage.sv
    basis: inferred
    next_action: 由父级负责人确认同版本 RequestArb 与 MainPipe 的单周期发起和 MCP2 约束，再分别比较呈现、有效边沿与副作用。
  - id: P-STORAGE
    statement: 每 bank 四个单端口分片候选为 4096×137 位；普通整行写将四段编码后并行提交到选中 bank 的同一局部地址，目标分片 ram_hold 只抑制 finalRamWen，不自动重发。
    precondition: 普通访问采用 P-INGRESS/P-HOLD 正向域；读比较前预写已知内容并区分邻片、bank 和局部地址；写保持对照仅改变指定分片。
    observation: 检查每片目标时钟、en、读写模式、12 位地址、137 位字及后续合资格读回；顶层无逐片接受或写提交输出。
    timing: 仅在该片目标时钟上升沿且 en 为 1 时采样地址；同沿写模式为 1 时覆盖整字；缺少有效边沿或使能时无目标写。
    source: inputs/rtl/SRAMTemplate_335.sv
    basis: inferred
    next_action: 复核两种 SRAMTemplate 的使能和包装映射，并用两 bank、地址端点、逐片异值和抑写/重发对照验证。
  - id: P-READ
    statement: 普通入口读的 bank 标记经两级寄存，写请求不会置读标记；公开数据按二级标记选择当时该 bank 的四段原始载荷，错误与同窗对齐，空选择时输出为零。
    precondition: 先建立可区分已知地址内容，正常目标边沿启用，后续为空拍或交替 bank；未产生目标访问或紧邻同 bank 只作诊断。
    observation: 读取 512 位普通数据、聚合错误及必要时的读标记和实际分片地址；全零行与空选择输出相同，必须结合输入与目标历史区分。
    timing: N 采样读入一级标记，N+1 上升沿后稳定窗使用二级标记；若 N+1 新访问同 bank，结果可来自新地址；异 bank 访问独立。
    source: inputs/rtl/DataStorage.sv
    basis: inferred
    next_action: 核对稳定读窗、空选择和同 bank 诊断，并由父级追踪有资格的 s5 消费。
  - id: P-ECC-CODE-RULE
    statement: 历史参考中的候选系统化 Hamming 加总偶校验算法以 8 个 Hamming 校验位加 1 个总偶校验位保护 128 位信息；该数学关系尚缺本轮独立资料确认。
    precondition: 仅适用于明确码制定义、合法原码字及零位、单位或双异位翻转；实际码位位置映射仍需确认。
    observation: 独立计算总奇偶、Hamming 综合征及错误类别，并与叶级同窗错误和原始载荷对照。
    timing: 数学关系针对单个码字取样；叶级比较使用 P-READ 的 N+1 稳定窗。
    source: inputs/rtl/DataStorage.sv
    basis: inferred
    next_action: 取得与 public-9b0eeb0a5 同版本的独立 ECC 算法资料、码位映射和权威向量后再确认。
  - id: P-ECC
    statement: 当前候选实现按每段 128 位形成 137 位码字；读路径汇总选中 bank 四片错误，任一片报错使聚合错误为 1 并返回原始载荷，空选择屏蔽数据和错误。
    precondition: 按 P-READ 确定被读 bank 与各片实际码字；错误对照需先确认合法注入授权、提交与退出历史。
    observation: 公开输出只有聚合错误与 512 位原始载荷；逐片原始字需内部绑定或隔离 MBIST 原始读回，公开端口不提供定位或恢复。
    timing: 编码数据随普通写实际边沿提交；错误和原始载荷在读窗同拍稳定，无独立错误握手；干净重写须先确认实际提交。
    source: inputs/rtl/DataStorage.sv
    basis: inferred
    next_action: 用独立码制资料建立数学对照，并按 OPEN-ECC-CONTRACT 确认产品位序、注入权限和上层恢复。
  - id: P-MBIST-SELECT
    statement: 候选分发器以 6 位片号 0x1B-0x22 对应两 bank 各四片；广播可激活全部分发，单选由 req 与命中联合激活；公开 ACK 反映采样 req，公开读回复用只按锁存 6 位编号选择有效片，all 不直接并入公开 OR；撤 ACK、req=0 广播或未命中时仍可能保留旧锁存选择。
    precondition: 从已知复位或明确选择历史出发，隔离普通入口与 DFT；广播、req=0 广播、失配、读写重叠和跨模式探针的产品合法性待确认。
    observation: 检查 6 位编号、广播、req、读写使能、ACK、137 位 outdata 和实际分片分发；分别记录 6 位锁存编号、模板侧 5/6 位未用编号线与公开选择，ACK 或旧值不能单独证明目标提交。
    timing: 主时钟 M 采样请求和资格；分发延展与撤回按主时钟历史更新，分片捕获和外部消费分别对齐。
    source: inputs/rtl/L2DataStorage.sv
    basis: inferred
    next_action: 按 OPEN-MBIST-CONTRACT 取得控制器有效命令与保持规则，再核对 ACK、分发、目标提交和消费。
  - id: P-MBIST-TARGET
    statement: 采样 ACK 选择分片 MBIST 命令；候选模板将 13 位 addr_rd 的低 12 位接到目标地址，读写共用选择；接管期间读写同时合资格时写可用则为写模式，ram_hold 抑写后剩余读资格仍可访问；独立 13 位 addr、be、selectedOH 与模板侧收窄或未用编号线当前不改变目标阵列访问。
    precondition: 隔离普通刺激并建立已知分片与地址内容；单读或单写作为静态边界，读写重叠、ram_hold 抑写、不同地址、高位差分、be 差分与 selectedOH 差分只作诊断。
    observation: 同步记录两路完整 13 位地址、be、selectedOH、ACK、目标 12 位地址、使能、模式、时钟、137 位字及模板侧编号线；用成对已知地址和完整字回读区分别名与副作用。
    timing: 主时钟采样请求和命令后，由目标分片有效上升沿与 en 决定真实读写；ACK 本身不确认目标边沿。
    source: inputs/rtl/SRAMTemplate_335.sv
    basis: inferred
    next_action: 交叉核对 SRAMTemplate_340，并由控制器负责人确认 bit 12、独立写地址、be、selectedOH 和模板侧编号线用途。
  - id: P-MBIST-CAPTURE
    statement: 候选模板在局部读脉冲采样后安排捕获当前阵列原始值；捕获资格可来自普通读，也可能在 ACK 撤回后兑现，公开 outdata 由锁存片号选择。
    precondition: 无复位中断；建立已知目标与不同旧数据，明确局部读脉冲、实际目标边沿、捕获前其他访问及捕获后的片号。
    observation: 检查局部使能、响应控制、目标时钟/使能、阵列原始值、分片捕获寄存器与公开 137 位 outdata；ACK 或数据变化不证明新结果有效。
    timing: 以分片逻辑采样读使能的主沿为 R，R+2 上升沿捕获取该沿采样时的阵列值；入口 M、目标沿和外部消费分别标记。
    source: inputs/rtl/SRAMTemplate_340.sv
    basis: inferred
    next_action: 对照两种 SRAMTemplate 与 L2DataStorage 的公开复用，取得允许、受抑和撤回时的分相证据；外部消费由控制器合同关闭。
  - id: P-DFT-CLOCK
    statement: 八组分片各有七个单比特 DFT 输入；候选门控由普通 bank 接受或接管脉冲选择，ram_mcp_hold 屏蔽门控 E 的普通/接管使能，cgen 通过 TE 仍可放行测试时钟，ram_aux_ckbp 选择辅助时钟，ram_hold 抑制写资格。
    precondition: 普通对照中 DFT 静默；隔离 DFT 探查在已知安全稳定低相位驱动控制，固定其他分片与模式前态；实体宏切换条件开放。
    observation: 逐片记录实时控制、门控/辅助时钟选择、目标边沿、en 和写模式，并以已知地址和邻片回读检查副作用；分片时钟没有公开输出。
    timing: 主门控在低相位采样使能并在高相位保持；辅助选择为组合逻辑；ram_hold 以目标边沿实际电平判定。
    source: inputs/rtl/MbistClockGateCell_255.sv
    basis: inferred
    next_action: 比对两 bank 包装、ClockGate、ClockMux 和模板写保持，再由 DFT/宏负责人确认产品时序。
  - id: P-DFT-BYPASS
    statement: 当前行为 SRAM 外壳将访问单口直连行为阵列，各片 ram_bypass 与 ram_bp_clken 仅连到外壳输入，在候选中不改变数据或时钟选择。
    precondition: 仅适用当前闭包的行为外壳；各对照使用相同初始内容、事务历史、辅助时钟选择和其他控制，仅改变两位旁路输入。
    observation: 在各组合下核对外壳输入到达、目标边沿、使能和已知字回读；实体宏内部旁路路径当前不可观察。
    timing: 当前外壳无旁路采样或延迟行为；比较在同一目标边沿和合资格读窗。
    source: inputs/rtl/sram_array_1p4096x137m137s1h1l2b_l2_dat.sv
    basis: inferred
    next_action: 按 OPEN-DFT-MACRO 取得实体宏定义与集成证据，后续动态观察限行为模型及已知读回。
  - id: P-RESET
    statement: 异步高有效 reset 清除普通保持与读选择、MBIST 分发与 ACK、分片脉冲与捕获资格；模板 rdataReg 与阵列 Memory 不接 reset。静默复位后四个公开输出在稳定后为零，已提交阵列写保留。
    precondition: 先建立已知已提交与未提交历史；环境在复位期间令普通请求、MBIST 请求及 DFT/辅助时钟静默；同刻或非静默历史单独诊断。
    observation: 检查 512 位普通数据、聚合错误、ACK、137 位 MBIST outdata、旧地址与受抑地址内容；同刻探针记录复位、采样资格、阵列值、捕获寄存器与目标边沿。
    timing: reset 上升后无需等待主时钟清控制，释放后由合资格新边沿重新发起；阵列提交以真实目标边沿为界，复位不回滚已写字。
    source: inputs/rtl/DataStorage.sv
    basis: inferred
    next_action: 对照 L2DataStorage 异步复位和两模板无复位捕获寄存器，以静默复位及已提交/未提交对照验证恢复。
  - id: OPEN-PARENT-CONTRACT
    statement: 同基线生产者的 s3 请求资格、同 bank MCP2 禁止范围与 Hint 例外、s5 实际消费身份和返回源尚未独立确认。
    precondition: 待提供与 public-9b0eeb0a5 / DefaultConfig 匹配的 RequestArb、MainPipe、Slice 源码和接口合同。
    observation: 需联合观察 s3 发起、任务身份、MCP2 仲裁、实际目标、N+1 叶窗、s5 valid、返回源、release buffer 资格与消费。
    timing: 父级消费沿、允许取消/重发和隔离义务待合同确认。
    source: previous_project/docs/spec/verification/data_storage.md
    basis: open
    next_action: 由父级负责人提供同基线源码、独立接口合同和可区分阵列/缓冲轨迹。
  - id: OPEN-ECC-CONTRACT
    statement: 本配置实际 ECC 位序、独立向量、合法注入、可报告错误范围和上层纠正/恢复义务尚未确认。
    precondition: 使用已确认码制、合法注错设施、目标分片与地址，并保证注入提交且退出接管。
    observation: 比较独立码字向量、实际原始字、同窗聚合错误和原始载荷；定位、修正类别与系统恢复需由相应层观察。
    timing: 注入提交、普通读窗、干净重写后新读及上层处置顺序和期限待确认。
    source: previous_project/docs/spec/design/data_storage.md
    basis: open
    next_action: 由 ECC/宏与集成负责人提供准确位映射、独立向量、注入权限、错误分类和恢复合同。
  - id: OPEN-MBIST-CONTRACT
    statement: 控制器合法命令与保持、进入/退出、普通互斥、13 位地址、独立写地址、be、selectedOH、模板侧编号线收窄/未使用和外部消费规则尚未确认。
    precondition: 需同基线控制器、平台约束和分片映射，明确片号域、广播/req=0、失配、读写重叠、阻塞和撤回历史。
    observation: 同步观察完整 13 位输入地址、be、selectedOH、ACK、6 位锁存与模板侧 5/6 位编号线、目标 12 位地址与边沿、137 位捕获/路由及控制器采样消费。
    timing: 命令采样、ACK、目标边沿、R+2 捕获和独立消费事件需分别对齐，控制器换片/撤 req 条件待确认。
    source: previous_project/docs/spec/design/data_storage.md
    basis: open
    next_action: 由控制器负责人提供接管/退出协议、高位与独立写地址/掩码、selectedOH 和模板侧编号线语义及消费条件。
  - id: OPEN-DFT-MACRO
    statement: 实体 SRAM 的旁路与 bp_clken 功能、允许的时钟切换、复位静默和目标访问约束尚无产品依据，当前闭包只支撑行为外壳。
    precondition: 需目标宏规格、DFT 针脚与时钟约束、复位及模式交接条件；叶级探查仅限已知安全相位。
    observation: 需在真实宏边界观察旁路、宏时钟、使能、数据和副作用，核对邻片隔离与禁止边沿；公开叶端无逐片时钟和旁路状态。
    timing: 宏安全低相位、禁止边沿区间和复位隔离的具体约束待宏/DFT 合同。
    source: previous_project/docs/spec/design/data_storage.md
    basis: open
    next_action: 由 DFT/宏集成负责人提供实体宏资料、时钟约束、复位静默协议和版本绑定证据。
  - id: OPEN-EXECUTION
    statement: 当前 public-9b0eeb0a5 基线的受管构建、独立模型、合法激励、真实执行、功能覆盖和原生覆盖证据尚待产生。
    precondition: 使用登记构建配方和受管用例入口，对拟执行要求具备合法前态、适用判据和实际采样。
    observation: 需当前 native 构建、签名运行、精确 nodeid、比较、必要波形、原始行覆盖及功能覆盖；跨层结论继续链接各 OPEN 条目。
    timing: 由后续实现、执行与复核阶段给出，并分别报告报告交付和硬件验收状态。
    source: COVERAGE-POLICY.json
    basis: open
    next_action: 后续阶段完成当前基线构建、环境、模型、用例、稳定全量、覆盖审阅与证据复核。
checkpoints:
  - id: C-INGRESS-QUAL
    requirement: P-INGRESS
    stimulus: 静默 DFT/MBIST，复位释放并从双 bank 无副本起步；给 00、11、01、10 资格历史并覆盖读与写。
    observation: N 前记录 en、valid、方向、way、set 和写数据；沿后核对入口接受、bank 选路与目标活动。
    comparison: 11 应对应唯一 bank 接受，00/01/10 不应产生本笔接受；目标或读窗义务另行结清。
  - id: C-INGRESS-ADDR
    requirement: P-INGRESS
    stimulus: 覆盖 way 0/7、相邻 way、set 0/1 与 1022/1023，并预写两 bank 同局部地址及邻地址的互异行。
    observation: 在 N 记录真实输入和 bank 接受，并在各片有效目标沿记录 12 位地址与 N+1 公开载荷。
    comparison: 候选映射为 bank=set[0]、局部地址={way,set[9:1]}（即 512*way+floor(set/2)）；对照该映射检查错 bank、错位、缺边沿及 bank/地址隔离。
  - id: C-HOLD-LIFETIME
    requirement: P-HOLD
    stimulus: 空闲前态给单拍 A，分别接空拍与异 bank B；用不同地址、方向和非零四段区分旧与新。
    observation: 检查 N 后保持资格、字段、N+1 前呈现与各片真实目标边沿。
    comparison: A 仅在接受后呈现至下一沿，未刷新后不具资格，且不产生额外功能目标访问。
  - id: C-HOLD-PRIORITY
    requirement: P-HOLD
    stimulus: 用不同地址和载荷枚举 R->R、W->R、R->W、W->W；先交替 bank 正向验证，再单独诊断紧邻同 bank。
    observation: 在 N 与 N+1 检查当前接受、保持资格、方向、地址、呈现数据及逐片目标边沿。
    comparison: 当前同 bank B 优先，异 bank 当前 B 与旧 A 并存；逐笔结清目标活动，避免把并存误判为双提交。
  - id: C-STORAGE-COMMIT
    requirement: P-STORAGE
    stimulus: 初始化两 bank 共用局部地址与相邻地址，四段采用非对称标记数据，写入后经合资格读窗回读。
    observation: 在四片真实目标沿记录 en、模式、12 位地址、137 位写字，随后读取 512 位并分段。
    comparison: 对照输入账本、实际提交与读回，核对目标四片、邻项稳定及无额外写。
  - id: C-STORAGE-HOLD
    requirement: P-STORAGE
    stimulus: 先写旧行 A，再以四段均不同的 B 更新；低相位仅置目标片 ram_hold，解除后显式重发 B。
    observation: 记录 ram_hold、目标沿、使能、写模式和前后回读。
    comparison: 首次仅未受抑片提交，受抑片保留 A 且无自动补写；重发后四片均为 B。
  - id: C-READ-WINDOW
    requirement: P-READ
    stimulus: 两 bank 预写不同非对称行，执行隔离读或交替 bank 读，最后发空拍观察标签退去。
    observation: 在 N 记录入口和分片读沿，在 N 与 N+1 记录读标记，并在 N+1 稳定窗保存 512 位数据与错误。
    comparison: 按输入身份核对二级标记、实际锁存目标和四段载荷，并记录后继空选择。
  - id: C-READ-EMPTY
    requirement: P-READ
    stimulus: 使用已初始化全零行、非零行、写请求与空拍，形成有效全零窗口和空选择窗口。
    observation: 各主沿前保存输入，沿后比较读标记与同窗公开数据、错误。
    comparison: 空选择应为零输出；全零行按真实读历史结清，不能仅由零输出推断有效性。
  - id: C-READ-HAZARD
    requirement: P-READ
    stimulus: 给两个非零地址预写互异字，先做隔离读对照，再诊断阻断单片目标时钟或 N+1 紧邻同 bank 访问。
    observation: 记录 N 入口、各片最后有效地址、N+1 前后目标沿/模式与公开数据、错误。
    comparison: 按实际目标历史解释捕获数据；只作条件诊断，不把受限驱动当成生产合法域。
  - id: C-ECC-MATH
    requirement: P-ECC-CODE-RULE
    stimulus: 在独立数学模型中枚举干净码字、总偶位单翻、载荷位单翻和双异位翻转。
    observation: 仅观察独立计算的总奇偶、Hamming 综合征、原始载荷投影和错误类别。
    comparison: 使用错误算法对照区分只查总偶、只查综合征或漏检单位置；数学自检不单独提供 DUT 执行信用。
  - id: C-ECC-CLEAN
    requirement: P-ECC
    stimulus: 两 bank 四片写入可区分干净行并读取，再执行干净重写和新读。
    observation: 检查目标写字、后续 N+1 原始载荷与聚合错误，以及改写前后数据。
    comparison: 干净数据应逐段匹配输入且聚合错误为零；完整 137 位产品码字仍需独立向量。
  - id: C-ECC-FAULT
    requirement: P-ECC
    stimulus: 待确认位序、合法注入和恢复条件后，在选中与未选 bank 注入可区分干净、单翻、双翻及干净重写对照。
    observation: 比较独立码字向量、实际原始字、聚合错误、未选隔离及恢复轨迹。
    comparison: 按权威向量核对错误与原始载荷，并由上层合同核对定位、分类和恢复；条件不足保持 OPEN。
  - id: C-MBIST-ACK
    requirement: P-MBIST-SELECT
    stimulus: 隔离普通与 DFT，主沿驱动请求、撤请求及刷新历史。
    observation: 记录 6 位编号、广播、req、读写使能、ACK、分片分发及目标活动。
    comparison: ACK 应对应采样请求并按时序撤回；ACK 不替代实际目标提交。
  - id: C-MBIST-SELECT
    requirement: P-MBIST-SELECT
    stimulus: 覆盖八个片号、边界失配、all=1 配有效/无效编号、req=0 广播和旧锁存编号，并在可控制历史下读取公开 outdata。
    observation: 记录 6 位分发与锁存、all/req、选中信号、模板侧 5/6 位未用编号线、公开 ACK 和 137 位 outdata。
    comparison: 单选仅命中片参与对应访问；公开 outdata 只随锁存编号的命中片选择，all 不直接并入公开 OR；无效锁存编号为零，未命中或撤 ACK 后保留选择只能按历史解释，不能认定新数据。
  - id: C-MBIST-WAIT
    requirement: P-MBIST-SELECT
    stimulus: 在无选中、选中但目标时钟受抑和真实新访问三种前态下保持 ACK。
    observation: 同时记录 ACK、目标边沿、捕获资格与公开 outdata。
    comparison: 区分等待旧值、真实新读和 ACK 已撤回后的捕获；外部消费归 OPEN-MBIST-CONTRACT。
  - id: C-MBIST-ADDR
    requirement: P-MBIST-TARGET
    stimulus: 覆盖两模板地址端点、两路 13 位地址差分、be 与 selectedOH 差分、模板侧 5/6 位编号线差分及已知字。
    observation: 记录完整输入地址、be、selectedOH、模板侧编号线、目标 12 位地址、有效沿、使能、模式及回读。
    comparison: 核对候选低位裁剪和真实目标效果；bit 12、独立写地址、be、selectedOH 和模板侧编号线在合同确认前只作诊断。
  - id: C-MBIST-MODE
    requirement: P-MBIST-TARGET
    stimulus: 隔离单读、单写、读写重叠、ram_hold 抑写及普通入口重叠历史。
    observation: 检查请求采样、分发、实际目标沿、en、模式、地址和写入。
    comparison: 读写重叠且写可用时按写模式结清；ram_hold 抑写后剩余读资格仍须按读访问解释；产品允许域及普通/MBIST 互斥继续 OPEN。
  - id: C-MBIST-CAPTURE
    requirement: P-MBIST-CAPTURE
    stimulus: 建立不同旧值与目标值，覆盖正常捕获、ACK 撤回后捕获、目标缺边沿及捕获前另址介入。
    observation: 记录局部读脉冲、目标沿、阵列原始值、捕获资格、捕获寄存器和公开 137 位 outdata。
    comparison: 按 R 与 R+2 时序核对捕获值，并识别旧值或另址介入；不能以 ACK 或数据变化证明新结果。
  - id: C-DFT-GATE
    requirement: P-DFT-CLOCK
    stimulus: 在安全低相位逐片改变 mcp_hold 与 cgen，并分别覆盖有/无访问使能。
    observation: 记录逐片控制、门控时钟、实际目标沿、en、写模式与已知地址回读。
    comparison: 核对功能门控、测试时钟放行、写保持及邻片隔离；实体时序由 OPEN-DFT-MACRO 承接。
  - id: C-DFT-AUX
    requirement: P-DFT-CLOCK
    stimulus: 在已知双源低电平下逐片改变 ram_aux_clk 与 ram_aux_ckbp，并覆盖有/无使能。
    observation: 记录辅助源、组合选择、目标边沿、使能和后续读回。
    comparison: 核对辅助选路与邻片隔离；未授权热切换不得视为合法正向域。
  - id: C-DFT-BYPASS
    requirement: P-DFT-BYPASS
    stimulus: 对每片两位旁路输入枚举 00/01/10/11，固定初始内容、历史、辅助时钟和其他控制。
    observation: 记录外壳旁路输入、目标时钟/使能/模式及相同合资格读窗。
    comparison: 在行为外壳中核对两位到达且不改变提交、采样相位与读回；实体宏行为保持 OPEN。
  - id: C-RESET-CLEAR
    requirement: P-RESET
    stimulus: 在空闲、普通保持或读标记在途、MBIST 分发或捕获在途时置高 reset，并保持外部请求与测试时钟静默。
    observation: 在 reset 后和下一主沿前检查控制资格、选择标记、分发与捕获资格，以及稳定后的四个公开输出。
    comparison: 未到目标或未触发捕获应取消，已提交阵列写单列；空选择输出屏蔽，捕获寄存器不假定被清零。
  - id: C-RESET-RECOVER
    requirement: P-RESET
    stimulus: 预置 A/B，A 已提交更新，B 受抑未提交；静默复位后重读 A/B，并在有旧捕获时执行首笔新访问。
    observation: 记录复位期间静默、复位后首个合资格入口、实际目标边沿和 N+1 或 R+2 输出。
    comparison: A 更新保留，B 保持旧值，首笔新访问完整且无陈旧义务重放；旧捕获需与新读区分。
  - id: C-RESET-EDGE
    requirement: P-RESET
    stimulus: 从同一待捕获前态配对静默复位与主沿同时间戳，另单独诊断复位高期间仍有组合资格或辅助时钟的受控历史。
    observation: 保留 reset 时间戳、采样相位、目标时钟/使能/模式、采样时响应资格、阵列值、捕获寄存器与公开输出。
    comparison: 按实际采到的旧资格或已清资格决定捕获义务；以真实目标沿判断提交，复位不回滚已写字。
  - id: C-OPEN-PARENT
    requirement: OPEN-PARENT-CONTRACT
    stimulus: 待同基线 RequestArb、MainPipe、Slice 与合同到齐，覆盖同 bank 冲突、Hint 例外及阵列/缓冲可区分输入。
    observation: 联合记录 s3 en/valid、任务身份、MCP2 保持、实际目标、N+1 叶窗、s5 valid/资格、返回源与消费沿。
    comparison: 父级负责人按独立合同逐任务核对发起、选择、数据与消费；合同缺失保持 OPEN。
  - id: C-OPEN-ECC
    requirement: OPEN-ECC-CONTRACT
    stimulus: 待取得实际位序、独立向量、合法整字注入、错误范围与恢复义务后，执行干净、单/双翻、干净重写和上层处置。
    observation: 记录两侧码字位顺序、目标写沿、N+1 错误与原始载荷，以及上层定位或恢复轨迹。
    comparison: 按权威向量逐项核对并结清上层处理期限；仅条件数学关系不关闭产品 OPEN。
  - id: C-OPEN-MBIST
    requirement: OPEN-MBIST-CONTRACT
    stimulus: 待控制器负责人确认片号、模式交接、互斥、地址 bit 12、独立写地址、be、selectedOH 和模板侧编号线后执行边界、广播/req=0、阻塞和撤回。
    observation: 同步记录完整 13 位地址、be、selectedOH、ACK、6 位锁存与模板侧 5/6 位编号线、12 位目标、137 位捕获/路由及控制器真实采样。
    comparison: 按权威协议核对合法序列、提交与消费；缺完整协议和联动证据保持 OPEN。
  - id: C-OPEN-DFT
    requirement: OPEN-DFT-MACRO
    stimulus: 待取得相符实体宏和 DFT 模式、时钟边沿及复位约束后，在安全域比较旁路位、cgen、辅助切换、复位与邻片。
    observation: 在真实宏边界记录旁路、宏时钟、使能、数据和实际副作用，并记录独立验证的安全窗口。
    comparison: 按固定宏绑定与外部时序资料核对访问、禁止边沿和邻片隔离；行为外壳不提供宏信用。
  - id: C-OPEN-EXEC
    requirement: OPEN-EXECUTION
    stimulus: 后续用登记配方和真实事务 API 构建 public-9b0eeb0a5 并运行完整选择及区分性对照。
    observation: 收集当前构建标识、签名运行、精确 nodeid、必要波形、独立 oracle、逐事件义务及功能/原生覆盖。
    comparison: 逐要求对账实际执行和比较，保留真实 FAIL/ERROR/XFAIL/XPASS/SKIP/UNCERTAIN、未执行项和 OPEN，并按固定覆盖目标判定。
```

## 规格复核记录

本次复核范围为 `public-9b0eeb0a5 / DefaultConfig` 的 11 个当前 RTL 文件、`document_mode=derive` 的输入边界、13 个 `behavior_groups`、17 条 `requirements` 与 29 个 `checkpoints`。逐项对照 `inputs/rtl/DataStorage.sv`、`L2DataStorage.sv`、两个 `SRAMTemplate`、两个 `GatedSplittedSRAM`、`MbistClockGateCell_255.sv`、`ClockGate.sv`、`ClockMux.sv`、行为 SRAM 外壳和 `array_4096x137.sv` 的读写者、端口宽度、状态更新及目标时钟；没有独立同版本文档，因此未补造逐行文档映射，也未将 RTL 推断升格为 `confirmed`。

复核发现并修正了以下一致性问题：

- MBIST 顶层 6 位编号用于命中、锁存和公开选片，但进入模板的部分编号线收窄为 5 位且模板内部未使用；已在接口观察表、`G-MBIST-DISPATCH`、`G-MBIST-ACCESS`、`P-MBIST-SELECT`、`P-MBIST-TARGET`、`OPEN-MBIST-CONTRACT` 及对应检查点中补回，并同步更新 `P-MBIST-TARGET` 的源码定位。
- 公开 MBIST `outdata` 只按锁存 6 位编号的命中片选择，`allReg` 不直接并入公开 OR；`req=0` 广播、失配或撤 ACK 后可能保留旧锁存选择。已补入 `P-MBIST-SELECT` 与 `C-MBIST-SELECT`。
- MBIST 读写同时合资格时写可用则进入写模式；`ram_hold` 抑制写后，剩余读资格仍按读访问处理。已补入 `P-MBIST-TARGET` 与 `C-MBIST-MODE`。
- `C-INGRESS-ADDR` 的比较规则恢复为显式候选映射 `bank=set[0]`、局部地址 `{way,set[9:1]}`，即 `512*way+floor(set/2)`，避免仅写“候选映射”而缺少可判定公式。

一致性结论：17 条 requirements 均有行为族归属和至少一个检查点；29 个检查点均具备合法刺激、实际字段与有效相位、独立比较及必要完成结清表述；未使用“其他”兜底，也未从已有测试名反推需求全集。父级发起/消费、ECC 产品位序与恢复、MBIST 控制器协议、实体宏 DFT 语义及本轮执行证据继续保留为 `open`。本复核只确认规格内部一致性和来源边界，不产生当前 DUT 构建、动态比较、覆盖或硬件通过结论。
