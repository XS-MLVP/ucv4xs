# spec_miss_a_buffer 验证规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `SpecMissABuffer` · [来源与回归证据](../../../manifest/spec_miss_a_buffer.json)

当前顶层移除了 io_committed_0、1、2。保留独立的事务模型和三路 notice 比较，实际值来自两槽六个原生 resolveMatches 信号及对应 commit 位。该观测只说明内部匹配，不能证明外部通知或父级路由。每次有效出队均要求新增 echo_isKeyword 为零。

使用 UCV 的原生构建，种子 1，单 worker，选择该 DUT 的全部测试。按物理行汇总原始行及分支计数，门槛 60%，保留分支与翻转原始统计。功能组按原有目标登记。未闭合项保留，资产验收不代表硬件签核。

### 本次 UCV 回归范围

本次保留前次交付摘要中的 85 个用例节点，当前完整选择共 102 个，包含环境自检。相对前次摘要增加 17 个节点，其中包括预置工程已有的增量。原始行命中 72/74（97.30%），未排除生成封装。功能覆盖率为 100.00%。用例统计为 102 PASS。

新增 `test_pma_configured_high_pa_through_both_slots`。在假定 PMP/PMA 已允许可缓存访问且 Sv48 页表映射合法的条件下，让数据读和取指的 PA[47:43] 在 10000 与 01111 之间交替，检查两槽背压保持、出队顺序、身份和完整载荷。该叶级用例不执行 CSR 写入，也不证明板级高地址可用。原生任务在旧基线完成的门检与本次工程回归分别记录。

## 历史合同与证据范围（task-000018）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 范围与来源

对象为香山 `dut:l2/spec_miss_a_buffer` 的单切片叶，基线为 `public-292ba8ef6 / DefaultConfig`。沿用[设计主规格](../design/spec_miss_a_buffer.md)的 9 个行为族、20 条要求、23 个检查点，以及[逐行来源映射](../../../manifest/spec_miss_a_buffer.json)对两份启动文档的判定。下文给出工件中的场景与计划。补充包的上游独立约束可以用来构造激励和判据，其来源身份仍沿用设计规格的 inferred。仅由叶实现推断的精确行为保留为候选观察和 gap。正式的执行判定和硬件结论取后续同轮证据。

## 采样、判据与结清

- MissQueue 决定预约和 S2 的结果，由父级向叶入口 `io_enq` 提交 winner 或普通 A，并向三路 `io_resolve` 广播。每个正常时钟上升沿前，驱动稳定后一次采齐入口握手、三路决定与 `io_committed`、目标 `io_deq` 握手和有效载荷。入口 valid 与 ready 同为 1 的 **N 沿**才建立本地身份，只有该沿锁定 speculative、committed、owner 和预约 ID。决定无 ready，以每路 valid 限定 ID 与 commit；**N+1 沿**采样实收候选对应的同 owner/ID 决定。通知取这一周期组合稳定值。
- 以独立驱动计划和可核对的接受事实为输入，每笔事务登记测试侧唯一身份、接受沿、逻辑年龄、来源切片、全部 payload 与预约键。有效输入字段还须与事先的组包预期核对，错误驱动不能因此变成 golden。目标 ready 由消费者安排，实际接受沿必须同时看到 `io_deq_valid && io_deq_ready`。每个出口 valid 高的快照比较与该身份相关的十字段；valid 低时数据不参与比较。
- 授权判据由已接受前史和独立 S2 条件算出。测试账在当前快照前确定应观察的本地通知和已有义务，观察之后才登记握手结果。合法撤销有独立终态依据，并检查撤销身份在恢复和排空窗口均无有效交付。获授权或初始合资格项只由一次真实目标握手结清；随后继续比较额外 valid 或接受。候选旁路、保持、年龄选择和容量时序用同一快照比对，分别留存候选性质和可裁定的事务后果。有限收尾窗用于识别未结清义务和多发，系统公平性及进度上界见 `OPEN-WAIT-01`。
- `matched` 和 `pending` 未导出。本地身份的待决性根据实际实收和已知决定历史推定。提交位为零可能对应撤销或无命中，不能据此计匹配数。四片匹配、原请求方 A 和回程消费需分别取有身份绑定的集成观察。

## 判据来源与区分性组合

以下补充包文件均位于 `operator_inputs/specmiss-owner-resolve-20261224/`。候选分配、组包及父级路由沿用锁定基线。普通 A 对照限于有现有来源依据且合法的请求，如合法的普通装载 AcquireBlock 与其 DCache 权限、地址、source 前史，见 `MissQueue.scala:302–341`。其余普通字段域由 `OPEN-CONTRACT-01` 承接。

| 历史与判据 | 区分性样本与可见错误 |
| --- | --- |
| 入口与 winner 取 `MissQueue.scala:1674–1718`、`CustomL1L2Fabric.scala:175–205`。通道由可用 ID 和地址选择，目标切片再由父级路由确定。锁定父级 RTL 777–786 行给出两通道按 address[7] 划分的路径。 | 实际候选实收、输给普通 A、入口受阻三类分开。把 valid 当接受会新增错误的预约决定或虚假的交付义务。不可将任意块、ID、channel 和切片拼成合法历史。 |
| 预约决定取 `SpecMissReservation.scala:102–130`、`MissQueue.scala:1316–1342,1640–1669`。按真实 N 沿接受建立约束，保留 S2 权限和资源前史。 | 固定准确 S2 分配的其余条件，仅翻转 cancel。授权时可令目标停收，撤销时可令目标 ready 高。若仅凭预约即授权，撤销组会出现不该有的指示或有效出口。合法未实收无相应决定。 |
| `Bundles.scala:18–28,119–123`、`BusKeyField.scala:24–29` 和 `CustomL1L2Fabric.scala:137–154` 固定候选形态。锁定父级 RTL 487–500、715–726 行给出跨互连 source 的合法映射。 | 带非零前缀的 8 位 source 与 4 位预约 ID 分开比较；用异 owner、相同数值的 ID 在两个独立合法历史中核对指示，持续保留完整传输号。错误观察或模型分别错换 source、错放 owner 和截断高位。两个有效预约同时使用同 ID 的刺激违反生产者约束。 |
| 跨切片广播及匹配义务见 `CustomL1L2Fabric.scala:188–218`。 | 为远端组保存独立匹配切片在 N 沿的真实接受前提，与本地授权组配对。远端授权可与本地无关项并行；同时存在两个候选时保持预约 ID 不同。若误把有效广播当成本地许可，会在远端组观察到多余位或无关项受影响。 |
| 目标交付取独立输入/决定账、真实握手和相应的输出字段。叶精确算法的出处只用于候选表征。 | 授权后令目标跨决定拍及后续沿停收，撤去决定后恢复。忽略已授权未交付身份、把通知当目标消费、重复交付和撤销后仍交付各有不同的可见错误。双项场景用已授权旧头和新实收候选尾，尾的当拍决定可与头的接受或等待交叉。 |
| 复位设置来自测试计划，旧/新身份在输入侧区分。 | 分别观察边沿间断言稳定点和低复位后首笔接受。选不同数据的旧项和新项，保留任何 stale 观察。复位高时主动入口或旧决定及已交付跨复位项的终态仍需独立规则。 |

定向组合优先覆盖合法 owner 0–2、授权/撤销、有效/无效决定、满或未满前史、目标 ready 和多拍保持。空叶无选择和撤销沿的待决头无选择分别采样。可达的不同 Grow、预约 ID 及 alias/vaddr/hint 通过绑定后的定向代表与约束抽样覆盖。每个候选都按固定 size=6 校验，并检查地址及虚址粒度。预约 ID 的 0/15 只有在真实空闲选择及当前配置允许时作为端点用例，未证时记录缺口。宽字段采用独立可辨的合法取值，保留地址与 alias 的派生关系。全笛卡尔积会包含非法组合，也不会自动检查年龄、取消或生命周期等时序义务。随机实现时按合法前史、种子与真正到达的组合复核，不能把抽样结论外推至未经比较的历史。

## 基础事务 API 与定向验证输入

测试通过 `SpecMissEnvironment.cycle` 呈现 `Offer(uid, enq)`，并为同一个沿指定目标 `ready`、三路 S2 事实和原本无效的 resolve 槽。构造器要求完整且类型准确的字段，额外字段报错。十个 payload 字段按端口位宽约束，两个单比特标志用布尔值。候选需满足 AcquireBlock 编码、块粒度、正常请求来源、互补标记和合法 owner。按双通道地址选择的生产者历史，`DCacheWrapper.scala:397–409` 以地址位 6 选通道，父级用地址位 7 与该通道选切片并加上完整 TL source 前缀。用例仍需给出可用 MSHR、Grow 权限及 alias、虚址和 hint 的具体前史。普通 A 全域继续由 `OPEN-CONTRACT-01` 承接。

`EdgeResult.sample` 是同一沿的有效入口、三路决定与指示、有效出口和两侧 ready 快照。`accepted` 只记录本地入口握手。候选获选的 `Offer` 要求该沿实收。对入口受阻的同址候选，以无 winner 标记呈现 payload，提供同沿本地 `RoutedCandidate`，并预期不实收。候选输仲裁时，提供未实收候选前史和地址不同且实际握手的普通 A。持续提供的 UID 和十字段保持到实收，受阻候选可按原 UID 和预约键转为有效 winner。未实收且未承诺持续的 UID 可 `withdraw`，终态为 `withdrawn`。已接受或终结的 UID 再呈现会在驱动前报错，已终结 UID 继续保留供对账。

候选在 N 实收后，N+1 必须提供对应 owner 的 `S2Allocation`。S2 查询的物理字节地址按 64B 块与预约对照，块内偏移不影响匹配。S2 的 ID、物理块或 alias 不符，或者授权条件不成立时，仍广播原预约键的有效撤销。远端广播需提供 `RemoteAccept`，标明远端真实证据或明确的生产者模型前史，记录 N 沿、另一切片、通道、互异的 owner/ID 和物理块。同一生产者输入通道每沿只接受一笔。叶级观察不包含 `matched` 或 `pending`。本地通知与目标结清分别检查。有效出口一出现即比较十字段，只有真实目标握手更新 `delivered`，授权时受阻的项保持为 `eligible`。撤销沿将该 UID 标为 `cancelled`，后续恢复和排空窗口检查该项没有交付。

`reset` 隔离复位沿及解除后的空闲沿，未结清本地 UID 记录为 `reset-discarded`。跨复位的集成保证仍见 `OPEN-RESET-01`。 `finish` 对待接受和待消解的历史报出未结清义务。在给定窗口内只对已获资格项开放目标 ready，额外观察晚到和多余的输出。窗口上界属于测试预算，系统进度仍见 `OPEN-WAIT-01`。在时钟推进前拒绝的参数、重复发射或无前史决定允许在同一逻辑沿更正并重试。已经执行的采样或比较发生错误时，环境保留首错并停止后续推进。

| 最小后续对照 | 预置输入和独立期望 | 场景 |
| --- | --- | --- |
| 普通装载 | 单独的空叶前史。建模普通 load miss 为非全覆盖写、Grow=NtoT，令空闲 MSHR ID 为 3、paddr 为 `0x80000100`、字节 vaddr 为 `0x100`、alias 为 0，且未限制 load prefetch。按 `MissQueue.scala:302–341` 与父级 source 映射，事先写定 payload `(6,1,6,0x43,0x80000100,2,0,4,true,false)`，普通入口元数据为 `(0,1,0,0)`。受理仅一笔，三路无决定和通知，目标恢复后完整交付恰一次。 | `S-WINNER`、`S-HEAD` |
| 本地候选授权或撤销 | 独立的空叶前史。用同一组 payload、owner 1 和可用预约 ID 3 建模无冲突候选，N 应实收。准备准确 S2 分配，只切换 cancel。N+1 应使用槽 1 的 ID 3。授权通知为 `(false,true,false)`，目标停收时没有交付。恢复后目标恰收原 payload，source 仍为 `0x43`。撤销时目标 ready 高也没有该项有效出口或通知，结清 UID 为 `cancelled`。 | `S-IDENTITY`、`S-PRODUCER-RESOLVE`、`S-RESOLVE`、`S-COMMIT-BACKPRESSURE` |
| 合法远端广播 | 独立的 N 沿前史建模 owner 2、可用 ID 7、paddr `0x800002C0`，于通道 1 的切片 3 实收。本地可同时从通道 0 实收上组候选。两笔地址、owner 和 ID 均不同。N+1 两路同拍有效授权时仅本地 owner 1 有通知。目标恢复后只交付本地身份。把远端改成同拍同通道实收的输入应在时钟前拒绝。 | `S-CROSS-SLICE`、`S-COMMIT-NOTIFY` |
| API 准入负对照 | 由单个合法样本分别去掉必需字段、加未知字段、越位宽、把 source 截成预约 ID，或在无实收前史时送 S2、重复送出已经实收的 UID。预期由构造器或沿前检查拒绝，再在原沿提供相应的合法输入并对账。 | `S-CANDIDATE-PAYLOAD`、`S-IDENTITY`、`S-PRODUCER-RESOLVE` |

这些对照中远端实收及 MSHR 资源状态来自独立的输入历史。父级真实仲裁、四切片唯一性和回程消费另需有身份绑定的集成轨迹。

### 受控普通 A 补测

- `tests/test_native_coverage.py::test_clean_flush_after_release_ack` 采用 `operator_inputs/specmiss-cmo-279-20261224/` 中锁定的 MissQueue、TileLink 编码、父级连线及 clean-diff、flush-diff 实收绑定。建模同址 AcquireBlock、T 授权和写入、ReleaseData、ReleaseAck 以及后续 CBOAck/LSQ 结清。按两个父级节点观察到的具体填充值构造 Clean/Flush，逐一检查当轮叶的普通标记、实际接受、停收期十字段和一次有效交付。补测 `test_clean_flush_tail_after_independent_fetch` 另用独立 L1I MSHR 和异块可执行映射，让已接受的 Get 等待后再送普通 DCache A，核对尾项迁移。两种普通 A producer 依序发射，CMO 仅在已有一项时作为尾项呈现。CBOInval、其他填充值、满队列入口 CMO 和真实父级组合仍需独立输入或集成轨迹。
- `tests/test_native_coverage.py::test_cacheable_ddr_bits_and_distinct_clients` 依 `operator_inputs/ordinary-a-pma-scope-20261224/` 的 SoC、PMA、ICacheMshr、XSTile 及 Fabric 组包约束，面向受控可缓存 DDR `[0x80000000, 0x80000000000)`。独立给出可读数据块或可执行指令块的许可、空闲 MSHR 和物理块的切片，使用明确对齐、同片不同块、不同 source 的普通 DCache AcquireBlock 和 ICache Get。PA24–42 逐位变更，其中 PA31 使用 4 GiB 以上的两个块作单比特对照。另含同片低地址差与上界页。交换发射顺序及客户和块的配对，每笔按实收、停收期间有效十字段、迁移后实际交付和排空对账。源身份错误和 PA42 缺失由隔离的实采字段变异对照检查。地址授权是叶侧刺激前提，翻译、PMP/PMA 动态配置、系统路由及软件访问需要系统证据。该 DDR 子域内 PA47:43 恒零，全域适用性继续开放。


## 行为族与结果域

表中的主规格检查点均与下方矩阵相连。planned 表示待实现或执行的观察与比较，gap 表示所列义务仍缺证据，na 表示该观察在该类上不适用，out-of-domain 记录隔离诊断。适用结果域取各行为族的接口责任。

| 行为族 | 检查点 | 类别与结果 |
| --- | --- | --- |
| `G-ADMISSION` | `C-CANDIDATE-ACCEPT`、`C-WINNER`、`C-ENQUEUE`、`C-INPUT-STABILITY`、`C-OPEN-PARENT-01`、`C-OPEN-INTENT-01` | 真实接受、输仲裁、入口受阻及受控持续驱动见 `S-CANDIDATE-ACCEPT`、`S-WINNER`、`S-ENQUEUE`、`S-INPUT-STABILITY`。精确容量和实际父级保持另有 gap；未实收元数据无 winner 资格。 |
| `G-PAYLOAD` | `C-CANDIDATE-PAYLOAD`、`C-IDENTITY`、`C-OPEN-CONTRACT-01` | 合法十字段及身份、source 可辨对照见 `S-CANDIDATE-PAYLOAD`、`S-IDENTITY`。普通 A 完整域由 `S-OPEN-CONTRACT` 承接。 |
| `G-RESOLUTION` | `C-PRODUCER-RESOLVE`、`C-RESOLVE`、`C-RESOLVE-DIAGNOSTIC`，共用 `C-IDENTITY`、`C-OPEN-CONTRACT-01` | 一拍授权、撤销、无实收及同沿新实收见 `S-PRODUCER-RESOLVE`、`S-RESOLVE`。重复、非法标记、孤立错键和早迟到见 `S-RESOLVE-DIAGNOSTIC`。 |
| `G-DISTRIBUTION` | `C-CROSS-SLICE`，共用 `C-RESOLVE`、`C-OPEN-PARENT-01` | 本地命中、合法远端本地无命中和不同预约同拍广播见 `S-CROSS-SLICE`；全体唯一性及复用由 `S-OPEN-PARENT` 承接。 |
| `G-DELIVERY` | `C-HEAD`、`C-COMMIT-BYPASS`、`C-WAIT-LOCAL`、`C-OPEN-WAIT-01`，共用 `C-OPEN-INTENT-01` | 入口满的等待在 `S-ENQUEUE`；空/待决无选择、目标背压与恢复在 `S-HEAD`、`S-COMMIT-BACKPRESSURE`。长期待决压住合资格尾的探测出域，见 `S-WAIT-TAIL-DIAGNOSTIC`。精确时序及系统等待仍有 gap。 |
| `G-NOTICE` | `C-COMMIT-NOTIFY`、`C-OPEN-NOTICE-01`，共用 `C-CROSS-SLICE` | 组合指示、三路高低、有通知但目标停收见 `S-COMMIT-NOTIFY`。父级 OR 与原请求方真实消费仍见 `S-OPEN-NOTICE`；以通知作消费不适用。 |
| `G-COMPACTION` | `C-COMPACT`，共用 `C-ENQUEUE`、`C-OPEN-INTENT-01` | 旧头交付或等待、候选尾授权或撤销、实际同沿新收见 `S-COMPACT`。精确并发优先级仍为 gap。 |
| `G-RESET` | `C-RESET`、`C-OPEN-RESET-01` | 空、已授权、含待决项的本地复位方案见 `S-RESET-LOCAL`，跨复位终态与接口时序由 `S-OPEN-RESET` 承接。 |
| `G-RETURN` | `C-OPEN-RESPONSE-01` | 正常返回、错误返回及最终消费需集成轨迹，由 `S-OPEN-RESPONSE` 承接。 |

## 覆盖、执行与残余

后续在事务环境及 coverage/tests 自检中核对行为族、检查点、场景、适用结果域、实际收集节点和有比较的采样。用例通过事务/agent 入口连接 driver、monitor 和独立 checker；节点的场景标记只建立追溯。正对照走真实 DUT，误用预约键、转错通知位、仅 valid 入账、早结清、丢失或重复交付等单错误走相同判据的自检，作为设施证据。覆盖记录区分真正触达、字段检查、独立 oracle 和结清；未确认字段模式、生产到达性、未实现比较及出域诊断保留原处置，后续新增或调整须同步矩阵，保留真实 FAIL、ERROR、UNCERTAIN。

所有稳定开放项分别保留 `OPEN-CONTRACT-01`、`OPEN-INTENT-01`、`OPEN-PARENT-01`、`OPEN-NOTICE-01`、`OPEN-RESPONSE-01`、`OPEN-WAIT-01`、`OPEN-RESET-01` 及 `OPEN-EXEC-01`。前七项的负责人及关闭条件见矩阵；`OPEN-EXEC-01` 由 UT 后续阶段绑定真实构建和运行回执、检查器对照、功能及原生覆盖、逐场景实际结清和必要证明。原生 line 99%、branch 99%、toggle 90%，正权重功能覆盖组、点和交叉默认各 100%，沿用 `COVERAGE-POLICY.json`。后续分别记录报告交付和硬件验收状态。


```yaml
kind: verification
dut: spec_miss_a_buffer
behavior_matrix:
- scenario: S-CANDIDATE-ACCEPT
  outcome: 候选获选并实际接受
  status: planned
- scenario: S-CANDIDATE-ACCEPT
  outcome: 输仲裁且只接受普通 A
  status: planned
- scenario: S-CANDIDATE-ACCEPT
  outcome: 受阻未获 ready 时无该次预约决定
  status: planned
- scenario: S-CANDIDATE-ACCEPT
  outcome: 真实父级仲裁和 candidate.fire 到叶实际握手
  status: gap
  reason: 集成负责人提供两端同沿轨迹。叶口代驱只消费给定前史。
- scenario: S-WINNER
  outcome: 三个 owner 的有效 winner
  status: planned
- scenario: S-WINNER
  outcome: 无 winner 的普通项
  status: planned
- scenario: S-WINNER
  outcome: 受阻尝试无有效接受
  status: planned
- scenario: S-CANDIDATE-PAYLOAD
  outcome: 合法候选十字段交付
  status: planned
- scenario: S-CANDIDATE-PAYLOAD
  outcome: 停收后的完整数据
  status: planned
- scenario: S-CANDIDATE-PAYLOAD
  outcome: 普通 A 任意字段极值、全零全一和 corrupt=1
  status: gap
  reason: 接口负责人需要提供普通 A 的对应编码及错误合同，候选域无法覆盖。见 S-OPEN-CONTRACT。
- scenario: S-IDENTITY
  outcome: 两段合法同 ID 异 owner 历史
  status: planned
- scenario: S-IDENTITY
  outcome: 非零前缀的完整 source 转发
  status: planned
- scenario: S-IDENTITY
  outcome: 身份和位宽错误对照
  status: planned
- scenario: S-IDENTITY
  outcome: 同一系统跨世代复用与旧决定隔离
  status: gap
  reason: 集成负责人提供旧请求退休、ID 真实恢复可用和再次分配的连续轨迹，两个独立合法前史不关闭该缺口。
- scenario: S-PRODUCER-RESOLVE
  outcome: 实收后一拍授权
  status: planned
- scenario: S-PRODUCER-RESOLVE
  outcome: 实收后一拍有效撤销
  status: planned
- scenario: S-PRODUCER-RESOLVE
  outcome: 未实收无该次决定
  status: planned
- scenario: S-PRODUCER-RESOLVE
  outcome: 真实 MissQueue 分配和决定因果
  status: gap
  reason: 集成负责人补 candidate.fire、S2 身份与准入和实际三路决定共同采样，叶代驱只核对消费。
- scenario: S-RESOLVE
  outcome: 拍前同键待决项授权
  status: planned
- scenario: S-RESOLVE
  outcome: 同键撤销且 target ready 高时无选择
  status: planned
- scenario: S-RESOLVE
  outcome: 撤销与可辨新项同沿接受
  status: planned
- scenario: S-RESOLVE
  outcome: 无效决定不改变资格
  status: planned
- scenario: S-CROSS-SLICE
  outcome: 本地命中的授权
  status: planned
- scenario: S-CROSS-SLICE
  outcome: 有其他切片合法接受时本地无命中
  status: planned
- scenario: S-CROSS-SLICE
  outcome: 本地和远端不同预约同拍消解
  status: planned
- scenario: S-CROSS-SLICE
  outcome: 四切片动态匹配恰一、提交至多一及按 owner 汇聚
  status: gap
  reason: 集成负责人补同拍 matched 或能判定各片匹配的完整实收/消解/生存轨迹。撤销也须可数命中，不能由通知位反推。
- scenario: S-ENQUEUE
  outcome: 空与单项前史的实际接受
  status: planned
- scenario: S-ENQUEUE
  outcome: 受阻未增账与随后一次接受
  status: planned
- scenario: S-ENQUEUE
  outcome: 空时无直通、两项容量上界、满拍不补入及释放后精确许可沿
  status: gap
  reason: 设计负责人提供独立条款前，比对候选时序只作表征。保留真实差异及依据不确定性。
- scenario: S-HEAD
  outcome: 空叶或待决撤销头无选择
  status: planned
- scenario: S-HEAD
  outcome: 普通项和已授权项各自交付
  status: planned
- scenario: S-HEAD
  outcome: 目标背压与恢复
  status: planned
- scenario: S-HEAD
  outcome: FIFO 精确选择、valid 连续保持与并发例外
  status: gap
  reason: 设计负责人提供独立合同，当前采连续有效快照。
- scenario: S-HEAD
  outcome: 合资格尾被长期待决头阻塞
  status: gap
  reason: 正常下一拍消解规则下无此历史，需可达证据或异常合同，见 S-WAIT-TAIL-DIAGNOSTIC。
- scenario: S-COMMIT-BACKPRESSURE
  outcome: 撤去提交决定后跨背压恢复恰一次交付
  status: planned
- scenario: S-COMMIT-BACKPRESSURE
  outcome: 目标持续 ready 的授权交付
  status: planned
- scenario: S-COMMIT-BACKPRESSURE
  outcome: 单独存量头提交当拍必须有效并握手
  status: gap
  reason: 设计负责人需确认即时放行；N+1 ready 高和低的成对快照用于候选表征。
- scenario: S-COMMIT-BACKPRESSURE
  outcome: 跨受阻沿的有效连续性
  status: gap
  reason: 比较有效快照并记录 valid 连续性。正式判定需独立保持规则。
- scenario: S-COMMIT-NOTIFY
  outcome: 三 owner 的同拍组合指示
  status: planned
- scenario: S-COMMIT-NOTIFY
  outcome: 撤销和远端无对应高位
  status: planned
- scenario: S-COMMIT-NOTIFY
  outcome: 背压下有指示且无目标接受
  status: planned
- scenario: S-COMMIT-NOTIFY
  outcome: 撤去决定后无额外指示
  status: planned
- scenario: S-COMPACT
  outcome: 头接受且尾授权
  status: planned
- scenario: S-COMPACT
  outcome: 头接受且尾撤销
  status: planned
- scenario: S-COMPACT
  outcome: 头继续受阻时尾撤销或授权
  status: planned
- scenario: S-COMPACT
  outcome: 单项释放和新项实际同沿实收
  status: planned
- scenario: S-COMPACT
  outcome: 精确并发优先级与幸存项次序
  status: gap
  reason: 设计负责人提供独立容量和并发顺序条款后裁定候选表征。
- scenario: S-RESET-LOCAL
  outcome: 受控复位后的新项唯一交付
  status: planned
- scenario: S-RESET-LOCAL
  outcome: 空和在途前史的复位观察
  status: planned
- scenario: S-RESET-LOCAL
  outcome: 严格异步传播与复位期间对端的有效义务
  status: gap
  reason: 复位和接口负责人补独立采样及解除条款，见 S-OPEN-RESET。
- scenario: S-INPUT-STABILITY
  outcome: 受控持续驱动的保持和设施负对照
  status: planned
- scenario: S-OPEN-CONTRACT
  outcome: 普通 A 完整域与异常输入
  status: gap
  reason: 缺普通 A 字段、corrupt、保留编码及预约复用许可。承接方为接口负责人。
- scenario: S-OPEN-INTENT
  outcome: 叶容量和时序意图
  status: gap
  reason: 缺容量、满时补入、队头、保持、放行与并发精确策略的独立意图。
- scenario: S-OPEN-PARENT
  outcome: 真实父级入口稳定、四切片及跨世代
  status: gap
  reason: 集成负责人提供正式启动合同及四切片、入口等待和 ID 世代轨迹。S-INPUT-STABILITY 只检声明驱动。
- scenario: S-OPEN-NOTICE
  outcome: 父级汇聚及原请求方 A 消费
  status: gap
  reason: 集成负责人提供实际 ready 驱动、接受时序、去重合同及正反轨迹。
- scenario: S-OPEN-RESPONSE
  outcome: 最终响应和消费
  status: gap
  reason: 缺目标服务、回程、错误及复位条款与观测轨迹。
- scenario: S-OPEN-WAIT
  outcome: 有限等待及进度
  status: gap
  reason: 缺公平条件和最大等待合同。入口和目标停收的安全性由 S-HEAD 与 S-ENQUEUE 承接。
- scenario: S-OPEN-RESET
  outcome: 跨复位事务义务
  status: gap
  reason: 缺跨接口复位规则、旧标签/响应隔离及已交付事务处置证据。
- scenario: S-RESOLVE-DIAGNOSTIC
  outcome: 任意早迟决定、孤立错键、跨代异常、重复和保留编码
  status: out-of-domain
  reason: 一拍消解、每叶每沿单一接受与全局预约 ID 互斥排除此类正常前史；合法远端无命中另见 S-CROSS-SLICE。
- scenario: S-WAIT-TAIL-DIAGNOSTIC
  outcome: 已合资格尾被长期待决头阻挡
  status: out-of-domain
  reason: 故意长期待决违反当前 N+1 约束。合法待决无选择用 S-HEAD 的撤销沿。
- scenario: S-WINNER
  outcome: 受阻未实收项绑定有效 winner
  status: na
  reason: winner 元数据资格为真实入口握手；真实父级受阻义务另见 S-OPEN-PARENT。
- scenario: S-COMMIT-NOTIFY
  outcome: 用叶组合通知完成目标或原请求方接受
  status: na
  reason: 组合通知无握手。两处接受以各自实际 valid/ready 采样沿单独核对。
- scenario: S-IDENTITY
  outcome: 预约 ID 为 0 或 15 的合法分配端点
  status: gap
  reason: 位宽本身不能证明配置下边界可分配。集成负责人或验证侧需按锁定配置及空闲秩建立可核对的边界前史，取得实际接受与决定后再统计。
- scenario: S-RESOLVE-DIAGNOSTIC
  outcome: 单叶同一拍双本地提交指示或同 owner 双命中
  status: out-of-domain
  reason: 每叶每沿最多一项实际接受，正常每项下一拍即决定。同 owner 多匹配另违背唯一性，隔离诊断不替代三路合法覆盖。
- scenario: S-RESET-LOCAL
  outcome: 复位高期间入口 valid 高及空叶旧决定探测
  status: gap
  reason: 复位负责人需确认端口在复位期间的驱动许可及旧决定隔离。未经证实的复位驱动或孤立旧决定仅在隔离诊断中刻画。
scenarios:
- id: S-CANDIDATE-ACCEPT
  requirement: P-CANDIDATE-ACCEPT
  stimulus: 复位低时 MissQueue 为无块冲突的对齐请求选可用 ID，参加合法通道仲裁。N 沿分别安排候选实际获选并在切片 io_enq 握手、候选输给实际握手的可辨普通 A，以及由两项已实收前史建立入口 valid 高且 ready
    低。独立保留选路及接受计划。
  expected: 只有真实入口握手记入叶账。前两种分别实收候选和普通 A，第三种不实收。候选仅 valid 或输仲裁不为此次尝试生成 N+1 决定。无关且有合法前史的决定单独核对。
  oracle: MissQueue.scala 1674–1718、CustomL1L2Fabric.scala 175–205 与独立事务计划。候选 fire 在叶级为外部前史。
  completion: 核对 N 入口身份和 N+1 各路决定，目标恢复后将已接受项逐个真实交付或按合法撤销结清。未接受候选无有效出口。
  status: active
- id: S-WINNER
  requirement: P-WINNER
  stimulus: 父级在复位低时向 io_enq 发送已 fire 且与仲裁输出同 paddr 的获选候选，逐一取 owner 0、1、2。配对实际实收的无 winner 普通 A，并采受阻未实收对照。
  expected: 只在入口握手沿绑定 address 与 (speculative,committed,owner,id)。候选为 (1,0,owner,id)，普通 A 为 (0,1,0,0)。一个叶口每沿至多一项，受阻不锁存 winner。
  oracle: CustomL1L2Fabric.scala 175–205、锁定父级 RTL 1638–1676 行与独立选路前史。叶级核对所驱动的有效元数据及其后果。
  completion: 各 owner 实收后按其合法 N+1 决定结清，普通项由预先区分的目标 A 握手结清。
  status: active
- id: S-CANDIDATE-PAYLOAD
  requirement: P-CANDIDATE-PAYLOAD
  stimulus: MissQueue 给可用预约 ID、paddr、原字节 vaddr、Grow 权限前史、导出的 alias 和 prefetch。父级按合法通道和切片向 io_enq 组包。选不同合法权限样本及含非零 source 前缀、非零
    vaddr、不同块和 hint 的请求，N 实收、N+1 准确授权，至少一组令目标停收再恢复。
  expected: 从原输入和固定编码计算十字段。opcode=6、与权限前史相符的 param、size=6、完整 8 位 source、48 位 64B 对齐 address、reqSource=2、alias 低两位、字节 vaddr[49:6]、needHint、corrupt=0。入口握手与每个有效出口均逐字段比较。
  oracle: CustomL1L2Fabric.scala 137–154、MissQueue.scala 1700–1708、Bundles.scala 18–28/119–123、BusKeyField.scala 24–29 与锁定父级
    RTL 487–500 行。
  completion: 区分 paddr 和 vaddr 粒度，核对全部实收和出口有效快照，目标真实握手恰一次，排空后无额外响应。
  status: active
- id: S-IDENTITY
  requirement: P-IDENTITY
  stimulus: 两段独立合法前史各在 N 沿实际接受候选，分别选不同 owner 和同一数值的可用预约 ID。选可达的非零路由前缀，例如前缀 01 的 source 为 0x40 OR id。N+1 在各自有效 owner 槽呈现同 4
    位 ID 的授权。
  expected: 每组只有对应 owner 同拍指示，按 (owner,4 位 ID) 关联，出口保留完整 8 位 source。同一路径必须区分合格观测与误用完整 source 匹配、裁掉 source 高位或把指示挪到另一 owner
    的单错误变体。
  oracle: MissQueue.scala 1316–1342、CustomL1L2Fabric.scala 137–145、锁定父级 RTL 715–726 行，以及输入侧分立的预约键与传输字段。
  completion: 分别记录两次实际入口、决定沿全三位及各自唯一目标接受。错误变体独立对证。候选 source 低四位与 ID 相同的内部接法在这些合法数据中不可区分。
  status: active
- id: S-PRODUCER-RESOLVE
  requirement: P-PRODUCER-RESOLVE
  stimulus: MissQueue 对实际 N 沿候选接受建立预约。在两组固定有效 SpecMiss 请求、同 owner/ID、同块/alias、可用目标、无拒绝或已有块、无合并、冲突组胜出、无 WBQ/WFI 的前史，只改变 S2
    cancel。父级在 N+1 向对应 io_resolve 槽送有效授权或撤销。
  expected: 独立 S2 条件决定 commit。准确的新分配且未取消为 1，已实收但取消为 0。以实际实收为前提，每次预约只在后一拍消解一次。未实收对照无该次决定，目标 ready 不影响授权。
  oracle: SpecMissReservation.scala 102–130 与 MissQueue.scala 1316–1342/1640–1669；以生产者计划构造决定，actual committed 只用来比较。
  completion: 合对 N 实收和 N+1 的三路决定及本地指示，随后撤去决定。授权身份真实目标交付，撤销身份无有效出口，未实收尝试无新义务。
  status: active
- id: S-RESOLVE
  requirement: P-RESOLVE
  stimulus: 父级在 N 沿让空叶实际接收候选，N+1 对同 owner/ID 送有效授权或撤销。授权组目标停收，撤销组目标 ready 高以观察待决头无选择，另让独立新请求同沿实收。未用的决定槽可给 valid=0 及非零 id/commit。
  expected: 决定作用于拍前已实收的对应身份。撤销无本地提交指示、无有效交付且不影响可辨新实收项，授权保留一项交付义务。valid=0 的载荷不产生资格。
  oracle: 独立入口账，MissQueue.scala 1640–1669 与 CustomL1L2Fabric.scala 188–218。精确叶并发顺序另见 OPEN-INTENT-01。
  completion: 授权项由恢复后的真实目标握手结清，检查整个有效出口序列未见撤销身份。新项实际结清后继续短窗，无多余 valid。
  status: active
- id: S-CROSS-SLICE
  requirement: P-CROSS-SLICE
  stimulus: 同一 owner 两组合法前史分别在 N 实收于本切片和另一切片。为远端组记录 channel、块地址、切片、外部实际接受沿和可用 ID，N+1 由父级广播。远端组本地另有不同身份的普通项。加强组选择同沿实收的本地候选，其
    owner 与 ID 均异于远端，并符合分配和选路约束。
  expected: 本地授权组对应位高，远端决定对应位低且无该身份本地有效交付。无关已实收的本地项字段与次数保持。加强组同拍区别本地命中与远端无命中的不同 owner 槽。
  oracle: CustomL1L2Fabric.scala 188–218、锁定父级 RTL 777–786 行与独立路由、远端接受前史。叶只比较本地后果。
  completion: 决定拍核对全部三位和有效出口，再以本地幸存项唯一真实目标握手、远端身份不出现结清；集成需逐决定另核四片匹配和汇聚。
  status: active
- id: S-ENQUEUE
  requirement: P-ENQUEUE
  stimulus: 父级向复位低的 io_enq 持续呈现可辨合法 A 请求，目标先停收，用真实握手分别建立空、单项、两项，再比较两项且未释放、当拍旧项实际交付、随后请求实收。持续请求只保持 payload，获选元数据在实收时确认。
  expected: 只按实际入口握手增账。未接受尝试无额外交付，有接受记录的身份才可交付。分别记录空首项、两类满前史与释放后接受的握手关系。
  oracle: 独立身份账与输入历史。接受版设计文档 CK-ENQUEUE 仅给候选容量和拍前时序，正式裁定依赖 OPEN-INTENT-01。
  completion: 最终新请求实际实收后停止呈现，旧项和新项按真实目标握手逐一结清。观察空叶有效和拍前满到释放后的 ready 快照。
  status: active
- id: S-HEAD
  requirement: P-HEAD
  stimulus: 分别建立空叶、普通 A 初始合资格与已授权候选的实收前史，以及 N 实收在 N+1 合法撤销的待决头。目标 ready 高时对照空和待决头的无选择，另构造目标停收下的两个可区分项。
  expected: 空与待决撤销组在 ready 高时无实际接受，由账本前史区分。有效出口逐字段核对，背压期间目标零握手，恢复后完整交付。最老选择和精确保持按候选规则同时观察。
  oracle: 独立实收账、MissQueue.scala 1640–1669 的授权前提与输入驱动的 payload。接受版设计文档 CK-HEAD 的队头时序待 OPEN-INTENT-01。
  completion: 逐身份实际握手结清普通项和已授权项。记录有效但未接受与目标无选择的快照，撤销身份在后续隔离窗无有效出口。
  status: active
- id: S-COMMIT-BACKPRESSURE
  requirement: P-COMMIT-BYPASS
  stimulus: 父级在 N 沿向空叶实收候选，N+1 按同 owner/ID 授权。目标分 ready 持续高与 ready 从决定拍开始低且持续至少下一拍两组。只呈现一周期决定，后者在撤去决定后再恢复目标 ready。
  expected: 记录决定拍的组合指示、valid 和有效载荷。停收各沿目标零握手，撤去决定后仍保留原身份交付义务，恢复后唯一目标握手且十字段与实收一致。两组都采具体接受沿。
  oracle: 独立实收账与 MissQueue.scala 1640–1669、CustomL1L2Fabric.scala 200–218 的输入决定和通知条件；叶即时放行及连续有效保持的精确时序待 OPEN-INTENT-01。
  completion: 逐有效拍比较数据。两组都用真实目标握手结清，排除延迟指示、数据损坏、资格丢失、重复接受。测试超时只限执行窗口。
  status: active
- id: S-COMMIT-NOTIFY
  requirement: P-COMMIT-NOTIFY
  stimulus: 对 owner 0、1、2 分别在真实 N 实收后，于 N+1 对应槽送有效授权或撤销，选择目标 ready 高和低对照，加入有远端前史的合法本地无命中。在同一次稳定快照采全三路决定、指示和目标握手。
  expected: 根据有效本地授权的身份给出按同 owner 仅一位高，其余为零。撤销与合法无命中无对应位。组合决定去除后无迟到或重复指示，ready 不改变指示预期。
  oracle: MissQueue.scala 1640–1669、CustomL1L2Fabric.scala 200–218 与独立本地/远端预约前史。
  completion: 三路都取得高低样本。授权项以真实目标握手结清，撤销或远端不产生对应本地交付。原请求方接受由 S-OPEN-NOTICE 承接。
  status: active
- id: S-COMPACT
  requirement: P-COMPACT
  stimulus: 用较早已授权且目标停收的旧头、及刚实收候选尾建立双项前史。尾在 N+1 合法授权或撤销，与旧头当沿目标接受或继续停收配对。用单项前史增加旧头接受且可辨新项实际同沿入队的对照。
  expected: 旧头真实目标握手才结清。授权尾保留交付义务，撤销尾没有后续交付，新项实际接受后建立独立义务。有效数据逐身份核对，并记录幸存项的顺序及资格。精确策略作为候选。
  oracle: 独立接受、取消和交付账及 MissQueue.scala 1640–1669。接受版设计文档 CK-COMPACT 提出候选先后顺序。
  completion: 比较并发沿的入口、提交指示、有效出口与头的真实握手，恢复后逐项排空，无丢失、重复、越头候选或撤销外泄。
  status: active
- id: S-RESET-LOCAL
  requirement: P-RESET
  stimulus: 系统在时钟沿之间断言高有效 reset。先分别构造空、背压已授权单项、两项含刚实收候选。隔离入口和决定，目标停收。等待传播稳定，在受控空闲相位解除后由父级送可辨新项。
  expected: 稳定点记录入口 ready、目标 valid 和三路指示，忽略无效数据。恢复后新项实际接受和唯一交付，检查旧本地身份没有有效出口。精确异步占用清除及恢复时序属于候选。
  oracle: 独立复位事件和新项输入账。接受版设计文档 CK-RESET 和叶 RTL 207–212 行仅用于候选表征。
  completion: 分别取得复位稳定点、解除后首个入口和真实目标接受，在短空窗查旧身份或额外有效响应。
  status: active
- id: S-INPUT-STABILITY
  requirement: OPEN-PARENT-01
  stimulus: 父级代驱选择声明的持续请求模式。用两项实收建立入口受阻，逐拍呈现同一可辨 payload 直至实际握手。输入负对照只在相邻两个受阻沿改变一次 payload，走同一路径的环境检查。
  expected: 比较相邻受阻沿的十字段及实际无接受。受阻期获选元数据无资格约束。故意改变 payload 的对照触发验证设施诊断，不归为 RTL 反例。
  oracle: 独立声明的驱动模式给出保持义务；CustomL1L2Fabric.scala 188–205 约束 winner 的有效域。真实父级持续驱动合同由 S-OPEN-PARENT 承接。
  completion: 同时检查正常保持和单错误的拒绝。合法组以释放后一次真实入口和下游握手结清，诊断组隔离记录。
  status: active
- id: S-OPEN-CONTRACT
  requirement: OPEN-CONTRACT-01
  stimulus: 按待确认的普通 A 许可域由父级呈现权限、opcode/param/size、各地址/属性界值和 corrupt，并构造获准的异常及复用事件。
  expected: 按独立字段规则和异常终态裁定真实入口和有效出口及副作用。
  oracle: 设计主规格 OPEN-CONTRACT-01 与接受版对应开放项。锁定正常候选编码无法推出普通 A 或非法输入语义。
  completion: 接口负责人将版本化合同纳入启动输入后，补足合法边界、异常处置和对照，逐身份对账。
  status: deferred
  reason: 缺普通 A 字段、corrupt、保留编码及预约复用许可。承接方为接口负责人。
- id: S-OPEN-INTENT
  requirement: OPEN-INTENT-01
  stimulus: 用同一实收前史比较满时释放、ready 切换、待决头、头尾并发和可辨新项。
  expected: 按设计条款区分允许时序和错误时序，比较有效数据、实际接受及幸存序列。
  oracle: 接受版设计文档和叶 RTL 只提供候选，等待正式独立规则。
  completion: 设计负责人提供条款后对适用候选补区分性正反例和同轮证据。
  status: deferred
  reason: 缺容量、满时补入、队头、保持、放行与并发精确策略的独立意图。
- id: S-OPEN-PARENT
  requirement: OPEN-PARENT-01
  stimulus: 父级构造四切片的合法多 owner 接受及同拍广播，并加入真实请求源等待、旧预约结清后同 ID 重新分配。逐受阻沿采原请求端及叶入口。
  expected: 按正式父级合同确定四切片唯一性、受阻数据稳定性及世代隔离。有效 winner 只在实际接受时确定。
  oracle: 锁定 CustomL1L2Fabric.scala 188–218 与 MissQueue.scala 1316–1342 的静态约束。实际全链路轨迹和正式保持/复用条款待补。
  completion: 逐路关联真实 candidate.fire、各切片入口、广播、匹配与后果，记录可证的旧终态和 ID 重新可用条件。
  status: deferred
  reason: 集成负责人提供正式启动合同及四切片、入口等待和 ID 世代轨迹。S-INPUT-STABILITY 只检声明驱动。
- id: S-OPEN-NOTICE
  requirement: OPEN-NOTICE-01
  stimulus: 在真实集成中按 owner 组合本地授权、目标停收、源端 A valid 缺席或等待，配对撤销及远端场景。
  expected: 分别核对各切片通知、按 owner OR、原请求方实际 A ready/valid 和各自握手；有通知但原请求方 valid 低时为零接受。
  oracle: CustomL1L2Fabric.scala 211–218 给出静态 OR，真实请求源 ready 驱动及去重规则待独立合同。
  completion: 以集成握手结清原请求方义务，独立记录目标 A 接受及允许的时差和去重。
  status: deferred
  reason: 集成负责人提供实际 ready 驱动、接受时序、去重合同及正反轨迹。
- id: S-OPEN-RESPONSE
  requirement: OPEN-RESPONSE-01
  stimulus: 从实际目标 A 接受的可辨 source 出发，在下游和父级构造正常及错误返回、交错和复位边界。
  expected: 按独立服务和路由合同比较响应产生、归属、错误、父级转发与原请求方实际消费。
  oracle: 叶观察止于目标接受，回程独立规范与绑定尚缺。
  completion: 下游和集成负责人提供合同及配对轨迹，逐身份对账目标接受、返回及最终真实消费。
  status: deferred
  reason: 缺目标服务、回程、错误及复位条款与观测轨迹。
- id: S-OPEN-WAIT
  requirement: OPEN-WAIT-01
  stimulus: 复位低时使生产者候选仲裁等待或已授权目标受阻，再按待确认公平性安排放行。
  expected: 分别计算仲裁和交付等待，按独立适用上界验收。实收后的生产者一拍消解已单列，测试窗仅作收尾。
  oracle: 父级/下游的公平性和持续服务上界待独立材料。
  completion: 父级及目标消费者确认保证后，对接受、决定、ready 与终态分别核对有界义务及必要证明。
  status: deferred
  reason: 缺公平条件和最大等待合同。入口和目标停收的安全性由 S-HEAD 与 S-ENQUEUE 承接。
- id: S-OPEN-RESET
  requirement: OPEN-RESET-01
  stimulus: 系统在待决、已授权、已真实目标接受的历史中跨越复位，随后构造获准的旧决定、旧响应或新 ID 复用。
  expected: 按正式相位和跨代隔离规则逐项比较复位期间对端行为、旧事务终态和复位后新身份。
  oracle: 叶结构无法决定系统复位期间各端义务，缺独立复位及集成协议。
  completion: 复位和集成负责人提供条款及真实轨迹。核对解除相位与旧决定、新接受、已交付身份及回程的实际结清。
  status: deferred
  reason: 缺跨接口复位规则、旧标签/响应隔离及已交付事务处置证据。
- id: S-RESOLVE-DIAGNOSTIC
  requirement: P-RESOLVE
  stimulus: 单独构造无预约的孤立错键、同收沿早到且下一沿前撤除、任意迟到、持续或重复 valid、两笔旧待决同拍决定、非法重复键、owner=3、00/11，或缺合法退休历史的标签重用。
  expected: 对照正常 N+1，记录实际三路指示和有效出口，保留诊断结果及其边界。
  oracle: SpecMissReservation.scala 102–130 与 MissQueue.scala 1316–1342 划定正常域，叶静态线索只供表征。
  completion: 如后续执行，每种探针隔离收尾并保留快照或波形。接口与集成负责人先提供可达性和异常语义，再纳入正式场景。
  status: out-of-domain
  reason: 一拍消解、每叶每沿单一接受与全局预约 ID 互斥排除此类正常前史；合法远端无命中另见 S-CROSS-SLICE。
- id: S-WAIT-TAIL-DIAGNOSTIC
  requirement: P-HEAD
  stimulus: 由端口单独令旧头缺少规定的下一拍决定，安排已授权尾，再令目标 ready 高。
  expected: 记录目标 valid、每拍身份及握手是否越头，仅作候选诊断。
  oracle: SpecMissReservation.scala 102–130 限定正常的待决历史，接受版 CK-WAIT 提出这一观察线索。
  completion: 分离探针和正常对照。如有可达性证据与允许方式再定义功能判据，由设计和集成负责人确认。
  status: out-of-domain
  reason: 故意长期待决违反当前 N+1 约束。合法待决无选择用 S-HEAD 的撤销沿。
```
