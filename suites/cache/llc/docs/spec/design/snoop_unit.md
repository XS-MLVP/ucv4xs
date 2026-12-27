
# snoop_unit 设计规格

## 范围与来源

- 本次 DUT 为 `llc/snoop_unit`，RTL 顶层为 `SnoopUnit`，配置为 `DefaultConfig`。基线由 `baseline.json` 给出：公开主线提交 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`。
- 本次工程为 `ut_project`，由 `UTProject(action="inspect")` 和 `UTProject(action="scaffold")` 盘点；输入盘点记录为 `ut_project/results/input_inventory.json`，登记的 DUT 为 `snoop_unit`，测试入口为 `tests`，设计/验证规格分别为 `docs/spec/design/snoop_unit.md` 与 `docs/spec/verification/snoop_unit.md`。
- 资料模式为 `derive`：`input_inventory.json` 的 `documents` 为空，没有启动时提供的独立接口或微架构文档。因此，版本、输入闭包和覆盖策略可由本地权威输入确认；RTL 所体现的功能规则只能保持 `inferred` 或 `open`，不能标为 `confirmed`。
- 本次实际 RTL 闭包仅包含两份文件，均位于 `inputs/rtl/`：
  - `inputs/rtl/SnoopUnit.sv`，2267 行，SHA-256 `cbe45dd5ccf562a97f5dac36baced327debfc0c5559f739c414dd0a122d5b68d`。
  - `inputs/rtl/FastArbiter_119.sv`，1322 行，SHA-256 `9aac7885a70df1e709c6c4f3a8cd99482be39b0176c9a65f31f1c0b28627283f`。
- 两份 RTL 共 3589 物理行，与 `COVERAGE-POLICY.json` 的 `rtl_files=2`、`rtl_physical_lines=3589` 一致；两份文件指纹均与 `baseline.json` 及 `input_inventory.json` 一致。
- 两份文件头部均标识由 `CIRCT firtool-1.162.0-param` 生成。`SnoopUnit` 内部唯一显式子实例为 16 输入轮询仲裁器 `issueArb`，模块类型为 `FastArbiter_119`。
- `previous_project/` 仅作为只读历史交付参考。其设计规格记录旧基线提交 `5c80ed989e73627875fc0d7ff03516daee0aec84`、`firtool-1.149.0` 和旧 RTL 指纹；本次 RTL 指纹、生成器版本及 `FastArbiter_119.sv` 行数均已变化。按当前 RTL 重新核对核心匹配、分配、仲裁、输出和复位表达式后，旧规格中的主要行为描述仍与当前实现一致，但旧 RTL 原文件不在工作区，不能据此宣称已完成逐字节差分；所有验证信用必须在本次工作区重新建立。

## 参数、版本与实例绑定

- `SnoopUnit` 与 `FastArbiter_119` 均无 `parameter` 或 `localparam`，端口位宽与缓冲深度在当前 RTL 中写死。
- 关键状态为 16 个缓冲槽 `buffer_0..15`。每槽包含 `valid`、`task_set`、`task_bank`、`task_tag`、`task_replSnp`、`task_snpVec_0`、`task_txnID`、`task_chiOpcode`、`task_retToSrc`、`task_doNotGoToSD`、`ready` 与 `waitID`。
- `issueArb` 的 16 个输入有效位分别连接 `buffer_0..15` 的 `valid & ready`；`issueArb.io_out_ready` 直接连接顶层 `io_out_ready`。仲裁器内部保存 `pendingMask` 与 `rrGrantMask`。
- 顶层实例绑定和端口形状由 `inputs/rtl/SnoopUnit.sv` 第 46-169、1719-2250 行给出。当前阶段不构建、不仿真，也不以文档整理代替后续受管构建与运行证据。

## 时钟、复位与接口

### 时钟与复位

- `clock` 为 1 位输入；缓冲状态与仲裁状态在 `clock` 上升沿更新。
- `reset` 为 1 位异步高有效输入。`SnoopUnit.sv` 第 844-1038 行和 `FastArbiter_119.sv` 第 876-901 行在 `posedge clock or posedge reset` 下复位全部缓冲与仲裁寄存器。
- 当前组合表达式 `canFlow` 与 `io_out_valid_0` 不包含 `reset`。这表示复位断言期间直通路径在结构上仍可活动；该行为是否为预期、复位期间上游输入是否必须为 0、下游是否必须忽略输出，均缺少独立合同，保持 `open` 或 `inferred`。

### 输入端口

| 端口 | 方向 | 位宽 | 当前设计理解 |
|---|---|---:|---|
| `clock` | in | 1 | 时钟 |
| `reset` | in | 1 | 异步高有效复位 |
| `io_in_valid` | in | 1 | snoop 请求有效；本层无输入 ready |
| `io_in_bits_set` | in | 13 | set 地址字段 |
| `io_in_bits_bank` | in | 2 | bank 字段 |
| `io_in_bits_tag` | in | 27 | tag 字段 |
| `io_in_bits_replSnp` | in | 1 | 同时参与依赖匹配门控；输出侧未导出 |
| `io_in_bits_snpVec_0` | in | 1 | snoop vector 第 0 位 |
| `io_in_bits_txnID` | in | 12 | 事务 ID |
| `io_in_bits_chiOpcode` | in | 7 | CHI opcode |
| `io_in_bits_retToSrc` | in | 1 | retToSrc 字段 |
| `io_out_ready` | in | 1 | 下游背压 |
| `io_respInfo_{0..15}_valid` | in | 1 x 16 | 依赖检查表项有效 |
| `io_respInfo_{0..15}_bits_set` | in | 13 x 16 | 依赖表项 set |
| `io_respInfo_{0..15}_bits_tag` | in | 27 x 16 | 依赖表项 tag |
| `io_respInfo_{0..15}_bits_opcode` | in | 7 x 16 | 依赖表项 opcode；RTL 比较集合为 `{0x26, 0x7, 0xC}` |
| `io_respInfo_{0..15}_bits_reqID` | in | 12 x 16 | 命中时作为 waitID 来源 |
| `io_respInfo_{0..15}_bits_w_compack` | in | 1 x 16 | RTL 仅在值为 0 时允许匹配 |
| `io_ack_valid` | in | 1 | ack 有效 |
| `io_ack_bits_txnID` | in | 12 | ack 事务 ID |
| `io_ack_bits_opcode` | in | 7 | RTL 仅在值为 `0x2` 时允许解锁 |

### 输出端口

| 端口 | 方向 | 位宽 | 当前设计理解 |
|---|---|---:|---|
| `io_out_valid` | out | 1 | 直通或仲裁输出有效；组合表达式不依赖 `io_out_ready` |
| `io_out_bits_set` | out | 13 | 直通取 `io_in_bits_set`，否则取仲裁输出 |
| `io_out_bits_bank` | out | 2 | 直通取 `io_in_bits_bank`，否则取仲裁输出 |
| `io_out_bits_tag` | out | 27 | 直通取 `io_in_bits_tag`，否则取仲裁输出 |
| `io_out_bits_snpVec_0` | out | 1 | 直通取 `io_in_bits_snpVec_0`，否则取仲裁输出 |
| `io_out_bits_txnID` | out | 12 | 直通取 `io_in_bits_txnID`，否则取仲裁输出 |
| `io_out_bits_fwdNID` | out | 11 | 直通路径为 0；缓冲路径的仲裁输入固定为 0 |
| `io_out_bits_fwdTxnID` | out | 12 | 直通路径为 0；缓冲路径的仲裁输入固定为 0 |
| `io_out_bits_chiOpcode` | out | 7 | 直通取 `io_in_bits_chiOpcode`，否则取仲裁输出 |
| `io_out_bits_retToSrc` | out | 1 | 直通取 `io_in_bits_retToSrc`，否则取仲裁输出 |
| `io_out_bits_doNotGoToSD` | out | 1 | 直通为 1；有效缓冲槽的存储值在首次写入后置 1，直至复位 |

## 责任边界与上下游

| 候选行为族 | 本层 SnoopUnit 责任 | 上游/下游或上层责任 | 当前依据状态 |
|---|---|---|---|
| 直通 | 无依赖命中且仲裁器无有效输出时，组合选择输入请求；下游就绪时完成握手，不就绪时进入缓冲 | 上游提供合法 snoop 请求；下游以 `io_out_ready` 背压 | 从 RTL 推断，`inferred` |
| 16 槽缓冲与仲裁 | 选择空闲槽、保持任务字段、对 `valid & ready` 槽进行 16 路轮询仲裁并在握手时释放 | 上游必须在无输入 ready 的接口下保证不溢出；下游按 `io_out_ready` 接收 | 从 RTL 推断，`inferred`；满缓冲边界 `open` |
| 依赖匹配与 ack 解锁 | 用 `respInfo` 判定是否等待并记录 waitID；用 ack 解锁等待项 | `respInfo` 与 ack 的生成正确性、协议和时序由上游/一致性层承接 | 从 RTL 推断，`inferred` |
| 输出握手与字段 | 选择直通或缓冲 payload；仅在 `io_out_valid & io_out_ready` 的上升沿视为完成一次发出 | 下游消费输出字段并遵守背压；常量字段和未导出字段的消费者需求由下游/上层确认 | 从 RTL 推断，`inferred` |
| 复位 | 异步清空全部缓冲槽与仲裁状态 | 系统保证复位协议；复位期间输入约束与输出是否应门控由上层/独立合同确认 | 从 RTL 推断，`inferred`；复位期直通语义 `open` |

本层不证明：上游 snoop 请求的生成与合法性、`respInfo`/ack 的生产协议、下游对输出字段的消费语义、整个 LLC 的一致性协议或系统级无死锁。这些只能作为责任移交，不能记为本 DUT 的通过项。

## 合法输入域与观察精度

- 资料模式为 `derive`，`input_inventory.json` 的 `documents` 为空；端口位宽内取值为合法输入只是当前端口域假设，不是已确认的总线合同。`respInfo` 与 ack 的编码、时序及生产可达性均由上游/一致性层承接，当前保持 `inferred`。
- `io_in_valid` 无输入 ready；满缓冲时是否允许上游继续发送、静默丢弃是否为预期没有独立合同，保持 `open`，不得把端口现状自动解释为“不适用”。
- `io_out_valid` 与 payload 为组合输出；只有上升沿 `io_out_valid & io_out_ready` 计一次发出，`io_out_valid` 不依赖 `io_out_ready`。背压时保持已呈现 payload 是候选接口要求，但当前 RTL 没有独立保持寄存器，必须作为观察缺口和历史失败边界保留。
- `io_out_valid=0` 时 payload 仍受 `canFlow` 与仲裁组合选择影响；无效拍的 payload 是否允许任意变化缺少独立合同，不得把逐向量比较到的实现值当成已确认协议要求。

三向核对（规格语义 / 当前 RTL 读写者 / 实际导出端口）如下：

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-DATA | set/bank/tag/snpVec_0/txnID/chiOpcode/retToSrc | 13/2/27/1/12/7/1 | 同名 `io_out_bits_*` 全部导出 | 需要 | 可完整观察 | 已闭合（端口齐备） | 本层 | 可在握手拍逐字段比较 |
| OBS-FWD | fwdNID / fwdTxnID | 常量 0 | `io_out_bits_fwdNID[10:0]`、`fwdTxnID[11:0]` | 接口需要该字段，但输入侧无来源 | 可观察恒 0，转发语义未证明 | 取得独立接口文档确认值来源 | 下游/一致性层 | 只能验证常量，不能证明转发功能正确 |
| OBS-DNSD | doNotGoToSD | 1 位，槽写入置 1 且粘滞至复位 | `io_out_bits_doNotGoToSD` | 需要 | 可观察，直通与有效缓冲项恒 1 | 确认恒 1 是否为本配置预期 | 下游 | 无法验证 0 语义 |
| OBS-REPL | replSnp | 1 位；缓存在 `buffer_*_task_replSnp` 并接 `issueArb` | 顶层无 `io_out_bits_replSnp` | 未证明 | 未验证（源码有写者/读者，输出缺失） | 取得消费者合同或确认上层承接并登记观察路径 | 下游/上层 | 本层不能证明 replSnp 端到端传递 |
| OBS-WAITID | waitID / ready | 12 / 1 位 | 无顶层端口 | 内部状态 | 只能间接观察 | 以等待/解锁后的发出时机与身份比较 | 本层 | 检查点不得声称直接观察内部值 |
| OBS-CHOSEN | 仲裁选择 `chosen` | 4 位 | 无顶层端口 | 内部状态 | 以输出 payload 身份间接观察 | 用可区分身份核对输出顺序 | 本层 | 不直接断言内部槽号 |
| OBS-OCC | 16 槽占用 / insertIdx | 16 / 4 位 | 无顶层端口 | 内部状态 | 以输出出现/缺失、次数和切换间接观察 | 用有界窗口和身份对账 | 本层 | 不能直接观察槽号或满标志 |
| OBS-BP-HOLD | `io_out_valid && !io_out_ready` 期间 payload 保持 | 候选要求，无独立保持寄存器 | `io_out_valid` 与全部 payload 可观察 | 常规 ready/valid 消费者需要 | 当前 RTL 结构不保证；旧基线已观测到重选 FAIL | 独立合同确认水平保持，并在当前基线复验 | 模块负责人/下游 | 当前不能宣称背压语义正确，历史 FAIL 不得删除 |
| OBS-RESET | 复位断言期间组合直通与无效拍输出 | 组合路径不含 `reset` | `io_out_*` 与 `io_in_*` 可观察 | 复位期约束未证明 | 端口行为可观察，期望值 `open` | 取得复位协议及输入/输出门控合同 | 上层/模块负责人 | 不能把复位期直通行为判为通过或缺陷 |
| OBS-INVALID | `io_out_valid=0` 时 payload 定义 | 组合 mux 仍依赖 `canFlow`/仲裁 | 全部输出可观察 | 协议未说明 don't-care | 语义未证明 | 取得无效拍 payload 合同后决定比较策略 | 下游/接口负责人 | 当前只能记录实现行为，不能关闭协议正确性 |

当前源码读写位置：`respInfo` 匹配 `inputs/rtl/SnoopUnit.sv:375-514`；分配 `L515-578`；`waitID` 与 ack 判定 `L579-826`；发出/释放条件 `L827-843`；16 槽寄存器更新与异步复位 `L844-1312`；仲裁输入装配 `L1719-2218`；输出选择 `L2252-2266`；`issueArb` 轮询与输出 `inputs/rtl/FastArbiter_119.sv:580-872,925-1322`，状态更新与异步复位 `L876-901`。

## 主要风险与未决条件

- **历史背压 FAIL（保留，当前基线待复验）**：旧交付 `previous_project` 在旧 RTL 上记录 `BUG-001-CASE-004`：`io_out_ready=0` 时槽 5 已呈现，合法 ack 解锁更低索引槽 0 后，无握手却从槽 5 切换为槽 0。当前 RTL 的 `chosenOH` 仍由当前 `valids` 与掩码组合生成且没有保持寄存器；该历史结果不能当作当前基线已复现，但必须在新构建的合法背压/ack 场景中保留并独立判定。
- **满缓冲边界（`open`）**：`alloc` 在写前 `valid` 全为 1 时为 0，且没有输入 ready 或错误输出。即使同拍仲裁释放一个槽，写前全满仍使新请求不被接受。需模块负责人确认上游是否保证不发送、静默丢弃与同拍不复用是否为预期，或应作为设计缺陷处理。
- **依赖匹配与解锁（`inferred`）**：`replSnp` 门控、`{tag,set}` 40 位相等、opcode 集合 `{0x26,0x7,0xC}`、`w_compack=0`、多槽命中取最低索引 reqID、同 waitID 多等待项每拍只解锁最低索引一项、新写入槽不被同拍 ack 解锁，均需独立接口/微架构文档确认。
- **仲裁与并发（`inferred`）**：`FastArbiter_119` 使用 `pendingMask`/`rrGrantMask` 在待处理槽中轮询，并在无待处理位时回退最低索引有效槽；同拍可同时发出旧项与写入新项，且当拍释放槽不在同拍复用。具体优先级、公平性、背压水平保持和并发语义缺独立依据。
- **复位期间组合路径（`open`/`inferred`）**：异步复位会清空寄存器，但当前组合直通表达式不包含 `reset`。需确认复位断言期间 `io_out_valid` 是否必须为 0、输入是否必须为 0，以及在途项取消的精确生效边界。
- **输出常量与未导出字段（`inferred`/`open`）**：`fwdNID=fwdTxnID=0`、有效项 `doNotGoToSD=1` 是从 RTL 观察到的常量；`replSnp` 输出不可见；无效拍 payload 语义未确认。需独立消费者合同确认这些字段，不能仅以端口现状关闭。
- **基线变化风险**：当前 RTL 与旧交付的指纹及生成器版本不同，旧运行收据、旧覆盖和旧 FAIL 只能作为历史参考，不能作为本次通过依据；后续必须在新结果目录重新构建、执行并审查。

## 覆盖目标

- `COVERAGE-POLICY.json` 要求原生覆盖目标为：line >= 99%、branch >= 99%、toggle >= 90%。
- 本次任务额外要求最终原始行覆盖率严格大于 60%；该下限不替代、也不放宽 99%/99%/90% 目标。
- 功能覆盖按 `toffee-default-goals`，默认目标为 100%，适用于每个正权重 cover group、cover point 与 cross；当前合同未声明更低的替代目标。
- 必须保持既有场景和缺口复核要求。不得删除分箱、降低目标、缩小交叉、扩大排除范围或以 DUT 自身输出作为独立预期来取得绿色结果。
- 覆盖缺口需通过 `CoverageInfo` 与当前签名运行证据逐项分析，区分缺要求、缺用例、缺观察、观察限制和配置不适用；没有独立依据的零点不得伪装为已排除。

## 退出约定

本任务区分两种交付结论，不得混同：

1. **硬件通过**：在当前工作区按登记入口完成受管构建、冒烟、定向测试与稳定全量运行；全部必验 active 场景均由真实 DUT 执行并与独立模型/合同比较通过；无真实 FAIL、ERROR、XFAIL、SKIP 或 UNCERTAIN 被误报为 PASS；当前原始覆盖同时满足 `line > 60%`、`line >= 99%`、`branch >= 99%`、`toggle >= 90%` 和功能覆盖目标；所有 `open` 与未确认项已取得独立依据关闭。只有满足这些条件才能声明本 DUT 硬件通过。
2. **报告交付**：允许在如实披露未完成范围的前提下交付验证报告，但必须保留真实 FAIL/ERROR/XFAIL/SKIP/UNCERTAIN、OPEN、缺失独立依据和未证明范围，列出已测/未测、通过/失败数量、影响、责任方、关闭条件与下一步。报告交付不构成硬件通过，也不得把旧收据、旧覆盖或文档整理写成本次通过。

后续必须使用本工作区的新结果目录，引用实际 build ID、精确 pytest node ID、当前运行回执、波形窗口和同轮覆盖产物。真实失败需用 `WaveInfo` 观察并归因；独立模型、检查器和测试不能读取 DUT 内部或复制 actual 自证。发现设施错误先修复；合法输入下的真实设计失败保留为 FAIL 并登记到 `docs/bugs/open/`。

```yaml
kind: design
dut: snoop_unit
behavior_groups:
  - id: FG-BYPASS
    behavior: "无 respInfo 依赖命中且仲裁器无就绪输出时，输入请求同拍直通；下游未就绪时进入缓冲，且不得被仲裁项抢占或重复发出"
    source: "inputs/rtl/SnoopUnit.sv#L464-L578,L2252-L2266"
    responsibility: "本层 SnoopUnit 决定直通条件、背压入缓冲和输出字段；上游提供合法请求，下游给出 io_out_ready"
    requirements: [FC-BYPASS]
  - id: FG-BUFFER
    behavior: "未直通请求写入最低空闲槽，就绪项经 16 路轮询仲裁发出并在握手时释放；满缓冲和同拍发出/写入边界分别保留 open 与 inferred"
    source: "inputs/rtl/SnoopUnit.sv#L515-L578,L827-L1312,L1719-L2251; inputs/rtl/FastArbiter_119.sv#L580-L901,L925-L1322"
    responsibility: "本层 SnoopUnit（含 issueArb）；上游须在无输入 ready 下保证不溢出，满缓冲策略待确认"
    requirements: [FC-BUFFER-ALLOC, FC-BUFFER-ISSUE, FC-BUFFER-FULL, FC-CONCURRENCY]
  - id: FG-DEP
    behavior: "replSnp=1 且与 respInfo 的 tag/set/opcode/w_compack 匹配时进入等待并锁存最低索引命中槽 reqID；合法 ack 解锁最低索引等待项"
    source: "inputs/rtl/SnoopUnit.sv#L375-L826,L1053-L1311"
    responsibility: "本层 SnoopUnit 执行匹配、等待和解锁；respInfo 与 ack 的生成协议由上游/一致性层承接"
    requirements: [FC-DEP-MATCH, FC-DEP-ACK]
  - id: FG-OUT
    behavior: "输出在直通与仲裁来源间选择；valid 不依赖 ready，握手沿消费一次；常量字段与无效拍语义保留未证明边界"
    source: "inputs/rtl/SnoopUnit.sv#L464-L514,L2252-L2266; inputs/rtl/FastArbiter_119.sv#L925-L1322"
    responsibility: "本层 SnoopUnit 驱动输出；消费者遵守 ready/valid，常量及未导出字段语义由下游/独立文档确认"
    requirements: [FC-OUT-HANDSHAKE]
  - id: FG-RESET
    behavior: "异步高有效复位清空 16 槽和仲裁状态；复位期间组合直通路径仍存在，其期望语义待独立合同确认"
    source: "inputs/rtl/SnoopUnit.sv#L844-L1038; inputs/rtl/FastArbiter_119.sv#L876-L901"
    responsibility: "本层 SnoopUnit 的复位状态；系统复位协议及复位期输入/输出约束由上层/模块负责人承接"
    requirements: [FC-RESET]
requirements:
  - id: FC-BYPASS
    statement: "在 io_in_valid=1、无 respInfo 匹配且 issueArb 无就绪输出时，canFlow=1，请求同拍呈现在 io_out；io_out_ready=1 时恰好直通一次且不占缓冲，io_out_ready=0 时不得完成握手并应写入最低空闲槽。禁止副作用：不得覆盖占用槽、不得绕过已就绪仲裁项、不得在后续窗口重复发出直通项。"
    precondition: "io_in_valid=1；无 respInfo 槽满足 valid=1、replSnp=1、40 位 {tag,set} 相等、opcode∈{0x26,0x7,0xC}、w_compack=0；issueArb 无 valid&ready 项；输入字段位于端口位宽内。"
    observation: "同拍采样 io_out_valid 与全部可见 io_out_bits_*；握手后观察后续窗口是否重复，背压时观察该身份随后经仲裁恰好发出一次。内部槽号不直接观察。"
    timing: "canFlow 与 payload 为组合路径，同拍输入稳定后可见；握手和入缓冲均在 io_out_valid&io_out_ready 对应的上升沿提交。"
    source: "inputs/rtl/SnoopUnit.sv#L464-L578,L2252-L2266"
    basis: inferred
    next_action: "取得独立接口/微架构文档确认直通条件、背压改入缓冲和输出字段；当前仅有 RTL 推断，不能作为独立 oracle。"
  - id: FC-BUFFER-ALLOC
    statement: "存在空闲槽且 alloc=1 时，输入任务写入最低索引空闲槽并保持 set/bank/tag/replSnp/snpVec_0/txnID/chiOpcode/retToSrc；无依赖时 ready=1，有依赖时 ready=0 且 waitID 取最低索引匹配槽 reqID。禁止副作用：不得改写其他占用槽、不得丢失已接受字段、不得在未获 ack 前发出等待项。"
    precondition: "io_in_valid=1；写前至少一个槽 valid=0；~(canFlow & io_out_ready)；输入字段合法。"
    observation: "后续经仲裁的 io_out payload、出现时机与次数；依赖项在无匹配 ack 时不出现，匹配 ack 后恰好出现一次。"
    timing: "槽写入、ready 与 waitID 在时钟上升沿提交；insertIdx 与 alloc 使用写前 valid，新写入项从下一拍起参与仲裁。"
    source: "inputs/rtl/SnoopUnit.sv#L515-L578,L645-L732,L1040-L1312"
    basis: inferred
    next_action: "取得独立文档确认最低空闲槽策略、字段保持、waitID 最低索引选择及 doNotGoToSD 粘滞行为。"
  - id: FC-BUFFER-ISSUE
    statement: "issueArb 仅从 valid&ready 槽选择一项，按 pendingMask/rrGrantMask 轮询；无待处理位时回退最低索引有效槽。io_out_valid&io_out_ready 的上升沿释放被选项一次；候选接口要求在 io_out_ready=0 时保持已呈现项。禁止副作用：禁止重复发出、丢项、在同一次握手释放多个槽，或在无握手时切换已呈现 payload。"
    precondition: "至少一个缓冲项 valid&ready；io_out_ready 可由消费者形成任意背压；仲裁状态由复位或先前授予更新。"
    observation: "逐拍采样 io_out_valid、io_out_ready 与全部可见 payload；记录背压水平保持、握手身份、顺序、次数及有限窗口结清情况。"
    timing: "仲裁选择组合输出；释放与 pendingMask/rrGrantMask 更新仅在上升沿且 io_out_ready&|valids；解锁低索引槽可改变 valids，当前 RTL 不保证背压中锁住已呈现项。"
    source: "inputs/rtl/SnoopUnit.sv#L827-L843,L1719-L2251; inputs/rtl/FastArbiter_119.sv#L580-L901,L925-L1322"
    basis: inferred
    next_action: "取得独立仲裁/背压合同；在新基线合法复验历史 BUG-001-CASE-004，若仍重选则保留真实 FAIL 与 open/unconfirmed 归因。"
  - id: FC-BUFFER-FULL
    statement: "16 槽全 valid 且本拍不能直通时 alloc=0；即使同拍发出释放一个槽，写前全满仍使新请求不被接受。请求既不入缓冲也不直通，且没有输入 ready 或错误端口。禁止副作用：不得覆盖现有槽，不得把未接受请求计作已发出。"
    precondition: "所有 buffer_0..15_valid=1；io_in_valid=1；本拍不能直通，或满缓冲同拍发生仲裁发出。"
    observation: "新请求身份是否出现在 io_out 及后续窗口；记录无 ready/错误输出。"
    timing: "同拍按写前 valid 判定；释放槽下一拍才可用。"
    source: "inputs/rtl/SnoopUnit.sv#L464-L578,L827-L843"
    basis: open
    next_action: "向模块负责人确认上游是否保证满缓冲不发送、静默丢弃与同拍不复用是否预期，或是否应作为设计缺陷。"
  - id: FC-CONCURRENCY
    statement: "缓冲已有就绪项且 io_out_ready=1 时，同拍可发出一个旧项并按写前 valid 向最低空闲槽写入新输入；若满缓冲则新输入不被接受。禁止副作用：新写入不得覆盖当拍发出槽、旧项不得发出两次、新项不得在同拍被误计为已发出。"
    precondition: "缓冲存在 valid&ready 项；io_in_valid=1；io_out_ready=1；至少一个写前空闲槽或覆盖满缓冲边界。"
    observation: "同拍握手旧项身份与后续新项身份；有限窗口内逐身份核对各出现一次及顺序。"
    timing: "发出、释放与写入同在时钟上升沿提交；insertIdx 基于写前 valid，被释放槽不在同拍复用。"
    source: "inputs/rtl/SnoopUnit.sv#L515-L578,L827-L1312"
    basis: inferred
    next_action: "取得独立文档确认同拍发出/入缓冲和释放槽下一拍复用语义。"
  - id: FC-DEP-MATCH
    statement: "仅当 io_in_bits_replSnp=1 且存在 respInfo 槽 valid=1、40 位 {tag,set} 相等、opcode∈{0x26,0x7,0xC}、w_compack=0 时构成依赖：canFlow=0，写入项 ready=0，waitID 取最低索引命中槽 reqID；任一条件不满足均不得匹配。禁止副作用：不得因无关 respInfo 阻塞直通，不得因匹配项在无 ack 时发出。"
    precondition: "io_in_valid=1；respInfo 0..15 字段位于端口位宽内；请求字段合法。"
    observation: "同拍是否直通；无 ack 窗口是否扣住；匹配 ack 后是否发出；多槽命中时以随后匹配的 reqID/事务身份间接核对最低索引选择。"
    timing: "匹配在当前输入拍组合判定并随槽写入锁存；之后不会因 respInfo 变化重新判定。"
    source: "inputs/rtl/SnoopUnit.sv#L375-L732,L1050-L1305"
    basis: inferred
    next_action: "取得独立文档确认 replSnp 门控、字段集合、opcode 集合、w_compack 语义、同拍 respInfo 视图和最低索引 reqID 选择。"
  - id: FC-DEP-ACK
    statement: "等待项在 io_ack_valid=1、io_ack_bits_opcode=0x2 且 io_ack_bits_txnID==waitID 时可解锁；同拍多个等待项命中时仅最低索引项 ready=1，每拍最多解锁一项；update_vec 基于写前 valid，新写入槽不被同拍 ack 解锁。禁止副作用：不得解锁 opcode/txnID 不匹配项、不得同拍解锁多项、不得使新写入槽跳过等待。"
    precondition: "存在 valid&~ready 的等待项；ack 字段位于端口位宽内；可同时存在新输入写入或仲裁发出。"
    observation: "比较 ack 前后被扣住项的出现时机与身份；未命中的等待项在无后续匹配 ack 窗口内不得出现；多项同 waitID 时逐次 ack 逐个出现。"
    timing: "ack 在时钟上升沿更新 ready；解锁项从下一拍起参与仲裁；释放槽与写入槽按各自写前状态处理。"
    source: "inputs/rtl/SnoopUnit.sv#L733-L826,L1053-L1311"
    basis: inferred
    next_action: "取得独立文档确认 ack valid/opcode/txnID 条件、最低索引单解锁和同拍写入不被旧 ack 解锁。"
  - id: FC-OUT-HANDSHAKE
    statement: "io_out_valid=(io_in_valid&canFlow)|arbiter_out_valid，不依赖 io_out_ready；payload 按 canFlow 在输入与仲裁结果间选择。fwdNID/fwdTxnID 恒 0，doNotGoToSD 在有效直通/缓冲项为 1；replSnp 未导出。候选接口要求 valid&!ready 时保持 valid 与 payload 至握手。禁止副作用：不得在一次握手后重复计发，不得把直通字段替换为仲裁字段。"
    precondition: "io_out_ready 由消费者驱动；至少输入有效或无依赖直通条件，或存在就绪缓冲项。"
    observation: "逐拍采样 io_out_valid、io_out_ready 与全部可见字段；握手沿比较来源、字段与次数，背压窗口比较水平保持；replSnp 与无效拍 payload 单列为未证明。"
    timing: "valid/payload 组合产生，握手在上升沿 valid&ready；ready 影响握手、释放和 alloc，不直接门控 valid。"
    source: "inputs/rtl/SnoopUnit.sv#L464-L578,L2252-L2266; inputs/rtl/FastArbiter_119.sv#L925-L1322"
    basis: inferred
    next_action: "取得独立消费者合同确认常量字段、无效拍 payload、背压水平保持和 replSnp 消费者需求；当前保留 OBS-FWD/OBS-DNSD/OBS-REPL/OBS-BP-HOLD/OBS-INVALID。"
  - id: FC-RESET
    statement: "reset 异步高有效时立即清空 16 槽 valid/ready/payload/waitID/doNotGoToSD 及 issueArb 的 pendingMask/rrGrantMask，在途项被取消且释放后按空态工作；组合直通路径不含 reset。禁止副作用：复位后不得发出旧缓冲项，也不得残留仲裁掩码。"
    precondition: "reset 高有效；可在途存在就绪或等待项；复位期间输入约束与输出门控规则未由独立合同确认。"
    observation: "异步断言后无时钟沿的可见输出与寄存器后果只能经后续行为间接确认；释放后窗口核对无旧项、无重复，新请求按空态直通或缓冲。"
    timing: "复位异步清空状态，释放后首个上升沿起按空态；复位断言期间 if io_in_valid=1 且无依赖且仲裁空，io_out_valid 仍可能组合为 1，期望值 open。"
    source: "inputs/rtl/SnoopUnit.sv#L464-L514,L844-L1038; inputs/rtl/FastArbiter_119.sv#L876-L901"
    basis: inferred
    next_action: "取得独立复位协议确认在途取消、复位断言期间输入是否必须为 0、io_out_valid 是否必须门控及释放沿。"
checkpoints:
  - id: CK-BYPASS
    requirement: FC-BYPASS
    stimulus: "复位后缓冲为空，送 io_in_valid=1 且无匹配 respInfo，覆盖 replSnp=0/1 无命中、io_out_ready=1/0，以及缓冲已有就绪项使 canFlow=0 的对照。"
    observation: "输入拍上升沿前采样 io_out_valid 与全部可见 payload；背压时继续采样后续仲裁输出与握手沿。"
    comparison: "与独立输入历史/直通模型逐字段比较；ready=1 时恰好直通一次且后续窗口不重复，ready=0 时被缓冲并恰好发出一次，有就绪仲裁项时不得直通。"
  - id: CK-BUFFER-ALLOC
    requirement: FC-BUFFER-ALLOC
    stimulus: "在背压或已有就绪仲裁项时依次写入多个身份可区分的请求，覆盖连续写入、释放低索引槽后再次分配以区分最低空闲槽与单调指针、字段边界和依赖等待项。"
    observation: "后续每个 io_out_valid 拍及握手沿的身份、字段、时机和次数；不直接读取 insertIdx 或槽占用。"
    comparison: "与独立输入历史与槽分配/等待模型比较，核对最低空闲槽的间接输出顺序、字段保持、无丢失重复；无匹配 ack 时等待项不得发出。"
  - id: CK-BUFFER-ISSUE
    requirement: FC-BUFFER-ISSUE
    stimulus: "写入多个就绪项并连续排空；另构造高索引就绪项已在 io_out_ready=0 下呈现、同拍或背压中 ack 解锁低索引等待项的定向反例。"
    observation: "逐拍采样 io_out_valid、io_out_ready 和全部 payload；记录背压期间是否切换、恢复后接收的身份和最终排空顺序。"
    comparison: "与独立轮询及水平保持模型比较，每项恰好一次；背压中无握手不得切换。若当前基线仍复现切换，保留原始 FAIL 与历史 BUG 对应，不弱化断言。"
  - id: CK-BUFFER-FULL
    requirement: FC-BUFFER-FULL
    stimulus: "以背压填满 16 槽后在不能直通时送第 17 项；覆盖满缓冲同拍仲裁释放及满缓冲但无 ready 项时可直通的对照。"
    observation: "观察第 17 项是否出现在 io_out、是否被覆盖或重复，记录无输入 ready/错误端口；同拍释放后观察下一拍可用性。"
    comparison: "与独立占用模型比较；静默丢弃与同拍不复用标记为 open 候选，不当作已确认通过，满缓冲且无 ready 项时仍核对直通。"
  - id: CK-CONCURRENCY
    requirement: FC-CONCURRENCY
    stimulus: "缓冲有就绪项且 io_out_ready=1 时同拍送新输入，覆盖有写前空闲槽与满缓冲两种。"
    observation: "同拍握手旧项与后续输出新项的完整可见字段；以身份和次数间接核对写入/释放。"
    comparison: "与独立并发模型比较：有空闲槽时旧项发出且新项入最低空闲槽，释放槽不在同拍复用；满缓冲时新项不出现并保留 open 边界。"
  - id: CK-DEP-MATCH
    requirement: FC-DEP-MATCH
    stimulus: "分别改变 replSnp、valid、tag、set、opcode 的 0x26/0x7/0xC 与非集合值、w_compack，并构造 0/1/多槽命中及不同 reqID。"
    observation: "观察同拍直通与否、无 ack 窗口的扣住行为、匹配 ack 后的身份与时机。"
    comparison: "与独立匹配模型比较；仅全部条件成立才等待，最低索引命中 reqID 对应解锁身份，任一否定条件不得阻塞或错误解锁。"
  - id: CK-DEP-ACK
    requirement: FC-DEP-ACK
    stimulus: "对等待项施加匹配/不匹配 txnID、opcode=0x2/其它、io_ack_valid=0/1、同 waitID 多项以及新写入同拍 ack。"
    observation: "记录 ack 后有限窗口内的输出身份和次数；内部 ready/waitID 仅由扣住/解锁时机间接核对。"
    comparison: "与独立解锁模型比较：仅 valid ack、opcode=0x2、txnID 匹配可解锁，每拍最低索引一项，未命中保持，新写入槽不被同拍 ack 解锁。"
  - id: CK-OUT-HANDSHAKE
    requirement: FC-OUT-HANDSHAKE
    stimulus: "覆盖直通与缓冲两种来源、io_out_ready 背压/恢复、连续握手，并送入不同的可见字段和 replSnp 值。"
    observation: "上升沿采样 valid/ready 与全部可见 payload；背压窗口逐拍采样；记录无效拍 payload 和未导出的 replSnp。"
    comparison: "与独立输出模型逐字段比较可见数据、来源选择、握手计数、fwdNID/fwdTxnID=0、doNotGoToSD=1 与水平保持；replSnp、常量语义和无效拍语义保留未证明。"
  - id: CK-RESET
    requirement: FC-RESET
    stimulus: "在有就绪项和等待项时于时钟沿之间异步拉高 reset，保持后释放；复位期间另送无依赖 io_in_valid 并改变输入/ready。"
    observation: "异步断言期间组合采样 io_out_valid/payload，释放后逐拍观察旧项是否残留及新请求是否按空态处理。"
    comparison: "与独立状态历史核对无旧项残留、无重复和空态新请求；复位取消及复位期直通期望缺少独立依据，记录为 UNCERTAIN/open，不作为硬件通过。"
```

## 规格复核记录（3.4.2）

- 复核范围：`input_inventory.json` 的 `documents` 为空，按 `guide_doc/ut_stages.md` 仅跳过原始文档逐行映射，不补造 `snoop_unit-line-map.md`；仍对照当前 `inputs/rtl/SnoopUnit.sv`、`inputs/rtl/FastArbiter_119.sv`、`baseline.json`、`COVERAGE-POLICY.json` 与 `previous_project` 只读参考，复核全部 5 个 behavior_groups、9 条 requirements 和 9 个 checkpoints。
- 当前输入复核：`SnoopUnit.sv` 为 2267 行、SHA-256 `cbe45dd5ccf562a97f5dac36baced327debfc0c5559f739c414dd0a122d5b68d`；`FastArbiter_119.sv` 为 1322 行、SHA-256 `9aac7885a70df1e709c6c4f3a8cd99482be39b0176c9a65f31f1c0b28627283f`，与 `baseline.json`、`input_inventory.json` 和覆盖策略一致。
- 对照结论：9 条 requirements 各自归入且仅归入一个 behavior_group，5 个 group 的 requirements 列表无遗漏、无“其他”兜底；9 个 checkpoints 各自绑定正确 requirement，stimulus、有效观察相位、独立比较规则和结清义务与对应 requirement 表达一致。当前 RTL 中匹配条件与最低索引 reqID（`SnoopUnit.sv:375-732`）、最低空闲槽与写前 valid（`515-578`）、ack 解锁（`733-826`）、握手释放（`827-843`）、状态更新与异步复位（`844-1312`）、仲裁轮询与输出（`FastArbiter_119.sv:580-901,925-1322`）、顶层输出选择（`SnoopUnit.sv:2252-2266`）与规格描述一致。
- 实际修正：（1）`FG-BUFFER` 来源补入 `FastArbiter_119.sv#L580-L901,L925-L1322`，使“16 路轮询仲裁”不再只引用顶层实例；（2）`FG-OUT` 来源补入 `FastArbiter_119.sv#L925-L1322`，覆盖仲裁来源的字段多路选择；（3）`CK-BUFFER-ALLOC` 的 stimulus 增加“释放低索引槽后再次分配”，以区分最低空闲槽与单调递增指针。上述修正不改变 requirements 语义、覆盖目标或验收边界。
- 待确认项：本次资料模式仍为 `derive`，无启动时提供的独立接口/微架构文档；8 条 requirements 保持 `inferred`，`FC-BUFFER-FULL` 保持 `open`。`replSnp` 输出不可见、`fwdNID/fwdTxnID` 与 `doNotGoToSD` 常量语义、无效拍 payload、复位断言期间组合直通及背压水平保持仍保留未证明边界。历史 `BUG-001-CASE-004` 仅作为旧基线反例，须在本次新构建和新结果目录中合法复验，不能据本规格复核宣称已通过。

## 阶段 10 参考模型实现（reference_model_implementation）

- 适用域与来源：模型面向 `baseline.json` 记录的 public-main `9b0eeb0a578200b0cff50e0f03f10d459adef1ab` / `DefaultConfig` 闭包，固定 16 槽、`io_in_bits_*`/`respInfo`/`ack` 字段宽度和单拍上升沿提交语义。资料模式为 `derive`，模型与检查规则是对当前 RTL 和本规格的 `inferred` characterization，不是 `confirmed` 独立合同；模型不读取 DUT actual 或内部寄存器生成 expected。
- 模型与检查器：schema2 责任入口 `ut_project/model.py` 作为无逻辑重复的导出兼容层，指向本工程登记实现 `ut_project/env/oracle.py::ReferenceModel`；模型维护输入侧 UID、16 槽状态、`pendingMask`/`rrGrantMask`、依赖匹配、最低索引 `waitID`、每拍最低索引 ack 解锁、写前分配/释放、背压保持与异步复位。`ut_project/env/checker.py::SnoopUnitChecker` 对 11 个可见输出字段逐拍调用严格 `Scoreboard`，并按 UID 对账 offered/accepted/completed/cancelled/unaccepted/outstanding。
- 已知答案与区分样本：`ut_project/tests/test_model_selftest.py` 保留三种合法 opcode 与单因素否定匹配、多命中最低 `reqID`、同 `waitID` 多项逐拍解锁、同拍写入与 ack、轮询 `pendingMask`、满缓冲、并发与异步复位已知答案；同时以最高/最低固定优先级、最高匹配索引、漏掉单条件、单字段偏差和 dirty/fresh fixture 对照确认检查器能区分错误规则。
- 当前模型自检证据：`RunToffee(targets=["tests/test_model_selftest.py"])` 生成 `results/20261226T184430Z-3debbaeb`，35 个 `modelcheck` 节点全部 PASS，无 FAIL/ERROR/UNCERTAIN，且均未登记原生 DUT。该结果仅证明模型与自检遵循上述候选刻画，不代表新基线硬件验收。
- 历史背压反例：模型以独立 `stalled_uid` 约束保持已呈现项，明确保留历史 `BUG-001-CASE-004` 的区分能力；若当前 RTL 在 `io_out_ready=0` 时被低索引解锁项抢占，模型/检查器必须报告 Full-vector FAIL，不按 actual 调整预期。当前阶段未运行功能模板，硬件复验留待后续受管运行。
- 保留的未证明范围：`FC-BUFFER-FULL` 的静默丢弃与同拍不复用保持 `open`；`FC-RESET` 的取消终态与复位期组合直通保持 `inferred/open`；`replSnp` 无顶层输出端口，不能由本层证明端到端传递；常量字段及无效拍 payload 仅在候选刻画中比较，不能提升为已确认协议要求。
