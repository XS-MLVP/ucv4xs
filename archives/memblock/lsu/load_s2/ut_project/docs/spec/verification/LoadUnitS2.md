
# LoadUnitS2 验证规格

## 1. 范围、来源与责任边界

本规格依据 `ut_project/docs/spec/design/LoadUnitS2.md`（22 条 requirements、16 个 behavior_groups、33 个 checkpoints）与 `LoadUnitS2/LoadUnitS2.sv` 实际端口表维护场景与行为矩阵。`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`，没有设计 owner 批准的独立合同正文，故全部 scenario 的 oracle 均为 inferred/open，不写 confirmed，也不把 RTL 自身当独立正确性证明。

上游 LSQ/SQ、Sbuffer、Uncache、MSHR/TLD、DCache、StoreUnit、TLB/PMP 及 S3/ROB 在 UT 中仅作为协议激励/响应/消费者代理；其内部行为及 NewLoadUnit 父块跨级组合、整核可达性不属于本层责任，按 out-of-domain 登记。LoadUnitS2 没有 ready 端口，pipeIn/pipeOut 为单拍事件加 1 拍寄存输出，不适用握手背压结果域。

### 1.1 来源与本层事务映射

| 来源/生产者或消费者 | DUT 端口与字段 | 本层 / 出域 / 未证明 | 关联要求 |
|---|---|---|---|
| 上游 LSQ/流水生产者代理 | `io_pipeIn_valid`、`io_pipeIn_bits_*` | 本层消费合法 load 事务；生产可达性与编码合法性未证明（open） | S2-PIPE-VALID, S2-PIPE-PAYLOAD, S2-LEGAL-DOMAIN |
| ROB/后端 redirect 代理 | `io_redirect_*` 与 `io_pipeIn_bits_uop_robIdx_*` | 本层组合派生 kill；缺失 `io_kill` 外部独立贡献未证明 | S2-PIPE-VALID, S2-RRBANK, S2-MISC |
| SQ/Sbuffer/Uncache/MSHR forward 代理 | `io_sqForwardResp_*`、`io_sbufferForwardResp_*`、`io_uncacheForwardResp_*` | 本层覆盖判据与 sqDataInvalid；producer 优先级/互斥/mask 布局未证明 | S2-FWD, S2-CAUSE-STORE, S2-STATUS, S2-QUERY |
| TLD/DCache/Uncache bypass 响应代理 | `io_tldForwardResp_*`、`io_dcacheResp_*`、`io_dcacheBankConflict`、`io_dcacheRRBankConflict`、`io_dcacheMSHRNack`、`io_uncacheBypassResp_*` | 本层使用其响应位；DCache/Uncache 内部与 refill 数据出域 | S2-FWD, S2-AF, S2-HWE, S2-CAUSE-MEM, S2-RRBANK, S2-TRAIN |
| StoreUnit nuke 查询代理与 RAR/RAW 接收端 | `io_staNukeQueryReq_0/1_*`、`io_rar/rawNukeQueryReq_*` | 本层组合查询与 nack；nuke 年龄/掩码协议与缺失 pc/debugInfo 字段未证明 | S2-CAUSE-NUKE, S2-QUERY |
| TLB/PMP/tlbHint 代理 | `io_pipeIn_bits_tlbAccessResult`、`io_pipeIn_bits_pbmt`、`io_pmp_ld/instr/mmio`、`io_tlbHint_*` | 本层分类与异常；编码合同 open | S2-CLASS, S2-AF, S2-AM, S2-HWE, S2-STATUS |
| S3/ROB 输出消费者 | `io_pipeOut_valid`、`io_pipeOut_bits_*` | 本层 1 拍寄存输出；未导出 uop/debug 字段与背压出域/未证明 | S2-PIPE-VALID, S2-PIPE-PAYLOAD, S2-OBS-GAP |
| DCache/S3/预取器辅助接收端 | `io_dcacheKill`、`io_unalignTailValid`、`io_prefetchTrain_*` | 本层同拍组合辅助输出；pc/refillLatency 缺失未证明 | S2-MISC, S2-TRAIN, S2-OBS-GAP |
| 性能接收端 | `io_perf_0..3_value` | 本层 2 拍两级寄存事件；perf_3 已知 LSU-HWPF-MISS-001 结构恒 0 | S2-PERF |
| 复位、时钟与静态身份 | `clock`、`reset`、源文件哈希、README 基线 | 本层 reset 边界；权威 commit/ExeUnitParams 配置 open | S2-RESET, S2-VERSION-PARAM |

### 1.2 硬件事务时序约定

- 所有非 `clock`/`reset` 输入由代理在上升沿前稳定；`io_pipeIn_valid=1` 是单个时钟拍的有效事件，无 ready，每个有效拍都推进到输出，S3 在下一上升沿后采样 `io_pipeOut_valid` 与 `io_pipeOut_bits_*`（1 拍延迟）。
- `io_pipeOut_bits_*` 与 `io_perf_*` 寄存器只在有效拍或输入事件使能时更新；`io_pipeIn_valid=0` 为空拍，期望 payload 保持，不把复位后首个有效事务前初值当作期望。
- 同拍组合输出（`io_unalignTailValid`、`io_dcacheKill`、`io_rrBankConflictFastReplayCandidate`、`io_rar/rawNukeQueryReq_*`、`io_prefetchTrain_*`）在输入稳定后、该上升沿前采样；它们不进入输出寄存器，除非另有 requirement 显式循环存。
- `reset` 为异步高有效，仅异步清零 `io_pipeOut_valid`；payload/perf 无复位分支。性能事件在输入事件拍后的第 2 个上升沿采样（两级寄存）。
- 本规格所有场景均为待实现的规划（planned），本阶段不填写尚未执行的 pass/fail；后续执行阶段把实际 run/nodeid 绑定到对应场景。

### 1.3 基本事务 API 与最小合法事务（阶段 9）

本阶段在 `ut_project/transactions.py` 与 `ut_project/env/__init__.py` 提供稳定事务 API，测试只通过该 API 驱动，不直接读写物理引脚，也不在 Execution 内额外 Step。API 明确区分四个阶段：

- 发射（emitted/offered）：调用 `env.drive(request)`/`env.offer(request)` 提交完整 `LoadUnitS2Request`；`LoadUnitS2Request.from_channels/replace_channel/update_fields/minimal_load` 校验 channel/字段完整性、未知/缺失字段、整数类型与无符号位宽范围，不静默补零；`ledger["offered"]` 在提交时计数。
- 接受（accepted）：本层无 ready；`driver.send` 完成且采样到的输入（含 reset）与请求一致、`pipe_in.valid=1` 后，才记录 `ledger["accepted"]`/`outstanding` 并分配 uid；输入投递失败不计接受。
- 响应（response）：被接受事务的输出在下一采样拍（1 拍延迟）经独立 expected 比较后入队；`env.receive()` 按 uid 顺序返回，`completed`/`cancelled` 依据实际 `io_pipeOut_valid`；空拍/等待有界，不轮询有利值，不伪造响应。
- 结束（finish）：`env.finish()` 只做守恒检查，要求响应队列为空、无 pending、`outstanding=0`、`accepted=completed+cancelled` 且 scoreboard 无失败；不自动 reset、补响应或推进时钟。

最小合法事务候选 `LoadUnitS2Request.minimal_load()`（inferred/open，依据 S-PIPE-ADV-NORMAL/S-PIPE-PAYLOAD 与 §1.2 时序约定）：`pipe_in.valid=1`、普通 load `instrType=0`、`pftType=0`、`pftCoh=0`、`entrance=0`、`size=2` 与 `mask=0x000F`、`align=1`、`tlbAccessResult=0b010`（hit=1、miss=0、bit0=0）、`pbmt=0`、`paddr=0x1234`/`vaddr=0x5678`/`fullva=0x5678`、可区分 rob/lq/sq 身份（`0x11/0x21/0x12`）、`pdest=0x77`、`isRVC=1`，其余通道显式全零；`rar_query_ready.ready=raw_query_ready.ready=1` 使基线无 nack cause。producer 编码合同仍 open（S2-LEGAL-DOMAIN），该构造仅作为候选最小合法前态，不宣称生产可达或 confirmed；场景可经校验后的 override/`update_fields` 修改字段。

独立判据（由规格公式固定，不读取 DUT 输出生成）：发射后 `offered=1/accepted=1/outstanding=1` 且响应尚未产生（`receive(timeout_cycles=0)` 超时且不推进时钟）；下一拍 `io_pipeOut_valid=1`，透传字段（paddr/pdest/mask/size/robIdx/lqIdx/sqIdx/entrance/instrType 等）等于输入快照，`exceptionVec_5/4/19=0`、`nc/mmio/pmp_mmio=0`、`cause_0..6,8..11=0`、`troubleMaker=1`、`causeOrR=0`、`shouldWakeup=1`、`shouldWriteback=1`、`matchInvalid=0`；同拍查询 `io_rar/rawNukeQueryReq_valid=1`、`bits_dataValid=1`、`bits_paddr/mask` 等等于输入，`comb.unalignTailValid=dcacheKill=0`、`prefetchTrain_valid=0`；事件拍后第 2 拍 `io_perf_0_value=1` 且 `perf_1/2/3=0`；空拍 payload 保持且 `io_pipeOut_valid=0`；`finish()` 要求 `accepted=completed+cancelled=1`。该固定答案/性质与 `model.py` 的独立候选 expected 相互印证，但阶段 9 的接口自检（`tests/test_api_selftest.py`，`@pytest.mark.selftest`）不记作 DUT 功能或覆盖通过；真实 `@pytest.mark.api` 功能测试与覆盖证据留待阶段 12 及后续运行绑定。

## 2. 行为等价类与场景矩阵

### 2.1 类别 × 结果域矩阵

结果域按本层响应结果划分：O1 正常推进/字段完成、O2 取消/抑制/复位、O3 异常/故障重算、O4 重放/nuke/快速重放、O5 查询/nack、O6 状态/写回/匹配失效、O7 辅助组合/性能、O8 残余与出域。单元格中的 `planned` 是计划而非 PASS；`gap` 与 `out-of-domain` 必须带 reason（见 YAML behavior_matrix）；`na` 说明该结果域不适用及依据。

| 类别 \ 结果域 | O1 正常推进/字段 | O2 取消/抑制/复位 | O3 异常/故障 | O4 重放/nuke/快速重放 | O5 查询/nack | O6 状态/写回 | O7 辅助组合/性能 | O8 残余/出域 |
|---|---|---|---|---|---|---|---|---|
| C-PIPE（valid 推进/抑制/复位） | planned: S-PIPE-ADV-NORMAL, S-PIPE-ADV-EXC-TRIGGER | planned: S-PIPE-KILL-MATCH, S-PIPE-KILL-CONTROL, S-RESET-ASYNC-CLEAR; gap: S-PIPE-HWPREF-END, S-RESET-PAYLOAD-PERF; out-of-domain: S-OOD-BACKPRESSURE | na：异常/trigger 不抑制 valid，由 O1 的 S-PIPE-ADV-EXC-TRIGGER 覆盖，异常位重算归 C-EXC | na：replay 原因不改变 pipeOutValid | na：查询为同拍组合，不改变寄存器 valid | na：状态字段归 C-STATUS | na：组合/性能归 C-SIDEBAND/C-PERF | na：上层整合归 C-META 的 S-OOD-UPPER-INTEGRATION |
| C-PAYLOAD（加载/保持/kill 写） | planned: S-PAYLOAD-PASS-THROUGH | planned: S-PAYLOAD-HOLD-IDLE, S-PAYLOAD-KILL-WRITE | planned（重算字段交叉 S-AF-SOURCES/S-AM-TRUTH/S-HWE-SOURCES） | planned（重算字段交叉 S-CLASS-REPLAY-DERIVE 等） | na：查询为组合旁路，不进入 payload（bits 直接来自 pipeIn） | planned（状态字段交叉 S-STATUS-FIELDS） | na：辅助组合/性能不写 payload | gap: S-OBS-GAP（未导出 uop/debug 字段） |
| C-FWD（五路 forward 与 sqDataInvalid） | planned: S-FWD-COVER-FULL, S-FWD-PARTIAL-BOUNDARY | na：覆盖与 kill 并行组合计算，无独立取消结果域 | planned（denied/corrupt 输入交叉 S-AF-SOURCES/S-HWE-SOURCES） | planned: S-FWD-SQINVALID | planned（dataValid 交叉 S-QUERY-REQ） | planned（shouldWakeup 交叉 S-STATUS-WAKE-COMMON） | na：fullForward/needDCacheAccess 不直接导出，经其他域投影 | gap: S-LEGAL-DOMAIN（mask 布局/producer 优先级合同缺失） |
| C-CLASS（NC/MMIO 与重放派生） | planned: S-CLASS-NCMMIO, S-CLASS-FAULT-BLOCK | na：分类不看 kill | planned（fault 阻断 mmioBase 见 S-CLASS-NCMMIO/S-CLASS-FAULT-BLOCK） | planned: S-CLASS-REPLAY-DERIVE | planned（query/prefetch 派生交叉 S-QUERY-REQ/S-TRAIN-VALID-GATE） | planned（shouldWakeup 交叉） | planned（dcacheKill/prefetchTrain 派生交叉 S-MISC-DCACHEKILL/S-TRAIN-VALID-GATE） | gap: S-LEGAL-DOMAIN（TLB/PBMT/PMP 编码合同 open） |
| C-EXC（AF/AM/HWE 重算） | planned（全零对照含于 S-AF-SOURCES/S-AM-TRUTH/S-HWE-SOURCES） | na：重算不依赖 kill；dcacheKill 交叉归 C-SIDEBAND | planned: S-AF-SOURCES, S-AF-PMP-LD, S-AM-TRUTH, S-HWE-SOURCES; gap: S-AF-PMP-HLVX | na：异常阻断 fast replay 见 C-FAST，重算不依赖 replay 原因 | na：dataValid 不直接由异常重算决定 | planned（shouldWriteback 含 exception 交叉 S-STATUS-WAKE-COMMON） | planned（dcacheKill/prefetchTrain.valid 含 exception 交叉 S-MISC-DCACHEKILL/S-TRAIN-VALID-GATE） | gap: S-AF-PMP-HLVX；gap: S-CAUSE-TRIGGER-CONFLICT |
| C-CAUSE（cause 门控/触发/互斥） | planned（全零 cause/troubleMaker 对照含于 S-CAUSE-TROUBLEMAKER） | na：kill 不参与 cause 公式 | planned: S-CAUSE-TROUBLEMAKER; gap: S-CAUSE-TRIGGER-CONFLICT | planned: S-CAUSE-TROUBLEMAKER, S-CAUSE-SPECIAL-CAUSE3, S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0, S-CAUSE-MEM-NEEDDC, S-CAUSE-NUKE-MATCH, S-CAUSE-NUKE-AGE, S-CAUSE-NACK-9-10 | planned（queryValid/nack 交叉 S-QUERY-REQ/S-QUERY-NACK） | planned（causeOrR→shouldWakeup 交叉 S-STATUS-WAKE-COMMON） | planned（perf_1 cause_6 交叉 S-PERF-PULSES） | gap: S-CAUSE-TRIGGER-CONFLICT; gap: S-LEGAL-DOMAIN（nuke matchType/ring 编码） |
| C-FAST（fast replay / RR bank） | planned（阻断对照含于 S-FAST-ELIG/S-FAST-PATHS） | planned（kill 阻断 candidate 见 S-RRBANK-CANDIDATE） | planned（~exception 总阻断见 S-FAST-PATHS） | planned: S-FAST-ELIG, S-FAST-PATHS, S-RRBANK-CANDIDATE | na：fast replay 不直接产生查询输出 | planned（shouldWakeup 含 ~shouldFastReplay 交叉 S-STATUS-WAKE-COMMON） | planned（candidate 同拍组合在 S-RRBANK-CANDIDATE） | gap（grant-without-candidate 协议 open，S-RRBANK-CANDIDATE 仅记录不判 PASS）；gap: S-LEGAL-DOMAIN（entrance/stdDataWrite 编码） |
| C-QUERY（RAR/RAW 查询与 nack） | planned: S-QUERY-REQ | na：kill 不参与 queryValid | na：异常位不直接进入 queryValid（isMMIOReplay 属分类派生） | planned: S-QUERY-NACK, S-CAUSE-NACK-9-10 | planned: S-QUERY-REQ, S-QUERY-NACK | planned（shouldWakeup 受 cause_9/10 影响交叉 S-STATUS-WAKE-COMMON） | planned（dataValid 与 prefetchTrain 同拍输入交叉 S-FWD-COVER-FULL） | gap: S-OBS-GAP（缺 pc/perfDebugInfo）；gap: S-LEGAL-DOMAIN（LQ ready 时序） |
| C-STATUS（wakeup/writeback/状态） | planned: S-STATUS-FIELDS, S-STATUS-WAKE-COMMON | na：kill 不直接进入状态字段（仅经 dcacheKill） | planned（shouldWriteback 含 exception 见 S-STATUS-WAKE-COMMON） | planned（shouldWakeup 受 causeOrR/shouldFastReplay 阻断） | planned（状态透传字段与查询无直接耦合，按 S-STATUS-FIELDS 核对） | planned: S-STATUS-WAKE-COMMON, S-STATUS-FIELDS | na：状态为寄存输出，辅助/性能归 C-SIDEBAND/C-PERF | gap: S-STATUS-WAKE-CONFLICT（摘要与 RTL 差异） |
| C-SIDEBAND（prefetchTrain/unalignTail/dcacheKill） | planned: S-TRAIN-VALID-GATE, S-TRAIN-BITS | planned: S-MISC-DCACHEKILL, S-MISC-UNALIGN-TAIL | planned（dcacheKill 含异常见 S-MISC-DCACHEKILL） | planned（prefetchTrain/dcacheKill 含 isUncache/uncacheReplay/specialModeReplay） | na：查询输出归 C-QUERY | na：辅助组合不依赖状态寄存器 | planned: S-TRAIN-VALID-GATE, S-TRAIN-BITS, S-MISC-UNALIGN-TAIL, S-MISC-DCACHEKILL | gap: S-OBS-GAP（pc/refillLatency 缺失）；gap: S-CAUSE-TRIGGER-CONFLICT |
| C-PERF（perf 两级事件） | planned: S-PERF-PULSES（perf_0..2 对齐） | planned（~kill 门控与 reset 不复位边界见 S-PERF-PULSES/S-RESET-ASYNC-CLEAR） | na：异常不直接定义 perf 事件 | planned（cause_6 门控 perf_1 见 S-PERF-PULSES）；gap: S-PERF-PERF3 | na：查询不参与 perf 事件 | na：状态不进入 perf 事件 | planned: S-PERF-PULSES; gap: S-PERF-PERF3 | gap: S-PERF-PERF3（LSU-HWPF-MISS-001）；gap: S-LEGAL-DOMAIN（isHwPrefetch 编码） |
| C-META（合法域/观察缺口/版本） | na：元要求不是硬件行为结果域 | na：同上 | na：同上 | na：同上 | na：同上 | na：同上 | na：同上 | gap: S-LEGAL-DOMAIN, S-OBS-GAP, S-VERSION-PARAM; out-of-domain: S-OOD-UPPER-INTEGRATION, S-OOD-EXTERNAL-SUBSYS |

### 2.2 场景等价类与区分性样本

下表为场景的合法前提/历史、合并或拆分依据、正确与代表性错误算法的可检查差异，以及后续执行阶段的计划位置（planned nodeid 待模板与实现阶段登记）。每格状态与 YAML scenarios 对齐；gap/out-of-domain 的关闭条件见 YAML reason 与 §4。

| 场景 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异（区分点） | 计划检查位置 | 状态 |
|---|---|---|---|---|---|
| S-PIPE-ADV-NORMAL | valid 单拍/连续/空拍，无 kill，reset 释放 | 正常流水的 1 拍推进基类；连续流与空拍合为时序边界 | 正确：t+1 valid=1/t valid=0；错误（组合直通/2 拍延迟/丢拍）产生不同 valid 序列 | tests/test_pipe.py（planned） | planned |
| S-PIPE-ADV-EXC-TRIGGER | valid=1，异常位/trigger 置位，无 kill | 异常/trigger 不抑制 valid 的专门边界，与正常流水分开 | 正确：仍有 valid=1；错误（把异常/trigger 当抑制）产生 valid=0 | tests/test_pipe.py（planned） | planned |
| S-PIPE-KILL-MATCH | redirect.valid=1 且 robIdx 各 needFlush 匹配分支 | 拆分 kill 正样本（匹配）与负对照，分别验证取消与推进 | 独立 needFlush 模型各分支 PV=0；错误（漏/多判分支）改变 PV 与 dcacheKill | tests/test_pipe.py（planned） | planned |
| S-PIPE-KILL-CONTROL | redirect.valid=0 或年龄/flag/isFormer 不匹配 | 负对照单列，避免正样本掩盖错误 kill 判定 | 正确：PV=1；错误（把相邻/回绕年龄判为 kill）PV=0 | tests/test_pipe.py（planned） | planned |
| S-PIPE-HWPREF-END | prefetch 候选 vs 全预取 vs 普通 load，无 kill | 摘要与 RTL 的预取抑制口径冲突，单列 deferred | 两个候选公式对 pftType[1]=1 预测不同 | 待 owner 裁定后定义（gap） | gap |
| S-PAYLOAD-PASS-THROUGH | valid=1，全导出字段可区分，重算输入合法 | 透传/重算字段统一字段级模型，一次覆盖全字段 | 正确：透传=输入快照、重算按公式；错误（字段错配/漏重算）产生字段差异 | tests/test_payload.py（planned） | planned |
| S-PAYLOAD-HOLD-IDLE | 已知有效拍后 1/2/3 空拍，再新有效拍 | 保持语义边界单列；reset 后初值窗口只记录 | 正确：空拍保持旧值；错误（空拍更新/清零）改变 payload | tests/test_payload.py（planned） | planned |
| S-PAYLOAD-KILL-WRITE | valid=1 且 kill=1，前后拍字段可区分 | kill 拍写 payload 的独立推断意图，与正常加载区分 | 正确：PV=0 但 payload=新值；错误（kill 不写）保留旧值 | tests/test_payload.py（planned） | planned |
| S-RESET-ASYNC-CLEAR | 有效输出后在时钟沿前后异步 reset 并释放 | 异步清零与释放后首事务；payload/perf 初值另列 deferred | 正确：reset 立即 PV=0；错误（同步清零/不清）在沿间或释放后不同 | tests/test_reset.py（planned） | planned |
| S-RESET-PAYLOAD-PERF | reset 后观察 payload/perf 初值 | 无独立合同，单列 deferred | 无唯一期望；需 owner 确认是否应清零与比较窗口豁免 | 待 owner 确认（gap） | gap |
| S-FWD-COVER-FULL | mask 非零，四路 forward valid/mask 全组合，含 mask=0、TLD、MSHR | 覆盖判据主类；单路/并集/未覆盖合并，边界另拆 | 正确 fullForward/needDCacheAccess 投影；错误（漏 mask=0 恒真/漏 TLD）改变 cause/dataValid | tests/test_fwd.py（planned） | planned |
| S-FWD-PARTIAL-BOUNDARY | 每路缺单字节、并集补全覆盖、单字节/全 mask | 字节级边界单列，区分逐字节正确与整体地址近似 | 错误（按地址范围/整字判断）会把缺 1 字节误判为全覆盖 | tests/test_fwd.py（planned） | planned |
| S-FWD-SQINVALID | sqForwardResp.valid × dataInvalid_valid 四组合 | sqDataInvalid 门控及 dataInvalidSqIdx 透传独立检查 | valid=0 时 dataInvalid 不失效；错误（直接用 dataInvalid）误清覆盖 | tests/test_fwd.py（planned） | planned |
| S-CLASS-NCMMIO | tlb hit/fault/pbmt/pmp_mmio 组合 | 分类公式主表；全组合关键行定向，无需全笛卡尔积 | 正确 nc/mmio 公式；错误（错 pbmt 编码/漏 fault 阻断）不同 | tests/test_class.py（planned） | planned |
| S-CLASS-FAULT-BLOCK | fault 5/13/21 或 tlb miss，pbmt/pmp_mmio 可分类 | 阻断边界单列，与正分类成对控制 | 错误（仍分类为 NC/MMIO）使 nc/mmio=1 | tests/test_class.py（planned） | planned |
| S-CLASS-REPLAY-DERIVE | uncacheReplay × ncReplay 四组合与 cause_0 原因子 | isNCReplay/isMMIOReplay 不导出，经 cause/查询/prefetch 观察 | 错误（交换 nc/ncReplay 优先级）改变 cause_0 与抑制 | tests/test_class.py（planned） | planned |
| S-AF-SOURCES | 各 AF 来源单独/并置/全零 | 或项来源逐项隔离与零对照合并 | 正确 exceptionVec_5=OR；错误（漏 valid 门控/漏 ~denied 来源）不同 | tests/test_exc.py（planned） | planned |
| S-AF-PMP-LD | pmp_ld × tlb hit，非 HLVX 编码 | 两版本共同部分，可独立判定的正/负对照 | 正确 pmpUnaccessable=pmp_ld&hit；错误（漏 tlb 门控）不同 | tests/test_exc.py（planned） | planned |
| S-AF-PMP-HLVX | pmp_instr=1、fuOpType HLVX 编码、tlb hit | 摘要省略 HLVX 项与 RTL/Scala 冲突，单列 deferred | 摘要预测 0、RTL/Scala 预测 1 | 待 owner 裁定（gap） | gap |
| S-AM-TRUTH | align × instrType[0] × isNC × pmpUnaccessable | 四因子真值表关键行与每阻断项对照 | 正确 ~align&instrType[0]&isNC&~pmpUnaccessable；错误（多/漏因子）不同 | tests/test_exc.py（planned） | planned |
| S-HWE-SOURCES | 各 HWE 来源孤立 + denied&corrupt/valid=0 对照 | 或项与 ~denied 门控成对控制 | 正确 denied 时 corrupt 不置位；错误（漏 ~denied）置位 | tests/test_exc.py（planned） | planned |
| S-CAUSE-TROUBLEMAKER | exception 各位、isMMIOReplay、instrType[2] 与各 cause 源 | 门控/聚合主类；causeOrR 并入本场景核对 | 正确 troubleMaker 门控与 causeOrR；错误（漏门控/错或集）不同 | tests/test_cause.py（planned） | planned |
| S-CAUSE-TRIGGER-CONFLICT | trigger!=0 且无其他异常，记录 gen/dcacheKill/prefetchTrain.valid | 摘要含 trigger 项与 RTL/Scala 不含冲突，单列 deferred | 两侧对 troubleMaker/dcacheKill/prefetchTrain.valid 预测不同 | 待 owner 裁定（gap） | gap |
| S-CAUSE-SPECIAL-CAUSE3 | troubleMaker × tlb miss × specialModeReplay | 特殊路径不门控的唯一例外单列 | 正确 specialModeReplay 直接置 cause_3；错误（一并门控）在 TM=0 不同 | tests/test_cause.py（planned） | planned |
| S-CAUSE-STORE-PATHS | cause_1/2/4 各来源与阻断，TM=1/0 | 四条 store/forward cause 主类，cause_0 分支另拆边界 | 正确各自公式；错误（错 cause 编号/漏 TM）改变指定位 | tests/test_cause.py（planned） | planned |
| S-CAUSE-STORE-UNCACHE0 | uncacheReplay/ncReplay/isUncache 与 cause_0 原因子 | cause_0 重放/非重放分支边界单列 | 错误（重放时直接用 isUncache/漏 isNCReplay）改变 cause_0 | tests/test_cause.py（planned） | planned |
| S-CAUSE-MEM-NEEDDC | needDCacheAccess=1/0 × mshrNack/miss/bankConflict/unalignHead&shouldFastReplay | 三个内存 cause 共用 needDCacheAccess 门控，合为等价类并逐 cause 隔离 | 错误（needDCacheAccess=0 仍置 5/6/8）不同 | tests/test_cause.py（planned） | planned |
| S-CAUSE-NUKE-MATCH | paddr 16B/64B 粒度、mask 重叠、rob 年龄、tlb miss、cause_11 | nuke 匹配主类，年龄回绕边界另拆 | 错误（错粒度/漏 mask/漏 ~tlbMiss）改变 nuke/cause_11 | tests/test_cause.py（planned） | planned |
| S-CAUSE-NUKE-AGE | robIdx ring 相邻/回绕、同 flag/value isFormer 组合 | 年龄边界历史单列，避免仅用远距离地址 | 错误（直接数值比较/忽略 isFormer）在边界产生相反匹配 | tests/test_cause.py（planned） | planned |
| S-CAUSE-NACK-9-10 | queryValid × rar/raw ready × troubleMaker 对照 | nack 进入 cause_9/10 的独立检查；与 S-QUERY-NACK 分工为 cause 结果域 | 错误（ready=0 不置 cause 或置错 cause）不同 | tests/test_cause.py（planned） | planned |
| S-FAST-ELIG | 逐因子翻转 eligibility、nukeFirst 两来源、stdDataWrite 四槽 | 资格因子与匹配因子主类，逐前提单变量 | 错误（漏任一资格因子/槽位）改变资格与 shouldFastReplay | tests/test_fast.py（planned） | planned |
| S-FAST-PATHS | 四条路径正样本 + exception/额外 cause/标签对照 | 路径互斥与优先级合为关键交叉类 | 错误（路径串扰/漏 ~exception）改变 shouldFastReplay | tests/test_fast.py（planned） | planned |
| S-RRBANK-CANDIDATE | kill/eligibility/bankConflict/RRBankConflict/valid 翻转与 grant=1/0 | candidate 组合与寄存字段一气呵成；grant 协议仅记录 | 错误（漏 kill 或错用 pipeIn_valid）改变 candidate/寄存判定 | tests/test_fast.py（planned） | planned |
| S-QUERY-REQ | queryValid 四因子、dataValid 三来源、bits 可区分 | 查询同拍组合主类，逐字段与门控合成 | 错误（错判 isMMIOReplay 门控或 dataValid 来源）改变 valid/dataValid/bits | tests/test_query.py（planned） | planned |
| S-QUERY-NACK | queryValid × rar/raw ready × troubleMaker | 握手 nack 结果域，与 cause 结果域成对但分开场景 | 错误（queryValid=0 时 ready 影响输出/ready=0 不 nack）不同 | tests/test_query.py（planned） | planned |
| S-STATUS-WAKE-COMMON | trigger=0、instrType[2]=0 下各 shouldWakeup 因子 | 摘要/RTL 冲突之外的共同可判定部分 | 正确 shouldWakeup/shouldWriteback 共同公式；错误（漏任一阻断）不同 | tests/test_status.py（planned） | planned |
| S-STATUS-WAKE-CONFLICT | trigger!=0 或 prefetch 标志样本 | 摘要 ~isSwPrefetch/trigger 项与 RTL 差异，单列 deferred | 两侧对 shouldWakeup/shouldWriteback 预测不同 | 待 owner 裁定（gap） | gap |
| S-STATUS-FIELDS | 三路 matchInvalid × troubleMaker，其余状态字段逐项变化 | matchInvalid 门控与透传字段合为状态字段类 | 错误（漏 valid 或 troubleMaker 门控、字段错配）不同 | tests/test_status.py（planned） | planned |
| S-TRAIN-VALID-GATE | prefetchTrain.valid 各门控因子逐项翻转（trigger=0） | valid 门控主类；trigger 冲突归 S-CAUSE-TRIGGER-CONFLICT | 错误（漏 tlb hit/isUncache/uncacheReplay/instrType[1]）改变 valid | tests/test_train.py（planned） | planned |
| S-TRAIN-BITS | robIdx/vaddr/paddr/miss/metaSource/firstIssue/isHwPrefetch 可区分 | bits 逐字段主类；缺 pc/refillLatency 留 OBS-GAP | 错误（字段错接/metaSource 取错）改变对应 bit；未导出不判 | tests/test_train.py（planned） | planned |
| S-MISC-UNALIGN-TAIL | pipeIn_valid × entrance[0] 四组合 | 组合输出真值表基类 | 错误（漏 valid 门控/错用其他 entrance 位）不同 | tests/test_misc.py（planned） | planned |
| S-MISC-DCACHEKILL | kill、各 exception、isUncache、uncacheReplay、specialModeReplay 孤立/全零 | OR 来源逐项隔离与零对照 | 错误（漏项/错门控）改变 dcacheKill | tests/test_misc.py（planned） | planned |
| S-PERF-PULSES | 连续拍事件序列覆盖 perf_0/1/2 与 reset 边界 | 2 拍延迟事件对齐与灭活边界（perf_3 另列） | 错误（延迟 1 拍/漏事件/清零 perf）改变第 2 沿采样值 | tests/test_perf.py（planned） | planned |
| S-PERF-PERF3 | isHwPrefetch 与 cause_6 候选样本及 reset 前后 | 已知 LSU-HWPF-MISS-001 结构恒 0，独立期望待裁定 | 观察值 0 与规范计数期望差异不能当 PASS | 待性能 owner 裁定（gap） | gap |
| S-LEGAL-DOMAIN | 静态：producer 编码与合法前态清单 | 无 producer 合同，单列 deferred/gap | 缺独立合法域；非法编码不能充正常反例 | 待接口 owner 提供合同（gap） | gap |
| S-OBS-GAP | 静态：实际端口 vs 消费者需求清单 | 缺端口/字段清单单列 deferred/gap | 未导出字段无法硬件观察；不冒充已检查 | 待 design owner 确认（gap） | gap |
| S-VERSION-PARAM | 静态：文件哈希与 README/参数声明 | 权威 commit 与参数配置缺失，单列 deferred/gap | 身份只能以哈希固定，不能写 confirmed | 待用户/owner 确认（gap） | gap |
| S-OOD-BACKPRESSURE | 静态/接口：无 ready 端口 | 接口无背压合同，出域到接口 owner | 不适用本层每拍推进协议 | out-of-domain | out-of-domain |
| S-OOD-UPPER-INTEGRATION | 静态/层次：NewLoadUnit 父块与整核 | 上层跨级组合/可达性，出域 | 本层输出不等同父块/整机行为 | out-of-domain | out-of-domain |
| S-OOD-EXTERNAL-SUBSYS | 静态：LSQ/TLB/PMP/DCache/StoreUnit 内部 | 外部子系统行为，出域 | 代理响应不证明子系统正确 | out-of-domain | out-of-domain |

## 3. 独立 oracle 来源、适用域与身份/粒度

| Oracle 来源 | 版本/条款/配置 | 独立状态与适用范围 | 不能证明/注意 |
|---|---|---|---|
| `LoadUnitS2/design__load-s2.md` §1–§11 | 工作区提供的验证侧摘要；未声明 design owner 批准 | inferred：用作候选公式与行为分类来源；不是 confirmed | 摘要与 RTL 的 pmpUnaccessable/trigger/shouldWakeup/prefetch 差异须保留两侧证据 |
| `LoadUnitS2/LoadUnitS2.sv`、`NewLoadUnit.scala` | sha256 0f2dc36d...319c66 / 02e66167...e1bf05 | 仅实现观察（characterization），不是独立正确性证明 | 不得从实现反推期望或读取内部 wire；用于构造候选与冲突证据 |
| `LoadUnitS2/verification__README.md` | 声明基线与当前 RTL 不一致 | 已知问题/版本线索；不是独立需求合同 | LSU-HWPF-MISS-001 登记 perf_3 已知缺陷，不按它改判 PASS |
| `ut_project/results/input_inventory.json` 与端口表 | inspect 返回的输入盘点 | 静态身份/端口清单（confirmed 仅限盘点事实本身） | 端口形状不构成行为正确性依据 |
| 接口时序不变量（无 ready、1 拍寄存、异步 reset、组合输出分类） | 端口声明与 design spec §3.1 | inferred：用于时序比较与完成义务 | 背压/外部取消语义未确认 |
| 待提供独立合同（load-s2 合同正文、producer 编码、消费者字段清单、owner 冲突裁定） | 当前缺失（document_mode=derive, documents={}） | open：无可用独立 oracle | 取得前相关场景保持 inferred/open 或 gap |

身份、单位与粒度映射：事务身份以输入侧 `io_pipeIn_bits_uop_{robIdx,lqIdx,sqIdx}`、`replayQueueIdx` 与 `io_pipeIn_bits_{vaddr,fullva,paddr,mask}` 建立，期望只由输入历史与独立规则推导，不从输出标签倒推；robIdx 年龄按 flag/value/isFormer/level 关系判定，不能用无符号整数直接比较；nuke 地址粒度由 `staNukeQueryReq_*_bits_matchType` 选择 64B/16B，mask 按逐字节位判定；异常按位编号与来源建模，不把多个异常合并为单布尔；MSHR/tlbId/idx 为透传字段，不混同物理槽或缓存状态。

代表性错误算法与正负对照：例如把 `io_pipeIn_valid` 当组合直通（S-PIPE-ADV-NORMAL 拒绝）、把异常/trigger 当 valid 抑制（S-PIPE-ADV-EXC-TRIGGER 拒绝）、忽略 `~denied`（S-HWE-SOURCES 拒绝）、漏 mask=0 恒真（S-FWD-COVER-FULL 拒绝）、cause_3 错误门控 specialModeReplay（S-CAUSE-SPECIAL-CAUSE3 拒绝）、perf 延迟按 1 拍（S-PERF-PULSES 拒绝）。每个场景均配置去除唯一条件或全零/全对照样本，使错误算法与正确规则产生不同观察。

## 4. 未分类、冲突与残余

- 独立规格与冲突：load-s2 独立合同正文缺失；S-AF-PMP-HLVX、S-PIPE-HWPREF-END、S-CAUSE-TRIGGER-CONFLICT、S-STATUS-WAKE-CONFLICT、S-PERF-PERF3 保留两侧证据与 gap，不按 RTL 擅改期望；需 design/perf owner 书面裁定。
- 观察缺口：OBS-KILL、OBS-SPECIALMODE、OBS-PIPE-READY、OBS-DCACHE-READY、OBS-DEBUGINFO、OBS-PIPEOUT-UOP、OBS-PIPEIN-EXTRA、OBS-PREFETCH-PC、OBS-QUERY-EXTRA、OBS-EXCVEC-PARTIAL、OBS-TLBACCESS-0、OBS-MASK-LAYOUT 未闭合，归 S-OBS-GAP 与 S-LEGAL-DOMAIN；未导出字段不计已检查。
- 合法输入域与版本：producer 编码合同、权威 commit、ExeUnitParams/Parameters 配置和数值覆盖目标仍 open，见 S-LEGAL-DOMAIN、S-VERSION-PARAM 与 design spec §6。
- 大空间策略：对 cause/fast/forward/分类参数采用行为族内单维边界、逐因子阻断、关键交叉与成对正负对照，不做全笛卡尔积；成对/随机补充留待后续随机阶段，并需先用独立合法域约束。
- 出域：背压/ready 握手、外部子系统内部、NewLoadUnit 父块与整核行为由 S-OOD-BACKPRESSURE、S-OOD-EXTERNAL-SUBSYS、S-OOD-UPPER-INTEGRATION 承接，不作为本层通过依据。
- 残余关闭条件：每个 gap 需取得对应 owner 裁定/合同或补齐导出后更新场景；每个 planned 场景需在实现阶段绑定真实合法刺激、独立比较与 completion，并由后续运行给出真实 nodeid 后才可记录 pass/fail。

```yaml
kind: verification
dut: LoadUnitS2
behavior_matrix:
- scenario: S-PIPE-ADV-NORMAL
  outcome: 正常推进完成（1 拍延迟 valid/payload）
  status: planned
- scenario: S-PIPE-ADV-EXC-TRIGGER
  outcome: 异常/trigger 不抑制 pipeOutValid
  status: planned
- scenario: S-PIPE-KILL-MATCH
  outcome: redirect/robIdx kill 取消下一拍 valid
  status: planned
- scenario: S-PIPE-KILL-CONTROL
  outcome: 非匹配 redirect/无 kill 正常推进
  status: planned
- scenario: S-PIPE-HWPREF-END
  outcome: prefetch endPipe 抑制口径冲突
  status: gap
  reason: 摘要 §8（isHwPrefetch）与 RTL/Scala（instrType[2]）对全预取抑制预测相反；next_action 向 design owner 裁定后再补比较
- scenario: S-PAYLOAD-PASS-THROUGH
  outcome: 有效拍全导出字段加载/重算
  status: planned
- scenario: S-PAYLOAD-HOLD-IDLE
  outcome: 空拍 payload 保持与 reset 后初值豁免
  status: planned
- scenario: S-PAYLOAD-KILL-WRITE
  outcome: 被 kill 有效拍仍更新 payload
  status: planned
- scenario: S-RESET-ASYNC-CLEAR
  outcome: 异步 reset 清零 pipeOutValid 与释放后首事务
  status: planned
- scenario: S-RESET-PAYLOAD-PERF
  outcome: reset 对 payload/perf 初值期望
  status: gap
  reason: payload/perf 无复位分支，是否应清零与比较窗口豁免待 design owner 确认；next_action 取得书面合同后补比较
- scenario: S-FWD-COVER-FULL
  outcome: 五路 forward 覆盖判据与 mask=0 恒真
  status: planned
- scenario: S-FWD-PARTIAL-BOUNDARY
  outcome: 单字节缺失/多路并集覆盖边界
  status: planned
- scenario: S-FWD-SQINVALID
  outcome: sqDataInvalid 门控与 dataInvalidSqIdx 透传
  status: planned
- scenario: S-CLASS-NCMMIO
  outcome: NC/MMIO 分类与 fault/tlb 门控
  status: planned
- scenario: S-CLASS-FAULT-BLOCK
  outcome: fault 5/13/21 或 TLB miss 阻断分类
  status: planned
- scenario: S-CLASS-REPLAY-DERIVE
  outcome: uncacheReplay/ncReplay 派生与 cause_0
  status: planned
- scenario: S-PIPE-ADV-NORMAL
  outcome: 背压暂停与多拍握手保持
  status: na
  reason: LoadUnitS2 生成端口无 ready 且合同为每拍单拍推进，背压结果域不适用于本层；若 owner 确认裁剪保持 na，否则由上层/接口合同承接
- scenario: S-CLASS-NCMMIO
  outcome: 缓存数据返回与 refill/tag 错误
  status: na
  reason: 本层 S2 不返回 load 数据也不产生 cache refill/tag error 结果，缓存数据与 refill 正确性不由 LoadUnitS2 证明
- scenario: S-AF-SOURCES
  outcome: AF 各来源或项与全零对照
  status: planned
- scenario: S-AF-PMP-LD
  outcome: pmp_ld&tlb hit 共同项
  status: planned
- scenario: S-AF-PMP-HLVX
  outcome: pmpUnaccessable HLVX 项冲突
  status: gap
  reason: 摘要 §4 省略 HLVX 项而 RTL/Scala 包含；next_action design owner 书面裁定 HLVX 是否独立要求
- scenario: S-AM-TRUTH
  outcome: AM 条件与阻断项
  status: planned
- scenario: S-HWE-SOURCES
  outcome: HWE 或项与 ~denied 门控
  status: planned
- scenario: S-CAUSE-TROUBLEMAKER
  outcome: troubleMaker 门控与 causeOrR 聚合
  status: planned
- scenario: S-CAUSE-TRIGGER-CONFLICT
  outcome: trigger 对 troubleMaker/dcacheKill/prefetchTrain 差异
  status: gap
  reason: 摘要含 trigger==1 项而 RTL/Scala exception 不含 trigger；next_action design owner 裁定 trigger 归属与 gen/dcacheKill/prefetchTrain
    口径
- scenario: S-CAUSE-SPECIAL-CAUSE3
  outcome: cause_3 特殊路径不门控
  status: planned
- scenario: S-CAUSE-STORE-PATHS
  outcome: cause_1/2/4 与 cause_0 非重放分支
  status: planned
- scenario: S-CAUSE-STORE-UNCACHE0
  outcome: cause_0 重放/非重放边界
  status: planned
- scenario: S-CAUSE-MEM-NEEDDC
  outcome: cause_5/6/8 与 needDCacheAccess
  status: planned
- scenario: S-CAUSE-NUKE-MATCH
  outcome: nuke paddr 粒度/mask/tlb 门控
  status: planned
- scenario: S-CAUSE-NUKE-AGE
  outcome: robIdx ring 年龄边界
  status: planned
- scenario: S-CAUSE-NACK-9-10
  outcome: rar/raw nack 进入 cause_9/10
  status: planned
- scenario: S-FAST-ELIG
  outcome: eligibility/nukeFirst/stdDataWriteMatch
  status: planned
- scenario: S-FAST-PATHS
  outcome: 四条 fast replay 路径与阻断
  status: planned
- scenario: S-RRBANK-CANDIDATE
  outcome: RR bank candidate 组合与寄存
  status: planned
- scenario: S-QUERY-REQ
  outcome: RAR/RAW query valid/dataValid/bits
  status: planned
- scenario: S-QUERY-NACK
  outcome: query nack 握手结果域
  status: planned
- scenario: S-STATUS-WAKE-COMMON
  outcome: shouldWakeup/shouldWriteback 共同公式
  status: planned
- scenario: S-STATUS-WAKE-CONFLICT
  outcome: shouldWakeup/shouldWriteback 摘要差异
  status: gap
  reason: 摘要 ~isSwPrefetch 与 trigger 项和 RTL/Scala ~instrType[2]/exception 冲突；next_action design owner 裁定
- scenario: S-STATUS-FIELDS
  outcome: matchInvalid 与状态字段透传
  status: planned
- scenario: S-TRAIN-VALID-GATE
  outcome: prefetchTrain.valid 门控
  status: planned
- scenario: S-TRAIN-BITS
  outcome: prefetchTrain 导出 bits 字段
  status: planned
- scenario: S-MISC-UNALIGN-TAIL
  outcome: unalignTailValid 组合真值表
  status: planned
- scenario: S-MISC-DCACHEKILL
  outcome: dcacheKill OR 来源与全零对照
  status: planned
- scenario: S-PERF-PULSES
  outcome: perf_0..2 两拍延迟与 reset 边界
  status: planned
- scenario: S-PERF-PERF3
  outcome: perf_3 已知缺陷观察
  status: gap
  reason: perf_3 结构恒 0 为 LSU-HWPF-MISS-001，独立性能期望未裁定；next_action 性能 owner 决定修复或接受观察项
- scenario: S-LEGAL-DOMAIN
  outcome: producer 编码合法域缺失
  status: gap
  reason: document_mode=derive 且 producer 合同缺失，编码/可达性仅 inferred/open；next_action 请求各接口 owner 书面合同
- scenario: S-OBS-GAP
  outcome: 缺失端口/字段观察缺口
  status: gap
  reason: OBS-KILL 等缺失端口/字段无独立关闭依据；next_action design owner 确认裁剪或导出并给消费者合同
- scenario: S-VERSION-PARAM
  outcome: 版本基线与参数身份未定
  status: gap
  reason: README 基线 e716/9b0e/a0c2 冲突且 ExeUnitParams/Parameters 未声明；next_action 用户/design owner 确认权威 commit 与参数配置
- scenario: S-OOD-BACKPRESSURE
  outcome: 背压/握手保持出域
  status: out-of-domain
  reason: 生成 RTL 无 ready 端口且本层合同为每拍推进，背压结果域不适用；承接方 NewLoadUnit/接口 owner
- scenario: S-OOD-UPPER-INTEGRATION
  outcome: NewLoadUnit 父块与整核出域
  status: out-of-domain
  reason: 父块跨级组合与整核可达性属上层范围；承接方上层集成验证
- scenario: S-OOD-EXTERNAL-SUBSYS
  outcome: 外部子系统内部行为出域
  status: out-of-domain
  reason: LSQ/TLB/PMP/DCache/StoreUnit 内部行为与生产可达性不属本 DUT 责任；承接方各子系统 owner/上层工程
scenarios:
- id: S-PIPE-ADV-NORMAL
  requirement: S2-PIPE-VALID
  status: active
  stimulus: 上游 LSQ/流水生产者代理在流水输入端口 io_pipeIn_* 驱动：reset 已释放且 io_redirect_valid=0 的前态下，在上升沿前使 io_pipeIn_valid=1 并给出 io_pipeIn_bits_*
    合法 load 字段（io_pipeIn_bits_accessType_instrType[2]=0），随后驱动连续有效拍与 io_pipeIn_valid=0 空拍；接口无 ready/背压，io_pipeIn_valid=1 是单拍事件。S3
    接收端在下一上升沿后检查 io_pipeOut_valid 与 io_pipeOut_bits_*，不等待握手。
  expected: 每个输入有效拍 t 的下一拍 t+1 io_pipeOut_valid=1（固定 1 拍延迟），空拍 t 的下一拍 io_pipeOut_valid=0；连续有效拍逐拍后移 1 拍，无额外或丢失 valid；有效拍 io_pipeOut_bits_*
    与输入/重算模型一致。
  oracle: 独立 1 拍推进时序合同（由 design/LoadUnitS2.md §3.1/§8 与 input_inventory 端口形状推导，inferred；无 confirmed 来源，不读取 DUT 内部 wire）。
  completion: 对驱动窗口内每个上升沿 t 记录 io_pipeIn_valid 快照并核对 t+1 的 io_pipeOut_valid，确认有限空拍窗口无额外 valid；全部核对绑定后续 run/nodeid 后才可记录结果（本阶段不标
    PASS）。
- id: S-PIPE-ADV-EXC-TRIGGER
  requirement: S2-PIPE-VALID
  status: active
  stimulus: io_pipeIn_valid=1 单拍、io_redirect_valid=0、reset 已释放；在上升沿前分别使 io_pipeIn_bits_uop_exceptionVec_{3,4,5,6,7,13,15,19,21,23}
    任一或组合为 1，或使 io_pipeIn_bits_uop_trigger!=0（其余合法 load 字段）；输入在沿前稳定。
  expected: 异常位或 trigger 断点均不抑制输出 valid：下一上升沿后 io_pipeOut_valid=1，导出异常位按重算规则出现在 io_pipeOut_bits_uop_exceptionVec_*（trigger
    透传到 io_pipeOut_bits_uop_trigger）；不会因 exception/trigger 将 io_pipeOut_valid 置 0。
  oracle: design/LoadUnitS2.md S2-PIPE-VALID/S2-PIPE-PAYLOAD 与 §3.1 的异常/trigger 不抑制输出合同（inferred，无 owner 签署）。
  completion: 每个异常位与 trigger 样本均完成 t+1 io_pipeOut_valid 及导出异常位比较，并与无异常 load 对照区分；记录绑定后续 run/nodeid。
- id: S-PIPE-KILL-MATCH
  requirement: S2-PIPE-VALID
  status: active
  stimulus: io_pipeIn_valid=1 单拍且 io_pipeIn_bits_uop_robIdx_{flag,value,isFormer} 与 io_redirect_valid=1、io_redirect_bits_{level,robIdx_flag,robIdx_value,robIdx_isFormer}
    在上升沿前稳定，分别构成独立 needFlush 模型的各匹配分支（同 rob flag/value 且 isFormer 相等、level 匹配、value 年龄比较、~inFormer 且 redirect.isFormer）；io_redirect
    为同拍组合取消条件，无 ready 握手。
  expected: 独立模型判定 kill=1 时，下一上升沿后 io_pipeOut_valid=0（输出取消），且同拍组合输出 io_dcacheKill 捕获 kill 项；payload 更新行为见 S-PAYLOAD-KILL-WRITE；未匹配对照仍推进。
  oracle: 独立 needFlush 布尔模型（由 design/LoadUnitS2.md S2-PIPE-VALID 的 robIdx/redirect 关系规则推导，inferred；ring 年龄编码合法域 open）。
  completion: 覆盖独立模型的每个匹配分支，逐样本记录输入快照并核对 t+1 io_pipeOut_valid=0 与同拍 io_dcacheKill；漏/多判分支的错误算法必须产生不同观察。
- id: S-PIPE-KILL-CONTROL
  requirement: S2-PIPE-VALID
  status: active
  stimulus: io_pipeIn_valid=1 单拍下构造负对照：io_redirect_valid=0，或 io_redirect_valid=1 但 robIdx 关系不满足 needFlush（flag 不同、相邻或回绕 value、isFormer
    不匹配），其余输入在上升沿前稳定。
  expected: 非匹配时 kill=0，下一上升沿后 io_pipeOut_valid=1（按正常 1 拍推进），io_dcacheKill 不由未匹配 redirect 置位；与 S-PIPE-KILL-MATCH 成对区分。
  oracle: 独立 needFlush 布尔模型与 1 拍推进合同的负向对照（inferred）。
  completion: 每个非匹配边界样本完成 t+1 io_pipeOut_valid 与同拍 io_dcacheKill 比较，确认不把相邻/回绕年龄误判为 kill。
- id: S-PIPE-HWPREF-END
  requirement: S2-PIPE-VALID
  status: deferred
  stimulus: io_pipeIn_valid=1 且 io_redirect_valid=0 时，在上升沿前驱动硬件预取候选 io_pipeIn_bits_accessType_instrType[2]=1、io_pipeIn_bits_accessType_pftType[1]=0，以及
    pftType[1]=1 的全预取对照与 instrType[2]=0 普通 load；记录同拍 io_prefetchTrain_valid/io_prefetchTrain_bits_isHwPrefetch 与下一拍 io_pipeOut_valid。
  expected: 摘要 §8 期望 pipeOutValid <= ~(kill|isHwPrefetch)&valid（仅硬件预取抑制），RTL/Scala 为 ~(kill|instrType[2])&valid（全预取抑制）；两版本对
    pftType[1]=1 样本预测相反，当前不能选定唯一期望。
  oracle: design__load-s2.md §8 与 LoadUnitS2.sv/NewLoadUnit.scala 两侧证据（inferred/open 冲突，无 owner 裁定）。
  completion: 取得 owner 对 prefetch 抑制口径的裁定后补成对比较才能关闭；关闭前不判 PASS。
  reason: pipeOutValid 的 prefetch 抑制在摘要 §8（isHwPrefetch）与 RTL/Scala（instrType[2]）冲突，独立 oracle 缺失；next_action：向 design owner
    裁定全预取是否抑制 pipeOutValid 并书面确认。
- id: S-PAYLOAD-PASS-THROUGH
  requirement: S2-PIPE-PAYLOAD
  status: active
  stimulus: reset 已释放，io_pipeIn_valid=1 单拍，在上升沿前为导出字段赋可区分非默认值：io_pipeIn_bits_entrance、accessType_*、uop 身份/控制/地址、vaddr/fullva/size/mask/paddr/align/unalignHead、tlbAccessResult/pbmt/gpaddr、tlbHint、replayQueueIdx
    及各 forward 输入；构造无重算覆盖与有重算覆盖样本，输入沿前稳定。
  expected: 下一上升沿后 io_pipeOut_bits_* 的透传字段等于同拍 io_pipeIn_bits_* 快照；重算字段 io_pipeOut_bits_uop_exceptionVec_5/4/19、nc/mmio/pmp_mmio、mshrId、handledByMSHR、dataInvalidSqIdx_*、addrInvalidSqIdx_*、tlbId、tlbFull、uncacheReplay/ncReplay/specialModeReplay、cause_*、troubleMaker/causeOrR
    等按各自 requirement 模型计算；未导出字段不比较。
  oracle: 字段级独立模型：透传字段等于输入历史快照，重算字段按 design/LoadUnitS2.md 对应 S2-* 公式（全部 inferred/open；不读取 DUT 内部信号）。
  completion: 所有导出字段至少一次非默认可区分值比较，输入快照与输出拍一一绑定；未导出 uop/debug 字段明确不计已检查（见 S-OBS-GAP）。
- id: S-PAYLOAD-HOLD-IDLE
  requirement: S2-PIPE-PAYLOAD
  status: active
  stimulus: 先驱动一拍已知有效事务 io_pipeIn_valid=1（全导出字段可区分），随后连续 1/2/3 拍驱动 io_pipeIn_valid=0 空拍并在空拍中改变输入字段值，再送新有效拍；另在 reset 释放后的首个空拍窗口记录
    payload 但不作期望。
  expected: 空拍期间输出寄存器保持前一有效拍 io_pipeOut_bits_* 全字段不变且 io_pipeOut_valid=0；新有效拍下一拍更新为新 payload 且 valid=1；reset 释放后首个有效事务前 payload
    仅记录为未初始化/保持，不作为期望值。
  oracle: design/LoadUnitS2.md S2-PIPE-PAYLOAD/S2-RESET 与 §3.1 的寄存保持规则（inferred；无初始值规范）。
  completion: 连续空拍逐拍比较全导出 payload 与前一有效快照，确认无新 valid；reset 后初值窗口单独记录未判错。
- id: S-PAYLOAD-KILL-WRITE
  requirement: S2-PIPE-PAYLOAD
  status: active
  stimulus: reset 已释放，io_pipeIn_valid=1 单拍且由合法 io_redirect_valid/robIdx 关系产生 kill=1，在上升沿前驱动与前一拍可区分的新字段值；下一拍紧随非 kill 有效事务。
  expected: 被 kill 拍下一上升沿后 io_pipeOut_valid=0，但 io_pipeOut_bits_* 仍按该有效输入写入新 payload（推断意图）；随后非 kill 有效拍再更新 payload 且 io_pipeOut_valid=1，以区分保持与更新。
  oracle: design/LoadUnitS2.md S2-PIPE-PAYLOAD 与 LoadUnitS2.sv:718-858/984（inferred；kill 拍写 payload 尚待 owner 确认）。
  completion: 确认 kill 拍 payload 等于新输入而非旧值且 valid=0，记录意图为待确认状态。
- id: S-RESET-ASYNC-CLEAR
  requirement: S2-RESET
  status: active
  stimulus: 在已知有效输出/在途事务后分别于时钟上升沿前、后异步置位 io reset=1 并保持若干拍；不等待 clock 直接观察 io_pipeOut_valid，释放 reset 后在上升沿前驱动首个有效事务 io_pipeIn_valid=1。
  expected: reset 置位时 io_pipeOut_valid 异步立即为 0（不依赖时钟沿），保持期间为 0；释放后空拍无新 valid，首个有效输入下一拍 io_pipeOut_valid=1 且 payload 按正常模型；payload/perf
    无复位分支只作观察记录，不作规范初值。
  oracle: design/LoadUnitS2.md S2-RESET 与 LoadUnitS2.sv:680-686 异步复位规则（inferred；无 owner 书面签署）。
  completion: 覆盖 reset 置位相对时钟沿两个相位、异步清零立即检查、释放后首事务比较；payload/perf 初值留 open。
- id: S-RESET-PAYLOAD-PERF
  requirement: S2-RESET
  status: deferred
  stimulus: 在有效事务后施加 reset 并释放，观察首个有效事务前后的 io_pipeOut_bits_* 与 io_perf_*_value 初值/保持。
  expected: payload/perf 寄存器无 reset 分支，复位后首个有效事务前无规范初值；是否应清零及比较窗口豁免需 owner 确认，当前无唯一期望。
  oracle: 缺失独立 owner 合同，仅有 RTL 实现观察（inferred）。
  completion: 取得 owner 确认复位对 payload/perf 的预期与初值窗口规则后补检查；此前不判 PASS。
  reason: S2-RESET next_action 未闭合：payload/perf 无复位分支是否为预期及复位释放至首事务前是否允许任意初值待 design owner 确认；next_action：取得书面合同后补定向比较。
- id: S-FWD-COVER-FULL
  requirement: S2-FWD
  status: active
  stimulus: io_pipeIn_valid=1 且 io_pipeIn_bits_mask 非零，在上升沿前由上游代理驱动 io_sqForwardResp_*/io_sbufferForwardResp_*/io_uncacheForwardResp_*/io_mshrForwardResp_*
    的 valid 与 bits_forwardMask_0..15，覆盖单路全覆盖、部分覆盖、多路并集全覆盖、未覆盖、MSHR 全覆/无覆、io_tldForwardResp_valid=1、mask=0；其余分类/replay 输入固定。
  expected: 独立模型 fullForward=(((~(sqMask|sbufferMask|uncacheMask)&mask)==0)&~sqDataInvalid)|((~mshrMask&mask)==0)|tldForwardResp.valid；needDCacheAccess=~fullForward&~isUncache&~uncacheReplay；mask=0
    时 store 与 mshr 项恒真；经下一拍 cause_0/1/2/4/5/6/8、shouldWakeup 与同拍 io_rar/rawNukeQueryReq_bits_dataValid、io_prefetchTrain_valid
    投影比较。
  oracle: design/LoadUnitS2.md S2-FWD/S2-CAUSE-MEM/S2-QUERY 的独立布尔模型（inferred；mask 字节布局与 producer 优先级 open）。
  completion: 每个组合完成 fullForward/needDCacheAccess 投影比较，所有驱动有对应输出观察且无未解释差异；不读取内部 wire。
- id: S-FWD-PARTIAL-BOUNDARY
  requirement: S2-FWD
  status: active
  stimulus: io_pipeIn_valid=1 下沿前驱动字节级边界：SQ/Sbuffer/Uncache 每路 forwardMask 仅缺 load mask 中单字节、两路并集补齐全覆盖、MSHR 仅部分覆盖、io_tldForwardResp_valid
    单独置 1、mask 单字节/全 16 位、mask=0，并固定 isUncache=uncacheReplay=0 使 needDCacheAccess 可经输出观察。
  expected: 缺任一所需字节且未被其他路/MSHR/TLD 覆盖时 fullForward=0、needDCacheAccess=1（可经 cause_5/6 与 dataValid 模型观察）；并集全覆盖、TLD valid 或 mask=0
    时 fullForward=1、needDCacheAccess=0。
  oracle: 独立字节级覆盖布尔模型（inferred；mask[15:0] 每字节 1 位布局为推断）。
  completion: 每个边界样本逐项比较投影输出，确认单字节缺失不被误判为全覆盖。
- id: S-FWD-SQINVALID
  requirement: S2-FWD
  status: active
  stimulus: 在 SQ forwardMask 可覆盖 load mask 的条件下，沿前遍历 io_sqForwardResp_valid=1/0 与 io_sqForwardResp_bits_dataInvalid_valid=1/0
    四组合；同时观察下一拍 io_pipeOut_bits_cause_4、dataInvalidSqIdx_*/value、cause_5/6/8、shouldWakeup 与同拍 io_rar/rawNukeQueryReq_bits_dataValid。
  expected: sqDataInvalid=io_sqForwardResp_valid&io_sqForwardResp_bits_dataInvalid_valid；SQ valid=0 时 dataInvalid_valid=1
    不使 SQ 覆盖失效；cause_4=troubleMaker&sqDataInvalid；dataInvalidSqIdx 透传同拍输入。
  oracle: design/LoadUnitS2.md S2-FWD/S2-CAUSE-STORE/S2-PIPE-PAYLOAD（inferred）。
  completion: 四种 valid/dataInvalid 组合逐项比较，确认 valid=0 对照与 cause_4/dataInvalidSqIdx 可区分。
- id: S-CLASS-NCMMIO
  requirement: S2-CLASS
  status: active
  stimulus: io_pipeIn_valid=1，沿前遍历 io_pipeIn_bits_tlbAccessResult[1]=0/1 × io_pipeIn_bits_uop_exceptionVec_{5,13,21} 全零或任一置位
    × io_pipeIn_bits_pbmt=00/01/10 × io_pmp_mmio=0/1；其余分类输入固定，记录同拍输入快照。
  expected: 独立公式 mmioBase=tlbAccessResult[1]&~(exc5|exc13|exc21)；isNC=mmioBase&(pbmt==01)；isMMIO=mmioBase&((pbmt==10)|((pbmt==00)&pmp_mmio))；isUncache=isNC|isMMIO；下一拍
    io_pipeOut_bits_nc/mmio/pmp_mmio 及派生 exceptionVec_5/4、io_dcacheKill、shouldWakeup 按模型。
  oracle: design/LoadUnitS2.md S2-CLASS 独立分类公式（inferred；TLB/PBMT/PMP 编码待 owner 确认）。
  completion: 覆盖关键组合与 fault 阻断分支，逐样本核对分类输出和派生输出；记录后续 run/nodeid。
- id: S-CLASS-FAULT-BLOCK
  requirement: S2-CLASS
  status: active
  stimulus: io_pipeIn_valid=1；在 io_pipeIn_bits_tlbAccessResult[1]=1、io_pipeIn_bits_pbmt=01/10/00 且 io_pmp_mmio=1 可分类的条件下，分别置位
    io_pipeIn_bits_uop_exceptionVec_13、_21、_5（输入）或令 tlbAccessResult[1]=0，并驱动全清零正对照；沿前稳定。
  expected: fault 位 5/13/21 任一置位时 mmioBase=0 → isNC=isMMIO=isUncache=0，下一拍 nc/mmio 输出 0；TLB miss（bit1=0）同样阻断分类；正对照按分类公式置位。
  oracle: 独立分类模型与 fault 阻断规则（design/LoadUnitS2.md S2-CLASS，inferred）。
  completion: 每个阻断样本与正对照比较 io_pipeOut_bits_nc/mmio 与派生输出，确认 fault 阻断可区分。
- id: S-CLASS-REPLAY-DERIVE
  requirement: S2-CLASS
  status: active
  stimulus: io_pipeIn_valid=1，固定分类基态（NC、MMIO、非 uncache 各一组），沿前遍历 io_pipeIn_bits_uncacheReplay=0/1 × io_pipeIn_bits_ncReplay=0/1；在
    isNCReplay=1 分支下通过 io_sqForwardResp_bits_dataInvalid*、io_rar/rawNukeQueryReq_ready=0、io_staNukeQueryReq_* 匹配、io_sqForwardResp_bits_forwardInvalid
    分别构造 cause_0 原因子，记录下一拍 io_pipeOut_bits_uncacheReplay/ncReplay。
  expected: isNCReplay=uncacheReplay&ncReplay；isMMIOReplay=uncacheReplay&~ncReplay；cause_0=troubleMaker&(uncacheReplay?(isNCReplay&(sqDataInvalid|rarNack|rawNack|nuke|forwardInvalid)):isUncache)；重放标签对
    troubleMaker/查询/prefetchTrain.valid 的抑制经导出输出体现。
  oracle: design/LoadUnitS2.md S2-CLASS 与 S2-CAUSE-STORE 独立模型（inferred；ncReplay 编码语义待确认）。
  completion: 四组合与 cause_0 各原因子逐项比较，确认 isNCReplay/isMMIOReplay 仅经导出后果观察。
- id: S-AF-SOURCES
  requirement: S2-AF
  status: active
  stimulus: io_pipeIn_valid=1 且 io_pipeIn_bits_accessType_instrType[1]=0、io_pipeIn_bits_align=1（默认无 AF）时，沿前分别孤立置位各 AF 来源：io_pipeIn_bits_uop_exceptionVec_5=1；instrType[1]&isUncache（由
    pbmt/分类构造）；~align&isMMIO；io_mshrForwardResp_valid&io_mshrForwardResp_bits_denied；io_tldForwardResp_valid&io_tldForwardResp_bits_denied；io_uncacheBypassResp_valid&io_uncacheBypassResp_bits_nderr；再加全零对照与两来源并置。
  expected: 下一拍 io_pipeOut_bits_uop_exceptionVec_5 等于各来源或集；任一来源单独成立即置位，全零不置位；下游 io_pipeOut_valid、io_dcacheKill、io_pipeOut_bits_shouldWriteback
    按 exception 参与模型反映差异。
  oracle: design/LoadUnitS2.md S2-AF 或项独立模型（inferred；valid 门控与 ~denied 条件明确）。
  completion: 每个来源至少一个独立置位样本与全零对照完成比较，差异可归因到对应来源；记录 run/nodeid。
- id: S-AF-PMP-LD
  requirement: S2-AF
  status: active
  stimulus: io_pipeIn_valid=1，沿前遍历 io_pmp_ld=1/0 × io_pipeIn_bits_tlbAccessResult[1]=1/0，固定 io_pmp_instr=0 且 io_pipeIn_bits_uop_fuOpType
    非 HLVX 编码（低两位之外不取 [6:5]=11）；同时置 io_pipeIn_bits_align=1、instrType[1]=0、无其他 AF 来源。
  expected: pmpUnaccessable=pmp_ld&tlbAccessResult[1]（两版本公式共同部分）→ 下一拍 io_pipeOut_bits_uop_exceptionVec_5=输入例外5|pmpUnaccessable；tlb
    hit=0 或 pmp_ld=0 时该项不置位。
  oracle: design/LoadUnitS2.md S2-AF 与 RTL/Scala 共同项 pmp_ld&hit 的独立模型（inferred；HLVX 项另见 S-AF-PMP-HLVX）。
  completion: 四种 pmp_ld×tlb hit 组合逐项比较 exceptionVec_5，确认 tlb hit 门控。
- id: S-AF-PMP-HLVX
  requirement: S2-AF
  status: deferred
  stimulus: io_pipeIn_valid=1，io_pmp_instr=1、io_pmp_ld=0、io_pipeIn_bits_tlbAccessResult[1]=1，且 io_pipeIn_bits_uop_fuOpType[6:5]=2'b11、[0]=0（HLVX
    候选编码），记录 io_pipeIn_bits_uop_fuOpType 与下一拍 io_pipeOut_bits_uop_exceptionVec_5。
  expected: 摘要 §4 pmpUnaccessable=pmp_ld&tlbAccessResult[1] 预测该项为 0；RTL/Scala 含 pmp_instr&(&fuOpType[6:5])&~fuOpType[0] 预测该项为
    1；当前无唯一期望。
  oracle: design__load-s2.md §4 与 LoadUnitS2.sv/NewLoadUnit.scala 两侧证据（open 冲突）。
  completion: 取得 design owner 对 HLVX 项是否属独立需求的裁定后补成对检查；此前保持 gap 不判 PASS。
  reason: pmpUnaccessable 的 HLVX 项摘要省略而 RTL/Scala 包含，独立 owner 规格缺失；next_action：design owner 书面对 HLVX 项裁定后再定 expected。
- id: S-AM-TRUTH
  requirement: S2-AM
  status: active
  stimulus: io_pipeIn_valid=1，沿前构造 align=0/1 × instrType[0]=0/1 × isNC=0/1（由 tlb hit、pbmt=01、无 fault 等分类输入组合）× pmpUnaccessable=0/1（由
    io_pmp_ld 与 tlb hit 构造），其余异常来源置零；逐行记录六个导出字段输入快照。
  expected: 下一拍 io_pipeOut_bits_uop_exceptionVec_4 = ~align & instrType[0] & isNC & ~pmpUnaccessable；任一因子为 0 时不置 AM；与 exceptionVec_5
    等其他异常位独立无串扰。
  oracle: design/LoadUnitS2.md S2-AM 独立布尔模型（inferred；instrType[0]=scalar 与 align 编码待确认）。
  completion: 覆盖真值表关键行与每个阻断项为 0 的对照，逐样本比较 exceptionVec_4 及派生 valid/dcacheKill/shouldWriteback。
- id: S-HWE-SOURCES
  requirement: S2-HWE
  status: active
  stimulus: io_pipeIn_valid=1，沿前分别孤立驱动：io_pipeIn_bits_uop_exceptionVec_19=1；io_mshrForwardResp_valid=1 & io_mshrForwardResp_bits_corrupt=1
    & io_mshrForwardResp_bits_denied=0；io_tldForwardResp_valid=1 & io_tldForwardResp_bits_corrupt=1 & io_tldForwardResp_bits_denied=0；io_uncacheBypassResp_valid=1
    & io_uncacheBypassResp_bits_derr=1；另加 denied&corrupt 同真、valid=0 带 corrupt、全零对照。
  expected: 下一拍 io_pipeOut_bits_uop_exceptionVec_19 = exc19输入|mshrCorrupt|tldCorrupt|hweBypassCorrupt，其中 mshr/tld Corrupt=valid&corrupt&~denied，bypass=valid&derr；denied&corrupt
    不置位；valid=0 的 corrupt 不影响；与 AF/AM 位互不串扰。
  oracle: design/LoadUnitS2.md S2-HWE 独立或项/门控模型（inferred；denied/corrupt 合法组合待确认）。
  completion: 每个来源孤立样本和 ~denied/valid 门控对照完成比较，确认输出差异可归因。
- id: S-CAUSE-TROUBLEMAKER
  requirement: S2-CAUSE-GATING
  status: active
  stimulus: io_pipeIn_valid=1、io_pipeIn_bits_uop_trigger=0（trigger 冲突另见 S-CAUSE-TRIGGER-CONFLICT）；沿前分别置位 io_pipeIn_bits_uop_exceptionVec_{3,6,7,13,15,21,23}
    或重算 af/am/hwe、io_pipeIn_bits_uncacheReplay&~io_pipeIn_bits_ncReplay（isMMIOReplay）、io_pipeIn_bits_accessType_instrType[2]=1，并分别驱动
    cause_0..11 各来源；记录同拍输入。
  expected: troubleMaker=~instrType[2]&~(exception|isMMIOReplay)，exception 为导出异常位或集（trigger 是否在内保持 open）；除 specialModeReplay
    的 cause_3 项外各 cause 与 troubleMaker 相与；causeOrR=|{cause_0..6,8..11}；next cycle 输出 troubleMaker/causeOrR/cause_* 与派生 shouldWakeup/shouldWriteback/查询
    valid。
  oracle: design/LoadUnitS2.md S2-CAUSE-GATING 独立门控/或集模型（inferred；exception 位集与 trigger 归属 open）。
  completion: 每个门控条件单独置 0 均按模型改变相关 cause 与派生输出；causeOrR 逐 cause 隔离核对，确认无串扰。
- id: S-CAUSE-TRIGGER-CONFLICT
  requirement: S2-CAUSE-GATING
  status: deferred
  stimulus: io_pipeIn_valid=1、非预取、非 MMIO replay、exception 导出位全 0，仅 io_pipeIn_bits_uop_trigger!=0；同拍记录 io_prefetchTrain_valid、io_dcacheKill
    与下一拍 io_pipeOut_bits_troubleMaker/cause_*/shouldWriteback。
  expected: 摘要 §5 gen 含 trigger==1、§9 dcacheKill 含 trigger==1 且 prefetchTrain.valid=~gen.orR；RTL/Scala exception 不含 trigger，dcacheKill
    无 trigger 显式项，prefetchTrain.valid=~exception；两版本对 troubleMaker/dcacheKill/prefetchTrain.valid/shouldWriteback 预测不同。
  oracle: design__load-s2.md §5/§9 与 LoadUnitS2.sv/NewLoadUnit.scala 两侧证据（open 冲突）。
  completion: 取得 owner 对 trigger 是否属 exception/gen 及 dcacheKill/prefetchTrain 口径的裁定后补检查；此前不判 PASS。
  reason: trigger 是否属于 exception 及对 gen/dcacheKill/prefetchTrain.valid 的作用在摘要与 RTL/Scala 冲突；next_action：design owner 书面裁定后更新期望。
- id: S-CAUSE-SPECIAL-CAUSE3
  requirement: S2-CAUSE-GATING
  status: active
  stimulus: io_pipeIn_valid=1，沿前遍历 troubleMaker 来源使 TM=0/1（单独使 instrType[2]=1、exception 任一置位或 isMMIOReplay=1）× io_pipeIn_bits_tlbAccessResult[2]=1/0
    × io_pipeIn_bits_specialModeReplay=1/0 全组合；其余 cause 源固定为零。
  expected: 下一拍 io_pipeOut_bits_cause_3=(troubleMaker&tlbAccessResult[2])|specialModeReplay；specialModeReplay 不受 troubleMaker
    门控；tlbAccessResult[2] 项在 TM=0 时为 0；同时核对 io_pipeOut_bits_specialModeReplay 透传、shouldWakeup/shouldWriteback 与组合 io_dcacheKill。
  oracle: design/LoadUnitS2.md S2-CAUSE-GATING 独立公式（inferred；specialModeReplay 别名语义 open）。
  completion: 覆盖 TM=0/1 下两来源全部组合，确认特殊路径唯一直通且与其他 cause 门控不串扰。
- id: S-CAUSE-STORE-PATHS
  requirement: S2-CAUSE-STORE
  status: active
  stimulus: io_pipeIn_valid=1，沿前分别构造并阻断四条 store/forward cause 来源：io_sqForwardResp_valid & io_sqForwardResp_bits_forwardInvalid（cause_1）；io_pipeIn_bits_uop_storeSetHit
    & io_sqForwardResp_valid & io_sqForwardResp_bits_addrInvalid_valid（cause_2）；sqDataInvalid（cause_4）；以及 cause_0 非重放分支 isUncache（uncacheReplay=0）；每组含
    troubleMaker=1/0、来源置 0 对照，并设可区分的 addrInvalid/dataInvalid sqIdx 字段。
  expected: 下一拍 cause_1=troubleMaker&sqForwardResp.valid&forwardInvalid；cause_2=troubleMaker&storeSetHit&sqForwardResp.valid&addrInvalid.valid；cause_4=troubleMaker&sqDataInvalid；cause_0=troubleMaker&(uncacheReplay?(isNCReplay&(sqDataInvalid|rarNack|rawNack|nuke|forwardInvalid)):isUncache)；dataInvalidSqIdx_*/addrInvalidSqIdx_*
    透传输入。
  oracle: design/LoadUnitS2.md S2-CAUSE-STORE 独立公式（inferred；forwardInvalid/addrInvalid 合法语义待确认）。
  completion: 每条 cause 至少一个独立正样本与一个去除唯一条件/门控阻断对照完成比较，idx 字段逐项核对。
- id: S-CAUSE-STORE-UNCACHE0
  requirement: S2-CAUSE-STORE
  status: active
  stimulus: io_pipeIn_valid=1，沿前在 uncacheReplay/ncReplay 组合下构造 cause_0：uncacheReplay=0 × isUncache=0/1；uncacheReplay=1 × ncReplay=0
    × isNCReplay=0；uncacheReplay=1 × ncReplay=1 且分别单独置 sqDataInvalid、rarNack（ready=0 且 queryValid=1）、rawNack、nuke（staNukeQueryReq
    匹配）、forwardInvalid；记录同拍输入与 troubleMaker 门控。
  expected: 下一拍 cause_0 仅在 troubleMaker=1 且：(uncacheReplay=0 时 isUncache=1) 或 (uncacheReplay=1&ncReplay=1 时上述任一原因子=1) 时置位；uncacheReplay=1&ncReplay=0
    即使 isUncache 也为 0；各原因子单独可区分。
  oracle: design/LoadUnitS2.md S2-CAUSE-STORE/S2-CLASS 独立公式（inferred）。
  completion: 两分支及每个原因子单变量对照完成 cause_0/causeOrR/shouldWakeup 比较。
- id: S-CAUSE-MEM-NEEDDC
  requirement: S2-CAUSE-MEM
  status: active
  stimulus: io_pipeIn_valid=1，沿前由五路 forward 输入构造 needDCacheAccess=1（fullForward=0 且 isUncache=uncacheReplay=0）与 needDCacheAccess=0（全覆盖或
    isUncache/uncacheReplay=1）两组；分别孤立置 io_dcacheMSHRNack=1、io_dcacheResp_bits_miss=1、io_dcacheBankConflict=1、及 io_pipeIn_bits_unalignHead=1
    & io_pipeIn_bits_shouldFastReplay=1，并加 troubleMaker=0 对照。
  expected: 下一拍 cause_5=troubleMaker&needDCacheAccess&dcacheMSHRNack；cause_6=troubleMaker&needDCacheAccess&dcacheResp.bits.miss；cause_8=troubleMaker&((needDCacheAccess&dcacheBankConflict)|(unalignHead&pipeIn.shouldFastReplay))；needDCacheAccess=0
    时 5/6=0；同时核对 shouldFastReplay、io_rrBankConflictFastReplayCandidate 与 perf_1/3 事件定义（perf_3 观察已知缺陷）。
  oracle: design/LoadUnitS2.md S2-CAUSE-MEM/S2-FWD 独立模型（inferred；DCache 响应合法组合 open）。
  completion: 每个 cause 独立正样本与 needDCacheAccess=0/TM=0 阻断对照完成比较；记录 perf_3 观察与 LSU-HWPF-MISS-001 关系，不把缺陷当通过。
- id: S-CAUSE-NUKE-MATCH
  requirement: S2-CAUSE-NUKE
  status: active
  stimulus: io_pipeIn_valid=1，沿前驱动 io_staNukeQueryReq_0/1_* 的 valid、bits_paddr、bits_mask、bits_matchType（==2 时按 [47:6] 64B
    比较，否则 [47:4] 16B）、bits_robIdx_*；使 io_pipeIn_bits_robIdx/paddr/mask 与查询在匹配/不匹配 paddr（含仅低位不同）、mask 重叠/不重叠、robIdx 老于/新于查询、tlbAccessResult[2]=0/1、io_pipeIn_bits_cause_11=0/1
    下逐维对照。
  expected: nuke=((nukeMatch0|nukeMatch1)&~tlbAccessResult[2])|pipeIn.cause_11，其中 nukeMatchI 含 valid、paddr 粒度、robIdx 年龄关系与
    mask 重叠共同成立；下一拍 cause_11=troubleMaker&nuke；tlb miss 下 staNuke 匹配被门控但 io_pipeIn_bits_cause_11 标签仍生效。
  oracle: design/LoadUnitS2.md S2-CAUSE-NUKE 独立模型（inferred；matchType/ring 编码待确认）。
  completion: 每个匹配维度单变量对照确认必要性/充分性，保留 tlb miss+cause_11 组合；比较 cause_11/causeOrR/shouldFastReplay。
- id: S-CAUSE-NUKE-AGE
  requirement: S2-CAUSE-NUKE
  status: active
  stimulus: io_pipeIn_valid=1，固定 paddr 相同、mask 重叠、staNukeQueryReq_0_valid=1、tlbAccessResult[2]=0，沿前遍历 robIdx ring 边界：pipeIn.robIdx
    与 req.robIdx 同 flag/value 且 isFormer 组合（~inFormer & req.isFormer 与相反）、flag 不同、value 相邻/回绕边界（7→0、0→7）、req.mask=16'b0/单比特；记录输入快照。
  expected: 按独立年龄关系 (flag^reqFlag^(value>reqValue)) 或 (同 flag/value 且 ~pipeIn.isFormer & req.isFormer) 判定老于查询；mask 重叠=((req.mask
    & pipeIn.mask)!=0) 才可匹配；满足所有关系使 nuke 置位，否则不置位。
  oracle: 独立 ring 年龄布尔模型（inferred；ring 编码合同 open）。
  completion: 每个边界方向至少一个正/负样本比较 cause_11 与同拍匹配判定；直接数值比较的错误算法在回绕边界产生不同观察。
- id: S-CAUSE-NACK-9-10
  requirement: S2-CAUSE-NUKE
  status: active
  stimulus: io_pipeIn_valid=1 且 queryValid 可成立（isMMIOReplay=0、instrType[2]=0、pipeIn.cause_11=0）条件下，沿前遍历 io_rarNukeQueryReq_ready=1/0
    × io_rawNukeQueryReq_ready=1/0 × troubleMaker=1/0 组合，并加 queryValid=0 对照；记录同拍 io_rar/rawNukeQueryReq_valid。
  expected: rarNack=queryValid&~rarNukeQueryReq_ready，rawNack=queryValid&~rawNukeQueryReq_ready；下一拍 cause_9=troubleMaker&rarNack、cause_10=troubleMaker&rawNack；queryValid=0
    时 ready 不影响 cause；causeOrR 纳入对应 cause。
  oracle: design/LoadUnitS2.md S2-CAUSE-NUKE/S2-QUERY 独立公式（inferred；LQ ready 时序待确认）。
  completion: 全部 ready/valid×TM 组合逐项比较 cause_9/cause_10/causeOrR，确认两路 nack 独立可区分。
- id: S-FAST-ELIG
  requirement: S2-FAST
  status: active
  stimulus: io_pipeIn_valid=1，沿前逐一翻转 fastReplayEligible 因子：io_pipeIn_bits_entrance[2]、io_pipeIn_bits_unalignHead|entrance[0]、io_pipeIn_bits_tlbAccessResult[2]、io_pipeIn_bits_specialModeReplay；分别驱动
    nukeFirst 两来源（io_pipeIn_bits_uop_storeSetHit & io_staNukeQueryReq_0/1_bits_sqIdx==io_pipeIn_bits_uop_waitSqIdx 且 valid；io_pipeIn_bits_fastReplayNukeFirst）；遍历
    io_stdDataWrite_current_0/1 与 previous_0/1 的 valid 及 idx 与 io_sqForwardResp_bits_dataInvalid* 匹配/不匹配；记录输入快照。
  expected: fastReplayEligible=~entrance[2]&~(unalignHead|entrance[0])&~tlbAccessResult[2]&~specialModeReplay；nukeFirst=storeSetHit&((staReq0.sqIdx==waitSqIdx&staReq0.valid)|(staReq1...))|pipeIn.fastReplayNukeFirst；stdDataWriteMatch=四槽任一
    valid 且 idx==dataInvalidSqIdx；仅改变单一前提应改变资格/匹配并反映在下一拍 shouldFastReplay/causeOrR/shouldWakeup。
  oracle: design/LoadUnitS2.md S2-FAST 独立公式（inferred；entrance/stdDataWrite 窗口合法域待确认）。
  completion: 每个资格与匹配因子都有单变量翻转对照完成比较，确认无遗漏因子；记录 run/nodeid。
- id: S-FAST-PATHS
  requirement: S2-FAST
  status: active
  stimulus: io_pipeIn_valid=1，沿前分别构造四条 shouldFastReplay 路径：cause_5 且 cause_0..4 全 0；cause_8（fastReplayBankConflict 条件 cause_0..6=0）；cause_11
    除 cause_2 外全 0 且 nukeFirst 抵消 cause_2；cause_4 且 cause_0..3 全 0 且 stdDataWriteMatch；每条路径加去除唯一条件对照，并加 exception 任一置位阻断、额外
    cause 阻断与 io_pipeIn_bits_shouldFastReplay=1（pipeIn 标签优先）样本。
  expected: shouldFastReplay输出=pipeIn.shouldFastReplay | (fastReplayEligible & ((cause_5且0..4全0)|(cause_8且0..6全0)|(cause_11且除cause_2外0且cause_2被nukeFirst抵消)|(cause_4且0..3全0且stdDataWriteMatch))
    & ~exception)；pipeIn 标签直接保留；~exception 总阻断。
  oracle: design/LoadUnitS2.md S2-FAST 独立路径公式（inferred；路径优先级/抵消规则待确认）。
  completion: 每条路径至少一个独立正样本和去除唯一条件对照完成比较，确认路径不互相冒充。
- id: S-RRBANK-CANDIDATE
  requirement: S2-RRBANK
  status: active
  stimulus: io_pipeIn_valid=0/1 下，沿前逐一改变 kill（由 redirect/robIdx 构造）、fastReplayEligible（entrance/tlbAccessResult[2]/specialModeReplay/unalignHead）、fastReplayBankConflict（cause_8
    且 cause_0..6=0）、io_dcacheRRBankConflict、io_rrBankConflictFastReplayGrant=1/0；同拍组合采样 io_rrBankConflictFastReplayCandidate，下一拍读取
    io_pipeOut_bits_rrBankConflictFastReplay/Grant。
  expected: rrBankConflictFastReplay=~kill&fastReplayEligible&fastReplayBankConflict&dcacheRRBankConflict；candidate=pipeIn_valid&rrBankConflictFastReplay（输入稳定后沿前组合采样）；下一拍寄存字段
    rrBankConflictFastReplay 与 rrBankConflictFastReplayGrant 各对应上一拍判定/输入；grant-without-candidate 协议关系未确认只记录不擅判。
  oracle: design/LoadUnitS2.md S2-RRBANK 独立组合/寄存模型（inferred；grant 协议 open）。
  completion: 覆盖 candidate=1/0 各前提对比及 grant=1/0 寄存样本；记录 grant-without-candidate 为未确认观察，不判 PASS。
- id: S-QUERY-REQ
  requirement: S2-QUERY
  status: active
  stimulus: io_pipeIn_valid=1，沿前分别改变 queryValid 四个门控：isMMIOReplay（uncacheReplay&~ncReplay）、io_pipeIn_bits_accessType_instrType[2]、io_pipeIn_bits_cause_11、pipeIn_valid；分别改变
    dataValid 三来源：fullForward（五路 forward 输入）、isNCReplay（uncacheReplay&ncReplay）、needDCacheAccess&~io_dcacheResp_bits_miss&~io_dcacheBankConflict；并为
    io_pipeIn_bits_{uop_robIdx_*,paddr,uop_lqIdx_*,uop_sqIdx_*,mask,uop_isRVC,ftqPtr_*,ftqOffset} 赋可区分值；RAR/RAW ready 固定。
  expected: 同拍组合输出 io_rarNukeQueryReq_valid=io_rawNukeQueryReq_valid=~isMMIOReplay&~instrType[2]&~pipeIn.cause_11&pipeIn_valid；io_rar/rawNukeQueryReq_bits_dataValid=fullForward|isNCReplay|(needDCacheAccess&~miss&~bankConflict)；bits
    的 robIdx/paddr/lqIdx/sqIdx/mask/isRVC/ftqPtr/ftqOffset 及 rar nc=isNCReplay 逐字段等于同拍输入/派生值。
  oracle: design/LoadUnitS2.md S2-QUERY 独立组合模型（inferred；LQ 接口合法域与缺失 pc/perfDebugInfo 见 OBS 表）。
  completion: 逐字段核对两路查询并覆盖 queryValid 四门控与 dataValid 三来源；缺失 pc/perfDebugInfo 明确未观察，不冒充已检查。
- id: S-QUERY-NACK
  requirement: S2-QUERY
  status: active
  stimulus: io_pipeIn_valid=1 且 queryValid 可通过输入成立/不成立，沿前遍历 queryValid=1/0 × io_rarNukeQueryReq_ready=1/0 × io_rawNukeQueryReq_ready=1/0（含仅一路
    ready=0）× troubleMaker=1/0；同拍记录 io_rar/rawNukeQueryReq_valid 与 ready，下一拍读取 io_pipeOut_bits_cause_9/cause_10/causeOrR。
  expected: rarNack=io_rarNukeQueryReq_valid&~io_rarNukeQueryReq_ready，rawNack=io_rawNukeQueryReq_valid&~io_rawNukeQueryReq_ready；仅分别进入
    cause_9/cause_10 且受 troubleMaker 门控；queryValid=0 时 ready 不影响任何输出。
  oracle: design/LoadUnitS2.md S2-QUERY/S2-CAUSE-NUKE 独立 nack 公式（inferred）。
  completion: 全部 queryValid×ready×TM 组合逐项比较两路 valid、同拍 nack 推断与下一拍 cause_9/10、causeOrR。
- id: S-STATUS-WAKE-COMMON
  requirement: S2-STATUS
  status: active
  stimulus: io_pipeIn_valid=1、io_pipeIn_bits_uop_trigger=0、io_pipeIn_bits_accessType_instrType[2]=0（与摘要冲突样本另见 S-STATUS-WAKE-CONFLICT）；沿前分别改变
    shouldWakeup 因子：causeOrR（逐 cause 源）、io_pipeIn_bits_shouldFastReplay、isUncache（分类输入）、exception 各导出位或重算异常、matchInvalid_raw（sq/sbuffer/uncache
    forward valid&matchInvalid）；记录同拍输入与下一拍 io_pipeOut_bits_shouldWakeup/shouldWriteback/causeOrR/troubleMaker。
  expected: 共同可判定部分按 RTL/Scala 公式：shouldWakeup=~(causeOrR|pipeIn.shouldFastReplay)&~isUncache&~exception&~instrType[2]；shouldWriteback=shouldWakeup|exception|matchInvalid_raw（matchInvalid
    输出按 C-STATUS-FIELDS 门控）；每个因子单独置 0 必须使 shouldWakeup 按模型变化。
  oracle: design/LoadUnitS2.md S2-STATUS 公式与本场景共同条件（inferred；摘要差异项保持 open 不在本场景判）。
  completion: 每个共同因子孤立对照与综合样本逐拍比较，确认无串扰；摘要差异样本另由 deferred 场景承接。
- id: S-STATUS-WAKE-CONFLICT
  requirement: S2-STATUS
  status: deferred
  stimulus: io_pipeIn_valid=1，驱动 io_pipeIn_bits_uop_trigger!=0 且无其他异常，或 io_pipeIn_bits_accessType_instrType[2]=1 且 io_pipeIn_bits_accessType_pftType[1]=0/1
    的预取标志样本；记录 io_pipeOut_bits_shouldWakeup/shouldWriteback/causeOrR/exception 与同拍输入。
  expected: 摘要 §7 shouldWakeup 含 ~isSwPrefetch 且 shouldWriteback 含 trigger==1 项；RTL/Scala 为 ~instrType[2] 与 shouldWakeup|exception|matchInvalid（exception
    不含 trigger）；两版本对这些样本预测不同。
  oracle: design__load-s2.md §7 与 LoadUnitS2.sv/NewLoadUnit.scala 两侧证据（open 冲突）。
  completion: 取得 owner 对 shouldWakeup/shouldWriteback 摘要差异的书面裁定后补成对检查；此前不判 PASS。
  reason: shouldWakeup 的 ~isSwPrefetch vs ~instrType[2] 与 shouldWriteback 的 trigger 项冲突未裁定；next_action：design owner 裁定后更新
    expected。
- id: S-STATUS-FIELDS
  requirement: S2-STATUS
  status: active
  stimulus: io_pipeIn_valid=1，沿前分别与组合驱动 io_sqForwardResp_valid&io_sqForwardResp_bits_matchInvalid、io_sbufferForwardResp_valid&io_sbufferForwardResp_bits_matchInvalid、io_uncacheForwardResp_valid&io_uncacheForwardResp_bits_matchInvalid，并遍历
    troubleMaker=1/0（由异常/instrType[2]/isMMIOReplay 构造）；同时为 io_dcacheResp_bits_mshr_id、io_dcacheResp_bits_handled、dataInvalidSqIdx_*/addrInvalidSqIdx_*/value、io_tlbHint_id、io_tlbHint_full、uncacheReplay/ncReplay/specialModeReplay
    赋可区分值。
  expected: 下一拍 io_pipeOut_bits_matchInvalid=(sqForwardResp.valid&sq.matchInvalid | sbufferForwardResp.valid&sb.matchInvalid
    | uncacheForwardResp.valid&uncache.matchInvalid)&troubleMaker；其余状态字段 mshrId/handledByMSHR/dataInvalidSqIdx_*/addrInvalidSqIdx_*/tlbId/tlbFull/uncacheReplay/ncReplay/specialModeReplay
    逐项等于上一拍输入。
  oracle: design/LoadUnitS2.md S2-STATUS/S2-PIPE-PAYLOAD 独立字段模型（inferred；matchInvalid 与 troubleMaker 组合位置待 owner 确认）。
  completion: 三路来源分别置位及 troubleMaker 阻断逐项比较，状态字段逐项透传核对；未导出 debugInfo 不冒充已检查。
- id: S-TRAIN-VALID-GATE
  requirement: S2-TRAIN
  status: active
  stimulus: io_pipeIn_valid=1 且 io_pipeIn_bits_uop_trigger=0（trigger 冲突见 S-CAUSE-TRIGGER-CONFLICT），沿前逐一翻转 prefetchTrain.valid
    门控：pipeIn_valid、io_pipeIn_bits_tlbAccessResult[1]、exception 导出位/重算异常、isUncache（分类输入）、io_pipeIn_bits_uncacheReplay、io_pipeIn_bits_entrance[5]/[6]
    组合、io_pipeIn_bits_accessType_instrType[1]；同拍组合采样 io_prefetchTrain_valid。
  expected: io_prefetchTrain_valid=pipeIn_valid&tlbAccessResult[1]&~exception&~isUncache&~uncacheReplay&(entrance[6]|entrance[5])&~instrType[1]，每个门控缺失均使
    valid=0；全条件满足时 valid=1。
  oracle: design/LoadUnitS2.md S2-TRAIN 独立门控模型（inferred；entrance firstIssue 编码与 exception 位集 open）。
  completion: 每个 valid 门控单变量对照完成同拍组合 valid 比较，确认无遗漏门控；未导出 pc/refillLatency 不计检查。
- id: S-TRAIN-BITS
  requirement: S2-TRAIN
  status: active
  stimulus: io_pipeIn_valid=1 且 prefetchTrain.valid 条件满足，沿前为 io_pipeIn_bits_uop_robIdx_{flag,value,isFormer}、vaddr、paddr、io_dcacheResp_bits_miss、io_dcacheResp_bits_meta_prefetch、io_pipeIn_bits_entrance[5]/[6]、io_pipeIn_bits_accessType_instrType[2]、io_pipeIn_bits_accessType_pftType[1]
    赋可区分值；输入稳定后在上升沿前采样组合输出。
  expected: io_prefetchTrain_bits_{robIdx_*,vaddr,paddr} 等于同拍 pipeIn 对应字段；miss=io_dcacheResp_bits_miss；metaSource=io_dcacheResp_bits_meta_prefetch；isFirstIssue=entrance[6]|entrance[5]；isHwPrefetch=instrType[2]&~pftType[1]；缺失
    pc/refillLatency 不出现在当前端口、不判为已观察。
  oracle: design/LoadUnitS2.md S2-TRAIN 独立字段模型（inferred；pc/refillLatency 见 S-OBS-GAP）。
  completion: 每个已导出 bits 字段有可区分样本并逐项比较，记录输入快照与采样相位；未导出字段明确未观察。
- id: S-MISC-UNALIGN-TAIL
  requirement: S2-MISC
  status: active
  stimulus: 沿前遍历 io_pipeIn_valid=0/1 × io_pipeIn_bits_entrance[0]=0/1 四组合，其余输入稳定；输入稳定后、上升沿前采样同拍组合输出 io_unalignTailValid，并记录输入快照。
  expected: io_unalignTailValid = io_pipeIn_valid & io_pipeIn_bits_entrance[0]（同拍组合传播）；valid=0 时恒 0，entrance[0]=0 时恒 0；不依赖
    clock 更新。
  oracle: design/LoadUnitS2.md S2-MISC 独立布尔模型（inferred；entrance[0]=unalignTail 编码待确认）。
  completion: 四组合逐项比较同拍组合输出，并确认与其他 entrance 位无串扰。
- id: S-MISC-DCACHEKILL
  requirement: S2-MISC
  status: active
  stimulus: io_pipeIn_valid=1（trigger=0）时，沿前分别孤立置位下列来源并构造全零对照：kill（由 io_redirect_valid/robIdx 匹配）、各导出 exception 位（3,6,7,13,15,19,21,23
    及重算 af=5/am=4/hwe=19）、isUncache（NC/MMIO 分类输入）、io_pipeIn_bits_uncacheReplay、io_pipeIn_bits_specialModeReplay；输入稳定后在上升沿前采样
    io_dcacheKill。
  expected: io_dcacheKill = kill|exception集|isUncache|uncacheReplay|specialModeReplay（exception 集按当前导出位；trigger 是否在内保持 open，另见
    S-CAUSE-TRIGGER-CONFLICT）；每个来源单独成立即使 dcacheKill=1，全零对照为 0。
  oracle: design/LoadUnitS2.md S2-MISC 独立或项模型（inferred；trigger 口径 open）。
  completion: 每个来源孤立置位及全零对照逐项比较同拍组合输出，确认无串扰；trigger 样本不擅判。
- id: S-PERF-PULSES
  requirement: S2-PERF
  status: active
  stimulus: 连续时钟拍中在 io_pipeIn_valid 驱动单拍/连续有效事件，并组合 io_redirect/robIdx kill、io_dcacheResp_bits_miss&needDCacheAccess（cause_6）、isHwPrefetch（io_pipeIn_bits_accessType_instrType[2]=1
    & io_pipeIn_bits_accessType_pftType[1]=0）；在序列前施加 reset 脉冲并记录；输入事件拍与中间拍保留时间戳，在事件拍后第 2 个上升沿采样 io_perf_0..3_value。
  expected: 按 2 拍延迟事件模型：perf_0=pipeIn_valid、perf_1=pipeIn_valid&~kill&cause_6、perf_2=pipeIn_valid&isHwPrefetch 在第 2 个上升沿输出
    1 脉冲（6 位零扩展）；其他拍 0；reset 不清零 perf 寄存器按实际观察记录，不当作规范初值；perf_3 另见 S-PERF-PERF3。
  oracle: design/LoadUnitS2.md S2-PERF 独立 2 级事件模型（inferred；事件定义归性能 owner）。
  completion: 覆盖 perf_0/1/2 事件与 reset 前后拍，核对事件与输出对齐及偏向边界；记录 run/nodeid 后才可判结果。
- id: S-PERF-PERF3
  requirement: S2-PERF
  status: deferred
  stimulus: 驱动 isHwPrefetch 与 cause_6 同拍候选序列（含 instrType[2]=1&pftType[1]=0 且 io_dcacheResp_bits_miss&needDCacheAccess，以及分别单因子的对照），在事件拍后第
    2 个上升沿采样 io_perf_3_value。
  expected: 已知 LSU-HWPF-MISS-001：isHwPrefetch 与 cause_6 的 troubleMaker 要求互斥使原 RTL perf_3 结构恒 0；独立规范期望是否应计数需性能 owner 裁定，当前观察到
    0 不能宣称 perf_3 正确。
  oracle: verification__README.md §4 登记的 LSU-HWPF-MISS-001 与 design/LoadUnitS2.md S2-PERF（已知缺陷记录，非独立规范期望）。
  completion: 性能 owner 决定修复或明确接受为观察项，并给出独立期望后补验证；此前不判 PASS。
  reason: perf_3 结构恒 0 为已登记缺陷 LSU-HWPF-MISS-001，独立性能期望未裁定；next_action：性能 owner 决定修复或接受观察项并给出期望。
- id: S-LEGAL-DOMAIN
  requirement: S2-LEGAL-DOMAIN
  status: deferred
  stimulus: 静态盘点：列出构造场景所需 producer 编码与合法前态：io_pipeIn_bits_entrance[7:0] 各位义、pbmt[1:0]、tlbAccessResult[2:0]（[0] 未知）、fuOpType
    HLVX 编码、matchType[1:0]、robIdx ring flag/value/isFormer/level、stdDataWrite current/previous 窗口时序、mask[15:0] 字节布局、uncacheReplay/ncReplay、instrType/pftType/pftCoh、exceptionVec
    位编号与 uop 字段范围；逐项记录当前仅有 RTL/Scala 用法推断。
  expected: 无独立 producer 合同；所有编码合法性、互斥与生产可达性只能标 inferred/open，不能作为 normal 功能反例或 confirmed 输入。
  oracle: 缺失上游 LSQ/TLB/PMP/DCache/StoreUnit producer 合同；当前仅有 RTL/Scala 用法与 design__load-s2.md 摘要。
  completion: 向 NewLoadUnit/LSQ/TLB/PMP/DCache/StoreUnit 接口 owner 获取编码与合法域合同后复核并升级；此前保持 deferred/gap。
  reason: producer 编码与合法前态合同缺失（document_mode=derive, documents={}）；next_action：请求各接口 owner 书面合同并核对每个场景 stimulus 前提；影响所有合法激励前提仍为
    inferred。
- id: S-OBS-GAP
  requirement: S2-OBS-GAP
  status: deferred
  stimulus: 静态核对：对照 LoadUnitS2/LoadUnitS2.sv 端口表（46-378）与 LoadUnitS2/NewLoadUnit.scala 消费者字段，记录缺失 io.kill、io.specialMode、io.pipeIn/pipeOut.ready、io.dcacheResp.ready、io.debugInfo.*、prefetchTrain.bits.pc/refillLatency、rar/raw
    nukeQueryReq pc/perfDebugInfo、pipeOut uop 未导出字段（pc/perfDebugInfo/tracertlInfo 等）及 exceptionVec 部分位。
  expected: 缺失端口/字段在当前 RTL 无合法硬件观察路径；消费者需要不能因端口缺失而缩小，需 design owner 确认裁剪或补齐导出及承接。
  oracle: ut_project/results/input_inventory.json 与端口表静态清单；无独立消费者合同。
  completion: 取得 design owner 对缺失字段裁剪/导出与上层承接的书面确认后更新观察矩阵；此前保持 deferred/gap，不冒充已检查。
  reason: 观察缺口清单（OBS-KILL/OBS-SPECIALMODE/OBS-PIPE-READY/OBS-DCACHE-READY/OBS-DEBUGINFO/OBS-PIPEOUT-UOP/OBS-PIPEIN-EXTRA/OBS-PREFETCH-PC/OBS-QUERY-EXTRA/OBS-EXCVEC-PARTIAL）无独立关闭依据；next_action：向
    design owner 确认裁剪或导出并给消费者合同。
- id: S-VERSION-PARAM
  requirement: S2-VERSION-PARAM
  status: deferred
  stimulus: 静态核对：计算 LoadUnitS2/LoadUnitS2.sv 与 NewLoadUnit.scala 的 SHA-256，对照 input_inventory.json；摘录 design__README.md、verification__README.md
    声明的基线 commit 与 Scala 的 ExeUnitParams/Parameters 定义，记录具体参数配置未声明。
  expected: 当前哈希与输入盘点一致（sv=0f2dc36d...319c66, scala=02e66167...e1bf05）；三份 README 声明基线 public-e716c7658/public-9b0eeb0a5/public-a0c2a26cb
    冲突，权威 commit 与 ExeUnitParams/Parameters 配置缺失；不能写 confirmed。
  oracle: 工作区文件哈希与 input_inventory.json 静态身份；版本归属无权威单一声明。
  completion: 向用户/设计 owner 确认本次 RTL 权威 commit、ExeUnitParams/Parameters 配置与独立规格版本后评估升级；此前保持 open/deferred。
  reason: README 基线不一致且 ExeUnitParams/Parameters 配置未声明；next_action：用户/design owner 确认权威 commit 与参数配置；影响版本身份只能按文件哈希固定。
- id: S-OOD-BACKPRESSURE
  requirement: S2-PIPE-VALID
  status: out-of-domain
  stimulus: 静态/接口边界：当前 LoadUnitS2 生成端口无 io.pipeIn.ready、io.pipeOut.ready 或 io.dcacheResp.ready；记录 Scala 侧存在而 RTL 缺失的 ready
    字段，不构造本层背压握手。
  expected: 本层不存在握手/背压结果域，输入每拍推进、输出固定 1 拍寄存；背压暂停/多拍保持不能在本层接口验证，不因端口缺失缩小上层消费者需求。
  oracle: 端口表与实际接口形状；无背压合同。
  completion: 若 owner 确认需要背压，应补端口/消费者合同并由上层承接验证；本层保持 out-of-domain 不作为通过依据。
  reason: 生成 RTL 无 ready 端口且本层合同为每拍推进，背压/握手保持不适用于本层；承接方：NewLoadUnit/接口 owner，影响背压暂停与多拍保持未验证。
- id: S-OOD-UPPER-INTEGRATION
  requirement: S2-OBS-GAP
  status: out-of-domain
  stimulus: 静态/层次边界：NewLoadUnit 父块跨级组合、真实子模块集成、跨族联合时序及整核可达性；本层只驱动 LoadUnitS2 端口代理，不构造父块或整核行为。
  expected: 本层验证仅覆盖 LoadUnitS2 叶级导出端口行为；父块/整核集成与跨层消费者行为不由本层证明。
  oracle: design/LoadUnitS2.md §3 责任边界；上层 NewLoadUnit/工程承接。
  completion: 由上层 NewLoadUnit/整核验证承接并独立绑定证据；本层不据此声称已通过。
  reason: NewLoadUnit 父块与整核可达性属于上层范围而非 LoadUnitS2 叶级；承接方：上层集成验证，影响本层结论不外推到整机。
- id: S-OOD-EXTERNAL-SUBSYS
  requirement: S2-LEGAL-DOMAIN
  status: out-of-domain
  stimulus: 静态边界：LSQ/SQ、Sbuffer、Uncache、DCache、StoreUnit、TLB、PMP 及前端/预取器内部行为；本层仅把这些模块的输出作为协议激励/响应代理送入 LoadUnitS2。
  expected: 代理行为不构成外部子系统已验证的证据；LoadUnitS2 只对其输入端口上的响应组合结果负责。
  oracle: design/LoadUnitS2.md §3 外部代理边界；各子系统各自合同（当前缺失）。
  completion: 由各外部子系统/上层合同另行验证并绑定证据；本层保持 out-of-domain。
  reason: 外部子系统内部行为与真实生产可达性不属于本 DUT 责任；承接方：各子系统 owner/上层工程，影响代理响应不等同整机外部行为正确。
```
