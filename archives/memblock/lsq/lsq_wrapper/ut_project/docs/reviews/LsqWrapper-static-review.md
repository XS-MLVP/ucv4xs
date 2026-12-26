
# LsqWrapper static_review

## 阶段 16 静态候选动态复核摘要（stage_index 33）

复核基线为当前有效全量 `results/20261226T090039Z-73d7fe86`（73 节点，72 PASS / 1 FAIL；唯一 FAIL 为 `tests/test_templates_load.py::test_sc_replay_handshake` 的 BUG-001 exceptionVec 清零，已在 `docs/bugs/open/BUG-001-CASE-001-replay载荷exceptionVec位清零/report.md` 单独保留为 unconfirmed FAIL）。本轮逐项复核 126 条候选的源码位置、合法可达性、关联功能要求 FC 及现有运行原件，不新增仿真运行：现有 active 场景已由该全量覆盖，未发现能用当前资料合法升级为 RTL 根因的候选，也未新增会改变功能语义的定向测试。

- 状态统计：121 条 `unconfirmed`、5 条 `out-of-domain`、0 条 `ruled-out`、0 条 `rtl`。
- `out-of-domain` 仅用于 4 条 `MemBlock.scala` 候选（该 .scala 不在 filelist.f / 本轮 Verilator 53 个 .sv 构建输入，且 LsqWrapper.sv 仅实例化 LoadQueue/StoreQueue）与 `S-LQWRAP-NC-1`（外部 uncache 网络响应顺序/事务 id 合同，设计规格 3.2 明确由外部 uncache 代理及上层承接；本层 outstanding+NC 行为已由 SC-UC-OUTSTANDING-NC 推断验证）。承接方、独立依据与残余均写入各自 evidence。
- 未标 `ruled-out` 的依据：本轮资料模式为 derive，`documents={}`，20 条 FC 全部为 inferred（FC-RESET、FC-PERF 为 open），没有启动时登记的独立 confirmed 要求；按 guide_doc/ut_static_review.md 的规则，ruled-out 需要已确认 requirement、能区分假设的 active scenario、当前有效 run 和实际执行该场景的原生 PASS nodeids，而本任务不存在 confirmed requirement，因此不把 inferred 场景部分覆盖冒充反证。对已有 active PASS 用例的相关候选，在 evidence 中逐条写明该用例实际比较了什么、仍缺哪一项区分性实验。
- 未标 `rtl` 的依据：BUG-001 的 requirement 同为 inferred，报告保持 `classification: unconfirmed`；其余候选没有同轮失败 nodeid 与可核对的 waveform_evidence，不得改写为已确认 RTL 根因。
- 逐条 evidence 均保留原静态观察并追加本轮复核：注明关联 FC（含 inferred/open）、当前 run 的相关 active 场景/原生 PASS 用例（若存在）、该场景未覆盖的假设条件与缺失证据、下一实验；依赖复位在途（SC-RESET-INFLIGHT deferred/R-004）、容量回绕（R-007）、端口裁剪（OP-01..OP-10）与 perf/special 语义（R-005）的候选保持未证明。
- 后续关闭条件：取得设计 owner 独立资料并重启任务升级 requirement 后，按其确认合同逐项补合法区分实验与波形窗口；任何根因确认须用 WaveInfo 取同轮失败节点信号窗口后按 guide_doc/ut_waveform.md 记录。

```yaml
kind: static_review
dut: "LsqWrapper"
candidates:
- id: S-AGEDET-ENQDEQ-1
  source: LsqWrapper/AgeDetector_36.sv
  line: 158
  hypothesis: 当同一槽 i 同拍 io_deq[i]=1 且有 io_enq_k[i]=1（释放并同时重新入队），_GEN=enq&~deq 为 0 使交叉年龄位保持旧值，而 age_i_i 被 ~io_deq[i] 清 0，新入队条目可能被视为无效或沿用旧年龄；同拍多路
    enq 命中同一槽也会强制对角线为 0。
  status: unconfirmed
  evidence: 仅静态分析，未运行；需确认 LoadQueueReplay 的 freelist 是否允许同拍释放槽被 s0 三路 enq 复用。后续实验：在 LoadQueueReplay 满载稳态令出队与新入队命中同槽，核对后续 replay
    顺序与有效位。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：关联 FC-REPLAY-OUT（basis inferred）与 SC-REPLAY-HANDSHAKE、SC-REPLAY-BACKPRESSURE、SC-REPLAY-MULTILANE（active）；这些用例仅让少量 replay 槽（0/1/2）进入单次/背压/多 lane 交接，未构造 36 槽窗口边界同拍 deq 与 enq 命中同槽，且 freelist 是否允许同拍复用属 R-007 容量/回绕未确认项，不能据此判定假设成立或不成立。下一实验：填满 LoadQueueReplay 槽并逼近 6 项窗口回绕，在同拍释放并入队同槽后逐拍核对年龄/有效位及后续 replay 顺序。
- id: S-AGEDET-READY-2
  source: LsqWrapper/AgeDetector_36.sv
  line: 1095
  hypothesis: io_out 选择只按 io_ready 位与交叉 age 关系判最老，不检查对角线 age_i_i；若 io_ready 包含未初始化或同拍刚 deq 清 0 的槽，或多个 ready 槽年龄关系全 0（如复位后），可能选出无效槽或非预期最高索引项。
  status: unconfirmed
  evidence: 无动态原语运行；需核对 LoadQueueReplay 的 io_ready（s0 选择掩码）是否保证只含当前有效槽。后续实验：构造多槽同时 ready 且含刚释放槽的时序，观察 replay 输出身份与顺序。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-REPLAY-OUT（inferred）；SC-REPLAY-MULTILANE（tests/test_templates_load.py::test_sc_replay_multilane PASS）只验证 3 路不同 Load 的交接归属，未覆盖多个 ready 槽年龄关系全 0、复位后立即多槽 ready 或刚 deq 槽同拍仍置 ready；io_ready 是否保证只含当前有效槽缺独立合同。下一实验：复位后同时置多个 ready 槽及同拍释放槽，核对 replay 选择身份与独立有效集合。
- id: S-ARB16-PRIO-1
  source: LsqWrapper/Arbiter16_LqPtr.sv
  line: 85
  hypothesis: Arbiter16 无 out_ready 反压且固定优先级，若低优先级 uncache entry 持续有效而高优先级 entry 反复有效，可能长期得不到授权；另外输入 0 无 ready 端口，若上层误将其视为可背压，可能在未消费时丢
    wakeup。
  status: unconfirmed
  evidence: 已核对 LoadQueueUncache entry0 无 ready 且 entry1..15 用 ready 门控状态迁移，静态上自洽；缺多 entry 同时 valid 的动态对照。后续实验：使多个 UncacheEntry
    同拍处于 wakeup 状态，检查仲裁输出逐拍轮转与每个条目仅被授予一次。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-UC-REQ 与 FC-HINT-WAKE（均 inferred）；SC-UC-ARBITRATION（tests/test_templates_uncache.py::test_sc_uc_arbitration PASS）只验证 Load/Store 两分支共享 uncache 请求的年龄与平局选择，未使多个 UncacheEntry 同拍处于 wakeup 状态，也未验证输入 0 无 ready 时是否被上层误当作可背压；固定优先级长期饥饿与 wakeup 丢失缺动态证据。下一实验：构造 entry0 与 entry1..15 同时 wakeup 及持续/稀疏组合，逐拍记录仲裁授权与每个条目状态迁移。
- id: S-BFL96-WRAP-1
  source: LsqWrapper/BitMapFreeList.sv
  line: 84
  hypothesis: head/tail 指针 mod-6 回绕与 allocateCount/refillCount 组合跨过 5→0 边界时，allocateWindow 索引或 allocateSlot_k 返回的槽号可能出现重复/跳号。
  status: unconfirmed
  evidence: 静态推导 mod-6 映射在 head=5、allocateCount=2/3 与 tail=5、refill=2/3 时依赖 diff> -1 分支，未动态确认；后续实验：连续分配/回收跨窗口回绕，核对槽号序列不重不漏。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY、FC-RAR-QUERY、FC-REPLAY-OUT、FC-UC-REQ（均 inferred）及 R-007 容量/回绕缺口；当前 SC-RAW-QUERY-*、SC-RAR-QUERY-*、SC-REPLAY-*、SC-UC-* 的 PASS 只用低索引槽和少量分配，未跨 head/tail mod-6 5->0 边界构造 allocateCount 与 refillCount 组合；M-ALLOC-STATUS-CAPACITY 仍为 matrix gap。下一实验：在 96 槽 freelist 上连续分配/回收跨窗口回绕（head=5/tail=5 与 allocateCount/refillCount=2、3），核对槽号不重不漏。
- id: S-BFL96-UPD-1
  source: LsqWrapper/BitMapFreeList.sv
  line: 2602
  hypothesis: 同拍 allocateCount>0 与 refillReq 同时发生、且 reservedMask 先清除已分配槽再 OR 新 refill 槽时，若两者涉及同一窗口状态或 windowCount 门控边界，可能产生
    reservedMask 与 allocateWindow/windowCount 不一致。
  status: unconfirmed
  evidence: 静态看到 refill 使用旧 ~reservedMask 选择自由槽且 allocated 槽已在 reservedMask 中，未见直接重叠；但缺动态并发的位图/窗口一致性证据。后续实验：在 windowCount
    4/5/6 与自由位图 1..3 个 bit 组合下并发 alloc+refill 多拍，核对槽位唯一性。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY、FC-RAR-QUERY、FC-REPLAY-OUT、FC-UC-REQ（inferred）与 R-007；现有 active 场景未在同一拍同时触发 allocateCount>0 与 refillReq，也未扫描 windowCount 4/5/6 与自由位图 1..3 位组合；静态仅说明 refill 使用旧 ~reservedMask 未见直接重叠。下一实验：按要求构造 alloc+refill 并发多拍，逐拍比对 reservedMask、allocateWindow、windowCount 与返回槽唯一性。
- id: S-BFL56-WRAP-1
  source: LsqWrapper/BitMapFreeList_1.sv
  line: 84
  hypothesis: 56 槽 LoadQueueRAWFreelist 的 head/tail mod-6 指针在回绕边界与多路 acceptedVec 分配计数组合时可能返回错误槽号或重复分配。
  status: unconfirmed
  evidence: 静态推导与 96 槽同构，尚未动态运行；后续实验：在 LoadQueueRAW 连续多拍 3 路分配并在 window 将空/满边界回收，核对 freelist 输出槽号与 canAllocate。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY（inferred）与 R-007 容量/回绕；SC-RAW-QUERY-CONFLICT/NOCONFLICT/REVOKE（tests/test_templates_load.py::test_sc_raw_query_* PASS）仅使用少量低 sqIdx 查询，未使 56 槽 RAW freelist 跨 mod-6 回绕或连续多拍 3 路 acceptedVec 分配；缺容量/回绕独立合同。下一实验：在 LoadQueueRAW 连续多拍 3 路分配并在窗口将空/满边界回收，核对返回槽号与 canAllocate。
- id: S-BFL56-UPD-1
  source: LsqWrapper/BitMapFreeList_1.sv
  line: 1358
  hypothesis: reservedMask 清除本次分配槽并并入三路 refill 槽时，多路 refillReq 同时有效（容量的 tail/tail+1/tail+2）与 allocate 并发可能使某个窗口项被覆盖或遗漏。
  status: unconfirmed
  evidence: 尚未动态验证；后续实验：构造 windowCount=3 且自由位图 3 槽可用、同时 allocateCount=2 的拍，逐拍比对 reservedMask/windowCount 与后续 allocateSlot。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY（inferred）与 R-007；现有 active RAW 场景未覆盖 windowCount=3 且自由位图 3 槽可用时与 allocateCount=2 同拍并发 refillReq_1/2；静态未见直接冲突但无并发位图证据。下一实验：构造该并发拍并逐拍比对 reservedMask/windowCount 与后续 allocateSlot。
- id: S-BFL36-WRAP-1
  source: LsqWrapper/BitMapFreeList_2.sv
  line: 86
  hypothesis: 36 槽 LoadQueueReplayFreelist 的 headPtr/allocateWindow 在 mod-6 回绕边界可能给 3 路 replay 分配返回重复槽号或错误窗口项。
  status: unconfirmed
  evidence: 仅静态检查；后续实验：通过 LoadQueueReplay 连续 enq 3 路并触发 free/reuse，在回绕拍核对 allocateSlot_0..2 互异且与有效槽一致。
    复核：复核（results/20261226T090039Z-73d7fe86，72 PASS 1 FAIL）：关联 FC-REPLAY-OUT（inferred）与 R-007；SC-REPLAY-HANDSHAKE、SC-REPLAY-BACKPRESSURE、SC-REPLAY-MULTILANE只操作少量槽号（handshake 节点 FAIL 属 BUG-001 exceptionVec 清零，其余 PASS），未跨 36 槽 mod-6 回绕；allocateSlot_0..2 在回绕拍互异未动态核对。下一实验：通过 LoadQueueReplay 连续 3 路 enq 与 free/reuse 逼近窗口回绕，核对 allocateSlot_0..2 与有效槽一致。
- id: S-BFL36-UPD-1
  source: LsqWrapper/BitMapFreeList_2.sv
  line: 864
  hypothesis: replay freelist 的 reservedMask/allocateWindow 在 refillReq_2 与 allocateCount 并存时可能丢失或重复某个 refill 槽，导致重放队列容量/槽位状态错误。
  status: unconfirmed
  evidence: 静态分析了 refill 使用旧 reservedMask 的掩蔽，未见直接冲突；需动态并发覆盖。后续实验：在 windowCount 低且多个自由槽可用时同时发起 3 路 enq 与释放，核对后续重放可用槽数与身份。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-REPLAY-OUT（inferred）与 R-007；现有 active replay 场景未在 windowCount 低且多个自由槽可用时同时发起 3 路 enq 与释放，未覆盖 refillReq_2 与 allocateCount 并存；静态未见直接冲突。下一实验：构造该并发并核对后续重放可用槽数与身份唯一。
- id: S-BFL16-WRAP-1
  source: LsqWrapper/BitMapFreeList_3.sv
  line: 87
  hypothesis: 16 槽 LoadQueueUncacheFreelist 窗口指针回绕时 allocateSlot 或 canAllocate 判定可能错误，尤其 6 项窗口跨 15 槽边界/多次复用后。
  status: unconfirmed
  evidence: 静态确认 headPtr 正常范围 0..5，索引 6/7 仅异常初值可达；缺动态跨回绕测试。后续实验：在 LoadQueueUncache 中填满并释放 16 项 uncache entry 多轮，检查 new entry
    身份唯一。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-BYPASS、FC-UC-REQ、FC-EXC（均 inferred）与 R-007；SC-UC-LOAD/STORE_REQ、SC-BYPASS-MULTILANE、SC-EXC-LOAD（PASS）只使用少量 uncache entry（低索引），未填满并释放 16 项多轮跨 15 槽边界；无法确认 allocateSlot/canAllocate 回绕正确。下一实验：在 LoadQueueUncache 填满 16 项并多轮释放复用，核对新 entry 身份唯一与 canAllocate。
- id: S-BFL16-UPD-1
  source: LsqWrapper/BitMapFreeList_3.sv
  line: 462
  hypothesis: reservedMask 清除已分配槽并置入 refill 槽时，若分配和 refill 同拍发生，可能出现 windowCount/reservedMask 不同步，使 io_freeBitmap 中刚释放的槽被错误保留或遗漏。
  status: unconfirmed
  evidence: 未动态验证；后续实验：对 LoadQueueUncache 构造稳态分配/回收并发，逐拍检查 16 entry 的 allocated 位与可分配计数一致。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-UC-REQ、FC-BYPASS（inferred）与 R-007；现有 active uncache 场景未在稳态于同拍发生分配与回收 refill，未逐拍核对 16 entry allocated 位与 io_freeBitmap；下一实验：构造 allocate/refill 并发多拍，逐拍比对 allocated 位与可分配计数。
- id: S-DELAY3-RST-1
  source: LsqWrapper/DelayNWithValid.sv
  line: 75
  hypothesis: data/data_1/res_bits 无复位而 valid_REG/valid_REG_1 复位清零，reset 后首个有效事件前 io_out_bits 保持陈旧值；若 stIsRVC 等消费方未按独立有效拍采样，reset
    或气泡后可能把旧值配给新事务。
  status: unconfirmed
  evidence: 尚未运行 reset 在途场景；后续实验：在 LoadQueueRAW 有 storeIn 在途时施加 reset，核对 reset 后 rollback_0_bits_stIsRVC 与有效/事务身份的对齐。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-REDIR、FC-RAW-QUERY、FC-MDP（inferred）与 FC-RESET/SC-RESET-INFLIGHT（deferred）及 R-004/R-010；当前 SC-RESET-IDLE 与 SC-RESET-PIPELINE（PASS）只覆盖空闲复位及 perf/mmioBusy 无异步清零，未在 LoadQueueRAW storeIn 在途进入 3 拍延迟窗口时施加 reset；stIsRVC 等消费方是否按独立有效拍采样未独立核对。下一实验：在 storeIn 在途时 reset，释放后逐拍核对 rollback 的 stIsRVC 与有效/事务身份。
- id: S-DELAY1-RST-1
  source: LsqWrapper/DelayNWithValid_113.sv
  line: 55
  hypothesis: res_bits 无复位且模块无有效输出，reset 后或 io_in_valid 气泡期间输出保持旧数据；若 LqMaskModule 的地址/使能延迟级数不同，可能产生旧数据配新地址的写/响应。
  status: unconfirmed
  evidence: 仅静态检查，未运行 LqMaskModule；后续实验：连续两笔不同数据并在中间插入气泡/reset，核对输出数据与地址/使能相位匹配。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY、FC-REDIR（inferred）与 reset 合同 R-004/R-010；活跃场景未单独验证 LqMaskModule 数据通路在 reset/气泡后的输出保持与地址/使能延迟匹配；SC-RAW-QUERY-* 的写入序列不含 reset。下一实验：连续两笔不同数据中间插入气泡/reset，核对地址/使能/数据相位。
- id: S-DELAY0-PHASE-1
  source: LsqWrapper/DelayNWithValid_14.sv
  line: 7
  hypothesis: 名为 DelayNWithValid 的模块实际是零延迟直通；若 LoadQueue 父级按 DelayNWithValid 的 3 拍管线假设等待写地址响应，LqPAddrModule 的写地址/数据相位可能比消费方预期早。
  status: unconfirmed
  evidence: 已核对同模块 DelayN_159 也是直通，静态上写路径自洽；缺动态确认。后续实验：在 LqPAddrModule 对应 LoadQueue 路径做相邻写后读/连续写不同槽，核对返回地址与数据配对。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY、FC-RAR-QUERY（inferred）；静态同模块 DelayN_159 也为直通，但 LoadQueue 父级对写地址/数据的延迟假设无独立合同；SC-RAW-QUERY-CONFLICT 与 SC-RAR-QUERY-NUKE（PASS）只验证单笔读写结果，未比较内部写路径相位；缺连续写后读动态证据。下一实验：在 LqPAddrModule 对应路径做相邻写后读/连续写不同槽，核对返回地址与数据配对。
- id: S-DELAY3FV-RST-1
  source: LsqWrapper/DelayNWithValid_158.sv
  line: 84
  hypothesis: flag/value 数据寄存器无复位而 valid 流水复位清零，reset 在途后或气泡边界可能输出旧 flag/value；若 rollback valid 由其他未复位延迟链产生，stFtqIdx 身份可能与
    rollback 事务不匹配。
  status: unconfirmed
  evidence: 未运行动态场景；后续实验：在 storeIn 进入 3 拍窗口内施加 reset/redirect，核对 rollback stFtqIdx_flag/value、stFtqOffset、stIsRVC 与原始 Store
    身份一致。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-REDIR、FC-RAW-QUERY、FC-MDP（inferred）与 SC-RESET-INFLIGHT（deferred）/R-004；现有 SC-REDIR-* 与 SC-RAW-QUERY-REVOKE（PASS）未在 storeIn 进入 3 拍窗口内施加 reset/redirect，也未核对 reset 后旧 stFtqIdx 与新 rollback 的匹配；缺独立 reset/rollback 身份合同。下一实验：在 3 拍窗口内 reset/redirect，核对 rollback stFtqIdx_flag/value、stFtqOffset、stIsRVC 与原 Store 身份。
- id: S-DELAY3-OFF-1
  source: LsqWrapper/DelayNWithValid_159.sv
  line: 75
  hypothesis: stFtqOffset 数据寄存器三级均无复位，valid 链复位清零；reset 在途或气泡后 io_out_bits 保留旧 offset，可能与 reset 后新事务的 rollback/sta 输出错配。
  status: unconfirmed
  evidence: 未动态运行；后续实验：在 LoadQueueRAW storeIn 进入 3 拍延迟窗口时施加 reset/redirect，核对 rollback stFtqOffset 与对应 Store 及 stFtqIdx/stIsRVC
    一致。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-REDIR、FC-RAW-QUERY、FC-MDP（inferred）与 SC-RESET-INFLIGHT（deferred）/R-004；现有 active 场景未在 LoadQueueRAW storeIn 3 拍延迟窗口施加 reset 并比较后续 rollback 的 stFtqOffset；SC-REDIR-* 只覆盖常规 redirect 身份；缺 reset 在途动态证据。下一实验：在 1..3 拍内 reset，核对 stFtqOffset 与对应 Store、stFtqIdx、stIsRVC 一致。
- id: S-DELAY0-DATA-1
  source: LsqWrapper/DelayNWithValid_17.sv
  line: 7
  hypothesis: sx_writeData 为 0 拍直通；若 LoadQueue 父级按 DelayNWithValid 3 拍管线模型等待写数据/响应，可能与 1 拍地址/使能或后续读取发生相位错配。
  status: unconfirmed
  evidence: 已核对同模块 DelayN_159 亦为 0 拍；缺动态写后读验证。后续实验：在 LqPAddrModule 写同一/不同槽后立即读回，核对返回数据与写地址/数据配对。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY、FC-REDIR（inferred）；SC-RAW-QUERY-REVOKE/REDIR-* PASS 未比较 LqPAddrModule 写数据直通与地址/使能/后续读回的相位；若父级按 3 拍模型等待的行为无独立证据。下一实验：在 LqPAddrModule 写同一/不同槽后立即读回，核对返回数据与写地址/数据配对。
- id: S-DELAY1-ADDR-1
  source: LsqWrapper/DelayNWithValid_62.sv
  line: 55
  hypothesis: 写地址响应寄存器无复位且无有效输出，reset 后或 io_in_valid=0 的拍保留旧地址；与 DelayN_8 使能同拍更新，但 reset 期间使能未清可能把旧地址写入新槽。
  status: unconfirmed
  evidence: 尚未运行动态 reset 场景；后续实验：在 LqMaskModule 写操作在途时 reset，观察写使能与写地址在 reset 后首拍是否产生陈旧写入。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY、FC-REDIR（inferred）与 reset 合同 R-004/R-010；SC-RESET-IDLE/PIPELINE（PASS）未在 LqMaskModule 写操作在途时 reset 并检查写地址/使能陈旧输出；SC-RAW-QUERY-* 也无 reset 写入。下一实验：写操作在途时 reset，观察 reset 后首拍写使能与写地址是否产生陈旧写入。
- id: S-DELAY1-WDATA-1
  source: LsqWrapper/DelayNWithValid_65.sv
  line: 55
  hypothesis: 24-bit 写数据寄存器无复位/无有效指示，连续写中插空拍或 reset 后保留旧数据，若消费端仅依赖相邻延迟使能可能写出旧数据。
  status: unconfirmed
  evidence: 仅静态分析；后续实验：写不同槽后插空拍/reset，检查被写槽内容与应有写入数据/地址对应。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY、FC-STD（inferred）与 R-004/R-010；现有 SC-STD-*（PASS）在连续 Store 数据序列中覆盖有限，未在写不同槽后插空拍或 reset 检查 24-bit 写数据保持；缺消费端仅依赖相邻延迟使能的相位证据。下一实验：写不同槽后插入空拍/reset，核对被写槽内容与应有数据/地址对应。
- id: S-DELAY3-NORST-1
  source: LsqWrapper/DelayN_10.sv
  line: 55
  hypothesis: rollbackLqWb 有效延迟链 3 级均无 reset，reset 在途时有效位继续移位输出，复位后可能出现无对应 store/in 的幽灵 rollbackLqWb 有效脉冲。
  status: unconfirmed
  evidence: 未运行 reset 在途测试；后续实验：在 storeIn valid 后 1..3 拍内施加 reset，reset 释放后逐拍检查 rollback_0/1_valid 与相关指针是否出现幽灵脉冲。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-REDIR、FC-RAW-QUERY、FC-MDP（inferred）与 SC-RESET-INFLIGHT（deferred）/R-004/R-010；SC-REDIR-PARTIAL/CONCURRENT 与 SC-RESET-PIPELINE（PASS）未在 storeIn valid 后 1..3 拍施加 reset 并检查 rollback_0/1_valid 或 mdpTrain 幽灵脉冲；缺在途 reset 证据。下一实验：在 1..3 拍 reset，释放后逐拍检查 rollback valid 与指针。
- id: S-DELAY0-EN-1
  source: LsqWrapper/DelayN_159.sv
  line: 7
  hypothesis: LqPAddrModule 的写使能是 0 拍直通，而 LqMaskModule 写使能是 1 拍寄存器；若两条路径在 LoadQueue 中被统一模型为同延迟，写使能/地址/数据相位可能错误。
  status: unconfirmed
  evidence: 静态对比已确认两模块延迟不同；缺动态跨路径验证。后续实验：分别触发 LqPAddrModule 与 LqMaskModule 写入并比较写生效拍与读出数据。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY、FC-RAR-QUERY（inferred）；静态确认 LqPAddrModule 写使能 0 拍直通而 LqMaskModule 写使能 1 拍寄存，但父级是否统一建模无独立合同；SC-RAW-QUERY-CONFLICT 与 SC-RAR-QUERY-NUKE（PASS）未比较两路径写生效拍与读出数据。下一实验：分别触发两模块写入并比较生效拍与读回结果。
- id: S-DELAY1-NORST-1
  source: LsqWrapper/DelayN_8.sv
  line: 53
  hypothesis: 1 拍写使能寄存器无 reset；reset 在途或复位后可能仍输出一拍旧写使能，使 LqMaskModule/LqPAddrModule_1 接受陈旧写入。
  status: unconfirmed
  evidence: 缺动态 reset 验证；后续实验：在 load mask/物理地址写使能有效拍内施加 reset，释放后检查目标阵列是否被旧数据改写。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY、FC-REDIR（inferred）与 R-004/R-010；现有 SC-RESET-IDLE/PIPELINE（PASS）未在 load mask/物理地址写使能有效拍内施加 reset 并检查阵列是否被旧数据改写；SC-RAW-QUERY-* 无 reset 在途。下一实验：写使能有效拍内 reset，释放后检查目标阵列内容与写使能输出。
- id: S-DEQ-NC-1
  source: LsqWrapper/DeqModule.sv
  line: 437
  hypothesis: uncacheState==2（NC 分支）在 idResp_valid & ~is2lq 后直接回 idle，不等待 resp_valid/writeBack；若外部按 request→idResp→resp 顺序返回，后到的
    resp 可能在 idle 被忽略或下一笔事务误配对。
  status: unconfirmed
  evidence: 尚未运行动态协议场景；需确认外部 uncache 响应协议与 Store 侧 idResp/resp 顺序。后续实验：驱动 Store NC 请求，先回 idResp(is2lq=0) 后隔拍回 resp，观察 deqPtr/写回/异常与下一笔请求匹配。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-UC-REQ（inferred）；SC-UC-STORE-REQ、SC-UC-SERIAL、SC-UC-RESP-ROUTE（tests/test_templates_uncache.py::* PASS）中，SC-UC-RESP-ROUTE 的 NC 分支实际观察到 Store NC 在 idResp is2lq=0 后即 dequeue（sqDeqPtr 前进、sqEmpty=1），但该轮未在 dequeue 后再回迟到 resp，也未覆盖外部先 idResp 后 resp 的完整顺序；Store 响应字段裁剪见 OP-05。下一实验：驱动 Store NC 请求，先回 idResp(is2lq=0) 后隔拍回 resp，观察 deqPtr/写回/异常与下一笔请求匹配。
- id: S-DEQ-CROSS16-1
  source: LsqWrapper/DeqModule.sv
  line: 335
  hypothesis: cross16Byte 时 toSbufferValid_1 通过 `entry0_cross16Byte & toSbufferValid_0` 直接置位，绕过 entry1 的 committed/vecInactive/memoryType
    检查；若 entry1 尚未就绪或为气泡，可能发出缺少有效控制属性的第二半写请求。
  status: unconfirmed
  evidence: 仅静态检查，未构造跨 16 字节未对齐 Store；后续实验：在 entry1 未 committed/vecInactive 时令 entry0_cross16Byte 有效，观察 sbuffer req_1 valid/数据与
    deqPtrMove。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-STA、FC-STD、FC-SBUF（inferred）；SC-STA-BASIC/STA-UQ 与 SC-SBUF-HANDSHAKE/MULTI（PASS）未构造 entry0_cross16Byte=1 且 entry1 未 committed/vecInactive 的跨 16 字节未对齐 Store 两半写；缺该相位动态证据。下一实验：在 entry1 未就绪时令 entry0 cross16Byte 有效，观察 sbuffer req_1 valid/数据与 deqPtrMove。
- id: S-DEQ-PTRCNT-1
  source: LsqWrapper/DeqModule.sv
  line: 708
  hypothesis: io_rdataPtrMoveCnt 用 2-bit 加法汇总 uncache/writeBack、vecInactive 与 pipelineConnectFireNum 多个条件；这些条件同时成立时总和可能超过
    3 或重复计数，导致 rdata 指针移动数错误。
  status: unconfirmed
  evidence: 尚未动态核对指针账本；后续实验：同时触发 uncache idResp/writeBack 与 cross16/vecInactive 管道发射，逐拍比较 io_rdataPtrMoveCnt 与实际 rdata 条目消耗。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-STA、FC-SBUF、FC-REDIR（inferred）；SC-SBUF-* 与 SC-REDIR-*（PASS）未同时触发 uncache idResp/writeBack、vecInactive 与 pipelineConnectFireNum 使 io_rdataPtrMoveCnt 求和超过 3 或重复计数；缺逐拍指针账本对照。下一实验：构造上述条件同拍成立，逐拍比较 io_rdataPtrMoveCnt 与实际 rdata 条目消耗。
- id: S-DEQ-WBID-1
  source: LsqWrapper/DeqModule.sv
  line: 682
  hypothesis: writeBack/exceptionInfo 的 robIdx 来自 io_fromVirtualStoreQueue_headRobIdx，而数据/异常来自 io_rdataDataEntries_0 与 cboState/uncacheState；若写回等待期间
    VSQ head 或 rdata 槽前进，可能把旧响应归属到新事务。
  status: unconfirmed
  evidence: 未运行背压/流水重叠场景；后续实验：连续两笔 CMO/uncache Store 在 writeBack_ready 背压下完成，核对每个 writeBack 的 robIdx/paddr/异常与请求身份。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-UC-MMIO、FC-STA、FC-STD（inferred）；SC-UC-MMIO-STORE、SC-UC-CMO-REQ/RESP（PASS）在单笔/有限流水下验证 writeBack，但未在 writeBack_ready 背压下连续两笔 CMO/uncache Store 或让 VSQ head 在等待中前进，未验证 robIdx 与响应身份不串；缺重叠背压动态证据。下一实验：连续两笔 CMO/uncache Store 在 writeBack_ready 背压下完成，核对每个 writeBack robIdx/paddr/异常与请求身份。
- id: S-DEQ-ERR-1
  source: LsqWrapper/DeqModule.sv
  line: 415
  hypothesis: hasHardwareError/hasAccessFault 只在 toDCache(CMO) resp 路径更新；DeqModule 没有 uncache resp 的 error/nderr 输入，Store
    uncache 错误可能永远无法通过 writeBack exceptionVec_19/7 报告。
  status: unconfirmed
  evidence: 与 design spec OP-05 的 Store 响应字段裁剪一致但缺独立消费者合同；后续实验：对 Store uncache 提供带 error/corrupt 的响应，检查 writeBack/exception
    输出是否预期为 0 或缺失（不能当作通过）。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-UC-REQ、FC-UC-MMIO（inferred）与设计规格 OP-05；DeqModule 实际无 uncache resp error/nderr 输入，Store 分支响应字段被裁剪，独立消费者合同缺失，不能把错误不可见当作通过或确定缺陷；当前 SC-UC-STORE-REQ（PASS）仅核对请求与 pendingstate。下一实验：在取得消费者合同后对 Store uncache 提供 error/nderr 响应，核对可见 writeBack/exception 字段；当前保留 OP-05 观察缺口。
- id: S-SBUF-WRAP-1
  source: LsqWrapper/EnterSbufferQueue.sv
  line: 117
  hypothesis: 2 项 sbuffer 队列的 enq/deq 2-bit 指针 mod4 回绕与同拍 enq+deq 同槽(deqSameCycle)组合时，allocated_0/1 更新与 entries 数据覆盖可能错位，造成空判定或输出槽号错误。
  status: unconfirmed
  evidence: 静态检查了指针相差 1 的不变量；缺动态多拍回绕与同拍争用。后续实验：连续 5 笔以上 sbuffer 写入，混合同拍出队+入队与 ready 背压，逐拍核对 req 数据顺序与 io_empty。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-SBUF（inferred）；SC-SBUF-HANDSHAKE、SC-SBUF-MULTI、SC-SBUF-FLUSH（PASS）只验证 1-2 笔及背压/flush，未连续 5 笔以上跨越 2-bit 指针 mod4 回绕并混合同拍出队+入队同槽；缺回绕与争用动态证据。下一实验：连续 5 笔以上 sbuffer 写入，混合同拍出队+入队与 ready 背压，核对 req 顺序与 io_empty。
- id: S-SBUF-LANE1-1
  source: LsqWrapper/EnterSbufferQueue.sv
  line: 120
  hypothesis: lane1 ready 与 lane0 ready 串联，若 lane0 目标槽被占而 lane1 目标槽空闲（指针偏移/回绕边界），lane1 即使独立有效也可能被阻塞或丢失。
  status: unconfirmed
  evidence: 缺动态反例；后续实验：在仅 lane1 valid 且 lane0 目标槽占用/lane1 空闲的状态下，观察 fromDeqModule_1_ready 与最终入队结果。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-SBUF、FC-STA（inferred）；SC-SBUF-MULTI（PASS）让两笔 Store 分别占用 2 路，但未构造 lane0 目标槽占用而 lane1 槽空闲且仅 lane1 valid 的状态；lane1 被阻滞是否合法缺独立合同。下一实验：在 lane0 槽占用/lane1 空闲时只送 lane1 valid，观察 fromDeqModule_1_ready 与最终入队结果。
- id: S-ARB2-STALL-1
  source: LsqWrapper/FastArbiter_2.sv
  line: 197
  hypothesis: chosenOH 为 valids 的组合函数，在 io_out_ready=0 且 valid=1 期间若其他输入 valid 变化，chosenOH 与输出 payload 会改变，不满足 valid&&!ready
    保持稳定。
  status: unconfirmed
  evidence: 尚未动态运行 TwoLevelRRArbiter_1/uncache 背压场景；后续实验：让 FastArbiter_2 下游 ready=0 并在多拍内改变输入 valid 集合，逐拍采样 out_valid/out_bits
    检查稳定性。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-UC-REQ、FC-UC-MMIO（inferred）；SC-UC-REQ-BACKPRESSURE（PASS）验证单候选时 ready=0 请求保持不变，但未在 ready=0 期间改变多路输入 valid 集合以检查 chosenOH/payload 稳定性。下一实验：让 FastArbiter_2 下游 ready=0 并在多拍内改变输入 valid 集合，逐拍采样 out_valid/out_bits 检查稳定性。
- id: S-ARB2-FAIR-1
  source: LsqWrapper/FastArbiter_2.sv
  line: 228
  hypothesis: pendingMask/rrGrantMask 仅在握手拍更新；多输入持续 valid 且带背压时，rrGrantMask 优先顺序或 pendingMask 可能导致某些输入长期不被选中或重复选中。
  status: unconfirmed
  evidence: 静态推导最低索引优先级与 lower-bit 掩码逻辑看似公平性成立；缺 8 路连续流动态验证。后续实验：8 路持续 valid 并随机 out_ready，统计各输入被授予顺序与次数，比较 round-robin 独立期望。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-UC-REQ（inferred）；SC-UC-ARBITRATION（PASS）验证两分支年龄与平局选择但未覆盖 8 路持续 valid 加随机 out_ready 的轮转公平；缺 round-robin 独立期望对照。下一实验：8 路持续 valid 并随机 out_ready，统计各输入被授予顺序与次数。
- id: S-FWD-RST-1
  source: LsqWrapper/ForwardModule.sv
  line: 8803
  hypothesis: ForwardModule 全部 s0/s1/s2 流水寄存器无 reset（s1Valid_REG/s2Valid 等），reset 在途时前递查询可能保留，reset 释放后仍输出 s2Resp_valid 的幽灵响应。
  status: unconfirmed
  evidence: 未动态运行 reset 场景；后续实验：在合法 s0Req 后 1~2 拍施加 reset，释放后逐拍检查 s2Resp_valid 与 forwardMask。 复核（results/20261226T090039Z-73d7fe86）：关联 FC-FORWARD（inferred）与 SC-RESET-INFLIGHT（deferred）/R-004；SC-FORWARD-HIT/MISS/KILL（PASS）在无 reset 流水上执行，SC-RESET-IDLE/PIPELINE（PASS）未让 ForwardModule 含有效查询时施加 reset 并查幽灵 s2Resp。下一实验：合法 s0Req 后 1~2 拍施加 reset，释放后逐拍检查 s2Resp_valid 与 forwardMask。
- id: S-FWD-KILL-1
  source: LsqWrapper/ForwardModule.sv
  line: 2613
  hypothesis: s1Kill 只在 s1 级屏蔽 s1Valid（s1Valid_REG & ~s1Kill），已进入 s2 的查询不受后续 s1Kill 取消，可能在 kill 拍后仍给出响应。
  status: unconfirmed
  evidence: 已复核当前全量 results/20261226T090039Z-73d7fe86 的 SC-FORWARD-KILL（active，关联 FC-FORWARD=basis inferred）：tests/test_templates_load.py::test_sc_forward_kill 在 s1 拍置 s1Kill=1 并比较 killed_s2Resp_valid_pulse_count=0 及未 kill 对照的 mask/data 后 PASS，只能覆盖 s1 拍 kill 且与 RTL 该级屏蔽一致；该用例未在查询已进入 s2 后补发 s1Kill，也未覆盖多 lane/气泡。要求 FC-FORWARD 为 inferred，缺独立确认与 s2 相位扫描证据，保留 unconfirmed。下一实验：同一合法 Store/查询基础上只在 s2 拍或滞后 s1Kill 置位，补充 s1Kill=0 邻近对照，逐拍核对 s2Resp_valid 与 forwardMask。
- id: S-FWD-PREC-1
  source: LsqWrapper/ForwardModule.sv
  line: 11053
  hypothesis: matchInvalid 表达式 (|(_s2PaddrMatchVec_T_192 & s2OverlapCandidateVec ^ s2VaddrForward)) 把 & 与 ^ 混排，按运算符优先级可能不是期望的按位匹配/无效语义；类似
    addrInvalid 的 XOR+比较链在 waitSqIdx 回绕时可能误判。
  status: unconfirmed
  evidence: 尚无独立 forward 无效语义合同；后续实验：构造对齐/非对齐、跨 16B、waitSqIdx 回绕的 Store/Load 组合，逐字节比对 forwardMask/forwardData/matchInvalid/addrInvalid
    的独立期望。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-FORWARD（inferred）；SC-FORWARD-INVALID（test_sc_forward_invalid PASS）在少量不完整 Store 下验证无假数据，但 invalid 精确分类为 spec/behavior_matrix gap（oracle open），未覆盖对齐/非对齐、跨 16B 与 waitSqIdx 回绕组合；matchInvalid 的 & 与 ^ 优先级表达缺独立语义核对。下一实验：构造上述组合，逐字节比对 forwardMask/Data 与 matchInvalid/addrInvalid/dataInvalid 独立期望。
- id: S-FWD-MASK-1
  source: LsqWrapper/ForwardModule.sv
  line: 2818
  hypothesis: s0ForwardMask 在 sqIdx=0 时 (1<<0)-1=0、sqIdx 较大时依赖 64 位移位，且 s1AgeMaskLow/High 用 s0DifferentFlag 选择上下半区（line 8824）；sqIdx
    双 flag 跳变/回绕时可能把旧/新 Store 的年龄掩码分错半区。
  status: unconfirmed
  evidence: 未动态覆盖 flag 回绕；后续实验：构造 sqIdx 63→0 与 first/second flag 翻转的前递查询，核对命中年龄与 mask 边界。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-FORWARD（inferred）；SC-FORWARD-HIT/MISS（PASS）只用低 sqIdx，未覆盖 sqIdx 63->0 与 first/second flag 翻转下 s0ForwardMask 与 s1AgeMask 上下半区选择；缺年龄掩码边界动态证据。下一实验：构造 sqIdx 63->0 与 first/second flag 翻转的前递查询，核对命中年龄与 mask 边界。
- id: S-SCALA-ASSERT-1
  source: LsqWrapper/LSQWrapper.scala
  line: 341
  hypothesis: 顶层 uncache 双向断言（两分支 resp/idResp 不同时 valid、pendingstate 非 idle 时无响应）未出现在生成 SV，实际设计在外部同时返回 load/store 响应或 idle
    返回响应时无内建失败信号，可能被漏检或行为未定义。
  status: unconfirmed
  evidence: 与 design spec OP-09 一致（断言未保留）；后续实验：由验证环境独立实现这两个性质检查，并对合法/非法响应时序分别观察。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-UC-REQ（inferred）与设计规格 OP-09；生成 SV 中无相应 assertions，SC-UC-SERIAL/RESP_ROUTE（PASS）只驱动顺序响应且未同时置 load/store resp/idResp 或 idle 返回响应；未实现独立性质检查。下一实验：由验证环境独立实现两分支 resp/idResp 不互斥有效与 busy 期间无响应两性质，用合法顺序作正对照并对非法响应时序作协议探针，明确其非正常功能反例。
- id: S-LQ-PERF-1
  source: LsqWrapper/LoadQueue.sv
  line: 1034
  hypothesis: LoadQueue perf0..16/17..24/25/26 两级寄存器无复位且 full_mask 排序为 {RAR,RAW,Replay}；reset 后首两拍输出旧值/X，perf17..24 对 full_mask==0..6/&mask
    的语义与事件定义若不符将误报。
  status: unconfirmed
  evidence: 事件定义缺失（FC-PERF open）；后续实验：reset 后逐拍采样 io_perf_* 验证非零保持，并在已知单事件激励下与按 2 拍延迟的独立计数比较。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-PERF（open，R-005）与 FC-ALLOC-STATUS；SC-PERF-PIPELINE、SC-RESET-PIPELINE（PASS）仅验证 io_perf 寄存不随 mid-cycle 组合变化且不被 reset 异步清零，事件定义与 full_mask 排序语义无独立资料仍缺；未在已知单事件激励下比较两级延迟计数。下一实验：取得事件定义后按 2 拍延迟与独立计数逐事件比较，并覆盖 reset 后保持。
- id: S-RAR-UNREADY-1
  source: LsqWrapper/LoadQueueRAR.sv
  line: 7788
  hypothesis: io_query_x_resp_valid_REG 无条件 <= io_query_x_req_valid，不检查 req_ready/acceptedVec；当 freelist 满（canAllocate=0）使
    req_ready=0 时，保持 valid 的未接受查询仍会周期性地产生 resp_valid 并覆盖 violation mask。
  status: unconfirmed
  evidence: 未运行满 96 项场景；后续实验：填满 RAR 96 槽后对 3 路 query 保持 valid，观察 req_ready=0 时 resp_valid/nuke 是否仍出现，并与合法接受计数对照。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAR-QUERY（inferred）；SC-RAR-QUERY-REVOKE（test_sc_rar_query_revoke PASS）包含 req_ready=0 背压拍，但未填满 96 槽使 canAllocate=0 且保持 3 路 query valid，未观察未接受查询是否仍产生 resp_valid；缺容量/满槽动态证据。下一实验：填满 RAR 96 槽后保持 3 路 query valid，核对 req_ready=0 时 resp_valid/nuke 与合法接受计数。
- id: S-RAR-REVOKE-1
  source: LsqWrapper/LoadQueueRAR.sv
  line: 3995
  hypothesis: revokeLastCycle/LastLastCycle 仅按 lastAllocIndex 回退最近两次分配的索引并用索引相等门控清除；多查询并发/同一拍多次分配或 revoke 与 redirect 交错时可能清除错误的槽或漏清。
  status: unconfirmed
  evidence: 未做多查询交错动态验证；后续实验：连续多拍 3 路查询命中并分别在 next/next+2 拍给 revoke，核对仅对应分配槽的 violation mask 被撤销。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAR-QUERY（inferred）；SC-RAR-QUERY-REVOKE（PASS）覆盖单查询 revoke/背压与 release 匹配，但未构造多拍 3 路并发查询随后分别 next/next+2 拍 revoke 或 revoke 与 redirect 交错；缺多查询相位动态证据。下一实验：连续多拍 3 路查询命中并在不同拍给 revoke，核对仅对应分配槽 violation mask 被撤销。
- id: S-RAR-LQFULL-1
  source: LsqWrapper/LoadQueueRAR.sv
  line: 11918
  hypothesis: io_lqFull 为 7-bit(96-allocated 计数) 而非布尔，若 VirtualLoadQueue 按满标志/剩余数使用口径不一致，可能影响接收门控；计数在 allocated 与 released
    同时变化时可能反映未含 released 的状态。
  status: unconfirmed
  evidence: 需核对 VirtualLoadQueue 输入使用语义；后续实验：在不同已分配/已释放数量下观察 lqFull 数值与是否阻止新 Load 接收。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAR-QUERY、FC-ALLOC-STATUS（inferred）与 R-007；SC-ALLOC-STATUS-PTR/SQFULL（PASS）只观察 Wrapper 公开空满，未检查 RAR io_lqFull 7-bit 计数与 VirtualLoadQueue 接收门控口径，也未在 allocated 与 released 同拍变化时比较 lqFull；缺容量/口径独立合同。下一实验：在不同已分配/已释放数量下观察 lqFull 数值与 Load 接收门控。
- id: S-RAW-QUERY-1
  source: LsqWrapper/LoadQueueRAW.sv
  line: 1095
  hypothesis: needEnqueue_0..2 以 stAddrReadySqPtr 的 XOR/小于比较过滤查询（sqIdx 双 flag+value），在 SQ 指针回绕或 stAddrReadySqPtr 恰好追平/超前时可能错误丢弃或保留
    RAW 条目，导致漏报 rollback。
  status: unconfirmed
  evidence: 未覆盖 sq 指针回绕；后续实验：构造 stAddrReadySqPtr 跨 0/63 回绕及相同标志翻转下的 STA/RAW 查询，核对 RAW 条目接受与后续 nuke rollback/mdpTrain。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY（inferred）；SC-RAW-QUERY-CONFLICT/NOCONFLICT/REVOKE（tests/test_templates_load.py::test_sc_raw_query_* PASS）使用低 sqIdx 与单笔 Store 冲突，未覆盖 stAddrReadySqPtr 跨越 0/63 回绕或追平/超前时查询取舍。下一实验：构造跨 0/63 回绕与 flag 翻转的 STA/RAW 查询，核对 entry 接受与后续 rollback/mdpTrain。
- id: S-RAW-RST-1
  source: LsqWrapper/LoadQueueRAW.sv
  line: 1857
  hypothesis: allRedirect_x_valid 依赖 _rollbackLqWb_x_valid_delay（DelayN_10 无复位）与无复位的 stFtqIdx/Offset/IsRVC 数据管线；reset 在途 STA
    后，响应可能把旧延迟 valid 与旧数据一起输出或在 reset 后出现幽灵 rollback。
  status: unconfirmed
  evidence: 未运行动态 reset；后续实验：STA 后 1~3 拍 reset，逐拍检查 rollback_0/1_valid、mdpTrain_valid 与 st* 字段是否出现幽灵或错配。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY、FC-MDP（inferred）与 SC-RESET-INFLIGHT（deferred）/R-004/R-010；SC-RAW-QUERY-REVOKE（PASS）不施加 reset；SC-RESET-PIPELINE（PASS）只查 perf/mmioBusy 无伪脉冲，未在 STA 后 1~3 拍 reset 检查 rollback/mdpTrain 延迟链幽灵或旧字段。下一实验：STA 后 1~3 拍 reset，逐拍检查 rollback_0/1_valid、mdpTrain_valid 与 st* 字段。
- id: S-RAW-DUAL-1
  source: LsqWrapper/LoadQueueRAW.sv
  line: 19015
  hypothesis: mdpTrain_valid 由 oldestOH_0/1 对两个 rollback 通道二选一，若同一拍两条 store 通道都触发 rollback/mdp 训练，仅最老一条输出 mdpTrain，另一条信息丢失（若合同要求各自训练则为缺陷）；oldestOH
    比较在 robIdx flag/isFormer 平局时固定选 0。
  status: unconfirmed
  evidence: 未构造双通道同时冲突；后续实验：两路 STA 同时触发对同一/不同 Load 的 RAW 冲突，检查 rollback_0/1_valid 与 mdpTrain 数量/身份及 oldest 选择。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY、FC-MDP（inferred）；SC-RAW-QUERY-CONFLICT（PASS）只构造单 Store 冲突，未让两路 STA 同拍触发 rollback/mdpTrain；契约是否要求每路各自训练及 oldestOH flag/isFormer 平局选 0 缺独立确认。下一实验：两路 STA 同时触发对同/不同 Load 的 RAW 冲突，检查 rollback_0/1 与 mdpTrain 数量/身份及最老选择。
- id: S-RAW-DATAVALID-1
  source: LsqWrapper/LoadQueueRAW.sv
  line: 4500
  hypothesis: RAW 条目冲突检查 entryNeedCheck 以 allocated_i & datavalid_i 等门控；若 Load 地址已知但 datavalid 未置位（数据未回）时到达晚 Store，冲突可能被跳过而漏发
    rollback/replay。
  status: unconfirmed
  evidence: 需确认 datavalid 的语义及数据到达/STA 顺序合法性；后续实验：在 Load ldin 与 STD 顺序不同（含 data 未 valid）时施加晚到 STA，比较是否产生应有 rollback。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY、FC-LDIN、FC-MDP（inferred）；SC-RAW-QUERY-CONFLICT/NOCONFLICT（PASS）未构造 Load 地址已知但 dataValid 未置位且晚到 STA 的顺序，dataValid 语义与 ldin/STD 合法顺序缺独立合同。下一实验：在 ldin 与 STD 不同顺序（含 dataValid=0）时施加晚到 STA，比较是否产生应有 rollback。
- id: S-REPLAY-FULLVA-1
  source: LsqWrapper/LoadQueueReplay.sv
  line: 23683
  hypothesis: replay 输出 fullva 由 {14'h0, vaddr[49:0]} 零扩展合成，LoadQueueReplay 未接受/保存原 ldin fullva；当合法 ldin fullva 高位非 0（如 vaddr
    高位/符号扩展）时 replay fullva 与原始负载不一致。
  status: unconfirmed
  evidence: 未运行高位地址 Load replay；后续实验：向 ldin 提供 vaddr[49] 为 1 或 fullva 高位非 0 的可重放 Load，触发 replay 并比较 fullva 与原 ldin 输入。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-REPLAY-OUT（inferred）与 OP-08；SC-REPLAY-HANDSHAKE（原节点 FAIL 为 BUG-001 exceptionVec，合法 control PASS）、SC-REPLAY-BACKPRESSURE/MULTILANE（PASS）中 ldin 的 vaddr/fullva 未覆盖高位，未测试 vaddr[49]=1 或 fullva 高 32 位非零；缺合法高位地址动态证据。下一实验：向 ldin 提供 vaddr[49]=1 或 fullva 高位非零的可重放 Load，触发 replay 并比较 fullva 与原 ldin 输入。
- id: S-REPLAY-SPECIAL-1
  source: LsqWrapper/LoadQueueReplay.sv
  line: 13072
  hypothesis: specialMode 输出受 specialCounter 12-bit、specialModeReg 以及 _borrowAllowed_T(robHeadPtr 与 lastRobHeadPtr 完全相同) 与
    io_robHeadIsLoad 共同门控；ROB head 在请求同拍前进或非 Load head 时可能抑制/延迟合法 specialMode 输出，或计数器残留导致无请求仍置位。
  status: unconfirmed
  evidence: specialMode 合同未确认（设计 spec 中为 open 语义）；后续实验：在 headIsLoad=1、headPtr 静止/移动及 2048 拍窗口边界注入 specialModeRequest，检查 specialMode/replayAllocate
    时序。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-REPLAY-OUT、FC-ALLOC-STATUS（inferred）与设计规格 specialMode open 语义；现有 active replay 场景未驱动 specialModeRequest 或构造 robHeadIsLoad/head ptr 边界 2048 拍窗口；缺 specialMode 独立合同。下一实验：在 headIsLoad=1、headPtr 静止/移动及窗口边界注入 specialModeRequest，检查 specialMode/replayAllocate 时序。
- id: S-REPLAY-COLD-1
  source: LsqWrapper/LoadQueueReplay.sv
  line: 4368
  hypothesis: s1_can_go_0 以 coldCounter_0[3:2] != 2'h3 限制放行（除非 s1_flushed 或已有效）；若持续重放流量使 coldCounter 达到 12 以上且无 flush，s1_oldestSel
    可能停止更新，重放条目长时间不交付。
  status: unconfirmed
  evidence: cold 计数器更新条件未与独立合同核对；后续实验：让 replay 队列持续满载并连续消费，检查每笔在有限窗口内交付及 coldCounter 变化。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-REPLAY-OUT（inferred）；SC-REPLAY-BACKPRESSURE/MULTILANE（PASS）只有少量条目与有限握手，未使 replay 队列持续满载并让 coldCounter 达到 12 以上（[3:2]==3）且无 flush；缺长期流量交付有界性证据。下一实验：持续保持 replay 流量并连续消费，检查每笔有界交付及 coldCounter 变化。
- id: S-REPLAY-CREDIT-1
  source: LsqWrapper/LoadQueueReplay.sv
  line: 20800
  hypothesis: creditUpdate_borrowAllowed 使用多槽 allocated & ~releaseMask & oldestLoadMatch 的 OR，snapshot_valid 仅来自 lastRedirect_next_valid_last_REG，returned
    为 3 lane completedLoads 之和；在 release/redirect 同拍或 LRQ 借位边界可能与独立 credit 账本不一致。
  status: unconfirmed
  evidence: 未建独立 LRQ credit oracle；后续实验：按 LRQ alloc/complete/release/redirect 流逐拍采样 lrqAllocIndex/creditUpdate，与独立 credit/snapshot
    账本对照。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-LRQ-ALLOC（inferred）；SC-LRQ-ALLOC-SINGLE/MULTI、SC-LRQ-CREDIT-BOUNDARY（tests/test_templates_load.py::test_sc_lrq_* PASS）覆盖单/多 lane 分配与 credit 边界但 borrowAllowed 规则仍 open，未在 release/redirect 同拍与 LRQ 借位边界逐拍对照独立 credit 账本。下一实验：按 LRQ alloc/complete/release/redirect 流逐拍采样 lrqAllocIndex/creditUpdate，与独立 credit/snapshot 账本对照。
- id: S-UC-EXCPRIO-1
  source: LsqWrapper/LoadQueueUncache.sv
  line: 7104
  hypothesis: exceptionInfo 的 valid/字段从 16 个 UncacheEntry 中按固定 entry 索引 0..15 优先级选择（低索引优先），不是按 ROB 年龄；多 entry 同时报异常时可能输出年轻事务或漏掉最老异常。
  status: unconfirmed
  evidence: 未构造多异常并发；后续实验：令多个 uncache 请求同拍/相近到达异常，比较 exceptionInfo 身份与 ROB 顺序及每个异常是否最终输出。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-EXC（inferred）；SC-EXC-LOAD、SC-EXC-STORE（test_templates_exception.py::* PASS）只构造单笔异常与无异常对照，未让多个 uncache entry 同时进入异常输出；异常优先级/时机为 SC-EXC-PRIORITY（deferred）与 matrix gap。下一实验：多 uncache 请求相近/同拍到达异常，比较 exceptionInfo 身份与 ROB 顺序及每笔是否输出。
- id: S-UC-WAKEUP-1
  source: LsqWrapper/LoadQueueUncache.sv
  line: 6924
  hypothesis: mmioWakeup/ncWakeup 由 Arbiter16 固定优先级 entry-index 选择；多 entry 同时处于 wakeup 状态时低索引优先且每拍仅授权一条，若某 entry 状态迁移或重复保持可能饥饿或重复唤醒。
  status: unconfirmed
  evidence: 未运行多 entry 同拍 wakeup；后续实验：构造多个 mmio/nc uncache entry 同时进入 wakeup，逐拍采样 mmioWakeup/ncWakeup valid 与 lqIdx，核对授权集合与后续结束时序。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-HINT-WAKE、FC-UC-REQ（inferred）；SC-HINT-RELEASE/LOADWAKEUP/L2/TLB/WAKEUP-LRQ（PASS）只覆盖少量单一在途 Load 的匹配/不匹配，未让多个 UncacheEntry 同拍处于 wakeup 状态；固定优先级饥饿/重复唤醒无动态证据。下一实验：构造多个 mmio/nc entry 同拍进入 wakeup，逐拍采样 mmioWakeup/ncWakeup valid 与 lqIdx 及状态结束。
- id: S-UC-REDIR-1
  source: LsqWrapper/LoadQueueUncache.sv
  line: 3508
  hypothesis: rollback valid 抑制逻辑把 oldestRedirect 与当拍/前两拍 redirect 做 flag XOR + robIdx 大小/level/isFormer 比较；在连续 redirect 或不同
    isFormer 平局时可能错误抑制应有的 nack_rollback 或重复输出。
  status: unconfirmed
  evidence: 复杂年龄比较未动态覆盖；后续实验：在 uncache entry 活跃期连续发多个不同 level/robIdx/isFormer 的 redirect，逐拍检查 nack_rollback valid 与字段去重。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-REDIR、FC-UC-REQ（inferred）；SC-REDIR-PARTIAL/RETIRED_STORE/ALL/CONCURRENT（test_templates_recover.py::test_sc_redir_* PASS）覆盖部分/全部/并发 redirect，但未在 uncache entry 活跃期连续发多个不同 level/robIdx/isFormer 的 redirect 进行 rollback 去重。下一实验：uncache entry 活跃时连续发多个 redirect，逐拍检查 nack_rollback valid 与字段去重。
- id: S-UC-BYPASS-1
  source: LsqWrapper/LoadQueueUncache.sv
  line: 2645
  hypothesis: bypass 响应路径按 entry ncOut/mmioOut 的 lqIdx 与 isNCReplay/isMMIOReplay 匹配，s1RespValid<=respMatch 后一拍 s2RespValid<=s1RespValid
    并锁存 paddr/data/err；若同一 lqIdx 槽被回收复用或多 lane/多 entry 同时匹配，响应可能送到旧请求或丢/重复。
  status: unconfirmed
  evidence: 未运行 lqIdx 复用边界；后续实验：完成 NC/MMIO Load 后立即复用同 lqIdx 发起新 bypass 查询，核对 s1Resp/s2Resp 的 paddr/data/nderr/derr 与请求身份。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-BYPASS、FC-LDIN（inferred）；SC-BYPASS-NC/MMIO/MULTILANE（test_templates_load.py::test_sc_bypass_* PASS）覆盖单/多 lane 与 NC/MMIO 响应，但未在完成 NC/MMIO Load 后立即复用同 lqIdx 发起新 bypass 查询以查旧响应归属。下一实验：完成同槽 Load 后立即复用 lqIdx 发起新查询，核对 s1Resp/s2Resp 的 paddr/data/nderr/derr 与新请求身份。
- id: S-LQMASK-MULTI-1
  source: LsqWrapper/LqMaskModule.sv
  line: 640
  hypothesis: mask 阵列每槽写入把 3 路写使能对应的数据直接按位 OR（无优先级）；若同拍两路或三路写同一槽（如非法/异常 ldin 重复 lqIdx 或 freelist 返回重复槽），写入值被破坏。
  status: unconfirmed
  evidence: 需确认合法生产者是否可能同拍同槽；后续实验：若可构造同拍重复 lqIdx，再观察写入 mask 与后续 RAW/forward 行为。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-LDIN、FC-RAW-QUERY、FC-BYPASS（inferred）；假设依赖上游同拍多 lane 写同一 lqIdx 或 freelist 返回重复槽，该生产者唯一性不是已确认合同且当前场景均使用互异 lqIdx；不能以非法重复探针作为正常功能反例，也未见合法重复场景。下一实验：先取得 ldin/freelist 同拍同槽合法域合同；若合法再构造并比较写入 mask 与后续 RAW/forward。
- id: S-LQMASK-RST-1
  source: LsqWrapper/LqMaskModule.sv
  line: 1405
  hypothesis: data_0..55 无复位而 violationMmask 直接与 io_violationMdata 组合比较全部槽；reset 后/未写槽保留旧/X mask，若上游未正确以 allocated 门控或上电两侧比较可能产生假
    RAW 冲突。
  status: unconfirmed
  evidence: 未做 reset 后立即 STA 的动态实验；后续实验：写 mask 后 reset，立即发起 STA 观察 LoadQueueRAW 是否误报 rollback。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY、FC-LDIN（inferred）与 R-004/R-010；现有 SC-RAW-QUERY-*（PASS）无 reset 在途写 mask，SC-RESET-IDLE/PIPELINE（PASS）未在写 mask 后 reset 并立即 STA 检查是否因旧/X 数据误报 RAW。下一实验：写 mask 后 reset，立即以同/异地址发起 STA 观察 LoadQueueRAW 是否误报 rollback。
- id: S-LQPA-MULTI-1
  source: LsqWrapper/LqPAddrModule.sv
  line: 1570
  hypothesis: paddr tag 阵列同拍多 lane 写同槽按 OR 合并；若上游同拍重复 lqIdx/freelist 重复槽，16-bit 地址 tag 被合并污染，影响 RAR release/violation 比较。
  status: unconfirmed
  evidence: 同 LqmMask 多 lane 同槽合法性待确认；后续实验：构造同拍同槽查询写，比较读回 tag 与输入。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAR-QUERY、FC-LDIN（inferred）；假设依赖同拍多 lane 写同一 lqIdx 或 freelist 重复槽，缺少合法可达性合同；当前 SC-RAR-QUERY-* 均使用互异身份。下一实验：先确认合法生产者唯一性；若合法可达再同拍写同槽，比较读回 tag 与输入。
- id: S-LQPA-RST-1
  source: LsqWrapper/LqPAddrModule.sv
  line: 2367
  hypothesis: data_0..95 无复位而 releaseViolationMmask 对所有槽做 == 比较；reset 后旧 tag 可能与 release/violation paddr 相等，若上方未门控 allocated
    会产生幽灵 RAR 违规。
  status: unconfirmed
  evidence: 未做 reset 后 release 对比动态实验；后续实验：配置已知 tag 后 reset，立即发 release 同地址并检查 RAR 对未分配槽的处理。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAR-QUERY（inferred）与 R-004/R-010；SC-RAR-QUERY-CONTROL/NUKE（PASS）无 reset 流程，SC-RESET-IDLE/PIPELINE（PASS）未在配置已知 tag 后 reset 并发 release 同地址以检查未分配槽是否误报违规。下一实验：配置 tag 后 reset，立即发 release 匹配地址检查 RAR 输出与 allocated 门控。
- id: S-LQPA-ENC-1
  source: LsqWrapper/LqPAddrModule.sv
  line: 615
  hypothesis: writeAddrDec 为 128'h1<<7 位 waddr，但阵列只有 96 槽且 bank slice 到 [95:84]；waddr 96..127 会静默不写，若未来参数或上游索引超出 0..95 未报错。
  status: unconfirmed
  evidence: 正常 freelist 只返回 0..95；后续实验：若出现越界 waddr（非法/参数变化），核对阵列行为与输出。 复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAR-QUERY、FC-ALLOC-STATUS（inferred）与 R-007 容量未确认；正常推断 freelist 返回 0..95 时 waddr 96..127 不可达，仅参数变化或上游越界非法输入可触发；当前 active 场景也未覆盖该边界，且不能把非法越界探针当作正常功能反例。下一实验：先确认 96 槽容量与越界输入合法域合同，再决定是否做参数化/异常索引对照。
- id: S-LQPA1-LINE-1
  source: LsqWrapper/LqPAddrModule_1.sv
  line: 1407
  hypothesis: conflict 比较为高 22 位相等且 (checkLine | 低 2 位相等)；checkLine=1 时忽略地址低 2 位（视为同 line），若 load/store 的 line 语义与 mask/unalign
    不匹配可能漏报或误报 RAW 冲突。
  status: unconfirmed
  evidence: 未逐位核对 checkLine 的产生来源与 line 对齐定义；后续实验：对同 line 不同 word/字节地址及跨 line 的 STA/RAW 查询，检查 violation mask 与预期冲突关系。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY（inferred）；SC-RAW-QUERY-CONFLICT/NOCONFLICT（PASS）使用对齐地址与单一 mask，未覆盖同 line 不同 word/字节与跨 line 且 checkLine=0/1 的对比；checkLine 产生来源与 line 对齐定义缺独立核对。下一实验：对同 line 不同 word/字节及跨 line 地址发 STA/RAW 查询，逐项比较 violation mask 与独立冲突模型。
- id: S-LQPA1-RST-1
  source: LsqWrapper/LqPAddrModule_1.sv
  line: 1407
  hypothesis: data_0..55 无复位而 violationMmask 直接比较全部槽；reset 后旧 24-bit paddr 可能触发误冲突，或与未初始化 X 产生不确定比较。
  status: unconfirmed
  evidence: 未运行动态 reset+STA；后续实验：写 paddr 后 reset，立即用同/异地址 STA 检查 LoadQueueRAW 是否误报或漏报。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-RAW-QUERY（inferred）与 R-004/R-010；现有 SC-RAW-QUERY-*（PASS）无 reset，SC-RESET-IDLE/PIPELINE（PASS）未检查写 paddr 后 reset 再 STA 是否因旧 24-bit tag 误冲突或 X 不确定比较。下一实验：写 paddr 后 reset，立即用同/异地址 STA 检查 LoadQueueRAW 误报或漏报。
- id: S-LQWRAP-PEND-1
  source: LsqWrapper/LsqWrapper.sv
  line: 1516
  hypothesis: pendingstate 在 state1(load)/state2(store) 遇到顶层原始 io_uncache_resp_valid 即回 idle，未检查该响应经 bits.is2lq 路由后是否属于当前
    pending 的一侧；若另一侧（或重复/迟到）响应到达，可能提前释放共享 uncache 仲裁，使新的请求在原请求仍 outstanding 时被接受；state0 同拍 req 握手与 resp_valid 时第一分支优先，响应也被忽略。
  status: unconfirmed
  evidence: 静态分析，未运行；合法触发条件包括两子队列同时有响应、重放/重复响应、或 req 与 resp 同拍。后续实验：构造 pendingstate=1 时注入 is2lq=0 的 resp，及 state0 同时 req 握手+resp，逐拍检查
    state 与请求互斥。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-UC-REQ（inferred）；SC-UC-SERIAL（test_templates_uncache.py::test_sc_uc_serial PASS）在 pending Load 时注入 is2lq=0 的 resp，观察到 pendingstate 清回 idle 且随后 Store 请求可发，说明当前实现确按原始 resp_valid 清除；该用例未检查原 Load 是否仍 outstanding、迟到/重复响应或 state0 同拍 req+resp 的处理，故候选前提部分被实测确认但违约性缺独立合同。下一实验：pending 一侧时注入另一侧/重复/迟到 resp，检查原事务响应是否丢失及新请求互斥，并补 state0 同拍 req+resp 对照。
- id: S-LQWRAP-NC-1
  source: LsqWrapper/LsqWrapper.sv
  line: 1512
  hypothesis: 当 io_uncacheOutstanding=1 且选中请求为 NC 时，pendingstate 保持 0，下一拍即可发第二个未完成 uncache 请求；若外部 uncache 网络可乱序/交错或 idResp
    不携带足够事务编号，响应可能归属错配或同一请求侧并发响应冲突。
  status: out-of-domain
  evidence: 设计是否允许连续 outstanding NC 及响应顺序合同待确认；后续实验：在 uncacheOutstanding=1 下连续发两个 NC 请求并打乱响应顺序/延迟，检查 idResp/resp 的 is2lq 路由与数据完整性。
    复核：承接范围：外部 uncache 网络/代理及上层响应顺序与事务 id 合同；独立依据：设计规格 3.2 明确外部 uncache 代理与内存系统承接真实响应，3.3 第 7 条描述本层 outstanding+NC 请求 fire 后保持 idle 的推断行为，且 SC-UC-OUTSTANDING-NC（test_sc_uc_outstanding_nc PASS）与 LsqWrapper.sv:1512 一致；端口仅有 mid/sid/id 字段。残余：外部网络若允许乱序或 idResp 编号不足须由外部/上层与设计 owner 核对，不在本 DUT 层判违约。
- id: S-LQWRAP-SELECT-1
  source: LsqWrapper/LsqWrapper.sv
  line: 1335
  hypothesis: selectLq 在 load/store robIdx 完全相同且 isFormer 相同时固定为 0（Store 优先），且等待期间无轮转；若 load 与 store 长期保持相同身份/持续有效（如同一 robIdx
    的拆分 uop），load 可能被持续压后，直到 store 被服务或撤销。
  status: unconfirmed
  evidence: 仅有组合年龄比较静态证据；后续实验：令 LoadQueue 与 StoreQueue 同拍持续给出相同 robIdx/isFormer 的 uncache 请求，观察 selectLq 与两侧 ready 长期序列。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-UC-REQ（inferred）；SC-UC-ARBITRATION（test_sc_uc_arbitration PASS）构造 load/store robIdx/isFormer 完全相同的平局，确认首次 Store 获选且 resp 后另一侧在后续轮次服务（tie_other_served=1），覆盖单次平局；但未让两侧长期持续保持相同身份以检查无轮转导致的饥饿上界。下一实验：保持两侧同身份持续有效并连续回 resp，记录 selectLq 与两侧服务间隔，与公平/有界完成独立期望比较。
- id: S-LQWRAP-PERF-1
  source: LsqWrapper/LsqWrapper.sv
  line: 1425
  hypothesis: io_rob_mmioBusy_REG 与 perf_0..38 两级寄存器在 always @(posedge clock) 中无复位；reset 后 io_rob_mmioBusy 可能保持旧值/X，perf 输出也保留复位前采样值，若外部用
    mmioBusy 做同拍门控会看到一周期滞后/不确定状态。
  status: unconfirmed
  evidence: 未运行动态 reset；后续实验：在已知 mmioBusy/perf 非零后施加 reset，释放后逐拍采样 io_rob_mmioBusy 与 io_perf_* 并和独立计数对照。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-ALLOC-STATUS、FC-PERF（open）与 OP-06/R-004/R-005；SC-ALLOC-STATUS-MMIOBUSY（PASS）确认 io_rob_mmioBusy 寄存且不因 reset 异步清零；SC-RESET-PIPELINE/SC-PERF-PIPELINE（PASS）确认 io_perf 39 路无组合跟随、reset 不清零且保留旧值，因此候选描述的保持行为已被观察到，但 reset 后期望值/下游门控合同仍 open。下一实验：取得 reset/startup 与事件定义合同后，在已知非零活动后 reset 并逐拍对 perf/mmioBusy 与独立期望比较，确认陈旧值是否允许。
- id: S-MEM-UNCACHE-1
  source: LsqWrapper/MemBlock.scala
  line: 1137
  hypothesis: uncache 响应/idResp 与 lsq 的连接由 uncacheWriteOutstandingEnable 全局分流：enable=1 时无条件直连 lsq，enable=0 时仅 state==s_scalar_uncache
    才连接；uncacheState 进入 scalar/vector 还依赖 uncacheReq.fire 与 lsq.uncache.req.valid。若 enable 在事务中途切换、或响应在状态切换边界到达，lsq 可能看到/丢失未被其请求匹配的响应，或
    s_scalar 握手与状态机不同步。
  status: out-of-domain
  evidence: 需结合 uncache 模块协议与 CSR enable 切换合法性；后续实验：在 idle/req/resp 不同拍翻转 uncacheWriteOutstandingEnable，检查 lsq 接受响应与 uncacheState
    是否一致。
    复核：承接范围：MemBlock 集成层（LsqWrapper 外围/上层）uncacheWriteOutstandingEnable 与 uncache 状态连接；独立依据：本轮 55 个盘点项含 2 个 .scala，但 LsqWrapper/filelist.f 与 manifest 构建输入只编译 53 个 .sv，LsqWrapper.sv 仅实例化 LoadQueue/StoreQueue（设计规格 1.1/2.3），MemBlock.scala 不在本轮 Verilator 构建中，CSR enable 与 MemBlock uncache 状态不在本 DUT 端口。残余：需在编译 MemBlock 的上层集成或设计 owner 侧在 idle/req/resp 不同拍翻转 enable 核对响应连接。
- id: S-MEM-VIOL-1
  source: LsqWrapper/MemBlock.scala
  line: 591
  hypothesis: memoryViolation 仅由 SelectOldest 在 newLoadUnits.rollback、lsq.nack_rollback、lsq.nuke_rollback 中选出最老一条；同拍多个 rollback
    时只上报一条，且 isOlder 用 robIdx.isBeforeSlot 与 flushItself 平局裁决，可能把另一个需要回滚的 Load 或不同 flush/replay 语义的请求延后或丢失。
  status: out-of-domain
  evidence: 是否要求每拍所有 rollback 都上报取决于 ROB 接口合同；后续实验：同拍注入两条不同 robIdx/同 robIdx 的 nack+nuke rollback，比较撤销集合与 ROB 收到的 memoryViolation
    数量/身份。
    复核：承接范围：MemBlock 到 ROB 的 memoryViolation/SelectOldest 集成接口；独立依据：本轮 55 个盘点项含 2 个 .scala，LsqWrapper/filelist.f 与 manifest 只编译 53 个 .sv，LsqWrapper.sv 仅实例化 LoadQueue/StoreQueue（设计规格 1.1/2.3）且顶层无 memoryViolation 端口，MemBlock.scala 不参与本轮构建。残余：需在 MemBlock/ROB 上层集成或设计 owner 侧同拍注入多条 nack/nuke rollback 核对上报集合与平局。
- id: S-MEM-FLUSH-1
  source: LsqWrapper/MemBlock.scala
  line: 1197
  hypothesis: sbuffer flush 由 fenceFlush/atomicsFlush/cmoFlush 三者 OR 后经 RegNext 驱动且只断言三者不同时有效；任意两源同拍同时有效（如 fence+cmo 或 atomics+cmo）会被合并为一次 flush，isCmo 仅跟随 cmoFlush，可能丢失另一源的 flush 语义/顺序。
  status: out-of-domain
  evidence: 承接范围：MemBlock 集成层（LsqWrapper 的外围/上层）。独立依据：本轮 input_inventory.json 的 55 个盘点项含 2 个 .scala，但 LsqWrapper/filelist.f 与 manifest 构建输入只编译 53 个 .sv；LsqWrapper.sv 只实例化 LoadQueue/StoreQueue（设计规格 1.1/2.3），MemBlock.scala 不参与本轮 Verilator 构建，fenceFlush/atomicsFlush/cmoFlush 与 io.mem_to_ooo 不在本 DUT 端口上，本层无法驱动或观察。残余不由本标签消除：需在编译 MemBlock 的上层集成或设计 owner 侧核对多源同时 flush 与 isCmo 合同。
- id: S-MEM-SBEMPTY-1
  source: LsqWrapper/MemBlock.scala
  line: 1193
  hypothesis: io.mem_to_ooo.sbIsEmpty := RegNext(stIsEmpty) 生成无复位寄存器，reset 后首拍输出为旧值/X；stIsEmpty 仅在 sbuffer/uncache flush.empty
    组合后寄存，reset 释放瞬间可能误导下游认为 sbuffer 已空。
  status: out-of-domain
  evidence: 无动态 reset 实验；后续实验：reset 释放后逐拍采样 sbIsEmpty 与 sbuffer/uncache 真实空态，验证首拍差异。
    复核：承接范围：MemBlock 到 OOO 的 sbIsEmpty 接口；独立依据：本轮 55 个盘点项含 2 个 .scala，LsqWrapper/filelist.f 与 manifest 只编译 53 个 .sv，LsqWrapper.sv 仅实例化 LoadQueue/StoreQueue（设计规格 1.1/2.3）且顶层无 io.mem_to_ooo.sbIsEmpty 端口。残余：需在 MemBlock/OOO 上层集成或设计 owner 侧于 reset 释放后逐拍核对 sbIsEmpty 与 sbuffer/uncache 空态。
- id: S-PSQ-FULL-1
  source: LsqWrapper/PhysicalStoreQueue.sv
  line: 15935
  hypothesis: io_full = allowEnqueue_REG > 8'h80，使用严格大于阈值且 allowEnqueue_REG 为上一拍 virtualValidCount 的寄存值；在计数刚好 128 或首次到达 128
    的拍 full 仍可能为 0，导致上层多接收一条或延迟看到满，若容量/阈值确为 128 存在 off-by-one 或寄存器滞后。
  status: unconfirmed
  evidence: 需确认 VirtualStoreQueue 容量与上层 Enq 是否仅依据 io_full 停止；后续实验：将虚拟占用推至 127/128/129 边界并保持入队请求，检查 io_full 时序与是否溢出。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-ALLOC-STATUS（inferred）与 R-007 容量未确认；SC-ALLOC-STATUS-SQFULL（test_sc_alloc_status_sqfull PASS）覆盖 0/1/边界/排空观察但文档明确精确容量作为独立 gap，未推到 127/128/129 阈值并验证 io_full 与接收门控。下一实验：在容量合同确认后推虚拟占用至 127/128/129 边界并保持 enq，检查 io_full 时序与是否溢出。
- id: S-PSQ-NORST-1
  source: LsqWrapper/PhysicalStoreQueue.sv
  line: 4612
  hypothesis: dataEntries_0..63 的 size/vaddr/paddrHigh/byteMask/data/memoryType/cboType/isHyper 所在 always @(posedge clock)
    无复位，而 ctrlEntries 异步复位清零；reset 后未写槽保留 X/旧 memoryType 等，若转发/Deq/Wakeup 路径或调试读未完全由 ctrlEntries 门控可能暴露陈旧或 X 数据并误判 NC/MMIO
    类型。
  status: unconfirmed
  evidence: 未运行 reset 后直接读/转发实验；后续实验：写入若干 store 后 reset，再以同 sqIdx 启动新事务或查询 forwarding，检查 ctrl 未置位前是否出现 X/旧数据。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-STA、FC-STD、FC-FORWARD、FC-REDIR（inferred）与 R-004/R-010；现有 SC-REDIR/PARTIAL 与 SC-FORWARD-*（PASS）未在写入 Store 后 reset 再以同 sqIdx 启动新事务或查询 forwarding 检查陈旧/X 数据暴露。下一实验：写入若干 Store 后 reset，保持 ctrl 未置位前检查 forwarding/Deq 输出是否出现 X/旧数据。
- id: S-PSQ-REDIR-1
  source: LsqWrapper/PhysicalStoreQueue.sv
  line: 2530
  hypothesis: redirectNeedClean 与 needCancel_0..63 基于 virtualStoreQueueRedirect_next_r 快照与当前 deqPtrExt_0_value/物理范围比较；该快照仅在输入端口与寄存器不同时更新，若连续两拍
    redirectPtr 改变、同拍 deqPtr 前进或 redirect 正在被消费，范围比较可能用旧 redirect 指针，导致漏取消/误取消某个物理槽。
  status: unconfirmed
  evidence: 快照寄存与 needCancel 的时序组合复杂，未动态覆盖；后续实验：在 deq 握手同拍或下一拍切换 redirectPtr，逐槽检查 needCancel_0..63 与 addrReady/dataReady 向量。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-REDIR（inferred）；SC-REDIR-PARTIAL/RETIRED_STORE/ALL/CONCURRENT（PASS）覆盖常规 redirect 与并发 enq/ldin/STA，但未在 deq 握手同拍或相邻拍切换 redirectPtr 并逐槽检查 needCancel_0..63 与 addrReady/dataReady；缺快照时序动态证据。下一实验：逐槽核对 redirectPtr 变化同拍/下一拍 needCancel 与物理范围。
- id: S-PSQ-PORT-1
  source: LsqWrapper/PhysicalStoreQueue.sv
  line: 4612
  hypothesis: dataEntries_i 的 size/vaddr/paddrHigh/byteMask 写入对 storeAddrIn_1 优先于 _0（_GEN_23 vs _GEN_20），data 写入也由 storeDataIn_1
    优先；若两路同拍命中同一 sqIdx，地址与数据可能来自不同 lane 或被后写覆盖，ctrlEntries 更新却按两路组合生成，出现字段错配。
  status: unconfirmed
  evidence: 需确认上游是否保证两 lane sqIdx 不同；后续实验：同拍向 same sqIdx 从 lane0/lane1 提供不同 addr/data，检查 dataEntries 与 ctrlEntries 最终值及后续
    Deq 写回。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-STA、FC-STD（inferred）；假设需两路同拍命中同一 sqIdx，属上游身份合法域待确认项；当前 SC-STD-MULTILANE/IDENTITY 与 SC-STA-S2-PAIR（PASS）都用互异身份，未构造同 sqIdx 双 lane。下一实验：先确认上游是否允许同拍同 sqIdx 两路写；若合法再比较 dataEntries 与 ctrlEntries 最终值及后续 Deq 写回。
- id: S-PSQ-EMPTY-1
  source: LsqWrapper/PhysicalStoreQueue.sv
  line: 15934
  hypothesis: io_empty 为 deqPtrExt_0 同时等于 commitPtrExt_0 与 virtualStoreQueueRetiredPtr_next_r 快照；retired 快照为无复位寄存且仅在输入变化时更新，reset/commit
    或 deq 跨越回绕边界时，空判定可能因快照滞后一拍而短暂误报非空或空。
  status: unconfirmed
  evidence: 未见独立 empty 合同；后续实验：连续 enqueue/deq/commit/retire 跨越 64/256 回绕，逐拍比对 io_empty 与内部 alloc/valid 状态。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-ALLOC-STATUS、FC-REDIR（inferred）与 R-007；SC-ALLOC-STATUS-PTR/SQFULL（PASS）验证低占用下 sqEmpty/sqFull 与排空，但未跨 64/256 回绕连续 enqueue/deq/commit/retire 检查 retired 快照滞后。下一实验：连续 enqueue/deq/commit/retire 跨 64/256 边界，逐拍比对 io_empty 与内部/外部提交状态。
- id: S-PIPEREG-RST-1
  source: LsqWrapper/PipelineRegModule.sv
  line: 99
  hypothesis: io_out_bits_r_* 数据寄存器无 reset，仅 pipeline_reg_valid 异步复位；reset 期间或复位后首个 invalid 周期输出数据保持旧值/X，若下游未严格以 io_out_valid
    门控或使用数据做组合判定，可能采样到陈旧 robIdx/addr/vaddr/data。
  status: unconfirmed
  evidence: 未运行动态 reset；后续实验：在流水含有效事务时 reset，释放后观察 valid=0 期间输出字段并检查下游门控。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-STA、FC-SBUF（inferred）与 SC-RESET-INFLIGHT（deferred）/R-004；SC-RESET-IDLE/PIPELINE（PASS）未在 PipelineRegModule 含有效事务时施加 reset 并观察 valid=0 周期输出保持及下游门控。下一实验：流水含有效事务时 reset，释放后检查 io_out_valid 门控下字段是否陈旧/被消费。
- id: S-SQ-PERF-1
  source: LsqWrapper/StoreQueue.sv
  line: 628
  hypothesis: StoreQueue 的 io_perf_0..11 两级移位寄存器（REG 与 REG_1）在 always @(posedge clock) 中无复位；reset 后输出保留复位前计数/随机值两拍，perf 语义若被验证/性能模块使用会出现非零假事件。
  status: unconfirmed
  evidence: 事件定义未独立确认；后续实验：产生已知 store 事件后 reset，逐拍采样 io_perf_* 验证保持值并和 2 拍延迟的独立事件对齐。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-PERF（open，R-005）；SC-PERF-PIPELINE 与 SC-RESET-PIPELINE（PASS）验证 39 个 perf 输出的寄存/无异步清零/保持属性，但 StoreQueue perf0..11 事件定义与两级相位无独立资料；未验证具体 store 事件计数。下一实验：取得事件定义后产生已知 Store 事件并 reset，逐拍采样与 2 拍延迟独立计数比较并核对保持值。
- id: S-SQ-EMPTY-1
  source: LsqWrapper/StoreQueue.sv
  line: 1266
  hypothesis: io_sqEmpty = virtualStoreQueue.empty & physicalQueue.empty；子模块 empty 各自依赖内部指针/快照（physical 还比较 retired 快照），两者对同一
    enq/deq 事件的可见拍可能不同，可能导致 sqEmpty 短时为真/假，影响 sbuffer/ROB 调度。
  status: unconfirmed
  evidence: 跨模块时序未动态核对；后续实验：连续 enqueue/deq+redirect，逐拍比对 virtual.empty、physical.empty、sqEmpty 与外部提交状态。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-ALLOC-STATUS（inferred）；SC-ALLOC-STATUS-PTR/SQFULL（PASS）覆盖常规分配/完成/排空下 io_sqEmpty/io_sqFull，但未连续 enqueue/deq+redirect 跨快照比较 virtual.empty 与 physical.empty 的可见拍差。下一实验：连续 enqueue/deq+redirect，逐拍比对两子模块空态与 sqEmpty。
- id: S-TWOARB-FAIR-1
  source: LsqWrapper/TwoLevelRRArbiter_1.sv
  line: 251
  hypothesis: 'selLow 仅在单侧或双侧 valid 握手时按 finalSelLow ? ~high_valid : low_valid 更新：单侧低半区 valid 握手后 selLow<=1，若下一拍双侧同时 valid
    仍先选低半区再切高，高半区最多等待额外一拍；reset 初值 0 使高半区初始优先，可能存在固定偏置/长等待。'
  status: unconfirmed
  evidence: 静态推导；后续实验：持续双侧 valid 与先单侧后双侧交替，记录各输入 grant 序列和最大等待拍数，核对是否满足公平性要求。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-UC-REQ（inferred）；SC-UC-ARBITRATION（PASS）只覆盖少量两分支请求年龄/平局，未持续双侧 valid 或先单侧后双侧交替记录各输入 grant 序列与最大等待拍；缺轮转公平独立要求。下一实验：持续双侧 valid 与交替节奏下统计 grant 序列和最大等待。
- id: S-TWOARB-READY-1
  source: LsqWrapper/TwoLevelRRArbiter_1.sv
  line: 243
  hypothesis: finalSelLow 组合依赖 low/high 两个子仲裁的 io_out_valid，再由它门控子仲裁 io_out_ready；若子仲裁输出 valid/payload 依赖 ready（FastArbiter_2
    内部）或下游 ready 与 valid 形成跨半区组合回路，背压时可能出现 valid-ready 依赖/数据不稳定。
  status: unconfirmed
  evidence: 已核对 FastArbiter_2 的 ready 门控方式但未动态扫描背压；后续实验：随机拉低/拉高 io_out_ready 并在双侧请求切换时监控输出 payload 稳定性与 ready 路径。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-UC-REQ（inferred）；SC-UC-REQ-BACKPRESSURE（PASS）验证 ready=0 请求保持，但未在双侧请求切换且 out_ready 随机变化时检查 TwoLevelRRArbiter_1 跨半区 valid-ready 依赖与输出稳定性。下一实验：随机拉低/拉高 out_ready 并在双侧请求切换时监控输出 payload 与 valid 稳定性和组合回路。
- id: S-UNALIGN-DUAL-1
  source: LsqWrapper/UnalignQueue.sv
  line: 107
  hypothesis: canEnq_0 与 canEnq_1 可同拍同时为 1（两输入 sqIdx 都等于 addrReadyPtr），doEnq 仅为单 bit，写入的 doEnqReq_paddr/sqIdx 把两 lane 字段直接
    OR，且 enqPtr 只前进 1；若两个请求代表不同 store 或同一 store 的两半，可能只保存一项并混合两路字段。
  status: unconfirmed
  evidence: 需确认 unalignQueueReq 两 lane 是否保证 sqIdx 不同或每次仅一 lane 有效；后续实验：同拍给两 lane 相同 sqIdx 不同 paddr，检查 ready 都拉高、写入槽内容及 deq
    输出。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-STA（inferred）；SC-STA-UQ（test_sc_sta_uq PASS）只验证单 lane UQ 握手与背压，未让两 lane 同拍 sqIdx 相同且 paddr 不同；两 lane 是否可同 sqIdx 属上游合法域待确认。下一实验：先确认 unalignQueueReq 双 lane 身份合同；若合法再同拍给相同 sqIdx 不同 paddr，检查 ready、写入槽内容与 deq 输出。
- id: S-UNALIGN-REDIR-1
  source: LsqWrapper/UnalignQueue.sv
  line: 112
  hypothesis: needCancel_0/1 以 entries sqIdx 的 first_flag XOR 与 7-bit 比较 >= 判断取消，且 redirect 时 enqPtr 用 2-(needCancel 数) 回退并对
    bit1 取反；在 redirect 与 doEnq/deq 同拍、或回绕边界 cancel 计数与 enqPtr 偏移不一致时，可能只取消部分项或指针回到错误槽。
  status: unconfirmed
  evidence: 未动态覆盖 redirect 与 enq/deq 并发；后续实验：在入队同拍/出队同拍/指针 2->3->0 回绕处施加不同 redirectPtr，核对 allocated/输出的取消集合和 enqPtr。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-STA、FC-REDIR（inferred）；SC-STA-UQ（PASS）与 SC-REDIR-*（PASS）未在入队同拍/出队同拍/指针 2->3->0 回绕处施加不同 redirectPtr 验证取消集合与 enqPtr 回退。下一实验：构造这些并发并逐拍核对 allocated/输出取消集合与 enqPtr。
- id: S-UNALIGN-RST-1
  source: LsqWrapper/UnalignQueue.sv
  line: 148
  hypothesis: entries_0/1 的 paddrHigh/sqIdx 数据寄存器在 always @(posedge clock) 无复位，allocated 复位清零；reset 后即使 allocated=0，io_forwardEntries_*
    与 io_toDeqModule_bits 仍直接输出旧/X 数据，若消费方未用 forwardValid/valid 严格门控可能采样错误地址。
  status: unconfirmed
  evidence: 未运行 reset 后输出检查；后续实验：写入 entries 后 reset，观察 allocated=0 期间 io_forwardEntries/io_toDeqModule_bits 是否保留旧值及下游门控行为。
    复核：复核（results/20261226T090039Z-73d7fe86）：关联 FC-STA（inferred）与 SC-RESET-INFLIGHT（deferred）/R-004；SC-RESET-IDLE/PIPELINE（PASS）未在写入 entries 后 reset 并观察 allocated=0 期间 io_forwardEntries/io_toDeqModule_bits 是否保留旧值及下游门控。下一实验：写入 entries 后 reset，逐拍采样输出与 forwardValid/valid 门控。
- id: S-UNCENT0-WAKE-1
  source: LsqWrapper/UncacheEntry.sv
  line: 278
  hypothesis: entry0 没有 mmioWakeup/ncWakeup ready 端口，state3→4 仅由 io_mmioWakeup_valid_0 | io_ncWakeup_valid_0 组合触发；若仲裁器/上游
    wakeup 消费者未实际接受该拍唤醒（或需反压），entry0 会照常进入 state4 并撤销唤醒请求，导致唤醒丢失或绕过握手。
  status: unconfirmed
  evidence: 依赖 Arbiter16 固定优先级且无 out_ready 的假设，未见显式合同；后续实验：在 wakeup 消费端忙/不匹配时置 entry0 到 state3，检查是否仍直接进 state4 且后续 ACK/写回是否卡住。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：关联 FC-UC-REQ、FC-UC-MMIO（inferred）；当前生成 UncacheEntry.sv 的 entry0 无 mmioWakeup/ncWakeup ready 端口且 state3->4 仅由 io_mmioWakeup_valid_0|io_ncWakeup_valid_0（line 278），SC-UC-MMIO-STORE/CMO-REQ/RESP（PASS）覆盖单 entry 流程，未在消费端忙/不匹配时让 entry0 停 state3 检查是否仍进 state4；缺 wakeup 接受语义独立合同。下一实验：消费端忙/不匹配时置 entry0 state3，核对 state、ACK/写回是否卡住。
- id: S-UNCENT-NCORDER-1
  source: LsqWrapper/UncacheEntry.sv
  line: 254
  hypothesis: state0→1 条件中 req_nc 直接 OR 为真，NC 请求不等待 robIdx 与 pendingPtr_next_r 的年龄/顺序比较；若 NC 请求（尤其带异常或与 MMIO 交错）本应先按 ROB pending
    顺序处理，可能提前发射并阻塞/乱序。
  status: unconfirmed
  evidence: 需确认 NC 是否允许绕序及 uncacheOutstanding 语义；后续实验：在 pendingPtr 落后于 NC req robIdx 时发 NC 请求，观察 state1/2 发射时机及后续写回顺序。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：关联 FC-UC-REQ（inferred）；静态已确认 UncacheEntry.sv:258-262 中 req_nc 直接 OR 使 state0->1 不等 pendingPtr 比较（pendingPtr_next_r 为 io_rob_pendingPtr 寄存），但 NC 是否允许绕序无独立合同；SC-UC-ARBITRATION/SERIAL/OUTSTANDING_NC（PASS）用有限 pendingPtr/单请求，未构造 pendingPtr 落后于 NC robIdx 并与其他 entry 交错的顺序测试。下一实验：pendingPtr 落后于 NC req robIdx 时发 NC 并与更老 MMIO 交错，观察请求与写回顺序。
- id: S-UNCENT-MASK-1
  source: LsqWrapper/UncacheEntry.sv
  line: 470
  hypothesis: io_uncache_req_bits_mask 仅按 req_paddr[3] 选择 req_mask[15:8] 或 req_mask[7:0]，未使用请求 size、paddr[2:0] 对齐或跨 8B 信息；对非
    8B 对齐/跨边界 uncache 访问可能输出错误字节选通或丢失另一半 mask。
  status: unconfirmed
  evidence: 需核对 uncache 访问粒度合同（是否总是 8B 内对齐）；后续实验：用不同 paddr[3:0] 与 mask 的 NC/MMIO 请求，检查输出 mask 及外部内存字节写。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：关联 FC-UC-REQ（inferred）；静态确认 mask 仅按 req_paddr[3] 选择高/低 8 位，未使用 size/paddr[2:0]；SC-UC-LOAD-REQ/STORE-REQ（PASS）只覆盖有限对齐/单拍，未扫描 paddr[3:0] 与 mask；uncache 访问粒度合同未确认。下一实验：以不同 paddr[3:0]/size/mask 发合法 NC/MMIO 请求，比较输出 mask 与独立字节选通期望。
- id: S-UNCENT-FLUSH-1
  source: LsqWrapper/UncacheEntry.sv
  line: 207
  hypothesis: flush 在 state2 只有 io_uncache_resp_valid & (needFlush|needFlushReg) 才成立，而 needFlush 使用当前 redirect 的 robIdx 比较；若
    redirect 在响应前一拍到来但状态/needFlushReg 与 resp_valid 不同拍，或同一 robIdx 不同 isFormer 平局时，可能延迟/误判 flush，使应答数据或异常仍被接收。
  status: unconfirmed
  evidence: 未做 redirect 各状态相位扫描；后续实验：在 state0/1/2/3/4 各拍给匹配/不匹配 level/robIdx/isFormer 的 redirect（含短脉冲），检查 flush、state 与 exception/data
    输出。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：关联 FC-REDIR、FC-UC-REQ（inferred）；SC-REDIR-*（PASS）未在 uncache entry state0/1/2/3/4 各拍注入匹配/不匹配 redirect 并比较 needFlush/needFlushReg/flush 时序；SC-UC-* 未交错 redirect。下一实验：对 state0..4 各拍给匹配/不匹配 level/robIdx/isFormer 的 redirect（含短脉冲），检查 flush、state 与 exception/data 输出。
- id: S-UNCENT1-WAKE-1
  source: LsqWrapper/UncacheEntry_1.sv
  line: 280
  hypothesis: state3→4 使用 `(mmioWakeup_ready & mmioWakeup_valid_0) | (ncWakeup_ready & ncWakeup_valid_0)`；若 req_mmio 与 req_nc
    非互斥或另一通道 ready 在错误拍为高，可能因错误通道 ready 进入 state4；反之若仲裁输出 valid 但对应 ready 未保持，状态停留 state3 并持续输出 wakeup。
  status: unconfirmed
  evidence: 需核对 req_mmio/req_nc 互斥及 Arbiter ready 语义；后续实验：构造双通道 wakeup 与 ready 交叉/延迟场景，逐拍检查 state3→4 条件与实际授权通道。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核生成 UncacheEntry_1.sv:280 state3->4 为 (mmio_ready & valid_0)|(nc_ready & valid_0)；关联 FC-UC-REQ/FC-UC-MMIO（inferred）；SC-UC-MMIO-STORE/CMO-*（PASS）未构造双通道 wakeup 交叉或 ready 延迟让 entry1 与其他 entry 同拍 state3。下一实验：构造双通道 wakeup 与 ready 交叉/延迟及多 entry 竞争，逐拍检查 state 迁移与授权通道。
- id: S-UNCENT1-SLAVE-1
  source: LsqWrapper/UncacheEntry_1.sv
  line: 182
  hypothesis: slaveAck = req_valid & io_uncache_idResp_valid & mid==7'h1，仅凭 mid 常量匹配，不检查 idResp 是否属于当前事务或请求的 slave 事务；若前一笔
    idResp 迟到/重复而新请求仍处于 req_valid，会被误接受并锁存旧 sid、提前清除 slaveAccept/推进状态。
  status: unconfirmed
  evidence: 未见事务级 id 合同；后续实验：在 entry1 新请求 req_valid 期间注入一次 mid=1 的迟到/重复 idResp，检查 slaveAccept/slaveId 与状态是否被错误更新。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核 LoadQueueUncache.sv:3869..6314 的 entries_0..15 idResp mid 比较依次为 7'h0..7'hF，与 UncacheEntry_1.sv mid==7'h1 对应，排除实例映射错位部分；关联 FC-UC-REQ（inferred）；SC-UC-RESP-ROUTE（test_sc_uc_resp_route PASS）只注入 mid=0 的正确/错误 is2lq idResp，未在 entry1 req_valid 时注入同 mid=1 迟到/重复 idResp。下一实验：保持 entry1 req_valid，注入 mid=1 迟到/重复 idResp 与其余 mid 0..15，检查 slaveAccept/slaveId 与状态仅正确事务更新。
- id: S-UNCENT1-NCORDER-1
  source: LsqWrapper/UncacheEntry_1.sv
  line: 256
  hypothesis: 与 entry0 相同，state0→1 对 req_nc 直接放行，不等待 robIdx 与 pendingPtr_next_r 比较；若 NC 请求应受 pendingPtr 顺序约束，entry1 的 NC 可能早于更老
    MMIO/NC 发射，造成 uncache 响应/异常顺序异常。
  status: unconfirmed
  evidence: 需确认上游对 NC 的顺序要求；后续实验：entry1 发 NC 且 robIdx 新于 pendingPtr，同时另一个 entry 有更老 MMIO，观察共享 uncache 请求顺序与写回。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_1.sv:256 state0->1 对 req_nc 直接放行，与本文件 entry0 同构；关联 FC-UC-REQ（inferred）；NC 顺序合同未确认；SC-UC-*（PASS）未构造 entry1 NC 新于 pendingPtr 且与其他更老 MMIO/NC entry 交错。下一实验：entry1 发 NC 且 robIdx 新于 pendingPtr，同存更老 MMIO entry，观察共享 uncache 请求与写回顺序。
- id: S-UNCENT10-MID-1
  source: LsqWrapper/UncacheEntry_10.sv
  line: 182
  hypothesis: entry10 的 slaveAck mid 常量为 7'hA，与 entry1/entry0 同构；若父级 16 个 UncacheEntry 实例的 mid 映射不是按 entry 索引一一对应（例如 _10 实际接第
    10 个槽但 mid 路由表不同），idResp 会被错误 entry 接收，或两个 entry 共享同一 mid。
  status: unconfirmed
  evidence: 仅静态比对 entry10 文件与 entry1；需全文核对 LoadQueueUncache 中 16 个实例的 mid 参数/端口连接。后续实验：向每个 mid 0..15 注入 idResp，检查唯一被接受的 entry
    与 slaveId 更新。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核 LoadQueueUncache.sv:5499 起 entries_10 的 idResp mid 比较与 UncacheEntry_10.sv mid==7'hA 一致，全 16 entry mid 0..F 映射一致，排除实例映射错位；关联 FC-UC-REQ（inferred）；SC-UC-RESP-ROUTE（PASS）只注入 mid=0，未对 mid=0xA 做迟到/重复 idResp 注入与全部 mid 唯一接受检查。下一实验：向每个 mid 0..15 注入 idResp，确认仅对应 entry 接受并核对 slaveId/状态。
- id: S-UNCENT10-WAKE-1
  source: LsqWrapper/UncacheEntry_10.sv
  line: 280
  hypothesis: entry10 的 state3→4 同样依赖 `(mmioWakeup_ready & valid) | (ncWakeup_ready & valid)`；在 entry10 与其他 entry 同拍竞争 Arbiter16
    固定优先级时，若 ready 组合与仲裁授权同拍不一致，可能错误进入 state4 或长期滞留 state3 重复请求唤醒。
  status: unconfirmed
  evidence: 未动态覆盖多 entry 同拍唤醒；后续实验：让 entry0/entry1/entry10 同时停在 state3 并变化 ready，逐拍检查各 entry state 与 wakeup 授权/撤销。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_10.sv:280 与 entry1 同构为 (mmio_ready & valid)|(nc_ready & valid)；关联 FC-UC-REQ/FC-UC-MMIO（inferred）；SC-UC-*（PASS）未让 entry10 与其他 entry 同拍停在 state3 并变化 ready 检查授权一致。下一实验：让 entry0/entry1/entry10 同拍停 state3 并变化 ready，逐拍检查各 entry state 与 wakeup 授权/撤销。
- id: S-UNCENT10-FLUSH-1
  source: LsqWrapper/UncacheEntry_10.sv
  line: 189
  hypothesis: entry10 的 needFlush 由 redirect level/robIdx flag/value/isFormer 的复合表达式生成，且 flush 在 state3/4 分别依赖 needFlush|needFlushReg；若
    redirect 与 resp/writeback 同拍或 isFormer 平局，可能未及时 flush，继续输出旧 data/exception 或错误清除 needFlushReg。
  status: unconfirmed
  evidence: 未做 entry10 的全状态 redirect 相位扫描；后续实验：在 state2/3/4 各拍注入匹配 entry10 robIdx 的 redirect（含 level/isFormer 变化），检查 flush、exception_valid
    与 state 返回。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_10.sv:189 needFlush 与 entry0 同构为 redirect level/robIdx 复合条件；关联 FC-REDIR、FC-UC-REQ（inferred）；SC-REDIR-*（PASS）未在 entry10 state2/3/4 各拍注入匹配 redirect 并检查 flush/exception。下一实验：在 state2/3/4 各拍注入匹配 entry10 robIdx 的 redirect（含 level/isFormer 变化），检查 flush、exception_valid 与 state 返回。
- id: S-UNCENT11-MID-1
  source: LsqWrapper/UncacheEntry_11.sv
  line: 183
  hypothesis: slaveAck 仅由 req_valid & io_uncache_idResp_valid & io_uncache_idResp_bits_mid == 7'hB 生成，未验证该 idResp 对应当前请求事务或当前
    slave 事务；若同 mid 的迟到/重复 idResp 在 req_valid 期间到达，会被本 entry 接受并锁存旧 sid、推进 slaveAccept/状态；另外若父级 16 个实例子槽与 mid 常量映射不是唯一的 0xB，会将
    idResp 路由到错误 entry。
  status: unconfirmed
  evidence: 仅静态核对本文件 mid 常量 0xB 与 entry 索引；未运行动态注入。后续实验：保持 entry_11 处于 req_valid，注入 mid=0xB 的迟到/重复 idResp 以及其余 mid 0..15 响应，检查
    slaveAccept/slaveId 与状态迁移是否仅在正确事务上发生，并全文核对 LoadQueueUncache 的 16 实例 mid 映射。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核 LoadQueueUncache.sv:3869..6314 的 entries_11 idResp mid 比较为 7'hB，与 UncacheEntry_11.sv mid==7'hB 一致，全 16 entry mid 0..F 映射一致，排除实例映射错位；关联 FC-UC-REQ（inferred）；SC-UC-RESP-ROUTE（test_sc_uc_resp_route PASS）仅注入 mid=0，未在 entry11 req_valid 时注入 mid=B 迟到/重复 idResp 检查 slaveAccept/slaveId/状态。下一实验：保持 entry11 req_valid 注入 mid=B 迟到/重复 idResp 及其余 mid，确认仅正确事务更新，并核对全部 mid 0..15 唯一接受。
- id: S-UNCENT11-WAKE-1
  source: LsqWrapper/UncacheEntry_11.sv
  line: 280
  hypothesis: state3→4 条件为 (io_mmioWakeup_ready & io_mmioWakeup_valid_0) | (io_ncWakeup_ready & io_ncWakeup_valid_0)；若同一 entry
    的 req_mmio/req_nc 状态、另一通道 ready、或 Arbiter16 固定优先级授权与 wakeup valid 不在同一拍对齐，可能因错误通道 ready 提前进入 state4，或在授权未保持时滞留 state3
    持续输出 wakeup。
  status: unconfirmed
  evidence: 未动态覆盖多 entry 同时处于 state3 的仲裁竞争与 ready 延迟。后续实验：让 entry_11 与其他 entry 同时停在 state3，逐拍扫描 mmio/ncWakeup_ready 与 Arbiter16
    输出 valid/lqIdx，检查 state 迁移与 wakeup 仅由对应通道握手触发。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_11.sv:280 state3->4 条件与 entry1 同构为 (mmioWakeup_ready & valid_0)|(ncWakeup_ready & valid_0)；关联 FC-UC-REQ/FC-UC-MMIO（inferred）；现有 SC-UC-*（PASS）未构造 entry11 与其他 entry 同拍停 state3 或多 entry 仲裁/ready 延迟。下一实验：让 entry11 与其他 entry 同拍 state3 并逐拍变化 ready，检查 state 迁移仅由授权通道触发且不饥饿。
- id: S-UNCENT12-MID-1
  source: LsqWrapper/UncacheEntry_12.sv
  line: 183
  hypothesis: slaveAck 仅由 req_valid & io_uncache_idResp_valid & io_uncache_idResp_bits_mid == 7'hC 生成，未验证该 idResp 对应当前请求事务或当前
    slave 事务；若同 mid 的迟到/重复 idResp 在 req_valid 期间到达，会被本 entry 接受并锁存旧 sid、推进 slaveAccept/状态；另外若父级 16 个实例子槽与 mid 常量映射不是唯一的 0xC，会将
    idResp 路由到错误 entry。
  status: unconfirmed
  evidence: 仅静态核对本文件 mid 常量 0xC 与 entry 索引；未运行动态注入。后续实验：保持 entry_12 处于 req_valid，注入 mid=0xC 的迟到/重复 idResp 以及其余 mid 0..15 响应，检查
    slaveAccept/slaveId 与状态迁移是否仅在正确事务上发生，并全文核对 LoadQueueUncache 的 16 实例 mid 映射。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核 LoadQueueUncache.sv:3869..6314 的 entries_12 idResp mid 比较为 7'hC，与 UncacheEntry_12.sv mid==7'hC 一致，全 16 entry mid 0..F 映射一致，排除实例映射错位；关联 FC-UC-REQ（inferred）；SC-UC-RESP-ROUTE（test_sc_uc_resp_route PASS）仅注入 mid=0，未在 entry12 req_valid 时注入 mid=C 迟到/重复 idResp 检查 slaveAccept/slaveId/状态。下一实验：保持 entry12 req_valid 注入 mid=C 迟到/重复 idResp 及其余 mid，确认仅正确事务更新，并核对全部 mid 0..15 唯一接受。
- id: S-UNCENT12-WAKE-1
  source: LsqWrapper/UncacheEntry_12.sv
  line: 280
  hypothesis: state3→4 条件为 (io_mmioWakeup_ready & io_mmioWakeup_valid_0) | (io_ncWakeup_ready & io_ncWakeup_valid_0)；若同一 entry
    的 req_mmio/req_nc 状态、另一通道 ready、或 Arbiter16 固定优先级授权与 wakeup valid 不在同一拍对齐，可能因错误通道 ready 提前进入 state4，或在授权未保持时滞留 state3
    持续输出 wakeup。
  status: unconfirmed
  evidence: 未动态覆盖多 entry 同时处于 state3 的仲裁竞争与 ready 延迟。后续实验：让 entry_12 与其他 entry 同时停在 state3，逐拍扫描 mmio/ncWakeup_ready 与 Arbiter16
    输出 valid/lqIdx，检查 state 迁移与 wakeup 仅由对应通道握手触发。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_12.sv:280 state3->4 条件与 entry1 同构为 (mmioWakeup_ready & valid_0)|(ncWakeup_ready & valid_0)；关联 FC-UC-REQ/FC-UC-MMIO（inferred）；现有 SC-UC-*（PASS）未构造 entry12 与其他 entry 同拍停 state3 或多 entry 仲裁/ready 延迟。下一实验：让 entry12 与其他 entry 同拍 state3 并逐拍变化 ready，检查 state 迁移仅由授权通道触发且不饥饿。
- id: S-UNCENT13-MID-1
  source: LsqWrapper/UncacheEntry_13.sv
  line: 183
  hypothesis: slaveAck 仅由 req_valid & io_uncache_idResp_valid & io_uncache_idResp_bits_mid == 7'hD 生成，未验证该 idResp 对应当前请求事务或当前
    slave 事务；若同 mid 的迟到/重复 idResp 在 req_valid 期间到达，会被本 entry 接受并锁存旧 sid、推进 slaveAccept/状态；另外若父级 16 个实例子槽与 mid 常量映射不是唯一的 0xD，会将
    idResp 路由到错误 entry。
  status: unconfirmed
  evidence: 仅静态核对本文件 mid 常量 0xD 与 entry 索引；未运行动态注入。后续实验：保持 entry_13 处于 req_valid，注入 mid=0xD 的迟到/重复 idResp 以及其余 mid 0..15 响应，检查
    slaveAccept/slaveId 与状态迁移是否仅在正确事务上发生，并全文核对 LoadQueueUncache 的 16 实例 mid 映射。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核 LoadQueueUncache.sv:3869..6314 的 entries_13 idResp mid 比较为 7'hD，与 UncacheEntry_13.sv mid==7'hD 一致，全 16 entry mid 0..F 映射一致，排除实例映射错位；关联 FC-UC-REQ（inferred）；SC-UC-RESP-ROUTE（test_sc_uc_resp_route PASS）仅注入 mid=0，未在 entry13 req_valid 时注入 mid=D 迟到/重复 idResp 检查 slaveAccept/slaveId/状态。下一实验：保持 entry13 req_valid 注入 mid=D 迟到/重复 idResp 及其余 mid，确认仅正确事务更新，并核对全部 mid 0..15 唯一接受。
- id: S-UNCENT13-WAKE-1
  source: LsqWrapper/UncacheEntry_13.sv
  line: 280
  hypothesis: state3→4 条件为 (io_mmioWakeup_ready & io_mmioWakeup_valid_0) | (io_ncWakeup_ready & io_ncWakeup_valid_0)；若同一 entry
    的 req_mmio/req_nc 状态、另一通道 ready、或 Arbiter16 固定优先级授权与 wakeup valid 不在同一拍对齐，可能因错误通道 ready 提前进入 state4，或在授权未保持时滞留 state3
    持续输出 wakeup。
  status: unconfirmed
  evidence: 未动态覆盖多 entry 同时处于 state3 的仲裁竞争与 ready 延迟。后续实验：让 entry_13 与其他 entry 同时停在 state3，逐拍扫描 mmio/ncWakeup_ready 与 Arbiter16
    输出 valid/lqIdx，检查 state 迁移与 wakeup 仅由对应通道握手触发。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_13.sv:280 state3->4 条件与 entry1 同构为 (mmioWakeup_ready & valid_0)|(ncWakeup_ready & valid_0)；关联 FC-UC-REQ/FC-UC-MMIO（inferred）；现有 SC-UC-*（PASS）未构造 entry13 与其他 entry 同拍停 state3 或多 entry 仲裁/ready 延迟。下一实验：让 entry13 与其他 entry 同拍 state3 并逐拍变化 ready，检查 state 迁移仅由授权通道触发且不饥饿。
- id: S-UNCENT14-MID-1
  source: LsqWrapper/UncacheEntry_14.sv
  line: 183
  hypothesis: slaveAck 仅由 req_valid & io_uncache_idResp_valid & io_uncache_idResp_bits_mid == 7'hE 生成，未验证该 idResp 对应当前请求事务或当前
    slave 事务；若同 mid 的迟到/重复 idResp 在 req_valid 期间到达，会被本 entry 接受并锁存旧 sid、推进 slaveAccept/状态；另外若父级 16 个实例子槽与 mid 常量映射不是唯一的 0xE，会将
    idResp 路由到错误 entry。
  status: unconfirmed
  evidence: 仅静态核对本文件 mid 常量 0xE 与 entry 索引；未运行动态注入。后续实验：保持 entry_14 处于 req_valid，注入 mid=0xE 的迟到/重复 idResp 以及其余 mid 0..15 响应，检查
    slaveAccept/slaveId 与状态迁移是否仅在正确事务上发生，并全文核对 LoadQueueUncache 的 16 实例 mid 映射。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核 LoadQueueUncache.sv:3869..6314 的 entries_14 idResp mid 比较为 7'hE，与 UncacheEntry_14.sv mid==7'hE 一致，全 16 entry mid 0..F 映射一致，排除实例映射错位；关联 FC-UC-REQ（inferred）；SC-UC-RESP-ROUTE（test_sc_uc_resp_route PASS）仅注入 mid=0，未在 entry14 req_valid 时注入 mid=E 迟到/重复 idResp 检查 slaveAccept/slaveId/状态。下一实验：保持 entry14 req_valid 注入 mid=E 迟到/重复 idResp 及其余 mid，确认仅正确事务更新，并核对全部 mid 0..15 唯一接受。
- id: S-UNCENT14-WAKE-1
  source: LsqWrapper/UncacheEntry_14.sv
  line: 280
  hypothesis: state3→4 条件为 (io_mmioWakeup_ready & io_mmioWakeup_valid_0) | (io_ncWakeup_ready & io_ncWakeup_valid_0)；若同一 entry
    的 req_mmio/req_nc 状态、另一通道 ready、或 Arbiter16 固定优先级授权与 wakeup valid 不在同一拍对齐，可能因错误通道 ready 提前进入 state4，或在授权未保持时滞留 state3
    持续输出 wakeup。
  status: unconfirmed
  evidence: 未动态覆盖多 entry 同时处于 state3 的仲裁竞争与 ready 延迟。后续实验：让 entry_14 与其他 entry 同时停在 state3，逐拍扫描 mmio/ncWakeup_ready 与 Arbiter16
    输出 valid/lqIdx，检查 state 迁移与 wakeup 仅由对应通道握手触发。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_14.sv:280 state3->4 条件与 entry1 同构为 (mmioWakeup_ready & valid_0)|(ncWakeup_ready & valid_0)；关联 FC-UC-REQ/FC-UC-MMIO（inferred）；现有 SC-UC-*（PASS）未构造 entry14 与其他 entry 同拍停 state3 或多 entry 仲裁/ready 延迟。下一实验：让 entry14 与其他 entry 同拍 state3 并逐拍变化 ready，检查 state 迁移仅由授权通道触发且不饥饿。
- id: S-UNCENT15-MID-1
  source: LsqWrapper/UncacheEntry_15.sv
  line: 183
  hypothesis: slaveAck 仅由 req_valid & io_uncache_idResp_valid & io_uncache_idResp_bits_mid == 7'hF 生成，未验证该 idResp 对应当前请求事务或当前
    slave 事务；若同 mid 的迟到/重复 idResp 在 req_valid 期间到达，会被本 entry 接受并锁存旧 sid、推进 slaveAccept/状态；另外若父级 16 个实例子槽与 mid 常量映射不是唯一的 0xF，会将
    idResp 路由到错误 entry。
  status: unconfirmed
  evidence: 仅静态核对本文件 mid 常量 0xF 与 entry 索引；未运行动态注入。后续实验：保持 entry_15 处于 req_valid，注入 mid=0xF 的迟到/重复 idResp 以及其余 mid 0..15 响应，检查
    slaveAccept/slaveId 与状态迁移是否仅在正确事务上发生，并全文核对 LoadQueueUncache 的 16 实例 mid 映射。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核 LoadQueueUncache.sv:3869..6314 的 entries_15 idResp mid 比较为 7'hF，与 UncacheEntry_15.sv mid==7'hF 一致，全 16 entry mid 0..F 映射一致，排除实例映射错位；关联 FC-UC-REQ（inferred）；SC-UC-RESP-ROUTE（test_sc_uc_resp_route PASS）仅注入 mid=0，未在 entry15 req_valid 时注入 mid=F 迟到/重复 idResp 检查 slaveAccept/slaveId/状态。下一实验：保持 entry15 req_valid 注入 mid=F 迟到/重复 idResp 及其余 mid，确认仅正确事务更新，并核对全部 mid 0..15 唯一接受。
- id: S-UNCENT15-WAKE-1
  source: LsqWrapper/UncacheEntry_15.sv
  line: 280
  hypothesis: state3→4 条件为 (io_mmioWakeup_ready & io_mmioWakeup_valid_0) | (io_ncWakeup_ready & io_ncWakeup_valid_0)；若同一 entry
    的 req_mmio/req_nc 状态、另一通道 ready、或 Arbiter16 固定优先级授权与 wakeup valid 不在同一拍对齐，可能因错误通道 ready 提前进入 state4，或在授权未保持时滞留 state3
    持续输出 wakeup。
  status: unconfirmed
  evidence: 未动态覆盖多 entry 同时处于 state3 的仲裁竞争与 ready 延迟。后续实验：让 entry_15 与其他 entry 同时停在 state3，逐拍扫描 mmio/ncWakeup_ready 与 Arbiter16
    输出 valid/lqIdx，检查 state 迁移与 wakeup 仅由对应通道握手触发。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_15.sv:280 state3->4 条件与 entry1 同构为 (mmioWakeup_ready & valid_0)|(ncWakeup_ready & valid_0)；关联 FC-UC-REQ/FC-UC-MMIO（inferred）；现有 SC-UC-*（PASS）未构造 entry15 与其他 entry 同拍停 state3 或多 entry 仲裁/ready 延迟。下一实验：让 entry15 与其他 entry 同拍 state3 并逐拍变化 ready，检查 state 迁移仅由授权通道触发且不饥饿。
- id: S-UNCENT2-MID-1
  source: LsqWrapper/UncacheEntry_2.sv
  line: 183
  hypothesis: slaveAck 仅由 req_valid & io_uncache_idResp_valid & io_uncache_idResp_bits_mid == 7'h2 生成，未验证该 idResp 对应当前请求事务或当前
    slave 事务；若同 mid 的迟到/重复 idResp 在 req_valid 期间到达，会被本 entry 接受并锁存旧 sid、推进 slaveAccept/状态；另外若父级 16 个实例子槽与 mid 常量映射不是唯一的 0x2，会将
    idResp 路由到错误 entry。
  status: unconfirmed
  evidence: 仅静态核对本文件 mid 常量 0x2 与 entry 索引；未运行动态注入。后续实验：保持 entry_2 处于 req_valid，注入 mid=0x2 的迟到/重复 idResp 以及其余 mid 0..15 响应，检查
    slaveAccept/slaveId 与状态迁移是否仅在正确事务上发生，并全文核对 LoadQueueUncache 的 16 实例 mid 映射。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核 LoadQueueUncache.sv:3869..6314 的 entries_2 idResp mid 比较为 7'h2，与 UncacheEntry_2.sv mid==7'h2 一致，全 16 entry mid 0..F 映射一致，排除实例映射错位；关联 FC-UC-REQ（inferred）；SC-UC-RESP-ROUTE（test_sc_uc_resp_route PASS）仅注入 mid=0，未在 entry2 req_valid 时注入 mid=2 迟到/重复 idResp 检查 slaveAccept/slaveId/状态。下一实验：保持 entry2 req_valid 注入 mid=2 迟到/重复 idResp 及其余 mid，确认仅正确事务更新，并核对全部 mid 0..15 唯一接受。
- id: S-UNCENT2-WAKE-1
  source: LsqWrapper/UncacheEntry_2.sv
  line: 280
  hypothesis: state3→4 条件为 (io_mmioWakeup_ready & io_mmioWakeup_valid_0) | (io_ncWakeup_ready & io_ncWakeup_valid_0)；若同一 entry
    的 req_mmio/req_nc 状态、另一通道 ready、或 Arbiter16 固定优先级授权与 wakeup valid 不在同一拍对齐，可能因错误通道 ready 提前进入 state4，或在授权未保持时滞留 state3
    持续输出 wakeup。
  status: unconfirmed
  evidence: 未动态覆盖多 entry 同时处于 state3 的仲裁竞争与 ready 延迟。后续实验：让 entry_2 与其他 entry 同时停在 state3，逐拍扫描 mmio/ncWakeup_ready 与 Arbiter16
    输出 valid/lqIdx，检查 state 迁移与 wakeup 仅由对应通道握手触发。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_2.sv:280 state3->4 条件与 entry1 同构为 (mmioWakeup_ready & valid_0)|(ncWakeup_ready & valid_0)；关联 FC-UC-REQ/FC-UC-MMIO（inferred）；现有 SC-UC-*（PASS）未构造 entry2 与其他 entry 同拍停 state3 或多 entry 仲裁/ready 延迟。下一实验：让 entry2 与其他 entry 同拍 state3 并逐拍变化 ready，检查 state 迁移仅由授权通道触发且不饥饿。
- id: S-UNCENT3-MID-1
  source: LsqWrapper/UncacheEntry_3.sv
  line: 183
  hypothesis: slaveAck 仅由 req_valid & io_uncache_idResp_valid & io_uncache_idResp_bits_mid == 7'h3 生成，未验证该 idResp 对应当前请求事务或当前
    slave 事务；若同 mid 的迟到/重复 idResp 在 req_valid 期间到达，会被本 entry 接受并锁存旧 sid、推进 slaveAccept/状态；另外若父级 16 个实例子槽与 mid 常量映射不是唯一的 0x3，会将
    idResp 路由到错误 entry。
  status: unconfirmed
  evidence: 仅静态核对本文件 mid 常量 0x3 与 entry 索引；未运行动态注入。后续实验：保持 entry_3 处于 req_valid，注入 mid=0x3 的迟到/重复 idResp 以及其余 mid 0..15 响应，检查
    slaveAccept/slaveId 与状态迁移是否仅在正确事务上发生，并全文核对 LoadQueueUncache 的 16 实例 mid 映射。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核 LoadQueueUncache.sv:3869..6314 的 entries_3 idResp mid 比较为 7'h3，与 UncacheEntry_3.sv mid==7'h3 一致，全 16 entry mid 0..F 映射一致，排除实例映射错位；关联 FC-UC-REQ（inferred）；SC-UC-RESP-ROUTE（test_sc_uc_resp_route PASS）仅注入 mid=0，未在 entry3 req_valid 时注入 mid=3 迟到/重复 idResp 检查 slaveAccept/slaveId/状态。下一实验：保持 entry3 req_valid 注入 mid=3 迟到/重复 idResp 及其余 mid，确认仅正确事务更新，并核对全部 mid 0..15 唯一接受。
- id: S-UNCENT3-WAKE-1
  source: LsqWrapper/UncacheEntry_3.sv
  line: 280
  hypothesis: state3→4 条件为 (io_mmioWakeup_ready & io_mmioWakeup_valid_0) | (io_ncWakeup_ready & io_ncWakeup_valid_0)；若同一 entry
    的 req_mmio/req_nc 状态、另一通道 ready、或 Arbiter16 固定优先级授权与 wakeup valid 不在同一拍对齐，可能因错误通道 ready 提前进入 state4，或在授权未保持时滞留 state3
    持续输出 wakeup。
  status: unconfirmed
  evidence: 未动态覆盖多 entry 同时处于 state3 的仲裁竞争与 ready 延迟。后续实验：让 entry_3 与其他 entry 同时停在 state3，逐拍扫描 mmio/ncWakeup_ready 与 Arbiter16
    输出 valid/lqIdx，检查 state 迁移与 wakeup 仅由对应通道握手触发。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_3.sv:280 state3->4 条件与 entry1 同构为 (mmioWakeup_ready & valid_0)|(ncWakeup_ready & valid_0)；关联 FC-UC-REQ/FC-UC-MMIO（inferred）；现有 SC-UC-*（PASS）未构造 entry3 与其他 entry 同拍停 state3 或多 entry 仲裁/ready 延迟。下一实验：让 entry3 与其他 entry 同拍 state3 并逐拍变化 ready，检查 state 迁移仅由授权通道触发且不饥饿。
- id: S-UNCENT4-MID-1
  source: LsqWrapper/UncacheEntry_4.sv
  line: 183
  hypothesis: slaveAck 仅由 req_valid & io_uncache_idResp_valid & io_uncache_idResp_bits_mid == 7'h4 生成，未验证该 idResp 对应当前请求事务或当前
    slave 事务；若同 mid 的迟到/重复 idResp 在 req_valid 期间到达，会被本 entry 接受并锁存旧 sid、推进 slaveAccept/状态；另外若父级 16 个实例子槽与 mid 常量映射不是唯一的 0x4，会将
    idResp 路由到错误 entry。
  status: unconfirmed
  evidence: 仅静态核对本文件 mid 常量 0x4 与 entry 索引；未运行动态注入。后续实验：保持 entry_4 处于 req_valid，注入 mid=0x4 的迟到/重复 idResp 以及其余 mid 0..15 响应，检查
    slaveAccept/slaveId 与状态迁移是否仅在正确事务上发生，并全文核对 LoadQueueUncache 的 16 实例 mid 映射。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核 LoadQueueUncache.sv:3869..6314 的 entries_4 idResp mid 比较为 7'h4，与 UncacheEntry_4.sv mid==7'h4 一致，全 16 entry mid 0..F 映射一致，排除实例映射错位；关联 FC-UC-REQ（inferred）；SC-UC-RESP-ROUTE（test_sc_uc_resp_route PASS）仅注入 mid=0，未在 entry4 req_valid 时注入 mid=4 迟到/重复 idResp 检查 slaveAccept/slaveId/状态。下一实验：保持 entry4 req_valid 注入 mid=4 迟到/重复 idResp 及其余 mid，确认仅正确事务更新，并核对全部 mid 0..15 唯一接受。
- id: S-UNCENT4-WAKE-1
  source: LsqWrapper/UncacheEntry_4.sv
  line: 280
  hypothesis: state3→4 条件为 (io_mmioWakeup_ready & io_mmioWakeup_valid_0) | (io_ncWakeup_ready & io_ncWakeup_valid_0)；若同一 entry
    的 req_mmio/req_nc 状态、另一通道 ready、或 Arbiter16 固定优先级授权与 wakeup valid 不在同一拍对齐，可能因错误通道 ready 提前进入 state4，或在授权未保持时滞留 state3
    持续输出 wakeup。
  status: unconfirmed
  evidence: 未动态覆盖多 entry 同时处于 state3 的仲裁竞争与 ready 延迟。后续实验：让 entry_4 与其他 entry 同时停在 state3，逐拍扫描 mmio/ncWakeup_ready 与 Arbiter16
    输出 valid/lqIdx，检查 state 迁移与 wakeup 仅由对应通道握手触发。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_4.sv:280 state3->4 条件与 entry1 同构为 (mmioWakeup_ready & valid_0)|(ncWakeup_ready & valid_0)；关联 FC-UC-REQ/FC-UC-MMIO（inferred）；现有 SC-UC-*（PASS）未构造 entry4 与其他 entry 同拍停 state3 或多 entry 仲裁/ready 延迟。下一实验：让 entry4 与其他 entry 同拍 state3 并逐拍变化 ready，检查 state 迁移仅由授权通道触发且不饥饿。
- id: S-UNCENT5-MID-1
  source: LsqWrapper/UncacheEntry_5.sv
  line: 183
  hypothesis: slaveAck 仅由 req_valid & io_uncache_idResp_valid & io_uncache_idResp_bits_mid == 7'h5 生成，未验证该 idResp 对应当前请求事务或当前
    slave 事务；若同 mid 的迟到/重复 idResp 在 req_valid 期间到达，会被本 entry 接受并锁存旧 sid、推进 slaveAccept/状态；另外若父级 16 个实例子槽与 mid 常量映射不是唯一的 0x5，会将
    idResp 路由到错误 entry。
  status: unconfirmed
  evidence: 仅静态核对本文件 mid 常量 0x5 与 entry 索引；未运行动态注入。后续实验：保持 entry_5 处于 req_valid，注入 mid=0x5 的迟到/重复 idResp 以及其余 mid 0..15 响应，检查
    slaveAccept/slaveId 与状态迁移是否仅在正确事务上发生，并全文核对 LoadQueueUncache 的 16 实例 mid 映射。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核 LoadQueueUncache.sv:3869..6314 的 entries_5 idResp mid 比较为 7'h5，与 UncacheEntry_5.sv mid==7'h5 一致，全 16 entry mid 0..F 映射一致，排除实例映射错位；关联 FC-UC-REQ（inferred）；SC-UC-RESP-ROUTE（test_sc_uc_resp_route PASS）仅注入 mid=0，未在 entry5 req_valid 时注入 mid=5 迟到/重复 idResp 检查 slaveAccept/slaveId/状态。下一实验：保持 entry5 req_valid 注入 mid=5 迟到/重复 idResp 及其余 mid，确认仅正确事务更新，并核对全部 mid 0..15 唯一接受。
- id: S-UNCENT5-WAKE-1
  source: LsqWrapper/UncacheEntry_5.sv
  line: 280
  hypothesis: state3→4 条件为 (io_mmioWakeup_ready & io_mmioWakeup_valid_0) | (io_ncWakeup_ready & io_ncWakeup_valid_0)；若同一 entry
    的 req_mmio/req_nc 状态、另一通道 ready、或 Arbiter16 固定优先级授权与 wakeup valid 不在同一拍对齐，可能因错误通道 ready 提前进入 state4，或在授权未保持时滞留 state3
    持续输出 wakeup。
  status: unconfirmed
  evidence: 未动态覆盖多 entry 同时处于 state3 的仲裁竞争与 ready 延迟。后续实验：让 entry_5 与其他 entry 同时停在 state3，逐拍扫描 mmio/ncWakeup_ready 与 Arbiter16
    输出 valid/lqIdx，检查 state 迁移与 wakeup 仅由对应通道握手触发。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_5.sv:280 state3->4 条件与 entry1 同构为 (mmioWakeup_ready & valid_0)|(ncWakeup_ready & valid_0)；关联 FC-UC-REQ/FC-UC-MMIO（inferred）；现有 SC-UC-*（PASS）未构造 entry5 与其他 entry 同拍停 state3 或多 entry 仲裁/ready 延迟。下一实验：让 entry5 与其他 entry 同拍 state3 并逐拍变化 ready，检查 state 迁移仅由授权通道触发且不饥饿。
- id: S-UNCENT6-MID-1
  source: LsqWrapper/UncacheEntry_6.sv
  line: 183
  hypothesis: slaveAck 仅由 req_valid & io_uncache_idResp_valid & io_uncache_idResp_bits_mid == 7'h6 生成，未验证该 idResp 对应当前请求事务或当前
    slave 事务；若同 mid 的迟到/重复 idResp 在 req_valid 期间到达，会被本 entry 接受并锁存旧 sid、推进 slaveAccept/状态；另外若父级 16 个实例子槽与 mid 常量映射不是唯一的 0x6，会将
    idResp 路由到错误 entry。
  status: unconfirmed
  evidence: 仅静态核对本文件 mid 常量 0x6 与 entry 索引；未运行动态注入。后续实验：保持 entry_6 处于 req_valid，注入 mid=0x6 的迟到/重复 idResp 以及其余 mid 0..15 响应，检查
    slaveAccept/slaveId 与状态迁移是否仅在正确事务上发生，并全文核对 LoadQueueUncache 的 16 实例 mid 映射。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核 LoadQueueUncache.sv:3869..6314 的 entries_6 idResp mid 比较为 7'h6，与 UncacheEntry_6.sv mid==7'h6 一致，全 16 entry mid 0..F 映射一致，排除实例映射错位；关联 FC-UC-REQ（inferred）；SC-UC-RESP-ROUTE（test_sc_uc_resp_route PASS）仅注入 mid=0，未在 entry6 req_valid 时注入 mid=6 迟到/重复 idResp 检查 slaveAccept/slaveId/状态。下一实验：保持 entry6 req_valid 注入 mid=6 迟到/重复 idResp 及其余 mid，确认仅正确事务更新，并核对全部 mid 0..15 唯一接受。
- id: S-UNCENT6-WAKE-1
  source: LsqWrapper/UncacheEntry_6.sv
  line: 280
  hypothesis: state3→4 条件为 (io_mmioWakeup_ready & io_mmioWakeup_valid_0) | (io_ncWakeup_ready & io_ncWakeup_valid_0)；若同一 entry
    的 req_mmio/req_nc 状态、另一通道 ready、或 Arbiter16 固定优先级授权与 wakeup valid 不在同一拍对齐，可能因错误通道 ready 提前进入 state4，或在授权未保持时滞留 state3
    持续输出 wakeup。
  status: unconfirmed
  evidence: 未动态覆盖多 entry 同时处于 state3 的仲裁竞争与 ready 延迟。后续实验：让 entry_6 与其他 entry 同时停在 state3，逐拍扫描 mmio/ncWakeup_ready 与 Arbiter16
    输出 valid/lqIdx，检查 state 迁移与 wakeup 仅由对应通道握手触发。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_6.sv:280 state3->4 条件与 entry1 同构为 (mmioWakeup_ready & valid_0)|(ncWakeup_ready & valid_0)；关联 FC-UC-REQ/FC-UC-MMIO（inferred）；现有 SC-UC-*（PASS）未构造 entry6 与其他 entry 同拍停 state3 或多 entry 仲裁/ready 延迟。下一实验：让 entry6 与其他 entry 同拍 state3 并逐拍变化 ready，检查 state 迁移仅由授权通道触发且不饥饿。
- id: S-UNCENT7-MID-1
  source: LsqWrapper/UncacheEntry_7.sv
  line: 183
  hypothesis: slaveAck 仅以 req_valid & io_uncache_idResp_valid & io_uncache_idResp_bits_mid == 7'h7 匹配，不校验该 idResp 是否对应当前事务/请求的
    slave 事务；同 mid 的迟到或重复 idResp 在 req_valid 期间会被本 entry 接受并覆盖 slaveId、错误推进 slaveAccept，若父级 mid 映射不唯一还可能导致跨 entry 误收。
  status: unconfirmed
  evidence: 仅静态核对本文件 0x7 常量；后续实验：在 entry_7 req_valid 期间注入 mid=0x7 迟到/重复 idResp 以及全 0..15 mid 路由扫描，检查仅正确 entry 的 slaveAccept/slaveId
    更新。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核 LoadQueueUncache.sv:3869..6314 的 entries_7 idResp mid 比较为 7'h7，与 UncacheEntry_7.sv mid==7'h7 一致，全 16 entry mid 0..F 映射一致，排除实例映射错位；关联 FC-UC-REQ（inferred）；SC-UC-RESP-ROUTE（test_sc_uc_resp_route PASS）仅注入 mid=0，未在 entry7 req_valid 时注入 mid=7 迟到/重复 idResp 检查 slaveAccept/slaveId/状态。下一实验：保持 entry7 req_valid 注入 mid=7 迟到/重复 idResp 及其余 mid，确认仅正确事务更新，并核对全部 mid 0..15 唯一接受。
- id: S-UNCENT7-WAKE-1
  source: LsqWrapper/UncacheEntry_7.sv
  line: 280
  hypothesis: state3→4 条件为 (io_mmioWakeup_ready & io_mmioWakeup_valid_0) | (io_ncWakeup_ready & io_ncWakeup_valid_0)；若 req_mmio/req_nc
    非严格互斥、另一通道 ready 误高或 Arbiter16 授权与 ready 不同拍，可能早进 state4 或在 state3 长期滞留重复请求唤醒。
  status: unconfirmed
  evidence: 未做多 entry arbiter 竞争动态验证；后续实验：让 entry_7 与其他 entry 同拍 state3，逐拍扫描两通道 ready/valid，检查 state 迁移与授权通道一致。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_7.sv:280 state3->4 条件与 entry1 同构为 (mmioWakeup_ready & valid_0)|(ncWakeup_ready & valid_0)；关联 FC-UC-REQ/FC-UC-MMIO（inferred）；现有 SC-UC-*（PASS）未构造 entry7 与其他 entry 同拍停 state3 或多 entry 仲裁/ready 延迟。下一实验：让 entry7 与其他 entry 同拍 state3 并逐拍变化 ready，检查 state 迁移仅由授权通道触发且不饥饿。
- id: S-UNCENT8-MID-1
  source: LsqWrapper/UncacheEntry_8.sv
  line: 183
  hypothesis: slaveAck 仅以 req_valid & io_uncache_idResp_valid & io_uncache_idResp_bits_mid == 7'h8 匹配，不校验该 idResp 是否对应当前事务/请求的
    slave 事务；同 mid 的迟到或重复 idResp 在 req_valid 期间会被本 entry 接受并覆盖 slaveId、错误推进 slaveAccept，若父级 mid 映射不唯一还可能导致跨 entry 误收。
  status: unconfirmed
  evidence: 仅静态核对本文件 0x8 常量；后续实验：在 entry_8 req_valid 期间注入 mid=0x8 迟到/重复 idResp 以及全 0..15 mid 路由扫描，检查仅正确 entry 的 slaveAccept/slaveId
    更新。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核 LoadQueueUncache.sv:3869..6314 的 entries_8 idResp mid 比较为 7'h8，与 UncacheEntry_8.sv mid==7'h8 一致，全 16 entry mid 0..F 映射一致，排除实例映射错位；关联 FC-UC-REQ（inferred）；SC-UC-RESP-ROUTE（test_sc_uc_resp_route PASS）仅注入 mid=0，未在 entry8 req_valid 时注入 mid=8 迟到/重复 idResp 检查 slaveAccept/slaveId/状态。下一实验：保持 entry8 req_valid 注入 mid=8 迟到/重复 idResp 及其余 mid，确认仅正确事务更新，并核对全部 mid 0..15 唯一接受。
- id: S-UNCENT8-WAKE-1
  source: LsqWrapper/UncacheEntry_8.sv
  line: 280
  hypothesis: state3→4 条件为 (io_mmioWakeup_ready & io_mmioWakeup_valid_0) | (io_ncWakeup_ready & io_ncWakeup_valid_0)；若 req_mmio/req_nc
    非严格互斥、另一通道 ready 误高或 Arbiter16 授权与 ready 不同拍，可能早进 state4 或在 state3 长期滞留重复请求唤醒。
  status: unconfirmed
  evidence: 未做多 entry arbiter 竞争动态验证；后续实验：让 entry_8 与其他 entry 同拍 state3，逐拍扫描两通道 ready/valid，检查 state 迁移与授权通道一致。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_8.sv:280 state3->4 条件与 entry1 同构为 (mmioWakeup_ready & valid_0)|(ncWakeup_ready & valid_0)；关联 FC-UC-REQ/FC-UC-MMIO（inferred）；现有 SC-UC-*（PASS）未构造 entry8 与其他 entry 同拍停 state3 或多 entry 仲裁/ready 延迟。下一实验：让 entry8 与其他 entry 同拍 state3 并逐拍变化 ready，检查 state 迁移仅由授权通道触发且不饥饿。
- id: S-UNCENT9-MID-1
  source: LsqWrapper/UncacheEntry_9.sv
  line: 183
  hypothesis: slaveAck 仅以 req_valid & io_uncache_idResp_valid & io_uncache_idResp_bits_mid == 7'h9 匹配，不校验该 idResp 是否对应当前事务/请求的
    slave 事务；同 mid 的迟到或重复 idResp 在 req_valid 期间会被本 entry 接受并覆盖 slaveId、错误推进 slaveAccept，若父级 mid 映射不唯一还可能导致跨 entry 误收。
  status: unconfirmed
  evidence: 仅静态核对本文件 0x9 常量；后续实验：在 entry_9 req_valid 期间注入 mid=0x9 迟到/重复 idResp 以及全 0..15 mid 路由扫描，检查仅正确 entry 的 slaveAccept/slaveId
    更新。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态复核 LoadQueueUncache.sv:3869..6314 的 entries_9 idResp mid 比较为 7'h9，与 UncacheEntry_9.sv mid==7'h9 一致，全 16 entry mid 0..F 映射一致，排除实例映射错位；关联 FC-UC-REQ（inferred）；SC-UC-RESP-ROUTE（test_sc_uc_resp_route PASS）仅注入 mid=0，未在 entry9 req_valid 时注入 mid=9 迟到/重复 idResp 检查 slaveAccept/slaveId/状态。下一实验：保持 entry9 req_valid 注入 mid=9 迟到/重复 idResp 及其余 mid，确认仅正确事务更新，并核对全部 mid 0..15 唯一接受。
- id: S-UNCENT9-WAKE-1
  source: LsqWrapper/UncacheEntry_9.sv
  line: 280
  hypothesis: state3→4 条件为 (io_mmioWakeup_ready & io_mmioWakeup_valid_0) | (io_ncWakeup_ready & io_ncWakeup_valid_0)；若 req_mmio/req_nc
    非严格互斥、另一通道 ready 误高或 Arbiter16 授权与 ready 不同拍，可能早进 state4 或在 state3 长期滞留重复请求唤醒。
  status: unconfirmed
  evidence: 未做多 entry arbiter 竞争动态验证；后续实验：让 entry_9 与其他 entry 同拍 state3，逐拍扫描两通道 ready/valid，检查 state 迁移与授权通道一致。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：静态 UncacheEntry_9.sv:280 state3->4 条件与 entry1 同构为 (mmioWakeup_ready & valid_0)|(ncWakeup_ready & valid_0)；关联 FC-UC-REQ/FC-UC-MMIO（inferred）；现有 SC-UC-*（PASS）未构造 entry9 与其他 entry 同拍停 state3 或多 entry 仲裁/ready 延迟。下一实验：让 entry9 与其他 entry 同拍 state3 并逐拍变化 ready，检查 state 迁移仅由授权通道触发且不饥饿。
- id: S-VLQ-REDIR-1
  source: LsqWrapper/VirtualLoadQueue.sv
  line: 991
  hypothesis: enqPtrExtNextVec_0 按 lastLastCycleRedirect_valid 选择 redirect 回退值（enqPtrExt_0 + 0x78 - redirectCancelCount）或正常
    enq 推进值；redirectCancelCount 仅在 lastCycleRedirect_valid 时由 lastCycleCancelCount+lastEnqCancel_next_r 组合并延迟更新，lastNeedCancel/lastEnqCancel
    也是 1 拍寄存；连续 redirect、redirect 同拍 enq/deq 或 enqCancel 与 enq 边界重叠时，回退计数可能与实际取消项错拍，使 enqPtrExt 落在错误槽或覆盖未取消项。
  status: unconfirmed
  evidence: 仅静态推导流水相位；后续实验：在 enq_req 有效同拍/前拍施加 redirect 并取消若干在途槽，逐拍比对 enqPtrExt、allocated_0..119 与独立取消/分配模型。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：关联 FC-REDIR、FC-ALLOC-STATUS（inferred）；SC-REDIR-PARTIAL/ALL/CONCURRENT（PASS）与 SC-ALLOC-STATUS-PTR（PASS）覆盖 redirect 与 enq/ldin 并发但未在 enq_req 有效同拍/前拍施加 redirect 并取消多槽，未逐拍比对 enqPtrExt 与 allocated_0..119 回退相位。下一实验：构造 redirect 与 enq/deq/enqCancel 边界重叠，核对 enqPtrExt、allocated 与取消模型。
- id: S-VLQ-ENQBOUND-1
  source: LsqWrapper/VirtualLoadQueue.sv
  line: 1071
  hypothesis: entryCanEnqSeq_0..7 通过 lqIdx_value+numLsElem 的 120 回绕 upper-bound 与 lqIdx<1/2/.. 的分段比较决定每 lane 是否可入队；其中 _GEN_10=
    lqIdx_flag == (reverse_flag ^ lqIdx_flag) 等价于 ~reverse_flag，丢失 lqIdx flag 独立信息，在 lqIdx 接近 119/0、numLsElem 跨回绕或 lqIdx=0
    边界可能多/少判可入队。
  status: unconfirmed
  evidence: 未对 120 回绕边界动态扫描；后续实验：令 lqIdx 取 0,1,118,119 与 numLsElem=1..31 覆盖跨回绕，比较 entryCanEnqSeq、allocated 置位与请求接受。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：关联 FC-ENQ-GATE、FC-ALLOC-STATUS（inferred）与 R-007；SC-ENQ-GATE-MULTILANE、SC-ALLOC-STATUS-PTR（PASS）使用小 lqIdx 且未覆盖 lqIdx=0/1/118/119 与 numLsElem=1..31 跨 120 回绕；_GEN_10 等价 ~reverse_flag 的合法性缺容量/回绕独立合同。下一实验：扫描上述边界组合，比较 entryCanEnqSeq、allocated 置位与请求接受。
- id: S-VLQ-COMMIT-1
  source: LsqWrapper/VirtualLoadQueue.sv
  line: 11648
  hypothesis: commitCount 从 8 个候选按 [0]→0、[1]→1...优先级编码为 0..8，并在 lastCommitCount_next_r 与 commitCount 不同才更新；deqPtr_r 每拍按 lastCommitCount_next_r
    推进，io_lqDeq_valid_REG/bits 也由该寄存值产生。若连续拍 commitCount 变化、或某拍 8 个全提交且下拍仍保持，可能出现 deqPtr 推进/valid/bits 与真实提交顺序错拍或重复推进。
  status: unconfirmed
  evidence: 无独立 commit/deq 序列对照；后续实验：构造 0→k→k→0、8 连续提交及含被取消槽的序列，逐拍比对 deqPtr_r、io_ldWbPtr、io_lqDeq_valid/bits 与提交模型。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：关联 FC-ALLOC-STATUS、FC-LDIN（inferred）；SC-ALLOC-STATUS-PTR（PASS）覆盖基本指针推进但未构造 0->k->k->0、8 连续提交或含取消槽的 commitCount 序列；缺逐拍 commit/deq 模型对照。下一实验：按上述序列逐拍比对 deqPtr_r、io_ldWbPtr、io_lqDeq_valid/bits 与独立提交模型。
- id: S-VLQ-OVERFLOW-1
  source: LsqWrapper/VirtualLoadQueue.sv
  line: 978
  hypothesis: enqPtrExt 的 new_value 直接求和 8 路 io_enq_req_i_valid? numLsElem，未在队列内部检查总占用是否超过 120，也无 lqFull/lqCanAccept 输出；若上游同拍
    8 路有效或 numLsElem 较大导致累计越过 120/deqPtr，enqPtrExt 可能追上/越过 deqPtr 并覆盖仍 allocated 的槽。
  status: unconfirmed
  evidence: 需确认上游 enq 分配与容量保证；后续实验：在接近满时同拍给多 lane 大 numLsElem 入队，检查 enqPtrExt、deqPtr_r 与 allocated 槽是否冲突/回绕。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：关联 FC-ENQ-GATE、FC-ALLOC-STATUS（inferred）与 R-007 容量/越界；SC-ENQ-GATE-MULTILANE（PASS）只在低占用下发多 lane，未在接近 120 满时同拍多 lane 大 numLsElem 检查 enqPtrExt 是否追上/越过 deqPtr；lqFull/lqCanAccept 端口裁剪属 OP-04。下一实验：先确认上游合法容量保证；再在边界构造合法最大入队，核对 enqPtrExt、deqPtr_r 与 allocated 冲突。
- id: S-VLQ-STALL-1
  source: LsqWrapper/VirtualLoadQueue.sv
  line: 22154
  hypothesis: io_lqRecoverStall_REG 仅寄存 io_redirect_valid|lastCycleRedirect_valid|lastLastCycleRedirect_valid，输出固定覆盖 redirect
    及其后两拍；若恢复需要与 enq 指针/取消完成对齐更久，或 redirect 脉冲后无操作，则 stall 宽度可能过长/过短，且 io_lqRedirect_valid_REG 也在 lastLastCycle 才输出。
  status: unconfirmed
  evidence: 未量化恢复时序合同；后续实验：以不同间隔发送 redirect，记录 lqRecoverStall、lqRedirect_valid/ptr 与 enqPtrExt 修正完成拍，核对是否覆盖全部恢复窗口。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：关联 FC-REDIR（inferred）；SC-REDIR-PARTIAL/ALL（PASS）只检查 redirect 后恢复行为，未量化 lqRecoverStall 宽度与 lqRedirect_valid/ptr 及 enqPtrExt 修正完成拍对齐；缺恢复时序独立合同。下一实验：以不同间隔发送 redirect，记录 stall 与指针修正完成拍，核对是否覆盖全部恢复窗口。
- id: S-VSQ-STATE-1
  source: LsqWrapper/VirtualStoreQueue.sv
  line: 15897
  hypothesis: allowEnqueue 仅在 state==0 且 enqPtrVec_0/deqPtrVec_0 未满时为 1；state 在 state0 且 io_redirect_valid&headIsRetired 时进入
    1，state1 要等 ~headIsRetired 才进 2，state2 下一拍回 0。若 headIsRetired 长期为 1 或 redirect 在 state1/2 期间再次到来（被忽略），allowEnqueue 可能长期为
    0 或状态机在后续 redirect 后错过 stall/recover。
  status: unconfirmed
  evidence: 未动态覆盖 headIsRetired 持续/连续 redirect；后续实验：在 state0/1/2 分别施加 redirect 并保持或撤销 headIsRetired，观察 allowEnqueue、state、sqRecoverStall
    与入队接受。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：关联 FC-REDIR、FC-ENQ-GATE（inferred）；SC-REDIR-PARTIAL/RETIRED_STORE/ALL/CONCURRENT（PASS）与 SC-ENQ-GATE-*（PASS）未在 state0/1/2 持续保持 headIsRetired 或连续 redirect，未检查 allowEnqueue、state、sqRecoverStall 与入队接受。下一实验：在 state0/1/2 施加 redirect 并保持/撤销 headIsRetired，逐拍观察。
- id: S-VSQ-REDIR-1
  source: LsqWrapper/VirtualStoreQueue.sv
  line: 16094
  hypothesis: redirect 通过 redirectReg_valid_REG→needCancelRegValid→redirectLastValidPtrValid→toPhysicalQueueRedirectValid
    多级延迟传播，sqRecoverStall OR 这些阶段；physicalQueueEnqPtr 在 toPhysicalQueueRedirectValid 拍被重置为 redirectPtr，若同拍存在新的非 redirect enq
    或连续两次 redirect，旧 redirect 指针可能与新 enq 次序竞争，造成 physicalQueueEnqPtr 回退过多或丢失最新 enq 结束指针。
  status: unconfirmed
  evidence: 未做连续 redirect/恢复期 enq 动态组合；后续实验：背靠背 redirect 与 enq 交错，逐拍检查 physicalQueueEnqPtr、toPhysicalQueueRedirectValid、sqRecoverStall
    与 physicalQueue 的 allow/full。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：关联 FC-REDIR、FC-STA（inferred）；SC-REDIR-PARTIAL/ALL/CONCURRENT（PASS）覆盖单次和并发 redirect，但未背靠背多次 redirect 与 enq 交错，未逐拍检查 physicalQueueEnqPtr、toPhysicalQueueRedirectValid 与 sqRecoverStall。下一实验：背靠背 redirect 与 enq 交错，逐拍对照 physicalQueueEnqPtr 与独立账本。
- id: S-VSQ-PRECOMMIT-1
  source: LsqWrapper/VirtualStoreQueue.sv
  line: 14300
  hypothesis: preCommitValid_REG 由 preCommitPtr_flag^deqPtrVec_0_flag^preCommitPtr_value>deqPtrVec_0_value | preCommitMoveValid
    生成（严格 > 比较），而 preCommitPtr 更新条件用 preCommitPtr_flag^deqPtrVec_0_flag^preCommitPtr_value<=deqPtrVec_0_value（line 15892）且还有
    preCommitMoveValid/redirectReg_valid 优先级分支；在指针相等/回绕边界、preCommitMoveValid 与 redirect 同拍时，preCommit 指针/valid 可能提前或滞后，导致物理队列预提交指针错误。
  status: unconfirmed
  evidence: 比较方向与寄存器相位仅静态核对；后续实验：在 preCommitPtr 等于/刚越过 deqPtr（含 128 回绕）与 redirect/preCommitMove 同拍场景，逐拍核对 preCommitValid_REG、preCommitPtr
    与物理队列指针。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：关联 FC-ALLOC-STATUS、FC-REDIR（inferred）与 R-007；现有 SC-ALLOC-STATUS-PTR 与 SC-REDIR-*（PASS）未覆盖 preCommitPtr 等于/刚越过 deqPtr 的 128 回绕点及 preCommitMoveValid 与 redirect 同拍，未逐拍比对 preCommitValid_REG 与物理指针。下一实验：构造这些边界场景逐拍核对。
- id: S-VSQ-RETIRE-1
  source: LsqWrapper/VirtualStoreQueue.sv
  line: 5428
  hypothesis: 'toPhysicalQueueRetirePtrNext = {retirePtr} + (retireValidReg ? retireReqNumReg : 0) 为 8-bit 截断，而 retireReqNumReg
    由 8 lane retireReqNumVec 以 11-bit 累加生成（line 14343-14355）；若同拍 8 lane 退休的 reqNum 总和较大或 retireValidReg 与 retireReqNumReg
    更新不同拍，retirePtr 可能溢出/少加，导致物理队列提前回收或保留错误范围。'
  status: unconfirmed
  evidence: 未覆盖 8 lane 大 reqNum 退休；后续实验：令多 lane 同拍 retire 且 reqNum 累加跨 6/7-bit 边界，逐拍比对 retirePtr 与独立退休计数。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：关联 FC-STA、FC-SBUF、FC-STD（inferred）与 R-007；SC-STA-*、SC-SBUF-*、SC-STD-*（PASS）只在少量 Store 单拍 retire 下执行，未构造 8 lane 同拍 retire 且 reqNum 累加跨 6/7-bit 边界，未比对 retirePtr 截断。下一实验：令多 lane 同拍 retire 且 reqNum 跨边界，逐拍比对 retirePtr 与独立退休计数。
- id: S-VSQ-ENQWRAP-1
  source: LsqWrapper/VirtualStoreQueue.sv
  line: 1276
  hypothesis: 8 lane enq 的 enqOH_0..7 使用 enqPtrVec_0/allocatedPtrVec_1/_GEN_8.._GEN_14 的累计偏移与 2/3-bit 索引从 4/8 项指针数组取值；在部分
    lane 无效、needAlloc 混合、或指针跨 128 回绕时，累计索引/指针与 enqSet/enqPtrVec 更新可能错位，导致多 lane 同拍入队写到错误槽或漏/重槽。
  status: unconfirmed
  evidence: 未动态覆盖 8 lane 非连续有效与回绕；后续实验：随机组合 lane valid/needAlloc 与 enqPtr 近 127→0，核对每个 sqIdx 写入槽、enqOH 与后续 deq/retire 指针。
    复核：复核（当前有效全量 results/20261226T090039Z-73d7fe86，73 节点 72 PASS 1 FAIL）：关联 FC-ENQ-GATE、FC-ALLOC-STATUS（inferred）与 R-007；SC-ENQ-GATE-MULTILANE（PASS）覆盖混合 needAlloc 多 lane 但指针低值，未覆盖部分 lane 无效/needAlloc 混合与 enqPtr 近 127->0 回绕。下一实验：构造 lane 组合与回绕，核对每个 sqIdx 写入槽、enqOH 与后续 deq/retire 指针。
sources:
- path: LsqWrapper/AgeDetector_36.sv
  review: 逐项核对了 12 项年龄矩阵的对角/交叉寄存器、3 路 enq 与 deq/ready 控制及 io_out 选择逻辑。对角线 age_i_i 作为槽有效/年龄状态，_GEN 精确使用 enq OR 与 ~deq；deq 同槽时整体清零且
    _GEN=0 会忽略同拍 enq 的交叉年龄更新，形成候选 S-AGEDET-ENQDEQ-1（line 158）。io_out 仅按 io_ready 掩码和 age 关系选最老项、不额外检查对角线有效位，形成观察候选 S-AGEDET-READY-2（line
    1095）。其余复位、位宽(12)与索引映射无异常。
- path: LsqWrapper/Arbiter16_LqPtr.sv
  review: 核对了 16 路固定优先级仲裁：io_in_1..15_ready 依次为 ~(更高优先级 valid OR 汇聚) 的精确表达式，io_out_valid 为 16 路 OR，payload 采用优先级 mux（无 valid
    时保持 in_15 值）。端口缺少 io_in_0_ready，与 LoadQueueUncache 中 entry0 无对应 ready 输入、entry1..15 将 ready 用于 wakeup 握手的状态迁移一致；未发现控制/位宽错配。候选见
    S-ARB16-PRIO-1（无输出 backpressure，仅按 ready 指示授权）。
- path: LsqWrapper/BitMapFreeList.sv
  review: 核对 96 槽位图空闲表：6 项 allocateWindow（每个 7 bit 槽号）、head/tail 3 bit 指针按 mod-6 回绕（line 69-95）、refillReq 0/1/2 基于三位前缀计数和
    windowCount(6) 门控、allocateWindow 写入位置 tail/tail+1/tail+2 与 refillReq 优先级一致；reservedMask 先用 allocatedMask 清除本次分配槽再用 refill
    OH 置位（line 2602 前后），由于 refill 对 ~reservedMask 选择，不会与已保留槽重叠；canAllocate_0/1/2 分别为 windowCount>0、>=2、>=3。候选：wrap 边界与 allocation/refill
    并发、canAllocate 语义见 S-BFL96-WRAP-1、S-BFL96-UPD-1。
- path: LsqWrapper/BitMapFreeList_1.sv
  review: 核对 56 槽位图空闲表（LoadQueueRAWFreelist）：窗口 6 项 6-bit 槽号、指针 mod-6 回绕、refillReq 与 reservedMask/allocateWindow 更新结构和 BitMapFreeList
    相同；canAllocate 0/1/2 门限同前。检查了分配槽一定已在 reservedMask 中、refill 不能重复选中同一自由槽；未见明显控制错误。候选见 S-BFL56-WRAP-1、S-BFL56-UPD-1（与 96
    槽共享同一实现模式的定向实验）。
- path: LsqWrapper/BitMapFreeList_2.sv
  review: 核对 36 槽位图空闲表（LoadQueueReplayFreelist）：窗口 6 项 6-bit 槽号、mod-6 指针回绕、三位 refill 前缀计数；无 canAllocate 输出端口，由上层以 allocateCount
    约束；分配与 refill 同拍路径中 reservedMask 先清后置顺序正确。候选：指针/窗口回绕与同拍分配+refill 的槽号连续性需动态核对（S-BFL36-WRAP-1、S-BFL36-UPD-1）；无其他状态/位宽异常。
- path: LsqWrapper/BitMapFreeList_3.sv
  review: 核对 16 槽位图空闲表（LoadQueueUncacheFreelist）：4-bit 槽号、窗口 6 项、mod-6 指针、refill 0/1/2 与 canAllocate 0/1/2；复位初值 allocateWindow_0..5=0..5,
    windowCount=6, reservedMask=0x3F。核对了 _GEN_0 在索引 6/7 复制 window_0 的包装映射：正常 headPtr 仅 0..5 时不会触发 6/7，需非法初值才可达。候选见 S-BFL16-WRAP-1、S-BFL16-UPD-1。
- path: LsqWrapper/DelayNWithValid.sv
  review: 核对 1-bit 三级有效延迟管线：valid_REG/valid_REG_1 异步复位清零，data/data_1/res_bits 无复位且分别由 io_in_valid/valid_REG/valid_REG_1 使能；连续
    valid 与气泡交错时数据与有效相位对齐（3 拍）。候选：无复位数据寄存器在 reset 后保持旧值，且无 out_valid 输出，consumer 若未用独立有效相位可能采到陈旧 stIsRVC（S-DELAY3-RST-1）。
- path: LsqWrapper/DelayNWithValid_113.sv
  review: 核对 16-bit 单级延迟寄存器：res_bits 在 io_in_valid 时采样 io_in_bits，无复位，无 valid 输出。结构简单；核对到它用于 LqMaskModule sx_writeData 响应延迟。候选：reset/无
    valid 输出时下游数据与地址/使能的相位可能不一致（S-DELAY1-RST-1）。
- path: LsqWrapper/DelayNWithValid_14.sv
  review: 12-bit 纯组合直通（assign io_out_bits = io_in_bits），无 clock/reset/valid 端口；核对 LqPAddrModule 中同组写使能 DelayN_159 亦为纯直通，模块实例化为
    sx_bankWriteAddrDec_resp_pipMod 系列。候选：名称含 DelayNWithValid 但零延迟，若父级按流水深度假设会有写-读相位错配（S-DELAY0-PHASE-1）。
- path: LsqWrapper/DelayNWithValid_158.sv
  review: 核对 7-bit(flag+6-bit value) 三级有效延迟管线，结构与 DelayNWithValid 相同：valid_REG/valid_REG_1 复位清零，data/data_1/res_bits 无复位，io_in_valid
    使能第一级；用于 LoadQueueRAW stFtqIdx 与 rollback stFtqIdx_flag/value。候选：无复位数据在 reset/气泡边界可能输出陈旧 flag/value，需与 stFtqOffset/stIsRVC
    及 rollback valid 对齐验证（S-DELAY3FV-RST-1）。
- path: LsqWrapper/DelayNWithValid_159.sv
  review: 核对 5-bit(ftqOffset) 三级有效延迟管线，与 DelayNWithValid/_158 同构：valid_REG/valid_REG_1 异步复位清零(line 59-67)，data/data_1/res_bits
    无复位并由 io_in_valid/valid_REG/valid_REG_1 使能(line 69-76)。用于 LoadQueueRAW stFtqOffset 3 拍延后与 rollback 配对。候选：数据寄存器无复位，reset/气泡后可能输出旧
    ftqOffset（S-DELAY3-OFF-1，line 75）。
- path: LsqWrapper/DelayNWithValid_17.sv
  review: 16-bit 纯组合直通（assign io_out_bits = io_in_bits），无 clock/reset/valid；核对 LqPAddrModule 中用于 sx_writeData 响应/写数据路径，与同模块
    DelayN_159 写使能、DelayNWithValid_14 地址均为零延迟，静态相位一致。候选：若上层按普通 DelayNWithValid 3 拍延迟假设，写数据相位可能提前（S-DELAY0-DATA-1，line 7）。
- path: LsqWrapper/DelayNWithValid_62.sv
  review: 核对 7-bit 单级有效采样寄存器：res_bits 在 io_in_valid 时采样 io_in_bits，无 reset、无 out_valid(line 53-56,76)。用于 LqMaskModule/LqPAddrModule_1
    的 sx_bankWriteAddrDec 写地址响应延迟，与同级 DelayN_8 写使能(同为 1 拍无复位)对齐。候选：reset 后/无效拍保留旧地址数据且无有效指示，消费端可能把旧值与新使能配对（S-DELAY1-ADDR-1，line
    55）。
- path: LsqWrapper/DelayNWithValid_65.sv
  review: 核对 24-bit 单级有效采样寄存器：res_bits 在 io_in_valid 时采样 io_in_bits，无 reset、无 out_valid(line 53-56,76)。与 DelayNWithValid_62/同模块
    DelayN_8 同为一拍延迟。候选：reset 后或连续写不同槽时若使能与数据相位不一致，可能写出旧数据（S-DELAY1-WDATA-1，line 55）。
- path: LsqWrapper/DelayN_10.sv
  review: 核对 3 级无复位移位寄存器：REG/REG_1/REG_2 仅 always @(posedge clock) 串行移位，无 reset 分支(line 55-59,80)。在 LoadQueueRAW 用作 rollbackLqWb_0/1_valid_delay（storeIn
    valid & ~tlbMiss）延迟 3 拍，与 DelayNWithValid 数据链 3 拍对齐。候选：reset 期间在途有效位会继续移出，复位后可能出现幽灵 rollback/wb 有效信号（S-DELAY3-NORST-1，line
    55）。
- path: LsqWrapper/DelayN_159.sv
  review: 1-bit 纯组合直通（assign io_out = io_in），无时钟复位；在 LqPAddrModule 作为 sx_bankWriteEn_delay 使用，与同模块 DelayNWithValid_14/17 地址数据零延迟一致。候选：与
    LqMaskModule 的 1 拍 DelayN_8 写使能不同；若父级混用两种写路径按同深度期待会错拍（S-DELAY0-EN-1，line 7）。
- path: LsqWrapper/DelayN_8.sv
  review: 核对 1-bit 单级无复位寄存器：REG 仅 always @(posedge clock) 采样，无 reset 分支(line 53-54,73)。在 LqMaskModule/LqPAddrModule_1 作为 sx_bankWriteEn_delay
    延迟一拍，与 DelayNWithValid_62/65 单拍地址/数据对齐。候选：reset 时在途写使能不被清，可能复位后仍向掩码/物理地址阵列写入一拍旧值（S-DELAY1-NORST-1，line 53）。
- path: LsqWrapper/DeqModule.sv
  review: 逐项核对 Store DeqModule 控制：uncacheState(0 idle→1 req→2 NC/idResp 分支或 3 resp→4 writeBack→0)、cboState(0/1/2/3 req→4 resp→5
    writeBack)、sbufferCreditCount 7-bit 用连续/空闲计数门控 deqMask、toSbufferValid_0/1 与 cross16Byte/unalignStall 逻辑、rdataPtrMoveCnt
    2-bit 组合汇总、writeBack/exceptionInfo 取 VSQ headRobIdx 与 rdata entry0、forceWrite 阈值回滞(0x3B/0x36)。候选：NC 分支 idResp 后直接回 idle
    未等待 resp（S-DEQ-NC-1 line 437）；cross16Byte 第二半有效性绕过 entry1 committed/vecInactive（S-DEQ-CROSS16-1 line 335）；rdataPtrMoveCnt
    多处相加可能溢出/重复（S-DEQ-PTRCNT-1 line 708）；writeBack 身份字段可能在响应到达前随 VSQ head 前进（S-DEQ-WBID-1 line 682）；uncache 错误字段输入缺失致 Store
    写回异常恒 0（S-DEQ-ERR-1 line 415）。
- path: LsqWrapper/EnterSbufferQueue.sv
  review: 核对 2 项 sbuffer 入队队列：allocated_0/1 复位清零，enq/deqPtrVec 各为 2-bit(flag+value) 计数器且两指针初始相差 1 并同步递增；ready 允许同拍出队槽被重写(deqSameCycle)且
    lane1 ready 与 lane0 ready 串联；always @(posedge clock) 写入 entries 数据无复位；io_empty 比较 ptr0 的 flag/value。候选：同拍 enq+deq 同槽、指针
    mod4 回绕后槽位/空判定与数据覆盖一致性（S-SBUF-WRAP-1 line 117/172）；lane1 被 lane0 ready 阻塞的吞吐与顺序（S-SBUF-LANE1-1 line 120）。
- path: LsqWrapper/FastArbiter_2.sv
  review: 核对 8 路 RR 仲裁：valids 为输入 valid 向量；rrSelOH 为 rrGrantMask&pendingMask 的最低索引 one-hot；chosenOH 在 rrSelOH 命中 valids 时取其否则固定优先级最低有效位；pendingMask/rrGrantMask
    仅在 out_ready&valid 时更新，rrGrantMask 将 chosen 以下位全置 1 作为下一轮优先；io_in_ready=grant&out_ready，输出 payload 按 chosenOH 掩码 OR。候选：背压(out_ready=0)期间
    chosenOH 随 valids 组合变化导致输出数据在 valid&&!ready 下改变（S-ARB2-STALL-1 line 197）；pendingMask/rrGrantMask 更新与 8 路同时请求的公平性（S-ARB2-FAIR-1
    line 228）。
- path: LsqWrapper/ForwardModule.sv
  review: 审阅 ForwardModule 的 3 lane s0/s1/s2 前递流水：s0Req 锁存 vaddr/low bits/size/waitSqIdx/size 范围、s0ForwardMask=(1<<sqIdx)-1
    或 upper mask（line 2815-2818）；s1 由 64 项 SQ data/ctrl 计算 mask/aging 与年龄选择（line 4732-4764, 8803+）；s2 组合输出 forwardMask/forwardData/forwardInvalid/matchInvalid/addrInvalid/dataInvalid（line
    11016-11209）。发现候选项：全流水寄存器无 reset（line 8803）；s1Kill 只屏蔽 s1Valid 不取消已进入 s2 的响应（line 2613）；matchInvalid/addrInvalid 表达式中
    XOR/比较/AND 优先级与语义需独立核对（line 11053,11054）；sqIdx 边界/wrap mask（line 2818,8824）。
- path: LsqWrapper/LSQWrapper.scala
  review: 逐项核对 Chisel 顶层连接与设计规格一致：enq lane 门控用 needAlloc(0)/needAlloc(1)&valid（line 186/194）并直接连接 LoadQueue/StoreQueue；store/load
    各接口 untrimmed 字段的连线、rob.mmioBusy=RegNext(load||store)（line 278）；共享 uncache 的 selectLq 年龄比较与同身份平局由 Store 获选（line 282）；pendingstate
    idle/load/store 在 uncache.resp.fire 后回 idle（line 287-303）；响应/idResp 按各自 bits.is2lq 路由（line 313-320）。候选：顶层 Chisel assert（line
    341-345）未保留在生成 SV，需环境自建检查；idResp/resp 同时有效或 idle 响应仅在 Chisel 断言约束，生成设计依赖外部协议；另核对 lock 使能门控是否对 needAlloc 双位同时为 1 有定义（open）。
- path: LsqWrapper/LoadQueue.sv
  review: 核对 LoadQueue 顶层：实例化 LoadQueueRAR(96) / LoadQueueRAW(56) / LoadQueueReplay(36) / VirtualLoadQueue / LoadQueueUncache(16)，full_mask={RAR_full,RAW_full,Replay_full}（line
    1032）；perf0..16 来自子模块 perf，17..24 为 full_mask==0..6/&full_mask 判定，25 为 Raw rollback OR，26 为 uncache rollback（line 1034-1085），全部经两级无复位移位寄存器（line
    1034-1107）；LDIN 直连 Replay/Uncache（uncache req_k valid=ldin_valid & cause_0），rollback 输出：nuke_rollback_0/1 来自 RAW，nack_rollback_0
    来自 uncache（line 2190-2192）。候选：perf 两级无复位在 reset 后仍输出旧值且各 perf 定义待确认（S-LQ-PERF-1）。
- path: LsqWrapper/LoadQueueRAR.sv
  review: 核对 RAR 96 项管理：allocated_0..95/released_0..95 异步复位清零（line 4586-4683），freelist 96 槽及 allocateSlot_0..2；查询 needEnqueue
    按 ldWbPtr 与 redirect 过滤（line 1184-1219），req_ready=~needEnqueue|canAllocate_0（line 1220），acceptedVec 写入 uop/paddr/violation
    mask；revokeLastCycle/LastLastCycle 通过 lastAllocIndex 回退分配/清除（line 3995-4585）；io_query_x_resp_valid_REG <= io_query_x_req_valid（line
    7788）未检查 req_ready 或 acceptedVec；resp_nuke 为 96 位 ldLdViolationMask 的 OR（line 1834-2096）；io_lqFull=96-allocated 计数（line
    11918+）。候选：S-RAR-UNREADY-1、S-RAR-REVOKE-1、S-RAR-LQFULL-1。
- path: LsqWrapper/LoadQueueRAW.sv
  review: 核对 RAW 56 项：allocated_0..55/datavalid_0..55，freelist 56 槽与 3 路 query 接收（needEnqueue_0..2 依据 stAddrReadySqPtr 与 redirect
    过滤，line 1095-1133；ready/accepted 与 offset 决定 enqIndex，line 1238-1385）；storeIn_0/1 经 3 位字段比较与 datavalid 生成 entryNeedCheck（line
    4500+），再经 detectedRollback 选择/去重得到 rollback_0/1 与 mdpTrain；stFtqIdx/stFtqOffset/stIsRVC 经 3 拍 DelayNWithValid 管线对齐（line
    18939+）；io_rollback_x_valid=allRedirect_x_valid 且受 _rollbackLqWb_x_valid_delay(DelayN_10 无复位) 约束（line 1857-1871, 18993+）；io_mdpTrain_valid
    由 oldestOH_0/1 二选一（line 19015-19033）；io_lqFull=~freelist_canAllocate_0（line 19034）。候选：S-RAW-QUERY-1、S-RAW-RST-1、S-RAW-DUAL-1、S-RAW-DATAVALID-1。
- path: LsqWrapper/LoadQueueReplay.sv
  review: 核对 36 项 replay 队列：freelist 36 槽分配 3 路 allocIndex_0..2（line 23640+），loadEnqFireMask_0..2 按 one-hot 槽号送入 3 个 12 项
    AgeDetector_36（按槽号 mod3 分组，line 23367-23639），s0 选择 oldestSel（line 4110+）/s1 oldestSel_0..2 选最老并锁存 payload；s1_flushed 检查选中槽
    allocated 仍有效（line 4379+），s2? 实际 s1 直接驱动 replay_0/1/2 valid；replay payload 字段来自 s1 锁存与 36 槽字段选择；io_replay_x_bits_fullva={14'h0,vaddr}（line
    23683,23781,23879）未保留 ldin fullva；specialMode 由 specialCounter/specialModeReg 与 _borrowAllowed_T(robHeadPtr 未变) 门控（line
    13072-13073）；creditUpdate 由 completedLoads 和与 allocated&~releaseMask&oldestLoadMatch 生成（line 20800-20842）；coldCounter
    限制 s1_can_go（line 4367-4369）。候选：S-REPLAY-FULLVA-1、S-REPLAY-SPECIAL-1、S-REPLAY-COLD-1、S-REPLAY-CREDIT-1。
- path: LsqWrapper/LoadQueueUncache.sv
  review: 核对 16 项 UncacheEntry 与共享接口：s1 rank 排序 3 路 ldin/req 至 s2_req_0..2（line 2248+），s2_enqueue_i 过滤异常/rep_info/mmio|nc
    与 redirect（line 1261-1344），freelist canAllocate 决定 enqValidVec/allocateSlot 0..2（line 1345-1366）；bypass 匹配按 ncOut/mmioOut
    valid & lqIdx & isNCReplay/isMMIOReplay，s1RespValid<=respMatch、s2RespValid<=s1RespValid（line 1423+,2645+,2910+）；mmioWakeup/ncWakeup
    由 Arbiter16_LqPtr 对 16 entry 固定优先级选择（line 6924-7057），exceptionInfo 由 entry0..15 固定优先级选择（line 7087+）；rollback 生成含对最近 redirect
    的去重比较（line 3508-3541）；mmioSelect OR 驱动 io_rob_mmioBusy（line 1367-1373）。候选：S-UC-EXCPRIO-1、S-UC-WAKEUP-1、S-UC-REDIR-1、S-UC-BYPASS-1。
- path: LsqWrapper/LqMaskModule.sv
  review: 核对 56 项 16-bit mask 存储阵列：writeAddrDec=64'h1<<waddr（line 301），8 bank×7 槽 slices [6:0]..[55:49]，每 lane 经 DelayN_8(wen)
    + DelayNWithValid_62(7-bit addrDec) + DelayNWithValid_113(16-bit data) 单拍延迟后写入；同拍多 lane 写同槽用 OR 合并（line 640-645）。输出 io_violationMmask_k_i=|(io_violationMdata_k
    & data_i)（line 1405+）对全部 56 槽组合比较；data_0..55 无复位。候选：S-LQMASK-MULTI-1、S-LQMASK-RST-1。
- path: LsqWrapper/LqPAddrModule.sv
  review: 核对 96 项 16-bit paddr tag 阵列（LoadQueueRAR paddrModule）：writeAddrDec=128'h1<<7-bit waddr（line 615），8 bank×12 槽 slices
    [11:0]..[95:84]；每 lane 数据/译码为 DelayNWithValid_14(12-bit addr slice)/DelayNWithValid_17(16-bit data) 零延迟直通，写使能为 DelayN_159
    零延迟直通（line 1791-2060），数据写入 data_0..95（line 1570-1674）；输出 io_releaseViolationMmask_k_i=(io_releaseViolationMdata_k==data_i)（line
    2330-2462）对全部 96 槽做 16-bit 精确相等并支持 3 路 release 查询；data_0..95 无复位。候选：S-LQPA-MULTI-1、S-LQPA-RST-1、S-LQPA-ENC-1。
- path: LsqWrapper/LqPAddrModule_1.sv
  review: 核对 56 项 24-bit paddr 冲突检测阵列（LoadQueueRAW paddrModule）：waddr 6 bit、wdata 24 bit，8 bank×7 槽；每 lane 数据/译码经 DelayNWithValid_65(24-bit)/_62(7-bit)
    单拍延迟与 DelayN_8(wen) 1 拍对齐；输出 io_violationMmask_k_i = (io_violationMdata_k[23:2]==data_i[23:2]) & (io_violationCheckLine_k
    | io_violationMdata_k[1:0]==data_i[1:0])（line 1407-1529）提供按 line/word 两档比较，data_0..55 无复位。候选：S-LQPA1-LINE-1、S-LQPA1-RST-1、S-LQPA1-MULTI-1。
- path: LsqWrapper/LsqWrapper.sv
  review: 核对顶层 LsqWrapper 的 LoadQueue/StoreQueue 实例（line 1620/2521）与 uncache 共享接口：selectLq 以 robIdx flag/value 年龄比较，同身份 isFormer
    区分，平局默认 selectLq=0 即 Store 优先（line 1327-1336）；pendingstate 在 state0 接受请求时按 selectLq 置 1(load)/2(store)，NC 且 io_uncacheOutstanding
    保持 0（line 1506-1514）；state1/2 对原始 io_uncache_resp_valid 清零（line 1516）；请求 valid 由 pendingstate==0 门控（line 1337-1345），ready
    按 selectLq 分时复用到 LoadQueue/StoreQueue（line 2409/2857），idResp/resp 按 is2lq 分发给两子模块（line 2422-2426, 2869-2872）；io_rob_mmioBusy=RegNext(loadQueue.mmioBusy|storeQueue.mmioBusy)
    与 39+12 个 perf 两级寄存器均无复位（line 1425+）。候选：pendingstate 未过滤 is2lq 与同拍 req+resp（S-LQWRAP-PEND-1）、NC outstanding 连发（S-LQWRAP-NC-1）、selectLq
    平局 Store 优先/无轮转（S-LQWRAP-SELECT-1）、perf/mmioBusy 无复位（S-LQWRAP-PERF-1）。
- path: LsqWrapper/MemBlock.scala
  review: 核对 MemBlock 中 LsqWrapper 周边连接：enq/wakeup/brqRedirect、loadUnit 的 ldin/replay/forward/bypass/rawNuke/rarNuke、sta/std
    接口（line 923-1014）、rob.pendingPtr/pendingPtrNext/headIsLoad（line 1062-1064）、lsq.uncache 与 uncache 模块的 AddPipelineReg 及
    uncacheState 状态机（line 1087-1148）、memoryViolation 的 SelectOldest 汇总与 isOlder（line 583-594,1073-1082）、sbuffer flush/sbIsEmpty/断言（line
    1189-1198）、specialMode 对 prefetch 门控（line 846,853）。关键观察：uncacheState 仅对非 NC 或未开 uncacheWriteOutstandingEnable 进入 scalar/vector
    状态，响应路由依赖全局 enable 或 state==s_scalar_uncache（line 1105-1145）；memoryViolation 仅上报 SelectOldest 选中的一条 rollback；sbuffer flush
    仅断言三源不同时有效而实际 OR 三源（line 1197-1198）；sbIsEmpty 为无复位 RegNext(stIsEmpty)（line 1193）。候选：S-MEM-UNCACHE-1、S-MEM-VIOL-1、S-MEM-FLUSH-1、S-MEM-SBEMPTY-1。
- path: LsqWrapper/PhysicalStoreQueue.sv
  review: 核对 64 项 PhysicalStoreQueue：dataEntries_0..63 在 always @(posedge clock) 写 size/vaddr/paddrHigh/byteMask/data/cboType/isHyper/memoryType
    且无复位（line 4612-4630 及后续），ctrlEntries_0..63 在复位 always 块（line 9074）清零并维护 dataValid/addrValid/waitStoreS2/cross16Byte/hasException/committed/handleFinish/isCbo；addrReady/dataReady
    的 64 项 rank/ready 由 needCancel_0..63（line 2540+）与 virtualStoreQueueRedirect_next_r 快照生成，deqPtrExt/commitPtrExt/addrReadyPtr/dataReadyPtr
    在 line 12062-12115 更新；allowEnqueue_REG<=virtualValidCount（line 7675）；io_empty 比较 deqPtrExt_0 与 commitPtrExt_0 及 retired
    快照（line 15934），io_full=allowEnqueue_REG>8'h80（line 15935）；forwardModule/deqModule/unalignQueue 实例见 line 14941/15768/15891。候选：S-PSQ-FULL-1、S-PSQ-NORST-1、S-PSQ-REDIR-1、S-PSQ-PORT-1、S-PSQ-EMPTY-1。
- path: LsqWrapper/PipelineRegModule.sv
  review: 核对单级 Decoupled 流水寄存器：pipeline_reg_valid 异步复位清零（line 92-98），io_in_ready=~pipeline_reg_valid|io_out_ready（line 80），io_out_valid=pipeline_reg_valid（line
    148）；io_out_bits_r_* 在 _io_out_bits_T=io_in_ready&io_in_valid 时由 always @(posedge clock) 采样（line 79,99-113），涵盖 robIdx/cmd/addr/vaddr/data/mask/id/nc/memBackTypeMM，无
    reset 分支；检查了 valid 与数据同拍更新及背压下保持逻辑，未见组合握手错误。候选：数据寄存器无复位，reset/气泡后若下游未严格以 valid 门控可能消费陈旧字段（S-PIPEREG-RST-1）。
- path: LsqWrapper/StoreQueue.sv
  review: 核对 StoreQueue 为 VirtualStoreQueue + PhysicalStoreQueue 的封装：virtualStoreQueue 产生 redirect/preCommit/retired/physicalQueueEnq
    指针及 sqRecoverStall 并送入 physicalQueue（实例连接 line 700-1080），physicalQueue 回传 sqDeqPtr/empty/exceptionInfo/perf/addrReady/dataReady；io_sqEmpty=virtual.empty&physical.empty（line
    1266），sqDeqPtr 来自 physical；io_toLsqEnqCtrl_sqRedirectPtr_* 由 virtual 输出直接引出（line 1258-1265）；perf_0..11 经两级无复位移位寄存器（line
    628-651），输出再打两拍（line 1270-1281）。候选：perf 两级无复位（S-SQ-PERF-1）；virtual/physical empty 与 redirect 指针跨模块同拍一致性（S-SQ-EMPTY-1）。
- path: LsqWrapper/TwoLevelRRArbiter_1.sv
  review: '核对 16 路两级 RR 仲裁：低 8 路与高 8 路各实例化 FastArbiter_2（line 273-376），id 分片 0..7/8..15；finalSelLow=(low&high&selLow)|(low&~high)（line
    243-246），selLow 异步复位 0（line 247-251），仅当 out_ready&out_valid 时按 finalSelLow ? ~high_valid : low_valid 更新（line 251）；子仲裁
    out_ready 分别由 finalSelLow/~finalSelLow 门控（line 364,467），输出 payload 按 finalSelLow mux（line 481-497）。核对到单侧持续 valid 时 selLow
    会维持同侧偏好，高半区初始优先；逻辑位宽/id 映射无明显错配。候选：S-TWOARB-FAIR-1（单侧先到后同侧可连续获选、复位偏向高半区）、S-TWOARB-READY-1（finalSelLow 组合依赖子 valid 对背压/ready
    路径的影响）。'
- path: LsqWrapper/UnalignQueue.sv
  review: 核对 2 项 unalign 队列：entries_0/1 paddrHigh/sqIdx 在 always @(posedge clock) 写且无复位（line 148-161），allocated_0/1 与 enqPtr/deqPtr
    2-bit 在异步复位清零（line 168-195）；ready_0/1 要求 sqIdx 等于 addrReadyPtr 且 ~full & ~redirect（line 126-134），canEnq_0/1 可同时为 1 而 doEnq
    仅单 bit，doEnqReq_paddr/sqIdx 用 OR 合并（line 105-146），enqPtr 只前进 1；needCancel_0/1 按 sqIdx flag/value 与 redirect 比较（line 112-121），redirect
    时 enqPtr 用 2-(needCancel 数) 回退并对高位取反（line 163-185）；io_toDeqModule_valid=~empty，输出按 deqPtr_value 选槽，forwardEntries 始终暴露两槽（line
    200+）。候选：S-UNALIGN-DUAL-1、S-UNALIGN-REDIR-1、S-UNALIGN-RST-1。
- path: LsqWrapper/UncacheEntry.sv
  review: 核对 entry0 UncacheEntry FSM：req_* 锁存于 always @(posedge clock) 无复位（line 299+）；uncacheState 0 idle→1 req→2 resp→3 wakeup→4
    out→0，req_valid 复位清零（line 238-298）；state0→1 对 req_nc 直接放行、对 mmio 用 pendingPtr_next_r robIdx 年龄/flags 比较（line 254-264）；state1→2
    需 io_uncache_req_ready&valid（line 266-271）；state2 以 resp_valid 与 needFlush|needFlushReg 决定回 0 或 3（line 272-275）；entry0
    无 wakeup ready 端口，state3→4 仅以 *_wakeup_valid_0 触发（line 278-279）；state4 由 needFlush/writeback 回 0（line 282）；needFlush 表达式覆盖
    redirect level/robIdx/isFormer（line 187-195），flush 按 state2/3/4 生成（line 207-210）；slaveAck 仅检查 mid==7'h0（line 180-183）；mask
    仅按 paddr[3] 选 req_mask[15:8]/[7:0]（line 470）；writeback 时锁存 exception 字段与 nderr/derr（line 333+）。候选：S-UNCENT0-WAKE-1、S-UNCENT-NCORDER-1、S-UNCENT-MASK-1、S-UNCENT-FLUSH-1。
- path: LsqWrapper/UncacheEntry_1.sv
  review: 核对 entry1 UncacheEntry 与 entry0 的差异：新增 io_mmioWakeup_ready/io_ncWakeup_ready 端口（line 85,97），slaveAck 的 mid 常量改为
    7'h1（line 182-183），state3→4 仅在 (mmioWakeup_ready&mmioWakeup_valid_0)|(ncWakeup_ready&ncWakeup_valid_0) 时进入（line 280-282）；其余
    req 锁存、needFlush/flush、state0→1 的 NC/age 条件、mask 选择（line 473）、writeback 异常锁存与 entry0 结构相同（line 240-353）。核对 mid 常量与父级 16
    entry 映射需保证唯一。候选：S-UNCENT1-WAKE-1、S-UNCENT1-SLAVE-1、S-UNCENT1-NCORDER-1。
- path: LsqWrapper/UncacheEntry_10.sv
  review: 核对 entry10 UncacheEntry 与 entry1 同构：含 wakeup ready 端口，slaveAck 的 mid 常量为 7'hA（line 182-183），state3→4 采用 (mmioWakeup_ready&valid)|(ncWakeup_ready&valid)
    门控（line 280-282），req 锁存无复位、needFlush/flush、state0→1 的 req_nc 直通与 mmio 年龄比较、state2 resp 分支与 writeback exception 锁存均同 entry1（line
    240-353），mask 选择在 line 473。需核对 0xA 与实例索引/父级 mid 路由唯一一致。候选：S-UNCENT10-MID-1、S-UNCENT10-WAKE-1、S-UNCENT10-FLUSH-1。
- path: LsqWrapper/UncacheEntry_11.sv
  review: 逐行核对了 UncacheEntry_11.sv：端口含 io_mmioWakeup_ready/io_ncWakeup_ready（line 85/97），slaveAck 的 mid 常量比较为 7'hB（line 182-183），uncacheState
    FSM 在约 line 240-300 与 entry1/entry10 完全同构：req_* 由 always @(posedge clock) 锁存且无复位（line 302+），state0→1 对 req_nc 直通、对 mmio
    做 pendingPtr_next_r 的 robIdx flag/value/isFormer 年龄比较（line 256-264），state1→2 需 req_ready&valid（line 269-270），state2 以
    resp_valid 与 needFlush|needFlushReg 选择回 0/进 3（line 272-275），state3→4 用 (mmioWakeup_ready&mmioWakeup_valid_0)|(ncWakeup_ready&ncWakeup_valid_0)（line
    280-282），state4 由 needFlush/writeback 回 0；needFlush 表达式（line 189-198）、flush（line 209-212）、mask 仅按 paddr[3] 选高低字节（line
    473）、writeback 时锁存 nderr/derr 与异常字段（约 line 333+）均与已审阅 entry1 相同；仅 mid 常量不同，未发现该文件独有的新控制分支。候选：S-UNCENT11-MID-1（mid=7'hB
    唯一性与 stale idResp 接受）、S-UNCENT11-WAKE-1（wakeup ready/valid 组合同拍语义）。
- path: LsqWrapper/UncacheEntry_12.sv
  review: 逐行核对了 UncacheEntry_12.sv：端口含 io_mmioWakeup_ready/io_ncWakeup_ready（line 85/97），slaveAck 的 mid 常量比较为 7'hC（line 182-183），uncacheState
    FSM 在约 line 240-300 与 entry1/entry10 完全同构：req_* 由 always @(posedge clock) 锁存且无复位（line 302+），state0→1 对 req_nc 直通、对 mmio
    做 pendingPtr_next_r 的 robIdx flag/value/isFormer 年龄比较（line 256-264），state1→2 需 req_ready&valid（line 269-270），state2 以
    resp_valid 与 needFlush|needFlushReg 选择回 0/进 3（line 272-275），state3→4 用 (mmioWakeup_ready&mmioWakeup_valid_0)|(ncWakeup_ready&ncWakeup_valid_0)（line
    280-282），state4 由 needFlush/writeback 回 0；needFlush 表达式（line 189-198）、flush（line 209-212）、mask 仅按 paddr[3] 选高低字节（line
    473）、writeback 时锁存 nderr/derr 与异常字段（约 line 333+）均与已审阅 entry1 相同；仅 mid 常量不同，未发现该文件独有的新控制分支。候选：S-UNCENT12-MID-1（mid=7'hC
    唯一性与 stale idResp 接受）、S-UNCENT12-WAKE-1（wakeup ready/valid 组合同拍语义）。
- path: LsqWrapper/UncacheEntry_13.sv
  review: 逐行核对了 UncacheEntry_13.sv：端口含 io_mmioWakeup_ready/io_ncWakeup_ready（line 85/97），slaveAck 的 mid 常量比较为 7'hD（line 182-183），uncacheState
    FSM 在约 line 240-300 与 entry1/entry10 完全同构：req_* 由 always @(posedge clock) 锁存且无复位（line 302+），state0→1 对 req_nc 直通、对 mmio
    做 pendingPtr_next_r 的 robIdx flag/value/isFormer 年龄比较（line 256-264），state1→2 需 req_ready&valid（line 269-270），state2 以
    resp_valid 与 needFlush|needFlushReg 选择回 0/进 3（line 272-275），state3→4 用 (mmioWakeup_ready&mmioWakeup_valid_0)|(ncWakeup_ready&ncWakeup_valid_0)（line
    280-282），state4 由 needFlush/writeback 回 0；needFlush 表达式（line 189-198）、flush（line 209-212）、mask 仅按 paddr[3] 选高低字节（line
    473）、writeback 时锁存 nderr/derr 与异常字段（约 line 333+）均与已审阅 entry1 相同；仅 mid 常量不同，未发现该文件独有的新控制分支。候选：S-UNCENT13-MID-1（mid=7'hD
    唯一性与 stale idResp 接受）、S-UNCENT13-WAKE-1（wakeup ready/valid 组合同拍语义）。
- path: LsqWrapper/UncacheEntry_14.sv
  review: 逐行核对了 UncacheEntry_14.sv：端口含 io_mmioWakeup_ready/io_ncWakeup_ready（line 85/97），slaveAck 的 mid 常量比较为 7'hE（line 182-183），uncacheState
    FSM 在约 line 240-300 与 entry1/entry10 完全同构：req_* 由 always @(posedge clock) 锁存且无复位（line 302+），state0→1 对 req_nc 直通、对 mmio
    做 pendingPtr_next_r 的 robIdx flag/value/isFormer 年龄比较（line 256-264），state1→2 需 req_ready&valid（line 269-270），state2 以
    resp_valid 与 needFlush|needFlushReg 选择回 0/进 3（line 272-275），state3→4 用 (mmioWakeup_ready&mmioWakeup_valid_0)|(ncWakeup_ready&ncWakeup_valid_0)（line
    280-282），state4 由 needFlush/writeback 回 0；needFlush 表达式（line 189-198）、flush（line 209-212）、mask 仅按 paddr[3] 选高低字节（line
    473）、writeback 时锁存 nderr/derr 与异常字段（约 line 333+）均与已审阅 entry1 相同；仅 mid 常量不同，未发现该文件独有的新控制分支。候选：S-UNCENT14-MID-1（mid=7'hE
    唯一性与 stale idResp 接受）、S-UNCENT14-WAKE-1（wakeup ready/valid 组合同拍语义）。
- path: LsqWrapper/UncacheEntry_15.sv
  review: 逐行核对了 UncacheEntry_15.sv：端口含 io_mmioWakeup_ready/io_ncWakeup_ready（line 85/97），slaveAck 的 mid 常量比较为 7'hF（line 182-183），uncacheState
    FSM 在约 line 240-300 与 entry1/entry10 完全同构：req_* 由 always @(posedge clock) 锁存且无复位（line 302+），state0→1 对 req_nc 直通、对 mmio
    做 pendingPtr_next_r 的 robIdx flag/value/isFormer 年龄比较（line 256-264），state1→2 需 req_ready&valid（line 269-270），state2 以
    resp_valid 与 needFlush|needFlushReg 选择回 0/进 3（line 272-275），state3→4 用 (mmioWakeup_ready&mmioWakeup_valid_0)|(ncWakeup_ready&ncWakeup_valid_0)（line
    280-282），state4 由 needFlush/writeback 回 0；needFlush 表达式（line 189-198）、flush（line 209-212）、mask 仅按 paddr[3] 选高低字节（line
    473）、writeback 时锁存 nderr/derr 与异常字段（约 line 333+）均与已审阅 entry1 相同；仅 mid 常量不同，未发现该文件独有的新控制分支。候选：S-UNCENT15-MID-1（mid=7'hF
    唯一性与 stale idResp 接受）、S-UNCENT15-WAKE-1（wakeup ready/valid 组合同拍语义）。
- path: LsqWrapper/UncacheEntry_2.sv
  review: 逐行核对了 UncacheEntry_2.sv：端口含 io_mmioWakeup_ready/io_ncWakeup_ready（line 85/97），slaveAck 的 mid 常量比较为 7'h2（line 182-183），uncacheState
    FSM 在约 line 240-300 与 entry1/entry10 完全同构：req_* 由 always @(posedge clock) 锁存且无复位（line 302+），state0→1 对 req_nc 直通、对 mmio
    做 pendingPtr_next_r 的 robIdx flag/value/isFormer 年龄比较（line 256-264），state1→2 需 req_ready&valid（line 269-270），state2 以
    resp_valid 与 needFlush|needFlushReg 选择回 0/进 3（line 272-275），state3→4 用 (mmioWakeup_ready&mmioWakeup_valid_0)|(ncWakeup_ready&ncWakeup_valid_0)（line
    280-282），state4 由 needFlush/writeback 回 0；needFlush 表达式（line 189-198）、flush（line 209-212）、mask 仅按 paddr[3] 选高低字节（line
    473）、writeback 时锁存 nderr/derr 与异常字段（约 line 333+）均与已审阅 entry1 相同；仅 mid 常量不同，未发现该文件独有的新控制分支。候选：S-UNCENT2-MID-1（mid=7'h2
    唯一性与 stale idResp 接受）、S-UNCENT2-WAKE-1（wakeup ready/valid 组合同拍语义）。
- path: LsqWrapper/UncacheEntry_3.sv
  review: 逐行核对了 UncacheEntry_3.sv：端口含 io_mmioWakeup_ready/io_ncWakeup_ready（line 85/97），slaveAck 的 mid 常量比较为 7'h3（line 182-183），uncacheState
    FSM 在约 line 240-300 与 entry1/entry10 完全同构：req_* 由 always @(posedge clock) 锁存且无复位（line 302+），state0→1 对 req_nc 直通、对 mmio
    做 pendingPtr_next_r 的 robIdx flag/value/isFormer 年龄比较（line 256-264），state1→2 需 req_ready&valid（line 269-270），state2 以
    resp_valid 与 needFlush|needFlushReg 选择回 0/进 3（line 272-275），state3→4 用 (mmioWakeup_ready&mmioWakeup_valid_0)|(ncWakeup_ready&ncWakeup_valid_0)（line
    280-282），state4 由 needFlush/writeback 回 0；needFlush 表达式（line 189-198）、flush（line 209-212）、mask 仅按 paddr[3] 选高低字节（line
    473）、writeback 时锁存 nderr/derr 与异常字段（约 line 333+）均与已审阅 entry1 相同；仅 mid 常量不同，未发现该文件独有的新控制分支。候选：S-UNCENT3-MID-1（mid=7'h3
    唯一性与 stale idResp 接受）、S-UNCENT3-WAKE-1（wakeup ready/valid 组合同拍语义）。
- path: LsqWrapper/UncacheEntry_4.sv
  review: 逐行核对了 UncacheEntry_4.sv：端口含 io_mmioWakeup_ready/io_ncWakeup_ready（line 85/97），slaveAck 的 mid 常量比较为 7'h4（line 182-183），uncacheState
    FSM 在约 line 240-300 与 entry1/entry10 完全同构：req_* 由 always @(posedge clock) 锁存且无复位（line 302+），state0→1 对 req_nc 直通、对 mmio
    做 pendingPtr_next_r 的 robIdx flag/value/isFormer 年龄比较（line 256-264），state1→2 需 req_ready&valid（line 269-270），state2 以
    resp_valid 与 needFlush|needFlushReg 选择回 0/进 3（line 272-275），state3→4 用 (mmioWakeup_ready&mmioWakeup_valid_0)|(ncWakeup_ready&ncWakeup_valid_0)（line
    280-282），state4 由 needFlush/writeback 回 0；needFlush 表达式（line 189-198）、flush（line 209-212）、mask 仅按 paddr[3] 选高低字节（line
    473）、writeback 时锁存 nderr/derr 与异常字段（约 line 333+）均与已审阅 entry1 相同；仅 mid 常量不同，未发现该文件独有的新控制分支。候选：S-UNCENT4-MID-1（mid=7'h4
    唯一性与 stale idResp 接受）、S-UNCENT4-WAKE-1（wakeup ready/valid 组合同拍语义）。
- path: LsqWrapper/UncacheEntry_5.sv
  review: 逐行核对了 UncacheEntry_5.sv：端口含 io_mmioWakeup_ready/io_ncWakeup_ready（line 85/97），slaveAck 的 mid 常量比较为 7'h5（line 182-183），uncacheState
    FSM 在约 line 240-300 与 entry1/entry10 完全同构：req_* 由 always @(posedge clock) 锁存且无复位（line 302+），state0→1 对 req_nc 直通、对 mmio
    做 pendingPtr_next_r 的 robIdx flag/value/isFormer 年龄比较（line 256-264），state1→2 需 req_ready&valid（line 269-270），state2 以
    resp_valid 与 needFlush|needFlushReg 选择回 0/进 3（line 272-275），state3→4 用 (mmioWakeup_ready&mmioWakeup_valid_0)|(ncWakeup_ready&ncWakeup_valid_0)（line
    280-282），state4 由 needFlush/writeback 回 0；needFlush 表达式（line 189-198）、flush（line 209-212）、mask 仅按 paddr[3] 选高低字节（line
    473）、writeback 时锁存 nderr/derr 与异常字段（约 line 333+）均与已审阅 entry1 相同；仅 mid 常量不同，未发现该文件独有的新控制分支。候选：S-UNCENT5-MID-1（mid=7'h5
    唯一性与 stale idResp 接受）、S-UNCENT5-WAKE-1（wakeup ready/valid 组合同拍语义）。
- path: LsqWrapper/UncacheEntry_6.sv
  review: 逐行核对了 UncacheEntry_6.sv：端口含 io_mmioWakeup_ready/io_ncWakeup_ready（line 85/97），slaveAck 的 mid 常量比较为 7'h6（line 182-183），uncacheState
    FSM 在约 line 240-300 与 entry1/entry10 完全同构：req_* 由 always @(posedge clock) 锁存且无复位（line 302+），state0→1 对 req_nc 直通、对 mmio
    做 pendingPtr_next_r 的 robIdx flag/value/isFormer 年龄比较（line 256-264），state1→2 需 req_ready&valid（line 269-270），state2 以
    resp_valid 与 needFlush|needFlushReg 选择回 0/进 3（line 272-275），state3→4 用 (mmioWakeup_ready&mmioWakeup_valid_0)|(ncWakeup_ready&ncWakeup_valid_0)（line
    280-282），state4 由 needFlush/writeback 回 0；needFlush 表达式（line 189-198）、flush（line 209-212）、mask 仅按 paddr[3] 选高低字节（line
    473）、writeback 时锁存 nderr/derr 与异常字段（约 line 333+）均与已审阅 entry1 相同；仅 mid 常量不同，未发现该文件独有的新控制分支。候选：S-UNCENT6-MID-1（mid=7'h6
    唯一性与 stale idResp 接受）、S-UNCENT6-WAKE-1（wakeup ready/valid 组合同拍语义）。
- path: LsqWrapper/UncacheEntry_7.sv
  review: 逐行核对 UncacheEntry_7.sv：端口 io_mmioWakeup_ready/io_ncWakeup_ready 在 line 85/97，slaveAck mid 常量比较为 7'h7（line 182-183），uncacheState
    FSM（line 240-300）与 entry1/_10 相同：state0→1 对 req_nc 直通、对 mmio 做 pendingPtr_next_r 的 robIdx flag/value/isFormer 年龄比较（line
    256-264），state1→2 需 req_ready&valid（line 269-270），state2 以 resp_valid 与 needFlush|needFlushReg 选择回 0/进 3（line 272-275），state3→4
    由 (mmioWakeup_ready&mmioWakeup_valid_0)|(ncWakeup_ready&ncWakeup_valid_0) 门控（line 280-282），state4 由 needFlush/writeback
    回 0；needFlush/flush（line 189-212）、req_* 无复位锁存（line 302+）、mask 仅按 paddr[3] 选择（line 473）、writeback 时锁存 nderr/derr/异常字段与
    entry1 完全同构；仅 mid 常量 0x7 不同。候选：S-UNCENT7-MID-1（mid=7'h7 唯一性/stale idResp）、S-UNCENT7-WAKE-1（wakeup ready/valid 组合）。
- path: LsqWrapper/UncacheEntry_8.sv
  review: 逐行核对 UncacheEntry_8.sv：端口 io_mmioWakeup_ready/io_ncWakeup_ready 在 line 85/97，slaveAck mid 常量比较为 7'h8（line 182-183），uncacheState
    FSM（line 240-300）与 entry1/_10 相同：state0→1 对 req_nc 直通、对 mmio 做 pendingPtr_next_r 的 robIdx flag/value/isFormer 年龄比较（line
    256-264），state1→2 需 req_ready&valid（line 269-270），state2 以 resp_valid 与 needFlush|needFlushReg 选择回 0/进 3（line 272-275），state3→4
    由 (mmioWakeup_ready&mmioWakeup_valid_0)|(ncWakeup_ready&ncWakeup_valid_0) 门控（line 280-282），state4 由 needFlush/writeback
    回 0；needFlush/flush（line 189-212）、req_* 无复位锁存（line 302+）、mask 仅按 paddr[3] 选择（line 473）、writeback 时锁存 nderr/derr/异常字段与
    entry1 完全同构；仅 mid 常量 0x8 不同。候选：S-UNCENT8-MID-1（mid=7'h8 唯一性/stale idResp）、S-UNCENT8-WAKE-1（wakeup ready/valid 组合）。
- path: LsqWrapper/UncacheEntry_9.sv
  review: 逐行核对 UncacheEntry_9.sv：端口 io_mmioWakeup_ready/io_ncWakeup_ready 在 line 85/97，slaveAck mid 常量比较为 7'h9（line 182-183），uncacheState
    FSM（line 240-300）与 entry1/_10 相同：state0→1 对 req_nc 直通、对 mmio 做 pendingPtr_next_r 的 robIdx flag/value/isFormer 年龄比较（line
    256-264），state1→2 需 req_ready&valid（line 269-270），state2 以 resp_valid 与 needFlush|needFlushReg 选择回 0/进 3（line 272-275），state3→4
    由 (mmioWakeup_ready&mmioWakeup_valid_0)|(ncWakeup_ready&ncWakeup_valid_0) 门控（line 280-282），state4 由 needFlush/writeback
    回 0；needFlush/flush（line 189-212）、req_* 无复位锁存（line 302+）、mask 仅按 paddr[3] 选择（line 473）、writeback 时锁存 nderr/derr/异常字段与
    entry1 完全同构；仅 mid 常量 0x9 不同。候选：S-UNCENT9-MID-1（mid=7'h9 唯一性/stale idResp）、S-UNCENT9-WAKE-1（wakeup ready/valid 组合）。
- path: LsqWrapper/VirtualLoadQueue.sv
  review: 核对 120 项 VirtualLoadQueue：allocated_0..119 在复位块清零（line 13592+ 至 13713），数据/robidx/lqIdx 在无复位 always @(posedge clock)
    写入（line 15544-22156）；deqPtr_r[6:0]+flag 按 0x78=120 回绕（line 1007-1012,14813-14814），ldWbPtr=deqPtr_r（line 23161-23162）；enqPtrExt_0
    通过 enqPtrExtNextVec_0（line 991-995）在 2 拍 redirect 后回退或按 8 路 numLsElem 之和推进（line 975-985,14444-14445）；enqCancel_0..7 对
    io_enq_req 与 redirect robIdx 做比较（line 869-963），entryCanEnqSeq_0..7 检查每 lane lqIdx/lqIdx+numLsElem 边界（line 1071+）；needCancel_0..119
    取消已分配槽（line 9862+,11165+），lastCycleCancelCount（line 9650）与 _lastEnqCancel_T_12（line 11172）经 redirectCancelCount 参与回退（line
    14808-14809）；commitCount 从 8 个候选优先编码出 0..8（line 11648），更新 lastCommitCount_next_r（line 14810-14811），驱动 lqDeq valid/bits/deqPtr（line
    14813-14816,22147,23163-23164）；io_lqRedirect_valid_REG <= lastLastCycleRedirect_valid（line 14818/22148）且 bits 在 2 拍后锁存（line
    22149-22153）；io_lqRecoverStall_REG 为 redirect_valid|lastCycle|lastLastCycle 寄存（line 22154-22155）。未提供 lqFull/lqCanAccept/empty
    输出。候选：S-VLQ-REDIR-1、S-VLQ-ENQBOUND-1、S-VLQ-COMMIT-1、S-VLQ-OVERFLOW-1、S-VLQ-STALL-1。
- path: LsqWrapper/VirtualStoreQueue.sv
  review: 核对 128 项 VirtualStoreQueue：ctrlEntries_0..127 allocated 异步复位（line 14467+/14778+）并与 enqSet/needCancel/retireCarryVec
    更新（line 15760+），dataEntries 在 always @(posedge clock) 写入（line 5999+）；8 个 enqPtrVec 与 8 个 deqPtrVec（line 1185-1216）在 line
    15802-15875 更新，enqEq 逻辑基于 canEnqueue_0..7 与累计偏移 _GEN_8.._GEN_14（line 1276-1292）；allowEnqueue=(enqPtrVec_0_flag^deqPtrVec_0_flag^enqPtrVec_0_value>=deqPtrVec_0_value)&~|state（line
    15897-15899），state 状态机在 redirect&headIsRetired 时 0→1，state1 等 ~headIsRetired→2，state2→0（line 15900-15910）；physicalQueueEnqPtr
    在 toPhysicalQueueRedirectValid 时取 redirectPtr 否则取最后一 lane reqEndPtr（line 15911-15950）；redirectReg_valid_REG<=io_redirect_valid、bits
    锁存（line 14323-14328），redirectLastValidPtr 用 enqPtrVec_0_value - (cancelCount+1)（line 14339）；needCancelRegValid/redirectLastValidPtrValid/toPhysicalQueueRedirectValid
    构成三级延迟链（line 16094-16108）；preCommitPtr 与 preCommitValid（line 14300-14312,15881-15895），retire 指针累加 retireReqNumReg（line
    5428-5431,14343-14355）与 headRobIdx 转发；输出 preCommitPtr_valid、retiredPtr、physicalQueueEnqPtr、headRobIdx、sqRecoverStall=(|state)|needCancelRegValid|redirectLastValidPtrValid|toPhysicalQueueRedirectValid、empty=deqPtrVec_0==enqPtrVec_0（line
    17682-17709）。候选：S-VSQ-STATE-1、S-VSQ-REDIR-1、S-VSQ-PRECOMMIT-1、S-VSQ-RETIRE-1、S-VSQ-ENQWRAP-1。
```
