
# SelectOldest 设计规格

## 范围与来源

本次 DUT 为 XiangShan 生成 RTL 顶层 `SelectOldest`（逻辑身份 `lsu/select_oldest`）。资料模式为 `derive`，`UTProject(action="inspect")` 返回 `documents: {}`，没有登记独立需求文档，因此下文的行为与规则均是从源码/RTL 推断的候选（inferred/open），不能作为独立正确性证明；独立确认需要用户提供带版本的规格或合同。

| 项目 | 实际内容 | 依据状态 |
|---|---|---|
| 本次 DUT / top | `SelectOldest`（`lsu/select_oldest`） | 输入盘点/生成 RTL 顶层 |
| 生成 RTL | `SelectOldest/SelectOldest.sv`，SHA-256 `dcf32d48ce42212cfb85aa4154d6a142c152a59eacfa527ca4ff3f4d5e7bd237` | 输入盘点 |
| 源码参照 | `SelectOldest/MemCommon.scala`（`class SelectOldest[T <: Data](gen: T, numIn: Int, f: (T, T) => Bool)`，第 195 行），SHA-256 `3edb949f60c7028a9fa813ffc3acd1b1840d44da10aaaea10641262c443fad47` | 输入盘点 |
| 文件清单 | `SelectOldest/filelist.f` 仅含 `SelectOldest.sv` | 输入盘点 |
| 绑定样本 | `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen` | 工作区草稿 `SelectOldest/design__select_oldest.md`，未登记为输入文档，待确认 |
| 实例样本 | `XSTop.core_with_l2.core.memBlock.inner_exceptionInfoGen.s1Oldest_s1SelectOldestGroup_0` | 同上，待确认 |
| 工程入口 | `ut_project/workspace.json`：testbench `selectoldest`，environment `env/__init__.py`，tests `tests`，design/verification spec 路径 | `UTProject inspect/scaffold` |

`SelectOldest/design__select_oldest.md` 与 `SelectOldest/verification__select_oldest.md` 是工作区中的草稿（正文含 TODO，明确标注“待设计确认/尚未实现验证”），未登记为独立输入文档，只能作为切分与绑定线索，不作为 confirmed 依据。

## 本次 DUT 与参数/版本

- 本次受验对象是生成 RTL 顶层 `SelectOldest`（CIRCT firtool 1.162.0-param 生成），固定为源码模板 `SelectOldest` 的一个具体参数实例。
- 生成端口显示 `numIn = 4`：4 路 `io_in_<i>_valid` + `io_in_<i>_bits_*` 输入，1 路 `io_out_valid` + `io_out_bits_*` 输出。
- 每路元素包含的导出字段（以生成端口为准）：`robIdx_flag`(1)、`robIdx_value`[7:0]、`robIdx_isFormer`(1)、`exceptionVec_{23,21,19,15,13,7,6,5,4,3}`(10 位)、`vaddr`[63:0]、`vaNeedExt`(1)、`isHyper`(1)、`gpaddr`[63:0]、`isForVSnonLeafPTE`(1)。
- 模块没有 `clock`、`reset` 或握手 `ready` 端口，是纯组合选择器；没有时序状态，复位/背压/flush 语义不适用于本层。
- 生成 RTL 中的比较函数 `f` 由端口上可见的 `robIdx_flag/value/isFormer` 组合实现，候选语义见“主要风险”。
- 源码模板支持任意 `numIn`（递归折半选择）与任意 `gen`/`f`；本次只验证上述生成参数实例，其他参数实例不在本轮范围，需要单独生成与验证。

## 责任边界

| 范围 | 本层责任 | 出域/承接 | 状态 |
|---|---|---|---|
| 4 选 1 组合选择 | 对当前拍 4 路 `(valid, bits)` 选择最老有效路并输出其 `valid` 与全部导出字段；全无效时输出 `io_out_valid=0` | 上层负责产生合法输入与消费输出 | 已建立行为组与检查点方案（inferred/open，待独立确认） |
| `robIdx` 比较与平局 | 按生成 RTL 的比较函数决定 oldest；平局时按生成结构选择右侧候选 | 比较函数的规范语义（含 `isFormer` 与相等时的默认方向）需要设计方确认 | open |
| 未导出字段 | 生成端口未导出的 `exceptionVec` 位及其他 bundle 字段无法在本层观察 | 父级/完整 bundle 验证承接，本层保持未证明 | 未证明 |
| 复位/时钟/握手 | 模块无时钟、复位、ready 端口；组合输出随输入变化 | 上层时序与复位由父级验证 | 不适用（本层无此端口） |
| 生产者约束 | 生产者如何保证 `robIdx` 合法窗口/唯一性、`isFormer` 何时置位未在输入资料中定义 | 需要上游 producer 合同确认 | open |

## 行为族与要求映射

| 行为族 | 语义 | 关联要求 | 来源（推断依据） |
|---|---|---|---|
| G-VALID | 4 路有效掩码归约、成对选择与折半选择树 | R-VALID-OR、R-SELECT-PAIR、R-TREE | `SelectOldest/SelectOldest.sv#L100-L138`、`SelectOldest/MemCommon.scala#L204-L232` |
| G-COMPARE | `robIdx` 比较谓词与平局方向 | R-COMPARE、R-TIE | `SelectOldest/SelectOldest.sv#L100-L107` |
| G-PAYLOAD | 选中路载荷字段原样传播与观察精度 | R-PAYLOAD、R-OBS-EXCEPTION、R-OBS-OTHER | `SelectOldest/SelectOldest.sv#L109-L204` |
| G-INTERFACE | 纯组合接口、无时钟/复位/握手、无效拍行为 | R-INTERFACE、R-INVALID-BITS | `SelectOldest/SelectOldest.sv#L2-L98` |
| G-LEGAL-DOMAIN | 输入合法域与生产者约束 | R-LEGAL-DOMAIN | `SelectOldest/MemCommon.scala#L195-L234` |

所有要求当前均为 inferred/open（无独立输入文档，`documents: {}`），不能作为独立正确性证明。

功能点按可独立判定的承诺拆分为 11 条 requirements，每条均给出 statement/precondition/observation/timing/source；不以下游端口名或既有 TC 代替行为定义。观察精度边界：左对 (0,1) 全无效时的内部选路不经顶层输出，不作为可判定承诺；未导出 exceptionVec 位及其它 bundle 字段保持 open，交由父级/完整 bundle 验证承接。

### 未分类来源与留项

以下来源不属于上述行为族，按原样留项说明，不以“其他”兜底：

| 来源 | 内容 | 处置 | 下一步 |
|---|---|---|---|
| `SelectOldest/SelectOldest.sv#L1` | CIRCT 生成器注释头 | 非行为元数据，不映射行为族 | 无 |
| `SelectOldest/SelectOldest.sv#L108-L129` | `oldest_res_0/1_*` 中间线网与 `_GEN_0` 中间量 | 实现细节，其语义已由 G-VALID/G-COMPARE 的要求覆盖 | 无 |
| `SelectOldest/MemCommon.scala#L1-L194` | `genWmask` 等其它工具对象 | 非 `SelectOldest` 模板行为，不在本 DUT 范围 | 无 |
| `SelectOldest/MemCommon.scala#L236-L302` | `skidBuffer` 等其它模块 | 非本 DUT，出域 | 由对应模块验证承接 |
| `SelectOldest/design__select_oldest.md` | 设计草稿，含 TODO 与切分/绑定信息 | 未登记为独立输入文档；仅身份/绑定线索，不构成行为要求 | 待用户/设计方提供评审后的正式规格 |
| `SelectOldest/verification__select_oldest.md` | 验证草稿，明确“尚未实现验证” | 未登记为独立输入文档；不构成要求或证据 | 待用户/设计方提供评审后的正式规格 |
| `SelectOldest/filelist.f` | 构建文件清单 | 构建元数据，非行为来源 | 无 |
| `ut_project/results/input_inventory.json` | 输入盘点记录 | 盘点元数据，非行为来源 | 无 |

## 主要风险

1. **没有独立需求文档**：`documents: {}`，`derive` 模式下所有行为来自 RTL/源码推断；不能把 RTL 或自写文档当作 confirmed 独立依据，最终结论受 inferred/open 限制。
2. **`robIdx` 比较语义易错**：生成比较表达式为 `(flagA ^ flagB ^ (valueA < valueB)) | ((flagA == flagB) & (valueA == valueB) & isFormerA & ~isFormerB)`。`flag` 不同时等价于 `valueA >= valueB`（含相等）；`flag` 相同且 `value` 相等时由 `isFormerA & ~isFormerB` 决定；两者都相等时比较结果为假，选择默认右侧输入。参考模型必须独立按该语义实现并与 RTL 区分，不能照抄 RTL 连线；该语义是否符合设计意图需要确认。
3. **平局默认方向**：两路同 `robIdx` 且同 `isFormer` 时，2 路选择器取右路；4 路树中成对选择后取右侧组胜者（最高索引）。是否为合同要求需确认。
4. **无效路行为**：当 `io_out_valid=0`（全无效）时，`io_out_bits` 仍由右侧兜底路（`in_3`）驱动；输出无效时 bits 是否算无关项需要约定，避免把无效拍的数据当成功能要求。
5. **`exceptionVec` 位宽裁剪**：端口只导出 10 个 `exceptionVec` 位（23,21,19,15,13,7,6,5,4,3），其余位在生成模块中不可观察，不能声称已覆盖全部异常位。
6. **输入合法域未定义**：没有 producer 合同；`robIdx_flag` 不同且 `value` 相等（相差整圈）等组合在真实微架构中可能不可达，但端口上语法合法。需要把“生产可达”与“端口压力”分开记录，不把端口全空间直接当作真实场景。
7. **参数实例单一**：仅验证 `numIn=4` 的这一份生成 RTL；源码模板的其它 `numIn`/`gen`/`f` 组合未生成也未验证。

## 观察点精度与未证明字段

按三向核对（规格语义、源码读写者、生成端口）列出字段观察范围；本层只对已导出端口负责，端口形状不构成需求。

| 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|
| robIdx_flag | 1 | `io_in/out_bits_robIdx_flag` | 比较谓词输入/输出 | 已导出 | — | 本层 | 可观察 |
| robIdx_value | 8 | `io_in/out_bits_robIdx_value[7:0]` | 比较谓词输入/输出 | 已导出 | — | 本层 | 可观察 |
| robIdx_isFormer | 1 | `io_in/out_bits_robIdx_isFormer` | 平局判定 | 已导出 | — | 本层 | 可观察 |
| exceptionVec 未导出位 | 推断至少 0..23（端口最大索引 23），其余 14 位未导出 | 仅导出 23,21,19,15,13,7,6,5,4,3 | 父级/消费者合同未提供 | 保留/未证明 | 需完整 bundle 字段与消费者合同确认 | 父级/完整 bundle 验证 | 不能宣称覆盖全部 exceptionVec |
| 其它 bundle 字段 | 未知（`gen` 为任意 Chisel Data，缺完整类型定义） | 仅生成端口导出字段 | 未知 | 保留/未证明 | 需设计方提供 `gen` 字段清单 | 父级/完整 bundle 验证 | 不能宣称完整 bundle 正确 |
| 有效输出载荷 | 151 位/路（已导出 bits 字段合计，不含 valid） | `io_out_bits_*` 全部字段 | 上层消费选中路 | 可观察 | — | 本层 | 可逐位比较 |

## 检查点方案与完成义务

所有检查点均针对纯组合 SelectOldest：有效观察相位为输入稳定、组合求值完成后的同一拍；无时钟沿、复位或握手完成沿。激励与比较均以真实导出端口为边界，独立语义以候选规则（inferred）或开放问题（open）标注；本阶段只确定方案，不把方案文本冒充已执行检查。

| 检查点 | 关联要求 | 合法刺激（端口压力域） | 观察字段与有效相位 | 独立比较规则 | 完成义务与残余 |
|---|---|---|---|---|---|
| C-VALID-OR | R-VALID-OR | 4 路 valid 16 种掩码，bits 可区分 | 组合稳定同拍：io_out_valid + 输入 valid 快照 | 独立逻辑或公式逐样本比较 | 16 样本均比较、未比较=0 |
| C-PAIR | R-SELECT-PAIR | (0,1)/(2,3) 仅左/仅右/均有效（谓词真/假）/均无效，另一对全无效；唯一有效对 | 组合稳定同拍：io_out_valid + io_out_bits_* 选中索引 | 独立成对选择模型按 valid 优先与谓词 | 情形逐项比较；左对全无效内部选路不可观察，列残余 |
| C-COMPARE | R-COMPARE | 成对有效覆盖 flag 同/异 × value 小/等/大 × isFormer 0/1；合法域待确认 | 组合稳定同拍：io_out_bits_* 身份字段（vaddr/gpaddr） | 独立参考模型按候选谓词判定 A/B | 各组合均比较；谓词保持 inferred |
| C-TIE | R-TIE | 两路/四路 robIdx 三元组全相等，其它 payload 区分索引 | 组合稳定同拍：io_out_bits_* 选中索引 | 候选平局规则（2 路取右、4 路最高索引） | 两路/四路均比较；合同确认前 inferred |
| C-TREE | R-TREE | 4 路有效互异覆盖各索引最老；仅左组/仅右组有效 | 组合稳定同拍：io_out_valid + io_out_bits_* | 独立 4 路选择模型比较索引与 robIdx 三元组 | 每个索引与组边界均比较 |
| C-PAYLOAD | R-PAYLOAD | 至少一路有效（优先 4 路均有效），各字段互异 | 组合稳定同拍：io_out_bits_* 全部 151 位 | 独立模型选中路同名字段逐位比较 151 位 | 151 位逐位比较、无未比较位 |
| C-INVALID-BITS | R-INVALID-BITS | 4 路 valid 全 0，in_3 bits 与其它路不同 | 组合稳定同拍：io_out_valid + io_out_bits_* | 独立 OR 公式核对 valid=0；bits 仅记录观察 | bits 语义 open，待合同确认，不计 checked |
| C-INTERFACE | R-INTERFACE | 无时钟/复位/握手，仅改变组合输入 | 端口清单 + 每组输入稳定同拍输出 | 核对无 clock/reset/ready、输出无历史保持 | 端口与连续输入观察均执行；不证明行为正确性 |
| C-OBS-EXCEPTION | R-OBS-EXCEPTION | 不适用（未导出位无端口） | 生成端口清单仅 10 位 exceptionVec | 确认未导出位无端口、本层不比较 | 保持 open，父级/完整 bundle 承接 |
| C-OBS-OTHER | R-OBS-OTHER | 待完整 bundle 类型确认后补充 | 仅生成端口清单 | 待 gen 类型/字段清单确认 | 保持 open，不计 checked |
| C-LEGAL-DOMAIN | R-LEGAL-DOMAIN | 待 producer 合同确认合法域 | 待合同确认后定义 | 待明确生产可达域与端口压力域后定义 | 保持 open，不以端口全空间冒充合法域 |

## 覆盖目标

- 功能覆盖：后续阶段为每个 active 场景/检查点建立有语义的覆盖组与覆盖点，默认目标为 `guide_doc/ut_coverage.md` 规定的 100%；至少覆盖有效输入掩码、成对比较结果（flag 异同、value 大小/相等、isFormer 组合）、每路获胜与字段逐位传播、全无效输出。覆盖 bin 必须来自真实采样并与独立比较绑定，不能用标签或命中代替检查。
- 原生覆盖：`ut_line_coverage=true`，按 `ut_native_coverage_thresholds=default` 目标为行 90%、分支 90%、翻转 90%；所有已采集零点逐项复核处置（gap/justified/optional 需独立依据），不以删 bin、降目标或扩大排除取得绿色。
- 尚未达到的目标保持 gap/未证明，不提前宣称通过。

## 退出约定与待确认项

- 本轮为完整配置工作流（full configured scope），交付要求是**验证报告**：报告已验证的行为、通过/失败用例、未测范围与残余，以及可复现的测试记录位置（`ut_project/results/`）。用户指令为“Report verified outcomes and limitations”，未明确要求“全部硬件验收通过”作为交付前提；因此允许在如实披露未完成范围的前提下报告交付，但报告不得把未验证/失败/推断项写成 PASS。
- **硬件验收通过**的判定标准另行约定：需要全部 active 场景真实执行并通过、独立 oracle 有依据、功能覆盖达标、原生覆盖达标或零点有独立依据处置、无未关闭必验缺口。由于当前 `documents: {}` 且 `derive` 模式，所有要求只能是 inferred/open，**在没有用户提供独立规格前不能宣称硬件验收通过**，最终摘要会保持 INCOMPLETE/限制披露。
- 需用户确认的关键条件（未确认前按候选语义推进环境与用例，结论保持 inferred/open）：
  1. `robIdx` 比较规则（含 flag 不同时 `valueA >= valueB`、相等时 `isFormerA & ~isFormerB` 的平局）是否符合设计合同；
  2. 相同 `robIdx` 且相同 `isFormer` 的平局默认取右侧（最高索引）是否允许/要求；
  3. `io_out_valid=0` 时 `io_out_bits` 是否视为无关项；
  4. 真实 producer 对 `robIdx` 窗口/唯一性、`isFormer` 的合法域约束，以及端口压力场景是否纳入验收；
  5. 是否要求硬件验收通过（需要提供独立确认的需求/设计规格），或接受带限制披露的报告交付。

## 规格复核记录

### 核对范围与来源一致性

- 本次资料模式为 `derive`，`documents: {}`，没有可逐物理行审阅的登记输入文档；3.4.1 逐行映射不适用、未补造逐行映射，仅保留输入盘点与源码/RTL 指纹核对。
- 对照 `SelectOldest/SelectOldest.sv` 全文（L1-L206）与 `SelectOldest/MemCommon.scala` 的 `SelectOldest` 模板（L195-L234）核对：行为族 5 个、requirements 11 条、checkpoints 11 个逐一配对，无未归属要求、无悬空引用。
- 端口核对：4 路输入各含 valid + 151 位导出 bits，输出 valid + 151 位 bits；无 clock/reset/ready。`exceptionVec` 仅导出 23,21,19,15,13,7,6,5,4,3 共 10 位，四路输入与输出同构（输入首路 L7-L16，输出 L83-L92）；未导出位保持 open。
- 比较谓词核对：`_GEN`/`_GEN_0`/`_GEN_1` 三处使用同一谓词（L100-L107、L115-L122、L130-L137）；R-COMPARE/C-COMPARE 的候选表达式与三处一致，R-TIE 的平局取右与全相等取索引 3 与 RTL 一致（保持 inferred）。
- 来源核对：所有 requirement 的 source 均指向真实存在的工作区 RTL/源码行段；草稿文档 `SelectOldest/design__select_oldest.md`、`SelectOldest/verification__select_oldest.md` 未登记为独立输入，仅列作未分类线索，不作为 confirmed 依据。

### 实际修正

- 修正载荷位宽：导出 bits 字段合计 151 位（不含 valid，含 valid 的每路输入共 152 位），同步更新 R-PAYLOAD、C-PAYLOAD、观察精度表与检查点正文。
- 修正 R-SELECT-PAIR/C-PAIR：明确左对 (0,1) 全无效时内部选路不经顶层输出，不作为可判定承诺，列为残余。
- 新增“未分类来源与留项”和“检查点方案与完成义务”，明确开放项与完成义务。
- 更新责任边界中组合选择状态为已建立行为组与检查点方案（inferred/open）。

### 待确认项（保持 inferred/open）

1. `robIdx` 比较谓词（含 flag 不同时 `valueA >= valueB`、相等时 `isFormerA & ~isFormerB`）是否符合设计合同；
2. 平局默认取右/最高索引是否符合设计合同；
3. `io_out_valid=0` 时 `io_out_bits_*` 是否无关项（R-INVALID-BITS 当前仅记录观察，不计 checked）；
4. producer 合法输入域（robIdx 窗口/唯一性、isFormer 约束、端口压力是否纳入验收）；
5. 未导出 `exceptionVec` 位及其它 bundle 字段的完整类型与消费者合同，由父级/完整 bundle 验证承接；
6. 两份草稿文档需评审为正式独立规格后才可升级为 confirmed 依据；当前不宣称硬件验收通过。

## 结构化合同

```yaml
kind: design
dut: SelectOldest
behavior_groups:
- id: G-VALID
  behavior: 4 路有效掩码归约、成对选择与折半选择树
  source: SelectOldest/SelectOldest.sv#L100-L138
  responsibility: 本层 SelectOldest 组合选择；上层负责产生合法输入与消费输出
  requirements:
  - R-VALID-OR
  - R-SELECT-PAIR
  - R-TREE
- id: G-COMPARE
  behavior: robIdx 比较谓词与平局方向
  source: SelectOldest/SelectOldest.sv#L100-L107
  responsibility: 本层比较函数；模板 f 由上层注入，规范语义待设计方确认
  requirements:
  - R-COMPARE
  - R-TIE
- id: G-PAYLOAD
  behavior: 选中路载荷字段原样传播与观察精度
  source: SelectOldest/SelectOldest.sv#L109-L204
  responsibility: 本层透传已导出字段；未导出字段由父级/完整 bundle 验证承接
  requirements:
  - R-PAYLOAD
  - R-OBS-EXCEPTION
  - R-OBS-OTHER
- id: G-INTERFACE
  behavior: 纯组合接口、无时钟/复位/握手与无效拍行为
  source: SelectOldest/SelectOldest.sv#L2-L98
  responsibility: 本层无时钟/复位/握手端口；上层负责时序与复位
  requirements:
  - R-INTERFACE
  - R-INVALID-BITS
- id: G-LEGAL-DOMAIN
  behavior: 输入合法域与生产者约束
  source: SelectOldest/MemCommon.scala#L195-L234
  responsibility: 本层未定义 producer 约束；需上游合同确认
  requirements:
  - R-LEGAL-DOMAIN
requirements:
- id: R-VALID-OR
  statement: 输出有效 io_out_valid 等于 4 路输入 io_in_0..3_valid 的逻辑或；任一路有效时输出有效，全部无效时输出无效
  precondition: 输入按端口驱动；模块为纯组合，无时钟/复位前提
  observation: 组合输入稳定后采样 io_out_valid 与 io_in_<i>_valid
  timing: 组合关系，同一拍随输入变化即时生效，无保持或握手时序
  source: SelectOldest/SelectOldest.sv#L100-L138
  basis: inferred
  next_action: 请设计方/规格负责人提供独立接口合同确认输出 valid 语义；当前仅由生成 RTL 与模板推断
- id: R-SELECT-PAIR
  statement: 成对选择器 (0,1) 与 (2,3)：仅左路有效选左路，仅右路有效选右路；两路均有效按 isOlder 谓词为真选左、为假选右。当该对是唯一有有效输入的对时，输出选中该对内的有效路；两路均无效时该对输出 valid=0（生成
    RTL 中内部取右路，但左对全无效的内部取值在本层顶层输出不可观察，不作为本层可判定承诺）
  precondition: 输入按端口驱动；成对分组固定为 (0,1) 与 (2,3)
  observation: 通过 io_out_valid 与 io_out_bits_* 区分最终选中路；对 (0,1) 全无效时内部右路取值不经顶层输出，仅记录实现观察
  timing: 组合，同一拍
  source: SelectOldest/SelectOldest.sv#L100-L138
  basis: inferred
  next_action: 需独立规格确认折半分组结构与成对选择规则
- id: R-COMPARE
  statement: 两路均有效时 isOlder(A,B) 候选谓词为 (flagA ^ flagB ^ (valueA < valueB)) | ((flagA == flagB) & (valueA == valueB) & isFormerA
    & ~isFormerB)；flag 相同时比较 value（小于为左老），flag 不同时 valueA >= valueB 为左老；flag 与 value 均相等时由 isFormerA & ~isFormerB 决定
  precondition: 两路均有效且 robIdx 三元组非完全平局
  observation: 通过两路可区分载荷字段观察最终选中 A 还是 B
  timing: 组合，同一拍
  source: SelectOldest/SelectOldest.sv#L100-L107
  basis: inferred
  next_action: 请设计方确认该比较谓词（含 flag 不同时 valueA >= valueB 与 isFormer 平局项）是否符合设计合同；未确认前仅作候选语义
- id: R-TIE
  statement: 两路 (flag,value,isFormer) 三元组完全相等时 isOlder 谓词为假，成对选择器取右路；4 路树中左组胜者与右组胜者三元组相等时取右组胜者，因此全相等时取最高索引 3
  precondition: 两路或多路有效且 robIdx 三元组完全相等
  observation: 通过非 robIdx 载荷字段区分选中路身份，采样 io_out_bits_*
  timing: 组合，同一拍
  source: SelectOldest/SelectOldest.sv#L100-L138
  basis: inferred
  next_action: 平局默认方向（取右/最高索引）是否符合设计合同需设计方确认
- id: R-TREE
  statement: 4 路选择按固定折半树完成：先对 (0,1) 与 (2,3) 成对选择，再对两个组胜者做同样的成对选择；两路组胜者均有效时按同一 isOlder 谓词取左或右
  precondition: 4 路输入 valid 掩码任意、bits 任意
  observation: 采样 io_out_valid 与 io_out_bits_*，对照各索引获胜的可区分载荷
  timing: 组合，同一拍
  source: SelectOldest/MemCommon.scala#L204-L232
  basis: inferred
  next_action: 需独立规格确认选择树拓扑与模板递归折半语义
- id: R-PAYLOAD
  statement: 输出有效时 io_out_bits_* 的每个已导出字段逐位等于被选中路的同名字段，无混合、截断或取反；字段为 robIdx_flag、robIdx_value[7:0]、robIdx_isFormer、exceptionVec_{23,21,19,15,13,7,6,5,4,3}、vaddr[63:0]、vaNeedExt、isHyper、gpaddr[63:0]、isForVSnonLeafPTE，共
    151 位（不含 valid；含 valid 的每路输入共 152 位）
  precondition: 至少一路有效且选中路由独立参考模型确定
  observation: 采样全部导出输出字段并与输入记录中选中路字段逐位比较
  timing: 组合，同一拍
  source: SelectOldest/SelectOldest.sv#L109-L204
  basis: inferred
  next_action: 需独立端口/字段合同确认导出字段集合与位宽；当前依据为生成 RTL 端口清单
- id: R-INVALID-BITS
  statement: 4 路输入全部无效时 io_out_valid=0；生成 RTL 中 io_out_bits_* 仍由右侧兜底路 io_in_3_bits_* 驱动；无效输出时 bits 是否为无关项尚未确认
  precondition: 4 路 valid 全为 0
  observation: 采样 io_out_valid=0 与 io_out_bits_*（可与 io_in_3_bits_* 对比）
  timing: 组合，同一拍
  source: SelectOldest/SelectOldest.sv#L100-L138
  basis: open
  next_action: 请设计方确认 io_out_valid=0 时 io_out_bits_* 是否为无关项；确认前不把兜底路数据当作已确认功能要求
- id: R-INTERFACE
  statement: 模块为纯组合选择器，无 clock、reset 或 ready 端口，无内部时序状态；不承担复位、背压、flush/redirect 或握手完成义务
  precondition: 不适用（结构性事实，无时钟/复位）
  observation: 核对生成端口清单无 clock/reset/ready；连续输入下输出仅随当前输入变化
  timing: 输出仅由当前输入组合决定，无时钟沿语义
  source: SelectOldest/SelectOldest.sv#L2-L98
  basis: inferred
  next_action: 请接口负责人确认该实例不要求时钟/复位/握手端口；当前仅由生成 RTL 与模板端口推断
- id: R-OBS-EXCEPTION
  statement: 生成端口只导出 10 个 exceptionVec 位（23,21,19,15,13,7,6,5,4,3）；推断 exceptionVec 至少覆盖 0..23，未导出位（22,20,18,17,16,14,12,11,10,9,8,2,1,0）在本层不可观察，不能宣称其正确性
  precondition: 不适用（观察精度限制）
  observation: 生成端口清单仅含上述 10 位，未导出位无端口
  timing: 不适用
  source: SelectOldest/SelectOldest.sv#L7-L16
  basis: open
  next_action: 请设计方/上层提供完整 bundle 字段与消费者合同，确认未导出位是否需要本层保证，并由父级/完整 bundle 验证承接
- id: R-OBS-OTHER
  statement: 源码模板 gen 为任意 Chisel Data，本层输入资料未给出完整 bundle 类型定义；生成端口之外是否还有其它字段无法从现有资料确认，本层不宣称覆盖
  precondition: 不适用（资料缺口）
  observation: 仅能核对生成端口清单；无完整 bundle 源码或文档
  timing: 不适用
  source: SelectOldest/MemCommon.scala#L195-L234
  basis: open
  next_action: 请设计方提供完整 gen 类型/字段清单及消费者合同，确认是否有未导出字段需本层负责
- id: R-LEGAL-DOMAIN
  statement: 端口语法上任意 valid/bits 组合均可驱动；真实生产者对 robIdx 合法窗口/唯一性、isFormer 何时置位、同拍多路 robIdx 能否相等、无效路 bits 是否有约束未在现有资料中定义；生产可达域与端口压力域需分开记录
  precondition: 不适用（合法域待定义）
  observation: 不适用；需上游 producer 合同
  timing: 不适用
  source: SelectOldest/MemCommon.scala#L195-L234
  basis: open
  next_action: 请上游 producer/设计负责人提供合法输入域与 isFormer/robIdx 约束合同，明确哪些端口压力组合纳入验收
checkpoints:
- id: C-VALID-OR
  requirement: R-VALID-OR
  stimulus: 遍历 4 路 io_in_<i>_valid 的 16 种掩码组合（0x0..0xF），各路 bits 取可区分非零值；样本属于端口压力域，producer 可达性待 R-LEGAL-DOMAIN 确认
  observation: 纯组合无时钟；输入在同一拍稳定后（组合求值完成当拍）采样 io_out_valid 与 io_in_<i>_valid 快照
  comparison: 与独立逻辑或公式 expected=OR(io_in_0..3_valid) 逐样本比较 io_out_valid；完成义务为 16 种组合全部执行且每样本完成一次比较、未比较=0，差异保留 FAIL
- id: C-PAIR
  requirement: R-SELECT-PAIR
  stimulus: 对 (0,1) 与 (2,3) 两对分别构造仅左有效、仅右有效、两路均有效（isOlder 真/假各一）、两路均无效情形，另一对置为全无效；另覆盖某对为唯一有效对的顶层选择；合法域按端口压力记录
  observation: 纯组合、输入稳定后的同拍采样 io_out_valid 与 io_out_bits_* 全部导出字段，以可区分字段识别顶层选中索引；左对全无效的内部右路取值不经顶层输出，不采样也不比较
  comparison: 与独立成对选择模型（valid 优先、两路有效按 isOlder 谓词）比较顶层选中索引与 io_out_valid；完成义务为上述情形逐项执行并比较，不可观察的内部选路登记为残余而非 checked
- id: C-COMPARE
  requirement: R-COMPARE
  stimulus: 构造成对有效输入覆盖 robIdx flag 相同/不同 × value 小于/等于/大于 × isFormer 0/1 组合，非 robIdx 载荷可区分以识别 A/B；含 flag 不同且 value 相等的端口压力组合，合法域待
    R-LEGAL-DOMAIN 确认
  observation: 纯组合、输入稳定后的同拍采样 io_out_valid 与 io_out_bits_* 身份字段（vaddr/gpaddr 等可区分字段）
  comparison: 与独立参考模型按候选谓词 (flagA ^ flagB ^ (valueA < valueB)) | ((flagA == flagB) & (valueA == valueB) & isFormerA & ~isFormerB)
    判定选中 A/B；完成义务为各组合均执行并比较，谓词保持 inferred，未获独立合同前不宣称已确认 PASS
- id: C-TIE
  requirement: R-TIE
  stimulus: 两路及四路 robIdx (flag,value,isFormer) 三元组完全相等，同时用其它 payload 字段（如 vaddr、gpaddr）区分各路索引；合法域按端口压力记录
  observation: 纯组合、输入稳定后的同拍采样 io_out_valid 与 io_out_bits_*，由可区分字段识别选中索引
  comparison: 与候选平局规则（2 路取右、4 路取最高索引 3）比较选中索引；完成义务为两路与四路平局样本均执行并比较，合同确认前保持 inferred
- id: C-TREE
  requirement: R-TREE
  stimulus: 4 路有效且 robIdx 互异覆盖索引 0/1/2/3 各为最老，以及仅左组 (0,1) 或仅右组 (2,3) 有效和两组不同 valid 组合；合法域按端口压力记录
  observation: 纯组合、输入稳定后的同拍采样 io_out_valid 与 io_out_bits_*，用可区分载荷识别最终选中索引
  comparison: 与独立 4 路选择模型（先 (0,1)/(2,3) 成对选择再比较组胜者）比较选中索引、io_out_valid 与输出 robIdx 三元组；完成义务为每个索引获胜与组选择边界均执行并比较
- id: C-PAYLOAD
  requirement: R-PAYLOAD
  stimulus: 至少一路有效且优先覆盖 4 路均有效，每路各字段取互异值，使 vaddr/gpaddr 64 位、exceptionVec 10 位、robIdx 三元组与单比特标志任一字段混合/截断/取反都可区分
  observation: 纯组合、输入稳定后的同拍采样 io_out_bits_* 全部 151 位导出字段（不含 io_out_valid），并保留输入记录与选中路快照
  comparison: 与独立参考模型选中路的同名字段逐位比较全部 151 位；完成义务为 151 位每位均完成比较且无未比较位，失败保留具体字段与位位置
- id: C-INVALID-BITS
  requirement: R-INVALID-BITS
  stimulus: 4 路 valid 全为 0，且 io_in_3_bits_* 与其它路 bits 取不同可区分值
  observation: 纯组合、输入稳定后的同拍采样 io_out_valid 与 io_out_bits_*
  comparison: 先按独立 OR 公式核对 io_out_valid=0；io_out_bits_* 与 io_in_3_bits_* 的兜底关系当前仅记录观察，待 R-INVALID-BITS 合同确认后才作为需求比较；未确认前保持
    open 不计 checked
- id: C-INTERFACE
  requirement: R-INTERFACE
  stimulus: 不施加时钟/复位/握手激励，仅改变组合输入（至少两组不同输入）观察输出响应
  observation: 核对生成端口清单无 clock/reset/ready，并在每组输入稳定后的同拍采样输出
  comparison: 核对端口清单并验证纯组合无历史保持（相同输入重复求值输出一致、输出只随当前输入变化）；完成义务为端口核对与连续输入观察均执行，不把结构推断当作行为正确性证明
- id: C-OBS-EXCEPTION
  requirement: R-OBS-EXCEPTION
  stimulus: 不适用（未导出 exceptionVec 位无端口，不可驱动或观察）
  observation: 生成端口清单仅含 exceptionVec 23,21,19,15,13,7,6,5,4,3 共 10 位
  comparison: 确认未导出位无端口且本层不纳入比较；保持 open，需完整 bundle 字段与消费者合同后由父级/完整 bundle 验证承接，不得标记 checked 或 PASS
- id: C-OBS-OTHER
  requirement: R-OBS-OTHER
  stimulus: 待完整 bundle 类型确认后补充
  observation: 当前仅生成端口清单，无完整 gen 类型定义
  comparison: 待设计方提供完整 gen 类型/字段清单后确认是否有未导出字段需本层检查；保持 open，不计 checked
- id: C-LEGAL-DOMAIN
  requirement: R-LEGAL-DOMAIN
  stimulus: 待 producer 合同确认合法输入域；当前端口压力样本仅作为语法合法激励并标注非生产可达确认
  observation: 待 producer 合同确认后定义可观察约束检查
  comparison: 待上游合同明确生产可达域与端口压力域后再定义独立比较；保持 open，不得以端口全空间冒充合法域
```
