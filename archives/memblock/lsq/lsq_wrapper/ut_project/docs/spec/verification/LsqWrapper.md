
# LsqWrapper 验证规格

## 1. 范围、依据与资料状态

本验证规格把 ut_project/docs/spec/design/LsqWrapper.md 的 7 个功能组 FG、20 条功能点 FC 和 20 个检查点 CK 展开为可执行场景与结果矩阵。本阶段只做规格规划，不运行 DUT，不填写尚未执行的 PASS 或 FAIL；实际运行结果由后续同轮 RunToffee 在 docs/reviews/ 或交付报告中引用 run 与 nodeid 给出。

本次资料模式为 derive。启动盘点结果为 documents={}，没有登记的独立规格文档，因此全部 oracle 来源都是实际 RTL 与设计规格中的 inferred 条目；FC-RESET 与 FC-PERF 为 open。任何 inferred/open 结论在取得设计 owner 独立资料并重启盘点前都保持未证明。端口裁剪与观察缺口见设计规格 2.4 的 OP-01 到 OP-10。

本规格只使用 DUT 公开端口的硬件事务描述。单元测试代驱的上游只说明其接口角色，例如 dispatch/LsqEnqCtrl 在 io_enq_* 端口送请求、NewLoadUnit 在 io_ldu_* 端口送查询与 ldin、NewStoreUnit 在 io_sta_*/io_std_* 端口送地址与数据；不把上游整机行为当作本层观察，也不以测试 API 名代替端口信号。

## 2. 行为划分与结果域

按行为族与响应结果域划分如下。每格列出对应场景 ID 和计划状态；planned 表示已安排场景但尚未执行，gap 表示独立判据或观察不足。完整逐格处置见 behavior_matrix。

| 行为族 | 正常完成 | 背压/时序边界 | 无效/错误/裁剪 | 取消/恢复/复位 |
|---|---|---|---|---|
| FG-ALLOC | SC-ENQ-GATE-LOAD、SC-ENQ-GATE-STORE、SC-ALLOC-STATUS-PTR（planned） | SC-ENQ-GATE-MULTILANE、SC-ALLOC-STATUS-MMIOBUSY（planned） | SC-ENQ-GATE-MASK（planned）、SC-ENQ-GATE-DUAL（gap）、SC-ALLOC-STATUS-CAPACITY（gap）、SC-ALLOC-STATUS-UNEXPORTED（gap） | SC-ALLOC-STATUS-PTR 恢复指针一致性（planned） |
| FG-LOAD | SC-RAW-QUERY-CONFLICT、SC-RAW-QUERY-NOCONFLICT、SC-RAR-QUERY-NUKE、SC-RAR-QUERY-CONTROL、SC-LDIN-SINGLE、SC-REPLAY-HANDSHAKE、SC-FORWARD-HIT、SC-FORWARD-MISS、SC-BYPASS-NC、SC-BYPASS-MMIO、SC-LRQ-ALLOC-SINGLE（planned） | SC-RAW-QUERY-REVOKE、SC-RAR-QUERY-REVOKE、SC-REPLAY-BACKPRESSURE、SC-REPLAY-MULTILANE、SC-FORWARD-KILL、SC-BYPASS-MULTILANE、SC-LRQ-ALLOC-MULTI、SC-LRQ-CREDIT-BOUNDARY（planned） | SC-LDIN-REPINFO、SC-FORWARD-INVALID（planned）；RAW-RESP、LDIN 裁剪、REPLAY 保持与裁剪、FORWARD invalid 分类与裁剪、BYPASS 相位与错误映射、LRQ borrow（gap） | SC-RAW-QUERY-REVOKE、SC-RAR-QUERY-REVOKE、SC-FORWARD-KILL（planned） |
| FG-STORE | SC-STA-BASIC、SC-STD-BASIC、SC-SBUF-HANDSHAKE、SC-MDP-TRIGGER（planned） | SC-STA-S2-PAIR、SC-STA-UQ、SC-STD-MULTILANE、SC-STD-IDENTITY、SC-SBUF-MULTI、SC-SBUF-FLUSH（planned） | SC-MDP-NOCONFLICT（planned）；SBUF flush 合同与裁剪、MDP 裁剪与触发规则（gap） | SC-SBUF-FLUSH-NO-LOSS（planned）；已退休 Store 保留由 FG-RECOVER 的 SC-REDIR-RETIRED-STORE 承接 |
| FG-UNCACHE | SC-UC-LOAD-REQ、SC-UC-STORE-REQ、SC-UC-ARBITRATION、SC-UC-MMIO-STORE、SC-UC-CMO-REQ（planned） | SC-UC-REQ-BACKPRESSURE、SC-UC-SERIAL、SC-UC-OUTSTANDING-NC、SC-UC-RESP-ROUTE、SC-UC-CMO-RESP（planned） | SC-UC-SID-REUSE（gap）、UC Store 响应字段、UC 请求方向、CMO opcode、CMO denied/corrupt 保持、MMIO 裁剪（gap） | SC-UC-SID-REUSE（gap）、SC-UC-SERIAL（planned） |
| FG-RECOVER | SC-REDIR-PARTIAL、SC-REDIR-RETIRED-STORE、SC-REDIR-ALL（planned） | SC-REDIR-CONCURRENT（planned） | SC-REDIR-CROPPED-FIELDS（gap） | SC-REDIR-PARTIAL-CANCEL、SC-REDIR-RETIRED-STORE、SC-RESET-IDLE、SC-RESET-PIPELINE（planned）；SC-REDIR-SENT-BUFFERED、SC-RESET-INFLIGHT（gap） |
| FG-EXCEPTION | SC-EXC-LOAD、SC-EXC-STORE（planned） | SC-EXC-PRIORITY（gap） | SC-EXC-CROPPED-LOAD、SC-EXC-CROPPED-STORE（gap） | 无独立取消域；取消副作用由 FC-REDIR 的 SC-REDIR-PARTIAL 承接 |
| FG-STATUS | SC-HINT-RELEASE、SC-HINT-LOADWAKEUP、SC-HINT-L2、SC-HINT-TLB、SC-HINT-WAKEUP-LRQ、SC-PERF-PIPELINE（planned） | SC-HINT-SEMANTICS、SC-PERF-EVENT-MAP（gap） | SC-HINT-CANCEL（gap）、SC-PERF-RESET-HOLD（gap） | SC-HINT-* 不匹配负对照（planned）；SC-HINT-CANCEL-GAP（gap） |

### 2.1 行为等价类与区分性样本

下表按行为族给出合法前提与历史、合并或拆分依据、正确与错误的可检查差异，以及计划比较位置。所有 nodeid 均为后续实现计划，本阶段未执行。

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/nodeid（计划） | 状态 |
|---|---|---|---|---|---|
| FC-ENQ-GATE | 复位释放后合法 enq lane，valid=0/1 与 needAlloc=0/1/2 及多 lane 同时 | 按 Load/Store 分支与有效掩码拆分；needAlloc 两位同时为 1 单列 gap | 正确为对应分支恰好一次分配且无效负载无变化；错误为 valid=0 仍分配或分配错分支 | tests 中 ut_check(M-ENQ-GATE-*) | planned，双位 gap |
| FC-ALLOC-STATUS | 合法分配、完成、恢复流程与 MMIO 活动 | 按指针/空满、mmioBusy 寄存、未导出状态拆分 | 正确为指针与占用一致且 mmioBusy 晚 1 拍寄存；错误为非法空满、回退或组合跳变 | ut_check(M-ALLOC-STATUS-*) | planned，容量与未导出 gap |
| FC-RAW-QUERY | 已分配 Load，3 路 rawNukeQuery 含冲突、无冲突、撤销与背压 | 按冲突结果与接受/撤销拆分 | 正确为已接受查询产生可归因冲突后果；错误为把 req_ready 当结果或撤销后仍触发 | ut_check(M-RAW-QUERY-*) | planned，raw resp gap |
| FC-RAR-QUERY | 已分配 Load，3 路 rarNukeQuery 含同线、异线、nc、撤销与背压 | 按 nuke 结果与 revoke 相位拆分 | 正确为每笔已接受查询有界 resp 且 nuke 匹配；错误为响应丢失或异线误 nuke | ut_check(M-RAR-QUERY-*) | planned，相位 gap |
| FC-LDIN | 合法 S3 窗口的 3 路 Valid-only ldin 负载 | 按普通、NC/MMIO、rep_info 拆分 | 正确为后续可见结果归属同一身份；错误为身份串扰或丢事务 | ut_check(M-LDIN-*) | planned，裁剪字段 gap |
| FC-REPLAY-OUT | 处于可重放状态的 Load，3 路 ready 背压 | 按单笔握手、背压保持、多 lane 拆分 | 正确为恰好一次交付且字段匹配；错误为重复、丢失或串 lane | ut_check(M-REPLAY-*) | planned，保持规则与裁剪 gap |
| FC-FORWARD | 真实 STA/STD Store 状态，forward s0/s1/s1Kill | 按命中、缺失、无效分类、kill 拆分 | 正确为最年轻老 Store 的逐字节掩码与数据；错误为错 Store、错字节或未授权响应 | ut_check(M-FORWARD-*) | planned，invalid 分类与相位 gap |
| FC-BYPASS | NC/MMIO Load 与合法 uncache 响应，3 路 bypass s0Req | 按 NC、MMIO、多 lane 拆分 | 正确为 s1 paddr 与 s2 data/错误匹配原 Load；错误为串 lane 或错数据 | ut_check(M-BYPASS-*) | planned，相位与错误映射 gap |
| FC-LRQ-ALLOC | 已分配 Load 身份与合法 credit 范围 | 按单笔、多 lane、credit 边界拆分 | 正确为索引唯一且 credit 更新一致；错误为重复索引或 credit 错算 | ut_check(M-LRQ-*) | planned，borrow 与延迟 gap |
| FC-STA | 已分配 Store，Valid-only STA、无 valid 的 S2 配对、UQ 握手 | 按 STA/S2 配对、UQ 背压、代账拆分 | 正确为 STA/S2/UQ 身份一致且仅接受一次；错误为旧槽别名或未握手写入 | ut_check(M-STA-*) | planned，配对规则 gap |
| FC-STD | 已分配 Store，Valid-only STD 与双 flag sqIdx | 按单笔、多 lane、代身份拆分 | 正确为数据只进入指定 Store 并后续可见；错误为串 Store 或丢数据 | ut_check(M-STD-*) | planned，写入延迟 gap |
| FC-SBUF | 已提交 Store 与合法 ready 背压、flush 交互 | 按握手交付、背压、多 lane、flush 拆分 | 正确为每笔 Store 恰好一次交付且字段匹配；错误为丢失、重复或错字节 | ut_check(M-SBUF-*) | planned，flush 合同与裁剪 gap |
| FC-MDP | 合法 Load/Store 冲突与无冲突对照 | 按触发与不触发拆分 | 正确为真实冲突有界触发且 FTQ 字段匹配；错误为无冲突误触发或字段错 | ut_check(M-MDP-*) | planned，触发规则与裁剪 gap |
| FC-UC-REQ | 两分支真实 uncache 候选、pendingstate 与外部响应 | 按 Load/Store 请求、年龄与平局、串行等待、outstanding+NC、响应路由拆分 | 正确为仲裁与串行规则且响应按各自 is2lq 路由；错误为串单、busy 期间再发或 idResp 解除等待 | ut_check(M-UC-*) | planned，Store 响应字段与方向 gap |
| FC-UC-MMIO | 合法 MMIO Store 与 CMO 操作及外部背压/延迟响应 | 按 mmioStout、cmoOpReq、cmoOpResp、错误保持拆分 | 正确为每笔恰好一次握手且字段匹配；错误为背压丢重或错配对 | ut_check(M-UC-MMIO-*) | planned，opcode 与错误保持 gap |
| FC-REDIR | 在途事务、已退休 Store、年轻后缀共存 | 按部分取消、全部取消、已退休保留、并发拆分 | 正确为受影响事务无幽灵完成且已退休副作用保留；错误为幽灵完成或误取消 | ut_check(M-REDIR-*) | planned，裁剪字段与并发优先级 gap |
| FC-RESET | 空闲、在途与无复位流水存在时的 reset | 按空闲复位、无复位流水、在途复位拆分 | 正确为带 reset 寄存器清零且无虚假输出；错误为假设 reset 拍全输出为零或产生幽灵事务 | ut_check(M-RESET-*) | planned，在途语义与流水保持 gap |
| FC-EXC | 合法 Load/Store 异常与无异常对照 | 按 Load、Store 可见字段与裁剪拆分 | 正确为可见异常字段匹配原事务且无异常不输出；错误为字段错或误输出 | ut_check(M-EXC-*) | planned，裁剪与优先级 gap |
| FC-HINT-WAKE | 匹配与不匹配身份的 release、loadWakeup、l2/tlb hint、wakeupToLRQ | 按匹配/不匹配与输入类别拆分 | 正确为匹配输入允许进展且不匹配不解锁无关 Load；错误为误唤醒 | ut_check(M-HINT-*) | planned，语义与 wakeupToLRQ 取消 gap |
| FC-PERF | 合法活动与 reset 边界 | 按寄存属性观察与事件计数拆分 | 正确为输出寄存且不被 reset 异步清零；错误为组合跳变或 reset 清零 | ut_check(M-PERF-*) | planned，事件定义 gap |

## 3. 独立 oracle 来源与适用域

所有 oracle 均为 inferred 或 open，没有 confirmed 来源。下表记录每个 oracle 的来源条款、适用域、身份与粒度映射、计划实现位置、代表性错误算法和成对控制，供后续实现与复核使用。比较器注错自检属于 selftest，不作为 DUT 结果。

| Oracle ID | 来源与依据状态 | 适用域与配置 | 身份/粒度映射 | 计划实现位置 | 代表性错误算法 | 正负对照 | 待确认 |
|---|---|---|---|---|---|---|---|
| O-ALLOC-01 | 设计规格 FC-ENQ-GATE、FC-ALLOC-STATUS（inferred） | 复位后 enq lane、needAlloc、公开状态端口 | lane i 的 req.valid 与 needAlloc 位到分支分配；sqIdx/lqIdx 指针身份来自外部账本 | env 参考模型与 tests | 把 needAlloc=0 或 valid=0 仍计入分配 | 有效 Load/Store 对照与无效掩码对照 | needAlloc 双位编码与接收时序 |
| O-STATUS-01 | 设计规格 FC-ALLOC-STATUS、OP-04、OP-06（inferred） | 指针、空满、toLsqEnqCtrl、mmioBusy | 指针按队列槽位与代 flag 记账；mmioBusy 按 1 拍寄存 | env 状态账本 | 把未导出 lqFull 当作已验证或把 mmioBusy 当组合 OR | 分配/完成对照与 reset 前后对照 | 精确容量、偏置与未导出状态承接 |
| O-RAW-01 | 设计规格 FC-RAW-QUERY、CK-RAW-QUERY（inferred） | 3 路 rawNukeQuery 冲突/撤销 | robIdx flag/value/isFormer、sqIdx 双 flag、paddr/mask 按字节粒度 | env 冲突模型与 tests | 用 req_ready 当冲突结果或忽略撤销位 | 冲突查询与不冲突查询成对 | raw resp 缺失与冲突到可见输出映射 |
| O-RAR-01 | 设计规格 FC-RAR-QUERY（inferred） | 3 路 rarNukeQuery 同线/异线/nc/撤销 | robIdx、lqIdx flag/value、paddr 按 cache line 粒度 | env RAR 模型 | 把任意响应都判 nuke 或忽略 nc | 同线与异线成对、撤销与不撤销成对 | revoke/release/resp 相位 |
| O-LDIN-01 | 设计规格 FC-LDIN、OP-08（inferred） | 3 路 Valid-only ldin 与后续可见结果 | uop robIdx/lqIdx/sqIdx 与 vaddr/fullva/paddr/gpaddr/mask 身份 | env Load 账本 | 用 replay 可见子集反推全部 ldin 字段或把 valid 当 ready | 正常 ldin 与 NC/MMIO ldin 成对 | rep_info cause 语义与裁剪字段 |
| O-REPLAY-01 | 设计规格 FC-REPLAY-OUT、OP-08（inferred） | 3 路 replay valid/ready 背压与 payload | entrance/mshrId/replayQueueIdx 与原 Load 可见身份 | env replay 账本 | 未 ready 时仍记交付或重复交付 | 背压释放前后成对、多 lane 对照 | 未 ready 保持规则与未导出字段 |
| O-FORWARD-01 | 设计规格 FC-FORWARD（inferred） | 3 路 forward s0/s1/s1Kill 与 s2Resp | PA 字节窗口、sqIdx 双 flag、Store 年龄顺序 | env Store 字节账本与 forward 模型 | 用整体地址范围代替逐字节 mask 或选错年龄 | 命中、缺失、缺数据、kill 成对 | invalid 分类与流水相位 |
| O-BYPASS-01 | 设计规格 FC-BYPASS（inferred） | 3 路 bypass NC/MMIO | lqIdx flag/value 与 uncache 响应数据/错误 | env uncache 响应账本 | 把 NC 与 MMIO 数据混用或串 lane | NC 与 MMIO 对照、多 lane 对照 | 相位与 nderr/derr 来源 |
| O-LRQ-01 | 设计规格 FC-LRQ-ALLOC（inferred） | 3 路 lrqAlloc 与 credit 更新 | robIdx/lqIdx 身份与独立 credit 计数 | env LRQ credit 账本 | 重复分配索引或忽略 returned 字段 | 单笔与多 lane、边界前后成对 | borrowAllowed 精确规则与时序 |
| O-STA-01 | 设计规格 FC-STA、OP-07（inferred） | 2 路 STA、S2 属性、UQ 握手 | sqIdx_value 加外部代账本；S2 与同 lane 前拍配对 | env Store 代账本 | 用 STA 低 6 位当唯一身份或未握手即接受 | 配对与不配对、ready 0/1 成对 | S2 配对规则与 SQ 代账 |
| O-STD-01 | 设计规格 FC-STD（inferred） | 2 路 Valid-only STD | sqIdx 双 flag 与 data 逐字节 | env Store 字节账本 | 只按 sqIdx_value 匹配旧代或整字覆盖错误字节 | 两笔不同 Store 对照、双 flag 对照 | 数据写入可见延迟 |
| O-SBUF-01 | 设计规格 FC-SBUF（inferred） | 2 路 sbuffer 握手、flush、force_write | Store 字节/地址与 vaddr/data/mask/addr/wline | env Store 账本与 sbuffer 监视器 | 背压时丢弃或重复交付 | 背压前后成对、flush 前后成对 | flush/force_write 合同与 isCmo |
| O-MDP-01 | 设计规格 FC-MDP、OP-02（inferred） | 真实冲突触发与无冲突对照 | FTQ value/offset/isRVC 身份来自输入 Load/Store | env FTQ 账本 | 无冲突仍训练或用裁剪后字段猜完整身份 | 触发与不触发成对 | 触发条件、延迟与裁剪字段 |
| O-UC-01 | 设计规格 FC-UC-REQ、OP-05（inferred） | 共享 uncache 仲裁、pendingstate、响应路由 | robIdx flag/value/isFormer 年龄、mid/sid/id、is2lq 路由 | env uncache 事务账本 | 按当前选择给旧响应定向或 idResp 解除等待 | 同身份平局、busy 抑制、outstanding+NC 成对 | 完整合同与 Store 响应字段 |
| O-UC-MMIO-01 | 设计规格 FC-UC-MMIO（inferred） | mmioStout、cmoOpReq、cmoOpResp 握手 | robIdx 与 opcode/address 事务身份；denied/corrupt 配对 | env MMIO/CMO 账本 | 背压丢重或把 denied/corrupt 忽略 | 握手背压与延迟响应成对 | opcode 映射、错误保持与优先级 |
| O-REDIR-01 | 设计规格 FC-REDIR、OP-02（inferred） | 在途 Load/Store 与已退休 Store 的 redirect | robIdx/ftqIdx 可见身份与取消范围 | env ROB/队列账本 | 取消已退休 Store 或让年轻后缀幽灵完成 | 部分取消、全部取消、已退休保留成对 | 字段裁剪与并发优先级 |
| O-RESET-01 | 设计规格 FC-RESET、OP-06（open） | 空闲、在途与无复位流水的 reset | 异步 reset 寄存器与无 reset 流水分别记账 | env 复位监视器 | 假设 reset 拍所有输出立即为 0 或忽略无复位历史 | 空闲复位与复位后新事务对照 | 在途取消/保留与流水保持 |
| O-EXC-01 | 设计规格 FC-EXC、OP-01（inferred） | Load/Store 异常与无异常对照 | robIdx/vaddr/gpaddr/isHyper 与可见 exceptionVec 位 | env 异常账本 | 把裁剪后 10/2 位当完整 24 位或忽略无异常对照 | 异常与无异常成对 | 完整向量、Store GP 与优先级 |
| O-HINT-01 | 设计规格 FC-HINT-WAKE、OP-03（inferred） | 六类 hint/wakeup/release 匹配与不匹配 | paddr/mshrId/sourceId/id/sqIdx 与在途 Load 身份 | env 匹配账本 | 不匹配输入仍解锁或忽略匹配输入 | 每类匹配与不匹配成对 | 精确规则、延迟与 wakeupToLRQ 取消 |
| O-PERF-01 | 设计规格 FC-PERF、OP-06（open） | 39 个 perf 输出与两级流水 | 事件定义待确认；仅寄存属性可观察 | env perf 监视器 | 把 reset 清零当预期或从 live DUT 抄计数 | reset 前后对照与 mid-cycle 输入变化对照 | 事件定义、映射、饱和与保持值 |

## 4. 场景观察点、禁止副作用与完成义务

下表补充每个 FC 的生产者与 DUT 端口角色、接收端检查沿、禁止副作用、完成义务与计划覆盖 bin。具体每笔刺激与 expected 见第 6 节 YAML 中的 scenarios 与 behavior_matrix。

| FC | 生产者与 DUT 端口/事件类型 | 接收端观察点与沿 | 禁止副作用 | 完成义务与模型/checker（计划） | 覆盖 bin（计划） |
|---|---|---|---|---|---|
| FC-ENQ-GATE | dispatch 在 io_enq_req_i_valid 与 io_enq_needAlloc_i 送单周期请求 | 后续拍在公开状态与查询/响应端口核对分支分配 | 无效负载不改变任一队列；不误分配另一分支 | 每笔合法 enq 在有界窗口内使对应分支恰好变化一次；独立分配账本 | enq_load_only、enq_store_only、enq_mask_valid0、enq_mask_needalloc0、enq_multilane |
| FC-ALLOC-STATUS | 合法分配/完成/恢复与 MMIO 活动 | 每个 posedge 采样 io_sqEmpty、io_sqFull、io_lqDeqPtr_*、io_sqDeqPtr_*、io_issuePtrExt_*、io_toLsqEnqCtrl_*、io_rob_mmioBusy | 无非法空满或幽灵跳变；不把未导出状态计为已验证 | 事件后逐拍对齐到公开状态稳定；mmioBusy 按 1 拍寄存核对；独立队列账本 | status_ptr_alloc、status_ptr_complete、status_empty_full、status_mmioBusy_reg |
| FC-RAW-QUERY | NewLoadUnit 在 io_ldu_rawNukeQuery_l_req_* 送查询，单周期或握手 | 在 req_valid 与 req_ready 同时为 1 的 posedge 记录；在 io_nuke_rollback_*、io_mdpTrain_*、io_toLsqEnqCtrl_* 观察后果 | 未接受或撤销查询不产生冲突后果；不把 req_ready 当冲突结果 | 每个已接受查询在有界窗口内产生可归因可见后果或由负对照证明无后果；独立 RAW 模型 | raw_conflict、raw_noconflict、raw_revoke、raw_backpressure |
| FC-RAR-QUERY | NewLoadUnit 在 io_ldu_rarNukeQuery_l_req_* 送查询 | 在 req 握手沿记录；在 io_ldu_rarNukeQuery_l_resp_valid 沿采样 resp_bits_nuke | 每笔已接受查询只产生一次响应；撤销查询不误 nuke | 有界窗口内收到响应并比较 resp_nuke；独立 RAR 模型 | rar_nuke1、rar_nuke0、rar_nc、rar_revoke、rar_backpressure |
| FC-LDIN | NewLoadUnit 在 io_ldu_ldin_l_valid 与 payload 送单周期事件（无 ready） | ldin valid 拍记录；后续在 replay、bypass、uncache、异常与队列状态端口核对同一身份 | 单周期 valid 只提交一笔；不假设背压；不把未导出字段纳入证明 | 每个合法 ldin 的可见结果在有限窗口内归因到该身份；独立 Load 账本 | ldin_single、ldin_nc、ldin_mmio、ldin_repinfo |
| FC-REPLAY-OUT | DUT 在 io_replay_l_valid 与 payload 输出，消费端给 io_replay_l_ready | 在 valid 与 ready 同时为 1 的 posedge 采样 40 字段；未 ready 拍检查保持 | 背压期间不丢不重；多 lane 不串身份 | 每个可重放 Load 有界窗口内恰好交付一次；独立 replay 账本 | replay_handshake、replay_backpressure、replay_multilane |
| FC-FORWARD | NewLoadUnit 在 io_forward_l_s0Req_* 送查询，下一拍 io_forward_l_s1Req_paddr，并给 s1Kill | 在 io_forward_l_s2Resp_valid 拍采样 forwardMask/Data 逐字节与 invalid 字段 | kill 后不得出现未授权响应；无效 Store 不转发假数据 | 每个 s2Resp 对应此前合法 s0/s1 配对；独立 PA 字节与年龄账本 | forward_hit、forward_miss、forward_invalid、forward_kill |
| FC-BYPASS | 上游在 io_bypass_l_s0Req_* 送单周期查询 | 在 io_bypass_l_s1Resp_valid 与 s2Resp_valid 拍采样 paddr/data/nderr/derr | 不串 lane；不把 s0 当交付；未导出错误来源不计已查 | 每个合法 s0Req 有界窗口内产生对应 s1/s2 响应；独立 uncache 响应账本 | bypass_nc、bypass_mmio、bypass_multilane |
| FC-LRQ-ALLOC | NewLoadUnit 在 io_lrqAlloc_l_valid 与身份送请求 | 每个 posedge 采样 io_lrqAllocIndex_l 与 io_lrqCreditUpdate_* | 不重复分配索引；不把未确认 credit 规则当固定答案 | 逐拍维护独立 credit 账本直到无未偿分配；比较器 selftest 用错误算法反查 | lrq_single、lrq_multi、lrq_credit_boundary |
| FC-STA | NewStoreUnit 在 io_sta_storeAddrIn_l_valid 送 S1 地址，同 lane S2 属性在 io_sta_storeAddrInRe_l_*，UQ 在 io_sta_unalignQueueReq_l_* | 在 STA valid 拍、S2 配对拍与 UQ valid 且 ready 的 posedge 采样 | UQ ready=0 时不写队列；S2 不串 Store；STA 低 6 位不当唯一身份 | 每笔 Store 的 STA/S2/UQ 身份一致且 UQ 仅接受一次；独立 Store 代账本 | sta_basic、sta_s2_pair、sta_uq_handshake、sta_uq_backpressure |
| FC-STD | NewStoreUnit 在 io_std_storeDataIn_l_valid 与 data/sqIdx 送数据 | 在后续 io_sbuffer_req_* 与 io_forward_* 数据端口核对字节 | 不串 Store；不假设 ready | 每个合法 STD 数据在后续可见消费点体现且不串扰；独立字节账本 | std_sbuf、std_forward、std_multilane、std_identity |
| FC-SBUF | DUT 在 io_sbuffer_req_l_valid 与 payload 输出，下游给 ready；外部给 io_flushSbuffer_empty | 在 sbuffer valid 与 ready 同时为 1 的 posedge 采样字段；观察 io_flushSbuffer_valid 与 io_force_write | 背压不丢不重；flush 不丢已提交 Store | 每笔已提交 Store 有界窗口内恰好交付一次；独立 Store 账本 | sbuf_handshake、sbuf_backpressure、sbuf_multilane、sbuf_flush |
| FC-MDP | 合法 Load/Store 冲突事件触发 | 在 io_mdpTrain_valid 拍采样 ftqIdx_value/ftqOffset/isRVC/st* 字段 | 无冲突不输出；裁剪字段不猜完整身份 | 真实触发条件在有界窗口内产生且字段匹配；独立 FTQ 账本 | mdp_trigger、mdp_noconflict |
| FC-UC-REQ | 两分支真实 uncache 候选，外部给 io_uncache_req_ready、io_uncache_idResp_*、io_uncache_resp_*、io_uncacheOutstanding | 在 req valid 且 ready 的 posedge 采样请求；在 idResp/resp valid 拍记录各自字段与 is2lq；每拍检查 busy 期间 req.valid | busy 期间不再发请求；idResp 不解除等待；响应按各自 is2lq 路由不串单 | 每笔已接受请求有界窗口内收到对应 resp；独立事务账本与 pendingstate 模型 | uc_load_req、uc_store_req、uc_arb_age、uc_arb_tie_store、uc_busy_suppress、uc_idresp_noclear、uc_resp_clear、uc_outstanding_nc、uc_resp_route、uc_backpressure |
| FC-UC-MMIO | DUT 输出 io_mmioStout_valid 与 io_cmoOpReq_valid，外部给 ready；外部给 io_cmoOpResp_valid 与 denied/corrupt | 在 mmioStout、cmoOpReq、cmoOpResp 各自 valid 且 ready 的 posedge 采样 | 背压不丢不重；不串事务；未导出字段不计已查 | 每笔 MMIO Store 与 CMO 请求有界完成恰好一次；cmoOpResp 按请求配对 | uc_mmio_store、uc_cmo_req、uc_cmo_resp |
| FC-REDIR | ROB 在 io_brqRedirect_valid 与 level/robIdx 送单周期重定向 | 在 redirect 有效拍后观察 io_nuke_rollback_*、io_nack_rollback_*、io_toLsqEnqCtrl_* 恢复信号与后续完成 | 年轻后缀不得幽灵完成或产生写回；已退休 Store 副作用保留 | redirect 后有限窗口内受影响事务结清、恢复指针稳定；独立 ROB/队列账本 | redir_partial、redir_retired_store、redir_all、redir_concurrent |
| FC-RESET | 外部驱动 io_reset 异步高有效，可空闲或在途 | 复位前后逐拍采样公开输出，包括无复位流水历史与后续新事务 | 不假设 reset 拍所有输出立即为 0；空闲复位不产生虚假输出 | 空闲复位后无虚假输出且新事务可完成；在途与流水保持语义待确认 | reset_idle、reset_pipeline |
| FC-EXC | 合法 Load/Store 异常负载与无异常对照 | 在 io_ldExceptionInfo_valid 与 io_stExceptionInfo_valid 拍采样实际导出字段 | 无异常不误输出；裁剪字段不计已查 | 每个异常事务在有限窗口内输出且可见字段匹配；独立异常账本 | exc_load、exc_load_nofalse、exc_store、exc_store_nofalse |
| FC-HINT-WAKE | 外部在 io_release_*、io_loadWakeup_l_*、io_l2_hint_l_*、io_tlb_hint_*、io_fast_tlb_hint_*、io_wakeupToLRQ_l_* 送匹配或不匹配身份 | 观察后续 replay/uncache/完成状态变化 | 不匹配输入不得解锁无关 Load；wakeupToLRQCancel 无端口不驱动 | 匹配输入有界窗口内产生允许进展，不匹配无效果；独立匹配账本 | hint_release_match、hint_release_nomatch、hint_wakeup_match、hint_wakeup_nomatch、hint_l2_match、hint_l2_nomatch、hint_tlb_match、hint_tlb_nomatch、hint_wakeuplrq_match、hint_wakeuplrq_nomatch |
| FC-PERF | 合法活动产生事件，外部驱动 io_reset | 每个 posedge 采样 io_perf_0..38_value；reset 边沿与 mid-cycle 输入变化时检查 | 不假设事件计数；不把未确认映射当固定答案 | 当前仅可计划寄存属性检查；事件计数待定义确认 | perf_reg_no_async_clear、perf_reg_no_comb |

## 5. 大空间与抽样策略

多 lane 组合、地址与 mask 取值、SQ 容量回绕、39 个 perf 事件和各类 hint 身份属于大空间，不要求全笛卡尔积。采用定向边界加固定任务种子约束随机抽样的分层方式：先按身份与年龄（robIdx flag/value/isFormer、sqIdx 双 flag、lqIdx flag）、字节 mask 位置、背压长度、NC/MMIO 模式、单 lane 与并发 lane、错误与无效结果、取消与复位交错分层；每层在合法输入域内抽样并记录实际到达的输入与比较结果。高维交互与时序性质由定向样本保证，随机样本只补充组合覆盖，不替代定向边界。未展开的大空间和理由写入残余；不为追求覆盖而扩大非法激励。

## 6. 行为矩阵

以下 YAML 的 behavior_matrix 每行有唯一 id、scenario、checkpoint、outcome 和 status；scenarios 每项有唯一 id、requirement、stimulus、expected、oracle、completion 和 status。planned 仅用于 active 场景，gap 行均带 reason。场景与 CK 属于同一 FC，每个场景和每个 CK 均至少有一行处置。本阶段不填写实际 pass 或 fail。

```yaml
kind: verification
dut: LsqWrapper
behavior_matrix:
  - id: M-ENQ-GATE-LOAD-ALLOC
    scenario: SC-ENQ-GATE-LOAD
    checkpoint: CK-ENQ-GATE
    outcome: 'Load-only valid enq allocates exactly one LoadQueue entry'
    status: planned
  - id: M-ENQ-GATE-STORE-ALLOC
    scenario: SC-ENQ-GATE-STORE
    checkpoint: CK-ENQ-GATE
    outcome: 'Store-only valid enq allocates exactly one StoreQueue entry'
    status: planned
  - id: M-ENQ-GATE-MASK-VALID0
    scenario: SC-ENQ-GATE-MASK
    checkpoint: CK-ENQ-GATE
    outcome: 'valid=0 payload causes no allocation on either branch'
    status: planned
  - id: M-ENQ-GATE-MASK-NEEDALLOC0
    scenario: SC-ENQ-GATE-MASK
    checkpoint: CK-ENQ-GATE
    outcome: 'valid=1 with needAlloc=0 causes no allocation'
    status: planned
  - id: M-ENQ-GATE-MULTILANE
    scenario: SC-ENQ-GATE-MULTILANE
    checkpoint: CK-ENQ-GATE
    outcome: 'mixed multi-lane enq allocates each active lane to its own branch without cross-lane bleed'
    status: planned
  - id: M-ENQ-GATE-DUAL
    scenario: SC-ENQ-GATE-DUAL
    checkpoint: CK-ENQ-GATE
    outcome: 'needAlloc both bits set dual-branch allocation behavior'
    status: gap
    reason: 'needAlloc 两位同时为 1 的合法编码与分配语义未经设计 owner 确认，设计规格 3.3 仅列为接口域探针，无法定义独立 expected'
  - id: M-ALLOC-STATUS-PTR-ALLOC
    scenario: SC-ALLOC-STATUS-PTR
    checkpoint: CK-ALLOC-STATUS
    outcome: 'pointer and deq/redirect status advance consistently after accepted allocation'
    status: planned
  - id: M-ALLOC-STATUS-PTR-COMPLETE
    scenario: SC-ALLOC-STATUS-PTR
    checkpoint: CK-ALLOC-STATUS
    outcome: 'pointer and deq status advance consistently after completion'
    status: planned
  - id: M-ALLOC-STATUS-EMPTY-FULL
    scenario: SC-ALLOC-STATUS-SQFULL
    checkpoint: CK-ALLOC-STATUS
    outcome: 'sqEmpty and sqFull assert only at consistent occupancy boundaries'
    status: planned
  - id: M-ALLOC-STATUS-CAPACITY
    scenario: SC-ALLOC-STATUS-SQFULL
    checkpoint: CK-ALLOC-STATUS
    outcome: 'exact LQ/SQ capacity and wrap-around boundary'
    status: gap
    reason: '真实容量 LQ=120 与 SQ=64x2 仅有整理文档推断，未经独立资料确认，无法作为精确边界 oracle'
  - id: M-ALLOC-STATUS-MMIOBUSY-REG
    scenario: SC-ALLOC-STATUS-MMIOBUSY
    checkpoint: CK-ALLOC-STATUS
    outcome: 'io_rob_mmioBusy is registered and not asynchronously cleared by reset'
    status: planned
  - id: M-ALLOC-STATUS-MMIOBUSY-OR
    scenario: SC-ALLOC-STATUS-MMIOBUSY
    checkpoint: CK-ALLOC-STATUS
    outcome: 'io_rob_mmioBusy equals previous-cycle OR of internal branch mmioBusy'
    status: gap
    reason: '两个分支 mmioBusy 为内部连线未导出，无法独立观察其 OR 输入，需消费者合同或间接相位证明'
  - id: M-ALLOC-STATUS-UNEXPORTED
    scenario: SC-ALLOC-STATUS-PTR
    checkpoint: CK-ALLOC-STATUS
    outcome: 'lqEmpty lqFull lq_rep_full physicalStoreQueueFull rarValidCount status outputs'
    status: gap
    reason: '这些状态端口在生成 SV 中被裁剪 OP-04，本层无法观察，需上层承接或补导出'
  - id: M-RAW-QUERY-ACCEPT
    scenario: SC-RAW-QUERY-CONFLICT
    checkpoint: CK-RAW-QUERY
    outcome: 'rawNukeQuery request accepted exactly once on req_valid and req_ready edge'
    status: planned
  - id: M-RAW-QUERY-CONFLICT
    scenario: SC-RAW-QUERY-CONFLICT
    checkpoint: CK-RAW-QUERY
    outcome: 'conflicting query produces attributable visible consequence via rollback mdpTrain or recovery'
    status: planned
  - id: M-RAW-QUERY-NOCONFLICT
    scenario: SC-RAW-QUERY-NOCONFLICT
    checkpoint: CK-RAW-QUERY
    outcome: 'non-conflicting query produces no spurious rollback or mdpTrain'
    status: planned
  - id: M-RAW-QUERY-REVOKE
    scenario: SC-RAW-QUERY-REVOKE
    checkpoint: CK-RAW-QUERY
    outcome: 'revoked query produces no conflict consequence'
    status: planned
  - id: M-RAW-QUERY-BACKPRESSURE
    scenario: SC-RAW-QUERY-REVOKE
    checkpoint: CK-RAW-QUERY
    outcome: 'query with req_ready=0 is not accepted until handshake'
    status: planned
  - id: M-RAW-QUERY-RESP
    scenario: SC-RAW-QUERY-CONFLICT
    checkpoint: CK-RAW-QUERY
    outcome: 'raw resp_valid and resp_nuke direct conflict result'
    status: gap
    reason: 'raw resp 端口未导出，无法直接比较冲突结果，需上层导出或消费者合同映射到可见后果'
  - id: M-RAR-QUERY-NUKE-1
    scenario: SC-RAR-QUERY-NUKE
    checkpoint: CK-RAR-QUERY
    outcome: 'same-line RAR query returns resp_valid with resp_nuke=1 within bounded window'
    status: planned
  - id: M-RAR-QUERY-NUKE-0
    scenario: SC-RAR-QUERY-CONTROL
    checkpoint: CK-RAR-QUERY
    outcome: 'non-matching-line RAR query returns resp_valid with resp_nuke=0'
    status: planned
  - id: M-RAR-QUERY-NC
    scenario: SC-RAR-QUERY-CONTROL
    checkpoint: CK-RAR-QUERY
    outcome: 'nc RAR query response matches independent nc rule'
    status: planned
  - id: M-RAR-QUERY-REVOKE
    scenario: SC-RAR-QUERY-REVOKE
    checkpoint: CK-RAR-QUERY
    outcome: 'revoked RAR query does not produce spurious nuke response'
    status: planned
  - id: M-RAR-QUERY-BACKPRESSURE
    scenario: SC-RAR-QUERY-REVOKE
    checkpoint: CK-RAR-QUERY
    outcome: 'RAR query with req_ready=0 is not accepted until handshake'
    status: planned
  - id: M-RAR-QUERY-PHASE
    scenario: SC-RAR-QUERY-REVOKE
    checkpoint: CK-RAR-QUERY
    outcome: 'revokeLastCycle revokeLastLastCycle release and resp_valid phase relation'
    status: gap
    reason: 'RAR nuke revoke release 相位语义无独立合同，不能定义精确拍关系'
  - id: M-LDIN-IDENTITY
    scenario: SC-LDIN-SINGLE
    checkpoint: CK-LDIN
    outcome: 'subsequent visible result is attributable to the same ldin Load identity'
    status: planned
  - id: M-LDIN-NO-READY
    scenario: SC-LDIN-SINGLE
    checkpoint: CK-LDIN
    outcome: 'single-cycle ldin valid submits exactly one transaction without ready handshake'
    status: planned
  - id: M-LDIN-NC-MMIO
    scenario: SC-LDIN-REPINFO
    checkpoint: CK-LDIN
    outcome: 'nc or mmio ldin routes to uncache bypass path with matching identity'
    status: planned
  - id: M-LDIN-REP-CAUSE
    scenario: SC-LDIN-REPINFO
    checkpoint: CK-LDIN
    outcome: 'rep_info cause bits to replay or bypass outcome mapping'
    status: gap
    reason: 'rep_info 各 cause 位语义与消费者合同未确认'
  - id: M-LDIN-PAYLOAD-SUBSET
    scenario: SC-LDIN-SINGLE
    checkpoint: CK-LDIN
    outcome: 'full ldin payload retention in replay output'
    status: gap
    reason: 'replay payload 仅保留 ldin 字段子集 OP-08，未导出字段无法证明保持'
  - id: M-LDIN-EXC-BITS
    scenario: SC-LDIN-SINGLE
    checkpoint: CK-LDIN
    outcome: 'full 24-bit exceptionVec propagation from ldin'
    status: gap
    reason: 'ldin 仅导出 10 位 exceptionVec OP-01，其余位不可驱动或观察'
  - id: M-REPLAY-HANDSHAKE-ONCE
    scenario: SC-REPLAY-HANDSHAKE
    checkpoint: CK-REPLAY-OUT
    outcome: 'replayable Load delivered exactly once on valid and ready edge'
    status: planned
  - id: M-REPLAY-PAYLOAD-MATCH
    scenario: SC-REPLAY-HANDSHAKE
    checkpoint: CK-REPLAY-OUT
    outcome: 'replay visible payload fields match original Load identity and metadata'
    status: planned
  - id: M-REPLAY-BACKPRESSURE-HOLD
    scenario: SC-REPLAY-BACKPRESSURE
    checkpoint: CK-REPLAY-OUT
    outcome: 'replay payload and valid are not lost while ready=0'
    status: planned
  - id: M-REPLAY-BACKPRESSURE-COMPLETE
    scenario: SC-REPLAY-BACKPRESSURE
    checkpoint: CK-REPLAY-OUT
    outcome: 'backpressured replay completes exactly once after ready release'
    status: planned
  - id: M-REPLAY-MULTILANE
    scenario: SC-REPLAY-MULTILANE
    checkpoint: CK-REPLAY-OUT
    outcome: 'concurrent replay lanes deliver distinct payloads without cross-lane mix-up'
    status: planned
  - id: M-REPLAY-HOLD-RULE
    scenario: SC-REPLAY-BACKPRESSURE
    checkpoint: CK-REPLAY-OUT
    outcome: 'exact valid-not-ready hold or change rule'
    status: gap
    reason: 'replay 输出未 ready 时的保持规则无独立合同'
  - id: M-REPLAY-UNEXPORTED
    scenario: SC-REPLAY-HANDSHAKE
    checkpoint: CK-REPLAY-OUT
    outcome: 'unexported ldin fields in replay payload'
    status: gap
    reason: 'replay payload 缺少 paddr gpaddr nc mmio rep_info 等字段 OP-08，无法证明这些字段保持'
  - id: M-FORWARD-HIT-MASK
    scenario: SC-FORWARD-HIT
    checkpoint: CK-FORWARD
    outcome: 'forwardMask matches per-byte PA window of youngest older Store'
    status: planned
  - id: M-FORWARD-HIT-DATA
    scenario: SC-FORWARD-HIT
    checkpoint: CK-FORWARD
    outcome: 'forwardData bytes match Store data for matching byte positions'
    status: planned
  - id: M-FORWARD-MISS-NO-DATA
    scenario: SC-FORWARD-MISS
    checkpoint: CK-FORWARD
    outcome: 'non-matching address produces no forwarded data for query bytes'
    status: planned
  - id: M-FORWARD-INVALID-NO-FALSE
    scenario: SC-FORWARD-INVALID
    checkpoint: CK-FORWARD
    outcome: 'incomplete Store data or address does not forward false data'
    status: planned
  - id: M-FORWARD-INVALID-CLASS
    scenario: SC-FORWARD-INVALID
    checkpoint: CK-FORWARD
    outcome: 'addrInvalid dataInvalid matchInvalid forwardInvalid classification for alias range and cross-page cases'
    status: gap
    reason: '缺地址 缺数据 别名 跨字 跨页 invalid 合同未确认'
  - id: M-FORWARD-KILL
    scenario: SC-FORWARD-KILL
    checkpoint: CK-FORWARD
    outcome: 's1Kill cancels the corresponding lane query without s2Resp'
    status: planned
  - id: M-FORWARD-PHASE
    scenario: SC-FORWARD-HIT
    checkpoint: CK-FORWARD
    outcome: 's0 to s1 to s2 pipeline phase and s1Kill effective cycle'
    status: gap
    reason: 'forward 响应相位与 kill 生效拍无独立依据'
  - id: M-FORWARD-UNEXPORTED
    scenario: SC-FORWARD-HIT
    checkpoint: CK-FORWARD
    outcome: 'full exceptionVec and invalid detail fields'
    status: gap
    reason: 'forward 仅导出裁剪后的 uop exceptionVec 子集与可见 invalid 字段 OP-01'
  - id: M-BYPASS-NC-S1
    scenario: SC-BYPASS-NC
    checkpoint: CK-BYPASS
    outcome: 'bypass s1Resp paddr matches NC Load physical address'
    status: planned
  - id: M-BYPASS-NC-S2-DATA
    scenario: SC-BYPASS-NC
    checkpoint: CK-BYPASS
    outcome: 'bypass s2Resp data matches independent uncache response for NC Load'
    status: planned
  - id: M-BYPASS-MMIO
    scenario: SC-BYPASS-MMIO
    checkpoint: CK-BYPASS
    outcome: 'MMIO replay bypass returns matching address and data'
    status: planned
  - id: M-BYPASS-ERR-MAP
    scenario: SC-BYPASS-MMIO
    checkpoint: CK-BYPASS
    outcome: 'nderr and derr mapping from uncache error fields'
    status: gap
    reason: 'bypass 通道语义与错误字段来源未确认'
  - id: M-BYPASS-MULTILANE
    scenario: SC-BYPASS-MULTILANE
    checkpoint: CK-BYPASS
    outcome: 'concurrent bypass lanes preserve per-lane identity without mix-up'
    status: planned
  - id: M-BYPASS-PHASE
    scenario: SC-BYPASS-NC
    checkpoint: CK-BYPASS
    outcome: 's0Req to s1Resp and s2Resp fixed pipeline latency'
    status: gap
    reason: 'bypass s1 s2 与 s0Req 固定流水关系无独立依据'
  - id: M-BYPASS-NO-READY
    scenario: SC-BYPASS-NC
    checkpoint: CK-BYPASS
    outcome: 'single-cycle s0Req valid produces exactly one query without ready handshake'
    status: planned
  - id: M-LRQ-INDEX-ASSIGN
    scenario: SC-LRQ-ALLOC-SINGLE
    checkpoint: CK-LRQ-ALLOC
    outcome: 'lrqAllocIndex matches independent LRQ allocation ledger'
    status: planned
  - id: M-LRQ-CREDIT-RETURN
    scenario: SC-LRQ-ALLOC-SINGLE
    checkpoint: CK-LRQ-ALLOC
    outcome: 'lrqCreditUpdate returned and snapshot fields change consistently with allocations and completions'
    status: planned
  - id: M-LRQ-MULTI-UNIQUE
    scenario: SC-LRQ-ALLOC-MULTI
    checkpoint: CK-LRQ-ALLOC
    outcome: 'concurrent lrqAlloc lanes receive unique indices without double allocation'
    status: planned
  - id: M-LRQ-CREDIT-SNAPSHOT
    scenario: SC-LRQ-CREDIT-BOUNDARY
    checkpoint: CK-LRQ-ALLOC
    outcome: 'snapshot_valid and snapshot_bits consistent at credit boundary'
    status: planned
  - id: M-LRQ-CREDIT-BORROW
    scenario: SC-LRQ-CREDIT-BOUNDARY
    checkpoint: CK-LRQ-ALLOC
    outcome: 'borrowAllowed and credit exhaustion rule'
    status: gap
    reason: 'returned snapshot borrowAllowed 精确规则与时序未确认'
  - id: M-LRQ-INDEX-TIMING
    scenario: SC-LRQ-ALLOC-SINGLE
    checkpoint: CK-LRQ-ALLOC
    outcome: 'latency of lrqAllocIndex relative to lrqAlloc valid'
    status: gap
    reason: '分配索引相对 valid 的延迟无独立合同'
  - id: M-STA-BASIC-ACCEPT
    scenario: SC-STA-BASIC
    checkpoint: CK-STA
    outcome: 'valid storeAddrIn accepted with all fields and attributable subsequent Store behavior'
    status: planned
  - id: M-STA-S2-PAIR
    scenario: SC-STA-S2-PAIR
    checkpoint: CK-STA
    outcome: 'storeAddrInRe S2 attributes bind only to paired same-lane Store'
    status: planned
  - id: M-STA-S2-BLEED
    scenario: SC-STA-S2-PAIR
    checkpoint: CK-STA
    outcome: 'S2 attributes of one Store do not corrupt another in-flight Store'
    status: planned
  - id: M-STA-UQ-HANDSHAKE
    scenario: SC-STA-UQ
    checkpoint: CK-STA
    outcome: 'unalignQueueReq accepted exactly once on valid and ready edge'
    status: planned
  - id: M-STA-UQ-BACKPRESSURE
    scenario: SC-STA-UQ
    checkpoint: CK-STA
    outcome: 'unalignQueueReq with ready=0 does not alter queue state until handshake'
    status: planned
  - id: M-STA-SQID-GEN
    scenario: SC-STA-BASIC
    checkpoint: CK-STA
    outcome: 'STA sqIdx_value maps to the correct live Store generation via external ledger'
    status: planned
  - id: M-STA-PAIR-RULE
    scenario: SC-STA-S2-PAIR
    checkpoint: CK-STA
    outcome: 'exact S2 pairing rule with storeAddrInRe lacking valid'
    status: gap
    reason: 'storeAddrInRe 无 valid 的配对合同与 SQ 代账规则未确认 OP-07'
  - id: M-STD-DATA-SBUF
    scenario: SC-STD-BASIC
    checkpoint: CK-STD
    outcome: 'STD data appears correctly in subsequent sbuffer request'
    status: planned
  - id: M-STD-DATA-FORWARD
    scenario: SC-STD-BASIC
    checkpoint: CK-STD
    outcome: 'STD data appears correctly in subsequent forwardData'
    status: planned
  - id: M-STD-MULTILANE
    scenario: SC-STD-MULTILANE
    checkpoint: CK-STD
    outcome: 'concurrent STD lanes write only their own Store without cross-talk'
    status: planned
  - id: M-STD-IDENTITY-FLAGS
    scenario: SC-STD-IDENTITY
    checkpoint: CK-STD
    outcome: 'double-flag sqIdx selects correct in-flight Store generation'
    status: planned
  - id: M-STD-NO-READY
    scenario: SC-STD-BASIC
    checkpoint: CK-STD
    outcome: 'valid-only storeDataIn accepts one Store write per valid cycle'
    status: planned
  - id: M-STD-WRITE-TIMING
    scenario: SC-STD-BASIC
    checkpoint: CK-STD
    outcome: 'STD write visibility latency relative to STA and consumption'
    status: gap
    reason: 'STD 数据写入与后续可见延迟无独立依据'
  - id: M-SBUF-DELIVER-ONCE
    scenario: SC-SBUF-HANDSHAKE
    checkpoint: CK-SBUF
    outcome: 'committed Store produces exactly one sbuffer handshake delivery'
    status: planned
  - id: M-SBUF-PAYLOAD-MATCH
    scenario: SC-SBUF-HANDSHAKE
    checkpoint: CK-SBUF
    outcome: 'sbuffer vaddr data mask addr wline match independent Store ledger'
    status: planned
  - id: M-SBUF-BACKPRESSURE-HOLD
    scenario: SC-SBUF-HANDSHAKE
    checkpoint: CK-SBUF
    outcome: 'sbuffer request is held without loss or duplication while ready=0'
    status: planned
  - id: M-SBUF-MULTILANE
    scenario: SC-SBUF-MULTI
    checkpoint: CK-SBUF
    outcome: 'two sbuffer lanes deliver distinct Stores without mix-up'
    status: planned
  - id: M-SBUF-FLUSH-NO-LOSS
    scenario: SC-SBUF-FLUSH
    checkpoint: CK-SBUF
    outcome: 'committed Stores are not lost or duplicated across flush interaction'
    status: planned
  - id: M-SBUF-FLUSH-CONTRACT
    scenario: SC-SBUF-FLUSH
    checkpoint: CK-SBUF
    outcome: 'flushSbuffer valid empty and force_write exact timing and meaning'
    status: gap
    reason: 'flush force_write 合同与 CBO 特殊 Store 规则未确认'
  - id: M-SBUF-UNEXPORTED
    scenario: SC-SBUF-HANDSHAKE
    checkpoint: CK-SBUF
    outcome: 'flushSbuffer isCmo and CMO metadata'
    status: gap
    reason: 'flushSbuffer.isCmo 端口未导出'
  - id: M-MDP-TRIGGER
    scenario: SC-MDP-TRIGGER
    checkpoint: CK-MDP
    outcome: 'real Store Load conflict triggers mdpTrain within bounded window'
    status: planned
  - id: M-MDP-FIELDS
    scenario: SC-MDP-TRIGGER
    checkpoint: CK-MDP
    outcome: 'mdpTrain visible FTQ RVC fields match original Load and Store identity'
    status: planned
  - id: M-MDP-NO-SPURIOUS
    scenario: SC-MDP-NOCONFLICT
    checkpoint: CK-MDP
    outcome: 'no conflict produces no mdpTrain'
    status: planned
  - id: M-MDP-TRIGGER-RULE
    scenario: SC-MDP-TRIGGER
    checkpoint: CK-MDP
    outcome: 'exact mdpTrain trigger condition and latency'
    status: gap
    reason: 'mdpTrain 触发条件与流水延迟未确认'
  - id: M-MDP-CROPPED
    scenario: SC-MDP-TRIGGER
    checkpoint: CK-MDP
    outcome: 'ftqIdx flag robIdx level identity fields'
    status: gap
    reason: 'mdpTrain 无 ftqIdx flag stFtqIdx flag robIdx level OP-02，裁剪字段无法检查'
  - id: M-UC-REQ-LOAD
    scenario: SC-UC-LOAD-REQ
    checkpoint: CK-UC-REQ
    outcome: 'Load uncache request fires with matching robIdx cmd addr vaddr data mask id nc memBackTypeMM'
    status: planned
  - id: M-UC-REQ-STORE
    scenario: SC-UC-STORE-REQ
    checkpoint: CK-UC-REQ
    outcome: 'Store uncache request fires with matching address vaddr data mask and cmd fixed to 1'
    status: planned
  - id: M-UC-ARB-AGE
    scenario: SC-UC-ARBITRATION
    checkpoint: CK-UC-REQ
    outcome: 'older branch wins uncache arbitration by ROB flag value isFormer age'
    status: planned
  - id: M-UC-ARB-TIE-STORE
    scenario: SC-UC-ARBITRATION
    checkpoint: CK-UC-REQ
    outcome: 'same ROB identity tie selects Store branch'
    status: planned
  - id: M-UC-BUSY-SUPPRESS
    scenario: SC-UC-SERIAL
    checkpoint: CK-UC-REQ
    outcome: 'uncache_req_valid is 0 while pendingstate is busy'
    status: planned
  - id: M-UC-IDRESP-NOCLEAR
    scenario: SC-UC-SERIAL
    checkpoint: CK-UC-REQ
    outcome: 'uncache_idResp_valid does not clear pendingstate wait'
    status: planned
  - id: M-UC-RESP-CLEAR
    scenario: SC-UC-SERIAL
    checkpoint: CK-UC-REQ
    outcome: 'uncache_resp_valid clears pendingstate back to idle'
    status: planned
  - id: M-UC-OUTSTANDING-NC
    scenario: SC-UC-OUTSTANDING-NC
    checkpoint: CK-UC-REQ
    outcome: 'outstanding and nc request keeps pendingstate idle after fire'
    status: planned
  - id: M-UC-RESP-ROUTE
    scenario: SC-UC-RESP-ROUTE
    checkpoint: CK-UC-REQ
    outcome: 'idResp and resp route by their own is2lq without cross-talk'
    status: planned
  - id: M-UC-BACKPRESSURE-HOLD
    scenario: SC-UC-REQ-BACKPRESSURE
    checkpoint: CK-UC-REQ
    outcome: 'uncache request payload and valid hold while ready=0 and fire once on ready'
    status: planned
  - id: M-UC-STORE-RESP-FIELDS
    scenario: SC-UC-STORE-REQ
    checkpoint: CK-UC-REQ
    outcome: 'Store branch uncache response data id error nderr delivery'
    status: gap
    reason: 'StoreQueue 子块仅保留 resp_valid 与 idResp valid is2lq OP-05，无法证明 Store 响应字段消费'
  - id: M-UC-REQ-DIRECTION
    scenario: SC-UC-LOAD-REQ
    checkpoint: CK-UC-REQ
    outcome: 'request direction is2lq observation'
    status: gap
    reason: 'uncache_req 无 is2lq 输出 OP-05，方向只能由外部账本推断'
  - id: M-UC-SID-REUSE
    scenario: SC-UC-SID-REUSE
    checkpoint: CK-UC-REQ
    outcome: 'sid reuse and cancelled response return handling'
    status: gap
    reason: 'sid_reuse 与 cancelled_return 未单列要求且缺独立合同'
  - id: M-UC-MMIO-DELIVER
    scenario: SC-UC-MMIO-STORE
    checkpoint: CK-UC-MMIO
    outcome: 'MMIO Store produces exactly one mmioStout handshake delivery'
    status: planned
  - id: M-UC-MMIO-FIELDS
    scenario: SC-UC-MMIO-STORE
    checkpoint: CK-UC-MMIO
    outcome: 'mmioStout robIdx exceptionVec_19_7 debugInfo fields match original Store'
    status: planned
  - id: M-UC-MMIO-BACKPRESSURE
    scenario: SC-UC-MMIO-STORE
    checkpoint: CK-UC-MMIO
    outcome: 'mmioStout is held without loss or duplicate while ready=0'
    status: planned
  - id: M-UC-CMO-REQ
    scenario: SC-UC-CMO-REQ
    checkpoint: CK-UC-MMIO
    outcome: 'CMO operation produces exactly one cmoOpReq handshake with matching address'
    status: planned
  - id: M-UC-CMO-REQ-BACKPRESSURE
    scenario: SC-UC-CMO-REQ
    checkpoint: CK-UC-MMIO
    outcome: 'cmoOpReq is held without loss or duplicate while ready=0'
    status: planned
  - id: M-UC-CMO-RESP
    scenario: SC-UC-CMO-RESP
    checkpoint: CK-UC-MMIO
    outcome: 'cmoOpResp is consumed once on valid and ready and paired to its request'
    status: planned
  - id: M-UC-CMO-OPCODE-MAP
    scenario: SC-UC-CMO-REQ
    checkpoint: CK-UC-MMIO
    outcome: 'cmoOpReq opcode encoding mapping'
    status: gap
    reason: 'CMO opcode 编码与优先级未确认'
  - id: M-UC-CMO-ERR-HOLD
    scenario: SC-UC-CMO-ERR-HOLD
    checkpoint: CK-UC-MMIO
    outcome: 'denied corrupt retention until Store WB'
    status: gap
    reason: 'Cache denied corrupt 保持至 WB 的规则未单列要求且缺独立合同'
  - id: M-UC-CMO-RESP-EFFECT
    scenario: SC-UC-CMO-RESP
    checkpoint: CK-UC-MMIO
    outcome: 'effect of denied corrupt on Store completion and priority'
    status: gap
    reason: '响应与请求的优先级及 denied corrupt 后果未确认'
  - id: M-UC-MMIO-UNEXPORTED
    scenario: SC-UC-MMIO-STORE
    checkpoint: CK-UC-MMIO
    outcome: 'unexported mmioStout fields and Store response fields'
    status: gap
    reason: 'mmioStout 仅导出 robIdx exceptionVec_19_7 debugInfo_isMMIO isNCIO'
  - id: M-REDIR-PARTIAL-CANCEL
    scenario: SC-REDIR-PARTIAL
    checkpoint: CK-REDIR
    outcome: 'younger suffix transactions are cancelled without ghost completion or side effects'
    status: planned
  - id: M-REDIR-PARTIAL-RETAIN
    scenario: SC-REDIR-PARTIAL
    checkpoint: CK-REDIR
    outcome: 'older unaffected transactions still complete correctly after partial redirect'
    status: planned
  - id: M-REDIR-ROLLBACK-FIELDS
    scenario: SC-REDIR-PARTIAL
    checkpoint: CK-REDIR
    outcome: 'visible nuke_rollback and nack_rollback fields match original affected transaction identity'
    status: planned
  - id: M-REDIR-RECOVER-PTR
    scenario: SC-REDIR-PARTIAL
    checkpoint: CK-REDIR
    outcome: 'lqRedirectPtr sqRedirectPtr and recoverStall indicate consistent recovery position'
    status: planned
  - id: M-REDIR-RETIRED-STORE
    scenario: SC-REDIR-RETIRED-STORE
    checkpoint: CK-REDIR
    outcome: 'already retired Store side effect is preserved across redirect'
    status: planned
  - id: M-REDIR-ALL-CANCEL
    scenario: SC-REDIR-ALL
    checkpoint: CK-REDIR
    outcome: 'all in-flight transactions cancelled and subsequent new allocation works'
    status: planned
  - id: M-REDIR-CONCURRENT-NO-GHOST
    scenario: SC-REDIR-CONCURRENT
    checkpoint: CK-REDIR
    outcome: 'redirect concurrent with new request produces no ghost completion or illegal ordering'
    status: planned
  - id: M-REDIR-CROPPED-FIELDS
    scenario: SC-REDIR-PARTIAL
    checkpoint: CK-REDIR
    outcome: 'asymmetric rollback fields and redirect ftq fields'
    status: gap
    reason: 'nuke nack mdpTrain 字段不对称且 brqRedirect 缺 ftqIdx ftqOffset isRVC OP-02'
  - id: M-REDIR-CONCURRENT-PRIORITY
    scenario: SC-REDIR-CONCURRENT
    checkpoint: CK-REDIR
    outcome: 'exact redirect versus concurrent new request priority'
    status: gap
    reason: '并发优先级无独立合同'
  - id: M-REDIR-SENT-BUFFERED
    scenario: SC-REDIR-SENT-BUFFERED
    checkpoint: CK-REDIR
    outcome: 'sent or buffered Load after redirect and same-slot reuse completion'
    status: gap
    reason: 'sent_load buffered_load 在 redirect 后继续出现及同槽复用完成未单列要求'
  - id: M-RESET-IDLE-NO-SPURIOUS
    scenario: SC-RESET-IDLE
    checkpoint: CK-RESET
    outcome: 'reset while idle produces no spurious uncache req rollback or exception output'
    status: planned
  - id: M-RESET-IDLE-PENDINGSTATE
    scenario: SC-RESET-IDLE
    checkpoint: CK-RESET
    outcome: 'after reset release pendingstate is idle and a new legal transaction works'
    status: planned
  - id: M-RESET-PIPELINE-NO-SPURIOUS
    scenario: SC-RESET-PIPELINE
    checkpoint: CK-RESET
    outcome: 'reset edge does not create spurious valid pulses from no-reset pipelines'
    status: planned
  - id: M-RESET-PIPELINE-RETAIN
    scenario: SC-RESET-PIPELINE
    checkpoint: CK-RESET
    outcome: 'exact post-reset value of no-reset mmioBusy and perf pipelines'
    status: gap
    reason: '无复位流水寄存器在 reset 前后的期望值依赖内部子模块复位属性与 perf 事件定义 OP-06'
  - id: M-RESET-PIPELINE-INIT
    scenario: SC-RESET-PIPELINE
    checkpoint: CK-RESET
    outcome: 'initial register state under ENABLE_INITIAL_REG_ and RANDOMIZE_REG_INIT'
    status: gap
    reason: 'initial 块仅在 RANDOMIZE_REG_INIT 时随机初始化，启动初值合同未确认'
  - id: M-RESET-INFLIGHT-CANCEL
    scenario: SC-RESET-INFLIGHT
    checkpoint: CK-RESET
    outcome: 'in-flight transaction cancellation or retention on reset'
    status: gap
    reason: '在途事务遇 reset 的取消或保留语义 open，缺设计 owner 确认'
  - id: M-RESET-INFLIGHT-NEW-TX
    scenario: SC-RESET-INFLIGHT
    checkpoint: CK-RESET
    outcome: 'post-reset new transaction behavior after in-flight reset'
    status: gap
    reason: '在途复位后新事务与迟到响应规则 open'
  - id: M-RESET-RELEASE-TIMING
    scenario: SC-RESET-IDLE
    checkpoint: CK-RESET
    outcome: 'reset effective and release edge semantics for async versus no-reset registers'
    status: gap
    reason: 'reset 生效沿 释放沿及无复位寄存器排空规则未确认'
  - id: M-EXC-LOAD-FIELDS
    scenario: SC-EXC-LOAD
    checkpoint: CK-EXC
    outcome: 'ldExceptionInfo visible fields match original Load exception identity and values'
    status: planned
  - id: M-EXC-LOAD-NO-FALSE
    scenario: SC-EXC-LOAD
    checkpoint: CK-EXC
    outcome: 'non-exception Load produces no ldExceptionInfo valid'
    status: planned
  - id: M-EXC-STORE-FIELDS
    scenario: SC-EXC-STORE
    checkpoint: CK-EXC
    outcome: 'stExceptionInfo visible fields match original Store exception identity and values'
    status: planned
  - id: M-EXC-STORE-NO-FALSE
    scenario: SC-EXC-STORE
    checkpoint: CK-EXC
    outcome: 'non-exception Store produces no stExceptionInfo valid'
    status: planned
  - id: M-EXC-CROPPED-LOAD
    scenario: SC-EXC-LOAD
    checkpoint: CK-EXC
    outcome: 'full 24-bit exceptionVec and vaNeedExt vstart vl fields'
    status: gap
    reason: 'ldExceptionInfo 仅导出 10 位 exceptionVec 且缺 vaNeedExt vstart vl OP-01'
  - id: M-EXC-CROPPED-STORE
    scenario: SC-EXC-STORE
    checkpoint: CK-EXC
    outcome: 'Store GP address fields and remaining exceptionVec bits'
    status: gap
    reason: 'stExceptionInfo 仅导出 2 位 exceptionVec 且无 gpaddr isForVSnonLeafPTE OP-01'
  - id: M-EXC-PRIORITY
    scenario: SC-EXC-PRIORITY
    checkpoint: CK-EXC
    outcome: 'exception priority and timing relative to completion'
    status: gap
    reason: '异常优先级与完成退休流水关系未确认'
  - id: M-HINT-RELEASE-MATCH
    scenario: SC-HINT-RELEASE
    checkpoint: CK-HINT-WAKE
    outcome: 'release matching in-flight Load paddr permits expected progress'
    status: planned
  - id: M-HINT-RELEASE-NOMATCH
    scenario: SC-HINT-RELEASE
    checkpoint: CK-HINT-WAKE
    outcome: 'release with non-matching paddr does not unlock unrelated Load'
    status: planned
  - id: M-HINT-WAKEUP-MATCH
    scenario: SC-HINT-LOADWAKEUP
    checkpoint: CK-HINT-WAKE
    outcome: 'loadWakeup matching mshrId permits expected progress'
    status: planned
  - id: M-HINT-WAKEUP-NOMATCH
    scenario: SC-HINT-LOADWAKEUP
    checkpoint: CK-HINT-WAKE
    outcome: 'loadWakeup with non-matching mshrId does not unlock unrelated Load'
    status: planned
  - id: M-HINT-L2-MATCH
    scenario: SC-HINT-L2
    checkpoint: CK-HINT-WAKE
    outcome: 'l2_hint matching sourceId produces allowed progress or cancel'
    status: planned
  - id: M-HINT-L2-NOMATCH
    scenario: SC-HINT-L2
    checkpoint: CK-HINT-WAKE
    outcome: 'l2_hint with non-matching sourceId does not affect unrelated Load'
    status: planned
  - id: M-HINT-TLB-MATCH
    scenario: SC-HINT-TLB
    checkpoint: CK-HINT-WAKE
    outcome: 'tlb_hint and fast_tlb_hint matching id produce allowed replay or refill progress'
    status: planned
  - id: M-HINT-TLB-NOMATCH
    scenario: SC-HINT-TLB
    checkpoint: CK-HINT-WAKE
    outcome: 'tlb hint with non-matching id does not affect unrelated Load'
    status: planned
  - id: M-HINT-WAKEUPLRQ-MATCH
    scenario: SC-HINT-WAKEUP-LRQ
    checkpoint: CK-HINT-WAKE
    outcome: 'wakeupToLRQ matching sqIdx permits expected Load progress'
    status: planned
  - id: M-HINT-WAKEUPLRQ-NOMATCH
    scenario: SC-HINT-WAKEUP-LRQ
    checkpoint: CK-HINT-WAKE
    outcome: 'wakeupToLRQ with non-matching sqIdx does not unlock unrelated Load'
    status: planned
  - id: M-HINT-CANCEL
    scenario: SC-HINT-CANCEL-GAP
    checkpoint: CK-HINT-WAKE
    outcome: 'wakeupToLRQCancel cancellation behavior'
    status: gap
    reason: 'wakeupToLRQCancel 在顶层与 LoadQueue 均无端口 OP-03，无法驱动或观察'
  - id: M-HINT-SEMANTICS
    scenario: SC-HINT-L2
    checkpoint: CK-HINT-WAKE
    outcome: 'exact hint matching priority and effect latency'
    status: gap
    reason: 'hint wakeup release 匹配规则 取消优先级与效果延迟未确认'
  - id: M-PERF-REG-NO-ASYNC-CLEAR
    scenario: SC-PERF-PIPELINE
    checkpoint: CK-PERF
    outcome: 'io_perf_0..38_value are not asynchronously cleared by reset edge'
    status: planned
  - id: M-PERF-REG-NO-COMB
    scenario: SC-PERF-PIPELINE
    checkpoint: CK-PERF
    outcome: 'io_perf_0..38_value change only on clock edges and not combinationally with mid-cycle input changes'
    status: planned
  - id: M-PERF-RESET-HOLD
    scenario: SC-PERF-PIPELINE
    checkpoint: CK-PERF
    outcome: 'exact retained perf value across reset'
    status: gap
    reason: '无复位 perf 流水在 reset 后的保持值依赖子模块 perf 复位属性与事件历史 OP-06'
  - id: M-PERF-EVENT-COUNTS
    scenario: SC-PERF-EVENTS
    checkpoint: CK-PERF
    outcome: 'perf counter increments match event definitions'
    status: gap
    reason: '39 个 perf 事件定义未提供 FC-PERF open'
  - id: M-PERF-EVENT-MAP
    scenario: SC-PERF-EVENTS
    checkpoint: CK-PERF
    outcome: 'io_perf_0..26 Load and 27..38 Store mapping and 2-cycle phase'
    status: gap
    reason: 'perf 事件映射与两级流水相位未独立确认 OP-06'
  - id: M-PERF-SATURATION
    scenario: SC-PERF-EVENTS
    checkpoint: CK-PERF
    outcome: '6-bit counter overflow or saturation behavior'
    status: gap
    reason: '6 位计数器溢出饱和语义未确认'
scenarios:
  - id: SC-ENQ-GATE-LOAD
    requirement: FC-ENQ-GATE
    stimulus: '复位释放后 dispatch/LsqEnqCtrl 角色在 io_enq_req_i_valid=1 且 io_enq_needAlloc_i=2b01 的 posedge 向 DUT enq 端口送一笔 Load 请求，携带 uop robIdx/numLsElem 与 reqStartPtr_lqIdx、reqEndPtr_sqIdx；其余 lane valid=0 或 needAlloc=0；单周期有效负载，无 ready 握手'
    expected: 'LoadQueue 对该请求恰好分配一次，StoreQueue 不产生分配；后续查询、ldin 或恢复行为中可归因到该 robIdx/lqIdx 身份，且无效 lane 不改变公开状态'
    oracle: '独立 dispatch 分配账本加设计规格 FC-ENQ-GATE（inferred，无独立资料）'
    completion: '有界窗口内对应分支公开状态或后续可归因行为恰好变化一次；持续无变化判丢失并保留 FAIL；canAccept 等未导出信号不计已查'
    status: active
  - id: SC-ENQ-GATE-STORE
    requirement: FC-ENQ-GATE
    stimulus: '复位释放后 dispatch 在 io_enq_req_i_valid=1 且 io_enq_needAlloc_i=2b10 的 posedge 送一笔 Store 请求，携带 robIdx/numLsElem 与 reqEndPtr_sqIdx；单周期有效负载'
    expected: 'StoreQueue 恰好分配一次并更新可观察占用状态，如 io_sqEmpty 变化或后续 STA/STD/sbuffer 归属；LoadQueue 不分配'
    oracle: '独立 dispatch 分配账本加设计规格 FC-ENQ-GATE（inferred）'
    completion: '有界窗口内 Store 分支出现恰好一次可归因变化；无效负载不产生变化；未导出 canAccept 不计已查'
    status: active
  - id: SC-ENQ-GATE-MASK
    requirement: FC-ENQ-GATE
    stimulus: '在 io_enq_req_i_valid=0 时驱动合法形状 payload 且 io_enq_needAlloc_i 非零；另一拍在 valid=1 时设 io_enq_needAlloc_i=2b00；两种无效负载均为单周期事件'
    expected: '两拍均不对 LoadQueue 或 StoreQueue 产生分配，公开状态与后续行为不变'
    oracle: '设计规格 FC-ENQ-GATE 门控条件（inferred）加独立分配账本'
    completion: '有界观察窗口内无分配归属变化且无后续幽灵完成；出现任一分支变化判 FAIL'
    status: active
  - id: SC-ENQ-GATE-MULTILANE
    requirement: FC-ENQ-GATE
    stimulus: '同一 posedge 在多个 io_enq_req_i_valid lane 同时提交请求，混合 needAlloc=2b01 与 2b10，并包含 valid=0 的干扰 lane；各 lane payload 使用可区分 robIdx/lqIdx/sqIdx'
    expected: '每个有效 lane 只进入其 needAlloc 指定分支一次，无跨 lane 串扰、无漏分配、无额外分配'
    oracle: '独立逐 lane 分配账本加设计规格 FC-ENQ-GATE（inferred）'
    completion: '有界窗口内所有有效 lane 均可归因结清且无效 lane 无变化；任一串扰或丢失判 FAIL'
    status: active
  - id: SC-ENQ-GATE-DUAL
    requirement: FC-ENQ-GATE
    stimulus: '在合法 lane 上设置 io_enq_req_i_valid=1 且 io_enq_needAlloc_i 两位同时为 1，观察两分支是否同时分配'
    expected: '合法性与分配语义待设计 owner 确认，当前不定义 expected'
    oracle: '无独立依据；设计规格 3.3 仅列为接口域探针'
    completion: '取得 needAlloc 双位编码合同后定义成对实验与 expected；当前保持 gap，不计已验证'
    status: deferred
    reason: 'needAlloc 两位同时为 1 的合法编码与分配语义未确认，无法定义独立 expected'
  - id: SC-ALLOC-STATUS-PTR
    requirement: FC-ALLOC-STATUS
    stimulus: '复位释放后按合法流程提交 enq 分配、Load/Store 完成与 brqRedirect 恢复事件，并在每个 posedge 采样 io_sqEmpty、io_sqFull、io_lqDeqPtr_*、io_sqDeqPtr_*、io_issuePtrExt_*、io_toLsqEnqCtrl_*'
    expected: '指针与 deq/redirect 状态按独立队列账本顺序推进，分配/完成/恢复后不出现非法回退或幽灵跳变；toLsqEnqCtrl 恢复信号与内部取消范围一致'
    oracle: '独立队列占用与指针账本加设计规格 FC-ALLOC-STATUS（inferred）'
    completion: '每次分配/完成/恢复后有界窗口内公开状态稳定并与账本对齐；未导出 lqEmpty/lqFull 等保持 gap 不计已查'
    status: active
  - id: SC-ALLOC-STATUS-SQFULL
    requirement: FC-ALLOC-STATUS
    stimulus: '通过合法 enq/STA/STD 逐步增加 Store 队列占用，覆盖 0、1、边界与排空，逐 posedge 观察 io_sqEmpty 与 io_sqFull 并记录已接受 Store 数'
    expected: 'io_sqEmpty 仅在无在途 Store 时为 1，io_sqFull 仅在占用达到真实容量时为 1，二者不出现矛盾；排空后恢复 empty；精确容量值作为单独 gap'
    oracle: '独立占用账本加设计规格 FC-ALLOC-STATUS（inferred）；真实容量 LQ=120/SQ=64x2 未确认'
    completion: '每次占用变化逐拍对齐到 empty/full 稳定；排空后必须回到 empty；容量精确边界未确认前不宣称已查'
    status: active
  - id: SC-ALLOC-STATUS-MMIOBUSY
    requirement: FC-ALLOC-STATUS
    stimulus: '先以合法 MMIO Load/Store 活动使分支 mmioBusy 进入活动状态，在每个 posedge 采样 io_rob_mmioBusy，并在活动前后及 reset 边界观察输出'
    expected: 'io_rob_mmioBusy 为时钟沿寄存输出，不在拍间组合跳变，也不被 reset 异步清零；精确等于上一拍内部分支 OR 需要内部可见性，作为单独 gap'
    oracle: '设计规格 FC-ALLOC-STATUS 与 LsqWrapper.sv 1425-1426 的寄存属性（inferred）；分支 OR 输入未导出'
    completion: '寄存属性在事件与 reset 边界对照中成立；OR 对齐保持 gap；不把未导出内部分支当已观察'
    status: active
  - id: SC-RAW-QUERY-CONFLICT
    requirement: FC-RAW-QUERY
    stimulus: '建立已分配 Load 与真实 Store 状态后，NewLoadUnit 角色在 io_ldu_rawNukeQuery_l_req_valid=1 且携带匹配 robIdx/paddr/sqIdx/dataValid/mask/isRVC/ftqPtr/ftqOffset 的查询，在 req_valid 与 req_ready 同时为 1 的 posedge 记为接受'
    expected: '查询被接受恰好一次；冲突查询在后续拍产生可归因到该身份的可见后果，如 io_nuke_rollback_*、io_mdpTrain_* 或恢复信号；raw resp 缺失不作为直接结果'
    oracle: '独立 RAW 地址/mask/年龄冲突模型加设计规格 FC-RAW-QUERY（inferred）'
    completion: '有界窗口内出现可归因可见后果或由合法负对照证明无后果；仅 req_ready 或超时不判冲突；raw resp 保持 gap'
    status: active
  - id: SC-RAW-QUERY-NOCONFLICT
    requirement: FC-RAW-QUERY
    stimulus: '对同一已分配 Load 发送与真实 Store 地址/mask 不重叠或年龄顺序不冲突的 rawNukeQuery，其余身份字段与合法来源一致，req_valid 与 req_ready 握手'
    expected: '查询被接受一次且不产生针对该查询的 spurious rollback、mdpTrain 或恢复信号'
    oracle: '独立 RAW 冲突模型负对照加设计规格 FC-RAW-QUERY（inferred）'
    completion: '有界窗口内无归因于该查询的冲突后果，且该 Load 仍可正常完成；出现误触发判 FAIL'
    status: active
  - id: SC-RAW-QUERY-REVOKE
    requirement: FC-RAW-QUERY
    stimulus: '按真实撤销时序在 rawNukeQuery 上置 revokeLastCycle 或 revokeLastLastCycle；另在 req_valid=1 且 req_ready=0 的背压拍保持查询'
    expected: '撤销查询不产生冲突后果；未握手查询不视为已接受，直到 req_valid 与 req_ready 同时为 1 才生效'
    oracle: '独立接受/撤销账本加设计规格 FC-RAW-QUERY（inferred）'
    completion: '背压解除后按握手接受一次；被撤销或未接受查询在有界窗口内无可归因后果；撤销相位保持 gap'
    status: active
  - id: SC-RAR-QUERY-NUKE
    requirement: FC-RAR-QUERY
    stimulus: '已分配 Load 存在时，NewLoadUnit 在 io_ldu_rarNukeQuery_l_req_valid=1 送匹配 robIdx/paddr/lqIdx/dataValid/nc 的查询，在 req_valid 与 req_ready 同时为 1 的 posedge 记录；随后每个 posedge 观察 io_ldu_rarNukeQuery_l_resp_valid 与 resp_bits_nuke'
    expected: '已接受查询在有界窗口内恰好返回一次 resp_valid，且同 cache line 查询的 resp_bits_nuke 与独立 RAR 规则一致'
    oracle: '独立 RAR/release 规则加设计规格 FC-RAR-QUERY（inferred）'
    completion: '有界窗口内收到响应并比较 resp_nuke；响应丢失或重复判 FAIL；revoke/release 相位保持 gap'
    status: active
  - id: SC-RAR-QUERY-CONTROL
    requirement: FC-RAR-QUERY
    stimulus: '对同一已分配 Load 发送不同 cache line 的 paddr 查询与 nc=0/1 对照查询，其余字段合法，记录 req 握手与后续 resp_valid/resp_nuke'
    expected: '异线查询返回 resp_valid 且 resp_nuke=0；nc 变体响应符合独立 nc 规则，不出现误 nuke'
    oracle: '独立 RAR 规则负对照加设计规格 FC-RAR-QUERY（inferred）'
    completion: '每笔已接受对照查询有界窗口内收到一次响应并匹配；丢失或误 nuke 判 FAIL'
    status: active
  - id: SC-RAR-QUERY-REVOKE
    requirement: FC-RAR-QUERY
    stimulus: '按真实时序置 io_ldu_rarNukeQuery_l_revokeLastCycle 或 revokeLastLastCycle，并配合 io_release_valid 与 io_release_bits_paddr 的匹配或不匹配地址；另施加 req_ready=0 背压'
    expected: '撤销查询不产生 spurious nuke 响应；背压拍不接受查询；release 地址匹配规则按独立账本作用于对应 Load'
    oracle: '独立 release/revoke 账本加设计规格 FC-RAR-QUERY（inferred）'
    completion: '每笔已接受查询有界响应；被撤销或未接受查询无 nuke；release/revoke 相位关系保持 gap'
    status: active
  - id: SC-LDIN-SINGLE
    requirement: FC-LDIN
    stimulus: '已分配 Load 的 S3 窗口内，NewLoadUnit 在 io_ldu_ldin_l_valid=1 的单周期事件向 DUT 送完整 uop/robIdx/lqIdx/sqIdx、vaddr/fullva/paddr/gpaddr/mask、nc/mmio/memBackTypeMM 与 rep_info；无 ready 端口'
    expected: '该单周期事件恰好提交一笔 Load；后续在 replay、bypass、uncache、异常或队列状态端口出现可归因于同一身份的结果；不假设背压，不把未导出字段纳入证明'
    oracle: '独立 Load 身份账本加设计规格 FC-LDIN（inferred）；裁剪字段保持 gap'
    completion: '有界窗口内后续可见结果归因到该身份或按合法无结果路径结清；未导出 payload 字段保持 gap'
    status: active
  - id: SC-LDIN-REPINFO
    requirement: FC-LDIN
    stimulus: '在合法 S3 窗口向 ldin 送带 rep_info（mshr_id、need_rep、cause_0..12、tlb_id、tlb_full 等）以及 nc/mmio 变体的负载，保持身份与已分配 Load 一致'
    expected: 'nc/mmio 变体后续走 uncache/bypass 路径且身份一致；rep_info 到 replay/bypass 的具体 cause 映射待确认，不定义未经确认的 expected'
    oracle: '独立 Load/uncache 账本加设计规格 FC-LDIN（inferred）；rep_info cause 语义无独立依据'
    completion: 'nc/mmio 路径有界可归因；rep_info cause 映射保持 gap，不把裁剪字段计为已验证'
    status: active
  - id: SC-REPLAY-HANDSHAKE
    requirement: FC-REPLAY-OUT
    stimulus: '先通过合法 Load 活动使某笔 Load 进入可重放状态；消费端在 io_replay_l_ready=1 时等待 DUT 的 io_replay_l_valid，在 valid 与 ready 同时为 1 的 posedge 采样 40 个可见 payload 字段'
    expected: '该可重放 Load 恰好交付一次，entrance/accessType/uop 子集/vaddr/fullva/size/mask/mshrId/replayQueueIdx/forwardDChannel/uncacheReplay/ncReplay 与独立记录的原 Load 身份及元数据匹配'
    oracle: '独立 Load 与 replay 账本加设计规格 FC-REPLAY-OUT（inferred）'
    completion: '有界窗口内出现一次握手并逐字段比较；重复或丢失判 FAIL；未导出字段保持 gap'
    status: active
  - id: SC-REPLAY-BACKPRESSURE
    requirement: FC-REPLAY-OUT
    stimulus: '在可重放 Load 存在时先令 io_replay_l_ready=0 保持若干拍，再释放为 1；每个 posedge 记录 valid、ready 与 payload'
    expected: 'ready=0 期间不记为交付，payload 不丢失；ready 释放后恰好交付一次且字段与释放前保持的同一事务一致；精确保持或变化规则待确认'
    oracle: '独立 replay 账本加设计规格 FC-REPLAY-OUT（inferred）'
    completion: '背压解除后有界窗口内完成一次交付；丢失或重复判 FAIL；未 ready 保持规则保持 gap'
    status: active
  - id: SC-REPLAY-MULTILANE
    requirement: FC-REPLAY-OUT
    stimulus: '使多笔可重放 Load 同时存在并在 3 路 io_replay_l_ready 上分别施加不同背压节奏，记录每路 valid 与 ready 握手和 payload'
    expected: '各 lane 交付的 payload 与本 lane 对应的原 Load 身份一致，无跨 lane 混用、重复或丢失'
    oracle: '独立逐 lane replay 账本加设计规格 FC-REPLAY-OUT（inferred）'
    completion: '有界窗口内每笔可重放 Load 在各 lane 结清；出现串 lane 或重复判 FAIL'
    status: active
  - id: SC-FORWARD-HIT
    requirement: FC-FORWARD
    stimulus: '先通过合法 enq/STA/STD 建立真实 Store 状态；NewLoadUnit 在 io_forward_l_s0Req_valid=1 送 vaddr/sqIdx/size/loadWaitBit/loadWaitStrict/waitSqIdx，下一拍在同 lane 送 io_forward_l_s1Req_paddr 且 s1Kill=0，在 io_forward_l_s2Resp_valid 拍采样 43 个字段'
    expected: 'forwardMask 与 forwardData 逐字节匹配最年轻老 Store 的 PA 窗口与数据，forwardInvalid/matchInvalid/addrInvalid/dataInvalid 与独立 Store 账本一致'
    oracle: '独立 Store 字节/地址与年龄账本加设计规格 FC-FORWARD（inferred）'
    completion: '每个 s2Resp 必须对应此前合法 s0/s1 配对；有界窗口内逐字节核对命中结果；响应丢失判 FAIL；流水相位保持 gap'
    status: active
  - id: SC-FORWARD-MISS
    requirement: FC-FORWARD
    stimulus: '建立真实 Store 后，发送 vaddr 与所有在途 Store 地址不重叠的 forward s0Req 与配对 s1Req.paddr，s1Kill=0'
    expected: '不转发任何匹配字节，forwardMask 对应查询字节不置位，且不出现针对该查询的 forwardData 假数据'
    oracle: '独立地址窗口账本负对照加设计规格 FC-FORWARD（inferred）'
    completion: '有界窗口内出现 s2Resp 且无假转发；若出现匹配字节或数据泄漏判 FAIL'
    status: active
  - id: SC-FORWARD-INVALID
    requirement: FC-FORWARD
    stimulus: '构造合法但信息不完整或跨边界的 Store 状态：仅有 STA 无 STD、仅有部分数据、别名或跨字/跨页范围；随后发送匹配窗口的 forward s0/s1 查询，s1Kill=0'
    expected: '不完整 Store 不得转发假数据；invalid 相关标志与 sqIdx 双 flag 按独立规则给出，但精确 addrInvalid/dataInvalid/matchInvalid 分类待确认'
    oracle: '独立 Store 账本加设计规格 FC-FORWARD（inferred）；invalid 合同 open'
    completion: '有界窗口内 s2Resp 不出现假转发；invalid 精确分类保持 gap，不把未确认规则当固定 expected'
    status: active
  - id: SC-FORWARD-KILL
    requirement: FC-FORWARD
    stimulus: '在合法 forward s0Req 后下一拍同 lane 置 io_forward_l_s1Kill=1，并设置配对 s1Req.paddr；另做 s1Kill=0 的对照查询'
    expected: '被 kill 的 lane 查询不产生 s2Resp 或不被交付为有效转发结果；未 kill 对照正常产生 s2Resp'
    oracle: '独立查询账本加设计规格 FC-FORWARD（inferred）'
    completion: 'kill 后不得出现未授权响应；有界窗口内对照响应完成；kill 生效拍保持 gap'
    status: active
  - id: SC-BYPASS-NC
    requirement: FC-BYPASS
    stimulus: '产生真实 NC Load 并按合法 uncache 流程由外部返回数据与错误；NewLoadUnit 在 io_bypass_l_s0Req_valid=1 送 lqIdx 且 isNCReplay=1、isMMIOReplay=0，观察 io_bypass_l_s1Resp_valid 与 s2Resp_valid'
    expected: 's1Resp 的 paddr 与原 NC Load 物理地址一致；s2Resp 的 data 与独立 uncache 响应一致，nderr/derr 按可见字段记录；每路不串 lane'
    oracle: '独立 Load 与 uncache 响应账本加设计规格 FC-BYPASS（inferred）'
    completion: '每个合法 s0Req 有界窗口内产生 s1/s2 响应并配对比较；响应丢失判 FAIL；相位与错误映射保持 gap'
    status: active
  - id: SC-BYPASS-MMIO
    requirement: FC-BYPASS
    stimulus: '产生真实 MMIO Load 并按合法 uncache 流程返回响应；在 io_bypass_l_s0Req_valid=1 送对应 lqIdx 且 isMMIOReplay=1、isNCReplay=0'
    expected: 's1Resp 地址与 s2Resp 数据与独立 MMIO 响应一致；nderr/derr 来源映射待确认，不把未确认错误语义当固定 expected'
    oracle: '独立 Load 与 uncache 响应账本加设计规格 FC-BYPASS（inferred）'
    completion: '有界窗口内响应配对完成；数据错或串 lane 判 FAIL；错误映射保持 gap'
    status: active
  - id: SC-BYPASS-MULTILANE
    requirement: FC-BYPASS
    stimulus: '同时使 3 路 bypass 各自对应不同 lqIdx 的 NC 或 MMIO Load，在同一或相邻拍发 s0Req 并返回各自 uncache 响应'
    expected: '每路 s1/s2 响应只对应本路 lqIdx 的事务，无跨 lane 混用或重复'
    oracle: '独立逐 lane uncache 账本加设计规格 FC-BYPASS（inferred）'
    completion: '每路 s0Req 有界窗口内结清；串 lane 或丢失判 FAIL'
    status: active
  - id: SC-LRQ-ALLOC-SINGLE
    requirement: FC-LRQ-ALLOC
    stimulus: '已分配 Load 存在时，NewLoadUnit 在 io_lrqAlloc_l_valid=1 送 robIdx 与 lqIdx；每个 posedge 采样 io_lrqAllocIndex_l 与 io_lrqCreditUpdate_returned/snapshot_valid/snapshot_bits/borrowAllowed'
    expected: '分配索引与独立 LRQ credit 账本一致；returned、snapshot_valid、snapshot_bits 随分配与完成一致变化；精确延迟与 borrow 规则待确认'
    oracle: '独立 LRQ credit 账本加设计规格 FC-LRQ-ALLOC（inferred）'
    completion: '逐拍记录分配与 credit 直到无未偿分配；比较器用错误算法和成对控制自检；规则确认前不宣称已完全检查'
    status: active
  - id: SC-LRQ-ALLOC-MULTI
    requirement: FC-LRQ-ALLOC
    stimulus: '同一拍或相邻拍在 3 路 io_lrqAlloc_l_valid 上提交不同 robIdx/lqIdx 的合法分配请求，并继续到多笔在途'
    expected: '各 lane 获得唯一且与账本一致的 lrqAllocIndex，不出现重复索引或漏分配；credit 更新反映全部在途分配'
    oracle: '独立逐 lane LRQ credit 账本加设计规格 FC-LRQ-ALLOC（inferred）'
    completion: '所有合法分配在有界窗口内结清且索引唯一；重复或丢失判 FAIL'
    status: active
  - id: SC-LRQ-CREDIT-BOUNDARY
    requirement: FC-LRQ-ALLOC
    stimulus: '通过合法 Load 分配逐步逼近 LRQ credit 边界并触发完成归还，观察 snapshot_valid、snapshot_bits 与 borrowAllowed 在边界前后的变化'
    expected: 'snapshot 字段与独立账本在边界处一致；borrowAllowed 与耗尽规则待设计 owner 确认，不定义未经确认的边界值'
    oracle: '独立 LRQ credit 账本加设计规格 FC-LRQ-ALLOC（inferred）；borrow 规则 open'
    completion: '边界前后有界窗口内 snapshot 与账本一致；borrow 规则保持 gap'
    status: active
  - id: SC-STA-BASIC
    requirement: FC-STA
    stimulus: '已分配 Store 存在时，NewStoreUnit 在 io_sta_storeAddrIn_l_valid=1 的 posedge 送 sqIdx_value、fuOpType、robIdx、ftqPtr/ftqOffset/isRVC、tlbMiss、vaddr/paddr/mask/size/isHyper/wlineflag/isUnalign/cross16Byte/isLastRequest；同 lane 后续拍配 io_sta_storeAddrInRe_l_* 五个 S2 属性'
    expected: 'STA 与配对 S2 属性归属于该 Store 身份；后续 sbuffer、uncache 或 mdpTrain 行为可归因；sqIdx_value 通过外部代账本匹配当前在途 Store'
    oracle: '独立 Store 代账本与字节地址账本加设计规格 FC-STA（inferred）'
    completion: '每笔 Store 的 STA/S2 身份一致且有界可归因；后续状态与账本对齐；配对规则保持 gap'
    status: active
  - id: SC-STA-S2-PAIR
    requirement: FC-STA
    stimulus: '在 2 路 lane 上分别提交两笔不同 Store 的合法 STA，并在各自后续拍驱动对应 storeAddrInRe 五个属性，使两笔 Store 的 nc/mmio/memBackTypeMM/hasException/isLastRequest 可区分'
    expected: '每笔 Store 的 S2 属性只作用于同 lane 配对的前拍 STA，不串到另一笔 Store；无独立 valid 的 S2 依赖外部配对时序'
    oracle: '独立 Store 配对账本加设计规格 FC-STA（inferred）'
    completion: '两笔 Store 后续行为分别体现各自 S2 属性且无串扰；出现串扰判 FAIL；精确配对规则保持 gap'
    status: active
  - id: SC-STA-UQ
    requirement: FC-STA
    stimulus: '对合法未对齐 Store 在 io_sta_unalignQueueReq_l_valid=1 时送 sqIdx 双 flag 与 paddr；先在 DUT 的 io_sta_unalignQueueReq_l_ready=0 保持若干拍，再等待 ready=1 的握手沿'
    expected: '仅当 valid 与 ready 同时为 1 的 posedge 记为接受且恰好一次；ready=0 拍不改变队列状态，请求不丢失，背压解除后完成接受'
    oracle: '独立 UQ 握手账本加设计规格 FC-STA（inferred）'
    completion: '有界窗口内出现一次有效握手且字段匹配；未握手拍不写入；丢失或重复判 FAIL'
    status: active
  - id: SC-STD-BASIC
    requirement: FC-STD
    stimulus: '已分配 Store 存在时，NewStoreUnit 在 io_std_storeDataIn_l_valid=1 的单周期事件送 data[127:0]、fuOpType 与 sqIdx 双 flag；随后观察 io_sbuffer_req_* 与 io_forward_* 的数据输出'
    expected: '该 Store 的数据字节在后续 sbuffer 请求与 forwardData 中与输入逐字节一致，且只作用于该 Store 身份'
    oracle: '独立 Store 字节账本加设计规格 FC-STD（inferred）'
    completion: '有界窗口内数据在后续可见消费点体现且逐字节匹配；出现串扰或丢字节判 FAIL；写入延迟保持 gap'
    status: active
  - id: SC-STD-MULTILANE
    requirement: FC-STD
    stimulus: '同一拍或相邻拍在 2 路 io_std_storeDataIn_l_valid 上分别提交两笔不同在途 Store 的数据，使用可区分的 sqIdx 双 flag 与 data'
    expected: '每路数据只写入其 sqIdx 指定的 Store，后续 sbuffer 与 forward 中两笔数据互不串扰'
    oracle: '独立逐 lane Store 字节账本加设计规格 FC-STD（inferred）'
    completion: '两笔 Store 后续消费点分别匹配各自数据；任一串扰判 FAIL'
    status: active
  - id: SC-STD-IDENTITY
    requirement: FC-STD
    stimulus: '建立两笔在途 Store，使它们的 sqIdx_value 相同或相邻但 first_flag/second_flag 不同，分别向其合法双 flag 身份提交 STD 数据'
    expected: '双 flag sqIdx 精确选择对应在途 Store 代，数据不写入错误代或旧槽'
    oracle: '独立 Store 代账本加设计规格 FC-STD（inferred）'
    completion: '后续消费点只出现对应代的数据；写入错误代判 FAIL；代账外部规则保持 gap'
    status: active
  - id: SC-SBUF-HANDSHAKE
    requirement: FC-SBUF
    stimulus: '使已提交 Store 产生 io_sbuffer_req_l_valid；下游先令 io_sbuffer_req_l_ready=0 保持若干拍，再释放为 1，在 valid 与 ready 同时为 1 的 posedge 采样 vaddr/data/mask/addr/wline'
    expected: '每笔已提交 Store 恰好一次 sbuffer 握手交付，字段与独立 Store 账本逐字节/地址一致；背压期间请求保持且不丢不重'
    oracle: '独立 Store 字节/地址账本加设计规格 FC-SBUF（inferred）'
    completion: '背压解除后有界窗口内完成交付；丢失或重复判 FAIL；flush/force_write 合同保持 gap'
    status: active
  - id: SC-SBUF-MULTI
    requirement: FC-SBUF
    stimulus: '使两笔不同已提交 Store 分别占用 2 路 sbuffer 请求并施加不同 ready 节奏，逐 posedge 记录两路 valid/ready 与 payload'
    expected: '两路分别交付对应 Store 的完整字段，无跨 lane 混用、重复或丢失'
    oracle: '独立逐 lane Store 账本加设计规格 FC-SBUF（inferred）'
    completion: '有界窗口内两笔 Store 分别结清；串 lane 或丢重判 FAIL'
    status: active
  - id: SC-SBUF-FLUSH
    requirement: FC-SBUF
    stimulus: '在存在已提交 Store 与 sbuffer 请求时驱动外部输入 io_flushSbuffer_empty 并在每个 posedge 观察 DUT 输出 io_flushSbuffer_valid 与 io_force_write；同时保持 sbuffer ready 背压再释放'
    expected: 'flush 交互期间已提交 Store 不丢失不重复，sbuffer 请求最终完成；flushSbuffer valid/empty 与 force_write 的精确时序和含义待确认'
    oracle: '独立 Store 账本加设计规格 FC-SBUF（inferred）；flush 合同 open'
    completion: 'flush 前后有界窗口内所有已提交 Store 均结清；flush 精确合同保持 gap'
    status: active
  - id: SC-MDP-TRIGGER
    requirement: FC-MDP
    stimulus: '构造真实 Store 地址迟到或 Load 与 Store 冲突的合法序列，使训练条件成立；在 io_mdpTrain_valid 拍采样 ftqIdx_value/ftqOffset/isRVC/stFtqIdx_value/stFtqOffset/stIsRVC'
    expected: '真实触发条件下 io_mdpTrain_valid 在有界窗口内出现，可见 FTQ/RVC 字段与原 Load/Store 身份一致；触发条件与延迟待确认'
    oracle: '独立 FTQ 账本加设计规格 FC-MDP（inferred）；触发规则 open'
    completion: '有界窗口内出现触发且可见字段匹配；无触发条件不得出现；裁剪字段与触发规则保持 gap'
    status: active
  - id: SC-MDP-NOCONFLICT
    requirement: FC-MDP
    stimulus: '构造地址与数据均无迟到冲突的合法 Load/Store 序列作为负对照，其余身份与 FTQ 字段合法'
    expected: '不出现针对该序列的 io_mdpTrain_valid 输出'
    oracle: '独立 FTQ 账本负对照加设计规格 FC-MDP（inferred）'
    completion: '有界窗口内无 mdpTrain 触发；出现误触发判 FAIL'
    status: active
  - id: SC-UC-LOAD-REQ
    requirement: FC-UC-REQ
    stimulus: '通过合法 NC/MMIO Load 活动使 LoadQueue 产生真实 uncache 候选；在 io_uncache_req_valid 与 io_uncache_req_ready 同时为 1 的 posedge 采样 robIdx/cmd/addr/vaddr/data/mask/id/nc/memBackTypeMM；随后观察 busy 期间 req.valid'
    expected: '请求仅在 pendingstate 为 idle 时发出，字段与原 Load 身份一致；req.fire 后进入占用，busy 期间 req.valid=0；外部响应按协议返回后解除'
    oracle: '独立 Load 与 uncache 事务账本加设计规格 FC-UC-REQ（inferred）'
    completion: '有界窗口内请求握手且被对应 resp 结清；busy 期间再发请求判 FAIL；方向 is2lq 缺失保持 gap'
    status: active
  - id: SC-UC-STORE-REQ
    requirement: FC-UC-REQ
    stimulus: '通过合法 Store STA/STD 活动使 StoreQueue 产生真实 uncache 候选；在 io_uncache_req_valid 与 io_uncache_req_ready 同时为 1 的 posedge 采样请求字段并观察后续响应'
    expected: 'Store 请求字段与原 Store 身份一致且 cmd 固定为 1；请求按 pendingstate 规则发出与结清；Store 响应字段裁剪保持 gap'
    oracle: '独立 Store 与 uncache 事务账本加设计规格 FC-UC-REQ（inferred）'
    completion: '有界窗口内请求握手并结清；Store 分支响应 data/id/error/nderr 消费保持 gap 不计已查'
    status: active
  - id: SC-UC-ARBITRATION
    requirement: FC-UC-REQ
    stimulus: '使 Load 与 Store 两分支在同一拍都产生真实 uncache 候选，分别构造 Load 更老、Store 更老以及 robIdx flag/value/isFormer 完全相同的同身份平局；在 req 握手沿记录获选 robIdx 与字段'
    expected: '按 ROB flag/value/isFormer 年龄选择更老分支；同 ROB 身份平局时由 Store 获选；两分支最终各自在后续轮次得到服务'
    oracle: '独立年龄比较器与显式平局规则加设计规格 FC-UC-REQ（inferred）'
    completion: '有界窗口内观察到的获选身份与独立年龄/平局期望一致；两分支均结清；出现串单判 FAIL'
    status: active
  - id: SC-UC-SERIAL
    requirement: FC-UC-REQ
    stimulus: '在一笔 uncache 请求 fire 进入 busy 后保持两分支仍有候选，分别注入 io_uncache_idResp_valid 与 io_uncache_resp_valid 于不同拍，并让 is2lq 分别指向 Load 与 Store'
    expected: 'busy 期间 io_uncache_req_valid=0；io_uncache_idResp_valid 不解除等待；仅 io_uncache_resp_valid 在 busy 状态把 pendingstate 清回 idle；响应按各自 is2lq 路由'
    oracle: '独立 pendingstate 状态机与事务账本加设计规格 FC-UC-REQ（inferred）'
    completion: '逐拍核对 busy 抑制、idResp 不清除、resp 清除与路由归属；任何串单或提前再发判 FAIL'
    status: active
  - id: SC-UC-OUTSTANDING-NC
    requirement: FC-UC-REQ
    stimulus: '在 io_uncacheOutstanding=1 且请求 nc=1 时完成一次 req 握手，观察后续 pendingstate 行为；另做 io_uncacheOutstanding=0 或 nc=0 的对照请求'
    expected: 'outstanding 且 nc 请求 fire 后 pendingstate 保持 idle，允许后续请求；对照条件进入 busy 等待 resp'
    oracle: '独立状态账本加设计规格 FC-UC-REQ（inferred）'
    completion: '两组成对实验的后续 req.valid 与 resp 行为符合规则；异常进入 busy 判 FAIL'
    status: active
  - id: SC-UC-RESP-ROUTE
    requirement: FC-UC-REQ
    stimulus: '按合法 uncache 流程保存已接受请求的方向/mid/sid；让 io_uncache_idResp 与 io_uncache_resp 在不同拍到达且各自 is2lq 不同，分别指向不同原事务'
    expected: '每个响应按自身 is2lq 与已接受请求账本路由回对应分支，不按当前选择或最新请求定向，不串单或漏响应'
    oracle: '独立请求/响应配对账本加设计规格 FC-UC-REQ（inferred）'
    completion: '有界窗口内每个响应与对应请求配对结清；错路由或丢失判 FAIL'
    status: active
  - id: SC-UC-REQ-BACKPRESSURE
    requirement: FC-UC-REQ
    stimulus: '在有真实 uncache 候选时令 io_uncache_req_ready=0 保持若干拍，再释放为 1；逐 posedge 记录 io_uncache_req_valid 与 payload'
    expected: 'ready=0 期间不记为 fire，pendingstate 不提前进入 busy，请求 valid 与 payload 保持；ready 释放后恰好 fire 一次'
    oracle: '独立握手账本加设计规格 FC-UC-REQ（inferred）'
    completion: '背压解除后有界窗口内完成一次 fire；提前状态变化或重复 fire 判 FAIL'
    status: active
  - id: SC-UC-SID-REUSE
    requirement: FC-UC-REQ
    stimulus: '在 uncache 请求已发出后尝试复用 mid/sid 并返回迟到或已取消事务的响应，观察是否误配到新请求'
    expected: 'sid 复用与取消后返回的精确语义待设计 owner 确认，当前不定义 expected'
    oracle: '无独立依据；设计规格 8.2 列为候选缺口'
    completion: '取得 sid 复用与 cancelled return 合同后补充定向实验；当前保持 gap，不计已验证'
    status: deferred
    reason: 'sid_reuse 与 cancelled_return 未单列要求且缺独立合同'
  - id: SC-UC-MMIO-STORE
    requirement: FC-UC-MMIO
    stimulus: '提交合法 MMIO Store 使其产生 io_mmioStout_valid；外部先令 io_mmioStout_ready=0 保持若干拍再释放为 1，在握手沿采样 robIdx/exceptionVec_19/exceptionVec_7/debugInfo_isMMIO/debugInfo_isNCIO'
    expected: '每笔 MMIO Store 恰好一次握手交付，可见字段与原 Store 身份及异常位一致；背压期间不丢不重'
    oracle: '独立 Store/异常账本加设计规格 FC-UC-MMIO（inferred）'
    completion: '背压解除后有界窗口内完成交付；丢失或重复判 FAIL；未导出字段保持 gap'
    status: active
  - id: SC-UC-CMO-REQ
    requirement: FC-UC-MMIO
    stimulus: '提交合法 CMO 操作使其产生 io_cmoOpReq_valid；外部先令 io_cmoOpReq_ready=0 再释放为 1，在握手沿采样 opcode 与 address'
    expected: '每笔 CMO 操作恰好一次 cmoOpReq 握手，address 与原事务一致，opcode 编码待确认；背压期间不丢不重'
    oracle: '独立 CMO 事务账本加设计规格 FC-UC-MMIO（inferred）'
    completion: '背压解除后有界窗口内完成请求握手；丢失或重复判 FAIL；opcode 映射保持 gap'
    status: active
  - id: SC-UC-CMO-RESP
    requirement: FC-UC-MMIO
    stimulus: '在 CMO 请求握手后延迟若干拍由外部驱动 io_cmoOpResp_valid 与 denied/corrupt，等待 DUT 的 io_cmoOpResp_ready 并记录握手沿'
    expected: '每个 CMO 响应在 valid 与 ready 同时为 1 的 posedge 被消费一次并与请求配对；denied/corrupt 对后续 Store 完成与优先级的影响待确认'
    oracle: '独立 CMO 配对账本加设计规格 FC-UC-MMIO（inferred）'
    completion: '响应按请求配对且有界完成；错配对或丢失判 FAIL；错误后果保持 gap'
    status: active
  - id: SC-UC-CMO-ERR-HOLD
    requirement: FC-UC-MMIO
    stimulus: '向 CMO 响应注入 denied 或 corrupt 并观察该 Store 后续写回与保持行为直到 WB'
    expected: 'denied/corrupt 保持至 Store WB 的规则未单列要求，当前不定义 expected'
    oracle: '无独立依据；设计规格 8.2 列为候选缺口'
    completion: '取得 Cache denied/corrupt 保持合同后补充定向实验；当前保持 gap，不计已验证'
    status: deferred
    reason: 'Cache denied corrupt 保持至 WB 的规则未单列要求且缺独立合同'
  - id: SC-REDIR-PARTIAL
    requirement: FC-REDIR
    stimulus: '建立多笔在途 Load/Store，其中部分较老事务已完成、部分年轻后缀可取消；ROB 在 io_brqRedirect_valid=1 的 posedge 送 level 与 robIdx(flag,value,isFormer)；随后每拍观察 io_nuke_rollback_0/1_*、io_nack_rollback_0_*、io_toLsqEnqCtrl_* 与后续完成'
    expected: '受影响年轻后缀被取消且不产生幽灵完成或写回；未受影响老事务继续正确完成；nuke/nack rollback 可见字段与独立账本匹配；redirect 指针与 recoverStall 指向一致恢复位置'
    oracle: '独立 ROB/队列账本与取消规则加设计规格 FC-REDIR（inferred）'
    completion: 'redirect 后有限窗口内受影响事务结清、恢复指针稳定、无幽灵完成；裁剪字段保持 gap'
    status: active
  - id: SC-REDIR-RETIRED-STORE
    requirement: FC-REDIR
    stimulus: '先让一笔较老 Store 合法退休并产生其应保留副作用，再建立年轻可取消后缀，施加 brqRedirect 取消后缀'
    expected: '已退休 Store 的副作用保留，年轻后缀取消且无幽灵完成或额外写回'
    oracle: '独立 ROB/队列账本加设计规格 FC-REDIR（inferred）'
    completion: '有限窗口内已退休副作用仍在且后缀无幽灵；误取消或幽灵判 FAIL'
    status: active
  - id: SC-REDIR-ALL
    requirement: FC-REDIR
    stimulus: '在存在多笔在途 Load/Store 时施加 level 使全部在途事务取消的 brqRedirect，随后提交新的合法 enq 与 Load/Store 活动'
    expected: '全部在途事务取消且无幽灵完成；恢复指针回到取消后位置；后续新分配与查询可正常完成'
    oracle: '独立 ROB/队列账本加设计规格 FC-REDIR（inferred）'
    completion: '取消后有限窗口内队列稳定且新事务完成；幽灵或新事务失败判 FAIL'
    status: active
  - id: SC-REDIR-CONCURRENT
    requirement: FC-REDIR
    stimulus: '在 brqRedirect 有效拍同时提交新的合法 enq、ldin 或 STA/STD 请求，构造重定向与新请求并发的合法序列'
    expected: '不出现幽灵完成或非法完成顺序；并发请求按确定优先级与独立账本一致；精确优先级待确认'
    oracle: '独立 ROB/队列账本加设计规格 FC-REDIR（inferred）'
    completion: '并发后有限窗口内无幽灵且合法请求结清；优先级精确规则保持 gap'
    status: active
  - id: SC-REDIR-SENT-BUFFERED
    requirement: FC-REDIR
    stimulus: '在 redirect 时存在已发送或已缓冲的 Load 以及同槽复用情形，观察其在 redirect 后继续出现与完成'
    expected: 'sent/buffered Load 在 redirect 后的继续出现与同槽复用完成规则未单列要求，当前不定义 expected'
    oracle: '无独立依据；设计规格 8.2 列为候选缺口'
    completion: '取得 sent/buffered Load 与同槽复用合同后补充定向实验；当前保持 gap'
    status: deferred
    reason: 'sent_load buffered_load 在 redirect 后继续出现及同槽复用完成未单列要求'
  - id: SC-RESET-IDLE
    requirement: FC-RESET
    stimulus: '在空闲状态（pendingstate idle、队列空）施加异步高有效 io_reset=1 若干拍后释放，随后提交合法 enq 与 Load 活动'
    expected: 'reset 期间无 spurious uncache_req_valid、rollback 或异常输出；释放后 pendingstate 为 idle，新的合法事务可正常发起并完成；无复位流水不被假设为 0'
    oracle: '设计规格 FC-RESET 与 LsqWrapper.sv 1506-1518 复位属性（inferred）；完整 reset 合同 open'
    completion: 'reset 前后逐拍无虚假输出且新事务有界完成；精确释放沿与无复位保持值保持 gap'
    status: active
  - id: SC-RESET-PIPELINE
    requirement: FC-RESET
    stimulus: '先以合法活动填充无复位流水（io_rob_mmioBusy 与 io_perf_0..38_value 及数据通路），在活动后施加 io_reset=1 并观察每个 posedge 与 reset 边沿的输出变化'
    expected: '无复位流水寄存器不被 reset 异步清零，也不产生 spurious valid 脉冲；精确 reset 后保持值依赖内部子模块复位属性与事件定义，作为 gap'
    oracle: '设计规格 FC-RESET 与 OP-06（open）'
    completion: 'reset 边沿无虚假输出且无异步清零；精确保持值与 initial 块初值保持 gap'
    status: active
  - id: SC-RESET-INFLIGHT
    requirement: FC-RESET
    stimulus: '在 pendingstate busy、存在在途 Load/Store 与外部未返回 uncache 响应时施加 io_reset=1，释放后提交新事务并处理迟到外部响应'
    expected: '在途事务取消或保留、迟到响应处理与复位后新事务语义待设计 owner 确认，当前不定义 expected'
    oracle: '无独立依据；设计规格 FC-RESET basis open'
    completion: '取得 reset 对在途事务与迟到响应的合同后补定向实验；当前保持 gap'
    status: deferred
    reason: '在途事务遇 reset 的取消或保留语义及迟到响应规则 open'
  - id: SC-EXC-LOAD
    requirement: FC-EXC
    stimulus: '通过合法 NC Load（ldin nc=1、rep_info cause_0=1、exceptionVec=0）走共享 uncache 请求/idResp/resp 流程，resp 分别返回 error=1/nderr=0 与 error=0/nderr=1 并用 bypass s0Req 写回；另做无异常缓存 Load 对照；在 io_ldExceptionInfo_valid 拍采样字段'
    expected: 'uncache Load 写回在有限窗口内产生 io_ldExceptionInfo_valid，robIdx/vaddr(=fullva)/isHyper/gpaddr/isForVSnonLeafPTE 与原 Load 一致，exceptionVec_19=error、exceptionVec_5=nderr、其余可见异常位为 0；无异常缓存 Load 对照不产生输出'
    oracle: '独立 uncache 响应错误账本加设计规格 FC-EXC（inferred）与 INT-EXCEPTION（MMIO/NC 错误透传）'
    completion: '异常输出有界出现且可见字段匹配；无异常对照无误输出；裁剪字段保持 gap'
    status: active
  - id: SC-EXC-STORE
    requirement: FC-EXC
    stimulus: '在合法 Store 的 STA 属性 storeAddrInRe_hasException 置位或异常可见位（19,7）置位并携带 vaddr/isHyper；另做无异常对照 Store；在 io_stExceptionInfo_valid 拍采样字段'
    expected: '异常 Store 在有限窗口内产生 io_stExceptionInfo_valid 且可见字段（robIdx/2 位 exceptionVec/vaddr/isHyper）与原事务一致；无异常对照不产生输出'
    oracle: '独立 Store 异常账本加设计规格 FC-EXC（inferred）'
    completion: '异常输出有界出现且可见字段匹配；无异常对照无误输出；裁剪字段保持 gap'
    status: active
  - id: SC-EXC-PRIORITY
    requirement: FC-EXC
    stimulus: '构造多笔 Load/Store 同时或相邻异常并与完成/退休交错，观察异常输出顺序与时机'
    expected: '异常优先级与完成退休流水关系未确认，当前不定义 expected'
    oracle: '无独立依据；设计规格 FC-EXC next_action 列出待确认'
    completion: '取得异常优先级与时机合同后补定向实验；当前保持 gap'
    status: deferred
    reason: '异常优先级与完成退休流水关系未确认'
  - id: SC-HINT-RELEASE
    requirement: FC-HINT-WAKE
    stimulus: '使一笔在途 Load 等待在 io_release_bits_paddr 对应地址上；外部在 io_release_valid=1 时送匹配地址，另做不匹配地址对照；观察后续 replay/uncache/完成状态'
    expected: '匹配地址使对应 Load 获得允许进展；不匹配地址不解锁无关 Load'
    oracle: '独立地址匹配账本加设计规格 FC-HINT-WAKE（inferred）'
    completion: '匹配输入有界产生允许进展且不匹配无效果；精确延迟保持 gap'
    status: active
  - id: SC-HINT-LOADWAKEUP
    requirement: FC-HINT-WAKE
    stimulus: '使在途 Load 等待某 mshrId；外部在 io_loadWakeup_l_valid=1 时送匹配 mshrId，另送不匹配 mshrId 对照'
    expected: '匹配 mshrId 使对应 Load 获得允许进展；不匹配不解锁无关 Load'
    oracle: '独立 mshr 匹配账本加设计规格 FC-HINT-WAKE（inferred）'
    completion: '匹配有界进展且不匹配无效果；规则与延迟保持 gap'
    status: active
  - id: SC-HINT-L2
    requirement: FC-HINT-WAKE
    stimulus: '对在途 Load 注入 io_l2_hint_l_valid=1 且 sourceId/isKeyword 匹配或故意不匹配的 hint，观察后续 replay/uncache/完成状态'
    expected: '匹配 hint 产生允许的进展或取消；不匹配 sourceId 不影响无关 Load'
    oracle: '独立 hint 匹配账本加设计规格 FC-HINT-WAKE（inferred）'
    completion: '匹配有界效果且不匹配无效果；精确规则与优先级保持 gap'
    status: active
  - id: SC-HINT-TLB
    requirement: FC-HINT-WAKE
    stimulus: '对在途 Load 注入 io_tlb_hint_resp_valid 与 id/replay_all 匹配或不匹配，以及 io_fast_tlb_hint_valid 与 id 匹配或不匹配，观察后续行为'
    expected: '匹配 id 的 tlb hint 产生允许的 replay 或 refill 进展；不匹配 id 不影响无关 Load'
    oracle: '独立 tlb 匹配账本加设计规格 FC-HINT-WAKE（inferred）'
    completion: '匹配有界进展且不匹配无效果；精确规则保持 gap'
    status: active
  - id: SC-HINT-WAKEUP-LRQ
    requirement: FC-HINT-WAKE
    stimulus: '使在途 Load 等待某 waitSqIdx；外部在 io_wakeupToLRQ_l_valid=1 时送匹配 sqIdx 双 flag/value，另送不匹配 sqIdx 对照'
    expected: '匹配 sqIdx 使对应 Load 获得允许进展；不匹配不解锁无关 Load；wakeupToLRQCancel 无端口不驱动'
    oracle: '独立 sqIdx 匹配账本加设计规格 FC-HINT-WAKE（inferred）'
    completion: '匹配有界进展且不匹配无效果；wakeupToLRQCancel 保持 gap'
    status: active
  - id: SC-HINT-CANCEL-GAP
    requirement: FC-HINT-WAKE
    stimulus: '尝试覆盖 wakeupToLRQCancel 取消行为，但实际顶层与 LoadQueue 均无该端口，当前无法驱动'
    expected: '取消行为语义与观察点待上层导出或设计 owner 确认，当前不定义 expected'
    oracle: '无独立依据；OP-03 记录端口缺失'
    completion: '取得端口或上层合同后补定向实验；当前保持 gap，不计已验证'
    status: deferred
    reason: 'wakeupToLRQCancel 在顶层与 LoadQueue 均无端口，无法驱动或观察'
  - id: SC-PERF-PIPELINE
    requirement: FC-PERF
    stimulus: '先以合法活动填充 perf 流水，再在拍间施加 io_reset=1 并在一个周期内改变输入引脚，观察 io_perf_0..38_value 是否被异步清零或组合跟随'
    expected: 'io_perf_0..38_value 只在时钟沿寄存更新，不被 reset 异步清零，也不随 mid-cycle 输入组合跳变；精确事件计数与 reset 后保持值待确认'
    oracle: '设计规格 FC-PERF 与 LsqWrapper.sv 1427-1504 寄存属性（inferred/open）'
    completion: '寄存与无异步清零属性在成对观察中成立；事件定义与保持值保持 gap'
    status: active
  - id: SC-PERF-EVENTS
    requirement: FC-PERF
    stimulus: '运行可产生各类 Load/Store 事件的合法场景，逐拍采样 io_perf_0..38_value 并与独立事件计数按两级流水对齐'
    expected: '39 个 perf 事件定义、Load/Store 映射、两级相位与 6 位溢出规则均待设计 owner 确认，当前不定义 expected'
    oracle: '无独立依据；FC-PERF basis open'
    completion: '取得 perf 事件定义与流水相位后补定向比较；当前保持 gap，不声称已检查'
    status: deferred
    reason: '39 个 perf 事件定义、映射与溢出语义未提供'
```

## 7. 实现与检查（计划）

后续实现阶段按本规格在 ut_project/env 建立事务接口与监视器，在 ut_project/tests 编写用例并用 ut_check 的第一个参数引用本文件 behavior_matrix 的 id；每个 planned 单元必须在真实 DUT 比较位置调用，不能传两份预期或用常量代替 DUT 快照。驱动、采样和比较复用 Toffee 的 Driver、Monitor、Scoreboard 与覆盖组件。每个场景用 pytest 标记关联 scenario id，但标记不代表实际观察或比较已经发生。

计划的一致性自检在 tests 或 coverage 实现中检查：behavior_matrix 的 scenario 与 checkpoint 必须属于同一 FC；每个 scenario 与每个 CK 都有处置；planned 只出现在 active 场景；gap 行有非空 reason；scenario、checkpoint、FC 引用均可解析；覆盖 collection 与矩阵 id 对账。该自检只证明资料关联一致，不证明 oracle、实际比较或行为全集正确。

本阶段未实现测试、未运行 DUT、未产生覆盖产物。后续每个 active 场景的实际 PASS 或 FAIL 只能来自真实 RunToffee 运行，并在 docs/reviews 或交付报告引用同轮 run 与 nodeid。

## 8. 退出与残余

本阶段退出条件是 verification 规格包含 LsqWrapper 的完整 scenarios 与 behavior_matrix，覆盖 7 FG、20 FC、20 CK，并保留所有 inferred/open 与观察缺口。当前没有执行任何场景，因此没有可宣称的硬件通过范围。

残余与关闭条件如下：

- R-001 缺独立资料：documents={}，全部 oracle 为 inferred 或 open；需设计 owner 提供本地规格并重启任务重新 inspect，才能升级为 confirmed。
- R-003 端口裁剪：联合 canAccept、lqEmpty/lqFull/lq_rep_full/physicalStoreQueueFull/rarValidCount、raw resp、replay 裁剪字段、Store uncache 响应字段、rollback/mdpTrain 不对称字段、wakeupToLRQCancel、flushSbuffer.isCmo 等在本层不可驱动或不可观察；需上层承接或补导出。
- R-004 reset 语义：在途事务取消/保留、迟到响应与无复位流水保持值保持 gap；需设计 owner 确认 reset 合同。
- R-005 perf 语义：39 个 perf 事件定义、映射、两级相位与溢出规则缺失；需事件定义资料。
- R-007 容量与回绕：LQ=120、SQ=64x2 等真实容量和回绕未确认；需独立资料或上层合同。
- R-008 观察裁剪：OP-01 到 OP-10 列出的字段裁剪保持 gap，不计 checked。
- 候选缺口：容量/回绕、退休完成前缀、strict/head/specialMode、sid_reuse/cancelled_return、Cache denied/corrupt 保持至 WB、stress/fair_drain 未单列 FC/CK；在取得独立资料前保持未证明，不冒充已覆盖。

所有 active 场景仍为待执行（planned），所有 deferred 场景与 gap 行不计为已验证。只有后续在真实 native DUT 上执行全部 active 场景、以独立 expected 完成比较并按本规格审阅残余后，才可能形成硬件通过交付；否则只能按报告交付如实披露有限范围。
