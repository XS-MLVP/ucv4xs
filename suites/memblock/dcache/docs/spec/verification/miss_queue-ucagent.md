
# MissQueue 验证规格

本规格把 `docs/spec/design/MissQueue.md` 的 7 个行为组、16 条要求与 16 个检查点展开为硬件事务场景和结果矩阵。场景只声明待执行关联，不填 PASS/FAIL；实际运行、nodeid、覆盖与残余在后续 `docs/reviews/` 或交付报告给出。单元环境代驱 MainPipe/LoadPipe/Sbuffer/L2 等上游或下游时只描述接口角色，不把上层整机时序当成本层行为。合法输入域遵循设计规格接口约束：store/AMO/整行覆盖字段只从 `queryMQ_0` 构造，端口 1..3 按 load/prefetch 合法字段构造，除非接口负责人确认其他生产者合法域。

## 行为划分与等价类

按事务族 × 响应结果域划分。以下差异可独立出错，矩阵分行保留：分配顺序与 Acquire 字段、合并接受/窗口关闭/alias 拒绝、多口合并记账、store 合并字节账本（已知缺陷保留真实 FAIL）、部分/整行 store 权限、两拍拼接/安装/refill_info、denied/corrupt 单拍与跨拍累积、Finish sink 与通道、释放条件/槽位复用、满状态标志与拒绝、store 占用标志、probe/replace 阻塞时机、wbq 反压、store_block 匹配、CMO 三 opcode/通道/响应结果域。

| 行为族 × 结果域 | 合法前提与历史 | 合并或拆分依据 | 正确与错误可观察差异 | oracle 与判定位置 | 状态 |
|---|---|---|---|---|---|
| 分配正常完成 / misstrack 缺口 | 复位后空闲，合法 queryMQ 请求，wbq 未反压 | 每笔分配与唯一 Acquire 独立；缺失端口不冒充已验证 | A 通道 opcode/size/address/source/alias/vaddr 与分配 id 可区分错配、重复或遗漏；misstrack_alloc 无端口 | 独立请求历史与槽表，CK-ALLOC；misstrack 行记 gap | active / gap |
| 合并窗口与拒绝 | 已有未完成 entry，首 beat 前后、alias 同异 | 接受、窗口关闭拒绝、alias 拒绝、多口记账可分别出错 | handled/id、新增 entry 与新增 Acquire 计数可区分误合并/误拒绝/重复分配 | 独立占用表与首 beat 计数，CK-MERGE | active |
| store 合并字节 | 同一块两笔部分 store，第二笔首 beat 前合并 | 字节账本与单口/多口记账独立；已知缺陷保留真实差异 | 完整 64B 行与期望字节逐字节比较，0x01AA/0x00AA 与 0xBBAA 可区分 | 独立字节合并模型，CK-STORE-MERGE | active |
| store 权限与数据 | 部分 store、整行覆盖、全 1 mask，返回 L2 背景行 | 权限选择、字节合并、全 1 覆盖可分别出错 | opcode/param 与 AcquireBlock/AcquirePerm 对照；refill 字节与 L2 背景/0 值对照 | 独立权限表与字节模型，CK-STORE | active |
| AMO/BtoT 字段透传 | queryMQ_0 合法 AMO 或 isBtoT 请求到安装 | 字段透传与上层 AMO 执行分离；BtoT occupy_way 独立 | main_pipe_req 的 cmd/amo 字段/word_idx/occupy_way 可逐字段区分丢失或错配 | 提交请求记录，CK-AMO | active |
| refill 拼装、安装与错误 | 两拍 GrantData、s2 匹配、denied/corrupt 单拍或累积 | 拼行、安装字段、refill_info、错误累积可独立出错 | 512-bit 行、安装字段、store_mask 全 1、miss_param 与错误位逐项对照 | 独立拼行/错误累积/保存请求账本，CK-REFILL、CK-REFILL-ERR | active |
| Finish 与释放复用 | Acquire 后返回 grant，再提供 release 三条件 | Finish sink/通道与释放条件/复用可分项出错 | Finish 值/通道/次数可区分；释放前占用不复用、释放后最低空闲 id 复用 | grant sink 账本与独立占用表，CK-FINISH、CK-RELEASE | active |
| 状态标志与反压阻塞 | 占满 16 项、store 占用变化、wbq 反压、probe/replace/store_block 查询 | 标志、拒绝无副作用、阻塞地址/alias/时机独立 | io_full/mshr_store_empty/block/ready 与独立计数和集合可区分漏报误报 | 推断端口合同标注 inferred，CK-FULL、CK-STORE-FLAG、CK-BLOCK、CK-WBQ、CK-STORE-BLOCK | active，合同待确认 |
| CMO 映射与响应 | opcode 0/1/2、地址 bit6 0/1、ok/denied/corrupt CBOAck | 三 opcode、字段、通道、响应结果域与后续接受独立 | A 通道 opcode 12/13/14/size/source/address/通道与 io_cmo_resp 字段可逐项区分 | 独立 CMO 映射表与注入响应，CK-CMO | active |

## 观察、独立预期与完成义务

- 独立 oracle 来源表：分配、合并、store、refill、Finish、释放、阻塞、CMO 与 store 标志来自启动时提供且未变化的 `functional-points-miss-queue.md` 对应 MQ-FP 条款及据此推导的独立账本；`io_full`、`io_wbq_block_miss_req_*`、`io_store_block_block` 的数值行为为 inferred，expected 标明待确认，不冒充已签核合同。
- 身份和粒度：MSHR id 是 0..15 的物理槽身份，Aligned 64B 地址以块地址核对，store 数据按 512 bit/64 byte 粒度逐字节核对；vaddr 的低位与 alias 由独立地址函数计算，不从 DUT 返回值反推。
- 时序：Accept 沿为 queryMQ valid 且 ready；Acquire/Finish/refill 允许“同拍或下一拍/有限窗口”的合同窗口逐拍采样，超时上界不作为允许迟到依据；固定条件（首 beat 前后、释放三条件）按状态分点比较。
- 禁止副作用：被拒绝的合并、满状态第 17 笔、wbq 反压期间、未满足释放条件时均不得新增分配或 Acquire；所有场景完成后核对无未偿还的请求/安装/响应。
- 已知缺口：`io_misstrack_alloc_*` 在当前 RTL 缺失，按 OP-MISSTRACK 在 CK-ALLOC/CK-MERGE/CK-RELEASE 中保留 gap，不声明已验证；`refill_latency`、`miss_fail_cause_evict_btot` 与 MainPipe 重放反馈无独立合同，列为待确认残余，不设通过期望。
- 已知缺陷：`MQ-STORE-MERGE-DATA-PENDING` 在独立字节账本下预期第二笔字节进入 refill 行；若当前 RTL 复现旧观测则记录真实 FAIL，不修改 expected 掩盖。

```yaml
kind: verification
dut: MissQueue
behavior_matrix:
- id: M-ALLOC-FIELDS
  scenario: S-ALLOC-ACQUIRE
  checkpoint: CK-ALLOC
  outcome: 被接受请求分配最低空闲 id 并在有限窗口内发出字段匹配的唯一 Acquire
  status: planned
- id: M-ALLOC-SIDE-EFFECT
  scenario: S-ALLOC-ACQUIRE
  checkpoint: CK-ALLOC
  outcome: 多口入口无重复分配或未登记 Acquire，拒绝时无分配副作用
  status: planned
- id: M-ALLOC-MISSTRACK
  scenario: S-ALLOC-MISSTRACK
  checkpoint: CK-ALLOC
  outcome: 分配后一拍 io_misstrack_alloc_<port> 的 paddr/vaddr/mshr_id 输出
  status: gap
  reason: 当前 RTL 未导出 io_misstrack_alloc_*（设计规格 OP-MISSTRACK）；现有公开端口无法直接观察该合同，待接口迁移或负责人确认等价合法观察路径后补测。
- id: M-ALLOC-PRIORITY
  scenario: S-ALLOC-PRIORITY
  checkpoint: CK-ALLOC
  outcome: 连续分配与释放后新请求采用最低空闲槽位且无双重分配
  status: planned
- id: M-ALLOC-REUSE
  scenario: S-ALLOC-PRIORITY
  checkpoint: CK-ALLOC
  outcome: 释放槽位复用后再次发 Acquire 且 source 为复用后的新 id
  status: planned
- id: M-CHANNEL-ROUTE
  scenario: S-CHANNEL
  checkpoint: CK-CHANNEL
  outcome: 块地址 bit6 为 0/1 的请求分别只路由到 L2 通道 0/1 且地址与 source 保持
  status: planned
- id: M-CHANNEL-IDLE
  scenario: S-CHANNEL
  checkpoint: CK-CHANNEL
  outcome: 未选中的 L2 通道不出现该请求的未登记 Acquire
  status: planned
- id: M-MERGE-ACCEPT
  scenario: S-MERGE-WINDOW
  checkpoint: CK-MERGE
  outcome: 首 beat 前同块同 alias 请求被合并并返回同一 entry 的 handled/id
  status: planned
- id: M-MERGE-CLOSED
  scenario: S-MERGE-WINDOW
  checkpoint: CK-MERGE
  outcome: 首 beat 后同块请求 ready=0 拒绝且无新增分配或 Acquire
  status: planned
- id: M-MERGE-ALIAS
  scenario: S-MERGE-WINDOW
  checkpoint: CK-MERGE
  outcome: 同块但 vaddrAlias 不一致时拒绝且无副作用
  status: planned
- id: M-MERGE-MULTIPORT
  scenario: S-MERGE-MULTIPORT
  checkpoint: CK-MERGE
  outcome: 同拍多口同块请求各口独立返回指向唯一 entry 的 handled/id 且仅一次 Acquire
  status: planned
- id: M-STORE-MERGE-DATA
  scenario: S-STORE-MERGE
  checkpoint: CK-STORE-MERGE
  outcome: 第二笔合并 store 的字节进入 64B refill 行与 main_pipe_req 安装字段
  status: planned
- id: M-STORE-MERGE-COMPLETION
  scenario: S-STORE-MERGE
  checkpoint: CK-STORE-MERGE
  outcome: 第二笔受理后有限窗口内取得 refill_info，超时未出现计失败
  status: planned
- id: M-STORE-PARTIAL-PERM
  scenario: S-STORE-PERM
  checkpoint: CK-STORE
  outcome: 部分 store 发 AcquireBlock(NtoB) 且 opcode/param 正确
  status: planned
- id: M-STORE-FULL-PERM
  scenario: S-STORE-PERM
  checkpoint: CK-STORE
  outcome: 整行 store 或 full_overwrite 发 AcquirePerm(NtoT) 且 opcode/param 正确
  status: planned
- id: M-STORE-BYTE-MERGE
  scenario: S-STORE-DATA
  checkpoint: CK-STORE
  outcome: refill_info.store_data 按掩码逐字节合并 store 数据并保留 L2 背景字节
  status: planned
- id: M-STORE-MASK-ALL1
  scenario: S-STORE-DATA
  checkpoint: CK-STORE
  outcome: 全 1 store_mask 时整行取 store 数据且输出掩码正确
  status: planned
- id: M-AMO-FIELDS
  scenario: S-AMO
  checkpoint: CK-AMO
  outcome: AMO 的 cmd/amo_data/amo_mask/amo_cmp/word_idx 透传到 main_pipe_req
  status: planned
- id: M-AMO-BTOT
  scenario: S-AMO
  checkpoint: CK-AMO
  outcome: BtoT 请求的 occupy_way 透传到安装请求及 refill 选路字段
  status: planned
- id: M-REFILL-ASSEMBLE
  scenario: S-REFILL
  checkpoint: CK-REFILL
  outcome: 两笔 32B GrantData 按 beat 顺序拼成正确 512-bit 64B 行
  status: planned
- id: M-REFILL-INSTALL
  scenario: S-REFILL
  checkpoint: CK-REFILL
  outcome: 第二拍后 main_pipe_req 使用正确 miss_id 并携带保存请求的安装字段
  status: planned
- id: M-REFILL-INFO
  scenario: S-REFILL
  checkpoint: CK-REFILL
  outcome: s2 匹配时 refill_info 返回预期 store_data、全 1 store_mask、grant 权限 miss_param 与错误位
  status: planned
- id: M-REFILL-COMPLETION
  scenario: S-REFILL
  checkpoint: CK-REFILL
  outcome: 第二拍接受后有限窗口内出现安装与 s2 refill_info，超时计失败
  status: planned
- id: M-REFILL-ERR-DENIED
  scenario: S-REFILL-ERR
  checkpoint: CK-REFILL-ERR
  outcome: 单拍 denied 在 refill_info.error_tl_denied 上报
  status: planned
- id: M-REFILL-ERR-CORRUPT
  scenario: S-REFILL-ERR
  checkpoint: CK-REFILL-ERR
  outcome: 单拍 corrupt 在 refill_info.error_tl_corrupt 上报
  status: planned
- id: M-REFILL-ERR-ACCUM
  scenario: S-REFILL-ERR
  checkpoint: CK-REFILL-ERR
  outcome: 跨两拍 denied/corrupt 置位均累积保留到 refill_info
  status: planned
- id: M-FINISH-VALUE
  scenario: S-FINISH
  checkpoint: CK-FINISH
  outcome: Finish valid/sink 与收到 grant 的 sink 一致
  status: planned
- id: M-FINISH-ROUTE
  scenario: S-FINISH
  checkpoint: CK-FINISH
  outcome: Finish 只回发到对应 L2 通道且不重复或遗漏
  status: planned
- id: M-FINISH-COMPLETION
  scenario: S-FINISH
  checkpoint: CK-FINISH
  outcome: grant 接受后有限窗口内出现一次匹配 Finish，超时计失败
  status: planned
- id: M-RELEASE-CONDITION
  scenario: S-RELEASE
  checkpoint: CK-RELEASE
  outcome: Finish、ack_miss_queue、s3_refill_resp 同 miss_id 三条件未全满足前释放不复用槽位
  status: planned
- id: M-RELEASE-REUSE
  scenario: S-RELEASE
  checkpoint: CK-RELEASE
  outcome: 释放后槽位按最低空闲 id 立即复用并重新发 Acquire
  status: planned
- id: M-RELEASE-SLOT
  scenario: S-RELEASE
  checkpoint: CK-RELEASE
  outcome: 覆盖多槽位含 id0 与 id15 的释放复用且无越界
  status: planned
- id: M-FULL-FLAG
  scenario: S-FULL
  checkpoint: CK-FULL
  outcome: 空闲时 io_full=0，16 项全占时 io_full=1
  status: planned
- id: M-FULL-REJECT
  scenario: S-FULL
  checkpoint: CK-FULL
  outcome: 满状态第 17 笔请求 ready 拒绝且无 Acquire/分配副作用
  status: planned
- id: M-STORE-FLAG-CLEAR
  scenario: S-STORE-FLAG
  checkpoint: CK-STORE-FLAG
  outcome: 存在 store miss 时 io_mshr_store_empty 变为 0，普通 load miss 不清零
  status: planned
- id: M-STORE-FLAG-RESTORE
  scenario: S-STORE-FLAG
  checkpoint: CK-STORE-FLAG
  outcome: 无 store miss 时及 store miss 释放后 io_mshr_store_empty=1
  status: planned
- id: M-BLOCK-MATCH
  scenario: S-BLOCK
  checkpoint: CK-BLOCK
  outcome: 最后 beat 后同块同 alias 的 probe/replace 输出 block=1
  status: planned
- id: M-BLOCK-MISMATCH
  scenario: S-BLOCK
  checkpoint: CK-BLOCK
  outcome: 异块或 alias 不一致的 probe/replace 输出 block=0
  status: planned
- id: M-BLOCK-EARLY
  scenario: S-BLOCK
  checkpoint: CK-BLOCK
  outcome: refill 最后 beat 前同块 probe/replace 不误阻塞
  status: planned
- id: M-WBQ-BLOCK
  scenario: S-WBQ
  checkpoint: CK-WBQ
  outcome: wbq_block_miss_req 置位端口 ready=0 且无 Acquire/分配副作用
  status: planned
- id: M-WBQ-RELEASE
  scenario: S-WBQ
  checkpoint: CK-WBQ
  outcome: 清除 wbq 反压后同一请求有限窗口内可接受并分配发 Acquire
  status: planned
- id: M-WBQ-OTHER
  scenario: S-WBQ
  checkpoint: CK-WBQ
  outcome: 未反压的其他 queryMQ 口按自身条件正常接受
  status: planned
- id: M-STORE-BLOCK-MATCH
  scenario: S-STORE-BLOCK
  checkpoint: CK-STORE-BLOCK
  outcome: valid 且存在同块 in-flight entry 时 store_block=1
  status: planned
- id: M-STORE-BLOCK-NOMATCH
  scenario: S-STORE-BLOCK
  checkpoint: CK-STORE-BLOCK
  outcome: 异块或无匹配 entry 时 store_block=0
  status: planned
- id: M-STORE-BLOCK-VALID0
  scenario: S-STORE-BLOCK
  checkpoint: CK-STORE-BLOCK
  outcome: store_block_req_valid=0 时 store_block=0
  status: planned
- id: M-CMO-CLEAN
  scenario: S-CMO
  checkpoint: CK-CMO
  outcome: cbo.clean opcode 0 映射 A 通道 opcode 12
  status: planned
- id: M-CMO-FLUSH
  scenario: S-CMO
  checkpoint: CK-CMO
  outcome: cbo.flush opcode 1 映射 A 通道 opcode 13
  status: planned
- id: M-CMO-INVAL
  scenario: S-CMO
  checkpoint: CK-CMO
  outcome: cbo.inval opcode 2 映射 A 通道 opcode 14
  status: planned
- id: M-CMO-FIELDS
  scenario: S-CMO
  checkpoint: CK-CMO
  outcome: CMO 请求 size=6、source=17 且地址保持块对齐
  status: planned
- id: M-CMO-CHANNEL
  scenario: S-CMO
  checkpoint: CK-CMO
  outcome: CMO 按 address bit6 选择 A 通道 0/1
  status: planned
- id: M-CMO-RESP-OK
  scenario: S-CMO
  checkpoint: CK-CMO
  outcome: CBOAck 正常响应在 io_cmo_resp 回传且 denied/corrupt 为 0
  status: planned
- id: M-CMO-RESP-DENIED
  scenario: S-CMO
  checkpoint: CK-CMO
  outcome: CBOAck denied 在 io_cmo_resp.denied 回传
  status: planned
- id: M-CMO-RESP-CORRUPT
  scenario: S-CMO
  checkpoint: CK-CMO
  outcome: CBOAck corrupt 在 io_cmo_resp.corrupt 回传
  status: planned
- id: M-CMO-NEXT
  scenario: S-CMO
  checkpoint: CK-CMO
  outcome: 响应后可接受下一笔 CMO 并再次正确映射
  status: planned
scenarios:
- id: S-ALLOC-ACQUIRE
  requirement: MQ-ALLOC
  stimulus: 复位释放且对应 wbq 反压为 0；单元环境代驱 MainPipe/LoadPipe，在 queryMQ_0 提交合法 load miss（cmd/addr/vaddr/vaddrAlias/source 非零且块未在途），ready=1
    上升沿握手；同拍或下一拍让对应 L2 通道 ready 接受 Acquire；并在 queryMQ_1..3 分别提交合法 load 请求检查多口入口。
  expected: 每个被接受请求恰好分配最低空闲 MSHR id，并在同拍或下一拍向地址对应 L2 通道发出一次 Acquire；opcode 为 AcquireBlock(6)、size=6、address 为 64B 块地址、source
    为分配 id、user.alias 与 get_alias(vaddr) 独立计算值一致、user.vaddr 为 vaddr[49:6]；各口无重复分配或未登记 Acquire，拒绝时不分配。当前 RTL 无 io_misstrack_alloc
    端口，不为其生成通过结论。
  oracle: 提供文档 functional-points-miss-queue.md MQ-FP-001；独立请求历史、MSHR 槽表和 vaddr 位段函数，不读取 DUT 内部状态作为答案。
  completion: 每次接受后在有限窗口内观察到该请求的唯一 Acquire 并逐字段比较；窗口耗尽计失败；同时核对无非预期分配或 Acquire，缺口单独保留。
  status: active
- id: S-ALLOC-PRIORITY
  requirement: MQ-ALLOC
  stimulus: 复位后依次分配多个合法 miss 占据 id0、id1 等槽位，释放较低槽位后提交新请求；另做同拍多口不同块请求。所有前态由本层公开端口和独立占用表构造。
  expected: 新请求始终取得当前最低空闲 MSHR id，已占槽不被重复分配；释放后的低槽位可被后续请求优先复用并在 A 通道以对应 id 发 Acquire。
  oracle: MQ-FP-001 低位优先规则与独立 16 槽占用位图模型。
  completion: 逐笔对账分配 id 与占用位图，并确认每笔仅关联一次 Acquire；有限窗口内完成。
  status: active
- id: S-CHANNEL
  requirement: MQ-CHANNEL
  stimulus: 分别向 queryMQ_0 提交块地址 bit6 为 0 和 bit6 为 1 的合法 load miss，让目标 L2 通道可接受，同时监视另一通道。
  expected: bit6=0 只向 io_mem_acquire_0 发出 Acquire，bit6=1 只向 io_mem_acquire_1 发出 Acquire；address 保持块对齐，source 保持该 entry 的 MSHR
    id，另一通道不出现该请求的 Acquire。
  oracle: 提供文档 MQ-FP-009 与独立地址 bit6 选路函数。
  completion: 每笔请求在有限窗口内在目标通道取得一次匹配 Acquire，并确认另一通道无未登记请求。
  status: active
- id: S-MERGE-WINDOW
  requirement: MQ-MERGE
  stimulus: 已有合法未完成 entry 时，在首个 GrantData beat 之前提交同块同 vaddrAlias 请求；在首拍已被接受后再提交同块同 alias 请求；另提交同块不同 alias 请求。
  expected: 首拍前同块同 alias 请求被合并，ready 接受且 resp.handled=1、resp.id 指向已有 entry，不新增分配或 Acquire；首拍后或 alias 不一致时 ready=0 拒绝，且不产生任何新分配、Acquire
    或 payload 副作用。
  oracle: 提供文档 MQ-FP-002 合并窗口规则与独立 MSHR 占用表、首拍计数账本。
  completion: 在受理或拒绝沿及之后有限窗口逐笔比较 handled/id、占用表与 Acquire 历史，确认拒绝请求无副作用。
  status: active
- id: S-MERGE-MULTIPORT
  requirement: MQ-MERGE
  stimulus: 已存在某块 entry 时，同一拍在多个 queryMQ 口（至少覆盖 port0 与一个非 0 口）提交同块同 alias 合法请求，各口 ready 独立。
  expected: 各口独立判定并返回 handled=1 且 id 指向同一已有 entry，不分配新 entry，也不重发 Acquire；未接受口按自身 ready 合同处理且无副作用。
  oracle: 提供文档 MQ-FP-002 多口并行合并条款与独立 entry 身份/计数账本。
  completion: 在该拍及以后有限窗口核对该拍各口 resp、唯一 entry 计数与 Acquire 计数。
  status: active
- id: S-STORE-MERGE
  requirement: MQ-STORE-MERGE
  stimulus: 从 queryMQ_0 对同一未驻留 64B 块先发部分 store 写 byte0=0xAA，在首拍前再发第二笔部分 store 写 byte1=0xBB 并被合并；随后返回两拍 32B GrantData 并报告匹配
    s2_valid。
  expected: 第二笔 store 被合并受理后其 store_data/store_mask 必须合入 refill_and_store_data；以独立字节账本计算的 64B 行低 16 位应为 0xBBAA，main_pipe_req
    安装字段与保存请求一致。当前基线若复现已知缺陷，可能观察到 0x01AA 或 0x00AA；该真实 FAIL 必须保留，不修改期望。
  oracle: 提供文档 MQ-FP-002 与独立按字节 store 掩码账本，由 L2 背景数据和两笔 store 输入独立合并；历史 0x01AA/0x00AA 仅作缺陷定位，不是正确期望。
  completion: 第二笔受理后有限窗口内必须取得 refill_info 与 main_pipe_req 并完成逐字节/逐字段比较；窗口内无 refill_info 计失败。
  status: active
- id: S-STORE-PERM
  requirement: MQ-STORE
  stimulus: 从 queryMQ_0 分别提交部分写 store miss（非全 1 mask 且 full_overwrite=0）和整行覆盖 store miss（full_overwrite=1 或全 1 mask），观察 A
    通道 Acquire。
  expected: 部分 store 发 AcquireBlock(6)/NtoB 权限；整行 store 发 AcquirePerm(7)/NtoT 权限；opcode/param 与独立权限函数一致，仅一笔对应 Acquire。
  oracle: MQ-FP-003 权限规则与独立权限映射表。
  completion: 每个请求接受后在有限窗口内取得对应 Acquire 并比较 opcode/param，核对不重复。
  status: active
- id: S-STORE-DATA
  requirement: MQ-STORE
  stimulus: 提交若干部分 store（覆盖不同掩码与边界字节 0、31、63）和全 1 store_mask 的整行 store，返回含非零背景字节的 L2 64B 行并触发 refill/s2 匹配。
  expected: refill_info.store_data 与独立字节账本逐字节一致，未写字节保留 L2 数据；全 1 mask 时 64B 行全部取 store 数据；store_mask 与保存请求一致，main_pipe_req
    安装字段正确。
  oracle: MQ-FP-003 与独立 64B 掩码合并模型。
  completion: 有限窗口内取得 refill_info 与 main_pipe_req 并完成 512-bit 逐字节及字段比较，缺失计失败。
  status: active
- id: S-AMO
  requirement: MQ-AMO
  stimulus: 从 queryMQ_0 提交合法 AMO miss（不同且非零的 cmd、amo_data、amo_mask、amo_cmp、word_idx），以及 isBtoT=1 且带指定 occupy_way 的请求；返回 GrantData
    后触发 MainPipe 安装接口。
  expected: io_main_pipe_req 的 cmd、amo_data、amo_mask、amo_cmp、word_idx 与提交输入逐字段一致；isBtoT 请求的 occupy_way 透传到 main_pipe_req 及
    refill 选路相关字段；AMO 算术结果不在本层比较。
  oracle: MQ-FP-003 与提交时独立请求记录；AMO 运算执行由 MainPipe 承接。
  completion: 安装请求有效时完成保存字段逐项比较并确认 miss_id 归属正确。
  status: active
- id: S-REFILL
  requirement: MQ-REFILL
  stimulus: 为已分配 entry 的对应 L2 通道依次返回两笔不同 32B GrantData（opcode=5、size=6，payload 可区分），第二拍后监视 main_pipe_req；随后以下游 MainPipe 角色用相同
    miss_id 拉高 s2_valid 并监视 refill_info。
  expected: 两笔 beat 按顺序拼成正确 512-bit 64B 行；第二拍后 main_pipe_req 以该 entry 的 miss_id 发起安装并携带保存请求的 cmd/addr/vaddr/source/store_data/store_mask/occupy_way；s2
    匹配时 refill_info 返回该行 store_data、全 1 store_mask、对应 grant 权限的 miss_param 与错误位。
  oracle: MQ-FP-004 与独立两拍拼接模型、保存请求账本；不读取 DUT 内部 entry 数据作为期望。
  completion: 第二拍接受后有限窗口内出现安装请求，s2 匹配时出现 refill_info，逐字段比较；任一超时未出现计失败。
  status: active
- id: S-REFILL-ERR
  requirement: MQ-REFILL-ERR
  stimulus: 向合法 entry 分别返回单拍 denied、单拍 corrupt，以及两拍累积（首拍 denied、次拍 corrupt）的 GrantData，并正常完成行拼装与 s2 匹配。
  expected: denied/corrupt 在 entry 内按拍累积，refill_info.error_tl_denied/error_tl_corrupt 为所有已收拍位置位的累积结果；单拍置位保留，两拍累积时两标志均上报，数据字段仍与独立拼行一致。
  oracle: MQ-FP-005 与独立逐拍错误累积账本。
  completion: 每种注入在有限窗口内取得一次 refill_info 并比较错误位与数据，缺失计失败。
  status: active
- id: S-FINISH
  requirement: MQ-FINISH
  stimulus: 对已发 Acquire 的 entry 在对应 L2 通道返回带非零且可区分 sink 的 Grant/GrantData；同时监视两个通道的 io_mem_finish。
  expected: grant 接受后有限窗口内对应通道 io_mem_finish_<ch> 回发一次 valid/sink 等于该 grant sink 的 Finish；不丢失、不重复、不错发到另一通道。
  oracle: MQ-FP-005 与注入 grant sink 的独立账本。
  completion: 有限窗口内观察到匹配 sink 的一次 Finish，并确认另一通道无该 Finish。
  status: active
- id: S-RELEASE
  requirement: MQ-RELEASE
  stimulus: 完成 refill 安装后，按组合依次提供 Finish、main_pipe_resp ack_miss_queue、s3_refill_resp/s3_valid 与匹配 s3_miss_id：先缺一条件观察，再补全释放并提交新
    miss 复用槽位；再覆盖多个槽位（含 id0 与 id15）的释放与复用。
  expected: Finish 已回、ack_miss_queue 有效且 s3_refill_resp 命中同一 miss_id 三条件未全满足前 entry 不释放，新 miss 不复用该槽；全部满足后槽位释放，后续 miss 按最低空闲顺序立即重新分配并再次正常发
    Acquire。
  oracle: MQ-FP-006 与独立占用表、释放条件账本；不读内部 valid 作为答案。
  completion: 每步在有限窗口核对新请求 id、占用表与 Acquire；条件缺失时不得复用，满足后有限窗口内必须可复用。
  status: active
- id: S-FULL
  requirement: MQ-FULL
  stimulus: 从复位后按合法顺序提交并接受 miss 直至 16 项全占用，每步观察 io_full；满状态再提交第 17 笔合法 miss 并保持数拍，随后释放一个 entry 再提交新请求。
  expected: 存在空闲 entry 时 io_full=0；16 项全占时 io_full=1 且第 17 笔在 ready 上被拒绝、无 Acquire/分配副作用；释放后有空闲时新请求可被接受（inferred 候选语义待接口确认）。
  oracle: MQ-FULL inferred 候选行为与独立 16 槽计数模型；未签核前不冒充 confirmed 合同。
  completion: 每步比较 io_full 与独立占用计数，确认满状态拒绝无副作用，释放后新请求有限窗口内可接受。
  status: active
- id: S-STORE-FLAG
  requirement: MQ-STORE-FLAG
  stimulus: 复位后先观察无 store 状态，再提交并完成非 store load miss，再提交 store miss 并完成 refill 与释放，随后观察标志恢复。
  expected: 无 store miss entry 时 io_mshr_store_empty=1；存在 store miss entry 时变 0；普通 load miss 不使其清零；该 store miss 释放后恢复为 1。
  oracle: MQ-FP-010 与独立 store 占用计数账本。
  completion: 每个状态阶段在变化后的有限窗口比较标志值，核对释放后恢复与每笔 store 计数一致。
  status: active
- id: S-BLOCK
  requirement: MQ-BLOCK
  stimulus: 对 in-flight entry 在 refill 首拍前及最后一个 beat 后，分别用同块同 alias、异块、同块异 alias 的 probe 与 replace 请求查询 io_probe_block/io_replace_block。
  expected: entry 有效且已完成最后一个 beat 时，同块同 alias 的 probe/replace 输出 1，异块或 alias 不一致输出 0；最后 beat 之前同块请求不阻塞输出 0。
  oracle: MQ-FP-007 与独立在途块/beat 状态表。
  completion: 每个状态点有限窗口内比较 probe/replace 两个输出，覆盖地址/alias 关系与 beat 前后。
  status: active
- id: S-WBQ
  requirement: MQ-WBQ
  stimulus: 对指定 queryMQ 口置 io_wbq_block_miss_req_<port>=1 并提交合法请求，保持数拍后清零并重试同一请求；同时在另一未反压口提交合法请求。
  expected: 被反压口在反压期间 ready=0、不接受且无 Acquire/分配副作用；解除后同一请求可正常分配并发 Acquire；未反压口按自身条件正常接受（逐口与到达时机语义 inferred 待确认）。
  oracle: MQ-WBQ inferred 候选行为与独立反压/占用账本。
  completion: 反压期间核对 ready 与无副作用，解除后有限窗口核对接受与 Acquire，其他口按独立请求记录比较。
  status: active
- id: S-STORE-BLOCK
  requirement: MQ-STORE-BLOCK
  stimulus: 存在同块 in-flight entry 时分别以同块地址、异块地址及 valid=0 查询 io_store_block_req/io_store_block_block；也在无匹配块 entry 时查询。
  expected: req_valid=1 且存在同块 in-flight entry 时 io_store_block_block=1；异块、无匹配 entry 或 valid=0 时输出 0（inferred 待确认）。
  oracle: MQ-STORE-BLOCK inferred 候选行为与独立在途块集合。
  completion: 每次查询在有限窗口比较 block 输出，覆盖匹配、不匹配与无效请求。
  status: active
- id: S-CMO
  requirement: MQ-CMO
  stimulus: 在 io_cmo_req 分别提交 opcode=0/1/2 的合法 CMO（地址 bit6=0 与 1 均覆盖），对每条产生的 CBOAck 以 D 通道角色注入正常、denied、corrupt 响应；每次响应握手机后提交下一笔
    CMO。
  expected: opcode 0/1/2 分别映射 A 通道 opcode 12/13/14，size=6，source=17，address 保持块地址并按 bit6 选通道 0/1；CBOAck denied/corrupt 在 io_cmo_resp
    回传并与注入对应，响应后可接受下一笔 CMO 并再次正确映射。
  oracle: MQ-FP-008 与独立 CMO 映射表、D 响应注入账本。
  completion: 每笔 CMO 在有限窗口内观察到对应 A 请求字段与 io_cmo_resp；响应后下一笔 CMO 有限窗口内可接受并核对字段。
  status: active
- id: S-ALLOC-MISSTRACK
  requirement: MQ-ALLOC
  stimulus: 分配后一拍读取 io_misstrack_alloc_<port> 的 paddr/vaddr/mshr_id；当前 RTL 未导出该端口，待接口迁移或 owner 给出等价合法观察路径后执行。
  expected: 按提供合同 MQ-FP-001，分配后一拍输出请求的 paddr/vaddr/mshr_id；当前无公开观察端口，不能定义通过期望。
  oracle: 提供文档 functional-points-miss-queue.md MQ-FP-001 与设计规格 OP-MISSTRACK；当前受验 RTL 端口形状冲突。
  completion: 取得含 io_misstrack_alloc_* 的 RTL 或 owner 确认的等价合法观察路径后，补要求、场景与独立比较并复跑；在此之前保持 deferred，不声明已验证。
  status: deferred
  reason: 当前 RTL 未导出 io_misstrack_alloc_*，公开端口无法直接观察该合同；属接口/观察缺口，待接口迁移或负责人确认。
```
