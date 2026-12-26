
# AtomicsUnit 静态候选审查

## 逐源与待确认事项

本阶段对照 `ut_project/docs/spec/design/AtomicsUnit.md` 逐文件阅读了盘点到的 4 份真实 RTL/源码输入。设计规格为 `derive` 模式、没有登记独立资料，因此下表中的行为期待仍属于 `inferred`/`open`。静态分析后已复核当前全量运行 `results/20261226T065908Z-e0910e6e` 并针对可区分项做了一次定向波形观察（`results/20261226T070621Z-4419a5fa`）；其余候选按现有证据保留缺失项与下一实验，不把静态怀疑当作已确认缺陷。

### AtomicsUnit/AtomicsUnit.sv

已逐段核对 46-163 行端口与位宽、165-403 行状态/控制/触发/宽度组合逻辑、404-592 行时序寄存器与优先级链、593-695 行非复位数据寄存器、721-835 行随机初始化与复位块、836-925 行输出与包装连接。FSM 的 11 个状态、状态推进优先级、记分板式写回序列（普通 1 拍、AMOCAS 非 Q 2 拍、AMOCAS.Q 4 拍 toRob；s_finish/s_finish2 的 toIntRf）、std 收集阈值、LR 的 block_lr 门控、miss/replay 保持/重发、异常稀疏位映射、触发匹配/chain/action 优先级、以及各输出在空闲/异常/复位路径的使能均逐项阅读。发现以下候选：S-TLB-MISS-LATCH-1、S-TLB-ALIGN-FULLVA-1、S-PM-MISALIGN-MMIO-1、S-TRIG-CHAIN-1、S-TRIG-WIDTH-1、S-STICKY-EXC-1、S-REDIRECT-CANCEL-1、S-EXC-SBUF-FLUSH-1、S-FEEDBACK-NONFIRE-1、S-QSIZE-UNINIT-1。另核对生成 RTL、源码与输出端口的观察缺口：feedbackSlow 身份位、toRob 扩展 debug 字段、dtlb debug.pc、dcache 请求常量字段、SC success 位、异常稀疏导出位、trigger 高 14 位与 matchType=1/action 扩展均不能仅凭端口形状关闭，继续保留为未证明范围。

### AtomicsUnit/AtomicsUnit.scala

已逐项对照 40-67 行接口与状态枚举、77-127 行寄存器与宽度、129-193 行接受/std/断言约定、195-248 行触发配置与 TriggerCheckCanFire/triggerActionGen 调用、250-324 行 TLB/PM 异常、326-358 行请求掩码/数据生成与 cache 请求、360-418 行 cache 响应与数据选择、420-467 行写回/resetFSM、469-548 行异常/写回/反馈/dcache 字段赋值、550-618 行请求映射、difftest 分支。源码和生成 RTL 在本审查涉及的 miss 响应锁存、s_pm 优先级、trigger chain/宽度、redirect/resetFSM 行为上一致；源码中的 assert/OneHot 检查在生成 RTL 中未保留（与设计规格 OBS-ASSERTS 一致），非法 sta uopIdx、重复 std、超量 std 与非法尺寸不能作为合法功能证据。源码还确认了 rs2/rd 的 std 槽位布局、AMOCAS.Q 的第二个 sta uop 时序边界以及 feedbackSlow 由 io.in.valid 而非 fire 驱动的写者语义，对应候选均为静态怀疑，需后续合法激励实验判定。

### AtomicsUnit/DummyDPICWrapper_LrScEvent.sv

全文 19 行，仅实例化 DiffExtLrScEvent：enable 为 `io_valid & ~reset`，io_valid 传 io_bits_valid，io_success 传 io_bits_success，io_coreid 传 io_bits_coreid。已核对 AtomicsUnit.sv 836-843 行将该包装的 io_valid 与 io_bits_valid 都接 difftest_gen_valid，因此在当前实例化下不会出现 enable 与 io_bits_valid 相反的输入组合；默认未定义 DIFFTEST 时 DiffExtLrScEvent 没有外部 DPI 副作用，故本文件未登记候选。

### AtomicsUnit/DiffExtLrScEvent.v

全文 33 行，默认空逻辑；当 SYNTHESIS 未定义、DIFFTEST 已定义且 CONFIG_DIFFTEST_FPGA 未定义时，在 posedge clock 且 enable 为真时调用 v_difftest_LrScEvent(io_success, io_coreid)。已核对 io_valid 端口在 DPI 条件中未被使用，但上层 DummyDPICWrapper 始终把 enable 定义为 io_valid & ~reset，当前 DUT 实例化下不会单独出现 enable=1、io_valid=0 的差异；且本构建未启用 DIFFTEST，外部回调不在本 DUT 默认功能通过范围。保留该独立模块接口观察（若要单独复用该模块需确认 io_valid 门控合同），本阶段不将其登记为已确认缺陷候选。

## 候选摘要与后续实验

以下 10 个候选在本次复核后均保持 `unconfirmed`：静态机制与部分动态观察已明确，但设计规格为 `derive` 模式，所有 FC 的 basis 均为 `inferred` 或 `open`，没有可引用的 confirmed 独立要求；因此既不能用 `ruled-out` 声称被独立判据推翻，也不能用 `rtl` 声称已确认需求下的根因。每条 evidence 写清已核对的行号、当前有效运行与节点、可区分性判断、缺失证据和下一实验。

```yaml
kind: static_review
dut: AtomicsUnit
sources:
  - path: AtomicsUnit/AtomicsUnit.sv
    review: >-
      已逐段核对端口与位宽、11 状态 FSM、控制推进优先级、触发器与异常组合、写回序列、非复位数据寄存器及复位块。发现 S-TLB-MISS-LATCH-1、S-TLB-ALIGN-FULLVA-1、S-PM-MISALIGN-MMIO-1、S-TRIG-CHAIN-1、S-TRIG-WIDTH-1、S-STICKY-EXC-1、S-REDIRECT-CANCEL-1、S-EXC-SBUF-FLUSH-1、S-FEEDBACK-NONFIRE-1、S-QSIZE-UNINIT-1；端口观察缺口保留在规格 7.3 节。
  - path: AtomicsUnit/AtomicsUnit.scala
    review: >-
      已逐项对照接口、寄存器宽度、接受与 std 收集、触发链/动作、TLB/PM 异常、cache 请求与响应、写回/resetFSM、反馈和 difftest 分支；确认生成 RTL 与源码在这些控制路径上一致但源码断言未保留在生成 RTL，合法域限制需由环境保证。候选依赖的源码行已逐条回链到生成 RTL。
  - path: AtomicsUnit/DummyDPICWrapper_LrScEvent.sv
    review: >-
      全文 19 行已读；将 DiffExtLrScEvent 的 enable 接为 io_valid & ~reset，并转接 io_bits_valid/io_bits_success/io_bits_coreid。当前 AtomicsUnit 实例把 io_valid 与 io_bits_valid 同接 difftest_gen_valid，默认无 DIFFTEST 无副作用，未发现当前集成下可区分的静态候选。
  - path: AtomicsUnit/DiffExtLrScEvent.v
    review: >-
      全文 33 行已读；默认占位空逻辑，仅在非 SYNTHESIS、DIFFTEST 且非 CONFIG_DIFFTEST_FPGA 时于 posedge clock 且 enable 为真调用 DPI。io_valid 未参与 DPI 条件，但上层包装把 enable 绑定为 io_valid & ~reset，当前集成无 enable=1/io_valid=0 的可达差异，默认构建无外部回调；记录为接口边界观察而非已确认候选。
candidates:
  - id: S-TLB-MISS-LATCH-1
    source: AtomicsUnit/AtomicsUnit.sv
    line: 607
    hypothesis: >-
      _GEN_5 由 state==s_tlb 且 io_dtlb_resp_valid&&have_sent_first_tlb_req 生成，未包含 ~io_dtlb_resp_bits_miss；因此 miss 响应也会把 io_dtlb_resp_bits_fullva 锁入 rs1、把 paddr/gpaddr/isForVSnonLeafPTE 和 exceptionVec 位锁入寄存器，而设计规格 FC-TLB-RESP 要求 miss 响应不得锁存或推进。由于 rs1 同时驱动下一拍 io_dtlb_req_bits_vaddr/fullva，miss 响应的 fullva 若与原请求不同，会污染后续轮询请求地址；这是后续实验首要区分的控制流疑点。
    status: unconfirmed
    evidence: >-
      复核 AtomicsUnit.sv 251-253、511-549、607-614 与 AtomicsUnit.scala 252-284 确认 _GEN_5 仅由 state==s_tlb 且 dtlb_resp_valid && have_sent_first_tlb_req 产生，未含 ~miss；FC-TLB-RESP（design 236-244，basis=inferred）要求 miss 响应不锁存、不推进，静态机制成立。当前全量 results/20261226T065908Z-e0910e6e 中 S-TLB-REQ-FILTER 用例 tests/test_batch3_tlb.py::test_scenario_tlb_req_filter 为 PASS，但该用例只比较首拍响应不反映、最终异常位全 0 与最终 cache 地址，未比较 miss 轮询拍 dtlb_req.fullva/vaddr。定向重跑该节点（results/20261226T070621Z-4419a5fa，PASS，波形 results/20261226T070621Z-4419a5fa/waveforms/main/dut-0.fst，WaveInfo 观察 obs-7a06b4ef75b243319ea9d855bec1bc4a）显示：t=11 miss 响应 fullva=0x22221004 被锁入 rs1，io_dtlb_req_bits_fullva 在 state=1 仍为请求态时由 0x31004 变为 0x22221004，exceptionVec_21=1；t=13 第二次 miss 又变为 0x33331004、exceptionVec_5=1；直到 t=15 最终非 miss 才恢复 0x31004 并进入 state=2。因此 miss 响应锁存 fullva 与异常位已由真实 DUT 波形确认，当前 PASS 不构成反证。缺：FC-TLB-RESP 尚无启动时独立资料可标 confirmed，且现有 S-TLB-REQ-FILTER 判据未覆盖该字段；下一步需用户补充独立规格确认 miss 不得锁存，并在 S-TLB-REQ-FILTER 增加 miss 轮询拍 fullva/vaddr 与异常位保持的独立比较后再判定 rtl。
  - id: S-TLB-ALIGN-FULLVA-1
    source: AtomicsUnit/AtomicsUnit.sv
    line: 378
    hypothesis: >-
      addrAligned 组合逻辑使用当前 rs1 的地址低位，而 rs1 在 _GEN_5 的时钟沿才被 io_dtlb_resp_bits_fullva 覆盖；若前面发生 miss 响应或 dtlb 返回的 fullva 与输入 src_0 低位不一致，最终非 miss 响应拍的对齐判定会使用旧 rs1/被 miss 污染的 rs1，而不是该最终响应的 fullva。设计规格 FC-TLB-RESP 要求按 vaddr 判定对齐且 miss 不得锁存，存在地址对齐分类时机疑点。
    status: unconfirmed
    evidence: >-
      复核 AtomicsUnit.sv 378-381、511-549、607-614 与 AtomicsUnit.scala 258-278 确认 addrAligned 组合使用当前 rs1，而 rs1 在 _GEN_5 的同一上升沿才被 dtlb_resp_bits_fullva 覆盖；因此最终非 miss 响应拍以及被 miss 污染后的对齐分类使用旧 rs1。设计规格 FC-TLB-RESP（236-244，basis=inferred）写明锁存 vaddr/fullva=resp.fullva 并按 vaddr 判定对齐，静态疑点成立。现有全量 results/20261226T065908Z-e0910e6e 中 S-TLB-RESP-FIELDS（tests/test_batch3_tlb_resp.py::test_scenario_tlb_resp_fields）虽令 src0 与 fullva 高位不同，但低位对齐位相同；S-TLB-RESP-ALIGN（tests/test_batch3_tlb_resp.py::test_scenario_tlb_resp_align）令 fullva=src0；均不能区分。定向重跑 S-TLB-REQ-FILTER 的波形（results/20261226T070621Z-4419a5fa，t=15）显示最终响应拍 rs1 与异常向量同时更新，但该样本 miss/最终 fullva 与 src0 低位相同，也未形成区分样本。缺：没有初始 src0 与最终 resp.fullva 低位对齐位不同或 miss fullva 低位不同后接最终响应的合法样本，且 FC-TLB-RESP 无独立 confirmed 资料；下一步在独立规格确认后增加 H/W/D/Q 对齐与未对齐交叉样本，逐拍比较 addrAligned/exceptionVec_4/6 与是否发起 dcache 请求，并保留同低位对照。
  - id: S-PM-MISALIGN-MMIO-1
    source: AtomicsUnit/AtomicsUnit.sv
    line: 391
    hypothesis: >-
      skipPm 包含 exceptionVec_4||exceptionVec_6，而 s_pm 中更新 load/storeAccessFault 与清除对齐位的逻辑被 _GEN_14 = state==s_pm & ~skipPm 包裹；当原子事务同时未对齐且命中 MMIO/NC/PMP 访问错误时，skipPm 为真导致整个 !skipPm 分支不执行，结果只报对齐异常而不设置 pmp/MMIO 对应的访问错误（且 exception_pa_mmio_nc 清除对齐位的代码实际上不可达）。这与设计规格 FC-PM-CLASS 的“MMIO/NC 优先报访问错误并清除对齐位”存在直接控制优先级冲突，也与源码 314 行“used atomic access mmio region, should report *accessFault first”注释不符。
    status: unconfirmed
    evidence: >-
      复核 AtomicsUnit.sv 382-391、526-549 确认 skipPm=triggerBreakpoint|exceptionVec_4|exceptionVec_6，而更新 load/storeAccessFault 与清除对齐位的分支由 _GEN_14=state==s_pm & ~skipPm 门控；当未对齐与 pmp.mmio/NC/IO 并存时 skipPm=1，!skipPm 分支不执行，结果只保留对齐异常而不置访问错误，且 exception_pa_mmio_nc 清除对齐位分支不可达。该行为与设计规格 FC-PM-CLASS（design 114、274-277，basis=inferred）文本“MMIO/NC 优先报访问错误并清除对齐位”及源码 314 行注释冲突；验证规格已把 S-PM-MISALIGN-MMIO 列为 deferred gap（verification 294-302）。当前全量 results/20261226T065908Z-e0910e6e 的 S-PM-MMIO、S-PM-AFATTR、S-PM-PRIORITY 均使用对齐地址或仅 pf+align，不覆盖未对齐+MMIO/NC 组合，因此无动态反证。缺：独立异常优先级合同（PMP/PBMT/异常负责人确认访问错误与地址未对齐的优先级）；下一步取得合同后运行未对齐×{pmp.mmio,pbmt NC/IO}×{LR,非LR}交叉并核对 4/6/5/7 位与缓存请求，当前保持 unconfirmed。
  - id: S-TRIG-CHAIN-1
    source: AtomicsUnit/AtomicsUnit.sv
    line: 566
    hypothesis: >-
      backendTriggerCanFireVec_2 的寄存器赋值只显式依赖 tdata_1_chain/hit_1 与 tdata_2_chain/hit_2，没有传递 tdata_0_chain/hit_0 的前驱条件。若配置三段链式触发（trigger0.chain=1、trigger1.chain=1、trigger2.chain=0）且仅 trigger0 不命中而 trigger1/2 命中，生成逻辑会令 canFire2=hit1&&hit2，可能在首级未匹配时仍触发第 3 组动作；静态上怀疑 chain 依赖没有跨多个前驱传递。
    status: unconfirmed
    evidence: >-
      复核 AtomicsUnit.sv 561-588 与 AtomicsUnit.scala 220-248 确认 backendTriggerCanFireVec_2 只依赖 tdata_1_chain/hit_1 与 tdata_2_chain/hit_2，未传递 tdata_0_chain/hit_0；三段链 chain0=1,chain1=1,chain2=0 且 hit0=0,hit1=1,hit2=1 时生成逻辑会令 canFire2=1。当前全量 results/20261226T065908Z-e0910e6e 中 S-TRIGGER-MATCH-ACT（tests/test_batch3_trigger_match.py::test_scenario_trigger_match_act）为 PASS，其 chain_1_1_target2_hit1_hit2 样本（enables=(0,1,1,0), chains=(1,1,0,0)）确实观测到 trigger2 触发（trigger=1、breakPoint=1）；但 tests/trigger_model.py 的 trigger_can_fire 也采用仅相邻前驱的成对模型，因此该 PASS 只证明 DUT 与当前推断模型一致，不能判断多级 chain 语义是否正确。设计规格未定义跨多级 chain 传播，独立 Sdtrig TriggerCheckCanFire 合同缺失。缺：独立 Sdtrig/TriggerCheckCanFire chain 语义；下一步取得合同后，以 hit0=0,hit1=1,hit2=1 与全命中对照核对 trigger2 是否应被首级不命中阻断，当前保持 unconfirmed。
  - id: S-TRIG-WIDTH-1
    source: AtomicsUnit/AtomicsUnit.sv
    line: 321
    hypothesis: >-
      trigger 比较使用 io_dtlb_resp_bits_fullva[49:0] 与 tdata2[49:0]（matchType 0/2/3 三个分支均截断到 50 位），忽略 fullva[63:50] 与 tdata2[63:50]；在合法 64 位地址仅高 14 位不同、低 50 位相同的配置下可能产生误匹配并触发断点。设计规格 OBS-TRIGGER 已记录该宽度裁剪缺独立合同。
    status: unconfirmed
    evidence: >-
      复核 AtomicsUnit.sv 318-375、573-588 与 AtomicsUnit.scala 223-237 确认 matchType 0/2/3 均只比较 io_dtlb_resp_bits_fullva[49:0] 与 tdata2[49:0]，忽略高 14 位；matchType=1 恒不匹配、action 仅 0/1 分支生效。设计规格 OBS-TRIGGER（design 134）已记录该裁剪缺独立合同，验证规格 S-TRIGGER-MATCH-UNSPEC 为 deferred gap（verification 377-385）。当前全量 results/20261226T065908Z-e0910e6e 中 S-TRIGGER-MATCH-CMP/ACT（tests/test_batch3_trigger_match.py::test_scenario_trigger_match_cmp、::test_scenario_trigger_match_act）地址与 tdata2 高 14 位均为 0，不能区分高位忽略；无动态反证。缺：SdtrigExt/TriggerCmp 的 50/64 位比较宽度、matchType=1 与 action 编码独立合同；下一步取得合同后配置 fullva/tdata2 仅高 14 位不同及低位相同的成对样本，采样 toRob.trigger 与 exceptionVec_3，当前保持 unconfirmed。
  - id: S-STICKY-EXC-1
    source: AtomicsUnit/AtomicsUnit.sv
    line: 555
    hypothesis: >-
      atom_override_xtval 只在 reset 或 io_redirect_valid 时清零，resetFSM（459-467 行）与下一次 sta 接受都不清除它；完成一条 s_pm 异常事务后若没有 redirect，io_exceptionInfo_valid 会在事务回到 s_invalid 后继续保持为 1，并可能跨到下一笔正常事务仍为高。规格 FC-REDIRECT 明确把取消/清除边界标为 open，但静态上存在旧异常信息粘滞到后续事务的可疑路径。
    status: unconfirmed
    evidence: >-
      复核 AtomicsUnit.sv 555、908-924 与 AtomicsUnit.scala 455-467、472-482 确认 atom_override_xtval 只在 reset 或 io_redirect_valid 时清除，resetFSM 与下一次 sta 接受都不清除；s_pm 异常完成后 io_exceptionInfo_valid 保持到 redirect。当前全量 results/20261226T065908Z-e0910e6e 中 S-REDIRECT-EXINFO（tests/test_batch2_reset_redirect.py::test_scenario_redirect_exinfo）为 FAIL（M-REDIRECT-BITS），观测到异常事务写回后 valid 仍为 1 而 exceptionVec_13 被清零，已归档 docs/bugs/open/BUG-001-CASE-001-异常写回后exceptionInfo有效期间异常位被清零；该用例在 redirect 后启动正常事务，但未测试异常完成后不发 redirect 直接启动下一笔正常事务时旧 valid/bits 是否跨事务粘滞。设计规格 FC-REDIRECT（basis=open）未确认清除/保持边界，验证规格 S-REDIRECT-EXINFO 只定义 valid 保持与 redirect 后清 0。缺：独立 redirect/exceptionInfo 清除合同；下一步取得合同后，在不发 redirect 的条件下连续发起异常事务与正常事务，逐拍采样 exceptionInfo.valid/bits 与 toRob/toIntRf，并与 redirect 对照；当前保持 unconfirmed。
  - id: S-REDIRECT-CANCEL-1
    source: AtomicsUnit/AtomicsUnit.sv
    line: 437
    hypothesis: >-
      io_redirect_valid 仅通过第 555 行清除 atom_override_xtval，不改变 state/out_valid/data_valid/stdCnt/pdestValid/exceptionVec，也不阻止后续 dcache_req、toRob 或 toIntRf；若在途原子事务收到 redirect，DUT 仍会完成当前事务并写回。设计规格 FC-REDIRECT 将其列为开放合同，静态控制流显示取消范围仅覆盖 exceptionInfo.valid，未覆盖在途请求与写回。
    status: unconfirmed
    evidence: >-
      复核 AtomicsUnit.sv 437-555、904-924 与 AtomicsUnit.scala 420-467、472-482 确认 io_redirect_valid 仅清除 atom_override_xtval，不改变 state/out_valid/data_valid/stdCnt/pdestValid/exceptionVec，也不阻止后续 dcache_req、toRob 或 toIntRf；在途 redirect 仍会完成当前事务。设计规格 FC-REDIRECT（basis=open）与验证规格 S-REDIRECT-CANCEL（deferred gap，verification 322-331）明确取消边界缺独立合同。当前全量 results/20261226T065908Z-e0910e6e 的 S-REDIRECT-EXINFO（tests/test_batch2_reset_redirect.py::test_scenario_redirect_exinfo，FAIL）只在异常完成后或与写回同拍施加 redirect，未覆盖 s_tlb/s_cache_req/s_cache_resp/s_finish 在途 redirect 的取消副作用；闭包用例 tests/test_functional_coverage_closure.py::test_closure_redirect_clears_all_exception_kinds 也只覆盖异常清除。缺：ROB/后端取消边界合同；下一步取得合同后在 TLB 等待、s_cache_req、s_cache_resp、s_finish 分别施加 redirect，观察是否继续请求/写回并与无 redirect 对照；当前保持 unconfirmed。
  - id: S-EXC-SBUF-FLUSH-1
    source: AtomicsUnit/AtomicsUnit.sv
    line: 904
    hypothesis: >-
      io_flush_sbuffer_valid 在 !io_flush_sbuffer_empty 且 state 属于 {s_tlb_and_flush_sbuffer_req, s_pm, s_wait_flush_sbuffer_resp} 时无条件拉高；s_pm 即使因对齐异常、触发断点、TLB 异常或 PMP/MMIO 直接进入 s_finish，也会向外部发出一次 flush_sbuffer 请求。静态上怀疑故障原子事务产生不必要的 sbuffer 副作用，需确认 sbuffer 对 flush 请求的合同。
    status: unconfirmed
    evidence: >-
      复核 AtomicsUnit.sv 389-391、402-403、475-490、904-906 与 AtomicsUnit.scala 287-307、510-515 确认 io_flush_sbuffer_valid 在 !empty 且 state∈{s_tlb_and_flush_sbuffer_req,s_pm,s_wait_flush_sbuffer_resp} 时无条件拉高；s_pm 因对齐/页错误/触发断点进入 s_finish 时仍会拉 flush。设计规格 FC-SBUF-FLUSH（inferred）按状态与 empty 定义 valid，未区分正常/异常路径；验证规格 S-SBUF-EMPTY/S-SBUF-WAIT（verification 237-255）只覆盖合法无异常事务。当前全量 results/20261226T065908Z-e0910e6e 的 S-SBUF-EMPTY/S-SBUF-WAIT（tests/test_batch2_sbuf_cache.py::test_scenario_sbuf_empty、::test_scenario_sbuf_wait）与闭包用例 tests/test_functional_coverage_closure.py::test_closure_sbuf_flush_site_masks 均为 PASS，但没有在 s_pm 异常路径且 empty=0 时采样 flush 脉冲，不能反证该副作用。缺：sbuffer 对异常原子事务 flush 请求的独立合同；下一步保持 empty=0 构造未对齐/页错误/触发断点事务与正常事务对照，逐拍比较 io_flush_sbuffer_valid 与状态，取得合同后再判定；当前保持 unconfirmed。
  - id: S-FEEDBACK-NONFIRE-1
    source: AtomicsUnit/AtomicsUnit.sv
    line: 589
    hypothesis: >-
      io_feedbackSlow_valid 是 io_in_valid 的两级寄存延迟（589-590 行、907 行），不要求 io_in_ready 或 io_in_fire；当 io_in_valid 在 ready=0 的活跃状态保持高两个周期以上（例如非 AMOCAS.Q 的 FSM 忙碌期被上游保持 valid），feedbackSlow.valid 会连续拉高，尽管没有 sta uop 被接受。源码注释称反馈应在收到请求后发送，静态上存在对未接受 uop 产生重复慢速反馈的可疑行为。
    status: unconfirmed
    evidence: >-
      复核 AtomicsUnit.sv 589-590、907 与 AtomicsUnit.scala 484-495 确认 io_feedbackSlow_valid 是 io_in_valid 的两级寄存延迟，不依赖 io_in_ready 或 io_in_fire。当前全量 results/20261226T065908Z-e0910e6e 中 S-WB-FEEDBACK-VALID（tests/test_batch3_feedback.py::test_scenario_wb_feedback_valid）为 PASS；其合法 schedule 在 ready=0 的活跃期连续保持 io_in_valid=1（cycles 7-9），独立两级延迟模型期望 feedbackSlow.valid 拉高，DUT 逐拍匹配，证明对未接受 valid 也产生反馈这一事实存在。该行为与当前推断要求 FC-WB-FEEDBACK（design 118、331-341，basis=inferred）一致，但源码注释称反馈应在收到请求后发送，且 RSFeedback 消费者合同缺失（OBS-FEEDBACK）；因此无法判断其是否为需求允许。缺：独立 RSFeedback 消费者合同与 hit/robIdx/sqIdx/lqIdx 身份位合同；下一步取得合同后确认反馈应按 valid 还是 fire 计数，并补充 fire/ready 对照与身份位观察；当前保持 unconfirmed。
  - id: S-QSIZE-UNINIT-1
    source: AtomicsUnit/AtomicsUnit.sv
    line: 187
    hypothesis: >-
      128 位 amo_data/amo_cmp 在 Q 尺寸分支高 64 位取自 rs2_h/rd_h（881-884、895-896 行），而 rs2_h/rd_h 只在 std uopIdx 2/3 被写入（615-630 行）；若合法域允许非 AMOCAS 的 Q 尺寸原子（按设计规格 FC-ACCEPT-STD 仅给 1 个 std uopIdx=0，rs1 仅收集到 rd_l），则高 64 位将使用未由该事务 std 收集的残留/随机 rs2_h/rd_h，造成 128 位广播数据或比较值错误。需先确认 LSUOpType 是否可能产生非 AMOCAS.Q 的合法编码。
    status: unconfirmed
    evidence: >-
      复核 AtomicsUnit.sv 187、615-630、873-890 与 AtomicsUnit.scala 103-106、131-132、326-351、592-594 确认非 AMOCAS Q 尺寸时 _io_dcache_req_bits_amo_data_T_12=rd_l，amo_data={rs2_h,rd_l}、amo_cmp={rd_h,rd_l}，而 rs2_h/rd_h 只由 std uopIdx=2/3 写入；按 FC-ACCEPT-STD（design 214-224，inferred）非 AMOCAS 只需 1 个 uopIdx=0 std，故高 64 位会使用旧值或未初始化寄存器值。当前全量 results/20261226T065908Z-e0910e6e 的 S-ACCEPT-STD-NONCAS（tests/test_batch1_accept.py::test_scenario_accept_std_noncas）只覆盖 B/H/W/D 非 AMOCAS 尺寸，S-ACCEPT-STD-CAS-Q 只覆盖 AMOCAS.Q，没有非 AMOCAS Q 合法样本；因此未运行区分实验。缺：独立 LSUOpType/ISA 合法域资料确认非 AMOCAS Q 是否可由发射级合法产生（若非法则应记 out-of-domain 并由发射/译码层承接）；下一步取得编码合同后，先以前一笔事务写入不同 rs2_h/rd_h 残留值，再发非 AMOCAS Q 单 std 事务，比较 amo_data/amo_cmp 高 64 位是否随残留变化；当前保持 unconfirmed。
```

## 后续实验

动态复核结论：S-TLB-MISS-LATCH-1 已通过现有 S-TLB-REQ-FILTER 用例的定向波形重跑确认 miss 响应会锁存 fullva 并置异常位，但 FC-TLB-RESP 为 inferred，现有 PASS 判据未覆盖该字段，保持 unconfirmed 并列出补充判据；S-TLB-ALIGN-FULLVA-1 的机制已由源码确认，现有用例缺少低位对齐位不同的区分样本，保持 unconfirmed。S-TRIG-CHAIN-1、S-FEEDBACK-NONFIRE-1 已有当前全量 PASS 节点观测到静态描述的行为，但推断模型与 RTL 同源且缺独立合同，仍保持 unconfirmed。其余候选的缺失证据与下一实验已逐条记录在 evidence 中；取得独立规格/合同并确认要求后再补充区分样本、发布 rtl 或 ruled-out 结论，不能用换标签消除残余。
