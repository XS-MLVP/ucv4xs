
# ExceptionInfoGen 设计规格

## 1. 本次 DUT、参数与版本

### 1.1 身份与版本

| 项目 | 值 |
|---|---|
| DUT / 顶层模块 | `ExceptionInfoGen`（`ExceptionInfoGen/ExceptionInfoGen.sv:46`） |
| 子模块 | `SelectOldest`（`ExceptionInfoGen/SelectOldest.sv:2`）、`SelectOldest_2`（`ExceptionInfoGen/SelectOldest_2.sv:2`） |
| RTL 生成器 | CIRCT `firtool-1.162.0-param`（三个 `.sv` 第 1 行） |
| 设计源码（参考） | `ExceptionInfoGen/ExceptionInfoGen.scala`（`class ExceptionInfoGen` 在 `:55`） |
| 生成 RTL | `ExceptionInfoGen/ExceptionInfoGen.sv`、`ExceptionInfoGen/SelectOldest.sv`、`ExceptionInfoGen/SelectOldest_2.sv` |
| 构建清单 | `ExceptionInfoGen/filelist.f:1-3`（只列上述 3 个 `.sv`，无 include/外部依赖） |
| 工程入口 | `ut_project/workspace.json`；testbench `exceptioninfogen`；environment `env/__init__.py`；tests `tests` |
| 规格路径 | 设计：`docs/spec/design/ExceptionInfoGen.md`；验证：`docs/spec/verification/ExceptionInfoGen.md` |
| 资料模式 | `derive`（`runtime_options.ut_document_mode`），启动时 `UTProject(action="inspect")` 返回 `documents: {}` |

输入指纹（来自 `ut_project/results/input_inventory.json`，由 `UTProject(action="inspect")`/盘点产生）：

- `ExceptionInfoGen/ExceptionInfoGen.sv`: `7430a60f33ef4190536c4dc45748eef74c9c127d1e4a5c4a3d19b2310c28733b`
- `ExceptionInfoGen/SelectOldest.sv`: `dcf32d48ce42212cfb85aa4154d6a142c152a59eacfa527ca4ff3f4d5e7bd237`
- `ExceptionInfoGen/ExceptionInfoGen.scala`: `101c425f81e4e508fdfe1d6c6a602fc71887cfcd193d90a5d3f489042d59e7c2`
- `ExceptionInfoGen/SelectOldest_2.sv`: `9b181fe98a11008cd63129ea721ce2fb277b741fe74a4d270ed85a6bba035a3f`

构建输入核对：盘点与 `filelist.f` 列出的 3 个 `.sv` 均存在且非空，三个模块之间没有 include；`ut_native_build_recipe` 未登记（`null`），本轮尚未构建原生包，未发现缺失的构建输入。`ExceptionInfoGen.scala` 仅作上游设计参考，不参与编译。工作区没有 `outside_review_count` 或范围外构建依赖记录。缺少的只是独立行为资料（见 §3），不是源码或编译输入。

### 1.2 参数与配置（由生成 RTL 推导，不是独立规格）

生成 RTL 没有 Verilog parameter 列表，配置已经固化在端口位宽与内部常量中。由 SV 与 Scala 源码可读出的参数：

- `XLEN = 64`（`vaddr`/`gpaddr` 端口与 `ExceptionOut` 为 64 位，见 Scala `:38,43,48,51` 与 SV 输出端口）。
- `VAddrBits >= 50`（Scala `:73` 的 `require`）；Sv48x4 路径使用 `vaddr[49:0]`（SV `:1427-1428`）。
- `PAddrBits = 48`（Bare 路径取 `vaddr[PAddrBits-1:0]`，SV 生成 `{16'h0, currentExcp_vaddr[47:0]}`，SV `:1414`）。
- 请求端口数 `enqPortNum = 8`（SV `io_req_0..7`；Scala `:57` 定义 `StorePipelineWidth + LoadPipelineWidth + 1 + 1 + 1`）。
- s1 分组大小 `groupSize = 4`（Scala `:145`），生成 2 个 `SelectOldest` 组实例（SV `:981`、`:1165`）与 1 个 s2 `SelectOldest_2` 实例（SV `:1339`）。
- `robIdx` 身份字段：`flag`(1b) + `value`(8b) + `isFormer`(1b)（SV `io_req_*_bits_robIdx_*`）。
- `uopIdx` 在 Scala 为 3 位并参与 `isOlder`（`:34,65`）；生成 SV 顶层**没有** `uopIdx` 输入端口，`s2SelectOldest` 的两个 `uopIdx` 输入均接 `3'h0`（SV `:1363,1392`），内部 `currentExcp_uopIdx` 因此始终取自 0。

### 1.3 可驱动与可观察接口（生成 SV 顶层）

可驱动输入：

- `clock`、`reset`（异步高有效，仅 `currentValid` 有复位分支，SV `:466-468`）。
- `io_redirect_valid` 与 `io_redirect_bits_*`：`level`、`robIdx_flag`、`robIdx_value[7:0]`、`robIdx_isFormer`。
- `io_fromCsr_*`：`satp_mode[3:0]`、`vsatp_mode[3:0]`、`hgatp_mode[3:0]`、`priv_virt`、`priv_dmode[1:0]`。
- `io_req_0..7`（每路 `valid` + 带字段的 `bits`）：

| 端口 | exceptionVec 可用位 | `vaddr` | `vaNeedExt` | `isHyper` | `gpaddr` | `isForVSnonLeafPTE` | `robIdx` |
|---|---|---|---|---|---|---|---|
| req_0 / req_1 / req_2 | 23,21,19,15,13,7,6,5,4,3 | 64b | 有 | 有 | 64b | 有 | 有 |
| req_3 / req_4 | 23,19,15,7,6,3 | 64b | 有 | 有 | 64b | 有 | 有 |
| req_5 | 19,7 | 64b | 无（常量 1） | 有 | 无（常量 0） | 无（常量 0） | 有 |
| req_6 | 23,21,19,15,13,7,6,5,4,3 | 64b | 无（常量 1） | 有 | 64b | 有 | 有 |
| req_7 | 23,21,19,15,13,7,6,5,4,3 | 64b | 无（常量 0） | 无（常量 0） | 64b | 有 | 有 |

（无 `uopIdx`、`vstart`、`vl` 输入端口；常量来自 SV `:1116-1303` 的实际连接。）

可观察输出（SV `:189-191`）：

- `io_exceptionInfo_vaddr[63:0]`
- `io_exceptionInfo_gpaddr[63:0]`
- `io_exceptionInfo_isForVSnonLeafPTE`

生成 SV 顶层**没有** `io_exceptionInfo_valid`、`vstart`、`vl` 输出（Scala `ExceptionOut` `:47-53` 声明了后三者）。可观察面只覆盖上述 3 个字段；消费者如何判断样本有效必须作为未证明项记录。`currentValid` 只在内部状态中使用，未导出（SV `:242,466`）。

## 2. 范围与责任边界

本 DUT 是一个异常信息汇聚/保留模块：在最多 8 个上游端口提交的候选异常中，按 `robIdx` 的新旧关系选择最老异常并保留，同时按当前 CSR 翻译地址输出 `exceptionInfo`。它不生成异常向量或判断指令是否异常（由上游 producer 提供），不负责 ROB 退休/精确异常交付，也不包含其他 LSU 子模块（NewStoreUnit/NewLoadUnit/StdExeUnit/AtomicsUnit/MemBlock 等）或整核集成。上游 producer 的具体合法编码与协议由环境和后续阶段依据真实生产者核对，当前只有端口形状与 RTL 行为。

以下为**候选行为族概览**（尚未建立正式 FG/FC/CK 与需求 ID，留到后续独立阶段补齐；依据均为 `inferred`，见 §3）：

| 候选行为族 | 来源与依据状态 | 本层责任 | 出域/上层承接 | 尚未证明 |
|---|---|---|---|---|
| 请求接收与 flush 过滤（s0/s1/s2） | 生成 RTL 与 Scala 源码；`inferred` | `io_req_*` 有效且未被 `io_redirect` 按 `robIdx.needFlush` 命中才进入候选 | 上游提供 `valid/robIdx/exceptionVec`；`redirect` 由环境驱动 | 独立 flush 合同、与上游 producer 的时序约定 |
| 组内/组间 oldest 选择 | `SelectOldest`/`SelectOldest_2` + Scala `isOlder`；`inferred` | 每 4 路一组选最老，再在 2 个组间选最老；同拍多候选只保留最老 | 上游同拍多异常的产生条件 | 相同 `robIdx` 的 `uopIdx` 次序（生成 RTL 已裁剪）、优先级并列语义 |
| `currentExcp` 更新/保持/清空 | SV `:517-534,466-480`；`inferred` | 保存历史最老异常；新输出更老时替换；当前异常被 flush 且无新候选时清 `currentValid` | 输出消费方（ROB）如何采样 | 复位后初值、清空与替换同拍冲突的优先级 |
| `exceptionInfo` 输出与 VA 扩展 | Scala `GenExceptionVa` `:68-124`、SV `:1409-1430`；`inferred` | 依 `vaNeedExt/isHyper/priv/satp/vsatp/hgatp` 选择 Bare/Sv39/Sv48/Sv39x4/Sv48x4 或原样直通 | 地址语义/页表格式的架构合同 | 各模式合法编码、非法模式行为、CSR 变化对输出的组合影响 |
| 复位与未初始化状态 | SV `:466-468,517-534`；`inferred` | 异步复位只清 `currentValid`；其余流水与 `currentExcp` 无复位分支 | 上层复位与启动序列 | 复位后输出是否必须有效、未初始化值的期望 |

责任边界与禁止副作用：

- 本层只承诺“候选异常接收 → 过滤 → 最老选择 → 地址扩展输出”；不负责异常原因分类（只透传已有 `exceptionVec` 的 OR 判有异常）和 `gpaddr/isForVSnonLeafPTE` 的生成。
- 输出无握手/背压：没有 ready/valid。CSR 变化可组合地改变 `io_exceptionInfo_vaddr`（`currentExcp` 不变也可能变化），这是由 RTL 结构推导的候选行为，需在独立依据中确认后再写成 confirmed 要求。
- 除 `currentValid/currentExcp/s1/s2` 内部寄存器外没有其他状态；不向输入端口回写，无外部副作用。重复/未选中的端口数据不得影响已选结果（选中结果由 `SelectOldest` mux 决定，未选端口在有效比较中不参与）。
- 单位与身份：地址为 64 位虚拟/物理地址域（VA/GPA/PA 的转换范围依模式）；身份为 `robIdx`（flag/value/isFormer）+（源码中的）`uopIdx`。响应时刻：s0 采入、s1 组选、s2 组间选、下一拍进入 `currentExcp`，输出组合跟随 `currentExcp` 与当前 CSR；若 `currentValid=0`，`currentExcp` 仍可能由 s2 输出装载（SV `:518` 条件 `~currentValid | ...`），因此“有效”不能从输出值推断。

## 3. 设计依据与未确认项

- `UTProject(action="inspect")` 的 `documents` 为空；启动时没有已盘点的独立 ExceptionInfoGen 规格/合同。`design__README.md` 与 `verification__README.md` 位于 DUT 目录但未被盘点（默认只识别 `README.md`/`Doc/`/`inputs/docs/` 等），且它们是 LSU 级文档，仅在映射表中提到 `select_oldest` 来自 ExceptionInfoGen（`design__README.md:74,104`、`verification__README.md:34`），不定义 ExceptionInfoGen 行为。它们还引用了工作区中不存在的 `manifest/baseline.json`、`manifest/toolchain.json`。
- 因此本规格中所有行为均为 `inferred`（来源为上述 RTL/Scala 文件与行号），没有任何 `confirmed` 要求；后续结构化 `requirements` 必须保持 `inferred` 或 `open`，直到操作者提供独立资料并重启盘点。
- 待确认项（`open`，下一动作写入验证/设计阶段条目）：

| 待确认项 | 缺少什么 | 下一确认动作 |
|---|---|---|
| ExceptionInfoGen 独立行为合同（优先级、flush/redirect、CSR 模式、输出有效协议） | 设计负责人/规格文档 | 由操作者提供本地独立规格或 owner 确认记录，重启后用 inspect 核对再升级依据 |
| 生成 SV 与 Scala 源码端口差异的来源（逐端口裁剪 `exceptionVec` 位、缺少 `uopIdx/vstart/vl/valid`、常量连接） | 基线/配置说明（`manifest/baseline.json` 等） | 确认生成 SV 是验收入口且裁剪是有意的配置；记录未导出字段为观察缺口 |
| 相同 `robIdx` 并列时的 `uopIdx` 次序 | 独立 tie-break 合同 | 确认生成 RTL 常量 0 的语义是否符合设计，必要时补需求/缺陷 |
| 复位及未初始化初值期望（`currentValid` 之外无复位） | 上层复位/启动合同 | 明确复位后合法采样条件和输出期望 |
| CSR 模式编码合法域与非法编码行为（0/8/9 之外） | 架构/CSR 合同 | 给出合法编码集合及非法编码的预期（当前 RTL 其他值输出 0） |

## 4. 主要风险

1. **无独立 oracle**：只有 RTL 与 Scala 参考源码，且两者接口不一致；所有期望需从 RTL 推导，存在同源拷贝风险。缓解：后续用独立行为模型按显式公式建模，并用成对错误算法/自检反查，保持 `inferred`。
2. **端口裁剪与常量连接**：req_3/4 缺 21/13/5/4 位，req_5 只有 19/7 且 vaNeedExt=1、gpaddr=0、isForVSnonLeafPTE=0，req_6 vaNeedExt=1，req_7 vaNeedExt=0、isHyper=0；未导出 `valid/vstart/vl/uopIdx`。这些位置无法从端口自由驱动或观察，需作为观察精度缺口记录，不能用零值填充冒充已覆盖。
3. **复位/初态**：仅 `currentValid` 异步复位；`currentExcp`、`s1Bits/s1Valid/s2Bits/s2Valid` 无复位。复位后前几拍输出可能取未初始化值；仿真与原生构建的初始化行为需核对（Verilator 默认初始化，随机宏可能改变）。
4. **并列与比较语义**：`isOlder`/排序由 `flag/value/isFormer` 的组合表达式决定（非朴素数值比较），且生成 RTL 中 `uopIdx` 被常量 0 替代。需要专门构造能区分“正确排序”和“朴素无符号比较”的成对样本，并明确并列期望。
5. **redirect/flush 覆盖多条路径**：`needFlush` 在 s0、s1、s2、current 清空四处重复出现且条件复杂；同拍伴随新候选时 `currentValid` 的保持/清空逻辑（SV `:470-479`）容易漏测。需要覆盖 level 与 age 两类 redirect、每级命中/不命中组合。
6. **CSR 与 VA 扩展分支**：5 条地址转换路径 × `vaNeedExt/isVirt/isHyper/dmode`；SV 采用 Mux1H 表达式（`:1409-1430`），非法模式或优先组合可能输出 0；CSR 同拍变化影响输出需明确按组合路径核对。
7. **规模与可驱动性**：8 路 × 稀疏位 + 2 级选择 + 4 拍延迟，组合状态多；需限制搜索空间并用合法输入域（CSR 模式编码、robIdx 年龄关系）约束随机，避免把端口压力当成生产可达。
8. **构建/版本身份**：RTL 为 CIRCT 生成，输入哈希已记录；未登记 `ut_native_build_recipe`。后续需用实际 `BuildToffeeDUT` 产物与回执绑定，并避免在 RTL/参数变化后沿用旧结果。

## 5. 覆盖目标

- **功能覆盖**：后续阶段按候选行为族建立覆盖组，默认目标为 100%（`guide_doc/ut_coverage.md`），至少覆盖：8 个端口各自有效/无效及 `hasException` 组合；s1 两个组选择与 s2 组间选择；`currentExcp` 替换/保持/flush 清空；每次 flush 对 s0/s1/s2/current 的命中与旁路；`exceptionVec` 可用位逐位与组合；robIdx 比较的 flag/value/isFormer 方向与并列；CSR 的 `satp/vsatp/hgatp` 0/8/9 及 `priv_virt/priv_dmode/isHyper/vaNeedExt` 交叉；`gpaddr/isForVSnonLeafPTE` 透传；所有地址模式边界位（38/40/47/49 等）。`weight=0` 诊断点不计入必达目标。
- **原生覆盖**：本轮启用 `ut_line_coverage=true` 与默认阈值 `line 99% / branch 99% / toggle 90%`。覆盖计数只说明情况出现过，不能替代断言；每个零点必须在后续覆盖审阅中按 `gap/justified/optional` 分类并给出精确 selector 与依据，不得删除 bin、降低 goal、缩小交叉或扩大排除范围来取绿色。
- **行为验证目标**：每个 active 场景在真实原生 DUT 上按当前 seed 执行，每个 `planned` 矩阵单元通过 `ut_check` 用独立预期比较；失败保留 FAIL 并归因，设施错误先修复，不保留 `assert False` 或放宽断言。

## 6. 退出条件

本任务区分两种交付，文档完成、执行完成与硬件通过分别判定：

### 6.1 交付 A：必须硬件通过的验证交付

同时满足以下条件才可声称“硬件通过 / 验收通过”：

1. 所有必验要求具备 `confirmed` 独立依据（启动时已提供且未变化的资料或 owner 确认），无 `inferred/open` 残留；本文 §3 的待确认项全部关闭，且经操作者恢复/确认后重新盘点。
2. 环境、模型、比较器与覆盖采集自检通过；每个 active 场景在由当前 RTL 哈希构建的真实原生 DUT 上、在当前固定 seed 下真实执行；每个 `planned` 单元有 `ut_check` 比较证据；所有节点 PASS，无 FAIL/ERROR/INCOMPLETE/UNCERTAIN，无设施错误；任何真实 RTL 失败都必须作为 open bug 归因并阻止“硬件通过”。
3. 功能覆盖达标（默认 100%）；原生行/分支/翻转达到默认阈值（99%/99%/90%）或所有零点经有依据分类且无未决 `gap`；未靠删 bin/降目标/缩小交叉/扩排除取得结果。
4. 完整运行与构建回执冻结（run id、精确 nodeid、构建身份、seed、源码哈希一致），`UTProject(action="summary")` 生成交付报告与机器摘要，且所有问题状态清晰。

### 6.2 交付 B：如实披露未完成范围的报告交付

在无法满足交付 A 时，可交付一份可复核报告，必须同时满足：

1. 交付全部当前工件：`results/input_inventory.json`、设计规格、验证规格、环境/模型/比较器/用例、真实运行结果（含失败）、覆盖记录、`docs/bugs/open|closed` 与生成的报告；每条结论绑定实际 run id、精确 nodeid、构建身份与 seed。
2. 如实披露：未确认/inferred/open 的要求、未运行或不可观察范围（含本文所有观察缺口）、真实 FAIL/缺陷及归因证据、覆盖缺口与残余责任、下一步与关闭条件；不得把 `inferred/open/未运行/FAIL` 写成 PASS，不得声称整个 DUT 或硬件验收通过。
3. 未完成项保持 INCOMPLETE/FAIL 等真实状态，并写明需要补充的证据或由谁承接；报告可声明“约定的已执行范围通过”，但不能扩成“没有 bug”。

### 6.3 本轮默认约定

启动时没有独立 ExceptionInfoGen 资料（`documents: {}`），任务为 `derive` 模式且用户要求“报告验证结果、发现的问题和限制”。因此本轮以**交付 B 的报告交付**为默认可达退出；交付 A 仅在操作者提供/确认独立依据并使 §6.1 全部门槛通过后才成立。若操作者认为关键条件不明确，需在后续阶段开始前确认：(a) 是否只接受报告交付，或要求补资料后按交付 A 验收；(b) 生成 SV 端口裁剪与常量连接是否就是验收入口合同；(c) 复位与并列 tie-break 的期望。

## 7. 结构化合同与观察点精度

DUT 功能理解阶段按 `guide_doc/ut_contracts.md` 将行为族、要求与检查点写入下方 `kind: design` 块：5 个行为组（FG-IN/FG-SELECT/FG-HIST/FG-OUT/FG-OBS）、10 条要求（EI-*）和 10 个检查点（CK-*）。启动时没有独立资料（`UTProject(action="inspect")` 返回 `documents: {}`），因此全部要求保持 `inferred` 或 `open`，没有 `confirmed` 项；来源指向实际 RTL/Scala 位置，下一步确认动作见每条 `next_action`。这些条目是后续行为分组、场景矩阵和检查点实现的起点，不声称已验证 DUT。

### 7.1 观察点精度与未证明项

三向核对（规格语义、源码读写者、实际导出端口）结果如下；未确认字段不作为已排除项，也不因端口缺失而删去源码/消费者要求。

| ID | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-1 | `exceptionInfo` 有效标志（`currentValid`） | 1b | 无：`io_exceptionInfo_valid` 未导出，`currentValid` 仅内部（SV `:242,466`） | 交付方需知道何时采样 `exceptionInfo`（Scala `:62` 注明 `don't have valid`，真实采样合同待确认） | 无端口且无直接合法观察路径；内部波形只作诊断 | 取得消费者采样合同或由顶层导出 valid | 上层 ROB/交付接口与顶层集成 | 不能从端口断言输出有效；"无异常"与"未更新"不可区分 |
| OBS-2 | `vstart`、`vl` | 各 `log2Up(VLEN)+1` 位 | 无：Scala `ExceptionOut :49-50` 声明，生成 SV 顶层无输出 | 异常交付消费者可能需要向量起止信息（合同待确认） | 源码有而生成端口无；裁剪来源未确认，属缺陷候选/有理由裁剪待分诊 | 提供生成配置/基线确认裁剪意图，或补充导出/上层承接 | 顶层生成配置与消费者 | `vstart/vl` 本层未验证；要求不得缩小到三个导出端口 |
| OBS-3 | `robIdx` 与 `uopIdx` | `flag(1)+value(8)+isFormer(1)`、`uopIdx(3)` | 无输出；`uopIdx` 输入也不存在，s2 两个输入均接 `3'h0`（SV `:1363,1392`） | 消费者按 `robIdx` 身份/顺序识别异常并匹配 ROB（合同待确认） | 无端口观察；源码 `isOlder` 的 `uopIdx` 比较在生成 RTL 退化，s1 组选由 `isFormer` 并列规则替代 | 提供身份/顺序导出需求或消费者合同；确认 `uopIdx` 裁剪与常量化语义 | 顶层集成与 ROB | 无法从端口确认选中候选身份与并列 tie-break；不同身份但相同 payload 不可区分 |
| OBS-4 | `exceptionVec` 可驱动位 | `ExceptSparseVec`（Scala 全宽）；各端口子集 | 输入仅暴露表 §1.3 所列位；未暴露位在组选连接处接 `0`（SV `:1116-1124,1186-1199,1213-1227`） | 上游 producer 生成异常向量；下游可能依赖原因位（合同待确认） | 逐端口裁剪是有理由配置还是缺陷尚未确认；按实际端口登记合法域 | 提供配置/基线确认逐端口异常位映射；若为缺陷则归档并修订规格 | 生成配置与上游 producer | 缺失位不可驱动；不能把常量 0 当作"已覆盖该异常位" |
| OBS-5 | `vaNeedExt`、`isHyper`、`gpaddr`、`isForVSnonLeafPTE` 常量连接 | 1b/1b/64b/1b | req_5：`vaNeedExt=1`、`gpaddr=0`、`isForVSnonLeafPTE=0`；req_6：`vaNeedExt=1`；req_7：`vaNeedExt=0`、`isHyper=0`（SV `:1224-1227,1262,1300-1301`） | 上游 producer 对这些字段赋值；下游消费 `gpaddr/isForVSnonLeafPTE` | 常量来源未确认，合法输入域受限 | 配置/基线或 producer 合同确认连接语义 | 上游 producer 与生成配置 | 对应字段在这些端口不能独立驱动；不能以常量值构造该端口的独立覆盖 |
| OBS-6 | 导出地址与直通字段 | `vaddr/gpaddr` 各 64b、`isForVSnonLeafPTE` 1b | `io_exceptionInfo_vaddr/gpaddr/isForVSnonLeafPTE`（SV `:189-191,1409-1432`） | 异常交付消费者使用地址/PTE 标志（合同待确认） | 导出字段宽度与端口可完整观察；地址扩展语义仍需独立 CSR/架构合同 | 取得独立 CSR/架构/消费者合同确认模式编码与输出合法采样条件 | 上游 CSR 与架构合同 | 可观察不等于 oracle 已确认；`vaddr` 扩展规则目前为 inferred |

### 7.2 源码读写者与实际端口位置

| 行为/信号 | 写者位置 | 读者位置 | 实际端口位置 |
|---|---|---|---|
| `io_req_0..7` 与 `MemExceptionInfo` | 上游 producer（Scala `:56` 注释列出 loadUnit/storeUnit/storeQueue/LoadQueue/Atomics） | s0 采样（SV `:481-729`）、s1 组选（SV `:981-1338`）、s2 组选（SV `:1339-1408`） | 顶层输入 SV `:59-188`；内部类型 Scala `:32-45` |
| `io_redirect`（`valid/level/robIdx`） | 上层 redirect 逻辑（工作区未提供 producer） | `needFlush` 式过滤位于 s0/s1/s2/current（SV `:470-479,537-604,994-1010,1104-1111,1174-1181,1202-1209,1240-1247,1278-1285,1352-1359,1381-1388`） | 顶层输入 SV `:49-53` |
| `io_fromCsr` | CSR 寄存器（工作区未提供） | `GenExceptionVa` 输出组合（SV `:1409-1429`；Scala `:68-124,203-204`） | 顶层输入 SV `:54-58` |
| `currentValid` / `currentExcp` | 异步复位与流水更新（SV `:466-534`；Scala `:126-127,183-197`） | 输出组合（SV `:1409-1432`） | `currentValid` 未导出；`currentExcp` 仅部分字段导出 |
| `exceptionInfo` 输出 | currentExcp 与组合地址扩展 | 外部消费者（工作区未提供） | 顶层输出 SV `:189-191`；Scala `ExceptionOut :47-53` 额外声明 `vstart/vl` |

检查点设计须以本节观察清单为约束：对 OBS-1..5 的字段不得宣称已完成端口级检查；动态阶段可用内部波形作诊断，但不能替代消费者合同或导出端口证据。

### 7.3 规格复核记录（3.4.2）

本次在无独立 ExceptionInfoGen 资料（`UTProject(action="inspect")` 返回 `documents: {}`）的条件下，对照真实 RTL/Scala 源码复核了 5 个行为组、10 条要求与 10 个检查点：

- **核对范围**：FG-IN/FG-SELECT/FG-HIST/FG-OUT/FG-OBS 的 behavior/source/responsibility/requirements 归属；EI-IN-ADMIT、EI-FLUSH、EI-SEL-OLDEST、EI-SEL-TIE、EI-HIST-UPDATE、EI-RESET、EI-VA-EXT、EI-OUT-PASS、EI-OBS-VALID、EI-OBS-PORT 的 statement/precondition/observation/timing/source/basis/next_action；10 个 CK 与所属 FC 的唯一引用及 stimulus/observation/comparison/完成义务。
- **实际核对**：逐段对照 `ExceptionInfoGen.sv` 端口 L46-L192、历史更新 L460-L534、s0/s1 过滤 L481-L729、s1 组选 L981-L1338、s2 组选 L1339-L1408、输出 L1409-L1432，以及 `SelectOldest.sv` L100-L137、`SelectOldest_2.sv` L35-L59 与 `ExceptionInfoGen.scala` L32-L204；确认 s0/s1/s2 每级 redirect 过滤、currentValid 清空条件、循环 ROB 比较表达式、VA 扩展五路径与逐端口裁剪/常量连接均与规格一致，未发现遗漏的独立功能承诺或错误引用。
- **实际修正**：3.3 阶段为 10 个 CK 的 comparison 补充显式完成义务；3.4.2 未改动要求/检查点语义，仅在本文记录复核结论与残余。
- **逐行映射**：启动时 `documents: {}`，没有可映射的独立文本资料，按 `guide_doc/ut_stages.md` 跳过 `ExceptionInfoGen-line-map.md`，未补造映射。
- **待确认项**：10 条要求仍保持 `inferred`/`open`（依据仅为 RTL/Scala，不构成 confirmed）；缺独立 ExceptionInfoGen 行为合同、RobPtr/flush/tie-break 合同、复位/初始化与 CSR 模式编码合同、生成 SV 端口裁剪/常量连接配置基线、消费者有效/字段交付合同。关闭条件见 §3 与各条 `next_action`；本轮不声称已验证或硬件通过。

```yaml
kind: design
dut: ExceptionInfoGen
behavior_groups:
- id: FG-IN
  behavior: 多路请求在 s0 采样，按 redirect needFlush 与 exceptionVec.hasException 过滤后进入 s1 流水候选
  source: ExceptionInfoGen/ExceptionInfoGen.sv#L481-L606
  responsibility: 本层 ExceptionInfoGen 接收并过滤 io_req_0..7 与 io_redirect；上游 producer 的合法编码、互斥与时序由上层合同承接；本层不生成 exceptionVec
  requirements:
  - EI-IN-ADMIT
  - EI-FLUSH
- id: FG-SELECT
  behavior: s1 两个 4 路组内选择最老异常，s2 在两组结果间选择最老异常并整包传递选中 payload
  source: ExceptionInfoGen/ExceptionInfoGen.sv#L981-L1408
  responsibility: 本层 SelectOldest/SelectOldest_2 与顶层组合选择；上游同拍多异常产生条件与独立 tie-break 合同由上层承接
  requirements:
  - EI-SEL-OLDEST
  - EI-SEL-TIE
- id: FG-HIST
  behavior: 上升沿维护 currentExcp 的替换/保持与 currentValid 的置位/清除，异步复位只清 currentValid
  source: ExceptionInfoGen/ExceptionInfoGen.sv#L466-L534
  responsibility: 本层异常历史寄存器；复位后未初始化状态期望与下游采样时机由上层复位/消费者合同承接
  requirements:
  - EI-HIST-UPDATE
  - EI-RESET
- id: FG-OUT
  behavior: 按 currentExcp 与当前 CSR 组合产生 exceptionInfo.vaddr 地址扩展，并直通 gpaddr/isForVSnonLeafPTE，输出无 valid 握手
  source: ExceptionInfoGen/ExceptionInfoGen.sv#L1409-L1432
  responsibility: 本层地址扩展与直通输出；架构/CSR 合法模式编码及下游如何判定样本有效由上层合同承接
  requirements:
  - EI-VA-EXT
  - EI-OUT-PASS
- id: FG-OBS
  behavior: 语义字段相对实际导出端口的观察缺口与逐端口裁剪/常量连接域
  source: ExceptionInfoGen/ExceptionInfoGen.sv#L46-L192
  responsibility: 本层记录未导出字段和裁剪端口作为未证明项；导出需求、生成配置确认与消费者合同由顶层/操作者承接
  requirements:
  - EI-OBS-VALID
  - EI-OBS-PORT
requirements:
- id: EI-IN-ADMIT
  statement: 每路 io_req_i 在上升沿采样进入 s1；仅当 io_req_i_valid=1、该端口 robIdx 未被同拍 io_redirect 按 needFlush 命中、且该端口可用 exceptionVec 位按位
    OR 为 1 时，才成为后续组选候选；有效候选的 vaddr/vaNeedExt/isHyper/gpaddr/isForVSnonLeafPTE 整包随流水传递。
  precondition: 复位已按当前合同处理；输入为二值合法电平；exceptionVec 仅驱动实际导出位，未导出位在模块内接常量 0；redirect 与 req 可同拍改变。
  observation: 候选最终通过 io_exceptionInfo_vaddr/gpaddr/isForVSnonLeafPTE 间接观察；exceptionVec/hasException 与 s1/s2 有效位未导出，内部波形仅作诊断；被过滤候选不得改变后续
    currentExcp 对应的输出。
  timing: 周期 T 的输入在上升沿 T1 采样为 s1Valid/s1Bits；s1 组合过滤组选；T2 采样为 s2Valid/s2Bits；T3 更新 currentExcp；之后输出组合可见，流水延迟固定为 3 个寄存器级（输入拍至
    currentExcp 更新拍）。
  source: ExceptionInfoGen/ExceptionInfoGen.sv#L481-L729
  basis: inferred
  next_action: 向设计负责人取得独立 ExceptionInfoGen 行为与合法输入域合同，重启盘点后核对采样/过滤/延迟并升级依据。
- id: EI-FLUSH
  statement: io_redirect_valid=1 时按 RobPtr needFlush 关系过滤候选并决定 current 清空：RTL 条件包含 level 下同槽且 isFormer 相同，或循环 ROB 年龄比较（flag/value），或同槽
    isFormer 0→1 关系；该过滤分别作用于 s0 入队、s1 组选有效、s2 组间选有效及 currentValid 清除判定，且各拍使用当前拍的 io_redirect。
  precondition: io_redirect_valid/bits 按合法 redirect 协议驱动；robIdx 的 flag/value/isFormer 语义来自上层 RobPtr 合同；当前仅有 RTL 反推公式，独立 flush
    合同缺失。
  observation: 通过输出字段是否更新/保持及 currentValid 清除后的可观察后果间接观察；currentValid 与 s0/s1/s2 有效位未导出，内部波形仅作诊断；禁止副作用为被 flush 候选不得在后续有效时刻成为选中结果。
  timing: s0 过滤在输入采样沿生效；s1/s2 过滤在其组合选择拍生效；current 过滤在上升沿更新 currentValid 时采样判定；redirect 可组合改变同拍选择结果。
  source: ExceptionInfoGen/ExceptionInfoGen.sv#L470-L606
  basis: inferred
  next_action: 取得 RobPtr.needFlush 与 redirect level/age/isFormer 的独立接口合同及合法 producer 序列，确认后补成对样本的 oracle。
- id: EI-SEL-OLDEST
  statement: s1 在 req_0..3 与 req_4..7 两组四路内分别选出最老有效异常，s2 再在两组结果间选出最老；比较使用循环 ROB 年龄关系并带 isFormer 同槽规则；任一路有效候选存在时输出有效，并把被选中候选的全部
    payload 字段传至 s2/currentExcp。
  precondition: 候选满足 EI-IN-ADMIT/EI-FLUSH；同拍可有多个候选；robIdx 的循环顺序与 isFormer 含义按上层 RobPtr 合同（尚未独立确认）。
  observation: 选中候选的 vaddr/gpaddr/isForVSnonLeafPTE 可从最终输出间接区分（字段取可区分值）；robIdx/uopIdx/exceptionVec 无导出端口，仅能借内部波形诊断；未选中候选的
    payload 不得影响输出。
  timing: s1 组选为 s1Bits 寄存后的组合逻辑；s2 组间选为 s2Bits 寄存后的组合逻辑；组选结果在下一上升沿进入 currentExcp，整体延迟见 EI-IN-ADMIT。
  source: ExceptionInfoGen/ExceptionInfoGen.sv#L981-L1408
  basis: inferred
  next_action: 取得独立 RobPtr 顺序/isFormer/并列合同与 producer 同拍多异常许可，构造可区分循环比较与朴素数值比较的成对样本。
- id: EI-SEL-TIE
  statement: 当候选 robIdx 完全相同且 isFormer 相同时，生成 RTL 比较谓词判前项非更老而选择后项（s1 偏向后编号端口/后项节点，s2 偏向组 1）；uopIdx 在 s1 无端口、在 s2 恒接 0，故同身份下不再按
    uopIdx 区分。独立设计要求的并列优先级与同身份多 payload 处理尚未确认。
  precondition: 同组或跨组存在两个 robIdx(flag/value/isFormer) 完全相同的有效候选，且其可观察 payload 不同（用于区分选中项）；上游是否允许同身份多路异常尚未确认。
  observation: 可通过最终输出的 vaddr/gpaddr/isForVSnonLeafPTE 区分选中项；隐藏的 uopIdx 与 robIdx 不可从端口观察；若两候选可观察字段相同则结果不可区分。
  timing: 与 EI-SEL-OLDEST 同拍组合选择；s1 淘汰发生于组选拍，s2 发生于组间选拍。
  source: ExceptionInfoGen/SelectOldest.sv#L100-L137
  basis: open
  next_action: 向设计负责人确认相同 robIdx/isFormer 并列时的独立 tie-break 合同及 uopIdx 裁剪语义；若确认与 RTL 冲突则归档缺陷候选。
- id: EI-HIST-UPDATE
  statement: 上升沿更新 currentExcp/currentValid：currentValid=0 时 currentExcp 无条件装入 s2 选择输出（即使 outValid=0），且 outValid=1 时 currentValid
    置 1；currentValid=1 时仅当 outValid=1 且 currentExcp 严格晚于 oldestBits（循环 ROB 比较或同槽 isFormer/uopIdx 规则）才替换 currentExcp；currentValid=1
    且 redirect 命中 currentExcp 且本拍 outValid=0 时清 currentValid，其余情况 currentValid 保持。
  precondition: 复位释放后运行；输入合法且按 EI-FLUSH/EI-SEL-OLDEST 产生 outValid/outBits；currentExcp 的隐藏身份字段来自先前候选；reset 之外无同步清除。
  observation: currentExcp 相关输出中 vaddr/gpaddr/isForVSnonLeafPTE 可直接观察，vaNeedExt/isHyper 通过 vaddr 扩展间接影响；currentValid 与 currentExcp.robIdx/uopIdx
    无导出端口，状态判定仅能由输出变化与内部波形诊断支持。
  timing: 所有更新在 posedge clock 同步发生；使用同拍组合 s2 选择输出；输出在上升沿后组合反映新 currentExcp；无额外流水级。
  source: ExceptionInfoGen/ExceptionInfoGen.sv#L466-L534
  basis: inferred
  next_action: 取得异常历史替换/保持/清空优先级的独立合同与有效标志消费者协议，确认 outValid 与 redirect 同拍时的期望。
- id: EI-RESET
  statement: reset 为高有效异步复位，只将 currentValid 清为 0；currentExcp、s1Valid/s1Bits、s2Valid/s2Bits 没有复位分支，仅在 ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT
    宏下初始化，否则保持上电/先前值；复位后首个合法候选到达前输出取决于这些未初始化寄存器，本层没有独立的复位后输出期望。
  precondition: reset 脉冲或保持可为任意时钟相位；需明确构建是否定义 RANDOMIZE/RANDOMIZE_REG_INIT/ENABLE_INITIAL_REG_；还需上层复位序列保证合法采样点。
  observation: 端口 vaddr/gpaddr/isForVSnonLeafPTE 在复位及释放后直接反映未初始化/保持的 currentExcp；currentValid 与内部寄存器状态未导出，内部波形仅作诊断，不能把未初始化值当作固定期望。
  timing: reset 上升沿异步清 currentValid；currentExcp/s1/s2 仅在 posedge clock 写入；reset 不清除它们。
  source: ExceptionInfoGen/ExceptionInfoGen.sv#L466-L781
  basis: open
  next_action: 取得上层复位/启动合同与原生构建寄存器初始化宏配置，明确复位后合法采样条件、输出期望及在途条目取消边界。
- id: EI-VA-EXT
  statement: io_exceptionInfo_vaddr 在 currentExcp.vaNeedExt=1 时按 isVirt=(io_fromCsr_priv_virt | currentExcp.isHyper) 与 CSR
    模式选择组合扩展：Bare 零扩展 vaddr[47:0]；Sv39 符号扩展 vaddr[38:0]；Sv48 符号扩展 vaddr[47:0]；Sv39x4 零扩展 vaddr[40:0]；Sv48x4 零扩展 vaddr[49:0]；无匹配输出
    0。非虚拟路径在 dmode==3 时取 Bare，否则按 satp mode 0/8/9；虚拟路径按 vsatp mode 8/9 取 Sv39/Sv48，vsatp=0 时按 hgatp mode 0/8/9 取 Bare/Sv39x4/Sv48x4。vaNeedExt=0
    时原样直通 vaddr。
  precondition: currentExcp 已由合法候选装载或复位后状态已知；CSR mode 输入按合法编码驱动（dmode、satp/vsatp/hgatp），具体合法集合与非法编码语义待独立架构/CSR 合同确认；vaddr
    为 64 位地址域。
  observation: io_exceptionInfo_vaddr[63:0] 端口可直接观察完整结果；当前模式选择与扩展方向由输出高/低边界位判定；gpaddr/isForVSnonLeafPTE 不可反推模式。
  timing: 纯组合路径：currentExcp、vaNeedExt 或 io_fromCsr 任一变化在同拍改变 io_exceptionInfo_vaddr，不等待时钟沿。
  source: ExceptionInfoGen/ExceptionInfoGen.sv#L1409-L1430
  basis: inferred
  next_action: 向架构/CSR 负责人取得模式编码与地址扩展合同（含 ModeM 值、0/8/9 合法性和非法编码/优先级），替换 RTL 同源期望。
- id: EI-OUT-PASS
  statement: io_exceptionInfo_gpaddr[63:0] 与 io_exceptionInfo_isForVSnonLeafPTE 直接取 currentExcp 对应字段，无地址变换；除复位/未初始化外仅当 currentExcp
    被替换时变化。输出无 valid/ready 握手，消费者需依据外部协议判断样本有效；生成 SV 也未导出 vstart/vl。
  precondition: currentExcp 已被合法候选装载；gpaddr/isForVSnonLeafPTE 来自各端口可驱动或常量连接字段（见 EI-OBS-PORT）；下游采样协议与有效判定合同未确认。
  observation: io_exceptionInfo_gpaddr/isForVSnonLeafPTE 端口直接观察；有效性、robIdx、vstart/vl 未导出，不能由端口观察。
  timing: 组合跟随 currentExcp 寄存器；currentExcp 在上升沿更新后同拍可见；CSR 变化不影响这两个直通字段。
  source: ExceptionInfoGen/ExceptionInfoGen.sv#L1431-L1432
  basis: inferred
  next_action: 取得下游消费者采样/有效协议与 vstart/vl 是否需要交付的独立合同，明确端口缺失的责任归属。
- id: EI-OBS-VALID
  statement: 语义类型 MemExceptionInfo/ExceptionOut 声明了 vstart、vl、robIdx、uopIdx、exceptionVec、vaNeedExt、isHyper 及异常输出有效语义（Scala
    :62 注释无 valid），但生成 SV 顶层只导出 vaddr/gpaddr/isForVSnonLeafPTE，缺少 io_exceptionInfo_valid/vstart/vl 及身份/原因字段输出。本层要求不得因端口现状缩小为三个可观察字段；缺失字段的正确性未建立。
  precondition: 当前验收入口为生成 SV 顶层端口清单（SV :46-192）；生成配置/裁剪来源与消费者对缺失字段的需求尚未确认。
  observation: 实际可观察仅为三个导出端口；vstart/vl/valid/robIdx/uopIdx/exceptionVec/vaNeedExt/isHyper 只能经内部波形作诊断或完全不可得；不得用零值填充冒充结果。
  timing: 缺失字段无端口时序可核对；已导出字段的时序见 EI-VA-EXT/EI-OUT-PASS。
  source: ExceptionInfoGen/ExceptionInfoGen.scala#L32-L53
  basis: open
  next_action: 请操作者确认生成 SV 是验收入口且裁剪为有意配置，并提供消费者合同与 vstart/vl/valid 是否必须导出的决定；必要时补顶层导出或明确上层承接。
- id: EI-OBS-PORT
  statement: 生成 SV 的 8 路 req 端口并非统一 MemExceptionInfo：req_0/1/2/6 暴露 exceptionVec 位 {23,21,19,15,13,7,6,5,4,3}；req_3/4 仅 {23,19,15,7,6,3}，缺位在组选连接处接
    0；req_5 仅 {19,7} 且 vaNeedExt 接 1、gpaddr 接 0、isForVSnonLeafPTE 接 0；req_6 vaNeedExt 接 1；req_7 vaNeedExt 接 0、isHyper 接 0；所有端口无
    uopIdx/vstart/vl 输入。哪些裁剪/常量是配置意图、哪些是缺陷候选尚未确认，合法输入域按实际端口登记。
  precondition: 只从实际导出端口驱动；未导出位不能独立驱动；producer 与生成配置基线未在盘点到文档中确认。
  observation: 逐端口可驱动 exceptionVec 位与常量连接字段不可从顶层独立改变；其影响最终只能通过三个导出字段间接观察；不得把常量 0/1 当成该端口已覆盖对应字段。
  timing: 输入端口宽度/常量在结构上固定，不随拍变化；其余时序同 EI-IN-ADMIT/EI-SEL-OLDEST。
  source: ExceptionInfoGen/ExceptionInfoGen.sv#L59-L192
  basis: open
  next_action: 取得生成配置/基线或 producer 连接资料，确认每路 exceptionVec 裁剪位与常量连接的语义；如确认缺陷则归档并同步合法域与覆盖。
checkpoints:
- id: CK-ADMIT
  requirement: EI-IN-ADMIT
  stimulus: 复位释放后逐端口驱动 valid=0/1、exceptionVec 可驱动位为全 0/单 1/多 1、各 payload 字段取可区分值，并加入同拍 redirect 命中/不命中；覆盖单路与多路并发。
  observation: 在采样沿后的 s1/s2/currentExcp 流水周期读取 io_exceptionInfo_vaddr/gpaddr/isForVSnonLeafPTE；内部 s1Valid/s1Bits/s2Valid/s2Bits
    波形仅作诊断；记录各候选最终生效拍。
  comparison: 与独立管道模型按合法输入、hasException OR、needFlush 规则和固定 3 级延迟逐拍比较是否被接收、选中 payload 及输出生效拍；无异常/被 flush 候选不得改变输出。完成义务：所有已注入候选按固定延迟结清（每个有效候选在 3 拍内出现在输出或已被更老/flush 覆盖），并在有限观察窗口内确认无额外输出变化。
- id: CK-FLUSH
  requirement: EI-FLUSH
  stimulus: 针对 s0/s1/s2/current 各位置分别构造 redirect.valid=1，覆盖 level=0/1、robIdx 相同/更老/更新（含 flag 回绕）、isFormer 0/1 组合，并同时有/无新候选（outValid=0/1）。
  observation: 在对应拍和后续拍读取输出字段是否更新或保持；currentValid 清除通过后续行为间接观察，内部波形仅诊断；记录同拍 redirect 对选择/清空的组合影响。
  comparison: 与独立 needFlush 模型逐项比较四级过滤结果和 current 状态后果；独立 flush 合同确认前保留 inferred 标记，不把 RTL 公式当作已确认 oracle。完成义务：每个 redirect 位置/条件样本在对应拍及后续流水窗口内均完成状态后果核对，且无未解释的保持/更新。
- id: CK-SEL-OLDEST
  requirement: EI-SEL-OLDEST
  stimulus: 同拍注入多个非零异常候选，分别位于同一组和跨两组；构造 robIdx flag/value 跨越回绕边界、不同 isFormer、以及可区分 payload 字段；同时包含无效、hasException=0 和有效候选混合。
  observation: 在组选后的 s2 级与 currentExcp 装载拍读取输出三个字段；内部 s1Oldest/s2SelectOldest 波形仅诊断；核对未选中候选 payload 不影响结果。
  comparison: 与独立最老比较模型按确认的循环 ROB 年龄/isFormer 规则比较胜出候选和全部可观察输出；必须包含能区分循环比较与朴素无符号比较的成对样本。完成义务：每组/跨组样本的胜出候选在 3 拍内反映到输出，所有未选中候选均确认无副作用。
- id: CK-SEL-TIE
  requirement: EI-SEL-TIE
  stimulus: 构造同组与跨组两路候选，robIdx(flag/value/isFormer) 完全相同而 vaddr/gpaddr/isForVSnonLeafPTE 可区分；在无法驱动 uopIdx 的端口条件下重复同拍样本。
  observation: 读取最终输出三个字段判断实际选中项；记录隐藏 uopIdx 在生成 RTL 恒 0 的结构事实（端口无输入、s2 常量 0）。
  comparison: 按待确认 tie-break 合同比较；在没有独立合同前只能记录 RTL 观察（后项/高编号优先）为 inferred/open，不能称为正确性通过。完成义务：并列样本的可观察结果被记录并与待确认合同对账；独立合同缺失时保持 open，不算完成检查。
- id: CK-HIST-UPDATE
  requirement: EI-HIST-UPDATE
  stimulus: 构造连续流水序列：无候选空拍、首个候选、currentValid=1 时到达更老/较新/相同身份候选、currentValid=1 时同拍 redirect 命中 current 且 outValid=0/1，以及候选
    payload 可区分的历史链。
  observation: 在 currentExcp 更新拍及其后读取三个导出字段；currentValid/robIdx/uopIdx 只能参考内部波形诊断；记录替换、保持、清空及无 outValid 时 currentExcp 是否装载。
  comparison: 与独立状态机模型逐拍比较 currentExcp 替换/保持/清空后果和端口输出；缺少独立有效/清空优先级合同时将同拍冲突期望标 open。完成义务：每段历史链在每次上升沿后核对替换/保持/清空后果，冲突优先级未确认项保持 open。
- id: CK-RESET
  requirement: EI-RESET
  stimulus: 建立已知历史状态后施加异步 reset 脉冲/保持，复位期间与释放后前若干拍不注入候选，随后注入首个合法候选；在两种构建初始化宏配置下分别记录。
  observation: 监测 reset 前后及释放后的 io_exceptionInfo_vaddr/gpaddr/isForVSnonLeafPTE；记录构建宏与初始化方式；内部 currentValid/currentExcp 波形仅诊断。
  comparison: 复位后未初始化阶段不设虚假固定期望并标 open；独立复位合同确认后比较合法采样点，首个候选之后的输出由 CK-ADMIT/CK-HIST-UPDATE 判据核对。完成义务：复位期间与释放后首个合法候选前不设虚假期望，合法采样点后由 CK-ADMIT/CK-HIST-UPDATE 完成逐拍核对。
- id: CK-VA-EXT
  requirement: EI-VA-EXT
  stimulus: 固定 currentExcp.vaddr 覆盖 bit 38/40/47/49 及高位符号边界，逐一改变 vaNeedExt、priv_virt、isHyper、priv_dmode、satp/vsatp/hgatp 模式组合（合法
    0/8/9 与非法编码分列），并在不等待时钟下改变 CSR。
  observation: 在组合稳定后读取 io_exceptionInfo_vaddr[63:0]，核对各模式位扩展/零扩展结果与 CSR 同拍变化；保持不变时确认无时钟延迟。
  comparison: 与独立地址扩展公式按各模式位定义比较完整 64 位值；非法编码/优先级在独立架构合同缺失时保持 open，不把 RTL 输出 0 当作已确认 oracle。完成义务：全部模式×边界位组合在组合稳定后完成 64 位比较，非法编码项保持 open。
- id: CK-OUT-PASS
  requirement: EI-OUT-PASS
  stimulus: 选中 gpaddr/isForVSnonLeafPTE 取可区分值的候选；随后保持电流异常不变而改变 CSR，再替换 currentExcp，观察直通字段。
  observation: 读取 io_exceptionInfo_gpaddr/isForVSnonLeafPTE 在 CSR 变化、时钟推进和 currentExcp 替换后的值；确认输出无 valid/ready 握手且无法从端口判断有效性。
  comparison: 与独立模型比较直通值保持/更新时机，并与 EI-VA-EXT 区分 CSR 对 vaddr 的组合影响；有效性协议不存在时记为观察缺口而非 PASS。完成义务：直通字段在 CSR 变化与 currentExcp 替换后完成保持/更新比较；有效性协议缺口记录为未证明。
- id: CK-OBS-VALID
  requirement: EI-OBS-VALID
  stimulus: 进行源码类型、生成顶层端口与逐字段引用的三向核对；构造同可观察字段/不同隐藏字段或不同有效状态的输入样本，检查是否能从端口区分。
  observation: 列出实际导出端口（仅 vaddr/gpaddr/isForVSnonLeafPTE）与缺失字段（valid/vstart/vl/robIdx/uopIdx/exceptionVec/vaNeedExt/isHyper/currentValid）；内部波形仅补充诊断。
  comparison: 无数值比较；确认规格未把需求缩小到现有端口，记录每个缺失字段的消费者影响、关闭条件与承接方，并保持 open 直到独立资料确认。完成义务：三向核对清单覆盖所有缺失字段并记录关闭条件/承接方；无端口字段保持 open。
- id: CK-OBS-PORT
  requirement: EI-OBS-PORT
  stimulus: 按实际端口逐路驱动可驱动 exceptionVec 位与 vaNeedExt/isHyper/gpaddr/isForVSnonLeafPTE，构造选择结果与字段值映射；对未导出位/常量字段只记录结构事实不伪造驱动。
  observation: 核对顶层端口清单与 SelectOldest 各组连接处常量 0/1（SV :1116-1124 等）；通过三个导出字段观察这些端口对选择与输出的实际影响。
  comparison: 与逐端口位集合/常量清单及待确认配置基线比较；未导出位不能标为已覆盖，常量连接未确认前保持 open 并记录合法域限制。完成义务：逐端口可驱动位/常量清单与实际端口一致，未导出位/常量项保持 open 且不被计为已覆盖。
```
