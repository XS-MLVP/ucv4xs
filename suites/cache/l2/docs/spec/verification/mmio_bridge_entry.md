
# mmio_bridge_entry 验证规格

本文件对应当前验收对象 `l2/mmio_bridge_entry`、`public-9b0eeb0a5` / `DefaultConfig` 和原生顶层 `MMIOBridgeEntry`。行为族、要求与检查点沿用当前设计规格中的 8 个 `G-*`、24 条 `MMIO-*` 和 26 个 `C-*` 标识；依据仍为 18 条 `inferred`、6 条 `open`、0 条 `confirmed`。本阶段只把每项要求细化为合法候选历史、结果域、独立判据、完成义务和范围处置，不记录尚未执行的 `pass` 或 `fail`。

`previous_project` 中的旧验证规格只作为场景切分、正反对照和判别性输入的只读参考。旧基线的 437 行 RTL、SHA-256 `2926aad7...`、firtool `1.149.0`、旧原生包、旧运行回执、旧覆盖与历史 `INCOMPLETE` 结论均不迁移为当前证据。当前基线的新 RTL 为 439 行、SHA-256 `e6e32625...`、firtool `1.162.0`。本轮复用场景形状时已按当前设计规格同步三处语义：复位后公开首发恢复 `allowRetry=1, pCrdType=0`；RXRSP 门关闭、`valid=0` 或码不匹配只禁止 RXRSP 引起的改写，独立 `io_pCrd_grant` 仍按信用规则更新；TXREQ 属性按当前 `order={1,~MM}`、`device=~MM`、`ewa=NC|MM` 计算。

## 接口角色与事件语义

本规格用硬件事务描述刺激与检查，不把测试函数或事务 API 名当作 DUT 行为。生产者、接收端和父级接口角色如下：

| 角色 | 驱动端口 | 观察端口 | 交易分类 |
| --- | --- | --- | --- |
| 上游请求生产者 | `io_req_valid`、`io_req_bits_*` | `io_req_ready` | 仅非复位上升沿前双高建立新 UID；`ready` 本身是组合电平，不是事件。 |
| 上游响应消费者 | `io_resp_ready` | `io_resp_valid`、`io_resp_bits_*` | 仅上升沿前双高消费一次；阻塞期 `valid` 是保持电平。 |
| CHI TXREQ 接收端 | `io_chi_tx_req_ready` | `io_chi_tx_req_valid`、`io_chi_tx_req_bits_*` | 仅上升沿前双高计一次发送尝试；同 UID 可因 RetryAck/grant 产生多个 attempt。 |
| CHI TXDAT 接收端 | `io_chi_tx_dat_ready` | `io_chi_tx_dat_valid`、`io_chi_tx_dat_bits_*` | 写数据为一次握手；`valid` 是资格电平，DBID 到来后的沿后资格才可上升。 |
| CHI RXRSP 生产者 | `io_chi_rx_rsp_valid`、`io_chi_rx_rsp_bits_*` | 无 `ready`、无接纳脉冲 | RXRSP 是单沿投递事件，只能由既有发送历史与沿后公开后果间接判读，不虚构握手。 |
| CHI RXDAT 生产者 | `io_chi_rx_dat_valid`、`io_chi_rx_dat_bits_*` | `io_chi_rx_dat_ready` | 上升沿前双高接收整拍；`ready=0` 时生产者是否必须保持全部载荷属于开放的生产者合同。 |
| 信用与父级控制源 | `io_pCrd_grant`、实时 `io_id` | `io_pCrd_query_valid`、`io_pCrd_query_bits_*`、`io_waitOnReadReceipt`、`io_isRead` | query、读等待、分类是保持电平；`io_id` 到 TXREQ `txnID` 是组合传播。 |
| 时钟与异步复位源 | `clock`、`reset` | 全部公开输出 | 状态在 `clock` 上升沿变化；高有效 `reset` 异步作用于控制状态，复位期入口双高不建立 UID。 |

每个受控上升沿先冻结沿前全端口快照 `N^-`，再冻结沿后稳定快照 `N^+`。`N^-` 决定该沿是否发生双高、投递、组合输入值及旧响应消费载荷；`N^+` 决定更新后的资格、电平、阻塞载荷和新响应呈现。入口接受不在同一沿直通 TXREQ、TXDAT、RXDAT 或上游响应。例外是 `io_chi_tx_req_bits_txnID` 在有效窗口内实时跟随 `io_id`，以及输出字段由已锁存请求和已记录返回元数据组合生成。

候选正常历史从复位释放后的空槽开始：读 `opcode=0x4`，写 `opcode=0x0/0x1`，先发生入口双高，再发生 TXREQ 双高，最后由匹配返回完成。上游或对端在背压窗口保持 `valid` 与有意义载荷。保留码、重复或跨类改写、提前 RXDAT、零 mask、错误注入及无独立确认的边值只取得诊断或 `uncertain` 作用域，不冒充当前合法生产域。六个 `deferred` 场景保留 `OPEN-CONTRACT`、`OPEN-INTEGRATION` 的证据缺口。

每个入口双高建立独立 UID；首发、受信重发、数据接受、RXRSP 公开后果、响应消费、释放和后继接受分别记账。`io_req_ready` 在最后义务满足沿后的 `N^+` 恢复，下一笔最早在再下一上升沿接受。局部完成要求在计划交付最后欠项后观察两个静默沿查重复；该有限窗口只核对本层，不证明系统公平性。

## 行为分类与结果域

下表是 8 个行为族到场景的索引。每格对应下方 YAML 中唯一的 `S-*`；正常、等待/替代、范围缺口分开，不以“其他”兜底。

| 行为族 | 正常完成或正确呈现 | 等待、先后、边界或替代结果 | 未证明、不适用或出域 |
| --- | --- | --- | --- |
| `G-INGRESS` | `S-ENTRY` 单条目接受、锁存、满槽拒绝和后继 | `S-ENTRY` 读写互换、背压争用；`S-ENTRY-RESERVED` 保留码诊断 | `S-LEGAL-INPUT` 缺真实 producer 合法域和等待保持 |
| `G-TXREQ` | `S-TXREQ-FIELDS` 首发字段；`S-TXREQ-EDGE` 一次真实发送 | `S-TXREQ-ID-LIVE` 实时 ID 组合传播；`S-TXREQ-EDGE` 背压与重发 | `S-PARENT-CREDIT-ID` 缺父级全宽 ID、重拼接与稳定窗 |
| `G-RETURN` | `S-RSP-WRITE` 合并码；`S-RSP-RECEIPT` 匹配回执 | `S-RSP-GATE` 有效、无效、早到、关门；`S-RSP-WRITE` 分离码；`S-RSP-REWRITE` 开门改写与关门禁止；`S-RSP-RECEIPT` 与数据、消费交叉 | `S-PARENT-RETURN` 缺返回身份、去重、最早拍和真实 RXDAT 保持 |
| `G-CREDIT` | `S-REISSUE` 同 UID 受信重发 | `S-CREDIT-WAIT` 同沿、延后、缺席和早到 grant；`S-REISSUE` 背压 | `S-PARENT-CREDIT-ID` 缺 grant 归属与多事务仲裁 |
| `G-WRITE` | `S-TXDAT-BYTES` 四 lane、字节掩码、校验和公开元数据 | `S-TXDAT-EDGE` DBID 资格、背压及纯完成相交；`S-TXDAT-BYTES` 零 mask、corrupt 诊断 | `S-PROTOCOL-FIELDS` 缺完整 flit、语义字节与消费者精度 |
| `G-READ` | `S-RXDAT-EDGE` 合资格整拍；`S-RXDAT-LANE` 四 lane；`S-RX-ERROR-DAT`、`S-RX-ERROR-RSP` 单源错误 | `S-RXDAT-EDGE` 早到与重复诊断；`S-RXDAT-HOLD` 等待保持；`S-RX-ERROR-PRIORITY` 同沿、跨沿、黏滞清理 | `S-PARENT-RETURN` 缺生产者合法性；`S-PROTOCOL-FIELDS` 缺错误与读回精度条款 |
| `G-RESULT` | `S-PRESENT` 读写条件呈现；`S-CONSUME` 唯一消费；`S-RELEASE` 释放与后继 | `S-PRESENT` 三种写欠项；`S-CONSUME` 背压及回执交叉；`S-RELEASE` 晚回执和同沿 | `S-PRESENT-DBID-ONLY` 不适用；`S-PARENT-PROGRESS` 缺系统时限与公平性 |
| `G-RESET` | `S-RESET-LOCAL` 异步撤销和恢复 | `S-RESET-LOCAL` 在途撤销、复位期 valid 边界 | `S-RESET-ISOLATION` 缺跨世代终态；`S-RESET-FLUSH` 属父级出域 |

## 功能覆盖采样接口

`coverage.CoverageMonitor` 每个真实 DUT 实例只建立一个，并由环境把同一个已比较快照交给它。普通上升沿用 `sample_cycle(edge, before, after, checked=...)`：`before` 是沿前 `N^-` 冻结的全端口快照，`after` 是沿后 `N^+` 稳定快照，`edge` 单调递增；`checked` 只列入本沿相关字段、相位、有效条件及历史确实通过独立比较的 checkpoint。未比较的周期传空集合，仍推进 UID 与事件历史，但不增加任何 bin。跨组合沿变化由 `sample_live_id` 核对；异步复位由 `sample_reset` 在真实复位断言沿核对稳定资格后采样。

| 覆盖组 | 检查点、场景及采样入口 |
| --- | --- |
| `G-INGRESS` | `C-ENTRY`/`S-ENTRY` 在 `N^-` 观察入口 double-high、`opcode` 和分类，在 `N^+` 核对锁存资格与释放后真实后继接受；`C-ENTRY-DIAG`/`S-ENTRY-RESERVED` 由同一 UID 的响应与 TXREQ 相对顺序及最终释放归类。 |
| `G-TXREQ` | `C-TXREQ-FIELDS`/`S-TXREQ-FIELDS` 在首发窗口比较锁存字段与 `io_id` 固定项，`S-TXREQ-ID-LIVE` 经 `sample_live_id` 比较实时的 `txnID` 变化与其余字段稳定；`C-TXREQ-EDGE`/`S-TXREQ-EDGE` 依据 `N^-` 双高、远端 ready 和 `N^+` 资格记录每次真实 attempt。 |
| `G-RETURN` | `C-RSP-GATE`、`C-RSP-WRITE`、`C-RSP-RECEIPT`、`C-RSP-REWRITE` 分别绑定 `S-RSP-GATE`、`S-RSP-WRITE`、`S-RSP-RECEIPT`、`S-RSP-REWRITE`：记录已建立的发送历史、valid-only 投递、完成/DBID/回执后果和卡住窗口字段是否保持。 |
| `G-CREDIT` | `C-CREDIT-WAIT`/`S-CREDIT-WAIT` 从真实 RetryAck、grant、查询键和 `N^-`/`N^+` 查询状态区分同沿、延后、等待与早到脉冲；`C-REISSUE`/`S-REISSUE` 从同一 UID 的第二次 TXREQ 双高和新 UID 的首发字段归类。 |
| `G-WRITE` | `C-TXDAT-EDGE`/`S-TXDAT-EDGE` 记录 DBID 前的 TXDAT 资格、背压/接受和纯完成相对 TXDAT 的前、同、后次序；`C-TXDAT-BYTES`/`S-TXDAT-BYTES` 在已比较 TXDAT 接受沿由锁存地址、实测 BE 和 mask 归类四 lane、全/稀疏 mask 交叉及公开路由字段，零 mask 与 corrupt 保持独立诊断 bin。 |
| `G-READ` | `C-RXDAT-EDGE`/`S-RXDAT-EDGE`、`S-RXDAT-HOLD` 观察提前、等待保持、首次/重试实际接受和回执后接受；`C-RXDAT-LANE`/`S-RXDAT-LANE` 只在实际消费并比较读数据后按锁存地址归类；`C-RX-ERROR-SOURCES`、`C-RX-ERROR-PRIORITY` 由实际接受/投递的错误源、校验反转、poison、同沿和黏滞历史归类。 |
| `G-RESULT` | `C-PRESENT`/`S-PRESENT` 依 `N^+` 响应资格和读写欠项区分呈现；`C-CONSUME`/`S-CONSUME` 依 `N^-` 阻塞/消费及 `N^+` 撤销；`C-RELEASE`/`S-RELEASE` 只在上一 UID 义务完成、入口重新 ready 且下一沿真实接受时按回执次序或写路径归类。 |
| `G-RESET` | `C-RESET-LOCAL`/`S-RESET-LOCAL` 由 `sample_reset` 观察异步断言前后的控制向量和历史类型；复位期入口 offer 与释放后新 UID 完成分别归类，但不把无效载荷清零当作要求。 |

所有正权重 group、point 与 cross 维持默认 `goal=100` 和 `weight=1`，`G-WRITE.lane_mask` 保留 4×2 共 8 格。`C-LEGAL-INPUT`、`C-PARENT-RETURN`、`C-PARENT-CREDIT-ID`、`C-PROTOCOL-FIELDS`、`C-PARENT-PROGRESS`、`C-RESET-ISOLATION` 没有叶级计分 bin，仅以 `OPEN_CHECKPOINTS` 保留去向。`tests/test_coverage.py` 使用 `capture=False` 辅助组检查定义、正例与错误控制，不产生正式功能覆盖信用。

## 基础事务 API 契约

`env.BridgeEnv` 在既有 `cycle` 检查原语上提供语义入口：`offer(...)` 只表示一次请求发射，`exchange(...)` 表示一个由环境所有且只推进一次的受控上升沿，`finish_transaction(...)` 只在一个已释放事务上执行有界静默尾检查。`ExchangeOutcome` 分别给出 `request_emitted`、`request_accepted`、`response_returned`、`response_consumed`、`finished` 和只读 `progress`；请求发射不等于 DUT 接受，响应返回不等于上游消费，消费也不等于释放。`require_accepted`、`require_response_returned`、`require_response_consumed` 与 `require_finished` 只读取已比较账本，不在失败时推进时钟或清债。测试不得直接写物理引脚或调用额外 `Execution.step`；`expected` 必须由独立 oracle 或下列固定向量提供，不得从 actual 反推。

新事务必须显式提供 `entry_id`，后续沿由 API 按 `(epoch, uid)` 保存并复用；改变待接受或已接受事务的 `entry_id`、缺少 `entry_id`、缺少事务 `uid` 的 peer 事件、未知关键字、缺失必需字段和候选域之外的 opcode、size、对齐、mask 或 completion 均在驱动前拒绝。`Request`、`Completion`、`RxData` 与 `RxResponse` 的未知字段和缺失字段由类型构造器报错，环境不补默认业务字段。当前候选准入域仍只依据 inferred 设计规格；真实 producer 合法域、返回归属和系统终态仍分别由 `S-LEGAL-INPUT`、`S-PARENT-RETURN` 与 `S-RESET-ISOLATION` 保持 open/gap，API 拒绝越域探针不等于关闭这些合同。

后续基础 API 用例的最小候选合法读固定向量如下，作为独立 expected 而非 DUT 输出回填：

- 请求：`uid=91`、`entry_id=1`、`opcode=0x4`、`size=3`、`source=0x15`、`address=0x123456780010`、`mm=false`、`nc=false`、`mask=0xFF`、`data=0`、`corrupt=false`；`Completion(tx_requests=1, rx_data=1, tx_data=0, read_receipt=true, budget=12)`。
- 入口沿：`N^-` 为 `request_ready=true` 的空闲图像；`N^+` 为 `request_ready=false, is_read=true`，TXREQ 字段固定为 `(txn_id=1, opcode=0x4, size=3, address=0x123456780010, allow_retry=true, order=3, credit_type=0, device=true, ewa=false)`。
- TXREQ 接受沿：`N^+` 为 `request_ready=false, rx_data_ready=true, waiting_for_receipt=true, is_read=true`。
- 返回沿：固定 32 字节读拍由 `10..17,20..27,30..37,40..47` 组成，`dataCheck=0x96699696`；地址 `[4:3]=2` 独立选择 `0x3736353433323130`。同沿合格 `ReadReceipt(opcode=0x8)` 后，`N^+` 呈现读响应 `(opcode=1, size=3, source=0x15, denied=false, data=0x3736353433323130, corrupt=false)`，但此时尚未消费或释放。
- 消费沿：`response_ready=true` 使 `N^-` 双高恰计一次消费；全部义务已在返回沿结清，因此 `N^+` 为 `request_ready=true, is_read=true`，`response_consumed_at == released_at`。随后只做环境拥有的有界静默尾检查，不补响应、不清债。

上述固定答案只验证 API 的阶段区分、字段搬运和清账接口；它不是完整功能场景或覆盖目标已通过的证据。`tests/test_api_contract.py` 仅以 `selftest/envcheck` 自检该接口，不取得 DUT 功能覆盖信用。

## 结构化场景矩阵

下方唯一 `kind: verification` 块给出 31 个唯一场景。`planned` 只表示计划实现与执行，不等于 `PASS`；`gap` 表示证据或合同缺失；`na` 表示正常候选历史不可达；`out-of-domain` 表示当前叶切点不存在该接口。`active` 场景也必须等后续真实 DUT 运行、字段比较和清账后才可产生动态结果。

```yaml
kind: verification
dut: mmio_bridge_entry
behavior_matrix:
  - scenario: S-ENTRY
    outcome: "单条目接受、锁存、满槽及后继"
    status: planned
  - scenario: S-ENTRY-RESERVED
    outcome: "保留码诊断的 TXREQ 与上游响应双侧完成"
    status: planned
  - scenario: S-TXREQ-FIELDS
    outcome: "读写字面、尺寸、属性、固定 ID 与锁存隔离"
    status: planned
  - scenario: S-TXREQ-ID-LIVE
    outcome: "实时 io_id 到 TXREQ txnID 的组合传播诊断"
    status: planned
  - scenario: S-TXREQ-EDGE
    outcome: "首发与重发仅按实际 TXREQ 双高计一次"
    status: planned
  - scenario: S-RSP-GATE
    outcome: "合格返回及 valid、未命中码、早到、关门控制"
    status: planned
  - scenario: S-RSP-WRITE
    outcome: "完成与 DBID 的合并、分离和错误呈现"
    status: planned
  - scenario: S-RSP-RECEIPT
    outcome: "读回执相对 RXDAT 与消费的前、同、后时序"
    status: planned
  - scenario: S-RSP-REWRITE
    outcome: "开门诊断改写与关门禁止改写"
    status: planned
  - scenario: S-CREDIT-WAIT
    outcome: "查询键、同沿或延后 grant、缺席窗口及早到对照"
    status: planned
  - scenario: S-REISSUE
    outcome: "同一 UID 重发及下一笔恢复首发"
    status: planned
  - scenario: S-TXDAT-EDGE
    outcome: "DBID 后写拍握手及与纯完成相交"
    status: planned
  - scenario: S-TXDAT-BYTES
    outcome: "四 lane、mask、字节序、奇偶校验和公开元数据"
    status: planned
  - scenario: S-RXDAT-EDGE
    outcome: "先发送后接收及提前、重复拍诊断"
    status: planned
  - scenario: S-RXDAT-HOLD
    outcome: "RXDAT 在 ready=0 到首次双高之间的稳定保持对照"
    status: planned
  - scenario: S-RXDAT-LANE
    outcome: "四读 lane 按锁存地址选择 64 位读取数据"
    status: planned
  - scenario: S-RX-ERROR-DAT
    outcome: "同一读数据的干净、DAT 错误、校验和 poison 结果"
    status: planned
  - scenario: S-RX-ERROR-RSP
    outcome: "同一写请求的干净与完成响应错误结果"
    status: planned
  - scenario: S-RX-ERROR-PRIORITY
    outcome: "同沿竞争、跨沿黏滞和新 UID 清理诊断"
    status: planned
  - scenario: S-PRESENT
    outcome: "读先数据呈现及写三种可达欠项"
    status: planned
  - scenario: S-CONSUME
    outcome: "响应背压保持、唯一消费和消费后静默"
    status: planned
  - scenario: S-RELEASE
    outcome: "最后义务释放、分类保留与下一笔真实接受"
    status: planned
  - scenario: S-RESET-LOCAL
    outcome: "沿间异步撤销本地资格、复位期边界及恢复"
    status: planned
  - scenario: S-LEGAL-INPUT
    outcome: "当前生产者合法域、正向向量和等待保持"
    status: gap
    reason: "OPEN-CONTRACT：缺当前上游与设计负责人确认的 opcode、size、地址、属性、mask、corrupt、保留码和等待保持合同。"
  - scenario: S-PARENT-RETURN
    outcome: "返回归属、合法拍序、去重及 RXDAT 生产者保持"
    status: gap
    reason: "OPEN-CONTRACT、OPEN-INTEGRATION：当前叶切点无返回事务 ID、RXRSP ready 或接纳脉冲，须由父级和对端提供真实路由与合法拍序。"
  - scenario: S-PARENT-CREDIT-ID
    outcome: "多事务发送身份、稳定窗及信用归属"
    status: gap
    reason: "OPEN-INTEGRATION：1 位实时 io_id 与无键 1 位 grant 不能独立证明父级全宽 ID 分配、稳定窗和信用路由。"
  - scenario: S-PROTOCOL-FIELDS
    outcome: "独立协议、完整 CHI flit、非读 data 与错误消费"
    status: gap
    reason: "OPEN-CONTRACT：缺当前协议版本、完整字段清单、语义字节、错误规则及消费者实际读取精度。"
  - scenario: S-PARENT-PROGRESS
    outcome: "多条目公平性、系统进展和有限等待责任"
    status: gap
    reason: "OPEN-INTEGRATION：缺父级与对端调度、公平性、服务时限和集成时间线。"
  - scenario: S-RESET-ISOLATION
    outcome: "跨世代旧返回、旧信用和已接受外部副作用"
    status: gap
    reason: "OPEN-CONTRACT、OPEN-INTEGRATION：当前切点无 epoch、取消确认、旧返回身份或外部提交状态，须跨层逐世代对账。"
  - scenario: S-PRESENT-DBID-ONLY
    outcome: "写已交付 TXDAT 而仅欠 DBID 的孤立状态"
    status: na
    reason: "当前候选路径中 TXDAT 必须先由 DBID 解锁，公开正常握手无法构造该前态；保留可达的三种写欠项。"
  - scenario: S-RESET-FLUSH
    outcome: "独立 flush、redirect 或 cancel 事件"
    status: out-of-domain
    reason: "当前 64 端口切点无独立 flush、redirect、cancel 输入；由父级承接该接口及终态观察。"
scenarios:
  - id: S-ENTRY
    requirement: MMIO-ENTRY-ACCEPT
    behavior_group: G-INGRESS
    checkpoints: [C-ENTRY]
    stimulus: >-
      复位释放后，上游请求生产者先保持 io_req_valid=0。随后在空槽驱动候选写 A（opcode=0x0 或 0x1）的 io_req_valid 与全部 io_req_bits_*；CHI TXREQ 接收端保持 io_chi_tx_req_ready=0。A 的入口双高沿后，上游以不同的 opcode、size、source、address、MM、NC、mask、data 和 corrupt 驱动候选读 B（opcode=0x4），并持续保持 io_req_valid 和全部载荷。再构造读 A、写 B 的对称历史。
    expected: >-
      A 只在 reset=0 的上升沿前 io_req_valid && io_req_ready 双高时被接受；该沿前没有 A 的新 TXREQ 资格，沿后 io_req_ready=0，io_isRead 等于 A 的读分类。B 在 A 未清结时不能发生入口双高，也不能改写 A 的 size、source、address、属性、mask、data、corrupt 或分类。后续 TXREQ、TXDAT 或上游响应的有效字段必须追溯到 A 的接受快照。
    oracle: >-
      候选 oracle：当前设计规格 G-INGRESS/G-RESULT 条款与按入口双高建立的 UID 输入账本。独立不变量为非接受的 B 不得泄漏到 A，且一笔入口对应一次分类更新；A/B 使用互异载荷和相反读写字面作区分。语义 basis 仍为 inferred，真实 producer 合法域由 S-LEGAL-INPUT 承接。
    completion: >-
      A 的适用发送、返回、数据与上游消费各恰一次；A 最后义务沿的 N^+ 才能恢复 io_req_ready。B 最早在再下一非复位上升沿接受，并以独立 UID 完成；最后观察两个静默沿，无重复发送、响应或同沿替换。
    status: active
  - id: S-ENTRY-RESERVED
    requirement: MMIO-ENTRY-DIAG
    behavior_group: G-INGRESS
    checkpoints: [C-ENTRY-DIAG]
    stimulus: >-
      空闲时由上游请求生产者驱动诊断码 opcode=0xF 及固定 size、source、address、属性、mask、data、corrupt，在入口双高沿接受。分别令 CHI TXREQ 接收端延迟 io_chi_tx_req_ready，或令上游响应消费者延迟 io_resp_ready，使 TXREQ 与上游响应按两种顺序完成。配对同载荷的 opcode=0x1 常规写。
    expected: >-
      诊断码建立非读记录且 io_isRead=0，无写数据义务，TXDAT 不呈现且 RXDAT ready=0。首发前 io_chi_tx_req_bits_opcode=0x1C，io_resp_valid 可与待发 TXREQ 同时有效；响应 opcode=0、size 与 source 取接受快照、denied/corrupt=0。TXREQ 与响应各自只在真实双高沿结算一次，任一单独完成都不释放入口。opcode=0x1 对照必须先满足 TXREQ、完成、DBID 和 TXDAT，不能提前呈现响应。
    oracle: >-
      候选 oracle：设计规格 MMIO-ENTRY-DIAG 与完成状态账本。opcode=0xF 仅作保留码诊断，生产合法性仍由 S-LEGAL-INPUT 开放；opcode=0x1 配对可区分误用普通写前置条件或把 TXREQ 与响应共用一个完成事件。
    completion: >-
      诊断 UID 分别完成一次 TXREQ 接受与一次上游响应消费，二者清结后的 N^+ 才恢复 io_req_ready；opcode=0x1 对照完成其四项写义务并释放。检查两个静默沿，无 TXDAT 或 RXDAT 幽灵握手。
    status: active
  - id: S-TXREQ-FIELDS
    requirement: MMIO-TXREQ-FIELDS
    behavior_group: G-TXREQ
    checkpoints: [C-TXREQ-FIELDS]
    stimulus: >-
      分别从空槽接受候选读 0x4、写 0x0 和写 0x1。CHI TXREQ 接收端先把 io_chi_tx_req_ready 拉低至少两个上升沿，再解除背压。父级控制源为每笔固定 io_id=0 或 1。定向设置 size=0 与 3，并覆盖 (MM,NC)=00、01、10、11；满槽时将未接受的 B 各字段换成不同值以检查锁存隔离。
    expected: >-
      在 TXREQ valid 窗口及实际双高沿比较全部公开字段。读 opcode=0x04，写及非读码 opcode=0x1C；size={1'b0,锁存 size}；addr 为锁存 48 位地址；首发 allowRetry=1、pCrdType=0；txnID={11'b0,当前 io_id}。属性按当前合同计算：(MM,NC)=00 得 (order,device,ewa)=(2,1,0)，01 得 (2,1,1)，10 得 (3,0,1)，11 得 (3,0,1)。背压期间除组合 io_id 外，有效字段必须保持。
    oracle: >-
      候选 oracle 与独立字段算术：当前设计规格 MMIO-TXREQ-FIELDS 直接给出 opcode、位宽扩展和布尔属性关系，输入账本独立计算每个向量。以 (MM,NC)=00 与 10 区分 order/device 翻转，以 01 与 00 区分 EWA 的 NC 项，以 size=3 与 address 高位检出截断或错扩展。独立协议确认仍为 open，当前结论只属 inferred。
    completion: >-
      每笔目标解除背压后恰接受一次首发；持续有效的 B 未被接受。交齐该笔适用返回和消费，核对 io_req_ready 恢复后再接受 B，并检查 B 不继承 A 的字段、属性或发送资格。
    status: active
  - id: S-TXREQ-ID-LIVE
    requirement: MMIO-TXREQ-FIELDS
    behavior_group: G-TXREQ
    checkpoints: [C-TXREQ-FIELDS]
    stimulus: >-
      一笔请求已从入口接受并呈现 TXREQ 首发，CHI TXREQ 接收端保持 io_chi_tx_req_ready=0。父级控制源在相邻上升沿之间翻转 io_id，同时上游改变未被接受的实时入口载荷；另取 io_id 保持 0 和保持 1 的配对样本。
    expected: >-
      在时钟沿到来前，io_chi_tx_req_bits_txnID 的低 1 位随实时 io_id 变化，高 11 位恒为 0；其他有效 TXREQ 字段仍来自已接受请求。io_id 翻转和实时入口载荷变化均不产生 TXREQ 握手。恢复目标预设 io_id 后才按双高计一次发送。
    oracle: >-
      候选 oracle：设计规格 MMIO-TXREQ-FIELDS 的组合传播条款与固定 0/1 配对。父级是否允许在阻塞窗改变 io_id 由 S-PARENT-CREDIT-ID 开放；本场景只作实现诊断，区分实时组合和错误锁存 ID。
    completion: >-
      在恢复父级预设 io_id 后只接受一次 TXREQ，随后交付匹配返回、上游消费并释放；检查阻塞沿和尾部没有额外发送。
    status: active
  - id: S-TXREQ-EDGE
    requirement: MMIO-TXREQ-ACCEPT
    behavior_group: G-TXREQ
    checkpoints: [C-TXREQ-EDGE]
    stimulus: >-
      从空槽接受读 A。CHI TXREQ 接收端在首发保持 io_chi_tx_req_ready=0 至少两个上升沿，再置 1。首发实际接受后，由 RXRSP 生产者投递合格 RetryAck，使 TXREQ 再次待发；重发窗再次背压后解除。RXRSP 返回仅在真实发送沿之后按合法候选拍序投递，另在首次 TXREQ 双高同沿送 0x8 作早到诊断。
    expected: >-
      仅 N^- 的 io_chi_tx_req_valid && io_chi_tx_req_ready 计为一次 attempt；仅 valid 高不计。首次背压期间 io_chi_rx_dat_ready=0、io_waitOnReadReceipt=0；实际接受沿后待发资格撤销，下一沿起 io_chi_rx_dat_ready 与读回执等待按未满足义务呈现。TXREQ 接受同沿的 RXRSP 不得取得发送后资格，正向返回在后续沿才生效。
    oracle: >-
      候选 oracle：发送资格状态、逐 UID attempt 账本和 N^-/N^+ 相位关系。错误模型若按 valid 周期计数会多记发送；若用 N^+ 新发送记录解释同沿 RXRSP 会误收早到返回。
    completion: >-
      首发与受信重发合计两次真实发送尝试但共享一个入口 UID；最终交齐 RXDAT、回执和一次上游消费，确认释放且尾部无第三次 TXREQ。父级对最早返回与重复次数的独立确认仍由 S-PARENT-RETURN 承接。
    status: active
  - id: S-RSP-GATE
    requirement: MMIO-RXRSP-GATE
    behavior_group: G-RETURN
    checkpoints: [C-RSP-GATE]
    stimulus: >-
      固定 io_pCrd_grant=0。分别以已实际接受 TXREQ 且仍欠回执的读、仍欠完成或 DBID 的写建立前态。RXRSP 生产者依次安排：io_chi_rx_rsp_valid=0 但携带 opcode=0x8 或写动作码；valid=1 且 opcode=0x00；valid=1 且命中动作码；回执或完成已满足导致整体门关闭后再次投递；以及 TXREQ 首次接受同沿投递 0x8。每个无动作样本后补送合格码作正对照。
    expected: >-
      RXRSP 门只在 reset=0、既有 TXREQ 接受记录成立、valid=1 且至少一项响应等待未满足时打开。门关闭、valid=0、未命中动作码或与待发 TXREQ 同沿时，不得引起 io_waitOnReadReceipt、TXDAT valid、query、响应字段或 io_req_ready 的 RXRSP 后果。因对照固定 io_pCrd_grant=0，不能把 grant 造成的变化误归因于 RXRSP。补送合格码后，相应等待或资格才按 N^+ 改变。
    oracle: >-
      候选 oracle：当前设计规格 MMIO-RXRSP-GATE 的资格合取式与事件时序，及固定 grant=0 的隔离控制。以相同 opcode 在门开、门关、valid 低和 TXREQ 同沿的配对，区分只看 valid、只看新发送记录或把独立 grant 混入门控的错误算法。
    completion: >-
      每个无动作控制最终补送合格返回，交齐测量与其他义务并消费，确认只产生一次预期公开后果并释放；无额外改写或幽灵查询。跨 UID 匹配和去重仍需 S-PARENT-RETURN 补证。
    status: active
  - id: S-RSP-WRITE
    requirement: MMIO-RXRSP-DECODE
    behavior_group: G-RETURN
    checkpoints: [C-RSP-WRITE]
    stimulus: >-
      候选写已发生入口双高与 TXREQ 双高，固定 io_pCrd_grant=0。RXRSP 生产者分别构造独立新 UID：单投 opcode=0x5；先投 0x4 再投 0x6；先投 0x4 再投 0xE；只投 0x4；只投 0x6 或 0xE。每次给 srcID、dbID、traceTag 和 respErr 可区分值，并令 TXDAT 接收端在 DBID 到来前保持 ready 可高或低。
    expected: >-
      0x4/0x5 满足完成义务，0x5/0x6/0xE 满足 DBID 义务，仅 0x5 一沿满足二者。只 0x4 时 TXDAT valid 不呈现；只 0x6/0xE 时读写数据可呈现但写响应不呈现。合格 DBID 类返回在 N 沿采样后，TXDAT valid 最早在 N^+ 上升，不能在同沿提前握手；实际 TXDAT 双高后写响应才在适用义务齐备的 N^+ 呈现。srcID、dbID、traceTag 对应最近合格 DBID 类返回，而不是纯完成载荷。
    oracle: >-
      候选 oracle：MMIO-RXRSP-DECODE 的动作集合与 TXDAT/响应呈现条件。用互异返回元组区分错用纯完成来源，用 0x4、0x6、0xE、0x5 的排列区分漏掉合并码任一半或把 0x4 当 DBID。返回合法顺序仍为 inferred/open，需在 S-PARENT-RETURN 核实。
    completion: >-
      每个写 UID 恰有一次入口、一次 TXREQ、一次实际 TXDAT 和一次有效写响应；上游消费后释放。仅完成或仅 DBID 的中间样本补足缺失返回再清账，未满足全部条件前不得虚记 TXDAT 或响应。
    status: active
  - id: S-RSP-RECEIPT
    requirement: MMIO-RXRSP-DECODE
    behavior_group: G-RETURN
    checkpoints: [C-RSP-RECEIPT]
    stimulus: >-
      读 A 已发生入口与 TXREQ 接受。RXRSP 生产者通过 io_chi_rx_rsp_valid 在上升沿投递 opcode=0x8；CHI RXDAT 生产者通过 io_chi_rx_dat_valid 送一拍数据；上游响应消费者分别令 io_resp_ready 在数据后阻塞或解除。安排回执相对 RXDAT 双高为前、同、后，并安排回执相对响应消费为前、同、后；所有正常样本固定 io_pCrd_grant=0。
    expected: >-
      0x8 只满足读回执等待，不代替 RXDAT 或上游响应。仅回执时数据未到，不呈现 io_resp_valid；RXDAT 双高后可在 N^+ 呈现读响应，即使回执仍未到。若上游先消费且仍欠回执，则 N^+ io_resp_valid=0、io_waitOnReadReceipt=1、io_req_ready=0；0x8 投递沿后才清等待，并在其余义务已满足时令 N^+ io_req_ready=1。回执与消费同沿分别记账，消费使用 N^- 响应载荷。
    oracle: >-
      候选 oracle：MMIO-RXRSP-DECODE、MMIO-UPSTREAM-CONSUME 与逐 UID 义务表。将 DAT、回执、消费视为三个独立事件；错误算法若用回执代替数据、用消费代替回执或同沿重复呈现，会在对应快照产生不同 valid、wait、ready 或响应次数。
    completion: >-
      每笔读一次 RXDAT 双高、一次 0x8 有效投递、一次上游响应双高；按最后义务沿后的 N^+ 核对释放，再检查两沿无重复响应。下一笔实际接受由 S-RELEASE 检查。
    status: active
  - id: S-RSP-REWRITE
    requirement: MMIO-RXRSP-REWRITE
    behavior_group: G-RETURN
    checkpoints: [C-RSP-REWRITE]
    stimulus: >-
      固定 io_pCrd_grant=0。第一组写已实际发送并投递 DBID 类 0x6，使门仍因完成未满足而打开，同时保持 io_chi_tx_dat_ready=0，再投递不同 srcID、dbID、traceTag 的 0xE；配对先投 0x5 令门关闭后再投异值 0xE/0x6。第二组在开门写投递 RetryAck 0x3，携带不同 srcID 与 pCrdType，配对完成和 DBID 已满足后的关门返回。第三组读已完成 RXDAT 但上游响应阻塞，在欠回执开门期投递 0x4 且 respErr=2，配对回执已满足、门关闭后再次投递。
    expected: >-
      门开时，后续 0x5/0x6/0xE 覆盖 TXDAT 使用的 srcID、dbID、traceTag；0x3 覆盖共享 srcID 与信用键、关闭 allowRetry 并改变待发/查询资格；完成型 RSP 可把已呈现读响应的 denied 置位。门关闭时这些 RXRSP 不得改写任何已有公开载荷、查询或资格；固定 grant=0 使关门对照不含独立信用更新。旧载荷在 N^- 可见，RXRSP 造成的改写只在 N^+ 可见，且投递沿不据此额外接受 TXDAT 或响应。
    oracle: >-
      候选 oracle：MMIO-RXRSP-REWRITE 的开门状态改写表与关门禁止改写不变量。以相同 RXRSP 字段分别送入开门和关门兄弟场景，门状态是唯一差异；错误算法若无条件覆盖、覆盖错共享字段、或在门关时仍更新，会产生不同 TXDAT txnID/tgtID/traceTag、query 键或 denied。
    completion: >-
      开门 RetryAck 组在记录查询后补 grant 并接受一次重发，再交付所欠完成与数据；所有读取补 RXDAT、回执和消费。每 UID 的发送、数据、响应和释放恰一次，关门组原有阻塞载荷保持到真实接受。重复/跨类返回的生产合法性继续由 S-PARENT-RETURN 开放。
    status: active
  - id: S-CREDIT-WAIT
    requirement: MMIO-CREDIT-WAIT
    behavior_group: G-CREDIT
    checkpoints: [C-CREDIT-WAIT]
    stimulus: >-
      读 A 已发生入口和 TXREQ 双高，当前等待回执。RXRSP 生产者投递 RetryAck opcode=0x3，携带 srcID 和 pCrdType，分别安排：io_pCrd_grant 与 RetryAck 同沿为 1；RetryAck 沿为 0、之后若干沿才为 1；有限窗口中保持 0；以及在 RetryAck 之前出现一个已经结束的 grant 脉冲，再于 RetryAck 沿保持 0。每个分支后续补足读数据、回执和消费。
    expected: >-
      合格 RetryAck 在 N 沿关闭首发/重发资格并清 allowRetry。若同沿 grant=1，N^+ 可直接保留信用并开放同笔重发，query_valid 可从未有效；若同沿 grant=0，N^+ io_pCrd_query_valid=1，查询键等于所存 srcID 与 pCrdType，io_chi_tx_req_valid=0。io_pCrd_grant 在沿前变高但尚未到上升沿时，query 与 TXREQ valid 不组合改变；到沿后才撤查询并开放重发。RetryAck 前已结束的 grant 不抵扣本次信用等待，RetryAck 沿 grant=0 时仍须查询。
    oracle: >-
      候选 oracle：MMIO-CREDIT-WAIT 的边沿采样与优先级表。同沿、延后、缺席和早到四组呈现不同的 query/TXREQ 时序，区分组合直通 grant、错误采样沿和把旧 grant 累加给后续事务的错误模型。多事务 grant 归属仍为 open。
    completion: >-
      有限无 grant 窗口只记录查询保持与无重发，不得据此宣称完成；随后补合格 grant，完成同 UID 重发、数据、回执、消费和释放。或按 S-RESET-LOCAL 异步复位取消本地资格并保留外部对账边界。
    status: active
  - id: S-REISSUE
    requirement: MMIO-CREDIT-REISSUE
    behavior_group: G-CREDIT
    checkpoints: [C-REISSUE]
    stimulus: >-
      读 A 已从入口接受并完成首发 TXREQ，选择非零 pCrdType，投递合格 RetryAck 0x3，并采样到 io_pCrd_grant=1。CHI TXREQ 接收端背压重发至少两个沿。父级控制源在 A 的阻塞及重发期间保持同一固定 io_id，上游请求生产者持续提供不同字段的读或写 B。A 完成后接受并完成 B。
    expected: >-
      grant 生效沿后的 N^+ 才重新呈现同 UID 重发；目标背压期间重发 valid 保持且不增加发送次数。重发保留 A 的 addr、size、读分类、opcode、order、device 和 ewa，allowRetry 从 1 变为 0，pCrdType 取 RetryAck 所存键，txnID 仍取当前固定 io_id。RetryAck 后至重发实际接受前 io_waitOnReadReceipt=0；重发双高后才恢复读等待与 RXDAT ready。A 释放前 B 不得入口双高；B 首发恢复 allowRetry=1、pCrdType=0。
    oracle: >-
      候选 oracle：同 UID 的请求输入账本、RetryAck 键与前后资格状态。将重发错误建模为新 UID、复用错键、提前反映 grant 或让 B 继承 allowRetry/pCrdType，都会在字段、attempt 计数或接受沿产生差异。
    completion: >-
      A 共享一个入口 UID，产生两次实际 TXREQ、一次 RXDAT、一次回执和一次上游响应消费；最后义务后才释放。B 随后以新 UID 恰有一次入口和正常首发，并以自身结果清账。
    status: active
  - id: S-TXDAT-EDGE
    requirement: MMIO-TXDAT-ACCEPT
    behavior_group: G-WRITE
    checkpoints: [C-TXDAT-EDGE]
    stimulus: >-
      候选写已接受入口并完成 TXREQ 双高，尚无 DBID。CHI TXDAT 接收端分别在 DBID 到来前预置 io_chi_tx_dat_ready=1，或保持 ready=0 至少两沿再置 1。RXRSP 生产者投递 DBID 类返回 0x6/0xE，另取 0x5。在已有 DBID 的不同 UID 上，使纯完成 0x4 相对真实 TXDAT 接受早于、同于或晚于到达。
    expected: >-
      DBID 到达沿的 N^- 中 TXDAT valid 仍为 0，因此即使 ready 已高也不能在同沿握手；N^+ 才呈现 valid。背压窗口有效载荷保持，真实双高只结算一次写数据义务并撤销 valid。纯完成 0x4 不解除 DBID 前置，不能单独呈现 TXDAT；DBID 已满足时，纯完成可早于、同于或晚于 TXDAT 接受。写响应只在完成、DBID 和 TXDAT 三项均满足后的 N^+ 呈现，即使 io_resp_ready 已高也不在最后条件沿同沿消费。
    oracle: >-
      候选 oracle：MMIO-TXDAT-ACCEPT 的前置合取与 N^-/N^+ 事件表。把 ready 高或 N^+ 新 valid 当同沿接受、把 DBID 类返回与纯完成混淆、或让纯完成解锁 TXDAT，都会产生提前 TXDAT 或提前响应的可区分差异。
    completion: >-
      每笔写恰一次 TXDAT 双高和一次上游响应双高；缺完成时持续无响应，缺 DBID 时持续无 TXDAT。交齐义务并消费后释放入口，尾部无重复写拍或响应。
    status: active
  - id: S-TXDAT-BYTES
    requirement: MMIO-TXDAT-LANE
    behavior_group: G-WRITE
    checkpoints: [C-TXDAT-BYTES]
    stimulus: >-
      从候选写入槽并实际接受 TXREQ，再由 RXRSP 生产者送 DBID 类返回。覆盖 address[4:3]=0..3，各配 mask=0xFF、0xA5 和零 mask；覆盖 address[5:4] 的四值与 address[5] 的 0/1、opcode=0x0/0x1、corrupt=0/1。数据使用低到高字节 01、03、07、0F、1F、3F、7F、FE，并更换 DBID 的 srcID、dbID、traceTag。
    expected: >-
      目标在 TXDAT 有效阻塞沿和实际接受沿比较 tgtID、txnID、traceTag、ccID、dataID、respErr、poison、be、256 位 data 和 32 位 dataCheck。lane=address[4:3]；8 位 mask 平移到 be 的 8*lane 位段，其余 be 为零；req_data 的每个字节仅在该 be 位为 1 时写入对应 lane 字节，其余输出字节为零。每字节 dataCheck=~^(该输出字节)，包含被屏蔽后的零字节。tgtID=DBID 返回的 srcID，txnID=dbID，traceTag=返回的 traceTag；ccID=address[5:4]，dataID={address[5],1'b0}，respErr={corrupt,1'b0}，poison={4{corrupt}}。零 mask 时 be=0、data=0、dataCheck=0xFFFFFFFF。
    oracle: >-
      候选位图与独立字节算术。固定判别向量：address=0x2030、lane=2、mask=0xA5、DBID=(srcID=0x451,dbID=0xA62,trace=1) 时，期望 be=0x00A50000、data=0x0000000000000000FE003F000007000100000000000000000000000000000000、dataCheck=0xFF7AFFFF、ccID=3、dataID=2、tgtID=0x451、txnID=0xA62、trace=1。独立计算逐字节 popcount 偶数为 1。以字节反序、BE 未搬移、错误清屏蔽字节、校验反转和返回元数据互换作竞争算法。协议合法域仍 open。
    completion: >-
      每 UID 只交付一个 TXDAT，其他 lane 与禁用字节不得残留；零 mask 和 corrupt 组仍补到达成写响应所需的剩余义务。完成返回、上游消费和释放各一次，完整 flit 与非读 data 语义由 S-PROTOCOL-FIELDS 承接。
    status: active
  - id: S-RXDAT-EDGE
    requirement: MMIO-RXDAT-ACCEPT
    behavior_group: G-READ
    checkpoints: [C-RXDAT-EDGE]
    stimulus: >-
      分别构造首发和受信重发的候选读。TXREQ 尚未接受时，在首次接受同沿诊断性给 io_chi_rx_dat_valid=1 及带错载荷 A，下一沿改送明显不同且校验正确的 B；另取 A 仅保持一拍再撤回的边界诊断。TXREQ 已接受后发送合法一拍，再在数据已收后保持或重送 valid 作重复探针。另做读回执已到但仍欠 RXDAT 的对照。
    expected: >-
      在 TXREQ 实际接受同沿的 N^-，io_chi_rx_dat_ready=0，RXDAT 不握手；N^+ ready 才可上升。合法 B 的 N^- valid && ready 双高冻结四类数据字段并在 N 沿接收一次；N^+ ready 撤销且读响应解锁。A 或重复 valid 在 ready=0 时不能产生第二次握手，也不得把错误、poison 或异数据串入 B。仅回执已到不呈现读响应，RXDAT 双高后的 N^+ 才可呈现。
    oracle: >-
      候选 oracle：MMIO-RXDAT-ACCEPT 的发送后资格和 N^-/N^+ 关系。A/B 采用差异载荷与错误对照，并要求 N^- 旧输入决定当沿握手，可检出入口/TXREQ 同沿直通、按 N^+ 新 ready 误计、把回执当数据或重复接收。
    completion: >-
      每个 UID 只登记一次合法 RXDAT 双高，随后独立完成回执、一次上游响应消费和释放；错误 A 未接受时不污染后续合法 B。提前或重复探针不作真实生产者合法域证明，该部分由 S-PARENT-RETURN 承接。
    status: active
  - id: S-RXDAT-HOLD
    requirement: MMIO-RXDAT-ACCEPT
    behavior_group: G-READ
    checkpoints: [C-RXDAT-EDGE]
    stimulus: >-
      由叶级生产者角色在候选读已入槽、TXREQ 尚未接受或正等待信用重发时，令 io_chi_rx_dat_valid=1，并在每个 N^- io_chi_rx_dat_ready=0 的受阻沿持续保持同一 256 位 data、32 位 dataCheck、4 位 poison 与 2 位 respErr，直到预定 TXREQ 接受沿后首次 ready=1 的下一上升沿。另在验证设施自检中构造单拍撤回或单字段变化，作为监测器拒绝非稳定序列的负对照。
    expected: >-
      从首个受阻沿到首次真实双高沿，DUT 接收端的沿前快照逐沿保持相同的 valid 与全部 RXDAT 载荷；所有 ready=0 沿接受次数为零。预定 TXREQ 接受沿的 N^- ready 仍为 0，N^+ ready 才可上升，故 RXDAT 最早在再下一上升沿握手。真实握手后 ready 撤销，读响应最多呈现一次。
    oracle: >-
      候选 oracle 与监测不变量：稳定序列在首个 ready=1 上升沿只产生一次双高；设施负对照必须拒绝任一字段漂移。叶级只检查实际快照，不能给真实生产者强加保持义务；生产合法性由 S-PARENT-RETURN 的开放合同承接。
    completion: >-
      受控受阻窗口内零次接受，随后恰一次 RXDAT 握手；独立补回执、上游消费与释放，尾部无重复。单拍撤回样本只验证监测器失败，不计为 DUT 功能失败或正常输入。
    status: active
  - id: S-RXDAT-LANE
    requirement: MMIO-RXDAT-LANE
    behavior_group: G-READ
    checkpoints: [C-RXDAT-LANE]
    stimulus: >-
      四次独立候选读分别使用锁存 address[4:3]=0、1、2、3。完成 TXREQ 后，CHI RXDAT 生产者向 io_chi_rx_dat_bits_data 送入按字节升序的四组：0x10..0x17、0x20..0x27、0x30..0x37、0x40..0x47，并匹配 dataCheck=0x96699696、poison=0、respErr=0。入口释放后由上游以不同地址呈现未接受请求，确认响应不读取实时入口地址。
    expected: >-
      四个 64 位 lane 的期望依次为 0x1716151413121110、0x2726252423222120、0x3736353433323130、0x4746454443424140。RXDAT 在 N 沿接收整拍后，N^+ 才可呈现响应；上游有效响应与消费沿的 data 选自已锁存 address[4:3] 指向的 lane，同时比较 opcode=1、锁存 size/source、denied=0、corrupt=0。实时入口或未接受地址不得改变选择。
    oracle: >-
      候选 oracle 与独立字节拼接：按接受请求的地址索引预定 32 字节数组，直接取 8 个连续字节形成小端 64 位值。交换 lane、字节反序、取实时地址、按 size 裁窄输出或仅先验高位字节会在固定四组上得到不同结果。其余 192 位的消费者语义仍受协议与观察精度边界限制。
    completion: >-
      每个 lane 各接受一拍 RXDAT、呈现并消费一次 64 位响应，再补一次读回执并释放；尾部无重复。逐字段比较通过与未导出的其余 192 位是否存在独立消费者义务分别记录。
    status: active
  - id: S-RX-ERROR-DAT
    requirement: MMIO-RX-ERRORS
    behavior_group: G-READ
    checkpoints: [C-RX-ERROR-SOURCES]
    stimulus: >-
      每个独立新 UID 都从清洁错误状态接受相同类型的候选读，并完成 TXREQ。CHI RXDAT 生产者首先只改变 io_chi_rx_dat_bits_respErr=0、1、2、3，保持 dataCheck 与字节匹配且 poison=0。随后固定 respErr=0，分别翻转 32 个 dataCheck 位中的代表位，包括未选中 lane 的校验位；再从干净向量分别只置 poison[0..3] 的一位。真实错误注入是否属于对应生产者合法域由协议合同审核。
    expected: >-
      RXDAT 只在双高沿被接受。respErr=0 与 1 的有效读结果均为 (denied,corrupt)=(0,0)；respErr=2 为 (0,1)；respErr=3 为 (1,1)。任一 dataCheck 位与 ~^对应字节不一致，或任一 poison 位为 1，均置 corrupt=1、denied=0，并保持读 data 为所选 lane。未选中 lane 的校验错误仍参与 corrupt 汇聚。后续全新 UID 的干净读恢复 (0,0)。
    oracle: >-
      候选错误表与独立 32 字节奇校验算术，对应当前设计规格 MMIO-RX-ERRORS。以仅检查被选 8 字节的算法作负对照，未选 lane 校验位会分辨；以混用 RSP 规则将 respErr=2 报成 denied 也产生不同结果。协议 Err/parity/poison 合法语义仍为 inferred/open。
    completion: >-
      每 UID 恰一次 RXDAT、一次响应消费、一次回执与释放；错误注入后补干净异数据 UID，确认 data 与错误位均不串入。记录未确认的协议合法注入范围，不因局部通过关闭 S-PROTOCOL-FIELDS。
    status: active
  - id: S-RX-ERROR-RSP
    requirement: MMIO-RX-ERRORS
    behavior_group: G-READ
    checkpoints: [C-RX-ERROR-SOURCES]
    stimulus: >-
      每个独立新 UID 接受同载荷候选写并完成 TXREQ。RXRSP 生产者投递合并码 0x5，使完成与 DBID 一同到达，只改变 io_chi_rx_rsp_bits_respErr=0、1、2、3。目标完成一次 TXDAT 握手，上游在有效响应和消费沿观察结果；随后接一笔干净异身份读。
    expected: >-
      写响应在完成、DBID 与 TXDAT 三项满足后的 N^+ 呈现。RSP respErr=0、1、2、3 对应 (denied,corrupt)=(0,0)、(0,0)、(1,0)、(1,0)。非读响应 io_resp_bits_corrupt 固定为 0，RSP 错误不得置 data corrupt；opcode=0、size/source 仍取接受账本。后续干净读结果为 (0,0)，无错误黏连。
    oracle: >-
      候选错误表由 MMIO-RX-ERRORS 的完成型 RSP 分支给出，并与 S-RX-ERROR-DAT 的相同 Err 编码配对。把 RSP 错误写入 corrupt、把 Err1 视作错误或复用上一 UID 的 denied，会分别在 (denied,corrupt) 或干净后继上产生差异。非读 data 语义由 S-PROTOCOL-FIELDS 开放。
    completion: >-
      每笔恰一次 TXDAT 与上游响应消费，补足所有义务后释放；干净后继独立清账。只观察公开有效字段，不把非读 data 的旧存储值当作清零要求。
    status: active
  - id: S-RX-ERROR-PRIORITY
    requirement: MMIO-RX-ERRORS
    behavior_group: G-READ
    checkpoints: [C-RX-ERROR-PRIORITY]
    stimulus: >-
      以已发送且同时欠 RXDAT 与读回执的读建立诊断前态。先固定 io_pCrd_grant=0，在同一入口沿令完成型 RXRSP 0x4、respErr=0 与 RXDAT、respErr=3 同时有效并满足各自接受资格。再分别构造：RSP Err0 提前一沿后收 DAT Err3；RSP Err2 提前一沿后收干净 DAT；响应阻塞时 RSP 与消费同沿；以及后续清洁新 UID。每例隔离回执与消费顺序。
    expected: >-
      全通道 N^- 先冻结，再分别根据 RXRSP 和 RXDAT 资格更新状态。同沿 RSP 0x4 Err0 与 DAT Err3 的结果为 (denied,corrupt)=(0,1)；RSP Err0 提前后 DAT Err3 为 (1,1)；RSP Err2 提前后干净 DAT 为 (1,0)；新 UID 干净读为 (0,0)。同沿已呈现响应被消费时，消费取 N^- 的旧语义载荷；N^+ 可更新但已无效的错误状态不作第二次消费。错误跨返回黏滞，下一次入口接受清零。
    oracle: >-
      候选 oracle：MMIO-RX-ERRORS 的完成 RSP 优先 denied、RXDAT 独立 corrupt、跨沿黏滞和入口清零规则。错误算法将同沿结果 OR 成 (1,1)、让 DAT 覆盖同沿 RSP、让后到干净 DAT 清除先前 denied，或把错误保留到新 UID，均会在固定四组向量上区分。
    completion: >-
      每例补齐 RXDAT、回执、消费与释放，禁止重复响应；新 UID 的有效响应确认错误清零。跨类返回的生产合法性与最早拍仍由 S-PARENT-RETURN、协议优先级仍由 S-PROTOCOL-FIELDS 保留开放。
    status: active
  - id: S-PRESENT
    requirement: MMIO-UPSTREAM-PRESENT
    behavior_group: G-RESULT
    checkpoints: [C-PRESENT]
    stimulus: >-
      上游响应消费者先保持 io_resp_ready=0。分别构造：读已收到合法 RXDAT 但仍欠 0x8；写已收到 DBID 且 TXDAT 已接受但欠完成；写完成和 DBID 已到但 TXDAT 受阻；写只收到纯完成 0x4，仍同时欠 DBID 与 TXDAT。每例从空槽建立，后续补最后一个缺失事件；另以保留码非读诊断作并行响应对照。
    expected: >-
      读在 RXDAT 双高后的 N^+ 即可令 io_resp_valid=1，不要求回执先到；三种写欠项在缺失任一前置时 valid 都必须为 0，最后一项在 N 沿满足后 N^+ 才可呈现。响应 opcode 读为 1、非读为 0，size/source 取锁存值，denied 取错误状态，corrupt 只对读反映错误；读 data 为所选 lane。非读 data 可含旧存储值，不预设为零。即使 ready 已高，最后条件沿的 N^- valid 仍为 0，不能同沿消费。
    oracle: >-
      候选 oracle：MMIO-UPSTREAM-PRESENT 的读/写呈现前提和逐 UID 事件账本。分别延迟 RXDAT、完成、DBID 或 TXDAT，可区分误等回执、遗漏完成、遗漏 TXDAT 或把纯完成当合并码。非读 data 与非读 corrupt 适用性保留协议开放。
    completion: >-
      每个呈现场景补齐仍欠返回、TXREQ/TXDAT、回执与唯一上游消费，随后释放入口。已发送 TXDAT 而仅欠 DBID 的孤立态不伪造，按 S-PRESENT-DBID-ONLY 处置。
    status: active
  - id: S-CONSUME
    requirement: MMIO-UPSTREAM-CONSUME
    behavior_group: G-RESULT
    checkpoints: [C-CONSUME]
    stimulus: >-
      候选读和写分别达到响应可呈现条件，进入本轮检查窗口后不发生重复、错归属或跨类 RXRSP 改写，也不施加复位。上游响应消费者先令 io_resp_ready=0 保持多个上升沿，再置 1 保持至少一个沿。读样本另使 0x8 回执在消费前、同沿或消费后到达；写样本保持错误状态固定。
    expected: >-
      ready=0 的连续有效沿不扣消费义务，也不产生多次消费；io_resp_valid 保持，有效快照的 opcode、size、source、denied、corrupt 和读 data 与呈现时及独立预期一致。只有 N^- valid && ready 双高沿消费一次，N^+ valid 撤销。读回执与消费独立：若消费后仍欠 0x8，valid 保持 0、io_waitOnReadReceipt=1、io_req_ready=0；回执同沿按各自事件更新但不复用消费。
    oracle: >-
      候选 oracle：响应保持与唯一消费性质，以及按 UID 分账的消费、回执状态。错误算法若按 valid 周期计数会重复消费，若 ready 升高但未到沿就消费，或把消费等同回执，会在 N^-/N^+ 快照、wait 和释放上区分。
    completion: >-
      解除背压后每个响应恰消费一次，补齐仍欠义务并释放；最后两个静默沿无重复 valid 或响应。保持期间无合法冲突改写是局部前置，真实系统是否保证由 S-PARENT-RETURN、S-PARENT-PROGRESS 承接。
    status: active
  - id: S-RELEASE
    requirement: MMIO-RELEASE
    behavior_group: G-RESULT
    checkpoints: [C-RELEASE]
    stimulus: >-
      A 读已接受并完成 TXREQ、收到 RXDAT 且上游先消费，RXRSP 0x8 延迟到之后到达。上游请求生产者从 A 满槽起持续驱动字段不同的 B：一支 B 为写，另一支 B 为读。再取回执早于消费、与消费同沿以及正常写最后消费的对照历史。
    expected: >-
      晚回执组在最后 0x8 投递沿的 N^- 检查 io_resp_valid=0、io_req_ready=0、io_waitOnReadReceipt=1，B 未接受。该沿 N^+ 才恢复 io_req_ready=1、io_waitOnReadReceipt=0，io_isRead 仍保留 A 的分类。B 最早在再下一上升沿发生入口双高，接受后才把 io_isRead 更新为 B 分类。写组只在完成、DBID、TXDAT 与响应消费全部完成后恢复；任何最后义务与 B 有效同沿都不能同沿释放并接受 B。
    oracle: >-
      候选 oracle：MMIO-RELEASE 的逐 UID 全义务合取及 N^+/下一沿释放关系。B 使用不同 opcode 与字段，能区分把消费当释放、最后义务同沿接替、释放后仍保留旧 UID 分类或遗漏最后返回。有限窗口不证明系统公平性。
    completion: >-
      A 各事件恰一次并记录释放时点，B 在释放后的独立上升沿接受并完成；两 UID 不串错响应、属性、错误或发送尝试。检查尾部静默和分类更新时点。
    status: active
  - id: S-RESET-LOCAL
    requirement: MMIO-RESET-LOCAL
    behavior_group: G-RESET
    checkpoints: [C-RESET-LOCAL]
    stimulus: >-
      由公开握手分别建立：空闲、TXREQ 阻塞、TXDAT 阻塞、信用查询等待、欠读回执、上游响应阻塞六种前态。复位源在相邻上升沿之间异步拉高 reset，保持到下一个稳定观察窗；另一支在 reset 已高且 io_req_ready=1 时让 io_req_valid=1 跨过上升沿再撤回。释放 reset 后，上游送字段不同的新请求 B。
    expected: >-
      reset 异步拉高并稳定后、下一 clock 前，公开控制图像为 io_req_ready=1，而 io_resp_valid、io_chi_tx_req_valid、io_chi_tx_dat_valid、io_chi_rx_dat_ready、io_pCrd_query_valid、io_waitOnReadReceipt 与 io_isRead 均为 0。复位高期间入口即使双高也不建立 UID。释放后无旧资格幽灵出现；新 B 在首个非复位入口双高后建立新 UID，其首个 TXREQ 必须公开显示 allowRetry=1、pCrdType=0。请求载荷、rdata、返回元数据与错误寄存器没有统一异步清零，不能要求无效载荷为零。
    oracle: >-
      候选 oracle：MMIO-RESET-LOCAL 的控制状态复位向量、异步时序和公开首发判别。沿间观察可区分只在同步沿复位的错误算法；复位期入口诊断区分误在 reset 高建立 UID；释放后首个 TXREQ 的 allowRetry/pCrdType 公开区分漏清 Retry 状态。不得读取内部寄存器自证。
    completion: >-
      确认本地未清控制资格在复位图像中撤销；已经发生的对外 TXREQ/TXDAT/响应消费另留世代账，交给 S-RESET-ISOLATION。释放后 B 独立完成发送、适用数据、响应消费和释放，并检查无旧事务重复。
    status: active
  - id: S-LEGAL-INPUT
    requirement: MMIO-LEGAL-INPUT
    behavior_group: G-INGRESS
    checkpoints: [C-LEGAL-INPUT]
    stimulus: >-
      待上游生产者与设计负责人提供启动时固定的独立接口合同和可审计构造。按该合同从空闲与满槽前态驱动 io_req_valid 及 io_req_bits_opcode、size、source、address、user_memBackType_MM、user_memPageType_NC、mask、data、corrupt，覆盖真实读、两写、合法边界、保留码处置和背压保持历史。
    expected: >-
      依据独立合同逐个 N^- 比较 producer 输出、公平保持窗口、入口双高和后续字段传递，确认 opcode、size 单位与范围、地址对齐/跨界、source、MM/NC、mask、corrupt 与保留码分别属于正常、诊断还是禁止域。当前位宽和 RTL 分支只能描述可驱动空间，不能证明合法性或把 0xF 提升为正常输入。
    oracle: >-
      当前无独立 producer 合同，oracle 尚缺；现状来源仅为当前 RTL 的输入采样与 derived 设计规格。须由上游和设计负责人在启动输入中固定适用合同版本及样本后才可建立 confirmed/inferred 之上的独立判据。
    completion: >-
      独立确认每条输入规则、正负向量和等待保持责任后，下调本场景缺口并更新受影响场景的合法域。此前的 active 候选样本不取得正常合法域信用，硬件验收不得关闭。
    status: deferred
    reason: "OPEN-CONTRACT：缺当前上游及设计负责人确认的合法域、等待保持和保留码规则，无法建立独立 oracle。"
  - id: S-PARENT-RETURN
    requirement: MMIO-PARENT-RETURN
    behavior_group: G-RETURN
    checkpoints: [C-PARENT-RETURN]
    stimulus: >-
      取得当前真实父级实例和独立返回合同后，以 A/B 已发生 TXREQ 双高建立身份。由真实 CHI 返回生产者按允许拍序投递正确、最早、重复和错归属的 RXRSP/RXDAT；若合同允许 RXDAT 在 ready=0 时等待，则从首个受阻沿起保持 valid、data、dataCheck、poison、respErr 到首次接受沿。
    expected: >-
      父级按 N^- 核对完整返回身份、路由条目、去重、投递沿及 RXDAT 保持；DUT 侧只记录实际 RXDAT 双高与 RXRSP 后公开后果。叶级不得从后果反推出 RXRSP 接纳次数，也不能用一轮 A 成功证明返回属于 A。禁止旧 UID 返回、重复副作用或错误槽接受。
    oracle: >-
      当前叶切点没有返回 txnID、RXRSP ready、接纳脉冲或生产者保持承诺，oracle 缺失。需要父级/对端提供真实连接、匹配与去重规则、最早合法拍、并发窗口及生产者稳定证据；设计规格现有条款只属 inferred。
    completion: >-
      父级和对端逐事务结算每个真实返回的交付、丢弃或重放，并证明 RXDAT ready=0 时的保持或不可达前提。未取得直接接纳或上层等价观察前保持 deferred。
    status: deferred
    reason: "OPEN-CONTRACT、OPEN-INTEGRATION：缺真实父级返回路由、去重、拍序和 RXDAT 生产者保持依据。"
  - id: S-PARENT-CREDIT-ID
    requirement: MMIO-PARENT-CREDIT-ID
    behavior_group: G-CREDIT
    checkpoints: [C-PARENT-CREDIT-ID]
    stimulus: >-
      取得当前父级 ID 分配器、仲裁器及信用转发合同后，为已发 A/B 提供可区分全宽身份与不同 srcID/pCrdType。分别构造正确匹配、只错 srcID、只错 pCrdType 和乱序授权，并覆盖首发背压、查询保持与 grant 后重发。
    expected: >-
      在真实 TXREQ 双高沿核对父级分配、完整发送身份、重拼接和阻塞/重发稳定窗；逐沿核对 io_id 到 12 位公开 txnID 的组合关系、查询有效键、grant 实际路由与重发归属。错键不得给另一 UID 发送机会，单笔成功不得证明 grant 属于它。
    oracle: >-
      当前叶级仅见 1 位实时 io_id 与无键 1 位 grant，无法独立证明父级身份与信用归属；oracle 缺失。须由父级仲裁、ID 分配和信用生产者提交绑定当前 RTL 的连接及独立规则。
    completion: >-
      集成侧分别证明不同 UID 的匹配/不匹配、稳定窗、真实授信、同沿许可和最终终态；叶级查询/重发只作局部佐证。合同和跨层观察未取得前保持 deferred。
    status: deferred
    reason: "OPEN-INTEGRATION：1 位 io_id 与无键 grant 不能关闭父级全宽 ID、稳定窗和信用归属。"
  - id: S-PROTOCOL-FIELDS
    requirement: MMIO-PROTOCOL-FIELDS
    behavior_group: G-WRITE
    checkpoints: [C-PROTOCOL-FIELDS]
    stimulus: >-
      协议与设计负责人提供当前协议的固定版本、完整字段清单、允许向量和父级补齐/裁剪证据。以真实 CHI 与上游生产者分别改变有语义字节、属性、dataCheck、poison、respErr、非读 data 和无语义字段，再配同路由的干净向量；前态按同一事务合法发送与返回规则建立。
    expected: >-
      在真实有效与接受沿比较完整 CHI flit 和叶级全部导出字段 io_chi_tx_req_bits_*、io_chi_tx_dat_bits_*、io_chi_rx_rsp_bits_*、io_chi_rx_dat_bits_*，并核对上游实际消费的 io_resp_bits_data、denied、corrupt 精度。确认读出 64 位范围、整拍校验贡献、非读 data 语义、缺位补齐/裁剪及错误优先级。不得通过读取 DUT 输出补造缺失协议规则。
    oracle: >-
      当前无完整协议版本和独立编码/错误条款，oracle 缺失；固定候选向量和 RTL 位宽只支持局部刻画。需要协议规范、字段补全路径和上游消费者精度证据。
    completion: >-
      逐字段和异常历史确认适用域，完成独立向量对照与全消费者端对账；对未导出字段给出确证裁剪或补齐责任。合同未取得前保持 deferred，不把局部字节向量通过当作完整协议验证。
    status: deferred
    reason: "OPEN-CONTRACT：缺当前协议版本、完整 flit 语义、非读 data 和消费者读取精度，无法建立独立完整 oracle。"
  - id: S-PARENT-PROGRESS
    requirement: MMIO-PARENT-PROGRESS
    behavior_group: G-RESULT
    checkpoints: [C-PARENT-PROGRESS]
    stimulus: >-
      父级与对端在途提供 A/B，按合同允许的 ready 背压、延迟返回、信用授予和上游等待调度两笔事务；分别取满足公平/服务前提的历史和故意缺该前提的诊断，联合观察仲裁、TXREQ、TXDAT、RXDAT、返回、消费与重发时间线。
    expected: >-
      每个 UID 按独立调度或时限合同得到发送、必要返回、消费与终态；叶级 io_req_ready、io_waitOnReadReceipt 只作局部状态佐证。有限测试窗口只能说明所排历史的局部完成，不能证明任何合法背压下最终服务或无饥饿。
    oracle: >-
      当前缺少系统级调度、顺序、公平性、返回或 ready 限期合同，oracle 缺失。须由父级和对端提供绑定当前实例的服务假设与允许停等条件。
    completion: >-
      父级提交多事务恢复、次序、时延或时限的逐事务证据，并明确不可保证的等待条件。取得独立公平/进展合同并实际对账前保持 deferred。
    status: deferred
    reason: "OPEN-INTEGRATION：缺父级与对端调度、公平性、服务时限和集成时间线。"
  - id: S-RESET-ISOLATION
    requirement: MMIO-RESET-ISOLATION
    behavior_group: G-RESET
    checkpoints: [C-RESET-ISOLATION]
    stimulus: >-
      父级和对端先建立已对外接受 A，且 A 的 TXREQ/TXDAT、旧返回或信用仍可能在途；由复位源按系统合同断言并释放 reset，经过规定的静默、排空或隔离窗口后接收不同身份的 B。须包含 A 已产生外部不可撤回写副作用的案例。
    expected: >-
      按复位世代逐项核对 A 的旧 flit、旧返回、旧 grant、外部副作用与 B 的发送、返回和消费归属。A 的本地资格被撤销只是必要条件，不能证明旧外部效果已被取消或隔离；旧返回/信用不得归入 B，外部提交结果须符合独立合同。
    oracle: >-
      当前叶切点无 epoch、取消确认、返回身份、外部提交状态或父级路由，oracle 缺失。需要设计与集成负责人提供复位分发、取消/排空、对端终态和世代隔离合同。
    completion: >-
      父级与对端逐世代结算 A 旧义务、已发生外部副作用以及 B 新事务，证明最早安全新接受沿。未取得跨层合同和观察前保持 deferred，不以 S-RESET-LOCAL 的局部清账关闭。
    status: deferred
    reason: "OPEN-CONTRACT、OPEN-INTEGRATION：缺跨世代复位合同、旧返回隔离和外部副作用终态证据。"
  - id: S-PRESENT-DBID-ONLY
    requirement: MMIO-UPSTREAM-PRESENT
    behavior_group: G-RESULT
    checkpoints: [C-PRESENT]
    stimulus: >-
      尝试从空闲经公开正常握手构造写已交付 TXDAT、尚欠完成且只欠 DBID 的孤立前态。
    expected: >-
      当前候选 TXDAT valid 必须先获得 DBID，故一旦真实 TXDAT 已交付，DBID 也不可仍为欠项。不能通过内部强制或非法事务序列伪造该状态。实际可构造并保留的写欠项是：DBID/TXDAT 已交而欠完成、完成/DBID 已到而欠 TXDAT、仅完成已到而同时欠 DBID/TXDAT。
    oracle: >-
      可达性依据为 MMIO-TXDAT-ACCEPT 与 MMIO-UPSTREAM-PRESENT 的当前推断关系；它只说明当前候选正常域不可达，不是声明其他接口永远没有该组合。若独立合同改变 TXDAT 授权前提，须复核本单元格。
    completion: >-
      三种可达写欠项由 S-PRESENT 完整覆盖。若未来合同允许不同授权关系，验证负责人重新打开本场景并补定向历史；本阶段按 `na` 保留依据。
    status: deferred
    reason: "当前候选正常路径中 TXDAT 受 DBID 解锁，无法从公开合法握手构造该前态；保留可达的三种写欠项。"
  - id: S-RESET-FLUSH
    requirement: MMIO-RESET-LOCAL
    behavior_group: G-RESET
    checkpoints: [C-RESET-LOCAL]
    stimulus: >-
      当前叶切点无独立 flush、redirect 或 cancel 输入；若父级提供上游取消功能，由父级按最终系统接口构造历史并观察对应终态。
    expected: >-
      当前 DUT 仅接收 reset 并异步撤销本地控制资格。独立取消、重定向和新旧请求副作用应由实际提供者和消费者的跨层接口定义与对账，不能当成当前 64 端口内的隐藏事件。
    oracle: >-
      依据当前 RTL 端口声明和设计规格责任边界，该行为在当前切点不存在可构造输入；跨层 oracle 由父级或系统规格提供。
    completion: >-
      当前 DUT 不实现该检查；跨世代 reset 隔离仍由 S-RESET-ISOLATION 承接，独立取消由父级负责人补证。本场景保留 `out-of-domain` 处置。
    status: out-of-domain
    reason: "当前叶切点没有独立 flush/redirect/cancel 端口，由父系统承接该接口及其终态观察。"
```

## 定向、边界与抽样理由

场景计划不要求覆盖所有字段位的笛卡尔积，而先覆盖能区分规则错误的行为边界和时序交叉：

- 入口与 Txreq 字段先覆盖读、两种写、保留码诊断、读写相反后继、`size=0/3`、`io_id=0/1`、`(MM,NC)` 四组合和满槽旁路。该选择让每个公开布尔属性、尺寸扩展和锁存隔离至少出现一个相反值；随机扩展只补未被这些依赖关系约束的地址、source 与高位数据。
- 写数据定向展开四 lane、全 mask、稀疏 mask `0xA5` 与零 mask，并将 `address[5]` 取 0/1、corrupt 取 0/1，形成四 lane × 两种主要 mask 的八格。数据字节从低到高特意选择奇偶混合值 `01 03 07 0F 1F 3F 7F FE`，使错误字节序、BE 未移位、屏蔽字节残留和校验反转都得到不同输出。零 mask 与 corrupt 是独立结果域诊断，不混入正常支撑集合而抹去异常边界。
- 读数据使用四条地址和四组互异 64 位 lane，并选择 `dataCheck=0x96699696`，其中每组字节的奇偶模式不同；错误用例再翻未选 lane 校验位，能区分“只校验返回 lane”与整拍校验。错误结果域覆盖 DAT/RSP Err 0 到 3、单字节校验翻转、四个单 poison 位、同一入口清零及同沿/跨沿优先级。
- 时序交叉只保留有硬件意义的边界：回执相对 RXDAT 与响应消费为前、同、后；纯完成相对 TXDAT 为前、同、后；RetryAck 相对 grant 为同沿、延后、缺席和早到；上游 ready 为低多沿后解除；TXREQ、TXDAT、RXDAT 在真实接受前后各有背压沿。连续相同周期不增加语义覆盖，只在需要检查保持、幂等或计数错误时保留两个沿。
- `io_id` 实时翻转、提前 RXDAT、重复 RXDAT、重复或跨类 RXRSP 改写、保留码和提前 TXREQ 返回均保留为诊断或 `uncertain` 域。它们用于识别实现边界，不在缺口关闭前取得正常合法生产域信用。
- 字段高位、任意对齐、任意 size/mask、多条目、长时间延迟和多种返回并发属于大状态空间。取得合法域后，用代表性边界加受约束随机补位；当前不得对未确认组合自行宣称可达，也不得用随机量替代开放合同。

## Oracle、配对对照与适用域

当前没有任何行为要求提升为 `confirmed`。所有 active 场景先用当前设计规格的候选语义和输入账本形成 oracle，再尽可能采用独立算术、守恒、固定向量和错误算法对照；这些证据仍受 `inferred` 限制。六个 open 要求对应的 deferred 场景没有足够 oracle，不能通过重复运行或高覆盖率变成独立验收。

| 判据族 | 当前 expected 生成 | 独立或区分性方法 | 当前限制 |
| --- | --- | --- | --- |
| 入口、发送与结果时序 | 以入口双高建立 UID，分别记录 TXREQ attempt、TXDAT/RXDAT、RXRSP 后果、响应消费和释放时间 | 只按真实双高计数；非接受输入不得泄漏；`N^-` 旧载荷决定当沿事件，`N^+` 才出现新状态 | 合法 producer、最早返回拍和系统公平性未确认 |
| TXREQ 字段 | 从接受请求计算 opcode、size 零扩展、锁存地址、实时 `io_id`、AllowRetry/PCrdType 和属性布尔关系 | 固定 `(MM,NC)` 四组、size 0/3、io_id 0/1 配对；比较锁存与实时路径 | 目标 opcode、属性与 ID 稳定合同仍为 inferred/open |
| TXDAT 字节映射 | 从接受请求和 DBID 返回计算 BE、data、dataCheck、poison、corrupt 与路由 | 独立按字节 popcount 和 lane 索引计算；固定 `0x00A50000 / 0xFF7AFFFF` 向量；错误算法反序、错移 BE、反校验 | 完整 CHI flit 与语义字节范围未知 |
| RXDAT lane 与错误 | 从预定 32 字节拍按锁存地址取 64 位，并按独立表合并错误 | 四 lane 字节拼接、整拍 32 字节奇校验、未选 lane 单翻、Err/poison 真值表 | 协议错误合法域、其他 192 位消费者及非读 data 未知 |
| RXRSP/信用/复位 | 按既有发送记录和门状态、边沿 grant、异步复位向量判断后果 | 固定 grant=0 隔离 RXRSP 门控；开/关门同输入对照；同沿/延后/早到 grant 配对；复位期 valid 与释放后首发 | 返回身份、重复规则、多事务 grant 归属和跨世代副作用未知 |

代表性错误算法与配对控制如下。它们用于后续模型、检查器和负对照实现，不是本阶段已执行的测试结果：

| 场景族 | 正确候选规则 | 应被拒绝的代表性错误算法 | 可区分观察 |
| --- | --- | --- | --- |
| 入口与 TXREQ | 仅 `valid && ready` 接受；锁存请求并实时读 `io_id` | 按 `valid` 周期接受；满槽 B 覆盖 A；把第 1 位 io_id 锁存或在阻塞期误计 TXREQ | 多背压沿后的 attempt 数、A/B 字段泄漏、io_id 翻转时的 `txnID` |
| RXRSP 门与重写 | 已有发送且仍有等待才解码；固定 grant=0 时关门无 RXRSP 后果 | 新 TXREQ 同沿提前开资格；只按 valid 解码；门关仍覆盖 TXDAT/响应 | 早到 0x8、valid=0/0x00、关门 0xE/0x4 前后的 wait、query、metadata、denied |
| 信用 | grant 在上升沿采样；RetryAck 沿为 0 时进入查询；早到脉冲不累积 | grant 组合直通撤 query；把 RetryAck 前已结束的 grant 抵扣本次等待 | grant 沿前仍查询且无 TXREQ，沿后才切换；同沿/延后/早到四分支 |
| TXDAT | DBID 后下一沿资格；lane/BE/校验和解字节算术一致 | 纯完成解锁 TXDAT；ready 同沿误记；BE 不搬移、字节反序、禁用字节泄漏、校验反转 | DBID 前后 valid、固定 `0xA5` lane 2 向量、DBID 元数据与 TXDAT 路由 |
| RXDAT 与 lane | TXREQ 先接受；整拍校验；以锁存地址选 lane | TXREQ 同沿接受 DAT；只校验返回 lane；实时入口地址选 lane；字节反序或 size 截窄 | 首沿 ready、未选 lane dataCheck 单翻、四组固定 64 位读值 |
| 错误优先级 | 同沿完成 RSP 决定 denied，DAT 独立决定 corrupt；跨沿黏滞，新入口清零 | 同沿 OR 得 `(1,1)`；DAT 覆盖 RSP；后到干净 DAT 清除 denied；错误串到下一 UID | 同沿 `(0,1)` 与分沿 `(1,1)`，Err2 后干净 DAT `(1,0)`，后继 `(0,0)` |
| 响应与释放 | 唯一 upstream 双高消费；最后义务后 `N^+` ready，B 下一沿接受 | valid 高即消费；消费等同回执或释放；最后义务同沿接受 B；把 B 分类写到 A | 背压连续 valid 的消费数、晚回执前后 wait/ready、B 首接受沿与 `io_isRead` |
| 复位 | 高有效异步复位立即给控制初始图像，复位期入口双高不建 UID，首发 allowRetry=1 | 仅同步沿复位；复位高接受请求；要求无效 payload 清零；复位后沿用 allowRetry=0 | 沿间控制向量、释放后首个 TXREQ、旧 UID 无幽灵响应 |

## 独立模型实现与自检

纯输入候选 oracle 位于 `ut_project/model.py`。模型函数只接收已接受请求、计划中的对端投递以及该 UID 的先前错误状态，不接收 DUT 输出、实际波形或构建内信号。当前基线仍没有独立协议文本，因此模型实现的是上表所列候选 `inferred` 关系；模型自检通过不会把任何要求提升为 `confirmed`，也不构成硬件验收结论。

- 适用配置固定为当前 `DefaultConfig` 叶切点：48 位地址、64 位上游数据、8 位上游字节掩码、32 字节 CHI 数据拍（四个 64 位 lane）、1 位实时 `io_id` 与 12 位 `txnID`。
- 身份映射分开处理：`Request.uid` 是验证侧事务身份，不映射到物理槽或协议 ID；`tx_request(..., live_io_id=...)` 显式接收实时物理路由值并零扩展，不能从返回标签反推。DBID 路由元数据只取自计划中的合格返回。
- 单位与粒度固定为字节：写数据按 8 位 mask 从 `address[4:3]` 选定的 64 位 lane 起始位置逐字节映射到 32 字节拍，`dataCheck` 按每字节总奇校验独立计算；读响应从该拍按锁存地址取完整 64 位 lane，不按 `size` 截窄。`size` 保留上游编码，不在模型中擅自换算。
- 状态按单个已接受 UID 隔离：`ResponseErrors` 是不可变黏滞状态，新事务、新复位世代使用新实例。同沿完成 RSP 决定 `denied` 贡献，RXDAT 独立决定 `corrupt`；缺少独立协议依据前仍保持 `inferred`。
- 复位固定答案为 `request_ready=1` 且其余控制资格和 `isRead=0`，首发 `allowRetry=1`、`pCrdType=0`；无效请求、返回和错误寄存器载荷不要求清零，不把实现未承诺的无效字段纳入比较。
- `ut_project/tests/test_model.py` 使用固定 TXREQ 属性/ID 向量、四 lane 与两种 mask 的 TXDAT 向量、整拍 RXDAT 奇校验/错误真值表和复位首发样本；同时以锁存 `io_id`、错误属性、反序/错移字节、错误校验范围、错误优先级及跨事务错误泄漏等错误算法作负对照，确认比较器能拒绝。
- 尚未确认的 `MMIO-LEGAL-INPUT`、`MMIO-PROTOCOL-FIELDS`、`MMIO-PARENT-*` 与 `MMIO-RESET-ISOLATION` 仍保持 `open`。模型只覆盖当前候选可观察关系，不证明完整 CHI 字段、父级返回归属、公平进展或跨世代副作用隔离。

## 覆盖目标、缺口与退出边界

启动时固定的 `COVERAGE-POLICY.json` 和当前设计规格不可降低：当前基线原生行覆盖率至少 99%、分支至少 99%、toggle 至少 90%，且最终原始行覆盖率必须严格大于 60%；每个正权重功能 group、point 和 cross 默认目标均为 100%。不得删 bin、缩小交叉、关闭正权重点、降低目标或扩大豁免。覆盖命中只说明采样发生，不替代独立 expected、实际比较与完成义务。

后续实现必须建立可执行的一致性检查：8 个 behavior group 覆盖 24 条 requirement；每条 requirement 至少有一个 checkpoint 和 scenario/显式处置；26 个 checkpoint 至少映射到场景；`behavior_matrix` 与 `scenarios` 双向一一对应且无重复或遗漏。用例标签只声明关联，真实信用必须来自当前构建中实际发生的有效字段比较、逐 UID 清账和覆盖产物。

退出范围分为三类：

- 23 个 active / planned 场景是本基线应实现和运行的叶级候选范围。它们只有在新受管构建、新结果目录、合法或明确标注诊断的激励、独立或明确 uncertain 的预期、实际比较及完整清账后，才可按真实结果转为通过或失败；任何真实 `FAIL`、`ERROR`、`XFAIL`、`XPASS`、`SKIP`、`UNCERTAIN` 均须保留。
- 6 个 gap / deferred 场景对应 `OPEN-CONTRACT` 和 `OPEN-INTEGRATION`：合法输入与完整协议、返回归属与保持、父级 ID/信用、系统进展及跨世代复位。取得独立资料并完成跨层对账前，它们阻止硬件通过，但不阻止继续执行其他叶级场景。
- `S-PRESENT-DBID-ONLY` 在当前正常候选域不可达，保留 `na` 的理由；`S-RESET-FLUSH` 无当前叶端口，保留 `out-of-domain` 并由父级承接。两者不等于通过，也不删除原要求边界。

本阶段不填写任何当前 `pass`/`fail`、nodeid、构建结果或覆盖百分比，不运行 DUT。后续运行结果应引用本工作区的新签名回执和精确用例，更新同一份当前矩阵；历史旧包、旧收据和旧覆盖始终只作只读参考，不能关闭当前基线任何条目。
