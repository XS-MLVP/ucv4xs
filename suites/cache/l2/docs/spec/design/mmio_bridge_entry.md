
# mmio_bridge_entry 设计规格

本文件记录当前基线的验收对象、输入证据信用、责任边界、风险、覆盖目标和退出约定。行为条款按 `guide_doc/ut_contracts.md` 分为 `confirmed`、`inferred` 和 `open`；本轮只有启动时提供的构建身份与覆盖政策可使用 `confirmed`，从当前 RTL 观察到的行为只能作为 `inferred`。本文件下方的唯一结构化合同已补全行为分组、要求和检查点，验证场景与运行结果留待后续阶段。

## 验收对象与基线

- 工作项：`l2/mmio_bridge_entry`。
- 本地 DUT 名称与原生顶层：`mmio_bridge_entry` / `MMIOBridgeEntry`。
- 本次公开主线：`9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，配置 `DefaultConfig`。
- 当前构建源：`inputs/rtl/MMIOBridgeEntry.sv`，单文件 439 物理行，SHA-256 `e6e32625884a535d1859dbb83b6255dd8129496095db0334b1ef0405ced05a94`，文件头为 `CIRCT firtool-1.162.0-param`。
- 当前原生构建配方：`source_file=inputs/rtl/MMIOBridgeEntry.sv`、`top=MMIOBridgeEntry`、`filelist=[]`、`include_dirs=[]`、`rtl_defines=[]`、`timing=false`、`jobs=2`、`build_timeout=14400`。
- 当前运行配置：`seed=1`、`workers=1`、`timeout=1800`、启用 reference model 与原生行覆盖、关闭 mock components。

上述 DUT、commit、config、RTL 路径与哈希由启动时已提供且未变化的 `baseline.json` 确认。构建与运行参数由启动时提供的 `ucagent-ut.yaml` 确认。当前捕获顶层无可覆盖参数，固定为单条目、48 位地址、64 位上游数据、8 位上游字节掩码、256 位 CHI 数据通道（四个 64 位 lane）、32 位 dataCheck 与 4 位 poison。端口位于当前 RTL 第 46 至 111 行，共 64 个，其中 29 入、35 出；`io_id` 为 1 位实时输入，TXREQ `txnID` 为 12 位。

## 实际输入与工程入口

`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`，实际 RTL 仅登记 `inputs/rtl/MMIOBridgeEntry.sv`，环境入口为 `env/__init__.py`，测试入口为 `tests`，设计与验证主规格分别为 `docs/spec/design/mmio_bridge_entry.md` 与 `docs/spec/verification/mmio_bridge_entry.md`。`UTProject(action="scaffold")` 返回 `ok=true`、`project=ut_project`、`testbench=mmio_bridge_entry`，生成并登记当前 schema 2 单 DUT 骨架，现有入口和路径保持不变。

`ut_project/results/input_inventory.json` 与 `UTProject(action="inspect")` 的当前结果一致：一个 RTL 输入、无额外独立文档、一个环境入口和一个测试目录。登记测试入口当前为空是预期状态；本阶段不提前实现用例，也不把工程骨架或输入盘点当作硬件验证证据。

## 历史工程对应与真实变更边界

只读 `previous_project` 对应历史任务 `task-000077` 和 `public-292ba8ef6` / `DefaultConfig`：其设计规格记录 commit `292ba8ef6aa8095595a480d08030cbfbd1947259`、437 行 RTL、SHA-256 `2926aad76e2a3c61056ad028bf62474b11b32b41fa4e72bb1f9e474d4bcae929` 与 firtool `1.149.0`，交付结论为 `INCOMPLETE`。本次基线为 commit `9b0eeb0a...`、439 行 RTL、SHA-256 `e6e3262...` 与 firtool `1.162.0`，且公开端口仍为同一 64 端口切点。由此只能确认版本、字节身份、行数和生成器版本发生变化，不能推定 RTL 字节等价或旧结论自动迁移。

历史工程未携带旧 RTL 原件或旧构建包，当前工作区也没有第二份 RTL，因此本阶段无法对旧、新 RTL 做完整逐行 diff。后续阶段以当前 RTL 的物理行和新构建产物为准，重新建立节点对应；历史 `G-*`、`MMIO-*`、`C-*`、`S-*` 标识只作为候选追溯线索，必须逐项核实后才能在当前合同中使用。旧规格、模型、检查器和覆盖定义可以复用为设计起点，但旧收据、旧原生包、旧 PASS 和旧覆盖都不得作为本次基线证据。

本轮已将历史 8 个行为族、24 条要求和 26 个检查点逐项回查到当前 `inputs/rtl/MMIOBridgeEntry.sv` 的公开端口、控制状态与数据路径。核实结果是：候选局部行为与当前 RTL 的实现形态一致，历史 `G-*`、`MMIO-*` 和 `C-*` 标识因此仅作为稳定追溯身份保留；这不等价于新旧 RTL 字节等价，也不把历史 `inferred`/`open` 结论提升为独立确认。当前合同仍为 18 条 `inferred` 和 6 条 `open`，没有可标为 `confirmed` 的行为要求。

## 接口切点与责任边界

当前 RTL 提供五类接口：上游请求 `io_req_*` 与响应 `io_resp_*`、CHI 请求与写数据发送 `io_chi_tx_req_*` / `io_chi_tx_dat_*`、CHI 返回 `io_chi_rx_rsp_*` / `io_chi_rx_dat_*`，以及信用查询和读状态 `io_pCrd_*`、`io_waitOnReadReceipt`、`io_isRead`。所有握手均以 DUT 端口上的 `valid && ready` 双高上升沿事件为准；只有某侧明确提供 `ready` 的接口才存在该握手。

| 交接 | 本层候选责任 | 留待上游、父级或对端承接 |
| --- | --- | --- |
| 上游请求与响应 | 单条目接受与锁存、读/写分类、响应呈现和消费、最后未清义务结束后重新开放入口。 | 上游合法 opcode、size、地址对齐、mask、MM/NC、背压保持及消费者对非读数据的真实语义。 |
| TXREQ 与 TXDAT | 将已接受请求转换为公开 TXREQ/TXDAT 字段；仅在目标真实握手沿记录发送；按地址低位映射字节使能，并生成公开校验、错误与 poison 字段。 | 父级多条目仲裁、`io_id` 路由与稳定窗、1 位 grant 的归属、完整 CHI flit 的缺省字段和跨层顺序。 |
| RXRSP 与 RXDAT | 对本条目处于等待状态的返回分类，记录完成、DBID、信用、读回执、读数据、字节校验和错误汇聚的局部后果。 | 返回身份匹配、重复与错归属、合法拍序、RXRSP 接纳的直接观察、真实 RXDAT 生产者的保持承诺及跨条目隔离。 |
| 信用与重发 | 在内部等待状态组合输出查询；观察 grant 后的重发资格及新事务恢复。 | 信用键与多条目请求的匹配、同拍授予许可、公平性、有界进展和系统级无饥饿。 |
| 复位 | 观察高有效异步复位对公开资格和读分类的局部影响，以及复位释放后的新事务恢复。 | 已外发写副作用、在途返回、旧信用和跨复位纪元的系统隔离；当前端口没有 epoch、取消确认或直接 flush/redirect 输入。 |

以上本层行为均由当前 RTL 观察得到，依据为 `inferred`；对应集成与合法域义务没有独立输入，依据为 `open`。本层不把父级或系统责任误记为已验证，也不因端口未暴露观察点而将其判为不适用。

## 端口方向、宽度与协议边界

当前捕获顶层无可覆盖参数，共 64 个公开端口，其中 29 个输入、35 个输出，全部为无符号 packed 标量或向量；没有 inout、unpacked、独立 flush、redirect、cancel、返回事务 ID 或公开 release 脉冲。端口声明位于当前 RTL 第 46 至 111 行。

| 接口 | DUT 输入 | DUT 输出 | 当前可观察含义 |
| --- | --- | --- | --- |
| 时钟与复位 | `clock(1)`、`reset(1)` | 无 | 控制状态在 `clock` 上升沿更新，`reset` 高有效且异步作用于控制状态。 |
| 上游请求 | `io_req_valid(1)`、`opcode(4)`、`size(2)`、`source(5)`、`address(48)`、`user_memBackType_MM(1)`、`user_memPageType_NC(1)`、`mask(8)`、`data(64)`、`corrupt(1)` | `io_req_ready(1)` | `ready` 是内部清结状态的组合电平；仅在非复位上升沿的 `valid && ready` 建立一笔本层事务。 |
| 上游响应 | `io_resp_ready(1)` | `io_resp_valid(1)`、`opcode(4)`、`size(2)`、`source(5)`、`denied(1)`、`data(64)`、`corrupt(1)` | 结果呈现和消费者接受分别观察；输出不包含额外 UID 或 epoch。 |
| CHI TXREQ | `io_chi_tx_req_ready(1)` | `valid(1)`、`txnID(12)`、`opcode(7)`、`size(3)`、`addr(48)`、`allowRetry(1)`、`order(2)`、`pCrdType(4)`、`memAttr_device(1)`、`memAttr_ewa(1)` | 目标握手接受一次请求尝试；`txnID` 低 1 位直接取实时 `io_id`，高 11 位为 0。 |
| CHI TXDAT | `io_chi_tx_dat_ready(1)` | `valid(1)`、`tgtID(11)`、`txnID(12)`、`respErr(2)`、`ccID(2)`、`dataID(2)`、`traceTag(1)`、`be(32)`、`data(256)`、`dataCheck(32)`、`poison(4)` | 写数据只在已记录 DBID 且本笔数据未发送时呈现；字段来自锁存请求与最近合格的 DBID 类返回。 |
| CHI RXRSP | `io_chi_rx_rsp_valid(1)`、`srcID(11)`、`opcode(5)`、`respErr(2)`、`dbID(12)`、`pCrdType(4)`、`traceTag(1)` | 无 ready 或接纳脉冲 | valid-only 输入；本层仅在已有已接受 TXREQ 且至少一类响应义务仍欠时，在上升沿内部采样。 |
| CHI RXDAT | `io_chi_rx_dat_valid(1)`、`respErr(2)`、`data(256)`、`dataCheck(32)`、`poison(4)` | `io_chi_rx_dat_ready(1)` | 仅当读路径已经接受 TXREQ 且尚未接收数据时给出 `ready`；双高沿接收整拍。 |
| 信用与状态 | `io_id(1)`、`io_pCrd_grant(1)` | `io_pCrd_query_valid(1)`、`pCrdType(4)`、`srcID(11)`、`io_waitOnReadReceipt(1)`、`io_isRead(1)` | 查询为保持电平且无 ready；grant 只有单比特，无键回传；读分类和读回执等待可直接观察。 |

本层事务性握手仅定义为 `reset=0` 的上升沿前 `valid && ready` 双高事件。RXRSP 没有 ready，不能用不存在的外部握手描述其接纳；信用查询与读状态是电平输出，也不能虚构 ready/accept。复位期间即使 `io_req_ready=1` 且 `io_req_valid=1`，控制状态仍由复位分支保持，该双高不建立事务。

## 时序与状态观察约定

所有沿比较先冻结上升沿前全通道快照 `N^-`，再冻结沿后稳定快照 `N^+`。本层输入在 `N^-` 决定该沿是否接受；寄存状态和由其驱动的输出变化在 `N^+` 才可见。没有从入口接受到同一沿 TXREQ/TXDAT/RXDAT/上游响应的组合直通。例外是 `io_chi_tx_req_bits_txnID` 直接组合读取实时 `io_id`，以及各输出字段由已锁存请求、返回元数据和错误状态组合生成。

当前 RTL 的控制链可概括如下，用于解释要求来源，不替代独立协议判据：

- 入口接受后清除待发记录、响应待消费状态及本笔读/写等待；读 `opcode=4` 使 `io_isRead=1`，写 `opcode=0/1` 使 `io_isRead=0`，其他码也归为非读诊断路径。
- TXREQ 首次接受清除待发资格；合格 RetryAck 再次清除待发资格并关闭 `allowRetry`，同时进入信用等待；采样到 grant 后重新开放同笔重发。
- 写路径以完成型 RSP（`0x4/0x5`）满足完成义务、以 DBID 类 RSP（`0x5/0x6/0xE`）满足 DBID 并解锁 TXDAT，以 TXDAT 双高满足写数据义务；读路径以 RXDAT 双高满足数据义务、以 `0x8` 满足读回执义务。
- 上游响应呈现后，只有 `io_resp_valid && io_resp_ready` 消耗一次结果；消费不替代读回执、写数据、完成或 DBID 等剩余义务。
- `io_req_ready` 是 TXREQ 已接受、写数据/读数据已清结、上游响应已消费、完成与 DBID 满足、信用可用、读回执已到等状态位的合取。最后一项在 `N` 沿满足后，`io_req_ready` 才在 `N^+` 回升；同沿不能直通接受下一笔。
- 高有效异步复位把控制资格置为“可接收新事务”的初始图像，并将 `isRead` 清为 0、`allowRetry` 恢复为 1；请求载荷、读数据、返回元数据及错误寄存器没有统一异步清零。复位期上升沿可能更新这些非复位寄存器，但不能建立事务。

## 观察点精度与未证明义务

| 观察项 | 当前公开精度 | 本层可证明范围 | 缺口、承接方与关闭条件 |
| --- | --- | --- | --- |
| 合法输入域 | 入口直接接受 4 位 opcode 和全部载荷位宽 | 只能描述实现如何处理已驱动值 | 缺独立 producer 合同；上游负责人提供 opcode、size 单位、对齐、跨界、MM/NC、mask、corrupt 与背压保持规则后，才能把正常候选样本升为合法域。 |
| RXRSP 归属与接纳 | 无 ready、无返回 `txnID`、无接纳脉冲 | 仅能从既有发送历史和后续等待、TXDAT、信用、响应后果间接观察 | 父级/对端负责人需给出返回匹配、重复、最早拍和去重证据；叶级无法独立证明错归属或接纳次数。 |
| RXDAT 等待保持 | `valid/ready` 与完整数据字段可见 | 可核对实际等待和接受沿的快照 | 生产者在 `ready=0` 时是否必须保持 `valid/data/dataCheck/poison/respErr` 需独立生产者合同；未确认前不能把保持当作本层义务。 |
| 发送身份 | `io_id(1)` 实时输入；TXREQ `txnID(12)` 为 11 位零扩展加 `io_id` | 可观察单比特选择及零扩展 | 父级负责全宽 ID 分配、重拼接和阻塞/重发稳定窗；当前切点不足以证明多事务身份。 |
| 信用归属 | 查询键 `pCrdType(4)+srcID(11)`；grant 仅 1 位 | 可观察等待键、同沿优先和授予后的重发资格 | grant 无键回传，无法证明它属于哪笔事务；父级需提供匹配与仲裁合同及集成观察。 |
| 完整 CHI flit | 仅当前 64 个端口字段 | 可比较全部导出字段及缺失字段留下的候选语义 | 未导出的完整 CHI 字段由父级补齐或裁剪；协议负责人需提供当前版本字段清单与消费者合同。 |
| 读数据宽度 | RXDAT 256 位输入，上游只读回一个 64 位 lane | 可逐字节核对选中 lane；其余 192 位只能通过整拍 dataCheck 对 `corrupt` 的贡献间接观察 | 若上游需要其他 lane，需提供额外观察路径或父级消费者证据；不能把当前 64 位端口当作完整读回语义。 |
| 非读响应数据 | `io_resp_bits_data` 在非读响应时仍从旧 `rdata` 按 lane 选择 | 可记录阻塞和消费沿的实际值 | 非读 data 是否无语义、应屏蔽或需保留由消费者合同确定；在确认前不规定为零。 |
| 复位世代与副作用 | 公开切点无 epoch、取消确认、旧返回身份或外部提交状态 | 可证明本层资格异步撤销及复位后新事务恢复 | 已外发 TXREQ/TXDAT 的终态、旧返回/信用隔离和跨层副作用需父级及对端按世代对账。 |

## 初始行为链与主要风险

当前 RTL 给出的候选行为链如下，已据此建立下方正式行为族、要求与检查点；验证场景留待后续阶段实现，且不从历史用例名反推需求全集：

1. 入口根据内部等待状态组合给出 `io_req_ready`，握手时锁存请求载荷并选择读写路径；内部单条目状态随后阻止并发接受，直到相关响应、消费、数据和回执义务清结。
2. 写路径经 TXREQ 发射后等待完成/DBID 等返回；TXDAT 的资格受内部等待条件和对应返回控制，字段中包含地址派生的 lane/字节使能及数据校验、错误、poison。
3. 读路径经 TXREQ 发射后等待 RXDAT 与读回执等返回；RXDAT 的 256 位数据按已接受地址低位选择 64 位 lane，并累计数据校验、poison、响应错误和读完成错误。
4. RXRSP 的不同 opcode 分别改变完成、DBID、信用查询、读回执与元数据保持；相应选择还影响后续 TXDAT、响应字段和新事务资格。
5. 上游响应呈现、上游消费和条目最终释放是不同事件；存在数据已到、响应已消费但回执尚未清结等合法分离历史。
6. 异步复位会撤销控制资格并设置初始读分类；有效载荷存储并不统一随异步复位清零，因此复位期间的端口图像与复位后的新事务身份必须分开检查。

主要风险如下：

- 缺少独立协议/合法域输入，所有候选行为不能提升为 `confirmed`；仅用当前 RTL 生成 expected 会形成同源验证。
- `io_id` 只有 1 位、信用 grant 只有 1 位，RXRSP/RXDAT 也没有返回事务身份；跨条目归属、重复返回、错路由、返回拍序和信用仲裁不能由叶级端口单独证明。
- 读写路径可能在响应呈现、上游消费、读回执、数据接受、完成、DBID 和入口重新开放之间产生多个独立相位，容易漏记重复交付、提前释放或错误地按消费视为释放。
- TXDAT 涉及四个 64 位 lane、字节 mask、地址位选择、dataCheck、poison、corrupt、denied 与元数据；既要防位序/字节序错误，也要覆盖未选 lane 的错误贡献。
- 非读响应的 data 语义、完整 CHI flit 的缺失字段、MM/NC 与地址/size 的合法组合均没有独立依据。
- 高有效复位只撤销部分控制状态；旧返回、旧信用和外部已接受的写副作用是否可与新事务隔离仍为 `open`。

## 覆盖目标

目标来自启动时已提供且未变化的 `COVERAGE-POLICY.json` 与当前配方，本任务不得降低或改写：

- 原生覆盖：line 至少 99%、branch 至少 99%、toggle 至少 90%。最终原始行覆盖率还必须严格大于 60%；这是额外的不可突破下限，不放宽现有的 99/99/90 门槛。
- 功能覆盖：每个正权重 cover group、point 和 cross 的目标均为 100%，除非验证合同有独立依据并事先明确声明其他目标。不得删除分箱、缩小交叉、关闭正权重点或扩大豁免来取得绿色结果。
- 每个必需行为还必须有合法激励、独立或明确标为 `uncertain` 的预期、实际比较和完成义务；覆盖命中、目录完整、退出码零和组级百分比都不能替代功能判定。
- 原生指标必须在当前基线的受管构建和当前签名运行的同一份覆盖产物中核对；未采集指标保持 `not_collected`，不能沿用旧覆盖或复制到新基线。

## OPEN 与退出约定

| OPEN | 影响 | 承接方与关闭条件 |
| --- | --- | --- |
| `OPEN-OLD-RTL-DIFF` | 本次能确认新旧 RTL 哈希、行数和生成器版本不同，但工作区没有旧 RTL 与旧包原件，无法独立计算完整字节 diff。 | 后续阶段基于当前 RTL 与新构建节点逐行重映射；如能提供只读旧 RTL 原件再补充精确 diff，旧证据始终不沿用。 |
| `OPEN-CONTRACT` | 没有独立 opcode、size、对齐、MM/NC、非读 data、错误优先级、合法输入域或协议版本资料，行为 expected 只能先保持 `inferred`。 | 设计/协议负责人提供启动时已提供且版本固定的适用合同；验证侧逐条绑定来源与错误对照后，才可改为 `confirmed`。 |
| `OPEN-INTEGRATION` | 父级 ID/信用路由、返回匹配与去重、公平进展、真实生产者保持及跨复位隔离不可由当前叶级端口直接证明。 | 父级与对端负责人提供真实连接、合法前置历史和跨层观察；叶级可做的局部场景继续执行，未证明部分保持残余。 |
| `OPEN-VERIFICATION` | 当前尚未生成本基线的新原生包、冒烟、定向、稳定全量、覆盖审阅和失败归因。 | 后续阶段按登记配方执行受管构建、环境与独立模型/检查器自检、全部活动场景、稳定全量和证据审查；使用本工作区新结果目录。 |

本任务首先要求交付一份与本轮真实执行范围一致的验证报告。报告必须保留真实 `FAIL`、`ERROR`、`XFAIL`、`XPASS`、`SKIP`、`UNCERTAIN`、未确认项和覆盖缺口，并引用本工作区的新构建、运行、精确 nodeid、波形窗口和覆盖证据；工作流结束或报告可交付均不自动等于硬件通过。

硬件通过是更严格的结论：当前基线与补丁/配方下的构建和冒烟成功；全部必需活动场景在合法激励下完成独立 expected、实际比较与有界清账；原生 line/branch/toggle 分别达到 99%/99%/90% 且原始行覆盖率严格大于 60%；所有正权重功能目标达到 100%；真实失败均完成归因和处置；没有阻塞性的 `OPEN-*`、未确认合法域或未证明观察点。任一必需义务未执行、仅有同源 RTL 预期、覆盖未达标或失败未关闭，都只能保留 `INCOMPLETE` 或相应失败状态，不能宣称硬件通过。

```yaml
kind: design
dut: mmio_bridge_entry
behavior_groups:
  - id: G-INGRESS
    behavior: 单条目接收、锁存、读写分类及保留码诊断路径
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L124-L157+L203-L248+L366-L370+L433-L437'
    responsibility: 本层按非复位入口握手建立一笔记录并冻结载荷；上游确认合法编码、单位、对齐和等待保持。
    requirements: [MMIO-ENTRY-ACCEPT, MMIO-ENTRY-DIAG, MMIO-LEGAL-INPUT]
  - id: G-TXREQ
    behavior: 首发资格、字段转换、实际发送记录与信用重发
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L155+L221-L234+L378-L388+L431-L436'
    responsibility: 本层构造请求并在目标双高沿登记每次尝试；父级负责实际 ID 分配、目标调度和信用归属。
    requirements: [MMIO-TXREQ-FIELDS, MMIO-TXREQ-ACCEPT]
  - id: G-RETURN
    behavior: 返回历史资格、动作解码、元数据改写及重复返回边界
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L144-L151+L202+L225-L231+L249-L259+L297-L299'
    responsibility: 本层通过公开后果反映合格返回；父级负责返回身份、路由、去重和合法拍序，RXRSP 无直接接纳观察。
    requirements: [MMIO-RXRSP-GATE, MMIO-RXRSP-DECODE, MMIO-RXRSP-REWRITE, MMIO-PARENT-RETURN]
  - id: G-CREDIT
    behavior: 信用键记录、等待电平、授予采样及同一事务重发
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L155+L221-L234+L249-L256+L378-L388+L431-L436'
    responsibility: 本层保存信用键并按边沿采样 grant 开放重发；父级承接 grant 匹配、多事务仲裁和进展。
    requirements: [MMIO-CREDIT-WAIT, MMIO-CREDIT-REISSUE, MMIO-PARENT-CREDIT-ID]
  - id: G-WRITE
    behavior: DBID 解锁写数据、四 lane 掩码、校验和写 flit 字段
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L158-L201+L223+L249-L254+L297-L299+L389-L431'
    responsibility: 本层比较全部公开 TXDAT 字段和写接受；协议及父级确认完整 flit、缺失字段和消费者语义。
    requirements: [MMIO-TXDAT-ACCEPT, MMIO-TXDAT-LANE, MMIO-PROTOCOL-FIELDS]
  - id: G-READ
    behavior: 整拍读数据接收、公开 lane 选择和读写错误归集
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L143+L202-L203+L228+L237+L247-L298+L372-L376'
    responsibility: 本层记录 RXDAT 接受、选择公开读 lane 并累计公开错误；对端保证返回归属，协议方确认错误与读取精度。
    requirements: [MMIO-RXDAT-ACCEPT, MMIO-RXDAT-LANE, MMIO-RX-ERRORS]
  - id: G-RESULT
    behavior: 上游响应呈现、唯一消费、资源释放与后继事务
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L124+L152-L157+L221-L230+L366-L377+L433-L437'
    responsibility: 本层按各类等待状态产生响应和入口资格；父级及对端承接多条目仲裁、顺序、公平性和系统进展。
    requirements: [MMIO-UPSTREAM-PRESENT, MMIO-UPSTREAM-CONSUME, MMIO-RELEASE, MMIO-PARENT-PROGRESS]
  - id: G-RESET
    behavior: 高有效异步复位撤销本地资格并从新入口恢复
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L208-L235+L238-L299+L349-L360+L366-L437'
    responsibility: 本层异步撤销控制资格并恢复首发；系统层决定已外发义务终态、旧返回隔离和跨世代副作用。
    requirements: [MMIO-RESET-LOCAL, MMIO-RESET-ISOLATION]
requirements:
  - id: MMIO-ENTRY-ACCEPT
    precondition: 'reset 为低且本层空闲，io_req_ready=1；上游提供一笔候选读 opcode=0x4 或写 opcode=0x0/0x1，等待域规则由 MMIO-LEGAL-INPUT 确认。'
    statement: '仅在非复位上升沿的 io_req_valid && io_req_ready 接收一笔并建立 UID；锁存 size、source、address、MM、NC、mask、data、corrupt，读 0x4 置 isRead=1，写 0x0/0x1 置 isRead=0。接收后入口在全部本笔义务清结前不再 ready，第二笔不得覆盖第一笔。'
    observation: '记录入口双高、io_isRead、后续 TXREQ/TXDAT/RXDAT 与上游响应中的字段和握手，并按 UID 核对每类事件次数。'
    timing: 'N^- 的 valid && ready 在 N 沿接收，N^+ io_req_ready 撤销并显示分类；TXREQ、TXDAT、RXDAT 与响应最早在后续沿发生，入口沿不直通。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L124-L157+L203-L248+L366-L370+L433-L437'
    basis: inferred
    next_action: '上游负责人提供 opcode、size、地址、mask、属性和背压保持的独立合法域合同，再将候选读写样本提升为正常合法域。'
  - id: MMIO-ENTRY-DIAG
    precondition: 'reset 释放且空闲，从公开入口驱动不在 0x0/0x1/0x4 集合内的诊断码，例如 0xF；该编码的生产合法性尚未确认。'
    statement: '非读写集合码仍可建立非读记录，但没有写数据义务；本层保留初始完成、DBID、数据与回执状态，因此在待发 TXREQ 的同时即可呈现非读上游响应，最终须分别完成 TXREQ 与响应消费后才释放。'
    observation: '同时观察 io_isRead、TXREQ valid/ready、上游响应 valid/ready、TXDAT valid、RXDAT ready 与最终 io_req_ready。'
    timing: '入口 N 沿后 TXREQ 与响应可同时在 N^+ 可见；两者各自按后续真实双高结算，任一单独接受都不释放，最后一项在 N 沿完成后的 N^+ 才恢复 ready。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L152-L157+L203-L231+L366-L377'
    basis: inferred
    next_action: '上游负责人确认保留码的可达性与预期处置；确认前只作为诊断路径，不作为正常合法输入。'
  - id: MMIO-TXREQ-FIELDS
    precondition: '候选读或诊断非读已从入口接受并等待首发；io_id 可由父级保持，另作实时变化诊断以区分锁存字段与实时身份。'
    statement: '读 opcode=0x04，写及非读诊断 opcode=0x1C；addr 取锁存 address，size={0,size}，order={1,~MM}，memAttr_device=~MM，memAttr_ewa=NC|MM。allowRetry 在首次请求为 1 且 pCrdType 输出 0；txnID={11 位 0,实时 io_id}。'
    observation: '在 TXREQ valid 窗口和接受沿比较全部公开字段，重点区分入口锁存字段与直接组合的 io_id，以及 MM/NC 的四种组合。'
    timing: '入口 N 沿后锁存字段才用于新记录；在无复位且 io_id 固定的背压历史中比较稳定字段，io_id 翻转只按当前组合值观察并由父级稳定合同承接。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L378-L388'
    basis: inferred
    next_action: '协议负责人核对目标 opcode、size、order、memAttr 与首发规则，父级确认 io_id 分配和阻塞稳定窗。'
  - id: MMIO-TXREQ-ACCEPT
    precondition: '入口已接受本笔且待首发，或本笔已经 RetryAck 并取得信用而待重发；目标独立控制 io_chi_tx_req_ready。'
    statement: 'io_chi_tx_req_valid 表示待发资格；只有上升沿前 valid && ready 才记录一次目标接受并使本次发送资格撤销。背压期间不得计为已发送，只有真实接受后的本笔才向 RXRSP/RXDAT 返回开放历史资格。'
    observation: '连续记录 TXREQ valid、ready、完整字段以及后续 RXRSP 后果和 RXDAT ready，按 UID 与 attempt 对账。'
    timing: 'N^- 双高在 N 沿记一次接受，N^+ 待发资格撤销；入口接受同沿的返回不因 N^+ 新发送记录而取得资格，首次返回最早从下一沿开始。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L155+L221-L223'
    basis: inferred
    next_action: '父级确认 TXREQ ready 语义、最早合法返回沿和重发次数规则，并核对单次与重发发送记录。'
  - id: MMIO-RXRSP-GATE
    precondition: '本笔 TXREQ 已被目标接受且至少欠完成、DBID 或读回执之一；RXRSP 为 valid-only，另从待发 TXREQ 的同一沿构造早送对照。'
    statement: '只有 reset 为低、既有发送记录已成立、io_chi_rx_rsp_valid=1 且至少一个响应等待未满足时，当前沿的 RXRSP 才进入本层解码。门关闭、valid=0 或未命中动作码不产生由 RXRSP 引起的等待、错误、信用或响应改写；独立的 io_pCrd_grant 仍按 MMIO-CREDIT-WAIT 更新信用状态。'
    observation: '比较 RXRSP valid/opcode 与投递前后的 io_waitOnReadReceipt、TXDAT valid、io_pCrd_query_valid、响应字段和 io_req_ready，并用补送合格返回作正对照。'
    timing: 'N^- 的既有发送记录和等待状态决定 N 沿是否采样；同沿 TXREQ 双高不能给 RXRSP 提前开资格，作用在 N^+ 可见。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L144-L151+L202+L208-L235'
    basis: inferred
    next_action: '父级确认 RXRSP 返回归属、重复限制和最早合法拍；因端口无 ready 或接纳脉冲，叶级仅能观察后果。'
  - id: MMIO-RXRSP-DECODE
    precondition: 'MMIO-RXRSP-GATE 成立，按已建立写/读义务投递合法候选码；并发与重复顺序待父级合同确认。'
    statement: '0x4/0x5 满足写完成，0x5/0x6/0xE 满足 DBID，0x5 同时满足两者；0x8 满足读回执，0x3 进入 RetryAck 路径。完成型返回的 respErr 为 2 或 3 时置 denied；DBID 类返回记录 srcID、dbID、traceTag，RetryAck 记录 srcID、pCrdType。'
    observation: '用只有完成、只有 DBID、0x5 合并、读回执、RetryAck 的对照观察 TXDAT 资格、响应呈现、读等待、查询键和释放。'
    timing: '合格返回在 N 沿采样，所有状态后果在 N^+ 可见；读回执与 RXDAT、响应呈现及上游消费是独立义务，可按不同沿结算。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L145-L151+L225-L231+L249-L259+L297-L299+L436'
    basis: inferred
    next_action: '协议负责人确认当前返回 opcode、respErr 和拍序政策，父级确认这些返回码在本实例中的可达性和归属。'
  - id: MMIO-RXRSP-REWRITE
    precondition: '诊断前态中本笔 TXREQ 已接受且整体响应门仍打开，已有阻塞的 TXDAT 或已呈现但未消费的上游响应；合法重复和跨类返回规则待父级确认。'
    statement: '在整体门仍打开时，0x5/0x6/0xE 会覆盖 TXDAT 使用的 srcID、dbID、traceTag，0x3 会覆盖共享 srcID 与信用键并改变重发资格，完成型返回还可更新已呈现读响应的 denied。门关闭、valid=0 或没有相应动作时不发生由 RXRSP 引起的改写；独立的 io_pCrd_grant 仍按信用条款改变可用信用。'
    observation: '在返回投递沿前后比较 TXDAT tgtID/txnID/traceTag、查询键、重发资格和响应 denied，其余未改写字段保持按同一快照核对。'
    timing: '旧公开载荷在 N 沿前可见，新元数据或错误状态在 N^+ 可见；用完成/回执已收而门关闭的样本作为禁止改写对照。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L144-L151+L202+L225-L231+L249-L259+L297-L299+L383-L391'
    basis: inferred
    next_action: '父级与协议负责人确认重复、错归属和跨类返回是否允许；允许前该改写路径只作实现诊断，不取得正常域信用。'
  - id: MMIO-CREDIT-WAIT
    precondition: '本笔 TXREQ 已接受且整体 RXRSP 门仍打开，在上升沿投递 RetryAck 0x3，并可分别安排同沿、延后、缺失或早到的 io_pCrd_grant。'
    statement: '合格 RetryAck 使待发记录撤销、allowRetry 清零并记录 srcID/pCrdType；若同一沿 grant 为低，则沿后 query_valid=1、query 键为所存键且 TXREQ 不得重发。若 RetryAck 同沿已有 grant，则沿后直接保留信用、query 可从不有效；RetryAck 前已结束的 grant 不累积。'
    observation: '逐沿比较 io_chi_rx_rsp_valid/opcode、io_pCrd_grant、io_pCrd_query_valid、pCrdType/srcID、TXREQ valid 和读等待电平。'
    timing: 'N^- 的 RetryAck 资格与 grant 值共同决定 N 沿结果，N^+ 才改变查询、重发和等待；边沿前提高 grant 不组合撤销已有查询。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L150-L151+L155+L221-L232+L249-L256+L431-L436'
    basis: inferred
    next_action: '父级确认 grant 匹配、同沿授予、早到和未授予的合法时序，并为多事务信用归属提供集成观察。'
  - id: MMIO-CREDIT-REISSUE
    precondition: '同一 UID 已发送首发、完成合格 RetryAck 且采样到 grant，当前待发记录撤销并具备重发资格；io_id 固定，TXREQ 可背压。'
    statement: '信用满足后同一记录重新呈现 TXREQ，addr、size、读分类、opcode 和属性保持原笔值；allowRetry=0、pCrdType 取 RetryAck 所存键，txnID 仍取实时 io_id。重发接受后恢复该笔读路径等待，不建立新入口 UID。'
    observation: '比较首发与重发的全部 TXREQ 字段、两个实际握手沿、读等待/RXDAT ready，以及后续响应和释放。'
    timing: 'grant 生效沿后 TXREQ valid 才可上升，最早下一沿握手；握手使待发记录撤销并恢复本笔返回资格。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L155+L221-L234+L249-L256+L378-L388+L432-L436'
    basis: inferred
    next_action: '父级确认重发身份、字段政策和允许重试次数，验证同笔首发/重发与下一笔首发可区分。'
  - id: MMIO-TXDAT-ACCEPT
    precondition: '候选写已接受入口并完成至少一次 TXREQ 接受，目标可背压 TXDAT；按返回码投递 DBID 类响应，并另用纯完成响应作对照。'
    statement: '写入口后本笔数据待发且 DBID 未满足；只有在既有写路径尚未发送数据并已记录 DBID 时才呈现 TXDAT valid。纯完成不能解锁 TXDAT；真实 TXDAT 双高只结算一次写数据义务并撤销该 valid。'
    observation: '逐沿记录 RXRSP 投递、TXDAT valid/ready、响应 valid 和入口 ready，用完成与 DBID 分离顺序区分两个前置。'
    timing: 'DBID 在 N 沿采样后，TXDAT 最早于 N^+ 呈现并可于后续沿接受；若已有 DBID，纯完成和 TXDAT 可在同一沿分别结算。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L158-L162+L223-L227+L389'
    basis: inferred
    next_action: '父级确认 DBID 去重、纯完成与写数据并发的合法拍序；背压期间由稳定输入合同约束字段保持。'
  - id: MMIO-TXDAT-LANE
    precondition: '候选写已获 DBID 且尚未发送，入口 data、mask、address[5:3] 和 corrupt 可由测试驱动；正常编码、零 mask 与 corrupt 的合法域仍待合同确认。'
    statement: 'lane=address[4:3]；8 位 mask 映射到 be 的 8*lane 起始位，其余 be 为 0；req_data 的每个字节仅在该 be 位为 1 时写入对应 256 位 lane，其余输出字节为 0。每字节 dataCheck 为 ~^byte；tgtID=srcID、txnID=dbID、traceTag=最近 DBID 返回，ccID=address[5:4]、dataID={address[5],0}、respErr={corrupt,0}、poison 四位复制 corrupt。'
    observation: '在 TXDAT 有效和真实握手沿比较全部 be、256 位 data、32 位 dataCheck、poison 与其余字段；使用四 lane 非对称字节、稀疏/零 mask 和 corrupt 对照。'
    timing: 'DBID 解锁后的 N^+ 起字段由锁存请求和已记录元数据组合给出；无新的元数据改写时按实际 TXDAT 双高沿结算一次。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L158-L201+L249-L254+L297-L299+L389-L431'
    basis: inferred
    next_action: '协议和上游负责人提供字节序、lane、BE、校验、poison、corrupt 及零 mask 的独立条款与合法样本。'
  - id: MMIO-RXDAT-ACCEPT
    precondition: '候选读已接受入口，并按首发或重发路径完成 TXREQ 接受；环境随后驱动 RXDAT，另在 TXREQ 尚未接受的同沿或之前作早到对照。'
    statement: 'io_chi_rx_dat_ready 仅在本笔 TXREQ 已有接受记录且尚未接收数据时为 1；ready && valid 的上升沿接收整拍 256 位数据并撤销后续 ready。TXREQ 同沿接受不能提前给该沿 RXDAT 资格；读回执是独立义务。'
    observation: '记录 TXREQ 握手、RXDAT valid/ready、读等待、上游响应呈现和消费，用早到、合法接受与已收后重复有效作对照。'
    timing: 'N^- 双高在 N 沿接收数据，N^+ 撤销 RXDAT ready 并可解锁读响应；TXREQ 接受沿的 RXDAT ready 仍为 0。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L143+L202-L203+L228+L247-L248'
    basis: inferred
    next_action: '父级确认 RXDAT 返回归属、最早合法拍及 ready=0 时生产者保持义务。'
  - id: MMIO-RXDAT-LANE
    precondition: '候选读已完成 TXREQ 接受，实际发送一拍的四个 64 位 lane 具有可区分字节且错误条件受控；地址由入口锁存。'
    statement: '本层保存整拍 256 位数据，上游响应只按锁存 address[4:3] 选择 64 位 lane：0 取 bits[63:0]，1 取 bits[127:64]，2 取 bits[191:128]，3 取 bits[255:192]。选择不读取实时入口字段，也不在 RXDAT 接收同沿组合直通。'
    observation: '比较实际 RXDAT 握手快照、随后有效响应的 data、size、source 和消费沿；用四个不同 lane 和全拍好校验区分地址映射。'
    timing: 'RXDAT 在 N 沿接收后，N^+ 才可呈现对应响应；在后续响应有效窗口按消费者握手比较。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L158-L161+L247-L248+L372-L376'
    basis: inferred
    next_action: '协议负责人确认地址单位、lane 字节序和消费者所需读回宽度；其余 192 位缺直接公开路径，需父级或额外观察证据关闭。'
  - id: MMIO-RX-ERRORS
    precondition: '新入口已清错误历史，随后构造已接受读的 RXDAT 或写完成 RSP；以单一错误来源、干净对照及跨沿/同沿组合隔离规则。'
    statement: '完成型 RXRSP respErr=2/3 置 denied；RXDAT respErr=3 置 denied，RXDAT respErr=2/3、任一字节 dataCheck 与 ~^byte 不匹配或任一 poison 位为 1 置 corrupt。denied/corrupt 跨返回黏滞，下一次入口接受清零。完成 RSP 与 RXDAT 同沿时完成 RSP 分支优先决定 denied，RXDAT 仍可置 corrupt；RSP 错误不置 corrupt，非读响应 corrupt 固定为 0。'
    observation: '在有效上游响应的 N^- 快照比较 denied、corrupt、data，并用单一 Err、单字节校验翻转、单位 poison、未选 lane 翻转和同沿竞争做区分。'
    timing: 'RXRSP 资格与 RXDAT 双高分别在 N 沿更新状态，结果在 N^+ 可见；若响应同沿被消费，消费比较使用更新前的 N^- 载荷，更新后的无效字段不作新消费。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L237+L257-L298+L371-L377'
    basis: inferred
    next_action: '协议和上游负责人确认 Err 0-3、parity、poison、同沿优先、合法并发及错误消费政策，并给出独立公式和向量。'
  - id: MMIO-UPSTREAM-PRESENT
    precondition: '存在未消费的候选读、写或非读诊断记录；读可已收数据但仍欠回执，写可分别只欠完成、只欠 TXDAT，或同时欠 DBID 与 TXDAT，上游 ready 可独立背压。'
    statement: '读响应由已收 RXDAT 激活，不要求读回执先到；写响应要求完成、DBID 与 TXDAT 接受三项齐全；非读诊断在保留初始响应状态时可于入口后呈现。输出 opcode 对读为 1、其余为 0，size/source 取锁存值，denied 取错误状态；corrupt 仅对读有效，读 data 为所选 lane，非读 data 为旧存储按 lane 选择的结果。'
    observation: '监视 io_resp_valid 与全部有效字段，并按可达欠项历史区分读、写和诊断路径；对非读 data 记录实际值但不把旧存储当清零要求。'
    timing: '最后一项前置在 N 沿满足后，io_resp_valid 在 N^+ 才可上升；即使 ready 已高，也不能在激活同沿消费。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L124+L156-L157+L224-L230+L367-L377'
    basis: inferred
    next_action: '上游负责人确认响应编码、非读 data 适用性和错误消费语义；协议方确认读写呈现前提。'
  - id: MMIO-UPSTREAM-CONSUME
    precondition: '候选响应已呈现并保持 io_resp_valid=1，上游通过 io_resp_ready 施加背压后再解除；约束窗口内不发生会改写有效载荷的重复或跨类返回。'
    statement: 'io_resp_ready=0 时消费者未接受，本层保持响应呈现；只有 N^- 的 valid && ready 才消费一次结果并使沿后 valid 撤销。读回执可以早于、同于或晚于响应消费，消费不替代回执；已消费但尚欠回执时不再次呈现同一响应。'
    observation: '在阻塞和消费沿前逐字段比较响应，记录唯一消费沿，并在消费后观察 io_resp_valid、io_waitOnReadReceipt 与 io_req_ready。'
    timing: 'N^- 双高在 N 沿记唯一消费，N^+ 响应呈现撤销；与消费同沿的 RXRSP 事件独立按 N^- 资格更新，二者分别记账。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L156-L157+L224+L367-L377'
    basis: inferred
    next_action: '上游负责人确认响应阻塞保持和消费规则，父级确认正常窗口内无改写有效载荷的冲突返回。'
  - id: MMIO-RELEASE
    precondition: '读或写记录在途，按候选路径交付全部返回和必要握手，同时保持第二笔不同请求等待入口；另取读回执与消费同沿或晚于消费的历史。'
    statement: '仅当既有 TXREQ 已接受、写数据已发送或读数据已接收、上游响应已消费、完成/DBID/回执等适用义务全部满足且信用可用时，io_req_ready 恢复。最后义务与下一笔入口有效同沿时，本层不得同沿释放并接受下一笔；释放后 io_isRead 保留上一笔分类直到新入口接受。'
    observation: '记录最后义务沿、io_req_ready、响应 valid、读等待、io_isRead 和第二笔真实入口双高；分别核对消费与释放时间。'
    timing: '最后一项在 N 沿满足后，io_req_ready 于 N^+ 回升，第二笔最早在后续上升沿接受。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L124+L152-L157+L221-L230+L366-L368+L433-L437'
    basis: inferred
    next_action: '上游和父级确认下一笔准入、顺序及进展约束；有限测试窗口只核对本层清结，不证明系统公平性。'
  - id: MMIO-RESET-LOCAL
    precondition: '从空闲、TXREQ/TXDAT 阻塞、信用等待、欠读回执或响应阻塞等公开可构造历史断言 reset；另在复位稳定期给 io_req_valid 作资格边界对照。'
    statement: '高有效异步复位使控制状态进入初始图像：io_req_ready=1，而 io_resp_valid、TXREQ/TXDAT valid、RXDAT ready、query_valid、io_waitOnReadReceipt 与 io_isRead 均为 0，并将 allowRetry 恢复为 1。请求载荷、rdata、返回元数据与错误寄存器不被统一清零；复位期入口双高不建立事务，释放后新事务从首发规则重新开始。'
    observation: '在异步断言后的稳定时点及复位期时钟沿比较全部公开资格信号；释放后用不同载荷的新事务观察恢复，且不把无效载荷的旧值作为复位期望。'
    timing: 'reset 断言后控制输出异步进入复位图像；reset 高时控制更新优先于正常沿，即使非控制寄存器在时钟沿变化也不建立事务；释放后首个非复位接受沿建立新 UID。'
    source: 'inputs/rtl/MMIOBridgeEntry.sv#L208-L235+L238-L299+L349-L360+L366-L437'
    basis: inferred
    next_action: '构建后核验实际初始化宏和原生复位行为；跨层取消、旧返回隔离及已外发副作用由 MMIO-RESET-ISOLATION 承接。'
  - id: MMIO-LEGAL-INPUT
    precondition: '上游 producer 向空闲条目提供读、写、保留码或等待中的请求，样本必须由其当前合法编码规则生成。'
    statement: '需独立确定适用 opcode、size 单位及范围、地址对齐与跨界约束、source 分配、MM/NC 组合、mask、corrupt、保留码处置以及 valid/payload 的等待保持规则；这些规则不能由当前端口位宽或 RTL 分支反推。'
    observation: '比较 producer 实际输出与入口完整快照，并沿 TXREQ、TXDAT 和响应确认合法域内字段未丢失或误分类。'
    timing: 'setup/hold、阻塞保持和最早接受沿由上游合同规定，并与非复位入口双高历史绑定。'
    source: 'pending-owner-confirmation'
    basis: open
    next_action: '上游与设计负责人提供当前基线适用的独立接口合同和可审计样本；确认前保留 open。'
  - id: MMIO-PARENT-RETURN
    precondition: '当前父实例拥有已发出的一笔或多笔事务，或正在向本层投递 RXRSP/RXDAT；以前级真实身份和拍序构造历史。'
    statement: '系统必须说明返回身份匹配、路由、重复和早到处置、允许并发及 RXDAT 在 ready=0 时的保持承诺；当前公开切点没有返回 txnID、RXRSP ready 或接纳脉冲，不能在本层证明返回属于哪笔事务。'
    observation: '父级按事务对账完整返回身份、条目选择和投递沿；叶级记录 RXDAT 等待/接受快照及 RXRSP 后公开后果，但不把后果推断成接纳次数。'
    timing: '需确认最早合法返回沿、完成/DBID/TXDAT、读回执/RXDAT/消费的允许拍序以及重复返回窗口。'
    source: 'pending-owner-confirmation'
    basis: open
    next_action: '父级与对端负责人提供真实接线、合法返回域、匹配去重规则及生产者保持证据；关闭前保持 open。'
  - id: MMIO-PARENT-CREDIT-ID
    precondition: '父级实际分配发送身份，并在 RetryAck 后仲裁或转发信用；以真实多事务 ID 与匹配/不匹配信用来源构造历史。'
    statement: '需确认完整发送身份宽度、分配和保持规则及父级重拼接，以及信用按 pCrdType/srcID 路由给原事务的规则。当前叶块仅输出 1 位实时 io_id 的零扩展 txnID、11+4 位查询键和接收无键 1 位 grant，无法独立证明归属。'
    observation: '在父级比较 ID 分配、TXREQ 完整身份、阻塞/重发稳定窗、信用查询键、grant 路由与重发沿。'
    timing: '待确认 ID 保持窗口、grant 与 RetryAck 同沿是否合法，以及信用授予的最早拍。'
    source: 'pending-owner-confirmation'
    basis: open
    next_action: '父级仲裁与 ID 分配负责人提交实际连接、完整字段、路由规则和集成观察；关闭前保持 open。'
  - id: MMIO-PROTOCOL-FIELDS
    precondition: '上游、父级和目标采用当前基线的真实协议配置，能够在独立生产者合同下构造正常、错误和边界向量。'
    statement: '需独立确认请求/响应/数据完整 flit 语义、目标属性、有效与无语义字段、lane/BE、dataCheck/poison、错误规则、非读 data 及上游消费精度。当前切点只导出 64 个端口，未导出字段由父级补齐或裁剪，不能以端口现状替代需求。'
    observation: '逐字段比较叶块全部公开字段与真实上下游完整 flit，核对上游实际读取的 data/denied/corrupt 精度及未导出字段的承接路径。'
    timing: '需确认各有效窗口、采样沿、异常优先级、同沿冲突和已呈现字段是否允许改写。'
    source: 'pending-owner-confirmation'
    basis: open
    next_action: '协议与设计负责人提供当前版本、独立条款、完整字段清单及父级补齐/裁剪证据；关闭前保持 open。'
  - id: MMIO-PARENT-PROGRESS
    precondition: '合法事务在途，存在目标或上游背压、欠信用或欠返回，并由父级和对端提供其合同允许的前进条件。'
    statement: '需独立规定多条目仲裁、顺序、调度、信用给予、返回和消费的公平性或时限；本层只记录局部已接受、欠项、消费与重新可用，没有公开 release 或超时输出。'
    observation: '联合父级选择、TXREQ/TXDAT/RXDAT、返回与上游消费，按事务核对系统进展；叶级等待电平只作局部佐证。'
    timing: '系统端到端延迟、服务上限和无限等待处置由独立合同确认，有限测试窗口不能证明无饥饿。'
    source: 'pending-owner-confirmation'
    basis: open
    next_action: '父级与对端负责人提供调度、公平性或时限合同及集成时间线；关闭前保持 open。'
  - id: MMIO-RESET-ISOLATION
    precondition: '复位前已有事务被外部目标或消费者接受，且旧 flit、信用或未消费副作用可能仍在途；复位后接收不同身份的新事务。'
    statement: '系统必须定义在途事务终态、已对外接受且不可撤回的副作用、旧返回/信用隔离方式及最早安全的新事务沿。当前公开切点无 epoch、取消确认、返回身份或外部提交状态，不能仅凭叶块资格撤销证明隔离。'
    observation: '父级与对端按世代核对旧 TXREQ/TXDAT 交付、外部副作用、旧返回和信用归宿，以及新事务的发送、消费与完成；叶级资格和新事务恢复作为局部佐证。'
    timing: '需确认复位断言/释放、静默或排空区间、旧返回丢弃/重路由边界和最早安全新接受沿。'
    source: 'pending-owner-confirmation'
    basis: open
    next_action: '设计与集成负责人提供复位、取消、外部提交及世代隔离合同，并提交跨层逐事务证据；关闭前保持 open。'
checkpoints:
  - id: C-ENTRY
    requirement: MMIO-ENTRY-ACCEPT
    stimulus: '复位释放后先给空闲无 valid，再接受异载荷写 A 并背压 TXREQ，同时持续驱动第二笔读 B；另取读 A、写 B。'
    observation: '记录入口双高、io_isRead、TXREQ/TXDAT/RXDAT、响应与 B 的真实接受沿。'
    comparison: '按入口账本比较 A 的锁存字段与分类，确认 B 在 A 清结前未被接受且不能覆盖 A；最终两笔分别清账。'
  - id: C-ENTRY-DIAG
    requirement: MMIO-ENTRY-DIAG
    stimulus: '空闲接受 0xF，背压 TXREQ 并分别先消费响应或先接受 TXREQ；以同载荷 0x1 作对照。'
    observation: '同时记录 TXREQ、上游响应、TXDAT、RXDAT ready 与 io_req_ready。'
    comparison: '诊断码允许 TXREQ 与响应并行且无 TXDAT；两者都完成前不得释放，0x1 不得提前响应。'
  - id: C-TXREQ-FIELDS
    requirement: MMIO-TXREQ-FIELDS
    stimulus: '首发背压时改变入口实时载荷，固定 io_id 取 0/1，并覆盖 MM/NC 四组合及 size 0/3；另作 io_id 翻转诊断。'
    observation: '比较 TXREQ 有效窗口和接受沿全部公开字段，并区分实时入口载荷与实时 io_id。'
    comparison: '按输入账本计算 opcode、size、addr、order、device、ewa、allowRetry、pCrdType 与零扩展 txnID；翻转入口载荷不得污染锁存字段。'
  - id: C-TXREQ-EDGE
    requirement: MMIO-TXREQ-ACCEPT
    stimulus: '分别背压、解除首发，并经 RetryAck/grant 构造同笔重发；另在首次接受同沿早送 RXRSP。'
    observation: '逐沿记录 TXREQ valid/ready、返回投递、RXDAT ready 与读等待。'
    comparison: '只有双高计一次发送；早送返回不得获得资格，接受后下一沿起才可作用于本笔。'
  - id: C-RSP-GATE
    requirement: MMIO-RXRSP-GATE
    stimulus: '构造已发欠回执读与欠完成/DBID 写，固定 io_pCrd_grant=0，分别送 valid=0、有资格但未命中码、合格码及门关闭后的返回；另在待发 TXREQ 同沿早送。'
    observation: '比较返回沿前后 io_waitOnReadReceipt、TXDAT valid、query、响应字段与入口 ready。'
    comparison: '在固定 grant=0 的对照中，仅有效、门开且已有发送记录的动作改变后果；无资格、valid=0 与关门样本不得产生由 RXRSP 引起的状态改写，并用补送合格码作正对照。'
  - id: C-RSP-WRITE
    requirement: MMIO-RXRSP-DECODE
    stimulus: '已发写分别投递 0x4、0x6、0xE、0x5 及另一种 DBID 码，覆盖完成/DBID 分离和合并。'
    observation: '比较 TXDAT valid 与路由字段、响应 valid 和后续实际 TXDAT 握手。'
    comparison: '仅 0x5 同时满足完成和 DBID；只有完成不呈现，只有 DBID 不解锁响应，最终交付并消费一次。'
  - id: C-RSP-RECEIPT
    requirement: MMIO-RXRSP-DECODE
    stimulus: '已发读令 0x8 回执先于、同于或晚于 RXDAT 和响应消费，并覆盖响应阻塞。'
    observation: '记录回执投递、RXDAT 双高、读等待、响应 valid/ready 与入口 ready。'
    comparison: '0x8 只清读回执义务；数据与消费分别按真实双高计一次，任一项缺失均不得释放。'
  - id: C-RSP-REWRITE
    requirement: MMIO-RXRSP-REWRITE
    stimulus: '在门开与门关条件下，固定 io_pCrd_grant=0，对阻塞 TXDAT 送另一 DBID 类返回和 RetryAck，对已呈现读送完成 Err2；再用门关样本作禁止改写对照。'
    observation: '比较投递沿前后 TXDAT tgtID/txnID/traceTag、查询键、重发资格与响应 denied。'
    comparison: '门开时 DBID 改写三项路由、RetryAck 改写共享 srcID/信用并改变重发、完成型 RSP 可改 denied；固定 grant=0 时门关样本不得产生由 RXRSP 引起的改写，独立 grant 另按信用条款核对。'
  - id: C-CREDIT-WAIT
    requirement: MMIO-CREDIT-WAIT
    stimulus: '已发事务投递 RetryAck，分别安排 grant 同沿、延后、缺失及 RetryAck 前已结束的早到脉冲。'
    observation: '逐沿比较 grant、query_valid、完整查询键、TXREQ valid 和读等待。'
    comparison: '无 grant 时等待键保持且禁止重发；同沿 grant 可直接保留信用且 query 可不出现；早到脉冲不得累积。'
  - id: C-REISSUE
    requirement: MMIO-CREDIT-REISSUE
    stimulus: '已发读取得信用后背压重发，同时保持不同载荷的下一笔 B 等待；并比较下一笔恢复首发字段。'
    observation: '记录首发和重发 TXREQ 的全部字段与握手沿、读等待/RXDAT ready 及 B 的接受。'
    comparison: '同 UID 重发保持请求字段，仅 allowRetry 与 pCrdType 按信用历史变化；不得消费新入口，清结后才接受 B。'
  - id: C-TXDAT-EDGE
    requirement: MMIO-TXDAT-ACCEPT
    stimulus: '已发写分别安排 TXDAT ready 早高/晚高，并使完成与 DBID 分离或合并；另在已有 DBID 时安排完成与 TXDAT 接受先、同、后。'
    observation: '逐沿记录 RXRSP、TXDAT valid/ready、响应 valid 与入口 ready。'
    comparison: 'DBID 前不得呈现；只有真实 TXDAT 双高清数据义务，完成与数据可独立结算，三项齐备后才呈现响应。'
  - id: C-TXDAT-BYTES
    requirement: MMIO-TXDAT-LANE
    stimulus: '候选写覆盖四 lane、稀疏/全/零 mask、address[5:3] 组合、size、两写 opcode 与 corrupt 边值，使用非对称字节数据。'
    observation: '比较有效和握手沿的完整 be、256 位 data、32 位 dataCheck、poison 及路由/控制字段。'
    comparison: '按输入字节数组独立计算 lane 放置、屏蔽、逐字节偶校验、metadata 与错误字段；错误 lane、字节序、校验或零 mask 规则应被区分。'
  - id: C-RXDAT-EDGE
    requirement: MMIO-RXDAT-ACCEPT
    stimulus: '在 TXREQ 待发同沿或之前送早到 RXDAT，TXREQ 接受后送合法数据，再在已接收后重复送 valid。'
    observation: '逐沿比较 TXREQ 握手、RXDAT valid/ready、读等待、响应呈现和消费。'
    comparison: 'TXREQ 接受同沿 ready 仍低；仅合法后续双高接收一次，已收后 ready 保持低且不重复呈现。'
  - id: C-RXDAT-LANE
    requirement: MMIO-RXDAT-LANE
    stimulus: '四次读分别使用 address[4:3]=0..3，发送四 lane 字节模式互异且校验正确的一拍数据。'
    observation: '记录 RXDAT 握手整拍，并在有效响应消费沿比较 data、size、source。'
    comparison: '按锁存地址从输入 256 位字节数组独立选取对应 8 字节，与上游 data 比较；同时确认其余字段保持。'
  - id: C-RX-ERROR-SOURCES
    requirement: MMIO-RX-ERRORS
    stimulus: '从清洁前态分别注入 RSP Err2/3、DAT Err2/3、单字节 dataCheck 翻转、未选 lane 校验翻转和单 poison 位。'
    observation: '比较有效响应的 denied、corrupt、data，并用随后干净事务检查错误清零。'
    comparison: '按独立错误真值表逐位核对；RSP Err2/3 置 denied，DAT Err2/3 置 corrupt，DAT Err3 另置 denied，任意整拍校验或 poison 置 corrupt。'
  - id: C-RX-ERROR-PRIORITY
    requirement: MMIO-RX-ERRORS
    stimulus: '同一沿组合完成型 RSP 与 RXDAT 的不同错误，并构造先错误后干净、先 RSP 后 DAT、响应阻塞时更新等分沿历史。'
    observation: '记录每个合格返回/数据沿及后续有效响应快照。'
    comparison: '同沿完成 RSP 分支优先决定 denied 而 RXDAT 仍可置 corrupt；错误跨沿黏滞，新入口清零，已消费结果不因后续更新重复呈现。'
  - id: C-PRESENT
    requirement: MMIO-UPSTREAM-PRESENT
    stimulus: '构造读已收数据但欠回执、写只欠完成、写只欠 TXDAT、写同时欠 DBID 与 TXDAT，以及非读诊断入口。'
    observation: '逐沿记录各义务事件、N^+ io_resp_valid 和完整有效字段。'
    comparison: '读在数据后即可呈现，写在完成/DBID/TXDAT 三项齐备后呈现；opcode、size、source、denied、corrupt 与 data 按路径和独立输入计算。'
  - id: C-CONSUME
    requirement: MMIO-UPSTREAM-CONSUME
    stimulus: '读写响应呈现后背压多沿再解除 ready；读覆盖回执先、同、后到达，并检查消费后仍欠回执。'
    observation: '比较阻塞期有效字段、消费沿 N^- 载荷、N^+ valid 与后续入口 ready。'
    comparison: '阻塞不扣消费义务；只有一次双高消费，沿后撤销响应，欠回执期间不得再次呈现。'
  - id: C-RELEASE
    requirement: MMIO-RELEASE
    stimulus: 'A 读分别令回执早于、同于、晚于消费，并持续驱动异载荷 B；另取完整写及 A 写 B 读组合。'
    observation: '记录 A 各义务、最后义务沿、ready、io_isRead、响应 valid 与 B 的真实入口双高。'
    comparison: '仅最后义务后的 N^+ 恢复 ready，同沿不能接受 B；释放后 isRead 保留 A 分类，B 接受时才更新。'
  - id: C-RESET-LOCAL
    requirement: MMIO-RESET-LOCAL
    stimulus: '从空闲、TXREQ 阻塞、TXDAT 阻塞、信用等待、欠回执、响应阻塞和写欠项等历史异步复位；另在复位期给入口 valid。'
    observation: '比较异步稳定后的全部公开资格信号、复位期时钟沿及释放后新事务的首发/完成。'
    comparison: '复位图像必须为 ready=1 且其余控制资格和 isRead 为 0；复位期双高不入账，释放后新事务正常但无效旧载荷不作清零判据，且其首发 TXREQ 必须显示 allowRetry=1、pCrdType=0。'
  - id: C-LEGAL-INPUT
    requirement: MMIO-LEGAL-INPUT
    stimulus: '待上游提供可审计的 opcode、size、地址、source、MM/NC、mask、corrupt、保留码与等待保持样本。'
    observation: '比较 producer 输出、入口完整快照和后续字段传递。'
    comparison: '依据独立合同判定合法域；当前缺合同，保持 open，不以 RTL 行为替代合法性。'
  - id: C-PARENT-RETURN
    requirement: MMIO-PARENT-RETURN
    stimulus: '父级用真实 A/B 构造正确、重复、错归属、最早拍与允许的 RXDAT 等待历史。'
    observation: '父级对账完整返回身份和投递沿；叶级记录 RXDAT 等待/接受及 RXRSP 后果。'
    comparison: '按父级匹配规则逐事务核对归属、去重和保持；缺父级证据时保持 open。'
  - id: C-PARENT-CREDIT-ID
    requirement: MMIO-PARENT-CREDIT-ID
    stimulus: '父级用不同有效身份与信用键构造匹配、单键不匹配和重发历史。'
    observation: '比较完整 TXREQ 身份、ID 稳定窗、仲裁键、grant 路由和重发沿。'
    comparison: '与集成合同逐事务对账；当前叶级 1 位 grant 与实时 io_id 不足以关闭归属义务。'
  - id: C-PROTOCOL-FIELDS
    requirement: MMIO-PROTOCOL-FIELDS
    stimulus: '协议方提供当前版本允许的正常、错误、边界和无语义字段向量。'
    observation: '比较完整上下游 flit、叶切点全部公开字段及消费者实际读取精度。'
    comparison: '依据独立协议条款确认编码、补齐/裁剪和错误语义；缺条款或字段观察时保持 open。'
  - id: C-PARENT-PROGRESS
    requirement: MMIO-PARENT-PROGRESS
    stimulus: '父级在合同允许的背压、信用和返回条件下构造双事务竞争与恢复。'
    observation: '联合父级仲裁、各级握手、授信与消费时间线，叶级等待作局部佐证。'
    comparison: '按公平性或时限合同逐事务完成；受控有限窗口不能关闭系统无饥饿义务。'
  - id: C-RESET-ISOLATION
    requirement: MMIO-RESET-ISOLATION
    stimulus: '在 A 已外发且旧 flit/信用在途时复位，再以不同身份 B 恢复，并覆盖外部已接受写副作用。'
    observation: '父级与对端记录旧/新世代 flit、返回、信用、外部提交和新事务完成，叶级记录资格。'
    comparison: '按独立复位和集成合同逐世代去重清账；仅新 B 成功不能证明旧副作用和返回已隔离。'
```

## 结构化合同判读与阶段边界

当前唯一 `kind: design` 块登记 8 个行为族、24 条要求和 26 个检查点。按 `basis` 统计为 18 条 `inferred`、6 条 `open`、0 条 `confirmed`。原因不是遗漏，而是 `UTProject(action="inspect")` 当前返回 `documents={}`；RTL、历史规格和本文件都不能作为行为正确性的独立来源。`inferred` 要求可用于构造候选预期、正反对照和诊断样本，但在独立合同到达前不得标记为已确认正确性；`open` 要求必须在当前残余中持续保留。

| 行为族 | 当前依据 | 当前 RTL 锚点 | 本轮核对重点与边界 |
| --- | --- | --- | --- |
| `G-INGRESS` | 2 `inferred`、1 `open` | L124-157、L203-248、L366-370、L433-437 | `opcode=0x4` 为读、`0x0/0x1` 为写，其他码走非读诊断；入口只在非复位沿建立事务。合法 opcode/size/对齐/mask/保持仍为 open。 |
| `G-TXREQ` | 2 `inferred` | L155、L221-234、L378-388、L431-436 | 首发字段、实时 `io_id` 零扩展、属性转换、背压不计接受及发送后返回资格均与历史候选一致。 |
| `G-RETURN` | 3 `inferred`、1 `open` | L144-151、L202、L225-231、L249-259、L297-299 | RXRSP 为 valid-only 且受已有 TXREQ 与整体等待门控制；0x4/0x5、0x5/0x6/0xE、0x8、0x3 的分离与合并后果明确。返回归属和重复规则仍为 open。 |
| `G-CREDIT` | 2 `inferred`、1 `open` | L155、L221-234、L249-256、L378-388、L431-436 | RetryAck 清待发资格和 `allowRetry`；同沿 grant 优先、早到 grant 不累积；grant 后同笔重发。多事务 grant 归属仍为 open。 |
| `G-WRITE` | 2 `inferred`、1 `open` | L158-201、L223、L249-254、L297-299、L389-431 | DBID 解锁 TXDAT；`address[4:3]` 选 lane，mask 映射 BE，数据逐字节屏蔽，`dataCheck=~^byte`，`corrupt` 映射 `respErr/poison`。完整协议字段仍为 open。 |
| `G-READ` | 3 `inferred` | L143、L202-203、L228、L237、L247-298、L372-376 | RXDAT ready 需既有 TXREQ 接受且欠数据；整拍接收后按锁存 `address[4:3]` 选 64 位 lane；错误按来源、黏滞及同沿优先级归集。 |
| `G-RESULT` | 3 `inferred`、1 `open` | L124、L152-157、L221-230、L366-377、L433-437 | 读由 RXDAT、写由完成+DBID+TXDAT 解锁响应；消费与释放分开；最后义务后的下一沿才恢复 ready。系统公平性仍为 open。 |
| `G-RESET` | 1 `inferred`、1 `open` | L208-235、L238-299、L349-360、L366-437 | 高有效异步复位把控制资格恢复初始图像，将 `isRead` 清为 0 并把 `allowRetry` 恢复为 1；载荷和错误寄存器没有统一清零，复位期双高不入账。跨世代副作用隔离仍为 open。 |

`OPEN-CONTRACT` 对应 `MMIO-LEGAL-INPUT` 与 `MMIO-PROTOCOL-FIELDS`；`OPEN-INTEGRATION` 对应 `MMIO-PARENT-RETURN`、`MMIO-PARENT-CREDIT-ID`、`MMIO-PARENT-PROGRESS` 与 `MMIO-RESET-ISOLATION`。`OPEN-OLD-RTL-DIFF` 仍缺旧 RTL 原件，当前只完成当前基线逐项回查；`OPEN-VERIFICATION` 留给后续受管构建、运行、覆盖和归因阶段，本阶段不提前宣称任何动态通过。

后续检查点和测试实现必须遵守以下边界：

- 先在上升沿前冻结所有通道的 `N^-`，再冻结沿后 `N^+`；预期来自预定输入历史、本合同的 `inferred` 条款和独立正反对照，不能读取 DUT 输出后反推 expected。
- 仅把 `reset=0` 上升沿前的 `valid && ready` 记作事务性握手；RXRSP 无 ready，只能记录投递沿和公开后果；信用查询、读等待和 `io_isRead` 是电平，不伪造握手。
- 每个入口事务建立独立 UID，同一 UID 下的 TXREQ 首发/重发分别计 attempt；消费、发送、数据接收、返回后果和最终释放分别记账。
- 复位在沿间异步断言时直接核对公开控制图像；复位期入口双高不得建立 UID。非复位寄存器可能保留旧值，不要求无效载荷清零。
- 18 条 `inferred` 要求只有在场景具有合法前提、独立或明确标为 `uncertain` 的预期、实际逐字段比较和完整清账时才产生动态证据；6 条 `open` 要求不得因局部样本通过而关闭。
- 当前 26 个检查点均为计划，尚无本基线构建、仿真、测试或覆盖结果。任何后续真实 `FAIL`、`ERROR`、`XFAIL`、`XPASS`、`SKIP`、`UNCERTAIN` 与覆盖缺口都必须保留，不能用本文档替代运行证据。

## 3.4.2 来源、功能要求与检查点复核记录

本轮以 `UTProject(action="inspect")` 返回的 `document_mode=derive`、`documents={}` 和唯一 RTL 哈希 `e6e326...` 为盘点边界。工作区没有可作为逐物理行审阅对象的独立文本规格，因此按 `guide_doc/ut_stages.md` 不补造 line-map，只核对当前 RTL、8 个行为族、24 条要求和 26 个检查点的语义对应。逐项确认 24 条要求均且仅归属一个行为族，均至少有一个检查点；`MMIO-RXRSP-DECODE` 与 `MMIO-RX-ERRORS` 各由两个检查点分别覆盖不同独立承诺，其余要求各由一个检查点覆盖。每条要求的 precondition、statement、observation、timing 与 source 指向同一可观察行为，未以已有测试名或端口枚举反推功能全集。

本轮实际修正如下：

- 将复位后的 `allowRetry` 语义由“清除”修正为“恢复为 1”，与当前 RTL L218、L358 及 `isRead` 复位为 0 的 L219、L359 一致；同步修正正文时序摘要、`MMIO-RESET-LOCAL`、`C-RESET-LOCAL` 和 `G-RESET` 判读表。`allowRetry` 不是公开端口，故检查点要求在复位释放后的首个 TXREQ 上核对 `allowRetry=1`、`pCrdType=0`，而不是把内部寄存器直接当作可观察端口。
- 明确 RXRSP 门关闭、`valid=0` 或未命中动作码时只禁止由 RXRSP 引起的改写；独立的 `io_pCrd_grant` 仍按 RTL L229 更新信用状态。同步修正 `MMIO-RXRSP-GATE`、`MMIO-RXRSP-REWRITE`、`C-RSP-GATE` 与 `C-RSP-REWRITE`，并在无返回对照中固定 `io_pCrd_grant=0`，避免把独立信用输入造成的状态变化误判为 RXRSP 后果。

待确认项保持原边界：`MMIO-LEGAL-INPUT` 与 `MMIO-PROTOCOL-FIELDS` 缺独立合同，`MMIO-PARENT-RETURN`、`MMIO-PARENT-CREDIT-ID`、`MMIO-PARENT-PROGRESS` 与 `MMIO-RESET-ISOLATION` 缺父级/对端集成证据，因此仍为 18 条 `inferred`、6 条 `open`、0 条 `confirmed`。当前没有旧 RTL 原件，`OPEN-OLD-RTL-DIFF` 不关闭；本阶段也未执行构建、仿真或覆盖，`OPEN-VERIFICATION` 留待后续受管阶段。
