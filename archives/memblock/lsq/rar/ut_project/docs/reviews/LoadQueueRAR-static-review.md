
# LoadQueueRAR 静态候选审查

## 逐源与待确认事项

本审查对照 ut_project/docs/spec/design/LoadQueueRAR.md 与 guide_doc/ut_static_review.md，逐文件核对真实 RTL 闭包（UTProject inspect 盘点）中的控制、状态、位宽、时序与复位范围。以下候选均为可证伪怀疑点，不代表已确认设计缺陷；本阶段以定向动态运行 results/20261225T171412Z-afdd152a（4/4 PASS，含既有 release 窗口节点与新增 3 个候选定向节点）逐项复核：S-RELEASE-STALE-1 按实际反证范围 ruled-out，其余三项因缺权威合同保持 unconfirmed，具体依据与下一实验见各候选 evidence；已确认项与 open 项与设计规格 OPEN-1..7 保持一致。

已核对观察精度（observation-precision）：导出端口仅含 io_query_{0,1,2}_req_ready、io_query_{0,1,2}_resp_valid/nuke、io_lqFull、io_perf_0_value/io_perf_1_value；validCount、allocated/released、uop、CAM data_i、FreeList 内部状态均未导出（LoadQueueRAR.sv:46-103），不能作为 expected 来源。perf 高 4 位恒 0（12060-12061），无效响应 payload 不比较（resp_valid=0 拍），48 位 paddr 经 16 位 hash 裁剪属设计编码而非端口裁剪（11221-11304）。

```yaml
kind: static_review
dut: LoadQueueRAR
sources:
  - path: LoadQueueRAR/LoadQueueRAR.sv
    review: "逐段核对端口 46-103、needEnqueue 与 ready 压紧 1172-1222/1414-1423/1616-1628、release 初值 2227-2238/2516-2521、释放判定 2522-2563、revoke 3995-3998/4190-4191/4581-4585、异步复位 4586-4783、released 更新 5265-5744、无复位时序块 5753-9919（uop/CAM 写、release 流水、revoke 历史、resp mask、REG_i、perf）、nuke 汇总 1834-1866、hash 折叠 11221-11304、lqFull 11918-12059 与 perf 输出 12060-12061。控制与位宽同规格候选一致；发现 release 流水残留、release 窗口与复位未覆盖流水三类静态候选，见下。"
  - path: LoadQueueRAR/BitMapFreeList.sv
    review: "核对 6 槽分配窗口状态（allocateWindow_0..5、headPtr/tailPtr/windowCount、reservedMask）与复位初值 2541-2552、槽位选择 84-95、canAllocate 门限 2649-2651（>=1/2/3）、refill 请求 1786-1790、reservedMask 清除与补充 2243-2345、指针环绕 2236-2239/2591-2598、windowCount 更新 2599-2600。分配槽位与 LoadQueueRAR 的 enqIndex 映射一致；回收延迟由 window/refill 流水决定，未发现新的独立缺陷候选，回收延迟模型需动态校准。"
  - path: LoadQueueRAR/LqPAddrModule.sv
    review: "核对端口 46-...（仅写端口 wen/waddr/wdata、releaseMdata_2、releaseMmask_2_*、releaseViolationMmask_0..2_*）、写地址译码 615-617、data_0..95 写入 always @(posedge clock) 1194-1675、组合比较输出 2079-2176 与 2380-2462。CAM 无 reset 端口且 data 无复位，但 allocated=0 掩蔽未分配槽，分配同沿写入 data；写流水 DelayN 模块为零延迟透传，产生 CAM 写入延迟候选（见下）。"
  - path: LoadQueueRAR/DelayN_159.sv
    review: "全文件 9 行：纯组合 assign io_out = io_in，无寄存器与延迟。用于 LqPAddrModule 的 bankWriteEn 通路，确认当前闭包不引入写使能拍数延迟。"
  - path: LoadQueueRAR/DelayNWithValid_14.sv
    review: "全文件 9 行：12 位 io_in_bits 到 io_out_bits 的组合透传，无寄存器。用于写地址译码通路，确认写地址不延迟。"
  - path: LoadQueueRAR/DelayNWithValid_17.sv
    review: "全文件 9 行：16 位 io_in_bits 到 io_out_bits 的组合透传，无寄存器。用于写数据通路，确认 CAM 写数据同拍可用。"
  - path: LoadQueueRAR/LoadQueueRAR.scala
    review: "逐行核对 1-285：IO 35-52、partial paddr 折叠 54-84、allocated/uop/paddrModule/freeList/released 101-121、release1Cycle/release2Cycle 126-131、needEnqueue 137-140、accepted/offset/ready/写入与 released 初值 143-186、deqNotBlock/needFlush 191-198、revoke 历史 200-218、query 响应与 nuke mask 226-244、release 标记 249-259、lqFull/validCount 265-268、perf 270-283。与生成 SV 一一对应；其中 124 行注释 PAddr write needs 2 cycles 与零延迟闭包冲突，作为候选 S-CAM-LATENCY-1 保留。"
  - path: LoadQueueRAR/LoadQueue.scala
    review: "核对 LqPtr 定义 36-60（120 项非 2 幂环与 addWrapCircles/isRotateBy）及 LoadQueue 集成连接 232-244/312（rarNukeQuery、release、ldWbPtr、validCount 导出、rarFull 接 lqFull）。本文件仅作端口角色与参数域依据，RAR 内部行为由 LoadQueueRAR 承担；集成层连接与设计规格上游生产者/消费者表一致，无本层新增候选。"
candidates:
- id: S-RELEASE-STALE-1
  source: LoadQueueRAR/LoadQueueRAR.sv
  line: 5266
  hypothesis: released_i 在重分配拍把旧一拍 release 流水 REG_i 与新条目初值按位或（5265-5744），而 REG_i 由边沿 N 的 releaseMmask & allocated_i & release_valid
    锁存（9813-9908）且不随释放清除；若旧条目在边沿 N 被 release 命中的同沿被 ldWbPtr/redirect 释放、并在下一拍槽位被复用给不同 paddr 的新条目，残留 REG_i 可能把新条目 released
    置 1，使更老同 hash 查询误 nuke。
  status: ruled-out
  evidence: 动态定向实验：results/20261225T171412Z-afdd152a，nodeid tests/test_static_candidates.py::test_static_release_stale_release_hit_same_edge_free_and_earliest_reuse（PASS）。对
    ldWbPtr 与 redirect 两种同沿释放、release 命中与无 release 成对控制均执行：旧条目在边沿 N 被 release 命中并释放后，独立模型显示 FreeList 分配窗口在 N+1、N+2 均不含该槽（最早
    N+3 才到窗口头），假设要求的下一拍同槽复用不可达；在最早可达的 N+3 复用槽分配 nc=0/dataValid=0 的不同 cacheline 新条目后，更老同 hash 探针 new_nuke=0、旧地址探针=0、已释放 filler
    正对照=1，release 与无 release 控制结果一致。反证范围限于当前 FreeList 回收延迟下的残留 REG_i 污染路径，不泛化排除其他 release 竞态。
- id: S-RELEASE-WINDOW-1
  source: LoadQueueRAR/LoadQueueRAR.sv
  line: 2229
  hypothesis: 新分配 released 初值只比较当前拍 io_release 与一级寄存 release2Cycle_valid_REG/bits（2227-2238、2516-2521、7770-7772），与验证侧资料声称的两级
    release2Cycle 窗口冲突；按当前 RTL，release 后第 2 拍及以后分配不会因该 release 置 released。
  status: unconfirmed
  evidence: 动态定向实验：results/20261225T171412Z-afdd152a，nodeid tests/test_scenario_templates.py::test_release_init_window_and_nc_datavalid_initialization（PASS；同节点在签名全量
    results/20261225T170345Z-18e1665d 亦 PASS）。覆盖分配与 release 拍距 0/1/2/3、nc=1、dataValid=0、同 line 与同 hash 不同 line 对照：实测拍距 0/1
    同 cacheline 置 released（后续更老同 hash 探针 nuke=1），拍距 2/3 不置位（nuke=0），与当前 RTL 一级 release2Cycle 窗口一致、与验证侧“两级寄存”描述冲突。缺 OPEN-4
    权威 release 窗口合同，不能改标 rtl 或 ruled-out；下一实验需设计 owner 确认窗口并据此重定 oracle。
- id: S-CAM-LATENCY-1
  source: LoadQueueRAR/LqPAddrModule.sv
  line: 1194
  hypothesis: CAM data_i 在分配同一边沿写入且无流水延迟（1194-1675，DelayN_159/DelayNWithValid_14/17 均零延迟透传），新条目最早下一采样边沿即可被查询匹配；与 LoadQueueRAR.scala:124
    注释 PAddr write needs 2 cycles 不一致，首次可匹配拍可能比注释预期早 1-2 拍。
  status: unconfirmed
  evidence: 动态定向实验：results/20261225T171412Z-afdd152a，nodeid tests/test_static_candidates.py::test_static_cam_latency_query_visible_at_n_plus_one_and_n_plus_two（PASS）。在边沿
    N 分配 released 记录后，N+1 拍施加更老同 hash 探针得到 nuke=1、不同 hash 对照 nuke=0，N+2 拍再次施加同 hash 探针仍 nuke=1；实测新条目最早下一采样边沿即参与匹配，符合当前闭包零延迟
    CAM 与独立模型预测，与 LoadQueueRAR.scala:124 注释“PAddr write needs 2 cycles”冲突。缺 OPEN-7 权威 CAM 写入延迟合同，不能确认缺陷；下一实验需设计 owner 明确零延迟或
    2 拍合同（或提供带文档延迟参数的对照构建）。
- id: S-RESET-PIPE-1
  source: LoadQueueRAR/LoadQueueRAR.sv
  line: 5753
  hypothesis: 异步复位仅清 allocated/released/lastCanAccept（4586-4783），uop、release2Cycle、lastAllocIndex/lastLastCanAccept/lastLastAllocIndex、REG_i、ldLdViolationMask、resp_valid、perf
    寄存器均在无复位 always 块（5753-9919）；若复位释放后未充分 idle 暖机即发有效请求，残留状态可能污染首拍 released/revoke/perf/响应。
  status: unconfirmed
  evidence: 动态定向实验：results/20261225T171412Z-afdd152a，nodeid tests/test_static_candidates.py::test_static_reset_pipe_first_query_clean_across_warmup_counts（PASS）。预置待结响应、nuke/perf
    流水、release/REG 与 revoke/接受历史后，施加 2 拍 idle 复位并在释放后暖机 0/1/2/3/4 拍施加首拍有效查询与 revoke 全 1：warmup=0 首拍 perf1=1（仍暴露复位前两级 perf1
    残留）、resp_valid=0、perf0=0；warmup=1/2/3/4 首拍 perf0=perf1=0 且 resp_valid=0，旧记录探针=0、新分配在 revoke 历史下仍被正探针命中=1。候选合法最小暖机 ≥2 拍下测试态首拍无残留污染，但
    warmup=0 残留表明未复位流水效应存在；缺 OPEN-7/OBS-5 权威清理范围与暖机拍数，保持 unconfirmed；下一实验需设计 owner 确认最小暖机/复位清理合同或补充其他残留状态要求。
```

## 后续实验

已完成的定向动态复核见 results/20261225T171412Z-afdd152a：S-RELEASE-STALE-1 在 ldWbPtr/redirect 两种同沿释放与 release/无 release 对照下验证下一拍同槽复用不可达、最早 N+3 复用槽无污染（ruled-out，范围见 evidence）；S-RELEASE-WINDOW-1 复核拍距 0/1/2/3（既有 S-RELEASE-INIT 节点）确认当前 RTL 一级窗口；S-CAM-LATENCY-1 复核 N+1/N+2 查询确认零延迟匹配；S-RESET-PIPE-1 复核 0/1/2/3/4 拍暖机首拍，发现 warmup=0 首拍 perf1 残留、warmup≥2 候选合法域内首拍干净。后续仅在设计 owner 提供 OPEN-4 release 窗口、OPEN-7/OBS-5 reset 清理/暖机与 CAM 写入延迟的权威合同后，按 guide_doc/ut_static_review.md 重新判定这些 unconfirmed 项，并在合同允许时补充相应 oracle 与定向节点；当前不将任何 unconfirmed 项改标 rtl，也不把缺权威合同解释为通过。
