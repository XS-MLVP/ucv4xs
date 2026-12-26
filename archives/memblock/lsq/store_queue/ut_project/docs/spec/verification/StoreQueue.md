
# StoreQueue 验证规格

## 1. 范围、来源与行为划分

本文件细化 `StoreQueue` 的验证场景与结果矩阵。设计依据见 `ut_project/docs/spec/design/StoreQueue.md`：本轮资料模式为 `derive`，`UTProject(action="inspect")` 的 `documents` 为空，没有启动时已提供的独立输入文档；所有要求沿用设计规格的 `inferred/open` 依据，不冒充 `confirmed`。验证判据来自外部输入历史、公开端口协议与独立软件/协议模型，不读取 DUT 内部寄存器或内部状态作为预期。

本层按 13 个功能组、30 个 FC、30 个 CK 组织。每个 FC 至少有一个 `active` 场景；场景与 CK 同属一个 FC，每个最少必验结果在 `behavior_matrix` 中单独成行。以下行为使用硬件事务描述：上游 producer 角色在 `clock` 上升沿通过对应端口送输入，下游 consumer 角色在指定采样沿检查输出。`reset` 为异步高有效。含 `ready` 的输出接口只在 `valid && ready` 的上升沿记为完成；valid-only 输入在其 `valid` 上升沿采样；保持型有效电平需在背压期间逐拍保持；`io_fromStoreUnit_unalignQueueReq_*_ready`、`io_sqEmpty` 等为组合/寄存器路径按设计规格指定相位核对；`io_toLoadQueue_*ReadyVec_*` 较内部逐槽状态晚一拍，`io_forward_*_s2Resp` 相对 `s0Req.valid` 固定两拍。

## 2. 行为族 × 结果域概览

| 功能组 | FC / CK | 主要结果域 | 场景 |
|---|---|---|---|
| FG-CLK-RESET | FC-CLK-RESET / CK-CLK-RESET | 空/活动复位、旧输出清零、新 UID 完成；外部账本同步出域 | S-RESET-IDLE、S-RESET-ACTIVE |
| FG-CLK-RESET | FC-LEGAL-DOMAIN / CK-LEGAL-DOMAIN | 合法历史结清；越域探针单列；缺 producer 合同 gap | S-LEGAL-HISTORY |
| FG-DISPATCH | FC-DISPATCH-LANES / CK-DISPATCH-LANES | lane 过滤与顺序、无副作用、内部快照 gap、接受门控 gap | S-DISPATCH-SPARSE、S-DISPATCH-GATE |
| FG-DISPATCH | FC-DISPATCH-MULTIFLOW / CK-DISPATCH-MULTIFLOW | 0/多 flow、最后 flow 退休、上限参数 gap | S-DISPATCH-MULTIFLOW |
| FG-PERMIT | FC-PERMIT-COMMIT / CK-PERMIT-COMMIT | 未许可禁写、前缀提交、内部宽度 gap | S-PERMIT-COMMIT-BOUNDARY |
| FG-PERMIT | FC-PERMIT-SPECIAL / CK-PERMIT-SPECIAL | 特殊项无提前消费、响应后写回 | S-PERMIT-SPECIAL |
| FG-RETIRE | FC-RETIRE-EMPTY / CK-RETIRE-EMPTY | 中间态 empty=false、fire 前保持、fire 后更新、可见性出域 | S-RETIRE-EMPTY-MID |
| FG-RETIRE | FC-RETIRE-ONCE / CK-RETIRE-ONCE | 每 UID 恰好一次、无重复/额外输出 | S-RETIRE-ONCE-MIXED |
| FG-CREDIT | FC-CREDIT-PREFIX / CK-CREDIT-PREFIX | 普通唯一消耗、特殊不消耗、跨 16B 尾段、T+1 相位、旧普通阻断、vecInactive gap | S-CREDIT-PREFIX-MIXED、S-CREDIT-SPECIAL-ORDER、S-CREDIT-VECINACTIVE |
| FG-CREDIT | FC-CREDIT-MULTI / CK-CREDIT-MULTI | 前序 flow 不提前退休、最后 flow 退休、后续 uop 启动 | S-CREDIT-MULTI-FLOW |
| FG-READY | FC-READY-STA / CK-READY-STA | STA/STD 写入、tlbMiss/isLastRequest、Re 配对属性 | S-READY-STA-WRITE、S-READY-STA-ATTR |
| FG-READY | FC-READY-VEC / CK-READY-VEC | 洞阻断、位图一拍相位、补洞跨窗口回绕、边界约束 | S-READY-VEC-HOLE |
| FG-WRITE | FC-WRITE-SBUF / CK-WRITE-SBUF | 对齐写载荷、背压保持、端口顺序、真实 fire 释放 | S-WRITE-SBUF-BASE |
| FG-WRITE | FC-WRITE-SPLIT / CK-WRITE-SPLIT | 旋转、16B 拆分、跨页第二 PA、wline、可见性出域 | S-WRITE-SPLIT-BOUNDARY |
| FG-WRITE | FC-WRITE-UQ / CK-WRITE-UQ | ready 条件、2 项顺序、redirect 取消与复用、redirect 当拍 ready=0 | S-WRITE-UQ-FIFO |
| FG-FORWARD | FC-FWD-PIPE / CK-FWD-PIPE | 两拍响应、s1Kill 撤销、连续查询、无 s1Resp | S-FWD-PIPE-TIMING |
| FG-FORWARD | FC-FWD-MATCH / CK-FWD-MATCH | 最年轻 older、无匹配/无效排除、multi-hit 重放、CBO/UQ/跨页 | S-FWD-MATCH-ORDER、S-FWD-MATCH-SPECIAL |
| FG-FORWARD | FC-FWD-OUT / CK-FWD-OUT | 字节提取、dataInvalid、addrInvalid/waitSqIdx、VA/PA 不一致重放 | S-FWD-OUT-PA/DATA |
| FG-SPECIAL | FC-SPECIAL-NC / CK-SPECIAL-NC | NC idResp(!is2lq) 结束、MMIO resp→WB、背压、错误/ID 观察 gap | S-SPECIAL-NC-FLOW |
| FG-SPECIAL | FC-SPECIAL-CBO / CK-SPECIAL-CBO | 四类 CBO、flush/drain、DCache denied/corrupt 映射、TLB miss gap | S-SPECIAL-CBO-FLOW |
| FG-SPECIAL | FC-SPECIAL-EXC / CK-SPECIAL-EXC | 异常项无写副作用、已导出字段报告保持、未导出字段 gap | S-SPECIAL-EXC-ITEM |
| FG-SPECIAL | FC-SPECIAL-WB / CK-SPECIAL-WB | WB 背压稳定、恰好一次、exceptionInfo 同轮、forceWrite 阈值 open | S-SPECIAL-WB-BACKPRESSURE |
| FG-ZERO | FC-ZERO-SEQ / CK-ZERO-SEQ | 零写先行、wline、flush/drain 后 WB/释放、零写无普通 credit | S-ZERO-ORDER |
| FG-RECOVER | FC-RECOVER-PROTO / CK-RECOVER-PROTO | stall/ptr 协议、胜利尾、连续 redirect、level/isFormer 与拍数 gap | S-RECOVER-PROTO-TRANSITION |
| FG-RECOVER | FC-RECOVER-REUSE / CK-RECOVER-REUSE | 取消无 ghost、幸存保持、同槽新 UID 一次、重发合同 gap | S-RECOVER-REUSE-SAME-SLOT |
| FG-RECOVER | FC-RECOVER-UQ / CK-RECOVER-UQ | redirect 取消 flag 边界、ready=0、幸存顺序、复用第二 PA、forward 不命中 | S-RECOVER-UQ-CANCEL |
| FG-CAPACITY | FC-CAP-FULL / CK-CAP-FULL | 容量内不越代不丢失、full 释放后新 UID、精确阈值/参数 gap | S-CAP-FULL-BOUNDARY |
| FG-CAPACITY | FC-CAP-DRAIN / CK-CAP-DRAIN | 全部 UID 一次完成并排空、forceWrite/上界 gap | S-CAP-DRAIN-MIXED |
| FG-CONCURRENT | FC-CONCURRENT / CK-CONCURRENT | 独立 UID/地址/数据账本逐笔、抽样策略与合同 gap | S-CONCURRENT-MIXED |
| FG-CONCURRENT | FC-FAULT / CK-FAULT | 合法域不变量、非法探针出域、不可达条件 gap | S-FAULT-INVARIANTS |

## 3. 独立 oracle 来源、适用域与区分性

预期只从公开端口输入历史、已声明的设计规格语义与独立协议/软件模型建立；没有 `confirmed` 独立文档，以下全部来源为 `inferred` 或 `open`，运行报告必须保留该依据状态。

| Oracle 域 | 预期来源与依据 | 适用域 | 代表性错误算法与区分样本 |
|---|---|---|---|
| lane/flow 分配 | 独立虚拟队列 uop 与物理 flow 账本（FC-DISPATCH-*，inferred） | 8 lane 合法 dispatch 与多 flow | 把 needAlloc=0 也分配、按 lane 逆序或不压缩；用稀疏 valid/needAlloc 与不同 numLsElem 区分 |
| 许可/退休/完成 | 独立许可边界与 UID 完成账本（FC-PERMIT-*、FC-RETIRE-*，inferred） | 普通/特殊项、下游背压 | 未获许可即写、普通提前退休阻塞被误释放、重复写回；用延迟 ROB head、Sbuffer 背压与多圈回绕区分 |
| credit/前缀 | 独立余额与前缀账本，跨 16B 仅尾段 1 credit、T+1 可见（FC-CREDIT-*，inferred） | 混合前缀与多 flow | 特殊项也扣 credit、当拍 fire 当拍扣、跨 16B 两段各扣 1、只看 sqDeqPtr 不看真实 fire；用特殊项混排、尾段时序和旧普通背压年轻 NC 完成探针区分 |
| 写请求/拆分 | 独立原始字节、掩码、页/16B 边界拆分与 UQ 2 项 FIFO 模型（FC-WRITE-*、FC-READY-*，inferred） | size/offset/跨页/连续向量 | 未旋转、错误减半宽 mask、第二页 PA 取错、cached 预测 paddrHigh+16 覆盖 UQ 条目、wline 误置；用跨页匹配/不匹配 sqIdx 与跨 16B 样本区分 |
| forward | 独立年龄序、字节范围、VA/PA 匹配模型，选择最年轻 older（FC-FWD-*，inferred） | 3 路查询、CBO、UQ 第二页 | 选最老候选、把年轻当 older、multi-hit 取部分值、非 zero CBO 返回数据、VA/PA 不一致不标 matchInvalid；用反转年龄/多候选不全覆盖/PA alias 历史区分 |
| 特殊情况 | 独立 NC/MMIO/CBO/zero 状态机与已导出字段账本（FC-SPECIAL-*、FC-ZERO-*，inferred/open） | 请求/响应/WB 背压、flush/drain、异常 | 请求重复发、响应只消费一次误释放、denied/corrupt 不保持到 WB、zero 零写前 WB 或零写产生普通 credit；用受控响应顺序与背压区分 |
| 恢复 | 独立取消/新 owner 和 UQ 取消模型（FC-RECOVER-*，open） | 合法前拍 dispatch 后 redirect | 取消项仍写出/命中、UQ flag 边界漏取消、redirect 当拍 ready=1、幸存项被清；用头部/尾部/flag 边界 redirect 与同槽新 UID 区分 |
| 容量/并发 | 独立容量/指针/公平账本与固定种子分层抽样（FC-CAP-*、FC-CONCURRENT、FC-FAULT，open/inferred） | 容量边界、混合并发、不变量 | 阈值越界发行、丢失/重复 UID、固定种子重复同一路径；用 63/64/127/128 候选边界、多圈回绕与独立账本核对区分；精确参数/公平上界缺失项保持 gap |

## 4. 观察、完成义务与禁止副作用

每个场景的 `stimulus`、`expected`、`oracle` 与 `completion` 在下方结构化 `scenarios` 中给出。完成义务逐笔按 UID/flow 结清：每个被接受 flow 恰好完成一次，未接受/取消项不产生输出，最终 `io_sqEmpty=1`；对存在独立观察缺口的字段（内部 commit 宽度、dispatch 接受响应、未导出异常/Uncache 错误/ID、prefetch、vecInactive、内部 perf、forceWrite 精确阈值、源码断言可达性）在 `behavior_matrix` 中保留 `gap`，不以未观察冒充已通过。

## 5. 覆盖、抽样与残余

大空间（并发的 lane/大小/地址/历史/背压组合）采用定向边界加固定种子分层抽样，不要求全笛卡尔积；定向样本必须覆盖每个结果域和反转规则可区分的边界。未确认的参数、外部 producer 合同、Uncache 错误/ID 端口、异常元数据字段、CBO TLB miss、向量首次路由可达性、segmented vector store + AMO、跨页第二页可见性、redirect 精确拍数与 level/isFormer、forceWrite/perf 阈值保持为 gap/open 或 out-of-domain。本阶段只登记场景与计划，尚无动态 PASS/FAIL，实际结果由后续同轮运行和报告给出。

## 6. 结构化合同

以下 YAML 由 `UTBatchWrite` 按唯一 id 维护；待测行为以 `planned` 关联 active 场景，无法独立判定或观察的部分保留 `gap`，上层/出域部分保留 `out-of-domain`。

```yaml
kind: verification
dut: StoreQueue
behavior_matrix:
- id: M-RESET-IDLE-CTRL
  scenario: S-RESET-IDLE
  checkpoint: CK-CLK-RESET
  outcome: reset 期间/释放后控制输出为初态且无旧有效输出
  status: planned
- id: M-RESET-IDLE-NEWUID
  scenario: S-RESET-IDLE
  checkpoint: CK-CLK-RESET
  outcome: 复位后新 UID 完成一次并最终 sqEmpty=1
  status: planned
- id: M-RESET-ACTIVE-NOLEAK
  scenario: S-RESET-ACTIVE
  checkpoint: CK-CLK-RESET
  outcome: 活动/等待响应/WB 前态复位后旧 UID 不再产生输出
  status: planned
- id: M-RESET-ACTIVE-NEWUID
  scenario: S-RESET-ACTIVE
  checkpoint: CK-CLK-RESET
  outcome: 活动前态复位后新 UID 完成一次并结清
  status: planned
- id: M-RESET-EXT-SYNC
  scenario: S-RESET-ACTIVE
  checkpoint: CK-CLK-RESET
  outcome: 外部在途账本同步与复位最短宽度合同
  status: out-of-domain
  reason: 外部在途事务账本与复位同步语义由 LsqEnqCtrl/backend 承接，缺少独立复位合同
- id: M-LEGAL-HISTORY-SETTLE
  scenario: S-LEGAL-HISTORY
  checkpoint: CK-LEGAL-DOMAIN
  outcome: 合法输入历史下公开输出与账本一致且全部 UID 结清
  status: planned
- id: M-LEGAL-PROBE-OOD
  scenario: S-LEGAL-HISTORY
  checkpoint: CK-LEGAL-DOMAIN
  outcome: 越域/越代/非法字段探针不作正常功能反例
  status: out-of-domain
  reason: 越域端口压力由独立 producer 合同单列，不作为本层正常功能完成义务
- id: M-LEGAL-CONTRACT-GAP
  scenario: S-LEGAL-CONTRACT-DEFERRED
  checkpoint: CK-LEGAL-DOMAIN
  outcome: producer/backend/ROB/StoreUnit 合法域合同确认
  status: gap
  reason: 缺少独立 producer/容量/恢复/物理窗口合同与参数定义，合法域仅按候选协议推断
- id: M-DISPATCH-LANE-ORDER
  scenario: S-DISPATCH-SPARSE
  checkpoint: CK-DISPATCH-LANES
  outcome: valid&needAlloc lane 按 lane 顺序压缩分配
  status: planned
- id: M-DISPATCH-FILTER
  scenario: S-DISPATCH-SPARSE
  checkpoint: CK-DISPATCH-LANES
  outcome: valid=0 或 needAlloc=0 lane 无副作用
  status: planned
- id: M-DISPATCH-SNAPSHOT-GAP
  scenario: S-DISPATCH-SNAPSHOT-DEFERRED
  checkpoint: CK-DISPATCH-LANES
  outcome: numLsElem/reqEndPtr/robIdx 内部快照逐字段
  status: gap
  reason: 顶层无 enq.canAccept/resp 与内部快照端口（OBS-ENQ-ACCEPT），只能由下游 flow/完成间接核对，精确快照字段未直接观察
- id: M-DISPATCH-GATE-GAP
  scenario: S-DISPATCH-GATE
  checkpoint: CK-DISPATCH-LANES
  outcome: allowEnqueue=0 或 redirect_valid 当拍不入队
  status: gap
  reason: 顶层无 allowEnqueue/canAccept 端口且同拍 dispatch/redirect 被排除出正常合法流量；需独立 LsqEnqCtrl 合同确认可测前态
- id: M-MULTIFLOW-ZERO
  scenario: S-DISPATCH-MULTIFLOW
  checkpoint: CK-DISPATCH-MULTIFLOW
  outcome: numLsElem=0 不占物理槽
  status: planned
- id: M-MULTIFLOW-CONTIG
  scenario: S-DISPATCH-MULTIFLOW
  checkpoint: CK-DISPATCH-MULTIFLOW
  outcome: 多 flow 物理槽按 flow 顺序连续执行各完成一次
  status: planned
- id: M-MULTIFLOW-LAST-RETIRE
  scenario: S-DISPATCH-MULTIFLOW
  checkpoint: CK-DISPATCH-MULTIFLOW
  outcome: 虚拟 uop 仅最后 flow 真实释放后退休
  status: planned
- id: M-MULTIFLOW-EARLY-NO
  scenario: S-DISPATCH-MULTIFLOW
  checkpoint: CK-DISPATCH-MULTIFLOW
  outcome: 前序 flow 完成不得提前释放虚拟项或启动后续 uop
  status: planned
- id: M-MULTIFLOW-BOUND-GAP
  scenario: S-MULTIFLOW-BOUND-DEFERRED
  checkpoint: CK-DISPATCH-MULTIFLOW
  outcome: numLsElem 上限边界与 SQ Multiple/SnapshotInterval 参数
  status: gap
  reason: Parameters.scala/DefaultConfig 未提供，多 flow 上限与 SnapshotInterval 参数保持 open
- id: M-PERMIT-NOWRITE
  scenario: S-PERMIT-COMMIT-BOUNDARY
  checkpoint: CK-PERMIT-COMMIT
  outcome: 未获许可/未就绪条目不得请求写出或释放
  status: planned
- id: M-PERMIT-PREFIX-COMPLETE
  scenario: S-PERMIT-COMMIT-BOUNDARY
  checkpoint: CK-PERMIT-COMMIT
  outcome: 许可满足后连续前缀按序各写出/提交一次
  status: planned
- id: M-PERMIT-WIDTH-GAP
  scenario: S-PERMIT-WIDTH-DEFERRED
  checkpoint: CK-PERMIT-COMMIT
  outcome: commitPtr 每拍最多 4 项的内部宽度
  status: gap
  reason: committed/allValid 与 commitPtr 未导出（OBS-PSQ-ENTRY），无法直接断言每拍 4 项内部推进；只能由公开写出时序间接约束
- id: M-PERMIT-SPECIAL-NOEARLY
  scenario: S-PERMIT-SPECIAL
  checkpoint: CK-PERMIT-SPECIAL
  outcome: 特殊项不得因普通项提前退休而被提前消费
  status: planned
- id: M-PERMIT-SPECIAL-WB
  scenario: S-PERMIT-SPECIAL
  checkpoint: CK-PERMIT-SPECIAL
  outcome: 特殊项仅在 ROB head 许可与响应完成后写回/释放
  status: planned
- id: M-PERMIT-SPECIAL-COMPLETE
  scenario: S-PERMIT-SPECIAL
  checkpoint: CK-PERMIT-SPECIAL
  outcome: 普通与特殊项各按许可完成一次无抢占遗留
  status: planned
- id: M-RETIRE-EMPTY-MID
  scenario: S-RETIRE-EMPTY-MID
  checkpoint: CK-RETIRE-EMPTY
  outcome: VSQ 已退休而 PSQ 未 fire 中间态 sqEmpty=false
  status: planned
- id: M-RETIRE-EMPTY-HOLD
  scenario: S-RETIRE-EMPTY-MID
  checkpoint: CK-RETIRE-EMPTY
  outcome: 真实 fire 前旧数据/载荷保持不被覆盖
  status: planned
- id: M-RETIRE-EMPTY-AFTER-FIRE
  scenario: S-RETIRE-EMPTY-MID
  checkpoint: CK-RETIRE-EMPTY
  outcome: 真实 fire 后下一拍指针/empty 更新且全部结清后 sqEmpty=1
  status: planned
- id: M-RETIRE-EMPTY-VISIBILITY
  scenario: S-RETIRE-EMPTY-MID
  checkpoint: CK-RETIRE-EMPTY
  outcome: 下游真实存储可见性
  status: out-of-domain
  reason: Sbuffer/Cache/Uncache 实际存储可见性由上层承接，不在本层闭合
- id: M-RETIRE-ONCE-EXACT
  scenario: S-RETIRE-ONCE-MIXED
  checkpoint: CK-RETIRE-ONCE
  outcome: 每个接受 flow 恰好完成一次（跨 16B 两段算一次）
  status: planned
- id: M-RETIRE-ONCE-NODUP
  scenario: S-RETIRE-ONCE-MIXED
  checkpoint: CK-RETIRE-ONCE
  outcome: 无重复释放/写/写回且取消项无输出
  status: planned
- id: M-RETIRE-ONCE-NOEXTRA
  scenario: S-RETIRE-ONCE-MIXED
  checkpoint: CK-RETIRE-ONCE
  outcome: 观察窗口结束无额外 UID 输出或未结清 UID
  status: planned
- id: M-CREDIT-ORDINARY
  scenario: S-CREDIT-PREFIX-MIXED
  checkpoint: CK-CREDIT-PREFIX
  outcome: 普通完整 store 真实 fire 后产生并在出队消耗 1 credit
  status: planned
- id: M-CREDIT-SPECIAL-NOCONSUME
  scenario: S-CREDIT-PREFIX-MIXED
  checkpoint: CK-CREDIT-PREFIX
  outcome: NC/MMIO/CBO/zero 不消耗 Sbuffer credit
  status: planned
- id: M-CREDIT-CROSS16-TAIL
  scenario: S-CREDIT-PREFIX-MIXED
  checkpoint: CK-CREDIT-PREFIX
  outcome: 跨 16B 仅尾段 fire 产生 1 个普通 credit
  status: planned
- id: M-CREDIT-PHASE-T1
  scenario: S-CREDIT-PREFIX-MIXED
  checkpoint: CK-CREDIT-PREFIX
  outcome: T 拍 fire 的 credit 在 T+1 拍可用且无欠账/溢出
  status: planned
- id: M-CREDIT-PREFIX-ONLY
  scenario: S-CREDIT-PREFIX-MIXED
  checkpoint: CK-CREDIT-PREFIX
  outcome: 仅连续 ready 前缀出队且 sqDeq 反馈完整
  status: planned
- id: M-CREDIT-ORDER-BLOCKED
  scenario: S-CREDIT-SPECIAL-ORDER
  checkpoint: CK-CREDIT-PREFIX
  outcome: 旧普通请求背压未消费时年轻特殊项完成不得释放旧 SQ 或推进 sqDeqPtr
  status: planned
- id: M-CREDIT-ORDER-HOLD
  scenario: S-CREDIT-SPECIAL-ORDER
  checkpoint: CK-CREDIT-PREFIX
  outcome: 旧普通请求载荷在背压期间保持至真实 fire
  status: planned
- id: M-CREDIT-VECINACTIVE-GAP
  scenario: S-CREDIT-VECINACTIVE
  checkpoint: CK-CREDIT-PREFIX
  outcome: vecInactive 项不消耗 Sbuffer credit
  status: gap
  reason: 生成 RTL 中 vecInactive 固定接 0 且无顶层端口（OBS-PSQ-ENTRY），无法动态构造与观察；需独立合同与导出
- id: M-CREDIT-MULTI-NOEARLY
  scenario: S-CREDIT-MULTI-FLOW
  checkpoint: CK-CREDIT-MULTI
  outcome: 前序 flow 完成不提前产生虚拟释放反馈
  status: planned
- id: M-CREDIT-MULTI-RETIRE
  scenario: S-CREDIT-MULTI-FLOW
  checkpoint: CK-CREDIT-MULTI
  outcome: 全部 flow 真实释放后虚拟 uop 恰好退休一次
  status: planned
- id: M-CREDIT-MULTI-NEXT
  scenario: S-CREDIT-MULTI-FLOW
  checkpoint: CK-CREDIT-MULTI
  outcome: 后续虚拟 uop 退休后按序启动并完成
  status: planned
- id: M-READY-STA-DATA
  scenario: S-READY-STA-WRITE
  checkpoint: CK-READY-STA
  outcome: STA isLastRequest&&!tlbMiss 置 addrValid 且 STD 写入数据与写出 data/mask/PA 正确
  status: planned
- id: M-READY-STA-TLBMISS
  scenario: S-READY-STA-WRITE
  checkpoint: CK-READY-STA
  outcome: tlbMiss 或 isLastRequest=0 不置 addrValid 且不提前写
  status: planned
- id: M-READY-STA-RE-PAIR
  scenario: S-READY-STA-ATTR
  checkpoint: CK-READY-STA
  outcome: storeAddrInRe 与前拍 STA 配对写入 nc/mmio/memBackTypeMM/hasException/isLastRequest
  status: planned
- id: M-READY-STA-ATTR
  scenario: S-READY-STA-ATTR
  checkpoint: CK-READY-STA
  outcome: cross16Byte/isCbo 与同槽重试状态在后续写出/forward/异常中一致
  status: planned
- id: M-READY-VEC-HOLE
  scenario: S-READY-VEC-HOLE
  checkpoint: CK-READY-VEC
  outcome: ready 前缀洞阻断后续项且补洞后连续推进
  status: planned
- id: M-READY-VEC-BITMAP-PHASE
  scenario: S-READY-VEC-HOLE
  checkpoint: CK-READY-VEC
  outcome: 64 位 ready 位图按 GatedValidRegNext 一拍相位反映逐槽有效
  status: planned
- id: M-READY-VEC-WRAP
  scenario: S-READY-VEC-HOLE
  checkpoint: CK-READY-VEC
  outcome: 指针可跨物理窗口回绕推进且不越过 physicalUpper/enqPtr 或低于 deqPtr
  status: planned
- id: M-WRITE-SBUF-DATA
  scenario: S-WRITE-SBUF-BASE
  checkpoint: CK-WRITE-SBUF
  outcome: 对齐 data/mask/addr/vaddr/wline 与原始字节旋转模型一致
  status: planned
- id: M-WRITE-SBUF-BACKPRESSURE
  scenario: S-WRITE-SBUF-BASE
  checkpoint: CK-WRITE-SBUF
  outcome: Sbuffer 背压期间 valid/payload 稳定不丢失不重复
  status: planned
- id: M-WRITE-SBUF-PORT-ORDER
  scenario: S-WRITE-SBUF-BASE
  checkpoint: CK-WRITE-SBUF
  outcome: 端口 1 不先于端口 0 fire
  status: planned
- id: M-WRITE-SBUF-FIRE-RELEASE
  scenario: S-WRITE-SBUF-BASE
  checkpoint: CK-WRITE-SBUF
  outcome: 仅真实 valid&ready fire 推进 deq/credit 并释放一次
  status: planned
- id: M-WRITE-SPLIT-ROTATE
  scenario: S-WRITE-SPLIT-BOUNDARY
  checkpoint: CK-WRITE-SPLIT
  outcome: 按 vaddr 低 4 位旋转 data/mask 且连续向量 byteMask 正确
  status: planned
- id: M-WRITE-SPLIT-16B
  scenario: S-WRITE-SPLIT-BOUNDARY
  checkpoint: CK-WRITE-SPLIT
  outcome: 跨 16B 拆成低/高两段各 fire 一次且产生单个 credit
  status: planned
- id: M-WRITE-SPLIT-PAGE
  scenario: S-WRITE-SPLIT-BOUNDARY
  checkpoint: CK-WRITE-SPLIT
  outcome: 跨页第二页 PA 来自匹配 sqIdx 的 UQ 条目否则 paddrHigh+16
  status: planned
- id: M-WRITE-SPLIT-WLINE
  scenario: S-WRITE-SPLIT-BOUNDARY
  checkpoint: CK-WRITE-SPLIT
  outcome: wline 仅在非跨 16B CBO.zero 置位
  status: planned
- id: M-WRITE-SPLIT-VISIBILITY
  scenario: S-WRITE-SPLIT-BOUNDARY
  checkpoint: CK-WRITE-SPLIT
  outcome: UQ 释放后第二页整核可见性
  status: out-of-domain
  reason: IWL-UQ-SECOND-PAGE 可见性由 Sbuffer/DCache/上层承接，本层只验证第二页请求内容与 PA
- id: M-WRITE-UQ-READY
  scenario: S-WRITE-UQ-FIFO
  checkpoint: CK-WRITE-UQ
  outcome: ready 条件为 !full、!redirect_valid 且 sqIdx==addrReadyPtr
  status: planned
- id: M-WRITE-UQ-REDIRECT-READY0
  scenario: S-WRITE-UQ-FIFO
  checkpoint: CK-WRITE-UQ
  outcome: redirect 当拍 unalignQueueReq ready=0
  status: planned
- id: M-WRITE-UQ-ORDER
  scenario: S-WRITE-UQ-FIFO
  checkpoint: CK-WRITE-UQ
  outcome: 2 项按入队顺序 head 输出且 deq fire 才出队
  status: planned
- id: M-WRITE-UQ-CANCEL
  scenario: S-WRITE-UQ-FIFO
  checkpoint: CK-WRITE-UQ
  outcome: redirect 按 sqIdx/flag 取消 >=redirectPtr 项并回收 enqPtr
  status: planned
- id: M-WRITE-UQ-REUSE
  scenario: S-WRITE-UQ-FIFO
  checkpoint: CK-WRITE-UQ
  outcome: 取消后槽可复用并给出正确第二页 PA，已取消项不影响输出
  status: planned
- id: M-FWD-PIPE-PHASE
  scenario: S-FWD-PIPE-TIMING
  checkpoint: CK-FWD-PIPE
  outcome: s0Req.valid 后第 2 个上升沿产生一次 s2Resp_valid 且字段同拍
  status: planned
- id: M-FWD-PIPE-KILL
  scenario: S-FWD-PIPE-TIMING
  checkpoint: CK-FWD-PIPE
  outcome: s1Kill 撤销对应响应且被 kill 查询无响应
  status: planned
- id: M-FWD-PIPE-BACK2BACK
  scenario: S-FWD-PIPE-TIMING
  checkpoint: CK-FWD-PIPE
  outcome: 连续查询与间隔下每笔未被 kill 查询在固定两拍各响应一次
  status: planned
- id: M-FWD-PIPE-NOS1RESP-GAP
  scenario: S-FWD-PIPE-NOS1RESP-DEFERRED
  checkpoint: CK-FWD-PIPE
  outcome: 无 s1Resp 额外输出
  status: gap
  reason: 顶层接口无 s1Resp 端口，无对应可观察输出；只能以 s2Resp 每次查询至多一次有效响应佐证
- id: M-FWD-MATCH-YOUNGEST
  scenario: S-FWD-MATCH-ORDER
  checkpoint: CK-FWD-MATCH
  outcome: 只在 older 有效重叠候选中选最年轻候选
  status: planned
- id: M-FWD-MATCH-NOHIT
  scenario: S-FWD-MATCH-ORDER
  checkpoint: CK-FWD-MATCH
  outcome: 无匹配/无效/年轻/无重叠/越窗口候选不返回命中
  status: planned
- id: M-FWD-MATCH-MULTI-REPLAY
  scenario: S-FWD-MATCH-ORDER
  checkpoint: CK-FWD-MATCH
  outcome: 多候选不全覆盖 load 范围时标 matchInvalid/forwardInvalid 要求重放
  status: planned
- id: M-FWD-MATCH-WRAP
  scenario: S-FWD-MATCH-ORDER
  checkpoint: CK-FWD-MATCH
  outcome: 回绕 flag 下 older 条目域与候选选择正确
  status: planned
- id: M-FWD-MATCH-CBO
  scenario: S-FWD-MATCH-SPECIAL
  checkpoint: CK-FWD-MATCH
  outcome: CBO.zero 可转发数据而非 zero CBO 不得转发数据
  status: planned
- id: M-FWD-MATCH-UQ-SECOND
  scenario: S-FWD-MATCH-SPECIAL
  checkpoint: CK-FWD-MATCH
  outcome: UQ 有效第二页参与匹配且已取消条目不命中
  status: planned
- id: M-FWD-MATCH-CROSS16
  scenario: S-FWD-MATCH-SPECIAL
  checkpoint: CK-FWD-MATCH
  outcome: cross16Byte 同 16B/下一 16B 与页内偏移匹配正确
  status: planned
- id: M-FWD-OUT-BYTES
  scenario: S-FWD-OUT-PA-DATA
  checkpoint: CK-FWD-OUT
  outcome: forwardData/Mask 按 offset/size 旋转且只返回有效字节
  status: planned
- id: M-FWD-OUT-DATAINV
  scenario: S-FWD-OUT-PA-DATA
  checkpoint: CK-FWD-OUT
  outcome: 选中项缺 dataValid 时 dataInvalid 报告对应 SqPtr
  status: planned
- id: M-FWD-OUT-ADDRINV
  scenario: S-FWD-OUT-PA-DATA
  checkpoint: CK-FWD-OUT
  outcome: strict 等待未就绪旧项或 waitSqIdx 未就绪/越界时 addrInvalid 报告等待 SqPtr
  status: planned
- id: M-FWD-OUT-PA-MISMATCH
  scenario: S-FWD-OUT-PA-DATA
  checkpoint: CK-FWD-OUT
  outcome: VA/PA 候选不一致必须 matchInvalid 要求重放不得返回旧值
  status: planned
- id: M-SPECIAL-NC-FIELDS
  scenario: S-SPECIAL-NC-FLOW
  checkpoint: CK-SPECIAL-NC
  outcome: NC/MMIO 请求字段正确且不写 Sbuffer、mmioBusy 随请求有效
  status: planned
- id: M-SPECIAL-NC-IDRESP
  scenario: S-SPECIAL-NC-FLOW
  checkpoint: CK-SPECIAL-NC
  outcome: NC 在 idResp(!is2lq) 后结束并释放一次且不重复发请求
  status: planned
- id: M-SPECIAL-NC-IS2LQ-NOISE
  scenario: S-SPECIAL-NC-FLOW
  checkpoint: CK-SPECIAL-NC
  outcome: idResp(is2lq=1) 与响应噪声不被误当完成，响应只消费一次
  status: planned
- id: M-SPECIAL-MMIO-WB
  scenario: S-SPECIAL-NC-FLOW
  checkpoint: CK-SPECIAL-NC
  outcome: MMIO/IO 等待 resp 后经 writeBack fire 完成一次且背压保持
  status: planned
- id: M-SPECIAL-NC-ERR-GAP
  scenario: S-SPECIAL-NC-ERR-DEFERRED
  checkpoint: CK-SPECIAL-NC
  outcome: Uncache idResp mid/nc 匹配与 resp corrupt/denied 错误处理
  status: gap
  reason: 生成顶层/DeqModule 仅有 idResp.valid/is2lq 与 resp.valid，无 mid/nc/corrupt/denied 端口（OBS-UNCACHE-RESP）；缺独立 UncacheBuffer
    合同与导出
- id: M-CBO-FLUSH
  scenario: S-SPECIAL-CBO-FLOW
  checkpoint: CK-SPECIAL-CBO
  outcome: CBO 先发 sbufferCtrl.req.flush 并等待 resp.empty 与 EnterSbufferQueue empty
  status: planned
- id: M-CBO-TYPES
  scenario: S-SPECIAL-CBO-FLOW
  checkpoint: CK-SPECIAL-CBO
  outcome: clean/flush/inval 各发一次 DCache req(opcode=cboType,对齐 PA) 并等待 resp 后 WB
  status: planned
- id: M-CBO-DCACHE-ERR
  scenario: S-SPECIAL-CBO-FLOW
  checkpoint: CK-SPECIAL-CBO
  outcome: DCache resp denied/corrupt 映射为 accessFault/hardwareError 并保持至 WB fire
  status: planned
- id: M-CBO-BACKPRESSURE
  scenario: S-SPECIAL-CBO-FLOW
  checkpoint: CK-SPECIAL-CBO
  outcome: flush/req/resp/WB 背压期间 valid/bits 保持且各完成一次
  status: planned
- id: M-CBO-NO-ORDINARY-DATA
  scenario: S-SPECIAL-CBO-FLOW
  checkpoint: CK-SPECIAL-CBO
  outcome: 非 zero CBO 不产生普通 Sbuffer 数据写且 zero 不向 DCache 发 req
  status: planned
- id: M-CBO-TLBMISS-GAP
  scenario: S-CBO-TLBMISS-DEFERRED
  checkpoint: CK-SPECIAL-CBO
  outcome: CBO 在 TLB miss 下的行为
  status: gap
  reason: 验证侧文档登记 CBO TLB miss 缺独立合同；当前无法定义合法输入与独立判据，需取得 CBO TLB miss 合同
- id: M-EXC-NO-WRITE
  scenario: S-SPECIAL-EXC-ITEM
  checkpoint: CK-SPECIAL-EXC
  outcome: hasException 项不产生 Sbuffer/Uncache/DCache 写请求或数据副作用
  status: planned
- id: M-EXC-REPORT
  scenario: S-SPECIAL-EXC-ITEM
  checkpoint: CK-SPECIAL-EXC
  outcome: 已导出 exceptionInfo/writeBack 字段与来源一致并保持至真实 fire
  status: planned
- id: M-EXC-HOLD
  scenario: S-SPECIAL-EXC-ITEM
  checkpoint: CK-SPECIAL-EXC
  outcome: writeBack 背压下异常位保持且异常项恰好报告/写回一次
  status: planned
- id: M-EXC-GAP-FIELDS
  scenario: S-EXC-GAP-FIELDS-DEFERRED
  checkpoint: CK-SPECIAL-EXC
  outcome: gpaddr/向量元数据/vaNeedExt/isForVSnonLeafPTE/uopIdx/vl/vstart 异常字段
  status: gap
  reason: 生成顶层 io_exceptionInfo 仅导出 valid/robIdx/exceptionVec_7,19/vaddr/isHyper，缺失字段（OBS-EXC-META）无端口观察且缺 ExceptionInfoGen/ROB
    消费者合同
- id: M-WB-HOLD
  scenario: S-SPECIAL-WB-BACKPRESSURE
  checkpoint: CK-SPECIAL-WB
  outcome: writeBack/exceptionInfo 背压期间 valid/bits 稳定
  status: planned
- id: M-WB-ONCE
  scenario: S-SPECIAL-WB-BACKPRESSURE
  checkpoint: CK-SPECIAL-WB
  outcome: 背压解除后 writeBack 恰好完成一次且不提前释放/重复
  status: planned
- id: M-WB-EXC-SYNC
  scenario: S-SPECIAL-WB-BACKPRESSURE
  checkpoint: CK-SPECIAL-WB
  outcome: exceptionInfo 与 writeBack 同轮有效且字段一致
  status: planned
- id: M-WB-REQ-HOLD
  scenario: S-SPECIAL-WB-BACKPRESSURE
  checkpoint: CK-SPECIAL-WB
  outcome: toUncacheBuffer/toDCache 请求在背压下 valid/bits 保持且不改变已完成结果
  status: planned
- id: M-WB-FORCEWRITE-GAP
  scenario: S-WB-FORCEWRITE-DEFERRED
  checkpoint: CK-SPECIAL-WB
  outcome: forceWrite 精确阈值与置位/保持/清除条件
  status: gap
  reason: 缺少 ForceWriteUpper/Lower 参数定义（RTL >8'h3B/>8'h36 保持），只能观察现象不能断言精确阈值；需参数合同
- id: M-ZERO-WRITE-FIRST
  scenario: S-ZERO-ORDER
  checkpoint: CK-ZERO-SEQ
  outcome: CBO.zero 先将全零 wline=1 零写实际进入/接受后转 flush
  status: planned
- id: M-ZERO-WLINE
  scenario: S-ZERO-ORDER
  checkpoint: CK-ZERO-SEQ
  outcome: 零写 wline 仅非跨 16B CBO.zero 置位且 mask/data 全零
  status: planned
- id: M-ZERO-FLUSH-THEN-WB
  scenario: S-ZERO-ORDER
  checkpoint: CK-ZERO-SEQ
  outcome: 等待 resp.empty 与 EnterSbufferQueue empty 后才 WB/释放一次
  status: planned
- id: M-ZERO-NOCREDIT
  scenario: S-ZERO-ORDER
  checkpoint: CK-ZERO-SEQ
  outcome: 零写阶段不产生普通 Sbuffer credit 且 sqDeqPtr 不提前移动
  status: planned
- id: M-ZERO-OLD-RESIDENT
  scenario: S-ZERO-ORDER
  checkpoint: CK-ZERO-SEQ
  outcome: 老普通项驻留 Sbuffer 时零写顺序不越序
  status: planned
- id: M-RECOVER-STALL-PTR
  scenario: S-RECOVER-PROTO-TRANSITION
  checkpoint: CK-RECOVER-PROTO
  outcome: 恢复期间 sqRecoverStall 高且 sqRedirectPtr valid 时 stall 高
  status: planned
- id: M-RECOVER-WIN-TAIL
  scenario: S-RECOVER-PROTO-TRANSITION
  checkpoint: CK-RECOVER-PROTO
  outcome: sqRedirectPtr 指向幸存前缀后的胜利尾且恢复结束 stall 落下
  status: planned
- id: M-RECOVER-CONSECUTIVE
  scenario: S-RECOVER-PROTO-TRANSITION
  checkpoint: CK-RECOVER-PROTO
  outcome: 连续 redirect 重启/保持恢复且不丢事件
  status: planned
- id: M-RECOVER-LEVEL-GAP
  scenario: S-RECOVER-PROTO-GAP-DEFERRED
  checkpoint: CK-RECOVER-PROTO
  outcome: level/isFormer 精确取消边界
  status: gap
  reason: 缺少独立 redirect 协议与 VirtualStoreQueue.scala 源码，level/isFormer 精确边界无法独立确定；取得后补样本
- id: M-RECOVER-TIMING-GAP
  scenario: S-RECOVER-PROTO-GAP-DEFERRED
  checkpoint: CK-RECOVER-PROTO
  outcome: 恢复 release/walk 精确拍数与 ptr 有效拍
  status: gap
  reason: 设计规格 FC-RECOVER-PROTO basis open，恢复状态机拍数待独立合同与动态核对；当前仅检查 stall/ptr 协议不变量
- id: M-RECOVER-NOENQ-GAP
  scenario: S-RECOVER-PROTO-GAP-DEFERRED
  checkpoint: CK-RECOVER-PROTO
  outcome: redirect 有效当拍不入队
  status: gap
  reason: 同拍 dispatch 与 redirect 不属于 FC-LEGAL-DOMAIN 合法正常流量；需独立 LsqEnqCtrl/redirect 合同确认是否允许该探针
- id: M-RECOVER-NOGHOST
  scenario: S-RECOVER-REUSE-SAME-SLOT
  checkpoint: CK-RECOVER-REUSE
  outcome: 取消项不再产生写/写回/forward 命中或完成副作用
  status: planned
- id: M-RECOVER-SURVIVOR
  scenario: S-RECOVER-REUSE-SAME-SLOT
  checkpoint: CK-RECOVER-REUSE
  outcome: 幸存已 committed 项保持数据/许可并完成一次
  status: planned
- id: M-RECOVER-SAME-SLOT
  scenario: S-RECOVER-REUSE-SAME-SLOT
  checkpoint: CK-RECOVER-REUSE
  outcome: 恢复后同槽新 UID 恰好完成一次
  status: planned
- id: M-RECOVER-FWD-NOHIT
  scenario: S-RECOVER-REUSE-SAME-SLOT
  checkpoint: CK-RECOVER-REUSE
  outcome: 取消项不再被 forward s2Resp 命中
  status: planned
- id: M-RECOVER-REISSUE-GAP
  scenario: S-RECOVER-REISSUE-DEFERRED
  checkpoint: CK-RECOVER-REUSE
  outcome: 合法重发新 UID 规则与新旧 owner 绑定合同
  status: gap
  reason: 设计规格 FC-RECOVER-REUSE basis open，缺独立恢复/合法上游重发规则与同槽 owner 绑定合同
- id: M-RECOVER-UQ-READY0
  scenario: S-RECOVER-UQ-CANCEL
  checkpoint: CK-RECOVER-UQ
  outcome: redirect 当拍 unalignQueueReq ready=0
  status: planned
- id: M-RECOVER-UQ-CANCEL-FLAGS
  scenario: S-RECOVER-UQ-CANCEL
  checkpoint: CK-RECOVER-UQ
  outcome: 按 sqIdx/redirectPtr 含 first/second flag 取消 >= 项并回收 enqPtr
  status: planned
- id: M-RECOVER-UQ-SURVIVOR-ORDER
  scenario: S-RECOVER-UQ-CANCEL
  checkpoint: CK-RECOVER-UQ
  outcome: 未取消项保持顺序且 deq fire 释放 head
  status: planned
- id: M-RECOVER-UQ-REUSE-PA
  scenario: S-RECOVER-UQ-CANCEL
  checkpoint: CK-RECOVER-UQ
  outcome: 回收槽复用后第二页 PA 正确
  status: planned
- id: M-RECOVER-UQ-FWD-NOHIT
  scenario: S-RECOVER-UQ-CANCEL
  checkpoint: CK-RECOVER-UQ
  outcome: 已取消第二页不再被 forward 命中
  status: planned
- id: M-CAP-ACCEPTED-SETTLE
  scenario: S-CAP-FULL-BOUNDARY
  checkpoint: CK-CAP-FULL
  outcome: 容量内已接受事务全部完成且不越代、不丢失
  status: planned
- id: M-CAP-FULL-RELEASE-NEW
  scenario: S-CAP-FULL-BOUNDARY
  checkpoint: CK-CAP-FULL
  outcome: io_sqFull 释放后新 UID 可继续分配并完成
  status: planned
- id: M-CAP-FULL-EMPTY-REL
  scenario: S-CAP-FULL-BOUNDARY
  checkpoint: CK-CAP-FULL
  outcome: io_sqEmpty=VSQ空且PSQ空，io_physicalUpperSqIdx 约束发行窗口
  status: planned
- id: M-CAP-THRESHOLD-GAP
  scenario: S-CAP-THRESHOLD-DEFERRED
  checkpoint: CK-CAP-FULL
  outcome: 63/64/127/128 精确 full 阈值与 SqPtr flags 语义
  status: gap
  reason: Parameters.scala/DefaultConfig 未提供且 RTL allowEnqueue_REG>8'h80 与 Scala allowEnqueue<=StoreQueueSize 表述不一致（basis
    open）
- id: M-CAP-DRAIN-ALL-ONCE
  scenario: S-CAP-DRAIN-MIXED
  checkpoint: CK-CAP-DRAIN
  outcome: 停止发射后所有已接受 UID 各完成一次无丢失/重复
  status: planned
- id: M-CAP-DRAIN-EMPTY
  scenario: S-CAP-DRAIN-MIXED
  checkpoint: CK-CAP-DRAIN
  outcome: 公平下游消费下有限窗口内最终 io_sqEmpty=1 且 full 释放后可再分配
  status: planned
- id: M-CAP-DRAIN-FORCE-GAP
  scenario: S-CAP-DRAIN-GAPS-DEFERRED
  checkpoint: CK-CAP-DRAIN
  outcome: forceWrite 助攻排空阈值与行为
  status: gap
  reason: ForceWriteUpper/Lower 参数缺失，forceWrite 精确阈值与助攻边界无法作为独立判据
- id: M-CAP-DRAIN-BOUND-GAP
  scenario: S-CAP-DRAIN-GAPS-DEFERRED
  checkpoint: CK-CAP-DRAIN
  outcome: 有界完成时间上界与公平性合同
  status: gap
  reason: 缺独立公平/有界完成合同；当前只要求有限公平窗口内全部结清，不以超时上界替代完成义务
- id: M-CONCURRENT-ONCE
  scenario: S-CONCURRENT-MIXED
  checkpoint: CK-CONCURRENT
  outcome: 所有已接受 UID 各完成一次且最终排空、无跨槽污染/残留
  status: planned
- id: M-CONCURRENT-DATA-PERMIT
  scenario: S-CONCURRENT-MIXED
  checkpoint: CK-CONCURRENT
  outcome: 顺序/许可/数据/forward/invalid 标记与独立 UID/地址/数据账本一致，错误可重放但不错值
  status: planned
- id: M-CONCURRENT-SEED
  scenario: S-CONCURRENT-MIXED
  checkpoint: CK-CONCURRENT
  outcome: 固定种子可复现且每层实际到达与比较被核对
  status: planned
- id: M-CONCURRENT-SPACE-GAP
  scenario: S-CONCURRENT-SPACE-DEFERRED
  checkpoint: CK-CONCURRENT
  outcome: 合法混合并发全空间穷举与公平性合同
  status: gap
  reason: 大空间用定向边界加固定种子分层抽样，合法 producer 编码/公平性合同仍 inferred/open，不声称穷举全集
- id: M-FAULT-LEGAL-INVARIANT
  scenario: S-FAULT-INVARIANTS
  checkpoint: CK-FAULT
  outcome: 合法域内公开输出不变量持续成立或保留普通 FAIL 反例
  status: planned
- id: M-FAULT-ILLEGAL-PROBE
  scenario: S-FAULT-INVARIANTS
  checkpoint: CK-FAULT
  outcome: 非法域探针单列
  status: out-of-domain
  reason: 非法端口压力/越域探针不作正常功能反例，由独立 producer 合同单列且不计合法完成义务
- id: M-FAULT-UNREACHABLE-GAP
  scenario: S-FAULT-UNREACHABLE-DEFERRED
  checkpoint: CK-FAULT
  outcome: 源码 XSError/assert 条件可达性与不可达证明
  status: gap
  reason: 生成 RTL 未保留断言/错误端口，缺独立断言失败语义与 producer 合同；不能以未触发当证明（basis open）
scenarios:
- id: S-RESET-IDLE
  requirement: FC-CLK-RESET
  stimulus: 空队列合法前态将 reset 异步拉高并保持足够拍后释放；释放后至少一个 clock 上升沿且控制输出回到初态后，上游 dispatch 角色在 io_enq_req_* 上升沿派发新 UID，STA/STD 与下游消费按正常合法序列推进。
  expected: reset 期间及释放后首个上升沿 io_sqEmpty=1、io_sqFull=0、io_toLsqEnqCtrl_sqRecoverStall=0，io_writeToSbuffer_req_*、io_toUncacheBuffer_req_*、io_toDCache_req_*、io_writeBack_valid、io_forward_*_s2Resp_valid
    等有效输出不因旧状态出现；新 UID 完成一次且最终 io_sqEmpty 归 1；未写入 payload 不比较。
  oracle: 独立复位合同（待确认）与复位后输入账本；依据设计规格 FC-CLK-RESET（basis inferred，来源 StoreQueue/StoreQueue.sv 与设计规格），不读取 DUT 内部状态。
  completion: 在 reset 生效沿、释放后每个上升沿核对控制输出；新 UID 在其完成握手上升沿记账；有限窗口内新 UID 恰好完成一次且最终 io_sqEmpty=1。
  status: active
- id: S-RESET-ACTIVE
  requirement: FC-CLK-RESET
  stimulus: 存在在途普通/特殊项并处于等待下游响应或 io_writeBack 背压状态时，将 reset 异步拉高再释放；随后由上游以新 UID 驱动合法事务至完成。
  expected: reset 生效后处于等待响应/背压的旧 UID 不得再产生 writeToSbuffer/toUncacheBuffer/toDCache 请求、writeBack、forward s2Resp 或释放反馈；释放后控制状态为初态；新
    UID 恰好完成一次且最终 io_sqEmpty=1。
  oracle: 独立复位取消合同（待确认）与在途 UID 账本；依据设计规格 FC-CLK-RESET（basis inferred）。
  completion: reset 生效后有限观察窗口内旧 UID 输出数为 0；新 UID 在完成握手上升沿核对恰好一次并最终 io_sqEmpty=1。
  status: active
- id: S-LEGAL-HISTORY
  requirement: FC-LEGAL-DOMAIN
  stimulus: 上游 producer 角色按外部容量与恢复账本驱动合法 8 lane dispatch（容量内、恢复 stall 期间不发射）、合法 STA/STD（仅低 6 位 slot、物理窗口与本代由外部保证）、合法 valid/ready
    响应与公平背压；同拍 dispatch 与 redirect 不进入该合法历史。
  expected: 合法历史下所有公开输出与独立输入账本一致，所有被接受 UID 在有限窗口内结清；越域/越代/非法字段只作单列探针，不作为正常功能反例，也不计入合法完成义务。
  oracle: 独立 producer 编码/容量/恢复/物理窗口合同（当前缺失，basis open）叠加实际输入历史；本轮以其候选协议模型推断，确认后复核。
  completion: 合法历史下每个被接受 UID 完成一次并最终 io_sqEmpty=1；越域探针独立终止并与正常 FAIL 分开记录。
  status: active
- id: S-DISPATCH-SPARSE
  requirement: FC-DISPATCH-LANES
  stimulus: 合法复位后空队列前态，上游 dispatch 角色在单个或多个上升沿向 io_enq_req_0..7 驱动合法 valid、needAlloc、uop.robIdx、uop.numLsElem 与 reqEndPtr
    组合（包含 valid=1/needAlloc=1、valid=0、valid=1/needAlloc=0 与 lane 稀疏选择），当拍无合法 redirect；随后按分配结果驱动 STA/STD 并让下游消费到释放。
  expected: 仅 valid=1 且 needAlloc=1 的 lane 按 lane 顺序压缩进入虚拟队列，valid=0 或 needAlloc=0 的 lane 无任何副作用；每个被接受 lane 的物理 flow 按 flow
    顺序完成一次写/释放并最终 io_sqEmpty=1；未入队 lane 不产生条目或下游完成。
  oracle: 独立 lane 顺序/过滤账本按输入历史为每个 uop/flow 建立预期；依据设计规格 FC-DISPATCH-LANES（basis inferred，来源 VirtualStoreQueue.sv#enq 与设计规格）。
  completion: 逐 lane/flow 在 STA/STD/写出/释放握手上升沿核对完成；被接受 lane 的 flow 各完成一次且最终 io_sqEmpty=1；未入队 lane 在整个观察窗口无副作用。
  status: active
- id: S-DISPATCH-GATE
  requirement: FC-DISPATCH-LANES
  stimulus: 在容量不足（allowEnqueue=0，顶层无直接端口，需由环境账本推断）或 redirect_valid 有效当拍向 io_enq_req_* 送合法 lane 的边界历史，并观察后续是否出现条目。
  expected: 当 allowEnqueue=0 或 redirect_valid 有效当拍，io_enq_req_* 的 lane 不得进入虚拟队列；该边界当前缺少独立合同与直接接受反馈，预期按 FC-DISPATCH-LANES 记为待确认。
  oracle: 待确认的 dispatch 接受/淘汰合同；顶层无 enq.canAccept/resp（设计规格 OBS-ENQ-ACCEPT），当前仅能由下游效果间接推断。
  completion: 取得独立 dispatch 合同与合法同拍语义后，构造该前态并核对无新条目副作用；在此之前不声称已验证。
  status: deferred
  reason: allowEnqueue 无顶层端口且同拍 dispatch/redirect 被 FC-LEGAL-DOMAIN 排除出正常流量；需独立 LsqEnqCtrl 合同确认可测边界。
- id: S-DISPATCH-MULTIFLOW
  requirement: FC-DISPATCH-MULTIFLOW
  stimulus: 合法容量内由上游 dispatch 角色通过 io_enq_req_* 派发 numLsElem 为 0、1 与多 flow（含当前记录上限候选）的 uop，并记录外部 uop/flow 身份；随后按 flow 顺序经
    STA/STD 写入并让各 flow 逐一释放。
  expected: 零 flow 不占物理槽；多 flow 的物理槽按 flow 连续分布且按 flow 顺序各完成一次；虚拟 uop 只有在最后 flow 真实释放后的反馈拍才退休，前序 flow 完成不得提前释放虚拟项或使后续 uop
    启动。
  oracle: 独立 uop/flow 账本按输入 dispatch 历史与合法 flow 范围建立预期；依据设计规格 FC-DISPATCH-MULTIFLOW（basis inferred，来源设计规格与 VirtualStoreQueue/PhysicalStoreQueue
    行为）。
  completion: 每个 uop 的全部 flow 在有限窗口内完成一次；虚拟项仅在最后 flow 释放反馈后退休一次；无缺失 flow。
  status: active
- id: S-PERMIT-COMMIT-BOUNDARY
  requirement: FC-PERMIT-COMMIT
  stimulus: 通过合法 dispatch/STA/STD 建立普通 PSQ 条目并控制 ROB 角色提供的 io_fromRob_robHeadPtr 与外部 preCommit/retired 前态：先在条目 addr/data 有效但未获许可时保持指针不推进，后在条目就绪后逐步推进许可前缀；同时施加
    Sbuffer 背压。
  expected: 未获许可拍以及未满足 addr/data 有效、无异常、非 waitStoreS2 的条目不得出现 writeToSbuffer/toUncacheBuffer 请求或释放；许可满足后连续 ready 前缀按每拍最多 4
    项推进并各完成一次；许可前无写/无释放。
  oracle: 独立许可/前缀账本由实际输入历史与合法 ROB/preCommit/retired 序列计算；依据设计规格 FC-PERMIT-COMMIT（basis inferred）。
  completion: 获许可条目在有限窗口内写出或提交一次；无许可拍 write 请求与释放计数为 0；许可边界与独立账本逐拍一致。
  status: active
- id: S-PERMIT-SPECIAL
  requirement: FC-PERMIT-SPECIAL
  stimulus: 在合法队列中混排普通 cacheable store 与 NC/MMIO/CBO 项，先让普通项可退休/可写而特殊项尚未达到 ROB head 许可且响应未回，再推进 ROB head 并返回合法响应；对下游施加背压。
  expected: 普通项仅在其许可范围内写 Sbuffer；特殊项仅在 ROB head 许可且自身状态机条件满足时发请求/接收响应/写回，不得因普通项提前退休而被提前消费；writeBack 仅在响应完成后产生；各条目按各自许可完成后各完成一次。
  oracle: 独立普通/特殊许可序列账本与状态机模型；依据设计规格 FC-PERMIT-SPECIAL（basis inferred，来源 DeqModule.sv#fsm 与设计规格）。
  completion: 普通项与特殊项均在各自许可与响应完成后有限窗口内各写回或释放一次；无顺序抢占或遗留。
  status: active
- id: S-RETIRE-EMPTY-MID
  requirement: FC-RETIRE-EMPTY
  stimulus: 合法建立普通项并完成 STA/STD 与许可，令 VSQ 先退休但让 PSQ 的写请求被 Sbuffer 背压延迟，形成中间拍段；保持背压后解除，再允许真实 fire；必要时含多条目与指针回绕前态。
  expected: VSQ 已退休而 PSQ 未真实 fire 的中间拍段 io_sqEmpty 必须为 0；真实 fire 前旧条目的 data/byteMask/paddr/writeToSbuffer 请求载荷保持且不得被新槽复用覆盖；真实
    fire 后的下一拍指针与 io_sqEmpty 按独立账本变化，全部结清后 io_sqEmpty=1。
  oracle: 独立 UID/指针/empty 谓词账本：io_sqEmpty 预期为 VSQ 空且 PSQ deqPtr==commitPtr==retiredPtr 的公开合同（basis inferred，来源设计规格 FC-RETIRE-EMPTY）。
  completion: 中间态拍段 io_sqEmpty=0 并观察载荷稳定；真实 fire 后下一拍指针/empty 与账本一致；全部条目结清后 io_sqEmpty=1。
  status: active
- id: S-RETIRE-ONCE-MIXED
  requirement: FC-RETIRE-ONCE
  stimulus: 合法混合普通、跨 16B、NC/MMIO/CBO/zero 流，包含下游背压/重试与多次槽位/指针回绕；记录每个被接受 UID 的去向与输出事件。
  expected: 每个被接受 store flow 只在真实下游 handshake 上完成一次：普通项恰好一次 Sbuffer 完成义务（跨 16B 为有序两段但一次完成）、NC/MMIO 恰好一次 req/响应/WB、CBO 恰好一次状态机/WB；无重复释放/写/写回，取消项不再产生输出，窗口结束时无额外
    UID 输出。
  oracle: 独立 UID 账本按输入历史逐项记账并核对完成计数；依据设计规格 FC-RETIRE-ONCE（basis inferred，来源设计规格与下游握手合同）。
  completion: 每个接受 flow 完成计数恰好 1，取消项 0，完成后有限窗口内无再次输出与未结清 UID。
  status: active
- id: S-CREDIT-PREFIX-MIXED
  requirement: FC-CREDIT-PREFIX
  stimulus: 构造普通项、跨 16B 普通项、NC/MMIO/CBO/zero 混合的连续 ready 前缀，控制 Sbuffer 写请求真实 fire 时序并施加背压，记录每拍 writeToSbuffer fire、sqDeq_valid/bits
    与 io_sqDeqPtr；观察 T 拍 fire 后 T+1 拍信用可用性。
  expected: Sbuffer credit 仅属于完整普通 cacheable store；写请求真实 fire 后产生 credit（跨 16B 仅尾段 fire 产生 1 个），普通项 dequeue 消耗 1；NC/MMIO/CBO/zero
    不消耗 Sbuffer credit；仅连续 ready 前缀可出队；T 拍 fire 的 credit 在 T+1 拍才可用；无欠账或溢出。
  oracle: 独立信用/前缀账本按公开输入历史与握手事件逐拍计算余额和可出队前缀；依据设计规格 FC-CREDIT-PREFIX（basis inferred，来源 DeqModule.sv#credit 与设计规格）。
  completion: 前缀内全部项在有限窗口内出队且 sqDeq 反馈完整；无欠账、溢出或永久停顿；T/T+1 相位逐拍一致。
  status: active
- id: S-CREDIT-SPECIAL-ORDER
  requirement: FC-CREDIT-PREFIX
  stimulus: 历史 special_order 最小探针：保留一个较老普通项且让其写 Sbuffer 请求完全背压（消费 0 次），同时让更年轻 NC 项收到 idResp(!is2lq) 或 IO/MMIO 项实际 writeBack
    fire；观察 io_sqDeqPtr、sqDeq_valid/bits 与旧普通项请求。
  expected: 旧普通请求未真实消费时，不得释放旧 SQ 项或推进 io_sqDeqPtr；即使更年轻 NC 已确认或 MMIO 已完成，较老普通项仍阻断连续前缀；旧普通请求的载荷保持至真实 fire。
  oracle: 独立前缀/credit 顺序账本：普通项完成义务与连续前缀规则；依据设计规格 FC-CREDIT-PREFIX 中 special_order probe（basis inferred）。
  completion: 在年轻特殊项完成而旧普通请求仍背压的窗口内，旧 SQ 未释放且 sqDeqPtr 未推进；解除背压后按序完成。
  status: active
- id: S-CREDIT-VECINACTIVE
  requirement: FC-CREDIT-PREFIX
  stimulus: 尝试构造 vecInactive 特殊项与普通项混合前缀以观察其不消耗 Sbuffer credit 的行为。
  expected: 按合同 vecInactive 不应消耗 Sbuffer credit；生成 RTL 中该字段为常量接 0，无法构造动态前态。
  oracle: 缺少独立 vecInactive 语义/导出合同（设计规格 OBS-PSQ-ENTRY）；当前无合法动态激励依据。
  completion: 取得 vecInactive 动态合同与导出后重开场景；在此之前不声称覆盖该路径。
  status: deferred
  reason: 生成 RTL 中 vecInactive 固定接 0 且无顶层端口，无法动态构造与观察（OBS-PSQ-ENTRY）。
- id: S-CREDIT-MULTI-FLOW
  requirement: FC-CREDIT-MULTI
  stimulus: 合法派发多 flow uop，按 flow 顺序逐步释放前序 flow 并延迟最后 flow；同时观察 io_sqDeqPtr、sqDeq_valid/bits、io_sqEmpty 与后续虚拟 uop 的写/完成。
  expected: PSQ 通过 io_sqDeqPtr 与 sqDeq(valid,bits) 反馈真实出队进度；VSQ 只有在同一虚拟 uop 的所有物理 flow 均真实释放后才退休该项；前序 flow 完成不得提前产生虚拟释放或重复反馈；后续
    uop 在虚拟项退休后按分配顺序启动并完成。
  oracle: 独立 uop/flow 与反馈时序账本按真实释放事件建立预期；依据设计规格 FC-CREDIT-MULTI（basis inferred）。
  completion: 多 flow uop 全部 flow 完成后虚拟项恰好退休一次；后续 uop 在有限窗口内启动并完成。
  status: active
- id: S-READY-STA-WRITE
  requirement: FC-READY-STA
  stimulus: 合法前态下 StoreUnit 角色驱动 2 路 io_fromStoreUnit_storeAddrIn_*（含 tlbMiss=0/1、isLastRequest=0/1、size/offset 组合）与 2 路 io_storeDataIn_*；并在
    STA 次拍配对 storeAddrInRe；随后观察 ready 与写出。
  expected: 2 路 STA 按 sqIdx 低 6 位写入地址/属性/byteMask；只有 isLastRequest 且 !tlbMiss 才置 addrValid；tlbMiss 或 isLastRequest=0 不置 addrValid；STD
    按 sqIdx 写 data（CBO.zero 写全零）；合法写入槽的 ready 推进及写出 data/mask/PA 与独立历史一致。
  oracle: 独立输入历史逐槽 addr/data 有效性与 byteMask/data 模型；依据设计规格 FC-READY-STA（basis inferred，来源 PhysicalStoreQueue.sv#sta-std 与设计规格）。
  completion: 所有合法写入槽按 ready 推进并写出正确 data/mask/PA；tlbMiss 不置 addrValid；槽历史结清。
  status: active
- id: S-READY-STA-ATTR
  requirement: FC-READY-STA
  stimulus: 合法驱动 isUnalign/cross16Byte 组合、CBO 类别字段、storeAddrInRe 的 nc/mmio/memBackTypeMM/hasException/isLastRequest，以及同槽重试历史；随后触发写出/forward/异常路径。
  expected: storeAddrInRe 与前拍 STA 配对写入 nc/mmio/memBackTypeMM/hasException/isLastRequest；cross16Byte/isCbo 记录交叉与 CBO 属性；同槽重试保持合同状态；后续写出/forward/异常行为与这些属性一致，无属性丢失或错配。
  oracle: 独立 STA 前拍/次拍配属历史账本；依据设计规格 FC-READY-STA（basis inferred）。
  completion: 每笔配对属性在后续写出/forward/异常输出中可核到一致结果，同槽重试保持状态并完成一次。
  status: active
- id: S-READY-VEC-HOLE
  requirement: FC-READY-VEC
  stimulus: 合法分配一个物理窗口内的多槽存储，经 STA/STD 先使后部槽 ready、前部留洞；随后补齐洞并推进到跨物理窗口回绕；按 GatedValidRegNext 相位观察 64 位位图与指针。
  expected: io_toLoadQueue_stAddrReadySqPtr/stDataReadySqPtr 指向连续 ready 前缀后的下一未 ready 槽，不越过 enqPtr/physicalUpper 且不低于 deqPtr；洞阻断后续项；stAddrReadyVec_*/stDataReadyVec_*
    按一拍相位反映每槽 addrValid/dataValid；补洞后前缀按连续规则推进并可跨物理窗口回绕。
  oracle: 独立逐槽有效历史账本加注册位图相位模型（由设计规格 FC-READY-VEC 的 inferred 时序约定）；不读取 DUT 内部信号。
  completion: 洞存在时指针停在洞；补洞后前缀在有限窗口内推进至 physicalUpper 且不越界；指针/位图按相位与独立账本一致。
  status: active
- id: S-WRITE-SBUF-BASE
  requirement: FC-WRITE-SBUF
  stimulus: 合法 committed 普通项使用不同 size/offset/data/mask，令 Sbuffer 角色在 io_writeToSbuffer_req_0/1 上施加同时两端口请求、单端口就绪与长时间背压；记录每次
    valid&ready fire 与 io_sqDeqPtr/sqDeq。
  expected: writeToSbuffer 请求携带按 vaddr 旋转对齐后的 128-bit data、16-bit mask、48-bit 对齐地址、50-bit 对齐 vaddr 与 wline；ready 背压期间 valid/payload
    稳定；端口 1 不先于端口 0 fire；仅真实 valid&ready fire 产生副作用并推进 deq/credit；每个普通 store 恰好完成一次写并释放。
  oracle: 独立原始 store 字节/mask/地址对齐与填充模型，按输入 STA/STD 历史计算期望写请求；依据设计规格 FC-WRITE-SBUF（basis inferred）。
  completion: 每个普通 store 在有限窗口内完成一次写并释放；背压期间不丢失、不重复，端口 1 不先于端口 0；fire 前不推进释放。
  status: active
- id: S-WRITE-SPLIT-BOUNDARY
  requirement: FC-WRITE-SPLIT
  stimulus: 合法构造跨 16B、跨 cache line、跨页及连续向量 store，配置匹配 sqIdx 的 UnalignQueue 第二页条目与 size/offset/vaddr/paddr 边界；观察 writeToSbuffer
    两端口 data/mask/addr/vaddr/wline/fire 与 unalignQueueReq_ready。
  expected: 按 vaddr[3:0] 旋转 data/mask；连续向量 byteMask 按合同；跨 16B 分成两段（端口 0 低段、端口 1 高段，addr/vaddr 加 16，mask 按 16B 分界切割）；跨页第二页
    paddr 取自匹配 sqIdx 的 UnalignQueue 条目，否则由 cross16Byte 产生 paddrHigh+16；wline 仅在非跨 16B 的 CBO.zero 为 1；两段按序各 fire 一次且仅产生一个普通
    credit；第二页 PA 不写错。
  oracle: 独立按页/16B 边界拆分原始字节的模型，独立 UQ 2 项条目账本提供第二页 PA；依据设计规格 FC-WRITE-SPLIT（basis inferred）。
  completion: 跨 16B/跨页项两段在有限窗口内按序各 fire 一次且仅产生一个普通 credit；第二页 PA 来自匹配 sqIdx 的 UQ 条目；wline 条件正确。
  status: active
- id: S-WRITE-UQ-FIFO
  requirement: FC-WRITE-UQ
  stimulus: 合法构造 STA S1 第二页请求并按 addrReadyPtr 匹配入队，填满 2 项；执行 deq fire；在条目 1/2 存在时施加覆盖头部/尾部/边界 sqIdx 与 flag 的合法 redirect；恢复后发起复用请求。
  expected: UnalignQueue 仅在 !full、!redirect_valid 且请求 sqIdx==addrReadyPtr 时对 unalignQueueReq 给出 ready；保存 paddr[47:12] 与 sqIdx；按入队顺序输出
    head(valid=!empty)，deq fire 才出队；redirect 取消 sqIdx>=redirectPtr 的已分配项并回收 enqPtr，redirect 当拍 ready=0；已取消项不再影响第二页输出/forward，幸存项保持顺序，回收后槽可复用并给出正确第二页
    PA。
  oracle: 独立 2 项 FIFO 与取消边界模型，按请求与 redirect 历史计算 ready/顺序/保留集；依据设计规格 FC-WRITE-UQ（basis inferred）。
  completion: 2 项条目按序入队/出队/取消并在有限窗口内复用；redirect 当拍 ready=0；已取消项不再影响输出。
  status: active
- id: S-FWD-PIPE-TIMING
  requirement: FC-FWD-PIPE
  stimulus: LoadQueue 角色在 3 路 io_forward_0..2 上驱动合法 s0Req(valid/vaddr/sqIdx/size/loadWaitBit/loadWaitStrict/waitSqIdx) 与对应
    s1Req(paddr/s1Kill) 序列，包含连续查询、间隔与 s1Kill；也含越出物理窗口的查询标记。
  expected: 每路 s0Req.valid 后第 2 个 clock 上升沿 s2Resp_valid 有效；s1Kill 撤销该次响应；未被 kill 的每次合法查询恰好产生一次响应，被 kill 不产生；s2Resp 标志/数据与
    valid 同拍；接口无 s1Resp 端口；越窗口查询进入需重放/无效域。
  oracle: 独立两拍流水模型与查询历史（s0 采样到 s1 再到 s2 的相位、kill 清除）；依据设计规格 FC-FWD-PIPE（basis inferred，来源 ForwardModule.sv#query 与设计规格）。
  completion: 每次未被 kill 的合法查询在固定两拍后恰好一次 s2Resp_valid；被 kill 查询无响应；观察窗口内无额外响应。
  status: active
- id: S-FWD-MATCH-ORDER
  requirement: FC-FWD-MATCH
  stimulus: 合法建立存储历史并通过 3 路 Load 查询覆盖：older 有效/无效/年轻候选、无重叠、多候选、回绕前后、越出窗口；用不同 vaddr/sqIdx 选出最年轻 older 候选可区分的样本。
  expected: s1 在 older 条目域（deqPtr 到 load sqIdx，含回绕 flag）内匹配 addrValid 且字节范围重叠的 store；年轻、无效、无重叠、越窗口候选不得参与；选出最年轻 older 候选；多候选仅完全覆盖
    load 范围才安全，否则 matchInvalid/forwardInvalid 表示需重放；无匹配不得返回命中。
  oracle: 独立年龄/字节范围/VA-PA 匹配模型，按输入 store/load 历史选择最年轻 older 重叠候选；依据设计规格 FC-FWD-MATCH（basis inferred）。
  completion: 每次查询在固定响应拍给出最年轻 older 候选命中/重放结论；无匹配不命中；multi-hit 不全覆盖必须标记重放。
  status: active
- id: S-FWD-MATCH-SPECIAL
  requirement: FC-FWD-MATCH
  stimulus: 合法构造 cross16Byte store、CBO 同 cacheline（zero 与非 zero）、UnalignQueue 更老跨页 store 第二页 PA、以及 VA1/VA2 不同旧 store 映射同一
    PA 的历史，并经 3 路 Load 查询检查匹配。
  expected: 匹配包含同 16B/下一 16B、虚拟页 tag/页内偏移、CBO 同 cacheline 及 UQ 第二页 PA；CBO.zero 可参与数据转发，非 zero CBO 不得转发数据（forwardInvalid）；UQ
    有效条目第二页 PA 参与匹配，已取消条目不得命中；VA/PA 候选不一致由 matchInvalid 要求重放。
  oracle: 独立 VA/PA 与 UQ 条目匹配模型及 CBO 类别规则；依据设计规格 FC-FWD-MATCH（basis inferred）。
  completion: 每类特殊候选在固定响应拍给出正确命中/无效/重放结论；非 zero CBO 不返回数据转发；取消 UQ 条目不命中。
  status: active
- id: S-FWD-OUT-PA-DATA
  requirement: FC-FWD-OUT
  stimulus: 合法查询覆盖：选中项缺 dataValid、strict/non-strict 等待存在未就绪旧项、waitSqIdx 在途/退休/越界、VA1/VA2 不同旧 store 映射同一 PA 的不一致历史、以及不重叠/年轻/无字节重叠反例。
  expected: forwardData/forwardMask 按选中 store 的 data/byteMask 与 load offset/size 旋转提取且只返回有效字节；dataInvalid 在选中项缺 dataValid
    时报告对应 SqPtr；addrInvalid 在 strict 等待存在未就绪旧项或精确 waitSqIdx 未就绪/越界时报告等待 SqPtr；虚拟 CAM 与物理 CAM 对同一 older 有效重叠候选不一致时必须 matchInvalid
    要求重放，不得返回旧值；非掩码字节不承诺。
  oracle: 独立字节提取/等待/PA 历史模型；依据设计规格 FC-FWD-OUT（basis inferred，来源 ForwardModule.sv#s2 与设计规格）。
  completion: 每次有效响应在固定响应拍给出完整字节/等待/重放结论；VA/PA 候选不一致必须 matchInvalid 而不得返回旧值完成。
  status: active
- id: S-SPECIAL-NC-FLOW
  requirement: FC-SPECIAL-NC
  stimulus: 合法 ROB head 许可下分别派发 NC（isNC=1）与 MMIO/IO 项，施加 toUncacheBuffer req 背压、idResp(is2lq=0/1) 与 resp_valid 时序噪声、writeBack
    背压；记录 io_toRob_mmioBusy 与是否出现 writeToSbuffer。
  expected: 对 head 处已 committed、addr/data 有效、无异常、非 cacheable store：isNC 向 UncacheBuffer 发一次 req（robIdx/addr/vaddr/64-bit data/8-bit
    mask/id/nc/memBackTypeMM），收到 idResp(!is2lq) 后结束请求状态并释放；非 NC 发请求后等待 resp 再经 writeBack 完成；请求/响应/writeBack 背压时期 valid/bits
    保持；请求期间 io_toRob_mmioBusy=1；NC/MMIO 不写 Sbuffer；响应只消费一次且不重复发请求。
  oracle: 独立 NC/MMIO 状态机与输入历史账本；依据设计规格 FC-SPECIAL-NC（basis inferred/open，来源 DeqModule.sv#uncache 与设计规格）。
  completion: NC 在 idResp(!is2lq) 后有限窗口内释放一次；MMIO 在 resp 后经 writeBack fire 完成一次；背压保持，无重复请求、无 Sbuffer 写。
  status: active
- id: S-SPECIAL-CBO-FLOW
  requirement: FC-SPECIAL-CBO
  stimulus: 合法 ROB head 许可下对 clean/flush/inval 三类非 zero CBO 分别驱动，控制 sbufferCtrl.resp_empty 时序、DCache req/resp 背压与 denied/corrupt
    组合；另对 zero 观察是否走专属序列。
  expected: 先经 sbufferCtrl.req.flush 等待 resp.empty 且 EnterSbufferQueue empty；非 zero 再向 DCache 发一次 req（opcode=cboType、对齐 64-bit
    PA），等待 resp 后 writeBack；DCache resp denied/corrupt 记录为 accessFault/hardwareError 并随 writeBack/exceptionInfo 输出，保持至真实 WB
    fire；请求/响应/写回背压保持；非 zero CBO 不产生普通 Sbuffer 数据写；zero 不向 DCache 发 req 并走 FC-ZERO-SEQ 专属序列。
  oracle: 独立 CBO 状态机与 flush/req/resp/WB 序列账本；依据设计规格 FC-SPECIAL-CBO（basis inferred）。
  completion: 非 zero 三类在有限窗口内完成各自 flush/req/resp/writeBack 一次；denied/corrupt 保持至 WB fire；不产生意外普通写数据；zero 不向 DCache 发请求。
  status: active
- id: S-SPECIAL-EXC-ITEM
  requirement: FC-SPECIAL-EXC
  stimulus: 合法 STA 第二拍置 hasException=1 并与普通/特殊项混排，推进 ROB/释放并施加 io_writeBack 背压；记录是否出现任何写请求。
  expected: hasException=1 的 store 不得产生 writeToSbuffer/toUncacheBuffer/toDCache 写请求或数据副作用，不满足普通 commit/完成条件；io_exceptionInfo/io_writeBack
    在有效拍按已导出字段报告 robIdx、isHyper、exceptionVec_7/19、vaddr、debugInfo_isMMIO/isNCIO 并与来源一致，错误位保持至真实 writeBack fire；缺失的向量元数据/GPAddr
    不假定正确。
  oracle: 独立异常项账本与已导出字段映射；依据设计规格 FC-SPECIAL-EXC（basis open，来源设计规格 OBS-EXC-META）。
  completion: 异常项在有限窗口内按已导出字段写回/报告一次且无写副作用；已导出字段与账本一致并保持至真实 fire；未导出字段保持未验证。
  status: active
- id: S-SPECIAL-WB-BACKPRESSURE
  requirement: FC-SPECIAL-WB
  stimulus: 对 io_writeBack/io_exceptionInfo 施加随机与长背压，同时让队列占用越过公开 forceWrite 阈值候选边界；检查 toUncacheBuffer/toDCache 请求在背压下的 valid/bits
    稳定性与后续完成。
  expected: writeBack 为 valid/ready 通道：valid 高时 bits(robIdx、exception bits、debugInfo) 稳定直至 ready，恰好完成一次；exceptionInfo 与 writeBack
    同轮一致；下游未 ready 不得丢失/重复写回或提前释放；sbufferCtrl.req.forceWrite 按公开输出观察置位/保持/清零现象（RTL 阈值 >8'h3B/>8'h36 保持，参数未定）；特殊请求/响应/WB 背压不改变已完成结果。
  oracle: 独立握手/背压账本与公开 forceWrite 观察；精确阈值缺参数合同，forceWrite 阈值项标为 open；依据设计规格 FC-SPECIAL-WB（basis inferred）。
  completion: 背压解除后有限窗口内恰好完成一次 writeBack；exceptionInfo 同轮一致；forceWrite 精确阈值未定项保持 open，不伪造断言。
  status: active
- id: S-ZERO-ORDER
  requirement: FC-ZERO-SEQ
  stimulus: 在老普通项仍驻留 Sbuffer 时，发射 ROB head 许可的 CBO.zero，控制零写接受与 sbufferCtrl.resp_empty 时序，并施加 writeBack 背压；观察 writeToSbuffer
    零写 data/mask/wline/addr/fire、flush、writeBack、sqDeqPtr/sqDeq、sqEmpty。
  expected: CBO.zero 先经 writeZero 将全零（wline=1，非跨 16B）写经 DeqModule/EnterSbufferQueue 到 Sbuffer；零写实际进入/被接受后转 flushSb，置 sbufferCtrl.req.flush
    并等待 resp.empty 且 EnterSbufferQueue empty，随后才 writeBack 并释放 SQ 项；零写阶段不产生普通 Sbuffer credit（sqDeqPtr 不提前移动）；老普通项驻留时零写顺序不越序。
  oracle: 独立顺序账本（老普通项→零写→flush/drain→WB/释放）与零写载荷模型；依据设计规格 FC-ZERO-SEQ（basis inferred）。
  completion: 零写在有限窗口内实际进入/被消费，flush/empty 完成后才 WB/释放一次；零写阶段无普通 credit；顺序与账本一致。
  status: active
- id: S-RECOVER-PROTO-TRANSITION
  requirement: FC-RECOVER-PROTO
  stimulus: 在合法前拍 dispatch 后由上游 ROB/redirect 角色在 io_redirect 上施加不同 robIdx/level/isFormer 的 redirect，包含连续 redirect；恢复期间不发射新
    dispatch；观察 sqRedirectPtr_valid/bits、sqRecoverStall 与后续恢复完成。
  expected: io_redirect_valid 到来时记录 level/robIdx/isFormer，VSQ 进入恢复状态机并按 robIdx 与 level/isFormer 取消后缀/保留幸存前缀；io_toLsqEnqCtrl_sqRedirectPtr_valid/bits
    指向恢复后的胜利尾指针，恢复期间 io_toLsqEnqCtrl_sqRecoverStall 为高，ptr 有效时 stall 必须为高，恢复结束 stall 落下；redirect 有效当拍不入队；连续 redirect 重启/保持恢复。
  oracle: 独立恢复模型与上游重发账本（level/isFormer 精确边界与恢复拍数缺独立合同，标 gap/open）；依据设计规格 FC-RECOVER-PROTO（basis open）。
  completion: 恢复在有限拍内结束且 stall 落下，sqRedirectPtr 指向胜利 tail；stall 期间 ptr 有效；精确拍数与 level/isFormer 边界需合同确认后方可关闭。
  status: active
- id: S-RECOVER-REUSE-SAME-SLOT
  requirement: FC-RECOVER-REUSE
  stimulus: 在活动项/等待响应/WB/forward 等状态施加合法 redirect 取消部分项；恢复完成后用新 UID 复用被取消的同物理槽并完成；记录恢复前后全部下游 handshake、forward s2Resp、sqDeqPtr/sqDeq、sqEmpty。
  expected: redirect 取消的物理/虚拟项不再产生 writeToSbuffer/toUncacheBuffer/toDCache、writeBack、forward 命中或完成副作用（无 ghost）；PSQ 只保留 [deqPtrExt.head,
    redirectPtr) 条目并取消范围外项；已 committed 幸存项保持数据/许可；恢复后同槽新 UID 按其身份恰好完成一次。
  oracle: 独立取消/新 owner 账本：取消集合、幸存集与同槽新 UID 身份；依据设计规格 FC-RECOVER-REUSE（basis open）。
  completion: 取消项在观察窗口内无 ghost 副作用；幸存项数据/许可保持；恢复完成后同槽新 UID 在有限窗口内恰好完成一次。
  status: active
- id: S-RECOVER-UQ-CANCEL
  requirement: FC-RECOVER-UQ
  stimulus: 在 UnalignQueue 有 1/2 项时施加覆盖头部/尾部/边界 sqIdx 与 flag 的合法 redirect；检查 redirect 当拍及之后 unalignQueueReq_ready、第二页 writeToSbuffer、forward
    s2Resp 与复用请求。
  expected: redirect 时 UnalignQueue 按 sqIdx 与 redirectPtr（含 first/second flag 比较）取消所有 >=redirectPtr 的已分配项并回收 enqPtr，redirect
    当拍禁止入队（unalignQueueReq_ready=0）；未取消项保持顺序，deq fire 释放 head；forwardValid/forwardEntries 只输出有效条目，已取消第二页不再被 forward 命中；回收槽可复用并给出正确第二页
    PA。
  oracle: 独立 2 项队列 + cancel 模型（每项 sqIdx/flags/paddrHigh 与 allocated 状态）按合法请求/redirect 历史计算保留/取消集合；依据设计规格 FC-RECOVER-UQ（basis
    inferred）。
  completion: 取消集合在 redirect 后不再入队或命中；幸存项按序释放；回收槽在有限窗口内可复用并给出正确第二页 PA；redirect 当拍 ready=0。
  status: active
- id: S-CAP-FULL-BOUNDARY
  requirement: FC-CAP-FULL
  stimulus: 在合法外部发行账本下经 dispatch/STA/STD 逐步填满文档记载的 64 物理窗口/128 虚拟容量候选边界，并在 63/64/127/128 附近触发读写释放与 full 释放后再发行新 UID；同时观察 io_sqFull/io_sqEmpty/io_physicalUpperSqIdx/io_sqDeqPtr。
  expected: 容量内已接受事务在有限窗口内全部完成且不越代、不丢失；io_sqFull 置位/释放与独立容量账本及寄存延迟一致；io_sqEmpty=VSQ空且PSQ空；io_physicalUpperSqIdx 约束外部 STA/STD
    窗口；full 释放后新 UID 可继续分配并完成；63/64/127/128 精确阈值与 SqPtr flags 语义待参数确认。
  oracle: 独立容量/物理窗口/标志位账本（文档记载 64/128 为候选，Parameters.scala/DefaultConfig 缺失，精确阈值 open）；依据设计规格 FC-CAP-FULL（basis open）。
  completion: 容量内已接受事务全部完成且不越代/不丢失；full 释放后新 UID 完成；精确阈值未确认项保留 open，不强行定论。
  status: active
- id: S-CAP-DRAIN-MIXED
  requirement: FC-CAP-DRAIN
  stimulus: 合法停止新发射后，让混合 UID 队列在公平下游消费与背压下排空，并使占用跨 forceWrite 阈值；记录 io_sqEmpty、全部完成 handshake、sqDeqPtr/sqDeq、forceWrite/flush
    与外部 UID 账本。
  expected: 所有已接受有效 UID 在有限拍内各完成一次并最终 io_sqEmpty=1，无丢失/重复；full 释放后新 UID 可继续分配；sbufferCtrl.req.forceWrite 在占用达阈值时可助攻排空（精确阈值/上界缺参数合同，标
    open）。
  oracle: 独立 UID 账本与公平消费假设；有界完成时间与 forceWrite 阈值依赖缺失参数/公平合同，标 open；依据设计规格 FC-CAP-DRAIN（basis open）。
  completion: 停止发射后所有已接受 UID 在公平下游有限窗口内各完成一次并最终 sqEmpty=1；不以超时上界替代完成义务；精确上界未定项保持 open。
  status: active
- id: S-CONCURRENT-MIXED
  requirement: FC-CONCURRENT
  stimulus: 用固定种子生成合法混合并发流：多 lane dispatch、STA/STD、3 路 forward 查询、普通/NC/MMIO/CBO/zero 写出、Sbuffer/DCache/Uncache/ROB 背压、redirect/恢复/复用与多圈回绕；刺激由外部
    producer 编码构造，不以模型内部状态决定。
  expected: 所有已接受 flow 的公开输出与按输入历史建立的独立 UID/地址/数据账本一致：每项完成一次、顺序/许可/数据/forward/invalid 标记一致，发生错误时允许重放但不得返回错值，无跨槽污染或残留，最终可排空；固定种子可复现。
  oracle: 独立 UID/地址/数据账本与合法 producer/consumer 合同（当前部分 inferred/open）；大空间采用定向边界加固定种子分层抽样，不声称穷举全集。
  completion: 所有已接受 UID 在有限窗口内各完成一次并最终排空，比较每个真实握手/响应拍的公开输出与独立账本。
  status: active
- id: S-FAULT-INVARIANTS
  requirement: FC-FAULT
  stimulus: 静态审阅列出的合法域内不变量（如 NC 不跨 16B、Sbuffer 端口前缀火、credit 不欠账、指针不越界、不 double deq/allocate 等）在合法输入下持续观察；非法域探针单独列示，不混入正常功能用例。
  expected: 合法域内公开输出不变量持续成立；若合法输入触发可观察错误，保留普通 FAIL 与反例；生成 RTL 无断言输出，源码 XSError 条件可达性不可仅以未触发为证明，缺独立 producer/失败语义合同时保持 open/INCOMPLETE。
  oracle: 静态审阅断言条件与公开端口协议不变量（源码断言未保留，缺独立失败语义合同，basis open）；不读取 DUT 内部未导出状态。
  completion: 合法域不变量持续成立或保留普通 FAIL 反例；不可达条件需独立 producer 合同证据，否则保持 open/INCOMPLETE。
  status: active
- id: S-LEGAL-CONTRACT-DEFERRED
  requirement: FC-LEGAL-DOMAIN
  stimulus: 取得独立 producer/backend/ROB/StoreUnit 合法域与容量合同后，再构造可独立判定的边界历史。
  expected: 合同确认前不定义新的独立期望；当前候选协议覆盖由 S-LEGAL-HISTORY 的 active 比较承担。
  oracle: 缺独立 producer/backend/ROB/StoreUnit 合法域合同与 Parameters.scala/DefaultConfig。
  completion: 取得合同并补充合法域边界比较后才可关闭该项；当前不计验证完成。
  status: deferred
  reason: 缺少独立 producer/backend/ROB/StoreUnit 合法域合同与参数定义；M-LEGAL-CONTRACT-GAP 保持 gap，承接方为上游接口合同提供者。
- id: S-DISPATCH-SNAPSHOT-DEFERRED
  requirement: FC-DISPATCH-LANES
  stimulus: 需取得并导出 enq 接受/内部快照字段后才能构造逐字段检查。
  expected: 顶层无 enq.canAccept/resp 与内部快照端口（OBS-ENQ-ACCEPT），只能由下游 flow/完成间接核对。
  oracle: 缺内部快照可观察端口与独立合同。
  completion: 导出或独立合同确认后再补逐字段比较；当前不计完成。
  status: deferred
  reason: 顶层无内部快照端口（OBS-ENQ-ACCEPT），M-DISPATCH-SNAPSHOT-GAP 保持 gap，承接方为接口/导出定义。
- id: S-MULTIFLOW-BOUND-DEFERRED
  requirement: FC-DISPATCH-MULTIFLOW
  stimulus: 取得 SQ Multiple/SnapshotInterval 参数合同后构造 numLsElem 上限边界历史。
  expected: numLsElem 上限与快照间隔需由公开参数定义后才能定义独立期望。
  oracle: 缺 Parameters.scala/DefaultConfig 参数合同。
  completion: 参数提供并确认上限后补边界比较；当前不计完成。
  status: deferred
  reason: Parameters.scala/DefaultConfig 未提供，多 flow 上限与 SnapshotInterval 参数保持 open；M-MULTIFLOW-BOUND-GAP 由参数定义方承接。
- id: S-PERMIT-WIDTH-DEFERRED
  requirement: FC-PERMIT-COMMIT
  stimulus: 需导出或独立说明 committed/allValid/commitPtr 内部宽度后才能直接断言每拍 4 项推进。
  expected: 顶层未导出内部 commitPtr（OBS-PSQ-ENTRY），公开写出时序只能间接约束。
  oracle: 缺内部宽度合同与观察端口。
  completion: 取得独立说明或导出后补逐拍断言；当前不计完成。
  status: deferred
  reason: committed/allValid 与 commitPtr 未导出（OBS-PSQ-ENTRY）；M-PERMIT-WIDTH-GAP 保持 gap，承接方为内部观察合同提供者。
- id: S-FWD-PIPE-NOS1RESP-DEFERRED
  requirement: FC-FWD-PIPE
  stimulus: 检查不存在于顶层接口的 s1Resp 额外输出。
  expected: 顶层接口无 s1Resp 端口，无对应可观察输出；只能以 s2Resp 每次查询至多一次有效响应佐证。
  oracle: 接口合同明确无 s1Resp 端口；该项为接口结构约束。
  completion: 由接口合同确认无 s1Resp 端口后关闭；当前保留为待确认缺口。
  status: deferred
  reason: 顶层接口无 s1Resp 端口，无对应可观察输出；M-FWD-PIPE-NOS1RESP-GAP 保持 gap，承接方为接口合同确认方。
- id: S-SPECIAL-NC-ERR-DEFERRED
  requirement: FC-SPECIAL-NC
  stimulus: 取得 UncacheBuffer 的 idResp mid/nc 与 resp corrupt/denied 错误语义及导出端口后再构造。
  expected: 生成顶层/DeqModule 仅有 idResp.valid/is2lq 与 resp.valid，无 mid/nc/corrupt/denied 端口（OBS-UNCACHE-RESP）。
  oracle: 缺独立 UncacheBuffer 合同与导出。
  completion: 取得合同并导出错误响应字段后补比较；当前不计完成。
  status: deferred
  reason: 无 Uncache 错误响应端口（OBS-UNCACHE-RESP）且缺独立合同；M-SPECIAL-NC-ERR-GAP 保持 gap，承接方为 UncacheBuffer 合同提供者。
- id: S-CBO-TLBMISS-DEFERRED
  requirement: FC-SPECIAL-CBO
  stimulus: 取得 CBO 在 TLB miss 下的独立行为合同后构造合法边界。
  expected: 当前无法为 CBO TLB miss 定义合法输入与独立判据。
  oracle: 缺 CBO TLB miss 独立合同。
  completion: 取得合同并补样本后关闭；当前不计完成。
  status: deferred
  reason: CBO TLB miss 缺独立合同；M-CBO-TLBMISS-GAP 保持 gap，承接方为 StoreUnit/MMU 接口合同提供者。
- id: S-EXC-GAP-FIELDS-DEFERRED
  requirement: FC-SPECIAL-EXC
  stimulus: 需导出 gpaddr/向量元数据/vaNeedExt/isForVSnonLeafPTE/uopIdx/vl/vstart 等异常字段后逐字段核对。
  expected: 生成顶层 io_exceptionInfo 仅导出 valid/robIdx/exceptionVec_7,19/vaddr/isHyper，缺失字段（OBS-EXC-META）无端口观察。
  oracle: 缺 ExceptionInfoGen/ROB 消费者合同与字段导出。
  completion: 导出缺失字段并取得独立字段合同后补比较；当前不计完成。
  status: deferred
  reason: 缺异常元数据导出（OBS-EXC-META）与消费者合同；M-EXC-GAP-FIELDS 保持 gap，承接方为 ExceptionInfoGen/ROB 合同提供者。
- id: S-WB-FORCEWRITE-DEFERRED
  requirement: FC-SPECIAL-WB
  stimulus: 取得 ForceWriteUpper/Lower 参数定义后构造 forceWrite 阈值置位/保持/清除边界。
  expected: 当前只能观察现象，不能断言精确阈值。
  oracle: 缺 ForceWriteUpper/Lower 参数定义（RTL >8'h3B/>8'h36 保持）。
  completion: 参数提供并确认阈值后补边界比较；当前不计完成。
  status: deferred
  reason: 缺 ForceWriteUpper/Lower 参数合同；M-WB-FORCEWRITE-GAP 保持 gap，承接方为参数/接口合同提供者。
- id: S-RECOVER-PROTO-GAP-DEFERRED
  requirement: FC-RECOVER-PROTO
  stimulus: 取得独立 redirect 协议与恢复合同后构造 level/isFormer 精确边界、恢复拍数与同拍不入队探针。
  expected: 精确取消边界、release/walk 拍数与 redirect 有效当拍不入队语义当前缺独立依据。
  oracle: 缺独立 redirect 协议与 VirtualStoreQueue.scala 源码/恢复合同。
  completion: 合同确认后补精确边界与拍数比较；当前只保留 stall/ptr 协议不变量比较。
  status: deferred
  reason: 缺独立 redirect/恢复合同与 VirtualStoreQueue.scala；M-RECOVER-LEVEL-GAP/M-RECOVER-TIMING-GAP/M-RECOVER-NOENQ-GAP 保持 gap，承接方为恢复协议合同提供者。
- id: S-RECOVER-REISSUE-DEFERRED
  requirement: FC-RECOVER-REUSE
  stimulus: 取得合法重发新 UID 规则与新旧 owner 绑定合同后构造重发/同槽冲突历史。
  expected: 重发规则与 owner 绑定当前缺独立依据，不能定义精确期望。
  oracle: 设计规格 FC-RECOVER-REUSE basis open，缺独立恢复/重发规则。
  completion: 取得合同并补重发比较后关闭；当前不计完成。
  status: deferred
  reason: 缺独立恢复/合法上游重发规则与同槽 owner 绑定合同；M-RECOVER-REISSUE-GAP 保持 gap，承接方为恢复/重发协议合同提供者。
- id: S-CAP-THRESHOLD-DEFERRED
  requirement: FC-CAP-FULL
  stimulus: 取得 Parameters.scala/DefaultConfig 与 63/64/127/128 精确阈值/SqPtr flags 语义后构造边界。
  expected: 当前精确 full 阈值与 flags 语义未确认；RTL allowEnqueue_REG>8'h80 与 Scala allowEnqueue<=StoreQueueSize 表述不一致（basis open）。
  oracle: 缺 Parameters.scala/DefaultConfig 参数合同。
  completion: 参数提供并确认阈值后补比较；当前不计完成。
  status: deferred
  reason: Parameters.scala/DefaultConfig 未提供且阈值表述不一致；M-CAP-THRESHOLD-GAP 保持 gap，承接方为参数配置合同提供者。
- id: S-CAP-DRAIN-GAPS-DEFERRED
  requirement: FC-CAP-DRAIN
  stimulus: 取得 forceWrite 阈值参数与公平/有界完成合同后构造助攻排空与最坏时延边界。
  expected: 当前只要求公平窗口内全部结清，不以超时上界替代完成义务；forceWrite 精确阈值/上界缺参数合同。
  oracle: 缺 ForceWriteUpper/Lower 参数与独立公平/有界完成合同。
  completion: 合同确认后补助攻阈值与有界完成上界比较；当前不计完成。
  status: deferred
  reason: 缺 forceWrite 参数与公平/有界完成合同；M-CAP-DRAIN-FORCE-GAP/M-CAP-DRAIN-BOUND-GAP 保持 gap，承接方为参数与公平性合同提供者。
- id: S-CONCURRENT-SPACE-DEFERRED
  requirement: FC-CONCURRENT
  stimulus: 取得合法 producer 编码/公平性完整合同后构造全空间穷举。
  expected: 当前采用定向边界加固定种子分层抽样，不声称穷举全集。
  oracle: 大空间合法 producer 编码/公平性合同仍 inferred/open。
  completion: 取得独立合同并具备全空间穷举成本依据后关闭；当前不计完成。
  status: deferred
  reason: 缺合法 producer 编码/公平性全空间合同；M-CONCURRENT-SPACE-GAP 保持 gap，承接方为 producer/公平性合同提供者。
- id: S-FAULT-UNREACHABLE-DEFERRED
  requirement: FC-FAULT
  stimulus: 需独立失败语义合同或保留的断言/错误端口以证明 XSError/assert 条件不可达。
  expected: 生成 RTL 未保留断言/错误端口，不能以未触发当证明（basis open）。
  oracle: 缺独立断言失败语义与 producer 合同。
  completion: 取得合同或独立结构可达性证明后关闭；当前不计完成。
  status: deferred
  reason: 源码断言未保留、缺独立失败语义合同；M-FAULT-UNREACHABLE-GAP 保持 gap，承接方为断言/错误语义合同提供者。
```
