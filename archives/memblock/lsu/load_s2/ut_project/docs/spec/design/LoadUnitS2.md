
# LoadUnitS2 设计规格

## 1. 本次 DUT、参数与版本

- 本次 DUT 为 `LoadUnitS2`，RTL top 模块为 `LoadUnitS2`（`LoadUnitS2/LoadUnitS2.sv:46`），工程登记名 `LoadUnitS2`，测试入口 `ut_project/tests`，环境入口 `ut_project/env/__init__.py`。
- RTL 模块端口表无 Verilog parameter/localparam（全文未出现 `parameter`/`localparam`）；Chisel 侧在 `LoadUnitS2/NewLoadUnit.scala:818` 定义为 `class LoadUnitS2(param: ExeUnitParams)(implicit p: Parameters, implicit val s: LoadStage = LoadS2())`，本次交付 RTL 对应的 `ExeUnitParams`/`Parameters` 具体配置未在输入中声明，按 open 记录。
- 输入身份以启动时工作区文件哈希固定：`LoadUnitS2/LoadUnitS2.sv` sha256=`0f2dc36d60fb2620bfce24e42fec7de0bf5d88be99ca372aa43fa5042f319c66`（1136 行，57918 B）；`LoadUnitS2/NewLoadUnit.scala` sha256=`02e6616754d9c8a414fcb56357c8f9d77e2ffa3f9f9432a2af38c4fae5e1bf05`（2405 行，105506 B）。`filelist.f` 仅包含 `LoadUnitS2.sv`。
- 版本基线说明：`LoadUnitS2/design__README.md` 声明 2026-11-16 基线 `public-e716c7658`，`LoadUnitS2/verification__README.md` 声明当前工程基线 `public-9b0eeb0a5`，另提及 `public-a0c2a26cb`；三者不一致，输入未给出本次 RTL 的单一权威 commit，故版本以文件哈希绑定，commit 归属标 open。

## 2. 输入盘点与工程入口核对

- `UTProject(action="inspect")` 返回 `project=ut_project`、`dut=LoadUnitS2`、`testbench=loadunits2`、`bench=.`、`environment=env/__init__.py`、`tests=["tests"]`、`design_spec=docs/spec/design/LoadUnitS2.md`、`verification_spec=docs/spec/verification/LoadUnitS2.md`、`document_mode=derive`、`documents={}`，与 `ut_project/results/input_inventory.json` 和 `ut_project/workspace.json` 一致。
- `UTProject(action="scaffold")` 已初始化 `ut_project/` 布局，保留已有文件，未创建平行工程或占位 Python。
- 接口实际盘点结果：`LoadUnitS2` 共 331 个端口（205 input、126 output）。主要输入组：`clock`、`reset`、`io_pipeIn_*`（valid 与 bits，无 ready）、`io_redirect_*`、`io_pmp_ld/instr/mmio`、`io_tlbHint_id/full`、`io_dcacheResp_*`、`io_dcacheBankConflict`、`io_dcacheRRBankConflict`、`io_dcacheMSHRNack`、`io_rrBankConflictFastReplayGrant`、`io_sqForwardResp_*`、`io_sbufferForwardResp_*`、`io_uncacheForwardResp_*`、`io_mshrForwardResp_*`、`io_tldForwardResp_*`、`io_uncacheBypassResp_*`、`io_stdDataWrite_*`（current/previous 各 2 路索引）、`io_staNukeQueryReq_0/1_*`、`io_rarNukeQueryReq_ready`、`io_rawNukeQueryReq_ready`。主要输出组：`io_pipeOut_*`（valid 与 bits，无 ready）、`io_unalignTailValid`、`io_dcacheKill`、`io_rrBankConflictFastReplayCandidate`、`io_rarNukeQueryReq_*`、`io_rawNukeQueryReq_*`、`io_prefetchTrain_*`、`io_perf_0..3_value`。
- 关键位宽：`mask[15:0]`（16 字节，对应 128-bit VLEN 推断）、`vaddr[49:0]`、`fullva[63:0]`、`paddr[47:0]`、`gpaddr[63:0]`、`entrance[7:0]`、`uop_fuOpType[11:0]`、`uop_exceptionVec_* `（仅导出 3/4/5/6/7/13/15/19/21/23 相关位）、`tlbAccessResult[2:0]`、`pbmt[1:0]`、`uop_robIdx`（flag/value[7:0]/isFormer）、`uop_lqIdx`（flag/value[6:0]）、`uop_sqIdx`/`waitSqIdx`（first/second flag + value[5:0]）、`accessType_instrType[2:0]`、`pftType[1:0]`。

## 3. 责任边界与层次

本 DUT 是 NewLoadUnit 流水中的 S2 叶子级：消费已完成翻译的 load 事务（`io_pipeIn`）及 SQ/Sbuffer/uncache/MSHR/TLD 五路 forward 响应、uncache bypass、PMP、TLB hint、DCache 早期响应/nack/bank-conflict、StoreUnit nuke 查询、stdDataWrite 窗口和 redirect，完成 forward 字节覆盖合并、NC/MMIO 分类、AF/AM/HWE 异常重算、11 种 replay 原因判定、fast replay 资格判定、RAR/RAW nuke 查询、wakeup/writeback/matchInvalid 状态与 prefetchTrain 产生，并在时钟沿寄存输出到 S3（`io_pipeOut`，1 拍延迟）。

外部 LSQ/SQ、Sbuffer、DCache/Uncache、TLB、PMP、StoreUnit、Backend/ROB 及预取器在 UT 中作为协议激励/响应代理，代理行为不构成这些子系统已验证的证据。NewLoadUnit 父块的跨级组合、真实子模块集成、跨族联合与整核可达性不由本 DUT 证明，由上层承接并保持未验证。S2 不修改自身持久状态（仅输出寄存器和 2 拍 perf 寄存器），无队列或存储体。

### 3.1 时钟、复位与端口行为理解（阶段 2 补充）

- 时钟：唯一时钟输入 `clock`，所有时序逻辑在 `posedge clock` 采样（`LoadUnitS2/LoadUnitS2.sv:680,718`）；环境应在相邻上升沿之间稳定输入并在上升沿后采样组合/寄存输出。DUT 没有 `ready` 输入或输出，`io_pipeIn_valid=1` 的每个上升沿都会把当前事务推进到输出寄存器，`io_pipeOut_valid` 位于下一拍（1 拍延迟，`LoadUnitS2.sv:684-685,984`），不能按带背压的握手协议假设。
- 复位：仅 `pipeOutValid` 有异步高有效复位（`always @(posedge clock or posedge reset) if (reset) pipeOutValid <= 0`，`LoadUnitS2.sv:680-686`）；`pipeOutBits_*` 与 `io_perf_*` 寄存器位于无复位分支的 `always @(posedge clock)` 块（`LoadUnitS2.sv:718-867`），只在 `io_pipeIn_valid` 时使能更新。初始化块（`LoadUnitS2.sv:868-983`）在 reset 时也仅把 `pipeOutValid` 置 0，其余寄存器仅在定义 `RANDOMIZE_REG_INIT` 时随机初始化；因此复位后首个有效事务前的 payload 不能作为行为期望，比较必须限定在有有效输入的下一拍并只核对无效拍保持。
- 输入/输出方向与职责：`io_pipeIn_*` 仅包含 `valid` 与 `bits`（无 ready），`io_pipeOut_*` 同样仅 `valid` 与 `bits`（无 ready）；driver 只需在时钟沿前稳定 valid 与 payload，消费者（S3）在 valid 拍采样，双方都没有背压义务。除 `clock`/`reset` 外，其余输入均为同拍使用的组合输入，由上游代理（SQ/Sbuffer/Uncache/DCache/StoreUnit/TLB hint/PMP/redirect 等）提供。
- 输出时序分类：`io_pipeOut_*` 全字段为寄存输出（`LoadUnitS2.sv:984-1075`）；`io_unalignTailValid`（`1076`）、`io_dcacheKill`（`1077-1089`）、`io_rrBankConflictFastReplayCandidate`（`1090-1091`）、`io_rarNukeQueryReq_*`/`io_rawNukeQueryReq_*`（`1092-1114`）、`io_prefetchTrain_*`（`1115-1130`）为当拍组合输出；`io_perf_0..3_value` 是两级寄存器延迟（2 拍）的 0/1 事件指示（`859-866,1131-1134`）。
- 缺失端口/字段（详见 `S2-OBS-GAP`）：Scala 侧的 `io.kill`、`io.specialMode`、`io.pipeIn.ready`/`io.pipeOut.ready`、`io.dcacheResp.ready`、`io.debugInfo.*`、`prefetchTrain.bits.pc/refillLatency` 及 rar/raw 查询的 `pc/perfDebugInfo` 在生成 RTL 端口不存在；`pipeOutBits` 仅导出部分 `uop` 字段（无 `pc/perfDebugInfo/tracertlInfo` 等）。这些字段的消费者需求不在本层缩小，按未证明/上层承接记录。
- 阶段 2 的 22 条要求（`S2-PIPE-VALID`、`S2-PIPE-PAYLOAD`、`S2-RESET`、`S2-FWD`、`S2-CLASS`、`S2-AF`、`S2-AM`、`S2-HWE`、`S2-CAUSE-GATING`、`S2-CAUSE-STORE`、`S2-CAUSE-MEM`、`S2-CAUSE-NUKE`、`S2-FAST`、`S2-RRBANK`、`S2-QUERY`、`S2-STATUS`、`S2-TRAIN`、`S2-MISC`、`S2-PERF`、`S2-LEGAL-DOMAIN`、`S2-OBS-GAP`、`S2-VERSION-PARAM`）均为 `inferred` 或 `open`（无独立设计 owner 规格，不伪造 confirmed），每条在 YAML 中给出行为、合法前提、观察点、时序、来源和 next_action。

## 3.2 行为族与来源归属（阶段 3.1）

本阶段按 `LoadUnitS2/design__load-s2.md` §1 模块职责、§10 语义功能点以及实际 RTL 端口从需求与实现双向归组，得到 16 个真实行为族；每个行为族给出稳定 ID、来源条款、本层责任和关联 requirement。现有 22 条 requirements 全部有归属，不设“其他”兜底；组内 basis 仍沿用对应 requirement 的 inferred/open 状态，不因归组升级为 confirmed。

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| G-PIPE | 输出 valid 的 1 拍推进与 kill/硬件预取 endPipe 抑制；异常与 trigger 断点不抑制输出；本层 LoadUnitS2 | S2-PIPE-VALID | redirect/robIdx 合法编码与 S3 消费者合同 |
| G-PAYLOAD | 输出寄存器 payload 加载、被 kill 拍仍写入、无效拍保持与字段覆盖/透传；本层 LoadUnitS2 | S2-PIPE-PAYLOAD | 未导出 uop/debug 字段（S2-OBS-GAP）及上层承接 |
| G-RESET | reset 异步清零 pipeOutValid，payload/perf 无复位分支；本层 LoadUnitS2 | S2-RESET | 释放后首个有效事务前初值是否允许任意需 owner 确认 |
| G-FWD | 五路 forward 字节覆盖、sqDataInvalid 与 needDCacheAccess；本层 LoadUnitS2 | S2-FWD | 五路 producer 合法编码/优先级与 mask 布局 |
| G-CLASS | NC/MMIO 分类与 uncache 重放派生；本层 LoadUnitS2 | S2-CLASS | TLB/PMP/pbmt 编码与外部子系统行为 |
| G-EXC | AF/AM/HWE 异常重算；本层 LoadUnitS2 | S2-AF, S2-AM, S2-HWE | pmpUnaccessable 摘要冲突与响应优先级由 owner 裁定 |
| G-CAUSE | cause_0..11 的 troubleMaker 门控、store/memory/nuke 类触发与集合互斥；本层 LoadUnitS2 | S2-CAUSE-GATING, S2-CAUSE-STORE, S2-CAUSE-MEM, S2-CAUSE-NUKE | 上游 replay 标签与 nuke 查询协议合法性 |
| G-FAST | fast replay 资格、四条路径与 RR bank-conflict candidate/grant；本层 LoadUnitS2 | S2-FAST, S2-RRBANK | entrance 编码、grant 协议、stdDataWrite 窗口 |
| G-QUERY | RAR/RAW nuke 查询 valid/dataValid/bits 与 nack；本层 LoadUnitS2 | S2-QUERY | LQ ready 时序与缺失 pc/debugInfo |
| G-STATUS | wakeup/writeback/matchInvalid/causeOrR 与寄存状态字段；本层 LoadUnitS2 | S2-STATUS | shouldWakeup/shouldWriteback 摘要与 RTL 差异 |
| G-TRAIN | prefetchTrain 组合输出与预取标志；本层 LoadUnitS2 | S2-TRAIN | pc/refillLatency 缺失与 frontend 合法编码 |
| G-COMB | unalignTailValid 与 dcacheKill 组合输出；本层 LoadUnitS2 | S2-MISC | DCache/S3 消费者合同 |
| G-PERF | io_perf_0..3 两级寄存事件与已知 perf_3 恒 0；本层 LoadUnitS2 | S2-PERF | perf_3 缺陷处置与 perf 事件定义归性能 owner |
| G-LEGAL | 合法输入域与 producer 编码前提；本层输入边界 | S2-LEGAL-DOMAIN | 上游 LSQ/TLB/PMP/DCache/StoreUnit 独立合同 |
| G-OBS | 导出端口/字段观察缺口；本层实际端口面 | S2-OBS-GAP | 缺失端口/字段是有意裁剪还是交付缺口 |
| G-VERSION | 版本基线、源文件哈希与参数身份；本次交付静态身份 | S2-VERSION-PARAM | 权威 commit、ExeUnitParams/Parameters 配置 |

未分类来源留项（不强行归组、不授予功能覆盖信用）：

- `LoadUnitS2/design__README.md` §1 范围、§2 真实层次、§4 接口与行为要求：属于工程范围、父块真实子模块组合与外部代理边界，由上层 NewLoadUnit/工程承接，不形成 LoadUnitS2 叶块行为族。
- `LoadUnitS2/design__README.md` §3 的合同清单：列出 `contracts/load-s2.md` 等 19 份合同位置，但本次输入未提供该合同正文（`documents={}`），故 LoadUnitS2 独立合同仍为缺失留项；next_action 为向设计 owner 索取 `load-s2` 合同正文后重新核对 confirmed 依据。
- `LoadUnitS2/design__README.md` §5 设计确认状态：无设计 owner 逐项签核，作为 S2-LEGAL-DOMAIN/S2-VERSION-PARAM 的 open 依据，不单独形成行为族。
- `LoadUnitS2/verification__README.md` §2.2/§2.3/§3：其他 DUT 的事务适配、旧工具与历史覆盖统计，与当前 LoadUnitS2 UT 行为无直接映射，留待上游提供按当前基线绑定的 LoadUnitS2 证据后再评估。
- `LoadUnitS2/verification__README.md` §4 当前问题：仅 `LSU-HWPF-MISS-001` 可按现有摘要对应 LoadUnitS2 perf_3；其余 `LSU-STORE-TVAL-001`、`LSU-CBO-NC-AF-001`、`LSU-S3-KILL-WB-001`、`LSU-MATCHINV-CAUSE-001`、`LSU-PREFETCH-W-INTENT-001`、`LSU-STD-PERF-001` 未给出对应 LoadUnitS2 条款与证据链接，保持未分类留项；next_action 向 owner 索取逐条问题描述与源码位置后再映射，不擅自归入已确认要求。
- `LoadUnitS2/verification__README.md` §5 完成条件：全局交付门禁，由上层/最终报告承接，不作为本层行为族。

## 3.3 功能点与检查点初稿（阶段 3.2）

逐条复核现有 22 条 requirements 的 statement/precondition/observation/timing/source；各条都以“前提 C 下发生事件 E，产生结果 R，并在合同时间关系内完成”的方式表达，来源与 inferred/open 状态保持不变。按可独立判定的承诺拆出 33 个检查点（详 YAML checkpoints），仅确定拟激励、拟观察与拟比较，不提前声称已采样或已运行。

| 检查点 | 关联要求 | 检查承诺 |
|---|---|---|
| C-PIPE-ADVANCE | S2-PIPE-VALID | 1 拍推进、exception/trigger 不抑制输出、无背压 |
| C-PIPE-KILL | S2-PIPE-VALID | redirect/robIdx kill 抑制下一拍 valid |
| C-PIPE-HWPREF | S2-PIPE-VALID | 硬件预取 endPipe 抑制与普通 load 对照；冲突留 open |
| C-PAYLOAD-LOAD | S2-PIPE-PAYLOAD | 有效拍全导出字段加载与重算覆盖 |
| C-PAYLOAD-HOLD | S2-PIPE-PAYLOAD | 无效拍 payload 保持，复位后初值不判错 |
| C-PAYLOAD-KILLWRITE | S2-PIPE-PAYLOAD | 被 kill 有效拍仍写 payload |
| C-RESET-VALID | S2-RESET | 异步清零 pipeOutValid 与释放后首事务 |
| C-FWD-COVER | S2-FWD | 五路 forward 字节覆盖与 mask=0 |
| C-FWD-SQINVALID | S2-FWD | sqDataInvalid 使 SQ 覆盖失效及 valid 门控 |
| C-CLASS-NCMMIO | S2-CLASS | tlb/pbmt/pmp/fault 分类 |
| C-CLASS-REPLAY | S2-CLASS | uncacheReplay/ncReplay 派生与 cause_0 |
| C-AF-SOURCES | S2-AF | AF 各或项来源与零对照 |
| C-AF-PMP | S2-AF | pmpUnaccessable 摘要/RTL 冲突两侧保留 |
| C-AM | S2-AM | AM 条件与阻断项 |
| C-HWE | S2-HWE | HWE 或项与 ~denied 门控 |
| C-CAUSE-GATING-HPREC | S2-CAUSE-GATING | troubleMaker/exception/causeOrR 门控 |
| C-CAUSE-GATING-SPECIAL | S2-CAUSE-GATING | cause_3 的 tlb miss 与 specialModeReplay 不门控 |
| C-CAUSE-STORE | S2-CAUSE-STORE | cause_0/1/2/4 触发与门控 |
| C-CAUSE-MEM | S2-CAUSE-MEM | cause_5/6/8 触发与 needDCacheAccess |
| C-CAUSE-NUKE | S2-CAUSE-NUKE | nuke 匹配/年龄/mask 与 cause_9/10/11 |
| C-FAST-ELIG | S2-FAST | fastReplayEligible、nukeFirst、stdDataWriteMatch |
| C-FAST-PATHS | S2-FAST | 四条快速重放路径与 exception 阻断 |
| C-RRBANK | S2-RRBANK | candidate 组合与寄存字段 |
| C-QUERY-REQ | S2-QUERY | RAR/RAW query valid/dataValid/bits |
| C-QUERY-NACK | S2-QUERY | ready=0 产生 nack 并进入 cause_9/10 |
| C-STATUS-WAKE | S2-STATUS | shouldWakeup/shouldWriteback 与摘要冲突留 open |
| C-STATUS-FIELDS | S2-STATUS | matchInvalid 与状态透传字段 |
| C-TRAIN | S2-TRAIN | prefetchTrain valid/bits 与缺失字段标注 |
| C-MISC | S2-MISC | unalignTailValid 与 dcacheKill |
| C-PERF | S2-PERF | perf_0..2 两拍延迟与 perf_3 已知缺陷观察 |
| C-LEGAL-DOMAIN | S2-LEGAL-DOMAIN | producer 编码合法域核对（缺合同保持 open） |
| C-OBS-GAP | S2-OBS-GAP | 实际端口与消费者字段清单差异 |
| C-VERSION-PARAM | S2-VERSION-PARAM | 文件哈希与参数/版本身份核对 |

## 3.4 观察精度与未证明义务（阶段 3.3）

按 observation-precision 方法对规格语义、源码读写者与实际导出端口做三向核对；源码读写者与证据位置沿用各 requirement 的 observation 字段，实际端口清单来自 `LoadUnitS2/LoadUnitS2.sv:46-378`。下表与 `S2-OBS-GAP`、`S2-LEGAL-DOMAIN` 共用同一组稳定 ID，关闭项必须有独立依据，未决项不得写成 PASS；后续在 `ut_project/docs/spec/verification/LoadUnitS2.md` 以场景或范围处置登记 gap/deferred。

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-KILL | io.kill | 1 bit | 无 io_kill 端口；仅有 redirect/robIdx 组合的内部 kill_T_6 及 io_dcacheKill | 取消/输出抑制消费者 | 无端口且无合法观察路径，外部 kill 贡献未验证 | 设计 owner 确认裁剪或导出 io_kill 并给出独立合同 | design owner / NewLoadUnit | 外部 kill 对 pipeOutValid/dcacheKill 的独立贡献不可证；redirect 派生 kill 仍可核对 |
| OBS-SPECIALMODE | io.specialMode 与 io_pipeIn_bits_specialModeReplay | 各 1 bit | 仅 io_pipeIn_bits_specialModeReplay，无 io_specialMode | cause_3/dcacheKill/troubleMaker 特殊路径 | 未确认别名或裁剪 | owner 确认二者语义映射，或补端口并给独立合同 | design owner | 无法区分两信号语义；当前只能按 specialModeReplay 输入观察 |
| OBS-PIPE-READY | pipeIn.ready / pipeOut.ready | 各 1 bit | 两接口仅 valid+bits，无 ready | 上下游握手/背压 | 无端口且无合法观察路径 | 确认无背压配置裁剪或提供 ready/消费者合同 | design owner / NewLoadUnit | 无法验证背压暂停/保持；本层按每拍推进检查，不能宣称背压已验证 |
| OBS-DCACHE-READY | dcacheResp.ready | 1 bit | 无 | DCache 响应握手 | 无端口且无合法观察路径 | 确认场景裁剪或提供端口/协议合同 | design owner / DCache 接口 | DCache 响应接受条件与反压未证明 |
| OBS-DEBUGINFO | debugInfo.{isBankConflict,isDCacheMiss,isDCacheFirstMiss,isDCacheRealMiss,isForwardFail,isTlbNotMiss,robIdx,hasROBEntry,paddr,pc} | 各位宽未在输入声明 | 无任何 debugInfo 端口 | 性能/调试消费者 | 无端口且无合法观察路径 | owner 确认裁剪并给消费者不需要证明，或导出并提供合同 | design owner / 上层调试 | 调试字段与内部原因判定的一致性不能验证 |
| OBS-PIPEOUT-UOP | pipeOutBits.uop 的 pc/perfDebugInfo/tracertlInfo 等未导出字段 | 位宽未在输入声明 | 仅导出部分 uop 字段（LoadUnitS2.sv:109-193），无 pc/perfDebugInfo/tracertlInfo | S3/ROB 消费者 | 消费者需要但端口装不下 | NewLoadUnit/owner 确认上层承接路径，或补齐导出并给合同 | NewLoadUnit / design owner | pipeOut 仅导出字段可逐项比较；未导出 uop 字段正确性未建立 |
| OBS-PIPEIN-EXTRA | pipeIn.uop pc/perfDebugInfo/tracertlInfo | 位宽未在输入声明 | 无对应输入端口 | S2 到 S3 的透传字段 | 未确认裁剪或缺失 | owner 确认 S2 是否需要透传及上层路径 | NewLoadUnit / design owner | 不能确认这些字段经 S2 的透传值 |
| OBS-PREFETCH-PC | prefetchTrain.bits.pc / refillLatency | 未在输入声明 | 未导出；RTL 仅 robIdx/vaddr/paddr/miss/metaSource/isFirstIssue/isHwPrefetch（LoadUnitS2.sv:364-373） | 预取器前端训练 | 消费者需要但端口装不下 | owner 确认裁剪或导出，并提供预取器合同 | frontend owner / design owner | pc/refillLatency 训练正确性不能验证，仅其余 8 字段可查 |
| OBS-QUERY-EXTRA | rar/raw nukeQueryReq 的 pc/perfDebugInfo | 未在输入声明 | 未导出；RTL 仅 robIdx/paddr/idx/dataValid/nc/mask/isRVC/ftqPtr/ftqOffset 等（LoadUnitS2.sv:340-363） | LQ RAR/RAW 消费者 | 消费者需要但端口装不下 | owner 确认裁剪或导出，并提供 LQ 查询合同 | LQ owner / design owner | 查询请求额外字段正确性未建立 |
| OBS-EXCVEC-PARTIAL | exceptionVec | 多位异常向量；输入仅导出 23/21/19/15/13/7/6/5/3，输出另加 4 | io_pipeIn/Out_bits_uop_exceptionVec_{3,4,5,6,7,13,15,19,21,23} | ROB/S3 异常消费者需要完整向量 | 未导出其余异常位，需求未证明 | 获取消费者位集合合同证明其余位不需要，或导出补齐 | ROB/S3 接口 owner | 只能检查已导出位的传播/重算，未导出异常位正确性未建立 |
| OBS-TLBACCESS-0 | tlbAccessResult[2:0] | 3 bit，bit0 含义未定义 | io_pipeIn_bits_tlbAccessResult | S2 分类/nuke 使用 [1]/[2] | 编码缺口（producer 合同缺失） | TLB owner 给出位义与合法编码合同 | TLB owner | bit0 对行为的影响未知，合法激励编码受限 |
| OBS-MASK-LAYOUT | mask[15:0] 与各 forwardMask[15:0] | 16 bit（按 128-bit VLEN 推断） | io_pipeIn_bits_mask、五路 forwardMask_0..15 | 字节级 forward 覆盖 | 布局未获独立确认 | ISA/LSQ producer 合同确认 VLEN 与 mask 字节布局 | ISA/LSQ owner | 字节覆盖期望的 mask 映射未独立确认（inferred） |
| BEH-PMPU-CONFLICT | pmpUnaccessable | 1 bit | 不单独导出，经 io_pipeOut_bits_uop_exceptionVec_5 间接观察 | AF 重算 | 摘要仅 pmp_ld&tlbAccessResult[1]，RTL/Scala 另含 pmp_instr&(&fuOpType[6:5])&~fuOpType[0] 冲突 | design owner 裁定 HLVX 项是否属于独立要求 | design owner | AF-PMP 差异期望未决，保持 open，不按任一实现改要求 |
| BEH-PIPE-HWPREF | pipeOutValid 抑制条件 | 1 bit | io_pipeOut_valid | S3 消费者 | 摘要 ~(kill|isHwPrefetch) 与 RTL ~(kill|instrType[2]) 冲突 | design owner 裁定全预取是否抑制以及 io.kill 口径 | design owner | 预取抑制期望未决，不能据单侧判 PASS |
| BEH-STATUS-CONFLICT | shouldWakeup / shouldWriteback | 各 1 bit | io_pipeOut_bits_shouldWakeup、shouldWriteback | S3/ROB 写回 | 摘要 shouldWakeup 含 ~isSwPrefetch、shouldWriteback 含 trigger==1，RTL/Scala 为 ~instrType[2] 与 exception（无 trigger）冲突 | design owner 裁定 | design owner | 唤醒/写回期望未决，保留两侧证据 open |
| BEH-PERF3 | perf_3 | 6 bit 输出（0/1 脉冲零扩展） | io_perf_3_value | 性能事件统计 | 已登记 RTL 结构恒 0 缺陷 LSU-HWPF-MISS-001，非规范期望 | 性能 owner 决定修复或明确接受为观察项；独立期望先裁定 | 性能 owner / design owner | 观察到 0 不能宣称 perf_3 正确；保留缺陷/未决 |

本节只建立观察精度与未决清单，不表示任何未导出字段或冲突项已 checked；合法刺激与比较方案仍以 YAML checkpoints 及对应 requirement 为前提。

## 3.5 来源、功能要求与检查点复核记录（阶段 3.4.2）

### 核对范围

- 原始依据：`LoadUnitS2/design__load-s2.md` §1–§11、`LoadUnitS2/design__README.md` §1–§5、`LoadUnitS2/verification__README.md` §1–§5、`LoadUnitS2/LoadUnitS2.sv` 端口表(46-378) 与关键组合/时序区(397-580,680-867,1076-1134)、`LoadUnitS2/NewLoadUnit.scala` S2 区段(818-1297)、`ut_project/results/input_inventory.json`。
- 设计工件：`behavior_groups` 16 项、`requirements` 22 条、`checkpoints` 33 条、正文 §3.2 责任表与 §3.4 观察矩阵 16 项。
- 逐项一致性核对结果：16 个 behavior_groups 的 requirements 并集恰为 22 条，无重复、无悬空引用；33 个 checkpoints 的 requirement 并集覆盖全部 22 条需求且每条需求至少一个检查点，无悬空引用；每条 stimulus 均声明合法前提，observation 均落到实际导出端口与有效采样相位，comparison 均给出独立模型/规则与完成义务。
- 原始依据的独立行为均已纳入：`design__load-s2.md` §1 八项职责与异常/trigger 不抑制输出 → G-* 与 S2-PIPE-VALID/S2-MISC；§2 forward 覆盖与 mask=0 → S2-FWD；§3 NC/MMIO → S2-CLASS；§4 AF/AM/HWE 与 ~denied → S2-AF/AM/HWE；§5 cause_0..11/troubleMaker/nuke/查询 → S2-CAUSE-*/S2-QUERY；§6 fast replay 四路径/eligibility/nukeFirst/RR bank → S2-FAST/S2-RRBANK；§7 wakeup/writeback/matchInvalid → S2-STATUS；§8 输出寄存器/perf → S2-PIPE-VALID/S2-PIPE-PAYLOAD/S2-PERF；§9 组合输出 → S2-MISC/S2-TRAIN/S2-QUERY；§10 语义功能点与 §11 依据均已被行为族覆盖；摘要 §4 pmpUnaccessable 省略 HLVX 项、§7 shouldWakeup/shouldWriteback 与 §8 prefetch 抑制差异已作为 open 冲突证据保留。

### 实际修正

- 在 `S2-PIPE-VALID` statement 中显式补充“异常和 trigger 断点不抑制 pipeOutValid（它们仍需写回 ROB）”，落实 `design__load-s2.md` §1 原文要求（此前仅由公式隐含，检查点 C-PIPE-ADVANCE 已核对）。
- 在 §4 风险 3 补充来源差异证据：`design__load-s2.md` §5 gen 含 trigger==1、§9 dcacheKill 含 trigger==1、§9 prefetchTrain.valid 使用 ~gen.orR，而 RTL 的 exception 不含 trigger、dcacheKill 无 trigger 显式项、prefetchTrain.valid 为 ~exception；受影响的 S2-CAUSE-GATING/S2-MISC/S2-TRAIN 保持 open 并记入 next_action。
- 在 §3.2 未分类来源留项中补充 `verification__README.md` §4 其余六个 bug 条目无 LoadUnitS2 条款/证据绑定，保持未分类留项而不强行映射。
- 第三章正文按阶段 3.1/3.2/3.3 分别建立 §3.2 分组、§3.3 检查点初稿、§3.4 观察精度矩阵；未修改任何已登记输入文件。

### 未确认项与边界

- 本次无 `documents` 独立输入（`document_mode=derive`, `documents={}`），故未创建 `docs/spec/verification/LoadUnitS2-line-map.md` 逐行映射，不伪造物理行号；来源核对以本记录与各 requirement 的证据位置为准。
- 需 owner 确认：`load-s2` 独立合同正文缺失；trigger 是否属 exception 及 prefetchTrain/dcacheKill 冲突；pmpUnaccessable HLVX 项；pipeOutValid 的 kill/全预取抑制口径；shouldWakeup/shouldWriteback 摘要版本；perf_3（LSU-HWPF-MISS-001）缺陷接受/修复；缺失端口/字段（OBS-* 16 项）；producer 合法编码与 mask 布局；权威 commit 与 ExeUnitParams/Parameters 配置。以上均保持 open/inferred，未计入已确认或已通过范围。

## 4. 主要风险、来源冲突与未证明接口

1. **独立规格缺失**：`document_mode=derive`、`documents={}`；`LoadUnitS2/design__load-s2.md` 是验证侧依据 RTL/Scala 整理的摘要，`design__README.md:3` 明确“未声明设计 owner 批准”。因此功能 requirement 不能标为 `confirmed`；本阶段不伪造独立 oracle，后续行为分组/场景保持 inferred/open 并附来源与 next_action。
2. **Scala 与生成 RTL 端口不一致**：Scala `LoadUnitS2` 有 `io.kill`、`io.specialMode`、`io.pipeIn.ready`/`io.pipeOut.ready`、`io.dcacheResp.ready`、`io.debugInfo`、`prefetchTrain.bits.pc/refillLatency` 等，生成 RTL 端口表缺少上述端口（未见 `io_kill`/`io_specialMode`，`pipeIn/pipeOut` 仅 valid+bits，无 debugInfo 输出）。这可能是 soc-split 裁剪或源码漂移，需用户/设计 owner 确认；验证只能按实际 RTL 端口，不补造缺失输入（如 `kill` 只能通过 redirect 条件观察）。
3. **摘要与 RTL 不一致候选**：`design__load-s2.md` §4 的 `pmpUnaccessable = pmp_ld & tlbAccessResult[1]` 省略了 RTL/Scala 的 `pmp_instr & (&fuOpType[6:5]) & ~fuOpType[0]`（HLVX 项）；§7 `shouldWakeup` 写 `~isSwPrefetch` 而 RTL 为 `~instrType[2]`（所有 prefetch），`shouldWriteback` 摘要含 `trigger==1` 项而 RTL/Scala 为 `shouldWakeup | exception | matchInvalid` 且 `exception` 不含 trigger；§8 摘要写 `~(kill | isHwPrefetch)` 而 RTL `pipeOutValid <= ~(kill | instrType[2]) & valid`；§5 摘要 gen 含 `trigger==1` 且 §9 dcacheKill 含 `trigger==1`、prefetchTrain.valid 写 `~gen.orR`，而 RTL 的 exception 不含 trigger、dcacheKill 无 trigger 显式项、prefetchTrain.valid 为 `~exception`。这些按资料冲突保留两侧证据，要求用户提供独立 owner 规格裁定，不按 RTL 擅改要求文档。
4. **已知性能事件缺陷**：`perf_3` 条件 `isHwPrefetch & cause_6` 中 `isHwPrefetch` 要求 `instrType[2]` 而 `cause_6` 的 `troubleMaker` 要求 `~instrType[2]`，结构恒 0；`verification__README.md` 已登记 `LSU-HWPF-MISS-001`。作为观察项保留，不视为规范期望。
5. **无复位输出寄存器/无背压**：`pipeOutBits_*` 仅在 `pipeIn_valid` 时更新且不受 reset 清零（仅 `pipeOutValid` 有异步高有效 reset，见 `LoadUnitS2/LoadUnitS2.sv:680-686`），无效拍 payload 为保持值/未初始化值，比较必须限定在真实有效沿；`pipeIn/pipeOut` 无 ready 端口，每拍推进，不能按背压协议假设。
6. **输出省略**：`pipeOutBits` 未导出 `uop` 全字段与内部 `debugInfo`；`prefetchTrain` 未导出 pc/refillLatency；`io_pipeIn` 未导出 `uop.pc/perfDebugInfo/tracertlInfo`。这些消费者的完整字段按未证明/上层承接处理，不以现有端口替代需求。
7. **合法输入域待确认**：各输入的 producer 编码（`entrance` 位义、`cause_11` 与 `specialModeReplay`、`tlbAccessResult` 编码、`fuOpType` HLVX 编码、redirect ROB ring 年龄、`stdDataWrite` 窗口时序、nuke query 的年龄/掩码规则、`mask` 布局）只能从 RTL/Scala 推断，缺少上游合同；合法前态与生产可达性需后续核实并保留 inferred/open。

## 5. 覆盖目标与测试规划（本阶段不写全量用例）

- 设计摘要 §10 列出 10 个候选语义族：S2-KILL（redirect/prefetch 输出抑制）、S2-FWD（五路 forward 字节覆盖与 sqDataInvalid）、S2-CLASS（NC/MMIO 分类）、S2-EXC（AF/AM/HWE 重算）、S2-CAUSE（C0..C11 条件与互斥）、S2-FAST（fast replay 路径与 eligibility）、S2-QUERY（RAR/RAW 查询 valid/dataValid/字段）、S2-STATUS（wakeup/writeback/matchInvalid/causeOrR）、S2-TRAIN（prefetchTrain 与 prefetch 标志）、S2-REG（输出寄存器空拍保持、perf 计数）。这些仅作为后续阶段分组候选，本阶段不声明覆盖或验证结果。
- 覆盖目标状态：任务未约定具体百分比门槛。按 guide_doc/ut_coverage.md 后续需收集当前真实全量的原生 line/branch/toggle 证据并逐零点分类（gap/optional，optional 需独立项目依据），功能场景需覆盖后续声明的 active 场景；不默认要求所有指标 100%。是否设定数值门槛及是否接受已知缺陷/未覆盖范围需要用户确认（open）。
- 本阶段不编写全量用例、不运行仿真、不宣称任何行为已验证；环境、模型、checker、tests 与行为分组/场景由后续独立阶段逐步补全。

## 6. 退出约定与待用户确认项

- 用户指令为 “Build the Toffee unit test environment for DUT LoadUnitS2, run simulation, and verify functional correctness and coverage. Report verified outcomes and limitations.”：要求真实构建/运行/比较并报告已验证结果与限制，但未明确验收级别是“所有激活场景与要求硬件全通过”还是“允许披露未完成范围与限制的报告交付”。在用户确认前，按不夸大结论的保守约定执行：真实执行记录与原始 FAIL 保留并归因；未执行、未确认或依据不足的范围明确列为未验证/INCOMPLETE，不以工作流结束、bin 命中或退出码 0 宣称硬件通过。
- 需用户确认（open）：(1) 是否提供设计 owner 批准/独立规格以将 RTL 推断要求升级为 confirmed，并裁定第 4 节冲突；(2) 缺失端口（kill/specialMode/ready/debugInfo 等）是有意裁剪还是交付缺失；(3) 覆盖数值目标与验收级别；(4) 已知 perf_3 缺陷及未覆盖范围的接受方式。
- 后续阶段将依据本文件与输入哈希推进；如输入文件哈希变化，需重新盘点并复核受影响规格与证据。

```yaml
kind: design
dut: LoadUnitS2
behavior_groups:
- id: G-PIPE
  behavior: "输出 valid 的 1 拍推进与 kill/硬件预取 endPipe 抑制；异常与 trigger 断点不抑制输出；无 ready/背压。"
  source: "LoadUnitS2/design__load-s2.md#1-模块职责, LoadUnitS2/design__load-s2.md#8-输出寄存器, LoadUnitS2/LoadUnitS2.sv:397-408,680-686,984"
  responsibility: "本层 LoadUnitS2 的 pipeOutValid 时序与 kill/硬件预取抑制；redirect/robIdx 合法编码与 S3 消费者合同由上层承接，保持未证明。"
  requirements: [S2-PIPE-VALID]
- id: G-PAYLOAD
  behavior: "pipeIn_valid=1 时加载输出 payload（被 kill 拍也写入）；无效拍保持；exception/nc/mmio 等重算字段覆盖，其余导出字段透传。"
  source: "LoadUnitS2/design__load-s2.md#8-输出寄存器, LoadUnitS2/LoadUnitS2.sv:718-858,984-1075, LoadUnitS2/NewLoadUnit.scala:1172-1216"
  responsibility: "本层 LoadUnitS2 的导出 pipeOutBits 字段；未导出 uop/debug 字段归 S2-OBS-GAP 留待上层合同。"
  requirements: [S2-PIPE-PAYLOAD]
- id: G-RESET
  behavior: "reset 异步高有效清零 pipeOutValid；pipeOutBits 与 io_perf_* 无复位分支，reset 后首个有效事务前 payload 无规范初值。"
  source: "LoadUnitS2/LoadUnitS2.sv:680-686,718-867,868-983"
  responsibility: "本层 LoadUnitS2 的复位边界；复位前 payload/perf 初值与比较窗口需设计 owner 确认。"
  requirements: [S2-RESET]
- id: G-FWD
  behavior: "SQ/Sbuffer/uncache/MSHR/TLD 五路 forward 字节覆盖判据、sqDataInvalid 对 SQ 覆盖的失效以及 needDCacheAccess。"
  source: "LoadUnitS2/design__load-s2.md#2-forward-覆盖, LoadUnitS2/LoadUnitS2.sv:441-444,453-521, LoadUnitS2/NewLoadUnit.scala:971-1020"
  responsibility: "本层 LoadUnitS2 的 forward 覆盖判定；五路 producer 合法编码、互斥与 mask[15:0] 布局待上游合同确认。"
  requirements: [S2-FWD]
- id: G-CLASS
  behavior: "基于 tlb hit、fault、pbmt 与 pmp_mmio 的 NC/MMIO 分类及 uncache 重放派生。"
  source: "LoadUnitS2/design__load-s2.md#3-ncmmio-分类, LoadUnitS2/LoadUnitS2.sv:395-396,412-419,769-771, LoadUnitS2/NewLoadUnit.scala:930-944,1178-1179"
  responsibility: "本层 LoadUnitS2 的 nc/mmio/pmp_mmio 输出与 uncache 分类；TLB/PMP/pbmt 编码和外部子系统行为不属本层。"
  requirements: [S2-CLASS]
- id: G-EXC
  behavior: "AF（exceptionVec_5）、AM（exceptionVec_4）、HWE（exceptionVec_19）异常重算，含 PMP、向量 uncache、非对齐、denied/corrupt 条件。"
  source: "LoadUnitS2/design__load-s2.md#4-异常重算, LoadUnitS2/LoadUnitS2.sv:409-429,445-452,522-523, LoadUnitS2/NewLoadUnit.scala:936-959,1008-1025"
  responsibility: "本层 LoadUnitS2 的异常向量重算；pmpUnaccessable 摘要冲突、denied/corrupt 优先级需接口 owner 裁定。"
  requirements: [S2-AF, S2-AM, S2-HWE]
- id: G-CAUSE
  behavior: "replay 原因 cause_0..11 的 troubleMaker 门控、store/内存/nuke 类触发条件及集合互斥。"
  source: "LoadUnitS2/design__load-s2.md#5-replay-原因, LoadUnitS2/LoadUnitS2.sv:430-440,524-580,699-712, LoadUnitS2/NewLoadUnit.scala:962-984,1037-1049,1120-1143"
  responsibility: "本层 LoadUnitS2 的 cause 判定；上游 replay 标签（cause_11/nukeFirst）与 nuke 查询协议合法性待确认。"
  requirements: [S2-CAUSE-GATING, S2-CAUSE-STORE, S2-CAUSE-MEM, S2-CAUSE-NUKE]
- id: G-FAST
  behavior: "fast replay 资格、四条路径组合、stdDataWrite 匹配及 RR bank-conflict 快速重放 candidate/grant。"
  source: "LoadUnitS2/design__load-s2.md#6-fast-replay, LoadUnitS2/LoadUnitS2.sv:548-555,667-668,691-698,801-843,1090-1091, LoadUnitS2/NewLoadUnit.scala:1047-1095,1196-1208"
  responsibility: "本层 LoadUnitS2 的 shouldFastReplay 与 rrBankConflictFastReplay；entrance 编码、grant 协议与 stdDataWrite 窗口待上游确认。"
  requirements: [S2-FAST, S2-RRBANK]
- id: G-QUERY
  behavior: "RAR/RAW nuke 查询 valid/dataValid/bits 组合输出，以及查询 nack 进入 cause_9/10。"
  source: "LoadUnitS2/design__load-s2.md#5-replay-原因, LoadUnitS2/LoadUnitS2.sv:556-560,669-671,699-700,1092-1114, LoadUnitS2/NewLoadUnit.scala:1103-1122,1231-1234"
  responsibility: "本层 LoadUnitS2 的组合查询输出与 nack；LQ 接口合同、ready 时序与缺失 pc/debugInfo 字段待确认。"
  requirements: [S2-QUERY]
- id: G-STATUS
  behavior: "matchInvalid、shouldWakeup、shouldWriteback、causeOrR 与 mshrId/handledByMSHR/dataInvalidSqIdx/addrInvalidSqIdx/tlbId/tlbFull/uncacheReplay/ncReplay/specialModeReplay 状态输出。"
  source: "LoadUnitS2/design__load-s2.md#7-wakeup--writeback, LoadUnitS2/LoadUnitS2.sv:687-690,713-715,786-799,840-857,1051-1075, LoadUnitS2/NewLoadUnit.scala:980-982,1160-1161,1209-1214"
  responsibility: "本层 LoadUnitS2 的状态输出；摘要与 RTL 的 shouldWakeup/shouldWriteback 差异需设计 owner 裁定。"
  requirements: [S2-STATUS]
- id: G-TRAIN
  behavior: "prefetchTrain 组合输出 valid/bits 与 isHwPrefetch/isSwPrefetch 标志。"
  source: "LoadUnitS2/design__load-s2.md#9-组合输出, LoadUnitS2/LoadUnitS2.sv:1115-1130, LoadUnitS2/NewLoadUnit.scala:1238-1248"
  responsibility: "本层 LoadUnitS2 的导出 prefetchTrain 字段；缺失 pc/refillLatency 与前端合法编码待确认。"
  requirements: [S2-TRAIN]
- id: G-COMB
  behavior: "组合输出 unalignTailValid 与 dcacheKill。"
  source: "LoadUnitS2/design__load-s2.md#9-组合输出, LoadUnitS2/LoadUnitS2.sv:1076-1089, LoadUnitS2/NewLoadUnit.scala:1225-1228"
  responsibility: "本层 LoadUnitS2 的 unalignTailValid/dcacheKill；DCache 与 S3 消费者合同待确认。"
  requirements: [S2-MISC]
- id: G-PERF
  behavior: "io_perf_0..3 两级寄存性能事件脉冲，含已知 perf_3 结构恒 0（LSU-HWPF-MISS-001）。"
  source: "LoadUnitS2/design__load-s2.md#8-输出寄存器, LoadUnitS2/LoadUnitS2.sv:859-866,1131-1134, LoadUnitS2/NewLoadUnit.scala:1295-1300, LoadUnitS2/verification__README.md#4-当前问题"
  responsibility: "本层 LoadUnitS2 的性能事件输出；perf_3 缺陷修复/接受决定与 perf 事件定义归性能 owner。"
  requirements: [S2-PERF]
- id: G-LEGAL
  behavior: "合法输入域与 producer 编码前提：entrance/pbmt/tlbAccessResult/fuOpType/matchType/robIdx ring/mask/stdDataWrite/instrType/exceptionVec。"
  source: "LoadUnitS2/NewLoadUnit.scala:818-890,894-908, LoadUnitS2/design__load-s2.md#11-依据, LoadUnitS2/LoadUnitS2.sv:46-452"
  responsibility: "本层 LoadUnitS2 的输入前提定义；上游 LSQ/TLB/PMP/DCache/StoreUnit producer 合同尚未提供，保持 open。"
  requirements: [S2-LEGAL-DOMAIN]
- id: G-OBS
  behavior: "导出端口/字段观察缺口：kill/specialMode/ready/debugInfo/prefetchTrain.pc/refillLatency 等在生成 RTL 缺失。"
  source: "LoadUnitS2/design__README.md#2-真实层次, ut_project/results/input_inventory.json, LoadUnitS2/LoadUnitS2.sv:46-378"
  responsibility: "本层以实际 RTL 端口为物理面；缺失字段需设计 owner 确认裁剪或承接，不缩小消费者需求。"
  requirements: [S2-OBS-GAP]
- id: G-VERSION
  behavior: "版本基线、源文件哈希与 ExeUnitParams/Parameters 身份固定。"
  source: "LoadUnitS2/design__README.md#5-设计确认状态, LoadUnitS2/verification__README.md#1-范围与基线, ut_project/results/input_inventory.json"
  responsibility: "本次交付的静态身份固定；权威 commit、参数配置与独立规格版本需用户确认。"
  requirements: [S2-VERSION-PARAM]
requirements:
- id: S2-PIPE-VALID
  statement: 在时钟上升沿，pipeOutValid <= ~(kill | instrType[2]) & pipeIn_valid；异常和 trigger 断点不抑制 pipeOutValid（它们仍需写回 ROB）；复位（posedge reset）将 pipeOutValid 异步置 0。kill 由 redirect.valid
    与 robIdx.needFlush(redirect) 组合决定（RTL kill_T_6 = redirect.valid & ( (redirect.level & sameRobFlag & sameRobValue & isFormer
    相等) | (robFlag ^ redirectFlag ^ (robValue > redirectValue)) | (sameRobFlag & sameRobValue & ~inFormer & redirect.isFormer)
    )）。DUT 无 ready 端口，pipeIn 每拍独立推进，pipeOut 延迟 1 拍。
  precondition: clock 运行；reset 可在任意时刻异步置位；pipeIn_valid 与全部输入在上升沿前稳定；redirect/robIdx 编码满足上游合法域（编码细则见 S2-LEGAL-DOMAIN，仍待确认）。
  observation: 下一拍上升沿后 io_pipeOut_valid；redirect 输入字段与当前 pipeIn 事务 robIdx 的关系；kill 对 io_pipeOut_valid 与 io_dcacheKill 的影响。证据位置：LoadUnitS2/LoadUnitS2.sv:397-408,680-686,984；LoadUnitS2/NewLoadUnit.scala:923-925,1166-1170,1221；LoadUnitS2/design__load-s2.md#8-输出寄存器。
  timing: pipeOutValid 在有效输入后的下一上升沿更新；reset 异步清零；无 ready/背压，每个 pipeIn_valid 拍都推进到输出。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: open
  next_action: 设计摘要 §8 写 pipeOutValid <= ~(kill | isHwPrefetch) & valid，而 RTL/Scala 实际为 ~(kill | instrType[2]) & valid；且生成
    RTL 缺少 io.kill 与 ready 握手。向设计 owner/接口负责人裁定 prefetch 抑制条件与无背压推进语义，取得独立规格后再确认。
- id: S2-PIPE-PAYLOAD
  statement: 当 pipeIn_valid=1 时，上升沿把当前输入事务字段加载到 pipeOutBits_*（被 kill 拍也写入），其中 exceptionVec_5/4/19 被重算值 af/am/hwe 覆盖，nc/mmio
    被分类结果覆盖，pmp_mmio/mshrId/handledByMSHR/tlbId/tlbFull/dataInvalidSqIdx/addrInvalidSqIdx 取自当拍对应输入，其余导出字段直接透传；pipeIn_valid=0
    时全部 pipeOutBits_* 保持原值。payload 寄存器不对 reset 清零。
  precondition: clock 运行；pipeIn_valid 与 payload 在上升沿前稳定；字段位宽与当前 RTL 端口表一致。
  observation: 有效输入下一拍的 io_pipeOut_bits_* 全字段与上一拍输入快照逐项比较；无效拍只验证保持不变，不把上电初值当作期望。证据位置：LoadUnitS2/LoadUnitS2.sv:718-858,984-1075；LoadUnitS2/NewLoadUnit.scala:1172-1216；LoadUnitS2/design__load-s2.md#8-输出寄存器。
  timing: 上升沿采样，有效输入的输出固定延迟 1 拍；有效拍即使被 kill 也更新 payload（但 pipeOut_valid 可为 0）。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向设计 owner 确认 kill 拍仍写 payload、无效拍保持以及 payload 不复位的意图，并确认未导出字段的观察或上层承接（见 S2-OBS-GAP）。
- id: S2-RESET
  statement: DUT 只有高有效输入 reset，且仅异步清零 pipeOutValid（always @(posedge clock or posedge reset) if (reset) pipeOutValid <= 0）；pipeOutBits_*
    与 io_perf_* 寄存器的 always @(posedge clock) 块没有复位分支。初始化块在 reset 下也只把 pipeOutValid 置 0；复位后首个有效事务前 payload 无规范初始值。
  precondition: 在任意时刻施加 reset；复位释放后存在 pipeIn_valid 的首次有效事务。
  observation: reset 有效期间与释放后的 io_pipeOut_valid；首次有效输入前的 payload 仅记录为未初始化/保持，不作行为期望；首个有效输入下一拍的输出。证据位置：LoadUnitS2/LoadUnitS2.sv:680-686,718-867,868-983。
  timing: reset 异步作用于 pipeOutValid；其余寄存器只在上升沿由 pipeIn_valid 使能更新；perf 两级寄存器不随 reset 清零。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向设计 owner 确认复位不清 payload/perf 是否为预期行为、复位释放到首个有效事务之间是否允许任意初值，并确认验证比较是否必须回避该窗口。
- id: S2-FWD
  statement: 字节级 forward 覆盖判据：fullForward = (((~(sqMask | sbufferMask | uncacheMask) & mask) == 0) & ~sqDataInvalid) | ((~mshrMask
    & mask) == 0) | tldForwardResp.valid；sqDataInvalid = sqForwardResp.valid & sqForwardResp.bits.dataInvalid.valid；needDCacheAccess
    = ~fullForward & ~isUncache & ~uncacheReplay。mask=0 时 store 与 mshr 覆盖项恒真。
  precondition: sq/sbuffer/uncache/mshr/tld 五路 forward 响应的 valid 与 forwardMask 由上游按合法协议提供；mask 表示 load 访问字节集合（布局见 S2-LEGAL-DOMAIN
    待确认）；sqDataInvalid 仅在 sqForwardResp.valid 时有效。
  observation: 不直接导出 fullForward/needDCacheAccess；经 cause_0/1/2/4/5/6/8、rar/raw dataValid 等输出间接观察。证据位置：LoadUnitS2/LoadUnitS2.sv:441-444,453-521；LoadUnitS2/NewLoadUnit.scala:971-1020；LoadUnitS2/design__load-s2.md#2-forward-覆盖。
  timing: 同拍组合计算，结果在下一上升沿进入输出寄存器或同拍查询输出。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向 SQ/Sbuffer/Uncache/DCache 接口 owner 确认五路 forward valid/mask/dataInvalid 的合法编码、互斥与同拍优先级，并确认 mask[15:0] 字节布局（VLEN
    按 128 位推断）。
- id: S2-CLASS
  statement: NC/MMIO 分类：mmioBase = tlbAccessResult[1] & ~(exceptionVec_5 | exceptionVec_13 | exceptionVec_21)；isNC = mmioBase
    & (pbmt == 2'b01)；isMMIO = mmioBase & ((pbmt == 2'b10) | ((pbmt == 2'b00) & pmp_mmio))；isUncache = isNC | isMMIO。输出 nc/mmio
    为寄存后的 isNC/isMMIO，pmp_mmio 直通。uncache 重放派生：isNCReplay = uncacheReplay & ncReplay，isMMIOReplay = uncacheReplay & ~ncReplay。
  precondition: tlbAccessResult、pbmt、pmp_mmio 由上游按合法编码提供；tlbAccessResult[1]=TLB hit、exceptionVec_5/13/21 表示 fault 集合按 RTL/Scala
    用法推断。
  observation: 下一拍 io_pipeOut_bits_nc、mmio、pmp_mmio；由分类派生的 exceptionVec_5/4、dcacheKill、shouldWakeup、prefetchTrain.valid、cause_0。证据位置：LoadUnitS2/LoadUnitS2.sv:395-396,412-419,769-771；LoadUnitS2/NewLoadUnit.scala:930-944,1178-1179；LoadUnitS2/design__load-s2.md#3-ncmmio-分类。
  timing: 同拍组合，上升沿寄存到输出；在 pipeOut_valid 拍读取。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向 TLB/PMP/物理内存属性接口 owner 确认 tlbAccessResult、pbmt 与 exceptionVec 位编号的正式编码及合法组合。
- id: S2-AF
  statement: 候选 AF（load access fault，输出 exceptionVec_5）= 输入 exceptionVec_5 | pmpUnaccessable | (instrType[1] & isUncache)
    | (~align & isMMIO) | mshrForwardDenied | tldForwardDenied | afBypassDenied；其中 mshrForwardDenied = mshrForwardResp.valid
    & denied，tldForwardDenied = tldForwardResp.valid & denied，afBypassDenied = uncacheBypassResp.valid & nderr，pmpUnaccessable
    = (pmp_ld | (pmp_instr & (&fuOpType[6:5]) & ~fuOpType[0])) & tlbAccessResult[1]。
  precondition: exceptionVec_5、pmp_ld/pmp_instr、fuOpType、align、各 forward 与 bypass 响应输入合法。
  observation: 下一拍 io_pipeOut_bits_uop_exceptionVec_5；经 exception 参与的 io_pipeOut_valid、dcacheKill、shouldWriteback；pmpUnaccessable
    不单独导出。证据位置：LoadUnitS2/LoadUnitS2.sv:409-423,522；LoadUnitS2/NewLoadUnit.scala:936-953,1024；LoadUnitS2/design__load-s2.md#4-异常重算。
  timing: 同拍组合计算，上升沿寄存输出。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: open
  next_action: 设计摘要 §4 的 pmpUnaccessable 只写 pmp_ld & tlbAccessResult[1]，省略 RTL/Scala 的 pmp_instr & (&fuOpType[6:5]) & ~fuOpType[0]（HLVX）项；向设计
    owner 裁定该项是否为独立规格要求，确认后再定级。
- id: S2-AM
  statement: 候选 AM（load address misaligned，输出 exceptionVec_4）= ~align & instrType[0] & isNC & ~pmpUnaccessable；instrType[0]
    按 Scala accessType.isScalar 推断。
  precondition: align、instrType、isNC、pmpUnaccessable 合法；pmpUnaccessable 定义见 S2-AF（冲突待裁定）。
  observation: 下一拍 io_pipeOut_bits_uop_exceptionVec_4 及 exception 参与的 valid、shouldWriteback、dcacheKill。证据位置：LoadUnitS2/LoadUnitS2.sv:424-426；LoadUnitS2/NewLoadUnit.scala:954-955；LoadUnitS2/design__load-s2.md#4-异常重算。
  timing: 同拍组合，上升沿寄存输出。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向设计 owner 确认 instrType[0]=scalar 与 AM 的 align/NC/~pmpUnaccessable 条件来自独立规格。
- id: S2-HWE
  statement: 候选 HWE（hardware error，输出 exceptionVec_19）= 输入 exceptionVec_19 | mshrForwardCorrupt | tldForwardCorrupt | hweBypassCorrupt；mshrForwardCorrupt
    = mshrForwardResp.valid & corrupt & ~denied，tldForwardCorrupt 同理（denied 时 corrupt 不置位），hweBypassCorrupt = uncacheBypassResp.valid
    & derr。
  precondition: exceptionVec_19、mshr/tld forward 与 uncache bypass 响应输入合法，denied/corrupt/derr 互斥规则由上游提供。
  observation: 下一拍 io_pipeOut_bits_uop_exceptionVec_19 及 exception 参与的 valid、shouldWriteback、dcacheKill。证据位置：LoadUnitS2/LoadUnitS2.sv:427-429,445-452,522-523；LoadUnitS2/NewLoadUnit.scala:957-959,1008-1025；LoadUnitS2/design__load-s2.md#4-异常重算。
  timing: 同拍组合，上升沿寄存输出。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向 DCache/Uncache 接口 owner 确认 denied/corrupt/derr/nderr 的合法组合与优先级，保留 ~denied 门控的独立依据。
- id: S2-CAUSE-GATING
  statement: troubleMaker = ~instrType[2] & ~(exception | isMMIOReplay)；exception = |{exc23, exc21, hwe, exc15, exc13, exc7,
    exc6, af, am, exc3}；causeOrR = |{cause_0..6, 8..11}。cause_3 = (troubleMaker & tlbAccessResult[2]) | specialModeReplay（specialModeReplay
    不受 troubleMaker 门控）；其余导出 cause 均与 troubleMaker 相与。troubleMaker、causeOrR 寄存输出。
  precondition: exceptionVec_3/6/7/13/15/19/21/23、tlbAccessResult[2]、specialModeReplay、isMMIOReplay 合法；exception 覆盖位集合按当前
    RTL 端口与 Scala LduCfg 选择推断（exception 不含 trigger 位）。
  observation: 下一拍 io_pipeOut_bits_troubleMaker、causeOrR、cause_3、specialModeReplay，以及由其派生的 shouldWakeup/shouldWriteback/matchInvalid/查询
    valid。证据位置：LoadUnitS2/LoadUnitS2.sv:430-440,548-549,569-570,701-712；LoadUnitS2/NewLoadUnit.scala:962-965,1073-1075,1132,1143,1204-1211；LoadUnitS2/design__load-s2.md#5-replay-原因。
  timing: 同拍组合，上升沿寄存。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向设计 owner 确认 exception 位集合、trigger 是否属于 exception，以及 specialModeReplay 不门控 cause_3 的独立规格依据。
- id: S2-CAUSE-STORE
  statement: 'store/forward 类 replay cause：cause_1 = troubleMaker & (sqForwardResp.valid & forwardInvalid)；cause_2 = troubleMaker
    & uop.storeSetHit & sqForwardResp.valid & sqForwardResp.bits.addrInvalid.valid；cause_4 = troubleMaker & sqDataInvalid；cause_0
    = troubleMaker & (uncacheReplay ? (isNCReplay & (sqDataInvalid | rarNack | rawNack | nuke | forwardInvalid)) : isUncache)。'
  precondition: sqForwardResp、storeSetHit、uncacheReplay/ncReplay 合法；rarNack/rawNack/nuke 同期有效。
  observation: 下一拍 io_pipeOut_bits_cause_0/1/2/4、causeOrR、shouldFastReplay 路径，以及 dataInvalidSqIdx/addrInvalidSqIdx 输出字段。证据位置：LoadUnitS2/LoadUnitS2.sv:559-568,571,580；LoadUnitS2/NewLoadUnit.scala:977-984,1120-1133,1138-1142；LoadUnitS2/design__load-s2.md#5-replay-原因。
  timing: 同拍组合，上升沿寄存。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向 SQ/Sbuffer 接口 owner 确认 forwardInvalid/addrInvalid/dataInvalid 的合法语义与 uncache 重放中的组合。
- id: S2-CAUSE-MEM
  statement: 内存类 replay cause：cause_5 = troubleMaker & needDCacheAccess & dcacheMSHRNack；cause_6 = troubleMaker & needDCacheAccess
    & dcacheResp.bits.miss；cause_8 = troubleMaker & ((needDCacheAccess & dcacheBankConflict) | (unalignHead & pipeIn.shouldFastReplay))。
  precondition: dcacheMSHRNack、dcacheResp.bits.miss、dcacheBankConflict 由 DCache 代理合法提供；needDCacheAccess 由 S2-FWD 定义；unalignHead/shouldFastReplay
    输入合法。
  observation: 下一拍 io_pipeOut_bits_cause_5/6/8、causeOrR、shouldFastReplay、rrBankConflictFastReplayCandidate 及 perf_1/3 条件。证据位置：LoadUnitS2/LoadUnitS2.sv:550-551,572-578；LoadUnitS2/NewLoadUnit.scala:1134-1137；LoadUnitS2/design__load-s2.md#5-replay-原因。
  timing: 同拍组合，上升沿寄存。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向 DCache 接口 owner 确认 miss/mshrNack/bankConflict 的含义与同拍合法组合，并确认 perf_3 恒 0 的处理（见 S2-PERF）。
- id: S2-CAUSE-NUKE
  statement: 'nuke 与查询 nack 类 cause：nuke = ((nukeMatch0 | nukeMatch1) & ~tlbAccessResult[2]) | pipeIn.cause_11；nukeMatchI
    = staNukeQueryReq_i.valid & (matchType==2 ? paddr[47:6] 相等 : paddr[47:4] 相等) & robIdx 年龄比较（pipeIn.robIdx 老于查询 robIdx：flag^reqFlag^(value>reqValue)
    或同 flag/value 且 ~pipeIn.isFormer & req.isFormer）& ((req.mask & pipeIn.mask) != 0)；cause_9 = troubleMaker & rarNack；cause_10
    = troubleMaker & rawNack；cause_11 = troubleMaker & nuke。'
  precondition: staNukeQueryReq_0/1 的 paddr/matchType/mask/robIdx 按合法域提供；tlbAccessResult[2] 表示 TLB miss；pipeIn.cause_11 与
    fastReplayNukeFirst 为上游 replay 标签。
  observation: 下一拍 io_pipeOut_bits_cause_9/10/11、causeOrR、shouldFastReplay 等。证据位置：LoadUnitS2/LoadUnitS2.sv:524-547,559-560,579-580,699-700；LoadUnitS2/NewLoadUnit.scala:1037-1049,1120-1121,1138-1142；LoadUnitS2/design__load-s2.md#5-replay-原因。
  timing: 同拍组合，上升沿寄存；nuke 受 ~tlbMiss 门控并与 pipeIn.cause_11 相或。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向 StoreUnit/ROB 接口 owner 确认 matchType、ring 年龄比较、mask 重叠与 nukeFirst 的合法域，及 ~tlbMiss 门控 nuke 的优先级。
- id: S2-FAST
  statement: 快速重放判据：fastReplayEligible = ~entrance[2] & ~(unalignHead | entrance[0]) & ~tlbAccessResult[2] & ~specialModeReplay；fastReplayBankConflict
    = cause_8 & (cause_0..6 全 0)；nukeFirst = uop.storeSetHit & ((staReq0.sqIdx == waitSqIdx & staReq0.valid) | (staReq1.sqIdx
    == waitSqIdx & staReq1.valid)) | pipeIn.fastReplayNukeFirst；stdDataWriteMatch = current_0/1 与 previous_0/1 中任一 valid 且
    idx == sqForwardResp.bits.dataInvalid.bits；shouldFastReplay 输出 = pipeIn.shouldFastReplay | (fastReplayEligible & ( (cause_5
    且 cause_0..4 全 0) | fastReplayBankConflict | (cause_11 且除 cause_2 外全 0 且 cause_2 被 nukeFirst 抵消) | (cause_4 且 cause_0..3
    全 0 且 stdDataWriteMatch) ) & ~exception)。
  precondition: entrance 位编码（entrance[0]/[2]）、waitSqIdx/sqIdx、stdDataWrite 窗口、fastReplayNukeFirst 按合法域提供；cause_* 与 exception
    同拍确定。
  observation: 下一拍 io_pipeOut_bits_shouldFastReplay 及由其派生的 causeOrR/shouldWakeup；stdDataWrite 四槽同拍采样。证据位置：LoadUnitS2/LoadUnitS2.sv:548-555,691-698,801-839；LoadUnitS2/NewLoadUnit.scala:1047-1049,1077-1095,1208；LoadUnitS2/design__load-s2.md#6-fast-replay。
  timing: 同拍组合判定，上升沿寄存；四条路径优先级按上式计算。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向设计 owner 确认 entrance 位编码、nukeFirst 抵消规则、stdDataWrite 窗口时序与四条快速重放路径优先级的独立规格。
- id: S2-RRBANK
  statement: rrBankConflictFastReplay = ~kill & fastReplayEligible & fastReplayBankConflict & dcacheRRBankConflict；组合输出 io_rrBankConflictFastReplayCandidate
    = pipeIn_valid & rrBankConflictFastReplay；io_pipeOut_bits_rrBankConflictFastReplay 寄存该判定，io_pipeOut_bits_rrBankConflictFastReplayGrant
    寄存输入 io_rrBankConflictFastReplayGrant。
  precondition: kill、fastReplayEligible、fastReplayBankConflict 同拍有效；dcacheRRBankConflict 与 grant 由仲裁代理提供。
  observation: 同拍 io_rrBankConflictFastReplayCandidate；下一拍 io_pipeOut_bits_rrBankConflictFastReplay/Grant。证据位置：LoadUnitS2/LoadUnitS2.sv:667-668,842-843,1090-1091；LoadUnitS2/NewLoadUnit.scala:1196-1207；LoadUnitS2/design__load-s2.md#6-fast-replay。
  timing: candidate 为同拍组合输出；寄存字段延迟 1 拍；grant-without-candidate 的协议关系需独立确认（Scala 有 XSError 断言）。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向仲裁/StoreUnit owner 确认 candidate-grant 协议、断言是否在生成 RTL 保留，以及无 grant 时的行为。
- id: S2-QUERY
  statement: RAR/RAW nuke 查询：queryValid = ~isMMIOReplay & ~instrType[2] & ~pipeIn.cause_11 & pipeIn.valid（rar 与 raw 的 valid
    相同）；dataValid = fullForward | isNCReplay | (needDCacheAccess & ~dcacheResp.bits.miss & ~dcacheBankConflict)；rar bits 含
    robIdx/paddr/lqIdx/dataValid/nc(=isNCReplay)，raw bits 含 robIdx/paddr/sqIdx/dataValid/mask/isRVC/ftqPtr/ftqOffset；rarNack
    = queryValid & ~rarNukeQueryReq_ready，rawNack = queryValid & ~rawNukeQueryReq_ready，分别进入 cause_9/cause_10。
  precondition: rar/raw ready 与请求字段按 LQRAR/LQRAW 接口合法域提供；pipeIn.cause_11 标签一致。
  observation: 同拍 io_rarNukeQueryReq_* 与 io_rawNukeQueryReq_* 的 valid/bits（组合输出）；下一拍 cause_9/10。证据位置：LoadUnitS2/LoadUnitS2.sv:556-560,669-671,699-700,1092-1114；LoadUnitS2/NewLoadUnit.scala:1103-1122,1231-1234；LoadUnitS2/design__load-s2.md#5-replay-原因。
  timing: 查询与 nack 为同拍组合（valid 与 ready 当拍比较），cause 在下一拍输出。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向 LQ RAR/RAW 接口 owner 确认 query valid/ready 时序、dataValid 含义与字段齐全性（缺失 pc/debugInfo 见 S2-OBS-GAP）。
- id: S2-STATUS
  statement: 状态输出：matchInvalid_out = (sqForwardResp.valid & sq.matchInvalid | sbufferForwardResp.valid & sb.matchInvalid |
    uncacheForwardResp.valid & uncache.matchInvalid) & troubleMaker；shouldWakeup = ~(causeOrR | pipeIn.shouldFastReplay) &
    ~isUncache & ~exception & ~instrType[2]；shouldWriteback = |{shouldWakeup, exc23, exc21, hwe, exc15, exc13, exc7, exc6,
    af, am, exc3} | matchInvalid_raw；mshrId=dcacheResp.bits.mshr_id、handledByMSHR=dcacheResp.bits.handled、dataInvalidSqIdx、addrInvalidSqIdx、tlbId=tlbHint.id、tlbFull=tlbHint.full、uncacheReplay/ncReplay、specialModeReplay
    寄存输出。
  precondition: 上述输入字段合法；matchInvalid_raw 来自 sq/sbuffer/uncache forward valid+matchInvalid。
  observation: 下一拍 io_pipeOut_bits_matchInvalid/shouldWakeup/shouldWriteback/mshrId/handledByMSHR/dataInvalidSqIdx/addrInvalidSqIdx/tlbId/tlbFull/uncacheReplay/ncReplay/specialModeReplay。证据位置：LoadUnitS2/LoadUnitS2.sv:687-690,713-715,786-799,840-857,1051-1075；LoadUnitS2/NewLoadUnit.scala:980-982,1160-1161,1209-1214；LoadUnitS2/design__load-s2.md#7-wakeup--writeback。
  timing: 同拍组合，上升沿寄存；valid=0 时保持上一拍值。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: open
  next_action: 设计摘要 §7 写 shouldWakeup 含 ~isSwPrefetch 且 shouldWriteback 含 trigger==1 项，而 RTL/Scala 为 ~instrType[2] 与 exception（无
    trigger）；向设计 owner 裁定两侧差异并确认 matchInvalid 与 troubleMaker 的组合位置。
- id: S2-TRAIN
  statement: prefetchTrain 组合输出：prefetchTrain.valid = pipeIn_valid & tlbAccessResult[1] & ~exception & ~isUncache & ~uncacheReplay
    & (entrance[6] | entrance[5]) & ~instrType[1]；bits.robIdx/vaddr/paddr 取自 pipeIn，miss=dcacheResp.bits.miss，metaSource=dcacheResp.bits.meta_prefetch，isFirstIssue=(entrance[6]
    | entrance[5])，isHwPrefetch=instrType[2] & ~pftType[1]；生成 RTL 缺失 bits.pc 与 bits.refillLatency（Scala 有）。
  precondition: entrance[5]/[6] 表示 firstIssue（Scala isFirstIssue 推断）；tlbAccessResult[1] 表示 TLB hit；instrType/pftType/pftCoh
    编码按上游合法域提供。
  observation: 同拍 io_prefetchTrain_valid 与 bits（除缺失的 pc/refillLatency）；与 pipeOut 的硬件预取抑制关系。证据位置：LoadUnitS2/LoadUnitS2.sv:1115-1130；LoadUnitS2/NewLoadUnit.scala:1238-1248；LoadUnitS2/design__load-s2.md#9-组合输出。
  timing: 组合输出，当拍有效（不经输出寄存器），与 pipeIn 同拍。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向预取器/前端 owner 获取 pc/refillLatency 的独立观察需求和 entrance firstIssue 位编码，并确认缺失字段是裁剪还是交付缺口；设计摘要 §9 写 prefetchTrain.valid 使用 ~gen.orR（gen 含 trigger==1），RTL 为 ~exception，需一并裁定。
- id: S2-MISC
  statement: 其他组合输出：io_unalignTailValid = pipeIn_valid & entrance[0]；io_dcacheKill = |{kill, exc23, exc21, hwe, exc15, exc13,
    exc7, exc6, af, am, exc3} | isUncache | uncacheReplay | specialModeReplay。
  precondition: entrance[0] 表示 unalignTail（Scala LoadEntrance.isUnalignTail 推断）；exception 与 kill 等输入合法。
  observation: 同拍 io_unalignTailValid 与 io_dcacheKill。证据位置：LoadUnitS2/LoadUnitS2.sv:1076-1089；LoadUnitS2/NewLoadUnit.scala:1225-1228；LoadUnitS2/design__load-s2.md#9-组合输出。
  timing: 组合输出，当拍有效。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向 DCache 与 S3 接口 owner 确认 unalignTailValid/dcacheKill 的消费者合同与合法时序；摘要 §9 dcacheKill 含 trigger==1 而 RTL 无该显式项，需一并裁定。
- id: S2-PERF
  statement: 性能计数输出 io_perf_k_value = {5'b0, Reg2(event_k)}（两级寄存器，2 拍延迟的 0/1 脉冲）：事件 perf_0=pipeIn_valid；perf_1=pipeIn_valid
    & ~kill & cause_6；perf_2=pipeIn_valid & isHwPrefetch（isHwPrefetch=instrType[2] & ~pftType[1]）；perf_3=pipeIn_valid & isHwPrefetch
    & ~kill & cause_6，因 isHwPrefetch 与 cause_6 的 troubleMaker（要求 ~instrType[2]）互斥而结构恒 0（已知 LSU-HWPF-MISS-001）。perf 寄存器不受 reset
    清零。
  precondition: clock 运行；有效输入脉冲；已知缺陷记录见 verification__README.md。
  observation: io_perf_0..3_value 在输入事件后第 2 个上升沿的采样值；因果事件在输入拍定义。证据位置：LoadUnitS2/LoadUnitS2.sv:859-866,1131-1134；LoadUnitS2/NewLoadUnit.scala:1295-1300；LoadUnitS2/verification__README.md#4-当前问题。
  timing: 输入拍组合事件经两级上升沿寄存器延迟后输出；采样沿由环境按实际时序对齐。
  source: LoadUnitS2/LoadUnitS2.sv
  basis: inferred
  next_action: 向性能事件 owner 确认 perf_3 恒 0 是应修复缺陷还是期望观察项，并确认 perf_0..2 事件定义；保留已知缺陷，不按期望改判。
- id: S2-LEGAL-DOMAIN
  statement: 合法输入域与 producer 编码尚无独立合同：entrance[7:0] 各 bit 含义（bit0=unalignTail、bit2=fastReplay、bit5/6=firstIssue 从用法推断）、pbmt[1:0]
    编码（00=PMA、01=NC、10=IO 推断）、tlbAccessResult[2:0] 位义（[1]=hit、[2]=miss，[0]未知）、fuOpType HLVX 编码（[6:5]=2'b11 且 [0]=0）、matchType[1:0]（==2
    用 64B 比较，否则 16B）、robIdx ring 年龄编码（flag/value/isFormer/level）、stdDataWrite current/previous 窗口时序、mask[15:0] 字节布局（每字节 1
    位）、uncacheReplay/ncReplay 编码、accessType instrType[2:0]/pftType[1:0]/pftCoh 编码、exceptionVec 位编号（3/4/6/7/13/15/19/21/23
    与 5 见 af）、uop 各字段合法范围均只能从 RTL/Scala 用法推断。
  precondition: 构造任意场景前必须依据 producer 合同确认编码；当前只有 RTL/Scala 用法与验证侧摘要。
  observation: 无独立 oracle；错误编码可能产生未定义或越界行为，不能作为正常功能反例。证据位置：LoadUnitS2/LoadUnitS2.sv:46-378,395-452；LoadUnitS2/NewLoadUnit.scala:818-890,894-908；LoadUnitS2/design__load-s2.md。
  timing: 输入在时钟沿前稳定；组合输入同拍使用。
  source: LoadUnitS2/NewLoadUnit.scala
  basis: open
  next_action: 向 NewLoadUnit/LSQ/TLB/PMP/DCache/StoreUnit 接口负责人获取 producer 编码与合法域的独立合同；在此之前只按 RTL 推断构造候选激励并保持 inferred/open，不宣称生产可达或
    confirmed。
- id: S2-OBS-GAP
  statement: 观察缺口：生成 RTL 端口缺少 Scala 侧的 io.kill、io.specialMode、io.pipeIn.ready/io.pipeOut.ready、io.dcacheResp.ready、io.debugInfo.*（isBankConflict/isDCacheMiss/isDCacheFirstMiss/isDCacheRealMiss/isForwardFail/isTlbNotMiss/robIdx/hasROBEntry/paddr/pc）、prefetchTrain.bits.pc/refillLatency、rar/raw
    nukeQueryReq 的 pc/perfDebugInfo，且 pipeOut_bits 仅导出 uop 部分字段（无 pc/perfDebugInfo/tracertlInfo 等）。这些字段属于消费者需求，不因现有端口缺失而缩小要求。
  precondition: 以当前实际 RTL 端口为可驱动/可观察物理面；源码与摘要记录期望字段。
  observation: 当前只能观察实际导出端口；缺失字段无法直接判定正确性。证据位置：LoadUnitS2/LoadUnitS2.sv:46-378；LoadUnitS2/NewLoadUnit.scala:824-888,1116-1118,1240-1248；ut_project/results/input_inventory.json:31-45。
  timing: 缺失字段无观察时序，须确认上层承接或导出需求。
  source: ut_project/results/input_inventory.json
  basis: open
  next_action: 向设计 owner 确认缺失端口/字段是有意裁剪还是交付缺口，并明确消费者/上层承接与关闭条件；补齐导出或提供独立消费者合同前保留未证明。
- id: S2-VERSION-PARAM
  statement: '版本与参数：RTL 无 Verilog parameter/localparam；Scala 为 LoadUnitS2(param: ExeUnitParams)(implicit p: Parameters) 但具体配置未给出；三份
    README 声明基线 public-e716c7658 / public-9b0eeb0a5 / public-a0c2a26cb 不一致，身份只能按源文件哈希固定。'
  precondition: 任何独立确认或跨版本比较前必须固定版本与参数。
  observation: 源文件哈希与 README/输入盘点记录。证据位置：LoadUnitS2/design__README.md:3,77；LoadUnitS2/verification__README.md:8,41-47；ut_project/results/input_inventory.json:8-30。
  timing: 静态资料，无时序。
  source: ut_project/results/input_inventory.json
  basis: open
  next_action: 向用户/设计 owner 确认本次 RTL 的权威 commit、ExeUnitParams/Parameters 配置与独立规格版本，再评估能否升级为 confirmed。
checkpoints:
- id: C-PIPE-ADVANCE
  requirement: S2-PIPE-VALID
  stimulus: 合法前提：clock 运行、reset 已释放、pipeIn_valid 与全部输入在上升沿前稳定，redirect/kill 为对照，异常/trigger 位来自合法域（S2-LEGAL-DOMAIN 未闭合项标 inferred）。拟激励：连续拍驱动
    pipeIn_valid=1/0，覆盖普通 load、带 exception(exceptionVec_3/4/5/6/7/13/15/19/21/23)与 trigger!=0 的 load、空拍。
  observation: 有效相位：输入拍上升沿后下一拍（1 拍延迟）采样本拍输出寄存器。观察字段：io_pipeOut_valid；同拍记录 io_pipeIn_valid、io_redirect_valid/bits_*、io_pipeIn_bits_accessType_instrType、exception
    输入与 io_pipeIn_bits_uop_trigger 快照；连续空拍记录 io_pipeOut_valid。
  comparison: 独立规则：按 1 拍推进合同 pipeOutValid(t+1)=pipeIn_valid(t)&~(kill(t)|instrType[2](t)) 且异常/trigger 不抑制 valid、无 ready/背压（kill/prefetch
    口径待 owner 裁定保持 open，不擅选 RTL 或摘要）。完成义务：逐拍输入与下一拍输出对账，所有驱动拍有比较结论，有限空拍窗口内无额外 valid。
- id: C-PIPE-KILL
  requirement: S2-PIPE-VALID
  stimulus: 合法前提：输入满足 pipeIn_valid=1、合法 redirect 字段与 robIdx 字段（ring 年龄编码待 producer 合同确认，候选按 inferred 标注）。拟激励：构造满足 robIdx.needFlush(redirect)
    的各分支（level、同 rob flag/value+isFormer、value 比较、~inFormer&redirect.isFormer）及 kill=0 对照。
  observation: 有效相位：kill 为同拍组合条件；下一拍沿后采样本拍寄存器输出。观察字段：io_pipeOut_valid、同拍 io_dcacheKill、io_redirect_valid/bits_*、io_pipeIn_bits_uop_robIdx_*
    快照。
  comparison: 独立规则：用独立 needFlush 布尔模型判定 kill=redirect.valid & (rob 年龄/同项关系)，预测 kill=1 时下一拍 io_pipeOut_valid=0、kill=0 时按正常推进，并核对
    io_dcacheKill 含 kill 项。完成义务：覆盖全部分支与正反对照，逐样本确认输入快照与输出拍配对，无未比较拍。
- id: C-PIPE-HWPREF
  requirement: S2-PIPE-VALID
  stimulus: 合法前提：合法 accessType 编码（instrType[2]/pftType[1] 位义待合同确认，按候选 inferred）。拟激励：非 kill 条件下驱动硬件预取候选（instrType[2]=1 且 pftType[1]=0）、全预取对照（instrType[2]=1,pftType[1]=1）与普通
    load（instrType[2]=0）。
  observation: 有效相位：同拍输入/组合输出、下一拍寄存器输出。观察字段：io_prefetchTrain_valid、io_prefetchTrain_bits_isHwPrefetch、io_pipeIn_bits_accessType_instrType/pftType、下一拍
    io_pipeOut_valid。
  comparison: 独立规则：核对硬件预取 endPipe 不写回/不唤醒且按 ~(kill|prefetch) 抑制 pipeOutValid（RTL instrType[2] 全预取与摘要 isHwPrefetch 的冲突两侧证据并列，保持
    open）。完成义务：三类样本逐拍对账，明确标记当前未获 owner 裁定的期望不判 PASS。
- id: C-PAYLOAD-LOAD
  requirement: S2-PIPE-PAYLOAD
  stimulus: 合法前提：pipeIn_valid=1、字段位宽与实际端口一致且输入在沿前稳定；重算输入属于合法域。拟激励：逐项改变导出字段（entrance、accessType、各 exceptionVec、trigger、uop
    身份/地址/控制、vaddr/fullva/size/mask/paddr/unalignHead、tlb 字段、pbmt/gpaddr、replayQueueIdx、nc/mmio 分类输入等），构造无串扰区分向量。
  observation: 有效相位：输入拍上升沿后 1 拍采样寄存输出。观察字段：io_pipeOut_bits_* 全部导出字段完整快照（含 uop_exceptionVec_4/5/19、nc/mmio/pmp_mmio、mshrId/handledByMSHR、dataInvalidSqIdx_*/addrInvalidSqIdx_*、tlbId/tlbFull、uncacheReplay/ncReplay、specialModeReplay、cause_*、causeOrR、troubleMaker
    等）。
  comparison: 独立规则：字段级模型逐字段比较；重算字段按对应 requirement 的独立规则，其余透传字段等于上一拍输入（只有实际导出端口参与，未导出字段按 OBS 表留项）。完成义务：所有导出字段至少有一次可区分非默认值比较，样本与输入快照一一绑定，未导出字段不冒充已检查。
- id: C-PAYLOAD-HOLD
  requirement: S2-PIPE-PAYLOAD
  stimulus: 合法前提：已知有效事务后进入 pipeIn_valid=0 空拍；另含 reset 释放后首个空拍窗口对照（初值不作为期望）。拟激励：先输入一拍已知有效 payload，随后连续驱动 1/2/3 拍空拍，再送入新有效拍。
  observation: 有效相位：每个空拍上升沿后采样输出寄存器。观察字段：io_pipeOut_valid、io_pipeOut_bits_* 全导出字段；记录前一次有效拍 payload 作为基准。
  comparison: 独立规则：空拍期间 payload 全字段保持前一有效拍值不更新且无新有效输出；reset 后首个有效事务前 payload 仅记录不判错。完成义务：连续空拍逐拍比较并确认无新有效输出，确认空拍保持不被误判为初值正确。
- id: C-PAYLOAD-KILLWRITE
  requirement: S2-PIPE-PAYLOAD
  stimulus: 合法前提：pipeIn_valid=1 且 kill=1 可由合法 redirect/robIdx 条件产生；前后拍使用可区分的导出字段值。拟激励：在有效且被 kill 的拍输入新字段值，下一拍寄存器输出观察 payload，随后送非
    kill 有效拍。
  observation: 有效相位：kill 拍上升沿后下一拍采样寄存器输出（pipeOutValid 预期为 0）。观察字段：io_pipeOut_valid、io_pipeOut_bits_* 全字段（尤其与 kill 拍输入对应的字段）。
  comparison: 独立规则：被 kill 拍仍按 C-PAYLOAD-LOAD 字段模型更新 payload，仅 io_pipeOut_valid=0；与后续有效拍比较以区分保持/更新。完成义务：确认 kill 拍 payload 确实更新且
    valid=0，记录该意图推断状态与待 owner 确认项。
- id: C-RESET-VALID
  requirement: S2-RESET
  stimulus: 合法前提：reset 为异步高有效输入；可在任意时刻置位/释放；输入在释放后稳定。拟激励：在已知有效输出/在途事务状态施加 reset（覆盖时钟沿前后相位），保持若干拍后释放，再送首个有效事务。
  observation: 有效相位：reset 有效期间异步采样 io_pipeOut_valid；释放后每拍采样 io_pipeOut_valid 与空拍/首个有效拍输出；同时记录 io_perf_* 与 payload。
  comparison: 独立规则：reset 置位后 io_pipeOut_valid 立即/异步为 0，不依赖 clock；释放后首个 pipeIn_valid 下一拍输出符合其余字段模型；payload/perf 无复位分支现象按观察记录，不把未初始化值作期望。完成义务：覆盖不同
    reset 相位与释放后首事务，确认 valid 清零与首事务正确；payload/perf 初值留 open 需 owner 确认。
- id: C-FWD-COVER
  requirement: S2-FWD
  stimulus: 合法前提：forwardMask/valid 来自五路 producer 合法域（布局/优先级待合同，按 inferred）；mask 覆盖合法字节集合。拟激励：对 SQ/Sbuffer/Uncache/MSHR/TLD
    构造单路全覆盖、部分覆盖、多路并集覆盖、未覆盖；含 mask=0、tldForwardResp.valid=1、mshrMask 全覆盖与无覆盖。
  observation: 有效相位：forward 为同拍组合输入；下一拍读寄存输出与同拍组合查询输出。观察字段：下一拍 io_pipeOut_bits_cause_0/1/2/4/5/6/8、shouldWakeup；同拍 io_rarNukeQueryReq_bits_dataValid、io_rawNukeQueryReq_bits_dataValid、io_prefetchTrain_valid；记录五路
    forward 输入快照。
  comparison: 独立规则：独立 forward 覆盖布尔模型计算 fullForward/needDCacheAccess 并投影到可用导出输出；mask=0 覆盖恒真；不读取 DUT 内部 wire。完成义务：对每个组合确认 fullForward
    投影与预期一致，所有驱动条件有输出观察且无未解释差异。
- id: C-FWD-SQINVALID
  requirement: S2-FWD
  stimulus: 合法前提：sqForwardResp.valid/dataInvalid 合法；mask 可由 SQ 全覆盖。拟激励：SQ 可全覆条件下 dataInvalid.valid=1/0；sqForwardResp.valid=0
    时 dataInvalid.valid=1 对照；与无 SQ forward 全覆盖对照。
  observation: 有效相位：同拍组合输入，下一拍寄存输出与同拍组合查询输出。观察字段：下一拍 io_pipeOut_bits_cause_4、io_pipeOut_bits_dataInvalidSqIdx_*/value、io_pipeOut_bits_cause_5/6/8、io_pipeOut_bits_shouldWakeup、io_rar/rawNukeQueryReq_bits_dataValid。
  comparison: 独立规则：sqDataInvalid=sqForwardResp.valid&sqForwardResp.bits.dataInvalid.valid；valid=0 时 dataInvalid 不使 SQ 覆盖失效；预测
    cause_4 与其他 fullForward 依赖输出。完成义务：三种 valid/dataInvalid 组合逐项比较，确认 dataInvalidSqIdx 透传与有区分输出。
- id: C-CLASS-NCMMIO
  requirement: S2-CLASS
  stimulus: 合法前提：tlbAccessResult、pbmt[1:0]、pmp_mmio 与 exceptionVec fault 位按候选编码提供（正式编码待 TLB/PMP owner 确认，标 inferred）。拟激励：tlbAccessResult[1]=0/1
    × 无 fault/有 fault(5/13/21) × pbmt=00/01/10 × pmp_mmio=0/1 组合。
  observation: 有效相位：同拍组合输入，下一拍寄存输出。观察字段：io_pipeOut_bits_nc、io_pipeOut_bits_mmio、io_pipeOut_bits_pmp_mmio；派生 io_pipeOut_bits_uop_exceptionVec_5/4、io_dcacheKill、io_pipeOut_bits_shouldWakeup。
  comparison: 独立规则：按合同公式 mmioBase=tlbAccessResult[1]&~(exc5|exc13|exc21)、isNC=mmioBase&(pbmt==1)、isMMIO=mmioBase&((pbmt==2)|((pbmt==0)&pmp_mmio))、isUncache=isNC|isMMIO
    比较 nc/mmio/pmp_mmio。完成义务：覆盖全组合与 fault 阻断分支，逐样例核对分类与派生输出。
- id: C-CLASS-REPLAY
  requirement: S2-CLASS
  stimulus: 合法前提：uncacheReplay/ncReplay 为合法上游标签；同拍固定无关 cause 输入。拟激励：在 isUncache/NC 分类基础上遍历 uncacheReplay=0/1 × ncReplay=0/1，并构造
    NC 条件下 cause 相关输入。
  observation: 有效相位：同拍组合输入，下一拍寄存输出；isNCReplay/isMMIOReplay 不直接导出，经输出间接观察。观察字段：io_pipeOut_bits_uncacheReplay、ncReplay、cause_0、causeOrR、shouldWakeup、troubleMaker、同拍
    io_prefetchTrain_valid 与两路 nukeQueryReq_valid。
  comparison: 独立规则：isNCReplay=uncacheReplay&ncReplay、isMMIOReplay=uncacheReplay&~ncReplay；预测 cause_0 仅在 uncache 重放且 isNCReplay
    且有未解决原因时置位，并预测重放对 troubleMaker/查询/prefetch 的抑制。完成义务：四组合逐项比较并确认 ncReplay 的编码语义 open 部分标记。
- id: C-AF-SOURCES
  requirement: S2-AF
  stimulus: 合法前提：exceptionVec_5、pmp 输入、instrType、align、isUncache、mshr/tld forward denied、uncacheBypass nderr 为合法输入；各来源可单独置位。拟激励：分别孤立触发
    exceptionVec_5、instrType[1]&isUncache、~align&isMMIO、mshrForwardResp.valid&denied、tldForwardResp.valid&denied、uncacheBypassResp.valid&nderr，及全零对照与两项并置。
  observation: 有效相位：同拍组合输入，下一拍寄存输出。观察字段：io_pipeOut_bits_uop_exceptionVec_5，以及 io_pipeOut_valid、io_dcacheKill、io_pipeOut_bits_shouldWriteback（exception
    参与项）。
  comparison: 独立规则：按 AF 或项模型比较 exceptionVec_5；tld/mshr denied 需对应 valid；零输入不置位；观察下游 effect。完成义务：每个来源至少一个独立置位样本与全零对照，确认输出差异可归因到对应来源。
- id: C-AF-PMP
  requirement: S2-AF
  stimulus: 合法前提：pmp_ld/pmp_instr/fuOpType/tlbAccessResult 为合法编码（HLVX 编码候选 inferred）。拟激励：遍历 pmp_ld、pmp_instr、fuOpType[6:5]=11/其他、fuOpType[0]=0/1
    与 tlbAccessResult[1]=0/1 组合。
  observation: 有效相位：同拍组合输入，下一拍寄存输出。观察字段：io_pipeOut_bits_uop_exceptionVec_5；同拍记录 io_pmp_ld/io_pmp_instr/io_pipeIn_bits_uop_fuOpType/io_pipeIn_bits_tlbAccessResult。
  comparison: 独立规则：按 RTL/Scala 候选 pmpUnaccessable=(pmp_ld|(pmp_instr&(&fuOpType[6:5])&~fuOpType[0]))&tlbAccessResult[1] 与摘要
    pmp_ld&tlbAccessResult[1] 两版本分别计算，记录二者差异样本。完成义务：确认 tlb hit 门控等共同部分并显式列出冲突样本，未获 owner 裁定前不将差异单侧判为通过。
- id: C-AM
  requirement: S2-AM
  stimulus: 合法前提：align、instrType[0]、isNC 与 pmpUnaccessable 合法；由分类与 PMP 前置条件构造 isNC 与 pmpUnaccessable 状态。拟激励：遍历 align=0/1、instrType[0]=0/1、isNC=0/1、pmpUnaccessable=0/1，重点标出
    ~align&instrType[0]&isNC&~pmpUnaccessable 成立样本与每个阻断项为 0 样本。
  observation: 有效相位：同拍组合输入，下一拍寄存输出。观察字段：io_pipeOut_bits_uop_exceptionVec_4，及 io_pipeOut_bits_uop_exceptionVec_5、io_pipeOut_valid、io_dcacheKill、io_pipeOut_bits_shouldWriteback。
  comparison: 独立规则：exceptionVec_4=~align&instrType[0]&isNC&~pmpUnaccessable；任一因子为 0 不得置 AM；同时触发 AF/HWE 时各异常位独立。完成义务：覆盖真值表关键行与阻断对照，逐样本确认
    exceptionVec_4 与相关输出。
- id: C-HWE
  requirement: S2-HWE
  stimulus: 合法前提：exceptionVec_19、mshr/tld forward valid/denied/corrupt、uncacheBypass valid/derr 合法且 denied/corrupt 组合可为对照。拟激励：分别孤立触发
    exceptionVec_19、mshr valid&corrupt&~denied、tld valid&corrupt&~denied、bypass valid&derr；含 denied&corrupt 同真、valid=0 带 corrupt、全零对照。
  observation: 有效相位：同拍组合输入，下一拍寄存输出。观察字段：io_pipeOut_bits_uop_exceptionVec_19，及 io_pipeOut_valid、io_dcacheKill、io_pipeOut_bits_shouldWriteback。
  comparison: 独立规则：hwe=exc19|mshrCorrupt|tldCorrupt|hweBypassCorrupt，其中 mshr/tld Corrupt=valid&corrupt&~denied、bypass=valid&derr；核对
    ~denied 门控使 denied&corrupt 不置位。完成义务：每个来源孤立样本和门控对照完成比较，确认与 AF/AM 位互不串扰。
- id: C-CAUSE-GATING-HPREC
  requirement: S2-CAUSE-GATING
  stimulus: 合法前提：exceptionVec 导出位、af/am/hwe 重算、tlbAccessResult、specialModeReplay、uncacheReplay/ncReplay、instrType 与各 cause
    输入合法。拟激励：单独置位 exception 各位并测组合、isMMIOReplay=0/1、instrType[2]=0/1 与各 cause 源，构造 troubleMaker=1/0 对照；另测 causeOrR 聚合。
  observation: 有效相位：同拍组合输入，下一拍寄存输出。观察字段：io_pipeOut_bits_troubleMaker、causeOrR、所有导出 cause_0/1/2/3/4/5/6/8/9/10/11、shouldWakeup/shouldWriteback/matchInvalid、同拍
    rar/raw/prefetch 相关 valid。
  comparison: 独立规则：troubleMaker=~instrType[2]&~(exception|isMMIOReplay)，exception=指定导出位或集（trigger 是否在内保持 open）；除 special 项外每个
    cause 均与 troubleMaker 相与；causeOrR=各保留 cause(0..6,8..11) 的或。完成义务：每个门控条件单独置 0 均使相关 cause/输出按模型变化，确认无串扰，冲突 open 位标注。
- id: C-CAUSE-GATING-SPECIAL
  requirement: S2-CAUSE-GATING
  stimulus: 合法前提：tlbAccessResult[2] 与 specialModeReplay 合法，其余门控条件可配置。拟激励：两两组合 troubleMaker 来源（instrType[2]、exception、isMMIOReplay）使
    troubleMaker=1/0，分别驱动 tlbAccessResult[2]=1/0 与 specialModeReplay=1/0 及全零。
  observation: 有效相位：同拍组合输入，下一拍寄存输出。观察字段：io_pipeOut_bits_cause_3、io_pipeOut_bits_specialModeReplay、io_pipeOut_bits_troubleMaker、io_pipeOut_bits_shouldWakeup/shouldWriteback、io_dcacheKill。
  comparison: 独立规则：cause_3=(troubleMaker&tlbAccessResult[2])|specialModeReplay，特别核对 specialModeReplay 不依赖 troubleMaker；tlbAccessResult[2]
    项在 troubleMaker=0 时被门控。完成义务：覆盖 troubleMaker=0/1 下两来源全部组合，确认特殊路径唯一不门控。
- id: C-CAUSE-STORE
  requirement: S2-CAUSE-STORE
  stimulus: 合法前提：sqForwardResp/storeSetHit/uncacheReplay/ncReplay/rarNack/rawNack/nuke/forwardInvalid 合法同拍标签；store 类各输入可独立设置。拟激励：分别驱动
    cause_1(valid&forwardInvalid)、cause_2(storeSetHit&valid&addrInvalid.valid)、cause_4(sqDataInvalid)、cause_0(uncacheReplay?isNCReplay&原因集合:isUncache)各成立与不成立；覆盖
    troubleMaker=1/0、uncacheReplay=0/1、isNCReplay=0/1 对照。
  observation: 有效相位：同拍组合输入，下一拍寄存输出。观察字段：io_pipeOut_bits_cause_0/1/2/4、causeOrR、shouldFastReplay、io_pipeOut_bits_dataInvalidSqIdx_*/value、addrInvalidSqIdx_*/value。
  comparison: 独立规则：按 cause_0/1/2/4 合同公式逐位计算（cause_0 在重放/非重放两分支，其余受 troubleMaker 门控），核对 idx 字段透传。完成义务：每条 cause 独立可区分样本与阻断对照；对无法独立判定的开通项保留
    inferred。
- id: C-CAUSE-MEM
  requirement: S2-CAUSE-MEM
  stimulus: 合法前提：dcacheMSHRNack、dcacheResp.miss、dcacheBankConflict、unalignHead、pipeIn.shouldFastReplay、isUncache/uncacheReplay
    合法。拟激励：对 needDCacheAccess 由 forward 覆盖/uncache 条件构造 0/1；分别孤立置位 mshrNack、miss、bankConflict 与 unalignHead&shouldFastReplay；并构造组合与
    needDCacheAccess=0 阻断样本。
  observation: 有效相位：同拍组合输入，下一拍寄存输出；candidate 同拍组合。观察字段：io_pipeOut_bits_cause_5/6/8、causeOrR、shouldFastReplay、io_rrBankConflictFastReplayCandidate、io_perf_1_value/io_perf_3_value。
  comparison: 独立规则：cause_5=troubleMaker&needDCacheAccess&dcacheMSHRNack、cause_6=troubleMaker&needDCacheAccess&dcacheResp.bits.miss、cause_8=troubleMaker&((needDCacheAccess&dcacheBankConflict)|(unalignHead&pipeIn.shouldFastReplay))；needDCacheAccess=0
    时 5/6=0。完成义务：确认每个 cause 与阻断样本、并记录 perf_3 观察与已知 LSU-HWPF-MISS-001 结构恒 0 的关系。
- id: C-CAUSE-NUKE
  requirement: S2-CAUSE-NUKE
  stimulus: 合法前提：staNukeQueryReq_0/1 与 pipeIn.robIdx/mask/paddr、tlbAccessResult[2]、pipeIn.cause_11、rarNack/rawNack 按合法域提供（matchType/ring
    编码待合同确认）。拟激励：覆盖匹配/不匹配 paddr（16B/64B）、mask 重叠/不重叠、robIdx 年龄新旧与 isFormer 规则、tlb miss 门控、pipeIn.cause_11 标签、rarNack/rawNack
    条件。
  observation: 有效相位：同拍组合输入，下一拍寄存输出。观察字段：io_pipeOut_bits_cause_9/10/11、causeOrR、shouldFastReplay、io_dcacheKill；记录查询/robIdx/paddr/mask
    输入快照。
  comparison: 独立规则：nuke=((nukeMatch0|nukeMatch1)&~tlbAccessResult[2])|pipeIn.cause_11，match 比较含 paddr 粒度、ring 年龄、mask 重叠；cause_9/10/11=troubleMaker&rarNack/rawNack/nuke。完成义务：每个匹配维度单变量对照确认必要性与充分性，保留
    tlb miss 下 cause_11 标签仍生效的验证。
- id: C-FAST-ELIG
  requirement: S2-FAST
  stimulus: 合法前提：entrance[2]/[0]、unalignHead、tlbAccessResult[2]、specialModeReplay、storeSetHit、waitSqIdx/sqIdx、stdDataWrite
    四槽、dataInvalidSqIdx、fastReplayNukeFirst 合法。拟激励：逐一翻转 fastReplayEligible 每个前提、nukeFirst 两来源、stdDataWrite current/previous
    四槽 valid 与索引匹配/不匹配。
  observation: 有效相位：同拍条件经下一拍寄存输出观察。观察字段：io_pipeOut_bits_shouldFastReplay、causeOrR、shouldWakeup；同拍记录以上前提与 stdDataWrite/请求索引快照。
  comparison: 独立规则：按 fastReplayEligible=~entrance[2]&~(unalignHead|entrance[0])&~tlbAccessResult[2]&~specialModeReplay、nukeFirst
    与 stdDataWriteMatch 公式计算；仅改变单一前提应改变资格/匹配。完成义务：逐前提对照样本全部比较，确认无被遗漏的资格因子。
- id: C-FAST-PATHS
  requirement: S2-FAST
  stimulus: 合法前提：cause_*、exception 集、nukeFirst、stdDataWriteMatch、pipeIn.shouldFastReplay 同拍合法。拟激励：分别构造四条路径及其阻断样本：cause_5 且
    0..4 全 0；bankConflict(cause_8 且 0..6 全 0)；cause_11 且除 cause_2 外 0 且 nukeFirst 抵消；cause_4 且 0..3 全 0 且 stdDataWriteMatch；加
    exception 置位阻断、额外 cause 阻止与 pipeIn.shouldFastReplay=1 样本。
  observation: 有效相位：同拍条件，下一拍寄存输出。观察字段：io_pipeOut_bits_shouldFastReplay、io_pipeOut_bits_cause_*、io_pipeOut_bits_uop_exceptionVec_*
    与 shouldWakeup。
  comparison: 独立规则：按 shouldFastReplay 公式逐路径计算，核对 ~exception 总阻断、额外 cause 阻断、nukeFirst 抵消 cause_2 与 pipeIn 标签优先保留。完成义务：每条路径至少一个独立正样本和至少一个去掉唯一条件后的对照，确认路径不互相冒充。
- id: C-RRBANK
  requirement: S2-RRBANK
  stimulus: 合法前提：kill、fastReplayEligible、fastReplayBankConflict（由 cause_8 且 cause_0..6=0）、dcacheRRBankConflict、io_rrBankConflictFastReplayGrant、pipeIn_valid
    合法。拟激励：逐一改变各前提并驱动 grant=1/0，覆盖 candidate=1/0 与 grant 无 candidate 对照。
  observation: 有效相位：candidate 为同拍组合输出（输入稳定后在沿前采样），rrBankConflictFastReplay/Grant 为下一拍寄存输出。观察字段：io_rrBankConflictFastReplayCandidate、io_pipeOut_bits_rrBankConflictFastReplay、io_pipeOut_bits_rrBankConflictFastReplayGrant。
  comparison: 独立规则：rrBankConflictFastReplay=~kill&fastReplayEligible&fastReplayBankConflict&dcacheRRBankConflict，candidate=pipeIn_valid&rrBankConflictFastReplay；寄存器延迟
    1 拍且 grant 直接寄存。完成义务：覆盖组合与阻断样本；grant-without-candidate 协议关系标未确认，仅记录不擅判。
- id: C-QUERY-REQ
  requirement: S2-QUERY
  stimulus: 合法前提：pipeIn.valid、isMMIOReplay(派生)、instrType[2]、pipeIn.cause_11 与 fullForward/isNCReplay/needDCacheAccess/miss/bankConflict
    合法同拍；RAR/RAW 请求字段来自 pipeIn。拟激励：分别改变 queryValid 四个门控与 dataValid 三个来源，驱动合法 RAR/RAW 请求样本与字段可区分值。
  observation: 有效相位：查询为同拍组合输出（输入稳定后在上升沿前采样）。观察字段：io_rarNukeQueryReq_valid/bits_{robIdx_*,paddr,lqIdx_*,dataValid,nc}、io_rawNukeQueryReq_valid/bits_{robIdx_*,paddr,sqIdx_*,dataValid,mask,isRVC,ftqPtr_*,ftqOffset}；记录同拍输入快照。
  comparison: 独立规则：queryValid=~isMMIOReplay&~instrType[2]&~pipeIn.cause_11&pipeIn.valid（两路相同）；dataValid=fullForward|isNCReplay|(needDCacheAccess&~miss&~bankConflict)；bits
    逐字段等于同拍 pipeIn 对应字段。完成义务：逐字段核对两路请求并确认缺失 pc/perfDebugInfo 按 OBS 表留项，不当作已观察。
- id: C-QUERY-NACK
  requirement: S2-QUERY
  stimulus: 合法前提：queryValid 可成立/不成立，ready 信号合法；无关 cause 输入固定。拟激励：queryValid=1/0 × rar_ready=1/0 × raw_ready=1/0 组合（含仅一路 0），覆盖
    troubleMaker=1/0 对照。
  observation: 有效相位：同拍两路 valid 与 ready；nack 结果在下一拍寄存 cause 输出。观察字段：io_rarNukeQueryReq_valid、io_rawNukeQueryReq_valid、同拍 ready，下一拍
    io_pipeOut_bits_cause_9/cause_10、causeOrR。
  comparison: 独立规则：rarNack=queryValid&~rar_ready、rawNack=queryValid&~raw_ready，且仅分别进入 cause_9/cause_10（受 troubleMaker 门控）。完成义务：全部
    ready/valid 组合逐项比较，确认 ready 在 queryValid=0 时不影响输出。
- id: C-STATUS-WAKE
  requirement: S2-STATUS
  stimulus: 合法前提：causeOrR、pipeIn.shouldFastReplay、isUncache、exception 集与 instrType[2] 合法同拍；为摘要/RTL 差异保留 trigger 与 prefetch
    标志样本。拟激励：改变每个 shouldWakeup 因子、shouldWriteback 的 exception/matchInvalid 来源与 trigger 样本。
  observation: 有效相位：同拍条件，下一拍寄存输出。观察字段：io_pipeOut_bits_shouldWakeup、shouldWriteback、causeOrR、troubleMaker、cause_*、uop_trigger、io_pipeIn_bits_accessType_instrType。
  comparison: 独立规则：按 RTL/Scala 公式 shouldWakeup=~(causeOrR|pipeIn.shouldFastReplay)&~isUncache&~exception&~instrType[2]、shouldWriteback=shouldWakeup|exception|matchInvalid
    比较；摘要含 trigger==1/isSwPrefetch 的版本单列冲突证据，保持 open 不按 RTL 改期望。完成义务：每个因子孤立对照与综合样本逐拍比较，差异样本明确标注待裁定。
- id: C-STATUS-FIELDS
  requirement: S2-STATUS
  stimulus: 合法前提：sq/sbuffer/uncache forward valid+matchInvalid、troubleMaker、dcacheResp mshr_id/handled、tlbHint id/full、data/addr
    invalid idx、uncacheReplay/ncReplay/specialModeReplay 合法同拍。拟激励：三路 forward 分别置位及组合，matchInvalid 1/0 × troubleMaker 1/0，逐项改变其余字段值。
  observation: 有效相位：同拍条件，下一拍寄存输出。观察字段：io_pipeOut_bits_matchInvalid、mshrId、handledByMSHR、dataInvalidSqIdx_*/value、addrInvalidSqIdx_*/value、tlbId、tlbFull、uncacheReplay、ncReplay、specialModeReplay。
  comparison: 独立规则：matchInvalid_out=(sq.valid&sq.matchInvalid | sbuffer.valid&sbuffer.matchInvalid | uncache.valid&uncache.matchInvalid)&troubleMaker；其余寄存字段等于上一拍输入对应值。完成义务：确认每路来源与
    troubleMaker 阻断、状态字段逐项透传，未导出 debugInfo 不冒充已检查。
- id: C-TRAIN
  requirement: S2-TRAIN
  stimulus: 合法前提：pipeIn_valid、tlbAccessResult[1]、exception 集、isUncache、uncacheReplay、entrance[5]/[6]、instrType[1]/[2]、pftType[1]、dcacheResp
    miss/meta_prefetch 合法同拍。拟激励：逐一翻转 prefetchTrain.valid 每个门控因子，并改变 robIdx/vaddr/paddr/miss/metaSource/isFirstIssue/isHwPrefetch
    输入使各 bits 可区分。
  observation: 有效相位：prefetchTrain 为同拍组合输出（上升沿前稳定后采样）。观察字段：io_prefetchTrain_valid、io_prefetchTrain_bits_{robIdx_*,vaddr,paddr,miss,metaSource,isFirstIssue,isHwPrefetch}。
  comparison: 独立规则：prefetchTrain.valid=pipeIn_valid&tlbAccessResult[1]&~exception&~isUncache&~uncacheReplay&(entrance[6]|entrance[5])&~instrType[1]，bits
    各字段按对应输入/派生公式逐项核对；缺失 pc/refillLatency 明确未观察。完成义务：全部 valid 门控因子与 bits 字段有可区分样本，未导出字段不判为通过。
- id: C-MISC
  requirement: S2-MISC
  stimulus: 合法前提：pipeIn_valid、entrance[0]、kill、exception 集、isUncache、uncacheReplay、specialModeReplay 合法同拍（instrType[2] 等作为无关对照）。拟激励：分别孤立置位
    entrance[0]、kill、各 exception 位、isUncache/uncacheReplay/specialModeReplay，并构造全零对照。
  observation: 有效相位：两输出为同拍组合输出，输入稳定后在上升沿前采样。观察字段：io_unalignTailValid、io_dcacheKill；同拍记录输入快照。
  comparison: 独立规则：unalignTailValid=pipeIn_valid&entrance[0]；dcacheKill=|{kill,exception 集,isUncache,uncacheReplay,specialModeReplay}（exception
    集按当前导出位，trigger 是否在内保持 open）。完成义务：每来源孤立置位与全零对照逐拍比较，确认两个组合输出无串扰。
- id: C-PERF
  requirement: S2-PERF
  stimulus: 合法前提：连续时钟拍中 pipeIn_valid、isHwPrefetch(由 instrType/pftType)、kill、cause_6、reset 合法变化。拟激励：构造单拍与连续拍事件序列覆盖 perf_0(valid)、perf_1(valid&~kill&cause_6)、perf_2(valid&isHwPrefetch)、perf_3
    候选(valid&isHwPrefetch&~kill&cause_6)、reset 脉冲后序列。
  observation: 有效相位：输入事件拍后第 2 个上升沿采样 io_perf_0..3_value；同时保留输入拍与中间拍时间戳/事件定义（cause_6 与 isHwPrefetch 互斥）。
  comparison: 独立规则：2 拍延迟事件模型依次计算 perf_0..2 预期；perf_3 按已知 LSU-HWPF-MISS-001 原 RTL 结构恒 0 记录观察值，不将缺陷改判为期望通过；若独立期望为应计数则保留 FAIL/未决。完成义务：覆盖四路事件与
    reset 前后拍，核对事件对齐与清零边界（perf 寄存器不复位按观察记录）。
- id: C-LEGAL-DOMAIN
  requirement: S2-LEGAL-DOMAIN
  stimulus: 合法前提：本检查点约束合法激励域，不驱动非法编码作为正常反例；输入清单：entrance[7:0]、pbmt[1:0]、tlbAccessResult[2:0]、fuOpType[11:0]、matchType[1:0]、robIdx
    flag/value/isFormer、mask[15:0]、stdDataWrite current/previous 四槽时序、instrType[2:0]/pftType[1:0]/pftCoh、exceptionVec 位编号、NukeQuery
    mask。拟激励：枚举来自 producer 合同的合法取值与互斥规则，缺合同项登记候选编码和端口压力边界。
  observation: 有效相位：静态/事务构造时记录每个场景使用的输入编码、前态来源与生产可达性；观察来源为上游 producer 合同与输入盘点，而非 DUT 内部。观察字段：上述编码字段与场景参数标签。
  comparison: 独立规则：对照各上游 producer 合同（当前缺失）逐字段核对合法域；无合同项保持 open 并标 inferred，不把端口压力样本当正常功能反例，也不得据此宣称生产可达或 confirmed。完成义务：形成合法域清单与未决项清单并关联到每个场景的
    stimulus 前提；获取独立合同后复核。
- id: C-OBS-GAP
  requirement: S2-OBS-GAP
  stimulus: 合法前提：静态核对，无缺失引脚驱动；以当前实际 RTL 端口与 Scala/摘要消费者需求清单为输入。拟激励：逐项比对 LoadUnitS2/LoadUnitS2.sv 端口表、LoadUnitS2/NewLoadUnit.scala
    消费/产生路径与输入盘点记录。
  observation: 有效相位：静态；观察字段为实际导出端口清单（含 io_pipeOut_bits_* 子集、io_prefetchTrain_bits_*、io_rar/rawNukeQueryReq_bits_*、缺失的 kill/specialMode/ready/debugInfo/pc/refillLatency）。
  comparison: 独立规则：按 observation-precision 三向分类逐项判定关闭/承接/未验证，检查是否误把端口现状当需求；缺字段记录关闭条件、承接层、影响。完成义务：维护观察矩阵覆盖每个缺失字段并提供独立依据前保持未证明，不以本检查点冒充硬件已检查。
- id: C-VERSION-PARAM
  requirement: S2-VERSION-PARAM
  stimulus: 合法前提：静态核对；读取当前工作区 RTL/Scala 文件与 README/input_inventory。拟激励：计算 LoadUnitS2/LoadUnitS2.sv 与 LoadUnitS2/NewLoadUnit.scala
    的 SHA-256，提取 design__README.md、verification__README.md、input_inventory.json 中的基线/参数声明。
  observation: 有效相位：静态；观察字段为文件哈希、README 声明 commit、Scala ExeUnitParams/Parameters 定义与配置缺失、input_inventory 的 design_spec/verification_spec/document_mode。
  comparison: 独立规则：核对当前哈希与 input_inventory 一致（sv=0f2dc..., scala=02e66...）；版本基线冲突（e716/9b0e/a0c2）与参数未声明记录 open，非独立输入不能写 confirmed。完成义务：给出身份绑定记录与需用户确认的
    commit/参数 next_action，确认前保持未决。
```
