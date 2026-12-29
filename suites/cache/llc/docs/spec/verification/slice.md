# slice 验证规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `Slice_4` · [来源与回归证据](../../../manifest/slice.json)

核对目录、访存、响应与重放路径。先清零全部输入，异步复位用立即写入并在组合稳定后检查输出。保留独立的上游返回身份、数据和时序比较。上游源标识与请求目标的合同仍须设计侧确认。

使用 UCV 的原生构建，种子 1，单 worker，选择该 DUT 的全部测试。按物理行汇总原始行及分支计数，门槛 60%，保留分支与翻转原始统计。功能组按原有目标登记。未闭合项保留，资产验收不代表硬件签核。

### 本次 UCV 回归范围

本次保留前次交付摘要中的 86 个用例节点，当前完整选择共 89 个，包含环境自检。相对前次摘要增加 3 个节点，其中包括预置工程已有的增量。原始行命中 7730/12135（63.70%），未排除生成封装。功能覆盖率为 100.00%。用例统计为 68 PASS、21 FAIL。

当前失败节点中，21 个在旧摘要中也曾失败，0 个为本次新增失败节点。节点重叠不能证明根因相同。保留全部比较和反例，硬件归因待确认。逐例结果见来源清单的 `non_pass` 与 `incremental_review`。

定向场景各发起 16 个不同地址的请求。在下游背压下检查 ReadUnique 与 StashOnceShared 的地址和事务号，随后逆序供数。MakeUnique 检查阻塞期间的响应稳定性和解除背压后的事务号集合。显式复位结束剩余义务，这些场景不对复位前未完成的数据响应或 CompAck 作结论。

## 历史合同与证据范围（task-48）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 0. 文档状态、依据与当前阶段范围

- 阶段：`functional_specification_refine`（4-列出必测场景和边界情况）。本文件把 `ut_project/docs/spec/design/slice.md` 中的 7 个功能组（FG）、25 条功能点（FC）与 25 个检查点（CK）展开为可执行的 `scenarios` 与 `behavior_matrix`；本阶段不运行 DUT，不填写任何未执行的 PASS/FAIL。
- 资料模式：`derive`（`UTProject(action="inspect")` 返回 `document_mode = "derive"`、`documents = {}`、`document_paths = null`）。当前无 CHI E.b 协议文本、OpenLLC/Slice 微架构合同或 `Slice.scala` 源码；本文件引用的全部行为依据仍是 staged RTL 推断（`inferred`）或关键规则未定（`open`），不把任何要求冒充 `confirmed`。
- 期望来源口径：本层所有 expected/oracle 均为“独立事务台账 / 独立算术与缓存状态模型 / 独立 512-bit 数据历史 / 候选 opcode 动作表”等从接口语义推导的判据，不读取 DUT 内部层次作为答案；候选动作表与目录/复位语义仍标 `inferred`/`open`，需外部合同关闭。
- 实际结果位置：后续阶段的真实 run、nodeid、波形窗口与失败证据写入 `docs/reviews/` 或交付报告；写入 `docs/spec/` 会改变运行输入，因此本文件只保留 planned/gap/out-of-domain 的范围处置。
- 范围约定：`required_scenarios_and_gap_review = unchanged`。必测场景与检查点不得删减；`inferred`/`open` 要求、未观察义务（OBS-01..OBS-14）与缺资料项（O-1..O-7）保持为残余，不得因登记 gap 而宣称通过。

## 1. 行为划分、事务角色与来源映射

### 1.1 顶层端口与硬件事务角色

`slice`（top `Slice_4`）只有单时钟 `clock` 与异步高有效 `reset`。全部对外观察均来自下列端口；单元测试里的上游/下游代驱只实现其接口角色（valid/ready、响应与回执时序），不代表整机行为，也不以测试 API 名称代替信号。

| 接口角色 | DUT 端口（方向） | 事务语义与采样拍 | 本层观察边界 |
|---|---|---|---|
| 上游请求生产者 | `io_in_tx_req`（DUT 输入；`io_in_tx_req_ready` 为 DUT 输出） | `valid` 与 payload 在 `io_in_tx_req_ready=0` 时由生产者保持；仅在 `clock` 上升沿 `valid && ready` 记为一次受理（握手） | 受理身份、下游投影与后续结清；内部 8 项缓冲占用不可见 |
| 上游 snoop 响应者 | `io_in_tx_rsp`、`io_in_tx_dat`（DUT 输入，无 ready） | 每个 `valid` 拍都被采样（无背压）；`io_in_tx_rsp` 回执与 `io_in_tx_dat` 两拍数据由上游在有限时间内按 txnID 返回 | 仅观察其经后续响应/数据产生的效果；未匹配/满时静默忽略属域外 |
| 上游响应/数据接收者 | `io_in_rx_rsp`、`io_in_rx_dat`、`io_in_rx_snp`（DUT 输出；各自 ready 为 DUT 输入） | 每个通道仅在 `clock` 上升沿 `valid && ready` 记为一次传输；`valid=1 && ready=0` 时 payload 必须保持（背压保持） | 全部输出字段、两拍顺序、身份配对与有限窗口内无额外输出 |
| 下游内存请求/数据接收者 | `io_out_tx_req`、`io_out_tx_dat`（DUT 输出；各自 ready 为 DUT 输入） | 同上握手/背压规则；`io_out_tx_dat` 每个任务发两拍（`dataID=2'b00` 后 `2'b10`） | 下游请求地址/opcode/字段、写数据两拍与 payload 稳定 |
| 下游内存响应/数据生产者 | `io_out_rx_rsp`、`io_out_rx_dat`（DUT 输入，无 ready） | 每个 `valid` 拍都被采样；响应/数据由下游在有限窗口内按 txnID 返回（两拍 dataID 可乱序） | 其效果经上游交付与事务结清观察；下游语义归 O-5 |
| 边带观察者 | `io_l3Miss`、`io_snpMask_0`（DUT 输出，组合电平） | 组合传播，无握手；`io_snpMask_0` 不受 `io_in_rx_snp_valid` 门控；采样拍由上层约定（O-6） | 只观察 1-bit 组合电平，无法定位内部 respInfo 或 snoop 任务 |
| 复位源 | `reset`（DUT 输入） | 异步高有效；断言后寄存器输出有效位清零，释放后在上升沿退出复位并开始目录 invalid sweep | 复位期间输出 valid；数据阵列内容不清零，不作为已知值 |

补充约定：
- 单周期事件（如一次握手、一次回执采样）以对应上升沿为判据；保持电平（如 `valid=1 && ready=0` 下的 payload）跨拍稳定；组合传播（`io_l3Miss`、`io_snpMask_0`、`io_in_tx_req_ready` 满判断）在同拍组合逻辑上判定，不引入寄存延迟假设。
- 所有 active 场景的合法前提均为：上游请求满足 CHI 合法性（见 O-1）、下游与上游在有限时间内响应且背压可解除、同时在途项不超过各 16 项表与 8 项缓冲容量（OBS-04/OBS-05）。这些环境假设不写成 DUT 功能点。

### 1.2 行为族 × 结果域矩阵

结果域：R1 正常受理/完成与身份正确；R2 背压、保持与有界结清；R3 边界（地址/数据宽度、回绕、容量、替换）；R4 历史与并发冲突（命中/未命中/替换、同地址、在途 memInfo、snoop 回执）；R5 未定义、未观察或合法域外。

| 行为族 × 结果域 | R1 正常完成与身份 | R2 背压与有界结清 | R3 边界/回绕/容量/替换 | R4 历史与并发冲突 | R5 未定义/未观察/域外 |
|---|---|---|---|---|---|
| FG-REQ-INGRESS | planned：S-REQ-HS-ONE、S-REQ-PASS-FIELDS | planned：S-REQ-HS-FULL、S-REQ-PASS-FIELDS | planned：S-REQ-DECODE-SPLIT、S-REQ-ID-BANK、S-REQ-ID-WRAP | planned：S-REQ-HAZARD-SET、S-REQ-HAZARD-MEM | gap：M-REQ-DECODE-INTERNAL、M-REQ-ID-FULL、M-REQ-PASS-SEMANTICS、M-REQ-HAZARD-INTERNAL；out-of-domain：M-REQ-HAZARD-REQID |
| FG-CACHE-LOOKUP | planned：S-DIR-READ-HIT-MISS、S-DIR-UPDATE-CLEAN、S-DATA-ARRAY-WRITE-READ、S-OPCODE-CLASS-READ/CLEAN/WRITE/STASH-REL | planned：S-DIR-READ-WRITE-CONFLICT | planned：S-DIR-READ-WAYS、S-DIR-READ-CLIENT-WAYS、S-DATA-ARRAY-RESET-UNINIT | planned：S-DIR-UPDATE-DIRTY、S-DIR-UPDATE-EXCL、S-DIR-UPDATE-STASH | gap：M-DIR-READ-INTERNAL、M-DIR-READ-CLIENT-INTERNAL、M-DIR-UPDATE-META、M-DIR-UPDATE-CLIENT、M-DATA-ARRAY-INTERNAL、M-OPCODE-CLASS-SEMANTICS、M-OPCODE-UNKNOWN；deferred：S-OPCODE-UNKNOWN-PENDING |
| FG-REFILL | planned：S-REFILL-DOWNSTREAM、S-REFILL-STASH | planned：S-REFILL-CAPACITY | planned：S-REFILL-CAPACITY | planned：S-REFILL-STASH | gap：M-REFILL-PRIORITY、M-REFILL-CANCEL、M-REFILL-INTERNAL、M-REFILL-FULL |
| FG-MEM-DOWN | planned：S-MEM-REQ-BASIC、S-MEM-DAT-TWO-BEATS、S-MEM-RSP-READ、S-MEM-RSP-ACK | planned：S-MEM-REQ-BACKPRESSURE、S-MEM-DAT-BACKPRESSURE、S-MEM-RSP-MULTI | planned：S-MEM-DAT-CONSECUTIVE、S-MEM-RSP-MULTI | planned：S-MEM-BYPASS-WRITE、S-MEM-BYPASS-READ | gap：M-MEM-REQ-FULL、M-MEM-DAT-SEMANTICS、M-MEM-RSP-UNKNOWN、M-MEM-BYPASS-INTERNAL |
| FG-RSP-UP | planned：S-RSP-CHAN-BASIC、S-DAT-CHAN-BASIC、S-SNP-CHAN-BASIC、S-SNP-RSP-ACK/COMPACK/DATA、S-COMPLETE-FINITE | planned：S-RSP-CHAN-BACKPRESSURE、S-DAT-CHAN-BACKPRESSURE、S-SNP-CHAN-BACKPRESSURE | planned：S-RSP-CHAN-AGG、S-DAT-CHAN-CONSEC、S-SNP-CHAN-MULTI | planned：S-SNP-RSP-ACK/COMPACK/DATA | gap：M-RSP-CHAN-FIELDS、M-DAT-CHAN-SEMANTICS、M-SNP-CHAN-SEM、M-SNP-RSP-SEM、M-COMPLETE-OBLIG；out-of-domain：M-SNP-RSP-UNMATCH |
| FG-SIDEBAND | planned：S-L3MISS-HITMISS、S-SNPMASK-LEVEL | planned：S-L3MISS-MIXED | — | planned：S-L3MISS-MIXED | gap：M-L3MISS-SAMPLE、M-SNPMASK-SAMPLE |
| FG-RESET | planned：S-CLK-RST-IDLE、S-RST-INFLIGHT-RECOVER | planned：S-CLK-RST-INFLIGHT | planned：S-RST-SWEEP-WINDOW | planned：S-RST-INFLIGHT-RECOVER | gap：M-CLK-RST-INTERNAL、M-CLK-RST-ARRAY、M-RST-SWEEP-EXACT、M-RST-INFLIGHT-CANCEL |

### 1.3 来源到 DUT 的映射与残余责任

| 本层行为族 | 本层可观察/可判定范围 | 出域或未证明（承接方） | 关联 FC |
|---|---|---|---|
| 请求入口与仲裁 | 受理握手、字段改写投影、地址切分的外部投影、8 项满判断、并发串行化的外部后果 | 内部 pipeInfo/memInfo/respInfo 阻塞原因（OBS-04）；同 reqID 并发属域外；请求合法性/信用归 CHI（O-1） | FC-REQ-HS、FC-REQ-DECODE、FC-REQ-ID、FC-REQ-PASS、FC-REQ-HAZARD |
| 目录、一致性与数据阵列 | 命中/未命中/替换导致的可见响应、下游读/写回、snoop 与数据内容 | 内部 way/meta/replacer（OBS-01）；client 目录内部与多 peer 语义（OBS-02/O-2）；opcode 分类正确性（O-1/O-2） | FC-DIR-READ、FC-DIR-UPDATE、FC-DATA-ARRAY、FC-OPCODE-CLASS、FC-OPCODE-UNKNOWN |
| 回填 | 回填后上游数据/响应、两拍顺序与数据一致性、snoop 回执门控的可见顺序 | 16 项缓冲/beatValids/w_datRsp/w_snpRsp/仲裁（OBS-13）；来源优先级与取消（O-2） | FC-REFILL |
| 下游内存通道 | 下游请求/写数据的字段、背压保持、两拍格式、计数与结清 | 16 项满时静默丢弃（OBS-04/OBS-05）；下游响应合同（O-5） | FC-MEM-REQ、FC-MEM-DAT、FC-MEM-RSP、FC-MEM-BYPASS |
| 上游响应/数据/snoop | 上游 rsp/dat/snp 的身份配对、背压保持、两拍格式、回执门控与有限结清 | 响应码/义务映射（FC-COMPLETE basis open, O-1）；opcode 截断与 dataCheck 语义（OBS-09/OBS-10）；未匹配回执属域外 | FC-RSP-CHAN、FC-DAT-CHAN、FC-SNP-CHAN、FC-SNP-RSP、FC-COMPLETE |
| 边带 | 组合电平与独立模型的关系、撤销后回落 | 消费者采样拍与语义（OBS-06/OBS-07/O-6） | FC-L3MISS、FC-SNPMASK |
| 复位 | 复位期间输出 valid、释放后新事务、sweep 窗口内无目录读活动与入口缓存 | 内部复位状态（OBS-12）；阵列未初始化内容；在途取消终态与精确 sweep 拍数（O-4） | FC-CLK-RST、FC-RST-SWEEP、FC-RST-INFLIGHT |

## 2. 等价类、场景与完成义务

### 2.1 等价类与区分性样本

每行说明合法前提与历史、合并/拆分依据、正确与代表性错误实现的可观察差异；`断言/nodeid` 列在本阶段只登记规划比较位置（`ut_check` 单元 id），后续实现阶段才产生真实 nodeid，当前不声称已运行。

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异（可检查区分点） | 断言/nodeid | 状态 |
|---|---|---|---|---|---|
| EC-REQ-HS | reset+sweep 完成；上游合法请求；缓冲空、部分、满 8 项 | 同一握手规则按缓冲占用状态拆分边界；空/部分合并为单笔完成，满 8 项单列 | 正确：满时 ready=0 且不接收第 9 笔，排空后接受；错误：满时仍 ready=1 或静默丢弃/重复接受 | 规划 ut_check(M-REQ-HS-ONE/FULL-READY/FULL-RESUME/NOT-READY) | planned |
| EC-REQ-ADDR | 合法 48-bit 请求地址；set/client_set/bank/tag 各字段取可区分值 | 下游地址投影与 snoop 地址投影观察点不同，拆为两结果；内部几何无端口，列 gap | 正确：addr[5:0] 强制 0、snoop addr[47:6]||000；错误：位宽错位、保留 addr[5:3] 或 addr[5:0] | 规划 ut_check(M-REQ-DECODE-DOWN-ADDR/SNP-ADDR)；M-REQ-DECODE-INTERNAL 为 gap | planned / gap |
| EC-REQ-ID | reset 后受理；bank 0..3；id_pool 0..511；在途有界 | bank 位与回绕是独立出错点，拆两场景；完整内部 reqID 无独立观测，列 gap | 正确：投影随 9-bit 计数与 bank 变化、第 512 次后回绕；错误：忽略 bank、固定/不回绕、身份错配 | 规划 ut_check(M-REQ-ID-PROJECTION/WRAP)；M-REQ-ID-FULL 为 gap | planned / gap |
| EC-REQ-FIELDS | 已受理请求；各分类 opcode 合法样本；下游 ready 可背压 | 下游可导出字段改写、上游身份、背压保持为独立结果；请求侧 homeNID 无顶层端口，单列 OBS-14 gap，语义正确性另列 gap | 正确：addr 低 6 位 0、size/txnID/order/memAttr 改写正确、背压保持一次成交；错误：字段丢失/改写错位/重复发送 | 规划 ut_check(M-REQ-PASS-DOWN-FIELDS/HOLD/UP-IDENTITY/DOWN-OPCODE)；M-REQ-PASS-SEMANTICS 为 gap | planned / gap |
| EC-REQ-HAZARD | 已受理/在途请求；同 set[10:0]、同完整地址、同 {tag,set} 7'h1D 在途 | 同 set 与同地址/memInfo 冲突的历史不同；同 reqID 需 >512 在途属域外；内部阻塞不可见列 gap | 正确：串行化且无丢失/重复/错配；错误：并发重复下游写、丢请求或超发响应 | 规划 ut_check(M-REQ-HAZARD-ORDER/SETTLE/MEM)；M-REQ-HAZARD-INTERNAL 为 gap；M-REQ-HAZARD-REQID 为 out-of-domain | planned / gap / out-of-domain |
| EC-DIR-LOOKUP | sweep 完成；冷目录、已回填命中、同 set 16 路填充、client 同 set 10 路、写回同拍读 | 命中/未命中、16 路/10 路边界、写冲突为独立历史；内部 way/meta/replacer 无端口列 gap | 正确：冷 miss 触发下游读、命中不再读、第 17/11 路替换、写回同拍读被阻塞；错误：重复读、错误命中、丢失替换 | 规划 ut_check(M-DIR-READ-MISS/HIT/WAY16/CLIENT10/WRBLOCK)；M-DIR-READ-INTERNAL/CLIENT-INTERNAL 为 gap | planned / gap |
| EC-DIR-UPDATE | 已填充 clean/dirty line；clean/cleanInvalid/makeInvalid/readUnique/makeUnique/readNotSharedDirty/stashOnceShared 序列 | 状态不同（clean/dirty/exclusive/stash）的外部后果不同，拆场景；meta 位精确值列 gap | 正确：cleanShared/cleanInvalid 等产生对应写回/snoop 且后续命中一致；错误：dirty 不写回、错误保留 valid、重复写回 | 规划 ut_check(M-DIR-UPDATE-CLEAN/DIRTY/EXCL/STASH)；M-DIR-UPDATE-META/CLIENT 为 gap | planned / gap |
| EC-DATA-ARRAY | sweep 完成；经写路径写入可区分 512-bit line；不同拍数读回、旁路窗口、复位后未写地址 | 写后读、旁路、复位未初始化是三种历史；内容无直接端口列 gap | 正确：逐字节一致、dataID 00 后 10、旁路返回新值、未初始化不作常量断言；错误：旧值/串拍/把未知当 0 | 规划 ut_check(M-DATA-ARRAY-READBACK/BYPASS/UNINIT)；M-DATA-ARRAY-INTERNAL 为 gap | planned / gap |
| EC-OPCODE-CLASS | 11 个已分类 opcode 各至少一个合法请求；可控目录初态与下游/peer 响应 | 读类/clean 类/写类/stash+release 动作族外部后果不同，拆四场景；语义正确性单独 gap | 正确：每类产生与候选动作表一致的可见下游请求/snoop/响应/数据；错误：类别混淆、无后果静默丢弃 | 规划 ut_check(M-OPCODE-CLASS-READ/CLEAN/WRITE/STASH/ALL)；M-OPCODE-CLASS-SEMANTICS 为 gap | planned / gap |
| EC-OPCODE-UNKNOWN | 仅当独立合同给出未分类 opcode 合法输入域后才可构造 | 规则未定，不得以未分类 opcode 作合法激励 | 当前不可区分「正确/错误」：无独立 expected | 无 planned；M-OPCODE-UNKNOWN 为 gap | deferred / gap |
| EC-REFILL | 冷目录读 miss；stashOnceShared；两拍 dataID 乱序；snoop 回执；背压与近 16 项容量 | 下游数据、上游/bypass 数据、snoop 回执门控、容量边界为独立结果；来源优先级/取消列 gap | 正确：两拍组装一致、恰好一次交付、回执后完成；错误：乱序组装错、提前交付、丢拍/重复 | 规划 ut_check(M-REFILL-DOWN-DATA/DOWN-ONCE/STASH-DATA/SNOOP-ACK/CAPACITY)；M-REFILL-PRIORITY/CANCEL/INTERNAL/FULL 为 gap | planned / gap |
| EC-MEM-REQ | 需要下游内存访问的合法请求；ready 背压；连续多笔至 16 项边界 | 字段、背压保持、在途计数为不同结果；满时静默丢弃列 gap | 正确：addr 低 6 位 0、背压稳定、每笔一次握手、≤16 在途；错误：重复/丢发、字段未对齐、超发 | 规划 ut_check(M-MEM-REQ-FIELDS/HOLD/INFLIGHT)；M-MEM-REQ-FULL 为 gap | planned / gap |
| EC-MEM-DAT | 需写下游的请求；两拍；ready 背压；连续任务与末拍同拍接受 | 两拍格式、校验/字段、背压保持、连续任务为独立结果；字段语义列 gap | 正确：dataID 00 后 10、be 全 1、逐字节 ~^、背压稳定、两笔无串扰；错误：交换拍序、^ 代替 ~^、丢/重拍 | 规划 ut_check(M-MEM-DAT-BEATS/CHECK/HOLD/CONSEC)；M-MEM-DAT-SEMANTICS 为 gap | planned / gap |
| EC-MEM-RSP | 下游在途事务；io_out_rx_rsp/dat 合法时序（两拍、可延迟、多笔交错） | rsp 结清、dat 组装/配对、多笔交错延迟为独立结果；未匹配/错误语义列 gap/域外 | 正确：按 txnID 与 dataID 配对、每笔结清一次、数据组装正确；错误：按到达顺序配对、错配/重复结清 | 规划 ut_check(M-MEM-RSP-DATA/SETTLE/PAIR)；M-MEM-RSP-UNKNOWN 为 gap | planned / gap |
| EC-MEM-BYPASS | 在途 7'h1D 写内存项；提交同 {tag,set} 写/clean 与读请求 | bypass 与 urgentRead 为不同并发历史；内部 fakeRsp 不可见列 gap | 正确：每笔只产生预期次数的下游写与上游响应；错误：重复下游写、丢失响应 | 规划 ut_check(M-MEM-BYPASS-COUNT/URGENT)；M-MEM-BYPASS-INTERNAL 为 gap | planned / gap |
| EC-RSP-CHAN | 多类需响应请求；ready 背压；多响应同拍就绪、不同 resp/fwdState/dbID | 身份配对、背压保持、同拍汇聚为独立结果；响应码字段语义列 gap | 正确：每笔恰好一次响应、背压稳定、同拍按身份无串扰；错误：漏响应/重复/身份错配 | 规划 ut_check(M-RSP-CHAN-IDENT/HOLD/AGG)；M-RSP-CHAN-FIELDS 为 gap | planned / gap |
| EC-DAT-CHAN | 需向上游返回数据的命中读；两拍；ready 背压；连续读与末拍同拍接受 | 两拍数据、校验/字段、背压、连续任务为独立结果；dataCheck 语义列 gap | 正确：dataID 00 后 10、~^ 校验、背压稳定、两笔无串扰；错误：拍序/校验/丢拍错误 | 规划 ut_check(M-DAT-CHAN-BEATS/CHECK/HOLD/CONSEC)；M-DAT-CHAN-SEMANTICS 为 gap | planned / gap |
| EC-SNP-CHAN | 需 snoop 的目录状态（peer 命中或替换）；ready 背压；多 snoopTask | 地址映射、身份配对、背压保持、连续 snoop 为独立结果；snoop 字段语义列 gap | 正确：snoop 地址 {addr[47:6],3'b000}、每任务一次、背压稳定；错误：保留 addr[5:3]、漏/重 snoop、错配 txnID | 规划 ut_check(M-SNP-CHAN-ADDR/IDENT/HOLD/MULTI)；M-SNP-CHAN-SEM 为 gap | planned / gap |
| EC-SNP-RSP | snoop 在途；上游按合法时序回执 7'h1/7'h2 与两拍数据 | 回执、compack、数据三结果独立；opcode 语义列 gap，未匹配回执域外 | 正确：回执后推进、不提前、两拍累积正确；错误：未回执即交付、回执丢失、数据拍错位 | 规划 ut_check(M-SNP-RSP-ACK/COMPACK/DATA)；M-SNP-RSP-SEM 为 gap；M-SNP-RSP-UNMATCH 为 out-of-domain | planned / gap / out-of-domain |
| EC-COMPLETE | 混合合法已分类请求；上游/下游模型在有限时间内响应且背压可解除 | 可观察有限结清与精确义务映射分开：前者 planned，后者 basis open 列 gap | 正确：无悬决下游请求/未回执 snoop、无孤立与重复输出、无丢失；错误：孤立响应、重复、挂死 | 规划 ut_check(M-COMPLETE-FINITE/NODUP)；M-COMPLETE-OBLIG 为 gap | planned / gap |
| EC-SIDEBAND | 仅命中、仅 miss、命中/miss 混合在途；有/无 snoop 与 snoop 撤销后 | l3Miss 关系、snpMask 公式可观察；采样拍语义未定列 gap | 正确：l3Miss 仅由 miss 项决定且释放后回 0；snpMask 随任务组合变化且撤销后回落；错误：把 hit 当 miss、受 valid 门控 | 规划 ut_check(M-L3MISS-RELATION/MIXED、M-SNPMASK-FORMULA)；M-L3MISS-SAMPLE/M-SNPMASK-SAMPLE 为 gap | planned / gap |
| EC-RESET | 空闲/在途断言异步 reset 并保持若干拍；释放后 sweep 窗口与窗口后提交请求 | 复位期间 valid、释放恢复、sweep 门控、sweep 后新事务四组结果；精确拍数/取消列 gap | 正确：异步清零输出 valid、sweep 窗口内无目录读活动、入口可缓存、窗口后新事务正确；错误：valid 残留、sweep 期间发下游读、复位后状态污染 | 规划 ut_check(M-CLK-RST-VALID-IDLE/RELEASE/VALID-ASYNC、M-RST-SWEEP-GATE/ENTRY、M-RST-INFLIGHT-NEW/VALID)；M-CLK-RST-INTERNAL/ARRAY、M-RST-SWEEP-EXACT、M-RST-INFLIGHT-CANCEL 为 gap | planned / gap |

### 2.2 场景观察点、禁止副作用、规划 checker 与覆盖 bin

下表的“观察点与比较拍”规定接收端在哪个沿/窗口比较什么输出；“禁止副作用”规定除预期结果外不得出现的输出（额外/孤立响应、重复/丢拍、越界写入等）。“规划 checker”为后续环境/checker 的落点，规划覆盖 bin 为后续覆盖阶段的候选（名称可在覆盖阶段按实际建模调整，但不得缩小结果域）。

| 场景（FC/CK） | 观察点与比较拍/窗口 | 禁止副作用与完成义务 | 规划 checker 落点 / 覆盖 bin | 状态 |
|---|---|---|---|---|
| S-REQ-HS-ONE（FC-REQ-HS/CK-REQ-HS） | 上游生产者驱动单笔合法请求；`clock` 上升沿 `io_in_tx_req valid&&ready` 记录接受时刻与身份；随后在 `io_in_rx_rsp/dat/snp` 与 `io_out_tx_req/dat` 握手沿逐笔对账 | 不出现额外响应；已接受请求在有限窗口（下游/上游延迟上界+队列深度）内结清 | checker：请求台账（握手记录）；bin：`cp_req_hs_occ`{empty->accepted, settle} | active |
| S-REQ-HS-FULL（FC-REQ-HS/CK-REQ-HS） | 下游/上游背压保持，使 8 项缓冲填满；逐拍记录 `io_in_tx_req_ready` 与第 9 笔 valid 是否被接受；解除背压后恢复 | ready=0 拍不得记录受理；排空后仅接受一次被阻塞请求；无丢失/重复 | bin：`cp_req_hs_occ`{partial, full, recover}、`cp_req_hs_hold`{>=1 cycle} | active |
| S-REQ-DECODE-SPLIT（FC-REQ-DECODE/CK-REQ-DECODE） | 地址的 set/client_set/bank/tag 取可区分值触发下游请求与 snoop；在 `io_out_tx_req` 与 `io_in_rx_snp` 握手沿比较可见地址字段 | 不出现与独立切分公式不符的可见地址；每笔访问一次结清 | checker：地址切分公式（OR-2）；bin：`cp_addr_set_bank`{0..3, set low/high}、`cp_snoop_addr_low3`{0} | active |
| S-REQ-ID-BANK（FC-REQ-ID/CK-REQ-ID） | reset 后按 bank 0..3 与递增 id_pool 受理多笔请求；在下游/ snoop/上游数据握手沿比较 txnID/dbID 投影 | 投影与独立计数模型一致；无身份错配或额外响应 | bin：`cp_req_id_bank`{0,1,2,3}、`cp_req_id_pool`{low, mid, high} | active |
| S-REQ-ID-WRAP（FC-REQ-ID/CK-REQ-ID） | 分批受理并结清共跨过 512 次的请求序列（保持同时在途有界）；比较 511→0 回绕前后的投影 | 回绕不造成投影碰撞/错配；每笔事务按身份结清一次 | bin：`cp_req_id_phase`{pre_wrap, wrap_511, wrap_0, post_wrap} | active |
| S-REQ-PASS-FIELDS（FC-REQ-PASS/CK-REQ-PASS） | 各合法 opcode 族带不同 tgtID/srcID/txnID/size/attr；下游 ready 背压；在 `io_out_tx_req` 可导出字段与上游输出握手沿快照 | 背压下 payload 稳定、每笔一次握手；可导出字段改写与独立模型一致且不丢/重；请求侧 homeNID 无顶层端口，保留 OBS-14 gap | bin：`cp_down_req_fields`{addr_low6_zero, size6, order0}、`cp_backpressure_len`{0,1,>=2} | active |
| S-REQ-HAZARD-SET（FC-REQ-HAZARD/CK-REQ-HAZARD） | 背靠背/并发提交同 set[10:0] 不同 tag 与同完整地址请求；从 `io_out_tx_req/dat`、`io_in_rx_rsp/dat/snp` 握手沿逐笔对账 | 不出现并发破坏、重复下游写、丢请求或孤立响应；有限窗口内全部结清 | checker：独立保序/冲突模型（OR-8）；bin：`cp_hazard`{same_set, same_addr} | active |
| S-REQ-HAZARD-MEM（FC-REQ-HAZARD/CK-REQ-HAZARD） | 先在途一笔 7'h1D 写内存事务，再提交同 {tag,set} 请求；比较下游请求次数与上游响应次数 | 不产生重复下游写请求；每笔请求一次结清 | bin：`cp_hazard`{mem_1d_same_tag_set} | active |
| S-DIR-READ-HIT-MISS（FC-DIR-READ/CK-DIR-READ） | 冷目录访问触发下游读请求并回填；回填后同地址再访问；在上下游握手沿比较是否再发下游读与数据一致 | 命中不重复触发下游读；每次访问一次结清 | checker：独立缓存状态模型（OR-4）；bin：`cp_dir_lookup`{cold_miss, refilled_hit} | active |
| S-DIR-READ-WAYS（FC-DIR-READ/CK-DIR-READ） | 同 self set 连续 16 个不同 tag 填充，再访问第 17 个；比较替换导致的可见写回/下游读与数据 | 16 路填满后第 17 路有替换且无丢失/错配；有限窗口结清；不推断内部物理 way | bin：`cp_self_capacity`{first_fill, fill_16, replace_17th} | active |
| S-DIR-READ-CLIENT-WAYS（FC-DIR-READ/CK-DIR-READ） | 同一 `clients_set=addr[18:8]` 下构造 10 路不同 `clients_tag` 共享/peer 命中条目，再访问第 11 路；比较 peer 命中/snoop 可见后果 | 第 11 路替换后可见行为与独立模型一致；无额外 snoop/响应；不推断内部物理 way | bin：`cp_client_capacity`{fill_10, replace_11th} | active |
| S-DIR-READ-WRITE-CONFLICT（FC-DIR-READ/CK-DIR-READ） | 在目录写回同拍发起同 set 读请求；比较后续同地址访问是否看到更新后的命中/写回行为 | 同拍读被阻塞但不丢失；后续访问无重复/错配 | bin：`cp_dir_read_conflict`{write_same_cycle} | active |
| S-DIR-UPDATE-CLEAN（FC-DIR-UPDATE/CK-DIR-UPDATE） | clean line 上发 cleanShared/cleanInvalid/makeInvalid，随后同地址访问；在下游请求/写回与上游响应握手沿比较可见后果 | 行为与独立一致性状态模型一致；无重复写回/额外响应 | checker：独立一致性状态模型（OR-4）；bin：`cp_dir_update`{clean_hit_8, clean_hit_9, invalid_10} | active |
| S-DIR-UPDATE-DIRTY（FC-DIR-UPDATE/CK-DIR-UPDATE） | 上游写路径填充 dirty line，再发 clean/cleanInvalid；比较下游写回次数与 512-bit 写数据 | 恰好一次写回且数据逐字节一致；无丢失/重复 | bin：`cp_dir_update`{dirty_clean, dirty_invalidate}、`cp_down_dat_bytes` | active |
| S-DIR-UPDATE-EXCL（FC-DIR-UPDATE/CK-DIR-UPDATE） | readUnique/makeUnique/readNotSharedDirty 访问 clean/dirty line；比较 snoop 生成、下游行为与后续命中 | 可见后果与独立模型一致；无额外 snoop/响应 | bin：`cp_dir_update`{readUnique, makeUnique, readNotSharedDirty} | active |
| S-DIR-UPDATE-STASH（FC-DIR-UPDATE/CK-DIR-UPDATE） | stashOnceShared 访问后同地址再访问；比较可见 stash/回填与下游/上游行为 | 无额外响应；同地址后续行为与独立模型一致 | bin：`cp_dir_update`{stashOnceShared} | active |
| S-DATA-ARRAY-WRITE-READ（FC-DATA-ARRAY/CK-DATA-ARRAY） | 写入可区分 512-bit line，在不同拍数读回（含写缓冲旁路窗口）；在 `io_in_rx_dat` 握手沿逐字节比较两拍 | 数据逐字节一致、dataID 00 后 10、旁路返回新值；无丢拍/旧值 | checker：512-bit 写入历史（OR-5）；bin：`cp_data_read_delay`{bypass, 1, >=2} | active |
| S-DATA-ARRAY-RESET-UNINIT（FC-DATA-ARRAY/CK-DATA-ARRAY） | reset 后对从未写入的地址读；只比较两拍协议/保持/有界完成，不比对内容常量 | 不得把未知内容断言为 0；无悬挂响应 | bin：`cp_data_uninit`{after_reset} | active |
| S-OPCODE-CLASS-READ（FC-OPCODE-CLASS/CK-OPCODE-CLASS） | 7'h7/7'h26/7'hC 合法请求 + 可控目录初态 + 下游/peer 响应；比较下游请求 opcode∈{7'h4,7'h1D}、snoop 与上游 rsp/dat 类别 | 每类请求有可观察后果且有限窗口结清；无静默丢弃/额外响应 | checker：候选动作表（OR-6）；bin：`cp_opcode`{7,26,C} | active |
| S-OPCODE-CLASS-CLEAN（FC-OPCODE-CLASS/CK-OPCODE-CLASS） | 7'h8/7'h9/7'hA 合法请求 + 可控初态；比较下游写回/请求、snoop 与上游 rsp 类别 | 同上；clean 类不应产生上游数据拍（可见差异） | bin：`cp_opcode`{8,9,A} | active |
| S-OPCODE-CLASS-WRITE（FC-OPCODE-CLASS/CK-OPCODE-CLASS） | 7'h17/7'h1B/7'h42 合法请求（上游 dat 两拍输入如适用）；比较下游请求/写数据与上游 rsp 类别 | 同上；写类下游写数据两拍完整、无丢拍 | bin：`cp_opcode`{17,1B,42} | active |
| S-OPCODE-CLASS-STASH-REL（FC-OPCODE-CLASS/CK-OPCODE-CLASS） | 7'h22/7'hD 合法请求 + 可控 snoop/下游模型；比较 snoop、回填、下游请求与上游 rsp 类别 | 同上；无孤立 snoop 或响应 | bin：`cp_opcode`{22,D} | active |
| S-OPCODE-UNKNOWN-PENDING（FC-OPCODE-UNKNOWN/CK-OPCODE-UNKNOWN） | 不驱动未分类 opcode；等待独立合同定义合法输入域与 expected | 本阶段不产生任何 planned 比较；不得判定 PASS | 无 checker；M-OPCODE-UNKNOWN 为 gap | deferred |
| S-REFILL-DOWNSTREAM（FC-REFILL/CK-REFILL） | 冷目录读 miss；下游 io_out_rx_dat 两拍（含 dataID 乱序到达）；在 `io_in_rx_dat` 握手沿比较组装 512-bit 与两拍 | 数据逐字节一致；恰好一次下游读与一次上游数据；无额外/重复响应 | checker：独立下游读历史（OR-7）；bin：`cp_refill_src`{downstream}、`cp_refill_beat_order`{0_then_2, 2_then_0} | active |
| S-REFILL-STASH（FC-REFILL/CK-REFILL） | stashOnceShared 7'h22；上游 io_in_tx_dat 两拍 / MemUnit bypass 数据；snoop 回执 io_in_tx_rsp 7'h1；比较交付数据与回执后顺序 | 回执前不提前交付；数据一致；每笔一次结清 | bin：`cp_refill_src`{upstream_dat, bypass}、`cp_snoop_ack_before_delivery` | active |
| S-REFILL-CAPACITY（FC-REFILL/CK-REFILL） | 连续回填至接近 16 项上限并施加上下游背压；逐笔对账结清时刻与身份 | 无丢失/重复/错配；有限窗口内全部结清 | bin：`cp_refill_occ`{0, mid, near_16}、`cp_backpressure_len` | active |
| S-MEM-REQ-BASIC（FC-MEM-REQ/CK-MEM-REQ） | 触发需下游访问的请求；在 `io_out_tx_req` 握手沿比较 addr/opcode/size/身份字段 | 字段与独立模型一致；每笔一次下游请求 | checker：独立事务模型（OR-1/OR-6）；bin：`cp_mem_req_opcode`{4, 1D} | active |
| S-MEM-REQ-BACKPRESSURE（FC-MEM-REQ/CK-MEM-REQ） | 下游 ready 拉低再恢复；覆盖连续多笔至 16 项在途边界；逐拍记录 valid/payload 与握手次数 | ready=0 时 payload 稳定；每笔一次握手；≤16 在途；有限窗口全部结清 | bin：`cp_mem_req_inflight`{1, mid, 16}、`cp_mem_req_hold`{>=1} | active |
| S-MEM-DAT-TWO-BEATS（FC-MEM-DAT/CK-MEM-DAT） | 触发需写下游的请求；在 `io_out_tx_dat` 握手沿比较两拍 dataID/data/be/dataCheck/dataSource/opcode | dataID 00 后 10、be 全 1、逐字节 ~^、数据逐字节一致、无多拍 | checker：512-bit 写入历史（OR-5）；bin：`cp_out_dat_beats`{data0, data1} | active |
| S-MEM-DAT-BACKPRESSURE（FC-MEM-DAT/CK-MEM-DAT） | 对 `io_out_tx_dat_ready` 施加拍内/拍间背压并恢复；逐拍记录 valid/payload | 背压期间保持稳定；无丢拍、重复拍或额外数据拍 | bin：`cp_out_dat_hold`{beat0, beat1, between} | active |
| S-MEM-DAT-CONSECUTIVE（FC-MEM-DAT/CK-MEM-DAT） | 连续写任务并在末拍握手同拍接受新任务；比较两笔 line 各两拍数据与身份 | 两笔 line 无串扰/丢失；每笔恰好两拍 | bin：`cp_out_dat_accept`{empty, at_last_beat} | active |
| S-MEM-RSP-READ（FC-MEM-RSP/CK-MEM-RSP） | 在途读事务；下游按合法时序返回 io_out_rx_dat 两拍（可延迟）；比较上游数据组装与结清 | 按 txnID/dataID 配对；512-bit 数据一致；每笔一次结清 | checker：独立下游响应配对模型（OR-7）；bin：`cp_mem_rsp`{dat_two_beat, delayed} | active |
| S-MEM-RSP-ACK（FC-MEM-RSP/CK-MEM-RSP） | 在途写/clean 类事务；下游返回匹配 txnID 的 io_out_rx_rsp；比较上游响应与结清 | 恰好一次结清并推进上游交付；无重复/额外响应 | bin：`cp_mem_rsp`{rsp_match} | active |
| S-MEM-RSP-MULTI（FC-MEM-RSP/CK-MEM-RSP） | 多笔交错、延迟到达、不同 txnID/opcode 的下游 rsp/dat；逐笔对账配对与结清 | 无错配；有限窗口内全部结清；无重复结清；响应按请求握手后的因果时序至少晚 1 拍，不构造 0 拍响应 | bin：`cp_mem_rsp_interleave`{2, >=3}、`cp_mem_rsp_delay`{1, >=2} | active |
| S-MEM-BYPASS-WRITE（FC-MEM-BYPASS/CK-MEM-BYPASS） | 建立同 {tag,set} 7'h1D 在途写内存项，再提交同地址写/clean 请求；比较下游写次数与上游响应次数 | 下游写与上游响应各预期次数；无重复写/丢失 | checker：独立并发计数模型（OR-8）；bin：`cp_mem_bypass`{same_tag_set_write} | active |
| S-MEM-BYPASS-READ（FC-MEM-BYPASS/CK-MEM-BYPASS） | 在途 7'h1D 与 urgentRead 竞争；比较下游请求顺序、上游数据与结清 | 每笔请求一次外部后果；数据一致；无重复/丢失 | bin：`cp_mem_bypass`{urgent_read} | active |
| S-RSP-CHAN-BASIC（FC-RSP-CHAN/CK-RSP-CHAN） | 多类需响应请求；在 `io_in_rx_rsp` 握手沿比较 tgtID/srcID/txnID、opcode 低 5 位与响应次数 | 每笔恰好一次响应；身份配对正确；无额外响应 | checker：独立请求台账（OR-1/OR-9）；bin：`cp_rsp_chan`{basic} | active |
| S-RSP-CHAN-BACKPRESSURE（FC-RSP-CHAN/CK-RSP-CHAN） | 上游 ready=0 时保持 valid=1；逐拍记录 payload；恢复后握手 | 背压期间 valid/payload 稳定；仅握手沿成交一次 | bin：`cp_rsp_chan_hold`{>=1} | active |
| S-RSP-CHAN-AGG（FC-RSP-CHAN/CK-RSP-CHAN） | 多响应同拍就绪、不同 resp/fwdState/dbID；逐笔对账身份与字段 | 无跨身份串扰、重复或丢失 | bin：`cp_rsp_chan_agg`{2, >=3} | active |
| S-DAT-CHAN-BASIC（FC-DAT-CHAN/CK-DAT-CHAN） | 命中读返回数据；在 `io_in_rx_dat` 握手沿比较两拍 dataID/data/be/dataCheck/dataSource/opcode | dataID 00 后 10、逐字节 ~^、数据与写入历史一致、无多拍 | checker：512-bit 写入历史（OR-5）；bin：`cp_in_dat_beats`{data0, data1} | active |
| S-DAT-CHAN-BACKPRESSURE（FC-DAT-CHAN/CK-DAT-CHAN） | 对 `io_in_rx_dat_ready` 施加拍内/拍间背压并恢复；逐拍记录 valid/payload | 背压保持稳定；无丢拍/重复拍/额外数据拍 | bin：`cp_in_dat_hold`{beat0, beat1, between} | active |
| S-DAT-CHAN-CONSEC（FC-DAT-CHAN/CK-DAT-CHAN） | 连续读与末拍同拍接受新任务；比较两笔 line 各两拍 | 两笔 line 无串扰/丢失；每笔恰好两拍 | bin：`cp_in_dat_accept`{empty, at_last_beat} | active |
| S-SNP-CHAN-BASIC（FC-SNP-CHAN/CK-SNP-CHAN） | 构造 peer 命中/替换触发 snoop；在 `io_in_rx_snp` 握手沿比较 addr/txnID/fwdNID/fwdTxnID/opcode/doNotGoToSD/retToSrc | 地址 {addr[47:6],3'b000}；每 snoopTask 恰好一次；无额外 snoop | checker：独立 snoop 期望（OR-1/OR-6）；bin：`cp_snp_addr`{low3_zero}、`cp_snp_chan`{peer_hit, replace} | active |
| S-SNP-CHAN-BACKPRESSURE（FC-SNP-CHAN/CK-SNP-CHAN） | 上游 `io_in_rx_snp_ready=0` 保持；逐拍记录 valid/payload；恢复后握手 | 背压期间稳定；仅握手沿成交一次 | bin：`cp_snp_chan_hold`{>=1} | active |
| S-SNP-CHAN-MULTI（FC-SNP-CHAN/CK-SNP-CHAN） | 背靠背多个 snoopTask；逐笔对账每个任务一次输出与身份 | 无丢失/重复/错配；有限窗口全部输出 | bin：`cp_snp_chan_burst`{2, >=3} | active |
| S-SNP-RSP-ACK（FC-SNP-RSP/CK-SNP-RSP） | snoop 在途时上游回执 io_in_tx_rsp(7'h1) 匹配 txnID；比较后续交付时刻不早于回执 | 回执后才推进；无提前/重复交付 | checker：独立 snoop 事务模型（OR-7/OR-9）；bin：`cp_snp_rsp`{opcode_1} | active |
| S-SNP-RSP-COMPACK（FC-SNP-RSP/CK-SNP-RSP） | 上游回执 io_in_tx_rsp(7'h2) 匹配 txnID；比较 comp/最终响应交付 | 恰好一次最终交付；无重复/丢失 | bin：`cp_snp_rsp`{opcode_2} | active |
| S-SNP-RSP-DATA（FC-SNP-RSP/CK-SNP-RSP） | 上游 io_in_tx_dat(7'h1) 两拍按 dataID[1] 累积；比较数据与交付 | 两拍累积正确、数据一致、无丢拍/重复 | bin：`cp_snp_rsp_data`{beat0, beat1, out_of_order} | active |
| S-COMPLETE-FINITE（FC-COMPLETE/CK-COMPLETE） | 混合合法已分类请求序列，上下游模型在有限时间内响应；按独立事务台账逐笔对账结清、无孤立/重复输出 | 无悬决下游请求或未回执 snoop；无孤立/重复响应；无丢失；义务映射保持 open | checker：独立义务台账（OR-9）；bin：`cp_complete`{finite_settle, no_orphan, no_dup} | active |
| S-L3MISS-HITMISS（FC-L3MISS/CK-L3MISS） | 仅命中与仅 miss 请求序列；在对应 respInfo 生命周期内各拍组合采样 io_l3Miss，释放后窗口采样是否为 0 | 与独立模型关系一致；释放后回落 0；无额外响应 | checker：独立 l3Miss 关系模型（OR-11 旁路观察）；bin：`cp_l3miss`{hit_only, miss_only, released} | active |
| S-L3MISS-MIXED（FC-L3MISS/CK-L3MISS） | 命中与 miss 同时在途、按不同顺序释放；逐拍组合采样 io_l3Miss | miss 在途期间为 1，miss 全部释放后即使命中仍在也为 0 | bin：`cp_l3miss`{mixed, miss_released_hit_pending} | active |
| S-SNPMASK-LEVEL（FC-SNPMASK/CK-SNPMASK） | 有/无 snoop 的请求与 snoop 任务撤销后的周期；逐拍组合采样 io_snpMask_0 与 io_in_rx_snp_valid/ready 关系 | 电平与独立 snpVec 期望一致并撤销后回落；不假定受 valid 门控 | checker：独立 snpVec 公式（OR-10）；bin：`cp_snpmask`{snoop, no_snoop, revoked} | active |
| S-CLK-RST-IDLE（FC-CLK-RST/CK-CLK-RST） | 空闲态断言 async reset 保持若干拍再释放；复位期间与释放后首拍采样所有输出 valid 与后续首请求 | 复位期间 output valid 全 0；释放后无虚假输出；首请求有限窗口完成 | checker：独立复位期望（OR-12）；bin：`cp_reset`{idle, hold>=2} | active |
| S-CLK-RST-INFLIGHT（FC-CLK-RST/CK-CLK-RST） | 在途状态在拍间断言 async reset；不等待时钟沿采样输出 valid；释放后恢复 | 异步清零输出 valid；不出现孤立响应/残留；内部清零列 gap | bin：`cp_reset`{inflight, async_assert_between_edges} | active |
| S-RST-SWEEP-WINDOW（FC-RST-SWEEP/CK-RST-SWEEP） | reset 释放后立即提交合法请求（sweep 中）并在独立模型预测窗口（上界约 8193 拍）后提交请求；记录入口接受与首个下游/上游活动时刻 | sweep 窗口内无目录读驱动的下游/上游活动；入口可接受并缓存；窗口后有限时间推进；无丢失/重复 | checker：独立 sweep 上界模型（OR-12）；bin：`cp_rst_sweep`{during, after_window} | active |
| S-RST-INFLIGHT-RECOVER（FC-RST-INFLIGHT/CK-RST-INFLIGHT） | 在未完成请求、下游内存事务与 snoop 在途时断言 reset，保持后释放；等待 sweep 结束提交新事务；观察前后外部通道与新事务结果 | 复位后输出 valid 清零、无旧身份残留；新事务有限窗口正确完成；取消终态列 gap 且不判 PASS | bin：`cp_rst_inflight`{request, mem, snoop, new_txn_after} | active |

## 3. 独立 oracle、身份粒度与正负对照

### 3.1 oracle 来源与适用范围

| oracle | 期望/判据来源 | 适用域与场景 | 独立性说明与局限 | 待确认 |
|---|---|---|---|---|
| OR-1 输入事务台账 | 上游/下游端口每个 `valid&&ready` 上升沿的记录（接受顺序、身份、字段快照） | 所有握手类场景的身份配对、次数与顺序（REQ-HS、REQ-PASS、RSP-CHAN、SNP-CHAN、COMPLETE、MEM-*） | 只用端口事务历史，不读取 DUT 内部状态；可发现漏/重/错配 | 无（台账本身独立） |
| OR-2 地址切分公式 | 独立算术：`tag=addr[47:21]`、`set=addr[20:8]`、`bank=addr[7:6]`、`off=addr[5:0]`、`clients_tag=addr[47:19]`、`clients_set=addr[18:8]` | S-REQ-DECODE-SPLIT、下游地址与 snoop 地址投影 | 只核对可见投影；内部目录索引不可见 | O-1/O-2 确认高位/别名/对齐语义 |
| OR-3 9-bit id_pool 计数模型 | 独立计数：每次受理 `id_pool+1 mod 512`，`reqID={1'b0,bank[1:0],id_pool[8:0]}` 的路径投影 | S-REQ-ID-BANK、S-REQ-ID-WRAP | 预测投影；完整 reqID 与在途上限无独立观测 | O-1 确认回绕/在途上限 |
| OR-4 独立缓存状态/一致性模型 | 由接口语义推导的缓存状态机（miss->回填->hit；16/10 路替换；dirty 写回；clean invalid/stash 可见后果） | DIR-READ、DIR-UPDATE、DATA-ARRAY、OPCODE-CLASS、REFILL | 状态转移表当前由 RTL 推断，仍为候选；只比较可见后果 | O-2（及 O-1）关闭前不升为 confirmed |
| OR-5 独立 512-bit 数据历史 | 测试写入/下游返回的 line 逐字节与逐位历史；每拍 256-bit 对应关系 | DATA-ARRAY、MEM-DAT、DAT-CHAN、REFILL | 数据内容独立；`dataCheck` 算法与字段语义另见 OBS-10 | O-1 确认 dataCheck/fwdState |
| OR-6 候选 opcode 动作表 | 11 个分类 opcode 到外部可见动作（下游请求/写数据/snoop/rsp/dat）的候选映射 | OPCODE-CLASS、MEM-REQ、SNP-CHAN、DIR-UPDATE | 仅 RTL 推断，当前只作候选判定；不得当 confirmed oracle | O-1/O-2 |
| OR-7 下游/上游响应配对模型 | 按 txnID 与 `dataID[1]` 独立配对两拍数据、回执与响应；不按到达顺序猜 | MEM-RSP、SNP-RSP、REFILL | 可发现错配/丢失/提前；未匹配响应属域外 | O-5/O-1 确认响应码与合法时序 |
| OR-8 独立并发/保序计数模型 | 输入请求台账 + 端口上每笔请求预期外部后果次数 | REQ-HAZARD、MEM-BYPASS、REFILL-CAPACITY | 只看外部次数/顺序；内部 bypass/fakeRsp 不可见 | O-2/O-5 |
| OR-9 独立义务台账 | 每笔已接受请求的响应/数据/snoop 义务与结清状态 | COMPLETE、RSP-CHAN、SNP-RSP | 目前只可核对“有限结清、无孤立/重复”；准确义务数与响应码需合同 | FC-COMPLETE basis open（O-1） |
| OR-10 独立 snpVec 期望 | `io_snpMask_0` 与触发任务的独立 snpVec 期望（当前单 bit）对齐 | S-SNPMASK-LEVEL | 公式来自 RTL 推断，采样拍不受 valid 门控 | O-6/OBS-06 |
| OR-11 独立 l3Miss 关系 | 存在 valid 且 is_miss 的 respInfo 的逻辑 OR；按请求命中/未命中独立预测 | S-L3MISS-HITMISS、S-L3MISS-MIXED | 只能观察 OR；无法定位具体 respInfo 或外部采样约定 | O-6/OBS-07 |
| OR-12 独立复位期望与 sweep 上界模型 | 异步复位清输出 valid；释放后 sweep 上界（client ~2048、self ~8192 拍）内无目录读活动 | CLK-RST、RST-SWEEP、RST-INFLIGHT | sweep 精确拍数与首请求保证未确认；阵列内容不可预测 | O-4/OBS-12 |

### 3.2 身份、单位与粒度映射

- 身份：上游请求身份 `srcID(11)/tgtID(11)/txnID(12)` 与内部 `reqID(12)={1'b0,addr[7:6],id_pool[8:0]}` 分开登记；下游 txnID 投影（非数据读路径为 reqID；数据读路径下游 txnID 保留原 txnID 而 dbID=reqID）、snoop txnID、上游 dbID 均由 OR-3 按路径预测，不由返回标签倒推。
- 地址粒度：请求/下游地址 48-bit，64B line（off=`addr[5:0]`）；下游请求低 6 位强制 0；snoop 地址 45-bit=`{addr[47:6],3'b000}`（`addr[5:3]` 不可观察）；dataID/dataCheck 的粒度必须按字节，不得用整行 XOR 或整行地址范围代替。
- 数据粒度：512-bit line 拆两拍各 256-bit，`dataID=2'b00`（`data_0`）后 `2'b10`（`data_1`）；`be=32'hFFFFFFFF`；`dataCheck[32]` 每字节对应 8-bit `~^`；`dataSource={1'b0,fwdState}`。身份/年龄（任务次序）由输入台账建立，不从输出顺序反推。
- 时间粒度：握手在 `rising edge valid&&ready`；单周期事件（回执采样、边带电平）按指定拍；可变时延按有限窗口检查；不把超时上界当作允许迟到，也不把拍号/运行时事务号拼入矩阵 id。

### 3.3 代表性错误算法与正负对照

| 类别 | 代表性错误算法（用于验证判据能区分正误） | 正确判据/对照 |
|---|---|---|
| 请求握手/缓冲 | 缓冲满时仍 `ready=1` 并接受第 9 笔；或丢请求只数总数 | OR-1 逐笔输入历史 + 满拍 ready=0 断言 |
| 地址切分 | 忽略 bank 位或让下游地址低 6 位非 0；snoop 地址保留 `addr[5:3]` | OR-2 独立算术逐字段比较 |
| reqID 回绕 | 把 `id_pool` 当不回绕或忽略 bank | OR-3 计数模型，跨 512 边界比较投影 |
| 字段改写 | 原样转发 upstream size/order/memAttr；或 ready=0 时改 payload | OR-1/独立改写模型 + 背压保持检查 |
| 目录查找/更新 | 命中仍发下游读；dirty cleanInvalid 不写回；错误命中路径 | OR-4 独立状态模型比较可见后果 |
| 数据拍/校验 | 两拍顺序交换；第二拍复用第一拍；`dataCheck` 用 `^` 而非 `~^` | OR-5 逐字节历史与每拍 256-bit 比较 |
| opcode 分类 | 把 clean 类当 read 类；写类不产生下游写数据 | OR-6 候选动作表比较下游/snoop/上游类别 |
| 响应配对 | 按到达顺序而非 txnID 配两拍；忽略 `dataID[1]` | OR-7 按 txnID+dataID 独立配对 |
| 并发/合并 | 同地址并发允许重复下游写；或丢失一笔响应 | OR-8 每笔请求预期外部后果次数 |
| 边带 | 把 `io_l3Miss` 当任意 miss 一拍或受 valid 门控的 `io_snpMask_0` | OR-11/OR-10 独立关系与电平滑落比较 |
| 复位/sweep | 只在时钟沿检查 valid；sweep 期间期待立即响应；把未知阵列当 0 | OR-12 异步检查 + 独立窗口上界 + 未知值策略 |

正负对照与注错自检：比较器/checker 的注错变异属于 `selftest`，不列为 DUT 结果；每个 OR 至少用一个错误算法样本确认 checker 能拒绝（如拍序、校验、身份或计数错），再以真实 DUT 运行作为结果证据。不得通过读取 DUT 内部或照抄 RTL 边界表达式来消除差异。

### 3.4 独立模型实现与自检证据（reference_model_implementation）

- 实现：`ut_project/env/__init__.py` 的 `SliceOracle` 提供可调用公式与 `mismatches` 性质比较器，并由 `ORACLE_CONFIG`、`ORACLE_RULES`、`ORACLE_OPEN_BOUNDARIES` 显式注明固定配置、输入身份、单位/粒度、状态语义和 `inferred/open` 边界。所有运行输入都由测试固定值、独立请求或抽象状态构造，不读取 DUT actual。
- fixture 接入：`ut_project/conftest.py` 注册逐例 `oracle` fixture，每次新建独立实例并在 `finally` 调用 `close()`；`env` fixture 把同一实例传入 `SliceEnv`，供真实事务用例复用独立公式，模型实现本身仍位于 `ut_project/env/__init__.py`。
- 模型自检：`ut_project/tests/test_reference_model.py` 的 7 个用例均带 `selftest`/`modelcheck` 标记，覆盖配置与 OPEN 元数据、地址反向构造与两种错位、reqID bank/回绕边界、全 0/奇偶字节样本与 XOR/整行校验错误算法、普通/clean/refill/urgent-read 下游投影、响应项释放后的 l3Miss 重算、单 peer snpMask，以及 fixture 新实例隔离和正常/异常退出清理。
- 成对/单点对照：每个控制先断言合规输入 `mismatches == {}` 或固定答案，再只改动一个字段/规则并断言首个差异集合，例如 `dataID 0→2`、`txnID 0x345→0x346`、urgent-read 原样转发 `opcode/size/order/attrs`、snoop 地址保留 `addr[5:3]`、`valid=0,is_miss=1` 不得把 `l3Miss` 置 1。
- 已执行证据：`results/20261225T195221Z-26a921e1` 定向执行 `tests/test_reference_model.py` 得 `7 PASS / 0 FAIL`；每例均标记 `selftest=true` 与 `roles=["modelcheck"]`，`native_duts=[]` 且 `functional_groups=0`，只证明 fixture/独立模型自检，不计入 DUT 功能覆盖。此前 `results/20261225T193818Z-aa35bb61` 保留 6 个模型自检 PASS 基线。
- 保留的修正证据：`results/20261225T193751Z-a228e1e1` 的 `test_address_projection_known_sample_and_single_bit_misprojections` 失败定位到原 `SliceOracle.snoop_addr` 保留 `addr[5:3]` 的真实模型错误；实现改为 `{addr[47:6],3'b000}` 后 `results/20261225T193809Z-df952a23` 为 `6 PASS`。
- 运行边界：`results/20261225T193523Z-ba77f561` 在收集前因恢复的原生包要求 `GLIBCXX_3.4.32` 而失败；当前系统 `libstdc++` 缺少该符号版本，已存包/build 回执不可替换。因而上述证据不包含本次真实 DUT 仿真；该环境阻塞须由操作者提供兼容原生包或可用构建入口后，才能在后续阶段复核受影响的 DUT 用例。

## 4. 覆盖策略、抽样理由与未展开空间

- 组合空间规模：48-bit 地址（tag 27b/set 13b/bank 2b/off 6b）、11 个已分类 opcode、512 相位 reqID、16 项在途表 × 多类请求、512-bit 数据值、可变上下游延迟与背压长度，构成大笛卡尔空间；不要求全笛卡尔积。
- 分层与定向策略：
  - 地址：取每个字段的边界与可区分值（set 低/高位、client_set 边界、bank 0..3、tag 高位差异），使任何位宽/错位错误可观察；不遍历全部 2^n。
  - reqID：定向覆盖 bank 0..3 与 0..511 回绕边界（511、0 及前后），在途保持有界，不构造 >512 非法域。
  - 数据：使用与 0/全 1 及彼此可区分的伪随机 patterned line 作为独立历史；校验覆盖每字节与拍序；不遍历全部 512-bit 空间。
  - 历史/并发：定向覆盖冷->回填->命中、16/10 路替换边界、clean/dirty、stash、同 set/同地址/在途 memInfo、下游延迟与交错、snoop 回执先后、sweep 窗口内外；对同地址并发采用有界序列而非无限随机。
  - opcode：按动作族（读/clean/写/stash+release）分组，每类至少一个合法样本；精确动作与响应码语义待合同，当前不把候选表当 confirmed。
  - 容量：只在合法上界（≤8 缓冲、≤16 各表）内定向到达边界；超限行为保持 gap/域外，不为了覆盖扩大非法激励。
- 抽样残余：未展开的全部地址/数据取值与任意交错延迟序列不由本矩阵声称穷举；若后续随机/约束随机阶段启用，按场景与结果域分层抽样并记录实际 seed 与实际到达输入，不得用族级 PASS 反推未到达场景。

## 5. 机器可读场景与行为矩阵

```yaml
kind: verification
dut: slice
behavior_matrix:
- id: M-REQ-HS-ONE
  scenario: S-REQ-HS-ONE
  checkpoint: CK-REQ-HS
  outcome: 单笔合法请求在 io_in_tx_req valid&&ready 上升沿被受理，并在有限窗口内结清外部响应/数据，无丢失或额外响应
  status: planned
- id: M-REQ-HS-FULL-READY
  scenario: S-REQ-HS-FULL
  checkpoint: CK-REQ-HS
  outcome: 8 项请求缓冲全有效时 io_in_tx_req_ready 组合为 0，第 9 笔 valid 请求该拍不被受理
  status: planned
- id: M-REQ-HS-FULL-RESUME
  scenario: S-REQ-HS-FULL
  checkpoint: CK-REQ-HS
  outcome: 背压解除并排空后 ready 恢复，被阻塞请求在恢复后的握手沿被接受；全部已接受请求逐笔对账无丢失、无重复
  status: planned
- id: M-REQ-HS-NOT-READY
  scenario: S-REQ-HS-FULL
  checkpoint: CK-REQ-HS
  outcome: io_in_tx_req_ready=0 期间 valid 请求不被记为受理（仅上升沿 valid&&ready 记为接受）
  status: planned
- id: M-REQ-DECODE-DOWN-ADDR
  scenario: S-REQ-DECODE-SPLIT
  checkpoint: CK-REQ-DECODE
  outcome: 下游 io_out_tx_req 地址为 {addr[47:21],addr[20:8],addr[7:6],6'h0}（低 6 位为 0），高位与独立切分公式一致
  status: planned
- id: M-REQ-DECODE-SNP-ADDR
  scenario: S-REQ-DECODE-SPLIT
  checkpoint: CK-REQ-DECODE
  outcome: io_in_rx_snp 地址为 {addr[47:6],3'b000}，低 3 位固定 0，请求 addr[5:3] 不出现在 snoop 地址
  status: planned
- id: M-REQ-DECODE-INTERNAL
  scenario: S-REQ-DECODE-SPLIT
  checkpoint: CK-REQ-DECODE
  outcome: self 目录 16 路×8192 set×27-bit tag 与 client 目录 10 路×2048 set×29-bit tag 的内部索引及 clients_set/clients_tag 切分
  status: gap
  reason: 内部 set/tag 与 client 目录索引无导出端口（OBS-01/OBS-02），仅能经可见地址投影间接推断，内部切分正确性未证明；关闭条件：取得 OpenLLC 目录合同或允许从可见事务反推的独立性质。
- id: M-REQ-ID-PROJECTION
  scenario: S-REQ-ID-BANK
  checkpoint: CK-REQ-ID
  outcome: 下游非数据读请求 txnID、snoop txnID、响应/数据 dbID 的 reqID 投影与独立 9-bit 计数模型（含 bank[1:0]）一致（数据读路径下游 txnID 保留原 txnID、dbID=reqID），无身份错配
  status: planned
- id: M-REQ-ID-WRAP
  scenario: S-REQ-ID-WRAP
  checkpoint: CK-REQ-ID
  outcome: 跨 512 次受理的 id_pool 在投影上于第 512 次后回绕且前后仍可唯一配对；回绕过程中在途有界、每笔事务身份无碰撞
  status: planned
- id: M-REQ-ID-FULL
  scenario: S-REQ-ID-WRAP
  checkpoint: CK-REQ-ID
  outcome: 完整 12-bit reqID、id_pool 内部值与同时在途上限
  status: gap
  reason: 完整 reqID 与 id_pool 内部值无独立观测且同时在途上限无独立合同（OBS-03）；回绕冲突边界保持未证明；关闭条件：独立 CHI 合同 + 受控物理在途数。
- id: M-REQ-PASS-DOWN-FIELDS
  scenario: S-REQ-PASS-FIELDS
  checkpoint: CK-REQ-PASS
  outcome: io_out_tx_req 握手沿可导出字段 size=3'h6、txnID=reqID、order=0、addr[5:0]=0，且非数据读路径 memAttr 清零，与独立改写模型一致
  status: planned
- id: M-REQ-PASS-HOLD
  scenario: S-REQ-PASS-FIELDS
  checkpoint: CK-REQ-PASS
  outcome: io_out_tx_req_ready=0 期间 valid/payload 保持稳定，仅握手沿成交一次
  status: planned
- id: M-REQ-PASS-UP-IDENTITY
  scenario: S-REQ-PASS-FIELDS
  checkpoint: CK-REQ-PASS
  outcome: io_in_rx_rsp/io_in_rx_dat 的 tgtID/srcID/txnID 与独立输入请求台账逐笔一致
  status: planned
- id: M-REQ-PASS-DOWN-OPCODE
  scenario: S-REQ-PASS-FIELDS
  checkpoint: CK-REQ-PASS
  outcome: 下游 io_out_tx_req opcode 按路径取 7'h1D 或 7'h4，与 RTL 推断的路径映射一致（语义正确性另列 gap）
  status: planned
- id: M-REQ-PASS-SEMANTICS
  scenario: S-REQ-PASS-FIELDS
  checkpoint: CK-REQ-PASS
  outcome: 顶层 io_out_tx_req 的请求侧 homeNID 改写（无导出端口），以及下游 opcode 7'h1D/7'h4 与 size/order/memAttr 改写规则的语义正确性
  status: gap
  reason: 顶层 io_out_tx_req 无 homeNID 端口（OBS-14），请求侧 homeNID=tgtID 不可由顶层快照判定；其余改写语义仅从 RTL 推断（OBS-09, O-1），无独立 CHI E.b/OpenLLC 合同确认，不作为 confirmed oracle；关闭条件：取得独立字段/opcode 合同及允许的 homeNID 观察或内部不变量检查后复核。
- id: M-REQ-HAZARD-ORDER
  scenario: S-REQ-HAZARD-SET
  checkpoint: CK-REQ-HAZARD
  outcome: 同 set[10:0]/同完整地址的并发或背靠背请求在外部不出现并发破坏：下游请求/写数据与上游响应/数据逐笔无丢失、无重复、身份正确
  status: planned
- id: M-REQ-HAZARD-SETTLE
  scenario: S-REQ-HAZARD-SET
  checkpoint: CK-REQ-HAZARD
  outcome: 冲突序列全部已接受请求在有限窗口内结清，无额外响应/数据
  status: planned
- id: M-REQ-HAZARD-MEM
  scenario: S-REQ-HAZARD-MEM
  checkpoint: CK-REQ-HAZARD
  outcome: 存在在途 memInfo(7'h1D) 时提交同 {tag,set} 请求，不产生重复下游写请求，且结果正确结清
  status: planned
- id: M-REQ-HAZARD-INTERNAL
  scenario: S-REQ-HAZARD-MEM
  checkpoint: CK-REQ-HAZARD
  outcome: pipeInfo/memInfo/respInfo 阻塞条件与内部阻塞时刻
  status: gap
  reason: 内部阻塞原因与精确阻塞条件无导出端口（OBS-04），仅能从外部串行化结果推断，精确阻塞条件未独立证明；关闭条件：独立微架构合同或内部不变量检查。
- id: M-REQ-HAZARD-REQID
  scenario: S-REQ-HAZARD-SET
  checkpoint: CK-REQ-HAZARD
  outcome: 同 reqID 并发冲突下的阻塞与结果
  status: out-of-domain
  reason: 同 reqID 冲突需要超过 512 在途，超出 precondition 与各表容量（≤16），合法激励不可达；由环境/上层保证不构造，本层不判定。
- id: M-DIR-READ-MISS
  scenario: S-DIR-READ-HIT-MISS
  checkpoint: CK-DIR-READ
  outcome: 冷目录访问触发下游读请求并经回填完成，每笔访问恰好一次结清
  status: planned
- id: M-DIR-READ-HIT
  scenario: S-DIR-READ-HIT-MISS
  checkpoint: CK-DIR-READ
  outcome: 已回填 line 的同地址访问不再触发新的下游读请求，并返回一致数据
  status: planned
- id: M-DIR-READ-WAY16
  scenario: S-DIR-READ-WAYS
  checkpoint: CK-DIR-READ
  outcome: 同 self set 连续填充 16 个不同 tag 均成功，第 17 个触发替换且外部结果无丢失/错配
  status: planned
- id: M-DIR-READ-CLIENT10
  scenario: S-DIR-READ-CLIENT-WAYS
  checkpoint: CK-DIR-READ
  outcome: 同一 clients_set 下积累 10 路不同 clients_tag 的共享/peer 命中条目后，第 11 路触发替换且可见命中/snoop 行为与独立模型一致
  status: planned
- id: M-DIR-READ-WRBLOCK
  scenario: S-DIR-READ-WRITE-CONFLICT
  checkpoint: CK-DIR-READ
  outcome: 目录写回同拍尝试读被阻塞，后续同地址访问可见更新后的命中/写回行为，无丢失/重复
  status: planned
- id: M-DIR-READ-INTERNAL
  scenario: S-DIR-READ-WAYS
  checkpoint: CK-DIR-READ
  outcome: self 目录命中/命中路/valid/dirty/stash 与 15-bit replacer/LFSR 状态
  status: gap
  reason: 内部 way/meta/replacer 无导出端口（OBS-01），替换选择精确正确性仅能间接推断；关闭条件：OpenLLC 目录合同或允许从可见事务反推的独立性质。
- id: M-DIR-READ-CLIENT-INTERNAL
  scenario: S-DIR-READ-CLIENT-WAYS
  checkpoint: CK-DIR-READ
  outcome: client 目录 10 路 way/meta 与 peer 命中判定
  status: gap
  reason: client 目录内部 way/meta 无导出，单 peer 配置下 snpVec_0 仅 1 bit 的多 peer 语义未证明（OBS-02/O-2）；关闭条件：OpenLLC 合同或多核配置证据。
- id: M-DIR-UPDATE-CLEAN
  scenario: S-DIR-UPDATE-CLEAN
  checkpoint: CK-DIR-UPDATE
  outcome: clean 命中上的 cleanShared(7'h8)/cleanInvalid(7'h9)/makeInvalid(7'hA) 后，同地址访问的可见后果（是否下游写回、是否再次触发读/替换）与独立一致性状态模型一致
  status: planned
- id: M-DIR-UPDATE-DIRTY
  scenario: S-DIR-UPDATE-DIRTY
  checkpoint: CK-DIR-UPDATE
  outcome: dirty line 的 clean/cleanInvalid 触发一次下游写回，512-bit 数据与独立写入历史逐字节一致
  status: planned
- id: M-DIR-UPDATE-EXCL
  scenario: S-DIR-UPDATE-EXCL
  checkpoint: CK-DIR-UPDATE
  outcome: readUnique(7'h7)/makeUnique(7'hC)/readNotSharedDirty(7'h26) 的可见后果（snoop 生成、后续命中）与独立状态模型一致
  status: planned
- id: M-DIR-UPDATE-STASH
  scenario: S-DIR-UPDATE-STASH
  checkpoint: CK-DIR-UPDATE
  outcome: stashOnceShared(7'h22) 后同地址后续访问的可见 stash/回填行为与独立模型一致，无额外响应
  status: planned
- id: M-DIR-UPDATE-META
  scenario: S-DIR-UPDATE-CLEAN
  checkpoint: CK-DIR-UPDATE
  outcome: 目录 meta 位（valid/dirty/stash）写入精确值与写回时机
  status: gap
  reason: 目录 meta 写入位精确值无导出（OBS-01），仅经后续同地址可见后果间接对照，未证明；关闭条件：OpenLLC 目录合同或内部不变量检查。
- id: M-DIR-UPDATE-CLIENT
  scenario: S-DIR-UPDATE-EXCL
  checkpoint: CK-DIR-UPDATE
  outcome: client 目录 meta/tag 写回（shared/exclusive/release/invalid 与 peer/original RN 命中条件）
  status: gap
  reason: client 目录 meta/tag 写回无导出且单 peer 配置受限（OBS-02），未证明；关闭条件：OpenLLC 合同确认 client 写回条件与多 peer 语义。
- id: M-DATA-ARRAY-READBACK
  scenario: S-DATA-ARRAY-WRITE-READ
  checkpoint: CK-DATA-ARRAY
  outcome: 写入历史后不同拍数读回同 {way,set}，512-bit line 逐字节与独立写入历史一致，两拍 dataID 顺序为 00 后 10
  status: planned
- id: M-DATA-ARRAY-BYPASS
  scenario: S-DATA-ARRAY-WRITE-READ
  checkpoint: CK-DATA-ARRAY
  outcome: 写后同块读在写缓冲旁路窗口内返回最新写入数据，不返回旧值
  status: planned
- id: M-DATA-ARRAY-UNINIT
  scenario: S-DATA-ARRAY-RESET-UNINIT
  checkpoint: CK-DATA-ARRAY
  outcome: 复位后未写地址读出内容不作已知值断言（不与常量比对），仅核对两拍协议、稳定与有界完成
  status: planned
- id: M-DATA-ARRAY-INTERNAL
  scenario: S-DATA-ARRAY-WRITE-READ
  checkpoint: CK-DATA-ARRAY
  outcome: 数据阵列内容、写缓冲与读流水内部状态
  status: gap
  reason: 内部阵列内容、写缓冲与读流水无导出端口（OBS-01/02 范围），仅经上游数据通道间接观察，未初始化具体值不可判定；关闭条件：独立合同或允许的持续观察。
- id: M-OPCODE-CLASS-READ
  scenario: S-OPCODE-CLASS-READ
  checkpoint: CK-OPCODE-CLASS
  outcome: readUnique(7'h7)/readNotSharedDirty(7'h26)/makeUnique(7'hC) 的可见操作类别（下游请求、snoop、上游响应/数据）与独立候选动作表一致
  status: planned
- id: M-OPCODE-CLASS-CLEAN
  scenario: S-OPCODE-CLASS-CLEAN
  checkpoint: CK-OPCODE-CLASS
  outcome: cleanShared(7'h8)/cleanInvalid(7'h9)/makeInvalid(7'hA) 的可见操作类别（下游写回/请求、snoop、上游响应）与候选动作表一致
  status: planned
- id: M-OPCODE-CLASS-WRITE
  scenario: S-OPCODE-CLASS-WRITE
  checkpoint: CK-OPCODE-CLASS
  outcome: writeCleanFull(7'h17)/writeBackFull(7'h1B)/writeEvictOrEvict(7'h42) 的可见操作类别（下游请求/写数据、上游响应）与候选动作表一致
  status: planned
- id: M-OPCODE-CLASS-STASH
  scenario: S-OPCODE-CLASS-STASH-REL
  checkpoint: CK-OPCODE-CLASS
  outcome: stashOnceShared(7'h22)/releaseReq(7'hD) 的可见操作类别（snoop、回填、下游请求、上游响应）与候选动作表一致
  status: planned
- id: M-OPCODE-CLASS-ALL
  scenario: S-OPCODE-CLASS-READ
  checkpoint: CK-OPCODE-CLASS
  outcome: 11 个已分类 opcode 各至少一个合法请求均被接受并产生可观察外部后果，无静默丢弃，有限窗口内结清
  status: planned
- id: M-OPCODE-CLASS-SEMANTICS
  scenario: S-OPCODE-CLASS-READ
  checkpoint: CK-OPCODE-CLASS
  outcome: opcode 分类表与各动作/响应码的正确性
  status: gap
  reason: 分类语义仅从 RTL 推断（O-1/O-2），独立 CHI E.b + OpenLLC 动作表缺失，当前仅候选判定；关闭条件：取得独立 opcode 语义与 OpenLLC 动作合同后逐条复核。
- id: M-OPCODE-UNKNOWN
  scenario: S-OPCODE-UNKNOWN-PENDING
  checkpoint: CK-OPCODE-UNKNOWN
  outcome: 未分类 opcode 的合法输入域与预期响应
  status: gap
  reason: 未分类 opcode 的合法输入域与预期响应无独立合同（O-1/O-2）；不得将其作为合法激励或判定 PASS；关闭条件：CHI E.b/OpenLLC 合同确认后补成对实验与有限窗口完成义务。
- id: M-REFILL-DOWN-DATA
  scenario: S-REFILL-DOWNSTREAM
  checkpoint: CK-REFILL
  outcome: 冷读 miss 后下游 io_out_rx_dat 两拍读数据（含 dataID 乱序到达）组装为 512-bit line，经 io_in_rx_dat 两拍（dataID 00 后 10）逐字节一致交付
  status: planned
- id: M-REFILL-DOWN-ONCE
  scenario: S-REFILL-DOWNSTREAM
  checkpoint: CK-REFILL
  outcome: 一次读 miss 恰好产生一次下游读请求与一次上游数据响应，无重复或额外响应
  status: planned
- id: M-REFILL-STASH-DATA
  scenario: S-REFILL-STASH
  checkpoint: CK-REFILL
  outcome: stashOnceShared(7'h22) 的回填数据（上游 io_in_tx_dat 两拍 / MemUnit bypass）正确组装并交付，逐字节与独立数据历史一致
  status: planned
- id: M-REFILL-SNOOP-ACK
  scenario: S-REFILL-STASH
  checkpoint: CK-REFILL
  outcome: 需 snoop 回执的回填在匹配 io_in_tx_rsp(7'h1) 后才完成，不提前产生上游交付
  status: planned
- id: M-REFILL-CAPACITY
  scenario: S-REFILL-CAPACITY
  checkpoint: CK-REFILL
  outcome: 接近 16 项上限的连续回填在上下游背压下逐笔在有限窗口结清，无丢失、重复或身份错配
  status: planned
- id: M-REFILL-PRIORITY
  scenario: S-REFILL-STASH
  checkpoint: CK-REFILL
  outcome: 下游/上游/bypass 三方来源优先级与冲突语义
  status: gap
  reason: 来源优先级仅从 RTL 推断（OBS-13/O-2），无独立合同，同 txnID 多源竞争未证明；关闭条件：OpenLLC/CHI 合同确认数据来源优先级。
- id: M-REFILL-CANCEL
  scenario: S-REFILL-DOWNSTREAM
  checkpoint: CK-REFILL
  outcome: RefillUnit 取消条件与终态（非 7'h22、非写、~w_datRsp、w_snpRsp 且 beatValids==0）
  status: gap
  reason: 取消条件与终态未独立确认（OBS-13），合法激励与可见后果未定；关闭条件：OpenLLC 合同确认取消规则并建立可观察后果。
- id: M-REFILL-INTERNAL
  scenario: S-REFILL-CAPACITY
  checkpoint: CK-REFILL
  outcome: 16 项缓冲、beatValids、w_datRsp/w_snpRsp、io_task/io_read 仲裁
  status: gap
  reason: RefillUnit 内部缓冲/状态/仲裁无导出端口（OBS-13），仅经可见结果间接推断；关闭条件：独立不变量检查或上层合同允许从可见事务反推。
- id: M-REFILL-FULL
  scenario: S-REFILL-CAPACITY
  checkpoint: CK-REFILL
  outcome: 16 项全满时的分配拒绝（canAlloc=0）且无错误反馈
  status: gap
  reason: 满时行为无独立合同且无错误端口（OBS-04/OBS-05）；合法域保持 ≤16 在途，满时行为保持未验证；关闭条件：合同定义容量上限与超限行为。
- id: M-MEM-REQ-FIELDS
  scenario: S-MEM-REQ-BASIC
  checkpoint: CK-MEM-REQ
  outcome: io_out_tx_req 握手沿 addr[5:0]=0、size=3'h6、opcode∈{7'h4,7'h1D} 及身份字段与独立模型一致
  status: planned
- id: M-MEM-REQ-HOLD
  scenario: S-MEM-REQ-BACKPRESSURE
  checkpoint: CK-MEM-REQ
  outcome: io_out_tx_req_ready=0 期间 valid/payload 保持稳定；每笔事务恰好一次握手，无重复/丢发
  status: planned
- id: M-MEM-REQ-INFLIGHT
  scenario: S-MEM-REQ-BACKPRESSURE
  checkpoint: CK-MEM-REQ
  outcome: 连续多笔在 16 项在途上限内不丢失、不超发，并在有限窗口内全部结清
  status: planned
- id: M-MEM-REQ-FULL
  scenario: S-MEM-REQ-BACKPRESSURE
  checkpoint: CK-MEM-REQ
  outcome: 16 项全满时静默丢弃且无错误反馈
  status: gap
  reason: 满时静默丢弃行为无独立合同且无错误反馈端口（OBS-04/OBS-05）；合法域保持 ≤16 在途，满时行为保持未验证；关闭条件：合同定义在途上限与超限行为。
- id: M-MEM-DAT-BEATS
  scenario: S-MEM-DAT-TWO-BEATS
  checkpoint: CK-MEM-DAT
  outcome: io_out_tx_dat 先 dataID=2'b00 后 2'b10，be=32'hFFFFFFFF，512-bit data 与独立写入历史逐字节一致
  status: planned
- id: M-MEM-DAT-CHECK
  scenario: S-MEM-DAT-TWO-BEATS
  checkpoint: CK-MEM-DAT
  outcome: 每拍 32 字节 dataCheck 均为对应字节位异或取反（~^），opcode=chiOpcode[3:0]，dataSource={1'b0,fwdState}
  status: planned
- id: M-MEM-DAT-HOLD
  scenario: S-MEM-DAT-BACKPRESSURE
  checkpoint: CK-MEM-DAT
  outcome: ready=0 期间 valid/payload 保持稳定，无丢拍、重复拍或额外数据拍
  status: planned
- id: M-MEM-DAT-CONSEC
  scenario: S-MEM-DAT-CONSECUTIVE
  checkpoint: CK-MEM-DAT
  outcome: 连续写任务与末拍握手同拍接受新任务时，两笔 line 各自完整两拍、无串扰/丢失
  status: planned
- id: M-MEM-DAT-SEMANTICS
  scenario: S-MEM-DAT-TWO-BEATS
  checkpoint: CK-MEM-DAT
  outcome: dataCheck 算法与 CHI 数据通道字段语义
  status: gap
  reason: dataCheck 算法与字段语义仅 RTL 推断（OBS-09/OBS-10），待 CHI 合同确认；关闭条件：CHI 数据通道与校验合同。
- id: M-MEM-RSP-DATA
  scenario: S-MEM-RSP-READ
  checkpoint: CK-MEM-RSP
  outcome: 下游 io_out_rx_dat 两拍读数据按 txnID/dataID 配对并组装，512-bit line 与独立下游数据历史一致
  status: planned
- id: M-MEM-RSP-SETTLE
  scenario: S-MEM-RSP-ACK
  checkpoint: CK-MEM-RSP
  outcome: 匹配 txnID 的下游响应使对应在途事务恰好结清一次，并推进上游响应交付
  status: planned
- id: M-MEM-RSP-PAIR
  scenario: S-MEM-RSP-MULTI
  checkpoint: CK-MEM-RSP
  outcome: 多笔交错、延迟到达的下游响应/数据按 txnID 逐笔正确配对，有限窗口内全部结清且无错配
  status: planned
- id: M-MEM-RSP-UNKNOWN
  scenario: S-MEM-RSP-MULTI
  checkpoint: CK-MEM-RSP
  outcome: 未匹配 txnID 与表满静默忽略/丢弃、合法响应时序与错误码语义
  status: gap
  reason: 未匹配 txnID 属合法域外且无反馈端口（OBS-05）；合法响应时序/错误码语义待内存/互联合同（O-5）；关闭条件：内存/互联合同确认后补受控实验。
- id: M-MEM-BYPASS-COUNT
  scenario: S-MEM-BYPASS-WRITE
  checkpoint: CK-MEM-BYPASS
  outcome: 同 {tag,set} 7'h1D 在途时提交同地址写/clean 请求，下游写请求与上游响应各恰好预期次数，无重复写
  status: planned
- id: M-MEM-BYPASS-URGENT
  scenario: S-MEM-BYPASS-READ
  checkpoint: CK-MEM-BYPASS
  outcome: urgentRead 竞争下请求在有限窗口内正确完成且只产生一次外部后果，数据一致
  status: planned
- id: M-MEM-BYPASS-INTERNAL
  scenario: S-MEM-BYPASS-WRITE
  checkpoint: CK-MEM-BYPASS
  outcome: conflictMask_s4/ur、bypass_s4、canAlloc_s4 与 fakeRsp 内部路径
  status: gap
  reason: 内部 bypass/fakeRsp 路径无导出端口（OBS-04）；同地址合并/串行的独立期望待 OpenLLC/内存合同（O-2/O-5）；关闭条件：合同确认对可见次数与顺序的期望。
- id: M-RSP-CHAN-IDENT
  scenario: S-RSP-CHAN-BASIC
  checkpoint: CK-RSP-CHAN
  outcome: io_in_rx_rsp 握手沿 tgtID/srcID/txnID 与独立请求台账逐笔一致，每笔恰好一次响应
  status: planned
- id: M-RSP-CHAN-HOLD
  scenario: S-RSP-CHAN-BACKPRESSURE
  checkpoint: CK-RSP-CHAN
  outcome: io_in_rx_rsp_ready=0 期间 valid/payload 保持稳定，仅握手沿成交一次
  status: planned
- id: M-RSP-CHAN-AGG
  scenario: S-RSP-CHAN-AGG
  checkpoint: CK-RSP-CHAN
  outcome: 多响应同拍就绪时按身份逐笔交付，无重复、丢失或错配
  status: planned
- id: M-RSP-CHAN-FIELDS
  scenario: S-RSP-CHAN-AGG
  checkpoint: CK-RSP-CHAN
  outcome: resp/fwdState/dbID/pCrdType 与 opcode 低 5 位截断的语义及响应码义务
  status: gap
  reason: 响应码与字段语义依赖 CHI 合同（O-1/OBS-09），当前仅结构推断；关闭条件：CHI E.b 响应码与字段合同确认后复核。
- id: M-DAT-CHAN-BEATS
  scenario: S-DAT-CHAN-BASIC
  checkpoint: CK-DAT-CHAN
  outcome: io_in_rx_dat 先 dataID=2'b00 后 2'b10，be=32'hFFFFFFFF，data 与独立写入历史逐字节一致
  status: planned
- id: M-DAT-CHAN-CHECK
  scenario: S-DAT-CHAN-BASIC
  checkpoint: CK-DAT-CHAN
  outcome: 每拍 dataCheck 为逐字节 ~^，opcode=chiOpcode[3:0]，dataSource={1'b0,fwdState}
  status: planned
- id: M-DAT-CHAN-HOLD
  scenario: S-DAT-CHAN-BACKPRESSURE
  checkpoint: CK-DAT-CHAN
  outcome: ready=0 期间 valid/payload 稳定，无丢拍/重复拍/额外数据拍
  status: planned
- id: M-DAT-CHAN-CONSEC
  scenario: S-DAT-CHAN-CONSEC
  checkpoint: CK-DAT-CHAN
  outcome: 连续读与末拍同拍接受时两笔 line 各自完整且无串扰
  status: planned
- id: M-DAT-CHAN-SEMANTICS
  scenario: S-DAT-CHAN-BASIC
  checkpoint: CK-DAT-CHAN
  outcome: dataCheck 算法、fwdState 编码与 opcode 截断语义
  status: gap
  reason: 校验算法与字段语义待 CHI 合同（OBS-09/OBS-10），当前仅 RTL 推断；关闭条件：CHI 数据通道/校验/字段合同。
- id: M-SNP-CHAN-ADDR
  scenario: S-SNP-CHAN-BASIC
  checkpoint: CK-SNP-CHAN
  outcome: io_in_rx_snp 地址为 {addr[47:6],3'b000}，低 3 位为 0，请求 addr[5:3] 不出现
  status: planned
- id: M-SNP-CHAN-IDENT
  scenario: S-SNP-CHAN-BASIC
  checkpoint: CK-SNP-CHAN
  outcome: snoop txnID/fwdNID/fwdTxnID 与触发事务身份配对，每个 snoopTask 恰好一次、无额外 snoop
  status: planned
- id: M-SNP-CHAN-HOLD
  scenario: S-SNP-CHAN-BACKPRESSURE
  checkpoint: CK-SNP-CHAN
  outcome: io_in_rx_snp_ready=0 期间 valid/payload 保持稳定，仅握手沿成交
  status: planned
- id: M-SNP-CHAN-MULTI
  scenario: S-SNP-CHAN-MULTI
  checkpoint: CK-SNP-CHAN
  outcome: 连续多个 snoopTask 在有限窗口内各恰好一次输出，无丢失、重复或错配
  status: planned
- id: M-SNP-CHAN-SEM
  scenario: S-SNP-CHAN-BASIC
  checkpoint: CK-SNP-CHAN
  outcome: snoop opcode[4:0]/fwd 字段语义与强制对齐合法性
  status: gap
  reason: CHI snoop 字段语义与强制对齐合法性合同缺失（O-1/OBS-08/OBS-09），当前仅候选；关闭条件：CHI 合同确认 snoop 字段与对齐规则。
- id: M-SNP-RSP-ACK
  scenario: S-SNP-RSP-ACK
  checkpoint: CK-SNP-RSP
  outcome: 收到匹配 txnID 的 io_in_tx_rsp(7'h1) 后推进后续上游交付，且交付不早于回执
  status: planned
- id: M-SNP-RSP-COMPACK
  scenario: S-SNP-RSP-COMPACK
  checkpoint: CK-SNP-RSP
  outcome: 收到匹配 txnID 的 io_in_tx_rsp(7'h2) 后完成 comp/最终响应交付，无重复/丢失
  status: planned
- id: M-SNP-RSP-DATA
  scenario: S-SNP-RSP-DATA
  checkpoint: CK-SNP-RSP
  outcome: io_in_tx_dat(7'h1) 两拍按 dataID[1] 累积，数据与独立上游历史一致
  status: planned
- id: M-SNP-RSP-SEM
  scenario: S-SNP-RSP-ACK
  checkpoint: CK-SNP-RSP
  outcome: snoop 回执 opcode 7'h1/7'h2 与 dataID 语义
  status: gap
  reason: snoop 回执 opcode/dataID 语义仅 RTL 推断，待 CHI 合同（O-1）确认；关闭条件：CHI 合同确认回执编码与匹配规则。
- id: M-SNP-RSP-UNMATCH
  scenario: S-SNP-RSP-ACK
  checkpoint: CK-SNP-RSP
  outcome: 未匹配 txnID 的上游回执处理
  status: out-of-domain
  reason: 未匹配 txnID 的上游回执属合法域外，当前不驱动（OBS-05）；由上层/环境保证回执与在途 snoop 匹配。
- id: M-COMPLETE-FINITE
  scenario: S-COMPLETE-FINITE
  checkpoint: CK-COMPLETE
  outcome: 每笔已接受请求在有限窗口内结清：无悬而未决的下游请求与未回执 snoop，无孤立响应/数据
  status: planned
- id: M-COMPLETE-NODUP
  scenario: S-COMPLETE-FINITE
  checkpoint: CK-COMPLETE
  outcome: 同一请求身份不产生重复外部响应/数据，已接受请求无丢失
  status: planned
- id: M-COMPLETE-OBLIG
  scenario: S-COMPLETE-FINITE
  checkpoint: CK-COMPLETE
  outcome: opcode→响应码/数据/snoop 义务映射与义务数量
  status: gap
  reason: opcode→响应码/义务映射未由独立合同确认（FC-COMPLETE basis open, O-1），义务数量与响应码正确性保持 INCOMPLETE；关闭条件：取得 CHI E.b 与 OpenLLC 事务义务表。
- id: M-L3MISS-RELATION
  scenario: S-L3MISS-HITMISS
  checkpoint: CK-L3MISS
  outcome: io_l3Miss 组合电平等于独立模型预测的『存在 valid 且 is_miss 的 respInfo』，并在 miss 项释放后回到 0
  status: planned
- id: M-L3MISS-MIXED
  scenario: S-L3MISS-MIXED
  checkpoint: CK-L3MISS
  outcome: hit/miss 混合在途时 io_l3Miss 仅由 miss 项决定，释放顺序变化下仍与独立模型一致
  status: planned
- id: M-L3MISS-SAMPLE
  scenario: S-L3MISS-MIXED
  checkpoint: CK-L3MISS
  outcome: 外部消费者采样拍与『是否代表全部 miss』语义
  status: gap
  reason: 仅能观察 1-bit OR，逐项原因不可见；消费者采样拍与语义未定义（OBS-07/O-6）；关闭条件：上层消费者书面定义采样拍与语义。
- id: M-SNPMASK-FORMULA
  scenario: S-SNPMASK-LEVEL
  checkpoint: CK-SNPMASK
  outcome: io_snpMask_0 电平与独立 snpVec 期望一致，并在 snoop 任务撤销后按公式回落（不依赖 io_in_rx_snp_valid 门控）
  status: planned
- id: M-SNPMASK-SAMPLE
  scenario: S-SNPMASK-LEVEL
  checkpoint: CK-SNPMASK
  outcome: io_snpMask_0 的采样拍与多 peer 扩展语义
  status: gap
  reason: 无 valid 门控导致该位不能单独判定伴随有效 snoop；采样拍与多 peer 扩展语义未定义（OBS-06/O-6）；关闭条件：上层消费者定义采样拍与多 peer 语义。
- id: M-CLK-RST-VALID-IDLE
  scenario: S-CLK-RST-IDLE
  checkpoint: CK-CLK-RST
  outcome: 空闲态复位断言期间顶层输出 valid（io_in_rx_rsp/dat/snp、io_out_tx_req/dat）均为 0
  status: planned
- id: M-CLK-RST-RELEASE
  scenario: S-CLK-RST-IDLE
  checkpoint: CK-CLK-RST
  outcome: 释放后按独立预期逐步恢复，首个合法请求在有限窗口内正常处理
  status: planned
- id: M-CLK-RST-VALID-ASYNC
  scenario: S-CLK-RST-INFLIGHT
  checkpoint: CK-CLK-RST
  outcome: 在途态异步复位断言后外部通道 valid 无需等待时钟沿即清零
  status: planned
- id: M-CLK-RST-INTERNAL
  scenario: S-CLK-RST-INFLIGHT
  checkpoint: CK-CLK-RST
  outcome: RXREQ id_pool、RequestBuffer、MainPipe、各 16 项表、TXDAT_4 缓冲、DataStorage 写缓冲/读流水、目录 resetIdx/resetFinish 的内部清零
  status: gap
  reason: 内部复位状态无导出端口（OBS-12），仅经输出 valid 与后续行为间接观察，未证明；关闭条件：独立复位合同或允许的内部不变量检查。
- id: M-CLK-RST-ARRAY
  scenario: S-CLK-RST-INFLIGHT
  checkpoint: CK-CLK-RST
  outcome: 数据阵列内容在复位后的终态
  status: gap
  reason: 数据阵列内容不复位，复位后未写地址内容未知，不能断言为固定值（OBS-01 范围）；关闭条件：独立合同定义阵列初始化/复位语义。
- id: M-RST-SWEEP-GATE
  scenario: S-RST-SWEEP-WINDOW
  checkpoint: CK-RST-SWEEP
  outcome: 复位释放后独立模型预测的 sweep 窗口内无目录读驱动的下游/上游活动；窗口结束后合法请求在有限时间内被推进
  status: planned
- id: M-RST-SWEEP-ENTRY
  scenario: S-RST-SWEEP-WINDOW
  checkpoint: CK-RST-SWEEP
  outcome: sweep 期间 io_in_tx_req 仍可接受并缓存请求，无丢失/重复
  status: planned
- id: M-RST-SWEEP-EXACT
  scenario: S-RST-SWEEP-WINDOW
  checkpoint: CK-RST-SWEEP
  outcome: sweep 精确拍数、resetFinish 时序与首请求保证
  status: gap
  reason: resetIdx/resetFinish 无导出，sweep 精确拍数与首请求保证未独立确认（OBS-12/O-4）；关闭条件：系统/设计 owner 确认复位时序与首请求保证。
- id: M-RST-INFLIGHT-NEW
  scenario: S-RST-INFLIGHT-RECOVER
  checkpoint: CK-RST-INFLIGHT
  outcome: 复位释放 sweep 完成后提交的新事务在有限窗口内正确完成，身份与数据不与旧事务混淆
  status: planned
- id: M-RST-INFLIGHT-VALID
  scenario: S-RST-INFLIGHT-RECOVER
  checkpoint: CK-RST-INFLIGHT
  outcome: 复位断言后外部通道 valid 清零，不出现旧事务的孤立/残留响应
  status: planned
- id: M-RST-INFLIGHT-CANCEL
  scenario: S-RST-INFLIGHT-RECOVER
  checkpoint: CK-RST-INFLIGHT
  outcome: 在途请求/未完成内存事务/snoop 的取消、丢弃或保留终态及复位生效沿
  status: gap
  reason: 在途取消/保留终态与复位生效沿未由独立合同定义（O-4, basis open）；保留 FAIL/INCOMPLETE，不得判定 PASS；关闭条件：系统/设计 owner 书面确认复位取消合同。
scenarios:
- id: S-REQ-HS-ONE
  requirement: FC-REQ-HS
  stimulus: reset 释放且目录 sweep 完成后，上游请求生产者在 io_in_tx_req_valid=1 时驱动一笔合法 CHI 请求；观察 io_in_tx_req_ready，在 clock 上升沿 valid&&ready
    记为一次受理。
  expected: 该请求恰好在一次上升沿被受理；其后在下游/上游通道按独立预期结清一次，不出现额外响应，也不得静默丢失。
  oracle: 独立输入请求台账（OR-1）记录接受时刻与身份，与端口握手快照逐笔比较。
  completion: 观察到一次 io_in_tx_req valid&&ready 受理，并在下游/上游有限窗口内完成该请求的外部结果结清后判定；窗口内无额外输出。
  status: active
- id: S-REQ-HS-FULL
  requirement: FC-REQ-HS
  stimulus: 对下游 io_out_tx_req_ready 与上游 io_in_rx_rsp_ready 施加背压使请求无法结清，从而让入口缓冲被占用至 8 项全有效；随后继续在 io_in_tx_req_valid=1 驱动第 9
    笔合法请求若干拍；再解除背压排空。
  expected: 缓冲填满后 io_in_tx_req_ready 组合为 0，第 9 笔在该拍不被受理且缓冲内容不变；ready=0 期间不记录任何受理；背压解除排空后 ready 恢复，第 9 笔仅在恢复后的 valid&&ready
    上升沿被接受一次；全部已接受请求最终逐笔结清且无丢失、重复。
  oracle: 独立输入请求台账（OR-1）与缓冲占用模型（容量 8），仅基于端口 ready/valid 与请求历史。
  completion: 观察到 ready 由 1 变 0（满）与恢复、第 9 笔仅一次握手，并在排空后有限窗口内确认所有已接受请求结清、无额外响应。
  status: active
- id: S-REQ-DECODE-SPLIT
  requirement: FC-REQ-DECODE
  stimulus: 以合法 48-bit 地址发起请求，使 set 低/高位、bank 0..3、tag 高位与 addr[5:0]/addr[5:3] 各取可区分值，并配合可控目录/下游模型触发 downstream req 与 snoop
    输出。
  expected: 下游 io_out_tx_req 地址为 {addr[47:21],addr[20:8],addr[7:6],6'h0}（低 6 位为 0），snoop io_in_rx_snp 地址为 {addr[47:6],3'b000}（低
    3 位为 0 且请求 addr[5:3] 不出现）；可见字段与独立切分公式逐位一致。
  oracle: 独立地址切分算术（OR-2）：tag=addr[47:21]、set=addr[20:8]、bank=addr[7:6]、off=addr[5:0]；仅对可见地址投影比较。
  completion: 在每次 io_out_tx_req/io_in_rx_snp 握手沿比较可见地址字段并核对每笔访问在有限窗口内结清；内部 set/tag 与 client 目录索引作为 M-REQ-DECODE-INTERNAL gap
    记录。
  status: active
- id: S-REQ-ID-BANK
  requirement: FC-REQ-ID
  stimulus: reset 释放后按 bank 0..3 与不同 id_pool 值（低/中/高区间）以合法请求驱动 io_in_tx_req_valid，逐笔受理并在有限窗口内结清，保持同时在途不超过各表容量。
  expected: 每次受理按独立计数模型预测 reqID 投影：下游非数据读请求 txnID、snoop txnID、响应/数据 dbID=reqID（数据读路径下游 txnID 保留原 txnID、dbID=reqID）；bank 位与
    id_pool 递增在投影中可见，无身份错配或碰撞。
  oracle: 独立 9-bit id_pool 计数模型（OR-3）：每次握手 id_pool+1 mod 512，reqID={1'b0,addr[7:6],id_pool[8:0]}。
  completion: 对 bank 0..3 与各 id_pool 区段的每笔事务，在对应下游/snoop/上游握手沿核对投影并与独立台账配对，有限窗口内全部结清。
  status: active
- id: S-REQ-ID-WRAP
  requirement: FC-REQ-ID
  stimulus: reset 释放后分批受理并结清请求，累计跨过 512 次受理（覆盖 id_pool=510/511/0/1 边界）；每批在途有界，bank 位随地址变化。
  expected: 第 512 次受理后 id_pool 回绕到 0，回绕前后投影仍与独立计数模型一致；每笔事务用身份可唯一配对，不出现投影碰撞或错配。
  oracle: 独立 9-bit id_pool 计数模型（OR-3）预测跨回绕边界投影；身份以输入台账为准。
  completion: 完整跑过 512+ 次受理与结清，记录回绕前后投影并确认有限窗口内无未结清/错配事务。
  status: active
- id: S-REQ-PASS-FIELDS
  requirement: FC-REQ-PASS
  stimulus: 对每类已分类 opcode 发送带不同 tgtID/srcID/txnID/size/attr 的合法请求，并对下游 io_out_tx_req_ready 施加随机/定向背压后恢复。
  expected: io_out_tx_req 在握手沿满足 addr[5:0]=0、size=3'h6、txnID=reqID、order=0、非数据读路径 memAttr 清零，下游 opcode 按路径取
    7'h1D 或 7'h4；背压期间 valid/payload 保持稳定，每笔仅一次握手；上游 io_in_rx_rsp/dat 的 tgtID/srcID/txnID 与输入请求身份一致。请求侧 homeNID 无顶层端口，不作顶层 expected。
  oracle: 独立请求台账（OR-1）与独立可导出字段改写模型（基于设计规格推断改写规则）；请求侧 homeNID 与 opcode 语义正确性分别由 OBS-14/M-REQ-PASS-SEMANTICS gap 保留。
  completion: 对每个合法样本在 io_out_tx_req 与上游输出握手沿快照全部可导出字段并比较，确认每笔请求有限窗口内结清、无额外输出；请求侧 homeNID 保持未验证。
  status: active
- id: S-REQ-HAZARD-SET
  requirement: FC-REQ-HAZARD
  stimulus: 背靠背/并发提交同 set[10:0] 不同 tag 的请求与同完整地址的请求，并在部分请求在途时继续提交新请求。
  expected: 外部不出现并发破坏：下游请求/写数据与上游响应/数据逐笔与输入台账一致，无丢失、无重复、无身份错配；同 set/同地址请求在外部表现为安全串行化且全部结清。
  oracle: 独立保序/冲突模型（OR-8）与输入请求台账（OR-1）按身份逐笔核对。
  completion: 有限窗口内全部已接受请求结清且无额外响应/数据；内部阻塞原因与精确阻塞条件由 M-REQ-HAZARD-INTERNAL gap 保留。
  status: active
- id: S-REQ-HAZARD-MEM
  requirement: FC-REQ-HAZARD
  stimulus: 先让一笔 7'h1D 写内存类请求进入 memInfo 在途状态，再提交同 {tag,set} 的新写/clean 请求与读请求。
  expected: 不产生重复下游写请求；每笔请求的下游请求与上游响应次数、顺序与独立并发计数模型一致，结果正确结清。
  oracle: 独立并发/保序计数模型（OR-8）按输入台账预测每笔外部后果次数。
  completion: 在有限窗口内确认所有已接受请求结清且无重复下游写/孤立响应；bypass/fakeRsp 内部路径作为 gap 记录。
  status: active
- id: S-DIR-READ-HIT-MISS
  requirement: FC-DIR-READ
  stimulus: reset+sweep 完成后对冷目录地址发起合法读类请求（触发下游读请求与回填），待回填完成后再对同一地址发起同类型访问。
  expected: 冷访问触发一次下游读请求并完成回填；回填后同地址访问不再触发新的下游读请求且返回一致数据；每次访问恰好一次结清、无额外响应。
  oracle: 独立缓存状态模型（OR-4，由接口语义推导的 miss->回填->hit 状态）比较可见后果。
  completion: 观察到冷 miss 的下游读与回填、随后命中无再读，且两次访问在有限窗口内结清；内部 way/meta 作为 gap。
  status: active
- id: S-DIR-READ-WAYS
  requirement: FC-DIR-READ
  stimulus: 对同一 self set 以 16 个不同 tag 的合法请求依次填充全部 16 路，再访问第 17 个不同 tag。
  expected: 前 16 路填充成功且各自可见后果正确；第 17 个触发替换，外部可见写回/下游读/响应无丢失、无错配；每笔访问有限窗口内结清。
  oracle: 独立缓存状态模型（OR-4）预测 16 路容量与替换的可见后果；精确 replacer 选择由 gap 保留。
  completion: 逐笔对账 16 次填充与第 17 次替换的下游/上游握手结果，确认有限窗口内无未结清。
  status: active
- id: S-DIR-READ-CLIENT-WAYS
  requirement: FC-DIR-READ
  stimulus: 通过合法请求序列在同一 clients_set=addr[18:8] 下构造 10 路不同 clients_tag 的共享/peer 命中条目，再访问第 11 个不同 tag；具体共享态条件按推断的目录写回语义构造并在后续以
    O-2 复核。
  expected: 第 10 路填充后第 11 路触发 client 目录替换，peer 命中/snoop 的可见后果与独立状态模型一致；无额外 snoop 或响应。
  oracle: 独立缓存状态模型（OR-4，含 client 10 路容量与 peer 命中可见后果）；client 内部 meta/way 作为 gap。
  completion: 观察到 10 路填充与第 11 路替换的可见 peer/snoop 行为，且每笔访问有限窗口结清。
  status: active
- id: S-DIR-READ-WRITE-CONFLICT
  requirement: FC-DIR-READ
  stimulus: 在先一请求触发目录写回的同拍/相邻拍，向同一 set 提交另一合法请求，随后再访问受影响的同地址。
  expected: 目录写回同拍读被阻塞但请求不丢失；后续同地址访问看到更新后的命中/写回行为，与独立状态模型一致，无重复/错配。
  oracle: 独立缓存状态模型（OR-4）与输入台账（OR-1）预测更新后的可见命中/写回后果。
  completion: 在有限窗口内确认两笔请求均结清、后续访问可见更新行为且无额外输出。
  status: active
- id: S-DIR-UPDATE-CLEAN
  requirement: FC-DIR-UPDATE
  stimulus: 先以合法写类请求建立 clean line，再分别发送 cleanShared(7'h8)/cleanInvalid(7'h9)/makeInvalid(7'hA) 请求，随后对同一地址发起访问。
  expected: 各 opcode 的可见后果（是否产生下游写回/请求、是否 snoop、后续命中/替换行为）与独立一致性状态模型一致；每笔请求恰好一次结清，无重复写回或额外响应。
  oracle: 独立一致性状态模型（OR-4）；opcode 动作语义为候选（O-1/O-2）。
  completion: 对三类 clean 操作与随后同地址访问逐笔在握手沿比较可见后果并确认有限窗口结清。
  status: active
- id: S-DIR-UPDATE-DIRTY
  requirement: FC-DIR-UPDATE
  stimulus: 以合法写路径在上游建立可区分的 512-bit dirty line，再发送 clean/cleanInvalid(7'h8/7'h9)（或触发写回的相关合法请求），随后访问同地址。
  expected: dirty line 的清理触发恰好一次下游写回，io_out_tx_dat 两拍数据与独立写入历史逐字节一致；后续同地址行为与独立状态模型一致，无重复写回/额外响应。
  oracle: 独立一致性状态模型（OR-4）与独立 512-bit 写入历史（OR-5）。
  completion: 在下游写数据握手沿逐字节比较数据，确认写回一次、后续访问一致且有限窗口结清。
  status: active
- id: S-DIR-UPDATE-EXCL
  requirement: FC-DIR-UPDATE
  stimulus: 在 clean/dirty line 上分别发送 readUnique(7'h7)/makeUnique(7'hC)/readNotSharedDirty(7'h26) 合法请求，并配合可控 peer/下游模型。
  expected: 各请求的可见后果（snoop 生成、下游请求、后续命中与共享态）与独立状态模型一致；无重复/孤立 snoop 或响应，每笔有限窗口结清。
  oracle: 独立一致性状态模型（OR-4）；opcode 语义与 client 写回为候选（O-1/O-2）。
  completion: 对三类 exclusive/read 请求逐笔在上下游握手沿比较可见后果并确认结清。
  status: active
- id: S-DIR-UPDATE-STASH
  requirement: FC-DIR-UPDATE
  stimulus: 对可命中地址发送 stashOnceShared(7'h22) 合法请求，随后对同一地址再做一次访问。
  expected: stash 相关可见行为（回填数据、后续访问的 stash/写回后果）与独立模型一致，无额外响应；每笔请求有限窗口内结清。
  oracle: 独立一致性状态模型（OR-4）与独立数据历史（OR-5）。
  completion: 观察 stashOnceShared 与后续同地址访问的可见后果并在有限窗口确认结清；stash 内部位为 gap。
  status: active
- id: S-DATA-ARRAY-WRITE-READ
  requirement: FC-DATA-ARRAY
  stimulus: 经合法写路径写入与 0/全 1 可区分的 512-bit line 到某 {way,set}，在写后旁路窗口、1 拍后与若干拍后分别读回同一地址。
  expected: 每次读回返回最新写入的 512-bit line，逐字节与独立写入历史一致；io_in_rx_dat 两拍顺序为 dataID=00 后 10，无旧值或丢拍。
  oracle: 独立 512-bit 写入历史（OR-5）。
  completion: 对旁路窗口与后续读回逐字节比较并确认两拍 dataID 顺序正确、有限窗口内结清。
  status: active
- id: S-DATA-ARRAY-RESET-UNINIT
  requirement: FC-DATA-ARRAY
  stimulus: reset 释放后（sweep 完成）对从未写入过的地址发起合法读类请求；不预置该地址数据。
  expected: 读路径按协议返回两拍并有限窗口内结清；因复位不清阵列内容，读出数据视为未知，不得断言为 0 或任何常量，也不得因此判失败。
  oracle: 独立未知值策略（OR-5 仅对已知写入历史比较；未写地址不设内容期望）。
  completion: 确认读响应两拍协议/保持/有界完成成立即完成该场景；具体内容不作 PASS 依据，内部阵列状态为 gap。
  status: active
- id: S-OPCODE-CLASS-READ
  requirement: FC-OPCODE-CLASS
  stimulus: 对 readUnique(7'h7)/readNotSharedDirty(7'h26)/makeUnique(7'hC) 各至少一个合法请求，配合可控目录初态与下游/peer 响应模型。
  expected: 每类请求产生可观察外部后果（下游 io_out_tx_req opcode∈{7'h4,7'h1D}、io_out_tx_dat 如适用、io_out_rx_rsp/dat 输入对应、io_in_rx_snp 与 io_in_rx_rsp/dat
    输出）且类别与独立候选动作表一致；无静默丢弃，有限窗口结清。
  oracle: 独立候选 opcode 动作表（OR-6，源自 RTL 推断，待 O-1/O-2 确认）。
  completion: 对三类读请求逐笔在上下游握手沿比较可见操作类别与顺序，并确认有限窗口结清；语义正确性 gap 保留。
  status: active
- id: S-OPCODE-CLASS-CLEAN
  requirement: FC-OPCODE-CLASS
  stimulus: 对 cleanShared(7'h8)/cleanInvalid(7'h9)/makeInvalid(7'hA) 各至少一个合法请求，配合可控 clean/dirty 目录初态与下游模型。
  expected: 可见操作类别（下游写回/请求、snoop、上游响应；不期望上游数据拍）与候选动作表一致；无静默丢弃或额外响应，有限窗口结清。
  oracle: 独立候选 opcode 动作表（OR-6）。
  completion: 对三类 clean/invalid 请求逐笔比较可见操作类别与顺序，并确认有限窗口结清。
  status: active
- id: S-OPCODE-CLASS-WRITE
  requirement: FC-OPCODE-CLASS
  stimulus: 对 writeCleanFull(7'h17)/writeBackFull(7'h1B)/writeEvictOrEvict(7'h42) 各至少一个合法请求，配合上游数据输入（如适用）与可控下游模型。
  expected: 可见操作类别（下游请求/写数据两拍、上游响应）与候选动作表一致；写数据完整两拍无丢拍，无静默丢弃，有限窗口结清。
  oracle: 独立候选 opcode 动作表（OR-6）与独立 512-bit 数据历史（OR-5）。
  completion: 对三类写请求逐笔比较下游/上游可见类别与数据两拍，并确认有限窗口结清。
  status: active
- id: S-OPCODE-CLASS-STASH-REL
  requirement: FC-OPCODE-CLASS
  stimulus: 对 stashOnceShared(7'h22)/releaseReq(7'hD) 各至少一个合法请求，配合可控 snoop 数据与下游模型。
  expected: 可见操作类别（snoop、回填、下游请求、上游响应）与候选动作表一致；无孤立 snoop/响应，有限窗口结清。
  oracle: 独立候选 opcode 动作表（OR-6）。
  completion: 对两类请求逐笔比较可见操作类别与顺序，并确认有限窗口结清。
  status: active
- id: S-OPCODE-UNKNOWN-PENDING
  requirement: FC-OPCODE-UNKNOWN
  stimulus: 等待独立 CHI E.b / OpenLLC 合同确认未分类 opcode 的合法输入域与预期响应；当前不向 io_in_tx_req 驱动任何不在 11 个已分类集合内的 opcode。
  expected: 尚未定义；当前无法判定，不得把未分类 opcode 的 RTL 行为当作正确或错误。
  oracle: 缺少独立 opcode 合同（O-1/O-2），尚未建立 oracle。
  completion: 取得合同确认后定义合法激励、expected 与有限窗口完成义务并补充成对实验；在此之前保持 gap。
  status: deferred
  reason: 未分类 opcode 的合法输入域与预期响应缺少独立合同；不得将其作为合法激励或判定 PASS；关闭条件：CHI E.b/OpenLLC 合同确认后补定向实验。
- id: S-REFILL-DOWNSTREAM
  requirement: FC-REFILL
  stimulus: 冷目录/未初始化数据阵列对同一地址发起读类合法请求触发下游读；下游模型通过 io_out_rx_dat 返回两拍数据，覆盖正常顺序与 dataID 乱序到达，并施加下游背压。
  expected: RefillUnit 汇聚两拍为 512-bit line 并经 io_in_rx_dat（dataID 00 后 10）逐字节一致交付；一次 miss 恰好一次下游读与一次上游数据交付，无重复或额外响应。
  oracle: 独立下游读数据历史（OR-7）与独立 512-bit 数据历史（OR-5）。
  completion: 观察到下游两拍（含乱序）组装完成、上游两拍数据一致且恰好一次结清；有限窗口内无未结清回填或额外响应。
  status: active
- id: S-REFILL-STASH
  requirement: FC-REFILL
  stimulus: 对可命中/替换地址发起 stashOnceShared(7'h22) 合法请求，上游模型经 io_in_tx_dat 返回两拍 snoop 数据，并经 io_in_tx_rsp(7'h1) 返回 snoop 回执；覆盖
    MemUnit bypass 数据路径与 snoop 回执先后。
  expected: 回填在匹配 txnID 的 snoop 回执后才完成，不提前交付上游数据/响应；上游/bypass 两拍数据组装为 512-bit line 且逐字节一致，每笔请求恰好一次结清。
  oracle: 独立上游数据历史（OR-5）与独立响应配对/回执模型（OR-7）。
  completion: 确认回执前无提前交付、回执后数据一致且有限窗口结清；来源优先级与取消行为为 gap。
  status: active
- id: S-REFILL-CAPACITY
  requirement: FC-REFILL
  stimulus: 连续提交多笔需要回填的合法请求，使在途回填项接近 16 项上限，并对 io_out_tx_req/io_in_rx_dat 施加背压后恢复。
  expected: 各笔回填按身份逐笔结清，无丢失、重复或身份错配；有限窗口内全部完成，不构造超过 16 项的非法激励。
  oracle: 独立输入台账（OR-1）与并发计数模型（OR-8）。
  completion: 记录回填占用从低到接近 16 的过程，并确认背压解除后所有在途回填与请求在有限窗口结清。
  status: active
- id: S-MEM-REQ-BASIC
  requirement: FC-MEM-REQ
  stimulus: 触发需要下游内存访问的合法请求（如读 miss 与写/clean 类），在 io_out_tx_req_ready=1 时观察下游请求握手。
  expected: io_out_tx_req 握手沿 addr[5:0]=0、size=3'h6、opcode∈{7'h4,7'h1D} 及身份字段与独立模型一致；每笔事务恰好一次下游请求，无重复或丢发。
  oracle: 独立事务模型（OR-1）与候选 opcode 动作表（OR-6）预测下游字段与次数。
  completion: 在每次 io_out_tx_req 握手沿比较全部字段并核对每笔事务有限窗口内结清。
  status: active
- id: S-MEM-REQ-BACKPRESSURE
  requirement: FC-MEM-REQ
  stimulus: 连续提交多笔需要下游访问的合法请求，并对 io_out_tx_req_ready 做拉低/恢复序列（含接近 16 项在途上限）。
  expected: ready=0 期间 io_out_tx_req_valid/payload 保持稳定；每笔事务恰好一次握手；同时在途不超过 16 项；背压解除后有限窗口内全部结清、无丢失/重复/超发。
  oracle: 独立输入台账（OR-1）与在途上限模型（容量 16）。
  completion: 逐拍核对背压保持与握手次数，并确认全部在途事务有限窗口结清；满时静默丢弃行为为 gap。
  status: active
- id: S-MEM-DAT-TWO-BEATS
  requirement: FC-MEM-DAT
  stimulus: 触发需要向下游写数据的合法请求，携带可区分 512-bit line，在 io_out_tx_dat_ready=1 时接收两拍。
  expected: 两拍依次为 dataID=2'b00 与 2'b10，be=32'hFFFFFFFF，512-bit data 与独立写入历史逐字节一致，每拍 32 字节 dataCheck 为 ~^，opcode=chiOpcode[3:0]，dataSource={1'b0,fwdState}；无丢拍、重复拍或额外数据拍。
  oracle: 独立 512-bit 写入历史（OR-5）与逐字节校验算法。
  completion: 在两次 io_out_tx_dat 握手沿比较全部字段并确认该任务恰好两拍、有限窗口内结清。
  status: active
- id: S-MEM-DAT-BACKPRESSURE
  requirement: FC-MEM-DAT
  stimulus: 对 io_out_tx_dat_ready 在首拍、拍间与末拍施加背压并恢复，覆盖多个下游写任务。
  expected: valid=1 && ready=0 期间 payload 逐拍保持稳定；每任务两拍恰好一次成交，无丢拍/重复拍/额外拍，两拍内容正确。
  oracle: 独立 512-bit 写入历史（OR-5）与端口背压保持不变量。
  completion: 确认每类背压位置下 payload 稳定、两拍完整且有限窗口内结清。
  status: active
- id: S-MEM-DAT-CONSECUTIVE
  requirement: FC-MEM-DAT
  stimulus: 背靠背提交两个需要下游写数据的合法请求，并在首任务末拍握手同拍尝试接受新任务，另一组在缓冲空时接受。
  expected: 两笔 line 各自完整两拍输出、身份与数据不串扰；空或末拍握手同拍接受均与独立模型一致，无丢拍或重复。
  oracle: 独立 512-bit 写入历史（OR-5）与任务接受历史（OR-1）。
  completion: 确认两组时序下两笔 line 均两拍完整且有限窗口结清。
  status: active
- id: S-MEM-RSP-READ
  requirement: FC-MEM-RSP
  stimulus: 发起需要下游读数据的合法请求，在对应下游读请求握手后由下游模型通过 io_out_rx_dat 返回两拍匹配 txnID 的数据（含延迟到达与 dataID 顺序变化）。
  expected: DUT 按 txnID/dataID 配对两拍并组装；上游数据交付与独立下游数据历史逐字节一致，每笔在途事务恰好结清一次，无重复结清。
  oracle: 独立下游响应配对模型（OR-7）与独立数据历史（OR-5）。
  completion: 在 io_in_rx_dat 握手沿比较组装数据与两拍顺序，并确认该事务有限窗口内结清。
  status: active
- id: S-MEM-RSP-ACK
  requirement: FC-MEM-RSP
  stimulus: 发起需要下游响应确认的写/clean 类合法请求，在下游请求握手后由下游模型通过 io_out_rx_rsp 返回匹配 txnID 的响应。
  expected: 匹配响应使对应在途事务恰好结清一次，并推进上游 io_in_rx_rsp/dat 交付；无重复结清或额外响应。
  oracle: 独立响应配对模型（OR-7）与输入台账（OR-1）。
  completion: 确认下游响应后事务结清一次且上游交付完成，有限窗口内无额外响应。
  status: active
- id: S-MEM-RSP-MULTI
  requirement: FC-MEM-RSP
  stimulus: 同时保持多笔（≥2）不同 txnID 的下游在途事务，并按交错顺序、不同延迟返回 io_out_rx_rsp/io_out_rx_dat（两拍、opcode 不同）。
  expected: DUT 按 txnID 与 dataID 逐笔正确配对与组装，无错配；所有事务有限窗口内各结清一次，无重复结清或孤立交付。
  oracle: 独立下游响应配对模型（OR-7）与按 txnID 编号的输入台账（OR-1）。
  completion: 逐笔核对多交错/延迟响应的配对与结清状态，确认有限窗口内全部完成；未匹配响应保持 gap/域外。
  status: active
- id: S-MEM-BYPASS-WRITE
  requirement: FC-MEM-BYPASS
  stimulus: 先建立同 {tag,set} 的 7'h1D 写内存类在途项，在其未完成时提交同地址写/clean 类合法请求。
  expected: 同 {tag,set} 7'h1D 在途时新同地址请求不产生重复下游写请求；下游写请求与上游响应次数、顺序与独立并发计数模型一致，结果正确结清。
  oracle: 独立并发计数模型（OR-8）与输入台账（OR-1）。
  completion: 在有限窗口内确认两笔请求结清、下游写次数与上游响应次数符合预期且无重复；内部 bypass/fakeRsp 为 gap。
  status: active
- id: S-MEM-BYPASS-READ
  requirement: FC-MEM-BYPASS
  stimulus: 在 7'h1D 写内存事务未完成时提交同地址读请求（urgentRead 竞争）。
  expected: 读请求在有限窗口内正确完成，只产生一次外部后果且数据一致；无重复下游写或孤立响应。
  oracle: 独立并发计数模型（OR-8）与独立数据历史（OR-5）。
  completion: 确认读请求完成、数据与独立历史一致且无重复外部后果；同地址合并/串行期望为 gap。
  status: active
- id: S-RSP-CHAN-BASIC
  requirement: FC-RSP-CHAN
  stimulus: 触发多类需要向上游响应的合法请求，在 io_in_rx_rsp_ready=1 时观察 io_in_rx_rsp 输出。
  expected: 每笔请求在 io_in_rx_rsp 握手沿恰好产生一次身份匹配的响应（tgtID/srcID/txnID 与输入台账一致，opcode 取低 5 位）；无漏响应、重复响应或额外响应。
  oracle: 独立请求台账（OR-1）与义务台账（OR-9）。
  completion: 逐笔配对响应身份与次数并在有限窗口确认全部请求结清；响应码字段语义为 gap。
  status: active
- id: S-RSP-CHAN-BACKPRESSURE
  requirement: FC-RSP-CHAN
  stimulus: 在上游 io_in_rx_rsp_valid=1 时拉低 io_in_rx_rsp_ready 若干拍再恢复。
  expected: ready=0 期间 valid/payload 逐拍保持稳定；每笔响应仅在握手沿成交一次，无丢响应或重复响应。
  oracle: 端口背压保持不变量与独立请求台账（OR-1）。
  completion: 记录背压区间每拍快照确认稳定，恢复后确认响应恰好一次且有限窗口结清。
  status: active
- id: S-RSP-CHAN-AGG
  requirement: FC-RSP-CHAN
  stimulus: 同时激活多笔需要响应的请求，使 ≥2 个响应同拍就绪并具有不同 resp/fwdState/dbID，同时施加短背压。
  expected: 按身份逐笔交付响应，不同响应字段不串扰，无重复、丢失或错配；每笔请求恰好一次响应，有限窗口结清。
  oracle: 独立义务台账（OR-9）与输入台账（OR-1）。
  completion: 逐拍核对同拍就绪响应的身份与字段归属并确认全部结清。
  status: active
- id: S-DAT-CHAN-BASIC
  requirement: FC-DAT-CHAN
  stimulus: 对已写入可区分 512-bit line 的地址发起命中读类合法请求，在 io_in_rx_dat_ready=1 时接收两拍上游数据。
  expected: io_in_rx_dat 先 dataID=2'b00 后 2'b10，be=32'hFFFFFFFF，512-bit data 与独立写入历史逐字节一致，每拍 dataCheck 为逐字节 ~^，opcode=chiOpcode[3:0]，dataSource={1'b0,fwdState}；无丢拍/重复/额外拍。
  oracle: 独立 512-bit 写入历史（OR-5）与逐字节校验算法。
  completion: 在两次 io_in_rx_dat 握手沿比较全部字段并确认恰好两拍、有限窗口结清。
  status: active
- id: S-DAT-CHAN-BACKPRESSURE
  requirement: FC-DAT-CHAN
  stimulus: 对 io_in_rx_dat_ready 在首拍、拍间与末拍施加背压并恢复，覆盖多个上游数据任务。
  expected: ready=0 期间 valid/payload 逐拍保持稳定；每任务两拍恰好一次成交，无丢拍/重复拍/额外拍，内容正确。
  oracle: 独立 512-bit 写入历史（OR-5）与背压保持不变量。
  completion: 确认各背压位置下 payload 稳定、两拍完整且有限窗口结清。
  status: active
- id: S-DAT-CHAN-CONSEC
  requirement: FC-DAT-CHAN
  stimulus: 背靠背发起两个命中读类合法请求，使第二个数据任务在首任务末拍握手同拍接受，并与缓冲空接受情形对照。
  expected: 两笔 line 各两拍完整、身份与数据不串扰；末拍同拍接受与空缓冲接受均与独立模型一致，无丢拍或重复。
  oracle: 独立 512-bit 写入历史（OR-5）与任务接受历史（OR-1）。
  completion: 确认两组时序下两笔 line 两拍完整且有限窗口结清。
  status: active
- id: S-SNP-CHAN-BASIC
  requirement: FC-SNP-CHAN
  stimulus: 通过合法请求建立 peer 命中或替换触发 snoopTask 的目录状态，在 io_in_rx_snp_ready=1 时观察 io_in_rx_snp。
  expected: io_in_rx_snp 地址为 {addr[47:6],3'b000}（低 3 位为 0、请求 addr[5:3] 不出现）；txnID/fwdNID/fwdTxnID/opcode[4:0]/doNotGoToSD/retToSrc
    与触发事务身份配对；每个 snoopTask 恰好一次、无额外 snoop。
  oracle: 独立 snoop 期望（OR-1/OR-6 候选）。
  completion: 在每个 io_in_rx_snp 握手沿比较全部字段并确认有限窗口内每个 snoopTask 一次且无额外 snoop；snoop 字段语义为 gap。
  status: active
- id: S-SNP-CHAN-BACKPRESSURE
  requirement: FC-SNP-CHAN
  stimulus: 在 io_in_rx_snp_valid=1 时拉低 io_in_rx_snp_ready 若干拍再恢复。
  expected: ready=0 期间 valid/payload 稳定；snoop 仅在握手沿成交一次，无丢 snoop 或重复 snoop。
  oracle: 背压保持不变量与独立 snoop 期望（OR-1）。
  completion: 记录背压区间每拍快照确认稳定，恢复后确认一次成交且有限窗口结清。
  status: active
- id: S-SNP-CHAN-MULTI
  requirement: FC-SNP-CHAN
  stimulus: 构造背靠背多个 snoopTask（≥2）并使 io_in_rx_snp 通道出现连续任务。
  expected: 每个 snoopTask 在有限窗口内恰好一次输出，身份与地址映射正确，无丢失、重复或错配。
  oracle: 独立输入台账（OR-1）与详细 snoop 期望（OR-6 候选）。
  completion: 逐任务核对输出次数与身份并在有限窗口确认全部输出。
  status: active
- id: S-SNP-RSP-ACK
  requirement: FC-SNP-RSP
  stimulus: 在 snoop 在途时由上游模型通过 io_in_tx_rsp 返回匹配 txnID、opcode 7'h1 的回执。
  expected: 收到匹配回执后 DUT 推进后续上游响应/数据交付，交付时刻不早于回执；每笔请求恰好一次最终交付，无重复或丢失。
  oracle: 独立 snoop 事务模型（OR-7/OR-9）。
  completion: 确认回执前无提前交付、回执后有限窗口内恰好一次最终交付。
  status: active
- id: S-SNP-RSP-COMPACK
  requirement: FC-SNP-RSP
  stimulus: 在 snoop 在途时由上游模型通过 io_in_tx_rsp 返回匹配 txnID、opcode 7'h2 的 compack 回执。
  expected: 收到匹配 compack 后完成 comp/最终响应交付，恰好一次、无重复/丢失。
  oracle: 独立 snoop 事务模型（OR-7/OR-9）。
  completion: 确认 compack 后有限窗口内恰好一次最终交付且无额外输出。
  status: active
- id: S-SNP-RSP-DATA
  requirement: FC-SNP-RSP
  stimulus: 在 snoop 在途时由上游模型通过 io_in_tx_dat 返回匹配 txnID、opcode 7'h1 的两拍数据（可乱序 dataID）。
  expected: DUT 按 dataID[1] 累积两拍，数据与独立上游历史一致；每笔数据交付恰好一次，无丢拍/重复拍/错位。
  oracle: 独立上游数据历史（OR-5）与响应配对模型（OR-7）。
  completion: 确认两拍累积与数据一致并有限窗口内结清。
  status: active
- id: S-COMPLETE-FINITE
  requirement: FC-COMPLETE
  stimulus: 提交覆盖已分类 opcode 动作族的混合合法请求序列，并由上游/下游模型在有限时间内按合法时序响应、背压可解除。
  expected: 每笔已接受请求在有限窗口内结清：无悬而未决的下游请求与未回执 snoop，无孤立响应/数据，无重复外部响应，已接受请求无丢失；不判定具体 opcode 响应码/义务数。
  oracle: 独立义务台账（OR-9）与输入/输出端口台账（OR-1）。
  completion: 对每笔已接受请求核对其外部输出（rsp/dat/snp 与下游 req/dat）次数、身份、顺序并确认有限窗口内无未结清/孤立；义务映射保持 gap。
  status: active
- id: S-L3MISS-HITMISS
  requirement: FC-L3MISS
  stimulus: 分别构造仅命中 self 的请求序列与仅 miss 的请求序列，在对应 respInfo 生命周期内逐拍组合采样 io_l3Miss，并在 respInfo 释放后窗口继续采样。
  expected: 仅命中序列 io_l3Miss 保持 0；仅 miss 序列在有效 miss respInfo 存在期间为 1，全部释放后回到 0；与独立模型关系一致。
  oracle: 独立 l3Miss 关系模型（OR-11）与输入命中/miss 历史。
  completion: 在指定拍（含释放后）采样电平并核对独立模型预测，确认有限窗口内回落为 0；采样拍约定为 gap。
  status: active
- id: S-L3MISS-MIXED
  requirement: FC-L3MISS
  stimulus: 构造命中与 miss 同时在途的请求序列，并按不同顺序释放 respInfo 项。
  expected: 存在有效且 is_miss 的 respInfo 时 io_l3Miss 为 1；miss 项全部释放后即使命中项仍在途也为 0；与独立模型一致。
  oracle: 独立 l3Miss 关系模型（OR-11）。
  completion: 覆盖混合与 miss 先释放两种历史，按拍比较电平并确认有限窗口内符合独立模型。
  status: active
- id: S-SNPMASK-LEVEL
  requirement: FC-SNPMASK
  stimulus: 构造需要 snoop 与不需要 snoop 的合法请求，并覆盖 snoop 任务撤销后的周期；逐拍组合采样 io_snpMask_0 与 io_in_rx_snp_valid/ready。
  expected: io_snpMask_0 电平与独立 snpVec 期望一致，在 snoop 任务撤销后按公式回落；不假定其受 io_in_rx_snp_valid 门控。
  oracle: 独立 snpVec 期望公式（OR-10，来源于 RTL 推断）。
  completion: 在全部指定拍采样电平并与独立期望比较，确认撤销后回落；采样拍/多 peer 语义作为 gap。
  status: active
- id: S-CLK-RST-IDLE
  requirement: FC-CLK-RST
  stimulus: 在空闲态断言异步 reset（高有效）并保持若干拍，再释放；释放后等待 sweep 完成并提交首个合法请求。
  expected: 复位断言期间 io_in_rx_rsp/dat/snp_valid 与 io_out_tx_req/dat_valid 均为 0；无虚假输出；释放后无残留，首个合法请求有限窗口内正常处理。
  oracle: 独立复位期望（OR-12）与输入台账（OR-1）。
  completion: 核对复位期间与释放后首拍/首请求的外部输出及有界完成；内部清零为 gap。
  status: active
- id: S-CLK-RST-INFLIGHT
  requirement: FC-CLK-RST
  stimulus: 在请求/下游事务在途状态中，于两时钟沿之间断言异步 reset，保持若干拍后释放，再提交新合法请求。
  expected: 异步复位断言后输出 valid 无需等待时钟沿即清零；释放后无孤立/残留输出，新请求有限窗口内正常完成。
  oracle: 独立异步复位期望（OR-12）。
  completion: 在断言后的组合时刻核对输出 valid 清零，释放后确认新请求结清；内部状态与阵列内容为 gap。
  status: active
- id: S-RST-SWEEP-WINDOW
  requirement: FC-RST-SWEEP
  stimulus: reset 释放后立即提交合法请求（sweep 进行中），并在独立 sweep 上界模型预测窗口（约 8193 拍；client ~2048、self ~8192）结束后再提交合法请求；记录入口接受时刻与首个下游/上游活动时刻。
  expected: sweep 窗口内不出现目录读驱动的下游/上游活动；sweep 期间入口 io_in_tx_req 仍可接受并缓存请求且不丢失/重复；窗口结束后请求在有限时间内被推进并结清。
  oracle: 独立 sweep 时长上界模型（OR-12，client 2048 / self 8192 拍）。
  completion: 记录 sweep 内/窗口后提交两类请求的接受与外部活动时刻，确认无过早目录读活动且窗口后有限时间结清；精确拍数与首请求保证为 gap。
  status: active
- id: S-RST-INFLIGHT-RECOVER
  requirement: FC-RST-INFLIGHT
  stimulus: 在未完成请求、下游在途内存事务与 snoop 同时在途时断言异步 reset，保持后释放；等待 sweep 窗口后提交新合法事务并观测复位前后全部外部通道。
  expected: 复位断言后外部通道 valid 清零，不出现旧事务身份的孤立/残留响应；sweep 完成后新事务在有限窗口内正确完成，身份与数据不与旧事务混淆。
  oracle: 独立复位期望（OR-12）与输入台账（OR-1）。
  completion: 记录复位前后外部通道行为并确认新事务正确结清；在途取消/丢弃/保留终态与生效沿保持 gap（basis open），不判定 PASS。
  status: active
```

## 6. 退出、残余与门禁承接

- 本阶段仅完成“必测场景 + 边界 + 结果域矩阵”的规划；`planned` 单元必须在后续环境/用例阶段实现并在真实 DUT 上由 `ut_check` 按矩阵 id 比较，未执行前不产生 PASS/FAIL。
- 保持 `open`/`inferred`：25 条 FC 仍为 22 inferred / 3 open（FC-OPCODE-UNKNOWN、FC-COMPLETE、FC-RST-INFLIGHT），无 confirmed；O-1..O-7 与 OBS-01..OBS-14 的未证明义务与 next_action 全部保留在本文件与设计规格中。
- 保留必验 gap（不删除）：未分类 opcode 输入域（M-OPCODE-UNKNOWN）、请求侧 homeNID 与下游字段语义（M-REQ-PASS-SEMANTICS/OBS-14）、内部目录/replacer/client 状态（M-DIR-READ-INTERNAL/CLIENT-INTERNAL、M-DIR-UPDATE-META/CLIENT）、内部 reqID 与在途上限（M-REQ-ID-FULL）、请求阻塞内部条件（M-REQ-HAZARD-INTERNAL）、opcode 语义与响应码/义务映射（M-OPCODE-CLASS-SEMANTICS、M-RSP-CHAN-FIELDS、M-COMPLETE-OBLIG、M-SNP-CHAN-SEM、M-SNP-RSP-SEM）、dataCheck/字段语义（M-MEM-DAT-SEMANTICS、M-DAT-CHAN-SEMANTICS）、refill 优先级/取消/内部状态/满边界（M-REFILL-PRIORITY/CANCEL/INTERNAL/FULL）、下游满/未匹配（M-MEM-REQ-FULL、M-MEM-RSP-UNKNOWN）、bypass 内部（M-MEM-BYPASS-INTERNAL）、边带采样拍（M-L3MISS-SAMPLE、M-SNPMASK-SAMPLE）、复位内部/阵列/sweep 精确拍/在途取消（M-CLK-RST-INTERNAL、M-CLK-RST-ARRAY、M-RST-SWEEP-EXACT、M-RST-INFLIGHT-CANCEL）。
- 明确域外（out-of-domain）：同 reqID 并发需 >512 在途（M-REQ-HAZARD-REQID）、未匹配 txnID 的上游回执（M-SNP-RSP-UNMATCH）；由环境/上层与协议承接，不构造非法激励。
- 后续阶段关闭条件：取得独立 CHI E.b / OpenLLC / Slice 微架构资料后重新 `UTProject(action="inspect")` 并复核 basis；实现阶段为每个 active 场景建立测试入口与 `ut_check`（按矩阵 id）；执行阶段以带签名完整 `RunToffee` 取得当前运行证据，再按原始 Check 门槛验收；覆盖阶段按 `COVERAGE-POLICY.json`（line 99、branch 99、toggle 90、功能默认 100/正权重组/point/cross）使用原生 `coverage_batch` 预检与 `CoverageInfo` 处置零点。不得绕过检查、手工跳阶段或放宽阈值。
