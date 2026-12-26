
# StoreQueue 设计规格

## 1. 输入盘点与验证对象

本次 DUT 为 `StoreQueue`，顶层模块 `StoreQueue` 来自 `StoreQueue/StoreQueue.sv`，Toffee 工程为 `ut_project`（testbench 名 `storequeue`，环境 `env/__init__.py`，用例入口 `tests`，设计规格 `docs/spec/design/StoreQueue.md`，验证规格 `docs/spec/verification/StoreQueue.md`）。

`UTProject(action="inspect")` 的盘点结果保存在 `ut_project/results/input_inventory.json`：`document_mode` 为 `derive`，`documents` 为空、`document_paths` 为 `null`，本轮没有已登记的独立输入文档，也没有 PDF。RTL 清单为 9 个文件（7 个生成/编译用 SV 文件与 2 个 Scala 源文件参考），其中 `StoreQueue/filelist.f` 列出参与构建的 7 个 SV 文件：`DeqModule.sv`、`EnterSbufferQueue.sv`、`ForwardModule.sv`、`PhysicalStoreQueue.sv`、`StoreQueue.sv`、`UnalignQueue.sv`、`VirtualStoreQueue.sv`；两个 Scala 文件为 `StoreQueue/LSQWrapper.scala`、`StoreQueue/NewStoreQueue.scala`。清单未报告缺失构建输入或审阅范围外文件；当前 `runtime_options.ut_native_build_recipe` 为 `null`，仿真器配置为 Verilator，后续构建阶段需按已登记入口核对 `BuildToffeeDUT` 的 source/top/filelist 与构建回执。

版本与参数状态：工作区没有独立 git 版本元数据，生成文件头表明所有 SV 文件由 CIRCT firtool-1.162.0-param 生成；输入身份以 `ut_project/results/input_inventory.json` 中的 RTL SHA-256 为准（当前 `StoreQueue.sv` SHA-256 为 `7831a397681f148684c93bbf1313b67e47189ecaa7b3261e72e82bbbff6ef460`）。工作区内验证侧文档分别引用了不同基线：`StoreQueue/design__store-queue.md` 绑定旧基线 `893e1580b` 并记录 `StoreQueue.sv` SHA `de7c7b075e7b557cc0fb874d34f4b1c593144efe0093b402647e239a0501578e`（与当前生成 RTL 哈希不一致）；`StoreQueue/verification__plan.md` 以 `public-a0c2a26cb` DefaultConfig 为基线；`StoreQueue/design__README.md` 身份表为 `public-e716c7658`；`StoreQueue/verification__README.md` 当前工程基线为 `public-9b0eeb0a5`。因此不能据此确认唯一上游 commit，版本差异保持 open。

已发现源码与生成端口版本不一致，必须保留两侧证据：`StoreQueue/LSQWrapper.scala` 期望存在 `storeQueue.io.enq.canAccept`、`io.enq.resp(i).physicalQueuePtr`、`hartId`、`wfi`、`sbufferCtrl.req.physicalStoreQueueFull`、`storeAddrInRe.cacheMiss` 及 `enq.req.bits.reqStartPtr` 等；`StoreQueue/NewStoreQueue.scala` 的 `StoreQueue` 类也使用 `io.enq`、`io.hartId`、`io.wfi`。实际生成的 `StoreQueue.sv` 顶层只有 8 路 valid-only `io_enq_req_0..7`，没有 `canAccept`/`resp`/`hartId`/`wfi`/`physicalStoreQueueFull` 端口；`storeAddrInRe` 只导出 `nc`、`mmio`、`memBackTypeMM`、`hasException`、`isLastRequest`，没有 `cacheMiss`；`StoreQueue.sv` 顶层也没有 `reqStartPtr`。构建和后续端口绑定以生成 RTL 的实际端口为准，但不能据此把 Scala 中体现的接口合同删去；版本与上游资料缺口保持 `open`。

顶层真实端口盘点（以 `StoreQueue.sv` 第 46–568 行为准）：共 183 个 `input`（含 `clock`、`reset`，即 182 个功能输入）和 338 个 `output`。生成顶层没有显式 Verilog `parameter` 声明；从实际端口与内部寄存器可见：6-bit SQ 槽索引加 `first_flag`/`second_flag` 组成外部 SqPtr（8 位总宽）、8 路 dispatch、2 路 store data/addr、3 路 forward、2 路 UnalignQueue/WriteToSbuffer、64 位 ready 位图、12 路 6-bit perf。真实子块层次为顶层 `StoreQueue` 实例化 `VirtualStoreQueue` 与 `PhysicalStoreQueue`；后者实例化 `ForwardModule`、`DeqModule`（再实例化 `EnterSbufferQueue`）与 `UnalignQueue`。生成 RTL 中 `VirtualStoreQueue` 含 128 个虚拟条目寄存器（`dataEntries_0..127`、`snapshotQueue_0..127`、`ctrlEntries_0..127`），`PhysicalStoreQueue` 含 64 个物理条目（`dataEntries_0..63`、`ctrlEntries_0..63`），`ForwardModule` 接收 64 项物理条目并服务 3 路 Load 查询。验证侧计划文档记载物理 SQ=64、SQ Multiple=2、SnapshotInterval=1、StorePipelineWidth=2、LoadPipelineWidth=3、UnalignQueue=2、虚拟队列 128 项等 DefaultConfig 参数，但定义这些参数的 `Parameters.scala`/DefaultConfig 未随工作区提供，因此参数集合保持 `inferred/open`。

## 2. 时钟、复位、端口方向与位宽

### 2.1 时钟与复位

- 时钟：单一 `clock`，所有状态更新均按上升沿（`posedge clock`）触发；未见负沿触发或额外分频时钟端口。
- 复位：单一 `reset`，在 `VirtualStoreQueue`、`PhysicalStoreQueue`、`DeqModule`、`EnterSbufferQueue`、`UnalignQueue` 的控制/指针 always 块中为异步高有效（`always @(posedge clock or posedge reset) if (reset) ...`）。复位清零 allocated/committed、队列指针、状态机状态、信用计数、输出有效寄存器等控制状态；物理与虚拟的 payload/data/snapshot 数据寄存器不是全部带复位（例如 PSQ `dataEntries_*` 无复位，VSQ `dataEntries_*` 写入寄存器在无复位 always 块中），因此复位后未写入的 payload 不得作为有效结果比较。
- 顶层没有单独的复位请求/应答握手；复位期间和复位释放后旧事务是否允许继续完成、外部在途账本如何同步，需要独立复位合同确认（当前由 RTL 复位分支推断）。

### 2.2 端口方向、位宽与握手类型

| 接口族 | 方向（相对 DUT） | 实际字段与位宽 | 握手/语义 |
|---|---|---|---|
| `clock`, `reset` | 输入 | 各 1 | 上升沿时钟，异步高有效复位 |
| `io_redirect` | 输入 | valid; bits.level; bits.robIdx{flag, value[7:0], isFormer} | 重定向请求，valid-only |
| `io_enq_req_0..7` | 输入 | 每路 valid, needAlloc, uop.robIdx{flag,value[7:0],isFormer}, uop.numLsElem[4:0], reqEndPtr.sqIdx{first_flag,second_flag,value[5:0]} | 8 路 valid-only dispatch；没有 ready/canAccept 或 resp 端口 |
| `io_fromRob_robHeadPtr` | 输入 | flag, value[7:0], isFormer | ROB 头指针连续输入 |
| `io_toLsqEnqCtrl` | 输出 | sqDeq_valid, sqDeq_bits[1:0]; sqRedirectPtr{valid, bits.first_flag/second_flag/value[5:0]}; sqRecoverStall | 释放与恢复反馈 |
| `io_storeDataIn_0/1` | 输入 | 每路 valid, fuOpType[11:0], data[127:0], sqIdx[5:0] | 2 路 valid-only 数据写入 |
| `io_fromStoreUnit_storeAddrIn_0/1` | 输入 | 每路 valid, uop.sqIdx[5:0], uop.fuOpType[11:0], tlbMiss, vaddr[49:0], paddr[47:0], size[2:0], isHyper, isUnalign, cross16Byte, isLastRequest | 2 路 valid-only STA |
| `io_fromStoreUnit_storeAddrInRe_0/1` | 输入 | 每路 nc, mmio, memBackTypeMM, hasException, isLastRequest | STA 第二拍/重放属性（无 ready） |
| `io_fromStoreUnit_unalignQueueReq_0/1` | 输出 ready，输入 valid+bits | ready; valid; sqIdx{first_flag,second_flag,value[5:0]}; paddr[47:0] | 2 路 valid/ready |
| `io_writeToSbuffer_req_0/1` | 输入 ready，输出 valid+bits | ready; valid; vaddr[49:0], data[127:0], mask[15:0], addr[47:0], wline | 2 路 valid/ready；实际副作用仅在 valid&ready 握手 |
| `io_sbufferCtrl` | 输出 req，输入 resp | req.flush, req.forceWrite; resp.empty | 控制与空响应 |
| `io_toDCache` | req valid/ready，resp valid/ready | req.ready(in), req.valid/base.opcode[2:0]/address[63:0]; resp.ready(out), resp.valid/denied/corrupt(in) | 2 项 ready/valid 通道（CBO 请求） |
| `io_forward_0..2` | 3 路输入查询/输出响应 | s0Req{valid, vaddr[49:0], sqIdx(flags+value), size[2:0], loadWaitBit, loadWaitStrict, waitSqIdx(flags+value)}; s1Req.paddr[47:0], s1Kill; s2Resp{valid, forwardMask_0..15, forwardData_0..15[7:0], forwardInvalid, matchInvalid, addrInvalid(valid+bits), dataInvalid(valid+bits)} | s0/s1 输入，s2 响应；无 s1Resp 端口 |
| `io_toRob_mmioBusy` | 输出 | 1 | MMIO/uncache 状态忙指示 |
| `io_toUncacheBuffer` | req valid/ready，idResp/resp 输入 | req.ready(in), req.valid+bits{robIdx(flag/value[7:0]/isFormer), addr[47:0], vaddr[49:0], data[63:0], mask[7:0], id[6:0], nc, memBackTypeMM}; idResp.valid/is2lq(in); resp.valid(in) | NC/MMIO 请求；idResp 只有 is2lq，resp 只有 valid，无错误/ID 明细 |
| `io_writeBack` | 输入 ready，输出 valid+bits | ready; valid; robIdx(flag/value[7:0]/isFormer); exceptionVec_19; exceptionVec_7; debugInfo_isMMIO; debugInfo_isNCIO | valid/ready 写回 |
| `io_sqEmpty`, `io_sqFull` | 输出 | 各 1 | 队列空/满标志 |
| `io_toLoadQueue` | 输出 | stAddrReadySqPtr(flags+value[5:0]); stAddrReadyVec_0..63; stDataReadySqPtr(flags+value[5:0]); stDataReadyVec_0..63 | ready 指针与 64 位位图 |
| `io_exceptionInfo` | 输出 | valid; robIdx(flag/value[7:0]/isFormer); exceptionVec_19; exceptionVec_7; vaddr[63:0]; isHyper | 异常信息，仅导出部分字段 |
| `io_sqDeqPtr`, `io_physicalUpperSqIdx` | 输出 | 各为 flags+value[5:0] | PSQ 出队与物理上界指针 |
| `io_perf_0..11` | 输出 | 每路 6-bit | 顶层经 2 级寄存器输出的 perf 统计 |

### 2.3 关键时序关系（可由生成 RTL 直接定位）

- `io_sqEmpty = VirtualStoreQueue.io_empty & PhysicalStoreQueue.io_empty`（`StoreQueue.sv` 1266 行），不是任一单块为空。
- `io_sqDeqPtr`、`io_physicalUpperSqIdx` 直接来自 `PhysicalStoreQueue` 的 `deqPtrExt.head` 与 `physicalQueueUpper` 寄存器。
- `io_toLoadQueue_stAddrReadyVec_*`、`stDataReadyVec_*` 在 PSQ 中由 `GatedValidRegNext` 寄存器输出，较对应内部逐项有效状态晚一拍；而 `stAddrReadySqPtr`/`stDataReadySqPtr` 直接输出寄存器 `addrReadyPtr`/`dataReadyPtr`。核对应按稳定关系或按明确的一拍相位差进行。
- `io_toLsqEnqCtrl_sqDeq_valid/bits` 来自 PSQ 对 `DeqModule` 的 `sqDeqCnt` 的一拍寄存（`io_sqDeq_valid_REG`）；`DeqModule` 的 credit 余额在写 Sbuffer 实际握手后的下一拍才可用于后续出队。
- `io_forward_N_s2Resp_valid` 由 `s0Req.valid` 经 s1（受 `s1Kill` 影响）到 s2 两拍有效；`ForwardModule.sv` 中 `s2Resp.valid = s2Valid`。
- `VirtualStoreQueue` 的 `io_sqRecoverStall = (|state) | needCancelRegValid | redirectLastValidPtrValid | toPhysicalQueueRedirectValid`；恢复期间 `sqRedirectPtr` 与 `sqRecoverStall` 的精确相对拍数需在后续阶段用合法激励核对。
- `PhysicalStoreQueue` 的 `io_empty = (deqPtrExt.head == commitPtrExt.head) & (deqPtrExt.head == virtualStoreQueueRetiredPtr)`（RTL 15934 行）；`io_full = allowEnqueue_REG > 8'h80`（15935 行，`allowEnqueue_REG <= virtualValidCount`）。该 full 关系与 Scala 中 `allowEnqueue = RegNext(virtualValidCount) <= StoreQueueSize.U` 的表述存在基线/参数差异，参数定义缺失，保持 `open`。

## 3. 责任边界与合法输入域

本层责任（本 DUT 内）：

- 维护虚拟 store 队列与物理 store 队列的分配、顺序、retire/preCommit、redirect 恢复、写出与释放反馈，并暴露实际状态（empty/full/deqPtr/physicalUpperSqIdx/异常信息/ready 位图）。
- 接受合法的 dispatch、STA/STD、storeData、重定向、forward 查询、Unalign 请求、Sbuffer/DCache/UncacheBuffer/ROB 响应和背压输入，按真实握手与协议给出对应输出。
- 真实保留以下内部子块及其连接，不替换为 Python 模型：`VirtualStoreQueue`、`PhysicalStoreQueue`、`ForwardModule`、`DeqModule`、`EnterSbufferQueue`、`UnalignQueue`。

上层/外部承接（本 DUT 不负责证明）：

- 指令译码、ROB/backend 的合法发射与分配、外部发行账本对物理/虚拟容量的守恒；`StoreQueue` 顶层没有 `enq.canAccept` 或分配响应端口，上游 `LsqEnqCtrl`/backend 必须依据真实容量与恢复 stall 合法发射。
- LoadQueue 对 `stAddrReadyVec`/`stDataReadyVec`/forward 响应的实际消费与正确性；Cache、Sbuffer、UncacheBuffer、ROB 对请求/响应/写回的实际存储器副作用与最终可见性。
- `LsqEnqCtrl`、`ExceptionInfoGen`、`LsqWrapper`、`MemBlock` 的组合与系统级验证；本层不能替代 LoadQueue/LsqWrapper 验收。
- 内部未导出信号（例如 VSQ/PSQ 内部指针快照、内部寄存器、UnalignQueue 内部条目）不能作为独立 oracle；只使用公开端口和独立输入历史/协议构造预期。
- 环境假设（不扩成 DUT 功能点）：测试提供合法复位、在物理/虚拟容量及恢复许可范围内驱动 dispatch，STA/STD 仅使用低 6 位 slot 且由外部保证物理窗口与本代身份，同拍 dispatch 与 redirect 不作为普通生产者的合法流量，恢复期间不发射新 dispatch，所有 valid/ready 通道遵守稳定的 valid/payload 与公平背压假设。以上假设的具体来源目前仅来自验证侧文档，尚不能标为 confirmed。

合法输入域候选（来自 RTL 与验证侧整理文档，尚未取得独立设计 owner 资料确认，状态为 inferred/open，后续阶段需逐条核对 producer 编码与历史）：

| 行为族草案 | 候选语义与来源（均为工作区验证侧文档或生成 RTL，非 confirmed） | 本层责任 | 上层承接/未证明 | 状态 |
|---|---|---|---|---|
| SQ-CLK-RESET | 单时钟上升沿、异步高有效复位清控制状态；在途事务取消契约待确认（`StoreQueue.sv` 复位分支、`design__store-queue.md`） | 复位对 VSQ/PSQ 与输出可见端的控制状态效果 | 外部在途事务账本与复位的同步语义 | inferred/open |
| SQ-DISPATCH | 8 lane 稀疏分配、needAlloc 过滤、0/多 flow 紧凑 end 快照、每 uop reqNum/robIdx 记录（`StoreQueue.sv`、`VirtualStoreQueue.sv`、`design__store-queue.md`） | 接受合法 dispatch 并保持一致快照 | 上游 dispatch 合法性与容量约束由 LsqEnqCtrl/backend 承接；顶层无 canAccept/resp | inferred/open |
| SQ-PERMIT | ROB head preCommit 与 retired 边界驱动真实 PSQ，无许可不得提前写（`NewStoreQueue.scala`、`PhysicalStoreQueue.sv`、`design__store-queue.md`） | 许可与写出时序/边界 | ROB 退休状态由外部 ROB 提供 | inferred |
| SQ-RETIRE | VSQ 普通先退休与 PSQ 未写出并存时 empty 仍为 false，旧数据保持至真实 fire（`StoreQueue.sv`、`PhysicalStoreQueue.sv`、`design__store-queue.md`） | 退休/empty/数据生命周期 | 真实消费由下游 Sbuffer/Cache/Uncache 承接 | inferred |
| SQ-CREDIT | 多 flow uop 需最后 flow 释放才退休，无提前释放/重复完成；Sbuffer credit 只属于普通完整 store（`DeqModule.sv`、`EnterSbufferQueue.sv`、`NewStoreQueue.scala` 注释） | 释放前缀与信用/完成关系 | 下游消费反馈（sqDeq）由真实握手提供 | inferred |
| SQ-READY | STA/STD 先后、洞/重试、前缀跨物理窗口推进，ready 指针/位图与 UID 历史一致（`PhysicalStoreQueue.sv`、`design__store-queue.md`） | 输出到 LoadQueue 的 ready 状态 | LoadQueue 对 ready 的消费由上层承接 | inferred |
| SQ-WRITE | 两入口/全槽/四圈，size/offset/跨 word/line/page 的原 PA 字节、第二页、wline 与真实消费（`DeqModule.sv`、`EnterSbufferQueue.sv`、`UnalignQueue.sv`） | Sbuffer/DCache 写请求内容与地址/掩码 | 外部存储器的实际写入一致性与页面可见性未在本层闭合 | inferred/open |
| SQ-FORWARD | 三 load 阶段、最年轻候选、缺数据/地址与等待，原值或重放及 PA 来源安全（`ForwardModule.sv`、`NewStoreQueue.scala` 注释、`design__store-queue.md`） | forward s0/s1/s2 响应与 invalid 标记 | LoadQueue 的采用/重放最终行为由上层承接 | inferred |
| SQ-SPECIAL | NC/IO、四类 CBO、请求/响应/WB 背压与异常，请求只回应一次且错误保持到实际 fire（`DeqModule.sv`、`design__store-queue.md`） | Uncache/DCache/CBO 请求响应、writeBack、exceptionInfo | 总线/UncacheBuffer/ROB 承认与异常汇聚由上层承接；Uncache 响应错误/ID 字段缺失 | inferred/open |
| SQ-ZERO | 老普通项驻留下级时再处理 CBO.zero，需真实消费自己的零写后才 WB/释放（`DeqModule.sv` cboState、`design__store-queue.md`） | CBO zero 写出与释放顺序 | 下游真实消费确认由 Sbuffer/DCache 承接 | inferred |
| SQ-RECOVER | 合法前拍 dispatch、idle/release/walk、幸存/取消，真实 sqRedirectPtr、无 ghost、取消后复用完成（`VirtualStoreQueue.sv`、`PhysicalStoreQueue.sv`、`UnalignQueue.sv`、`design__store-queue.md`） | redirect 恢复、指针与残留项行为 | 上游恢复 stall 与重发 UID 约束由外部账本承接；精确 level/isFormer 语义与状态拍数待确认 | inferred/open |
| SQ-CAPACITY | 64 物理发行与 128 虚拟 flow 占用、full/forceWrite，无越代发行且公平排空全部 UID（`PhysicalStoreQueue.sv`、`VirtualStoreQueue.sv`、`design__store-queue.md`） | full/forceWrite/容量边界响应 | 上游发行账本与公平性假设由环境承接；参数与 full 阈值冲突 open | open |
| SQ-CONCURRENT | 固定种子乱序执行与写出/forward/总线/恢复并发，独立 UID 守恒与公平排空（`design__store-queue.md` 验证侧合同） | 并发下的输出一致性与完成义务 | 刺激由合法 producer 编码构造，不由模型内部决定 | inferred/open |
| SQ-FAULT | 源码断言/失败域在真实 VSQ 约束下重新检查；可达则保留普通 FAIL，不可达须给上游证据（`NewStoreQueue.scala` XSError、生成 RTL 无断言） | 可观察失败行为与反例证据 | 上游不可达证明需独立 producer/合同依据；生成 RTL 未保留断言输出 | open |

## 4. 观察点精度与未证明义务（规格—源码—端口三向核对）

对照独立语义需求、源码读写者（`VirtualStoreQueue.sv`、`PhysicalStoreQueue.sv`、`DeqModule.sv`、`EnterSbufferQueue.sv`、`UnalignQueue.sv`、`ForwardModule.sv`）与实际导出端口（`StoreQueue.sv` 第 46–568 行），以下字段/行为存在端口裁剪或间接观察：

| id | 字段/行为 | 内部语义宽度/位置 | 实际导出端口 | 消费者需要/判断 | 关闭条件 | 承接层 | 对结论的影响 |
|---|---|---|---|---|---|---|---|
| OBS-ENQ-ACCEPT | dispatch 接受、物理/虚拟分配响应、每 uop 记录（reqNum、robIdx、reqEndPtr 快照） | VSQ 128 项 `dataEntries_*`/`snapshotQueue_*`/`ctrlEntries_*`；5-bit reqNum、ROB 10-bit、SqPtr 8-bit；`LSQWrapper.scala` 期望 `enq.canAccept`/`enq.resp` | 无 `enq.canAccept`/`enq.resp` 顶层端口；仅有下游输出、`sqRedirectPtr`、`sqEmpty`/`sqFull`、`sqDeqPtr`、`physicalUpperSqIdx` | 未证明：无法直接断言 dispatch 是否被接受，只能由外部账本与下游效果推断 | 取得独立 dispatch/LsqEnqCtrl 合同或上层导出分配响应；版本对齐后核对 `enq` 端口 | LsqEnqCtrl / LsqWrapper / backend | 不能让“未观察到下游输出”冒充“dispatch 已接受”；需合法 ledger 与完成义务 |
| OBS-PSQ-ENTRY | 物理槽 addrValid/dataValid/committed/handleFinish/waitStoreS2/cross16Byte/isCbo/prefetch/vecInactive/hasException | PSQ 64 项 `ctrlEntries_*`/`dataEntries_*`；`prefetch` 源码字段存在，生成 RTL 无 `cacheMiss` 输入、输出写请求也无 prefetch；`vecInactive` 在生成 RTL 中多处固定接 0 | 只导出派生 ready 位图/指针、writeToSbuffer、writeBack、exceptionInfo；无逐项状态/无 prefetch、无 vecInactive 独立端口 | 未证明/间接：逐项内部状态不能直接比较；prefetch 被裁剪，vecInactive 成为常量，不能当作动态功能已测 | 逐项行为只能通过公开输出与输入历史核对；若 prefetch/vecInactive 是必需功能，需独立合同与导出 | Sbuffer/DCache 上层或验证环境 | 不得把内部逐项状态或常量 vecInactive 当作已确认功能；prefetch 当前不可验证 |
| OBS-EXC-META | 异常信息完整字段：robIdx、exceptionVec、vaddr、gpaddr、isForVSnonLeafPTE、vaNeedExt、uopIdx、vl、vstart、isHyper | 源码 `MemExceptionInfo`/DeqModule 输出；生成顶层仅导出 valid、robIdx、exceptionVec_19/7、vaddr[63:0]（由 50-bit vaddr 高位补零）、isHyper | `io_exceptionInfo_*` 仅上述字段；缺少 gpaddr、vector 元数据、vaNeedExt、isForVSnonLeafPTE、uopIdx/vl/vstart | 消费者（ExceptionInfoGen/ROB）可能需要但端口装不下 | 取得 ExceptionInfoGen/ROB 的消费字段合同，确认只依赖已导出子集或要求导出/上层补齐 | ExceptionInfoGen / MemBlock | 本层不能证明异常向量字段/GPAddr/原因元数据正确；只能核对已导出位 |
| OBS-WB-META | writeBack 的 MemToRob 完整字段（trigger、isRVC、sqIdx、debugInfo 等） | 源码 `MemToRob`；生成顶层只导出 robIdx、exceptionVec_19/7、debugInfo_isMMIO/isNCIO | `io_writeBack_bits_*` 仅上述；其余字段在 RTL 中未连接/裁剪（部分 DontCare） | 未证明；非本层必需字段不能假造 | 取得 ROB 写回合同；必需字段缺失时记录导出需求或上层承接 | ROB / 上层 | 不能声称完整 MemToRob 字段已核对 |
| OBS-UNCACHE-RESP | UncacheBuffer idResp 的 mid/nc 匹配、resp 的 corrupt/denied 错误 | 源码 DeqModule 校验 idResp.bits.mid/nc 并读取 resp.corrupt/denied；生成 DeqModule 端口仅 `idResp_valid/is2lq` 与 `resp_valid`，无 mid/nc/corrupt/denied；RTL 415–424 行只从 DCache resp 捕获 corrupt/denied | 只有 `io_toUncacheBuffer_idResp_valid`、`..._is2lq`、`..._resp_valid` | 未证明/缺陷候选：NC/MMIO 的响应错误和 ID 匹配不可观察；不能以现有端口证明正确 | 取得 UncacheBuffer 接口合同并确认错误/ID 字段是否需要导出；如为必要功能需上层承接或记录缺口 | UncacheBuffer / LsqWrapper 仲裁 | 不能把“无 Uncache 错误字段”当成不适用；NC/MMIO 错误注入无法在本层完成 |
| OBS-FWD-PERF | ForwardModule perf 字段（perfMdpAddrValid/Strict/Hit、perfWaitStoreRetired）与内部候选向量 | 源码 ForwardModule 中为 perf/debug；生成顶层只导出 s2Resp 核心字段与 invalid 标志，无 perf 字段 | `io_forward_*_s2Resp` 无 perf 字段 | 未证明/可选：perf 不是功能正确性 oracle | 若需 perf 验证，取得 perf 定义与导出；否则在报告中列为未观察非功能项 | perf 监控/上层 | 不能以内部 perf 向量代替功能断言 |
| OBS-UQ-INTERNAL | UnalignQueue 内部条目 paddrHigh/sqIdx、allocated、forwardValid、enq/deq 指针 | `UnalignQueue.sv` 2 项；经 `unalignQueueReq_ready`、writeToSbuffer 第二页、forward 响应间接可见 | 无内部条目/forwardValid 顶层端口 | 间接观察；逐项 enq/cancel/deq 只能由外部请求与下游输出推断 | 需用合法 STA/redirect 历史核对 ready/fire、第二页 PA 与 forward 效应；如需直接观察需导出 | PSQ/ForwardModule（内部）/上层 | 内部状态不可直接作为 oracle；不能只靠 ready 断言判断取消正确 |
| OBS-CAP-FULL | 容量占用、`allowEnqueue`、full 阈值 | PSQ `virtualValidCount`/`validCount`/`allowEnqueue_REG`；RTL `io_full = allowEnqueue_REG > 8'h80`；Scala 为 `RegNext(virtualValidCount) <= StoreQueueSize.U` | 仅 1-bit `io_sqFull` 与 1-bit `io_sqEmpty`；无占用计数/物理窗口状态导出 | open：full 的确切参数边界与 64/128 容量未确认 | 取得 `Parameters.scala`/DefaultConfig 及独立容量合同，核对 SqPtr flags 与阈值 | LsqEnqCtrl / 上层发行账本 | 49–128 附近容量边界不能用猜测定论 |
| OBS-PERF | `io_perf_0..11` 6-bit | 顶层两级寄存器延迟输出 PSQ 事件计数；事件定义未独立给出 | `io_perf_*` | 间接/可选；不能作为功能 oracle | 提供 perf 定义与独立期望后才能用于验证 | perf 监控/上层 | 不以 perf 数值证明功能通过 |
| OBS-PAYLOAD-INIT | 未复位 payload/data 寄存器 | PSQ `dataEntries_*`、VSQ 部分 `dataEntries_*`/`snapshotQueue_*` 无复位值 | 未导出内部 payload；只能通过写出/forward 间接观察 | 环境假设/未验证：不得比较未写入 payload | 在合法前态写入后才观察；复位后输出缓存的清理由独立复位合同界定 | 验证环境/上层协议 | 避免对 don't-care 误报，但也不能把未初始化值当有效数据 |
| OBS-ASSERTIONS | 源码 XSError/assert 检查（如 NC 不跨 16B、Sbuffer 端口前缀火、credit 不欠账、指针越界、double deq 等） | `NewStoreQueue.scala` 多处 `XSError`/`assert`（部分 debugEn）；生成 SV 中没有 `assert`/`assume`/`cover`（仅 header/initial 块） | 无断言输出或错误端口；只有异常信息/写回异常位 | 未证明：不能依赖生成 RTL 自检；需验证环境在公开端口侧重建协议/不变量检查 | 对每条合法域与不变量用独立 checker 在公开端口核对；非法域须给 producer 证据或列残余 | 验证环境 / 静态审阅 | 源码断言存在不等于产物保留，不能据此宣称已检查 |
| OBS-ENVROOT | 顶层 stdout/常量输入、WFI/hartId 相关行为 | 生成顶层无 `hartId`、`wfi` 端口；`NewStoreQueue.scala` 中 `io.wfi.wfiSafe := true.B` 被裁剪 | 无对应端口 | 裁剪项；不属于本顶层可观察功能 | 如需要 WFI/hartId 语义，核对所属上层封装与独立合同，不能假设此端口存在 | LsqWrapper/MemBlock/上层 | 不能在测试中引用不存在的端口或伪造 wfi 行为 |

此外，`StoreQueue/LSQWrapper.scala` 与生成端口的上述差异（`enq` 响应、`storeAddrInRe.cacheMiss`、`physicalStoreQueueFull`、`wfi`/`hartId`）是版本核对项，不等同于本 DUT 新增功能点；后续阶段以 `input_inventory.json` 的生成 RTL 哈希与真实端口构建，并把版本差异保留在风险和残余中。

## 5. 主要风险与待确认项

| 风险/缺口 | 影响 | 当前状态与所需输入 | 建议关闭动作 |
|---|---|---|---|
| 没有登记独立输入文档（`documents: {}`），设计依据来自 RTL 与验证侧整理文档 | expected 可能同源于 RTL/旧文档，无法以 independent oracle 证明正确性；不能伪造 confirmed 要求 | open；需用户/设计负责人提供独立规格、接口合同、参数定义并登记 `ut_documents` 后重新盘点 | 提供独立设计资料并重启/重新 inspect；在此之前按 inferred/open 推导并在报告中披露 |
| 上游 commit 与 DefaultConfig 参数定义缺失，工作区文档与 Scala 引用多个基线；Scala 期望端口与生成 RTL 不一致 | 构建/行为复现身份不明确，full 阈值、容量与端口语义无法确认 | open；需提供对应 commit 的 `Parameters.scala`/配置与基线说明 | 由负责人确认唯一基线、参数与生成配方并核对输入哈希；对齐 `LSQWrapper`/`StoreQueue` 端口差异 |
| `io_sqFull` 的 RTL 表达式 `allowEnqueue_REG > 8'h80` 与 Scala `allowEnqueue = RegNext(virtualValidCount) <= StoreQueueSize.U` 表述/阈值需对齐 | 容量边界与 full/allowEnqueue 行为可能被错误建模 | open；缺失 `StoreQueueSize`/SqPtr flags 参数定义 | 取得参数与独立容量合同；针对 63/64/127/128 边界做合法前态实验并核对实际端口 |
| 顶层 183 输入/338 输出、7 个联锁 SV 子块与 valid-only dispatch，外部发行账本无 ready/canAccept 直接端口 | 非法激励可能制造端口压力或不可达历史，产生假 FAIL 或伪覆盖；内部状态不可直接观察 | open/inferred；需按真实 producer 编码和外部容量/恢复合同构造合法前态 | 后续阶段逐项建立合法输入域与可观察性表，必要时请上层承接缺失观察 |
| 未导出字段：UncacheBuffer 响应错误/ID、异常信息部分字段、writeBack 部分字段、prefetch、vector 元数据、内部断言 | 相关正确性不能在本层证明；不能把端口现状当作要求或已通过 | open；见第 4 节 OBS-* 表；需消费者合同/上层承接 | 逐项取得消费者字段合同或上层导出；在验证规格保留残余与关闭条件 |
| 尚未登记 `ut_native_build_recipe`，尚无本工程构建回执与运行证据 | 不能引用历史 PASS/FAIL，不能声称已验证；构建参数需真实核对 | pending build；需以 `BuildToffeeDUT` 对真实 RTL 构建并保留结果 | DUT 创建阶段构建并核对顶层/文件清单/仿真器/构建证据 |
| 验证侧文档记录历史 FAIL/已知缺口（credits 年龄前缀、NC/CBO/dcache 错误、跨页第二页可见性等） | 容易误把旧文档或局部覆盖当成本轮结论；已知语义缺口可能阻塞验收 | 仅作风险线索，不作本轮证据；需按本工程真实运行重新判定 | 后续阶段保留真实 FAIL，逐项归因并区分范围外/残余；把历史线索映射到本规格 FC/CK 后逐项验证 |
| 验证侧文档已知缺口：向量首次路由（NMIX-INSTR）能否以向量形式发起未证明 | 向量形态的 dispatch/store 编码可达性无独立 producer 证据，可能影响多 flow 场景的合法域定义 | open；见 `StoreQueue/design__README.md` §4 与 `StoreQueue/verification__README.md` §4；需上游 producer 合同 | 取得独立 producer 证据后定义合法向量 store 场景；此前不将向量形态当作已证明可达 |
| 验证侧文档已知缺口：segmented vector store + AMO 组合 | 组合行为责任可能跨 StoreQueue 与 MemBlock/AMO，未在本层闭合 | open；见 `StoreQueue/verification__README.md` §4；需确认是否属本 DUT 范围及承接层 | 明确 AMO/LR/SC 出域边界与 segmented vector store 组合的承接/关闭条件 |
| 验证侧文档已知缺口：deq credit 类型、CBO TLB miss | credit 类型语义与 CBO 在 TLB miss 下的行为缺少独立合同，可能影响 FC-CREDIT-PREFIX 与 FC-SPECIAL-CBO 判据 | open；见 `StoreQueue/verification__README.md` §4；需 deq credit/CBO TLB miss 合同 | 取得合同后补 FC/CK 与场景；当前对应边界保持 inferred/open |
| 验证侧文档已知缺口：跨页第二页在 UQ 释放后的整核可见性（IWL-UQ-SECOND-PAGE）未证明 | 本层只能验证第二页写请求内容与 PA 来源，不能证明释放后整核可见性 | open；见 `StoreQueue/design__README.md` §4；下游 Sbuffer/DCache/上层承接 | 在验证规格保留残余，并核对第二页请求内容与真实 fire；可见性由上层承接 |
| 接口边界压力项 LQU-MMIO-IF-001、VSQ-REDIR-IF-001 不作为正常 ROB/Backend 流量可达 | 仅证明声明的接口压力，不能扩大为合法生产者可达或正常功能反例 | open/inferred；见 `StoreQueue/design__README.md` §4 | 在 FC-LEGAL-DOMAIN/CK-LEGAL-DOMAIN 中把越域探针与正常功能 FAIL 分开 |
| `io_perf_*`、`forceWrite` 阈值（RTL `validCnt > 8'h3B` / `> 8'h36` 保持）缺少独立定义 | perf 数值与 forceWrite 边界不能作为功能 oracle 或精确参数断言 | open；需 perf/阈值参数合同 | 后续只把公开行为与非精确阈值作为风险标注，直到取得独立定义 |

## 6. 覆盖目标

- 功能覆盖目标：对每个后续确认的 FC 需求及具有 `planned` 矩阵单元的 CK，必须有合法激励入口、真实采样沿、独立 oracle 与实际比较；正式覆盖组按 `guide_doc/ut_coverage.md` 默认 100% 目标核对（任务另有约定时按约定组目标），不得通过删 bin、降低 goal、缩小交叉、扩大排除或把预期值当实测来取得绿色。
- 覆盖采样口径分别记录：实际激励/接受、独立预期、DUT 实测、比较事件；区分未驱动、未接受、未观察与未比较。自检覆盖组与正式组隔离，`weight=0` 仅用于诊断，不提供达标命中。
- 行为覆盖计划：按第 3 节候选族覆盖 reset、dispatch（8 lane 稀疏/needAlloc/多 flow end）、preCommit/retired、retire/empty、credit 释放前缀、ready 指针/位图、Sbuffer/DCache 写内容与字节/跨页、forward 三阶段与最年轻候选、NC/IO/CBO 特殊流、CBO zero、redirect 恢复、容量/full、并发与可观察故障情形；每条后续以 confirmed 需求和场景矩阵为准，不把本计划表当成已完成覆盖。
- 原生覆盖目标：当前配置 `ut_line_coverage=true`，Verilator 需采集行/分支/翻转；默认阈值 line 99%、branch 99%、toggle 90%。任何必验零点保持 `gap`，只有有独立依据且属于非必验的项目才可登记 `justified/optional`；缺采集数据、未复核或必验 gap 阻止覆盖验收。覆盖缺口需区分缺要求、缺用例、缺观察和有依据不适用，并回馈到规格或用例。
- 覆盖目标不是“所有指标 100%”的同义词；若 RTL/端口/上层责任造成不可达或不可观察，必须保留原始计数与逐项理由，不能用残余登记冒充硬件通过。

## 7. 退出条件与两种交付

本工程区分两类交付，报告中必须明确当前属于哪一类，不得混写：

1. **硬件通过交付（严格验收）**：仅当以下条件全部满足才可声明本 DUT 硬件验证通过——所有 confirmed 需求都有适用 active 场景与逐项处置；所有 `planned` 矩阵单元在真实 DUT 上通过 `ut_check` 使用独立答案实际比较；无 FAIL/ERROR/XPASS/SKIP/UNCERTAIN/INCOMPLETE 的未处置节点；验证设施（fixture/env/model/监控/比较/覆盖）自检通过；当前原生构建证据与输入/配方一致；正式功能覆盖达到约定目标；原生行/分支/翻转达到阈值或有独立依据的 justified 不适用项；失败证据、原始波形、nodeid、run 与覆盖产物可追溯；文档与结果一致且未把未验证项标为 PASS。
2. **带未完成范围披露的报告交付**：本轮允许在缺少独立规格或无法关闭全部范围时提交报告，但必须如实区分已运行通过、已运行失败、尚未运行/待测、范围外/上层承接、依据不足与残余缺口；保留真实 FAIL/FAIL 根因或 unconfirmed 分类、不得 xfail/skip/删断言掩盖失败，不宣称硬件通过；报告需列明缺失资料、所需外部动作、影响与复现证据位置。报告交付不等于硬件通过，也不代表问题已关闭。

当前阶段仅完成输入盘点、DUT 功能与端口理解；尚未构建、尚未运行任何测试、未产生覆盖或缺陷结论；不得声称任何功能已通过。所有要求因缺少独立资料而标记为 `inferred` 或 `open`，不得自行假设为 `confirmed`，也不以本规格替代后续动态证据。

## 8. 结构化合同

```yaml
kind: design
dut: StoreQueue
behavior_groups:
- id: FG-CLK-RESET
  behavior: 单时钟上升沿、异步高有效复位与合法接口输入域边界
  source: StoreQueue/StoreQueue.sv#L46-L568
  responsibility: 本层 StoreQueue 的复位/端口/合法域；上游发行账本与复位同步由 LsqEnqCtrl/backend 承接
  requirements:
  - FC-CLK-RESET
  - FC-LEGAL-DOMAIN
- id: FG-DISPATCH
  behavior: 8 lane 稀疏 dispatch、needAlloc 过滤、紧凑 end 快照与多 flow 分配
  source: StoreQueue/VirtualStoreQueue.sv#enq
  responsibility: 本层 VSQ 分配与快照；dispatch 合法性和容量由上游承接，顶层无 enq 响应端口
  requirements:
  - FC-DISPATCH-LANES
  - FC-DISPATCH-MULTIFLOW
- id: FG-PERMIT
  behavior: ROB head preCommit/retired 许可与普通/特殊项提交边界
  source: StoreQueue/PhysicalStoreQueue.sv#commit
  responsibility: 本层 PSQ 许可与提交；ROB 退休状态由外部 ROB 提供
  requirements:
  - FC-PERMIT-COMMIT
  - FC-PERMIT-SPECIAL
- id: FG-RETIRE
  behavior: 退休、empty 与真实副作用生命周期、每 UID 恰好完成一次
  source: StoreQueue/StoreQueue.sv#L1266
  responsibility: 本层 VSQ/PSQ 退休闭环；下游实际消费由 Sbuffer/Cache/Uncache 承接
  requirements:
  - FC-RETIRE-EMPTY
  - FC-RETIRE-ONCE
- id: FG-CREDIT
  behavior: Sbuffer credit 语义、连续前缀出队与多 flow 释放反馈
  source: StoreQueue/DeqModule.sv#credit
  responsibility: 本层出队反馈与信用；下游握手提供真实消费依据
  requirements:
  - FC-CREDIT-PREFIX
  - FC-CREDIT-MULTI
- id: FG-READY
  behavior: STA/STD 顺序、洞/重试与 LoadQueue ready 指针/位图
  source: StoreQueue/PhysicalStoreQueue.sv#ready
  responsibility: 本层 ready 状态输出；LoadQueue 对 ready 的消费由上层承接
  requirements:
  - FC-READY-STA
  - FC-READY-VEC
- id: FG-WRITE
  behavior: Sbuffer 写请求内容、跨 16B/跨页拆分与 UnalignQueue
  source: StoreQueue/DeqModule.sv#split
  responsibility: 本层写请求与第二页 PA 选择；外部存储器实际写入与页面可见性未在本层闭合
  requirements:
  - FC-WRITE-SBUF
  - FC-WRITE-SPLIT
  - FC-WRITE-UQ
- id: FG-FORWARD
  behavior: 三阶段 Load forward 查询、最年轻匹配、数据/掩码输出与 PA 安全
  source: StoreQueue/ForwardModule.sv#match
  responsibility: 本层 forward 响应与 invalid 标记；LoadQueue 采用/重放最终行为由上层承接
  requirements:
  - FC-FWD-PIPE
  - FC-FWD-MATCH
  - FC-FWD-OUT
- id: FG-SPECIAL
  behavior: NC/IO/CBO 请求响应写回、异常与写回背压
  source: StoreQueue/DeqModule.sv#uncache
  responsibility: 本层 Uncache/DCache/CBO 流程与写回；Uncache 错误/ID 及空字段由上层承接或构成观察缺口
  requirements:
  - FC-SPECIAL-NC
  - FC-SPECIAL-CBO
  - FC-SPECIAL-EXC
  - FC-SPECIAL-WB
- id: FG-ZERO
  behavior: CBO.zero 写零、Sbuffer flush drain 与释放顺序
  source: StoreQueue/DeqModule.sv#cbo-zero
  responsibility: 本层 zero 写出与释放顺序；下游 Sbuffer 真实消费确认由 Sbuffer/DCache 承接
  requirements:
  - FC-ZERO-SEQ
- id: FG-RECOVER
  behavior: redirect 恢复状态机、取消后缀、sqRedirectPtr/stall 与槽复用
  source: StoreQueue/VirtualStoreQueue.sv#redirect
  responsibility: 本层 VSQ/PSQ/UnalignQueue 取消与复用；上游恢复 stall/重发账本与精确协议由外部合同承接
  requirements:
  - FC-RECOVER-PROTO
  - FC-RECOVER-REUSE
  - FC-RECOVER-UQ
- id: FG-CAPACITY
  behavior: 物理/虚拟容量、full/empty、forceWrite 与有界排空
  source: StoreQueue/PhysicalStoreQueue.sv#L15934-L15935
  responsibility: 本层 full/empty 与占用响应；参数、公平性和外部发行账本由环境/上层承接
  requirements:
  - FC-CAP-FULL
  - FC-CAP-DRAIN
- id: FG-CONCURRENT
  behavior: 合法并发混合流身份守恒与可观察故障/非法域分类
  source: StoreQueue/design__store-queue.md#SQ-CONCURRENT
  responsibility: 本层公开输出一致性；刺激合法性、公平性与不可达证明由验证环境和上游合同承接
  requirements:
  - FC-CONCURRENT
  - FC-FAULT
requirements:
- id: FC-CLK-RESET
  statement: 在单 clock 上升沿与异步高有效 reset 下，reset 清零 VSQ/PSQ 控制、指针、allocated/committed、状态机、信用计数与输出有效寄存器；reset 后不得泄漏旧事务的写/响应/写回输出，未写入
    payload 不视为有效数据。
  precondition: clock 持续运行；reset 按合法宽度在空/活动前态施加并释放；输入在 reset 后按合法域驱动，未写入 payload 不作比较。
  observation: reset 期间及释放后逐拍观察 io_sqEmpty、io_sqFull、io_sqDeqPtr、io_physicalUpperSqIdx、io_toLsqEnqCtrl_sqRecoverStall、io_writeToSbuffer_req_*、io_toUncacheBuffer_req_*、io_toDCache_req_*、io_writeBack、io_forward_*_s2Resp、io_toLoadQueue_*，以及复位后新
    UID 的完成情况。
  timing: reset 异步清控制状态；释放后至少一个上升沿进入稳定合法初态；旧事务输出自 reset 生效后不得再产生。
  source: StoreQueue/design__store-queue.md#SQ-RESET
  basis: inferred
  next_action: 取得独立复位合同，确认 reset 极性/最短宽度、在途事务取消与外部账本同步语义，再逐项核对复位窗口输出。
- id: FC-LEGAL-DOMAIN
  statement: 本层功能承诺只在合法输入域成立：8 lane dispatch 遵守物理/虚拟容量与恢复许可；STA/STD 仅使用低 6 位 slot 且由外部保证物理窗口与本代身份；同拍 dispatch 与 redirect 不作为正常流量，允许前拍
    dispatch 与下一拍 redirect 相遇；恢复期间不新 dispatch；valid/ready 输入遵守稳定有效与公平背压。越域端口压力不作为正常功能反例。
  precondition: 上游 LsqEnqCtrl/backend/StoreUnit/ROB/LoadQueue 按独立合同驱动接口；无越域/越代/非法字段组合。
  observation: 逐拍记录实际输入历史（dispatch/redirect/STA/STD/响应/背压）与 DUT 公开输出，并用环境账本标注合法域边界。
  timing: 每拍输入历史需满足当时容量、恢复 stall、物理窗口与握手稳定性。
  source: StoreQueue/design__store-queue.md#1-实际端口与输入合同
  basis: open
  next_action: 缺少独立 producer/backend/ROB/StoreUnit 合同与参数定义；需取得后核对 producer 编码、容量/恢复互斥和合法域边界，才能转为 confirmed。
- id: FC-DISPATCH-LANES
  statement: 在 !redirect_valid 且 allowEnqueue 为真时，8 路 io_enq_req_0..7 中 valid&needAlloc 的 lane 按 lane 顺序压缩分配到虚拟队列，每项保存 numLsElem、robIdx、reqEndPtr
    快照；valid=0 或 needAlloc=0 的 lane 忽略；allowEnqueue=0 或 redirect_valid 时不入队。
  precondition: 合法 dispatch 前态与外部容量/恢复许可；ROB/end 指针合法；同拍无正常 redirect。
  observation: 顶层无 enq.canAccept/resp 端口；通过后续物理条目写入/写出/释放、sqRedirectPtr、physicalUpperSqIdx、sqEmpty/sqFull 与外部 UID 账本间接观察。
  timing: 接受发生在时钟上升沿，新虚拟条目下一拍生效；redirect_valid 当拍不入队。
  source: StoreQueue/VirtualStoreQueue.sv#enq
  basis: inferred
  next_action: 取得独立 dispatch 合同并对齐 LSQWrapper/生成 RTL 的 enq 端口版本，确认接受反馈与 needAlloc/reqEndPtr 合法编码。
- id: FC-DISPATCH-MULTIFLOW
  statement: 一个虚拟 uop 可对应 numLsElem(0..16) 个物理 flow，共享 ROB 身份与 reqEndPtr 排他终点；零 flow 不占物理槽，多 flow 的物理槽连续分布并按 flow 顺序执行；只有最后
    flow 真实释放后该虚拟 uop 才由 PSQ 释放反馈退休。
  precondition: 合法 numLsElem 与 reqEndPtr 范围；外部账本不越代分配；dispatch 在容量内。
  observation: 写出/释放/empty/sqDeqPtr/sqDeq 与外部按 uop/flow 绑定的 UID 账本；无直接 flow 快照端口。
  timing: 分配到的物理 flow 下一拍起可接收 STA/STD；最后 flow 完成反馈后虚拟项才释放。
  source: StoreQueue/design__store-queue.md#SQ-CREDIT
  basis: inferred
  next_action: 取得独立多 flow 分配/释放合同与参数（SQ Multiple/SnapshotInterval），确认 end 排他语义和最后 flow 判定边界。
- id: FC-PERMIT-COMMIT
  statement: PSQ 条目仅在 addr/data 有效、无异常、非 waitStoreS2 且位于 VSQ preCommitPtr（valid）或 retiredPtr 之前/覆盖范围内时才可置 committed；commitPtr
    每拍最多按连续前缀推进 4 项；未获许可或未就绪条目不得写出到 Sbuffer/Uncache/DCache，也不得被释放。
  precondition: VSQ 产生合法 preCommitPtr/retiredPtr，ROB 提供合法 robHeadPtr；PSQ 条目已按 STA/STD 写入。
  observation: io_toLsqEnqCtrl_sqDeq/sqDeqPtr、writeToSbuffer/toUncacheBuffer req valid、writeBack、sqEmpty 与外部完成账本；内部 committed/allValid
    不可直接观察。
  timing: preCommit/retired 指针经寄存器进入 PSQ；commit 条件在时钟沿更新，未许可条目在后续拍才能被 dequeue。
  source: StoreQueue/PhysicalStoreQueue.sv#commit
  basis: inferred
  next_action: 取得独立 ROB 退休/preCommit 与 PSQ 许可合同，确认普通/特殊条目许可边界和 commit 宽度。
- id: FC-PERMIT-SPECIAL
  statement: 普通 cacheable store 与 NC/MMIO/CBO 特殊项分离处理：普通项 committed 后可写 Sbuffer；NC/MMIO/CBO 仅在 ROB head 许可且满足各自状态机条件时发请求/写回，不得因普通项提前退休而提前消费特殊项；writeBack
    仅在响应完成后产生。
  precondition: 合法 ROB head 与 VSQ retired/preCommit 边界；memoryType/cboType 合法。
  observation: 各请求 valid/ready 与 writeBack/exceptionInfo；外部 ROB/Uncache/DCache 响应；sqDeqPtr。
  timing: 特殊项按状态机拍数推进；仅在真实请求/响应/写回 handshake 后推进完成。
  source: StoreQueue/DeqModule.sv#fsm
  basis: inferred
  next_action: 取得独立特殊 store/CBO 语义合同与 UncacheBuffer 接口合同，确认 ROB head 与 retired 许可差异。
- id: FC-RETIRE-EMPTY
  statement: io_sqEmpty 仅在 VSQ 空且 PSQ deqPtrExt.head == commitPtrExt.head == virtualStoreQueueRetiredPtr 时为真；VSQ 普通先退休而 PSQ
    尚未写出的中间态 sqEmpty 必须保持 false；未实际 fire 的旧条目 data/byteMask/paddr 必须保持，不得被复用槽覆盖。
  precondition: 合法 reset 后状态；存在普通/特殊条目与下游背压。
  observation: io_sqEmpty、io_sqDeqPtr、io_physicalUpperSqIdx、writeToSbuffer/toUncacheBuffer/writeBack 实际 handshake 与 payload。
  timing: empty 为各寄存指针与虚拟状态的组合结果；真实消费 fire 后下一拍相关指针更新，empty 随之变化。
  source: StoreQueue/StoreQueue.sv#L1266
  basis: inferred
  next_action: 取得独立 empty/数据生命周期合同，确认中间态语义与外部下游可见性要求。
- id: FC-RETIRE-ONCE
  statement: 每个被接受的 store flow 只能在真实下游 handshake 上完成一次：普通项恰好一次 Sbuffer 完成义务（跨 16B 为有序两段但一次完成）、NC/MMIO 恰好一次 req/响应/WB、CBO 恰好一次状态机/WB；不得重复释放、重复写、重复写回，也不得因
    redirect 复活已取消项。
  precondition: 合法输入历史与握手；下游背压任意但公平；窗口内无意外 reset。
  observation: 所有输出 handshake 的逐 UID 计数、writeToSbuffer/toUncacheBuffer/toDCache/writeBack、sqDeq/sqDeqPtr、exceptionInfo、forward
    输出；外部 UID 账本。
  timing: 每个 flow 在其完成 handshake 拍记账；后续拍不得再次完成同一 UID。
  source: StoreQueue/design__store-queue.md#2-独立参考采样和完成
  basis: inferred
  next_action: 取得独立完成/副作用合同并建立逐 UID 对账账本，确认取消与 completion 的分类边界。
- id: FC-CREDIT-PREFIX
  statement: Sbuffer credit 只属于完整普通 cacheable store；credit 在写请求真实 fire 到 Sbuffer 后产生（跨 16B 仅尾段接受时产生 1 个），在普通项 dequeue 时消耗；NC/MMIO/CBO/vecInactive
    不消耗 Sbuffer credit，可由各自完成条件出队；只有连续 ready 前缀可出队；当拍 handshake 的 credit 下一拍才可用；不得欠账或溢出。
  precondition: 合法 memoryType/cboType/vecInactive 配置；Sbuffer ready 背压合法。
  observation: io_toLsqEnqCtrl_sqDeq_valid/bits、io_sqDeqPtr、writeToSbuffer fire、writeBack/uncache idResp/resp 完成事件。
  timing: 信用计数寄存器在上升沿加减；deqPtr 当拍按 deqCount 移动；sqDeq 输出下一拍寄存；credit 下一拍可见。
  source: StoreQueue/DeqModule.sv#credit
  basis: inferred
  next_action: 取得独立 credit/出队合同，核对普通/特殊混排前缀、跨 16B 尾段与 T+1 可见时序。
- id: FC-CREDIT-MULTI
  statement: PSQ 通过 io_sqDeqPtr 与 io_sqDeq(valid,bits) 向 VSQ 反馈真实出队进度；VSQ 只有在一个虚拟 uop 的所有物理 flow 均被真实释放后才退休该项；任何早期 flow 不得提前产生虚拟释放或重复完成反馈。
  precondition: 合法多 flow 分配；PSQ 真实释放反馈；VSQ 无非法外部指针注入。
  observation: io_toLsqEnqCtrl_sqDeq_valid/bits、io_sqDeqPtr、io_sqEmpty、后续虚拟 uop 的完成与写入；外部 flow 账本。
  timing: 出队反馈在真实释放后下一拍出现；VSQ 释放随接收反馈更新。
  source: StoreQueue/design__store-queue.md#SQ-CREDIT
  basis: inferred
  next_action: 取得独立 VSQ/PSQ 闭环反馈合同，确认多 flow 释放前缀与虚拟退休拍数。
- id: FC-READY-STA
  statement: 2 路 STA storeAddrIn 按 sqIdx 低 6 位写入地址/属性/byteMask，只有 isLastRequest 且 !tlbMiss 才置 addrValid；isUnalign&cross16Byte
    记录交叉属性，isCbo 记录 CBO 类别；storeAddrInRe 按前拍 STA 配对写入 nc/mmio/memBackTypeMM/hasException/isLastRequest；2 路 STD 按 sqIdx 写 data（CBO.zero
    写全零）；同槽重试保持合同状态；slot 越出物理窗口或越代属于非法输入。
  precondition: STA/STD 使用合法低 6 位 slot 且由外部保证物理窗口与本代身份；STA/STD 顺序与 tlbMiss 重试按合同；无同槽未定竞争。
  observation: ready 位图/指针、writeToSbuffer 数据/mask/地址、forward 响应、异常/写回输出；内部 addrValid/dataValid 由 ready 与后续行为间接观察。
  timing: STA/STD 在 valid 拍写入，下一拍相关 ready 状态随寄存器可见；storeAddrInRe 与前一拍 STA 配对。
  source: StoreQueue/PhysicalStoreQueue.sv#sta-std
  basis: inferred
  next_action: 取得独立 STA/STD/storeAddrInRe 字段合同与合法编码，确认 tlbMiss/重试/同槽多次写入行为。
- id: FC-READY-VEC
  statement: 输出到 LoadQueue 的 stAddrReadySqPtr/stDataReadySqPtr 指向连续 ready 前缀的下一未 ready 槽，64 位位图反映每槽 addrValid/dataValid（或
    vecInactive）；指针不得越过 enqPtr/physicalUpper 或低于 deqPtr；洞阻断后续项；重试补齐洞后前缀可跨物理窗口回绕推进。
  precondition: 合法物理窗口与 enqPtr/physicalUpper；STA/STD/重试历史合法。
  observation: io_toLoadQueue_stAddrReadySqPtr/stAddrReadyVec_0..63、stDataReadySqPtr/stDataReadyVec_0..63、io_physicalUpperSqIdx、io_sqDeqPtr；位图为寄存器输出，按一拍相位核对。
  timing: ready 指针寄存器在上升沿按前缀推进；位图经 GatedValidRegNext 输出，较内部状态晚一拍。
  source: StoreQueue/PhysicalStoreQueue.sv#ready
  basis: inferred
  next_action: 取得独立 ready 输出合同，确认位图寄存器相位、窗口回绕与洞的前缀语义。
- id: FC-WRITE-SBUF
  statement: 对已 committed、addr/data 有效、无异常、非特殊/非 vecInactive 的普通 store，DeqModule 生成写 Sbuffer 请求：2 端口按顺序携带对齐后 128-bit data、16-bit
    mask、48-bit 对齐地址、50-bit 对齐 vaddr、wline；保持 ready 前缀（端口 1 不先于端口 0 火）；背压时 valid/payload 稳定且不丢失不重复；仅 actual valid&ready fire
    产生副作用并推进对应 deq/credit。
  precondition: 合法 committed 普通项；Sbuffer ready 任意合法背压；2 项 EnterSbufferQueue 状态真实。
  observation: io_writeToSbuffer_req_0/1 valid/bits/ready 与逐拍 fire；io_sbufferCtrl_req_flush/forceWrite；sqDeqPtr/sqDeq；外部 Sbuffer
    消费记录。
  timing: 请求从 EnterSbufferQueue 输出；deqPtr 在真实释放条件满足时移动；credit 下一拍可见。
  source: StoreQueue/DeqModule.sv#write-sbuffer
  basis: inferred
  next_action: 取得独立 Sbuffer 接口/写请求合同，核对地址对齐、mask、wline 与端口前缀约束。
- id: FC-WRITE-SPLIT
  statement: DeqModule 按 vaddr[3:0] 旋转 data/mask 生成对齐写；size/offset 与连续向量 byteMask 按合同；跨 16B 请求拆成两段（端口 0 低段、端口 1 高段，地址/vaddr
    加 16，mask 按 16B 分界切割）；跨页第二物理页 paddr 取自匹配 sqIdx 的 UnalignQueue 条目，否则由 cross16Byte 产生 paddrHigh+16；wline 仅在非跨 16B 的 CBO.zero
    置位；不得把第二页写到错误 PA。
  precondition: 合法 size/offset/vaddr/paddr/Unalign 信息；跨 16B/页输入符合 StoreUnit 编码；第二页条目已入 UnalignQueue。
  observation: io_writeToSbuffer_req_0/1 data/mask/addr/vaddr/wline 与 fire；io_fromStoreUnit_unalignQueueReq_ready；外部 Sbuffer
    写记录与期望页地址。
  timing: 两段请求在允许的端口机会中先后 fire；跨 16B 仅尾段完成时产生单个普通 credit。
  source: StoreQueue/DeqModule.sv#split
  basis: inferred
  next_action: 取得独立 unaligned store/split/跨页可见性合同，确认第二页 PA 来源与字节掩码/旋转边界。
- id: FC-WRITE-UQ
  statement: UnalignQueue 有 2 项，只在 !full、!redirect_valid 且请求 sqIdx == addrReadyPtr 时对 STA S1 的 unalignQueueReq 给出 ready；保存
    paddr[47:12] 与 sqIdx；按入队顺序向 DeqModule 输出 head（valid=!empty），deq fire 才出队；redirect 取消 sqIdx >= redirectPtr 的已分配项并回收 enqPtr；同时向
    ForwardModule 暴露条目与 allocated/forwardValid；内部状态不可直接观察。
  precondition: 合法 cross-page 第二请求、容量与 addrReadyPtr；同拍/顺序合法；redirect 合法。
  observation: io_fromStoreUnit_unalignQueueReq_0/1_ready 与 valid/bits；writeToSbuffer 第二页 paddr；forward s2Resp 的 forwardInvalid/匹配结果；外部请求历史。
  timing: 入队在时钟沿保存；ready 组合依赖 full/redirect/addrReadyPtr；toDeqModule head 组合输出，fire 后指针更新。
  source: StoreQueue/UnalignQueue.sv#entries
  basis: inferred
  next_action: 取得独立 UnalignQueue 合同，核对合法 one-hot 入队、取消边界与第二页转发可见性。
- id: FC-FWD-PIPE
  statement: 每路 Load forward 查询由 s0Req（valid 时采样 vaddr/sqIdx/size/loadWaitBit/loadWaitStrict/waitSqIdx）经 s1（paddr、s1Kill）到
    s2Resp，s0 valid 后两拍输出 s2Resp_valid；s1Kill 撤销该次响应；s2Resp 含 forwardMask[15:0]、forwardData[15:0]、forwardInvalid、matchInvalid、addrInvalid、dataInvalid；无
    s1Resp 输出；查询 sqIdx 越出物理窗口属于需重放/无效域。
  precondition: LoadQueue 合法查询序列与 kill 时序；s1Req.paddr 为对应查询物理地址；合法前后拍关系。
  observation: io_forward_0..2_s0Req/s1Req/s1Kill 输入与 s2Resp 输出逐拍；response valid 与命中字段。
  timing: s2Resp.valid 在 s0Req.valid 后第 2 个上升沿有效（s1Kill 可清）；数据/标志与 valid 同拍。
  source: StoreQueue/ForwardModule.sv#query
  basis: inferred
  next_action: 取得独立 Load forward 协议合同，确认 s2Resp 相位、s1Kill 覆盖范围与查询窗口要求。
- id: FC-FWD-MATCH
  statement: s1 在 older 条目域（deqPtr 到 load sqIdx，含回绕 flag 处理）内匹配 addrValid 且与 load 字节范围重叠的 store；匹配条件含同 16B/下一 16B、虚拟页 tag/页内偏移、CBO
    同 cacheline，以及 UnalignQueue 中更老跨页 store 的第二页 PA；选出最年轻候选；多候选只有完全覆盖 load 范围时才安全，否则需 replay（matchInvalid/forwardInvalid）；年轻、无效、无重叠、越窗口候选不得参与；CBO.zero
    可参与数据转发，非 zero CBO 不得转发数据（forwardInvalid）。
  precondition: 合法物理条目、UnalignQueue 与查询历史；deqPtr/physicalUpper 与 load sqIdx 合法。
  observation: s2Resp 的 forwardMask/forwardData 与 forwardInvalid/matchInvalid/addrInvalid/dataInvalid；无内部候选向量导出。
  timing: 匹配在 s1 拍形成，最年轻候选在 s2 响应拍体现。
  source: StoreQueue/ForwardModule.sv#match
  basis: inferred
  next_action: 取得独立 forward 匹配/重放/年龄合同，确认最年轻选择、multi-hit 安全条件、CBO 与 UnalignQueue 第二页规则。
- id: FC-FWD-OUT
  statement: forwardData/forwardMask 按选中 store 的 data/byteMask、load offset/size 旋转提取并只返回有效字节，非掩码字节不承诺；dataInvalid 在选中项缺 dataValid
    时报告对应 SqPtr，addrInvalid 在 strict 等待存在未就绪旧项或精确 waitSqIdx 未就绪/越界时报告等待 SqPtr；virtual CAM 与 physical CAM 对同一 older 有效重叠候选不一致时必须通过
    matchInvalid 要求重放，不得把旧值当安全完成；PA 来源仅由公开 s1Req.paddr 与原输入历史构造预期。
  precondition: 合法查询与 store/PA 历史；s1Req.paddr 与虚拟地址/页表合同一致；无非法 PA 注入。
  observation: io_forward_*_s2Resp 的 forwardData/forwardMask、forwardInvalid、matchInvalid、addrInvalid(valid+bits)、dataInvalid(valid+bits)。
  timing: 所有 s2 字段与 s2Resp.valid 同拍；比较在响应有效拍进行，等待/重放由 LoadQueue 后续负责。
  source: StoreQueue/ForwardModule.sv#s2
  basis: inferred
  next_action: 取得独立 forward 数据/PA 安全合同与错误分类定义，特别核对虚实时 CAM 不一致与跨页第二页重放条件。
- id: FC-SPECIAL-NC
  statement: 对 head 处已 committed、addr/data 有效、无异常、非 cacheable 的 store：若 isNC (memoryType[0]&~[1])，向 UncacheBuffer 发一次 req（robIdx/addr/vaddr/64-bit
    data/8-bit mask/id/nc/memBackTypeMM），收到 idResp(!is2lq) 后结束请求状态并释放；非 NC（含 MMIO/IO）发请求后等待 resp，再经 writeBack 完成；请求/响应/writeBack
    各有背压保持；请求期间 mmioBusy=1；NC/MMIO 不写 Sbuffer；写回携带 isMMIO/isNCIO 和对应异常位；响应只消费一次且不重复发出。
  precondition: 合法指针/内存类型/ROB 许可；UncacheBuffer 返回合法响应；数据/大小编码合法。
  observation: io_toUncacheBuffer_req_valid/bits/ready、idResp_valid/is2lq、resp_valid；io_writeBack_valid/bits/ready；io_toRob_mmioBusy；io_exceptionInfo_valid/bits；无错误/ID
    明细端口。
  timing: req 在 sendReq 状态 valid；NC 在 idResp(!is2lq) 拍结束并释放；MMIO 在 resp 后进入 writeback，在 writeBack valid&ready 后完成；mmioBusy
    随 uncacheState 非空闲有效。
  source: StoreQueue/DeqModule.sv#uncache
  basis: open
  next_action: 缺少独立 UncacheBuffer/NC/MMIO 接口合同及响应错误/ID 字段定义；需确认 mid/nc 匹配、corrupt/denied 是否必须由本层处理并要求导出，否则记录上层承接缺口。
- id: FC-SPECIAL-CBO
  statement: 对 head 处已 committed、addr/data 有效、无异常、isCbo 项：按 cboType(clean/flush/inval/zero) 执行；先经 sbufferCtrl.req.flush 清空下游
    Sbuffer（等待 resp.empty 且 EnterSbufferQueue empty）；非 zero 再向 DCache 发 req（opcode=cboType，address 为对齐 64-bit PA），wait resp，再
    writeBack；DCache resp denied/corrupt 记录为 accessFault/hardwareError 并随 writeBack/exceptionInfo 输出；请求/响应/writeBack 背压保持；CBO
    不进入普通 Sbuffer 写数据路径（zero 例外见 FC-ZERO-SEQ）。
  precondition: 合法 CBO 指令/类型与 ROB head 许可；DCache 响应合法；下游 Sbuffer 可空。
  observation: io_toDCache_req_valid/opcode/address/ready、resp_ready/valid/denied/corrupt、io_sbufferCtrl_req_flush/forceWrite、io_writeBack、io_exceptionInfo；以及写请求是否有意外普通数据。
  timing: flush 状态等待下游空；DCache req/resp 按状态机握手；denied/corrupt 在 waitResp 采样并在 writeBack 读回；writeBack fire 后回到 idle。
  source: StoreQueue/DeqModule.sv#cbo
  basis: inferred
  next_action: 取得独立 CBO 语义/DCache 接口与错误上报合同，核对四类 CBO 的 opcode/地址/顺序和异常保持范围。
- id: FC-SPECIAL-EXC
  statement: 若 STA 第二拍 hasException=1，该 store 不得产生 Sbuffer/Uncache/DCache 写请求或数据副作用，且不满足普通 commit/完成条件；异常信息在 writeBack/exceptionInfo
    有效时按已导出字段报告（robIdx、isHyper、exceptionVec_7/19、vaddr、debugInfo）；错误位保持到真实 writeBack fire；缺失的向量元数据/GPAddr 与 Uncache 响应错误不得由本层假定正确。
  precondition: 合法 STA/storeAddrInRe 异常输入与 ROB/下游响应；无非法位宽/协议。
  observation: io_exceptionInfo_valid/bits、io_writeBack_valid/bits、writeToSbuffer/toUncacheBuffer/toDCache 无请求；后续 UID 完成；缺失字段无法观察。
  timing: hasException 在 STA 第二拍后进入条目；异常项跳过写副作用并按特殊流程报告；writeBack 背压时有效/字段保持。
  source: StoreQueue/PhysicalStoreQueue.sv#hasException
  basis: open
  next_action: 缺少独立异常语义合同及 ExceptionInfoGen/UncacheBuffer 字段约定；需确认 hasException 条目终止/释放路径、哪些错误源必须上报，并核对缺失端口由谁承接。
- id: FC-SPECIAL-WB
  statement: writeBack 为 valid/ready 通道：valid 为高时 bits（robIdx、exception bits、debugInfo）保持稳定直到 ready；exceptionInfo 与 writeBack
    同步有效并携带同轮异常字段；下游未 ready 不得丢失/重复写回或提前释放；sbufferCtrl.req.forceWrite 按公开输出观察其置位/保持/清零随占用/状态机变化（RTL 中为 validCnt > 8'h3B 或保持阈值
    > 8'h36 的寄存逻辑）；特殊请求/响应/WB 背压不得改变已完成结果。
  precondition: 合法下游 ready 背压（可长时间为低）；合法占用与 CBO/NC 流程。
  observation: io_writeBack_valid/bits/ready、io_exceptionInfo_valid/bits、io_sbufferCtrl_req_forceWrite、io_toUncacheBuffer_req_valid（背压下稳定）、io_toDCache_req_valid（背压下稳定）、后续完成端。
  timing: 背压期间 valid/bits 保持；ready 握手当拍完成，下一拍状态转移；forceWrite 为寄存输出。
  source: StoreQueue/DeqModule.sv#writeback
  basis: inferred
  next_action: 取得独立写回/背压合同与 ForceWriteUpper/Lower 参数定义，确认阈值、保持与清零条件。
- id: FC-ZERO-SEQ
  statement: CBO.zero 在 head 许可后先走 writeZero 将全零（wline=1，非跨 16B）写经 DeqModule/EnterSbufferQueue 到 Sbuffer；该写实际进入队列/被接受后转 flushSb，置
    sbufferCtrl.req.flush 并等待 resp.empty 且 EnterSbufferQueue empty，随后才 writeBack 并释放对应 SQ 项；CBO.zero 不产生普通 Sbuffer credit（deqPtrMove
    在写零阶段被抑制），在其自身零写与下游 drain 真实完成前不得 WB/乱序释放。
  precondition: 合法 CBO.zero、ROB head 许可、下游可接受零写与 flush；无异常。
  observation: io_writeToSbuffer req data/mask/wline/addr 与 fire；io_sbufferCtrl_req_flush 与 resp_empty；io_writeBack_valid/ready；sqDeqPtr/sqDeq；sqEmpty；外部消费记录。
  timing: FSM writeZero -> flushSb -> writeback；零写队列非空/未排空前不得进入 WB；释放仅随真实消费/空确认。
  source: StoreQueue/DeqModule.sv#cbo-zero
  basis: inferred
  next_action: 取得独立 CBO.zero 语义与下游消费确认合同，核对老普通项驻留时零写顺序与 wline/掩码。
- id: FC-RECOVER-PROTO
  statement: io_redirect_valid 到来时记录 level/robIdx/isFormer；VSQ 进入恢复状态机（idle/release/walk 等），按存储 uop 的 robIdx 与 redirect 指针依
    level/isFormer 语义取消后缀并保留幸存前缀；生成 io_toLsqEnqCtrl_sqRedirectPtr_valid/bits 指向恢复后的胜利尾指针，并在恢复期间置 io_toLsqEnqCtrl_sqRecoverStall；redirect
    有效当拍不入队，连续 redirect 重新启动/保持恢复；sqRedirectPtr 有效时 sqRecoverStall 必须为高；恢复结束 stall 落下。
  precondition: 合法 redirect 指针/level/isFormer 与合法前拍 dispatch 历史；上游在 stall 期间不新 dispatch。
  observation: io_toLsqEnqCtrl_sqRedirectPtr_valid/bits、io_toLsqEnqCtrl_sqRecoverStall、io_redirect 输入与后续 sqDeqPtr/sqEmpty/输出；VSQ
    内部 needCancel/state 不可直接观察。
  timing: 恢复状态迁移与 stall/redirectPtr 随状态机拍数；精确 release/walk 拍数与指针有效拍需通过动态试验和独立合同确认。
  source: StoreQueue/VirtualStoreQueue.sv#redirect
  basis: open
  next_action: 缺少独立 redirect 协议（level/isFormer 精确边界、恢复拍数、stall/ptr 时序）与 VirtualStoreQueue.scala 源码；需取得后定义可判定的协议检查点。
- id: FC-RECOVER-REUSE
  statement: redirect 取消的物理/虚拟项不得再产生写 Sbuffer/Uncache/DCache、writeBack、forward 命中或完成副作用（无 ghost）；PSQ 只保留 [deqPtrExt.head,
    redirectPtr) 范围内的条目并取消范围外项；恢复完成后的空槽必须可被新 UID 复用并按其身份正常写/完成一次；已 committed 的幸存项保持其数据/许可；取消后同一物理槽的新 UID 完成是复用正确性的必需见证。
  precondition: 合法恢复协议与转移指针；上游等待真实 sqRecoverStall 落下及必要流水清空后按恢复后 exclusive tail 重发合法新 UID；无越代/非法指针。
  observation: 恢复前后所有下游输出 handshake、forward s2Resp、sqDeqPtr/sqDeq、sqEmpty、新 UID 写入/完成记录；外部取消/新 owner 账本。
  timing: 取消在 redirect 经 PSQ 寄存器路径生效后的时钟沿清状态；新 UID 在合法恢复完成后分配并完成。
  source: StoreQueue/PhysicalStoreQueue.sv#needCancel
  basis: open
  next_action: 缺少独立恢复/取消副作用合同和合法上游重发规则；需结合验证侧历史缺口建立同槽新 UID 绑定的检查义务。
- id: FC-RECOVER-UQ
  statement: redirect 时 UnalignQueue 按 sqIdx 与 redirectPtr（含 first/second flag 比较）取消所有 >= redirectPtr 的已分配项，回收 enqPtr，并在 redirect
    当拍禁止入队；未取消项保持顺序，deq fire 释放 head；forwardValid/forwardEntries 随 allocated/内容输出，使 ForwardModule 只使用有效条目且不再命中已取消第二页。
  precondition: 合法 redirect 与 UnalignQueue 已入队历史；redirect 期间 STA 不再作为正常流量入队。
  observation: io_fromStoreUnit_unalignQueueReq_*_ready（redirect 当拍为低）、writeToSbuffer 第二页 paddr、forward s2Resp、后续第二页请求；内部
    allocated/指针不可直接观察。
  timing: 取消在 redirect 上升沿更新 allocated/enqPtr；ready 组合为 !full && addrReadyPtr==sqIdx && !redirect_valid；deq fire 后 head 前进。
  source: StoreQueue/UnalignQueue.sv#redirect
  basis: inferred
  next_action: 取得独立 UnalignQueue 恢复合同，确认 flag 比较、取消后复用与 forwardValid 安全门控。
- id: FC-CAP-FULL
  statement: 物理队列 64 项、虚拟队列 128 个 uop、物理 flow 占用上限 128（文档记载，待参数确认；虚拟 128 uop 与物理 flow 占用 128 上限分开记账，发行仅限当前 64 项物理窗口）；PSQ 输出
    io_sqFull 由虚拟占用寄存器 allowEnqueue_REG 与阈值比较产生（生成 RTL > 8'h80，源码文档为 <= StoreQueueSize）；io_sqEmpty=VSQ空&PSQ空；full 时不得再分配/越代发行；io_physicalUpperSqIdx
    反映 PSQ 物理窗口上界，外部 ledger 据此约束发行与 STA/STD；SqPtr 外部包含 6-bit value 与 first_flag/second_flag 两标志位。
  precondition: 取得合法参数与容量合同；外部发行账本遵守 full/窗口/代际；reset 后初态合法。
  observation: io_sqFull、io_sqEmpty、io_physicalUpperSqIdx、io_sqDeqPtr、下游完成；无内部占用计数端口。
  timing: full 基于寄存的占用；full 拉高/释放相对于 deqPtr/物理写入有寄存延迟，需按实际端口时序采样。
  source: StoreQueue/PhysicalStoreQueue.sv#L15934-L15935
  basis: open
  next_action: 缺少 Parameters.scala/DefaultConfig 和独立容量合同，且 RTL/Scala 的 full 表达式/阈值不一致；需负责人确认唯一基线、StoreQueueSize/SqPtr flags
    语义与 63/64/127/128 边界行为。
- id: FC-CAP-DRAIN
  statement: 在合法发射停止、下游持续消费且背压公平的条件下，所有已接受的有效 UID 应在有限拍内全部完成并最终 io_sqEmpty=1；不得丢失或重复；full 释放后新 UID 可继续分配；sbufferCtrl.req.forceWrite
    在占用达到阈值时可助攻排空；公平性/上界来自环境合同而非本层反推。
  precondition: 合法前态与已接受 UID 账本；下游 fair 且最终 ready；无外部持久阻断（除合同允许的背压）。
  observation: io_sqEmpty、all completion handshakes、sqDeqPtr/sqDeq、forceWrite/flush、外部 UID 账本。
  timing: 有界完成时间依赖下游消费速率与阈值参数；精确上界待参数与公平合同确认。
  source: StoreQueue/design__store-queue.md#SQ-CAPACITY
  basis: open
  next_action: 缺少参数/公平性/有界完成合同；需取得后定义可判定的排空窗口，并核对 forceWrite 阈值与真实下游消费。
- id: FC-CONCURRENT
  statement: 在合法混合并发刺激下（多 lane dispatch、STA/STD、forward 查询、普通写入、NC/MMIO/CBO/zero、Sbuffer/DCache/Uncache/ROB 背压、redirect 与恢复/复用、多圈回绕），所有已接受
    flow 的公开输出须与按输入历史建立的独立 UID/地址/数据账本一致：每项完成一次、顺序/许可/转发出错可重放但不得错值、无跨槽污染或残留、最终可排空；不得用模型内部状态决定刺激。
  precondition: 合法 producer/consumer 编码与容量/恢复不变量；固定种子可复现；背压公平且窗口有界。
  observation: 逐拍采样全部公开输入/输出（dispatch、STA/STD/unalign、writeToSbuffer、toDCache/Uncache、writeBack、forward、ready 位图/指针、empty/full）；外部独立账本。
  timing: 多周期事务按各自握手/响应/释放时序；比较在每个真实采样拍，完成义务按 UID 逐项结清。
  source: StoreQueue/design__store-queue.md#SQ-CONCURRENT
  basis: inferred
  next_action: 取得独立并发/公平性/合法刺激合同，定义覆盖矩阵与独立账本；历史文档中的回归线索仅作风险不作证据。
- id: FC-FAULT
  statement: 对源码 XSError/assert 条件（如 NC 跨 16B、Sbuffer 端口前缀火、credit 欠账/溢出、指针越界、double deq/allocate、非法 slot issue 等）：生成 RTL
    不导出断言结果且未保留这些断言，故本层只能通过公开输出验证合法域内不变量；若合法输入触发可观察错误行为，须保留普通 FAIL 并给反例；若条件不可达须提供上游 producer 合同证据，不能以未触发当证明，也不能把非法端口压力当正常功能反例。
  precondition: 合法输入域与合法前态；待审阅断言语义有独立合同；非法域探针单列。
  observation: 生成 RTL 无错误/断言端口；可观察行为为公开输出错误/异常/完成异常（若存在）；静态审阅定位源码断言条件。
  timing: 合法域检查在每拍/关键握手沿进行；不可达证明需覆盖所有合法历史与参数。
  source: StoreQueue/NewStoreQueue.scala#XSError
  basis: open
  next_action: 缺少独立断言/失败语义与非法域合同；需静态审阅逐条列出源码断言是否可保留、可达性论证与公开端口替代检查，并在完整运行中区分 FAIL/INCOMPLETE。
checkpoints:
- id: CK-CLK-RESET
  requirement: FC-CLK-RESET
  stimulus: 在空、活动、等待响应和 writeBack 等待前态分别施加合法 reset 并释放，随后用新 UID 驱动合法事务。
  observation: reset 期间及释放后逐拍公开输出与后续新 UID 完成记录。 采样相位：在 reset 有效沿、释放后首个及后续每个上升沿采样控制输出，新 UID 在其完成握手上升沿采样。
  comparison: 与独立复位合同/输入账本比较：复位后控制输出为初态、无旧 UID 输出，新 UID 恰好完成一次；未写入 payload 不比较。 完成义务：reset 生效后有限观察窗口内不得再出现旧 UID 的任何输出；新 UID
    在合法事务与下游公平响应下完成一次并最终 sqEmpty=1，否则判为响应丢失或残留失败。
- id: CK-LEGAL-DOMAIN
  requirement: FC-LEGAL-DOMAIN
  stimulus: 由独立 producer 账本构造容量内 dispatch、恢复期间禁止发射、合法 STA/STD 窗口与同拍互斥，并单列越域探针。
  observation: 输入历史与公开输出逐拍；环境账本标记每笔输入合法/越域。 采样相位：每拍上升沿采样输入历史与公开输出，合法性按驱动当拍标注。
  comparison: 合法历史输出与独立预期比较；越域探针只核对不产生合同承诺，并和正常功能 FAIL 分开。 完成义务：合法历史下所有已接受 UID 在有限窗口内结清；越域探针单独终止，不并入正常完成义务。
- id: CK-DISPATCH-LANES
  requirement: FC-DISPATCH-LANES
  stimulus: 合法空队列上用 8 lane 稀疏选择 valid/needAlloc=0/1 组合、不同 numLsElem 与 reqEndPtr 快照，随后执行至写出/释放。
  observation: 后续 STA/STD、写出/释放、sqRedirectPtr、physicalUpperSqIdx、sqEmpty/sqFull 与外部 UID 账本。 采样相位：dispatch 在 io_enq_req 有效拍的上升沿采样，后续
    STA/STD/写出/释放在其有效握手上升沿采样。
  comparison: 按 lane 顺序与 needAlloc 过滤构造独立虚拟项账本，逐 flow 比较最终写/完成数量与顺序，并核对未入队 lane 无副作用。 完成义务：所有被接受 lane 的 flow 在有限窗口内各完成一次并最终
    sqEmpty=1；未入队 lane 全程无副作用。
- id: CK-DISPATCH-MULTIFLOW
  requirement: FC-DISPATCH-MULTIFLOW
  stimulus: 合法 dispatch 0/1/多 flow（含 numLsElem 上限边界）uop，按 flow 顺序 STA/STD 并释放最后 flow。
  observation: 逐 flow 完成、sqDeq/sqDeqPtr、sqEmpty 与后续 uop 启动。 采样相位：按 flow 在 STA/STD/写出/释放握手上升沿采样，sqDeq 输出在对应寄存拍采样。
  comparison: 独立 uop/flow 账本验证全部 flow 完成一次、虚拟项仅最后 flow 后退休；之前不得出现下一 uop 释放或缺失 flow。 完成义务：每个 uop 的全部 flow 在有限窗口内完成一次，虚拟项仅在最后
    flow 真实释放后的反馈拍退休，无缺失 flow。
- id: CK-PERMIT-COMMIT
  requirement: FC-PERMIT-COMMIT
  stimulus: 提交前用合法 preCommit/retired/robHeadPtr 控制许可边界，令 addr/data/异常/waitStoreS2 组合变化，仅在获得许可后推进 ROB。
  observation: writeToSbuffer/toUncacheBuffer req valid、writeBack、sqDeqPtr/sqDeq 与外部许可历史。 采样相位：每拍上升沿比较 writeToSbuffer/toUncacheBuffer
    req valid、writeBack 与 sqDeq/sqDeqPtr，许可边界按 preCommit/retired/robHeadPtr 采样拍。
  comparison: 比较每条目首次允许写/提交拍与许可边界；无许可拍不得出现写请求或释放，许可满足后按连续前缀推进。 完成义务：获许可条目在有限窗口内写出或提交一次；无许可拍不得出现写请求或释放。
- id: CK-PERMIT-SPECIAL
  requirement: FC-PERMIT-SPECIAL
  stimulus: 混合普通与 NC/MMIO/CBO 项，令普通项先退休/可写，特殊项尚未到 ROB head 许可，随后推进 ROB head。
  observation: 各特殊项 req/writeBack、writeToSbuffer、sqDeqPtr 与外部 ROB 序列。 采样相位：在 req/resp/writeBack 握手上升沿与每拍 sqDeqPtr 采样，ROB head
    许可按输入当拍。
  comparison: 独立账本验证普通项按许可写，特殊项仅在 ROB head 许可和完成响应后写回/释放，无顺序抢占。 完成义务：普通项与特殊项均在各自许可与响应完成后有限窗口内各写回或释放一次，无顺序抢占或遗留。
- id: CK-RETIRE-EMPTY
  requirement: FC-RETIRE-EMPTY
  stimulus: 构造 VSQ 先退休但 PSQ 尚未真实写出的中间态（背压 Sbuffer/Uncache/WB），并保持旧条目数据直到真实 fire。
  observation: io_sqEmpty、io_sqDeqPtr、io_physicalUpperSqIdx、writeToSbuffer/Uncache/WB handshake 与 payload。 采样相位：每拍上升沿采样 io_sqEmpty、指针与下游
    handshake，中间态按 VSQ 已退休而 PSQ 未 fire 的拍段判定。
  comparison: 中间态 sqEmpty 必须为 false；真实 fire 前旧数据保持且无复用覆盖；fire 后与独立账本比较指针/empty 变化。 完成义务：真实 fire 后下一拍指针与 empty 按独立账本更新，全部条目结清后
    sqEmpty=1；fire 前旧数据保持。
- id: CK-RETIRE-ONCE
  requirement: FC-RETIRE-ONCE
  stimulus: 合法混合流多次回绕并加入下游背压/重试，记录每个 UID 的全部完成事件。
  observation: 所有输出 handshake 逐 UID 计数及外部 UID 账本。 采样相位：在每次输出 handshake 上升沿按 UID 记账，结束后在有限窗口内核对无额外输出。
  comparison: 每个接受 flow 的完成计数恰好 1，无重复写/写回/释放，取消项永不完成，完成后无再次输出。 完成义务：每个接受 flow 恰好完成一次，取消项永不完成；观察窗口结束时无未结清 UID 或重复完成。
- id: CK-CREDIT-PREFIX
  requirement: FC-CREDIT-PREFIX
  stimulus: 构造普通项、跨 16B 普通项、NC/CBO/zero/vecInactive 混合的连续前缀，控制 Sbuffer fire 时序与背压，检查信用可用拍；包含历史 special_order 最小 probe：旧普通请求完全背压、年轻
    NC 确认或 IO 实际 WB 完成而旧普通请求消费 0 次时不得释放旧 SQ 或推进 sqDeqPtr。
  observation: sqDeq_valid/bits、sqDeqPtr、writeToSbuffer fire、idResp/resp/writeBack。 采样相位：每拍上升沿采样信用余额、sqDeq 输出与 writeToSbuffer
    fire，T 拍 fire 的 credit 在 T+1 拍核对。
  comparison: 独立信用账本计算每拍余额与前缀；T 拍 fire 的 credit T+1 才可用；普通消耗 1、特殊不消耗、连续前缀规则与 sqDeq 输出一致，无欠账/溢出。 完成义务：前缀内全部项在有限窗口内出队且 sqDeq
    反馈完整，无欠账、溢出或永久停顿。
- id: CK-CREDIT-MULTI
  requirement: FC-CREDIT-MULTI
  stimulus: 多 flow uop 逐步释放前序 flow 并延迟最后 flow，同时观察 VSQ 释放与后续 uop。
  observation: sqDeqPtr、sqDeq_valid/bits、sqEmpty、后续虚拟 uop 写/完成。 采样相位：在每次 sqDeq/sqDeqPtr 与 flow 完成握手上升沿采样，虚拟项退休按反馈到达后的上升沿核对。
  comparison: 独立 uop-flow 账本验证前序 flow 完成不会使虚拟项释放；仅最后 flow 真实释放后的反馈使虚拟项退休且无重复。 完成义务：多 flow uop 全部 flow 完成后虚拟项退休一次，后续 uop 在有限窗口内启动并完成。
- id: CK-READY-STA
  requirement: FC-READY-STA
  stimulus: 合法 STA/STD 顺序包含 tlbMiss/重试、isLastRequest=0/1、isUnalign/cross16Byte、CBO.zero 与 storeAddrInRe 属性配对。
  observation: ready 位图/指针、writeToSbuffer 数据/mask、forward 响应与异常/写回输出。 采样相位：STA/STD 在 valid 拍上升沿采样写入，storeAddrInRe 与前一拍 STA
    配对，ready 与写出在后续有效拍核对。
  comparison: 独立输入历史生成每槽 addr/data 有效性与 byteMask/data（CBO.zero 为零），比较 ready 推进和写出数据/mask/PA；tlbMiss 不置 addrValid。 完成义务：所有合法写入槽在有限窗口内按
    ready 推进并写出正确数据/mask/PA；tlbMiss 不置 addrValid。
- id: CK-READY-VEC
  requirement: FC-READY-VEC
  stimulus: 制造 ready 前缀洞与后续已就绪项，重试补洞并推进跨物理窗口回绕。
  observation: stAddrReadySqPtr/位图、stDataReadySqPtr/位图、physicalUpperSqIdx、sqDeqPtr。 采样相位：ready 指针在上升沿采样，64 位位图按 GatedValidRegNext
    的一拍相位在对应拍核对。
  comparison: 按寄存器相位核对位图与独立逐槽有效账本；指针停在首个洞，补洞后按连续前缀推进且不越界。 完成义务：补洞后前缀在有限窗口内推进至 physicalUpper 且不越界，指针/位图与独立账本一致。
- id: CK-WRITE-SBUF
  requirement: FC-WRITE-SBUF
  stimulus: 合法普通 store 使用不同 size/offset/data/mask 与 Sbuffer ready 背压，含 2 端口同时请求和单端口/长时间阻塞。
  observation: io_writeToSbuffer_req_0/1 valid/bits/ready/fire、sbufferCtrl、sqDeqPtr/sqDeq。 采样相位：每拍采样 writeToSbuffer req valid/bits/ready，副作用与释放仅在
    valid&ready 上升沿记账。
  comparison: 独立按输入 store 原始字节/地址构造期望对齐 data/mask/addr/vaddr/wline；逐 fire 比较，背压期间 valid/payload 稳定，端口 1 不先于端口 0，实际 fire 前不推进释放。
    完成义务：每个普通 store 在有限窗口内完成一次写请求并释放；背压期间不丢失、不重复，端口 1 不先于端口 0。
- id: CK-WRITE-SPLIT
  requirement: FC-WRITE-SPLIT
  stimulus: 合法跨 16B、跨 line、跨页及连续向量 store，配好 UnalignQueue 第二页条目与大小/偏移边界。
  observation: writeToSbuffer 两端口 data/mask/addr/vaddr/wline/fire、unalignQueueReq ready、外部写记录。 采样相位：两段请求在各自 valid&ready 上升沿采样
    data/mask/addr/vaddr/wline，第二页 PA 在尾段 fire 拍核对。
  comparison: 独立按页/16B 边界拆分原始字节，比较两段 PA/VA/mask/data 与顺序，第二页 PA 必须来自匹配 sqIdx 的 UQ 条目；wline 仅非跨 16B CBO.zero 为 1。 完成义务：跨 16B/跨页项两段在有限窗口内按序各
    fire 一次且仅产生一个普通 credit；第二页 PA 来自匹配 sqIdx 的 UQ 条目。
- id: CK-WRITE-UQ
  requirement: FC-WRITE-UQ
  stimulus: 合法 STA S1 第二页请求按 addrReadyPtr 匹配入队，填满 2 项、deq fire、redirect 取消边界与复用。
  observation: unalignQueueReq ready/valid/bits、writeToSbuffer 第二页 paddr、forward s2Resp、后续复用请求。 采样相位：unalignQueueReq ready
    在请求当拍采样，入队/deq/取消在上升沿采样，第二页 paddr 在对应 fire 拍核对。
  comparison: 独立 2 项 FIFO 账本比较 ready 条件（!full、!redirect、sqIdx==addrReadyPtr）、头部顺序、取消/复用与第二页 PA；redirect 当拍 ready 为低。 完成义务：2
    项条目按顺序入队/出队/取消并在有限窗口内复用；redirect 当拍 ready 为低，已取消项不再影响输出。
- id: CK-FWD-PIPE
  requirement: FC-FWD-PIPE
  stimulus: 三路 Load 查询按合法 s0Req/s1Req 时序轮换，包含连续查询、间隔、s1Kill 与越窗口查询。
  observation: s0Req/s1Kill/s1Req 输入与 s2Resp_valid/字段逐拍。 采样相位：在 s0Req 有效拍采样查询，在 s0 后第 2 个上升沿采样 s2Resp_valid/字段，s1Kill 在 s1
    拍采样。
  comparison: 独立两拍模型核对 s2Resp_valid 相位与 s1Kill 清除；查询字段与独立存储历史比较响应字段；无 s1Resp 额外输出。 完成义务：每次未被 kill 的合法查询在固定两拍后恰好产生一次有效响应；被
    kill 查询不产生响应，无 s1Resp 额外输出。
- id: CK-FWD-MATCH
  requirement: FC-FWD-MATCH
  stimulus: 构造 older 有效/无效/年轻/无重叠/多候选/回绕/cross16Byte/CBO 同 line/UQ 第二页匹配候选。
  observation: s2Resp forwardMask/Data 与 forwardInvalid/matchInvalid/addrInvalid/dataInvalid。 采样相位：在 s1 拍形成候选，在 s2Resp_valid
    拍采样 forwardMask/Data 与 invalid 标志。
  comparison: 独立年龄/字节范围/VA-PA 匹配模型选最年轻 older 候选；无匹配不得返回命中；multi-hit 仅全范围覆盖可安全转发，否则重放标记；零 CBO 可转发，非零 CBO 不转发。 完成义务：每次查询在固定响应拍给出最年轻
    older 候选的命中/重放结论；无匹配不得命中，multi-hit 不全覆盖必须标记重放。
- id: CK-FWD-OUT
  requirement: FC-FWD-OUT
  stimulus: 覆盖数据缺失、strict/non-strict addrInvalid、waitSqIdx 在途/退休/越界、说明 VA1/VA2 不同旧 store 映射同一 PA 的不一致历史及不重叠/年轻/无字节重叠反例。
  observation: s2Resp forwardData/Mask、dataInvalid/addrInvalid bits、forwardInvalid、matchInvalid。 采样相位：在 s2Resp.valid 拍采样 forwardData/Mask、dataInvalid/addrInvalid
    bits、forwardInvalid、matchInvalid。
  comparison: 独立字节提取/等待/PA 历史模型比较有效字节和 invalid 标记；VA/PA 候选集不一致必须 matchInvalid 要求重放，不得返回旧值完成。 完成义务：每次有效响应在固定拍给出完整字节/等待/重放结论，VA/PA
    候选不一致必须 matchInvalid 而不得返回旧值完成。
- id: CK-SPECIAL-NC
  requirement: FC-SPECIAL-NC
  stimulus: 合法 ROB head 许可下发起 NC 与 MMIO/IO 项，分别施加请求/响应/writeBack 背压、idResp(is2lq=0/1) 与响应噪声。
  observation: toUncacheBuffer req/idResp/resp、writeBack、exceptionInfo、mmioBusy、无 Sbuffer 写。 采样相位：在 req/idResp/resp/writeBack
    各自握手上升沿采样，mmioBusy 每拍采样。
  comparison: 独立状态机比较 req 字段/一次请求、NC 在 idResp(!2lq) 结束、MMIO 在 resp 后 WB、背压保持与 mmioBusy；不把缺失响应错误/ID 字段当作已检查。 完成义务：NC 在 idResp(!is2lq)
    后有限窗口内释放一次，MMIO 在 resp 后经 writeBack fire 完成一次；背压下 valid/bits 保持，无重复请求。
- id: CK-SPECIAL-CBO
  requirement: FC-SPECIAL-CBO
  stimulus: 对 clean/flush/inval/zero 四类 CBO 及合法 ROB head 许可，施加 Sbuffer flush/empty 时序、DCache req/resp 背压与 denied/corrupt 组合。
  observation: toDCache req/resp、sbufferCtrl flush、writeBack、exceptionInfo、是否意外产生普通写数据。 采样相位：在 sbufferCtrl flush/resp_empty、toDCache
    req/resp 与 writeBack 握手上升沿采样。
  comparison: 独立状态机比较先 flush/drain、非 zero 的 DCache opcode/对齐地址/一次请求、resp denied/corrupt 映射到 exceptionVec 7/19 并保持至 WB fire；zero
    走专属序列。 完成义务：四类 CBO 在有限窗口内完成各自 flush/req/resp/writeBack 序列一次，denied/corrupt 保持至 WB fire；不产生意外普通写数据。
- id: CK-SPECIAL-EXC
  requirement: FC-SPECIAL-EXC
  stimulus: 在合法 STA 第二拍置 hasException 并与普通/特殊项混排，施加 writeBack 背压并推进 ROB/释放。
  observation: exceptionInfo/writeBack valid/bits、无写请求证明、后续 UID 完成；缺失字段单列观察缺口。 采样相位：在 hasException 写入拍、exceptionInfo/writeBack
    有效及 fire 拍采样，并逐拍核对无写请求。
  comparison: 独立异常账本验证异常项不产生 Sbuffer/Uncache/DCache 写、不满足普通 commit、已导出字段与来源一致并保持到真实 fire；未导出字段标为未验证。 完成义务：异常项在有限窗口内经已导出字段写回或报告一次且不产生写副作用；未导出字段保持未验证。
- id: CK-SPECIAL-WB
  requirement: FC-SPECIAL-WB
  stimulus: 对 writeBack/exceptionInfo 施加随机/长背压，并让占用越过 forceWrite 阈值边界，检查请求保持。
  observation: writeBack valid/bits/ready、exceptionInfo、forceWrite、toUncacheBuffer/toDCache req valid 与后续状态。 采样相位：在 writeBack/exceptionInfo
    每拍与 ready 握手沿采样，forceWrite 按寄存输出逐拍采样。
  comparison: 背压期间 valid/bits 稳定直至 ready 握手且仅完成一次；exceptionInfo 与 WB 同轮一致；forceWrite 置位/保持/清除符合公开阈值观测（参数未定项标为 open）。 完成义务：背压解除后有限窗口内恰好完成一次
    writeBack，exceptionInfo 同轮一致；forceWrite 阈值未定项保持 open。
- id: CK-ZERO-SEQ
  requirement: FC-ZERO-SEQ
  stimulus: 在老普通项仍驻留 Sbuffer 时发射 ROB head 许可的 CBO.zero，控制零写接受、flush/empty 与 writeBack 背压。
  observation: writeToSbuffer 零写 data/mask/wline/addr/fire、sbufferCtrl flush/resp_empty、writeBack、sqDeqPtr/sqDeq、sqEmpty。
    采样相位：在 writeToSbuffer 零写 fire、sbufferCtrl flush/resp_empty 与 writeBack 握手上升沿采样。
  comparison: 独立顺序账本验证零写先实际进入/消费、再等待 Sbuffer/UQ drain、最后才 WB/释放；wline 仅非跨 16B zero 置位；零写阶段不产生普通 credit 且不提前释放。 完成义务：零写在有限窗口内进入或被消费，flush/empty
    完成后才 WB/释放一次；零写阶段无普通 credit。
- id: CK-RECOVER-PROTO
  requirement: FC-RECOVER-PROTO
  stimulus: 在合法前拍 dispatch 后施加不同 robIdx/level/isFormer 的 redirect（含连续 redirect、恢复期间无新 dispatch），检查 stall/ptr 与恢复后新 tail。
  observation: sqRedirectPtr valid/bits、sqRecoverStall、redirect 输入、sqDeqPtr/sqEmpty 与后续新 UID 输出。 采样相位：在 redirect 有效拍与恢复状态机每拍采样
    sqRedirectPtr/sqRecoverStall，以及恢复后新 UID 握手沿。
  comparison: 独立恢复模型/合同比较幸存前缀与取消后缀、sqRedirectPtr 指向胜利 tail、stall 有效期间 ptr 有效、redirect 拍不入队、连续恢复不丢事件；精确拍数待独立合同确认并标 open。 完成义务：恢复在有限拍内结束且
    stall 落下，sqRedirectPtr 指向胜利 tail，redirect 拍不入队；精确拍数待合同确认标 open。
- id: CK-RECOVER-REUSE
  requirement: FC-RECOVER-REUSE
  stimulus: 在活动项/等待响应/WB/forward 等状态施加合法 redirect 取消部分项，恢复后用新 UID 复用被取消的同槽并完成。
  observation: 恢复前后全部下游 handshake、forward s2Resp、sqDeqPtr/sqDeq、sqEmpty 与新 UID 写入/完成记录。 采样相位：在恢复前后每个输出 handshake 与 forward
    s2Resp 有效拍按 UID/槽记账。
  comparison: 独立取消/新 owner 账本验证取消项无任何 ghost 副作用、幸存 committed 项保持、恢复完成后同槽新 UID 恰好完成一次；未完成见证标为未验证。 完成义务：取消项在观察窗口内无任何 ghost 副作用；恢复完成后同槽新
    UID 在有限窗口内恰好完成一次。
- id: CK-RECOVER-UQ
  requirement: FC-RECOVER-UQ
  stimulus: 在 UnalignQueue 有 1/2 项时施加覆盖头部/尾部/边界 sqIdx 与 flag 的 redirect，检查当拍及之后请求 ready 与第二页复用。
  observation: unalignQueueReq ready、writeToSbuffer 第二页 paddr、forward s2Resp、后续第二页请求与外部请求历史。 采样相位：在 redirect 当拍、后续 unalignQueueReq
    ready 拍与第二页 fire/forward 响应拍采样。
  comparison: 独立 2 项队列 + 取消模型比较保留/取消集合、enqPtr 回收、ready=0（redirect 拍）、幸存顺序与新复用第二页 PA；已取消第二页不得再被 forward 命中。 完成义务：取消集合在 redirect
    后不再入队或命中，幸存项按序释放，回收后的槽在有限窗口内可复用并给出正确第二页 PA。
- id: CK-CAP-FULL
  requirement: FC-CAP-FULL
  stimulus: 在合法账本下逐步填满 64 物理/128 虚拟边界并触发读写释放，测试 63/64/127/128 附近与 full 释放后新发行（参数边界标 open）。
  observation: io_sqFull、io_sqEmpty、io_physicalUpperSqIdx、io_sqDeqPtr、下游完成与外部账本。 采样相位：每拍上升沿采样 io_sqFull/io_sqEmpty/physicalUpperSqIdx/sqDeqPtr，并按寄存延迟对齐容量账本。
  comparison: 比较 full 置位/释放与容量账本及寄存延迟；full 时不越代发行/不丢事务；full 阈值与 SqPtr flags 未确认项保留 open 不强行定论。 完成义务：容量内已接受事务在有限窗口内全部完成且不越代、不丢失；full
    阈值未确认项保留 open。
- id: CK-CAP-DRAIN
  requirement: FC-CAP-DRAIN
  stimulus: 合法停止新发射，在公平下游消费与背压下让混合 UID 队列排空，并让占用跨 forceWrite 阈值。
  observation: io_sqEmpty、全部完成 handshake、sqDeqPtr/sqDeq、forceWrite/flush、外部 UID 账本。 采样相位：每拍上升沿采样 io_sqEmpty 与全部完成 handshake，排空拍数按公平消费窗口统计。
  comparison: 所有已接受 UID 恰好完成一次并最终 sqEmpty 为真；统计排空拍数/外部公平假设并标出上界未确认；不得以超时上界替代完成义务。 完成义务：停止发射后所有已接受 UID 在公平下游有限窗口内各完成一次并最终 sqEmpty=1；不得以超时上界替代完成义务。
- id: CK-CONCURRENT
  requirement: FC-CONCURRENT
  stimulus: 固定种子生成合法混合并发流（多 lane dispatch、STA/STD、forward、普通/NC/MMIO/CBO/zero、背压、redirect/复用、多圈回绕）。
  observation: 逐拍全部公开输入/输出采样与独立 UID/地址/数据账本。 采样相位：在固定种子运行中逐拍采样全部公开输入/输出，并在各自握手上升沿记账。
  comparison: 按独立账本逐笔核对完成一次、顺序/许可/数据/forward/invalid 标记与最终排空；错误重放按合同判定，不用模型内部状态作刺激或答案。 完成义务：所有已接受 UID 在有限窗口内各完成一次并最终排空，顺序/许可/数据/forward/invalid
    标记与独立账本一致。
- id: CK-FAULT
  requirement: FC-FAULT
  stimulus: 静态审阅列出的合法域内不变量与非法域单列探针；不把非法端口压力混入正常功能用例。
  observation: 公开输出错误/异常/完成异常与静态断言条件位置；生成 RTL 无断言端口。 采样相位：在合法域每个关键握手与每拍核对独立不变量，静态审阅条件按源码位置定位。
  comparison: 合法域比较独立不变量；若合法输入触发可观察错误保留普通 FAIL/反例；不可达条件需独立 producer 合同证据，否则保持 open/INCOMPLETE。 完成义务：合法域不变量持续成立或保留普通 FAIL 反例；不可达条件需独立
    producer 合同证据，否则保持 open/INCOMPLETE。
```
