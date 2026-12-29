# slice1 验证规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `Slice_1` · [来源与回归证据](../../../manifest/slice1.json)

新增 A 通道 echo_isKeyword 输入。通过当前实例的 SinkA 原生信号检查 valid 和关键字的四种组合及撤销，期望空闲时清零、有效时按输入传递。保留原目录、仲裁、数据和回压场景。此局部检查不能推导跨切片一致性。

使用 UCV 的原生构建，种子 1，单 worker，选择该 DUT 的全部测试。按物理行汇总原始行及分支计数，门槛 60%，保留分支与翻转原始统计。功能组按原有目标登记。未闭合项保留，资产验收不代表硬件签核。

### 本次 UCV 回归范围

本次保留前次交付摘要中的 57 个用例节点，当前完整选择共 71 个，包含环境自检。相对前次摘要增加 14 个节点，其中包括预置工程已有的增量。原始行命中 6049/7499（80.66%），未排除生成封装。功能覆盖率为 100.00%。用例统计为 63 PASS、1 XFAIL、7 FAIL。

当前失败节点中，7 个在旧摘要中也曾失败，0 个为本次新增失败节点。节点重叠不能证明根因相同。保留全部比较和反例，硬件归因待确认。逐例结果见来源清单的 `non_pass` 与 `incremental_review`。

## 历史合同与证据范围（task-41）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 范围与依据状态

本文档按 `ut_project/docs/spec/design/slice1.md` 的 12 个功能点（FC）与 12 个检查点（CK）展开必测场景、结果域和完成义务。资料模式为 `derive`：启动时 `UTProject(action="inspect")` 的 `documents` 为空，工作区只有 `inputs/rtl/` 下 85 个展开 RTL 文件和工程脚手架；`ut_project/workspace.json`、`ucv.json`、`testbenches/slice1/` 不作为独立规格证据。因此本文所有 expected 均来自接口握手守恒、输入历史和 RTL 推导（`inferred`），精确协议编码、策略和取消语义保持 `open`，不存在 `confirmed` oracle。

场景标记（后续 `@pytest.mark.scenario("S-...")`）与矩阵单元（后续 `ut_check("M-...")`）只声明关联；真实比较、run、nodeid 与波形证据在实现/执行阶段写入 `docs/reviews/` 和交付报告。本文不填写尚未执行的 PASS/FAIL。

## 行为划分与结果域

行为族、功能点（FC）、场景（S）和矩阵单元（M）分层维护：每个 M 单元对应同一 FC 下的一个场景和一个检查点，并给出一个可独立出错的必验结果。能够独立出错的响应归属、完成次数、数据内容、稳定性、禁止副作用分项成行，不合并为笼统的“行为正确”。下表按检查点列出全部矩阵单元；`gap` 项保留为未证明结果域，不得用删除或放宽删除。

| 检查点（CK） | 正常完成域 | 边界/背压域 | 身份与禁止副作用域 | 缺口（gap）域 |
|---|---|---|---|---|
| CK-A-ADMIT | M-A-SINGLE-ONCE, M-A-MULTI-IDENTITY, M-PF-ACCEPT-ONCE | M-A-BP-STABLE | — | M-A-PF-SAMECYCLE, M-A-ADDR-ALIAS |
| CK-HIT-D | M-HIT-READ-DATA, M-HIT-WRITE-ONCE, M-HIT-WRITE-READBACK | — | M-HIT-READ-NOTX | M-HIT-FIELD-MAP, M-HIT-WAY-REPLACE |
| CK-MISS-LIFE | M-MISS-TXREQ-EMIT, M-MISS-REFILL-DATA, M-MISS-INSTALL-HIT, M-MISS-MERGE-ONCE, M-MISS-CONC-DRAIN | — | — | M-MISS-MERGE-TX, M-MISS-ERR-PROP, M-MISS-CAPACITY |
| CK-TX | M-TX-RESP-MATCH | M-TX-STABLE | M-TX-ID-LINK | M-TX-RETRY-ERR, M-TX-RXSNP-45 |
| CK-PROBE | M-PROBE-B-C-TX, M-PROBE-MISS | — | M-PROBE-DATA, M-PROBE-ISOLATION | M-PROBE-STATE-TRANS, M-PROBE-ADDR-45 |
| CK-RELEASE | M-C-RELEASE-ONCE, M-C-RELEASE-DATA | M-C-BP-STABLE | — | M-C-CONTRACT-ERR |
| CK-PCRD | M-PCRD-QUERY-BITS, M-PCRD-GRANT-RELEASE | — | M-PCRD-NOGRANT-NOTX, M-PCRD-PORT-SWEEP | M-PCRD-TIMING |
| CK-PFT | M-PF-MISS-RESP, M-PF-MISS-REFILL, M-PF-HIT-RESP | — | M-PF-TRAIN-FIELDS | M-PF-CDP-MAP, M-PF-EVICT |
| CK-HINT | M-HINT-EVENT, M-HINT-QUIET | M-HINT-BP | — | M-HINT-FIELD-MAP |
| CK-DIAG | M-DIAG-REFILL-ONCE, M-DIAG-L2MISS, M-DIAG-PERF-DELTA | M-DIAG-IDLE | — | M-DIAG-ERROR, M-DIAG-MAP |
| CK-RESET | M-RESET-TERMINATE, M-RESET-POST-FIRST | — | — | M-RESET-INFLIGHT, M-RESET-NORST |
| CK-DFT | M-DFT-IDLE-ACK, M-DFT-IDLE-DATA | — | — | M-DFT-MBIST, M-DFT-SAFE |

不在本 DUT 责任内的行为不列为矩阵行：L1 缓存实现与合法 A/C/E 请求生成、Home Node/内存控制器对 TX 的响应内容与 DDR、跨切片仲裁与全局一致性排序、CHI 外部链路、SRAM 物理行为与 MBIST 控制器算法由上层或外部承接（见设计规格责任边界）。这些承接项不因未列入矩阵而被算作已证明。

## 合法前态、禁止副作用与完成义务

合法前态与历史（硬件事务条件，不是测试 API）：

- 功能前态从复位释放开始；A 与预取地址/tag/set 按合法请求提供。命中场景先用合法缺失、回填、安装路径建立缓存行；监听命中场景先建立缓存行再注入 RXSNP；C release/writeback 场景先建立与待回送 C 对应的在途探测/事务（对应关系由 RTL 推断，标注 `inferred`）；RX 响应只在对应 TX 握手后以匹配身份回送。
- 背压通过接收端 `ready` 拉低实现，发送端保持 `valid` 与载荷不变；任何背压都不是丢事务理由。
- 同拍 A 与预取冲突、未知 opcode、未匹配 RX、越界 alias、乱序/重试组合和在途复位取消（`open`）不作为正常功能反例；需要时必须先在独立合同中确认合法域。

禁止副作用（独立检查项，分别或合并进入 M 单元）：

- 每个被接受事务只产生一次归属正确的完成；不得丢失、重复或把完成归属到其它身份。
- 纯命中不得为该行发起 TXREQ；空闲窗口和无关流量不得产生 TXREQ、dataRefill、error、l2Miss、hint、prefetch_train、cdp_triggers 或 perf 计数增加。
- 监听、预取/提示、写回、诊断和复位不得改变无关缓存行的数据、命中行为或一致性状态。
- 未授权信用不得被对应类型的 TX 消耗；`grant` 到达前对应类型 TX 不发射。
- MBIST/DFT 空闲输入不得干扰功能事务或破坏功能阵列内容。

完成义务（按检查点）：

- 每个已接受 A、预取、C、监听、缺失或 writeback 事务必须在有限观察窗口内得到与身份匹配的实际握手/有效沿；仅靠总线静默不能判完成。
- 窗口结束仍有未偿还事务、缺少匹配完成、出现重复/额外完成或身份错配均判 FAIL；窗口只是完成预算，不是允许迟到的依据。
- 缺失生命周期结束须观察到 MSHR 释放的外部效应（如再次访问命中且无新 TXREQ）、全部在途事务清空；信用查询须得到 grant 或按合同撤销；复位后首个新事务完成且无复位前残留完成。

## 时序类型与观察点

| 通道/接口 | 时序类型 | 有效/采样条件 | 完成或观察义务 |
|---|---|---|---|
| `io_in_a_*` | valid/ready 握手 | 上升沿 `valid && ready` 接受一次 | 每笔接受请求后续唯一 D/B/TX 响应 |
| `io_in_b_*` | valid/ready 握手（slice 发起） | 上升沿 `valid && ready` 发出探测 | 收到匹配 C 并最终 TX 完成 |
| `io_in_c_*` | valid/ready 握手 | 上升沿 `valid && ready` 接受一次 | 后续唯一完成/TX 响应，写回数据可回读 |
| `io_in_d_*` | valid/ready 握手 | 上升沿 `valid && ready` 由 L1 接收 | 每个已接受请求恰好一次 |
| `io_in_e_*` | 单周期 valid 采样（无 ready） | 上升沿采样 `valid/sink` | 与 D 完成对应（精确关系 `open`） |
| `io_out_tx_req/rsp/dat` | 握手 + 背压保持 | `valid && !ready` 期间载荷稳定；上升沿 `valid && ready` | 收到匹配 RX 后推进/完成 |
| `io_out_rx_rsp/dat` | valid 采样（无 ready） | 上升沿按 `txnID` 匹配未决 TX | 对应 TX 事务完成一次 |
| `io_out_rx_snp` | valid/ready 握手（slice 接收） | 上升沿 `valid && ready` 接受 | 命中走 B→C→TX，未命中直接 TX 完成 |
| `io_prefetch_req` | valid/ready 握手 | 上升沿 `valid && ready` 接受一次 | 后续 resp/train 完成 |
| `io_prefetch_resp` | valid/ready 握手（无负载） | 上升沿 `valid && ready` | 无负载完成，无法识别对应请求（OP-3） |
| `io_prefetch_train` | 单周期 valid（无 ready） | 上升沿 `valid` | 只对应真实预取/命中/替换事件 |
| `io_l1Hint` | valid/ready 握手 | 上升沿 `valid && ready`，背压保持 | 每符合条件事件一次，无无关触发 |
| `io_cdp_triggers` | 单周期 valid（无 ready） | 上升沿 `valid` | 只对应真实事件（触发条件 `open`） |
| `io_dataRefill` / `io_error` / `io_l2Miss` | 事件/电平，无 ready | 上升沿采样 | 只在真实事件窗口出现，空闲静默 |
| `io_perf_0..16` | 寄存计数，无 ready | 上升沿采样 | 真实事件变化，空闲不变（事件定义 `open`） |
| `io_pCrd_0..15` | `query_valid/bits` 输出 + `grant` 输入 | 上升沿采样/等待，无 ready | 查询-授权-发射一致，无越权消耗 |
| `boreChildrenBd_bore_*` | req/ack 握手（MBIST 包装） | 上升沿采样 ack/outdata | 读回与写入一致（合同 `open`） |
| `reset` | 异步高有效 | `posedge reset` 立即作用于带复位分支寄存器 | 可确认输出回复位值，无虚假 valid（OP-7） |

## 基础事务 API 最小合同

后续基础 API 用例通过 `Slice1Env.create_transaction`/`send_request` 取得
`Slice1Transaction`，由环境唯一持有的 Driver、Monitor 与 `Execution` 完成时序，测试层
不直接写引脚，也不在 Execution 内执行额外 `Step`。一个事务的四个阶段必须保持可区分：

- `CREATED -> OFFERED`：`await tx.send()` 只把完整请求交给 `SyncDriver` 并运行到首个等待点，
  不推进时钟；“已发出”不表示 DUT 已经接受。
- `OFFERED -> ACCEPTED`：`await tx.accepted()` 只在真实 A 通道上升沿
  `valid && ready` 后完成，并保存该接受事件。
- `ACCEPTED -> RESPONDED`：`await tx.wait_response()` 只消费响应流的首个 D 握手，
  保存本次实际采样宽度；任何 D `source` 与已接受 A `source` 不一致立即失败。
- `RESPONDED -> FINISHED`：`await tx.finish(expected=...)` 必须收到独立
  `DResponseExpectation`，比较通过后才结束；可选静默窗口若观察到额外 D 响应则失败。
  超时、身份错配、宽度或值比较失败均不得变成 `FINISHED`。

请求边界只接受完整、位宽合法的 A 字段；未知字段、缺失字段、非整数和越界值均在到达引脚前
报错，缺失字段不以零补齐。`DResponse.sampled_widths` 保留本次真实绑定宽度，
`D_RESPONSE_SPEC_WIDTHS` 与独立 expected 保留规格精度；绑定裁剪不能改写 expected，
宽度不一致直接判失败。`DResponseExpectation.full` 要求全部 8 个导出字段；
`DResponseExpectation.predicate` 允许仅以已由独立历史确定的性质（例如响应身份）作后续临时
判据，但不得用实际响应反推该性质。

后续最小基础事务候选为 `opcode=4`（`MainPipe_2.sv:758-759` 识别为 `req_get`）、`param=0`、
`size=6`、`source=1`、行对齐 `address=0x1000`、`req_source=0`、`alias=0`、
`vaddr=0x1000`、`need_hint=0`、`corrupt=0`，状态为 `inferred`。可独立判定的性质是：
该完整请求被 A 握手恰好一次接受；返回的 D 响应保留实际宽度且 `D.source` 等于该请求身份；
在完成预算内只观察一次 D 本事务响应。精确 opcode/param/size 合法组合、地址对齐规则及 D
字段编码仍缺独立 L1-L2 合同（`open`，见 FC-A-ADMIT/FC-HIT-D），合同补齐前不得把该候选
或任意错误响应编码升级为 `confirmed` oracle。

## 基础 API 定向实测（阶段 12）

定向真实 DUT 节点为
`tests/test_transaction_api.py::test_api_single_request_returns_first_response_and_finishes`，
显式关联场景 `S-A-ACCEPT`，并在同一节点用 `ut_check("M-A-SINGLE-ONCE", ...)` 比较输入接受
历史、唯一响应计数和响应 `source`。该节点通过公开 `Slice1Env.create_transaction` /
`Slice1Transaction` API 发送一笔完整 A 请求，不直接驱动引脚；请求为 `opcode=0, param=0,
size=6, source=0x2A, address=0x1234567800, req_source=1, alias=0,
vaddr=0x12345678, need_hint=0, corrupt=0`。其 opcode 合法域和精确 D 编码仍为 `inferred/open`，
因此独立 expected 只锁定已由输入历史决定的 `source=0x2A`，同时由环境比较器核对全部 D 采样
宽度与规格宽度一致，不对尚未确认的 opcode/param/sink/denied/data/corrupt 编码作过度断言。

合法前态先复位，再推进 1024 拍，等待 `MainPipe_2.resetIdx` 初始化扫描结束；随后请求必须在
真实 A 握手沿恰好接受一次，只消费首个 D 握手，使用 `DResponseExpectation.predicate(source=...)`
独立比较，并在 `quiet_cycles=2` 内确认没有额外 D 响应，最后才进入 `FINISHED`。文档更新前
成功定向运行 `results/20261226T060935Z-22110768` 为 `PASS: 1 / FAIL: 0`；更早运行
`results/20261226T060817Z-debeeae2` 因用例未等待 1024 拍初始化扫描而在 12 拍后超时，属于
测试时序准备错误，已修正后复跑，不作为 DUT 缺陷保留。阶段 12 只证明该单笔 API 路径；精确
字段编码、多笔身份交叉、背压、命中/缺失回填及全部其他 active 场景仍未在此定向节点验证。

## 独立 oracle 来源、适用范围与限制

| Oracle 对象 | 独立依据 | 适用范围 | 限制/未证明 |
|---|---|---|---|
| 事务接受与守恒 | 输入握手历史 + `valid && ready` 上升沿规则（RTL/接口推断） | A、C、预取、RXSNP 的接受计数与后续完成归属 | 无独立协议文档；不证明仲裁优先级或重试策略（`open`） |
| 行数据内容 | 测试环境在合法回填或写命中时提供的明确数据 | HIT/MISS/PROBE/RELEASE 的 D/TX 数据比较 | 不读取 DUT 内部阵列（OP-4），不证明 ECC 编码 |
| 身份与地址 | 输入 `source`/`address`、TX 发出的 `txnID/dbID` 关联历史 | 响应归属、乱序 RX 匹配、probe/release 身份对应 | `address[7:6]`/`set[9]`、RXSNP 45 位、error 46 位未确认（OP-1/2/6） |
| 协议稳定性 | `valid && !ready` 期间载荷不变的不变量 | A/C、TX、hint、prefetch_req 背压 | 只证明受检通道稳定性；CHI phase/retry `open` |
| 禁止副作用 | 无关行回读不变、空闲窗口无事件、无多余响应 | 命中、监听、预取、诊断、信用、复位、DFT | 内部 MSHR/目录/way 状态无直接探针（OP-4），靠外部效应间接核对 |
| 复位常量 | RTL 中带复位分支寄存器的常量值（`inferred`） | 可观察输出在 reset 期间/释放后的值 | 无复位分支寄存器不确定；在途取消语义 `open`（OP-7） |
| 诊断/perf 事件 | 真实事件窗口 + 事件次数与 perf 变化对账 | dataRefill/l2Miss/perf 的“有事件才上报/变化” | 精确延迟口径、perf 编号定义与 6 位溢出 `open`（OP-1/OP-5） |

以上 oracle 均不是 `confirmed` 独立来源；凡精确编码/策略未确认的单元在 `behavior_matrix` 中保持 `gap`，不靠读取 DUT 观测反推 expected。

## 定向与抽样理由

状态空间大（30 位 tag、512 sets × 8 ways、16 MSHR、16 信用端口、12 位 txnID/dbID、多通道背压组合），不做全笛卡尔积，按以下层次定向并保留后续抽样责任：

- 定向必测：握手首拍与背压（ready=0 单拍/多拍、恢复首拍）；地址边界（set 低位/高位、tag 边界、off、以及 OP-2 的 `[7:6]` 与 `set[9]` gap）；资源边界（单笔、同线两笔、并发多笔、16 MSHR 满为 gap、16 信用端口逐个覆盖）；身份交叉（多个不同 source/txnID 并发、乱序 RX 响应）；结果域分支（命中 vs 缺失、预取命中 vs 缺失、监听命中 vs 未命中、真实事件 vs 空闲）；复位（空闲 active，在途与无复位分支为 gap）。
- 分层抽样（待实现阶段）：按结果域 → 资源占用（MSHR/信用）→ 地址/ID 边界 → 背压/时序长度分层，每层核对实际到达输入与比较；固定种子不等于覆盖边界。随机 PASS 不替代上列定向角点；每层未到达的结果保持 gap/未测，不用随机总数掩盖。
- 回绕与长序列（txnID/dbID 12 位、队列深度 16、perf 6 位）列为后续抽样目标；当前没有定向回绕场景，不声称已覆盖。
- 非法激励（未知 opcode、未匹配 RX、越界 alias、无 grant 却期望发射）不作为正常功能反例；合法输入域未确认项保留 gap。

## 场景关联表

下表逐场景说明合法前提与历史、合并/拆分依据、可区分正误的差异，以及对应的检查点与矩阵单元。状态 `active` 的 `planned` 单元待实现阶段通过 `ut_check("M-...")` 逐项比较；`deferred` 场景对应的 `gap` 单元保持未证明，补测前不得算通过。

| 场景 ID | 需求 / CK | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异（可区分点） | 矩阵单元（待实现 nodeid） | 状态 |
|---|---|---|---|---|---|---|
| S-A-ACCEPT | FC-A-ADMIT / CK-A-ADMIT | 复位后，L1 送合法 A 请求（不同 source/address），仅在上升沿 `valid&&ready` 接受 | 单笔与多笔身份分别成行：丢失/重复/身份错配可独立出错 | 正确：每笔一次后续响应；错误：丢一笔、重复响应或响应归属错误 | M-A-SINGLE-ONCE, M-A-MULTI-IDENTITY | active |
| S-A-BACKPRESSURE | FC-A-ADMIT / CK-A-ADMIT | L1 在 `ready=0` 时保持 `io_in_a_valid=1` 和同一载荷多拍 | 背压稳定性与接受次数独立于正常单拍完成 | 正确：载荷不变且只接受一次；错误：载荷变化、提前消费或重复接受 | M-A-BP-STABLE | active |
| S-PF-ACCEPT | FC-A-ADMIT / CK-A-ADMIT | 复位后，L1 在无 A 竞争时送合法预取请求，仅在上升沿 `valid&&ready` 接受 | 预取入口与 A 入口共享 task 但地址/tag 映射不同，单列场景 | 正确：接受一次并得到唯一 train/resp；错误：未接受、丢失或重复 | M-PF-ACCEPT-ONCE | active |
| S-A-PF-SAMECYCLE | FC-A-ADMIT / CK-A-ADMIT | 同一上升沿 A 与预取请求均 valid（合法域待确认） | 同拍冲突是独立仲裁结果，RTL 推断 A 优先但无独立合同 | 正确/错误：差异在受理归属；当前无法独立判定正确方 | M-A-PF-SAMECYCLE | deferred |
| S-A-ADDR-ALIAS | FC-A-ADMIT / CK-A-ADMIT | 构造仅 `address[7:6]` 或 `set[9]` 不同的两个地址请求 | 地址位语义未确认，独立于普通地址命中 | 正确/错误：差异在同/不同行与命中；当前无独立依据 | M-A-ADDR-ALIAS | deferred |
| S-HIT-READ | FC-HIT-D / CK-HIT-D | 先经合法缺失/回填建立含已知数据的缓存行，再发读命中（独立 source） | 数据正确性、无 TXREQ 副作用可独立出错，分两行 | 正确：数据等于回填数据且无 TXREQ；错误：数据错、重复 D 或多余 TXREQ | M-HIT-READ-DATA, M-HIT-READ-NOTX | active |
| S-HIT-WRITE-READBACK | FC-HIT-D / CK-HIT-D | 已缓存行上发写命中写入新数据，再发读回请求 | 写完成次数与写后回读数据可独立出错，分两行 | 正确：写完成一次且回读等于写入值；错误：丢/重完成或回读旧值 | M-HIT-WRITE-ONCE, M-HIT-WRITE-READBACK | active |
| S-HIT-FIELD-MAP | FC-HIT-D / CK-HIT-D | 命中事务上核对 D 通道精确字段与目录 meta | 精确编码/状态映射缺少独立合同（FC-HIT-D `open`） | 正确/错误：差异在字段编码与状态转换；当前无法独立判定 | M-HIT-FIELD-MAP | deferred |
| S-HIT-EVICT-WAY | FC-HIT-D / CK-HIT-D | 以可区分数据填满同一 set 的 8 路后访问新 tag | 替换策略与内部 way 不可观测（OP-4），独立缺口 | 正确/错误：差异在被替换路与后续命中；当前无合同 | M-HIT-WAY-REPLACE | deferred |
| S-MISS-FILL | FC-MISS-LIFE / CK-MISS-LIFE | 复位后对未缓存行发读请求，接受后 Home Node 回送匹配 txnID 的数据 | TXREQ 发出、回填数据、安装后命中可独立出错，分三行 | 正确：各一次且数据/命中正确；错误：无 TXREQ、数据错、重复完成或未安装 | M-MISS-TXREQ-EMIT, M-MISS-REFILL-DATA, M-MISS-INSTALL-HIT | active |
| S-MISS-MERGE | FC-MISS-LIFE / CK-MISS-LIFE | 同线首个缺失未决时再发同线请求（不同 source），随后回填 | 完成守恒可判；精确 TX 合并/重试策略不可判（`open`），分行 | 正确：两个请求各完成一次；错误：丢/重完成；TX 次数差异待合同 | M-MISS-MERGE-ONCE, M-MISS-MERGE-TX | active |
| S-MISS-CONCURRENT | FC-MISS-LIFE / CK-MISS-LIFE | 对多个不同未缓存行并发发请求（不超推断容量），按各自 txnID 回填 | 多事务身份交叉与清空义务独立于单笔 | 正确：各完成一次且全部清空；错误：串扰、丢/重或悬挂 | M-MISS-CONC-DRAIN | active |
| S-MISS-RETRY | FC-MISS-LIFE / CK-MISS-LIFE | Home Node 对未决 TX 返回错误/重试类 RX 响应 | 错误/重试传播规则 `open`，独立于正常回填 | 正确/错误：差异在重试/报错与 MSHR 终态；当前无合同 | M-MISS-ERR-PROP | deferred |
| S-MISS-CAPACITY | FC-MISS-LIFE / CK-MISS-LIFE | 尝试填满推断的 16 MSHR 后追加请求 | 容量/背压/合并上限策略无独立合同（OP-4） | 正确/错误：差异在第 17 笔背压或拒绝；当前无依据 | M-MISS-CAPACITY | deferred |
| S-TX-STABLE | FC-TX-PROTO / CK-TX | 缺失/探测使 TX 通道 valid 后拉低对应 `ready` 多拍再释放 | 载荷稳定与跨通道 txnID 关联可独立出错，分两行 | 正确：背压期间位稳定且 ID 一致；错误：载荷/valid 波动或 ID 不匹配 | M-TX-STABLE, M-TX-ID-LINK | active |
| S-TX-RESP-MATCH | FC-TX-PROTO / CK-TX | 多个未决 TX 以不同 txnID 并发，乱序回送匹配 RX 响应 | 身份交叉与响应归属独立于正常单事务 | 正确：各 RX 匹配正确事务；错误：错配、串扰或丢完成 | M-TX-RESP-MATCH | active |
| S-TX-RETRY | FC-TX-PROTO / CK-TX | TX 收到错误/重试 RX 响应 | CHI 错误编码与重试时序 `open` | 正确/错误：差异在传播与重试；当前无合同 | M-TX-RETRY-ERR | deferred |
| S-TX-RXSNP-ADDR | FC-TX-PROTO / CK-TX | 注入 RXSNP，其中 45 位地址需对应内部 48 位地址 | 高位扩展约定未确认（OP-6） | 正确/错误：差异在地址匹配；当前无合同 | M-TX-RXSNP-45 | deferred |
| S-PROBE-HIT | FC-PROBE / CK-PROBE | 先建立缓存行，再注入匹配 RXSNP；L1 回送带已知数据的 C 响应 | 闭环次数、数据内容、无关行隔离可独立出错，分三行 | 正确：B→C→TX 各一次、数据一致、无关行不变；错误：缺/重握手、数据错或串改无关行 | M-PROBE-B-C-TX, M-PROBE-DATA, M-PROBE-ISOLATION | active |
| S-PROBE-MISS | FC-PROBE / CK-PROBE | 对未缓存行注入 RXSNP，同时保留一个无关缓存行 | 监听未命中的副作用与完成独立于命中路径 | 正确：无 B、无无关行变化、有限窗口内 TX 完成；错误：误发 B、串改无关行或无完成 | M-PROBE-MISS | active |
| S-PROBE-STATE | FC-PROBE / CK-PROBE | C 响应携带不同 dirty/state 变体；以及 RXSNP 45 位地址高位变化 | 状态转换表与地址映射均 `open`（OP-6），分别成行 | 正确/错误：差异在状态/数据转换与地址匹配；当前无法独立判定 | M-PROBE-STATE-TRANS, M-PROBE-ADDR-45 | deferred |
| S-C-RELEASE | FC-RELEASE / CK-RELEASE | 建立与待接受 C release/writeback 对应的在途状态，C 携带已知数据 | 完成次数与写回数据可回读独立出错，分两行 | 正确：接受一次、唯一完成、后续回读为 C 数据；错误：丢/重完成或数据未更新 | M-C-RELEASE-ONCE, M-C-RELEASE-DATA | active |
| S-C-BP | FC-RELEASE / CK-RELEASE | L1 在 `io_in_c_ready=0` 时保持 C valid 与载荷多拍，随后多笔顺序送入 | 背压稳定性与多笔顺序守恒独立于单笔 | 正确：载荷稳定、顺序不丢不重；错误：载荷变化、乱序或重复接受 | M-C-BP-STABLE | active |
| S-C-CONTRACT | FC-RELEASE / CK-RELEASE | 不同 C opcode 与 corrupt/denied 标志变体 | opcode 语义与错误传播缺少独立合同（FC-RELEASE `open`） | 正确/错误：差异在 opcode 响应与标志传播；当前无合同 | M-C-CONTRACT-ERR | deferred |
| S-PCRD-QUERY-GRANT | FC-PCRD / CK-PCRD | 事务需要信用时观察对应 `io_pCrd_i_query_valid/bits`，按查询回送 grant | 查询字段与授权后发射可独立出错 | 正确：bits 稳定一致、授权后 TX 发射；错误：字段漂移或未授权发射 | M-PCRD-QUERY-BITS | active |
| S-PCRD-NOGRANT | FC-PCRD / CK-PCRD | 观察到查询后延迟若干拍再给 grant，并施加背压 | 未授权禁止发射与 grant 后发射可独立出错，分两行 | 正确：未授权无发射、授权后一次发射；错误：越权发射或授权后不发射 | M-PCRD-NOGRANT-NOTX, M-PCRD-GRANT-RELEASE | active |
| S-PCRD-PORT-SWEEP | FC-PCRD / CK-PCRD | 多端口（16 端口逐个）以不同 pCrdType/srcID 并发/顺序查询授权 | 端口/身份交叉独立于单端口 | 正确：各端口对应一致无串扰；错误：错端口授权、字段混用 | M-PCRD-PORT-SWEEP | active |
| S-PCRD-TIMING | FC-PCRD / CK-PCRD | 查询/授权/回收的精确时序与每类型额度边界 | 协议与额度 `open`（FC-PCRD） | 正确/错误：差异在时序与额度；当前无合同 | M-PCRD-TIMING | deferred |
| S-PF-MISS | FC-PFT / CK-PFT | 对未缓存行发合法预取请求，接受后允许回填并观察响应 | 响应完成与回填安装正确性可独立出错，分两行 | 正确：resp 一次、回填可读；错误：无响应、重复响应或数据错 | M-PF-MISS-RESP, M-PF-MISS-REFILL | active |
| S-PF-HIT | FC-PFT / CK-PFT | 对已缓存行发合法预取请求，并观察训练输出与已有行 | 已缓存行不被破坏与训练字段对应可独立出错，分两行 | 正确：行数据不变、响应/训练一次且字段匹配；错误：数据变、丢响应或字段错配 | M-PF-HIT-RESP, M-PF-TRAIN-FIELDS | active |
| S-PF-CD-CONTRACT | FC-PFT / CK-PFT | 触发 CDP/替换训练事件并核对 cdp_triggers 与训练字段 | CDP 触发条件与 eviction/pfSource 编码 `open` | 正确/错误：差异在触发与字段；当前无合同 | M-PF-CDP-MAP, M-PF-EVICT | deferred |
| S-HINT-EVENT | FC-HINT / CK-HINT | 发送带提示/命中属性的合法请求，接收端允许 hint 握手 | hint 身份与次数独立于背压与静默 | 正确：一次 hint 且 sourceId 匹配；错误：丢 hint、重复或身份错 | M-HINT-EVENT | active |
| S-HINT-BP | FC-HINT / CK-HINT | 在 `io_l1Hint_valid` 时保持 `ready=0` 多拍再释放 | 背压保持与不丢失独立于正常握手 | 正确：字段稳定且释放后一次握手；错误：字段变化或丢 hint | M-HINT-BP | active |
| S-HINT-QUIET | FC-HINT / CK-HINT | 只发无提示属性的无关流量，观察窗口内无 hint | 禁止副作用独立于命中与背压 | 正确：窗口内无 hint；错误：出现误导性 hint | M-HINT-QUIET | active |
| S-HINT-MAP | FC-HINT / CK-HINT | 变化触发条件与 isKeyword/hasData/isDcache 属性 | hint 触发与字段映射 `open`（FC-HINT） | 正确/错误：差异在触发与字段；当前无合同 | M-HINT-FIELD-MAP | deferred |
| S-DIAG-REFILL | FC-DIAG / CK-DIAG | 真实缺失→回填，同时保留无回填空窗 | dataRefill 次数与 l2Miss 指示可独立出错，分两行 | 正确：真实回填一次 dataRefill、真实缺失有 l2Miss；错误：漏报/多报 | M-DIAG-REFILL-ONCE, M-DIAG-L2MISS | active |
| S-DIAG-IDLE | FC-DIAG / CK-DIAG | 复位后无事务的空闲窗口 | 静默义务独立于事件上报 | 正确：无 valid/l2Miss/perf 变化；错误：虚假上报或计数漂移 | M-DIAG-IDLE | active |
| S-DIAG-PERF | FC-DIAG / CK-DIAG | 有真实事件窗口与紧邻无事件窗口对照 | perf 变化方向与无事件不变独立成行 | 正确：事件窗口计数变化、空窗不变；错误：不变或空窗增长 | M-DIAG-PERF-DELTA | active |
| S-DIAG-ERROR | FC-DIAG / CK-DIAG | 构造错误事件（合法注入路径未确认） | OP-1 地址/身份缺失且错误源不可从顶层注入 | 正确/错误：差异在 error 触发与地址；当前无依据 | M-DIAG-ERROR | deferred |
| S-DIAG-MAP | FC-DIAG / CK-DIAG | latency 口径、perf 事件编号、6 位溢出与 perf_2 缺失 | OP-5/OP-1 `open` | 正确/错误：差异在延迟/计数语义；当前无合同 | M-DIAG-MAP | deferred |
| S-RESET-IDLE | FC-RESET / CK-RESET | 空闲时异步拉高 reset 并释放，随后发首个合法请求 | reset 期间可确认输出与释放后首事务可独立出错，分两行 | 正确：输出回复位常量、无虚假 valid、首事务完成；错误：残留 valid 或错误复位值 | M-RESET-TERMINATE, M-RESET-POST-FIRST | active |
| S-RESET-INFLIGHT | FC-RESET / CK-RESET | 在途事务期间拉高并释放 reset | 在途取消/清理义务 `open`（CC-RESET/OP-7） | 正确/错误：差异在残留完成与清理终态；当前无合同 | M-RESET-INFLIGHT | deferred |
| S-RESET-NORST | FC-RESET / CK-RESET | 复位期间/释放后检查无复位分支的寄存输出 | OP-7 逐寄存器行为未确认 | 正确/错误：差异在初始/终止值；当前无合同 | M-RESET-NORST | deferred |
| S-DFT-IDLE | FC-DFT / CK-DFT | 功能流量期间将 mbist/bore 控制输入保持空闲（0） | 空闲控制不干扰功能与 ack 不发可独立出错，分两行 | 正确：ack 无效且功能数据正确；错误：误 ack 或数据被破坏 | M-DFT-IDLE-ACK, M-DFT-IDLE-DATA | active |
| S-DFT-MBIST | FC-DFT / CK-DFT | 经 boreChildrenBd_bore_* 发起 MBIST 读写序列 | MBIST 协议/阵列映射 `open`（FC-DFT） | 正确/错误：差异在 ack/outdata 与读回；当前无合同 | M-DFT-MBIST | deferred |
| S-DFT-SAFE | FC-DFT / CK-DFT | 变化 18 组 sigFromSrams_bore_* 时钟门控控制 | 安全值定义 `open`（FC-DFT） | 正确/错误：差异在保持/旁路边界；当前无合同 | M-DFT-SAFE | deferred |

## 结构化验证规格

```yaml
kind: verification
dut: slice1
behavior_matrix:
- id: M-A-SINGLE-ONCE
  scenario: S-A-ACCEPT
  checkpoint: CK-A-ADMIT
  outcome: 单个合法 A 请求在 valid&&ready 上升沿恰好被接受一次，并在有限窗口内得到唯一后续 D/B/TX 响应
  status: planned
- id: M-A-MULTI-IDENTITY
  scenario: S-A-ACCEPT
  checkpoint: CK-A-ADMIT
  outcome: 不同 source/address 的连续 A 请求逐笔保留身份并各得到唯一响应，无丢失无重复
  status: planned
- id: M-A-BP-STABLE
  scenario: S-A-BACKPRESSURE
  checkpoint: CK-A-ADMIT
  outcome: io_in_a_valid=1 且 ready=0 的多拍期间载荷保持稳定，ready 恢复后仅接受一次
  status: planned
- id: M-PF-ACCEPT-ONCE
  scenario: S-PF-ACCEPT
  checkpoint: CK-A-ADMIT
  outcome: 预取请求仅在 io_prefetch_req_valid&&ready 上升沿接受一次，并在有限窗口内得到唯一 train/resp 完成
  status: planned
- id: M-A-PF-SAMECYCLE
  scenario: S-A-PF-SAMECYCLE
  checkpoint: CK-A-ADMIT
  outcome: 同拍 A 与预取同时有效时的受理归属与优先级
  status: gap
  reason: RTL 中 io_prefetchReq_ready = io_task_ready & ~io_a_valid 显示 A 优先，但同拍仲裁与合法前提缺少独立合同（OP-2、FC-A-ADMIT）；取得 L1-L2 接口规则后补同拍与仅预取有效的成对比较
- id: M-A-ADDR-ALIAS
  scenario: S-A-ADDR-ALIAS
  checkpoint: CK-A-ADMIT
  outcome: 仅 address[7:6] 或 set[9] 不同的地址是否别名到同一目录行
  status: gap
  reason: SinkA 丢弃 address[7:6]、Directory_1 将 10 位 set 接到 9 位 setIdx，但行内偏移与 set[9] 语义缺少地址映射合同（OP-2）；确认后补地址位成对比较
- id: M-HIT-READ-DATA
  scenario: S-HIT-READ
  checkpoint: CK-HIT-D
  outcome: 读命中在 D 握手沿返回与建立行时填入的已知数据，source 与请求身份一致且恰好一次
  status: planned
- id: M-HIT-READ-NOTX
  scenario: S-HIT-READ
  checkpoint: CK-HIT-D
  outcome: 纯读命中在有限窗口内不发起对应 TXREQ
  status: planned
- id: M-HIT-WRITE-ONCE
  scenario: S-HIT-WRITE-READBACK
  checkpoint: CK-HIT-D
  outcome: 写命中在 D 握手沿完成恰好一次，无重复或缺失完成
  status: planned
- id: M-HIT-WRITE-READBACK
  scenario: S-HIT-WRITE-READBACK
  checkpoint: CK-HIT-D
  outcome: 写命中后回读得到写入的新数据，且窗口内不发起对应 TXREQ
  status: planned
- id: M-HIT-FIELD-MAP
  scenario: S-HIT-FIELD-MAP
  checkpoint: CK-HIT-D
  outcome: D 通道 opcode/param/sink/denied/echo_isKeyword/corrupt 精确编码与目录 meta 状态转换
  status: gap
  reason: 无独立 L1-L2 D 通道/目录一致性合同，FC-HIT-D basis inferred 且 next_action 要求取得字段映射；meta/way 不可直接观测（OP-4）；取得合同后补字段级比较
- id: M-HIT-WAY-REPLACE
  scenario: S-HIT-EVICT-WAY
  checkpoint: CK-HIT-D
  outcome: 同一 set 8 路填满时替换路选择与被替换/保留行后续访问效应
  status: gap
  reason: 替换策略未由独立合同确认且 repl/way 内部状态不可直接观测（OP-4）；确认替换策略并建立外部可观测判据后补 8 路填充序列
- id: M-MISS-TXREQ-EMIT
  scenario: S-MISS-FILL
  checkpoint: CK-MISS-LIFE
  outcome: 未缓存行合法缺失请求产生一次对应 TXREQ 握手（valid&&ready）且 txnID 可被后续回填匹配
  status: planned
- id: M-MISS-REFILL-DATA
  scenario: S-MISS-FILL
  checkpoint: CK-MISS-LIFE
  outcome: 环境回填数据经 D 通道按请求身份完整返回，且该请求恰好完成一次
  status: planned
- id: M-MISS-INSTALL-HIT
  scenario: S-MISS-FILL
  checkpoint: CK-MISS-LIFE
  outcome: 回填安装后对同一行再次访问命中（返回相同数据且不再发起该行 TXREQ），MSHR 已释放
  status: planned
- id: M-MISS-MERGE-ONCE
  scenario: S-MISS-MERGE
  checkpoint: CK-MISS-LIFE
  outcome: 同线在途期间追加的多个请求各得到恰好一次匹配身份的完成，无丢失/重复
  status: planned
- id: M-MISS-MERGE-TX
  scenario: S-MISS-MERGE
  checkpoint: CK-MISS-LIFE
  outcome: 同线合并请求共享/重发 TXREQ 的次数与合并时机
  status: gap
  reason: FC-MISS-LIFE basis open，合并/共享/重试精确条件缺少独立合同；当前只核对完成守恒，取得 MSHR 与 CHI 顺序合同后补 TX 次数比较
- id: M-MISS-CONC-DRAIN
  scenario: S-MISS-CONCURRENT
  checkpoint: CK-MISS-LIFE
  outcome: 多个不同缺失行并发未决时全部各完成一次并在有限窗口内清空，无串扰或悬挂
  status: planned
- id: M-MISS-ERR-PROP
  scenario: S-MISS-RETRY
  checkpoint: CK-MISS-LIFE
  outcome: RX 错误/重试响应下的传播、重试与 MSHR 终态
  status: gap
  reason: 错误/重试响应传播规则未确认（FC-MISS-LIFE/FC-TX-PROTO open）；取得 CHI 响应与重试合同后补错误结果域
- id: M-MISS-CAPACITY
  scenario: S-MISS-CAPACITY
  checkpoint: CK-MISS-LIFE
  outcome: 16 MSHR 容量耗尽时额外请求的背压/拒绝与恢复行为
  status: gap
  reason: MSHR 数量 16 为 RTL 推断，耗尽/背压/合并上限策略缺少独立合同（OP-4）；确认后补填满 16 路与第 17 笔
- id: M-TX-STABLE
  scenario: S-TX-STABLE
  checkpoint: CK-TX
  outcome: io_out_tx_req/rsp/dat 在 valid&&!ready 多拍期间 valid 保持且全部载荷位稳定，直到握手一次
  status: planned
- id: M-TX-ID-LINK
  scenario: S-TX-STABLE
  checkpoint: CK-TX
  outcome: 同一事务的 TXREQ 与后续 TXDAT/TXRSP 使用一致 txnID/dbID 关联，回填响应按该身份匹配
  status: planned
- id: M-TX-RESP-MATCH
  scenario: S-TX-RESP-MATCH
  checkpoint: CK-TX
  outcome: 多个未决 TX 事务乱序返回 RX 响应时，各响应按 txnID 匹配到正确事务且各完成一次
  status: planned
- id: M-TX-RETRY-ERR
  scenario: S-TX-RETRY
  checkpoint: CK-TX
  outcome: respErr/resp 错误与重试响应的传播与最终完成
  status: gap
  reason: CHI resp 编码、错误优先级与重试时序缺少独立协议合同（FC-TX-PROTO open）；取得 CHI 合同后补错误结果域
- id: M-TX-RXSNP-45
  scenario: S-TX-RXSNP-ADDR
  checkpoint: CK-TX
  outcome: 45 位 io_out_rx_snp_bits_addr 到内部 48 位地址的扩展与匹配
  status: gap
  reason: RXSNP 地址仅 45 位且高位扩展约定未确认（OP-6）；取得 CHI snoop 地址约定后补高位边界比较
- id: M-PROBE-B-C-TX
  scenario: S-PROBE-HIT
  checkpoint: CK-PROBE
  outcome: 对已缓存行的 RXSNP 依次完成 B 探测、匹配 C 响应接收与 TX 响应回送，各握手恰好一次
  status: planned
- id: M-PROBE-DATA
  scenario: S-PROBE-HIT
  checkpoint: CK-PROBE
  outcome: TX 回送数据与 L1 在 C 响应中提供的已知数据一致、txnID 匹配监听身份
  status: planned
- id: M-PROBE-ISOLATION
  scenario: S-PROBE-HIT
  checkpoint: CK-PROBE
  outcome: 监听处理不改变无关缓存行的可读数据、命中行为与一致性结果
  status: planned
- id: M-PROBE-MISS
  scenario: S-PROBE-MISS
  checkpoint: CK-PROBE
  outcome: 未缓存行监听不向 L1 发起 B 探测、不破坏无关行，并在有限窗口内得到 TX 响应完成
  status: planned
- id: M-PROBE-STATE-TRANS
  scenario: S-PROBE-STATE
  checkpoint: CK-PROBE
  outcome: C 响应不同 dirty/state 变体后的目录状态与数据转换及 TX 响应编码
  status: gap
  reason: 监听状态机与 B/C/TX 字段映射缺少独立状态转换表（FC-PROBE open）；取得监听合同后补各状态变体
- id: M-PROBE-ADDR-45
  scenario: S-PROBE-STATE
  checkpoint: CK-PROBE
  outcome: RXSNP 45 位地址高位扩展与内部 48 位地址查找匹配
  status: gap
  reason: RXSNP 地址高位扩展规则未确认（OP-6）；取得 CHI snoop 地址约定后补高位边界比较
- id: M-C-RELEASE-ONCE
  scenario: S-C-RELEASE
  checkpoint: CK-RELEASE
  outcome: 合法 C release/writeback 在握手沿被接受一次，并在有限窗口内触发恰好一次匹配完成/TX 响应
  status: planned
- id: M-C-RELEASE-DATA
  scenario: S-C-RELEASE
  checkpoint: CK-RELEASE
  outcome: C 携带的写回数据更新后，经后续访问回读为同一数据
  status: planned
- id: M-C-BP-STABLE
  scenario: S-C-BP
  checkpoint: CK-RELEASE
  outcome: io_in_c_valid=1 且 ready=0 期间载荷稳定，ready 恢复后仅接受一次且多笔 C 顺序不丢失不重复
  status: planned
- id: M-C-CONTRACT-ERR
  scenario: S-C-CONTRACT
  checkpoint: CK-RELEASE
  outcome: C 通道 release/releaseData/probeAck 精确定义与 corrupt/denied 传播及完成响应
  status: gap
  reason: C opcode 语义、corrupt/denied 传播与期望完成响应缺少独立合同（FC-RELEASE open）；取得后补各 opcode 与错误标志结果域
- id: M-PCRD-QUERY-BITS
  scenario: S-PCRD-QUERY-GRANT
  checkpoint: CK-PCRD
  outcome: io_pCrd_i_query_valid 为高时 query_bits_pCrdType/srcID 稳定并对应实际所需信用类型，授权后 TX 发射携带一致 pCrdType
  status: planned
- id: M-PCRD-NOGRANT-NOTX
  scenario: S-PCRD-NOGRANT
  checkpoint: CK-PCRD
  outcome: 未收到 grant 期间对应信用类型的 TX 不得发射（无越权消耗），查询字段保持稳定
  status: planned
- id: M-PCRD-GRANT-RELEASE
  scenario: S-PCRD-NOGRANT
  checkpoint: CK-PCRD
  outcome: grant 到达后对应 TX 在有限窗口内发射且仅发射一次
  status: planned
- id: M-PCRD-PORT-SWEEP
  scenario: S-PCRD-PORT-SWEEP
  checkpoint: CK-PCRD
  outcome: 多个信用端口各自查询/授权/发射不串扰，srcID/pCrdType 与端口一一对应
  status: planned
- id: M-PCRD-TIMING
  scenario: S-PCRD-TIMING
  checkpoint: CK-PCRD
  outcome: 信用查询/授权/回收的精确时序与每类型额度
  status: gap
  reason: pCrd 查询/授权/回收协议与额度未在独立合同中定义（FC-PCRD open）；取得信用协议后补时序与额度边界
- id: M-PF-MISS-RESP
  scenario: S-PF-MISS
  checkpoint: CK-PFT
  outcome: 未缓存行合法预取请求接受一次并在有限窗口内得到恰好一次 io_prefetch_resp 完成（或对应训练）
  status: planned
- id: M-PF-MISS-REFILL
  scenario: S-PF-MISS
  checkpoint: CK-PFT
  outcome: 未缓存行预取回填安装后再次读返回预期数据，不破坏一致性
  status: planned
- id: M-PF-HIT-RESP
  scenario: S-PF-HIT
  checkpoint: CK-PFT
  outcome: 已缓存行预取请求接受一次、得到响应/训练输出且不破坏原行数据与状态
  status: planned
- id: M-PF-TRAIN-FIELDS
  scenario: S-PF-HIT
  checkpoint: CK-PFT
  outcome: 真实命中/预取事件触发 io_prefetch_train_valid 时 tag/set/vaddr/source 与触发请求一致且单拍有效，无无关流量误触发
  status: planned
- id: M-PF-CDP-MAP
  scenario: S-PF-CD-CONTRACT
  checkpoint: CK-PFT
  outcome: CDP 触发条件与 io_cdp_triggers data/pfDepth/pfSource/isHit 语义
  status: gap
  reason: CDP 触发条件与字段语义缺少独立预取/CDP 合同（FC-PFT open）；取得后补各触发源
- id: M-PF-EVICT
  scenario: S-PF-CD-CONTRACT
  checkpoint: CK-PFT
  outcome: 训练 pfsource/reqsource/evict_tag/evict_set 与替换训练语义
  status: gap
  reason: 替换训练字段与 evict 语义缺少独立合同（FC-PFT open）；取得后补替换事件
- id: M-HINT-EVENT
  scenario: S-HINT-EVENT
  checkpoint: CK-HINT
  outcome: 符合条件的事件在有限窗口内产生 io_l1Hint_valid，sourceId 与触发请求身份一致且握手恰好一次
  status: planned
- id: M-HINT-BP
  scenario: S-HINT-BP
  checkpoint: CK-HINT
  outcome: io_l1Hint_ready=0 时 valid 与字段保持稳定，恢复后 hint 不丢失且仅握手一次
  status: planned
- id: M-HINT-QUIET
  scenario: S-HINT-QUIET
  checkpoint: CK-HINT
  outcome: 无关流量观察窗口内不出现误导性 io_l1Hint_valid
  status: planned
- id: M-HINT-FIELD-MAP
  scenario: S-HINT-MAP
  checkpoint: CK-HINT
  outcome: hint 触发条件及 isKeyword/hasData/isDcache 精确映射
  status: gap
  reason: L1 hint 触发条件与字段语义缺少独立合同（FC-HINT open）；取得后补字段级比较
- id: M-DIAG-REFILL-ONCE
  scenario: S-DIAG-REFILL
  checkpoint: CK-DIAG
  outcome: 每次真实回填在有限窗口内产生恰好一次 io_dataRefill_valid，无回填窗口内不产生
  status: planned
- id: M-DIAG-L2MISS
  scenario: S-DIAG-REFILL
  checkpoint: CK-DIAG
  outcome: 真实 L2 缺失在有限窗口内驱动 io_l2Miss 指示，命中不产生虚假缺失指示
  status: planned
- id: M-DIAG-IDLE
  scenario: S-DIAG-IDLE
  checkpoint: CK-DIAG
  outcome: 空闲/无事件窗口内无 io_dataRefill_valid、io_error_valid、io_l2Miss，且 perf 计数不变
  status: planned
- id: M-DIAG-PERF-DELTA
  scenario: S-DIAG-PERF
  checkpoint: CK-DIAG
  outcome: 真实事件窗口内相关 perf 计数发生变化，无事件窗口不变化
  status: planned
- id: M-DIAG-ERROR
  scenario: S-DIAG-ERROR
  checkpoint: CK-DIAG
  outcome: io_error valid/bits_valid/address[45:0] 的触发条件、地址格式与身份缺失影响
  status: gap
  reason: 错误/回填诊断缺少完整地址与身份字段（OP-1），错误源不可从顶层合法注入（OP-4）；取得诊断合同后补错误注入与地址位比较
- id: M-DIAG-MAP
  scenario: S-DIAG-MAP
  checkpoint: CK-DIAG
  outcome: dataRefill latency 口径、perf 计数事件定义、6 位回绕/饱和与 perf_2 缺失是否预期
  status: gap
  reason: perf 事件编号定义与 6 位计数窗口（OP-5）、dataRefill 延迟口径缺少独立合同（FC-DIAG open）；取得后补长窗口计数对账
- id: M-RESET-TERMINATE
  scenario: S-RESET-IDLE
  checkpoint: CK-RESET
  outcome: 异步 reset 有效期间带复位分支的寄存输出回到复位常量，各 valid 不出现虚假有效
  status: planned
- id: M-RESET-POST-FIRST
  scenario: S-RESET-IDLE
  checkpoint: CK-RESET
  outcome: reset 释放后首个合法请求正常完成且无复位前残留完成
  status: planned
- id: M-RESET-INFLIGHT
  scenario: S-RESET-INFLIGHT
  checkpoint: CK-RESET
  outcome: 在途事务期间施加 reset 的取消/清理义务与复位后残留完成
  status: gap
  reason: 在途请求/响应（B/C/D/E/TX/RX）取消与完成义务缺少独立合同（FC-RESET/OP-7 open）；取得复位取消合同后补在途激励
- id: M-RESET-NORST
  scenario: S-RESET-NORST
  checkpoint: CK-RESET
  outcome: 无 reset 分支寄存输出（如 io_error_bits/perf 寄存器）在复位期间与释放后的确定值
  status: gap
  reason: Slice_1.sv:2153+ 等寄存器仅 always @(posedge clock) 无复位分支（OP-7）；需逐寄存器确认初始值/终止条件，不能假设 reset 异步清零
- id: M-DFT-IDLE-ACK
  scenario: S-DFT-IDLE
  checkpoint: CK-DFT
  outcome: mbist/bore 输入保持空闲 0 时 boreChildrenBd_bore_ack 保持无效，不干扰功能事务
  status: planned
- id: M-DFT-IDLE-DATA
  scenario: S-DFT-IDLE
  checkpoint: CK-DFT
  outcome: 空闲 DFT 输入下功能读写返回与独立写入一致的数据，不破坏阵列内容
  status: planned
- id: M-DFT-MBIST
  scenario: S-DFT-MBIST
  checkpoint: CK-DFT
  outcome: 经 boreChildrenBd_bore_* 发起的 MBIST 读/写、ack/outdata 与阵列选择行为
  status: gap
  reason: MBIST 序列、阵列编号映射（L2Slice_1.sv:84-110）与 ack/outdata 时序缺少独立合同（FC-DFT open）；取得后补读写回环
- id: M-DFT-SAFE
  scenario: S-DFT-SAFE
  checkpoint: CK-DFT
  outcome: 18 组 sigFromSrams_bore_* 时钟门控控制的功能模式安全值与破坏边界
  status: gap
  reason: 18 组 bore 门控安全值定义未确认（FC-DFT open）；取得 DFT/时钟门控合同后补保持/旁路边界
scenarios:
- id: S-A-ACCEPT
  requirement: FC-A-ADMIT
  precondition: reset 释放；L1 提供合法 A 请求（opcode/param/size/address 合法对齐，具体合法集合待合同确认）；下游可最终推进
  stimulus: L1 在 io_in_a_valid=1 时向 io_in_a_bits_opcode/param/size/source/address 提供不同 source 与可区分地址的合法 A 请求，等待 io_in_a_ready=1
    的时钟上升沿接受；随后再送第二笔不同 source/address 请求
  expected: 每笔请求仅在 valid&&ready 上升沿被接受一次；每笔已接受请求在有限观察窗口内得到唯一且 source/address 匹配的 D/B/TX 响应，窗口内无额外或重复响应
  oracle: 输入握手历史与 valid&&ready 上升沿规则（接口/RTL 推断，inferred）；不读取 DUT 内部状态，不证明仲裁优先级
  timing_type: handshake（valid&&ready 上升沿）
  side_effects: 不得丢失、重复或错误归属已接受请求的响应；无请求时不得产生响应
  completion: 每个已接受 A 请求恰好一次匹配完成；有限窗口结束仍有未响应请求、重复完成或身份错配判失败
  sampling: 定向：单笔首拍与连续多笔不同身份；大地址空间不在本场景穷举
  status: active
- id: S-A-BACKPRESSURE
  requirement: FC-A-ADMIT
  precondition: reset 释放；L1 保持合法 A 请求，io_in_a_ready 可被 DUT 拉低
  stimulus: L1 在 io_in_a_valid=1 时保持同一 opcode/param/size/source/address 载荷，经历 io_in_a_ready=0 的多拍背压，随后 ready 恢复为 1 的上升沿接受
  expected: io_in_a_valid 持续有效且所有 A 载荷位在背压期间保持稳定；仅在 ready=1 的上升沿接受一次，无提前消费、丢请求或重复接受
  oracle: valid&&!ready 期间载荷稳定不变量 + 输入握手历史（inferred）
  timing_type: handshake 背压保持
  side_effects: 背压期间不得推进/消费事务，不得产生对应响应；恢复后不得重复响应
  completion: 观察到一次且仅一次接受，并在有限窗口内得到唯一后续响应
  sampling: 定向：1 拍、多拍长时间背压与背压恢复首拍
  status: active
- id: S-PF-ACCEPT
  requirement: FC-A-ADMIT
  precondition: reset 释放；无同拍 A 请求竞争；合法预取 tag/set/vaddr/source 输入，地址映射按 RTL 推断
  stimulus: L1 在 io_prefetch_req_valid=1 时提供合法 io_prefetch_req_bits_tag/set/vaddr/source/pfSource/cdpPfDepth，等待 io_prefetch_req_ready=1
    的上升沿接受
  expected: 预取请求仅在 io_prefetch_req_valid&&ready 上升沿被接受一次，并在有限观察窗口内得到唯一 io_prefetch_train_valid 或 io_prefetch_resp 完成（至少一种与真实事件匹配），无丢失/重复
  oracle: 预取入口握手规则（inferred）；prefetch_resp 无负载仅能核对完成计数与顺序（OP-3）
  timing_type: handshake（valid&&ready 上升沿）
  side_effects: 接受后不得损坏已有缓存行；不得对无关流量产生训练/响应
  completion: 每笔已接受预取请求在有限窗口内出现一次匹配的 train 或 resp；超窗未出现判失败
  sampling: 定向：单笔预取（命中与缺失各一）；策略/深度组合留待合同确认
  status: active
- id: S-A-PF-SAMECYCLE
  requirement: FC-A-ADMIT
  precondition: reset 释放；同一时钟上升沿 io_in_a_valid=1 且 io_prefetch_req_valid=1
  stimulus: L1 同拍同时提交合法 A 请求与合法预取请求，观察两个 ready/valid 握手与后续归属
  expected: 等待独立合同确认同拍仲裁优先级与受理归属；当前只知 RTL 推断 io_prefetchReq_ready = io_task_ready & ~io_a_valid（A 优先）
  oracle: 无独立依据；RTL 仅能给出推测行为（inferred），不能作为独立 oracle（OP-2）
  timing_type: handshake 同拍竞争（待确认）
  side_effects: 待确认：不应同时接受两笔共享同一 task 的请求，且未接受者不得丢失
  completion: 取得 L1-L2 接口仲裁合同后，构造同拍与单预取控制对照并核对受理归属和未接受请求的后续完成
  sampling: 定向成对控制（同拍 vs 仅预取有效 vs 仅 A 有效）
  status: deferred
  reason: A 与预取同拍仲裁优先级缺少独立合同（FC-A-ADMIT/OP-2 标注 open）
  next_action: 取得 CoupledL2 L1-L2 接口规格确认 A 与预取同拍优先级及合法前提，再补成对定向比较
- id: S-A-ADDR-ALIAS
  requirement: FC-A-ADMIT
  precondition: reset 释放；合法地址请求，构造仅 address[7:6] 不同或 set[9] 不同的成对地址
  stimulus: L1 先后提交两个只有 address[7:6] 不同（其余 tag/set/off 相同）及两个仅 set[9] 不同的合法 A 请求，观察命中/缺失与 D 响应
  expected: 等待地址映射合同确认 address[7:6] 是否属于行内扇区偏移、set[9] 用途以及是否存在预期别名/裁剪
  oracle: 无独立依据；SinkA.sv:44-51 与 Directory_1.sv:2039/2152 仅为 RTL 观察（inferred，OP-2）
  timing_type: handshake + 后续 D/TX 结果
  side_effects: 待确认：不得把不同行错误别名到同一 tag/set/off 或破坏相邻行数据
  completion: 取得地址映射合同后，比较成对地址的命中/缺失、数据与替换效应；确认前不得判通过
  sampling: 定向：address[7:6] 四个取值与 set[9] 两个取值的成对控制
  status: deferred
  reason: address[7:6] 裁剪与 set[9] 语义缺少地址映射合同（OP-2）
  next_action: 取得 L2 地址映射/行大小合同确认 [7:6] 与 set[9]，再补成对地址比较
- id: S-HIT-READ
  requirement: FC-HIT-D
  precondition: reset 释放；先经合法缺失→回填→安装建立含已知数据的缓存行，再发读命中请求（独立 source）
  stimulus: L1 先对未缓存地址发读请求并等待回填安装；随后以另一 source 对同一缓存行发读命中请求，观察 D 通道握手与是否出现对应 TXREQ
  expected: 读命中在 io_in_d_valid&&ready 上升沿恰好返回一次，source 与请求身份一致，data 等于回填时填入的已知数据；窗口内无该行 TXREQ
  oracle: 回填时环境提供的已知数据 + 请求 source 历史（inferred）；不读取 DUT 内部阵列（OP-4）
  timing_type: handshake（D 通道）
  side_effects: 纯命中不得发起对应 TXREQ；不得改变数据或其它行的响应状态
  completion: 观察到恰好一次匹配 D 响应且无多余 TXREQ/重复 D；有限窗口结束仍未响应判失败
  sampling: 定向：先建立命中行再读；多地址/多路留待替换场景
  status: active
- id: S-HIT-WRITE-READBACK
  requirement: FC-HIT-D
  precondition: 已建立缓存行；发送写命中请求写入新数据，随后读回
  stimulus: L1 对已缓存行发带新数据的写命中请求，等待 D 完成；再对同一行发读命中请求，观察 D 数据
  expected: 写命中在 D 握手沿恰好完成一次；写后回读 D 数据等于写入的新数据；窗口内无对应 TXREQ
  oracle: 写请求中提供的已知新数据 + 请求身份历史（inferred）
  timing_type: handshake（D 通道）
  side_effects: 写完成不得重复；不得丢失写入导致回读旧值；不得产生该行 TXREQ
  completion: 写完成一次且回读匹配新数据；有限窗口内未完成或回读不符判失败
  sampling: 定向：不同数据模式（全 0/全 1/交替）逐次回读
  status: active
- id: S-HIT-FIELD-MAP
  requirement: FC-HIT-D
  precondition: 命中请求存在；D 通道字段与目录 meta 映射待确认
  stimulus: 对命中读/写请求采样 D 通道 opcode/param/source/sink/denied/echo_isKeyword/data/corrupt 与后续行为
  expected: 等待独立 L1-L2 D 通道/目录一致性合同定义各字段编码与 meta（dirty/state/clients/alias/prefetch/tagErr/dataErr/cdpPfDepth）转换
  oracle: 无独立依据；FC-HIT-D basis inferred，next_action 要求取得 L1-L2 D 通道与目录一致性合同
  timing_type: handshake（D 通道字段映射待确认）
  side_effects: 待确认：错误字段映射或 meta 状态不得破坏后续一致性
  completion: 取得字段/状态合同后，逐字段与逐 meta 转换比较；合同前不得判通过
  sampling: 定向：命中读/写各字段逐项比较
  status: deferred
  reason: D 通道精确字段编码与目录 meta 状态转换缺少独立合同（FC-HIT-D）
  next_action: 取得 L1-L2 D 通道与目录一致性合同，补字段级与 meta 转换比较
- id: S-HIT-EVICT-WAY
  requirement: FC-HIT-D
  precondition: 以可区分数据填充同一 set 的 8 路，再访问第 9 个不同 tag
  stimulus: 对同一 set 的 8 个不同 tag 建立缓存行，随后访问新 tag 触发替换，再回读各行
  expected: 等待替换策略合同与外部可观测判据；当前内部 repl/way 状态不可直接观察（OP-4）
  oracle: 无独立替换策略依据；RTL 观察不足以作为 oracle（OP-4）
  timing_type: handshake + 后续回读结果（策略待确认）
  side_effects: 替换不得破坏未被替换行的数据；不得出现同 set 超过 8 路的不一致
  completion: 取得替换策略合同后，核对被替换路与保留行；合同前不得判通过
  sampling: 定向：8 路填充 + 第 9 tag 替换
  status: deferred
  reason: 替换策略未确认且 repl/way 内部状态不可直接观测（OP-4）
  next_action: 确认 8-way 替换策略并建立外部可观测判据（不依赖内部 way 探针），再补 8 路填满序列
- id: S-MISS-FILL
  requirement: FC-MISS-LIFE
  precondition: reset 释放；目标行未缓存；Home Node 在 TXREQ 握手后按匹配 txnID 回送数据
  stimulus: L1 对未缓存地址发读请求，接受后等待 io_out_tx_req 握手；环境按该事务 txnID 回送合法 RX 数据/响应；随后对同一地址再读一次
  expected: 该缺失产生一次对应 TXREQ 握手；回填的已知数据经 D 通道按请求身份完整返回且完成恰好一次；再次访问命中（返回相同数据且不再发起该行 TXREQ）
  oracle: 输入请求身份 + 环境在回填中提供的已知数据 + 完成计数/安装后行为不变量（inferred）
  timing_type: handshake（A/TX/D/RX），回填与释放时序待确认
  side_effects: 不得重复完成、丢失数据或安装错误数据；不得发起多余 TXREQ（除已确认的合并/重试规则）
  completion: TXREQ 一次、D 完成一次、后续访问命中且无新 TXREQ；有限窗口结束仍未完成或未安装判失败
  sampling: 定向：单缺失完整生命周期
  status: active
- id: S-MISS-MERGE
  requirement: FC-MISS-LIFE
  precondition: reset 释放；同一未缓存行首个缺失未决时，以不同 source 发同线请求，随后回填
  stimulus: L1 对未缓存行发第一笔读请求，在 TX 未决期间对同一行以不同 source 发第二笔请求；环境按 TX 身份回送数据，观察两笔完成与 TX 计数
  expected: 两个已接受请求各得到恰好一次匹配 source 的完成，无丢失/重复；TX 次数与合并时机记录供后续合同核对
  oracle: 两笔输入请求身份与完成计数守恒（inferred）；合并/共享策略 open（gap 行）
  timing_type: handshake + MSHR 未决期交叉
  side_effects: 不得丢第二笔、不得重复完成或把数据归属错 source
  completion: 两笔各恰好完成一次且 MSHR 外部效应清空；窗口结束仍有未偿还请求判失败
  sampling: 定向：同线两笔与先到/后到顺序
  status: active
- id: S-MISS-CONCURRENT
  requirement: FC-MISS-LIFE
  precondition: reset 释放；多个不同未缓存行（不超推断容量）；环境按各 TX txnID 回送数据
  stimulus: L1 连续发出多个不同未缓存行的读请求并接受；环境乱序按 txnID 回送数据；观察各 D 完成与后续再次访问
  expected: 每个已接受缺失请求各完成一次且返回对应地址的数据；所有未决在有限窗口内清空，无跨请求串扰或悬挂
  oracle: 多笔输入身份/地址历史 + 每地址回填数据（inferred）
  timing_type: handshake + 多事务交叉/乱序 RX
  side_effects: 不得跨地址串数据、重复完成、遗漏请求或保留悬挂事务
  completion: 所有并发请求各恰好完成一次，窗口结束无悬挂；任何串扰/丢失/重复判失败
  sampling: 定向：2–4 笔不同地址并发；16 路容量边界另列 gap
  status: active
- id: S-MISS-RETRY
  requirement: FC-MISS-LIFE
  precondition: 缺失 TX 已握手；Home Node 返回错误/重试类 RX 响应
  stimulus: 在未决缺失上回送错误或重试类 RX 响应，观察 TX 重试、D 完成/报错与 MSHR 终态
  expected: 等待独立 CHI 响应/重试合同定义错误传播、重试次数与最终完成/失败；当前无独立期望
  oracle: 无独立依据；FC-MISS-LIFE/FC-TX-PROTO 的 retry 与错误传播规则为 open
  timing_type: RX 采样 + TX 重试（待确认）
  side_effects: 待确认：错误不得被静默吞掉或造成 MSHR 泄漏
  completion: 取得 CHI 响应与重试合同后补错误/重试结果域比较；合同前不得判通过
  sampling: 定向：合法错误响应与重试序列（类型待合同）
  status: deferred
  reason: RX 错误/重试响应传播与 MSHR 终态缺少独立 CHI/MSHR 合同（FC-MISS-LIFE open）
  next_action: 取得 CoupledL2 MSHR 与 CHI 响应/重试合同，定义错误结果域并补定向比较
- id: S-MISS-CAPACITY
  requirement: FC-MISS-LIFE
  precondition: reset 释放；16 个 MSHR 容量（RTL 推断，OP-4）
  stimulus: 连续提交 16 个以上不同未缓存行请求使 MSHR 填充至容量上限，观察额外请求的背压/拒绝与恢复
  expected: 等待独立合同确认容量、耗尽背压/拒绝行为及恢复条件
  oracle: 无独立依据；MSHR 数量 16 为 RTL 推断，耗尽策略 open（OP-4）
  timing_type: handshake 背压（容量边界待确认）
  side_effects: 待确认：超容量不得丢请求、死锁或破坏已有未决事务
  completion: 确认容量/背压合同后，填满容量并核对第 17 笔行为与恢复；确认前不得判通过
  sampling: 定向：容量上限与超出一笔的边界
  status: deferred
  reason: MSHR 容量/耗尽/合并上限策略缺少独立合同（OP-4）
  next_action: 确认 MSHR 容量与耗尽背压合同，再补填满 16 路及第 17 笔的定向比较
- id: S-TX-STABLE
  requirement: FC-TX-PROTO
  precondition: 存在缺失/探测活跃事务使 TX valid；TX 侧 ready 可控
  stimulus: 在 io_out_tx_req/rsp/dat valid=1 时拉低对应 ready 多拍再释放；记录背压期间所有载荷位与跨通道 txnID/dbID
  expected: valid&&!ready 期间 valid 保持且全部载荷位稳定；释放后在上升沿握手一次；同一事务 TXREQ 与后续 TXDAT/TXRSP 的 txnID/dbID 关联一致
  oracle: 握手稳定性不变量 + 发出的身份历史（inferred）；CHI phase/retry 精确规则 open
  timing_type: handshake 背压保持
  side_effects: 不得在背压期间改载荷、撤销 valid 或重复握手；不得混用不同事务身份
  completion: 每个 TX 握手恰好一次且背压期稳定；有限窗口内身份关联错误或重复握手判失败
  sampling: 定向：0/1/长背压与多通道稳定；长随机留待实现阶段
  status: active
- id: S-TX-RESP-MATCH
  requirement: FC-TX-PROTO
  precondition: 多个未决 TX 事务使用不同 txnID；RX 无 ready，按 valid 采样
  stimulus: 并发发起多个缺失事务产生不同 txnID 的 TXREQ；环境乱序回送匹配各 txnID 的 RX 响应
  expected: 每个 RX 响应按 txnID 匹配到正确事务，各事务完成一次；无跨事务串扰、错配或丢失完成
  oracle: TX 发出的 txnID/dbID 历史与每事务未偿还计数（inferred）
  timing_type: valid 采样（RX）+ handshake（TX）
  side_effects: 不得把响应归属到错误事务、重复完成或漏掉某个未决事务
  completion: 所有未决 TX 各得到匹配 RX 并完成一次；窗口结束仍有未偿还或错配判失败
  sampling: 定向：2–4 笔不同 txnID 乱序响应
  status: active
- id: S-TX-RETRY
  requirement: FC-TX-PROTO
  precondition: TX 事务等待 RX；收到错误/重试类 RX 响应
  stimulus: 对未决 TX 回送错误/重试响应，观察 respErr/resp 传播、重试与最终完成
  expected: 等待独立 CHI 协议定义 resp 编码、错误优先级与重试时序
  oracle: 无独立 CHI 协议合同（FC-TX-PROTO open）
  timing_type: RX 采样 + TX 重试（待确认）
  side_effects: 待确认：错误不得静默丢失或造成事务永久悬挂
  completion: 取得 CHI 合同后补错误传播与重试比较；合同前不得判通过
  sampling: 定向：合法错误响应与重试序列
  status: deferred
  reason: CHI resp 编码、错误优先级与重试时序缺少独立协议合同（FC-TX-PROTO open）
  next_action: 取得所用 CHI 通道协议与 pCrd 合同，补错误/重试结果域比较
- id: S-TX-RXSNP-ADDR
  requirement: FC-TX-PROTO
  precondition: 注入 RXSNP，io_out_rx_snp_bits_addr 仅 45 位；内部地址 48 位
  stimulus: 构造高位不同的 RXSNP 地址并观察其匹配的缓存行/后续 TX 行为
  expected: 等待 CHI snoop 45 位地址扩展/高位约定确认内部 48 位地址映射
  oracle: 无独立依据（OP-6）；45 位端口不足以直接证明 48 位匹配
  timing_type: handshake（RXSNP）
  side_effects: 待确认：高位不同不得错误匹配到无关 48 位行
  completion: 取得 CHI snoop 地址约定后补高位边界比较；合同前不得判通过
  sampling: 定向：45 位地址边界与高位变化
  status: deferred
  reason: RXSNP 仅 45 位地址，高位扩展与 48 位匹配规则未确认（OP-6）
  next_action: 取得 CHI snoop 45 位地址约定，补高位边界定向比较
- id: S-PROBE-HIT
  requirement: FC-PROBE
  precondition: 先建立含已知数据的缓存行与一个无关缓存行；RXSNP 合法且地址在该切片；L1 回送匹配 C 响应
  stimulus: 对已缓存行注入 RXSNP（io_out_rx_snp_valid&&ready）；观察到 io_in_b_valid 探测后，L1 回送匹配 C 响应（含已知数据）；观察 io_out_tx_rsp/dat 与无关行回读
  expected: 每次 RXSNP 在有限窗口内完成 B→C→TX 闭环，各握手恰好一次；TX 数据等于 C 响应提供的已知数据、txnID 匹配监听身份；无关缓存行回读数据与命中行为不变
  oracle: 输入 RXSNP 身份 + L1 C 响应提供的已知数据 + 无关行回读不变量（inferred）；监听状态转换表 open（gap 行）
  timing_type: handshake（RXSNP/B/C/TX），B→C→TX 时序待确认
  side_effects: 不得漏发/多发 B、重复 TX 或改变无关行状态；不得使用非匹配 C
  completion: 每次 RXSNP 的 B/C/TX 各恰好一次且数据/身份匹配；窗口结束无未偿还监听，无关行不变
  sampling: 定向：已缓存命中行 + 一个无关行
  status: active
- id: S-PROBE-MISS
  requirement: FC-PROBE
  precondition: 数据行未缓存；另保留一个无关缓存行
  stimulus: 对未缓存行注入合法 RXSNP，观察是否向 L1 发 B、无关行回读与 TX 响应
  expected: 不向 L1 发起 B 探测；不改变无关 cache 行数据/命中；在有限窗口内得到 TX 响应完成（精确响应编码待合同）
  oracle: RXSNP 接受握手 + 禁止副作用不变量（inferred）；未命中响应编码 open
  timing_type: handshake（RXSNP/TX）
  side_effects: 不得误发 B、不得改变无关行或产生多余响应
  completion: 观察到无 B、无关行不变且 RXSNP 在有限窗口内 TX 完成；窗口结束仍未完成判失败
  sampling: 定向：未缓存地址 + 无关行控制
  status: active
- id: S-PROBE-STATE
  requirement: FC-PROBE
  precondition: C 响应携带不同 dirty/state 变体；RXSNP 45 位地址高位变化
  stimulus: 对同一已缓存行分别回送不同 dirty/state 变体的 C 响应；并变化 RXSNP 地址高位观察匹配
  expected: 等待监听状态机、B/C/TX 字段映射与 45 到 48 位地址扩展规则的独立合同
  oracle: 无独立状态转换表与地址扩展规则（FC-PROBE open，OP-6）
  timing_type: handshake（B/C/TX）
  side_effects: 待确认：不同状态变体不得导致数据丢失或无关行破坏
  completion: 取得监听状态转换表与地址扩展规则后逐变体比较；合同前不得判通过
  sampling: 定向：dirty/state 各合法变体与地址高低位
  status: deferred
  reason: 监听状态转换表与 45→48 位地址扩展规则缺少独立合同（FC-PROBE/OP-6）
  next_action: 取得监听状态机与 CHI snoop 地址约定，补各状态变体与地址映射比较
- id: S-C-RELEASE
  requirement: FC-RELEASE
  precondition: 先建立与待接受 C release/writeback 对应的在途状态（B 探测或匹配事务，对应关系 RTL 推断）；C 携带已知数据
  stimulus: L1 在 io_in_c_valid=1 时向 io_in_c_bits_opcode/param/size/source/address/data 提供合法 release/writeback（含已知数据），等待 io_in_c_ready
    握手；随后访问相关行回读
  expected: C 在握手沿被接受一次，并在有限窗口内触发恰好一次匹配完成或 TX 响应；写回数据更新后后续访问读出同一数据
  oracle: C 输入数据与请求身份 + 完成计数守恒（inferred）；C opcode 语义 open（gap 行）
  timing_type: handshake（C）+ 后续完成/TX
  side_effects: 不得重复完成、丢失写回数据或产生额外响应
  completion: 每个被接受 C 恰好完成一次且写回数据可回读；窗口结束仍未完成或数据不符判失败
  sampling: 定向：单笔 release/writeback 带不同数据模式
  status: active
- id: S-C-BP
  requirement: FC-RELEASE
  precondition: DUT 可能拉低 io_in_c_ready；多笔合法 C 请求按序送入
  stimulus: L1 在 io_in_c_ready=0 时保持 C valid 与载荷多拍，随后送入多笔不同数据的 C 请求并随 ready 握手接受
  expected: 背压期间 valid 与全部 C 载荷保持稳定；每笔仅在 valid&&ready 上升沿接受一次；多笔接受顺序与实际完成/TX 顺序一致，不丢失不重复
  oracle: 背压稳定性不变量 + 输入 C 顺序历史（inferred）
  timing_type: handshake 背压保持
  side_effects: 背压期间不得消费或产生完成；多笔不得乱序、丢失或重复
  completion: 每笔 C 各接受并完成一次；载荷漂移、乱序或重复判失败
  sampling: 定向：0/1/长背压 + 多笔顺序
  status: active
- id: S-C-CONTRACT
  requirement: FC-RELEASE
  precondition: C 通道存在不同 opcode 与 corrupt/denied 标志变体
  stimulus: 分别以合法 release/releaseData/probeAck 类 opcode 与 corrupt/denied 变体送入 C，观察后续完成与 TX 响应
  expected: 等待独立 C 通道合同定义 opcode 语义、corrupt/denied 传播与期望完成响应
  oracle: 无独立 C opcode 与错误传播合同（FC-RELEASE open）
  timing_type: handshake（C）+ 后续完成/TX（待确认）
  side_effects: 待确认：corrupt/denied 不得被静默忽略或造成数据破坏扩散
  completion: 取得 C 通道合同后逐 opcode/标志比较；合同前不得判通过
  sampling: 定向：opcode 与 corrupt/denied 组合
  status: deferred
  reason: C opcode 语义、corrupt/denied 传播与期望完成响应缺少独立合同（FC-RELEASE open）
  next_action: 取得 C 通道 opcode 定义（release/releaseData/probeAck）与错误传播合同，补定向比较
- id: S-PCRD-QUERY-GRANT
  requirement: FC-PCRD
  precondition: reset 释放；信用授予方按查询返回 grant；存在需要信用的 TX 活动
  stimulus: 在 TX 发射需要信用时观察 io_pCrd_i_query_valid/query_bits_pCrdType/query_bits_srcID；按查询类型回送对应 io_pCrd_i_grant；随后观察 TX 发射
  expected: query_valid 时 query_bits_pCrdType/srcID 保持一致并对应实际所需信用类型；grant 到达后对应 TX 发射且携带一致 pCrdType，查询/授权/发射一一对应
  oracle: 查询输出与业务 TX 所需类型的关联 + 协议守恒（inferred）；精确额度/时序 open（gap 行）
  timing_type: query_valid/bits 采样 + grant 输入（无 ready）
  side_effects: 不得出现无查询的 grant 消耗或查询与发射类型不一致；不得产生多余查询
  completion: 每次查询得到对应 grant 后 TX 发射一次；窗口结束无悬挂查询
  sampling: 定向：不同 pCrdType 与 srcID 各一次
  status: active
- id: S-PCRD-NOGRANT
  requirement: FC-PCRD
  precondition: reset 释放；观察查询后延迟/暂不给出 grant，并施加 TX 背压
  stimulus: 检测到 io_pCrd_i_query_valid 后保持 grant=0 若干拍，观察 TX 通道；随后拉高对应 grant，继续观察
  expected: 未授权期间对应信用类型的 TX 不发射（无越权消耗）；query_bits 在等待期间保持稳定；grant 到达后对应 TX 在有限窗口内发射一次
  oracle: 查询-授权顺序与 pCrdType 对应关系（inferred）
  timing_type: query/grant 电平 + TX handshake
  side_effects: 未授权不得发射或消耗信用；授权后不得重复发射
  completion: 观察到未授权窗口无发射且授权后恰好一次发射；违规发射或授权后不发射判失败
  sampling: 定向：0/多拍无 grant 与释放后发射
  status: active
- id: S-PCRD-PORT-SWEEP
  requirement: FC-PCRD
  precondition: reset 释放；16 个信用端口可用；为不同端口设置不同 pCrdType/srcID 查询
  stimulus: 依次/并发触发 16 个 io_pCrd_0..15 端口的查询，按端口返回 grant，观察各端口 query_bits 与 TX 发射
  expected: 每个端口的查询/授权/发射一致且互不串扰，srcID/pCrdType 与发起端口对应
  oracle: 逐端口输入/输出对应历史（inferred）
  timing_type: query/bits 采样 + grant 输入
  side_effects: 不得跨端口混用 srcID/授权或漏发某端口查询
  completion: 所有被使用端口各完成一次查询/授权/发射对账；错配或漏端口判失败
  sampling: 定向：16 端口逐个覆盖（端口数由 RTL 推断）
  status: active
- id: S-PCRD-TIMING
  requirement: FC-PCRD
  precondition: 信用协议与每类型额度待确认
  stimulus: 在查询、授权、回收边界变化时序与并发信用类型，观察额度与重用
  expected: 等待 pCrd 信用协议文档定义查询/授权/回收的精确时序与每类型额度
  oracle: 无独立信用协议合同（FC-PCRD open）
  timing_type: query/grant/回收时序（待确认）
  side_effects: 待确认：不得超额度使用或回收丢失
  completion: 取得信用协议后补时序与额度边界比较；合同前不得判通过
  sampling: 定向：查询首拍、授权延迟边界与额度上限
  status: deferred
  reason: pCrd 查询/授权/回收协议与时序额度缺少独立合同（FC-PCRD open）
  next_action: 取得 pCrd 信用协议文档（查询、授权、回收与每类型额度），补时序与额度边界
- id: S-PF-MISS
  requirement: FC-PFT
  precondition: reset 释放；目标行未缓存；合法预取请求（tag/set 映射按 RTL 推断）
  stimulus: L1 对未缓存行在 io_prefetch_req_valid=1 时送合法预取请求并接受；允许回填数据，随后以正常读请求访问该行
  expected: 预取接受一次并在有限窗口内得到恰好一次 io_prefetch_resp 完成（或对应 train）；回填安装后正常读命中返回预期数据且不破坏一致性
  oracle: 预取输入身份/地址 + 环境回填数据 + 完成计数（inferred）；prefetch_resp 无负载仅核对完成（OP-3）
  timing_type: handshake（prefetch_req/resp）
  side_effects: 不得丢请求、重复响应或安装错误数据/破坏其它行
  completion: 预取响应一次、回填安装可读；窗口结束无响应或数据错判失败
  sampling: 定向：未缓存行单笔预取
  status: active
- id: S-PF-HIT
  requirement: FC-PFT
  precondition: 目标行已缓存且含已知数据；预取输出端可接收
  stimulus: L1 对已缓存行发合法预取请求；观察响应/训练输出与此行的后续回读
  expected: 预取请求接受一次，得到响应/训练输出且原行数据与一致性不受破坏；真实命中事件触发 io_prefetch_train_valid 时 tag/set/vaddr/source 与触发请求一致且单拍有效
  oracle: 已知缓存行数据 + 预取请求身份（inferred）；训练字段/策略精确语义 open（gap 行）
  timing_type: handshake + 单拍 valid（train）
  side_effects: 不得损坏已缓存行、不得对无关流量误发 train/resp
  completion: 观察到一次响应/训练且回读数据不变；漏响应、误触发或数据变化判失败
  sampling: 定向：已缓存行预取与无关流量对照
  status: active
- id: S-PF-CD-CONTRACT
  requirement: FC-PFT
  precondition: 触发 CDP/替换训练事件；CDP/eviction 配置与编码待确认
  stimulus: 在命中/缺失/替换变体下观察 io_cdp_triggers_valid/data/pfDepth/pfSource/isHit 与训练 pfsource/reqsource/evict_tag/evict_set/cdpPfDepth
  expected: 等待独立预取/CDP 合同定义触发条件、字段编码与 evict 训练语义
  oracle: 无独立预取/CDP/替换策略合同（FC-PFT open）
  timing_type: 单拍 valid（cdp_triggers/train）
  side_effects: 待确认：不得对不符条件事件误触发或破坏一致性
  completion: 取得合同后逐触发源与字段比较；合同前不得判通过
  sampling: 定向：各触发源/替换场景（合同确认后）
  status: deferred
  reason: CDP 触发条件、cdpPfDepth/pfSource 编码与 evict 训练语义缺少独立合同（FC-PFT open）
  next_action: 确认预取训练/响应事件定义、pfSource/cdpPfDepth 语义与替换训练合同
- id: S-HINT-EVENT
  requirement: FC-HINT
  precondition: reset 释放；发送带提示属性的合法请求（io_in_a_bits_user_needHint 等）；接收端允许 io_l1Hint_ready
  stimulus: L1 发送带提示/命中属性的合法 A 请求，等待其接受与处理；在 io_l1Hint_valid 有效时采样 sourceId/isKeyword/hasData/isDcache 并完成握手
  expected: 符合条件的事件在有限窗口内产生 io_l1Hint_valid，sourceId 与触发请求身份一致，握手恰好一次
  oracle: 触发请求身份历史 + 每事件一次不变量（inferred）；精确触发条件与字段映射 open（gap 行）
  timing_type: handshake（l1Hint valid/ready）
  side_effects: 不得重复 hint、丢失 hint 或把 hint 归属到无关 source
  completion: 每符合条件事件一次 hint 握手且身份匹配；窗口结束无 hint 或重复 hint 判失败
  sampling: 定向：带提示属性请求 vs 无关请求对照
  status: active
- id: S-HINT-BP
  requirement: FC-HINT
  precondition: io_l1Hint_valid 已有效；L1 将 io_l1Hint_ready 拉低多拍
  stimulus: 在 hint valid 期间保持 ready=0 多拍，然后拉高 ready 完成握手
  expected: 背压期间 valid 与 sourceId/isKeyword/hasData/isDcache 字段保持稳定；ready 恢复后恰好一次握手，不丢失 hint
  oracle: valid&&!ready 载荷稳定不变量 + 握手计数（inferred）
  timing_type: handshake 背压保持
  side_effects: 不得在背压期间改变字段、撤销 valid 或重复握手
  completion: 观察到字段稳定且释放后一次握手；字段漂移或丢 hint 判失败
  sampling: 定向：1 拍与多拍背压
  status: active
- id: S-HINT-QUIET
  requirement: FC-HINT
  precondition: reset 释放；只发送无提示属性的无关正常流量
  stimulus: L1 发送不含提示属性的合法请求并完成，观察窗口内 io_l1Hint_valid
  expected: 无关流量观察窗口内不出现 io_l1Hint_valid
  oracle: 禁止副作用不变量（inferred）
  timing_type: handshake/观察窗口
  side_effects: 不得产生误导性 hint
  completion: 窗口内无 hint；出现 hint 判失败
  sampling: 定向：无关流量空窗
  status: active
- id: S-HINT-MAP
  requirement: FC-HINT
  precondition: hint 触发条件与字段语义待确认
  stimulus: 变化请求属性（needHint、命中/缺失、关键词等）并采样 hint 与字段
  expected: 等待 L1 hint 接口合同定义触发条件与 isKeyword/hasData/isDcache 语义
  oracle: 无独立 L1 hint 接口合同（FC-HINT open）
  timing_type: handshake（l1Hint）
  side_effects: 待确认：无关或非提示请求不得触发误导 hint
  completion: 取得合同后逐条件/字段比较；合同前不得判通过
  sampling: 定向：各合法提示属性与字段组合
  status: deferred
  reason: L1 hint 触发条件与 isKeyword/hasData/isDcache 映射缺少独立合同（FC-HINT open）
  next_action: 取得 L1 hint 接口语义与触发条件合同，补字段级比较
- id: S-DIAG-REFILL
  requirement: FC-DIAG
  precondition: reset 释放；真实缺失→回填发生；同时保留无回填空窗
  stimulus: 执行一次合法缺失并等待回填完成，采样 io_dataRefill_valid/latency 与 io_l2Miss；随后在无回填的窗口采样对照
  expected: 真实回填在有限窗口内产生恰好一次 io_dataRefill_valid；真实缺失在有限窗口内驱动 io_l2Miss 指示；无回填/无缺失窗口不产生对应指示（精确延迟/持久形态待合同）
  oracle: 真实事件窗口计数守恒（inferred）；latency 口径与 l2Miss 形态 open（gap 行）
  timing_type: 事件/电平采样（无 ready）
  side_effects: 不得虚假上报 dataRefill 或 l2Miss
  completion: 每次真实回填一次 dataRefill、真实缺失有 l2Miss；漏报/多报判失败
  sampling: 定向：真实缺失回填 + 空窗对照
  status: active
- id: S-DIAG-IDLE
  requirement: FC-DIAG
  precondition: reset 释放后无事务、无事件
  stimulus: 在无输入事务的空闲窗口采样 io_dataRefill_valid、io_error_valid、io_l2Miss 与 io_perf_0..16_value
  expected: 空闲窗口内无 dataRefill_valid、无 error_valid、l2Miss 不虚假置位，perf 计数保持不变
  oracle: 空闲无事件禁止副作用不变量（inferred）
  timing_type: 事件/寄存采样（无 ready）
  side_effects: 不得产生虚假上报或计数漂移
  completion: 窗口内所有诊断输出静默且计数不变；任一虚假事件判失败
  sampling: 定向：复位后静态空窗
  status: active
- id: S-DIAG-PERF
  requirement: FC-DIAG
  precondition: 自然缺失/命中/回填事件可发生；perf 事件定义待确认
  stimulus: 在真实事件窗口与紧邻无事件窗口采集 io_perf_0..16_value 变化
  expected: 真实事件窗口内至少相关 perf 计数发生变化（按无事件窗口不变化对照），无事件窗口计数不变
  oracle: 事件窗口 vs 空窗对照的单调变化不变量（inferred）；事件编号/溢出 open（gap 行）
  timing_type: 寄存计数采样（无 ready）
  side_effects: 无事件不得增加计数；不得把计数器用于虚假事件
  completion: 观察到事件窗口计数变化且空窗不变；无变化或空窗增长判失败
  sampling: 定向：真实事件与空窗成对
  status: active
- id: S-DIAG-ERROR
  requirement: FC-DIAG
  precondition: 合法错误事件（如 ECC/错误响应）注入路径未确认；错误源不可从顶层直接观测（OP-4）
  stimulus: 尝试通过合法路径触发 io_error_valid/bits_valid/address[45:0]，并核对地址格式
  expected: 等待独立诊断合同定义 error 触发条件、bits_valid 含义与 46 位地址（{tag,set,off}）格式
  oracle: 无独立错误/回填报告合同；地址缺 [7:6] 且无身份字段（OP-1）
  timing_type: 事件采样（无 ready）
  side_effects: 待确认：错误不得被漏报或错误归属
  completion: 取得诊断合同并建立合法错误注入路径后补地址/触发比较；当前不得判通过
  sampling: 定向：合法错误注入序列（待合同）
  status: deferred
  reason: 错误源不可从顶层合法注入，且 error 地址缺 [7:6] 与请求身份（OP-1/OP-4）
  next_action: 取得错误/回填报告合同并确认合法错误注入路径，补 error 触发与 46 位地址比较
- id: S-DIAG-MAP
  requirement: FC-DIAG
  precondition: dataRefill latency 口径、perf 事件编号、6 位溢出与 perf_2 缺失待确认
  stimulus: 在长事件序列中采样 latency 与各 io_perf_*_value，并检查 6 位上溢/回绕与 perf_2 行为
  expected: 等待诊断/性能合同定义 latency 计数单位、各 perf 编号事件、饱和/回绕与 perf_2 缺失是否预期
  oracle: 无独立 perf/诊断合同（OP-5/FC-DIAG open）
  timing_type: 寄存/计数采样（长窗口）
  side_effects: 待确认：计数不得越界错误或静默丢失事件
  completion: 取得合同后做长窗口计数与 latency 对账；合同前不得判通过
  sampling: 定向：长窗口与 6 位计数边界（合同确认后）
  status: deferred
  reason: perf 事件编号/6 位溢出与 dataRefill latency 口径缺少独立合同（OP-5/FC-DIAG open）
  next_action: 取得 perf 事件定义、错误地址格式与 dataRefill 延迟口径，补长窗口对账
- id: S-RESET-IDLE
  requirement: FC-RESET
  precondition: reset 释放后空闲；reset 为异步高有效
  stimulus: 空闲时异步拉高 reset 并保持若干拍再释放；随后发一笔合法请求并观察其完成
  expected: reset 有效期间带复位分支的寄存输出回到复位常量、各 valid 不出现虚假有效；释放后首个合法请求正常完成且无复位前残留完成
  oracle: RTL 带复位分支寄存器常量（inferred，OP-7 逐寄存器限制）+ 复位后请求握手历史
  timing_type: 异步复位 + 后续 handshake
  side_effects: reset 期间不得出现虚假 valid/响应；释放后不得有复位前残留完成
  completion: 观察到可确认输出回复位值且首事务完成一次；虚假 valid 或残留完成判失败
  sampling: 定向：空闲 reset 脉冲 + 首事务
  status: active
- id: S-RESET-INFLIGHT
  requirement: FC-RESET
  precondition: 存在在途 A/MSHR/监听/C/TX 事务时施加 reset
  stimulus: 在途事务未完成期间拉高并释放 reset，随后发新请求并观察旧事务残留与清理
  expected: 等待独立合同定义在途请求/响应（B/C/D/E/TX/RX）的取消、完成义务与复位后清理终态
  oracle: 无独立在途取消合同（FC-RESET/OP-7 open）
  timing_type: 异步复位 + 在途 handshake
  side_effects: 待确认：reset 后不得出现旧事务残留完成
  completion: 取得复位取消合同后补在途激励与终态比较；合同前不得判通过
  sampling: 定向：各通道在途状态下复位（合同确认后）
  status: deferred
  reason: 在途事务取消/清理义务与复位后终态缺少独立合同（FC-RESET/OP-7 open）
  next_action: 确认复位期间在途请求/响应取消与完成义务，补在途复位定向比较
- id: S-RESET-NORST
  requirement: FC-RESET
  precondition: reset 期间与释放后检查无复位分支寄存输出（如 io_error_bits_REG、io_perf_*_REG）
  stimulus: 在 reset 有效与释放后观察未带复位分支输出寄存器的取值与终止条件
  expected: 等待逐寄存器核对结果与合同确定这些输出的初始值/复位行为
  oracle: 无独立依据；Slice_1.sv:2153+ 仅 posedge clock（OP-7）
  timing_type: 异步复位不覆盖寄存（待确认）
  side_effects: 待确认：不得假设 reset 会异步清零所有输出
  completion: 逐寄存器核对复位分支与复位值后再定义比较；合同/核对前不得判通过
  sampling: 定向：逐未复位寄存器取样
  status: deferred
  reason: 无复位分支寄存器的初始值/终止条件未确认（OP-7）
  next_action: 逐寄存器核对 Slice_1.sv 无复位分支寄存器的复位行为并取得合同，再补确定值比较
- id: S-DFT-IDLE
  requirement: FC-DFT
  precondition: 功能模式；将 boreChildrenBd_bore_* 与 sigFromSrams_bore_* 控制输入保持空闲 0；避免 SRAM 保持/门控被激活
  stimulus: 在上述空闲 DFT 控制下执行功能读写请求（合法缺失回填后写入不同数据并回读），采样 boreChildrenBd_bore_ack
  expected: boreChildrenBd_bore_ack 保持无效；功能读写返回与独立写入一致的数据，不破坏阵列内容（空闲控制假设为 0，非断言完整安全值合同）
  oracle: 禁止副作用不变量 + 功能写读数据历史（inferred）；安全值完整定义 open（gap 行）
  timing_type: 功能 handshake + bore ack 采样
  side_effects: 不得误 ack、不得因空闲 bore 输入破坏数据或挂起功能事务
  completion: 观察到 ack 无效且功能数据往返一致；误 ack 或数据错判失败
  sampling: 定向：空闲输入下的功能读写
  status: active
- id: S-DFT-MBIST
  requirement: FC-DFT
  precondition: 进入 MBIST/DFT 访问模式；阵列编号/地址按 L2Slice_1.sv:84-110 与 delay 推断
  stimulus: 经 boreChildrenBd_bore_* 发起合法 MBIST 写/读请求并采样 ack/outdata 与后续读回
  expected: 等待 SRAM/MBIST 合同定义阵列编号映射、读写序列、ack 延迟与 outdata 读出语义
  oracle: 无独立 MBIST/DFT 合同（FC-DFT open）
  timing_type: req/ack 握手（MBIST）
  side_effects: 待确认：MBIST 操作不得误写非目标阵列
  completion: 取得合同后补读回与写入一致比较；合同前不得判通过
  sampling: 定向：各阵列编号读写（合同确认后）
  status: deferred
  reason: MBIST 阵列编号映射、读写序列与 ack/outdata 时序缺少独立合同（FC-DFT open）
  next_action: 取得 SRAM/MBIST/DFT 接口合同，补合法 MBIST 读回比较
- id: S-DFT-SAFE
  requirement: FC-DFT
  precondition: 功能模式下变化 18 组 sigFromSrams_bore_* 时钟门控/保持控制
  stimulus: 逐组变化 ram_hold/ram_bypass/ram_bp_clken/ram_aux_clk/ram_aux_ckbp/ram_mcp_hold/cgen 并观察功能数据一致性
  expected: 等待 DFT/时钟门控合同定义 18 组 bore 安全值及保持/旁路边界
  oracle: 无独立安全值定义（FC-DFT open）
  timing_type: 控制电平 + 功能数据观察
  side_effects: 待确认：不得在功能模式因门控控制破坏数据
  completion: 取得安全值合同后逐组边界比较；合同前不得判通过
  sampling: 定向：18 组逐组边界（合同确认后）
  status: deferred
  reason: 18 组 sigFromSrams_bore_* 的功能模式安全值定义缺少独立合同（FC-DFT open）
  next_action: 取得 18 组时钟门控 bore 安全条件合同，补逐组边界比较
```

## 独立参考模型自检

阶段 10/11 的模型与根 fixture 自检位于 `ut_project/tests/test_reference_model.py`，均带
`modelcheck` 与 `selftest` 标记，不创建或运行 DUT，因此只证明独立模型和检查器能接受
合规样本并区分错误规则，不构成任何硬件功能 PASS。根 `ut_project/conftest.py` 的
`reference_model` fixture 为每例创建新的 `Slice1ReferenceModel`，并在 `finally` 中调用
`close()`，隔离并清理 accepted/observed/outstanding 状态。

| 用例组 | 正例/负对照 | 完成条件 |
|---|---|---|
| fixture 生命周期 | 在 fixture 模型中建立义务后调用 `close()`，再接收一组合法事务 | 历史计数清零且新事务仍可完整结清；正常和异常退出均由 fixture 的 `finally` 清理 |
| 已知样本与开放字段 | 接受 source `0x31` 后只要求同源响应；opcode/param/sink/data 等合法变化不应误报 | 合法响应被接受，义务清零 |
| 非法请求边界 | 绕过 `ARequest` 构造校验，向模型提交 `source=256` 的请求对象 | 模型在建立历史前报请求宽度错误，accepted 与 outstanding 保持 0 |
| 身份与重复 | 错 source、未接受响应、重复响应 | 分别报 `M-RESPONSE-UNSOLICITED`，且不消费原义务 |
| 位宽与范围 | 将 D.data 实际采样宽度裁为 128；构造 `1 << 256` 的 data | 分别报 `M-RESPONSE-WIDTH` / `M-RESPONSE-RANGE`，不消费义务 |
| 同源多笔 | 同 source 接受两笔，再收到两份响应与额外第三份 | 前两份恰好守恒；第三份报未请求响应；不假设 D 响应顺序 |
| 跨 source 重排 | 接受 `0x52`、`0x53` 后按相反顺序完成 | 两项逐 source 义务分别消费，不把全局响应顺序误当合同 |
| 冻结错误规则 | 对合法 source `0x61` 故意提供 source `0x60` 的调用方 oracle | 报 `M-RESPONSE-EXPECTATION`，正确规则随后可通过 |
| 缺失完成 | 接受后保持静默并调用 `assert_quiescent` | 报 `M-RESPONSE-OUTSTANDING`，保留未完成计数 |
| 既有精确 oracle | 用 `DResponseExpectation` 固定 `source+data`，再翻转 data | 正确值通过、错 data 被拒绝，证明未替换阶段 9 判据 |

阶段 10 历史定向运行 `results/20261226T055618Z-f84daec7` 实际执行 7 个节点，结果为
7 PASS、0 FAIL。阶段 11 新增 fixture/边界控制后，`results/20261226T060045Z-55415c2c`
有 9 PASS、1 FAIL：被控请求先由 `ARequest.__post_init__` 拒绝，尚未到达模型，属于自检
构造错误；改用 `SimpleNamespace` 直接形成模型输入后，定向运行
`results/20261226T060105Z-579f7361` 对 `tests/test_reference_model.py` 实际执行全部
10 个节点，结果为 10 PASS、0 FAIL。模型仍未闭合 FC-HIT-D 的精确字段映射、
MSHR/监听/写回/信用/预取/复位/DFT 语义，相关 active 场景、gap 与 deferred 项继续
保持待真实 DUT 验证或 `OPEN`。

## 可观察性限制与残余范围

- OP-1：`io_dataRefill` 仅 `valid+latency[15:0]`、`io_error` 仅 `valid/bits_valid/address[45:0]`，无请求身份且地址缺 `[7:6]`；无法仅凭顶层端口做完整地址/请求归属比较。
- OP-2：A 地址取 `[47:18]/[17:8]/[5:0]` 丢弃 `[7:6]`，`Directory_1` 将 10 位 set 接到 9 位 `setIdx`；`set[9]` 用途和 `[7:6]` 语义未确认，相关别名保持 gap。
- OP-3：`io_prefetch_resp` 无负载；无法把完成对应到具体预取请求，只能核对完成计数与顺序/窗口。
- OP-4：目录 meta、8-way repl、16 MSHR 与数据阵列/ECC 不引出顶层，只能经 D/B/TX/perf/error 间接核对；way 替换、ECC、合并内部状态不可直接证明。
- OP-5：`io_perf_2` 不存在，其余为 6 位寄存；事件编号、窗口、饱和/回绕未确认。
- OP-6：`io_out_rx_snp_bits_addr` 仅 45 位；高位扩展/匹配规则未确认（S-PROBE-STATE、S-TX-RXSNP-ADDR 保持 gap）。
- OP-7：顶层仅部分寄存器带异步复位分支（如 `io_error_bits_REG_*`、`io_perf_*_REG` 仅 `posedge clock`）；复位覆盖逐寄存器待核（S-RESET-INFLIGHT、S-RESET-NORST）。

所有 `deferred` 场景和 `gap` 矩阵单元在取得独立合同并补齐定向比较前保持未证明；实现/执行阶段不得删除困难场景、放宽阈值或以随机通过代替定向角点。

## 退出条件与待执行

- 本规格细化阶段的完成条件：12 个 FC 均有合法前态、响应域、独立 oracle 限制、禁止副作用、完成义务与时序类型；每个场景与每个 CK 在矩阵中有处置；`planned` 仅挂在 active 场景；所有 `gap` 带原因与 `next_action`；无未执行的 PASS/FAIL 结论。
- 实现/执行阶段：每个 active 场景有真实 DUT 入口（`@pytest.mark.scenario`）与测试体；每个 `planned` 单元在同轮运行中经 `ut_check("M-...", expected=独立答案, actual=DUT 快照)` 实际比较；功能覆盖按 `COVERAGE-POLICY.json`（每正权重 group/point/cross 默认 100%）；原生覆盖 line ≥ 99%、branch ≥ 99%、toggle ≥ 90%；真实 FAIL 保留并在 `docs/bugs/open` 归因；`gap`/`deferred` 未闭合前整体保持 INCOMPLETE，不声明硬件通过。
