
# LoadUnitS3 静态候选审查

## 逐源与待确认事项

- 审阅范围：本轮 `UTProject(action="inspect")` 盘点的 RTL 为 `LoadUnitS3/LoadUnitS3.sv` 与 `LoadUnitS3/NewLoadUnit.scala`；已逐文件阅读真实源码，对照 `ut_project/docs/spec/design/LoadUnitS3.md` 的 inferred/open 合同、层级、位宽、合法输入域、控制/状态/时序/并发。本阶段只作静态怀疑，不运行 DUT、不声称动态确认、不创建 Bug 或波形占位；所有候选保持 unconfirmed 或给出 ruled-out/out-of-domain 的独立依据。
- 资料状态：`input_inventory.json` 记录 `document_mode=derive`、`documents={}`，全部行为要求仍为 inferred/open；RTL 与 Scala 只是实现证据，不能替代设计 owner 签核的独立规格。
- 方法：按 `ext/toffee-ut/observation-precision` 做规格语义、源码写者/读者与实际导出端口的三向核对；逐项记录 OBS-01..OBS-15 的关闭条件与承接方，并核对 Scala 的 assert/XSError 是否保留在生成 RTL。
- 逐源审阅：`LoadUnitS3/LoadUnitS3.sv`（1039 行，SHA-256 6bd9a3189607c8bc98cc3d45f4f2535299a6da8e11040db0a3e036ab5c18d00b）与 `LoadUnitS3/NewLoadUnit.scala`（2405 行，SHA-256 02e6616754d9c8a414fcb56357c8f9d77e2ffa3f9f9432a2af38c4fae5e1bf05）的逐项分析见下方 YAML `sources`。
- 第16阶段动态复核：已逐项核对当前签名全量 results/20261226T054750Z-eb1f76ce 与两份定向运行 results/20261226T055322Z-2b04d997 / results/20261226T055341Z-03cb52df 的 run/nodeid 证据；仅新增上述两个最小定向节点，未改已通过测试/规格/覆盖，无失败节点，未将任何候选标为 rtl。

## 17 项资料/RTL 差异复核

| 序号 | 资料位置 | 当前 RTL/Scala 实证 | 复核处置与依据 |
|---|---|---|---|
| 1 | design__load-s3.md:38 s3Exception 含 trigger==1 | LoadUnitS3.sv:454-464,528-530 与 NewLoadUnit.scala:1455-1456,1493-1496 只取 10 个异常位与 dcache fault，无 trigger 项 | 保留候选 S-TRIGGER-S3EXC-001（unconfirmed）；owner 未确认前两侧并列 |
| 2 | design__load-s3.md:41-49 shouldWakeup/writebackArmed 无 fault/ECC 门控 | RTL :523-527 含 ~dcacheFault/~eccReplay 与 (shouldWriteback OR dcacheFault)&~eccReplay；Scala :1484-1491 同 | 保留候选 S-FAULT-WAKEUP-WB-001（unconfirmed） |
| 3 | 资料未列 eccReplay 的 concat head exception 门控 | RTL :499-512 的 11 位零比较含 _exceptionVec_WIRE_0；Scala :1457-1469 同 | 保留候选 S-ECC-CONCAT-EXC-001（unconfirmed） |
| 4 | design__load-s3.md:61,99 lqWriteValid/fastReplayValid 省略 ~exception/~eccReplay | RTL :846-849,951-953 与 Scala :1463,1512,1594 含该门控；doFastReplay 不含 kill | 保留候选 S-REPLAY-LQ-GATING-001 与 S-KILL-REPLAY-LQ-001（unconfirmed） |
| 5 | design__load-s3.md:83 specialModeEligible=concat.valid&(cause3/cause5/cause6) | RTL :898-901 与 Scala :1621 输出 useS4HeadReplay?concat.specialModeReplay:head.specialModeReplay | 保留候选 S-SPECIALMODE-001（unconfirmed，R-SPECIAL-001 open） |
| 6 | design__load-s3.md:81 schedIndex=replayQueueIdx | RTL :912-915 与 Scala :1638 按 concat.valid 选 concat/head replayQueueIdx | 保留候选 S-LQ-SCHEDINDEX-001（unconfirmed） |
| 7 | design__load-s3.md:146-152 pipeOutBits 称 head 原样字段 | RTL :643-690 寄存 s3 修正字段，且 kill=1 或 cancel_T=0 时仍随 pipeIn_valid 更新；Scala :1741-1754 同 | 保留候选 S-REG-BITS-S3-001（unconfirmed） |
| 8 | design__load-s3.md:121 笼统称异常屏蔽 RAR/match-invalid | RTL :537-542 仅屏蔽 s3 侧，concat 侧无异常屏蔽；Scala :1534-1540 同 | 保留候选 S-ROLLBACK-EXC-MASK-001（unconfirmed） |
| 9 | design__load-s3.md:129 vaNeedExt tail 优先、isHyper 未说明 | RTL :1028-1032 仅 concat.valid&hasException 选 tail vaNeedExt，isHyper 始终 head；Scala :1478-1482,1726 同 | 保留候选 S-EXCINFO-TAIL-001（unconfirmed） |
| 10 | 资料未明确 handledByMSHR/rep_info_mshr_id 选择条件 | RTL :591-592,908-918 用 concat.valid&concat.cause_6；Scala :1426,1605-1606 用 s4HeadCacheMiss&&s4HeadValid，C_DM=cause_6 为推断 | 保留候选 S-LQ-MSR-COND-001（unconfirmed，依赖 OBS-15） |
| 11 | design__load-s3.md:85 rep_info_last_beat=paddr[5] | RTL :931 取合并 paddr[5]；Scala :1645 取 paddr(log2Up(refillBytes))，工作区无 refillBytes 定义 | 保留候选 S-LASTBEAT-IDX-001（unconfirmed，需配置/源码定义） |
| 12 | 资料未列 cause_5 的 eccReplay 注入 | RTL :513-514,555-590 在 head 侧 cause_5=pipeIn.cause_5 OR eccReplay，concat 侧用原始 cause；Scala :1466-1469,1597-1603 同 | 归入 S-ECC-CONCAT-EXC-001 与 S-LQ-CAUSE-ECC-001（unconfirmed 交叉优先级） |
| 13 | 资料未说明 exceptionVec_5/19 合并交互 | RTL :465-475,488-490 在 concat.valid&hasException 时取 concat 原始位；s3Exception 仍用 head s3ExceptionVec_5/19；Scala :1457-1461,1493-1496 同 | 保留候选 S-FAULT-EXCVEC-001（unconfirmed） |
| 14 | design__load-s3.md:135 io_cancel 用 instrType[0] 作 isScalar | RTL :1035-1037 公式与 Scala :1547 一致；isScalar 映射为 OBS-15 推断 | 保留候选 S-CANCEL-ISSCALAR-001（unconfirmed） |
| 15 | design__load-s3.md:100-103 revoke 公式未说明 pipeIn_valid 门控 | RTL :998-999 与 Scala :1520-1525 不额外用 pipeIn_valid 门控 | 保留候选 S-REVOKE-VALID-001（unconfirmed） |
| 16 | design__load-s3.md:139-140 debugInfo_isMMIO/isNCIO 编码映射 | RTL :818-820 与 Scala :1572-1573 公式一致；isMMIOReplay/isNCReplay 与 uncacheReplay/ncReplay 映射为 OBS-15 推断 | 保留候选 S-DEBUGINFO-ENC-001（unconfirmed） |
| 17 | design__load-s3.md 其他风险（kill/cancel 优先级、RF 不依赖 writebackArmed、cause one-hot、RR grant、异常屏蔽、pipeOut 空拍/无复位、缺字段） | RTL 逐项静态核对见 YAML 候选；cause bit7/12 与 pipeOut 不混入 tail 已结构排除；其余需 owner 确认或动态对照 | 归入 S-KILL-WB-001、S-PIPEOUT-NORESET-001、S-OBS-FIELDS-001、S-LQ-CAUSE-CONST-001（ruled-out）、S-PIPEOUT-TAIL-001（ruled-out）等 |

## 观察精度 OBS-01..15 复核

| OBS | 复核结论 | 依据与承接 |
|---|---|---|
| OBS-01 | out-of-domain 候选 S-READY-PORTS-001 | 端口 46-430 无 pipeIn/pipeOut/lqWrite ready，仅 351 行 io_fastReplay_ready；Scala :1595,1761 使用 ready；反压合同待 owner/上层确认 |
| OBS-02 | out-of-domain 候选 S-PDEST-WIDTH-001 | 234,802 仅导出 pdest[6:0]；Scala :1768-1770 有 vldout.pdest 与 BypassDelay.delay0；消费者需求待确认 |
| OBS-03 | unconfirmed 候选 S-MATCHINV-LEVEL-001 | 1008 行 level=matchInvalid，1 位编码；RedirectLevel 枚举未提供 |
| OBS-04 | ruled-out（S-LQ-CAUSE-CONST-001） | 555-590 优先链 bit7/12 结构恒 0，940-945 直接导出；与 design__load-s3.md:91-94 一致 |
| OBS-05..OBS-11 | out-of-domain 候选 S-OBS-FIELDS-001 | 端口清单 46-430 缺 ldout/lqWrite/fastReplay/pipeOut/exceptionInfo/rollback 所列字段；Scala :1553-1651,1718-1729,1734-1760,1785-1794 写者存在但无导出；消费者合同缺失 |
| OBS-12/OBS-13 | out-of-domain 候选 S-ASSERT-REMOVED-001 | Scala :1392,1430-1433,1506-1509 的断言/XSError 在生成 RTL 无对应输出；合法域检查需环境/owner 承接 |
| OBS-14 | unconfirmed 候选 S-PIPEOUT-NORESET-001 | 637-643 pipeOutValid 异步复位清 0，pipeOutBits 无复位且 reset=1 且 pipeIn_valid=1 时仍更新；691-756 随机初始化仅仿真选项 |
| OBS-15 | unconfirmed 候选 S-CANCEL-ISSCALAR-001、S-LQ-MSR-COND-001、S-DEBUGINFO-ENC-001 | instrType[0]/[1]、entrance[1]/[3]、cause_6=C_DM、isMMIOReplay/isNCReplay 映射均需枚举源码确认 |

## 历史风险线索复核

- LSU-S3-KILL-WB-001：工作区仅 `LoadUnitS3/verification__README.md:113,116` 提到该历史 ID，全工作区搜索无原始报告/证据；当前基线 RTL 的 kill 仅进入 io_fastReplay_valid（951-953）与 pipeOutValid（637-642），不进入 ldout/vldout/RF/lqWrite/rollback 的 valid 公式（549-553,821-849,1000-1003）。当前推断规格 R-KILL-001 写 kill 不抑制同拍写回，因此无法仅凭当前资料判定旧缺陷是否仍存在；保留 S-KILL-WB-001（unconfirmed）并另列更具体的 S-KILL-REPLAY-LQ-001（kill=1 且 fastReplay 接受条件成立时 fastReplay_valid 与 lqWrite_valid 同时为 0）。
- LSU-MATCHINV-CAUSE-001：同样只见 `verification__README.md:113,116`，原始报告缺失；当前 RTL matchInvalid 逻辑（537-542）与 rollback level（1008）和 Scala :1534-1541 一致，但 RedirectLevel 1 位编码与 concat 侧异常屏蔽仍属 open（OBS-03、S-ROLLBACK-EXC-MASK-001）；保留 S-MATCHINV-LEVEL-001（unconfirmed）。
- 以上历史条目绑定旧基线 `893e1580…`，不能作为当前 PASS/FAIL 证据；本轮只按当前 RTL 实证保留为待确认候选。

## 第16阶段动态复核记录

- 复核基线：当前签名全量 `results/20261226T054750Z-eb1f76ce`（48 PASS、0 FAIL、full_selection=true、14 组功能覆盖 100%，含 tests/test_probe_api.py 27 个 active 场景与 21 个环境/API/fixture 自检）；本阶段未重复运行已由该全量覆盖的候选。
- 定向实验：仅对现有全量未覆盖、且能区分假设的两个交叉新增最小定向节点 `tests/test_static_candidates.py::test_static_candidate_lq_cause_ecc_cross` 与 `tests/test_static_candidates.py::test_static_candidate_fault_excvec_concat_cross`。前者首次尝试 `results/20261226T055322Z-2b04d997` 的 FAIL 定位为测试手算遗漏 base 未设 head mshrId（期望 0x5 实际 0）的 verification 错误，补齐显式 head mshrId=0x5 后复跑 `results/20261226T055341Z-03cb52df` PASS；后者在 `results/20261226T055322Z-2b04d997` PASS。
- 结论边界：26 个候选逐项复核后仍为 20 unconfirmed、4 out-of-domain、2 ruled-out；本轮无失败节点，因此没有任何候选可标为 `rtl`，也未调用 WaveInfo 生成根因证据。全部行为要求仍为 derive 模式 inferred/open，动态 PASS 只说明当前 DUT 与推断模型在所覆盖输入上一致，不构成设计 owner 签核或硬件验收通过。

## 后续实验

- 先向设计 owner 确认 open 合同：R-SPECIAL-001、s3Exception 的 trigger==1 冲突、dcacheFault/eccReplay 门控、kill 作用范围、RedirectLevel/InstrType/LoadReplayCauses 枚举、vldS3WakeUp 位宽与 delay、缺失字段的消费者合同、refillBytes 配置定义。
- 对每个 unconfirmed 候选保留 YAML 中记录的缺失证据与下一实验；已由签名全量或定向节点覆盖的动态行为仅作为推断合同下的一致性证据，不升级为 PASS/rtl。
- S-LQ-CAUSE-CONST-001 与 S-PIPEOUT-TAIL-001 已有源码行与全量 nodeid 实际反证，保持 ruled-out；若 RTL、参数或配置变化须重新审阅。
- 若 `Check` 提示某些来源版本已变，按提示刷新盘点并仅重审列出的文件，更新受影响分析后带 `reviewed_sources` 重新 Check。

# LoadUnitS3 static_review

```yaml
kind: static_review
dut: "LoadUnitS3"
candidates:
- id: S-TRIGGER-S3EXC-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 454
  hypothesis: s3Exception 仅对 10 个异常位（含 s3ExceptionVec_5/19）取或，未包含资料 design__load-s3.md:38 所述的 (trigger == 1) 项；当 uop_trigger==1
    且异常位全 0、无 dcache fault 时，RTL 的 hasException/pipeOut_bits_hasException/exceptionVec 与资料公式可能不一致。
  trigger: pipeIn_valid=1；uop_trigger[3:0]=4'b0001；pipeIn 的 10 个 exceptionVec 位全 0；dcacheDenied/Corrupt/Error/Replay=0 或 csrCtrl_cacheErrorEnable=0；redirect_valid=0；cancel_T=0。
  next_experiment: |-
    需设计 owner 确认 trigger==1 是否计入 s3Exception（资料 design__load-s3.md:38 与 RTL :454-464,528-530/Scala :1455-1456,1493-1496 冲突）；确认后构造 head uop_trigger=1 与 0 成对合法拍（其余异常位全 0），比较 io_pipeOut_bits_hasException、io_ldout/lqWrite exceptionVec_*；当前不构造会固化某一侧预期的用例。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce（48 PASS、0 FAIL、full_selection=true、14 组功能覆盖 100%）未断言 trigger==1 冲突（tests/test_probe_api.py 明确不覆盖 open conflict；S3-CONCAT-FIELDS 只驱动 tail uop_trigger=0x5 且 hasException=1，不区分 head trigger 语义），无失败节点；LoadUnitS3.sv:454-464,528-530 与 NewLoadUnit.scala:1455-1456,1493-1496 静态一致；缺设计 owner 对资料 trigger==1 的独立确认，保持 unconfirmed。
- id: S-SPECIALMODE-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 898
  hypothesis: 'RTL io_lqWrite_bits_specialModeRequest = useS4HeadReplay ? concat.specialModeReplay : pipeIn.specialModeReplay；资料
    design__load-s3.md:83 写 specialModeEligible = concat.valid & (cause3|cause5|cause6)。字段名、来源与条件均不一致，可能导致该输出与资料期望不同。'
  trigger: pipeIn_valid=1；concat.valid=1 且 concat.causeOrR=1/0 与 concat.cause_3/5/6 取不同组合；head 与 tail 的 specialModeReplay
    设为不同值。
  next_experiment: |-
    需 owner 确认 specialModeRequest 的正式字段/来源/条件（资料 specialModeEligible=concat.valid&(cause3|cause5|cause6) 与 RTL :898-901 选择 concat/head.specialModeReplay 冲突）；确认后构造 useS4HeadReplay 与 head/tail specialModeReplay、cause3/5/6 区分样本比较 io_lqWrite_bits_specialModeRequest；当前语义模型按 open 排除该字段。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 未比较 specialModeRequest（env/semantics.py:432 明确排除 R-SPECIAL-001 open 冲突），无失败节点；LoadUnitS3.sv:898-901 与 NewLoadUnit.scala:1621 静态一致，资料 design__load-s3.md:83 公式不同；缺独立判据，保持 unconfirmed。
- id: S-FAULT-WAKEUP-WB-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 523
  hypothesis: RTL 将 s3ShouldWakeup 与 ~dcacheFault & ~eccReplay 相与、s3ShouldWriteback 与 (shouldWriteback | dcacheFault) & ~eccReplay
    计算，而资料 design__load-s3.md:41-49 的 shouldWakeup/writebackArmed 公式未含这些门控；在 dcacheFault 或 eccReplay 有效拍，RTL 的 shouldWakeup/ldoutValid/vldoutValid/pipeOut
    修正字段可能与资料期望不同。
  trigger: pipeIn_valid=1；troubleMaker=1；csrCtrl_cacheErrorEnable=1 且 dcacheDenied=1 或 dcacheCorrupt=1 或 dcacheError=1，或 troubleMaker=1
    且 dcacheReplay=1 且无异常；pipeIn.shouldWakeup=1、pipeIn.shouldWriteback=1；cancel_T=0。
  next_experiment: |-
    需 owner 确认 dcacheFault/eccReplay 对 shouldWakeup/shouldWriteback 的门控合同（资料 :41-49 未列门控）；确认后成对驱动 fault/ecc=0/1 并比较 ldout/vldout_valid、updateAddrValid、pipeOut shouldWakeup/writebackDependOnTail；现有全量已在推断合同下覆盖该交叉，但未获 owner 确认。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_wb_arm_matrix（S3-WB-ARM）、tests/test_probe_api.py::test_api_fault_dcache_priority_and_gating（S3-FAULT-DCACHE）、tests/test_probe_api.py::test_api_fault_ecc_replay_injection_and_exception_gate（S3-FAULT-ECC）动态覆盖 fault/ecc 门控并 PASS，行为与推断模型一致；RTL :523-527,543-551 与 Scala :1484-1491 一致；缺 owner 对资料差异确认，保持 unconfirmed。
- id: S-ECC-CONCAT-EXC-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 499
  hypothesis: eccReplay = troubleMaker & dcacheReplay & ~(concat.valid & concat.hasException | s3Exception)，即 concat head
    exception 也屏蔽 eccReplay；资料未列该门控。当 concat.valid=1 且 concat.hasException=1 而 head 异常位为 0 时，RTL 的 eccReplay 为 0，可能使 cause_5/causeOrR/fastReplay/lqWrite
    与资料预期不同。
  trigger: pipeIn_valid=1；troubleMaker=1；dcacheReplay=1；concat.valid=1；concat.hasException=1；pipeIn 10 个异常位全 0；dcacheDenied/Corrupt=0；cancel_T=0。
  next_experiment: |-
    需 owner 确认 eccReplay 是否受 concat.valid&hasException 门控（资料未列该条件）；确认后成对驱动 concat.valid/hasException 与 troubleMaker/dcacheReplay 比较 cause_5/need_rep/fastReplay/revoke；现有全量已在推断合同下覆盖 concat head exception 门控，但缺 owner 确认。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_fault_ecc_replay_injection_and_exception_gate（S3-FAULT-ECC，concat_exc 段）与 tests/test_probe_api.py::test_api_lq_valid_accept_backpressure_and_gates（S3-LQ-VALID）动态覆盖 concat head exception 屏蔽 eccReplay 并 PASS；RTL :499-512 与 Scala :1457-1469 一致；缺 owner 确认，保持 unconfirmed。
- id: S-REPLAY-LQ-GATING-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 846
  hypothesis: io_lqWrite_valid 与 io_fastReplay_valid 的排除项都含 ~exception 与 ~eccReplay（经 _loadFromLrqAmbForwardSuccess_T_9 与
    doFastReplay 条件），而资料 §4/§5 的 lqWriteValid/fastReplayValid 公式省略这些条件；在异常或 eccReplay 拍，RTL 可能写 LQ 而资料公式预测不写，或 fastReplay
    被抑制。
  trigger: pipeIn_valid=1；shouldFastReplay=1；fastReplay_ready=1；allowRRBankConflictFastReplay=1；且 (a) exception=1（head 异常位或
    concat.valid&hasException 至少一为 1），或 (b) eccReplay=1；cancel_T=0。
  next_experiment: |-
    需 owner 确认 lqWriteValid/fastReplayValid 的 ~exception/~eccReplay 门控（资料 :61,99 省略）；确认后成对驱动 exception/eccReplay 与 shouldFastReplay/ready/grant 比较 lqWrite_valid/fastReplay_valid/rep_info；现有全量已在推断合同下覆盖，但缺 owner 确认。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_lq_valid_accept_backpressure_and_gates（S3-LQ-VALID）与 tests/test_probe_api.py::test_api_replay_accept_and_suppression（S3-REPLAY-ACCEPT）动态覆盖 head/concat exception、eccReplay 门控并 PASS；RTL :846-849,951-953 与 Scala :1463,1512,1594 一致；缺 owner 确认，保持 unconfirmed。
- id: S-LQ-SCHEDINDEX-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 912
  hypothesis: io_lqWrite_bits_schedIndex 在 concat.valid=1 时取 concat.replayQueueIdx，否则取 head.replayQueueIdx；资料 §4 line 81 只写
    schedIndex=replayQueueIdx，未说明 tail 选择；在 head/tail replayQueueIdx 不同且 concat.valid=1 时输出可能与资料按 head 理解的期望不同。
  trigger: pipeIn_valid=1；concat.valid=1；concat.replayQueueIdx != pipeIn.replayQueueIdx；cancel_T=0；lqWrite_valid=1 的合法拍。
  next_experiment: |-
    需 owner 确认 schedIndex 在 concat.valid 时取 concat.replayQueueIdx 的合同（资料 :81 仅写 schedIndex=replayQueueIdx）；确认后保持 head/tail 不同 replayQueueIdx 的 concat.valid=0/1 成对比较 io_lqWrite_bits_schedIndex；现有全量已动态覆盖该选择，但缺 owner 确认。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_lq_addr_select_and_head_only_fields（S3-LQ-ADDR-SELECT）、tests/test_probe_api.py::test_api_lq_repinfo_selection（S3-LQ-REPINFO）、tests/test_probe_api.py::test_api_concat_fields_four_combinations（S3-CONCAT-FIELDS）动态比较 schedIndex=concat/head 选择并 PASS；RTL :912-915 与 Scala :1638 一致；缺 owner 确认，保持 unconfirmed。
- id: S-REG-BITS-S3-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 644
  hypothesis: pipeOutBits 在 pipeIn_valid=1 时寄存 s3 修正字段（exceptionVec_5/19、cause_5、causeOrR、shouldWakeup、matchInvalid、hasException、headAlwaysWriteback、writebackDependOnTail、shouldRarViolation），并在
    kill=1 或 cancel_T=0 时也更新（同时 pipeOutValid=0）；资料 §9 line 147-152 称 pipeOutBits 为 head 原样字段，未说明这些修正与无效拍更新，可能造成与资料期望的字段差异。
  trigger: pipeIn_valid=1；kill=1 或 cancel_T=0（如 unalignHead=0 或 unalignTailValid=0），且存在 s3 修正字段与 head 原值不同（如 dcacheDenied=1、eccReplay=1
    或 matchInvalid=1）；下一个 posedge 后观察 pipeOutBits。
  next_experiment: |-
    需 owner 确认 pipeOutBits 寄存 s3 修正字段及 kill/cancel 拍仍更新语义（资料 :146-152 称 head 原样字段）；确认后连续拍驱动 kill/cancel 与修正输入比较 io_pipeOut_bits_*；现有全量已覆盖并 PASS，但缺 owner 确认。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_register_bits_head_update_hold_and_kill（S3-REG-BITS）、tests/test_probe_api.py::test_api_concat_pipeout_uses_head_only（S3-CONCAT-PIPEOUT）、test_api_fault_dcache_priority_and_gating/test_api_fault_ecc_replay_injection_and_exception_gate 动态比较 pipeOut 修正字段、kill/cancel 更新与空拍保持并 PASS；RTL :643-690 与 Scala :1741-1754 一致；缺 owner 确认，保持 unconfirmed。
- id: S-ROLLBACK-EXC-MASK-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 537
  hypothesis: s3Exception 仅屏蔽 s3 侧 s3RarViolation 与 s3MatchInvalid；concat 侧 unalignConcat_bits_shouldRarViolation 与 matchInvalid
    无异常屏蔽，而资料 §6 line 121 笼统称异常屏蔽 RAR violation 与 match-invalid；当 s3Exception=1 且 concat 侧触发 rollback 时 RTL rollback_valid
    可能为 1 而资料预期为 0。
  trigger: pipeIn_valid=1；s3Exception=1（head 异常位或 dcache fault 置位）；concat.valid=1；concat.matchInvalid=1 或 concat.shouldRarViolation=1；cancel_T=0。
  next_experiment: |-
    需 owner 确认异常对 concat 侧 rollback 触发是否有屏蔽（资料 :121 笼统称异常屏蔽 RAR/match-invalid，RTL :537-542 仅屏蔽 s3 侧）；确认后成对驱动 s3Exception=0/1 与 concat.matchInvalid/shouldRarViolation 比较 rollback_valid/level；现有全量已动态覆盖 concat 侧独立触发，但缺 owner 确认。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_rollback_trigger_and_exception_mask（S3-ROLLBACK-TRIGGER，concat-side matchInvalid/shouldRarViolation 在 s3Exception=1 下仍触发）与 tests/test_probe_api.py::test_api_rollback_level_and_head_payload 动态验证并 PASS；RTL :537-542,1000-1008 与 Scala :1534-1540 一致；缺 owner 确认，保持 unconfirmed。
- id: S-EXCINFO-TAIL-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 1028
  hypothesis: exceptionInfo 的 vaNeedExt 仅在 concat.valid & concat.hasException 时取 tail，isHyper 始终取 head pipeIn.tlbException_isHyper；资料
    §7 line 129 写 vaNeedExt tail 优先且未区分 isHyper 来源。在 concat.valid=1、hasException=0 而 tail/head vaNeedExt 不同，或 hasException=1
    且 tail/head isHyper 不同时，RTL 与资料理解可能不一致。
  trigger: pipeIn_valid=1；ldoutValid=1；concat.valid=1；head/tail 的 vaNeedExt 或 isHyper 取不同值；hasException=0/1 交叉。
  next_experiment: |-
    需 owner 确认 exceptionInfo.vaNeedExt 仅在 concat.valid&hasException 选 tail、isHyper 始终取 head（资料 :129 未区分）；确认后构造 concat.valid×hasException 与 head/tail 差异样本比较 vaNeedExt/isHyper；现有全量已覆盖并 PASS，但缺 owner 确认。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_excinfo_fields_head_tail_selection（S3-EXCINFO-FIELDS）与 tests/test_probe_api.py::test_api_lq_addr_select_and_head_only_fields 动态比较 vaNeedExt/isHyper 来源（含 OBS-13 无 tail isHyper 端口）并 PASS；RTL :1028-1032 与 Scala :1478-1482,1726 一致；缺 owner 确认，保持 unconfirmed。
- id: S-LQ-MSR-COND-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 591
  hypothesis: handledByMSHR 与 rep_info_mshr_id 的选择条件为 concat.valid & concat.cause_6，而非 useS4HeadReplay(=concat.valid & concat.causeOrR)；Scala
    用 s4HeadCacheMiss && s4HeadValid，C_DM 映射到 cause_6 仅由 OBS-15 推断。当 concat.cause_6 与 concat.causeOrR 不一致或 C_DM 映射不同，输出可能与消费者期望不同。
  trigger: pipeIn_valid=1；concat.valid=1；concat.cause_6=1 且 concat.causeOrR=0（或反之）；head/tail 的 handledByMSHR、mshrId 取不同值。
  next_experiment: |-
    需 owner 提供 LoadReplayCauses 枚举确认 C_DM=cause_6 映射（OBS-15），并确认 handledByMSHR/rep_info_mshr_id 用 concat.valid&concat.cause_6 选择；确认后成对驱动 cause_6 与 causeOrR 组合比较 handledByMSHR/mshr_id；现有全量已覆盖该选择，但缺枚举独立确认。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_lq_addr_select_and_head_only_fields 与 tests/test_probe_api.py::test_api_lq_repinfo_selection 动态覆盖 concat_valid×cause_6×causeOrR 组合并 PASS；RTL :591-592,908-918 与 Scala :1426,1605-1606 对应；C_DM 映射仅推断（OBS-15），保持 unconfirmed。
- id: S-LASTBEAT-IDX-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 931
  hypothesis: RTL io_lqWrite_bits_rep_info_last_beat = paddr[5]（paddr 在 concat.valid 时选 concat.paddr）；Scala :1645 为 paddr(log2Up(refillBytes))。工作区未提供
    refillBytes 定义；若本配置 log2Up(refillBytes) != 5，则 last_beat 取错位，在 paddr 相应位不同时会输出错误。
  trigger: pipeIn_valid=1；lqWrite_valid=1 合法拍；concat.valid=0/1；选择后 paddr 的第 5 位与候选 log2Up(refillBytes) 位取不同值。
  next_experiment: |-
    需取得本配置 HasDCacheParameters.refillBytes 定义确认 log2Up(refillBytes) 是否等于 5；若不等则构造选择后 paddr 第 5 位与目标位不同的样本比较 io_lqWrite_bits_rep_info_last_beat；现有全量已动态确认 last_beat=合并后 paddr[5]，但无法静态闭合 refillBytes。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_lq_repinfo_selection 与 tests/test_probe_api.py::test_api_lq_addr_select_and_head_only_fields 动态覆盖 head/tail paddr[5] 差异（head 0x0020→1、tail 0x0100→0）并 PASS，行为与推断模型 paddr[5] 一致；工作区无 refillBytes 定义，缺配置来源，保持 unconfirmed。
- id: S-LQ-CAUSE-ECC-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 555
  hypothesis: 当 useS4HeadReplay=1 且 eccReplay=1 时，lqWriteCauseOH 选择 concat 原始 cause 位（不含 eccReplay 注入的 cause_5），而 rep_info_need_rep
    仍为 useS4HeadReplay|causeOrR=1；若 concat 的 cause 位全 0，可能出现 need_rep=1 但 cause one-hot 全 0（且 head 侧 cause_5/ecc 丢失），与独立期望可能不符。
  trigger: pipeIn_valid=1；concat.valid=1；concat.causeOrR=1；concat 的 cause_0..6,8..11 全 0；concat.hasException=0；head 异常位全 0；troubleMaker=1；dcacheReplay=1；cancel_T=0。
  next_experiment: |-
    需 owner 确认 useS4HeadReplay=1 且 eccReplay=1 时 lqWriteCauseOH 取 concat 原始 cause（全 0）而 need_rep=1 的交叉优先级；确认后保留现有定向节点并比较两侧预期；当前动态行为已记录，但缺独立 owner 判据。
  status: unconfirmed
  evidence: |-
    定向运行 results/20261226T055341Z-03cb52df 的 tests/test_static_candidates.py::test_static_candidate_lq_cause_ecc_cross PASS：concat.valid=1/causeOrR=1/hasException=0 且 concat cause 全 0、head cause_5=0、troubleMaker=1、dcacheReplay=1 时，io_lqWrite_valid=1、io_fastReplay_valid=0、rep_info_need_rep=1、rep_info_cause_0..12 全 0、rep_info_rep_from_unalign_head=1、tlb_id=0x7、tlb_full=1、last_beat=0、mshr_id=0x5、schedIndex=0x2A、pipeOut cause_5/causeOrR=1，且 dcacheReplay=0 成对控制 fastReplay_valid=1/lqWrite_valid=0/cause_5=0；首次尝试 results/20261226T055322Z-2b04d997 的 FAIL 已定位为测试手算遗漏 base 未设 head mshrId（期望 0x5 实际 0），补齐显式 head mshrId=0x5 后复跑通过，非 DUT 失败。RTL :554-590,932 与 Scala :1466-1469,1597-1603 一致；缺 owner 对交叉优先级确认，保持 unconfirmed。
- id: S-FAULT-EXCVEC-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 465
  hypothesis: 当 concat.valid & concat.hasException=1 时，exceptionVec_5/19 直接取 concat 原始异常位，不合并 s3ExceptionVec_5/19 中的 dcacheDenied/dcacheCorrupt；而
    s3Exception 仍由 head 的 s3ExceptionVec_5/19 计算。并发 tail exception 与 dcache fault 时，ldout/vldout/lqWrite/exceptionInfo 的 exceptionVec_5/19
    与 pipeOut 修正字段可能不同，且 fault 位在合并输出中丢失。
  trigger: pipeIn_valid=1；troubleMaker=1；csrCtrl_cacheErrorEnable=1；dcacheDenied=1（或 dcacheCorrupt/Error=1）；concat.valid=1；concat.hasException=1；concat.exceptionVec_5=0
    或 exceptionVec_19=0；head exceptionVec_5/19=0；cancel_T=0。
  next_experiment: |-
    需 owner 确认并发 tail exception 与 dcache fault 的异常向量合并语义（concat hasException 时 merged exceptionVec 取 concat 原始位、pipeOut 取 s3 修正位）；确认后保留现有定向节点并对照两侧预期；当前动态行为已记录，但缺独立 owner 判据。
  status: unconfirmed
  evidence: |-
    定向运行 results/20261226T055322Z-2b04d997 的 tests/test_static_candidates.py::test_static_candidate_fault_excvec_concat_cross PASS：concat.valid=1/hasException=1 且 concat exceptionVec_5/19=0、head exceptionVec_5/19=0、troubleMaker=1、cacheErrorEnable=1 时，dcacheDenied=1 下 io_ldout_toRob/lqWrite/exceptionInfo 的 exceptionVec_5/19=0（fault 位在合并输出丢失）、exceptionVec_23/3=1、trigger=0x5，而 pipeOut exceptionVec_5=1、hasException=1、headAlwaysWriteback=1、writebackDependOnTail=0、shouldWakeup=0；dcacheCorrupt=1 下 pipeOut exceptionVec_19=1 且合并输出仍 0；concat hasException=0 成对控制 ldout exceptionVec_5=1。RTL :465-475,488-490,528-530,648,653 与 Scala :1457-1461,1493-1496 一致；缺 owner 合并语义确认，保持 unconfirmed。
- id: S-REVOKE-VALID-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 998
  hypothesis: io_revokeLastCycle 与 io_revokeLastLastCycle 不受 pipeIn_valid 门控，仅由输入组合（含 s3Revoke、concat.valid、s4HeadRevoke）决定；当
    pipeIn_valid=0 但 head 异常位/causeOrR 非 0 时仍可能置位，资料未明确该边界。
  trigger: pipeIn_valid=0；head 的 exceptionVec 位或 causeOrR=1（使 s3Revoke=1）；concat.valid=0/1 与 concat.hasException/causeOrR
    组合；cancel_T 任意。
  next_experiment: |-
    需 owner 确认 io_revokeLastCycle/LastLastCycle 是否应有 pipeIn_valid 门控（资料 :100-103 公式无 pipeIn_valid）；确认后成对驱动 pipeIn_valid 0/1 与相同 s3Revoke/s4HeadRevoke 输入比较两输出；现有全量已覆盖 pipeIn_valid=0 组合行为并 PASS，但缺 owner 确认。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_revoke_encode_combinations（S3-REVOKE-ENCODE，含 pipeIn_valid=0、head causeOrR=1 → revokeLastCycle=1、revokeLastLastCycle=0）动态验证并 PASS；RTL :998-999 与 Scala :1520-1525 一致；缺 owner 确认，保持 unconfirmed。
- id: S-CANCEL-ISSCALAR-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 1035
  hypothesis: io_cancel 用 io_pipeIn_bits_accessType_instrType[0] 作为 isScalar；若 InstrType 枚举中 instrType[0] 并非标量判定，则在 shouldWakeup=0
    且非 cancel_T 时 io_cancel 可能误触发/漏触发。
  trigger: pipeIn_valid=1；shouldWakeup=0；cancel_T=0；instrType 取标量与向量（及 prefetch/其他）编码；uop_trigger 等其余条件合法。
  next_experiment: |-
    需 owner 提供 InstrType 枚举确认 instrType[0] 是否 isScalar（OBS-15）；确认后构造标量/向量/其他编码成对样本比较 io_cancel；现有全量已按推断编码覆盖 instrType 0b001/0b010，但缺枚举独立确认。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_cancel_signal_formula（S3-CANCEL-SIGNAL，instrType 0b001/0b010 与 shouldWakeup/cancel_T 组合）动态验证 io_cancel 公式并 PASS；RTL :1035-1037 与 Scala :1547 一致；InstrType 枚举缺失（OBS-15），保持 unconfirmed。
- id: S-KILL-REPLAY-LQ-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 846
  hypothesis: io_fastReplay_valid 含 ~_kill_T_6，但 io_lqWrite_valid 的排除项 doFastReplay 条件不含 ~_kill_T_6；当 kill=1 且 doFastReplay
    条件（shouldFastReplay、fastReplay_ready、allowRR、无异常、非 eccReplay）成立时，fastReplay_valid=0 且 lqWrite_valid=0，该拍既不 fastReplay
    也不写 LQ，与 R-KILL-001 所述 kill 不抑制同拍 lqWrite 的期望存在边界冲突。
  trigger: pipeIn_valid=1；io_redirect_valid=1 且 redirect 条件使 kill=1；pipeIn.shouldFastReplay=1；io_fastReplay_ready=1；allowRRBankConflictFastReplay=1；exception=0；eccReplay=0；cancel_T=0。
  next_experiment: |-
    需 owner 确认 kill=1 与 fastReplay 接受条件同拍时 LQ 写义务及 R-KILL-001 边界；确认后保持 kill=0/1 成对比较 fastReplay_valid/lqWrite_valid/updateAddrValid；现有全量已覆盖 kill=1、shouldFastReplay=1、fastReplay_ready=1、cancel_T=0 拍，但缺 owner 对 kill 作用范围确认。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_replay_accept_and_suppression（S3-REPLAY-ACCEPT，killed 拍：redirect hit、shouldFastReplay=1、fastReplay_ready=1、cancel_T=0）经 env.issue 全通道比较 io_fastReplay_valid=0 与 io_lqWrite_valid=0 并 PASS；同用例 accepted/backpressured/no_grant 对照通过；RTL :846-849,951-953 与 Scala :1511-1512,1594,1772-1773 一致；缺 owner 对 kill 与 LQ 写边界确认，保持 unconfirmed。
- id: S-KILL-WB-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 549
  hypothesis: 当前 RTL 中 kill 仅进入 io_fastReplay_valid 与 pipeOutValid，不进入 ldoutValid/vldoutValid/四条 RF 写/lqWrite_valid/rollback_valid；若历史
    LSU-S3-KILL-WB-001 关注 kill 同拍写回被错误放行（或应被抑制），当前基线仍可能存在该语义差异；当前推断规格 R-KILL-001 写 kill 不抑制同拍写回，故与旧缺陷的关系无法由工作区资料确认。
  trigger: pipeIn_valid=1；redirect_valid=1 且 kill=1；pipeIn.shouldWriteback=1、vecWen=0/1、shouldWakeup=1；cancel_T=0；lqWrite
    合法条件成立。
  next_experiment: |-
    需取得旧基线 LSU-S3-KILL-WB-001 原始问题报告与 owner 的 kill 作用范围合同；确认后成对驱动 kill=0/1 比较 ldout/vldout/RF 四条写/lqWrite/rollback/pipeOut valid；当前全量已证明当前 RTL 中 kill 不抑制同拍写回（与推断 R-KILL-001 一致），但历史缺陷关系无法确认。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_kill_pair_hit_miss_and_writeback_control（S3-KILL-PAIR，同拍 kill=1 下 ldout/lqWrite/RF 仍为 1，kill 抑制 pipeOutValid 与 fastReplay）动态验证并 PASS；RTL :549-553,821-849,1000-1003 无 kill 项；verification__README.md:113,116 仅有历史 ID，工作区无原始报告，保持 unconfirmed。
- id: S-MATCHINV-LEVEL-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 1008
  hypothesis: io_rollback_bits_level = matchInvalid（合并 s3 与 concat 侧），1 位编码；Scala rollbackLevel = Mux(matchInvalid, RedirectLevel.flush,
    RedirectLevel.flushAfter)。若 RedirectLevel.flush/flushAfter 的 1 位编码或 concat 侧 matchInvalid 合并语义与假设不同，rollback.level 在 matchInvalid=0/1
    或 concat 侧 matchInvalid 时可能错误；历史 LSU-MATCHINV-CAUSE-001 提示 matchInvalid/原因相关风险。
  trigger: pipeIn_valid=1；rollback_valid=1 的合法拍；分别使 matchInvalid=0（仅 s3RarViolation 或 concat.shouldRarViolation）与 matchInvalid=1（s3
    或 concat matchInvalid）；cancel_T=0。
  next_experiment: |-
    需 owner 提供 RedirectLevel 枚举编码与 LSU-MATCHINV-CAUSE-001 原始报告；确认后成对驱动 s3/concat matchInvalid 与 RAR 触发比较 rollback level/valid/rep_info；当前全量已覆盖 level=matchInvalid 0/1 与 concat 侧触发并 PASS，但缺枚举与历史报告独立确认。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_rollback_trigger_and_exception_mask 与 tests/test_probe_api.py::test_api_rollback_level_and_head_payload（S3-ROLLBACK-TRIGGER/LEVEL-PAYLOAD）动态覆盖 level=matchInvalid=0/1、concat 侧 matchInvalid/shouldRarViolation 并 PASS；RTL :537-542,1008,1000-1003 与 Scala :1534-1541 对应；OBS-03 编码未确认、历史报告缺失，保持 unconfirmed。
- id: S-DEBUGINFO-ENC-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 818
  hypothesis: debugInfo_isMMIO = uncacheReplay & ~ncReplay、debugInfo_isNCIO = uncacheReplay & ncReplay & pmp_mmio 依赖 isMMIOReplay/isNCReplay
    与 uncacheReplay/ncReplay 的映射；若枚举/编码映射不同，八组合中的输出可能错误。
  trigger: pipeIn_valid=1；ldoutValid=1；uncacheReplay、ncReplay、pmp_mmio 取 0/1 八组合；cancel_T=0。
  next_experiment: |-
    需 owner 提供 isMMIOReplay/isNCReplay 与 uncacheReplay/ncReplay 的编码定义（OBS-15）；确认后保持八组合样本比较 debugInfo_isMMIO/isNCIO；现有全量已按推断映射覆盖八组合并 PASS，但缺枚举独立确认。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_wb_debuginfo_matrix（S3-WB-DEBUGINFO，uncacheReplay×ncReplay×pmp_mmio 八组合及 head/tail 合并）动态验证并 PASS；RTL :818-820,550,893 与 Scala :1572-1573,1616 对应；映射仅由 OBS-15 推断，保持 unconfirmed。
- id: S-PIPEOUT-NORESET-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 637
  hypothesis: pipeOutBits 无复位分支，仅在 pipeIn_valid=1 的时钟沿更新（reset=1 且 pipeIn_valid=1 时仍更新）；首次 pipeIn_valid 前值不确定。若消费者在 valid=0
    时读取或期望复位清零 bits，可能观察到旧/随机值。
  trigger: 复位后尚未发生 pipeIn_valid=1 时读取 io_pipeOut_bits_*；或 reset=1 且 pipeIn_valid=1 的 posedge 后观察 bits 更新。
  next_experiment: |-
    需 owner 确认 pipeOutBits 无复位是否为接口合同及首拍前是否需屏蔽（OBS-14/R-DOMAIN-001）；确认后保持 reset 前后成对检查 valid=0 与 bits 保持/更新边界；现有全量已证明 reset 不清 bits、空拍保持、kill/cancel 拍更新并 PASS，但首拍前未初始化值合同仍缺。
  status: unconfirmed
  evidence: |-
    当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_register_bits_head_update_hold_and_kill（S3-REG-BITS，reset 后 pipeOutBits 保持 0x33/0x7777）与 tests/test_probe_api.py::test_api_domain_reset_and_first_legal_pipein（S3-DOMAIN-RESET）动态验证 reset 仅清 pipeOutValid、空拍保持、首拍后寄存并 PASS；RTL :637-643 与 :691-756 静态确认无复位分支；OBS-14 合同缺失，保持 unconfirmed。
- id: S-PDEST-WIDTH-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 802
  hypothesis: io_vldS3WakeUp_pdest 仅导出 pipeIn.pdest[6:0]，高位 bit7 与 Scala :1770 的 delay 字段无端口；若消费者需要完整 8 位或 delay，当前提取接口无法表达/验证，可能掩盖高位错位。
  trigger: pipeIn_valid=1；vecWen=1；shouldWakeup=1；cancel_T=0；pdest[7]=1 且低位取可区分值；当前仅能观察 pdest[6:0]。
  next_experiment: |-
    需设计 owner/向量发射队列确认 vldS3WakeUp.pdest 位宽与 delay 需求；若需完整 8 位或 delay 则补端口后比较；当前仅静态记录，不动态闭合。
  status: out-of-domain
  evidence: |-
    端口清单 LoadUnitS3.sv:234,802 仅导出 pdest[6:0] 且无 delay；Scala :1768-1770 有完整 pdest 与 delay0；design__load-s3.md:137 写 pdest[6:0]；当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_rfw_pdest_width_and_wakeup_truncation（S3-RFW-PDEST）只验证已导出 7 位裁剪与 8 位 pdest 透传（0x00/0x7F/0x80/0xA5），无法观察 bit7 与 delay；OBS-02 open，承接：设计 owner/向量发射队列，保持 out-of-domain。
- id: S-ASSERT-REMOVED-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 46
  hypothesis: Scala 的 prefetch 断言（NewLoadUnit.scala:1392）、head/tail 身份 XSError（:1430-1433）与 rr grant-without-marker XSError（:1506-1509）在生成
    RTL 中无对应断言/错误输出；非法输入域不会在 DUT 内报错，可能被误当作正常行为。
  trigger: pipeIn_valid=1 且 accessType 为 prefetch；或 unalignTailValid=1 且 unalignConcat.valid=1 但身份不一致；或 rrBankConflictFastReplayGrant=1
    而 rrBankConflictFastReplay=0。
  next_experiment: |-
    需设计 owner 确认 prefetch 断言、head/tail 身份 XSError、rr grant-without-marker XSError 是否属正式合法域及检查责任方；在环境侧保留合法域检查/负对照，不将非法探针结果当正常功能反例。
  status: out-of-domain
  evidence: |-
    LoadUnitS3.sv:46-430 无断言/错误输出；NewLoadUnit.scala:1392,1430-1433,1506-1509 存在断言/XSError；design__load-s3.md 未列；当前签名全量 results/20261226T054750Z-eb1f76ce 的 S3-DOMAIN-ILLEGAL-DOMAIN 为 deferred（未生成非法激励），tests/test_probe_api.py::test_api_domain_iface_valid_only_shape_and_idle 仅核对合法导出接口；OBS-12/OBS-13 open，承接：设计 owner/S4/前端，保持 out-of-domain。
- id: S-OBS-FIELDS-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 46
  hypothesis: 生成 RTL 缺少 OBS-05..OBS-11 所列消费者字段（ldout lqIdx/isRVC/debugInfo 字段、ldout_toIntRf.isFromLoadUnit、lqWrite uop_trigger/is128bit
    等、fastReplay 多个 LoadStageIO 字段与 cause 清零、pipeOut 多个字段、exceptionInfo uopIdx/vl/vstart、rollback satpFlush/debug 字段），这些字段正确性无法由当前端口观察。
  trigger: 任意合法事务拍（pipeIn_valid=1 且相应 valid 输出有效），仅能比较已导出字段；缺失字段无观察端口。
  next_experiment: |-
    需 owner/消费者（ROB/RF/LQ/replay queue/S4/前端/异常处理）确认 OBS-05..OBS-11 缺失字段需求及导出/承接责任；确认前保持未证明，不按现有端口缩小需求。
  status: out-of-domain
  evidence: |-
    LoadUnitS3.sv:46-430 端口清单与 NewLoadUnit.scala:1553-1651,1718-1729,1734-1760,1785-1794 对照缺 ldout lqIdx/isRVC/debugInfo 字段、ldout_toIntRf.isFromLoadUnit、lqWrite uop_trigger/is128bit 等、fastReplay 多字段与 cause 清零、pipeOut 多字段、exceptionInfo uopIdx/vl/vstart、rollback satpFlush/debug 字段；当前签名全量 results/20261226T054750Z-eb1f76ce 仅能比较已导出字段（48 PASS 不覆盖缺失字段），S3-LQ-MISSING-FIELDS/S3-REPLAY-MISSING-FIELDS 为 gap；OBS-05..OBS-11 open，承接：设计 owner/消费者，保持 out-of-domain。
- id: S-READY-PORTS-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 46
  hypothesis: 提取接口无 io_pipeIn_ready/io_pipeOut_ready/io_lqWrite_ready 端口，仅 io_fastReplay_ready；Scala 的 pipeIn.fire/pipeOut.fire/lqWrite.ready
    反压语义无法在 DUT 验证，若上游/下游实际有反压合同则接口形状可能不完整。
  trigger: 合法事务拍下尝试施加 pipeIn/pipeOut/lqWrite 反压；当前无端口可驱动，只能观察 fastReplay_ready 对 io_lqWrite_valid 的影响。
  next_experiment: |-
    需 owner 确认 valid-only 提取合同或补充 io_pipeIn_ready/io_pipeOut_ready/io_lqWrite_ready 端口；确认后构造反压/stall 场景比较输出；当前记录为接口合同缺口。
  status: out-of-domain
  evidence: |-
    LoadUnitS3.sv:46-430 仅 io_fastReplay_ready(351) 为输入 ready，无 pipeIn/pipeOut/lqWrite ready；NewLoadUnit.scala:1595,1761 使用 lqWrite.ready/pipeIn.ready；当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_domain_iface_valid_only_shape_and_idle 核对端口清单无 ready 且 fastReplay_ready 不扰动其他写回输出（PASS），无法验证缺失 ready 合同；OBS-01 open，承接：设计 owner/上层环境，保持 out-of-domain。
- id: S-LQ-CAUSE-CONST-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 555
  hypothesis: lqWriteCauseOH_enc 的 bit7/bit12 是否可能被置 1（与资料 bit7/12 恒 0 冲突）。
  trigger: 任意合法 cause 输入组合；cause_0..6,8..11 任意取值。
  next_experiment: |-
    无需动态实验；若后续 RTL 变更引入 cause_7/12 输入或编码变化需重审。
  status: ruled-out
  evidence: |-
    实际反证：LoadUnitS3.sv:555-590 优先链只生成 13'h1,2,4,8,10,20,40,100,200,400 与 {1'h0,cause_11,11'h0}，bit7/12 结构恒 0，:940-945 直接导出，与 design__load-s3.md:91-94 一致；当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_lq_cause_priority_and_ecc_injection（S3-LQ-CAUSE-PRIORITY）遍历 11 个单 cause 位与相邻/跨级优先级冲突并断言 rep_info_cause_7/12=0，PASS；动态与静态反证一致，保持 ruled-out（范围限当前 RTL/参数）。
- id: S-PIPEOUT-TAIL-001
  source: LoadUnitS3/LoadUnitS3.sv
  line: 643
  hypothesis: pipeOutBits 可能混入 unalignConcat/tail 的 payload 字段（违反 R-CONCAT-001）。
  trigger: concat.valid=1 且 tail 字段与 head 不同、pipeIn_valid=1。
  next_experiment: |-
    无需新实验；后续动态 S3-CONCAT-PIPEOUT 仍按规格验证。
  status: ruled-out
  evidence: |-
    实际反证：LoadUnitS3.sv:643-690 pipeOutBits 赋值右侧仅来自 io_pipeIn_bits_* 与 s3 派生信号，未出现 io_unalignConcat_bits_* 直接字段；concat 仅经 eccReplay 间接门控 cause_5/causeOrR/shouldWakeup；与 NewLoadUnit.scala:1741-1754 一致；当前签名全量 results/20261226T054750Z-eb1f76ce 的 tests/test_probe_api.py::test_api_concat_pipeout_uses_head_only（S3-CONCAT-PIPEOUT）在 concat tail 字段与 head 不同（含 tail exception/trigger）下断言 pipeOut 仅 head 字段，PASS；保持 ruled-out。
sources:
- path: LoadUnitS3/LoadUnitS3.sv
  review: 已逐项阅读 LoadUnitS3/LoadUnitS3.sv 全文 1039 行（SHA-256 6bd9a3189607c8bc98cc3d45f4f2535299a6da8e11040db0a3e036ab5c18d00b），对照
    ut_project/docs/spec/design/LoadUnitS3.md 的 inferred/open 合同检查：端口清单 46-430（无 pipeIn/pipeOut/lqWrite ready，仅 351 行 io_fastReplay_ready）；组合控制
    434-592（kill/ring compare 434-445、cancel_T 446、paddr 选择 447-448、dcache fault 449-453、s3Exception 454-464、exceptionVec
    选择 465-496、triggerAction 497-498、exception/eccReplay 499-512、cause_5/causeOrR 513-514、exception 地址选择 515-522、wakeup/writeback
    523-527、s3ExceptionVec_5/19 528-530、allowRR 531-533、revoke 534-536、rar/matchInvalid 537-542、ldout/vldout/cancel_T 543-551、vldS3WakeUp
    552-553、useS4HeadReplay 554、lqWriteCauseOH 555-590、handledByMSHR 条件 591-592）；寄存器 593-690（pipeOutValid 异步复位清 0 637-642；pipeOutBits
    无复位且仅 pipeIn_valid 时更新 643-690；RANDOMIZE_REG_INIT 691-756）；输出赋值 757-1037（pipeOut 757-800、wakeup/ldout/RF 801-845、lqWrite
    846-950、fastReplay 951-997、revoke/rollback/exceptionInfo/cancel 998-1037）。位宽与常量核对：vldS3WakeUp_pdest 仅 [6:0]（234,802），lqWriteCauseOH
    bit7/12 结构恒 0（555-590,940-945），lqWrite/pipeOut/fastReplay/exceptionInfo 端口子集与 Scala 写者逐项对照见正文 OBS 表。时序：除 pipeOutValid/pipeOutBits
    为 posedge clock 寄存器外其余为组合；无内部状态机与多拍延迟。并发与优先级：kill/cancel_T/fault/eccReplay/useS4HeadReplay/allowRR 的交叉点已静态列出候选。未运行 DUT、未创建
    Bug 或波形占位；静态疑点保留 unconfirmed/out-of-domain/ruled-out 及依据。
- path: LoadUnitS3/NewLoadUnit.scala
  review: 已阅读 LoadUnitS3/NewLoadUnit.scala 的 LoadUnitS3 定义区 1304-1906（SHA-256 02e6616754d9c8a414fcb56357c8f9d77e2ffa3f9f9432a2af38c4fae5e1bf05；文件共
    2405 行），重点逐项核对：IO 定义 1308-1375；pipeIn/pipeOut 绑定与 isScalar/isVector/isUnalignHead 1381-1390；prefetch assert 1392；kill/endPipe
    1397-1399；concat head 字段与 s4Head 提取 1411-1428；head/tail 身份 XSError 1430-1433；vaddr/paddr/mask 选择 1441-1443；dcacheDenied/Corrupt/Fault
    1451-1454；s3Exception/exceptionVec/triggerAction/exception 1455-1463；eccReplay 1466；cause/causeOrR 1467-1470；exceptionFullva/Gpaddr/IsForVS/vaNeedExt
    1471-1482；shouldWakeup/shouldWriteback 1484-1491；s3ExceptionVec 修正 1493-1496；fastReplay/allowRR 1501-1515；revoke 1520-1525；rar/matchInvalid/rollback
    1532-1541；cancel 1547；ldout 1553-1578；vldout 1581-1592；lqWrite 字段与 last_beat paddr(log2Up(refillBytes)) 1594-1651；exceptionInfo
    1718-1729；pipeOut 寄存与 stageInfo 修正 1734-1760；IO 赋值 1763-1808。与生成 RTL 逐项对照后：组合/寄存器公式、字段来源与位宽裁剪基本一一对应；Scala 中的 assert/XSError
    未保留在生成 RTL；refillBytes 定义不在工作区，last_beat 位索引需进一步确认；文件行号与 design__README.md 的 :1291 存在版本偏移（以当前源码 :1304 为准）。未运行 DUT；历史问题
    LSU-S3-KILL-WB-001/LSU-MATCHINV-CAUSE-001 只在 verification__README.md 中出现，原始报告不在工作区，仅作风险线索。
```
