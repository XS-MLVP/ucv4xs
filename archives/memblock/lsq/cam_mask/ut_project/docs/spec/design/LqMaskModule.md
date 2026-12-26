
# LqMaskModule 设计规格

## 范围与输入来源

本规格针对独立 DUT `LqMaskModule`（RTL top `LqMaskModule`），来源为本次工作区 `LqMaskModule/` 下的真实 RTL 与参考文件。当前输入准备模式为 `derive`：`UTProject(action="inspect")` 返回的 `documents` 为空，未提供设计 owner 批准的独立规格；以下行为依据现有验证侧整理文档、Scala 定义、父块使用位置和实际生成 RTL 建立，保持 `inferred` / `open`，不冒充独立确认依据。

| 来源 | 类型与能提供的内容 | 不能替代什么 | 本轮使用方式 |
|---|---|---|---|
| `ut_project/results/input_inventory.json` 与 `UTProject(action="inspect")` | 输入盘点：DUT/top、RTL 文件哈希、`document_mode=derive`、`documents` 为空 | 独立设计规格 | 确认当前无 owner 批准文档 |
| `LqMaskModule/LoadQueueData.scala` | 设计源码：类定义、参数、数据阵列与写流水、比较表达式、同地址多写断言 | 独立需求合同；不构成 `confirmed` 依据 | 推导候选行为与合法域，保持 `inferred` |
| `LqMaskModule/LoadQueueRAW.scala` | 父块源码/实际 producer-consumer：实例参数、写口与查询口驱动、候选集合消费、合法写地址来源 | 设计 owner 确认 | 明确本层责任与上层承接，保持 `inferred` |
| `LqMaskModule/design__cam.md` | 验证侧整理文档：业务语义、合法域、采样相位、功能点清单 | 文档声明未获 owner 批准，不构成 `confirmed` | 组织行为族与检查点，保持 `inferred` |
| `LqMaskModule/design__README.md`、`verification__plan.md`、`verification__README.md` | 工程索引与历史材料：层次、基线、历史证据边界 | 不提供本 DUT 新运行证据或独立规格 | 仅作背景与责任边界参考 |
| `LqMaskModule/LqMaskModule.sv`、`DelayNWithValid_113.sv`、`DelayNWithValid_62.sv`、`DelayN_8.sv` | 生成 RTL（真实实现）：实际端口、位宽、bank 路由、两拍流水实现 | 不是独立正确性证明；不能据此把要求升为 `confirmed` | 三向核对与实现追溯 |

依据状态说明：`inspect.documents` 为空且无设计 owner 批准独立规格；本轮所有要求保持 `inferred`，`M-INIT` 保持 `open`；不将 RTL、端口形状、验证侧整理文档或本规格自身写成 `confirmed`。

- 生成 RTL：`LqMaskModule/LqMaskModule.sv`（CIRCT firtool-1.162.0-param，1518 行），实际端口为 1 个 `clock`、3 路写口、2 路查询数据与 2×56 位查询结果。
- 生成来源：`LqMaskModule/LoadQueueData.scala:210` 定义 `class LqMaskModule`，继承 `LqRawDataModule`；`LqMaskModule/LoadQueueRAW.scala:105-113` 在 `LoadQueueRAW` 中实例化 `maskModule`。
- 实际参数（`LoadQueueRAW.scala:105-113` 与 DefaultConfig 基线 `LoadQueueRAWSize=56`、`LoadPipelineWidth=3`、`StorePipelineWidth=2`、`LoadQueueNWriteBanks=8`）：`gen=UInt((VLEN/8).W)=16` 位；`numEntries=56`；`numRead=3`（优化后无 read 端口）；`numWrite=3`；`numWBank=8`（每 bank 连续 7 项）；`numWDelay=2`；`numCamPort=2`。
- bank 映射：bank b（0..7）覆盖槽位 `7b..7b+6`，即 bank0=0..6、bank1=7..13、bank2=14..20、bank3=21..27、bank4=28..34、bank5=35..41、bank6=42..48、bank7=49..55；与 `LoadQueueData.scala:79-81` 的 `selectBankMask` 一致。
- 真实辅助子块：`DelayNWithValid_113`、`DelayNWithValid_62`、`DelayN_8`（`filelist.f` 全部登记）；`LqMaskModule.sv:997-1404` 按 8 bank × 3 写口例化 24 组流水（每组各 1 个 `DelayNWithValid_62`、`DelayN_8`、`DelayNWithValid_113`），它们属于 DUT 本体，保留真实实现，不改写也不替换。
- 仅作参考、不属于本 DUT 实例：`LoadQueueRAW.scala`（父块生产者/消费者与合法输入域）、`LoadQueueData.scala`（类定义）、`design__cam.md`、`design__README.md`、`verification__plan.md`、`verification__README.md`。
- 工程入口沿用 `ut_project/` 现有 `workspace.json`、`pytest.ini`、`toffee.toml` 与根 fixture；本次不覆盖已有工程文件。

## 接口与责任边界

| 接口 | 方向/宽度 | 本层职责与约束 |
|---|---|---|
| `clock` | input 1 | 唯一同步时钟；无 reset 端口；所有写流水与 data 寄存器在上升沿更新 |
| `io_wen_0..2` | input 3×1 | 三个写使能；上升沿采样；禁用口不得污染存储 |
| `io_waddr_0..2` | input 3×6 | 槽位地址，合法域 0..55；56..63 为越界非法；实现按 64 位 one-hot 仅路由 bits[55:0] |
| `io_wdata_0..2` | input 3×16 | 字节 mask 值，每 bit 对应一个字节（VLEN/8=16） |
| `io_violationMdata_0..1` | input 2×16 | 两路组合查询 mask；无握手，可随时变化 |
| `io_violationMmask_0_0..55`、`io_violationMmask_1_0..55` | output 2×56 | 每查询口对 56 槽位的 mask 相交命中向量，纯组合输出 |

本层只负责：保存 56 个 16 位字节 mask；按 8 bank × 7 项路由 3 路合法写入；提供 `numWDelay=2` 的同步写入可见延迟；对两个查询口组合计算 `|(violationMdata(i) & data(j))`。

本层不负责（由父块 `LoadQueueRAW` 或外部承接）：allocated/valid 位、datavalid、ROB 年龄与最老选择、redirect/revoke 过滤、写入前的 enqueue 分配、查询数据的寄存与有效域筛选（见 `LoadQueueRAW.scala:137-163, 305-316`）。优化删除的 `ren/raddr/rdata`、`releaseMmask`、`releaseViolationMmask`、`violationCheckLine` 与 reset 不得声明为已实现或已验证。

实际 consumer 使用路径（`LoadQueueRAW.scala:137-163, 305-316`）：写口仅在 `needEnqueue(w) && enq.ready` 时置 `wen(w)`，`waddr(w)=enqIndex` 来自 `freeList` 分配（0..55），`wdata(w)=enq.bits.mask`；查询口每拍以 `RegEnable(storeIn(i).bits.mask, storeIn(i).valid)` 驱动 `violationMdata(i)`（i=0..1），读取 `violationMmask(i)` 后与地址 CAM 结果相与，再由父块按 `allocated/datavalid/robIdx/redirect/willRevoke` 过滤并选最老。父块不使用本模块读口、release 口或 checkLine。

同拍同地址多写：源码 `LoadQueueData.scala:127-132` 以 assert 禁止；生成 RTL 未保留该断言，实现表现为各写口命中时数据按位或合并，不是定义好的优先级，属于非法输入域，不作为功能要求或通过依据。越界写 `waddr=56..63`：`writeAddrDec = 64'h1 << waddr` 仅 bits[55:0] 接入各 bank，所有 bank 写使能均为 0，实现表现为忽略该写；同样属于非法输入域，不提升为功能要求。

合法输入域（来自 `design__cam.md#合法域、未知值与采样` 与 `LoadQueueRAW.scala:133-163`）：每拍允许 0~3 路写；启用写口地址须在 0..55 内且同拍启用地址互不相同；同 bank 不同条目并行写、相邻拍覆盖同一条目均合法；同地址同拍多写为源码明确禁止的非法输入，不作为普通功能场景；禁用写口的 `waddr/wdata` 可由父块置 DontCare 并任意变化；初值未定义，模型以 `None` 表示未合法写入槽位并屏蔽比较，不把 Verilator 初始化值当规格。

采样相位与时钟约定：无握手、无 valid/ready、无背压；按 `design__cam.md#合法域、未知值与采样`，在下降沿后驱动输入，在上升沿前稳定观察组合结果，在上升沿后观察更新后的组合结果。写入通知以第一个采样上升沿为 N：N 后查询仍见旧值，N+1 后新键可见。DUT 无 reset，`data_0..55` 与流水寄存器上电未定义；验证侧启动时先施加若干空闲拍（`wen=0`）清空写流水，再显式写满全部 56 槽位建立已知状态。

## 行为分组与来源映射

| 行为族 | 来源与依据状态 | 本层责任 | 观察点 | 尚未证明 / 上层承接 |
|---|---|---|---|---|
| G-WRITE 合法写入 | `LoadQueueData.scala:71-125`、`LqMaskModule.sv:301-303, 640-921, 997-1404`、`design__cam.md#人类可读功能点与用例义务`（inferred） | 本层 56 槽位与 3 写口 bank 路由 | 生效边沿后两查询口输出 | 设计 owner 未批准；同拍多写非法域依据待确认 |
| G-TIMING 写入可见延迟 | `LoadQueueData.scala:93-118`、`LqMaskModule.sv:640-921, 997-1404`、`DelayNWithValid_113.sv:46-57`、`DelayNWithValid_62.sv:46-57`、`DelayN_8.sv:46-54`、`design__cam.md#合法域、未知值与采样`（inferred） | 本层真实两拍流水 | N / N+1 边沿后组合输出 | 延迟常数与精确边沿定义需设计 owner 确认 |
| G-HOLD 禁用保持 | `design__cam.md#合法域、未知值与采样`、`LoadQueueRAW.scala:137-163`、`LqMaskModule.sv:997-1404`（inferred） | 本层写使能门控 | 毒化 waddr/wdata 后查询输出 | 无独立合同；父块非 enqueue 拍为 DontCare |
| G-MATCH 候选集合 | `LoadQueueData.scala:220-225`、`LqMaskModule.sv:1405-1516`、`LoadQueueRAW.scala:305-316`（inferred） | 本层 2×56 组合比较 | 112 位输出向量 | 父块如何消费候选集合不在本层证明 |
| G-PORTS 端口独立 | `LoadQueueRAW.scala:105-113, 305-316`、`LoadQueueData.scala:46-59`（inferred） | 本层 2 查询口与 3 写口 | 同拍双查询与逐口覆盖 | 优化删除的读写/release 口不算已测 |
| G-BYTES 字节相交 | `LoadQueueData.scala:223`、`design__cam.md#人类可读功能点与用例义务`、`LoadQueueRAW.scala:106, 163`（inferred） | 本层 16 位按位与或 | 单 bit / 字节 / 包含 / 不相交输出 | 独立字节语义合同待确认 |
| G-REUSE 槽位重写 | `design__cam.md#人类可读功能点与用例义务`、`LoadQueueData.scala:93-98, 110-125`（inferred） | 本层写覆盖与可见时间 | 连续拍/交错写后查询 | 旧写覆盖新值的优先级待确认 |
| G-INIT 未初始化槽位 | `design__cam.md#合法域、未知值与采样`、`LqMaskModule.sv:46-171, 922-996`（open） | 本层无 reset 与初值初始化 | 未写槽位查询输出 | 初值语义与是否屏蔽待设计 owner 确认 |

未归入行为族的来源（仅背景/索引/元数据，不含本 DUT 行为要求）：`ut_project/results/input_inventory.json`（输入盘点元数据）、`LqMaskModule/design__README.md`、`LqMaskModule/verification__plan.md`、`LqMaskModule/verification__README.md`（工程索引与历史材料）。上述 8 条要求 `M-WRITE`、`M-TIMING`、`M-HOLD`、`M-MATCH`、`M-PORTS`、`M-BYTES`、`M-REUSE`、`M-INIT` 均已归入 8 个行为族，无未分类行为族，也未使用“其他”兜底。

## 主要风险

1. 两拍写可见性边界：在边沿 N 过早看到新值，或在 N+1 后仍保留旧值。
2. 8 bank × 7 项的 56 非 2 幂寻址：bank 边界与槽位 0/6/7/13/14/48/49/55 路由错误，或越界地址被误接受。
3. 三写口并行：同 bank 多写、跨 bank 多写、每口均需覆盖全部槽位；禁用口毒化不得改写存储。
4. 两查询口独立性：同拍不同 mask 时输出串用，或只比较单口。
5. 16 位 mask 相交语义：零查询、零存储、不相交、部分相交、完全包含、每个字节位与高/低字节。
6. 连续拍覆盖同一槽位：旧写晚到覆盖新值，或新键提前生效。
7. 未初始化槽位：把仿真器恰好为 0 当作规格，导致假 PASS。
8. 无 reset 与流水初值：未清空流水或未写满全池就比较，结果依赖仿真器初值。
9. 非法域混淆：把越界地址被忽略或同地址多写按位或结果当成功能合同，掩盖合法域边界。

## 观察点精度与三向核对

按 `requirements-boundary` 与 `observation-precision` 方法，对语义来源（`design__cam.md` 与 `LoadQueueData.scala` 定义）、源码读写者（`LoadQueueRAW.scala:137-163, 305-316` 的 producer/consumer；`LqMaskModule.sv:301-303, 640-921, 1405-1516` 的写者/读者）与实际导出端口（`LqMaskModule.sv:46-171`）做三向核对：

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| O-DATA | 56 槽位存储值 `data_0..55` | 56×16 bit 寄存器 | 无直接读口；经 2×56 组合输出以 16 次单 bit 查询还原每位 | 父块读取 2×56 候选向量；本层正确性需要完整 16 位值 | 可观察（单 bit 掩码查询可逐位还原全部 56×16） | 无需关闭；未写槽位按 M-INIT 屏蔽 | 本层/验证侧 | 写入、重写、保持可全量比较 |
| O-QMASK | `io_violationMdata_0..1` | 2×16 输入 | 直接驱动 | 父块由寄存的 store mask 驱动，任意 16 位 | 可驱动，无握手 | 无 | 本层 | 可独立测试两查询口 |
| O-RESULT | `io_violationMmask_0_0..55/1_0..55` | 2×56 输出 | 直接观察 | 父块与地址 CAM 结果相与后做 valid/年龄过滤 | 可观察且完整，本层语义为候选集合 | 无 | 本层 | 候选集合逐位比较 |
| O-READ | `ren/raddr/rdata` | Scala 声明，生成 RTL 无端口 | 无 | 实际父块 `LoadQueueRAW` 未使用 | 按实际消费者不需要；不声明同步读已验证 | 若父块或其他消费者改用读口需重新评估 | 上层 LoadQueueRAW | 不影响写入经查询验证 |
| O-RELEASE | `releaseMmask/releaseViolationMmask/violationCheckLine` | Scala 声明，生成 RTL 无端口 | 无 | 实际父块未使用 | 按实际消费者不需要；不在本轮范围 | 其他消费者需要时另立合同 | 上层 | 不纳入覆盖或通过声明 |
| O-RESET | reset | 无端口、无复位逻辑 | 无 | 父块用独立 allocated 位过滤未分配槽位 | 不可观察/不可验证；M-INIT 保持 open | 设计 owner 确认上电初值与父块过滤假设 | 设计 owner/上层 | 未写槽位不计入通过 |
| O-INIT | 已写 0 与从未写 0 的区分 | 无 per-slot valid/init 位 | 输出均为 0 时不可区分 | 父块用独立 allocated 位过滤 | 本层不可观察；验证侧以 None 屏蔽并用非零初值加覆盖写测试 | 若需本层区分须独立合同或新增状态 | 上层 LoadQueueRAW | 不能仅凭全 0 输出判断初始化正确 |
| O-RANGE | waddr 56..63 | 6 位输入，64 位 one-hot 仅 [55:0] 接入 bank | 间接（无写效果） | 父块 freeList 只产生 0..55 | 越界为非法域；实现观察为忽略写入，不提升为要求 | 合法域来源为 freeList 分配；如需定义非法行为需 owner | 上层/设计 owner | 负向探针不替代合法域功能验证 |
| O-CONFLICT | 同拍同地址多写 | 3 写口 | 间接 | 源码 assert 禁止；父块 freeList 分配互异槽位 | 非法域；生成 RTL 无断言且实现为按位或合并，非定义优先级 | 若需冲突语义须 owner 明确；不用于合法场景 | 上层/设计 owner | 不作为普通功能场景或 PASS 依据 |

源码写者/读者与端口清单位置：`LoadQueueData.scala:71`（data 寄存器）、`:110-125`（entry 写入）、`:127-132`（同地址多写断言）；`LqMaskModule.sv:46-171`（实际端口）、`:301-303`（64 位地址 one-hot）、`:640-921`（`data_0..55` 更新）、`:997-1404`（24 组辅助流水实例）、`:1405-1516`（2×56 组合查询输出）；`LoadQueueRAW.scala:105-113`（参数）、`:137-163`（写口驱动）、`:305-316`（查询口驱动与候选集合消费）。

## 覆盖目标与退出约定

- 覆盖目标：全部 56 槽位经 3 个写口逐一合法写入并按真实查询验证；单写、同 bank 多写、跨 bank 多写；写可见延迟 N/N+1；禁用保持与毒化；两查询口独立及 56 位完整候选集合；字节相交全部分类；同槽位连续/交错重写；合法随机写入后全池最终键查询；原生 line/branch/toggle 计数逐零点审阅，缺口按 `guide_doc/ut_coverage.md` 分类，不靠删 bin、降低 goal 或扩大排除取得绿色。
- 退出约定：本任务要求以完整配置范围交付验证报告，但“报告交付”不等于“硬件功能通过”。只有所有 active 场景在真实原生 DUT 上执行、独立 oracle 比较与完成义务满足、必验覆盖缺口关闭或按合同明确处置、无未归因真实 FAIL 时，才可声明 LqMaskModule 硬件功能通过；否则报告必须如实列出未测/未证明范围、真实 FAIL 与残余，不得宣称整体通过。
- 未确认关键条件：设计 owner 对 `M-WRITE`、`M-TIMING`、`M-HOLD`、`M-MATCH`、`M-PORTS`、`M-BYTES`、`M-REUSE` 的独立确认与 `M-INIT` 初值语义均为待确认项；取得独立资料前保持 `inferred`/`open`。

```yaml
kind: design
dut: LqMaskModule
behavior_groups:
  - id: G-WRITE
    behavior: 合法写入只更新 waddr 指定槽位为 wdata，其他槽位保持不变，三个写口均可寻址 0..55 全部 56 个槽位（8 bank × 7 项路由）
    source: LqMaskModule/LoadQueueData.scala#71-125, LqMaskModule/LqMaskModule.sv#301-303, LqMaskModule/LqMaskModule.sv#640-921, LqMaskModule/design__cam.md#人类可读功能点与用例义务
    responsibility: 本层 LqMaskModule 存储与 3 写口 bank 路由；enqueue 分配、写使能与同拍地址互异由父块 LoadQueueRAW/freeList 负责
    requirements: [M-WRITE]
  - id: G-TIMING
    behavior: 在上升沿 N 采样的合法写，N 后查询仍见旧值，N+1 后新值参与组合查询；查询本身无额外寄存器
    source: LqMaskModule/LoadQueueData.scala#93-118, LqMaskModule/LqMaskModule.sv#640-921, LqMaskModule/LqMaskModule.sv#997-1404, LqMaskModule/design__cam.md#合法域、未知值与采样
    responsibility: 本层 8 bank × 3 写口的 DelayNWithValid_62、DelayN_8、DelayNWithValid_113 真实流水与 data 寄存器；测试侧相位按下降沿驱动、上升沿前后观察
    requirements: [M-TIMING]
  - id: G-HOLD
    behavior: 禁用写口不改变任何槽位，禁用期间 waddr/wdata 变化不污染存储，已有在途写仍按自身可见时间完成
    source: LqMaskModule/design__cam.md#合法域、未知值与采样, LqMaskModule/LoadQueueRAW.scala#137-163
    responsibility: 本层 wen 门控与 bank 写使能；父块在非 enqueue 拍对 waddr/wdata 置 DontCare 属合法驱动
    requirements: [M-HOLD]
  - id: G-MATCH
    behavior: 查询口 i 对槽位 j 输出 16 位按位与后归约或的命中位，组成完整 56 位候选集合，无最老选择或 valid 过滤
    source: LqMaskModule/LoadQueueData.scala#220-225, LqMaskModule/LqMaskModule.sv#1405-1516, LqMaskModule/LoadQueueRAW.scala#305-316
    responsibility: 本层 2×56 组合比较；父块负责与地址 CAM 结果相与及 allocated/年龄/redirect 过滤与选择
    requirements: [M-MATCH]
  - id: G-PORTS
    behavior: 两个查询口相互独立，同拍可携带不同查询数据并各自输出完整结果；三个写口各自可寻址全部槽位
    source: LqMaskModule/LoadQueueRAW.scala#105-113, LqMaskModule/LoadQueueRAW.scala#305-316, LqMaskModule/LoadQueueData.scala#46-59
    responsibility: 本层保留的 2 查询口与 3 写口；优化删除的 ren/raddr/rdata、release*、violationCheckLine 和 reset 不属于本层已验证范围
    requirements: [M-PORTS]
  - id: G-BYTES
    behavior: 16 位字节 mask 相交语义：零查询、零存储、无交集不命中；存在任一位交集命中；每个字节位与高/低字节等价
    source: LqMaskModule/LoadQueueData.scala#223, LqMaskModule/design__cam.md#人类可读功能点与用例义务, LqMaskModule/LoadQueueRAW.scala#106, LqMaskModule/LoadQueueRAW.scala#163
    responsibility: 本层 16 位按位与或语义；父块提供 VLEN/8=16 位字节掩码，不要求本层解释字节地址对齐
    requirements: [M-BYTES]
  - id: G-REUSE
    behavior: 同槽位连续拍或跨 bank 交错重写后旧键失效、新键按各自可见时间生效，无提前、迟到或旧写覆盖新值
    source: LqMaskModule/design__cam.md#人类可读功能点与用例义务, LqMaskModule/LoadQueueData.scala#110-125, LqMaskModule/LoadQueueData.scala#93-98
    responsibility: 本层写覆盖与流水排队；相邻拍同槽位覆盖和同拍不同槽位并行写合法
    requirements: [M-REUSE]
  - id: G-INIT
    behavior: 未合法写入槽位的上电初值与可观察行为未确定，验证侧以 None 屏蔽比较
    source: LqMaskModule/design__cam.md#合法域、未知值与采样, LqMaskModule/LqMaskModule.sv#46-171, LqMaskModule/LqMaskModule.sv#922-996
    responsibility: 本层无 reset 端口与初始化逻辑；不把仿真器零初值当规格
    requirements: [M-INIT]
requirements:
  - id: M-WRITE
    statement: 每次合法写只把 waddr 指定槽位更新为 wdata，其他槽位保持不变；三个写口均可更新 0..55 任意槽位，8 bank 路由为 bank b 覆盖 7b..7b+6
    precondition: 写使能有效；waddr 在 0..55 内；同拍启用写口地址互不相同；同拍不同 bank 或同 bank 不同槽位并行写、相邻拍覆盖同槽位均合法；写前状态已知或按 M-INIT 屏蔽
    observation: 写入按 M-TIMING 生效后，经两个查询口以单 bit 或全 1 掩码读取 2×56 位输出，必要时用 16 次单 bit 查询还原每槽位 16 位值
    timing: 写输入在上升沿 N 被采样，N 后仍见旧值，N+1 后新值参与组合查询；查询输出随 data 与 violationMdata 组合更新
    source: LqMaskModule/LoadQueueData.scala#71-125, LqMaskModule/LqMaskModule.sv#301-303, LqMaskModule/LqMaskModule.sv#640-921, LqMaskModule/design__cam.md#合法域、未知值与采样
    basis: inferred
    next_action: 在真实 DUT 上用定向与合法随机写覆盖 3 写口×56 槽位及 bank 边界，以独立槽位模型逐位比较；向设计 owner 确认 bank 路由、写优先级和同拍同地址多写的非法域依据
  - id: M-TIMING
    statement: 在上升沿 N 采样的合法写于 N 后仍不可见，于 N+1 后新键参与组合查询；查询本身无额外流水、握手或时钟接受
    precondition: 无 reset；按下降沿驱动、上升沿采样相位施加合法写；写前槽位为已知值或按 M-INIT 屏蔽
    observation: 在 N 前后与 N+1 前后的 2×56 组合输出，以及写入后查询的稳定值；对比相邻两个上升沿后的输出
    timing: numWDelay=2；第一个上升沿 N 采样写地址/数据与 bank 使能，N+1 上升沿更新 data_0..55；查询为纯组合
    source: LqMaskModule/LoadQueueData.scala#93-118, LqMaskModule/LqMaskModule.sv#640-921, LqMaskModule/DelayNWithValid_113.sv#46-57, LqMaskModule/DelayNWithValid_62.sv#46-57, LqMaskModule/DelayN_8.sv#46-54, LqMaskModule/design__cam.md#合法域、未知值与采样
    basis: inferred
    next_action: 在 N 与 N+1 边沿后成对采样比较，排除提前与迟到；向设计 owner 确认两拍可见性的精确边沿定义和查询组合时序
  - id: M-HOLD
    statement: 写使能无效时槽位保持原值；禁用口 waddr/wdata 变化不污染存储；在途写仍按原可见时间完成
    precondition: 写口禁用且其 waddr/wdata 可在端口合法域内任意变化（父块可为 DontCare）；含空闲保持与存在在途写的拍
    observation: 禁用拍及后续上升沿后的 2×56 查询输出；对已有槽位和毒化目标槽位逐位比较
    timing: 每个上升沿后保持；禁用拍不产生新的 data 写入，之前已采样写仍在 N+1 生效
    source: LqMaskModule/design__cam.md#合法域、未知值与采样, LqMaskModule/LoadQueueRAW.scala#137-163, LqMaskModule/LqMaskModule.sv#997-1404
    basis: inferred
    next_action: 构造禁用口毒化与在途写并存场景并比较；向设计 owner 确认禁用口保持和毒化免疫的独立要求
  - id: M-MATCH
    statement: 对查询口 i 与槽位 j，输出为 OR_b(violationMdata(i)[b] & data(j)[b])，返回完整 56 位候选集合；不在本层做 valid 过滤或最老选择
    precondition: 槽位已合法写入或按 M-INIT 屏蔽；查询数据为任意 16 位；两个查询口可同拍给不同值
    observation: io_violationMmask_0_0..55 与 io_violationMmask_1_0..55 全部 112 位组合输出
    timing: 纯组合输出，无握手与时钟接受；随 data 与 violationMdata 变化立即更新
    source: LqMaskModule/LoadQueueData.scala#220-225, LqMaskModule/LqMaskModule.sv#1405-1516, LqMaskModule/LoadQueueRAW.scala#305-316
    basis: inferred
    next_action: 全池初始化后以零/单/多命中与不同 bank 掩码逐位比较完整候选集合；向设计 owner 确认候选集合语义及父块消费约束
  - id: M-PORTS
    statement: 两个查询口相互独立且各自输出完整候选集合；三个写口各自可寻址全部 56 槽位；优化删除端口不在本层声明范围内
    precondition: 同拍两查询口可给不同数据；写口合法域满足 M-WRITE；不驱动已删除端口
    observation: 同拍两查询口输出分别逐位比较；逐写口逐槽位验证；不把删除的 ren/raddr/rdata/release*/reset 计为已测
    timing: 查询组合；写入遵循 M-TIMING
    source: LqMaskModule/LoadQueueRAW.scala#105-113, LqMaskModule/LoadQueueRAW.scala#305-316, LqMaskModule/LoadQueueData.scala#46-59
    basis: inferred
    next_action: 同拍双查询给不同 mask 并包含正反例，逐口逐写口覆盖；向设计 owner 确认实际保留端口范围与删除端口的责任归属
  - id: M-BYTES
    statement: 查询 mask 为 0、存储 mask 为 0 或两者无位交集时不命中；存在任一位交集时命中；bit b 对应字节掩码第 b 位
    precondition: 槽位值已合法写入；查询 mask 为任意 16 位；覆盖零、不相交、部分相交、完全包含及高/低字节位
    observation: 每个槽位的命中位；同拍多槽位并行结果
    timing: 组合
    source: LqMaskModule/LoadQueueData.scala#223, LqMaskModule/design__cam.md#人类可读功能点与用例义务, LqMaskModule/LoadQueueRAW.scala#106, LqMaskModule/LoadQueueRAW.scala#163
    basis: inferred
    next_action: 以单 bit 和字节级正反例逐位比较并覆盖多槽并行；向设计 owner 确认字节位映射和高/低字节语义的独立合同
  - id: M-REUSE
    statement: 同槽位连续拍或跨 bank 交错重写后旧键失效、新键按各自可见时间生效；无提前、迟到或旧写覆盖新值
    precondition: 合法写入域，含相邻拍覆盖同一槽位、跨 bank 交错写、同拍多口写不同槽位
    observation: 每个写入边沿 N/N+1 后通过两查询口观察所有相关槽位；与按可见时间排队的独立模型逐位比较
    timing: 每笔写按各自 N/N+1 可见时间排队；N+1 后旧键被新键替换
    source: LqMaskModule/design__cam.md#人类可读功能点与用例义务, LqMaskModule/LoadQueueData.scala#110-125, LqMaskModule/LoadQueueData.scala#93-98
    basis: inferred
    next_action: 同槽位连续拍重写与跨 bank 交错重写定向加随机，比较每拍查询结果；向设计 owner 确认连续拍同槽位重写的最终值与边沿行为
  - id: M-INIT
    statement: 未合法写入槽位的上电初值与可观察行为尚未确定；无 reset 端口与初始化逻辑
    precondition: 槽位从未被合法写入；或刚上电且未施加空闲拍清空流水
    observation: 未写槽位的查询输出；已写 0 与从未写 0 在输出上不可区分
    timing: 无 reset 端口，初值由仿真或实现决定；验证侧以 None 屏蔽并用空闲拍清空写流水
    source: LqMaskModule/design__cam.md#合法域、未知值与采样, LqMaskModule/LqMaskModule.sv#46-171, LqMaskModule/LqMaskModule.sv#922-996
    basis: open
    next_action: 向设计 owner 确认未初始化槽位是否可能被父块查询命中及验证侧屏蔽规则；取得独立依据前保持 open 且不计入通过
checkpoints:
  - id: C-WRITE
    requirement: M-WRITE
    stimulus: 合法单写、同 bank 多写、跨 bank 多写、同拍多口写不同槽位，遍历全部 56 槽位与 3 个写口及 bank 边界 0/6/7/13/14/48/49/55；写前槽位已合法初始化
    observation: 下降沿后驱动、上升沿采样写，在 N+1 上升沿后稳定窗口以全 1 与 16 次单 bit mask 查询两个查询口的 112 位输出
    comparison: 与独立 56×16 槽位模型逐槽位逐位比较，确认仅 waddr 指定槽位变为 wdata、其他槽位不变；完成义务为全部目标槽位与全部 3 写口均已比较、写后施加空闲拍清空流水且无未偿还写；写入类 checked 必须等待其对应数据通过实际查询验证，未验证即被后续事务覆盖的旧写不计完成命中
  - id: C-TIMING
    requirement: M-TIMING
    stimulus: 已知状态下在上升沿 N 写入唯一可区分键，并在 N 前、N 后、N+1 前、N+1 后查询，含连续拍写入与查询并发
    observation: 上升沿 N 前/后与 N+1 前/后的 2×56 组合输出快照（输入在下降沿后驱动并保持稳定）
    comparison: 与独立两拍可见性模型比较，N 后仍旧、N+1 后新键可见，不允许提前或迟到；完成义务为成对比较 N/N+1 四个观察点且无未观察边沿
  - id: C-HOLD
    requirement: M-HOLD
    stimulus: 写使能禁用时改变 waddr/wdata 为毒化值（含边界地址与全 1 数据），覆盖空闲拍与有在途写拍
    observation: 禁用拍及之后上升沿后的两查询口 112 位输出
    comparison: 与保持模型比较，确认已有键不变且毒化目标槽位无污染、在途写按原 N+1 时间完成；完成义务为禁用拍与在途写共存场景逐拍比较且结束后槽位状态与模型一致
  - id: C-MATCH
    requirement: M-MATCH
    stimulus: 全池初始化后以不同查询 mask 查询，含不命中、单命中、多槽同键、不同 bank 同时命中、最高/最低数据位
    observation: 下降沿后驱动 violationMdata，上升沿前稳定窗口读取两查询口完整 112 位输出
    comparison: 与独立集合模型逐位比较完整 56 位候选集合（OR_b(mask[b]&data[j][b])），确认无 valid 过滤或最老选择；完成义务为全部 56 槽位均参与至少一次命中与不命中比较
  - id: C-PORTS
    requirement: M-PORTS
    stimulus: 同拍两查询口给不同 mask 并同时含正反例；逐写口覆盖；不驱动已删除端口
    observation: 同拍两查询口各自 56 位输出（112 位全通道采样）
    comparison: 与各口独立模型比较，确认无串用且逐口完整；完成义务为两口在同一拍均被比较且每写口均覆盖全部槽位
  - id: C-BYTES
    requirement: M-BYTES
    stimulus: 零查询、零存储、不相交、部分相交、完全包含、每个字节位与高/低字节及多槽并行
    observation: 每槽位命中位（单 bit 查询与全 1 查询对照）
    comparison: 与独立按位与或语义模型逐位比较；完成义务为 16 个字节位均至少各做一次命中与不命中比较，且零/包含/部分相交分类均已观察
  - id: C-REUSE
    requirement: M-REUSE
    stimulus: 同槽位连续拍重写、跨 bank 交错重写、旧/新键同时查询
    observation: 每个写入上升沿 N 后与 N+1 后的查询输出
    comparison: 与带可见时间排队的独立模型逐拍比较，检查无提前、迟到或旧写覆盖新值；完成义务为重写序列结束时模型与 DUT 全池状态一致且所有写入均已生效
  - id: C-INIT
    requirement: M-INIT
    stimulus: 待设计 owner 确认后定义未写槽位查询场景；当前仅记录无 reset 与初值未定义
    observation: 未写槽位查询输出，当前不作通过依据（以 None 屏蔽）
    comparison: 待确认初值与屏蔽规则，当前保持 open，不计入通过范围；完成义务为取得独立依据后补齐定向比较
```

## 可观察性与剩余范围

查询结果可从实际 112 位输出端口完整观察；写入通过两查询口间接验证，不读取 DUT 内部 data 阵列或 DelayN 寄存器作为 oracle。16 位槽位值可由 16 次单 bit 查询完整还原，但“已写 0”与“从未写 0”无状态位不可区分，依赖父块 allocated 过滤，M-INIT 保持 open。未确认项 M-INIT 保持 open，不计入通过范围；取得独立资料前，其余要求的 `inferred` 状态不改为 `confirmed`。父块 `LoadQueueRAW` 的 allocated/年龄过滤、与地址 CAM 相与及 rollback 选择不在本 DUT 证明范围。非法域（同拍同地址多写、越界 waddr）不作为普通功能场景或通过依据。

## 规格复核记录（3.4.2）

- 核对范围：`LqMaskModule/LoadQueueData.scala`（IO 46-59、data/write 71-125、同地址多写断言 127-132、LqMaskModule 210-229）、`LoadQueueRAW.scala`（实例参数 105-113、写口驱动 137-163、查询消费 305-316）、`LqMaskModule.sv`（端口 46-171、地址 one-hot 301-303、data 更新 640-921、24 组流水 997-1404、组合查询 1405-1516）、`DelayNWithValid_113.sv`/`DelayNWithValid_62.sv`/`DelayN_8.sv`、`design__cam.md`；对照 8 个 behavior_groups、8 条 requirements 与 8 个 checkpoints 逐条核对含义与引用。
- 核对结论：写路由（bank b = 7b..7b+6）、两拍可见性（N 后仍旧、N+1 后更新）、禁用保持、组合查询 `|(mask & data)`、双查询独立、16 位字节相交、重写覆盖、无 reset/初值未定义均与来源一致；`design__cam.md:40` 的 CAM-SCOPE 仅适用于 cam_raw，不适用于本 DUT；`LoadQueueData.scala` 中 ren/raddr/rdata/release*/violationCheckLine 在生成 RTL 中无端口且实际父块未使用，保持范围外；生成 RTL 中无 assert，同地址多写与越界写保持非法域。
- 实际修正：补充“未归入行为族的来源”说明；细化 8 个 checkpoints 的合法刺激、观察相位/字段、独立比较与完成义务（含写入类须经实际查询验证、旧写被覆盖不产生完成命中）。
- 待确认项：设计 owner 对 M-WRITE/M-TIMING/M-HOLD/M-MATCH/M-PORTS/M-BYTES/M-REUSE 的独立确认与 M-INIT 初值/屏蔽语义仍待确认；derive 模式无独立输入文档，未生成逐行映射（3.4.1 按无输入文档跳过），保持 inferred/open。
