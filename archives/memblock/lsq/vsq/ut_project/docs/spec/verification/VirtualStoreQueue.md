
# VirtualStoreQueue 验证规格

## 1. 范围、来源与依据边界

本文件是 VirtualStoreQueue 的验证规格，对应当前工程登记的设计规格 `ut_project/docs/spec/design/VirtualStoreQueue.md`：9 个行为族（G-ADMIT、G-ENDPTR、G-RETIRE、G-PRECOMMIT、G-RELEASE、G-REDIRECT、G-RESET、G-CAPACITY、G-EMPTY）与 17 条要求（R-ADMIT-ORDER 至 R-EMPTY）。工程处于 `derive` 模式，`UTProject(action="inspect")` 返回 `documents={}`、`document_mode=derive`，没有启动时已提供且未变化的独立输入文档；因此本规格全部候选判据保持 `inferred` 或 `open`，不写 `confirmed`，也不把 RTL 内部寄存器/内部状态或本阶段文档当作独立正确性证明。

本阶段只维护 `scenarios` 与 `behavior_matrix`，并同步正文的类别 × 适用结果域矩阵与场景类表；不填写尚未执行的 pass/fail。场景 `status` 仅使用 `active`、`deferred`、`out-of-domain`；`behavior_matrix` 的 `status` 仅使用 `planned`、`gap`、`na`、`out-of-domain`，其中 `planned` 只表示计划，不代表 PASS。实际结果留待后续同轮真实运行与报告给出。

硬件事务与接口角色约定：DUT 顶层只有 `clock` 与高有效异步 `reset`，没有 ready/valid 握手端口，dispatch 是 valid-only 单拍事件。测试环境只扮演上游接口角色：dispatch producer 驱动 `io_enq_req_0..7_*`，ROB producer 驱动 `io_fromRob_robHeadPtr_*` 与 `io_redirect_*`，PSQ consumer 驱动 `io_fromPhysicalQueue_deqPtr_*`；接收端 monitor/scoreboard 只观察 DUT 的 19 个公开输出端口，不读 DUT 内部 `dataEntries`、`snapshotQueue`、`enqPtrVec`、`deqPtrVec`、`retireVec` 等信号作为 oracle。带握手含义的接受判定只按合法输入前态与公开生命周期结果核对，不伪造 `canAccept`/`ready`/`enq.resp`。

### 1.1 API 最小合法事务与完成语义（inferred/open）

本阶段交易 API 只覆盖可独立观测的最小子集，全部结论保持 inferred/open，不构成 confirmed 独立依据：

- 请求发射（emission）：调用者通过事务对象（`DispatchRequest`/等）声明全部字段，由环境驱动通道在单个上升沿前发出；不得缺字段或使用默认零补齐，未知字段必须报错，空闲 lane 由调用者显式使用 `DispatchLane.idle()` 给出。
- 接受（acceptance）：DUT 没有 ready/accept 端口，按设计规格 R-ADMIT-ORDER 的候选合法域，仅 `valid=1 && needAlloc=1` 的 lane 在发射沿被接受并保持 lane 升序压紧；未接受 lane 不得产生额外槽推进。合法前态候选为复位释放后的 idle（公开 `io_sqRecoverStall=0` 且 `redirectPtr.valid=0`），环境在 `io_sqRecoverStall=1` 或 `redirectPtr.valid=1` 时拒绝新的 dispatch（该合法域边界仍为 inferred/open）。
- 响应（response）：发射后的公开输出快照（19 个公开输出，异步复位后或接受沿后的已寄存稳定状态）只与独立输入历史账本比较；本阶段比较字段限于 `empty`、`physicalQueueEnqPtr`、`sqRecoverStall`、`redirectPtr.valid` 等已推断字段，不读取 DUT 内部寄存器，不按实际输出修改 expected。
- 结束（finish）：终态检查只验证无未核对的 checker 义务并执行有界空闲保持观察；不发射新请求、不自动复位或伪造响应、不清空独立账本。由于 retire/release/redirect 合同仍 open，已接受但尚未退休的模型条目在 finish 中如实报告为 outstanding，不强制清零。

关闭条件：上述最小合法事务、接受门控与 finish 终态语义需设计负责人提供独立输入文档确认；未确认前只作为基础 API 实现与自检的 inferred/open 候选，不作为已完成场景或硬件通过依据。

## 2. 类别 × 适用结果域矩阵

下表按行为族列出本次适用的响应结果域与场景状态；`planned` 是计划而非 PASS，`gap` 写明缺口与补法，`na` 写明依据与承接，`out-of-domain` 写明出域承接方。大空间不做全笛卡尔积：128 虚拟槽 × 8 lane × 20-bit 级 numLsElem × 多圈物理指针 × 多类 ROB 身份/redirect 历史的组合不可穷举，本阶段按合法等价类选取边界与关键交叉，并保留成对控制；未展开的交叉在后续随机阶段可选补充，不以抽样替代关键边界。

| 行为族 | 正常完成/更新 | 保持/门控/不匹配 | 边界/回绕 | 取消/恢复 | 复位响应 | 未证明/出域 |
|---|---|---|---|---|---|---|
| G-ADMIT | planned：S-ADMIT-ORDER-DENSE、S-ADMIT-SNAPSHOT-IDENTITY（lane 压紧与快照公开） | planned：S-ADMIT-ORDER-SPARSE（valid/needAlloc 门控、空拍保持） | gap：S-ADMIT-SNAPSHOT-NUMLSELEM 的 numLsElem=16 合法域未确认，仅 0/1/2 有候选依据 | na：redirect 期间的同拍 dispatch 归 G-REDIRECT 及非法域边界，不在本族正常完成内 | na：清零由 G-RESET 承接，本族只使用复位后合法 dispatch 前态 | gap：S-ADMIT-REDIRECT-GUARD（同拍 raw redirect+dispatch 合法性 open，deferred） |
| G-ENDPTR | planned：S-ENDPTR-SNAPSHOT-EXPOSE、S-ENDPTR-TAIL-UPDATE、S-ENDPTR-TAIL-REDIRECT | planned：S-ENDPTR-TAIL-UPDATE 的无接受保持路径 | planned：S-ENDPTR-SNAPSHOT-WRAP（8-bit 物理 end 回绕） | gap：S-ENDPTR-TAIL-PRIORITY 同时 redirectPtr.valid 与 enq 的优先级未确认，deferred | na：尾指针复位清零由 G-RESET 观察 | out-of-domain：物理区间真实分配与半圈歧义由上游分配器/PSQ 承接 |
| G-RETIRE | planned：S-RETIRE-PREFIX-PARTIAL、S-RETIRE-PREFIX-FULL8 | planned：PREFIX-PARTIAL 的 head 前于首项/未分配不退休控制组 | planned：FULL8 的每拍 8 槽上限与 carry；gap：S-RETIRE-ADVANCE-FLOWS 多级延迟精确相位未确认；planned：S-RETIRE-ADVANCE-WRAP | na：取消由 G-REDIRECT 承接 | na：复位由 G-RESET 承接 | out-of-domain：ROB head 合法前进与 isFormer 语义由 ROB 上游承接 |
| G-PRECOMMIT | planned：S-PRECOMMIT-MATCH-EQUAL、S-PRECOMMIT-STATE-HEAD-NO-RETIRE | planned：S-PRECOMMIT-MATCH-MISMATCH（flag/value/isFormer 任一不等或未分配） | planned：S-PRECOMMIT-STATE-HEAD-NO-RETIRE（恰在 head 不自动退休） | gap：S-PRECOMMIT-STATE-MASK 的 valid 屏蔽/保持与 headRobIdx 无 valid 窗口未确认 | na：headRobIdx 未复位、sync 收敛归 G-RESET；本族不比较首次许可前值 | out-of-domain：former/latter 槽语义由上游 ROB 承接 |
| G-RELEASE | gap：S-RELEASE-DEQ-REACHES-END（deqPtr 到达/越过 end 的公开后果，deqCount 缺失） | gap：同一场景的 deqPtr 低于 end 不释放路径缺独立释放事件判据 | gap：同一场景的 8-slot 窗口与多 flow 释放边界 | na：取消由 G-REDIRECT 承接 | na：复位由 G-RESET 承接 | gap：S-RELEASE-DEQCOUNT-EQUIV（deferred）；out-of-domain：PSQ 真实消费由 PhysicalStoreQueue 承接 |
| G-REDIRECT | gap：S-REDIRECT-CAPTURE-SUFFIX、S-REDIRECT-RECOVER-SURVIVOR/EMPTY/HEAD-RETIRED（相位合同 open） | gap：CAPTURE-SUFFIX 的零/空后缀与无取消控制组 | gap：S-REDIRECT-CAPTURE-CONSECUTIVE（连续 redirect，deferred）；RECOVER-HEAD-RETIRED 的 release→walk | gap：S-REDIRECT-RECOVER-SURVIVOR/EMPTY/HEAD-RETIRED（恢复选择与 stall 相位 open） | na：异步清零/收敛由 G-RESET 承接，本族只用复位后合法恢复域 | out-of-domain：flush/redirect 判定范围与同拍 raw redirect+dispatch 由 ROB/producer 承接 |
| G-RESET | planned：S-RESET-ASYNC-IDLE、S-RESET-ASYNC-ACTIVE（异步清零公开项） | gap：S-RESET-CONVERGE（sync-only 空闲边沿收敛窗口 open） | planned：S-RESET-ASYNC-ACTIVE（活动/恢复中复位）；gap：CONVERGE 的 1/3 拍边界未确认 | planned：S-RESET-ASYNC-ACTIVE 覆盖恢复中复位 | planned：两场景在断言沿/保持/释放拍观察；保留保持时长/完整清零集合 open | out-of-domain：未初始化 sync payload 与 headRobIdx 不比较；上层组合不在本 DUT 范围 |
| G-CAPACITY | planned：S-CAPACITY-BOUNDS-VIRTUAL、S-CAPACITY-BOUNDS-PHYSICAL | gap：S-CAPACITY-DOMAIN-LEGAL（无公开 ready/canAccept，容量阻塞不可直接观察） | planned：BOUNDS-VIRTUAL/PHYSICAL 的 128 槽与 64 项跨圈回绕 | na：取消由 G-REDIRECT 承接 | na：复位由 G-RESET 承接 | gap：CAPACITY-DOMAIN-LEGAL（合法 producer 合同 open）；out-of-domain：S-CAPACITY-DOMAIN-OUT-OF-DOMAIN（满/恢复期 dispatch、伪造 ready 由上游承接） |
| G-EMPTY | planned：S-EMPTY-LIFECYCLE（空→非空→空） | planned：S-EMPTY-LIFECYCLE 的部分退休仍非空 | planned：S-EMPTY-WRAP（完整 8-bit 回绕后头尾相等） | gap：S-EMPTY-REDIRECT-ROLLBACK 的回退相位依赖 R-REDIRECT-CAPTURE open 合同 | planned：S-RESET-ASYNC-* 中异步复位后 empty=1 | out-of-domain：empty 是否含物理在途/未释放 flow 的语义由上层/待确认（O-EMPTY） |

## 3. 场景与处置说明

下表列出本验证规格的全部场景 ID、关联要求、场景状态与类别/结果域处置，与第 2 节类别 × 适用结果域矩阵及第 4 节结构化 YAML 保持一致。状态 active 表示本轮计划执行；deferred 表示因独立依据或观察合同缺失而保留缺口，写明关闭条件与承接方；out-of-domain 表示出域并由上游承接。active 场景在本阶段仍只是 planned 计划，不表示已经执行或 PASS。

| 场景 ID | 关联要求 | 状态 | 类别/结果域与处置 |
|---|---|---|---|
| S-ADMIT-ORDER-DENSE | R-ADMIT-ORDER | active | 正常完成/更新：密集 lane 压紧与接受集合 |
| S-ADMIT-ORDER-SPARSE | R-ADMIT-ORDER | active | 保持/门控/不匹配：valid/needAlloc 门控与空拍保持 |
| S-ADMIT-SNAPSHOT-IDENTITY | R-ADMIT-SNAPSHOT | active | 正常完成/更新：ROB 身份与快照公开 |
| S-ADMIT-SNAPSHOT-NUMLSELEM | R-ADMIT-SNAPSHOT | deferred | 边界/回绕：numLsElem=16 合法域未确认 |
| S-ADMIT-REDIRECT-GUARD | R-ADMIT-REDIRECT-GUARD | deferred | 未证明/出域：同拍 raw redirect+dispatch 合法性 open |
| S-ENDPTR-SNAPSHOT-EXPOSE | R-ENDPTR-SNAPSHOT | active | 正常完成/更新：end 快照经 preCommit/redirect 公开 |
| S-ENDPTR-SNAPSHOT-WRAP | R-ENDPTR-SNAPSHOT | active | 边界/回绕：8-bit 物理 end 回绕快照 |
| S-ENDPTR-TAIL-UPDATE | R-ENDPTR-TAIL | active | 正常完成/更新与保持：末 lane 更新、空拍保持 |
| S-ENDPTR-TAIL-REDIRECT | R-ENDPTR-TAIL | active | 正常完成/更新：redirectPtr.valid 优先更新物理尾 |
| S-ENDPTR-TAIL-PRIORITY | R-ENDPTR-TAIL | deferred | 取消/恢复边界：redirectPtr.valid 与 enq 同拍优先级 open |
| S-RETIRE-PREFIX-PARTIAL | R-RETIRE-PREFIX | active | 正常完成/更新与门控：部分前缀与 head 边界 |
| S-RETIRE-PREFIX-FULL8 | R-RETIRE-PREFIX | active | 边界/回绕：每拍 8 槽上限与 carry 链 |
| S-RETIRE-ADVANCE-FLOWS | R-RETIRE-ADVANCE | deferred | 多级延迟精确相位未确认 |
| S-RETIRE-ADVANCE-WRAP | R-RETIRE-ADVANCE | active | 边界/回绕：虚拟/物理指针回绕与 flow 推进 |
| S-PRECOMMIT-MATCH-EQUAL | R-PRECOMMIT-MATCH | active | 正常完成/更新：身份全等匹配推进 |
| S-PRECOMMIT-MATCH-MISMATCH | R-PRECOMMIT-MATCH | active | 保持/门控/不匹配：任一字段不等或未分配 |
| S-PRECOMMIT-STATE-HEAD-NO-RETIRE | R-PRECOMMIT-STATE | active | 正常完成/更新：恰在 head 只预提交不退休 |
| S-PRECOMMIT-STATE-MASK | R-PRECOMMIT-STATE | deferred | 保持/门控：valid 屏蔽/保持与 headRobIdx 窗口 open |
| S-RELEASE-DEQ-REACHES-END | R-RELEASE | deferred | 正常完成/更新：deqPtr 到达/越过 end 与 deqCount 缺失 |
| S-RELEASE-DEQCOUNT-EQUIV | R-RELEASE | deferred | 未证明/出域：deqPtr 与真实消费事件等价性 open |
| S-REDIRECT-CAPTURE-SUFFIX | R-REDIRECT-CAPTURE | deferred | 正常完成/取消：可取消后缀与 level 边界相位 open |
| S-REDIRECT-CAPTURE-CONSECUTIVE | R-REDIRECT-CAPTURE | deferred | 边界/取消：连续 redirect 与相邻拍 dispatch open |
| S-REDIRECT-RECOVER-SURVIVOR | R-REDIRECT-RECOVER | deferred | 取消/恢复：幸存非空恢复选择与 stall 相位 open |
| S-REDIRECT-RECOVER-EMPTY | R-REDIRECT-RECOVER | deferred | 取消/恢复：空恢复选已退休物理指针相位 open |
| S-REDIRECT-RECOVER-HEAD-RETIRED | R-REDIRECT-RECOVER | deferred | 取消/恢复：release 后 walk 与 head 退休相位 open |
| S-RESET-ASYNC-IDLE | R-RESET-ASYNC | active | 复位响应：空闲态异步断言公开输出 |
| S-RESET-ASYNC-ACTIVE | R-RESET-ASYNC | active | 复位响应/取消恢复：活动态与恢复中异步断言 |
| S-RESET-CONVERGE | R-RESET-CONVERGE | deferred | 保持/门控：sync-only 空闲边沿收敛窗口 open |
| S-CAPACITY-BOUNDS-VIRTUAL | R-CAPACITY-BOUNDS | active | 边界/回绕：128 虚拟槽与跨圈回绕 |
| S-CAPACITY-BOUNDS-PHYSICAL | R-CAPACITY-BOUNDS | active | 边界/回绕：64 物理 flow 与跨圈/半圈比较 |
| S-CAPACITY-DOMAIN-LEGAL | R-CAPACITY-DOMAIN | deferred | 保持/门控：合法 producer 域与容量阻塞不可观察 open |
| S-CAPACITY-DOMAIN-OUT-OF-DOMAIN | R-CAPACITY-DOMAIN | out-of-domain | 未证明/出域：满/恢复期 dispatch、伪造 ready 由上游承接 |
| S-EMPTY-LIFECYCLE | R-EMPTY | active | 正常完成/更新与保持：空→非空→部分退休→空 |
| S-EMPTY-WRAP | R-EMPTY | active | 边界/回绕：完整 8-bit 回绕后头尾相等 |
| S-EMPTY-REDIRECT-ROLLBACK | R-EMPTY | deferred | 取消/恢复：回退相位依赖 R-REDIRECT-CAPTURE open 合同 |

## 4. 结构化验证规格

以下为本 DUT 唯一的 kind: verification / dut: VirtualStoreQueue YAML 块，包含 behavior_matrix 与 scenarios；与正文第 2 节矩阵、第 3 节场景说明一致。所有 expected 与 oracle 均为 derive 模式下的 inferred/open 候选，不包含 confirmed；未执行的 active 场景在 behavior_matrix 中保持 planned。

```yaml
kind: verification
dut: VirtualStoreQueue
behavior_matrix:
  - scenario: S-ADMIT-ORDER-DENSE
    outcome: "正常完成/更新：密集 lane 压紧接受与公开指针/empty 后果"
    status: planned
  - scenario: S-ADMIT-ORDER-SPARSE
    outcome: "保持/门控/不匹配：valid 与 needAlloc 门控、空拍保持、未接受 lane 无副作用"
    status: planned
  - scenario: S-ADMIT-SNAPSHOT-IDENTITY
    outcome: "正常完成/更新：ROB 身份、numLsElem 与 end 快照经公开输出暴露"
    status: planned
  - scenario: S-ADMIT-SNAPSHOT-NUMLSELEM
    outcome: "边界/回绕：numLsElem 合法域与 16 边界未确认"
    status: gap
    reason: "numLsElem=16 及 0-flow uop 的合法域与独立期望未确认，缺独立合同；关闭条件：设计负责人提供合法域与边界语义后补测；承接方：设计负责人/上游 producer"
  - scenario: S-ADMIT-REDIRECT-GUARD
    outcome: "未证明/出域：同拍 raw redirect+dispatch 的 enqSet 抑制与指针推进一致性 open"
    status: gap
    reason: "同拍 raw redirect+dispatch 的合法域与期望行为 open；关闭条件：设计负责人确认后建立独立预期并做成对控制；承接方：ROB producer/设计负责人"
  - scenario: S-ENDPTR-SNAPSHOT-EXPOSE
    outcome: "正常完成/更新：end 快照经 preCommitPtr.bits 或 redirectPtr.bits 公开"
    status: planned
  - scenario: S-ENDPTR-SNAPSHOT-WRAP
    outcome: "边界/回绕：8-bit 物理 end 快照在 value 进位与 flag 翻转下保持完整"
    status: planned
  - scenario: S-ENDPTR-TAIL-UPDATE
    outcome: "正常完成/更新与保持：末接受 lane 更新 physicalQueueEnqPtr，空拍保持"
    status: planned
  - scenario: S-ENDPTR-TAIL-REDIRECT
    outcome: "正常完成/更新：redirectPtr.valid 时 physicalQueueEnqPtr 优先取 redirectPtr.bits"
    status: planned
  - scenario: S-ENDPTR-TAIL-PRIORITY
    outcome: "取消/恢复边界：redirectPtr.valid 与当拍 enq 优先级未确认"
    status: gap
    reason: "redirectPtr.valid 与 enq 同拍优先级未独立确认，缺规格依据；关闭条件：设计负责人确认优先级后补测；承接方：设计负责人/ROB producer"
  - scenario: S-RETIRE-PREFIX-PARTIAL
    outcome: "正常完成/更新与门控：部分已分配前缀、恰在 ROB head、未分配与 isFormer 边界"
    status: planned
  - scenario: S-RETIRE-PREFIX-FULL8
    outcome: "边界/回绕：每拍最多 8 槽退休上限与 carry 余量"
    status: planned
  - scenario: S-RETIRE-ADVANCE-FLOWS
    outcome: "正常完成/更新：retiredPtr 按 numLsElem 总和推进的多级延迟精确相位未确认"
    status: gap
    reason: "retiredPtr 多级寄存延迟的精确公开相位未独立确认；关闭条件：设计负责人确认相位合同后补逐拍比较；承接方：设计负责人"
  - scenario: S-RETIRE-ADVANCE-WRAP
    outcome: "边界/回绕：虚拟与物理指针回绕下 retiredPtr 与 empty 正确"
    status: planned
  - scenario: S-PRECOMMIT-MATCH-EQUAL
    outcome: "正常完成/更新：flag/value/isFormer 全等且 allocated 时 preCommit 推进"
    status: planned
  - scenario: S-PRECOMMIT-MATCH-MISMATCH
    outcome: "保持/门控/不匹配：flag/value/isFormer 任一不等或未分配不推进"
    status: planned
  - scenario: S-PRECOMMIT-STATE-HEAD-NO-RETIRE
    outcome: "正常完成/更新：恰在 ROB head 只预提交不自动退休"
    status: planned
  - scenario: S-PRECOMMIT-STATE-MASK
    outcome: "保持/门控：redirectReg.valid 屏蔽 valid 与 headRobIdx 无 valid 窗口"
    status: gap
    reason: "valid 屏蔽/保持与 headRobIdx 无 valid 窗口未独立确认；关闭条件：设计负责人确认相位合同后补定向成对控制；承接方：设计负责人"
  - scenario: S-RELEASE-DEQ-REACHES-END
    outcome: "正常完成/更新：deqPtr 到达/越过 entryEnd 的释放判定与 deqCount 缺失"
    status: gap
    reason: "SV 无 deqCount 端口，deqPtr 静态电平与真实消费事件等价性及合法前进规则 open；关闭条件：设计负责人/PSQ 负责人确认释放合同后补测；承接方：PhysicalStoreQueue/设计负责人"
  - scenario: S-RELEASE-DEQCOUNT-EQUIV
    outcome: "未证明/出域：deqCount 缺失下 deqPtr 与消费事件等价性"
    status: gap
    reason: "父实例 deqCount 连接在 SV 缺失，deqPtr 与消费事件等价性未证明；关闭条件：设计负责人确认合同并对齐接口版本；承接方：PhysicalStoreQueue/设计负责人"
  - scenario: S-REDIRECT-CAPTURE-SUFFIX
    outcome: "正常完成/取消：可取消后缀集合、level 边界与回退相位 open"
    status: gap
    reason: "redirect 锁存/回退相位与 level=0/1 同条目取消边界 open；关闭条件：设计负责人确认相位与边界后补测；承接方：ROB producer/设计负责人"
  - scenario: S-REDIRECT-CAPTURE-CONSECUTIVE
    outcome: "边界/取消：连续 redirect 与合法相邻拍 dispatch open"
    status: gap
    reason: "连续 redirect 语义与合法相邻拍边界未确认；关闭条件：设计负责人确认后补成对控制；承接方：ROB producer/设计负责人"
  - scenario: S-REDIRECT-RECOVER-SURVIVOR
    outcome: "取消/恢复：幸存非空恢复选择与 stall 相位 open"
    status: gap
    reason: "恢复选择优先级与 P2-P4/stall 相位 open；关闭条件：设计负责人确认后补测；承接方：设计负责人/ROB producer"
  - scenario: S-REDIRECT-RECOVER-EMPTY
    outcome: "取消/恢复：空恢复选择已退休物理指针与相位 open"
    status: gap
    reason: "空恢复选择（已退休物理指针）与 stall/empty 相位 open；关闭条件：设计负责人确认后补测；承接方：设计负责人"
  - scenario: S-REDIRECT-RECOVER-HEAD-RETIRED
    outcome: "取消/恢复：release 后 walk 与 head 已退休相位 open"
    status: gap
    reason: "release 后 walk 转移与 deqPtr 合法前进相位 open；关闭条件：设计负责人确认后补测；承接方：设计负责人/PhysicalStoreQueue"
  - scenario: S-RESET-ASYNC-IDLE
    outcome: "复位响应：空闲态异步复位断言瞬间组合输出"
    status: planned
  - scenario: S-RESET-ASYNC-ACTIVE
    outcome: "复位响应/取消恢复：活动态与恢复中异步复位断言及释放后新事务"
    status: planned
  - scenario: S-RESET-CONVERGE
    outcome: "保持/门控：sync-only 寄存器空闲边沿收敛窗口与 don't-care 窗口 open"
    status: gap
    reason: "同步寄存器收敛窗口、最小保持/释放与旧 sync 状态语义 open；关闭条件：设计负责人确认合同后补测；承接方：设计负责人"
  - scenario: S-CAPACITY-BOUNDS-VIRTUAL
    outcome: "边界/回绕：128 虚拟槽容量与 8-bit 虚拟指针跨圈回绕"
    status: planned
  - scenario: S-CAPACITY-BOUNDS-PHYSICAL
    outcome: "边界/回绕：64 物理 flow 窗口与 8-bit 物理指针跨圈/半圈比较"
    status: planned
  - scenario: S-CAPACITY-DOMAIN-LEGAL
    outcome: "保持/门控：合法 producer 域与容量/恢复阻塞不可直接观察"
    status: gap
    reason: "无公开 ready/canAccept，容量/恢复阻塞不可直接观察且合法 producer 合同 open；关闭条件：设计负责人确认合同与接口版本后补测；承接方：上游 producer/设计负责人"
  - scenario: S-CAPACITY-DOMAIN-OUT-OF-DOMAIN
    outcome: "未证明/出域：满/恢复期 dispatch、同拍 raw redirect+dispatch、伪造 ready"
    status: out-of-domain
    reason: "超出推断合法 producer 域，由上游 producer/LsqEnqCtrl 承接；本层不构造非法激励冒充功能验证"
  - scenario: S-EMPTY-LIFECYCLE
    outcome: "正常完成/更新与保持：空→非空→部分退休仍非空→空"
    status: planned
  - scenario: S-EMPTY-WRAP
    outcome: "边界/回绕：完整 8-bit 虚拟头尾回绕后相等"
    status: planned
  - scenario: S-EMPTY-REDIRECT-ROLLBACK
    outcome: "取消/恢复：redirect 回退后 empty 相位依赖 open 合同"
    status: gap
    reason: "回退相位依赖 R-REDIRECT-CAPTURE open 合同；关闭条件：设计负责人确认 redirect 相位后补测；承接方：设计负责人/ROB producer"
scenarios:
  - id: S-ADMIT-ORDER-DENSE
    requirement: R-ADMIT-ORDER
    stimulus: "复位释放后 DUT 处于 idle（io_sqRecoverStall=0、io_redirect_valid=0）；dispatch producer 在某个上升沿前于 io_enq_req_0..7_* 上同时置多个连续 lane 的 valid=1 且 bits_needAlloc=1（如 lane 0..3 或 0..7 全有效），每 lane 带可区分 ROB 身份与唯一递增 reqEndPtr.sqIdx；其余 lane valid=0；dispatch 为 valid-only 单周期事件，无 ready 握手，按推断合法域于上升沿被接受"
    expected: "按 lane 0..7 升序压紧接受全部 valid&&needAlloc lane，每个被接受 uop 占一个连续虚拟槽；接受沿后的时钟沿 io_toPhysicalQueue_physicalQueueEnqPtr_* 等于当拍最后被接受 lane 的 reqEndPtr.sqIdx（8-bit {first_flag,second_flag,value[5:0]}），io_empty 由 1 变 0；未接受 lane 不引起额外槽推进；io_toPhysicalQueue_redirectPtr_valid=0、io_sqRecoverStall=0"
    oracle: "独立 lane 压紧账本按输入 valid&&needAlloc 计算接受序列、占用槽数与物理尾期望；来源设计规格 R-ADMIT-ORDER/R-ADMIT-SNAPSHOT（inferred）；不读取内部 enqPtrVec/dataEntries"
    completion: "至少一个密集 dispatch 场景中，在接受沿后覆盖寄存更新的多个时钟沿比较 physicalQueueEnqPtr_* 与 io_empty 和独立账本一致，并核对随后空拍保持；每个被接受 uop 均登记账本且无额外推进；未执行时保持 planned"
    status: active
  - id: S-ADMIT-ORDER-SPARSE
    requirement: R-ADMIT-ORDER
    stimulus: "idle 合法前态；dispatch producer 在 io_enq_req_0..7_* 上构造稀疏与门控组合：仅非连续 lane 有效（如 lane 0、3、7），并含 valid=1 且 bits_needAlloc=0 的 lane、valid=0 但 payload 非零的 lane；所有有效接受项带唯一 reqEndPtr.sqIdx；穿插全 lane valid=0 的空拍"
    expected: "仅 valid=1 且 bits_needAlloc=1 的 lane 按 lane 升序占槽并推进；needAlloc=0 或 valid=0 的 lane 不占槽、不推进 enqPtrVec 与 physicalQueueEnqPtr；空拍时公开输出保持（physicalQueueEnqPtr 不变、io_empty 保持、redirectPtr.valid=0、sqRecoverStall=0）；无 ready 握手，仅通过公开指针/empty 后果间接核对"
    oracle: "独立门控/压紧账本按 valid&&needAlloc 过滤并记录每拍是否更新；来源设计规格 R-ADMIT-ORDER（inferred）；不读取内部状态"
    completion: "对稀疏、needAlloc=0、valid=0 非零 payload、空拍四类分别比较接受沿后 physicalQueueEnqPtr_* 与 io_empty 及保持拍；完成义务为全部未接受 lane 无占槽副作用且空拍无变化均有公开观察；未执行保持 planned"
    status: active
  - id: S-ADMIT-SNAPSHOT-IDENTITY
    requirement: R-ADMIT-SNAPSHOT
    stimulus: "idle 合法前态；dispatch producer 通过 io_enq_req_* 依次发送 uop，bits_uop_robIdx_{flag,value[7:0],isFormer} 取可区分组合（含同 ROB 双 slot former/latter 与不同 flag/value），bits_uop_numLsElem 取候选合法值 0/1/2，bits_reqEndPtr_sqIdx_* 每 uop 唯一递增；随后 ROB producer 驱动 io_fromRob_robHeadPtr_* 前移到对应身份触发 preCommitMoveValid，或发起合法 redirect 使快照经公开输出暴露"
    expected: "每个被接受 uop 的 ROB 身份、numLsElem 与 end 快照被保存；经公开有效路径暴露时，io_toPhysicalQueue_preCommitPtr_valid=1 且 bits_* 等于该 uop 的 reqEndPtr.sqIdx，io_toPhysicalQueue_headRobIdx_* 等于该 uop 的 flag/value[7:0]/isFormer；redirect 幸存时 io_toPhysicalQueue_redirectPtr_valid=1 且 bits_* 等于幸存 uop 的 end；retiredPtr 公开增量按该 uop 的 numLsElem 计入；内部 dataEntries/snapshotQueue 不作期望"
    oracle: "独立身份/快照账本按输入接受顺序保存 ROB 身份、numLsElem 与 end；来源设计规格 R-ADMIT-SNAPSHOT/R-ENDPTR-SNAPSHOT（inferred）；不读取内部寄存器"
    completion: "每个被接受 uop 至少经 preCommitPtr 或 redirectPtr 公开有效输出核对一次身份/end，并核对 retiredPtr 按 numLsElem 的公开增量；未被公开路径暴露的字段记录残余；未执行保持 planned"
    status: active
  - id: S-ADMIT-SNAPSHOT-NUMLSELEM
    requirement: R-ADMIT-SNAPSHOT
    stimulus: "idle 合法前态；dispatch producer 在 bits_uop_numLsElem[4:0] 发送边界值，重点 numLsElem=16 及 0/1/2 对照，每 uop 带唯一 reqEndPtr；后续经合法 preCommit/retire 公开路径暴露"
    expected: "numLsElem 合法域（内部资料称 0–16）与 16 值行为未由独立合同确认，RTL 不裁剪 5-bit 输入；确认前无法定义 numLsElem=16 的独立期望；0/1/2 的候选期望为按该值计入 retiredPtr 的 flow 总和"
    oracle: "当前无独立 confirmed 依据；候选来源设计规格 1.1/7.1 与 R-ADMIT-SNAPSHOT（inferred/open）；不读取内部"
    completion: "关闭条件为负责人确认 numLsElem 合法域与 0/1/2/16 行为后补齐公开路径比较；当前保留 gap/deferred，不计 PASS"
    status: deferred
    reason: "numLsElem=16 与 0-flow uop 的合法域和独立期望未确认，缺独立合同；关闭条件：设计负责人提供合法域与边界语义后补测；承接方：设计负责人/上游 producer"
  - id: S-ADMIT-REDIRECT-GUARD
    requirement: R-ADMIT-REDIRECT-GUARD
    stimulus: "仅在负责人确认同拍合法性后构造：idle 前态，dispatch producer 在 io_enq_req_* 送有效 dispatch，同时 ROB producer 置 io_redirect_valid=1 与完整 io_redirect_bits_*；并构造无 redirect 同类型 dispatch 成对控制"
    expected: "当前候选实现显示 raw io_redirect_valid=1 抑制 enqSet 写但 enqPtrVecNext 仍可能按 enqNumber 增加，二者一致性及同拍是否属于合法 producer 域均 open；独立确认前不定义 PASS 期望"
    oracle: "设计规格 R-ADMIT-REDIRECT-GUARD 标 open；需独立接口合同确认同拍合法性与期望；不读取内部 enqSet/enqPtrVec 作 oracle"
    completion: "关闭条件：负责人确认同拍合法性/期望后，以成对控制比较公开 physicalQueueEnqPtr/empty/redirectPtr 等后果并核对 enqSet 抑制与指针推进一致性；当前保留 deferred/gap，不把非法探针当功能反例"
    status: deferred
    reason: "同拍 raw redirect+dispatch 的合法域与期望行为 open，缺独立规格确认；关闭条件：设计负责人确认后建立独立预期并做成对控制；承接方：ROB producer/设计负责人"
  - id: S-ENDPTR-SNAPSHOT-EXPOSE
    requirement: R-ENDPTR-SNAPSHOT
    stimulus: "idle 合法前态；dispatch producer 发送多个 uop，每 uop 的 reqEndPtr.sqIdx 为唯一递增 8-bit 物理指针 {first_flag,second_flag,value[5:0]}，numLsElem 取 1/2；随后 ROB producer 前移 io_fromRob_robHeadPtr_* 使最老条目触发 preCommitMoveValid，另一组历史发起合法 redirect 使幸存 uop 暴露其 end"
    expected: "preCommit 路径：preCommitMoveValid 边沿后的时钟沿 io_toPhysicalQueue_preCommitPtr_valid=1 且 bits_* 等于被提交 uop 的 reqEndPtr.sqIdx；redirect 幸存路径：io_toPhysicalQueue_redirectPtr_valid=1 且 bits_* 等于幸存 uop 的 end；公开 bits 与独立 end 账本 8-bit 全等且与 uop 身份对应无错位"
    oracle: "独立 end 账本按输入接受顺序保存每 uop 的 reqEndPtr.sqIdx；来源设计规格 R-ENDPTR-SNAPSHOT（inferred）；不读取 snapshotQueue"
    completion: "每个被及 uop 的 end 至少经 preCommitPtr.bits 或 redirectPtr.bits 公开有效输出核对一次；仅在 valid=1 有效相位比较 payload；未暴露路径留 gap；未执行保持 planned"
    status: active
  - id: S-ENDPTR-SNAPSHOT-WRAP
    requirement: R-ENDPTR-SNAPSHOT
    stimulus: "idle 合法前态；dispatch producer 发送 uop，其 reqEndPtr.sqIdx 覆盖 8-bit 物理指针回绕边界：value[5:0] 由 0x3E/0x3F 进位改变 first_flag/second_flag，并含跨圈/半圈比较边界（如 0x7F→0x80、0xFF→0x00）；后续经 preCommit/redirect 公开输出读取"
    expected: "每 uop 的 8-bit end 快照按 {first_flag,second_flag,value[5:0]} 原样保存与读取，不因 value[5:0] 回绕丢失 flag 位；preCommitPtr.bits/redirectPtr.bits 等于对应 8-bit 期望，跨圈比较按完整 8-bit 指针而非仅 value[5:0]"
    oracle: "独立 8-bit 物理指针账本按完整 {first_flag,second_flag,value[5:0]} 记录与比较；来源设计规格 R-ENDPTR-SNAPSHOT/R-CAPACITY-BOUNDS（inferred）"
    completion: "覆盖 value 进位与 flag 翻转边界，每类边界至少一次公开有效输出比较且比较全部 8 bit；未执行保持 planned"
    status: active
  - id: S-ENDPTR-TAIL-UPDATE
    requirement: R-ENDPTR-TAIL
    stimulus: "idle 合法前态；dispatch producer 分多拍在 io_enq_req_0..7_* 发送稀疏/密集混合 lane（每拍 0 或至少 1 个 valid&&needAlloc lane），每被接受 lane 带合法 reqEndPtr.sqIdx；同时观察无 redirect 的空拍与门控拍"
    expected: "存在可接受 lane 且 io_redirect_valid=0 的接受沿后，io_toPhysicalQueue_physicalQueueEnqPtr_* 更新为当拍最后一个被接受 lane 的 reqEndPtr.sqIdx（8-bit 完整），忽略中间 lane 与未接受 lane；无可接受 lane 的空拍/门控拍保持上一拍值（电平保持）；更新按 posedge clock 寄存生效、沿间保持"
    oracle: "独立物理尾账本按每拍 lane 0..7 最后一个 valid&&needAlloc 的 reqEndPtr.sqIdx 预测更新否则保持；来源设计规格 R-ENDPTR-TAIL（inferred）；不读取内部指针"
    completion: "覆盖更新、保持、多 lane 取最后接受 lane 三路径，每路径逐拍比较 physicalQueueEnqPtr 全 8 bit；未执行保持 planned"
    status: active
  - id: S-ENDPTR-TAIL-REDIRECT
    requirement: R-ENDPTR-TAIL
    stimulus: "idle 合法前态；先合法 dispatch 建立若干已分配条目，再由 ROB producer 发起合法 redirect（io_redirect_valid=1 一拍与完整 bits，不同拍 dispatch）产生 redirectPtr.valid=1；另设无 redirectPtr.valid 的普通 dispatch 对照"
    expected: "redirectPtr.valid=1 的更新沿后 io_toPhysicalQueue_physicalQueueEnqPtr_* 优先取 io_toPhysicalQueue_redirectPtr_bits_*（恢复的幸存 end 或已退休物理指针），覆盖普通 dispatch 更新；对照拍按最后接受 lane reqEndPtr 更新；redirectPtr.valid=0 时优先路径不生效"
    oracle: "独立恢复/物理尾账本在公开 redirectPtr.valid=1 时以公开 redirectPtr.bits 为期望并核对 enqPtr 跟随；来源设计规格 R-ENDPTR-TAIL/R-REDIRECT-RECOVER（inferred/open 部分标注）；不读取内部寄存器"
    completion: "覆盖 redirectPtr.valid 优先更新与普通 dispatch 更新两路径，逐拍比较 physicalQueueEnqPtr 与 redirectPtr 相位；若恢复相位合同 open 无法定义时序则保留 gap；未执行保持 planned"
    status: active
  - id: S-ENDPTR-TAIL-PRIORITY
    requirement: R-ENDPTR-TAIL
    stimulus: "仅在优先级合同确认后构造：同一拍同时存在 io_redirect_valid/redirectPtr.valid 与可接受 dispatch lane（或 redirectPtr.valid 与 enq 同拍），并附无冲突控制组"
    expected: "redirectPtr.valid 与当拍 enq 的优先级仅由候选实现推断（候选 redirectPtr.valid 优先），未独立确认前无 PASS 期望"
    oracle: "设计规格 R-ENDPTR-TAIL 优先级标 inferred/open；需独立规格确认；不读取内部"
    completion: "关闭条件：负责人确认同拍优先级规则后补定向成对控制并比较公开 physicalQueueEnqPtr；当前保留 deferred/gap"
    status: deferred
    reason: "redirectPtr.valid 与 enq 同拍优先级未独立确认，缺规格依据；关闭条件：设计负责人确认优先级后补测；承接方：设计负责人/ROB producer"
  - id: S-RETIRE-PREFIX-PARTIAL
    requirement: R-RETIRE-PREFIX
    stimulus: "reset 释放后 idle 合法前态；dispatch producer 连续接受多个已分配 uop（不少于 4 个且身份可区分），ROB producer 通过 io_fromRob_robHeadPtr_* 逐步前移 ROB head，覆盖早于 head 的连续已分配前缀、恰在 ROB head、未分配空洞槽及 isFormer 不同 slot；配合法 fromPhysicalQueue deqPtr 序列（按确认后的合法物理前缀，不制造任意静态 deqPtr）"
    expected: "每个上升沿后仅按程序顺序早于 ROB head 且连续已分配的虚拟前缀（isBeforeSlot 含 isFormer）被退休；不越过未退休 head；每拍最多退休 8 个虚拟槽；恰在 ROB head 的条目不被自动退休；io_toPhysicalQueue_retiredPtr_* 与 io_empty 的公开变化与独立前缀账本一致（部分批次后仍非空）"
    oracle: "独立 ROB 顺序/allocated 前缀账本按输入接受顺序与 io_fromRob_robHeadPtr_* 序列计算可退休前缀（含 isFormer 比较）；来源设计规格 R-RETIRE-PREFIX（inferred）；不读取内部 retireVec/deqPtrVec"
    completion: "部分前缀、恰在 head、未分配空洞、isFormer 不同 slot 四类边界各至少一次公开 retiredPtr/io_empty 观察比较；确认合法 deqPtr 序列后才判定 release 相关旁路；未执行保持 planned"
    status: active
  - id: S-RETIRE-PREFIX-FULL8
    requirement: R-RETIRE-PREFIX
    stimulus: "reset 后 idle；dispatch producer 接受至少 9 个已分配 uop，ROB producer 将 io_fromRob_robHeadPtr_* 一次前移越过超过 8 个已分配条目，构造满 8 槽前缀批与下一拍 carry 余量；每 uop 带唯一身份与合法 end"
    expected: "单拍退休掩码最多覆盖 8 个 deqPtrVec 槽，超出部分经 carry 在后续拍继续退休；deqPtrVec 每拍推进量等于被退休 uop 数且不超过 8，不丢失或重复退休；io_toPhysicalQueue_retiredPtr_* 随批次按 flow 总和推进，io_empty 仅在全部虚拟条目退休后为 1"
    oracle: "独立前缀/carry 账本按输入与 ROB head 历史逐拍预测最多 8 槽/拍及 carry；来源设计规格 R-RETIRE-PREFIX（inferred）；不读取内部"
    completion: "构造超过 8 项前缀并观察跨多拍 retiredPtr 与 io_empty 进展，核对每拍上限与 carry 不丢失；未执行保持 planned"
    status: active
  - id: S-RETIRE-ADVANCE-FLOWS
    requirement: R-RETIRE-ADVANCE
    stimulus: "idle 合法前态；dispatch producer 接受多个 uop，其 bits_uop_numLsElem 混合为 0/1/2/多 flow，使 uop 计数与 numLsElem 总和可区分（如 2 个 uop 各 2 flow 对比 1 个 uop 4 flow）；ROB producer 前移 head 触发连续退休，保持合法 deqPtr；采集多拍窗口覆盖多级寄存延迟"
    expected: "io_toPhysicalQueue_retiredPtr_* 推进量等于被退休 uop 的 numLsElem 总和而非 uop 个数；候选存在多级寄存延迟，但精确公开相位未独立确认，确认前只核对候选增量语义、不判 PASS"
    oracle: "独立 flow 总账按 numLsElem 计算退休 flow 总和；精确相位待独立确认（R-RETIRE-ADVANCE inferred，多级延迟 open）；不读取内部 retireReqNumReg/retiredPtr"
    completion: "关闭条件：负责人确认 retiredPtr 多级延迟与公开相位后逐拍比较增量与相位；当前保留 deferred/gap，不把候选相位当已确认"
    status: deferred
    reason: "retiredPtr 多级寄存延迟的精确公开相位未独立确认；关闭条件：设计负责人确认相位合同后补逐拍比较；承接方：设计负责人"
  - id: S-RETIRE-ADVANCE-WRAP
    requirement: R-RETIRE-ADVANCE
    stimulus: "idle 合法前态；dispatch producer 接受跨 8-bit 虚拟指针回绕与物理指针回绕的 uop 序列（虚拟 {flag,value[6:0]} 由 0x7F→0x80，物理 {first_flag,second_flag,value[5:0]} 跨 value 进位），ROB producer 前移 head 连续退休，合法 deqPtr 同步前进"
    expected: "退休推进后 io_toPhysicalQueue_retiredPtr_* 按完整 8-bit 物理指针回绕（进位与 flag 变化正确），虚拟 deqPtrVec 跨 8-bit 回绕后 io_empty 仍按完整头尾指针比较正确；不因 value 溢出回绕到错误值；公开 retiredPtr 与 io_empty 与独立账本一致"
    oracle: "独立 8-bit 指针回绕/flow 总账；来源设计规格 R-RETIRE-ADVANCE/R-CAPACITY-BOUNDS（inferred）；不读取内部"
    completion: "覆盖虚拟与物理回绕边界，每类至少一次逐拍 retiredPtr 全 8 bit 与 io_empty 比较；未执行保持 planned"
    status: active
  - id: S-PRECOMMIT-MATCH-EQUAL
    requirement: R-PRECOMMIT-MATCH
    stimulus: "idle 合法前态；dispatch producer 接受若干已分配 uop，其中至少一个 uop 的 ROB 身份（flag,value[7:0],isFormer）与 ROB producer 通过 io_fromRob_robHeadPtr_* 提供的当前 head 全等；ROB head 合法保持匹配值，覆盖同拍与后续拍"
    expected: "当 preCommitPtr 指向的已分配条目 robIdx 的 flag/value/isFormer 与 robHeadPtr 全等且 allocated=1 时 preCommitMoveValid 生效：随后上升沿后 io_toPhysicalQueue_preCommitPtr_valid=1、bits_* 推进/更新为该条目 end 快照（8-bit），io_toPhysicalQueue_headRobIdx_* 更新为该 uop 身份；未匹配条目不触发推进"
    oracle: "独立 ROB 身份匹配账本按输入身份与 io_fromRob_robHeadPtr_* 全字段比较；来源设计规格 R-PRECOMMIT-MATCH（inferred）；不读取内部 dataEntries"
    completion: "覆盖全等匹配触发推进路径，比较有效相位 preCommitPtr_valid/bits 与 headRobIdx_*；未执行保持 planned"
    status: active
  - id: S-PRECOMMIT-MATCH-MISMATCH
    requirement: R-PRECOMMIT-MATCH
    stimulus: "idle 合法前态；dispatch producer 接受多个已分配 uop，分别构造 ROB 身份与 io_fromRob_robHeadPtr_* 仅在 flag、或 value[7:0]、或 isFormer 之一不同；并含未分配槽（无有效条目）情形；保持合法 idle 输入"
    expected: "flag/value/isFormer 任一不等或条目未分配（allocated=0）时 preCommitMoveValid 为假，不推进 preCommitPtr、不更新 headRobIdx 捕获、不产生该条目的 preCommitPtr.bits 变化；全等对照条目仍可正常推进"
    oracle: "独立身份全等/allocated 账本；来源设计规格 R-PRECOMMIT-MATCH（inferred）；不读取内部"
    completion: "对 flag 不等、value 不等、isFormer 不等、未分配四类各至少一次观察 preCommitPtr 保持/不推进并与全等对照比较；未执行保持 planned"
    status: active
  - id: S-PRECOMMIT-STATE-HEAD-NO-RETIRE
    requirement: R-PRECOMMIT-STATE
    stimulus: "idle 合法前态；dispatch producer 接受恰好对应 ROB head 的已分配 uop，ROB producer 置 io_fromRob_robHeadPtr_* 等于该 uop 身份使其预提交；在无 redirect 合法序列中观察后续拍；另含 preCommitPtr 追赶 deqPtr 的对照"
    expected: "该条目被预提交（preCommitMoveValid 更新 preCommitPtr/捕获 payload 与 headRobIdx，preCommitPtr.valid 按 preCommitValid_REG&~redirectReg_valid 相位出现），但恰在 ROB head 不自动退休（不产生 retiredPtr 增量、不推进虚拟 deqPtrVec），需 ROB head 继续前移才退休；valid=0 时不比较 payload/headRobIdx"
    oracle: "独立 preCommit 状态/end 账本预测 bits 规则（move 加 1/追赶）与 valid 相位并独立验证不自动退休；来源设计规格 R-PRECOMMIT-STATE（inferred）；不读取内部 preCommitPtr 寄存器"
    completion: "覆盖恰在 head 只预提交不退休、追赶 deqPtr、valid 相位观察；仅在有效相位比较 payload/headRobIdx；未执行保持 planned"
    status: active
  - id: S-PRECOMMIT-STATE-MASK
    requirement: R-PRECOMMIT-STATE
    stimulus: "在合同确认后构造：合法 redirect（redirectReg.valid=1）与 preCommitPtr 状态相交的拍，以及 headRobIdx 无 valid 的首次许可前/复位后窗口；覆盖 valid 屏蔽、保持与追赶 deqPtrHead 边界"
    expected: "preCommitPtr.valid 在 redirectReg.valid 当拍被屏蔽为 0（候选 preCommitValid_REG&~redirectReg_valid）；preCommitPtr 在 redirect 时取 deqPtrVecNext.head，在 preCommitMoveValid 且不等于 enqPtrVec.head 时加 1，在 preCommitPtr<=deqPtrHead 时跟随 deqPtrVecNext.head；valid=0 时 payload 与首次许可前 headRobIdx 属 don't-care 不比较；相位与边界未独立确认"
    oracle: "设计规格 R-PRECOMMIT-STATE 标 inferred，valid 屏蔽/保持与 headRobIdx 窗口 open；需独立合同确认；不读取内部"
    completion: "关闭条件：负责人确认 valid 屏蔽/保持与 headRobIdx don't-care 窗口后补定向成对控制比较；当前保留 deferred/gap"
    status: deferred
    reason: "valid 屏蔽/保持与 headRobIdx 无 valid 窗口未独立确认；关闭条件：设计负责人确认相位合同后补测；承接方：设计负责人"
  - id: S-RELEASE-DEQ-REACHES-END
    requirement: R-RELEASE
    stimulus: "在合法物理前缀确认后构造：存在已分配/已预提交/已退休条目，PSQ consumer 通过 io_fromPhysicalQueue_deqPtr_{first_flag,second_flag,value[5:0]} 在合法消费序列中前进到等于或越过某条目 end 快照；覆盖 deqPtr 低于 end 不释放与到达/越过 end 边界；不制造任意静态 deqPtr 值"
    expected: "候选：完整 8-bit deqPtr>=entryEnd 且 allocated 时 preCommitRelease 命中并参与退休/释放与槽复用，公开表现为后续槽复用、retiredPtr/io_empty/redirect 后果；SV 无 deqCount 端口，deqPtr 静态电平是否等价真实消费事件 open，当前不能定义独立 PASS 期望"
    oracle: "设计规格 R-RELEASE 标 open；需负责人确认 deqPtr 合法前进规则、与 deqCount 关系及 preCommitRelease 旁路条件；不读取内部 ctrlEntries/preCommitRelease 作 oracle"
    completion: "关闭条件：负责人确认 PSQ 消费/释放合同及 deqPtr 前进合法性后，建立独立物理前缀账本并比较公开后果（低于/到达/越过 end 三边界）；当前保留 deferred/gap"
    status: deferred
    reason: "SV 无 deqCount 端口，deqPtr 静态电平与真实消费事件等价性及合法前进规则 open；关闭条件：设计负责人/PSQ 负责人确认释放合同后补测；承接方：PhysicalStoreQueue/设计负责人"
  - id: S-RELEASE-DEQCOUNT-EQUIV
    requirement: R-RELEASE
    stimulus: "仅在独立合同确认后：构造真实 PSQ 消费序列的等价 deqPtr 前进，与父实例 deqCount 语义对照（当前 SV 无 deqCount 端口）；覆盖 8-slot 释放窗口与多 flow 条目边界"
    expected: "当前无法在 SV 端口观察 deqCount；deqPtr 静态电平比较与真实消费事件的等价性未证明，无独立 PASS 期望"
    oracle: "设计规格 1.2/7.1 O-DEQCOUNT 与 R-RELEASE（open）；需独立合同确认"
    completion: "关闭条件：设计负责人确认 deqCount 缺失影响与 deqPtr 等价合同（或补齐接口版本）后补事件级比较并核对父实例连接；当前保留 deferred/gap"
    status: deferred
    reason: "父实例 deqCount 连接在 SV 缺失，deqPtr 与消费事件等价性未证明；关闭条件：设计负责人确认合同并对齐版本；承接方：PhysicalStoreQueue/设计负责人"
  - id: S-REDIRECT-CAPTURE-SUFFIX
    requirement: R-REDIRECT-CAPTURE
    stimulus: "idle 合法前态；dispatch producer 在接受拍建立已分配条目（含已退休未释放项与年轻未退休后缀），随后不同拍由 ROB producer 置 io_redirect_valid=1 一拍并给出 io_redirect_bits_{level,robIdx_flag,robIdx_value[7:0],robIdx_isFormer} 指向取消边界（覆盖零/部分/全部可取消后缀及 level=0/1 对照）；不构造同拍 raw redirect+dispatch"
    expected: "候选：redirect 在 io_redirect_valid 沿锁存至 redirectReg，redirectReg.valid 在 idle 取下一拍有效；needCancel 按锁存 redirect 与 allocated 生成年轻后缀集合，needCancelRegValid 拍按 cancelCount 回退 enqPtrVec 并捕获 redirectLastValidPtr；公开可观察 io_sqRecoverStall 上升、io_empty 随回退变化、physicalQueueEnqPtr/redirectPtr 后续变化；P0/P1 精确相位与 level 同条目边界 open，未确认前不判 PASS"
    oracle: "独立取消集合/回退指针账本按输入 redirect 与接受历史计算应取消的 allocated 年轻后缀；相位合同待独立确认（R-REDIRECT-CAPTURE open）；不读取内部 redirectReg/needCancelReg"
    completion: "关闭条件：负责人确认 redirect 各相位、level=0/1 同条目边界与合法相邻拍 dispatch 后逐拍比较公开输出；当前保留 deferred/gap"
    status: deferred
    reason: "redirect 锁存/回退相位与 level 同条目取消边界 open，缺独立规格；关闭条件：设计负责人确认相位与边界后补测；承接方：ROB producer/设计负责人"
  - id: S-REDIRECT-CAPTURE-CONSECUTIVE
    requirement: R-REDIRECT-CAPTURE
    stimulus: "在合同确认后构造连续 redirect（相邻/间隔拍多个 io_redirect_valid=1，含恢复未完成时再次 redirect）与合法相邻 dispatch 边界；附单次 redirect 对照"
    expected: "连续 redirect 的锁存、取消集合与回退 enqPtrVec 行为未独立确认（R-REDIRECT-CAPTURE open），无 PASS 期望"
    oracle: "需独立合同确认连续 redirect 语义；不读取内部"
    completion: "关闭条件：负责人确认连续 redirect 合同后补成对控制；当前保留 deferred/gap"
    status: deferred
    reason: "连续 redirect 语义与合法相邻拍边界未确认；关闭条件：设计负责人确认后补测；承接方：ROB producer/设计负责人"
  - id: S-REDIRECT-RECOVER-SURVIVOR
    requirement: R-REDIRECT-RECOVER
    stimulus: "在合法 redirect 后构造存在幸存非空条目（取消后缀后仍有已分配未取消项）的恢复历史；ROB producer 提供合法 redirect 与 robHeadPtr，PSQ deqPtr 合法；覆盖 P2 redirectLastValidPtrValid→P3 redirectPtr.valid→P4 physicalQueueEnqPtr 更新全窗口"
    expected: "候选：redirectLastValidPtrValid 时若幸存非空选 getEntryEndSqIdx(redirectLastValidPtr) 作为 redirectPtr.bits 并寄存 valid；redirectPtr.valid=1 拍后 io_toPhysicalQueue_physicalQueueEnqPtr_* 优先更新为该 bits；io_sqRecoverStall 在恢复流水期间为 1 并在恢复结束回 0；精确相位与 stall 起止 open，未确认前不判 PASS"
    oracle: "独立幸存 end 账本与恢复状态相位预测；来源设计规格 R-REDIRECT-RECOVER（open）；不读取内部 redirectLastValidPtr/redirectPtr"
    completion: "关闭条件：负责人确认恢复选择优先级与 stall 相位后逐拍比较 redirectPtr_valid/bits、physicalQueueEnqPtr、sqRecoverStall、io_empty；当前保留 deferred/gap"
    status: deferred
    reason: "恢复选择优先级与 P2-P4/stall 相位 open，缺独立规格；关闭条件：设计负责人确认后补测；承接方：设计负责人/ROB producer"
  - id: S-REDIRECT-RECOVER-EMPTY
    requirement: R-REDIRECT-RECOVER
    stimulus: "合法 redirect 后无可取消/无幸存条目（空恢复）历史，覆盖取消后虚拟队列为空；ROB producer 提供合法 redirect 序列"
    expected: "候选：无幸存条目时 redirectPtr.bits 选择已退休物理指针 toPhysicalQueueRetirePtrNext 而非 end 快照，恢复后 physicalQueueEnqPtr 跟随；空恢复后的 io_empty 与 stall 相位当前 open"
    oracle: "独立空恢复/已退休物理指针账本；来源设计规格 R-REDIRECT-RECOVER（open）；不读取内部"
    completion: "关闭条件：负责人确认空恢复选择与相位后补公开输出比较；当前保留 deferred/gap"
    status: deferred
    reason: "空恢复选择（已退休物理指针）与 stall/empty 相位 open；关闭条件：设计负责人确认后补测；承接方：设计负责人"
  - id: S-REDIRECT-RECOVER-HEAD-RETIRED
    requirement: R-REDIRECT-RECOVER
    stimulus: "构造 idle 下存在 headIsRetired（ROB head 已退休但对应物理条目未释放）后发起合法 redirect 的历史，覆盖先经 release 状态等 head 退休再 walk 的路径；配合法 deqPtr 前进"
    expected: "候选：idle 存在 headIsRetired 时先经 release 状态等 head 退休再 walk，恢复结束后 redirectPtr.valid 输出正确幸存/已退休物理指针并更新 physicalQueueEnqPtr；release 到 walk 精确相位与 deqPtr 合同 open，未确认前不判 PASS"
    oracle: "独立 release 到 walk 状态相位与物理前缀账本；来源设计规格 R-REDIRECT-RECOVER（open）；不读取内部 state/headIsRetired"
    completion: "关闭条件：负责人确认 release 到 walk 转移、deqPtr 合法前进与相位后补测；当前保留 deferred/gap"
    status: deferred
    reason: "release 到 walk 转移与 deqPtr 合法前进相位 open；关闭条件：设计负责人确认后补测；承接方：设计负责人/PhysicalStoreQueue"
  - id: S-RESET-ASYNC-IDLE
    requirement: R-RESET-ASYNC
    stimulus: "复位后空闲态（state=idle、无在途已分配项、无 redirect/恢复）下，在非时钟沿时刻由外部置 reset=1（高有效异步）并保持覆盖至少一个时钟沿；记录断言时刻与前后公开输出"
    expected: "reset 断言立即异步清零异步块控制/指针，组合输出反映：io_empty=1、io_sqRecoverStall=0、io_toPhysicalQueue_redirectPtr_valid=0、io_toPhysicalQueue_physicalQueueEnqPtr_*=0；无 valid 的 payload/headRobIdx 与 retiredPtr/preCommitPtr.valid 在断言瞬间可能受同步寄存器旧值影响不比较；保持时长/完整清零集合候选待确认"
    oracle: "独立异步复位合同/候选清零集合（设计规格 R-RESET-ASYNC inferred）；不读取内部复位寄存器；比较公开输出"
    completion: "在断言沿前后观察上述公开输出并在至少一个时钟沿后确认收敛项；不比较未初始化/旧同步值；未执行保持 planned"
    status: active
  - id: S-RESET-ASYNC-ACTIVE
    requirement: R-RESET-ASYNC
    stimulus: "在活动态（已接受多个已分配 uop、存在在途条目/预提交状态）与恢复中（合法 redirect 后 state!=idle / sqRecoverStall=1 期间）分别于非时钟沿置 reset=1 并保持覆盖至少一个时钟沿；记录断言前后输入与输出"
    expected: "断言立即异步清零异步块控制/指针并抑制恢复状态（state 回 idle、needCancelRegValid 回 0、redirectPtr.valid 回 0、physicalQueueEnqPtr 回 0、io_sqRecoverStall 回 0、io_empty 回 1），即使活动/恢复中旧同步状态可能使 retiredPtr/preCommitPtr.valid 在断言瞬间保留旧增量也不比较；复位后提供合法空闲输入并经历时钟沿后新事务可正常发起"
    oracle: "独立异步复位合同（R-RESET-ASYNC inferred）；比较公开输出与后续新事务生命周期；不读取内部"
    completion: "活动态与恢复中两前态各观察断言瞬间组合输出与释放后新事务；未确认保持时长/完整清零集合列 open；未执行保持 planned"
    status: active
  - id: S-RESET-CONVERGE
    requirement: R-RESET-CONVERGE
    stimulus: "reset 释放后提供合法空闲输入（全 lane valid=0、io_redirect_valid=0、robHeadPtr/deqPtr 合法）并经历至少 1 拍及 3 拍边界时钟沿；随后发起新 UID 合法事务"
    expected: "候选：不在异步复位支路的同步寄存器（retireValidReg/retireReqNumReg/preCommitValid_REG/headRobIdx_r_*/redirectReg_*/toPhysicalQueueRedirectPtr/dataEntries/snapshotQueue）在 posedge clock 空闲边沿收敛，使 retiredPtr=0、preCommitPtr.valid=0；旧 payload/headRobIdx 保持 don't-care 不比较；dataEntries/snapshotQueue 旧值不得作答案；收敛窗口 1/3 拍边界与最小保持/释放合同 open，未确认前不判 PASS"
    oracle: "独立收敛窗口合同待确认（R-RESET-CONVERGE open）；不读取内部同步寄存器"
    completion: "关闭条件：负责人确认同步寄存器收敛窗口与复位后首个合法事务合同后逐拍比较 retiredPtr/preCommitPtr.valid 收敛及新事务不受旧 sync 状态污染；当前保留 deferred/gap"
    status: deferred
    reason: "同步寄存器收敛窗口、最小保持/释放与旧 sync 状态语义 open；关闭条件：设计负责人确认合同后补测；承接方：设计负责人"
  - id: S-CAPACITY-BOUNDS-VIRTUAL
    requirement: R-CAPACITY-BOUNDS
    stimulus: "在推断合法 producer 约束内（不超满队列）构造逼近虚拟 128 槽容量的合法序列：连续接受接近 128 个 uop 并退休释放，使虚拟 8-bit 指针 {flag,value[6:0]} 跨越 0x7F→0x80 回绕；包含跨圈头尾比较边界"
    expected: "虚拟指针按 8-bit {flag,value[6:0]} 表示 128 槽 2 圈并正确回绕；接受/退休/恢复与 io_empty 公开结果与独立虚拟槽/flow 账本一致；无公开 occupancy 端口，容量满阻塞不可直接观察，仅通过公开生命周期推断；不因 value[6:0] 回绕误判空/满"
    oracle: "独立 128 槽虚拟账本与完整 8-bit 指针回绕模型；来源设计规格 R-CAPACITY-BOUNDS（inferred）；不读取内部 enqPtrVec/deqPtrVec"
    completion: "覆盖跨 0x7F→0x80 边界与头尾比较，逐拍比较 io_empty/retiredPtr/redirect 公开后果；满阻塞不可观察处记录盲区；未执行保持 planned"
    status: active
  - id: S-CAPACITY-BOUNDS-PHYSICAL
    requirement: R-CAPACITY-BOUNDS
    stimulus: "合法 producer 约束下构造物理 64 flow 窗口边界：接受/退休/释放使物理指针 {first_flag,second_flag,value[5:0]} 跨 value 进位与 flag 翻转回绕（如 0x3F→0x40、0x7F→0x80、0xFF→0x00），含半圈/跨圈比较边界，配合法 deqPtr 前缀"
    expected: "物理尾/预提交/退休/重定向指针按完整 8-bit {first_flag,second_flag,value[5:0]} 保存与比较，跨圈/半圈比较不丢失 flag 位；公开 physicalQueueEnqPtr/preCommitPtr/retiredPtr/redirectPtr 与独立物理 flow 账本一致；deqPtr 合法前进不制造半圈歧义"
    oracle: "独立 64 项物理 flow 账本与 8-bit 指针回绕模型；来源设计规格 R-CAPACITY-BOUNDS（inferred）；不读取内部"
    completion: "覆盖 value 进位与 flag 翻转及半圈比较边界，每类至少一次公开输出全 8 bit 比较；未执行保持 planned"
    status: active
  - id: S-CAPACITY-DOMAIN-LEGAL
    requirement: R-CAPACITY-DOMAIN
    stimulus: "在推断合法 producer 约束内运行：避免满队列 dispatch、避免 state!=idle/恢复期（io_sqRecoverStall=1 或 needCancelRegValid）dispatch、避免同拍 raw redirect+dispatch；不伪造 canAccept/ready/enq.resp 端口；记录接近满/恢复阻塞时的真实接受与公开生命周期输出"
    expected: "候选：内部 allowEnqueue=(enqPtr>=deqPtr && state==idle) 非公开，合法 producer 约束下接受与公开生命周期结果应与独立账本一致；容量阻塞与恢复阻塞不可由端口直接观察且合法 producer 合同 open，未确认前不能把该域判定为完整验证"
    oracle: "独立合法域/容量账本；来源设计规格 R-CAPACITY-DOMAIN（open）；需负责人确认合法 producer 合同；不读取内部 allowEnqueue"
    completion: "关闭条件：负责人提供容量与恢复阻塞公开可见性说明与合法 producer 合同并确认 Scala/SV 接口版本差异后落地合法域检查与公开比较；当前保留 deferred/gap"
    status: deferred
    reason: "无公开 ready/canAccept，容量/恢复阻塞不可直接观察且合法 producer 合同 open；关闭条件：设计负责人确认合同与接口版本后补测；承接方：上游 producer/设计负责人"
  - id: S-CAPACITY-DOMAIN-OUT-OF-DOMAIN
    requirement: R-CAPACITY-DOMAIN
    stimulus: "满队列 dispatch、state!=idle/恢复期 dispatch、同拍 raw redirect+dispatch、依赖伪造 ready/响应等超出推断合法 producer 域的输入"
    expected: "不属于本层合法功能反例，不作为 PASS/FAIL 功能证据；出域压力由上游 producer/LsqEnqCtrl 承接"
    oracle: "设计规格 3/5/7.1 边界与 R-CAPACITY-DOMAIN（open）；无本层独立期望"
    completion: "仅登记出域承接方与条件；不构造非法激励冒充功能验证；未证明范围保持 out-of-domain"
    status: out-of-domain
    reason: "超出推断合法 producer 域（满队列/恢复期 dispatch、同拍 raw redirect+dispatch、伪造 ready），由上游 producer/LsqEnqCtrl 承接；本层不判定 PASS/FAIL"
  - id: S-EMPTY-LIFECYCLE
    requirement: R-EMPTY
    stimulus: "reset 释放后空闲（io_empty=1）出发；dispatch producer 接受一个或多个 uop 使队列非空，ROB producer 部分前移 head 触发部分退休（仍非空），再前移至全部已分配条目退休，配合法 deqPtr/释放使虚拟头尾相等"
    expected: "io_empty 为组合输出：reset 后立即为 1；每次接受/退休/释放/回退使已寄存虚拟头尾指针变化后，io_empty 在 posedge clock 更新后的下一拍反映完整 8-bit 头尾相等比较；部分退休仍非空（io_empty=0），全部退休后 io_empty=1；与独立未退休虚拟条目账本逐拍一致"
    oracle: "独立未结清虚拟条目账本（完整 8-bit {deqPtrVec_0_flag,deqPtrVec_0_value[6:0]}=={enqPtrVec_0_flag,enqPtrVec_0_value[6:0]} 候选）逐拍预测；来源设计规格 R-EMPTY（inferred）；不读取内部 enqPtrVec/deqPtrVec"
    completion: "覆盖空到非空到部分退休仍非空到空全生命周期，逐拍比较 io_empty 并与 preCommitPtr/retiredPtr 联合核对；未执行保持 planned"
    status: active
  - id: S-EMPTY-WRAP
    requirement: R-EMPTY
    stimulus: "reset 释放后；dispatch/retire 序列使虚拟 8-bit 头尾指针各完成一次完整 128 槽回绕（跨 0x7F→0x80）后再次相等；含回绕过程中非空拍与回绕后等空拍"
    expected: "完整 8-bit 虚拟头尾指针回绕后相等时 io_empty=1，回绕过程中头尾不等时 io_empty=0；不因 value[6:0] 相同而 flag 不同误判等空；与独立账本逐拍一致"
    oracle: "独立 8-bit 虚拟指针回绕账本；来源设计规格 R-EMPTY/R-CAPACITY-BOUNDS（inferred）；不读取内部"
    completion: "覆盖回绕中非空与回绕后等空，逐拍比较 io_empty；未执行保持 planned"
    status: active
  - id: S-EMPTY-REDIRECT-ROLLBACK
    requirement: R-EMPTY
    stimulus: "合法 redirect 使 enqPtrVec 回退后，虚拟头尾指针重新相等/不等的历史，覆盖取消全部年轻后缀回退到空与非空幸存回退"
    expected: "候选：redirect 回退 enqPtrVec 后 io_empty 按回退后的完整 8-bit 头尾相等组合反映；回退精确相位依赖 R-REDIRECT-CAPTURE open 合同，未确认前不定义 PASS 期望"
    oracle: "设计规格 R-EMPTY/R-REDIRECT-CAPTURE（inferred/open）；需独立合同确认回退相位；不读取内部"
    completion: "关闭条件：负责人确认 redirect 回退相位后逐拍比较回退至空/非空场景的 io_empty；当前保留 deferred/gap"
    status: deferred
    reason: "回退相位依赖 R-REDIRECT-CAPTURE open 合同；关闭条件：设计负责人确认 redirect 相位后补测；承接方：设计负责人/ROB producer"
```

