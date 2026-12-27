
# refill_unit 验证规格

## 范围与依据状态

本验证规格针对 `llc/refill_unit`（顶层模块 `RefillUnit`），来自香山公开主线 `public-9b0eeb0a5` 的提交 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`、`DefaultConfig`。它与 `ut_project/docs/spec/design/refill_unit.md` 中的 9 个 FG、21 条 FC、21 个 CK 一一对应。

资料模式为 `derive`：`ut_project/results/input_inventory.json` 的 `documents` 为空，任务启动时没有提供独立规格文档或 PDF。全部 expected 均由当前 RTL 推断（`inferred`），没有任何条目可标为 `confirmed`；验证规格、模型、测试与覆盖实现不作为独立规格证据。CHI opcode、`chiOpcode==0x22` 的 stash 语义、snoop 与 `srcID` 约定、`replSnp`、reqID 唯一性、复位取消边界以及下游消费时序仍缺独立合同，相关残余在矩阵中保留 `gap`。

本文件只定义场景、独立预期、观察、完成义务与范围处置，不填写尚未执行的实际 PASS/FAIL；实际运行结论写入后续审阅或交付报告，并引用同轮新结果目录与精确 nodeid。旧交付的 `58 PASS`、`21 UNCERTAIN`、10 个 deferred gap 与 8 个未确认静态候选均不构成本基线通过依据。

状态口径：

- 场景 `status`：`active`（本轮必须执行并比较）、`deferred`（存在外部依据或观察路径缺口）、`out-of-domain`（由上层承接）。
- 矩阵单元 `status`：`planned`（由后续真实 DUT 运行按该单元与独立 oracle 比较，只用于 `active` 场景）、`gap`（缺独立判据或观察路径，写明关闭条件）、`na`（本合同不适用，写明原因）、`out-of-domain`（出域，写明承接方）。
- `planned` 只表示计划，不是 PASS；本阶段不填写尚未执行的 pass/fail。

## 行为族 × 结果域矩阵

下表按行为族给出结果域覆盖。矩阵单元 id 的完整字段见文末 YAML，本表只做分类导航；`—` 表示该结果域对本行为族不适用，未列为 `planned` 的单元在 YAML 中必须带 `reason`。

| 行为族 | 正常完成/捕获 | 边界与容量 | 保持/不生效 | 并发与优先级 | 释放/取消 | 未证明（gap/na） |
|---|---|---|---|---|---|---|
| FG-ALLOC | `planned`：M-ALLOC-PLACE-EMPTY/LOW、M-ALLOC-FIELDS-INFO/TASK、M-ALLOC-OVERRIDE-* | `planned`：M-ALLOC-PLACE-FULL/FULL-READ/REUSE、M-ALLOC-FIELDS-INIT/DATA-KEEP | `planned`：M-ALLOC-PLACE-FULL、M-ALLOC-FIELDS-DATA-KEEP | `planned`：M-ALLOC-PLACE-FULL-READ | — | `gap`：M-ALLOC-FIELDS-RESP-INIT |
| FG-DATA | `planned`：M-DATA-RN-BEAT/COMPLETE/RESP/OPCODE/NONSTASH、M-DATA-SN-CAPTURE、M-DATA-BYPASS-SINGLE0/SINGLE1/BOTH/RESP | `planned`：M-DATA-BYPASS-DIFFTXN/NONSTASH、M-DATA-SN-NONSTASH | `planned`：M-DATA-MISS-*、M-DATA-WF-KEEP、M-DATA-BYPASS-NORELEASE | `planned`：M-DATA-PRIO-* | `planned`：M-DATA-RN-RELEASE、M-DATA-SN-RELEASE、M-DATA-WF-* | `gap`：M-DATA-RN-RESP-RELEASED、M-DATA-SN-RESP-RELEASED、M-DATA-BYPASS-RESP-UNOBS、M-DATA-WF-RESP-UNOBS、M-DATA-PRIO-RESP-RELEASED |
| FG-SNOOP | `planned`：M-SNOOP-UPD-RESP/RN/SN | `planned`：M-SNOOP-UPD-OPCODE、M-SNOOP-GATE-* | `planned`：M-SNOOP-GATE-RESP/COMBO/DATA | `planned`：M-SNOOP-UPD-COMBO/BLOCK | — | `planned`（仅间接）：M-SNOOP-UPD-WSNPRSP |
| FG-ISSUE | `planned`：M-ISSUE-ELIG-COND、M-ISSUE-ARB-SELECT、M-ISSUE-ONCE-HANDSHAKE | `planned`：M-ISSUE-ELIG-NONE/REPLSNP/SREFILL、M-ISSUE-ARB-REFILL、M-ISSUE-ONCE-REALLOC/COUNT | `planned`：M-ISSUE-ARB-READY0、M-ISSUE-ONCE-READY0 | `planned`：M-ISSUE-ARB-MASK/READY0 | — | `gap`：M-ISSUE-ARB-FAIRNESS |
| FG-READ | `planned`：M-READ-SELECT-ALLIDX/VALID、M-READ-IDLE-RESET/HOLD/RESP-UPDATE | `planned`：M-READ-SELECT-INVALID、M-READ-IDLE-INVALID | — | `planned`：M-READ-SELECT-SAMECYCLE-ALLOC/SAMECYCLE-RESP | `planned`：M-READ-SELECT-VALID | `gap`：M-READ-SELECT-UNOBS |
| FG-CANCEL | `planned`：M-CANCEL-COND-CANCEL | `planned`：M-CANCEL-COND-KEEP/FIELDS | `planned`：M-CANCEL-COND-KEEP | `planned`：M-CANCEL-COND-SAMECYCLE | `planned`：M-CANCEL-COND-CANCEL/FIELDS | `gap`：M-CANCEL-COND-RESP-UNOBS |
| FG-INFO | `planned`：M-INFO-FIELDS-MIRROR/HOLD/REUSE | — | — | — | `planned`：M-INFO-FIELDS-HOLD | `na`：M-INFO-FIELDS-UNEXPORTED |
| FG-RESET | `planned`：M-RESET-ASYNC/HOLD/RELEASE | `planned`：M-RESET-HOLD | — | — | `planned`：M-RESET-ASYNC | `gap`：M-RESET-CANCEL-CONTRACT |
| FG-CROSS | `planned`：M-HOLD-IDLE/CANCEL、M-HOLD-READY0-SINGLE | `planned`：M-HOLD-READY0-MULTI | `planned`：M-HOLD-IDLE/READY0-SINGLE | `planned`：M-SAME-READ-ALLOC/READ-RESP/RESP-PRIO/SNOOP-BLOCK/CANCEL-RESP、M-HOLD-READY0-MULTI | `planned`：M-HOLD-CANCEL | — |

## 等价类、合法历史与区分性样本

场景按“可观察行为相同才合并、历史或结果域不同则拆分”的原则划分；每个场景只关联一个 FC，并对应同一 FC 的 CK。下表说明每个场景的合法前提、拆分依据和能把正确/错误实现区分开的观察点。

| 场景 ID | 合法前提与历史 | 拆分依据 | 正确与错误差异（可观察区分点） | 比较位置（CK 与矩阵单元） | 状态 |
|---|---|---|---|---|---|
| S-ALLOC-PLACE-FREE | 复位后空表、部分占用、释放中间索引后再分配 | 同一最低空闲索引规则的连续历史 | 选最高索引或固定索引会落到不同缓冲，下一拍 refillInfo 可区分 | CK-ALLOC-PLACE：M-ALLOC-PLACE-EMPTY/LOW/REUSE | active |
| S-ALLOC-PLACE-FULL | 16 项全满后继续分配；全满同拍读清一个索引 | 容量边界与同拍读竞争是独立历史 | 满时误写/覆盖或同拍重分配会在下一拍 valid 与字段上可区分 | CK-ALLOC-PLACE：M-ALLOC-PLACE-FULL/FULL-READ | active |
| S-ALLOC-FIELDS | 单次分配注入全部字段边界值→两拍响应→发起→读出→复用同一索引 | 字段捕获、状态初始化与数据保持需同序列核对 | 错捕字段、分配清数据或未清完成位会在发起输出、读出与资格上可区分 | CK-ALLOC-FIELDS：M-ALLOC-FIELDS-INFO/TASK/INIT/DATA-KEEP | active |
| S-ALLOC-FIELDS-RESP-INIT-GAP | 首次响应覆写前尝试观察分配 task_resp 初值 | 无导出观察路径 | 当前不可观察，不能区分错误初值 | CK-ALLOC-FIELDS：M-ALLOC-FIELDS-RESP-INIT | deferred |
| S-ALLOC-OVERRIDE | 以不同于索引的 alloc bufID 分配并发起；释放后重新分配再发起 | bufID 覆盖与 refillTask 保持是独立规则 | 沿用输入 bufID、refillTask 回零或 s_refill 未清会在发起字段与再次发起上可区分 | CK-ALLOC-OVERRIDE：M-ALLOC-OVERRIDE-BUFID/REFILLTASK/SREFILL | active |
| S-DATA-RN | stash 与非 stash 缓冲接收两拍 io_respData，覆盖 dataID[1]/[0]、opcode、resp、isWrite | 单数据源捕获规则含 beat 选择、完成、resp 与释放 | 用 dataID[0] 选拍、单拍提前完成或错捕 resp 会在读出、资格与释放上可区分 | CK-DATA-RN：M-DATA-RN-BEAT/COMPLETE/RESP/OPCODE/NONSTASH/RELEASE | active |
| S-DATA-RN-RESP-RELEASED-GAP | 写成功释放后观察该缓冲 task_resp 覆盖值 | 释放后不再导出 task_resp | 当前不可观察，不能区分错误覆盖值 | CK-DATA-RN：M-DATA-RN-RESP-RELEASED | deferred |
| S-DATA-SN | stash 与非 stash 接收两拍 io_snRespData，覆盖 dataID[1]/[0]、opcode、resp、isWrite | 仅 stash 接收 sn 数据是独立门控 | 非 stash 误接收或未按 beat 写入会在 valid 与数据上可区分 | CK-DATA-SN：M-DATA-SN-CAPTURE/NONSTASH/RELEASE | active |
| S-DATA-SN-RESP-RELEASED-GAP | 写成功释放后观察该缓冲 task_resp 覆盖值 | 释放后不再导出 task_resp | 当前不可观察，不能区分错误覆盖值 | CK-DATA-SN：M-DATA-SN-RESP-RELEASED | deferred |
| S-DATA-BYPASS | stash 缓冲分别施加 bypass_0、bypass_1、双通道同/异 txnID，覆盖 isWrite 与非 stash | 通道到 beat 映射、txnID 选择与不释放是独立规则 | 用错通道选拍、按 ch1 txnID 匹配或 bypass 释放 valid 会在数据与 valid 上可区分 | CK-DATA-BYPASS：M-DATA-BYPASS-SINGLE0/SINGLE1/BOTH/DIFFTXN/RESP/NORELEASE/NONSTASH | active |
| S-DATA-BYPASS-RESP-UNOBS-GAP | bypass 命中后释放或读出缓冲再检查 task_resp | 缓冲失效后无 task_resp 导出路径 | 当前不可观察，不能区分覆盖值 | CK-DATA-BYPASS：M-DATA-BYPASS-RESP-UNOBS | deferred |
| S-DATA-MISS | 对已知有效缓冲施加未匹配 txnID、非 stash sn/bypass、opcode!=1 纯 io_resp | 未匹配/不消费响应应完全无副作用 | 误命中或延迟写入会在 refillInfo 两拍窗口与读出数据上可区分 | CK-DATA-MISS：M-DATA-MISS-* | active |
| S-DATA-WRITE-FREE | isWrite=1/resp=0、isWrite=1/resp!=0、isWrite=0 的 rn/sn 命中，及 bypass 命中 | 写成功释放与保留是独立结果域 | 对 resp!=0 或 bypass 误释放、或漏释放会在下一拍 valid 上可区分 | CK-DATA-WRITE-FREE：M-DATA-WF-RN-RELEASE/SN-RELEASE/KEEP/BYPASS | active |
| S-DATA-WF-RESP-UNOBS-GAP | 写成功释放后观察该缓冲 task_resp 覆盖值 | 释放后不再导出 task_resp | 当前不可观察，不能区分错误覆盖值 | CK-DATA-WRITE-FREE：M-DATA-WF-RESP-UNOBS | deferred |
| S-DATA-WRITE-FREE-READ | 同拍 io_read_valid 与匹配 rn/sn 响应作用于同一有效索引 | 读优先是独立同拍历史 | 响应优先会保持 valid=1，读优先下一拍 valid=0 且数据已写入，可区分 | CK-DATA-WRITE-FREE：M-DATA-WF-READ-PRIO | active |
| S-DATA-PRIO | 同一 stash 缓冲同拍 rn+sn、rn+bypass、sn+bypass、rn+sn+bypass，预置一拍 | 多源同拍竞争是独立优先级类 | 错误优先级会选错 resp、数据或 beat 掩码，在发起 resp 与读出数据上可区分 | CK-DATA-PRIO：M-DATA-PRIO-RNSN/RNBYP/SNBYP/ALL/RELEASE | active |
| S-DATA-PRIO-RESP-RELEASED-GAP | 获胜 rn/sn 源触发写成功释放后观察 task_resp 覆盖值 | 释放后不再导出 task_resp | 当前不可观察，不能区分错误覆盖值 | CK-DATA-PRIO：M-DATA-PRIO-RESP-RELEASED | deferred |
| S-SNOOP-UPD-PATHS | state_w_snpRsp=0 缓冲发送 opcode=1 的 io_resp/io_respData/io_snRespData，srcID 零/非零，opcode!=1 | 各单路径与 opcode 门控 | 对 opcode!=1 或 srcID=0 误更新会在 snpVec 与合格性上可区分 | CK-SNOOP-UPD：M-SNOOP-UPD-RESP/RN/SN/OPCODE/WSNPRSP | active |
| S-SNOOP-UPD-PRIO | 同 txnID 同拍 io_resp+io_respData 均 opcode=1；rn 非 op1 与 sn op1 同拍 | 组合与阻断是独立优先级类 | 按单路而非两路与、或 rn 非 op1 未阻断 sn op1 会在 snpVec 上可区分 | CK-SNOOP-UPD：M-SNOOP-UPD-COMBO/BLOCK | active |
| S-SNOOP-GATE | state_w_snpRsp=1 缓冲发送各类 opcode=1；两个同 reqID 缓冲接收纯 io_resp | 门控反例与多缓冲选择是独立历史 | 忽略 w_snpRsp 门控或更新高索引会在 snpVec 与资格上可区分 | CK-SNOOP-GATE：M-SNOOP-GATE-RESP/COMBO/LOWIDX | active |
| S-SNOOP-GATE-INCONSISTENT | snpVec=1 且 w_snpRsp=1 的不一致初值接收 opcode=1 数据响应；多缓冲同 reqID 接收数据响应 | 数据路径不显式门控与多缓冲广播是独立边界 | 显式门控数据路径或多缓冲只更新一个会在 w_snpRsp 合格性与各缓冲数据上可区分 | CK-SNOOP-GATE：M-SNOOP-GATE-DATA/MULTI | active |
| S-ISSUE-ELIG | 构造 valid/w_datRsp/s_refill/replSnp/w_snpRsp 组合及无合格缓冲 | 资格公式各控制项是独立边界 | 提前发起、忽略 replSnp 或空集输出非零会在 io_task_valid/bits 上可区分 | CK-ISSUE-ELIG：M-ISSUE-ELIG-* | active |
| S-ISSUE-ARB-SEQ | 多缓冲合格，复位后从零掩码起 ready=1 连续多拍，覆盖交集选择、回退最低、新合格加入、全空后再合格 | 仲裁掩码序列是独立历史类 | 严格轮转或忽略 rrGrantMask 交集会在逐拍选择序列上可区分 | CK-ISSUE-ARB：M-ISSUE-ARB-SELECT/MASK/REFILL | active |
| S-ISSUE-ARB-FAIRNESS-GAP | 多缓冲持续竞争并连续完成发起握手，检查长期公平次序 | 公平性要求缺独立合同 | 当前只能观察实现序列，无法判断是否符合未提供的公平性合同 | CK-ISSUE-ARB：M-ISSUE-ARB-FAIRNESS | deferred |
| S-ISSUE-ARB-READY0 | 多缓冲合格且 io_task_ready=0 连续多拍 | 反压期间掩码仍推进是独立边界 | 冻结掩码会保持选择不变，与模型逐拍变化可区分 | CK-ISSUE-ARB：M-ISSUE-ARB-READY0 | active |
| S-ISSUE-ONCE | 单/多缓冲 ready=1 多拍→ready=0 多拍→ready=1→重新分配已发起缓冲 | 一次发起与反压是独立历史 | 重复授权、缺失授权、ready=0 置 s_refill 或重新分配后不能再次发起均可在选择序列上区分 | CK-ISSUE-ONCE：M-ISSUE-ONCE-* | active |
| S-READ-SELECT-ALL | 填充 0..15 后逐一读取，覆盖无效缓冲与同拍分配/响应；各索引数据互不相同 | 读出选择与清零规则 | 错选索引、读不清 valid 或读清数据会在 io_data 与 refillInfo 上可区分 | CK-READ-SELECT：M-READ-SELECT-ALLIDX/VALID/INVALID | active |
| S-READ-SELECT-UNOBS-GAP | 读清 valid 后检查其余任务字段与内部状态位 | 无效缓冲不再导出 io_task 且状态位无端口 | 当前不可观察，不能区分字段/状态是否非清零 | CK-READ-SELECT：M-READ-SELECT-UNOBS | deferred |
| S-READ-SELECT-SAMECYCLE | 同拍读与分配指向同一无效索引；同拍读与匹配响应作用于同一有效索引 | 同拍读优先是独立并发历史 | 分配或响应压过读会保留 valid=1 或丢数据，在下一拍 valid 与读出数据上可区分 | CK-READ-SELECT：M-READ-SELECT-SAMECYCLE-ALLOC/SAMECYCLE-RESP | active |
| S-READ-IDLE | 复位后不读；读后不再读并接收响应更新；读已复用无效索引 | 空闲保持与残留数据是独立历史 | 未读也变零或响应后不跟随更新会在 io_data 逐拍输出上可区分 | CK-READ-IDLE：M-READ-IDLE-* | active |
| S-CANCEL-COND | 构造 cancel 条件并停事件；同拍匹配 rn/sn；对照 stash、isWrite=1、beatValids、w_datRsp 反例 | 自主取消条件与反例是独立边界 | 漏取消、误取消反例或清字段会在 valid 与残留数据上可区分 | CK-CANCEL-COND：M-CANCEL-COND-CANCEL/KEEP/FIELDS/SAMECYCLE | active |
| S-CANCEL-COND-RESP-UNOBS-GAP | 自主取消清 valid 后检查 resp 与 beatValids 写入值 | cancel 后缓冲不再进入 io_task 且 beatValids 无端口 | 当前不可观察，不能区分内部写入 | CK-CANCEL-COND：M-CANCEL-COND-RESP-UNOBS | deferred |
| S-INFO-FIELDS | 分配、写成功释放、读释放、自主取消与复用序列 | 逐拍镜像与释放后保持 | 释放时清字段或 valid 镜像错位会在逐拍 refillInfo 上可区分 | CK-INFO-FIELDS：M-INFO-FIELDS-* | active |
| S-RESET-ASYNC | 填充缓冲、写数据、推进仲裁与发起后，在时钟边沿之间异步拉高 reset 并保持若干拍 | 异步断言与保持期间抑制是独立复位历史 | 同步复位或掩码未清会在拉高后不等时钟即保留旧值上可区分 | CK-RESET-STATE：M-RESET-ASYNC/HOLD | active |
| S-RESET-RELEASE | 释放 reset 后发起新分配，并尝试复位期间输入 | 释放后首拍接受是独立边界 | 首拍丢失或复位期间写入会在释放后 refillInfo 上可区分 | CK-RESET-STATE：M-RESET-RELEASE | active |
| S-RESET-CANCEL-CONTRACT-GAP | 上游仍有在途事务时断言并释放 reset，核对取消责任与释放首拍约定 | 独立复位取消合同缺失 | 当前只验证可观察清零与释放首拍接受，无法裁决在途取消语义 | CK-RESET-STATE：M-RESET-CANCEL-CONTRACT | deferred |
| S-SAME-READ | 同拍读+分配到同一无效索引；同拍读+响应到同一有效索引 | 读与分配/响应的同拍优先级 | 分配或响应压过读会在 valid 与数据保持上可区分 | CK-SAME-CYCLE：M-SAME-READ-ALLOC/READ-RESP | active |
| S-SAME-RESP | 同拍 rn+sn+bypass；rn 非 op1 与 sn op1 竞争；同拍 cancel 与响应 | 多响应源与 snoop/取消的同拍竞争 | 优先级或阻断错误会在 resp、数据、snpVec 与 valid 上可区分 | CK-SAME-CYCLE：M-SAME-RESP-PRIO/SNOOP-BLOCK/CANCEL-RESP | active |
| S-HOLD-IDLE | 无事件两拍；构造 cancel 条件后停事件 | 无事件保持与自主取消 | 无事件漂移或 cancel 清字段会在逐拍状态与字段上可区分 | CK-HOLD：M-HOLD-IDLE/CANCEL | active |
| S-HOLD-READY0 | 多缓冲合格 ready=0 与单缓冲合格 ready=0 对照 | 仲裁输出变化不等于缓冲状态变化 | 误把多缓冲选择变化判为状态变化或单缓冲不保持会在选择序列上可区分 | CK-HOLD：M-HOLD-READY0-MULTI/READY0-SINGLE | active |

## 硬件事务时序与观察约定

所有事件以 `clock` 上升沿为界采样，寄存状态在沿后更新；组合输出（`io_task_valid/bits`、`io_refillInfo_*`、`io_data_data_*`）在沿后反映新状态。上游仅按其接口角色描述，不把上游整机行为当成本层观察；单元测试代驱的生产者只负责在对应 DUT 端口构造合法激励，接收端只在声明的采样沿读取输出。

| 接口角色 | DUT 端口 | 性质与采样沿 | 前态与生效条件 | 接收端与观察点 |
|---|---|---|---|---|
| 分配生产者 | `io_alloc_valid`、`io_alloc_bits_*` | 无 ready 的单拍事件，上升沿采样 | 上升沿前存在无效缓冲（`canAlloc`），落在最低空闲索引；满时静默忽略 | 下一拍 `io_refillInfo_<idx>_valid/set/tag/reqID`；发起时 `io_task_bits_*` |
| 读数据响应生产者 | `io_respData_valid`、`io_respData_bits_*` | 无 ready 的单拍事件，上升沿采样 | 有效缓冲且 `task_reqID==txnID`，不要求 `chiOpcode==0x22`；`dataID[1]` 选拍，`dataID[0]` 忽略 | 下一拍 valid/发起资格；经 `io_read_valid` 读出的 `io_data_data_0/1`；保持 valid 时 `io_task_bits_resp` |
| snoop 数据生产者 | `io_snRespData_valid`、`io_snRespData_bits_*` | 无 ready 的单拍事件，上升沿采样 | 有效缓冲、reqID 匹配且 `chiOpcode==0x22`；`opcode==1` 另行参与 snoop 更新 | 同上；stash 门控与非 stash 对照 |
| 旁路生产者 | `io_bypassData_0/1_valid`、`bits_txnID`、`bits_data_data` | 双通道无 ready 的单拍事件，上升沿采样 | 有效 stash 缓冲；通道 0 有效时用通道 0 txnID，否则用通道 1；ch0→beat0，ch1→beat1 | 下一拍 valid 保持、发起资格与 `io_task_bits_resp=0`；读出数据 |
| 无数据响应生产者 | `io_resp_valid`、`io_resp_bits_*` | 无 ready 的单拍事件，上升沿采样 | 仅 `opcode==1` 参与 snoop；纯 `io_resp` 还要求目标缓冲 `state_w_snpRsp==0` 且选最低匹配索引 | 下一拍发起输出 `io_task_bits_snpVec_0` 与 replSnp 资格 |
| 读出请求者 | `io_read_valid`、`io_read_bits_id` | 无 ready 的单拍事件，上升沿采样 | 可指向任意 4-bit 索引（含无效缓冲或同拍分配目标）；无条件更新 `ridReg` 并清目标 valid 与 `state_w_datRsp` | 沿后 `io_data_data_0/1` 组合输出；下一拍 `io_refillInfo_i_valid=0` 且 set/tag/reqID 保持 |
| 发起消费者 | `io_task_valid`、`io_task_bits_*`（输出）；`io_task_ready`（输入电平） | 输出为寄存状态与仲裁掩码的组合函数；握手为上升沿 `io_task_valid && io_task_ready` | `io_task_ready` 仅门控 `state_s_refill` 置位，不门控仲裁掩码更新（`io_out_ready` 固定为 1）；无合格缓冲时 valid=0 且 bits 全零 | 逐拍采样 `io_task_valid`、`io_task_bits_bufID` 与全部字段；握手沿统计每缓冲授权次数 |
| 状态观察者 | `io_refillInfo_0..15_valid/bits_set/bits_tag/bits_reqID` | 纯组合镜像，无握手 | 任意周期反映当前寄存状态 | 每拍采样，与独立缓冲模型逐拍对齐 |
| 复位控制 | `reset` | 高有效异步电平 | 拉高立即清零全部缓冲、字段、数据、`ridReg` 与仲裁掩码；保持期间输入不写入；释放后下一上升沿按正常逻辑更新 | 拉高后不等待时钟立即采样全部输出；保持期间与释放后两拍继续采样 |

观察精度限制（与设计规格 OBS-* 对应）：

| 可观察性 | 字段/状态 | 端口与时刻 | 限制与处置 |
|---|---|---|---|
| 直接组合可观察 | `io_refillInfo_i_valid/set/tag/reqID`、`io_task_valid/bits_*`、`io_data_data_0/1`、复位全零 | 任意拍沿后 | 作为 planned 单元的直接比较对象 |
| 仅间接可观察 | `state_w_datRsp`、`beatValids`、`state_s_refill`、`state_w_snpRsp`、`isWrite`、仲裁掩码 `pendingMask/rrGrantMask` | 无直接端口 | 只能经下一拍发起资格、握手次数、读出数据与连续选择序列推断；不得读 DUT 内部作为 expected |
| 无观察路径 | alloc `task_resp` 初值；写成功释放或同拍读释放缓冲的 `task_resp`；valid=0 后 `bank/off/size` 等任务字段与状态位非清零；cancel 后 `resp/beatValids`；`state_w_snpRsp` 直接值 | 无端口或不可达 | 保留 gap 或仅作 RTL 推断，不冒充已比较 |

## 基础事务 API、最小合法事务与独立判据

本层事务 API 由 `ut_project/env/__init__.py` 的 `RefillEnv` 提供。全部输入在 `clock` 上升沿采样；API 把“发出请求 → 被接受 → 返回响应 → 结束检查”四件事分开，不把驱动返回等同于响应完成：

| 阶段 | API 入口 / 字段 | 含义与判定 |
|---|---|---|
| 发出请求 | `send_alloc` / `send_resp_data` / `send_resp` / `send_sn_resp_data` / `send_bypass` / `send_read` / `send_cycle` 的 `request` | 先按合法域校验未知字段、缺失字段和取值范围，再在上升沿前驱动；`request` 记录按规格位宽规范化后的字段。`valid=0` 时视为未发出请求 |
| 被接受 | `TransactionResult.accepted` / `accepted_channels` | 输入通道无 ready，在上升沿且 `valid==1` 即被接口采样；`accepted=False` 仅表示未发出有效请求。满表忽略、响应未命中等结果由独立 oracle 按矩阵判定，不在 API 内改写。`io_task` 的接受为 `io_task_valid && io_task_ready` |
| 返回响应 | `TransactionResult.response`（`OutputSnapshot`，含 `widths`）与 `wait_task()` 的 `TaskResponse` | 一次采样冻结全部输出端口与本次实际可读位宽；`wait_task(accept=False)` 只观察首个 `io_task_valid`，`accept=True` 再以 `io_task_ready=1` 握手；超时抛 `ResponseTimeoutError`，不延长等待 |
| 结束检查 | `expect_task(reqID)`、`outstanding`、`finish()` | 接受的分配可登记预期 `io_task` 响应义务；`wait_task` 返回匹配响应时结清义务；`finish` 在有未结义务时抛 `OutstandingTransactionError`，`require_no_task=True` 还检查 `io_task_valid` 残留；不自动补响应、不自动复位 |

合法取值与字段校验（`inferred`）：所有字段必须是无符号整数（精确 `int`，拒绝 bool、负值与越界）。未知键报 `UnknownFieldError`，缺失必需键报 `MissingFieldError`，越界报 `RangeValueError`，三者在驱动任何引脚前抛出。允许字段与必需字段如下，可选字段未给出时按协议默认值 0 补齐（`valid` 默认 1）：

| 事务 | 必需字段 | 可选字段（默认 0） |
|---|---|---|
| alloc | `set`、`tag`、`reqID` | `valid`（默认 1）、`state_w_snpRsp`、`isWrite`、其余 `io_alloc_bits_task_*`（不含 `refillTask`） |
| resp_data / sn_resp_data | `txnID`、`dataID`、`data` | `valid`（默认 1）、`opcode`、`resp`、`srcID` |
| resp | `txnID` | `valid`（默认 1）、`opcode`、`srcID` |
| bypass | `ch0`/`ch1` 至少一路有效，每路 `txnID`、`data` | 每路 `valid`（默认 1） |
| read | `id`（0..15） | `valid`（默认 1） |

位宽记录与独立预期：`OutputSnapshot.widths`（键集合与 `SPEC_SAMPLE_WIDTHS` 一致）记录本次采样字段的实际可读宽度（如 `data0/data1`、`task.*`、`refill.i.*`），端口绑定宽度由 `width_report()` 报告，规格宽度由 `spec_width_report()` 与 `SPEC_SAMPLE_WIDTHS` 独立给出。独立预期始终按规格精度（256-bit 数据、各字段规格位宽）构造和比较，不随实测宽度裁剪；缺位或恢复位由同一比较路径自动比较。

最小合法事务与不依赖可选模型阶段的独立判据：

1. `reset` 后全部输出为零（性质）。
2. `send_alloc` 以完整合法字段（`set/tag/reqID` 等）分配：下一拍 `refill[0].valid=1` 且 `set/tag/reqID` 等于输入；`io_task_bits_bufID` 应为物理索引而非输入的 `task_bufID`（固定答案）。
3. 两拍 `send_resp_data`（`txnID=reqID`；`dataID=1` 写 beat0、`dataID=2` 写 beat1；两拍数据使用互异 256-bit 模式）：单拍后 `task_valid=0`，两拍后 `task_valid=1`，`task.*` 按分配输入复制（`refillTask=1`、`bufID=索引`、`resp` 取响应值），`data0/data1` 等于两拍输入（固定答案/性质）。
4. `wait_task` 返回首个 `io_task` 响应并可显式握手；`send_read(idx)` 后 `refill[idx].valid=0` 且 `data0/data1` 保持；`finish()` 在无未结义务且无残留 `io_task_valid` 时通过（性质）。

最小事务与固定答案/性质只用于打通基础 API 与后续用例；其余 active 场景仍按行为矩阵执行，10 个缺独立依据或观察路径的 gap 单元分别登记为 deferred 场景。上述字段语义与合法域保持 `inferred`，取得独立 CHI/openLLC 合同后需重新核对。

## 独立 Oracle、身份与粒度

| 来源 | 版本/位置 | 覆盖范围 | basis | 适用域与限制 |
|---|---|---|---|---|
| `ut_project/docs/spec/design/refill_unit.md` | 当前 `public-9b0eeb0a5` 基线，9 FG、21 FC、21 CK | 全部场景的规则语义 | inferred | 仅由当前 RTL 推断，不是独立规格，不得标 confirmed |
| `inputs/rtl/RefillUnit.sv` | sha256 `97290d9b05e3ec2f89cdb3adeb2e1657f7b1551e4d5bc032d5c6910f431afdcc` | 缓冲、数据、snoop、发起、读出、取消、复位实现刻画 | inferred（实现观察） | 只能作为待确认 characterization，不反推正确答案 |
| `inputs/rtl/FastArbiter_119.sv` | sha256 `9aac7885a70df1e709c6c4f3a8cd99482be39b0176c9a65f31f1c0b28627283f` | 16 路仲裁掩码与选择 | inferred（实现观察） | 公平性与反压稳定性缺独立合同 |
| `ut_project/model.py` + `ut_project/model_variants.py` | 本轮实现；模型自检 | 独立可执行模型与冻结错误规则变体 | inferred（独立实现，非独立规格） | 规则来源仍是当前规格的 RTL 推断；不得标 `confirmed`，关键预期变化须回补 design spec |
| CHI/openLLC 独立规格 | 未提供 | 无 | 缺失 | 需用户提供本地资料并重启任务后确认；当前相关 gap 保持开放 |

| 身份/粒度 | 生产者侧 | DUT 侧 | 观察侧 | 预期规则（inferred） |
|---|---|---|---|---|
| `reqID` / `txnID`（12-bit） | 分配 `task_reqID`；响应 `txnID` | 逐缓冲按 `task_reqID==txnID` 匹配 | 发起 `io_task_bits_reqID`；数据/释放经读出与 valid | 在途缓冲 reqID 应唯一；重复 reqID 时数据响应广播到所有匹配缓冲，纯 snoop 只取最低索引 |
| `bufID` / 缓冲索引（4-bit） | 分配 `task_bufID` 输入被忽略 | 存储 `bufID=insertIdx` | `io_task_bits_bufID`、`io_refillInfo_<idx>` | 范围 0..15；输出 bufID 等于实际缓冲索引，不等于输入 |
| 拍与数据（2×256-bit） | `dataID[1]` 选拍；`dataID[0]` 忽略；bypass 通道号即拍号 | `data_data_0/1` 寄存器 | 经 `io_read_valid` 后 `io_data_data_0/1` | 256-bit 逐位比较；beat 选择错误必须能被不同数据模式区分 |
| stash 身份（`chiOpcode==0x22`） | 分配 `task_chiOpcode` | 门控 `io_snRespData` 与 bypass 数据捕获 | 有效/数据/发起字段 | 非 stash 只接受 `io_respData` 并可能被 cancel；`chiOpcode` 其他编码语义未定义 |
| `srcID`（11-bit） | 响应 `srcID` | `snpVec_0 <= snpVec_0 & (\|srcID)` | `io_task_bits_snpVec_0`、replSnp 资格 | 仅 opcode==1 参与；srcID 全零会清 snpVec |
| `resp`（3-bit） | 分配/响应 `resp` | 捕获 `task_resp`；bypass 强制 0 | 保持 valid 时 `io_task_bits_resp` | 写成功释放要求 `isWrite==1 && resp==0` |
| `replSnp` / `state_w_snpRsp` | 分配 `replSnp` 与 `state_w_snpRsp`；snoop 更新 `w_snpRsp` | 发起资格门控 | `replSnp=1` 时 `io_task_valid` 间接反映 `w_snpRsp` | `w_snpRsp=~snpVec_new`；无直接输出 |
| 读索引（4-bit） | `io_read_bits_id` | `ridReg` 锁存索引并清 valid/`w_datRsp` | `io_data_data_0/1`、`io_refillInfo` | 无读 valid/ready；数据寄存器读后保持；无效缓冲仍输出残留值 |

代表性错误算法与合法配对控制（用于确认样本有区分力，均以合法输入构造，不施加非法激励）：

| 规则 | 代表性错误算法 | 正确预期 | 区分样本（矩阵 id） | 合法配对控制 |
|---|---|---|---|---|
| 最低空闲索引分配 | 选最高索引或固定索引 | 选最低空闲索引 0→15 | M-ALLOC-PLACE-EMPTY/LOW/REUSE | 0..2 占用、3 空闲时分配应落 0 以外的下一最低空闲（释放 1 后应落 1） |
| 满表分配 | 同拍读清后立即重分配或覆盖 | 上升沿前全满则忽略本次分配 | M-ALLOC-PLACE-FULL/FULL-READ | 非全满同拍读清时下一拍可分配 |
| beat 选择 | 用 `dataID[0]` 选拍或恒写 beat0 | 用 `dataID[1]` 选拍 | M-DATA-RN-BEAT | 固定 `dataID[1]` 翻转 `dataID[0]`，数据应不变 |
| 数据源优先级 | bypass>sn>rn 或混入低优先级数据 | rn>sn>bypass 且不混入 | M-DATA-PRIO-* | 各源给不同 resp 与数据，核对获胜值 |
| 写成功释放 | 对 bypass 或 resp!=0 释放 | 仅 rn/sn 且 isWrite=1、resp=0 释放 | M-DATA-WF-* | isWrite=1、resp=1 应保持 valid；bypass 命中应保持 valid |
| snoop opcode 门控 | opcode!=1 或 srcID=0 也更新 | 仅 opcode==1 且 srcID 非零才保持/更新 | M-SNOOP-UPD-OPCODE/RESP | 同字段仅改变 opcode 或 srcID 零/非零 |
| snoop w_snpRsp 门控 | 纯 io_resp 不受门控或数据路径被门控 | 纯 io_resp 与组合路径要求 w_snpRsp=0；数据路径不显式门控 | M-SNOOP-GATE-* | 同响应在 w_snpRsp=0/1 与不一致初值下对照 |
| 发起资格 | 单拍即发起或忽略 replSnp | valid 且双拍齐且未发起且 replSnp 时 snoop 就绪 | M-ISSUE-ELIG-* | replSnp=1 时 w_snpRsp=0 不合格、=1 合格 |
| 仲裁选择 | 严格按上次授权+1 轮转 | rrGrantMask 高位交集优先，否则最低合格 | M-ISSUE-ARB-SELECT/MASK | 复位后 {0,2,3} 合格，连续拍核对选择序列 |
| 一次发起 | 重复发起或 ready=0 时置 s_refill | 仅握手沿置 s_refill，重新分配前不再发起 | M-ISSUE-ONCE-* | ready=0 多拍后再 ready=1 对照 |
| 读出即释放 | 读后保持 valid 或清数据寄存器 | 读清 valid/`w_datRsp`，数据与字段保持 | M-READ-SELECT-* | 读后下一拍 valid=0，且经再次读确认数据仍在 |
| 自主取消 | 任意无效缓冲都取消或清字段 | 仅满足 cancel 条件时只清 valid | M-CANCEL-COND-* | stash、isWrite=1、beatValids 非零、w_datRsp=1 反例保持 valid |
| 异步复位 | 同步复位或漏清仲裁掩码 | 拉高立即全零，保持期间不写，释放后首拍接受 | M-RESET-ASYNC/HOLD/RELEASE | 在时钟边沿之间拉高，不等时钟立即采样 |
| 同拍优先级 | 响应压过读或分配压过读 | 读优先清 valid/`w_datRsp`，响应仍写数据 | M-SAME-READ-ALLOC/READ-RESP | 同拍读+分配、同拍读+响应成对对照 |
| 无事件保持 | 无事件时状态漂移或把仲裁输出变化当状态变化 | 缓冲状态保持；仲裁输出可因掩码变化 | M-HOLD-* | 单缓冲与多缓冲 ready=0 对照 |

比较器注错属于 `selftest`，不列为 DUT 结果；上表的配对控制是合法 DUT 输入，不是比较器变异。机械一致性检查（矩阵 id、场景与 CK 关联、gap 理由）只能证明账目一致，不证明 oracle 或行为全集正确。

## 大空间定向与抽样策略

- 16 个缓冲：定向覆盖空表、部分占用、全满、释放中间索引与复用，以及读出全部 0..15 索引；不对 2^16 个 valid 向量做全枚举，因为边界与最低空闲规则已由上述历史区分。
- 256-bit 数据：为每个索引与拍分配互不相同的确定性位模式，使任意字节、拍或槽位混用都能在读出比较中暴露；数据取值本身不做穷举。
- 分配字段：对每字段使用 0、全 1 与行走位等边界值跨多次分配覆盖，不构造所有字段的笛卡尔积；字段捕获正确性由逐字段快照比较保证。
- 响应结果域：定向组合 rn/sn/bypass 的开/关、`opcode`、`isWrite`、`resp` 的零/非零边界、`dataID[1]` 与 `dataID[0]` 变化；不枚举 256-bit 数据与全部编码空间。
- 仲裁与并发：定向构造掩码交集、回退最低、新合格加入、全空后再合格，以及读+分配、读+响应、rn+sn+bypass、rn 非 op1+sn op1 等高危同拍对；不对全部事件子集做笛卡尔积。
- 对无法合法构造或不存在的状态（如重复 reqID 作为合法输入）不作为功能反例，仅记录为合法域待确认项。

## 旧交付未关闭项与残余

旧交付的 58 个测试 PASS、21 条 `UNCERTAIN`、10 个 deferred gap 和 8 个未确认静态候选均保留为历史结论，不迁移为本基线证据。旧交付没有已记录的 FAIL、ERROR、XFAIL 或 SKIP；其整体状态为 `INCOMPLETE`，不能把测试 PASS 数当成硬件验收通过。

8 个静态候选仍保持 OPEN，分别由本规格的对应 active 场景承接并在后续静态复核和动态验证阶段重新裁决：`S-BYPASS-DUAL-TXNID-1`→`S-DATA-BYPASS`、`S-SNOOP-PRIORITY-1`→`S-SNOOP-UPD-PRIO`、`S-SNOOP-GATE-1`→`S-SNOOP-GATE`、`S-ALLOC-READ-SWALLOW-1`→`S-ALLOC-PLACE-FULL`、`S-BUFID-OVERRIDE-1`→`S-ALLOC-OVERRIDE`、`S-REFILLTASK-STICKY-1`→`S-ALLOC-OVERRIDE`、`S-WRITE-ERR-ELIG-1`→`S-DATA-WRITE-FREE`、`S-ARB-READY-STABLE-1`→`S-ISSUE-ARB-READY0`。这些映射只说明责任归属，不关闭候选。

## 退出与残余

- 本规格共 30 个 `active` 场景和 10 个 `deferred` gap 场景、106 个矩阵单元（95 个 `planned`、10 个 `gap`、1 个 `na`）；全部 21 条 FC 至少有一个 active 场景，全部 21 个 CK 均有矩阵处置。
- 全部 21 条要求当前为 `inferred`，没有 `confirmed` 独立依据；`gap` 单元保持未证明，不因登记缺口而变为通过。
- 本文件不写实际 PASS/FAIL；真实 DUT 运行、失败归因、覆盖计数与残余报告写入后续审阅或交付报告，并引用同轮新结果目录与精确 nodeid。
- 关闭条件：取得 CHI/openLLC 独立规格并重启任务后，逐条把 `inferred` 升为 `confirmed` 或按合同修正；对每个 `gap` 补充可观察路径或独立判据后再改为 `planned` 并实际比较；8 个静态候选在后续阶段逐项以当前构建和真实运行证据关闭或保留。

```yaml
kind: verification
dut: refill_unit
behavior_matrix:
- id: M-ALLOC-PLACE-EMPTY
  scenario: S-ALLOC-PLACE-FREE
  checkpoint: CK-ALLOC-PLACE
  outcome: 空表分配落在索引 0 并在下一拍 valid 与 set/tag/reqID 可见
  status: planned
- id: M-ALLOC-PLACE-LOW
  scenario: S-ALLOC-PLACE-FREE
  checkpoint: CK-ALLOC-PLACE
  outcome: 部分占用时分配落在最低编号空闲索引
  status: planned
- id: M-ALLOC-PLACE-REUSE
  scenario: S-ALLOC-PLACE-FREE
  checkpoint: CK-ALLOC-PLACE
  outcome: 释放中间索引后下一次分配选最低空闲索引
  status: planned
- id: M-ALLOC-PLACE-FULL
  scenario: S-ALLOC-PLACE-FULL
  checkpoint: CK-ALLOC-PLACE
  outcome: 上升沿前 16 项全满时本次分配被忽略且既有 valid 与字段不变
  status: planned
- id: M-ALLOC-PLACE-FULL-READ
  scenario: S-ALLOC-PLACE-FULL
  checkpoint: CK-ALLOC-PLACE
  outcome: 全满同拍读清一个索引时本拍仍不分配且下一拍该索引 valid=0
  status: planned
- id: M-ALLOC-FIELDS-INFO
  scenario: S-ALLOC-FIELDS
  checkpoint: CK-ALLOC-FIELDS
  outcome: 分配沿后下一拍 io_refillInfo 的 valid 与 set/tag/reqID 等于输入
  status: planned
- id: M-ALLOC-FIELDS-TASK
  scenario: S-ALLOC-FIELDS
  checkpoint: CK-ALLOC-FIELDS
  outcome: 发起时 io_task_bits_* 全部可导出字段等于分配快照
  status: planned
- id: M-ALLOC-FIELDS-INIT
  scenario: S-ALLOC-FIELDS
  checkpoint: CK-ALLOC-FIELDS
  outcome: 分配清 state_s_refill/state_w_datRsp/beatValids 使单拍后不合格且两拍后合格
  status: planned
- id: M-ALLOC-FIELDS-DATA-KEEP
  scenario: S-ALLOC-FIELDS
  checkpoint: CK-ALLOC-FIELDS
  outcome: 分配不清数据寄存器，复用索引在新响应前读出旧数据
  status: planned
- id: M-ALLOC-FIELDS-RESP-INIT
  scenario: S-ALLOC-FIELDS-RESP-INIT-GAP
  checkpoint: CK-ALLOC-FIELDS
  outcome: alloc task_resp 初值在首次响应覆写前不可发起且无观察路径
  status: gap
  reason: 分配初值在缓冲可发起前必被首次数据响应覆写，io_task_bits_resp 无端口观察该初值；需独立规格或新增观察路径后关闭
- id: M-ALLOC-OVERRIDE-BUFID
  scenario: S-ALLOC-OVERRIDE
  checkpoint: CK-ALLOC-OVERRIDE
  outcome: io_task_bits_bufID 等于缓冲索引而非 io_alloc_bits_task_bufID 输入
  status: planned
- id: M-ALLOC-OVERRIDE-REFILLTASK
  scenario: S-ALLOC-OVERRIDE
  checkpoint: CK-ALLOC-OVERRIDE
  outcome: 首次分配后 io_task_bits_refillTask 恒为 1 且再次分配后仍为 1
  status: planned
- id: M-ALLOC-OVERRIDE-SREFILL
  scenario: S-ALLOC-OVERRIDE
  checkpoint: CK-ALLOC-OVERRIDE
  outcome: 分配清 state_s_refill 使同一索引可再次进入仲裁并再次发起
  status: planned
- id: M-DATA-RN-BEAT
  scenario: S-DATA-RN
  checkpoint: CK-DATA-RN
  outcome: dataID[1] 选择 beat0/1、dataID[0] 被忽略且合并数据可读出
  status: planned
- id: M-DATA-RN-COMPLETE
  scenario: S-DATA-RN
  checkpoint: CK-DATA-RN
  outcome: 单拍后不提前合格，两拍齐后下一拍可发起
  status: planned
- id: M-DATA-RN-RESP
  scenario: S-DATA-RN
  checkpoint: CK-DATA-RN
  outcome: 保持 valid 时 io_task_bits_resp 等于响应 resp
  status: planned
- id: M-DATA-RN-OPCODE
  scenario: S-DATA-RN
  checkpoint: CK-DATA-RN
  outcome: opcode=1 时数据仍被捕获且发起 snoop 位不被抑制
  status: planned
- id: M-DATA-RN-NONSTASH
  scenario: S-DATA-RN
  checkpoint: CK-DATA-RN
  outcome: 非 stash 有效缓冲同样接受 io_respData 两拍数据
  status: planned
- id: M-DATA-RN-RELEASE
  scenario: S-DATA-RN
  checkpoint: CK-DATA-RN
  outcome: isWrite=1 且 resp=0 的匹配 rn 在下一拍释放 valid 且数据仍可读
  status: planned
- id: M-DATA-RN-RESP-RELEASED
  scenario: S-DATA-RN-RESP-RELEASED-GAP
  checkpoint: CK-DATA-RN
  outcome: 写成功释放缓冲的 task_resp 覆盖值无端口可查
  status: gap
  reason: 释放后缓冲不再进入 io_task，task_resp 无导出端口；需消费者合同或新增观察路径后关闭
- id: M-DATA-SN-CAPTURE
  scenario: S-DATA-SN
  checkpoint: CK-DATA-SN
  outcome: 仅 stash 有效缓冲接收两拍 io_snRespData 并在两拍后合格
  status: planned
- id: M-DATA-SN-NONSTASH
  scenario: S-DATA-SN
  checkpoint: CK-DATA-SN
  outcome: 非 stash 缓冲的 valid、字段与数据不被 io_snRespData 改变
  status: planned
- id: M-DATA-SN-RELEASE
  scenario: S-DATA-SN
  checkpoint: CK-DATA-SN
  outcome: isWrite=1 且 resp=0 的匹配 sn 在下一拍释放 valid
  status: planned
- id: M-DATA-SN-RESP-RELEASED
  scenario: S-DATA-SN-RESP-RELEASED-GAP
  checkpoint: CK-DATA-SN
  outcome: 写成功释放缓冲的 task_resp 覆盖值无端口可查
  status: gap
  reason: 释放后 task_resp 无导出端口，需消费者合同或新增观察路径后关闭
- id: M-DATA-BYPASS-SINGLE0
  scenario: S-DATA-BYPASS
  checkpoint: CK-DATA-BYPASS
  outcome: 仅 bypass_0 有效时按通道 0 txnID 匹配并写 beat0
  status: planned
- id: M-DATA-BYPASS-SINGLE1
  scenario: S-DATA-BYPASS
  checkpoint: CK-DATA-BYPASS
  outcome: 仅 bypass_1 有效时按通道 1 txnID 匹配并写 beat1
  status: planned
- id: M-DATA-BYPASS-BOTH
  scenario: S-DATA-BYPASS
  checkpoint: CK-DATA-BYPASS
  outcome: 双通道同 txnID 时 ch0 写 beat0、ch1 写 beat1
  status: planned
- id: M-DATA-BYPASS-DIFFTXN
  scenario: S-DATA-BYPASS
  checkpoint: CK-DATA-BYPASS
  outcome: 双通道不同 txnID 时仅按 ch0 txnID 匹配但仍写 ch1 数据到 beat1
  status: planned
- id: M-DATA-BYPASS-RESP
  scenario: S-DATA-BYPASS
  checkpoint: CK-DATA-BYPASS
  outcome: bypass 命中时 task_resp 为 0 且两拍齐后下一拍合格
  status: planned
- id: M-DATA-BYPASS-NORELEASE
  scenario: S-DATA-BYPASS
  checkpoint: CK-DATA-BYPASS
  outcome: bypass 命中不释放 valid 即使 isWrite=1
  status: planned
- id: M-DATA-BYPASS-NONSTASH
  scenario: S-DATA-BYPASS
  checkpoint: CK-DATA-BYPASS
  outcome: 非 stash 或不匹配 txnID 的 bypass 不改变状态
  status: planned
- id: M-DATA-BYPASS-RESP-UNOBS
  scenario: S-DATA-BYPASS-RESP-UNOBS-GAP
  checkpoint: CK-DATA-BYPASS
  outcome: 释放或读出后缓冲的 task_resp 覆盖值无端口可查
  status: gap
  reason: bypass 覆盖的 resp 仅在保持 valid 时可经发起观察，释放或读出后无端口；需消费者合同后关闭
- id: M-DATA-MISS-NOMATCH
  scenario: S-DATA-MISS
  checkpoint: CK-DATA-MISS
  outcome: 未匹配 txnID 的 rn/sn/bypass 不改变任何缓冲的 valid 与字段
  status: planned
- id: M-DATA-MISS-NONSTASH
  scenario: S-DATA-MISS
  checkpoint: CK-DATA-MISS
  outcome: 作用于非 stash 的 snRespData 与 bypass 不改变状态
  status: planned
- id: M-DATA-MISS-OPCODE
  scenario: S-DATA-MISS
  checkpoint: CK-DATA-MISS
  outcome: opcode!=1 的纯 io_resp 不改变任何缓冲状态
  status: planned
- id: M-DATA-MISS-STABLE
  scenario: S-DATA-MISS
  checkpoint: CK-DATA-MISS
  outcome: 未匹配响应后两拍稳定窗口内无延迟写入或额外发起
  status: planned
- id: M-DATA-WF-RN-RELEASE
  scenario: S-DATA-WRITE-FREE
  checkpoint: CK-DATA-WRITE-FREE
  outcome: 匹配 rn 且 isWrite=1、resp=0 时下一拍 valid=0
  status: planned
- id: M-DATA-WF-SN-RELEASE
  scenario: S-DATA-WRITE-FREE
  checkpoint: CK-DATA-WRITE-FREE
  outcome: 匹配 stash sn 且 isWrite=1、resp=0 时下一拍 valid=0
  status: planned
- id: M-DATA-WF-KEEP
  scenario: S-DATA-WRITE-FREE
  checkpoint: CK-DATA-WRITE-FREE
  outcome: isWrite=0 或 resp!=0 时匹配 rn/sn 保持 valid=1
  status: planned
- id: M-DATA-WF-BYPASS
  scenario: S-DATA-WRITE-FREE
  checkpoint: CK-DATA-WRITE-FREE
  outcome: bypass 命中不释放 valid
  status: planned
- id: M-DATA-WF-RESP-UNOBS
  scenario: S-DATA-WF-RESP-UNOBS-GAP
  checkpoint: CK-DATA-WRITE-FREE
  outcome: 写成功释放缓冲的 task_resp 覆盖值无端口可查
  status: gap
  reason: 释放后缓冲不再进入 io_task，task_resp 无导出端口；需消费者合同或新增观察路径后关闭
- id: M-DATA-WF-READ-PRIO
  scenario: S-DATA-WRITE-FREE-READ
  checkpoint: CK-DATA-WRITE-FREE
  outcome: 同拍读与匹配响应时读优先使下一拍 valid=0 且响应数据仍写入
  status: planned
- id: M-DATA-PRIO-RNSN
  scenario: S-DATA-PRIO
  checkpoint: CK-DATA-PRIO
  outcome: 同拍 rn+sn 时 rn 决定 resp、数据与 beat 掩码
  status: planned
- id: M-DATA-PRIO-RNBYP
  scenario: S-DATA-PRIO
  checkpoint: CK-DATA-PRIO
  outcome: 同拍 rn+bypass 时 rn 决定 resp、数据与 beat 掩码
  status: planned
- id: M-DATA-PRIO-SNBYP
  scenario: S-DATA-PRIO
  checkpoint: CK-DATA-PRIO
  outcome: 同拍 sn+bypass 时 sn 决定 resp、数据与 beat 掩码
  status: planned
- id: M-DATA-PRIO-ALL
  scenario: S-DATA-PRIO
  checkpoint: CK-DATA-PRIO
  outcome: 同拍 rn+sn+bypass 时 rn 胜出且不混入低优先级数据或 resp
  status: planned
- id: M-DATA-PRIO-RELEASE
  scenario: S-DATA-PRIO
  checkpoint: CK-DATA-PRIO
  outcome: 按获胜 rn/sn 源的写成功条件决定释放，bypass 不释放
  status: planned
- id: M-DATA-PRIO-RESP-RELEASED
  scenario: S-DATA-PRIO-RESP-RELEASED-GAP
  checkpoint: CK-DATA-PRIO
  outcome: 获胜源触发写成功释放时 task_resp 覆盖值无端口可查
  status: gap
  reason: 获胜源释放后缓冲不再进入 io_task，task_resp 无导出端口；需消费者合同或新增观察路径后关闭
- id: M-SNOOP-UPD-RESP
  scenario: S-SNOOP-UPD-PATHS
  checkpoint: CK-SNOOP-UPD
  outcome: opcode==1 的纯 io_resp 按 srcID 非零与旧 snpVec 相与并令 w_snpRsp=~newSnpVec
  status: planned
- id: M-SNOOP-UPD-RN
  scenario: S-SNOOP-UPD-PATHS
  checkpoint: CK-SNOOP-UPD
  outcome: opcode==1 的 io_respData 按 srcID 非零更新 snpVec 且不抑制数据捕获
  status: planned
- id: M-SNOOP-UPD-SN
  scenario: S-SNOOP-UPD-PATHS
  checkpoint: CK-SNOOP-UPD
  outcome: opcode==1 的 io_snRespData 对 stash 缓冲按 srcID 非零更新 snpVec
  status: planned
- id: M-SNOOP-UPD-OPCODE
  scenario: S-SNOOP-UPD-PATHS
  checkpoint: CK-SNOOP-UPD
  outcome: opcode!=1 的纯 io_resp 不更新 snpVec 与 w_snpRsp
  status: planned
- id: M-SNOOP-UPD-WSNPRSP
  scenario: S-SNOOP-UPD-PATHS
  checkpoint: CK-SNOOP-UPD
  outcome: state_w_snpRsp 无直接输出，经 replSnp=1 的发起合格性间接核对
  status: planned
- id: M-SNOOP-UPD-COMBO
  scenario: S-SNOOP-UPD-PRIO
  checkpoint: CK-SNOOP-UPD
  outcome: 同 txnID 同拍 opcode==1 的 io_resp 与 io_respData 按两路 srcID 均非零的与结果更新
  status: planned
- id: M-SNOOP-UPD-BLOCK
  scenario: S-SNOOP-UPD-PRIO
  checkpoint: CK-SNOOP-UPD
  outcome: rn 非 op1 命中阻断同拍 sn op1 的 snoop 分支
  status: planned
- id: M-SNOOP-GATE-RESP
  scenario: S-SNOOP-GATE
  checkpoint: CK-SNOOP-GATE
  outcome: 纯 io_resp 的 snoop 更新要求 state_w_snpRsp==0
  status: planned
- id: M-SNOOP-GATE-COMBO
  scenario: S-SNOOP-GATE
  checkpoint: CK-SNOOP-GATE
  outcome: 同拍 rn+resp 的 snoop 更新要求 state_w_snpRsp==0
  status: planned
- id: M-SNOOP-GATE-LOWIDX
  scenario: S-SNOOP-GATE
  checkpoint: CK-SNOOP-GATE
  outcome: 多缓冲同 reqID 时纯 io_resp 只更新最低索引有效匹配缓冲
  status: planned
- id: M-SNOOP-GATE-DATA
  scenario: S-SNOOP-GATE-INCONSISTENT
  checkpoint: CK-SNOOP-GATE
  outcome: 数据响应 snoop 路径不显式受 w_snpRsp 门控，不一致初值可改 w_snpRsp 而 snpVec 保持
  status: planned
- id: M-SNOOP-GATE-MULTI
  scenario: S-SNOOP-GATE-INCONSISTENT
  checkpoint: CK-SNOOP-GATE
  outcome: 数据响应可命中多个同 reqID 缓冲，io_respData 不限 stash 而 io_snRespData 限 stash
  status: planned
- id: M-ISSUE-ELIG-NONE
  scenario: S-ISSUE-ELIG
  checkpoint: CK-ISSUE-ELIG
  outcome: 无合格缓冲时 io_task_valid=0 且 io_task_bits_* 全零
  status: planned
- id: M-ISSUE-ELIG-COND
  scenario: S-ISSUE-ELIG
  checkpoint: CK-ISSUE-ELIG
  outcome: io_task_valid 等于 valid 且 w_datRsp 且非 s_refill 且 replSnp 条件合格的或
  status: planned
- id: M-ISSUE-ELIG-REPLSNP
  scenario: S-ISSUE-ELIG
  checkpoint: CK-ISSUE-ELIG
  outcome: replSnp=1 时仅 state_w_snpRsp=1 的缓冲合格
  status: planned
- id: M-ISSUE-ELIG-SREFILL
  scenario: S-ISSUE-ELIG
  checkpoint: CK-ISSUE-ELIG
  outcome: 握手置 state_s_refill 后该缓冲不再合格
  status: planned
- id: M-ISSUE-ELIG-COMB
  scenario: S-ISSUE-ELIG
  checkpoint: CK-ISSUE-ELIG
  outcome: io_task_valid 与 bits 为寄存状态的组合输出，随状态在上升沿前变化
  status: planned
- id: M-ISSUE-ARB-SELECT
  scenario: S-ISSUE-ARB-SEQ
  checkpoint: CK-ISSUE-ARB
  outcome: 连续多拍 io_task_bits_* 与选中缓冲字段及 bufID 一致
  status: planned
- id: M-ISSUE-ARB-MASK
  scenario: S-ISSUE-ARB-SEQ
  checkpoint: CK-ISSUE-ARB
  outcome: 存在合格输入时每拍按 valids/chosenOH 更新 pendingMask 与 rrGrantMask
  status: planned
- id: M-ISSUE-ARB-REFILL
  scenario: S-ISSUE-ARB-SEQ
  checkpoint: CK-ISSUE-ARB
  outcome: 全空后再次出现合格输入时按当前掩码与最低合格规则选择
  status: planned
- id: M-ISSUE-ARB-FAIRNESS
  scenario: S-ISSUE-ARB-FAIRNESS-GAP
  checkpoint: CK-ISSUE-ARB
  outcome: 是否要求特定轮转公平次序缺独立合同
  status: gap
  reason: 设计仅推断掩码规则，未确认下游对公平次序的要求；需独立仲裁或下游合同确认后关闭
- id: M-ISSUE-ARB-READY0
  scenario: S-ISSUE-ARB-READY0
  checkpoint: CK-ISSUE-ARB
  outcome: io_task_ready=0 时仲裁掩码仍逐拍推进，多缓冲选择可变化而单缓冲保持
  status: planned
- id: M-ISSUE-ONCE-HANDSHAKE
  scenario: S-ISSUE-ONCE
  checkpoint: CK-ISSUE-ONCE
  outcome: 仅 io_task_valid 且 io_task_ready 的上升沿置 s_refill 且该缓冲不再被选中
  status: planned
- id: M-ISSUE-ONCE-READY0
  scenario: S-ISSUE-ONCE
  checkpoint: CK-ISSUE-ONCE
  outcome: io_task_ready=0 不置 s_refill，多缓冲可换选而单缓冲输出保持
  status: planned
- id: M-ISSUE-ONCE-REALLOC
  scenario: S-ISSUE-ONCE
  checkpoint: CK-ISSUE-ONCE
  outcome: 重新分配已发起缓冲后再次可进入仲裁并发起
  status: planned
- id: M-ISSUE-ONCE-COUNT
  scenario: S-ISSUE-ONCE
  checkpoint: CK-ISSUE-ONCE
  outcome: 观察窗口内每个缓冲授权次数无重复或缺失
  status: planned
- id: M-READ-SELECT-ALLIDX
  scenario: S-READ-SELECT-ALL
  checkpoint: CK-READ-SELECT
  outcome: io_read_bits_id 0..15 全部接受且 io_data_data_0/1 输出所选索引数据
  status: planned
- id: M-READ-SELECT-VALID
  scenario: S-READ-SELECT-ALL
  checkpoint: CK-READ-SELECT
  outcome: 读后下一拍目标 valid 清零且 set/tag/reqID 与数据寄存器保持
  status: planned
- id: M-READ-SELECT-INVALID
  scenario: S-READ-SELECT-ALL
  checkpoint: CK-READ-SELECT
  outcome: 读取无效缓冲仍接受并输出该索引残留数据寄存器值
  status: planned
- id: M-READ-SELECT-UNOBS
  scenario: S-READ-SELECT-UNOBS-GAP
  checkpoint: CK-READ-SELECT
  outcome: 读后 valid=0 使 bank/off/size 等其余任务字段与 beatValids/isWrite/s_refill/w_snpRsp 非清零无观察路径
  status: gap
  reason: 缓冲无效后不再进入 io_task，这些字段与状态位无导出端口；需消费者合同或新增观察路径后关闭
- id: M-READ-SELECT-SAMECYCLE-ALLOC
  scenario: S-READ-SELECT-SAMECYCLE
  checkpoint: CK-READ-SELECT
  outcome: 同拍读与分配同一无效索引时字段加载、valid 保持 0 且数据保持旧值
  status: planned
- id: M-READ-SELECT-SAMECYCLE-RESP
  scenario: S-READ-SELECT-SAMECYCLE
  checkpoint: CK-READ-SELECT
  outcome: 同拍读与匹配响应时 valid 清零且响应数据在沿后可读
  status: planned
- id: M-READ-IDLE-RESET
  scenario: S-READ-IDLE
  checkpoint: CK-READ-IDLE
  outcome: 复位后 ridReg=0 且 io_data_data_0/1=0
  status: planned
- id: M-READ-IDLE-HOLD
  scenario: S-READ-IDLE
  checkpoint: CK-READ-IDLE
  outcome: 无新读时 ridReg 保持最后读索引且数据输出保持
  status: planned
- id: M-READ-IDLE-RESP-UPDATE
  scenario: S-READ-IDLE
  checkpoint: CK-READ-IDLE
  outcome: 无新读时目标缓冲被响应写入后输出组合跟随更新
  status: planned
- id: M-READ-IDLE-INVALID
  scenario: S-READ-IDLE
  checkpoint: CK-READ-IDLE
  outcome: 读取 valid=0 的已复用索引仍输出残留寄存器值
  status: planned
- id: M-CANCEL-COND-CANCEL
  scenario: S-CANCEL-COND
  checkpoint: CK-CANCEL-COND
  outcome: 满足 cancel 条件时 valid 在下一个上升沿清零且无需外部事件
  status: planned
- id: M-CANCEL-COND-KEEP
  scenario: S-CANCEL-COND
  checkpoint: CK-CANCEL-COND
  outcome: stash、isWrite=1、beatValids 非零或 w_datRsp=1 的反例不被取消
  status: planned
- id: M-CANCEL-COND-FIELDS
  scenario: S-CANCEL-COND
  checkpoint: CK-CANCEL-COND
  outcome: cancel 只清 valid，字段与既有数据保持
  status: planned
- id: M-CANCEL-COND-SAMECYCLE
  scenario: S-CANCEL-COND
  checkpoint: CK-CANCEL-COND
  outcome: 同拍 rn 命中非 stash 缓冲不阻止 valid 清零且数据仍写入可读；匹配 sn 输入因只命中 stash 而不写该缓冲
  status: planned
- id: M-CANCEL-COND-RESP-UNOBS
  scenario: S-CANCEL-COND-RESP-UNOBS-GAP
  checkpoint: CK-CANCEL-COND
  outcome: 取消后 resp 与 beatValids 写入无直接或间接观察路径
  status: gap
  reason: cancel 清 valid 后缓冲不再进入 io_task 且 beatValids 无端口；需消费者合同或新增观察路径后关闭
- id: M-INFO-FIELDS-MIRROR
  scenario: S-INFO-FIELDS
  checkpoint: CK-INFO-FIELDS
  outcome: 每拍 io_refillInfo_i_valid 等于缓冲有效状态且 set/tag/reqID 在分配时更新
  status: planned
- id: M-INFO-FIELDS-HOLD
  scenario: S-INFO-FIELDS
  checkpoint: CK-INFO-FIELDS
  outcome: 释放后 set/tag/reqID 保持到下次分配或复位
  status: planned
- id: M-INFO-FIELDS-REUSE
  scenario: S-INFO-FIELDS
  checkpoint: CK-INFO-FIELDS
  outcome: 索引复用分配后下一拍出现新 set/tag/reqID
  status: planned
- id: M-INFO-FIELDS-UNEXPORTED
  scenario: S-INFO-FIELDS
  checkpoint: CK-INFO-FIELDS
  outcome: refillInfo 仅导出 valid/set/tag/reqID，其余内部字段不在本检查点比较范围
  status: na
  reason: 本检查点只覆盖实际导出的四个字段；其余内部字段由设计规格 OBS 表记录为未证明，不冒充本检查点已比较
- id: M-RESET-ASYNC
  scenario: S-RESET-ASYNC
  checkpoint: CK-RESET-STATE
  outcome: reset 异步拉高后不等待时钟立即清零全部输出、数据与仲裁资格
  status: planned
- id: M-RESET-HOLD
  scenario: S-RESET-ASYNC
  checkpoint: CK-RESET-STATE
  outcome: reset 保持期间施加分配与响应不得写入状态
  status: planned
- id: M-RESET-RELEASE
  scenario: S-RESET-RELEASE
  checkpoint: CK-RESET-STATE
  outcome: reset 释放后下一上升沿按正常逻辑接受新分配并在下一拍可见
  status: planned
- id: M-RESET-CANCEL-CONTRACT
  scenario: S-RESET-CANCEL-CONTRACT-GAP
  checkpoint: CK-RESET-STATE
  outcome: 复位是否需取消上游在途事务及释放首拍约定缺独立合同
  status: gap
  reason: 当前按 RTL 推断验证可观察清零与释放首拍接受；在途事务取消语义需独立规格确认后关闭
- id: M-SAME-READ-ALLOC
  scenario: S-SAME-READ
  checkpoint: CK-SAME-CYCLE
  outcome: 同拍读与分配同一无效索引时字段加载、valid=0 且数据保持旧值
  status: planned
- id: M-SAME-READ-RESP
  scenario: S-SAME-READ
  checkpoint: CK-SAME-CYCLE
  outcome: 同拍读与 rn/sn 命中时 valid 与 w_datRsp 清零但响应数据与 resp 仍捕获
  status: planned
- id: M-SAME-RESP-PRIO
  scenario: S-SAME-RESP
  checkpoint: CK-SAME-CYCLE
  outcome: 同拍 rn+sn+bypass 按 rn 高于 sn 高于 bypass 决定 resp、数据与 beat 掩码
  status: planned
- id: M-SAME-SNOOP-BLOCK
  scenario: S-SAME-RESP
  checkpoint: CK-SAME-CYCLE
  outcome: 同拍 rn 非 op1 命中阻断 sn op1 的 snoop 更新
  status: planned
- id: M-SAME-CANCEL-RESP
  scenario: S-SAME-RESP
  checkpoint: CK-SAME-CYCLE
  outcome: 同拍 cancel 条件与匹配响应时 valid 保持 0 且响应数据仍写入
  status: planned
- id: M-HOLD-IDLE
  scenario: S-HOLD-IDLE
  checkpoint: CK-HOLD
  outcome: 两拍无事件且不满足 cancel 的缓冲状态与字段保持不变
  status: planned
- id: M-HOLD-CANCEL
  scenario: S-HOLD-IDLE
  checkpoint: CK-HOLD
  outcome: 自主 cancel 条件成立后一个评估沿只清 valid 且字段与数据保持
  status: planned
- id: M-HOLD-READY0-MULTI
  scenario: S-HOLD-READY0
  checkpoint: CK-HOLD
  outcome: 多缓冲合格且 ready=0 时仲裁组合输出可按掩码变化
  status: planned
- id: M-HOLD-READY0-SINGLE
  scenario: S-HOLD-READY0
  checkpoint: CK-HOLD
  outcome: 仅单缓冲合格且 ready=0 时 io_task_valid 与 bits 保持
  status: planned
scenarios:
- id: S-ALLOC-PLACE-FREE
  requirement: FC-ALLOC-PLACE
  stimulus: 复位释放后，由分配生产者在 io_alloc_valid=1 时向 io_alloc_bits_* 送入互不相同的 set/tag/reqID：先在空表分配一笔，再在部分占用下继续分配，随后通过写成功响应或 io_read
    释放一个中间索引并在下一拍再次分配；所有输入在 clock 上升沿采样。
  expected: 空表首笔落在索引 0；部分占用时每笔落在上升沿前最低编号空闲索引；释放中间索引后下一次分配选最低空闲索引；每次有效分配后下一拍 io_refillInfo_<idx>_valid=1 且 set/tag/reqID 等于该笔输入。
  oracle: 由 public-9b0eeb0a5 RTL 推断的最低空闲索引分配模型（inferred；无独立规格确认）。
  completion: 逐笔在分配上升沿后下一拍比较 16 组 io_refillInfo_valid/set/tag/reqID；覆盖空表、部分占用与中间释放复用；任一拍索引或字段不符即失败。
  status: active
- id: S-ALLOC-PLACE-FULL
  requirement: FC-ALLOC-PLACE
  stimulus: 由分配生产者连续分配至 16 项全满，全满后继续保持 io_alloc_valid=1 一拍；另做全满时同拍 io_read_valid 指向一个有效索引的对照，并保持两拍观察；随后释放一个索引以恢复可分配。
  expected: 上升沿前 16 项全有效时 canAlloc=0，本次分配被忽略，16 组 valid 与字段均不变；全满同拍读清某索引时本拍仍不分配，下一拍该索引 valid=0 且无新字段；随后释放索引后下一次分配才可成功。
  oracle: 由 public-9b0eeb0a5 RTL 推断的 canAlloc 与全满忽略模型（inferred；无独立规格确认）。
  completion: 全满与全满同拍读对照各观察至少两拍稳定窗口；逐拍比较 16 组 io_refillInfo，并用读出或发起确认既有缓冲未被覆盖；任一拍出现新 valid 或字段变化即失败。
  status: active
- id: S-ALLOC-FIELDS
  requirement: FC-ALLOC-FIELDS
  stimulus: 由分配生产者在 io_alloc_valid=1 时向全部 io_alloc_bits_* 注入互不相同且含 0、全 1 与行走位的字段；随后由读数据响应生产者送两拍 io_respData，在 io_task_ready=1
    下完成一次发起，并经 io_read_valid 读出数据；释放后复用同一索引再次分配并读出旧数据寄存器对照。
  expected: 分配沿后下一拍 io_refillInfo_i_valid=1 且 set/tag/reqID 等于输入；两拍响应后发起时 io_task_valid=1 且 io_task_bits_* 全部可导出字段等于分配快照（bufID/refillTask
    按 FC-ALLOC-OVERRIDE 规则）；分配清 state_s_refill/state_w_datRsp/beatValids 使单拍后不合格、两拍后才合格；分配不清数据寄存器，复用索引在未收到新响应前读出旧数据；alloc
    task_resp 初值在首次响应覆写前不可发起，无观察路径。
  oracle: 独立 alloc 字段快照加双拍完成模型（inferred）；数据寄存器保持以输入历史中该索引上次写入值为独立预期。
  completion: 覆盖一次完整分配→两拍响应→发起→读出→复用序列，逐字段比较下一拍 io_refillInfo 与发起拍 io_task_bits_*；记录 task_resp 初值不可观察并保留 gap；任一可观察字段不符或状态初始化时序不符即失败。
  status: active
- id: S-ALLOC-OVERRIDE
  requirement: FC-ALLOC-OVERRIDE
  stimulus: 分配生产者以与预期缓冲索引不同的 io_alloc_bits_task_bufID 分配缓冲，完成两拍响应后在 io_task_ready=1 下观察并握手发起；释放后再次分配同一索引并再次发起；另做多次分配观察 task_refillTask。
  expected: io_task_bits_bufID 等于缓冲索引而非 io_alloc_bits_task_bufID 输入；首次分配后 io_task_bits_refillTask 恒为 1，再次分配后仍为 1；分配清 state_s_refill
    使同一索引在数据完成后可再次进入仲裁并再次发起。
  oracle: 独立字段预期：bufID=实际索引、refillTask 首次分配后恒 1、s_refill 仅由握手置位并被分配清零（inferred）。
  completion: 观察到一次原始发起、一次重新分配及再次发起；在每个 io_task_valid=1 周期比较 bufID/refillTask，并确认握手后不再发起、重新分配后再次发起；任一预期不符即失败。
  status: active
- id: S-DATA-RN
  requirement: FC-DATA-RN
  stimulus: 分配 stash（chiOpcode=0x22）与非 stash 有效缓冲；读数据响应生产者向 io_respData 送两拍匹配 txnID 的 256-bit 数据，覆盖 dataID[1]=0/1、dataID[0]
    变化、opcode=0/1、resp=0/非零、isWrite=0/1；在独立试验中先观察 io_task_valid/io_task_bits_resp，再经 io_read_valid 读出 io_data_data_0/1。
  expected: 仅匹配有效缓冲接收数据；dataID[1]=0 写 beat0、=1 写 beat1，dataID[0] 被忽略；两拍齐后 state_w_datRsp=1 并在下一拍可发起，单拍后不提前合格；保持 valid 时 io_task_bits_resp
    等于响应 resp；opcode=1 时数据仍被捕获且发起输出 snoop 位不被数据捕获抑制；isWrite=1 且 resp=0 时下一拍释放 valid，释放后数据仍可经 io_read 读出；非 stash 缓冲同样接受 io_respData。
  oracle: 独立输入响应历史（按 txnID 匹配、按 dataID[1] 分拍、按 resp 记录）与双拍完成模型（inferred）。
  completion: 每类组合在响应沿后下一拍采样 valid 与发起资格，在独立读出周期采样 io_data_data_0/1；覆盖两拍、opcode、resp、isWrite 与非 stash；任一拍数据、resp、资格或释放不符即失败。
  status: active
- id: S-DATA-SN
  requirement: FC-DATA-SN
  stimulus: 分配 chiOpcode=0x22 与非 stash 缓冲；向 io_snRespData 送两拍匹配 txnID 的数据，覆盖 dataID[1]=0/1、dataID[0] 变化、opcode=0/1、resp 与
    isWrite 组合；对照非 stash 缓冲保持。
  expected: 仅 stash 有效缓冲接收两拍数据与 resp；按 dataID[1] 分拍、dataID[0] 忽略；两拍齐后下一拍合格并可发起，io_task_bits_resp 等于响应 resp；isWrite=1 且 resp=0
    时下一拍释放 valid；非 stash 的 valid、字段与数据保持；opcode==1 同时参与 snoop（归 CK-SNOOP-UPD）；释放缓冲的 task_resp 无端口可查。
  oracle: 独立双拍响应模型（inferred）。
  completion: 覆盖 stash 两拍、非 stash 对照与一次读出；逐拍核对 valid、发起资格、resp 与读出数据；释放后 resp 值保留 gap；任一拍不符即失败。
  status: active
- id: S-DATA-BYPASS
  requirement: FC-DATA-BYPASS
  stimulus: 分配 chiOpcode=0x22 有效缓冲；旁路生产者分别施加仅 io_bypassData_0_valid、仅 io_bypassData_1_valid、双通道同 txnID、双通道不同 txnID，覆盖 isWrite=0/1；另对照非
    stash 缓冲与 txnID 不匹配。
  expected: 通道 0 有效时 txnID 取通道 0，否则取通道 1；通道 0 写 data_data_0（beat 0）、通道 1 写 data_data_1（beat 1）；命中时 task_resp=0，两拍齐后下一拍合格；bypass
    不释放 valid（即使 isWrite=1）；非 stash 或不匹配 txnID 不改变状态。
  oracle: 独立通道与 beat 映射模型（inferred）。
  completion: 每次旁路沿后下一拍检查 valid 与发起资格，在独立读出周期比较 io_data_data_0/1 与 resp；覆盖单/双通道、同/异 txnID 与非 stash；任一拍不符即失败。
  status: active
- id: S-DATA-MISS
  requirement: FC-DATA-MISS
  stimulus: 保留一个已写入已知数据与字段的有效缓冲作对照；依次施加未匹配 txnID 的 io_respData、io_snRespData、bypass、作用于非 stash 的 io_snRespData 与 bypass、以及
    opcode!=1 的纯 io_resp；每次仅施加该未匹配响应。
  expected: 所有缓冲的 valid、字段、数据与状态保持不变；无延迟写入、无额外发起资格；对照缓冲经 io_read 读出的数据保持输入前值。
  oracle: 输入前独立快照（inferred）。
  completion: 每次未匹配沿后下一拍及随后两拍采样全部 16 组 io_refillInfo，并在独立读出周期确认数据未改；任一导出字段变化或出现延迟写入/额外发起即失败。
  status: active
- id: S-DATA-WRITE-FREE
  requirement: FC-DATA-WRITE-FREE
  stimulus: 对 isWrite=1/resp=0、isWrite=1/resp!=0、isWrite=0 的有效缓冲发送匹配 io_respData 与 io_snRespData（stash）；另测 bypass 命中。
  expected: 仅匹配 rn/sn 且 isWrite=1、resp=0 在下一拍释放 valid；isWrite=0 或 resp!=0 保持 valid=1；bypass 命中不释放；释放后响应数据仍经 io_read 可读；释放缓冲的
    resp 覆盖值无端口可查。
  oracle: 独立释放规则模型（inferred）。
  completion: 响应沿后下一拍采样 valid，在独立读出周期确认残留数据；覆盖全部 isWrite/resp 组合与 bypass；任一释放拍错误或数据不符即失败。
  status: active
- id: S-DATA-WRITE-FREE-READ
  requirement: FC-DATA-WRITE-FREE
  stimulus: 同拍对同一有效索引施加 io_read_valid 与匹配 io_respData/io_snRespData 响应，覆盖读与写成功释放、读与保留 valid 两种组合。
  expected: 读优先使 valid 与 state_w_datRsp 在下一拍为 0，同拍响应数据仍写入并可由后续读出验证；不得因响应保留 valid=1。
  oracle: 独立同拍优先级与释放模型（inferred）。
  completion: 并发沿后下一拍采样 io_refillInfo_valid，在后续读出周期比较 io_data_data_0/1；任一有效位或数据不符即失败。
  status: active
- id: S-DATA-PRIO
  requirement: FC-DATA-PRIO
  stimulus: 对同一 stash 有效缓冲构造同拍 rn+sn、rn+bypass、sn+bypass、rn+sn+bypass 四类源组合，预置一拍数据以检查合并后完成位，覆盖不同 resp；必要时先不读以观察发起资格，另读一试验核对数据。
  expected: rn 高于 sn 高于 bypass 决定 task_resp、数据与 beatValids/w_datRsp；高优先级命中时不得混入低优先级数据或 resp；bypass 不单独清 valid；若获胜源触发写成功释放，仅释放时序与残留数据可验。
  oracle: 独立优先级模型（inferred）。
  completion: 四类组合各在响应沿后下一拍检查 valid，在保持 valid 的试验中检查发起与 resp，另读试验核对数据；任一优先级结果不符即失败。
  status: active
- id: S-SNOOP-UPD-PATHS
  requirement: FC-SNOOP-UPD
  stimulus: 用 io_alloc_bits_state_w_snpRsp=0 构造有效缓冲；响应生产者发送 opcode==1 的 io_resp、io_respData、io_snRespData，覆盖 srcID 全零与至少一路非零；另测
    opcode!=1 的纯 io_resp。
  expected: opcode==1 才更新；snpVec_new = old 与 srcID 非零相与；state_w_snpRsp = ~snpVec_new；数据捕获不抑制 snoop；opcode!=1 纯 io_resp 不改状态；state_w_snpRsp
    无直接输出，仅经 replSnp=1 的合格性间接核对。
  oracle: 独立 snoop 单路径模型（inferred）。
  completion: 各路径在响应沿后下一拍以 replSnp=0 观察 snpVec 或以 replSnp=1 观察合格性；覆盖 opcode 与 srcID 边界及一次无直接输出确认；任一拍不符即失败。
  status: active
- id: S-SNOOP-UPD-PRIO
  requirement: FC-SNOOP-UPD
  stimulus: 同 txnID 同拍施加 opcode==1 的 io_resp 与 io_respData（srcID 覆盖全零/一路非零）；另施加 rn 非 op1 命中与 sn op1 同拍竞争。
  expected: 组合路径按两路 srcID 均非零的与结果更新 snpVec；rn 非 op1 命中会阻断同拍 sn op1 的 snoop 分支；snpVec 与 state_w_snpRsp 按 ~newSnpVec 更新。
  oracle: 独立 snoop 优先级模型（inferred）。
  completion: 在响应沿后下一拍经 replSnp=0 的 io_task_bits_snpVec_0 与 replSnp=1 的合格性核对；覆盖组合、阻断与 srcID 零/非零；任一拍不符即失败。
  status: active
- id: S-SNOOP-GATE
  requirement: FC-SNOOP-GATE
  stimulus: 构造 state_w_snpRsp=1 的缓冲并发送各类 opcode==1 响应；构造两个同 reqID 有效缓冲接收纯 io_resp。
  expected: 纯 io_resp 与同拍 rn+resp 路径要求 state_w_snpRsp==0，且多缓冲匹配时只选择最低索引；w_snpRsp=1 的缓冲不被纯 io_resp 更新。
  oracle: 独立门控模型（inferred）。
  completion: 在响应沿后下一拍核对 snpVec 与 replSnp 合格性，并核对多缓冲中非目标缓冲未被更新；任一拍不符即失败。
  status: active
- id: S-SNOOP-GATE-INCONSISTENT
  requirement: FC-SNOOP-GATE
  stimulus: 以 snpVec_0=1 且 state_w_snpRsp=1 的不一致初值分配有效缓冲，发送 opcode==1 的 io_respData 与 io_snRespData 并对照 replSnp=0/1；另构造多个同
    reqID 有效缓冲（含非 stash）发送 opcode==1 数据响应。
  expected: 数据响应路径不显式受 state_w_snpRsp 门控：一致不变式下无效果，不一致初值可把 state_w_snpRsp 改为 0 而 snpVec 保持；数据响应可命中多个同 reqID 缓冲，io_respData
    不限 stash、io_snRespData 限 stash。
  oracle: 独立门控与多缓冲模型（inferred）。
  completion: 沿后下一拍核对 snpVec、replSnp 合格性与各缓冲读出数据；覆盖不一致初值、多缓冲与 stash 门控；任一拍不符即失败。
  status: active
- id: S-ISSUE-ELIG
  requirement: FC-ISSUE-ELIG
  stimulus: 通过分配初值、两拍响应与一次握手分别构造 valid、state_w_datRsp、state_s_refill、replSnp、state_w_snpRsp 的合格/不合格组合，包括无任何合格缓冲。
  expected: 合格条件为 valid 且 state_w_datRsp 且非 state_s_refill 且（非 replSnp 或 state_w_snpRsp）；io_task_valid 为所有合格缓冲的或；无合格缓冲时 valid=0
    且 bits 全零；组合输出随寄存状态在上升沿前变化。
  oracle: 独立资格公式（inferred）。
  completion: 在每个上升沿前采样 io_task_valid 与全部 io_task_bits_*；覆盖全部控制组合及无合格分支；任一拍不符即失败。
  status: active
- id: S-ISSUE-ARB-SEQ
  requirement: FC-ISSUE-ARB
  stimulus: 构造多个同时合格缓冲；复位后从 pendingMask/rrGrantMask 初始零开始，在 io_task_ready=1 下连续运行多拍，覆盖被选后仍有其他合格项、新合格项加入及全空后再合格。
  expected: 存在合格输入时每拍更新 pendingMask=valids 且非 chosenOH、rrGrantMask=高于选中索引的位掩码；下拍先取 rrGrantMask∩pendingMask 的最低索引，该位当前合格则选它，否则回退到当前最低合格索引（不继续尝试更高
    pending 位）；io_task_valid=1 时 io_task_bits_* 与选中缓冲字段一致且 bufID 等于索引；该规则不是严格下一索引轮转。
  oracle: 独立 FastArbiter 模型（inferred）。
  completion: 连续匹配至少两轮选择序列及所有字段；覆盖新合格加入与全空后再合格；任一拍选择或字段偏离即失败；特定公平性要求保留 gap。
  status: active
- id: S-ISSUE-ARB-READY0
  requirement: FC-ISSUE-ARB
  stimulus: 多缓冲合格且 io_task_ready=0 连续多拍，保持合格集合不变并记录逐拍选择；随后拉高 ready 对照。
  expected: io_task_ready=0 不停止仲裁掩码推进（顶层 io_out_ready 固定为 1），多缓冲合格时组合选中任务可按掩码逐拍变化，与 ready=1 时规则一致；仅一个合格缓冲时输出保持。
  oracle: 独立 FastArbiter 模型（inferred）。
  completion: 逐拍在上升沿前采样 io_task_valid 与 io_task_bits_bufID/全部字段，与模型选择序列连续比较；任一拍偏离即失败。
  status: active
- id: S-ISSUE-ONCE
  requirement: FC-ISSUE-ONCE
  stimulus: 单缓冲与多缓冲合格时保持 io_task_ready=1 多拍，随后拉低 ready 多拍，再拉高并重新分配已发起缓冲。
  expected: 仅 io_task_valid 且 io_task_ready 的上升沿置 state_s_refill，此后该缓冲在重新分配前不得再次被选中；ready=0 不置 s_refill，单缓冲输出保持但多缓冲因掩码更新仍可换选；重新分配后再次可发起；无重复或缺失授权。
  oracle: 独立握手与资格模型（inferred）。
  completion: 逐拍采样 io_task_valid、io_task_bits_bufID 与握手沿，统计每个缓冲授权次数；覆盖连续握手、反压多拍及重新分配后再发起；任一重复授权、缺失授权或期望沿后一拍未变化即失败。
  status: active
- id: S-READ-SELECT-ALL
  requirement: FC-READ-SELECT
  stimulus: 填充缓冲 0..15，每索引使用可与相邻索引区分的 256-bit 数据；向 io_read_valid 逐一施加 0..15 的 io_read_bits_id，并覆盖无效缓冲读与同拍分配目标读；读沿后立即采样 io_data_data_0/1，下一拍采样
    io_refillInfo_i_valid/set/tag/reqID。
  expected: 读沿无条件令 ridReg=i、缓冲 i 的 valid 与 state_w_datRsp 清零（即使原无效或同拍分配）；沿后 io_data_data_0/1 组合输出缓冲 i 的 data_data_0/1；数据寄存器、其他字段、beatValids、isWrite、s_refill、w_snpRsp
    不被读清零；无效缓冲仍输出残留寄存器值；读后 valid=0 使 bank/off/size 等其余任务字段与状态位无观察路径。
  oracle: 独立 ridReg 与数据寄存器模型（inferred）。
  completion: 覆盖 0..15 索引、无效与同拍分配情形；读沿后一拍与下一拍逐一比较；可导出字段不符即失败；无观察路径的字段保留 gap。
  status: active
- id: S-READ-SELECT-SAMECYCLE
  requirement: FC-READ-SELECT
  stimulus: 同拍施加 io_read_valid 与 io_alloc_valid 指向同一无效索引；另同拍对同一有效索引施加 io_read_valid 与匹配 io_respData/io_snRespData；在后续独立读出周期采样
    io_data_data_0/1。
  expected: 读优先使 valid 与 state_w_datRsp 清零但同拍响应仍捕获数据与 resp；分配只在无效索引起作用且被同拍读压掉 valid，字段加载而数据寄存器保持旧值；同拍响应写入的数据在沿后可读。
  oracle: 独立同拍优先级模型（inferred）。
  completion: 并发沿后下一拍采样 io_refillInfo 与发起输出，在后续读出周期比较数据；覆盖读+分配与读+响应两类组合；期望沿后一拍不符即失败。
  status: active
- id: S-READ-IDLE
  requirement: FC-READ-IDLE
  stimulus: 复位后不发起任何 io_read；读某索引后不再施加新读；随后向该索引发送匹配响应；另读取一个 valid=0 的已复用索引以观察残留数据。
  expected: 复位后 ridReg=0 且数据寄存器为 0，io_data_data_0/1=0；无新读时 ridReg 保持最后读索引，但目标缓冲被响应写入后输出组合跟随更新；无效缓冲仍输出残留寄存器值；没有 valid 不能判响应丢失，必须按周期与模型比较。
  oracle: 独立数据寄存器与 ridReg 模型（inferred）。
  completion: 每个时钟周期采样 io_data_data_0/1，覆盖复位空闲、读后保持、目标响应更新和无效缓冲读出；任一周期不符即失败。
  status: active
- id: S-CANCEL-COND
  requirement: FC-CANCEL-COND
  stimulus: 构造 chiOpcode!=0x22、isWrite=0、分配初值 state_w_snpRsp=1 且无数据响应的有效缓冲，使其 state_w_datRsp=0、beatValids=0 并停止施加新事件；另在满足
    cancel 条件时同拍施加匹配 rn 响应及匹配但被 stash 门控的 sn 输入；对照 stash、isWrite=1、已有 beatValids 或 state_w_datRsp=1 的反例。
  expected: 满足全部条件时 valid 在评估后的下一个上升沿清零；cancel 只清 valid，字段与既有数据保持；反例不得被取消；同拍 rn 命中非 stash 缓冲时数据仍写入并可读出，匹配 sn 输入因 io_snRespData
    只命中 stash 而仅作为同拍输入竞争、不写取消缓冲；state_w_datRsp=1 在 RTL 中与两拍齐重合，作为可观察反例类别而非独立状态；resp 与 beatValids 的写入因 valid=0 无直接或间接观察路径。
  oracle: 独立 cancel 条件模型（inferred）。
  completion: 覆盖正例单次取消、同拍 rn 数据、同拍 sn 门控及全部反例的稳定窗口；若合格缓冲在应取消后的两拍仍保持 valid 或反例被意外清除即失败。
  status: active
- id: S-INFO-FIELDS
  requirement: FC-INFO-FIELDS
  stimulus: 在分配、写成功释放、读释放与自主取消序列中持续运行，分配使用互不相同的 set/tag/reqID，并包含中间索引释放后复用。
  expected: 每个时钟周期 io_refillInfo_i_valid 等于缓冲有效状态；bits_set/tag/reqID 在分配时更新并在释放后保持到下次分配或复位；新分配沿后下一拍出现新值；无直接导出的内部字段不由本检查点冒充。
  oracle: 独立缓冲状态模型（inferred）。
  completion: 覆盖完整分配、释放与复用序列的逐拍比较；任一周期不符即失败。
  status: active
- id: S-RESET-ASYNC
  requirement: FC-RESET-STATE
  stimulus: 先填充多个缓冲并写入数据、推进仲裁与至少一次发起，然后在时钟边沿之间异步拉高 reset，保持若干拍并在 reset 期间尝试施加分配与响应。
  expected: reset 拉高后立即清零全部缓冲、字段、数据、ridReg 与仲裁掩码，io_task_valid=0、io_task_bits_*=0、16 组 io_refillInfo_*_valid/bits=0、io_data_data_*=0；复位保持期间输入不得写入；异步生效须在拉高后不等待时钟即可观察。
  oracle: 独立全零/空闲模型（inferred）。
  completion: 断言后立即、保持期间逐拍采样全部输出并与全零/空闲模型比较；任一拍留旧值或复位期间被写入即失败。
  status: active
- id: S-RESET-RELEASE
  requirement: FC-RESET-STATE
  stimulus: 释放 reset 后发起一笔新分配，并在释放后的前两个上升沿观察新事件接受；另在复位保持期间尝试施加分配与响应作对照。
  expected: 释放后下一上升沿起按正常逻辑更新，首拍按最低空闲索引接受新分配并在下一拍 io_refillInfo 可见；复位保持期间的分配与响应不写入。
  oracle: 独立复位释放模型（inferred）。
  completion: 覆盖释放后两拍与复位期间输入对照；任一拍首拍丢失或复位期间写入即失败；复位与上游在途事务取消边界保留 gap。
  status: active
- id: S-SAME-READ
  requirement: FC-SAME-CYCLE
  stimulus: 同拍施加 io_read_valid 与 io_alloc_valid 指向同一无效索引；同拍对同一有效索引施加 io_read_valid 与 rn/sn 响应；在后续独立读出周期采样数据。
  expected: 读优先使 valid 与 state_w_datRsp 清零但同拍响应仍捕获数据与 resp；分配只在无效索引起作用且被同拍读压掉 valid，字段加载而数据寄存器保持旧值。
  oracle: 独立同拍优先级模型（inferred）。
  completion: 并发沿后下一拍采样 refillInfo 与发起输出，在后续读出周期采样数据；期望沿后一拍不符即失败。
  status: active
- id: S-SAME-RESP
  requirement: FC-SAME-CYCLE
  stimulus: 同拍施加 rn+sn+bypass 组合；另施加 rn opcode!=1 与 sn opcode==1 的 snoop 竞争；另同拍施加 cancel 条件与匹配响应。
  expected: rn 高于 sn 高于 bypass 决定 resp、数据与 beat 掩码；rn 非 op1 命中阻断同拍 sn op1 的 snoop 分支；同拍 cancel 与响应时 valid 保持 0 而响应数据仍写入。
  oracle: 独立同拍优先级与 snoop 阻断模型（inferred）。
  completion: 并发沿后下一拍采样 io_task_bits_resp/snpVec_0、refillInfo valid，并在后续读出周期采样数据；任一优先级、阻断或 valid 不符即失败。
  status: active
- id: S-HOLD-IDLE
  requirement: FC-HOLD
  stimulus: 对未受任何事件的缓冲施加至少两拍空拍；另构造自主 cancel 条件并停止事件。
  expected: 未受事件且不满足 cancel 的缓冲全部状态不得变化；满足 cancel 的缓冲在一个评估沿后只清 valid，字段与既有数据保持。
  oracle: 独立保持与取消模型（inferred）。
  completion: 连续两拍采样 io_refillInfo、io_task_valid/bits_* 与 io_data_data_0/1，并比较 cancel 前后 valid；任一状态或输出不符即失败。
  status: active
- id: S-HOLD-READY0
  requirement: FC-HOLD
  stimulus: 构造多缓冲合格且 io_task_ready=0 与仅单缓冲合格且 io_task_ready=0 的对照，连续多拍采样。
  expected: 多缓冲 ready=0 时仲裁组合输出可按掩码变化而单缓冲保持；不得把仲裁输出变化误判为缓冲状态变化。
  oracle: 独立保持与仲裁模型（inferred）。
  completion: 逐拍比较 io_task_valid/io_task_bits_* 与模型选择序列及 refillInfo 状态；任一状态或输出不符即失败。
  status: active
- id: S-ALLOC-FIELDS-RESP-INIT-GAP
  requirement: FC-ALLOC-FIELDS
  stimulus: 分配缓冲后在首次数据响应覆盖 task_resp 前尝试观察该初值。
  expected: 当前接口在缓冲可发起前已被首次响应覆写，无法从端口观察分配初值。
  oracle: 尚无独立观察路径或消费者合同。
  completion: 取得独立规格并找到合法观察路径后，将该单元改为 planned 并逐拍比较。
  status: deferred
  reason: 分配初值在缓冲可发起前必被首次数据响应覆写，io_task_bits_resp 无端口观察该初值；需独立规格或新增观察路径后关闭。
- id: S-DATA-RN-RESP-RELEASED-GAP
  requirement: FC-DATA-RN
  stimulus: 匹配 rn 响应触发写成功释放后观察该缓冲的 task_resp 覆盖值。
  expected: 当前规格尚未定义释放后不可发起缓冲的 task_resp 是否需要或允许外部观察。
  oracle: 尚无消费者合同或导出路径。
  completion: 取得消费者合同或新增合法观察路径后，将该单元改为 planned 并复验。
  status: deferred
  reason: 释放后缓冲不再进入 io_task，task_resp 无导出端口；需消费者合同或新增观察路径后关闭。
- id: S-DATA-SN-RESP-RELEASED-GAP
  requirement: FC-DATA-SN
  stimulus: 匹配 stash sn 响应触发写成功释放后观察该缓冲的 task_resp 覆盖值。
  expected: 当前规格尚未定义释放后不可发起缓冲的 task_resp 是否需要或允许外部观察。
  oracle: 尚无消费者合同或导出路径。
  completion: 取得消费者合同或新增合法观察路径后，将该单元改为 planned 并复验。
  status: deferred
  reason: 释放后 task_resp 无导出端口，需消费者合同或新增观察路径后关闭。
- id: S-DATA-BYPASS-RESP-UNOBS-GAP
  requirement: FC-DATA-BYPASS
  stimulus: bypass 命中后分别经释放或读出使缓冲不再具备发起观察条件，再检查 task_resp。
  expected: 当前接口仅在缓冲保持 valid 时可经发起观察 resp，释放或读出后的覆盖值不可观察。
  oracle: 尚无消费者合同或导出路径。
  completion: 取得消费者合同或新增合法观察路径后，将该单元改为 planned 并复验。
  status: deferred
  reason: bypass 覆盖的 resp 仅在保持 valid 时可经发起观察，释放或读出后无端口；需消费者合同后关闭。
- id: S-DATA-WF-RESP-UNOBS-GAP
  requirement: FC-DATA-WRITE-FREE
  stimulus: 写成功响应触发释放后观察该缓冲的 task_resp 覆盖值。
  expected: 当前规格尚未定义释放后不可发起缓冲的 task_resp 是否需要或允许外部观察。
  oracle: 尚无消费者合同或导出路径。
  completion: 取得消费者合同或新增合法观察路径后，将该单元改为 planned 并复验。
  status: deferred
  reason: 释放后缓冲不再进入 io_task，task_resp 无导出端口；需消费者合同或新增观察路径后关闭。
- id: S-DATA-PRIO-RESP-RELEASED-GAP
  requirement: FC-DATA-PRIO
  stimulus: 获胜 rn/sn 源触发写成功释放后观察该缓冲的 task_resp 覆盖值。
  expected: 当前规格尚未定义释放后不可发起缓冲的 task_resp 是否需要或允许外部观察。
  oracle: 尚无消费者合同或导出路径。
  completion: 取得消费者合同或新增合法观察路径后，将该单元改为 planned 并复验。
  status: deferred
  reason: 获胜源释放后缓冲不再进入 io_task，task_resp 无导出端口；需消费者合同或新增观察路径后关闭。
- id: S-ISSUE-ARB-FAIRNESS-GAP
  requirement: FC-ISSUE-ARB
  stimulus: 多缓冲持续竞争并连续完成发起握手，观察长期授权次序。
  expected: 当前实现仅定义推断的掩码规则，下游是否要求特定轮转公平次序尚未确认。
  oracle: 尚无独立仲裁或下游合同。
  completion: 取得独立公平性合同后定义可区分序列，将该单元改为 planned 并复验。
  status: deferred
  reason: 设计仅推断掩码规则，未确认下游对公平次序的要求；需独立仲裁或下游合同确认后关闭。
- id: S-READ-SELECT-UNOBS-GAP
  requirement: FC-READ-SELECT
  stimulus: 读出有效缓冲使其 valid 清零后，检查剩余任务字段与内部状态位是否非清零。
  expected: 当前接口在 valid=0 后不再导出 io_task，无法直接观察 bank/off/size 与状态位。
  oracle: 尚无消费者合同或导出路径。
  completion: 取得消费者合同或新增合法观察路径后，将该单元改为 planned 并复验。
  status: deferred
  reason: 缓冲无效后不再进入 io_task，这些字段与状态位无导出端口；需消费者合同或新增观察路径后关闭。
- id: S-CANCEL-COND-RESP-UNOBS-GAP
  requirement: FC-CANCEL-COND
  stimulus: 自主取消使 valid 清零后，检查 resp 与 beatValids 的写入值。
  expected: 当前接口在 cancel 后不再进入 io_task，beatValids 无端口，无法观察这些内部写入。
  oracle: 尚无消费者合同或导出路径。
  completion: 取得消费者合同或新增合法观察路径后，将该单元改为 planned 并复验。
  status: deferred
  reason: cancel 清 valid 后缓冲不再进入 io_task 且 beatValids 无端口；需消费者合同或新增观察路径后关闭。
- id: S-RESET-CANCEL-CONTRACT-GAP
  requirement: FC-RESET-STATE
  stimulus: 在上游仍有在途事务时断言并释放 reset，核对应取消责任与释放首拍约定。
  expected: 当前只验证可观察清零与释放首拍接受，在途事务取消语义尚无独立合同。
  oracle: 尚无独立 CHI/openLLC 或消费者复位合同。
  completion: 取得独立复位取消合同后定义完整期望，将该单元改为 planned 并复验。
  status: deferred
  reason: 当前按 RTL 推断验证可观察清零与释放首拍接受；在途事务取消语义需独立规格确认后关闭。
```
