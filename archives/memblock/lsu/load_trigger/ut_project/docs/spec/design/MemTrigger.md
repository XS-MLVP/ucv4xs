
# MemTrigger 设计规格

## 范围、参数与版本

本次 DUT 为 `MemTrigger`（load 变体），唯一 RTL 源为 `MemTrigger/MemTrigger.sv`，文件清单 `MemTrigger/filelist.f` 仅包含该文件。输入盘点见 `ut_project/results/input_inventory.json`，其中 `MemTrigger/MemTrigger.sv` 的 SHA-256 为 `e4af77a4b27cd2e45788fb0a384a76d20d521283acc8505ef83538f5c8bff7fc`；RTL 头部标注由 `firtool-1.162.0-param` 生成。

该模块没有参数化端口，固定为 4 路 trigger 槽（`tdataVec_0` 到 `tdataVec_3`），每路包含 `matchType[1:0]`、`select`、`timing`、`action[3:0]`、`chain`、`load`、`tdata2[63:0]`，另有 `tEnableVec[0..3]`、`debugMode`、`triggerCanRaiseBpExp`、`vaddr[49:0]`、`isVectorUnitStride`、`mask[15:0]`、`isPrf`，输出仅 `triggerAction[3:0]`。端口全部为组合逻辑，没有时钟、复位、握手或背压端口。

Chisel 侧 `NewLoadUnit` 在 S1 实例化 `new MemTrigger(MemType.LOAD)`（`MemTrigger/NewLoadUnit.scala:643`），由 CSR trigger 配置和本次 load 的 `vaddr/mask/isVectorUnitStride/isPrf` 驱动。文档中提到的基线有 `public-a0c2a26cb`、`public-e716c7658`、`public-9b0eeb0a5` 等，当前以本轮实际盘点到的 `MemTrigger/MemTrigger.sv` 指纹作为版本身份，不把历史基线结论当作本轮结论。

## 来源与依据状态

本轮输入准备路径为 `derive`（`UTProject(action="inspect")` 返回 `document_mode: derive`，`documents: {}`）。现有资料为验证侧整理的 `MemTrigger/design__README.md`、`MemTrigger/design__load-trigger.md`、`MemTrigger/verification__README.md` 及固定源码 `MemTrigger/Debug.scala`、`MemTrigger/NewLoadUnit.scala`。`design__README.md` 明确说明其为验证侧整理且**未声明设计 owner 批准**，因此本轮不把任何条目写成 `confirmed`：可由资料和源码核对的行为先记为 `inferred` 并保留确认动作；存在资料与 RTL 冲突或缺失来源的条目记为 `open`。

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| 标量 load 地址匹配 | `design__load-trigger.md` §3 与 `MemTrigger.sv:44-98`；本层比较标量 `vaddr` 与各槽 `tdata2` | R-SCALAR-MATCH、R-SCALAR-SUPPRESS | 合法 CSR 配置域与 owner 签核未提供，当前仅 inferred |
| 向量 unit-stride 匹配 | `design__load-trigger.md` §2-3 与 `MemTrigger.sv:44-98`；本层比较高 60 位地址和 16 位 mask 中 `tdata2[3:0]` 指定位 | R-VEC-MATCH、R-VEC-SUPPRESS | 生产者对 mask 与 tdata2 低位的约定未提供，当前仅 inferred |
| 四路 chain 门控 | `design__load-trigger.md` §3 与 `MemTrigger.sv:99-142`；本层按相邻槽的 `chain/timing` 决定能否触发 | R-CHAIN-GATE | chain 与 timing 的生产者编码和合法性未确认，当前仅 inferred |
| 动作输出与优先级 | `Debug.scala:278-296`、`MemTrigger.sv:143-155`；本层把命中槽的 action 聚合为 4 bit `triggerAction` | R-ACTION-DMODE、R-ACTION-BP、R-ACTION-NONE | 断点分支输出编码资料写 4'h0、RTL 为 4'hA，保持 open |
| 观察边界 | `MemTrigger.sv` 端口清单与 `NewLoadUnit.scala:655-664`；本层仅导出 `triggerAction` | 不单列为行为要求，见正文观察精度与残余 | `triggerVaddr/triggerMask` 在消费者源码被引用但未出现在本 DUT 端口，本 DUT 不证明 |

未归入上述行为族的来源与条目显式留项如下，不以“其他”兜底：

- `MemTrigger/design__README.md`、`MemTrigger/verification__README.md` 为 LSU 工程范围、合同索引与验证历史说明，未提供 MemTrigger 专属行为条款，不新增本 DUT 行为族。
- `MemTrigger/NewLoadUnit.scala`、`MemTrigger/Debug.scala` 是上游 CSR 配置与下游消费者上下文；其 `noQuery` 屏蔽、异常置位、`triggerVaddr/triggerMask` 计算与回传由上层承接，不归入本 DUT 行为族。
- 观察边界缺口（`triggerVaddr`/`triggerMask` 无导出端口）与动作编码冲突（R-ACTION-BP 的 `4'hA` 与 `4'h0`）保持为未证明残余，不建立独立行为族，也不转为 confirmed。

## 行为族与责任边界

本 DUT 消费来自 CSR trigger 的 4 槽配置（含每路 enable、`load` 类型位、`select`、`debugMode`、`triggerCanRaiseBpExp`）以及来自 LoadStore 的本次 load 地址、向量 unit-stride 标志、byte mask 和预取标志 `isPrf`，组合输出 4 bit `TriggerAction`。它不负责 CSR 读写、trigger 选择、异常/断点进入 debug mode 的后续决策，也不负责 `NewLoadUnit` 对 `noQuery` 的屏蔽、断点异常置位和后续流水传递；这些由 `NewLoadUnit` 或更上层承接。本 DUT 没有状态、时钟和复位，因此不存在复位取消、背压、在途事务结清等行为，也没有对外副作用；输出只依赖当前输入组合。

load 变体没有 store 变体的 CBO 分支（`DcacheLineBitsEq()` 对 load 返回 false），标量路径始终由 `matchType` 决定比较。标量路径（`isVectorUnitStride=0`）在 `select=0`、`debugMode=0`、`isPrf=0`、`tEnable=1`、`load=1` 且 matchType 对应比较成立时命中：`matchType=3` 表示 `vaddr < tdata2[49:0]`，`matchType=2` 表示 `vaddr >= tdata2[49:0]`，`matchType=0` 表示相等，`matchType=1` 在 RTL 中不匹配。向量路径（`isVectorUnitStride=1`）不看 `isPrf`，要求 `vaddr[49:4] == tdata2[63:4]` 且 `mask` 在 `tdata2[3:0]` 指定的 bit 上非零；`tdata2` 低 4 位是字节偏移选择而非地址比较位。

chain 语义按 RTL 与资料一致表述为：槽 `i` 自身 `chain=1` 时不能触发；槽 `i` 的 `canFire` 还要求当槽 `i-1` 的 `chain=1` 时槽 `i-1` 原始命中且两槽 `timing` 相等。注意前置条件引用的是前一路的原始命中而不是前一路的 `canFire`。

动作输出优先级为：任一可触发槽的 `action==4'h1` 时输出 `4'h1`（DebugMode）；否则若任一可触发槽的 `action==4'h0` 且 `triggerCanRaiseBpExp=1`，RTL 输出 `4'hA`，但 `design__load-trigger.md` §3 写成 `4'h0`，两者冲突保持 open；否则输出 `4'hF`。

## 接口、合法输入域与观察精度

### 端口、方向与位宽

`MemTrigger.sv` 的全部端口如下；模块没有时钟、复位、valid/ready 握手或背压端口，所有输入在同一组合网络内求值，输出 `triggerAction` 仅由当前输入组合决定，不存在跨拍状态或复位取消义务。测试环境只能通过组合稳定后采样观察，不得为不存在的时钟/复位/握手端口虚构驱动或时序义务。

| 端口组 | 方向 | 位宽 | 生产者/消费者 | 说明 |
|---|---|---|---|---|
| `tdataVec_0..3.matchType` | 输入 | 2 bit ×4 | CSR `Debug.scala:212-217` / `NewLoadUnit.scala:644` | EQ(0)/NAPOT(1)/GE(2)/LT(3) |
| `tdataVec_0..3.select` | 输入 | 1 bit ×4 | CSR | 1 表示该槽不匹配内存访问 |
| `tdataVec_0..3.timing` | 输入 | 1 bit ×4 | CSR | 仅用于相邻槽 chain 的 timing 相等判断 |
| `tdataVec_0..3.action` | 输入 | 4 bit ×4 | CSR | 4'h1=DebugMode，4'h0=断点候选，其它未定义 |
| `tdataVec_0..3.chain` | 输入 | 1 bit ×4 | CSR | 自身禁止触发；前槽约束后槽 |
| `tdataVec_0..3.load` | 输入 | 1 bit ×4 | CSR | load 变体类型位（1 才可能命中） |
| `tdataVec_0..3.tdata2` | 输入 | 64 bit ×4 | CSR | 标量用 `[49:0]`；向量用 `[63:4]` 和 `[3:0]` |
| `tEnableVec_0..3` | 输入 | 1 bit ×4 | CSR `Debug.scala:117-131,143` | 触发使能（含特权/上下文/类型匹配） |
| `debugMode` | 输入 | 1 bit | CSR `Debug.scala:145` | 1 时所有槽不命中 |
| `triggerCanRaiseBpExp` | 输入 | 1 bit | CSR `Debug.scala:144` | 断点动作使能 |
| `vaddr` | 输入 | 50 bit | LoadStore `NewLoadUnit.scala:648`（`fullva[VAddrBits-1:0]`） | 本次 load 虚拟地址 |
| `isVectorUnitStride` | 输入 | 1 bit | LoadStore `NewLoadUnit.scala:649` | `accessType.isVector() && VlduType.isUnitStride(fuOpType)` |
| `mask` | 输入 | 16 bit | LoadStore `NewLoadUnit.scala:650` | byte mask（VLEN/8=16，说明 VLEN=128） |
| `isPrf` | 输入 | 1 bit | LoadStore `NewLoadUnit.scala:651`（`accessType.isPrefetch()`） | 仅标量路径抑制 |
| `triggerAction` | 输出 | 4 bit | LoadStore `NewLoadUnit.scala:653-654,712-717` | 仅本 DUT 导出输出 |

端口宽度按 RTL 清单核对：`vaddr` 50 bit，`mask` 16 bit，`tdata2` 64 bit，`action` 4 bit，`matchType` 2 bit，输出 `triggerAction` 4 bit。标量路径比较仅使用 `tdata2[49:0]`，`tdata2[63:50]` 被忽略；向量路径中 RTL 把 `vaddr[49:4]` 零扩展为 60 bit 与 `tdata2[63:4]` 比较，因此 `tdata2[63:50]` 非零会导致不匹配；这一高位截断/零扩展关系需要在独立判据中显式保留，不能把 50 bit vaddr 当成 64 bit 地址。

### 观察点精度（规格语义 / 源码读写者 / 实际端口三向核对）

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| O-TRIGGER-ACTION | 聚合触发动作 | 4 bit | `tdataVec_io_toLoadStore_triggerAction[3:0]` | `NewLoadUnit` 以 `isBreakpoint` 判 `bp`、写入 `uop.trigger` 并形成异常 | 已导出，可逐拍采样 | 端口存在；语义由独立公式（仍 inferred）验证 | 本层 MemTrigger | 可验证动作聚合与优先级 |
| O-TRIGGER-VADDR | 触发槽 `tdata2` 回传 | `VAddrBits`=50 bit（`Debug.scala:293`） | 生成 RTL 无此端口 | `NewLoadUnit.scala:655-659` 的 `vecVaddrOffset` | 无端口且无合法观察路径 → 未验证 | 提供含该输出的 RTL，或 owner 确认由上层承接 | NewLoadUnit/上层；操作者确认导出边界 | 本 DUT 不声称验证 `triggerVaddr`，向量断点偏移正确性未建立 |
| O-TRIGGER-MASK | 触发槽 one-hot mask 回传 | `VLEN/8`=16 bit（`Debug.scala:294`） | 生成 RTL 无此端口 | `NewLoadUnit.scala:660-664` 的 `vecTriggerMask` | 无端口且无合法观察路径 → 未验证 | 同上 | NewLoadUnit/上层；操作者确认导出边界 | 本 DUT 不声称验证 `triggerMask`，向量断点 mask 正确性未建立 |
| O-SLOT-HIT | 各槽原始命中 `tiggerVaddrHit_0..2`（槽 3 内联）与 `triggerCanFireVec_0..3` | 1 bit ×4 | 非端口，RTL 内部 wire | 无外部消费者；仅定位 | 内部信号，不作为外部可观察答案 | 只能通过单槽隔离与 `triggerAction` 反推；不用于 oracle | 本层定位用 | 多槽同时命中时不能从输出区分哪一槽命中 |

`NewLoadUnit.scala:655-664` 使用 `loadTrigger.io.toLoadStore.triggerVaddr` 和 `triggerMask`，但本次 `MemTrigger.sv` 端口清单没有这两个输出；这是观察/接口缺口，本 DUT 不声称验证它们，需由上层或操作者确认是否属于本次导出边界。`Debug.scala:293-298` 中 `BaseTrigger` 计算 `triggerVaddr/triggerMask` 并赋值给 `io.toLoadStore`，但生成 RTL 未导出，记录为残余而非静默补零，也不因端口缺失而缩小对 `triggerAction` 的观察要求。当前可观察点只有 `triggerAction` 输出端口，可在输入稳定后的组合求值处逐拍采样；RTL 内部 `tiggerVaddrHit_*` 和 `triggerCanFireVec_*` 只能用于定位，不能作为外部可观察答案。

### 上下游责任与合法输入域

上游 CSR 侧（`Debug.scala`）将 `tdataVec`、`tEnableVec`、`debugMode`、`triggerCanRaiseBpExp` 送入 `MemTrigger`；其中 `tEnableVec` 来自 `mcontrol6`、`tdata3` 上下文匹配、特权级 M/S/U/VS/VU 和 `isMemAccTrigger` 的组合（`Debug.scala:117-131,143`），`tdataVec` 的 `select/chain/timing/action/load/matchType/tdata2` 来自 CSR 配置。上游 LoadStore 侧（`NewLoadUnit.scala:648-651`）提供 `vaddr=fullva[49:0]`、`isVectorUnitStride=accessType.isVector() && VlduType.isUnitStride(fuOpType)`、`mask` 与 `isPrf=accessType.isPrefetch()`。下游 `NewLoadUnit.scala:653-664,712-720` 对 `noQuery` 屏蔽为 `TriggerAction.None`、由 `triggerAction` 计算 `bp`/异常位和 `stageInfo.uop.trigger`；这些均属上层责任，不由本 DUT 证明。本 DUT 本身无状态副作用，同一输入组合下输出确定且与输入历史无关。

合法输入域方面，`select`、`debugMode`、`load`、`tEnableVec`、`chain`、`timing`、`action` 和 `matchType` 均由上游 CSR/流水产生，当前没有 owner 提供的逐字段合法域或互斥/编码约束；`matchType=1` 在标量路径的“不匹配”行为、`action` 中除 0/1 外编码的处理、`debugMode=1` 是否允许与有效 trigger 配置同时出现、`chain/timing` 的合法配置以及 `tdata2[63:50]` 与 50 bit `vaddr` 的关系均保持 inferred/open，不能把任意端口组合当作已确认的生产可达约束。`matchType` 在本接口为 2 bit，可达编码为 EQ(0)/NAPOT(1)/GE(2)/LT(3)；向量路径的 `tdata2[3:0]` 作为 mask bit 选择器，其生产约定由上层承接。

## 主要风险与未决项

1. **动作编码冲突**：`MemTrigger/design__load-trigger.md` §3 写断点分支输出 `4'h0`，而 `MemTrigger/MemTrigger.sv:149-154` 输出 `4'hA`；`Debug.scala:281-286` 使用 `TriggerAction.FetchTrigger` 匹配 action 0、`TriggerAction.MemTrigger` 作为结果，但 `TriggerAction` 枚举定义文件未提供。必须请 owner 提供枚举定义或确认期望，否则该分支 expected 保持 open，不能按 RTL 直接写成已确认。
2. **依据等级不足**：当前 `document_mode=derive`，现有设计文档为验证侧整理且未获设计 owner 批准，所有功能要求只能先按 inferred/open 管理；需要独立规格后才能转为 confirmed。
3. **导出端口缺口**：消费者源码引用 `triggerVaddr/triggerMask`，本 DUT RTL 仅导出 `triggerAction`；这两个字段在本 DUT 不可观察，不能以 `triggerAction` 结果推断其正确性。
4. **chain 细节**：前一槽 `chain` 门控使用前一槽原始命中与 timing 相等，且槽自身 `chain=1` 禁止触发；容易把 `canFire` 与 `hit` 混用，独立模型必须按资料/RTL 共同确认后的语义实现，并保留成对反例样本。
5. **matchType=1 与向量低位**：`matchType=1` 标量不匹配、向量路径忽略 `isPrf`、`tdata2[63:50]` 高位参与 60 bit 比较、mask 选择位取 `tdata2[3:0]`，这些边界是易漏检点。
6. **多槽同时命中**：DebugMode 动作优先于断点动作；多个断点槽同时满足时只输出统一动作值，不要求槽编号优先级，测试不应臆造额外槽序语义。

## 覆盖目标

功能覆盖目标按行为族声明并实际比较采样：标量路径覆盖 `matchType` 0/1/2/3 与地址边界（等于、小于、大于、tdata2 高位/低位边界）以及 `select/debugMode/isPrf/tEnable/load` 各抑制条件；向量路径覆盖高 60 位相等/不等、mask 命中/不命中、`tdata2[3:0]` 各位选择、`tdata2[63:50]` 非零、`isPrf` 在向量路径被忽略以及 select/debugMode 抑制；chain 覆盖相邻槽 chain 传递、timing 相等/不等、前槽不命中、槽自身 chain 阻塞以及跨槽组合；动作输出覆盖 DebugMode 优先、断点且 `triggerCanRaiseBpExp` 0/1、无命中默认 `4'hF` 和多槽组合。

覆盖判定要求 bin 命中来自实际执行和实际输出比较，不以声明式 bin 100% 或退出码 0 代替设计正确；原生行/branch/toggle 计数在后续原生覆盖阶段按 `guide_doc/ut_coverage.md` 对当前签名全量逐项审阅，必验缺口保留为 gap/INCOMPLETE，不靠删 bin、降低目标或扩大排除范围取得绿色。

## 来源核对与规格复核

复核范围：`MemTrigger/design__load-trigger.md` §2-§4、`MemTrigger/MemTrigger.sv` 全部 157 行、`MemTrigger/Debug.scala:117-155,212-217,278-298` 与 `MemTrigger/NewLoadUnit.scala:643-664,712-720`，并对照本规格的 4 个 behavior_groups、8 条 requirements 与 8 个 checkpoints。

核对结果：

- 标量路径的 5 个抑制条件与 matchType 0/1/2/3 语义分别落入 R-SCALAR-SUPPRESS / R-SCALAR-MATCH 与 C-SCALAR-SUPPRESS / C-SCALAR-MATCH；load 变体无 CBO 分支已在正文显式说明。
- 向量路径的高 60 位相等、mask[tdata2[3:0]] 非零、isPrf 不抑制以及 select/debugMode/tEnable/load 抑制分别落入 R-VEC-MATCH / R-VEC-SUPPRESS 与 C-VEC-MATCH / C-VEC-SUPPRESS。
- chain 语义（自身 chain=1 禁止触发、前槽 chain=1 要求前槽原始命中且 timing 相等）落入 R-CHAIN-GATE 与 C-CHAIN-GATE，检查点覆盖三对相邻槽与槽 0。
- 动作优先级（DebugMode 优先、断点受 triggerCanRaiseBpExp 门控、默认 4'hF）落入 R-ACTION-DMODE / R-ACTION-BP / R-ACTION-NONE 与 C-ACTION-DMODE / C-ACTION-BP / C-ACTION-NONE；其中 R-ACTION-BP 的 4'hA 与 4'h0 冲突保持 open 且不计为已完成检查。
- 观察边界：只有 triggerAction 可导出，triggerVaddr/triggerMask 在本 DUT 不可观察，已在观察精度表与残余中显式记录。

实际修正：补充 load 变体无 CBO 分支说明、标量/向量高位截断与零扩展语义、各检查点的采样相位与完成义务。待确认项：动作编码冲突、独立 owner 规格与合法输入域、triggerVaddr/triggerMask 导出边界。本轮 `document_mode=derive` 且无输入文档，不生成逐行映射。

## 退出约定（硬件通过 vs 报告交付）

本次任务要求交付真实 Toffee UT 环境、可执行用例、实际运行结果、功能比较和覆盖审阅，并如实报告已验证结果与限制；**不要求也不允许**在独立依据不足或存在未解决冲突时宣称硬件通过。具体区分如下：

- **硬件通过**：只有在全部 active 场景真实执行、独立判据与输出比较通过、必验覆盖缺口和残余均关闭、且未决项（尤其是动作编码冲突和依据等级）得到 owner 确认后，才能声明本 DUT 对应范围通过。
- **允许的报告交付**：若运行后仍有 open/inferred 项、冲突或必验缺口，允许交付带有明确 FAIL/INCOMPLETE、残余责任、关闭条件和证据位置的报告；不得把“工作流完成”写成 PASS，也不得用残余登记豁免必验项。
- 当前阶段仅完成输入盘点、范围、功能理解与退出约定，不提前编写全量用例，不声称已执行或已验证。

## 需要用户确认的关键条件

1. 请提供或确认 load 版 `MemTrigger` 的独立（owner 批准）设计/微架构规格及 `TriggerAction` 编码定义，特别是 action=0 的断点分支输出应为 `4'hA`（RTL）还是 `4'h0`（现有验证侧文档）。
2. 请确认 `triggerVaddr/triggerMask` 是否属于本次 DUT 导出边界；若属于，需要提供含这些输出的目标 RTL 或明确由上层承接并不在本 DUT 验证。
3. 请确认 CSR/流水输入的合法域与生产可达约束：`matchType=1` 在标量路径不匹配是否为预期、`action` 除 0/1 外编码的含义、`debugMode` 与有效 trigger 配置的共存规则、`chain/timing` 的合法配置以及 `tdata2[63:50]` 与 `vaddr` 50 bit 的关系。
4. 在取得上述独立确认前，所有 inferred/open 条目保持未确认状态，不转换为 confirmed。

```yaml
kind: design
dut: MemTrigger
behavior_groups:
  - id: G-SCALAR
    behavior: 标量 load 路径按 matchType 比较 vaddr 与 tdata2，并在 select/debugMode/isPrf/tEnable/load 抑制条件满足时命中
    source: MemTrigger/design__load-trigger.md#3-语义
    responsibility: 本层 MemTrigger 的标量命中与抑制；CSR 配置生成和后续异常/断点处理由上层承接
    requirements: [R-SCALAR-MATCH, R-SCALAR-SUPPRESS]
  - id: G-VEC
    behavior: 向量 unit-stride 路径比较 vaddr[49:4] 与 tdata2[63:4] 并检查 mask 中 tdata2[3:0] 指定位
    source: MemTrigger/design__load-trigger.md#3-语义
    responsibility: 本层 MemTrigger 的向量地址与 mask 匹配；isPrf 不抑制该路径；mask 的生产者约定由上层承接
    requirements: [R-VEC-MATCH, R-VEC-SUPPRESS]
  - id: G-CHAIN
    behavior: 槽自身 chain=1 禁止触发，前一槽 chain=1 要求前一槽原始命中且 timing 相等
    source: MemTrigger/design__load-trigger.md#3-语义
    responsibility: 本层 MemTrigger 的四路 chain 门控；CSR 中 chain/timing 的合法配置由上层承接
    requirements: [R-CHAIN-GATE]
  - id: G-ACTION
    behavior: 汇总可触发槽的 action 为 triggerAction，DebugMode 优先于断点，默认无动作
    source: MemTrigger/Debug.scala#278-296
    responsibility: 本层 MemTrigger 的动作聚合；进入 debug mode 或触发异常由 NewLoadUnit 及上层承接
    requirements: [R-ACTION-DMODE, R-ACTION-BP, R-ACTION-NONE]
requirements:
  - id: R-SCALAR-MATCH
    statement: 标量路径在 select=0、debugMode=0、isPrf=0、tEnable=1、load=1 时，matchType=0 比较相等、2 比较 vaddr>=tdata2[49:0]、3 比较 vaddr<tdata2[49:0]、1 不匹配；比较只使用 vaddr[49:0] 与 tdata2[49:0]，tdata2[63:50] 被忽略
    precondition: isVectorUnitStride=0，输入端口满足各自位宽，无时钟复位参与；select/debugMode/isPrf/tEnable/load 的合法域当前无 owner 约束（inferred）
    observation: 输入稳定后采样 triggerAction[3:0]；单槽隔离观察该槽命中，多槽用于动作聚合；槽内部 hit 不是端口，不可直接观察
    timing: 组合逻辑，无时钟沿和背压；输入变化后的稳定输出
    source: MemTrigger/design__load-trigger.md#3-语义
    basis: inferred
    next_action: 向设计 owner 确认 load 版标量 matchType 语义与合法配置
  - id: R-SCALAR-SUPPRESS
    statement: 标量路径任一抑制条件 select=1、debugMode=1、isPrf=1、tEnable=0、load=0 成立时该槽不命中
    precondition: isVectorUnitStride=0，任意 vaddr/tdata2/matchType 配置
    observation: 比较抑制前后 triggerAction 输出变化
    timing: 组合逻辑，无时钟沿和背压
    source: MemTrigger/design__load-trigger.md#3-语义
    basis: inferred
    next_action: 确认 debugMode、select、isPrf 与有效 trigger 配置的合法共存关系
  - id: R-VEC-MATCH
    statement: 向量 unit-stride 路径在 select=0、debugMode=0、tEnable=1、load=1 且 vaddr[49:4]==tdata2[63:4] 且 mask 中 tdata2[3:0] 指定位非零时命中，且不检查 isPrf；vaddr[49:4] 零扩展为 60 bit 与 tdata2[63:4] 比较，因此 tdata2[63:50] 非零时不匹配
    precondition: isVectorUnitStride=1，vaddr 为 50 bit，mask 为 16 bit，tdata2 为 64 bit，tdata2[3:0] 选择 mask 的 bit 0..15
    observation: 输入稳定后采样 triggerAction[3:0]；单槽隔离观察向量命中，多槽用于动作聚合；槽内部 hit 不是端口，不可直接观察
    timing: 组合逻辑，无时钟沿和背压
    source: MemTrigger/design__load-trigger.md#3-语义
    basis: inferred
    next_action: 确认向量路径 isPrf 忽略语义、tdata2[63:50] 高位行为及 mask 约定
  - id: R-VEC-SUPPRESS
    statement: 向量路径在 select=1、debugMode=1、tEnable=0 或 load=0 时不命中，且 mask 中指定位为 0 或高 60 位不相等时不命中
    precondition: isVectorUnitStride=1，tdata2 低位选择位在 0..15 范围内
    observation: 比较向量匹配不成立时的 triggerAction 输出
    timing: 组合逻辑，无时钟沿和背压
    source: MemTrigger/design__load-trigger.md#3-语义
    basis: inferred
    next_action: 确认向量 mask 与 tdata2 低位由生产者提供的合法域
  - id: R-CHAIN-GATE
    statement: 槽自身 chain=1 时该槽不触发；前槽 chain=1 时后槽必须前槽原始命中且两槽 timing 相等才可触发
    precondition: 四槽配置和 enable 已给出，任意命中组合
    observation: 在输入稳定后比较各槽命中条件下的 triggerAction
    timing: 组合逻辑，无时钟沿和背压
    source: MemTrigger/design__load-trigger.md#3-语义
    basis: inferred
    next_action: 确认 chain/timing 的生产者编码及跨槽门控语义
  - id: R-ACTION-DMODE
    statement: 任一可触发槽 action=4'h1 时输出 triggerAction=4'h1，且优先于断点动作
    precondition: 至少一个槽可触发，action 取值为 4 bit 端口输入
    observation: 输入稳定后观察 triggerAction[3:0]
    timing: 组合逻辑，无时钟沿和背压
    source: MemTrigger/MemTrigger.sv#143-148
    basis: inferred
    next_action: 确认 TriggerAction 编码 4'h1 与 DebugMode 动作的独立规格
  - id: R-ACTION-BP
    statement: 无可触发 DebugMode 槽时，任一可触发槽 action=4'h0 且 triggerCanRaiseBpExp=1 时输出断点动作；资料写 4'h0 而 RTL 为 4'hA，期望值未确认
    precondition: 至少一个 action=4'h0 的可触发槽，triggerCanRaiseBpExp=1
    observation: 输入稳定后观察 triggerAction[3:0]
    timing: 组合逻辑，无时钟沿和背压
    source: MemTrigger/design__load-trigger.md#3-语义 与 MemTrigger/MemTrigger.sv#149-155 冲突
    basis: open
    next_action: 请用户提供 TriggerAction 枚举定义或 owner 确认 action=0 断点分支输出 4'hA 还是 4'h0
  - id: R-ACTION-NONE
    statement: 没有可触发的 DebugMode 或断点动作时输出 triggerAction=4'hF
    precondition: 所有槽不命中，或命中的槽 action 既非 4'h1 也非满足条件的 4'h0，或 triggerCanRaiseBpExp=0
    observation: 输入稳定后观察 triggerAction[3:0]
    timing: 组合逻辑，无时钟沿和背压
    source: MemTrigger/MemTrigger.sv#143-155
    basis: inferred
    next_action: 确认 TriggerAction.None 编码及 action 其他取值的处理
checkpoints:
  - id: C-SCALAR-MATCH
    requirement: R-SCALAR-MATCH
    stimulus: 驱动 isVectorUnitStride=0、单槽或多槽合法配置，遍历 matchType 0/1/2/3 及 vaddr 与 tdata2[49:0] 的等于/小于/大于边界，并含 tdata2[63:50] 非零对照
    observation: 组合输入稳定后（无时钟、复位或握手端口）对同一输入向量采样 triggerAction[3:0] 并保存全部输入；内部 tiggerVaddrHit_*/triggerCanFireVec_* 仅用于定位，不作 oracle
    comparison: 用独立标量匹配公式（matchType 0 相等、2 >=、3 <、1 不匹配）与动作优先级规则逐样本比较 triggerAction；完成义务为该检查点所有边界样本均完成一次稳定采样与比较，无未比较样本，差异保留为 bug 证据
  - id: C-SCALAR-SUPPRESS
    requirement: R-SCALAR-SUPPRESS
    stimulus: 在标量匹配成立的基础上分别置 select=1、debugMode=1、isPrf=1、tEnable=0、load=0 抑制并构造未抑制正对照
    observation: 组合输入稳定后对每个抑制/正对照输入向量采样 triggerAction[3:0] 并保存输入上下文
    comparison: 与独立公式比较，确认每个抑制条件单独成立时该槽不命中且不产生对应动作，同时正对照仍命中；完成义务为 5 个抑制条件各自正反样本均完成比较
  - id: C-VEC-MATCH
    requirement: R-VEC-MATCH
    stimulus: 驱动 isVectorUnitStride=1，覆盖 vaddr[49:4] 与 tdata2[63:4] 相等/不等、mask 命中位 0..15、tdata2[63:50] 非零导致高位不等，以及 isPrf=0/1 对照
    observation: 组合输入稳定后采样 triggerAction[3:0] 并保存输入向量；不观察未导出的 triggerVaddr/triggerMask
    comparison: 与独立向量匹配公式（vaddr[49:4] 零扩展为 60 bit 等于 tdata2[63:4] 且 mask[tdata2[3:0]] 非零）比较，并核对 isPrf 不改变向量结果；完成义务为高 60 位、mask 16 位选择及 isPrf 对照样本均完成比较
  - id: C-VEC-SUPPRESS
    requirement: R-VEC-SUPPRESS
    stimulus: 向量路径分别置 select=1、debugMode=1、tEnable=0、load=0 抑制，以及 mask[tdata2[3:0]]=0、高 60 位不等
    observation: 组合输入稳定后对每个不匹配输入向量采样 triggerAction[3:0] 并保存输入上下文
    comparison: 与独立向量公式比较，确认不产生动作且无额外动作；完成义务为每个抑制与不匹配条件均完成比较
  - id: C-CHAIN-GATE
    requirement: R-CHAIN-GATE
    stimulus: 对相邻槽对 (0,1)、(1,2)、(2,3) 组合 chain/timing/hit 配置，覆盖前槽命中/不命中、timing 相等/不等、自身 chain=1 与前槽原始命中对照，并含槽 0 自身 chain=1
    observation: 组合输入稳定后对每个配置采样 triggerAction[3:0] 并保存输入；不把内部 canFire 当作端口
    comparison: 与独立 chain 门控模型（自身 chain=1 禁止触发；前槽 chain=1 要求前槽原始命中且 timing 相等，引用原始命中而非前槽 canFire）比较并保留成对反例样本；完成义务为三对相邻槽及槽 0 自身 chain 样本均完成比较
  - id: C-ACTION-DMODE
    requirement: R-ACTION-DMODE
    stimulus: 让多个可触发槽分别配置 action=4'h1 与 action=4'h0，覆盖 DebugMode 与断点同时满足、多槽同时 DebugMode
    observation: 组合输入稳定后采样 triggerAction[3:0] 并保存输入向量
    comparison: 独立期望为任一可触发槽 action=4'h1 时 triggerAction=4'h1 且优先于断点动作；完成义务为 DebugMode 单槽、与断点共存及多槽组合样本均完成比较
  - id: C-ACTION-BP
    requirement: R-ACTION-BP
    stimulus: 构造 action=4'h0 可触发槽并分别驱动 triggerCanRaiseBpExp=0/1，等待冲突确认
    observation: 组合输入稳定后采样 triggerAction[3:0] 并保存输入向量，但当前不预设唯一期望
    comparison: 资料 4'h0 与 RTL 4'hA 的冲突未解决（basis=open），当前不得计为已完成检查；关闭条件为 owner 确认 TriggerAction 编码后补齐独立期望与比较
  - id: C-ACTION-NONE
    requirement: R-ACTION-NONE
    stimulus: 覆盖所有槽不命中、命中槽 action 非 0/1、断点动作被 triggerCanRaiseBpExp=0 屏蔽，以及 DebugMode 与断点均不成立
    observation: 组合输入稳定后采样 triggerAction[3:0] 并保存输入向量
    comparison: 独立期望为 4'hF，与输出逐位比较；完成义务为上述每类无动作样本均完成比较，无额外响应
```
