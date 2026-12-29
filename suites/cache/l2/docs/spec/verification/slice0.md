# slice0 验证规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `Slice` · [来源与回归证据](../../../manifest/slice0.json)

新增 A 通道 echo_isKeyword 输入。通过当前实例的 SinkA 原生信号检查 valid 和关键字的四种组合及撤销，期望空闲时清零、有效时按输入传递。保留原目录、仲裁、数据和回压场景。此局部检查不能推导跨切片一致性。

使用 UCV 的原生构建，种子 1，单 worker，选择该 DUT 的全部测试。按物理行汇总原始行及分支计数，门槛 60%，保留分支与翻转原始统计。功能组按原有目标登记。未闭合项保留，资产验收不代表硬件签核。

### 本次 UCV 回归范围

本次保留前次交付摘要中的 76 个用例节点，当前完整选择共 77 个，包含环境自检。相对前次摘要增加 1 个节点，其中包括预置工程已有的增量。原始行命中 7271/7518（96.71%），未排除生成封装。功能覆盖率为 35.34%。用例统计为 59 PASS、18 FAIL。

仍有功能目标未闭合，涉及 `slice0.fg-accept`、`slice0.fg-l1-resp`、`slice0.fg-hit-miss`、`slice0.fg-chi-tx`、`slice0.fg-chi-rx`、`slice0.fg-pf-hint-stats`、`slice0.fg-bist`。

当前失败节点中，18 个在旧摘要中也曾失败，0 个为本次新增失败节点。节点重叠不能证明根因相同。保留全部比较和反例，硬件归因待确认。逐例结果见来源清单的 `non_pass` 与 `incremental_review`。

## 历史合同与证据范围（task-40）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 范围与来源

本规格把 `ut_project/docs/spec/design/slice0.md` 的 8 个 FG、22 条 FC、22 个 CK 展开成
可执行场景与 `behavior_matrix`。所有场景与矩阵单元都是待执行的计划，不包含任何本轮
PASS/FAIL；实际运行结果、nodeid 与波形窗口只写入 `docs/reviews/` 或交付报告。

本任务为 `derive` 模式：`UTProject(action="inspect")` 返回 `documents: {}`，启动时只有 87 个
staged RTL 文件和套件脚手架，没有独立接口/协议/微架构合同。设计规格中 22 条 FC 全部是
`inferred` 或 `open`，因此本规格的所有 `oracle` 都是候选来源；`planned` 只说明后续会用
`ut_check` 按该矩阵 `id` 比较候选预期，不把 RTL 推导提升为 `confirmed`。

## 基础 API 实现合同

阶段 9 为后续基础 API 测试提供统一事务入口，并明确四件不同的事：

1. **发出请求**：`emit_a`/`emit_c`/`emit_prefetch`/`emit_rxsnp` 先在公共边界校验字段，
   记录 offered，再由环境把请求交给 Toffee driver；返回 `EmittedTransaction` 时尚未
   声称已被 DUT 接受。
2. **被接受**：`wait_accepted` 等待真实 `valid && ready` 握手，返回带 `accepted_tick` 的
   `AcceptedTransaction`；仅驱动调用返回不替代接受证据。
3. **返回响应**：`wait_response` 在独立的有界周期预算内等待该 UID 的首个完成，返回
   `SampledResponse`。响应分别保存本次 `observed_widths` 与独立 `spec_widths`，不把采样
   裁剪后的宽度写回规格。
4. **结束检查**：`finish` 只结算已授权的尾部活动，并通过账本要求所有 accepted/offered
   义务结清；超时、丢失、重复或错身份响应保持失败，不自动补响应或清债。

`LedgerStatus.responses` 只统计已发出事务的完成响应（当前为 D 或 `prefetch_resp`），
`completed` 按 UID 统计已完成义务；CHI RXDAT/RXRSP 属于输入侧节拍，统一计入独立的
`rx_events`，不得冒充 L1 事务响应。一个原始 D 握手只消耗一笔同源义务；同一请求完成后再
出现新的 `valid && ready` 握手属于额外响应，必须失败。Monitor 捕获期间发现的首个账本错误
由环境暂存并在下一次 `wait_*`/`finish` 调用中抛出，因此真实额外响应归为 `call` FAIL，
而不是延迟到 fixture teardown 才形成 ERROR；清理阶段不覆盖该首错。

公共字段校验同时接受类型化请求或精确字段映射，要求字段集合与绑定端口完全一致；
未知字段、缺失字段、非整数和超出端口位宽的值在进入 driver 与账本前报错，不用默认零
补齐。测试不直接操作物理引脚，也不在用例中额外推进 `Execution`；时序推进和采样仅由
环境负责。

后续基础 API 的最小候选合法事务为 `minimal_a_request()`：A 通道 `opcode=4`、`param=0`、
`size=5`、`source=0x2A`、64B 对齐地址 `0x40`，其余用户位与 `corrupt=0`。其独立判据
`expectation_from_accepted` 只由已接受输入历史与设计规格的 D 端口位宽构造：要求在界内
恰好完成一次，采样快照 `valid=1` 且 `bits_source` 等于被接受请求的 `source`，全部 D
字段的采样宽度与规格宽度一致；缺失/超时/错身份/重复由账本和比较器失败。`opcode`、
`param`、`sink`、`data` 与 `denied/corrupt` 语义尚无独立合同，继续保留为 OPEN，不能从
实际响应反推预期。该最小事务及其判据均为 RTL 推导的 `inferred` 候选，不构成硬件通过。

阶段 28 的定向 `@pytest.mark.api` 用例只把
`S-A-MAP-BASIC` 的基本可调用路径落地为：A 请求被真实 `valid && ready` 接受、观察到一笔
TXREQ、向真实 DUT 注入 `dataID=0/2` 两拍 RXDAT、在 96 拍有界窗内取得该 UID 的首个 D
响应并按输入 source 与声明宽度比较，最后在有限观察窗后闭合。首个 D 响应被采样、独立比较
并记录 `ut_check` 后，用例立即撤销 D ready，再进入 `finish` 与 teardown，使有界尾部观察
不制造第二个握手。该节点额外核对 `responses=1` 且 `rx_events=2`，以区分一次事务完成与
两拍输入数据；它不声称已覆盖完整 `S-A-MAP-BASIC` 中的 A 背压、任务内部地址映射、D 背压或
OPEN 的 D payload 语义，这些内容仍由后续矩阵与 gap 条目承接。

此前在 D ready 持续为高时观察到同一 source 与 payload 在相邻两个上升沿重复握手；由于
`FC-D-RESP` 的独立 D 通道合同仍缺失，该观察只记录为 OPEN/unconfirmed residual，不作为本阶段
的失败信用，也不导出已归因 CASE。

本阶段只提供接口与聚焦的 `selftest/envcheck` 可调用性、字段校验、生命周期分离及正反
比较证据，不运行后续功能场景模板，也不把自检计作 DUT 功能覆盖。

## 参考模型自检合同（阶段 10）

独立模型实现位于 `env/model.py`，比较器位于 `env/checker.py`，公共最小判据位于
`env/transaction.py`；`model.ORACLE_BASIS` 记录依据、配置、身份、单位、粒度、时序和
OPEN 边界。其 expected 只来自输入侧 offered/accepted 历史与端口声明，不读取 DUT actual。
当前 `basis` 保持 `inferred`，因为任务仍处于 `derive` 模式且没有外部 TileLink/CHI 合同。

`tests/test_reference_model.py` 的 `selftest + modelcheck` 用例固定以下判断：

- 手算最小 A 事务 `source=0x2A`：正例 D 完成只要求 `valid=1`、同 source 和完整字段宽度；
  改变 OPEN 字段值仍通过，不把未确认语义升级成过严期望。
- 错误规则对照：故意忽略 source 的“弹最老义务”规则会接受错 source；正确模型必须报
  `M-ENV-D source 43`，公共判据必须报 `M-API-D-IDENTITY`，且原义务保持 outstanding。
- 因果与唯一性：接受早于 offer、完成早于 accept、重复完成均失败；正确完成只消耗一次义务。
- 取消与闭合：未接受的 emission 可取消并闭合账本，但不能据此伪造 D 完成。
- 可观察完整性：声明宽度被裁剪或 source 为未知值时失败。
- fixture 隔离与清理：`conftest.py::reference_model` 受既有
  `runtime_options.ut_reference_model` 开关控制，每例提供空账本，并通过 `finally` 调用
  `SliceReferenceModel.clear()`；clear 幂等，正常或失败 teardown 都不留下 outstanding。

这些节点只验证模型、比较器和事务账本自身的区分性，不运行尚未实现的完整功能模板，也不
构成真实 DUT 功能或覆盖验收。后续原生 `RunToffee(targets=[...])` 的精确 run/nodeid 记录在
阶段日志与 `results/`，不以自检结果替代硬件结论。

## 合法前提、行为等价类与区分点

表按 FC 记录合法前态/历史、合并或拆分依据、能区分正确与错误实现的样本，以及对应矩阵行。
“正确/错误差异”一栏说明反向实现（如错 source 路由、丢拍、重复交付、背压时改写 payload）
会产生的可观察差异；未获独立合同的字段只列候选，不扩大非法激励。

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/nodeid | 状态 |
|---|---|---|---|---|---|
| S-A-MAP-BASIC / S-A-MAP-VARIANTS | 复位释放；A 按 valid/ready 驱动；字段与地址可区分 | 按握手是否发生、背压与字段组合拆分；address[7:6] 单列 gap | 错采样沿会在未握手拍产生响应；错位段/串 source 会使地址或 sourceId 对不上；合法编码域未定 | M-A-*；待模板/实现阶段绑定真实 nodeid | planned + gap |
| S-PF-ARB-PRIO | 复位释放；A/prefetch 分别与同拍有效；pfSource 可区分 | A 优先与合成字段分开；tag 折叠、pfSource 编码单列 gap | 错仲裁会让同拍接受两项或让 prefetch 抢占 A；错合成会污染 A 或 opcode/fromL2pft 不等 | M-PFARB-* | planned + gap |
| S-C-ACCEPT-MULTIBEAT / S-C-RELEASE-BUF | 复位释放；C 多拍按拍送数据与末拍；ready 可背压 | 握手计数、last 边界与 releaseBuf 写入分开；编码/缓冲语义单列 gap | last 错位会提前/延后写入；背压误写或丢拍使写入次数与接受数不符；字节使能语义未定 | M-C-* | planned + gap |
| S-B-PROBE-RESP | 合法 probe 触发（≤4 并发）；B ready 可背压 | 字段、唯一交付与触发/顺序、data 语义分开 | 多认/漏认 grantStatus 会提前或重复 B；错地址/alias 不符合候选构造；data 语义未定 | M-B-* | planned + gap |
| S-D-HIT-RESP / S-D-COMPLETION-BOUNDED | 合法写入建立命中；D ready 可长背压 | 命中字段、背压保持、16 项有界完成分开；字段语义单列 gap | 重复/丢失/错 sink 会在账本对账暴露；背压改写 payload 会破坏稳定性；denied/corrupt 语义未定 | M-D-* | planned + gap |
| S-E-GRANT-ACK | 已有需 GrantAck 的 D 响应；E 按 sink 驱动 | 无新 D 响应、对应槽释放与高 4 位/异常规则分开 | 把 E 当新响应产生额外 D 或误清其他 sink；内部 inflightGrant 不可直接导出 | M-E-* | planned + gap |
| S-HIT-READ-AFTER-WRITE | 已写已知数据并完成；访问同址与相邻 way/set | 数据往返、way 隔离与 meta/ECC 语义分开 | 旧数据/写覆盖错误会在读回暴露；way 误写污染相邻 tag；meta 转移无法由端口独立判定 | M-HIT-* | planned + gap |
| S-MISS-MERGE-SAME-LINE / S-MISS-CAPACITY-16 | 合法缺失；同 line 多请求；占满 16 MSHR 后第 17 笔 | 合并唯一响应、容量背压与满额策略分开 | 重复取数、丢弃合并请求或覆盖已分配 MSHR 会表现为响应数不符；策略未定 | M-MISS-* | planned + gap |
| S-REFILL-BASIC / S-REFILL-POISON | 已发缺失事务；远端按 CHI 回填合法/错误数据拍 | 数据正确性、dataRefill 事件与 partial/poison 错误域分开 | 拍序/be 错会让回填字节不符；错误被吞掉会使请求者拿到静默错误数据；错误传播合同未定 | M-REFILL-* | planned + gap |
| S-RELEASE-WRITEBACK / S-REL-REUSE-RACE | 已建立脏 line；触发替换/释放 | 写回数据与替换/复用策略分开 | 写回旧值/漏写/重复写与独立脏历史不符；提前复用 way 可能丢数据但策略未定 | M-REL-* | planned + gap |
| S-TXREQ-FIELDS / S-TXREQ-CONCURRENT | 合法缺失/写回/维护流量；ready 可背压；pipe/mshr 并发 | 地址/次数、背压保持、并发无丢失与 CHI 编码/内部优先级分开 | 错地址映射或背压改写字段会在握手比较暴露；丢包/重复由账本发现；CHI 编码未定 | M-TXREQ-* | planned + gap |
| S-TXRSP-DELIVER / S-TXDAT-WRITEBACK | 合法响应/写回流量；ready 可背压；多拍可区分 | 响应唯一、数据多拍与字段语义分开 | 身份错配/多拍乱序/重复交付可由独立身份与数据对账发现；respErr/poison 语义未定 | M-TXRSP-* / M-TXDAT-* | planned + gap |
| S-PCRD-QUERY-GRANT / S-PCRD-ALL16 | 使用 pCrd 的事务；grant 立即/延迟回流；16 路并发 | 单路守恒、16 路映射与 credit 时序/编码分开 | 查询未配对、grant 丢失或串路会破坏账本；超额使用会越权发包；credit 语义未定 | M-PCRD-* | planned + gap |
| S-RXSNP-ACCEPT / S-RXSNP-CONCURRENT | 合法 snoop 帧；ready 输出；本地在途并发 | 握手接受、地址映射与 snoop 语义/并发分开 | 未 ready 消费或重复响应、45-bit 位段错会偏离候选；snoop 响应义务与并发状态未定 | M-SNP-* | planned + gap |
| S-RXRSP-MATCH / S-RXRSP-RETRY | 有匹配在途事务；RXRSP 无 ready；另有对照事务 | 身份匹配、错误传播与未匹配/重试分开 | 错匹配会改动无辜事务；错误被吞会让请求者静默成功；重试/迟到合同未定 | M-RXRSP-* | planned + gap |
| S-RXDAT-MULTIBEAT | 有待数据在途事务；RXDAT 无 ready 多拍 | first/last 边界与中间拍/be/dataCheck/poison 分开 | 首末拍边界错会造成提前完成或丢数据；字节/校验错误传播未定 | M-RXDAT-* | planned + gap |
| S-HINT-EVENT | 触发候选 hint 任务；l1Hint ready 可背压 | 握手稳定、sourceId 映射与事件全集/合并规则分开 | 未握手交付或重复、sourceId 偏移错可由事件对账发现；触发/合并合同未定 | M-HINT-* | planned + gap |
| S-PFTRAIN-EVENTS | 合法命中/缺失与各 pfSource 访问 | other-train 与 CDP 触发分开；事件定义/时序单列 gap | 事件源混淆或额外脉冲会在输出计数暴露；字段语义未定 | M-PFTRAIN-* | planned + gap |
| S-PFRESP-FROML2PFT / S-PFRESP-BACKPRESSURE | 经 prefetch_req 发起 fromL2pft 与非 fromL2pft 请求；A 对照；prefetch_resp 背压 | fromL2pft 交付、非 fromL2pft 排除、D 不重复、背压与队列准入分开 | 重复/漏交付或 D 误交付可由预取历史对账发现；队列准入阈值语义未定 | M-PFRESP-* | planned + gap |
| S-ERR-EVENT / S-REFILL-L2MISS-PERF | 合法事件触发；reset 可施加；MSHR 在途与回填 | error 脉冲、l2Miss/dataRefill 与 perf/事件定义分开 | 打拍拍数错/复位未清零可由脉冲时序发现；事件定义与 perf 计数语义未定 | M-ERR-* / M-ST-* / M-ST-PERF-GAP | planned + gap |
| S-RESET-IDLE-RECOVER / S-RESET-INFLIGHT | 空载或存在在途请求/MSHR 时施加 reset | 明确可复位寄存器、复位后新事务与阵列初值/在途取消分开 | 复位未清零会看到旧输出；复位后新事务被卡会违反恢复；取消边界与阵列初值未定 | M-RESET-* | planned + gap |
| S-BIST-SELECT | 按候选 bore 驱动 mbist_all/array 两段与非选通值 | 选通/ack/reset 与截断/完整数据比对分开 | 选通范围错或 ack 关系错会在选中/非选中响应暴露；pipeline_0 截断与数据比对未定 | M-BIST-* | planned + gap |

## 独立 oracle、身份与粒度

| Oracle ID | 适用 FC | 来源与版本 | 适用域与粒度 | 实现位置 | 待确认/反查 |
|---|---|---|---|---|---|
| O-INPUT-HIST | 全部通道/状态 FC | 测试驱动前记录的事务输入历史（sourceId/tag/set/off/opcode/data） | 逐事务身份、逐字节/逐字段；接受沿以 `valid&&ready` 上升沿为界 | `env/model.py::SliceReferenceModel` 与 `env/transaction.py::expectation_from_accepted`，不读 DUT 内部 | 输入编码合法性需合同确认；运行时与输入侧建立身份 |
| O-MEM-BYTE | FC-HIT、FC-REFILL、FC-RELEASE、FC-TX-RSP-DAT | 独立按地址/字节的期望内存模型 | 64B line、逐字节/逐拍数据；不把 DUT 读回当 golden | 参考模型计划，先写后读与脏数据单独记账 | partial be、dataCheck/poison 规则待 CHI 合同 |
| O-QUEUE-LEDGER | FC-D-RESP、FC-B-RESP、FC-TX-REQ、FC-TX-RSP-DAT、FC-PF-RESP、FC-MISS-MERGE | 接受历史与队列/槽位深度账本 | 逐笔 0/1 交付义务、无重复/漏交付；窗口由 4/10/16 槽位与流水推导 | `env/model.py::SliceReferenceModel` 的逐 UID 状态与 `env/checker.py` 身份比较 | 具体有界拍数待流水/协议合同固定；超时判丢失 |
| O-CANDIDATE-RTL | 所有 FC 的候选字段映射 | 设计规格 `inferred` 条目（RTL 推导，characterization） | 仅作候选比较，不能升级 confirmed；不用于判定争议字段正确性 | 后续 env/checker 明确标注 candidate | 每条带 gap 行的未确认语义不用它自证 |
| O-PROTOCOL-PENDING | 全部 `open` 语义 | 尚无独立 TileLink/CHI/一致性/MBIST 合同 | 协议结果域（denied/corrupt/respErr/poison/retry/复位取消/BIST 比对） | 暂不实现为通过判据 | 取得文档并登记后才可关闭对应 gap；不得读 DUT 内部造 expected |

代表性错误算法与成对控制（计划，尚未执行，不记为 DUT 结果）：source 路由偏差（把 A/B/C
响应发往错 source）、数据位段错位（把 be/alias/offset 当完整数据）、完成账本漏记/重复记、
背压拍改写 payload、队列满时静默丢弃。后续自检应冻结这些错误期望并确认独立 checker 拒绝；
selftest 结果只证明检查器区分性，不冒充 DUT 通过。

## 大空间与抽样策略

本 DUT 合法输入空间很大（48-bit 地址、256-bit 数据、多种 opcode/param/size、16 MSHR、16
pCrd、18 组 SRAM bore），不要求全笛卡尔积。后续实现按等价类分层定向 + 受限种子抽样：

- 地址：`set`/`tag` 取 0、最大、相邻值，并改变 `address[7:6]` 观察是否进入任务（该字段语义
  未定，保持 gap 而不假设任意值合法）；snoop 45-bit 地址按候选位段取边界并单列对齐 gap。
- 数据：全 0、全 1、交替、walking-one 与逐拍可区分的 64-bit/256-bit 模式，覆盖写后读、
  多拍 refill/writeback 与相邻 way 隔离；partial be 待合同后再扩展。
- 并发与容量：MSHR 取 1/2/16/17，TXREQ/TXRSP/TXDAT 填满 16 项队列，probe 取 1..4，pCrd
  取单路与全部 16 路，hint 覆盖 s1Queue 2 项与 hintQueue 16 项，pftRespQueue 覆盖 10 项满。
- 时序：在 `valid&&ready` 握手、无 ready 的单拍脉冲/流水拍以及规定背压窗口内采样；随机
  背压只在合法 ready 保持范围内抽，不把非法协议序列当功能反例。
- 结果域：成功完成之外，覆盖 denied/corrupt/respErr/poison/retry 等适用结果域；没有独立
  合同或没有导出观察点的结果域保持 gap，不用“未测试即通过”关闭。

## 实现与检查约定

1. 每个 `status: active` 场景后续由带 `@pytest.mark.scenario("<S-ID>")` 的用例进入；每个
   `status: planned` 矩阵单元在真实比较位置调用 `ut_check("<M-ID>", expected=..., actual=...)`。
2. 比较发生在真实端口事件上：带 ready 通道在 `valid&&ready` 上升沿采样，无 ready 输出按
   FC 定义的脉冲/流水拍采样；拍号和运行时事务号只进观测/诊断，不拼进矩阵 `id`。
3. 完成义务：对已接受事务在由队列深度加流水级数推导的有界窗口内必须观察到恰好一次
   对应结果，窗口结束仍缺响应或出现额外/重复/错身份响应即判失败；各场景的窗口推导与
   实际拍号在后续运行记录中绑定 run/nodeid。
4. `gap` 行不参与 PASS 计算；`deferred` 场景本轮不实现为通过判据，关闭前必须补齐独立
   来源与成对合法实验。`planned` 不表示已运行。

## 退出与残余

本轮只完成规格细化，未构建、未运行 DUT、未写激励或比较。`deferred` 场景包括
`S-REFILL-POISON`、`S-REL-REUSE-RACE`、`S-RXSNP-CONCURRENT`、`S-RXRSP-RETRY`、
`S-RESET-INFLIGHT`；这些场景与矩阵中的 `gap` 行在取得独立合同或确认后的观察点前保持未
证明。主要残余：TileLink A/B/C/D/E 字段与地址映射、CHI TXREQ/TXRSP/TXDAT/RXSNP/RXRSP/
RXDAT 编码与错误/重试、目录一致性 meta/ECC、MSHR 合并与替换策略、refill latency、pCrd
credit、hint/预取训练事件定义、perf/error 事件、复位取消与 SRAM 初值、MBIST 数据比对。
这些残余不阻塞后续在候选用例上的环境实现与真实运行，但硬件通过交付仍需升级为独立
依据后再复核，不能以本规格的 `planned` 条目或覆盖计数代替。

```yaml
kind: verification
dut: slice0
behavior_matrix:
- id: M-A-ACCEPT-FIELDS
  scenario: S-A-MAP-BASIC
  checkpoint: CK-A-MAP
  outcome: valid&&ready 上升沿接受一次并按候选映射生成任务字段与响应身份
  status: planned
- id: M-A-NO-UNACCEPTED
  scenario: S-A-MAP-BASIC
  checkpoint: CK-A-MAP
  outcome: ready=0 背压期间不产生接受或响应副作用
  status: planned
- id: M-A-ADDR-76
  scenario: S-A-MAP-BASIC
  checkpoint: CK-A-MAP
  outcome: address[7:6]/[47:46] 语义与完整 48-bit 地址往返一致性
  status: gap
  reason: OP-ADDR-76：缺少 TileLink/CHI 地址映射独立合同；仅能由 RTL 候选观察，不能判定哪些地址位合法
- id: M-A-VARIANTS-PASSTHROUGH
  scenario: S-A-MAP-VARIANTS
  checkpoint: CK-A-MAP
  outcome: 不同合法字段/地址组合逐请求透传且按身份各获一次响应，无串扰
  status: planned
- id: M-A-ENCODING-DOMAIN
  scenario: S-A-MAP-VARIANTS
  checkpoint: CK-A-MAP
  outcome: A 通道合法 opcode/param/size 与客户字段取值域
  status: gap
  reason: FC-A-MAP 合法编码域待 TileLink/coupledL2 合同确认；当前不把任意编码当合法域
- id: M-PFARB-A-PRIO
  scenario: S-PF-ARB-PRIO
  checkpoint: CK-PF-ARB
  outcome: A 有效同拍仅 A 被接受，prefetch 保持未接受且无副作用
  status: planned
- id: M-PFARB-PF-SYNTH
  scenario: S-PF-ARB-PRIO
  checkpoint: CK-PF-ARB
  outcome: A 无效且 task_ready 时 prefetch 接受，合成候选 opcode/size/off/alias/param/fromL2pft
  status: planned
- id: M-PFARB-TAG-FOLD
  scenario: S-PF-ARB-PRIO
  checkpoint: CK-PF-ARB
  outcome: prefetch tag/set 折叠语义与后续地址一致性
  status: gap
  reason: OP-PF-TAG：预取 tag[1:0]/set 低位折叠语义缺少预取接口合同
- id: M-PFARB-SOURCE-ENC
  scenario: S-PF-ARB-PRIO
  checkpoint: CK-PF-ARB
  outcome: pfSource 编码域与 fromL2pft 判据是否与微架构合同一致
  status: gap
  reason: pfSource 编码与 fromL2pft 判据仅由 RTL 推导，缺独立微架构合同
- id: M-C-ACCEPT-COUNT
  scenario: S-C-ACCEPT-MULTIBEAT
  checkpoint: CK-C-ACCEPT
  outcome: C 握手接受次数与后续写入/响应事件一一对应，未接受不写入
  status: planned
- id: M-C-MULTIBEAT-LAST
  scenario: S-C-ACCEPT-MULTIBEAT
  checkpoint: CK-C-ACCEPT
  outcome: 多拍数据按 r_counter 推进且 last 仅在末拍生效
  status: planned
- id: M-C-BACKPRESSURE
  scenario: S-C-ACCEPT-MULTIBEAT
  checkpoint: CK-C-ACCEPT
  outcome: io_in_c_ready 背压期间不推进接受/写入且恢复后按序完成
  status: planned
- id: M-C-C-ENCODING
  scenario: S-C-ACCEPT-MULTIBEAT
  checkpoint: CK-C-ACCEPT
  outcome: C 通道 opcode/param/size 编码、字节使能与多拍语义
  status: gap
  reason: 缺 TileLink C 通道合同；字节使能与 refill/release 写入语义未确认
- id: M-C-RELEASE-ONLY-LAST
  scenario: S-C-RELEASE-BUF
  checkpoint: CK-C-ACCEPT
  outcome: 仅 opcode==3'h5 且 last 的 C 拍写 releaseBuf，非末拍不写
  status: planned
- id: M-C-REFILL-BUF-WRITE
  scenario: S-C-RELEASE-BUF
  checkpoint: CK-C-ACCEPT
  outcome: refillBufWrite 寄存有效时机与接受/数据拍对应关系
  status: gap
  reason: 内部 refill/release 缓冲写入口与 probeAckDataBuf 语义缺独立合同，且不可直接端口观察
- id: M-B-FIELDS
  scenario: S-B-PROBE-RESP
  checkpoint: CK-B-RESP
  outcome: B 握手地址/opcode/param 与对应 probe 任务候选字段一致
  status: planned
- id: M-B-EXACTLY-ONCE
  scenario: S-B-PROBE-RESP
  checkpoint: CK-B-RESP
  outcome: 每笔 probe 在 4 项槽加有界窗口内恰好一次 B 交付，背压保持稳定
  status: planned
- id: M-B-DATA-ALIAS
  scenario: S-B-PROBE-RESP
  checkpoint: CK-B-RESP
  outcome: B data 仅含 alias 而非完整数据的语义
  status: gap
  reason: OP-B-DATA：probe 响应 data 字段高 253 位恒 0，缺 B 通道/probe 数据合同，不能声称完整数据响应
- id: M-B-TRIGGER-ORDER
  scenario: S-B-PROBE-RESP
  checkpoint: CK-B-RESP
  outcome: probe 触发条件、grantStatus 匹配与顺序约束
  status: gap
  reason: probe 触发与顺序合同缺失；当前只能核对候选字段和次数
- id: M-D-EXACTLY-ONCE
  scenario: S-D-HIT-RESP
  checkpoint: CK-D-RESP
  outcome: 每笔已接受命中请求恰好一次 D 响应且 source/sink 匹配
  status: planned
- id: M-D-BACKPRESSURE
  scenario: S-D-HIT-RESP
  checkpoint: CK-D-RESP
  outcome: D 背压期间 valid 与 payload 保持稳定，恢复后不失真
  status: planned
- id: M-D-OPCODE-FIELDS
  scenario: S-D-HIT-RESP
  checkpoint: CK-D-RESP
  outcome: denied/corrupt/echo_isKeyword/opcode/param 的 D 字段语义
  status: gap
  reason: FC-D-RESP next_action：缺 TileLink D 通道合同，denied/corrupt/echo_isKeyword 期望仅候选
- id: M-D-COMPLETION
  scenario: S-D-COMPLETION-BOUNDED
  checkpoint: CK-D-RESP
  outcome: 16 项并发与长背压下全部已接受请求在有界窗口内每个恰一次响应且无遗漏/重复
  status: planned
- id: M-E-NO-NEW-D
  scenario: S-E-GRANT-ACK
  checkpoint: CK-E-ACK
  outcome: E 有效仅记账而不产生新的 D 响应
  status: planned
- id: M-E-MATCH-RELEASE
  scenario: S-E-GRANT-ACK
  checkpoint: CK-E-ACK
  outcome: 匹配 sink[3:0] 的 GrantAck 释放对应 grant 槽并由后续复用间接观察，不误释放其他 sink
  status: planned
- id: M-E-SINK-GAP
  scenario: S-E-GRANT-ACK
  checkpoint: CK-E-ACK
  outcome: sink[7:4] 语义、未匹配或重复 GrantAck 处理
  status: gap
  reason: OP-E-SINK：仅解码低 4 位，缺 TileLink E/GrantAck 合同；内部 inflightGrant 不直接导出
- id: M-HIT-DATA
  scenario: S-HIT-READ-AFTER-WRITE
  checkpoint: CK-HIT
  outcome: 写后读返回最近写入数据且各读写请求恰一次响应
  status: planned
- id: M-HIT-WAY-ISOLATION
  scenario: S-HIT-READ-AFTER-WRITE
  checkpoint: CK-HIT
  outcome: 访问指定 way/set 不破坏相邻未访问 way/set 的数据
  status: planned
- id: M-HIT-META
  scenario: S-HIT-READ-AFTER-WRITE
  checkpoint: CK-HIT
  outcome: meta 的 dirty/state/clients/alias/prefetch/ECC 转移与写回时机
  status: gap
  reason: FC-HIT basis=open：缺目录一致性状态机与 ECC 合同；内部 meta 不可直接导出
- id: M-MISS-MERGE-ONCE
  scenario: S-MISS-MERGE-SAME-LINE
  checkpoint: CK-MISS-MERGE
  outcome: 同 line 多请求合并为一次取数，refill 后每笔恰获一次响应
  status: planned
- id: M-MISS-MSHR-POLICY
  scenario: S-MISS-MERGE-SAME-LINE
  checkpoint: CK-MISS-MERGE
  outcome: MSHR 分配/合并条件、同 line hazard 与释放边界
  status: gap
  reason: FC-MISS-MERGE basis=open：缺 MSHR 管理合同，内部 MSHR 状态不可直接导出
- id: M-MISS-CAP16-NO-DROP
  scenario: S-MISS-CAPACITY-16
  checkpoint: CK-MISS-MERGE
  outcome: 占满 16 MSHR 后第 17 笔被背压而非静默丢弃，释放后恢复并完成
  status: planned
- id: M-MISS-CAP16-POLICY
  scenario: S-MISS-CAPACITY-16
  checkpoint: CK-MISS-MERGE
  outcome: 满额时的背压/拒绝判据、排序与仲裁策略
  status: gap
  reason: 无空闲 MSHR 时的合法行为判据待合同确认（FC-MISS-MERGE next_action）
- id: M-REFILL-DATA
  scenario: S-REFILL-BASIC
  checkpoint: CK-REFILL
  outcome: RXDAT 多拍写入的数据与独立内存模型一致并回填给等待请求者
  status: planned
- id: M-REFILL-DATAREFILL
  scenario: S-REFILL-BASIC
  checkpoint: CK-REFILL
  outcome: io_dataRefill_valid/latency 在回填完成时产生对应事件
  status: planned
- id: M-REFILL-PARTIAL-GAP
  scenario: S-REFILL-BASIC
  checkpoint: CK-REFILL
  outcome: partial be、中间拍、poison/dataCheck 与 latency 计数的精确语义
  status: gap
  reason: FC-REFILL basis=open：缺 refill 协议与 latency 定义，候选规则不能作为独立判据
- id: M-REFILL-POISON-GAP
  scenario: S-REFILL-POISON
  checkpoint: CK-REFILL
  outcome: respErr/poison/dataCheck 错误传播到回填数据与最终响应
  status: gap
  reason: 缺 CHI 数据错误/poison 合同；场景保持 deferred，待合同后补独立 expected
- id: M-REL-DATA
  scenario: S-RELEASE-WRITEBACK
  checkpoint: CK-RELEASE
  outcome: 写回的 TXDAT 数据与独立脏数据历史一致且每次替换/释放仅写回一次
  status: planned
- id: M-REL-POLICY
  scenario: S-RELEASE-WRITEBACK
  checkpoint: CK-RELEASE
  outcome: replacer 选择算法、way 复用时机与写回完成判据
  status: gap
  reason: FC-RELEASE basis=open：缺替换策略与 release/writeback 合同
- id: M-REL-EARLY-REUSE
  scenario: S-REL-REUSE-RACE
  checkpoint: CK-RELEASE
  outcome: 写回未完成时的 way 复用竞争结果
  status: gap
  reason: 缺写回完成判据与 way 复用边界合同；场景 deferred，无法定义有依据的 expected
- id: M-TXREQ-ADDR-IDENT
  scenario: S-TXREQ-FIELDS
  checkpoint: CK-TX-REQ
  outcome: TXREQ 握手地址映射 addr={deq_addr[45:6],2'h00,deq_addr[5:0]} 且每笔待发请求恰交付一次
  status: planned
- id: M-TXREQ-BACKPRESSURE
  scenario: S-TXREQ-FIELDS
  checkpoint: CK-TX-REQ
  outcome: TXREQ ready=0 期间 valid 与 payload 保持稳定且不丢包/重复
  status: planned
- id: M-TXREQ-CHI-ENC
  scenario: S-TXREQ-FIELDS
  checkpoint: CK-TX-REQ
  outcome: TXREQ 的 opcode/order/attr/txnID/NID/pCrdType 等 CHI 编码语义
  status: gap
  reason: 缺 CHI 请求字段编码表；仅能从 RTL 得到候选字段生成规则
- id: M-TXREQ-NO-LOSS
  scenario: S-TXREQ-CONCURRENT
  checkpoint: CK-TX-REQ
  outcome: 并发 pipeReq/mshrReq 下全部待发请求在 16 项队列窗口内无丢失/重复交付
  status: planned
- id: M-TXREQ-INTERNAL-PRIO
  scenario: S-TXREQ-CONCURRENT
  checkpoint: CK-TX-REQ
  outcome: pipeReq 相对 mshrReq 的内部优先级与 inflight[4] 约束
  status: gap
  reason: 内部 ready/优先级不直接导出，且 CHI 保序合同缺失，只能由输出顺序间接观察
- id: M-TXRSP-ONCE
  scenario: S-TXRSP-DELIVER
  checkpoint: CK-TX-RSP-DAT
  outcome: 每笔待发响应恰好一次 TXRSP 握手且 txnID/dbID/tgtID 与独立历史对应
  status: planned
- id: M-TXRSP-BACKPRESSURE
  scenario: S-TXRSP-DELIVER
  checkpoint: CK-TX-RSP-DAT
  outcome: TXRSP ready 背压期间 valid/字段保持稳定，恢复后无丢失/重复
  status: planned
- id: M-TXRSP-SEMANTICS
  scenario: S-TXRSP-DELIVER
  checkpoint: CK-TX-RSP-DAT
  outcome: TXRSP opcode/respErr/resp/fwdState/cBusy/pCrdType 与 pipeStatusVec 约束语义
  status: gap
  reason: 缺 CHI 响应通道合同；字段编码与在途计数联动未独立确认
- id: M-TXDAT-BEATS
  scenario: S-TXDAT-WRITEBACK
  checkpoint: CK-TX-RSP-DAT
  outcome: 多拍 TXDAT 按序各交付一次且同一事务的 txnID/tgtID/dbID 一致
  status: planned
- id: M-TXDAT-FIELDS
  scenario: S-TXDAT-WRITEBACK
  checkpoint: CK-TX-RSP-DAT
  outcome: TXDAT dataSource/dataID/be/dataCheck/poison 的字段语义
  status: gap
  reason: 缺 CHI 数据通道合同，be/dataCheck/poison 期望尚未确认
- id: M-PCRD-PAIR
  scenario: S-PCRD-QUERY-GRANT
  checkpoint: CK-PCRD
  outcome: 每路 pCrd 查询与 grant 配对，credit 消耗/回流守恒且不超额/不泄漏
  status: planned
- id: M-PCRD-CHANNEL-MAP
  scenario: S-PCRD-ALL16
  checkpoint: CK-PCRD
  outcome: 16 路 pCrd 与 16 个 MSHR 一一对应且并发查询互不串扰
  status: planned
- id: M-PCRD-GRANT-TIMING
  scenario: S-PCRD-ALL16
  checkpoint: CK-PCRD
  outcome: pCrdType 编码、每事务 credit 消耗数与 grant 时序/重试规则
  status: gap
  reason: FC-PCRD next_action：缺 CHI pCrd credit 合同，授权时序与单位无法独立确认
- id: M-SNP-ACCEPT
  scenario: S-RXSNP-ACCEPT
  checkpoint: CK-RX-SNP
  outcome: RXSNP 仅在 valid&&ready 上升沿接受一次，未 ready 时保持等待且无副作用
  status: planned
- id: M-SNP-ADDR-MAP
  scenario: S-RXSNP-ACCEPT
  checkpoint: CK-RX-SNP
  outcome: 45-bit snoop 地址映射 tag=addr[44:15]、set=addr[14:5]、off={addr[2:0],3'h0} 候选
  status: planned
- id: M-SNP-SEMANTICS
  scenario: S-RXSNP-ACCEPT
  checkpoint: CK-RX-SNP
  outcome: 各类 snoop opcode 的转发/响应义务与 retToSrc/doNotGoToSD 语义
  status: gap
  reason: FC-RX-SNP basis=open：缺 CHI snoop 协议合同
- id: M-SNP-ADDR45
  scenario: S-RXSNP-ACCEPT
  checkpoint: CK-RX-SNP
  outcome: addr[4:3] 与低 3 位对齐规则及任意 45-bit 地址的合法性
  status: gap
  reason: OP-SNP-ADDR：缺 CHI snoop 地址格式合同
- id: M-SNP-CONCURRENT
  scenario: S-RXSNP-CONCURRENT
  checkpoint: CK-RX-SNP
  outcome: snoop 与本地在途缺失/命中并发时的转发与状态处理
  status: gap
  reason: 缺 snoop 并发与一致性状态合同；场景 deferred
- id: M-RXRSP-MATCH
  scenario: S-RXRSP-MATCH
  checkpoint: CK-RX-RSP
  outcome: 匹配 txnID[7:0] 的 RXRSP 更新正确 MSHR 且不影响其他在途事务
  status: planned
- id: M-RXRSP-ERR
  scenario: S-RXRSP-MATCH
  checkpoint: CK-RX-RSP
  outcome: respErr/resp/opcode 错误传播到对应请求者最终响应
  status: gap
  reason: FC-RX-RSP basis=open：缺 CHI 响应编码与错误传播合同
- id: M-RXRSP-UNMATCH
  scenario: S-RXRSP-MATCH
  checkpoint: CK-RX-RSP
  outcome: 未匹配 txnID 的 RXRSP 不破坏在途事务的处理规则
  status: gap
  reason: 未匹配响应处理规则未确认，不能定义唯一正确终态
- id: M-RXRSP-RETRY
  scenario: S-RXRSP-RETRY
  checkpoint: CK-RX-RSP
  outcome: retry/迟到/重复 RXRSP 的重发与完成规则
  status: gap
  reason: 缺 CHI 重试/迟到响应合同；场景 deferred
- id: M-RXDAT-BEATS
  scenario: S-RXDAT-MULTIBEAT
  checkpoint: CK-RX-DAT
  outcome: first=(dataID==0)/last=(dataID==2) 边界与多拍数据写入对应 refill 缓冲
  status: planned
- id: M-RXDAT-BE
  scenario: S-RXDAT-MULTIBEAT
  checkpoint: CK-RX-DAT
  outcome: 中间 dataID、字节使能与 dataCheck 校验的精确语义
  status: gap
  reason: FC-RX-DAT next_action：缺 CHI 数据通道合同，中间拍/be/dataCheck 规则未确认
- id: M-RXDAT-CORRUPT
  scenario: S-RXDAT-MULTIBEAT
  checkpoint: CK-RX-DAT
  outcome: poison/corrupt 生成与向最终响应的传播
  status: gap
  reason: corrupt 由 respErr/dataCheck/poison 组合的语义缺独立合同，仅 RTL 候选
- id: M-HINT-HANDSHAKE
  scenario: S-HINT-EVENT
  checkpoint: CK-L1HINT
  outcome: hint 仅在 valid&&ready 上升沿交付一次，背压期间稳定且无副作用
  status: planned
- id: M-HINT-SOURCEID
  scenario: S-HINT-EVENT
  checkpoint: CK-L1HINT
  outcome: sourceId=source-8'h40、isDcache 判据与 isKeyword/hasData 候选字段对应
  status: planned
- id: M-HINT-RULE
  scenario: S-HINT-EVENT
  checkpoint: CK-L1HINT
  outcome: hint 触发事件全集、队列合并/丢弃、retry_s2 抑制与延迟
  status: gap
  reason: FC-L1HINT next_action：缺 L1 hint 合同，无法确认完整事件集与合并规则
- id: M-PFTRAIN-OTHER
  scenario: S-PFTRAIN-EVENTS
  checkpoint: CK-PF-TRAIN
  outcome: other-train 事件置 prefetch_train_valid 并输出候选 tag/set/needT/source/vaddr 等字段
  status: planned
- id: M-PFTRAIN-CDP
  scenario: S-PFTRAIN-EVENTS
  checkpoint: CK-PF-TRAIN
  outcome: CDP 触发有效且 data 取命中或回填对应源
  status: planned
- id: M-PFTRAIN-SEMANTICS
  scenario: S-PFTRAIN-EVENTS
  checkpoint: CK-PF-TRAIN
  outcome: 训练/CDP 事件定义、字段语义、保持条件与相对请求时机
  status: gap
  reason: FC-PF-TRAIN basis=open：缺预取训练与 CDP 合同
- id: M-PFRESP-FROML2
  scenario: S-PFRESP-FROML2PFT
  checkpoint: CK-PF-RESP
  outcome: 每笔 fromL2pft 预取响应恰在 prefetch_resp 握手沿交付一次
  status: planned
- id: M-PFRESP-NON-PF
  scenario: S-PFRESP-FROML2PFT
  checkpoint: CK-PF-RESP
  outcome: 非 fromL2pft 请求不进入 prefetch_resp 通道
  status: planned
- id: M-PFRESP-D-NO-DUP
  scenario: S-PFRESP-FROML2PFT
  checkpoint: CK-PF-RESP
  outcome: D 通道不重复交付 opcode=2 且 fromL2pft 的预取响应
  status: planned
- id: M-PFRESP-BACKPRESSURE
  scenario: S-PFRESP-BACKPRESSURE
  checkpoint: CK-PF-RESP
  outcome: prefetch_resp ready 背压期间保持稳定，恢复后队列内响应各交付一次不丢失
  status: planned
- id: M-PFRESP-ADMISSION
  scenario: S-PFRESP-BACKPRESSURE
  checkpoint: CK-PF-RESP
  outcome: pftRespQueue 占用触发 sink 入口背压（>9/>8 分支）的精确保留与恢复语义
  status: gap
  reason: FC-PF-RESP next_action：队列占用对 A/B/C 入口背压阈值分支缺独立合同
- id: M-ERR-PULSE
  scenario: S-ERR-EVENT
  checkpoint: CK-STATUS-PERF
  outcome: io_error_valid 为主管线 error_valid 单级打拍、异步复位为 0，触发后单拍出现
  status: planned
- id: M-ERR-ADDR-GAP
  scenario: S-ERR-EVENT
  checkpoint: CK-STATUS-PERF
  outcome: error_bits_valid 无复位、address 46-bit 映射与 error 触发定义
  status: gap
  reason: OP-ERR-ADDR/OP-PERF：缺 error 编码与触发条件合同，46-bit 地址不含 address[7:6]
- id: M-ST-L2MISS
  scenario: S-REFILL-L2MISS-PERF
  checkpoint: CK-STATUS-PERF
  outcome: io_l2Miss 为匹配 MSHR 条件的 OR，随在途活动置位/撤销
  status: planned
- id: M-ST-DATAREFILL
  scenario: S-REFILL-L2MISS-PERF
  checkpoint: CK-STATUS-PERF
  outcome: io_dataRefill_valid/latency 与 MSHR 回填事件对应
  status: planned
- id: M-ST-PERF-GAP
  scenario: S-REFILL-L2MISS-PERF
  checkpoint: CK-STATUS-PERF
  outcome: perf 事件定义、计数窗口、4 拍总延迟与无 io_perf_2 的语义
  status: gap
  reason: OP-PERF：缺性能事件定义与采样窗口合同，不能仅按 RTL 打拍推测事件含义
- id: M-RESET-REG-CLEAR
  scenario: S-RESET-IDLE-RECOVER
  checkpoint: CK-RESET
  outcome: 复位期间明确可复位寄存器（io_error_valid、releaseBufResp_s3_valid 等）清零
  status: planned
- id: M-RESET-POST-TXN
  scenario: S-RESET-IDLE-RECOVER
  checkpoint: CK-RESET
  outcome: 复位释放后新合法事务正常完成，不被残余复位状态阻塞
  status: planned
- id: M-RESET-ARRAY-INIT
  scenario: S-RESET-IDLE-RECOVER
  checkpoint: CK-RESET
  outcome: SRAM 存储阵列复位初值及冷启动命中期望
  status: gap
  reason: array_*.sv/ram_*.sv 无复位端口（FC-RESET 结构事实）；上电初值由环境或软件初始化承接，DUT 规格未定义
- id: M-RESET-INFLIGHT
  scenario: S-RESET-INFLIGHT
  checkpoint: CK-RESET
  outcome: 在途请求/MSHR/缓存状态复位取消与迟到响应处理
  status: gap
  reason: FC-RESET basis=open：复位取消边界与复位后不变量未确认；场景 deferred
- id: M-BIST-SELECT
  scenario: S-BIST-SELECT
  checkpoint: CK-BIST
  outcome: mbist_all 或 array∈0x11..0x22 置 activated，按两段管线分发并形成 ack/outdata 关系
  status: planned
- id: M-BIST-NONSELECT
  scenario: S-BIST-SELECT
  checkpoint: CK-BIST
  outcome: array 非选通值不产生 ack/outdata 更新
  status: planned
- id: M-BIST-RESET
  scenario: S-BIST-SELECT
  checkpoint: CK-BIST
  outcome: reset 清零 mbist 控制寄存器并终止激活状态
  status: planned
- id: M-BIST-PIPE0-GAP
  scenario: S-BIST-SELECT
  checkpoint: CK-BIST
  outcome: pipeline_0 的 array[4:0]/addr[9:0] 截断、array 映射与完整 BIST 数据比对
  status: gap
  reason: OP-BIST-PIPE0：缺 DFT/MBIST 合同，无法确认 0x11..0x1A 只寻址 10-bit addr 的合法性
scenarios:
- id: S-A-MAP-BASIC
  requirement: FC-A-MAP
  stimulus: L1 生产者在 A 通道按 valid/ready 送单笔合法请求（opcode/param/size/source/48-bit address/user_reqSource/user_alias/user_vaddr/user_needHint/corrupt），先在
    io_in_a_ready=0 保持至少一拍再拉高 ready 并在某个 clock 上升沿完成握手；请求的来源字段与地址位段取可区分值
  expected: 仅在 io_in_a_valid && io_in_a_ready 的上升沿接受一次；任务映射 set=address[17:8]、tag=address[47:18]、off=address[5:0]，opcode/param/size/sourceId/alias/vaddr/reqSource
    透传，corrupt=a_valid&a_corrupt、needHint=a_valid&needHint、cdpPfDepth=0、fromL2pft=0，prefetch 字段不参与；未握手拍无接受或响应副作用；address[7:6]
    不进入任务字段
  oracle: 输入请求历史与设计规格 FC-A-MAP（由 inputs/rtl/SinkA.sv#L42-L68 推导，候选 inferred）；完整 TileLink/coupledL2 地址与字段合同缺失，不能作为 confirmed
    答案
  completion: 观察一次真实 A 握手及由此在有限窗口（RequestBuffer 深度加流水级数）内产生的 D/B/CHI 响应身份与字段并逐项比较；窗口结束无响应或出现未接受请求的响应即失败；address[7:6]/完整地址往返另按
    gap 处理
  status: active
- id: S-A-MAP-VARIANTS
  requirement: FC-A-MAP
  stimulus: 连续发送多笔合法 A 请求，逐笔改变 opcode、param、size、sourceId、user_alias、user_needHint、user_reqSource，并覆盖相邻 set/tag 与不同对齐地址，使各请求身份可区分；背压随机施加在
    valid 期间
  expected: 每笔仅在其自身 valid&&ready 上升沿被接受一次；所有透传字段与各请求一一对应，无串扰、无丢失、无重复接受；每笔获得身份匹配的一次响应
  oracle: 请求发送历史与设计规格 FC-A-MAP 的候选字段映射（inferred）；合法 opcode/param/size 编码域及客户字段语义缺少独立接口合同
  completion: 按 sourceId/set/tag 对账已接受请求与最终响应，所有 active 请求在队列深度加有界窗口内结清，无额外或错身份响应
  status: active
- id: S-PF-ARB-PRIO
  requirement: FC-PF-ARB
  stimulus: 分三相驱动：仅 A 有效、仅 prefetch_req 有效、A 与 prefetch_req 同拍有效；在 io_in_a_ready/prefetch_req_ready 组合下保持 valid 并在握手沿采样；prefetch
    使用可区分的 tag/set/vaddr/source/needT/pfSource/cdpPfDepth
  expected: io_in_a_ready=io_task_ready，io_prefetch_req_ready=io_task_ready&~io_in_a_valid；A 有效同拍仅 A 被接受而 prefetch 不被接受；A
    无效且 task_ready 时 prefetch 被接受并按候选合成 opcode=4'h5、size=3'h6、off=0、alias=0、param={2'b0,needT}、tag=tag[31:2]、set={tag[1:0],set[9:2]}、reqSource=pfSource、fromL2pft=(pfSource∈{8,9})、corrupt=0、needHint=0；每拍最多接受一个事务且未被接受方无副作用
  oracle: 输入激励历史与设计规格 FC-PF-ARB（由 inputs/rtl/SinkA.sv#L42-L68 推导，候选 inferred）；pfSource 编码、预取 tag/set 折叠合同缺失（OP-PF-TAG）
  completion: 核对每个上升沿 ready 组合与接受次数，按 A/prefetch 身份对账后续输出和 hint；合成字段在后续可观察地址/响应上比较；未确认字段保持 gap
  status: active
- id: S-C-ACCEPT-MULTIBEAT
  requirement: FC-C-ACCEPT
  stimulus: L1 生产者在 C 通道按 valid/ready 送写数据/释放/响应类请求（不同 opcode/param/size），覆盖多拍数据：按 size/opcode 形成 multi-beat，每拍送 256-bit data
    与末拍标志，期间对 io_in_c_ready 施加背压；随后触发对应完成
  expected: 仅 io_in_c_valid && io_in_c_ready 上升沿接受一次并占用 4 项任务缓冲；多拍按 r_counter 推进、last 仅在末拍有效，接受后的数据/字节使能与 refill/release 缓冲写入恰与已接受事件对应，背压拍不写入；opcode
    4/6 形成 denied、5/7 形成 corrupt 的候选组合；每笔已接受请求在有界窗口内完成对应写入/响应
  oracle: 输入 C 事务历史与设计规格 FC-C-ACCEPT（由 inputs/rtl/SinkC.sv#L248-L252/L589-L597/L967-L1010/L3102-L3126 推导，候选 inferred）；C 通道
    opcode/param/size 编码、字节使能和多拍规则缺少独立 TileLink 合同
  completion: 在握手沿与后续数据拍核对接受次数、last 边界、内部可见的 refill/release 缓冲写入事件与最终 D/CHI 输出；4 项任务缓冲深度加有界窗口内逐笔结清，未接受不得产生写入
  status: active
- id: S-C-RELEASE-BUF
  requirement: FC-C-ACCEPT
  stimulus: 在 C 通道发送 opcode=3'h5 的多拍释放请求，分别覆盖 last=0 的非末拍与 last=1 的末拍，并配合合法 probe/refill 建立数据；观察 releaseBuf 写入与后续 TXDAT 输出
  expected: 候选规则：仅 opcode==3'h5 且 last 的拍写 releaseBuf，写入数据为 {c_data, probeAckDataBuf}；非末拍不写 releaseBuf；refillBufWrite 为寄存有效并与接受事件对齐；每笔释放请求只触发一次写回
  oracle: 输入 C 释放事务历史与设计规格 FC-C-ACCEPT（由 inputs/rtl/SinkC.sv#L3118-L3119 推导，候选 inferred）；释放/writeback 与 probeAckDataBuf 语义缺少独立合同
  completion: 按 C 末拍握手对账 releaseBuf 写入/后续 TXDAT 拍，确认 last=0 不误写、恰好一次；语义未确认处保留 gap
  status: active
- id: S-B-PROBE-RESP
  requirement: FC-B-RESP
  stimulus: 由合法远端 snoop/本地请求触发需要 B 响应的 probe 任务（4 项 probe 槽范围内，覆盖 1..4 并发），对 io_in_b_ready 先背压后恢复；记录触发历史与各 probe 的 opcode/param/set/tag/alias
    身份
  expected: 候选项：收到匹配 grantStatus(set/tag) 后对应 probe 槽置 rdy 并经 4 路仲裁输出；io_in_b_valid && io_in_b_ready 上升沿交付一次，opcode/param
    来自 probe 任务，address={2'h0,tag,set,6'h0}，data={253'h0,alias[1:0],1'h0}；背压期间 valid 与字段保持稳定；probe 槽满时反压任务入口；不提前、不重复、不丢身份
  oracle: probe 触发历史与设计规格 FC-B-RESP（由 inputs/rtl/SourceB.sv#L151-L205/L487-L490 与 MSHRCtl.sv#L11439 推导，候选 inferred）；probe
    触发条件、顺序合同和 B data 语义缺失（OP-B-DATA）
  completion: 对账触发 probe 数与 B 握手数，在 4 项 probe 槽加有界窗口内每笔恰好一次且地址/opcode/param 匹配；B data 高 253 位恒 0 的语义按 gap 处理，不作为已确认通过
  status: active
- id: S-D-HIT-RESP
  requirement: FC-D-RESP
  stimulus: 先以合法写请求建立指定 line 的已知数据与目录项，再发起同地址读/写/原子请求（命中路径），对 io_in_d_ready 先保持 0 多拍再拉高恢复；覆盖 denied/corrupt 可选组合并记录请求 sourceId/sink
    身份
  expected: 候选行为：io_in_d_valid=grantBufValid|grantQueue_deq_valid；仅在 io_in_d_valid && io_in_d_ready 上升沿交付一次；opcode/param/source/denied/echo_isKeyword/data/corrupt
    来自对应 grant 任务与队列，sink=grantid 对应 16 项 inflightGrant；背压期间 valid 与 payload 保持稳定；不得向错误 source/sink 返回，不得返回未接受请求的响应
  oracle: 已接受请求历史与设计规格 FC-D-RESP（由 inputs/rtl/GrantBuffer.sv#L239-L286/L467-L562/L986-L1000 推导，候选 inferred）；TileLink D 通道
    denied/corrupt/echo_isKeyword/顺序合同缺失
  completion: 逐笔比较 D 握手字段与 source/sink/身份，确认每笔请求恰好返回一次；16 项 grant/inflightGrant 深度加有界窗口内未结清、重复或错身份即失败；D 字段语义未确认处保留 gap
  status: active
- id: S-D-COMPLETION-BOUNDED
  requirement: FC-D-RESP
  stimulus: 在合法前态下连续接受多笔可区分请求（不超过 16 项在途能力，覆盖 16 项并发与释放后复用），对 D 通道随机施加长/短背压，然后恢复 ready 并停止新请求
  expected: 每笔已接受请求在 16 项 grant 队列/inflightGrant 深度加流水与有界观察窗口内获得恰好一次匹配 D 响应；无丢失、重复、错 source/sink，无额外响应；grant 槽释放后 sink 可被后续请求复用且不串身份
  oracle: 独立请求历史账本（按请求身份与接受顺序建立）与设计规格 FC-D-RESP 的候选完成规则（inferred）；独立完成时间合同缺失，窗口仅由队列/流水深度推导
  completion: 已接受请求账本与 D 握手逐身份对账结清，窗口结束仍有未响应则失败；记录实际拍号与有界窗口推导
  status: active
- id: S-E-GRANT-ACK
  requirement: FC-E-ACK
  stimulus: 在已发出需 GrantAck 的 D 响应后，按响应 sink 驱动 io_in_e_valid/io_in_e_bits_sink（覆盖低 4 位匹配值、不同 sink 延迟与重复有效拍），保持若干拍后停止，再发起后续需
    grant 的请求观察槽复用
  expected: 候选行为：io_in_e_valid 有效时仅以 sink[3:0] 匹配 16 项 inflightGrant 中对应项并在上升沿清零其 valid，sink[7:4] 不参与解码；E 不产生新的 D 响应；未匹配/重复
    E 不误释放其他 sink；被释放 grant 后可再次分配并交付新响应
  oracle: 响应/ack 历史与设计规格 FC-E-ACK（由 inputs/rtl/GrantBuffer.sv#L467-L562 推导，候选 inferred）；sink[7:4] 语义、未匹配/重复 GrantAck 合同缺失（OP-E-SINK）；inflightGrant
    不直接导出，只能由后续 sink 复用与响应间接观察
  completion: 核对 E 有效沿后无新 D 响应，借助后续 grant 分配/sink 复用在有界窗口内观察目标 grant 释放而不误释放其他 sink；高 4 位与乱序/重复规则保持 gap
  status: active
- id: S-HIT-READ-AFTER-WRITE
  requirement: FC-HIT
  stimulus: 先以合法写请求在指定 set/way 建立已知数据并完成，再对同地址发起读、第二次不同数据写与再次读，同时对相邻 way（不同 tag 同 set）与相邻 set 发起访问；每拍记录地址、数据与身份
  expected: 候选行为：命中时按 opcode/param 完成数据读写与 meta 更新，读回最近一次已写数据，地址/身份一一对应；未访问 way 与相邻 set 内容不被破坏；每笔请求在有界窗口内恰有一次响应
  oracle: 独立写/读事务历史与内存字节模型（按地址/way 区分）加设计规格 FC-HIT 候选语义（由 Directory.sv#L994-L1000/L1441-L1447/L2034-L2069 与 DataStorage.sv#L307-L339
    推导，inferred）；完整目录一致性状态机、meta 字段与 ECC 合同缺失
  completion: 按独立地址/数据历史逐字段比较命中响应数据与写后读回，确认未访问 way 未被改动且全部请求结清；meta/ECC 内部语义保持 gap 不能算通过
  status: active
- id: S-MISS-MERGE-SAME-LINE
  requirement: FC-MISS-MERGE
  stimulus: 在目标 line 未命中时连续接受多笔访问同一 line 的合法请求（不同 sourceId/opcode，2..N 笔），保持 MSHR 可用，再由 CHI 对端提供合法 refill 数据；记录每笔请求接受顺序与 refill
    内容
  expected: 候选行为：同 line 请求合并到已分配 MSHR，只发起一次取数；无空闲 MSHR 时背压而非静默丢弃；refill 后每个合并请求按其身份获得恰好一次响应，不重复取数、不丢请求
  oracle: 请求接受历史、refill 数据模型与设计规格 FC-MISS-MERGE 候选规则（由 MSHRCtl.sv#L3230-L3713/L11021 与 SinkC.sv#L173-L236 推导，inferred）；MSHR
    分配/合并/hazard/释放合同缺失，内部 MSHR 状态不直接导出
  completion: 对账已接受请求数与最终响应数，确认一次取数且每笔恰有一次响应；在由 MSHR 深度与流水推导的有界窗口内全部结清
  status: active
- id: S-MISS-CAPACITY-16
  requirement: FC-MISS-MERGE
  stimulus: 在合法前态下依次发起 17 笔可区分缺失请求占满 16 项 MSHR（不同 line），观察第 17 笔入口与背压；随后通过 CHI 完成一笔 refill 释放 MSHR 并观察第 17 笔进展
  expected: 候选行为：前 16 笔分配 MSHR 并等待回填；无空闲时第 17 笔被背压而不静默丢弃或覆盖已有 MSHR；释放一个 MSHR 后第 17 笔被接受并最终恰有一次响应
  oracle: 请求历史账本与设计规格 FC-MISS-MERGE 候选容量行为（由 MSHRCtl.sv#L3230-L3713 推导，inferred）；满额时背压/拒绝策略与同 line 排序合同缺失
  completion: 核对 16 笔分配与第 17 笔背压/恢复，再对账全部 17 笔响应恰好一次；策略未确认部分保持 gap
  status: active
- id: S-REFILL-BASIC
  requirement: FC-REFILL
  stimulus: 对一笔已发出缺失请求，由 CHI 对端驱动合法 RXRSP 与 RXDAT 多拍（dataID==0 首拍、dataID==2 末拍），数据内容逐拍可区分；随后观察 refill 缓冲写入、最终 D/B 响应与 io_dataRefill_valid/latency
  expected: 候选行为：valid-only 的 RXRSP/RXDAT 按 txnID[7:0] 匹配 MSHR；dataID==0 记 first、dataID==2 记 last，beatMask={last,first}，各拍数据写入对应
    refill 缓冲并在完成后回填目录/数据；等待请求者获得完整数据响应；io_dataRefill_valid 与 latency 反映该回填事件
  oracle: 独立内存数据模型提供逐字节期望，协议行为来自设计规格 FC-REFILL 与 RXDAT.sv#L31-L80（候选 inferred）；refill 协议、拍序、latency 定义缺失
  completion: 将回填后响应数据与独立内存模型逐拍/逐字节比较，确认 io_dataRefill 事件与回填完成对应；在有界窗口内等待请求者恰有一次响应
  status: active
- id: S-REFILL-POISON
  requirement: FC-REFILL
  stimulus: 在缺失事务回填过程中由 CHI 对端驱动带 respErr=2/3、逐字节 dataCheck 错误或 poison 的数据拍，覆盖多拍中间拍与末拍；观察最终响应错误标志与回填数据
  expected: 具体 poison/corrupt 如何传播到目录数据、等待请求者响应与 io_error 尚无独立依据；候选期望为 corrupt 由 respErr==2/3、dataCheck 校验或 poison 组合生成并传播到对应请求者，不得静默丢弃错误
  oracle: 尚无独立 CHI 数据错误/poison 合同；仅 RTL 候选（RXDAT.sv#L77-L80），不能作为确认的 oracle
  completion: 需先确认 CHI respErr/dataCheck/poison 传播合同，再补成对合法激励与错误响应比较；本轮不声称已验证
  status: deferred
  reason: CHI 数据通道 respErr/poison/dataCheck 语义合同缺失；取得合同前无法定义独立 expected，保留 deferred 与 gap
- id: S-RELEASE-WRITEBACK
  requirement: FC-RELEASE
  stimulus: 先以合法写请求建立指定 line 的脏数据并完成，再通过合法替换/释放流量触发该 line 的写回；观察 TXDAT 输出数据/身份、后续访问以及 replacer/way 复用行为
  expected: 候选行为：需要写回的脏数据经 release 缓冲（MSHRBuffer_1）和 TXDAT 发出，写回数据与独立脏数据历史一致；写回完成前不复用该 way；后续访问不读到旧/被覆盖数据
  oracle: 独立写事务历史与设计规格 FC-RELEASE 候选规则（由 SinkC.sv#L3118-L3119 与 MSHRBuffer_1/TXDAT.sv 推导，inferred）；替换算法与写回完成判据缺少独立合同
  completion: 逐字段比较 TXDAT 写回数据与独立脏数据，确认每次替换/释放只写回一次且有界窗口内结清；replacer/way 复用时机未确认处保持 gap
  status: active
- id: S-REL-REUSE-RACE
  requirement: FC-RELEASE
  stimulus: 在脏 line 写回尚未完成（TXDAT 背压或未完成）时，对同一 set 的另一 way 发起访问与地址复用，观察 whether 未完成写回的 way 被重新分配
  expected: 合同未确认：候选行为要求写回完成前不复用尚未完成写回的 line；若发生提前复用则可能丢失脏数据，当前缺少独立合同判定正确策略
  oracle: 尚无独立替换/写回完成合同；只有 RTL 候选观察
  completion: 需替换策略与 way 复用时机合同，补成对合法调度并比较；本轮不声称已验证
  status: deferred
  reason: 替换策略、写回完成判据与 way 复用边界合同缺失；无法构造有依据的独立 expected
- id: S-TXREQ-FIELDS
  requirement: FC-TX-REQ
  stimulus: 通过合法缺失/写回/维护流量产生待发 CHI 请求；对 io_out_tx_req_ready 施加背压后恢复，记录每笔待发请求的 opcode/addr/attr/order/txnID/NID/pCrdType 等可观察字段与内部产生事件
  expected: 候选行为：只有 io_out_tx_req_valid && io_out_tx_req_ready 上升沿计为交付一次；addr={deq_addr[45:6],2'h00,deq_addr[5:0]}（sliceId=2'h0）；背压期间
    valid 与 payload 保持稳定且不丢包、不重复；每笔待发请求在 16 项 TXREQ 队列深度加流水窗口内恰好交付一次
  oracle: 独立待发事务历史与设计规格 FC-TX-REQ 候选字段映射（由 TXREQ.sv#L103-L176 与 Slice.sv#L2875-L2877 推导，inferred）；CHI opcode/order/attr/txnID/NID/pCrdType
    编码合同缺失
  completion: 对账待发事务与 TXREQ 握手，核对地址映射、次数与背压稳定性；16 项队列加有界窗口内未交付或重复交付即失败；未确认 CHI 编码只作候选或 gap
  status: active
- id: S-TXREQ-CONCURRENT
  requirement: FC-TX-REQ
  stimulus: 在合法前态下同时产生 pipeline 类与 MSHR 类待发请求（pipeReq 与 mshrReq 并发），持续对 TXREQ ready 施加背压并在不同时序恢复
  expected: 候选行为：pipeReq 与 mshrReq 均在 16 项队列内按时序交付，不丢失/重复；候选优先级为 pipeReq 优先且 mshrReq_ready=~pipeReq_valid&~inflight[4]；内部优先级仅能由输出顺序间接推断
  oracle: 独立待发事务历史与设计规格 FC-TX-REQ 候选规则（inferred）；内部 pipeReq/mshrReq 仲裁优先级与 CHI 保序合同缺失，不能直接观察内部 ready
  completion: 对账全部待发请求与 TXREQ 握手次数/身份/顺序，确认无丢失或重复；内部优先级与保序按 gap 记录
  status: active
- id: S-TXRSP-DELIVER
  requirement: FC-TX-RSP-DAT
  stimulus: 通过合法 snoop/缺失响应事务触发需经 TXRSP 发送的响应；对 io_out_tx_rsp_ready 施加背压后恢复，覆盖多笔并发响应与不同 tgtID/txnID/dbID/respErr/resp/fwdState/cBusy/pCrdType
  expected: 候选行为：每个待发响应经 16 项响应队列在 valid&&ready 上升沿交付一次，字段与对应事务身份一致且不重复、不丢失；背压期间 valid 与字段保持稳定；TXRSP 受 pipeStatusVec 在途计数约束
  oracle: 独立待发响应事务历史与设计规格 FC-TX-RSP-DAT 候选身份映射（由 TXRSP.sv#L2-L54 与 Queue16_CHIRSP.sv 推导，inferred）；CHI 响应字段编码与 pipeStatusVec
    语义合同缺失
  completion: 在 16 项队列深度加有界窗口内对账每笔响应恰好一次且 txnID/dbID/tgtID 与独立历史匹配；字段语义未确认处保留 gap
  status: active
- id: S-TXDAT-WRITEBACK
  requirement: FC-TX-RSP-DAT
  stimulus: 触发需要经 TXDAT 发送的数据写回/转发（多拍、不同 dataID/be/poison 组合），对 io_out_tx_dat_ready 施加背压后恢复，并记录独立数据历史
  expected: 候选行为：每个数据拍在 valid&&ready 上升沿交付一次，多拍按序发送且身份（txnID/tgtID/dbID）对应同一事务；不重复、不丢失；背压期间稳定；data/be/dataCheck/poison 与内部状态对应
  oracle: 独立脏数据/转发历史与设计规格 FC-TX-RSP-DAT 候选行为（由 TXDAT.sv#L46-L70 与 Queue16_DSBeat.sv 推导，inferred）；dataSource/dataID/be/dataCheck/poison
    语义合同缺失
  completion: 对账每笔写回事务的多拍数量、顺序、身份与数据内容并在 16 项队列加有界窗口内结清；未确认字段语义保留 gap
  status: active
- id: S-PCRD-QUERY-GRANT
  requirement: FC-PCRD
  stimulus: 发起使用 pCrd 的合法缺失/维护事务，覆盖 pCrdType 多类与 grant 立即/延迟回流；在 16 路 io_pCrd_k_query_valid/bits_pCrdType/bits_srcID 上记录查询，并在对应
    io_pCrd_k_grant 回流后观察后续请求进展
  expected: 候选行为：每路查询与 grant 一一配对，credit 消耗与回流守恒，不超额使用、不丢失 grant；query 的 pCrdType/srcID 与待发事务对应；grant 未回流前相应请求受限而不越权发出
  oracle: 独立 credit 账本（按路/类型/source 建立）与设计规格 FC-PCRD 候选行为（由 MSHRCtl.sv#L3689-L3713/L11017-L11020 推导，inferred）；CHI pCrdType
    编码、每事务消耗数与 grant 时序合同缺失
  completion: 逐路核对 query 与 grant 配对及账本守恒，并在有界窗口内确认全部已接受事务完成；credit 规则未确认处保留 gap
  status: active
- id: S-PCRD-ALL16
  requirement: FC-PCRD
  stimulus: 并发占满 16 个 MSHR，分别在各路触发 pCrd 查询，覆盖 io_pCrd_0..15 全部通道同时有效以及 grant 延迟回流
  expected: 候选行为：16 路 pCrd 与 16 个 MSHR（mshrs_0..15）一一对应，各路 query_valid/bits_pCrdType/bits_srcID 独立且与自身 MSHR 事务对应；各路 grant
    回流只影响对应路，不串扰或泄漏
  oracle: 独立 16 路映射与 credit 账本加设计规格 FC-PCRD 候选（inferred）；端口与 MSHR 的实例映射及 credit 语义缺少独立合同
  completion: 核对 16 路各自查询/grant 与事务对应关系及无串扰，在 16 MSHR 深度加有界窗口内全部结清；授权时序与 credit 单位按 gap
  status: active
- id: S-RXSNP-ACCEPT
  requirement: FC-RX-SNP
  stimulus: 远端按 CHI 驱动 RXSNP 合法 snoop 帧（多类 opcode，含 retToSrc/doNotGoToSD 位，45-bit addr 可区分 tag/set/off），保持 valid 直到 io_out_rx_snp_ready=1
    并完成握手，随后观察后续 TXRSP/TXDAT/L1 响应
  expected: 候选行为：仅在 io_out_rx_snp_valid && io_out_rx_snp_ready 上升沿接受一次；addr[44:0] 映射 tag=addr[44:15]、set=addr[14:5]、off={addr[2:0],3'h0}，addr[4:3]
    不进入映射；接受后按 opcode/位标志生成所需转发或响应，不丢失、不重复
  oracle: 独立 snoop 事务历史与设计规格 FC-RX-SNP 候选地址映射（由 RXSNP.sv#L853-L855/L1173-L1198 推导，inferred）；CHI snoop 协议响应义务、retToSrc/doNotGoToSD
    语义与地址对齐合同缺失（OP-SNP-ADDR）
  completion: 核对握手接受次数与地址位段映射，并在有界窗口内观察对应响应/转发；snoop 语义与 addr[4:3]/对齐规则保持 gap
  status: active
- id: S-RXSNP-CONCURRENT
  requirement: FC-RX-SNP
  stimulus: 在本地请求访问某 line 的在途过程中，由远端驱动同 line 与相邻 line 的并发 RXSNP snoop，覆盖多种 opcode 与 retToSrc，观察冲突、转发与最终响应
  expected: 需 CHI snoop 并发与一致性状态合同确定：在途缺失、命中脏/净、refill 期间收到 snoop 时应产生何种转发与响应尚未确认；候选实现以 msInfo set/reqTag 匹配生成 snpHitRelease
    等掩码
  oracle: 尚无独立一致性与 snoop 并发合同；仅 RTL 候选（RXSNP.sv#L1173-L1198）
  completion: 需 CHI snoop 协议与一致性状态机合同后，构造合法并发历史并定义 expected；本轮不声称已验证
  status: deferred
  reason: CHI snoop 并发处理与一致性状态转移合同缺失；无法定义有独立依据的 expected
- id: S-RXRSP-MATCH
  requirement: FC-RX-RSP
  stimulus: 在存在匹配在途事务（txnID[7:0]=mshrId）时，由远端驱动无 ready 的 RXRSP（不同 opcode/respErr/resp/srcID/dbID/pCrdType），覆盖成功与错误响应；同时保持另一笔不同在途事务作对照
  expected: 候选行为：RXRSP 为 valid-only 输入、DUT 不能反压；按 txnID[7:0] 匹配并更新对应 MSHR，opcode/respErr/resp 经协议路径传播到最终响应，不破坏其他在途事务；respErr
    错误应传播到对应请求者而非被吞掉
  oracle: 独立在途事务历史与设计规格 FC-RX-RSP 候选身份匹配（由 RXRSP.sv#L1-L32 推导，inferred）；CHI 响应 opcode/respErr/重试语义与未匹配响应处理合同缺失
  completion: 核对匹配在途事务的最终结果与错误传播、其他事务不受影响；成功与错误响应均须观察到；未确认编码与重试规则保持 gap
  status: active
- id: S-RXRSP-RETRY
  requirement: FC-RX-RSP
  stimulus: 对在途事务驱动带 retry 语义的 RXRSP 以及重复/迟到/不对应 txnID 的 RXRSP，观察事务是否重发、如何结束以及是否影响其他事务
  expected: 合同未确认：重试与未匹配 RXRSP 的合法序列、重发次数/身份、迟到响应处理均缺少独立依据；候选实现可能按 MSHR 状态忽略或更新
  oracle: 尚无独立 CHI 响应/重试合同；仅 RTL 候选
  completion: 需 CHI 响应/重试合同与未匹配处理规则后补成对实验；本轮不声称已验证
  status: deferred
  reason: CHI RXRSP 重试/未匹配/迟到处理合同缺失；无法定义独立 expected 与 completion 判据
- id: S-RXDAT-MULTIBEAT
  requirement: FC-RX-DAT
  stimulus: 在存在等待数据的在途事务时，由远端驱动无 ready 的 RXDAT 多拍（dataID==0 首拍、中间拍、dataID==2 末拍），每拍带 256-bit 可区分数据、be、dataCheck 与 poison；记录逐拍数据并观察
    refill 与最终响应
  expected: 候选行为：RXDAT 为 valid-only、DUT 不能反压；按 txnID[7:0] 匹配 MSHR，first=(dataID==0)、last=(dataID==2)、io_in_valid=(first|last)&valid；256-bit
    数据拍经 refillBufWrite 写入对应缓冲，完成条件满足后回填；最终响应数据与独立内存模型一致
  oracle: 独立逐拍内存数据模型与设计规格 FC-RX-DAT 候选拍序/掩码（由 RXDAT.sv#L31-L80 推导，inferred）；dataID 中间拍、be/dataCheck/poison 与完成判据合同缺失
  completion: 按独立内存模型比较写入数据与最终响应，确认 first/last 边界与拍数对应；中间拍/字节使能/dataCheck/poison 传播保留 gap
  status: active
- id: S-HINT-EVENT
  requirement: FC-L1HINT
  stimulus: 触发候选 hint 事件：channel[0] 且 opcode 为 1/4/5/8 的任务（含 mergeA opcode 4/5 与 sinkC hint），并对 io_l1Hint_ready 先背压后恢复；覆盖
    16 项 hintQueue 与 2 项 s1Queue 占用，记录事件 sourceId
  expected: 候选行为：io_l1Hint_valid 仅在 io_l1Hint_valid && io_l1Hint_ready 上升沿交付一次；hint 由 CustomL1Hint 经 s1Queue/hintQueue/3 路仲裁入队，retry_s2
    时抑制；sourceId=内部 source-8'h40，isKeyword/hasData 来自队列项，isDcache=(source[7:6]==2'b01 && source[5:0]<6'h24)；背压期间 valid/字段保持稳定
  oracle: 独立请求/响应事件历史与设计规格 FC-L1HINT 候选映射（由 CustomL1Hint.sv#L96-L149/L173-L238 与 MainPipe_1.sv#L2969-L3001 推导，inferred）；hint
    产生事件全集、合并/丢弃/retry 规则与延迟合同缺失
  completion: 对账候选事件与 l1Hint 握手次数、字段及背压稳定性；在 hintQueue 深度加流水、有界窗口内核对；未确认的合并/丢弃规则与触发全集保持 gap
  status: active
- id: S-PFTRAIN-EVENTS
  requirement: FC-PF-TRAIN
  stimulus: 通过合法访问触发命中与缺失场景下的预取训练（is_other_train/is_cdp_train）与 CDP 触发器（is_hit_trigger_s5/is_refill_trigger_s5），覆盖不同 pfSource/needT/evict
    tag/set 与命中/回填两条触发源
  expected: 候选行为：io_prefetch_train_valid=is_other_train|is_cdp_train，字段 tag={2'h0,task_s3_bits_tag}/set/needT/source/vaddr/hit/prefetched/pfsource/reqsource/evict*/cdp
    标志来自 s3/s5 训练逻辑；io_cdp_triggers_valid=is_hit_trigger_s5|is_refill_trigger_s5，data 取 hit 时 out_data_s5 或 refill 时 refill_trigger_data_s5；输出无
    ready、按流水拍关系更新
  oracle: 独立访问/命中/回填历史与设计规格 FC-PF-TRAIN 候选事件映射（由 MainPipe_1.sv#L4415-L4447/L2153-L2184 推导，inferred）；预取训练/CDP 事件定义、字段语义与保持时序合同缺失
  completion: 核对每次候选训练/触发事件的有效拍、字段与事件源对应，并有界窗口内无额外事件；语义未确认处保留 gap
  status: active
- id: S-PFRESP-FROML2PFT
  requirement: FC-PF-RESP
  stimulus: 经 prefetch_req 发起 pfSource∈{8,9}（fromL2pft）与 pfSource∉{8,9} 的预取请求，并同时发起普通 A 请求作对照；让这些请求完成并在 prefetch_resp 与 D
    通道采样，记录每个请求的 opcode/fromL2pft/source 身份
  expected: 候选行为：GrantBuffer 内 10 项 pftRespQueue 在 io_d_task_valid 且 task_opcode==4'h2 且 task_fromL2pft 时入队，仅在 io_prefetch_resp_valid
    && io_prefetch_resp_ready 上升沿出队交付一次；opcode==2 且非 mergeA 的预取响应不进入 D 通道 grantQueue，D 不重复交付该响应；非 fromL2pft 请求不进入 prefetch_resp
    通道；每笔 fromL2pft 预取恰有一次 prefetch_resp 或非误交付
  oracle: 独立预取请求历史与设计规格 FC-PF-RESP 候选判据（由 GrantBuffer.sv#L318-L319/L976-L985/L1009-L1019/L1097-L1100 与 Slice.sv#L2743-L2744
    推导，inferred）；prefetch_resp 协议与 D 通道关系合同缺失
  completion: 按预取请求历史对账 prefetch_resp 与 D 握手，确认 fromL2pft 请求恰在 prefetch_resp 交付一次、非 fromL2pft 不进入、D 不重复；10 项队列深度加有界窗口内未交付即失败
  status: active
- id: S-PFRESP-BACKPRESSURE
  requirement: FC-PF-RESP
  stimulus: 连续发起多笔 fromL2pft 预取请求并持续拉低 io_prefetch_resp_ready 直到 10 项 pftRespQueue 接近/达到满，再恢复 ready；同时在队列占用期间发起 A/B/C 通道请求观察入口背压与恢复
  expected: 候选行为：背压期间 prefetch_resp valid 与 payload 保持稳定；队列占用计入 sink 入口阻塞阈值（>9 或 >8 分支）时对 sink 请求入口施加反压而不静默丢弃已接受请求；恢复 ready
    后全部已入队响应按序各交付一次
  oracle: 独立预取请求与 ready 历史加设计规格 FC-PF-RESP 候选队列/阈值（inferred）；队列占用对 A/B/C 入口的精确背压语义与阈值分支合同缺失
  completion: 记录队列占用与入口 ready 变化，确认恢复后全部响应恰好一次且无丢失；10 项队列深度加有界窗口内结清；阈值分支语义保持 gap
  status: active
- id: S-ERR-EVENT
  requirement: FC-STATUS-PERF
  stimulus: 通过合法访问触发主流水线 error_valid 事件（含可用地址字段），在事件前后施加 reset 分别在空闲与有事件时观察 io_error_valid/io_error_bits_valid/io_error_bits_address
  expected: 候选行为：io_error_valid 为主管线 error_valid 的单级打拍，异步复位为 0；io_error_bits_valid/address 为单级打拍但无复位；address={task tag[29:0],set[9:0],off[5:0]}（46-bit）；事件拍关系为单拍延迟，reset
    仅清零 error_valid
  oracle: 独立触发事件与地址历史加设计规格 FC-STATUS-PERF 候选打拍关系（由 Slice.sv#L2143-L2187 与 MainPipe_1.sv#L2155-L2183 推导，inferred）；error 触发定义与
    46-bit 地址编码合同缺失（OP-ERR-ADDR）
  completion: 核对 error_valid 脉冲与事件单拍延迟、reset 清零行为及 address 位段候选映射；事件定义/地址宽度语义保持 gap
  status: active
- id: S-REFILL-L2MISS-PERF
  requirement: FC-STATUS-PERF
  stimulus: 发起 reqSource∈{2,3} 的合法缺失并保持 MSHR 在途，观察 io_l2Miss；经 CHI 完成回填时观察 io_dataRefill_valid/latency 与 io_perf_0/1/3..16
    在已知事件后的脉冲；覆盖多个 MSHR 同时活动与事件释放
  expected: 候选行为：io_l2Miss 为 16 个 MSHR 中任一 status_valid&channel[0]&reqSource∈{2,3} 的 OR，MSHR 结束/不匹配时撤销；io_dataRefill_valid/latency
    来自 MSHRCtl 对 16 MSHR 的 OR 与优先级选择；io_perf_0/1/3 来自 MSHRCtl、4..16 来自 MainPipe_1，内部 2 级加顶层 2 级共 4 拍延迟，无 io_perf_2
  oracle: 独立在途 MSHR/事件历史与设计规格 FC-STATUS-PERF 候选映射（由 MSHRCtl.sv#L14115-L14166 与 Slice.sv#L2143-L2187/L10630-L10648 推导，inferred）；perf
    事件定义、采样窗口、l2Miss/error 触发与延迟合同缺失（OP-PERF）
  completion: 核对 l2Miss 随 MSHR 活动的置位/撤销、dataRefill 与回填对应、perf 4 拍延迟候选关系；事件定义与计数语义保持 gap
  status: active
- id: S-RESET-IDLE-RECOVER
  requirement: FC-RESET
  stimulus: 在空闲状态施加 reset 并保持多拍后释放，检查顶层可复位寄存器相关输出（io_error_valid、releaseBufResp 相关）初值；随后发起一笔合法新事务并观察完成
  expected: 候选行为：reset 为异步高有效并分发到全部子模块；明确复位的寄存器（io_error_valid_REG、releaseBufResp_s3_valid_REG、L2Slice 请求控制寄存器、各流水/队列 valid）回
    0；复位释放后新事务按正常流程完成；SRAM 存储阵列无复位、初值未知，不作为确定期望
  oracle: 独立复位序列与设计规格 FC-RESET 可复位寄存器清单（由 Slice.sv#L2143-L2152、L2Slice.sv#L111-L144、Directory.sv#L1441-L1447、DataStorage.sv#L307-L321
    推导，inferred）；复位类型/脉宽/释放沿合同缺失
  completion: 核对重置输出初值与复位后一笔新事务完成；SRAM 阵列初值与在途取消保持 gap/out-of-domain，不把未定义初值当确定期望
  status: active
- id: S-RESET-INFLIGHT
  requirement: FC-RESET
  stimulus: 在有在途请求/MSHR 与未结清 CHI 事务时施加并释放 reset，随后观察旧事务是否取消、是否产生迟到响应、复位后新事务与旧 txnID 是否混淆
  expected: 合同未确认：在途请求、MSHR 分配、refill/release 缓冲与缓存状态的复位取消边界、迟到 CHI 响应处理和复位后不变量均无独立依据；候选实现仅复位控制寄存器，不能推断旧事务一定被取消或一定继续
  oracle: 尚无复位取消与迟到响应合同；仅 RTL 可复位寄存器清单
  completion: 需设计 owner 确认在途取消/迟到响应/复位后不变量，再补成对实验；本轮不声称已验证
  status: deferred
  reason: 在途取消边界、迟到响应与复位后不变量未确认（FC-RESET next_action）；无法定义独立 expected
- id: S-BIST-SELECT
  requirement: FC-BIST
  stimulus: 按候选 bore 协议驱动 boreChildrenBd_bore_* 与 sigFromSrams_*，覆盖 mbist_all=1、mbist_array 在 0x11..0x22（含 0x11..0x1A 与 0x1B..0x22
    两段）以及非选通值；在请求/响应各拍采样 ack/outdata 与子管线 childBd_*
  expected: 候选行为：外部 bore 时钟控制信号按实例透传到 18 组 SRAM；mbistPl 在 mbist_all 或 mbist_array∈0x11..0x22 时置 activated，并分发到 pipeline_0（0x11..0x1A，arrayReg[4:0]、addr[9:0]/addr_rd[9:0]
    截断）或 pipeline_1（0x1B..0x22，保留 6-bit array、13-bit addr、137-bit indata/be[0]）；mbist_ack=reqReg&(ack0|ack1)；outdata 仅在 activated
    时更新；reset 清零 mbist 控制寄存器；非选通值不产生 ack/outdata 更新
  oracle: 独立 bore/MBIST 序列与设计规格 FC-BIST 候选选通/打拍规则（由 L2Slice.sv#L84-L215 推导，inferred）；完整 MBIST 数据比对、array 映射与 bore 协议缺少 DFT
    合同（OP-BIST-PIPE0）
  completion: 核对选通条件、两段管线、ack/outdata 关系与 reset 清零；在管线深度加有界窗口内每个已选通请求获 ack；非选通无 ack；truncation 与完整数据比对保持 gap
  status: active
```
