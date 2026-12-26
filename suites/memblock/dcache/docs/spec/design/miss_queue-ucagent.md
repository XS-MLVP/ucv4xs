
# MissQueue 设计规格

## 范围与来源

本 DUT 为香山固定基线 `public-9b0eeb0a5` / XiangShan `9b0eeb0a578200b0cff50e0f03f10d459adef1ab` /
DefaultConfig 生成的真实 `MissQueue` 模块（16 项 MSHR 阵列，含 16 个 `MissEntry` 与 `CMOUnit`）。
本次输入经 `UTProject(action="inspect")` 盘点为 provided 模式：独立资料 6 份、受验 RTL 4 个文件
（`MissQueue.sv`、`MissEntry.sv`、`CMOUnit.sv`、`Arbiter16_MainPipeReq.sv`），输入 SHA-256 记录在
`MissQueue/inputs/provenance.json` 与 `ut_project/results/input_inventory.json`。

设计要求优先采用启动时提供、本轮未变化的
`docs/spec/design/functional-points-miss-queue.md`（MQ-FP-001..010）。
该文档同时声明其依据来自固定基线 RTL 与 Chisel 源码，设计 owner 尚未逐条签核，因此：
文档明确写出的行为按 `confirmed` 登记，但不等于已获设计签核；文档未写、只能由端口或 RTL
观察到的行为按 `inferred` 登记并保留待确认动作。历史运行报告仅作旧基线参考，不作为本轮 PASS。

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| 分配与 Acquire | 功能点 MQ-FP-001/009；本层接受 queryMQ 请求、分配 MSHR id、发 Acquire | MQ-ALLOC, MQ-CHANNEL | 上游仲裁与真实端口到达时序由 MainPipe/LoadPipe 承接 |
| 合并 | 功能点 MQ-FP-002；本层判定合并窗口、alias 与多口记账 | MQ-MERGE, MQ-STORE-MERGE | store 合并数据丢失缺陷 `MQ-STORE-MERGE-DATA-PENDING` 必须保留真实失败 |
| store/AMO | 功能点 MQ-FP-003；本层保存并透传请求字段、合并 store 字节 | MQ-STORE, MQ-AMO | AMO 运算与最终写回由 MainPipe 承接 |
| refill/安装/Finish | 功能点 MQ-FP-004/005；本层接收两拍 GrantData、生成 refill_info 与安装请求、回 Finish | MQ-REFILL, MQ-REFILL-ERR, MQ-FINISH | L2 响应合法性由外部 TileLink 合同承接 |
| 释放与状态 | 功能点 MQ-FP-006/010；本层释放 entry、复用槽位、输出状态标志 | MQ-RELEASE, MQ-FULL, MQ-STORE-FLAG | `io_full` 的上层重放合同待确认 |
| 阻塞 | 功能点 MQ-FP-007；本层输出 probe/replace/store-block 阻塞与 wbq 反压判定 | MQ-BLOCK, MQ-WBQ, MQ-STORE-BLOCK | 上层如何使用阻塞结果不在本 DUT 证明范围 |
| CMO | 功能点 MQ-FP-008；本层 CMOUnit 映射 A 通道请求并回传响应 | MQ-CMO | CMO 的缓存级语义由上层/DCache 承接 |

未纳入本轮单 DUT 范围（承接方说明）：speculative miss 预留（`io_spec_query_*` /
`io_spec_fabric_*`）、L2 hint（`io_l2_hint_*`）、WFI（`io_wfi_*`）、prefetch 统计
（`io_prefetch_stat_*`）、store→load 转发（`io_forward_*` / `io_forwardStData*`）、
`io_btot_ways_for_set` / `io_occupy_fail_*` / `io_l1Miss` / `io_perf_*` 的消费者语义，
以及与 MainPipe/LoadPipe 的真实跨模块时序。这些行为由 DCache 顶层或其他 DUT 承接，本轮不产生
通过结论。

## 时钟、复位与接口约束

- 时钟为单路 `clock`，状态更新在上升沿（生成 RTL 中为 `always @(posedge clock)` 或
  `always @(posedge clock or posedge reset)`）。
- 复位为高有效异步复位（`reset` 的上升沿清除带复位寄存器）；部分流水寄存器不在复位分支内，
  需由合法请求序列初始化。环境复位后应先确认空闲输出，再发起功能事务。
- 关键接口方向与位宽（来自当前 `MissQueue.sv` 端口声明）：
  - `io_queryMQ_0_*`：输入 `source[3:0]`、`pf_source[2:0]`、`cmd[4:0]`、`addr[47:0]`、
    `vaddr[49:0]`、`vaddrAlias[1:0]`、`vaddrSet[7:0]`、`full_overwrite`、`word_idx[2:0]`、
    `amo_data[127:0]`、`amo_mask[15:0]`、`amo_cmp[127:0]`、`req_coh_state[1:0]`、`id[5:0]`、
    `isBtoT`、`occupy_way[3:0]`、`cancel`、`store_data[511:0]`、`store_mask[63:0]`；输出
    `io_queryMQ_0_ready`。
  - `io_queryMQ_1..3_*`：输入 `source[3:0]`、`cmd[4:0]`、`addr[47:0]`、`vaddr[49:0]`、
    `vaddrAlias[1:0]`、`vaddrSet[7:0]`、`req_coh_state[1:0]`、`id[5:0]`、`isBtoT`、
    `occupy_way[3:0]`、`cancel`、`isSpecMiss` 与各自 `ready` 输出；**不包含** `store_data`、
    `store_mask`、`full_overwrite`、`word_idx`、AMO、`pf_source` 字段。端口 1..3 还对应
    `io_resp_1..3_handled/id[3:0]` 输出；端口 0 无独立 `io_resp_0`。
  - L2 A 通道：`io_mem_acquire_0/1` 输出 `valid`、`opcode[3:0]`、`param[2:0]`、`size[2:0]`、
    `source[5:0]`、`address[47:0]`、`user_alias[1:0]`、`user_vaddr[43:0]`、
    `user_reqSource[4:0]`、`user_needHint`，输入 `ready`。
  - L2 D/Finish：`io_mem_grant_0/1` 输入 `valid`、`opcode[3:0]`、`param[1:0]`、`size[2:0]`、
    `source[5:0]`、`sink[9:0]`、`denied`、`data[255:0]`、`corrupt`，输出 `ready`；
    `io_mem_finish_0/1` 输出 `valid`、`sink[9:0]`，输入 `ready`。
  - MainPipe：`io_main_pipe_req_*` 输出 `valid`、`miss_id[3:0]`、`occupy_way[3:0]`、
    `miss_fail_cause_evict_btot`、`source[3:0]`、`cmd[4:0]`、`vaddr[49:0]`、`addr[47:0]`、
    `word_idx[2:0]`、`amo_data[127:0]`、`amo_mask[15:0]`、`amo_cmp[127:0]`、`pf_source[2:0]`、
    `access`、`id[5:0]`，输入 `ready`；`io_main_pipe_resp_*` 输入 `valid`、`miss_id[3:0]`、
    `ack_miss_queue`；`io_mainpipe_info_*` 输入 `s2_valid/s2_miss_id[3:0]/s2_replay_to_mq/
    s2_evict_BtoT_way/s2_next_evict_way[3:0]/s3_valid/s3_miss_id[3:0]/s3_refill_resp/
    s3_replay_to_mq`；`io_refill_info_*` 输出 `valid`、`store_data[511:0]`、
    `store_mask[63:0]`、`miss_param[1:0]`、`error_tl_denied`、`error_tl_corrupt`、
    `refill_latency[15:0]`。
  - 阻塞与状态：`io_probe_req_bits_addr/vaddr` 和 `io_replace_req_bits_addr/vaddr` 为输入，
    `io_probe_block/io_replace_block` 为输出；`io_store_block_req_valid/addr` 为输入，
    `io_store_block_block` 为输出；`io_wbq_block_miss_req_0..3` 为输入；`io_full`、
    `io_mshr_store_empty` 为输出。
  - CMO：输入 `io_cmo_req_valid/opcode[2:0]/address[63:0]` 与 `io_cmo_resp_ready`，输出
    `io_cmo_req_ready`、`io_cmo_resp_valid/denied/corrupt`。
- 合法输入域约束：当前导出端口中只有 `queryMQ_0` 携带 store 数据/掩码、整行覆盖、AMO 与
  `pf_source`/`word_idx` 字段，因此 store/AMO 功能激励仅从端口 0 构造；端口 1..3 按 LoadPipe
  合法字段构造 load/prefetch 类请求。该约束来自当前端口形状，生产者是否还存在其他合法组合
  尚未有独立合同确认，列入待确认项。
- 与提供合同的端口冲突（保留两侧证据，不按 RTL 改平）：提供文档 MQ-FP-001 要求
  `io_misstrack_alloc_<port>` 在分配后一拍输出 `paddr/vaddr/mshr_id`，但当前 `MissQueue.sv`
  端口声明中没有 `io_misstrack_alloc_*`，也没有旧环境使用的 `io_lqEmpty`。因此分配信息中的
  `mshr_id` 可由 A 通道 `source` 间接核对，`paddr/vaddr` 可在独立请求历史中重算，但
  `io_misstrack_alloc` 这一端口合同本身无合法观察路径，不能声明已验证。

## 观察精度与缺口

| id | 字段/行为 | 合同或内部语义 | 实际导出端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OP-MISSTRACK | 分配后一拍 paddr/vaddr/mshr_id | 提供文档 MQ-FP-001 要求 | 当前 RTL 无 `io_misstrack_alloc_*` | MissTrack | 缺口：合同要求的输出不可观察 | 取得含该端口的 RTL/合同，或由 owner 给出等价合法观察路径与确认 | 上层 MissTrack / 接口负责人 | 不能声明 misstrack_alloc 已核对 |
| OP-LQEMPTY | 旧环境 `io_lqEmpty` 输入 | 旧测试环境假设 | 当前 RTL 无该端口 | prefetch/replay 门控 | 出域/不适用：不属于公开合同 | 若新合同要求则补入 | prefetch 子系统 | 本轮不驱动该输入，不据此判断预取行为 |
| OP-REFILL-LATENCY | `io_refill_info_bits_refill_latency[15:0]` | 无独立数值定义 | 存在输出 | MainPipe/统计 | 待确认 | 取得延迟计数合同后定义期望与检查 | 接口负责人 | 不比较具体延迟值，仅记录观察 |
| OP-MISS-FAIL-CAUSE | `io_main_pipe_req_bits_miss_fail_cause_evict_btot` | 无独立合同 | 存在输出 | MainPipe | 待确认 | 取得 BtoT 失败原因合同后补要求 | MainPipe | 不设独立判据 |
| OP-REPLAY-FEEDBACK | `s2_replay_to_mq`、`s3_replay_to_mq`、`s2_evict_BtoT_way`、`s2_next_evict_way` | 仅端口/RTL 可见 | 存在输入 | MissQueue 内部重发/选路 | 待确认（候选行为） | 取得 MainPipe 反馈合同后补要求与检查 | MainPipe | 旧环境行为不直接沿用 |
| OP-PF-ACCESS-ID | `io_main_pipe_req` 的 `pf_source[2:0]`、`access`、`id[5:0]` | 提供文档 MQ-FP-004 未逐项定义 | 存在输出 | MainPipe | 待确认/部分观察 | 逐字段取得合同或按独立请求记录核对已明确的字段 | MainPipe / 接口负责人 | 未定义字段不冒充已验证 |
| OP-STORE-PORT | 端口 0 才有 store/AMO 字段 | 当前端口形状 | queryMQ_0 专用字段 | MainPipe 发起 store/AMO | 合法域约束待确认 | 确认 LoadPipe 是否可能发 store 或其他带 store 字段的口 | MainPipe/LoadPipe 接口负责人 | 非 0 口的 store/AMO 激励不作为合法生产激励 |

## 结构化设计要求

```yaml
kind: design
dut: MissQueue
behavior_groups:
  - id: FG-ALLOC
    behavior: 复位后空闲时在 queryMQ ready 沿接受 miss，分配最低空闲 MSHR id，向按地址选择的 L2 通道发 Acquire，并输出 misstrack 分配信息
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-001
    responsibility: 本层 MissQueue 的 4 个 queryMQ 口分配、A 通道发起与 misstrack_alloc 输出；上游仲裁和 MainPipe/LoadPipe 到达时序不在本层责任内
    requirements: [MQ-ALLOC, MQ-CHANNEL]
  - id: FG-MERGE
    behavior: 同一 64B 块且 alias 一致的新 miss 在首个 refill beat 前合并到已有 entry，返回 handled 与 id，不重复分配或发 Acquire；窗口关闭或 alias 不一致时拒绝；多口并行合并记账；被受理的第二笔 store 字节必须进入 refill 行
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-002
    responsibility: 本层 MissQueue 的合并窗口判定、多口记账与 store 合并数据汇总；已知缺陷 MQ-STORE-MERGE-DATA-PENDING 保留真实失败
    requirements: [MQ-MERGE, MQ-STORE-MERGE]
  - id: FG-STORE-ATOMIC
    behavior: 部分 store 与整行 store 选择 AcquireBlock/AcquirePerm 权限；store 数据掩码保存并在 refill 时按字节合并；AMO 与 BtoT 请求字段和 occupy_way 透传到 MainPipe 请求
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-003
    responsibility: 本层 MissQueue 的权限选择、字段保存与透传；AMO 运算执行和最终写回由 MainPipe 承接
    requirements: [MQ-STORE, MQ-AMO]
  - id: FG-REFILL
    behavior: 两个 32B GrantData beat 拼成 64B 行，第二拍后向 MainPipe 发起安装并在 s2 匹配时返回 refill_info；denied/corrupt 累积上报；grant 后按 sink 回 Finish
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-004; docs/spec/design/functional-points-miss-queue.md#MQ-FP-005
    responsibility: 本层 MissQueue 的 refill 拼装、安装请求、错误上报与 Finish 输出；L2 响应合法性由外部 TileLink 合同承接
    requirements: [MQ-REFILL, MQ-REFILL-ERR, MQ-FINISH]
  - id: FG-RELEASE
    behavior: Finish、main_pipe_resp ack 与 s3_refill_resp 完成后释放 entry 并允许槽位复用；io_full 指示 16 项是否全占；mshr_store_empty 反映 store miss 占用状态
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-006; docs/spec/design/functional-points-miss-queue.md#MQ-FP-010
    responsibility: 本层 MissQueue 的释放条件、槽位复用与状态标志；io_full 的上层重放/重试消费者合同待确认
    requirements: [MQ-RELEASE, MQ-FULL, MQ-STORE-FLAG]
  - id: FG-BLOCK
    behavior: 已完成最后 beat 的 in-flight entry 对同块同 alias 的 probe/replace 输出阻塞并对外部 store 请求输出 store_block；wbq_block 反压阻止对应 queryMQ 接受新请求
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-007
    responsibility: 本层 MissQueue 输出 block 与接受门控；上层如何响应阻塞不由本 DUT 单独证明
    requirements: [MQ-BLOCK, MQ-WBQ, MQ-STORE-BLOCK]
  - id: FG-CMO
    behavior: cbo.clean/flush/inval 映射到 A 通道 opcode 12/13/14 并按块地址选择 L2 通道，D 通道 CBOAck 的 denied/corrupt 回传并允许继续接受 CMO
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-008
    responsibility: 本层 MissQueue/CMOUnit 的 CMO 请求映射与响应回传；缓存级 CMO 语义由上层承接
    requirements: [MQ-CMO]
requirements:
  - id: MQ-ALLOC
    statement: queryMQ 在 ready=1 时接受合法 miss；分配最低空闲 MSHR id；A 通道 Acquire 的 opcode 为 AcquireBlock(6)（整行 store 改用 AcquirePerm(7)，见 MQ-STORE）、address 为 64B 块地址、size=6、source 为该 id、user.alias=get_alias(vaddr)、user.vaddr=vaddr[49:6]；按提供合同 misstrack_alloc 应在分配后一拍输出 paddr/vaddr/mshr_id，但当前 RTL 导出端口缺少该接口，保留为观察缺口
    precondition: 复位释放；有空闲 MSHR；对应 wbq_block 未反压；请求字段满足合法域（store/AMO/整行覆盖字段只存在于 queryMQ_0，端口 1..3 仅按 load/prefetch 合法字段构造）
    observation: queryMQ ready 握手；两条 A 通道 Acquire 的 valid/ready 与 payload；非 0 口的 io_resp_<port>；io_misstrack_alloc_<port> 当前不存在（见 OP-MISSTRACK）
    timing: ready 为高的接受沿记录请求；Acquire 在同拍或下一拍发出；若 misstrack_alloc 端口存在则在分配后一拍给出
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-001
    basis: confirmed
  - id: MQ-CHANNEL
    statement: 块地址 bit6 为 0/1 时 Acquire 分别发往 L2 通道 0/1，地址保持块对齐，source 仍为该 entry 的 MSHR id
    precondition: 合法 miss 被接受且对应通道 ready
    observation: io_mem_acquire_0 与 io_mem_acquire_1 的 valid、address、source
    timing: Acquire 发起时刻
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-009
    basis: confirmed
  - id: MQ-MERGE
    statement: 同一 64B 块且 vaddrAlias 一致的新 miss 在首个 refill beat 前合并到已有 entry，返回 handled=1 和该 entry 的 id，不分配新 entry 也不重发 Acquire；首个 beat 后或 alias 不一致时 ready=0 拒绝；同拍多口请求同块时各口独立判定并返回指向同一 entry 的 handled/id，且不分配新 entry、不重发 Acquire
    precondition: 已有对应块的未完成 entry；请求字段合法；同拍多口请求互不冲突
    observation: 各 queryMQ 口的 ready；io_resp_<port>.handled/id；A 通道新增 Acquire；misstrack_alloc 新增 valid
    timing: 合并请求被接受或拒绝的周期，以及其后有限观察窗口
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-002
    basis: confirmed
  - id: MQ-STORE-MERGE
    statement: 被受理合并的第二笔部分 store 的 store_data/store_mask 必须合入 refill_and_store_data，最终安装行与被合并字节的独立账本逐字节一致
    precondition: 同一未驻留 64B 块先后两笔部分 store（携带 store 字段的请求从 queryMQ_0 构造），第二笔在首 beat 前被合并受理且无第二次 Acquire
    observation: 第二笔 queryMQ ready、resp.handled/id；refill_info.store_data/store_mask；main_pipe_req 安装字段
    timing: 第二笔合并受理后到 refill 完成、s2 匹配期间
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-002
    basis: confirmed
  - id: MQ-STORE
    statement: 部分 store miss 发 AcquireBlock(NtoB)；整行 store 或 full_overwrite 发 AcquirePerm(NtoT)；store_data/store_mask 保存在 entry 中，refill 时与 L2 数据按字节合并，全 1 mask 时整行取 store 数据
    precondition: store miss 请求字段合法且被接受（当前导出接口仅 queryMQ_0 携带 store_data/store_mask/full_overwrite）
    observation: A 通道 opcode/param；refill_info.store_data/store_mask；main_pipe_req 的 cmd/source/store 字段
    timing: Acquire 发起时与 refill 拼装完成时
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-003
    basis: confirmed
  - id: MQ-AMO
    statement: AMO miss 透传 cmd、amo_data、amo_mask、amo_cmp、word_idx 到保存的请求；BtoT 请求透传 occupy_way 到 main_pipe_req 和 refill 选路字段
    precondition: AMO 或 isBtoT 请求被接受且到达安装阶段
    observation: io_main_pipe_req 的 cmd/source/occupy_way/word_idx/amo_data/amo_mask/amo_cmp 与相关保存字段
    timing: 安装请求有效时
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-003
    basis: confirmed
  - id: MQ-REFILL
    statement: 两笔 32B GrantData（opcode=5，size=6）按 beat 顺序拼成 512-bit 64B 行；第二拍后 io_main_pipe_req 以该 entry 的 miss_id 发起安装，并携带保存请求的 cmd、addr、vaddr、source、store_data、store_mask、occupy_way；MainPipe 在 s2 以相同 miss_id 报告 s2_valid 时 io_refill_info 返回该行 store_data、全 1 的 store_mask、对应 grant 权限的 miss_param 和错误位
    precondition: 已分配 entry 并在对应 L2 通道收到匹配 source 的两笔 GrantData；s2_valid 与 miss_id 匹配
    observation: D 通道 grant ready/字段；io_main_pipe_req valid/ready 与 payload；io_refill_info valid 与各字段
    timing: 第二拍后到 s2 匹配的有限窗口
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-004
    basis: confirmed
  - id: MQ-REFILL-ERR
    statement: GrantData 的 denied/corrupt 在 entry 中累积，并在 io_refill_info 的 error_tl_denied/error_tl_corrupt 上报
    precondition: 合法 entry 收到带 denied 或 corrupt 的 GrantData
    observation: io_refill_info 的 valid、error_tl_denied、error_tl_corrupt 与数据字段
    timing: s2 匹配的 refill_info 有效时
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-005
    basis: confirmed
  - id: MQ-FINISH
    statement: AcquireBlock/AcquirePerm 收到匹配 source 的 grant 后，以 grant 的 sink 在对应通道回发 Finish
    precondition: 已发出 Acquire 的 entry 收到匹配 source 的 Grant/GrantData
    observation: io_mem_finish_<ch> 的 valid、ready、sink 与 Grant sink 的关系
    timing: grant 接受后的有限窗口
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-005
    basis: confirmed
  - id: MQ-RELEASE
    statement: Finish 已回、main_pipe_resp 携带 ack_miss_queue 且 s3_refill_resp 命中同一 miss_id 后释放 entry；释放后的槽位可被后续 miss 按最低空闲顺序重新分配并正常发 Acquire
    precondition: entry 已完成 refill 安装并满足上述释放条件
    observation: main_pipe_resp 与 s3 输入后的新分配 id、A 通道 source 与 misstrack_alloc
    timing: 完成信号后的有限观察窗口
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-006
    basis: confirmed
  - id: MQ-FULL
    statement: 空闲 entry 存在时 io_full=0；16 项全部占用时 io_full=1，且新 miss 在 ready 上被拒绝
    precondition: 复位后按顺序分配 entry 直至占满，或存在空闲
    observation: io_full 与 queryMQ ready
    timing: 每次分配后与满状态下的新请求周期
    source: rtl/miss_queue/MissQueue.sv
    basis: inferred
    next_action: 向 MissQueue 接口负责人确认 io_full 的完整语义、迟滞与上层重放/重试合同
  - id: MQ-STORE-FLAG
    statement: io_mshr_store_empty 在没有 store miss entry 时为 1，存在 store miss 时变 0，该 store miss 释放后恢复 1
    precondition: 复位后，先无 store，再发起 store miss 并完成释放
    observation: io_mshr_store_empty 在分配、refill、完成释放前后各周期的取值
    timing: 对应状态变化后的周期
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-010
    basis: confirmed
  - id: MQ-BLOCK
    statement: entry 有效且已完成最后一个 refill beat 时，与 probe/replace 同块地址且 alias 一致则 io_probe_block/io_replace_block=1，不同块或 alias 不一致为 0；最后 beat 前不阻塞
    precondition: in-flight entry 处于未完成或已完成最后 beat 的状态
    observation: io_probe_block 与 io_replace_block 对相同块、其他块和不同 alias 的取值
    timing: refill 首拍前、最后 beat 后分别观察
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-007
    basis: confirmed
  - id: MQ-WBQ
    statement: io_wbq_block_miss_req_<port> 为 1 时对应 queryMQ 口不接受新 miss（ready=0）；解除反压后同一请求可正常分配并发 Acquire
    precondition: 请求有效且对应 wbq_block 输入置位或清除
    observation: queryMQ ready、A 通道 Acquire valid、misstrack_alloc valid
    timing: 反压期间与解除后有限窗口
    source: rtl/miss_queue/MissQueue.sv
    basis: inferred
    next_action: 向接口负责人确认 wbq_block_miss_req 的合法到达时机和逐口语义
  - id: MQ-STORE-BLOCK
    statement: io_store_block_req_valid 且存在同块 in-flight entry 时 io_store_block_block=1，无匹配块或 valid 为 0 时为 0
    precondition: 存在或不存在与 store_block 请求同块地址的 in-flight entry
    observation: io_store_block_block 对同块、异块和 valid=0 的取值
    timing: 请求有效且 entry 处于有效状态时
    source: rtl/miss_queue/MissQueue.sv
    basis: inferred
    next_action: 向 Sbuffer 或接口负责人确认 store_block 的消费者合同和观察义务
  - id: MQ-CMO
    statement: io_cmo_req 的 opcode 0/1/2 分别映射为 A 通道 opcode 12/13/14，size=6，source=nMissEntries+1=17，按块地址 bit6 选 L2 通道；D 通道 CBOAck 的 denied/corrupt 在 io_cmo_resp 回传，响应后可接受下一笔 CMO
    precondition: io_cmo_req valid、address 合法、选中通道 ready
    observation: A 通道 valid/opcode/size/source/address；io_cmo_resp valid/denied/corrupt 与 ready；后续 CMO 的 ready
    timing: CMO 接受、指令发出与 CBOAck 响应窗口
    source: docs/spec/design/functional-points-miss-queue.md#MQ-FP-008
    basis: confirmed
checkpoints:
  - id: CK-ALLOC
    requirement: MQ-ALLOC
    stimulus: 复位后在合法端口提交不同 cmd/source/vaddr 的 miss（load 覆盖 4 个 queryMQ 口与同拍多口；store/AMO 仅从携带相应字段的 queryMQ_0 构造）
    observation: 在接受沿取得 queryMQ ready，逐拍记录 A 通道 Acquire 的 opcode/size/address/source/user.alias/user.vaddr、非 0 口 resp 与后续分配顺序；misstrack_alloc 端口当前缺失按 OP-MISSTRACK 记为未覆盖观察
    comparison: 与独立请求历史按 MSHR id、opcode（AcquireBlock(6)，整行 store 见 CK-STORE 的 AcquirePerm(7)）、块地址、alias、vaddr、通道逐字段比较，并核对分配顺序与每笔仅有对应一次分配；完成义务为接受后在有限窗口内观察到对应 Acquire 或按合法反压拒绝，不得丢请求或重复分配；不把缺失的 misstrack_alloc 字段算作已验证
  - id: CK-CHANNEL
    requirement: MQ-CHANNEL
    stimulus: 提交块地址 bit6 为 0 和 1 的合法 miss
    observation: 两条 A 通道的 valid/address/source
    comparison: 与独立地址通道函数比较，并确认另一通道未发出未登记 Acquire
  - id: CK-MERGE
    requirement: MQ-MERGE
    stimulus: 已分配块在首 beat 前、首 beat 后、alias 不一致以及同拍多口场景提交后续请求
    observation: ready、resp.handled/id、A 通道与分配顺序（misstrack_alloc 端口缺失，按 OP-MISSTRACK 记录）
    comparison: 以独立 MSHR 状态表比较是否合并、id 归属与是否新增 Acquire/分配；完成义务为合并受理后有限窗口内无新增分配或 Acquire，拒绝请求在同一窗口内无任何副作用
  - id: CK-STORE-MERGE
    requirement: MQ-STORE-MERGE
    stimulus: 同一未驻留块先写 byte0 再在首 beat 前合并写 byte1 的两笔部分 store
    observation: 第二笔合并受理的 ready/handled/id、main_pipe_req 安装字段与 refill_info.store_data/store_mask
    comparison: 与独立字节账本比较完整 64B refill 行及 main_pipe_req 安装字段；完成义务为第二笔受理后有限窗口内取得 refill_info 并逐字节比较，窗口内无 refill_info 也算失败；当前基线缺陷允许出现真实 FAIL，不用放宽期望掩盖
  - id: CK-STORE
    requirement: MQ-STORE
    stimulus: 提交部分写、整行覆盖与全 1 mask 的 store miss 并返回 L2 行
    observation: A 通道 opcode/param 与 refill_info.store_data/store_mask、main_pipe_req 字段
    comparison: 与独立 store 掩码合并模型逐字节比较，并核对 Acquire 权限
  - id: CK-AMO
    requirement: MQ-AMO
    stimulus: 提交带不同 amo_data/amo_mask/amo_cmp/word_idx 的 AMO miss 与带 occupy_way 的 BtoT 请求
    observation: 安装请求与保存字段中的对应 payload
    comparison: 与提交时的独立输入逐字段比较；未定义/未连线的字段单列缺口
  - id: CK-REFILL
    requirement: MQ-REFILL
    stimulus: 为已分配 entry 依次发送两笔不同 32B GrantData beat，再以匹配 miss_id 报告 s2_valid
    observation: 第二拍后的 main_pipe_req 的 miss_id/cmd/addr/vaddr/source/store_data/store_mask/occupy_way 与 s2 匹配时的 refill_info store_data/store_mask/miss_param/错误位
    comparison: 与独立两拍拼行模型比较完整 512-bit 数据和保存请求字段，确认安装请求只对应正确 miss_id，refill_info.store_mask 为全 1 且 miss_param 对应 grant 权限；完成义务为第二拍接受后有限窗口内出现安装请求，s2 匹配时出现 refill_info，超时未出现计失败
  - id: CK-REFILL-ERR
    requirement: MQ-REFILL-ERR
    stimulus: 分别发送单拍 denied、单拍 corrupt，以及跨两拍累积（如首拍 denied、次拍 corrupt）并返回完整行
    observation: refill_info 的 error_tl_denied/error_tl_corrupt 与数据
    comparison: 与独立错误注入账本逐拍累积后逐位比较，确认任一拍置位均保留到 refill_info 上报
  - id: CK-FINISH
    requirement: MQ-FINISH
    stimulus: 为已发 Acquire 的 entry 返回带非零 sink 的 grant
    observation: 对应通道 Finish 的 valid/sink
    comparison: 与 grant sink 独立期望比较并核对通道归属；完成义务为 grant 接受后有限窗口内回发一次匹配 sink 的 Finish，不得丢失或错发到另一通道
  - id: CK-RELEASE
    requirement: MQ-RELEASE
    stimulus: 完成 refill 后按 Finish、ack_miss_queue、s3_refill_resp 条件释放 entry，再提交新 miss 复用槽位
    observation: 后续分配 id、A 通道 source 与完整释放条件组合（misstrack_alloc 端口缺失，按 OP-MISSTRACK 记录）
    comparison: 以独立占用表核对释放前不释放、释放后最低空闲 id 复用，并覆盖 0 到 15 中多个槽位；完成义务为条件未满足时新 miss 不得复用该槽，条件满足后有限窗口内必须复用
  - id: CK-FULL
    requirement: MQ-FULL
    stimulus: 顺序占满 16 个 entry 并提交第 17 笔请求
    observation: 每步 io_full 与满状态下 queryMQ ready
    comparison: 与独立计数比较 full 置位时机并核对拒绝请求无 Acquire/分配副作用
  - id: CK-STORE-FLAG
    requirement: MQ-STORE-FLAG
    stimulus: 无 store 状态、发起 store miss、refill 后与完成释放后观察标志
    observation: io_mshr_store_empty 各阶段取值
    comparison: 与独立 store 占用计数比较
  - id: CK-BLOCK
    requirement: MQ-BLOCK
    stimulus: 在 refill 首拍前和最后 beat 后，用同块同 alias、异块、异 alias 请求查询 probe/replace
    observation: io_probe_block 与 io_replace_block
    comparison: 与独立 in-flight 块表比较阻塞条件与时机，未完成时不得误阻塞
  - id: CK-WBQ
    requirement: MQ-WBQ
    stimulus: 对指定端口置位 wbq_block 并提交请求，随后清除反压重试
    observation: 对应 queryMQ ready、Acquire valid 与 misstrack_alloc
    comparison: 与反压状态比较接受/拒绝行为，并确认无未登记分配或 Acquire
  - id: CK-STORE-BLOCK
    requirement: MQ-STORE-BLOCK
    stimulus: 在存在同块 in-flight entry 时对同块、异块地址查询 store_block，并覆盖 valid=0
    observation: io_store_block_block
    comparison: 与独立在途块集合比较，无匹配或无效请求时不得误报
  - id: CK-CMO
    requirement: MQ-CMO
    stimulus: 覆盖三种 opcode、两条通道与 ok/denied/corrupt 的 CBOAck 响应，并在响应后提交下一笔 CMO
    observation: A 通道 opcode/size/source/address 与 io_cmo_resp 字段及连续接受
    comparison: 与独立 CMO 映射表及注入响应比较；完成义务为 CBOAck 注入后有限窗口内出现带对应 denied/corrupt 的 io_cmo_resp，且响应后可接受下一笔 CMO
```

## 主要风险与观察边界

- 新基线接口与历史 miss_queue 环境存在别名/位宽和新增端口差异（例如 `queryMQ` 各口字段
  不对称、`io_full`、`io_store_block_*`、`io_wbq_block_miss_req_*`）。环境实现前必须逐项核对
  实际导出端口，不能用旧环境直接假定兼容。
- `MQ-STORE-MERGE-DATA-PENDING` 在提供资料中登记为未修复缺陷，旧基线严格 xfail 不是通过；
  本轮必须对当前 RTL 独立复现并保留真实失败或给出未复现证据。
- 设计依据来自旧合同文档与生成 RTL，缺少设计 owner 逐条签核；因此确认只表示来源可查，
  不表示设计已签核。仅由 RTL 观察到的 `io_full`、`io_wbq_block_miss_req_*`、
  `io_store_block_block` 等行为保持 `inferred`。
- `io_refill_info_bits_refill_latency` 的输出数值没有独立合同，当前不设通过判据并列为残余。
- 单 DUT 测试只驱动公开端口；MainPipe/LoadPipe 的真实跨模块时序与缓存级后果不由本 DUT 结论外推。

## 覆盖目标与退出条件

功能覆盖要求 7 个正式组（`miss_queue.alloc/merge/refill/release/block/cmo/store_flag`）按合同
目标和默认 100% 执行，每个覆盖点必须绑定真实采样沿与已执行的比较，不能用场景标签或仅激励
命中替代。原生覆盖沿用任务配置的默认阈值（行 99%、分支 99%、翻转 90%，行覆盖必需采集）；
未命中点须用 `CoverageInfo` 逐项区分缺用例、缺观察、不可达或有依据不适用/可选，禁止删除
bin、降低 goal、缩小交叉或扩大豁免。已确认缺陷相关行为可保留真实 FAIL 与对应功能覆盖缺口。

本轮区分两种交付：

1. **硬件通过**：所有 `active` 场景在真实 DUT 上执行并核对，`confirmed` 要求有逐项比较证据，
   功能覆盖达标，原生覆盖达到阈值或每个未命中点有独立依据处置，未登记真实 FAIL/ERROR，
   且构建、种子、回执与源码身份一致。
2. **如实披露的报告交付**：流程阶段完成且所有运行与残余证据可核验，但存在真实 FAIL
   （如已确认 store 合并缺陷）、`inferred/open` 条目、未验证范围或未达标覆盖时，只能声明报告
   交付，不得声明硬件通过。

## 待确认项

| 项 | 当前依据 | 影响 | 下一动作 |
|---|---|---|---|
| `io_full` 的语义与上层重放合同 | 仅 RTL 与旧测试观察 | 满状态拒绝判据可能不完整 | 向接口负责人确认后更新 MQ-FULL 与 CK-FULL |
| `io_wbq_block_miss_req_*` 合法到达时机与逐口语义 | 仅 RTL 与旧测试观察 | 背压场景的前提和时序待定 | 向接口负责人确认后更新 MQ-WBQ |
| `io_store_block_block` 消费者合同 | 仅 RTL 观察 | 可能遗漏上层需要的行为 | 向 Sbuffer/接口负责人确认后更新 MQ-STORE-BLOCK |
| `io_refill_info_bits_refill_latency` 数值定义 | 端口存在但无合同定义 | 无法独立设定通过判据 | 取得延迟计数合同后再补要求与检查点 |
| `io_misstrack_alloc_*` 端口在新 RTL 中缺失 | 提供文档 MQ-FP-001 要求，但当前 `MissQueue.sv` 无此导出端口 | 分配后的 paddr/vaddr/mshr_id 输出无法直接观察 | 向接口负责人确认端口迁移或替代观察路径 |
| 端口 1..3 是否可能携带 store/AMO 请求 | 当前 `queryMQ_1..3` 端口未导出 store/AMO/整行覆盖字段 | 非 0 口 store 激励合法性未知 | 向 MainPipe/LoadPipe 接口负责人确认生产者合法域 |
| 设计 owner 逐条签核 | 提供文档自述待确认 | confirmed 仅代表来源可查 | 取得签核后复核受影响要求 |

## 可观察性与剩余范围

MSHR 分配、合并、refill、安装、Finish、释放、阻塞、CMO 与状态标志均可从实际公开端口完整
观察，使用 64B 行独立字节模型核对数据。仅由 RTL 推断的行为不冒充 oracle；无独立依据的端口
数值与跨模块后果保持未验证或承接给上层。任何旧基线 PASS 与覆盖率数字都不作为本轮证据。
