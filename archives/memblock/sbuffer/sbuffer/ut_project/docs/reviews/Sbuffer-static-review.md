
# Sbuffer 静态候选审查

## 逐源与待确认事项

本轮按盘点结果逐份阅读真实生成 RTL 与 Scala 源码，并对照 `ut_project/docs/spec/design/Sbuffer.md` 的控制、状态、位宽与时序要求记录可疑点。本阶段只提出可证伪候选与后续定向实验，不声称任何候选已动态确认，也不把源码断言视为生成 RTL 中实际存在的保护。已确认生成 RTL 中不含 `assert` 检查（Scala 中的互斥/范围/不变量断言在生成时被移除）。

- `Sbuffer/Sbuffer.scala`：逐项核对入队 ready/merge/insert、同拍双端口 sameTag 与 secondInsertVec、SbufferData 2 拍写流水、blockDcacheWrite、替换/排空状态机、hit_resp/replay_resp、3 路 forward 管线与 mismatch、两级空信号和性能输出。发现 replay 计数清零被递增条件覆盖、重分配未清 w_timeout/missqReplayCount、x_drain_all 使用实时 flush.isCmo、同拍同 ptag 异 vtag 新行未触发 uarch drain、blockDcacheWrite 基于组合 s0 索引等疑点；详见候选项。
- `Sbuffer/Sbuffer.sv`：按生成端口 `Sbuffer/Sbuffer.sv:46-213` 核对实际物理面（无 vecValid、physicalStoreQueueFull、store_prefetch、memSetPattenDetected、diffStore、hartId；dcache.req 无 cmd），核对生成后的状态更新、命中/重放 id 只解码低 4 位、missqReplayTimeOutMask 只看 count[4]&w_timeout、dcache.req.valid 受 shouldWaitWriteFinish_last_REG 门控、forward 两级寄存器与 ptag/vtag mismatch 对齐。确认生成 RTL 未保留 Scala assert；确认 data 寄存于时钟沿但 mask 置位/清零和端口 1 覆盖优先级由生成语句决定。
- `Sbuffer/SbufferData.sv`：核对 2 路写请求的 per-line s1/s2 写流水、line_write_buffer_data/mask/wline/offset 捕获、写字节门控（mask 按相对字节且 vwordOffset 只取低 2 位、wline 全行写）、data 不复位与 mask 复位/清理、端口 1 覆盖端口 0 的生成优先级（`data_0_0_0` 的 if/else if 及 mask OR）、hit_resp 触发的 line_mask_clean_flag 寄存器延迟。未发现超出上述候选范围的独立新疑点；写流水相位和同拍写入可见性与 Sbuffer.scala 的 forward/blockDcacheWrite 候选一起验证。
- `Sbuffer/MemBlock.scala`：核对 Sbuffer 实例连接（`MemBlock.scala:579-581`）、forward 端口 `MemBlock.scala:936-944`、store_prefetch `1027-1028`、lsq/dcache/force_write/diffStore 连接 `1158-1187`、flush 合并 `1188-1200`、atomics/lsq 的 empty 反馈 `1236,1253`。确认 `flush.valid/isCmo` 是 RegNext 合并输出且 assert 只排除三者同时（`1197`），构成上游来源合并与 isCmo 生命周期的候选；还确认生成顶层裁剪的若干 Scala 端口在此仍被驱动，属于观察精度缺口 OBS-01..OBS-15，不作为本 DUT 已观察行为。

```yaml
kind: static_review
dut: Sbuffer
sources:
  - path: Sbuffer/Sbuffer.scala
    review: 已逐项阅读 1034 行 Chisel 源码，核对 HasSbufferConst、SbufferData 写流水、入队 ready/merge/insert 与同拍双端口、状态机/empty/eviction、s1 写请求与 blockDcacheWrite、hit_resp/replay_resp、forward 管线与 mismatch、difftest/perf 连接；候选见列表。
  - path: Sbuffer/Sbuffer.sv
    review: 已核对生成顶层端口 46-213 行及各逻辑块（入队 ready 2896-2906、状态更新 10981-11270 与 13745-13775、missq timeout 2627-2667、s1 valid/shouldWaitWriteFinish 3228-3254 与 14286-14294、状态机 13400-13408、forward 捕获 11402-11953 与 mismatch 5533-5566、dcache payload 19069-19204）；候选见列表。
  - path: Sbuffer/SbufferData.sv
    review: 已核对 2 路 writeReq 的 line_write_buffer 与 s1/s2 写使能（4177-4380、18887-18918）、写字节掩码/wline 条件、data 不复位而 mask 复位及清理优先级（11057-11061、15347-16426）、端口 1 覆盖端口 0 的生成顺序；候选引用该写流水相位。
  - path: Sbuffer/MemBlock.scala
    review: 已核对 Sbuffer 实例、lsq/dcache/csr/force_write/mshr_store_empty 连接与 flush 三源 RegNext 合并（579-581、936-944、1027-1028、1158-1200、1236、1253）；记录上游合并/互斥候选与端口裁剪观察缺口。
candidates:
- id: S-REPLAY-RESET-PRIORITY
  source: Sbuffer/Sbuffer.scala
  line: 763
  hypothesis: 同一行 w_timeout&&state_inflight 且 missqReplayCount 未到 bit4 时，后发生的 replay_resp 不会把计数清零，而是被循环内递增赋值覆盖，导致再次 replay_resp
    不能重置等待窗口
  status: unconfirmed
  evidence: 当前全量 run results/20261226T061620Z-1a45de91 中 tests/test_scenario_templates.py::test_scenario_rsp_02_replay_resend_and_window
    的 M-RSP-02-COUNT-RESET 原始 FAIL（BUG-002-CASE-001）：第二次 replay_resp 前 missqReplayCount_0=01000，WaveInfo 窗口 [102,126) 游标 t=105（waveform
    results/20261226T061620Z-1a45de91/waveforms/main/dut-16.fst）实测采样沿后 count=01001 而非清零 00000，w_timeout=1、state_valid/inflight=1；计数继续到
    t=119 的 10000 并在 t=123 第 9 拍提前 dcache.req.valid=1(id=0, addr=0x8440)，与 Sbuffer.sv:14094-14097 递增优先于 replay_resp 清零一致。行为与根因已在真实失败节点定位，但独立要求
    FC-RESP-02 仅 basis=inferred（缺签核 DCache 重放响应合同），按规则不能标 rtl；下一实验：取得签核合同确认再次 replay_resp 必须清零/重置窗口的拍数口径后，按合同复验原节点及单次 replay
    邻近对照并升级分类。
- id: S-STALE-REPLAY-STATE
  source: Sbuffer/Sbuffer.sv
  line: 2627
  hypothesis: hit_resp 只清 state_valid/state_inflight 不清 w_timeout/missqReplayCount，且插入新行也不清这两个字段，missqReplayTimeOutMask 只检查
    count[4]&w_timeout 未检查 state_valid/state_inflight；在 replay 等待期间到达 hit_resp 后释放并复用槽位可能残留超时状态，触发对已释放或未 inflight 槽位的虚假 replay
    重发
  status: unconfirmed
  evidence: 生成 RTL Sbuffer.sv:2627-2667 的 missqReplayTimeOutMask 仅看 count[4]&w_timeout，13746-13752 的 hit_resp 只清 state_valid/inflight
    不清 w_timeout/count，插入行也未初始化两字段；当前全量 run results/20261226T061620Z-1a45de91 的 PASS 节点 tests/test_scenario_templates.py::test_scenario_rsp_02_hit_release_after_replay
    的波形 results/20261226T061620Z-1a45de91/waveforms/main/dut-25.fst 在 t=17 replay_resp、t=19 hit_resp 后实测 state_valid=0/state_inflight=0
    但 w_timeout=1、missqReplayCount_0=00001 残留至 t=25 且 req_valid=0，说明残留字段确实存在；该用例只覆盖低位计数下立即释放，未覆盖超时计数到 bit4 后释放或同槽复用，也未证明会否触发虚假重发（BUG-001-CASE-001
    是 hit_resp 与 s0_fire 同拍竞争，w_timeout 在该沿被 s0_fire 清 0，属相邻但不同情形）。缺少 DCache 响应时序合同与超时释放/复用定向实验：需在 s1 阻塞且两行场景令 count 到 16
    后 hit_resp 释放并复用槽位，比较后续 dcache.req.valid/id 与独立行集模型，确认是否出现对已释放/新行的重发；在此之前保持 unconfirmed。
- id: S-DRAINALL-LIVE-ISCMO
  source: Sbuffer/Sbuffer.scala
  line: 572
  hypothesis: x_drain_all 的退出条件直接使用当前周期 io.flush.isCmo 而状态机未锁存本次 flush 是否为 CMO；若 flush.valid/isCmo 只保持单拍，进入 x_drain_all 后
    isCmo 回 0 会把 CMO 完成条件 cmo_empty 变成 all_empty，导致 sqempty=0 时 CMO drain 不能按 cmo_empty 退出
  status: unconfirmed
  evidence: Sbuffer.scala:571-575 与生成 Sbuffer.sv:13401-13402 直接以当前拍 io_flush_isCmo 选择 cmo_empty/all_empty，未锁存本次 flush 的 isCmo；当前全量
    run results/20261226T061620Z-1a45de91 的 PASS S-FL-02 节点 tests/test_scenario_templates.py::test_scenario_fl_02_flush_cmo_normal_and_priority
    并未区分该假设：pulse_flush(is_cmo=1,cycles=1) 仅在 env/__init__.py:985-1000 拉低 flush_valid，随后 flush_isCmo 仍保持 1，因此现有 [0,0,0] 与
    cmo 完成断言不能排除 isCmo 回 0 后的行为。合法前态需 MemBlock/LSQ 合同确认 cmoFlush 是否可能在进入 x_drain_all 后撤销；下一实验：sqempty=0 且存在活跃行时驱动单拍 flush.valid=1/isCmo=1，随后同时拉低
    valid/isCmo，写出并 hit_resp 释放行后检查状态机是否按 cmo_empty 返回 x_idle（新入队不应被自动写出），并比较独立状态机预期；缺签核 MemBlock/Fence/Atomics/CBO FSM 合同，保持
    unconfirmed。
- id: S-DUAL-PORT-VTAG-ALIAS
  source: Sbuffer/Sbuffer.scala
  line: 329
  hypothesis: 同拍两端口物理行标签相同但虚拟标签不同的新行插入会被 sameTag 合并到同一槽位，插入路径不比较 vtag 与已有行，insert 覆盖 vtag 且不置 merge_need_uarch_drain，可能丢失跨虚标签
    alias 的 drain 告警并使用其中一个 vtag 表示混合数据
  status: unconfirmed
  evidence: Sbuffer.scala:329 的 sameTag 仅比较物理标签 valid/vecValid，475-499 的 insert 分支不比较 vtag 且只有 mergeWordReq 在 reqvtag=/=vtag
    时置 merge_need_uarch_drain；生成 Sbuffer.sv:10983-11079 显示两端口依次写 vtag 时端口 1 覆盖端口 0，故同拍同 ptag 异 vtag 新行会合并到第一插入槽、不触发 drain
    且行 vtag 最终取端口 1。现有验证规格与全量 run results/20261226T061620Z-1a45de91 的 S-ENQ-03 只覆盖同 vtag 双端口，未覆盖该差分；父块 StoreQueue 是否允许同拍对同一物理行提交不同虚拟标签以及应保留哪个
    vtag/是否必须 drain 均缺独立合同。下一实验：前态空时同拍发送 ptag=P/vtag=A lane0 与 ptag=P/vtag=B lane1，随后分别按 A/B forward 并执行 flush，观察 merge_need_uarch_drain/ready/dcache.req
    的 vaddr 与数据，对照经确认的契约模型；当前保持 unconfirmed。
- id: S-BACKPRESSURE-VALID-DROP
  source: Sbuffer/Sbuffer.sv
  line: 3254
  hypothesis: dcache.req.valid 由 sbuffer_out_s1_valid 与 ~shouldWaitWriteFinish_last_REG 相与，而 shouldWaitWriteFinish 用组合 sbuffer_out_s0_evictionIdx
    且不要求 s0_fire/s0_valid，可能在 dcache.req.ready=0 背压期间因无关新写入或 s0 组合候选而撤销已置高的 valid，或对无关 s1 请求施加阻塞
  status: unconfirmed
  evidence: Sbuffer.sv:3228-3229/3254/14286-14290 显示 shouldWaitWriteFinish_last_REG 由当前组合 s0_evictionIdx 与写请求 wvec 生成且门控 s1_ready
    与 io_dcache_req_valid，未要求 s0_fire 或使用 s1_evictionIdx。当前全量 run results/20261226T061620Z-1a45de91 的 PASS 节点 tests/test_scenario_templates.py::test_scenario_wr_04_ready_backpressure_and_conflict
    波形 results/20261226T061620Z-1a45de91/waveforms/main/dut-14.fst 在 t=51-52 实测 io_dcache_req_ready=0、sbuffer_out_s1_valid=1（s1_evictionIdx=0）、shouldWaitWriteFinish_last_REG=1
    时 io_dcache_req_valid=0，而 t=53 block 清零后 valid 才升为 1（ready 仍 0），说明该背压条件下确实出现断言未覆盖的 valid 阻塞两拍。该节点其余断言仍 PASS 不构成对原假设的反证；FC-WRITE-04
    对 blockDcacheWrite 期间撤销/阻塞 valid 的合法性为 open 且缺签核 DCache ready/valid 握手合同，需在独立场景构造两活跃行+s1 背压+同拍新写入并按 s1 槽号对照 payload/id
    稳定性；保持 unconfirmed。
- id: S-FORWARD-SAME-CYCLE-STORE
  source: Sbuffer/Sbuffer.scala
  line: 823
  hypothesis: forward 的 s1 候选 mask/data 在 s1ReqValid 拍从 SbufferData 输出采样，而同一拍接受的 store 经过 SbufferData 的 s1/s2 写流水要到更晚一拍才更新
    mask/data，可能使同拍提交的 store 对随后的 forward 结果不可见或出现一拍落差
  status: unconfirmed
  evidence: Sbuffer.scala:821-830 在 s1ReqValid 拍用 RegEnable 采样 mask/data，SbufferData.sv:15154-15253 与 18887-18906 的 line_write_buffer/s2_line_wen_last_REG
    表明同拍接受的 store 要经写流水到下一时钟沿才更新 mask/data（生成 11057-11061 与 16423-16426），源级存在一拍采样落差候选。当前全量 run results/20261226T061620Z-1a45de91
    的 PASS S-FWD-01/02 仅对已稳定写入的行发 forward，未在 store 被接受的同拍对同 vtag/lane 发 forward，因此不能排除原假设。合法触发与独立预期取决于 Load/Store 父块时序合同（同拍或相邻拍
    store 接受与 load forward 的先后/可见性约定）尚未签核；下一实验：在已确认父块时序后，于 store 接受同拍发同 vtag/lane 的 forward s0、下一拍 s1，比较 s2Resp.mask/data
    与独立接受历史模型，确认是否应包含该 store 字节；当前 unconfirmed。
- id: S-MEMBLOCK-FLUSH-EXCLUSION
  source: Sbuffer/MemBlock.scala
  line: 1197
  hypothesis: flush 来源合并只断言三个来源不同时有效，未保证两两互斥；fence+CMO 或 atomics+CMO 同拍有效时 flush.valid 为 1 且 isCmo 取 CMO，另一来源的完成等待可能被 CMO
    模式覆盖或丢失
  status: out-of-domain
  evidence: out-of-domain：本疑点位于上游 Sbuffer/MemBlock.scala:1189-1200 的 flush 来源合并（fenceFlush/atomicsFlush/cmoFlush 仅通过 1197
    断言排除三者同时，未保证两两互斥），而本次 DUT Sbuffer 顶层仅暴露单组 io_flush_valid/io_flush_isCmo（Sbuffer/Sbuffer.sv:46-213），无法在本层区分或构造两个独立 flusher
    同拍有效，属于 Sbuffer 单元验证域外、由 MemBlock/Fence/Atomics/CBO FSM owner 在 MemBlock 集成环境承接。独立可观察依据仅为顶层端口裁剪与 MemBlock 源码路径，尚无签核的集成互斥/完成合同；残余保留：需在集成层同时激励两个独立
    flusher 并检查 flush.empty/isCmo 完成语义，不能据此称系统 flush 仲裁已验证或已排除。
- id: S-RESP-ID-HIGH-BITS
  source: Sbuffer/Sbuffer.sv
  line: 13258
  hypothesis: hit_resp/replay_resp 的 id 只在生成 RTL 中解码低 4 位，id[5:4] 非零时会别名到低 4 位槽位；若 DCache 可能返回高位非零 id，会错误释放/重放错误行
  status: out-of-domain
  evidence: out-of-domain（合法域假设与承接）：Sbuffer/Sbuffer.sv:13257-13335 仅解码 hit_resp/replay_resp id[3:0]，Sbuffer/Sbuffer.scala:715-718
    同样取低位，若 id[5:4] 非零会别名到低 4 位槽位；本层验证规格 S-RSP-01/02 的前提与设计规格 OBS-07 将 id[5:4]=0 记为 DCache 返回 id 的合法域假设，越界高位属于 DCache 接口 owner
    承接的域外激励，不在 Sbuffer 单元 UT 构造为合法通过样本。该合法域目前 basis=inferred（缺签核 DCache 接口合同），不能宣称系统已排除：残余为取得 DCache 合同确认 id[5:4] 恒 0 及越界行为，并做定向负对照观察是否别名释放/重放错误行，才能关闭。
```

## 后续实验

当前 8 个候选经当前全量 run results/20261226T061620Z-1a45de91 与 WaveInfo 复核后：S-REPLAY-RESET-PRIORITY 由真实 FAIL 节点 test_scenario_rsp_02_replay_resend_and_window（BUG-002-CASE-001）波形 t=105 实测计数未清零确认，S-BACKPRESSURE-VALID-DROP 由 PASS 节点 test_scenario_wr_04_ready_backpressure_and_conflict 波形 t=51-52 暴露 ready=0 时 s1_valid=1 而 valid 被阻塞两拍但断言未覆盖，S-STALE-REPLAY-STATE 由 test_scenario_rsp_02_hit_release_after_replay 波形确认 hit_resp 后 w_timeout/missqReplayCount 残留；上述三项因 FC-RESP-02/FC-WRITE-04/FC-RESP-01 等要求均 basis=inferred、缺签核 DCache 响应与握手合同，按要求保持 unconfirmed，不冒充 rtl。S-DRAINALL-LIVE-ISCMO（现有 S-FL-02 的 pulse_flush 未撤销 isCmo）、S-DUAL-PORT-VTAG-ALIAS（现有 S-ENQ-03 未覆盖同 ptag 异 vtag 同拍）与 S-FORWARD-SAME-CYCLE-STORE（现有 S-FWD-01/02 未覆盖 store 接受同拍 forward）需按 YAML 中下一实验补定向运行并先取得父块/接口合同。S-MEMBLOCK-FLUSH-EXCLUSION 与 S-RESP-ID-HIGH-BITS 已按域外记录承接方与残余，分别需 MemBlock 集成环境与 DCache 合同关闭，不能称系统已排除。所有候选均未以换标签消除残余；已执行的 31 节点仍为 29 PASS / 2 FAIL，原始失败证据与结果目录保留不变。
