

# VirtualLoadQueue 验证规格

## 1. 范围、来源与处置规则

本文件承接 `ut_project/docs/spec/design/VirtualLoadQueue.md` 的 13 条 requirements、13 条 behavior_groups 与 13 条 checkpoints，只细化验证场景、类别 × 结果域矩阵、独立 oracle 与完成义务。设计规格的全部 requirements 目前为 inferred（无 owner 批准的独立输入文档，`document_mode=derive`、`documents={}`），VLQ-EMPTY 因实际 top 无 `io_lqEmpty` 端口保持 open；这些状态不在本阶段改为 confirmed 或 PASS。

- 场景状态只用 `active`、`deferred`、`out-of-domain`；结构化矩阵状态只用 `planned`、`gap`、`na`、`out-of-domain`。planned 是待执行计划而非 PASS，本阶段不填写未执行的 pass/fail。
- 本层只验证实际 top `VirtualLoadQueue` 的导出端口；`canAccept`、`sqCanAccept`、`needAlloc`、`resp`、`lqFull`、`ldin.ready` 与 WB 身份/异常/地址/向量字段未导出，不能绑定或计作本层已测。父级 `LoadQueue`、`LsqEnqCtrl`、`StoreQueue` 的集成与容量准入由父级/上游承接并标为 out-of-domain。
- 本层职责边界：接受 dispatch 区间、记录完成、释放连续完成前缀、按两阶段流水报告 `lqDeq`/前移 `ldWbPtr`、处理 redirect 取消与多拍恢复。未导出的 empty 时序不观察，也不以内部信号或活跃条目数替代。
- 独立判据现状：合同 `VirtualLoadQueue/design__virtual-load-queue.md` 第 2–5 节提供事务语义与表格式时序，但该文件是本工作区随附、未获 owner 批准的合同（inferred）；任何 expected 只能标为 inferred 来源，不能升级为独立确认。尚无独立确认的拍数/优先级/排空窗口以 gap 保留。

## 2. 硬件事务与等价类划分

### 2.1 硬件事务共同约定

- 生产者与端口（单元测试代驱的上游，只说明接口角色，不把上游整机行为当本层观察）：
  - dispatch 生产者在 `io_enq_req_0..7_valid` 为 1 时，经 `io_enq_req_k_bits_robIdx_flag/value/isFormer`、`lqIdx_flag/value`、`numLsElem` 送请求；请求在 `clock` 上升沿采样，无 ready 握手。
  - load writeback 生产者在 `io_ldin_0..2_valid` 为 1 时，经 `io_ldin_k_bits_uop_lqIdx_value`、`updateAddrValid`、`rep_info_need_rep` 送写回；在 `clock` 上升沿采样，无 ready/背压端口。
  - redirect 生产者在 `io_redirect_valid` 为 1 时，经 `io_redirect_bits_level`、`robIdx_flag/value/isFormer` 送取消请求；在 `clock` 上升沿采样。
  - clock/reset 生产者驱动 `clock` 与高有效 `reset`；reset 期间所有 valid 输入为 0，保持至少 6 拍并留空拍清除无复位输出流水（复位范围与拍数为 inferred，待 owner 确认）。
- 接收端与观察者（本层下游接口角色）：在 `clock` 每个上升沿采样输出，无消费者 ready/背压。`io_lqDeq_valid/io_lqDeq_bits` 与 `io_lqRedirect_valid/io_lqRedirect_bits_flag/value` 是单周期 valid 事件，valid=0 时对应 payload 为 don't-care，不比较；`io_ldWbPtr_flag/value` 与 `io_lqRecoverStall` 是保持电平输出。所有输出均为寄存器状态产生，观察者按上升沿后的稳定值比较，不假设组合直通。
- 合法输入域：由独立 dispatch 账本保证活跃加预留不超过 120；单请求 `numLsElem` 为 0..16，不按 5 位宽度假设 31 流合法；同拍 3 路 WB 地址互不相同且指向当前生命周期占用且未完成槽位；不注入 stale/wrong-epoch/异常字段 WB；dispatch 的 ROB 年龄按顺序递增或共享同 entry 的 former/latter，在途跨度保持单环半区内；redirect 编码合法；reset 期输入 idle。非法输入不作为正常功能反例。

### 2.2 等价类与来源映射

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确与代表性错误差异 | 计划观察/比较位置 | 矩阵状态 |
|---|---|---|---|---|---|
| EC-IFACE-VALID | 复位后空池，按导出端口驱动有效与无效拍，可在无效拍放非零毒化 payload | 有效拍与无效拍分开，因为无效 payload 是 don't-care | 正确不比较 valid=0 payload；错误算法比较 don't-care 造成假失败，或绑定未导出端口 | clock 上升沿采样输出 valid 与有效拍 payload；参照 VirtualLoadQueue.sv#L46-L130 | planned |
| EC-IFACE-OOD | 无导出端口 | 不导出即无合法驱动对象，不能与 valid-only 合并计入已测 | 正确标为父级/上游承接；错误把未导出接口当本层检查 | 规格与报告移交 | out-of-domain |
| EC-RESET-EMPTY | reset 前为初始或空池，保持至少 6 拍并留空拍 | 空池起点与在途/恢复 reset 分开，因为泄漏来源不同 | 正确回到 0 号生命周期并可完成释放；错误算法残留旧指针或旧 valid | 复位释放后逐拍采样 ldWbPtr、lqDeq_valid、lqRedirect_valid、lqRecoverStall | planned |
| EC-RESET-INFLIGHT | 非空占用、部分完成、已有准备释放批次时 reset | 准备释放批次是与普通占用不同的残留来源，需独立样本 | 正确作废旧批次且不产生后续 lqDeq；错误继续报告已准备批次 | 复位前后逐拍比较准备批次是否泄漏 | planned |
| EC-RESET-RECOVER | 恢复事务进行中 reset | 恢复流水与普通释放流水残留机制不同，拆开 | 正确终止旧恢复且无残留 lqRedirect/stall；错误发出旧恢复响应 | 复位后逐拍采样 lqRedirect_valid 与 lqRecoverStall | planned |
| EC-RESET-NOSYNCPIPE | 带复位与无复位输出流水均非初态时 reset | 无复位输出流水清空规则与带复位状态分开；清空拍数待确认 | 正确留空拍后回到空池基线；错误假设复位清空所有输出流水 | 复位后空闲窗口采样全部输出 | gap 待 owner 确认清空规则 |
| EC-ALLOC-SINGLE | 合法容量内单 lane 单流，随后合法 WB | 单流是区间长度下界，与多流分开 | 正确分配 1 槽并释放 1 项；错误分配 0 或 2 槽 | 经 lqDeq 计数与 ldWbPtr 前移间接核对 | planned |
| EC-ALLOC-MULTI | 合法容量内单 lane numLsElem=2/3/5/16 及组合 | 长度改变连续区间边界；16 流是上界 | 正确占 numLsElem 个连续槽；错误按 5 位最大 31 或截断 | 经释放计数/指针与恢复尾部核对 | planned |
| EC-ALLOC-ZERO-SPARSE | 稀疏 lane valid，含 numLsElem=0 | 0 流与稀疏 lane 是空区间与紧凑规则边界，不能合并为普通多路 | 正确 0 流不占槽且有效 lane 紧凑无洞；错误留下空洞或按 lane 号偏移 | 释放计数/指针与恢复尾部逐项对账 | planned |
| EC-ALLOC-ALL8 | 8 路全 valid 且总流数在容量内 | 全有效路是 lane 顺序拼接的上界，与稀疏分开 | 正确 8 路区间按 lane 顺序无间隙拼接；错误拼接错位或丢路 | 释放计数/指针核对总长度与顺序 | planned |
| EC-COMPLETE-NORMAL | 占用未完成槽位收到 valid=1、need_rep=0、updateAddrValid=1，同拍 WB 地址不同 | 合法完成基准，与抑制写回分开 | 正确置完成且同一生命周期最终合法完成一次；错误不置位或重复释放 | 合法 WB 后观察该条目可被前缀释放 | planned |
| EC-COMPLETE-NEEDREP | 同一占用未完成条目多次送 need_rep=1（updateAddrValid=0/1） | 重复抑制报告与单次抑制分开，需验证可重复不完成 | 正确抑制且至少 3 观察沿头不前移；错误把重放当作完成或重复计释放 | 队头阻塞窗口与后续合法 WB 释放核对 | planned |
| EC-COMPLETE-NOADDR | 同一占用未完成条目送 updateAddrValid=0（need_rep=0/1） | 地址无效门控与重放门控是独立 AND 因子，必须拆开 | 正确不完成；错误忽略 updateAddrValid | 至少 3 观察沿头不前移后再合法 WB 释放 | planned |
| EC-COMPLETE-BOTH | 同时 need_rep=1 且 updateAddrValid=0 | 双重抑制是边界组合，不能由单抑制推断 | 正确不完成；错误按 OR 或单门控误完成 | 至少 3 观察沿头不前移后再合法 WB 释放 | planned |
| EC-COMPLETE-OOD | 已删除的 WB 身份/异常/地址/向量无端口 | 无合法输入对象，标出域而非不合格 | 正确不要求本层拒绝 stale/wrong-epoch；错误把外部约束当已验证 | 规格与报告移交父级/上游 | out-of-domain |
| EC-ORDER-OOO | 同区间年轻项先合法 WB，队头未完成 | 乱序完成与顺序完成分开，因为前缀阻塞是不同结果 | 正确年轻项不越过未完成队头；错误按完成任意顺序释放 | 逐拍 lqDeq 与 ldWbPtr 对照独立账本 | planned |
| EC-ORDER-PARTIAL | 队头起部分完成、其后缺口与更后完成 | 部分前缀与全前缀不同，需验证释放只到缺口前 | 正确只释放连续完成前缀；错误越过缺口释放年轻项 | 逐拍计数/指针与账本 | planned |
| EC-ORDER-MAX8 | 连续完成前缀长度至少 10 | 满 8 与余项边界需独立样本；每拍上限 CommitWidth=8 | 正确每拍最多 8 项并分批；错误一次报告超过 8 或重复报告 | lqDeq_bits 与 ldWbPtr 多拍累计核对 | planned |
| EC-ORDER-REDIRECT-EXCL | 已完成前缀同拍被 redirect 取消部分项 | 取消排除改变可释放前缀，需与普通前缀拆分 | 正确取消项不进入释放前缀；错误本拍释放取消项 | 同拍及后续 lqDeq/ldWbPtr 与取消账本 | planned |
| EC-TIMING-PHASE | 单批释放的 N 拍决策与 N+1 报告 | 两阶段相位与 WB 门控分开；N/N+1 拍数 inferred | 正确 N 选批 N+1 前移并报告同一批次；错误 WB 当拍直接移指针 | 逐拍采样 ldWbPtr 与 lqDeq | planned 与 gap 待波形对齐 |
| EC-TIMING-SAMECYCLE-WB | 释放决策拍同拍向队头送合法完成 WB | 同拍新 WB 与旧 completed 状态分离，是易错边界 | 正确同拍 WB 不零延迟释放；错误把新完成纳入本拍前缀 | N/N+1 逐拍比较 | planned |
| EC-TIMING-CONT-BATCH | 多个连续释放批次 | 连续批验证已准备批次不被重复扫描 | 正确每批只报告/前移一次；错误旧头重复扫描造成重复计数 | 多拍 lqDeq/ldWbPtr 与准备批次账本 | planned |
| EC-EMPTY | 任意合法运行，需观察 empty 时序时 | 端口缺失导致无观察路径，不能与其他释放行为合并 | 正确保持 open/未证明；错误用 active 条目数替代公开 empty | 检查 top 端口表确认无 io_lqEmpty | gap |
| EC-REUSE-WRAP | 独立账本驱动跨 119→0，覆盖两种 flag | 非 2 幂回绕边界与 flag 语义不能由普通递增覆盖 | 正确按 mod 120 回绕并翻转 flag；错误按 7 位二进制截断 | 跨边界 ldWbPtr 与释放计数对照绝对序号账本 | planned |
| EC-REUSE-MULTILAP | 连续运行超过两圈 | 多圈累积与单次回绕不同，验证 flag 持久语义 | 正确多圈序列与账本一致；错误只在首圈正确或 flag 错位 | 多圈 ldWbPtr/lqDeq 累计核对 | planned |
| EC-REUSE-OLD-SLOT | 旧槽释放后重分配到同一物理槽 | 完成状态继承是独立风险，需两阶段观察 | 正确新生命周期不继承完成；错误旧完成位残留导致提前释放 | 重用后先观察不释放再合法 WB 释放 | planned |
| EC-REDIRECT-FLUSHAFTER | level=0 取消所有更年轻 ROB slot | 与 flushItself 的取消范围不同，必须分开 | 正确同 slot 与更老保留、年轻取消；错误连同同 slot 误取消 | 后续 lqDeq/ldWbPtr、lqRedirect 与取消账本 | planned |
| EC-REDIRECT-FLUSHITSELF | level=1 连同同一 ROB slot 取消 | 同 slot 取消是 level 语义差异 | 正确同 slot 及年轻取消；错误保留同 slot 或取消更老 | 同上 | planned |
| EC-REDIRECT-FORMERLATTER | 共享同 entry 的 former/latter 槽位 | isFormer 身份与 flag/value 不等价，需专门拆分 | 正确 former 早于 latter 且不同 isFormer 不同 slot；错误忽略 isFormer | 取消集合与恢复尾部逐项核对 | planned |
| EC-REDIRECT-ROBWRAP | ROB value 跨 8 位/160 深度回绕边界 | 解环年龄比较与普通整数大小不同，不能合并到普通年龄 | 正确按解环顺序比较；错误用普通整数大小判年轻 | 跨回绕样本取消/保留核对 | planned |
| EC-REDIRECT-ZERO | redirect 位于所有在途项之后 | 零取消不同于部分/全部取消，验证无错误取消和无永久 stall | 正确全部保留并正常释放；错误误取消或 stall 不解除 | 后续释放与 stall 解除 | planned |
| EC-REDIRECT-ALL | redirect 取消全部占用项 | 全取消是取消集合上界，之后需重新分配 | 正确全取消且无旧项释放；错误残留条目释放或恢复尾部错 | 后续释放计数/指针与恢复响应 | planned |
| EC-REDIRECT-SAMEDISPATCH | redirect 同拍有被取消的 dispatch | 同拍 dispatch 的预分配流数计入取消数，是独立边界 | 正确不建条目但流数计入取消数；错误忽略同拍流数或建立条目 | 恢复指针/取消数与后续释放 | planned |
| EC-RECOVER-SINGLE | 单次 redirect 的 N..N+3 恢复事务 | 单事务与相邻/连续事务分开，因事务队列覆盖机制不同 | 正确逐相捕获、回退、响应、解除 stall；错误相位错位或丢响应 | 逐拍采样 stall、lqRedirect、ldWbPtr、lqDeq | planned 与 gap 待拍数确认 |
| EC-RECOVER-ADJACENT | 两个相邻 redirect | 相邻事务不能由最后一次覆盖，需独立保留 | 正确分别响应与解除；错误后一次覆盖前一次 | 两个恢复事务的响应与 stall 窗口 | planned 与 gap 待合法间隔确认 |
| EC-RECOVER-CONT | 连续多个 redirect 且恢复期有老项释放 | 连续事务与恢复期释放叠加是独立高风险交叉 | 正确各自保留且老项继续释放；错误覆盖或尾部错位 | 恢复队列与释放账本逐拍核对 | planned |
| EC-RECOVER-OLDRELEASE | 恢复期间老项合法 WB 并释放 | 恢复与释放交叉改变新头部和回退下限，不能由单恢复推断 | 正确尾部不低于新头部且老项释放；错误尾部退过头 | 恢复响应与释放批次后比较尾部 | planned |
| EC-RECOVER-TAIL-CLAMP | 分配尾部跨物理 0 边界且取消数超过可回退空间 | 物理 0 边界与非 2 幂钳制是独立边界 | 正确按 mod 120 环绕且钳制于新头；错误非法越界或未环绕 | 逐拍 ldWbPtr、恢复指针与绝对序号账本 | planned |
| EC-RACE-WB-REDIRECT | 同拍对被取消旧项合法 WB 并发 redirect | 同拍竞争会决定取消项是否复活，是独立结果域 | 正确取消项不复活且未取消 WB 生效；错误把取消项释放 | 后续释放与守恒账本 | planned 与 gap 待优先级确认 |
| EC-RACE-DISPATCH-REDIRECT | 同拍 dispatch 与 redirect | 分配与取消同拍改变预分配尾部，是独立守恒交叉 | 正确账本守恒；错误丢弃待计入流数或重复取消 | 累计分配/释放/取消/在途核对 | planned |
| EC-RACE-RELEASE-RECOVER | 准备/释放批次与恢复重叠 | 释放与恢复共享头部与尾部，是最高风险交叉之一 | 正确老项释放不受影响、取消项不进前缀；错误恢复阻塞或重复释放 | 逐拍 ldWbPtr/lqDeq/lqRedirect 与账本 | planned |
| EC-RACE-REUSE-AFTER-RECOVER | 恢复后旧槽立即重用 | 恢复回退后的槽位完成状态继承需独立样本 | 正确新生命周期不继承；错误用旧完成状态 | 重用后先不释放再合法 WB 释放 | planned |
| EC-IDLE-EMPTY | 空池所有 valid=0 连续多拍 | 空池与占用池空闲的基线状态不同 | 正确输出稳定在空池基线；错误出现虚假事件 | 连续上升沿输出比较 | planned |
| EC-IDLE-OCCUPIED | 占用池无流水发起时全 valid=0 | 占用池验证无虚假释放，与空池分开 | 正确指针/所有权稳定；错误空闲自动推进 | 空闲窗口与后续恢复 WB 比较 | planned |
| EC-IDLE-PIPELINE | 准备释放或恢复流水未完成时空拍 | 流水排空窗口与静止空闲分开；窗口定义 inferred | 正确仅未完成流水推进后稳定；错误空闲取消或重复推进 | 逐拍流水输出至排空 | planned 与 gap 待窗口确认 |
| EC-IDLE-TOXIC | 所有 valid=0 且无效 payload 端口注入非零值 | 毒化 payload 检验 valid 门控，与普通 idle 分开 | 正确毒化不生效；错误忽略 valid 直接使用 payload | 毒化窗口输出与后续正常事务 | planned |
| EC-CAP-EXACT120 | 合法请求恰填满 120 流 | 满池容量上界需独立样本 | 正确无丢流且释放守恒；错误溢出覆盖或丢流 | 释放计数/指针累计与容量账本 | planned |
| EC-CAP-REMAIN1 | 已占 119 流余 1 再分配 1 流 | 余 1 边界与余 2 分开，验证最小余量 | 正确分配 1 流且不超容量；错误拒绝或越界 | 同容量账本 | planned |
| EC-CAP-REMAIN2 | 已占 118 流余 2 再分配 2 流 | 余 2 边界验证多流恰好填满 | 正确分配 2 流且不超容量；错误超界或部分丢流 | 同容量账本 | planned |
| EC-CAP-CROSSTAIL | 分配尾部接近 119 的多流请求跨尾 | 跨尾与非跨尾回绕分解路径不同 | 正确模 120 连续跨尾；错误截断或覆盖 | 释放与指针逐项核对 | planned |
| EC-CAP-REDIRECT-FULL | 接近满容量时 redirect 恢复并重新填充 | 满容量附近恢复回退与重分配交叉 | 正确尾部回退且不溢出；错误恢复尾部越界或丢流 | 恢复指针与重分配释放账本 | planned |
| EC-CAP-ADMISSION-OOD | 超过 120 或依赖 full/canAccept 的输入 | 无导出响应，非法域不作为本层功能反例 | 正确由激励账本约束并标出域；错误虚构 full 拒绝检查 | 规格与报告移交父级/上游 | out-of-domain |

### 2.3 类别 × 结果域矩阵

下表是正文维度的有限矩阵；逐场景结果状态以第 6 节 YAML `behavior_matrix` 为准，当前没有任何 pass/fail。

| 行为类 | 正常完成与释放 | 抑制与重复写回 | 取消与恢复 | 复位终止 | 边界容量与回绕复用 | 空闲与无效输入 | 未证明与出域 |
|---|---|---|---|---|---|---|---|
| 接口 IFACE | planned S-IFACE-BIND | na 无写回门控 | na | na | na | planned S-IFACE-BIND 无效拍不比较 | out-of-domain S-IFACE-NOTEXPORTED |
| 复位 RESET | planned S-RESET-EMPTY | na | planned S-RESET-RECOVER | planned S-RESET-INFLIGHT、S-RESET-NOSYNCPIPE | na | planned S-RESET-NOSYNCPIPE | gap 复位生效沿与清空拍数待 owner |
| 区间 ALLOC | planned S-ALLOC-SINGLE、S-ALLOC-MULTI、S-ALLOC-ALL8 | na | planned S-ALLOC-ZERO-SPARSE 经后续恢复观察 | na | planned S-ALLOC-MULTI 16 流上限 | na | out-of-domain S-CAP-ADMISSION-OOD |
| 完成 COMPLETE | planned S-COMPLETE-NORMAL | planned S-COMPLETE-NEEDREP、S-COMPLETE-NOADDR、S-COMPLETE-BOTH | planned S-RACE-WB-REDIRECT | na | na | na | out-of-domain S-COMPLETE-IDENTITY-OOD |
| 释放顺序 ORDER | planned S-ORDER-OOO、S-ORDER-PARTIAL、S-ORDER-MAX8 | na | planned S-ORDER-REDIRECT-EXCL | na | planned S-ORDER-MAX8 每拍 8 项上限 | na | na |
| 释放时序 TIMING | planned S-TIMING-PHASE、S-TIMING-CONT-BATCH | planned S-TIMING-SAMECYCLE-WB | planned S-TIMING-CONT-BATCH | na | na | na | gap 实际拍数与 RTL 对齐待波形 |
| 空状态 EMPTY | gap S-EMPTY-PORT | na | na | na | na | na | gap 无 io_lqEmpty 端口，owner 未确认 |
| 回绕复用 REUSE | planned S-REUSE-OLD-SLOT | na | planned S-RACE-REUSE-AFTER-RECOVER | planned S-RESET-EMPTY 从 0 号重新开始 | planned S-REUSE-WRAP、S-REUSE-MULTILAP、S-CAP-CROSSTAIL | na | na |
| 重定向 REDIRECT | planned S-REDIRECT-FLUSHAFTER、S-REDIRECT-FLUSHITSELF、S-REDIRECT-FORMERLATTER、S-REDIRECT-ROBWRAP、S-REDIRECT-ZERO | na | planned S-REDIRECT-SAMEDISPATCH、S-REDIRECT-ALL | na | planned S-REDIRECT-ALL 满池全取消 | na | na |
| 恢复 RECOVER | planned S-RECOVER-OLDRELEASE | na | planned S-RECOVER-SINGLE、S-RECOVER-ADJACENT、S-RECOVER-CONT | planned S-RESET-RECOVER | planned S-RECOVER-TAIL-CLAMP | planned S-IDLE-PIPELINE | gap N..N+3 拍数与相邻协议待确认 |
| 重叠竞争 RACE | planned S-RACE-REUSE-AFTER-RECOVER | planned S-RACE-WB-REDIRECT | planned S-RACE-WB-REDIRECT、S-RACE-DISPATCH-REDIRECT、S-RACE-RELEASE-RECOVER | na | planned S-RACE-REUSE-AFTER-RECOVER | na | gap 重叠优先级待 owner 确认 |
| 空闲 IDLE | planned S-IDLE-OCCUPIED | na | planned S-IDLE-PIPELINE | na | planned S-IDLE-EMPTY | planned S-IDLE-TOXIC | gap 排空窗口待 owner 确认 |
| 容量 CAPACITY | planned S-CAP-EXACT120、S-CAP-REMAIN1、S-CAP-REMAIN2 | na | planned S-CAP-REDIRECT-FULL | na | planned S-CAP-CROSSTAIL | na | out-of-domain S-CAP-ADMISSION-OOD |
| 父级集成 | out-of-domain 由父级承接 | out-of-domain | out-of-domain | out-of-domain | out-of-domain | out-of-domain | out-of-domain LoadQueue/LsqEnqCtrl/StoreQueue 集成与取消反馈 |

### 2.4 大空间、抽样理由与未分类项

- 完整笛卡尔空间包含 120 个槽位、8 路 dispatch × numLsElem 0..16 × 稀疏模式、3 路 WB × 两类门控、ROB 160 深度与 flag/former/latter 年龄、redirect level × 取消集合 × 同拍事件以及多圈回绕；规模巨大，不做全笛卡尔积。
- 定向理由：每个维度按可观察结果差异拆成等价类与边界（空池/满池、余 1/2、跨尾、119→0、多圈、former/latter、ROB 环绕、0 流/稀疏/8 路、最大 16 流、触发与不触发完成门控、取消零/部分/全部、释放满 8 项、三阶段恢复与相邻/连续 redirect、各类同拍交叉）。这些边界能区分正确规则与代表性错误算法；普通中间值不改变结果域，避免无信息重复。
- 后续约束随机只作为大空间补充，不替代上述定向等价类；随机结果必须仍由同一独立账本与检查点比较，未覆盖的高维组合作为残余记录，不因命中 bin 宣称穷举。
- 未分类项：本轮没有发现无法归入上述类别或结果域的合法输入族。明确出域项为未导出的容量准入/full 协议（S-CAP-ADMISSION-OOD、S-IFACE-NOTEXPORTED）、已删除的 WB 身份/异常字段（S-COMPLETE-IDENTITY-OOD）以及父级集成取消反馈；明确未证明项为 `lqEmpty` 时序（S-EMPTY-PORT，deferred）。
- 禁止副作用：不得读取 DUT 内部寄存器生成 expected；不得把上游整机容量/取消行为当本层观察；不得在 valid=0 时比较 payload；不得用合法域外输入（超过 120、单请求超过 16 流、同拍 WB 同槽、stale WB、reset 期非 idle）制造反例。

### 2.5 基础事务 API 契约与最小独立判据

- 最小合法事务（producer 合同）：reset 高有效且所有 valid 输入为 0 保持至少 6 拍并留空拍；随后 dispatch 单 lane `valid=1`、完整字段、`numLsElem=1`、`lqIdx=(flag=0,value=0)`、合法 `robIdx`；后续上升沿送 `ldin` 单路 `valid=1`、`updateAddrValid=1`、`need_rep=0` 指向 `lq_idx_value=0`；观察响应后结清义务。
- 事务阶段语义：
  - 发射（emission）：请求在 env API 边界完成字段与合法域校验并放到 driver 输入；未知字段、缺失字段和越域值在发射前报错，省略的 lane/entry 视为 idle lane，不以默认零补齐已声明 lane 的缺失字段。
  - 接受（acceptance）：本 top 无 ready/背压端口；在 clock 上升沿，请求中 `valid=1` 的 lane/entry 被接受，`valid=0` 的项不被接受，接受沿 tick 与接受集合由 `CycleOutcome.accepted` 记录。
  - 响应（response）：同一上升沿采样的输出字段以 `OutputResponse` 返回并保留在有界 history 中；`valid=0` 的 payload 为 don't-care，不比较；`ldWbPtr` 与 `lqRecoverStall` 按电平比较。
  - 结束（completion）：`finish` 只排空观察并结清逐身份义务，不自动补响应、reset 或额外推进；zero-accept、accept-but-not-complete、duplicate-completion 均失败。
- API 边界的无状态合法域检查：完整字段集；位宽；有效 dispatch 的 `numLsElem` 为 0..16 且 `lq_value<120`；有效 WB 的 `lq_idx_value<120`；同拍有效 WB 地址互不相同；单个 dispatch 拍总流数不超过 120；reset 至少 6 拍且输入 idle；`valid=0` 的非零毒化 payload 允许用于 valid 门控场景。
- 历史相关约束仍由独立账本/模型核对，不由 RTL 或端口现状推断：每 lane `lqIdx` 等于独立分配起点（稀疏 lane 紧凑无洞）、跨拍活跃加预留不超过 120、WB 目标当前占用且未完成、ROB 年龄顺序与 former/latter、redirect 合法编码。阶段 9 的 `minimal_single_stream_dispatch` 为后续基础 API 测试给出满足该起点的最小合法事务；完整历史账本留给模型/用例阶段，不在这里用读取 DUT 输出替代。
- 基础 API 独立判据（来源为合同第 2、3 节与独立指针公式，不读取 RTL/实际输出生成）：
  - O-BASIC-RESET：reset 并排空后 `ldWbPtr=(0,0)`、`lqDeq_valid=0`、`lqRedirect_valid=0`、`lqRecoverStall=0`；无效 payload 不比较。
  - O-BASIC-RELEASE：一笔合法单流 dispatch 与合法完成 WB 后，在有界观察窗口内恰有一次 `lqDeq_valid=1` 且 `lqDeq_bits=1`，`ldWbPtr` 按独立公式 `flag=(serial//120)%2`、`value=serial%120` 前移 1 项（119→0 时翻转 flag），无 `lqRedirect`/stall 与额外释放，义务结清。
- 拍数边界：合同第 3 节与第 7 节的 N/N+1/N+2 释放延迟仍为 inferred gap（S-TIMING-PHASE）；基础 API 判据只要求有界活性与守恒，不宣称精确拍数，也不靠延长等待或缩小比较范围掩盖差异，时序场景将用真实波形对齐。
- 本阶段只实现接口与最小独立判据，不运行尚未实现的功能模板，不把环境自检或接口检查当作 DUT 功能 PASS。

## 3. 独立 oracle 与预期来源

所有 expected 都由输入历史驱动，模型不读取 DUT 内部寄存器、driver 日志或 RTL 分支表达式。以下来源表记录适用域、身份/粒度、代表性错误算法与区分样本；实现位置在后续环境/模型阶段落到实际监视器、独立模型与 checker（本阶段尚未创建，不预建占位实现）。

| oracle ID | 来源与版本/条款 | 适用范围 | 身份与粒度 | 代表性错误算法与区分样本 | 状态 |
|---|---|---|---|---|---|
| O-IFACE | 实际 top 端口表 VirtualLoadQueue.sv#L46-L130 与合同 §1 | 导出端口方向/位宽、valid-only、无效 payload 不比较 | 位宽与 valid 位级别 | 错误比较 valid=0 payload 或绑定未导出端口；S-IFACE-BIND | inferred |
| O-RESET | 合同 §2、§5 与独立空池账本 | 复位终止旧生命周期并从 0 号开始 | 绝对序号生命周期 | 错误保留准备批次/恢复响应；S-RESET-* | inferred |
| O-LEDGER | 合同 §2 与独立绝对序号账本 serial→flag=(serial//120)%2, value=serial%120 | 区间分配、容量 ≤120、单请求 ≤16、回绕、重用 | 每个流一个绝对 token | 错误用 7 位二进制截断、按 lane 号留洞或忽略预留容量；S-ALLOC-*、S-REUSE-*、S-CAP-* | inferred |
| O-COMPLETE | 合同 §3 与独立完成状态模型，仅 valid&&!need_rep&&updateAddrValid 置完成 | 完成门控与抑制重复报告 | 生命周期 token 上的 completed 状态 | 错误忽略 need_rep 或 updateAddrValid、把抑制当完成；S-COMPLETE-* | inferred |
| O-PREFIX | 合同 §3 与独立准备批次账本，连续前缀上限 8 且排除本拍取消项 | 释放前缀、每拍上限、两阶段相位、同拍 WB 不提前 | 从队头起的连续完成 token | 错误年轻项越过头、每拍超 8、同拍 WB 零延迟、重复扫描旧头；S-ORDER-*、S-TIMING-* | inferred |
| O-ROBAGE | 合同 §2、§4 与独立解环 ROB 年龄/取消账本 | flushAfter/flushItself、former/latter、ROB 环绕、同拍 dispatch 取消 | ROB slot 解环年龄与 isFormer 身份 | 错误用 8 位整数大小比较年龄或忽略 isFormer；S-REDIRECT-* | inferred |
| O-RECOVERY | 合同 §4 恢复表与独立恢复事务队列 | 单次/相邻/连续恢复、stall 窗口、回退尾部、老项释放交叉 | 按输入沿排队的恢复事务与绝对尾部 | 错误用最后一次 redirect 覆盖前一次、尾部越过新头、忽略同拍流数；S-RECOVER-* | inferred |
| O-RACE | 合同 §2、§4 与独立并发守恒账本 | WB/redirect、dispatch/redirect、release/recover、恢复后重用 | 全生命周期 token 守恒 | 错误复活取消项、重复释放或把新生命周期判为已完成；S-RACE-* | inferred |
| O-IDLE | 合同 §4、§5 与独立排空账本 | 空闲窗口、无效 payload 毒化、流水排空 | 输出事件与稳定电平 | 错误忽略 valid 使用毒化 payload、空闲仍推进所有权；S-IDLE-* | inferred |
| O-EMPTY | 合同 §1、§3 的 lqEmpty 定义但无公开输出 | 无适用观察域 | 无 | 无独立可比较输出；不能以内部状态或 active 条目数替代；S-EMPTY-PORT | open |

身份与粒度说明：LQ 身份在输入侧由独立绝对序号建立，物理槽位号只是 wrap 后的投影，不能用槽号相等推断同一生命周期；ROB 身份由 `robIdx_flag/value/isFormer` 在输入侧建立并按解环顺序比较；释放粒度是每个流（token），不是槽位范围或字节地址；WB 触发粒度是同一生命周期槽位，只允许一次最终合法完成。成对控制：每个等价类在后续实现自检时需构造代表性错误算法（如 mod 128 截断、忽略门控、覆盖恢复事务）验证独立检查拒绝，同时验证正确算法通过；自检通过只证明检查有区分性，不证明 RTL 行为。

## 4. 场景清单与完成义务

每个场景有唯一 ID 并绑定一条已声明 requirement；完整 stimulus/expected/oracle/completion 见第 6 节 YAML。按 requirement 汇总如下（状态均为本阶段处置，不是运行结果）。

| Requirement | active 场景 | deferred 或 out-of-domain 处置 |
|---|---|---|
| VLQ-IFACE | S-IFACE-BIND | out-of-domain S-IFACE-NOTEXPORTED |
| VLQ-RESET | S-RESET-EMPTY、S-RESET-INFLIGHT、S-RESET-RECOVER、S-RESET-NOSYNCPIPE | 无 |
| VLQ-INTERVAL | S-ALLOC-SINGLE、S-ALLOC-MULTI、S-ALLOC-ZERO-SPARSE、S-ALLOC-ALL8 | 无 |
| VLQ-COMPLETE | S-COMPLETE-NORMAL、S-COMPLETE-NEEDREP、S-COMPLETE-NOADDR、S-COMPLETE-BOTH | out-of-domain S-COMPLETE-IDENTITY-OOD |
| VLQ-ORDER | S-ORDER-OOO、S-ORDER-PARTIAL、S-ORDER-MAX8、S-ORDER-REDIRECT-EXCL | 无 |
| VLQ-TIMING | S-TIMING-PHASE、S-TIMING-SAMECYCLE-WB、S-TIMING-CONT-BATCH | 无 |
| VLQ-EMPTY | 无（不可观察） | deferred S-EMPTY-PORT |
| VLQ-REUSE | S-REUSE-WRAP、S-REUSE-MULTILAP、S-REUSE-OLD-SLOT | 无 |
| VLQ-REDIRECT | S-REDIRECT-FLUSHAFTER、S-REDIRECT-FLUSHITSELF、S-REDIRECT-FORMERLATTER、S-REDIRECT-ROBWRAP、S-REDIRECT-ZERO、S-REDIRECT-ALL、S-REDIRECT-SAMEDISPATCH | 无 |
| VLQ-RECOVER | S-RECOVER-SINGLE、S-RECOVER-ADJACENT、S-RECOVER-CONT、S-RECOVER-OLDRELEASE、S-RECOVER-TAIL-CLAMP | 无 |
| VLQ-RACE | S-RACE-WB-REDIRECT、S-RACE-DISPATCH-REDIRECT、S-RACE-RELEASE-RECOVER、S-RACE-REUSE-AFTER-RECOVER | 无 |
| VLQ-IDLE | S-IDLE-EMPTY、S-IDLE-OCCUPIED、S-IDLE-PIPELINE、S-IDLE-TOXIC | 无 |
| VLQ-CAPACITY | S-CAP-EXACT120、S-CAP-REMAIN1、S-CAP-REMAIN2、S-CAP-CROSSTAIL、S-CAP-REDIRECT-FULL | out-of-domain S-CAP-ADMISSION-OOD |

完成义务约定：每个 active 场景都必须在后续真实运行中等待其声明 completion 达到——分配合法区间必须追踪到实际释放或合法恢复；抑制完成样本先观察至少 3 个上升沿头不前移，再要求后续合法 WB 实际释放；复位场景要求复位后完成至少一次新的分配→完成→释放闭环且无旧泄漏；恢复场景等待 stall 解除、实际 lqRedirect 响应与幸存项释放；取消场景等待取消项永不释放与存活项实际释放；所有场景都要用独立账本结清累计分配=释放+取消+在途（或显式保留范围）。

## 5. 残余与退出影响

- `lqEmpty` open：实际 top 无 `io_lqEmpty`，S-EMPTY-PORT 为 deferred，矩阵行为 gap；关闭条件为设计 owner/用户确认合同过期并移出范围，或提供含该端口的 top。当前不计 PASS。
- 所有 13 条 requirement 仍为 inferred：缺 owner 批准的独立设计规格；矩阵 planned 只表示计划执行，不能作为已确认 oracle 或通过结论。
- 独立判据不足而保留 gap 的方面：S-TIMING-PHASE 与 S-TIMING-CONT-BATCH 的实际 N/N+1 拍数需与生成 RTL 波形对齐；S-RECOVER-SINGLE/S-RECOVER-ADJACENT 的 N..N+3 拍数与相邻 redirect 合法间隔待确认；S-RACE-WB-REDIRECT 的重叠优先级待 owner 确认；S-IDLE-PIPELINE 的排空窗口待 owner 确认；S-RESET-NOSYNCPIPE 的复位清空规则待 owner 确认。这些 gap 的关闭条件是 owner 确认或首个真实运行波形对齐，差异按合同问题上报，不静默按 RTL 改 expected。
- out-of-domain：S-IFACE-NOTEXPORTED、S-COMPLETE-IDENTITY-OOD、S-CAP-ADMISSION-OOD 由父级/上游承接，不计本层 checked，也不扩大为非法激励。
- 本阶段未编译、未运行 DUT、未生成任何 run/nodeid，因此本文件的 `behavior_matrix` 不含 pass/fail 行，也没有把 planned 或 gap 写成通过。

## 6. 结构化场景与行为矩阵

```yaml
kind: verification
dut: VirtualLoadQueue
behavior_matrix:
  - scenario: S-IFACE-BIND
    outcome: 有效与无效输出拍按 valid-only 采样且端口方向位宽正确
    status: planned
  - scenario: S-IFACE-NOTEXPORTED
    outcome: 未导出接口不虚构握手或背压义务
    status: out-of-domain
    reason: canAccept/sqCanAccept/needAlloc/resp/lqFull/ldin.ready 未从实际 top 导出，由父级上游承接
  - scenario: S-RESET-EMPTY
    outcome: 空池复位后回到 0 号生命周期并可实际完成释放
    status: planned
  - scenario: S-RESET-INFLIGHT
    outcome: 非空占用与已准备释放批次被复位作废且无泄漏
    status: planned
  - scenario: S-RESET-RECOVER
    outcome: 恢复中复位终止旧恢复事务且无残留响应
    status: planned
  - scenario: S-RESET-NOSYNCPIPE
    outcome: 无复位输出流水在复位后空闲拍清空
    status: planned
  - scenario: S-RESET-NOSYNCPIPE
    outcome: 复位保持拍数与无复位流水清空规则确认
    status: gap
    reason: 复位生效沿与清空拍数仅 inferred，需 owner 确认；当前仅按合同假设至少 6 拍加空拍核对
  - scenario: S-ALLOC-SINGLE
    outcome: 单流区间分配经合法 WB 后实际释放
    status: planned
  - scenario: S-ALLOC-MULTI
    outcome: 2/3/5/16 流请求连续紧凑区间释放守恒
    status: planned
  - scenario: S-ALLOC-ZERO-SPARSE
    outcome: 0 流不占槽且稀疏 lane 紧凑无洞
    status: planned
  - scenario: S-ALLOC-ALL8
    outcome: 8 路全有效区间按 lane 顺序拼接
    status: planned
  - scenario: S-COMPLETE-NORMAL
    outcome: 合法写回标记完成并只释放一次
    status: planned
  - scenario: S-COMPLETE-NEEDREP
    outcome: need_rep=1 重复写回不完成且后续合法 WB 才释放
    status: planned
  - scenario: S-COMPLETE-NOADDR
    outcome: updateAddrValid=0 不完成且后续合法 WB 才释放
    status: planned
  - scenario: S-COMPLETE-BOTH
    outcome: 双重抑制不完成且后续合法 WB 才释放
    status: planned
  - scenario: S-COMPLETE-IDENTITY-OOD
    outcome: 已删除的 WB 身份与异常字段拒绝不属于本层
    status: out-of-domain
    reason: WB 的 ROB/LQ-flag 身份及异常/地址/向量字段已从 top 删除，合法 WB 域由上游父级保证
  - scenario: S-ORDER-OOO
    outcome: 年轻项先完成不越过未完成队头
    status: planned
  - scenario: S-ORDER-PARTIAL
    outcome: 只释放队头起连续已完成前缀
    status: planned
  - scenario: S-ORDER-MAX8
    outcome: 每拍最多释放 8 项并分批结清
    status: planned
  - scenario: S-ORDER-REDIRECT-EXCL
    outcome: 同拍 redirect 取消项不进入释放前缀
    status: planned
  - scenario: S-TIMING-PHASE
    outcome: 单批 N 选批 N+1 前移并报告同一批次
    status: planned
  - scenario: S-TIMING-PHASE
    outcome: 实际 N/N+1 拍数与生成 RTL 边沿对齐
    status: gap
    reason: 合同 §3 拍数仅 inferred 源码推导，需首个真实运行波形对齐或上报合同差异；当前不计 PASS
  - scenario: S-TIMING-SAMECYCLE-WB
    outcome: 同拍 WB 不零延迟释放
    status: planned
  - scenario: S-TIMING-CONT-BATCH
    outcome: 连续批次不重复扫描或重复报告
    status: planned
  - scenario: S-EMPTY-PORT
    outcome: 通过公开输出观察 lqEmpty 时序
    status: gap
    reason: 实际 top 无 io_lqEmpty 端口，无可观察路径；待设计 owner 确认合同过期或提供含端口 top
  - scenario: S-REUSE-WRAP
    outcome: 119→0 回绕与两种 flag 计数指针一致
    status: planned
  - scenario: S-REUSE-MULTILAP
    outcome: 多圈回绕累计守恒且无二进制截断
    status: planned
  - scenario: S-REUSE-OLD-SLOT
    outcome: 旧槽重分配不继承完成状态且新合法 WB 后才释放
    status: planned
  - scenario: S-REDIRECT-FLUSHAFTER
    outcome: level=0 取消更年轻项并保留老项
    status: planned
  - scenario: S-REDIRECT-FLUSHITSELF
    outcome: level=1 连同同 slot 取消且更老项保留
    status: planned
  - scenario: S-REDIRECT-FORMERLATTER
    outcome: former/latter 与同 flag/value 不同 isFormer 精确区分
    status: planned
  - scenario: S-REDIRECT-ROBWRAP
    outcome: ROB 回绕按解环年龄判定取消集合
    status: planned
  - scenario: S-REDIRECT-ZERO
    outcome: 取消零项不误取消且正常释放
    status: planned
  - scenario: S-REDIRECT-ALL
    outcome: 取消全部项后无旧项释放且新分配正常
    status: planned
  - scenario: S-REDIRECT-SAMEDISPATCH
    outcome: 同拍 dispatch 被取消不建条目但流数计入恢复取消数
    status: planned
  - scenario: S-RECOVER-SINGLE
    outcome: 单次 redirect 的 stall 窗口与恢复指针及取消数对齐
    status: planned
  - scenario: S-RECOVER-SINGLE
    outcome: 实际 N..N+3 恢复相位与 RTL 对齐
    status: gap
    reason: 合同 §4 恢复表拍数仅 inferred，需波形对齐；不一致按合同问题上报
  - scenario: S-RECOVER-ADJACENT
    outcome: 相邻 redirect 恢复事务分别保留
    status: planned
  - scenario: S-RECOVER-ADJACENT
    outcome: 相邻 redirect 合法间隔与恢复拍数确认
    status: gap
    reason: 合同 §4 未展开相邻 redirect 拍数，需 owner 确认与波形对齐
  - scenario: S-RECOVER-CONT
    outcome: 连续 redirect 各自响应且不覆盖前一次
    status: planned
  - scenario: S-RECOVER-OLDRELEASE
    outcome: 恢复期老项继续释放且尾部不低于新头
    status: planned
  - scenario: S-RECOVER-TAIL-CLAMP
    outcome: 回退尾部钳制于新释放头且跨物理 0 边界正确
    status: planned
  - scenario: S-RACE-WB-REDIRECT
    outcome: 同拍 WB 与 redirect 取消项不复活且存活项完成生效
    status: planned
  - scenario: S-RACE-WB-REDIRECT
    outcome: 重叠事件优先级确认
    status: gap
    reason: 合同 §2/§4 未显式规定同拍 WB 与 redirect 优先级，需 owner 确认；确认前不作为独立 oracle
  - scenario: S-RACE-DISPATCH-REDIRECT
    outcome: 同拍 dispatch 与 redirect 后账本守恒
    status: planned
  - scenario: S-RACE-RELEASE-RECOVER
    outcome: 释放批次与恢复重叠时老项释放不受影响
    status: planned
  - scenario: S-RACE-REUSE-AFTER-RECOVER
    outcome: 恢复后旧槽重用不继承已完成状态
    status: planned
  - scenario: S-IDLE-EMPTY
    outcome: 空池空闲窗口输出稳定
    status: planned
  - scenario: S-IDLE-OCCUPIED
    outcome: 占用池空闲窗口无虚假释放
    status: planned
  - scenario: S-IDLE-PIPELINE
    outcome: 空闲拍仅未完成流水推进后排空稳定
    status: planned
  - scenario: S-IDLE-PIPELINE
    outcome: 流水排空窗口边界确认
    status: gap
    reason: 合同 §5 未给有限排空拍数，需 owner 确认；当前只在有限观察窗口核对稳定
  - scenario: S-IDLE-TOXIC
    outcome: 无效端口毒化 payload 不生效
    status: planned
  - scenario: S-CAP-EXACT120
    outcome: 恰满 120 不丢流并释放守恒
    status: planned
  - scenario: S-CAP-REMAIN1
    outcome: 余 1 边界合法分配与释放
    status: planned
  - scenario: S-CAP-REMAIN2
    outcome: 余 2 边界合法分配与释放
    status: planned
  - scenario: S-CAP-CROSSTAIL
    outcome: 跨 119→0 多流分配不截断
    status: planned
  - scenario: S-CAP-REDIRECT-FULL
    outcome: 满载附近 redirect 恢复回退不溢出
    status: planned
  - scenario: S-CAP-ADMISSION-OOD
    outcome: 未导出的容量准入与 full 拒绝不作为本层检查
    status: out-of-domain
    reason: canAccept/sqCanAccept/needAlloc/resp/lqFull 未从 top 导出，容量准入由 LoadQueue/LsqEnqCtrl 父级与上游承接
scenarios:
  - id: S-IFACE-BIND
    requirement: VLQ-IFACE
    stimulus: 复位后空池，测试平台代驱上游 dispatch 生产者经 io_enq_req_0 送一笔合法单流，WB 生产者经 io_ldin_0 送该生命周期合法完成；同时在 valid=0 的其余输入端口放置非零毒化 payload；被驱 DUT 在 clock 上升沿采样输入，观察者在每个 clock 上升沿采样输出，信号语义为单周期 valid 事件且无 ready 握手
    expected: 端口方向位宽与 top 一致；有效拍输出与独立账本一致；valid=0 时只检查 valid 不比较 payload；未导出接口不被访问
    oracle: 实际 top 端口表 VirtualLoadQueue.sv#L46-L130 与合同 §1；输入合法性由独立激励账本保证
    completion: 有效与无效输出拍各至少一次；无效拍不产生虚假比较；所有驱动输入合法且未绑定未导出接口
    status: active
  - id: S-IFACE-NOTEXPORTED
    requirement: VLQ-IFACE
    stimulus: 不绑定 canAccept/sqCanAccept/needAlloc/resp/lqFull/ldin.ready 等未导出接口，无事务可发
    expected: 本层不可观察这些接口，不虚构 ready/valid 握手或背压义务
    oracle: 实际 top 端口表与合同 §1 的决策边界
    completion: 在规格与报告显式标为父级上游承接；不计本层 checked
    status: out-of-domain
    reason: 这些接口未从 top 导出 VirtualLoadQueue.sv#L46-L130，由 LoadQueue/LsqEnqCtrl 父级与上游承接，本层只约束激励合法性
  - id: S-RESET-EMPTY
    requirement: VLQ-RESET
    stimulus: reset 生产者在初始或空池时拉高 reset 至少 6 拍且所有 valid 输入为 0，释放后留若干空拍；随后 dispatch 生产者经 io_enq_req_0 从 0 号槽送合法单流，WB 生产者经 io_ldin_0 送合法完成；观察者在 clock 上升沿采样输出
    expected: 复位释放并排空无复位流水后 io_ldWbPtr_flag/value=0、io_lqDeq_valid=0、io_lqRedirect_valid=0、io_lqRecoverStall=0；重新 dispatch 从 0 号生命周期开始并可实际释放
    oracle: 合同 §2/§5 与独立空池绝对序号账本
    completion: 复位后至少完成一次分配到合法完成到实际释放闭环且指针从 0 开始，无旧状态泄漏
    status: active
  - id: S-RESET-INFLIGHT
    requirement: VLQ-RESET
    stimulus: 在非空占用且存在部分完成项与已准备释放批次的时刻，reset 生产者拉高 reset 至少 6 拍并令输入 idle，释放后留空拍；之后重新合法 dispatch 并完成释放，观察者逐拍采样
    expected: 旧生命周期与准备释放批次被作废，不产生后续 lqDeq 或指针前移；输出回到空池基线；新事务从 0 号槽开始
    oracle: 合同 §2/§5 与独立账本，其中 reset 终止旧生命周期
    completion: 复位前在途与准备批次全部标记作废；复位后实际完成至少一次新闭环，无旧批次泄漏
    status: active
  - id: S-RESET-RECOVER
    requirement: VLQ-RESET
    stimulus: 在 redirect 恢复流水进行中即已观察 io_lqRecoverStall=1 或待响应阶段施加 reset 至少 6 拍、输入 idle，释放后留空拍；之后重新 dispatch 并完成释放
    expected: 旧恢复事务被终止，不产生残留 io_lqRedirect_valid 或 io_lqRecoverStall；重新从 0 号生命周期开始并可正常释放
    oracle: 合同 §2/§4/§5 与独立恢复事务队列，其中 reset 清空队列
    completion: 恢复中 reset 后无旧恢复响应泄漏；新的分配完成释放闭环实际执行
    status: active
  - id: S-RESET-NOSYNCPIPE
    requirement: VLQ-RESET
    stimulus: 在带复位寄存器与无复位输出流水均非初态时施加 reset 至少 6 拍，期间与释放后前若干拍所有 valid 输入为 0，观察者逐拍采样全部输出
    expected: 带复位状态回到空池；无复位输出流水在留出的空闲拍内清空，不残留旧 lqDeq/lqRedirect/stall 值
    oracle: 合同 §2 与独立空池预期，其中 reset 终止旧生命周期
    completion: 复位释放后的空闲窗口内输出全部达到空池基线；保持拍数与清空规则保持 inferred 待 owner 确认
    status: active
  - id: S-ALLOC-SINGLE
    requirement: VLQ-INTERVAL
    stimulus: dispatch 生产者经 io_enq_req_0 在合法容量内发送单路单流请求 numLsElem=1 且 robIdx/lqIdx 合法，WB 生产者经 io_ldin_0 在后续上升沿送合法完成，观察者采样 lqDeq 与 ldWbPtr
    expected: 独立账本分配 1 个连续槽位，释放计数累计 1 且 ldWbPtr 前移 1 项，无额外释放
    oracle: 合同 §2 与独立 dispatch 绝对序号账本
    completion: 该区间经合法 WB 后实际释放并结清，无未偿还条目
    status: active
  - id: S-ALLOC-MULTI
    requirement: VLQ-INTERVAL
    stimulus: dispatch 生产者经 io_enq_req_0 依次发送 numLsElem=2、3、5、16 的单 lane 请求，容量合法，随后各生命周期经 io_ldin_* 合法 WB 完成
    expected: 每个请求占用 numLsElem 个紧凑连续槽位，累计释放数与指针前移等于分配总量；16 流样本无截断
    oracle: 合同 §2 与独立 dispatch 绝对序号账本，单请求流数上限 16
    completion: 所有样本区间经合法 WB 实际释放并逐项对账，最大 16 流样本已执行
    status: active
  - id: S-ALLOC-ZERO-SPARSE
    requirement: VLQ-INTERVAL
    stimulus: 8 路 dispatch 中仅稀疏 lane 如 lane1 与 lane7 valid，并包含 numLsElem=0 的空区间请求；随后合法 WB 完成有效区间，观察者采样 lqDeq 与 ldWbPtr
    expected: 0 流不占槽；有效 lane 的区间按 lane 顺序紧凑相接无洞；释放计数与指针只覆盖实际分配流
    oracle: 合同 §2 与独立 dispatch 绝对序号账本
    completion: 0 流与稀疏 lane 各至少一个样本，实际分配区间经合法 WB 后释放结清
    status: active
  - id: S-ALLOC-ALL8
    requirement: VLQ-INTERVAL
    stimulus: dispatch 生产者在同一上升沿将 io_enq_req_0..7_valid 全置 1，各 lane 分配不同 numLsElem 含小值与 16 且总流数在容量内，随后对全部生命周期发送合法 WB
    expected: 8 路区间按 lane 顺序无间隙拼接，总长度等于各 lane numLsElem 之和；释放计数与 ldWbPtr 一致
    oracle: 合同 §2 与独立 dispatch 绝对序号账本
    completion: 全 8 路有效样本实际释放并结清，无丢流或重叠
    status: active
  - id: S-COMPLETE-NORMAL
    requirement: VLQ-COMPLETE
    stimulus: 对已分配且未完成的槽位，WB 生产者经 io_ldin_0 在上升沿送 valid=1、need_rep=0、updateAddrValid=1 的合法写回且同拍地址互不相同，等待释放流水，观察者逐拍采样
    expected: 该生命周期标记完成并可被前缀释放，同一生命周期最终合法完成仅一次且释放一次
    oracle: 合同 §3 与独立完成状态模型
    completion: 合法完成写回后条目实际释放且释放事件唯一，账本结清
    status: active
  - id: S-COMPLETE-NEEDREP
    requirement: VLQ-COMPLETE
    stimulus: 对占用未完成条目连续多次经 io_ldin_0 送 valid=1、need_rep=1 且 updateAddrValid 为 0 与 1 均含的写回，随后送合法完成写回，队头阻塞期间逐拍采样 ldWbPtr 与 lqDeq
    expected: 抑制写回可重复报告但不置完成，队头在至少 3 个观察上升沿内不前进；后续合法 WB 后才实际释放
    oracle: 合同 §3 与独立完成状态模型，仅 valid 且非 need_rep 且 updateAddrValid 置完成
    completion: 至少 2 次重复抑制写回与至少 3 观察沿头不前移已记录，后续合法 WB 实际释放
    status: active
  - id: S-COMPLETE-NOADDR
    requirement: VLQ-COMPLETE
    stimulus: 对占用未完成条目经 io_ldin_0 送 valid=1、updateAddrValid=0 且 need_rep 为 0 与 1 的写回，随后送合法完成写回，逐拍采样输出
    expected: updateAddrValid=0 不完成，队头至少 3 个观察上升沿不前移；后续合法 WB 后才释放
    oracle: 合同 §3 与独立完成状态模型
    completion: 抑制样本与至少 3 观察沿头不前移已记录，后续合法 WB 实际释放
    status: active
  - id: S-COMPLETE-BOTH
    requirement: VLQ-COMPLETE
    stimulus: 对占用未完成条目经 io_ldin_0 送 valid=1、need_rep=1 且 updateAddrValid=0 的写回，随后送合法完成写回，逐拍采样输出
    expected: 双重抑制不完成，队头至少 3 个观察上升沿不前移；后续合法 WB 后才释放
    oracle: 合同 §3 与独立完成状态模型
    completion: 双重抑制样本与至少 3 观察沿头不前移已记录，后续合法 WB 实际释放
    status: active
  - id: S-COMPLETE-IDENTITY-OOD
    requirement: VLQ-COMPLETE
    stimulus: 不注入 stale/wrong-epoch/异常/mmio/地址/向量 WB，这些字段已从 top 删除且无合法输入端口
    expected: 本层不要求拒绝此类写回，也不把外部约束当作已验证保护
    oracle: 合同 §1/§2 与 top 端口表
    completion: 在规格与报告标明由父级上游承接，不计本层 checked
    status: out-of-domain
    reason: WB 的 ROB/LQ-flag 身份及异常地址向量字段已从 top 删除，合法 WB 域由上游父级保证
  - id: S-ORDER-OOO
    requirement: VLQ-ORDER
    stimulus: 对同一占用区间内非队头条目先经 io_ldin_* 送合法 WB，再对队头送合法 WB，观察者逐拍采样 lqDeq 与 ldWbPtr
    expected: 年轻条目先完成不越过未完成队头；队头完成后的释放前缀按序覆盖全部连续已完成项，无重复或丢失
    oracle: 合同 §3 与独立绝对序号账本
    completion: 乱序完成样本实际释放全部条目，累计释放数等于分配流数
    status: active
  - id: S-ORDER-PARTIAL
    requirement: VLQ-ORDER
    stimulus: 构造队头起 3 项已完成、第 4 项未完成、其后若干已完成并触发释放，再补齐第 4 项完成，观察每拍 lqDeq/ldWbPtr
    expected: 第一拍只释放连续完成前缀 3 项；补齐后释放后续连续完成项；此前年轻完成项不释放
    oracle: 合同 §3 与独立绝对序号账本
    completion: 两个批次均实际报告且与账本一致，最终结清
    status: active
  - id: S-ORDER-MAX8
    requirement: VLQ-ORDER
    stimulus: 连续分配至少 10 项并全部经合法 WB 完成，触发连续释放批次，逐拍观察 io_lqDeq_valid/bits 与 io_ldWbPtr
    expected: 每拍最多释放 8 项，超过 8 项的已完成前缀分多个批次释放，累计守恒
    oracle: 合同 §3 与独立绝对序号账本，每拍上限 CommitWidth=8
    completion: 至少 1 次满 8 项批次与后续余项批次实际释放并结清
    status: active
  - id: S-ORDER-REDIRECT-EXCL
    requirement: VLQ-ORDER
    stimulus: 在队头或前缀中存在已完成项时，同拍经 io_redirect_* 送合法 redirect 取消其中部分项，随后观察多拍释放与恢复
    expected: 本拍 redirect 取消的项不进入释放前缀；未取消的连续已完成老项仍可释放；取消项永不释放
    oracle: 合同 §3/§4 与独立取消及释放前缀账本
    completion: 取消项未释放且老项实际释放，账本结清或显式保留
    status: active
  - id: S-TIMING-PHASE
    requirement: VLQ-TIMING
    stimulus: 单批释放，在 N 拍前已有连续完成前缀，N 拍后所有 valid 输入保持 0，逐拍观察 N、N+1 及之后的 io_lqDeq_valid/bits 与 io_ldWbPtr
    expected: N 拍按旧 completed 选出释放批次并清 allocated，ldWbPtr 未按新批次前移；N+1 拍前移并报告同一批次；之后不重复报告
    oracle: 合同 §3 两阶段释放表与独立准备批次账本
    completion: 完整观察 N/N+1 相位与后续空闲不重复报告；实际拍数与 RTL 对齐前保持 inferred
    status: active
  - id: S-TIMING-SAMECYCLE-WB
    requirement: VLQ-TIMING
    stimulus: 在释放决策上升沿同拍向队头经 io_ldin_0 送合法完成 WB，逐拍观察本拍与下一拍 lqDeq/ldWbPtr
    expected: 同拍刚收到的完成 WB 不零延迟成为旧状态释放前缀，该条目后续按两阶段准备后才前移并报告
    oracle: 合同 §3 与独立准备批次账本，使用旧 completed 状态
    completion: 同拍 WB 不提前释放已观察，后续正确释放并结清
    status: active
  - id: S-TIMING-CONT-BATCH
    requirement: VLQ-TIMING
    stimulus: 构造多批连续释放至少 2 批部分或满 8 项前缀，每批准备后观察下一拍，并检查已准备批次后旧头不被重复扫描
    expected: 每个 N/N+1 对只报告并前移一次，连续批次各自独立报告，无重复计数
    oracle: 合同 §3 两阶段表与独立准备批次账本
    completion: 至少 1 个连续批完整观察且无重复报告，最终结清
    status: active
  - id: S-EMPTY-PORT
    requirement: VLQ-EMPTY
    stimulus: 无合法激励可观察 lqEmpty，实际 top 无 io_lqEmpty 端口，合同 §1/§3 的 empty 时序没有公开输出路径
    expected: 本层不比较 empty 时序，不以 active 条目数或内部信号替代公开输出，保持 open 未证明
    oracle: 合同 §1/§3 lqEmpty 定义但独立依据缺失
    completion: 关闭条件为设计 owner 或用户确认合同过期移出范围或提供含 io_lqEmpty 的 top，当前无法完成
    status: deferred
    reason: 实际 top 未导出 io_lqEmpty VirtualLoadQueue.sv#L46-L130，无可观察路径，待 owner 确认合同过期或导出裁剪
  - id: S-REUSE-WRAP
    requirement: VLQ-REUSE
    stimulus: 独立绝对序号账本驱动填充与释放使 ldWbPtr 跨 value=119 到 value=0 边界，覆盖 flag=0 与 flag=1 两种状态，每项经合法 WB 实际释放
    expected: 指针与计数按模 120 回绕且 flag 随绝对序号区间正确翻转，释放计数与指针逐拍与账本一致
    oracle: 合同 §2 与独立绝对序号账本，serial 映射 flag=(serial//120)%2、value=serial%120
    completion: 119→0 双向边界与两种 flag 至少各一例，释放守恒
    status: active
  - id: S-REUSE-MULTILAP
    requirement: VLQ-REUSE
    stimulus: 连续运行超过两圈累计流数大于 240，每圈重新分配并合法完成释放，记录多圈 ldWbPtr/lqDeq
    expected: 多圈指针与 flag 序列与独立绝对序号账本一致，无二进制截断错误，累计分配等于释放
    oracle: 合同 §2 与独立绝对序号账本
    completion: 至少完成两圈完整回绕且账本累计守恒
    status: active
  - id: S-REUSE-OLD-SLOT
    requirement: VLQ-REUSE
    stimulus: 旧槽位生命周期释放后重新 dispatch 到同一物理槽位，先不发新合法 WB 并观察是否被释放，再发新合法 WB 并观察实际释放
    expected: 新生命周期不继承旧完成状态，在新合法 WB 前不得释放，新合法 WB 后可释放
    oracle: 合同 §2/§3 与独立生命周期账本
    completion: 先验证不释放再验证重新完成释放，两阶段均实际观察
    status: active
  - id: S-REDIRECT-FLUSHAFTER
    requirement: VLQ-REDIRECT
    stimulus: redirect 生产者经 io_redirect_* 送 level=0 且 robIdx_flag/value/isFormer 合法的请求取消所有更年轻 ROB slot，预置老项已完成与未完成以及年轻项占用，随后合法 WB 并观察释放与恢复
    expected: 老项保留并实际释放，更年轻项被取消且永不释放，恢复指针与取消数一致
    oracle: 合同 §4 与独立 ROB 年龄及取消账本，按解环顺序与 isFormer
    completion: 老项实际释放且取消项不释放，恢复响应与 stall 解除已观察
    status: active
  - id: S-REDIRECT-FLUSHITSELF
    requirement: VLQ-REDIRECT
    stimulus: redirect 生产者经 io_redirect_* 送 level=1，同 slot 与更年轻 slot 均占用且含完成项，随后观察释放与恢复
    expected: 同 slot 及更年轻项均取消且不释放，早于同 slot 的老项保留并可释放，恢复尾部匹配
    oracle: 合同 §4 与独立 ROB 年龄及取消账本
    completion: 同 slot 取消与老项存活释放均实际观察到，恢复响应已核对
    status: active
  - id: S-REDIRECT-FORMERLATTER
    requirement: VLQ-REDIRECT
    stimulus: dispatch 生产者送两个共享同一 robIdx_flag/value 的 former/latter 槽位即 isFormer=1 与 0，再分别以 redirect 指向 former 与 latter 并含 level=0/1 组合
    expected: isFormer=true 早于同 entry latter，同 flag/value 不同 isFormer 不视为同一 slot，取消集合按解环年龄与 isFormer 精确计算
    oracle: 合同 §2/§4 与独立 ROB 年龄及取消账本
    completion: former/latter 边界两类样本均等待实际释放或恢复闭环
    status: active
  - id: S-REDIRECT-ROBWRAP
    requirement: VLQ-REDIRECT
    stimulus: 构造 ROB value 跨越 8 位与 160 深度回绕边界的旧与新事务且年龄在合法单环半区内，对跨回绕侧送 redirect，随后观察释放与恢复
    expected: 按解环年龄而非普通整数大小判定年轻关系，取消集合与独立账本一致，老项保留
    oracle: 合同 §2/§4 与独立解环 ROB 年龄账本
    completion: 跨 ROB 回绕样本实际取消与保留并结清
    status: active
  - id: S-REDIRECT-ZERO
    requirement: VLQ-REDIRECT
    stimulus: redirect 的 ROB 位置位于所有在途项之后，送合法 level=0/1 redirect 取消零项，随后正常合法 WB 并释放
    expected: 零取消，所有在途项保留并可正常完成释放，不产生错误取消或永久 stall
    oracle: 合同 §4 与独立取消账本
    completion: 零取消样本中全部条目实际释放且 stall 解除
    status: active
  - id: S-REDIRECT-ALL
    requirement: VLQ-REDIRECT
    stimulus: 在满池或所有占用项均年轻于 redirect 的位置送合法 redirect 取消全部占用项，随后重新 dispatch 合法事务
    expected: 全部在途项取消且不释放，恢复指针回到头部且旧项不复活，后续新生命周期从恢复尾部继续工作
    oracle: 合同 §4 与独立取消账本
    completion: 全取消后无旧项释放，恢复响应与 stall 解除，新分配可完成释放
    status: active
  - id: S-REDIRECT-SAMEDISPATCH
    requirement: VLQ-REDIRECT
    stimulus: 在 redirect 输入上升沿同拍经 io_enq_req_* 送若干有效 dispatch 且其 ROB 被取消，同时预置老项，随后观察恢复与释放
    expected: 被取消的新请求不建立条目但其 numLsElem 仍进入预分配尾部并计入随后回退取消数，老项保留，恢复尾部与取消数一致
    oracle: 合同 §4 与独立 ROB 年龄及取消账本，含同拍 dispatch 取消计数
    completion: 同拍 dispatch 取消样本等待恢复指针与 stall 解除并验证老项实际释放
    status: active
  - id: S-RECOVER-SINGLE
    requirement: VLQ-RECOVER
    stimulus: 施加单次 redirect 取消若干旧项与同拍 dispatch，以 redirect 输入上升沿为 N，N 后停止新 dispatch 即观察到 stall 拍不再发，逐拍记录 N 到 N+3 的 io_lqRecoverStall、io_lqRedirect_valid/flag/value、io_ldWbPtr_flag/value、io_lqDeq_valid/bits
    expected: N 取消命中旧项并拉高 stall，N+1 捕获取消数且 dispatch 停止，N+2 回退分配尾部且不低于新释放头并由 lqRedirect.valid 给出同一实际恢复指针，N+3 无新 redirect 时 stall 解除，合同第 4 节表为 inferred
    oracle: 合同 §4 恢复表与独立恢复事务队列
    completion: 每个恢复事务等待 stall 解除、实际 lqRedirect 响应及幸存项实际释放；实际拍数需与 RTL 波形对齐
    status: active
  - id: S-RECOVER-ADJACENT
    requirement: VLQ-RECOVER
    stimulus: 施加两个相邻 redirect，位于不同输入上升沿且间隔合法，均遵守已观察 stall 拍不发新 dispatch，并保持各自取消对象与同拍 dispatch 可区分
    expected: 两次恢复事务分别保留且不被后一次覆盖，各自 lqRedirect 响应与取消数及回退尾部对应，stall 窗口按各自事务解除
    oracle: 合同 §4 与独立恢复事务队列，按时间排队
    completion: 相邻恢复各自有实际响应与 stall 解除证据，幸存项释放结清
    status: active
  - id: S-RECOVER-CONT
    requirement: VLQ-RECOVER
    stimulus: 连续施加多个 redirect 并让老项在恢复期间合法 WB 完成与释放，逐拍记录恢复与释放输出
    expected: 每个恢复事务独立捕获响应与解除，老项在恢复期继续按合法完成释放，取消数与恢复尾部与新头部一致
    oracle: 合同 §4 与独立恢复事务队列
    completion: 所有恢复事务均有响应与 stall 解除，幸存老项实际释放，无覆盖丢失
    status: active
  - id: S-RECOVER-OLDRELEASE
    requirement: VLQ-RECOVER
    stimulus: redirect 后恢复期间，对预置幸存老项经 io_ldin_* 送合法 WB 并触发释放，同时存在取消项与回退尾部
    expected: 老项在恢复期按两阶段释放，回退分配尾部不落后于新释放头，取消数与尾部一致，取消项不释放
    oracle: 合同 §3/§4 与独立恢复及释放账本
    completion: 恢复期内老项实际释放且尾部未落后头部，恢复响应与 stall 解除完成
    status: active
  - id: S-RECOVER-TAIL-CLAMP
    requirement: VLQ-RECOVER
    stimulus: 构造分配尾部接近或跨越物理 0 边界且取消数超过可回退剩余空间，使老项全部或部分释放迫使回退尾部钳制于新释放头，含 value=119 到 0 边界
    expected: 回退不越过新释放头且按模 120 正确环绕，不产生非法越界指针，老项释放与恢复响应一致
    oracle: 合同 §2/§4 与独立绝对序号及恢复账本
    completion: 尾部钳制与跨物理 0 边界样本均实际观察，幸存项释放结清
    status: active
  - id: S-RACE-WB-REDIRECT
    requirement: VLQ-RACE
    stimulus: 在同一上升沿对将被 redirect 取消的旧项经 io_ldin_* 送合法 WB 同时经 io_redirect_* 送 redirect，覆盖取消该项与保留老项两种，随后观察释放与守恒
    expected: 取消项不因同拍 WB 成为可释放项且不复活，未取消项的合法 WB 仍生效，累计分配等于释放加取消加在途
    oracle: 合同 §2/§4 与独立并发账本
    completion: 同拍 WB 与 redirect 后取消项永不释放且存活项按 WB 实际释放，账本结清
    status: active
  - id: S-RACE-DISPATCH-REDIRECT
    requirement: VLQ-RACE
    stimulus: 同拍经 io_enq_req_* 送 dispatch 与经 io_redirect_* 送 redirect 使新请求被取消，同时存在老项，随后观察恢复与释放并核对守恒
    expected: 新请求不建条目且流数计入取消数，老项不受错误影响，累计分配等于释放加取消加在途
    oracle: 合同 §2/§4 与独立并发账本
    completion: 重叠组合后账本守恒结清，无重复分配或取消
    status: active
  - id: S-RACE-RELEASE-RECOVER
    requirement: VLQ-RACE
    stimulus: 老项已完成待释放时发 redirect 取消更年轻项，使释放准备批次与恢复流水重叠，逐拍采样 lqDeq/ldWbPtr/lqRedirect/lqRecoverStall
    expected: 老项释放批次不受年轻项取消影响并继续按两阶段发布，取消项不进入释放前缀，恢复尾部不低于新释放头
    oracle: 合同 §3/§4 与独立并发账本
    completion: 释放与恢复重叠后老项实际释放且取消项不释放，恢复响应完成
    status: active
  - id: S-RACE-REUSE-AFTER-RECOVER
    requirement: VLQ-RACE
    stimulus: redirect 恢复回退后立即经 io_enq_req_* 重新 dispatch 到刚释放或取消的旧槽位，先不发新合法 WB 观察，再发新合法 WB 观察释放
    expected: 新生命周期未重新合法完成前不释放，重新完成后按账本释放，不错把旧完成状态当成新完成
    oracle: 合同 §2/§4 与独立生命周期账本
    completion: 恢复后旧槽重用先不释放再重新完成释放，两阶段实际观察
    status: active
  - id: S-IDLE-EMPTY
    requirement: VLQ-IDLE
    stimulus: 复位后空池且所有 io_enq_req_*_valid、io_ldin_*_valid、io_redirect_valid 保持 0，连续多个 clock 上升沿观察全部输出
    expected: 排空后 io_ldWbPtr_flag/value、io_lqDeq_valid、io_lqRedirect_valid、io_lqRecoverStall 稳定在空池基线，无额外事件
    oracle: 合同 §5 与独立空池账本
    completion: 连续观察窗口内输出不变，排空窗口定义保持 inferred 待 owner 确认
    status: active
  - id: S-IDLE-OCCUPIED
    requirement: VLQ-IDLE
    stimulus: 占用池中部分条目未完成且无已发起流水时，所有 valid 输入保持 0 数拍，随后恢复合法 WB 并释放
    expected: 输入撤销且流水排空后指针与所有权稳定，不产生虚假释放，恢复 WB 后按账本推进
    oracle: 合同 §5 与独立账本
    completion: 空闲窗口内输出稳定且无额外事件，恢复后行为与账本一致
    status: active
  - id: S-IDLE-PIPELINE
    requirement: VLQ-IDLE
    stimulus: 在准备释放批次已发起或恢复流水未完成的拍起保持所有 valid 输入为 0，逐拍观察直到排空，并对两类流水分别取样
    expected: 仅未完成的流水阶段在窗口内继续推进即完成已准备批次的 ldWbPtr/lqDeq 或恢复响应与 stall 解除，排空后输出稳定不再变化
    oracle: 合同 §3/§4/§5 与独立准备批次及恢复队列账本
    completion: 空拍中流水按预期完成且排空后稳定，排空窗口定义保持 inferred 待 owner 确认
    status: active
  - id: S-IDLE-TOXIC
    requirement: VLQ-IDLE
    stimulus: 所有 valid 输入为 0 时，在 8 路 dispatch 与 3 路 WB 的无效 payload 端口及 redirect 非 valid 字段注入非零毒化值并持续多个上升沿，再恢复正常合法输入
    expected: 禁用端口毒化 payload 不生效，不产生额外分配完成取消或输出，恢复后行为正常
    oracle: 合同 §1/§4/§5 与独立账本
    completion: 毒化窗口内无额外输出且状态与账本不变，恢复后事务仍正确
    status: active
  - id: S-CAP-EXACT120
    requirement: VLQ-CAPACITY
    stimulus: 由独立 dispatch 账本通过多 lane 多请求以单请求不超过 16 且各 lane 区间合法不重叠的方式将活跃区间填至恰好 120 流，全部经合法 WB 完成并释放
    expected: 恰满 120 时分配无丢流且无覆盖，全部释放计数与指针累计等于 120，账本结清
    oracle: 合同 §1/§2 与独立 dispatch 容量账本
    completion: 恰满 120 样本经实际释放结清，无溢出或丢流
    status: active
  - id: S-CAP-REMAIN1
    requirement: VLQ-CAPACITY
    stimulus: 由独立账本填至 119 流即余 1，再发 1 流请求补到 120 随后完成释放，并覆盖释放后余 1 时的再分配
    expected: 余 1 边界可合法分配 1 流而不超容量，释放与指针守恒
    oracle: 合同 §1/§2 与独立 dispatch 容量账本
    completion: 余 1 分配与释放均实际完成并结清
    status: active
  - id: S-CAP-REMAIN2
    requirement: VLQ-CAPACITY
    stimulus: 由独立账本填至 118 流即余 2，再发 2 流请求补到 120 并覆盖余 2 时部分完成的边界释放
    expected: 余 2 边界合法分配 2 流且不丢流，释放与指针守恒
    oracle: 合同 §1/§2 与独立 dispatch 容量账本
    completion: 余 2 样本实际完成释放并结清
    status: active
  - id: S-CAP-CROSSTAIL
    requirement: VLQ-CAPACITY
    stimulus: 当分配尾部位于 value 接近 119 时由 dispatch 生产者经 io_enq_req_* 发送多流请求跨越 119→0，例如从 value=116 起分配 16 流，随后合法 WB 释放
    expected: 区间按模 120 连续跨越边界且不截断不覆盖占用项，释放计数与指针与账本一致
    oracle: 合同 §2 与独立绝对序号账本
    completion: 跨尾分配样本实际释放结清，双向边界正确
    status: active
  - id: S-CAP-REDIRECT-FULL
    requirement: VLQ-CAPACITY
    stimulus: 在接近满容量如 119 或 120 时发送合法 redirect 取消部分或全部年轻项，观察恢复回退并随后重新填充至合法容量
    expected: 恢复尾部回退到正确位置且不因满容量溢出，重新填充合法不丢流，账本守恒
    oracle: 合同 §2/§4 与独立容量及恢复账本
    completion: 满载附近 redirect 恢复后重新分配释放闭环完成，账本结清
    status: active
  - id: S-CAP-ADMISSION-OOD
    requirement: VLQ-CAPACITY
    stimulus: 不注入超过 120 的非法容量输入，也不驱动不存在的 canAccept/sqCanAccept/needAlloc/resp/lqFull 端口，本层无 full 或背压响应可观察
    expected: 本层不提供容量准入拒绝检查，由独立激励账本保证输入合法性
    oracle: 合同 §1/§2 与 top 端口表以及设计规格 OBS-CANACCEPT
    completion: 在规格与报告标明由父级上游承接，不计本层 checked
    status: out-of-domain
    reason: canAccept/sqCanAccept/needAlloc/resp/lqFull 未从 top 导出，容量准入协议由 LoadQueue/LsqEnqCtrl 父级与上游承接，本层只验证合法域内行为
```
