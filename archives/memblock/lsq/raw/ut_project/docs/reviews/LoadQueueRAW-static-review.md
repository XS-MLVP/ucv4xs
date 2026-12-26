
# LoadQueueRAW 静态候选审查

## 审阅范围与依据

本文件先完成真实 RTL 的逐文件静态分析，再在阶段 16 对 6 个候选逐项做合法可达性、独立要求与已有原件的动态复核。审阅依据为 `UTProject(action="inspect")` 盘点的 14 份 RTL 来源（SHA-256 以当次 inspect 为准）与 `ut_project/docs/spec/design/LoadQueueRAW.md` 中的 inferred/open 设计合同；启动时登记的独立文档仍为 `documents={}`、`document_mode=derive`，因此任何动态观察都不构成 confirmed 独立正确性证明。

动态复核使用的真实原件（未覆盖旧回执）：

- 当前签名全量 `results/20261225T184628Z-46be83d8`（51 PASS / 0 FAIL，选择 `tests`），用于复用 S-REDIRECT-WINDOW、S-ADDR-ALIAS、S-CAP-FILL、S-DRAIN-PTR、S-PERF-EVENT、S-RESET-RECOVERY 等已有 nodeid。
- 定向候选实验 `results/20261226T010613Z-400096f2`（2 PASS），新增 `tests/test_static_candidates.py::test_static_revoke_inflight_observation` 与 `test_static_freelist_recovery_observation`，以最小合法场景区分 S-REVOKE-INFLIGHT 与 S-FREELIST-RECOVERY 假设。
- 保留的区分性失败原件：`results/20261226T010438Z-7e7bafa9`（1 FAIL，1-cycle revoke 分支期望回滚但实际 valid=0）与 `results/20261226T010547Z-8e49ed03`（2 FAIL，其中 2-cycle revoke 分支期望取消但实际 valid=1；同时首次记录 56 槽批量释放后 lqFull 序列）。这两个失败用于证明区分结果，未删除或改绑。
- 波形限制：本次 RunToffee 均以 waveforms=true 执行，但每次运行记录 `waveform_errors: Native DUT produced no waveform; check trace build and registration before simulation`；对定向节点调用 WaveInfo 返回 `UT_WAVEFORM_INVALID`（catalog 为空并带同一 capture error）。因此本次没有任何可引用的 waveform_evidence，任何候选都不能标为 `rtl`。

已按控制、状态、位宽和时序逐文件审阅：端口位宽与规格表一致（3 路 query、2 路 store、2 路 rollback、mdpTrain、SqPtr、6-bit perf、lqFull）；56 槽 allocated/datavalid 异步高复位；query 按 needEnqueue 压紧 offset 分配；CAM 写为 2 级延迟（DelayNWithValid 1 级加 data 寄存器 1 级）；store 采样后经 3 级最老选择（7 组 × 8 项再归并，DelayN_10 三级）输出 rollback 与 mdpTrain；mask/地址比较、年龄选择、两端口独立输出结构均能从生成 RTL 与 Scala 对应关系核对。

## 逐源与待确认事项

| 来源 | 审阅结论 |
|---|---|
| LoadQueueRAW/LoadQueueRAW.scala | 已读全文 402 行；核对 IO 与 UopEntry、needEnqueue、3 lane offset 压紧与 ready（137-178）、释放与 revoke 历史（183-213）、lqFull（215）、两 store 端口的 detectRollback（305-334）、最老选择与 redirect 过滤（249-301）、rollback/mdpTrain（339-380）和 perf（382-400）。结构与候选规格一致；留下输出拍 redirect、在途 revoke、partial paddr 截断候选。 |
| LoadQueueRAW/LoadQueueRAW.sv | 核对端口宽度（46-166）、needEnqueue/ready 压紧（1095-1136、1248-1257、1370-1376）、allocated/datavalid 复位与更新（6177-6405、6407 起）、uop 写入优先级（13949 起）、CAM 连接（18611-18626）、两端口选择过滤（1857-1871、2278-2302）及 mdpTrain/perf 输出（17312-17318、19015-19036）。端口与结构匹配规格；保留输出拍 redirect 与 perf 未复位候选，SqPtr 比较经动态边界复核 ruled-out。 |
| LoadQueueRAW/LoadQueue.scala | 已读全文 363 行；本文件是父级包装，仅实例化并连接 LoadQueueRAW 的 redirect/storeIn/stAddrReadySqPtr/query/mdpTrain/rollback->nuke_rollback/rawFull（249-254、287-313、335-345），未引入额外 leaf 行为，不单独产生候选。 |
| LoadQueueRAW/LqPAddrModule_1.sv | 56×24-bit CAM，3 写 2 读；写路径 DelayNWithValid_65 加 data_N 两级（642-647、1338-1405）；比较为 paddr[23:2] 相等且（line 模式或低 2 位相等）（1407-1412 起）。word/line 语义与候选规格一致；高位截断 alias 由 S-ADDR-ALIAS 动态观察，合同仍 open。 |
| LoadQueueRAW/LqMaskModule.sv | 56×16-bit mask CAM，写路径同样两级（640-647、999-1046、1399-1404）；匹配为 |(store_mask & load_mask)（1405-1408 起）。零 mask/不相交 mask 无命中，wline 仍要求 mask 相交，符合候选规格。 |
| LoadQueueRAW/BitMapFreeList_1.sv | 56 槽、窗口 6，slot 选择按 mod 6（59-95）；refill 每拍最多 3 槽（994-998、1312-1355）；windowCount/reservedMask 更新（1356-1362）；canAllocate_0/1/2 分别对应窗口非空、>=2、>=3（1582-1584）；异步复位初值（1298-1309）。批量释放后 lqFull 持续拍数由定向实验记录，吞吐合同仍 open。 |
| LoadQueueRAW/DelayN_10.sv | 3 级 1-bit 移位寄存器，无复位（52-59、80）。对应 TotalSelectCycles=3 的 valid 延迟；输出还受 entryNeedCheck 复位路径门控，需动态核对复位暖机。 |
| LoadQueueRAW/DelayN_8.sv | 1 级无复位寄存器（52-54、73）。用于 CAM bank 写使能第一级延迟，与两级数据写对齐，无独立候选。 |
| LoadQueueRAW/DelayNWithValid.sv | 1-bit 数据 3 级延迟，valid_REG/valid_REG_1 异步复位而 data/data_1/res_bits 无复位（54-76、103）。有效链与数据移位对齐，payload 仅在对应 valid 拍被比较。 |
| LoadQueueRAW/DelayNWithValid_62.sv | 7-bit 数据 1 级使能寄存，无复位（53-57）。用于 bank 写地址译码第一级，无独立候选。 |
| LoadQueueRAW/DelayNWithValid_65.sv | 24-bit 数据 1 级使能寄存，无复位（53-57）。用于 partial paddr 写第一级，与 data_N 组成两级写延迟，无独立候选。 |
| LoadQueueRAW/DelayNWithValid_113.sv | 16-bit 数据 1 级使能寄存，无复位（53-57）。用于 mask 写第一级，与 data_N 组成两级写延迟，无独立候选。 |
| LoadQueueRAW/DelayNWithValid_158.sv | 7-bit ftqIdx{flag,value} 3 级延迟，valid 链复位、数据链无复位（56-87、117-118）。与 store 有效延迟对齐，无独立候选。 |
| LoadQueueRAW/DelayNWithValid_159.sv | 5-bit ftqOffset 3 级延迟，valid 链复位、数据链无复位（54-76、103）。与 store 有效延迟对齐，无独立候选。 |

## 候选动态复核结论

| 候选 | 状态 | 本次动态依据与残余 |
|---|---|---|
| S-REDIRECT-OUTPUT | unconfirmed | 全量 `results/20261225T184628Z-46be83d8` 的 `tests/test_scenario_templates.py::test_scenario_redirect_window` PASS（含 delay=3 输出窗口 redirect 合法观察对照：needFlush=True 仍未取消在途 rollback；delay 0/1/2 均取消）。缺失独立 redirect/needFlush 输出拍取消合同与波形原件。 |
| S-REVOKE-INFLIGHT | unconfirmed | 定向 `results/20261226T010613Z-400096f2` 的 `tests/test_static_candidates.py::test_static_revoke_inflight_observation` PASS：同拍 load+store 后，下一拍 revokeLastCycle 取消响应；两拍 revokeLastLastCycle 仍输出原 load 身份 rollback（同拍无 revoke 对照也输出）。失败原件 `results/20261226T010547Z-8e49ed03` 记录 last-last 分支期望取消但 actual valid=1。缺 revoke producer 合同与波形。 |
| S-PADDR-ALIAS | unconfirmed | 全量 `results/20261225T184628Z-46be83d8` 的 `tests/test_scenario_templates.py::test_scenario_addr_alias` PASS：仅 paddr[47:28] 不同、paddr[27:4] 相同的 store 产生 alias rollback，两个控制（不同 partial paddr 静默；原地址命中）同时核对。缺 DCacheVWordOffset 与 paddr 合法域/保守 alias 消费者合同。 |
| S-PERF-RESET | unconfirmed | 静态确认 perf 两级寄存器位于无复位 always 块（LoadQueueRAW.sv:13949-17319）。全量中 `test_scenario_perf_event` 与 `test_scenario_reset_recovery` PASS 只覆盖 6 拍空闲 reset+4 拍 warmup 后 perf=0，不能区分复位保持期有事件或释放后前两拍观察。缺 reset 保持/输入合法/暖机合同，未执行短复位探针。 |
| S-FREELIST-RECOVERY | unconfirmed | 定向 `results/20261226T010613Z-400096f2` 的 `tests/test_static_candidates.py::test_static_freelist_recovery_observation` PASS：56 槽满后合法 redirect 一次释放，io_lqFull 在 offset 0/2/4 三个上升沿快照保持 1，offset 6 起为 0（redirect 边沿后持续 2 拍）。全量 `test_scenario_cap_fill`/`test_scenario_drain_ptr` PASS 显示等待 8 拍后恢复。缺回收吞吐/延迟独立合同。 |
| S-SQPTR-COMPARE | ruled-out | 生成比较为 first_flag XOR first_flag XOR ({second_flag,value} 7-bit 小于比较)，即 256 环的常规 ring isBefore；附带候选文档 design__load-queue-raw.md:16 明确 second_flag 是逻辑位置第 6 位、first_flag 是 128 项环位、活动窗口<128，不存在独立翻转的合法编码。全量 `results/20261225T184628Z-46be83d8` 的 `test_scenario_drain_ptr`、`test_scenario_alloc_sq_equal`、`test_scenario_alloc_pack` PASS 覆盖 63→64（second_flag）与 127→128（first_flag）边界与相等/稀疏 lane。适用范围限该编码；若上游合同给出不同 SqPtr 编码需重开。 |

## 待确认候选与后续实验

以下为本次复核后的机器关联记录；unconfirmed 项均保留明确的缺失证据与下一实验，ruled-out 项引用实际反证与适用范围。

```yaml
kind: static_review
dut: LoadQueueRAW
sources:
  - path: LoadQueueRAW/LoadQueueRAW.scala
    review: 已逐项检查端口、56 槽分配与 needEnqueue、3 lane offset 压紧、释放与 revoke、两 store 端口检测、最老选择、rollback/mdpTrain 与 perf；候选见下方
  - path: LoadQueueRAW/LoadQueueRAW.sv
    review: 已核对端口位宽、ready 压紧、allocated/datavalid 复位与更新、uop 写入优先级、CAM 连接、两端口选择过滤、mdpTrain 与 perf 输出；候选见下方
  - path: LoadQueueRAW/LoadQueue.scala
    review: 仅父级包装与 LoadQueueRAW 连接关系，无额外 leaf 行为；无独立候选
  - path: LoadQueueRAW/LqPAddrModule_1.sv
    review: 已核对 56x24 CAM 两级写路径及 word/line 地址比较；高位截断候选见下方
  - path: LoadQueueRAW/LqMaskModule.sv
    review: 已核对 56x16 mask CAM 两级写路径及 mask 相交比较；无独立候选
  - path: LoadQueueRAW/BitMapFreeList_1.sv
    review: 已核对窗口、slot 选择、refill 限速、reservedMask 与 canAllocate 阈值；批量回收限速候选见下方
  - path: LoadQueueRAW/DelayN_10.sv
    review: 三级无复位移位寄存器，对应 TotalSelectCycles=3；无独立候选，复位暖机待动态核对
  - path: LoadQueueRAW/DelayN_8.sv
    review: 单级无复位延迟，用于 CAM 写使能第一级；无独立候选
  - path: LoadQueueRAW/DelayNWithValid.sv
    review: 1-bit 数据三级带 valid 延迟，valid 链异步复位、数据链无复位；无独立候选
  - path: LoadQueueRAW/DelayNWithValid_62.sv
    review: 7-bit 数据单级使能延迟，无复位，用于 bank 写地址第一级；无独立候选
  - path: LoadQueueRAW/DelayNWithValid_65.sv
    review: 24-bit 数据单级使能延迟，无复位，与 LqPAddrModule_1 data 寄存器组成两级写延迟；无独立候选
  - path: LoadQueueRAW/DelayNWithValid_113.sv
    review: 16-bit 数据单级使能延迟，无复位，与 LqMaskModule data 寄存器组成两级写延迟；无独立候选
  - path: LoadQueueRAW/DelayNWithValid_158.sv
    review: 7-bit ftqIdx 三级带 valid 延迟，valid 链复位、数据链无复位，与 store 有效对齐；无独立候选
  - path: LoadQueueRAW/DelayNWithValid_159.sv
    review: 5-bit ftqOffset 三级带 valid 延迟，valid 链复位、数据链无复位，与 store 有效对齐；无独立候选
candidates:
  - id: S-REDIRECT-OUTPUT
    source: LoadQueueRAW/LoadQueueRAW.scala
    line: 291
    hypothesis: 最后一级最老选择仅用 RegNext(io.redirect) 过滤被 flush 的 load，未检查 rollback 输出同拍的 io.redirect；输出拍同拍 redirect 命中该 load 时 io_rollback_*_valid 可能仍为 1，生成 RTL 的 allRedirect_0_valid 也只使用上一拍 registered redirect（LoadQueueRAW.sv:1857-1871）。
    status: unconfirmed
    evidence: >-
      动态观察复用全量 results/20261225T184628Z-46be83d8 的 nodeid
      tests/test_scenario_templates.py::test_scenario_redirect_window（PASS）：该用例的 delay=3 输出窗口 redirect 观察对照在 needFlush=True 时仍观察到在途 rollback 有效并输出原 load 身份，delay=0/1/2 对照为取消。
      缺失证据：上游 Redirect/needFlush 合法时序与输出拍取消窗口的独立权威合同（设计/验证规格中为 inferred/open，验证规格 S-REDIRECT-WINDOW 保留 gap）；本次 RunToffee 与 WaveInfo 均报告 Native DUT produced no waveform，无可引用 waveform_evidence，因此不能标为 rtl。
      下一实验：取得 Redirect producer 合同明确输出拍 redirect 是否必须取消在途 load；若合同要求取消，新增合同锚定的负期望定向用例并在具备 trace 的构建上采集真实失败节点窗口。
  - id: S-REVOKE-INFLIGHT
    source: LoadQueueRAW/LoadQueueRAW.scala
    line: 205
    hypothesis: willRevoke 只在 store 采样拍组合计算并进入 entryNeedCheck；若 load 在分配后被 store 命中，随后在 store 采样之后 1 至 2 拍通过 revokeLastCycle/revokeLastLastCycle 合法撤销，该 load 已进入选择流水且不会在后续级被 revoke 过滤，仍可能输出 rollback。
    status: unconfirmed
    evidence: >-
      定向实验 results/20261226T010613Z-400096f2 的 nodeid tests/test_static_candidates.py::test_static_revoke_inflight_observation（PASS）：load 与更老匹配 store 同拍接受后，下一拍通过合法非分配 carrier query 的 revokeLastCycle 撤销该 load 时，响应窗口内无 rollback；同拍无 revoke 对照与两拍 revokeLastLastCycle 分支在 T+8 快照仍输出该 load/store 身份的 rollback（字段经独立输入期望逐项比较）。
      区分性失败原件 results/20261226T010547Z-8e49ed03 同 nodeid（FAIL）：last-last 分支按取消期望比对时 actual valid=1；results/20261226T010438Z-7e7bafa9 同 nodeid（FAIL）：last 分支响应处 actual valid=0。
      缺失证据：上游 LoadQueueReplay/LoadUnit 的 revoke 产生合同未定义 store 采样后的合法撤销是否必须取消已采样的 rollback（RAW-REVOKE/RAW-PIPELINE 为 inferred，S-REVOKE-HISTORY 保留观察盲区 gap）；WaveInfo 对该节点报告 Native DUT produced no waveform，缺 waveform_evidence；要求 basis 非 confirmed，不能标为 rtl。
      下一实验：取得 revoke 合同确认 2 拍撤销对在途选择的取消义务并修复 trace/波形构建，随后以合同锚定期望复跑并记录失败 nodeid 与信号窗口。
  - id: S-PADDR-ALIAS
    source: LoadQueueRAW/LqPAddrModule_1.sv
    line: 1408
    hypothesis: partial paddr 只保存 paddr[27:4] 共 24 位，比较时丢弃 paddr[47:28]；活动窗口内两个仅在 bit28..47 不同的 48-bit 地址会在 CAM 中 alias 并触发保守 rollback。
    status: unconfirmed
    evidence: >-
      动态观察复用全量 results/20261225T184628Z-46be83d8 的 nodeid tests/test_scenario_templates.py::test_scenario_addr_alias（PASS）：记录 paddr=0x1000 的 load 后，仅 paddr[47:28] 不同且 paddr[27:4] 相同的 store 触发 rollback 并匹配该 load 身份；不同 partial paddr 对照静默，原地址对照同样命中。
      缺失证据：DCacheVWordOffset 定义、paddr[47:28] 合法域与是否接受保守 alias 的独立需求合同未提供（RAW-ADDRESS 为 inferred）；无波形原件，不能标为 rtl。
      下一实验：取得 DCacheVWordOffset 与 paddr 域/消费者合同；若高位必须区分则补合同锚定负例，若设计明确接受保守 alias 则记录为设计特性并关闭。
  - id: S-PERF-RESET
    source: LoadQueueRAW/LoadQueueRAW.sv
    line: 17312
    hypothesis: io_perf_0_value 与 io_perf_1_value 的两级流水寄存器（io_perf_0_value_REG/_REG_1、io_perf_1_value_REG/_REG_1）不在异步复位块内，reset 不清零 perf 流水；若复位保持期间存在 fire/rollback 或释放后未满两拍即观察，perf 输出可能非 0。
    status: unconfirmed
    evidence: >-
      静态确认 perf 寄存器赋值位于 LoadQueueRAW.sv:13949-17319 的无复位 always @(posedge clock) 块，不在 LoadQueueRAW.sv:6177 的复位块内。
      动态观察复用全量 results/20261225T184628Z-46be83d8 的 tests/test_scenario_templates.py::test_scenario_perf_event（PASS，reset 后等待 4 拍并核对 4 tick 延迟 perf=0）与 test_scenario_reset_recovery（PASS，6 拍空闲 reset + 4 拍 warmup），二者均未覆盖复位保持期存在 fire/rollback 或释放后前两拍 perf 观察。
      缺失证据：权威 reset 保持拍数、reset 期间输入合法性与 perf 暖机合同（RAW-RESET/RAW-PERF 为 open/inferred），短复位探针合法性未确认，因此未运行该探针；无波形原件。
      下一实验：取得 reset 合同后制造复位前非零 fire/rollback，按合同保持并逐拍观察复位释放后前两拍 io_perf_0/1_value 与历史事件对账。
  - id: S-FREELIST-RECOVERY
    source: LoadQueueRAW/BitMapFreeList_1.sv
    line: 997
    hypothesis: FreeList 每拍最多 refill 3 槽（refillReq_0/1/2），而 allocated 可在单拍因 stAddrReadySqPtr 前跳或 redirect 批量清除最多 56 项；批量释放后 windowCount 与 lqFull/ready 恢复会被限速为每拍最多 3 槽，可能出现数拍持续 lqFull。
    status: unconfirmed
    evidence: >-
      定向实验 results/20261226T010613Z-400096f2 的 nodeid tests/test_static_candidates.py::test_static_freelist_recovery_observation（PASS）：合法 fill 满 56 槽后以 redirect(level=0, robIdx=0,0,0) 单拍释放全部记录，io_lqFull 序列在相对 redirect 快照 tick offset 0/2/4 为 1、offset 6 起为 0（共 3 个高快照，即释放边沿后持续 2 拍），观察窗口内无 rollback/mdpTrain。
      静态确认 refillReq_0/1/2 与 _refillCount_T_2 上限为每拍 3 槽（BitMapFreeList_1.sv:994-998,1356-1357）。全量 results/20261225T184628Z-46be83d8 的 tests/test_scenario_templates.py::test_scenario_cap_fill 与 test_scenario_drain_ptr（PASS）显示等待 8 拍后 lqFull=0。
      缺失证据：容量回收延迟/吞吐的独立权威合同未提供（RAW-CAPACITY/RAW-DRAIN 为 inferred）；无波形原件，不能标为 rtl。
      下一实验：取得回收时序与吞吐合同后逐拍对账 partial/full 释放的 ready 压紧与再分配吞吐，并确认该恢复延迟是否允许。
  - id: S-SQPTR-COMPARE
    source: LoadQueueRAW/LoadQueueRAW.sv
    line: 1098
    hypothesis: needEnqueue 的 SqPtr 比较仅将 first_flag 异或作为 wrap 位，并与 {second_flag, value} 组成的 7-bit 值比较；若合法 SqPtr 编码允许 second_flag 独立翻转，则该比较可能误判 isBefore。
    status: ruled-out
    evidence: >-
      反证：附带候选文档 LoadQueueRAW/design__load-queue-raw.md:16 明确 SQ 为 64 物理项×2=128 逻辑项，second_flag 是逻辑位置第 6 位、first_flag 是 128 项环位，活动窗口小于 128 且指针只向前推进，不存在 second_flag 独立翻转的合法编码。
      生成 RTL LoadQueueRAW.sv:1093-1099 的 needEnqueue 表达式为 first_flag XOR first_flag XOR (7-bit < 比较)，在 {first_flag,{second_flag,value}} 的 256 项环上等价于标准 isBefore（同环按 7-bit 顺序，跨环取反）。
      动态反证：全量 results/20261225T184628Z-46be83d8 的 tests/test_scenario_templates.py::test_scenario_drain_ptr（PASS）覆盖 63→64（second_flag 0→1）与 127→128（first_flag 0→1）释放边界，test_scenario_alloc_sq_equal 与 test_scenario_alloc_pack（PASS）覆盖相等与稀疏 lane 判定，均与独立输入 SqPtr 环账本一致。
      适用范围：仅对上述 128 逻辑项+环位编码与已测边界成立；若上游提供不同 SqPtr 编码合同需重开。附带文档非设计 owner 批准，不构成 confirmed 需求来源。
```

## 后续实验

继续以缺失的独立 producer/consumer 合同为主线：Redirect 输出拍取消窗口、revoke 两拍在途取消、paddr[47:28] 合法域与保守 alias、reset 保持/暖机与 perf、容量回收吞吐。修复 trace/波形构建后可对本轮定向节点补采真实信号窗口；取得 confirmed 合同后再定义 contract-anchored 期望并按需将候选升级为 rtl 或关闭为 ruled-out，不将本轮 unconfirmed 或功能覆盖结果表述为硬件全部通过。
