
# MainPipe 静态候选审查

## 范围、输入与方法

本阶段按 `guide_doc/ut_static_review.md` 与 `ext/toffee-ut/observation-precision` 做 RTL 静态审阅：输入为 `UTProject(action="inspect")` 返回的 8 个已盘点源码路径（`document_mode=derive`，`documents={}`，无 confirmed 独立来源），对照 `ut_project/docs/spec/design/MainPipe.md` 与 `ut_project/docs/spec/verification/MainPipe.md` 的 inferred/open 要求，检查控制、状态、位宽、时序、并发与上下游接口假设。本阶段不运行 DUT，不写波形或 `rtl` 结论，所有候选保持 `unconfirmed`。

审阅方法：对 5 个较小 SV 文件逐行通读；对 `MainPipe.sv`（10841 行）分段阅读端口清单、S0/S1/S2/S3 组合逻辑、寄存器更新、复位块、响应/写口输出与子模块实例，并用简单字面量检索定位关键信号；对 `MainPipe.scala`（1369 行）通读全文；对 `DCacheWrapper.scala`（1943 行）阅读接口 bundle、辅助函数、MainPipe 实例与上下游连接、监视器统计连线。所有行号均为当前工作区物理行号。

## 逐源审阅

### MainPipe/MainPipe.sv

分段审阅顶层端口（46-1204）、S0/S1 地址与掩码（1323-1395、4138-4207）、S1/S2 命中/冲突/ECC/转 MQ（1377-1648、4040-4137）、S3 写回与响应（2160-2382、3525-3600、8990-9179、10070-10841）以及复位块（4068-4137）；确认子模块实例：`DCacheEccCorrect`（8709）、`Arbiter5_MainPipeReq`（8822）、`skidBufferConnect`（8915）、`AMOALU`（9001）、4 个 `DCacheEccDetect_160`（约 8950-8999）。

核对要点：`s0_idx`（1323-1342）由 vaddr[47:12] 的奇偶对异或与 vaddr[11:6] 拼接；`store_mask` 64-bit 按每 bank 2-bit 聚合出 `bank_write`/`banked_store_rmask`（4138-4204），`store_need_data`（4205-4207）未排除 miss；`s2_grow_perm_fail` 阈值为 PopCount>2（1621-1625）；S3 的 `s3_store_can_go`/`s3_amo_can_go`/`s3_miss_can_go` 与 `s3_fire`（3525-3540）不含 meta/tag/data 写 ready（端口本身无 ready）；`probe_resp.bits.id` 截断为 `s3_req_id[2:0]`（9011）；`atomic_resp.bits.id` 接 `{5'h0, lrsc_valid}`（9073）；`store_hit_resp` 仅导出 valid/id（142-143、9051-9054）；`prefetch_stat` 仅导出 3 字段（195-197、9154-9156）；`tag_evict.valid` 为单拍 `s2_tag_ce_recovery & s2_fire_to_s3`（9013），`data_evict.valid` 在 S3 条件放行后可为单拍（2166-2168、9019）；复位块（4068-4096）未复位 `mshr_handled_store_miss_s3`（7821）、`s3_store_replay_from_s2_id`（7819）、`s3_tag_uec_event`（7580）、`s3_error_paddr_beu`（7581）、`lrsc_addr`（7584）等。疑点列为候选 S-ATOMIC-ID-1、S-EVT-HOLD-1、S-RESET-UNINIT-1、S-STORE-HIT-MISS-1、S-PROBE-ID-1、S-PREFETCH-STAT-1、S-STORE-MISS-READLINE-1、S-GROW-PERM-1、S-ERR-REPORT-1、S-PROBE-TAGCE-1。

### MainPipe/MainPipe.scala

通读 1369 行：MainPipeReq/Resp 字段（33-137）、IO bundle（157-260）、S0/S1/S2/S3 与输出（268-1358）、LR/SC 保留集（778-849）、ECC/错误汇总（526-562、715-772、1333-1358）。核对与生成 SV 的一致性时发现多处版本差异：Scala 将 `meta_read`/`meta_write`/`tag_write` 声明为 DecoupledIO（204、206、216）并在逻辑中使用 `.ready`（324、926-946、1139-1142）；`store_hit_resp` 驱动 data/miss/replay/id（1086-1090）；`prefetch_stat` 有 9 个字段且 4 个为 DontCare（1125-1134）；`refill_info.bits.miss_dirty` 参与 `missCohGen`（644、734-748）；而 `MainPipe.sv` 无这些 ready 端口/字段，且 `io_refill_info` 无 miss_dirty（173-179）。另发现 `s3_miss_can_go` 与 `io.wb.valid` 用 `!amo_update_meta` 保护 `io.meta_write.ready`（938、1255），对 store/prefetch refill 不生效；`atomic_hit_resp.id := lrsc_valid`（1102）与 replay id 为 DontCare（1113）。疑点列为 S-SCALA-SV-VERSION-1、S-S3-MISS-READY-1、S-ATOMIC-ID-1 的源码侧证据。

### MainPipe/DCacheWrapper.scala

审阅 1943 行的接口契约与集成：地址/掩码/数据拼装辅助函数（275-365）、DCacheLineReq/Resp（451-464、543-555）、MainPipeResp（643-659）、DCacheToSbufferIO（722-733）、DCacheIO（858-878）、MainPipe 实例与上下游连接（1123-1157、1162-1259、1336-1348、1411、1498-1504、1567-1596、1674-1729）。核对要点：`DCacheLineResp` 含 data/miss/replay/id（543-550），而 MainPipe.sv 的 `store_hit_resp` 只导出 id；集成侧仍驱动 `mainPipe.io.data_read_intend`（1348）、`force_write`（1411）、`data_write_ready_dup`/`tag_write_ready_dup`/`wb_ready_dup`（1710-1712），这些端口在 MainPipe.sv 中不存在；`prefetcherMonitor.io.maininfo := mainPipe.io.prefetch_stat`（1500）期望完整统计 bundle，而 SV 仅导出 3 字段；`val refill_req = RegNext(...)`（1684）未被后续使用（死代码）；`invalid_resv_set` 由 WBQ fire 与 `lrsc_locked_block` 比较后 RegNext 产生（1699-1703）。未发现独立的动态缺陷候选，版本差异与端口裁剪归入 S-SCALA-SV-VERSION-1、S-STORE-HIT-MISS-1、S-PREFETCH-STAT-1。

### MainPipe/AMOALU.sv

逐行审阅 114 行：`byteCount` 统计 io_mask[7:0]（10-16）；ADD 路径按 byteCount==1/2/<4/≥4 分支（36-56）；逻辑 AND/XOR（57-58）；比较/最值路径（59-112）；输出按 wmask 与 lhs 合并（36-37、112）。核对 MainPipe.sv 9001-9006 传入 `s3_req_amo_mask[7:0]` 与 DCacheWrapper.scala 359-361 的 `selectMaskPiece`（每 bank 2 bit，取低位 8 bit）一致，AMOCASQ 由单独路径处理（MainPipe.sv 2193-2196）。未发现独立静态候选；AMO 运算语义需独立 ALU oracle（设计 OPEN-05）。

### MainPipe/Arbiter5_MainPipeReq.sv

逐行审阅 191 行：固定优先级 in0(probe) > in1(refill) > in2(prefetch) > in3(store) > in4(atomic)（96-105）；输出 bits 选择（107-189）。核对：refill 的 miss 硬编码为 1（107）；prefetch/store 的 source/cmd 常量（127-138）；`io_in_4`（atomic）无 `id` 端口（58-66、184-189），atomic 请求 id 被丢弃；固定优先级在 probe 持续有效时可长期饿死 in1..4。候选 S-ARB-PRIORITY-1，id 丢失归入 S-ATOMIC-ID-1。

### MainPipe/DCacheEccCorrect.sv

逐行审阅 264 行：tag/tagErrorMask 仅在 `io_tagEnable` 时更新（168-189），复位清零（169-177）；`correctedTag = tag ^ tagErrorMask`（227-230）；`correctedData = io_data ^ io_dataErrorMask`（231-262）。核对 MainPipe 使用：`eccCorrector.io.tagEnable = s1_fire && s1_req.local_evict`（MainPipe.scala 486-488），`s2_local_evict_tag` 在下一拍读取 correctedTag（MainPipe.sv 1570-1579 附近），时序对齐。未发现独立候选；`correctedData` 无 valid 门控，由上层 s3 掩码/有效位限定。

### MainPipe/DCacheEccDetect_160.sv

逐行审阅 47 行：6 组 syndrome 奇偶压缩（10-15）；`hammBadBitOH_T = 1 << syndrome`（16-24）；`uncorrectable_1 = ^io_encoded`（25）；`uncorrectable_2 = ~uncorrectable_1 & |syndrome`（26-33）；`io_correctable_0 = io_valid & uncorrectable_1 & ~uncorrectable_2`（34）；errorMask 选择（35-43）；`io_uncorrectable = io_valid & uncorrectable_2`（45）。注意纯 parity 位错误（奇偶为奇但 syndrome=0）时 correctable=1 而 errorMask=0；需独立 ECC 码字合同确认是否预期。未设候选，保留说明。

### MainPipe/skidBufferConnect.sv

逐行审阅 301 行：`occupied_state` 异步复位与迁移（132-139）；`occupied_dataBuffer_*` 写入条件 `~io_out_ready & ~occupied_state & io_in_valid`（140-169）；输出 mux 与 `io_in_ready = ~occupied_state`（246-299）。核对单条目 skid 行为：空时 bypass、输出背压时锁存输入、满时 `io_in_ready=0`，未发现独立候选。

## 三向核对与观察精度

按 `observation-precision` 方法核对规格语义 × 源码读写者 × 实际导出端口：`atomic_resp.bits.id` 在规格/验证规格 S-FP-005 要求等于请求 id，但 MainPipe.sv 9073 接 `lrsc_valid` 且 atomic_req 端口无 id；`store_hit_resp` 缺 miss/replay/data 与 DCacheLineResp 契约不一致（验证规格 OBS-V-04 已记录）；`probe_resp.bits.id` 3-bit 截断（OBS-V-03）；`prefetch_stat` 3 字段且 Scala 4 字段 DontCare（OBS-V-07）；`io_error` 无 report_to_beu 且仅由 tag/data UEC 与 local CE 产生（OBS-V-06/OPEN-02）；`tag_evict`/`data_evict` 虽为 Decoupled 但 valid 不保持（验证规格第 22 行要求保持）。以上均保留为未证明/待确认，不以端口现状关闭需求。

```yaml
kind: static_review
dut: MainPipe
sources:
  - path: MainPipe/MainPipe.sv
    review: |-
      分段审阅 10841 行生成 RTL：端口清单（46-1204）、S0/S1 索引与掩码（1323-1395、4138-4207）、S1/S2 命中/冲突/ECC/转 MQ（1377-1648、4040-4137）、S3 写回/响应/错误（2160-2382、3525-3600、8990-9179、10070-10841）、复位块（4068-4137）及子模块实例（AMOALU 9001、Arbiter5 8822、skidBuffer 8915、DCacheEccCorrect 8709、EccDetect 约 8950-8999）。核对 s0_idx 地址分解、store_mask 64b->wmask/rmask 聚合、S3 写口与响应时序、LR/SC/BtoT/ECC 路径。疑点：atomic_resp id 接 lrsc_valid（9073）、store_hit_resp 缺 miss（9051-9054）、probe_resp id 截断（9011）、prefetch_stat 仅 3 字段（9154-9156）、tag_evict/data_evict valid 单拍（9013、2166-2168）、复位未清零若干寄存器（4068-4096、7821 等）、store_need_data 未排除 miss（4205-4207）、grow_perm 未限 store（1621-1625）、io_error 仅 UEC/CE（10829-10833）、probe tag/data CE 且 evict ready=1 时无 probe_resp（9008-9012、2175-2178）。
  - path: MainPipe/MainPipe.scala
    review: |-
      通读 1369 行设计源码：MainPipeReq/Resp（33-137）、IO bundle（157-260）、S0-S3 与输出（268-1358）、LR/SC（778-849）、ECC/错误（526-562、715-772、1333-1358）。与 MainPipe.sv 对照发现版本不一致：meta_read/meta_write/tag_write 为 DecoupledIO（204、206、216）且使用 .ready（324、926-946、1139-1142）；store_hit_resp 含 data/miss/replay/id（1086-1090）；prefetch_stat 9 字段含 4 个 DontCare（1125-1134）；refill_info.miss_dirty 参与 missCohGen（644、734-748）；这些在 MainPipe.sv 中不存在。另 s3_miss_can_go/io.wb.valid 用 !amo_update_meta 保护 meta_write.ready（938、1255），对 store/prefetch refill 不成立；atomic_hit_resp.id := lrsc_valid（1102），atomic_replay_resp.id := DontCare（1113）。
  - path: MainPipe/DCacheWrapper.scala
    review: |-
      审阅 1943 行集成与契约源码：辅助函数（275-365）、DCacheLineReq/Resp（451-464、543-555）、MainPipeResp（643-659）、DCacheToSbufferIO（722-733）、DCacheIO（858-878）、MainPipe 实例与上下游连接（1123-1157、1162-1259、1336-1348、1411、1498-1504、1567-1596、1674-1729）。核对消费者字段：DCacheLineResp 有 data/miss/replay/id；prefetcherMonitor.io.maininfo 接 mainPipe.io.prefetch_stat（1500）。发现集成侧驱动 MainPipe.sv 不存在的端口 data_read_intend（1348）、force_write（1411）、data_write_ready_dup/tag_write_ready_dup/wb_ready_dup（1710-1712）；refill_req 局部 val 未使用（1684）。未发现独立动态候选。
  - path: MainPipe/AMOALU.sv
    review: |-
      逐行审阅 114 行：byteCount 统计 io_mask[7:0]（10-16），ADD/逻辑/比较/最值分支（36-112），wmask 合并（36-37、112）。核对 MainPipe.sv 9001-9006 传入 s3_req_amo_mask[7:0] 与 DCacheWrapper.scala 359-361 selectMaskPiece 的低位 2bit/bank 编码一致，AMOCASQ 不走 AMOALU（MainPipe.sv 2193-2196）。未发现独立静态候选；AMO 语义需独立 ALU oracle（OPEN-05）。
  - path: MainPipe/Arbiter5_MainPipeReq.sv
    review: |-
      逐行审阅 191 行：固定优先级 in0(probe)>in1(refill)>in2(prefetch)>in3(store)>in4(atomic)（96-105），bits 选择（107-189）。核对 refill miss 硬编码为 1（107）、prefetch/store 常量 source/cmd（127-138）；io_in_4 无 id 端口（58-66、184-189）导致 atomic 请求 id 丢失；固定优先级可被持续 probe 饿死低优先级请求（候选 S-ARB-PRIORITY-1）。
  - path: MainPipe/DCacheEccCorrect.sv
    review: |-
      逐行审阅 264 行：tag/tagErrorMask 在 io_tagEnable 时寄存（168-189），复位清零（169-177），correctedTag=tag^tagErrorMask（227-230），correctedData=io_data^io_dataErrorMask（231-262）。核对与 MainPipe s1_fire/local_evict 及 s2_local_evict_tag 的时序对齐（MainPipe.scala 486-488、MainPipe.sv 1570-1579）。未发现独立候选；correctedData 无 valid 门控但由上层有效位/掩码限定。
  - path: MainPipe/DCacheEccDetect_160.sv
    review: |-
      逐行审阅 47 行：syndrome 压缩（10-15）、hammBadBitOH_T 位移（16-24）、奇偶与可纠/不可纠判定（25-34）、errorMask 选择（35-43）、io_uncorrectable（45）。核对 io_correctable=valid & oddParity & ~uncorrectable_2、io_uncorrectable=valid & uncorrectable_2。注意纯 parity 位错误时 correctable=1 而 errorMask=0，需独立 ECC 合同确认；未设独立候选。
  - path: MainPipe/skidBufferConnect.sv
    review: |-
      逐行审阅 301 行：occupied_state 复位与迁移（132-139）、缓冲写入（140-169）、输出 mux 与 io_in_ready（246-299）。核对单条目 skid 的空时 bypass、背压锁存、满时 io_in_ready=0 行为；未发现独立候选。
candidates:
  - id: S-ATOMIC-ID-1
    source: MainPipe/MainPipe.sv
    line: 9073
    hypothesis: |-
      atomic_resp.bits.id 不返回请求 id，而是 io_atomic_resp_bits_miss_0 ? 6'h0 : {5'h0, lrsc_valid}；同时 MainPipe.sv 的 io_atomic_req 端口没有 bits_id（144-152），Arbiter5 的 io_in_4 也没有 id（58-66、184-189），因此任意合法 atomic 请求的响应 id 只能为 0 或 1，无法与请求身份一一对应。
    status: unconfirmed
    evidence: |-
      动态复核（run results/20261225T132504Z-695b3b05，full_selection=true，seed 37646，build ID 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf）：现有 AMO 命中/miss/replay 节点 tests/test_basic_api.py::test_atomic_add_hit_returns_old_window_and_writes_sum、tests/test_scenario_templates.py::test_amo_miss_refill_completes_unique_response、tests/test_scenario_templates.py::test_amo_replay_then_retry_completes[miss_ready_low] 均为 PASS；但 env/runtime.py:397-422 的 make_atomic_request 与 MainPipe.sv io_atomic_req 端口没有 id 字段，env/runtime.py:1180-1188 对 atomic_resp 使用 identity=("atomic_req","ordered")，测试只比较 miss/replay/data/source 而未比较 io_atomic_resp_bits_id，因此全量运行不能区分本假设。缺失证据：独立请求/响应 id 映射合同与可携带唯一 id 的合法 atomic 请求端口（当前 SV 端口无 id）；未取得对应观察 nodeid 与原始波形。下一实验：先由设计负责人确认 atomic_req/resp id 端口与版本（关联 S-SCALA-SV-VERSION-1），若端口补齐则对命中/miss refill/replay 各提交唯一非零 id 并在 S3 比较 io_atomic_resp_bits_id；保持 unconfirmed，不能标 rtl 或 ruled-out。
  - id: S-EVT-HOLD-1
    source: MainPipe/MainPipe.sv
    line: 9013
    hypothesis: |-
      io_tag_evict_valid 为单拍组合脉冲（s2_tag_ce_recovery & s2_fire_to_s3），io_data_evict_valid 在 s3_ecc_recovery 条件成立后可随 s3_fire 清除而不等待 io_data_evict_ready；两者是 Decoupled 输出但 valid 不保持到握手，消费方在 ready=0 的周期会丢失请求。
    status: unconfirmed
    evidence: |-
      动态复核（run results/20261225T132504Z-695b3b05）：probe/refill 节点 tests/test_basic_api.py::test_probe_dirty_to_trunk、test_probe_coh_param_matrix[...]、tests/test_scenario_templates.py::test_probe_wb_backpressure_holds_until_ready 均为 PASS；但 env/runtime.py:936-951 默认 io_tag_evict_ready=1、io_data_evict_ready=1，tests 中无 tag_evict_ready/data_evict_ready 驱动且无 tag/data CE 前态，故全量不能区分 valid 在 ready=0 时是否保持。缺失证据：合法 tag/data CE 注入合同（ECC 码字/错误分类 OPEN-05，S-FP-017 deferred）、evict_ready=0 的定向观察与 EccEvictReq 消费者合同；当前无原始波形（WaveInfo 对失败节点报 UT_WAVEFORM_INVALID）。下一实验：确认 ECC 注入合同后，对 tag CE/data CE 的 probe/store 分别令 tag_evict_ready/data_evict_ready=0 与 =1 对照，观察 valid/bits 保持、握手与 probe_resp.replay/s3_replay_to_mq 结清；保持 unconfirmed。
  - id: S-RESET-UNINIT-1
    source: MainPipe/MainPipe.sv
    line: 4068
    hypothesis: |-
      异步复位块（4068-4096）只清零 valid 与部分控制寄存器，未清零 mshr_handled_store_miss_s3（7821 所在无复位 always）、s3_store_replay_from_s2_id（7819）、s3_tag_uec_event（7580）、s3_error_paddr_beu（7581）、lrsc_addr（7584）等；复位后或复位期间 io_store_hit_resp_valid/bits_id（9051-9054）与 io_lrsc_locked_block_bits（10826）可能为 X 或旧值。
    status: unconfirmed
    evidence: |-
      动态复核（run results/20261225T132504Z-695b3b05）：84 个用例在 conftest.py:32-47 与 env 起始均执行 env.reset()，复位后新事务节点如 tests/test_basic_api.py::test_store_hit_full_line_trunk_to_dirty、test_refill_load_install、test_probe_dirty_to_trunk 均 PASS，说明复位释放后正常新请求路径在本轮判据下可工作；但 env/runtime.py:1131-1132 在 _reset_level 期间直接 return，未采样/检查复位期间 io_store_hit_resp_valid/bits_id、io_lrsc_locked_block_bits 的 X 或旧值，也没有在途事务断言 reset 的用例（S-RESET-BOUNDARY deferred，MP-RESET open）。缺失证据：复位取消边界独立合同、复位期间与释放首拍原始波形（当前无波形）。下一实验：合同确认后构造空流水与在途 store/atomic/probe/refill 的异步复位序列，采样复位期间及释放首拍输出并核对 X/伪 valid/旧身份泄漏；保持 unconfirmed。
  - id: S-STORE-HIT-MISS-1
    source: MainPipe/MainPipe.sv
    line: 9051
    hypothesis: |-
      io_store_hit_resp 只导出 valid 与 bits_id[5:0]（142-143、9051-9054），没有 miss/replay/data 字段；被 MissQueue 接受的 store miss 与真实命中在 DUT 边界无法由 store_hit_resp 区分，DCacheLineResp 契约中的 miss=1/replay 字段不可观察。
    status: unconfirmed
    evidence: |-
      动态复核（run results/20261225T132504Z-695b3b05）：store miss/hit 节点 tests/test_basic_api.py::test_store_miss_request_fields_and_response[full-line]/[partial]、test_store_hit_full_line_trunk_to_dirty 均 PASS，tests/test_bundle_selftest.py::test_bundle_preserves_observation_gaps 亦 PASS 并明确断言 store_hit_resp 端口无 miss 字段（仅 valid/id）；运行只能以 io_miss_req 握手 + store_hit_resp 间接约束 miss（OBS-V-04），不能直接比较 store_hit_resp.miss/replay/data。缺失证据：权威端口/版本合同确认（DCacheWrapper.scala 543-550 与 MainPipe.sv 142-143 不一致）及独立字段定义；当前端口无法观察 miss=1。下一实验：设计负责人确认权威端口版本（S-SCALA-SV-VERSION-1）；若 SV 为权威则修订 MP-FP-003/004 观察合同与 OBS-V-04，若补齐端口则重建后对 hit/miss/replay 比较字段；保持 unconfirmed。
  - id: S-PROBE-ID-1
    source: MainPipe/MainPipe.sv
    line: 9011
    hypothesis: |-
      io_probe_resp_bits_id 仅输出 s3_req_id[2:0]，丢弃请求 id[5:3]；io_tag_evict_bits_probe_id（9018）与 io_data_evict_bits_probe_id（9024）同样截断为 3-bit，id 大于 7 的 probe 响应/修复请求会发生身份别名。
    status: unconfirmed
    evidence: |-
      动态复核（run results/20261225T132504Z-695b3b05）：合法 probe 节点已使用 id>7 的请求——tests/test_basic_api.py::test_probe_dirty_to_trunk（id=13）、test_probe_clean_to_branch_has_data_condition[no-data]/[need-data]（id=14）、test_probe_clean_unchanged_coh_skips_meta_write（id=15）、test_probe_coh_param_matrix[...]（id=31）、tests/test_scenario_templates.py::test_probe_wb_backpressure_holds_until_ready（id=19）——且均 PASS；但这些测试只断言 io_probe_resp_valid/replay 与 wb/meta_write，未比较 io_probe_resp_bits_id（tests 中无 probe_resp_bits_id 断言），env/runtime.py:1190-1198 对 probe_resp 使用 ordered 身份，故全量运行不区分 3-bit 截断假设；当前无波形可读回实际 bits_id。缺失证据：独立 probe id 映射/消费者合同（OBS-V-03 gap）与同拍 io_probe_resp_bits_id 取值。下一实验：在保持现有已通过用例判据不变的前提下，用现有 id=13/31 合法节点开启原始波形或在定向用例中比较 io_probe_resp_bits_id 与请求 id[2:0] 映射，并由接口负责人确认 6→3 位合同；保持 unconfirmed。
  - id: S-PREFETCH-STAT-1
    source: MainPipe/MainPipe.sv
    line: 9154
    hypothesis: |-
      生成 RTL 的 io_prefetch_stat 仅导出 total_prefetch、pf_late_in_cache、pf_source 三个字段（195-197、9154-9156），而 MainPipe.scala 1125-1134 定义 9 个字段并对 hit_pf_in_cache/hit_source/demand_miss/pollution 赋 DontCare；prefetcherMonitor.io.maininfo 期望完整统计 bundle，统计口径与字段完整性未建立。
    status: unconfirmed
    evidence: |-
      动态复核（run results/20261225T132504Z-695b3b05）：prefetch 命中/miss 节点 tests/test_basic_api.py::test_prefetch_hit_writes_only_access_flag、test_prefetch_miss_request_and_refill_flags[pf-zero]/[pf-nonzero] 均 PASS，但测试未采样/断言 io_prefetch_stat_*（tests 中无 prefetch_stat 断言），env/__init__.py 仅登记 3 字段并标注统计语义 open；运行不能证明统计口径或字段完整性。缺失证据：独立 prefetch 统计合同（OBS-V-07/OPEN-06）与 Scala 9 字段 vs SV 3 字段版本确认。下一实验：设计负责人确认统计定义与权威版本后，再对 prefetch 命中/miss/refill 采样 io_prefetch_stat_* 与独立模型比较；保持 unconfirmed。
  - id: S-SCALA-SV-VERSION-1
    source: MainPipe/MainPipe.scala
    line: 204
    hypothesis: |-
      工作区 MainPipe.scala/DCacheWrapper.scala 与生成 MainPipe.sv 不是同一 RTL 版本：Scala 的 meta_read/meta_write/tag_write 为 DecoupledIO 并使用 .ready（204、206、216、324、926-946、1139-1142），refill_info 含 miss_dirty（644、734-748），store_hit_resp 含 data/miss/replay（1086-1090），prefetch_stat 有 9 字段（1125-1134）；而 MainPipe.sv 无这些 ready 端口/字段（464-473、518-521、173-179、142-143、195-197），DCacheWrapper.scala 还驱动 SV 不存在的 data_read_intend（1348）、force_write（1411）、*_ready_dup（1710-1712）。以 Scala 推导的预期或端口假设可能不适用于实际编译的 SV。
    status: out-of-domain
    evidence: |-
      动态复核/版本核对（run results/20261225T132504Z-695b3b05）：manifest.json 构建文件与 receipt.json source_after 显示编译产物基于 MainPipe/MainPipe.sv sha256=329904c2684bf066bff5caa792bd424d446e9dd398ebe4cdf0de1250216cacd4（与 UTProject inspect 一致），构建 ID 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf；本轮 84 个用例只驱动该 SV 端口面，不含 io_meta_write_ready、io_refill_info_bits_miss_dirty、io_store_hit_resp_bits_miss、io_prefetch_stat_hit_pf_in_cache（tests/test_bundle_selftest.py::test_bundle_preserves_observation_gaps 已登记）。本候选是工作区 Scala 源与生成 SV 的版本/输入一致性问题，不是当前编译 DUT 的功能行为；UT 层以 MainPipe.sv 顶层端口为唯一导出事实，无法判定权威版本。承接：设计/版本负责人确认权威 commit、filelist 与构建配方；若确认 Scala 为权威并重建，则按变更影响重审相关候选（S-ATOMIC-ID-1、S-STORE-HIT-MISS-1、S-PREFETCH-STAT-1、S-S3-MISS-READY-1）并复跑受影响测试。按 out-of-domain 记录，不称系统已排除。
  - id: S-S3-MISS-READY-1
    source: MainPipe/MainPipe.scala
    line: 938
    hypothesis: |-
      MainPipe.scala 的 s3_miss_can_go（938）与 io.wb.valid（1255）用 (io.meta_write.ready || !amo_update_meta) 保护 meta 写，而 store/prefetch refill 的 isAMO 为 false，amo_update_meta=0，条件恒真；若 meta_write 可反压，refill 会在 meta_write.ready=0 时完成 S3 并丢失 meta_write。
    status: ruled-out
    evidence: |-
      动态复核（run results/20261225T132504Z-695b3b05，build ID 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf）：当前构建输入为 MainPipe/MainPipe.sv（sha256=329904c2684bf066bff5caa792bd424d446e9dd398ebe4cdf0de1250216cacd4，与 inspect 一致），该文件无 io_meta_write_ready 端口（470-473）且 s3_miss_can_go 不含 meta_write.ready 条件（3529-3530）；全量中 store/prefetch refill 节点 tests/test_basic_api.py::test_refill_load_install、test_refill_store_install、test_prefetch_miss_request_and_refill_flags[pf-zero]、test_prefetch_miss_request_and_refill_flags[pf-nonzero] 均 PASS，且这些用例在 S3 比较了 io_meta_write_valid=1 与 idx/way_en/coh（test_basic_api.py:1211-1214、1248-1251、1425-1430）及 refill 写入，未见 meta_write 丢失。反证与适用范围：候选所述 (io.meta_write.ready || !amo_update_meta) 保护逻辑只存在于未编译的 MainPipe.scala:938/1255；对当前编译 SV 构建不成立，故在本轮构建范围判为 ruled-out。若设计负责人确认 Scala 为权威并按 S-SCALA-SV-VERSION-1 重建，需重新打开并构造 meta_write.ready=0 对照。
  - id: S-STORE-MISS-READLINE-1
    source: MainPipe/MainPipe.sv
    line: 4205
    hypothesis: |-
      store_need_data 只判断 source==STORE 且存在部分覆盖 bank（banked_store_rmask 非零），未要求 tag 命中；合法 store miss 且 mask 非全整 bank 时会在 S1 发出不必要的 io_data_readline（s1_need_data_r=1、banked_rmask 非零），并可能因 data_readline_ready=0 阻塞 S1，而该请求在 S2 已转 MissQueue、不会使用读回数据。
    status: unconfirmed
    evidence: |-
      动态复核（run results/20261225T132504Z-695b3b05）：store miss 部分 mask 节点 tests/test_basic_api.py::test_store_miss_request_fields_and_response[partial]（mask=0x1）PASS，但该用例只断言 io_miss_req 字段、无阵列写副作用与 store_hit_resp，未断言或记录 io_data_readline_valid/rmask（tests 中 data_readline 断言仅用于 store hit 用例，见 test_basic_api.py:374-380、474-481），故全量运行不能区分 store miss 是否发出读行或是否阻塞 S1。缺失证据：S1 io_data_readline 实际观察（当前无波形）与 MP-FP-002 读行前提/是否允许 miss 读行的独立合同。下一实验：确认合同后，对同一 store miss 部分 mask 节点采集 data_readline.valid/rmask/addr 与 S1 ready=0 时序，并与 store hit 成对比较；保持 unconfirmed。
  - id: S-GROW-PERM-1
    source: MainPipe/MainPipe.sv
    line: 1621
    hypothesis: |-
      s2_grow_perm_fail 由 s2_grow_perm（onAccess 返回 BtoT 且无权限）与 btot_ways_for_set 阈值判定，未限定 source==STORE；AMO（写型 cmd 命中 Branch 无权限）也会置 miss_req.isBtoT/cancel（9041、9043）并触发 atomic_resp replay（3577-3579），而 MP-FP-015 只描述 store 的 BtoT 增长。
    status: unconfirmed
    evidence: |-
      动态复核（run results/20261225T132504Z-695b3b05）：BtoT 节点 tests/test_scenario_templates.py::test_btot_grow_miss_and_refill[btot0-way0]/[btot1-way1]/[btot2-way2]/[btot2-free-way0]/[btot2-free-way1] 与 test_btot_saturate_cancel_and_replay[btot3]/[btot4] 均为 store 命中 Branch（COH_BRANCH）且 PASS；现有 tests 没有 AMO 命中 Branch/权限不足场景（COH_BRANCH 只用于 BtoT store 用例），无法动态观察 AMO 是否置 miss_req.isBtoT/cancel 与 atomic_resp.replay。缺失证据：BtoT 增长是否限定 source==STORE 的独立合同（MP-FP-015 只描述 store）与 AMO Branch 合法前态运行。下一实验：设计负责人确认范围后，用合法 SWAP/ADD 命中 Branch 且 btot_ways_for_set<3/≥3 与 store 对照，比较 isBtoT/cancel/replay；保持 unconfirmed。
  - id: S-ERR-REPORT-1
    source: MainPipe/MainPipe.sv
    line: 10829
    hypothesis: |-
      io_error.valid 仅由 s3_uec_event（tag/data UEC）与 s3_local_ce_event（local_evict CE）产生；refill_info.error.tl_denied/tl_corrupt 与 extra_meta.error 只写入 error_flag_write（约 10070-10110），不触发 io_error.valid，且无 report_to_beu 端口。
    status: unconfirmed
    evidence: |-
      动态复核（run results/20261225T132504Z-695b3b05）：refill 错误 flag 节点 tests/test_basic_api.py::test_refill_error_flag_passthrough[denied]/[corrupt]/[clear] PASS，但仅断言 io_error_flag_write_valid/bits 与 meta_write（test_basic_api.py:1185-1191、1290-1291），未断言 io_error_valid/bits；tests 中无 io_error 断言，且 S-FP-010-IO-ERROR / S-FP-016-EXTRA-META-ERROR / S-FP-017-ECC-ERROR 均为 deferred（OPEN-02/OPEN-05）。缺失证据：独立错误上报合同与 report_to_beu 到 errorSource/severity/errorPaddr 的字段映射，以及合法 refill/extra_meta 错误前态运行。下一实验：设计负责人确认 OPEN-02 合同版本后，构造 refill error=denied/corrupt 与 extra_meta error 前态，采样 io_error_valid/bits 并对照独立条款；保持 unconfirmed。
  - id: S-PROBE-TAGCE-1
    source: MainPipe/MainPipe.sv
    line: 9008
    hypothesis: |-
      probe 请求遇到 tag CE 或 data CE 且对应 tag_evict/data_evict ready=1 时，s3_tag_ce_recovery 或 io_data_evict_valid_0 使 s3_normal_fire=0，而 s3_probe_ecc_retry 仅在 evict ready=0 时成立（2175-2178），因此 io_probe_resp_valid 为 0：probe 请求被 s3_fire 消耗却既无完成响应也无 replay 响应。
    status: unconfirmed
    evidence: |-
      动态复核（run results/20261225T132504Z-695b3b05）：probe 节点 tests/test_basic_api.py::test_probe_dirty_to_trunk、test_probe_coh_param_matrix[...]、tests/test_scenario_templates.py::test_probe_wb_backpressure_holds_until_ready 均 PASS，但均未注入 tag/data CE（env array 默认 ecc_error_mask/correctable/uncorrectable=0），也未驱动 tag_evict_ready/data_evict_ready=0；tests 中无 ECC 错误前态用例（S-FP-017 deferred，OPEN-05/OPEN-02）。缺失证据：合法 ECC 码字/错误分类合同、ProbeQueue 对 tag_evict/repair 重发与无 probe_resp 完成的 liveness 合同，以及 CE 前态原始波形（当前无波形）。下一实验：合同确认后提交 tag CE 与 data CE 的 probe，分别令 evict ready=1 与 =0 对照，观察 probe_resp.valid/replay、tag/data_evict 握手与请求结清；保持 unconfirmed。
  - id: S-ARB-PRIORITY-1
    source: MainPipe/Arbiter5_MainPipeReq.sv
    line: 101
    hypothesis: |-
      Arbiter5_MainPipeReq 采用固定优先级 in0(probe)>in1(refill)>in2(prefetch)>in3(store)>in4(atomic)，in0_ready=io_out_ready 且 in1..4_ready 分别被更高级 valid 屏蔽；若 probe_req 持续 valid（或连续到达），低优先级 store/atomic/refill 请求可无限期得不到 ready。
    status: unconfirmed
    evidence: |-
      动态复核（run results/20261225T132504Z-695b3b05）：现有 store/atomic/probe/refill 请求均为单在途、单拍或按序提交（如 tests/test_scenario_templates.py::test_set_conflict_skid_holds_and_orders_two_stores 只覆盖同 set 两笔 store），没有持续 probe_req_valid=1 与低优先级 store/atomic/refill 并发的用例；全量 PASS 不能区分固定优先级是否会饿死低优先级。缺失证据：ProbeQueue 生产端可持续 probe 的合法可达性（区分生产可达与端口压力）及是否存在公平性/进展合同。下一实验：先由 ProbeQueue/设计负责人确认持续 probe 是否生产可达及公平性要求；若可达则构造合法持续 probe 与低优先级请求并观察 ready 长期为 0，若无公平性要求或不可达再评估 out-of-domain/ruled-out；当前保持 unconfirmed。
```

## 动态验证记录

- 当前签名全量基线：`results/20261225T132504Z-695b3b05`（full_selection=true，seed 37646，84 cases：82 PASS / 2 FAIL，build ID 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf）。两个 FAIL 节点为 `tests/test_scenario_templates.py::test_amo_replay_then_retry_completes[wbq_block]` 与 `tests/test_basic_api.py::test_store_miss_wbq_block_replay_then_retry`，已分别保留在 `docs/bugs/open/BUG-001-CASE-001`、`BUG-001-CASE-002`（classification=unconfirmed），未删除、未放宽 expected。
- 波形缺口：对上述两个真实失败节点调用 WaveInfo（run=results/20261225T132504Z-695b3b05）均返回 `UT_WAVEFORM_INVALID`（`Native DUT produced no waveform; check trace build and registration before simulation`），且 `results/20261225T132504Z-695b3b05/waveforms/main` 为空；本阶段没有任何可引用的同轮原始波形，不伪造 `waveform_evidence`。后续动作：开启/修复原生波形构建与注册后复跑原节点，取得同轮波形再评估根因确认。
- 候选状态汇总：11 项 `unconfirmed`、1 项 `ruled-out`（S-S3-MISS-READY-1，仅针对当前编译 SV 构建，附反证与真实 PASS nodeid）、1 项 `out-of-domain`（S-SCALA-SV-VERSION-1，版本/输入一致性由设计负责人承接）。没有任何候选满足 `rtl` 的 confirmed requirement + 当前 run + 失败 nodeids + waveform_evidence 全部条件；所有需求仍为 inferred/open（derive 模式无 confirmed 独立输入）。
- 定向实验记录：本轮复用当前签名全量及其中真实 nodeid（见各候选 evidence），未改动既有已通过用例、规格签名或测试判据，未新增 RunToffee 运行。对没有现有用例覆盖或观察缺口的候选（S-ATOMIC-ID-1、S-EVT-HOLD-1、S-RESET-UNINIT-1、S-STORE-HIT-MISS-1、S-PROBE-ID-1、S-PREFETCH-STAT-1、S-STORE-MISS-READLINE-1、S-GROW-PERM-1、S-ERR-REPORT-1、S-PROBE-TAGCE-1、S-ARB-PRIORITY-1），缺失证据与下一实验已逐项写明，保持 unconfirmed，不以换标签或评语消除残余。

## 后续实验

1. 先取得外部权威输入：设计/版本负责人确认权威 RTL 版本、构建输入与端口合同（S-SCALA-SV-VERSION-1），并确认错误上报（OPEN-02）、ECC/flag 定义与错误分类（OPEN-05）、复位取消边界（MP-RESET）、BtoT 增长范围与 ProbeQueue 生产/公平性合同。
2. 修复原生波形构建与注册后，复跑两个 FAIL 原节点（`test_amo_replay_then_retry_completes[wbq_block]`、`test_store_miss_wbq_block_replay_then_retry`）取得同轮波形，并用于确认 WBQ 阻塞与 miss_req 握手的实际端口/内部时序。
3. 在合同确认后按各候选的下一实验构造合法前态与成对控制（S-ATOMIC-ID-1 唯一非零 id、S-PROBE-ID-1 id≥8 比较 bits_id、S-EVT-HOLD-1/S-PROBE-TAGCE-1 evict ready=0/1 与 CE、S-RESET-UNINIT-1 异步复位与首拍、S-STORE-MISS-READLINE-1 store miss 部分 mask、S-GROW-PERM-1 store vs AMO Branch、S-ERR-REPORT-1 flag/extra_meta 错误、S-ARB-PRIORITY-1 持续 probe 与低优先级请求）；每次实验保留原始 run/nodeid，不改动已通过判据，不把未执行场景写成 PASS。
