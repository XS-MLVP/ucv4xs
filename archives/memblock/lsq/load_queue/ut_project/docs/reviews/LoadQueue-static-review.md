
# LoadQueue static_review

## 复核结论

本轮为 derive 模式，设计规格 9 条 FC 中 7 条 inferred、2 条 open（FC-REDIR、FC-PROTOCOL-DOMAIN），没有独立确认的 requirement；依据 guide_doc/ut_static_review.md，33 个候选均不满足 ruled-out 所需的已确认 requirement 条件，且无失败 nodeid/WaveInfo 证据支持 rtl，也没有独立依据将任何残余划为 out-of-domain，因此 33 项全部保留 unconfirmed。已逐项对照当前全量运行 results/20261226T113518Z-27c75d56（64 PASS、0 FAIL，build_id 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3，功能场景节点均通过）与现有 active 场景/测试源码，在每项 evidence 中区分当前运行已覆盖/不能区分的范围、缺少的合同或观察证据以及下一步定向实验。本轮 stage 19 仅将运行引用与当前全量结果对齐并核对既有覆盖/随机补测节点，未改动任何候选的 source/line/hypothesis，也未改写既有运行/波形原件。

```yaml
kind: static_review
dut: "LoadQueue"
candidates:
- id: S-AGE-1
  source: LoadQueue/AgeDetector_36.sv
  line: 136
  hypothesis: 同一拍内 io_deq[i] 与任一 io_enq_*[i] 同时命中同一槽位时，_GEN_i = (enq) & ~deq 被清零，入队不会置位/更新对角线 age_i_i 及各列年龄，导致新入队项在年龄矩阵中被当作无效或丢失与既有项的先后关系；若
    LoadQueueReplay 允许释放与再分配同拍命中同槽，后续 3 路 replay 选择可能漏选或乱序。
  status: unconfirmed
  evidence: 静态审阅 AgeDetector_36.sv:115-155、238-253；当前全量 run results/20261226T113518Z-27c75d56 的 test_s_replay_wrap36（PASS）只顺序完成 12 拍×3 路分配并释放/复用 36 槽，未构造同拍释放与再分配同一槽位；Replay 侧 enq 掩码取新分配槽、deq 取释放槽，且 FreeList 仅对 ~allocated 槽分配，静态上同拍同槽是否可达未证。缺少证据：同拍同槽入队/出队的合法生产者可达性与 Replay 独立合同（FC-REPLAY inferred）。下一实验：36 项满后在同拍给释放反馈并发出 lrqAlloc，若 allocIndex 复用被释放槽则检查 AgeDetector io_out 顺序/重复并对照独立年龄账本；若不可达则登记生产者约束。
- id: S-AGE-2
  source: LoadQueue/AgeDetector_36.sv
  line: 242
  hypothesis: 两个以上入队口（io_enq_0..2）同拍命中同一槽位时，对角线置 1 条件中的重复项项被取反使 age_i_i 清零，槽位被标为无效，随后 io_out 可能漏掉该槽或使 ready 选择错误；若上层未保证 3
    路 enq 槽互异则可由合法并发分配触发。
  status: unconfirmed
  evidence: 静态审阅 AgeDetector_36.sv:238-244 与三路 enq 重复项取反；当前全量 run results/20261226T113518Z-27c75d56 的 test_s_replay_wrap36（PASS）连续 12 拍三路同拍分配 36 项，观测 set(allocIndex)==set(range(36)) 且 duplicate_active==0，说明已测合法序列中三路分配槽互异；但未覆盖同拍释放后再分配、窗口边界或非法重复 enq，且无确认的槽唯一性独立合同（FC-REPLAY inferred）。下一实验：在满/近满与同拍释放场景下连续三路分配，核对 allocIndex 唯一性及 AgeDetector ready/io_out 选最老项顺序并对照独立年龄模型；若上层合同保证槽唯一则记录前提。
- id: S-ARB-1
  source: LoadQueue/Arbiter16_LqPtr.sv
  line: 85
  hypothesis: 固定优先级 0→15 且没有输入 0 的 ready 端口，持续请求可能饿死低优先级项并使输入 0 无法观测授权；若消费者需要按 lqPtr 年龄/轮转选择而非固定索引优先，则会产生错误选择或死锁。
  status: unconfirmed
  evidence: 静态审阅 Arbiter16_LqPtr.sv:71-164，固定 0→15 优先级且无 io_in_0_ready；实际仅例化为 LoadQueueUncache.sv:6923/6991 的 mmioWakeup_arb/ncWakeup_arb，输出直连 io_mmioWakeup/io_ncWakeup 给 Replay，无 ready 回传。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_uncache_req_resp、test_s_uncache_error、test_s_uncache_capacity16（均 PASS）每次只让单条或顺序完成的 entry 产生 wakeup，未制造多 entry 同时持续 wakeup 的饥饿窗口。缺少证据：唤醒公平性/服务上界及 entry0 持续有效时低索引是否可被服务的合同（FC-UNCACHE/FC-REPLAY inferred）。下一实验：填充 16 项并循环给 entry0 新请求使其持续 wakeup，同时令 entry1..15 在 state3 等待，观察 io_mmioWakeup/ncWakeup 的服务顺序与 starve 周期并对照合同。
- id: S-DLY-1
  source: LoadQueue/DelayNWithValid.sv
  line: 69
  hypothesis: 数据级 data/data_1/res_bits 无复位且模块不导出输出有效位，复位释放后前 3 拍 io_out_bits 可能为随机/陈旧 1bit；若上层在对应响应有效条件之外使用该输出，会把无关值当作真实状态。
  status: unconfirmed
  evidence: 静态审阅 DelayNWithValid.sv:59-103，valid 移位异步复位但 data/res_bits 无复位且无输出 valid；实例仅见 LoadQueueRAW.sv:18955/18983 的 stIsRVC_0/1_pipMod，输出只在 io_rollback_* valid 时作为 payload 被消费，与 DelayN_10 的 rollbackLqWb_valid_delay 延迟对齐。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_raw_conflict_rollback/nonconflict/unready/wrap56（PASS）均在复位后从无历史 store 状态开始，未填满 3 拍延迟线后再复位或检查首拍陈旧 stIsRVC。缺少证据：OBS-RESET-STATE 的精确初态/复位窗口合同及无复位寄存器的合法初值。下一实验：复位前令 storeAddrIn valid 且 tlbMiss=0 连续驱动不同 isRVC 以填满延迟线，复位释放后保持输入空闲并观察首 3 拍 rollback/mdpTrain 及 stIsRVC 是否与合法 store 对齐；有 rollback 时对照新 store。
- id: S-DLY-113-1
  source: LoadQueue/DelayNWithValid_113.sv
  line: 53
  hypothesis: 16bit 输出寄存器无复位且无有效输出，复位后首个有效事务前 io_out_bits 保持随机/上次值；若消费者将其当作无条件有效地址/编号使用，会在复位后首拍产生假事务或错误关联。
  status: unconfirmed
  evidence: 静态审阅 DelayNWithValid_113.sv:53-76，16bit res_bits 无复位且无输出 valid；实例仅在 LqMaskModule.sv:1030 等写数据流水，输出按 DelayN_8 写使能与 DelayNWithValid_62 地址选择写入 data_*，写使能/地址流水同样无复位。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_raw_conflict_rollback/nonconflict/unready（PASS）在复位后仅做合法 query/store 序列，未构造复位释放首拍无写入但流水寄存器可能非零的窗口，也未观察内部 data_* 被伪写。缺少证据：OBS-RESET-STATE 及 LqMaskModule 写流水复位后首拍合同。下一实验：仅复位释放、不驱动任何 RAW 查询/写口，观察首拍 LqMaskModule 写使能/地址/数据输出及 data_* 是否出现伪写；随后发合法 query 并与独立掩码模型比较，必要时用波形观察内部信号。
- id: S-DLY-158-1
  source: LoadQueue/DelayNWithValid_158.sv
  line: 74
  hypothesis: 6bit value+flag 的 3 拍数据寄存器无复位且无输出有效位，复位释放后或有效输入稀疏时输出保持陈旧 flag/value；若上层未按固定 3 拍延迟或独立 valid 限定消费，可能得到错误的索引/标志。
  status: unconfirmed
  evidence: 静态审阅 DelayNWithValid_158.sv:64-118，valid 移位异步复位但 6bit value+1bit flag 数据寄存器无复位、无输出 valid；实例为 LoadQueueRAW.sv:18939/18967 的 stFtqIdx_0/1_pipMod，输出在 io_rollback_*/mdpTrain valid 时直接作为 stFtqIdx 字段。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_raw_conflict_rollback（PASS）验证了活跃 store 对应字段，但未检查复位前后延迟数据陈旧窗口。缺少证据：OBS-RESET-STATE 的初态/生效沿合同及合法 storeIn 连续序列。下一实验：复位前驱动 storeIn valid 填入可区分的 ftqPtr，复位释放后驱动新 store 触发 rollback，核对 stFtqIdx 是否来自新 store；另在复位后空闲首 3 拍观察是否出现孤儿 rollback/mdpTrain 及其 stFtqIdx。
- id: S-FL-1
  source: LoadQueue/BitMapFreeList.sv
  line: 2599
  hypothesis: windowCount 以 3bit 加减 windowCount + refillCount - allocateCount 且没有下溢保护；若调用者在 canAllocate 不足或同拍竞态时给出过大的 io_allocateCount，windowCount
    会回绕到 7，后续读窗口返回陈旧/重复槽位并破坏 96 项分配唯一性。
  status: unconfirmed
  evidence: 静态审阅 BitMapFreeList.sv:75-95、1786-1790、2599-2651 与 LoadQueueRAR.sv:1220-1222；RAR 的 acceptedVec_k 受 FreeList canAllocate_k 门控且 allocateCount=sum(acceptedVec)，静态路径阻止超 canAllocate 分配。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_rar_wrap96（PASS）顺序填充 96 项并跨越槽位释放/复用一个新槽，观测每笔 req_ready=1、旧 A nuke=0、存留 B nuke=1、无额外响应，支持满窗口与回绕守恒；但未覆盖同拍三路在窗口临界（windowCount<3）时的 acceptedVec 组合，也无确认的容量/合法生产者合同（FC-RAR inferred、OBS-CAPACITY-READY）。下一实验：在 94/95/96 项边界同拍发三路 rarNukeQuery，记录 accepted/req_ready、allocateIndex/窗口行为并对照独立 96 槽账本，验证 windowCount 不回绕；需先确认三路同时分配的合法域。
- id: S-FL-2
  source: LoadQueue/BitMapFreeList_2.sv
  line: 862
  hypothesis: 36 项表没有 io_canAllocate_* 输出，windowCount 更新同样无下溢保护；若上层无法在上游准确得知可用窗口数或在 release/allocate 同拍误算容量，可能超配使 windowCount
    回绕并返回陈旧槽位，造成 replay 项被覆盖或重复分配。
  status: unconfirmed
  evidence: 静态审阅 BitMapFreeList_2.sv:46-54、81-92、862-863、804-815 与 LoadQueueReplay.sv:23367-23375、5850；Replay Freelist 无 canAllocate 输出，io_allocateCount 等于三路 alloc valid 之和且未用 io_lqFull 门控，io_lqFull 未导出顶层。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_replay_wrap36（PASS）恰分配 36 项（每拍 3 路×12 拍），断言唯一覆盖 0..35，随后释放 36 并复用 4 项；从未在全满时继续拉高 alloc valid，故不区分超配回绕假设。缺少证据：36 项容量满/credit 的合法生产者发射合同及顶部是否应导出 lq_rep_full（OBS-CAPACITY-READY，FC-PROTOCOL-DOMAIN open，FC-REPLAY inferred）。下一实验：取得合法生产者/容量合同后，在 35 或 36 项占用时发三路/额外 lrqAlloc，观察 allocIndex 是否重复、windowCount/allocated 是否回绕并与独立 36 槽账本比较；合同未确认前不把超配探针当合法反例。
- id: S-FL-3
  source: LoadQueue/BitMapFreeList_1.sv
  line: 994
  hypothesis: refill 选择用 ~reservedMask 且 reservedMask 仅在分配拍清零，若外部 io_freeBitmap 在槽被分配后仍短暂保留该位（例如同拍释放/延迟更新），该槽可在下一拍被 refill
    重新加入窗口并在仍使用时再次分配；56 项 RAW 表可能出现槽位复用/重复记录。
  status: unconfirmed
  evidence: 静态审阅 BitMapFreeList_1.sv:97-100、994-1094、1298-1358 与 LoadQueueRAW.sv 的 freeBitmap=~allocated 连接；refill 取 ~reservedMask 中 free 位，分配拍清 reservedMask、refill 置位，windowCount 加减无下溢保护。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_raw_wrap56（PASS）填满 56 项、推进 SQ 释放旧槽并回绕分配 57/58，保留项仍触发正确 rollback 身份、已释放项无陈旧 rollback，支持顺序释放/回绕守恒；未构造同一拍有槽刚被分配同时 freeBitmap/refill 观察的竞态，也未检查 windowCount 边界。缺少证据：RAW freeBitmap 生成时序与同拍 release/allocate 的合法生产者合同（FC-RAW inferred）。下一实验：在 56 项满且同拍提供释放与三路查询/分配（若合同允许），记录 canAllocate/allocateSlot/windowCount 并检查是否返回刚分配槽或重复槽，随后用对应 store 查询验证无陈旧命中。
- id: S-FL-3b
  source: LoadQueue/BitMapFreeList_3.sv
  line: 460
  hypothesis: 16 项表的 canAllocate 仅在分配前给出窗口计数，而 windowCount 在 allocateCount > windowCount 时回绕；若 uncache 上层在响应/释放同拍重算可用性时未使用
    canAllocate 门控，allocateSlot 可能取到窗口内陈旧 4bit 槽位并导致 16 项条目标识冲突。
  status: unconfirmed
  evidence: 静态审阅 BitMapFreeList_3.sv:84-95、460-461、563-568 与 LoadQueueUncache.sv:1345-1361、6362-6371；Uncache 的 s2_enqValidVec 受 canAllocate 门控，allocateCount 为被接受向量之和。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_uncache_error（PASS）填满 16 项后第 17 笔 ldin 被拒绝（overflow_req=0，nack_rollback 正确），test_s_uncache_capacity16（PASS）验证 16 个唯一 id/addr、全部释放后复用新请求字段一致，支持正常容量门控与回绕守恒；但未覆盖同拍释放与新分配并发的窗口重算，也无独立 Uncache 容量合同（FC-UNCACHE inferred、OBS-CAPACITY-READY）。下一实验：在 16 项满/15 项占用时同拍给响应释放与 2/3 路新 ldin，观察 canAllocate、allocateSlot/id 唯一性及 windowCount；对照独立 16 槽账本并确认该并发是合法激励。
- id: S-FA-1
  source: LoadQueue/FastArbiter_2.sv
  line: 197
  hypothesis: 当 io_out_valid=1 且 io_out_ready=0 时 pendingMask/rrGrantMask 保持不变，但 chosenOH 每拍由当前 valids 重新计算；若此时无 rrSelOH 命中且一个更高优先级（更小索引）输入新拉高
    valid，chosenOH 会切换到新请求，使 io_out_bits_* 在 valid 保持期间改变（例如原授权输入 3 的 payload 被新输入 0 覆盖），消费者若按 valid 稳定语义采样会收到错误或串单事务。
  status: unconfirmed
  evidence: 静态审阅 FastArbiter_2.sv:162-244，pendingMask/rrGrantMask 仅握手更新，chosenOH 每拍由当前 valids 组合重算；该仲裁器仅经 TwoLevelRRArbiter_1 的 ncReqArb（LoadQueueUncache.sv:6372）接到 PipelineRegModule，顶层 io_uncache_req 由 PipelineRegModule 输出，背压时顶层保持而非直通仲裁器。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_uncache_req_resp（PASS）只验证单笔请求在 top ready=0 时 payload 保持；未构造两个 NC entry 同时有效、pipelineReg 满且新低索引请求在 ready=0 期间到达的内部仲裁变化，也未核对服务顺序。缺少证据：FastArbiter 内部 valid/ready 稳定性与 Uncache 请求选择顺序合同（FC-UNCACHE inferred）。下一实验：先发 entry3 的 NC 请求并令 top ready=0 使 PipelineReg 保持，再发 entry1/0 的 NC 请求，观察 ncReqArb.io_out_bits 变化及 ready 恢复后的 top 握手顺序与独立请求账本，判断是合法重选还是串单。
- id: S-FA-2
  source: LoadQueue/FastArbiter_2.sv
  line: 233
  hypothesis: pendingMask 只在握手拍以当拍 valids & ~chosenOH 覆盖；背压期间新到达且未被授权的请求不进入 pendingMask，若之后有旧 pending 项持续被选而新请求反复出现，轮转掩码可能无法反映这些新请求的待处理集合，导致授权顺序偏离公平轮转或某个持续
    valid 的输入饥饿。
  status: unconfirmed
  evidence: 静态审阅 FastArbiter_2.sv:162-245，pendingMask 仅在 io_out_ready 握手拍以 valids & ~chosenOH 覆盖，背压/无 rrSelOH 时固定优先级退化；仅经 ncReqArb/PipelineRegModule 影响顶层 uncache 请求。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_uncache_capacity16、test_s_uncache_late_order、test_s_uncache_req_resp（PASS）中 uncache_req_ready 基本保持 1，未制造多路持续/间歇 valid 与 ready 抖动序列，也未建立轮转公平模型。缺少证据：仲裁公平性/轮转服务顺序合同（FC-UNCACHE inferred）及多 entry 持续有效下的 starvation 上界。下一实验：制造 3 条以上 NC entry 同时或交替 ready，令 top ready 周期性 0/1，记录每次握手选中的 entry/id 与独立轮转/公平模型比较，检查是否有 entry 长期饥饿或顺序偏离。
- id: S-DN-10-1
  source: LoadQueue/DelayN_10.sv
  line: 56
  hypothesis: 3 级移位延迟寄存器 REG/REG_1/REG_2 无复位、无有效位；复位释放后前 3 拍 io_out 反映随机初值或复位前旧值，若该延迟控制位参与门控/仲裁，可能在复位窗口内生成假 valid 或错误抑制。
  status: unconfirmed
  evidence: 静态审阅 DelayN_10.sv:52-80，3 级移位寄存器 REG/REG_1/REG_2 无复位、无 valid；实际实例为 LoadQueueRAW.sv:18934/18962 的 rollbackLqWb_0/1_valid_delay，输出进入 allRedirect_0/1_valid 的与项（1857-1871、2278-2292）。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_raw_*（PASS）从复位后干净状态开始并驱动无冲突/冲突 store，未填满 3 级 1 后再复位或检查首拍陈旧输出。缺少证据：OBS-RESET-STATE 的复位初态/生效沿及无复位寄存器是否允许被仿真初始化掩盖。下一实验：复位前连续置 storeIn valid&~tlbMiss 3 拍填满延迟线，断言 reset 后在保持输入空闲的前 3 拍观测 io_nuke_rollback_0/1_valid 与 io_mdpTrain_valid 是否出现幽灵脉冲；若环境仍按复位合同清零，记录清空现象不构成正确性依据。
- id: S-DN-8-1
  source: LoadQueue/DelayN_8.sv
  line: 53
  hypothesis: 单拍延迟 REG 无复位、无有效位；复位释放后第 1 拍输出为未初始化/旧值，若消费者未同步屏蔽该拍，可能将陈旧控制位当作当前拍输入。
  status: unconfirmed
  evidence: 静态审阅 DelayN_8.sv:52-73，单拍延迟寄存器无复位、无 valid；实例为 LqMaskModule.sv:1015 等与 LqPAddrModule_1.sv:1017 等的 sx_bankWriteEn_delay，输出与无复位写地址/数据一起作为 RAW 掩码/地址表写使能。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_raw_*（PASS）未在复位释放首拍专门检查该写使能或未分配条目的伪写，且无复位合同。缺少证据：OBS-RESET-STATE 与写流水首拍初态合同。下一实验：复位释放后保持 RAW query/store 全 0，观察首拍 LqMaskModule/LqPAddrModule_1 写使能与 entry data 是否被伪写，再发合法 query 核对独立掩码/地址模型；同时检查任何 rollback/mdpTrain 误报。
- id: S-TOP-CAUSE0
  source: LoadQueue/LoadQueue.sv
  line: 2003
  hypothesis: 顶层将 io_ldu_ldin_k_valid & rep_info_cause_0 作为 Uncache req_k_valid（2003/2036/2069），而设计文档责任表将过滤条件描述为 rep_info.mmioOrNc；若合法
    cacheable load 会产生 cause_0=1（如 TLB miss/其他 replay cause）而 mmioOrNc=0，则 cacheable load 会误入 Uncache 缓冲并产生外部 uncache 请求，或真实
    mmioOrNc load 因 cause_0=0 漏入。
  status: unconfirmed
  evidence: 静态对照 LoadQueue/LoadQueue.sv:2002-2003、2035-2036、2068-2069 与 design/LoadQueue.md 第2节责任表（mmioOrNc），当前 RTL 用 valid & rep_info_cause_0 作为 Uncache req_valid；顶层未导出 mmioOrNc。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_top_shared_ldin（PASS）验证 cause_0=1/mmio=1 进入 Uncache、cause_0=0/nc=1 不进入 Uncache 且进入 Replay，未覆盖 cause_0=1 且 mmioOrNc=0（或反向）组合。缺少证据：LDU/LsqWrapper 对 cause_0 与 mmioOrNc 的编码/合法组合合同（FC-TOP-GLUE inferred、FC-PROTOCOL-DOMAIN open）。下一实验：取得 producer 合同后构造四种 cause_0×mmioOrNc 组合，观察 uncache_req 与 Replay 输出是否仅按合同路由；若 cause_0=1&mmioOrNc=0 被合同判为 cacheable，则期望无 uncache_req 并对照 RTL 行为。
- id: S-RAR-FULL
  source: LoadQueue/LoadQueueRAR.sv
  line: 11918
  hypothesis: RAR 的 io_lqFull 定义为 (96 - popcount(allocated)) < 6（空闲记录少于6），不是无空位时才满；在仅分配 91 个 RAR 记录（仍余5个空闲槽）时即报告满，若上游客量账本按
    96 满判断或 Replay 因 rarFull 阻止 replay 分配，会在实际有空间时提前阻塞/丢吞吐。
  status: unconfirmed
  evidence: 静态审阅 LoadQueueRAR.sv:11918-12059、11800+ 与 LoadQueue.sv:1032-1033、1876；RAR 的 io_lqFull=(96-popcount(allocated))<6，且连接 Replay 的 io_rarFull，顶层不导出 lqFull。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_rar_wrap96（PASS）顺序填满 96 项、释放并回绕分配 97，但未在 90/91 边界同时发起 Replay 分配，也未观察 io_rarFull 对 Replay 的阻塞/吞吐行为。缺少证据：full 语义是否预留 6 项窗口、是否要求 Replay 早停及独立容量/反压合同（FC-RAR/FC-REPLAY inferred、OBS-CAPACITY-READY）。下一实验：分别填到 90、91、96 项并在同拍/后续拍发起 Replay alloc/输出，记录 Replay 是否被 rarFull 阻止、分配是否被接受并与独立容量合同比较；确认 full 阈值是否属实现预留。
- id: S-RAR-REL
  source: LoadQueue/LoadQueueRAR.sv
  line: 2230
  hypothesis: release 匹配仅比较高 paddr[47:6]（64B cache line 粒度），不比较低6字节偏移；若两条活动 load 落在同一 cache line 的不同字节偏移且都记录了 RAR 风险，一笔 release
    会通过 releaseMmask 同时释放/清除多条记录，导致后续查询漏报 nuke；反之若应只在完全同地址释放需修订。
  status: unconfirmed
  evidence: 静态审阅 LoadQueueRAR.sv:2227-2238、2516-2521 与 LqPAddrModule 比较；release 匹配只比较 paddr[47:6]（cache line 粒度），高/低字节偏移不参与。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_rar_release_reclaim 与 test_s_rar_wrap96（PASS）使用不同 cache line 的 A/B/C 地址，验证了单记录释放/保留与回绕无陈旧命中；没有同 line 不同偏移的两条活动记录被一次 release 命中的场景。缺少证据：RAR release 粒度（line 还是精确地址/字节）与记录条件合同（FC-RAR inferred）。下一实验：分配同 paddr[47:6] 但不同低偏移/掩码的两条活动 RAR 记录，对其中一条触发一次 io_release_valid，查询两条记录并核对是否应同时释放（按合同期望）；同时验证同 line 未 release 记录不被误清。
- id: S-RAW-1
  source: LoadQueue/LoadQueueRAW.sv
  line: 18934
  hypothesis: rollbackLqWb_0/1_valid_delay 使用无复位、无有效位的 DelayN_10（3 级移位）产生，其输出进入 allRedirect_0/1_valid 的与项(1871/2292)；复位释放后的前3拍该延迟位为未初始化/随机值，若同时
    detectedRollback 选择条件与 robIdx 比较成立（或随机初值使 history 匹配），可能在无真实 store 回写时产生 rollback/mdpTrain 脉冲，破坏复位后首拍边界。
  status: unconfirmed
  evidence: 静态审阅 LoadQueueRAW.sv:1857-1871、2278-2292、18934-18988、6291/6347：rollbackLqWb_0/1_valid_delay 由无复位无 valid 的 DelayN_10 产生，输出与 detectedRollback_lqSelect_selValidNext_last_REG 相与进入 allRedirect_valid；entryNeedCheck_r 等检测状态异步复位为 0。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_raw_conflict_rollback/nonconflict/unready/wrap56（PASS）在干净复位后驱动 store，未在复位前填满延迟线或断言释放首 3 拍无 store 时检查 rollback/mdpTrain；也未核对 Verilator 初始化宏对无复位位的实际初值。缺少证据：OBS-RESET-STATE 的复位合同与无复位寄存器初态证据（FC-RAW/FC-CLOCK-RESET inferred）。下一实验：复位前连续驱动 tlbMiss=0 的 storeIn valid 使延迟线为 1，复位后保持 storeIn/query 空闲观察前 3 拍 io_nuke_rollback_* 与 io_mdpTrain_valid 是否因陈旧延迟位结合已复位/未复位检测选择而产生伪脉冲并对照复位合同。
- id: S-REP-1
  source: LoadQueue/LoadQueueReplay.sv
  line: 23371
  hypothesis: LoadQueueReplayFreelist(BitMapFreeList_2) 无 canAllocate 输出，io_allocateCount 直接等于 io_alloc_0/1/2_valid 之和且不受
    io_lqFull/容量门控；当 36 项已全部分配（或窗口耗尽）而外部仍拉高 alloc valid，windowCount 会下溢回绕并向已占用槽返回陈旧 allocateSlot，导致 io_allocIndex 重复/覆盖在途
    replay 项。
  status: unconfirmed
  evidence: 静态审阅 LoadQueueReplay.sv:23367-23375、23640-23641、5850、23941 与 BitMapFreeList_2.sv:862-863；Freelist 无 canAllocate，io_allocateCount=alloc0+alloc1+alloc2 valid 计数且无 io_lqFull 门控，顶层未导出 lq_rep_full。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_replay_wrap36（PASS）恰在 12 拍内分配 36 项（3 路×12），断言 36 个唯一 index 覆盖 0..35，随后释放全部并复用 4 项；未在满员状态继续拉高 alloc valid，故不验证下溢回绕。缺少证据：合法 producer 分配上限/credit 账本与 top 容量处理合同（OBS-CAPACITY-READY、FC-PROTOCOL-DOMAIN open、FC-REPLAY inferred）。下一实验：在合同确认合法域后，先占用 35/36 项再发 3 路或连续额外 lrqAlloc，观察 allocIndex 重复/覆盖与 windowCount 回绕并用独立 36 槽账本核对；若上层保证不超额则记录生产者约束并保留容量缺口。
- id: S-UNC-1
  source: LoadQueue/LoadQueueUncache.sv
  line: 3869
  hypothesis: UncacheEntry_i 的 idResp 路由硬编码为 io_uncache_idResp_bits_mid == 7'h0..F（entry 0..15），若外部总线代理返回的 mid 不是 entry index（如
    MSHR id/高位拼接）或同一 mid 对应多个 in-flight 请求，则 idResp 被丢弃或串到错误 entry，导致响应状态机卡死/错误提交。
  status: unconfirmed
  evidence: 静态审阅 LoadQueueUncache.sv:3868-3874 等 16 个 entry 的 idResp 硬编码路由（io_uncache_idResp_bits_mid==7'h0..F）与 resp 按 slaveId 匹配；设计规格 2.2 的 OBS-UNCACHE-ID 明确 id 映射未证明。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_uncache_req_resp、test_s_uncache_bypass、test_s_uncache_capacity16、test_s_uncache_late_order（PASS）都由测试用 mid=req[bits_id]（即 entry id 0..15）回填 idResp，未使用非 entry-index mid 或同一 mid 对应多请求。缺少证据：外部总线协议对 req id(7b)/resp id(4b)/mid(7b)/sid(4b) 的分配与回填映射合同（FC-UNCACHE inferred）。下一实验：按合同构造 mid 非 entry index、sid 不同/重复的响应，观察是否被丢弃或串到错误 entry 并造成状态机挂起/错误提交；若合同保证 mid 即 entry id 则记录该前提并转为映射 gap。
- id: S-UNC-2
  source: LoadQueue/LoadQueueUncache.sv
  line: 2645
  hypothesis: s1RespValid/s2RespValid、s2_valid_REG、s2_req_* 等 Uncache 顶层流水寄存器和 bypass 响应寄存器在 always@(posedge clock) 中无复位分支（复位块仅清
    io_rollback_valid_last_REG），复位后若前几拍有 bypass s0Req 或残留 respMatch，s1/s2Resp_valid 与数据可能输出未初始化/旧响应，造成幽灵 bypass 响应。
  status: unconfirmed
  evidence: 静态审阅 LoadQueueUncache.sv:2248-3495、3508-3541、7060-7077：s1RespValid/s2RespValid、s2_valid_REG*、s2_req_* 及 bypass 响应寄存器所在 always@(posedge clock) 无复位分支，复位块仅清 rollback_last_REG。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_uncache_bypass/req_resp/capacity16/error（PASS）都在复位后先保持 bypass s0Req 为 0 再发合法请求；未在复位期间/前态存在 bypass 请求或响应匹配时断言复位释放首拍，故不能证明无幽灵 bypass 响应。缺少证据：OBS-RESET-STATE 的复位初态/生效沿与 bypass 输入合法域合同（FC-UNCACHE/FC-CLOCK-RESET inferred）。下一实验：先驱动 s1/s2 或 bypass s0Req 匹配使响应寄存器非零，施加 reset，释放后保持 s0Req/s1/s2 输入无效，观察 io_bypass_0_s1Resp_valid、s2Resp_valid/payload 首拍是否出现幽灵并对照复位合同。
- id: S-MASK-1
  source: LoadQueue/LqMaskModule.sv
  line: 1405
  hypothesis: 56 项 data_* 无复位且输出对全部 data_i 直接做 |(violationMdata & data_i) 组合匹配；若外部 mask（如 RAW 的 detectedRollback_entryNeedCheck_r_i）在条目尚未被写流水初始化/已释放后仍为1，未初始化或陈旧掩码会命中并触发伪
    violation/rollback；同拍两个写口命中同一 entry 时还按位 OR 合并数据，可能破坏掩码。
  status: unconfirmed
  evidence: 静态审阅 LqMaskModule.sv:640-931、997-1403、1405-1517：56 项 data_* 无复位，输出直接对 violationMdata 与 data_i 做组合 OR 匹配，三写口数据按位 OR 合并；RAW 侧以 detectedRollback_entryNeedCheck_r_* 与 allocated 门控使用（LoadQueueRAW.sv:7775-7790），该门控复位为 0。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_raw_nonconflict/unready/conflict_rollback（PASS）在复位后对已分配记录做公平对照，验证无冲突/未就绪不误报；未在复位释放首拍、未分配条目随机/陈旧 data_i 或同拍两/三写口命中同 entry 的条件下单独观察 violationMmask。缺少证据：OBS-RESET-STATE 及多写口/查询写流水对齐约束（FC-RAW inferred）。下一实验：复位后不写任何掩码直接以任意 violationMdata 观察所有 entryNeedCheck=0 时无 rollback；另在合法查询与 store 同拍/相邻拍序列中填满三写口与已释放条目，观察 violationMmask 是否被陈旧/合并数据污染并与独立掩码模型比较。
- id: S-PADDR-1
  source: LoadQueue/LqPAddrModule.sv
  line: 2079
  hypothesis: 96 项 data_* 无复位且 releaseMmask_2_k 仅按 io_releaseMdata_2 == data_k 全等比较；若 RAR 的 allocated/released 有效门控在分配后第一拍或释放路径存在未覆盖窗口，未初始化数据可能恰好匹配
    releaseMdata（全零/随机）而被当作命中，误释放或清空状态。
  status: unconfirmed
  evidence: 静态审阅 LqPAddrModule.sv:519-614、1194-1314、2079-2175 与 LoadQueueRAR.sv:7791、9813：96 项 16bit data_* 无复位，releaseMmask_2_k 仅按 io_releaseMdata_2==data_k 全等比较，RAR 侧用 allocated/released 门控。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_rar_release_reclaim/wrap96（PASS）验证了已分配记录的 release/保留及回绕不误命中，未测试复位后未分配条目 data_* 随机/零匹配 releaseMdata，也未单列分配写流水与 release 同拍到达的窗口。缺少证据：OBS-RESET-STATE 与 release/allocate 合法时序合同（FC-RAR inferred）。下一实验：复位释放后不分配记录，驱动 io_release_valid/paddr=任意匹配值观察 released/allocated 是否被伪置位及随后查询结果；再在分配后首拍立即释放（若合同允许）核对 releaseMmask 与写流水拍序。
- id: S-PADDR1-1
  source: LoadQueue/LqPAddrModule_1.sv
  line: 1407
  hypothesis: 56 项 24bit data_* 无复位且比较只按 line 高位[23:2]+低2位可选(checkLine)；对未初始化/未写的活动条目，若 violationMdata_0/1 的高22位与随机 data_i
    相等，或 checkLine=1 时任一随机 line 匹配，会置位 violationMmask 并可能误触发 RAW rollback；另外数据写入有 DelayNWithValid 流水延迟，若 entryNeedCheck_r
    先于数据写入有效则首拍比较陈旧值。
  status: unconfirmed
  evidence: 静态审阅 LqPAddrModule_1.sv:642-940、1407-1740 与 LoadQueueRAW.sv:7775-7790：56 项 24bit data_* 无复位，比较按高22位 line+低2位(checkLine)，RAW 侧以 detectedRollback_entryNeedCheck_r_* 门控；query 写数据经 DelayNWithValid 流水延迟而 entryNeedCheck_r 复位为 0。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_raw_conflict_rollback/nonconflict/wrap56（PASS）覆盖正常 query 后 store 冲突与非冲突，验证了活跃记录匹配；未覆盖复位后未写条目高22位随机/零匹配 store 地址、checkLine=1 或 entryNeedCheck_r 与写入首次有效同拍的窗口。缺少证据：OBS-RESET-STATE 及 RAW 地址写流水/entryNeedCheck 对齐合同（FC-RAW inferred）。下一实验：复位释放后在不建 RAW 记录时驱动匹配/零 store 地址观察无 rollback；再在 query 接收后连续拍改变 store 地址，定位 entryNeedCheck_r 首拍与 data_* 有效拍的关系并对照独立地址/字节模型。
- id: S-UE-ACK
  source: LoadQueue/UncacheEntry.sv
  line: 181
  hypothesis: slaveAck 只要求 req_valid & idResp_valid & mid==条目编号，不检查 uncacheState 是否为等待 idResp(2) 且不检查 slaveAccept 是否已置位；因此重复/迟到/提前的
    idResp 在 req_valid 仍为1的任意状态都可再次置 slaveAccept 并覆盖 slaveId[3:0]，若 slaveId 被改成不同值，后续 resp_valid 的 id 匹配会指向错误或丢失。16 个条目仅在
    mid 常数(7'h0..F)上不同，逻辑同构。
  status: unconfirmed
  evidence: 静态审阅 UncacheEntry.sv:180-181、252-255、327-330 与 UncacheEntry_1.sv:182-183、277-282：slaveAck 仅检查 req_valid & idResp_valid & mid==条目编号，不检查 uncacheState==等待 idResp(2) 或 slaveAccept 是否已置位，重复/迟到/提前 idResp 可重设 slaveAccept 并覆盖 slaveId[3:0]。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_uncache_req_resp/bypass/error/capacity16/late_order（PASS）均每请求只发一次合法 idResp，在请求握手后状态等待期间发送，未覆盖重复/提前/迟到 idResp 或不同 sid。缺少证据：总线 idResp 合法次数/时序及 sid 关联合同（OBS-UNCACHE-ID，FC-UNCACHE inferred）。下一实验：按协议合同在请求握手前/同拍/后发 idResp，以及同一请求发两次 idResp（sid 相同或不同），观察 slaveAccept/slaveId/uncacheState 与最终 resp 匹配；若这些响应在合同中被禁用则登记为消费者域约束。
- id: S-UE-FLUSH
  source: LoadQueue/UncacheEntry.sv
  line: 216
  hypothesis: state4 的 io_ncOut_valid_0/io_mmioOut_valid_0 未被当前拍 needFlush/needFlushReg 屏蔽，state3 的 io_ncWakeup_valid_0/io_mmioWakeup_valid_0
    只屏蔽 needFlushReg 而不屏蔽当前拍 needFlush；当 redirect 与 state3 wakeup 或 state4 writeback 同拍发生时，条目会在 flush 拍仍对外给出 wakeup 或响应 valid，可能产生已取消事务的伪完成/异常输出（io_exception_valid_REG<=writeback）。
  status: unconfirmed
  evidence: 静态审阅 UncacheEntry.sv:207-219、271-287、331-352：state4 的 io_ncOut_valid_0/io_mmioOut_valid_0 未被当前拍 needFlush/needFlushReg 屏蔽，state3 的 nc/mmioWakeup_valid_0 只屏蔽 needFlushReg 不屏蔽当前拍 needFlush；writeback 还会置 io_exception_valid_REG。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_uncache_*（PASS）均未在 state3 wakeup 或 state4 writeback 同拍施加 io_redirect（FC-REDIR open，S-REDIR-* deferred），因此未区分是否应同拍抑制。缺少证据：独立 redirect/flush 合同（生效沿、当前拍输出屏蔽、在途终态；FC-REDIR open、FC-UNCACHE inferred）。下一实验：合同确认后分别在条目 state3（wakeup 条件成立）与 state4（writeback 条件成立）同拍施加 redirect，观察 io_mmioWakeup/ncWakeup、io_mmioOut/ncOut、exceptionInfo 是否应被抑制以及随后新事务能否恢复并对照合同而非以清空现象判定。
- id: S-UE-RESP
  source: LoadQueue/UncacheEntry.sv
  line: 212
  hypothesis: 条目在 state2 等待响应，但只响应 io_uncache_resp_valid（顶层以 slaveId_valid=slaveAccept 与 resp_bits_id 相等门控）；若总线代理将 resp 与
    idResp 同拍或先于 idResp 返回，则该拍顶层匹配门控为0，条目仍停留在 state2，之后即使收到 idResp 也不会重新接受已过去的 resp，造成条目永久等待（req_valid 不释放）。
  status: unconfirmed
  evidence: 静态审阅 UncacheEntry.sv:178-181、211-212、254-286 与 LoadQueueUncache.sv:3868-3874、4055：state2 只响应 io_uncache_resp_valid，顶层以 slaveId_valid(=slaveAccept) 与 resp_bits_id 相等门控；若 resp 与 idResp 同拍或先于 idResp，顶层匹配为 0，条目停在 state2 且后续 idResp 不会重收已过去的 resp。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_uncache_late_order（PASS）验证了合法顺序下乱序/迟到响应按 id 归属，但每个 index 仍是先 idResp 后下一拍 resp，未覆盖同拍或逆序。缺少证据：外部总线对 idResp/resp 顺序与同拍返回的合法合同（OBS-UNCACHE-ID、FC-UNCACHE inferred）。下一实验：在合同允许的时序下同拍给 idResp+resp 以及先给 resp 后 idResp，观察状态机是否仍能提交或永久等待；若合同禁止逆序则记录协议前提并保留观察缺口。
- id: S-UE-WAKE
  source: LoadQueue/UncacheEntry.sv
  line: 278
  hypothesis: state3→4 仅由 io_mmioWakeup_valid_0 | io_ncWakeup_valid_0 推进，而这两个有效分别要求 req_mmio=1 或 req_nc=1；若入队请求的 mmio 与 nc
    均为0（例如顶层用 rep_info_cause_0 过滤而非 mmioOrNc，cause_0=1 但 mmioOrNc=0 的 load），请求发出并收到响应后条目会永远停在 state3，req_valid/allocated 不释放，占用
    16 项直到 reset。
  status: unconfirmed
  evidence: 静态审阅 UncacheEntry.sv:211-219、254-282、UncacheEntry_1.sv:277-282 与 LoadQueue.sv:2003/2036/2069：state3→4 仅由 mmioWakeup_valid_0|ncWakeup_valid_0 推进，两者分别要求 req_mmio=1 或 req_nc=1；若请求 nc=0 且 mmio=0，发出请求并收到响应后条目将停在 state3，req_valid/allocated 不释放直到 reset。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_uncache_*（PASS）所有合法 uncache_ldin 都设 nc=1 或 mmio=1，未覆盖 cause_0=1 且 nc=0/mmio=0。缺少证据：cause_0 与 mmioOrNc 的编码/合法组合合同（FC-UNCACHE/FC-TOP-GLUE inferred、FC-PROTOCOL-DOMAIN open）。下一实验：先由上游合同确认 nc=0&mmio=0 是否可能伴随 cause_0=1 进入 Uncache；若合法则驱动该组合并完成 idResp/resp，观察条目是否卡在 state3、req_valid/allocated 是否泄漏及后续 16 项容量影响。
- id: S-UE-BOTH
  source: LoadQueue/UncacheEntry.sv
  line: 441
  hypothesis: 'io_mmioSelect = (|uncacheState) & req_mmio 未排除 req_nc=1；若请求同时 nc=1 与 mmio=1，mmioSelect 让顶层走 MMIO 请求路径（并经 pipelineReg
    输出），但 writeback 选择 req_nc?io_ncOut_ready&valid : mmioOut... 走 ncOut，同时 io_ncWakeup_valid_0 与 io_mmioWakeup_valid_0 均可能有效；请求路由与写回/唤醒通道不一致可能造成响应丢失、错误输出或状态机卡住。'
  status: unconfirmed
  evidence: 静态审阅 UncacheEntry.sv:178-181、211-217、275-282、441：io_mmioSelect=(|uncacheState)&req_mmio 未排除 req_nc=1；writeback 选择用 req_nc?io_ncOut_ready&valid 否则 mmioOut...，而 mmioSelect 优先走 MMIO 请求路径，且两路 wakeup 都可能有效；nc 与 mmio 同时为 1 时请求路由与写回/唤醒通道可能不一致。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_uncache_req_resp/error/capacity16 等（PASS）均使用 nc=1,mmio=0 或 nc=0,mmio=1 互斥组合，未覆盖两者同时为 1。缺少证据：合法请求对 nc/mmio 的互斥或优先级/双属性合同（FC-UNCACHE inferred，关联 OBS-UNCACHE-ID/FC-TOP-GLUE）。下一实验：合同确认是否合法后驱动 nc=1&mmio=1 的请求，观察 io_uncache_req 路由/nc/memBackTypeMM、mmioWakeup/ncWakeup 以及 bypass/exceptionInfo 提交是否丢失、串单或卡死；若合同判非法则将其归为生产者域并保留 gap。
- id: S-VLQ-DEQ
  source: LoadQueue/VirtualLoadQueue.sv
  line: 14814
  hypothesis: deqPtr 在 lastCommitCount_next_r 非零的每一拍都按 deqPtr_r_value+lastCommitCount_next_r 前进（1007-1014、11662、14812-14814），而
    lastCommitCount_next_r 只是 commitCount 的寄存快照且仅在两者不相等时更新（14810-14811）；当一批连续提交项在 deqPtr 前进后被耗尽，commitCount 需下一拍才变 0，但该拍 lastCommitCount_next_r
    仍为旧值，导致 deqPtr 被再加一次同一批数量并越界跳过后续项，同时 io_lqDeq_valid_REG 连续多拍为高且 io_lqDeq_bits 保持旧值（22147、14815-14816）。
  status: unconfirmed
  evidence: 静态审阅 VirtualLoadQueue.sv:964-1014、11612-11662、14806-14816、22147；疑点在于 deqPtr 每拍用 lastCommitCount_next_r 推进而该值仅在 commitCount 变化后更新，可能把同一批提交重复加并跳过后续项。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_vlq_contig（PASS）同拍 commit lqIdx=0,1,3（批量 2 个连续前缀）后观察单拍 lqDeq bits=2、lqDeqPtr=2 且随后 8 拍无额外推进，补 commit lqIdx=2 后单拍 bits=2、ptr=4 且 8 拍无额外推进；test_s_vlq_multi8（PASS）以每拍 3 路 commit 验证 bits=8/ptr=8/ptr_consistent=1/zero_bits=0，test_s_vlq_wrap120（PASS）验证 126 个连续完成与回绕 ptr 一致，未观察到双加或跳过；但 FC-VLQ-ALLOC 为 inferred、缺独立合同，且未覆盖同拍 8 路全 commit 或 redirect 后边界。下一实验：合同确认后构造 8 路同拍 commit 连续 lqIdx 跨越 119→0 及同拍/相邻拍 redirect 的组合，逐拍比较 lqDeq/ptr 与独立账本，仍保持 unconfirmed。
- id: S-VLQ-RST
  source: LoadQueue/VirtualLoadQueue.sv
  line: 15544
  hypothesis: lastCycleRedirect_valid、lastLastCycleRedirect_valid、io_lqDeq_valid_REG、io_lqRedirect_valid_REG、io_lqRedirect_bits_r_flag/value、io_lqRecoverStall_REG
    以及 committed_0..119/robIdx_* 元数据均位于无复位的 always@(posedge clock) 15544-22156 中，异步复位块 13592-14818 只复位 allocated/enqPtrExt/cancelCount/lastCommit/deqPtr/lqDeq_bits。若复位释放时这些寄存器保留非零/随机初值，首拍会输出伪
    io_lqRedirect_valid、伪 io_lqDeq_valid、错误 lqRedirect 指针或 io_lqRecoverStall 阻塞，且 lastLastCycleRedirect_valid=1 会在 reset 后立即经
    lastLastCycleRedirect_valid 分支改写 enqPtrExt（964-999、14444-14445、22145-22155）。
  status: unconfirmed
  evidence: 静态审阅 VirtualLoadQueue.sv:13592-14842 的异步复位块与 15544-22156 无复位 always@(posedge clock)：lastCycleRedirect_valid、lastLastCycleRedirect_valid、io_lqDeq_valid_REG、io_lqRedirect_valid_REG、io_lqRedirect_bits_r_*、io_lqRecoverStall_REG、committed_0..119/robIdx_* 等无复位；复位释放首拍可能保留非零/随机元数据，lastLastCycleRedirect_valid=1 可经 964-999/14444-14445/22145-22155 影响 enqPtrExt。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_cr_reset_idle/test_s_cr_reset_inflight（PASS）检查了复位释放后 lqDeq=0、lqDeqPtr=0 及新事务完成/旧完成抑制，但未观察首拍 lqRedirect_valid/lqRecoverStall、enqPtrExt 或 committed 元数据残留，且依赖仿真初始化可能掩盖随机值。缺少证据：OBS-RESET-STATE 的复位合同/初态与无复位寄存器合法初值（FC-REDIR open、FC-CLOCK-RESET inferred）。下一实验：复位前制造 non-zero redirect/history 与 committed 状态，断言 reset 后释放，在首 3 拍采样 io_lqRedirect_valid/bits、io_lqDeq_valid、io_lqRecoverStall 及后续新 enq/commit 的 ptr 轨迹，对照复位合同并检查是否出现幽灵 redirect/阻塞。
- id: S-VLQ-CMT
  source: LoadQueue/VirtualLoadQueue.sv
  line: 21545
  hypothesis: committed_i 的写回仅按 io_ldin_k_valid & updateAddrValid & ~need_rep & lqIdx==i 置位，并由 ~entryCanEnq_i & committed_i
    保持（15178、21545-22144），不检查该 lqIdx 的 allocated_i、是否被 needCancel 取消或写回属于哪一代 load；若被 flush 旧 load 的延迟 writeback 在其槽位释放/重分配时到达，会置位新条目的
    committed_i；尤其同拍 entryCanEnq_i=1 与旧 ldin 匹配同时发生时，ldin 分支的 OR 优先于清零项，使刚入队的新 load 立即被视为已提交，从而被 commitCount/deqPtr 提前出队。
  status: unconfirmed
  evidence: 静态审阅 VirtualLoadQueue.sv:15178、21545-22144：committed_i 仅按 io_ldin_k_valid & updateAddrValid & ~need_rep & lqIdx==i 置位并由 ~entryCanEnq_i&committed_i 保持，不检查 allocated_i/needCancel/写回来世代；同拍 entryCanEnq 与旧 ldin 匹配还可能置位新条目 committed。当前全量 run results/20261226T113518Z-27c75d56 的 test_s_vlq_single/multi8/contig/wrap120（PASS）均使用与当前条目匹配的新鲜 ldin，没有 cancel/redirect（FC-REDIR open）或释放后同 lqIdx 迟到的旧 ldin 写回，也未构造 entryCanEnq 同拍旧 ldin。缺少证据：redirect/cancel 在途取消合同与 ldin 写回合法时序/世代标识合同（FC-REDIR open、FC-VLQ-ALLOC inferred）。下一实验：合同确认后在 lqIdx=i 的旧 load 被 redirect 取消或释放、新 load 重新占用同 lqIdx 时注入旧世代延迟 ldin（尤其与新 entryCanEnq 同拍），观察 committed_i、lqDeq/bits、lqDeqPtr 是否提前/错误推进并与独立代际账本比较。
- id: S-VLQ-REDIR
  source: LoadQueue/VirtualLoadQueue.sv
  line: 14444
  hypothesis: redirect 回卷在 redirect 后第 2 拍（lastLastCycleRedirect_valid）才应用：needCancel 于 T 拍产生并在 T+1 存入 lastNeedCancel_r，enqCancel
    在 T+1 存入 lastEnqCancel_next_r，redirectCancelCount 仅在 lastCycleRedirect_valid 时于 T+1 更新（14808-14809），T+2 用当前 enqPtrExt
    + (0x78 - redirectCancelCount) 计算新 frontier（964-999,14444-14445）。若 2-3 拍窗口内发生背靠背 redirect，或 enqPtrExt 在该窗口内被合法入队/其他回卷修改，lastNeedCancel/lastEnqCancel/redirectCancelCount
    会互相覆盖，回卷从未在 redirect 拍快照的 enqPtrExt 上重复扣减，造成 enqPtrExt/io_lqRedirect_bits 与实际分配/取消不一致。
  status: unconfirmed
  evidence: 静态审阅 VirtualLoadQueue.sv:964-999、9863-9871、11172-11176、14444-14445、14806-14814、22145-22153：redirect 回卷使用 lastLastCycleRedirect_valid 与寄存的 needCancel/enqCancel/redirectCancelCount，疑点在两拍窗口内背靠背 redirect 或 redirect 同拍 enq/其他回卷覆盖快照、重复/漏扣 enqPtrExt。当前全量 run results/20261226T113518Z-27c75d56 的所有 active VLQ 场景 test_s_vlq_*（PASS）记录 redirects==0，test_s_cr_reset_* 只施加 reset 而非 io_redirect，故当前 run 未触发 redirect 路径；FC-REDIR 为 open 且 S-REDIR-* 均 deferred。缺少证据：redirect 生效沿、恢复拍数、背靠背与 enq 同拍优先级合同（FC-REDIR open）。下一实验：取得独立 redirect 合同后在途条目时驱动单次 redirect、连续两拍 redirect、redirect 与 enq 同拍及两拍恢复窗口，采样 io_lqRedirect_valid/bits、io_lqRecoverStall、lqDeqPtr 及后续新身份完成并对照独立取消/指针账本。
sources:
- path: LoadQueue/AgeDetector_36.sv
  review: 逐行审阅 12 项年龄矩阵（age_0_0..age_11_11，78 个 1bit 寄存器，异步高有效复位清零；行 i<j 记录 i 比 j 老的方向，对角线用作槽有效位）。控制：io_enq_0..2 为 3 路同拍入队，io_deq
    为 12bit 释放位，io_ready 选出最老 ready 项输出 io_out。位宽/时序：thisValid_i 与 _GEN_i 在组合路径由 enq 与 ~deq 生成；对角线在单路 enq 时置 1、deq 时清 0，多路
    enq 命中同一槽时被 ~(重复项) 清零（第 242-243 行等）；非对角线只在行对应槽入队或列对应槽 deq 时更新。可证伪疑点见 S-AGE-1/S-AGE-2。对照 design/LoadQueue.md 的 FC-REPLAY/FC-VLQ-ALLOC（inferred）。
- path: LoadQueue/Arbiter16_LqPtr.sv
  review: 16 路固定优先级仲裁器（纯组合）：io_in_0 最高优先，io_in_k_ready = ~(更高路 valid)（第 85-99 行），io_out_valid 为 16 路 valid 或（第 100 行），io_out_bits_flag/value
    按 0→15 优先 mux（第 101-164 行）。位宽：每路 bits_flag 1 + bits_value 7，输出同宽。状态/时钟：无寄存器、无复位。注意没有 io_in_0_ready 输出，且固定优先级可能使低优先级长期饥饿；见
    S-ARB-1（需核对上层使用与公平性要求）。
- path: LoadQueue/BitMapFreeList.sv
  review: 96 槽位图空闲表（io_freeBitmap[95:0]、allocateSlot 7bit×3、canAllocate×3）。状态：allocateWindow_0..5（各 7bit，初始 0..5）、head/tail
    指针（3bit，模 6，经 -6 归一化）、windowCount（3bit，初值 6）、reservedMask（96bit，初值 96'h3F 冻结 0..5）。控制：refillSlotOH 取 ~reservedMask 中最低
    3 个 free 位并分别编码为新窗口项，refillReq_0/1/2 依据总数与 windowCount 限流（第 1786-1790 行），分配从窗口 head 起按 allocateCount 取 0..2 项（第 75-95
    行），canAllocate 由 windowCount 导出（第 2649-2651 行）。时序：异步复位；分配清 reservedMask 对应位、refill 置位（第 2243-2601 行），窗口项按 refillReq/新
    tail 指针写入；windowCount 于第 2599-2600 行加减且未防下溢。疑点见 S-FL-1。对照 design/LoadQueue.md FC-RAR（96 项，inferred）。
- path: LoadQueue/BitMapFreeList_1.sv
  review: 56 槽位图空闲表（io_freeBitmap[55:0]、allocateSlot 6bit×3、canAllocate×3），结构与 BitMapFreeList/3 相同：6 项 allocateWindow（6bit，初值
    0..5）、head/tail 3bit 模 6 指针、windowCount 初值 6、reservedMask 初值 56'h3F。refill 取 ~reservedMask 最低 3 位并编码（第 994-1094 行折叠网络），分配读窗口
    head/head+1/head+2（第 84-95 行），复位异步（第 1298-1309 行），窗口与 reservedMask 更新（第 1298-1358 行），windowCount 加减在 1356 行。位宽折叠校验：slot
    0..55 的 6bit 编码包含 32..55 高位（第 1065-1089 行）。疑点同 S-FL-1（下溢/未检查 allocateCount）。对照 FC-RAW（56 项，inferred）。
- path: LoadQueue/BitMapFreeList_2.sv
  review: 36 槽位图空闲表（io_freeBitmap[35:0]、allocateSlot 6bit×3），无 canAllocate 输出。状态：6 项 6bit allocateWindow（初值 0..5）、head/tail
    3bit 模 6、windowCount 3bit 初值 6、reservedMask 36bit 初值 36'h3F；异步复位（第 804-815 行）。refill 选择/编码（第 623-796 行），分配读窗口（第 81-92
    行），reservedMask 分配清零/refill 置位（第 864-981 行），windowCount 更新（第 862-863 行）无下溢保护且本模块没有 canAllocate 供调用者判断容量，疑点见 S-FL-2。对照
    FC-REPLAY（36 项，inferred）。
- path: LoadQueue/BitMapFreeList_3.sv
  review: 16 槽位图空闲表（io_freeBitmap[15:0]、allocateSlot 4bit×3、canAllocate×3），与 96/56 同构：allocateWindow_0..5 4bit 初值 0..5、head/tail
    3bit 模 6、windowCount 3bit=6、reservedMask 16'h3F，异步复位（第 402-413 行）。refill 选择（第 97-289 行）、编码（第 299-397 行）、分配读窗口（第 84-95
    行），canAllocate = |windowCount/|windowCount[2:1]/windowCount>2（第 566-568 行）。windowCount 更新（第 460-461 行）无下溢保护，疑点 S-FL-3b。对照
    FC-UNCACHE（16 项，inferred）。
- path: LoadQueue/DelayNWithValid.sv
  review: 1bit 数据 3 拍延迟线：valid_REG/valid_REG_1 两级有效移位（异步复位清零，第 59-67 行），data→data_1→res_bits 级联（第 69-75 行，仅在对应有效拍更新，无复位），io_out_bits
    直接输出 res_bits 且模块不导出有效位。时序：io_in_valid 后第 3 个上升沿 res_bits 更新。位宽 1bit。疑点 S-DLY-1：复位后 res_bits/data 未复位且无输出 valid，需核对实例上层是否用有效/延迟对齐保证不消费陈旧位。对照
    FC-CLOCK-RESET/FC-TOP-GLUE（inferred）。
- path: LoadQueue/DelayNWithValid_113.sv
  review: 16bit 单拍数据保持寄存器：仅在 io_in_valid 时 res_bits <= io_in_bits（第 53-57 行），无复位、无输出有效位，io_out_bits 恒等于 res_bits。位宽 16bit，时钟上升沿更新。疑点
    S-DLY-113-1：复位后或 valid 未到前输出为未初始化/陈旧值，需核对上层是否在对应有效拍外忽略该输出。对照 FC-CLOCK-RESET/FC-TOP-GLUE（inferred）。
- path: LoadQueue/DelayNWithValid_14.sv
  review: 纯组合直连模块：assign io_out_bits = io_in_bits（第 7 行），12bit 宽，无时钟/复位/状态。审阅未发现控制或位宽裁剪疑点；实例化位置需确认其零延迟符合上层拍序。对照 FC-TOP-GLUE（inferred）。
- path: LoadQueue/DelayNWithValid_158.sv
  review: 6bit value + 1bit flag 的 3 拍延迟线：valid_REG/valid_REG_1 异步复位清 0（第 64-72 行），data→data_1→res_bits 三级在有效条件下锁存（第 74-86
    行，无复位），输出 io_out_bits_flag/value 直接来自 res_bits 且模块无输出有效位。时序：第 3 个上升沿更新输出。位宽 7bit。疑点 S-DLY-158-1 同 DelayNWithValid，复位后及长时间
    invalid 时输出保持陈旧值，需确认上层按固定延迟/有效条件消费。对照 FC-CLOCK-RESET/FC-TOP-GLUE（inferred）。
- path: LoadQueue/DelayNWithValid_159.sv
  review: 5bit 数据 3 拍延迟线（与 DelayNWithValid.sv 同构）：valid_REG/valid_REG_1 两级有效移位异步复位清 0（第 59-67 行），data/data_1/res_bits 三级 5bit
    数据寄存器仅在各拍有效时锁存（第 69-75 行，无复位），io_out_bits 直接输出 res_bits 且无输出 valid。时序：io_in_valid 后第 3 个上升沿输出更新。位宽 5bit。疑点同 S-DLY-1（陈旧输出/复位后未初始化），需核对上层消费者是否用延迟对齐的有效条件限定采样。对照
    FC-CLOCK-RESET/FC-TOP-GLUE（inferred）。
- path: LoadQueue/DelayNWithValid_17.sv
  review: 纯组合直连模块：assign io_out_bits = io_in_bits（第 7 行），16bit 宽，无时钟/复位/状态。审阅未发现控制或位宽疑点；需确认实例位置零延迟符合上层拍序。对照 FC-TOP-GLUE（inferred）。
- path: LoadQueue/DelayNWithValid_62.sv
  review: 7bit 单拍有效保持寄存器：仅在 io_in_valid 时 res_bits <= io_in_bits（第 53-57 行），无复位、无输出有效位，io_out_bits 恒为 res_bits。位宽 7bit。疑点同
    S-DLY-113-1 模式：复位后/首个有效前输出为随机或陈旧 7bit，需上层按有效拍限定使用。对照 FC-CLOCK-RESET/FC-TOP-GLUE（inferred）。
- path: LoadQueue/DelayNWithValid_65.sv
  review: 24bit 单拍有效保持寄存器：io_in_valid 时锁存 res_bits（第 53-57 行），无复位、无输出有效位，io_out_bits=res_bits。位宽 24bit（可能是地址/掩码片段，需在顶层核对）。疑点同
    S-DLY-113-1 模式。对照 FC-CLOCK-RESET/FC-TOP-GLUE（inferred）。
- path: LoadQueue/DelayN_10.sv
  review: 1bit 3 级移位延迟线：REG→REG_1→REG_2 每拍无条件移位（第 52-59 行），无复位、无有效位，io_out=REG_2。时序固定 3 拍延迟，首拍/复位后输出为未初始化或旧值。疑点 S-DN-10-1：若该延迟控制信号在复位后早期被直接用于门控或比较，可能产生毛刺/错误状态；需定位顶层实例与复位后窗口。对照
    FC-CLOCK-RESET/FC-TOP-GLUE（inferred）。
- path: LoadQueue/DelayN_159.sv
  review: 纯组合直连模块：assign io_out = io_in（第 7 行），1bit，无时钟/寄存器/复位。审阅未发现疑点；需确认其零延迟替代原延迟符合上层拍序。对照 FC-TOP-GLUE（inferred）。
- path: LoadQueue/DelayN_8.sv
  review: 1bit 单拍无条件延迟寄存器：always @(posedge clock) REG <= io_in（第 52-54 行），无复位、无有效位，io_out=REG。疑点 S-DN-8-1：复位后首拍输出为未初始化/陈旧值，若消费者未在复位后屏蔽首拍可能误用旧控制位；需定位顶层实例与复位释放窗口。对照
    FC-CLOCK-RESET/FC-TOP-GLUE（inferred）。
- path: LoadQueue/FastArbiter_2.sv
  review: 8 路输入、1 路输出的轮转仲裁器（输出端口含 ready/valid 握手，payload 含 robIdx 1+8+1、addr 48、vaddr 50、mask 8、id 7、nc、memBackTypeMM，每路同构）。状态：pendingMask[7:0]
    与 rrGrantMask[7:0]，异步复位清 0（第 228-232 行）；仅当 io_out_ready & |valids 时更新（第 233-244 行），实现上次授权后的轮转掩码。组合：rrSelOH 由 rrGrantMask&pendingMask
    前缀生成（第 162-196 行），chosenOH 优先取 rrSelOH 与当前 valids 交集，否则退化为固定优先级 0→7（第 197-226 行）；ready = chosenOH & out_ready（第 269-276
    行），valid=|valids（第 277 行），payload 用 chosenOH 门控 OR（第 278-335 行）。疑点 S-FA-1（背压期间新请求抢占导致输出 payload 变化）与 S-FA-2（pending/轮转边界），见候选。对照
    FC-UNCACHE 的请求仲裁（inferred）。
- path: LoadQueue/LoadQueue.scala
  review: 背景 Scala 源码（不在 filelist.f，非本次生成 RTL 构建输入；按设计规格第1节仅作背景线索，不作独立规格）。审阅：LoadQueue IO 声明 enq.canAccept/resp/sqCanAccept、ldin
    为 Decoupled(含 ready)、lqFull/lq_rep_full/lqEmpty/rarValidCount/debugTopDown/wakeupToLRQCancel/tlbReplayDelayCycleCtrl 等，与当前生成
    SV 顶层端口集合不一致；uncache.resp.ready 固定 true（第 285 行）；LqEnqIO 使用 needAlloc/req/resp 语义；rdataHelper 中 unsign 分支重复出现 W 键（第 85-87
    行，历史背景）。因此不以本文件推断当前 RTL 端口或动态行为；版本冲突和观察缺口已记录于 design/LoadQueue.md 2.2/第1节。未对其建立候选。
- path: LoadQueue/LSQWrapper.scala
  review: 背景 Scala 包装层源码（不在 filelist.f，非本次生成 RTL 构建输入；仅作上层承接线索）：包含 LsqWrapper（组合 LoadQueue+StoreQueue）、uncache 请求三态仲裁 pendingstate（第
    280-306 行）、resp/idResp 按 is2lq 路由与断言（第 326-345 行）、LsqEnqCtrl（指针/入队/重定向状态机、lqDeq/sqDeq 延迟、canAccept 门控，第 356-529 行）。其端口与当前生成
    SV 存在冲突（如 enq needAlloc/resp、lqFull 等未在 SV 顶层导出），不能作为当前 DUT 的规格 oracle。审阅提示当前顶层缺失的容量/反压观察可能来自该包装层语义，承接范围见 design/LoadQueue.md
    的 OBS-CAPACITY-READY；未据此制造动态候选。
- path: LoadQueue/LoadQueue.sv
  review: 顶层组合块（2222 行，生成 RTL）：端口声明 46-945，内部五子块例化 LoadQueueRAR(1164)、LoadQueueRAW(1222)、LoadQueueReplay(1343)、VirtualLoadQueue(1905)、LoadQueueUncache(1990)。控制/时序：仅
    1034-1090 的 27 路 perf 两级寄存器（每拍无条件更新，无复位，初值仅 initial 随机化），无其他顶层状态逻辑；full_mask={RAR,RAW,Replay}.lqFull 仅用于 perf 17..24 和组合统计，不作为外部输出或功能比较。端口/位宽：io_nuke_rollback_0/1、io_nack_rollback_0
    分别由 RAW/Uncache rollback_valid 直连(2189-2191)；io_lqDeqPtr_flag/value 由 VLQ ldWbPtr 直连(2192-2193)；io_perf_0..16 为 6bit 两级打拍，17..26
    为 1bit 零扩展 6bit(2194-2220)。共享 ldin 输入到 Uncache 时以 io_ldu_ldin_k_valid & io_ldu_ldin_k_bits_rep_info_cause_0 过滤(2003/2036/2069)；Uncache
    的 idResp/resp/req/exception 等直接端口贯穿(2107-2187)。现状核对：当前顶层未导出设计规格 2.2 所述的 lqFull/lq_rep_full/lqEmpty/rarValidCount/ready/canAccept
    等端口，观察缺口保持。疑点 S-TOP-CAUSE0（cause_0 与设计文档 mmioOrNc 描述不一致）。
- path: LoadQueue/LoadQueueRAR.sv
  review: RAR 96 项记录模块（12063 行）。端口 46-103：3 路 query（robIdx/lqIdx/paddr/dataValid/nc/revokeLastCycle/revokeLastLastCycle），release(paddr+valid)、ldWbPtr(flag+7bit
    value)、redirect，输出 query ready/resp_valid/resp_bits_nuke、lqFull 和 2 路 perf。状态：allocated_0..95、released_0..95、release2Cycle_bits_r_paddr[47:0]+valid_REG、per-entry
    uop_*（robIdx 1+8+1、lqIdx 1+7）、ldLdViolationMask_0.. 等；异步复位块 4586-5752 清零 allocated/released 及控制状态，但 uop_* 等元数据在 always@(posedge
    clock) 5753 起写且无复位（由 allocated 门控）。控制：needEnqueue_k = query_valid & 环形 lqIdx>ldWbPtr & ~redirect 取消(1184-1219)；acceptedVec_k
    由 FreeList 的 canAllocate_k 门控(1220-1222, 1628等)，allocateSlot 映射到 96 项；查表 paddrModule(LqPAddrModule) 输出 releaseMmask 与
    releaseViolationMmask；release 匹配只比较 paddr[47:6]（行粒度，2227-2238、2516-2521），release2Cycle 延迟一拍抑制重复 release；响应 nuke 由 ldLdViolationMask_0_*
    OR 归约(1834+)。lqFull(11918-12059) = (96 - popcount(allocated)) < 6。疑点 S-RAR-FULL、S-RAR-REL。
- path: LoadQueue/LoadQueueRAW.sv
  review: RAW 56 项模块（19038 行）。端口 46-166：3 路 query(robIdx/paddr/sqIdx/dataValid/mask/isRVC/ftqPtr/ftqOffset/revoke 等)、2 路 storeIn(robIdx/ftq/isRVC/tlbMiss/paddr/mask/wlineflag)、2
    路 rollback 输出与 mdpTrain、stAddrReadySqPtr(flag+6bit)、lqFull、2 路 perf。状态：allocated_0..55、datavalid_0..55、uop_* 元数据（无复位，13949
    起 always@(posedge clock) 按 query2>query1>query0 优先级写）、大量 detectedRollback_lqSelect*/age matrix/rollback 寄存器和检测状态；异步复位块
    6177 起清 allocated/datavalid/检测控制等，元数据由 allocated 门控。控制：needEnqueue_k(1095-1133) 依据 SQ 就绪指针与 sqIdx 比较及 redirect 取消；acceptedVec
    由 FreeList_1 canAllocate 门控(1134-1136,1382)；写 paddrModule(LqPAddrModule_1, 96/56 项版本) 与 maskModule(LqMaskModule) 经寄存器流水产生
    violationMmask，与检测状态 AND 后生成 detectedRollback_lqViolationSelVec(7775-7790)，再经年龄矩阵选最老 rollback；rollback_0/1_valid=allRedirect_0/1_valid，其有效门控包含
    DelayN_10 延迟的 storeIn_valid&~tlbMiss(1857-1871,2278-2292,18934-19038)，mdpTrain 取最老 oldestOH(19015-19033)。数据流水 DelayNWithValid_158/159/1
    无复位且 DelayN_10 无复位，见 S-RAW-1。io_lqFull(19034)=~FreeList canAllocate_0。
- path: LoadQueue/LoadQueueReplay.sv
  review: Replay 36 项（3 bank×12）模块（23957 行）。端口 46-607：redirect、robHeadPtr/HeadIsLoad、3 路 alloc(valid+robIdx+lqIdx) 与 allocIndex_0..2(6bit)输出、creditUpdate(returned2/snapshot
    valid+6bit/borrowAllowed)、3 路 enq（大 payload）、3 路 replay Decoupled 输出、loadWakeup 2 路、hint/wakeup/credit、rarFull/rawFull/lqFull、mmioWakeup/ncWakeup、debugTopDown、replayAllocate/specialMode、13+
    perf。状态：allocated_0..35、pending_0..35、scheduled_0..35（复位 10482-13075 清 0）、specialCounter[11:0]、specialModeReg、io_specialMode_REG、lastRobHeadPtr、creditMessage_*、per-entry
    uop_*/cause_*/strict/blocking 等；uop 元数据在 14079 起 always@(posedge clock) 无复位、按 needEnqueue 写（元数据由 allocated 有效位门控）。控制：needEnqueue_k=acceptResult_k
    & enq_*_need_rep（2506-2511）；FreeList_2(23367-23375) 的 io_freeBitmap=~allocated[35:0]、io_allocateCount=alloc0+alloc1+alloc2
    valid 计数（23371），allocIndex_0 直接取 FreeList allocateSlot_0(23640)，io_lqFull_0 = &allocated 全满(5850)，io_replayAllocate=|allocated(23941)；3
    个 AgeDetector_36(23376/23464/23552) 分别处理 index mod3=0/1/2 的 12 项 enq(fire mask)与 deq(freeSelMask_next_r)；replayEligible_k=allocated&~pending&~scheduled&(~specialMode|oldestLoadMatch)(3313-3410)。特殊模式/credit
    由 specialCounter、_borrowAllowed_T(5856) 控制(13071-13073)。疑点 S-REP-1（allocCount 无容量门控）与 S-AGE-1/S-AGE-2（同拍同槽/重复 enq 对年龄矩阵的影响）。
- path: LoadQueue/LoadQueueUncache.sv
  review: Uncache 16 项缓冲模块（7649 行）。端口 47-241：redirect、rob pendingPtr/mmioBusy、3 路 req(uop exceptionVec 子集/ftq/robIdx/lqIdx/vaddr/fullva/paddr/gpaddr/mask/nc/mmio/memBackTypeMM/isHyper/isForVSnonLeafPTE/need_rep/cause_0)、mmioWakeup/ncWakeup
    输出、uncache req 输出(robIdx/cmd/addr/vaddr/data/mask/id7/nc/memBackTypeMM)、idResp(mid7+sid4)、resp(data/id4/error/nderr)、3
    路 bypass s0Req/s1Resp/s2Resp、rollback、exceptionInfo、2 路 perf。状态：16 个 UncacheEntry 子模块各自维护分配/状态；顶层有 s2_req_0..2 大 payload、s2_valid_REG*、s2RespValid/s1RespValid、bypass
    响应数据寄存器、释放/rollback 状态等。时序：always@(posedge clock) 2248-3495 更新 s2_req/s2_valid_REG/s1Resp*/s2Resp*/s1RespData/gpaddr 等（无复位）；always@(posedge
    clock or posedge reset) 3508-3541 仅复位 io_rollback_valid_last_REG；异常/rollback 输出由 oldestRedirect 与最后两拍 redirect 比较产生。控制：FreeList_3
    16 项 freelist io_freeBitmap=~entries_allocated，allocateCount=s2_enqValidVec_0+1+2(6342-6371)，enqValid 由 s2_enqueue & canAllocate
    门控(1345+)；ncReqArb=TwoLevelRRArbiter_1 汇总 16 个 entry 的非 mmio 请求(6372+)，mmio 请求走 pipelineReg；idResp 按 io_uncache_idResp_bits_mid
    == 7'h0..F 常量直接路由到 entry 0..15(3869等)；resp 按 entry slaveId_valid & slaveId_bits == resp_bits_id 匹配(3872-3874等)；entry 输出经优先级
    mux 汇总 exceptionInfo(7530+)。疑点 S-UNC-1（mid 固定映射）、S-UNC-2（无复位 bypass 响应流水）、S-FA-1（ncReqArb 背压稳定性）与 S-FL-3b（freelist windowCount）。
- path: LoadQueue/LqMaskModule.sv
  review: 56 项 16bit 掩码存储与双查询比较模块（1518 行）。端口 46-244：3 路写 wen/waddr[5:0]/wdata[15:0]，两个 16bit violationMdata 输入，输出 2×56 个 violationMmask（OR
    归约 AND 结果，1405-1517）。状态：data_0..55（各 16bit，无复位；按 8 个 7 项组组织）， 245-300 声明；写地址 writeAddrDec_k = 64'h1 << waddr(301-303)，经
    DelayNWithValid_62 7bit 延迟、DelayN_8 writer enable 延迟与 DelayNWithValid_113 16bit 数据延迟（997-1403）形成每个 entry 的 3 路写使能与写数据；always@(posedge
    clock) 640 起在每个 entry 的写使能 OR 非零时写入三个 wdata 的按位 OR。读路径为组合：io_violationMmask_p_i = |(io_violationMdata_p & data_i)。无 reset、无内部有效位；依赖外部通过
    entryNeedCheck_r 等有效门控。疑点 S-MASK-1（未初始化/多写同 entry 语义）。
- path: LoadQueue/LqPAddrModule.sv
  review: 96 项 16bit 物理地址/释放匹配存储模块（2464 行）。端口 46-518：3 路写 wen/waddr[6:0]/wdata[15:0]，io_releaseMdata_2[15:0]，输出 96 个 releaseMmask_2_k，以及
    2 路 releaseViolationMmask_0/1_*（具体由端口区声明）。状态：data_0..95（各 16bit，无复位），519-614 声明；writeAddrDec=128bit 位偏移（对应 96 项），经 24
    组 DelayNWithValid/62/113 与 DelayN_8 延迟到下一拍写 entry；always@(posedge clock) 1194 起写 data_k（三写口按位 OR）。读路径组合：io_releaseMmask_2_k
    = (io_releaseMdata_2 == data_k)（2079-2175）；releaseViolationMmask 类似比较器逻辑（需与 96 项有效门控配合）。无 reset、无内部有效位；RAR 侧用 allocated/released
    与门保护（LoadQueueRAR.sv:7791,9813），仍需核对所有使用点。疑点 S-PADDR-1。
- path: LoadQueue/LqPAddrModule_1.sv
  review: 56 项 24bit 地址/掩码匹配模块（1744 行）。端口 46-246：3 路写 wen/waddr[5:0]/wdata[23:0]，2 个 violationMdata_0/1[23:0] 与 violationCheckLine_0/1，输出
    2×56 个 violationMmask。状态：data_0..55（各 24bit，无复位），247-302；写路径同样经 pipMod（DelayNWithValid/8 系列）延迟并按 entry 写使能 OR 三路写数据（always@(posedge
    clock) 642 起）；读路径组合为 (io_violationMdata[23:2]==data_i[23:2]) & (checkLine | (低2位相等))(1407-1740)。无 reset、无内部有效位；RAW 侧用
    detectedRollback_entryNeedCheck_r_i 与门保护(LoadQueueRAW.sv:7776)。疑点 S-PADDR1-1。
- path: LoadQueue/PipelineRegModule.sv
  review: 标准 1 级 valid/ready 流水寄存器（161 行），payload 宽 robIdx(1+8+1)+cmd5+addr48+vaddr50+data64+mask8+id7+nc+memBackTypeMM=193bit。状态：pipeline_reg_valid（异步复位清
    0，92-98）与 io_out_bits_r_* 数据寄存器（always@(posedge clock) 100-112，无复位，仅在 _io_out_bits_T=io_in_ready_0&io_in_valid 时锁存）。控制：io_in_ready_0=~pipeline_reg_valid
    | io_out_ready(80)；valid_next= (io_in_ready_0&io_in_valid) | ~(io_out_ready&valid) & valid(96-97)，即背压保持、握手替换。输出直接端口(147-159)。审阅未发现独立疑点；数据寄存器未复位但被
    valid 门控，需上层只在 io_out_valid 拍消费。对照 FC-UNCACHE/FC-TOP-GLUE（inferred）。
- path: LoadQueue/TwoLevelRRArbiter_1.sv
  review: 16 路两级轮转仲裁器（499 行）：lowArb 与 highArb 各为 FastArbiter_2，低组输入 0..7 的 id 常量 0..7，高组输入 8..15 的 id 常量 8..15（273-478）；顶层选择寄存器
    selLow（异步复位清 0，247-252），finalSelLow = lowValid&highValid&selLow | lowValid&~highValid(243-245)，io_out_valid=lowValid|highValid(246,479)，输出
    payload 按 finalSelLow 在两组间 mux(480-497)，各子仲裁器 ready 分别由 io_out_ready&finalSelLow / &~finalSelLow 门控(364,467)。selLow 仅握手更新(250-251)。审阅：轮转在高/低组同时有效时交替，但组选择带偏置（单独低有效握手后
    selLow<=~highValid=1，下次同拍争用仍选低；单独高有效后 selLow<=lowValid=0，下次争用仍选高）；未发现饥饿，仅记录公平性偏置。复用 FastArbiter_2，故 S-FA-1 的背压稳定性问题同样适用于本仲裁器（补充说明）。对照
    FC-UNCACHE 请求仲裁（inferred）。
- path: LoadQueue/UncacheEntry.sv
  review: Uncache 条目 0（492 行，模块 UncacheEntry）。端口 46-142：req_valid+载荷（uop exceptionVec 子集 23/21/15/13/7/6/4/3、robIdx 1+8+1、lqIdx
    1+7、vaddr50、fullva64、paddr48、gpaddr64、mask16、nc、mmio、memBackTypeMM、isHyper、isForVSnonLeafPTE），mmioWakeup/ncWakeup、mmioOut/ncOut、uncache_req（robIdx/addr/vaddr/mask8/nc/memBackTypeMM）、idResp(mid7/sid4)、resp(data64/error/nderr)、exceptionInfo
    输出（含 Vec_19=derr、Vec_5=nderr 等 10 位子集）。状态：req_valid、slaveAccept、slaveId[3:0]、uncacheState[2:0]（0 空闲/等待→1 等 req ready→2
    等 idResp→3 等 wakeup→4 等 writeback→0）、nderr/derr、respAccept、needFlushReg、pendingPtr_next_r(1+8+1)；上述状态异步复位清 0（238-298），req_*
    大载荷、uncacheData、异常输出寄存器在 always@(posedge clock) 299-353 写且无复位。控制：needFlush 由 req_valid & redirect & robIdx/level 比较(187-194)；flush
    在 state0/1=needFlush，state2=resp_valid&(needFlush|needFlushReg)，state3=needFlush|needFlushReg，state4=needFlush|needFlushReg|writeback(207-210)；slaveAck
    仅检查 req_valid & idResp_valid & mid==7'h0(180-181)，条目 0 无 wakeup_ready 端口而 state3 在任一 wakeup valid 时直接转 state4(275-279)，写回依赖
    out_ready&out_valid(178-179)，请求 mask 取 paddr[3]?mask[15:8]:mask[7:0](470)。共享疑点 S-UE-ACK/FLUSH/RESP/WAKE/BOTH。
- path: LoadQueue/UncacheEntry_1.sv
  review: Uncache 条目 1（495 行，模块 UncacheEntry_1）：与 UncacheEntry(条目0) 控制/状态/位宽/时序同构，唯一差异为 slaveAck 中 mid 常数 7'h1（183 行）及增加 io_mmioWakeup_ready/io_ncWakeup_ready
    输入（85/97 行）；state3→4 条件改为 io_mmioWakeup_ready&io_mmioWakeup_valid_0 | io_ncWakeup_ready&io_ncWakeup_valid_0（277-282 行），由顶层
    wakeup 仲裁器 ready 握手门控。状态机 0→1（若 req_valid 且 robIdx<pendingPtr 或同 robIdx isFormer 条件）→1 等 req_ready→2 等 idResp→3 等 wakeup
    ready→4 等 writeback→0；异步复位清 req_valid/slaveAccept/uncacheState/nderr/derr/respAccept/needFlushReg/pendingPtr_next_r，req
    载荷与异常输出寄存器无复位。共享疑点 S-UE-ACK/FLUSH/RESP/WAKE/BOTH。
- path: LoadQueue/UncacheEntry_10.sv
  review: Uncache 条目 10（495 行，模块 UncacheEntry_10）：同构于 UncacheEntry_1，slaveAck 的 mid 常数 7'hA（183 行），含 mmioWakeup_ready/ncWakeup_ready
    输入并在 state3→4 用 ready 握手（277-282）。req_valid/slaveAccept/uncacheState/nderr/derr/respAccept/needFlushReg/pendingPtr_next_r
    异步复位清零，req_* 载荷、uncacheData、slaveId、异常输出寄存器无复位；flush/needFlush/writeback、请求 mask 选择与 exceptionVec_19/5 映射同条目0。共享疑点 S-UE-ACK/FLUSH/RESP/WAKE/BOTH。
- path: LoadQueue/UncacheEntry_11.sv
  review: Uncache 条目 11（495 行，模块 UncacheEntry_11）：同构于 UncacheEntry_1，slaveAck 的 mid 常数 7'hB（183 行），含 mmioWakeup_ready/ncWakeup_ready
    输入并在 state3→4 用 ready 握手（277-282）。状态/复位范围/无复位载荷寄存器/请求 mask 与异常位输出同条目0。共享疑点 S-UE-ACK/FLUSH/RESP/WAKE/BOTH。
- path: LoadQueue/UncacheEntry_12.sv
  review: Uncache 条目 12（495 行，模块 UncacheEntry_12）：同构于 UncacheEntry_1，slaveAck 的 mid 常数 7'hC（183 行），含 mmioWakeup_ready/ncWakeup_ready
    输入并在 state3→4 用 ready 握手（277-282）。状态/复位范围/无复位载荷寄存器/请求 mask 与异常位输出同条目0。共享疑点 S-UE-ACK/FLUSH/RESP/WAKE/BOTH。
- path: LoadQueue/UncacheEntry_13.sv
  review: Uncache 条目 13（495 行，模块 UncacheEntry_13）：同构于 UncacheEntry_1，slaveAck 的 mid 常数 7'hD（183 行），含 mmioWakeup_ready/ncWakeup_ready
    输入并在 state3→4 用 ready 握手（277-282）。状态/复位范围/无复位载荷寄存器/请求 mask 与异常位输出同条目0。共享疑点 S-UE-ACK/FLUSH/RESP/WAKE/BOTH。
- path: LoadQueue/UncacheEntry_14.sv
  review: Uncache 条目 14（495 行，模块 UncacheEntry_14）：同构于 UncacheEntry_1，slaveAck 的 mid 常数 7'hE（183 行），含 mmioWakeup_ready/ncWakeup_ready
    输入并在 state3→4 用 ready 握手（277-282）。状态/复位范围/无复位载荷寄存器/请求 mask 与异常位输出同条目0。共享疑点 S-UE-ACK/FLUSH/RESP/WAKE/BOTH。
- path: LoadQueue/UncacheEntry_15.sv
  review: Uncache 条目 15（495 行，模块 UncacheEntry_15）：同构于 UncacheEntry_1，slaveAck 的 mid 常数 7'hF（183 行），含 mmioWakeup_ready/ncWakeup_ready
    输入并在 state3→4 用 ready 握手（277-282）。状态/复位范围/无复位载荷寄存器/请求 mask 与异常位输出同条目0。共享疑点 S-UE-ACK/FLUSH/RESP/WAKE/BOTH。
- path: LoadQueue/UncacheEntry_2.sv
  review: Uncache 条目 2（495 行，模块 UncacheEntry_2）：同构于 UncacheEntry_1，slaveAck 的 mid 常数 7'h2（183 行），含 mmioWakeup_ready/ncWakeup_ready
    输入并在 state3→4 用 ready 握手（277-282）。状态/复位范围/无复位载荷寄存器/请求 mask 与异常位输出同条目0。共享疑点 S-UE-ACK/FLUSH/RESP/WAKE/BOTH。
- path: LoadQueue/UncacheEntry_3.sv
  review: Uncache 条目 3（495 行，模块 UncacheEntry_3）：同构于 UncacheEntry_1，slaveAck 的 mid 常数 7'h3（183 行），含 mmioWakeup_ready/ncWakeup_ready
    输入并在 state3→4 用 ready 握手（277-282）。状态/复位范围/无复位载荷寄存器/请求 mask 与异常位输出同条目0。共享疑点 S-UE-ACK/FLUSH/RESP/WAKE/BOTH。
- path: LoadQueue/UncacheEntry_4.sv
  review: Uncache 条目 4（495 行，模块 UncacheEntry_4）：与 UncacheEntry_1 同构，仅 slaveAck 的 mid 常数为 7'h4（182-183 行），含 io_mmioWakeup_ready/io_ncWakeup_ready（85/97
    行），state3→4 由两组 wakeup ready 门控（279-283 行）。状态机 0 空闲/1 等 req ready/2 等 idResp/3 等 wakeup/4 等 writeback；req_valid/slaveAccept/uncacheState/nderr/derr/respAccept/needFlushReg/pendingPtr_next_r
    异步复位清零，req 载荷/uncacheData/slaveId/异常输出寄存器在 always@(posedge clock) 写且无复位。请求 mask 取 paddr[3]?mask[15:8]:mask[7:0]，io_mmioSelect=(|uncacheState)&req_mmio（443-444）。共享疑点
    S-UE-ACK/S-UE-FLUSH/S-UE-RESP/S-UE-WAKE/S-UE-BOTH。
- path: LoadQueue/UncacheEntry_5.sv
  review: Uncache 条目 5（495 行，模块 UncacheEntry_5）：与 UncacheEntry_1 同构，slaveAck 的 mid 常数为 7'h5（182-183 行），含 io_mmioWakeup_ready/io_ncWakeup_ready（85/97
    行），state3→4 由 ready 握手门控（279-283 行）。状态/复位范围/无复位载荷寄存器及请求 mask、异常输出逻辑与条目 0/1 相同；io_mmioSelect=(|uncacheState)&req_mmio（443-444）。共享疑点
    S-UE-ACK/S-UE-FLUSH/S-UE-RESP/S-UE-WAKE/S-UE-BOTH。
- path: LoadQueue/UncacheEntry_6.sv
  review: Uncache 条目 6（495 行，模块 UncacheEntry_6）：与 UncacheEntry_1 同构，slaveAck 的 mid 常数为 7'h6（182-183 行），含 io_mmioWakeup_ready/io_ncWakeup_ready（85/97
    行），state3→4 由 ready 握手门控（279-283 行）。状态/复位范围/无复位载荷寄存器及请求 mask、异常输出逻辑与条目 0/1 相同；io_mmioSelect=(|uncacheState)&req_mmio（443-444）。共享疑点
    S-UE-ACK/S-UE-FLUSH/S-UE-RESP/S-UE-WAKE/S-UE-BOTH。
- path: LoadQueue/UncacheEntry_7.sv
  review: Uncache 条目 7（495 行，模块 UncacheEntry_7）：与 UncacheEntry_1 同构，slaveAck 的 mid 常数为 7'h7（182-183 行），含 io_mmioWakeup_ready/io_ncWakeup_ready（85/97
    行），state3→4 由 ready 握手门控（279-283 行）。状态/复位范围/无复位载荷寄存器及请求 mask、异常输出逻辑与条目 0/1 相同；io_mmioSelect=(|uncacheState)&req_mmio（443-444）。共享疑点
    S-UE-ACK/S-UE-FLUSH/S-UE-RESP/S-UE-WAKE/S-UE-BOTH。
- path: LoadQueue/UncacheEntry_8.sv
  review: Uncache 条目 8（495 行，模块 UncacheEntry_8）：与 UncacheEntry_1 同构，slaveAck 的 mid 常数为 7'h8（182-183 行），含 io_mmioWakeup_ready/io_ncWakeup_ready（85/97
    行），state3→4 由 ready 握手门控（279-283 行）。状态/复位范围/无复位载荷寄存器及请求 mask、异常输出逻辑与条目 0/1 相同；io_mmioSelect=(|uncacheState)&req_mmio（443-444）。共享疑点
    S-UE-ACK/S-UE-FLUSH/S-UE-RESP/S-UE-WAKE/S-UE-BOTH。
- path: LoadQueue/UncacheEntry_9.sv
  review: Uncache 条目 9（495 行，模块 UncacheEntry_9）：与 UncacheEntry_1 同构，slaveAck 的 mid 常数为 7'h9（182-183 行），含 io_mmioWakeup_ready/io_ncWakeup_ready（85/97
    行），state3→4 由 ready 握手门控（279-283 行）。状态/复位范围/无复位载荷寄存器及请求 mask、异常输出逻辑与条目 0/1 相同；io_mmioSelect=(|uncacheState)&req_mmio（443-444）。共享疑点
    S-UE-ACK/S-UE-FLUSH/S-UE-RESP/S-UE-WAKE/S-UE-BOTH。
- path: LoadQueue/VirtualLoadQueue.sv
  review: 虚拟 LoadQueue 120 项记录模块（23170 行，0x78 取模环形指针，含 7bit value+flag）。端口 46-130：redirect(valid/level/robIdx 1+8+1/isFormer)，8
    路 enq_req(valid+robIdx flag/value/isFormer+lqIdx flag/value+numLsElem[4:0])，3 路 ldin(valid+lqIdx[6:0]+updateAddrValid+need_rep)，输出
    ldWbPtr(flag+7bit)、lqDeq(valid+4bit)、lqRedirect(valid+flag+7bit)、lqRecoverStall。状态：allocated_0..119、committed_0..119、robIdx_*/enq
    元数据、deqPtr_r(flag+7bit)、enqPtrExt_0(flag+7bit)、lastNeedCancel_r_0..119、lastEnqCancel_next_r[7:0]、redirectCancelCount[7:0]、lastCommitCount_next_r[3:0]、lastCycleRedirect_valid、lastLastCycleRedirect_valid、io_lqDeq_bits_next_r[3:0]/valid、io_lqRedirect_bits/valid、io_lqRecoverStall_REG。时序：异步复位块
    13592-14818 清 allocated_0..119、enqPtrExt、lastNeedCancel、两个 cancel count、lastCommitCount、deqPtr、io_lqDeq_bits_next_r；另有
    always@(posedge clock) 15544-22156 无复位，写 robIdx_* 元数据、committed_0..119、lastCycle/LastCycleRedirect_valid、io_lqDeq_valid_REG、io_lqRedirect_valid/bits、io_lqRecoverStall_REG。控制：每个
    entry i 的 entryCanEnq_i 由 8 路 enq 的 [lqIdx, lqIdx+numLsElem) 环形范围（wrap 时用 reverse_flag OR 分支 1136-1220 等）与 ~enqCancel
    决定；元数据按 enq 优先级 0..7 写入，写条件为 entryCanEnq_i（15545/21495）。committed_i 由 ldin_0/1/2 的 writeback(valid&updateAddrValid&~need_rep&lqIdx==i)
    置位并保持，entryCanEnq_i 时清零（15178、21545-22144）。commitCount(11612-11661) 统计 deqPtr 起连续 allocated&committed 且未到 enqPtrExt 的
    0..8 项，并排除 needCancel；lastCommitCount_next_r 仅在 commitCount 变化时更新(14810-14811)，deqPtrUpdateEna=|lastCommitCount_next_r(11662)，deqPtr
    每拍加 lastCommitCount_next_r(1007-1014,14812-14814)，输出 valid/bits 在 14815-14816/22147 注册。redirect：needCancel_i（9865 等）取消
    allocated 且 robIdx 在 redirect 之后的项；enqCancel_k 取消同拍新入队项；enqPtrExt 在 lastLastCycleRedirect_valid 拍用 redirectCancelCount=lastCycleCancelCount+lastEnqCancel_next_r
    做 +0x78-count 回卷(964-999,14444-14445,14808-14809)；io_lqRedirect_valid/bits 同拍注册(22148-22153)；io_lqRecoverStall_REG 为 redirect/lastCycle/lastLastCycle
    的寄存 OR(22154-22155)。疑点 S-VLQ-DEQ、S-VLQ-RST、S-VLQ-CMT、S-VLQ-REDIR。
```