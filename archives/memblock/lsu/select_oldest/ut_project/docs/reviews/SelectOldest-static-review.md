
# SelectOldest 静态候选审查

## 范围、来源与依据状态

- 本阶段对照 `ut_project/docs/spec/design/SelectOldest.md`（inferred/open，`documents: {}`，derive 模式）逐份审阅输入盘点中的真实 RTL/源码；没有独立需求文档，以下分析只给静态怀疑与可证伪假设，不宣称动态确认或用例通过。
- 盘点来源与 SHA-256（`UTProject(action="inspect")`）：`SelectOldest/SelectOldest.sv` = `dcf32d48ce42212cfb85aa4154d6a142c152a59eacfa527ca4ff3f4d5e7bd237`；`SelectOldest/MemCommon.scala` = `3edb949f60c7028a9fa813ffc3acd1b1840d44da10aaaea10641262c443fad47`。
- 动态复核依据既有当前签名全量 `results/20261226T053912Z-ca1357d1`（21 PASS / 0 FAIL / 0 uncertain，full_selection=true，功能覆盖 100% 8 组）及其原始 cases/functional-coverage 原件；RTL 指纹未变，未修改测试、环境或规格，未额外重跑全量。可观测候选由该全量已执行节点覆盖，缺独立合同/上游来源的候选保持 `unconfirmed`，无本层观察路径者记 `out-of-domain`；不创建 Bug、波形或占位。该全量 cases.json 的 `waveform_errors` 为 "Native DUT produced no waveform; check trace build and registration before simulation"，且 `WaveInfo(test_case_name="testbenches/selectoldest/tests/test_api_functional.py::test_all_invalid_output_valid_zero_and_bits_observation_only", run="results/20261226T053912Z-ca1357d1")` 返回 `UT_WAVEFORM_INVALID`；本阶段未确认任何 `rtl` 根因，故不填写 `rtl`/`requirement`/`nodeids`/`waveform_evidence`。

## 逐源审阅

### SelectOldest/SelectOldest.sv

- 接口与端口（L2-L98）：4 路 `io_in_<i>_valid` + 151 位导出 bits（`robIdx_flag` 1、`robIdx_value` 8、`robIdx_isFormer` 1、10 个 `exceptionVec` 位、`vaddr` 64、`vaNeedExt` 1、`isHyper` 1、`gpaddr` 64、`isForVSnonLeafPTE` 1），输出 `io_out_valid` + 同构 151 位 bits；无 clock/reset/ready。
- 控制与组合逻辑（L100-L138）：三处谓词 `_GEN`/L100-L107、`_GEN_0`/L115-L122、`_GEN_1`/L130-L137 结构一致。按 SystemVerilog 优先级（`<`、`==` 高于 `&`，`&` 高于 `^`，`^` 高于 `|`）解析为 `((flagA ^ flagB) ^ (valueA < valueB)) | (((flagA == flagB) & (valueA == valueB)) & isFormerA & ~isFormerB)`；括号缺失不会改变分组。成对选择在双有效时用谓词、仅左有效取左、仅右有效取右，双无效取右路；顶层对两个组胜者用同一规则，全无效时 `io_out_valid=0`。
- 状态与并发：纯组合连续赋值，无寄存器、无锁存路径、无复位/时钟/握手状态；所有输出在每个输入组合下均有确定驱动。
- 位宽与载荷传播（L109-L204）：`oldest_res_0/1_*_robIdx_*` 中间线覆盖 robIdx 三元组；其余字段在 L145-L204 直接用 `_GEN_1 ? (_GEN ? in0 : in1) : (_GEN_0 ? in2 : in3)` 复现同一选择路径，与中间线选择一致，未发现字段漏接、截断或位序错配。注意 `exceptionVec` 仅导出 10 位（23,21,19,15,13,7,6,5,4,3），其余位无端口。
- 观察与时序：输出随当前输入组合即时变化，无历史保持；全无效时 bits 落到 `io_in_3` 的兜底路径（L145-L204 中 `_GEN=0` 且 `_GEN_0=0`），该行为在 `R-INVALID-BITS` 中仍为 open。

### SelectOldest/MemCommon.scala

- 模板 `class SelectOldest[T <: Data](gen: T, numIn: Int, f: (T, T) => Bool)`（L195-L234）：`findOlder = f`（L200），`selectPartialOldest`（L204-L227）对长度 4 递归拆成左右两个长度 2 子序列，再对两个结果做一次 2 选 1；与生成 RTL 的 (0,1)/(2,3) 折半树一致。长度 0/1 原样返回、长度 2 用 `Mux(valid0 && valid1, Mux(isOlderFu(...), res0, res1), Mux(valid0 && !valid1, res0, res1))`，本次 `numIn=4` 未触发奇数/零长度分支。
- 状态与并发：模板不含 `Reg`/`RegInit`，不引入时序；`assert(valid.length == bits.length)`（L207）是 Scala 展开期断言，不会在生成 RTL 中作为动态检查出现。
- 来源限制：输入盘点中没有上层对 `SelectOldest` 的实例化文件，也没有 `f` 的具体定义；模板把比较语义完全外置给调用方 `f`，生成 RTL 内联的 `robIdx` 谓词无法在已盘点来源内逐项对回 `f` 的函数体。`gen` 为任意 Chisel Data，完整字段集合本层不可见。
- 非本 DUT 范围：`MemCommon.scala` L1-L193（`genWmask` 等）与 L236-L302（`skidBuffer`）不属于 `SelectOldest` 模板，不映射行为要求。

## 观察精度三向核对

- 规格语义、源码读写者、生成端口三向核对：`robIdx_*`、`vaddr`、`gpaddr`、`vaNeedExt`、`isHyper`、`isForVSnonLeafPTE` 与已导出的 10 个 `exceptionVec` 位在输入/输出均存在同构端口，可逐位比较。
- `exceptionVec` 未导出 14 位（22,20,18,17,16,14,12,11,10,9,8,2,1,0）与其它可能 bundle 字段（`gen` 未给出完整类型）在本层无端口，无合法观察路径；保持“未验证/由父级承接”，不能以“端口就这么多位”关闭，也不作为已确认缺陷。
- 无效输出（`io_out_valid=0`）时 bits 仍有兜底路径，但其功能语义未确认，不作为已确认要求。

## 静态审查 YAML

```yaml
kind: static_review
dut: SelectOldest
sources:
  - path: SelectOldest/SelectOldest.sv
    review: 已逐项检查端口清单（L2-L98）、三处比较谓词与优先级（L100-L107、L115-L122、L130-L137）、两对与顶层选择树、全无效 valid 归约、robIdx 中间线与 151 位载荷传播（L109-L204）；纯组合无状态，未发现漏接/截断/位序错配，疑点见候选。
  - path: SelectOldest/MemCommon.scala
    review: 已核对 SelectOldest 模板（L195-L234）的 numIn=4 递归折半选择与生成 RTL 拓扑一致；模板无时序状态，比较函数 f 由调用方注入且盘点来源无上层实例化/f 定义，gen 完整字段不可见；L1-L193、L236-L302 非本 DUT 模板行为。
candidates:
  - id: S-COMPARE-FLAG-1
    source: SelectOldest/SelectOldest.sv
    line: 103
    hypothesis: "怀疑 flag 不同且 value 相等时谓词在 A/B 两个方向都为真（非反对称），可能使兄弟/跨组选择依赖参数顺序而非一致的老旧关系；合法触发条件：两路有效且 robIdx flag 不同、value 相等（端口语法合法，生产可达性待 R-LEGAL-DOMAIN 确认）；预期观察：交换两路输入身份后选中索引随参数顺序变化，对照独立 robIdx 合同若要求严格全序则可判错；后续实验：先取得 producer/RobPtr 合同确认该组合合法性，再用成对与四路树样本比较选中索引。"
    status: unconfirmed
    evidence: "动态样本已在当前签名全量 results/20261226T053912Z-ca1357d1 的 nodeid testbenches/selectoldest/tests/test_api_functional.py::test_compare_predicate_classes_and_value_boundaries 执行：flag 异且 value 相等（0x40/0x40）× isFormer 00/01/10/11 共 8 样本（2 个 flag 方向 × 4 个 isFormer 组合）全部 PASS，行为与静态非反对称推导及候选谓词一致（左路总被选中，选中索引恒为 0），覆盖 bin compare_predicate.port_pressure_flag_diff_value_eq.flag_diff_value_eq 命中；但独立 RobPtr/isOlder 全序与 producer 可达性合同缺失（R-COMPARE/R-LEGAL-DOMAIN inferred/open），未做交换物理位置/跨组成对对照，不能判 rtl 或 ruled-out；缺独立合同与合法域，下一实验：取得 RobPtr 合同后以谓词真值表为独立 expected 构造交换左右物理 lane 与跨组 4 路树样本。"
  - id: S-COMPARE-FORMER-1
    source: SelectOldest/SelectOldest.sv
    line: 106
    hypothesis: "怀疑 isFormer 平局项 isFormerA & ~isFormerB 的方向与单边性不符合上游 f 的规范（仅当 A 为 former 且 B 非 former 才选左；两路同为 former 或同非 former 时谓词为假并落向右路），若合同要求相反方向或对称处理将选错路；合法触发条件：两路有效且 flag/value 相等、isFormer 组合为 10/01/11/00；预期观察：isFormer=10 选左、01 选右、00/11 选右，与独立 RobPtr/isFormer 语义对照可区分；后续实验：向上游设计方取得 isFormer 语义与 f 定义后构造四组合样本并比较选中索引。"
    status: unconfirmed
    evidence: "动态样本已在当前签名全量 results/20261226T053912Z-ca1357d1 的 nodeid testbenches/selectoldest/tests/test_api_functional.py::test_compare_predicate_classes_and_value_boundaries 执行：flag/value 相等时 isFormer 00/01/10/11 四组合共 8 样本 PASS，整个 S-COMPARE-PRED 节点 72 样本（48 交叉 + 24 边界）全部 PASS，行为与候选谓词一致（isFormer=10 选左，01/00/11 选右），覆盖 bin compare_predicate.is_former_pair 四个组合均命中；但 MemCommon.scala L195-L234 将比较函数外置为 f 且盘点无父级实例化与 f 函数体，R-COMPARE inferred，isFormer 方向/单边性合同缺失；缺上游 f 与 isFormer 合同，下一实验：取得父级实例化与 f 定义后逐行核对谓词真值表并复跑四组合样本。"
  - id: S-TIE-RIGHT-1
    source: SelectOldest/SelectOldest.sv
    line: 108
    hypothesis: "怀疑完全平局默认取右/最高有效索引的规则与设计合同不一致（两路平局取右路、四路全相等取索引 3）；合法触发条件：两路或多路有效且 robIdx (flag,value,isFormer) 三元组完全相等；预期观察：以非 robIdx 载荷区分索引，平局时输出恒为最高有效索引（两路 (0,1)->1、(2,3)->3、四路->3），若合同要求最低索引则失败；后续实验：取得平局方向合同后运行两路/跨组/四路平局样本并比较选中索引。"
    status: unconfirmed
    evidence: "动态样本已在当前签名全量 results/20261226T053912Z-ca1357d1 的 nodeid testbenches/selectoldest/tests/test_api_functional.py::test_tie_direction_pair_cross_and_four_way 执行：pair_01→1、pair_23→3、cross_02→2、cross_13→3、four_way→3 共 5 样本全部 PASS，与 SelectOldest.sv L106/L108/L136/L138 及 MemCommon.scala L216-L220 的候选取右/最高索引一致，覆盖 bin tie_direction.tie_case 四个 bin 均命中；但 R-TIE 仍为 inferred、同拍相等 robIdx 的生产可达性 R-LEGAL-DOMAIN open，独立平局方向合同缺失，不能判 rtl 或 ruled-out；缺独立合同，下一实验：取得设计方对平局默认方向的合同后以合同方向为 expected 重跑五样本（若要求最低索引则现有候选 expected 需更正）。"
  - id: S-INVALID-BITS-1
    source: SelectOldest/SelectOldest.sv
    line: 148
    hypothesis: "怀疑全无效拍（4 路 valid 全 0）时 io_out_bits_* 仍有确定兜底输出（来自 io_in_3_bits_*）的行为不符合合同（若合同要求无效拍 bits 归零、保持或无关项之外的固定值）；合法触发条件：io_in_0..3_valid 全 0 且各路 bits 互异；预期观察：io_out_valid=0，同时输出字段等于 io_in_3 对应字段（L145-L204 全部字段）；后续实验：取得无效拍 bits 语义合同，若为无关项则记录为 ruled-out/out-of-domain，若要求其他值则构造样本区分。"
    status: unconfirmed
    evidence: "动态样本已在当前签名全量 results/20261226T053912Z-ca1357d1 的 nodeid testbenches/selectoldest/tests/test_api_functional.py::test_all_invalid_output_valid_zero_and_bits_observation_only 执行：四路全无效样本 PASS，io_out_valid=0 经独立 OR 比较；checker.invalid_observations 仅记录 out_bits_equals_in3 布尔观察（断言仅为 bool 类型），未断言相等且未落盘 151 位取值；设计规格 R-INVALID-BITS（L246-L253）为 open，缺无效拍 bits 语义/无关项合同；缺合同与落盘取值，下一实验：取得 io_out_valid=0 时 bits 语义合同，若无关项则转 out-of-domain，若规定归零/保持/其他固定值则新增定向样本对 151 位逐位比较；另注该全量无波形，不能以波形佐证。"
  - id: S-PRED-INJECTION-1
    source: SelectOldest/MemCommon.scala
    line: 200
    hypothesis: "怀疑生成 RTL 内联的 robIdx 比较谓词可能不等价于上层注入的 f（模板把比较函数完全委托给 f，已盘点来源缺少调用方实例化与 f 定义，无法静态证明二者一致）；合法触发条件：上层实例化 SelectOldest 并传入具体 f 后，任意两路有效且谓词边界样本（flag 同异、value 关系、isFormer 组合）；预期观察：若 f 的真值表在任一组合上与该内联谓词不同，选中路将偏离；后续实验：获取上层实例化文件与 f/RobPtr 合同，逐行核对谓词真值表并运行成对对照样本。"
    status: unconfirmed
    evidence: "生成 RTL 的内联谓词行为已由当前签名全量 results/20261226T053912Z-ca1357d1 的 S-COMPARE-PRED（nodeid testbenches/selectoldest/tests/test_api_functional.py::test_compare_predicate_classes_and_value_boundaries）、S-PAIR-SELECT（test_unique_valid_pair_selection）、S-TREE-OLDEST（test_halving_tree_winner_and_group_boundaries）动态执行并通过；但 MemCommon.scala L195-L234 只定义模板与 findOlder=f（L200），盘点来源只有该文件与生成 RTL，无父级源码与 f 定义，无法将 SelectOldest.sv L100-L107 的内联谓词与注入 f 逐项对照；R-COMPARE inferred 且缺独立 f/RobPtr 合同；缺父级实例化与 f 定义，下一实验：取得父级源码/f 后核对真值表并在任一组合不一致时构造成对样本。"
  - id: S-OBS-EXCEPTION-1
    source: SelectOldest/SelectOldest.sv
    line: 7
    hypothesis: "怀疑生成端口仅导出 10 个 exceptionVec 位（23,21,19,15,13,7,6,5,4,3）与部分 bundle 字段，若消费者/合同要求完整 exceptionVec 或 gen 其它字段，则存在被裁剪字段在本层无端口、无合法观察路径的未证明义务（不直接断言 RTL 逻辑错）；合法触发条件：需要对比 exceptionVec 未导出位或其它 gen 字段的消费者场景；预期观察：本层端口清单无法驱动/观察这些位；后续实验：取得完整 gen 类型与消费者合同，确认是否需由父级/完整 bundle 验证承接并在该层补观察。"
    status: out-of-domain
    evidence: "独立依据：SelectOldest/SelectOldest.sv L7-L16 与 L83-L92 仅导出 10 个 exceptionVec 位（23,21,19,15,13,7,6,5,4,3），其余 14 位（22,20,18,17,16,14,12,11,10,9,8,2,1,0）无端口，MemCommon.scala L197-L198 的 gen 为任意 Data 且盘点无完整类型定义；当前签名全量 results/20261226T053912Z-ca1357d1 的 S-INTERFACE-COMP（test_combinational_interface_repeat_and_switch）与 S-PAYLOAD-ALL/BOUNDARY 仅能确认已导出端口集合与 10 位异常位，不构成未导出位证明；承接范围：父级/完整 bundle 验证在取得完整 gen 类型/字段清单与消费者合同后补观察驱动；本层无合法观察路径、不计 checked/PASS，当前无本层可执行动态实验。"
```

## 动态复核记录

- 依据当前签名全量 `results/20261226T053912Z-ca1357d1`（full_selection=true，21 PASS / 0 FAIL / 0 uncertain，功能覆盖 100% 8 组，功能覆盖原件 `functional-coverage.json`，逐例原件 `cases.json`）；RTL 指纹未变（`SelectOldest.sv`=dcf32d48...、`MemCommon.scala`=3edb949f...），本阶段未新增测试、未修改环境/模型/规格，也未额外重跑全量。
- 该全量 `cases.json` 各用例记录 `waveform_errors: ["Native DUT produced no waveform; check trace build and registration before simulation"]`；对全无效节点调用 `WaveInfo` 也返回 `UT_WAVEFORM_INVALID`。因此本阶段没有任何 `rtl` 根因确认，所有候选均不填写 `rtl` 专属字段或 `waveform_evidence`。

| 候选 | 状态 | 当前真实证据（run / nodeid）与观察 | 缺失证据 / 下一实验 |
|---|---|---|---|
| S-COMPARE-FLAG-1 | unconfirmed | `results/20261226T053912Z-ca1357d1` / `testbenches/selectoldest/tests/test_api_functional.py::test_compare_predicate_classes_and_value_boundaries`（S-COMPARE-PRED）：flag 异 value 等 8 样本 PASS，与静态非反对称推导一致（左路恒被选中），`compare_predicate.port_pressure_flag_diff_value_eq.flag_diff_value_eq` 命中 | 缺独立 RobPtr/isOlder 全序与 producer 可达性合同；未做交换物理 lane/跨组成对对照。下一实验：取得合同后以真值表作独立 expected 复测 |
| S-COMPARE-FORMER-1 | unconfirmed | 同节点 `test_compare_predicate_classes_and_value_boundaries`（S-COMPARE-PRED）：isFormer 00/01/10/11 全组合 PASS，与候选一致（10 选左，其余选右），`compare_predicate.is_former_pair` 四 bin 命中 | 缺父级实例化与注入 `f`/isFormer 合同（`MemCommon.scala` L195-L234 外置 `f`）。下一实验：取得上游 `f` 定义后核对真值表 |
| S-TIE-RIGHT-1 | unconfirmed | `results/20261226T053912Z-ca1357d1` / `testbenches/selectoldest/tests/test_api_functional.py::test_tie_direction_pair_cross_and_four_way`（S-TIE-RIGHT）：pair_01→1、pair_23→3、cross_02→2、cross_13→3、four_way→3 全 PASS，`tie_direction.tie_case` 四 bin 命中 | 缺独立平局方向合同与同拍相等 robIdx 生产可达性（R-TIE inferred、R-LEGAL-DOMAIN open）。下一实验：以合同方向为 expected 重跑五样本 |
| S-INVALID-BITS-1 | unconfirmed | `results/20261226T053912Z-ca1357d1` / `testbenches/selectoldest/tests/test_api_functional.py::test_all_invalid_output_valid_zero_and_bits_observation_only`（S-INVALID-CYCLE）：全无效样本 PASS，`io_out_valid=0` 由独立 OR 比较；bits 仅记录 `out_bits_equals_in3` 布尔观察，未断言/落盘其值 | 缺 `io_out_valid=0` 时 `io_out_bits` 语义合同（R-INVALID-BITS open）。下一实验：取得合同；若无关项转 out-of-domain，否则新增 151 位逐位比较样本 |
| S-PRED-INJECTION-1 | unconfirmed | 生成内联谓词行为已由同全量的 `test_unique_valid_pair_selection`、`test_halving_tree_winner_and_group_boundaries`、`test_compare_predicate_classes_and_value_boundaries` 真 DUT 执行 PASS；但无 `f` 定义无法对照 | 缺上层实例化文件与 `f`/RobPtr 合同（R-COMPARE inferred/open）。下一实验：取得父级源码后逐项核对谓词真值表并补成对样本 |
| S-OBS-EXCEPTION-1 | out-of-domain | 端口清单（`SelectOldest.sv` L7-L16/L83-L92）仅 10 个 exceptionVec 位，未导出 14 位无端口；全量 `test_combinational_interface_repeat_and_switch` 只确认已导出端口集合，不能覆盖未导出位 | 依据：生成端口与不完整 `gen` 类型（`MemCommon.scala` L197-L198）；承接：父级/完整 bundle 验证取得完整 gen 类型/消费者合同后补观察；本层无观察路径、不计 checked/PASS |

## 后续实验

1. 先取得独立 RobPtr/isFormer/平局方向合同（或上层实例化与 `f` 定义）及 producer 合法域合同，再关闭 S-COMPARE-FLAG-1、S-COMPARE-FORMER-1、S-TIE-RIGHT-1、S-PRED-INJECTION-1：以合同为独立 expected 复用现有 nodeid 或构造交换物理 lane、跨组与四路树样本；在合同与独立判据齐全前保持 `unconfirmed`。
2. 对 S-INVALID-BITS-1 取得全无效拍 `io_out_bits_*` 语义合同；确认无关项前只记录 `io_out_valid=0` 观察（且当前 run 未落盘 bits 取值，需补一个带观察落盘的定向样本）；若合同规定非无关项则按 151 位逐位比较。
3. S-OBS-EXCEPTION-1 保持 out-of-domain，由父级/完整 bundle 验证承接；向设计方/父级索取完整 `gen` 类型与消费者合同后再补观察，本层不计 PASS。
4. 若后续要确认任何 `rtl` 根因，必须先以可采集波形的构建定向重跑对应真实失败节点并调用 `WaveInfo` 取得信号窗口，按 `guide_doc/ut_waveform.md` 在候选中补齐 `requirement`、当前 `run`、失败 `nodeids` 与 `waveform_evidence`；当前全量无波形（`waveform_errors` 与 `UT_WAVEFORM_INVALID`），不得以静态怀疑或现有 PASS 冒充 `rtl`。
