
# ForwardModule 设计规格

## 1. 本次 DUT、参数与版本

本文件是 ForwardModule 本次 Toffee UT 的入口设计规格与范围约定，供后续 DUT 功能理解、行为分组、场景细化、环境实现与覆盖复核继续维护。本阶段只完成输入盘点、责任边界、主要风险、覆盖目标与退出约定，不提前编写全量用例，也不声称任何场景已验证。

| 项目 | 本次值 | 依据与状态 |
|---|---|---|
| DUT / 真实 top | `ForwardModule` | `UTProject(action="inspect")` 与 `ForwardModule/ForwardModule.sv` 的 module 声明；inferred |
| 工程与入口 | `ut_project`；`workspace.json` 的 `duts.ForwardModule`；environment `env/__init__.py`；tests `tests`；fixture 根 `conftest.py` | `ut_project/workspace.json` 与 `ut_project/results/input_inventory.json`；inferred |
| 资料模式 | `document_mode=derive`；`inspect` 返回 `documents={}`，无登记独立输入文档 | `ut_project/results/input_inventory.json` 与 `.ucagent/toffee_ut_sources/`；inferred |
| RTL 输入 | `ForwardModule/ForwardModule.sv` (sha256 `4dc7ad7b14a9e924ac925cb478c7723cf0ea62a13712fe5d24e66fb1584c9583`)、`ForwardModule/NewStoreQueue.scala` (sha256 `4a073d45faa202ca8a608c85de8555b679c6308535c093899322ecdb1cbbdf4d`)、`ForwardModule/filelist.f` | `ut_project/results/input_inventory.json`；inferred |
| 生成器/版本 | 单文件生成 RTL，头部标注 CIRCT firtool-1.162.0-param；验证侧说明引用旧基线 `893e1580b`，其他说明引用 `public-a0c2a26cb`/`public-e716c7658` 等 | `ForwardModule/ForwardModule.sv` 第 1 行、`ForwardModule/design__forward-module.md`、`ForwardModule/design__README.md`；inferred，基线身份需用户确认 |
| 关键参数 | 物理 SQ 槽 `StoreQueuePhysicalSize=64`；load 查询 lane `LoadPipelineWidth=3`；UnalignQueue 页输入 `SQUnalignQueueSize=2`；vaddr 50 位、paddr 48 位、paddrHigh 36 位、data 128 位、byteMask/forwardMask 16 位 | 端口位宽与 `ForwardModule/design__forward-module.md`；inferred |
| 端口规模 | 共 825 端口：`clock` 1 + 695 输入 + 129 输出；每 lane 43 输出（valid 1 + forwardMask 16 + forwardData 16×8 + forwardInvalid 1 + matchInvalid 1 + addrInvalid 4 + dataInvalid 4） | 逐行解析 `ForwardModule/ForwardModule.sv#46-872` 端口声明；inferred |
| 接口边界 | 当前 top 没有 `reset`、`ready`、`s1Resp`、perf 输出、allocated/committed/ROB 字段；SV 全文检索 `reset|ready` 无匹配，仅 `clock` 单时钟输入 | `ForwardModule/ForwardModule.sv#46-872`、全文检索与 `ForwardModule/design__forward-module.md`；inferred |

**来源状态说明**：本次 `document_mode=derive` 且 `UTProject(action="inspect")` 返回的 `documents` 为空。`ForwardModule/` 下提供的 `design__forward-module.md`、`design__README.md`、`verification__plan.md`、`verification__README.md` 是启动时提供、内容未变化的工作区文件，但其中 `design__README.md` 自述为“验证侧整理，未声明设计 owner 批准”，且多个文档引用不同基线。因此本规格把来自这些文档、RTL 和端口观察的行为统一标为 `inferred`，把尚未确定的外部条件标为 `open`，不写 `confirmed`，不把 RTL 或本轮自写文档当作独立正确性证明。后续若用户提供设计负责人批准的独立规格或编码来源，再据实升级为 `confirmed`。

**本轮三向核对补充（RTL 端口 / Scala 读写者 / 现有说明）**：对 `ForwardModule/ForwardModule.sv#46-872` 逐项解析端口声明，对 `ForwardModule/NewStoreQueue.scala#256-722` 核对 `ForwardModule` 类及 `#1640-1664` 的实例连接。核对结论：端口方向、位宽与下表一致；`clock` 是唯一时钟输入且无 reset/ready；`dataEntriesIn` 的 `paddrHigh` 为 36 位，物理地址低 12 位在源码中由 `vaddr[11:0]` 直接拼接（`NewStoreQueue.scala#118`），因此不存在可单独驱动的 paddr 低位端口；`deqPtr` 来自 `deqPtrExt.head`，`physicalQueueUpper` 来自 `RegNext(deqPtrExtNext.head + StoreQueuePhysicalSize.U)`（`NewStoreQueue.scala#1649,1653-1654`），带一拍寄存滞后，参考必须使用公开边界而非私自按 `deqPtr+64` 重算。`s1Resp` 在源码中被赋 `valid := false.B; bits := DontCare`（`#668-671`）且未导出为 SV 端口；`perfMdp*` 仅在源码计算（`#688-701`）且未导出；`allValidVec`（`#351-352`）声明后在 ForwardModule 内未被读取。上述均不属于本 top 的观察义务。

### 1.1 端口清单与上下游读写者（inferred）

| 端口组 | 方向与位宽 | 生产者/消费者（Scala 位置） | 本层用途与边界 |
|---|---|---|---|
| `clock` | input 1 | 仿真时钟 | 唯一时钟；无 reset/使能；所有 `RegEnable/RegNext` 在时钟上升沿更新 |
| `io_query_{0..2}_s0Req_*` | input：`valid` 1、`vaddr[49:0]`、`sqIdx_{first_flag,second_flag,value[5:0]}`、`size[2:0]`、`loadWaitBit`、`loadWaitStrict`、`waitSqIdx_{first_flag,second_flag,value[5:0]}` | `forwardModule.io.query <> io.forward`（`NewStoreQueue.scala#1652`）；上游为 LoadQueue 侧查询生产者 | S0 按 valid 单拍捕获；无 ready 反压，同拍 payload 由生产者保持合法 |
| `io_query_{0..2}_s1Req_paddr`、`s1Kill` | input：`paddr[47:0]`、`s1Kill` 1 | 同 `io.forward`；S1 拍属于前一拍同 lane 的 S0 查询 | `s1Req.paddr[47:4]` 与 UQ 页比较；`s1Kill` 在 S1 拍取消该 UID |
| `io_query_{0..2}_s2Resp_*` | output 43/lane：`valid`、`forwardMask[15:0]`（16×1）、`forwardData[15:0][7:0]`、`forwardInvalid`、`matchInvalid`、`addrInvalid_{valid,bits_{first_flag,second_flag,value[5:0]}}`、`dataInvalid_{valid,bits_{first_flag,second_flag,value[5:0]}}` | 同 `io.forward`；消费者为 LoadQueue 侧转发/重放判定 | 仅 `s2Resp.valid` 表示响应有效；完整 SqPtr 身份不可裁剪 |
| `io_dataEntriesIn[0..63]` | input：每槽 `size[2:0]`、`vaddr[49:0]`、`paddrHigh[35:0]`、`byteMask[15:0]`、`data[127:0]`、`cboType[1:0]` | `dataEntries` 寄存器组（`NewStoreQueue.scala#1593`）在 `#1659-1661` 接入 | 物理地址由 `Cat(paddrHigh, vaddr[11:0])` 形成（源码 `#118`）；低 12 位不单独导出 |
| `io_ctrlEntriesIn[0..63]` | input：每槽 `dataValid`、`addrValid`、`cross16Byte`、`isCbo` | `ctrlEntries` 寄存器组（`NewStoreQueue.scala#1594`，带复位初值）在 `#1662-1664` 接入 | 未把 `waitStoreS2/vecInactive/hasException/committed/handleFinish` 等其它 ctrl 字段导出给本模块 |
| `io_unalignEntriesIn[0..1]` | input：`paddr[47:0]`、完整 `sqIdx`（8 位） | `unalignQueue.io.forwardEntries`（`NewStoreQueue.scala#1655-1657`） | 仅用于较老跨页第二页命中判断 |
| `io_unalignValidIn[0..1]` | input 1 each | `unalignQueue.io.forwardValid`（`NewStoreQueue.scala#1658`） | 门控 UQ 页；`valid=0` 时 payload 不得影响重放 |
| `io_ctrlInfo_deqPtr_*` | input：完整 SqPtr（8 位） | `deqPtrExt.head`（`NewStoreQueue.scala#1653`） | S0 年龄域与 S1 身份/S2 精确 MDP 使用；为公开边界，不由本模块重算 |
| `io_ctrlInfo_physicalQueueUpper_*` | input：完整 SqPtr（8 位） | `RegNext(deqPtrExtNext.head + StoreQueuePhysicalSize.U)`（`NewStoreQueue.scala#1649`） | 公开物理上界；带寄存滞后，按各拍实际值使用 |

## 2. 接口与合法输入域（inferred）

- 每个查询 lane 有 S0 请求（`s0Req.valid`、`vaddr`、`sqIdx` 的 first/second/value、`size`、`loadWaitBit`、`loadWaitStrict`、`waitSqIdx` 的 first/second/value）、S1 的 `paddr` 与 `s1Kill`；输出 `s2Resp.valid`、16 位 `forwardMask`、16 字节 `forwardData`、`forwardInvalid`、`matchInvalid` 及 `addrInvalid`/`dataInvalid` 的 valid 与完整 SqPtr。
- 64 个 store 槽各输入 `size`、`vaddr`、`paddrHigh`、`byteMask`、`data`、`cboType`，以及 `dataValid`、`addrValid`、`cross16Byte`、`isCbo`；物理地址低 12 位与 `vaddr` 低 12 位相同，参考不得另造不存在的低位输入。
- 2 个 UnalignQueue 输入各含 `paddr`、完整 SqPtr 与独立 `unalignValidIn`；`ctrlInfo` 提供完整 SqPtr 的 `deqPtr` 与 `physicalQueueUpper`。
- load 的 SQ 身份表示其之前的 store 前缀；较老/年轻关系按完整环形指针（first_flag/second_flag/value）判断，不能按 slot 数值排序，也不能把任意相距半环的指针比较当作合法顺序。
- 普通查询以 `deqPtr` 为锚点的独占年龄域 0..128（端点语义来自 `ForwardModule/design__forward-module.md#2`，当前源码只按完整 SqPtr 比较与 6 位 value 掩码实现，128 满池端点保持 inferred），包含超出 64 项物理窗口的 load 与恰好 128 个老 store 的满池端点；S0 计算 `loadOutOfRange = sqIdx > physicalQueueUpper`，超出时以公开 `physicalQueueUpper` 掩码裁剪候选域，否则使用 load sqIdx 自身掩码。`waitSqIdx` 另覆盖已退休、窗口内和窗口外目标。
- `MemorySize` 0/1/2/3 分别为 1/2/4/8 字节，4~7 按 16 字节语义（编码来源待确认）；store `size` 定义连续范围，`byteMask` 表示相对 store 数据起点的有效字节，`cross16Byte` 表示真实范围跨 16B。当前源码通过外部 `MemorySize.ByteOffset/CalculateSelectMask` 与 `CboType.isCboZero` 使用编码（`NewStoreQueue.scala#121-122,398-400,568-569,214-216`），`MemCommon.scala` 未提供，保持 open。
- 已核对验证侧说明：PSQ 生产者活跃 `byteMask` 由 `size` 生成连续低位 mask；任意 mask 孔洞只作为接口边界压力保留，不混称普通 PSQ 合法流量。
- S1 未被 kill 的正常 load PA 与 VA 页内偏移一致，且 S1 paddr 属于前一拍同 lane 的 S0 请求；不同 lane 允许完全不同的流量和连续有效请求。
- store 输入可按 PSQ 协议逐拍更新；S1 选择时的地址/数据状态与 S2 实时物理 CAM/精确 MDP 状态不可混为同一快照。
- UQ 有效页来自真实跨页第二页地址；完整 SQ 必须在 load 之前；`valid=false` 时任意旧页/flag 不得影响重放。CBO.zero 可提供有效零数据，其他 CBO 子类型必须要求重放。

## 3. 责任边界

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| 查询流水与 kill | 本层 ForwardModule 接受 S0 查询并在 S2 产生逐 UID 响应；kill 取消对应 UID | FWD-PIPE-ORDER, FWD-KILL | S0 上游与 S2 消费者不在本 DUT；首响应精确相位待首轮实测 |
| SQ 年龄域与回绕 | 本层按公开 `deqPtr`/`physicalQueueUpper` 与多 flag 指针判断较老候选域 | FWD-AGE-DOMAIN, FWD-AGE-WRAP | 上游指针生成与出队反馈滞后由 PSQ 负责；本层不私自重算边界 |
| 最年轻选择与多候选 | 本层在虚拟候选中选最年轻较老 store；未就绪不回退；多候选不完整覆盖时要求重放 | FWD-SELECT-YOUNGEST, FWD-SELECT-NODATA, FWD-SELECT-MULTI | 数据补齐由 load replay 承接；本层不拼接多 store |
| 字节范围与旋转 | 本层比较真实字节范围并按 load 起点旋转/截取数据与 mask | FWD-BYTE-RANGE, FWD-BYTE-ROTATE, FWD-SIZE-DOMAIN | `MemorySize` 4~7 与 CboType 编码需外部来源确认 |
| 跨 16B 与跨页 | 本层处理同页 next 16B 段与 UQ 第二页重放原因 | FWD-CROSS-16B, FWD-CROSS-PAGE | 跨页第二页释放后的整核可见性由上层承接，未在本层证明 |
| VA/PA 一致性与别名安全 | 本层输出 `matchInvalid`/`forwardInvalid` 并阻止旧 VA 值被当作安全完成 | FWD-VAPA-CONSISTENCY, FWD-VAPA-ALIAS-SAFETY | 架构后果与父级组合由上层验证；本层需独立安全性质 |
| 等待原因与身份 | 本层输出 `addrInvalid`/`dataInvalid` 及其完整 SQ 身份 | FWD-WAIT-STRICT, FWD-WAIT-PRECISE, FWD-WAIT-IDENTITY | 等待解除后的重发由 load 侧承接 |
| CBO | 本层允许 CBO.zero 零数据转发，其他子类型要求重放 | FWD-CBO-ZERO, FWD-CBO-OTHER | CBO 编码来自未提供的 MemCommon.scala；上层 CBO 流程不在本层 |
| UnalignQueue | 本层仅根据两个 UQ 输入判断较老跨页第二页重放 | FWD-UQ | UQ 分配/释放/取消由上游 UnalignQueue 负责 |
| S1 快照与 S2 live | 本层分别使用 S1 快照与 S2 实时 bank/指针/addrValid | FWD-LIVE-S2 | 真实父级取消/槽复用/retire 域需组合审查 |
| 空闲与并发 | 本层逐 lane 独立、无效查询不产生义务 | FWD-IDLE, FWD-CONCURRENT | 多 lane 公平性与上游流量合法性由生产者合同约束 |
| 初始化与外部条件 | 当前 top 无 reset/ready；上电状态与交付门槛待用户确认 | FWD-INIT-OPEN, FWD-ENCODING-OPEN, FWD-SCOPE-OPEN | 需用户/设计负责人提供约定；不阻塞有依据部分 |

### 3.1 来源归类与未分类项

本节按 requirements-boundary 方法双向核对现有来源与行为族：所有已提供来源均已归类，未使用“其他”类兜底；无法独立确认的条件保留为 inferred/open 并由 G-OPEN 承载。

| 来源/条目 | 归类去向 | 处理与依据 |
|---|---|---|
| `ForwardModule/design__forward-module.md#1-4` | G-PIPE、G-AGE、G-SELECT、G-BYTE、G-CROSS、G-VAPA、G-WAIT、G-CBO、G-UQ、G-LIVE、G-IDLE、G-CONCURRENT | 推导出 23 条 inferred 要求；文档为验证侧整理且不同章节引用不同基线，不构成 confirmed 独立依据 |
| `design__forward-module.md#5` 功能组 | FWD-PIPE→G-PIPE；FWD-AGE→G-AGE；FWD-SELECT→G-SELECT；FWD-BYTE→G-BYTE；FWD-CROSS→G-CROSS；FWD-VA-PA→G-VAPA；FWD-REG-6693→FWD-VAPA-ALIAS-SAFETY；FWD-REG-NEG→FWD-VAPA-CONSISTENCY、FWD-VAPA-ALIAS-SAFETY；FWD-WAIT→G-WAIT；FWD-CBO→G-CBO；FWD-UQ→G-UQ；FWD-LIVE→G-LIVE；FWD-REUSE→由 FWD-KILL（kill 后新 UID 不被污染）、FWD-AGE-DOMAIN（已出队/槽复用旧内容不参与）、FWD-IDLE（invalid 门控）与 FWD-CONCURRENT（有限窗口结清、无泄漏）共同承担；FWD-IDLE→G-IDLE；FWD-CONCURRENT→G-CONCURRENT | 全部功能组均有归属；FWD-REUSE 无独立要求 ID，但复用后旧内容与旧查询状态不泄漏、新数据按年轻关系参与已由上述四条要求覆盖，记录为分布式归属而非新组 |
| `design__forward-module.md#6-9` 历史回归与局部实施证据 | 不作为独立要求来源；仅作为风险/检查点线索 | 历史 FWD-RANGE-001、FWD-SQID-001、88fb444c5 别名场景与本地运行数字来自旧基线/旧 RTL 指纹，不能作为当前 RTL 的 oracle 或已 PASS 证据；已分别纳入 FWD-BYTE-RANGE、FWD-WAIT-IDENTITY、FWD-VAPA-ALIAS-SAFETY 等的 next_action 定向确认 |
| `ForwardModule/design__README.md`、`verification__plan.md`、`verification__README.md` | 仅用于责任层次、项目范围与历史状态背景 | 含其他 DUT 工作索引与旧基线计数，未声明 ForwardModule 当前行为合同，不作为本 DUT 独立要求或通过依据 |
| `ForwardModule/ForwardModule.sv`、`ForwardModule/NewStoreQueue.scala` | 端口、位宽、读写者与相位核对 | 实现与生成 RTL 只用于 inferred 来源和可观察性三向核对，不作为独立正确性证明 |
| 未分类来源/行为 | 无 | 当前提供的来源均已有归属；未确定的外部条件显式保留在 G-OPEN：FWD-INIT-OPEN（无 reset 上电/初始化）、FWD-ENCODING-OPEN（MemorySize 4~7 与 CboType zero 编码）、FWD-SCOPE-OPEN（交付门槛/上层承接/基线身份），均带 next_action。后续新增来源须先归入行为族或登记为待分类项再进入验收 |

## 4. 主要风险

1. **虚实地址别名安全**：VA1 老 store 与 VA2 更年轻 store 映射同一 PA 时，若只核对被 VA 选中的 store 的 PA，旧值可能被当作安全完成；需独立 PA 字节范围模型，不能用 RTL 生成的 VA 重叠 mask 作 oracle。
2. **字节范围与 mask 语义**：仅用 `byteMask` 位图相交会漏掉未对齐/跨段 store 的真实范围；已知历史反例为跨 word 别名与 range mask（FWD-RANGE-001），本任务需重新以当前 RTL 验证。
3. **裁剪后的 SQ 身份**：`deqPtr`/`physicalQueueUpper` 跨代时 `addrInvalid`/`dataInvalid` 的完整 SqPtr flags 可能错误（历史 FWD-SQID-001）；不能收窄到物理窗口内或按 slot 数值排序。
4. **S1 快照与 S2 实时状态混用**：被选 store 的 data/mask/控制来自 S1 快照，物理 CAM 与非 strict 精确 MDP 使用 S2 当前 bank/指针/addrValid；冻结或错接相位会掩盖缺陷。
5. **跨 16B/跨页边界**：页内偏移与页 tag 的比较、UQ 第二页匹配、无效/年轻/错误 SQ 负对照都需区分，不能错误长进位。
6. **无 reset 初始化**：top 无 reset 端口，且生成 SV 只有 `ENABLE_INITIAL_REG_` 下、`RANDOMIZE_REG_INIT` 条件内的寄存器随机初值块（`ForwardModule/ForwardModule.sv#10839-11011`），不能当作规格；需以公开 bank 与连续无效 s0 查询排空两级 valid 建立基线，不比较无效 payload 或未初始化寄存器，也不声称 reset 已通过。
7. **多 lane 并发与排空**：3 个 lane 可连续/并发不同流量；随机流量须在有限窗口内结清所有已接受查询并确认管线排空，不能因早期 query 通过就宣称完成。
8. **编码与来源缺口**：`MemorySize` 4~7、`CboType` zero 编码来自未提供的 `MemCommon.scala`；多个输入文档引用不同基线，需用户确认，不得编造 `confirmed` 依据。
9. **版本与历史回归差异**：`design__forward-module.md` 描述单文件 11476 行，本次交付的 `ForwardModule/ForwardModule.sv` 为 11211 行且 sha 为 `4dc7ad7b...`；历史 `FWD-SQID-001` 称源码 550~554 借用 load operation_flag，而当前 `NewStoreQueue.scala#552-558` 使用 `s1UpperFlag` 与 `io.ctrlInfo.deqPtr.operation_flag` 构造 `dataInvalid` 身份。历史缺陷描述仅作检查线索，不能当作当前 RTL 已通过或已存在缺陷的证据，需后续真实运行确认。

## 5. 覆盖目标

- 功能覆盖目标：按本规格声明的每个行为族与要求，至少建立可区分正确与代表性错误的定向/合法随机场景；每个场景有唯一 id、合法 stimulus、独立 expected、真实观察点和有界 completion。达到“全部 active 场景真实执行并比较、全部在途义务结清”，不以用例数量、bin 命中或退出码 0 代替语义通过。
- 覆盖类别：查询流水/kill、年龄域与回绕、最年轻选择、字节范围与旋转、跨 16B/跨页、VA/PA 一致性与别名安全、等待原因与身份、CBO、UnalignQueue、S1/S2 live 边界、空闲与 3 lane 并发；结果域区分正常转发、重放原因（forwardInvalid/matchInvalid）、地址/数据未知原因与无候选/无效查询。
- 原生覆盖目标：按任务启用原生行覆盖（`ut_line_coverage=true`）；收集并审阅当前运行的原生行/分支/toggle 计数，零点逐项分类为缺要求、缺用例、缺观察或有依据的不适用；本任务未约定所有指标必须 100%，但不得删除 bin、降低 goal、缩小交叉或扩大排除范围来取得绿色结果。
- 目标边界：覆盖目标只针对本 DUT 及其声明的行为族；不把父级/上层承接的行为或未确认编码范围计入本层通过。

## 6. 退出约定

- **用户指令与交付方式**：用户指令为“Build the Toffee unit test environment for DUT ForwardModule, run simulation, and verify functional correctness and coverage. Report verified outcomes and limitations.”据此采用**允许披露未完成范围的报告交付**：交付 Toffee UT 环境、真实仿真运行结果、功能正确性与覆盖核对结果，并如实报告已验证结论与局限。
- **不要求“硬件功能全部通过”作为交付前提**：本任务的退出不要求所有硬件功能全部 PASS，也不把未通过项伪装成通过。真实 FAIL 必须保留并归因，未执行或不可观察范围必须明确披露，不能因工作流结束而宣称硬件验收通过。
- **报告交付仍须满足的底线**：环境真实构建并接入原生 DUT；仿真真实执行并保留同轮证据（run、nodeid、种子、RTL/构建身份、覆盖产物）；已执行场景使用独立预期并完成比较义务；已知真实 FAIL、环境设施错误与未证明项分别记录，不相互替代。
- **需用户确认的 open 条件（不阻塞有依据部分）**：
  1. 无 reset 设计的上电状态、初始化约定与“无 reset 初始化”是否满足验收（FWD-INIT-OPEN）。
  2. `MemorySize` 4~7 与 `CboType` zero 的权威编码来源 `MemCommon.scala`（FWD-ENCODING-OPEN）。
  3. 是否另要求硬件功能全部通过的签核门槛，以及跨页第二页可见性/别名架构后果的上层承接与关闭条件（FWD-SCOPE-OPEN）。
  4. 多个输入文档引用不同基线（`893e1580b`、`public-a0c2a26cb`、`public-e716c7658` 等），当前以实际交付的 RTL 文件指纹为准；如需对齐特定基线请用户确认。
- 确认前按有依据部分继续推进，不因 open 条件停止全部工作；已确认外部输入后按实际变更重审对应条目。

## 7. 可观察性与剩余范围

- 可直接观察：3 个 lane 的 `s2Resp.valid`、`forwardMask`、`forwardData`、`forwardInvalid`、`matchInvalid`、`addrInvalid` 与 `dataInvalid` 的 valid 及完整 SqPtr。
- 不比较：无效 `s2Resp.valid` 时的 payload、未初始化寄存器、禁用 UQ payload、无效/未选中 entry 的数据。它们不是规格证明。
- 当前无 `reset`/`ready`/`s1Resp`/perf/allocated/committed/ROB 端口；不声称这些功能通过。
- 本层不证明：父级 PSQ 的取消/槽复用/退休域一致性、跨页第二页在 UQ 释放后的整核可见性、其他未确认编码范围、上层承接的架构后果。这些作为残余或上层承接记录，不等同于本层已通过。

### 7.1 观察点精度与未证明义务

按 observation-precision 方法逐项对照“规格要求 / 源码读写者 / 实际导出端口”：

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-PIPE | 查询接受、响应有效与取消 | 1 bit/lane | `s0Req_valid`、`s1Kill`、`s2Resp_valid` | LoadQueue 侧按 valid 和 UID 匹配 | 可观察 | 无需关闭 | 本层 | 无 `ready`/`s1Resp`，不能验证反压握手或 S1 响应；首响应相位需首轮实测确认 |
| OBS-S0 | load 地址/长度/SQ 身份/等待/目标 | vaddr 50、size 3、SqPtr 8、loadWaitBit/Strict 各 1 | `s0Req_*` 输入端口 | 状态捕获与独立参考 | 可观察 | 无需关闭 | 本层 | 位宽与方向已核对 |
| OBS-S2-DATA | 转发数据、mask 与重放标志 | forwardMask 16、forwardData 16×8、forwardInvalid/matchInvalid 各 1 | `s2Resp_bits_forwardMask_*`、`forwardData_*`、`forwardInvalid`、`matchInvalid` | LoadQueue 合并/重放判定 | 可观察 | 无需关闭 | 本层 | `forwardMask` 在内部受 `s2ForwardValid` 门控；`forwardData` 不受门控，仅 `s2Resp.valid=1` 时有比较意义 |
| OBS-WAIT-ID | 等待原因与完整 SQ 身份 | 每原因 valid 1 + SqPtr 8（first_flag/second_flag/value[5:0]） | `addrInvalid_*`、`dataInvalid_*` 输出 | LoadQueue 重放身份匹配 | 可观察 | 无需关闭 | 本层 | 必须比较全部 flag 与 value；当前源码中 `dataInvalid` flags 由 S1 捕获的 upper flag 或 S1 当拍 `deqPtr.operation_flag` 选择，非 strict MDP 的 `addrInvalid` 使用 S2 live 边界 |
| OBS-STORE | 64 槽 store 数据/控制 | vaddr 50、paddrHigh 36（低 12 位取 vaddr）、size 3、byteMask 16、data 128、cboType 2、4×1 控制 | `dataEntriesIn_*`、`ctrlEntriesIn_*` 输入 | PSQ 生产者驱动、ForwardModule 读取 | 可观察 | 低 12 位由源码 `#118` 定义与 vaddr 相同，无需额外端口 | 本层/PSQ | 不能另造 paddr 低位输入；其它 ctrl 字段未接入，非本层义务 |
| OBS-UQ | UnalignQueue 第二页输入 | paddr 48、SqPtr 8、valid 1 ×2 | `unalignEntriesIn_*`、`unalignValidIn_*` | UnalignQueue 生产者 | 可观察 | 无需关闭 | 上层 UQ | 本层仅按 `valid`、`sqIdx.isBefore(loadSqIdx)` 与 `paddr[47:4]` 判断；第二页真实可见性与释放仍由上层承接 |
| OBS-CTRLI | 公开队列边界 | SqPtr 8 ×2 | `ctrlInfo_deqPtr_*`、`ctrlInfo_physicalQueueUpper_*` | PSQ 提供公开边界 | 可观察 | 无需关闭 | 上层 PSQ | `physicalQueueUpper` 带一拍寄存滞后，参考按端口实际值而非私自重算 |
| OBS-S1RESP | S1 响应 | 源码内部 `s1Resp.valid=false, bits=DontCare` | 无导出端口 | 无消费者（源码 TODO `need it?`） | 不需要 | 不适用 | 已禁用功能 | 不能观察 S1 响应，不产生义务 |
| OBS-PERF | perfMdp* 性能字段 | 源码内部计算 | 无导出端口 | 本 UT 未要求性能验证 | 出域 | 若需性能验证需用户提供带 perf 端口的 top | 上层/性能专项 | 当前不声称性能字段通过 |
| OBS-RESET | reset / 初始化 | 无 reset 端口 | 仅公开 bank + 无效 s0 排空 | 用户/设计负责人 | 未证明（open） | 请用户确认无 reset 上电与初始化验收约定；有资料后重审 FWD-INIT-OPEN | 外部 | 不能声称 reset 或上电初值已通过 |
| OBS-INTERNAL | 内部选择/掩码/年龄域 | 未导出 | `selectOH`、`ageMask*`、`overlap*`、`vaddrForward` 等仅内部线网 | 不得作为 oracle | 不作为观察点 | 保持独立模型 | 本层 | 参考与检查器不得读取 DUT 内部掩码/选择来定义 expected |

源码读写者位置：`NewStoreQueue.scala#256-267`（端口与 Bundle）、`#331-424`（S0 年龄/范围/捕获）、`#425-591`（S1 匹配/选择/等待/快照）、`#595-686`（S2 数据/PA 匹配/MDP/响应输出）；实际端口清单位于 `ForwardModule/ForwardModule.sv#46-872`。

## 8. 来源规格复核记录

- 逐行映射范围：本次 `document_mode=derive`，`UTProject(action="inspect")` 返回 `documents={}`，没有登记的独立输入文档；按 `guide_doc/ut_stages.md` 跳过逐物理行映射，仅核对设计依据，不补造逐行映射或 confirmed 依据。
- 已核对来源与含义：对照 `ForwardModule/design__forward-module.md#1-4`（接口/合法输入/参考语义/时间合同）、`#5` 旧功能组、`#6-9` 历史回归与局部证据，以及 `design__README.md`、`verification__plan.md`、`verification__README.md`，逐条核对 13 个 behavior_groups、26 条 requirements 与 26 个 checkpoints 是否表达同一事；并对照 `ForwardModule.sv#46-872` 实际端口与 `NewStoreQueue.scala` 读写者/相位区分 inferred 来源。
- 实际修正：3.1 增加来源归类表并登记 FWD-REUSE 的分布式归属（FWD-KILL、FWD-AGE-DOMAIN、FWD-IDLE、FWD-CONCURRENT）及 FWD-REG-6693/REG-NEG→G-VAPA；3.2 拆清 FWD-SELECT-NODATA（普通 dataValid=0/无候选，CBO 有效性归 CBO 条目）与 FWD-SELECT-MULTI（多候选不完整覆盖，CBO/UQ 原因归各自条目）；3.3 为全部检查点补齐有效采样相位（仅 s2Resp.valid=1 比较完整输出，valid=0 不比较 payload，dataInvalid.bits 仅 valid=1）、独立比较基准与完成义务。
- 核对结论：每条要求都有行为族归属与检查点，每个 group 的 requirements 引用均可反向解析；来源、本层责任与上层承接一致；没有以“其他”掩盖的未分类来源。历史 FWD-RANGE-001、FWD-SQID-001、88fb444c5 别名场景只作为检查线索，不是当前 RTL 已通过或已存在缺陷的证据。
- 待确认项（保持 inferred/open，均不计 PASS）：FWD-INIT-OPEN（无 reset 上电/初始化约定）、FWD-ENCODING-OPEN（`MemCommon.scala` 中 MemorySize 4~7 与 CboType zero 编码）、FWD-SCOPE-OPEN（交付门槛/上层承接/基线身份）；另交付 SV 为 11211 行、sha `4dc7ad7b...`，与旧文档描述 11476 行不一致，需用户确认基线。
- 本阶段只做规格复核，未运行 DUT，不声称任何功能或覆盖已通过。

```yaml
kind: design
dut: ForwardModule
behavior_groups:
  - id: G-PIPE
    behavior: "3 路独立 load 查询按 S0 到 S1 到 S2 流水产生逐 UID 响应，S1 kill 取消对应 UID"
    source: "ForwardModule/design__forward-module.md#4"
    responsibility: "本层 ForwardModule；S0 请求生产者与 S2 消费者不在本 DUT 内"
    requirements: [FWD-PIPE-ORDER, FWD-KILL]
  - id: G-AGE
    behavior: "按公开 deqPtr 与 physicalQueueUpper 及多 flag 环形指针确定较老 store 候选域"
    source: "ForwardModule/design__forward-module.md#2"
    responsibility: "本层 ForwardModule；公开边界由上游 PSQ 提供，不私自重算"
    requirements: [FWD-AGE-DOMAIN, FWD-AGE-WRAP]
  - id: G-SELECT
    behavior: "多虚拟候选时选择最年轻较老 store，未就绪不回退，多候选不完整覆盖时要求重放"
    source: "ForwardModule/design__forward-module.md#3"
    responsibility: "本层 ForwardModule 选择与原因输出；数据补齐由 load replay 承接"
    requirements: [FWD-SELECT-YOUNGEST, FWD-SELECT-NODATA, FWD-SELECT-MULTI]
  - id: G-BYTE
    behavior: "以真实字节范围判断重叠，按 load 起点旋转并截取 store 数据与 mask"
    source: "ForwardModule/design__forward-module.md#3"
    responsibility: "本层 ForwardModule 字节范围与有效字节比较"
    requirements: [FWD-BYTE-RANGE, FWD-BYTE-ROTATE, FWD-SIZE-DOMAIN]
  - id: G-CROSS
    behavior: "同页跨 16B 的 next 段匹配与跨页第二页经 UnalignQueue 触发重放"
    source: "ForwardModule/design__forward-module.md#3"
    responsibility: "本层 ForwardModule 检测与重放原因；跨页第二页可见性由上层承接"
    requirements: [FWD-CROSS-16B, FWD-CROSS-PAGE]
  - id: G-VAPA
    behavior: "虚拟与物理 CAM 命中集合一致，更年轻物理别名阻止旧值被当作安全完成"
    source: "ForwardModule/design__forward-module.md#3"
    responsibility: "本层 ForwardModule matchInvalid 与 forwardInvalid；架构后果由上层验证"
    requirements: [FWD-VAPA-CONSISTENCY, FWD-VAPA-ALIAS-SAFETY]
  - id: G-WAIT
    behavior: "strict 与非 strict 精确 MDP 等待原因，以及 addrInvalid 与 dataInvalid 的完整 SQ 身份"
    source: "ForwardModule/design__forward-module.md#3"
    responsibility: "本层 ForwardModule 原因输出；等待解除后的重发由 load 侧承接"
    requirements: [FWD-WAIT-STRICT, FWD-WAIT-PRECISE, FWD-WAIT-IDENTITY]
  - id: G-CBO
    behavior: "CBO.zero 可提供有效零数据转发，其他 CBO 子类型要求重放"
    source: "ForwardModule/design__forward-module.md#3"
    responsibility: "本层 ForwardModule；CBO 编码来自上游 MemCommon"
    requirements: [FWD-CBO-ZERO, FWD-CBO-OTHER]
  - id: G-UQ
    behavior: "UnalignQueue 较老有效第二页要求重放，错误 SQ、年轻与无效页不得污染"
    source: "ForwardModule/design__forward-module.md#2"
    responsibility: "本层 ForwardModule；UQ 分配与释放由上游承接"
    requirements: [FWD-UQ]
  - id: G-LIVE
    behavior: "S1 快照与 S2 实时物理 CAM、非 strict 精确 MDP 的取用相位分离"
    source: "ForwardModule/design__forward-module.md#4"
    responsibility: "本层 ForwardModule；真实父级 bank 一致性由上层验证"
    requirements: [FWD-LIVE-S2]
  - id: G-IDLE
    behavior: "无效查询、未选中 entry 与禁用 UQ payload 不产生义务，无效 payload 不比较"
    source: "ForwardModule/design__forward-module.md#4"
    responsibility: "本层 ForwardModule valid 门控"
    requirements: [FWD-IDLE]
  - id: G-CONCURRENT
    behavior: "3 lane 独立并发与背靠背查询在有限窗口内结清并排空"
    source: "ForwardModule/design__forward-module.md#4"
    responsibility: "本层 ForwardModule 逐 lane 独立；上游流量合法性由生产者合同约束"
    requirements: [FWD-CONCURRENT]
  - id: G-OPEN
    behavior: "初始化、外部编码与交付范围等关键条件待用户或设计负责人确认"
    source: "pending-user-confirmation"
    responsibility: "需用户或设计负责人确认，不阻塞有依据部分的验证"
    requirements: [FWD-INIT-OPEN, FWD-ENCODING-OPEN, FWD-SCOPE-OPEN]
requirements:
- id: FWD-PIPE-ORDER
  statement: 每个 lane 的 s0Req.valid 进入流水，在 S0 拍捕获请求后经两级寄存器，于 S0 居后第 2 个时钟上升沿以 s2Resp.valid 产生一次有效响应；响应与请求 UID 一一对应，不重复、不丢失。
  precondition: clock 连续运行；无 s1Kill；s0Req.valid 按查询 UID 只驱动一次（无 ready 握手，不依赖 ready），同拍 payload 合法；lane 间互不影响。
  observation: 逐拍（每个时钟上升沿）记录 s0Req.valid、s1Kill、s2Resp.valid 及该 lane 完整 s2Resp 输出。
  timing: S0 有效请求在下一拍到 S1，再下一拍（S0 后第 2 个上升沿）s2Resp.valid=1；RTL 源码注释与 s2Valid=RegNext(s1Valid) 一致；首轮实测确认准确相位。
  source: ForwardModule/design__forward-module.md#4; ForwardModule/NewStoreQueue.scala#315-329,585,686
  basis: inferred
  next_action: 后续阶段用真实 DUT 首轮空闲与单查询运行确认 S0→S1→S2 相位、响应唯一性与排空。
- id: FWD-KILL
  statement: 在 S1 拍 s1Kill 置位时取消该 lane 当前 S1 有效查询：下一拍不产生该 UID 的 s2Resp.valid，且不污染后继新 UID 的响应。
  precondition: 该 lane 在 S1 存在有效查询（前一拍 s0Valid=1）且 s1Kill=1；其他 lane 与更早已进入 S2 的响应不被取消。
  observation: 被 kill UID 的 s2Resp.valid 与后继新 UID 的 s2Resp.valid 及输出。
  timing: s1Kill 在 S1 拍门控 s1Valid（RegNext(s0Valid) && !s1Kill），因此下一拍 s2Resp.valid=0；不回溯取消已进入 S2 的响应。
  source: ForwardModule/design__forward-module.md#4; ForwardModule/NewStoreQueue.scala#425-426,585
  basis: inferred
  next_action: 后续阶段在 kill 与后继新 UID 相邻的定向场景中验证。
- id: FWD-AGE-DOMAIN
  statement: 合法候选域为 load 之前、未退休且处于公开 deqPtr 到 physicalQueueUpper 物理窗口的 store；已出队、年轻、域外或 addrValid=0 槽不得参与虚拟/物理 CAM 或转发选择。load
    sqIdx 超出 physicalQueueUpper 时，S0 以公开 physicalQueueUpper 掩码裁剪候选域。
  precondition: 公开 deqPtr、physicalQueueUpper 与 load sqIdx 构成合法环形顺序（完整 SqPtr 比较，不按 slot 数值排序）；物理窗口不超出配置。
  observation: 被选候选身份与输出 forwardMask、forwardData、dataInvalid 与 matchInvalid 的 SQ 身份；内部 ageMask 线网不作为 oracle。
  timing: S0 捕获 deqPtr/physicalQueueUpper 掩码与 loadOutOfRange（sqIdx > physicalQueueUpper）；S1 用捕获域做虚拟匹配；S2 使用 S1 捕获的候选域掩码。
  source: ForwardModule/design__forward-module.md#2; ForwardModule/NewStoreQueue.scala#331-332,388-424,510-515,567,626
  basis: inferred
  next_action: 后续阶段用独立环形年龄模型核对 deqPtr、physicalQueueUpper 边界及候选域。
- id: FWD-AGE-WRAP
  statement: 64 个物理槽与 first_flag/second_flag/value 多 flag 环形指针回绕时，较老与年轻关系仍按完整 SqPtr 正确判断；支持恰好 128 个老 store 的满池端点（历史合同描述）与
    load 超出 64 项物理窗口的情形，不使用 slot 数值大小替代环形年龄。
  precondition: SQ 指针跨 flag 回绕，或 load 与 deqPtr 距离小于 128 但超出物理窗口；deqPtr/physicalQueueUpper/load sqIdx 合法。
  observation: 回绕前后各槽被选为候选或被排除的情况、选择结果、forwardMask/forwardData、dataInvalid/matchInvalid 身份。
  timing: S0 生成跨 flag 的低/高年龄掩码并寄存到 S1；S1 分低/高两段匹配，再在 S2 输出。
  source: ForwardModule/design__forward-module.md#2; ForwardModule/NewStoreQueue.scala#34-40,388-424,510-527
  basis: inferred
  next_action: 后续阶段以 64 槽×3 lane 回绕与 128 老 store 满池端点定向确认，注意当前源码未显式展开 128 端点语义。
- id: FWD-SELECT-YOUNGEST
  statement: 存在多个虚拟候选时只选择最年轻的较老 store（按完整 SQ 年龄顺序，不按 slot 号或 PA 命中数）；不得因该最年轻 store 数据未就绪而回退到更老 store 的旧数据。
  precondition: 多个较老 store 同时满足虚拟地址、字节范围重叠且 addrValid=1。
  observation: 被选 store 身份及 forwardData、forwardMask、dataInvalid/forwardInvalid 输出。
  timing: S1 在捕获的年龄域/重叠域内做虚拟匹配与最年轻选择；S2 输出对应 S1 快照数据与原因。
  source: ForwardModule/design__forward-module.md#3; ForwardModule/NewStoreQueue.scala#510-527,562-582
  basis: inferred
  next_action: 后续阶段用可区分年龄的多候选定向样本（含最年轻未就绪、跨回绕两段候选）确认。
- id: FWD-SELECT-NODATA
  statement: 存在选中候选且该 store 的 ctrl.dataValid=0（且不属于 FWD-CBO-ZERO 的 CBO.zero 有效零数据情形）时，s2Resp.dataInvalid.valid 为 1 且完整 SQ 身份指向该被选 store；无候选时 dataInvalid.valid 为 0，不得捏造有效 dataInvalid。CBO 子类型的数据有效性由 FWD-CBO-ZERO 与 FWD-CBO-OTHER 分别判定。
  precondition: 存在被选中最年轻候选且其 ctrl.dataValid=0（普通未就绪 store），或完全不存在候选；CBO 特例由 FWD-CBO-ZERO/FWD-CBO-OTHER 单独覆盖。
  observation: s2Resp_bits_dataInvalid_valid 与 dataInvalid.bits 的完整 SqPtr（first_flag/second_flag/value）。
  timing: S1 选择并寄存 dataInvalid 身份与派生标志；S2 输出 dataInvalid.valid 与 bits。
  source: ForwardModule/design__forward-module.md#3; ForwardModule/NewStoreQueue.scala#349-350,526,552-558,680-681
  basis: inferred
  next_action: 后续阶段用数据未就绪与无候选负对照确认。
- id: FWD-SELECT-MULTI
  statement: 单候选或所选候选满足完整覆盖（所选 store byteStart <= load start 且 byteEnd >= load end）时可转发；存在多个较老匹配候选且最年轻的所选 store 未完整覆盖 load 范围时置位 forwardInvalid 要求重放，不拼接多个 store。非 zero CBO 与较老 UQ 跨页命中导致的 forwardInvalid 分别由 FWD-CBO-OTHER 与 FWD-UQ 判定。
  precondition: 存在多个较老匹配候选且最年轻候选不完整覆盖 load 范围；单候选完整覆盖与完整覆盖多候选作为负对照。
  observation: s2Resp_bits_forwardInvalid、forwardMask、forwardData 与 matchInvalid。
  timing: S1 计算多候选标志、所选 byteStart/byteEnd 与覆盖关系并寄存；S2 输出 forwardInvalid。
  source: ForwardModule/design__forward-module.md#3; ForwardModule/NewStoreQueue.scala#527,576,581,628,659-662,684-685
  basis: inferred
  next_action: 后续阶段以多候选不完整覆盖对照确认。
- id: FWD-BYTE-RANGE
  statement: 以真实字节范围 [byteStart, byteEnd] 判断 store 与 load 是否重叠（byteStart=vaddr[3:0]，byteEnd=byteStart+ByteOffset(size)，5 位允许跨
    16B），不得仅用 byteMask 位图相交替代地址范围比较；load 命中 next 16B 段时其范围整体加 16B。
  precondition: store 与 load 的地址、长度与 byteMask 合法，包含未对齐与跨 16B。
  observation: 重叠候选、forwardMask 与有效字节数据。
  timing: S0 计算 load 范围；S1 计算 store 范围并做重叠判断；S2 输出。
  source: ForwardModule/design__forward-module.md#3; ForwardModule/NewStoreQueue.scala#121-122,398-400,491-506
  basis: inferred
  next_action: 后续阶段以跨 16B 未对齐 store 与 word 对齐 load 的最小对照确认范围语义。
- id: FWD-BYTE-ROTATE
  statement: 按 load 字节起点与所选 store 起点的差值旋转/重排 16B 数据与 mask，截取 load 长度并放到 load 的 16B 偏移；只比较 s2Resp.valid 时的有效 mask 位及对应有效字节数据，不读取未选中/无效字节作正确答案。
  precondition: 存在被选中的有效 store 候选；loadStart、store.byteStart 与 load 范围合法。
  observation: s2Resp_bits_forwardData 的 16 个字节与 forwardMask 的 16 位。
  timing: S2 用 S1 快照的所选 store data/mask 与 load 起点/长度组合生成并输出；forwardMask 受 s2ForwardValid 门控。
  source: ForwardModule/design__forward-module.md#3; ForwardModule/NewStoreQueue.scala#614-666,676-679
  basis: inferred
  next_action: 后续阶段用全部 16 偏移与 1、2、4、8、16 字节长度定向确认。
- id: FWD-SIZE-DOMAIN
  statement: MemorySize 0、1、2、3 分别表示 1、2、4、8 字节，4 到 7 按 16 字节语义；不得把 5 到 7 当非法编码跳过。
  precondition: load 或 store 的 size 字段取 0 到 7。
  observation: 不同 size 下的字节范围、forwardMask 与 forwardData。
  timing: S0 用 load size 计算范围，S1 用 store size 计算范围，S2 输出旋转结果。
  source: ForwardModule/design__forward-module.md#2; ForwardModule/NewStoreQueue.scala#121-122,398-400,568-569
  basis: inferred
  next_action: 需用户提供 MemCommon.scala 的 MemorySize 编码来源独立确认；当前由验证侧说明与 RTL 推断。
- id: FWD-CROSS-16B
  statement: 同页跨 16B store 在 load 匹配 next 16B 段时参与候选：next 段条件为 cross16Byte=1 且 store 的页内 16B 偏移加 1 等于 load 的页内 16B 偏移，并按页
    tag 截断比较，不做跨页错误长进位。
  precondition: store 跨 16B 或 load 起点接近段尾，且二者在同一 4KB 页。
  observation: next 16B 匹配结果、forwardMask、forwardData 与 matchInvalid。
  timing: S1 虚拟匹配（页 tag + 同 16B 或 next 16B），S2 实时物理匹配与数据生成。
  source: ForwardModule/design__forward-module.md#3; ForwardModule/NewStoreQueue.scala#455-481,620-625
  basis: inferred
  next_action: 后续阶段用跨 16B store 与 load 对照确认。
- id: FWD-CROSS-PAGE
  statement: 跨页 store 的第二页由 UnalignQueue 输入表达：当 unalignValidIn=1、UQ 条目的完整 sqIdx 在 load sqIdx 之前、且 UQ paddr[47:4] 等于该 lane
    S1 paddr[47:4] 时，置位 forwardInvalid 要求重放；本配置不声称支持跨页转发。
  precondition: UnalignQueue 有效页输入与 load 的 S1 paddr 及 SQ 年龄匹配。
  observation: forwardInvalid 与相关负对照输出。
  timing: S1 用 s1Req.paddr 与当前 UQ 输入计算匹配并寄存，S2 输出 forwardInvalid。
  source: ForwardModule/design__forward-module.md#3; ForwardModule/NewStoreQueue.scala#486-489,578,684
  basis: inferred
  next_action: 后续阶段以较老有效跨页页、错误 SQ、年轻与无效页负对照确认。
- id: FWD-VAPA-CONSISTENCY
  statement: 与原 VA 候选域（年龄、字节重叠、addrValid）一致的 PA 命中集合必须与 VA 候选集合一致，否则在 safeForward 时置位 matchInvalid 要求重放；不得只核对被 VA 选中的单个 store
    的 PA。matchInvalid 受 s2SafeForward 门控（多候选不完整覆盖时为 0，由 forwardInvalid 表达）。
  precondition: 存在同 VA 异 PA、VA 别名同 PA 或更年轻物理别名 store。
  observation: matchInvalid、forwardInvalid 及候选集合一致性。
  timing: S2 用实时 dataEntriesIn/ctrlEntriesIn 的 paddr/cross16Byte/isCbo 与 S1 捕获的候选域掩码做物理匹配，再与 S1 vaddrForward 逐位 XOR。
  source: ForwardModule/design__forward-module.md#3; ForwardModule/NewStoreQueue.scala#567,614-633,662,685
  basis: inferred
  next_action: 后续阶段用独立 PA 字节范围模型做集合一致性检查，不复用 RTL VA 重叠 mask。
- id: FWD-VAPA-ALIAS-SAFETY
  statement: 若物理别名中存在更年轻但仍早于 load、有效且字节重叠的 store，旧 VA 匹配 store 的数据不得被当作安全完成；必须有 matchInvalid、forwardInvalid 或依赖等待证明禁止该结果。
  precondition: VA1 老 store、VA2 年轻 store、load VA1 且物理别名重叠。
  observation: matchInvalid 或 forwardInvalid，或安全完成时禁止旧值的性质。
  timing: S2 实时物理检查与输出。
  source: ForwardModule/design__forward-module.md#3; ForwardModule/NewStoreQueue.scala#618-633,684-685
  basis: inferred
  next_action: 后续阶段按独立安全性质与 88fb444c5 历史回归场景确认，不读取 DUT 内部 mask 作 oracle。
- id: FWD-WAIT-STRICT
  statement: strict=1 时等待所有较老 addrValid=0 store 或 load 超出物理范围，load 超出物理范围也不得过早解除；addrInvalid 有效且 bits 指向 loadSqIdx-1 的完整 SqPtr。
  precondition: loadWaitStrict=1 且存在较老 addrValid=0 的 store 或 S0 捕获的 loadOutOfRange=1。
  observation: addrInvalid.valid 与 bits 的完整 SqPtr。
  timing: S1 用当拍 addrValid 与 S0 捕获的 loadOutOfRange 计算 strict 等待并寄存到 S2；S2 在 loadWaitStrict=1 时选择该结果，bits 为 S1 捕获的 loadSqIdx-1。
  source: ForwardModule/design__forward-module.md#3; ForwardModule/NewStoreQueue.scala#549-550,565,575,682-683
  basis: inferred
  next_action: 后续阶段以 strict 与超范围定向确认。
- id: FWD-WAIT-PRECISE
  statement: strict=0 且 loadWaitBit=1 时，对 waitSqIdx 做精确 MDP 等待：目标已退休不阻塞；目标在物理窗口内读取当前 addrValid；目标在窗口外等待。
  precondition: loadWaitBit=1、loadWaitStrict=0，waitSqIdx 处于已退休、物理窗口内或窗口外。
  observation: addrInvalid.valid 与 bits（含 waitSqIdx）。
  timing: S2 使用实时 ctrlInfo.deqPtr/physicalQueueUpper 与 ctrlEntriesIn[waitSqIdx.value].addrValid 组合计算；strict=1 时该路径被 mux 屏蔽。
  source: ForwardModule/design__forward-module.md#3; ForwardModule/NewStoreQueue.scala#583-592,682-683
  basis: inferred
  next_action: 后续阶段覆盖已退休、窗口内、窗口外三态与 live 更新。
- id: FWD-WAIT-IDENTITY
  statement: 原因输出携带完整 SQ 身份（first_flag、second_flag、value[5:0]），包括 deqPtr 与 physicalQueueUpper 跨代时裁剪后的身份，不得使用错误 flags；dataInvalid
    身份指向被选物理槽，其 flags 按低/高年龄段取 S1 捕获的 upper flag 或 S1 当拍 deqPtr.operation_flag，addrInvalid 在 strict 时指向 loadSqIdx-1、非 strict
    时指向 waitSqIdx。
  precondition: 地址或数据未知原因有效，含 deq 与 upper 跨代、load 与 deq 距离小于 128 但物理窗口外。
  observation: addrInvalid.bits 与 dataInvalid.bits 的完整 SqPtr（所有 flag 与 value）。
  timing: S1 构造并寄存 dataInvalid 完整 SqPtr 与 loadSqIdx-1；S2 根据 strict 选择 addrInvalid 身份；dataInvalid.bits 始终驱动，仅在 valid=1 时比较。
  source: ForwardModule/design__forward-module.md#3; ForwardModule/NewStoreQueue.scala#421-424,552-558,570,575,680-683
  basis: inferred
  next_action: 后续阶段以 FWD-SQID-001 历史裁剪身份情形定向确认；注意当前源码与历史描述行号/实现不同，需实测。
- id: FWD-CBO-ZERO
  statement: CBO.zero 可提供有效零数据用于转发；对 isCbo=1 的 store，虚拟/物理匹配采用同 cacheline 规则（DCacheLineOffset 截断），且 cboType 为 zero 时在 ctrl.dataValid=1
    下视作数据有效。
  precondition: store 为 CBO 且 cboType 表示 zero，ctrl.addrValid=1，ctrl.dataValid=1。
  observation: 候选选择、forwardData 零值与 forwardMask、forwardInvalid、dataInvalid。
  timing: S1 虚拟匹配与选择并寄存；S2 输出快照数据/mask 与原因。
  source: ForwardModule/design__forward-module.md#3; ForwardModule/NewStoreQueue.scala#349-350,470-481,618-628
  basis: inferred
  next_action: 后续阶段需先确认 CboType 编码来源，再以 CBO.zero 定向确认。
- id: FWD-CBO-OTHER
  statement: 其他 CBO 子类型的数据不视为可转发有效数据：当被选候选 isCbo=1 且 cboType 非 zero 时置位 forwardInvalid 要求重放，不伪造正常数据；该候选也不满足 dataValidVec。
  precondition: store 为 CBO 且 cboType 非 zero，且被选中或匹配。
  observation: forwardInvalid、forwardData、forwardMask 与 dataInvalid.valid。
  timing: S1 选择并寄存控制/数据快照；S2 用快照判定 s2CboForwardFail 并输出。
  source: ForwardModule/design__forward-module.md#3; ForwardModule/NewStoreQueue.scala#349-350,628,680,684
  basis: inferred
  next_action: 需提供 CboType 编码来源确认；后续阶段以非 zero CBO 定向确认。
- id: FWD-UQ
  statement: UnalignQueue 命中更老的跨页第二页时要求 forwardInvalid；无效页、SQ 不早于 load 或地址不匹配的 UQ 条目不得影响转发判断。
  precondition: 两个 UQ 输入项、unalignValidIn 与完整 sqIdx 由上游提供；S1 paddr 属于前一拍同 lane 查询。
  observation: forwardInvalid 与负对照下的正常转发输出。
  timing: S1 用 valid && entry.sqIdx.isBefore(loadSqIdx) && entry.paddr[47:4]===s1 paddr[47:4] 计算匹配并寄存，S2 输出。
  source: ForwardModule/design__forward-module.md#3; ForwardModule/NewStoreQueue.scala#486-489,578,684
  basis: inferred
  next_action: 后续阶段以有效、无效、年轻、错误 SQ 页负对照确认。
- id: FWD-LIVE-S2
  statement: S1 快照与被选数据/控制、原 VA 候选域、load 范围与 vaddrForward 在 S1→S2 边沿寄存；S2 当前 dataEntriesIn/ctrlEntriesIn 的物理 CAM 字段（paddr、cross16Byte、isCbo）以及
    ctrlInfo.deqPtr/physicalQueueUpper 和非 strict 精确 MDP 的 addrValid 为 S2 实时组合输入，S2 有效拍期间变化可改变原因输出，不冻结为原子快照。
  precondition: S1 选择后、S2 有效拍之前或期间 bank、指针、addrValid 或 paddr/cross16Byte/isCbo 更新。
  observation: S2 原因输出随 live 输入变化，data/mask 仍来自 S1 快照。
  timing: S1→S2 边沿寄存快照；S2 拍以当拍 live 输入计算物理匹配、精确 MDP 与 forwardInvalid/matchInvalid。
  source: ForwardModule/design__forward-module.md#4; ForwardModule/NewStoreQueue.scala#411-424,562-592,618-685
  basis: inferred
  next_action: 后续阶段以 S2 前与 S2 中 live 更新定向确认。
- id: FWD-IDLE
  statement: 无效 s0 查询、未选中 entry 与 unalignValidIn=0 的 UQ payload 不产生义务；仅 s2Resp.valid 决定输出有效性，无效响应的 payload 不比较；forwardMask
    另受内部 s2ForwardValid 门控，forwardData 不受该门控。
  precondition: s0Req.valid=0 或 s2Resp.valid=0 或 UQ valid=0。
  observation: s2Resp.valid 门控与有效时的完整输出。
  timing: 逐拍上升沿。
  source: ForwardModule/design__forward-module.md#4; ForwardModule/NewStoreQueue.scala#486-489,585,676-686
  basis: inferred
  next_action: 后续阶段在 fixture 排空与切换空拍中确认。
- id: FWD-CONCURRENT
  statement: 3 个 lane 独立且可背靠背或并发发出不同流量；所有已接受查询在有限窗口内结清，无泄漏到后继 UID；两级 valid 寄存器排空。
  precondition: 多个 lane 同时有效、连续有效与合法随机流量。
  observation: 逐 lane 响应、完成计数与两级管线排空。
  timing: 逐拍；最终连续无效输入后两级 valid 排空。
  source: ForwardModule/design__forward-module.md#4; ForwardModule/NewStoreQueue.scala#334-721
  basis: inferred
  next_action: 后续阶段以固定种子合法随机与 3 lane 并发定向确认。
- id: FWD-INIT-OPEN
  statement: 当前 top 无 reset 与 ready 端口；生成 SV 仅在 ENABLE_INITIAL_REG_ 且 RANDOMIZE_REG_INIT 时随机初始化寄存器；上电未知寄存器与初始化基准语义尚未确认，需明确排空与初始化约定。
  precondition: 上电或需要建立已知基线时。
  observation: 连续无效 s0 输入排空两级 valid 后的行为；未初始化寄存器与无效 payload 不比较。
  timing: 启动阶段；无 reset 端口故复位生效沿不适用。
  source: ForwardModule/design__forward-module.md#1; ForwardModule/ForwardModule.sv#46-47,10839-11011
  basis: open
  next_action: 请用户或设计负责人确认无 reset 设计的上电状态与初始化验收约定；确认前仅以公开 bank 与无效查询排空建立基线，不声称 reset 已验证
- id: FWD-ENCODING-OPEN
  statement: MemorySize 4 到 7 与 CboType zero 的精确编码来自未提供的 MemCommon.scala，源码通过外部 MemorySize.ByteOffset/CalculateSelectMask
    与 CboType.isCboZero 使用，需外部来源确认。
  precondition: 使用 size 4 到 7 或 CBO 子类型时。
  observation: 对应编码下的字节范围与 CBO 处理结果。
  timing: S0、S1、S2 按编码使用。
  source: ForwardModule/design__forward-module.md#2; ForwardModule/NewStoreQueue.scala#121-122,214-216,398-400,568-569
  basis: open
  next_action: 请用户提供 MemCommon.scala 或确认编码语义；确认前保留 inferred 行为，不作为独立 oracle
- id: FWD-SCOPE-OPEN
  statement: 是否要求硬件功能全部通过作为交付门槛，以及跨页第二页可见性与别名架构后果的承接与关闭条件尚未明确；输入文档引用多个基线（当前 SV 11211 行与 11476 行描述不一致），历史缺陷描述仅作线索。
  precondition: 最终交付与残余判定时。
  observation: 交付报告与残余清单。
  timing: 阶段收尾与最终报告。
  source: pending-user-confirmation; ForwardModule/design__forward-module.md; ForwardModule/design__README.md
  basis: open
  next_action: 按用户指令采用报告交付并如实披露局限；如需全硬件通过、上层承接确认或特定基线对齐，请用户明确
checkpoints:
- id: C-PIPE-ORDER
  requirement: FWD-PIPE-ORDER
  stimulus: 空闲/排空后发送合法单 store 与 load 查询且无 kill，随后空拍；单 lane 与多 lane 背靠背各覆盖。
  observation: 在 S0/S1/S2 每个时钟上升沿记录 s0Req.valid、s1Kill、s2Resp.valid 与该 UID 的完整输出；仅 s2Resp.valid=1 时比较完整输出（forwardMask/forwardData/forwardInvalid/matchInvalid/addrInvalid/dataInvalid），valid=0
    时不比较 payload；连续无效输入后确认两级 valid 排空。
  comparison: 在 S0 后第 2 个时钟上升沿 s2Resp.valid 出现一次且对应请求 UID，无额外响应；无请求/已排空后 s2Resp.valid=0。完成义务：逐 lane 核对所有已接受查询恰好一次响应，完成计数与独立模型一致，排空后有限观察窗口无额外响应。
- id: C-KILL
  requirement: FWD-KILL
  stimulus: 发送查询并在 S1 拍置 s1Kill=1，随后发送新 UID 查询（同 lane 与跨 lane）。
  observation: 在 s1Kill 生效沿与被 kill UID 的后续拍记录 s2Resp.valid；被 kill UID 以 s2Resp.valid=0 判定取消；后继新 UID 与其它 lane 仅在各自 s2Resp.valid=1
    时比较完整输出。
  comparison: 被 kill UID 下一拍无有效响应；后继 UID 与其它 lane 结果与独立模型一致且无残留。完成义务：被 kill UID 不进入比较义务，每个非 kill 已接受查询与在前/在后 UID 均结清且无泄漏。
- id: C-AGE-DOMAIN
  requirement: FWD-AGE-DOMAIN
  stimulus: 在 deqPtr 之前、之后（物理窗口内）与 physicalQueueUpper 之外布置可区分 store，含 addrValid=0 与年轻 store，发送匹配 load。
  observation: 在 s2Resp.valid=1 的响应拍比较选择结果、forwardMask、forwardData、dataInvalid 与 matchInvalid 的完整 SQ 身份；有效相位为 S0 捕获公开边界后经
    S1/S2 的实际响应拍，内部 ageMask 不作为观察。
  comparison: 与独立环形年龄模型按公开 deqPtr/physicalQueueUpper 比较候选域和结果；域外/年轻/addrValid=0 槽不参与。完成义务：逐候选确认域内/域外、年轻、addrValid=0 的取舍与独立模型一致，全部已接受查询结清。
- id: C-AGE-WRAP
  requirement: FWD-AGE-WRAP
  stimulus: 覆盖 64 槽与 first/second flag 多圈回绕、满池 128 老 store 端点及 load 超 64 项物理窗口。
  observation: 在回绕前后每个 s2Resp.valid=1 响应拍采样选择结果与完整输出（forwardMask/forwardData/dataInvalid/matchInvalid 的 SqPtr）；有效相位为输入/边界跨
    flag 后的实际响应拍。
  comparison: 独立年龄模型按完整 SqPtr（first_flag/second_flag/value）判定候选与结果，不按 slot 数值排序。完成义务：覆盖 64 槽与 first/second flag 多圈回绕、128 满池端点及超物理窗口查询，逐
    UID 与独立 SqPtr 年龄模型比对并结清全部响应。
- id: C-SELECT-YOUNGEST
  requirement: FWD-SELECT-YOUNGEST
  stimulus: 布置多个较老匹配 store，含最年轻 store 数据未就绪与跨回绕两段候选。
  observation: 在 s2Resp.valid=1 拍比较被选 store 身份及 forwardData、forwardMask、dataInvalid/forwardInvalid；仅当该最年轻候选未就绪时以其完整 SqPtr
    的 dataInvalid 作为独立预期。
  comparison: 独立模型按完整 SQ 年龄选最年轻候选，不得回退到更老 store；最年轻未就绪时输出其 dataInvalid。完成义务：多候选、最年轻未就绪与跨回绕两段候选均与独立年龄模型逐 UID 比对并完成，不把旧数据或回退值当通过。
- id: C-SELECT-NODATA
  requirement: FWD-SELECT-NODATA
  stimulus: 构造选中候选 ctrl.dataValid=0 的普通未就绪 store 与完全无候选两类；非 zero CBO 的数据无效性由 C-CBO-OTHER 判定。
  observation: 在 s2Resp.valid=1 拍比较 dataInvalid.valid 与完整 SqPtr bits（first_flag/second_flag/value）；dataInvalid.bits 仅在 valid=1
    时有比较意义。
  comparison: 有候选未就绪时 dataInvalid.valid=1 且 bits 指向该 store 完整 SqPtr；无候选时 dataInvalid.valid=0。完成义务：两类样本与独立模型一致，全部已接受查询响应结清。
- id: C-SELECT-MULTI
  requirement: FWD-SELECT-MULTI
  stimulus: 多候选且最年轻候选不完整覆盖 load 范围；另加单候选完整覆盖对照。
  observation: 在 s2Resp.valid=1 拍比较 forwardInvalid、forwardMask、forwardData 与 matchInvalid；valid=0 拍不比较 payload。
  comparison: 多候选不完整覆盖时 forwardInvalid=1 要求重放且不拼接旧值；完整覆盖与单候选不误报。完成义务：对照样本全部与独立覆盖模型一致并结清，非 zero CBO/UQ 原因分别由 C-CBO-OTHER/C-UQ
    检查。
- id: C-BYTE-RANGE
  requirement: FWD-BYTE-RANGE
  stimulus: 未对齐或跨 16B store 与 word 对齐 load，另加缩短 store、使 store 结尾对齐、缩短 load 只读首/次段与完全不重叠对照。
  observation: 在 s2Resp.valid=1 拍比较重叠候选的 forwardMask 与有效字节数据及 forwardData；只对有效 mask 位对应的字节作比较，跨 16B store/load 的有效相位覆盖 S0/S1
    捕获与 S2 输出拍。
  comparison: 与独立字节范围模型逐字节比较，仅比较 s2Resp.valid=1 时的有效 mask 位；不以 byteMask 位图相交替代范围。完成义务：覆盖未对齐、跨16B、缩短/对齐/不重叠对照，逐字节与独立范围模型比较且所有已接受查询结清。
- id: C-BYTE-ROTATE
  requirement: FWD-BYTE-ROTATE
  stimulus: 覆盖 16 种 load 字节起点偏移与 1、2、4、8、16 字节长度。
  observation: 在 s2Resp.valid=1 拍比较 forwardData 的 16×8 字节与 forwardMask 16 位；仅比较有效 mask 位，forwardMask 在 s2Resp.valid=0 时不受比较；无效字节不参与比较。
  comparison: 按独立旋转/截取算法比较有效字节，忽略无效字节；forwardMask 受 valid 门控。完成义务：16 偏移 × 长度组合逐字节与独立旋转/截取算法一致并结清全部响应。
- id: C-SIZE-DOMAIN
  requirement: FWD-SIZE-DOMAIN
  stimulus: 对 size 0 到 7 分别施加合法 store 与 load。
  observation: 对 size 0 到 7 分别在真实 s2Resp.valid=1 拍采样字节范围结果、forwardMask 与有效 forwardData；只比较有效字节。
  comparison: 与确认后的 MemorySize 语义比较；编码确认前保持 inferred 或 uncertain，不将 5~7 跳过。完成义务：所有 size 样本执行并结清；MemCommon 编码未确认前对应项保持未决，不计作独立
    PASS。
- id: C-CROSS-16B
  requirement: FWD-CROSS-16B
  stimulus: 同页跨 16B store 与位于 next 16B 段的 load，含缩短不跨段与页边界 tag 变化对照。
  observation: 在同页跨 16B store 与位于 next 16B 段 load 的 s2Resp.valid=1 拍比较 next 16B 匹配、forwardMask、forwardData 与 matchInvalid；页边界
    tag 变化对照必须无错误长进位。
  comparison: 独立范围与旋转模型比较，跨段匹配与输出一致且无错误长进位。完成义务：跨段命中、缩短不跨段与页边界负对照均与独立范围/旋转模型比对并结清。
- id: C-CROSS-PAGE
  requirement: FWD-CROSS-PAGE
  stimulus: 有效较老跨页 UQ 页命中（paddr[47:4] 匹配、sqIdx 在 load 前）与无效页、年轻页、错误 SQ/地址负对照对照。
  observation: 在 s2Resp.valid=1 拍比较 forwardInvalid 与正常输出（forwardMask/forwardData/matchInvalid）；无效/年轻/错误 SQ/地址负对照以无假重放为判据。
  comparison: 仅较老有效且地址/SQ 匹配的 UQ 页置位 forwardInvalid；其他情形不产生假重放。完成义务：四类 UQ 输入覆盖两个 UQ 项，与独立 UQ 匹配规则比对并结清。
- id: C-VAPA-CONSISTENCY
  requirement: FWD-VAPA-CONSISTENCY
  stimulus: 同 VA 异 PA、VA 别名同 PA、PA 命中集合与 VA 集合不一致等，含 S2 拍 PA 更新。
  observation: 在 S2 有效拍（含 S2 拍 PA 实时更新前后）比较 matchInvalid 与 VA/PA 候选集合及 forwardInvalid；内部 vaddrForward/overlap mask 不作为 oracle。
  comparison: 独立 PA 字节范围模型核对同候选域 VA/PA 集合一致性；不一致且在 safeForward 时 matchInvalid=1。完成义务：同 VA 异 PA、别名同 PA 与集合不一致样本按独立集合 XOR 语义逐项比较并结清。
- id: C-VAPA-ALIAS-SAFETY
  requirement: FWD-VAPA-ALIAS-SAFETY
  stimulus: VA1 老 store、VA2 年轻 store、load VA1 同 PA，含跨 word 别名与重叠/不重叠/年轻/无效负对照。
  observation: 在 s2Resp.valid=1 拍观察 matchInvalid、forwardInvalid 或安全完成时独立安全性质要求禁止旧值被接受；不读取 DUT VA overlap mask 作预期。
  comparison: 独立安全性质禁止旧值被安全接受；负对照不应产生假 matchInvalid/forwardInvalid。完成义务：跨 word 别名、重叠/不重叠/年轻/无效负对照均按独立 PA 字节范围安全性质判定并结清。
- id: C-WAIT-STRICT
  requirement: FWD-WAIT-STRICT
  stimulus: loadWaitStrict=1 且有较老 addrValid=0 store，另加 load 超物理范围与全部 addrValid=1 对照。
  observation: 在 s2Resp.valid=1 拍比较 addrInvalid.valid 与完整 SqPtr bits；需 loadWaitStrict=1 且 S1 捕获较老 addrValid=0 或 loadOutOfRange=1
    的有效相位。
  comparison: addrInvalid 有效且指向 loadSqIdx-1；不因 load 超范围或 addrValid 迟到过早解除；无等待条件时无效。完成义务：strict 有等待、load 超范围与全部 addrValid=1
    无等待对照均与独立 strict 模型比对并结清。
- id: C-WAIT-PRECISE
  requirement: FWD-WAIT-PRECISE
  stimulus: strict=0、loadWaitBit=1，waitSqIdx 取已退休、窗口内 addrValid=0/1、窗口外，且含 S2 拍 deqPtr/upper/addrValid 更新；另含 loadWaitBit=0
    与 strict=1 屏蔽对照。
  observation: 在 strict=0 且 loadWaitBit=1 的 s2Resp.valid=1 拍比较 addrInvalid.valid 与 bits（应为 waitSqIdx 完整 SqPtr），并覆盖 S2 拍 deqPtr/upper/addrValid
    更新；strict=1 时观察 strict 路径屏蔽。
  comparison: 已退休不阻塞、窗口内读当拍 addrValid、窗口外等待；strict=1 时选择 strict 结果。完成义务：已退休/窗口内 addrValid=0,1/窗口外/屏蔽对照全部与独立精确 MDP 模型比对并结清。
- id: C-WAIT-IDENTITY
  requirement: FWD-WAIT-IDENTITY
  stimulus: deqPtr 与 physicalQueueUpper 跨代、load 与 deq 距离<128 但物理窗口外、低/高线段选择及 strict/non-strict 身份来源。
  observation: 在 addrInvalid.valid=1 与 dataInvalid.valid=1 的 s2Resp 有效拍比较完整 SqPtr（first_flag/second_flag/value）；dataInvalid.bits
    仅 valid=1 比较，不裁剪为物理窗口内 slot。
  comparison: 独立身份模型核对全部 SqPtr 位，不裁剪为物理窗口内 slot 值；dataInvalid.bits 仅 valid=1 比较。完成义务：deqPtr 与 upper 跨代、距离<128 但物理窗口外、低/高线段与
    strict/non-strict 身份来源均与独立 SqPtr 身份模型逐位比对并结清。
- id: C-CBO-ZERO
  requirement: FWD-CBO-ZERO
  stimulus: CBO.zero store 与同 cacheline load（不同 16B 偏移），含 dataValid=1/0 对照。
  observation: 在 s2Resp.valid=1 拍比较 forwardData 零值、forwardMask、forwardInvalid 与 dataInvalid；覆盖 addrValid/dataValid=1/0 对照及同
    cacheline 不同 16B 偏移。
  comparison: 确认编码后与独立 CBO 语义比较；addrValid/dataValid 满足时允许零数据转发，不误报重放。完成义务：CBO.zero 编码确认后逐样本比较并结清；当前编码未确认时保持未决不计 PASS。
- id: C-CBO-OTHER
  requirement: FWD-CBO-OTHER
  stimulus: 非 zero CBO store 命中（被选候选），含与普通 store 同 cacheline 对照。
  observation: 在 s2Resp.valid=1 拍比较 forwardInvalid、forwardData、forwardMask 与 dataInvalid.valid；含普通 store 同 cacheline 对照。
  comparison: 要求重放（forwardInvalid=1）且不把非 zero CBO 数据当有效转发；不伪造数据。完成义务：非 zero CBO 样本与独立 CBO 语义比较并结清，不把非 zero 数据当有效转发。
- id: C-UQ
  requirement: FWD-UQ
  stimulus: UQ 有效较老页、错误 SQ、年轻、无效页（valid=0）四类，覆盖两个 UQ 项。
  observation: 在 s2Resp.valid=1 拍比较 forwardInvalid 与正常输出；负对照以无污染（不产生假 forwardInvalid/错误数据）为判据，覆盖两个 UQ 输入项。
  comparison: 仅较老有效且 paddr[47:4]/SQ 匹配的页要求重放，其余不污染。完成义务：较老有效页、错误 SQ、年轻、无效页四类均与独立 UQ 规则比对并结清。
- id: C-LIVE-S2
  requirement: FWD-LIVE-S2
  stimulus: S1 选择后在 S2 有效拍前或拍中更新 dataEntriesIn/ctrlEntriesIn（paddr/cross16Byte/isCbo/addrValid）与 ctrlInfo.deqPtr/physicalQueueUpper，另含
    S1→S2 边沿变化以区分快照/实时。
  observation: 在 S1 选择后 S2 有效拍前/拍中 live 更新时，于 s2Resp.valid=1 拍比较原因输出变化与 S1 快照的 forwardData/forwardMask；有效相位区分 S1→S2 边沿与 S2
    拍内变化。
  comparison: data/mask 来自 S1 快照；物理 CAM 与精确 MDP 随 S2 live 输入改变；strict 等待按 S1 取样对照。完成义务：快照/实时分离、strict 按 S1 取样与 live PA/MDP
    变化样本均与独立模型比对并结清。
- id: C-IDLE
  requirement: FWD-IDLE
  stimulus: 无效 s0 查询、fixture 排空与切换空拍、unalignValidIn=0 且旧 UQ payload 存在。
  observation: 逐拍上升沿采样 s2Resp.valid 与有效时完整输出；s2Resp.valid=0 时不比较 payload；对无效 s0、排空切换空拍与 unalignValidIn=0 旧 UQ payload 观察无义务。
  comparison: 无效查询不产生有效响应；无效 s2Resp payload 不比较；无效 UQ payload 不影响重放。完成义务：无效查询不产生有效响应、两级 valid 排空后有限窗口无响应，全部有效查询结清。
- id: C-CONCURRENT
  requirement: FWD-CONCURRENT
  stimulus: 3 lane 并发与背靠背及固定种子合法随机流量，最终连续无效输入排空。
  observation: 逐 lane、逐拍采样响应与完成计数，在 s2Resp.valid=1 拍比较完整输出，并在连续无效输入后确认两级 valid 排空。
  comparison: 独立模型逐 UID 比较且有限窗口内结清所有接受查询，无泄漏到后继 UID。完成义务：固定种子合法随机与 3 lane 并发/背靠背查询全部结清，无泄漏到后继 UID，排空窗口内无额外响应。
- id: C-INIT-OPEN
  requirement: FWD-INIT-OPEN
  stimulus: 合同确认后定义上电初始化与排空激励。
  observation: 待确认初始化后的有效行为与未知寄存器；仅在有独立约定后于 s2Resp.valid=1 拍比较已定义字段，不比较未初始化 payload。
  comparison: 待用户或设计负责人确认无 reset 约定，当前不得算作已完成检查。完成义务：待用户/设计负责人确认上电初始化与排空约定后补充；当前保持 open 未决，不计 PASS。
- id: C-ENCODING-OPEN
  requirement: FWD-ENCODING-OPEN
  stimulus: 取得 MemCommon.scala 后按确认编码施加 size 4 到 7 与 CBO 子类型。
  observation: 取得 MemCommon.scala 后按确认编码在 s2Resp.valid=1 拍观察对应字节范围与 CBO 处理；当前保持未决。
  comparison: 以确认编码的独立语义比较，当前不得算作已完成检查。完成义务：取得确认编码并补齐独立语义后才比较；当前不得算作已完成检查。
- id: C-SCOPE-OPEN
  requirement: FWD-SCOPE-OPEN
  stimulus: 最终报告与残余清单评审，含基线/版本身份确认。
  observation: 最终报告与残余清单所列交付门槛、基线身份与上层承接范围。
  comparison: 按用户确认的退出约定核对，当前按报告交付并披露局限。完成义务：由用户确认交付门槛、基线与上层承接后才关闭；当前按报告交付并披露局限。
```
