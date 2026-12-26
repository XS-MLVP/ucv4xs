
# UncacheEntry 验证规格

## 范围与依据状态

本规格覆盖设计规格中的 11 个功能组/功能点/检查点：FC-ALLOC/CK-ALLOC、FC-ISSUE/CK-ISSUE、FC-REQ/CK-REQ、FC-ID/CK-ID、FC-RESP/CK-RESP、FC-WAKE/CK-WAKE、FC-OUT/CK-OUT、FC-EXC/CK-EXC、FC-FLUSH/CK-FLUSH、FC-RESET/CK-RESET、FC-REUSE/CK-REUSE。每个场景用唯一 ID 关联一个 FC，每个 `behavior_matrix` 行用唯一 ID 关联同一 FC 下的场景与 CK；实际 PASS/FAIL 只写入同轮 `docs/reviews/` 与交付报告，本文件不预填未执行结果。

本次资料模式为 `derive`：`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`，没有独立设计负责人规格。因此所有要求依据均为 `inferred`，独立 oracle 来源与适用范围如下：

| oracle 项 | 来源/版本 | 适用域 | 状态 |
|---|---|---|---|
| 请求保存、allocated、字段寄存、writeback/flush 清除 | `ut_project/docs/spec/design/UncacheEntry.md#FC-ALLOC`（源自 RTL 展开，inferred） | 本 top 导出端口 | 已建 inferred 判据，待独立规格确认 |
| NC 立即发起与 pendingPtr 一级寄存时序 | design spec `#FC-ISSUE`、`#OBS-ROB-AGE`（inferred） | 相等指针与寄存延迟样本 | 已建 inferred 判据；年龄边界保留 gap |
| uncache.req 背压保持、payload、mask 半选择、握手转移 | design spec `#FC-REQ`、`#OBS-MASK-HALF`（inferred） | 合法保存请求、ready 背压 | 已建 inferred 判据 |
| mid/sid 绑定、保持、释放与优先级 | design spec `#FC-ID`（inferred） | mid==0 生产可达；非零 mid 为端口防御 | 已建 inferred 判据 |
| 响应 data/nderr/error 单次接受与取消分支 | design spec `#FC-RESP`（inferred） | 合法响应四错误组合；重复响应为端口防御；同拍取消与先登记 needFlushReg 后响应 | 已建 inferred 判据；跨环/半环年龄边界保留 gap |
| wakeup 类型互斥、lqIdx、单周期脉冲 | design spec `#FC-WAKE`、`#OBS-WAKE-READY`（inferred） | ID0 无 ready 背压；同指针 level=1 命中同拍可见性 | 已建 inferred 判据；跨环/半环年龄边界保留 gap |
| Out 背压保持、payload、mmioSelect、writeback 释放 | design spec `#FC-OUT`、`#OBS-MMIO-DATA/MMIO-PADDR`（inferred） | NC/MMIO 消费路径；同拍取消 ready=0/1 可见性 | 已建 inferred 判据；跨环/半环年龄边界保留 gap |
| exception 单周期报告、元信息、bit5/19 映射 | design spec `#FC-EXC`（inferred；ExceptionNO 名称映射） | 真实 writeback 后一拍 | 已建 inferred 判据；子集完整性保留 gap |
| redirect 取消/保留当前拍可见性 | design spec `#FC-FLUSH`（inferred） | redirect.valid=0、req_valid=0、同指针 level=1 命中与同指针 level=0/同 flag value 不命中边界 | 已建 inferred 判据；跨环/半环年龄谓词保留 gap |
| 异步复位范围与同步 exception.valid 清除 | design spec `#FC-RESET`（inferred） | 空闲与在途各阶段；needFlushReg=1 前置 | 已建 inferred 判据 |
| 多轮重用与空闲无副作用 | design spec `#FC-REUSE`（inferred） | 正常完成/复位后重用；同指针 level=1 取消后重用 | 已建 inferred 判据 |
| 未导出字段/非法输入域 | design spec `#OBS-REQ-ID`、`#OBS-PAYLOAD-INVALID`、`#合法输入域` | top 裁剪与父级承接边界 | out-of-domain，不计通过 |

关键缺口（不删除行为、不伪造依据）：

- ROB 年龄/redirect 语义：缺少 `HasCircularQueuePtrHelper`/`RobPtr`/`Redirect` 定义，年龄谓词与跨环/former-latter 边界仍无独立 oracle。本轮仅对可明确构造的同指针 level=1 命中项及同指针 level=0 / 同 flag value 大小关系的不命中项建立 inferred 比较（`S-ALLOC-FLUSH-REQ`、`S-REQ-CANCEL`、`S-RESP-CANCEL`、`S-WAKE-CANCEL`、`S-OUT-CANCEL`、`S-FLUSH-HIT-CANCEL`、`S-FLUSH-MISS-OLDER`、`S-REUSE-AFTER-CANCEL` 与 `M-RESET-NEEDFLUSH-REG` 已转 active/planned；命中构造的依据与局限见设计规格 FC-FLUSH 同指针 level 项）。`S-ISSUE-MMIO-AGE` 与 `S-ID-PRIORITY-FLUSH-REQ` 以及跨环/半环年龄边界仍保持 gap/deferred，需取得 RobPtr/Redirect 定义后补测。
- 异常向量子集完整性：缺少 `FuConfig.LduCfg` 的 `selectByFu` 选位掩码与 `ExceptionNO` 定义，`M-EXC-SUBSET` 保持 gap；bit5=nderr、bit19=derr 仅按源码名称推断做样本比较。
- 观察精度边界：`uncache.req.id` 已从 top 裁剪（`M-REQ-ID-OOD` out-of-domain）；无效拍 payload 不比较（`M-ID-RELEASE-INVALID-BITS`、`M-REUSE-PAYLOAD-INVALID` out-of-domain）；重复写活动 entry 属非法输入（`M-ID-REPEAT-ILLEGAL` out-of-domain）。
- 非零 mid 属端口防御路径（父级按 `mid==entryIndex` 门控后 entry0 可达 mid 恒为 0），`S-ID-MID-MISMATCH` 仅作端口级防御检查，不冒充父级可达功能。

## 行为等价类与区分性样本

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/比较位置 | 状态 |
|---|---|---|---|---|---|
| EQ-ALLOC-TYPE | 空闲 entry，合法 MMIO 或 NC 请求，无 redirect | MMIO 与 NC 拆开因 mmioSelect/Out 路径不同 | MMIO 保存后 mmioSelect=1 且走 mmioOut；NC 为 0 且走 ncOut；错误类型会污染选择与输出端口 | S-ALLOC-MMIO / S-ALLOC-NC 保存沿后 1 拍 | planned |
| EQ-ALLOC-PRIO | 活动 entry 同拍 flush+req | 优先级与普通保存不同，flush 丢弃 req | 正确：allocated=0 且新字段未载入；错误：新请求覆盖旧状态 | S-ALLOC-FLUSH-REQ | planned（同指针 level=1 命中项，inferred） |
| EQ-ISSUE-NC | 保存 NC 请求，pendingPtr 任意 | NC 不依赖年龄，独立成类 | 正确：保存后下一沿发起；错误：保存拍即 valid 或永不发起 | S-ISSUE-NC 保存拍与下一沿 | planned |
| EQ-ISSUE-MMIO-EQ | 保存 MMIO，robIdx 等于寄存后 pendingPtr | 相等指针边界可区分 pendingPtr 一级寄存延迟 | 正确：寄存副本相等后的下一沿发起；错误：同拍发起或使用未寄存 pendingPtr | S-ISSUE-MMIO-EQ 逐拍 | planned |
| EQ-ISSUE-MMIO-AGE | 保存 MMIO，robIdx/pendingPtr 的 former/latter/跨环边界 | 大空间按边界定向，语义需独立定义 | 正确/错误取决于 isNotAfterSlot 规则，当前无独立 oracle | S-ISSUE-MMIO-AGE | gap（缺年龄定义） |
| EQ-REQ-BP | s_req，ready=0 短/长背压后握手 | 短/长背压共享保持不变量，长度作为边界 | 正确：valid/payload 跨拍保持并握手后转 s_resp；错误：背压丢 valid、改 payload 或提前转移 | S-REQ-BACKPRESSURE 每拍 | planned |
| EQ-REQ-MASK | s_req，paddr[3]=0/1 两样本，mask 两半可区分 | 两个半选择独立出错，拆成两行 | 正确：低位选 8'hC3、高位选 8'hA5；错误：选错半或两位宽错误 | S-REQ-MASK 有效拍 | planned |
| EQ-ID-MID | req_valid=1，mid==0 与非零低位/高位/全 1 | 非零 mid 位型是独立防御点；sid 0~15 全遍历因仅 4 位 | 正确：仅 mid==0 置 valid 并锁存 sid；错误：高位别名误匹配或非零 mid 更新 sid | S-ID-BIND / S-ID-MID-MISMATCH | planned |
| EQ-ID-PRIO-WB | req_valid=1，s_wait 同拍 slaveAck 与 writeback | writeback 触发 flush，flush 高于 slaveAck | 正确：allocated=0、slaveId.valid=0 且不更新 sid；错误：保留 allocated/slaveId.valid 或接受新 sid | S-ID-PRIORITY-WB 下一拍 | planned |
| EQ-ID-PRIO-FLUSH | 同拍 slaveAck 与 flush/new req | flush/new req 高于 slaveAck | 正确：slaveAccept=0 且 sid 不更新；错误：绑定被接受 | S-ID-PRIORITY-FLUSH-REQ | gap（缺年龄定义） |
| EQ-RESP-ERR | s_resp，首次响应四错误组合 | nderr 与 error 独立输出，四组合逐项保留 | 正确：data/error 原值保留并进入 s_wakeup；错误：错误位错映射、漏锁存或状态不转移 | S-RESP-CAPTURE 响应沿后 1 拍 | planned |
| EQ-RESP-DUP | 首响应已接受，重复响应不同 data/error | 重复响应是防御边界，区别于首次接受 | 正确：数据/错误不被第二次覆盖；错误：后响应改写已接受值 | S-RESP-DUP | planned（防御） |
| EQ-RESP-CANCEL | s_resp，响应拍或先登记取消 | 取消路径依赖 needFlush/needFlushReg | 正确：回 idle 且无完成输出；错误：进入 wakeup 或产生 Out | S-RESP-CANCEL | planned（同指针 level=1 命中项，inferred） |
| EQ-WAKE-TYPE | s_wakeup，NC 或 MMIO | 两类型输出端口与门控不同，拆开 | 正确：仅对应类型 wakeup 有效且 lqIdx 匹配；错误：双 valid、错类型或 lqIdx 错 | S-WAKE-NC / S-WAKE-MMIO | planned |
| EQ-OUT-TYPE | s_wait，NC 或 MMIO，ready 背压后握手 | 输出端口/data 来源与 mmioSelect 不同 | 正确：对应 Out valid/payload 保持且握手释放；错误：错类型 valid、payload 变、提前/延迟释放 | S-OUT-NC / S-OUT-MMIO / S-OUT-MMIOSELECT | planned |
| EQ-OUT-CANCEL | s_wait 同拍 redirect，ready=0/1 | ready 与取消同拍决定是否消费可见与异常报告 | 正确：当拍 valid 不被屏蔽；ready=1 仍报告 exception，ready=0 无 exception | S-OUT-CANCEL | planned（同指针 level=1 命中项，inferred） |
| EQ-EXC | 真实 writeback，无错与四错误组合，8 输入异常位 | 无错也必须报告；bit5/bit19 独立出错 | 正确：writeback 后一拍 valid=1、元信息与错误位匹配、再下一拍撤回；错误：漏报、多拍、错位或元信息错 | S-EXC-REPORT | planned；子集完整性 gap |
| EQ-FLUSH-NO | redirect.valid=0 或 req_valid=0 | 不依赖年龄谓词，可独立判定 | 正确：无取消、正常完成；错误：伪取消或状态改变 | S-FLUSH-NO-REDIRECT / S-FLUSH-IDLE-NOREQ | planned |
| EQ-FLUSH-HIT | 各阶段命中 redirect 与同拍组合 | 五状态×同拍事件按阶段定向，语义以同指针 level=1 命中项锚定 | 正确：回 idle 且无旧完成，保留指定同拍可见性；错误：残留完成或组合输出错误 | S-FLUSH-HIT-CANCEL | planned（同指针 level=1 命中项，inferred） |
| EQ-FLUSH-MISS | 未命中/较老 redirect 边界 | 需区分命中与未命中 | 正确：状态与输出不变；错误：误取消 | S-FLUSH-MISS-OLDER | planned（覆盖同指针 level=0 与 req 更老的明确不命中；跨环/半环边界待定义） |
| EQ-RESET | 空闲与 s_req/s_resp/s_wakeup/s_wait 异步复位 | 空闲与在途分开，复位时刻/时钟沿独立检查 | 正确：控制输出立即清零、exception.valid 时钟沿后清零、无旧完成；错误：残留 valid/完成 | S-RESET-IDLE / S-RESET-INFLIGHT | planned（needFlushReg 前置由 S-RESP-CANCEL 构造并验证） |
| EQ-REUSE | 正常/复位后多轮同/异类型；取消后重用 | 正常与复位后可独立判定，取消后依赖年龄 | 正确：每轮独立历史匹配且无旧状态泄漏；错误：旧 sid/error/data/取消位污染 | S-REUSE-MULTI / S-REUSE-IDLE-QUIET / S-REUSE-AFTER-RESET / S-REUSE-AFTER-CANCEL | planned（取消后重用由同指针 level=1 命中项覆盖） |

## 阶段 × 响应结果域矩阵说明

`behavior_matrix` 按“场景 × CK × 必验结果”逐行处置：active 场景的全部必验结果列为 `planned`，需要多结果域的场景（响应四错误组合、两类请求、两半 mask、mid 三种非零位型、NC/MMIO wakeup/Out、mmioSelect 高/低、reset 空闲/在途、重用多轮）按独立可错结果分项，不合并为单一 outcome；deferred 场景只列 `gap` 并给出缺什么和补测条件；out-of-domain 行明确承接方与不比较依据。每个 CK 与每个场景在矩阵中至少有一行处置，每个 FC 至少有一个 active 场景。

## 大空间定向与抽样理由

- `sid` 仅 4 位，16 个取值在 `S-ID-BIND` 中定向遍历（含 0/15 边界），不抽样。
- `mid` 7 位但父级对 entry0 仅生产 `mid==0`；非零仅取低位 1、高位别名 `7'h40`、全 1 三个位型作端口防御，不穷举 128 值，避免把父级不可达输入当正常功能。
- `mask` 16 位只按 `paddr[3]` 选低/高 8 位；用 `16'hA5C3` 两个 paddr[3] 样本即可区分两半选择错误，不遍历 65536 个 mask。
- 8 个输入异常位与 4 个响应错误组合采用可区分全字段样本与四组合定向覆盖，逐字段比较；不构造 2^8×2^4 全笛卡尔积，因为各字段为独立直通/映射关系且错误位在 exception 与 Out 端口独立观察。
- ROB 指针空间（flag+8 位 value+isFormer+redirect level）较大，按相等、former/latter 四组合、flag 跨环、value 相邻大小定向构造；其语义 oracle 缺失，故保留 gap 而不以 RTL 表达式冒充独立规则。
- 背压按短（1~2 拍）与长（>=4 拍）覆盖保持不变量，不采用无界等待；每个场景 completion 定义有限有界窗口与结清义务。
- 64 位 data 用代表性可区分模式（全 0、全 1、交替、walking）与请求字段联合样本，不穷举 2^64；数据检查为逐位独立预期比较。
- redirect 与状态交叉按五个状态定向覆盖，并区分 ready=0/1、resp_valid 先后、同拍 writeback；不做全输入位笛卡尔积，因为事件顺序由握手和有效沿定义。

## 观察点、禁止副作用与完成义务

每个场景的 stimulus 用硬件端口事务描述生产端、前态、DUT 采样沿与接收端；completion 明确检查沿、检查输出和有限窗口内结清义务。禁止副作用包括：无有效输出拍不比较 payload；不得在取消后出现旧事务 wakeup/Out/exception；不得在背压期间改变 valid/payload；不得在空闲拍出现 allocated/有效输出；不得把重复写活动 entry、非法响应路由或非零 mid 当作父级可达正常功能反例。独立判据或观察不足的项保留 gap，不扩大非法激励，不删除难验行为。

## 场景与结果矩阵

以下 YAML 为场景与 `behavior_matrix` 的机器可读定义；场景标记只声明关联，实际观察与比较在后续同轮运行中完成。

```yaml
kind: verification
dut: UncacheEntry
behavior_matrix:
- id: M-ALLOC-MMIO-SAVE
  scenario: S-ALLOC-MMIO
  checkpoint: CK-ALLOC
  outcome: 保存沿后一拍 allocated=1 且 MMIO 字段可从输出端口观察
  status: planned
- id: M-ALLOC-MMIO-CLEAR
  scenario: S-ALLOC-MMIO
  checkpoint: CK-ALLOC
  outcome: 新请求使 nderr/derr/slaveId.valid 保持 0
  status: planned
- id: M-ALLOC-NC-SAVE
  scenario: S-ALLOC-NC
  checkpoint: CK-ALLOC
  outcome: 保存沿后一拍 allocated=1 且 NC 字段可从输出端口观察
  status: planned
- id: M-ALLOC-NC-NOSELECT
  scenario: S-ALLOC-NC
  checkpoint: CK-ALLOC
  outcome: NC 请求保存后 mmioSelect=0
  status: planned
- id: M-ALLOC-WB-CLEAR
  scenario: S-ALLOC-WB-CLEAR
  checkpoint: CK-ALLOC
  outcome: 消费握手 writeback 后一拍 allocated 与 slaveId.valid 清 0
  status: planned
- id: M-ALLOC-FLUSH-REQ
  scenario: S-ALLOC-FLUSH-REQ
  checkpoint: CK-ALLOC
  outcome: 同拍命中 flush 丢弃新 req 且不载入字段
  status: planned
- id: M-ALLOC-FLUSH-CLEAR
  scenario: S-ALLOC-FLUSH-REQ
  checkpoint: CK-ALLOC
  outcome: 同拍命中 flush 清除旧占用并下一拍回 idle
  status: planned
- id: M-ISSUE-NC-TIMING
  scenario: S-ISSUE-NC
  checkpoint: CK-ISSUE
  outcome: NC 保存后首个有效时钟沿转入 s_req 并拉高 uncache.req.valid
  status: planned
- id: M-ISSUE-NC-NOSAVE-VALID
  scenario: S-ISSUE-NC
  checkpoint: CK-ISSUE
  outcome: 请求保存拍不直接输出 uncache.req.valid
  status: planned
- id: M-ISSUE-MMIO-EQ-TIMING
  scenario: S-ISSUE-MMIO-EQ
  checkpoint: CK-ISSUE
  outcome: MMIO 在 pendingPtr 寄存副本等于 robIdx 后的下一沿发起
  status: planned
- id: M-ISSUE-MMIO-PENDING-DELAY
  scenario: S-ISSUE-MMIO-EQ
  checkpoint: CK-ISSUE
  outcome: pendingPtr 变化后一级寄存延迟一拍参与发起判定
  status: planned
- id: M-ISSUE-MMIO-AGE-BOUNDARY
  scenario: S-ISSUE-MMIO-AGE
  checkpoint: CK-ISSUE
  outcome: ROB 年龄边界（former/latter、跨环 flag、value 大小）发起分类
  status: gap
  reason: 缺少 RobPtr/isNotAfterSlot/GatedRegNext 定义，无法独立确定年龄分类
- id: M-ISSUE-MMIO-AGE-WINDOW
  scenario: S-ISSUE-MMIO-AGE
  checkpoint: CK-ISSUE
  outcome: MMIO 不满足年龄条件时不发起且保持 s_idle
  status: gap
  reason: 缺少 RobPtr/isNotAfterSlot/GatedRegNext 定义，无法独立确定年龄分类
- id: M-REQ-BP-HOLD
  scenario: S-REQ-BACKPRESSURE
  checkpoint: CK-REQ
  outcome: ready=0 背压期间 uncache.req.valid 与 payload 保持
  status: planned
- id: M-REQ-HANDSHAKE
  scenario: S-REQ-BACKPRESSURE
  checkpoint: CK-REQ
  outcome: valid&&ready 握手沿后一拍转入 s_resp 且 valid 撤回
  status: planned
- id: M-REQ-MASK-LOW
  scenario: S-REQ-MASK
  checkpoint: CK-REQ
  outcome: paddr[3]=0 时输出 mask[7:0]
  status: planned
- id: M-REQ-MASK-HIGH
  scenario: S-REQ-MASK
  checkpoint: CK-REQ
  outcome: paddr[3]=1 时输出 mask[15:8]
  status: planned
- id: M-REQ-CANCEL-VALID
  scenario: S-REQ-CANCEL
  checkpoint: CK-REQ
  outcome: s_req 同拍命中 redirect 组合撤销 uncache.req.valid
  status: planned
- id: M-REQ-CANCEL-STATE
  scenario: S-REQ-CANCEL
  checkpoint: CK-REQ
  outcome: s_req 同拍命中 redirect 下一拍回 s_idle
  status: planned
- id: M-REQ-ID-OOD
  scenario: S-REQ-ID-UNOBS
  checkpoint: CK-REQ
  outcome: entry0 总线请求 id 字段在本 top 不可观察
  status: out-of-domain
  reason: top 已删除 uncache.req.id（entryIndex=0 常量 0，父级按常量使用，OBS-REQ-ID）
- id: M-ID-BIND-MID0
  scenario: S-ID-BIND
  checkpoint: CK-ID
  outcome: mid==0 且 req_valid 时下一拍 slaveId.valid=1 并锁存 sid
  status: planned
- id: M-ID-SID-RANGE
  scenario: S-ID-BIND
  checkpoint: CK-ID
  outcome: sid 0~15 四位全范围保持原值
  status: planned
- id: M-ID-HOLD
  scenario: S-ID-BIND
  checkpoint: CK-ID
  outcome: 无释放事件时 slaveId.valid 与 sid 跨拍保持
  status: planned
- id: M-ID-MID-LOW
  scenario: S-ID-MID-MISMATCH
  checkpoint: CK-ID
  outcome: 低位非零 mid 不置 slaveId.valid 不更新 sid
  status: planned
- id: M-ID-MID-HIGH
  scenario: S-ID-MID-MISMATCH
  checkpoint: CK-ID
  outcome: 高位别名 mid 不置 slaveId.valid 不更新 sid
  status: planned
- id: M-ID-MID-ALLONES
  scenario: S-ID-MID-MISMATCH
  checkpoint: CK-ID
  outcome: 全 1 mid 不置 slaveId.valid 不更新 sid
  status: planned
- id: M-ID-RELEASE-WB
  scenario: S-ID-RELEASE-WB
  checkpoint: CK-ID
  outcome: writeback 后一拍 slaveId.valid 清 0
  status: planned
- id: M-ID-RELEASE-INVALID-BITS
  scenario: S-ID-RELEASE-WB
  checkpoint: CK-ID
  outcome: slaveId.valid=0 时 slaveId.bits 旧值比较
  status: out-of-domain
  reason: OBS-PAYLOAD-INVALID：无 valid 拍 payload 无保证，消费者仅在 valid 拍采样，不得比较
- id: M-ID-PRIORITY-WB
  scenario: S-ID-PRIORITY-WB
  checkpoint: CK-ID
  outcome: 同拍 slaveAck 与 writeback（s_wait）时 writeback 触发 flush：下一拍 allocated=0、slaveId.valid=0 且不更新 sid
  status: planned
- id: M-ID-PRIORITY-FLUSH
  scenario: S-ID-PRIORITY-FLUSH-REQ
  checkpoint: CK-ID
  outcome: 同拍 flush/new req 高于 slaveAck 时不置 slaveAccept 且不更新 sid
  status: gap
  reason: 缺少 RobPtr/Redirect 年龄定义，无法独立构造合法命中；新 req 写活动 entry 仅同拍 flush 合法
- id: M-ID-REPEAT-ILLEGAL
  scenario: S-ID-REPEAT-ILLEGAL
  checkpoint: CK-ID
  outcome: 活动 entry 同拍新 req（无 flush）
  status: out-of-domain
  reason: 重复写活动 entry 属非法输入（FC-ALLOC 前提/FreeList 保证，XSError 未保留于 top）
- id: M-RESP-DATA
  scenario: S-RESP-CAPTURE
  checkpoint: CK-RESP
  outcome: 首次响应 data 锁存并由数据输出端口反映
  status: planned
- id: M-RESP-ERR-00
  scenario: S-RESP-CAPTURE
  checkpoint: CK-RESP
  outcome: nderr=0,error=0 响应保留两个错误位为 0
  status: planned
- id: M-RESP-ERR-01
  scenario: S-RESP-CAPTURE
  checkpoint: CK-RESP
  outcome: nderr=0,error=1 映射到 error/derr 位
  status: planned
- id: M-RESP-ERR-10
  scenario: S-RESP-CAPTURE
  checkpoint: CK-RESP
  outcome: nderr=1,error=0 映射到 nderr 位
  status: planned
- id: M-RESP-ERR-11
  scenario: S-RESP-CAPTURE
  checkpoint: CK-RESP
  outcome: nderr=1,error=1 两个错误位同时保留
  status: planned
- id: M-RESP-ENTER-WAKE
  scenario: S-RESP-CAPTURE
  checkpoint: CK-RESP
  outcome: s_resp 收到合法响应后下一拍进入 s_wakeup
  status: planned
- id: M-RESP-DUP-DATA
  scenario: S-RESP-DUP
  checkpoint: CK-RESP
  outcome: respAccept=1 后重复响应不改写已接受 data
  status: planned
- id: M-RESP-DUP-ERR
  scenario: S-RESP-DUP
  checkpoint: CK-RESP
  outcome: respAccept=1 后重复响应不改写已接受 nderr/derr
  status: planned
- id: M-RESP-CANCEL-STATE
  scenario: S-RESP-CANCEL
  checkpoint: CK-RESP
  outcome: s_resp 响应拍命中取消时下一拍回 s_idle 而非 s_wakeup
  status: planned
- id: M-RESP-CANCEL-REG
  scenario: S-RESP-CANCEL
  checkpoint: CK-RESP
  outcome: needFlushReg 先登记后在响应到达时取消且不产生完成输出
  status: planned
- id: M-RESP-CANCEL-DATA
  scenario: S-RESP-CANCEL
  checkpoint: CK-RESP
  outcome: 被取消响应仍可能更新 data/error 寄存器但无完成输出
  status: planned
- id: M-WAKE-NC-VALID
  scenario: S-WAKE-NC
  checkpoint: CK-WAKE
  outcome: NC 响应后一拍仅 ncWakeup.valid 有效
  status: planned
- id: M-WAKE-NC-LQIDX
  scenario: S-WAKE-NC
  checkpoint: CK-WAKE
  outcome: ncWakeup lqIdx flag/value 匹配保存请求
  status: planned
- id: M-WAKE-NC-PULSE
  scenario: S-WAKE-NC
  checkpoint: CK-WAKE
  outcome: wakeup 单周期脉冲并在下一拍进入 s_wait
  status: planned
- id: M-WAKE-MMIO-VALID
  scenario: S-WAKE-MMIO
  checkpoint: CK-WAKE
  outcome: MMIO 响应后一拍仅 mmioWakeup.valid 有效
  status: planned
- id: M-WAKE-MMIO-LQIDX
  scenario: S-WAKE-MMIO
  checkpoint: CK-WAKE
  outcome: mmioWakeup lqIdx flag/value 匹配保存请求
  status: planned
- id: M-WAKE-MMIO-PULSE
  scenario: S-WAKE-MMIO
  checkpoint: CK-WAKE
  outcome: MMIO wakeup 单周期脉冲并在下一拍进入 s_wait
  status: planned
- id: M-WAKE-CANCEL
  scenario: S-WAKE-CANCEL
  checkpoint: CK-WAKE
  outcome: s_wakeup 同拍 redirect 不屏蔽当拍 wakeup 但下一拍回 idle
  status: planned
- id: M-OUT-NC-HOLD
  scenario: S-OUT-NC
  checkpoint: CK-OUT
  outcome: ncOut.valid 与 payload 在 ready=0 背压下保持
  status: planned
- id: M-OUT-NC-PAYLOAD
  scenario: S-OUT-NC
  checkpoint: CK-OUT
  outcome: ncOut data/paddr/lqIdx/错误位匹配请求与响应历史
  status: planned
- id: M-OUT-NC-RELEASE
  scenario: S-OUT-NC
  checkpoint: CK-OUT
  outcome: NC 消费握手后一拍 valid 与 allocated 释放
  status: planned
- id: M-OUT-NC-MMIO-INVALID
  scenario: S-OUT-NC
  checkpoint: CK-OUT
  outcome: NC 事务在 s_wait 时 mmioOut.valid=0
  status: planned
- id: M-OUT-MMIO-HOLD
  scenario: S-OUT-MMIO
  checkpoint: CK-OUT
  outcome: mmioOut.valid 与 payload 在 ready=0 背压下保持
  status: planned
- id: M-OUT-MMIO-PAYLOAD
  scenario: S-OUT-MMIO
  checkpoint: CK-OUT
  outcome: mmioRawData.lqData/paddr/lqIdx/错误位匹配请求与响应历史
  status: planned
- id: M-OUT-MMIO-RELEASE
  scenario: S-OUT-MMIO
  checkpoint: CK-OUT
  outcome: MMIO 消费握手后一拍 valid 与 allocated 释放
  status: planned
- id: M-OUT-MMIO-NC-INVALID
  scenario: S-OUT-MMIO
  checkpoint: CK-OUT
  outcome: MMIO 事务在 s_wait 时 ncOut.valid=0
  status: planned
- id: M-OUT-MMIOSELECT-HI
  scenario: S-OUT-MMIOSELECT
  checkpoint: CK-OUT
  outcome: 非 idle MMIO 在 s_req/s_resp/s_wakeup/s_wait 期间 mmioSelect=1
  status: planned
- id: M-OUT-MMIOSELECT-IDLE
  scenario: S-OUT-MMIOSELECT
  checkpoint: CK-OUT
  outcome: idle 状态 mmioSelect=0
  status: planned
- id: M-OUT-MMIOSELECT-NC
  scenario: S-OUT-MMIOSELECT
  checkpoint: CK-OUT
  outcome: NC 非 idle 状态 mmioSelect=0
  status: planned
- id: M-OUT-CANCEL-VISIBLE
  scenario: S-OUT-CANCEL
  checkpoint: CK-OUT
  outcome: s_wait 同拍 redirect 不屏蔽当拍 Out valid
  status: planned
- id: M-OUT-CANCEL-FIRE
  scenario: S-OUT-CANCEL
  checkpoint: CK-OUT
  outcome: s_wait 同拍 redirect 与 ready=1 时消费可见且下一拍报告 exception
  status: planned
- id: M-OUT-CANCEL-NOFIRE
  scenario: S-OUT-CANCEL
  checkpoint: CK-OUT
  outcome: s_wait 同拍 redirect 且 ready=0 时下一拍回 idle 无 exception
  status: planned
- id: M-EXC-PULSE
  scenario: S-EXC-REPORT
  checkpoint: CK-EXC
  outcome: 真实 writeback 后一拍 exception.valid=1 且再下一拍撤回
  status: planned
- id: M-EXC-META
  scenario: S-EXC-REPORT
  checkpoint: CK-EXC
  outcome: exception 元信息字段匹配原请求
  status: planned
- id: M-EXC-BIT5
  scenario: S-EXC-REPORT
  checkpoint: CK-EXC
  outcome: exceptionVec_5 等于响应 nderr
  status: planned
- id: M-EXC-BIT19
  scenario: S-EXC-REPORT
  checkpoint: CK-EXC
  outcome: exceptionVec_19 等于响应 error/derr
  status: planned
- id: M-EXC-NOERROR
  scenario: S-EXC-REPORT
  checkpoint: CK-EXC
  outcome: 无错误消费仍产生一拍 exception.valid 且错误位为 0
  status: planned
- id: M-EXC-SUBSET
  scenario: S-EXC-SUBSET
  checkpoint: CK-EXC
  outcome: 父级 selectByFu(LduCfg) 所需异常位子集完整性
  status: gap
  reason: 缺少 FuConfig.LduCfg/ExceptionNO 定义，无法确认 10 位子集完整覆盖父级选位
- id: M-FLUSH-NOREDIR
  scenario: S-FLUSH-NO-REDIRECT
  checkpoint: CK-FLUSH
  outcome: redirect.valid=0 时各阶段不产生取消并正常完成
  status: planned
- id: M-FLUSH-IDLE
  scenario: S-FLUSH-IDLE-NOREQ
  checkpoint: CK-FLUSH
  outcome: req_valid=0 时 redirect.valid=1 不改变占用状态或输出
  status: planned
- id: M-FLUSH-HIT-CANCEL
  scenario: S-FLUSH-HIT-CANCEL
  checkpoint: CK-FLUSH
  outcome: 命中 redirect 在 s_idle/s_req/s_resp/s_wakeup/s_wait 取消并回 idle
  status: planned
- id: M-FLUSH-HIT-REQ-VALID
  scenario: S-FLUSH-HIT-CANCEL
  checkpoint: CK-FLUSH
  outcome: s_req 同拍 needFlush 组合撤销 uncache.req.valid
  status: planned
- id: M-FLUSH-HIT-REG
  scenario: S-FLUSH-HIT-CANCEL
  checkpoint: CK-FLUSH
  outcome: s_resp 等待期间先登记 needFlushReg 后到达响应仍取消
  status: planned
- id: M-FLUSH-HIT-WAKE-VISIBLE
  scenario: S-FLUSH-HIT-CANCEL
  checkpoint: CK-FLUSH
  outcome: s_wakeup 同拍 needFlush 不屏蔽当拍 wakeup 但下一拍回 idle
  status: planned
- id: M-FLUSH-HIT-WAIT
  scenario: S-FLUSH-HIT-CANCEL
  checkpoint: CK-FLUSH
  outcome: s_wait 同拍 needFlush 与 ready 组合的消费/异常可见性
  status: planned
- id: M-FLUSH-MISS-OLDER
  scenario: S-FLUSH-MISS-OLDER
  checkpoint: CK-FLUSH
  outcome: 不命中或较老 redirect 不改变状态与输出
  status: planned
- id: M-RESET-IDLE-ASYNC
  scenario: S-RESET-IDLE
  checkpoint: CK-RESET
  outcome: 空闲时异步 reset 立即清控制可见输出
  status: planned
- id: M-RESET-IDLE-EXC
  scenario: S-RESET-IDLE
  checkpoint: CK-RESET
  outcome: 复位期间时钟沿后 exception.valid=0
  status: planned
- id: M-RESET-IDLE-NEW
  scenario: S-RESET-IDLE
  checkpoint: CK-RESET
  outcome: 复位释放后新请求可完整完成
  status: planned
- id: M-RESET-INFLIGHT-ASYNC
  scenario: S-RESET-INFLIGHT
  checkpoint: CK-RESET
  outcome: s_req/s_resp/s_wakeup/s_wait 中异步 reset 立即清控制可见输出
  status: planned
- id: M-RESET-INFLIGHT-NOCOMPLETE
  scenario: S-RESET-INFLIGHT
  checkpoint: CK-RESET
  outcome: 复位后旧事务无 wakeup/Out/exception 残留完成
  status: planned
- id: M-RESET-INFLIGHT-NEW
  scenario: S-RESET-INFLIGHT
  checkpoint: CK-RESET
  outcome: 复位释放后新请求按独立历史完整完成
  status: planned
- id: M-RESET-NEEDFLUSH-REG
  scenario: S-RESET-INFLIGHT
  checkpoint: CK-RESET
  outcome: needFlushReg=1 时 reset 清除取消状态（复位后新请求正常完成不继承取消）
  status: planned
- id: M-REUSE-ROUNDS
  scenario: S-REUSE-MULTI
  checkpoint: CK-REUSE
  outcome: 同/异类型多轮事务每轮结果匹配独立历史
  status: planned
- id: M-REUSE-CLEAR-ERR
  scenario: S-REUSE-MULTI
  checkpoint: CK-REUSE
  outcome: 新请求清除旧 nderr/derr 与 slaveAccept
  status: planned
- id: M-REUSE-NO-LEAK
  scenario: S-REUSE-MULTI
  checkpoint: CK-REUSE
  outcome: 轮次间无旧 sid/data/error/取消状态泄漏
  status: planned
- id: M-REUSE-PAYLOAD-INVALID
  scenario: S-REUSE-MULTI
  checkpoint: CK-REUSE
  outcome: 无 valid 拍输出 payload 旧值比较
  status: out-of-domain
  reason: OBS-PAYLOAD-INVALID：无 valid 时 payload 无保证且不比较，消费者仅在有效拍采样
- id: M-REUSE-IDLE-QUIET
  scenario: S-REUSE-IDLE-QUIET
  checkpoint: CK-REUSE
  outcome: 空闲禁用输入不改变 allocated/有效输出且无新完成
  status: planned
- id: M-REUSE-UNRELATED-READY
  scenario: S-REUSE-IDLE-QUIET
  checkpoint: CK-REUSE
  outcome: 空闲时无关 ready 变化不产生副作用
  status: planned
- id: M-REUSE-AFTER-RESET
  scenario: S-REUSE-AFTER-RESET
  checkpoint: CK-REUSE
  outcome: 复位后重用新事务不继承旧状态并完成
  status: planned
- id: M-REUSE-AFTER-CANCEL
  scenario: S-REUSE-AFTER-CANCEL
  checkpoint: CK-REUSE
  outcome: 取消后重用不继承旧状态
  status: planned
scenarios:
- id: S-ALLOC-MMIO
  requirement: FC-ALLOC
  stimulus: 复位后或上一事务消费释放后 entry 空闲（io_allocated=0、io_slaveId_valid=0）。上游 FreeList/请求方在上升沿前驱动 io_req_valid=1、io_req_bits_mmio=1、io_req_bits_nc=0，并给出可区分的
    robIdx(flag/value/isFormer)、lqIdx(flag/value)、vaddr/paddr/fullva/gpaddr、16 位 mask、memBackTypeMM、isHyper、isForVSnonLeafPTE
    与 8 个输入异常位；同拍 redirect.valid=0。DUT 在该上升沿采样保存。
  expected: 保存沿后一拍 io_allocated=1、io_slaveId_valid=0、响应错误寄存器为 0；该拍 uncacheState 仍为 s_idle，故 io_mmioSelect=0（按 FC-OUT 公式 (state!=0)&&req.mmio），进入
    s_req 后非 idle MMIO 阶段 io_mmioSelect=1；保存字段随后经 uncache.req/mmioOut/exception 等有效输出拍按原值反映；保存拍不出现消费握手或完成输出。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-ALLOC 与 CK-ALLOC（inferred，源自 RTL；独立设计负责人规格尚未提供）
  completion: 保存沿后的第 1 个上升沿核对 allocated/clear 与非 idle 后 mmioSelect；在有效输出拍核对全部保存字段；随后使该事务在有限窗口内完成或释放，并确认无未结清占用。
  status: active
- id: S-ALLOC-NC
  requirement: FC-ALLOC
  stimulus: 与 S-ALLOC-MMIO 相同的前态和字段驱动，但 io_req_bits_nc=1、io_req_bits_mmio=0；同拍 redirect.valid=0，上游在上升沿送入请求。
  expected: 保存沿后一拍 io_allocated=1、io_mmioSelect=0、io_slaveId_valid=0，响应错误寄存器为 0；NC 请求字段随后经 ncOut/uncache.req/exception 等端口按原值反映，保存拍无完成输出。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-ALLOC 与 CK-ALLOC（inferred，源自 RTL；独立设计负责人规格尚未提供）
  completion: 保存沿后第 1 个上升沿核对 allocated/字段/mmioselect；随后在有限窗口内走完或释放该 NC 事务并确认无残留占用。
  status: active
- id: S-ALLOC-WB-CLEAR
  requirement: FC-ALLOC
  stimulus: 已有一笔已保存并进入 s_wait 的 MMIO 或 NC 事务；消费侧在对应 Out valid 拍驱动 io_mmioOut_ready=1（MMIO）或 io_ncOut_ready=1（NC），形成上升沿 writeback
    握手；请求方同拍 io_req_valid=0。
  expected: writeback 握手沿后一拍 io_allocated=0、io_slaveId_valid=0、uncache.req.valid=0、wakeup/Out 均无效；请求 payload 寄存器可保留旧值但在无有效输出拍不比较。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-ALLOC/FC-OUT（inferred；独立规格待确认）
  completion: 在消费握手沿后的第 1 个上升沿核对 allocated 与全部控制 valid 清零，并确认没有额外完成输出。
  status: active
- id: S-ALLOC-FLUSH-REQ
  requirement: FC-ALLOC
  stimulus: 'entry 处于活动状态且有一笔在途请求（MMIO 等待 ROB pendingPtr、仍处于 s_idle）；上游同拍驱动 io_req_valid=1 新请求，同时 redirect 广播以同 ROB 指针（flag/value/isFormer
    相同）且 level=1 的编码命中该请求（设计规格 #FC-FLUSH 的同项 level 门控命中项，依据为 inferred）。'
  expected: flush 优先于同拍 req：新请求不载入，下一拍 io_allocated=0 且旧占用清除，无 uncache.req.valid/wakeup/Out/exception 输出；旧事务取消后不产生完成输出，且新请求未进入后续状态。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-ALLOC/FC-FLUSH（inferred；命中采用同指针 level=1 项，RobPtr/Redirect 独立定义仍缺失）
  completion: 在该同拍 flush+req 上升沿后 1 拍核对 allocated=0、全部控制有效输出为 0，并在有界窗口内确认无任何完成输出。
  status: active
- id: S-ISSUE-NC
  requirement: FC-ISSUE
  stimulus: 空闲 entry 在上升沿 E 由上游驱动 io_req_valid=1、io_req_bits_nc=1、io_req_bits_mmio=0 保存请求；E 后请求方拉低 io_req_valid=0、redirect.valid=0，总线侧
    io_uncache_req_ready=0 保持背压以观察 valid 电平。
  expected: 保存拍 E 后不直接出现 uncache.req.valid；在 E 后的首个有效时钟沿（状态由 s_idle 转 s_req）uncache.req.valid 拉高并保持，NC 发起不依赖 ROB 年龄条件。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-ISSUE/CK-ISSUE（inferred；NC 立即发起语义）
  completion: 保存沿后 1 拍内观察到 uncache.req.valid=1（且保存拍为 0），随后完成握手并释放；有限窗口内未出现即失败。
  status: active
- id: S-ISSUE-MMIO-EQ
  requirement: FC-ISSUE
  stimulus: 空闲 entry 由上游在上升沿 E 保存 MMIO 请求（io_req_bits_mmio=1、io_req_bits_nc=0），io_rob_pendingPtr 稳定驱动与请求 robIdx 相同的 flag/value/isFormer（并在
    E 前至少 1 拍已改变或于 E 拍改变），总线 ready=0 保持；redirect.valid=0。
  expected: pendingPtr_next_r 为 io_rob_pendingPtr 的一级寄存副本（仅值变化时更新）；保存拍不输出 uncache.req.valid，待寄存副本等于请求 robIdx 且状态在 s_idle 评估后的下一沿转入
    s_req 并拉高 uncache.req.valid。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-ISSUE/CK-ISSUE（inferred；相等指针边界，完整 isNotAfterSlot 语义待外部定义）
  completion: 在保存沿后按 pendingPtr 寄存延迟拍核对 uncache.req.valid 出现拍；有限窗口内未发起即失败。
  status: active
- id: S-ISSUE-MMIO-AGE
  requirement: FC-ISSUE
  stimulus: 空闲 entry 保存 MMIO 请求，遍历 robIdx 与 io_rob_pendingPtr 的年龄边界组合：相同 flag/value 的 isFormer 0/1 四种组合、flag 不同跨环、value 小于/等于/大于
    pendingPtr 的相邻取值。
  expected: 按独立 RobPtr.isNotAfterSlot/GatedRegNext 年龄规则判定是否发起及发起拍；当前缺少 HasCircularQueuePtrHelper/RobPtr 定义，不能独立确定期望。
  oracle: 缺少独立 ROB 指针年龄定义；ut_project/docs/spec/design/UncacheEntry.md#OBS-ROB-AGE 标记为未证明
  completion: 取得 RobPtr/isNotAfterSlot/GatedRegNext 定义后，对每个边界组合逐拍比较发起时机并确认半环窗口语义。
  status: deferred
  reason: 缺少 RobPtr/isNotAfterSlot/GatedRegNext 定义，无法建立独立年龄 oracle；仅可对 RTL 展开式做 characterization，不列为通过。
- id: S-REQ-BACKPRESSURE
  requirement: FC-REQ
  stimulus: 合法 MMIO/NC 请求保存后进入 s_req；总线侧 io_uncache_req_ready=0 持续 1~2 拍（短背压）及 >=4 拍（长背压），随后拉高 ready=1 形成握手；请求方不再写活动 entry，redirect.valid=0。
  expected: s_req 且无 needFlush 时 uncache.req.valid=1，全部 payload（robIdx、addr、vaddr、mask、nc、memBackTypeMM）逐拍保持；背压期间不丢失 valid、不改变
    payload；valid&&ready 握手沿后一拍转入 s_resp 且 uncache.req.valid 撤回。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-REQ/CK-REQ（inferred；独立总线接口规格待确认）
  completion: 背压期间每拍核对 valid/payload；ready=1 握手后 1 拍核对状态转移与 valid 撤回；有限窗口内未握手即失败。
  status: active
- id: S-REQ-MASK
  requirement: FC-REQ
  stimulus: 两笔独立请求分别令 io_req_bits_paddr[3]=0 与 =1，同时给出可区分两半的 io_req_bits_mask=16'hA5C3；请求保存后进入 s_req，观察 uncache.req.bits_mask。
  expected: paddr[3]=0 时 uncache.req.bits_mask=8'hC3（mask[7:0]）；paddr[3]=1 时 uncache.req.bits_mask=8'hA5（mask[15:8]）；两半选择不改变其他
    payload。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-REQ 与 OBS-MASK-HALF（inferred；总线 mask 合同待确认）
  completion: 两笔请求各在 s_req 有效拍核对输出 mask 半选择；两半均核对后结束。
  status: active
- id: S-REQ-CANCEL
  requirement: FC-REQ
  stimulus: 请求处于 s_req 等待 ready（总线 ready=0 或 1 均覆盖）；redirect 广播以同 ROB 指针（flag/value/isFormer 相同）且 level=1 的编码命中该请求，redirect.valid
    只在 s_req 拍有效。
  expected: s_req 中 needFlush 同拍组合撤销 uncache.req.valid（即使 ready=1 也不形成握手），下一拍回 s_idle：allocated/slaveId.valid 清 0，无 wakeup/Out/exception
    完成输出；取消后新请求可正常完整完成且不继承旧状态。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-REQ/FC-FLUSH（inferred；命中采用同指针 level=1 项，年龄边界待 RobPtr/Redirect 定义确认）
  completion: 在 s_req 同拍 redirect 沿核对 uncache.req.valid=0，下一拍核对 idle 控制输出全 0 且无完成输出；随后以独立历史完成一笔新请求确认可重用。
  status: active
- id: S-REQ-ID-UNOBS
  requirement: FC-REQ
  stimulus: entry0 发出 uncache.req 的任意合法请求，尝试在总线侧观察请求 ID。
  expected: 生成 top 无 io_uncache_req_bits_id 端口；entry0 的 ID 由父级按 entryIndex=0 常量 0 承接，本层不可观察且不得伪造。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#OBS-REQ-ID（结构证据，常量裁剪）
  completion: 不在本 top 验证；记录为出域由父级 LoadQueueUncache 承接。
  status: out-of-domain
  reason: top 已删除 uncache.req.id 端口（entryIndex=0 常量 0，父级按常量使用，OBS-REQ-ID）；本层无法观察或激励。
- id: S-ID-BIND
  requirement: FC-ID
  stimulus: 请求已在上升沿保存（io_allocated=1、io_req_valid 已撤回），状态可处于 s_idle/s_req/s_resp/s_wakeup/s_wait；总线侧 idResp 生产者在上升沿前驱动 io_uncache_idResp_valid=1、io_uncache_idResp_bits_mid=7'h00、io_uncache_idResp_bits_sid
    遍历 0~15；同拍 io_req_valid=0、redirect.valid=0。
  expected: idResp 采样沿后一拍 io_slaveId_valid=1 且 io_slaveId_bits=所送 sid；无释放事件时 valid 与 sid 跨拍保持；仅 mid 等于 entry0 ID（7'h00）时绑定，sid
    四位 0~15 完整保留。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-ID/CK-ID（inferred；父级 mid==entryIndex 门控后 entry0 可达 mid 恒为 0）
  completion: 在 idResp 采样沿后 1 拍核对 slaveId.valid 与 bits；覆盖 sid=0/15 边界及若干中间值后确认保持到释放。
  status: active
- id: S-ID-MID-MISMATCH
  requirement: FC-ID
  stimulus: 请求已保存且 slaveId.valid=0；idResp 生产者在上升沿驱动 io_uncache_idResp_valid=1，bits_mid 分别取低位非零（7'h01）、高位别名（7'h40）、全 1（7'h7F），bits_sid
    给出与已绑定值不同的取值；io_req_valid=0、redirect.valid=0。
  expected: 非零 mid 不匹配 entry0：下一拍 io_slaveId_valid 保持 0，slaveId 寄存器不更新（valid=0 时 bits 不比较）；该路径为端口级防御输入，父级已按 mid==entryIndex
    过滤，不能当作父级生产可达的正常功能反例。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-ID 与合法输入域（inferred；父级门控前提见 LoadQueueUncache.scala#L434-L436）
  completion: 在每个非零 mid 采样沿后 1 拍核对 slaveId.valid=0；三种 mid 位型均核对后结束。
  status: active
- id: S-ID-RELEASE-WB
  requirement: FC-ID
  stimulus: 请求已绑定 slaveId.valid=1、sid=s；事务走到 s_wait 后消费侧在上升沿驱动对应 Out ready=1 形成 writeback 握手，同时 io_uncache_idResp_valid=0、io_req_valid=0、redirect.valid=0。
  expected: writeback 握手沿后一拍 io_slaveId_valid=0；slaveId 寄存器旧值在 valid=0 时无意义，不在无效拍比较；无残留有效 sid。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-ID/FC-ALLOC 与 OBS-PAYLOAD-INVALID（inferred）
  completion: 在 writeback 沿后 1 拍核对 slaveId.valid=0，并确认无效拍 bits 不进入比较。
  status: active
- id: S-ID-PRIORITY-WB
  requirement: FC-ID
  stimulus: 请求已保存且 req_valid=1；同拍消费侧在 s_wait 形成 writeback 握手，同时 idResp 生产者驱动 io_uncache_idResp_valid=1、bits_mid=7'h00、bits_sid=s_new；io_req_valid=0、redirect.valid=0。
  expected: s_wait 中 writeback 触发 flush，flush 优先于同拍 slaveAck：下一拍 io_allocated=0、io_slaveId_valid=0，slaveId 不更新（valid=0 时 bits
    不比较）；同拍 writeback 消费仍产生一拍 exception。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-ID 与
  completion: 在该同拍上升沿后 1 拍核对 allocated=0、slaveId.valid=0、slaveId 不更新（valid=0 时 bits 不比较）及一拍 exception。
  status: active
- id: S-ID-PRIORITY-FLUSH-REQ
  requirement: FC-ID
  stimulus: 请求已保存且 req_valid=1；同拍 idResp 驱动 mid=0/sid=s_new，同时 redirect 命中该请求并伴随 io_req_valid=1 新请求（旧请求被同拍 flush 丢弃）。
  expected: flush/new req 优先级高于 slaveAck：下一拍 slaveAccept=0 且 slaveId 不更新；flush 命中判定依赖 RobPtr/Redirect 定义，当前无独立 oracle。
  oracle: 缺少 RobPtr/Redirect 年龄定义；ut_project/docs/spec/design/UncacheEntry.md#FC-ID/FC-ALLOC 为 inferred
  completion: 取得年龄定义后，在该同拍沿后 1 拍核对 slaveId.valid=0 且 sid 未更新。
  status: deferred
  reason: 缺少 RobPtr/Redirect 年龄定义，无法独立构造合法命中；新 req 写活动 entry 仅在同拍 flush 时合法。
- id: S-ID-REPEAT-ILLEGAL
  requirement: FC-ID
  stimulus: entry 处于活动状态（req_valid=1）且无 flush，同拍上游再次驱动 io_req_valid=1 覆盖该 entry。
  expected: 重复写活动 entry 属非法输入：父级 FreeList 只分配空闲槽位，源码 XSError 未保留在生成 top；不得作为正常功能反例或覆盖信用。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#合法输入域与父子级接线（上层 FreeList 承接）
  completion: 不构造为正常功能用例；若出现需求须由上层分配合同确认。
  status: out-of-domain
  reason: FC-ALLOC 前提明确不重复写活动 entry，父级 FreeList 保证；重复写是非法输入而非本层功能。
- id: S-RESP-CAPTURE
  requirement: FC-RESP
  stimulus: 请求已完成 uncache.req valid&&ready 握手且 slaveId 已绑定，状态处于 s_resp；总线响应生产者在上升沿驱动 io_uncache_resp_valid=1，io_uncache_resp_bits_data
    取可区分的 64 位数据，io_uncache_resp_bits_nderr/error 遍历 (0,0)/(0,1)/(1,0)/(1,1) 四种组合；redirect.valid=0。
  expected: 首次响应（respAccept=0）在采样沿锁存 data、nderr、error；下一拍状态进入 s_wakeup（非取消路径），data 由数据输出端口反映，nderr/error 在后续 Out 的 exceptionVec_5/_19
    与 exception 端口反映；四种错误组合各自保持原值。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-RESP/CK-RESP（inferred；响应协议与错误位语义待独立规格确认）
  completion: 每种错误组合在响应沿后 1 拍核对状态与后续 data/error 输出；四种组合全部比较后结束。
  status: active
- id: S-RESP-DUP
  requirement: FC-RESP
  stimulus: 第一笔响应已被接受（respAccept=1）且事务处于 s_wakeup 或 s_wait 未释放；总线响应生产者再次驱动 io_uncache_resp_valid=1，携带不同 data 与相反 nderr/error
    组合；该重复响应属端口防御路径（合法总线合同每请求至多一次响应）。
  expected: respAccept=1 屏蔽重复响应数据/错误更新：后续 Out/exception 仍反映第一次接受的值，不产生额外 wakeup/Out 完成。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-RESP（inferred；单次接受与合法响应协议）
  completion: 重复响应沿后核对 data/error 未被改写且无额外完成输出；注明该场景为防御边界，不代表合法总线会重复响应。
  status: active
- id: S-RESP-CANCEL
  requirement: FC-RESP
  stimulus: 请求处于 s_resp 等待响应（已绑 slaveId）；路径一：响应到达同拍以同指针 level=1 redirect 命中（needFlush 同拍）；路径二：先以同指针 level=1 redirect 命中且 resp_valid=0（登记
    needFlushReg），随后撤销 redirect 并等待一拍，再送响应。
  expected: 两条路径在响应到达沿均 flush 回 s_idle 而不进入 s_wakeup：allocated/slaveId.valid 清 0，不产生 wakeup/Out/exception 完成输出；被取消响应虽可能更新数据/错误寄存器但无完成输出；路径二在命中登记后、响应到达前保持
    occupied 且不提前释放。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-RESP/FC-FLUSH（inferred；命中采用同指针 level=1 项，年龄边界待 RobPtr/Redirect 定义确认）
  completion: 路径一在响应+redirect 同拍沿后 1 拍、路径二在登记 needFlushReg 并收到响应后 1 拍分别核对 allocated=0、wakeup/Out/exception 全 0；确认登记后响应前 allocated
    仍为 1。
  status: active
- id: S-WAKE-NC
  requirement: FC-WAKE
  stimulus: NC 请求（io_req_bits_nc=1、mmio=0）完成总线请求握手并在 s_resp 收到合法响应（redirect.valid=0）；响应采样沿后观察 s_wakeup 输出，wakeup 无 ready 端口（本
    top 恒接收）。
  expected: 响应沿后一拍 ncWakeup.valid=1、mmioWakeup.valid=0，bits_flag/value 等于保存请求的 lqIdx；wakeup 为单周期脉冲，下一沿进入 s_wait 且 wakeup 撤回。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-WAKE/CK-WAKE 与 OBS-WAKE-READY（inferred；ID0 无 wakeup 背压）
  completion: 在 s_wakeup 拍核对 valid 类型互斥与 lqIdx，下一拍核对撤回并进入 s_wait；有限窗口内未出现即失败。
  status: active
- id: S-WAKE-MMIO
  requirement: FC-WAKE
  stimulus: MMIO 请求（io_req_bits_mmio=1、nc=0）完成总线请求握手并在 s_resp 收到合法响应（redirect.valid=0）；响应采样沿后观察 s_wakeup 输出。
  expected: 响应沿后一拍 mmioWakeup.valid=1、ncWakeup.valid=0，bits_flag/value 等于保存请求的 lqIdx；wakeup 单周期脉冲，下一沿进入 s_wait 且 wakeup 撤回。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-WAKE/CK-WAKE 与 OBS-WAKE-READY（inferred）
  completion: 在 s_wakeup 拍核对 valid 类型互斥与 lqIdx，下一拍核对撤回并进入 s_wait。
  status: active
- id: S-WAKE-CANCEL
  requirement: FC-WAKE
  stimulus: 事务在 s_resp 收到合法响应进入 s_wakeup；在 s_wakeup 拍驱动同指针 level=1 redirect 命中，覆盖 NC 与 MMIO 两类型。
  expected: wakeup valid 仅受 ~needFlushReg 门控，同拍 needFlush 不屏蔽当拍对应类型 wakeup 与 lqIdx；但 s_wakeup 遇 needFlush 时下一拍 flush 回 s_idle，allocated/slaveId.valid
    清 0，无 Out/exception 完成输出。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-WAKE/FC-FLUSH（inferred；命中采用同指针 level=1 项，年龄边界待 RobPtr/Redirect 定义确认）
  completion: 在 s_wakeup 同拍 redirect 沿核对当拍对应 wakeup valid/lqIdx 与另一类型为 0，下一拍核对回 idle 且无 Out/exception。
  status: active
- id: S-OUT-NC
  requirement: FC-OUT
  stimulus: NC 请求已完成请求握手与合法响应并处于 s_wait；消费侧先驱动 io_ncOut_ready=0 持续短/长背压（1~2 拍及 >=4 拍），随后驱动 io_ncOut_ready=1 形成上升沿握手；同拍 mmioOut.ready
    可任意，redirect.valid=0。
  expected: s_wait 中 req.nc=1 时 ncOut.valid=1、mmioOut.valid=0；valid 与 payload（data、paddr、lqIdx、exceptionVec_5/_19）在背压期间逐拍保持；ready=1
    握手沿后一拍回 s_idle，valid 与 allocated、slaveId.valid 清 0。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-OUT/CK-OUT（inferred；LDU 消费合同待上层确认）
  completion: 背压期间逐拍核对 valid/payload；握手后 1 拍核对释放；有限窗口内未握手即失败。
  status: active
- id: S-OUT-MMIO
  requirement: FC-OUT
  stimulus: MMIO 请求已完成请求握手与合法响应并处于 s_wait；消费侧先驱动 io_mmioOut_ready=0 持续短/长背压，随后驱动 io_mmioOut_ready=1 形成上升沿握手；观察 mmioOut 与 mmioRawData.lqData，redirect.valid=0。
  expected: s_wait 中 req.nc=0 时 mmioOut.valid=1、ncOut.valid=0；valid 与 payload（debug_paddr、lqIdx、exceptionVec_5/_19）保持，数据从
    mmioRawData.lqData 读取且等于响应 data；握手沿后一拍释放并清 allocated/slaveId.valid。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-OUT/CK-OUT 与 OBS-MMIO-DATA/MMIO-PADDR（inferred）
  completion: 背压期间逐拍核对 valid/payload；握手后 1 拍核对释放；有限窗口内未握手即失败。
  status: active
- id: S-OUT-MMIOSELECT
  requirement: FC-OUT
  stimulus: 分别运行 NC 与 MMIO 两笔事务，覆盖 idle、s_req、s_resp、s_wakeup、s_wait 各阶段，逐拍观察 io_mmioSelect；请求方不在事务期间改写类型字段。
  expected: io_mmioSelect=(state!=0)&&req_mmio：idle 恒 0；MMIO 非 idle 全阶段为 1；NC 非 idle 全阶段为 0；释放回 idle 后回到 0。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-OUT（inferred；mmioSelect 语义）
  completion: 在 idle/NC/MMIO 各阶段逐拍核对 mmioSelect，并确认释放后为 0。
  status: active
- id: S-OUT-CANCEL
  requirement: FC-OUT
  stimulus: 事务处于 s_wait；在 s_wait 拍驱动同指针 level=1 redirect 命中，分别令对应消费侧 ready=0 与 =1（覆盖 NC/MMIO）。
  expected: s_wait 中 needFlush 不屏蔽当拍 Out valid 与 payload；ready=0 时下一拍回 idle 且不产生 exception；ready=1 同拍 writeback 与 flush 并存时消费仍可见、下一拍
    exception.valid=1 且报告原请求元信息与响应错误，随后撤回。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-OUT/FC-FLUSH（inferred；命中采用同指针 level=1 项，年龄边界待 RobPtr/Redirect 定义确认）
  completion: 在 s_wait 同拍 redirect 沿核对当拍 Out valid/payload，下一拍按 ready=0/1 分别核对 idle 无 exception 或一拍 exception 报告并撤回。
  status: active
- id: S-EXC-REPORT
  requirement: FC-EXC
  stimulus: 一笔合法请求经完整流程在 s_wait 由消费侧 ready=1 形成真实 writeback 握手；请求携带可区分的 8 个输入异常位与 robIdx/fullva/gpaddr/isHyper/isForVSnonLeafPTE，响应覆盖
    nderr/error 四组合；观察 writeback 沿后两拍 exception.valid 与字段。
  expected: writeback 采样沿后一拍 io_exception_valid=1，锁存原请求元信息与两个错误位（bit5=nderr、bit19=derr），无错误也报告；再下一拍 exception.valid=0（单周期）。异常位编号语义与子集完整性待外部定义确认。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-EXC/CK-EXC（inferred；ExceptionNO/LduCfg 定义缺失，位编号名称为推断）
  completion: 每次真实 writeback 后 1 拍核对 exception.valid 与全部导出字段，再下一拍核对撤回；四种错误组合与无错误均比较。
  status: active
- id: S-EXC-SUBSET
  requirement: FC-EXC
  stimulus: 父级异常汇聚按 FuConfig.LduCfg 的 selectByFu 选位读取 exception 输出；需要确认 top 导出的 10 位子集是否覆盖父级所需全部异常位。
  expected: 需提供 FuConfig.LduCfg 选位掩码与 ExceptionNO 编号定义，才能确认 {23,21,19,15,13,7,6,5,4,3} 子集完整性及 bit5/bit19 名称映射；当前不能独立判定。
  oracle: 缺少 FuConfig.LduCfg/ExceptionNO 定义；ut_project/docs/spec/design/UncacheEntry.md#OBS-EXC-VEC 标记为未证明
  completion: 取得定义后核对选位掩码与导出位集合，缺位需补导出或记录为父级承接缺口。
  status: deferred
  reason: 缺少 FuConfig.LduCfg 与 ExceptionNO 定义，无法确认异常向量导出子集完整覆盖父级 selectByFu 选位。
- id: S-FLUSH-NO-REDIRECT
  requirement: FC-FLUSH
  stimulus: 合法 MMIO/NC 请求完整经过 s_idle->s_req->s_resp->s_wakeup->s_wait 并消费；全程 redirect.valid=0，其他输入按正常握手驱动。
  expected: 无 redirect 时不产生 needFlush/needFlushReg，各阶段状态按正常流程推进并完成一次，allocated/req.valid/wakeup/Out/exception 时序不被取消路径改变。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-FLUSH/FC-OUT（inferred；redirect.valid=0 时 needFlush 必为 0，不依赖年龄语义）
  completion: 在完整事务各阶段核对无取消迹象且最终消费一次、exception 一拍。
  status: active
- id: S-FLUSH-IDLE-NOREQ
  requirement: FC-FLUSH
  stimulus: entry 空闲且 req_valid=0（allocated=0）；在上升沿驱动 redirect.valid=1 并给出合法 RobPtr/Redirect 编码（level、flag/value/isFormer
    变化），其他输入保持空闲。
  expected: needFlush 以 req_valid 为门控，req_valid=0 时任何 redirect 都不改变状态与占用，allocated/slaveId.valid/wakeup/Out/uncache.req.valid/mmioSelect
    均保持无效且无新完成。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-FLUSH（inferred；req_valid 门控不依赖年龄谓词）
  completion: 在 redirect 沿前后各拍核对所有控制有效输出保持 0，状态不产生完成。
  status: active
- id: S-FLUSH-HIT-CANCEL
  requirement: FC-FLUSH
  stimulus: 在 s_idle（等待 pendingPtr）、s_req（等待 ready）、s_resp（等待响应，含先登记 needFlushReg 后再来响应）、s_wakeup、s_wait 各阶段施加同 ROB 指针（flag/value/isFormer
    相同）且 level=1 的 redirect 命中；覆盖 s_req 同拍组合、s_wakeup 同拍可见、s_wait 同拍 writeback+flush 与 needFlushReg 先登记后响应。
  expected: needFlush/needFlushReg 按状态规则触发 flush：清 req_valid/slaveAccept/needFlushReg，下一拍回 s_idle 且除 s_wait 同拍 ready 消费外无旧事务完成输出；s_req
    同拍组合撤 uncache.req.valid；s_wakeup 不屏蔽当拍 wakeup；s_wait 不屏蔽当拍 Out 且 ready=1 时下一拍仍报告 exception。命中采用同指针 level=1 项，其余 ROB 年龄边界仍待定义确认。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-FLUSH/FC-ALLOC/FC-REQ/FC-RESP/FC-WAKE/FC-OUT（inferred；命中采用同指针 level=1
    项，RobPtr/Redirect 独立定义缺失）
  completion: 对每个阶段与同拍组合逐拍核对状态可观察输出、组合输出与取消后无完成义务，并确认命中后下一拍 idle 控制输出全 0（s_wait 同拍 ready=1 保留一拍 exception）。
  status: active
- id: S-FLUSH-MISS-OLDER
  requirement: FC-FLUSH
  stimulus: 在活动事务 s_req 等待 ready 时驱动同指针但 level=0 的 redirect（同 isFormer），以及同 flag 且 req.value < redirect.value（当前请求比 redirect
    更老）的 redirect，分别观察是否被取消。
  expected: 上述不命中边界不置 needFlush：uncache.req.valid 与 payload 保持、allocated 保持 1，redirect 撤销后事务按独立历史正常完成；其余跨环/former-latter 年龄边界仍待
    RobPtr/Redirect 定义确认。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-FLUSH（inferred；覆盖按同指针 level=0 与同 flag value 大小关系的明确不命中项，年龄语义未独立确认）
  completion: 在每个不命中 redirect 有效拍核对 uncache.req.valid=1、payload 与 allocated 不变，撤销后完成事务并核对独立输出。
  status: active
- id: S-RESET-IDLE
  requirement: FC-RESET
  stimulus: entry 空闲（allocated=0、slaveId.valid=0、各 wakeup/Out/uncache.req.valid/mmioSelect=0）；环境异步拉高 io_reset 并保持，期间至少出现一个
    clock 上升沿，随后释放 reset；释放后上游送入一笔合法新请求并走完流程。
  expected: io_reset 拉高瞬间控制可见输出（allocated、slaveId.valid、wakeup/Out、uncache.req.valid、mmioSelect）立即无效；复位期间时钟沿后 exception.valid=0；释放后按
    s_idle 接受新请求并完整完成，不出现旧事务残留。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-RESET/CK-RESET（inferred；复位范围与同步 exception 寄存器行为）
  completion: 异步复位瞬间与复位期间时钟沿后分别核对控制输出与 exception.valid；释放后新请求在有限窗口内完成并结清。
  status: active
- id: S-RESET-INFLIGHT
  requirement: FC-RESET
  stimulus: 分别令事务处于 s_req（等待 ready）、s_resp（等待响应）、s_wakeup、s_wait，且 slaveAccept=1；环境在这些阶段异步拉高 io_reset 并保持至少一个 clock 上升沿后释放；释放后送入一笔新请求完成。
  expected: 异步复位立即清 req_valid、slaveAccept、state=s_idle、nderr、derr、respAccept、needFlushReg 与 pendingPtr_next_r，控制可见输出立即无效；复位期间时钟沿后
    exception.valid=0；旧事务不产生 wakeup/Out/exception 完成输出；释放后新请求按独立历史完整完成。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-RESET/CK-RESET（inferred）
  completion: 各在途阶段复位瞬间核对控制输出立即清零；复位沿后核对 exception.valid；释放后核对新事务完成且无旧事务输出。
  status: active
- id: S-REUSE-MULTI
  requirement: FC-REUSE
  stimulus: 连续执行多轮事务，类型按 NC->MMIO->NC 变化，每轮使用不同的 data、paddr、lqIdx、sid、异常位与 nderr/error 组合，每轮在前一轮消费握手释放后的下一拍送入新合法请求；无 redirect。
  expected: 每轮输出 data/sid/error 与独立请求/响应历史一致；新请求覆盖 req 全部字段并清 nderr/derr/slaveAccept；轮次间不继承旧有效 sid/data/error 或取消状态；无效拍 payload
    不比较。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-REUSE/CK-REUSE（inferred；独立输入历史逐轮计算）
  completion: 逐轮核对保存、响应、wakeup、Out 与 exception 结果并在每轮握手后确认 allocated=0；所有轮次在有限窗口内结清。
  status: active
- id: S-REUSE-IDLE-QUIET
  requirement: FC-REUSE
  stimulus: 事务完成释放后 entry 空闲；连续多拍驱动禁用输入：io_req_valid=0、io_uncache_idResp_valid=0、io_uncache_resp_valid=0、redirect.valid=0，同时翻转无关
    ready（io_uncache_req_ready、io_ncOut_ready、io_mmioOut_ready）；其他输入保持合法默认。
  expected: 空闲拍 io_allocated=0，uncache.req.valid、slaveId.valid、wakeup、Out、exception.valid 均保持 0；无关 ready 翻转不改变占用、状态或产生完成事件。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-REUSE（inferred；空闲无副作用语义）
  completion: 在连续空闲拍逐拍核对控制有效输出为 0 且无新完成；随后可送新请求确认状态机仍可正常启动。
  status: active
- id: S-REUSE-AFTER-RESET
  requirement: FC-REUSE
  stimulus: 完成一笔带非零错误与 sid 的事务后施加异步 reset，复位期间至少一个时钟沿，释放后立即送入不同类型的新请求并走完。
  expected: 新请求不继承旧 sid/error/data/取消状态；allocated/slaveId.valid 等控制位按复位初值重新建立，新事务结果与独立历史一致。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-REUSE/FC-RESET（inferred）
  completion: 复位释放后新请求在有限窗口内完成并核对 data/error/sid 无旧值泄漏。
  status: active
- id: S-REUSE-AFTER-CANCEL
  requirement: FC-REUSE
  stimulus: 一笔活动事务在途时由同指针 level=1 命中 redirect 取消（覆盖 s_req 与 s_resp 阶段），取消后释放 entry，再送入不同类型的新请求并走完。
  expected: 取消后新事务不继承旧 sid/error/data/取消位，且旧事务无完成输出；新事务按独立请求/响应历史完整完成并结清。
  oracle: ut_project/docs/spec/design/UncacheEntry.md#FC-REUSE/FC-FLUSH（inferred；命中采用同指针 level=1 项，年龄边界待 RobPtr/Redirect 定义确认）
  completion: 取消后 1 拍确认 idle 且无旧完成输出，随后新请求在有限窗口内完成并核对 save、id 绑定、Out payload、exception 与释放。
  status: active
```
