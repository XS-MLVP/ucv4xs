
# DCacheEccDetect_160 设计规格

## 范围与来源

本次 DUT 为 `DCacheEccDetect_160`，顶层端口由 `DCacheEccDetect_160/DCacheEccDetect_160.sv`（CIRCT firtool-1.162.0-param 生成）给出，源设计位于 `DCacheEccDetect_160/DCacheEcc.scala` 的 `DCacheEccDetect(dataBits, code)`（第 27–41 行）及结果类型 `DCacheEccResult`（第 21–25 行）。上游实例见 `DCacheEccDetect_160/LoadPipe.scala` 第 209–217 行：每个 way 例化 `new DCacheEccDetect(tagBits, dcacheParameters.tagCode)`，`io.encoded` 接 `s1_enctag_resp(w)`，`io.valid` 由 `EnableTagEcc.B && meta_resp(w).coh.isValid()` 驱动。

输入盘点（`results/input_inventory.json`）显示 `document_mode: derive` 且 `documents: {}`：启动时未提供独立的接口/ECC 规范或 `utility.Code` 源码，`DCacheEccDetect_160/design__dcache_ecc_detect_tag.md` 与 `verification__dcache_ecc_detect_tag.md` 仅为 TODO 草稿（design 草稿 L3–L19、verification 草稿 L3–L22 均为待确认占位）。因此本规格所有行为均为从 RTL 推断的候选（`basis: inferred`），`confirmed` 项为 0，不能作为独立正确性证明；需用户提供独立 tag ECC/Code 定义或由设计负责人确认后才能转为 `confirmed`。

来源角色区分如下（不把生成 RTL/源码当作独立 oracle）：

| 来源 | 实际内容 | 在本规格中的角色 |
|---|---|---|
| `results/input_inventory.json` | 盘点结果、RTL 指纹、`documents: {}` | 证明资料缺口与输入版本 |
| `DCacheEccDetect_160/DCacheEccDetect_160.sv` | CIRCT 生成顶层（47 行） | 物理端口、位宽与组合方程线索；非独立语义 |
| `DCacheEccDetect_160/DCacheEcc.scala` | 源设计 `DCacheEccDetect`/`DCacheEccCorrect`（L21–L67） | 意图、读写者与上下游关系线索；非独立语义 |
| `DCacheEccDetect_160/LoadPipe.scala` | 上游实例与消费者（L208–L223、L373–L380、L451–L453、L597–L610） | producer/consumer 与门控条件线索 |
| `DCacheEccDetect_160/design__dcache_ecc_detect_tag.md`、`verification__dcache_ecc_detect_tag.md` | TODO 草稿 | 仅证明缺少确认规格，不构成要求 |

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| 有效门控 | 本层组合输出在 valid=0 时清零 | REQ-VALID-GATE | valid 的上游生成条件由 LoadPipe 承接 |
| 接口与组合性 | 本层无时钟/复位/状态，输出仅为当前输入组合函数 | REQ-COMB-STATELESS | 无状态与无副作用由生成 RTL 结构支持，但独立接口合同缺失，保持 inferred |
| SECDED 分类 | 本层对 43 位编码字做校验分类 | REQ-NOERR, REQ-SBE-DATA, REQ-SBE-PARITY, REQ-SBE-OVERALL, REQ-DBE, REQ-UNDETECTED, REQ-MISCORRECT | 多比特误判边界属 SECDED 算法固有限制，尚未有独立合同确认 |
| 错误掩码映射 | 本层在 correctable 时输出 36 位数据位 one-hot 掩码 | REQ-MASK-MAP | 掩码到 tag 位序与上游 tagBits 对应关系待独立确认；提供的 LoadPipe 快照仅读取 correctable/uncorrectable，未接 errorMask（OBS-ERRORMASK） |
| 纠错与消费 | 不在本层；DCacheEccCorrect 以 errorMask 对 tag 做 XOR（DCacheEcc.scala L43–L61），LoadPipe 用 correctable/uncorrectable 做命中排除、evict 与错误上报（LoadPipe.scala L215–L223、L373–L380、L451–L453、L605–L610） | — | 由上层或其它实例验证，不在本 DUT 证据范围 |

## 参数与版本

- 顶层：`DCacheEccDetect_160`；RTL 输入指纹见 `results/input_inventory.json`。
- `dataBits = 36`（由 `io_errorMask[35:0]` 推断）；编码字宽 `code.width(36) = 43`（由 `io_encoded[42:0]` 推断）。模块名中的 `160` 不直接作为参数证明，需独立参数来源确认。
- 推断的码字布局：`encoded[35:0]` 为 36 位数据；`encoded[41:36]` 为 6 位 Hamming 校验位，对应 syndrome 列 1,2,4,8,16,32；`encoded[42]` 为总校验位（不参与 syndrome）。
- 数据位 i 的 syndrome 列 `col(i)` 为 3..42 中排除 2 的幂后的 36 个值：3,5,6,7,9..15,17..31,33..42；该列映射由 SV L10–L15 掩码逐位展开得到（见下文）。
- 版本/参数确认状态：`inferred`。`tagBits` 与 `dcacheParameters.tagCode` 的实际定义未随输入提供；`s1_tag_resp` 取 `encTag(tagBits-1,0)`（LoadPipe L208），但 `encTagBits` 与 `tagBits` 关系未在快照定义。

## 时钟、复位与接口时序

- 端口方向与位宽以 `DCacheEccDetect_160.sv` L2–L8 为准：`io_encoded[42:0]` 输入、`io_valid` 输入、`io_errorMask[35:0]` 输出、`io_correctable` 输出、`io_uncorrectable` 输出；不存在 clk、reset、ready/valid、中断、CSR 或调试端口。
- 该 DUT 为纯组合模块：`assign` 直接由当前输入计算三个输出（SV L34–L45；Scala L36–L40），无寄存器、无内部状态、无跨拍历史。
- 时序合同仅为组合稳定关系：输入改变后经组合延迟在同一评估拍内更新输出；没有时钟沿采样、没有多周期延迟、没有复位取消或 flush 语义。验证中应在输入稳定后同拍读取三个输出，不虚构时钟、复位或握手义务。
- 禁止副作用：不写任何存储/CSR/状态，不产生除上述三个输出外的可观察结果，也不改变上游状态；相同输入重复求值必须得到相同输出。

| 接口/时序项 | 是否适用 | 依据与处理 |
|---|---|---|
| 时钟与复位 | 不适用 | SV L2–L8 无 clk/rst 端口；不定义复位值或复位沿义务 |
| 握手/背压 | 不适用 | 无 valid/ready 或 decoupled 端口；`io_valid` 是输入使能而非握手 |
| 内部状态/跨拍保持 | 不适用 | 全为组合 `assign`（SV L10–L45），无 always_ff/寄存器 |
| flush/redirect/取消 | 不适用 | 无事务队列或在途状态，无取消语义 |
| 异常优先级 | 不适用 | 仅按 P/S 与 valid 的组合分类，无多个独立异常源 |
| 上电/未知态 | 2 态仿真范围 | 原生仿真不覆盖 X/Z；仅在残余中说明，不虚构复位要求 |

## 端口与观察

| 端口 | 方向 | 位宽 | 观察/驱动语义 |
|---|---|---|---|
| `io_encoded` | 输入 | 43 | 被检测的编码 tag 字；任意 43 位取值端口合法；功能场景由独立 SECDED 模型生成无错码字并注入错误 |
| `io_valid` | 输入 | 1 | 解码使能；0 时所有输出必须为 0；由 LoadPipe L212 驱动 |
| `io_errorMask` | 输出 | 36 | correctable 时的数据位 one-hot 错误掩码；其余为 0；掩码第 i 位对应数据位 i（推断） |
| `io_correctable` | 输出 | 1 | 可纠正错误标志 |
| `io_uncorrectable` | 输出 | 1 | 不可纠正错误标志 |

本 DUT 无时钟、复位、握手、背压或内部状态；输出为纯组合逻辑，需在输入稳定后同拍观察。端口清单与 `DCacheEccDetect_160.sv` L2–L8 一致；没有额外可观察的中间字段导出。

## 观察点精度与三向核对

三向来源：规格语义（待独立确认）、源码读写者（`DCacheEccDetect_160.sv` L10–L45、`DCacheEcc.scala` L21–L67、`LoadPipe.scala` L208–L223/L373–L380/L451–L453/L597–L610）与实际导出端口（`DCacheEccDetect_160.sv` L2–L8）。当前无独立规格，因此所有“关闭”仅表示端口/字段三向一致，不表示独立正确性已证明；缺独立依据的条目保持保留/未验证。

| id | 字段/行为 | 内部语义宽度与来源 | 实际导出端口 | 消费者需要与位置 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-ENCODED | 被检测 tag 编码字 | `code.width(dataBits)` 推断 43；`decoded = code.decode(io.encoded)`（Scala L36）；SV L10–L15 按 43 位取 syndrome | `io_encoded[42:0]` 输入 | producer LoadPipe L211 `s1_enctag_resp(w)`（宽度 `encTagBits` 未在快照定义） | 保留（端口存在，宽度与推断一致；位序/码定义无独立依据） | 提供独立 `tagCode`/`Code` 定义及 `tagBits`/`encTagBits` 关系 | LoadPipe / 设计负责人 | 不能确认 36 位数据与 tag 位序的真实对应 |
| OBS-VALID | 解码使能 | Bool；Scala L37–L38 与 SV L34/L45 用 valid 门控 correctable/uncorrectable | `io_valid` 输入 | producer LoadPipe L212 `EnableTagEcc.B && meta_resp(w).coh.isValid()` | 保留（门控行为一致，独立语义缺失） | 独立规格确认 valid=0 清零与上游有效条件 | LoadPipe / 设计负责人 | 不能把上游有效条件当作本 DUT 语义证明 |
| OBS-ERRORMASK | 36 位数据位错误掩码 | 内部 `errorMask = decoded.uncorrected ^ decoded.corrected`（Scala L39，语义宽度 43 截为 36）；SV L16–L43 仅从 syndrome OH 取数据列 `[42:33],[31:17],[15:9],[7:5],[3]` | `io_errorMask[35:0]` 输出 | 预期消费者 `DCacheEccCorrect.tagErrorMask`（Scala L46/L56/L60，`tagBits` 宽）；提供的 LoadPipe 仅读 `io.correctable`/`io.uncorrectable`（L215–L217），未接 errorMask | 保留（本层 36 位 one-hot 映射可由 RTL 核对；消费者接线与位序未证明，缺接线候选不等于已确认缺陷） | 提供完整上层接线或独立位序/纠错合同 | 上层 / 设计负责人 | 不能声称端到端 tag 纠错正确，只能验证本层掩码对推断映射的符合性 |
| OBS-CORRECTABLE | 可纠正标志 | Bool；SV L34 `valid & P & ~uncorrectable_2` 等价 `valid & P`；Scala L37 | `io_correctable` 输出 | LoadPipe L215–L217 `s1_tag_correctable`/`s1_tag_errors` 排除命中 way，L373–L380 仅在可纠正且无不可纠正时发 `tag_evict` | 保留（输出存在、消费者路径可见；语义无独立依据） | 独立规格确认 SECDED 分类与上层策略 | LoadPipe / 设计负责人 | 不能以 LoadPipe 使用方式反证本层分类正确 |
| OBS-UNCORRECTABLE | 不可纠正标志 | Bool；SV L26–L33/L45 `valid & ~P & (S!=0)`；Scala L38 | `io_uncorrectable` 输出 | LoadPipe L216–L217 进入 `s1_tag_errors`，L373–L374 抑制 `tag_evict`，L605–L607 进入 `s3_uec` 与 CE 权限 | 保留（输出存在、消费者路径可见；语义无独立依据） | 独立规格确认不可纠正判定与上层策略 | LoadPipe / 设计负责人 | 不能以 LoadPipe 使用方式反证本层分类正确 |
| OBS-PARITY-POS | 校验位/总校验位错误位置 | 内部 syndrome S 可区分 7 个校验位置（1,2,4,8,16,32 与 S=0 的总校验位），但未导出 | 无对应端口；`io_errorMask` 仅数据位，校验位单错时为 0，仅 `io_correctable=1` 可区分有无数据掩码 | 推断消费者 `DCacheEccCorrect` 只对数据 tag 位做 XOR（Scala L60），不需要校验位位置；诊断/scrub 是否需要未提供 | 保留（推断无需该位，但缺独立消费者合同） | 上层合同确认仅需数据位掩码，或补充诊断需求 | 上层 / 设计负责人 | 无法从输出区分 7 种校验位/总校验位错误位置；不能宣称诊断精度已验证 |
| OBS-SYNDROME-RANGE | 超列范围 syndrome | S 为 6 位（0..63）；生成 RTL 仅选择 OH[42:33] 等数据列，OH[63:43] 被忽略；S∈43..63 只能由多比特模式产生 | 通过 `io_errorMask=0` 与 `io_correctable=1` 间接观察 | 无直接消费者；属 SECDED 误纠边界（REQ-MISCORRECT） | 保留为边界行为（非独立纠错通过） | 独立 SECDED 合同确认多比特误纠边界 | 设计负责人 | 不能把多比特误纠当作正确纠错证据 |
| OBS-INTERNAL-DECODED | `decoded.correctable/uncorrectable/uncorrected/corrected` | 内部 `utility.Code.decode` 结果（Scala L36），未逐个导出；SV 仅导出 5 个端口 | 由 `io_correctable`/`io_uncorrectable`/`io_errorMask` 组合体现 | 本层输出即消费者所需（Scala L37–L40） | 关闭（对已导出端口无缺字段；中间值不可直接探测） | 若后续需探测中间 corrected/uncorrected 值，需独立观察路径或导出需求 | 本层 | 不能直接观察中间码字，只能通过输出反推；独立 oracle 仍待外部 Code 定义 |

## 候选行为定义（inferred）

令 `P = ^io_encoded[42:0]`（总奇偶），`S` 为 6 位 syndrome，`S = {W5,W4,W3,W2,W1,W0}`，其中生成 RTL 的 syndrome 方程（SV L10–L15）为：

- `W0 = ^(io_encoded[36:0] & 37'h1556AAAD5B)`
- `W1 = ^(io_encoded[37:0] & 38'h299B33366D)`
- `W2 = ^(io_encoded[38:1] & 38'h20F1E1E3C7)`
- `W3 = ^(io_encoded[39:4] & 36'h8E03FC07F)`
- `W4 = ^(io_encoded[40:11] & 30'h20007FFF)`
- `W5 = ^(io_encoded[41:26] & 16'h83FF)`

按上述掩码逐位展开得到列映射：数据位 `i=0..35` 的 `col(i)` 依次为 `3,5,6,7,9..15,17..31,33..42`；Hamming 校验位 `encoded[36..41]` 的列依次为 `1,2,4,8,16,32`；`encoded[42]` 不参与 syndrome（列视为 0，仅进入总奇偶 P）。该展开仅核对生成 RTL 常量，不构成独立码定义确认。

对 `io_valid=1`（推断行为）：

- `P=1`：`io_correctable=1`、`io_uncorrectable=0`；`io_errorMask = map(S)`。
- `P=0 且 S!=0`：`io_correctable=0`、`io_uncorrectable=1`；`io_errorMask=0`。
- `P=0 且 S=0`：`io_correctable=0`、`io_uncorrectable=0`；`io_errorMask=0`。

其中 `map(S)` 在 `S` 等于某个数据位列 `col(i)`（`i=0..35`）时仅第 `i` 位置 1；`S=0`、`S` 为校验位列（1,2,4,8,16,32）或 `S∈43..63` 等不匹配值时输出 0。生成 RTL 的 `io_errorMask` 表达式选择 `hammBadBitOH_T` 的 `[42:33],[31:17],[15:9],[7:5],[3]` 共 36 位，恰好对应 `col(35..26)`、`col(25..11)`、`col(10..4)`、`col(3..1)`、`col(0)`；`io_encoded[35:0] ^ io_encoded[35:0]` 恒为 0（CIRCT 生成产物），不改变上述语义。`io_valid=0` 时 `io_correctable=io_uncorrectable=io_errorMask=0`。

以上三个分支均由 `io_valid` 门控；由于 `io_encoded` 任意 43 位取值都是端口合法输入，`P/S` 分类对所有取值均有定义（含单比特、双比特与多比特模式）。

## 责任边界与合法输入域

本 DUT 只负责组合 ECC 检测与错误掩码生成，不负责：ECC 编码/码字生成、tag 实际纠错（`DCacheEccCorrect` 的 XOR，Scala L43–L61）、way 有效性/一致性门控（`LoadPipe` L212/L220–L223）、驱逐与恢复决策（`LoadPipe` L373–L380）、S2/S3 错误上报策略（`LoadPipe` L451–L453、L605–L610），以及 data SRAM 的 ECC 检测实例（`read_correctable_delayed`/`read_uncorrectable_delayed` 来自其它路径）。以上由上下游或其它实例承接，不能由本 DUT 的 PASS 替代。

上下游交接（来自提供的源码，不构成独立合同）：

- producer：`LoadPipe` L209–L214 为每个 way 例化 `DCacheEccDetect(tagBits, dcacheParameters.tagCode)`，`io.encoded` 接 `s1_enctag_resp(w)`（`s1_tag_resp` 在 L208 取低 `tagBits` 位，但 `encTagBits`/`tagBits` 定义未随输入提供），`io.valid` 由 `EnableTagEcc.B && meta_resp(w).coh.isValid()` 驱动。
- consumer：`LoadPipe` L215–L217 读取 `io.correctable`/`io.uncorrectable` 生成 `s1_tag_correctable`、`s1_tag_uncorrectable`、`s1_tag_errors`，用于命中排除（L220–L223）、`tag_evict`（L373–L380）与 S2/S3 错误上报（L451–L453、L605–L610）；提供的快照未读取 `io.errorMask`。`DCacheEccCorrect`（Scala L43–L61）声明 `tagErrorMask` 输入并做 `tag ^ tagErrorMask`，但该连接不在提供的 LoadPipe 快照中，属于未证明的消费者合同（OBS-ERRORMASK）。
- 单位与身份：`io_encoded` 为单个 way 的 tag 编码字；`io_errorMask` 第 `i` 位对应数据位 `i`（推断）；本 DUT 无地址、事务 ID、way 编号或单位字段。

合法输入域：

- 端口合法域：`io_encoded` 任意 43 位取值均合法；`io_valid` 0/1 均合法。不存在端口层面的非法编码需要排除，也不因端口现状缩小行为要求。
- 功能前态（推断）：由推断的 SECDED 编码器产生的无错码字（P=0,S=0），再异或 0/1/2 位或受控多比特错误向量。单比特错误恒有 P=1 且 S 属于 43 个位置列之一；双比特错误恒有 P=0 且 S!=0（43 个位置列互异）；多比特错误可能产生 P=0,S=0（未检出）或 P=1（误纠），也可能产生 S∈43..63（仅多比特可达）。
- 独立码定义缺失时，编码器方程、列映射与合法错误向量构造均属推断，需独立来源确认；不得把自写编码器/解码器一致当作硬件正确性证明。

## 主要风险

1. 无独立规格/Code 定义（`documents: {}`）：所有要求 `basis: inferred`，`confirmed` 项为 0，存在模型与 RTL 同源错误风险；不得把自写模型一致当作独立正确性证明。
2. 码参数与列映射仅从 RTL 校验掩码反推；若与真实 tagCode 或编码器不一致，合法激励与预期都可能偏离合同。
3. SECDED 固有限制：`P=0,S=0` 的偶多比特错误（如 4 位）与无错不可区分；`P=1` 的奇多比特错误可能被误报为 correctable。需按算法边界分类，不能误判为独立确认的 DUT 缺陷。
4. 校验位/总校验位单错时 `correctable=1` 且 `errorMask=0`；必须核对不会误置任何数据位。
5. `errorMask` 位序映射（36 位 one-hot）必须逐位验证，不能只检查非零。
6. `valid=0` 时若未清零 errorMask/correctable/uncorrectable 属于可观察错误。
7. 原生仿真为 2 态，不覆盖 X/Z 传播语义；需在残余中说明。
8. 消费者接线缺口：提供的 `LoadPipe.scala` 未接 `errorMask`，`DCacheEccCorrect.tagErrorMask` 的实际来源与位序未证明（OBS-ERRORMASK），只能验证本层 36 位掩码对推断列映射的符合性。
9. 输出不能区分校验位/总校验位错误的具体位置（OBS-PARITY-POS）；若上层诊断需要该位置，当前端口不足，需独立消费者合同或导出需求。
10. syndrome `43..63` 仅能由多比特错误产生，生成 RTL 将其映射为 `errorMask=0` 且 `correctable=1`（OBS-SYNDROME-RANGE），应按误纠边界记录，不能当作正确纠错。

## 检查点设计与完成义务

所有检查点在 `io_encoded`/`io_valid` 驱动稳定后的同一组合评估中同时采样 `io_errorMask`、`io_correctable`、`io_uncorrectable`（无时钟沿相位）；每个采样记录原始输入与三输出，避免只比较标志而漏掉掩码逐位。

| 检查点 | 完成义务 |
|---|---|
| C-VALID-GATE | valid=0 下覆盖无错/单错/双错/多比特代表输入，三输出恒 0 |
| C-COMB-STATELESS | 同一输入重复求值结果一致，输入序列切换后无跨拍残留 |
| C-NOERR | 覆盖独立编码器生成的无错码字，三输出为 0 |
| C-SBE-DATA | 遍历 i=0..35 全部数据位，errorMask 精确 one-hot |
| C-SBE-PARITY | 遍历 encoded[36..41] 全部 6 个校验位，errorMask=0 |
| C-SBE-OVERALL | 覆盖 encoded[42] 单错，errorMask=0 |
| C-DBE | 覆盖全部 903 个两比特组合（43 选 2），或按明确边界给出代表样本并记录未覆盖范围 |
| C-UNDETECTED | 覆盖受控 P=0、S=0 多比特向量并标注为未检出边界 |
| C-MISCORRECT | 覆盖 P=1 多比特且 S 为数据列、校验位列、0 与 43..63 的代表，标注误纠边界 |
| C-MASK-MAP | 联合上述样本逐位验证 map(S) 与清零规则 |

独立比较规则：以候选 SECDED 码定义（P、S 与列映射）建模，不读取 DUT 内部信号，不照抄 RTL 表达式。由于文档来源为 derive（confirmed=0），该模型同属 inferred，比较通过仅证明对推断码定义的符合性；缺少外部 tagCode/Code 定义时不得宣称独立正确性。未决项（OBS-ERRORMASK 消费者接线、OBS-PARITY-POS、OBS-SYNDROME-RANGE）保留在观察表并在验证规格中安排范围处置。

## 覆盖目标

- 功能覆盖：按 `guide_doc/ut_coverage.md` 默认目标 100% 覆盖声明组与交叉，至少覆盖 valid 门控、无错码字、全部 36 个数据位单错（含 one-hot 位序）、6 个 Hamming 校验位单错、总校验位单错、代表性双错、以及受控多比特误判/未检出边界。
- 原生覆盖：`runtime_options.ut_line_coverage=true`，`ut_native_coverage_thresholds=default`（行/分支/翻转各 90%）；所有零点须在 line_coverage 阶段按实际 selector 复核并给出 `gap`/`justified`/`optional` 独立依据，不得删除 bin、降低 goal 或缩小交叉取得绿色。
- 本阶段只完成功能理解与规格，不代表任何场景已执行或通过。

## 退出约定（硬件通过 vs 报告交付）

- 本任务为 full configured scope 的 Toffee UT 验证；交付物是验证报告与证据，不是硬件签核。
- 要求硬件通过（PASS）的条件：真实 native DUT 由提供 RTL 构建；全部声明 active 场景在真实 DUT 上执行并以独立预期比较通过；功能覆盖达到目标；原生行/分支/翻转覆盖达到默认阈值或有独立依据的零点处置；无未分类失败与必验缺口。若出现真实 RTL 失败，保留 FAIL 并归档 `docs/bugs/open`（`rtl` 类须有 confirmed 要求与同 run 波形根因证据），此时整体结论为 FAIL，不得宣称硬件通过。
- 允许披露未完成范围的报告交付：仅当外部条件缺失（如本轮缺少独立规格/Code 定义，或需负责人确认）导致无法关闭必验范围时，可交付如实披露的验证报告，明确列出 `inferred`/`open` 项、未执行/不可观察范围、覆盖缺口、责任承接方、关闭条件和 `next_action`，结论标记为 INCOMPLETE/UNCERTAIN；不得把披露残余当作豁免、删除断言或降低门槛，也不得宣称 PASS 或硬件通过。
- 本轮 `document_mode=derive` 且无独立文档：即使 RTL 行为一致性测试全部通过，也只能证明对推断码定义的符合性；转为 `confirmed` 需用户提供独立本地规格/Code 源码并重启确认。

## 来源复核

- 核对范围：`results/input_inventory.json`、RTL 三文件（`DCacheEccDetect_160.sv`、`DCacheEcc.scala`、`LoadPipe.scala`）与 TODO 草稿；逐条核对 behavior_groups、10 条 requirements 与 10 个 checkpoints 的表达是否一致。
- 归属核对：4 个 behavior_groups 覆盖全部 10 条 requirements，无未归类项；“纠错与消费”明确列为上层/其它实例承接，不进入本 DUT 证据范围。
- 追溯核对：每个 requirement 均有唯一对应 checkpoint，每个 checkpoint 的 stimulus/observation/comparison 与关联 requirement 的 precondition/observation/明确结果一致；C-MASK-MAP 与 REQ-MASK-MAP 均覆盖 36 位逐位 one-hot 与清零规则。
- 实际修正：将 C-DBE 完成义务中两比特组合数由 666 更正为 43 选 2 = 903；补齐检查点的同拍采样相位、独立比较规则与完成义务说明。
- 未确认项：`document_mode=derive`、`documents={}`，`confirmed=0`；所有 requirements 保持 `basis: inferred` 并附 `next_action`。OBS-ERRORMASK、OBS-PARITY-POS、OBS-SYNDROME-RANGE 及多比特误纠/未检出边界保留未决，需独立 tagCode/Code 定义或设计负责人确认。
- 逐行映射：本轮无已盘点原始输入文档，不补造 line map；仅在后续取得 `.md`/`.txt`/`.rst` 独立规格后重新盘点并执行逐行映射。

```yaml
kind: design
dut: DCacheEccDetect_160
behavior_groups:
  - id: G-VALID-GATE
    behavior: io_valid 为 0 时三个输出均为 0；io_valid 为 1 时输出由 encoded 的解码结果决定
    source: DCacheEccDetect_160/DCacheEccDetect_160.sv#L34-L45
    responsibility: 本层 DCacheEccDetect_160 的组合输出门控；valid 的上游生成条件由 LoadPipe 承接
    requirements: [REQ-VALID-GATE]
  - id: G-COMB-STATELESS
    behavior: 无时钟/复位/状态，三个输出是当前输入的同拍组合函数，不产生副作用
    source: DCacheEccDetect_160/DCacheEccDetect_160.sv#L2-L46
    responsibility: 本层 DCacheEccDetect_160 的组合接口；跨拍时序与状态语义不适用
    requirements: [REQ-COMB-STATELESS]
  - id: G-SECDED-CLASS
    behavior: 按总奇偶 P 与 syndrome S 将 encoded 分类为无错、可纠正、不可纠正或未检出/误纠边界
    source: DCacheEccDetect_160/DCacheEccDetect_160.sv#L10-L45
    responsibility: 本层 DCacheEccDetect_160 的组合 SECDED 分类；编码与纠错动作由上游和其他实例承接
    requirements: [REQ-NOERR, REQ-SBE-DATA, REQ-SBE-PARITY, REQ-SBE-OVERALL, REQ-DBE, REQ-UNDETECTED, REQ-MISCORRECT]
  - id: G-MASK-MAP
    behavior: correctable 时按 syndrome 输出 36 位数据位 one-hot 错误掩码，其余情况掩码为 0
    source: DCacheEccDetect_160/DCacheEccDetect_160.sv#L16-L43
    responsibility: 本层 DCacheEccDetect_160 的掩码生成；掩码到 tag 位序的消费者对应关系由上层确认（OBS-ERRORMASK）
    requirements: [REQ-MASK-MAP]
requirements:
  - id: REQ-VALID-GATE
    statement: io_valid 为 0 时 io_correctable、io_uncorrectable、io_errorMask 必须全部为 0，不随 io_encoded 变化，且不产生任何状态或其它输出副作用
    precondition: io_valid 驱动为 0，io_encoded 取任意 43 位值（含无错码字、单错、双错与任意多比特向量）
    observation: 组合输出 io_errorMask、io_correctable、io_uncorrectable
    timing: 输入稳定后同拍组合观察
    source: DCacheEccDetect_160/DCacheEccDetect_160.sv#L34-L45; DCacheEccDetect_160/DCacheEcc.scala#L37-L40
    basis: inferred
    next_action: 提供独立 tagCode/Code 定义或设计负责人确认后复核并转为 confirmed
  - id: REQ-COMB-STATELESS
    statement: 本 DUT 无时钟、复位、握手或内部状态；三个输出仅为当前 io_encoded/io_valid 的组合函数，相同输入重复求值结果一致且无副作用
    precondition: 任意合法输入组合，输入保持稳定后观察
    observation: io_errorMask、io_correctable、io_uncorrectable 随输入变化且无跨拍记忆
    timing: 输入稳定后同拍组合观察；无时钟沿、复位沿或握手沿义务
    source: DCacheEccDetect_160/DCacheEccDetect_160.sv#L2-L46; DCacheEccDetect_160/DCacheEcc.scala#L27-L41
    basis: inferred
    next_action: 由设计负责人确认模块无隐藏时序/状态语义；提供独立接口合同后转为 confirmed
  - id: REQ-NOERR
    statement: io_valid 为 1 且 encoded 满足 P=0、S=0 时，correctable=0、uncorrectable=0、errorMask=0，不产生任何副作用
    precondition: io_valid=1，encoded 为推断 SECDED 编码器生成的无错 43 位码字（P=0 且 S=0）
    observation: io_errorMask、io_correctable、io_uncorrectable
    timing: 输入稳定后同拍组合观察
    source: DCacheEccDetect_160/DCacheEccDetect_160.sv#L25-L45; DCacheEccDetect_160/DCacheEcc.scala#L36-L40
    basis: inferred
    next_action: 提供独立 tagCode/Code 定义或设计负责人确认后复核并转为 confirmed
  - id: REQ-SBE-DATA
    statement: io_valid 为 1 且数据位 i 单错（P=1 且 S=col(i)，i=0..35）时，correctable=1、uncorrectable=0、errorMask=1<<i，且掩码不得置位其它数据位
    precondition: io_valid=1，无错码字异或单个数据位 io_encoded[i]（i=0..35）
    observation: io_errorMask 逐位、io_correctable、io_uncorrectable
    timing: 输入稳定后同拍组合观察
    source: DCacheEccDetect_160/DCacheEccDetect_160.sv#L10-L43; DCacheEccDetect_160/DCacheEcc.scala#L36-L40
    basis: inferred
    next_action: 提供独立 tagCode/Code 定义或设计负责人确认后复核并转为 confirmed
  - id: REQ-SBE-PARITY
    statement: io_valid 为 1 且 Hamming 校验位单错（P=1 且 S 为 1/2/4/8/16/32 之一）时，correctable=1、uncorrectable=0、errorMask=0，不得误置任何数据位
    precondition: io_valid=1，无错码字异或单个 io_encoded[36..41] 位
    observation: io_errorMask、io_correctable、io_uncorrectable
    timing: 输入稳定后同拍组合观察
    source: DCacheEccDetect_160/DCacheEccDetect_160.sv#L10-L43; DCacheEccDetect_160/DCacheEcc.scala#L36-L40
    basis: inferred
    next_action: 提供独立 tagCode/Code 定义或设计负责人确认后复核并转为 confirmed
  - id: REQ-SBE-OVERALL
    statement: io_valid 为 1 且总校验位 encoded[42] 单错（P=1 且 S=0）时，correctable=1、uncorrectable=0、errorMask=0
    precondition: io_valid=1，无错码字异或 io_encoded[42]
    observation: io_errorMask、io_correctable、io_uncorrectable
    timing: 输入稳定后同拍组合观察
    source: DCacheEccDetect_160/DCacheEccDetect_160.sv#L25-L45; DCacheEccDetect_160/DCacheEcc.scala#L36-L40
    basis: inferred
    next_action: 提供独立 tagCode/Code 定义或设计负责人确认后复核并转为 confirmed
  - id: REQ-DBE
    statement: io_valid 为 1 且任意两个不同位同时出错（P=0 且 S!=0）时，correctable=0、uncorrectable=1、errorMask=0
    precondition: io_valid=1，无错码字异或任意两个不同位置位（43 个位置列互异，故双错 S 恒非零）
    observation: io_errorMask、io_correctable、io_uncorrectable
    timing: 输入稳定后同拍组合观察
    source: DCacheEccDetect_160/DCacheEccDetect_160.sv#L10-L45; DCacheEccDetect_160/DCacheEcc.scala#L36-L40
    basis: inferred
    next_action: 提供独立 tagCode/Code 定义或设计负责人确认后复核并转为 confirmed
  - id: REQ-UNDETECTED
    statement: io_valid 为 1 且出现 P=0、S=0 的偶多比特错误时，correctable=0、uncorrectable=0、errorMask=0，与无错不可区分，作为 SECDED 未检出边界记录而非独立纠错要求
    precondition: io_valid=1，无错码字异或受控多比特错误向量且满足 P=0、S=0（如 4 位列异或为 0）
    observation: io_errorMask、io_correctable、io_uncorrectable
    timing: 输入稳定后同拍组合观察
    source: DCacheEccDetect_160/DCacheEccDetect_160.sv#L25-L45; DCacheEccDetect_160/DCacheEcc.scala#L36-L40
    basis: inferred
    next_action: 提供独立 tagCode/Code 定义确认多比特边界，再复核并转为 confirmed
  - id: REQ-MISCORRECT
    statement: io_valid 为 1 且 encoded 满足 P=1（含奇多比特错误与任意 43 位输入）时，correctable=1、uncorrectable=0、errorMask=map(S)；S 匹配数据列 col(i) 时仅第 i 位为 1，S=0、校验位列或 S∈43..63 时 errorMask=0；属 SECDED 误纠边界，不作为独立纠错通过依据
    precondition: io_valid=1，无错码字异或受控多比特错误向量（P=1），覆盖 S 为数据列、校验位列、0 与 43..63 的情形
    observation: io_errorMask、io_correctable、io_uncorrectable
    timing: 输入稳定后同拍组合观察
    source: DCacheEccDetect_160/DCacheEccDetect_160.sv#L16-L45; DCacheEccDetect_160/DCacheEcc.scala#L36-L40
    basis: inferred
    next_action: 提供独立 tagCode/Code 定义确认误纠边界，再复核并转为 confirmed
  - id: REQ-MASK-MAP
    statement: io_errorMask 仅在 correctable=1 且 syndrome S 等于数据位列 col(i)（i=0..35）时第 i 位为 1；S=0、校验位列（1/2/4/8/16/32）、S∈43..63 及非 correctable 情况输出 0，不得置位任何其它位
    precondition: io_valid=1，encoded 覆盖全部数据位单错、校验位单错、总校验位单错、双错与受控多比特 syndrome（含 S=0..63）
    observation: 36 位 io_errorMask 逐位与 io_correctable、io_uncorrectable 联合观察
    timing: 输入稳定后同拍组合观察
    source: DCacheEccDetect_160/DCacheEccDetect_160.sv#L16-L43; DCacheEccDetect_160/DCacheEcc.scala#L36-L40
    basis: inferred
    next_action: 提供独立 tagCode/Code 定义或设计负责人确认后复核并转为 confirmed
checkpoints:
  - id: C-VALID-GATE
    requirement: REQ-VALID-GATE
    stimulus: 固定多种 encoded（无错、单错、双错、任意多比特）并将 io_valid 置 0
    observation: 同拍观察 io_errorMask、io_correctable、io_uncorrectable
    comparison: 与独立模型的门控预期比较，三输出必须全 0
  - id: C-COMB-STATELESS
    requirement: REQ-COMB-STATELESS
    stimulus: 对同一输入重复驱动并穿插不同输入序列，观察输出是否只依赖当前输入
    observation: 同拍观察三个输出及端口清单无 clk/rst/握手
    comparison: 与独立组合模型比较；重复输入结果一致，无跨拍状态残留
  - id: C-NOERR
    requirement: REQ-NOERR
    stimulus: io_valid=1，注入独立编码器生成的无错 43 位码字
    observation: 同拍观察三个输出
    comparison: 与独立模型比较，期望 correctable=0、uncorrectable=0、errorMask=0
  - id: C-SBE-DATA
    requirement: REQ-SBE-DATA
    stimulus: io_valid=1，对每个数据位 i（i=0..35）分别注入单比特错误
    observation: 同拍观察三个输出及 errorMask 各位
    comparison: 与独立模型比较，期望 correctable=1、uncorrectable=0、errorMask 仅第 i 位为 1
  - id: C-SBE-PARITY
    requirement: REQ-SBE-PARITY
    stimulus: io_valid=1，对 6 个 Hamming 校验位分别注入单比特错误
    observation: 同拍观察三个输出
    comparison: 与独立模型比较，期望 correctable=1、uncorrectable=0、errorMask=0
  - id: C-SBE-OVERALL
    requirement: REQ-SBE-OVERALL
    stimulus: io_valid=1，对总校验位 encoded[42] 注入单比特错误
    observation: 同拍观察三个输出
    comparison: 与独立模型比较，期望 correctable=1、uncorrectable=0、errorMask=0
  - id: C-DBE
    requirement: REQ-DBE
    stimulus: io_valid=1，注入代表性及全组合两比特错误（43 选 2）
    observation: 同拍观察三个输出
    comparison: 与独立模型比较，期望 correctable=0、uncorrectable=1、errorMask=0
  - id: C-UNDETECTED
    requirement: REQ-UNDETECTED
    stimulus: io_valid=1，注入受控的 P=0、S=0 多比特错误向量
    observation: 同拍观察三个输出
    comparison: 与独立 SECDED 模型比较并记录未检出边界，不作为独立纠错通过依据
  - id: C-MISCORRECT
    requirement: REQ-MISCORRECT
    stimulus: io_valid=1，注入受控的 P=1 多比特错误向量，覆盖 S 为数据列、校验位列、0 与 43..63
    observation: 同拍观察三个输出及 errorMask 各位
    comparison: 与独立 SECDED 模型比较并记录误纠边界，不作为独立纠错通过依据
  - id: C-MASK-MAP
    requirement: REQ-MASK-MAP
    stimulus: io_valid=1，覆盖全部数据位单错、校验位单错、总校验位单错、双错与代表性多比特 syndrome
    observation: 同拍观察 36 位 errorMask 与 correctable/uncorrectable
    comparison: 与独立列映射模型逐位比较 one-hot 位置与清零规则
```
