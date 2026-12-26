
# MissReadyGen 设计规格

## 范围与来源

本次 DUT 为 `MissReadyGen`，顶层取自 `MissReadyGen/MissReadyGen.sv`（由 CIRCT firtool-1.162.0-param 生成），对应 Chisel 定义位于 `MissReadyGen/DCacheWrapper.scala:969-988` 的 `class MissReadyGen(val n: Int)`，并在 `MissReadyGen/DCacheWrapper.scala:1577` 以 `Module(new MissReadyGen(MissReqPortCount))` 实例化。它位于 DCache miss 请求入口：

- 把上游 4 路 miss 请求（`io_in_i_valid` 与该通道全部 payload 字段）在同一组合路径上直通到 `io_queryMQ_i_req_*`。
- 把 MissQueue 每路查询端口的 `io_queryMQ_i_ready` 原样回送到对应通道的 `io_in_i_ready`。
- DUT 无时钟、无复位、无内部状态、无仲裁、无合流、不缓存请求，也不检查上游协议合法性。

本次输入盘点见 `ut_project/results/input_inventory.json`。实际资料与版本边界如下：

| 资料 | 路径/版本 | 性质与使用边界 |
|---|---|---|
| 生成 RTL | `MissReadyGen/MissReadyGen.sv`，sha256 `dd24eafdb1aa93ecc4f5613b4da22d9a43ff57872a620ec1bab4b59447163489` | 实际构建输入；端口宽度与纯组合 assign 行为的直接来源，不单独充当独立功能要求 |
| Chisel 源码 | `MissReadyGen/DCacheWrapper.scala`，sha256 `c52c521b927b8a6519d8e589baf6f612d7f606bf8c9fa47ee61ea6e0cd2beb4b` | 设计实现来源与实例层次来源；用于核对字段集合、实例化和通道连接，不作为 owner 已确认的规格 |
| 文件清单 | `MissReadyGen/filelist.f` | 仅列 `MissReadyGen.sv`，确定本次原生构建的最小文件集 |
| 功能点参考 | `MissReadyGen/design__functional-points-miss-ready-gen.md`（MRG-FP-001..005） | 随工程提供的功能点整理，供行为族对照；其依据来自固定基线 RTL/Chisel 源码，不是独立签核规格 |
| 设计入口说明 | `MissReadyGen/design__README.md` | 明确说明设计要求尚未取得设计 owner 逐条确认，只能作为当前验证参考 |
| 验证入口说明 | `MissReadyGen/verification__README.md` | 提供历史范围、覆盖组名称与旧基线证据；旧结果不计入本轮当前证据 |
| 历史报告 | `MissReadyGen/verification__miss-ready-gen-20261024.md` | 历史运行报告；仅作背景，不当作本轮执行或通过证据 |

`UTProject(action="inspect")` 显示 `document_mode=derive` 且 `documents={}`，没有启动时登记的独立、由设计负责人确认的接口/功能规格。因此本规格中的行为要求一律标为 `inferred`，配置边界标为 `open`；取得独立依据前不得改标 `confirmed`。

## 接口、参数与观察精度

导出顶层参数结构固定为 4 个通道（`n=4`），由 RTL 端口数量与 `MissReqPortCount` 实例化片段共同确认；本次 UT 仅覆盖该导出顶层与 4 通道接口，不覆盖其他 `n` 值或父模块内部连线。

| 端口组 | 方向 | 位宽/字段 | 说明 |
|---|---|---|---|
| `io_in_0_valid` / `io_in_0_ready` | 输入 valid，输出 ready | 各 1 bit | 通道 0 上游 miss 请求握手 |
| `io_in_0_bits_*` | 输入 | source 4、pf_source 3、cmd 5、addr 48、vaddr 50、vaddrAlias 2、vaddrSet 8、full_overwrite 1、word_idx 3、amo_data 128、amo_mask 16、amo_cmp 128、req_coh_state 2、id 6、isBtoT 1、occupy_way 4、cancel 1、store_data 512、store_mask 64 | 通道 0 全字段集合，含宽 store/amo 载荷 |
| `io_in_1_valid` / `io_in_1_ready`、`io_in_2_*`、`io_in_3_*` | 输入 valid，输出 ready | 各 1 bit | 通道 1..3 上游 miss 请求握手 |
| `io_in_{1,2,3}_bits_*` | 输入 | source 4、cmd 5、addr 48、vaddr 50、vaddrAlias 2、vaddrSet 8、req_coh_state 2、id 6、isBtoT 1、occupy_way 4、cancel 1、isSpecMiss 1 | 通道 1..3 字段集合，不含通道 0 的 store/amo/pf_source/word_idx/full_overwrite 字段 |
| `io_queryMQ_i_req_valid` / `io_queryMQ_i_req_bits_*` | 输出 | valid 1 bit，bits 字段与对应通道 `io_in_i_bits_*` 同宽同集合 | 发往 MissQueue 的查询请求 |
| `io_queryMQ_i_ready` | 输入 | 1 bit/通道 | MissQueue 背压输入，驱动对应 `io_in_i_ready` |

观察精度与字段边界：

- 所有参与行为比较的字段均能从实际导出端口完整观察，无内部状态或隐藏寄存器。
- 通道 0 与通道 1..3 的字段集合不对称；测试与比较必须按真实通道分别建模，不得给不存在的字段默认补零或把 `isSpecMiss` 错接到通道 0。
- 提供的功能点所列字段集合与导出端口一致；若上游 `MissReq` 在上层还存在本 DUT 未导出的字段，则其透传不在本层可观察范围内，须由父层或上游承接，不能算作本 DUT 已验证。

## 责任边界与合法输入域

| 责任方 | 负责内容 | 本 DUT UT 边界 |
|---|---|---|
| 本层 MissReadyGen | 同通道 valid 与全部 payload 字段的组合直通；同通道 ready 的组合反向直通；通道之间互不影响；无状态同拍响应 | 本次验证对象；在导出 4 通道顶层上检查 |
| 上游生产者（MainPipe/LDU/STU 对应端口） | 产生合法 miss 请求并在未接受时按协议保持 valid/payload；字段编码和命令合法性 | 不属于本 DUT 功能；本 DUT 不检查也不保持这些约束；本轮只按任意位型合法性建模直通语义 |
| 下游 MissQueue | 产生 `io_queryMQ_i_ready`、接收请求并决定背压/接受语义 | 不属于本 DUT 功能；其 ready 任意变化都应被原样回送 |
| 父层 DCacheWrapper | 以正确参数实例化并完成通道到 MainPipe/LDU/STU 的连线；配置 `MissReqPortCount`、`LduCnt`、`StaCnt`、`StorePrefetchL1Enabled` | 父层集成与配置不在单 DUT 动态验证范围；仅核对导出顶层 4 通道结构 |

合法输入域：由于输出是仅依赖当前输入的连续赋值网表，不出现在任何字段值相关分支，本层功能域覆盖 4 个通道全部输入端口的所有位型和 `valid`、`io_queryMQ_i_ready` 的全部组合；不设命令编码、对齐或字段互斥限制。上游协议合法性（例如 valid 保持、命令编码范围）属于上层合同，若上游违反协议，本 DUT 仍只是直通，其后果由上游承担。无时钟/复位，因此不存在复位前态、初始化或时序状态约束；未建模 X/Z 或物理延时。

时序关系：输出只由当前输入在同一求值周期决定；保持相同输入多次求值输出稳定；输入变化后的下一次求值立即反映新值；不存在多拍流水、排队或反压期间自动保持。

## 三向核对与观察精度（本轮复核）

按 observation-precision 方法逐项核对独立语义、源码读写者与导出端口。源码读写者位置：`MissReadyGen/DCacheWrapper.scala:969-988`（`MissReadyGen` 类定义，输入仅被 `q.req.valid`/`q.req.bits` 与 `r.ready` 直接赋值）、`:935-939`（下游 Bundle `DCacheMQQueryIOBundle`：`req = ValidIO(new MissReq)`、`ready = Input(Bool())`）、`:1577-1593` 与 `:1611`（父层实例化、通道来源绑定与 `queryMQ` 对接）；实际导出端口与赋值位置为 `MissReadyGen/MissReadyGen.sv:2-128` 与 `:131-193`。下表仅是静态核对结果，不构成动态验证通过。

| 观察项 ID | 字段/行为 | 内部语义宽度（源码） | 观察端口（实际导出） | 消费者需要 | 判断 | 关闭条件 | 承接 | 对结论的影响 |
|---|---|---|---|---|---|---|---|---|
| OP-CH | 通道数与参数 `n` | Chisel 参数 `n: Int`，父层传入 `MissReqPortCount`（`DCacheWrapper.scala:969,1577`） | 导出固定 4 通道（`io_in_0..3`、`io_queryMQ_0..3`） | `MissQueue` 以 `MissReqPortCount` 同数通道对接（`:1125,1611`） | 导出顶层 4 通道可静态核对；`MissReqPortCount` 定义不在提供片段内，实际配置值未独立证明 | 设计负责人提供或确认基线配置参数与 `MissReqPortCount` 定义 | 父层 DCacheWrapper / 设计 owner | 仅验证导出 4 通道顶层，不外推其他 `n`；MRG-CONFIG 保持 open |
| OP-CH0 | 通道 0 payload 全字段 | `MissReq` 类型在提供片段中仅被引用而未给出 `class MissReq` 定义 | 19 个导出字段，宽度见“接口、参数与观察精度”表 | 同通道 19 个字段发往 MissQueue | 已导出字段可从端口完整观察并逐位比较；是否存在未导出的 `MissReq` 字段无法由所给源码证明 | 提供 `MissReq` 定义或由设计负责人确认字段集无遗漏 | 上游类型 owner / 父层 | 若存在未导出字段，本层 UT 不可证明，保持未验证项 |
| OP-CH1 | 通道 1..3 payload 全字段 | 同上 | 各 12 个导出字段（含 `isSpecMiss`，不含通道 0 的 store/amo/pf_source/word_idx/full_overwrite 字段） | 同通道 12 个字段发往 MissQueue | 已导出字段可完整观察；字段不对称按通道分别建模；未导出字段同上未证明 | 同上 | 上游类型 owner / 父层 | 不得给缺失字段默认补零或跨通道复用字段集合 |
| OP-HS | `io_in_i_valid`/`io_in_i_ready`、`io_queryMQ_i_req_valid`/`io_queryMQ_i_ready` | 输入为 `Flipped(DecoupledIO(new MissReq))`，下游为 `DCacheMQQueryIOBundle(req=ValidIO(MissReq), ready=Input(Bool()))`（`:935-939,971`） | 每通道 valid/ready 各 1 bit，方向与 Chisel 一致 | MissQueue 消费 `req.valid` 并以 `ready` 背压 | 端口集合与上下层握手结构一致且可观察；valid/ready 协议合法性缺少独立 owner 规格 | 取得独立接口/协议规格确认 valid/ready 义务 | 上游生产者 / MissQueue / 设计 owner | MRG-FP-001/002 保持 inferred；不以现有端口形状替代独立依据 |
| OP-WD | 宽字段与地址宽度 | 导出端口为 `store_data=512`、`store_mask=64`、`amo_data=128`、`amo_cmp=128`、`addr=48`、`vaddr=50`（其余见上表） | 与导出同宽，全部位均在端口上 | MissQueue 的 `MissReq` 同类型 | RTL 为逐字段恒等 `assign`，无拼接/截断/位切片；内部语义宽度因缺 `MissReq` 定义仍属未独立证明 | 提供 `MissReq` 定义以佐证内部语义宽度 | 上游类型 owner | 仅证明导出位宽内逐位透传，不声称证明内部类型无更宽字段 |
| OP-ST | 时钟/复位/内部状态/源断言 | `MissReadyGen` 类（969-988 行）无寄存器、无时钟/复位端口、无 `assert` 语句 | 端口列表无 clock/reset；每个输出恰有一条连续 `assign`（131-193 行） | 无 | 结构上无状态更新，类内无源断言可被生成裁剪；纯组合/无状态语义的独立确认仍缺失 | 设计负责人确认无状态组合语义及验证观察方式 | 设计 owner | MRG-FP-005 保持 inferred；物理延时与 X/Z 不在功能验证域 |

## 双向核对与非适用项

requirements-boundary 双向核对：

- 正向（要求/协议 → 行为）：功能点 MRG-FP-001..005、Chisel `MissReadyGen` 类与下游 `DCacheMQQueryIOBundle` 共同给出本层“逐通道组合直通 valid 与全部 payload、ready 反向直通、通道间独立、零状态组合”的行为清单，已拆入 G-PASS/G-READY/G-INDEP/G-FIELD/G-COMB，配置边界单列 G-CONFIG。
- 反向（端口/状态 → 行为归属）：`MissReadyGen.sv` 的全部输入（4×valid、4 组 payload、4×`io_queryMQ_i_ready`）与全部输出（4×`io_queryMQ_i_req_valid`、4 组 payload、4×`io_in_i_ready`）都能归入上述行为族；无内部状态、无额外响应端口、无未归属输出。生成 RTL 中每个输出只有一条恒等 `assign`，未发现源断言被删除的线索（类内亦无断言）。
- 非适用项及理由：时钟/复位/初始化前态（无对应端口与时序元件）；多拍流水、排队、背压期间自动保持（无内部状态，输出为组合恒等）；DUT 内部取消/flush/redirect/异常优先级（无内部逻辑，`cancel` 仅为原样透传的 payload 位）；地址对齐与命令编码合法性（赋值不含输入值分支，属上游协议）；同拍多通道仲裁、合流或优先级（4 路各自独立直通，无仲裁逻辑）。这些非适用项不计入已验证行为；若后续出现独立上游协议规格，需重新核对边界并同步场景。

## 行为族、要求与检查点

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| `G-PASS` | `design__functional-points-miss-ready-gen.md#MRG-FP-001` 与 RTL assign 行；本层负责原样请求直通 | `MRG-FP-001` | 上层字段编码合法性、父层通道来源映射不由本层证明 |
| `G-READY` | `design__functional-points-miss-ready-gen.md#MRG-FP-002` 与 RTL assign 行；本层负责 ready 反向直通 | `MRG-FP-002` | MissQueue 内部 ready 生成策略不由本层证明 |
| `G-INDEP` | `design__functional-points-miss-ready-gen.md#MRG-FP-003`；本层负责通道间无耦合 | `MRG-FP-003` | 父层外部连线串扰不由本层证明 |
| `G-FIELD` | `design__functional-points-miss-ready-gen.md#MRG-FP-004` 与实际端口；本层负责逐位保真与宽度核对 | `MRG-FP-004` | 未导出字段及字段语义合法性保持未证明 |
| `G-COMB` | `design__functional-points-miss-ready-gen.md#MRG-FP-005` 与 RTL 无时序结构；本层负责组合语义 | `MRG-FP-005` | 物理延时、X/Z 行为不在 RTL 功能验证域内 |
| `G-CONFIG` | `DCacheWrapper.scala:969-988,1577-1593` 与导出 RTL 端口；本层负责说明导出参数边界 | `MRG-CONFIG` | 完整配置参数与父层通道绑定尚待设计负责人确认，不进入动态通过范围 |

```yaml
kind: design
dut: MissReadyGen
behavior_groups:
  - id: G-PASS
    behavior: "4 路 miss 请求的 valid 与各通道全部 payload 字段在同一组合路径直通到对应 queryMQ 通道"
    source: "MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-001; MissReadyGen/MissReadyGen.sv:131-193"
    responsibility: "本层 MissReadyGen；上游字段语义合法性与父层通道映射上游/父层承接"
    requirements: [MRG-FP-001]
  - id: G-READY
    behavior: "每路 io_in_i_ready 等于同路 io_queryMQ_i_ready，不受 valid 限制且不跨通道传播"
    source: "MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-002; MissReadyGen/MissReadyGen.sv:131-134"
    responsibility: "本层 MissReadyGen；MissQueue 的 ready 生成策略下游承接"
    requirements: [MRG-FP-002]
  - id: G-INDEP
    behavior: "任一路 valid、payload 或 ready 变化不影响其它三路的输出"
    source: "MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-003; MissReadyGen/MissReadyGen.sv:131-193"
    responsibility: "本层 MissReadyGen；父层外部连线独立对此负责"
    requirements: [MRG-FP-003]
  - id: G-FIELD
    behavior: "所有导出 payload 字段逐位透传，含通道 0 的 512-bit store_data、64-bit store_mask、128-bit amo_data/amo_cmp 与通道 1..3 的各自字段集"
    source: "MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-004; MissReadyGen/MissReadyGen.sv:4-128"
    responsibility: "本层 MissReadyGen 的导出端口范围；未导出字段与字段语义合法性不由本层证明"
    requirements: [MRG-FP-004]
  - id: G-COMB
    behavior: "无时钟、无复位、无内部状态；输出只取决于当前输入，重复求值稳定且输入变化同求值周期反映"
    source: "MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-005; MissReadyGen/MissReadyGen.sv:131-193"
    responsibility: "本层 MissReadyGen；物理延时与 X/Z 行为不在功能验证域"
    requirements: [MRG-FP-005]
  - id: G-CONFIG
    behavior: "导出顶层固定为 n=4 的 4 通道结构；完整 DCache 配置下 MissReqPortCount、LduCnt、StaCnt、StorePrefetchL1Enabled 与通道来源绑定"
    source: "MissReadyGen/DCacheWrapper.scala:969-988,1577-1593; MissReadyGen/MissReadyGen.sv:2-128"
    responsibility: "父层 DCacheWrapper 配置与集成；本次仅声明导出顶层 4 通道范围"
    requirements: [MRG-CONFIG]
requirements:
  - id: MRG-FP-001
    statement: "对每个通道 i，io_queryMQ_i_req_valid 等于 io_in_i_valid，且 io_queryMQ_i_req_bits 的各字段逐位等于同通道 io_in_i_bits 对应字段"
    precondition: "无复位/时钟前提；在 4 通道导出顶层施加任意位型输入，valid 与字段可在同拍独立组合"
    observation: "Step 求值后整组采样 io_queryMQ_i_req_valid 与 io_queryMQ_i_req_bits_* 快照"
    timing: "同一组合求值周期内反映当前输入；不跨拍，不依赖已发生的握手"
    source: "MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-001; MissReadyGen/MissReadyGen.sv:135-193"
    basis: inferred
    next_action: "请设计负责人提供或确认独立 MissReq/MissReadyGen 接口规格并确认直通语义；当前仅有 RTL/功能点整理来源"
  - id: MRG-FP-002
    statement: "对每个通道 i，io_in_i_ready 等于 io_queryMQ_i_ready，且不受 io_in_i_valid 或其它通道 ready 影响"
    precondition: "无时钟/复位；io_queryMQ_i_ready 可取任意 4 位图"
    observation: "Step 求值后采样 4 位 io_in_i_ready 并与驱动 ready 位图逐位比较"
    timing: "同一组合求值周期内反映当前 ready 输入，无状态延迟"
    source: "MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-002; MissReadyGen/MissReadyGen.sv:131-134"
    basis: inferred
    next_action: "由接口所有者确认 ready 不依赖 valid 及逐通道独立回送的协议要求"
  - id: MRG-FP-003
    statement: "任一通道的 valid、payload 或 ready 单独变化时，其它三个通道的 valid、payload 与 ready 输出保持对应各自输入的不变行为，无跨通道耦合"
    precondition: "4 个输入通道与 4 个 ready 输入可独立驱动；比较时以独立逐通道输入历史为参考"
    observation: "对变化前后及多通道组合输入分别采样全部通道输出快照"
    timing: "同拍组合关系；变化通道的传播不改变其它通道该拍期望值"
    source: "MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-003"
    basis: inferred
    next_action: "确认该独立性属于本 DUT 的正式接口要求而非仅 RTL 结构观测"
  - id: MRG-FP-004
    statement: "每个导出 payload 字段按实际端口宽度逐位透传，覆盖全零、全一、单 bit walking、随机值以及宽字段高位"
    precondition: "按通道实际字段集驱动输入；通道 0 含 512-bit store_data、64-bit store_mask、128-bit amo_data/amo_cmp，通道 1..3 含 isSpecMiss"
    observation: "整组采样对应 io_queryMQ_i_req_bits 字段，并与同拍输入记录按字段和位宽逐位核对"
    timing: "同拍组合透传；字段值变化不依赖握手"
    source: "MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-004; MissReadyGen/MissReadyGen.sv:4-128"
    basis: inferred
    next_action: "请提供独立端口/字段宽度合同以确认无裁剪和逐通道字段集；当前按导出 RTL 与功能点整理对照"
  - id: MRG-FP-005
    statement: "RTL 无时钟、复位和内部状态；相同输入保持多次求值输出不变，输入改变后下一次求值立即反映新输入"
    precondition: "不施加时钟或复位激励，仅在组合求值间改变或保持输入向量"
    observation: "连续多次采样输出快照并在输入变化前后比较"
    timing: "纯组合；无初始化和复位前态语义"
    source: "MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-005; MissReadyGen/MissReadyGen.sv:131-193"
    basis: inferred
    next_action: "请设计负责人确认该无状态组合语义及验证观察方式；当前从 RTL 结构和功能点整理推断"
  - id: MRG-CONFIG
    statement: "完整 DCacheWrapper 配置下 MissReadyGen 的实际参数绑定、通道来源映射（MainPipe/LDU/STU）以及 StorePrefetchL1Enabled 分支尚未由独立配置文档确认"
    precondition: "在 DCacheWrapper 中以实际后端配置实例化 MissReadyGen"
    observation: "核对实例参数、端口数量及通道到上游模块的连接关系"
    timing: "配置与集成期检查，不属于单 DUT 组合动态行为"
    source: "MissReadyGen/DCacheWrapper.scala:969-988,1577-1593"
    basis: open
    next_action: "请设计负责人提供或确认本次基线配置参数与通道绑定；确认前本 UT 只验证导出 MissReadyGen.sv 的 4 通道顶层"
checkpoints:
  - id: C-PASS
    requirement: MRG-FP-001
    stimulus: "4 通道分别注入全零、全一、walking、可区分随机 valid 与 payload 向量，并覆盖 valid 与 ready 各种组合"
    observation: "每次 Step 后整组采样 io_queryMQ_i_req_valid 与对应 req_bits 字段，保存输入刺激记录与输出快照"
    comparison: "以同拍输入向量构造独立逐通道期望（不读取 DUT 内部），逐字段逐位比较 valid 与 payload；完成义务为该轮所有驱动通道均已比较且无额外响应/输出"
  - id: C-READY
    requirement: MRG-FP-002
    stimulus: "驱动 io_queryMQ_i_ready 的全 0、全 1、单 bit、walking 与随机位图，配合 valid 全 0/全 1/混合"
    observation: "每次 Step 后采样 io_in_i_ready 4 位图"
    comparison: "与独立驱动的 ready 位图逐位比较，并确认在 valid 不变时 ready 响应不依赖 valid；完成义务为全部合法 ready 位图与 valid 组合均已采样比较"
  - id: C-INDEP
    requirement: MRG-FP-003
    stimulus: "先单通道改变 valid/payload/ready，再多通道并发改变，保持其余通道输入不变作为对照"
    observation: "变化前后分别采样全部 4 通道输出快照"
    comparison: "所有通道输出与独立逐通道期望一致，未变通道的期望输出保持不变且无跨通道影响；完成义务为单通道改变与多通道并发改变下其余通道输出均与对照一致"
  - id: C-FIELD
    requirement: MRG-FP-004
    stimulus: "对每个通道的每个字段施加全零、全一、单 bit walking（覆盖足够位宽样本）和随机值，包含通道 0 宽字段高位与通道 1..3 字段"
    observation: "采样对应 req_bits 输出字段的整值快照"
    comparison: "按实际端口宽度逐位与输入字段比较，并核对通道字段集合与 RTL 导出端口一致，无裁剪或错位；完成义务为每通道全部导出字段均覆盖形态样本并逐位比较，通道 0 与通道 1..3 字段不对称不得补零"
  - id: C-COMB
    requirement: MRG-FP-005
    stimulus: "不施加时钟/复位；保持同一输入向量多次求值，再改变输入向量并再次求值"
    observation: "记录多次求值后的输出快照和输入变化顺序"
    comparison: "相同输入下输出快照完全一致；输入改变后的下一次求值立即等于新输入对应的独立期望；完成义务为保持重复求值与变化后求值均已比较且全程未施加时钟/复位"
  - id: C-CONFIG
    requirement: MRG-CONFIG
    stimulus: "仅进行资料与端口结构核对，不施加动态激励"
    observation: "核对导出顶层 4 通道端口、Chisel 实例化片段与实际配置来源"
    comparison: "与提供资料对照；缺少独立配置依据的通道绑定保持 open 残留，不计入动态通过范围"
```

## 规格复核记录（3.4.2）

- 核对范围：原始依据（`MissReadyGen/MissReadyGen.sv` 全 195 行、`MissReadyGen/design__functional-points-miss-ready-gen.md` 全 43 行、`MissReadyGen/DCacheWrapper.scala` 相关片段）、行为族 G-PASS/G-READY/G-INDEP/G-FIELD/G-COMB/G-CONFIG、requirements MRG-FP-001..005/MRG-CONFIG 与 checkpoints C-PASS/C-READY/C-INDEP/C-FIELD/C-COMB/C-CONFIG。
- 原文含义逐项核对：
  * 功能点 MRG-FP-001（四路请求直通）→ G-PASS + MRG-FP-001 + C-PASS，覆盖 valid 与全部 payload 字段逐位相等。
  * MRG-FP-002（ready 反向直通且不跨路）→ G-READY + MRG-FP-002 + C-READY。
  * MRG-FP-003（通道间独立）→ G-INDEP + MRG-FP-003 + C-INDEP。
  * MRG-FP-004（位域保真含宽载荷）→ G-FIELD + MRG-FP-004 + C-FIELD，字段集与通道 0（19 字段）/通道 1..3（12 字段）导出端口逐项核对一致。
  * MRG-FP-005（零状态组合语义）→ G-COMB + MRG-FP-005 + C-COMB。
  * 配置/通道绑定（独立来源）→ G-CONFIG + MRG-CONFIG + C-CONFIG，保持 open，不作动态通过声明。
  * RTL 端口/赋值核对：每个输出仅一条恒等 assign（131-193 行），无时钟/复位/内部状态/未归属输出。
- 本轮修正：将来源行号引用 `MissReadyGen.sv:131-194` 统一修正为 `131-193`（194 行为 endmodule）；在 3.3 为 C-PASS/C-READY/C-INDEP/C-FIELD/C-COMB 补充独立 oracle 与完成义务说明；无其他要求遗漏或错链。
- 逐行映射说明：`document_mode=derive`、`documents={}`（见 `ut_project/results/input_inventory.json`），没有启动时提供的原始输入文档，故不建立 `MissReadyGen-line-map.md`，不编造原文物理行号。
- 待确认项：与下文待确认项 1-4 相同（独立功能/接口规格、完整配置与通道绑定、上游协议合法域、`MissReq` 内部类型定义）；相关要求保持 inferred/open，不计入已验证范围。

## 主要风险与待确认项

| 风险 | 说明与影响 | 缓解/后续动作 |
|---|---|---|
| 宽字段覆盖不足 | 历史上仅对部分通道做 walking bit 会导致通道 2/3 的字段高位从未翻转；本次须对通道 0 宽字段与通道 1..3 全部字段分别覆盖 | 在场景和覆盖中逐通道逐字段检查，并审阅原生 toggle 零点 |
| 通道字段不对称 | 通道 0 有 store/amo/pf_source/word_idx/full_overwrite 而无 isSpecMiss；通道 1..3 相反。错位接线或补零会掩盖缺陷 | 由事务类型按真实端口生成字段集，比较时按通道分别核对宽度 |
| 纯组合采样误差 | 无时钟/复位，若按多拍状态机或错误采样相位驱动，可能漏采同拍变化 | 每轮 Step 后整组冻结采样，独立期望只依赖同拍输入历史 |
| 原生覆盖口径 | 连续 assign 网表可能没有 line/branch 点；不能把无点当覆盖达标，也不能忽略 toggle 零点 | 按 CoverageInfo 实际计数审阅；在规格与残列表中记录分母、零点归属和是否可覆盖 |
| 独立依据不足 | 提供的功能点/设计说明自述来自 RTL/Chisel，未获设计 owner 确认 | 所有要求保留 inferred/open；向设计负责人取得独立确认后再升级依据 |
| 内部类型定义缺失 | 提供文件未含 `class MissReq` 定义，字段的内部语义宽度与未导出字段无法由源码独立核对 | 按 OP-CH0/OP-CH1/OP-WD 记录未证明项，保持承接与关闭条件，不用导出端口形状替代独立依据 |
| 协议语义外溢 | 上游 valid 保持、命令编码、字段互斥等不由 DUT 实现；若把它们当 DUT 责任会误判 | 仅将组合直通/独立/无状态列为本层责任，协议合法性写入上层承接 |

待确认项（保持 open，不编造输入或凭据；本轮复核补充了可静态确认的事实及仍缺的证据）：

1. **独立功能/接口规格**：当前无启动时登记的独立文档，请设计负责人确认或提供 MissReadyGen/MissReq 的正式接口与行为规格。本轮可从源码静态确认的仅是结构事实：输入为 `Flipped(DecoupledIO(new MissReq))`、下游为 `DCacheMQQueryIOBundle(req=ValidIO(new MissReq), ready=Input(Bool()))`（`DCacheWrapper.scala:935-939,971`），且 `MissReadyGen` 类内无寄存器/时钟/复位/断言（`:969-988`）；这些不替代 owner 确认的行为要求。
2. **完整配置与通道绑定**：`DCacheWrapper.scala` 的实例化片段引用 `MissReqPortCount`、`LduCnt`、`StaCnt`、`StorePrefetchL1Enabled`，但提供资料中未包含这些配置的独立定义（仅见使用处 `:1075-1085,1117,1577-1593`）。可静态看到绑定逻辑：端口 0 接 `mainPipe`，`1..LduCnt` 接 `ldu(w)`，`StorePrefetchL1Enabled` 为真时 `1+LduCnt+w` 接 `stu(w)`，否则 `stu(w).io.miss_req.ready` 置 false；`queryMQ` 于 `:1611` 对接。导出 4 通道与“MainPipe + 3 路 LoadPipe”结构一致，但实际参数值仍待确认；本 UT 以导出 RTL 的 4 通道顶层为范围。
3. **上游协议与字段合法域**：生产者编码、命令取值范围、背压期间保持义务没有独立上游合同；若后续验收要求这些协议性质，需要补充上游合同或顶层验证。
4. **`MissReq` 内部类型定义缺失**：提供片段仅引用 `MissReq`（`:888,937,971,980` 等）而未包含其 `class MissReq` 定义，因此各字段的内部语义宽度与是否存在本 DUT 未导出的字段只能从生成 RTL 端口读取，未获独立证明；关闭条件为提供该类型定义或设计负责人确认导出字段集完整（见 OP-CH0/OP-CH1/OP-WD）。

## 覆盖目标与退出约定

功能覆盖目标（待后续阶段在覆盖实现中保持语义并按实际 bin 核对）：

- 通道覆盖：4 个通道 × valid、ready、payload 形态。
- 字段覆盖：通道 0 的宽字段类别（store_data/store_mask/amo_data/amo_cmp/addr/vaddr 等）与通道 1..3 的字段类别分别采样，包含边界与 walking 位。
- 独立性与组合覆盖：单通道有效、多通道并发有效、多种 ready 位图，以及通道 × valid、通道 × ready 交叉。
- 具体组名以现有验证入口列出的 `miss_ready_gen.channel/field/independence` 为准（功能点文档中的 `mrg.*` 为历史别名），后续实现须保证组定义与实际观察一致，不用场景标签代替真实比较。

原生覆盖目标：

- 按运行时配置 `ut_line_coverage=true` 与默认阈值执行并复核；不得通过删除 bin、降低目标、缩小交叉或扩大排除取得绿色结果。
- 若当前构建对连续赋值网表产生 0 个 line/branch 点，须在覆盖审阅中如实记录该采集结果和原因，不声称达到行覆盖；对实际采集到的 toggle 点逐项审阅，零点须有覆盖证据或独立依据的残余归因。
- 历史报告的 100% 结果仅属旧基线旧运行，本轮必须由当前原生构建和真实运行重新取得证据。

退出约定（区分功能通过目标与允许披露的残余交付）：

- 默认目标按用户指令执行真实 Toffee 环境构建、运行仿真、验证功能正确性与覆盖：真实原生 DUT 上执行全部 active 场景，独立输入历史 oracle 逐通道逐字段比较，完成义务包括无额外响应、无跨通道副作用和全部合法输入类别覆盖；真实 FAIL 保留并归因，不改成 PASS。
- 在当前资料不足以确认独立要求的项保持 inferred/open；如果外部依据、配置或权限缺失导致部分范围无法验证，可以交付如实披露未完成范围的报告，但该报告不构成硬件通过，不得把未验证、INCOMPLETE、FAIL 或 open 项标成 PASS。
- 残余责任分配：设计 owner 负责正式规格与参数确认；父层负责配置与通道绑定；上游及 MissQueue 负责各自协议合法性；本 UT 仅对导出顶层在已执行且有独立观察的比较范围内负责。
- 每阶段记录阶段日志，最终交付区分验证报告与硬件验收结论；当前阶段仅完成输入准备、设计规格、DUT 功能理解与退出约定，不提前声称任何用例或覆盖目标已通过。
