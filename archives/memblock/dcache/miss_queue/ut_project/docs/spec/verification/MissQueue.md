
# MissQueue 验证规格

> 阶段：4-functional_specification_refine（边界与等价类细化）。本文件只维护场景、类别 × 结果域矩阵、独立 oracle 计划、完成义务与残余；不填写未执行的 pass/fail，不声明任何验证结论。document_mode=derive 且 documents={}，所有依据保持 inferred/open，未写 confirmed。

## 1. 范围、来源与责任边界

- DUT：MissQueue（ut_project 工程，testbench missqueue，full configured scope）。设计来源为 ut_project/docs/spec/design/MissQueue.md 的 15 个 behavior_groups、24 条 requirements 与 30 条 checkpoints；来源文档 MissQueue/design__functional-points-miss-queue.md 仅作本层参考，不构成独立 confirmed 依据。
- 本层直接驱动/观察公开顶层端口：4 个 queryMQ 口（port 0 为 MainPipe 角色，port 1..3 为 LoadPipe 角色）、两个 L2 通道的 Acquire/Grant/Finish、MainPipe 安装/refill_info/确认输入、CMO、probe/replace/store_block、容量与 store 状态；不读内部信号。单元测试代驱的上游只说明接口角色，不把上游整机时序或行为当成本层观察。
- 观察限制：顶层无 io_resp_0，io_resp(i).merged 未导出；io_queryMQ_*_ready 与 req_valid 相与（同拍组合）；entry 内部有效状态不可直接读取。相关要求只能走间接判据或保留 gap。
- 出域：speculative/prefetch、L2 hint、WFI、forward、BtoT occupy_fail 对 LoadPipe 反馈、与 MainPipe/LoadPipe 真实跨模块时序、Uncache/WPU/CSR 等，统由 G-OOS-BYPASS/DCache 顶层承接。

| 行为族 | 本层责任 | 场景承接 | 出域/未证明 |
|---|---|---|---|
| G-REQ-HANDSHAKE | 4 口合法接受边界与 ready 组合语义 | S-IF-READY-BASIC、S-IF-READY-PORT0-INDIRECT | OBS-RESP0/OBS-MERGED、cancel 与被阻塞合同 open |
| G-ALLOC | 空闲槽最低位分配、请求字段保存 | S-ALLOC-* | C-ALLOC-SLOT 依赖 MQ-RELEASE open |
| G-ACQUIRE | Acquire 字段/握手保持/不重复 | S-ACQ-* | port 0 归因间接 |
| G-MERGE | 块+alias+窗口合并与多口 leader/follower | S-MERGE-*、S-MULTI-* | port 0/merged 直接观察 gap；prefetch 出域 |
| G-STORE-AMO | 权限选择、字节合并、AMO/BtoT 透传 | S-STORE-*、S-AMO-*、S-BTOT-* | 第二笔 store 合并缺陷候选；occupy_fail 出域 |
| G-REFILL-INSTALL | 两拍拼装、安装、refill_info、replay | S-REFILL-* | w_l2hint 触发与 prefetch latency 出域/未证明 |
| G-REFILL-ERROR-FINISH | denied/corrupt 累积与 Finish | S-REFILL-ERR-*、S-FINISH-* | 错误优先级/重试由上层承接 |
| G-RELEASE-REUSE | 释放与槽位复用 | S-REUSE-*、S-RELEASE-* | MQ-RELEASE 文档/RTL 冲突 open |
| G-PROBE-REPLACE | probe/replace 阻塞输出 | S-PROBE-REPLACE-CONFLICT | 合同冲突 open |
| G-CMO | 单事务串行 CMO 与响应 | S-CMO-* | CBOAck 复用 grant 前提待确认 |
| G-STORE-FLAG | store 在途标志 | S-STORE-FLAG-* | pipe_reg 计入范围 inferred 待确认 |
| G-RESET-CANCEL | 复位/cancel 取消边界 | S-RESET-INFLIGHT、S-CANCEL-REQUEST | 合同 open |
| G-STORE-BLOCK | store_block 阻塞输出 | S-STORE-BLOCK-CONTRACT | 合同 open |
| G-CAPACITY-OCCUPY | io_full 与 BtoT occupy 状态 | S-FULL-16-CONTRACT、S-OCCUPY-OUT-OF-DOMAIN | MQ-FULL open；occupy 出域 |
| G-OOS-BYPASS | 旁路端口中性/空闲取值 | S-OOS-IDLE-MONITOR | producer 合同 open，仅监控 |

## 2. 行为等价类与结果域矩阵

适用结果域：正常完成/接受、合并/共享或拒绝对照、背压/多拍保持、错误响应、释放/复用/取消、观察盲区/未证明、出域旁路。矩阵按行为族逐格处置；planned 仅表示计划，不表示已执行或 PASS。

| 行为族 | 正常完成/接受 | 合并/共享或拒绝 | 背压/多拍保持 | 错误响应 | 释放/复用/取消 | 观察盲区/未证明 | 出域旁路 |
|---|---|---|---|---|---|---|---|
| G-REQ-HANDSHAKE | planned S-IF-READY-BASIC | na（合并/拒绝由 G-ALLOC/G-MERGE 判定） | planned S-IF-READY-BASIC 的 valid=0/1 同拍边界 | gap 取消语义 open（S-CANCEL-REQUEST） | gap WBQ 阻塞合同 open（S-WBQ-BLOCK-CONTRACT） | gap OBS-RESP0/OBS-MERGED | out-of-domain G-OOS-BYPASS |
| G-ALLOC | planned S-ALLOC-SINGLE/CONSEC/SAME-CYCLE | na（归 G-MERGE） | na（接受为同拍组合，无独立背压通道） | gap 取消不分配未确认 | gap S-ALLOC-LOWEST-AFTER-FREE 依赖 MQ-RELEASE | gap io_full 合同 open、port 0 间接 | na |
| G-ACQUIRE | planned S-ACQ-FIELDS-LOAD/STORE-AMO | na | planned S-ACQ-BACKPRESSURE | na（错误归 G-REFILL-ERROR-FINISH） | planned S-ACQ-NO-DUP（槽位复用归 G-RELEASE-REUSE） | gap port 0 source 归因间接 | na |
| G-MERGE | planned S-MERGE-LOAD-HIT/STORE-HIT | planned S-MERGE-ALIAS-MISS/BLOCK-MISS/AMO-NOMERGE/WINDOW-CLOSED | planned S-MULTI-LEADER-FOLLOWER（同拍竞争） | na | gap 旧合并残留与释放联动未证明 | gap S-MERGE-PORT0-INDIRECT | out-of-domain S-MULTI-PREFETCH-LEADER |
| G-STORE-AMO | planned S-STORE-PERM-*/S-STORE-DATA-*/S-AMO-FIELDS/S-BTOT-WAY | planned S-STORE-DATA-SECOND-MERGE | planned 共享 S-REFILL-BACKPRESSURE | na（错误归 G-REFILL-ERROR-FINISH） | na | gap BtoT 更新表未确认 | out-of-domain occupy_fail 反馈 DCache |
| G-REFILL-INSTALL | planned S-REFILL-ASSEMBLY/S-REFILL-INFO-HIT | na | planned S-REFILL-BACKPRESSURE/INCOMPLETE-HOLD | na | planned S-REFILL-REPLAY | gap w_l2hint 触发与 prefetch latency | out-of-domain S-REFILL-L2HINT-TRIGGER/PREFETCH-LATENCY |
| G-REFILL-ERROR-FINISH | planned S-FINISH-SINK-SAME-CHANNEL/ONCE | na | planned S-FINISH-BACKPRESSURE | planned S-REFILL-ERR-DENIED/CORRUPT/OR-COMBO/NODATA-GRANT | gap 释放联动 MQ-RELEASE open | gap 错误优先级上层承接 | na |
| G-RELEASE-REUSE | planned S-REUSE-CONSENSUS-RELEASE/ALL-FREE-ID0 | na | na | na | gap S-RELEASE-SUBSET-COMBOS/AMO-VS-NONAMO | gap entry 内部状态不可直接观察 | na |
| G-PROBE-REPLACE | gap 合同 open（S-PROBE-REPLACE-CONFLICT） | gap 合同 open | na | na | gap 合同 open | gap 合同冲突与覆盖范围差异 | na |
| G-CMO | planned S-CMO-OPCODES/CHANNEL-PAIR | na | planned S-CMO-BACKPRESSURE | planned S-CMO-ACK-ERROR | na | gap CBOAck 复用 grant 合法前提待确认 | na |
| G-STORE-FLAG | planned S-STORE-FLAG-BASIC/MULTI-RELEASE | na | na | na | planned S-STORE-FLAG-MULTI-RELEASE | gap pipe_reg 计入范围 inferred（S-STORE-FLAG-PIPE-REG） | na |
| G-RESET-CANCEL | gap S-RESET-INFLIGHT | na | gap 复位生效沿 open | gap S-CANCEL-REQUEST | gap 在途取消范围 open | gap 内部状态不可见 | na |
| G-STORE-BLOCK | gap S-STORE-BLOCK-CONTRACT | gap 合同 open | na | na | na | gap 合同未定义 | na |
| G-CAPACITY-OCCUPY | gap MQ-FULL open（S-FULL-16-CONTRACT） | na | na | na | na | gap io_full 语义未定义 | out-of-domain S-OCCUPY-OUT-OF-DOMAIN |
| G-OOS-BYPASS | na（不定义本层功能期望） | na | na | na | na | gap producer 合同 open | out-of-domain S-OOS-IDLE-MONITOR |

未分类输入/字段/历史：prefetch 源（source≥3）与其 refill_latency 非零分支、w_l2hint 触发路径、speculative/forward/WFI/l2_hint 旁路、BtoT occupy_fail 反馈、与 MainPipe/LoadPipe 真实跨模块时序。以上均单列为 out-of-domain 或 gap，不放入“其他”兜底，不据此声明通过。

```yaml
kind: verification
dut: MissQueue
behavior_matrix:
- scenario: S-IF-READY-BASIC
  outcome: 四个请求口的合法接受与 req_valid=0 拒绝边界
  status: planned
- scenario: S-IF-READY-BASIC
  outcome: port 0 handled/id 与 io_resp(i).merged 直接观察
  status: gap
  reason: 顶层无 io_resp_0 且 merged 未导出（OBS-RESP0/OBS-MERGED）；需间接判据证明或补充导出/上层承接
- scenario: S-IF-READY-PORT0-INDIRECT
  outcome: port 0 经 Acquire source 与 MainPipe miss_id 间接对账
  status: planned
- scenario: S-RESET-INFLIGHT
  outcome: 复位对在途 entry/pipe_reg/CMO 的取消边界
  status: gap
  reason: MQ-RESET 为 open，缺独立复位生效沿与在途终态合同；需接口负责人提供后再定义期望
- scenario: S-CANCEL-REQUEST
  outcome: req_bits_cancel 拒绝与取消后果
  status: gap
  reason: MQ-RESET/MQ-IF-READY 的 cancel 合同 open；需负责人确认合法取消点与拒绝语义
- scenario: S-ALLOC-SINGLE
  outcome: 单笔合法 miss 分配最低空闲 id 并发出唯一 Acquire
  status: planned
- scenario: S-ALLOC-CONSEC-MULTI
  outcome: 连续多笔分配获得最低空闲 id 集合且无重复占用
  status: planned
- scenario: S-ALLOC-SAME-CYCLE
  outcome: 同拍多口不同块分配唯一 id 并各发一次 Acquire
  status: planned
- scenario: S-ALLOC-BITMAP-SWEEP
  outcome: 按顺序占满全部 16 个槽位时按最低空闲位分得 id 0..15 且无重复占用/重复 Acquire
  status: planned
- scenario: S-ALLOC-LOWEST-AFTER-FREE
  outcome: 释放中间槽位后新分配取得最低位空闲 id
  status: gap
  reason: 依赖 MQ-RELEASE 的 open 释放合同；确认释放触发条件后补定向比较
- scenario: S-ACQ-FIELDS-LOAD
  outcome: load miss 的 Acquire 字段与握手
  status: planned
- scenario: S-ACQ-FIELDS-STORE-AMO
  outcome: store/AMO miss 的 Acquire 字段与握手
  status: planned
- scenario: S-ACQ-BACKPRESSURE
  outcome: Acquire valid 在 ready=0 时保持并只握手一次
  status: planned
- scenario: S-ACQ-NO-DUP
  outcome: 同一 MSHR id 未释放前不重复 Acquire
  status: planned
- scenario: S-CHANNEL-PAIR
  outcome: addr[6]=0/1 成对请求的 Acquire 与 Finish 通道归属
  status: planned
- scenario: S-MERGE-LOAD-HIT
  outcome: load 合并命中返回 owner id 且不新增 entry/Acquire
  status: planned
- scenario: S-MERGE-STORE-HIT
  outcome: store 合并命中返回 owner id 且不新增 entry/Acquire
  status: planned
- scenario: S-MERGE-ALIAS-MISS
  outcome: 同块不同 alias 不合并
  status: planned
- scenario: S-MERGE-BLOCK-MISS
  outcome: 不同块地址不合并
  status: planned
- scenario: S-MERGE-AMO-NOMERGE
  outcome: AMO 候选不合并入普通 owner
  status: planned
- scenario: S-MERGE-WINDOW-CLOSED
  outcome: 首个 grant beat 后 load 合并窗口关闭
  status: planned
- scenario: S-MERGE-PORT0-INDIRECT
  outcome: port 0 合并经间接计数对账
  status: gap
  reason: 仅能以 Acquire/miss_id 间接判断，无法直接核对 handled/merged；需证明间接判据区分力或上层承接
- scenario: S-MULTI-LEADER-FOLLOWER
  outcome: 同拍多口同块产生唯一 owner 与一次 Acquire
  status: planned
- scenario: S-MULTI-INCOMPATIBLE-NOMERGE
  outcome: 不兼容同拍组不共享 owner 且无错误 follower ready
  status: planned
- scenario: S-MULTI-PORT0-ACCT
  outcome: 包含 port 0 的同拍合并记账仅间接核对
  status: gap
  reason: port 1..3 可直接读 handled/id，port 0 无 io_resp_0；需上层/补充导出或证明间接判据
- scenario: S-MULTI-PREFETCH-LEADER
  outcome: prefetch 源同拍/领先合并规则判定
  status: out-of-domain
  reason: prefetch 源（source≥3）及其 producer 合同本轮出域，由 DCache 顶层/后续配置承接
- scenario: S-STORE-PERM-FULL
  outcome: 整行 store 选择 AcquirePerm(NtoT)
  status: planned
- scenario: S-STORE-PERM-PARTIAL
  outcome: 部分写 store 选择 AcquireBlock 且保存数据掩码
  status: planned
- scenario: S-STORE-PERM-COH-PAIR
  outcome: req_coh_state 成对改变权限 param 而 opcode/地址不变
  status: planned
- scenario: S-STORE-DATA-SINGLE
  outcome: 单笔部分写 store 两拍与 L2 数据按字节合并
  status: planned
- scenario: S-STORE-DATA-FULL-MASK
  outcome: store_mask 全 1 时整行取 store 数据
  status: planned
- scenario: S-STORE-DATA-SECOND-MERGE
  outcome: 第二笔 store 合并字节进入 refill_info
  status: planned
- scenario: S-STORE-DATA-CROSS-BEAT
  outcome: 跨两拍掩码字节分别正确合并且行拼接顺序正确
  status: planned
- scenario: S-AMO-FIELDS
  outcome: AMO 字段透传到 MainPipe 安装请求
  status: planned
- scenario: S-BTOT-WAY
  outcome: BtoT occupy_way 透传与 s2 evict/replay 更新
  status: planned
- scenario: S-BTOT-WAY
  outcome: io_occupy_fail 对 LoadPipe 的反馈判定
  status: out-of-domain
  reason: BtoT occupy_fail 反馈由 DCache 顶层承接，本层只记录输出不作通过依据
- scenario: S-REFILL-ASSEMBLY
  outcome: 两拍 32B 拼成 64B 行并在末拍后请求安装
  status: planned
- scenario: S-REFILL-BACKPRESSURE
  outcome: grant/main_pipe_req 背压下不丢拍、不提前或重复安装
  status: planned
- scenario: S-REFILL-INCOMPLETE-HOLD
  outcome: 仅首拍后不提前安装或伪报 refill_info
  status: planned
- scenario: S-REFILL-REPLAY
  outcome: s2/s3 replay 每次重发一次安装且字段一致
  status: planned
- scenario: S-REFILL-L2HINT-TRIGGER
  outcome: w_l2hint 触发安装路径
  status: out-of-domain
  reason: io_l2_hint 属本轮出域旁路，无独立 producer 合同与观察依据
- scenario: S-REFILL-INFO-HIT
  outcome: s2 命中末拍 entry 时 refill_info 字段逐项正确
  status: planned
- scenario: S-REFILL-INFO-NEGATIVE
  outcome: s2 未命中/非末拍/entry 无效时 refill_info_valid=0
  status: planned
- scenario: S-REFILL-INFO-PREFETCH-LATENCY
  outcome: prefetch 源非零 refill_latency 分支
  status: out-of-domain
  reason: prefetch 源出域且非零 latency 分支无独立合同，保留未证明
- scenario: S-REFILL-ERR-DENIED
  outcome: denied 单拍累积并上报 refill_info
  status: planned
- scenario: S-REFILL-ERR-CORRUPT
  outcome: corrupt 单拍累积并上报 refill_info
  status: planned
- scenario: S-REFILL-ERR-OR-COMBO
  outcome: 两拍 denied/corrupt 按逻辑或累积
  status: planned
- scenario: S-REFILL-ERR-NODATA-GRANT
  outcome: 未带数据 Grant 不写数据并按协议置末拍
  status: planned
- scenario: S-FINISH-SINK-SAME-CHANNEL
  outcome: Finish sink 与 grant 一致、通道与 Acquire 一致
  status: planned
- scenario: S-FINISH-BACKPRESSURE
  outcome: Finish valid 背压保持且只握手一次
  status: planned
- scenario: S-FINISH-ONCE
  outcome: 同一 entry 不重复发送 Finish
  status: planned
- scenario: S-RELEASE-SUBSET-COMBOS
  outcome: Finish/ack_miss_queue/s3_refill_resp 各类子集组合释放边界
  status: gap
  reason: MQ-RELEASE 为 open，文档称三者齐全与 RTL 按类型清标志存在冲突；需负责人澄清
- scenario: S-RELEASE-AMO-VS-NONAMO
  outcome: AMO 与非 AMO 释放条件差异
  status: gap
  reason: MQ-RELEASE open，AMO 是否豁免 ack_miss_queue 等规则未确认
- scenario: S-REUSE-CONSENSUS-RELEASE
  outcome: 完成三方共识确认序列后槽位立即复用且无旧残留
  status: planned
- scenario: S-REUSE-ALL-FREE-ID0
  outcome: 全部释放清空后首笔新分配 id 回到 0
  status: planned
- scenario: S-PROBE-REPLACE-CONFLICT
  outcome: probe/replace 阻塞条件与覆盖范围
  status: gap
  reason: MQ-PROBE-REPLACE open，文档“最后一拍后”与 RTL w_grantfirst/地址匹配且覆盖不同冲突；需负责人澄清
- scenario: S-STORE-BLOCK-CONTRACT
  outcome: store_block 块占用阻塞行为
  status: gap
  reason: MQ-STORE-BLOCK open，接口语义未定义；需负责人提供合同
- scenario: S-CMO-OPCODES
  outcome: opcode 0/1/2 映射 A 通道 12/13/14 与完整串行流程
  status: planned
- scenario: S-CMO-CHANNEL-PAIR
  outcome: CMO 按 address[6] 选择 L2 通道
  status: planned
- scenario: S-CMO-ACK-ERROR
  outcome: CBOAck denied/corrupt 透传到 io_cmo_resp
  status: planned
- scenario: S-CMO-BACKPRESSURE
  outcome: CMO A/响应背压下单事务串行与 ready=0 边界
  status: planned
- scenario: S-STORE-FLAG-BASIC
  outcome: load 不改变标志，store 接受置 0，释放恢复 1
  status: planned
- scenario: S-STORE-FLAG-PIPE-REG
  outcome: store 在 pipe_reg 尚未入表期间标志为 0 的边界
  status: gap
  reason: pipe_reg 是否计入 io_mshr_store_empty 缺独立确认（仅 RTL/推断，MQ-STORE-FLAG inferred）
- scenario: S-STORE-FLAG-MULTI-RELEASE
  outcome: 两笔 store 在途仅全部释放后标志恢复 1
  status: planned
- scenario: S-FULL-16-CONTRACT
  outcome: 占满 16 entry 时 io_full 边界与释放后撤销
  status: gap
  reason: MQ-FULL open，io_full 语义仅 RTL 推断未确认；需负责人提供接口合同
- scenario: S-WBQ-BLOCK-CONTRACT
  outcome: io_wbq_block_miss_req=1 阻塞对应口接受
  status: gap
  reason: MQ-WBQ-BLOCK open，合法产生条件与事务语义未定义；确认前不作必验通过范围
- scenario: S-OCCUPY-OUT-OF-DOMAIN
  outcome: BtoT occupy 集合与 occupy_fail 输出
  status: out-of-domain
  reason: MQ-OCCUPY open 且 LoadPipe occupy_fail 归 DCache 顶层承接，本层只记录端口关系
- scenario: S-OOS-IDLE-MONITOR
  outcome: 旁路端口中性/空闲取值下仅监控，不作通过依据
  status: out-of-domain
  reason: MQ-OOS-IDLE open，producer 合同未确认；旁路输出仅监控并由 DCache 顶层/后续配置承接
scenarios:
- id: S-IF-READY-BASIC
  requirement: MQ-IF-READY
  stimulus: >-
    复位后空闲期，MainPipe 角色在 io_queryMQ_0 与 LoadPipe 角色在 io_queryMQ_1..3 驱动合法 req_bits
    （addr 对齐块地址、vaddr/vaddrAlias 合法、source∈{0,1,2}、req_bits_cancel=0、io_wbq_block_miss_req_<n>=0），
    逐口将 req_valid 由 0 切到 1 并在同一 clock 上升沿采样 ready；对每口构造 req_valid=0 对照与存在空闲槽位且块不冲突的请求。
  expected: >-
    io_queryMQ_<0..3>_ready 是同拍组合输出：仅当与 req_valid=1 同拍、cancel=0、未被 wbq 阻塞且分配/合并资格成立时为 1；
    req_valid=0 时 ready=0；接受事件只记在 req_valid&&ready 的 clock 上升沿。port 1..3 在接受沿采样 io_resp_<n>_handled=1
    且 id 指向对应 owner；port 0 的 io_resp_0 未导出，不伪造读取。
  oracle: >-
    独立接口规则（推断自 MQ-FP-001 与设计 4.1 节 OBS-READY-VALID；basis=inferred，待独立合同确认）
  completion: >-
    完成 4 口 valid=0/1 边界同拍采样；所有被接受请求进入后续 Acquire/response 逐身份对账，未被接受或 req_valid=0 不产生新 entry/Acquire；
    port 0 handled/id 与 merged 直接观察登记为 gap。
  status: active
- id: S-IF-READY-PORT0-INDIRECT
  requirement: MQ-IF-READY
  stimulus: >-
    MainPipe 角色仅在 io_queryMQ_0 送合法 miss（load/store/AMO source 可区分），在 req_valid&&ready 上升沿接受后，
    观察所选 L2 通道 io_mem_acquire_<ch> 的 source/address 与后续 io_main_pipe_req_bits_miss_id/source；其他口不驱动。
  expected: >-
    接受后恰有一次 Acquire，其 bits_source 与后续安装 miss_id 指向同一由最低空闲位图推算的 entry；
    若发生合并则不新增 Acquire 且 owner 身份不变；不得用测试 API 名称代替端口信号。
  oracle: >-
    独立空闲位图与请求历史（inferred；间接判据需证明区分力）
  completion: >-
    完成一次 port 0 分配/合并的间接身份对账；不宣称已直接验证 io_resp_0 或 merged。
  status: active
- id: S-RESET-INFLIGHT
  requirement: MQ-RESET
  stimulus: >-
    先通过合法 miss 建立至少一个在途 entry（已分配未完成 refill）、一个尚在 parallel_pipe_reg 的请求（接受后下一拍前）及一笔未完成 CMO
    （A 通道已发或等待 CBOAck）；在非采样边沿将 reset 拉高异步复位并保持若干周期后释放，记录复位沿及后续同步上升沿。
  expected: >-
    待负责人确认：复位生效沿、在途 entry/pipe_reg/CMO 的取消范围与各 ready/valid 输出终态；当前不用 RTL 初值或输出清空当 oracle，不预设 PASS/FAIL。
  oracle: >-
    尚无独立 oracle（MQ-RESET basis=open）
  completion: >-
    保存复位前后各输出快照与观察缺口；合同确认前不判 PASS/FAIL 并作为 open 残余。
  status: deferred
  reason: >-
    MQ-RESET 为 open，缺独立复位生效沿与在途终态合同；需接口负责人提供合同后定义期望与补例。
- id: S-CANCEL-REQUEST
  requirement: MQ-RESET
  stimulus: >-
    在空闲与存在同块 owner 两种前态下，向 queryMQ 口送合法 req_bits 且 req_bits_cancel=1（req_valid=1），
    再以 cancel=0 同字段成对对照；记录同拍 ready 与后续 entry/Acquire 行为。
  expected: >-
    待负责人确认 cancel 的合法取消点、是否拒绝及与已接受事务的关系；不预设结果或副作用结论。
  oracle: >-
    尚无独立 oracle（MQ-RESET/MQ-IF-READY open）
  completion: >-
    保留成对观察与缺口；合同确认后定义 expected 并补定向比较。
  status: deferred
  reason: >-
    cancel 语义在 MQ-RESET/MQ-IF-READY 为 open；需接口负责人确认合法取消点与拒绝语义。
- id: S-ALLOC-SINGLE
  requirement: MQ-ALLOC
  stimulus: >-
    复位后空闲，MainPipe 角色在 io_queryMQ_0（及对照：LoadPipe 角色在 io_queryMQ_1）送一个合法 load miss，
    req_valid=1 且 ready=1 的 clock 上升沿被接受；地址 addr 对齐块地址且 addr[6] 取可区分值。
  expected: >-
    接受后该 leader 占用一个 entry，MSHR id=0（当前空闲位图最低位）；对应 L2 通道出现一次 Acquire 握手，
    bits_source=0、address=请求块地址、size=6；无第二次 Acquire，且请求字段被保存供后续安装/refill 使用。
  oracle: >-
    独立空闲位图模型与请求历史（推断自 MQ-FP-001；basis=inferred）
  completion: >-
    核对唯一 entry 占用、Acquire source/address 与模型一致；事务按后续流程结清或在有限窗口内无额外输出。
  status: active
- id: S-ALLOC-CONSEC-MULTI
  requirement: MQ-ALLOC
  stimulus: >-
    复位后在连续时钟周期从 port 1..3（并含 port 0 对照）依次提交 4 笔块地址互不相同的合法 miss，
    每笔保持 req_valid=1 至被接受；观察每笔接受沿与后续 Acquire。
  expected: >-
    4 个 leader 获得最低空闲 id 集合 {0,1,2,3}（端口到 id 顺序按独立位图与接受顺序核对；若顺序合同未确认只核对集合与无重复）；
    每个 id 恰好一次 Acquire 且 address 与输入请求逐笔对应，不重复占用同一槽位。
  oracle: >-
    独立空闲位图/队列模型（inferred）
  completion: >-
    4 笔请求均逐身份结清，占用计数与位图一致，无重复 Acquire 或 id 冲突。
  status: active
- id: S-ALLOC-SAME-CYCLE
  requirement: MQ-ALLOC
  stimulus: >-
    复位后同一 clock 上升沿在 port 0..3 同时送 4 个块地址互不相同的合法 miss（req_valid 同拍=1），
    并保持到接受；再以 2 口同拍子集重复作为边界对照。
  expected: >-
    同拍被接受的 leader 各占互不相同 entry，id 取自当时最低空闲位图；每笔各一次 Acquire；同一物理块不出现两个 owner；
    未被接受的口不产生 entry/Acquire。
  oracle: >-
    独立位图与 leader/follower 规则（inferred；不强制未确认的端口到 id 细节映射）
  completion: >-
    核对同拍接受集合、唯一 id、无重复占用；所有请求逐身份对账。
  status: active
- id: S-ALLOC-BITMAP-SWEEP
  requirement: MQ-ALLOC
  stimulus: >-
    复位后空闲状态，在所有 L2 通道 ready=1 下，从 port 0..3 依次提交 16 笔块地址互不相同的合法 load miss，
    每笔保持 req_valid=1 至被接受，使 16 个 MSHR entry 依次占满；每笔接受后观察 io_mem_acquire 握手，
    并仅辅助记录 io_full 输出。
  expected: >-
    独立最低空闲位图模型按接受顺序分配 id 0..15，每个 id 恰好占用一次且无重复 owner；每笔请求恰好产生一次
    Acquire（source/address/channel 与输入逐笔一致），无第二次 Acquire；第 16 笔为容量边界观察点；
    io_full 合同 open，仅作辅助记录不作 oracle。
  oracle: >-
    独立空闲位图/接受顺序模型（推断自 MQ-FP-001，basis=inferred）
  completion: >-
    16 笔请求逐身份对账，entry 占用计数与位图一致，无重复 id/Acquire；io_full 仅辅助记录，不据此声明合同确认。
  status: active
- id: S-ALLOC-LOWEST-AFTER-FREE
  requirement: MQ-ALLOC
  stimulus: >-
    按 MQ-RELEASE 待确认的释放流程释放一个中间 id 的 entry（并构造释放高 id 的对照）后，从 queryMQ 口提交一个块不冲突的合法 miss，
    观察新 Acquire source 与安装 miss_id。
  expected: >-
    新事务应取得当前最低位空闲 id；在途其他 entry 不受影响；不得重复占用未释放槽位。
  oracle: >-
    独立位图模型（inferred；释放触发前提为 open）
  completion: >-
    释放触发条件待合同确认；确认后核对新 id 与模型一致并结清全部在途事务。
  status: deferred
  reason: >-
    依赖 MQ-RELEASE 的 open 释放合同（释放生效条件未确认）；需负责人澄清后补定向比较。
- id: S-ACQ-FIELDS-LOAD
  requirement: MQ-ACQUIRE
  stimulus: >-
    在空闲期从 port 0 和 port 1..3 分别提交合法 load miss（地址、vaddr、vaddrAlias、user_reqSource 取可区分值，size 合法，
    旁路输入保持合法中性）；接受后等待所选 L2 通道 ready，在 valid&&ready 的上升沿采样 Acquire 字段。
  expected: >-
    对应通道仅一次 Acquire 握手：opcode=AcquireBlock(6)、param 按 load/req_coh 推断规则、size=6、address=块对齐地址 addr[47:6]、
    source=分得 MSHR id、user.alias=vaddrAlias、user.vaddr=vaddr[49:6]、user_reqSource 透传；
    valid 在握手前保持且字段稳定，未选通道无泄漏。
  oracle: >-
    独立字段映射与请求历史（MQ-FP-001/TileLink 协议常识；inferred，编码待确认）
  completion: >-
    每笔接受事务恰好一次 Acquire 握手，逐字段与独立期望一致；Accept 与 Acquire 计数对账，窗口内无额外 Acquire。
  status: active
- id: S-ACQ-FIELDS-STORE-AMO
  requirement: MQ-ACQUIRE
  stimulus: >-
    从 port 0 提交合法 store 与 AMO miss（store_data/mask、amo_* 字段可区分，full_overwrite/req_coh_state 合法），
    接受后在所选通道观察 Acquire 握手；AMO 保持合法 req_coh 输入。
  expected: >-
    store/AMO 的 Acquire opcode/param 按独立权限表由 full_overwrite/req_coh_state 决定，size=6、address/source/user.* 与请求对应；
    AMO 字段不在 Acquire 丢失或改写（保留到后续安装）；valid 保持到 ready 且仅一次握手。
  oracle: >-
    独立权限映射与请求历史（inferred）
  completion: >-
    每类接受事务一次 Acquire 握手并逐字段核对，无二发，事务结清。
  status: active
- id: S-ACQ-BACKPRESSURE
  requirement: MQ-ACQUIRE
  stimulus: >-
    提交一个合法 miss 后将所选通道 io_mem_acquire_<ch>_ready 保持 0 多个周期，再拉高 1 周期观察握手；
    另对另一通道设置 ready=0 作对照，确认未选通道不出现该事务。
  expected: >-
    io_mem_acquire_<ch>_valid 在 ready=0 期间保持 1 且 opcode/param/size/address/source 字段稳定；
    仅在 valid&&ready 的上升沿发生一次握手；另一通道无 valid 泄漏。
  oracle: >-
    独立握手契约与请求历史（inferred）
  completion: >-
    记录保持周期与唯一握手沿，完成一次事务结清，无重复或遗漏。
  status: active
- id: S-ACQ-NO-DUP
  requirement: MQ-ACQUIRE
  stimulus: >-
    让一个 entry 完成一次 Acquire 握手后保持未释放（不提供 refill 或仅送首拍前状态），持续运行多个无 replay 周期；
    同时以多 entry 并行作为对照。
  expected: >-
    同一 MSHR id 在未被 MainPipe replay 重触发前不再出现 Acquire valid&&ready；不同 entry 各恰好一次；
    每个 source 的 Acquire 计数与接受事务一一对应。
  oracle: >-
    独立每 id Acquire 计数器（inferred）
  completion: >-
    有限窗口内统计每个 source 的 Acquire 次数=1 且无额外 Acquire，完成事务结清。
  status: active
- id: S-CHANNEL-PAIR
  requirement: MQ-CHANNEL
  stimulus: >-
    成对提交 addr[6]=0 与 addr[6]=1 的合法 load miss，并为每笔提供匹配 grant 与 sink，使 Acquire 与 Finish 均发生；
    记录 io_mem_acquire_<0/1> 的 valid/source/address 与 io_mem_finish_<0/1> 的 valid/bits_sink。
  expected: >-
    addr[6]=0 的事务的 Acquire 与 Finish 仅出现在通道 0；addr[6]=1 仅出现在通道 1；同事务不跨两通道重复；
    source/address 与请求逐笔一致。
  oracle: >-
    独立 channel(addr[6]) 规则与请求历史（MQ-FP-009；inferred）
  completion: >-
    每个请求的 Acquire/Finish 通道归属逐笔核对，两通道无交叉泄漏并完成结清。
  status: active
- id: S-MERGE-LOAD-HIT
  requirement: MQ-MERGE
  stimulus: >-
    先由 MainPipe 或 LoadPipe 在 port 1..3 接受一个 load miss 建立 owner entry（尚未收到首个 grant beat）；
    随后在下一拍或合并窗口内从另一 queryMQ 口送同 64B 块且同 vaddrAlias 的合法 load miss，
    在第二笔接受沿采样 io_queryMQ_<n>_ready 与 io_resp_<1..3>_handled/id；另在 port 0 口重复但只记录间接证据。
  expected: >-
    第二笔命中窗口：ready=1 且 port 1..3 handled=1、id=owner entry id；不新增 entry、不产生第二次 Acquire；
    owner 后续 refill_info/安装仍对应同一事务；块地址与 alias 必须同时匹配。
  oracle: >-
    独立合并模型（块地址+alias+窗口历史；MQ-FP-002 inferred）
  completion: >-
    核对 owner id、handled、无新增 Acquire/entry 计数；窗口结束后状态结清；port 0/merged 直接观察保持 gap。
  status: active
- id: S-MERGE-STORE-HIT
  requirement: MQ-MERGE
  stimulus: >-
    从 port 0 接受第一笔部分写 store miss 建立 owner（主流水 refill 响应前）；窗口内从 port 1..3 送同块同 alias 的
    第二笔合法 store miss（携带可区分 store_data/store_mask）；采样第二口 ready/handled/id 并监控新增 Acquire。
  expected: >-
    第二笔在窗口内合并到 owner，port 1..3 handled=1 且 id=owner id；不新分配、不二发 Acquire；
    合并不立即丢失第二笔字节（数据正确性由 MQ-STORE-DATA 场景按独立 64B 模型严格判定）。
  oracle: >-
    独立合并记账模型（inferred）
  completion: >-
    核对合并接受身份与 owner、无新 entry/Acquire；第二笔字节随后在 refill_info 中由独立行模型核对；
    若出现失败保留真实 FAIL 并归档，不删断言。
  status: active
- id: S-MERGE-ALIAS-MISS
  requirement: MQ-MERGE
  stimulus: >-
    建立 owner entry 后，在合并窗口内提交块地址相同但 vaddrAlias 不同的合法 miss，
    并做成对对照：alias 相同块不同；采样 ready 与 io_resp_<1..3>_handled/id，监控新 entry/Acquire。
  expected: >-
    alias 不匹配不合并：不返回 owner 合并语义，按独立规则新分配或拒绝；若新分配则产生独立 id 与一次新 Acquire。
  oracle: >-
    独立 alias 匹配规则（MQ-FP-002 inferred）
  completion: >-
    逐个候选核对无错误合并；记录新分配/拒绝与模型一致，所有事务完成结清。
  status: active
- id: S-MERGE-BLOCK-MISS
  requirement: MQ-MERGE
  stimulus: >-
    建立 owner entry 后，在窗口内提交同 alias 但不同 64B 块地址的合法 miss 对照；
    记录接受沿 ready/handled/id 与后续 entry/Acquire。
  expected: >-
    块地址不同不合并：不返回旧 owner 身份，按独立规则新分配或拒绝；新旧事务身份独立，无重复 owner。
  oracle: >-
    独立块地址匹配模型（inferred）
  completion: >-
    核对无错误合并，新旧事务身份独立并完成结清。
  status: active
- id: S-MERGE-AMO-NOMERGE
  requirement: MQ-MERGE
  stimulus: >-
    在 owner load/store 合并窗口内提交 AMO miss（source=2，携带合法 amo_* 字段，块/alias 匹配），
    成对对照普通 load 可合并情形；采样 ready/handled/id 与后续 Acquire。
  expected: >-
    AMO 请求不合并入普通 owner（按独立规则独立处理）；load 对照在窗内可合并；
    AMO 不产生 owner 合并的 handled/id；新事务按独立分配规则获得新 id 与 Acquire，或按规则拒绝。
  oracle: >-
    独立合并排除规则（MQ-FP-002/设计 MQ-MERGE inferred）
  completion: >-
    AMO 与 load 成对结果与模型一致；所有事务后续结清。
  status: active
- id: S-MERGE-WINDOW-CLOSED
  requirement: MQ-MERGE
  stimulus: >-
    建立 owner load 并送达首个 32B GrantData beat 握手（窗口关闭）后，再提交同块同 alias 合法 load miss；
    另在首 beat 前同条件对照；采样 ready/io_resp 与后续 entry/Acquire。
  expected: >-
    首 beat 后窗口关闭：load 候选不再合并（拒绝或按独立规则处理，不返回 owner merged 语义）；
    首 beat 前对照可合并；不出现到旧 owner 的 second Acquire；被拒绝时不产生新 entry。
  oracle: >-
    独立窗口状态机（首 beat 前后；MQ-FP-002 inferred）
  completion: >-
    核对窗口前后成对行为差异与无错误合并；记录拒绝/新分配结果并结清。
  status: active
- id: S-MERGE-PORT0-INDIRECT
  requirement: MQ-MERGE
  stimulus: >-
    由 MainPipe 角色在 io_queryMQ_0 建立 owner（load/store），再在窗内由 port 0 送同块同 alias 候选；
    通过后续 io_mem_acquire source 计数与 io_main_pipe_req_bits_miss_id 观察是否新增 entry/Acquire。
  expected: >-
    port 0 候选命中时不产生新 Acquire 或新 entry（owner miss_id 不变）；漏合时会出现额外 Acquire/新 id；
    仅以间接计数判断，不伪造 io_resp_0/merged 读取。
  oracle: >-
    独立位图、Acquire 与 miss_id 计数（间接判据，需后续证明区分力；inferred）
  completion: >-
    完成间接计数对账并记录直接可见性 gap；不据间接现象宣称已直接验证 io_resp_0。
  status: active
- id: S-MULTI-LEADER-FOLLOWER
  requirement: MQ-MERGE-MULTI
  stimulus: >-
    同一 clock 上升沿由多个 queryMQ 口（如 port 0 MainPipe 与 port 1 LoadPipe，或两个 LoadPipe 口）
    提交同块同 alias 的合法 load 请求，覆盖 follower 跟随较早 leader 的组合；采样各口 ready、
    io_resp_<1..3>_handled/id，并统计 Acquire 次数与 entry 占用。
  expected: >-
    同拍仅产生一个 owner entry 和一次 Acquire；leader 被接受后 follower ready=1 并返回同一 owner id（port 1..3 直接读）；
    不出现第二个 owner 或第二次 Acquire；follower 仅在 leader 被接受且目标可接收 load 时 ready。
  oracle: >-
    独立 leader/follower 规则（MQ-FP-002/设计 MQ-MERGE-MULTI inferred）
  completion: >-
    逐组合核对 ready/id/owner 计数，确认唯一 owner 与一次 Acquire 并结清。
  status: active
- id: S-MULTI-INCOMPATIBLE-NOMERGE
  requirement: MQ-MERGE-MULTI
  stimulus: >-
    同拍多口请求同块但类型组合不满足跟随规则（例如 LoadPipe AMO 与普通 load 并存、与新请求不兼容的 owner 组合；
    不含 prefetch 出域项），并做成对对照兼容 load 组合；采样各口 ready 与 resp id。
  expected: >-
    不兼容组合不共享 owner；仅符合规则的组合共享；不产生两个 owner 或错误 follower ready；
    每个被接受事务身份独立可对账。
  oracle: >-
    独立 leader/follower 兼容表（inferred）
  completion: >-
    逐组合核对兼容/不兼容结果与模型一致，完成事务结清。
  status: active
- id: S-MULTI-PORT0-ACCT
  requirement: MQ-MERGE-MULTI
  stimulus: >-
    同拍多口同块组合包含 port 0 与非零口，分别构造合并与分配两种结果；
    采样 port 1..3 的 handled/id 及后续 Acquire source/miss_id 计数。
  expected: >-
    port 1..3 记账与唯一 owner 一致；port 0 仅经间接 Acquire/miss_id 证据核对，不当作直接读 resp0；
    不出现重复 owner 或第二次 Acquire。
  oracle: >-
    独立 leader/follower 记账与间接证据（inferred）
  completion: >-
    完成间接身份对账并保留 OBS-RESP0/OBS-MERGED gap。
  status: active
- id: S-MULTI-PREFETCH-LEADER
  requirement: MQ-MERGE-MULTI
  stimulus: >-
    涉及 source≥3（prefetch）的口同拍或领先/跟随同块请求，包括 MainPipe hardware prefetch 领先情形。
  expected: >-
    本轮范围不判定 prefetch producer 合同与跟随规则，不作为本层 PASS 依据。
  oracle: >-
    无独立 prefetch 合同（出域）
  completion: >-
    仅记录范围排除与承接方（DCache 顶层/后续配置），不用于本层结论。
  status: out-of-domain
  reason: >-
    prefetch 源（source≥3）及其 producer 合同本轮出域；由 DCache 顶层/后续配置承接。
- id: S-STORE-PERM-FULL
  requirement: MQ-STORE-PERM
  stimulus: >-
    从 port 0 提交 full_overwrite=1 的整行 store miss（store_data/store_mask 合法，req_coh_state 取合法值），
    接受后在所选通道观察 Acquire 握手并记录 opcode/param/size；随后完成 refill 检查保存字段。
  expected: >-
    整行 store 发 AcquirePerm（opcode=7）且 param 符合独立权限表 NtoT 结果；size=6、address/source 对应请求；
    后续 refill_info/安装保留 store_data/mask 与 cmd/addr/vaddr/source。
  oracle: >-
    独立权限表（MQ-FP-003；inferred 待确认）
  completion: >-
    每个整行组合逐字段核对 Acquire 与后续保存字段；事务结清。
  status: active
- id: S-STORE-PERM-PARTIAL
  requirement: MQ-STORE-PERM
  stimulus: >-
    从 port 0 提交 full_overwrite=0 的部分写 store miss，分别使用合法域内可区分的 req_coh_state 取值；
    接受后观察 Acquire opcode/param/size 与后续 refill 合并字段。
  expected: >-
    部分写 store 发 AcquireBlock（opcode=6），grow permissions param 由 req_coh_state 按独立表映射；
    保存的 store_data/mask 在 refill 按字节合并；不误用 AcquirePerm。
  oracle: >-
    独立权限映射（inferred）
  completion: >-
    各权限组合字段逐项匹配，合并结果由独立行模型核对，事务结清。
  status: active
- id: S-STORE-PERM-COH-PAIR
  requirement: MQ-STORE-PERM
  stimulus: >-
    对部分写 store 以成对控制改变 req_coh_state（合法域内两个可区分值），保持其他字段/地址相同；
    记录 Acquire opcode/param/size/address/source。
  expected: >-
    仅依赖 req_coh_state 的权限 param 按独立表变化，opcode/size/address/source 保持不变；
    若独立表未确认则记录差异为 inferred 缺口，不宣称确认。
  oracle: >-
    独立 grow permissions 映射（inferred）
  completion: >-
    成对观察记录完整，核对变化字段范围与独立表；完成事务结清。
  status: active
- id: S-STORE-DATA-SINGLE
  requirement: MQ-STORE-DATA
  stimulus: >-
    port 0 提交单笔部分写 store（store_mask 命中 beat0/beat1 的若干可区分字节，store_data 与 L2 数据均有可区分图案）；
    L2 在匹配通道按序送两个合法 32B GrantData beat（size=6、source=entry id），
    驱动 s2 命中使 refill_info 有效并采样 bits_store_data[511:0]/bits_store_mask[63:0]。
  expected: >-
    独立 64B 行模型：store_mask=1 的字节取 store_data，否则取对应 L2 beat 字节；
    refill_info bits_store_mask 全 1、bits_store_data 与模型逐字节一致；后续安装字段一致。
  oracle: >-
    独立 64B 字节数组模型（MQ-FP-003/004；inferred）
  completion: >-
    两拍数据全部纳入比较，逐字节无差异；refill_info 与安装各完成一次，无遗漏 beat。
  status: active
- id: S-STORE-DATA-FULL-MASK
  requirement: MQ-STORE-DATA
  stimulus: >-
    port 0 提交 store_mask 64 字节全 1 的合法整行 store，L2 返回与 store_data 不同的两拍合法数据；
    采样 refill_info store_data/mask 与后续安装字段。
  expected: >-
    store_mask 全 1 时整行 512-bit 取 store_data，不混入 L2 数据；bits_store_mask 全 1；
    逐字节与独立模型一致。
  oracle: >-
    独立 64B 行模型与全 1 掩码规则（inferred）
  completion: >-
    全 64 字节逐项比较并结清两拍与安装，无未消费 beat。
  status: active
- id: S-STORE-DATA-SECOND-MERGE
  requirement: MQ-STORE-DATA
  stimulus: >-
    先由 port 0 接受部分写 store owner 并保持窗口开启；另一口送同块同 alias 第二笔部分写 store
    （store_data/store_mask 覆盖与第一笔不同的可区分字节）并确认合并被接受；随后 L2 送 owner 两拍合法数据并触发 s2 命中
    采样 bits_store_data[511:0]/bits_store_mask[63:0]。
  expected: >-
    独立 64B 行模型应同时包含第一笔与第二笔 store 的掩码字节（第二笔覆盖对应字节）；
    若出现字节丢失则保留真实 FAIL 并按 MQ-STORE-MERGE-DATA-PENDING 候选归档，不删断言或改 expected。
  oracle: >-
    独立 64B 行模型与两笔 store 掩码历史（inferred；缺陷候选尚未动态归档）
  completion: >-
    逐字节比较两笔贡献全部覆盖；合并记账与数据结清；若失败保留 FAIL 并记录证据。
  status: active
- id: S-STORE-DATA-CROSS-BEAT
  requirement: MQ-STORE-DATA
  stimulus: >-
    部分写 store 的 store_mask 同时命中 beat0 与 beat1 的多个字节，L2 两拍数据分别有独特图案，
    驱动 s2 命中 refill_info 与后续安装。
  expected: >-
    每个命中字节无论位于低 32B 或高 32B 均取 store_data 对应字节，未命中取对应 L2 beat；
    行拼接顺序为 beat0→低 32B、beat1→高 32B；逐字节一致。
  oracle: >-
    独立 64B 行模型（inferred）
  completion: >-
    跨两拍全部字节比较且安装字段一致，两拍均结清。
  status: active
- id: S-AMO-FIELDS
  requirement: MQ-AMO-BTOT
  stimulus: >-
    从 port 0 提交 AMO miss（source=2），amo_data[127:0]、amo_mask[15:0]、amo_cmp[127:0]、word_idx[2:0]、cmd
    取可区分值；完成两拍合法 refill 与 s2 命中，采样 io_main_pipe_req 握手沿 bits_*。
  expected: >-
    io_main_pipe_req bits_amo_data/amo_mask/amo_cmp/word_idx/cmd 与输入逐项透传；
    miss_id/addr/vaddr/source 与 entry 请求对应；不丢失或错位；安装请求恰好握手一次（replay 除外）。
  oracle: >-
    独立字段透传规则（MQ-FP-003/004；inferred）
  completion: >-
    所有透传字段逐项比较，确认一次安装握手并结清后续流程。
  status: active
- id: S-BTOT-WAY
  requirement: MQ-AMO-BTOT
  stimulus: >-
    从 port 0 提交 isBtoT=1 的合法 miss，occupy_way 取可区分值；在 refill 后安装前驱动主流水 s2 信息
    （s2_evict_BtoT_way、s2_next_evict_way、s2_replay_to_mq）合法组合；
    采样 io_main_pipe_req bits_occupy_way/miss_fail_cause_evict_btot 与重发字段；io_occupy_fail_<0..2> 仅记录。
  expected: >-
    occupy_way 初值透传；s2 evict_BtoT_way/replay 按独立规则更新本轮 way；
    重发安装字段与更新后 way 一致；io_occupy_fail 反馈归 DCache 顶层，不作本层通过依据。
  oracle: >-
    独立 BtoT way 更新模型（inferred；occupy_fail 出域）
  completion: >-
    本层透传与更新字段比较完成；将 occupy_fail 出域事项标注承接方。
  status: active
- id: S-REFILL-ASSEMBLY
  requirement: MQ-REFILL
  stimulus: >-
    分配一个合法 load/store entry 后，L2 在所选通道以 source=entry id 依次送两个合法 32B GrantData beat
    （size=6、opcode=GrantData、数据可区分），在 grant valid&&ready 上升沿记录；末拍后采样 io_main_pipe_req
    valid 握手 bits_miss_id/addr/vaddr/cmd/source/word_idx/amo_*/pf_source/access/id/occupy_way，
    并驱动 MainPipe s2 同 miss_id 命中采样 io_refill_info。
  expected: >-
    两拍按顺序拼成 64B 行（低 32B 来自 beat0、高 32B 来自 beat1）；首拍后不提前安装；
    末拍后恰好一次安装请求，字段与请求/entry 对应；s2 同 miss_id 命中触发 refill_info；
    w_l2hint 路径不启用（旁路保持中性）。
  oracle: >-
    独立 64B 行与安装字段模型（MQ-FP-004；inferred）
  completion: >-
    两拍均接受并逐字节核对；安装与 refill_info 各完成一次；无遗漏 beat 或多余安装。
  status: active
- id: S-REFILL-BACKPRESSURE
  requirement: MQ-REFILL
  stimulus: >-
    在合法两拍 grant 与安装流程中，分别对 io_mem_grant_<ch>_ready 与 io_main_pipe_req_ready 施加多周期 0 背压后再释放，
    并使两个背压相位交错；采样 valid/ready 上升沿与字段稳定性。
  expected: >-
    grant 仅在 valid&&ready 上升沿消费；main_pipe_req valid 在 ready=0 期间保持且字段稳定，
    仅在握手沿完成一次安装；背压不丢 beat、不提前或重复安装。
  oracle: >-
    独立握手与完成计数模型（inferred）
  completion: >-
    记录保持与握手沿，核对两拍全部消费、唯一安装、无重复；完成事务结清。
  status: active
- id: S-REFILL-INCOMPLETE-HOLD
  requirement: MQ-REFILL
  stimulus: >-
    分配 entry 后仅送第一个 32B GrantData beat（不送第二拍），保持若干周期并采样 io_main_pipe_req_valid、
    io_refill_info_valid；再补第二拍完成。
  expected: >-
    首拍后 entry 处于半行状态：不出现安装请求（w_l2hint 路径本轮不启用），s2 即使命中也不误报完整行 refill_info；
    补末拍后安装与 refill_info 按完整两拍流程出现。
  oracle: >-
    独立 beat 计数状态机（inferred）
  completion: >-
    确认未完成期间无安装、无伪 refill_info；补齐后完成两拍结清。
  status: active
- id: S-REFILL-REPLAY
  requirement: MQ-REFILL
  stimulus: >-
    完成安装握手后，按合法主流水时序驱动 s2/s3 io_mainpipe_info_replay_to_mq 信息，
    记录 io_main_pipe_req 重发 valid/握手沿与后续 s2 命中 refill_info。
  expected: >-
    每次 replay 清除安装待发状态并重发一次安装请求，字段与独立模型更新后一致；
    不丢事务、不重复记账；后续 s2 命中仍可触发 refill_info。
  oracle: >-
    独立 replay 记账模型（MQ-REFILL inferred）
  completion: >-
    核对每次 replay 一一对应一次重发、字段一致、无重复安装；事务结清。
  status: active
- id: S-REFILL-L2HINT-TRIGGER
  requirement: MQ-REFILL
  stimulus: >-
    驱动 io_l2_hint_<0..1>_valid 及 l2hint 信息使 w_l2hint 触发安装（L2 hint/prefetch 路径），对照纯末拍触发。
  expected: >-
    l2_hint 属本轮出域，不定义本层通过期望；仅记录输出。
  oracle: >-
    无独立 l2_hint producer 合同（出域）
  completion: >-
    记录出域与承接方（DCache 顶层/后续配置），不用于本层结论。
  status: out-of-domain
  reason: >-
    io_l2_hint 属本轮出域旁路，无独立 producer 合同与观察依据。
- id: S-REFILL-INFO-HIT
  requirement: MQ-REFILL-INFO
  stimulus: >-
    使一个非 prefetch 源合法 entry 到达最后 grant beat（两拍完成），在 s2 驱动 io_mainpipe_info_s2_valid=1
    且 s2_miss_id=entry id；在命中拍采样 io_refill_info_valid 与 bits_store_data/store_mask/miss_param/
    error_tl_denied/error_tl_corrupt/refill_latency；load 与 store 各一例。
  expected: >-
    仅 s2 命中且 entry 有效且已到末拍时 refill_info_valid=1（s2 同拍组合/单周期事件）；
    bits_store_mask 全 1、store_data 与独立 64B 行模型一致、miss_param 与对应 grant param 一致、
    错误位与累积一致、非 prefetch 源 refill_latency=0。
  oracle: >-
    独立 64B 行与 grant 历史模型（MQ-FP-004；inferred）
  completion: >-
    各字段逐项比较完成；refill_info 事件与 s2 命中一一对应，无遗漏。
  status: active
- id: S-REFILL-INFO-NEGATIVE
  requirement: MQ-REFILL-INFO
  stimulus: >-
    在 entry 尚非末拍、s2_valid=0、s2_miss_id 不等于该有效 entry（未命中或指向空闲 id）三种负对照下，
    同拍采样 io_refill_info_valid 及字段；另补 entry 尚未有效对照。
  expected: >-
    满足任一负条件时 io_refill_info_valid=0，不输出伪数据；仅正向命中拍有效。
  oracle: >-
    独立命中/末拍/有效判定表（inferred）
  completion: >-
    三种负对照逐项确认 valid=0，再与正向样本成对核对并结清。
  status: active
- id: S-REFILL-INFO-PREFETCH-LATENCY
  requirement: MQ-REFILL-INFO
  stimulus: >-
    使用 prefetch 源（source≥3，出域）并构造非零 refill_latency 分支，采样 io_refill_info bits_refill_latency 等字段。
  expected: >-
    prefetch 源及其非零 refill_latency 分支缺少独立合同，保留未证明；不当作本层完成证据。
  oracle: >-
    尚无独立 prefetch/refill_latency 合同
  completion: >-
    登记为未证明残余，待负责人或上层提供依据后再补场景。
  status: out-of-domain
  reason: >-
    prefetch 源出域且非零 refill_latency 分支无独立合同，保留未证明。
- id: S-REFILL-ERR-DENIED
  requirement: MQ-REFILL-ERROR
  stimulus: >-
    在合法 GrantData 单拍或两拍之一注入 tl_denied=1（corrupt=0），其余协议字段合法；在 grant 握手沿记录，
    驱动 s2 命中采样 io_refill_info error_tl_denied/error_tl_corrupt，并观察 Finish 与后续释放前提流程。
  expected: >-
    error_tl_denied=1 累积到 refill_info；error_tl_corrupt=0；错误不阻止 Finish 回发与正常流程完成；
    无额外副作用。
  oracle: >-
    独立 OR 累积模型（MQ-FP-005；inferred）
  completion: >-
    核对错误位与独立 OR 一致，Finish 与后续流程完成，事务结清。
  status: active
- id: S-REFILL-ERR-CORRUPT
  requirement: MQ-REFILL-ERROR
  stimulus: >-
    在单拍或两拍之一注入 tl_corrupt=1（denied=0）；采样 refill_info 错误位与后续 Finish 流程。
  expected: >-
    error_tl_corrupt=1 累积、denied=0；错误不阻止 Finish 与后续流程完成。
  oracle: >-
    独立 OR 累积模型（inferred）
  completion: >-
    错误位与 OR 模型一致，Finish 流程完成，无额外副作用。
  status: active
- id: S-REFILL-ERR-OR-COMBO
  requirement: MQ-REFILL-ERROR
  stimulus: >-
    构造两拍组合：beat0 denied=1、beat1 corrupt=1；另构造同一错误在两拍均出现及两者同拍；
    采样 refill_info error_tl_denied/error_tl_corrupt。
  expected: >-
    两拍错误位按逻辑或累积：denied=(d0|d1)、corrupt=(c0|c1)；同一错误重复不改变结果；
    最终 refill_info 反映累积值；Finish 流程继续完成。
  oracle: >-
    独立 OR 累积模型（inferred）
  completion: >-
    所有组合逐项比对 OR 模型，错误位与流程完成均核对。
  status: active
- id: S-REFILL-ERR-NODATA-GRANT
  requirement: MQ-REFILL-ERROR
  stimulus: >-
    对某 entry 返回未带数据的合法 Grant/权限响应（按协议 opcode 不含数据），记录 grant 握手与 entry beat 状态；
    随后检查是否按协议置末拍并触发安装/refill_info 流程；与带数据两拍 GrantData 对照。
  expected: >-
    未带数据 Grant 不置数据字节并按协议置末拍；错误位按输入累积；安装/refill_info 流程按独立协议模型完成；
    不向独立行模型写入伪数据。
  oracle: >-
    独立 TileLink Grant/GrantData 协议状态机（inferred 待确认）
  completion: >-
    记录无数据响应的末拍与后续流程，逐项核对不写伪数据并完成结清。
  status: active
- id: S-FINISH-SINK-SAME-CHANNEL
  requirement: MQ-FINISH
  stimulus: >-
    对 addr[6]=0/1 的请求分别在匹配通道接受携带可区分 sink 的合法 Grant（含 denied/corrupt 组合），
    在 io_mem_finish_<ch>_valid&&ready 上升沿采样 bits_sink 与通道；记录对应 grant sink。
  expected: >-
    Finish 仅在 grant 被接受后出现，bits_sink=对应 grant 的 sink；通道与 Acquire 相同（addr[6] 决定）；
    valid 保持到 ready；同一 entry 不重复。
  oracle: >-
    独立 grant sink/通道映射（MQ-FP-005；inferred）
  completion: >-
    每个 grant 对应恰好一次 Finish 握手，sink 与通道逐项一致。
  status: active
- id: S-FINISH-BACKPRESSURE
  requirement: MQ-FINISH
  stimulus: >-
    在 grant 接受后将 io_mem_finish_<ch>_ready 保持 0 多个周期再置 1，并继续观察后续周期；
    记录 valid/bits_sink 稳定性。
  expected: >-
    Finish valid 在 ready=0 期间保持且 bits_sink/通道稳定；仅在 valid&&ready 上升沿完成一次握手；
    握手后不重复拉高。
  oracle: >-
    独立握手与唯一次数模型（inferred）
  completion: >-
    记录保持周期与唯一握手沿，核对无重复 Finish。
  status: active
- id: S-FINISH-ONCE
  requirement: MQ-FINISH
  stimulus: >-
    完成一次 Finish 握手后保持 entry 未释放并继续运行若干周期，同时产生其他 entry 的 grant/finish 对照；
    持续监控各通道 finish_valid。
  expected: >-
    已回 Finish 的同一 entry 不再发第二次 Finish；其他 entry 的 sink 与次数独立正确；无多余 Finish 握手。
  oracle: >-
    独立每-entry Finish 计数器（inferred）
  completion: >-
    统计每个 grant/entry 的 Finish 次数=1，逐身份结清。
  status: active
- id: S-RELEASE-SUBSET-COMBOS
  requirement: MQ-RELEASE
  stimulus: >-
    对已分配并完成 refill/Finish 的 load/store entry，按成对控制依次只给 Finish、只给 MainPipe ack_miss_queue、
    只给 s3_refill_resp、以及逐步组合供给（不预设哪一种必需）；每个组合持续观察后续同 id 分配/Acquire、
    io_main_pipe_req 重发或停止、io_refill_info、io_full 按周期采样。
  expected: >-
    独立释放合同未确认：提供文档称三者齐全释放，RTL 按请求类型清标志导致条件差异；
    不得用单方期望判 PASS/FAIL，记录成对控制观察与两侧差异。
  oracle: >-
    尚无独立 oracle（MQ-RELEASE basis=open）
  completion: >-
    保留成对控制与差异证据；确认前作为 open 残余，不宣称释放已验证。
  status: deferred
  reason: >-
    MQ-RELEASE 为 open，提供文档与 RTL 释放条件冲突；需负责人澄清 AMO 与非 AMO 释放规则。
- id: S-RELEASE-AMO-VS-NONAMO
  requirement: MQ-RELEASE
  stimulus: >-
    分别对 AMO 与 load/store entry 执行相同确认输入序列（Finish/ack_miss_queue/s3_refill_resp 按合法时序组合），
    比较释放可观察边界与后续同 id 复用行为。
  expected: >-
    待负责人澄清 AMO 与非 AMO 释放条件是否不同（ack_miss_queue 是否必需等）；当前不单方判 PASS/FAIL。
  oracle: >-
    尚无独立 oracle（MQ-RELEASE open）
  completion: >-
    保留两类请求对照与差异证据，待合同确认后定义判据。
  status: deferred
  reason: >-
    MQ-RELEASE open，两类请求释放条件差异未确认；需负责人提供合同。
- id: S-REUSE-CONSENSUS-RELEASE
  requirement: MQ-REUSE
  stimulus: >-
    按文档与 RTL 共识的完整确认序列（Finish 握手完成，并供给 MainPipe ack_miss_queue/refill_resp 对准同一 miss_id，
    使三者齐全；使用合法主流水时序）释放一个 entry 后，立即在同一会话提交块不冲突的新合法 miss，
    观察新 Acquire source、io_main_pipe_req miss_id 与旧事务是否残留输出。
  expected: >-
    共识释放后该槽位可立即重新分配，新事务从最低空闲位分配并获得正确 id；
    旧事务 Acquire/Finish/refill_info 不再重复输出；无槽位泄漏；
    对释放最小条件的差异不作结论（由 MQ-RELEASE open 场景承接）。
  oracle: >-
    独立位图与事务身份历史（MQ-REUSE/MQ-FP-006 inferred；释放前提仅用三方共识序列）
  completion: >-
    核对新 id、Acquire/安装/refill 输出归属与无残留；新事务按后续流程结清；记录释放前置共同假设。
  status: active
- id: S-REUSE-ALL-FREE-ID0
  requirement: MQ-REUSE
  stimulus: >-
    在多个 entry 全部按共识确认序列释放清空后，提交下一笔合法 miss（仅一笔），
    观察 Acquire source、安装 miss_id 与 io_full（仅辅助记录）。
  expected: >-
    全空后首笔新分配 id=0（最低位优先），每笔只对应一次 Acquire/安装；无旧事务输出；
    io_full 合同 open 仅辅助记录，不作 oracle。
  oracle: >-
    独立空闲位图（inferred）
  completion: >-
    确认新 id=0、无旧残留、占用计数归零后再分配，完成结清。
  status: active
- id: S-PROBE-REPLACE-CONFLICT
  requirement: MQ-PROBE-REPLACE
  stimulus: >-
    构造有效 entry 处于首 grant beat 前/后、以及仅在 parallel_pipe_reg 的请求，分别向 io_probe_req_bits_addr/vaddr 与
    io_replace_req_bits_addr/vaddr 送块地址与 alias 均匹配、块匹配 alias 不匹配、块不匹配三种请求；
    在请求地址稳定拍采样同拍组合输出 io_probe_block/io_replace_block，并记录 entry 阶段。
  expected: >-
    当前无独立阻塞合同：提供文档称完成最后一个 beat 后阻塞，RTL 推断 probe 为 req_valid&&w_grantfirst、
    replace 为地址匹配且覆盖 pipe_reg，二者覆盖范围不同；不得据 RTL 判 PASS/FAIL。
  oracle: >-
    尚无独立 oracle（MQ-PROBE-REPLACE basis=open）
  completion: >-
    保留成对/分阶段输出快照与两侧证据，待负责人澄清后更新期望。
  status: deferred
  reason: >-
    MQ-PROBE-REPLACE open，文档最后一拍与 RTL w_grantfirst/地址匹配且覆盖范围冲突；需负责人澄清。
- id: S-STORE-BLOCK-CONTRACT
  requirement: MQ-STORE-BLOCK
  stimulus: >-
    在 entry/pipe_reg 占用某块期间，向 io_store_block_req_bits_addr 送块地址匹配请求、同块不同 alias 请求与
    不匹配块请求（io_store_block_req_valid=1），在地址稳定拍采样同拍组合输出 io_store_block_block，记录占用块列表。
  expected: >-
    当前无独立 store_block 合同；RTL 推断为 req_valid 且块地址[47:6]命中 entry/pipe_reg、不比较 alias；
    不作独立 oracle。
  oracle: >-
    尚无独立 oracle（MQ-STORE-BLOCK open）
  completion: >-
    保留观察与合同缺口，待负责人提供接口合同后定义期望。
  status: deferred
  reason: >-
    MQ-STORE-BLOCK open，接口语义未定义；需接口负责人提供合同。
- id: S-CMO-OPCODES
  requirement: MQ-CMO
  stimulus: >-
    CMOUnit idle 时从 CMO 客户端分别送 io_cmo_req_valid=1 与 opcode=0/1/2、合法 address；
    接受拍采样 io_cmo_req_ready，随后在对应 A 通道握手沿采样 io_mem_acquire_<ch>_valid/opcode/size/source/address；
    再经 io_mem_grant 返回 CBOAck（合法 denied/corrupt 对照）并在 io_cmo_resp_ready 握手沿采样 resp。
  expected: >-
    idle 时 io_cmo_req_ready=1；接受后单事务串行；A 通道映射 opcode 12/13/14 对应 0/1/2、size=6、
    source=17、address=请求 address[47:0]；等待 CBOAck 后 io_cmo_resp_valid 回传 denied/corrupt，
    resp 握手后回 idle；期间 io_cmo_req_ready=0。
  oracle: >-
    独立 CMO 编码/通道/响应表（MQ-FP-008；inferred，编码与 CBOAck 复用待确认）
  completion: >-
    每个 opcode 完整走完接受→A 握手→CBOAck→resp→idle 并逐字段比较；无第二 CMO 在途。
  status: active
- id: S-CMO-CHANNEL-PAIR
  requirement: MQ-CMO
  stimulus: >-
    对 opcode=0 成对提交 address[6]=0 与 address[6]=1 的合法 CMO 请求，
    在 A 通道握手沿采样 io_mem_acquire_<0/1>_valid/address/source。
  expected: >-
    address[6]=0 的 CMO A 请求仅出现在通道 0，address[6]=1 仅出现在通道 1；
    source=17、address[47:0] 与请求对应；另一通道无泄漏。
  oracle: >-
    独立 channel(address[6]) 规则（MQ-FP-009/CMOUnit；inferred）
  completion: >-
    每个 CMO 通道归属逐笔核对并完整走完响应流程。
  status: active
- id: S-CMO-ACK-ERROR
  requirement: MQ-CMO
  stimulus: >-
    完成 CMO 的 A 握手后，通过 io_mem_grant 以 CBOAck opcode 返回不同 denied/corrupt 组合（00/10/01/11），
    在 io_cmo_resp_valid&&ready 握手沿采样 bits_denied/bits_corrupt。
  expected: >-
    io_cmo_resp bits_denied/bits_corrupt 与 CBOAck 输入对应透传；错误响应后 resp 握手完成并回 idle，
    可接受下一 CMO；不产生额外副作用。
  oracle: >-
    独立 CBOAck 响应透传表（inferred）
  completion: >-
    各组合逐项比较，每笔 CMO 完成完整流程并可继续下一笔。
  status: active
- id: S-CMO-BACKPRESSURE
  requirement: MQ-CMO
  stimulus: >-
    在 CMO 请求被接受后对 A 通道 ready 施加多周期背压，随后对 io_cmo_resp_ready 施加多周期背压；
    期间在非 idle 状态继续拉高下一 CMO 的 req_valid 观测 ready；采样 valid 保持与字段稳定。
  expected: >-
    非 idle 期间 io_cmo_req_ready=0，下一 CMO 不被接受；A 通道 valid 在 ready=0 时保持且 opcode/size/source/address 稳定；
    io_cmo_resp_valid 在 resp_ready=0 时保持且 denied/corrupt 稳定；每个背压释放只发生一次握手。
  oracle: >-
    独立单事务串行 FSM 与握手保持规则（inferred）
  completion: >-
    记录保持周期与唯一握手沿，确认单事务串行、无盖写或重复，完成结清。
  status: active
- id: S-STORE-FLAG-BASIC
  requirement: MQ-STORE-FLAG
  stimulus: >-
    复位后采样 io_mshr_store_empty；提交一个合法 load miss 并保持到完成/释放，对照标志不变；
    再提交合法 store miss（port 0）从接受前到释放后每个 clock 上升沿采样 io_mshr_store_empty。
  expected: >-
    无 store 在途时=1；load 在途仍=1；store 被接受后在进入 entry/pipe_reg 的相应周期变 0，释放清空后恢复 1；
    采样沿转换点与独立 store 在途计数一致（pipe_reg 计入范围标注 inferred）。
  oracle: >-
    独立 store 在途计数历史（MQ-FP-010；inferred，pipe_reg 范围待确认）
  completion: >-
    逐拍对照计数，核对 1→0→1 转换点与事务结清。
  status: active
- id: S-STORE-FLAG-PIPE-REG
  requirement: MQ-STORE-FLAG
  stimulus: >-
    在空闲期从 port 0 提交 store miss，仅在接受拍及其后进入 entry 前的 pipe_reg 周期内采样 io_mshr_store_empty
    （entry 尚未生效的边界）；另以 load 同拍对照。
  expected: >-
    按 RTL 推断 pipe_reg 中尚未入表的 store 也使 io_mshr_store_empty=0；load 不置 0；随后 entry 建立仍为 0；
    释放后恢复 1。若独立合同认为仅 entry 计入，则该推断项保留差异。
  oracle: >-
    独立 store 在途计数（含/不含 pipe_reg 两版对照；MQ-FP-010 与设计 4.12 条 inferred）
  completion: >-
    记录接受拍与 entry 生效拍逐拍值，标注 pipe_reg 范围差异；合同确认前不写 confirmed。
  status: active
- id: S-STORE-FLAG-MULTI-RELEASE
  requirement: MQ-STORE-FLAG
  stimulus: >-
    同时保持 2 笔 store miss 在途（不同块），按共识确认序列先释放其中一笔，再释放另一笔，
    每拍采样 io_mshr_store_empty；期间插入 load 对照。
  expected: >-
    两笔 store 在途期间标志为 0；仅释放一笔后仍为 0；第二笔释放清空后恢复 1；load 不影响；
    转换点与独立在途计数逐拍一致。
  oracle: >-
    独立 store 在途计数模型（inferred）
  completion: >-
    逐拍核对 0 持续与最终恢复 1，确认两笔事务均结清。
  status: active
- id: S-FULL-16-CONTRACT
  requirement: MQ-FULL
  stimulus: >-
    复位后逐步提交合法互不冲突 miss 占满 16 个 entry，在分配握手拍与随后释放拍边界每个 clock 上升沿
    采样 io_full，并同步记录独立 entry 占用/释放计数。
  expected: >-
    当前无独立 io_full 合同：仅 RTL 推断全部 16 entry 不可接受新分配时为 1；
    不得用作独立 oracle，待负责人确认是否含 pipe_reg 及门限定义。
  oracle: >-
    尚无独立 oracle（MQ-FULL basis=open）
  completion: >-
    保留占用边界观察与合同缺口，待负责人确认后更新期望。
  status: deferred
  reason: >-
    MQ-FULL open，io_full 语义仅 RTL 推断未确认；需负责人提供接口合同。
- id: S-WBQ-BLOCK-CONTRACT
  requirement: MQ-WBQ-BLOCK
  stimulus: >-
    对应口置 io_wbq_block_miss_req_<n>=1 且请求与其他接受条件成立，作为对照再置 0；
    同拍采样 io_queryMQ_<n>_ready，后续监控新 entry 占用与 Acquire 次数。
  expected: >-
    待负责人确认 WBQ 合法产生条件与事务语义；RTL 推断置 1 时 ready=0 且不分配/不合并、置 0 后可接受；
    确认前不作为本层必验通过范围。
  oracle: >-
    尚无独立 oracle（MQ-WBQ-BLOCK open）
  completion: >-
    保留成对观察与合同缺口，不把未定义产生条件当作合法反例。
  status: deferred
  reason: >-
    MQ-WBQ-BLOCK open，合法产生条件与事务语义未定义；需负责人确认。
- id: S-OCCUPY-OUT-OF-DOMAIN
  requirement: MQ-OCCUPY
  stimulus: >-
    存在 isBtoT=1 的 entry/pipe_reg 及 evict_set/occupy_set 输入时，观察占用输出
    （io_btot_ways_for_set[3:0]、io_occupy_fail_<0..2>、io_evict_set、io_occupy_set_<0..2>）；
    本轮不作为通过依据。
  expected: >-
    BtoT occupy 集合规则无独立合同，且 LoadPipe occupy_fail 反馈由 DCache 顶层承接；
    不定义本层通过期望，仅记录端口关系。
  oracle: >-
    无独立 BtoT occupy 合同（出域）
  completion: >-
    记录端口关系与出域承接，不把未验证当通过。
  status: out-of-domain
  reason: >-
    MQ-OCCUPY open 且 LoadPipe occupy_fail 归 DCache 顶层承接；本层只记录端口关系。
- id: S-OOS-IDLE-MONITOR
  requirement: MQ-OOS-IDLE
  stimulus: >-
    所有范围外旁路（spec_query/spec_fabric/forward/forward_stData/l2_hint/wfi/l2_pf_store_only）保持本轮约定合法中性/空闲取值，
    运行主路径合法场景；各采样拍仅记录旁路输出（io_spec_query_*_grant_*、io_spec_fabric_*、io_forward_*_s2Resp_*、
    io_forwardS1PAddrMatch_*、io_l2_hint_*、io_wfi_wfiSafe、io_prefetch_stat_*、io_l1Miss、io_perf_*_value）。
  expected: >-
    旁路输出不作本层 PASS 依据；producer 合同未确认，仅记录中性取值与主路径观察；
    不声称这些旁路已验证。
  oracle: >-
    无独立旁路 producer 合同（出域）
  completion: >-
    记录中性取值与主路径观察，标注出域承接方，不用于本层结论。
  status: out-of-domain
  reason: >-
    MQ-OOS-IDLE open，producer 合同未确认；旁路输出仅监控并由 DCache 顶层/后续配置承接。
```

## 3. 场景组织、定向边界与抽样理由

- 所有场景均映射到一个已声明 requirement（见 YAML scenarios）；未将多条 requirement 混入单场景，需多个要求时拆成明确关联场景。每条 design requirement 至少有 1 个 scenario，其中 open/出域要求由 deferred/out-of-domain 显式承接。
- active 场景覆盖主路径可独立判定部分：4 口接受、分配位图、Acquire 字段/握手/不重复、双通道、合并命中/不命中/窗口/多口、store 权限与字节合并、AMO/BtoT 透传、两拍 refill/安装/replay、refill_info 正负对照、错误累积、Finish、共识释放后复用、CMO 五种边界、store 在途标志。
- deferred 场景保留缺独立依据或冲突的行为：MQ-RESET、MQ-RELEASE、MQ-PROBE-REPLACE、MQ-STORE-BLOCK、MQ-FULL、MQ-WBQ-BLOCK，以及依赖释放合同的 S-ALLOC-LOWEST-AFTER-FREE；均给出缺什么与关闭条件。
- out-of-domain 场景：prefetch 合并与 refill_latency、w_l2hint 触发、BtoT occupy_fail、旁路中性监控。
- 大空间定向/抽样理由：16 个 entry × 4 口 × 地址全空间 × 512-bit 数据全组合不做笛卡尔积；定向覆盖最低槽位边界（0/1 与全空回 0）、双通道成对（addr[6]=0/1）、两拍字节边界（beat0/beat1 互补与跨拍掩码）、错误四组合（denied/corrupt 单拍与 OR 组合）、CMO opcode 0/1/2 与 CBOAck 四组合。高维交互只补高风险交叉（合并×窗口×多口、store×掩码×第二笔、backpressure×握手保持、refill×错误×info 命中）。未展开空间在残余中保留说明，不声称字面穷举。

## 4. 独立 oracle、身份粒度与观察精度

| oracle | 适用场景 | 来源/依据 | 独立性说明与待确认 |
|---|---|---|---|
| O-BITMAP | 分配、复用、port0 间接 | 接受历史维护空闲位图（MQ-FP-001 inferred） | 输入侧建立 id，不从 DUT 回读；最低位优先级待独立确认 |
| O-MERGE | 合并命中/不命中/窗口/多口 | 块地址+alias+窗口状态机（MQ-FP-002 inferred） | 不读 DUT entry；port0 merged 盲区另列 gap |
| O-ACQ | Acquire 字段/通道/不重复 | 请求历史 + 字段映射 + addr[6]（MQ-FP-001/009 inferred） | 编码映射待独立确认 |
| O-LINE64 | store 字节合并、refill 拼装、refill_info | 独立 64B 字节数组，两拍按 beat0/beat1 拼接（MQ-FP-003/004 inferred） | 不读取 DUT 行；第二笔合并 expected 严格保留 |
| O-ERR | denied/corrupt 累积 | 独立 OR 累积器 + Grant 协议（MQ-FP-005 inferred） | 错误优先级/重试归上层 |
| O-CMO | opcode/通道/响应 | 独立 CMO 编码表与 channel(address[6])（MQ-FP-008/009 inferred） | source=17、CBOAck 复用 grant 待确认 |
| O-FLAG | store 在途标志 | 独立 store 在途计数（MQ-FP-010 inferred） | 是否计 pipe_reg 为开放差异 |

身份、单位与粒度：MSHR 身份由输入侧接受事件建立（entry id 4-bit）；块身份为对齐块地址 addr[47:6] 且 alias 必须一致；数据粒度为 64B 行（两个 32B beat，逐字节比较，不能用整体地址范围代替）；store_mask 为 64 字节位图；CMO source=17、通道由 address[6] 决定。禁止副作用：同一 entry 未释放前不得重复 Acquire/Finish，不得重复安装或伪报 refill_info，释放后不得残留旧事务输出，未接受请求不得占用 entry。

代表性能区分正确与错误的样本：分配用最低位 vs 最高位 free-id（单笔/连续/全空回 0）；合并同块不同 alias 或首 beat 后仍合并（观察额外 owner/Acquire 或错误 handled）；store 第二笔字节只取第一笔（逐字节差异；MQ-STORE-MERGE-DATA-PENDING 候选严格保留）；错误位不按 OR 累积（单拍/组合差异）；Finish sink 或通道错误（逐字段）；CMO opcode/通道错误（A 通道字段）；refill_info 在未命中/非末拍误触发（负对照 valid=0）。

观察精度表（来自设计 4.1 节，本轮保持 gap）：OBS-RESP0（无 io_resp_0）、OBS-MERGED（merged 未导出）、OBS-READY-VALID（ready 与 req_valid 相与）、OBS-STORE-FLAG（pipe_reg 计入范围）、OBS-PROBE-PIPE（probe/replace 覆盖范围与条件冲突）。关闭条件：负责人提供独立端口/接口合同或上层承接，或证明间接判据能区分正确与错误；在此之前不以端口现状缩小要求。

## 5. 完成义务、覆盖与一致性自检规划

- 每场景完成义务已写在 YAML completion：逐身份对账、握手唯一性、字段/字节逐项比较、无额外输出、有限窗口内结清；不把场景标签或覆盖命中当作比较完成。
- 计划在后续 coverage/tests 阶段实现的功能覆盖组（仅规划，当前未实现、不声称达标）：miss_queue.handshake、alloc（含 slot 边界与全空回 0）、acquire（字段/背压/不重复/通道）、merge（命中/不命中/窗口/多口/port0 间接）、store（权限/单笔/全掩码/跨拍/第二笔）、amo_btot、refill（两拍/背压/不完整/replay）、refill_info（命中/负对照）、refill_error（单拍/OR/无数据）、finish（sink/背压/唯一）、reuse（共识释放/全空）、cmo（opcode/通道/ack-error/背压）、store_flag（basic/pipe_reg/multi）、residual（deferred/out-of-domain 仅记录不冒充通过）。
- 一致性自检规划（代码后续实现）：(1) 每个 design requirement 至少被 1 个 scenario 引用；(2) behavior_matrix 的 scenario 均存在且每个 scenario 至少 1 条 matrix 记录；(3) status 仅取合法枚举，gap/deferred/out-of-domain 必须有非空 reason；(4) active 场景在后续测试阶段必须有对应测试入口；(5) 新增行为族/结果域时同步矩阵、scenario、coverage 定义与该自检，不以自检 PASS 代替仿真。

## 6. 范围、残余与退出条件

| 残余/缺口 | 状态 | 缺什么与关闭条件 | 承接方 | 影响 |
|---|---|---|---|---|
| MQ-RESET、MQ-CANCEL（S-RESET-INFLIGHT、S-CANCEL-REQUEST） | deferred / gap | 独立复位生效沿、在途终态与 cancel 合法取消点合同；负责人提供后定义 expected | 接口负责人 | 复位/取消行为未证明 |
| MQ-RELEASE（S-RELEASE-SUBSET-COMBOS、AMO-VS-NONAMO） | deferred / gap | 文档三者齐全 vs RTL 按类型标志冲突；负责人澄清 AMO/非 AMO 条件 | 接口负责人 | 释放最小条件与提前释放判断未证明 |
| S-ALLOC-LOWEST-AFTER-FREE | deferred / gap | 依赖释放合同确认后补定向比较 | 接口负责人→实现阶段 | 释放后槽位最低优先未验证 |
| MQ-PROBE-REPLACE | deferred / gap | 阻塞条件（末拍 vs w_grantfirst）与 pipe_reg 覆盖合同 | 接口负责人 | probe/replace 阻塞未证明 |
| MQ-STORE-BLOCK | deferred / gap | store_block 接口语义/alias/pipe_reg 合同 | 接口负责人 | store_block 阻塞未证明 |
| MQ-FULL | deferred / gap | io_full 精确定义/是否含 pipe_reg | 接口负责人 | 容量满边界未证明 |
| MQ-WBQ-BLOCK | deferred / gap | WBQ 阻塞合法产生条件与语义 | 接口负责人/上层 | 该阻塞项不作必验通过范围 |
| MQ-OCCUPY、MQ-OOS-IDLE | out-of-domain | BtoT occupy_fail 归 DCache 顶层；旁路 producer 合同待确认 | DCache 顶层/后续配置 | 不纳入本层通过范围 |
| OBS-RESP0、OBS-MERGED | gap | 无 io_resp_0/merged；需补充导出、上层承接或证明间接判据区分力 | DCache 顶层/接口负责人 | port0 合并/分配逐笔直接核对受限 |
| OBS-STORE-FLAG pipe_reg 范围 | gap（差异对照） | 确认是否计 pipe_reg；当前仅 inferred | 接口负责人 | 标志转换拍位可能差异 |
| prefetch/l2_hint/refill_latency 非零/w_l2hint | out-of-domain | producer 合同与独立依据缺失 | DCache 顶层/后续配置 | 不得用作本层 PASS 依据 |
| MQ-STORE-MERGE-DATA-PENDING | active 严格 expected | 独立 64B 模型复现；若失败保留真实 FAIL 并归档，不掩盖 | 实现/测试阶段 | 数据正确性高风险路径 |

退出说明：本阶段只细化验证规格，不构建、不运行 DUT，不填写未执行的 pass/fail；所有 basis 保持 inferred/open，未写 confirmed，不声称任何场景已通过。报告交付与硬件验收口径仍为 open（见设计规格 6.1）；后续实现与执行阶段须按本文件 active 场景实现测试并保留真实结果，deferred/out-of-domain 与观察盲区进入残余并保持 INCOMPLETE，直至有独立依据关闭。


## 7. 基础 API 最小合法事务与独立判据（事务 API 实现阶段）

本阶段只定义并实现事务 API、最小合法事务与独立 expected，不执行完整功能模板，也不填写未执行的 pass/fail。阶段 10/11 的独立参考模型为可选/关闭配置；即使关闭参考模型阶段，以下固定答案/性质仍作为后续基础 API 测试的独立 expected 来源，不从 DUT 输出生成，也不照抄 RTL。

### 7.1 最小合法事务（输入域）

- 事务类型：`QueryRequest`，来自 LoadPipe 角色口 `port=1` 的合法 load miss。固定字段：`source=0 (load)`、`cmd=0`、`addr=0x1000`（64B 块对齐）、`vaddr=0x1000`、`vaddrAlias=0`、`vaddrSet=0`、`req_coh_state=0`、`request_id=7`、`isBtoT=0`、`occupy_way=0`、`cancel=0`、`isSpecMiss=0`；port 0 专属的 store/AMO/prefetch 字段不出现且按 0 处理。
- 合法域校验：必填字段 `port/source/cmd/addr/vaddr` 缺失即拒绝；未知字段拒绝；`port` 仅 0..3、`source` 主路径仅 `{0,1,2}`（prefetch≥3 出域）、`addr` 必须 64B 块对齐、各字段位宽越界拒绝；port 1..3 出现 port 0 专属字段（即使值为 0）由 `QueryRequest.from_mapping` 拒绝，port 0 的 `isSpecMiss` 必须为 0。构造器不读取 DUT 输出、不用默认零掩盖未知字段。
- 未确认输入编码：`cmd` 的具体操作码集合、`req_coh_state` 到 TileLink grow permissions `param` 的映射、`user_reqSource` 常量缺少独立文档（`document_mode=derive`，全部 inferred/open），因此只做位宽/合法边界校验，不在基础 API 判据中伪造精确值，也不把从 DUT 观察到的值回填为 expected。
- 事务四阶段语义（由 `ut_project/env/runtime.py` 提供，测试只调用事务 API，不直接读写物理引脚，也不在 Execution 内额外 Step）：
  1. 请求发射：`offer`/`emit` 驱动 `io_queryMQ_<port>_req_valid` 与 `req_bits_*`；驱动返回或排队意图不是接受。
  2. 被接受：仅在 `req_valid && ready` 的 clock 上升沿返回 `QueryAccept`（`uid` 标识本次 offer），同沿采样 port 1..3 的 `io_resp_<n>_handled/id`；port 0 无 `io_resp_0`，对应字段保持 `None`，不伪造读取；`require_accept=False` 的有界超时记录 rejected 并返回 `None`。
  3. 响应完成：`wait_response`/`wait_acquire` 返回首个 L2 Acquire 握手事件；`wait_install`、`wait_finish`、`wait_refill_info` 分别返回安装、Finish、refill_info 事件；接受与响应完成分开记账。
  4. 结束义务：`pending_obligations` 查看未结清义务，`finish`/`end` 在有限周期等待既有义务并核对静默窗口；不自动补响应、不 reset 清债。

### 7.2 独立 expected（固定答案/性质）

| 观察点 | 独立 expected（不读 DUT 输出生成） | 依据与状态 |
|---|---|---|
| port 1 接受沿 | `ready=1` 接受；`io_resp_1_handled=1`、`io_resp_1_id=0`（空队列最低空闲槽位） | 独立空闲位图/最低位优先规则（MQ-FP-001 inferred）；port 0 的 id 仅经 Acquire source/miss_id 间接观察 |
| L2 Acquire 首个响应 | 恰好一次握手；通道 `(addr[6])`（本例 0）；`opcode=6 (AcquireBlock)`；`size=6`；`address=0x1000`；`source=0`；`user_alias=vaddrAlias`；`user_vaddr=vaddr[49:6]`（本例 `0x40`） | 输入请求历史 + MQ-FP-001/MQ-FP-009 字段映射（inferred）；由 `expected_acquire_fields` 提供固定答案 |
| 无重复响应 | 同一 source 未释放前不再出现 Acquire `valid&&ready`；有界窗口内无第二次 Acquire | 每 id Acquire 计数性质（MQ-ACQUIRE inferred） |
| Grant/Finish | 两拍合法 GrantData（`opcode=5`、`size=6`、`source=0`、`sink=5`）；每笔 grant 后在通道 0 恰好一次 Finish 且 `bits_sink=5` | Grant sink/通道映射（MQ-FP-005 inferred）；由 `expected_finish_fields` 提供固定答案 |
| MainPipe 安装 | 两拍完成前不安装；末拍后恰好一次安装，`miss_id=0` 且 `addr/vaddr/cmd/source/request_id` 等字段等于输入请求 | 独立请求历史 + MQ-FP-004 字段透传（inferred）；由 `expected_install_fields` 提供固定答案 |
| refill_info | s2 命中同一 `miss_id=0` 且已到末拍时 `valid=1`；`store_mask` 64-bit 全 1；`error_tl_denied=0`、`error_tl_corrupt=0`；`refill_latency=0` | 独立 OR 累积与 MQ-FP-004（inferred） |
| 结束义务 | checker `pending_obligations()=={}`；静默窗口内无额外事务事件；已接受/响应计数与输入历史一致 | 逐身份义务与完成性质 |

### 7.3 实现位置与后续使用

- `ut_project/env/transactions.py`：合法域构造器、`from_mapping` 严格字段校验、`make_minimal_load_request` 与 `expected_acquire_fields` / `expected_install_fields` / `expected_finish_fields`（仅依赖输入请求与文档规则）。
- `ut_project/env/runtime.py`：`offer`/`emit`、`accept`、`wait_response`/`response`、`pending_obligations`/`finish`/`end` 及既有响应/完成等待 API。
- `ut_project/env/checker.py`：沿用输入历史比较与逐 uid 义务；补充 Acquire 字段位宽/合法域检查，未把 DUT 输出作为 expected 来源。
- 后续 `12-basic_api_functional_test` 用 `@pytest.mark.api` 与对应 S-* 场景调用上述 API；本阶段不运行未实现的全量功能模板，也不宣称任何功能场景已通过。
