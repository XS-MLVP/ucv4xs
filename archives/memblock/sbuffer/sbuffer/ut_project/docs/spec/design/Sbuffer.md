
# Sbuffer 设计规格

## 1. 本次 DUT、版本与输入盘点

本次任务验证的 DUT 是 `Sbuffer` 顶层（生成 RTL 模块 `Sbuffer`，源码见 `Sbuffer/Sbuffer.sv:46`，Chisel 定义见 `Sbuffer/Sbuffer.scala:191`），内部保留真实子块 `SbufferData`（`Sbuffer/Sbuffer.scala:97`、`Sbuffer/SbufferData.sv:46`）。工程入口为 `ut_project`，测试台键 `sbuffer`，环境入口 `env/__init__.py`，用例目录 `tests`，设计规格为本文件，验证规格为 `docs/spec/verification/Sbuffer.md`。

`UTProject(action="inspect")` 与 `ut_project/results/input_inventory.json` 记录如下：

- 资料模式 `derive`；`documents: {}`，`document_paths: null`，`rtl_paths: null`。工作区存在 `Sbuffer/design__README.md`、`Sbuffer/design__functional-points-sbuffer.md`、`Sbuffer/verification__README.md`、`Sbuffer/verification__sbuffer-top-20261024.md`，但未被盘点登记为独立规格；这些文件自述为“整理入口，设计确认待完成”，并引用其他历史基线（`public-893e1580b` 等），不能作为本轮已签核的独立依据。本文件所有要求因此只能是 `inferred` 或 `open`，没有任何 `confirmed` 条目。
- 已盘点 RTL 与 SHA-256：`Sbuffer/Sbuffer.scala` 为 `0193d035f93d2197eb04298f505d1787e3506941d430c0472ee37eaf8fa7f6da`，`Sbuffer/Sbuffer.sv` 为 `c364738e281c2ebd5ac38b89e09ffa70dd626707273c8cbcb9ddc4e19ae71c0c`，`Sbuffer/SbufferData.sv` 为 `8a973b1919634fbb75a4a4629dc32003a8eeca1cbaec079f214b14153c5e8f6e`，`Sbuffer/MemBlock.scala` 为 `100244081d32c3266fb448d4e818d54b97b314ad90dcb7dbd25fc6f86031b02c`。
- 构建输入：`Sbuffer/filelist.f` 列出 `Sbuffer.sv` 与 `SbufferData.sv`；`runtime_config.json` 未登记 `ut_native_build_recipe`（值为 null），仿真器为 Verilator，`ut_line_coverage: true`，`ut_dut_package: null`。当前清单没有出现 `outside_review_files` / `outside_review_count`，因为尚无登记的构建配方；后续若登记配方或新增目录，需要重新盘点并复核范围外构建依赖。
- 生成 RTL 的导出端口以 `Sbuffer/Sbuffer.sv:46-213` 为准；Chisel 源码与生成 RTL 存在端口裁剪差异（见第 6 节观察精度核对）。

## 2. 参数与版本

- 顶层模块：`Sbuffer`（无模块参数，配置在生成 RTL 时固化）。子块：`SbufferData`。
- 从生成端口与 RTL 核对的参数/规模（属于实现推断，待独立配置资料确认）：`StoreBufferSize = 16` 行，cache line 64 B（`CacheLineBytes=64`），每行 4 个 16-byte lane（`CacheLineVWords=4`），每行 512-bit data / 64-bit mask；入队 2 路，每路 128-bit data / 16-bit mask，`vwordOffset` 取 `addr[47:4]`，实际 lane 索引只使用 `addr[5:4]`；转发 3 路（`LoadPipelineWidth=3`）；`dcache.req.bits.id` 导出 6-bit，生成值为 `{2'b0, 4-bit slot}`；`VTagWidth = VAddrBits - 6 = 44`（`vaddr[49:6]`），`PTagWidth = PAddrBits - 6 = 42`（`addr[47:6]`）。
- 源码常量（`HasSbufferConst`）：`EvictCycles = 1 << 20`（`EvictCountBits = 21`）、`SbufferReplayDelayCycles = 16`（`MissqReplayCountBits = 5`）、`NumDcacheWriteResp = 1`。RTL 中替换阈值常量名 `StoreBufferThreshold` 初值 9、`StoreBufferBase` 初值 1；生成 RTL 的 `do_eviction_last_REG` 使用 `ActiveCount >= (force_write ? 8 : 9)`，另有 `ActiveCount==15` 与 `ValidCount==16` 两条 eviction 条件。
- 版本身份：本轮以输入盘点中的四个 RTL SHA-256 作为精确快照身份；工作区没有可核对的发布 tag、git commit 或独立配置清单，历史文档提到的 `public-893e1580b`、`public-a0c2a26cb` 等基线不能证明与本轮快照一致。任何要求若依赖特定版本或配置，需补充对应版本/配置资料后确认。

## 3. 责任边界、合法输入与行为分组

本层 `Sbuffer` 负责 StoreQueue 与 DCache 之间的 16 行写合并缓冲：

- 接收已提交（committed/retired）的 store 请求，按物理行标签合并到已有活跃行（merge）或分配空行（insert）；支持同拍 2 路入队，端口 1 的就绪依赖端口 0 的就绪；同一物理行被不同虚标签写入时触发 uarch drain。
- 维护每行 valid/inflight/w_timeout/w_sameblock_inflight、cohCount、missqReplayCount 与 PLRU 行替换；按行生成 DCache 写请求（512-bit data/64-bit mask、行对齐物理/虚拟地址、4-bit 槽索引零扩展为 6-bit id）。
- 处理 DCache `main_pipe_hit_resp`（释放行并清除 mask）与 `replay_resp`（置 `w_timeout`，等待约 16 拍后重发同一行），以及同块 inflight 串行化与写回阻塞。
- 维护状态机 `x_idle(0) / x_replace(1) / x_drain_all(2) / x_drain_sbuffer(3)`：普通/CMO flush、uarch drain、容量替换及排空完成条件。
- 产生外部空语义输出 `sbempty`、`flush.empty`、`sbFull`，以及 3 路 load 转发响应、虚实标签不一致告警 `matchInvalid` 和 16 个 `perf_*_value` 活动计数输出。
- 异步高有效复位清空所有行状态、在途请求和 mask；`SbufferData` 的 data 寄存器不复位，只通过 mask 清零屏蔽旧字节。

本层不负责、不以此 DUT 证明的内容：

- 上层 store 发射、提交/退休顺序、地址翻译、物理/虚拟地址合法性、StoreQueue（SQ）和 LSQ 状态；`sqempty`、`mshr_store_empty`、`flush.valid/isCmo`、`csrCtrl.sbufferTimeout`、`force_write`、DCache 响应、`dcache.req.ready` 以及 3 路 forward 请求均由 UT 外部代理驱动，不代表对应父块已通过。
- SQ、MSHR、DCache 的写回队列阻塞/命中/重放契约、MemBlock、Fence、AtomicsUnit、CMO FSM 的整体正确性不属于本 DUT 单测证据。
- `wline` 在父块合法域由已有未签核文档说明为仅 `cbo.zero` 的零 payload；该结论在本轮仍属推断（缺少已签核的父块接口资料），非零 `wline` payload 只作为模块能力观察，不以非零 payload 作为父块可达行为的默认合法激励。
- 预取功能、Difftest 事件与性能计数：生成顶层未导出 `store_prefetch`、`memSetPattenDetected`、`diffStore`、`hartId` 等端口；`perf_*_value` 是内部事件寄存输出，只作活动见证，不作为功能正确性 oracle。
- `SbufferData` 的 `initial` 块只在仿真时间 0 执行，其中依赖运行期复位的分支不可由常规运行期激励到达；该工具边界作为残余边界记录，不冒充功能覆盖。

两级空语义（当前依据为 RTL 推断与未签核文档，需独立确认）：

- `sbempty` 为 `cmo_empty` 的寄存输出：`cmo_empty = (所有 state_valid==0) && mshr_store_empty && (in.req[0].valid==0 && in.req[1].valid==0)`，不包含 `sqempty`。
- `flush.empty` 为 `all_empty` 的寄存输出：`all_empty = cmo_empty && sqempty`。
- CMO 完成条件（`flush.isCmo=1`）只消费 `cmo_empty`，普通 fence/atomics（`isCmo=0`）消费 `all_empty`；该结论来自 RTL 与 `MemBlock.scala` 的接线推断，需独立资料确认。

合法输入与比较边界假设：

- 入队事务只在上升沿 `in.req[i].valid && in.req[i].ready` 时算接受；`ready=0` 时的 payload 不比较。生成 RTL 没有 `vecValid` 端口，任何被接受请求都执行写入。
- 行内未写入字节或已释放行的残留 data 不比较，仅比较独立模型标记为有效的字节；写请求 data/mask 与模型逐字节比较，id 只检查合法范围 0..15、活行唯一匹配和非 inflight 等不变量，不把 PLRU 选择的槽号写成独立预期。
- DCache 响应的 `id[5:4]` 合法值为 0，`id[3:0]` 指向当前 inflight 行；响应只在对应写请求已被接受后发生是该接口的合法前提（缺少 DCache 合同，待确认）。
- `sqempty`、`mshr_store_empty`、`csrCtrl.sbufferTimeout`、`force_write` 等外部输入按合法域驱动；父块未提供的生产可达性约束不凭接口名追加。
- 复位、背压、同拍双端口竞争、replay 等待窗口和排空时序需在后续规格中按已确认依据细化；当前缺少独立时序合同的地方保持 `inferred`/`open`，不按实现分支反推需求全集。

### 3.1 行为族与要求清单

| 行为族 | 本层职责 | 关联要求 | 依据状态 |
|---|---|---|---|
| FG-ENQ | 输入接受、merge/insert、同拍双端口、lane/mask/wline 映射、满容量、跨虚标签 drain 与状态门控 | FC-ENQ-01..07 | inferred（部分 open 待查） |
| FG-WRITE | 写出原因/优先级、payload、背压、同块 inflight 串行化与写入冲突保护 | FC-WRITE-01..04 | inferred |
| FG-RESP | hit_resp 释放与 mask 清除、replay_resp 重试与超时 | FC-RESP-01..02 | inferred |
| FG-FLUSH | 两级 empty 与寄存延迟、flush/uarch drain/capacity replace 状态机 | FC-FLUSH-01..04 | inferred |
| FG-FWD | 三路 load 转发管线、字节选择与 active 优先、matchInvalid/kill | FC-FWD-01..02 | inferred |
| FG-RESET | 异步复位清状态、复位态输出、在途事务取消边界 | FC-RESET-01..02 | inferred/open |

## 4. 接口、方向、位宽与时钟复位

以下按实际生成顶层 `Sbuffer/Sbuffer.sv:46-213` 列出，所有端口均在 `clock` 上升沿采样（除异步复位）：

| 端口组 | 方向/位宽 | 语义与合法前提 |
|---|---|---|
| `clock`, `reset` | in 1, in 1 | `clock` 上升沿为唯一时序基准；`reset` 为异步高有效（生成代码 `always @(posedge clock or posedge reset)`），复位值见 FC-RESET-01 |
| `in.req[0]`, `in.req[1]` | ready out 1；valid in 1；vaddr in [49:0]；data in [127:0]；mask in [15:0]；addr in [47:0]；wline in 1 | 2 路入队；无 `vecValid` 端口；`addr[47:6]`/`vaddr[49:6]` 为物理/虚拟行标签，`addr[5:4]` 选 16B lane，`mask` 按该 16B lane 的字节相对位解释（producer 合同待确认） |
| `dcache.req` | ready in 1；valid out 1；vaddr out [49:0]；addr out [47:0]；data out [511:0]；mask out [63:0]；id out [5:0] | 写请求；`addr/vaddr` 为行基址（低 6 位 0），`id={2'b0,slot[3:0]}`；无 `cmd` 端口 |
| `dcache.main_pipe_hit_resp` | valid in 1；id in [5:0] | 命中响应，释放 `id[3:0]` 对应行并清 mask；无 `replay`/`miss` 端口 |
| `dcache.replay_resp` | valid in 1；id in [5:0] | 重放响应，置对应行 `w_timeout` 并清零重试计数；无 `replay` 端口 |
| `forward[0..2]` | s0Req.valid in 1；s0Req.vaddr in [49:0]；s1Req.paddr in [47:0]；s1Kill in 1；s2Resp.valid out 1；forwardMask [15:0] out；forwardData [15:0][7:0] out；matchInvalid out 1 | 3 路独立转发管线；s0 给虚地址、s1 给物理地址与 kill，s2 返回 16B lane 字节 mask/data 与告警；无 s1Req.vaddr 端口 |
| `sqempty`, `mshr_store_empty` | in 1, in 1 | 上游 SQ 空与 DCache MSHR store 空，参与两级 empty；由环境驱动 |
| `flush.valid`, `flush.isCmo`, `flush.empty` | in 1, in 1, out 1 | flush 请求及 CMO 标志；`flush.empty` 为 `cmo_empty && sqempty` 寄存输出 |
| `sbempty`, `sbFull` | out 1, out 1 | `sbempty` 为 `cmo_empty` 寄存输出；`sbFull` 为 `ValidCount==16` 寄存输出；复位值均为 0 |
| `csrCtrl.sbufferTimeout` | in [21:0] | 行超时阈值（单位拍，推断）；与 21-bit `cohCount` 比较；合法范围与 CSR 默认值待确认 |
| `force_write` | in 1 | 为 1 时容量替换阈值由 9 降为 8 |
| `perf[0..15].value` | out [5:0] ×16 | 内部事件寄存计数/脉冲活动见证，无独立功能合同，不作为 oracle |

生成顶层缺少的 Scala 字段（`vecValid`、`physicalStoreQueueFull`、`store_prefetch`、`memSetPattenDetected`、`diffStore`、`hartId`、`diffStoreOffset`、`diffStorePreCommit`、DCache 的 `cmd/replay/miss`）在第 6 节逐项登记为观察精度缺口；不得据此把需求缩小到现有端口，也不得把未导出字段当作可驱动/可观察事实。

## 5. 主要风险

1. **缺少独立规格与签核**：输入盘点没有登记独立文档，现有说明文档明确未获设计 owner 逐条确认并引用其他基线；所有要求当前只能标为 `inferred` 或 `open`，独立 oracle、边界场景和退出判断存在依据不足风险。
2. **版本与配置身份不一致**：工作区没有发布 tag/commit，生成 RTL 与 Scala 源码存在端口/语义差异（例如生成顶层无 `vecValid`，`in.req` 接受即写；无预取/Difftest 端口；`dcache.req` 无 `cmd`）；需以生成 RTL 端口为物理面，并把差异列为观察/来源缺口，不能混用源码字段和实际端口。
3. **父块合同未闭合**：两级空语义、CMO/fence 完成条件、DCache 写回阻塞与 replay 契约、`wline` 零 payload 合法域、`mask/data` lane 对齐、`sbufferTimeout`/CSR 默认值目前只有 RTL 推断或未签核文档；若按错误预期比较会产生假阳性/假阴性。
4. **实现相关细节与模型同源风险**：PLRU 槽位选择、`waitInflightMask` 同块串行、3 级入队/2 级写出流水、mask 清除延迟和空信号寄存延迟容易被参考模型照抄 RTL；必须以独立语义模型和成对控制验证模型，不得从 DUT 内部读取答案。
5. **同拍双端口与相邻字节竞争**：两路同拍写入同一行/不同 lane/同字节覆盖、端口 1 依赖端口 0 ready 等情形容易出现非法激励或漏测；需追到 producer 的真实合法约束并向用户确认缺失资料。
6. **写请求 ready/valid 与冲突阻止**：`blockDcacheWrite` 可能在 `ready=0` 时拉低 `dcache.req.valid`，是否违反 DCache 握手稳定性需要独立接口合同确认，列为 `open` 候选而非已确认缺陷。
7. **覆盖缺口**：历史文档记录高槽同块写入路径、高槽 lane 另一半字节端口、内部写流水和 toggle/branch 存在未覆盖；这些属于需要补测或有依据归因的残余，不得靠删 bin、降低 goal、缩小交叉或扩大排除范围取得绿色结果。
8. **时序与完成义务**：`sbempty`/`flush.empty`/`sbFull` 为寄存输出且复位为 0，复位释放后需要一拍才反映空条件；replay 重发受 `SbufferReplayDelayCycles=16` 和 `csrCtrl.sbufferTimeout` 控制；排空状态机在 `x_replace`/`x_drain_sbuffer`/`x_drain_all` 间转移；若只检查最终值而不核对拍号与在途未偿还义务，会漏掉延迟或顺序错误。
9. **工具与证据边界**：`ut_line_coverage=true` 需要 Verilator 原生行计数；当前无登记构建配方，构建参数需后续显式调用 `BuildToffeeDUT` 并按返回诊断处理；历史文档限制波形/逐周期 dump，失败归因需按实际工具（`WaveInfo`、`CoverageInfo`、运行回执）取证，不能以文档旧结果替代本轮真实运行。

## 6. 观察点精度与接口缺口

对照独立语义（RTL 特征 + 未签核说明文档）、源码读写者与实际生成端口，逐项登记观察精度问题；关闭条件与承接方如下：

| id | 字段/行为 | 内部语义/宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-01 | `in.req.bits.vecValid` | Scala 用于 sameTag/writeReq/merge 门控的 1-bit | 生成顶层无此端口 | 父块用于区分向量/标量 store 是否有效 | 生成 RTL 对所有 `valid&&ready` 请求执行写入；源码与 RTL 版本裁剪差异（留下） | 取得与生成 RTL 一致的 `SbufferWriteIO` 定义或配置说明 | 父块接口/配置 owner | 不能驱动 `vecValid=0`；需求按生成 RTL 定义，不为源码字段造端口 |
| OBS-02 | `physicalStoreQueueFull` | Scala 输入 1-bit，仅用于 perf 统计 | 无端口 | 性能事件归因 | 裁剪（留下） | 取得父块/配置说明确认非功能观测 | 父块/perf owner | 不能复现 `sbuffer_imbalanced_stall` 性能点，不作为功能要求 |
| OBS-03 | `store_prefetch`、`memSetPattenDetected` | 预取请求/模式检测接口 | 无端口 | 预取功能验证 | 裁剪（留下） | 取得预取配置资料后单独建立范围 | 父块/预取 owner | 预取不作本 DUT 功能证据 |
| OBS-04 | `diffStore`、`hartId`、`diffStoreOffset`、`diffStorePreCommit` | Difftest 事件输入/选择 | 无端口 | 系统级 Difftest | 生成配置 `EnableDifftest=false`，裁剪（留下） | 取得启用 Difftest 的配置与接口资料 | 验证配置 owner | 不能验证 Difftest 事件，`wline` 零 payload 断言仅在源码/difftest 分支存在 |
| OBS-05 | `dcache.req.bits.cmd` | Scala 固定 `M_XWR` | 生成顶层无 `cmd` 端口 | DCache 需识别写请求 | 常量/裁剪（留下） | 取得 DCacheToSbufferIO 实际连接与命令编码资料 | DCache 接口 owner | 不能从顶层核对 cmd 字段，只核对其余 payload/id |
| OBS-06 | `dcache.*resp.bits.replay/miss` | Scala 断言/差异事件使用 | 生成顶层仅有 valid/id | DCache 响应语义 | 由独立端口 `replay_resp`/`main_pipe_hit_resp` 表达（留下） | 取得 DCache 响应合同确认 hit/replay 语义 | DCache 接口 owner | 只按 valid/id 建模；命中与重放由端口来源区分 |
| OBS-07 | `dcache.req.bits.id` 6-bit vs 内部 4-bit | 内部槽索引 4-bit，导出零扩展 6-bit | 导出 id [5:0] | DCache 返回同 id | 合法域应为 `id[5:4]=0`（推断，留下） | 取得 DCache 确认高两位约束及越界行为 | DCache 接口 owner | 越界 id 会索引低 4 位/移位清零失效，按非法域排除，不能测成合法通过 |
| OBS-08 | forward 命中行身份 | 行索引/标签内部多行 | 仅输出 mask/data/matchInvalid | Load 需要数据与告警 | 无行身份端口；多行同 vtag 命中歧义不能仅靠端口归因（留下） | 取得 Load 管线合同或允许内部波形核对 | Load 接口 owner | 转发比较需先确认命中唯一前提，否则只能比较字节结果并标注残余 |
| OBS-09 | 内部行槽号、PLRU、`w_sameblock_inflight` | 4-bit 槽索引/替换状态 | 仅间接经 req id/addr/data 与 timing | 正确性由外部 payload 证明 | 不预测 PLRU 槽序（留下） | 若上层要求特定槽序，需独立替换合同 | 设计 owner | 参考模型按 payload 匹配活行，不照抄 PLRU 选择 |
| OBS-10 | `SbufferData` data 未复位与 `initial` | data 寄存器无复位；mask 复位为 0 | 顶层无内部 data 端口 | 复位后仅比较有效 mask 字节 | 时间 0 initial 分支不可运行期到达（留下） | 工具/配置支持或确认该分支不在功能范围 | 工具/设计 owner | 不能以 data 残留值作为失败判据；跨复位只比较 mask 有效字节 |
| OBS-11 | `wline` 非零 payload | 模块可写全行重复 16B data | 顶层可驱动 wline/data | 父块合法域仅零 payload（推断） | 非零 payload 归为模块能力/父块出域（留下） | 取得 StoreQueue 接口合同确认 wline 编码 | StoreQueue owner | 顶层合法域只测零 payload，不能把非零行为当父块可达需求 |
| OBS-12 | 输入 `mask/data` lane 对齐与 `addr[3:0]` | mask 16-bit 相对 16B lane；addr 低位不参与写入 | in.req 端口可见 | 父块按字节偏移移位 mask/data | producer 合同未签核（留下） | 取得 StoreQueue/LSQ 发送端合同 | StoreQueue/LSQ owner | 只能按 RTL 相对 lane 语义建模；不能把任意未对齐 mask 当合法生产激励 |
| OBS-13 | `flush.valid/isCmo` 来源与互斥 | MemBlock 中 fence/atomics/CMO 经 RegNext 合并，assert 三者不互斥 | flush 端口可见 | Fence/Atomics/CBO FSM 完成 | 父块互斥性为源码推断（留下） | 取得 MemBlock/Fence/CBO FSM 接口合同 | 父块 owner | 只能按合法单源说明构造 flush，不声称父块仲裁已验证 |
| OBS-14 | `csrCtrl.sbufferTimeout` 合法范围 | 22-bit 输入与 21-bit cohCount 比较 | csr 端口可见 | CSR 软件配置超时 | 范围/默认值未确认（留下） | 取得 CSR 寄存器规格与字段合法范围 | CSR owner | 测试覆盖边界/典型值，超范围域不外推 |
| OBS-15 | `perf_*_value` | 16×6-bit 内部事件寄存输出（未复位、复位后逐步更新） | perf 端口可见 | 性能观测 | 无独立功能映射/非 oracle（留下） | 取得性能计数器规格后单独核对 | perf/系统 owner | 只作活动见证，不用于功能 PASS/FAIL 判定 |

## 7. 覆盖目标

- **功能覆盖**：后续阶段为每个有效 requirement/checkpoint 场景建立正式覆盖关联。默认目标是 100%（`guide_doc/ut_coverage.md` 的默认目标），任务另有约定时按各组/覆盖项显式 goal 核对；每个有独立确认依据且有 `planned` 单元的 CK 至少需要正式关联命中。每个 bin 的目标是实际合法激励入口 + 真实采样沿 + 独立比较/断言共同成立；未命中 bin 必须区分缺要求、缺用例、缺观察、有依据不适用并保留依据，不得删除 bin、降低 goal、缩小交叉或扩大排除范围。
- **原生覆盖**：保持 `ut_line_coverage=true`，使用 Verilator 的当前全量 `RunToffee` 结果和 `CoverageInfo` 审阅。默认目标按配置 `ut_native_coverage_thresholds: default`：行覆盖 99%、分支覆盖 99%、翻转覆盖 90%；行覆盖必须采集，所有可定位零计数物理行逐项给出 selector、状态（`gap` / `optional` / `justified`）与独立理由。必验缺口未关闭时不宣称覆盖达标，`optional` 只用于有项目依据的非必验点。
- **功能与原生覆盖分开报告**：覆盖计数只说明出现过/比较过，不替代断言；功能 bin 命中不等于硬件通过；失败、未确认、未运行和排除范围要分别列出。

## 8. 退出条件与两种交付口径

### 8.1 共同质量门槛（任何交付都必须满足）

- 所有当前 `active` 场景在真实生成的 DUT 上执行，具有独立来源的 expected（不读取 DUT 内部、不照抄 RTL），在规格指定的拍/比较点通过 `ut_check` 实际比较，并有完成义务（逐笔接受/返回对账、无额外响应/未偿还事务、耗尽窗口）。
- 不使用 `assert False`、空模板、常量断言或放宽断言掩盖失败；验证设施错误（fixture、driver、monitor、checker、model 自检）先修复并复验，真实合法输入下的设计失败保留 FAIL 并按 `guide_doc/ut_results.md` / `guide_doc/ut_waveform.md` 归因取证。
- 规格、验证规格、覆盖报告、阶段审阅和交付报告引用同轮真实 run、精确 nodeid、构建身份和选择；已发布运行/波形/失败证据不可覆盖或删除；未运行或不可观察项明确标为待测/残余，不冒充 PASS。
- 覆盖按第 7 节核对；阶段性 Check/Complete 只按实际诊断推进，不以文档完成替代仿真证据。当前未登记构建配方，按需调用 `BuildToffeeDUT` 并保留构建回执/日志；RTL、参数、种子、环境或测试变更后按影响范围复验。

### 8.2 口径 A：必须硬件通过（Hardware Pass）

只有同时满足以下条件才能声明“本 DUT 在本次配置/版本下通过硬件验收”：

1. 必验要求均有 `confirmed` 独立依据；所有应验行为都已转化为 active 场景和 `planned` 矩阵单元，且在真实 DUT 上完成比较并对账通过（无未清偿 FAIL/ERROR/INCOMPLETE/UNCERTAIN 必验节点）。
2. 功能覆盖目标达到，所有必须覆盖的场景/边界/结果域有实际命中；原生覆盖达到配置阈值（行 99%、分支 99%、翻转 90%），未命中的必验点要么补测达到，要么有独立 `justified` 依据且不影响有效覆盖率；不存在 `gap`。
3. 所有已确认设计缺陷已按流程记录并关闭或由负责人明确接受；无未确认根因的必测失败；残余清单对必验范围为空白。
4. 本轮运行、构建、规格和报告一一绑定且可复核；若上述任一条件未满足，不得使用“硬件通过”“全部通过”等表述。

### 8.3 口径 B：如实披露未完成范围的报告交付

在任务授权仅要求交付验证结论与残余、而不要求本轮强制全绿时，允许按“报告交付”完成阶段产物，但必须：

1. 明确列出本轮实际测过的用例、通过/失败数量、失败首错与归因状态、未运行/不可观察/待确认的范围；`FAIL` 保留为 FAIL，`open/inferred` 要求保留依据不足说明，覆盖缺口保留精确 selector 与理由，整体状态如实标为 INCOMPLETE/未完成，不宣称硬件通过。
2. 披露每项缺口的类别（缺要求、缺独立依据、缺用例、缺观察、工具/配置边界或责任在父块/外部环境）、影响、承接方和下一实验/关闭条件；不得把残余登记当作豁免或自动 PASS。
3. 交付物路径仍然完整：`docs/spec/design/Sbuffer.md`、`docs/spec/verification/Sbuffer.md`、`docs/reviews/`、`docs/bugs/{open,closed}/`、`results/<run-id>/` 与 `docs/Report.md`，并给出真实证据引用与复现入口；文档完成、执行完成、功能通过分别判定，不把三者混为一个结论。

当前任务指令要求报告已验证结果、发现的问题和限制；因此本轮按口径 B 承诺交付完整、可复核、如实披露未完成范围的结果，口径 A 仍作为“硬件通过”结论的唯一门槛。若后续需要将本 DUT 正式判定为硬件通过，必须先补齐独立规格/父块合同、关闭全部必验失败与覆盖缺口并完成规定阶段验收。

## 9. 结构化设计要求

以下 YAML 块是本 DUT 的唯一设计合同条目；所有 `basis` 仅使用 `inferred`/`open`，因为资料模式为 `derive` 且独立资料尚未登记。

```yaml
kind: design
dut: Sbuffer
behavior_groups:
- id: FG-ENQ
  behavior: 已提交 store 入队到 16 行写合并缓冲：按物理行标签 merge 活跃行或 insert 空行，支持同拍双端口、lane/mask/wline 映射、跨虚标签触发 uarch drain、满容量 sbFull 与状态相关
    ready 门控
  source: Sbuffer/Sbuffer.sv
  responsibility: 本层 Sbuffer 负责入队接受、行标签/数据/mask 维护与 uarch drain 触发；StoreQueue/LSQ 的发射、提交顺序与地址翻译不在本层；生成顶层无 vecValid 端口
  requirements:
  - FC-ENQ-01
  - FC-ENQ-02
  - FC-ENQ-03
  - FC-ENQ-04
  - FC-ENQ-05
  - FC-ENQ-06
  - FC-ENQ-07
- id: FG-WRITE
  behavior: 向 DCache 生成行写请求：由 replay 超时、排空、行超时和容量替换触发，携带行对齐地址、整行 512-bit data/64-bit mask 与槽 id，并处理背压、同块 inflight 串行化及写入冲突保护
  source: Sbuffer/Sbuffer.scala
  responsibility: 本层 Sbuffer 负责写请求选择、payload 与背压行为；DCache 的写回阻塞/事务完成契约、上层容量阈值决策不在本层单测范围
  requirements:
  - FC-WRITE-01
  - FC-WRITE-02
  - FC-WRITE-03
  - FC-WRITE-04
- id: FG-RESP
  behavior: 处理 DCache 写响应：main_pipe_hit_resp 释放对应 inflight 行并清除其 mask；replay_resp 置 w_timeout 并在重试超时后重发同一行
  source: Sbuffer/Sbuffer.scala
  responsibility: 本层 Sbuffer 负责响应到行状态的更新与 mask 清除；DCache 何时/是否给出响应的协议前提由 DCache owner 承接
  requirements:
  - FC-RESP-01
  - FC-RESP-02
- id: FG-FLUSH
  behavior: 维护两级空语义 sbempty/flush.empty/sbFull，以及 x_idle/x_replace/x_drain_all/x_drain_sbuffer 状态机下的普通 flush、CMO flush、uarch
    drain 和容量替换排空
  source: Sbuffer/Sbuffer.scala
  responsibility: 本层 Sbuffer 负责空信号输出与排空状态机；CMO/fence/atomics 的系统级完成协议、sqempty/mshr_store_empty 真实来源由父块承接
  requirements:
  - FC-FLUSH-01
  - FC-FLUSH-02
  - FC-FLUSH-03
  - FC-FLUSH-04
- id: FG-FWD
  behavior: 三路 load 转发：按 s0 vaddr 与 s1 paddr/kill 在 s2 返回 16B lane 的 forwardMask/forwardData，活跃行优先于 inflight 行，并报告虚实标签单向不一致告警与触发
    drain
  source: Sbuffer/Sbuffer.scala
  responsibility: 本层 Sbuffer 负责转发数据/告警与告警触发 uarch drain；Load 管线的 s0/s1/s2 时序、TLB 地址翻译和 s1Kill 的产生由 Load 管线承接
  requirements:
  - FC-FWD-01
  - FC-FWD-02
- id: FG-RESET
  behavior: 异步高有效复位清除全部行状态、在途请求/计数/mask 和输出寄存器，并定义复位期间及复位释放后的空信号与在途事务取消边界
  source: Sbuffer/Sbuffer.scala
  responsibility: 本层 Sbuffer 负责自身复位状态与复位后恢复；父块复位时在途已提交 store 的系统级取消语义需上层确认，不由本层单方面证明
  requirements:
  - FC-RESET-01
  - FC-RESET-02
requirements:
- id: FC-ENQ-01
  statement: 在复位释放且 sbuffer_state 不处于 x_drain_sbuffer 时，输入请求在上升沿 valid&&ready 时被接受；端口 1 的 ready 依赖端口 0 ready，端口 1 不会在端口 0
    未 ready 时单独被接受；被接受请求按物理行标签与 lane 写入行内容
  precondition: 复位释放；in.req[0/1] 的 valid 与 payload 按接口稳定；不考虑生成顶层不存在的 vecValid 字段；addr/vaddr 高位与 lane 地址在合法域
  observation: io_in_req_0_ready/io_in_req_1_ready 组合输出；后续 forward 与 dcache.req payload 反映被接受请求的数据/mask；接受沿由 valid&&ready
    成立判定
  timing: ready 为同拍组合；接受沿更新行 state/ptag/vtag，data/mask 经 SbufferData 两拍写流水在下一时钟沿写入（行状态先于数据生效，写回需避免使用未更新数据）
  source: Sbuffer/Sbuffer.sv
  basis: inferred
  next_action: 向 StoreQueue/Sbuffer 接口 owner 取得已签核的入队握手、vecValid 裁剪和写流水时序合同
- id: FC-ENQ-02
  statement: 被接受请求的物理行标签等于某活跃行（state_valid&&!state_inflight）的 ptag 时 merge 到该行且不分配新槽；否则在 state_valid=0 的空槽中 insert 新行；与 inflight
    行同 ptag 的请求不 merge，而是按 insert 处理（资源允许时分配新槽）
  precondition: 复位释放；同一 ptag 至多一个活跃行；行标签/地址合法；空槽或可 merge 活跃行存在
  observation: 通过后续转发结果、写出请求的行地址/data/mask/id 与容量/sbFull 行为间接观察 merge/insert 结果；不依赖内部槽选择
  timing: 接受沿更新行 state/ptag/vtag；merge 将对应行 cohCount 清 0（通过后续超时行为间接观察）；data/mask 下一沿更新
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 取得 merge/insert 分配策略与同 ptag 唯一性的独立接口/微架构合同
- id: FC-ENQ-03
  statement: 同拍两端口同物理行标签且都被接受时可写入同一新行或同一活跃行；异标签各按 merge/insert 进入不同行（或各自 merge）；两端口写同一行的重叠字节时端口 1 覆盖端口 0，不同字节/lane 均保留
  precondition: 两端口请求合法且满足端口 1 ready 依赖；同拍同 ptag/同 lane 重叠为允许的边界压力域；mask 按 16B lane 字节相对位解释
  observation: 行内容通过 update 后的 forwardMask/forwardData 与 dcache.req 的 512-bit data/64-bit mask 逐字节比较；验证端口 1 覆盖顺序与两端口不同 lane
    的合并
  timing: 同拍接受的写入在后续数据和 mask 更新完成后再比较；两端口写同一行的同一时钟沿更新，端口 1 的写后生效
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 确认同拍双端口同字节/同 lane 是否为父块可达合法激励，以及端口 1 覆盖优先级和 header mask/data 对齐方式
- id: FC-ENQ-04
  statement: 被接受请求使用 addr[47:6]/vaddr[49:6] 作为行 tag，addr[5:4] 选择 64B 行内 4 个 16B lane 之一；mask[15:0] 的 bit b 表示该 16B lane 内第
    b 字节，data 按 8-bit 字节写入 data(b*8+7,b*8)；addr[3:0] 不改变目标 lane 或字节。wline=1 时忽略 vwordOffset，将整行 4 个 lane 都写为重复的 16B data 并置全
    mask；父块合法域内 wline 仅伴随全零 data（cbo.zero），非零 wline 仅作为模块能力/父块出域
  precondition: 父块发送的 data/mask 已按 16B lane 对齐（producer 合同待确认）；addr[3:0] 不要求对齐；wline=1 合法激励限定 data==0（父块域假设）；行 tag 合法
  observation: 通过 forward 的 16B lane mask/data 与 dcache.req payload 的对应 lane 字节逐项比较；wline 零 payload 检查整行 data 全 0 且 mask 全
    1；非零 wline 不纳入父块合法行为
  timing: lane 选择与字节写入随接受沿进入写流水；写入后的字节在 mask/data 更新后对转发和写请求可见
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 取得 StoreQueue 接口合同确认 mask/data 的 lane 对齐、addr 低位语义与 wline 仅零 payload 的合法域
- id: FC-ENQ-05
  statement: 16 行全为 state_valid=1 时 sbFull（寄存输出）为 1，新行 insert 被阻塞（ready=0），但命中活跃行的 merge 仍可接受；某行由 hit_resp 释放后容量恢复并允许新的 insert。sbFull
    复位值为 0，占用/释放后延迟一拍反映
  precondition: 复位释放；行占用/释放由合法入队和 hit_resp 驱动；不把内部槽号当预期
  observation: io_sbFull、io_in_req_*_ready、dcache.req 与 hit_resp 交互；在 16 行满时验证新 insert 阻塞、merge 仍接受，释放后恢复
  timing: ValidCount==16 的组合条件经一级寄存输出到 sbFull；释放/分配在响应和入队沿后按寄存延迟变化，需按拍核对
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 确认容量 16、sbFull 语义及其在父块 backpressure 中的使用合同
- id: FC-ENQ-06
  statement: 当被接受请求 merge 到活跃行且其 vtag 与行保存 vtag 不同时，置内部 merge_need_uarch_drain，经寄存延迟触发 do_uarch_drain 并使状态机进入 x_drain_sbuffer；该跨虚标签请求的数据仍合并到原行且行
    vtag 保持原值（merge 不改 vtag）；drain 期间阻塞新入队并按行排空直到所有有效行被释放
  precondition: 存在 ptag 相同、vtag 不同的活跃行；复位释放；合法地址与响应；无更高优先级 flush 同时发生或按优先级处理
  observation: io_in_req_*_ready 在 drain 后变低；dcache.req 发出的数据/mask 含合并内容且 vaddr 使用原行 vtag；所有行 hit_resp 后状态回到可接受；sbempty 行为
  timing: merge 触发 drain 经两拍寄存进入状态机；进入 x_drain_sbuffer 后 ready 组合拉低；所有 state_valid 清零后返回 x_idle，具体拍关系由动态运行核对
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 确认跨虚标签 alias 的父块触发条件、vtag 保留策略、drain 优先级与恢复时序
- id: FC-ENQ-07
  statement: 入队 ready 的组合条件为 (canInsert||canMerge) 且 sbuffer_state != x_drain_sbuffer；x_idle/x_replace/x_drain_all 不直接强制拉低
    ready（仍按容量/merge 判定），只有 x_drain_sbuffer 强制阻塞新入队；端口 1 ready 还依赖端口 0 ready
  precondition: 复位释放；合法状态迁移输入（flush/uarch drain/eviction）与合法入队请求；不假设父块在 flush 期间必然停发
  observation: io_in_req_*_ready 在 x_idle/x_replace/x_drain_all/x_drain_sbuffer 期间的行为；用 flush.valid、跨虚标签 merge/forward mismatch、容量阈值构造状态切换
  timing: 状态在时钟上升沿更新；ready 反映当前拍的组合状态；状态恢复后在后续拍恢复接受
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 向 MemBlock/StoreQueue owner 确认 flush 期间是否停止发送 store，以及 x_drain_all 接收新入队的合同
- id: FC-WRITE-01
  statement: 非复位时 Sbuffer 按优先级向 DCache 发出写请求：replay timeout（missqReplayHasTimeOut）最高；否则有 need_drain（x_drain_all/x_drain_sbuffer）时选最低活跃行；否则有
    cohHasTimeOut 时选优先级编码的最早超时活跃行；否则在容量替换（do_eviction 或 x_replace）时选 PLRU 候选活跃行。普通候选写要求 state_valid&&!state_inflight&&!w_sameblock_inflight；replay
    timeout 路径例外。活跃行的 cohCount 连续递增，达到或超过 csrCtrl.sbufferTimeout 后触发超时写
  precondition: 复位释放；合法 dcache.req.ready 与响应；csrCtrl.sbufferTimeout 与 force_write 在合法域（范围待确认）；同时存在多条件时按上述优先级
  observation: io_dcache_req_valid/fire、bits.addr/vaddr/data/mask/id，以及针对 timeout/flush/uarch drain/replace 场景的触发时序；不预测 PLRU
    槽序，按 payload 匹配活行
  timing: 写选择在 s0 计算，经 s1 寄存输出（dcache.req 为 s1 寄存器）；cohTimeOutMask 为 cohCount>=sbufferTimeout&&active 的寄存延迟；replay 超时计数 bit4（约
    16 拍）；具体拍关系需动态复验
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 确认 sbufferTimeout 合法范围/默认值、force_write 与容量替换阈值、写请求选择优先级及排空/超时完成合同
- id: FC-WRITE-02
  statement: dcache.req.fire 时请求必须携带行对齐物理地址 ptag<<6、行对齐虚拟地址 vtag<<6、整行 512-bit data 与 64-bit mask 以及 id={2'b0,slot[3:0]}（id
    在 0..15）；payload 必须等于独立模型记录的该行所有已接受且未清除字节，未初始化/已释放字节不比较；同一行在途写请求不得重复出现，id 对应唯一内容匹配活行
  precondition: 该行由合法入队分配/合并；复位未发生；行标签与地址合法；数据/mask 已按接受沿更新完成
  observation: dcache.req valid/fire 沿采样 addr/vaddr/data/mask/id；与独立按行/lane/字节模型逐字节比较；id 合法性、唯一活行匹配和非 inflight 不变量核对
  timing: payload 在 valid&&!ready 背压下保持稳定直到 fire；行在 s0 fire 置 inflight 后不再被 merge 修改；同一行写请求在数据写流水完成后才允许发出
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 与 DCache owner 确认写请求字段语义、行基址/虚标签、id 高两位合法域及 512b data/64b mask 粒度
- id: FC-WRITE-03
  statement: 若某物理块已有 inflight 写请求，同块新行仍可被接受并分配（w_sameblock_inflight=1，记录 waitInflightMask），但在旧请求 hit_resp 释放前该新行不得发出 dcache
    写请求；hit_resp 清除等待标志后新行才成为写出候选；同一时刻至多一个同块 inflight 行
  precondition: 存在同 ptag 的 inflight 写请求；合法入队/响应协议；复位释放
  observation: 同一 ptag 的 dcache.req 序列在首个请求未 hit_resp 前不出现第二条；hit_resp 之后新行写出；id/addr/data 与模型匹配
  timing: 同块 inflight 标志在插入时按当前 inflight 快照设置；hit_resp 后在寄存延迟一拍清除等待标志，随后才允许候选写出；具体拍关系需动态核对
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 向 DCache owner 确认同块多写回串行化、hit_resp/replay_resp 顺序及是否允许同块并发请求
- id: FC-WRITE-04
  statement: dcache.req.ready=0 时写请求保持有效且 payload/id 稳定直到握手；当同一行刚被接受入队写入（写流水未完成）时，RTL 通过 blockDcacheWrite 在冲突窗口避免使用未更新数据发出行写请求；写请求不得反映未接受的输入或已释放行的残留字节。dcache.req.valid
    在 ready=0 时因内部冲突阻止而撤销是否合法，留待接口合同确认
  precondition: dcache.req.ready 可任意背压；合法入队与响应；复位释放；冲突窗口由已接受写入定义
  observation: 背压期间及冲突窗口后 dcache.req valid/payload 的稳定性与内容；与独立模型比较写出字节；记录 valid 是否在 ready=0 时撤销的开放问题
  timing: blockDcacheWrite 为上一拍写入命中当前选择行的寄存阻塞；写请求与写流水之间的精确间隔需动态复验
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 取得 DCache 写请求 ready/valid 握手稳定性合同，确认 blockDcacheWrite 期间撤销 valid 是否被允许
- id: FC-RESP-01
  statement: dcache.main_pipe_hit_resp.valid=1 且 id 指向合法 inflight 行 k 时，采样沿释放第 k 行（state_valid=0、state_inflight=0），并触发该行 mask
    清零（data 保留）；对应同块等待标志在 hit_resp 后清除；hit_resp 与 s0 新发射同拍竞争时释放优先。id[5:4] 必须为 0、id[3:0] 指向当前 inflight 行
  precondition: id[5:4]=0 且 id[3:0] 指向 inflight 行；响应只在该行写请求已被接受后发生（协议假设）；复位未发生
  observation: hit_resp valid/id 输入，随后该行不再发出写请求、不再被 forward 命中（mask=0），空/满状态更新；释放后可重新分配槽并写入新数据
  timing: 采样沿清 valid/inflight；mask 经 maskFlushReq 与 line_mask_clean_flag 两级寄存在一拍后清零；同块等待标志经一级寄存延迟清除
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 向 DCache owner 确认 hit_resp id 合法域、响应时序和 replay/hit 与请求关联合同
- id: FC-RESP-02
  statement: dcache.replay_resp.valid=1 且 id 指向 inflight 行 k 时，将 k 行 w_timeout 置 1、missqReplayCount 清 0；之后每拍在 w_timeout&&state_inflight
    且计数未到 bit4 时递增，计到 16（bit4=1）产生 replay timeout 并经 s0/s1 重发同一行槽的写请求（id/addr/vaddr/data/mask 与首次一致），重发触发后清 w_timeout；期间再次
    replay_resp 重新清零计数；最终由 hit_resp 释放行
  precondition: id[5:4]=0 且指向 inflight 行；replay_resp 只在对应写请求已接受后发生（协议假设）；复位未发生；重发时行内容未被合法修改
  observation: replay_resp 后同一 id/addr/data/mask 的 dcache.req 在有限窗口内重发；重发前该行仍保持可转发/有效；hit_resp 后释放；记录重发等待拍数供模型核对
  timing: replay_resp 采样沿置 w_timeout 并清计数；计数在后续拍递增，bit4 置位（约 16 拍）后产生重发候选；s0 触发清 w_timeout；具体窗口需动态复验并记录实际拍号
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 取得 DCache 重放响应/超时重试合同，确认 SbufferReplayDelayCycles=16 的拍数口径
- id: FC-FLUSH-01
  statement: io_sbempty 寄存输出 cmo_empty=(所有 state_valid==0)&&mshr_store_empty&&(in.req[0].valid==0&&in.req[1].valid==0)，不包含
    sqempty；io_flush_empty 寄存输出 cmo_empty&&sqempty；io_sbFull 寄存输出 ValidCount==16。三者复位值为 0，复位释放后按输入条件在时钟上升沿更新（一拍延迟）；未被接受的 in.req
    valid 也会阻止 cmo_empty
  precondition: 复位释放；sqempty、mshr_store_empty、in.req.valid 由环境按合法域驱动；无非法 X；复位期间输出应保持 0
  observation: io_sbempty/io_flush_empty/io_sbFull 与独立行占用/输入 valid/mshr_store_empty/sqempty 模型比较；验证复位值、寄存延迟、in.req.valid 门控与
    sqempty 只影响 flush.empty
  timing: 组合 empty 条件在上升沿寄存到输出（一拍延迟）；异步复位立即清零输出；复位释放后首个上升沿才更新
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 向 MemBlock/LSQ/CBO FSM owner 确认两级 empty 语义、mshr_store_empty 与 in.valid 门控及消费者完成合同
- id: FC-FLUSH-02
  statement: x_idle 收到 flush.valid 进入 x_drain_all（优先于 do_uarch_drain/do_eviction）；x_drain_all 下按 need_drain 选最低活跃行写出，完成条件为
    flush.isCmo?cmo_empty:all_empty，满足即返回 x_idle；x_drain_sbuffer/x_replace 收到 flush.valid 转 x_drain_all。flush.valid 在 x_drain_all
    中不要求保持，完成判定不依赖它在当拍状态
  precondition: 合法 flush.valid/isCmo（来自 fence/atomics/CMO 的互斥源，父块前提）；CMO 自身 SQ 条目未释放前提；合法响应与入队；复位未发生
  observation: flush 触发后所有行被写出并释放；sbempty/flush.empty 与 sqempty/mshr_store_empty 的组合；x_drain_all 期间状态行为通过 ready/写请求与恢复接受观察
  timing: flush.valid 在上升沿进入 drain_all；完成条件满足后在上升沿返回 idle；empty 输出寄存延迟一拍；完成拍需按实际响应逐拍核对
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 取得 MemBlock/Fence/Atomics/CBO FSM 的 flush 完成与互斥合同，确认 CMO 消费 sbempty 与普通 flush 消费 flush.empty
- id: FC-FLUSH-03
  statement: 在 x_idle 或 x_replace 检测到 do_uarch_drain（merge vtag mismatch 或 forward tag mismatch 经寄存产生）时进入 x_drain_sbuffer；该状态强制阻塞新入队（ready=0）并按最低活跃行写出，不要求
    MSHR/SQ 空；当所有 state_valid=0 时返回 x_idle；期间 flush.valid 转 x_drain_all
  precondition: 合法 mismatch 触发源（跨虚标签 merge 或 forward 单向标签不一致且未 kill）；合法响应；复位未发生；与 flush/其他状态优先级按 RTL 顺序
  observation: 进入 drain 后 in.req ready=0、已有活跃行被写出、hit_resp 释放后恢复接受；forward/sbempty 行为与所需 drain 完成条件核对
  timing: do_uarch_drain 为 mismatch 事件经寄存延迟产生；状态在随后的时钟沿进入 x_drain_sbuffer；所有 state_valid 清零后下一沿返回 idle；具体拍关系需动态验证
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 确认 uarch drain 的触发、阻塞入队、不依赖 MSHR/SQ 及退出条件，以及 forward/merge 两种触发的优先级
- id: FC-FLUSH-04
  statement: 容量替换条件 do_eviction（寄存 ActiveCount>=9（force_write=1 时为>=8）或 ActiveCount==15 或 ValidCount==16）触发后 x_idle 进入 x_replace；该状态可按
    PLRU 选择活跃行写出（被 replay timeout/coh timeout/drain 更高优先级覆盖），do_eviction 撤销后返回 x_idle；flush.valid 转 x_drain_all，uarch drain
    转 x_drain_sbuffer；force_write 只改变阈值不影响 payload 正确性
  precondition: 复位释放；合法 force_write、sbufferTimeout、响应与背压；容量状态可达；不要求特定 PLRU 槽序
  observation: 达到替换阈值后写请求出现、逐行释放；sbFull/ready 变化；写出 data/mask/id 与模型比较；force_write 切换后触发时机差异
  timing: do_eviction 为 ActiveCount/ValidCount 组合条件经寄存；容量替换选择在 s0 计算、s1 输出；响应释放后在后续拍更新阈值并回 idle
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 确认容量阈值 9/base 1/force_write 是否受上层配置控制，以及 PLRU 替换策略是否有独立顺序要求
- id: FC-FWD-01
  statement: 3 路独立 forward 均在 s0 接收 valid 与 vaddr、在下一拍接收 s1 paddr/s1Kill，并在 s2 输出寄存的 s2Resp.valid、16-byte forwardMask/forwardData
    与 matchInvalid；数据按 paddr 的 addr[5:4] 选择 64B 行的 16B lane，并以行 vtag 与 s0 vaddr 标签匹配选择活跃行/inflight 行，活跃行优先于 inflight 行；无命中时
    forwardMask=0（forwardData 不比较）
  precondition: 合法 forward s0/s1 时序与地址；复位释放；行内容由模型跟踪；多行同 vtag 命中的唯一性前提或歧义处置待确认
  observation: s2Resp.valid/mask/data 与独立模型对应 lane 字节比较；三路可独立并发请求；无命中 mask=0；数据只在 mask=1 字节比较；记录 s0->s2 实际拍数
  timing: s0Req.valid 在拍 T 出现时，s1 字段在第 T+1 拍对齐，s2Resp.valid 经两级寄存在第 T+2 拍有效；每路独立，无 ready 背压；具体拍关系需动态复验
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 向 Load 管线 owner 确认 s0/s1/s2 时序、s1 paddr 与 s0 vaddr 的对应关系、多行同 vtag 命中的合法域
- id: FC-FWD-02
  statement: 对某 forward 请求，若某活跃或 inflight 行的 vtag_match 与 ptag_match 单向不一致（两者不相等且该行有效或在飞），且 s1Kill=0，则 s2Resp.matchInvalid=1，并在寄存延迟后触发
    forward_need_uarch_drain 使状态机进入 x_drain_sbuffer；s1Kill=1 时抑制 matchInvalid 和 drain 触发；告警不阻断按 vtag 选出的 forwardMask/forwardData
  precondition: s0 vaddr 与 s1 paddr 对应同一 load 请求且满足管线时序；可构造标签单向不一致的激励（其父块可达性/合法来源待确认）；复位释放
  observation: s2Resp.matchInvalid 在单向不一致且未 kill 时为 1，一致/无命中/kill 时为 0；forwardMask/Data 在告警时仍按 vtag 命中比较；随后 ready 被 drain
    阻塞、行被排空再恢复
  timing: matchInvalid 与 s2Resp.valid 同拍寄存输出；drain 触发经后续寄存进入状态机；具体延迟需动态核对
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 确认 matchInvalid 消费者合同、s1Kill 产生时序以及标签单向不一致的合法触发来源和可达性
- id: FC-RESET-01
  statement: reset 为异步高有效：复位立即清除所有行 state_valid/inflight/w_timeout/w_sameblock_inflight、cohCount、missqReplayCount、PLRU 状态、sbuffer_state
    到 x_idle、输出寄存（sbempty/flush.empty/sbFull 等）到 0，并清除 SbufferData 全部 mask；data 寄存器不复位（未定义、不比较）。复位释放后无旧行/旧请求/旧 mask 可见；空条件成立时
    sbempty/flush.empty 在释放后首个时钟沿寄存为 1；sbFull 为 0；无 dcache.req.valid；新 store 正常写入
  precondition: clock 存在；reset 可异步置位/释放（释放相对时钟的同步性按环境约定）；复位前可存在任意行、inflight、pending mask/replay 状态；data 残留不比较
  observation: 复位期间及释放后 sbempty/flush.empty/sbFull、dcache.req.valid、forward mask、ready 与后续新事务结果；跨复位旧地址 forward 不命中（mask=0）；旧行槽可被新数据覆盖
  timing: 异步复位立即生效；释放后状态机从 x_idle 开始；输出寄存器在首个上升沿按输入条件更新；mask 归零可立即阻断旧字节
  source: Sbuffer/Sbuffer.scala
  basis: inferred
  next_action: 确认复位极性/异步-同步属性、释放同步约束及复位时在途事务的父块取消合同
- id: FC-RESET-02
  statement: 复位取消所有已接受但尚未写回 DCache 的行以及在途写请求，不保证这些 store 被写出；复位前后的映射/数据一致性由父块复位语义承接；本层仅保证复位后不可再观察旧行/旧请求/旧 mask
  precondition: 复位时有在途行/写请求；父块复位取消合同尚未提供
  observation: 复位后旧地址不再返回数据、无旧写请求；无法从本 DUT 单独证明父块不再期望这些 store 被写回
  timing: 复位生效沿取消所有在途状态；具体与 DCache 在途请求的关系需父块合同定义
  source: pending-owner-confirmation
  basis: open
  next_action: 取得 MemBlock/DCache 复位合同确认在途已提交 store 的取消边界与复位释放时序
checkpoints:
- id: CK-ENQ-01
  requirement: FC-ENQ-01
  stimulus: 复位释放后在合法域驱动单端口与双端口入队（含端口 0 被阻塞、端口 1 请求等待、背靠背入队），按 valid&&ready 标记接受并更新独立行模型
  observation: 采样 in.req[0/1].ready 组合关系与接受沿；在数据更新完成后通过 forward 与 dcache.req payload 检查写入的 lane 字节
  comparison: 与独立按行/lane/字节模型逐字节比较；核对端口 1 未在端口 0 未 ready 时单独接受，且所有接受请求均已进入模型
- id: CK-ENQ-02
  requirement: FC-ENQ-02
  stimulus: 构造空槽 insert、同 ptag 活跃行 merge、同 ptag inflight 行请求（资源允许时新分配）以及复位后重新分配等合法序列
  observation: 通过 forward lane 数据与 dcache.req 的行地址/data/mask/id 观察 merge/insert 结果；记录每笔接受后的模型行数与内容
  comparison: 独立模型按 ptag 活跃匹配规则维护行集合；核对 merge 不新增行且字节更新、同 ptag inflight 不覆盖在飞行；id 落在合法范围并匹配唯一活行
- id: CK-ENQ-03
  requirement: FC-ENQ-03
  stimulus: 同拍提交两端口中：异 ptag 异行、同 ptag 同新行/同行异 lane、同 ptag 同行同 lane 重叠字节，覆盖 mask 部分重叠与全字节覆盖
  observation: 在写入可见后查询 forward 的 16B lane mask/data，并在随后写出中读取 dcache.req 512b data/64b mask
  comparison: 独立模型按接受顺序应用端口 0 再端口 1（重叠字节端口 1 优先）；逐字节比较写入结果及未覆盖字节保留原模型值
- id: CK-ENQ-04
  requirement: FC-ENQ-04
  stimulus: 对不同 addr[5:4] lane、不同字节 mask/data、地址低 4 位变化，以及父块合法域内 wline=1 且 data=0 的整行写入构造请求
  observation: forward 的 16B lane mask/data 与 dcache.req 对应 lane 字节；wline=0 时只修改线上字节；wline=1 零 payload 时检查整行全 0 且 mask 全 1
  comparison: 独立模型根据 addr[5:4]/mask/data/wline 计算行内容；逐字节核对 4 个 lane，wline 零 payload 按全行 64 字节比较；非零 wline 不作父块合法判据
- id: CK-ENQ-05
  requirement: FC-ENQ-05
  stimulus: 连续接受 16 个不同 ptag 的新行填满缓冲，随后尝试第 17 个 insert 与一个命中活跃行的 merge，再对某行返回 hit_resp 释放并重试 insert
  observation: 采样 in.req ready 与 sbFull 在各阶段的值，记录释放后的恢复拍；检查写出请求释放对应行并清空模型行
  comparison: 独立模型计数 16 行满与释放；核对满时 insert ready=0、merge ready 仍可、sbFull 置 1（含寄存延迟）、释放后 ready 恢复且 sbFull 撤回
- id: CK-ENQ-06
  requirement: FC-ENQ-06
  stimulus: 先在一个 ptag 行写入 vaddr A 的字节，再用同 ptag 不同 vaddr B 的数据 merge 该活跃行；随后等待 drain 并响应所有写出，最后发送新请求
  observation: 采样 drain 后 in.req ready、dcache.req 的 vaddr/data/mask/id 与所有响应后的恢复；核对 merge 数据保留与原行 vtag、行全部释放后恢复
  comparison: 独立模型预测跨 vtag merge 后行内容混合、行 vtag 仍为原 vtag、触发 drain 后阻塞新入队直至模型行集清空；核对写出 payload 与恢复接受
- id: CK-ENQ-07
  requirement: FC-ENQ-07
  stimulus: 分别在 idle、x_replace（容量触发）、x_drain_all（flush）与 x_drain_sbuffer（跨 vtag merge 或 forward mismatch）状态发送可 merge 与可 insert
    的入队请求
  observation: 采样各状态下的 in.req ready；记录状态由公开行为（flush/容量/告警）可推断的区间与恢复点
  comparison: 核对仅 x_drain_sbuffer 强制 ready=0；其他状态由模型容量/merge 条件决定 ready；端口 1 ready 始终依赖端口 0 ready
- id: CK-WR-01
  requirement: FC-WRITE-01
  stimulus: 分别构造 csr sbufferTimeout 到期行、容量阈值/force_write=1 达阈值、flush 进入 x_drain_all、uarch drain 进入 x_drain_sbuffer 以及 replay_resp
    后超时重发等触发条件，并覆盖多条件同时成立的优先级
  observation: 采样 dcache.req valid/fire 的出现时序与 payload，结合响应与状态完成判断触发动因；记录实际拍号
  comparison: 独立模型预测触发条件成立后必须出现写出、候选行必须为合法活跃行且 payload 匹配；核对多条件优先级产生正确的行集合与顺序约束（不预测 PLRU 槽号）
- id: CK-WR-02
  requirement: FC-WRITE-02
  stimulus: 对多行写入可区分的 data/mask（含单字节、跨 lane、部分 mask、wline 零 payload），在 dcache.req.ready=0 背压下保持若干拍后再 fire，并覆盖同块/异块行
  observation: 在每次 dcache.req.fire 沿采样 vaddr/addr/data/mask/id；在 valid&&!ready 期间重复采样检查稳定性；用独立行模型计算期望
  comparison: 逐字节比较 512b data/64b mask、行对齐 addr/vaddr；id 在 0..15 且对应唯一内容匹配活行、非 inflight；背压期间 payload/id 不漂移；无重复在途行请求
- id: CK-WR-03
  requirement: FC-WRITE-03
  stimulus: 先让 ptag P 的行写出且保持 inflight（不返回 hit_resp 或先 replay），再接受同 ptag P 的新 store 分配新行；随后返回旧行 hit_resp 并继续写出
  observation: 采样同块新行的 dcache.req 是否在旧行 hit_resp 前出现；记录 hit_resp 后新行写出的拍与 payload；检查不存在两条同块 inflight 请求
  comparison: 独立模型跟踪每 ptag inflight 状态，断言旧 hit_resp 前同 ptag 不出新请求、hit_resp 后新行才可写出且 payload 与模型一致
- id: CK-WR-04
  requirement: FC-WRITE-04
  stimulus: 在行写请求与接受新写入同一行/同拍或相邻拍的冲突窗口内，分别令 dcache.req.ready=0 与 1；覆盖 ready 背压跨多拍和冲突后恢复
  observation: 采样 dcache.req valid/payload 在冲突窗口和背压期间的序列，记录 valid 是否撤销、payload 是否稳定；fire 后比较模型
  comparison: 独立模型要求 fire 的 payload 包含此前全部已接受写入；检查背压稳定性并记录 valid 撤销是否发生以关闭接口合同问题
- id: CK-RSP-01
  requirement: FC-RESP-01
  stimulus: 对某行发出写请求并接受后，发送合法 main_pipe_hit_resp(id)（含 id[5:4]=0），覆盖 hit_resp 与新的 s0 候选同拍、以及同块等待行存在的情形；随后重新分配该槽并写入新数据
  observation: 采样 hit_resp valid/id，随后该行不再被写请求/forward 命中，mask 清零拍，空/满信号更新，同块等待行解除阻塞，新请求可复用槽
  comparison: 独立模型从行集删除该行并清 mask；核对 hit_resp 后 forward mask=0、无该行写请求、释放优先与同块等待解除、重新分配后新数据正确
- id: CK-RSP-02
  requirement: FC-RESP-02
  stimulus: 对某行写出请求接受后发送 replay_resp(id)，在等待窗口内多次采样，并在超时重发后发送 hit_resp 释放；另构造等待中再次 replay_resp 重置计数的序列
  observation: 采样重发 dcache.req 的拍号、id/addr/vaddr/data/mask；核对重发窗口约 16 拍、期间行仍有效/可转发、再次 replay 后窗口重置、hit_resp 后释放
  comparison: 独立模型记录首次请求与重发请求 payload 完全一致、重发前无 hit_resp 释放、重发次数与超时窗口符合配置；hit_resp 后行撤销且无进一步请求
- id: CK-FL-01
  requirement: FC-FLUSH-01
  stimulus: 在复位期间、复位释放后、行占用/释放、in.req.valid 置起/撤销、mshr_store_empty 与 sqempty 各种组合下采样 sbempty/flush.empty/sbFull
  observation: 在每个时钟沿采样三输出与输入条件，记录复位值与寄存延迟拍；验证 in.req.valid 门控 cmo_empty 与 sqempty 只影响 flush.empty
  comparison: 独立模型根据行集合、in_valid、mshr_store_empty、sqempty 与一拍寄存预期逐拍比较三输出；核对复位值 0 与释放后首个上升沿更新
- id: CK-FL-02
  requirement: FC-FLUSH-02
  stimulus: 在有活跃/inflight 行时分别驱动 flush.valid 且 isCmo=0/1，覆盖 sqempty=0/1、mshr_store_empty=0/1 组合与 flush.valid 单拍脉冲；响应所有写出行并观察完成
  observation: 采样 sbempty/flush.empty、写请求序列与恢复接受；记录 isCmo=1 时 sqempty=0 仍可完成、isCmo=0 需 all_empty 的差异
  comparison: 独立模型按 isCmo 选择 cmo_empty 或 all_empty 作为完成条件，预测写出所有活跃行后完成；比较排空期间写请求 payload 与结束后状态可接受
- id: CK-FL-03
  requirement: FC-FLUSH-03
  stimulus: 分别用跨 vtag merge 与 forward 单向标签不一致（kill=0）触发 uarch drain；在 mshr_store_empty=0 或 sqempty=0 时保持输入不变；另覆盖 drain 中 flush.valid
    到来
  observation: 采样触发后 in.req ready=0、按行写出与 hit_resp 释放、所有行清空后恢复；记录 MSHR/SQ 非空条件下 drain 是否仍能结束
  comparison: 独立模型要求在仅 sbuffer 行集合清空后退出 drain，不依赖 mshr/sq；触发与恢复期间 ready 门控及 payload 正确；flush 叠加时按 x_drain_all 完成条件核对
- id: CK-FL-04
  requirement: FC-FLUSH-04
  stimulus: 逐步增加活跃/有效行到阈值 8/9/15/16，分别在 force_write=0 与 1 下观察 eviction 启动；保持 dcache.req.ready 背压；随后释放行并再次触发
  observation: 采样写请求出现时机、payload/id、sbFull 与恢复 idle；记录 force_write 切换前后的触发点差异
  comparison: 独立模型按 ActiveCount/ValidCount 条件预测 eviction 启动（不预测 PLRU 槽序）；核对写出 payload 匹配、写后释放、阈值撤销后返回常规行为
- id: CK-FWD-01
  requirement: FC-FWD-01
  stimulus: 对三路 forward 独立并发发送 s0 valid/vaddr 与下一拍 s1 paddr/kill，覆盖活跃行/inflight 行命中、不同 lane 选择、无命中、部分字节 mask 与多条不同 vtag 行
  observation: 采样每路 s2Resp.valid 的实际拍、forwardMask[15:0] 与 forwardData[15:0][7:0]；记录 s0->s2 延迟；无命中检查 mask=0
  comparison: 独立模型按行 vtag 匹配与 addr[5:4] lane 计算 mask/data，active 优先于 inflight；仅对 mask=1 字节数据比较；核对 s2 有效拍与无命中/无请求行为
- id: CK-FWD-02
  requirement: FC-FWD-02
  stimulus: 构造活跃/inflight 行仅 vtag 匹配但 paddr tag 不同、或仅 paddr 匹配但 vtag 不同两类单向不一致；分别在 s1Kill=0 与 1 下发送 forward；对应行必须处于有效/在飞
  observation: 采样 s2Resp.matchInvalid、同拍 forwardMask/Data、随后 ready 阻塞与 drain 排空恢复；记录 kill=1 的抑制效果
  comparison: 独立模型按 vtag_match!=ptag_match && live && !kill 预测 matchInvalid=1 与 drain 触发；一致/无命中/kill 预测 0；告警时转发 mask/data
    仍按 vtag 匹配比对
- id: CK-RST-01
  requirement: FC-RESET-01
  stimulus: 在存在多行数据、inflight 写请求、replay 等待、非零 mask 与 pending drain 状态下异步拉高 reset 保持若干拍后释放；释放后发送新 store 与对旧地址的 forward
  observation: 复位期间及释放后逐拍采样 sbempty/flush.empty/sbFull、dcache.req.valid、in.req ready、forward mask/data；释放后对旧地址 forward 与写入结果
  comparison: 独立模型复位即清空所有行/请求/mask；核对复位期间输出为 0、释放后首个上升沿空信号按条件置位、无旧请求/旧行命中、新写入正确且 data 残留字节从不比较
- id: CK-RST-02
  requirement: FC-RESET-02
  stimulus: 在有已接受未写回行/在途写请求时施加复位，复位释放后观察旧地址与新事务行为；记录父块与 DCache 当前状态假设
  observation: 复位后旧行/旧请求不再出现；DUT 外部不能证明父块不再期待旧 store 写回，标记为待父块合同确认的残余
  comparison: 仅核对本层可观察的取消结果（无旧行/旧请求/旧 mask）；在父块合同提供前不对已接受 store 的写回义务下 PASS 结论
```


## 10. 规格复核记录

复核范围：对照本轮盘点输入（`Sbuffer/Sbuffer.sv`、`Sbuffer/Sbuffer.scala`、`Sbuffer/SbufferData.sv`、`Sbuffer/MemBlock.scala` 及未签核历史说明文档）、第 3 节责任边界与本文件第 9 节结构化条目，逐项核对 6 个 FG、21 个 FC 与 21 个 CK 的归属、语义和检查办法。因资料模式为 `derive` 且登记文档为空（`documents: {}`），没有可逐行映射的独立原文，本阶段不生成逐行映射；所有来源均为 RTL 推断，逐条 `next_action` 已记录待确认资料与承接方。

实际修正：本轮复核未发现 FC 未归组、重复归组、缺少检查点或检查点指向不存在要求的条目；未改动既有分组、要求或检查点定义。

待确认项：全部 21 条要求均为 `inferred`，其中 `FC-RESET-02` 为 `open`（缺少父块复位取消合同）；`OBS-01` 至 `OBS-15` 的观察/接口缺口按第 6 节关闭条件与承接方保持未关闭。待补充独立规格及父块/DCache/StoreQueue/Load 接口合同后，需重新盘点并复核本规格及受影响检查点。
