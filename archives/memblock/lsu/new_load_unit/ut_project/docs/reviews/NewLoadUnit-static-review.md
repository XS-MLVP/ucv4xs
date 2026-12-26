
# NewLoadUnit static_review

## 动态复核摘要

本阶段复用当前签名全量运行 `results/20261226T071404Z-37735231`（56 PASS / 0 FAIL / 0 uncertain；49 个功能节点与 7 个环境自检）作为现有原件，不重复仿真。22 条候选中 3 条因触发位于非法输入域或集成层而标为 `out-of-domain`（S2-TLD-ASSERT-1、S1-TLB-RESP-1、MB-PREFETCH-OBS-1）；其余 19 条保留 `unconfirmed`。其中 S2-HWPF-MISS-1、S2-MATCHINV-CAUSE-1、S2-PREFETCH-WB-1、S0-LDIN-FUOPTYPE-1、S0-REPLAY-PFTCOH-1、S0-ARB-NOQUERY-1、S3-VEC-PDEST-1、S3-LQ-CAUSE-7-12-1、S3-V0WIDTH-1、S1-KILL-DELAY-1、S1-PMPADDR-1 已在该全量中有同轮真实 nodeid 动态观察，但独立 requirement 或消费者合同仍为 open；未动态覆盖触发条件的 S3-KILL-WB-1、S3-EXC-ISHYPER-1、S1-FULLVA-NOQUERY-1、S1-TAIL-MASK-1（仅生成式 mask 路径）、S2-FWD-VALID-1、S2-NUKE-QUERY-KILL-1、S3-LASTBEAT-1、MEMTRIG-CHAIN-1 在各自 evidence 中写明缺失证据与下一实验。没有把静态怀疑标为 `rtl`，也没有产生新的失败节点。

```yaml
kind: static_review
dut: "NewLoadUnit"
candidates:
- id: S3-KILL-WB-1
  source: NewLoadUnit/LoadUnitS3.sv
  line: 549
  hypothesis: >-
    S3 的 redirect 匹配 _kill_T_6 只门控 pipeOutValid 与 fastReplay_valid，ldoutValid/lqWrite_valid/exceptionInfo_valid/intRf/fpRf/vecRf
    写回与 rollback 未门控 kill；匹配 redirect 的在途 beat 在 S3 仍可能写回/LQ 写/异常/唤醒，与设计规格 R-KILL-01/C-KILL-01 期望冲突。
  trigger: >-
    beat 位于 S3 拍且 S1/S2 未 kill，TLB hit/DCache 数据使 shouldWriteback=1，同拍 io_redirect_valid=1 且 robIdx 比较匹配。
  status: unconfirmed
  evidence: >-
    当前全量 results/20261226T071404Z-37735231（56 PASS/0 FAIL）中 S-KILL-01-BASIC
    （tests/test_scenario_templates.py::test_template_s_kill_01_basic）的 S3 段只在写回完成后的下一拍施加 redirect（test_scenario_templates.py:2861-2881），
    未在 beat 位于 S3 拍施加匹配 redirect，因此本候选触发条件尚未动态执行。静态复核 LoadUnitS3.sv:438-445,549,821-849,1000-1013 与
    NewLoadUnit.sv:2019-2025,2718-2814 确认 ldoutValid/lqWrite_valid/exceptionInfo_valid/rollback 及 RF valid 不受 _kill_T_6 门控；
    R-KILL-01 basis=inferred，其 next_action 明确待 owner 确认 S3 kill 后是否保留 rollback/写回，缺少独立要求合同。下一实验：在合法 beat 位于 S3 拍时驱动匹配
    robIdx redirect，采样 io_ldout_toRob_valid/io_lqWrite_valid/io_exceptionInfo_valid/io_rollback_valid 及 io_ldout_toIntRf_valid，并与不匹配 redirect
    成对对照；取得 owner 对 R-KILL-01 S3 kill 语义的确认后再判定 rtl。
- id: S3-EXC-ISHYPER-1
  source: NewLoadUnit/LoadUnitS3.sv
  line: 1032
  hypothesis: >-
    合并 head/tail 异常时 exceptionInfo 的 vaddr/gpaddr/vaNeedExt/isForVSnonLeafPTE 按 _exceptionVec_WIRE_0 选 head，而 isHyper
    恒取 tail 的 pipeIn tlbException_isHyper；head 异常与 tail isHyper 不同时 exceptionInfo.isHyper 与所选异常源不一致。
  trigger: >-
    跨 16B 未对齐 head/tail 合法流水，head 在 S4 携带异常且 isHyper=1，tail 在 S3 拍 isHyper=0（或反向），无 redirect kill。
  status: unconfirmed
  evidence: >-
    静态复核 LoadUnitS3.sv:1017-1034 与 NewLoadUnit.scala:1726 确认 exceptionFullva/exceptionGpaddr/exceptionIsForVSnonLeafPTE 与
    vaNeedExt 按 _exceptionVec_WIRE_0 选 head，而第 1032 行 isHyper 固定取 io_pipeIn_bits_tlbException_isHyper（tail）。当前全量
    results/20261226T071404Z-37735231 中 S-TAIL-01（tests/test_scenario_templates.py::test_template_s_tail_01）执行了跨 16B head 携带 cause_3 与 tail
    合并，但未设置/断言 isHyper，也未构造 head 异常与 tail isHyper 不同的组合；其余全量节点未断言 io_exceptionInfo_bits_isHyper。缺少独立异常字段合并合同
    （R-TLB-01/R-TAIL-01 均 inferred）。下一实验：构造合法跨 bank head/tail，在 S1 给 head TLB fault 使 head 带异常，成对设置 tail isHyper 0/1，
    比较 io_exceptionInfo_bits_vaddr/gpaddr/vaNeedExt/isForVSnonLeafPTE 与 io_exceptionInfo_bits_isHyper。
- id: S1-FULLVA-NOQUERY-1
  source: NewLoadUnit/LoadUnitS1.sv
  line: 522
  hypothesis: >-
    S1 无条件将 pipeOutBits_fullva 赋值为 io_tlbResp_bits_fullva；noQuery beat（uncacheReplay 或 ldin fuOpType=1）在 TLB 不响应/未驱动
    fullva 时会把 0 或陈旧值传播到 S2/S3 的 lqWrite.fullva 与 exceptionInfo.vaddr，而非保留 pipeIn fullva。
  trigger: >-
    noQuery=1 的 beat 位于 S1 拍，io_tlb_resp_valid=0 且 io_tlb_resp_bits_fullva=0，输入 fullva 非零；后续到 S3 观察
    io_lqWrite_bits_fullva/io_exceptionInfo_bits_vaddr。
  status: unconfirmed
  evidence: >-
    静态复核 LoadUnitS1.sv:522 与 NewLoadUnit.scala:629,727 确认 pipeOutBits_fullva 无条件取 io_tlbResp_bits_fullva。当前全量
    results/20261226T071404Z-37735231 中 S-TLB-01-NOQUERY（tests/test_scenario_templates.py::test_template_s_tlb_01_noquery）对 noQuery replay
    断言了 paddr/pmp_addr/dup 与写回身份，但未断言 io_lqWrite_bits_fullva 或 io_exceptionInfo_bits_vaddr；S-S0-02-ADDR
    （tests/test_scenario_templates.py::test_template_s_s0_02_addr）已记录跨 bank 合并 fullva=0 的 open merge gap（test_scenario_templates.py:898-901），
    但该路径不是 noQuery。缺少 noQuery 下 fullva 独立来源合同（R-TLB-01 inferred）。下一实验：在 S1 拍对 noQuery beat 成对设置
    io_tlb_resp_bits_fullva=输入 fullva 与 0（含 tlb_resp_valid=0/1），保持输入 fullva 非零，比较 S3 io_lqWrite_bits_fullva 与
    io_exceptionInfo_bits_vaddr。
- id: S1-PMPADDR-1
  source: NewLoadUnit/LoadUnitS1.sv
  line: 813
  hypothesis: >-
    io_tlbPAddr 恒等于 noQueryPAddr（uncacheBypassResp_valid?paddr:pipeIn.paddr），顶层 NewLoadUnit.sv:1630 接到 io_tlb_req_bits_pmp_addr；正常
    TLB hit 的 ldin/replay 的 pipeIn.paddr 为 0，pmp_addr 输出为 0 而非 paddr_0/paddr_1，PMP 地址检查可能使用错误地址。
  trigger: >-
    合法 ldin 或 replay 且 noQuery=0、uncacheBypassResp_valid=0，在 S1 拍给 TLB hit 响应；观察 io_tlb_req_bits_pmp_addr 与
    io_dcache_s1_paddr_dup_lsu/dcache。
  status: unconfirmed
  evidence: >-
    静态复核 LoadUnitS1.sv:368-370,759-760,813 与顶层 NewLoadUnit.sv:1630 确认 io_tlbPAddr=noQueryPAddr 并接至 io_tlb_req_bits_pmp_addr。当前全量
    results/20261226T071404Z-37735231 中 S-TLB-01-NOQUERY（tests/test_scenario_templates.py::test_template_s_tlb_01_noquery）动态断言 noQuery 路径
    pmp_addr=0（bypass invalid）、0x2222（bypass valid）与 0x33334444（replay noQuery），与 noQueryPAddr 一致；S-TLB-01-HIT
    （tests/test_scenario_templates.py::test_template_s_tlb_01_hit）驱动 TLB hit paddr_0=0x12345670/paddr_1=0x00ABCDEF，但只断言 paddr_dup 与 lqWrite
    paddr/fullva，未断言正常 hit 路径 pmp_addr。OBS-10 与 R-TLB-01 的 pmp_addr 语义仍 open。下一实验：驱动合法 ldin+TLB hit（paddr_0/1 非零），
    记录 io_tlb_req_bits_pmp_addr 与 paddr_0/paddr_1/dup，并取得 TLB/PMP 消费者合同确认 pmp_addr 是否应等于 paddr。
- id: S0-LDIN-FUOPTYPE-1
  source: NewLoadUnit/LoadUnitS0.sv
  line: 841
  hypothesis: >-
    ldin 的 accessType.instrType=fuOpType[0]?3'h4:3'h1、noQuery=(fuOpType==12'h1)、pftCoh=(fuOpType==12'h5)、size=fuOpType[3:1]
    完全由 RTL 位解码，合法 producer 编码合同未提供；若合法 fuOpType 中 bit0=1 或等于 1/5，会被误分类为 prefetch/noQuery 并抑制 DCache 请求或跳过 TLB。
  trigger: >-
    向 io_ldin 送 fuOpType=12'h1、12'h5 或任意奇数且 io_dcache_req_ready=1 的候选合法 load；观察 io_dcache_req_valid、io_tlb_req_bits_no_translate、io_lqWrite_valid
    与写回。
  status: unconfirmed
  evidence: >-
    静态复核 LoadUnitS0.sv:369,841-843,871-874 与 NewLoadUnit.scala:188-212 确认 ldin 的 accessType/noQuery/pftCoh/size 完全由 fuOpType 位解码。当前全量
    results/20261226T071404Z-37735231 已动态观察 fuOpType=1/5：S-TLB-01-NOQUERY
    （tests/test_scenario_templates.py::test_template_s_tlb_01_noquery）驱动 fuOpType=1 进入 noQuery 路径（pmp_addr/dup 按 noQueryPAddr、S2 后无 lqWrite）；
    S-S0-03-REQ（tests/test_scenario_templates.py::test_template_s_s0_03_req）case2/3 观察 fuOpType=1 抑制 DCache/无 lrq/wakeup、fuOpType=5 产生
    io_dcache_req_bits_cmd=3 且不抑制 DCache、无写回；S-PREFETCH-01-SW（tests/test_scenario_templates.py::test_template_s_prefetch_01_sw）
    观察 fuOpType=1 置 io_swInstrPrefetch_valid=1、fuOpType=5 置 hint/train，两者均被 S2 抑制写回。缺少 producer 合法 fuOpType/size 编码合同
    （R-S0-02/R-PORT-03 open），无法确认这些取值是否合法 load，故不能判定 rtl。下一实验：按 producer 合同枚举合法 fuOpType/size，成对比较 bit0=0/1、值 1/5
    与其它值下的 DCache/TLB 请求与写回。
- id: S1-TAIL-MASK-1
  source: NewLoadUnit/LoadUnitS1.sv
  line: 868
  hypothesis: >-
    unalignTail mask 由 vaddr 与 fuOpType/size 重新生成（genVWmask128>>16）而非由 head 的 pipeIn mask 派生；对 replay 输入的 mask 与生成式不一致时，tail
    覆盖字节与 head 请求 mask 不匹配。
  trigger: >-
    高优先级 replay 输入跨 16B bank（vaddr[3:0]+size>16）且 replay_bits_mask 不等于 genVWmask128(vaddr,size) 的候选组合；tail 注入后观察
    io_lqWrite_bits_mask、数据合并与写回。
  status: unconfirmed
  evidence: >-
    静态复核 LoadUnitS1.sv:377-386,866-868 与 NewLoadUnit.scala:676 确认 io_unalignTail_bits_mask 由 fuOpType[3:1]/[3] 与 vaddr[3:0] 重新生成
    （_unalignTail_mask_T_21[30:16]），未引用 pipeIn mask。当前全量 results/20261226T071404Z-37735231 中 S-TAIL-01
    （tests/test_scenario_templates.py::test_template_s_tail_01）与 S-S0-02-ADDR（tests/test_scenario_templates.py::test_template_s_s0_02_addr）
    动态覆盖跨 16B head/tail 与生成式 mask（如 head mask 0x8000），但未构造 replay_bits_mask 与生成式不一致的合法 replay 组合。缺少 replay producer
    mask 合同（R-TAIL-01/R-REPLAY-01 inferred）。下一实验：构造合法 replay 跨 bank，成对设置 replay_bits_mask 与 genVWmask128(vaddr,size) 一致/不一致，
    比较 tail 的 io_lqWrite_bits_mask 与合并数据字节。
- id: S2-FWD-VALID-1
  source: NewLoadUnit/LoadUnitDataPath.sv
  line: 331
  hypothesis: >-
    DataPath 合并 SQ/Sbuffer/uncache forward 时仅按 mask（uncache 还按 isNCReplay）选字节，未用对应 s2*ForwardResp.valid 门控；若 producer
    在 valid=0 时驱动非零 forwardMask/forwardData，会错误覆盖写回数据；S2 fullForward 也直接 OR 未门控 mask。
  trigger: >-
    beat 位于 S2 拍，令 sqForwardResp_valid=0 但 sqForwardResp_bits_forwardMask 非零、forwardData 为可区分模式，DCache 数据为另一模式；观察 io_ldout_toIntRf_bits_data
    与 io_lqWrite_bits_vaddr/mask。
  status: unconfirmed
  evidence: >-
    静态复核 LoadUnitDataPath.sv:331-361,377-568 与 LoadUnitS2.sv:453-519 确认 SQ/Sbuffer/uncache/MSHR 的 forwardMask 选通未按对应 valid 门控
    （仅 TLD 路径使用 io_s2TLDForwardResp_valid），fullForward 也直接 OR 未门控 mask。当前全量 results/20261226T071404Z-37735231 中
    S-FWD-01-FORWARD（tests/test_scenario_templates.py::test_template_s_fwd_01_forward）case C 只驱动 io_sqForward_s2Resp_valid=0 且 payload 默认全 0
    （test_scenario_templates.py:3823-3826），未触发 valid=0 且 mask/data 非零条件；其余 forward 用例均 valid=1。缺少 forward producer 在 valid=0 时
    payload 合法域/无关值合同（R-FWD-01/R-PORT-03 open）。下一实验：先由 owner 确认 valid=0 时 mask/data 是否允许非零；再成对驱动 valid=0+非零 mask/data
    与 valid=1 对照，观察 io_ldout_toIntRf_bits_data、io_lqWrite_bits_vaddr/mask 与 fullForward/needDCacheAccess 后果。
- id: S2-NUKE-QUERY-KILL-1
  source: NewLoadUnit/LoadUnitS2.sv
  line: 670
  hypothesis: >-
    S2 的 rar/raw nuke 查询 valid 未受 redirect kill 门控；S2 被 redirect 取消的 beat 仍向 LQ 发 rar/raw 查询，且其 pipeOutValid 被清
    0 不会进入 S3 产生 revokeLastCycle/LastLastCycle，可能留下未撤销查询或错误 nack。
  trigger: >-
    beat 位于 S2 拍且 pipeIn_valid=1、非 MMIO/non-prefetch/non-cause_11，同时 io_redirect_valid=1 且 robIdx 比较匹配；观察 io_rarNukeQuery_req_valid、io_rawNukeQuery_req_valid
    与后续 revoke 输出。
  status: unconfirmed
  evidence: >-
    静态复核 LoadUnitS2.sv:669-671,1092,1101 与 NewLoadUnit.scala:1103-1104,1231-1234 确认 rar/raw nuke 查询 valid 表达式未包含 redirect kill 项。当前全量
    results/20261226T071404Z-37735231 中 S-NUKE-01-QUERY（tests/test_scenario_templates.py::test_template_s_nuke_01_query）动态检查查询字段、
    S3 rollback/revoke 与 matchInvalid/exception 组合，但未同时施加 S2 匹配 redirect，故触发条件未执行。缺少 LQRAR/LQRAW 查询/撤销合同
    （R-NUKE-01/R-KILL-01 inferred）以判定残留查询或错误 nack 的影响。下一实验：对合法 beat 在 S2 拍成对施加匹配/不匹配 redirect，采样
    io_rarNukeQuery_req_valid/io_rawNukeQuery_req_valid 与后续 S3 revokeLastCycle/revokeLastLastCycle，并结合 LQRAR/LQRAW 合同判定。
- id: S2-HWPF-MISS-1
  source: NewLoadUnit/LoadUnitS2.sv
  line: 865
  hypothesis: >-
    S2 perf_3（顶层 io_perf_7_value 源）事件为 pipeIn_valid&isHwPrefetch&~kill&cause_6，而 cause_6 受 troubleMaker=~instrType[2]&~(exception|isMMIOReplay)
    门控；isHwPrefetch 要求 instrType[2]=1，故 cause_6 恒 0，硬件预取 miss 性能事件恒 0。
  trigger: >-
    送 instrType[2]=1 且 pftType[1]=0（候选硬件预取，经 replay 输入或端口压力）且 dcacheResp_miss=1 的 beat 走 S2，观察 io_perf_7_value 延迟增量；同时核对
    io_prefetchTrain_bits_isHwPrefetch。
  status: unconfirmed
  evidence: >-
    静态复核 LoadUnitS2.sv:548-549,572-574,716-717,859-866 与 NewLoadUnit.scala:1075,1135,1299 确认 cause_6 依赖 troubleMaker（含 ~instrType[2]），
    与 isHwPrefetch 所需 instrType[2]=1 互斥，故 perf_3/io_perf_7 事件恒 0。当前全量 results/20261226T071404Z-37735231 中 S-PERF-01-PERF
    （tests/test_scenario_templates.py::test_template_s_perf_01_perf）case4 动态驱动 replay access_instr_type=4 且 dcache miss=1，观察 io_perf_6 脉冲而
    io_perf_7_value 在所有快照为 0，同时 S2 后无写回；与静态推导一致。缺少 8 个性能计数器事件定义合同及 OBS-1 硬件预取入口限制
    （R-PERF-01 inferred，历史 LSU-HWPF-MISS-001 open），当前端口面无可使 perf_7=1 的合法可达路径。下一实验：owner 提供 perf_7 事件定义并确认
    LSU-HWPF-MISS-001 是否要求修正事件条件或补充入口。
- id: S2-MATCHINV-CAUSE-1
  source: NewLoadUnit/LoadUnitS2.sv
  line: 844
  hypothesis: >-
    matchInvalid 只写入 pipeOut.matchInvalid 并触发 S3 rollback level=1，未进入任何 cause 位/causeOrR；若消费者或历史问题 LSU-MATCHINV-CAUSE-001
    要求 matchInvalid 归因到 cause/rep_info，则当前 RTL 缺失该编码。
  trigger: >-
    S2 拍令 sqForwardResp_valid=1&matchInvalid=1，其它 cause 条件为 0 且无异常；观察 S3 io_rollback_valid/level 与 io_lqWrite_bits_rep_info_need_rep/cause_0..12。
  status: unconfirmed
  evidence: >-
    静态复核 LoadUnitS2.sv:687-690,844 与 LoadUnitS3.sv:540-542,1000-1008 确认 matchInvalid 仅进入 io_rollback_valid/level，不进入 lqWriteCauseOH_enc 或
    causeOrR。当前全量 results/20261226T071404Z-37735231 中 S-WB-01-EXC
    （tests/test_scenario_templates.py::test_template_s_wb_01_exc）case3 动态断言 SQ matchInvalid=1 时 io_rollback_valid=1/level=1，而
    io_lqWrite_bits_rep_info_need_rep=0 且 cause_0..12 全 0；S-FWD-01-ROLLBACK（tests/test_scenario_templates.py::test_template_s_fwd_01_rollback）
    对 SQ/Sbuffer/uncache matchInvalid 及 nuke 组合重复确认 rollback level=1 与正常写回。缺少消费者/设计合同定义 matchInvalid 是否需要 cause/rep_info
    （R-FWD-01/R-NUKE-02 inferred，历史 LSU-MATCHINV-CAUSE-001 open）。下一实验：owner 确认 matchInvalid 归因要求；当前全量已提供 rollback/cause 的成对观察。
- id: S2-PREFETCH-WB-1
  source: NewLoadUnit/LoadUnitS2.sv
  line: 685
  hypothesis: >-
    S2 pipeOutValid=~(_kill_T_6 | instrType[2])&pipeIn_valid 对所有 instrType[2]（硬件与软件预取）一律抑制进入 S3 写回；设计摘要仅明确硬件预取不写回，verification__README
    保留软件预取写回历史 FAIL 且未归因，软件预取预期写回语义可能不符。
  trigger: >-
    ldin fuOpType=1（软件预取 instrType=4,pftType=3）或 replay instrType=4 且 pftType 字段可区分软/硬件，TLB/DCache 响应合法，无 redirect；观察
    io_ldout_toRob_valid、io_lqWrite_valid、io_exceptionInfo_valid 与 io_swInstrPrefetch_valid。
  status: unconfirmed
  evidence: >-
    静态复核 LoadUnitS2.sv:684-685,716-717,1115-1119 与 NewLoadUnit.scala:903-905,1168,1238-1248 确认 pipeOutValid 对所有 instrType[2] 抑制进入 S3。当前全量
    results/20261226T071404Z-37735231 中 S-PREFETCH-01-HW
    （tests/test_scenario_templates.py::test_template_s_prefetch_01_hw）驱动 replay access_instr_type=4 与 ldin fuOpType=3/5，动态观察
    io_lqWrite_valid/io_ldout_toRob_valid/io_vldout_toRob_valid/io_exceptionInfo_valid 全 0 且 ldin hint/train 置位；
    S-PREFETCH-01-SW（tests/test_scenario_templates.py::test_template_s_prefetch_01_sw）驱动 ldin fuOpType=1/5，观察 swInstrPrefetch/hint/train 与
    同样 S2 后无写回。R-PREFETCH-01 basis=open，verification__README.md:86-88 的软件预取写回历史 FAIL 尚未归因，缺少 owner 写回语义合同。下一实验：owner
    明确硬件/软件预取写回语义并归因历史 FAIL；当前动态记录仅证明现行 RTL 行为，不作为 PASS 关闭。
- id: S2-TLD-ASSERT-1
  source: NewLoadUnit/NewLoadUnit.sv
  line: 1123
  hypothesis: >-
    Scala 中 PopCount(tldForwardRespValids)<=1 断言未保留在生成 RTL；NewLoadUnit.sv:1123-1124 仅将两路 tldForward s2Resp valid
    做 OR，denied/corrupt 与 dataPath 数据按位 OR 合并；双路同拍有效时静默产生混合响应，设计规格所述父级断言不可作为 RTL 保护。
  trigger: >-
    同拍令 io_tldForward_0_s2Resp_valid=1 且 io_tldForward_1_s2Resp_valid=1，两路给不同 forwardData/denied/corrupt；观察 S2 合并后的响应与
    S3 写回数据。
  status: out-of-domain
  evidence: >-
    触发条件要求同拍两路 tldForward 响应 valid=1，违反设计规格 R-PORT-03 引用的父级协议约束 PopCount(tldForwardRespValids)<=1
    （NewLoadUnit.scala:2124-2131；NewLoadUnit.sv:1123-1126 仅做 OR 接线），验证规格把 G-PORT tld_forward_valid_count.illegal_multi 登记为非法域。当前全量
    results/20261226T071404Z-37735231 只驱动单路 TLD 响应，无非法双路激励。生成 RTL 未保留 Scala XSError 断言属于父级/提供方协议保护与可观察性缺口；承接范围：tldForward
    producer 与父级断言，验证侧不把非法输入下的位 OR 合并结果当作合法功能反例。下一动作：提供方确认是否在生成 RTL/父级保留该断言并维持单响应合法域约束。
- id: S0-REPLAY-PFTCOH-1
  source: NewLoadUnit/Arbiter7_LoadStageIO.sv
  line: 288
  hypothesis: >-
    Arbiter7 对 replay 高/低优先级 lane（in_1/in_3）没有 pftType/pftCoh 输入，输出 pftType/pftCoh 恒 0；replay 携带的写预取意图（pftCoh=write）在重放时丢失，TLB/DCache
    cmd 变为 read/PFR 而非 write/PFW（历史 LSU-PREFETCH-W-INTENT-001）。
  trigger: >-
    replay 输入 entrance[1]=1（高优先级）或 entrance[1]=0 且获低优先级授予，instrType=3'h4（prefetch）且输入无法携带 pftCoh；观察 io_tlb_req_bits_cmd
    与 io_dcache_req_bits_cmd 是否全为读/PFR 编码。
  status: unconfirmed
  evidence: >-
    静态复核 Arbiter7_LoadStageIO.sv:137-170,280-294 与 LoadUnitS0.sv:714-752,798-838,990,1009-1013 确认 replay lane 无 pftType/pftCoh 输入且输出恒
    0；NewLoadUnit.sv 顶层 io_replay_* 端口亦无 pftCoh/pftType 字段。当前全量 results/20261226T071404Z-37735231 中 S-S0-03-REQ
    （tests/test_scenario_templates.py::test_template_s_s0_03_req）case9 动态驱动 replay access_instr_type=4，观察 pftType 强制 0 下 io_dcache_req_valid=1
    且 S2 后无写回；case3 对 ldin fuOpType=5 断言 io_dcache_req_bits_cmd=3（write-prefetch）且 DCache 未抑制；S-PREFETCH-01-SW
    （tests/test_scenario_templates.py::test_template_s_prefetch_01_sw）记录 ldin fuOpType=5 的 pftCoh=1 分类路径。缺少 replay producer 写预取意图/pftCoh
    合同（R-REPLAY-01/R-PREFETCH-01 inferred，历史 LSU-PREFETCH-W-INTENT-001 open）。下一实验：owner 明确 replay 是否需要携带/重建写预取意图；成对比较 ldin
    fuOpType=5 与同语义 replay 的 io_tlb_req_bits_cmd/io_dcache_req_bits_cmd。
- id: S0-ARB-NOQUERY-1
  source: NewLoadUnit/Arbiter7_LoadStageIO.sv
  line: 619
  hypothesis: >-
    Arbiter7 对 fastReplay lane(in_2) 的 noQuery 输出恒为 1（619-626 行 in_2_valid 直接置 1），且 in_2 paddr 取 fastReplay 输入；若
    fastReplay 来源 beat 需要重新翻译（如页表/PMP 状态变化或 paddr 未确认），将跳过 TLB 检查并使用 S3 快照 paddr。
  trigger: >-
    fastReplay_valid=1 且无 unalignTail/replayHiPrio 竞争，in_2 被授予；观察 pipeOut noQuery=1、S2 tlbAccessResult=3'h1 与后续 NC/MMIO
    分类/paddr 选择。
  status: unconfirmed
  evidence: >-
    静态复核 Arbiter7_LoadStageIO.sv:253-269,615-626 与 LoadUnitS0.sv:753-756 确认 in_2 noQuery 恒 1、paddr 取 fastReplay 输入，S0 TLB
    请求 valid 不含 fastReplay。当前全量 results/20261226T071404Z-37735231 中 S-REPLAY-02-FAST
    （tests/test_scenario_templates.py::test_template_s_replay_02_fast）动态驱动合法 bank-conflict（grant=0/1）与 MSHR nack fastReplay，观察 candidate/grant、
    单次最终 lqWrite 与身份对账，但未在 fastReplay 期间改变 TLB/PMP 响应，也未断言 TLB 请求抑制或写回 paddr。缺少 fastReplay 是否总是已完成翻译/paddr 有效且
    PMP 状态稳定的合同（R-REPLAY-02/R-TLB-01 inferred）。下一实验：owner 确认 fastReplay 重新翻译前提；随后在 fastReplay 期间成对改变 TLB/PMP 响应与
    fastReplay paddr，观察 S2 分类与写回 paddr。
- id: S3-VEC-PDEST-1
  source: NewLoadUnit/LoadUnitS3.sv
  line: 802
  hypothesis: >-
    io_vldS3WakeUp_pdest 仅输出 uop_pdest[6:0]，而 io_vldout_pdest 输出 8 位；若向量发射队列 preg 需要 8 位，pdest[7] 被截断导致唤醒目标错误（OBS-8）。
  trigger: >-
    向量 load（vecWen=1）且 uop_pdest 在 8'h80..8'hFF（bit7=1）走完流水，在 S3 写回拍同时观察 io_vldout_pdest 与 io_vldS3WakeUp_pdest。
  status: unconfirmed
  evidence: >-
    静态复核 LoadUnitS3.sv:802 与 NewLoadUnit.scala:1769 确认 io_vldS3WakeUp_pdest=io_pipeIn_bits_uop_pdest[6:0]。当前全量
    results/20261226T071404Z-37735231 中 S-VEC-01（tests/test_scenario_templates.py::test_template_s_vec_01）动态驱动 vecWen=1 且 pdest=0x8D
    （bit7=1），断言 io_vldout_pdest==0x8D 而 io_vldS3WakeUp_pdest==0x0D（7 位截断）；另一组 pdest=0x7B（bit7=0）通过。OBS-8 与 R-VEC-01 inferred，
    缺少向量发射队列 preg 宽度/唤醒目标消费者合同。下一实验：消费者确认 preg 宽度及 pdest[7] 是否必须传播；再成对 pdest bit7=0/1 比较唤醒目标。
- id: S3-LQ-CAUSE-7-12-1
  source: NewLoadUnit/LoadUnitS3.sv
  line: 586
  hypothesis: >-
    lqWriteCauseOH_enc 仅编码 cause_0..6、8..11，cause_7/cause_12 恒 0，而顶层端口 io_lqWrite_bits_rep_info_cause_7/cause_12
    存在；若 LQ/消费者需要 cause 7/12 语义，对应原因永不置位（OBS-6）。
  trigger: >-
    静态查看 555-590 编码器；动态上任意 cause 输入组合下 cause_7/cause_12 输出恒 0（需 LQ 合同定义期望）。
  status: unconfirmed
  evidence: >-
    静态复核 LoadUnitS3.sv:555-590,940,945 确认 one-hot 编码器仅产生 bit0..6 与 8..11，顶层 cause_7/cause_12 端口存在但恒 0。当前全量
    results/20261226T071404Z-37735231 中 S-FWD-01-CAUSE（tests/test_scenario_templates.py::test_template_s_fwd_01_cause）对 cause_0..11
    触发逐一断言完整 13 位向量，cause_7/cause_12 均为 0；S-WB-01-EXC（tests/test_scenario_templates.py::test_template_s_wb_01_exc）在异常/matchInvalid
    场景断言 cause_0..12 全 0；S-OBS-01-STATIC（tests/test_scenario_templates.py::test_template_s_obs_01_static）静态确认编码器无 13'h80/13'h1000
    且端口存在。OBS-6 open，缺少 LQ 消费者对 cause_7/cause_12 的定义。下一实验：owner 明确 cause 7/12 语义；若有定义则构造触发条件并观察输出，若无定义记录不适用。
- id: S3-LASTBEAT-1
  source: NewLoadUnit/LoadUnitS3.sv
  line: 931
  hypothesis: >-
    io_lqWrite_bits_rep_info_last_beat 取 paddr[5]，隐含 refillBytes=32B；若当前配置 cacheline/refill 宽度不是 32B，last_beat 位选错误。
  trigger: >-
    合法 load 在 S3 写回时改变 paddr[5]（如 paddr[5]=0/1），观察 io_lqWrite_bits_rep_info_last_beat 是否随 paddr[5] 翻转；需 refillBytes
    配置确认。
  status: unconfirmed
  evidence: >-
    静态复核 LoadUnitS3.sv:931 与 NewLoadUnit.scala:1645 确认 last_beat 取 paddr[5]；Scala 源使用 paddr(log2Up(refillBytes))，生成 RTL 的 paddr[5]
    暗示 elaboration 时 log2Up(refillBytes)=5（32B refill），但设计规格 R1 指出 elaboration 配置记录未提供且基线/配置仍 open，不能由 RTL 自证配置。当前全量
    results/20261226T071404Z-37735231 的 S-TLB-01-HIT（paddr=0x12345670，bit5=1）与 S-TLB-01-NOQUERY（paddr=0x1000 bit5=0、0x33334444 bit5=0）等节点驱动了不同
    paddr[5]，但没有任何测试断言 io_lqWrite_bits_rep_info_last_beat。缺少 owner 对 refillBytes/cacheline 配置的确认（R1 open）。下一实验：取得 elaboration
    配置或 owner 确认 refillBytes；再对 paddr[5]=0/1 的合法 load 成对采样 io_lqWrite_bits_rep_info_last_beat。
- id: S1-KILL-DELAY-1
  source: NewLoadUnit/LoadUnitS1.sv
  line: 361
  hypothesis: >-
    S1 kill 表达式中 & io_pipeIn_bits_entrance[0] 因运算符优先级只作用于 redirectNextNext 项，redirectNext（延迟1拍）对所有 entrance 的 beat
    生效；若规格意图为所有延迟 redirect 仅作用于 entrance[0] 的 beat，则延迟1拍 redirect 会误杀 ldin/replay beat。
  trigger: >-
    t0 施加与某 ldin beat（entrance=0x40）匹配的 redirect，t1 该 beat 位于 S1 且 redirect=0；观察 S1 pipeOutValid/后续写回是否被取消；再以 entrance[0]=1
    的 tail 做对照。
  status: unconfirmed
  evidence: >-
    静态复核 LoadUnitS1.sv:342-361 与 NewLoadUnit.scala:604-606 确认 & io_pipeIn_bits_entrance[0] 因 Verilog 优先级仅绑定 redirectNextNext
    项，redirectNext 项对所有 entrance 生效。当前全量 results/20261226T071404Z-37735231 中 S-KILL-01-DELAY
    （tests/test_scenario_templates.py::test_template_s_kill_01_delay）动态驱动 1 拍延迟 redirect 匹配 ldin entrance=0x40（case1）与 replay entrance=0x02
    （case3），观察 io_dcache_s1_kill=1 且无 lqWrite/ldout；2 拍延迟 redirect 对 entrance[0]=0 的 ldin/replay（case2/4）不取消并正常完成一次。设计规格
    R-KILL-01 措辞“仅 entrance[0] 的 beat 受延迟 redirect 影响”对 1 拍延迟路径存在解释歧义，且 entrance[0]=1 正路径未覆盖（测试 docstring 标注 gap）。
    下一实验：owner 明确 1 拍延迟 redirect 是否应受 entrance[0] 门控；补充 entrance[0]=1 unalignTail 合法对照并成对比较延迟 1/2 拍后果。
- id: S1-TLB-RESP-1
  source: NewLoadUnit/LoadUnitS1.sv
  line: 528
  hypothesis: >-
    S1 在 tlbResp_valid=0 且 noQuery=0 时将 tlbAccessResult 置 3'h4（miss）；Scala 中 assert(!(pipeIn.valid && !tlbResp.valid
    && !noQuery)) 未保留在 RTL；若外部 TLB 响应晚到/缺拍，DUT 静默按 miss replay 而非报错。
  trigger: >-
    beat 位于 S1 拍、noQuery=0，保持 io_tlb_resp_valid=0 一拍（合法域外），观察 S2/S3 cause_3 与写回抑制。
  status: out-of-domain
  evidence: >-
    触发条件明确为合法域外：beat 位于 S1 拍且 noQuery=0 时保持 io_tlb_resp_valid=0，违反设计规格 R-PORT-03/R-TLB-01 的合法外部响应相位“TLB 响应须在 beat
    位于 S1 的拍给出”（R-TLB-01 precondition；验证规格 producer_domain.legal_contract 记为未确认合同/开放域）。当前全量
    results/20261226T071404Z-37735231 只在 S1 拍给合法 TLB 响应（S-TLB-01-HIT/MISS/FAULT/NOQUERY 节点），未驱动缺拍。生成 RTL 无 assert 属于协议保护/健壮性缺口；
    承接范围：TLB producer 响应相位合同与父级断言，验证侧不把非法缺拍行为当作合法功能反例。下一动作：提供方确认 TLB 响应缺失拍行为及是否在生成 RTL 保留断言。
- id: MEMTRIG-CHAIN-1
  source: NewLoadUnit/MemTrigger.sv
  line: 104
  hypothesis: >-
    MemTrigger 链式触发仅比较相邻槽 timing 相等并在 chain 成立时要求前槽命中；无独立 CSR trigger 合同确认 chain/timing/action 语义，且 slot3 的 hit
    逻辑内联未复用 tiggerVaddrHit_3；若合同不同则 triggerAction 与 bp 异常不符。
  trigger: >-
    配置 slot0.chain=1、slot0.timing==slot1.timing、slot0/1 命中且 slot1.action=1；观察 triggerAction/bp；再改变 timing 不等与 chain
    组合。
  status: unconfirmed
  evidence: >-
    静态复核 MemTrigger.sv:45-155 确认链式逻辑（triggerCanFireVec_1..3）要求前槽 chain 命中且相邻 timing 相等并检查 ~当前槽 chain，action 优先级为
    1>A>F；slot3 hit 逻辑内联展开未复用 tiggerVaddrHit_3。当前全量 results/20261226T071404Z-37735231 中 S-TRIG-01-MATCH
    （tests/test_scenario_templates.py::test_template_s_trig_01_match）动态覆盖单槽 matchType/action/select/debug/load 与 slot0..3（均 chain=0）的
    triggerAction/bp 后果；S-TRIG-01-ISVEC（tests/test_scenario_templates.py::test_template_s_trig_01_isvec）覆盖向量步进/isPrf 维度；均未驱动
    chain=1 或 timing 比较。缺少独立 CSR trigger 四槽/chain/timing/action 合同（R-TRIG-01 inferred）。下一实验：owner 提供 CSR trigger 合同；再枚举
    slot0.chain=1 且 timing 相等/不等、slot1.action=1 等组合，观察 io_ldout_toRob_bits_trigger、io_vldout_toRob_bits_trigger 与 exceptionVec_3。
- id: MB-PREFETCH-OBS-1
  source: NewLoadUnit/MemBlock.scala
  line: 848
  hypothesis: >-
    MemBlock 集成层将 newLoadUnits.io.prefetchReq.valid 固定 false、bits DontCare，且生成 NewLoadUnit.sv 无 prefetchReq 端口；硬件预取请求路径在当前顶层不可驱动（OBS-1），相关硬件预取写回/训练场景不可达。
  trigger: >-
    静态/集成层；顶层端口表无 prefetchReq，MemBlock 固定 valid=false。
  status: out-of-domain
  evidence: >-
    静态复核 NewLoadUnit/MemBlock.scala:847-850 固定 newLoadUnits.io.prefetchReq.valid=false/bits DontCare，编译输入 filelist.f 仅含 9 个 SV 文件且
    NewLoadUnit.sv 端口表无 prefetchReq（设计规格 R-PORT-02/OBS-1）；当前全量 results/20261226T071404Z-37735231 中 S-OBS-01-STATIC
    （tests/test_scenario_templates.py::test_template_s_obs_01_static）静态确认 prefetchReq 未导出与 MemBlock pin-off。承接范围：MemBlock 集成层与顶层提供方；
    硬件预取请求注入不在本 NewLoadUnit 端口责任面，且 MemBlock 子系统不在本 DUT 范围。下一动作：提供方确认裁剪依据或补充端口/上层承接。
- id: S3-V0WIDTH-1
  source: NewLoadUnit/NewLoadUnit.sv
  line: 2823
  hypothesis: >-
    io_vldout_toV0Rf_bits 仅输出 s3ShiftData[63:0]，内部向量数据 128 位；若 V0 消费者需要完整 128 位，高 64 位写回不可见（OBS-7）。
  trigger: >-
    向量 load 且 v0Wen=1，数据在 s3ShiftData[127:64] 放可区分模式；观察 io_vldout_toV0Rf_bits 高 64 位缺失。
  status: unconfirmed
  evidence: >-
    静态复核 NewLoadUnit.sv:2823 与 NewLoadUnit.scala:2245 确认 io_vldout_toV0Rf_bits=s3ShiftData[63:0]。当前全量
    results/20261226T071404Z-37735231 中 S-VEC-01（tests/test_scenario_templates.py::test_template_s_vec_01）动态驱动 vecWen=1、v0Wen=1 且
    DCache data=0x0123456789ABCDEFFEDCBA9876543210（高 64 位非零），断言 io_vldout_toVecRf_bits 为完整 128 位而 io_vldout_toV0Rf_bits 为低 64 位
    0xFEDCBA9876543210；OBS-7 与 R-VEC-01 inferred，缺少向量 RF/V0 消费者对 64 位宽度与低 64 位依据的合同。下一实验：消费者确认 V0Rf 宽度/高 64 位需求；
    再以高低 64 位可区分模式成对观察 V0Rf 输出。
sources:
- path: NewLoadUnit/NewLoadUnit.sv
  review: 逐项核对顶层端口/子模块实例化、TLB/DCache/forward 接线、prefetchTrain 与 perf 两级寄存器、vldout/V0Rf 数据宽度和断言保留情况。端口与 inventory 一致（672 端口/396
    入/276 出）；io_tlb_req_bits_pmp_addr 接 s1.io_tlbPAddr；vldout_toV0Rf_bits=s3ShiftData[63:0]；tldForward 双路 valid 在 1123-1124
    直接 OR 合并，Scala 中 PopCount<=1 等 XSError 断言未出现在生成 RTL。候选见 S2-TLD-ASSERT-1、S1-PMPADDR-1、S3-V0WIDTH-1 等。
- path: NewLoadUnit/LoadUnitS0.sv
  review: 核对 5 lane 固定优先级仲裁、replayIsLoPrio 的 CircularQueuePtr 比较、地址/掩码/对齐/跨 bank、TLB/DCache/forward 请求抑制、wakeup 与 perf 寄存器。ldin
    的 accessType/noQuery/pftCoh 完全由 fuOpType 位解码且合法编码域未确认；replay 高低优先级 noQuery=uncacheReplay、fastReplay noQuery 强制 1 由 Arbiter7
    注入；对齐/掩码表达式按 31 位移位后截取 16 位；perf 两级寄存器后父级再加两级。候选见 S0-LDIN-FUOPTYPE-1、S0-REPLAY-PFTCOH-1、S0-ARB-NOQUERY-1。
- path: NewLoadUnit/LoadUnitS1.sv
  review: 核对 kill 表达式与两级延迟 redirect、TLB 响应采样与异常映射、noQuery/paddr/fullva 选择、trigger 与 bp、nuke 匹配、unalignTail 注入公式、shouldFastReplay、dataPathMeta、各
    kill 输出。注意 kill 中 &entrance[0] 仅约束 redirectNextNext 项；fullva 无条件取 tlbResp.bits.fullva；io_tlbPAddr 恒为 noQueryPAddr；tail
    mask 重新由 vaddr/size 生成；tlbReqKill 含软件预取 fastMiss 条件；S1 无 pipeIn ready（RTL 简化为每拍前移）。候选见 S1-KILL-DELAY-1、S1-FULLVA-NOQUERY-1、S1-PMPADDR-1、S1-TAIL-MASK-1、S1-TLB-RESP-1。
- path: NewLoadUnit/LoadUnitS2.sv
  review: 核对 redirect kill 与 pipeOutValid/endPipe、PMP/异常/cause 编码、forward fullForward/needDCacheAccess、nuke 与 rar/raw 查询、fastReplay
    条件与 rrBankConflict 标记、prefetchTrain/perf 事件、dcacheKill。注意 matchInvalid 不进入 cause 向量；rar/raw 查询 valid 未受 kill 门控；cause_6
    受 troubleMaker=~instrType[2] 门控使 s2_hw_pf_miss（io_perf_7_value）在硬件预取下恒 0；pipeOutValid 对所有 instrType[2] 抑制写回（软件预取历史 FAIL
    未归因）。候选见 S2-FWD-VALID-1、S2-NUKE-QUERY-KILL-1、S2-HWPF-MISS-1、S2-MATCHINV-CAUSE-1、S2-PREFETCH-WB-1。
- path: NewLoadUnit/LoadUnitS3.sv
  review: 核对 unalign head/tail 合并与 cancel_T/endPipe、exceptionVec 合并、DCache denied/corrupt/eccReplay、shouldWakeup/shouldWriteback、fastReplay
    与 allowRR、LQ cause one-hot 编码、rollback/revoke、exceptionInfo、vldS3WakeUp pdest。关键发现：_kill_T_6 仅用于 pipeOutValid 与 fastReplay_valid，未门控
    ldoutValid/lqWrite_valid/exceptionInfo_valid/intRf/fpRf/vecRf 与 rollback，与设计规格 R-KILL-01/C-KILL-01 对 S3 kill 的期望冲突；exceptionInfo.isHyper
    未随 head 异常合并选择；cause_7/12 恒 0；vldS3WakeUp_pdest 7 位；last_beat=paddr[5]。候选见 S3-KILL-WB-1、S3-EXC-ISHYPER-1、S3-VEC-PDEST-1、S3-LQ-CAUSE-7-12-1、S3-LASTBEAT-1。
- path: NewLoadUnit/LoadUnitS4.sv
  review: 逐行核对 140 行纯组合直通：io_unalignConcat_valid=io_pipeIn_valid，全部 payload 字段按同名直连，无寄存器/状态/位宽裁剪；未发现控制、状态或位宽候选。其 valid 来自
    S3 pipeOutValid（仅 unalignHead&unalignTailValid 合并时置位）。
- path: NewLoadUnit/LoadUnitDataPath.sv
  review: 核对 S1 meta 寄存、S2 逐字节 forward 合并优先级（SQ>NC uncache>Sbuffer>MSHR>TLD>rawData）、bankOffset 移位、head/tail 拼接、扩展/NaN boxing
    映射和 s2/s3 valid。注意 forward mask 未按对应 resp.valid 门控（SQ/Sbuffer/uncache）；uncache mask 仅按 isNCReplay 门控；s3RdataTypeOH 覆盖
    9 类但未识别 fuOpType 时输出 0。候选见 S2-FWD-VALID-1。
- path: NewLoadUnit/Arbiter7_LoadStageIO.sv
  review: 核对 5 lane 固定优先级 ready/valid 与 entrance 重写、pftType/pftCoh/paddr/noQuery 输出选择。in_2 输出 entrance 已在 S0 预置 |3'h4；in_2
    noQuery 恒 1；in_0 tail noQuery 恒 0；in_1/in_3 replay 无 pftCoh/pftType 端口而输出 0；in_5 ldin 缺 exceptionVec/paddr。候选见 S0-REPLAY-PFTCOH-1、S0-ARB-NOQUERY-1。
- path: NewLoadUnit/MemTrigger.sv
  review: 逐行核对四槽匹配、向量步进/标量匹配、mask 位测试、chain/timing 与 action 优先级（1 优先于 0 且 action 0 需 triggerCanRaiseBpExp -> A，否则 F）。链式触发与
    timing 语义无独立合同；slot3 的 hit 逻辑内联重复；未发现明显位宽裁剪。候选见 MEMTRIG-CHAIN-1。
- path: NewLoadUnit/NewLoadUnit.scala
  review: 作为参考源核对 S0-S4/DataPath 实现意图、LoadUnitIO 字段、XSError 断言和顶层接线。确认 RTL 与 Scala 同源（replayIsLoPrio、fastReplay noQuery/entrance、swPrefetchGpaKill、fullva
    无条件取 tlbResp、tlbPAddr=noQueryPAddr、S3 kill 未门控写回、isHyper 取 pipeIn 等）；Scala 中的 XSError/assert 在生成 RTL 中被移除；LoadUnitIO 的
    prefetchReq/debugInfo/topDownInfo/perfRobHeadPtr/perfLqHeadPtr/perfLqFull/perfMdpAddr/sourceExecuteFailRobHead 未导出。参考源不作为独立
    oracle；候选证据均指向实际 .sv 文件。
- path: NewLoadUnit/MemBlock.scala
  review: 参考集成源：核对 NewLoadUnit 实例化（503）、stdDataWrite 两拍窗口（507-522）、rr bank conflict fast replay 仲裁（897-912）、prefetchReq 固定
    valid=false/bits DontCare（847-850）、tlbHint（967-969）、trigger 配置（980-983）、lsq replay/forward/tlb 连接（936-972）。确认硬件预取请求路径在集成层被关闭且顶层无
    prefetchReq 端口（OBS-1）；集成层 XSError 断言未出现在生成 RTL。非 NewLoadUnit 的 MemBlock 子系统不在本 DUT 范围。
```
