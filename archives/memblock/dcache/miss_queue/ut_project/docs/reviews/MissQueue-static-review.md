
# MissQueue RTL 静态候选审查

## 范围、版本与依据状态

- 本文件初始对应阶段 `5-static_bug_analysis`（RTL 静态候选分析），并在阶段 `16-static_bug_validation`（静态候选动态验证）更新候选状态与证据。`UTProject(action="inspect")` 确认本轮盘点 6 份 RTL：`MissQueue/MissQueue.sv`（801f2aba…d187）、`MissQueue/MissEntry.sv`（1ba4af78…146c）、`MissQueue/CMOUnit.sv`（def9afc3…620b）、`MissQueue/Arbiter16_MainPipeReq.sv`（b87278e7…6ef），参考源 `MissQueue/MissQueue.scala`（76263ef0…b432）与 `MissQueue/DCacheWrapper.scala`（c52c521b…eb4b）；与 `ut_project/results/input_inventory.json` 一致，来源版本未变。
- 对照 `ut_project/docs/spec/design/MissQueue.md`（15 behavior_groups / 24 requirements / 30 checkpoints）与 `guide_doc/ut_contracts.md`，逐文件审阅控制、状态、位宽、时序与并发。阶段 5 未构建、未运行；阶段 16 复用已签名全量运行 `results/20261225T131517Z-1f2d4122`（seed=17，70 PASS / 0 FAIL / 11 UNCERTAIN，full_selection=true，waveforms=false），逐项核对合法可达性、独立要求与现有原件。该运行无真实失败节点，因此没有候选可标 `rtl`，也未调用 WaveInfo 或生成波形证据；未新增全量或定向仿真，因为能区分原假设的既有实验已在该全量中执行，其余候选缺独立合同或合法输入域，额外仿真不能改变结论。候选不制造 Bug 或波形占位，不声称动态确认。
- 依据状态仍为 `document_mode=derive`、`documents={}`：提供文档与源码都是参考而非独立 confirmed 输入，本审查不能充当正确性 oracle，只用于指导后续合法事务实验。
- 应用可选 Skill `ext/toffee-ut/observation-precision`：对关键字段做规格语义、源码读写者、生成端口三向核对，摘要见下表，细项见候选清单。

## 观察精度三向对照（摘要）

| 字段/行为 | 规格与源码读写者 | 生成端口（实际可观察） | 判断与处置 |
|---|---|---|---|
| port 0 的 `resp.id/handled/merged` | Scala `io.resp(0)`（`MissQueue.scala:1413-1422`），DCacheWrapper 由 MainPipe 消费（`DCacheWrapper.scala:1584`） | 顶层只有 `io_resp_1..3_id/handled`（`MissQueue.sv:49-54`），无 `io_resp_0` | 未建立；候选 S-RESP0-MISSING，保持观察缺口 |
| `io.resp(i).merged` | `query_fire(i) && (followerMerged || mergeValid(i))`（`MissQueue.scala:1422`） | 未导出；`io_resp_<1..3>_handled` 等于同口 ready（`MissQueue.sv:13360-13364`） | 未建立；仅凭 ready 不能区分 merge/alloc |
| `io_cmo_resp` 的 address/nderr | Scala `CMOResp` 含 `address[63:0]`、`nderr`（`DCacheWrapper.scala:673-678`）；CMOUnit 驱动（`MissQueue.scala:340-341`）；DCacheWrapper 转发（`DCacheWrapper.scala:1630`） | 顶层仅 `io_cmo_resp_bits_denied`/`corrupt`（`MissQueue.sv:60-62`） | 生成端口裁剪；候选 S-CMO-RESP-TRIM |
| CMO 请求地址 | `CMOReq.address[63:0]`（`MissQueue.sv:58`、`DCacheWrapper.scala:670`） | `CMOUnit.sv:168` 输出 `req_address[47:0]` | 位宽截断候选 S-CMO-ADDR-TRUNC；PAddrBits 未在盘点文件中定义 |
| `io_mshr_store_empty` 统计范围 | 16 entry `req_hasStore` + 4 个 `parallel_pipe_regs` 中 store（`MissQueue.scala:1089-1090`） | 顶层 `MissQueue.sv:14599-14619` 包含 4 路 pipe_reg 项 | 与提供文档仅提 entry 有差异；候选 S-MSHR-STORE-EMPTY-PIPE |
| probe/replace 阻塞条件与覆盖 | probe 只汇总 entries（`MissQueue.scala:1113-1114`）；replace 汇总 entries 与 pipe_regs（`MissQueue.scala:1631-1636`）；文档称最后一拍后阻塞 | entry 输出 `MissEntry.sv:1429-1460`；顶层汇总 `MissQueue.sv:14120-14156` | 文档与 RTL 条件冲突；候选 S-PROBE-GRANTFIRST |
| Scala 验证断言 | primary_claim 唯一、同块 owner 唯一、coh state 单调、store merge alias、Grant 时 full_overwrite、grant 协议、follower 能力（`MissQueue.scala:525,612,627,684,846,1403-1407,1431-1434`） | 4 个 `.sv` 中 `assert` 匹配数为 0 | 生成 RTL 未保留自检；候选 S-ASSERTS-STRIPPED |

## 逐源与待确认事项

### MissQueue/MissQueue.sv（顶层，生成 RTL）

已核对：顶层端口清单（`MissQueue.sv:46-424`，无 `io_resp_0`、`io_cmo_resp` 仅 denied/corrupt）；4 口 `queryMQ` ready 与 `io_resp_*`（`3029-3077`、`13360-13368`）；同拍 leader/follower 与 `sameCycleMerge`/`leaderIdx`（`2365-2430`、`3023-3077`）；`parallel_pipe_regs` 更新与 `primary_claim` 到 16 个 `MissEntry` 的接线（`8853-9113`）；`io_mshr_store_empty`（`14599-14619`）、`io_full`（`14433`）、`io_store_block_block`（`14157-14198`）、`io_probe_block`/`io_replace_block` 汇总（`14120-14156`）；CMO 接线（`13057-13084`）、`io_mem_grant_*_ready`（`13792-13803`）、MainPipe 仲裁实例（`13085-13358`）。重复的按位 mux/初始化块抽样核对，未逐行抄录。

待确认：`io_resp_0` 缺失与 `io_cmo_resp` 裁剪是生成端口与 Scala 消费者（`DCacheWrapper.scala:1584,1630`）的直接差异，保留为候选；`io_full` 用 `num_valids` 而分配可用性用排除 spec 预留的 `initial_free`，差异只在 spec 路径可达；`io_mshr_store_empty` 包含 pipe_reg 与提供文档文字不一致。未发现 ready/valid 组合环或重复驱动。

### MissQueue/MissEntry.sv（16 项 MSHR 子模块）

已核对：状态机/标志 `s_acquire`、`s_grantack`、`s_mainpipe_req`、`w_grantfirst`、`w_grantlast`、`w_mainpipe_resp`、`w_refill_resp`、`no_pending` 的置位/清零（`MissEntry.sv:1127-1190`）；`release_entry` 对应的 `req_valid` 清除（`1127-1129`）与 AMO/非 AMO 的 `w_mainpipe_resp`/`w_refill_resp` 初始化差异（`1154-1157`）；`primary_ready`/`load_merge_ready`（`1319-1320`）；4 口 `secondary_ready` 窗口（`1345-1373`，端口 0 区分 `pf_source==0`，端口 1..3 的 `pf_source` 端口不存在且按 0 处理）；`refill_and_store_data` 的 alloc/merge/grant 三分支与按字节掩码（`728-736`、`761-1085`）；`refill_info` 输出（`1389-1427`，`store_mask` 顶层恒为全 1）；`mem_acquire` 字段（`1321-1344`，opcode 6/7 由 `full_overwrite` 选择、source=id、size=6）；`mem_finish`（`709`、`1342-1343`）；`main_pipe_req`（`710`、`1374-1388`）；probe/replace（`1429-1460`）；`req_hasStore`（`1466`）；`io_matched`/`io_l1Miss`/forward 输出（`1501-1510`）。

待确认：第二笔 store 合并数据路径在当前 RTL 中已有 `_GEN` 分支（`795-1020`）且 `req_store_mask` 在 `729` 做 OR，与提供文档 `MQ-STORE-MERGE-DATA-PENDING` 不一致，需动态两笔 store 对照判定；store 请求到达 load owner 在途 entry（首 beat 前）时 `secondary_ready` 要求 `alloc_is_store`（`1350`、`1357`、`1364`、`1371`），与提供文档通用合并描述存在差异；`io_probe_block` 使用 `w_grantfirst` 而 `io_replace_block` 无该条件（`1429` vs `1441`）；`io_mem_finish_valid_0 = ~s_grantack & w_grantfirst`（`709`）在首个 grant 后即可发 Finish；`w_grantfirst` 在 `1149` 由 `io_mem_grant_valid`（非 fire）置位，因 entry 的 grant ready 恒真且父层按 source/valid 选通，合法输入下等价，但依赖父层连接假设。

### MissQueue/CMOUnit.sv（CMO 子模块，全文 176 行已读）

已核对：4 状态 FSM（idle=0→sreq=1→wresp=2→lsq_resp=3，`CMOUnit.sv:79-92,94-121`）；`io_req_ready = state==0`、`req_chanA_valid = state==1 && !wfiReq`、`resp_chanD_ready = state==2`、`resp_to_lsq_valid = &state`（`79-84,164-172`）；`req_channel` 在 `io_req.fire` 时取 `address[6]`（`118-119`）；`io_channel_sel = state==1 && req_channel`（`174`）；opcode 映射 `2→4'hE(14)`、`1→{3'h6,1}=13`、其余（含 0 与 3..7）→12（`166-167`）；A 通道地址 `req_address[47:0]`（`168`）；denied/corrupt 在 CBOAck 握手拍更新并在 resp 输出（`94-121,169-172`）；`no_pending` 与 `wfiSafe` 逻辑（`116,120,173`）。

待确认：`CMOReq.opcode` 在 `DCacheWrapper.scala:669` 注释含 `3-cbo.zero`，但 `CMOUnit.sv:166-167` 将 3 及 4..7 静默映射为 opcode 12（Clean）；`CMOReq.address[63:48]` 被 `CMOUnit.sv:168` 截断；`CMOResp.address/nderr` 未出现在生成端口。均保持 `unconfirmed`。

### MissQueue/Arbiter16_MainPipeReq.sv（16 路 MainPipe 请求仲裁）

已核对：纯组合固定优先级仲裁，`io_in_0_ready = io_out_ready`，`io_in_k_ready = ~OR(io_in_0..k-1 valid) & io_out_ready`（`Arbiter16_MainPipeReq.sv:277-307`）；输出 valid 为 16 路 valid 或（`307`）；各 payload 按最低编号 valid 的优先级链选择（`308-755`）；无状态、无轮转。顶层在 `MissQueue.sv:13085` 实例化，Scala 侧为 `arbiter(entries.map(_.io.main_pipe_req), io.main_pipe_req, Some("main_pipe_req"))`（`MissQueue.scala:1628`，`arbiter` 定义不在盘点文件内）。

待确认：固定优先级在低编号 entry 因 `main_pipe_replay`/`evict_BtoT_way` 反复重发时可长期压过高编号 entry 的 `main_pipe_req`；无独立公平性要求，保留候选。

### MissQueue/MissQueue.scala（参考源，1831 行已全文核对）

已核对：`MissReq`/`MissReqPipeRegBundle` 字段与 `computeMatchSignals`/`merge_req`（`44-264`）；`CMOUnit`（`266-347`）；`MissEntry` 全部状态、数据合并、`refill_info`、`probe/replace`、`mem_acquire/finish/main_pipe_req`（`349-996`）；`MissQueue` 的 `parallel_pipe_regs`、`initial_free`、Kogge-Stone 前缀和、`sameCycleMerge`/`leaderIdx`、`allocValid`/`mergeValid`、`targetMshrId`、`queryMQ.ready`、`resp`、`mshr_store_empty`、`full`、`store_block`、`probe/replace` 汇总、CMO 与 grant 路由、TLArbiter 与 `arbiter` 调用（`998-1831`）。与生成 `.sv` 的关键表达式逐项对照，未发现语义不一致；`io.full` 在 `1663` 与 `1797` 两次赋值，按 Chisel 最后连接语义以 `1797`（`num_valids == 16`）为准，与 `MissQueue.sv:14433` 一致。

待确认：Scala 中的验证断言（`525` primary claim 唯一、`612` coh state 单调、`627` store merge alias、`684` Grant 时 full_overwrite、`846/849` grant 协议、`1403-1407` 同块 owner 唯一、`1431-1434` follower 能力、`1427-1429` follower 需 leader fire）在生成 `.sv` 中全部不存在；同拍 follower 不经过 merge 分支的 `req_coh` 更新/断言。保留候选。

### MissQueue/DCacheWrapper.scala（参考源，Bundle/端口定义）

已核对：`selectChannel`（`380-391`，双通道取 `get_block(addr)` 低位，2 通道即 `addr[6]`，`channelSelByAddr` 为真；否则断言不支持的 MSHR 分片）；`get_alias`/`is_alias_match`（`297-318`，mode 1 为 `hashBitPairs`，生成 RTL 的 alias XOR 与之对应）；`CMOReq`（`668-671`，注释含 opcode 3-cbo.zero）；`CMOResp`（`673-678`，含 `address/nderr/denied/corrupt`）；`DCacheMQQueryIOBundle`（`935-939`，`MissReq` 全字段）；`mainPipe.io.miss_resp := missQueue.io.resp(0)`（`1584`）与 `ldu(w).io.miss_resp := missQueue.io.resp(w+1)`（`1585`）；`cmoOpReq/cmoOpResp` 与 MissQueue 的直连（`1629-1630`）。

待确认：`CMOResp.address/nderr` 与 `io.resp(0)` 的消费者关系表明生成顶层的裁剪会限制本层可观察性；`arbiter` 定义不在盘点文件中，无法从源码确认固定优先级是否为预期策略。

## 动态复核处置（16-static_bug_validation）

阶段 16 逐项复核 14 个候选，复用已签名全量运行 `results/20261225T131517Z-1f2d4122`（70 PASS / 0 FAIL / 11 UNCERTAIN，无真实失败节点）。处置汇总：`ruled-out` 1 项、`out-of-domain` 2 项、`unconfirmed` 11 项、`rtl` 0 项；所有声称的动态实验均绑定该 run 的实际 nodeid，未以标签或评语消除残余。

| 候选 | 状态 | 当前执行依据 / 缺失与下一实验 |
|---|---|---|
| S-STORE-MERGE-DATA | ruled-out | `tests/test_scenario_templates.py::test_template_store_data_second_merge`（PASS）：第二笔 store 字节与独立 64B 模型一致，直接反证字节丢失假设 |
| S-STORE-INTO-LOAD-OWNER | unconfirmed | 无对应原生运行；缺独立合并窗口合同；下一实验：load owner 后同块 store + store→store/load→load 成对控制 |
| S-PROBE-GRANTFIRST | unconfirmed | `tests/test_deferred_observation.py::test_deferred_probe_replace_conflict`（UNCERTAIN）记录三阶段快照；缺独立阻塞合同 |
| S-FINISH-FIRST-BEAT | unconfirmed | `test_template_merge_window_closed`（PASS）观察首拍后 Finish；缺独立 TL GrantAck 时序合同与两拍顺序断言 |
| S-RELEASE-AMO-VS-NONAMO | unconfirmed | `test_deferred_release_amo_vs_nonamo`（UNCERTAIN）成对观察；缺独立释放合同 |
| S-CMO-OPCODE3 | unconfirmed | `test_template_cmo_opcodes` 仅覆盖 0/1/2；opcode 3/4..7 被 env 合法域拒绝；缺负责人确认合法域 |
| S-CMO-RESP-TRIM | unconfirmed | 静态端口裁剪；`test_template_cmo_ack_error` 仅验 denied/corrupt；缺消费者合同 |
| S-CMO-ADDR-TRUNC | unconfirmed | 现有 CMO 用例地址均低于 2^48；缺 PAddrBits/合法物理地址位宽 |
| S-RESP0-MISSING | unconfirmed | 间接对账用例 PASS（`test_template_if_ready_port0_indirect`、`test_template_merge_port0_indirect`、`test_template_multi_port0_acct`、`test_template_alloc_bitmap_sweep_and_full_boundary`）；直接端口仍缺 |
| S-SAMECYCLE-COH | unconfirmed | 现有同拍用例默认 coh_state=0；缺高 coh_state follower 运行与独立权限映射 |
| S-ASSERTS-STRIPPED | out-of-domain | 验证层承接（testbench/checker 与上层）；6 个 checker 负对照 PASS；部分 Scala 不变式仍待补独立检查 |
| S-ARB-FIXED-PRIORITY | unconfirmed | 现有并发用例未构造 replay 饥饿窗口；缺独立公平性要求 |
| S-MSHR-STORE-EMPTY-PIPE | unconfirmed | `test_template_store_flag_pipe_reg`（PASS）观察到 pipe_reg 拍即 0；缺独立统计范围合同 |
| S-FULL-RESERVE-DIFF | out-of-domain | spec reserve 路径出域，承接 DCache 顶层/后续配置；独立依据为提供文档 91-95 与 design 规格 3/6.2 |

## 候选清单（YAML）

```yaml
kind: static_review
dut: MissQueue
sources:
  - path: MissQueue/MissQueue.sv
    review: >-
      已核对顶层端口（无 io_resp_0、io_cmo_resp 仅 denied/corrupt）、4 口 queryMQ ready 与 resp、同拍 leader/follower 与 leaderIdx、parallel_pipe_regs 更新、primary_claim 与 16 个 MissEntry 接线、mshr_store_empty/full、store_block、probe/replace 汇总、CMO 接线、mem_grant ready 与 MainPipe 仲裁实例；关键控制/位宽/并发路径已读，重复按位 mux 抽样核对。候选：S-RESP0-MISSING、S-CMO-RESP-TRIM、S-SAMECYCLE-COH、S-FULL-RESERVE-DIFF、S-MSHR-STORE-EMPTY-PIPE。
  - path: MissQueue/MissEntry.sv
    review: >-
      已核对状态机与标志（s_acquire/s_grantack/s_mainpipe_req/w_grantfirst/w_grantlast/w_mainpipe_resp/w_refill_resp/no_pending）、req_valid 释放与 AMO/非 AMO 释放条件、primary_ready/load_merge_ready、4 口 secondary_ready 窗口、refill_and_store_data 的 alloc/merge/grant 分支与字节掩码、refill_info、mem_acquire/finish/main_pipe_req、probe/replace、req_hasStore、forward 输出。候选：S-STORE-MERGE-DATA、S-STORE-INTO-LOAD-OWNER、S-PROBE-GRANTFIRST、S-FINISH-FIRST-BEAT、S-RELEASE-AMO-VS-NONAMO。
  - path: MissQueue/CMOUnit.sv
    review: >-
      全文 176 行已读：4 状态 FSM、req_ready/chanA_valid/resp_chanD_ready/resp_to_lsq_valid、address[6] 通道选择与寄存、opcode 12/13/14 映射、A 通道 address[47:0]、CBOAck denied/corrupt 捕获与输出、no_pending/wfiSafe。候选：S-CMO-OPCODE3、S-CMO-ADDR-TRUNC、S-CMO-RESP-TRIM。
  - path: MissQueue/Arbiter16_MainPipeReq.sv
    review: >-
      已核对 16 路纯组合固定优先级仲裁：ready 链 277-307、valid 或 307、payload 优先级 mux 308-755；无状态与轮转。顶层在 MissQueue.sv:13085 实例化。候选：S-ARB-FIXED-PRIORITY。
  - path: MissQueue/MissQueue.scala
    review: >-
      1831 行已全文核对：MissReq/MissReqPipeRegBundle、CMOUnit、MissEntry、MissQueue 全逻辑及断言；与生成 .sv 的关键表达式逐项对照未发现语义不一致；io.full 两次赋值按最后连接语义取 num_valids==16。记录 Scala 断言在生成 RTL 中缺失（候选 S-ASSERTS-STRIPPED）及同拍 follower 不经过 merge 分支 req_coh 更新（候选 S-SAMECYCLE-COH 的支持证据）。
  - path: MissQueue/DCacheWrapper.scala
    review: >-
      参考源：核对 selectChannel（双通道按 addr[6]）、get_alias/is_alias_match（mode 1 hashBitPairs 与生成 RTL alias XOR 对应）、CMOReq（注释含 opcode 3-cbo.zero）、CMOResp（含 address/nderr）、DCacheMQQueryIOBundle、io.resp(0) 的 MainPipe 消费者（1584）与 cmoOpReq/cmoOpResp 直连（1629-1630）。作为 S-RESP0-MISSING、S-CMO-RESP-TRIM、S-CMO-OPCODE3 的消费者/来源证据。
candidates:
  - id: S-STORE-MERGE-DATA
    source: MissQueue/MissEntry.sv
    line: 795
    hypothesis: >-
      在合法两笔 store 合并场景（同 64B 块、同 alias，第二笔在第一笔 refill 响应前被接受）中，第二笔 store 的字节可能未进入 refill_and_store_data，最终 io_refill_info_bits_store_data 只含第一笔 store 字节；若动态两笔 store 实验观察到第二笔覆盖字节正确出现在 refill 行，则该假设被否定。
    status: ruled-out
    evidence: >-
      动态复核（阶段 16）基于已签名全量运行 results/20261225T131517Z-1f2d4122（seed=17，70 PASS/0 FAIL/11 UNCERTAIN）：
      tests/test_scenario_templates.py::test_template_store_data_second_merge（S-STORE-DATA-SECOND-MERGE，PASS）以 port 0 接受部分写 store owner
      0x19000/alias=1，refill 前再接受同块同 alias 第二笔 store，未产生第二次 Acquire；两拍 GrantData 后
      io_refill_info_bits_store_data 与独立 64B 字节模型（L2 两拍 + 第一笔 + 第二笔覆盖）完全相等，store_mask=全 1。这直接否定
      “第二笔 store 字节未进入 refill_and_store_data”的原假设；MissEntry.sv:729/795-1020 的 merge 分支已实现与观察一致。
      适用范围：已测的 port 0 部分写、同块同 alias、refill 前合并；不外推到其他 mask/alias 或 port 1..3
      （port 1..3 无 store_data 字段，S-MERGE-STORE-HIT 仅验证其合并记账与 port 0 字节合并）。
  - id: S-STORE-INTO-LOAD-OWNER
    source: MissQueue/MissEntry.sv
    line: 1350
    hypothesis: >-
      store 请求到达一个由 load 分配且首 grant 尚未到达的在途 entry（同块同 alias）时，RTL 既不合并也不分配（io_queryMQ_ready=0），因为 store 合并要求 alloc_is_store（MissEntry.sv:1350/1357/1364/1371）；这与提供文档 MQ-FP-002 对“首个 refill beat 之前到达的第二个 miss 可合并”的通用描述可能不一致，形成请求被延迟到该 entry 释放后的行为。
    status: unconfirmed
    evidence: >-
      静态依据 MissEntry.sv:1345-1373 的 secondary_ready 对 store 合并要求 alloc_is_store，且 MissQueue.scala:742-745/1234-1238
      同块拒绝。当前全量 results/20261225T131517Z-1f2d4122 的 70 PASS/11 UNCERTAIN 中没有向 load owner 发送同块 store 的用例
      （S-MERGE-WINDOW-CLOSED 为 load→load，S-MERGE-STORE-HIT/S-STORE-DATA-SECOND-MERGE 为 store→store，S-MERGE-AMO-NOMERGE 为 AMO→load），
      因此合法可达性与 ready=0/不合并行为尚无原生运行证据，也缺独立合并窗口合同（提供文档通用描述与 RTL alloc_is_store 条件冲突）。
      下一实验：port 1 先发 load owner 且首 grant 未回，port 0 发同块同 alias 合法 store，采样 store ready/resp、Acquire 计数与后续
      entry 分配，并以 store→store 与 load→load 成对控制区分；合同确认前保持 unconfirmed。
  - id: S-PROBE-GRANTFIRST
    source: MissQueue/MissEntry.sv
    line: 1429
    hypothesis: >-
      probe 阻塞条件为 req_valid && w_grantfirst && 块地址匹配 && alias 匹配（MissEntry.sv:1429-1440），即首个 grant 到达后即阻塞；replace 条件无 w_grantfirst（1441-1460），从 entry 分配起即阻塞且顶层还覆盖 parallel_pipe_regs。若提供文档 MQ-FP-007 的“已完成最后一个 beat 后阻塞”为正确合同，则 probe/replace 在首 beat 后、末 beat 前会提前阻塞。
    status: unconfirmed
    evidence: >-
      动态观察已执行：results/20261225T131517Z-1f2d4122 中 tests/test_deferred_observation.py::test_deferred_probe_replace_conflict
      （S-PROBE-REPLACE-CONFLICT，UNCERTAIN）在 in_pipe_reg、before_first_beat、after_first_beat 三阶段及 alias_mismatch/block_mismatch
      对照下驱动 io_probe_req/io_replace_req 并记录 io_probe_block/io_replace_block 快照，仅断言输出为 0/1 且 mismatch 为 0；
      该运行未提供可判定的阻塞合同。静态读码仍确认 probe 条件含 w_grantfirst（MissEntry.sv:1429-1440）、replace 无该条件（1441-1460），
      与提供文档“完成最后一个 beat 后阻塞”冲突；缺独立阻塞合同与 pipe_reg 覆盖依据，故保持 unconfirmed。
      下一实验：待负责人澄清阻塞条件后，按三阶段快照断言期望值并补 probe 是否覆盖 parallel_pipe_regs 的定向对照。
  - id: S-FINISH-FIRST-BEAT
    source: MissQueue/MissEntry.sv
    line: 709
    hypothesis: >-
      io_mem_finish_valid_0 = ~s_grantack && w_grantfirst（MissEntry.sv:709），而 w_grantfirst 在 1149 由任意 io_mem_grant_valid 置位；对两拍 GrantData，Finish（GrantAck）可能在第二拍到达前即有效并握手。若独立 TileLink 合同要求 GrantAck 在 Grant 全部 beat 接收后发送，则存在协议时序违例。
    status: unconfirmed
    evidence: >-
      动态运行已观察到首拍后即产生 Finish：results/20261225T131517Z-1f2d4122 中
      tests/test_scenario_templates.py::test_template_merge_window_closed（S-MERGE-WINDOW-CLOSED，PASS）在仅发送第一拍 GrantData 后
      wait_finish 即断言 Finish 通道/sink 成功，随后才发送第二拍；S-FINISH-BACKPRESSURE/S-FINISH-ONCE（同 run，PASS）也验证单拍后
      Finish 背压保持与仅一次握手。但现有测试未断言 Finish 相对两拍 Grant 的先后顺序，且缺独立 TileLink GrantAck 时序条款
      （提供文档只写收到 grant 后回发 sink），不能据此判 rtl。下一实验：两拍 GrantData + finish_ready=1 记录 Finish 握手沿与两拍
      Grant 握手沿，并设 finish_ready=0 背压对照，与负责人提供的独立 TL 模型比较。
  - id: S-RELEASE-AMO-VS-NONAMO
    source: MissQueue/MissEntry.sv
    line: 1127
    hypothesis: >-
      entry 释放条件为 s_grantack && w_mainpipe_resp && w_refill_resp（MissEntry.sv:1127-1129）；分配时非 AMO 清 w_refill_resp（等 s3_refill_resp），AMO 清 w_mainpipe_resp（等 main_pipe_resp/ack_miss_queue）（1154-1157）。若按提供文档 MQ-FP-006 要求三者齐全才释放，则非 AMO 只给 Finish+s3_refill_resp 或 AMO 只给 Finish+ack_miss_queue 时会提前释放；若合同按类型区分则相反。
    status: unconfirmed
    evidence: >-
      动态观察已执行：results/20261225T131517Z-1f2d4122 中 tests/test_deferred_observation.py::test_deferred_release_amo_vs_nonamo
      （S-RELEASE-AMO-VS-NONAMO，UNCERTAIN）分别建立 AMO(id0) 与 load(id1)，各回 Finish 后对两者施加相同确认对
      （s3 refill_resp=1 + ack_miss_queue=1）并采样 release/reuse 快照，仅断言 accepted/acquires/finishes/pending 与快照有效；
      缺独立释放合同（提供文档称三者齐全 vs RTL 按 AMO/非 AMO 清不同标志，design 规格 MQ-RELEASE 为 open），未形成可判定的释放拍或复用差异结论。
      下一实验：合同确认后按 Finish/Finish+s3_refill_resp/Finish+ack_miss_queue/三者齐全子集矩阵断言释放拍与同 id 复用；
      当前保持 unconfirmed。
  - id: S-CMO-OPCODE3
    source: MissQueue/CMOUnit.sv
    line: 166
    hypothesis: >-
      CMO A 通道 opcode 映射仅区分 req_opcode==2（4'hE=14）与 ==1（13），其余（含 0 与 3..7）一律输出 12（Clean）（CMOUnit.sv:166-167）；DCacheWrapper.scala:669 注释定义 opcode 3 为 cbo.zero，因此合法 opcode=3 请求会被当作 cbo.clean 执行，4..7 也未拒绝。
    status: unconfirmed
    evidence: >-
      现有动态运行 results/20261225T131517Z-1f2d4122 的 tests/test_scenario_templates.py::test_template_cmo_opcodes（S-CMO-OPCODES，PASS）
      仅覆盖合法 opcode 0/1/2 及两通道；env/transactions.py:446-448 的 CmoRequest 校验将合法域限制为 0..2，因此 opcode 3 与 4..7
      不能作为合法激励驱动，未安排定向实验。静态读码确认 CMOUnit.sv:166-167 将 2→14、1→13、其余（含 3 与 4..7）→12，
      但 DCacheWrapper.scala:669 注释含 3-cbo.zero，且无独立资料确认 opcode 3 在本 DUT 的合法域与期望编码，故保持 unconfirmed。
      下一实验：请接口负责人确认 opcode 3 是否合法及期望映射；确认后扩展合法域并送 3/4..7 采样 A 通道 opcode/响应。
  - id: S-CMO-RESP-TRIM
    source: MissQueue/MissQueue.sv
    line: 60
    hypothesis: >-
      生成顶层 io_cmo_resp 只导出 valid/denied/corrupt（MissQueue.sv:60-62），缺少 Scala CMOResp 的 address[63:0] 与 nderr（DCacheWrapper.scala:673-678；CMOUnit 在 MissQueue.scala:340-341 驱动，DCacheWrapper.scala:1630 直连 cmoOpResp）；需要这两个字段的消费者无法从本 DUT 端口观察。
    status: unconfirmed
    evidence: >-
      静态三向核对确认生成顶层 io_cmo_resp 仅 valid/denied/corrupt（MissQueue.sv:60-62），CMOUnit.sv:169-172 无 address/nderr，
      而 Scala CMOResp 含 address[63:0]/nderr（DCacheWrapper.scala:673-678）。动态运行 results/20261225T131517Z-1f2d4122 中
      tests/test_scenario_templates.py::test_template_cmo_ack_error（S-CMO-ACK-ERROR，PASS）仅能验证 denied/corrupt 透传，
      无法观察缺失字段。缺独立消费者合同（DCacheWrapper MainPipe 是否使用 address/nderr，或由上层承接/补充导出），
      故保持 unconfirmed；下一动作：请接口负责人确认消费者需求或由上层承接，再决定是否补充端口/观察义务。
  - id: S-CMO-ADDR-TRUNC
    source: MissQueue/CMOUnit.sv
    line: 168
    hypothesis: >-
      CMO 请求地址为 64 位（MissQueue.sv:58、DCacheWrapper.scala:670），但 io_req_chanA_bits_address 直接取 req_address[47:0]（CMOUnit.sv:168），高 16 位被静默截断；若合法物理地址高位于 [63:48] 非零（取决于未在盘点文件中定义的 PAddrBits），A 通道地址与请求不一致。
    status: unconfirmed
    evidence: >-
      静态依据 CMOUnit.sv:168 取 req_address[47:0]，顶层 CMO 请求地址为 64 位（MissQueue.sv:58、DCacheWrapper.scala:670）；
      现有动态运行 results/20261225T131517Z-1f2d4122 的 CMO 用例（test_template_cmo_opcodes、test_template_cmo_channel_pair，
      PASS）地址均在 2^48 以下并断言 address==address&ADDR48_MASK，未覆盖 bit48=1。盘点文件未定义 PAddrBits，
      env/transactions.py:449 允许 64 位 CmoRequest.address，无法确认高位非零是否属合法输入域，故未做高位定向实验，保持 unconfirmed。
      下一实验：确认 PAddrBits/合法物理地址位宽；若 PAddrBits>48，送含 bit48=1 的请求比较 A 通道 address；
      若 PAddrBits=48，则记录高位应为 0 的合法输入约束。
  - id: S-RESP0-MISSING
    source: MissQueue/MissQueue.sv
    line: 49
    hypothesis: >-
      生成顶层只导出 io_resp_1..3_id/handled（MissQueue.sv:49-54），缺少 Scala io.resp(0)（MissQueue.scala:1413-1422，DCacheWrapper.scala:1584 由 MainPipe 消费）的 id/handled/merged；port 0 的分配/合并记账只能经 Acquire source、MainPipe miss_id、entry 计数间接推断，可能掩盖 port 0 的 merge/alloc 记账错误。
    status: unconfirmed
    evidence: >-
      生成顶层确实只导出 io_resp_1..3_id/handled（MissQueue.sv:49-54），无 io_resp_0 与 merged。动态运行
      results/20261225T131517Z-1f2d4122 已执行间接对账用例并 PASS：tests/test_scenario_templates.py::test_template_if_ready_port0_indirect
      （S-IF-READY-PORT0-INDIRECT）、test_template_merge_port0_indirect（S-MERGE-PORT0-INDIRECT）、test_template_multi_port0_acct
      （S-MULTI-PORT0-ACCT）、test_template_alloc_bitmap_sweep_and_full_boundary（S-ALLOC-BITMAP-SWEEP），通过 Acquire source/miss_id、
      无第二次 Acquire、新增 entry 计数与最低空闲 id 对账 port 0 分配/合并；但直接 resp0/merged 仍不可见，无法证明间接判据能区分全部
      错误或替代直接端口义务。保持 unconfirmed；下一动作：负责人补充导出/确认上层承接，或给出间接判据区分力的独立证明。
  - id: S-SAMECYCLE-COH
    source: MissQueue/MissQueue.sv
    line: 2392
    hypothesis: >-
      同拍 follower 只共享 leader 的 MSHR id（MissQueue.sv:2392-2430、3029-3077），不触发 entry 的 merge 事件；Scala 在后续周期 merge 时更新 req.req_coh 并断言新 state <= 旧 state（MissQueue.scala:612-615；MissEntry.sv:745-746 仅对 merge|alloc 更新 req_req_coh_state）。当同拍 follower 的 req_coh_state 高于 leader 时，其权限需求可能未被 Acquire grow param/refill 权限体现。
    status: unconfirmed
    evidence: >-
      静态依据 MissQueue.sv:2392-2430、3029-3077 的同拍 follower 共享 leader MSHR id 且 sameCycleMerge 不比较 req_coh_state，
      而 MissEntry.sv:745-746 仅对 merge|alloc 更新 req_req_coh_state，Scala 断言（MissQueue.scala:612-615）在生成 RTL 中缺失。
      现有动态运行 results/20261225T131517Z-1f2d4122 中 S-MULTI-LEADER-FOLLOWER（test_template_multi_leader_follower，PASS）
      同拍请求均用默认 coh_state=0；S-MULTI-PORT0-ACCT 同样未变化 coh_state；S-STORE-PERM-COH-PAIR（PASS）只对单笔 store
      变化 coh_state；S-MULTI-INCOMPATIBLE-NOMERGE 的 AMO coh_state=1 属不兼容拒绝而非同拍 follower。故同拍 follower 高 coh_state
      场景尚无原生运行证据，且缺 req_coh_state→Acquire grow param/权限的独立合同。下一实验：同拍 port0/port1 同块同 alias load
      设不同 coh_state，采样 Acquire param 与 refill 权限，并与 follower 单独请求成对控制比较；当前保持 unconfirmed。
  - id: S-ASSERTS-STRIPPED
    source: MissQueue/MissQueue.scala
    line: 525
    hypothesis: >-
      Scala 的验证断言未出现在生成的 .sv 中（4 个 .sv 内 assert 匹配数为 0）：primary_claim 唯一（525）、同块 owner 唯一（1403-1407）、coh state 单调（612）、store merge alias（627）、Grant 时 full_overwrite（684）、grant 协议（846/849）、follower 能力（1431-1434）等。DUT 不会自检这些不变式，若 testbench 未独立检查，违规输入可能静默通过。
    status: out-of-domain
    evidence: >-
      该候选不是已观察到的 DUT 功能违约，而是验证层检查义务的承接：静态核对 4 个生成 .sv 中 assert 匹配数为 0，
      Scala 断言（primary_claim 唯一 525、coh 单调 612、store merge alias 627、Grant 时 full_overwrite 684、grant 协议 846/849、
      同块 owner 唯一 1403-1407、follower 能力 1431-1434）未生成。独立依据为实际源码差异；承接范围为 testbench/checker
      （ut_project/env/checker.py）与上层/形式化工具，不属 MissQueue RTL 功能缺陷分类。动态运行 results/20261225T131517Z-1f2d4122
      中 tests/test_env_selftest.py 的 6 个 checker 负对照（test_checker_rejects_wrong_field_in_accept_snapshot、
      test_checker_rejects_wrong_identity_and_duplicate_acquire、test_checker_rejects_lost_and_duplicate_accept_response、
      test_checker_rejects_grant_field_mismatch_and_finish_errors、test_checker_rejects_refill_error_and_mask_mismatch、
      test_checker_rejects_zero_accept_without_response）PASS，证明部分独立检查可检出注入错误；但上述 Scala 断言对应的
      primary_claim/同块 owner 唯一/coh 单调/store merge alias/full_overwrite/follower 能力等不变式仍需在 checker 或上层补齐
      独立检查与负对照，作为残余记录，不声称已全部覆盖。
  - id: S-ARB-FIXED-PRIORITY
    source: MissQueue/Arbiter16_MainPipeReq.sv
    line: 291
    hypothesis: >-
      MainPipe 请求仲裁为固定优先级（低编号优先，Arbiter16_MainPipeReq.sv:291-307），无轮转；低编号 entry 在 main_pipe_replay/evict_BtoT_way 后反复重发 main_pipe_req 时，高编号 entry 的安装请求可能被长期延迟或饥饿（io_main_pipe_req_ready 有背压时更明显）。
    status: unconfirmed
    evidence: >-
      静态依据 Arbiter16_MainPipeReq.sv:277-307 为低编号固定优先级、无轮转；MissQueue.sv:13085 实例化，Scala 调用 arbiter(...)
      （MissQueue.scala:1628）但 arbiter 定义不在盘点文件内，且无独立公平性/有界授予要求。现有全量
      results/20261225T131517Z-1f2d4122 中多 entry 并发用例（S-ALLOC-BITMAP-SWEEP、S-MULTI-*，PASS）只验证单次授予/身份，
      未构造低编号 entry 持续 replay 重发同时高编号 entry 等待的饥饿窗口，无原生运行证据。保持 unconfirmed；
      下一实验：令 entry0 持续 main_pipe_replay 重发、entry15 持续 valid，在有界窗口观察 entry15 授予，并设低/高编号单独请求对照；
      仅在独立公平性合同确认后才能判定是否违约。
  - id: S-MSHR-STORE-EMPTY-PIPE
    source: MissQueue/MissQueue.sv
    line: 14599
    hypothesis: >-
      io_mshr_store_empty 统计 16 个 entry 的 req_hasStore 与 4 个 parallel_pipe_regs 中 reg_valid && source==1 的 store（MissQueue.sv:14599-14619、MissQueue.scala:1089-1090），因此 store 在被接受后的 pipe_reg 周期即把标志置 0，比 entry 建立早一拍；提供文档 MQ-FP-010 文字仅提 entry，若独立合同仅计 entry，则观察到的转换点会提前。
    status: unconfirmed
    evidence: >-
      动态运行已观察到 RTL 含 pipe_reg：results/20261225T131517Z-1f2d4122 中
      tests/test_scenario_templates.py::test_template_store_flag_pipe_reg（S-STORE-FLAG-PIPE-REG，PASS）逐拍采样
      io_mshr_store_empty：load 接受/pipe/entry 周期均保持 1；store 在接受拍（pipe_reg 前）与 pipe_reg 拍已为 0、entry 生效后仍 0、
      释放后恢复 1；S-STORE-FLAG-BASIC/MULTI-RELEASE（同 run，PASS）验证 load 不改变、多个 store 全释放后恢复。
      静态读码确认 MissQueue.sv:14599-14619 统计 16 entry req_hasStore + 4 路 parallel_pipe_regs store。但提供文档
      MQ-FP-010 文字仅提 entry，缺独立合同确认 pipe_reg 是否应计入（OBS-STORE-FLAG 仍 open），故保持 unconfirmed。
      下一实验：请接口负责人确认统计范围；若独立合同要求仅计 entry，则据本观察保留转换拍差异并补相应期望。
  - id: S-FULL-RESERVE-DIFF
    source: MissQueue/MissQueue.sv
    line: 14433
    hypothesis: >-
      io_full 使用 num_valids（PopCount(~primary_ready)，MissQueue.sv:14433、5928-5943）等于 16；而分配可用性使用排除 spec 预留的 initial_free（2199-2278）与 noFreeEntry。spec 预留占满剩余空闲槽时可能出现 io_full=0 但无可分配 entry（noFreeEntry=1），或 io_full 与实际接受能力不一致。
    status: out-of-domain
    evidence: >-
      独立依据：提供功能点文档第 91-95 行明确 speculative miss 预留未纳入本轮范围，design 规格第 3 节与 6.2 节将
      spec_query/reserve 路径列为出域并由 DCache 顶层/后续配置承接；该差异只在 spec_query/reserve 预留占满空闲槽时出现。
      承接范围：DCache 顶层或启用 speculative miss 的后续配置/场景；本 UT 当前全量 results/20261225T131517Z-1f2d4122
      未驱动 spec_query/spec_fabric 预留（仅保持合法中性），无该路径原生运行证据；io_full 本身在 MQ-FULL 为 open，
      不据此判本层功能违约。该候选不作为本 UT 通过或失败依据。
```

## 后续实验与残余（阶段 16 更新）

阶段 5 的原始实验计划保留如下（历史记录）；阶段 16 已执行/复用状态见上节与 YAML evidence：

1. 已完成/已复用：store 分配 + 同块第二笔 store 合并 + 两拍 GrantData，独立 64B 模型对照（S-STORE-MERGE-DATA 已 ruled-out）；S-STORE-INTO-LOAD-OWNER 尚无对应运行，列为下一实验。
2. 已执行观察：probe/replace 三阶段快照（S-PROBE-REPLACE-CONFLICT，UNCERTAIN）；合同澄清后再断言期望并补 pipe_reg 覆盖对照。
3. 已执行观察：两拍流程中首拍后即观察到 Finish（S-MERGE-WINDOW-CLOSED 等）；缺独立 TL 时序合同与显式两拍顺序断言，列为下一实验。
4. 已执行观察：AMO/非 AMO 释放成对观察（S-RELEASE-AMO-VS-NONAMO、S-RELEASE-SUBSET-COMBOS，UNCERTAIN）；合同确认后按子集矩阵断言。
5. CMO opcode=0/1/2 全流程已 PASS（S-CMO-OPCODES 等）；opcode=3/4..7 因合法域未确认未驱动；bit48=1 因 PAddrBits 未定义未驱动；cmoOpResp address/nderr 消费者合同待确认。
6. port 0 间接对账已 PASS（S-IF-READY-PORT0-INDIRECT、S-MERGE-PORT0-INDIRECT、S-MULTI-PORT0-ACCT、S-ALLOC-BITMAP-SWEEP），直接端口仍缺；同拍不同 req_coh_state follower 尚无运行。
7. 已执行 6 个 checker 负对照 PASS；Scala 断言对应的其余不变式仍需在 checker/上层补齐；16 路 replay 饥饿窗口尚未构造。
8. io_mshr_store_empty 逐拍观察已执行（S-STORE-FLAG-PIPE-REG PASS），统计范围合同待确认；spec 预留 io_full 差异保持 out-of-domain，由 DCache 顶层/后续配置承接。

## 边界声明

- 阶段 5 仅完成逐文件静态审阅与候选登记；阶段 16 复用已签名全量运行 `results/20261225T131517Z-1f2d4122` 更新候选状态与证据，未新增仿真、未生成波形或 Bug。当前 0 FAIL，无候选可标 `rtl`；`unconfirmed` 项保留为真实残余，不代表缺陷已确认或对应要求已通过。
- 后续阶段动态复核时应保留独立 expected 与成对控制；若获得独立合同或补充端口，再更新本文件候选状态与观察清单，不删改历史证据。
