
# PhysicalStoreQueue static_review

```yaml
kind: static_review
dut: "PhysicalStoreQueue"
candidates:
- id: S-DEQ-WBERR-1
  source: PhysicalStoreQueue/DeqModule.sv
  line: 415
  hypothesis: CBO/特殊项在 writeback 状态（cboState==5）遇到 io_writeBack_ready=0 背压时，hasHardwareError/hasAccessFault 在下一拍被清零（415-424
    行中 ~_GEN_8 在 cboState==5 为 0，else 分支写 0），导致 writeBack_valid 保持 1 但 exceptionVec_19/7 在第二拍起丢失 DCache corrupt/denied。
  status: unconfirmed
  evidence: 源码复核确认 DeqModule.sv 415-424 在 cboState==5 且 writeBack_ready=0 时 ~_GEN_8=0 清 hasHardwareError/hasAccessFault；定向合法
    CBO denied+corrupt 用例 run results/20261226T030446Z-60eb3236 的 tests/test_scenario_templates.py::test_static_s_deq_wberr_cbo_writeback_hold_error_bits
    原始 FAIL/ERROR：t=29 首拍 exceptionVec_19/7=1，t=31 在 writeBack_valid=1、ready=0 时变为 0（波形 results/20261226T030446Z-60eb3236/waveforms/main/dut-0.fst
    窗口[27,33]，内部 hasHardwareError/hasAccessFault 同拍 1->0），已发布 CASE BUG-001-CASE-001。因 derive 模式独立要求 PSQ-SPECIAL-WB 仍为 inferred/open，无
    confirmed requirement，保持 unconfirmed 而非 rtl。下一实验：待负责人确认写回背压保持合同后，在原节点及无错误/直接 fire 相邻对照复验。
- id: S-ESB-PORT1-1
  source: PhysicalStoreQueue/EnterSbufferQueue.sv
  line: 125
  hypothesis: 端口 1 的 io_toSbuffer_req_1_valid 仅由 allocated(deqPtr+1) 决定，不依赖端口 0 valid/fire；当两槽均 allocated 且外部 Sbuffer 给出 ready_1=1、ready_0=0
    时，端口 1 单独 fire 使 deqPtr 前进 1 并清除 allocated_1，而旧 deqPtr 槽仍 allocated，破坏 FIFO 顺序并随后出现 req_1_valid=1 且 req_0_valid=0（Scala
    850 行 XSError 在 release RTL 已移除）。
  status: unconfirmed
  evidence: 源码复核 EnterSbufferQueue.sv 111-125/167/184-191 端口1 valid 与 _io_deqPtrMove_1_T 独立于端口0；定向合法双 committed 槽用例 run results/20261226T030446Z-60eb3236
    的 tests/test_scenario_templates.py::test_static_s_esb_port1_ready_without_port0 原始 FAIL：t=31 仅 req_1_ready=1 时 req1 fire
    年轻 slot1(0x82000)，t=33 allocated_1=0、deqPtr 越过 slot0 且 req0_valid=0/req1_valid=1 呈现 slot0(0x81000)（波形 results/20261226T030446Z-60eb3236/waveforms/main/dut-1.fst
    窗口[29,33]），已发布 CASE BUG-002-CASE-001。独立要求 PSQ-DEQ-ESB 为 inferred/open，保持 unconfirmed 而非 rtl。下一实验：待负责人确认双端口 ready 依赖与顺序合同后，在原节点及仅端口0/双端口
    ready 相邻对照复验。
- id: S-DEQ-UQPAIR-1
  source: PhysicalStoreQueue/DeqModule.sv
  line: 720
  hypothesis: io_fromUnalignQueue_ready 仅比较 deqPtrExt_0 与 UQ head 的 sqIdx；当跨页 cross16B 项位于同一拍两入口出队的第二槽（deqCount==2 且该项在 deqPtrExt_1）时，它不会等于
    deqPtrExt_0，UQ 项不被弹出而 deqPtr 直接跳过该槽，造成 UQ allocated/enqPtr 泄漏，后续 cross-page ready 可能被阻塞且 forwardInvalid 长期保留。
  status: unconfirmed
  evidence: 源码复核 DeqModule.sv 720-723 仍只比较 deqPtrExt_0 与 UQ head sqIdx 并要求 deqCount 非 0（Scala NewStoreQueue.scala:1318 同式）；全量
    run results/20261226T025412Z-17dee439 的 PSQ-STAGE-CROSS16/PSQ-FORWARD-SAFETY 用例只覆盖单个跨页项顺序出队，未覆盖 deqCount=2 且 cross16B
    位于 deqPtrExt_1 的组合；无该组合动态原件或独立 UQ 占用账本，保持 unconfirmed。下一实验：构造 slot X 普通项 + slot X+1 跨页 cross16B 项同拍 deqCount=2，逐拍核对 unalignQueueReq
    ready、UQ 第二页消费与 forwardInvalid/后续 ready 与独立 UQ 账本。
- id: S-FWD-RESET-1
  source: PhysicalStoreQueue/ForwardModule.sv
  line: 9479
  hypothesis: ForwardModule 全部流水寄存器无 reset：s1Valid_REG/s2Valid/s2ForwardValid 与 s2 payload RegEnable 均只在时钟沿更新（8803-10838）；在
    s0Req 有效后施加异步 reset（或不跨时钟沿的复位脉冲），复位释放后 s1Valid_REG/s2Valid 可能保持旧值，从而在无新查询时输出 s2Resp_valid=1 及陈旧 mask/data，违反复位后在途查询无残余副作用。
  status: unconfirmed
  evidence: 源码复核 ForwardModule.sv 8803-10838 全流水寄存器确在无 reset 的 always @(posedge clock) 且带随机初值；全量 run results/20261226T025412Z-17dee439
    的 tests/test_scenario_templates.py::test_scenario_psq_reset_inflight 与 tests/test_basic_api.py::test_reset_idle_and_minimal_aligned_store_completes
    PASS，但复位时无在途 forward 查询，未覆盖在途查询+异步复位脉冲。设计规格 PSQ-RESET-001 已将释放后最多约两拍 s2Resp 残留列为启动未知窗口 open，checker 在窗口内只记录。缺独立复位相位/脉宽合同及窗口外区分实验，保持
    unconfirmed。下一实验：s0Req 后在时钟沿间施加异步 reset 脉冲并释放，连续采样 s2Resp_valid/payload 区分启动窗口与窗口外陈旧响应。
- id: S-FWD-X16-1
  source: PhysicalStoreQueue/ForwardModule.sv
  line: 1502
  hypothesis: forward 响应的 s2FinalMask/s2FinalData 仅取低 128 bit（移位后截断，1452、1502、11033-11047）；当 load 跨 16B 边界（如 size=3 的 8B load
    位于 vaddr[3:0]=12）并命中单条 16B 完整覆盖 store 时，forwardMask 仅覆盖字节 12..15，第二 16B 的字节被截断，而 s2SafeForward=1 使 forwardInvalid=0，消费者可能把不完整转发当作安全完成。
  status: unconfirmed
  evidence: 源码复核 ForwardModule.sv 1405-1502/11033-11047 及 Scala NewStoreQueue.scala 659-666：s2FinalMask 为 31-bit 后只导出低 128-bit，s2SafeForward
    对单匹配 ~s2MultiMatch 恒真，s2FullOverlap 只在 multiMatch 生效；全量 run results/20261226T025412Z-17dee439 的 PSQ-FORWARD-SAFETY 只覆盖非跨16B单匹配与多
    partial/CBO/UQ 样本，未运行跨16B load 查询。缺 LoadUnit 对跨16B load 是否拆成每16B查询/重放的独立合同，无法判定该截断是否在合法查询域外，保持 unconfirmed。下一实验：写入对齐16B
    store，发起 offset=12/size=3 跨16B load 查询，逐字节记录 forwardMask/forwardData/forwardInvalid，并请 LoadUnit/接口负责人确认查询域与重放义务。
- id: S-DEQ-UNCX16-1
  source: PhysicalStoreQueue/DeqModule.sv
  line: 667
  hypothesis: 非 cacheable（NC/MMIO/IO）路径的 toUncacheBuffer 请求只按 vaddr[3] 选 64-bit data/mask 并发出单个请求（656-673、1089-1098），不处理 cross16Byte
    拆分；对跨 16B 的非 cacheable/IO store（如 8B 位于 offset 12），第二 16B 的字节被丢弃且真实 UnalignQueue 第二页项不会被消费；Scala 1471 的 NC cross16B 断言在
    release RTL 已删除。
  status: unconfirmed
  evidence: 源码复核 DeqModule.sv 656-673 的单请求仅按 vaddr[3] 选 64-bit 半区、无 cross16Byte 拆分分支；Scala NewStoreQueue.scala 1471 的 NC cross16B
    断言在 debugEn XSError 块内且 release RTL 已移除。全量 run results/20261226T025412Z-17dee439 的 PSQ-STAGE-MEMTYPE 与 test_scenario_psq_stage_unpaired_lane1_and_device_nc_candidate
    仅覆盖 size=3 offset 0，不含 NC/IO 跨16B。producer 是否禁止非 cacheable/IO store 跨16B 缺独立合同，保持 unconfirmed。下一实验：按合法 S1/S2 流程构造 MemoryPbmtNc/DevicePbmtIo
    8B at offset12（先 !isLastRequest 再 isLastRequest，isUnalign=1、cross16Byte=1），比较 toUncacheBuffer req 次数/data/mask 与独立8字节预期并检查
    UQ 第二页占用。
- id: S-PSQ-STARE-1
  source: PhysicalStoreQueue/PhysicalStoreQueue.sv
  line: 7679
  hypothesis: S1→S2 配对寄存器 staReValidVec_REG（128 bit）在无 reset 的 always @(posedge clock) 块（4612-7966）中更新，异步 reset 块 9074-9757
    未包含它；在有效非 tlbMiss STA S1 之后施加不跨时钟沿的异步 reset，释放后该寄存器可能仍为 1，使陈旧 S2 对已复位槽更新 memoryType/prefetch/hasException/waitStoreS2（虽
    addrValid/dataValid 保持 0）。
  status: unconfirmed
  evidence: 源码复核 PhysicalStoreQueue.sv 7679 起的 staReValidVec_REG 更新位于无 reset 的 always @(posedge clock) 块（4612-7966），9074-9757
    异步复位块未列入；跨时钟沿复位的下一沿会重新从输入 valid 更新该寄存器，仅零沿脉冲/特定相位可能保留陈旧配对。全量 run results/20261226T025412Z-17dee439 的 test_scenario_psq_reset_inflight
    与 test_reset_idle_and_minimal_aligned_store_completes PASS，但未覆盖零沿脉冲后同槽新事务/属性观察；缺复位脉冲与 S1/S2 相位合同及可观察后果，保持 unconfirmed。下一实验：在时钟沿间施加异步
    reset 脉冲并释放，随后同槽新事务与 forward/异常输出检查 memoryType/prefetch/hasException/waitStoreS2 是否受陈旧 S2 影响。
- id: S-PSQ-RSTOUT-1
  source: PhysicalStoreQueue/PhysicalStoreQueue.sv
  line: 15935
  hypothesis: allowEnqueue_REG（7675 行更新，驱动 15935 行 io_full）与 physicalQueueUpper_*（7676-7678 行更新，驱动 io_physicalUpperSqIdx）不在异步复位块中；复位释放后首拍
    io_full/io_physicalUpperSqIdx 可能保持复位前的满/上界值，且 physicalQueueUpper 参与 forward 窗口、commit 边界与 redirectNeedClean，首拍事务可能观察到陈旧状态。
  status: unconfirmed
  evidence: 源码复核 allowEnqueue_REG/physicalQueueUpper_* 在 PhysicalStoreQueue.sv 7675-7678 的 always @(posedge clock) 更新而未列入
    9074-9757 异步复位块，io_full=allowEnqueue_REG>8'h80（15935）；设计规格 PSQ-RESET-001 已将首个空时钟前 RegNext 派生产出一拍启动未知窗口列为 open。全量 run results/20261226T025412Z-17dee439
    的 test_reset_idle_and_minimal_aligned_store_completes 与 test_scenario_psq_reset_inflight PASS，使用多拍复位并检查 reset_idle/空队列，未覆盖复位前满/非零上界后释放首拍采样。缺独立复位后首拍确定值合同，保持
    unconfirmed。下一实验：复位前推队列到满或非零 deqPtr，复位释放后首拍采样 io_full/physicalUpperSqIdx，并做合法首拍写入/forward 对照。
- id: S-UQ-ENQ-1
  source: PhysicalStoreQueue/UnalignQueue.sv
  line: 137
  hypothesis: UnalignQueue 两个 fromStaS1 端口的 ready 仅要求各自 sqIdx 等于 addrReadyPtr；若同拍两 lane 携带相同 sqIdx 且 valid=1，canEnq_0/canEnq_1
    同时为 1，137-147 行将两 lane 的 paddrHigh/sqIdx 按位 OR 合并为一个入队 payload，而 doEnq 仅单 bit 且 enqPtr 只加 1，导致一次入队丢失且 payload 被破坏。
  status: out-of-domain
  evidence: 合法输入域外：设计规格 PSQ-WRITE-001 明确规定同类端口不得同拍写同一槽，UnalignQueue 两 fromStaS1 lane 对应两条独立 store 请求，同拍相同 sqIdx 等于同槽双写，不在合法
    producer 域内；事务 API ut_project/env/__init__.py 980-989 在驱动前对同拍两 lane 相同 sqIdx 抛出 TransactionSequenceError 拒绝，与 STA/STD
    同槽互斥一致。承接方：StoreUnit/上层发行账本保证两 lane 不同 sqIdx；若未来上层集成确认允许同拍同 sqIdx，则重开并定向验证 OR 合并、ready 与 enqPtr 仅+1 的行为。
- id: S-PSQ-CANCEL-1
  source: PhysicalStoreQueue/PhysicalStoreQueue.sv
  line: 9783
  hypothesis: needCancel 仅清 addrValid/dataValid/hasException（9763-9782），不清 committed 与 handleFinish（9783-9792 无 needCancel
    项）；若 redirect 取消一个已 committed 槽（redirect 早于 commitPtr 或 committed 槽位于 keep range 外），该槽仍保持 committed=1，且若存在陈旧 handleFinish=1
    可满足 DeqModule deqMask 条件被释放，而写出路径可能已无有效数据。
  status: unconfirmed
  evidence: 源码复核 PhysicalStoreQueue.sv 9759-9828：needCancel 只清 addrValid/dataValid/hasException，committed（9783-9786）与 handleFinish（9787-9792）未受
    needCancel 门控；全量 run results/20261226T025412Z-17dee439 的 tests/test_scenario_templates.py::test_scenario_psq_recover_redirect_committed_outside_keep_range
    PASS，已构造 3 个 committed 槽后 redirectPtr=2 取消 slot2（valid 位清零、slot0/1 保留完成）并允许 slot2 仍写出（记录 len(observed) in (2,3)）。设计规格
    PSQ-RECOVER-001 将 committed 槽位于 redirect keepRange 外是否保留/写出列为 inferred/open，且未覆盖 committed 槽带陈旧 handleFinish=1 的组合，保持
    unconfirmed。下一实验：构造 committed 槽且带陈旧 handleFinish=1 的合法历史，redirect 取消后逐拍检查 deqMask/sqDeq 是否提前释放，并请设计负责人确认 redirect 与 commitPtr
    合法关系及 committed 取消例外规则。
sources:
- path: PhysicalStoreQueue/PhysicalStoreQueue.sv
  review: 逐项核对真实生成 RTL：端口声明（120 输入/333 输出；无 wfi、sbufferCtrl physicalStoreQueueFull、Uncache resp denied/corrupt 与 idResp 身份字段，vecInactive
    在 DeqModule 例化处 tie 0）；异步复位块 9074-9757 清 ctrlEntries 控制位、deq/rdata/commit/addrReady/dataReady 指针、输入寄存，但 allowEnqueue_REG/physicalQueueUpper/staReValidVec_REG/io_sqDeq_valid_REG
    不在该复位块；STA/STD 双 lane 写入与槽选择 4613-4648、2546-4194、9760-9797；redirectNeedClean 与 keep-range 取消 2530-2544；commit 前缀与 committed
    更新 8314-8359、9000-9013、9783-9792；ready 位图/前缀指针/物理上界 4545-4556、8176-8234、12277-12533；sqDeq/empty/full 输出 15934-16077。候选
    S-PSQ-STARE-1、S-PSQ-RSTOUT-1、S-PSQ-CANCEL-1。
- path: PhysicalStoreQueue/DeqModule.sv
  review: 逐项核对真实生成 RTL：outData/outMask 旋转与跨 16B 掩码 180-290、493-637；cboState/uncacheState 状态转移 311-446；错误锁存与 writeBack 415-424、680-699；sbufferCreditCount
    与 deqMask 前缀信用门控 344-364、447-454；rdataPtrMoveCnt 708-718；UnalignQueue 消费 ready 720-723；toSbufferValid_0/1 330-341；uncache
    请求数据/地址选择 656-673。候选 S-DEQ-WBERR-1、S-DEQ-UQPAIR-1、S-DEQ-UNCX16-1。
- path: PhysicalStoreQueue/EnterSbufferQueue.sv
  review: 逐项核对真实生成 RTL：2 槽队列 allocated/enqPtr/deqPtr 更新 164-201；入队 ready 与同拍出队复用 109-123；输出端口 valid 与 payload 选择 124-125、267-294；entries
    写入优先级与 deqPtrMove 130-162；empty 295-296。发现端口 1 valid/fire 未受端口 0 fire 约束（S-ESB-PORT1-1）。
- path: PhysicalStoreQueue/UnalignQueue.sv
  review: 逐项核对真实生成 RTL：ready 条件 126-135；双 lane 入队 payload Mux/OR 与写槽 136-160；needCancel 与 redirect 回退 enqPtr 110-121、178-193；deq/forward
    输出 239-257；复位与 allocated 168-195。发现双 lane 同 sqIdx 入队合并 payload 且仅推进一次指针（S-UQ-ENQ-1，合法性待确认）。
- path: PhysicalStoreQueue/ForwardModule.sv
  review: 逐项核对真实生成 RTL：3 lane S0/S1/S2 流水与年龄掩码 2497-2818；S1 重叠/VA 匹配与最年轻选择 9180-9479；S2 PA CAM 与 matchInvalid 1040-1519、11049-11073；s2FinalData/s2FinalMask
    移位与 16B 截断 1405-1502、11033-11047；模块无 reset（8803-10838）。候选 S-FWD-RESET-1、S-FWD-X16-1。
- path: PhysicalStoreQueue/NewStoreQueue.scala
  review: 作为参考源逐项对照生成 RTL：SqPtr/UqPtr/DataQueuePtr 定义；ForwardModule S0/S1/S2 与 VA/PA CAM；EnterSbufferQueue 2 槽顺序队列；DeqModule
    CBO/Uncache FSM、错误锁存、sbuffer credit/deqMask、handleFinish；UnalignQueue 入队/取消；PhysicalStoreQueue 顶层复位、commit、ready、redirect
    与输出。确认生成 RTL 的 XOR 指针比较式等价于循环指针比较，byteMask/CalculateSelectMask 与 Deq 旋转语义一致，并确认若干 RTL 风险在 Scala 同源存在。本参考源候选对应生成 RTL 行号，不单独设候选。
```

## 逐源审阅摘要

本次按 input_inventory 的 6 份已盘点来源逐文件阅读真实 RTL（5 份生成 SV 与 NewStoreQueue.scala 参考源），对照 ut_project/docs/spec/design/PhysicalStoreQueue.md 的接口/复位/写入/阶段/就绪/许可/字节/转发/出队/特殊/恢复/容量/观察表检查控制、状态、位宽、时序与并发。static_bug_validation 阶段已逐项复核 10 个候选：S-DEQ-WBERR-1 与 S-ESB-PORT1-1 通过合法定向用例获得同轮失败原件并发布 CASE（因 derive 下独立 requirement 仍为 inferred/open，保持 unconfirmed 而非 rtl）；S-UQ-ENQ-1 判定 out-of-domain；其余候选保留 unconfirmed 并写明缺失依据/下一实验。未删除候选、未放宽判据。

### 观察点三向核对（observation-precision）

- 端口实际导出与设计规格 OBS 表一致：无 io_wfi（OBS-04），无 io_sbufferCtrl_req_physicalStoreQueueFull（OBS-03），Uncache resp 仅有 valid、idResp 仅有 valid/is2lq（OBS-01/02），无 forward s1Resp（OBS-07），debug/diffStore 被裁剪且 perf 无功能义务（OBS-06），vecInactive 在 PhysicalStoreQueue.sv:15786-15799 tie 0（OBS-05）。
- 有意义字段全宽导出：writeToSbuffer/toUncache/toDCache 的 48b/64b 地址、forward 3 lane 16×8b data+16b mask、SqPtr 双 flag+6b value、physicalUpper/sqDeqPtr/sqDeq、exceptionInfo 的 robIdx/exceptionVec_19_7/vaddr/isHyper 均可观察。
- 缺失/裁剪字段未被伪造成动态检查点；候选实验只驱动真实导出输入并观察真实输出。

### 关键核对结论

- 指针比较：生成 RTL 的 first_flag ^ other_first_flag ^ (7bit 比较) 形式与 Scala 循环指针比较等价（距离 <128 时）；byteMask 为 offset-free 低位掩码，DeqModule 通过 rotateByteRight(-vaddr[3:0]) 对齐，跨 16B 首末段 mask/地址与 Scala 一致。
- 历史已知风险在静态源码中仍可定位：DeqModule 写回背压清错误（S-DEQ-WBERR-1，已由定向用例复现）、ESB 端口 1 未受端口 0 fire 约束（S-ESB-PORT1-1，已由定向用例复现）、UQ ready 仅比较 deqPtrExt_0（S-DEQ-UQPAIR-1）、Forward 无复位与 16B 截断（S-FWD-RESET-1、S-FWD-X16-1）、非 cacheable 跨 16B 单请求（S-DEQ-UNCX16-1）、S1/S2 配对寄存器与派生产出未复位（S-PSQ-STARE-1、S-PSQ-RSTOUT-1）。
- 历史 DEQ-FINISH-ORDER-001 的当前 RTL 已存在按 deqReady 连续前缀的 deqMask 与按 deqPtr 槽取 handleFinish 的门控，但仍需动态混合队列实验确认；未在静态阶段宣称已修复。

## 后续实验

已执行的定向实验：S-DEQ-WBERR-1（run results/20261226T030446Z-60eb3236，nodeid tests/test_scenario_templates.py::test_static_s_deq_wberr_cbo_writeback_hold_error_bits，原始 FAIL/ERROR，波形 waveforms/main/dut-0.fst 窗口[27,33]）与 S-ESB-PORT1-1（同 run，nodeid tests/test_scenario_templates.py::test_static_s_esb_port1_ready_without_port0，原始 FAIL，波形 waveforms/main/dut-1.fst 窗口[29,33]），均已按 guide_doc/ut_results.md 发布 CASE（BUG-001-CASE-001、BUG-002-CASE-001）。其余候选的下一实验按 evidence 字段执行；其中 S-FWD-RESET-1/S-PSQ-STARE-1/S-PSQ-RSTOUT-1 需先确认复位脉冲与启动窗口合同，S-FWD-X16-1/S-DEQ-UNCX16-1 需确认 LoadUnit/StoreUnit 合法查询/producer 域，S-DEQ-UQPAIR-1 需提供独立 UQ 占用账本，S-PSQ-CANCEL-1 需先确认 redirect 与 commitPtr 合法关系及 committed 取消例外规则。S-UQ-ENQ-1 已按非法同槽双写转 out-of-domain 并写明 StoreUnit 承接。
