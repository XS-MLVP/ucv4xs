
# Uncache 静态候选审查

## 范围与来源核对

本阶段按 guide_doc/ut_static_review.md 与 guide_doc/ut_waveform.md 复核静态候选，并读取当前签名全量的原生波形。当前签名全量为 results/20261225T125350Z-655dcd93（full_selection=true，构建 DUTUncache build_id 3f6bd6e008f86fde8fa62acadeae3093b81d9624e16e33a5ce28af7adc38e1；72 PASS / 4 FAIL）。4 个 FAIL 节点保持为 tests/test_scenarios.py::test_s_flush_tag_mismatch、tests/test_scenarios.py::test_s_forward_tag_mismatch、tests/test_scenarios.py::test_s_forward_s1kill、tests/test_scenarios.py::test_s_wfi_pending，与既有 BUG-001-CASE-001/002、BUG-002-CASE-001、BUG-003-CASE-001 对应；既有 CASE 报告保留原始运行绑定，不覆盖原件。本轮动态复核只读当前签名全量的原生波形（WaveInfo），未新增仿真运行，也未改变 RTL 指纹或既有 FAIL 断言。

UTProject(action="inspect") 返回的 RTL 路径与指纹为：

- Uncache/Uncache.scala（643 行，SHA-256 37d3b5ae663b88d37cd19dc04865ad186e136c3a905ed7e32a7d55eab726781b）
- Uncache/Uncache.sv（4512 行，SHA-256 b8a32965227a6b7a39eef5d3433caa324fb6db91b506c00aa6703a6ef9017550）
- Uncache/skidBufferConnect_1.sv（150 行，SHA-256 2599c694c311ee39094157c906f879a86f7045bf999e9d9a5be755cd2d81aed3）

已逐项核对控制、状态、位宽、时序与复位行为，并与 design spec 中 G-BUFFER/G-ISSUE/G-RESP/G-FLUSH/G-FORWARD/G-WFI/G-ERROR/G-RESET 及观察缺口（OBS-*）对照。以下候选记录静态假设、动态复核证据与处置；由于 input_inventory.json 的 documents 为空，全部 requirement 仍为 inferred/open，没有任何 confirmed requirement，故本轮不将任何候选升级为 rtl，既有 FAIL 与动态观察保留原始判定。

## 逐源分析

### Uncache/Uncache.scala

- 缓冲与状态：16 项 entries 与 states（valid/inflight/waitSame/waitReturn）实现分配、合并、发出、D 响应与 LSQ 返回。合并条件 canMergePrimary（L296-L304）检查 vaddr 块、cmd、双方 nc、memBackTypeMM、mask 并集连续对齐及非同拍 D/非 waitReturn；canMergeSecondary（L306-L309）检查非 inflight 且非本拍被发出条目。合并更新 doMerge/update（L35-L41、L88-L98）按新 mask 覆盖字节并重对齐最低置位。逻辑与 spec Q-REQ-MERGE 候选描述一致，但存在下列时序/复位候选。
- 排空：do_uarch_drain（L247-L254）仅在触发条件当拍寄存为 1，otherwise 分支无条件写 0，未形成保持到 empty 的状态；当前全量 test_s_flush_tag_mismatch 波形已观察到单拍 tag mismatch 后 do_uarch_drain 在 states_0_valid=1/empty=0 时回落（S-DRAIN-1）。
- 发出与在途：q0_canSent（L405-L408）按优先级选择 can2Bus 条目，mem_acquire.valid 受 !wfiReq 门控（L436；生成 RTL L1190-L1196）；A fire 置 inflight、清 noPending（L440-L450）；D fire 更新条目并置 waitReturn、恢复 noPending（L470-L475）。位宽 lgSize 只对 popcount=1/2/4/8 合法（L411-L418），Chisel assert 未保留到生成 RTL，需 checker 显式保证合法域。
- 返回与错误：resp 从 waitReturn 条目按优先级组合输出（L497-L503），背压期间状态不变；RERI 在 D 握手同拍按 entries(source).cmd 与 denied/corrupt 组合输出（L484-L490），依赖合法 source 对应在途条目。
- 前递：两级流水 f0/f1（L530-L592）按 vaddr/paddr 匹配、Mux1H 选择候选并 doMerge old/new，按 paddr[3] 移位输出 16 字节；s1Kill 仅进入 tagMismatch 判定（L572），未门控 s2Resp.valid/forwardMask（S-FWD-KILL，当前全量 test_s_forward_s1kill 波形已观察）；f0 候选与匹配快照在时钟沿捕获，同拍合并/更新的新数据不进入本次 f1 响应（S-FWD-STALE，尚无并发动态实验）。
- WFI：noPending 初值全真（L241），仅 A fire 清、D fire 置（L442、L474），wfiSafe 对 noPending.andR && wfiReq 寄存（L492）；已分配未发出条目及 waitReturn 场景存在提前 safe（S-WFI-PENDING，当前全量 test_s_wfi_pending FAIL 与波形已观察）；S-WFI-INFLIGHT 的同拍 A fire + wfiReq=1 被 L436 的 !wfiReq 门控结构性排除（已 ruled-out）。
- 复位与 idResp：states/uState/noPending/do_uarch_drain/wfiSafe 位于异步复位块；entries、idResp 字段/valid、forward 寄存器无复位（与 spec Q-RESET/OBS-RESET-PAYLOAD 一致）。复位期间 skid 异步清 occupied_state 使 req_ready 组合可为高，若 req.valid 有效可产生 e0_fire 并写入无复位 idResp/entries（S-RESET-IDRESP）；复位后迟到的 D 响应可在无效条目上置 waitReturn，而分配仅 setValid 不清理残留状态（S-RESET-STATE）。两者依赖 Q-RESET/Q-LEGAL open 前提，当前按域外/承接处置。

### Uncache/Uncache.sv

- 已逐段核对端口（L46-L208）、常量/组合逻辑（L210-L1317）、状态与寄存器更新（L2272-L3688）、初始化块（L3689-L4345）、skid 例化（L4346-L4372）与输出赋值（L4373-L4510）。
- 端口核对：顶层导出与 design spec 表格一致；io_lsq_idResp_bits_nc 在源 L391 存在但生成 RTL 端口列表（L77-L80）未导出，对应 spec OBS-IDRESP-NC 观察缺口，不据此断言端口正确。
- 关键生成逻辑与 Scala 对照：canMerge1/canMerge2/e0_mergeVec（L454-L883）与源条件一致；e0_reject 含 do_uarch_drain & ~skid_occupied 与同块不可合并/满缓冲项（L920-L946）；e0_fire = ~e0_reject & skid_out_valid（L453）；状态方程（L3545-L3640）体现 resp.fire > D 响应 > A fire > e0 分配的优先级。
- do_uarch_drain 生成式（L3667-L3669）确认为 ((mismatch | flush_valid) & ~empty) 的寄存输出，每拍重新求值；当前全量波形确认其在 t=27 回落后 io_lsq_req_ready 恢复为 1 而 states_0_valid 仍为 1。
- wfiSafe 生成式（L3670-L3686、L4505）仅为 noPending.andR & wfiReq 的单拍寄存；clientNodeOut_a_valid（L1190-L1196）含 ~io_wfi_wfiReq 门控。
- forward 输出（L4403-L4504）：s2Resp.valid 等于 f1_fwdValid，forwardMask 由 f1_fwdMask & f1_fwdValid 门控，forwardData 不受 valid 门控；s1Kill 仅出现在 f1_tagMismatchVec（L1541-L1573、L1765-L1797、L1989-L2021）的 & ~f1_kill，支持 S-FWD-KILL。
- idResp valid 与字段寄存器位于无复位 always 块（L2821-L2827），支持 S-RESET-IDRESP；empty 生成式（L1301-L1317）仅含 states_valid 与 skid occupied，支持 S-EMPTY-FALLTHROUGH。
- 内部 Chisel assert（合并 one-hot、size legal、D 单拍 refill_done、D 响应必须 inflight）未出现在生成 RTL；按 OBS-ASSERT 由 checker/monitor 显式承担，不视为 RTL 自动检查。

### Uncache/skidBufferConnect_1.sv

- 逐行核对 150 行：occupied_state 异步复位清零（L85-L92），数据缓冲无复位（L93-L104）；io_in_ready = ~occupied & io_enqEnable（L84、L136），io_out_valid = occupied | ~occupied & io_enqEnable & io_in_valid（L137），occupied 时输出缓冲数据（L138-L147），io_occupied = occupied_state（L148）。
- 背压/直通行为：未占用且 out_ready=0 时接受输入并写入缓冲，占用后由缓冲驱动；占用时 in_ready=0，不支持同拍出队+入队；占用时 out_valid 不受 enqEnable 影响，保证 flush/drain 期间已入 skid 请求仍能进入 e0。
- 复位/直通候选：复位清 occupied 后 io_in_ready 组合为 io_enqEnable（顶层在 flush=0 时为高），配合顶层 e0_fire 形成 S-RESET-IDRESP；未占用直通拍 io_out_valid 可有效而 occupied=0，顶层 empty 未纳入该直通请求（S-EMPTY-FALLTHROUGH）。

## 动态复核处置

本轮对 8 条候选逐项核对当前签名全量原件与 RTL；仅对已有可区分波形或明确逻辑反证的项给出动态依据，未为凑结果修改测试或新增全量。由于所有 requirement 的 basis 为 inferred/open，动态观察符合候选假设的项仍保持 unconfirmed，缺失独立合同确认，不能标记为 rtl。

- S-DRAIN-1：保持 unconfirmed。当前全量 test_s_flush_tag_mismatch 的波形（results/20261225T125350Z-655dcd93/waveforms/main/dut-21.fst，窗口 23..33）显示 t=25/26 do_uarch_drain=1、io_lsq_req_ready=0，t=27 do_uarch_drain=0、io_lsq_req_ready=1，而此时 states_0_valid=1、empty=0（直到 t=33 才清空）；test_scenarios.py:1497 的 gated_ready==0 断言因更早的 forward_mask FAIL 未到达。缺失独立 Q-FLUSH 合同确认“排空须保持到 empty 且期间拒绝新输入”，下一实验是在合同确认后于回落窗口提交合法新 LSQ 请求观察接受/拒绝。
- S-WFI-PENDING：保持 unconfirmed。当前全量 tests/test_scenarios.py::test_s_wfi_pending FAIL（断言 test_scenarios.py:1862 waitreturn_safe==0，实测 1）；波形 dut-28.fst 窗口 8..31 显示 t=11 states_0_valid=1/inflight=0/noPending_0=1/io_wfi_wfiReq=1 时 io_wfi_wfiSafe=1，t=27 states_0_valid=1/waitReturn=1/io_lsq_resp_valid=1/resp_ready=0/noPending_0=1/wfiReq=1 时 wfiSafe=1；t=35 全部结清后 wfiSafe=1 为正确对照。既有 BUG-003-CASE-001 已登记。缺失独立 Q-WFI 合同确认，下一实验为合同确认后修复并复跑本节点及 S-WFI-IDLE/RELEASE/inflight 对照。
- S-WFI-INFLIGHT：ruled-out。Uncache.scala L436 与生成 RTL L1190-L1196 显示 mem_acquire.valid/clientNodeOut_a_valid 含 ~io_wfi_wfiReq，因此 wfiReq=1 的任何拍都不可能发生 A 握手并清 noPending；A fire 清 noPending 只能发生在 wfiReq=0 拍，下一拍寄存 wfiSafe 不会看到“noPending 仍全真且 wfiReq=1”与同拍 A fire 并存。当前全量 test_s_wfi_pending 波形 dut-28.fst 窗口 14..19 也显示 t=15 A fire 时 wfiReq=0、noPending_0 变 0；t=16..19 wfiReq=1 时 auto_client_out_a_valid=0 且 wfiSafe=0。该结论仅排除同拍 A fire 机制，不排除 S-WFI-PENDING 的 valid 待发/waitReturn 提前置位。
- S-FWD-KILL：保持 unconfirmed。当前全量 tests/test_scenarios.py::test_s_forward_s1kill FAIL（断言 test_scenarios.py:1717 forward_mask==0，实测 255）；波形 dut-25.fst 窗口 11..20 显示 t=13 io_forward_0_s1Kill=1、f1_kill=1、f1_fwdValid=1、io_forward_0_s2Resp_valid=1、matchInvalid=0、forwardMask_0/7=1、forwardData_0=0x88、forwardData_7=0x11，而 entries_0_data=0x1122334455667788；t=19 s1Kill=0 对照输出正常命中 mask/data。既有 BUG-002-CASE-001 已登记。缺失独立 Q-FORWARD 合同确认，下一实验为合同确认后修复并复跑本节点与 s1Kill=0/正常命中对照。
- S-FWD-STALE：保持 unconfirmed。静态路径显示 f1_fwdMaskCandidates/f1_fwdDataCandidates（L525-L526）与 f0_vtagMatches/f1 匹配快照在 f0 有效沿捕获，而 e0 合并更新（L376-L384）和 D 响应更新（L470-L475）在同一时钟沿改写 entries；现有当前全量用例（merge 类无 forward，forward 类先建立条目再发请求）均未覆盖同沿 merge/D 更新与 f0 捕获并发。缺失独立 loadunit forward 与 e0/D 更新时序合同（Q-LEGAL open）及合法并发实验；下一实验为确认合法时序后构造 s0Req 在 C-1 拍、e0 合并或 D 响应在 C 拍，用独立字节模型比较 C+1 的 s2Resp mask/data（含地址对齐变化）。
- S-RESET-IDRESP：out-of-domain。假设依赖复位期间 io_lsq_req_valid=1；验证规格 S-RESET-REQVALID（deferred/gap）与 S-LEGAL-OOD-ISOLATED（out-of-domain）明确在 Q-RESET/Q-LEGAL 合同确认前复位期 req.valid=1 属于域外，设计规格 OBS-RESET-PAYLOAD 亦为 open。由 LSQ/设计负责人确认复位期 req.valid 合法前提与无复位 entries/idResp 写入边界；确认前不构造该输入作功能反例。
- S-RESET-STATE：out-of-domain。假设依赖复位后对非在途 source 返回迟到 D 响应；验证规格 S-TLRESP-OOD-SOURCE（out-of-domain）与 S-RESET-INFLIGHT（deferred/gap）明确非在途 source 响应及在途取消语义未确认，属于域外/待合同范围。由 TL 下游/LSQ 接口负责人与设计负责人确认合法 D 响应集合及复位取消语义；确认前不将迟到 D 响应作为 RTL 功能反例。
- S-EMPTY-FALLTHROUGH：out-of-domain（父级承接）。RTL L510-L512/L1301-L1317 与 skid L84/L136-L137 确认 empty 为 states_valid 与 skid occupied_state 的组合判定；当前全量 test_s_lsqresp_reuse 波形 dut-19.fst 窗口 0..12 显示 t=8 空缓冲时 empty=1/io_flush_empty=1 且 req_valid=0，t=9 请求握手/e0_fire=1 后 states_0_valid=1、io_flush_empty=0。Q-FLUSH 规定 empty 为组合判定且“仅当无有效条目且 skid 未占用时为真”，接受沿前无有效条目且 skid 未占用，按字面条件成立；flush 期间 io_enqEnable=~(io_flush_valid|do_uarch_drain)（SV L4359）为 0，新请求不能与 flush 同拍被接受。候选所担心的“父级在请求接受当拍误判已排空”依赖父级 flush.empty 采样合同（flush 全局协作由父级承接），由父级/设计负责人确认；当前层不将其判为 RTL 缺陷。

## 静态候选

```yaml
kind: static_review
dut: Uncache
sources:
  - path: Uncache/Uncache.scala
    review: 已逐项核对 643 行源码的缓冲分配/合并、A/D 响应、LSQ 返回、flush/drain、forward 两级流水、WFI、RERI、异步复位与无复位寄存器；候选见 S-DRAIN-1、S-WFI-PENDING、S-WFI-INFLIGHT、S-FWD-KILL、S-FWD-STALE、S-RESET-IDRESP、S-RESET-STATE、S-EMPTY-FALLTHROUGH。阶段 16 已按当前签名全量波形复核 S-DRAIN-1/S-WFI-PENDING/S-FWD-KILL，并据 L436 门控排除 S-WFI-INFLIGHT。
  - path: Uncache/Uncache.sv
    review: 已逐段核对 4512 行生成 RTL 的端口、组合合并/拒绝逻辑、状态与寄存器更新、初始化块、skid 例化与输出赋值；确认 do_uarch_drain 每拍重算（L3667-L3669）、clientNodeOut_a_valid 含 ~io_wfi_wfiReq（L1190-L1196）、s1Kill 仅抑制 matchInvalid（L4403-L4436）、idResp/forward 无复位（L2821-L2827）、empty 不含直通请求（L1301-L1317）等生成事实，并记录 OBS-IDRESP-NC/OBS-ASSERT 观察缺口。
  - path: Uncache/skidBufferConnect_1.sv
    review: 已逐行核对 150 行 skid 缓冲：occupied_state 异步复位、数据缓冲无复位、直通/背压与 io_occupied 输出；确认复位后 ready 组合可为高及未占用直通拍 occupied=0 的行为。
candidates:
  - id: S-DRAIN-1
    source: Uncache/Uncache.scala
    line: 253
    hypothesis: do_uarch_drain 的 otherwise 分支无条件清零，使其只是触发条件的单拍寄存而非保持到 empty 的排空状态；单拍 flush.valid 或 forward tag mismatch 后，缓冲未清空时 do_uarch_drain 即回落，io_enqEnable 恢复，可能重新接受新 LSQ 请求，与 Q-FLUSH 清空后自动解除排空/排空期间停止新输入不一致。
    status: unconfirmed
    evidence: >-
      当前签名全量 run=results/20261225T125350Z-655dcd93，nodeid=tests/test_scenarios.py::test_s_flush_tag_mismatch（FAIL 于 test_scenarios.py:1496 forward_mask==0；其后 1497 的 gated_ready==0 未到达）。
      WaveInfo 波形 results/20261225T125350Z-655dcd93/waveforms/main/dut-21.fst 窗口 23..33 实测：t=23 io_forward_0_s2Resp_bits_matchInvalid=1、f1_tagMismatchVec_0=1；t=25/26 do_uarch_drain=1、io_lsq_req_ready=0；t=27 do_uarch_drain=0、io_lsq_req_ready=1，而 states_0_valid=1、empty=0，直到 t=33 才清空。
      这确认了单拍 tag mismatch 后排空在缓冲未清空时回落、ready 恢复的行为；尚未直接驱动新 LSQ 请求验证接受。缺失证据为独立 Q-FLUSH 合同确认排空须保持到 empty 且期间停止新输入（当前 Q-FLUSH basis=inferred）；下一实验为合同确认后在回落窗口提交合法新请求并观察接受/拒绝，以及单拍 io_flush_valid 对照。
  - id: S-WFI-PENDING
    source: Uncache/Uncache.scala
    line: 492
    hypothesis: noPending 仅跟踪已发出未响应事务，已分配但尚未发出的有效条目保持 noPending=1；当 wfiReq=1 时 mem_acquire.valid 被强制为 0（L436），待发请求无法发出，wfiSafe 仍可能因全部 noPending 为真而置位，存在待发 uncache 请求时报告 safe。
    status: unconfirmed
    evidence: >-
      当前签名全量 run=results/20261225T125350Z-655dcd93，nodeid=tests/test_scenarios.py::test_s_wfi_pending（FAIL 于 test_scenarios.py:1862 waitreturn_safe==0，实测 1）；既有 BUG-003-CASE-001 已登记。
      WaveInfo 波形 results/20261225T125350Z-655dcd93/waveforms/main/dut-28.fst 窗口 8..31 实测：t=11 states_0_valid=1、states_0_inflight=0、noPending_0=1、io_wfi_wfiReq=1 时 io_wfi_wfiSafe=1（待发条目提前 safe）；t=27 states_0_valid=1、states_0_waitReturn=1、io_lsq_resp_valid=1、io_lsq_resp_ready=0、noPending_0=1、wfiReq=1 时 wfiSafe=1；t=15 A fire 时 wfiReq=0 且 noPending_0 清 0；t=35 全部结清后 wfiSafe=1 为正确对照。
      缺失证据为独立 Q-WFI 合同确认（当前 basis=inferred）；下一实验为合同确认后应用候选修复并复跑本节点与 S-WFI-IDLE/S-WFI-RELEASE/inflight 对照。
  - id: S-WFI-INFLIGHT
    source: Uncache/Uncache.scala
    line: 492
    hypothesis: wfiSafe 对拍前 noPending.andR 与 wfiReq 寄存；若同一拍 A 握手发出请求并清 noPending，则下一拍 wfiSafe 为 1 而该请求已处于 inflight，出现存在未完成内存事务时 safe 有效的窗口。
    status: ruled-out
    evidence: >-
      反证：Uncache.scala L436 为 mem_acquire.valid := q0_canSent && !io.wfi.wfiReq，生成 RTL Uncache.sv L1190-L1196 的 clientNodeOut_a_valid 同样含 ~io_wfi_wfiReq；因此 wfiReq=1 的任何拍 A 握手都不可能发生，清 noPending 的 A fire 只能发生在 wfiReq=0 拍，下一拍寄存的 wfiSafe 不会同时满足 noPending 全真与 wfiReq=1。当前签名全量 run=results/20261225T125350Z-655dcd93，nodeid=tests/test_scenarios.py::test_s_wfi_pending，波形 dut-28.fst 窗口 14..19 实测：t=15 A fire 时 wfiReq=0、noPending_0 变 0；t=16..19 wfiReq=1 时 auto_client_out_a_valid=0 且 wfiSafe=0。该反证仅针对同拍 A fire 机制，不排除 S-WFI-PENDING 的待发/waitReturn 提前置位。
  - id: S-FWD-KILL
    source: Uncache/Uncache.scala
    line: 590
    hypothesis: s1Kill 仅门控 f1_tagMismatchVec（L572）的 matchInvalid 与排空触发，未门控 s2Resp.valid、forwardMask 或 forwardData；若接口合同要求 s1Kill 抑制整个前递响应，被 kill 的 forward 请求仍会输出有效前递与 mask。
    status: unconfirmed
    evidence: >-
      当前签名全量 run=results/20261225T125350Z-655dcd93，nodeid=tests/test_scenarios.py::test_s_forward_s1kill（FAIL 于 test_scenarios.py:1717 forward_mask==0，实测 255）；既有 BUG-002-CASE-001 已登记。
      WaveInfo 波形 results/20261225T125350Z-655dcd93/waveforms/main/dut-25.fst 窗口 11..20 实测：t=13 io_forward_0_s1Kill=1、f1_kill=1、f1_fwdValid=1、io_forward_0_s2Resp_valid=1、io_forward_0_s2Resp_bits_matchInvalid=0、forwardMask_0=1、forwardMask_7=1、forwardData_0=0x88、forwardData_7=0x11，而 entries_0_data=0x1122334455667788；t=19 s1Kill=0 对照输出正常命中 mask/data。
      缺失证据为独立 Q-FORWARD 合同确认 s1Kill 应抑制整个 forward 输出（当前 basis=inferred）；下一实验为合同确认后应用候选修复并复跑本节点及 s1Kill=0/正常命中对照。
  - id: S-FWD-STALE
    source: Uncache/Uncache.scala
    line: 526
    hypothesis: f1_fwdMaskCandidates/f1_fwdDataCandidates 与 f0_vtagMatches 在 f0 拍时钟沿按更新前 entries 快照捕获；若同一拍 e0 合并或 D 响应更新了匹配 store 条目的 data/mask，f1 拍前递仍使用旧快照，可能漏前递同拍合并的新字节。
    status: unconfirmed
    evidence: >-
      静态阅读 Uncache.scala L525-L526、L555-L571 与 L376-L384、L470-L475：f1 候选快照与 f0 匹配在 f0 有效沿捕获，而 e0 合并更新和 D 响应更新在同一时钟沿写 entries，确实存在旧快照路径；生成 RTL 对应 L2828-L2891、L1387-L1573。
      当前签名全量 run=results/20261225T125350Z-655dcd93 中，merge 类用例（test_s_merge_compat、test_s_merge_incompatible、test_s_merge_busy_alloc_waitsame）不注入 forward，forward 类用例（test_s_forward_hit_partial、test_s_forward_miss、test_s_forward_cross_mask、test_s_forward_s1kill）先建立条目再发请求，均未覆盖同沿 merge/D 更新与 f0 捕获并发；尚无动态反证或确认。
      缺失证据为独立 loadunit forward 与 e0 merge/D 更新时序合同（Q-LEGAL open）及合法并发实验；下一实验为合同确认后构造 s0Req 在 C-1 拍、e0 合并或 D 响应在 C 拍，以独立字节模型比较 C+1 的 s2Resp mask/data（含地址对齐变化）。
  - id: S-RESET-IDRESP
    source: Uncache/Uncache.scala
    line: 387
    hypothesis: 异步复位仅清 states/uState/noPending/do_uarch_drain/wfiSafe；skid occupied_state 复位为 0 使 io_lsq_req_ready 在 flush=0 时为高，若复位期间 io_lsq_req_valid=1 则 e0_fire 可发生并写入无复位的 entries/idResp 寄存器，idResp.valid 可能在复位释放后残留一拍，与 Q-RESET/OBS-RESET-PAYLOAD 的复位期 req.valid 前提相关。
    status: out-of-domain
    evidence: >-
      依据：验证规格 S-RESET-REQVALID（deferred/gap）与 S-LEGAL-OOD-ISOLATED（out-of-domain）明确在 Q-RESET/Q-LEGAL 合同确认前，复位期间 io_lsq_req_valid=1 属于域外输入；设计规格 Q-RESET 为 open、OBS-RESET-PAYLOAD 为 open。RTL 事实为 Uncache.sv L2821-L2827 idResp valid/字段寄存器无复位、skidBufferConnect_1.sv L84-L92 occupied_state 复位清零使 ready 组合可为高。承接方为 LSQ/设计负责人；需确认复位期 req.valid 合法前提与无复位寄存器写入边界后再决定是否补定向实验，当前不将其作为功能反例。
  - id: S-RESET-STATE
    source: Uncache/Uncache.scala
    line: 380
    hypothesis: 复位清状态位后，若下游对复位前已发出请求返回迟到 D 响应，mem_grant 分支会对该 source 置 waitReturn（即使条目无效）；而后续分配仅 setValid(true) 不清理 waitReturn/inflight/waitSame，可能使复用条目立即被当作 waitReturn 返回旧数据或错误。
    status: out-of-domain
    evidence: >-
      依据：验证规格 S-TLRESP-OOD-SOURCE（out-of-domain）与 S-RESET-INFLIGHT（deferred/gap）明确非在途 source 的 D 响应与在途请求复位取消语义尚未确认，属于域外/待合同范围；设计规格 Q-RESET 为 open。RTL 事实为 Uncache.scala L470-L475 D fire 按 source 更新并置 waitReturn、L379-L383 分配仅 setValid 不清理其余状态位。承接方为 TL 下游/LSQ 接口负责人与设计负责人；需确认复位取消语义与合法 D 响应集合后再决定是否补定向实验，当前不将迟到 D 响应作为 RTL 功能反例。
  - id: S-EMPTY-FALLTHROUGH
    source: Uncache/Uncache.scala
    line: 511
    hypothesis: empty 仅由 states_valid 与 skid occupied_state 组合判定，而 skid 未占用时可组合直通（out_valid=1 且 occupied=0）；在缓冲为空且同一拍 LSQ 请求握手进入 e0 时 io_flush_empty 可为高，可能让父级在请求接受当拍误判已排空。
    status: out-of-domain
    evidence: >-
      依据：Q-FLUSH 规定 io_flush_empty 为组合判定且仅当无有效条目且 skid 未占用时为真；RTL Uncache.scala L510-L512 与 Uncache.sv L1301-L1317、skidBufferConnect_1.sv L84/L136-L137 实现该字面条件。当前签名全量 run=results/20261225T125350Z-655dcd93，nodeid=tests/test_scenarios.py::test_s_lsqresp_reuse，波形 dut-19.fst 窗口 0..12 实测：t=8 空缓冲 empty=1/io_flush_empty=1 且 io_lsq_req_valid=0；t=9 io_lsq_req_valid=1/ready=1/e0_fire=1 后 states_0_valid=1、io_flush_empty=0。flush 期间 Uncache.sv L4359 io_enqEnable=~(io_flush_valid|do_uarch_drain) 为 0，新请求不能与 flush 同拍被接受。候选所担心的父级在请求接受当拍误判已排空依赖父级 flush.empty 采样合同，flush 全局协作由父级承接（design spec G-FLUSH 与 verification spec 父级承接），由父级/设计负责人确认；当前层不将其判为 RTL 缺陷。
```

## 后续实验

1. S-DRAIN-1：请设计/接口负责人确认独立 Q-FLUSH 合同（排空是否必须保持到 empty、期间是否拒绝新输入）；确认后在单拍 io_flush_valid 与 forward tag mismatch 两种激励下，于 do_uarch_drain 回落窗口提交合法新 LSQ 请求并记录 io_lsq_req_ready/接受结果，同时保留 test_s_flush_explicit 的 flush 持续拉高对照。
2. S-WFI-PENDING：请设计/接口负责人确认独立 Q-WFI 合同；确认后修复并复跑 tests/test_scenarios.py::test_s_wfi_pending 及 S-WFI-IDLE/S-WFI-RELEASE/inflight 对照。S-WFI-INFLIGHT 已由 L436/L1190-L1196 门控 ruled-out，不再安排同拍 A fire 实验。
3. S-FWD-KILL：请设计/接口负责人确认独立 Q-FORWARD 合同（s1Kill 是否抑制整个 forward 响应）；确认后修复并复跑 tests/test_scenarios.py::test_s_forward_s1kill 及 s1Kill=0/正常命中对照。
4. S-FWD-STALE：请 loadunit/设计负责人确认 forward s0/s1 与 e0 merge/D 更新的合法时序（Q-LEGAL）；确认后构造 s0Req 在 C-1 拍、e0 合并或 D 响应在 C 拍的合法并发实验，用独立字节模型比较 C+1 的 s2Resp mask/data 与地址对齐。
5. S-RESET-IDRESP / S-RESET-STATE：请 LSQ/TL 下游/设计负责人确认 Q-RESET 复位期 req.valid 合法前提、在途取消语义、无复位 entries/idResp 初值边界与合法 D 响应 source 集合；确认前保持 out-of-domain，不纳入功能反例。
6. S-EMPTY-FALLTHROUGH：请父级 flush/设计负责人确认 flush.empty 的采样合同（是否允许与请求接受同沿使用）；当前层 Q-FLUSH 组合条件与 flush 期间 enqEnable=0 已核对。

未取得独立功能规格与合法输入域确认前，以上 unconfirmed 候选保持未确认；OBS-RESP-FIELDS/OBS-IDRESP-NC/OBS-IS2LQ-ENC/OBS-RESET-PAYLOAD/OBS-DIFFTEST/OBS-ASSERT 继续按 design spec 保持 open/gap，不由静态审阅关闭。
