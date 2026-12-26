
# DCacheEccDetect_160 静态候选审查

## 范围与来源

本审查对照 `ut_project/docs/spec/design/DCacheEccDetect_160.md` 逐文件阅读本轮盘点的三份真实 RTL（`ut_project/results/input_inventory.json` 的 `rtl_paths`）：`DCacheEccDetect_160/DCacheEccDetect_160.sv`、`DCacheEccDetect_160/DCacheEcc.scala`、`DCacheEccDetect_160/LoadPipe.scala`。本轮 `UTProject(action="inspect")` 确认 `document_mode=derive`、`documents={}`，设计规格全部 10 条要求均为 `basis: inferred`；因此本审查的静态分析只做控制、状态、位宽和时序核对，不把 RTL 源码或生成产物当作独立正确性证明；动态复核只引用已有签名全量的真实 run/nodeid 原件，不把符合性测试写成独立确认。

审查关注：组合/时序结构、端口与内部宽度、syndrome 与掩码位序、valid 门控、无状态性、上下游 producer/consumer 接线与未证明义务。

## 逐源静态分析

### DCacheEccDetect_160/DCacheEccDetect_160.sv

- L2-L8 端口：`input [42:0] io_encoded`、`input io_valid`、`output [35:0] io_errorMask`、`output io_correctable`、`output io_uncorrectable`；无 clk/rst/ready 端口，全部为组合 `assign`，L1 注明由 CIRCT firtool-1.162.0-param 生成。
- L10-L15 syndrome 线 `_syndromeUInt_WIRE_0..5`：按各切片 LSB 对齐展开掩码常量后，42 个编码位置得到 42 个互异非零列；数据位 0..35 的列为 3,5,6,7,9..15,17..31,33..42，编码位 36..41 的列为 1,2,4,8,16,32，编码位 42 的列为 0（仅进入总奇偶）。该展开与设计规格候选列映射逐位一致。
- L16-L24：`_hammBadBitOH_T = 64'h1 << {58'h0, W5..W0}`，S 低到高为 W0..W5，任意 S（0..63）得到 one-hot 位 `oh[s] = (S == s)`。
- L25：`uncorrectable_1 = ^io_encoded`，即 43 位总奇偶 P（含 encoded[42]）。
- L26-L33：`uncorrectable_2 = ~P & (W5|...|W0)`，即 `~P & (S != 0)`，对应双错（或偶多比特）不可纠正。
- L34/L44：`io_correctable_0 = io_valid & P & ~uncorrectable_2`；因 `uncorrectable_2` 已含 `~P`，该式等价于 `io_valid & P`，与设计规格推断的 correctable=valid&P 一致。
- L35-L43：`io_errorMask` 在 `io_correctable_0` 时取 `io_encoded[35:0] ^ io_encoded[35:0] ^ {oh[42:33], oh[31:17], oh[15:9], oh[7:5], oh[3]}`，否则 36'h0。其中自异或项恒为 0（候选 S-SELF-XOR-MASK，已排除）；36 位拼接逐位映射到数据位 0..35：位 0=oh[3]、位 1..3=oh[5..7]、位 4..10=oh[9..15]、位 11..25=oh[17..31]、位 26..35=oh[33..42]，跳过校验列 1/2/4/8/16/32，与 col(i) 一一对应。
- L45：`io_uncorrectable = io_valid & uncorrectable_2`，即 `io_valid & ~P & (S != 0)`。
- 边界行为：S∈43..63 时 `oh[63:43]` 未被选取，`io_errorMask=0` 而 `io_correctable=1`；该区间只能由多比特错误产生，属设计规格 OBS-SYNDROME-RANGE 与 REQ-MISCORRECT 的误纠边界（候选 S-SYNDROME-RANGE）。
- 控制/状态/时序：无 always_ff、无寄存器、无 latch、无内部状态或跨拍记忆；输出仅由当前 io_encoded/io_valid 决定；三个输出位宽与设计规格端口一致。位宽没有隐藏裁剪：64 位 one-hot 到 36 位掩码的选择是显式的列压缩。
- 结论：模块级组合方程与设计规格推断行为一致，未发现可确认的模块内 RTL 缺陷；已排除自异或候选，保留参数/独立合同相关的上层候选。

### DCacheEccDetect_160/DCacheEcc.scala

- L21-L25 `DCacheEccResult(dataBits)`：`errorMask` 宽 dataBits、`correctable`、`uncorrectable`，与生成端口语义一致。
- L27-L41 `DCacheEccDetect(dataBits, code)`：`io.encoded` 宽 `code.width(dataBits)`，`io.errorMask` 宽 `dataBits`；L36 `decoded = code.decode(io.encoded)`；L37 `io.correctable := io.valid && decoded.correctable && !decoded.uncorrectable`；L38 `io.uncorrectable := io.valid && decoded.uncorrectable`；L39 `errorMask = decoded.uncorrected ^ decoded.corrected`；L40 `Mux(io.correctable, errorMask, 0.U(dataBits.W))`。
- 宽度关系：`errorMask` 表达式内部宽为 `code.width(dataBits)`（推断 43），赋给 dataBits（36）输出时取低位数据位；生成 RTL 的列压缩选择证明低位 36 位对应数据位 0..35。`utility.Code` 定义未随输入提供，`decoded` 各字段语义（correctable/uncorrectable/uncorrected/corrected）不能独立确认，属 `inferred` 来源缺口而非模块内候选缺陷。
- L43-L61 `DCacheEccCorrect`：声明 `tagErrorMask`（tagBits）输入 L46、`RegEnable` 注册 L55-L56、`correctedTag(i) := tag(i) ^ tagErrorMask(i)` L60；显示 errorMask 的预期消费者合同。DCacheEccCorrect 的寄存器与纠错动作不属本 DUT 范围。
- 状态与上下游：`DCacheEccDetect` 本身无状态；本文件只提示意图与消费者，不构成独立 oracle。

### DCacheEccDetect_160/LoadPipe.scala

- L205 `s1_enctag_resp = io.tag_resp`；L208 `s1_tag_resp = s1_enctag_resp.map(encTag => encTag(tagBits-1, 0))`。
- L209-L214：每 way 例化 `new DCacheEccDetect(tagBits, dcacheParameters.tagCode)`；L211 `decoder.io.encoded := s1_enctag_resp(w)`；L212 `decoder.io.valid := EnableTagEcc.B && meta_resp(w).coh.isValid()`。producer/valid 门控存在，但 `encTagBits`、`tagBits` 与 `tagCode.width(tagBits)` 的实际定义未在输入提供（候选 S-ENCTAG-WIDTH）。
- L215-L217：仅消费 `io.correctable` 与 `io.uncorrectable`，形成 `s1_tag_correctable`、`s1_tag_uncorrectable`、`s1_tag_errors = correctable | uncorrectable`；本快照未连接 `io.errorMask`（候选 S-ERRORMASK-UNWIRED，上层承接）。
- L220-L223、L251-L252：tag 匹配排除 `s1_tag_errors` 的 way；L373-L380：`tag_evict.valid` 需 `s2_tag_correctable.orR && !s2_tag_uncorrectable.orR`，`way_en = PriorityEncoderOH(s2_tag_correctable)`；L451-L453：`if (EnableTagEcc)` 下 `s2_tag_error := s2_valid && s2_tag_errors.orR`；L584-L610：`s3_tag_correctable/uncorrectable` 进入 `s3_uec`、`s3_ce`、`s3_data_ce_permission` 与 `s3_clean_data_uec_permission`。
- 控制/时序：LoadPipe 的 s1/s2/s3 寄存器和流水线时序不属于 `DCacheEccDetect_160` 组合模块；本审查只核对实例端口接线、valid 生成与消费者使用。`errorMask` 未接线与 `encTagBits` 宽度均缺少完整上层配置，不能据此宣称已确认 RTL 缺陷。

## 候选动态复核与后续实验

当前动态原件为已验签全量 `results/20261225T112847Z-4b219c35`（31 PASS / 0 FAIL / 0 ERROR / 0 UNCERTAIN，full_selection=true）。逐项复核如下：

- `S-SELF-XOR-MASK`（`DCacheEccDetect_160.sv#L37`）：按布尔恒等式 x^x=0 与逐位列压缩展开静态排除；动态复核中 `tests/test_api.py::test_api_single_bit_data_errors_report_one_hot_mask` 与 `tests/test_api.py::test_api_mask_map_and_clearing_rules_over_all_data_bits` 均 PASS（36 个数据位逐位 one-hot 且并集为 2^36-1，校验位单错掩码为 0），未出现掩码被抵消，判定 `ruled-out`。
- `S-ERRORMASK-UNWIRED`（`LoadPipe.scala#L215`）：快照仅消费 correctable/uncorrectable，未连接 errorMask，而 `DCacheEccCorrect.tagErrorMask` 在 DCacheEcc.scala L46/L60 声明并使用；承接方为上层/设计负责人（设计规格 OBS-ERRORMASK），状态 `out-of-domain`。动态全量只能验证本层端口掩码映射（上述 mask_map nodeid PASS），不能观察 LoadPipe/DCacheEccCorrect 上层接线，缺完整 dcache 顶层接线与独立消费者合同。
- `S-ENCTAG-WIDTH`（`LoadPipe.scala#L211`）：SV L3 的 43 位 `io_encoded` 直接接 `s1_enctag_resp(w)`，但 `encTagBits`、`tagBits`、`dcacheParameters.tagCode`、`utility.Code` 定义缺失；状态保持 `unconfirmed`。已有动态原件仅证明本层 43 位端口在推断列映射下与候选模型一致（`test_api_mask_map_and_clearing_rules_over_all_data_bits` PASS），无法确认 `encTagBits == tagCode.width(tagBits) == 43`。下一实验：取得参数/Code 定义或生成网表位宽后，按真实宽度驱动合法码字核对位宽/位序；若不等宽则按实际宽度重新界定接口并记录。
- `S-SYNDROME-RANGE`（`DCacheEccDetect_160.sv#L42`）：S∈43..63 时掩码位被丢弃且 correctable=1；状态 `out-of-domain`。动态全量中 `tests/test_api.py::test_api_odd_multibit_miscorrection_boundaries`（`syndrome_out_of_range`，S=43）与 `tests/test_api.py::test_api_mask_map_and_clearing_rules_over_all_data_bits`（`mask_syndrome_high`）均 PASS，确认实测行为为 correctable=1、errorMask=0，符合推断 REQ-MISCORRECT 的误纠边界；是否构成缺陷及上层消费策略需设计负责人提供独立 SECDED/Code 合同确认，本层仅作受控误纠边界观测，不作为独立纠错通过。

本轮未新增仿真或新造动态实验：可区分候选的 DUT 层行为均已有当前签名全量的真实 nodeid 原件；无 `rtl` 候选，因此没有 WaveInfo 根因窗口，也未把任何静态推断写成动态确认。

## 未证明范围与残余

- 本轮 `documents={}`、`document_mode=derive`，全部 10 条要求 `basis: inferred`（`confirmed=0`）；缺少独立 tagCode/`utility.Code` 定义、接口合同与上层接线，任何后续一致结果只证明对推断码定义的符合性。
- `OBS-ERRORMASK`（消费者接线/位序）、`OBS-PARITY-POS`（校验位错误位置未导出）、`OBS-SYNDROME-RANGE`（S 43..63 误纠边界）按设计规格由上层或设计负责人承接；本层端口不能确认其端到端行为。
- 原生仿真为 2 态，X/Z 传播不在本审查与后续 2 态仿真范围。

## 结构化静态审阅

```yaml
kind: static_review
dut: DCacheEccDetect_160
sources:
  - path: DCacheEccDetect_160/DCacheEccDetect_160.sv
    review: >-
      逐行核对 L2-L45 组合方程：无时钟/复位/寄存器；syndrome 掩码按切片 LSB 展开得到数据位
      0..35 列 3,5,6,7,9..15,17..31,33..42、校验位 36..41 列 1,2,4,8,16,32、位 42 列 0，
      与设计规格推断列映射逐位一致；oh[42:33]/[31:17]/[15:9]/[7:5]/[3] 拼接恰好映射数据位
      0..35 且跳过校验列；L37 自异或恒 0（S-SELF-XOR-MASK 已排除）；S 43..63 掩码为 0 且
      correctable=1 属 OBS-SYNDROME-RANGE 边界。模块内未发现可确认缺陷。
  - path: DCacheEccDetect_160/DCacheEcc.scala
    review: >-
      核对 L21-L41 意图与位宽：DCacheEccResult errorMask=dataBits；DCacheEccDetect 用
      code.decode 结果计算 correctable/uncorrectable 与 uncorrected^corrected 掩码，再按
      valid 门控并截为 dataBits 输出；L43-L61 DCacheEccCorrect 声明并 XOR 使用 tagErrorMask
      （L46/L56/L60），说明预期消费者合同。utility.Code 定义缺失，decoded 字段语义不能独立
      确认，保持 inferred 来源缺口；模块本身无状态。
  - path: DCacheEccDetect_160/LoadPipe.scala
    review: >-
      核对 L205-L217 实例接线：io.encoded := s1_enctag_resp(w)（L211）、io.valid :=
      EnableTagEcc.B && meta_resp(w).coh.isValid()（L212），消费者仅读取 correctable/uncorrectable
      生成 s1_tag_errors（L215-L217），未连接 errorMask（上层承接）；后续 L220-L223/L251-L252
      命中排除、L373-L380 tag_evict、L451-L453 s2_tag_error、L584-L610 s3_uec/s3_ce 使用一致。
      encTagBits/tagBits/tagCode.width 关系未提供，存在宽度待确认候选。LoadPipe 流水线时序
      不属本 DUT 组合模块范围。
candidates:
- id: S-SELF-XOR-MASK
  source: DCacheEccDetect_160/DCacheEccDetect_160.sv
  line: 37
  hypothesis: io_errorMask 表达式中的 io_encoded[35:0] ^ io_encoded[35:0] 可能表明纠正数据项被裁剪或掩码被异或抵消，从而在可纠正单错时输出错误掩码。
  status: ruled-out
  evidence: 布尔恒等式 x^x=0 与逐位列压缩展开静态排除（剩余 36 位拼接逐位对应数据位列 col(i) 且跳过校验列）。实际动态反证：当前签名全量 results/20261225T112847Z-4b219c35 的 tests/test_api.py::test_api_single_bit_data_errors_report_one_hot_mask
    与 tests/test_api.py::test_api_mask_map_and_clearing_rules_over_all_data_bits 均 PASS，36 个数据位逐位 one-hot 且并集为 2^36-1、校验位单错掩码为
    0，未出现掩码抵消。
- id: S-ERRORMASK-UNWIRED
  source: DCacheEccDetect_160/LoadPipe.scala
  line: 215
  hypothesis: 提供的 LoadPipe 快照只消费 dcache ECC 检测器的 io.correctable/io.uncorrectable，未连接 io.errorMask；若期望其驱动 DCacheEccCorrect.tagErrorMask，可能上层接线缺位，导致
    tag 纠错未使用本层掩码。
  status: out-of-domain
  evidence: LoadPipe L209-L214 例化、L215-L217 只取 correctable/uncorrectable；DCacheEcc.scala L46/L56/L60 的 DCacheEccCorrect 声明并使用
    tagErrorMask，但三份来源中无 errorMask 到 tagErrorMask 的赋值。当前全量 results/20261225T112847Z-4b219c35 的 tests/test_api.py::test_api_mask_map_and_clearing_rules_over_all_data_bits
    PASS 仅证明本层端口 36 位掩码映射，无法观察上层接线。承接范围为上层 dcache/LoadPipe 集成（设计规格 OBS-ERRORMASK、验证规格 S-OBS-ERRORMASK），缺完整顶层接线与独立消费者合同。
  next_action: 由上层/设计负责人提供完整 dcache 顶层和 LoadPipe 接线或上层 tag 纠错观察，确认 errorMask 的实际消费者与位序；本层保持 out-of-domain。
- id: S-ENCTAG-WIDTH
  source: DCacheEccDetect_160/LoadPipe.scala
  line: 211
  hypothesis: DUT io_encoded 端口宽 43（SV L3），LoadPipe L211 直接接 s1_enctag_resp(w)；若 encTagBits 与 tagCode.width(tagBits)=43 不等，Elaboration
    可能截断或零扩展编码字，使送入检测器的位宽/位序偏离预期。
  status: unconfirmed
  evidence: 已核对 SV L3 为 43 位、LoadPipe L208-L212 接线与 valid 生成；当前全量 results/20261225T112847Z-4b219c35 的 tests/test_api.py::test_api_mask_map_and_clearing_rules_over_all_data_bits
    PASS 只证明本层 43 位端口在推断列映射下行为一致。仍缺 utility.Code、tagBits、encTagBits 与 dcacheParameters.tagCode 定义，无法确认 tagCode.width(tagBits)==43
    及 encTagBits 与 tagBits 的关系；未做上游位宽/位序观察。
  next_action: 取得参数与 utility.Code 定义或生成网表位宽，确认编码字宽度及数据位序一致后，以真实宽度驱动合法编码字做位宽/位序对照；若不等宽则按实际宽度重新界定接口并记录；在此之前保持 unconfirmed。
- id: S-SYNDROME-RANGE
  source: DCacheEccDetect_160/DCacheEccDetect_160.sv
  line: 42
  hypothesis: 当 syndrome S 属于 43..63（仅多比特错误可达）时 oh[63:43] 被丢弃，出现 correctable=1、errorMask=0；若消费者把 correctable=1 当作已定位的数据位单错，可能对空掩码执行纠错或驱逐，属误纠边界。
  status: out-of-domain
  evidence: SV L16-L24 生成 64 位 one-hot，L38-L42 仅取数据列 36 位；L34/L44 在 P=1 时置 correctable=1。当前全量 results/20261225T112847Z-4b219c35
    的 tests/test_api.py::test_api_odd_multibit_miscorrection_boundaries（syndrome_out_of_range，S=43）与 tests/test_api.py::test_api_mask_map_and_clearing_rules_over_all_data_bits（mask_syndrome_high）均
    PASS，确认实测 correctable=1、errorMask=0，符合设计规格 REQ-MISCORRECT 的误纠边界定义；设计规格 OBS-SYNDROME-RANGE 给出承接范围。缺独立 SECDED/Code 合同与上层消费者策略，无法在本层确认是否构成缺陷。
  next_action: 由设计负责人提供独立 SECDED/Code 定义确认多比特误纠边界和上层消费策略；本层继续以受控 P=1 多比特向量记录为误纠边界，不作为独立纠错通过依据。
```
