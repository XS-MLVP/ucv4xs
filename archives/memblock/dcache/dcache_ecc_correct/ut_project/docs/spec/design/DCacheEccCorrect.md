
# DCacheEccCorrect 设计规格

## 范围与来源

本 DUT 为 XiangShan DCache 的 ECC 纠错模块 `DCacheEccCorrect`。设计定义见 `DCacheEccCorrect/DCacheEcc.scala`（含 `DCacheEccDetect` 与 `DCacheEccCorrect` 两个模块），生成 RTL 为 `DCacheEccCorrect/DCacheEccCorrect.sv`，构建输入清单为 `DCacheEccCorrect/filelist.f`（仅 `DCacheEccCorrect.sv`）。上游 `DCacheEccDetect` 完成 ECC 解码与可纠/不可纠分类；本模块只按给定掩码对 tag（寄存后）与 data（组合）执行逐位异或纠正。

输入盘点见 `ut_project/results/input_inventory.json`。当前 `document_mode=derive`，工作区提供的 `DCacheEccCorrect/design__dcache_ecc_correct.md` 与 `DCacheEccCorrect/verification__dcache_ecc_correct.md` 均为待确认草稿（正文为 TODO），不含可确认的行为条款，不能作为 `confirmed` 来源。因此本规格全部行为要求以 RTL 与上下游源码推断（`inferred`），合法输入域与复位合同保持 `open`；在取得独立设计资料前不得声称 `confirmed` 或硬件通过。

未分类来源留项：上述两份 TODO 草稿当前没有可归属的行为条款，不能写入任何行为族；`DCacheEccCorrect/filelist.f` 与 `ut_project/results/input_inventory.json` 仅描述构建与输入盘点元数据，不产生行为族。取得独立条款后，再按来源条款拆分归入对应行为族并回补 requirements，不以“其他”兜底。

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| tag 寄存与 XOR 纠错 | `DCacheEcc.scala#L55-L61`、`DCacheEccCorrect.sv#L168-L230`、`MainPipe.scala#L486-L495`；本层使能寄存 4 way tag/mask 并输出异或 | REQ-TAG-ENABLE、REQ-TAG-HOLD、REQ-RESET | 独立使能/保持/复位合同未确认 |
| data 组合 XOR 纠错 | `DCacheEcc.scala#L63-L66`、`DCacheEccCorrect.sv#L231-L262`、`MainPipe.scala#L621-L622`、`MainPipe.scala#L677-L680`；本层输出 32 bank 异或 | REQ-DATA-XOR、REQ-BANK-INDEPENDENT | data ECC 掩码来源与合法域未确认 |
| 掩码应用边界 | `DCacheEcc.scala#L27-L41`、`DCacheEcc.scala#L58-L66`、`MainPipe.scala#L412-L422`、`MainPipe.scala#L668-L680`；本层对任意掩码逐位 XOR，不做分类 | REQ-MASK-APPLY、REQ-LEGAL-DOMAIN | 可纠/不可纠分类与掩码合法域由上下游承接，当前 open |

## 参数与版本

| 项目 | 值 | 来源 |
|---|---|---|
| DUT top | DCacheEccCorrect | `DCacheEccCorrect/DCacheEccCorrect.sv#L46` |
| 生成器 | CIRCT firtool-1.162.0-param | `DCacheEccCorrect/DCacheEccCorrect.sv#L1` |
| nWays | 4（`io_tag_0..3`、`io_tagErrorMask_0..3`、`io_correctedTag_0..3`） | `DCacheEccCorrect/DCacheEccCorrect.sv#L49-L61`; `DCacheEccCorrect/DCacheEcc.scala#L45` |
| tagBits | 36（每 way 输入输出均为 `[35:0]`） | `DCacheEccCorrect/DCacheEccCorrect.sv#L49-L61`; `DCacheEccCorrect/DCacheEcc.scala#L45` |
| DCacheBanks | 32（`io_data_0..31`、`io_dataErrorMask_0..31`、`io_correctedData_0..31`） | `DCacheEccCorrect/DCacheEccCorrect.sv#L62-L157`; `DCacheEccCorrect/DCacheEcc.scala#L50` |
| DCacheSRAMRowBits | 16（每 bank 输入输出均为 `[15:0]`） | `DCacheEccCorrect/DCacheEccCorrect.sv#L62-L157`; `DCacheEccCorrect/DCacheEcc.scala#L50` |
| 时钟与复位 | clock（上升沿）、reset（当前生成 RTL 为异步高有效） | `DCacheEccCorrect/DCacheEccCorrect.sv#L47-L48`, L168 |
| 参数定义来源 | 参数值由生成端口数量/位宽与 Scala 参数名对应反推；`DCacheModule` 中 `nWays`/`tagBits`/`DCacheBanks`/`DCacheSRAMRowBits` 的声明不在本工作区 | `DCacheEccCorrect/DCacheEcc.scala#L43-L52`（仅见参数名，未见赋值） |

注意：上表参数值来自生成 RTL 端口形状与 Scala 参数名的对应（推断），不是独立规格确认值；若设计参数或生成物变化需重新盘点并复核位宽。

## 接口与可观察性

| 端口组 | 方向 | 位宽/数量 | 说明 |
|---|---|---|---|
| clock, reset | input | 1 | 上升沿时钟；reset 当前实现为异步高有效 |
| io_tag_0..3 | input | 4 × 36 | 每个 way 的原始 tag（使能沿采样） |
| io_tagErrorMask_0..3 | input | 4 × 36 | 每个 way 的 tag 纠错掩码（使能沿采样） |
| io_tagEnable | input | 1 | tag 与 tagErrorMask 寄存器的采样使能 |
| io_correctedTag_0..3 | output | 4 × 36 | 纠正后的 tag，等于寄存后的 tag XOR 寄存后的 mask |
| io_data_0..31 | input | 32 × 16 | 每个 bank 的原始 data |
| io_dataErrorMask_0..31 | input | 32 × 16 | 每个 bank 的 data 纠错掩码 |
| io_correctedData_0..31 | output | 32 × 16 | 纠正后的 data，等于 data XOR mask（组合） |

所有输出位宽与输入一致，无位宽裁剪或隐藏字段；tag/tagErrorMask 内部寄存器状态仅通过使能后的 `io_correctedTag` 以 XOR 结果观察。本模块不导出 correctable/uncorrectable 标志，该分类由上游 `DCacheEccDetect` 及下游 `MainPipe` 的 `s3_data_correctable`/`s3_data_uncorrectable` 承接（`DCacheEccCorrect/MainPipe.scala#L668-L680`）。

### 观察点精度清单

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-TAG-OUT | 4 way 纠正后 tag | 4 × 36 bit | `io_correctedTag_0..3`（4 × 36 bit，全部导出） | MainPipe s2 仅在 local evict 时选择 correctedTag（`MainPipe.scala#L495`、`#L515-L516`） | 输出位宽完整、无裁剪，本层输出可观察 | 取得独立语义合同后关闭语义依据 | 本层 | 功能正确性仍需独立 oracle，当前依据为 inferred |
| OBS-TAG-STATE | tag 与 tagErrorMask 内部寄存器（8 × 36 bit） | 8 × 36 bit 状态，仅 XOR 结果导出 | 只能经 `io_correctedTag` 观察 `tag ^ tagErrorMask` | MainPipe 只消费 correctedTag，不读取单独 tag/mask | 消费者不需要分别观察；XOR 相同则消费者无差别 | 若诊断需要分别观察原始 mask，须新增导出点并确认 | 本层；诊断需求由上层承接 | 不能从端口分别证明 tag 与 mask 的存储内容，只能证明 XOR 输出及保持/复位行为 |
| OBS-DATA-OUT | 32 bank 纠正后 data | 32 × 16 bit | `io_correctedData_0..31`（32 × 16 bit，全部导出） | MainPipe s3 仅在 probe 且 !uncorrectable 时选用 correctedData（`MainPipe.scala#L677-L680`） | 输出位宽完整、无裁剪，本层输出可观察 | 取得独立语义合同后关闭语义依据 | 本层 | 4×36 tag 与 32×16 data 共 656 位须逐位比较，不能抽样 |
| OBS-FLAGS | correctable/uncorrectable 分类标志 | DCacheEccDetect 输出 Bool；`DCacheEccResult` 含 correctable/uncorrectable | 本 DUT 无该输出端口 | MainPipe 直接读取 `s1_tag_decoders` 与 `io.data_ecc` 的标志（`MainPipe.scala#L415-L419`、`#L668-L673`） | 不由本 DUT 承接，分类在上下游完成 | 由上游 DCacheEccDetect 与 DataArray ECC 合同关闭 | DCacheEccDetect / DataArray ECC | 本层不验证可纠/不可纠判定，不能据本 DUT 声称分类正确 |
| OBS-ENABLE | `io_tagEnable` 生产条件 | 1 bit | 输入端口直接驱动 | MainPipe 仅在 `s1_fire && s1_req.local_evict` 置 1（`MainPipe.scala#L488`）；本层使能沿采样，s2 下一拍消费 correctedTag | 合法生产前提明确（推断自 MainPipe） | 独立合同确认 local evict 使能策略 | MainPipe | 端口允许任意使能模式；生产可达为 local evict，压力实验须与生产可达区分 |
| OBS-MASK-DOMAIN | tag/data 掩码合法域 | tag mask 36 bit、data mask 16 bit | `io_tagErrorMask_*` / `io_dataErrorMask_*` 全位导出 | 上游 DCacheEccDetect 与 DataArray ECC 产生 | 留下：data ECC 掩码生产者不在工作区，合法域未确认 | 提供 DataArray ECC / tagCode 独立合同 | 上游 ECC 产生层 | 多 bit 或任意掩码仅作端口压力，不声称生产可达 |
| OBS-RESET | reset 同步/异步与 data 路径复位语义 | 1 bit reset，仅作用于 8 个 tag 寄存器 | reset 输入；`io_correctedTag`/`io_correctedData` 可观察 | 上层 SoC/模块复位约定 | 留下：无独立复位合同 | 设计负责人确认复位同步/异步及 data 路径是否应受复位影响 | 本层复位 / SoC 复位约定 | 当前按生成 RTL 异步高有效观察，不能宣称已确认 |

## 时钟、复位与握手语义

- 时钟：仅 `tag` 与 `tagErrorMask` 8 个寄存器在 `posedge clock` 采样；data 路径为纯组合逻辑，无时钟依赖；模块无多周期状态机。
- 复位：生成 RTL 为异步高有效复位（`always @(posedge clock or posedge reset)`，`DCacheEccCorrect.sv#L168-L189`），复位优先于 `io_tagEnable`，清零 8 个 tag 寄存器；`io_correctedTag` 在复位期间及释放后未使能时为 0。data 组合路径不受 reset 影响。复位释放为异步（模块内无同步器）；仿真中应在依赖 tag 输出前至少施加一次复位以消除未初始化状态（`ENABLE_INITIAL_REG_`/`RANDOMIZE_REG_INIT` 会影响初始值）。独立复位合同缺失，见 REQ-RESET 的 next_action。
- 握手：本 DUT 无 valid/ready、req/resp 或背压接口；输入持续被驱动，tag 路径仅在 `io_tagEnable=1` 的上升沿被接受，data 路径持续组合响应。不适用背压、flush/redirect、取消或超时义务，本规格不虚构这些义务。
- 时序：tag 路径为“使能沿采样、沿后一拍输出”，即 MainPipe 在 s1_fire 时置 `io_tagEnable`，下一拍 s2 读取 `io_correctedTag`（`MainPipe.scala#L486-L495`、`#L515-L516`）；连续 s1_fire 时每次采样在下一拍对应各自 s2 请求。data 路径输入变化后同拍组合输出，MainPipe 在 s2/s3 组合读取（`MainPipe.scala#L621-L622`、`#L677-L680`）。

## 责任边界

| 层 | 职责 | 不在本 DUT 范围 |
|---|---|---|
| 本层 DCacheEccCorrect | 使能寄存 4 way tag/mask，异步复位清零；组合 XOR 生成 correctedTag；组合 XOR 生成 32 bank correctedData | ECC 编码/解码算法、可纠/不可纠分类、错误上报、way 选择、data 选用门控 |
| 上游 DCacheEccDetect | 解码 tag 并产生 errorMask：`correctable = valid && decoded.correctable && !decoded.uncorrectable`，`errorMask = Mux(correctable, decoded.uncorrected ^ decoded.corrected, 0)`（`DCacheEcc.scala#L27-L41`）；MainPipe 以 `EnableTagEcc.B && s1_meta_valids(w) && s1_need_tag` 驱动 valid（`MainPipe.scala#L412-L417`） | 本层不验证上游分类或掩码生成正确性 |
| 上游 DataArray / data ECC | `io.data_resp.raw_data` 与 `io.data_ecc.errorMask` 由 MainPipe 送入本层（`MainPipe.scala#L621-L622`）；data ECC 产生器源码不在本工作区 | 本层不验证 data ECC 产生器与掩码合法域 |
| 下游 MainPipe | s2 仅在 `local_evict` 时用 `s2_req.local_evict_way_en` 选择 correctedTag 作为 `s2_tag`（`MainPipe.scala#L495`、`#L515-L516`）；s3 仅在 `s3_req.probe && !s3_data_uncorrectable(i)` 时选用 correctedData（`MainPipe.scala#L677-L680`）；s3 用 `io.data_ecc.correctable/uncorrectable` 与 `s3_data_error_mask` 判定报告与恢复（`MainPipe.scala#L668-L673`） | way 选择、probe 路径、错误报告、恢复与回放策略不由本 DUT 证明 |

## 合法输入域

| 输入 | 本层接受范围（按 RTL） | 生产可达域（来自上游源码，推断） | 端口压力实验 | 状态 |
|---|---|---|---|---|
| io_tag_0..3 | 任意 36-bit 位模式；使能上升沿采样 | MainPipe 驱动 `tag_resp`（编码 tag 响应低 36 bit，`MainPipe.scala#L410`、`#L486`） | 任意位模式 | inferred |
| io_tagErrorMask_0..3 | 任意 36-bit 位模式；使能上升沿采样 | `DCacheEccDetect.io.errorMask` 仅在 `valid && correctable && !uncorrectable` 时非零，否则为 0（`DCacheEcc.scala#L37-L40`、`MainPipe.scala#L412-L417`） | 多 bit 掩码、任意掩码 | 合法域 open；多 bit 仅端口压力 |
| io_tagEnable | 任意 0/1；与 clock/reset 配合 | MainPipe 仅在 `s1_fire && s1_req.local_evict` 置 1（`MainPipe.scala#L488`） | 连续使能/非使能、复位期间使能 | inferred |
| io_data_0..31 | 任意 16-bit 位模式 | MainPipe 驱动 `io.data_resp.raw_data`（`MainPipe.scala#L621`） | 任意位模式 | inferred |
| io_dataErrorMask_0..31 | 任意 16-bit 位模式 | MainPipe 驱动 `io.data_ecc.errorMask`（`MainPipe.scala#L622`）；data ECC 产生器不在工作区 | 多 bit 掩码、任意掩码 | open |
| reset | 任意时刻断言/释放；当前 RTL 异步高有效 | SoC/模块复位约定不在工作区 | 在途复位、复位期间使能 | open（同步/异步与 data 路径语义待确认） |

本模块不对掩码做合法性检查或内部抑制；上游仅在可纠时输出非零 tag 掩码，因此生产可达的 tag 非零掩码应来自 tagCode 可纠错误模式，多 bit 或任意掩码实验必须与生产可达场景分开记录。

## 主要风险

1. 无独立规格：仅有的两份输入文档为 TODO 草稿，全部要求只能标 `inferred`，输入合法域标 `open`；硬件通过验收需先取得设计负责人确认。
2. 复位语义：生成 SV 为异步复位（`always @(posedge clock or posedge reset)`），且仅复位 tag 寄存器，不影响 data 组合路径；独立合同缺失，易被误期望为同步复位或同时清零 data。
3. 非使能周期保持：`io_tagEnable=0` 时保持上次捕获值由 RTL 推断，消费者是否依赖该保持语义未确认；MainPipe 在 s1_fire 置使能、s2 下一拍消费 correctedTag，需保持到 s2 采样前。
4. 合法掩码域：上游仅在 correctable 时产生非零 mask，但本模块对任意位模式执行 XOR；多位掩码是否属于合法输入域未确认；data ECC 掩码产生器不在工作区。
5. 大位宽全量比较：4×36 tag 与 32×16 data 共 656 个输出位，必须逐位比较，不能抽样或用单一聚合值代替。
6. 源码与生成物漂移：构建使用 `DCacheEccCorrect.sv`，需保持其与 `DCacheEcc.scala` 参数（4 way、36 bit、32 bank、16 bit）一致；输入指纹变化须重新盘点与复验。
7. 状态可观察性限制：内部 tag 与 tagErrorMask 只能经 XOR 结果观察，分类标志不在本 DUT 导出；验证只能证明 XOR 输出、保持与复位行为，不能分别证明内部原始值或错误分类。

## 覆盖目标与退出约定

### 覆盖目标

- 功能覆盖：默认目标 100%，由后续验证规格定义的 cover group/bin 统计实际观察与已比较行为；场景标签不代替采样。
- 原生覆盖：沿用 `ut_native_coverage_thresholds=default`，即 line ≥ 90%、branch ≥ 90%、toggle ≥ 90%；行覆盖必须采集。零点须逐项审阅并处置为 `justified`（有独立依据）、`optional`（有依据的非必验）或 `gap`；必验缺口阻止验收。

### 交付口径

- 硬件通过（hardware pass）：要求所有要求具备 `confirmed` 独立依据、全部 active 场景真实执行并 PASS、功能覆盖 100%、原生覆盖达标且无未决 `gap`/FAIL/open 项。当前 derive 模式下存在 `inferred`/`open` 项，尚不能宣称该口径达成。
- 报告交付（允许披露未完成范围）：在保留真实 FAIL、`inferred`/`open` 依据状态与覆盖缺口的前提下交付验证报告；必须逐项披露未证明范围、残余责任与关闭条件，不得把未证明范围写成 PASS 或宣称整个 DUT 已通过。

### 待用户确认项

1. 本次交付要求硬件通过验收，还是允许披露未完成范围的报告交付？
2. 请提供 `DCacheEccCorrect` 的独立设计规格或上游 `DCacheEccDetect`/tagCode 合同，以确认行为要求、复位同步/异步语义与合法掩码域；取得后重新启动以将对应条目升级为 `confirmed`。

## 功能点定义与检查点方案

以下 `requirements` 按可独立判定的承诺逐条写明行为、合法前提、可观察结果、时序与来源；`checkpoints` 确定拟激励、拟观察与拟比较，其字段级检查方案与完成义务已由 3.3 细化，本阶段不要求实际采样或运行。`REQ-LEGAL-DOMAIN` 是输入域前提而非本层可观察输出承诺，独立合同确认前不计为通过。

### 检查点方案（3.3 细化）

观察精度三向核对（规格语义 / 源码读写者 / 生成端口）：`io_correctedTag_0..3`（4×36 = 144 bit）与 `io_correctedData_0..31`（32×16 = 512 bit）全部导出且与输入等宽，无位宽裁剪，必须逐位比较；tag/tagErrorMask 内部寄存器（OBS-TAG-STATE）只能经 XOR 结果观察；correctable/uncorrectable 分类标志无本层输出端口（OBS-FLAGS），由上游 DCacheEccDetect 与 DataArray ECC 承接；掩码合法域（OBS-MASK-DOMAIN）与复位合同（OBS-RESET）仍为未决项，待验证规格安排场景或范围处置，本设计方案不声称已 checked。

有效相位与完成义务：tag 路径在 `io_tagEnable=1` 的上升沿采样、沿后一拍比较（使能沿当拍输出仍为上次捕获值）；data 路径为组合直通，输入稳定后同拍比较；reset 当前 RTL 为异步高有效且优先于 `io_tagEnable`，独立合同未确认前按此实现观察。模块无 valid/ready、背压、flush/redirect、取消或超时接口，不虚构握手或完成义务。每项比较须覆盖全部相关输出位（4×36 tag、32×16 data 或两者）、逐 way/bank 结清；仿真中先施加至少一次 reset 以消除未初始化状态；多位掩码与端口压力样本单独标注，不计为生产可达通过。

```yaml
kind: design
dut: DCacheEccCorrect
behavior_groups:
  - id: G-TAG-CORRECT
    behavior: "4 个 way 的 tag 与 tagErrorMask 在 io_tagEnable 有效沿寄存，io_correctedTag 为两者逐位异或；非使能周期保持，复位清零"
    source: "DCacheEccCorrect/DCacheEcc.scala#L55-L61; DCacheEccCorrect/DCacheEccCorrect.sv#L160-L230; DCacheEccCorrect/MainPipe.scala#L486-L495"
    responsibility: "本层 DCacheEccCorrect 的 tag 寄存、使能保持、复位与 XOR 纠错；上游 DCacheEccDetect 的 ECC 解码/分类与下游 MainPipe 的 way 选择不在本 DUT 范围"
    requirements: [REQ-TAG-ENABLE, REQ-TAG-HOLD, REQ-RESET]
  - id: G-DATA-CORRECT
    behavior: "32 个 bank 的 io_correctedData 为 io_data 与 io_dataErrorMask 的逐位组合异或，无时钟延迟"
    source: "DCacheEccCorrect/DCacheEcc.scala#L63-L66; DCacheEccCorrect/DCacheEccCorrect.sv#L231-L262; DCacheEccCorrect/MainPipe.scala#L621-L622, L677-L680"
    responsibility: "本层 DCacheEccCorrect 的 data 组合 XOR；SRAM 读出与 data ECC 检测/分类由上游承接"
    requirements: [REQ-DATA-XOR, REQ-BANK-INDEPENDENT]
  - id: G-MASK-BOUNDARY
    behavior: "按给定掩码逐位翻转，不做可纠/不可纠分类或内部抑制；掩码合法输入域待独立确认"
    source: "DCacheEccCorrect/DCacheEcc.scala#L27-L41, L58-L66; DCacheEccCorrect/MainPipe.scala#L412-L422, L668-L680"
    responsibility: "本层对任意给定位模式执行 XOR；错误分类与是否采用纠正结果由上游 DCacheEccDetect 和下游 MainPipe 承接"
    requirements: [REQ-MASK-APPLY, REQ-LEGAL-DOMAIN]
requirements:
  - id: REQ-TAG-ENABLE
    statement: "reset 无效且上升沿 io_tagEnable=1 时，4 个 way 分别捕获 io_tag_i 与 io_tagErrorMask_i，采样沿之后 io_correctedTag_i = 捕获 tag_i XOR 捕获 mask_i，各 way 独立、每 way 36 bit"
    precondition: "reset 无效；io_tagEnable=1 在上升沿稳定；输入与掩码为合法位模式；仿真中应先完成一次 reset 以消除未初始化状态"
    observation: "使能上升沿后的周期读取 io_correctedTag_0..3 全部 4×36 bit（每 way 36 bit），与独立模型计算的 tag XOR mask 逐位比较（OBS-TAG-OUT）"
    timing: "使能采样沿后一拍生效，并保持到下一次使能或复位；与 MainPipe s1_fire 置使能、s2 下一拍消费对齐"
    source: "DCacheEccCorrect/DCacheEcc.scala#L55-L61; DCacheEccCorrect/DCacheEccCorrect.sv#L168-L230; DCacheEccCorrect/MainPipe.scala#L486-L495"
    basis: inferred
    next_action: "请设计/接口负责人提供独立规格并确认 tag 纠错的一拍使能语义与 way 独立要求"
  - id: REQ-TAG-HOLD
    statement: "reset 无效且 io_tagEnable=0 时，tag 与 tagErrorMask 寄存器保持上次使能值，io_correctedTag 保持对应 XOR 结果，不随当前 io_tag/io_tagErrorMask 变化"
    precondition: "reset 无效；io_tagEnable=0 的上升沿；可在同拍改变 io_tag/io_tagErrorMask"
    observation: "连续多个周期读取 io_correctedTag_0..3，检查其等于最近一次使能捕获值的 XOR，且与当前输入无关（OBS-TAG-OUT、OBS-TAG-STATE）"
    timing: "保持到下一次使能或复位；覆盖 MainPipe s1_fire 后到 s2 消费之间的保持窗口"
    source: "DCacheEccCorrect/DCacheEcc.scala#L55-L56; DCacheEccCorrect/DCacheEccCorrect.sv#L179-L188"
    basis: inferred
    next_action: "请确认消费者是否依赖非使能周期的保持值；当前仅由 RegEnable 与 MainPipe s1/s2 时序推断"
  - id: REQ-RESET
    statement: "reset 有效时 tag 与 tagErrorMask 寄存器清零，io_correctedTag_i = 0，且与 io_tagEnable 和当前输入无关；复位释放后在新的使能前保持 0。data 路径为组合逻辑，reset 不改变 io_correctedData 的输入异或行为"
    precondition: "reset 断言（当前生成 RTL 为异步复位）；可在任意 tagEnable 与输入状态施加"
    observation: "reset 期间及释放后未使能周期检查 io_correctedTag_0..3 为 0；同时检查 reset 期间 io_correctedData_0..31 仍等于 data XOR mask（OBS-RESET、OBS-TAG-OUT、OBS-DATA-OUT）"
    timing: "当前生成 RTL 中复位异步生效（always @(posedge clock or posedge reset)），优先级高于 io_tagEnable；独立确认前按此实现观察"
    source: "DCacheEccCorrect/DCacheEccCorrect.sv#L168-L178, L227-L262; DCacheEccCorrect/DCacheEcc.scala#L55-L66"
    basis: inferred
    next_action: "请设计负责人确认复位同步/异步性质、释放时序以及 data 路径是否应受复位影响"
  - id: REQ-DATA-XOR
    statement: "io_correctedData_i = io_data_i XOR io_dataErrorMask_i 对全部 32 个 bank 逐位组合成立，每 bank 16 bit，无时钟延迟，不受 reset 与 io_tagEnable 影响"
    precondition: "任意稳定输入数据与掩码；无需时钟沿"
    observation: "输入变化后同一组合拍读取 io_correctedData_0..31 全部 32×16 bit（每 bank 16 bit），与独立 XOR 逐位比较（OBS-DATA-OUT）"
    timing: "组合直通；输入变化后输出随之变化"
    source: "DCacheEccCorrect/DCacheEcc.scala#L63-L66; DCacheEccCorrect/DCacheEccCorrect.sv#L231-L262"
    basis: inferred
    next_action: "请确认 data 纠正应纯组合且不受 reset 影响；当前仅有 RTL 推断"
  - id: REQ-BANK-INDEPENDENT
    statement: "4 个 tag way 与 32 个 data bank 相互独立：任一 way/bank 的输入或掩码变化不改变其他 way/bank 的输出，全部输出位均可翻转；tag way 独立性与 data bank 独立性分别在使能沿后一拍与同拍组合输出上独立判定"
    precondition: "任意合法输入与掩码"
    observation: "对单个 way/bank 施加非零掩码并改变其他 way/bank 输入，检查各输出仅依赖自身输入与掩码（OBS-TAG-OUT、OBS-DATA-OUT）"
    timing: "tag 路径在使能后一拍；data 路径同拍"
    source: "DCacheEccCorrect/DCacheEcc.scala#L59-L66; DCacheEccCorrect/DCacheEccCorrect.sv#L227-L262"
    basis: inferred
    next_action: "请确认 way/bank 独立性与无跨位串扰要求"
  - id: REQ-MASK-APPLY
    statement: "模块按给定掩码逐位执行 XOR，掩码位为 1 则翻转对应输出位、为 0 则保持；对多位掩码同样不内部抑制、不做可纠/不可纠分类"
    precondition: "任意 36-bit tag mask 与 16-bit data mask"
    observation: "检查 io_correctedTag/io_correctedData 与输入按位 XOR 一致，包含多位置 1 的掩码；可纠/不可纠分类无本层输出端口（OBS-FLAGS）由上游承接，本层只观察逐位翻转（OBS-TAG-OUT、OBS-DATA-OUT）"
    timing: "同 REQ-TAG-ENABLE 与 REQ-DATA-XOR"
    source: "DCacheEccCorrect/DCacheEcc.scala#L58-L66; DCacheEccCorrect/DCacheEccCorrect.sv#L227-L262; DCacheEccCorrect/MainPipe.scala#L668-L680"
    basis: inferred
    next_action: "请确认多位掩码是否属于合法输入域；当前 RTL 对任意掩码逐位 XOR，上游 DCacheEccDetect 仅在 correctable 时输出非零 mask"
  - id: REQ-LEGAL-DOMAIN
    statement: "合法输入域尚未由独立文档定义：上游 DCacheEccDetect 对 tag 仅在 valid && correctable && !uncorrectable 时输出非零 errorMask，对 data 仅传递 data_ecc.errorMask；本模块不检查掩码来源。多 bit 掩码、未初始化或非法编码的处理为待确认项；该条定义输入域前提而非本层可观察输出承诺，独立合同确认前不得计为通过"
    precondition: "讨论输入合法域"
    observation: "区分生产可达域（全 0、单 bit 等）与端口压力实验（多 bit 等）并分别记录（OBS-MASK-DOMAIN、OBS-ENABLE）"
    timing: "不适用（域定义）"
    source: "DCacheEccCorrect/DCacheEcc.scala#L27-L41, L58-L66; DCacheEccCorrect/MainPipe.scala#L412-L422, L486-L488, L621-L622, L668-L680"
    basis: open
    next_action: "请提供上游 DCacheEccDetect/tagCode 与 DataArray ECC 的独立合同或确认掩码合法域；确认前多 bit 实验仅作端口压力，不声称生产可达"
checkpoints:
  - id: C-TAG-ENABLE
    requirement: REQ-TAG-ENABLE
    stimulus: "reset 释放后以 io_tagEnable=1 连续采样多个互不相同的 4×36 bit tag/mask 组合，含全 0、全 1、单 bit 与多位模式（多位掩码标注为端口压力）"
    observation: "在每次使能上升沿后的下一拍（寄存器更新后、下一上升沿前）取得 io_correctedTag_0..3 全部 4×36 bit（OBS-TAG-OUT）；使能沿当拍输出仍为上次捕获值"
    comparison: "与独立记录的上次使能输入按 way 计算 tag XOR mask 逐位比较全部 144 bit，并检查 way 间无串扰；完成义务：每个使能样本在生效拍完成全位比较，并确认非目标 way 未受影响"
  - id: C-TAG-HOLD
    requirement: REQ-TAG-HOLD
    stimulus: "使能捕获一组非零值后拉低 io_tagEnable，并在连续多个非使能周期改变 io_tag/io_tagErrorMask，覆盖一次使能→非使能→再使能序列"
    observation: "在每个非使能上升沿后的周期读取 io_correctedTag_0..3 全部 144 bit（OBS-TAG-OUT）；当前输入变化不得反映到输出"
    comparison: "检查输出保持最近一次使能捕获值的 XOR 逐位一致，且与当前输入无关；完成义务：逐拍比较整个保持窗口并在再次使能后确认输出切换为新捕获值"
  - id: C-RESET
    requirement: REQ-RESET
    stimulus: "在已捕获非零 tag/mask 后施加 reset（分别覆盖 io_tagEnable=1 与 0），保持 reset 若干拍后释放并保持非使能；同时改变 io_data/io_dataErrorMask"
    observation: "reset 有效期间与释放后未使能周期读取 io_correctedTag_0..3（应全 0）；同拍读取 io_correctedData_0..31 与 data XOR mask 比较（OBS-RESET、OBS-TAG-OUT、OBS-DATA-OUT）"
    comparison: "检查 correctedTag 全 0 且 reset 优先于 tagEnable；检查 correctedData 仍等于 data XOR mask（reset 不影响组合路径）；完成义务：覆盖 reset 期间与释放后未使能两个相位，并验证复位后新使能可恢复正确 XOR"
  - id: C-DATA-XOR
    requirement: REQ-DATA-XOR
    stimulus: "对 32 个 bank 施加多样的 data/mask 组合，包括全 0、全 1、单 bit 与多位模式，覆盖每 bank 16 bit；不依赖时钟沿，输入稳定后观察"
    observation: "输入稳定后同拍读取 io_correctedData_0..31 全部 32×16=512 bit（OBS-DATA-OUT）；改变 tag 寄存器状态（使能/非使能）不改变 data 输出"
    comparison: "与独立 XOR 逐位比较全部 512 bit；完成义务：每个组合覆盖全部 bank 与 bit 位置，并确认组合直通无时钟延迟、不受 reset 与 io_tagEnable 影响"
  - id: C-BANK-INDEPENDENT
    requirement: REQ-BANK-INDEPENDENT
    stimulus: "单独改变某一 tag way 或 data bank 的输入/掩码，保持其他 way/bank 不变，再对调；tag 路径在使能沿后观察，data 路径同拍观察"
    observation: "比较变化前后全部 4 way correctedTag（144 bit）与 32 bank correctedData（512 bit）（OBS-TAG-OUT、OBS-DATA-OUT）"
    comparison: "检查仅目标 way/bank 输出改变、其他输出逐位保持不变且无跨位串扰；完成义务：tag way 独立性在使能后一拍判定，data bank 独立性在同拍判定，两者分别结清"
  - id: C-MASK-APPLY
    requirement: REQ-MASK-APPLY
    stimulus: "对 tag 与 data 分别施加全 0、单 bit 及多位掩码（多位标注为端口压力），保持对应原始输入固定"
    observation: "读取对应 io_correctedTag_0..3（144 bit）或 io_correctedData_0..31（512 bit）；分类标志不在本层导出（OBS-FLAGS 由上游承接）"
    comparison: "与按位 XOR 逐位比较：掩码位 1 翻转、0 保持，多位掩码不被内部清零；完成义务：tag 与 data 两种路径分别完成全位比较，未确认合法域的多位掩码不记为生产可达通过"
  - id: C-LEGAL-DOMAIN
    requirement: REQ-LEGAL-DOMAIN
    stimulus: "合同确认后按生产可达域构造掩码（tag 仅 correctable 时非零、data 来自 data_ecc），并单列端口压力实验"
    observation: "记录各类掩码来源与生产可达性证据（OBS-MASK-DOMAIN、OBS-ENABLE）"
    comparison: "待上游合同确认后定义独立判据；确认前该项保持未决、不计入通过；完成义务：取得 DCacheEccDetect/tagCode 与 DataArray ECC 独立合同后再补生产可达与压力分离的比较"
```

## 规格复核记录（3.4.2）

- 核对范围：逐项读取 `DCacheEcc.scala`、`DCacheEccCorrect.sv`、`MainPipe.scala` 的相关行及两份 TODO 草稿，对照 `behavior_groups`、`requirements`、`checkpoints` 的语义与链接。
- 核对结论：3 个行为族覆盖全部 7 条 requirements；每条 requirement 有唯一 checkpoint，且均写明合法刺激、观察字段与有效相位、独立比较规则和完成义务；源码引用经核对一致（4 way/36 bit、32 bank/16 bit；tag 使能沿采样、异步高有效 reset 优先且仅清零 tag 寄存器；data 纯组合 XOR）。
- 实际修正：将 REQ-TAG-ENABLE 观察位宽明确为 4×36 bit、REQ-DATA-XOR 明确为 32×16 bit；标题由“3.2 初稿”更新为“功能点定义与检查点方案”。
- 未确认项：无独立规格（全部 requirements 为 inferred/open）；复位同步/异步与 data 路径复位语义（OBS-RESET）；掩码合法域（OBS-MASK-DOMAIN）；内部 tag/mask 不可分别观察（OBS-TAG-STATE）；分类标志由上游承接（OBS-FLAGS）。逐行映射因 document_mode=derive 且 documents={} 无独立文本规格，按规则跳过，不补造。
