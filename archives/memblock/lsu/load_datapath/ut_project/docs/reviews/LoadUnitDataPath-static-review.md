
# LoadUnitDataPath 静态候选审查

## 范围与来源

本轮在阶段 16（static_bug_validation）复核既有静态候选。依据 `UTProject(action="inspect")` 的盘点结果，逐文件审阅两份已登记 RTL 来源：`LoadUnitDataPath/LoadUnitDataPath.sv`（716 行，SHA-256 `cf1a96805b4f961f16064d1d80f4514aef80fd08d8f9441d2bc4fda90d52e9d7`）和 `LoadUnitDataPath/NewLoadUnit.scala`（2405 行，SHA-256 `02e6616754d9c8a414fcb56357c8f9d77e2ffa3f9f9432a2af38c4fae5e1bf05`）。对照文档为 `ut_project/docs/spec/design/LoadUnitDataPath.md` 与 `ut_project/docs/spec/verification/LoadUnitDataPath.md`。当前输入准备路径仍为 `derive`，启动时没有独立 owner 合同；以下内容只记录静态审阅、动态复核依据和可证伪候选，不声称动态确认 RTL 缺陷，也不制造 Bug 记录或波形占位。

动态复核复用当前已签名全量运行 `results/20261226T053557Z-cb804ed8`（`UTProject(action="runs")` 的 `full_run`，seed 178762，47/47 测试通过，receipt signature `7efbc8a77bedf48a110df04b28800bfee71b508c608295a1b7278712fa3c6d21`）。该全量已包含逐候选的成对控制与边界场景（S-RST-INFLIGHT/S-RST-EMPTY、S-TAIL-PAIR offset 0..15、S-MERGE-NC-MMIO/S-MERGE-RAW-SEL、S-EXT-FPWEN-PAIR/S-EXT-ZERO/S-EXT-SIGN/S-EXT-PASS64/S-EXT-NANBOX、S-UNKNOWN-OBS、S-PIPE-BUBBLE/S-PIPE-B2B）；未安排额外定向仿真，因为各候选剩余缺口是独立要求或上游合法域合同，追加同样基于候选模型（`ut_project/model.py` 自述由 inferred/open 规格导出）的仿真不能消除该缺口，也不构成独立证据。

## 逐文件分析

### LoadUnitDataPath/LoadUnitDataPath.sv

- 端口与位宽（第 46-205 行）：`s1Meta` 的 valid、bankOffset[3:0]、fuOpType[11:0]、fpWen、isNCReplay、isMMIOReplay、isUnalignHead 全部导出；sq/sbuffer/uncache/MSHR 各有 16 位 forwardMask 与 16×8 位 forwardData；TLD 导出 valid 与 16×8 位 forwardData；uncacheBypass 与 dcacheResp 各导出 128 位 data；输出仅 `io_s3ShiftData[127:0]` 与 `io_s3ShiftAndExtData[127:0]`。与设计规格端口表逐项一致，没有发现本层输入/输出位宽裁剪，也没有导出 `s2Valid`、`s3Valid` 或 forward 响应 valid。
- 时钟与复位（第 207-225、314-325、616-702 行）：单一 `clock` 上升沿；`reset` 异步高有效，只清 `s2Valid`、`isUnalignTail`、`s3Valid`。`s2Meta_*`、`unalignHeadBankOffset`、`s3Data`、`s3IsUnalignTail`、`s3RdataTypeOH_*`、`s3RdataSelByOffset_*`、`s3TailRdataSelByHeadOffset_*`、`s4ShiftHead` 不在复位域内，初值依赖第 616-702 行随机初始化块；无效拍输出不保证确定值。该观察形成候选 S-RESET-1。
- 流水与状态（第 207-259、364-375、613-614 行）：`s2Valid <= io_s1Meta_valid`；`s2Meta_*` 仅在 `io_s1Meta_valid=1` 更新；`isUnalignTail <= s2Meta_isUnalignHead & s2Valid`；`unalignHeadBankOffset` 仅在该条件成立时锁存 `s2Meta_bankOffset`；`s3Valid <= s2Valid`；`s3Data`、`s3IsUnalignTail`、扩展 one-hot、bankOffset one-hot 与 tail one-hot 仅在 `s2Valid=1` 更新；`s4ShiftHead` 仅在 `s3Valid=1` 更新。与 `NewLoadUnit.scala:1949-1959,1997-2008` 的 RegNext/RegEnable 结构一致；未发现握手或背压路径。
- 按字节合并（第 326-361、375-568 行）：`rawData = (s2Meta_isNCReplay | s2Meta_isMMIOReplay) ? io_s2UncacheBypassResp_bits_data : io_s2DCacheResp_bits_data`；每个字节 j 按 `sqMask[j] → (uncacheMask[j] & isNCReplay) → sbufferMask[j] → mshrMask[j] → tldValid → rawData[j]` 的优先级选择。逐字节检查 15 到 0 的 `forwardData_j` 与输出 `[8j+7:8j]` 映射，未发现字节错位或优先级交换；NC mask 只由 `isNCReplay` 放行、`isMMIOReplay` 只影响 rawData 选择的非对称性需要独立合同确认，形成候选 S-MERGE-MMIO-1。
- 移位（第 260-294、581-596 行）：`s3RdataSelByOffset_0..15` 为 `s2Meta_bankOffset` 的 0..15 one-hot（`_15` 使用 `&s2Meta_bankOffset`）。`s3ShiftHead` 的逐级截位重组链对 offset 0、1、8、15 手动展开核对，分别得到 `s3Data`、`s3Data >> 8`、`s3Data >> 64`、`s3Data >> 120` 且高位补零，与 `NewLoadUnit.scala:2004-2006` 一致；未发现该链的宽度或选择位错位。
- 尾合并（第 296-313、569、597-611 行）：`s3TailRdataSelByHeadOffset_0` 对应 `unalignHeadBankOffset==15` 并左移 8 位，`_14` 对应 `==1` 并左移 120 位，共 15 位覆盖 15..1；`headOffset=0` 没有对应选择位，tail 分支仅输出 `s4ShiftHead`。该映射顺序与 `NewLoadUnit.scala:1990-1994,2005-2007` 一致；但 head offset 合法范围（Scala 注释 `:1987` 为 `(8,15]`，RTL 覆盖 1..15）和 0 的处置需要独立 producer 合同，形成候选 S-TAIL-RANGE-1 与 S-TAIL-0。`isUnalignTail` 每拍由 `s2Meta_isUnalignHead & s2Valid` 刷新，空拍会使其归零；若 head 与后续有效事务之间存在空拍或连续两个 head，配对语义依赖上游合法域，形成候选 S-TAIL-PAIR-1。
- 扩展与 NaN box（第 570-580、704-714 行）：9 路 one-hot 的编码集合为 0x10/0x50、0x12/0x52/0x72、0x14/0x54/0x74、0x06/0x46、0x00/0x40、0x02/0x42（受 fpWen 影响）、0x04/0x44（受 fpWen 影响）、0x02&fpWen、0x04&fpWen。检查第 577-578 行的运算符优先级为 `(eq2 & ~fpWen) | eq42` 与 `(eq4 & ~fpWen) | eq44`，9 路在静态上互斥；输出高 64 位恒 0，低 64 位按 9 路 OR 选择。编码别名、`0x42/0x44` 与 `fpWen` 的独立语义以及未编码值输出 0 是否属于合法域，需要 ISA/译码合同确认，形成候选 S-EXT-ALIAS-1。

### LoadUnitDataPath/NewLoadUnit.scala

- 第 1921-1933 行定义 `LoadUnitDataPathMeta`（bankOffset、fuOpType、fpWen、isNCReplay、isMMIOReplay、isUnalignHead）与 `LoadUnitDataPath` 的 IO；第 1944-1959 行给出 S1/S2 寄存、`isUnalignTail` 与 `unalignHeadBankOffset` 语义；第 1961-1984 行给出 `rawData`、`ncForwardMask` 与 `mergeData` 的 5 路输入加 rawData 的优先级顺序，与 RTL 合并结构一致。
- 第 1985 行调用 `genRdataOH(fuOpType, fpWen)`，第 2015 行调用 `genRdata(s3RdataTypeOH, s3ShiftData.take(XLEN))`；这两个辅助函数的定义不在本次工作区提供的 `NewLoadUnit.scala` 片段中，因此扩展编码的完整独立语义只能依据生成 RTL 与设计规格候选说明核对，不能当作独立需求。
- 第 1986-1994 行给出 `s2RdataSelByOffset` 的 0..15 解码和 `s2TailRdataSelByHeadOffset` 的 15..1 解码，其中第 1987 行注释声明非对齐 head bank offset 应在 `(8, 15]`；与 RTL 第 597-611 行 1..15 的完整 one-hot 覆盖存在合法域文档差异，形成候选 S-TAIL-RANGE-1。
- 第 1997-2015 行给出 S3 寄存、右移 `s3ShiftHeadList`、左移 `s3ShiftTailList`、`s4ShiftHead` 与 tail OR 合并，与 RTL 第 260-313、581-614 行逐项对应；第 2021-2032 行 `mergeData/getByte` 的字节索引 `i` 对应 `[8i+7:8i]`，与 RTL 一致。
- 第 2108-2245 行给出父块实例与连接：`dataPath.io.s1Meta := s1.io.dataPathMeta`，S2 响应由 sqForward/sbufferForward/uncacheForward/mshrForward/tldForwardMerged/uncacheBypass/dcacheResp 接入，`s1/s2/s3.io.kill` 固定 `false.B`，输出 `s3ShiftAndExtData` 低 64 位接 `toFpRf/toIntRf`，`s3ShiftData` 接 `toVecRf/toV0Rf`。该连接确认 DUT 不接收 kill 端口，取消只能由上游停止 `s1Meta_valid` 或 reset 体现；第 2124-2131 行 TLD 合并使用 `Mux1H` 并断言至多一路 valid，静态结构未见问题。

## 动态复核汇总

下表只引用当前签名全量 `results/20261226T053557Z-cb804ed8` 的真实 nodeid 与通过结果，不改写为独立正确性结论。无 FAIL 节点，故不调用 WaveInfo、不登记 `rtl` 或 `waveform_evidence`。

| 候选 | 状态 | 当前执行依据（真实 run/nodeid） | 动态观察 | 缺失证据与下一实验 |
|---|---|---|---|---|
| S-RESET-1 | unconfirmed | `results/20261226T053557Z-cb804ed8`：`tests/test_basic_api_functional.py::test_api_reset_inflight_cancels_and_recovers`、`tests/test_basic_api_functional.py::test_api_reset_empty_has_no_spurious_valid_and_new_txn_compares`（均 PASS） | 在途复位后 accepted=3/cancelled=1/compared=2/passed=2；空拍复位后无伪比较，复位清除影子 s2/s3 valid，释放后新事务比较通过；运行仅在影子 valid=1 拍比较 payload | 缺独立复位/取消合同对 payload 确定值与释放沿的要求；取得合同后做复位前后 payload 确定值成对实验 |
| S-TAIL-0 | unconfirmed | `results/20261226T053557Z-cb804ed8`：`tests/test_basic_api_functional.py::test_api_tail_pair_merges_head_and_tail_beats`（PASS，覆盖 headOffset=0..15） | headOffset=0 的 tail 拍端口输出仅前一 head 右移结果，与静态阅读一致；expected 来自候选模型 `model.tail_merge` | 缺上游 LoadUnitS0/S1 对 head offset=0 合法性与合并语义的合同；取得合同后按独立模型比较 offset 0 与 1..15 边界 |
| S-TAIL-PAIR-1 | unconfirmed | `results/20261226T053557Z-cb804ed8`：`test_api_tail_pair_merges_head_and_tail_beats`（背靠背 head/tail）、`test_api_pipe_bubble_keeps_transaction_identity_and_settles`（非 tail 空拍）（均 PASS） | 背靠背配对与非 tail 空拍未污染后续事务；head 与 tail 间空拍、孤立 head、连续两 head 未执行（S-TAIL-BUBBLE 为 deferred gap） | 缺 LoadUnitS0/S1 的配对/空拍/乱序合法性合同；取得合同后只构造合法序列并与独立 tail 合并模型比较 |
| S-MERGE-MMIO-1 | unconfirmed | `results/20261226T053557Z-cb804ed8`：`tests/test_scenario_templates.py::test_template_merge_nc_mmio_paired_controls`、`tests/test_scenario_templates.py::test_template_merge_raw_data_selection`（均 PASS） | 同一 mask=0x00FF 下 (NC,MMIO)=(1,0) 放行 nc mask 且选 uncacheBypass；(0,1) 忽略 nc mask 但选 uncacheBypass；(0,0) 选 dcache；与候选 RTL/规格 inferred 行为一致 | 缺独立微架构/上游合同确认 MMIO replay 的 mask 与 rawData 约定；取得合同后保留成对控制复核，若不符则登记真实失败并按 ut_waveform.md 取证 |
| S-EXT-ALIAS-1 | unconfirmed | `results/20261226T053557Z-cb804ed8`：`tests/test_basic_api_functional.py::test_api_ext_fpwen_pairs_compare_nanbox_and_sign_rules`、`tests/test_scenario_templates.py::test_template_ext_zero_classes`、`test_template_ext_sign_classes`、`test_template_ext_pass64_classes`、`test_template_ext_nanbox_classes`（均 PASS） | 0x02/0x04 随 fpWen 切换符号扩展与 NaN box；0x42/0x44 在 fpWen=0/1 下均为整数符号扩展；高 64 位为 0；零扩展/原样编码集合与候选表一致 | 缺独立 ISA/译码合同确认 9 类编码全集、高位别名与 fpWen 交互（genRdataOH/genRdata 定义未提供）；取得编码表后逐编码和未编码值复核 |
| S-TAIL-RANGE-1 | unconfirmed | `results/20261226T053557Z-cb804ed8`：`tests/test_basic_api_functional.py::test_api_tail_pair_merges_head_and_tail_beats`（PASS，扫描 0..15） | offset 1..8（超出 Scala 注释 (8,15]）与 9..15 均按候选 one-hot 左移公式输出并与候选模型一致 | 缺上游 LoadUnitS0/S1 对 head bankOffset 合法可达范围（含 0/1/8/15）的确认及注释是否过期；确认后按合法范围重分类并覆盖边界 |

## 结构化静态审查

```yaml
kind: static_review
dut: LoadUnitDataPath
sources:
  - path: LoadUnitDataPath/LoadUnitDataPath.sv
    review: "已逐项审阅 716 行生成 RTL：端口与位宽（46-205）、时钟/异步复位与有效链（207-225,314-325）、S1/S2/S3/S4 寄存（364-375,613-614）、按字节六优先级合并（326-361,375-568）、bankOffset 0..15 移位（260-294,581-596）、head/tail 选择与合并（296-313,569,597-611）、9 路扩展与 NaN box（570-580,704-714）以及随机初始化块（616-702）。未发现端口裁剪或移位链宽度错位；保留 S-RESET-1、S-TAIL-0、S-TAIL-PAIR-1、S-MERGE-MMIO-1、S-EXT-ALIAS-1 为待确认候选。动态复核复用签名全量 results/20261226T053557Z-cb804ed8，相关场景均 PASS，但候选模型为同源 inferred，独立合同仍缺失。"
  - path: LoadUnitDataPath/NewLoadUnit.scala
    review: "已审阅 1921-2033 行 LoadUnitDataPathMeta/LoadUnitDataPath 与 2108-2245 行 NewLoadUnit 实例连接，并核对 1987 行 head offset 注释与 1990-1994 行 tail 选择范围；与生成 RTL 的寄存、合并、移位、尾合并和输出连接一致。genRdataOH/genRdata 定义不在提供片段内，扩展编码仍为 inferred；保留 S-TAIL-RANGE-1 为合法域待确认候选。动态复核复用签名全量 results/20261226T053557Z-cb804ed8，offset 0..15 扫描 PASS，但 producer 可达范围合同缺失。"
candidates:
  - id: S-RESET-1
    source: LoadUnitDataPath/LoadUnitDataPath.sv
    line: 314
    hypothesis: "reset 只清除 s2Valid、isUnalignTail、s3Valid，不清除 s2Meta_*、unalignHeadBankOffset、s3Data、s3IsUnalignTail、s3RdataTypeOH_*、s3RdataSelByOffset_*、s3TailRdataSelByHeadOffset_* 与 s4ShiftHead，且不门控输出端口；若独立复位合同要求复位期间或释放后未经过有效输入前输出确定值，DUT 可能违反要求。"
    status: unconfirmed
    evidence: "动态复核：当前签名全量 results/20261226T053557Z-cb804ed8 中 tests/test_basic_api_functional.py::test_api_reset_inflight_cancels_and_recovers 与 tests/test_basic_api_functional.py::test_api_reset_empty_has_no_spurious_valid_and_new_txn_compares 均 PASS；在途复位后 accepted=3、cancelled=1、compared=2、passed=2，空拍复位后无伪比较，证明复位清影子 s2/s3 valid 且释放后新事务在影子 S3 valid 拍比较通过。但该运行只在影子 S3 valid=1 比较 payload，不要求复位期间或释放后无有效输入前输出确定值；LDP-CLK-RST 仍为 open，缺独立时钟/复位/取消合同对 payload 确定值、复位释放沿与首拍有效性的要求。下一实验：取得该合同后，在 S2/S3 不同在途相位施加异步复位并做复位前后有效拍与 payload 确定值成对检查；证据未齐前保持 unconfirmed，不改标签冒充完成。"
  - id: S-TAIL-0
    source: LoadUnitDataPath/LoadUnitDataPath.sv
    line: 597
    hypothesis: "s3TailRdataSelByHeadOffset 只生成 headOffset 15..1 的 15 个选择位，headOffset=0 没有任何 tail 选择位；若上游允许 isUnalignHead=1 且 bankOffset=0 的合法 head 后跟 tail，tail 的 s3Data 左移 16 字节后贡献为 0，输出只剩 s4ShiftHead，可能不符合上游对 head/tail 合并的预期。"
    status: unconfirmed
    evidence: "动态复核：当前签名全量 results/20261226T053557Z-cb804ed8 中 tests/test_basic_api_functional.py::test_api_tail_pair_merges_head_and_tail_beats 为 PASS，连续 head/tail 成对覆盖 headOffset=0..15；headOffset=0 的 tail 拍在公开端口观察到仅前一 head 右移结果、无 tail 左移贡献，与静态阅读一致。但该 expected 来自候选模型 model.tail_merge（同源自 RTL/设计规格 inferred），且 S-TAIL-RANGE 与上游 producer 合同未确认 headOffset=0 是否合法可达，无独立要求判定该行为是违约还是域外。缺失证据：上游 LoadUnitS0/S1 对 head offset 合法域及 offset=0 合并语义的合同。下一实验：取得 producer 合同后，若允许 offset=0 则按独立 head/tail 公式比较 offset=0 与 1..15 边界并配对控制；不得用非法探针作为正常功能反例。"
  - id: S-TAIL-PAIR-1
    source: LoadUnitDataPath/LoadUnitDataPath.sv
    line: 322
    hypothesis: "isUnalignTail 仅由上一拍 s2Meta_isUnalignHead & s2Valid 产生，unalignHeadBankOffset 仅在 head 有效拍锁存；若 head 后插入空拍、连续出现两个 head 或孤立 tail，tail 标志与 head offset 的配对可能使用旧值或被气泡清除，导致后续有效拍输出与上游预期不一致。"
    status: unconfirmed
    evidence: "动态复核：当前签名全量 results/20261226T053557Z-cb804ed8 中 tests/test_basic_api_functional.py::test_api_tail_pair_merges_head_and_tail_beats（head/tail 背靠背、无空拍）与 tests/test_basic_api_functional.py::test_api_pipe_bubble_keeps_transaction_identity_and_settles（非 tail 事务间单拍与连续空拍）均 PASS，说明背靠背配对及普通空拍不污染后续事务。但 head 与 tail 之间插空拍、孤立 head、连续两个 head 的序列在 S-TAIL-BUBBLE 中仍为 deferred gap，未执行，其合法性依赖上游 unaligned producer 合同，不能把该探针当正常功能反例。缺失证据：LoadUnitS0/S1 对 head/tail 配对、空拍与乱序合法性及期望输出的合同。下一实验：取得合同后只构造合同允许的配对/气泡序列，与不读取 DUT 内部状态的独立 tail 合并模型比较并记录边界。"
  - id: S-MERGE-MMIO-1
    source: LoadUnitDataPath/LoadUnitDataPath.sv
    line: 327
    hypothesis: "rawData 在 isNCReplay 或 isMMIOReplay 时都选择 uncacheBypass，而 uncacheForward 的 mask 只与 isNCReplay 相与；若上游对 MMIO replay 的 forward 数据或 rawData 选择有不同约定，字节合并结果可能选择了错误来源。"
    status: unconfirmed
    evidence: "动态复核：当前签名全量 results/20261226T053557Z-cb804ed8 中 tests/test_scenario_templates.py::test_template_merge_nc_mmio_paired_controls 与 tests/test_scenario_templates.py::test_template_merge_raw_data_selection 均 PASS（accepted=compared=3 与 4）。在相同非零 uncache mask=0x00FF 下，(isNCReplay,isMMIOReplay)=(1,0) 时 uncache forward 生效且 rawData 选 uncacheBypass；(0,1) 时 uncache mask 被忽略而 rawData 仍选 uncacheBypass；(0,0) 选 dcache。该结果与候选 RTL/设计规格 LDP-MERGE inferred 行为一致，但该候选依赖的上游 MMIO convention 本来就没有独立合同，模型与 DUT 同源，不构成独立判据。缺失证据：独立微架构/上游合同确认 MMIO replay 是否放行 uncache forward mask 及 rawData 选择。下一实验：取得合同后保留现有成对控制样本并按独立合同复核；若合同不同则登记真实失败并按 guide_doc/ut_waveform.md 取证。"
  - id: S-EXT-ALIAS-1
    source: LoadUnitDataPath/LoadUnitDataPath.sv
    line: 577
    hypothesis: "扩展 one-hot 对 0x02/0x04 使用 fpWen 在 LH/LW 符号扩展与 LH_FP/LW_FP NaN box 间切换，而 0x42/0x44 固定走整数符号扩展；若 ISA/译码合同对高位别名、fpWen 交互或未编码值有不同要求，s3ShiftAndExtData 的 64 位结果可能偏离独立语义。"
    status: unconfirmed
    evidence: "动态复核：当前签名全量 results/20261226T053557Z-cb804ed8 中 tests/test_basic_api_functional.py::test_api_ext_fpwen_pairs_compare_nanbox_and_sign_rules 与 tests/test_scenario_templates.py::test_template_ext_zero_classes、test_template_ext_sign_classes、test_template_ext_pass64_classes、test_template_ext_nanbox_classes 均 PASS；0x02/0x04 随 fpWen 在符号扩展与 NaN box 间切换，0x42/0x44 在 fpWen=0/1 下均保持整数符号扩展，高 64 位为 0，零扩展与 64 位原样编码集合与候选表一致。但 model.extend_data 的 9 类编码表来自设计规格 inferred（genRdataOH/genRdata 定义不在工作区片段内），无独立 ISA/译码表；未编码值仅作域外观察不计 confirmed PASS。缺失证据：独立 ISA/译码合同确认 9 类编码全集、高位别名 0x40/0x50/0x52/0x54/0x72/0x74 合法性与 fpWen 交互。下一实验：取得编码表后逐编码及未编码值复核低/高 64 位并保留成对控制。"
  - id: S-TAIL-RANGE-1
    source: LoadUnitDataPath/NewLoadUnit.scala
    line: 1987
    hypothesis: "Scala 注释声明非对齐 head bank offset 位于 (8,15]，但同文件 1990-1994 行和生成 RTL 597-611 行的 one-hot 实际覆盖 15..1；若上游按 (8,15] 之外但 RTL 已解码的 offset 1..8 发出 head/tail，移位量 64..120 位的结果是否属于合法域尚未确定。"
    status: unconfirmed
    evidence: "动态复核：当前签名全量 results/20261226T053557Z-cb804ed8 中 tests/test_basic_api_functional.py::test_api_tail_pair_merges_head_and_tail_beats 扫描 headOffset=0..15 并全部 PASS，其中 1..8 超出 Scala 注释 (8,15] 的 offset 也按候选 one-hot 左移公式与 head 合并结果输出。该运行只证明 DUT 与同源候选模型一致，未证明上游 producer 是否会发出 1..8 或 0 的合法 head，也不证明注释已过期或 RTL 违约。缺失证据：上游 LoadUnitS0/S1 合同对 head bankOffset 合法可达范围（含 0/1/8/15 边界）及注释状态的确认。下一实验：向设计/上游确认范围；若 1..8 合法则保留现有 128 位比较作为合法样本，若仅 (8,15] 合法则按确认范围重分类并覆盖边界。"
```

## 后续实验与未确认范围

六个候选动态复核后全部保持 `unconfirmed`：当前已签名全量 `results/20261226T053557Z-cb804ed8` 已执行并覆盖其可观察行为（相关 nodeid 均 PASS），但独立来源缺失导致没有候选满足 `rtl` 判定（真实 DUT 违反已确认 requirement）或 `ruled-out`（具体反证）的条件，也没有仅由本层承接的 `out-of-domain` 结论。后续应先补齐独立来源，再按验证规格中的 C-CLK-RST、C-MERGE、C-SHIFT、C-TAIL、C-EXT 与 C-UNKNOWN 场景，对合法触发条件构造成对控制并保留真实运行与波形证据。当前阶段不制造 Bug 记录或波形占位。
