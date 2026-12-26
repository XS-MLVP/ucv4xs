
# StoreQueue static_review

## 动态复核摘要

复核基线为当前完整运行 `results/20261226T080021Z-210b2512`（seed 328285，构建标识 `7fa93a65b5d5a66245b6603c9042c6ae7613f54921b7f0f392b516b30cfeb61e`，45 个原生节点：40 PASS / 5 FAIL；functional coverage complete=true）。本次沿用已发布 CASE 与当前全量运行，不新增全量仿真，也不修改任何测试预期或既有 FAIL。

当前 5 个真实 FAIL 保持原样：`tests/test_scenarios_batch3.py::test_special_cbo_dcache_err`（BUG-002-CASE-001）、`tests/test_scenarios_batch3.py::test_special_exc_item`（BUG-003-CASE-001）、`tests/test_scenarios_batch3.py::test_special_exc_hold`（BUG-003-CASE-002）、`tests/test_scenarios_batch3.py::test_retire_once_port_prefix_order`（BUG-001-CASE-002）、`tests/test_scenarios_batch4.py::test_write_sbuf_port_order`（BUG-001-CASE-001）。验证规格中既有 behavior_matrix gap 与 deferred 场景（含 S-DISPATCH-GATE、S-CREDIT-VECINACTIVE 及 M-* gap）保持原状态，未删除、未降级、未改标签。

本轮任务启动时 `UTProject(action="inspect")` 的 `document_mode` 为 `derive`、`documents` 为空，因此设计规格中所有 FC 的 `basis` 均为 `inferred` 或 `open`，没有 `confirmed` 独立 requirement。按 `guide_doc/ut_static_review.md`，缺少已确认 requirement 时不能用 `ruled-out` 或 `rtl` 标签消除残余；10 个候选均保持 `unconfirmed`，并逐项写明当前运行证据、缺失资料与下一实验。对 S-WB-ERR-1 已用 `WaveInfo` 核对当前运行真实失败节点 `tests/test_scenarios_batch3.py::test_special_cbo_dcache_err` 的波形（`results/20261226T080021Z-210b2512/waveforms/main/dut-32.fst`，窗口 [17,28) ns）：t=21 完成 toDCache.resp valid/denied/corrupt 握手，t=23 writeBack.valid=1、ready=0 时 writeBack/exceptionInfo 的 exceptionVec_7/19 均为 1，t=25 writeBack.ready=1 的 fire 拍 writeBack.valid 仍为 1 但四位均为 0。该实测支持原假设的故障表现，但独立 DCache/CBO 与写回背压合同仍缺失，故不升级为已确认 rtl 缺陷，保留既有 BUG-002 的 unconfirmed 分类。

```yaml
kind: static_review
dut: "StoreQueue"
candidates:
- id: S-WB-ERR-1
  source: StoreQueue/DeqModule.sv
  line: 415
  hypothesis: 当 CBO 收到 DCache denied/corrupt 使 cboState 进入 writeback(3'h5) 后，hasHardwareError/hasAccessFault 在该状态下一拍被清零(415-424，配合
    383-388 与 680-699)，即使 io_writeBack_ready=0 且 io_writeBack_valid 仍为高，exceptionVec_19/7 与 exceptionInfo 对应位可能从 1 变为 0，违反背压下
    valid/payload 保持。
  status: unconfirmed
  evidence: >-
    当前全量运行 results/20261226T080021Z-210b2512（45 节点 40 PASS/5 FAIL，seed 328285）中 tests/test_scenarios_batch3.py::test_special_cbo_dcache_err
    （S-SPECIAL-CBO-FLOW，M-CBO-DCACHE-ERR）原生 FAIL，已发布为 BUG-002-CASE-001（仍 unconfirmed）。WaveInfo 同轮 dut-32.fst 窗口 [17,28) ns 实测：
    t=21 toDCache.resp.valid/denied/corrupt=1 且 resp.ready=1 完成响应；t=23 writeBack.valid=1、writeBack.ready=0、exceptionInfo.valid=1，
    writeBack/exceptionInfo 的 exceptionVec_7/19 均为 1；t=25 writeBack.ready=1 的 fire 拍 writeBack.valid=1 但四位 exceptionVec_7/19 均为 0，t=27 离开
    writeback 后 valid 归 0。该实测与假设的故障表现一致，但 FC-SPECIAL-CBO/FC-SPECIAL-WB 仍为 inferred/open（derive 模式无独立 DCache/CBO 接口与 writeBack
    valid/ready 背压合同），不能把静态候选升级为已确认 rtl 缺陷；既有 FAIL 与 BUG-002 保持。缺失证据：独立 DCache/CBO 与 writeBack 背压保持合同。下一实验：
    取得合同后补测无错误 CBO、仅 denied、仅 corrupt、writeBack.ready 立即为 1 的相邻对照，并在修后构建复跑原节点。
- id: S-DEQ-UNCACHE-ERR-1
  source: StoreQueue/DeqModule.sv
  line: 97
  hypothesis: 生成 DeqModule 仅暴露 io_toUncacheBuffer_resp_valid 与 idResp_valid/is2lq(95-97)，没有 Scala 使用的 resp.bits.corrupt/denied
    与 idResp.bits.mid/nc 字段(NewStoreQueue.scala 1064-1073,1104-1118)；若合法 NC/MMIO 响应携带 denied/corrupt 或非匹配 mid/nc，本层无法接收或上报，可能漏报异常或错误结束/释放请求。
  status: unconfirmed
  evidence: >-
    当前全量运行 results/20261226T080021Z-210b2512 中 tests/test_scenarios_batch3.py::test_special_nc_flow（S-SPECIAL-NC-FLOW）PASS，仅覆盖生成端口可观察子集
    （toUncacheBuffer req 字段、idResp.is2lq=0/1、resp.valid 与 writeBack 背压/一次完成）；验证规格 M-SPECIAL-NC-ERR-GAP 保持 gap。生成 DeqModule.sv:95-97 与
    StoreQueue.sv 顶层确实只导出 idResp_valid/is2lq 与 resp_valid，没有 Scala 1104-1118 使用的 resp.bits.corrupt/denied 与 idResp.bits.mid/nc；现有运行无法区分
    “上层承接”与“本层漏报”。缺失证据：独立 UncacheBuffer 接口合同（响应错误与 ID 匹配语义、责任边界）及版本基线。下一实验：取得合同后构造 idResp.nc/mid
    不匹配与 resp.denied/corrupt 的合法响应，核对应由哪层上报及是否需要导出端口。
- id: S-FWD-RESET-1
  source: StoreQueue/ForwardModule.sv
  line: 47
  hypothesis: ForwardModule 端口表只有 clock、没有 reset(46-47)，s1Valid_REG 与 s2Valid 以及 s2 数据/候选寄存器均无复位(8827,9479,10839+)；若在 s0/s1
    查询在途时施加异步 reset 后释放，旧查询可能继续在 s2Resp_valid 上产生 1 至 2 拍响应或携带旧数据，违反复位后不得泄漏旧事务响应的要求。
  status: unconfirmed
  evidence: >-
    当前全量运行 results/20261226T080021Z-210b2512 中 tests/test_scenarios_batch3.py::test_reset_idle 与 test_reset_active（S-RESET-IDLE/S-RESET-ACTIVE，M-RESET-*）PASS；
    test_reset_active 的前态只覆盖普通 store 等待 Sbuffer、MMIO 等待 writeBack、NC 等待 idResp（batch3:299-380），没有在 forward s0Req/s1Req 在途时施加 reset 并
    检查 s2Resp。ForwardModule.sv:46-47 仍确认无 reset 端口、s1Valid/s2Valid 及数据流水无复位，因此现有证据不能区分假设（reset 后旧 forward 查询是否继续产生
    s2Resp_valid 或携带旧数据）。缺失证据：独立复位取消合同（FC-CLK-RESET 为 inferred）及在途 forward 查询复位实验。下一实验：在合法 s0Req 后、s2Resp 前施加异步
    reset 并释放，逐拍采样 io_forward_*_s2Resp_valid/字段，并用空闲 s0Req 对照确认 valid 清空拍数。
- id: S-PSQ-FULL-1
  source: StoreQueue/PhysicalStoreQueue.sv
  line: 15935
  hypothesis: io_full 使用 8-bit allowEnqueue_REG > 8'h80(15935)，而 allowEnqueue_REG 寄存的是 8-bit virtualValidCount(7675,1591-1598)；当虚拟占用达到
    128(8'h80) 时条件仍为假，若 StoreQueueSize/容量合同要求 128 为满，则 io_sqFull 在满边界漏报并可能允许超额分配；若参数不是 128 则阈值本身与 Scala allowEnqueue<=StoreQueueSize(NewStoreQueue.scala
    1620,2147) 不一致。
  status: unconfirmed
  evidence: >-
    当前全量运行 results/20261226T080021Z-210b2512 中 tests/test_scenarios_batch1.py::test_cap_full_boundary（S-CAP-FULL-BOUNDARY，M-CAP-FULL-EMPTY-REL/M-CAP-ACCEPTED-SETTLE/M-CAP-FULL-RELEASE-NEW）PASS：
    合法 64 物理槽窗口填满后实测 io_sqFull=0（DIAG-CAPACITY-OPEN: full_not_asserted_at_64_slot_window），容量内未出现超额接受；验证规格 M-CAP-THRESHOLD-GAP
    保持 gap。PhysicalStoreQueue.sv:15935 仍为 allowEnqueue_REG > 8'h80，Scala NewStoreQueue.scala:1620/2147 为 allowEnqueue<=StoreQueueSize，但
    Parameters.scala/DefaultConfig 缺失，无法判定 StoreQueueSize 数值、128 是否满边界以及 >= 与 > 的正确关系。缺失证据：Parameters.scala/DefaultConfig、StoreQueueSize
    与 SqPtr flags 独立容量合同。下一实验：取得参数后构造 127/128 虚拟 flow 与 64 物理槽合法前态，逐拍记录 io_sqFull、physicalUpperSqIdx 与外部 UID 账本，核对满边界及是否超额接受。
- id: S-PSQ-CBO-CLASS-1
  source: StoreQueue/PhysicalStoreQueue.sv
  line: 2554
  hypothesis: 生成 RTL 的 cboSetVec_0/1 仅为 fuOpType[0] & staValidSetVec(2553-2556)，而 NewStoreQueue.scala 1762 使用 LSUOpType.isCboAll(fuOpType)；若存在合法非
    CBO store 的 fuOpType[0]=1，则会被错误标记 ctrlEntries.isCbo 并进入 CBO 处理路径，而 dataEntries.cboType 可能落到默认类别(7651-7670)。
  status: unconfirmed
  evidence: >-
    当前全量运行 results/20261226T080021Z-210b2512 中相关用例 test_special_cbo_flow（fu_op=1/3/5 与 zero fu_op=7）、test_special_cbo_dcache_err、test_permit_special、
    test_retire_once_mixed 等只使用 fu_op=0 作为普通 store、fu_op=1/3/5/7（bit0=1）作为 CBO/zero，没有“bit0=1 但非 CBO 的合法 store”样本。
    PhysicalStoreQueue.sv:2553-2556 仍为 cboSetVec=fuOpType[0]&staValidSetVec，Scala 1762 为 LSUOpType.isCboAll(fuOpType)；缺少 LSUOpType/fuOpType 独立编码表，
    无法确认二者等价及非 CBO bit0=1 是否合法。缺失证据：StoreUnit/LSUOpType 编码合同。下一实验：取得编码表后枚举合法 store 与 CBO 的 fuOpType，对 bit0=1 且非
    CBO 的合法 store 发 dispatch+STA/STD，检查是否误产生 toDCache CBO 请求而非 Sbuffer 写。
- id: S-VSQ-RECOVER-TIMING-1
  source: StoreQueue/VirtualStoreQueue.sv
  line: 17703
  hypothesis: sqRecoverStall 由 |state/needCancelRegValid/redirectLastValidPtrValid/toPhysicalQueueRedirectValid 组成(16107-16108,17703-17705)，而
    PSQ 对 redirectPtr 还有一级 GatedRegNext 采样(PhysicalStoreQueue.sv 12108-12123)后才计算 needCancel(2530-2544)；stall 可能早于 PSQ 取消生效一拍落下，使恢复后首批新
    dispatch/STA/STD 与旧 redirect 清理重叠，被误取消或丢失。
  status: unconfirmed
  evidence: >-
    当前全量运行 results/20261226T080021Z-210b2512 中 test_recover_proto_transition、test_recover_reuse_same_slot、test_recover_uq_cancel、test_write_uq_fifo 的恢复/复用子场景
    均 PASS（S-RECOVER-PROTO-TRANSITION/S-RECOVER-REUSE-SAME-SLOT/S-RECOVER-UQ-CANCEL），但 test_recover_reuse_same_slot 在 stall 落下后额外执行一次
    await d.cycle(dict(base)) 再 dispatch 新 UID（batch3:1662-1704），test_recover_uq_cancel 也在复用前额外等一拍（batch3:2364），没有在 sqRecoverStall 落下后的首个合法机会
    立即 dispatch；M-RECOVER-TIMING-GAP 保持 gap。现有运行不能区分假设（stall 早于 PSQ 取消一拍落下导致首批新 dispatch/STA/STD 与旧清理重叠）。缺失证据：独立
    redirect 协议与恢复拍数合同（FC-RECOVER-PROTO/REUSE 为 open）及 stall/sqRedirectPtr 逐拍关系。下一实验：在合法前态 dispatch 后施加取消后缀的 redirect，于 stall
    落下首个合法机会立即 dispatch 新 UID 并 STA/STD，以外部 UID 账本核对新项恰好完成一次且无 ghost，同时记录 stall 与 sqRedirectPtr 逐拍关系。
- id: S-VSQ-CANCEL-LEVEL-1
  source: StoreQueue/VirtualStoreQueue.sv
  line: 1300
  hypothesis: needCancel 的判定式把 level 与同 ROB 项匹配(isFormer 相同)以及 robIdx 环比较、isFormer=0->1 特殊条件直接 OR 后与 allocated 相与(1300-1308)；当
    redirect 的 level=1 且目标 robIdx 等于某虚拟项(相同 isFormer)时该项会被取消，而 level=0 时同项可能仅因 isFormer 条件变化，存在取消边界过杀或漏杀的风险，尤其随后依赖 sqRedirectPtr
    重发。
  status: unconfirmed
  evidence: >-
    当前全量运行 results/20261226T080021Z-210b2512 中 test_recover_proto_transition（level=0 rob_idx=1/2/0）、test_recover_reuse_same_slot（level=0 rob_idx=0）、
    test_write_uq_fifo（level=0/1 rob_idx=0）、test_recover_uq_cancel（level=0 rob_idx=0）均 PASS，覆盖部分 level=0/1 取消集合，但没有 isFormer=1 的 redirect
    样本，也没有覆盖 level/isFormer 组合及目标 robIdx 与某虚拟项相同 isFormer 的精确边界；M-RECOVER-LEVEL-GAP 保持 gap。工作区仍无 VirtualStoreQueue.scala，缺少独立
    redirect 协议（level/isFormer 精确语义、victim 是否包含目标项），无法判定取消边界过杀/漏杀。缺失证据：独立 redirect 合同与 VirtualStoreQueue 源码/基线。下一实验：
    取得合同后构造同一/较老/较新 robIdx 与 level=0/1、isFormer=0/1 组合的合法前态，核对 sqRedirectPtr、stall 与幸存 UID 的写出/完成记录。
- id: S-UQ-DUALENQ-1
  source: StoreQueue/UnalignQueue.sv
  line: 126
  hypothesis: UnalignQueue 两个端口各自独立 ready(!full & sqIdx==addrReadyPtr & !redirect)，若同拍两个请求都等于 addrReadyPtr(且 paddr/sqIdx 不同或相同)，两路
    ready 可为 1，而 doEnqReq 将二者字段按位 OR(136-147)且 enqPtr 只前进 1(186-189)，可能只保存一个条目或产生拼接 PA。
  status: unconfirmed
  evidence: >-
    当前全量运行 results/20261226T080021Z-210b2512 中 test_write_uq_fifo 与 test_recover_uq_cancel 均 PASS，但两用例的 uq_req_updates 默认只驱动 port0（batch3:68-77；
    batch4:394/420/503/626 等），setup_cross16_store 也只驱动 port0 单路请求，没有同拍 port0+port1 同时命中同一 addrReadyPtr 的合法样本。
    UnalignQueue.sv:126-147/186-189 仍为两端口独立 ready、doEnqReq 按位 OR、enqPtr 只加 1；Scala 1530 注释假定 canEnq one-hot，但缺少 StoreUnit 双路 STA
    发射合法性/one-hot 独立 producer 合同。缺失证据：StoreUnit 双路 unalignQueueReq 合法发射合同。下一实验：取得合同后对两路同拍给相同 addrReadyPtr sqIdx 与不同
    paddr，检查 ready、后续 writeToSbuffer 第二页 PA 与 forward 响应，确认应拒绝还是保存两条。
- id: S-LSQW-IFACE-1
  source: StoreQueue/LSQWrapper.scala
  line: 176
  hypothesis: LSQWrapper 依赖 storeQueue.io.enq.canAccept/resp 与 wire physicalQueueFull 等(176,188-204,221)，XSError 还假设 storeQueue
    必须接受 dispatch(349：valid&needAlloc 但 !canAccept)；生成 StoreQueue 顶层没有这些端口，当 allowEnqueue 为 0 时 VSQ 静默丢弃 enq(1293-1295,15897-15899)且上游无接受反馈，可能破坏外部发行账本/静默丢事务。
  status: unconfirmed
  evidence: >-
    当前全量运行 results/20261226T080021Z-210b2512 中 test_dispatch_sparse、test_cap_full_boundary、test_legal_history 等 PASS，但所有合法激励均按生成顶层端口驱动，
    无法观察 LSQWrapper 期望的 enq.canAccept/enq.resp、physicalQueueFull、hartId、wfi、storeAddrInRe.cacheMiss 等；M-DISPATCH-GATE-GAP/M-LEGAL-CONTRACT-GAP 保持
    gap。StoreQueue.sv 顶层确实没有这些端口，LSQWrapper.scala:176/188-204/221/349 仍引用它们；derive 模式无独立 Dispatch/LsqEnqCtrl 接口合同与版本基线，无法判定这是生成顶层
    合法域假设、版本不匹配还是静默丢弃缺陷。缺失证据：独立 Dispatch/LsqEnqCtrl 接口合同、LSQWrapper 与生成 StoreQueue 的唯一基线。下一实验：对齐基线或取得可接受反馈合同后，
    在 allowEnqueue=0 前态施加带 needAlloc 的 dispatch，核对是否有可见响应/副作用及外部账本缺失。
- id: S-NEWSQ-FULL-1
  source: StoreQueue/NewStoreQueue.scala
  line: 1416
  hypothesis: Scala 在 DeqModule 定义 sbufferCtrl.req.physicalStoreQueueFull := valid_cnt === StoreQueuePhysicalSize.U(1416)，LSQWrapper.scala
    221 也消费该输出；但生成 DeqModule/PSQ/StoreQueue 顶层端口与连线没有 physicalStoreQueueFull(仅保留 sbufferCtrl flush/forceWrite)。若上层依赖该物理满信号控制发行或
    forceWrite，缺失接线会造成容量边界行为不一致或死锁风险。
  status: unconfirmed
  evidence: >-
    当前全量运行 results/20261226T080021Z-210b2512 中 test_cap_full_boundary PASS（64 物理槽窗口内 io_sqFull=0，释放后新 UID 完成），但生成 DeqModule/PSQ/StoreQueue
    顶层仍无 physicalStoreQueueFull 端口，无法观察 Scala 1416 的 valid_cnt===StoreQueuePhysicalSize 信号；M-CAP-THRESHOLD-GAP/M-CAP-DRAIN-FORCE-GAP 等 gap 保持。
    LSQWrapper.scala:221 仍消费该信号；缺少上层消费合同、forceWrite 阈值参数与生成基线版本，无法判定缺失接线是否造成容量边界行为不一致/死锁风险。缺失证据：LSQWrapper 到生成
    StoreQueue 的端口剪裁来源/唯一基线、physicalStoreQueueFull 消费者合同与参数。下一实验：对齐版本或取得合同后，在合法填满物理 64 项前态同时观察 io_sqFull、physicalUpperSqIdx、
    io_sbufferCtrl_req_forceWrite，确认是否存在仅依赖 physicalStoreQueueFull 才能判定的边界，必要时要求导出或记录上层承接。
sources:
- path: StoreQueue/StoreQueue.sv
  review: 逐行审阅端口 46-568、perf 两级寄存器 604-653/1270-1281、VSQ/PSQ 实例连接 697-1257、输出赋值 1258-1281。结论：顶层仅连接 VirtualStoreQueue 与 PhysicalStoreQueue
    并寄存 perf；io_sqEmpty=VSQ.io_empty & PSQ.io_empty(1266)，sqRedirectPtr 直连 VSQ redirectPtr(1258-1265)，sqDeq 直连 PSQ(1237-1238)。生成顶层没有
    enq.canAccept/resp、hartId、wfi、physicalStoreQueueFull、storeAddrInRe.cacheMiss 或 reqStartPtr 端口；perf 寄存器未复位但不是功能 oracle。顶层本身无独立功能候选，跨块时序疑点分别记在
    VSQ/PSQ/Forward 条目。
- path: StoreQueue/PhysicalStoreQueue.sv
  review: 分段审阅 1591-1602 virtualValidCount/allowEnqueue_REG、2515-2544 redirectNeedClean/needCancel、4185-4328 空/ready 声明、7655-7678
    与 7900-7966 同拍写与 ready/指针寄存器、8120-8339 ready/commit 组合、8870-9014 commit 候选链、11940-12149 控制/指针/重定向寄存器更新、15930-15945 输出。结论：64
    项 ctrlEntries 带异步复位、dataEntries 无复位；commit 最多 4 项且要求连续前缀(8314-8320,9000-9009)；empty 比较 deq/commit/retired(15934)；addr/dataReadyPtr
    最多 4 项推进(8176-8234)，ready 位图经 GatedRegNext 一拍延迟(12275-12470,15939+)；io_full=allowEnqueue_REG > 8'h80(15935)。疑点见 S-PSQ-FULL-1、S-PSQ-CBO-CLASS-1。
- path: StoreQueue/VirtualStoreQueue.sv
  review: 分段审阅 1220-1308 入口/needCancel、14323-14365 与 15897-16108 状态机/指针/恢复链、17676-17707 输出。结论：128 项虚拟队列支持 8 lane dispatch
    稀疏压缩；allowEnqueue 由 8-bit 环比较并在 |state 时关闭(15897-15899)；needCancel 按 level/isFormer/robIdx 环比较(1300-1308)且受 allocated
    门控；恢复状态 state 1/2 迁移(15900-15909)，sqRecoverStall 由 |state、needCancelRegValid、redirectLastValidPtrValid、toPhysicalQueueRedirectValid
    组合(17703-17705)，redirectPtr 与 stall 均来自延迟链(16107-16108,14378-14390)；io_empty 比较 deqPtrVec_0 与 enqPtrVec_0(17706-17707)。疑点见
    S-VSQ-RECOVER-TIMING-1、S-VSQ-CANCEL-LEVEL-1。
- path: StoreQueue/ForwardModule.sv
  review: 审阅模块头 46-65(只有 clock、无 reset)、1360-1404 s2SafeForward、2511-2570 age/越界/unalign 比较、2812-4103 s0/s1 匹配与 youngest 选择、4732-4734
    one-hot 选择、8803-9479 流水寄存器捕获、10838-11015 初始化、11016-11055 s2Resp 输出。结论：三路独立 s0->s1->s2 流水，s1Valid_REG<=s0Req_valid(8827)，s1Valid
    受 s1Kill 清(2613,2810-2811)，s2Valid<=s1Valid(9479)；s2 物理/虚拟 CAM 候选比较(9266-9332,11053)不一致置 matchInvalid；多命中覆盖不足、非 zero CBO、UnalignQueue
    命中置 forwardInvalid(11049-11051)；该子模块没有 reset 端口，valid 与数据流水寄存器均无复位(891,8827,9479,10839+)。疑点见 S-FWD-RESET-1。
- path: StoreQueue/DeqModule.sv
  review: 逐行审阅 180-307 数据/掩码旋转及 FSM 状态/输出组合、308-402 CBO/uncache/credit/deqMask 与 next-state、403-456 reset 和硬件/访问错误及 credit
    寄存器更新、488-655 EnterSbufferQueue 与跨 16B/跨页第二页连接、656-723 握手/写回/异常/指针输出。结论：CBO/Uncache FSM 与 Scala 状态一一对应；sbufferCreditCount
    7-bit、deqMask 按连续前缀和 T+1 credit 规则(345-364,447-454)；跨 16B 尾段用 head cross16Byte 旁路(335-341,525-576)。hasHardwareError/hasAccessFault
    只在 DCache waitResp 捕获，进入 writeback 状态即清零(383-388,415-424,680-699)；UncacheBuffer 生成端口缺少 resp corrupt/denied 与 idResp mid/nc(95-97)。疑点见
    S-WB-ERR-1、S-DEQ-UNCACHE-ERR-1。
- path: StoreQueue/EnterSbufferQueue.sv
  review: 逐行审阅 109-129 ready/valid/deqSameCycle、130-163 entries 与 deqPtrMove、164-201 双指针/allocated 复位与更新、265-297 输出。结论：2 项
    FIFO，allocated 复位而 payload 不复位且 valid 受 allocated 门控；允许同拍 deq 复用时 ready 放行且 enq 优先于 deq 清 allocated(117-123,184-191)；deqPtrMove
    只在真实 writeToSbuffer fire 时导出(289-294)；empty 只比较 port0 的 enq/deq 指针(295-296)，因两路指针由同一 enqNum/doDeqNum 同步更新。与 Scala 749-867
    一致，未发现额外可证伪静态候选。
- path: StoreQueue/UnalignQueue.sv
  review: 逐行审阅 102-121 empty/full/needCancel 环比较、122-147 ready 与双路入队字段合并、148-195 entries/allocated/指针/redirect 回退、239-257
    输出。结论：2 项队列，ready 条件为 !full & sqIdx==addrReadyPtr & !io_redirect_valid(126-135)；needCancel 使用 redirect_valid 与 first_flag/值环比较(110-121)；redirect
    时 enqPtr 加减法用 2 项余数补码并翻转 flag(165-166,182-184)；forwardValid=allocated(256-257)。双路同时命中同一 addrReadyPtr 时 ports 都 ready，但
    doEnqReq 做按位 OR 且 enqPtr 只加 1(136-147,186-189)，见 S-UQ-DUALENQ-1。
- path: StoreQueue/LSQWrapper.scala
  review: 逐行审阅 91-160 wrapper IO、162-232 storeQueue 接线、236-345 loadQueue/uncache 仲裁与断言、356-505 LsqEnqCtrl 状态与指针计算、506-529
    尾部。结论：Scala 期望 storeQueue.io.enq.canAccept/resp、reqStartPtr、hartId、wfi、sbufferCtrl.req.physicalStoreQueueFull、storeAddrInRe.cacheMiss(176,188-204,221,349)；生成顶层
    46-568 无这些端口。LsqEnqCtrl 在 398-410 用 waitLsqRecover 等待 lq/sq stall，并在 413-414 断言 sqRedirectPtr.valid 必须与 sqRecoverStall
    同时成立。接口版本与验收边界缺口见 S-LSQW-IFACE-1。
- path: StoreQueue/NewStoreQueue.scala
  review: 逐行审阅 256-722 ForwardModule、749-867 EnterSbufferQueue、869-1498 DeqModule FSM/credit/split、1501-1587 UnalignQueue、1589-1700
    PSQ 子模块组合、1703-2197 PSQ 控制/STA/STD/commit/ready/perf、2199-2251 StoreQueue 顶层、2253-2271 main。结论：Scala 是生成 RTL 的来源，多数控制结构可在
    SV 找到对应。重点差异/待确认：io.full := !allowEnqueue(1620,2147) 对应生成 allowEnqueue_REG>8'h80(PSQ 15935)；异常位在 writeback 清(1104-1118)与生成
    Deq 415-424 一致；physicalStoreQueueFull(1416)、wfiSafe(2106)、prefetch(1860) 未在生成顶层保留；isCboAll(1762) 与生成 cboSetVec=fuOpType[0](PSQ
    2554) 的等价性缺 LSUOpType 编码资料。疑点见 S-NEWSQ-FULL-1。
```
