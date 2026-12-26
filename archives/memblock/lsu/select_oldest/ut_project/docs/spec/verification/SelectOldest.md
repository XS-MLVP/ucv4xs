
# SelectOldest 验证规格

## 范围、来源与依据状态

本文件针对生成 RTL 顶层 `SelectOldest`（逻辑身份 `lsu/select_oldest`，固定参数实例 `numIn=4`）维护行为等价类、类别 × 结果域矩阵、场景与完成义务。设计要求与检查点见 `ut_project/docs/spec/design/SelectOldest.md`；本轮资料模式为 `derive`，`UTProject(action="inspect")` 返回 `documents: {}`，没有登记独立输入文档，因此所有 expected 与 oracle 均为从生成 RTL/源码候选语义推断的 `inferred` 或尚未确定的 `open`，不能作为独立正确性证明，也不能据此宣称硬件验收通过。

本阶段只登记计划（`planned`）、缺口（`gap`）、不适用（`na`）与出域（`out-of-domain`），不填写任何尚未执行的 pass/fail。实际结果由后续同轮运行与报告给出；`planned` 不是 PASS。

| 项目 | 内容 | 依据状态 |
|---|---|---|
| 受验 DUT | 生成 RTL `SelectOldest`，`numIn=4`，SHA-256 `dcf32d48ce42212cfb85aa4154d6a142c152a59eacfa527ca4ff3f4d5e7bd237` | 输入盘点 |
| 源码模板 | `SelectOldest/MemCommon.scala` 的 `class SelectOldest`（L195-L234），SHA-256 `3edb949f60c7028a9fa813ffc3acd1b1840d44da10aaaea10641262c443fad47` | 输入盘点 |
| 设计规格 | `ut_project/docs/spec/design/SelectOldest.md`（11 条 requirements、11 个 checkpoints、5 个 behavior_groups） | 本轮候选规格 |
| 独立输入文档 | 无（`documents: {}`，`derive` 模式） | 缺少独立依据 |

## 硬件事务描述与采样约定

`SelectOldest` 是纯组合 4 选 1 选择器，没有 `clock`、`reset` 或 `ready` 端口，没有内部时序状态，也不承担复位、背压、flush/redirect 或握手完成义务。以下场景均以真实端口事务描述：

- **生产者与端口**：上游 producer 在 DUT 端口 `io_in_0`..`io_in_3` 上驱动每路的 `io_in_<i>_valid`（1 位）与 `io_in_<i>_bits_*`（151 位导出字段）。单元测试中由测试平台代驱这些端口，只表示 producer 的接口角色，不把上游整机行为或测试 API 名称当作本层信号或观察。
- **前态与生效条件**：本层无历史状态；唯一前态是当前拍的端口输入。输入在采样前保持稳定并完成组合求值；不存在时钟沿、复位沿或握手接受沿。
- **接收端与检查时点**：接收端为上层消费者，在输入稳定、组合求值完成后的同一拍读取 `io_out_valid` 与 `io_out_bits_*`（151 位导出字段）。所有 lane 输入快照与输出快照必须同拍保存；比较发生在组合稳定之后，不虚构时钟沿或握手。
- **传播类型**：全部场景为组合传播（valid 掩码、选择树、比较谓词与载荷传播均随当前输入即时生效），无单周期事件保持或握手保持语义。
- **禁止副作用**：输出只由当前输入决定，不得依赖历史输入或保持旧值；不得修改输入；不得把未选中 lane 的字段混入输出；不得对未导出字段或无效拍 bits 作出未经确认的断言。

## 事务 API 合同与最小合法事务

本阶段在 `ut_project/testbenches/selectoldest/env/agent.py`、`transactions.py` 提供事务级 API，测试只调用环境 API，不直接写物理引脚，也不为本无时钟组合 DUT 构造 `Execution`/额外 `Step`。API 将组合事务的发射、接受、响应与结束显式区分：

| 阶段 | API 入口 | 语义与检查点 | 失败处理 |
|---|---|---|---|
| 请求发射 | `env.emit(request)`（`submit` 内部调用） | `SelectVector`/`LaneRequest` 在写引脚前校验：恰好 4 路、每路含 `valid` 与全部 151 个导出字段、字段宽度合法、`valid∈{0,1}`；未知/缺失字段或越界立即 `PayloadEncodingError`，不补零；通过唯一 driver claim 原子写入四路输入 | 校验失败不写任何引脚；上一笔已发射但未捕获响应时拒绝新发射/复位/观察，避免覆盖未取回响应 |
| 请求接受 | `env.accept(handle)` | 纯组合 DUT 无 `clock`/`reset`/`ready` 握手，接受定义为完整四路向量发射后 `RefreshComb` 组合稳定完成；不存在待处理队列或等待沿，不接受“延长等待”冒充接受 | 未发射即接受或重复接受报错 |
| 响应 | `env.response(handle)` / `env.response_of(handle)` | 接受后同拍采集不可变 `SelectResponse`（`io_out_valid` + 151 位 `io_out_bits_*` 快照），不是活引脚视图 | 未接受读取响应报错；响应快照写入覆盖与对照 |
| 结束 | `env.complete(handle, expected=None)` / `env.finish()` | `complete` 用独立 expected（调用方固定答案/性质或候选模型 `model.expected_from_inputs`）比较响应并解除该笔义务；`finish(require_all_checked=True)` 要求无 outstanding 事务且 `applied_samples == checked_samples`，随后释放 driver/monitor 所有权；不自动补响应、复位或发出新请求 | 存在已发射未接受、已接受未响应或已响应未比较的事务时 `finish` 报 `completion obligation`，保留原始 FAIL |

**最小合法事务与前态（供后续基础 API 测试使用）**：

- 前态：本层无历史状态；初始由 `env.reset()` 将全部输入驱动为 idle 0 并完成一次组合求值。
- 最小合法事务：一个完整的 4 路端口向量，仅 lane 0 `valid=1`、其余 lane `valid=0`，每路包含 `valid` 与全部 151 个导出字段且取可区分值（如 `robIdx_flag=0, robIdx_value=0x10, robIdx_isFormer=0, exceptionVec_23=1, vaddr=0x1000, vaNeedExt=1, gpaddr=0x2000, isForVSnonLeafPTE=1`），其余 lane 字段取不同值标识索引。该事务属于**端口语法合法/端口压力域**，producer 可达性仍为 `open`（S-LEGAL-DOMAIN），不冒充生产可达。
- 独立判据（不读取实际输出生成 expected）：(1) 候选独立模型 `model.expected_from_inputs`（`inferred`，来源 R-VALID-OR/R-SELECT-PAIR/R-TREE/R-PAYLOAD）从请求输入给出 `valid=1, selected_index=0` 与 lane 0 的 151 位期望；(2) 简单固定性质：唯一有效 lane 直接透传，`io_out_valid=1` 且 `io_out_bits_*` 逐字段等于 lane 0 输入；(3) 全无效最小事务的独立 OR 性质：四路 `valid=0` 时 `io_out_valid=0`，`io_out_bits_*` 依据 R-INVALID-BITS（`open`）只记录观察、不比较。关闭可选模型阶段（`ut_reference_model=false`）不取消上述独立 expected。
- 终态合同与残余：组合 DUT 无握手完成沿、无跨拍 outstanding；本层完成义务是每笔已发射事务完成一次同拍响应比较且无未结事务。producer 合法域、同拍相等 `robIdx` 可达性、全无效拍 `io_out_bits` 语义、未导出 `exceptionVec` 14 位与其它 bundle 字段、左对全无效内部选路仍保持 `gap`/`open`/残余，不因基础 API 可用而关闭。

## 行为等价类与来源映射

纯组合 DUT 的“历史”维度退化为当前拍输入组合与“输出不得依赖历史输入”的组合性质；下表的等价类按行为族与响应结果域划分，并给出可区分正误的样本差异。断言/nodeid 在后续实现与运行阶段绑定，当前不伪造结果。

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/nodeid | 状态 |
|---|---|---|---|---|---|
| C-MASK | 当前拍 4 路 valid 掩码任意（端口压力域，16 种掩码），无历史状态 | valid 归约只取决于 4 位掩码，16 种可穷举；与具体 payload 无关 | 正确为 OR(valid)；错误算法如 AND、忽略某一路在对应掩码上产生不同 io_out_valid | 待实现阶段绑定 | planned |
| C-PAIR | 仅一个成对分组 (0,1) 或 (2,3) 有有效输入；成对情形为仅左/仅右/双有效谓词真/双有效谓词假/双无效 | 两对结构同构；唯一有效对可直接观察顶层选择；双无效时顶层输出 valid=0 | 正确按 valid 优先再按 isOlder；错误如恒选左/恒选右/忽略 valid 产生不同选中索引或 valid | 待实现阶段绑定 | planned |
| C-COMPARE | 两路均有效，robIdx 三元组非完全平局；flag 同/异 × value 小/等/大 × isFormer 00/01/10/11 | 谓词只依赖两路 robIdx 三元组；按关系类别合并，边界值单列；flag 不同且 value 相等单独标为端口压力 | 正确按候选谓词；错误 E1 忽略 flag、E2 在 flag 异 value 等处用严格大于、E3 忽略 isFormer 项均在对应类产生不同选中路 | 待实现阶段绑定 | planned |
| C-TIE | 两路或多路有效且 robIdx 三元组完全相等；两路、跨组两路、四路均覆盖 | 平局方向只取决于树位置与相等关系；用非 robIdx 字段区分索引 | 正确取右/最高有效索引；错误 E4 取左/最低索引产生不同选中索引 | 待实现阶段绑定 | planned |
| C-TREE | 4 路有效且 robIdx 互异，覆盖索引 0/1/2/3 各为最老；另覆盖仅左组、仅右组与组边界 | 选择树拓扑固定为 (0,1)、(2,3) 再比较组胜者；各索引获胜与组边界可分别区分 | 正确按折半树；错误如线性顺序、错误分组或只比较部分 lane 在不同索引获胜样本上不同 | 待实现阶段绑定 | planned |
| C-PAYLOAD | 至少一路有效，优先四路均有效；四路各字段取互异值并覆盖边界位型 | 载荷传播是选中索引条件下的逐位恒等；按字段类型与位边界拆分样本，不要求 151 位全笛卡尔积 | 正确 151 位逐位等于选中 lane；错误 E5 相邻 lane 混合、取反、截断或位序错位可被具体位位置区分 | 待实现阶段绑定 | planned |
| C-INVALID | 4 路 valid 全 0，in_3 bits 与其它 lane 互异 | 全无效是唯一 valid 结果域；io_out_valid=0 可判定，io_out_bits 语义 open | 正确 io_out_valid=0；错误如忽略全零仍输出某 lane 有效可区分；bits 当前无独立判据 | 待实现阶段绑定 | planned/gap（bits 为 gap） |
| C-INTERFACE | 无时钟/复位/握手，仅改变组合输入；相同输入重复求值与输入切换 | 结构事实与组合无历史性质单独成类；不证明功能正确性 | 正确输出只随当前输入变化且重复一致；错误如存在锁存/历史保持可在重复或切换样本区分 | 待实现阶段绑定 | planned |
| C-OBS | 生成端口清单；未导出 exceptionVec 位与其它 bundle 字段 | 观察精度限制单独成类，不能由现有端口比较关闭 | 无本层可观察差异；需完整 bundle 字段与消费者合同后由父级承接 | 无 | gap |
| C-LEGAL | 真实 producer 的 robIdx 窗口/唯一性、isFormer 置位、同拍相等 robIdx 可达性、无效路 bits 约束 | 生产可达域与端口压力域必须分开，不能用端口全空间冒充合法域 | 无独立判据；缺 producer 合同 | 无 | gap |

### 大输入空间与定向/抽样理由

完整端口输入空间为 `2^(4×152)`（含 valid 共 608 位/拍），不可能也不要求全笛卡尔积。本规格采用等价类定向覆盖：

1. valid 掩码只有 16 种，直接穷举（C-MASK）。
2. 比较谓词只依赖两路 robIdx 三元组（1+8+1 位），按 flag 关系（2）× value 关系（3）× isFormer 组合（4）与 value 边界值（0x00/0x01/0x7F/0x80/0xFE/0xFF）定向覆盖（C-COMPARE），不展开全部 1024×1024 三元组对。
3. 选择树只取决于 valid 掩码、各 lane 三元组与两两比较结果；4 个获胜索引与组边界足够区分拓扑错误（C-TREE/C-PAIR/C-TIE）。
4. 载荷传播在选中索引确定后是逐位恒等；用互异字段与边界位型（全 0/全 1/交替/单比特走 1）覆盖每个导出字段与位边界，错误算法 E5 可区分（C-PAYLOAD）。
5. 未被上述定向样本枚举的输入组合属于残余；后续约束随机阶段可作为补充但不能替代上述定向等价类，且不能从族级 PASS 反推每个未枚举组合正确。

## 类别 × 结果域矩阵

结果域按本 DUT 适用项取：有效选中（正常完成）、全无效输出、平局判定、观察不足（未导出/缺类型）、合法域待确认与出域。`planned` 表示计划执行，不是 PASS；`gap` 写明缺什么与怎么补；`na` 与 `out-of-domain` 写明依据与承接方。

| 类别 × 结果域 | 有效选中（正常完成） | 全无效输出 | 平局判定 | 观察不足/未导出 | 合法域待确认 | 出域/不适用 |
|---|---|---|---|---|---|---|
| C-MASK（S-VALID-MASK） | planned：16 种掩码中非零掩码的 io_out_valid=1 | planned：掩码 0x0 的 io_out_valid=0 | na：valid 归约不涉及平局 | na：valid 无未导出位 | gap：掩码全空间的 producer 可达性见 S-LEGAL-DOMAIN | na：无时钟/复位/握手 |
| C-PAIR（S-PAIR-SELECT） | planned：唯一有效对内的成对选择与谓词真/假 | planned：两对均无效时 io_out_valid=0 | planned：双有效谓词假时取右路（属 C-TIE 覆盖） | na：左对全无效内部选路不经顶层输出 | gap：producer 合法域见 S-LEGAL-DOMAIN | na：无握手完成沿 |
| C-TREE（S-TREE-OLDEST） | planned：索引 0/1/2/3 各为最老及组边界 | planned：全无效由 S-VALID-MASK/S-INVALID-CYCLE 覆盖 | planned：组胜者平局取右组（S-TIE-RIGHT） | na：树内部中间线网不导出 | gap：producer 合法域见 S-LEGAL-DOMAIN | out-of-domain：其它 numIn/gen/f 实例 |
| C-COMPARE（S-COMPARE-PRED） | planned：flag 同异 × value 大小等 × isFormer 组合 | na：比较仅在双有效时进行 | planned：三元组相等由 S-TIE-RIGHT 覆盖 | na：比较输入字段全部导出 | gap：flag 不同且 value 相等的生产可达性未确认 | na：比较函数 f 由上层注入，规范语义待确认 |
| C-TIE（S-TIE-RIGHT） | planned：两路与四路全相等取右/最高有效索引 | na：平局仅多路有效时存在 | planned：两路取右、四路取 3、跨组取高索引 | na：用导出字段可区分索引 | gap：同拍多路相等 robIdx 生产可达性未确认 | na：无时钟/复位历史 |
| C-PAYLOAD（S-PAYLOAD-ALL、S-PAYLOAD-BOUNDARY） | planned：151 位导出字段逐位传播与边界位型 | gap：全无效时 io_out_bits 语义 open（S-INVALID-CYCLE） | na：载荷传播与平局规则正交 | gap：未导出 exceptionVec 14 位与其它 bundle 字段（S-OBS-EXCEPTION、S-OBS-OTHER） | gap：无效路 bits 约束未定义（S-LEGAL-DOMAIN） | na：完整 bundle 验证由父级承接 |
| C-INVALID（S-INVALID-CYCLE） | na：全无效无有效选中 | planned：io_out_valid=0 由独立 OR 公式核对 | na：无有效路可比较 | gap：io_out_bits 是否无关项待确认，当前仅记录观察 | gap：全无效输入的 producer 可达性见 S-LEGAL-DOMAIN | na：无握手/背压 |
| C-INTERFACE（S-INTERFACE-COMP） | planned：端口清单与纯组合同拍响应、无历史保持 | planned：全无效属于组合响应特例 | na：无时序状态 | na：接口结构无未导出端口 | gap：接口合同待独立确认 | out-of-domain：时钟/复位/背压/flush 由父级承接；X/Z 与毛刺为 na |
| C-OBS（S-OBS-EXCEPTION、S-OBS-OTHER） | gap：本层无端口可观察 | gap：本层无端口可观察 | na：无平局观察对象 | gap：未导出 exceptionVec 位与未知 bundle 字段需完整类型与消费者合同 | gap：消费者合同缺失 | out-of-domain：父级/完整 bundle 验证承接 |
| C-LEGAL（S-LEGAL-DOMAIN） | gap：producer 合法域未定义 | gap：producer 合法域未定义 | gap：同拍相等 robIdx 可达性未定义 | gap：无效路 bits 约束未定义 | gap：需上游 producer/设计负责人提供合同 | out-of-domain：端口压力域不等同生产合法域 |

## 场景与完成义务

每个场景只关联一个已声明 requirement，使用真实端口信号描述；独立 expected 与 oracle 均标注来源和依据状态。覆盖承接在正文说明，结构化 `scenarios` 与 `behavior_matrix` 记录在文末 YAML 块。

| 场景 ID | 需求 | 合法刺激与前态（端口事务） | 观察与检查时点 | 独立 expected / oracle | 完成义务 | 状态 |
|---|---|---|---|---|---|---|
| S-VALID-MASK | R-VALID-OR | producer 在 io_in_0..3 驱动 16 种 valid 掩码，bits 取互异值 | 输入稳定组合求值同拍采样 io_out_valid 与 4 路 valid 快照 | io_out_valid=OR(io_in_0..3_valid)；独立布尔 OR（inferred） | 16 种掩码全执行且每样本比较、未比较=0 | active |
| S-PAIR-SELECT | R-SELECT-PAIR | 仅 (0,1) 或仅 (2,3) 有效；对每组覆盖仅左/仅右/双有效谓词真/假/双无效 | 同拍采样 io_out_valid 与 io_out_bits_* 选中索引 | 独立成对选择模型（valid 优先、再按谓词）；R-SELECT-PAIR（inferred） | 各成对情形逐项执行比较；左对全无效内部选路为残余不比较 | active |
| S-TREE-OLDEST | R-TREE | 4 路有效 robIdx 互异覆盖索引 0..3 各为最老；仅左组/仅右组有效；组胜者谓词真/假 | 同拍采样 io_out_valid、选中索引与 robIdx 三元组 | 独立 4 路折半选择模型；R-TREE（inferred） | 每个索引获胜与组边界均执行比较 | active |
| S-COMPARE-PRED | R-COMPARE | 成对有效覆盖 flag 同异 × value 大小等 × isFormer 00/01/10/11 与 value 边界；含 flag 异 value 等端口压力样本 | 同拍采样 io_out_bits_* 身份字段（vaddr/gpaddr）识别选中 A/B | 独立谓词模型；R-COMPARE（inferred）；错误算法 E1/E2/E3 对照 | 各类组合均执行比较；flag 异 value 等生产可达性保持 gap | active |
| S-TIE-RIGHT | R-TIE | 两路、跨组两路与四路 robIdx 三元组全相等，非 robIdx 字段区分索引 | 同拍采样 io_out_bits_* 选中索引 | 候选平局规则取右/最高有效索引；R-TIE（inferred）；错误算法 E4 对照 | 两路与四路平局均执行比较；平局方向保持 inferred | active |
| S-PAYLOAD-ALL | R-PAYLOAD | 至少一路有效优先四路均有效，各导出字段互异 | 同拍采样 io_out_bits_* 全部 151 位 | 独立模型选中 lane 同名字段逐位比较；R-PAYLOAD（inferred）；错误算法 E5 对照 | 151 位每位完成比较、无未比较位 | active |
| S-PAYLOAD-BOUNDARY | R-PAYLOAD | 四路均有效下字段边界位型（全 0/全 1/交替/单比特走 1、value 边界） | 同拍采样 io_out_bits_* 全部 151 位 | 独立模型选中 lane 字段逐位比较；R-PAYLOAD（inferred）；E5 对照 | 每个导出字段覆盖 0/1 两态与位边界且全 151 位比较 | active |
| S-INVALID-CYCLE | R-INVALID-BITS | 四路 valid 全 0，in_3 bits 与其它 lane 互异 | 同拍采样 io_out_valid 与 io_out_bits_* | io_out_valid=0 用独立 OR（inferred）；bits 无独立依据（open）仅记录观察 | valid=0 比较完成；bits 不计 checked，待合同确认 | active |
| S-INTERFACE-COMP | R-INTERFACE | 无时钟/复位/握手；相同输入重复求值并切换至少两组组合输入 | 端口清单核对 + 每组输入稳定同拍采样输出 | 端口清单快照与组合响应性质（inferred） | 端口核对、重复与切换观察均执行；不证明功能正确性 | active |
| S-OBS-EXCEPTION | R-OBS-EXCEPTION | 不适用（未导出位无端口） | 核对生成端口清单仅 10 位 exceptionVec | 无独立 oracle；R-OBS-EXCEPTION（open） | 取得完整 bundle 合同后由父级承接补观察；当前 deferred | deferred |
| S-OBS-OTHER | R-OBS-OTHER | 不适用（缺完整 gen 类型定义） | 仅生成端口清单 | 无独立 oracle；R-OBS-OTHER（open） | 取得完整 gen 类型/字段清单后由父级承接；当前 deferred | deferred |
| S-LEGAL-DOMAIN | R-LEGAL-DOMAIN | 不适用（待 producer 合同定义合法域）；active 场景均为端口压力域 | 待合同确认后定义 | 无独立 oracle；R-LEGAL-DOMAIN（open） | 取得 producer 合同后区分生产可达域与端口压力域；当前 deferred | deferred |

### 需求到场景承接核对

| 需求 | 承接场景 | 场景状态 | 说明 |
|---|---|---|---|
| R-VALID-OR | S-VALID-MASK | active | 16 种掩码穷举比较 io_out_valid |
| R-SELECT-PAIR | S-PAIR-SELECT | active | 成对选择情形逐项比较；内部不可观察选路登记残余 |
| R-TREE | S-TREE-OLDEST | active | 索引获胜与组边界比较 |
| R-COMPARE | S-COMPARE-PRED | active | 谓词类别与边界比较；端口压力合法性 gap |
| R-TIE | S-TIE-RIGHT | active | 两路与四路平局方向比较；生产可达性 gap |
| R-PAYLOAD | S-PAYLOAD-ALL、S-PAYLOAD-BOUNDARY | active | 151 位逐位传播与边界位型比较 |
| R-OBS-EXCEPTION | S-OBS-EXCEPTION | deferred | 未导出 14 位无端口；父级/完整 bundle 承接 |
| R-OBS-OTHER | S-OBS-OTHER | deferred | 缺完整 gen 类型与消费者合同；父级承接 |
| R-INTERFACE | S-INTERFACE-COMP | active | 端口清单与组合无历史性质；时序行为出域 |
| R-INVALID-BITS | S-INVALID-CYCLE | active | valid=0 比较；bits 语义 gap 仅记录 |
| R-LEGAL-DOMAIN | S-LEGAL-DOMAIN | deferred | 缺 producer 合同；端口压力域不冒充合法域 |

## 独立 oracle 与错误算法对照

所有 oracle 均为候选语义（`inferred`）或开放项（`open`），没有 `confirmed` 独立来源；实现阶段需将参考模型放在模型职责中，不得读取 DUT 内部节点或照抄 RTL 中间表达式，且必须用错误算法对照证明检查可区分。

| Oracle ID | 来源/版本/适用域 | 身份与粒度映射 | 代表性错误算法与正负对照 | 状态 |
|---|---|---|---|---|
| O-VALID | R-VALID-OR，适用 io_out_valid | 4 位 valid 直接映射，无单位换算 | E6：用 AND 或忽略某一路 valid；在对应掩码应产生不同 io_out_valid | inferred |
| O-PAIR | R-SELECT-PAIR，适用唯一有效对 | 组内 lane 0/1、2/3 身份映射到顶层索引 | E4：双有效时恒选左/恒选右；在谓词真/假样本应被拒绝 | inferred |
| O-COMPARE | R-COMPARE，适用两路均有效且非全平局 | 输入侧建立 lane 身份，以 vaddr/gpaddr 区分 A/B | E1 忽略 flag；E2 flag 异 value 等误用严格大于；E3 忽略 isFormer 项；三者各在对应类产生差异 | inferred |
| O-TIE | R-TIE，适用 robIdx 三元组全相等 | 用非 robIdx 字段区分索引，不从返回标签倒推 | E4：平局取左/最低索引；在两路与四路平局样本应被拒绝 | inferred |
| O-TREE | R-TREE，适用 4 路选择 | 先成对再比较组胜者，lane 身份映射到索引 | 线性扫描或错误分组；在索引获胜与组边界样本产生不同选中索引 | inferred |
| O-PAYLOAD | R-PAYLOAD，适用至少一路有效 | 选中索引确定后按同名字段映射全部 151 位 | E5：相邻 lane 混合、逐位取反、位宽截断或位序错位；应由具体字段/位位置拒绝 | inferred |
| O-INVALID | R-INVALID-BITS，仅 io_out_valid=0 有独立公式 | valid 归约到单比特 | 错误如忽略全零仍置 valid=1；bits 无 oracle，不比较 | open |
| O-INTERFACE | R-INTERFACE，端口清单与组合响应性质 | 端口名与位宽清单、同输入同输出性质 | 错误如存在历史保持或锁存；由重复/切换输入样本区分；仅结构性质不证明功能 | inferred |
| O-OBS/O-LEGAL | R-OBS-EXCEPTION、R-OBS-OTHER、R-LEGAL-DOMAIN | 无本层可观察映射 | 无独立 oracle；需完整 bundle 与 producer 合同后定义 | open |

## 观察点、采样与完成义务

- **同拍全通道采样**：每个样本在输入稳定、组合求值完成后同拍保存 4 路 `io_in_<i>_valid`、`io_in_<i>_bits_*` 快照与 `io_out_valid`、`io_out_bits_*` 快照；先采样后比较，不按 lane 分批读取。
- **比较粒度**：`io_out_valid` 按 1 位比较；选中索引由独立模型从输入历史确定，再由 `io_out_bits_*` 的 robIdx 三元组与非 robIdx 字段核对；载荷按 151 位逐位比较并报告具体字段与位位置。
- **完成义务**：每个 active 场景必须执行全部声明样本并完成比较，记录已比较数与未比较数（未比较=0）；任何差异保留 FAIL，不通过删样本或放宽断言取得绿色。
- **禁止副作用检查**：输出不得依赖历史输入（相同输入重复求值一致、切换输入后即时跟随）；不得出现未选中 lane 字段混合、取反或截断；无效拍 bits 仅记录不比较。
- **本阶段边界**：当前只定义场景、独立判据与完成义务，不执行、不填写 pass/fail；后续实现与运行阶段负责真实 DUT 绑定、采样与比较。

## 覆盖承接

后续覆盖实现（覆盖组、覆盖点与批量检查阶段）按以下语义建立 bin，并与独立比较绑定；覆盖命中或场景标签不代替实际检查：

| 覆盖组（计划） | 覆盖点/交叉（计划） | 关联场景 | 说明 |
|---|---|---|---|
| CG-VALID | 16 种 valid 掩码 bin（0x0..0xF） | S-VALID-MASK | 掩码穷举，全 0 与全 1 为边界 |
| CG-PAIR | 对 (0,1)/(2,3) × {仅左、仅右、双有效谓词真、双有效谓词假、双无效}；唯一有效对选择 | S-PAIR-SELECT | 左对全无效内部选路不建可观察 bin，保持残余 |
| CG-COMPARE | flag 同/异 × value 小/等/大 × isFormer 00/01/10/11；value 边界 0x00/0xFF；flag 异 value 等端口压力 bin | S-COMPARE-PRED | 交叉覆盖比较谓词各类别与边界 |
| CG-TIE | 两路平局取右、跨组两路平局取高索引、四路全平局取 3 | S-TIE-RIGHT | 平局方向独立 bin |
| CG-TREE | 获胜索引 0/1/2/3；仅左组、仅右组、两组均有有效 | S-TREE-OLDEST | 与组边界交叉 |
| CG-PAYLOAD | 选中索引 0..3；每个导出字段 0/1 与边界位型（全 0/全 1/交替/单比特走 1）；151 位覆盖计数 | S-PAYLOAD-ALL、S-PAYLOAD-BOUNDARY | 字段级与位级覆盖，不只看索引 |
| CG-INVALID | 全无效 valid=0；io_out_bits 与 in_3 关系观察 bin（不计 checked） | S-INVALID-CYCLE | bits 语义 open，仅观察记录 |
| CG-INTERFACE | 重复相同输入；输入切换组数 | S-INTERFACE-COMP | 组合无历史性质 |

原生覆盖沿用 `ut_line_coverage=true` 与 `ut_native_coverage_thresholds=default`（行 90%、分支 90%、翻转 90%），不删 bin、不降目标、不扩大排除。未导出 exceptionVec 位、其它 bundle 字段与 producer 合法域不能靠覆盖 bin 关闭，保持 gap。

一致性自检将在覆盖实现或 tests 内按代码维护：核对 requirements、scenarios、behavior_matrix 三者的 ID 与状态无漏项、无悬空引用，场景标签 `@pytest.mark.scenario("...")` 与实际 collection 一致；机械自检只证明账目一致，不证明 oracle、实际比较或行为全集正确。

## 未分类项与残余

- **未导出 exceptionVec 位**：生成端口仅导出 23,21,19,15,13,7,6,5,4,3 共 10 位；推断至少覆盖 0..23，未导出 14 位（22,20,18,17,16,14,12,11,10,9,8,2,1,0）无端口不可驱动/观察，由父级/完整 bundle 验证承接，关闭条件为完整 bundle 字段与消费者合同。
- **其它 bundle 字段**：`gen` 为任意 Chisel Data，缺完整类型定义；是否存在其它字段待设计方提供 gen 类型/字段清单，由父级/完整 bundle 验证承接。
- **producer 合法域**：robIdx 窗口/唯一性、isFormer 置位条件、同拍多路 robIdx 相等可达性、无效路 bits 约束均未定义；当前 active 场景样本统一标注为端口压力域，不冒充生产可达，关闭条件为上游 producer/设计负责人合同。
- **无效拍 bits**：R-INVALID-BITS 为 open，全无效时 io_out_bits 与 in_3 的关系仅记录观察，不计 checked；关闭条件为设计方确认是否为无关项。
- **事务 API 合法域与终态**：事务 API 仅校验端口语法域（字段完整、宽度合法、`valid∈{0,1}`、四路完整）；producer 合法域与全无效拍 bits 语义仍为 open，组合 DUT 无握手/队列/超时合同，不以延长等待或缩小比较范围掩盖缺口；基础 API 可用不等于功能场景已执行或硬件验收通过。
- **左对 (0,1) 全无效的内部选路**：生成结构内部取右路，但该中间值不驱动顶层输出（当右对有效时由右对胜出；两对均无效时输出 valid=0），本层不可观察，不作为可判定承诺，登记为残余。
- **参数实例**：本轮仅验证生成 RTL 的 `numIn=4` 实例；源码模板其它 `numIn`/`gen`/`f` 组合需单独生成与验证，属出域。
- **时序与物理效应**：模块无时钟/复位/ready；时钟、复位、背压、flush/redirect 由父级验证承接；X/Z 非二值驱动与毛刺瞬态不属本层二值组合采样范围（na）。
- **大输入空间未枚举组合**：上述等价类定向样本之外的端口组合未逐一枚举，属残余；不得从族级结果反推未枚举组合正确。

## 退出与残余

本阶段完成后，后续实现、模板、全面测试、复核、原生覆盖与汇总阶段必须真实执行全部 active 场景并完成声明比较，保留原始 FAIL 与设施首错归因。`gap`/`deferred`/`out-of-domain` 项不因工作流推进自动变为 PASS；在取得独立需求/接口/producer 合同前，所有 inferred 结论保持 inferred，硬件验收不能宣称通过。最终报告需如实列出已验证行为、通过/失败用例、未测范围、残余与可复现测试记录位置。

## 结构化合同

```yaml
kind: verification
dut: SelectOldest
behavior_matrix:
- scenario: S-VALID-MASK
  outcome: "非零 valid 掩码输出 io_out_valid=1"
  status: planned
- scenario: S-VALID-MASK
  outcome: "全零 valid 掩码输出 io_out_valid=0"
  status: planned
- scenario: S-PAIR-SELECT
  outcome: "唯一有效对内的成对选择与谓词真/假"
  status: planned
- scenario: S-PAIR-SELECT
  outcome: "左对 (0,1) 全无效时内部右路选路"
  status: na
  reason: "内部中间值不经顶层输出，本层不可观察，不作为可判定承诺；登记为残余"
- scenario: S-TREE-OLDEST
  outcome: "四路互异最老索引 0/1/2/3 与组边界选择"
  status: planned
- scenario: S-COMPARE-PRED
  outcome: "flag 同异 × value 大小等 × isFormer 组合的谓词判定"
  status: planned
- scenario: S-COMPARE-PRED
  outcome: "flag 不同且 value 相等的生产可达性"
  status: gap
  reason: "端口语法合法但无 producer 合同确认可达；当前仅作端口压力样本，见 S-LEGAL-DOMAIN"
- scenario: S-TIE-RIGHT
  outcome: "两路与四路 robIdx 三元组全相等的平局方向"
  status: planned
- scenario: S-TIE-RIGHT
  outcome: "同拍多路 robIdx 三元组相等的生产可达性"
  status: gap
  reason: "真实 producer 是否允许同拍多路 robIdx 相等未定义；当前仅作端口压力样本，见 S-LEGAL-DOMAIN"
- scenario: S-PAYLOAD-ALL
  outcome: "151 位导出字段逐位传播"
  status: planned
- scenario: S-PAYLOAD-ALL
  outcome: "未导出 exceptionVec 位与其它 bundle 字段"
  status: gap
  reason: "仅导出 10 位 exceptionVec 且缺完整 gen 类型与消费者合同，本层不可观察，见 S-OBS-EXCEPTION/S-OBS-OTHER"
- scenario: S-PAYLOAD-BOUNDARY
  outcome: "字段边界位型与位序无串扰"
  status: planned
- scenario: S-INVALID-CYCLE
  outcome: "全无效时 io_out_valid=0"
  status: planned
- scenario: S-INVALID-CYCLE
  outcome: "全无效时 io_out_bits 语义"
  status: gap
  reason: "R-INVALID-BITS 为 open；当前仅记录 io_out_bits 与 in_3 的关系观察，不比较、不计 checked"
- scenario: S-INTERFACE-COMP
  outcome: "无 clock/reset/ready 端口与纯组合同拍响应"
  status: planned
- scenario: S-INTERFACE-COMP
  outcome: "相同输入重复求值与输入切换无历史保持"
  status: planned
- scenario: S-INTERFACE-COMP
  outcome: "时钟/复位/背压/flush 时序行为"
  status: out-of-domain
  reason: "本模块无这些端口；上层时序与复位由父级验证承接"
- scenario: S-INTERFACE-COMP
  outcome: "X/Z 非二值驱动与毛刺瞬态"
  status: na
  reason: "UT 按二值逻辑在组合稳定后采样，不建模非二值电平或瞬态时序"
- scenario: S-INTERFACE-COMP
  outcome: "其它 numIn/gen/f 参数实例"
  status: out-of-domain
  reason: "本轮固定 numIn=4 生成实例；其它参数组合需单独生成与验证"
- scenario: S-OBS-EXCEPTION
  outcome: "未导出 exceptionVec 位的观察与保证"
  status: gap
  reason: "未导出 14 位无端口不可驱动/观察；需完整 bundle 字段与消费者合同，由父级/完整 bundle 验证承接"
- scenario: S-OBS-OTHER
  outcome: "完整 gen 类型与其它 bundle 字段"
  status: gap
  reason: "缺完整 gen 类型定义与消费者合同；无法确认是否存在其它字段，由父级/完整 bundle 验证承接"
- scenario: S-LEGAL-DOMAIN
  outcome: "真实 producer 的 robIdx 与 isFormer 合法域"
  status: gap
  reason: "无 producer 合同，生产可达域未定义；端口压力样本不冒充生产合法；需上游 producer/设计负责人提供合同"
scenarios:
- id: S-VALID-MASK
  requirement: R-VALID-OR
  stimulus: "producer 在 io_in_0..3 驱动 16 种 io_in_<i>_valid 掩码（0x0..0xF），各 lane 的 io_in_<i>_bits_* 取互异非零值使选中索引可区分；无时钟/复位/握手前态，输入在采样前保持稳定；样本属端口压力域，producer 可达性见 S-LEGAL-DOMAIN"
  expected: "对每个掩码 io_out_valid 等于 io_in_0_valid | io_in_1_valid | io_in_2_valid | io_in_3_valid；非零掩码输出 1，全零掩码输出 0"
  oracle: "独立布尔 OR 公式，来源设计规格 R-VALID-OR（basis inferred），不读取 DUT 内部节点"
  completion: "16 种掩码全部执行并逐样本比较 io_out_valid，未比较=0；任何差异保留 FAIL"
  status: active
- id: S-PAIR-SELECT
  requirement: R-SELECT-PAIR
  stimulus: "分别构造仅 (0,1) 有效和仅 (2,3) 有效的端口输入：对有效对覆盖仅左有效、仅右有效、双有效且 isOlder(左,右) 为真、双有效且谓词为假、双无效，另一对置全无效；io_in_<i>_bits_* 用可区分字段标识 lane"
  expected: "仅左有效选左路，仅右有效选右路；双有效按候选 isOlder 谓词真选左、假选右；两路均无效时顶层 io_out_valid=0；顶层 io_out_bits_* 来自选中 lane"
  oracle: "独立成对选择模型（valid 优先，两路有效按候选 isOlder 谓词），来源 R-SELECT-PAIR（inferred）"
  completion: "上述每种成对情形均执行并比较 io_out_valid 与选中 lane 身份字段；左对 (0,1) 全无效的内部选路不采样不比较，作为残余登记"
  status: active
- id: S-TREE-OLDEST
  requirement: R-TREE
  stimulus: "4 路均有效，robIdx 三元组互异且非平局，定向构造索引 0、1、2、3 分别为唯一最老；另覆盖仅左组 (0,1) 有效、仅右组 (2,3) 有效、两组各一路有效且组胜者谓词真/假；payload 字段互异标识 lane"
  expected: "io_out_valid=1 且选中独立模型判定的最老 lane；索引 0/1/2/3 各获胜一次，组边界由组胜者谓词决定；输出 robIdx 三元组等于选中 lane"
  oracle: "独立 4 路折半选择模型（先 (0,1)/(2,3) 成对选择，再对组胜者按同一 isOlder 谓词比较），来源 R-TREE/R-COMPARE（inferred）"
  completion: "索引 0..3 各获胜一次及左/右组边界均执行并比较 io_out_valid、选中索引与 robIdx 三元组"
  status: active
- id: S-COMPARE-PRED
  requirement: R-COMPARE
  stimulus: "成对有效覆盖 flagA==flagB 与 flagA!=flagB × valueA 小于/等于/大于 valueB × isFormerA/isFormerB 的 00/01/10/11 组合；value 取 0x00/0x01/0x7F/0x80/0xFE/0xFF 边界；非 robIdx 载荷（vaddr/gpaddr）区分 A/B；含 flag 不同且 value 相等的端口压力样本"
  expected: "两路均有效时选 A（左）当且仅当 (flagA ^ flagB ^ (valueA < valueB)) | ((flagA == flagB) & (valueA == valueB) & isFormerA & ~isFormerB) 为真，否则选 B（右）；flag 不同时按 valueA >= valueB（含相等选左）"
  oracle: "独立谓词参考模型按候选表达式判定 A/B，来源 R-COMPARE（inferred）；错误算法对照 E1 忽略 flag、E2 flag 异 value 等误用严格大于、E3 忽略 isFormer 平局项"
  completion: "两 flag 关系 × 三 value 关系 × 四 isFormer 组合全部执行并比较选中索引与输出 robIdx；flag 不同且 value 相等的生产可达性保持 gap"
  status: active
- id: S-TIE-RIGHT
  requirement: R-TIE
  stimulus: "两路有效（(0,1)、(2,3) 及跨组 (0,2) 等价样本）且 robIdx (flag,value,isFormer) 三元组完全相等；四路均有效且四路三元组完全相等；各路用 vaddr/gpaddr 等非 robIdx 字段取互异值识别索引"
  expected: "两路平局选右路（(0,1)->1、(2,3)->3）；跨组两路平局选较高索引；四路全平局时 pair 取 1 与 3、组胜者比较取右组胜者即最高有效索引 3"
  oracle: "候选平局规则（谓词为假取右/最高有效索引），来源 R-TIE（inferred）；错误算法对照 E4 平局取左/最低索引"
  completion: "两路与四路平局样本均执行并比较选中索引；平局方向与同拍多路相等 robIdx 的生产可达性保持 inferred/open"
  status: active
- id: S-PAYLOAD-ALL
  requirement: R-PAYLOAD
  stimulus: "至少一路有效并优先四路均有效，四路各导出字段取互异值：robIdx_flag、robIdx_value[7:0]、robIdx_isFormer、10 个 exceptionVec 位、vaddr[63:0]、vaNeedExt、isHyper、gpaddr[63:0]、isForVSnonLeafPTE；使任一字段混合、截断或取反均可区分"
  expected: "io_out_valid=1 时 io_out_bits_* 的 151 位逐位等于独立模型选中 lane 的同名字段，无混合、截断或取反"
  oracle: "独立模型先按候选选择规则确定选中索引，再以输入历史中该 lane 同名字段作为 151 位期望，来源 R-PAYLOAD（inferred）；错误算法对照 E5 相邻 lane 混合/取反/截断"
  completion: "全部 151 位每位完成比较、无未比较位；差异报告具体字段与位位置；未导出字段不计入"
  status: active
- id: S-PAYLOAD-BOUNDARY
  requirement: R-PAYLOAD
  stimulus: "四路均有效下覆盖字段边界位型：vaddr/gpaddr 取全 0、全 1、0x5555...、0xAAAA...、单比特走 1（至少 bit0、bit31、bit63）；robIdx_value 取 0x00/0xFF/0x55/0xAA；10 个 exceptionVec 位分别取全 0、全 1、单比特独热；单比特字段 vaNeedExt/isHyper/isForVSnonLeafPTE/robIdx_flag/robIdx_isFormer 取 0 与 1；选中索引由 robIdx 三元组区分"
  expected: "每个边界样本的输出 151 位逐位等于独立模型选中 lane 的字段，位序无错位、无相邻位串扰"
  oracle: "独立模型选中 lane 字段与输入历史逐位比较，来源 R-PAYLOAD（inferred）；错误算法对照 E5"
  completion: "上述边界位型均执行并比较全部 151 位；每个导出字段至少覆盖 0/1 两态及位边界"
  status: active
- id: S-INVALID-CYCLE
  requirement: R-INVALID-BITS
  stimulus: "四路 io_in_<i>_valid 全为 0，io_in_3_bits_* 与其它 lane 的 bits 取互异可区分值；输入稳定后采样"
  expected: "io_out_valid=0（独立 OR 公式）；io_out_bits_* 仅记录与 io_in_3_bits_* 的关系观察，不定义为必须相等，待 R-INVALID-BITS 合同确认"
  oracle: "io_out_valid 用独立 OR 公式（inferred）；io_out_bits 无独立依据（open），不作为比较判据"
  completion: "全无效样本执行并比较 io_out_valid=0；bits 仅记录不计 checked；合同确认后补比较"
  status: active
- id: S-INTERFACE-COMP
  requirement: R-INTERFACE
  stimulus: "不施加时钟/复位/握手激励；核对生成端口清单无 clock/reset/ready；在同一稳定输入重复采样以及切换到至少两组不同组合输入后采样，观察输出是否只由当前输入决定"
  expected: "端口清单仅含 io_in_<i>_valid/bits 与 io_out_valid/bits；相同输入重复求值输出一致；输入改变后输出随当前组合输入更新，无历史保持、无锁存"
  oracle: "生成端口清单快照与组合响应性质（相同输入同输出、当前输入决定输出），来源 R-INTERFACE（inferred）；结构核对不证明功能正确性"
  completion: "端口核对与至少两组不同输入及重复采样均执行；输出无历史依赖；时钟/复位/背压/flush 行为出域父级"
  status: active
- id: S-OBS-EXCEPTION
  requirement: R-OBS-EXCEPTION
  stimulus: "不适用（未导出 exceptionVec 位无端口，无法驱动或观察）；仅核对生成端口清单中的 10 位 exceptionVec"
  expected: "确认仅 exceptionVec 23,21,19,15,13,7,6,5,4,3 导出；未导出位 22,20,18,17,16,14,12,11,10,9,8,2,1,0 无端口，本层不作比较"
  oracle: "无独立 oracle；基于生成端口清单与设计规格 R-OBS-EXCEPTION（open）"
  completion: "取得完整 bundle 字段与消费者合同后由父级/完整 bundle 验证承接并补观察；当前 deferred，不标记 checked"
  status: deferred
  reason: "生成端口仅导出 10 位 exceptionVec，未导出 14 位无端口不可驱动/观察；需完整 bundle 字段与消费者合同，由父级/完整 bundle 验证承接"
- id: S-OBS-OTHER
  requirement: R-OBS-OTHER
  stimulus: "不适用（缺完整 gen 类型定义，无法构造其它 bundle 字段激励）"
  expected: "待设计方提供完整 gen 类型/字段清单与消费者合同后确定；当前仅能确认生成端口导出字段"
  oracle: "无独立 oracle；设计规格 R-OBS-OTHER（open）"
  completion: "取得完整 gen 类型与字段清单后确认是否存在未导出字段并由父级/完整 bundle 验证承接；当前 deferred"
  status: deferred
  reason: "缺完整 gen 类型定义与消费者合同；无法确认是否存在其它 bundle 字段，由父级/完整 bundle 验证承接"
- id: S-LEGAL-DOMAIN
  requirement: R-LEGAL-DOMAIN
  stimulus: "不适用（待 producer 合同定义合法域）；现有 active 场景样本均标注为端口压力域，不等同生产可达确认"
  expected: "待上游 producer 合同明确 robIdx 合法窗口/唯一性、isFormer 置位条件、同拍多路 robIdx 相等是否可达、无效路 bits 约束后定义"
  oracle: "无独立 oracle；设计规格 R-LEGAL-DOMAIN（open）"
  completion: "取得 producer 合同后区分生产可达域与端口压力域并更新相关场景与覆盖；当前 deferred"
  status: deferred
  reason: "无 producer 合同，生产可达域未定义；端口压力样本不冒充生产合法；需上游 producer/设计负责人提供合法输入域合同"
```
