
# LqPAddrModule 设计规格

## 范围与输入版本

本次待验证 DUT 为 `LqPAddrModule`（工程内登记为 cam_rar 变体，真实实例层次为 `LqSqWrapper/.../LoadQueueRAR.paddrModule`）。输入盘点由 `UTProject(action="inspect")` 完成，工程骨架由 `UTProject(action="scaffold")` 生成，当前 `ut_document_mode=derive`，盘点文档为空。

| 项目 | 本次约定 |
|---|---|
| DUT / testbench | `LqPAddrModule` / `lqpaddrmodule` |
| RTL 输入 | `LqPAddrModule/LqPAddrModule.sv`、`DelayNWithValid_14.sv`、`DelayNWithValid_17.sv`、`DelayN_159.sv`（`LqPAddrModule/filelist.f`） |
| 生成器 | CIRCT firtool-1.162.0-param |
| 输入指纹 | 以 `ut_project/results/input_inventory.json` 中记录的 6 个 RTL/Scala 文件 SHA-256 为准；修改任一输入须重新盘点与复验 |
| 参数 | 由 `LoadQueueRAR.scala:103-113` 实例化及生成端口反查：16 位比较键、96 entries、3 个写端口、8 个写 bank（每 bank 12 entries）、`numWDelay=1`、3 个比较端口、`enableCacheLineCheck=false`、`paddrOffset=0` |
| 工作版本边界 | `LqPAddrModule/design__cam.md` 引用基线 `893e1580b`；`design__README.md` 引用 `public-e716c7658` / `public-a0c2a26cb`；`verification__plan.md` 引用 `public-a0c2a26cb`；`verification__README.md` 说明 cam_rar 仍为旧基线观察且需重核。源码文档与当前锁定 RTL 的版本对应关系未由设计 owner 确认。 |

### 依据状态说明

当前工程为 `derive` 模式，且启动时提供的资料是验证侧整理文档（`design__README.md` 明确声明“验证侧整理…未声明设计 owner 批准”）和源码/RTL，没有设计 owner 批准的独立需求文档。因此本规格中的所有行为与约束均按 `inferred` 或 `open` 记录，不写 `confirmed`；后续取得独立依据后再升级并同步更新引用。

## 责任边界

`design__cam.md` 与 `LoadQueueData.scala:32-160` 的实例化关系给出本层的候选边界：

| 类别 | 内容 | 本层或承接方 |
|---|---|---|
| 存储职责 | 保存 96 个 16 位比较键；每个槽位由一个 `data_<n>` 寄存器保存 | 本层 `LqPAddrModule` |
| 写入 | 3 个写端口各带 `wen`、7 位 `waddr`、16 位 `wdata`；在上升沿写入指定槽位，写入延迟为 1 个上升沿（生成 RTL 中 DelayN 为直通，实际寄存于 data 数组） | 本层；写入键值的 16 位 partial-address/hash 编码由 `LoadQueueRAR.scala:54-86` 在父块计算 |
| 比较查询 | 4 个组合查询口：`releaseM` 仅 port 2（`io_releaseMdata_2` 对 96 项生成 `io_releaseMmask_2_0..95`）；`releaseViolationM` 为 port 0/1/2（各对 96 项生成 mask） | 本层仅做完整 16 位相等比较；查询是否有效、是否过滤拿到结果由父块决定 |
| 上下游交接 | 父块 `LoadQueueRAR`：写入来自分配逻辑；`releaseViolationM` 用于 load-to-load violation 查询并叠加 `allocated`、`robIdxMask`、`released`；`releaseM` 用于维护父块 `released` 标志 | 上层 `LoadQueueRAR` / 更上层负责；不在本 DUT 验证 |
| 本层不负责 | `allocated`/`valid`/`released` 过滤、ROB 年龄/最老指令选择、redirect/cancel、异常优先级、partial-address hash 算法正确性、同步读/read-enable、reset | 由父块、上游或不属于本 DUT 的变体承担 |
| 已优化移除的源 IO | 生成端口无 `reset`、无 `ren`/`raddr`/`rdata`；`enableCacheLineCheck=false` 不保留 `violationCheckLine`；`violationM` 接口仅以 `releaseViolationM` 形式导出 | 不声明这些功能已验证，不新增伪端口 |

### 合法输入域（候选，inferred）

- 每拍允许 0～3 路写；被使能写口的 `waddr` 必须在 0..95 内；同一拍内被使能写口的 `waddr` 必须互不相同（同地址同拍多写是源码断言禁止的非法输入）。
- 同 bank 不同条目并行写合法；相邻拍覆盖同一槽位也合法。
- 未被使能的写口允许地址/数据变化，但不得影响存储内容或污染结果。
- 查询口为纯组合输入输出，无 ready/valid/时钟接受约束；查询口之间不可串用数据。
- 初值未定义（无 reset），不得把 Verilator 初始化为 0 当作规格；写入前应先以合法写建立确定性状态再做比较。
- `waddr>=96` 超出合法域，不要求定义优先级或作为正向功能覆盖。

### 观察点与禁止副作用

- 可在真实输出端口 `io_releaseMmask_2_0..95` 和 `io_releaseViolationMmask_{0,1,2}_0..95` 逐位观察比较结果。
- 查询掩码是组合逻辑：在驱动稳定后、上升沿前与上升沿后按阶段采样，采样边沿与写入可见沿必须与合同一致。
- 禁止副作用：写入口只能改变目标槽位；禁用写口不得写入；查询不得改变存储；各查询口输出互不串扰。

## 主要风险

1. 写入延迟与采样相位：源 `numWDelay=1` 经生成后 DelayN 叶子为直通，写入在第一个上升沿后可见；若在边沿前采样或按两拍补丁建模会产生假失败/假通过。
2. 槽位与 bank 边界：96 entries 分为 8 个 12 项 bank；7 位 `waddr` 的 96..127 编码越界，bank 边界（11/12、23/24、…、95）容易出现路由或掩码索引错误。
3. 禁用写口污染：禁用口仍可带有变化的地址/数据，必须验证不会改写任何槽位。
4. 初值与复位：生成 RTL 无 reset 口，数据寄存器初值未定义；未先写入就比较会依赖仿真器初值。
5. 多写冲突与覆盖顺序：同拍同地址多写非法，不能作为常规随机；改为验证相邻拍覆盖、跨 bank 并发写，并确认新值生效且旧值不残留。
6. 查询口独立性与完整集合：3 个 `releaseViolationM` 口与 1 个 `releaseM` 口需要分别覆盖正例/反例、多槽同位、最高/最低位差异、跨 bank 命中；不能只测某一端口。
7. 比较语义范围：本 DUT 只做完整 16 位相等；`CAM-SCOPE`（RAW 的 cacheline/word 模式）与 `CAM-BYTES`（mask 的字节相交）仅适用于其他变体，不应在本 DUT 虚增要求或声明已验证。
8. 依据与版本风险：缺少设计 owner 批准的独立规格，且现有文档所引基线与当前锁定 RTL 不一致；相关要求保持 `inferred`/`open`。
9. 覆盖分母风险：比较逻辑与写路由为大段组合/直连语句，原生行覆盖可能对部分直连/叶子模块缺少计数，需如实记录分母边界，不得用行覆盖率替代功能比较。

## 覆盖目标

- 功能覆盖目标来自 `design__cam.md` 的候选功能点：`CAM-WRITE`、`CAM-TIMING`、`CAM-HOLD`、`CAM-MATCH`、`CAM-PORTS`、`CAM-REUSE`。每个功能点需要真实激励、独立比较和完成义务，不以 case 名或写使能置位计为通过。
- `CAM-SCOPE` 仅适用于 cam_raw（`LqPAddrModule_1`），`CAM-BYTES` 仅适用于 cam_mask（`LqMaskModule`），本 DUT 记为不适用并说明依据。
- 原生覆盖：按 `guide_doc/ut_coverage.md` 采集并审阅本 DUT 的行覆盖，逐项归因零计数行；不默认要求所有指标 100%，不删 bin/降 goal/扩大排除取得绿色。最终报告原生分母、真实缺口与无法采集的分母边界。
- 本次范围仅计算 `LqPAddrModule` 单 DUT；其他 LSQ 子块（cam_raw、cam_mask、load_queue_rar 等）不在本次验收范围。

## 退出约定

用户要求为“Build the Toffee unit test environment for DUT LqPAddrModule, run simulation, and verify functional correctness and coverage. Report verified outcomes and limitations.” 本任务按“报告交付并诚实披露未完成范围”执行，不自动等同于整个硬件通过：

- 已实现且真实运行、独立比较通过的场景才可记为 PASS；真实失败保留 FAIL 并归因；未运行或仅依据不足的范围在报告中明确写为未验证/残余，不写成 PASS。
- 若缺少设计 owner 独立规格等关键确认，结论保持部分验证/INCOMPLETE，并列出已做与未做范围；不以工作流结束宣布硬件验收通过。
- 退出前应完成：本 DUT 的 Toffee 环境与用例、可重现运行记录、独立 oracle/自检、原生覆盖审阅与缺口清单、最终汇总报告与残余责任说明。

### 待用户确认项

| 编号 | 待确认事项 | 当前处理与影响 |
|---|---|---|
| O-1 | 是否有设计 owner 批准的独立规格或确认文档（版本、基线、hash 对应关系） | 无则所有要求按 `inferred`/`open` 记录，不能升级为 `confirmed`，最终只能按披露局限的报告交付 |
| O-2 | 现有文档基线（`893e1580b`、`public-e716c7658`、`public-a0c2a26cb`）与当前锁定 RTL 的对应关系 | 未确认前不声称当前 RTL 已获得独立规格批准 |
| O-3 | 用户验收预期是要求全部必验项硬件通过，还是接受按上述用户要求交付并披露未完成范围的报告 | 当前按报告交付执行；若要求硬件通过，需补齐 O-1/O-2 后重新验收 |
| O-4 | 无 reset、无同步读、`waddr>=96` 与同拍同地址多写是否确认属于不适用/出域 | 按生成端口和 `design__cam.md` 暂定不适用/出域；缺少独立确认时保持 `inferred`/`open` |

## 接口、时钟与观察点核对

### 时钟、复位与握手

- 同步时钟：`clock` 是唯一时钟输入；`data_0..data_95` 仅在 `always @(posedge clock)` 中由写使能门控更新（`LqPAddrModule.sv:1194-1675`）。
- 复位：生成端口没有 `reset`（`LqPAddrModule.sv:46-445`），源码 `val data = Reg(Vec(numEntries, gen))` 也无初值（`LoadQueueData.scala:71`）。本 DUT 不承担复位语义，初值未定义。
- 握手：没有 ready/valid 或按端口接受信号；写入接受条件仅为采样上升沿上的 `io_wen_k` 与地址译码。查询端为纯组合输入输出，不需要时钟接受（`design__cam.md` 合法域、未知值与采样）。
- 写延迟链：父块以 `numWDelay=1` 实例化（`LoadQueueRAR.scala:109`），源码 `DelayN(..., numWDelay-1)` / `DelayNWithValid(..., numWDelay-1)` 退化为直通（`LoadQueueData.scala:94-98`）；filelist 的三个叶子模块均仅 `assign io_out = io_in`（`DelayNWithValid_14.sv:7`、`DelayNWithValid_17.sv:7`、`DelayN_159.sv:7`）。
- 与源码注释的冲突：`LoadQueueRAR.scala:123-124` 注释称 “PAddr write needs 2 cycles”，而 `numWDelay=1`、生成 RTL 的 `always @(posedge clock)` 和 `design__cam.md` 均给出 1 个上升沿可见；该注释可能指父块分配流水线，未获设计 owner 确认，保留两侧证据，不按 RTL 消平。

### 导出端口清单（实测，`LqPAddrModule.sv:46-445`）

| 端口 | 方向 | 宽度/数量 | 实际角色与核对 |
|---|---|---|---|
| `clock` | input | 1 | 数据寄存器同步写时钟；无 reset |
| `io_wen_0..2` | input | 3×1 | 3 个写口使能，与 `LoadPipelineWidth` 对应 |
| `io_waddr_0..2` | input | 3×7 | 槽位索引；合法 0..95，96..127 越界 |
| `io_wdata_0..2` | input | 3×16 | 16 位比较键（父块 `genPartialPAddr` 编码，`LoadQueueRAR.scala:54-84,167`） |
| `io_releaseViolationMdata_0..2` | input | 3×16 | 3 个 violation 查询键 |
| `io_releaseViolationMmask_{0,1,2}_0..95` | output | 3×96 | 逐槽位完整 16 位相等比较结果（`LqPAddrModule.sv:2175-2462`） |
| `io_releaseMdata_2` | input | 1×16 | release 查询键；仅 port 2 位于生成端口（`LoadQueueRAR.scala:250`） |
| `io_releaseMmask_2_0..95` | output | 1×96 | 逐槽位完整 16 位相等比较结果（`LqPAddrModule.sv:2079-2174`） |

### 观察点精度三向核对（规格语义 / 源码读写者 / 实际端口）

| id | 字段或行为 | 源码语义 | 源码读写者 | 实际导出端口 | 判断 | 关闭条件与承接 | 对结论的影响 |
|---|---|---|---|---|---|---|---|
| OP-PADDR-KEY | 16 位比较键 | `gen = UInt(PartialPAddrBits.W)`，16 位 | producer `LoadQueueRAR.genPartialPAddr`；consumer 比较逻辑 | `io_wdata_k[15:0]`、`releaseMdata_2[15:0]`、`releaseViolationMdata_k[15:0]` | 位宽一致，已导出 | 无缺口 | hash 算法正确性不属本块 |
| OP-RELEASE-PORT | releaseM 端口集合 | 源 `numCamPort=3` 生成 releaseM 三套逻辑 | 父块只驱动并消费 `takeRight(1)(0)`（`LoadQueueRAR.scala:249-258`） | 仅 `releaseMdata_2` / `releaseMmask_2_*` | 有理由裁剪（父块只用 port 2） | 若上游使用其他 port 需重新盘点 | 不得虚构 releaseM port 0/1 或计为已测 |
| OP-READ-PORTS | `ren`/`raddr`/`rdata` | 源 `numRead=LoadPipelineWidth=3` | 父块 `paddrModule.io := DontCare`，无 rdata 消费者 | 生成端口不存在 | 当前变体消费者不需要 | 若上层开始消费 rdata 需重新盘点 | 不声明同步读/read-enable 已验证 |
| OP-VIOLATIONM | `violationMmask` / `violationCheckLine` | `enableCacheLineCheck=false`，`paddrOffset=0` | 父块不消费 `violationM`；只使用 `releaseViolationM` | 生成端口不存在 | 配置禁用且有理由裁剪 | 若配置改为启用 cache line 检查需重新盘点 | `CAM-SCOPE` 不适用 |
| OP-RESET | `reset` | 源码无 reset；`data` 无初值 | 无 reset 驱动者 | 无 reset 端口 | 无此义务 | 无 | 初值未定义，不得把 Verilator 0 初值当规格 |
| OP-WADDR-DOMAIN | `waddr=96..127` | 7 位译码 128 位，仅 bank 切片 `[95:0]` 参与写入（`LqPAddrModule.sv:615-617,1830-2078`） | 合法索引由父块 freeList 分配保证（`LoadQueueRAR.scala:153-167`） | 越界不匹配任何槽位，无写入 | 出域，不定义正向行为 | 父块保证合法索引；请用户确认 O-4 | 不作为合法激励或正向覆盖 |
| OP-CONFLICT-ASSERT | 同拍同地址多写 | 源码 assert 禁止（`LoadQueueData.scala:127-132`） | 父块分配互异槽位 | 生成 RTL 无 assert（已搜索确认） | 合法域约束仍成立；断言未保留 | 以父块分配互异槽位为合法前态 | 同拍同地址多写为非法输入，不要求定义结果 |

未证明/未纳入本层的行为：父块 `allocated`/`released`/`robIdx` 过滤、查询 `resp.valid` 的寄存与最老指令选择、partial-address hash 编码、cacheline 或字节相交比较（`CAM-SCOPE`/`CAM-BYTES`）、同步读与复位。上述由 `LoadQueueRAR` 或对应变体承接，本 DUT 不声明已验证。

## 结构化设计合同

以下 `requirements` 是后续行为分组、检查点与场景设计的候选功能理解；全部 `basis` 为 `inferred` 或 `open`（当前 `ut_document_mode=derive`，无设计 owner 独立文档）。

```yaml
kind: design
dut: LqPAddrModule
behavior_groups:
  - id: G-WRITE
    behavior: 合法写入按写端口与槽位地址更新指定 16 位键，且只改变目标槽位
    source: LqPAddrModule/design__cam.md#人类可读功能点与用例义务; LqPAddrModule/LoadQueueData.scala:77-125; LqPAddrModule/LqPAddrModule.sv:1194-1675
    responsibility: 本层 LqPAddrModule 负责 96 槽位存储与 3 写口路由；槽位分配与键编码由父块 LoadQueueRAR 负责
    requirements: [CAM-WRITE]
  - id: G-TIMING
    behavior: 新键在采样上升沿后参与组合查询，边沿前保留旧值，无额外流水拍
    source: LqPAddrModule/design__cam.md#合法域、未知值与采样; LqPAddrModule/LoadQueueRAR.scala:109; LqPAddrModule/LqPAddrModule.sv:1194-1675
    responsibility: 本层写可见性；上层采样相位由父块/环境负责
    requirements: [CAM-TIMING]
  - id: G-HOLD
    behavior: 未写入或写口禁用时槽位键保持不变，禁用口变化不污染存储
    source: LqPAddrModule/design__cam.md#人类可读功能点与用例义务 (CAM-HOLD); LqPAddrModule/LqPAddrModule.sv:615-617,1194-1675
    responsibility: 本层写使能门控与存储保持
    requirements: [CAM-HOLD]
  - id: G-MATCH
    behavior: 4 个导出查询口对全部 96 槽位做完整 16 位相等比较，生成逐槽位 mask
    source: LqPAddrModule/design__cam.md#人类可读功能点与用例义务 (CAM-MATCH); LqPAddrModule/LoadQueueData.scala:152-180; LqPAddrModule/LqPAddrModule.sv:2079-2462
    responsibility: 本层只做 16 位完整相等；allocated/released/robIdx 过滤由父块 LoadQueueRAR 承担
    requirements: [CAM-MATCH]
  - id: G-PORTS
    behavior: releaseViolationM 端口 0/1/2 与 releaseM 端口 2 相互独立，各自只用自身查询键
    source: LqPAddrModule/design__cam.md#人类可读功能点与用例义务 (CAM-PORTS); LqPAddrModule/LoadQueueRAR.scala:226-258
    responsibility: 本层查询口独立性；查询有效性由父块负责
    requirements: [CAM-PORTS]
  - id: G-REUSE
    behavior: 槽位覆盖后旧键失效、新键生效，无旧写残留或提前/迟到写
    source: LqPAddrModule/design__cam.md#人类可读功能点与用例义务 (CAM-REUSE); LqPAddrModule/LoadQueueData.scala:110-124
    responsibility: 本层覆盖语义；父块保证写入时机与复用合法性
    requirements: [CAM-REUSE]
  - id: G-INIT
    behavior: 无 reset、槽位初值未定义，验证须先合法写入建立确定状态
    source: LqPAddrModule/LoadQueueData.scala:71; LqPAddrModule/LqPAddrModule.sv:46-445; LqPAddrModule/design__cam.md#合法域、未知值与采样
    responsibility: 本层无复位义务；验证环境负责写前态建立
    requirements: [CAM-INIT]
  - id: G-DOMAIN
    behavior: 合法输入域为 waddr 0..95 且同拍写地址互异；越界与同拍同地址多写出域
    source: LqPAddrModule/LoadQueueRAR.scala:143-167; LqPAddrModule/LoadQueueData.scala:127-132; LqPAddrModule/design__cam.md#合法域、未知值与采样
    responsibility: 本层不定义出域优先级；合法域由父块分配与调用约束保证
    requirements: [CAM-DOMAIN]
requirements:
  - id: CAM-WRITE
    statement: >-
      在合法写条件下，被使能的写口在采样上升沿把 16 位 wdata 写入 waddr 指定的单个槽位，且只改变该槽位；未被使能写口与被寻址之外的槽位保持不变。
    precondition: >-
      存在时钟上升沿；对被使能的端口 k in {0,1,2}，io_waddr_k 在 0..95 内且同拍被使能端口地址互不相同；禁用端口可带任意变化的地址/数据；槽位分配由父块 freeList 保证合法。
    observation: >-
      写入后通过 io_releaseViolationMmask_{0,1,2}_0..95 与 io_releaseMmask_2_0..95 的逐槽位结果和独立 96 槽位软件模型比较；目标槽位及未写槽位均可观察。
    timing: >-
      上升沿 N 采样写输入；边沿前查询仍见旧值，N 之后组合 mask 反映新值；numWDelay=1 且三个 DelayN 叶子为直通，无额外流水拍。
    source: >-
      LqPAddrModule/design__cam.md#人类可读功能点与用例义务 (CAM-WRITE); LqPAddrModule/LoadQueueData.scala:77-125; LqPAddrModule/LqPAddrModule.sv:615-617,1194-1675
    basis: inferred
    next_action: >-
      当前为 derive 模式的候选来源；取得设计 owner 独立接口或微架构文档后复核并升级 basis。动态验证以独立槽位模型为 oracle。
  - id: CAM-TIMING
    statement: >-
      写入的新键恰在采样上升沿 N 之后参与所有组合查询，边沿前查询保留旧键；不得提前、推迟或多出额外拍。
    precondition: >-
      槽位已有旧键或处于未定义初值；在上升沿 N 施加合法使能写；查询键在观测窗口内稳定。
    observation: >-
      驱动稳定后、上升沿前与上升沿后分别采样 io_releaseViolationMmask_{0,1,2}_0..95 与 io_releaseMmask_2_0..95，比较同一查询键写入前后的 mask 变化。
    timing: >-
      always @(posedge clock) 在 N 更新 data_*，组合相等比较在 N 后可见新值；DelayNWithValid_14/17 与 DelayN_159 均为 assign 直通。
    source: >-
      LqPAddrModule/design__cam.md#合法域、未知值与采样; LqPAddrModule/LoadQueueRAR.scala:109,123-124; LqPAddrModule/LoadQueueData.scala:94-98; LqPAddrModule/LqPAddrModule.sv:1194-1675; LqPAddrModule/DelayNWithValid_14.sv:7; LqPAddrModule/DelayN_159.sv:7
    basis: inferred
    next_action: >-
      LoadQueueRAR.scala:123-124 注释称 PAddr write needs 2 cycles，与 numWDelay=1 及生成 RTL 的 1 个上升沿可见存在表述差异；请设计 owner 确认该注释含义（是否指父块分配流水）；确认前保留两侧证据，不消平差异。
  - id: CAM-HOLD
    statement: >-
      当槽位未被任何使能写口寻址时其 16 位键保持不变；被禁用写口上的地址/数据变化不得改写任何槽位或污染查询结果。
    precondition: >-
      槽位已由先前合法写入建立确定值；当拍相应 io_wen_k=0，可同时存在其他合法使能写口。
    observation: >-
      比较禁用写口变化前后相同查询键的完整 96 位 mask；已有键与独立模型逐位一致。
    timing: >-
      每个上升沿保持；写使能门控来自 io_wen_k 与 128 位地址译码，禁用口不产生任何 entryWriteEn。
    source: >-
      LqPAddrModule/design__cam.md#人类可读功能点与用例义务 (CAM-HOLD); LqPAddrModule/LqPAddrModule.sv:615-617,1194-1675
    basis: inferred
    next_action: >-
      取得独立规格后升级；动态验证用禁用口毒化 payload 与空闲保持检查独立模型一致。
  - id: CAM-MATCH
    statement: >-
      每个导出查询口按其 16 位查询键对全部 96 个槽位执行完整 16 位相等比较并输出 96 位逐槽位 mask；不命中、单命中、多槽同键、逐位差异与跨 bank 命中均须精确反映。
    precondition: >-
      查询为纯组合接口，无需握手或 ready/valid；槽位已合法写入确定值；查询键为任意 16 位值。
    observation: >-
      io_releaseViolationMmask_{0,1,2}_0..95 与 io_releaseMmask_2_0..95 逐位输出。
    timing: >-
      纯组合相等比较（assign io_* = query == data_*），输入稳定后输出随组合变化，无额外寄存；与写入同步可见性规则的边沿相位一致。
    source: >-
      LqPAddrModule/design__cam.md#人类可读功能点与用例义务 (CAM-MATCH); LqPAddrModule/LoadQueueData.scala:152-180; LqPAddrModule/LqPAddrModule.sv:2079-2462
    basis: inferred
    next_action: >-
      当前按 16 位完整相等模型生成 expected；设计 owner 若确认其他比较语义再更新。allocated/released/robIdx 过滤不在本块。
  - id: CAM-PORTS
    statement: >-
      实际导出的 4 个查询口（releaseViolationM 端口 0、1、2 与 releaseM 端口 2）互相独立：每个 mask 只由对应端口查询键与槽位内容决定，不串用其他端口数据，也不受裁剪端口影响。
    precondition: >-
      各查询端口同时驱动互异或相同的合法 16 位查询键；releaseM 仅 port 2 存在于本变体。
    observation: >-
      同拍分别采集 4 组输出 mask（releaseViolationMmask_{0,1,2}_* 与 releaseMmask_2_*），与独立模型按端口计算的 expected 比较。
    timing: >-
      各查询口为独立组合路径，无跨口寄存器；同拍比较可发现串扰。
    source: >-
      LqPAddrModule/design__cam.md#人类可读功能点与用例义务 (CAM-PORTS), #业务含义与真实边界; LqPAddrModule/LoadQueueRAR.scala:226-258
    basis: inferred
    next_action: >-
      独立规格确认端口集合后升级；已优化移除的 releaseM ports 0/1 不得计为已测。
  - id: CAM-REUSE
    statement: >-
      已写入槽位可被后续合法写入覆盖，覆盖后旧键失效、新键在可见沿后生效；连续拍覆盖与跨 bank 交错覆盖不得出现旧写覆盖新值、提前生效或迟到生效。
    precondition: >-
      同一槽位在相邻拍或不同槽位同拍接受合法写入；同拍同地址多写不在合法域内。
    observation: >-
      覆盖前后在查询窗口观察逐槽位 mask 及独立模型预计命中集合；分别验证旧键不命中与新键命中结果。
    timing: >-
      每次覆盖按其采样上升沿生效，可见性与 CAM-TIMING 一致；无额外缓存旧值路径。
    source: >-
      LqPAddrModule/design__cam.md#人类可读功能点与用例义务 (CAM-REUSE); LqPAddrModule/LoadQueueData.scala:110-124; LqPAddrModule/LqPAddrModule.sv:1194-1675
    basis: inferred
    next_action: >-
      取得独立规格后升级；动态验证需在序列结束后查询最终键并核对无旧写残留。
  - id: CAM-INIT
    statement: >-
      本 DUT 无 reset 端口，96 个 data_* 寄存器无复位初值；任何从未被合法写入的槽位内容未定义，其查询 mask 不得被当作功能规格或正确性依据。
    precondition: >-
      上电或仿真开始后尚未对目标槽位执行合法写入。
    observation: >-
      无 reset 端口可观察；未写入槽位的查询结果依赖初始状态，禁止用于 expected。
    timing: >-
      仅首次合法写入上升沿后该槽位才获得确定性语义值。
    source: >-
      LqPAddrModule/LoadQueueData.scala:71; LqPAddrModule/LqPAddrModule.sv:46-445,1194-1675; LqPAddrModule/design__cam.md#合法域、未知值与采样
    basis: open
    next_action: >-
      请设计 owner 或用户确认未初始化槽位的读取语义及上电要求；确认前验证只比较已合法写入槽位，并在后续测试先以空拍与全池写入建立确定状态。
  - id: CAM-DOMAIN
    statement: >-
      合法写地址域为 0..95（7 位编码中的 96..127 越界）；同拍同地址多写为非法输入。生成 RTL 对越界地址不译码到任何槽位、对同拍同地址多写不保留源码断言，均不属于正向功能保证范围。
    precondition: >-
      waddr 处于 96..127 或同拍两个以上使能写口使用同一 waddr；合法生产者路径不应产生此类输入。
    observation: >-
      端口层面仅能观察无写入后果或依赖未定义 Mux1H 组合；无独立保证可比较。
    timing: >-
      不定义同步可见性或优先级。
    source: >-
      LqPAddrModule/LoadQueueRAR.scala:143-167; LqPAddrModule/LoadQueueData.scala:127-132; LqPAddrModule/design__cam.md#合法域、未知值与采样
    basis: open
    next_action: >-
      请用户或设计 owner 确认 waddr>=96 与同拍同地址多写的处置（O-4）；确认前作为出域记录，不纳入合法激励或正向覆盖。
checkpoints:
  - id: C-WRITE-SINGLE
    requirement: CAM-WRITE
    stimulus: 合法对单个槽位（含 0、95 与 bank 边界槽位）由任一使能写口写入可区分 16 位键，其余写口禁用。
    observation: 上升沿后经导出查询口观察相关逐槽位 mask，同时核对未目标槽位保持。
    comparison: 与独立 96 槽位模型比较全部逐槽位命中结果，确认仅目标槽位更新。
  - id: C-WRITE-PARALLEL
    requirement: CAM-WRITE
    stimulus: 同拍使用 2 至 3 个写口写同 bank 不同槽位及跨 bank 槽位，地址互异且合法。
    observation: 上升沿后查询所有被写槽位及其未写邻槽。
    comparison: 独立模型逐槽位比较；核对所有端口写入均生效且无串槽。
  - id: C-WRITE-SLOT-SWEEP
    requirement: CAM-WRITE
    stimulus: 逐槽位 0..95 通过不同写口合法写入可区分键。
    observation: 全部槽位写完后按查询键逐一观察 96 位 mask。
    comparison: 独立模型按身份比较每个槽位均能被寻址并正确比较，无漏写或错位。
  - id: C-TIMING-EDGE
    requirement: CAM-TIMING
    stimulus: 准备旧键或确定前态后，在上升沿 N 前驱动新键写入并保持查询键。
    observation: 上升沿前与上升沿后两个采样窗口分别取 mask 快照。
    comparison: 边沿前快照与旧模型一致、边沿后与更新后模型一致，确认无提前或无迟到生效。
  - id: C-HOLD-IDLE
    requirement: CAM-HOLD
    stimulus: 建立可区分键后保持 io_wen=0 空拍，期间查询键遍历命中与不命中。
    observation: 各空拍组合 mask 快照。
    comparison: 与独立模型保持不变逐位比较。
  - id: C-HOLD-DISABLED-POISON
    requirement: CAM-HOLD
    stimulus: 部分写口禁用并在其 waddr/wdata 上驱动变化毒化值，同时可启用其他合法写口。
    observation: 毒化前后全部 mask 快照及被写槽位结果。
    comparison: 独立模型核对禁用口不改变任何槽位，且启用口更新正确。
  - id: C-MATCH-VIOL
    requirement: CAM-MATCH
    stimulus: 全池建立键后，通过 releaseViolationM 三个端口分别施加不命中、单命中、多槽同键、逐位翻转和跨 bank 命中查询。
    observation: io_releaseViolationMmask_{0,1,2}_0..95 完整 96 位快照。
    comparison: 独立模型对每端口计算完整 96 位相等掩码并逐位比较。
  - id: C-MATCH-RELEASE
    requirement: CAM-MATCH
    stimulus: 同 C-MATCH-VIOL 的槽位集合，经 releaseM 端口 2 查询并覆盖命中、不命中与多槽同位。
    observation: io_releaseMmask_2_0..95 完整 96 位快照。
    comparison: 独立模型计算 releaseM port 2 的完整 96 位相等掩码并逐位比较。
  - id: C-PORTS-INDEP
    requirement: CAM-PORTS
    stimulus: 同拍给 4 个导出查询口驱动互不相同且各自含命中与不命中的键。
    observation: 同拍 4 组 mask 快照。
    comparison: 每个端口与独立模型逐位比较；核对任一端口结果不由其他端口查询键决定且无串扰。
  - id: C-REUSE-SAME-SLOT
    requirement: CAM-REUSE
    stimulus: 相邻拍对同一槽位先写旧键再写新键；覆盖完成后分别查询旧键与新键。
    observation: 每次可见沿后的 mask 及覆盖后旧/新键查询快照。
    comparison: 独立模型按拍更新槽位；比较新键命中、旧键不命中且无旧写残留。
  - id: C-REUSE-CROSS-BANK
    requirement: CAM-REUSE
    stimulus: 多拍跨 bank 交错重写不同槽位，并在部分拍并发合法多写。
    observation: 交错序列过程中及结束后的全量 mask。
    comparison: 独立模型按时序更新，核对最终键、无提前或迟到写及未受影响槽位保持。
  - id: C-INIT-PREAMBLE
    requirement: CAM-INIT
    stimulus: 上电后先执行空拍与全池合法写入再进入比较；对未写入槽位不作正向断言。
    observation: 仅对已合法写入槽位比较 mask，记录未写入槽位未定义。
    comparison: 独立模型以 None 表示未写槽位，比较时屏蔽未写槽位；不依赖仿真器初值。
  - id: C-DOMAIN-BOUNDARY
    requirement: CAM-DOMAIN
    stimulus: 合法域检查源于父块 freeList 分配；不将 waddr>=96 或同拍同地址多写作为合法正向刺激。
    observation: 仅在规格与测试域审查中记录出域输入。
    comparison: 与设计 owner 确认前保持 open 或 out-of-domain，不作为 PASS。
```

## 规格复核记录

- 复核范围：核对 `ut_project/results/input_inventory.json`（`document_mode=derive`、`documents` 为空，无独立输入文档，故不做逐行映射）；核对 `LqPAddrModule/design__cam.md`、`LoadQueueRAR.scala`、`LoadQueueData.scala`、`LqPAddrModule.sv` 与 `DelayN*` 叶子作为候选来源。
- 分组-要求-检查点一致性：8 条 requirements（CAM-WRITE/CAM-TIMING/CAM-HOLD/CAM-MATCH/CAM-PORTS/CAM-REUSE/CAM-INIT/CAM-DOMAIN）均被 behavior_groups 覆盖且各有至少一个 checkpoint；13 个 checkpoints 均引用已声明 requirement，stimulus/observation/comparison 完整，无错链或遗漏要求。
- 独立要求拆分：CAM-WRITE 拆分为单槽写、并行多写与全槽遍历检查；CAM-MATCH 拆分为 releaseViolationM 与 releaseM 两组检查；CAM-REUSE 拆分为同槽相邻拍覆盖与跨 bank 交错覆盖；其余要求各有对应检查点。
- 未确认项：因无设计 owner 独立规格且现有文档基线与锁定 RTL 对应关系未确认，全部 requirements 保持 inferred/open；O-1..O-4 待用户/设计 owner 确认。本阶段未修改功能定义或检查点（无实际修正）。
- 依据说明：本 DUT 无 reset、无同步读，releaseM 仅导出 port 2，violationMmask/violationCheckLine 未导出；CAM-SCOPE/CAM-BYTES 属其他变体不适用。
