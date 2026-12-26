
# LoadUnitS2 静态候选审查

## 审阅范围与来源

本阶段按 `guide_doc/ut_static_review.md` 对已盘点的真实 RTL 逐文件静态审阅，并在阶段 16 按 `guide_doc/ut_waveform.md` 对每个候选复核合法可达性、独立要求与动态原件；不修改 RTL，不伪造 run/nodeid/波形。盘点由 `UTProject(action="inspect")` 固定为两份 RTL：

| 来源路径 | sha256 | 实际审阅范围 | 关联依据 |
|---|---|---|---|
| `LoadUnitS2/LoadUnitS2.sv` | `0f2dc36d60fb2620bfce24e42fec7de0bf5d88be99ca372aa43fa5042f319c66` | 全文 1136 行（端口 1-378，组合逻辑 395-717，时序与初始化 680-983，输出赋值 984-1134） | `ut_project/docs/spec/design/LoadUnitS2.md`、`LoadUnitS2/design__load-s2.md` |
| `LoadUnitS2/NewLoadUnit.scala` | `02e6616754d9c8a414fcb56357c8f9d77e2ffa3f9f9432a2af38c4fae5e1bf05` | S2 类 818-1302 行（IO 818-888，S2 组合/时序逻辑 890-1301；另对照 S3 起始 1304-1306 的边界与父块连接 2100-2287） | `LoadUnitS2/design__load-s2.md`、`LoadUnitS2/verification__README.md` |

本轮 `document_mode=derive`、`documents={}`，没有独立设计 owner 合同；因此以下判断只区分“RTL 内部一致/与 Scala 一致/与摘要冲突/观察缺口/承接层”，不把任何候选标为已动态确认。阶段 16 使用的原件：既有签名全量 `results/20261226T063011Z-6e58097b`（332 PASS / 1 UNCERTAIN，seed 138496）与静态候选定向运行 `results/20261226T063857Z-f5985f4f`（4 UNCERTAIN，真实 DUTLoadUnitS2，seed 138496）。该原生构建的 `waveform_errors` 报告 `Native DUT produced no waveform`，因此没有任何候选满足 `rtl` 状态所需的真实 FAIL 节点 + WaveInfo 波形证据；所有依赖独立要求裁定的候选保持 `unconfirmed`。

## 逐源与逐项分析

### LoadUnitS2/LoadUnitS2.sv

- **接口与位宽**：端口表 46-378 与设计规格 §2 的 331 个端口盘点一致；`mask[15:0]`、`vaddr[49:0]`、`fullva[63:0]`、`paddr[47:0]`、`gpaddr[63:0]`、`uop_robIdx`/`uop_lqIdx`/`uop_sqIdx`/`waitSqIdx`、`exceptionVec` 导出子集、`tlbAccessResult[2:0]`、`pbmt[1:0]`、`pftType[1:0]` 均与输入盘点吻合。除 `io_perf_0..3_value[5:0]` 由 1-bit 事件零扩展（见候选 S-PERF-WIDTH-1）外，未发现赋值宽度被隐式截断；未导出字段属于规格已登记的 S2-OBS-GAP，不把端口现状当作需求关闭。
- **时钟、复位与时序**：`pipeOutValid` 在 680-686 行异步高有效 reset 清零；`pipeOutBits_*` 与 `io_perf_*` 在 718-867 行无复位分支，仅在 `io_pipeIn_valid` 时更新或每拍移位；初始化块 868-983 行只对 `pipeOutValid` 置 0（`RANDOMIZE_REG_INIT` 下其余寄存器随机）。与设计规格 §3.1/§4 风险 5 一致，复位后首个有效事务前 payload/perf 无规范初值，保留为 S-RESET-PAYLOAD-1 候选。
- **kill 与输出 valid**：397-408 行 `_kill_T_6` 由 redirect.valid 与 robIdx 环年龄/level/isFormer 组合；685 行 `pipeOutValid <= ~(_kill_T_6 | instrType[2]) & pipeIn_valid`。与 Scala 924/1168-1170 的 `kill || endPipe` 在 `endPipe=isPrefetch` 下同构；但摘要 §8 写抑制条件为 `kill | isHwPrefetch`，且生成 RTL 无 ready 端口而 Scala 1223 行有 `pipeIn.ready = !pipeOutValid || kill || endPipe || pipeOut.ready`，保留为 S-PIPE-HWPREF-1 与 S-PIPE-READY-1。
- **forward 覆盖与分类**：441-452 行 `sqDataInvalid/forwardInvalid/mshrForwardDenied/tldForwardDenied/*Corrupt` 与 Scala 977/984/1008-1013 一致；453-521 行 `fullForward`（SQ/Sbuffer/Uncache 三路掩码或后与 mask 判零并 `& ~sqDataInvalid`，MSHR 项与 TLD valid 项）与 `needDCacheAccess = ~fullForward & ~isUncache & ~uncacheReplay` 与 Scala 971-1020 一致；409-419 行 `pmpUnaccessable/isNC/isMMIO` 与 Scala 940-944 的 bit 语义一致（`exceptionVec_5/13/21` 对应 load access/page/guest-page fault），但 `pmpUnaccessable` 含 Scala 940 的 HLVX 项而摘要 §4 省略，保留为 S-PMPU-HLVX-1。
- **异常与 cause**：420-440 行 `af/am/hwe/exception` 与 Scala 948-965 一致；524-580 行 `nuke/troubleMaker/cause_0..11` 与 Scala 1037-1049、1126-1142 逐项一致，含 `cause_3` 的 `specialModeReplay` 不受 `troubleMaker` 门控（Scala 1132 与摘要 §5 均如此）。检查了 Verilog 运算符优先级：`==` 高于 `&`、`>` 高于 `^`，`{cause_0..cause_6} == 7'h0`、`flag ^ redirectFlag ^ (value > redirectValue)`、`cause_5 & ({...} == 0)` 等括号语义与 Scala 一致。摘要 §5/§9 的 `trigger==1` 项在 RTL/Scala 的 `exception`、`dcacheKill`、`prefetchTrain` 中均未出现，保留为 S-CAUSE-TRIGGER-1。
- **fast replay 与状态**：667-668、801-843 行 `rrBankConflictFastReplay`、`shouldFastReplay`、`causeOrR`、`troubleMaker`、`matchInvalid`、`shouldWakeup`、`shouldWriteback` 与 Scala 1085-1095、1143-1161、1196-1209 逐项一致；cause 优先级映射（0=uncache，1=forwardInvalid，2=addrInvalid，3=TLB miss，4=sqDataInvalid，5=mshrNack，6=dcacheMiss，8=bankConflict，9=RAR nack，10=RAW nack，11=nuke）与 Scala `hasHigherPriorityCauses` 的 take(index) 语义一致。摘要 §7 的 `~isSwPrefetch`、`trigger==1`、`| isSwPrefetch` 项与 RTL 不一致，保留为 S-STATUS-WAKE-1 与 S-STATUS-SWPREF-WB-1。
- **查询、训练与 perf**：559-560、669-671、1092-1114 行 RAR/RAW 查询 valid/dataValid/nc/mask/字段与 Scala 1103-1122、1231-1234 一致，但生成端口相对 Scala `LoadNukeQueryReq` 缺 `raw.nc`、`rar.mask/isRVC/ftqPtr/ftqOffset` 及两侧 `pc/debugInfo/tracertlInfo`，保留为 S-QUERY-RAW-NC-1；1115-1130 行 `prefetchTrain` 与 Scala 1238-1248 一致（缺 `pc/refillLatency` 为已登记 OBS-PREFETCH-PC）；859-866、1131-1134 行 perf 两级寄存与 `{5'h0, REG_1}` 输出与 Scala 1295-1300 的四个事件条件一致，其中 865 行 `perf_3` 因 `isHwPrefetch` 要求 `instrType[2]` 而 `cause_6` 要求 `~instrType[2]` 结构恒 0，即已登记 LSU-HWPF-MISS-001（S-PERF3-1）。
- **组合输出**：1076 行 `unalignTailValid`、1077-1089 行 `dcacheKill`、1090-1091 行 `rrBankConflictFastReplayCandidate` 与 Scala 1196-1199、1225-1228 一致；摘要 §9 的 `trigger==1` 项差异并入 S-CAUSE-TRIGGER-1。未发现多驱动、漏赋值或未声明信号；所有导出输出在 984-1134 行均有唯一 assign。

### LoadUnitS2/NewLoadUnit.scala（S2 区段）

- **结构与接口**：818-888 行 `class LoadUnitS2` 的 IO 与生成 RTL 对照显示：Scala 存在 `io.kill`、`io.specialMode`、`pipeIn.ready`/`pipeOut.ready`、`dcacheResp.ready`、`debugInfo.*`、`prefetchTrain.pc/refillLatency`、`nukeQueryReq.pc/debugInfo/tracertlInfo` 等字段，而生成 RTL 端口表缺失或裁剪，属于已登记 S2-OBS-GAP/S2-OBS-QUERY-EXTRA/S2-OBS-PREFETCH-PC；父块 2100-2287 行将 s2.io.rar/rawNukeQueryReq 直接连到 io.rar/rawNukeQuery.req（2200-2201），并以 s2<>s1、s3<>s2 批量连接（2112-2115）。本阶段只记录实际导出面，不补造输入。
- **控制/状态/时序**：S2 无持久队列或存储体，只有 `pipeOutValid`（RegInit false，1166-1170）和 `pipeOutBits`（Reg，1216）以及 perf 寄存器（1295-1301）。`when (kill || endPipe) pipeOutValid := false` 与生成 RTL 的 `~(kill | instrType[2]) & pipeIn_valid` 在无背压假设下同构；Scala 1223 行的 ready 表达式未出现在生成 RTL，保留为 S-PIPE-READY-1。异常与 trigger 不抑制输出（Scala 注释与 1168-1170 行不依赖 exception/trigger），与摘要 §1 一致；trigger 与 `exceptionVec` 的关系仍是摘要冲突（S-CAUSE-TRIGGER-1）。
- **位宽/观察**：`stageInfo.pmp.get := pmp` 完整 PMP bundle 仅导出 `pmp_mmio`；`stageInfo.uop.exceptionVec` 仅导出子集；`LoadNukeQueryReq` 两侧字段被裁剪；`TrainReqBundle` 缺 `pc/refillLatency`；`perfEvents` 四项中 `s2_hw_pf_miss` 与 RTL `perf_3` 条件相同，保留为 S-PERF3-1。未发现 S2 区段相对生成 RTL 的额外未登记控制逻辑差异。

## 候选清单

以下候选保留原始可证伪假设、RTL 证据与合法触发条件；阶段 16 已逐项复核合法可达性、独立要求和真实原件，并仅对能区分假设且确有必要的项执行定向动态观察（`results/20261226T063857Z-f5985f4f`），其余复用既有签名全量 `results/20261226T063011Z-6e58097b` 的真实 nodeid。所有观察用例均标记 `uncertain`，不把 RTL 侧观察当作 PASS，也不按 RTL 擅改摘要要求。

```yaml
kind: static_review
dut: LoadUnitS2
sources:
  - path: LoadUnitS2/LoadUnitS2.sv
    review: 已逐项检查端口位宽、kill/valid 时序、forward 覆盖、NC/MMIO 分类、AF/AM/HWE、cause_0..11、fast replay、查询、prefetchTrain、perf 与复位/初始化；发现 1 个已登记结构恒 0 缺陷、多个已登记摘要冲突、3 个新增观察/宽度候选及 1 个复位边界候选；阶段 16 已复核动态可达性与证据，均保持 unconfirmed 或 out-of-domain，无 rtl 确认。
  - path: LoadUnitS2/NewLoadUnit.scala
    review: 已逐项对照 S2 类 818-1302 行的 IO、组合逻辑、寄存器与 perf 事件生成，并核对父块 2100-2287 行连接；控制/状态与生成 RTL 基本同构，确认 Scala 端口/字段裁剪与生成 RTL 的差异（kill/specialMode/ready/debugInfo/pc/refillLatency/query 额外字段），并定位 pmpUnaccessable HLVX 项、trigger 与摘要差异的来源；阶段 16 复核父块 rar/raw 查询连接与 ready 表达式作为承接依据。
candidates:
  - id: S-PERF3-1
    source: LoadUnitS2/LoadUnitS2.sv
    line: 865
    hypothesis: "io_perf_3_value 的事件条件为 pipeIn_valid & isHwPrefetch & ~kill & cause_6，但 isHwPrefetch 要求 instrType[2]=1 而 cause_6 经 troubleMaker 要求 instrType[2]=0，结构上恒为 0，硬件预取 miss 性能事件永远不计数。"
    status: unconfirmed
    evidence: "已登记 LSU-HWPF-MISS-001（LoadUnitS2/verification__README.md:112、design__load-s2.md:131-135；当前基线标注 unverified）。RTL 结构证据：LoadUnitS2.sv:716-717 isHwPrefetch 要求 instrType[2]=1，548-549 troubleMaker 要求 ~instrType[2]，572-574 cause_6 受 troubleMaker 门控，865 perf_3 与 1134 零扩展。动态观察：定向 run results/20261226T063857Z-f5985f4f 节点 tests/test_static_candidates.py::test_static_perf3_hw_prefetch_miss_observation（UNCERTAIN，call passed，真实 DUTLoadUnitS2，seed 138496）驱动合法硬件预取 miss（instrType=4,pftType=0,valid=1,kill=0,dcacheResp.miss=1），t+2 观察 perf_0=1、perf_1=0、perf_2=1、perf_3=0；配对非预取 miss 对照 perf_1=1、perf_3=0，软件预取 miss perf_2=0、perf_3=0。既有全量 results/20261226T063011Z-6e58097b 节点 tests/test_cause.py::test_cause_memory_need_dcache_gate[cause8-tm0-blocked---bits_cause_8-] 亦观察到 perf_2=1、perf_3=0。缺失证据：独立性能 owner 对 s2_hw_pf_miss 事件要求的书面合同/裁定与满足 confirmed requirement 的真实 FAIL 节点；该原生构建 waveform_errors 报告 Native DUT produced no waveform，无波形原件，故不能标 rtl。下一实验：取得性能 owner 独立期望并产出 waveform-enabled 构建，用独立期望 FAIL 节点与 WaveInfo 窗口确认。"
  - id: S-PIPE-HWPREF-1
    source: LoadUnitS2/LoadUnitS2.sv
    line: 685
    hypothesis: "pipeOutValid 在任意 instrType[2]=1 的预取上抑制，而摘要 §8 只要求 kill | isHwPrefetch 抑制；对软件预取（instrType[2]=1 且 pftType[1]=1）RTL 输出 valid=0 而摘要期望 valid=1。"
    status: unconfirmed
    evidence: "已登记 BEH-PIPE-HWPREF（ut_project/docs/spec/design/LoadUnitS2.md §3.4、§4 风险 3；verification spec S-PIPE-HWPREF-END gap）。RTL 证据：LoadUnitS2.sv:685 ~(_kill_T_6 | instrType[2]) & pipeIn_valid；Scala 925/1168 endPipe=isPrefetch、1223 ready；摘要 design__load-s2.md:119 写 ~(kill | isHwPrefetch)。动态观察：定向 run results/20261226T063857Z-f5985f4f 节点 tests/test_static_candidates.py::test_static_prefetch_valid_and_status_observation（UNCERTAIN，call passed）驱动软件预取（instrType=4,pftType=2）与硬件预取（instrType=4,pftType=0），下一拍 io_pipeOut_valid 均为 0（RTL/Scala 侧），普通 load 对照为 1；既有全量 results/20261226T063011Z-6e58097b 节点 tests/test_train.py::test_train_exported_bits_fields[full-prefetch-not-hw---] 与 [hw-prefetch-candidate---] 同样驱动并断言 valid=0。缺失证据：设计 owner 对全预取 endPipe 与摘要 isHwPrefetch 口径的书面裁定（无 confirmed requirement、无 FAIL 节点、无波形）。下一实验：owner 裁定后按独立期望补齐/修正比较，不按 RTL 擅改摘要要求。"
  - id: S-PMPU-HLVX-1
    source: LoadUnitS2/LoadUnitS2.sv
    line: 410
    hypothesis: "pmpUnaccessable 额外包含 pmp_instr & (&fuOpType[6:5]) & ~fuOpType[0] 的 HLVX 项，而摘要 §4 只定义 pmp_ld & tlbAccessResult[1]；在 pmp_ld=0、pmp_instr=1、fuOpType 命中该模式且 tlbAccessResult[1]=1 时 RTL 置 AF(exceptionVec_5)，摘要 oracle 期望不置 AF。"
    status: unconfirmed
    evidence: "已登记 BEH-PMPU-CONFLICT（design spec §3.4、§4 风险 3；verification spec S-AF-PMP-HLVX gap）。RTL 证据：LoadUnitS2.sv:409-411；Scala NewLoadUnit.scala:940 isHlvx(uop.fuOpType)；摘要 design__load-s2.md:45 省略该项。动态观察：既有全量 results/20261226T063011Z-6e58097b 节点 tests/test_functional_refinement.py::test_pmp_instr_hlvx_hit_conflict_observation（UNCERTAIN，call passed，真实 DUTLoadUnitS2）驱动 pmp_instr=1、pmp_ld=0、fuOpType=0x060、tlbAccessResult=0b010，观察到 shouldWakeup=0、shouldWriteback=1、dcacheKill=1，在无其他异常来源下推出 exceptionVec_5=1（RTL/Scala 侧），与摘要预测 0 分歧；同 run 节点 tests/test_functional_refinement.py::test_pmp_instr_nonhlvx_and_hlvx_miss_do_not_set_af[instr-hlvx-miss---] 对照 tlb hit=0 时 exceptionVec_5=0。缺失证据：design owner 对 HLVX 项是否属独立要求的书面裁定；无 confirmed requirement、无 FAIL 节点、无波形。下一实验：owner 裁定 isHlvx 独立定义后补成对检查与波形证据。"
  - id: S-STATUS-WAKE-1
    source: LoadUnitS2/LoadUnitS2.sv
    line: 713
    hypothesis: "shouldWakeup 使用 ~instrType[2]（全部预取）而摘要 §7 使用 ~isSwPrefetch；对硬件预取（instrType[2]=1, pftType[1]=0）摘要允许 wakeup 而 RTL 强制 0。shouldWriteback 在 RTL 中只含 shouldWakeup|exception|matchInvalid，摘要 §7 还含 trigger==1 与 isSwPrefetch，存在期望分歧。"
    status: unconfirmed
    evidence: "已登记 BEH-STATUS-CONFLICT（design spec §3.4、§4 风险 3；verification spec S-STATUS-WAKE-CONFLICT gap）。RTL/Scala 证据：LoadUnitS2.sv:713-715、846-857；Scala 1160-1161 shouldWakeup=!shouldReplay&&!isUncache&&!exception&&!isPrefetch、shouldWriteback=shouldWakeup||exception||matchInvalid；摘要 design__load-s2.md:107-110 写 ~isSwPrefetch 与 trigger==1 项。动态观察：定向 run results/20261226T063857Z-f5985f4f 节点 tests/test_static_candidates.py::test_static_prefetch_valid_and_status_observation（UNCERTAIN，call passed）观察到硬件预取 shouldWakeup=0（摘要 ~isSwPrefetch 预测 1）、软件预取 shouldWakeup=0；节点 tests/test_static_candidates.py::test_static_trigger_conflict_observation 观察到仅 trigger=1 时 shouldWakeup=1（摘要 gen 含 trigger 预测 0）、trigger+isNC 时 shouldWakeup=0、shouldWriteback=0（摘要 trigger 项预测 1）；既有全量 results/20261226T063011Z-6e58097b 节点 tests/test_train.py::test_train_exported_bits_fields[hw-prefetch-candidate---] 与 [full-prefetch-not-hw---] 驱动同类 prefetch 且通过 RTL 侧模型比较。缺失证据：design owner 对摘要 §7 与 RTL/Scala 口径的书面裁定；无 confirmed requirement、FAIL 节点与波形。下一实验：owner 裁定后更新独立 expected。"
  - id: S-STATUS-SWPREF-WB-1
    source: LoadUnitS2/LoadUnitS2.sv
    line: 846
    hypothesis: "摘要 §7 的 shouldWriteback 显式含 | isSwPrefetch，RTL 846-857 行未含该独立项；对软件预取（instrType[2]=1, pftType[1]=1）且无 exception/matchInvalid 的合法事务，摘要期望 shouldWriteback=1，RTL 得 shouldWakeup=0 | exception=0 | matchInvalid=0 = 0。"
    status: unconfirmed
    evidence: "新增候选（关联 BEH-STATUS-CONFLICT）。RTL/Scala 证据：LoadUnitS2.sv:846-857；Scala 1161 shouldWriteback 不含独立 isSwPrefetch 项；摘要 design__load-s2.md:108-110 显式含 | isSwPrefetch。动态观察：定向 run results/20261226T063857Z-f5985f4f 节点 tests/test_static_candidates.py::test_static_prefetch_valid_and_status_observation（UNCERTAIN，call passed）驱动软件预取（instrType=4,pftType=2，无 exception、matchInvalid=0），观察到 shouldWakeup=0、shouldWriteback=0（RTL/Scala 侧；摘要预测 1），普通 load 对照 shouldWriteback=1；既有全量 results/20261226T063011Z-6e58097b 节点 tests/test_train.py::test_train_exported_bits_fields[full-prefetch-not-hw---] 亦驱动软件预取并通过 RTL 侧模型比较。缺失证据：design owner 确认软件预取是否需写回（无 confirmed requirement、FAIL 节点、波形）。下一实验：取得 owner 裁定后按独立期望复验。"
  - id: S-CAUSE-TRIGGER-1
    source: LoadUnitS2/LoadUnitS2.sv
    line: 430
    hypothesis: "摘要 §5 的 gen 含 trigger==1、§9 dcacheKill 含 trigger==1 且 prefetchTrain.valid 用 ~gen.orR，而 RTL 的 exception（430-440）不含 uop_trigger、dcacheKill（1077-1089）无 trigger 项、prefetchTrain.valid（1115-1119）用 ~exception；当 uop_trigger!=0 且无其他异常时，摘要期望 dcacheKill=1 且抑制 prefetchTrain，RTL 期望 dcacheKill=0 且不抑制。"
    status: unconfirmed
    evidence: "已登记为 design spec §3.5 未决项与 §4 风险 3（影响 S2-CAUSE-GATING/S2-MISC/S2-TRAIN；verification spec S-CAUSE-TRIGGER-CONFLICT gap）。RTL/Scala 证据：LoadUnitS2.sv:430-440 exception 不含 uop_trigger、1077-1089 dcacheKill 无 trigger 项、1115-1119 prefetchTrain.valid 用 ~exception；Scala 961-965、1227、1238；摘要 design__load-s2.md:59、141、144 含 trigger==1 且 prefetchTrain 用 ~gen.orR。动态观察：定向 run results/20261226T063857Z-f5985f4f 节点 tests/test_static_candidates.py::test_static_trigger_conflict_observation（UNCERTAIN，call passed）驱动 uop_trigger=1、entrance=0x20、无其他异常，观察到 troubleMaker=1、causeOrR=0、dcacheKill=0、prefetchTrain.valid=1、shouldWakeup=1、shouldWriteback=1（RTL 侧）；配对 trigger=0 对照输出一致；trigger+pbmt=1 观察到 troubleMaker=1、cause_0=1、shouldWriteback=0（摘要预测 troubleMaker=0、cause_0=0、shouldWriteback=1）。既有全量 results/20261226T063011Z-6e58097b 节点 tests/test_pipe.py::test_pipe_advance_with_exception_or_trigger[trigger] 亦断言 dcacheKill=0。缺失证据：design owner 对 trigger 是否进入 gen/dcacheKill/prefetchTrain 的书面裁定；无 confirmed requirement、FAIL 节点、波形。下一实验：owner 裁定后补独立期望比较。"
  - id: S-QUERY-RAW-NC-1
    source: LoadUnitS2/LoadUnitS2.sv
    line: 1101
    hypothesis: "Scala 将同一 LoadNukeQueryReq（含 nc/mask/isRVC/ftqPtr/ftqOffset/pc/debugInfo 等）赋给 rar 与 raw 两路查询，但生成 RTL 的 raw 端口缺 nc（仅 rar 有 nc），rar 端口缺 mask/isRVC/ftqPtr/ftqOffset，两路均缺 pc/debugInfo/tracertlInfo；若 LQ 的 RAW 消费者需要 nc 或 RAR 消费者需要地址/指令元数据，本层导出字段不足以传递语义。"
    status: unconfirmed
    evidence: "新增候选，扩展已登记 OBS-QUERY-EXTRA。RTL/父块证据：端口 LoadUnitS2.sv:340-363（raw 无 nc；rar 无 mask/isRVC/ftqPtr/ftqOffset；两路均无 pc/debugInfo/tracertlInfo）、赋值 1092-1114；Scala NewLoadUnit.scala:1105-1118 与 1231-1234 将同一 LoadNukeQueryReq 赋给 rar/raw；父块 NewLoadUnit.scala:2200-2201 将 s2.io.rar/rawNukeQueryReq 直接连到 io.rar/rawNukeQuery.req。动态观察：既有全量 results/20261226T063011Z-6e58097b 节点 tests/test_status.py::test_status_fields_match_invalid_gate_and_passthrough[state-fields-passthrough---] 驱动 NC replay 并观察到 rar_nuke_query.bits_nc=1、raw_nuke_query 无 nc 字段且 bits_dataValid=1（查询 valid/dataValid 实际执行）；本层端口面为实际导出事实。缺失证据：LQ 的 RAW 消费者是否消费 nc 及 RAR 消费者是否需要地址/指令元数据的查询合同（输入未提供 LQ 消费者源码/合同，无 owner 裁定）。下一实验：向 LQ owner 索取查询字段合同并在 NewLoadUnit 集成层核对 raw/rar 消费者连接；本层不可观察字段不伪造结论。"
  - id: S-PERF-WIDTH-1
    source: LoadUnitS2/LoadUnitS2.sv
    line: 1131
    hypothesis: "io_perf_0..3_value 为 6-bit 输出，但 1131-1134 行均以 {5'h0, io_perf_*_value_REG_1} 驱动，上 5 位结构恒 0，任何事件只能表达 0/1；若性能消费者期望计数或 >1 的数值，则该路径发生位宽截断。"
    status: unconfirmed
    evidence: "新增候选。RTL 证据：LoadUnitS2.sv:672-679 1-bit REG/REG_1、859-866 两级寄存、1131-1134 {5'h0, io_perf_*_value_REG_1} 零扩展；Scala NewLoadUnit.scala:1295-1301 仅生成事件条件。动态观察：既有全量 results/20261226T063011Z-6e58097b 节点 tests/test_api_functional.py::test_api_idle_payload_hold_and_two_stage_perf 观察到 6-bit 输出 event_0_value=1、event_1/2/3_value=0；定向 run results/20261226T063857Z-f5985f4f 节点 tests/test_static_candidates.py::test_static_perf3_hw_prefetch_miss_observation 观察到 event_2_value=1、event_3_value=0，上 5 位结构为 0。缺失证据：性能消费者/性能 owner 对 6-bit 字段是脉冲事件还是累计计数的合同（输入未提供消费者实现/合同）。下一实验：取得性能 owner/父块消费者合同；若需累计则在父块/集成层核对并补齐，不以当前端口形状替代需求。"
  - id: S-PIPE-READY-1
    source: LoadUnitS2/LoadUnitS2.sv
    line: 685
    hypothesis: "生成 RTL 无 pipeIn/pipeOut ready 端口，pipeOutValid 仅按 ~kill & pipeIn_valid 更新；Scala 1223 行存在 pipeIn.ready = !pipeOutValid || kill || endPipe || pipeOut.ready 的背压保持逻辑。若父块 S3 可拉低 pipeOut.ready 或存在下游背压，生成 RTL 无法暂停，可能覆盖未消费 beat 或使上游无法得知反压。"
    status: out-of-domain
    evidence: "与已登记 OBS-PIPE-READY / S-OOD-BACKPRESSURE 关联。独立依据：实际生成 RTL 端口表 LoadUnitS2.sv:49-108 仅含 valid/bits、无 pipeIn/pipeOut ready 输入输出，680-686 pipeOutValid 仅由 kill/instrType[2]/pipeIn_valid 更新；Scala NewLoadUnit.scala:1223 有 io_pipeIn.ready 表达式且 2112-2115 通过 s2<>s1、s3<>s2 批量连接（父块 Scala 有 ready 端口）。承接范围：NewLoadUnit/S3 集成与背压/接口 owner 确认 soc-split 裁剪与下游 pipeOut.ready 合同；本层按每拍推进协议验证，背压暂停/保持不在本层责任内（verification spec S-OOD-BACKPRESSURE、S-OOD-UPPER-INTEGRATION）。本层无 ready 端口故无本层动态实验可区分下游背压；不将父块行为宣称为已排除。"
  - id: S-RESET-PAYLOAD-1
    source: LoadUnitS2/LoadUnitS2.sv
    line: 718
    hypothesis: "reset 只异步清零 pipeOutValid（680-686），pipeOutBits_* 与 io_perf_* 在 718-867 行无复位分支；复位后首个有效事务前若消费者在无效拍读取 payload/perf，会看到复位前保持值或随机初始化值，而非规范值。"
    status: unconfirmed
    evidence: "已登记 S2-RESET（basis inferred，next_action 待 owner 确认；verification spec S-RESET-PAYLOAD-PERF gap）。RTL 证据：LoadUnitS2.sv:680-686 仅 pipeOutValid 异步 reset，718-867 pipeOutBits/io_perf 无复位分支，868-983 initial 仅置 pipeOutValid=0。动态观察：定向 run results/20261226T063857Z-f5985f4f 节点 tests/test_static_candidates.py::test_static_reset_payload_retention_observation（UNCERTAIN，call passed）先驱动非零 payload（paddr=0x2468、vaddr=0x1357、pdest=0x5A、robIdx=0x33、lqIdx=0x22、sqIdx=0x11），再 env.reset(cycles=1) 并释放，观察到 release 拍 io_pipeOut_valid=0 但 payload 保留上述非零值（未清零），随后新 load 正常更新 payload；既有全量 results/20261226T063011Z-6e58097b 节点 tests/test_reset.py::test_reset_asynchronously_clears_pipe_out_valid 观察到异步清零 valid 与释放后首事务，test_reset_payload_zero_observation 仅用全零 payload 未区分保持/清零。缺失证据：design owner 确认 reset 是否应清零 payload/perf 或消费者是否只在 valid=1 拍采样（无 confirmed requirement、FAIL 节点、波形）；perf 跨 reset 保持未单独动态观测（RTL 无复位分支为静态证据）。下一实验：owner 书面确认；若要求清零则设计修改，否则登记消费者仅有效拍采样合同。"
```

## 阶段 16 动态复核与关闭条件

1. **定向实验**：新增 `ut_project/tests/test_static_candidates.py`（4 个 uncertain 观察节点），仅对能区分摘要/RTL 假设且既有全量未直接记录的项目驱动真实 DUT：S-PERF3-1 的硬件预取 miss 性能事件、S-PIPE-HWPREF-1/S-STATUS-WAKE-1/S-STATUS-SWPREF-WB-1 的预取 valid/状态、S-CAUSE-TRIGGER-1 的 trigger-only/prefetchTrain/shouldWriteback、S-RESET-PAYLOAD-1 的非零 payload 复位保持；运行 `RunToffee(targets=["tests/test_static_candidates.py"])` 得到 `results/20261226T063857Z-f5985f4f`（4 UNCERTAIN，call 全 passed，真实 DUTLoadUnitS2，seed 138496）。未安排额外全量仿真。
2. **既有原件复用**：S-PMPU-HLVX-1 复用全量 `results/20261226T063011Z-6e58097b` 的 `test_pmp_instr_hlvx_hit_conflict_observation`（UNCERTAIN）；S-PIPE-HWPREF-1 与 S-STATUS-* 复用 `test_train_exported_bits_fields[hw-prefetch-candidate---]` / `[full-prefetch-not-hw---]`；S-CAUSE-TRIGGER-1 复用 `test_pipe_advance_with_exception_or_trigger[trigger]`；S-QUERY-RAW-NC-1 复用 `test_status_fields_match_invalid_gate_and_passthrough[state-fields-passthrough---]`；S-PERF-WIDTH-1 复用 `test_api_idle_payload_hold_and_two_stage_perf`；S-RESET-PAYLOAD-1 复用 `test_reset_asynchronously_clears_pipe_out_valid`。
3. **无 rtl 确认**：两份运行的原生构建均记录 `Native DUT produced no waveform`（`waveforms: []`），且 22 条 requirements 全部 inferred/open、没有 confirmed requirement 与真实 FAIL 节点；因此不把任何候选标为 `rtl`，不制造 waveform_evidence 或 Bug 文件。`S-PIPE-READY-1` 标为 `out-of-domain`，承接 `S-OOD-BACKPRESSURE` 与 NewLoadUnit/S3 接口 owner。
4. **剩余关闭条件**：向 design owner 取得摘要 §4 HLVX 项、§7 shouldWakeup/shouldWriteback、§8 预取抑制、§5/§9 trigger 归属的书面裁定；向 perf owner 取得 s2_hw_pf_miss 事件与 6-bit perf 字段语义的独立合同；向 LQ owner 取得 RAW nc / RAR 元数据查询字段合同；向 design owner 确认 reset 对 payload/perf 的期望。取得独立来源后升级 confirmed 期望、补 waveform-enabled 构建与真实 FAIL 节点，再按 `guide_doc/ut_waveform.md` 提交 `rtl` 证据；此前保持 unconfirmed/out-of-domain，不宣称硬件通过。
