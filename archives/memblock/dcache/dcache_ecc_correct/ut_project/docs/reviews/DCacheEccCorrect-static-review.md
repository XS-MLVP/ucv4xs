
# DCacheEccCorrect 静态候选审查

## 审查范围与依据

本轮按 `UTProject(action="inspect")` 的盘点结果逐源审阅 `DCacheEccCorrect/DCacheEcc.scala`、`DCacheEccCorrect/DCacheEccCorrect.sv` 与 `DCacheEccCorrect/MainPipe.scala`，对照 `ut_project/docs/spec/design/DCacheEccCorrect.md` 与 `guide_doc/ut_static_review.md` 检查控制、状态、位宽、时序、读写者和观察端口。当前 `document_mode=derive`，工作区两份设计/验证草稿正文为 TODO，独立合同缺失；候选只记录静态怀疑、合法触发条件与后续实验，不制造 Bug 或波形占位。

动态复核使用当前已发布的全量运行 `results/20261225T113447Z-0ab968de`（37 PASS，含全部 11 个场景用例与环境/接口自检）。该运行的原生波形记录为空（`waveform_errors` 报告未产生波形），因此以下结论仅引用其真实 `nodeid` 结果与同轮比较，不声称做过波形根因确认；四条候选均未达到 `rtl` 所需证据，不修改为已确认 RTL 缺陷。

## 逐源分析

### DCacheEccCorrect/DCacheEcc.scala

- `DCacheEccResult`（L21-L25）定义 `errorMask`、`correctable`、`uncorrectable` 三个字段，供 MainPipe 的 `data_ecc` 使用；本 DUT 只消费 `errorMask`。
- `DCacheEccDetect`（L27-L41）：`decoded = code.decode(io.encoded)`；`correctable = valid && decoded.correctable && !decoded.uncorrectable`，`uncorrectable = valid && decoded.uncorrectable`，`errorMask = Mux(correctable, corrected ^ uncorrected, 0)`。当 `valid=0` 时强制为 0，掩码不会泄漏；分类输出由上游承接，本 DUT 不导出。
- `DCacheEccCorrect`（L43-L66）：4 way 的 `tag`/`tagErrorMask` 用 `RegEnable` 在 `io.tagEnable` 时采样、初值 0（L55-L56）；每 way 输出 `tag(i) ^ tagErrorMask(i)`（L59-L61）；32 bank 输出 `io.data(i) ^ io.dataErrorMask(i)` 为纯组合（L63-L66）。位宽由参数 `nWays`、`tagBits`、`DCacheBanks`、`DCacheSRAMRowBits` 定义，但参数赋值不在工作区，只能由生成端口形状反推为 4/36/32/16；未发现 way/bank 交叉、缺路或位宽裁剪。
- 观察限制：内部 8 个寄存器只能经 XOR 结果观察，单独 tag/mask 与复位同步性缺少独立合同。

### DCacheEccCorrect/DCacheEccCorrect.sv

- 端口（L46-L158）：4×36 tag/tagErrorMask/correctedTag、32×16 data/dataErrorMask/correctedData、`clock` 与 `reset`；与 Scala 描述及设计规格一致，无裁位。
- 寄存器控制（L160-L189）：8 个 36-bit 寄存器在 `always @(posedge clock or posedge reset)` 中，`reset` 分支清零 8 个寄存器，`else if (io_tagEnable)` 同时采样全部 way 的 tag 与 mask；`reset` 优先于 `io_tagEnable`。复位为异步高有效，`io_tagEnable` 仅上升沿作用，未使能时保持。
- 初始化块（L190-L226）：`_RANDOM[0:8]` 共 288 bit 覆盖 8×36 bit 寄存器；`if (reset)` 再次清零。寄存器总量与随机覆盖位宽一致。
- 组合输出（L227-L262）：4 条 `io_correctedTag_*` 与 32 条 `io_correctedData_*` 逐路/逐 bank 为对应输入异或，编号 0..31 连续无缺失、无重复、无跨路连接；data 路径不受 `reset` 与 `io_tagEnable` 影响。
- 潜在疑点：异步复位语义与 Scala `RegEnable` 描述及可能的上层复位约定未确认，见下方 S-RESET-ASYNC-1。

### DCacheEccCorrect/MainPipe.scala

- 实例与驱动（L262、L486-L488）：`eccCorrector.io.tag := VecInit(tag_resp)`（低 36 bit）、`tagErrorMask := VecInit(s1_tag_decoders.map(_.io.errorMask))`、`tagEnable := s1_fire && s1_req.local_evict`；tag 与 mask 均来自同一拍 `encTag_resp`，使能条件与 s2 请求传递条件 `s1_fire` 一致。
- 上游解码（L410-L422）：`tag_resp` 取 `encTag_resp` 低 `tagBits` 位；4 个 `DCacheEccDetect` 的 `encoded := encTag_resp(w)`，`valid := EnableTagEcc.B && s1_meta_valids(w) && s1_need_tag`；`s1_tag_match_way` 排除 `correctable|uncorrectable` 的 way。解码器 `valid` 的门控可能让部分场景的 mask 为 0，见 S-TAG-MASK-GATE-1。
- 消费端（L495、L515-L516）：s2 仅在 `s2_req.local_evict` 时用 `local_evict_way_en` 选择 `eccCorrector.io.correctedTag` 作为 `s2_tag`，只依赖 XOR 结果，不读取内部 tag/mask 单独值；流水线反压使 s2 未前进时 `s1_can_go=0`，不会在旧 local_evict 停留 s2 时被新使能覆盖。
- data 路径（L621-L622、L668-L680）：`data := raw_data`、`dataErrorMask := data_ecc.errorMask` 送入本 DUT；s3 在 `s3_req.probe && !s3_data_uncorrectable(i)` 时选用 `correctedData(i)`，否则用 `raw_data(i)`；`s3_data_correctable/uncorrectable` 再与寄存器化的 `s3_data_error_mask` 相与用于恢复与报告。data 掩码产生器与对齐关系不在工作区，见 S-DATA-ALIGN-1。
- 复位与全局使能：MainPipe 未对 `eccCorrector` 的异步复位做同步化，模块复位来自顶层；本层只使用选中的 corrected way，未发现多 way 串扰。

## 动态复核结果

| 候选 | 状态 | 已有动态证据（run/nodeid） | 结论边界 |
|---|---|---|---|
| S-RESET-ASYNC-1 | unconfirmed | `results/20261225T113447Z-0ab968de`：`tests/test_api_scenarios.py::test_api_reset_tag_priority_release_and_recapture`、`tests/test_api_scenarios.py::test_api_reset_does_not_gate_combinational_data_path`、`tests/test_env_selftest.py::test_env_reset_and_same_tick_control_path` | 现有合法事务实际观察到：在无时钟沿的复位断言相位 `io_correctedTag` 立即清零、复位优先于 `io_tagEnable`、释放后未使能保持 0，均与当前生成 RTL 的异步高有效行为及 `O-RESET`（inferred）一致；但独立复位合同仍缺失，不能用实现观察确认要求，故保持 `unconfirmed`。 |
| S-TAG-MASK-GATE-1 | out-of-domain | `results/20261225T113447Z-0ab968de`：`tests/test_api_scenarios.py::test_api_tag_mask_apply_zero_single_and_multi_bit`、`tests/test_api_scenarios.py::test_api_tag_enable_basic_capture_and_xor` | 本 DUT 只按端口给定掩码逐位 XOR，零掩码下 `correctedTag = tag` 是 `REQ-TAG-ENABLE`/`REQ-MASK-APPLY` 的正确结果；decoder `valid` 门控、`local_evict` 指向无效 way 的生产可达性与 `s1_need_tag=0` 的语义属于上游 MainPipe/DCacheEccDetect，承接给上游验证与独立 tagCode/DCacheEccDetect 合同。 |
| S-DATA-ALIGN-1 | out-of-domain | `results/20261225T113447Z-0ab968de`：`tests/test_api_scenarios.py::test_api_data_xor_basic_all_banks_and_bit_positions`、`tests/test_api_scenarios.py::test_api_interleave_way_and_bank_isolation` | 同轮对全部 32 bank×16 bit 与逐 bank 独立性完成全位比较，证实本层端口同时刻、同 bank 的组合 XOR；`raw_data` 与 `data_ecc.errorMask` 的跨拍/跨 bank 对齐由上游 DataArray/data ECC 产生器决定，该产生器不在工作区，承接给上游 ECC 合同与 MainPipe s2/s3 验证（OBS-MASK-DOMAIN 仍 open）。 |
| S-OBS-TAGSTATE-1 | out-of-domain | `results/20261225T113447Z-0ab968de`：`tests/test_api_scenarios.py::test_api_tag_enable_boundary_patterns_and_all_bit_positions`、`tests/test_api_scenarios.py::test_api_tag_hold_then_reenable_sequence`、`tests/test_api_scenarios.py::test_api_interleave_way_and_bank_isolation` | 现有独立输入历史已对 4 way×36 bit 的 XOR 输出、非使能保持与再使能切换、逐 way 隔离完成全位比较，能检出会改变输出的采样错位；但 8×36-bit 内部原始 tag/mask 分别观察超出本层导出端口能力。规格 OBS-TAG-STATE 记录消费者 MainPipe 只消费 `correctedTag`（L495、L515-L516），XOR 相同的内部存储差异对消费者不可区分；若诊断需分别观察原始寄存器，须由设计确认新增导出点，承接给上层诊断与设计变更。 |

## 候选与后续实验

当前四条候选分别为 `unconfirmed`、`out-of-domain`、`out-of-domain`、`out-of-domain`；均无独立要求依据支持 `rtl` 判定，也无具体反证支持 `ruled-out`。后续只对仍有区分必要的项开展定向实验。

```yaml
kind: static_review
dut: DCacheEccCorrect
sources:
  - path: DCacheEccCorrect/DCacheEcc.scala
    review: "逐项核对 DCacheEccResult、DCacheEccDetect 与 DCacheEccCorrect：4 way 的 tag/tagErrorMask 经 RegEnable 在 io.tagEnable 时采样、初值 0，correctedTag 为逐 way XOR；32 bank correctedData 为纯组合 XOR。valid=0 时 correctable/uncorrectable 与 errorMask 均强制为 0。未发现位宽裁剪、way/bank 交叉或缺路；观察限制与门控疑点见候选。"
  - path: DCacheEccCorrect/DCacheEccCorrect.sv
    review: "逐项核对端口、寄存器、初始化块与组合赋值：端口为 4×36 tag/mask/correctedTag 与 32×16 data/mask/correctedData；L160-L189 的 8 个寄存器在 posedge clock 或 posedge reset 下异步高有效复位、reset 优先于 io_tagEnable，else if (io_tagEnable) 同时采样 4 way 的 tag 与 mask。L190-L226 初始化覆盖 8×36 bit 寄存器；L227-L262 输出逐 way/bank XOR，编号连续且无跨路。异步复位语义未由独立合同确认。"
  - path: DCacheEccCorrect/MainPipe.scala
    review: "逐项核对 eccCorrector 的实例、驱动与消费：L262 实例化；L410-L422 处理编码 tag 与 4 个 DCacheEccDetect 并门控 valid；L486-L488 用同一拍 tag_resp 与 errorMask 驱动 tag/mask，并在 s1_fire && local_evict 使能；L495 与 L515-L516 在 s2 仅选择 correctedTag，s2 停留时 s1_can_go=0 防止覆盖；L621-L622 送入 data 与 errorMask，L668-L680 在 s3 probe 且非 uncorrectable 时选用 correctedData。未发现对本 DUT 的位宽或 way/bank 连接错误，门控与对齐疑点见候选。"
candidates:
  - id: S-RESET-ASYNC-1
    source: DCacheEccCorrect/DCacheEccCorrect.sv
    line: 168
    hypothesis: "8 个 tag/mask 寄存器的复位在生成 RTL 中为异步高有效（always @(posedge clock or posedge reset)），与 DCacheEcc.scala 的 RegEnable 描述及可能的上层同步复位约定未对齐；在时钟沿之外断言或释放 reset，或 reset 释放紧邻 io_tagEnable=1 的采样沿时，io_correctedTag 的变化时刻或采样相位可能与独立期望不同。"
    status: unconfirmed
    evidence: "当前动态原件 results/20261225T113447Z-0ab968de（37 PASS）中 tests/test_api_scenarios.py::test_api_reset_tag_priority_release_and_recapture、tests/test_api_scenarios.py::test_api_reset_does_not_gate_combinational_data_path、tests/test_env_selftest.py::test_env_reset_and_same_tick_control_path 已用合法 reset/enable 事务观察到：无时钟沿的 reset 断言相位 correctedTag 立即清零、reset 优先于 io_tagEnable、释放后未使能保持 0，与生成 RTL 的异步高有效行为及 O-RESET（inferred）一致。缺失证据：独立复位合同（设计规格 OBS-RESET / REQ-RESET 为 open），且未做 reset 释放紧邻 io_tagEnable=1 采样沿的相位实验；下一实验：先请设计负责人确认复位同步/异步与释放语义，再在确认的要求下构造 reset 释放沿与采样沿相邻的合法序列并对照同步/异步模型。"
  - id: S-TAG-MASK-GATE-1
    source: DCacheEccCorrect/MainPipe.scala
    line: 415
    hypothesis: "上游 decoder.io.valid 受 EnableTagEcc.B、s1_meta_valids(w) 与 s1_need_tag 门控，且 DCacheEcc.scala#L37-L40 在 valid=0 时将 correctable/uncorrectable 与 errorMask 置 0；当 local_evict 指向 meta 无效或 s1_need_tag=0 的 way 时，eccCorrector.io.tagEnable 仍可能在 s1_fire && local_evict 时拉高并采样，捕获全 0 mask，使 correctedTag 未纠正。"
    status: out-of-domain
    evidence: "承接范围：decoder valid 门控、local_evict 到无效 way 的生产可达性以及 s1_need_tag 语义属于上游 MainPipe s1 与 DCacheEccDetect 的职责，不在 DCacheEccCorrect 层。独立依据：设计规格责任边界与 OBS-FLAGS/OBS-MASK-DOMAIN 记录本 DUT 不导出分类标志、只按给定掩码 XOR；动态原件 results/20261225T113447Z-0ab968de 中 tests/test_api_scenarios.py::test_api_tag_mask_apply_zero_single_and_multi_bit 与 tests/test_api_scenarios.py::test_api_tag_enable_basic_capture_and_xor 证实零掩码下 correctedTag=tag、单/多位掩码均正确 XOR，DUT 对零 mask 的响应符合 REQ-TAG-ENABLE/REQ-MASK-APPLY。上游该路径需在 MainPipe/DCacheEccDetect 层配合独立 tagCode 合同验证。"
  - id: S-DATA-ALIGN-1
    source: DCacheEccCorrect/MainPipe.scala
    line: 621
    hypothesis: "data 路径的 correctedData 为同拍组合 XOR，依赖 io.data_resp.raw_data 与 io.data_ecc.errorMask 来自同一拍的同一 line；若 DataArray/ECC 产生器的 raw_data 与 errorMask 存在跨拍延迟或未按 bank 对齐，s3 probe 选择的 correctedData 会在错误数据或错误掩码上异或。"
    status: out-of-domain
    evidence: "承接范围：raw_data 与 data_ecc.errorMask 的跨拍/跨 bank 对齐由上游 DataArray/data ECC 产生器及 MainPipe s2/s3 驱动决定，该产生器源码不在工作区。独立依据：设计规格 OBS-MASK-DOMAIN 为 open、责任边界声明本层不验证 data ECC 产生器；动态原件 results/20261225T113447Z-0ab968de 中 tests/test_api_scenarios.py::test_api_data_xor_basic_all_banks_and_bit_positions 与 tests/test_api_scenarios.py::test_api_interleave_way_and_bank_isolation 对全部 32 bank×16 bit 及逐 bank 隔离完成全位比较，证实本层端口同时刻、同 bank 的组合 XOR；取得 DataArray ECC 合同后在上游层补对齐验证。"
  - id: S-OBS-TAGSTATE-1
    source: DCacheEccCorrect/DCacheEcc.scala
    line: 60
    hypothesis: "内部 tag 与 tagErrorMask 的 8 个 36-bit 寄存器只经 io.correctedTag = tag ^ tagErrorMask 观察；不同的 (tag, mask) 组合若 XOR 相同则在输出上不可区分，可能掩盖两项寄存器的存储或采样错位。"
    status: out-of-domain
    evidence: "承接范围：单独观察 8×36-bit 内部原始 tag/mask 超出本层导出端口能力，属于上层诊断需求或设计新增导出点决策。独立依据：设计/验证规格 OBS-TAG-STATE 与 MainPipe.scala#L495、#L515-L516 表明消费者只使用 correctedTag，XOR 相同的内部存储组合对消费者等价；动态原件 results/20261225T113447Z-0ab968de 中 tests/test_api_scenarios.py::test_api_tag_enable_boundary_patterns_and_all_bit_positions、tests/test_api_scenarios.py::test_api_tag_hold_then_reenable_sequence、tests/test_api_scenarios.py::test_api_interleave_way_and_bank_isolation 已按独立输入历史对 4 way×36 bit 的 XOR 输出、保持/再使能切换和逐 way 隔离完成全位比较，可检出会改变输出的采样错位；若诊断需要分别观察原始寄存器，须由设计确认新增端口后在后续阶段验证。"
```

## 后续实验顺序

1. 对 S-RESET-ASYNC-1：等待设计负责人提供独立复位合同（同步/异步、释放时序与 data 路径语义）；当前动态原件仅证明实现与生成 RTL 的异步行为及 inferred 模型一致，不据此升级为确认要求。合同确认后补 reset 释放沿与 `io_tagEnable=1` 采样沿相邻的相位实验。
2. 对 S-TAG-MASK-GATE-1：转入上游 MainPipe/DCacheEccDetect 验证范围，取得独立 tagCode/DCacheEccDetect 合同后构造 local_evict 到有效/无效 way 的合法前态，区分生产可达与端口压力。
3. 对 S-DATA-ALIGN-1：取得 DataArray/data ECC 的独立合同后，在产生器与 MainPipe s2/s3 层按同拍波形核对 raw_data、errorMask 与 correctedData 的 bank 对齐。
4. 对 S-OBS-TAGSTATE-1：保持按输出端口证明 XOR、保持与复位；若需验证内部原始 tag/mask，请设计方确认观察需求与新增端口方案，不把端口现状当作需求关闭依据。
