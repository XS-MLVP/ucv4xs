
# UncacheEntry 设计规格

## 范围与来源

本次 DUT 为 `UncacheEntry`（`UncacheEntry/UncacheEntry.sv` 顶层，对应 `UncacheEntry/LoadQueueUncache.scala:34` 的 `class UncacheEntry(entryIndex: Int)` 在 `entryIndex=0` 时的生成特化）。工程入口由 `ut_project/results/input_inventory.json` 记录：testbench `uncacheentry`、environment `env/__init__.py`、tests `tests`、design spec `docs/spec/design/UncacheEntry.md`、verification spec `docs/spec/verification/UncacheEntry.md`。RTL 输入为 `UncacheEntry/UncacheEntry.sv`（sha256 `93ca5e7b3da58b6a5b73c70a6f6784268f65720cfb126e6db9d187a72adc7752`）和 `UncacheEntry/LoadQueueUncache.scala`（sha256 `294474a8488200c1027dcae1e7098dbc23163d7c03ccfcc2e6e61a07a7cfbd1f`）；构建文件清单 `UncacheEntry/filelist.f` 仅包含 `UncacheEntry.sv`。

本次资料模式为 `derive`：`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`、`document_paths=null`，没有登记为独立输入资料的规格文本。工作区内存在前序验证侧整理材料 `UncacheEntry/design__uncache-entry.md`、`UncacheEntry/design__README.md`、`UncacheEntry/verification__README.md`、`UncacheEntry/verification__plan.md`，但未被盘点为独立设计依据，且 `design__README.md` 自述为“验证侧整理，未声明设计 owner 批准”。因此本规格中的所有行为要求都只能从 RTL 与该前序整理材料推断，标为 `inferred`；缺少设计负责人确认的独立接口/微架构规格，不能标为 `confirmed`。

参数与版本：`entryIndex=0`（`uncacheState` 为 3 位枚举，5 个状态；`slaveId` 4 位；`mid` 7 位；`sid` 4 位；ROB 指针 `flag` + 8 位 `value` + `isFormer`；LQ 指针 `flag` + 7 位 `value`；`paddr` 48 位；`vaddr` 50 位；`fullva`/`gpaddr` 64 位；`mask` 16 位输入、8 位输出；`data` 64 位）。该特化删除了 `uncache.req.id` 输出以及 `mmioWakeup.ready`/`ncWakeup.ready` 输入（ID0 上恒为可接收），另删除了 `flush` 输出、`uncache.resp.ready`、`rob.mmioBusy` 与若干未消费 payload 字段（详见下文观察精度）。

## 接口、时钟与复位

对照 `UncacheEntry/UncacheEntry.sv` 模块头（行 46–142）与两个时序块（行 238–353）：

- **时钟与复位**：单时钟 `clock`（上升沿触发）；`reset` 为输入、高有效异步复位。异步复位块（行 238–298）只清 `req_valid`、`slaveAccept`、`uncacheState`(=`s_idle`=0)、`nderr`、`derr`、`respAccept`、`needFlushReg` 和 `pendingPtr_next_r`(flag/value[7:0]/isFormer)。第二时序块（行 299–353）无复位：`req` 全部字段、`slaveId`、`uncacheData`、`exception` 元信息位和 `io_exception_valid_REG` 均无复位初值；`io_exception_valid_REG` 每拍采样 `writeback`，需在复位期间至少出现一个时钟沿（此时状态为 idle、`writeback=0`）后才为 0。复位后 `allocated`、`slaveId.valid`、wakeup/Out 有效、`uncache.req.valid`、`mmioSelect` 立即为空闲/无效。
- **状态编码**：`uncacheState` 3 位，5 个状态：`s_idle=3'h0`、`s_req=3'h1`、`s_resp=3'h2`、`s_wakeup=3'h3`、`s_wait=3'h4`（scala L72；RTL 行 200–205）。
- **尺寸单位**：地址/数据为位宽向量；`lqIdx` 为 flag+7 位 value；ROB 指针为 flag+8 位 value+`isFormer`；异常向量在 top 只导出部分位（见观察精度）。

| 端口（生成 top） | 方向 | 位宽 | 说明 / 定位 |
|---|---|---|---|
| `clock` / `reset` | in | 1 / 1 | 单上升沿时钟 / 高有效异步复位 |
| `io_redirect_valid` | in | 1 | redirect 有效 |
| `io_redirect_bits_level` | in | 1 | Redirect level 标志 |
| `io_redirect_bits_robIdx_flag` / `_value` / `_isFormer` | in | 1 / 8 / 1 | redirect ROB 指针 |
| `io_rob_pendingPtr_flag` / `_value` / `_isFormer` | in | 1 / 8 / 1 | ROB pendingPtr（MMIO 发起年龄比较） |
| `io_req_valid` | in | 1 | 请求保存有效（Valid-only，无 ready） |
| `io_req_bits_uop_exceptionVec_{23,21,15,13,7,6,4,3}` | in | 8×1 | 请求携带的异常位 |
| `io_req_bits_uop_robIdx_flag` / `_value` / `_isFormer` | in | 1 / 8 / 1 | 请求 ROB 指针 |
| `io_req_bits_uop_lqIdx_flag` / `_value` | in | 1 / 7 | 请求 LQ 指针 |
| `io_req_bits_vaddr` / `paddr` / `fullva` / `gpaddr` | in | 50 / 48 / 64 / 64 | 地址字段 |
| `io_req_bits_mask` | in | 16 | 字节 mask，输出时按 paddr[3] 选 8 位 |
| `io_req_bits_nc` / `mmio` / `memBackTypeMM` / `isHyper` / `isForVSnonLeafPTE` | in | 5×1 | 类型与控制字段 |
| `io_uncache_req_ready` | in | 1 | 总线请求 ready（父级仲裁/流水后） |
| `io_uncache_idResp_valid` / `_bits_mid` / `_bits_sid` | in | 1 / 7 / 4 | ID 响应广播 |
| `io_uncache_resp_valid` / `_bits_data` / `_bits_error` / `_bits_nderr` | in | 1 / 64 / 1 / 1 | 响应；top 无 resp.ready（源码恒 true） |
| `io_mmioOut_ready` / `io_ncOut_ready` | in | 1 / 1 | 消费侧 ready（LDU bypass 匹配） |
| `io_allocated` | out | 1 | =`req_valid` |
| `io_mmioSelect` | out | 1 | =(`uncacheState!=0`) && `req_mmio` |
| `io_slaveId_valid` / `_bits` | out | 1 / 4 | =`slaveAccept` / `slaveId` |
| `io_mmioWakeup_valid` / `_bits_flag` / `_bits_value` | out | 1 / 1 / 7 | MMIO wakeup 与 `lqIdx` |
| `io_ncWakeup_valid` / `_bits_flag` / `_bits_value` | out | 1 / 1 / 7 | NC wakeup 与 `lqIdx` |
| `io_mmioOut_valid` / `_bits_uop_exceptionVec_19` / `_5` / `_bits_uop_lqIdx_flag` / `_value` / `_bits_debug_paddr` | out | 1 / 1 / 1 / 1 / 7 / 48 | MMIO 消费输出与 paddr |
| `io_mmioRawData_lqData` | out | 64 | 由 `uncacheData` 直驱，供 MMIO 数据观察/消费 |
| `io_ncOut_valid` / `_bits_uop_exceptionVec_19` / `_5` / `_bits_uop_lqIdx_flag` / `_value` / `_bits_paddr` / `_bits_data` | out | 1 / 1 / 1 / 1 / 7 / 48 / 64 | NC 消费输出与数据 |
| `io_uncache_req_valid` / `_bits_robIdx_flag` / `_value` / `_isFormer` / `_bits_addr` / `_bits_vaddr` / `_bits_mask` / `_bits_nc` / `_bits_memBackTypeMM` | out | 1 / 1 / 8 / 1 / 48 / 50 / 8 / 1 / 1 | 总线请求；无 id 输出 |
| `io_exception_valid` / `_bits_uop_exceptionVec_{23,21,19,15,13,7,6,5,4,3}` / `_bits_uop_robIdx_*` / `_bits_fullva` / `_bits_gpaddr` / `_bits_isHyper` / `_bits_isForVSnonLeafPTE` | out | 1 / 10×1 / 1+8+1 / 64 / 64 / 1 / 1 | 消费后一拍异常报告 |

源码有而生成 top 无的 IO：`flush`（入口内部仍存在但未导出，父级未消费）、`uncache.req.bits.id`（entryIndex=0 常量 0，父级按常量使用，scala L189）、`uncache.resp.ready`（恒 true，scala L194）、`mmioWakeup.ready`/`ncWakeup.ready`（父级将本地 wakeup 输出 ready 恒置 true，scala L461/L464）、`rob.mmioBusy`（DontCare，scala L176；父级以 `mmioSelect` 生成自己的 mmioBusy，scala L484）、`mmioOut.bits.data`、`mmioOut.bits.debug.{isMMIO,isNCIO,vaddr}`、`mmioRawData.{uop,addrOffset}` 等未导出字段（见观察精度）。

## 责任边界

| 行为族 | 本层责任 | 上层/环境承接 | 依据状态 |
|---|---|---|---|
| 请求保存与占用 | 保存一条 MMIO 或 NC load 的完整请求字段，输出 `allocated`，清 `slaveAccept` 与 `nderr/derr`，flush 优先于新请求；writeback/flush 释放 | 上层 FreeList 保证只在无所有者时分配；父级只在 `mmio \|\| nc` 且无异常/replay 时入队（scala L343–377）；重复写活动 entry 的 XSError 未保留于生成 top，属非法输入 | inferred |
| 发起条件 | NC 立即发起；MMIO 需保存的 ROB 指针相对一级寄存后的 `rob.pendingPtr` 满足 `isNotAfterSlot` 展开式 | ROB pendingPtr 编码与合法性、`isNotAfterSlot`/`GatedRegNext` 定义（HasCircularQueuePtrHelper，未提供）由上层/工具库提供；redirect 编码由上层提供 | inferred |
| 总线请求 | `s_req` 且无 needFlush 时输出 valid 与全部 payload，背压下保持至 ready 握手；mask 按 `paddr[3]` 选低/高 8 位；同拍 needFlush 撤销 valid | 总线仲裁、AddPipelineReg 与请求 ID 路由（父级用 entryIndex=0 常量，`req.id` 在 top 裁剪）由父级 LoadQueueUncache 承担 | inferred |
| ID 绑定 | 仅当 `req_valid` 且 `idResp.valid` 且 7 位 `mid==0` 且无更高优先级 flush/新 req/writeback 时锁存 `sid` 并置 `slaveId.valid` | 父级按 `mid==entryIndex` 门控后连接 entry（scala L434–436）；对 entry0 生产可达的 idResp 恒为 mid==0，非零 mid 为端口防御路径；data 响应按 `slaveId.valid && slaveId.bits==resp.id` 路由（L439–441） | inferred |
| 响应保存 | 在 `resp_valid && !respAccept` 时保存 64 位 data、`nderr`、`error`，由 `respAccept` 限制单次接受；`s_resp` 遇到响应时按取消位决定 flush 或进 wakeup | 仅在总线请求握手后、等待回包阶段送入合法响应（每请求至多一次）；top 无 resp.ready（恒可接收） | inferred |
| wakeup | `s_wakeup` 中按请求类型输出对应 NC/MMIO wakeup 一拍，携带原 LQ 指针（`lqIdx`）；`~needFlushReg` 门控；同拍 needFlush 不屏蔽当拍 wakeup | 父级 arbiter 汇聚各 entry wakeup 并本地置 ready=true（scala L456–466）；本 top 无 wakeup.ready 背压，ID1~15 背压不属于本 top | inferred |
| 消费输出 | `s_wait` 中按 `req.nc` 输出 ncOut/mmioOut valid（不按 needFlush 屏蔽）、数据、LQ 指针、地址、两个响应错误位；背压下保持；握手后释放；`mmioSelect` 反映非 idle MMIO | LDU 消费与 replay/bypass 由上层承担（父级按 lqIdx 匹配 driving ready，scala L492–550）；数据 MMIO 走 mmioRawData.lqData、NC 走 ncOut.bits.data | inferred |
| 异常报告 | 每次实际消费后一拍输出原请求元信息与两个响应错误位，单周期 valid，无错误也报告；bit5=nderr、bit19=derr | 父级异常汇聚用 `selectByFu(LduCfg)` 选位并读 exceptionInfo（scala L468–481）；FuConfig.LduCfg 与 ExceptionNO 定义未提供 | inferred |
| redirect 取消 | 按 ROB 指针年龄/level 判定 needFlush；needFlushReg 保存延迟取消；不同阶段采用即时或延迟 flush；wait 阶段随 writeback 或取消释放并保留同拍可见性 | redirect 的产生时机与合法性、`RobPtr.needFlush` 定义由上层承担（HasCircularQueuePtrHelper 未提供） | inferred |
| 复位与重用 | 异步复位清空控制寄存器和状态；异常元信息/req payload 等无复位；重用不继承旧有效 sid/error/data/取消状态 | 复位策略与时钟/初始化由环境提供；无效拍 payload 不比较 | inferred |

不负责范围：父级 `LoadQueueUncache` 的入口排序/过滤、FreeList 分配与回滚、MMIO/NC 仲裁、AddPipelineReg、sid/mid/id 路由与 bypass 组合；ID1~15 的部分与父级 wakeup.mmio/后端仲裁；`req.id` 输出端口（实际 top 已删除，不能伪造）；`rob.mmioBusy` 输出（源码为 DontCare，未导出，父级以 mmioSelect 重算）；`flush` 直接观测（内部信号未导出）。

### 合法输入域与父子级接线

- **请求入口**：父级 `LoadQueueUncache` 仅当 `s2_enqueue = s2_valid && !s2_has_exception && !s2_need_replay && (req.mmio || req.nc)` 时经 FreeList 分配槽位写 entry（scala L343–377）。合法 req 满足：entry 空闲（`allocated=0`，或同拍 flush 丢弃旧请求）；`req.mmio` 或 `req.nc` 至少一个为 1；`req.mmio`/`req.nc` 互斥为命名语义推断（RTL 无显式断言；若同时为 1，wakeup 两路同时有效且 Out 走 NC 分支，需上层合同确认）；重复写活动 entry 属非法输入（源码 `XSError` 未保留在生成 top）。
- **请求字段**：`req.uop.robIdx` 与 `rob.pendingPtr` 为同一 ROB 环形指针编码（flag/value/isFormer）；年龄比较由 `HasCircularQueuePtrHelper` 定义，该文件不在工作区输入中，`isNotAfterSlot`/`needFlush` 只按 RTL 展开式作为候选观察。
- **idResp**：父级按 `i.U === io.uncache.idResp.bits.mid` 才连接 entry（scala L434–436）；对 entry0 生产可达的 idResp 恒为 mid==0。本 top 端口保留 7 位 mid 并完整比较，非零 mid 是端口级防御输入而非父级可达输入。
- **resp**：父级仅当 `slaveId.valid && slaveId.bits === io.uncache.resp.bits.id` 才把总线响应接到 entry（scala L439–441）；`resp.bits.id` 由 entry 的 req.id 常量 0 决定。合法 resp 在请求已发出、sid 已绑定后到达且每请求至多一次；top 无 resp.ready（恒可接收）。
- **uncache.req.ready**：父级在前置 AddPipelineReg 前对 mmio（单路）与 nc（TwoLevelRRArbiter）仲裁（scala L389–454），再过一级流水输出；entry 可见任意背压。
- **Out ready**：父级把 LDU bypass 的 `ncMatch/mmioMatch`（按 `lqIdx` 匹配 replay）作为 entry 的 `ncOut.ready/mmioOut.ready`（scala L492–550）；消费只在 LDU 发起对应 lqIdx replay 时发生；合法域假定同一 lqIdx 至多匹配一个活动 entry。
- **wakeup**：父级用 `arbiter` 汇聚各 entry 的 `mmioWakeup`/`ncWakeup` 并置本地 `ready=true`（scala L456–466）；本 top 无 wakeup.ready，按“恒被接收”建模。父级多 entry 仲裁/背压不属于本 top 端口。
- **redirect/rob**：`redirect` 为全核广播，`rob.pendingPtr` 来自 ROB；`Redirect`/`RobLsqIO`/`RobPtr` 的定义及合法性（level、isFormer、跨环）不在工作区输入中。
- **redirect 命中判定（覆盖补测依据，inferred）**：由 RTL 展开谓词（`UncacheEntry/UncacheEntry.sv` 行 183–194，对应 scala L88-L95）在可明确区分的边界上有：同 flag/value 且同 isFormer 时 level=1 满足 needFlush（同项 level 门控命中项）；同指针同 isFormer 但 level=0 不满足；同 flag 且 req.value < redirect.value（当前请求更老）不满足；同 flag 且 req.value > redirect.value 满足。本轮仅以这些边界构造命中/不命中测试；跨环 flag 差异、former/latter 组合与 160 项半环语义仍需 `HasCircularQueuePtrHelper`/`RobPtr`/`Redirect` 定义独立确认。
- **复位**：由验证环境提供，高有效异步；复位期间与释放后的首拍时序见“接口、时钟与复位”。

## 主要风险

1. **依据状态风险**：所有要求均为 `inferred`，没有独立设计规格或设计 owner 确认；后续阶段不能把推断当作 `confirmed` 验收，硬件通过结论需要补充权威资料。
2. **特化范围风险**：本次仅 `UncacheEntry`（ID0），`mid==0`、`wakeup.ready` 常量删除；不能据此推断 ID1~15 或父级路由/仲裁正确。
3. **合法输入域风险**：`req` 为 Valid-only 无 ready；重复写活动 entry、未经总线握手的响应、非本 entry 的响应路由均属父级不可能发送的非法输入，测试必须按合法域构造，不能把非法探针当功能反例。
4. **相位与取消风险**：`rob.pendingPtr` 经过一级寄存后才参与 MMIO 发起；wakeup 仅受已寄存取消位 `needFlushReg` 屏蔽，当前拍 redirect 不直接屏蔽；Out 阶段不按当前 redirect 屏蔽 valid；wait 阶段同拍消费与 redirect 仍可能产生消费与下一拍异常报告。这些是 RTL 保留行为，必须逐拍核对而不是按直觉修正。
5. **观察精度风险**：`mmioRawData`、`slaveId.bits`、无效阶段的 payload 在无 valid 时无意义；`uncache.req` 无 `id` 端口；`mmioSelect` 表示非 idle 且为 MMIO，不等于总线握手。
6. **构建与输入风险**：未提供 `outside_review_files` 信息且 `document_paths` 为空；RTL 仅包含 `UncacheEntry.sv` 单文件（`filelist.f`），构建配方未登记，需按实际仿真器构建并核对回执。

## 观察精度与端口裁剪

三向核对（语义/源码读写者/实际导出端口）以 `guide_doc/ut_contracts.md#观察点` 和 requirements-boundary/observation-precision Skill 的方法执行。源码写者/读者位置：`UncacheEntry/LoadQueueUncache.scala`（entry 行 34–275，父级接线行 277–630）与生成端口 `UncacheEntry/UncacheEntry.sv` 行 46–142。表中“未证明”项不计入通过范围，需按关闭条件补齐。

| id | 字段/行为 | 内部语义宽度/源码位置 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-REQ-ID | `uncache.req.bits.id` | `entryIndex.U`（scala L189，此处 0） | 无（top 删除） | 父级总线请求 id；对 entry0 恒 0 | 已证明（常量裁剪，结构证据） | 无 | 父级 LoadQueueUncache | 无法动态激励 id；对 entry0 无信息损失，不得伪造端口 |
| OBS-FLUSH | 内部 `flush` 组合信号 | 1 bit 组合（scala L42,L174） | 无导出（内部 wire；父级未使用 entry.flush） | 父级不消费；验证需其后果 | 已关闭（父级无消费者） | 无 | 本层内部 | 不能直接观测 flush 拍；需由 allocated/state 派生输出与下一拍状态推断，同拍取消通过 uncache.req.valid/wakeup/Out/exception 间接核对 |
| OBS-MMIO-DATA | `mmioOut.bits.data` | 64 bit（scala L232） | `io_mmioRawData_lqData`（RTL L453，=`uncacheData`） | 父级 bypass 从 `respMatchMMIOData.lqData` 取 MMIO 数据（scala L527） | 已证明（替代端口同源） | 无 | 父级 LDU bypass | mmioOut.bits.data 本身不可观察；与 mmioRawData.lqData 同源 uncacheData |
| OBS-MMIO-PADDR | `mmioOut.bits.debug.paddr` | 48 bit（scala L235） | `io_mmioOut_bits_debug_paddr` | 父级 bypass 使用 debug.paddr（scala L526） | 已证明 | 无 | 父级 | `debug.isMMIO/isNCIO/vaddr` 未导出且父级未消费 |
| OBS-MMIO-RAW-META | `mmioRawData.{uop,addrOffset}` | bundle（scala L238–239） | 无（top 只导出 lqData） | 父级声明 `matchedAddrOffset` 来自 addrOffset（scala L530）但该变量之后未再消费 | 当前消费者未使用→关闭；若后续新增消费者需重新判定 | 若消费者开始使用 addrOffset/uop 则需要导出 | 父级 | 当前不影响现有下游，但属未证明的潜在接口缺口 |
| OBS-OUT-UOP | ncOut/mmioOut 的完整 uop | LqWriteBundle | 仅 exceptionVec_5/19 与 lqIdx.flag/value（及 paddr/数据） | 父级 bypass 用 lqIdx 匹配、exceptionVec_5/19 与 paddr（scala L504–530）；其余元信息走 exception 端口（L468–481） | 已证明（消费者字段齐全） | 无 | 父级 | 不能在这些端口核对完整 uop；异常元信息从 exception 端口核对 |
| OBS-EXC-VEC | 异常向量语义宽度 | LqWriteBundle.exceptionVec；输入只导出 8 位，输出只导出 10 位（含新增 bit5/19） | `io_req_bits_uop_exceptionVec_{23,21,15,13,7,6,4,3}`、`io_exception_bits_..._{23,21,19,15,13,7,6,5,4,3}`、out `exceptionVec_5/19` | 父级 exceptionInfo 用 `selectByFu(LduCfg)` 选位（scala L473），并依赖 ExceptionNO 编号 | 未证明/承接：缺 LduCfg 与 ExceptionNO 定义，无法确认导出子集覆盖 `selectByFu(LduCfg)` 全部选位 | 取得 FuConfig.LduCfg（选位掩码）与 ExceptionNO 定义并核对子集；缺位需记录导出缺口 | 父级异常汇聚 / FuConfig | 异常向量完整语义不可全部观察；bit5/bit19 名称映射为源码命名推断；未导出位不得当作通过 |
| OBS-ROB-AGE | needFlush/isNotAfterSlot 年龄谓词 | RobPtr flag+8+isFormer；Redirect level（scala L89,L126–129） | 输入端口全部可见，谓词内部组合不导出 | 上游 Redirect/RobPtr 编码合同 | 未证明/承接：HasCircularQueuePtrHelper/RobPtr/Redirect 定义未提供 | 取得指针/redirect 定义与年龄规则，复核 RTL 展开式 | 上层 ROB/前端 | 只能验证 RTL 展开式在样本上的行为，不能证明年龄语义与规范一致 |
| OBS-PAYLOAD-INVALID | 无复位的 req 字段/slaveId/uncacheData/exception 位 | 各端口位宽（RTL L299–353） | 各输出端口但无对应 valid 时 | 无（消费者仅在 valid 拍采样） | 已关闭（无效阶段不比较；仅合法握手/有效拍观察） | 无 | 本层 | 复位后/首笔请求前这些字段值无保证；比较器不得在无效拍比较，也不得用其补零 |
| OBS-WAKE-READY | wakeup ready/背压 | DecoupledIO（scala L55,L59） | 无（top 删除 ready） | 父级 arbiter 汇聚，本地 ready=true（scala L461–466） | 按 top 定义关闭（恒接收）；父级多 entry 仲裁不在本 top | 父级 arbiter 行为另属上层 | 父级 LoadQueueUncache | 本 top 只证明无条件产生一拍 wakeup，不证明父级仲裁 |
| OBS-MASK-HALF | `req_mask[15:0]` → mask[7:0] | 16→8 由 paddr[3] 选择（scala L188） | `io_uncache_req_bits_mask` | 总线请求为 8 位字节 mask | 已证明（选择为功能点，未被选半字节按当前总线接口不需要） | 取得总线 mask 合同确认按 paddr[3] 选半 | 上层总线 | 单个请求无法同时观察两半；用 paddr[3]=0/1 两个样本覆盖两半 |
| OBS-MMIOBUSY | `rob.mmioBusy` | 1 bit DontCare（scala L176） | 无导出 | 父级用 mmioSelect 计算 mmioBusy（scala L390,L484） | 已证明（本层不驱动，父级重算） | 无 | 父级 | 不能把 top 未导出当作遗漏；mmioBusy 在父级由 mmioSelect 观测 |

## 独立资料缺口与确认动作

1. **独立设计/接口规格**：`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`、`document_paths=null`；只有 RTL 与未登记的前序验证侧材料，无设计 owner 批准的独立资料。需提供设计负责人确认的 UncacheEntry 接口/微架构规格（覆盖 req Valid-only 保存语义、mmio/nc 互斥、响应协议与单次接受、字节 mask 选择、取消时序、异常位映射、复位范围）并纳入任务输入后重启，再用 `UTProject(action="inspect")` 核对；在此之前全部 FC 保持 `inferred`，不能宣称 hardware pass 的 confirmed 依据。
2. **ROB 指针与 redirect 语义**：`RobPtr.needFlush`、`isNotAfterSlot`、`Redirect`/`RobLsqIO` 与 `GatedRegNext`（HasCircularQueuePtrHelper/utility）定义不在工作区；需提供相应源码/规格以确认 `needFlush`（scala L89）和 MMIO 发起年龄谓词（L126–129）的期望规则与跨环/former 语义。
3. **异常向量定义**：需提供 `FuConfig.LduCfg` 的 `selectByFu` 选位掩码与 `ExceptionNO` 编号定义，确认 top 导出的 10 位子集（尤其 bit5=loadAccessFault、bit19=hardwareError）完整覆盖父级消费所需位。
4. **父级依赖组件**：`LoadQueueUncache` 可见部分之外的 `arbiter`/`TwoLevelRRArbiter`/`AddPipelineReg`/`BitMapFreeList` 源码与父级合同未提供，父级路由、仲裁与 wakeup 背压行为不在本 top 已证明范围。
5. **未登记前序材料**：`UncacheEntry/design__*.md`、`UncacheEntry/verification__*.md` 为验证侧整理且未在启动时登记为独立输入，仅作为线索；如需作为 `confirmed` 依据，须由设计 owner 确认、放入登记输入并重启任务重新盘点。

## 覆盖目标

- 功能覆盖：每个功能组（FG）下的所有需求（FC）至少有 active 场景与 planned 检查点；planned 单元通过 `ut_check` 在真实 DUT 比较位置执行并逐笔核对，不以声明式 bin 或场景标记代替实际采样。
- 边界覆盖：MMIO/NC 两类型、ROB 年龄 former/latter 与跨环、mask 两半、`paddr[3]` 真假、`mid` 全 7 位正反路由（尤其高位别名）、`sid` 0~15、四种响应错误组合、8 个输入保留异常位、三处背压（`uncache.req.ready`、`mmioOut.ready`、`ncOut.ready`）、五个阶段 redirect 与 reset、消费后异常相位、重用隔离。
- 原生覆盖：`ut_line_coverage=true` 且仿真器为 Verilator，采集行覆盖；零点逐项按 `guide_doc/ut_coverage.md` 归因（gap/justified/optional），不得通过删 bin、降低 goal、缩小交叉或扩大排除取得绿色结果。
- 不默认要求所有指标 100%；缺口须区分缺要求、缺用例、缺观察或有依据的不适用。

## 退出条件

本次交付区分两种口径：

1. **硬件通过（必须满足）**：所有 active 场景在真实 DUT 上执行；所有 planned `ut_check` 单元实际比较并通过；不存在未归因的真实 FAIL、ERROR 或设施错误；设计依据已确认（`confirmed` 独立来源）或关键推断项已由设计负责人确认；原生覆盖零点全部按 `guide_doc/ut_coverage.md` 处置且无必验缺口；报告由 `UTProject(action="summary")` 生成并绑定本轮 run/nodeid。当前所有要求为 `inferred`，在补充独立规格前不能宣称硬件通过。
2. **报告交付（可如实披露未完成范围）**：在无法补齐独立规格或存在真实 FAIL/未测项时，可交付如实报告：列出已测用例与通过/失败数量、真实 FAIL 的归因与证据（run/nodeid/波形窗口）、未运行或不可观察范围、缺少的权威资料及下一步。此类交付不冒充硬件通过，保留 FAIL 或 INCOMPLETE，并明确残余责任与关闭条件。

阶段推进要求：每阶段完成 `SetCurrentStageJournal` 记录，再调用 `Check`/`Complete`；真实 FAIL 保留为 FAIL，不得用删除断言、放宽断言或 `assert False` 占位掩盖失败。

## 结构化设计合同

```yaml
kind: design
dut: UncacheEntry
behavior_groups:
  - id: FG-ALLOC
    behavior: 请求保存与占用状态（req Valid-only 保存、allocated、flush 优先、字段寄存、错误位清除）
    source: UncacheEntry/LoadQueueUncache.scala#L97-L114
    responsibility: 本层 UncacheEntry 保存一条请求；合法分配与不覆盖活动 entry 由上层 FreeList 承接
    requirements: [FC-ALLOC]
  - id: FG-ISSUE
    behavior: 发起条件（NC 立即发起；MMIO 需保存 ROB 指针不晚于一级寄存后的 rob.pendingPtr）
    source: UncacheEntry/LoadQueueUncache.scala#L125-L137
    responsibility: 本层判断发起条件；ROB 指针编码与合法性由上层承接
    requirements: [FC-ISSUE]
  - id: FG-REQ
    behavior: 总线请求输出在背压下保持，mask 按 paddr[3] 选择，握手后进入等待响应
    source: UncacheEntry/LoadQueueUncache.scala#L139-L145,L181-L192
    responsibility: 本层输出请求；父级仲裁与 req.id 路由由 LoadQueueUncache 承接
    requirements: [FC-REQ]
  - id: FG-ID
    behavior: 仅 mid 等于本 entry ID 且存在所有者时绑定 sid 并置 slaveId.valid；有效期间 sid 保持，释放只清 valid 而寄存器保留旧值
    source: UncacheEntry/LoadQueueUncache.scala#L80,L107-L109,L178-L179
    responsibility: 本层按 entryIndex=0 匹配 mid 并保存 sid；其他 mid 与 sid 路由由父级承接
    requirements: [FC-ID]
  - id: FG-RESP
    behavior: 响应数据与 nderr/error 在合法响应时保存且只接受一次，按取消位决定是否继续或 flush
    source: UncacheEntry/LoadQueueUncache.scala#L147-L155,L197-L207
    responsibility: 本层保存响应；响应 valid 的合法送达由父级路由承接
    requirements: [FC-RESP]
  - id: FG-WAKE
    behavior: 收到响应后向 LDU 发出对应类型 wakeup 并携带原 LQ 指针，被已登记取消抑制后进入 wait
    source: UncacheEntry/LoadQueueUncache.scala#L157-L164,L241-L244
    responsibility: 本层产生 wakeup；ID0 无 wakeup ready 背压，ID1~15 背压不属本 top
    requirements: [FC-WAKE]
  - id: FG-OUT
    behavior: 消费输出在背压下保持数据、LQ 指针、地址与错误位，握手后释放；mmioSelect 反映非 idle MMIO
    source: UncacheEntry/LoadQueueUncache.scala#L165-L177,L209-L240
    responsibility: 本层输出并释放；LDU 消费与 bypass 由上层承接
    requirements: [FC-OUT]
  - id: FG-EXC
    behavior: 每次实际消费后一拍报告原请求元信息与响应错误，单周期 valid，无错误也报告
    source: UncacheEntry/LoadQueueUncache.scala#L246-L249
    responsibility: 本层报告异常元信息；异常汇聚由父级承接
    requirements: [FC-EXC]
  - id: FG-FLUSH
    behavior: redirect 按 ROB 年龄判定取消，不同事务阶段采用立即或延迟取消，保留当前拍可见性细节
    source: UncacheEntry/LoadQueueUncache.scala#L88-L95,L126-L171,L182
    responsibility: 本层响应 redirect；redirect 产生时机与编码由上层承接
    requirements: [FC-FLUSH]
  - id: FG-RESET
    behavior: 复位清空占用、状态、sid 有效与取消/响应标志，复位后无旧事务完成
    source: UncacheEntry/LoadQueueUncache.scala#L67-L88
    responsibility: 本层复位响应；复位序列由环境提供
    requirements: [FC-RESET]
  - id: FG-REUSE
    behavior: 正常完成或取消后的重用不继承旧 sid/error/data/取消状态；空闲时禁用输入不产生副作用
    source: UncacheEntry/LoadQueueUncache.scala#L67-L114,L197-L249
    responsibility: 本层隔离重用状态；上层负责合法重新分配
    requirements: [FC-REUSE]
requirements:
  - id: FC-ALLOC
    statement: "在 flush 未有效时，req.valid 保存完整请求并置 req_valid（allocated=1）、清 slaveAccept 与 nderr/derr；flush 优先于同拍 req（req 被丢弃）；writeback 或 flush 清除 req_valid 与 slaveAccept（同拍 slaveAck 与 s_wait writeback 时按 FC-FLUSH/FC-ID，writeback 触发的 flush 优先、不保留；其余见 FC-ID），slaveId 寄存器保留旧值但 valid 清 0"
    precondition: "上层 FreeList 仅对空闲 entry 送入合法请求；req 满足 req.nc 或 req.mmio 至少一个为 1；不重复写活动 entry（源码 XSError 未保留于生成 RTL，重复写属非法输入）"
    observation: "allocated 输出；保存后 req 字段经 mmioOut/ncOut/uncache.req/exception 等端口反映；flush 与 req 同拍时 allocated 与旧字段保持且不载入新请求；writeback 后 allocated 清 0"
    timing: "时钟上升沿采样；接受后下一拍 allocated=1 且 payload 反映新请求；flush 同拍丢弃 req，下一拍 allocated=0；writeback 同拍清除，下一拍 allocated=0"
    source: UncacheEntry/LoadQueueUncache.scala#L67-L77,L97-L114
    basis: inferred
    next_action: "请提供设计负责人确认的 UncacheEntry 独立接口/微架构规格并重启任务，将 inferred 提升为 confirmed"
  - id: FC-ISSUE
    statement: "s_idle 下当 req_valid 且无 needFlush 时，NC（req.nc=1）在请求已保存后的首个有效时钟沿可转入 s_req；MMIO（req.nc=0，合法域 req.mmio=1）仅在保存的 req.robIdx 相对 pendingPtr_next_r 满足 isNotAfterSlot 展开式时转入 s_req；pendingPtr_next_r 为 io.rob.pendingPtr 的寄存副本（异步复位为 0，仅值变化时更新，等价延迟一拍）；请求保存拍本身不直接输出 uncache.req.valid"
    precondition: "req_valid=1 且请求未取消；req.nc=1 或 req.mmio=1（互斥为推断）；rob.pendingPtr 与 robIdx 为合法 ROB 指针编码；needFlush=0"
    observation: "allocated 置位后 uncache.req.valid 的出现拍；req.robIdx 与连续拍 io_rob_pendingPtr 快照；mmioSelect 在非 idle 且 req.mmio 时为 1"
    timing: "状态在时钟沿由 s_idle 转 s_req；needFlush 组合阻断转换；保存拍只写 req 寄存器，下一拍评估 canSendReq"
    source: UncacheEntry/LoadQueueUncache.scala#L125-L137,L254-L264
    basis: inferred
    next_action: "请提供独立规格及 RobPtr/isNotAfterSlot/GatedRegNext 定义，确认 pendingPtr 年龄编码、半环窗口与发起时序"
  - id: FC-REQ
    statement: "s_req 且无 needFlush 时 uncache.req.valid=1，payload（robIdx flag/value/isFormer、addr=paddr、vaddr、mask=mux(paddr[3],mask[15:8],mask[7:0])、nc、memBackTypeMM）来自已保存 req 并在请求保存后保持；valid 与 ready 握手沿下一拍进入 s_resp；s_req 中 needFlush 同拍组合撤销 valid 并 flush 回 s_idle；top 无 id/cmd/data 输出"
    precondition: "状态为 s_req；请求已保存且未取消；uncache.req.ready 可任意背压；合法域不重复写活动 entry 故 payload 稳定"
    observation: "uncache.req.valid 与全部 payload 逐拍采样；握手=valid&&ready；同拍 needFlush 时 valid=0；mask 两半由 paddr[3] 选择"
    timing: "valid 自进入 s_req 起有效；握手沿转移；下一拍状态 s_resp；valid 受同拍 needFlush 组合门控"
    source: UncacheEntry/LoadQueueUncache.scala#L139-L145,L181-L192
    basis: inferred
    next_action: "请提供独立规格确认总线请求背压/payload 合同、paddr[3] 选 mask 半与 id/cmd 裁剪"
  - id: FC-ID
    statement: "slaveAck 的条件为 req_valid && idResp.valid && (idResp.bits.mid==7'h0)（不依赖 uncacheState）；同拍无 flush 且无新 req 接受时下一拍 slaveAccept/slaveId.valid=1 并锁存 idResp.bits.sid；slaveId 保持至 flush/新 req/writeback 清 slaveAccept 或下次 slaveAck 覆盖；非零 mid（含高位别名）不置 slaveAccept 且不更新 slaveId；优先级表达式为 flush/新 req 高于 slaveAck、slaveAck 高于 writeback；但 s_wait 中的 writeback 会置 flush（见 FC-FLUSH），因此同拍 slaveAck 与 writeback 时 flush 生效：下一拍 req_valid/allocated 与 slaveAccept/slaveId.valid 清 0、slaveId 不更新（valid=0 时 bits 不比较）"
    precondition: "idResp 仅在请求保存后出现；父级按 mid==entryIndex 门控后才送入本 top，故 entry0 生产可达的 mid 恒为 0，非零 mid 属端口防御路径；sid 为 4 位 0~15"
    observation: "slaveId.valid 与 slaveId.bits 在匹配/不匹配 mid 后及释放后的值；slaveId 寄存器无复位，valid=0 时 bits 无意义"
    timing: "idResp 采样沿生效，下一拍 slaveAccept 置位；清除/覆盖由同一时钟沿优先级决定"
    source: UncacheEntry/LoadQueueUncache.scala#L80,L107-L109,L178-L179
    basis: inferred
    next_action: "请提供独立规格确认 mid/sid 路由与绑定保持合同，并确认非零 mid 的合法域分类"
  - id: FC-RESP
    statement: "resp_valid && !respAccept 时（不受状态门控）锁存 uncacheData=data、nderr=resp.nderr、derr=resp.error；respAccept 在 needFlush 或 writeback 时清零，否则响应拍在 ~needFlushReg && ~needFlush 时置位并保持，使同一请求只接受第一次响应数据；s_resp 遇 resp_valid 时若 needFlush||needFlushReg 则 flush 回 s_idle，否则进入 s_wakeup；被取消的响应仍可能更新数据/错误寄存器但不产生完成输出"
    precondition: "resp 仅在 uncache.req 握手后且父级按 slaveId.valid && slaveId.bits==resp.id 路由时合法到达；每请求至多一次响应；top 无 resp.ready（恒可接收）"
    observation: "响应沿后的 uncacheData 经 ncOut.bits.data/mmioRawData.lqData；nderr/derr 经 ncOut/mmioOut exceptionVec_5/_19 与 exception 输出；状态经后续 wakeup/Out 时序体现"
    timing: "响应采样沿更新数据/错误；同拍取消组合置 flush 并使下一拍状态为 s_idle 而非 s_wakeup；respAccept 首次后屏蔽重复响应数据覆盖"
    source: UncacheEntry/LoadQueueUncache.scala#L147-L155,L197-L207
    basis: inferred
    next_action: "请提供独立规格确认响应协议、错误位语义、单次接受与取消响应处理"
  - id: FC-WAKE
    statement: "state=s_wakeup 时，req.nc 输出 ncWakeup.valid、req.mmio 输出 mmioWakeup.valid，两者均附 ~needFlushReg 门控，bits 为保存的 req.uop.lqIdx（flag/value）；top 无 ready 背压，wakeup 视为即时接收；s_wakeup 中 needFlush||needFlushReg 时 flush 回 s_idle，否则在 wakeup 有效拍下一拍进入 s_wait；合法流程进入 s_wakeup 时 needFlushReg=0，因此同拍 redirect 产生的 needFlush 仍使 wakeup 可见同时 flush 回 idle"
    precondition: "已收到合法响应且无已登记取消；req.nc 与 req.mmio 互斥且至少有一个为 1（互斥为推断）"
    observation: "ncWakeup/mmioWakeup valid 与 lqIdx 的拍级时序；无 wakeup.ready 端口；同拍 redirect 时 wakeup 与 flush 并存的结果通过下一拍状态与后续 Out 体现"
    timing: "响应后下一拍状态 s_wakeup 并输出 wakeup（正常一拍脉冲）；下一沿进 s_wait；取消时同拍 flush 下一拍 s_idle"
    source: UncacheEntry/LoadQueueUncache.scala#L157-L164,L241-L244
    basis: inferred
    next_action: "请提供独立规格确认 wakeup 相位、ID0 无背压与同拍取消可见性合同"
  - id: FC-OUT
    statement: "state=s_wait 时 req.nc=1 输出 ncOut.valid，否则输出 mmioOut.valid（valid 不按 needFlush/needFlushReg 屏蔽）；ncOut 携带 data=uncacheData、paddr、lqIdx、exceptionVec_5=nderr、_19=derr；mmioOut 携带 debug_paddr=paddr、lqIdx、exceptionVec_5/_19，数据经 mmioRawData.lqData（同一 uncacheData）；writeback=req_nc?ncOut.fire:mmioOut.fire，握手后下一拍回 s_idle 并清 req_valid/slaveAccept/respAccept；s_wait 中 needFlush 同拍 flush 回 idle，若同拍 ready 则 writeback 与 flush 同时发生，消费仍可见且下一拍 exception 仍报告；mmioSelect=(state!=0)&&req.mmio"
    precondition: "已通过 wakeup 进入 s_wait 且未提前取消；ready 可由消费侧任意拍施加，合法时按 lqIdx replay 匹配；mmio/nc 输出仅一者有效由 req.nc 决定"
    observation: "ncOut/mmioOut valid 与 payload 逐拍及握手沿；mmioSelect；数据从 ncOut.bits.data 或 mmioRawData.lqData 读取"
    timing: "valid 自进入 s_wait 起有效；握手在上升沿；下一拍状态 idle；同拍取消不撤当前拍 valid"
    source: UncacheEntry/LoadQueueUncache.scala#L165-L177,L209-L240
    basis: inferred
    next_action: "请提供独立规格确认消费保持/释放合同、无 valid 时 payload 语义及取消同拍行为"
  - id: FC-EXC
    statement: "writeback 后一拍 exception.valid=RegNext(writeback)=1，锁存原 req 元信息与响应错误，exceptionVec 子集 {23,21,15,13,7,6,4,3} 来自 req，bit5(loadAccessFault)=nderr、bit19(hardwareError)=derr，fullva/gpaddr/isHyper/isForVSnonLeafPTE/robIdx 来自原 req；无新 writeback 时有效一周期后撤回；无错误也报告；该输出寄存器不在异步复位块"
    precondition: "发生一次真实 writeback 握手；异常位编号按源码 ExceptionNO 名称映射，编号定义与 FuConfig.LduCfg 选位不在工作区"
    observation: "exception.valid 与全部输出字段相对 writeback 拍延迟一拍的值及再下一拍撤回"
    timing: "writeback 采样沿后一拍有效；保持一周期；复位后需至少一个时钟沿（writeback=0）清 exception.valid"
    source: UncacheEntry/LoadQueueUncache.scala#L246-L249
    basis: inferred
    next_action: "请提供 ExceptionNO 与 FuConfig.LduCfg 定义确认 bit5/bit19 映射及子集完整性"
  - id: FC-FLUSH
    statement: "needFlush=req_valid && redirect.valid && RTL 展开的 ROB 年龄/level 谓词；needFlushReg 在 needFlush 且未 flush 时置位、flush 时清除；flush 分状态为 s_idle/s_req 取 needFlush，s_resp 取 resp_valid&&(needFlush||needFlushReg)，s_wakeup 取 needFlush||needFlushReg，s_wait 取 needFlush||writeback；flush 清 req_valid/slaveAccept/needFlushReg，下一拍状态回 s_idle 且除 s_wait 同拍 ready 已发生的消费外不产生后续完成输出；s_req 中 needFlush 同拍组合撤 uncache.req.valid；s_wakeup 中 needFlush 不屏蔽当拍 wakeup valid；s_wait 中 needFlush 不屏蔽当拍 Out valid 且与 ready 同拍可 writeback+flush 并下一拍仍报告 exception；不命中或较老 redirect 不改变状态"
    precondition: "存在 req_valid；redirect 为上层合法 ROB redirect，其 level/robIdx/isFormer 编码符合 RobPtr/Redirect 定义"
    observation: "allocated、state 派生的 uncache.req.valid/wakeup/Out/mmioSelect、是否产生完成输出、取消后重用；内部 flush 信号未导出只能由后果推断"
    timing: "needFlush 组合影响同拍输出并决定下一个时钟沿状态；flush 优先于 req 写入；wait 阶段 writeback 与 flush 同拍时消费可见且异常报告在下一拍"
    source: UncacheEntry/LoadQueueUncache.scala#L88-L95,L126-L171,L182,L241-L243
    basis: inferred
    next_action: "请提供 RobPtr/Redirect/HasCircularQueuePtrHelper 定义确认 needFlush/isNotAfterSlot 年龄谓词与取消边界"
  - id: FC-RESET
    statement: "reset 为高有效异步复位，清 req_valid、slaveAccept、uncacheState=s_idle(0)、nderr、derr、respAccept、needFlushReg 与 pendingPtr_next_r(flag/value/isFormer)；因此 allocated、slaveId.valid、wakeup/Out、uncache.req.valid、mmioSelect 立即为空闲/无效；req 字段、slaveId、uncacheData、exception 元信息位与 exception.valid 寄存器不在异步复位块，exception.valid 需至少一个时钟沿（writeback=0）后为 0；复位后不完成旧事务，释放后可接受并完成新请求"
    precondition: "任意阶段施加 reset（由环境提供）；复位期间/释放后输入按合法域；若要检查 exception.valid 无残留需覆盖至少一个复位期间时钟沿"
    observation: "复位后 allocated/slaveId.valid/wakeup/Out/uncache.req.valid/mmioSelect 的即时值；exception.valid 在时钟沿后的值；复位后新请求完整走完"
    timing: "异步复位立即作用于控制寄存器；exception.valid 为同步寄存器需时钟沿；释放后按 s_idle"
    source: UncacheEntry/LoadQueueUncache.scala#L67-L77,L88-L95
    basis: inferred
    next_action: "请提供独立规格确认复位范围、在途取消语义与异常输出复位要求"
  - id: FC-REUSE
    statement: "新请求覆盖 req 全部字段并清 nderr/derr/slaveAccept；writeback/flush 清 req_valid/slaveAccept/respAccept 及取消状态；正常完成、取消或复位后重用不继承旧有效 sid/error/data/取消位；由于 req 字段/slaveId/uncacheData/exception 位无复位，invalid 拍输出 payload 可能保留旧值，不得在无对应 valid 时比较；空闲时禁用输入（io_req_valid=0、idResp/resp.valid=0、redirect.valid=0、无关 ready）不改变占用、状态或输出有效"
    precondition: "前一事务已完成或取消；新请求合法且入口空闲；无效拍输入保持合法默认"
    observation: "多轮同/异类型事务输出的 data/sid/error/取消状态及有效位；空闲拍 allocated 与各 valid 为 0 且无新完成"
    timing: "每轮重新分配并在合法沿完成；无效输入拍不产生副作用"
    source: UncacheEntry/LoadQueueUncache.scala#L67-L114,L197-L249
    basis: inferred
    next_action: "请提供独立规格确认重用初始化、无效拍 payload 语义与空闲无副作用"
checkpoints:
  - id: CK-ALLOC
    requirement: FC-ALLOC
    stimulus: "空闲或释放后经合法域送入 MMIO/NC 请求（含全部字段与 8 个输入异常位），另在活动事务上叠加同拍 flush vs req"
    observation: "保存拍及后续拍采样 allocated 与各输出端口保存字段"
    comparison: "与独立请求历史逐字段比较，确认 allocated/字段载入、flush 优先丢弃 req、writeback/flush 清除；完成义务：保存沿后 1 拍 allocated=1 且字段可见、writeback/flush 后 1 拍 allocated=0，超时未出现即判失败"
  - id: CK-ISSUE
    requirement: FC-ISSUE
    stimulus: "NC 最小请求；MMIO 在 robIdx/pendingPtr 的 isNotAfterSlot 各边界（相同 flag/value 的 former/latter 组合、flag 不同跨环、value 相等/大小关系）下送入"
    observation: "保存后 uncache.req.valid 出现拍与连续拍 pendingPtr 快照"
    comparison: "按独立年龄规则判断发起时机并逐拍对照 RTL 输出（oracle 规则待外部定义确认）；完成义务：NC 在 req_valid 置位后的下一拍出现 uncache.req.valid，MMIO 在年龄谓词成立的下一拍内出现，超过合法有界窗口未发起即判失败"
  - id: CK-REQ
    requirement: FC-REQ
    stimulus: "s_req 中 uncache.req.ready 施加 0/短/长背压；paddr[3]=0/1 与 mask 单/多 bit；s_req 同拍施加命中 redirect"
    observation: "握手前逐拍 req.valid 与全部 payload、握手沿与 needFlush 同拍"
    comparison: "与保存请求独立计算 mask、payload 和预期 valid 比较，背压保持且握手沿转移，needFlush 同拍撤销 valid；完成义务：ready=1 后 1 拍内完成握手并转入等待，valid 在背压期间不得消失，有限窗口内未握手即判失败"
  - id: CK-ID
    requirement: FC-ID
    stimulus: "请求保存后、响应前送入 mid==0 与非零 mid（含高位/低位变化）idResp，sid 遍历 0~15；同拍 flush/new req/writeback"
    observation: "slaveId.valid/bits 每次采样与释放后"
    comparison: "仅 mid==0 且无同拍 flush/新 req 时绑定并保持 sid；s_wait 中同拍 writeback 触发 flush 并优先于 slaveAck，下一拍清 allocated 与 slaveId.valid 且不更新 sid；非零 mid 标为端口防御检查并注明父级过滤前提；完成义务：匹配 idResp 后 1 拍 slaveId.valid=1 并保持到释放，非匹配拍不得置位"
  - id: CK-RESP
    requirement: FC-RESP
    stimulus: "总线握手后送入四种 nderr/error 组合与不同 data；重复响应；等待回包阶段施加/不施加取消"
    observation: "响应沿后的 data/error 与后续 wakeup/Out 输出、取消时是否产生完成"
    comparison: "与独立响应历史比较 data/error 且只接受一次；取消时确认无 wakeup/Out 完成输出；完成义务：合法响应后 1 拍内进入 wakeup（未取消）或回 idle（取消），重复响应不得改写已接受数据，有限窗口内无完成输出即判失败"
  - id: CK-WAKE
    requirement: FC-WAKE
    stimulus: "MMIO/NC 正常响应后观察 wakeup；在 s_wakeup 同拍施加命中 redirect"
    observation: "ncWakeup/mmioWakeup valid、类型互斥、lqIdx bits 与拍序列"
    comparison: "仅对应类型 wakeup 有效且 LQ 指针匹配保存请求；wakeup valid 受 needFlushReg 门控，同拍 redirect 保留当拍 wakeup 但下一拍回 idle（合法流程进入 s_wakeup 时 needFlushReg=0）；完成义务：进入 s_wakeup 的当拍输出一拍 wakeup，下一拍不得重复，未出现即判失败"
  - id: CK-OUT
    requirement: FC-OUT
    stimulus: "wakeup 后对 ncOut/mmioOut ready 施加短/长背压并完成消费；切换 MMIO/NC 观察 mmioSelect；s_wait 同拍施加命中 redirect（ready=0/1）"
    observation: "valid 与 payload 逐拍、握手沿、mmioSelect、下一拍释放及 exception"
    comparison: "输出 data/paddr/lqIdx/error 与独立请求及响应历史一致；握手后释放一次；同拍取消下 valid 仍可见，ready=1 时消费与 exception 发生；完成义务：ready=1 后 1 拍内完成握手并释放，背压期间 valid/payload 保持，有限窗口内未握手即判失败"
  - id: CK-EXC
    requirement: FC-EXC
    stimulus: "真实消费后观察下一拍 exception；覆盖无错误与 nderr/error 四组合及输入 8 个异常位取值"
    observation: "exception.valid 与全部导出字段相对消费拍的一拍延迟及下一拍撤回"
    comparison: "与保存请求和响应错误独立构造的期望逐字段比较，确认 bit5/19 映射、无错误仍 valid、单周期；异常位子集完整性待外部定义；完成义务：writeback 后恰好 1 拍 exception.valid=1，再下一拍撤回，未出现或持续多拍即判失败"
  - id: CK-FLUSH
    requirement: FC-FLUSH
    stimulus: "在 s_idle（等待 pendingPtr）、s_req（等待 ready）、s_resp（等待 resp_valid，含先发生 needFlush 才来 resp）、s_wakeup、s_wait 各阶段施加命中/不命中/较老 redirect；覆盖 same-cycle writeback、needFlushReg 先登记后回包、跨环 former/latter"
    observation: "allocated、state 派生输出、uncache.req.valid、wakeup、Out、exception 与取消后重用"
    comparison: "按独立 ROB 年龄规则与 RTL 状态/取消规则逐拍比较；取消后无旧事务完成输出且可重用；完成义务：命中取消后下一拍回 idle 且有限窗口内无旧事务 wakeup/Out/exception，未命中/较老 redirect 不改变状态，超时仍产生旧完成输出即判失败"
  - id: CK-RESET
    requirement: FC-RESET
    stimulus: "空闲及各在途阶段（s_req/s_resp/s_wakeup/s_wait、slaveAccept=1、needFlushReg=1）施加异步 reset，复位期间时钟沿后释放再送新请求完成"
    observation: "复位瞬间与时钟沿后的 allocated/slaveId.valid/wakeup/Out/uncache.req.valid/mmioSelect/exception.valid，及新事务完整流程"
    comparison: "复位后控制可见输出无旧事务残留（exception.valid 在时钟沿后为 0，无效拍 payload 不比较），新请求与独立历史一致；完成义务：异步复位瞬间 allocated/slaveId.valid/wakeup/Out/uncache.req.valid/mmioSelect 立即无效，复位后新请求在有限窗口内完整完成，未清零即判失败"
  - id: CK-REUSE
    requirement: FC-REUSE
    stimulus: "连续多轮同/异类型事务，前置正常完成、取消与复位；穿插禁用输入与未选 ready"
    observation: "每轮 data/sid/error/取消状态与有效位，空闲拍 allocated 与有效位"
    comparison: "每轮与独立历史一致且无旧有效状态泄漏；禁用输入不改变占用/输出有效，无效拍 payload 不比较；完成义务：每轮在有限窗口内完成并结清，空闲拍 allocated 与各 valid 恒为 0，出现旧状态泄漏即判失败"
```

## 可观察性与剩余范围

本层可观察端口包含 allocated、mmioSelect、slaveId(valid/bits)、mmioWakeup/ncWakeup(valid/bits)、mmioOut/ncOut(valid/ready/bits 子集)、mmioRawData.lqData、uncache.req(valid/ready/bits)、exception(valid/bits)，以及输入 req/redirect/rob.pendingPtr/idResp/resp。实际 top 已删除 `uncache.req.id`、`mmioWakeup.ready`、`ncWakeup.ready`、`flush`、`uncache.resp.ready`、`rob.mmioBusy` 与列出的未消费 payload 字段，不得伪造这些端口；`mmioRawData` 只导出 lqData（由 uncacheData 直驱），无效阶段 payload 不比较。异常向量只导出 10 位子集且位编号映射依赖未提供的 ExceptionNO/LduCfg；needFlush/isNotAfterSlot 的期望语义依赖未提供的 RobPtr/Redirect/HasCircularQueuePtrHelper；内部 flush 与状态只能由端口后果推断。ID1~15 与父级 LoadQueueUncache 的行为属于上层范围，未在本 top 证明。全部要求当前为 inferred，需补充独立规格后才能作为 confirmed 依据；未证明项按“观察精度与端口裁剪”的关闭条件跟踪。
