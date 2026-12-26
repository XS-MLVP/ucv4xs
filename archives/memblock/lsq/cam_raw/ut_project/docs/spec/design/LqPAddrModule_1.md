
# LqPAddrModule_1 设计规格

状态：验证侧候选规格（DUT 功能与端口理解阶段已补齐 requirements、behavior_groups、checkpoints 及观察点精度清单；全部行为依据仍为 `inferred`/`open`）。本任务配置 `ut_document_mode=derive`、`documents={}`，未提供可由设计 owner 确认的独立合同文本；以下行为均从启动时提供的资料与 RTL 推导，`basis` 保持 `inferred`/`open`，不构成独立正确性证明。若后续取得已确认的独立规格，应补充来源并更新状态。

## 范围与来源

本次 DUT 为 `LqPAddrModule_1`（工程键 `cam_raw`），是 XiangShan LoadQueueRAW 的物理地址 CAM 叶子模块，来自 `LqPAddrModule_1/LoadQueueData.scala:136` 的 `LqPAddrModule` 类（`LoadQueueRAW.scala:93-103` 在 `loadQueueRAW.paddrModule` 实例化，`LqPAddrModule_1/LoadQueueData.scala:32-133` 定义通用 `LqRawDataModule`）。工程入口沿用 `ut_project/workspace.json`：环境 `env/__init__.py`、测试目录 `tests`、设计规格 `docs/spec/design/LqPAddrModule_1.md`、验证规格 `docs/spec/verification/LqPAddrModule_1.md`；RTL 与文件清单见 `ut_project/results/input_inventory.json` 和 `LqPAddrModule_1/filelist.f`。

| 输入文件 | SHA-256（input_inventory.json） | 说明 |
|---|---|---|
| `LqPAddrModule_1/LqPAddrModule_1.sv` | `3c6b583b8320d5760b18c23f44cb2f3343d6a856013c83e5eb3a1f739ba6dfe3` | 生成顶层，CIRCT firtool-1.162.0-param |
| `LqPAddrModule_1/DelayNWithValid_62.sv` | `40e18f2cdff3306e59b080ab825cb56318ac199bd3acac5d9c38fcc53eca0a29` | 写地址译码 7 位流水（1 级） |
| `LqPAddrModule_1/DelayNWithValid_65.sv` | `a6754a4833fe47b620c4dc7d261b5821c282342d3f46bc520c457dc46217fb1c` | 写数据 24 位流水（1 级） |
| `LqPAddrModule_1/DelayN_8.sv` | `84936e9f5523ab788ac19f84c2220687957a6f3c5ae5f82b6cb77fda9ddc0d03` | 写使能 1 位流水（1 级） |
| `LqPAddrModule_1/LoadQueueData.scala` | `4a325b553281a1db3613a9b3b4dfd462e0a8de70af96af7c20bc352b2b729f40` | 类定义与比较逻辑源 |
| `LqPAddrModule_1/LoadQueueRAW.scala` | `5cdbce66141eb9f7f3817f1963d46f12c289481d67258c5108b93fd397a3a68b` | 父块实例化与消费方 |

提供的参考文档包括 `LqPAddrModule_1/design__README.md`、`design__cam.md`、`verification__README.md`、`verification__plan.md`。其中 `design__cam.md` 明确标注“验证侧整理、未声明设计 owner 批准”，且各文档引用的基线标识不一致（`design__cam.md` 为 `893e1580b`，`design__README.md` 当前切分为 `public-e716c7658`，`verification__README.md` 为 `public-9b0eeb0a5`，`verification__plan.md` 为 `public-a0c2a26cb`）；本任务只以 `input_inventory.json` 中的实际文件指纹为受验身份，基线归属待确认（见“未决项与确认请求”）。

## 参数与版本约定

从 `LoadQueueRAW.scala:93-103` 与生成 RTL 端口/行为反推生效参数：

| 参数 | 生效值 | 依据 |
|---|---|---|
| `gen` 数据宽度 | 24 位（`UInt(PartialPAddrWidth.W)`，端口 `[23:0]`） | RAW 源实例化 + 生成端口 |
| `numEntries` | 56（`LoadQueueRAWSize`） | 源实例化 + 56 个 `io_violationMmask*` 输出 |
| `numWrite` | 3（`LoadPipelineWidth`） | 源实例化 + `io_wen_0..2` |
| `numWBank` | 8（`LoadQueueNWriteBanks`），每 bank 连续 7 项 | 源实例化 + `writeAddrDec` 按 7 位分段 |
| `numWDelay` | 2（两个上升沿） | 源实例化 + 1 级 DelayN 流水 + data 寄存器 |
| `numCamPort` | 2（`StorePipelineWidth`） | 源实例化 + `violationMdata_0/1` 与两组 mask |
| `enableCacheLineCheck` | true | 源实例化 + `io_violationCheckLine_0/1` 存在 |
| `paddrOffset` | 4（`DCacheLineOffset=6` 减 4 得 2） | `LoadQueueData.scala:151-160` 与 RTL 比较位段 `[23:2]` |
| `numRead` | 源码为 3（`LoadPipelineWidth`） | 源实例化；生成优化移除 `ren/raddr/rdata` |

生成模块无 `reset` 端口，无同步读/读使能端口，无 `releaseMdata/releaseViolationMdata` 端口（源接口被生成优化删除）。这些端口缺失作为观察边界记录，不视为已实现或已验证的功能。

## 端口与可观察性

| 端口组 | 方向与位宽 | 语义 |
|---|---|---|
| `clock` | 输入 1 位 | 唯一时钟，上升沿采样 |
| `io_wen_0..2` | 输入 3×1 位 | 3 个写口使能 |
| `io_waddr_0..2` | 输入 3×6 位 | 槽位地址，合法域 0..55（56..63 越界） |
| `io_wdata_0..2` | 输入 3×24 位 | 写入比较键（物理地址截断编码） |
| `io_violationMdata_0/1` | 输入 2×24 位 | 两个 CAM 查询键 |
| `io_violationCheckLine_0/1` | 输入 2×1 位 | 每个查询口独立选择 cacheline 模式 |
| `io_violationMmask_0_0..55` | 输出 56×1 位 | 查询口 0 对 56 个槽位的命中候选集合 |
| `io_violationMmask_1_0..55` | 输出 56×1 位 | 查询口 1 对 56 个槽位的命中候选集合 |

可观察输出仅为两组组合比较结果，直接由内部 56×24 位寄存器与查询输入决定；比较为组合逻辑，查询不需要握手/valid。禁止把源码内部 `data_*` 寄存器或 DelayN 寄存器当作独立 oracle。

### 接口与真实 RTL 核对结论

- **时钟**：唯一 `clock` 输入，上升沿采样（`LqPAddrModule_1.sv:47`，`LqPAddrModule_1.sv:642`）；没有其他时钟域、没有 valid/ready 握手，查询为组合逻辑，不虚构握手义务。
- **复位**：生成模块与 3 个 DelayN 子模块均无 `reset` 端口；`data_0..55` 与 DelayN 寄存器仅在 `ENABLE_INITIAL_REG_`/`RANDOMIZE_REG_INIT` 下初始化（`LqPAddrModule_1.sv:924-998`），不能把仿真初值当规格。
- **方向与位宽**：核对 `LqPAddrModule_1.sv:46-173`，与“端口与可观察性”表一致：3×1 位 `io_wen`、3×6 位 `io_waddr`、3×24 位 `io_wdata`、2×24 位 `io_violationMdata`、2×1 位 `io_violationCheckLine` 为输入；2×56 个 1 位 `io_violationMmask_*` 为输出；无 `ren/raddr/rdata`、无 `releaseM*`/`releaseViolationM*`。
- **写入通路**：`io_wen_i` 与 7 位 bank 译码经 `DelayN_8`（1 级）与 `DelayNWithValid_62`（1 级）后，与 `DelayNWithValid_65` 输出的 24 位写数据在 `data_*` 寄存器写入（`LqPAddrModule_1.sv:999-1049` 及 `LqPAddrModule_1.sv:642-923`），共 2 个上升沿；越界 `waddr` 56..63 使所有 bank 的 `|writeAddrDec[b*7+6:b*7]` 为 0（如 `LqPAddrModule_1.sv:1019`），写入被丢弃；源码 `LoadQueueData.scala:128-132` 的冲突断言在生成 RTL 中未保留（全文无 assert）。
- **查询通路**：`LqPAddrModule_1.sv:1407-1742` 的每个槽位输出为 `io_violationMdata_p[23:2] == data_j[23:2] & (io_violationCheckLine_p | io_violationMdata_p[1:0] == data_j[1:0])`，与 `LoadQueueData.scala:151-158`（`DCacheLineOffset=6`、`paddrOffset=4` 得 `cacheLineOffset=2`）一致；两个查询口互不复用输入。
- **消费者与上游责任**：`LoadQueueRAW.scala:137-175` 只对合法 `enqIndex`（0..55）写 `paddrModule`；`LoadQueueRAW.scala:305-334` 用 `RegEnable(storeIn(i).bits.paddr/wlineflag, valid)` 驱动两个查询口，并把 `paddrModule.io.violationMmask(i)` 与 `maskModule.io.violationMmask(i)` 取交集后再按 `allocated && datavalid && robIdx.isAfterSlot && !needFlush && !willRevoke` 过滤并选择最老项。上述过滤、最老选择、revoke/redirect 与 paddr 编码（`genPartialPAddr`）均由父层承接，本 DUT 无对应端口或状态。

### 观察点精度与未证明义务

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| `OBS-KEY-24` | 比较键（wdata / violationMdata） | 24 位（`UInt(PartialPAddrWidth.W)`） | `io_wdata_0..2[23:0]`、`io_violationMdata_0/1[23:0]` | LoadQueueRAW `genPartialPAddr(paddr[27:4])` | 关闭：端口位宽完整，本层只验证编码相等/位段 | 独立规格确认后保持 | LoadQueueRAW 负责 paddr→24 位 hash | 本层不证明物理地址 hash 编码算法 |
| `OBS-MASK-56` | 槽位命中候选集合 | 56×1 位 | `io_violationMmask_0_0..55`、`io_violationMmask_1_0..55` | LoadQueueRAW 与 LqMaskModule mask 交集后过滤/选择 | 关闭：全部 56 位导出，可逐槽位比较 | 逐槽位完整 mask 比较 | LoadQueueRAW 承接命中后过滤与最老选择 | 本层 mask 命中不等于最终 rollback |
| `OBS-READ` | 同步读口 `ren/raddr/rdata` | 源码 3 个读口×24 位 | 生成端口无（生成优化删除） | 本实例 LoadQueueRAW 未连接 | 未证明（裁剪，非不适用） | 由上层提供独立读取观察路径或设计 owner 给出裁剪依据 | 设计 owner / 上层 | 不能声称源类同步读功能已验证 |
| `OBS-RELEASE` | `releaseM*`/`releaseViolationM*` 查询口 | 源 2×24 位键、2×56 位 mask | 生成端口无（生成优化删除） | 本实例 LoadQueueRAW 未连接 | 未证明（裁剪，非不适用） | 同 `OBS-READ` | 设计 owner / 上层 | 不能计入本层 PASS |
| `OBS-RESET` | 复位与未写初值 | 无 reset，`data_*` 无复位初值 | 无 reset 端口 | LoadQueueRAW 以 `allocated=RegInit(false)` 过滤未分配槽位 | 不适用（无复位行为）；初值未定义 | 验证前用合法写显式初始化全池或模型屏蔽未写槽位 | LoadQueueRAW `allocated` | 未写槽位初值不可当规格 |
| `OBS-ILLEGAL` | `waddr` 56..63 与同拍同地址多写 | 6 位地址/3 写口 | 端口可驱动，但无独立合同 | 源 LoadQueueRAW 只写合法 `enqIndex` | 未证明（open） | 设计 owner 确认合同语义 | 设计 owner | 不纳入正常功能预期，见 `CAM-ILLEGAL` |
| `OBS-PARENT` | allocated/valid/robIdx 过滤、最老选择、revoke/redirect、字节 mask 交集 | 父层状态 | 本 DUT 无对应端口 | LoadQueueRAW + LqMaskModule | 出域（父层承接） | 由父 DUT 验证 | LoadQueueRAW / LqMaskModule | 本层 PASS 不等于 LoadQueueRAW 通过 |

## 责任边界与候选行为

| 行为族 / 候选 ID | 行为要求（候选） | 本层责任与合法前提 | 观察点 / 禁止副作用 | 出域 / 上层承接 |
|---|---|---|---|---|
| 写入 `CAM-WRITE` | 每个合法使能写口把 24 位键写入唯一目标槽位；单路、同 bank 多路、跨 bank 多路均正确 | 本层 56 槽位/8 bank/3 写口；`wen_i` 时地址在 0..55，且同拍启用地址互不相同 | 写入后按真实查询口逐槽位比较整个 56 位 mask，未写槽位保持原值 | 未分配/取消条目过滤由 LoadQueueRAW 负责 |
| 写入可见时序 `CAM-TIMING` | 写事务在采样边沿 N 记入后，N 结束前沿前结果仍为旧值，N+1 后新键参与查询 | 本层 `numWDelay=2`；查询为组合逻辑 | 边沿前后分别采样 mask；不得提前或迟到生效 | 上层按 RAW 选择流水消费 |
| 保持/隔离 `CAM-HOLD` | 禁用写口不改变存储；禁用口上变化的地址/数据不得污染；在途写只按合法批次生效 | 本层；`wen=0` 时 payload 可为任意值 | 持续查询全池比较；写入流水有界排空 | 无 |
| 地址比较 `CAM-MATCH` | 查询精确返回完整 56 位候选集合：不命中、单命中、多槽同键、最高/最低位不同、跨 bank 同时命中 | 本层；查询键任意 24 位 | 逐槽位比较整个 mask 集合而非仅“是否命中” | 命中后的最老选择、allocated/datavalid/robIdx/redirect 过滤由 LoadQueueRAW 负责 |
| 查询口独立 `CAM-PORTS` | 两个查询口各自使用自己的 `violationMdata` 与 `violationCheckLine`，互不串扰 | 本层 2 个 CAM 口 | 同拍不同查询、同拍正反例、逐口比较 | 到 LqMaskModule 的字节 mask 交集由父块组合 |
| 行模式扩展 `CAM-SCOPE` | `checkLine=1` 时比较键 `[23:2]` 相等即可命中（忽略低 2 位），`checkLine=0` 时要求 24 位完整相等；不同 cacheline 不命中 | 本层 `enableCacheLineCheck=true`、`paddrOffset=4`；仅扩展同 line 不同 word，不跨行 | 分别选择两种模式，对同 line 邻 word 与另一 line 做正反例 | 物理地址 hash 编码算法（`genPartialPAddr`）由父层承接，本块不证明 |
| 槽位重写 `CAM-REUSE` | 同槽位重写撤销旧键并建立新键；相邻拍覆盖、跨 bank 交错覆盖不产生提前、迟到或旧写覆盖新值 | 本层；合法写序列，同拍同地址多写为非法域 | 重写后新旧键同时查询逐槽位比较 | 无 |

已删除接口（`ren/raddr/rdata`、`releaseM*`、`releaseViolationM*`）不在本层可验证范围；无 reset 端口意味着复位行为不适用，未写槽位初值未定义；非法输入（越界地址 `waddr` 56..63 或同拍同地址多写）不纳入正常功能随机，也不作为正确性预期来源。

## 主要风险

1. **无独立确认依据**：`document_mode=derive` 且 `documents={}`，现有文档为验证侧整理且基线标识冲突；所有行为保持 `inferred/open`，不能声称独立 oracle 已确认。需要设计 owner/任务负责人确认权威规格与基线版本。
2. **写可见延迟相位误判**：`numWDelay=2` 与 1 级 DelayN 加存储寄存器易被模型差一拍建模；驱动/采样相位（FallingEdge 驱动、RisingEdge 前后观察）错误会造成假 PASS/FAIL。
3. **初值未定义**：56 个 24 位数据寄存器无复位，Verilator 运行初值不可当规格；未写槽位在比较中必须被模型屏蔽，或在验证前用合法写显式初始化全池。
4. **删除端口造成观察盲区**：生成优化移除了读/release 查询接口，不能据此声明整个 `LqPAddrModule` 源类功能已验证。
5. **越界与写冲突**：`waddr` 6 位可编码 0..63 而池仅 56 项；同拍多写同地址在源类有断言但生成 RTL 未必保留，不得用其测试正常优先级。
6. **覆盖分母边界**：原生行/分支/翻转只统计实际构建的 4 个 SV 源文件本体及真实 DelayN 子块；不伪造未插桩组合行，不把声明式 bin 命中当作语义 checked。
7. **父层依赖**：本层只验证 CAM 存储与候选 mask 生成；allocated/valid 过滤、最老违规选择、redirect/revoke、LqMaskModule 字节 mask 交集均由父块承接，本层 PASS 不等于 LoadQueueRAW 通过。

## 覆盖目标

- **功能覆盖**：后续阶段声明的每个 active 场景与行为 bin 须由合法激励真实达到（reached）并由独立比较器检查（checked）；按 `guide_doc/ut_coverage.md`，默认功能覆盖目标为 100%（各组/覆盖点显式约定时按其 goal），不得以场景标签、标题或写使能设置代替实际查询比较；`CAM-WRITE` 的 checked 必须等待对应数据通过真实查询验证。
- **原生覆盖**：本任务 `ut_line_coverage=true`、`ut_native_coverage_thresholds=default`，默认行/分支/翻转阈值各 90%；采集实际请求构建的 `coverage.dat` 并按物理行、分支、翻转零点逐项审阅。零点的 `gap`、`justified`、`optional` 须有独立依据；缺口分类为缺用例/不可达/配置不适用/观察受限，不删除 bin、不降低 goal、不修改阈值来取得绿色结果。
- **范围约定**：受验 DUT 仅 `LqPAddrModule_1`（含其 filelist 中 3 个真实 DelayN 子块），不包含 LoadQueueRAW 父块与 LqMaskModule。目标不承诺任意参数 sweep，只覆盖本次 56 entries/8 bank/3 write/2 delay/2 cam 口/24 位/checkLine 配置。

## 退出约定与交付边界

区分以下层级，互不替代：文档完成（本阶段只完成输入准备与范围约定）、环境/编译完成、用例真实执行完成、功能与覆盖验收。

- **硬件验证通过（严格条件）**：权威独立要求已确认；全部必验行为/场景有合法激励、独立 oracle、真实观察点和完成义务，并在当前签名全量运行中真实执行通过；功能覆盖达到目标；原生覆盖达到默认阈值且全部零点有独立依据处置；无未解决 FAIL/ERROR/INCOMPLETE；源码/RTL/构建/种子/运行回执绑定一致；残余责任明确移交。当前 derive 模式与未确认规格下**不能**宣称满足该条件。
- **报告交付（允许披露未完成范围）**：按本轮 user_instruction “Report verified outcomes and limitations”，最终交付须如实报告已执行用例、通过/失败计数、未测/不可观察范围、未确认项、弃权项与残余责任、测试记录位置；工作流结束或文档完成不把 FAIL/INCOMPLETE 变成 PASS，也不把 inferred 行为写成已确认硬件通过。若需正式硬件验收，须由任务负责人先确认权威独立规格、基线版本与可接受范围。
- **残余与关闭条件**：父层承接项（allocated/valid 过滤、最老选择、redirect/revoke、mask 交集、paddr 编码）标注承接位置与影响；删除端口与无 reset 行为按不适用/未证明记录；未确认版本与规格列为 open，关闭条件为负责人提供独立确认材料；覆盖缺口保留 `gap` 并写补测或阻塞说明，不因登记残余自动豁免。

## 未决项与确认请求

| ID | 类型 | 缺失内容 | 影响 | 下一动作 |
|---|---|---|---|---|
| `OPEN-SPEC-BASIS` | open | 设计 owner 批准的独立 CAM 规格/版本；当前文档基线标识冲突且声明未获批准 | 无法把候选要求升级为 confirmed；最终不能声称硬件通过 | 请任务负责人提供权威规格及基线版本；否则按报告交付如实披露 |
| `OPEN-BASELINE` | open | 实际 RTL 指纹与 `893e1580b`/`public-e716c7658`/`public-9b0eeb0a5`/`public-a0c2a26cb` 的对应关系 | 追溯与历史证据不可合并 | 负责人确认本次受验基线或提供 manifest |
| `OPEN-COVERAGE-SCOPE` | open | 功能覆盖目标是否全组 100%、原生阈值是否沿用 default | 影响验收结论与残余判定 | 任务负责人确认；未确认前按 guide_doc 默认与披露边界执行 |
| `OPEN-EXTERNAL-OBS` | open | 删除端口/无 reset/父层过滤行为无法在本 DUT 观察 | 这些范围不能计入本层 PASS | 记录为未证明/出域，必要时由父 DUT 验证承接 |

```yaml
kind: design
dut: LqPAddrModule_1
behavior_groups:
- id: G-WRITE
  behavior: 合法使能写口把 24 位比较键写入地址对应的唯一槽位，单口/同 bank 多口/跨 bank 多口写入正确且不污染其他槽位
  source: LqPAddrModule_1/LoadQueueData.scala#L77-L124
  responsibility: 本层 LqPAddrModule_1（56 槽位/8 bank/3 写口）；allocated/valid 过滤与最老选择由 LoadQueueRAW 父块承接
  requirements:
  - CAM-WRITE
- id: G-TIMING
  behavior: 写事务在采样上升沿 N 接受后按 numWDelay=2 的同步延迟可见：N 后仍为旧值，N+1 后新键参与组合查询
  source: LqPAddrModule_1/LoadQueueData.scala#L93-L124
  responsibility: 本层 LqPAddrModule_1 写流水与存储寄存器；上层按 RAW 选择流水消费
  requirements:
  - CAM-TIMING
- id: G-HOLD
  behavior: 禁用写口不改变存储，禁用口上任意变化的地址/数据不得污染；在途写只按合法批次生效并有限排空
  source: LqPAddrModule_1/LoadQueueData.scala#L94-L98
  responsibility: 本层 LqPAddrModule_1 写使能与 DelayN 流水
  requirements:
  - CAM-HOLD
- id: G-MATCH
  behavior: 查询口精确生成完整 56 位候选集合（不命中/单命中/多槽同键/位差/跨 bank），逐槽位反映 24 位相等性
  source: LqPAddrModule_1/LoadQueueData.scala#L149-L164
  responsibility: 本层 LqPAddrModule_1 组合 CAM 比较；命中后的 allocated/datavalid/robIdx/redirect 过滤与最老选择由 LoadQueueRAW 承接
  requirements:
  - CAM-MATCH
- id: G-PORTS
  behavior: 两个查询口各自使用自己的查询键与 checkLine，同拍独立比较、互不串扰
  source: LqPAddrModule_1/LoadQueueData.scala#L152-L164
  responsibility: 本层 LqPAddrModule_1 两个 CAM 查询口；到 LqMaskModule 的字节 mask 交集由父块组合
  requirements:
  - CAM-PORTS
- id: G-SCOPE
  behavior: checkLine=0 要求 24 位全等；checkLine=1 仅比较 [23:2]（忽略低 2 位，同 cacheline 邻 word 命中），不跨行命中
  source: LqPAddrModule_1/LoadQueueData.scala#L151-L158
  responsibility: 本层 LqPAddrModule_1（enableCacheLineCheck=true、paddrOffset=4）；物理地址 hash 编码 genPartialPAddr 由父层承接
  requirements:
  - CAM-SCOPE
- id: G-REUSE
  behavior: 槽位合法重写撤销旧键并建立新键，相邻拍/跨 bank/跨写口覆盖后最终键正确且无提前、迟到或旧写覆盖新值
  source: LqPAddrModule_1/LoadQueueData.scala#L111-L124
  responsibility: 本层 LqPAddrModule_1；同拍同地址多写为非法域
  requirements:
  - CAM-REUSE
- id: G-ILLEGAL
  behavior: 越界地址（56..63）与同拍同地址多写的合同语义未确认，不得把 RTL 现象当作规格
  source: pending-owner-confirmation
  responsibility: 本层合法域外；当前不纳入正常功能预期
  requirements:
  - CAM-ILLEGAL
requirements:
- id: CAM-WRITE
  statement: 每个使能写口在上升沿采样后将 24 位写数据写入其 6 位地址对应的唯一槽位；覆盖 0..55 全部槽位及 3 个写口，单口、同 bank 多口、跨 bank 多口写入后，该槽位在写可见延迟后保存最后写入值，未写槽位保持原值。
  precondition: clock 上升沿采样；io_wen_i=1 的写口 io_waddr_i 在合法域 0..55 且同拍所有使能地址两两不同；禁用写口的地址/数据可为任意值；无 reset 端口。
  observation: 在后续周期通过两个查询口 io_violationMmask_0_0..55 与 io_violationMmask_1_0..55 的完整 56 位候选集合观察目标槽位及全池；禁止读取内部 data_* 或 DelayN
    寄存器作独立 oracle。
  timing: 写事务在采样上升沿 N 接受；N 后至 N+1 前仍为旧值，N+1 上升沿后新键参与组合查询（numWDelay=2）。
  source: LqPAddrModule_1/LoadQueueData.scala#L77-L124; LqPAddrModule_1/LqPAddrModule_1.sv#L642-L923
  basis: inferred
  next_action: 请设计 owner 提供并确认权威 CAM 规格与基线版本，才能升级为 confirmed 独立 oracle。
- id: CAM-TIMING
  statement: 写事务在采样上升沿 N 接受后，N 之后 N+1 之前的组合查询结果不含新键；N+1 上升沿之后新键参与查询。查询为纯组合，不需要 valid/ready 握手或额外时钟拍。
  precondition: 写口合法且使能；观察窗口内查询键与 checkLine 合法；无 reset 端口。
  observation: 在上升沿前、N 后、N+1 后分别读取两组 56 位 mask，与独立模型按可见时间排队的写事务比较。
  timing: 写可见延迟 numWDelay=2 个上升沿；组合查询随输入在同一仿真时刻更新。
  source: LqPAddrModule_1/LoadQueueData.scala#L93-L124; LqPAddrModule_1/LqPAddrModule_1.sv#L999-L1049
  basis: inferred
  next_action: 取得权威规格确认延迟相位；动态阶段用采样边沿实测验证。
- id: CAM-HOLD
  statement: io_wen_i=0 的写口不改变任何槽位；该口上地址/数据任意变化不得污染存储。在途写只按被接受的合法批次生效，流水排空后无额外写入。
  precondition: 合法写序列；禁用口 payload 可为任意值；无 reset 端口。
  observation: 空闲保持及毒化禁用口 payload 后查询全池 mask；在途写后等待至少 2 个上升沿排空再查。
  timing: 每个上升沿后观察，覆盖写流水排空后的稳定状态。
  source: LqPAddrModule_1/LoadQueueData.scala#L94-L98; LqPAddrModule_1/LqPAddrModule_1.sv#L1017-L1031
  basis: inferred
  next_action: 取得权威规格确认禁用口与在途写的合同。
- id: CAM-MATCH
  statement: 每个查询口按该口查询键与每个槽位的 24 位存储键产生完整 56 位命中候选集合：不命中、单槽命中、多槽同键、24 位任一位不同的正反例（含最高/最低位）、跨 bank 同键均逐槽位精确反映相等性。
  precondition: 槽位已由合法写初始化/更新；查询键任意 24 位；无 reset 端口。
  observation: 同拍读取该查询口 io_violationMmask_p_0..55 全部 56 位，与独立存储模型逐槽位比较，不只比较是否命中。
  timing: 组合输出，随查询键/存储键变化在同一拍更新。
  source: LqPAddrModule_1/LoadQueueData.scala#L149-L164; LqPAddrModule_1/LqPAddrModule_1.sv#L1407-L1742
  basis: inferred
  next_action: 取得权威规格确认完整候选集合语义与比较宽度。
- id: CAM-PORTS
  statement: 两个查询口各自使用自己的 io_violationMdata_p 与 io_violationCheckLine_p 独立产生 mask；同拍不同查询、同拍正反例及同拍切换模式时互不串扰。
  precondition: 两查询口输入合法；无 reset 端口。
  observation: 同拍分别读取两组 56 位 mask，逐口与各自独立模型比较。
  timing: 组合输出，同拍更新。
  source: LqPAddrModule_1/LoadQueueData.scala#L152-L164; LqPAddrModule_1/LqPAddrModule_1.sv#L57-L60
  basis: inferred
  next_action: 取得权威规格确认多查询口独立性。
- id: CAM-SCOPE
  statement: checkLine=0 时要求查询键与存储键 24 位全等；checkLine=1 时仅要求 [23:2] 相等（忽略低 2 位，同 cacheline 邻 word 命中），不同 cacheline（[23:2] 不同）不命中。
  precondition: enableCacheLineCheck=true、paddrOffset=4（DCacheLineOffset=6，故 cacheLineOffset=2）；查询键/存储键合法；无 reset 端口。
  observation: 两查询口分别在 checkLine=0/1 下对相同 word、同 line 不同 word、不同 line 的 mask 逐槽位比较。
  timing: 组合输出，同拍随 checkLine 与查询键更新。
  source: LqPAddrModule_1/LoadQueueData.scala#L151-L158; LqPAddrModule_1/LqPAddrModule_1.sv#L1407-L1742
  basis: inferred
  next_action: 取得权威规格确认行模式位段；paddr hash 编码由父层承接，本层不证明。
- id: CAM-REUSE
  statement: 对已写槽位的合法重写撤销旧键并建立新键；连续拍覆盖同一槽位、跨 bank 交错覆盖、跨写口覆盖后最终值与最后被接受的写一致，不出现提前/迟到生效或旧写覆盖新值。
  precondition: 合法写序列，地址在 0..55，同拍同地址多写为非法域且不纳入预期；无 reset 端口。
  observation: 每次重写后按可见延迟查询新旧键的全池 mask；流水排空后核对所有槽位最终键。
  timing: 按 CAM-TIMING 的 numWDelay=2 规则逐拍生效。
  source: LqPAddrModule_1/LoadQueueData.scala#L111-L124; LqPAddrModule_1/LqPAddrModule_1.sv#L642-L923
  basis: inferred
  next_action: 取得权威规格确认覆盖与冲突边界。
- id: CAM-ILLEGAL
  statement: 越界写地址（56..63）与同拍同地址多写的合同语义未确定；RTL 观察显示越界写被所有 bank 解码屏蔽（写入被丢弃），生成 RTL 未保留源码冲突断言，这些现象不得作为规格预期。
  precondition: 输入超出合法域：waddr 56..63 或同拍多个使能口同地址。
  observation: 不在正常功能比较中作为预期来源；如需验证须先取得合同，仅可作有界探针并标注非规格。
  timing: 待合同确认。
  source: pending-owner-confirmation
  basis: open
  next_action: 向设计 owner 确认越界地址与同拍同地址多写的合同语义；确认前保持合法域内验证并保留为未证明范围。
checkpoints:
- id: C-WRITE
  requirement: CAM-WRITE
  stimulus: 在合法写端口上将可区分的 24 位键写入槽位 0..55，覆盖全部 56 个槽位分别经 3 个合法写口写入、单写口、同 bank 多写口（同一 7 槽位 bank 内不同地址）、跨 bank 多写口、bank 边界（7/8、27/28、55）与首尾槽位；所有使能口
    io_waddr_i 在 0..55 且同拍互异，禁用口可毒化 payload；写事务在指定上升沿 N 前驱动并保持至采样。
  observation: 在写可见延迟（numWDelay=2）生效后的稳定组合窗口，读取两个查询口 io_violationMmask_0_0..55 与 io_violationMmask_1_0..55 的全部 56 位，查询输入 io_violationMdata_p/io_violationCheckLine_p
    选择可区分新旧键的值；不读取内部 data_* 或 DelayN 寄存器作为判据。
  comparison: 与独立 56×24 位存储模型按合法写历史逐槽位比较完整 mask（每个槽位的相等/不等均比较，而非只判断是否有任意命中），并核对所有未写/未更新槽位保持原值；完成义务为每个目标槽位与全池最终态均在真实查询口完成比较，且无未偿还的在途写。
- id: C-TIMING
  requirement: CAM-TIMING
  stimulus: 在上升沿 N 提交一个合法写（地址/键与旧值可区分），并在 N 前、N 后、N+1 后的稳定窗口用相同或互补查询键读取；覆盖单口与多口写，使能口地址合法且同拍互异。
  observation: 记录 io_wen_0..2/io_waddr_0..2/io_wdata_0..2 的实际采样时刻，并在各稳定窗口读取两组 io_violationMmask_0/1_0..55 全部 56 位；有效相位为输入稳定且组合逻辑已传播后的窗口，按上升沿前后区分，不把时钟沿竞争瞬间当判据。
  comparison: 与按 numWDelay=2 排队的独立写历史模型比较：N 前与 N 后仍反映旧键，N+1 上升沿后新键参与组合查询；查询无需 valid/ready 握手；完成义务为三个相位均有实际输出比较并确认无提前或迟到可见。
- id: C-HOLD
  requirement: CAM-HOLD
  stimulus: 在 io_wen_i=0 的写口上保持或逐拍改变 io_waddr_i/io_wdata_i（可含不同 bank、边界或越界地址作毒化，但不视为合法写入），穿插合法写；最后合法写后继续运行至少 2 个上升沿使写流水排空。
  observation: 在毒化前、毒化期间、合法写排空后的稳定窗口查询全池两组 56 位 mask；同时观察禁用口未产生额外槽位变化。
  comparison: 与独立存储模型比较：禁用写口不改变任何槽位，只有使能且合法的写更新目标槽位，排空后全池 mask 与最终模型一致；完成义务为覆盖空闲保持、禁用口毒化、在途写排空三种情形并确认无额外写入。
- id: C-MATCH
  requirement: CAM-MATCH
  stimulus: 用合法写初始化/更新槽位，构造不命中、单槽命中、多槽同键、24 位每一位分别翻转的正反例（含最高/最低位）、跨 bank 同键以及全 0/全 1 边界键；查询键取任意 24 位值。
  observation: 同拍读取对应查询口 io_violationMmask_p_0..55 的全部 56 位；有效相位为输入稳定后的组合输出，逐槽位采样而不只看单一命中标志。
  comparison: 与独立 56×24 位存储模型逐槽位计算 24 位相等（checkLine=0 模式）并比较完整 56 位 mask 向量，要求每个槽位与模型一致；完成义务为上述每类正反例均在真实输出上完成逐槽位比较且无未比较槽位。
- id: C-PORTS
  requirement: CAM-PORTS
  stimulus: 同拍给 io_violationMdata_0/1 与 io_violationCheckLine_0/1 赋予不同查询键和模式（含口 0 命中/口 1 不命中、反向正反例、两模式交叉），并可在下一拍切换查询。
  observation: 在同一稳定相位同时读取 io_violationMmask_0_0..55 与 io_violationMmask_1_0..55 两组完整 mask。
  comparison: 每个查询口分别与使用自身查询键和 checkLine 计算的独立模型逐槽位比较，同时核对另一口变化不改变本口预期；完成义务为同拍双口不同键/模式组合实际采样并逐口比较。
- id: C-SCOPE
  requirement: CAM-SCOPE
  stimulus: 对同一存储槽位分别以相同 24 位键、同 line 不同低 2 位 word、不同 [23:2] cacheline 的查询键，在 checkLine=0 与 checkLine=1 下覆盖两个查询口；写键包含低 2 位边界
    00/01/10/11。
  observation: 读取对应查询口 io_violationMmask_p_0..55 的完整 56 位；有效相位为输入稳定后的组合输出。
  comparison: 与独立位段规则比较：checkLine=1 时仅比较 [23:2]，同 line 不同 word 命中；checkLine=0 时要求 [23:0] 全等；[23:2] 不同则不命中；完成义务为两种模式×三类键关系×两个查询口均完成实际比较；paddr
    hash 编码不归本层证明。
- id: C-REUSE
  requirement: CAM-REUSE
  stimulus: 对已写槽位做相邻拍重写（含旧键→新键→旧键）、同拍跨 bank 交错覆盖、跨写口覆盖，并区分同一槽位的最后写入者；所有使能地址在 0..55 且同拍互异。
  observation: 按 numWDelay=2 相位在每次重写后的稳定窗口查询新旧键的全池两组 mask，并在所有写排空后读取最终全池。
  comparison: 与独立存储模型逐拍及排空后比较：最终键等于最后被接受的写，无提前生效、迟到生效或旧写覆盖新值；完成义务为每种重写序列都有逐拍可见性与最终全池比较。
- id: C-ILLEGAL
  requirement: CAM-ILLEGAL
  stimulus: 在合同确认前不把越界 io_waddr_i（56..63）或同拍同地址多写作为正常功能场景；如需诊断探针须独立标注，不得进入正常随机或作为预期依据。
  observation: 当前无已确认独立判据；RTL 观察到的越界丢弃与冲突现象仅登记，不作为规格比较。
  comparison: 保持 open；待设计 owner 确认合法域/优先级后，在 verification 规格定义合法激励、观察与独立比较规则，当前不计入 checked 或 PASS。
```
