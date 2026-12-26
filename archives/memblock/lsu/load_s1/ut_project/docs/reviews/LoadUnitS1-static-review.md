
# LoadUnitS1 static_review

## 审阅范围与依据

对照 `ut_project/docs/spec/design/LoadUnitS1.md`（15 behavior_groups、22 requirements、22 checkpoints、OBS-* 观察缺口）与已盘点 RTL 三份来源逐文件静态审阅控制、状态、位宽、时序和边界条件。本阶段完成 16 个静态候选的动态复核：核对当前 RTL 来源指纹（与 `ut_project/results/input_inventory.json` 一致：LoadUnitS1.sv `79241fa8…`、MemTrigger.sv `e4af77a4…`、NewLoadUnit.scala `02e66167…`）、合法可达性、独立要求与现有原件；复用当前签名全量 `results/20261226T055226Z-1d3abcca`（seed 101284，43/43 PASS）及定向 `results/20261226T055201Z-cc00a157`（seed 17，8/8 PASS），未新增仿真。复核结果：10 项保持 `unconfirmed`（缺独立合同/编码/权威定义及可证伪实验），6 项为 `out-of-domain`（端口裁剪或父层/消费者合同承接），0 项 `ruled-out`，0 项 `rtl`（无已确认 requirement 下的失败 nodeid 与波形证据）。全部动态引用均指向已有真实运行原件，不声称确认 Bug 或硬件通过。

## 逐源与后续实验

候选集中在源码/生成端口裁剪、开放规格冲突与触发链边界。现有全量用例已为 kill/trigger/vector/tail/perf/pbmt/meta 等可观察路径提供真实运行原件，但所有剩余假设均受独立依据缺口或本层端口范围限制：设计负责人/CSR 需确认 S1-BP、S1-SPECIAL、S1-TLBREQKILL、S1-NUKE-CAUSE、S1-LEGAL 及缺失定义（LoadEntrance、AccessType、TriggerAction、HasNukePAddrMatch、Pbmt.pma、generatePerfEvent、MemTrigger/load-trigger 合同）；父层/S0/S2/ROB/CSR/TLB/性能消费者需确认外部 kill、ready、tail 缺失字段、exceptionVec 其余位、traceRTL 与 perf 计数语义的承接。确认后按各候选 `evidence` 的最小区分实验定向验证；证据未齐时保持 `unconfirmed` 或 `out-of-domain`，不升级为 `rtl`。

```yaml
kind: static_review
dut: "LoadUnitS1"
candidates:
- id: S-KILL-1
  source: LoadUnitS1/LoadUnitS1.sv
  line: 342
  hypothesis: 生成顶层 kill 仅由 ~pipeIn.valid 与三级 redirect 匹配组成，缺少源码 kill 中的外部 io.kill 项；若父层在合法流程中断言全局 kill，本层仍可能保持 pipeOutValid=1、dataPathMeta_valid=1
    并继续向下游输出 dcache/forward 请求，导致被杀死的事务未被取消。
  status: out-of-domain
  evidence: 范围依据：生成顶层端口表 L46-L314 无 io_kill 输入，设计规格 OBS-KILL-IN 与验证规格 SC-LEGAL-READY 将外部全局 kill 及 ready/反压归父层合同范围（承接方：父层；联动
    S0/S2 接口合同）。当前层可观察的 kill 仅 ~pipeIn.valid 与三级 redirect 匹配，已由全量 results/20261226T055226Z-1d3abcca 中 tests/test_scenario_templates.py::test_sc_kill_boundary、test_sc_redir_pipe
    与 tests/test_basic_api_functional.py::test_api_redirect_kill_cancels_offer_but_writes_payload PASS 覆盖；父层是否另断言全局 kill 不在本层端口范围，需父层合同确认后由其验证。
- id: S-KILL-2
  source: LoadUnitS1/LoadUnitS1.sv
  line: 361
  hypothesis: 延迟 2 拍 redirectNextNext 的 kill 门控直接用 pipeIn.entrance[0]；若 entrance[0] 不是 LoadEntrance.isUnalignTail 的真实编码，则
    unalign tail 或普通 load 的延迟 kill 判定会出现漏杀或误杀。
  status: unconfirmed
  evidence: 缺失证据：LoadEntrance.isUnalignTail 的权威编码定义不在工作区（源码 L602 引用，生成 RTL L361 仅用 pipeIn.entrance[0]）。现有原件：全量 results/20261226T055226Z-1d3abcca
    的 tests/test_scenario_templates.py::test_sc_kill_boundary 与 test_sc_redir_pipe PASS，已按候选公式对延迟 2 拍 redirect 在 entrance[0]=0/1
    比较 kill 输出，但 oracle 本身依赖该推断映射，不能独立证明编码正确。下一可证伪实验：取得 LoadEntrance 定义或设计负责人确认 entrance[0]==isUnalignTail 后，用合法 entrance
    集合对 entrance[0]=0/1 与延迟 2 拍 redirect 重跑定向比较；若定义相反则原比较应失败。
- id: S-TRIG-1
  source: LoadUnitS1/LoadUnitS1.sv
  line: 464
  hypothesis: breakpoint 判定在 RTL 为 triggerAction ∈ {4'h0,4'hA,4'h1}，而生成 MemTrigger 只输出 4'h1/4'hA/4'hF；按文档 design__load-s1.md#4
    的 bp=(triggerAction==0) 预期任何合法触发命中都不置 bp，但 RTL 在 action=1 命中或 action=0 且 triggerCanRaiseBpExp=1 命中时会置 exceptionVec_3 并在
    shouldFastReplay 中抑制 replay。
  status: unconfirmed
  evidence: 缺失证据：TriggerAction.isBreakpoint 定义不在工作区，design__load-s1.md#4 写 bp=(triggerAction==0)，RTL L464 写 {0,A,1}，生成 MemTrigger
    只输出 {1,A,F}；S1-BP 在验证规格中为 open。现有原件：全量 results/20261226T055226Z-1d3abcca 的 tests/test_scenario_templates.py::test_sc_trig_scalar
    与 test_sc_trig_vector PASS，但 model.py expected_active_cycle 仅在 triggerAction==F 时比较 exceptionVec_3，未对 action=1/A 的 bp
    与 shouldFastReplay 做独立比较。下一可证伪实验：取得权威 bp 动作集合后，在 action=1 与 triggerCanRaiseBpExp=1/action=0 的合法 CSR 配置下比较 exceptionVec_3
    与 shouldFastReplay；两套模型在 action=1/A 时预期相反。
- id: S-SPECIAL-1
  source: LoadUnitS1/LoadUnitS1.sv
  line: 364
  hypothesis: specialModeReplay 按 pipeIn.lqIdx 与 lqHeadPtr 的 8 位身份比较；若文档 design__load-s1.md#5 的 specialMode & pipeIn.robIdx
    != robHeadPtr 为权威语义，则 lqIdx 相等而 robIdx 不等（或相反）时 RTL 的 specialModeReplay、killDCache 与 io_tlbReqKill 会与预期相反。
  status: unconfirmed
  evidence: 缺失证据：权威比较字段未确认，design__load-s1.md#5 写 robIdx!=robHeadPtr，源码 L617 与 RTL L364-L367 写 {lqIdx_flag,lqIdx_value}!={lqHeadPtr_flag,lqHeadPtr_value}，且
    DUT 无 robHeadPtr 端口；S1-SPECIAL 为 open。现有原件：全量 results/20261226T055226Z-1d3abcca 的 tests/test_functional_coverage_refine.py::test_refine_special_mode_observation
    PASS，但该用例用 basis=open 的 expected_open_special_observation 仅记录观测，不授予正确性信用。下一可证伪实验：设计负责人确认比较字段与端口后，构造 lqIdx/lqHeadPtr 与
    robIdx/robHeadPtr 一致/冲突的合法组合，比较 specialModeReplay、dcacheKill、tlbReqKill。
- id: S-TLBREQKILL-1
  source: LoadUnitS1/LoadUnitS1.sv
  line: 810
  hypothesis: io_tlbReqKill 扩展项用 instrType[2]&pftType[1] 且不受 pipeIn.valid 门控，未包含 pftType[0]；若 accessType.isSwPrefetch() 的编码与
    isSwInstrPrefetch 相同（需 pftType[0]），RTL 会在 pftType=2'b10 或 pipeIn.valid=0 时产生源码 swPrefetchGpaKill 不应有的 TLB 请求 kill（反之亦可漏杀）。
  status: unconfirmed
  evidence: 缺失证据：AccessType.isSwPrefetch/isInstrPrefetch 编码与扩展项权威规则未提供；design__load-s1.md#5 只写 kill|specialRequest，源码 L615-L616,L758
    与 RTL L809-L812 含 instrType[2]&pftType[1]&~(pipeIn.valid&tlbResp.valid&fastMiss) 且不含 pftType[0]，S1-TLBREQKILL 为 open。现有原件：全量
    results/20261226T055226Z-1d3abcca 的 tests/test_functional_coverage_refine.py::test_refine_tlbreqkill_fastmiss_input_bin
    PASS 仅覆盖 fastMiss 抑制下 active kill 比较；test_refine_special_mode_observation 仅 basis=open 观测 specialMode 路径。下一可证伪实验：取得编码/权威规则后，对
    pftType=2'b10 与 pipeIn.valid=0 的区分组合比较独立 io_tlbReqKill 模型。
- id: S-TAIL-1
  source: LoadUnitS1/LoadUnitS1.sv
  line: 868
  hypothesis: tail 溢出掩码按 ((base << vaddr[3:0]) >> 16) 且仅清 bit15 计算，低 4 位可非零（如 8 字节访问在 vaddr[3:0]=12 时 RTL 给 0x000F）；若文档 design__load-s1.md#6
    的“低 4 位恒 0”是权威要求，则本层注入的 tail mask 会在低 4 位多置位，与 head 已覆盖字节重叠。
  status: unconfirmed
  evidence: 缺失证据：tail mask 权威公式与 LSUOpType.size 编码未确认；design__load-s1.md#6 文字称低 4 位恒 0，同节公式与源码 L676、RTL L377-L386,L868 为 ((base<<vaddr[3:0])>>16)&0x7FFF（仅
    bit15 恒 0），S1-TAIL 冲突留 open。现有原件：全量 results/20261226T055226Z-1d3abcca 的 tests/test_scenario_templates.py::test_sc_tail_addr_mask
    PASS，覆盖 fuOpType 各尺寸编码与 vaddr[3:0]=0/1/12/15，实测确认 bit15=0 且存在低 4 位非零（如 8 字节@12 给 0x000F），即 RTL 符合公式而非文档文字，但公式本身仍为 inferred。下一可证伪实验：设计负责人确认权威公式与
    size 编码后，用 vaddr[3:0]=12/15 等边界对独立掩码模型比较 io_unalignTail_bits_mask。
- id: S-TAIL-2
  source: LoadUnitS1/LoadUnitS1.sv
  line: 831
  hypothesis: 生成顶层 unalignTail 输出缺少源码显式设置的 entrance=LoadEntrance.unalignTail、size=QB、align=false、unalignHead=false、readWholeBank=true、noQuery=false
    字段；若 S0 依赖这些字段识别 tail 或强制重新查询 TLB，本 DUT 无法输出这些值，tail 可能被当作普通 load 消耗或沿用错误尺寸/noQuery。
  status: out-of-domain
  evidence: 范围依据：生成顶层端口表 L196-L236 与输出赋值 L831-L873 无 tail 的 entrance/size/align/unalignHead/noQuery/readWholeBank 字段（设计规格
    OBS-TAIL-META、验证规格 SC-TAIL-META-GAP deferred）；源码 L671-L682 显式置常量，但本层无法输出或动态观察。承接方：S0/父层；需其提供消费者合同或上层整合证据确认是否重建这些字段。现有原件：全量
    results/20261226T055226Z-1d3abcca 的 tests/test_scenario_templates.py::test_sc_tail_pass PASS 仅证明已导出透传字段，不能证明缺失身份字段。
- id: S-EXCVEC-1
  source: LoadUnitS1/LoadUnitS1.sv
  line: 100
  hypothesis: 生成顶层仅导出 uop.exceptionVec 的子集（pipeOut 23/21/19/15/13/7/6/5/3；tail 23/19/15/7/6 以及 pipeIn 仅输入其中 5 位）；若 ROB/CSR
    需要完整异常向量，未导出的异常位不会随本层 pipeOut/tail 传递，可能丢失上游异常或无法观察本层生成的全部异常。
  status: out-of-domain
  evidence: 范围依据：生成顶层仅导出 exceptionVec 子集（pipeOut 23/21/19/15/13/7/6/5/3，tail 23/19/15/7/6，pipeIn 仅输入 23/19/15/7/6），其余位无端口（设计规格
    OBS-EXCVEC；源码 L713-L720 为全向量透传）。承接方：ROB/CSR 与父层；需消费者合同或完整宽度导出/独立证据。现有原件：全量 results/20261226T055226Z-1d3abcca 的 tests/test_basic_api_functional.py::test_api_noquery_exception_bits_and_tail_subset
    与 tests/test_scenario_templates.py::test_sc_tail_pass PASS，仅覆盖导出位；未导出位保持未证明。
- id: S-READY-1
  source: LoadUnitS1/LoadUnitS1.sv
  line: 482
  hypothesis: 生成顶层无 pipeIn.ready/pipeOut.ready/tlbResp.ready，payload 在 io_pipeIn_valid 时无条件写入且 pipeOutValid 每拍按 ~kill&valid
    推进；若下游 S2 施加反压或上游因停顿保持事务，连续有效拍会覆盖尚未消费的 pipeOut payload，造成事务丢失或错配。
  status: out-of-domain
  evidence: 范围依据：生成顶层无 pipeIn.ready/pipeOut.ready/tlbResp.ready 端口（设计规格 OBS-READY；design__load-s1.md#1 声明父层将 pipeIn/pipeOut
    ready 固定为 1；验证规格 SC-LEGAL-READY out-of-domain），RTL 每拍按 ~kill&valid 推进。承接方：父层/S0/S2；反压与停顿由父层合同范围负责，本层不虚构 ready 完成义务。现有原件：全量
    results/20261226T055226Z-1d3abcca 的 tests/test_basic_api_functional.py::test_api_valid_idle_valid_register_timing、tests/test_scenario_templates.py::test_sc_redir_pipe
    与 test_sc_kill_boundary PASS，仅覆盖固定 ready=1 语义下的 valid/idle/kill；若父层合同允许反压需由父层补背压验证。
- id: S-NUKE-1
  source: LoadUnitS1/LoadUnitS1.sv
  line: 559
  hypothesis: staS2HeadNukeQueryReq_0/1 槽的 paddr 比较固定使用 [47:4]，但源码 L692 对全部四槽调用 nukePAddrMatch(req.paddr, req.matchType, paddr)；若
    S2Head 槽存在 matchType==2（应比较 [47:6] 或由 HasNukePAddrMatch 定义）且两条请求仅 paddr[5:4] 不同，RTL 会漏报 cause_11。
  status: unconfirmed
  evidence: 缺失证据：HasNukePAddrMatch 定义与 StoreUnit S2Head 请求合同不在工作区；源码 L689-L693 对四槽调用 nukePAddrMatch(req.paddr,req.matchType,paddr)，RTL
    L558-L577 对 S2Head 固定 [47:4] 且 S2Head 端口 L257-L274 无 matchType；S1-NUKE-CAUSE/S1-NUKE-FAST 与 OBS-S2NUKE-MT 为 open。现有原件：全量
    results/20261226T055226Z-1d3abcca 的 tests/test_functional_coverage_refine.py::test_refine_nuke_cause_observation PASS
    以 basis=open 观测 staNukeQueryReq_0 的 matchType 0/1/2/3 与 cause_11=1，未覆盖 S2Head matchType=2 且 [47:6] 同/[5:4] 异；test_refine_nuke_fast_replay_observation
    仅观测 fastReplayNukeFirst。下一可证伪实验：取得 HasNukePAddrMatch 与 S2Head 合同后，构造 S2Head 两请求仅 paddr[5:4] 不同的合法组合比较 cause_11。
- id: S-PERF-1
  source: LoadUnitS1/LoadUnitS1.sv
  line: 879
  hypothesis: io_perf_0/1_value 仅在 bit0 输出两拍延迟的 valid 与 valid&miss 脉冲（bits[5:1] 恒 0）；若父层消费者按 6 位事件计数语义使用 perf 输出（源码 generatePerfEvent()
    定义缺失），则计数会被截断为单比特脉冲或语义不符。
  status: out-of-domain
  evidence: 范围依据：源码 L811-L815 调用 generatePerfEvent() 定义不在工作区；RTL L446-L449,L603-L606,L879-L880 仅输出两位寄存器到 bit0、bits[5:1] 恒
    0；6 位事件计数语义属父层/性能消费者合同（设计规格 OBS-PERF、验证规格 SC-PERF-WIDTH deferred）。承接方：父层/性能；需其提供 generatePerfEvent 与消费者合同确认位宽/累计语义。现有原件：全量
    results/20261226T055226Z-1d3abcca 的 tests/test_scenario_templates.py::test_sc_perf PASS，验证了 6 位输出中两拍移位脉冲与 bits[5:1]=0
    的可观察行为，但不能证明 6 位计数语义。
- id: S-PBMT-1
  source: LoadUnitS1/LoadUnitS1.sv
  line: 531
  hypothesis: 非 tlbHit（miss/noQuery/tlbResp.valid=0）时 pipeOutBits_pbmt 固定写 2'h0；源码为 Mux(tlbHit, tlbResp.bits.pbmt.head, Pbmt.pma)，若
    Pbmt.pma 常量不为 0，则非 hit 路径的 pbmt 与源码语义不符，可能使下游权限判断错误。
  status: unconfirmed
  evidence: 缺失证据：Pbmt.pma 常量定义不在工作区；源码 L619 写 Mux(tlbHit,tlbResp.pbmt.head,Pbmt.pma)，RTL L531 非 hit 固定写 2'h0；设计规格 OBS-PBMT
    将非 hit pbmt=0 列为依赖常量假设。现有原件：全量 results/20261226T055226Z-1d3abcca 的 tests/test_basic_api_functional.py::test_api_noquery_tlb_fields_passthrough
    与 tests/test_functional_coverage_refine.py::test_refine_tlb_pbmt_one_and_two PASS，仅覆盖 tlbHit 时 pbmt=1/2 及推断假设下的非 hit pbmt=0。下一可证伪实验：取得
    Pbmt.pma 定义/独立合同后，对 tlbMiss、noQuery、tlbResp.valid=0 三种非 hit 场景比较 io_pipeOut_bits_pbmt；若 Pbmt.pma!=0 则非 hit 预期应非 0。
- id: S-META-1
  source: LoadUnitS1/LoadUnitS1.sv
  line: 826
  hypothesis: dataPathMeta.isNCReplay/isMMIOReplay 在 RTL 由 uncacheReplay&ncReplay 与 uncacheReplay&~ncReplay 生成；源码调用 in.isNCReplay()/in.isMMIOReplay()，若其定义还包含
    entrance/noQuery 等条件，则部分输入下 dataPathMeta 的 NC/MMIO 分类会与源码语义不符，可能影响下游 dataPath 选择。
  status: unconfirmed
  evidence: 缺失证据：LoadStageIO 的 isNCReplay()/isMMIOReplay() 方法定义或 DataPath 消费者合同不在工作区；源码 L778-L779 调用方法，RTL L826-L829 写 uncacheReplay&ncReplay
    与 uncacheReplay&~ncReplay；设计规格 S1-META 将该映射标为 inferred。现有原件：全量 results/20261226T055226Z-1d3abcca 的 tests/test_basic_api_functional.py::test_api_noquery_datapath_meta_mapping
    与 tests/test_functional_coverage_refine.py::test_refine_meta_uncache_mmio_replay PASS，按推断映射覆盖 uncacheReplay/ncReplay 组合，但
    oracle 依赖同一假设。下一可证伪实验：取得两方法定义后，覆盖 uncacheReplay=0/1 × ncReplay=0/1 及 entrance 其他取值，比较 isNCReplay/isMMIOReplay。
- id: S-TRACERTL-1
  source: LoadUnitS1/LoadUnitS1.sv
  line: 370
  hypothesis: RTL 直接以 tlbResp.paddr_0/paddr_1 作为 paddr 与 dcachePAddr，无源码 L622-L628 的 TraceRTLChoose(translated, Mux(isUnalignTail,
    translated, SignExt(tracertlInfo.memoryAddrPA))) 分支及 tracertlInfo 端口；若 traceRTL 配置下父层依赖 memoryAddrPA，则 paddr/dcachePAddr/forward
    paddr/pipeOut paddr 会与预期地址不符。
  status: out-of-domain
  evidence: 范围依据：生成顶层端口表 L46-L314 无 tracertlInfo/memoryAddrPA，RTL L370,L814 直接使用 tlbResp.paddr_0/paddr_1/gpaddr_0，源码 L622-L628
    的 TraceRTLChoose 分支无法在本层激励或观察（设计规格 OBS-TRACERTL、验证规格 SC-TLB-TRACE-RTL deferred）。承接方：父层/设计负责人；需确认 traceRTL 是否在本次 DUT 范围及父层是否承接该地址选择。现有原件：全量
    results/20261226T055226Z-1d3abcca 的 tests/test_basic_api_functional.py::test_api_noquery_paddr_selection_outputs PASS
    仅覆盖非 traceRTL 路径。
- id: S-MEMTRIG-1
  source: LoadUnitS1/MemTrigger.sv
  line: 110
  hypothesis: 链式触发槽 2 的 triggerCanFireVec_2 仅依赖前槽原始 tiggerVaddrHit_1 与 timing_1==timing_2，不要求槽 1 自身满足链式前置条件（例如 chain_0=1 时
    timing_0!=timing_1 使槽 1 不可触发）；若链式语义要求整条链可达，则槽 2 会在断链情况下误触发并可能输出 4'h1/4'hA。
  status: unconfirmed
  evidence: 缺失证据：MemTrigger 独立合同不在工作区（design__load-s1.md#11 引用的 docs/spec/design/contracts/load-trigger.md 缺失），S1-TRIG 仅从
    RTL 推断；链式语义与 chain1=1 组合的合法性未确认。RTL MemTrigger.sv L109-L116 的 triggerCanFireVec_2 仅检查 hit_1、timing_1==timing_2 与 chain_2=0，不引用
    triggerCanFireVec_1。现有原件：全量 results/20261226T055226Z-1d3abcca 的 tests/test_scenario_templates.py::test_sc_trig_chain PASS
    覆盖合法 chain0=0/1、chain1=0 与 timing 相等/不等、前槽 hit/未命中及槽 2/3 独立场景，未覆盖 chain0=1 且 timing0!=timing1、chain1=1、timing1==timing2、chain2=0
    的断链配置。下一可证伪实验：取得独立 MemTrigger/CSR 链式合同并确认该组合合法后，构造该配置比较独立 triggerAction 预期（尤其槽 2 是否应要求槽 1 自身可触发）。
- id: S-MEMTRIG-2
  source: LoadUnitS1/MemTrigger.sv
  line: 46
  hypothesis: 向量 unit-stride 分支（L46-L52）只检查 select/debugMode/tEnable/load/vaddr 高对齐/mask 位命中，不含 ~isPrf；而标量分支 L54 显式抑制 isPrf。若
    load trigger 合同要求预取（isPrf=1）不触发，则 isVectorUnitStride=1 且 isPrf=1 时会误报 load triggerAction。
  status: unconfirmed
  evidence: 缺失证据：MemTrigger 独立合同不在工作区（同 S-MEMTRIG-1），且 isVectorUnitStride 与 isPrf 并存的生产可达性未确认；RTL MemTrigger.sv L44-L62 向量
    unit-stride 分支不含 ~isPrf，标量分支 L54 含 ~isPrf。现有原件：全量 results/20261226T055226Z-1d3abcca 的 tests/test_scenario_templates.py::test_sc_trig_vector
    PASS，已对 isVectorUnitStride=1 且 instrType[2](isPrf)=0/1 的合法端口输入比较 triggerAction，结果符合候选模型（向量分支不抑制 isPrf），但该模型来自 RTL 推断，不能独立证明合同。下一可证伪实验：取得独立
    MemTrigger 合同与 accessType 编码确认后，对向量 unit-stride 且 isPrf=0/1 重跑定向比较；若合同要求预取不触发，则 isPrf=1 应预期 4'hF。
sources:
- path: LoadUnitS1/LoadUnitS1.sv
  review: 已逐项审阅 882 行生成 RTL：端口表 L46-L314 与源码 IO 对账；组合 kill 三级 redirect 匹配 L330-L361；TLB 合并与 paddr/noQuery/bypass L362-L370、L813-L818；异常/bp/trigger
    L462-L464、L487-L496；tail 注入与 mask/地址 L376-L386、L831-L873；nuke 四槽与 fastReplay L535-L597；寄存器更新、异步复位、redirect 流水与 perf L450-L461、L469-L606；MemTrigger
    真实实例连接 L707-L748；组合输出 L809-L880。核对位宽、边沿前后采样相位、无 ready 每拍推进、payload/perf 无复位及观察端口裁剪；候选见下方 S-KILL-1/2、S-TRIG-1、S-SPECIAL-1、S-TLBREQKILL-1、S-TAIL-1/2、S-EXCVEC-1、S-READY-1、S-NUKE-1、S-PERF-1、S-PBMT-1、S-META-1、S-TRACERTL-1。
- path: LoadUnitS1/MemTrigger.sv
  review: 已逐项审阅 157 行真实子模块：端口与 LoadUnitS1 L707-L748 实例连接逐项核对（vaddr=tlbResp.fullva[49:0]、mask=pipeIn.mask、isVectorUnitStride=instrType[1]&(fuOpType[6:5]==0)、isPrf=instrType[2]）；四槽命中条件
    L44-L98/L124-L141（标量 matchType=0/2/3、matchType=1 不命中、向量高位与 mask 位选择、isPrf 仅标量抑制）；链式与 timing 条件 L99-L142；action 优先级 L143-L155（任一
    action=1→4'h1；否则 action=0 且 triggerCanRaiseBpExp→4'hA；否则 4'hF，从不输出 4'h0）。模块纯组合、无时钟与复位。候选见 S-MEMTRIG-1/2。
- path: LoadUnitS1/NewLoadUnit.scala
  review: 已逐项审阅 LoadUnitS1 类 L504-L816 及接口/断言：IO 声明 L511-L570（含 io.kill、ready、debugInfo、mshr/tldForwardKill、tracertlInfo 等生成顶层被裁剪项）；redirect
    流水 L593-L600；kill 与 isUnalignTail L602-L606；TLB/paddr/traceRTL L611-L636；源码断言 L638、L798-L799；MemTrigger 连接与 triggerAction/bp
    L643-L654；tail 生成 L669-L684、L782-L783；nuke 四槽与 nukePAddrMatch L689-L700；pipeOutValid/pipeOutBits 更新 L705-L748；IO 赋值 L753-L799；perf
    L804-L815。各候选与源码的对照及缺失证据见对应条目。
```


## 动态复核记录

本轮复用当前签名全量 `results/20261226T055226Z-1d3abcca`（seed 101284，43 个用例全部 PASS）与定向 `results/20261226T055201Z-cc00a157`（seed 17，8/8 PASS）；未新增定向仿真。原因：逐项核对后，10 个 `unconfirmed` 候选的剩余不确定性来自工作区缺失的独立合同/编码/权威定义，用同一推断 oracle 重跑不能区分假设；6 个 `out-of-domain` 候选在生成顶层无对应端口，本层无法激励或观察。无候选同时具备已确认 requirement、失败 nodeid 与真实波形窗口，故保持 0 个 `rtl`、0 个 `ruled-out`。

| 状态 | 候选 | 复核依据与承接/下一动作 |
|---|---|---|
| out-of-domain | S-KILL-1、S-READY-1 | 生成顶层无 io_kill/ready 端口（OBS-KILL-IN、OBS-READY、SC-LEGAL-READY）；父层/S0/S2 承接外部 kill 与反压合同。 |
| out-of-domain | S-TAIL-2、S-EXCVEC-1 | 生成顶层裁剪 tail 身份字段与 exceptionVec 其余位（OBS-TAIL-META、OBS-EXCVEC）；S0/父层与 ROB/CSR 承接。 |
| out-of-domain | S-TRACERTL-1、S-PERF-1 | 无 tracertlInfo/memoryAddrPA 端口且 generatePerfEvent 缺失（OBS-TRACERTL、OBS-PERF）；父层/设计负责人与父层/性能承接。 |
| unconfirmed | S-KILL-2、S-TAIL-1、S-TRIG-1、S-SPECIAL-1、S-TLBREQKILL-1 | 缺 LoadEntrance、LSUOpType.size、TriggerAction.isBreakpoint、S1-SPECIAL/S1-TLBREQKILL 权威定义；现有全量用例仅按推断模型或 basis=open 观测。 |
| unconfirmed | S-NUKE-1、S-PBMT-1、S-META-1 | 缺 HasNukePAddrMatch、Pbmt.pma、LoadStageIO isNCReplay/isMMIOReplay 定义；现有全量用例只覆盖观测或依赖同源常量假设。 |
| unconfirmed | S-MEMTRIG-1、S-MEMTRIG-2 | 缺独立 MemTrigger/load-trigger 合同与编码可达性；现有 SC-TRIG-CHAIN/SC-TRIG-VECTOR 只覆盖合法 chain1=0 与 isPrf 端口组合，oracle 源自 RTL 推断。 |
