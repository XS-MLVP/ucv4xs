
# LoadQueueUncache 验证规格

## 1. 范围、来源与依据状态

本验证规格由 `ut_project/docs/spec/design/LoadQueueUncache.md` 的 `behavior_groups`、`requirements` 与 `checkpoints` 派生，对象为 `LoadQueueUncache` 顶层真实 RTL 及其真实子模块（16 个 `UncacheEntry`、`BitMapFreeList_3`、`TwoLevelRRArbiter_1`/`Arbiter16_LqPtr`、`FastArbiter_2` 与 `PipelineRegModule`）。本阶段只细化验证边界与等价类：`planned` 表示后续拟执行的场景计划，不是 PASS；本阶段未运行 DUT、未构建原生工程、未填写任何尚未执行的 pass/fail，也不声称任何行为已验证。

输入盘点经 `UTProject(action="inspect")` 确认：`document_mode=derive` 且 `documents={}`，工作区没有启动时提供且未变化的独立原始规格文件。设计文档与整理文档来自验证侧且未获设计 owner 批准，因此本规格全部候选规则延续设计的 `inferred` 或 `open` 状态，当前没有任何 `confirmed` 的独立依据；需要负责人确认的事项保留为 `gap` 或 `deferred`，不能靠自写文档、RTL 读取结果或场景标签提升依据级别。

本规格承接设计规格中的 10 个行为族（G-SORT-FILTER、G-ALLOC-CAPACITY、G-ROLLBACK、G-BUS-ARB-PIPE、G-RESP-ROUTE、G-WAKE-BYPASS、G-EXCEPTION、G-RESET-FLUSH、G-IDLE、G-OBSERVABILITY）与 18 条要求（LQU-SORT、LQU-FILTER、LQU-ALLOC、LQU-CAPACITY、LQU-ROLLBACK、LQU-ARB、LQU-PIPE、LQU-ID、LQU-WAKE、LQU-BYPASS、LQU-EXCEPTION、LQU-RESET、LQU-FLUSH、LQU-REUSE、LQU-IDLE、LQU-OBS-READY、LQU-OBS-GPADDR、LQU-OBS-REQDATA）。每条要求都有至少一个场景承接或显式范围处置；未确认行为不删除，也不扩大为非法激励反例。

## 2. 行为划分与等价类

本层输入端口来自以下生产者角色：LDU s3 以 `io_req_0..2_valid` 与 `io_req_k_bits_*` 提交 3 路 `LqWriteBundle`（当前顶层没有 `io_req_*_ready`，输入在上升沿直接采样，无输入侧 ready 门控）；前端以 `io_redirect_valid`、`io_redirect_bits_level` 与 `io_redirect_bits_robIdx_flag/value/isFormer` 送出 redirect；ROB 以 `io_rob_pendingPtr_flag/value/isFormer` 提供 MMIO pendingPtr 许可，并以 `io_rob_mmioBusy` 接收本层状态；外部 uncache 代理接收 `io_uncache_req_valid`/`bits` 并以 `io_uncache_req_ready` 完成握手，再以 `io_uncache_idResp_valid`/`bits_mid/sid` 与 `io_uncache_resp_valid`/`bits_data/id/error/nderr` 返回响应；LDU 接收 `io_mmioWakeup_valid`/`bits_flag/value` 与 `io_ncWakeup_valid`/`bits_flag/value`（valid-only，无 ready），以 `io_bypass_k_s0Req_valid`/`bits_lqIdx_flag/value/isNCReplay/isMMIOReplay` 发起 3 路 bypass，并接收 `io_bypass_k_s1Resp_valid`/`bits_paddr` 与 `io_bypass_k_s2Resp_valid`/`bits_data/nderr/derr`；前端接收 `io_rollback_valid`/`bits_*`，异常汇总端接收 `io_exceptionInfo_valid`/`bits_*`。当前顶层没有 `io_uncache_resp_ready` 与 flush 输入端口。

等价类按以下维度划分，并在场景矩阵中显式处置：

- 排序与年龄：3 路 lane 的排列（6 种全枚举，3 路空间小，全排列直接覆盖）；稀疏有效掩码（8 种有效子集按各 lane 位置覆盖，避免只测 111）；ROB 年龄同 value 的 former/latter、同年龄同序按较小 lane、flag/value 回绕（定向边界，不依赖随机命中）。
- 过滤域：10 个导出异常位单独与组合；`rep_info_need_rep` 与 `rep_info_cause_0` 四组合（C_UNCACHE 编码映射待确认）；`nc`/`mmio` 属性三类合法组合；redirect 当前拍覆盖与不覆盖对照；前 1/2 拍窗口差异单列 deferred；`nc` 与 `mmio` 同置边界单列 deferred；混合过滤与压缩组合定向构造，区分过滤原因与容量拒绝。
- 资源状态与容量：1/2/3 路压缩分配、稀疏需求、16 槽全覆盖、余 0/1/2 与 1/2/3 路拒绝、同拍 allocate/free、多轮满池—拒绝—回收—重用。容量边界采用定向组合，不要求对 16 槽全部身份序列做笛卡尔积；按年龄与槽位可用数构造可区分正误的边界样本，覆盖最老被拒项选择与无隐藏 entry。内部槽位编号与真实 FreeList 预分配前缀/延迟缺少直接端口与独立合同，保留 gap。
- MMIO/NC 仲裁与总线寄存器：MMIO pendingPtr 许可/不许可、活动 mmioSelect 阻止 NC、NC 低/高组两级轮询与候选撤回、ready 反压保持、同拍换入换出、redirect 保留已捕获请求、MMIO 优先变化不改写已缓冲 NC。多 MMIO selector 同时活动的接口边界（历史 LQU-MMIO-IF-001）单列 deferred；8 位导出 mask 与 16 位输入 mask 的映射单列 deferred。
- 响应与身份域：7 位 mid 的合法 0..15 全覆盖与协议外 16..127 边界样本（受控负向边界，不当作正常流量）；4 位 sid 的绑定、多 mid 共用同 sid 合并、未匹配/未绑定 sid、乱序返回、已取消待回包映射（deferred）与协议外重复/无对应事务响应（out-of-domain，由外部代理协议承接）。允许多 mid→同 sid 合并与乱序，但每个已接受身份必须逐项结清。
- Wakeup 与 bypass：MMIO/NC 同类多 entry 低索引优先、低索引占用时高索引保持、跨类型同拍独立、取消同拍可见性（deferred）；bypass 3 lane 的 NC/MMIO 类型匹配、正反身份匹配、s1 paddr、s2 128 位复制 data 与四种 error/nderr 结果域、重复 lane 命中同一 entry 只消费一次但每 lane 各有响应、无效/非匹配 payload 不比较。s0→s1→s2 固定拍相位单列 deferred。
- 异常与元信息：10 位异常向量、无异常对照、`vaddr` 64 位取自 `fullva` 而非 50 位请求 `vaddr`、`gpaddr` 64 位、`isHyper`、`isForVSnonLeafPTE`、`robIdx` 含 `isFormer`；同拍多 entry 消费按低索引优先只输出一个，未获选信息不得视为已上报；脉冲/保持语义单列 deferred。
- 复位、取消与重用：在途各阶段复位（deferred，复位合同 open）；redirect 各阶段取消/flush 端口（deferred，取消合同与 flush 接口 open）；SID 正常消费后重用（active）与旧 entry 未消费前同号 SID 重叠重用（deferred，上游 `Uncache.scala` 合同缺失）。
- 空闲与观察精度：`io_rob_mmioBusy` 与活动 MMIO 账本一致、精确跳变延迟单列 gap；禁用输入与非匹配 bypass 无副作用；req/resp 无 ready 端口的背压义务、`gpaddr` 位宽/截断冲突、`uncache.req.bits.data` 常量 0 的消费者需求均保留 open/gap。

大空间不要求全笛卡尔积：3 路排列与稀疏掩码可穷举；16 entry × 多属性 × 多响应域采用“年龄/占用边界 + 单维结果域 + 高风险交叉”的定向组合，并说明抽样理由与残余；协议外值与上游整机行为不作为本层正常功能样本。


## 3. 类别 × 结果域矩阵

下表按行为族列出本合同适用的结果域；格内为状态与场景 ID，状态只使用 `planned`（计划，非 PASS）、`gap`（缺独立判据/观察/合同，写明补法）或 `out-of-domain`（由其他层承接）。结构化逐场景记录见第 6 节 YAML 的 `behavior_matrix`，两处保持一致。未执行的计划不得写成 PASS/FAIL。

| 行为族 | 干净完成/正常数据 | 错误/异常响应 | 过滤/容量拒绝 | 取消/复位 | 协议外/未确认边界 |
|---|---|---|---|---|---|
| 排序与过滤 | planned：SORT-LANE-PERM、SORT-SPARSE、FILTER-MIXED-COMPRESS | planned：FILTER-EXCEPTION（异常位过滤，不产生响应）；na：排序/过滤本身不携带响应数据域 | planned：FILTER-EXCEPTION、FILTER-NEEDREP、FILTER-ATTR、FILTER-REDIRECT-NOW、FILTER-MIXED-COMPRESS | gap：FILTER-REDIRECT-WINDOW（前 1/2 拍窗口来源冲突，需确认后补） | gap：FILTER-NC-MMIO-BOTH（同置合法域未确认）；out-of-domain：上游 LDU 编码保证不在本层实现 |
| 分配与容量 | planned：ALLOC-COMPRESS-123、ALLOC-FILL16、CAP-MULTI-ROUND | na：容量账本不定义响应错误域，错误域由响应/异常族覆盖 | planned：CAP-REMAIN-012、CAP-CONCURRENT-FREE、CAP-MULTI-ROUND、RB-OLDEST-IDENTITY | planned：ALLOC-FREE-REUSE（消费/cancel 回收）；gap：ALLOC-FREELIST-LATENCY（内部槽位次序与真实延迟无独立合同）；gap：CAP-REJECT-CYCLE（拒绝周期待确认） | gap：ALLOC-FREELIST-LATENCY（FreeList 预分配前缀不可观察） |
| Rollback 身份与过滤 | planned：RB-OLDEST-IDENTITY、RB-MULTI-REUSE | na：rollback 只输出恢复身份，不携带响应数据/错误 | planned：RB-OLDEST-IDENTITY（部分/全部拒绝）、RB-REDIRECT-COVER（过期反例） | gap：RB-REDIRECT-WINDOW（前两拍窗口）；gap：RB-CHECKPOINT（checkpoint 字段缺失） | gap：RB-REDIRECT-WINDOW；gap：RB-CHECKPOINT（无对应端口） |
| MMIO/NC 仲裁与总线寄存器 | planned：ARB-MMIO-PERMIT、ARB-MMIO-SELECT-BLOCK、ARB-NC-RR、ARB-CAND-WITHDRAW、ARB-REQ-FIELDS、PIPE-HOLD、PIPE-REDIRECT-KEEP、PIPE-MMIO-PRIORITY | na：请求出口仲裁/总线寄存器不携带响应数据/错误域，错误域由路由/异常族覆盖 | planned：ARB-CAND-WITHDRAW（撤回不虚假发出）；na：无容量拒绝语义 | gap：PIPE-PHASE（内部接受/外部握手精确相位）；gap：ARB-MASK-MAP（8/16 位映射）；gap：ARB-MMIO-MULTI（多 MMIO selector） | gap：ARB-MMIO-MULTI（LQU-MMIO-IF-001 合法域）；gap：ARB-MASK-MAP |
| 响应路由与 SID | planned：ID-MID-ROUTE、ID-RESP-MERGE、ID-RESP-OUT-OF-ORDER、REUSE-NORMAL | planned：BYP-ERROR-DOMAIN、ID-RESP-MERGE（error/nderr 数据写回）；planned：ID-RESP-UNMATCHED（无虚假写回） | na：响应路由在请求已发出后发生，不涉及容量拒绝 | gap：ID-RESP-CANCELLED（取消待回包映射依赖 FLUSH 合同）；gap：REUSE-OVERLAP（旧 entry 未消费前同号 SID） | planned：ID-MID-OOR（16..127 受控边界不误路由）；out-of-domain：ID-PROTOCOL-DUP（重复/无对应事务响应由外部代理协议承接） |
| Wakeup 与 bypass | planned：WAKE-MMIO-MULTI、WAKE-NC-MULTI、WAKE-CROSS-TYPE、BYP-MATCH-TYPE、BYP-RESP-FIELDS、BYP-REPEAT-LANE、BYP-NONMATCH-NOSIDE | planned：BYP-ERROR-DOMAIN（clean/nderr/derr/both）；na：wakeup valid-only 不携带数据/错误字段 | planned：BYP-NONMATCH-NOSIDE（不匹配无副作用）；na：无容量拒绝语义 | gap：WAKE-CANCEL-VISIBILITY（取消同拍可见性）；gap：BYP-PHASE（s0→s1→s2 固定拍） | gap：WAKE-CANCEL-VISIBILITY；gap：BYP-PHASE |
| 异常汇聚 | planned：EXC-VECTOR-10BITS（含无异常全零对照）、EXC-META、EXC-MULTI-PRIORITY（低索引优先） | planned：EXC-VECTOR-10BITS、BYP-ERROR-DOMAIN（消费错误并入异常向量）；planned：EXC-META | na：异常汇聚在消费后发生，不涉及容量拒绝 | gap：EXC-TIMING（消费沿后脉冲/保持语义） | gap：OBS-GPADDR（gpaddr 50/64 位冲突）；gap：EXC-MULTI-PRIORITY 未获选信息无后续补报义务确认 |
| 复位/取消/flush | gap：RESET-INFLIGHT（复位合同 open）；gap：FLUSH-STAGES（取消合同 open） | na：复位/取消不定义响应错误数据；错误域由消费/异常族覆盖 | na：本族不涉及容量拒绝 | gap：RESET-INFLIGHT、FLUSH-STAGES、WAKE-CANCEL-VISIBILITY、ID-RESP-CANCELLED、RB-REDIRECT-WINDOW | gap：FLUSH-STAGES（顶层无 flush 输入端口） |
| 空闲与观察精度 | planned：IDLE-MMIO-BUSY、IDLE-NO-SIDE-EFFECT | na：无响应数据域 | planned：IDLE-NO-SIDE-EFFECT（禁用/非匹配无副作用） | gap：RESET-INFLIGHT（复位期间 mmioBusy 终态随复位合同待确认） | gap：OBS-READY（req/resp 无 ready 与背压合同）；gap：OBS-GPADDR；gap：OBS-REQDATA（消费者需求）；gap：IDLE-MMIO-BUSY 精确跳变延迟 |

说明：表中 `na` 仅用于本合同确认该行为族不产生该结果域的端口/语义（例如 wakeup 不携带数据/错误、仲裁只比较请求字段），不代表对应维度已被验证；`gap` 的补法、关闭条件与承接方在第 7 节逐项列出；`out-of-domain` 项写明承接层。任何场景标签或覆盖 bin 命中都不能替代真实比较与完成义务。

## 4. 硬件事务接口与观察相位约定

以下约定用于所有场景的 stimulus/completion 描述，统一以硬件事务语言表述，不使用测试 API 名或把上游整机行为当作本层观察：

- **请求提交（LDU 生产者 → DUT `io_req_0..2`）**：LDU s3 在输入拍以 `io_req_k_valid=1` 并给出 `io_req_k_bits_*` 的全部字段；DUT 无输入 ready，所有上升沿直接采样。有效 lane 与年龄由 `io_req_k_valid` 与 `uop_robIdx_flag/value/isFormer` 表达；过滤属性由 `uop_exceptionVec_*`、`rep_info_need_rep/cause_0`、`nc`、`mmio` 表达。整理文档描述 s1 排序与 s2 入队相位；未获独立确认前只把“同拍输入的有效请求按年龄压缩后进入 entry”作为候选事务关系，不把内部拍数当独立 oracle。
- **redirect（前端生产者 → DUT `io_redirect_*`）**：在输入拍以 `io_redirect_valid=1` 及 `bits_level/robIdx_*` 表达覆盖范围；覆盖关系作用于匹配或有年龄关系的 ROB 身份。当前拍覆盖的过滤作为 active 场景；前 1/2 拍窗口与 entry 阶段取消因来源差异/合同缺失分别保留 gap/deferred。
- **ROB 许可与状态（ROB 生产者/消费者 → `io_rob_*`）**：ROB 持续驱动 `io_rob_pendingPtr_flag/value/isFormer`；许可语义按 ROB 指针年龄比较（候选规则，inferred）。`io_rob_mmioBusy` 为本层输出电平，接收端在上升沿采样其稳定区间；跳变拍相位待确认。
- **uncache 请求出口（DUT → 外部代理 `io_uncache_req_*`）**：为 valid/ready 握手。`io_uncache_req_valid` 与全字段 `bits_robIdx_*/cmd/addr/vaddr/data/mask/id/nc/memBackTypeMM` 在 `io_uncache_req_ready=0` 时逐拍保持，仅在 `valid && ready` 的上升沿完成外部接受；握手后同一请求身份不得重复。内部 entry 接受与外部握手的精确分离周期待确认（gap）。
- **idResp 与 resp（外部代理生产者 → DUT `io_uncache_idResp_*`、`io_uncache_resp_*`）**：`io_uncache_idResp_valid` 与 7 位 `bits_mid`、4 位 `bits_sid` 将 mid 绑定到 sid；`io_uncache_resp_valid`、`bits_data/id/error/nderr` 按 `bits_id` 与已绑定 sid 写回。没有 `io_uncache_resp_ready`，响应输入在上升沿直接采样；精确写回拍延迟待确认（gap）。协议外 mid（16..127）只作受控负向边界；重复/无对应事务响应属外部代理协议域（out-of-domain）。
- **wakeup（DUT → LDU `io_mmioWakeup_*`、`io_ncWakeup_*`）**：valid-only，没有 ready；每类每拍至多一个有效输出，`bits_flag/value` 携带 entry 的 `uop_lqIdx` 身份。LDU 在上升沿观察有效事件；有效持续/脉冲相位待确认。
- **bypass（LDU 生产者/消费者 → DUT `io_bypass_0..2_*`）**：LDU 在上升沿以 `s0Req_valid` 与 `bits_lqIdx_flag/value/isNCReplay/isMMIOReplay` 发起请求；DUT 随后在 `s1Resp_valid` 拍给出 48 位 `bits_paddr`，在 `s2Resp_valid` 拍给出 128 位复制 `bits_data` 与 `nderr/derr`。`s0Req` 命中只消费/释放 entry 一次，但每 lane 各自产生响应；无效 valid 拍不比较 payload；s0→s1→s2 固定拍距待确认（gap）。
- **rollback 与 exceptionInfo（DUT → 前端/异常汇总端）**：`io_rollback_valid` 与 `io_rollback_bits_ftqIdx_flag/value/ftqOffset/isRVC/level/robIdx_flag/value/isFormer` 为输出 valid 事件，接收端在有效上升沿比较恢复身份；checkpoint 字段在当前端口缺失。`io_exceptionInfo_valid` 与 10 位导出异常向量、`robIdx_*`、`vaddr`、`gpaddr`、`isHyper`、`isForVSnonLeafPTE` 在消费后事件中输出，保持/脉冲语义待确认。两者均不得把上游整机后续重放/异常汇聚选择当作本层已验证行为。
- **时钟与复位（`clock`/`reset`）**：所有同步观察在 `clock` 上升沿进行；`reset` 的有效沿、同步/异步属性与在途终态未在提供资料中定义，复位场景保持 deferred。

## 5. 独立 oracle 来源与区分性对照

所有独立预期来自设计合同/整理文档规则或输入身份账本，不读取 DUT 内部状态作为答案，也不照抄 RTL 表达式。当前依据状态全部为 `inferred` 或 `open`；以下 oracle 表用于后续阶段实现 checker/model 时标注来源与适用范围，并且每个规则给出能区分正确算法与代表性错误算法的样本差异。

| 场景族 | 独立 oracle 来源与适用范围 | 代表性错误算法（应被样本区分） | 状态 |
|---|---|---|---|
| 排序（LQU-SORT） | 独立 ROB 槽年龄全序（flag+value 回绕、同 value former 先于 latter、同年龄同序按小 lane）；来源 design spec LQU-SORT / 整理文档 §2 | 忽略 flag 回绕或 former 的普通整数比较；同年龄按大 lane 或不稳定排序 | inferred |
| 过滤（LQU-FILTER） | 独立过滤谓词：10 异常位非零 OR、`need_rep && !cause_0`、非 NC 非 MMIO、redirect 覆盖；来源整理文档 §2/§6 与 design spec | 把 `need_rep=1&cause_0=1`（候选 C_UNCACHE）误过滤；忽略异常位；把被过滤项记成容量 rollback | inferred/open（窗口） |
| 分配与容量（LQU-ALLOC/CAPACITY） | 独立身份账本：每个被接受请求只占一个 entry 且恰有一次生命周期；容量账本按已观察回收更新；来源 design spec LQU-ALLOC/CAPACITY | 允许超额分配/隐藏 entry；把过滤项计入容量拒绝；重复释放同一槽位；忽略回收延迟立即复用 | inferred（内部槽位/精确延迟 gap） |
| Rollback（LQU-ROLLBACK） | 独立排序/拒绝集合预测最老被拒项，字段取自输入请求身份；redirect 覆盖用独立 ROB needFlush 规则；来源 design spec | 选最年轻被拒项；字段错接/使用 agent 默认值；过期 redirect 误抑制 rollback | inferred/open（触发周期/窗口/checkpoint） |
| 仲裁与总线寄存器（LQU-ARB/PIPE） | 独立 MMIO pendingPtr 许可模型、mmioSelect 优先模型、NC 两级轮询模型、弹性寄存器保持/换入换出模型；来源整理文档 §3 与 design spec | 忽略 pendingPtr 直接发 MMIO；活动 mmioSelect 时允许 NC 抢占；固定最低索引贪心；ready=0 时改写/丢失 payload；redirect 删除已捕获请求 | inferred/open（多 MMIO、mask、内部相位） |
| 路由与 SID（LQU-ID/REUSE） | 独立外部代理账本：req.bits_id 即 mid 身份；idResp 绑定 mid→sid，resp 按 slaveId.valid & sid 路由/合并；来源 design spec LQU-ID | 按 resp 到达顺序 FIFO 误配；忽略 slaveId.valid；mid 越界取模误路由；新同号 sid 覆盖未消费旧 entry | inferred/open（延迟、取消回包、重叠重用） |
| wakeup/bypass（LQU-WAKE/BYPASS） | 独立 entry 状态/索引账本：低索引优先、valid-only、按 lqIdx+类型+Out 有效匹配；s2 数据为 64 位响应复制两份；来源 design spec | 高索引在低索引占用时提前唤醒；错类型/无效 Out 仍匹配；重复 lane 消费两次；只比较低 64 位或错误字段恒 0 | inferred/open（相位、取消可见性） |
| 异常（LQU-EXCEPTION） | 独立原始请求元信息账本：10 异常位、fullva→vaddr、gpaddr、isHyper/VSnonLeaf/robIdx；同拍低索引优先；来源 design spec | 用 50 位 vaddr/paddr 代替 fullva；混合多 entry 字段；把未获选高索引异常当作已上报 | inferred/open（脉冲/保持、gpaddr 冲突） |
| 复位/取消/空闲/观察（LQU-RESET/FLUSH/IDLE/OBS） | 复位与 redirect 取消需设计负责人独立合同；mmioBusy 以独立活动 MMIO entry 账本比对稳定区间；端口形状来自顶层清单但需求依据 open | 把复位清空现象直接当正确终态；把端口缺失当无需背压；把常量 data=0 当作有效 store 数据；忽略旧状态残留 | open（复位/取消/flush/ready/gpaddr/data） |

## 6. 场景与结构化行为矩阵

以下 YAML 是后续测试与覆盖实现共同引用的唯一场景清单。`behavior_matrix` 的行只写 `planned`/`gap`/`na`/`out-of-domain`，不填写尚未执行的 pass/fail；`scenarios` 只写 `active`/`deferred`/`out-of-domain`，后两者在 `reason` 中写明缺口、关闭条件与承接方。每条要求至少有一个场景或显式范围处置；`planned` 只是计划，不是已验证结论。场景与要求、检查点的交叉见第 2–5 节正文及设计规格的 `checkpoints`。

```yaml
kind: verification
dut: LoadQueueUncache
behavior_matrix:
- scenario: SORT-LANE-PERM
  outcome: 正常顺序：六种 3 路 lane 排列按真实 ROB 年龄排序
  status: planned
- scenario: SORT-LANE-PERM
  outcome: 响应错误域划分
  status: na
  reason: 排序只决定输入准入顺序，不携带响应数据/错误；错误域由 LQU-BYPASS/LQU-EXCEPTION 场景覆盖。
- scenario: SORT-SPARSE
  outcome: 正常顺序：稀疏有效掩码下的压缩顺序与无效 lane 零副作用
  status: planned
- scenario: SORT-FORMER-WRAP
  outcome: 年龄边界：同 value former/latter、同年龄 lane tie-break 与 ROB 回绕
  status: planned
- scenario: FILTER-EXCEPTION
  outcome: 过滤：10 个导出异常位单热/组合被过滤且无副作用
  status: planned
- scenario: FILTER-NEEDREP
  outcome: 过滤：need_rep/cause_0 四组合的过滤与准入
  status: planned
- scenario: FILTER-ATTR
  outcome: 过滤：非 NC 非 MMIO 过滤与 NC/MMIO 属性保持
  status: planned
- scenario: FILTER-ATTR
  outcome: 响应错误域划分
  status: na
  reason: 属性过滤发生在请求准入前，不产生响应事务；错误响应域不适用于该场景。
- scenario: FILTER-REDIRECT-NOW
  outcome: 过滤：当前拍 redirect 覆盖过滤与不覆盖对照
  status: planned
- scenario: FILTER-REDIRECT-WINDOW
  outcome: 过滤：前 1/2 拍 redirect 过滤窗口
  status: gap
  reason: 整理文档 §2 当前/上一拍与 §6 当前/前两拍冲突；缺独立窗口合同，需设计负责人确认后补前 1/2 拍对照。
- scenario: FILTER-MIXED-COMPRESS
  outcome: 过滤/压缩：混合过滤与压缩分配且过滤不产生容量 rollback
  status: planned
- scenario: FILTER-NC-MMIO-BOTH
  outcome: 过滤：nc 与 mmio 同置边界的合法域与预期
  status: gap
  reason: 整理文档将同置列为边界且正常择一，上游 LDU 编码/互斥合同缺失；确认前不作为正常功能反例。
- scenario: ALLOC-COMPRESS-123
  outcome: 分配：1/2/3 路压缩分配唯一 entry 生命周期
  status: planned
- scenario: ALLOC-COMPRESS-123
  outcome: 响应错误域划分
  status: na
  reason: 分配身份唯一性不定义响应错误内容；错误域由响应/异常场景覆盖。
- scenario: ALLOC-FILL16
  outcome: 容量边界：16 槽满池唯一分配与第 17 项拒绝
  status: planned
- scenario: ALLOC-FREE-REUSE
  outcome: 回收/重用：消费/取消回收后端到端身份重用不覆盖
  status: planned
- scenario: ALLOC-FREELIST-LATENCY
  outcome: 内部槽位次序、预分配前缀与回收精确延迟
  status: gap
  reason: 顶层无 spare/validCount/slot 编号端口，真实 BitMapFreeList_3 预分配与延迟缺独立合同；需独立合同或导出观察点后补逐拍比较。
- scenario: CAP-REMAIN-012
  outcome: 容量拒绝：余 0/1/2 与 1/2/3 路拒绝集合及最老被拒项
  status: planned
- scenario: CAP-CONCURRENT-FREE
  outcome: 容量边界：同拍 allocate/free 无超额/双重释放
  status: planned
- scenario: CAP-MULTI-ROUND
  outcome: 容量边界：多轮满池—拒绝—回收—重用身份对账
  status: planned
- scenario: CAP-REJECT-CYCLE
  outcome: 容量拒绝与 rollback 产生的精确周期
  status: gap
  reason: 整理文档未定义拒绝触发/回退的精确周期关系；需设计负责人确认后按拒绝事件逐拍比较。
- scenario: RB-OLDEST-IDENTITY
  outcome: Rollback：最老被拒项恢复身份字段与只输出一个
  status: planned
- scenario: RB-OLDEST-IDENTITY
  outcome: 响应错误数据域
  status: na
  reason: rollback 只输出恢复身份，不携带响应 data/error；错误响应域由 LQU-BYPASS/LQU-EXCEPTION 覆盖。
- scenario: RB-REDIRECT-COVER
  outcome: Rollback：当前拍 redirect 覆盖过滤与过期反例
  status: planned
- scenario: RB-REDIRECT-WINDOW
  outcome: Rollback：前 1/2 拍 redirect 过滤窗口
  status: gap
  reason: 整理文档窗口来源冲突且与 LQU-FLUSH open 关联；需设计负责人确认窗口并补成对比较。
- scenario: RB-MULTI-REUSE
  outcome: Rollback：连续拒绝复用无残留与重新提交/再次拒绝
  status: planned
- scenario: RB-CHECKPOINT
  outcome: Rollback：checkpoint 字段缺失与恢复完整性
  status: gap
  reason: 文档称保留 checkpoint 但顶层 io_rollback_bits_* 无对应端口；需设计负责人确认归属并补导出后比较。
- scenario: ARB-MMIO-PERMIT
  outcome: 仲裁：MMIO pendingPtr 许可/不许可对照
  status: planned
- scenario: ARB-MMIO-SELECT-BLOCK
  outcome: 仲裁：活动 mmioSelect 阻止 NC 与完成后放行
  status: planned
- scenario: ARB-NC-RR
  outcome: 仲裁：NC 两级轮询顺序与组间切换
  status: planned
- scenario: ARB-CAND-WITHDRAW
  outcome: 仲裁：候选撤回回退当前最低有效索引
  status: planned
- scenario: ARB-REQ-FIELDS
  outcome: 仲裁：请求身份与字段映射（除 mask/data）
  status: planned
- scenario: ARB-REQ-FIELDS
  outcome: 响应错误域划分
  status: na
  reason: 请求出口仲裁只比较请求字段与身份，不携带响应 data/error；错误域由 LQU-ID/LQU-BYPASS 覆盖。
- scenario: ARB-MASK-MAP
  outcome: 仲裁：8 位导出 mask 与 16 位输入 mask 映射
  status: gap
  reason: 独立来源未定义 16→8 位映射，不能以 RTL 选择表达式作 oracle；需设计负责人确认映射后逐位比较。
- scenario: ARB-MMIO-MULTI
  outcome: 仲裁：多 MMIO selector 合法可达性与优先级
  status: gap
  reason: 历史 LQU-MMIO-IF-001 为接口边界，合法 ROB 流量可达性与多 MMIO 优先级未确认；需设计负责人确认后补独立比较。
- scenario: PIPE-HOLD
  outcome: 总线寄存器：未握手 payload 逐拍保持与握手释放
  status: planned
- scenario: PIPE-REDIRECT-KEEP
  outcome: 总线寄存器：redirect 不删除已捕获请求
  status: planned
- scenario: PIPE-MMIO-PRIORITY
  outcome: 总线寄存器：mmioSelect 变化不改写已缓冲 NC 与同拍换入换出
  status: planned
- scenario: PIPE-PHASE
  outcome: 总线寄存器：内部接受与外部握手精确相位分离
  status: gap
  reason: 整理文档未确认 entry 侧内部接受与外部 ready 握手的精确拍分离；需设计负责人确认时序合同后比较。
- scenario: ID-MID-ROUTE
  outcome: 路由：16 个合法 mid 绑定与按 sid 写回、共享 sid 合并
  status: planned
- scenario: ID-MID-ROUTE
  outcome: 路由时序：idResp/resp 写回精确拍延迟
  status: gap
  reason: 整理文档未确认同拍或下一拍写回的独立时序合同；需设计负责人确认后按拍比较，当前仅核对路由结果。
- scenario: ID-MID-OOR
  outcome: 协议外边界：mid 16..127 不取模误路由到合法 entry
  status: planned
- scenario: ID-RESP-MERGE
  outcome: 路由：多 mid 共用同 sid 合并写回与不同 sid 隔离
  status: planned
- scenario: ID-RESP-UNMATCHED
  outcome: 路由：未匹配/未绑定 sid 响应忽略无虚假写回
  status: planned
- scenario: ID-RESP-OUT-OF-ORDER
  outcome: 路由：乱序返回按 mid/sid 身份匹配不按 FIFO 误配
  status: planned
- scenario: ID-RESP-CANCELLED
  outcome: 路由：已取消待回包映射与释放终态
  status: gap
  reason: 依赖 LQU-FLUSH redirect 取消/延迟释放合同（open）；需设计负责人确认取消回包处理与槽位回收后再比较。
- scenario: ID-PROTOCOL-DUP
  outcome: 协议外域：重复/无对应事务响应
  status: out-of-domain
  reason: 外部 uncache 代理按协议对每个已发请求只返回一次 idResp/resp；协议违规由外部代理协议层承接，不属本层合法输入域。
- scenario: WAKE-MMIO-MULTI
  outcome: wakeup：MMIO 同类低索引优先且每拍至多一个
  status: planned
- scenario: WAKE-NC-MULTI
  outcome: wakeup：NC 同类低索引优先且每拍至多一个
  status: planned
- scenario: WAKE-CROSS-TYPE
  outcome: wakeup：MMIO/NC 跨类型同拍各自独立输出
  status: planned
- scenario: WAKE-CROSS-TYPE
  outcome: 响应错误域划分
  status: na
  reason: wakeup 是 valid-only 的 LQ 指针身份输出，不携带响应 data/error 字段；错误域不适用于该输出。
- scenario: WAKE-CANCEL-VISIBILITY
  outcome: wakeup：取消同拍/相邻拍 entry 的可见性
  status: gap
  reason: 依赖 LQU-FLUSH redirect 取消合同（open）；需设计负责人确认取消可见性/抑制规则后补同拍与相邻拍对照。
- scenario: BYP-MATCH-TYPE
  outcome: bypass：NC/MMIO 类型与 lqIdx/Out 有效匹配及三类反例
  status: planned
- scenario: BYP-RESP-FIELDS
  outcome: bypass：s1 48 位 paddr、s2 128 位复制 data 与 error/nderr
  status: planned
- scenario: BYP-PHASE
  outcome: bypass：s0 命中到 s1/s2 的固定拍距与有效宽度
  status: gap
  reason: 整理文档的 s0→s1→s2 固定拍数待独立确认，不能用 RTL 相位作 oracle；需设计负责人确认后逐拍比较。
- scenario: BYP-REPEAT-LANE
  outcome: bypass：重复 lane 命中同一 entry 每 lane 响应但消费一次
  status: planned
- scenario: BYP-NONMATCH-NOSIDE
  outcome: bypass：无效/非匹配不产生响应、不消费、不比较无效 payload
  status: planned
- scenario: BYP-ERROR-DOMAIN
  outcome: 错误结果域：clean / nderr / derr / both 四种响应组合
  status: planned
- scenario: EXC-VECTOR-10BITS
  outcome: 异常：10 位导出异常向量单热/组合与无异常全零对照
  status: planned
- scenario: EXC-META
  outcome: 异常：vaddr=fullva、gpaddr 64 位端口、isHyper、VSnonLeaf、robIdx
  status: planned
- scenario: EXC-MULTI-PRIORITY
  outcome: 异常：同拍多 entry 低索引优先只输出一个且不混合字段
  status: planned
- scenario: EXC-MULTI-PRIORITY
  outcome: 异常：未获选高索引信息的后续补报义务
  status: gap
  reason: 同拍未获选高索引异常是否应后续补报未定义；当前只确认其未在本拍上报，需设计负责人确认义务边界。
- scenario: EXC-TIMING
  outcome: 异常：消费沿后输出脉冲/保持与精确相位
  status: gap
  reason: 保持/脉冲语义与精确产生沿未独立确认；需设计负责人确认后按拍数/宽度比较。
- scenario: RESET-INFLIGHT
  outcome: 复位：在途各状态清空、有效输出终态与释放沿
  status: gap
  reason: 提供资料未定义复位有效沿、同步/异步属性及各在途状态终态（LQU-RESET open）；需设计负责人确认后逐状态补比较。
- scenario: RESET-INFLIGHT
  outcome: 复位：释放后新身份事务不继承旧状态
  status: gap
  reason: 复位后新事务恢复与旧身份残留判据依赖未确认复位合同；确认前只记录现象，不判 PASS/FAIL。
- scenario: FLUSH-STAGES
  outcome: 取消：各 entry 阶段 redirect 取消/延迟释放与回包处理
  status: gap
  reason: redirect 生效沿与阶段释放延迟未定义（LQU-FLUSH open）；需设计负责人确认取消边界后逐阶段比较。
- scenario: FLUSH-STAGES
  outcome: 取消：顶层 flush 输入端口驱动
  status: gap
  reason: 当前顶层不存在 flush 输入端口，设计文档所述 flush 行为不可由端口驱动；需设计负责人确认 flush 是否为本层接口。
- scenario: REUSE-NORMAL
  outcome: SID 重用：旧 entry 消费后正常同号 sid 重用
  status: planned
- scenario: REUSE-OVERLAP
  outcome: SID 重用：旧 entry 未消费前同号新响应不覆盖
  status: gap
  reason: 上游 Uncache.scala SID 分配/回包合同缺失（LQU-REUSE open），合法重叠重用窗口未确认；需用户提供上游合同后建账本比较。
- scenario: IDLE-MMIO-BUSY
  outcome: idle：mmioBusy 随活动 MMIO entry 稳定区间电平
  status: planned
- scenario: IDLE-MMIO-BUSY
  outcome: idle：mmioBusy 精确跳变延迟与阶段归属
  status: gap
  reason: 整理文档未确认 mmioBusy 跳变的精确延迟与事务阶段归属；需设计负责人确认后按拍比较，当前核对稳定区间。
- scenario: IDLE-NO-SIDE-EFFECT
  outcome: idle：禁用输入与非匹配 bypass 不制造事务/无副作用
  status: planned
- scenario: OBS-READY
  outcome: 观察精度：req/resp 无 ready 端口与输入背压合同
  status: gap
  reason: 顶层无 io_req_*_ready 与 io_uncache_resp_ready，上游是否要求背压缺独立接口合同（LQU-OBS-READY open）；需用户提供合同并确认导出点。
- scenario: OBS-GPADDR
  outcome: 观察精度：gpaddr 文档 50 位截断 vs 端口 64 位冲突
  status: gap
  reason: 设计整理文档与顶层实际端口位宽冲突（LQU-OBS-GPADDR open）；需设计负责人确认语义位宽/截断合同，当前不按 RTL 改小要求。
- scenario: OBS-REQDATA
  outcome: 观察精度：uncache.req.data 常量 0 与下游消费者需求
  status: gap
  reason: Chisel 侧 DontCare、生成件常量 0，消费者是否依赖该字段未确认（LQU-OBS-REQDATA open）；需确认下游合同后定义预期。
scenarios:
- id: SORT-LANE-PERM
  requirement: LQU-SORT
  stimulus: LDU s3 在连续上升沿以 io_req_0..2_valid 配置 3 路全有效，并用 io_req_k_bits_uop_robIdx_flag/value/isFormer 给出互不相同的真实 ROB 槽年龄；枚举六种
    lane→年龄排列，其余字段合法且 nc|mmio=1、无异常/need_rep/redirect。
  expected: 排序后由老到新依次建立 entry 并参与出口：经 io_uncache_req_valid&&io_uncache_req_ready 上升沿的 bits_robIdx_flag/value/isFormer 握手顺序（或容量拒绝时
    io_rollback_valid 有效沿的 bits_robIdx_*）观察到与独立年龄序一致的顺序；每身份恰一次、不出现乱序或重复。
  oracle: 独立 ROB 槽年龄全序模型（flag+value 回绕、同 value 时 isFormer 先于 latter、同年龄同序按较小 lane；来源 design spec LQU-SORT 与整理文档 §2，inferred）。
  completion: 六种排列分别施加并在有限窗口内结清 3 个已接受身份（每个恰一次 uncache.req 或拒绝 rollback），逐身份比较顺序、无遗漏/重复，并核对 entry 最终释放。
  status: active
- id: SORT-SPARSE
  requirement: LQU-SORT
  stimulus: LDU 逐拍以 io_req_0..2_valid 施加 1/2/3 路稀疏掩码（仅 lane0、lane1、lane2、0+1、1+2、0+2），有效 lane 的 robIdx 年龄互异，其余字段合法可入队；无 redirect/过滤。
  expected: 仅有效 lane 建立 entry，压缩后的请求顺序按真实年龄而非 lane 编号；无效 lane 的 bits 不被采样，不出现在任何有效输出身份中。
  oracle: 独立有效 lane 筛选+年龄排序账本（inferred）。
  completion: 全部稀疏掩码覆盖，逐身份核对输出顺序与数量；确认无效 lane payload 无副作用、全部接受身份被结清。
  status: active
- id: SORT-FORMER-WRAP
  requirement: LQU-SORT
  stimulus: LDU 在 3 路提交 ROB 年龄边界：同 value 的 isFormer=1/0 成对、同 value 同 isFormer 的不同 lane、flag/value 回绕边界（value 255/0 且 flag
    翻转）；合法属性可入队，无过滤。
  expected: 同 value 时 isFormer=1 排在 isFormer=0 前，同年龄同序按较小 lane 稳定；跨 flag/value 回绕按 ROB 槽全序而非 8 位普通整数；顺序由 uncache.req 握手 robIdx
    身份及 rollback 身份间接观察，且忽略 former/flag 的错误算法应给出不同序列。
  oracle: 独立回绕 ROB 指针年龄比较器（flag/value/isFormer 规则，inferred）。
  completion: 上述年龄边界、同年龄 tie-break 与回绕组合逐项观察并结清身份；保留能区分错误比较的样本结果。
  status: active
- id: FILTER-EXCEPTION
  requirement: LQU-FILTER
  stimulus: LDU 在 io_req_k_valid=1 时分别置 io_req_k_bits_uop_exceptionVec_3/4/5/6/7/13/15/19/21/23 单一位及多位组合，配合 nc|mmio=1、need_rep=0、合法
    robIdx；同拍无 redirect、容量充足。
  expected: 含任一导出异常位非零的请求不建立 entry：有限窗口内无该身份的 io_uncache_req_valid、io_mmioWakeup_valid、io_ncWakeup_valid、io_bypass_k_s1Resp/s2Resp_valid、io_rollback_valid
    与 io_exceptionInfo_valid；不占用槽位，随后 16 个合法请求仍能全部进入；不被记为容量拒绝。
  oracle: 独立过滤谓词（10 个导出异常位 OR 非零即过滤，inferred from design spec LQU-FILTER/C-FILTER）。
  completion: 10 个单一位、至少两两与全集组合、无异常对照均覆盖；逐身份确认无任何有效输出副作用且不产生 rollback；与容量场景区分。
  status: active
- id: FILTER-NEEDREP
  requirement: LQU-FILTER
  stimulus: LDU 分别提交 need_rep/cause_0 四组合：1/0、1/1、0/0、0/1；均配 nc=1 或 mmio=1、无异常、无 redirect、容量充足。
  expected: 候选规则：need_rep=1 且 cause_0=0 被过滤（无 entry 与任何输出副作用）；need_rep=0 或 need_rep=1&cause_0=1 允许入队并完成 uncache 事务；cause_0
    与 C_UNCACHE 的独立编码对应仍标 inferred。
  oracle: 独立谓词 need_rep && !cause_0（inferred；cause 编码映射待独立确认）。
  completion: 四组合均施加并区分入队/无副作用；结清被接受项；编码合同到位后更新映射并复验。
  status: active
- id: FILTER-ATTR
  requirement: LQU-FILTER
  stimulus: LDU 逐拍提交属性组合 nc=0&mmio=0、nc=1&mmio=0、nc=0&mmio=1（无异常、need_rep=0、无 redirect、容量充足）；nc=1&mmio=1 由 FILTER-NC-MMIO-BOTH
    单列。
  expected: nc=0&mmio=0 被过滤，不建立 entry 且不产生 rollback/请求/唤醒/bypass/异常副作用；nc=1 或 mmio=1 各自建立对应类型 entry，并在后续 io_uncache_req_bits_nc
    与 bits_memBackTypeMM 上保持属性。
  oracle: 独立属性准入规则 (mmio|nc)（inferred from design spec LQU-FILTER）。
  completion: 三类组合覆盖，确认非 NC 非 MMIO 不占容量/不回滚；两类合法请求分别完成并逐字段核对属性。
  status: active
- id: FILTER-REDIRECT-NOW
  requirement: LQU-FILTER
  stimulus: LDU 提交合法可入队请求，在同一输入拍施加 io_redirect_valid=1 且 io_redirect_bits_level/robIdx_* 覆盖该请求的 ROB 身份；并设对照：同拍 redirect 只覆盖另一更老/不相关身份而不覆盖该请求。
  expected: 被当前拍 redirect 覆盖的请求被过滤（不建立 entry，有限窗口内无其请求/唤醒/bypass/异常/rollback 输出）；仅覆盖不相关身份的 redirect 不抑制该请求，其后正常完成；被过滤项不产生容量
    rollback。
  oracle: 独立 ROB needFlush 覆盖规则 + 两份整理文档均认可的当前拍 redirect 过滤（inferred；前 1/2 拍窗口另列）。
  completion: 覆盖与不覆盖对照均执行；逐身份确认被过滤项无副作用、未覆盖项完整结清；与容量 nack 区分。
  status: active
- id: FILTER-REDIRECT-WINDOW
  requirement: LQU-FILTER
  stimulus: LDU 在拍 N 提交合法请求，分别在 N-1 拍和 N-2 拍施加覆盖其 robIdx 的 io_redirect_valid，并在 N 拍撤回 redirect；扫描该请求是否入队及后续输出。
  expected: 前 1/2 拍 redirect 窗口长度与过滤关系待设计负责人确认；当前两份整理文档冲突（§2 当前/上一拍 vs §6 当前/前两拍），确认前不定义 PASS/FAIL 预期，只记录现象。
  oracle: 待确认 redirect 窗口合同（open，两份整理文档冲突）。
  completion: 取得确认窗口后按确认值逐窗口比较覆盖请求是否过滤并与当前拍边界一致；未确认前保持 gap。
  status: deferred
  reason: 设计整理文档 §2 与 §6 对 redirect 过滤窗口来源冲突；独立窗口合同缺失。关闭条件：设计负责人确认窗口并由本层验证环境补前 1/2 拍对照；承接方：设计负责人。
- id: FILTER-MIXED-COMPRESS
  requirement: LQU-FILTER
  stimulus: 同拍 3 路混合：lane0 被异常过滤、lane1 合法入队、lane2 被 need_rep/cause_0 或属性过滤；另一拍 3 路均合法但 redirect 只覆盖中间年龄项；容量充足。
  expected: 通过项按相对年龄压缩建立 entry 并保持身份；被过滤项不产生任何有效输出、不占槽位，即使最老也不输出 io_rollback_valid（与容量拒绝区分）；通过项完成 uncache 事务并被消费一次。
  oracle: 独立逐 lane 过滤+压缩排序账本（inferred）。
  completion: 混合拍全部结清：通过项逐身份观察输出与消费，过滤项逐身份确认无输出；随后补满 16 项验证过滤项未占槽位。
  status: active
- id: FILTER-NC-MMIO-BOTH
  requirement: LQU-FILTER
  stimulus: LDU 在其余合法字段下施加 nc=1 且 mmio=1 的 io_req_k；无 redirect/异常/容量压力。
  expected: 同置时准入与属性优先级（nc 或 mmio 哪个生效、是否应被上游禁止）待上游编码合同确认；确认前只记录现象，不构造为正常功能反例。
  oracle: 上游 LDU 编码/互斥合同（缺失，open）。
  completion: 取得 LDU 编码/互斥合同后定义合法或排除范围并补对照；未确认前保持 gap。
  status: deferred
  reason: 整理文档将 nc 与 mmio 同置列为边界且正常事务择一；合法域与预期未由独立上游编码合同确认。关闭条件：取得 LDU 编码合同；承接方：上游 LDU/设计负责人。
- id: ALLOC-COMPRESS-123
  requirement: LQU-ALLOC
  stimulus: LDU 逐拍提交 1/2/3 路通过过滤的合法请求（3 路覆盖不同 lane 位置与年龄排列），容量充足；外部代理令 io_uncache_req_ready=1 完成握手并返回 idResp/resp，LDU 以 bypass
    消费以结清。
  expected: 每个被接受请求恰分配一个唯一 entry：每个身份恰出现一次请求/唤醒/bypass/异常路径，无重复身份或静默丢失；同拍压缩顺序与排序场景一致；顶层无直接槽位编号端口，以端到端身份唯一性约束。
  oracle: 独立事务身份账本（每被接受身份对应唯一 entry 生命周期，inferred from design spec LQU-ALLOC）。
  completion: 1/2/3 lane 与稀疏请求均施加并结清全部身份；核对每身份 live→consumed 一次、无重复/丢失。
  status: active
- id: ALLOC-FILL16
  requirement: LQU-ALLOC
  stimulus: LDU 连续多拍提交互异身份的合法请求直至累计 16 项全部进入（1/2/3 lane 分批），期间不返回响应且不消费/取消；随后再提交第 17 个合法请求。
  expected: 前 16 个请求全部被接受且无重复槽位：16 个身份均能发出对应 io_uncache_req 并最终被消费一次；第 17 项触发容量拒绝/rollback 且不建立隐藏 entry。
  oracle: 独立 16 槽容量账本与身份唯一性（inferred）。
  completion: 16 个不同请求身份都可观察到且可完成；确认无超卖或隐藏 entry；第 17 项转容量场景核对。
  status: active
- id: ALLOC-FREE-REUSE
  requirement: LQU-ALLOC
  stimulus: 先填充若干 entry（含接近满池），外部代理回 idResp/resp 后由 LDU 通过 io_bypass_k_s0Req 消费旧 entry 使其释放；再在同拍或相邻拍提交新合法请求；并覆盖 entry.flush/redirect
    释放与同拍多原因合并一次回收。
  expected: 释放只在对应 entry 被消费或取消后发生且只回收一次；经真实 FreeList 延迟/预分配等待后新请求才可重用槽位；新身份不覆盖未释放旧 entry 的输出，旧身份不产生第二组响应；同拍 allocate/free
    不重复分配。
  oracle: 独立槽位占用账本（按已观察释放与接受事件更新；inferred，真实 FreeList 延迟待确认）。
  completion: 覆盖消费与取消两种回收、同拍 allocate/free 及多轮重用；逐身份确认旧项不复活、新项恰一次、无重复分配；内部延迟差异记录 gap。
  status: active
- id: ALLOC-FREELIST-LATENCY
  requirement: LQU-ALLOC
  stimulus: 构造同拍 allocate/free、回收后立即新分配与多轮池边界，同时外部代理可控延迟回包以推迟消费；观察申请/释放后果。
  expected: 真实 BitMapFreeList_3 预分配前缀、槽位次序与回收可重用精确时刻待独立合同确认；当前只记录端到端后果，不定义精确槽位期望。
  oracle: 真实 FreeList 独立合同（缺失，open；仅 RTL 观察不可作为 oracle）。
  completion: 取得独立合同或导出槽位观察点后补齐逐拍槽位/延迟比较；当前保留 gap。
  status: deferred
  reason: 顶层无 spare/validCount/slot 编号端口，真实 FreeList 预分配与回收延迟缺独立合同与直接观察。关闭条件：提供独立 FreeList 合同或导出观察点；承接方：设计负责人/本层验证环境。
- id: CAP-REMAIN-012
  requirement: LQU-CAPACITY
  stimulus: 先占用 entry 使可用槽位分别为 2/1/0，再同拍用 io_req_k 提交 1/2/3 个通过过滤且年龄可区分的合法请求；不施加其他过滤原因，外部代理保持响应未回。
  expected: 可用数足够时按年龄依次接受；不足时接受集合为按年龄最老的可用数量项，被拒集合为其余项；从被拒集合选最老项产生 io_rollback_valid 及恢复身份；被拒项有限窗口内无 uncache.req/wakeup/bypass/exceptionInfo
    输出；非过滤原因者不得被误记为容量 nack。
  oracle: 独立容量账本（可用=16-活跃数，按已观察释放更新）+ 独立排序/过滤账本（inferred）。
  completion: 余 0/1/2 与 1/2/3 lane 组合覆盖；rollback 身份与预测最老被拒项逐字段比对；逐身份确认接受项恰一次、被拒项无隐藏 entry、回收等待期不误接受。
  status: active
- id: CAP-CONCURRENT-FREE
  requirement: LQU-CAPACITY
  stimulus: 池接近满（余 0/1）时同拍输入新合法请求，同时由 LDU 通过 io_bypass_k_s0Req 消费旧 entry 触发释放，或同拍 io_redirect 取消旧 entry；覆盖余量与释放/分配同拍竞争，并按需令外部
    io_uncache_req_ready 反压。
  expected: 只有真实 FreeList 当拍可见的槽位可用于新分配；旧 entry 释放不得被重复计为两个槽位，新请求不得因乐观预测免费槽位超额入队；未分配项遵循容量拒绝产生 rollback；已分配请求与消费输出不丢失。
  oracle: 独立逐拍容量账本（按已观察释放与公开时序规则更新；inferred，精确 FreeList 延迟 gap）。
  completion: 同拍 allocate/free 各余量组合均覆盖并逐身份结清；核对无超额分配、无双重释放、无隐藏 entry；精确延迟差异记为 gap。
  status: active
- id: CAP-MULTI-ROUND
  requirement: LQU-CAPACITY
  stimulus: 连续多轮（≥3）填满 16 项→部分拒绝 rollback→消费释放→重新填满，混合 1/2/3 lane 请求与不同释放节奏及连续 rollback；不施加复位。
  expected: 每轮容量判断基于该轮真实活跃账本，不残留上一轮占用；每轮被拒项产生独立 rollback 且身份属于该轮最老被拒项；跨轮重用槽位不混淆身份；累计输出与输入身份对账无遗漏/重复。
  oracle: 跨轮独立身份与容量账本（inferred）。
  completion: 完成 ≥3 轮满池—拒绝—回收—重用并结清全部身份；核对每轮 rollback 与输出无残留，结束时无未偿还项。
  status: active
- id: CAP-REJECT-CYCLE
  requirement: LQU-CAPACITY
  stimulus: 构造余 0/1/2 的拒绝事件，扫描从输入拍起每个上升沿，记录 io_rollback_valid 首次有效拍及相对输入/响应/消费的相位。
  expected: 容量拒绝与 rollback 产生的精确周期关系待设计负责人确认；确认前只记录相位，不把某固定拍数当独立预期，不判 PASS/FAIL。
  oracle: 待确认 rollback 时序合同（open）。
  completion: 取得确认合同后按精确周期比较每个拒绝事件与有效沿；未确认前保留 gap。
  status: deferred
  reason: 整理文档未定义容量拒绝与 rollback 产生的精确周期关系。关闭条件：设计负责人确认拒绝/回退周期；承接方：设计负责人。
- id: RB-OLDEST-IDENTITY
  requirement: LQU-ROLLBACK
  stimulus: 构造容量不足 1/2/3 路同时拒绝，使被拒集合含多个不同年龄/FTQ/RVC/level/ROB 身份；被拒项未被当前 redirect 过滤；输入 uop_ftqPtr_flag/value、ftqOffset、isRVC、robIdx_flag/value/isFormer
    取可区分值。
  expected: io_rollback_valid 有效拍输出 bits_ftqIdx_flag/value、ftqOffset、isRVC、robIdx_flag/value/isFormer 与预测最老被拒项逐字段一致（level
    候选为 flush 级别编码待确认）；被拒项不建立 entry 且无后续输出；多个被拒项只输出最老一个。
  oracle: 独立输入身份+排序账本与被拒集合选择规则（design spec LQU-ROLLBACK/C-ROLLBACK，inferred/open；level 编码与触发拍待确认）。
  completion: 部分/全部拒绝均覆盖并逐字段比对身份；确认只输出一个最老项、无隐藏 entry；触发周期与 level 编码记入 gap。
  status: active
- id: RB-REDIRECT-COVER
  requirement: LQU-ROLLBACK
  stimulus: 在容量拒绝的最老被拒项上分别施加：当前拍 io_redirect_valid=1 且 bits_robIdx_* 覆盖该被拒项的 redirect；以及当前拍 redirect 只覆盖更老/不相关 ROB 身份的过期反例。
  expected: 覆盖最老被拒项的当前拍 redirect 使该 rollback 被过滤（无对应有效 io_rollback_valid 身份）；仅覆盖不相关身份的 redirect 不抑制 rollback，仍输出原被拒项身份；以 io_rollback_valid/bits
    上升沿观察。
  oracle: 独立 ROB needFlush 覆盖规则 + 当前拍 redirect 过滤（inferred；前两拍窗口待确认）。
  completion: 覆盖与过期反例成对执行并核对抑制/有效；确认抑制不误伤其他仍有效拒绝项；更早拍窗口交 RB-REDIRECT-WINDOW。
  status: active
- id: RB-REDIRECT-WINDOW
  requirement: LQU-ROLLBACK
  stimulus: 在拒绝拍及此前 1 拍/2 拍分别施加覆盖最老被拒项的 io_redirect_valid，并设不覆盖对照；扫描 io_rollback_valid。
  expected: 哪些历史拍 redirect 应抑制 rollback 待设计负责人确认（§2 当前/上一拍 vs §6 两拍）；确认前只记录现象，不判 PASS/FAIL。
  oracle: 待确认 redirect 窗口合同（open，整理文档冲突）。
  completion: 取得确认窗口后逐一成对比较被抑制与未被抑制情形；未确认前保留 gap。
  status: deferred
  reason: rollback 前两拍 redirect 过滤窗口来源冲突且与 LQU-FLUSH open 关联。关闭条件：设计负责人确认窗口与覆盖语义；承接方：设计负责人。
- id: RB-MULTI-REUSE
  requirement: LQU-ROLLBACK
  stimulus: 连续多拍构造容量拒绝事件（含上一拒绝身份尚未处理完时的新拒绝），并让被拒请求后续重新由 LDU 提交以接受或再次拒绝；每项身份不同。
  expected: rollback 输出可被多个独立拒绝事件复用：每事件恰一次对应最老被拒项身份，不残留上一事件 bits；重新提交的同一身份若再次被拒按新事件重新输出；条件允许时新身份进入 entry 恰一次。
  oracle: 独立拒绝事件序列与身份账本（inferred；触发周期 gap）。
  completion: ≥3 次连续拒绝与重新提交/再次拒绝均覆盖，逐事件核对有效拍身份且无残留/重复；结束无未偿还拒绝项。
  status: active
- id: RB-CHECKPOINT
  requirement: LQU-ROLLBACK
  stimulus: 在容量拒绝中携带非零/可区分 checkpoint 元信息（整理文档所述字段），观察 io_rollback_bits_* 全部实际端口与后续恢复。
  expected: checkpoint 是否应在本层出现、字段名/位宽/取值待设计负责人确认；当前不按现有端口缩小要求，也不虚构观察。
  oracle: 设计整理文档声称 vs 顶层实际端口（冲突 open）。
  completion: 设计负责人确认归属并补导出/独立依据后增加字段比较；当前保持 gap，未证明恢复完整性。
  status: deferred
  reason: 文档称 rollback 保留 checkpoint 字段，但顶层 io_rollback_bits_* 无对应端口，无观察点。关闭条件：设计负责人确认是否本层保留字段并补导出；承接方：设计负责人/用户。
- id: ARB-MMIO-PERMIT
  requirement: LQU-ARB
  stimulus: 令一个 MMIO entry 进入等待发请求状态；ROB 先驱动 io_rob_pendingPtr_flag/value/isFormer 覆盖该请求（许可），再改为不覆盖（不许可）；外部 io_uncache_req_ready
    先 0 后 1 控制握手。
  expected: MMIO 仅在 ROB pendingPtr 许可范围内参与发请求：不许可时 io_uncache_req_valid 不出现该 MMIO 身份；许可时出现并在 valid&&ready 上升沿握手，bits_robIdx_*、bits_addr(=输入
    paddr)、bits_vaddr、bits_cmd=M_XRD=0、bits_nc=0 等与独立预期一致；握手后进入等待响应且不重复发送同身份。
  oracle: 独立 MMIO 许可比较模型（ROB 指针年龄与 pendingPtr 比较规则，inferred）与输入字段映射。
  completion: 许可/不许可对照、ready 反压与握手均覆盖；逐字段比对请求负载；确认不许可期无该身份请求、握手后无重复。
  status: active
- id: ARB-MMIO-SELECT-BLOCK
  requirement: LQU-ARB
  stimulus: 同时存在活动 MMIO entry（已离开 idle 持有 mmio 事务，即使其请求因未许可或 ready=0 而为 valid=0）与等待发送的 NC entry；再让 MMIO 事务完成回到 idle 后保持 NC
    等待者；外部 ready=1。
  expected: 任一活动 mmioSelect（MMIO entry 非 idle）期间内部路径优先 MMIO，NC 不得占用出口：io_uncache_req_valid 有效时对应 MMIO 身份或为 0，不出现 NC 身份；MMIO
    完成后 NC 方可被选中并以 bits_nc=1 发出；NC 等待期间保持未消费。
  oracle: 独立 mmioSelect 优先模型（任一 MMIO entry 活动即阻止新 NC 进入，inferred from design spec LQU-ARB）。
  completion: MMIO 活动（其请求 valid 0/1）与空闲两类状态覆盖；确认活动期无 NC 泄漏、完成后 NC 正常发出且只一次。
  status: active
- id: ARB-NC-RR
  requirement: LQU-ARB
  stimulus: 外部 ready=1 且无活动 MMIO；让多个 NC entry 处于可发请求状态并分布在低组与高组（如低组 entry0/2、高组 entry8/10），连续完成多次内部接受/外部握手并观察选择序列。
  expected: NC 遵守两级轮询：组内优先上次实际握手位置后方首个旧等待者，候选撤回回退当前最低有效索引；组间初始偏好高组，两组并存后每次内部接受偏向另一有请求组；io_uncache_req_bits_id 与身份序列与独立模型一致、每项恰一次，不是固定最低索引贪心。
  oracle: 独立两级轮询仲裁模型（design spec LQU-ARB 与整理文档 §3，inferred；内部/外部握手分离周期待确认）。
  completion: 覆盖低/高组并存、连续旋转与同组多等待者；核对身份序列一致、无丢失/重复；样本能区分固定优先级错误模型。
  status: active
- id: ARB-CAND-WITHDRAW
  requirement: LQU-ARB
  stimulus: NC 有多个等待者；在仲裁选出某候选但尚未外部握手前，通过 io_redirect 取消/撤回该候选 entry 或令其不可发请求；观察后续仲裁输出。
  expected: 被撤回候选不得外部握手；选择回退到当前最低有效索引等待者或下一合法等待者，其他等待者不丢失；不产生虚假请求身份；若已内部捕获由 PIPE-REDIRECT-KEEP 处置。
  oracle: 独立两级轮询模型（候选撤回回退规则，inferred）。
  completion: 覆盖组内与跨组候选撤回，确认被撤项未握手、其他项后续均恰一次发出；区分撤回与已缓冲。
  status: active
- id: ARB-REQ-FIELDS
  requirement: LQU-ARB
  stimulus: 对 NC 与 MMIO 各构造可发请求，输入设置可区分的 paddr/vaddr/mask/robIdx/nc/memBackTypeMM 及不同 entry 分配；外部 ready=1 握手。
  expected: 握手拍 io_uncache_req_bits_robIdx_flag/value/isFormer、addr(=输入 paddr 48 位)、vaddr(50 位)、cmd(固定 M_XRD=0)、nc、memBackTypeMM、id(7
    位，合法 0..15 对应来源 entry) 与独立输入/身份账本一致；data 不作为有效 store 数据（OBS-REQDATA 单列），mask 由 ARB-MASK-MAP 单列。
  oracle: 独立输入字段账本与公开 req 端口语义（inferred；mask/data 单独处置）。
  completion: NC/MMIO 各字段逐位比对至少一次握手，确认 cmd=0、id 与后续 idResp 使用的 mid 一致；记录 data/mask 残余。
  status: active
- id: ARB-MASK-MAP
  requirement: LQU-ARB
  stimulus: 输入 io_req_k_bits_mask 设为 16 位可区分模式（低 8 位与高 8 位不同），并令 paddr 低位含不同组合；观察握手拍 io_uncache_req_bits_mask。
  expected: 8 位导出 mask 与 16 位输入 mask 的位映射规则待设计负责人确认；确认前只记录观测值，不把 RTL 选择表达式当 oracle。
  oracle: 待确认 mask 映射合同（open）。
  completion: 取得合同后对全部相关 paddr/mask 组合逐位比对；未确认前保留 gap。
  status: deferred
  reason: 输入 mask 16 位与输出 mask 8 位，独立来源未定义映射规则。关闭条件：设计负责人确认位选择/扩展合同；承接方：设计负责人。
- id: ARB-MMIO-MULTI
  requirement: LQU-ARB
  stimulus: 在当前 RTL 上让两个 MMIO entry 同时处于非 idle（若可达），或确认其所需请求序列；记录 io_uncache_req_bits_* 与 id。
  expected: 多 MMIO selector 的合法可达性与选择/优先级规则待设计负责人确认（历史 LQU-MMIO-IF-001）；当前仅记录现象，不判 PASS/FAIL，不当作正常功能流量。
  oracle: 设计负责人对 LQU-MMIO-IF-001 的处置与多 MMIO 合同（缺失，open）。
  completion: 确认可达性与合法域并补独立比较；未确认前保持 gap。
  status: deferred
  reason: 历史 LQU-MMIO-IF-001 为多 MMIO selector 同时活动的接口边界，合法 ROB 架构流量可达性与优先级未确认。关闭条件：设计负责人确认可达性与优先级；承接方：设计负责人。
- id: PIPE-HOLD
  requirement: LQU-PIPE
  stimulus: 外部 io_uncache_req_ready=0，让内部产生待发请求（NC 与 MMIO 各覆盖）进入弹性总线寄存器；保持 ready=0 多拍；再拉高 ready=1 一拍再降低；覆盖空→满、满→握手。
  expected: 内部捕获后 io_uncache_req_valid=1 且 bits_robIdx*/cmd/addr/vaddr/data/mask/id/nc/memBackTypeMM 在 ready=0 每拍逐位稳定，不因新请求或内部
    entry 状态改写；ready=1 与 valid=1 的上升沿完成外部握手后释放；同身份不重复握手。
  oracle: 独立弹性寄存器模型（未握手期间 valid/payload 逐拍保持、握手沿释放，inferred from design spec LQU-PIPE）。
  completion: NC/MMIO 覆盖空/满/多拍阻塞/握手释放；逐拍比较全 payload 稳定与恰一次握手；内部/外部相位记录为待确认。
  status: active
- id: PIPE-REDIRECT-KEEP
  requirement: LQU-PIPE
  stimulus: 先以 ready=0 使一个 NC/MMIO 请求被内部捕获；随后施加 io_redirect_valid=1 且覆盖该 entry 的 ROB 身份；保持 ready=0 若干拍后再拉高 ready 完成握手。
  expected: 已捕获请求不从总线寄存器被删除：redirect 后 io_uncache_req_valid 与 payload 仍保持直至外部握手（flush 输入不驱动该寄存器）；entry 侧取消不更改已捕获 payload；握手后后续无同身份重复请求。
  oracle: 独立弹性寄存器 + redirect 不删除已捕获请求规则（inferred；取消 entry 终态 open）。
  completion: 覆盖 redirect 命中已捕获项的相邻拍与同拍、NC/MMIO；确认 payload 保持并完成一次握手；entry 取消终态由 FLUSH-STAGES 保留 gap。
  status: active
- id: PIPE-MMIO-PRIORITY
  requirement: LQU-PIPE
  stimulus: ready=0 时先捕获一个 NC 请求；随后推进一个 MMIO entry 使 mmioSelect 变高并竞争出口；再拉高 ready 依次放行。
  expected: mmioSelect 变化不改写已缓冲 NC payload：缓冲中的 NC 仍以原 bits_nc=1/原身份完成握手，之后才轮到 MMIO 发出；若同拍换入换出，未握手 payload 不丢失，握手后下一载荷与独立选择模型一致。
  oracle: 独立弹性寄存器 + MMIO 优先变化不改写已捕获 NC 规则（inferred）。
  completion: 覆盖缓冲 NC 在 MMIO 出现期间完成与同拍换入换出；核对 NC 身份/属性不被改写、MMIO 随后恰一次；内部接受相位待确认。
  status: active
- id: PIPE-PHASE
  requirement: LQU-PIPE
  stimulus: 在 ready=0/1 切换与相邻拍新请求注入下，扫描内部侧接受后果（经 entry 后续输出间接）与外部握手拍。
  expected: PipelineRegModule 内部接受与外部 io_uncache_req_ready 握手的精确周期分离关系待确认；确认前只记录相位关系，不判 PASS/FAIL。
  oracle: 待确认弹性寄存器时序合同（open）。
  completion: 取得独立时序合同后比较内部/外部相位；未确认前保留 gap。
  status: deferred
  reason: 整理文档未确认内部接受（entry 侧）与外部握手的确切拍分离;仅确认未握手 payload 保持。关闭条件：设计负责人确认时序合同；承接方：设计负责人。
- id: ID-MID-ROUTE
  requirement: LQU-ID
  stimulus: 外部代理对 16 个合法 entry 分别返回 io_uncache_idResp_valid=1、bits_mid=对应 io_uncache_req_bits_id(0..15 全覆盖)、bits_sid 取可区分
    4 位值；允许不同 mid 共用相同 sid；随后返回 io_uncache_resp_valid=1 与匹配 bits_id 的 data/error/nderr。
  expected: 每个 idResp 只更新 mid 匹配的 entry 并绑定其 sid，不匹配 entry 不消费该 idResp；resp 只写回 slaveId.valid 且 sid 匹配的 entry 的 data/error/nderr；16
    个合法 mid 均正确路由，共享 sid 合并写回各绑定 entry；后续 io_bypass_k_s2Resp_bits_data/nderr/derr 与异常输出等于对应响应；写回具体拍延迟待确认。
  oracle: 独立外部代理 mid→sid 绑定与按 sid 路由账本（inferred from design spec LQU-ID；更新拍延迟 gap）。
  completion: 覆盖 16 个合法 mid、4 位 sid 组合与共享 sid 合并；逐 entry 核对响应写回与消费值，未匹配 entry 不受影响；记录延迟相位。
  status: active
- id: ID-MID-OOR
  requirement: LQU-ID
  stimulus: 在若干合法 entry 等待 idResp 时，外部代理送入 io_uncache_idResp_valid=1 且 bits_mid∈{16..127}（含 16+1、127 等低位与合法索引别名值），随后再送入合法
    mid 响应；此为受控协议外负向边界，不作为正常事务流。
  expected: 越界 mid 不匹配任何合法 entry，不得取模/截断误路由，不改变合法 entry 的 sid 绑定或数据；随后合法 mid 仍正常绑定/路由；不产生虚假输出或状态损坏。
  oracle: 独立 7 位 mid 与 16 entry 对应规则（仅 0..15 映射，inferred from design spec LQU-ID）。
  completion: 覆盖边界 16、127 及与合法索引低位别名样本；核对合法 entry 状态/输出不变，随后合法响应仍正确。
  status: active
- id: ID-RESP-MERGE
  requirement: LQU-ID
  stimulus: 分配两个不同 mid 的 entry 并由外部代理给它们分配同一 sid；分别/同拍返回 idResp 将各自 mid 绑定到同一 sid；再返回该 sid 的 io_uncache_resp_valid 与可区分 data/error/nderr。
  expected: 同一 resp 按 sid 匹配所有等待该 sid 的 entry 并写回每个 entry 的 data/error/nderr；各 entry 后续 s2 数据（64 位复制为 128 位）与错误输出等于该响应相应字段；不覆盖未匹配其他
    sid 的 entry。
  oracle: 独立代理账本（多 mid→sid 合并写回，inferred）。
  completion: 覆盖同 sid 两/多个 mid 合并与不同 sid 隔离；分别消费全部 entry 并逐字段比较数据与错误，结清身份。
  status: active
- id: ID-RESP-UNMATCHED
  requirement: LQU-ID
  stimulus: 存在已发请求但未收到 idResp 的 entry，以及 slaveId 无效/未绑定 entry；外部代理送入 io_uncache_resp_valid=1 且 bits_id 取无任何绑定 sid 的值，或取尚未
    idResp 绑定的 sid；随后再送合法响应。
  expected: 未匹配 sid 或未绑定 slaveId 的 resp 不写回任何 entry：不改变等待表项数据/错误/状态，不产生虚假 bypass/异常输出；随后合法绑定响应仍按原 sid 正常写回。
  oracle: 独立代理账本（resp 需 slaveId.valid 且 sid 匹配，inferred from design spec LQU-ID）。
  completion: 覆盖无对应 sid 与尚未绑定 sid 两类，确认等待 entry 状态与后续合法输出不变，无虚假消费/异常。
  status: active
- id: ID-RESP-OUT-OF-ORDER
  requirement: LQU-ID
  stimulus: 多个 NC/MMIO entry 发请求后，外部代理按不同于发请求的顺序返回 idResp/resp（后发先回、穿插返回、不同 mid/sid），使等待顺序打乱。
  expected: 响应按 mid/sid 键路由到各自绑定 entry，不按到达顺序误配；每个 entry 的 data/error 与本地请求身份匹配，最终各 entry 完成且每身份恰消费一次，顺序不影响正确性。
  oracle: 独立代理/entry 身份账本（mid/sid 键路由而非 FIFO，inferred）。
  completion: 构造 ≥3 entry 反序与穿插响应，逐 entry 核对数据/错误与身份、最终全部结清；确认无按序错配。
  status: active
- id: ID-RESP-CANCELLED
  requirement: LQU-ID
  stimulus: 在 entry 已发请求、等待 idResp 或 resp 时施加覆盖它的 io_redirect，随后外部代理仍返回其 idResp/resp；观察 entry 是否产生输出或占用槽位。
  expected: 已取消但尚待回包映射的处理及释放终态依赖未确认的 redirect 取消合同；确认前只记录现象，不判 PASS/FAIL。
  oracle: 待确认 redirect 取消/延迟释放合同（open）。
  completion: 取得合同后核对取消后回包不产生虚假完成/泄露并确认槽位回收；未确认前保留 gap。
  status: deferred
  reason: 已取消待回包映射依赖 LQU-FLUSH redirect 取消/延迟释放合同（open）。关闭条件：设计负责人确认取消边界与回包处理；承接方：设计负责人。
- id: ID-PROTOCOL-DUP
  requirement: LQU-ID
  stimulus: 不对本 DUT 施加协议违规激励；仅登记重复响应或对本层无对应事务的响应不在本层功能合法刺激内。
  expected: 不定义本层功能期望；若需协议鲁棒性另立接口压力合同与授权，不能当作正常功能通过。
  oracle: 外部 uncache 代理协议（本层范围外，out-of-domain）。
  completion: 在范围边界中保持排除；获得独立协议压力要求后再另立场景与预期。
  status: out-of-domain
  reason: 外部 uncache 代理按协议对每个已发请求只返回一次 idResp/resp；重复或对无对应事务的响应属代理协议违规，由外部代理协议层承接，不属本层合法输入域。
- id: WAKE-MMIO-MULTI
  requirement: LQU-WAKE
  stimulus: 多个 MMIO entry 完成响应并进入可输出状态（位于不同低/高索引）；先不消费低索引对应项使其持续占用；再通过 io_bypass_k_s0Req 依次消费各 entry；观察 io_mmioWakeup_valid/bits_flag/value
    拍序列。
  expected: 每拍 io_mmioWakeup_valid 至多输出一个 MMIO wakeup（valid-only，无 ready）；同类固定低 entry 索引优先：低索引有效期间高索引不得提前输出；低索引退出可输出状态后才轮到下一索引；bits_flag/value
    等于对应输入 uop_lqIdx 身份；无等待时 valid=0。
  oracle: 独立低索引优先 wakeup 模型与 entry 完成账本（inferred；有效沿相位 gap）。
  completion: 覆盖 2/多个 MMIO entry、低索引持续占用与释放后次高输出、身份逐项核对；确认每拍至多一个且无提前唤醒；记录相对响应/消费相位。
  status: active
- id: WAKE-NC-MULTI
  requirement: LQU-WAKE
  stimulus: 多个 NC entry 完成响应进入可输出状态（不同低/高索引），保持其中低索引不消费，再依次消费；观察 io_ncWakeup_valid/bits_flag/value。
  expected: NC wakeup 与 MMIO 对称：每拍至多一个 valid-only，低 entry 索引优先，低位占用时高位不提前唤醒；bits_flag/value 等于对应 entry 的 lqIdx；与 MMIO 各自独立输出。
  oracle: 独立低索引优先模型与 NC entry 账本（inferred）。
  completion: 覆盖多个 NC entry 低索引占用、依次释放与身份核对；与跨类型同拍对照一并观察。
  status: active
- id: WAKE-CROSS-TYPE
  requirement: LQU-WAKE
  stimulus: 同拍让一个 MMIO entry 与一个 NC entry 都完成响应进入可输出状态；观察 io_mmioWakeup_valid 与 io_ncWakeup_valid 同拍输出身份，再分别消费。
  expected: MMIO 与 NC 各自每拍至多一个 wakeup；同拍可各自输出一个互不阻塞；身份分别匹配对应 entry 的 lqIdx 与类型；未消费前保持有效不丢失；消费后对应 wakeup 消失且不误唤醒其他类型。
  oracle: 独立分类 wakeup 账本（两类独立仲裁，inferred）。
  completion: 同拍跨类型、分别消费与保持均覆盖；核对每类身份/类型不错配、无额外唤醒；记录 valid 保持/脉冲相位。
  status: active
- id: WAKE-CANCEL-VISIBILITY
  requirement: LQU-WAKE
  stimulus: 在 entry 完成响应、进入可输出 wakeup 的同一拍或相邻拍施加覆盖它的 io_redirect；观察该 entry 是否输出 wakeup 或后续被 bypass 消费。
  expected: 取消 entry 的 wakeup 可见性/抑制规则待确认（依赖 redirect 取消合同 open）；确认前只记录现象，不判 PASS/FAIL。
  oracle: 待确认 redirect 取消合同（open）。
  completion: 取得合同后补同拍与相邻拍对照；未确认前保留 gap。
  status: deferred
  reason: 取消中的 entry 是否提供 Out/wakeup 可见性及 redirect 生效/释放延迟未确认（LQU-FLUSH open）。关闭条件：设计负责人确认取消可见性合同；承接方：设计负责人。
- id: BYP-MATCH-TYPE
  requirement: LQU-BYPASS
  stimulus: LDU 通过 io_bypass_0..2_s0Req 分别提交合法匹配请求：bits_lqIdx_flag/value 与某已完成响应且 Out 有效 entry 的 uop_lqIdx 相同、bits_isNCReplay=1
    对应 NC entry，随后 MMIO 对应 isMMIOReplay=1；并含反例：类型不匹配、lqIdx flag/value 不匹配、entry 未处于 Out 有效。
  expected: 仅当 s0Req_valid=1、对应 entry 的 Out 有效、类型标志与 entry 的 NC/MMIO 类型一致且 lqIdx 完全相等时才命中；命中 lane 后续 s1/s2 响应有效；不匹配 lane 不产生
    s1/s2 有效、不消费 entry、不产生数据输出；无效 payload 不比较。
  oracle: 独立 entry 类型/身份匹配规则（inferred from design spec LQU-BYPASS）。
  completion: 3 lane 分别覆盖 NC/MMIO 正向命中与三类反例；逐 lane 核对命中/不命中与无副作用；错类型/错 flag 样本必须不命中以区分错误算法。
  status: active
- id: BYP-RESP-FIELDS
  requirement: LQU-BYPASS
  stimulus: 对命中的 NC 与 MMIO entry 分别通过 s0Req 触发，entry 已带 64 位响应 data、error/nderr 与 paddr；等待该 lane 的 s1Resp/s2Resp 有效拍（不固定绝对周期），观察
    io_bypass_k_s1Resp_bits_paddr 与 s2Resp_bits_data/nderr/derr。
  expected: s1Resp 有效时 bits_paddr 等于该 entry 原始 paddr（48 位；MMIO 来自 debug paddr）；s2Resp 有效时 bits_data 为 64 位响应数据复制到 128 位两份（高低
    64 位相同），bits_nderr/derr 等于响应输入错误；无效 valid 拍不比较 payload；同身份每次命中只产生一组响应。
  oracle: 独立 entry 数据/地址/错误账本（inferred；64→128 复制来自整理文档；固定拍距另列）。
  completion: NC/MMIO 各至少一组，覆盖 data 高低相同、error 四组合与 paddr 位模式区分；逐字段核对响应；记录 s1/s2 相位。
  status: active
- id: BYP-PHASE
  requirement: LQU-BYPASS
  stimulus: 在单 lane 命中 s0Req 后的连续多个上升沿扫描 io_bypass_k_s1Resp_valid 与 s2Resp_valid 首次有效拍及相对 s0 的拍距。
  expected: 整理文档称 s0 命中沿 N、N 后 s1、N+1 后 s2，但固定拍数/有效宽度待独立确认；确认前只记录同轮波形相位，不判 PASS/FAIL。
  oracle: 待确认 s0→s1→s2 时序合同（open）。
  completion: 取得独立时序合同后逐拍比较 s0 到 s1/s2 相位与有效宽度；未确认前保留 gap。
  status: deferred
  reason: 整理文档的 s0→s1→s2 固定拍数待独立确认，不能用 RTL 寄存器相位作为 oracle。关闭条件：设计负责人确认固定拍距；承接方：设计负责人。
- id: BYP-REPEAT-LANE
  requirement: LQU-BYPASS
  stimulus: 两个或三个 io_bypass_k_s0Req 在同一拍以相同 lqIdx 与相同类型命中同一 Out 有效 entry；另一拍让不同 lane 命中不同 entry；随后再尝试命中已消费 entry。
  expected: 重复 lane 命中同一 entry 时每 lane 各产生一组 s1/s2 响应（per-lane 数据/错误一致），但 entry 只消费/释放一次：Out 有效消费后退出，不产生第二次独立消费；后续同身份命中不再得到有效响应；不同
    entry 的 lane 互不干扰且各消费一次。
  oracle: 独立 entry 消费账本（per-lane 响应、entry 一次释放，inferred from design spec LQU-BYPASS）。
  completion: 覆盖 2/3 lane 同目标重复命中、不同目标并发及消费后再次命中；核对每 lane 有响应、entry 仅消费一次、无重复释放/数据破坏。
  status: active
- id: BYP-NONMATCH-NOSIDE
  requirement: LQU-BYPASS
  stimulus: 在无 entry Out 有效或 entry 已消费后，施加 io_bypass_k_s0Req_valid=0（携带任意 bits/payload），以及 valid=1 但 lqIdx/类型不匹配的请求；同时观察全部输出与
    entry 行为。
  expected: s0Req valid=0 时该 lane 的 bits 完全忽略；非匹配 valid=1 不命中、不产生 s1/s2 有效、不消费 entry；不比较无效 payload；不产生额外 mmioBusy/exception/rollback
    副作用。
  oracle: 独立匹配与无副作用规则（inferred）。
  completion: 覆盖 valid=0 任意 bits 与各类非匹配；确认无有效响应、无 entry 消费变化、无其他输出副作用。
  status: active
- id: BYP-ERROR-DOMAIN
  requirement: LQU-BYPASS
  stimulus: 对同一命中路径分别返回 resp.error/nderr 四组合：0/0（干净）、1/0、0/1、1/1；entry 分别完成 bypass 消费并观察 s2Resp 错误与后续 io_exceptionInfo。
  expected: s2Resp_bits_nderr 与 bits_derr 分别精确跟随响应 nderr 与 error 输入四种组合（干净响应无虚假错误）；消费后异常输出对应异常位与元信息可区分错误与干净结果，无恒 0 期望吞掉错误。
  oracle: 独立响应结果域账本（四种 error/nderr 组合映射，inferred；异常位位置按设计规格与端口核对）。
  completion: 四组合均覆盖并逐项比较 s2 错误位与后续异常输出；确认错误组合能区分正确行与恒 0 错误算法；异常映射残余另列。
  status: active
- id: EXC-VECTOR-10BITS
  requirement: LQU-EXCEPTION
  stimulus: 在 entry 完成数据消费（bypass 命中）前后构造原始请求的 10 个导出异常位 uop_exceptionVec_3/4/5/6/7/13/15/19/21/23 为零（无异常对照）、每位单独置 1、及多位组合；其余元信息可区分；观测
    io_exceptionInfo_valid 与 bits_exceptionVec_*。
  expected: 每个被消费的带元信息 entry 在消费后产生 io_exceptionInfo_valid 有效事件（脉冲/保持相位待确认，在有限窗口内至少一次）；10 个 bits_exceptionVec_* 等于对应 entry
    原始导出向量（含响应错误映射位）；无异常请求向量全零；不同 entry 不串扰。
  oracle: 独立 entry 异常向量账本（inferred from design spec LQU-EXCEPTION；端口位确认来自顶层清单）。
  completion: 覆盖无异常、10 位单热、多位组合及多 entry 各自消费；逐位比对向量与来源身份；相位/保持语义残余另列。
  status: active
- id: EXC-META
  requirement: LQU-EXCEPTION
  stimulus: 请求中设置 vaddr(50 位) 与 fullva(64 位) 不同（含高位差异）、gpaddr(64 位) 高位非零、isHyper、isForVSnonLeafPTE、robIdx_flag/value/isFormer
    可区分；完成 bypass 消费后观察 io_exceptionInfo_bits_* 全部元信息端口。
  expected: bits_vaddr 等于请求 64 位 fullva（非 50 位 vaddr 的零扩展/截断）；bits_gpaddr 按实际 64 位端口输出请求 gpaddr（文档称 50 位截断的冲突保留）；bits_isHyper、bits_isForVSnonLeafPTE、bits_robIdx_flag/value/isFormer
    与原始 uop 逐字段一致；错误时元信息不变。
  oracle: 独立请求元信息账本（vaddr=fullva；gpaddr 64 位端口 vs 文档 50 位冲突，inferred/open）。
  completion: 覆盖 vaddr≠fullva、gpaddr 高位非零、isHyper/isForVSnonLeafPTE 真/假与 robIdx 各字段；逐字段比对；gpaddr 语义冲突保留 gap。
  status: active
- id: EXC-MULTI-PRIORITY
  requirement: LQU-EXCEPTION
  stimulus: 同拍通过两个/三个 bypass lane 或独立消费让多个不同物理槽位、身份可区分的 entry 同时完成数据消费并携带不同异常向量/元信息；观测该拍 io_exceptionInfo_valid/bits。
  expected: 同拍多 entry 候选按低 entry 索引优先只输出一个异常汇聚：输出身份/向量/元信息等于低索引 entry；高索引信息不得视为已上报（记录未获选义务）；不合并多个 entry 字段；后续独立消费事件仍按规则输出。
  oracle: 独立 entry 索引优先级与元信息账本（inferred from design spec LQU-EXCEPTION）。
  completion: 覆盖同拍 2/3 entry 同时消费与不同异常内容；核对只输出最低索引完整元信息、未获选项不虚构上报、无字段混合；记录未获选残余。
  status: active
- id: EXC-TIMING
  requirement: LQU-EXCEPTION
  stimulus: 在单 entry bypass 消费沿前后扫描 io_exceptionInfo_valid 首次有效拍、持续拍数及与消费沿关系。
  expected: 整理文档称数据被 bypass 消费同一边沿后产生，但保持/脉冲宽度与精确相位待确认；确认前只记录波形相位，不判 PASS/FAIL。
  oracle: 待确认 exceptionInfo 时序合同（open）。
  completion: 取得合同后按精确拍数/持续宽度比较；未确认前保留 gap。
  status: deferred
  reason: 消费后异常输出的保持/脉冲语义与精确相位未独立确认，高索引未获选信息后续去向亦未定义。关闭条件：设计负责人确认时序与竞争合同；承接方：设计负责人。
- id: RESET-INFLIGHT
  requirement: LQU-RESET
  stimulus: 分别在空闲、entry 保存中、总线缓冲已捕获、等待 idResp/resp、wakeup/bypass 输出、rollback 输出等状态施加 clock/reset 有效并释放，随后以新身份事务重建。
  expected: 复位有效沿、同步/异步属性、各输出（io_uncache_req_valid、io_mmioWakeup_valid、io_ncWakeup_valid、io_bypass_*_s1Resp/s2Resp_valid、io_rollback_valid、io_exceptionInfo_valid、io_rob_mmioBusy）终态及是否取消/释放、后续新事务是否继承旧身份待设计负责人确认；确认前只记录现象。
  oracle: 待确认复位合同（open）。
  completion: 设计负责人确认有效沿/同步属性/在途终态后，逐状态补齐复位前后与新身份完整消费比较；未确认前保持 gap，不计入通过。
  status: deferred
  reason: 提供资料未定义复位有效沿、同步/异步属性及在途 entry/总线/bypass/rollback 终态（LQU-RESET open）。关闭条件：设计负责人确认复位合同；承接方：设计负责人/用户。
- id: FLUSH-STAGES
  requirement: LQU-FLUSH
  stimulus: 在保存、未发请求、已进入总线寄存器、等待 idResp/resp、wakeup/数据可输出等阶段施加覆盖该 entry 身份的 io_redirect_valid=1，覆盖连续取消与 ROB 回绕；记录全部输出与 entry
    后续行为。
  expected: 各阶段取消/延迟释放、是否允许已缓冲请求完成握手及取消后回包处理待确认；顶层无 flush 输入端口，flush 行为不可由端口驱动；确认前只记录现象，不判 PASS/FAIL。
  oracle: 待确认 redirect 取消模型与 flush 接口合同（open）。
  completion: 设计负责人确认取消边界、生效沿与 flush 端口归属后，按各阶段对照隐藏副作用与释放时机补比较；未确认前保留 gap。
  status: deferred
  reason: redirect 取消生效沿与各阶段释放延迟未定义且顶层无 flush 输入端口（LQU-FLUSH open）。关闭条件：设计负责人确认取消与 flush 合同；承接方：设计负责人。
- id: REUSE-NORMAL
  requirement: LQU-REUSE
  stimulus: 外部代理完成第一笔事务的 idResp/resp 后，LDU 通过 io_bypass_k_s0Req 消费其数据使 entry 完成并释放；确认无未偿还输出后，外部代理在新事务重新分配同一 4 位 sid 并完成新的
    idResp/resp；覆盖可区分 data/error 组合。
  expected: 旧 entry 消费后其 data/error 已固定输出且不再变化；新事务同号 sid 响应只写回新 entry，新 entry 消费得到新数据/错误，旧输出不被覆盖或重放；两次事务身份各恰一次完成、无串扰。
  oracle: 独立代理 SID 分配账本与事务身份（正常回收后重用，inferred；旧 entry 未消费前重叠情形另列）。
  completion: 覆盖至少两次连续同 sid 重用与 error/干净组合；逐事务核对数据/错误/消费次数，确认旧 entry 完成后不受新响应影响。
  status: active
- id: REUSE-OVERLAP
  requirement: LQU-REUSE
  stimulus: 第一笔 entry 已收到 resp 但尚未被 bypass 消费前，外部代理将同一 sid 分配给第二笔新事务并返回新 resp（data/error 与旧不同），随后分别消费旧 entry 与新 entry。
  expected: 旧 entry 未消费前不被新同号 sid 响应覆盖且新事务正常完成的期望依赖上游 Uncache.scala 的 SID 分配/回包合同；当前只记录现象，不判 PASS/FAIL。
  oracle: 上游 Uncache.scala 的 SID 分配/回包合同（缺失，open）。
  completion: 取得上游合同并确认合法重用窗口后，按独立账本比较旧 entry 数据保持与新事务完成；未确认前保留 gap。
  status: deferred
  reason: SID 重用上游 Uncache.scala 合同不在工作区输入中（LQU-REUSE open），历史 LQU-SID-001 需当前 RTL 重新核对。关闭条件：提供上游合同并确认合法重用窗口；承接方：用户/提供上游源码。
- id: IDLE-MMIO-BUSY
  requirement: LQU-IDLE
  stimulus: 在空载、纯 NC 在途、MMIO 请求在途（已分配未发/等待 idResp/等待 resp）、MMIO 响应后待 wakeup/bypass 及消费完成回到空闲的全过程施加合法事务，不施加复位；观测每个上升沿 io_rob_mmioBusy。
  expected: 存在活动 MMIO 事务（entry 非 idle 的 MMIO 路径）时 io_rob_mmioBusy=1，无活动 MMIO（纯 NC 或全空闲）时为 0；精确跳变延迟待确认，稳定区间电平须与独立活动账本一致；不因
    NC 在途或禁用输入错误置高/低。
  oracle: 独立活动 MMIO entry 账本（inferred from design spec LQU-IDLE；精确延迟 gap）。
  completion: 覆盖空/纯 NC/MMIO 各阶段与结束后恢复；在稳定区间逐拍比对 mmioBusy；跳变拍相位记录为 gap；确认无残留高电平。
  status: active
- id: IDLE-NO-SIDE-EFFECT
  requirement: LQU-IDLE
  stimulus: 在空闲或已占用状态令 io_req_0..2_valid=0 但 bits 携带随机/可区分 payload、io_uncache_idResp_valid=0、io_uncache_resp_valid=0、io_redirect_valid=0
    或合法不覆盖 redirect、io_bypass_k_s0Req_valid=0 携带任意 bits；同时保留合法事务推进对照。
  expected: 所有 valid=0 输入的 payload 完全忽略，不产生任何 io_uncache_req_valid、io_*Wakeup_valid、io_bypass_*_s1Resp/s2Resp_valid、io_rollback_valid、io_exceptionInfo_valid
    新事件；不建立 entry、不改变已占用项、不比较无效 payload；io_rob_mmioBusy 不受影响；合法对照按计划推进。
  oracle: 独立无副作用/有效门控规则（inferred）。
  completion: 覆盖空闲与占用状态下全部无效输入通道；逐项确认无新有效输出、无 entry/状态变化；合法对照未被干扰。
  status: active
- id: OBS-READY
  requirement: LQU-OBS-READY
  stimulus: 静态核对顶层端口清单，并在任意 io_req 与 io_uncache_resp 输入拍确认 DUT 对无 ready 输入直接采样（无输入侧反压可驱动）。
  expected: 是否存在本应导出的输入 ready/背压义务待独立上游接口合同确认；当前只登记 io_req_*_ready 与 io_uncache_resp_ready 缺失，不以端口现状替代需求，不计入通过。
  oracle: 上游 LDU/代理接口合同（缺失，open）。
  completion: 取得合同确认背压义务与导出点要求后补背压激励与预期比较；未确认前保持 gap。
  status: deferred
  reason: 顶层无 io_req_*_ready 与 io_uncache_resp_ready，上游是否要求输入背压缺独立接口合同（LQU-OBS-READY open）。关闭条件：取得上游接口合同并确认导出点；承接方：用户/设计负责人。
- id: OBS-GPADDR
  requirement: LQU-OBS-GPADDR
  stimulus: 在 entry 数据消费后产生异常汇聚输出，填入高 14 位（bit 63..50）非零的 gpaddr 输入，观察 io_exceptionInfo_bits_gpaddr。
  expected: 64 位端口输出完整 64 位输入还是按文档截断/零扩展、以及消费者语义位宽待设计负责人确认；确认前只记录两侧证据，不按 RTL 改小要求，不判 PASS。
  oracle: 整理文档 50 位截断声称 vs 顶层 64 位端口（冲突 open）。
  completion: 设计负责人确认位宽/截断合同后按合同逐位比较高/低位；未确认前保留 gap。
  status: deferred
  reason: 设计整理文档称 gpaddr 仅 50 位截断，实际 io_exceptionInfo_bits_gpaddr 为 64 位，两来源冲突（LQU-OBS-GPADDR open）。关闭条件：设计负责人确认语义位宽/截断合同；承接方：设计负责人。
- id: OBS-REQDATA
  requirement: LQU-OBS-REQDATA
  stimulus: 在任意 io_uncache_req_valid&&io_uncache_req_ready 握手拍记录 io_uncache_req_bits_data 取值，同时输入可区分请求字段。
  expected: 当前只登记 data 为常量 0/不可作为有效 store 数据；消费者是否依赖该字段及正确数据来源待确认；不将常量观察当作功能正确性证明。
  oracle: Chisel DontCare 声明与生成件常量 0（消费者需求缺失，open）。
  completion: 确认下游消费者合同后补有效性预期；未确认前保留 gap，仅作常量观察登记。
  status: deferred
  reason: Chisel 侧 req.bits.data 为 DontCare 且生成件接常量 0，下游消费者是否需要该字段未确认（LQU-OBS-REQDATA open）。关闭条件：确认下游消费者合同；承接方：设计负责人/用户。
```


## 7. 未分类项与残余范围

以下项目在结构化矩阵中保留为 `gap`/`deferred` 或 `out-of-domain`，不会因登记而变成已证明；承接方与关闭条件如下：

| 残余项 | 缺什么 | 关闭条件与补法 | 承接方 | 影响 |
|---|---|---|---|---|
| redirect 过滤窗口（LQU-FILTER/LQU-ROLLBACK） | §2 当前/上一拍 vs §6 当前/前两拍来源冲突 | 设计负责人确认窗口；按确认值分别补前 1/2 拍覆盖与不覆盖对照比较 | 设计负责人 | 前两拍取消/过滤是否发生未证明 |
| 复位有效沿与在途终态（LQU-RESET） | 复位同步/异步属性、生效沿、entry/总线/bypass/rollback 终态 | 确认合同后按空闲/保存/缓冲/等待响应/wakeup/bypass/rollback 各状态补复位前后与新身份完整消费比较 | 设计负责人/用户 | 复位行为保持 open，不计入通过 |
| redirect 取消与 flush 端口（LQU-FLUSH） | 阶段取消/释放延迟未定义；顶层无 flush 输入 | 确认取消边界、生效沿与回包处理；确认 flush 是否应为本层接口；随后逐阶段补比较 | 设计负责人 | 在途取消与 flush 行为未证明 |
| 内部槽位次序与 FreeList 延迟（LQU-ALLOC/CAPACITY） | 无 spare/validCount/slot 编号端口；预分配前缀与回收延迟无独立合同 | 取得独立 FreeList 合同或导出槽位观察点；当前仅用端到端身份唯一性约束 | 设计负责人/本层验证环境 | 槽位编号与精确回收延迟不可直接证明 |
| 容量拒绝与 rollback 精确周期（LQU-CAPACITY/ROLLBACK） | 拒绝触发/rollback 输出周期关系未定义 | 确认精确周期后按拒绝事件逐拍比较；当前只记录相位 | 设计负责人 | 触发拍不能作为硬判据 |
| rollback checkpoint 字段（LQU-ROLLBACK） | 文档称保留 checkpoint，顶层无对应端口 | 确认是否本层保留字段并补导出/独立依据后比较；当前不按现有端口缩小要求 | 设计负责人/用户 | 恢复完整性未证明 |
| 多 MMIO selector 边界（LQU-ARB） | 历史 LQU-MMIO-IF-001 合法域与选择优先级未确认 | 确认合法可达性与优先级；必要时作为接口压力合同单列；当前只记录现象 | 设计负责人 | 多 MMIO 并发不可作为正常功能证据 |
| 8 位 mask 映射（LQU-ARB） | 16 位输入 mask 到 8 位导出的映射未定义 | 设计负责人确认映射；确认前不把 RTL 选择表达式当 oracle | 设计负责人 | mask 语义未证明 |
| 内部接受/外部握手相位与 bypass/wakeup/exceptionInfo 相位（LQU-PIPE/BYPASS/WAKE/EXCEPTION） | 精确拍距、脉冲/保持宽度未独立确认 | 提供时序合同后按精确相位比较；当前仅记录同轮波形相位 | 设计负责人 | 固定拍数假设不能作为 PASS 依据 |
| idResp/resp 写回拍延迟（LQU-ID） | 同拍或下一拍写回未确认 | 确认后按拍比较绑定与写回；当前仅核对路由结果与有限窗口完成 | 设计负责人 | 时序覆盖未证明 |
| 已取消待回包映射（LQU-ID）与 SID 重叠重用（LQU-REUSE） | 上游 Uncache.scala SID 分配/回包合同缺失；取消终态 open | 提供上游合同并确认取消回包/合法重用窗口；随后重建独立代理账本比较 | 用户/提供上游源码 | 旧 entry 数据保持与取消后回包未证明 |
| 协议外重复/无对应事务响应（LQU-ID） | 属外部代理协议，不在本层合法输入域 | 若需协议压力/鲁棒性另立合同与授权；当前 out-of-domain | 外部代理协议层 | 不纳入本层功能通过范围 |
| 多 MMIO/NC 同置与上游编码保证（LQU-FILTER） | NC 与 MMIO 同置合法域未确认 | 取得 LDU 编码/互斥合同后定义合法或排除范围；确认前不构造为正常反例 | 上游 LDU/设计负责人 | 同置边界未分类为合法行为 |
| req/resp 无 ready 输入背压（LQU-OBS-READY） | 缺失上游接口合同，无法确认是否应导出背压 | 取得合同并确认导出点要求后补背压激励与预期 | 用户/设计负责人 | 输入背压义务未证明 |
| gpaddr 50/64 位冲突（LQU-OBS-GPADDR） | 整理文档 50 位截断 vs 顶层 64 位端口冲突 | 设计负责人确认语义位宽/截断；当前保留两侧证据不按 RTL 改小 | 设计负责人 | GPA 截断语义未证明 |
| uncache.req.data 常量 0（LQU-OBS-REQDATA） | 消费者是否依赖该字段未确认 | 确认下游合同后定义有效性预期；当前只作常量观察 | 设计负责人/用户 | 不可当作有效 store 数据 |
| mmioBusy 精确跳变延迟（LQU-IDLE） | 精确定义延迟与事务阶段归属待确认 | 确认后按精确拍比较；当前核对稳定区间电平 | 设计负责人 | 跳变拍相位未定 |
| 排序/容量/过滤的大空间组合 | 16 entry × 属性 × 响应域未做全笛卡尔积 | 按本规格定向边界+结果域覆盖；若后续发现新等价类/反例，回填本矩阵、覆盖与场景后再验证 | 本层验证环境 | 未声称字面穷举所有状态 |

未分类项：当前没有把任何行为族放入“其他”兜底；所有设计规格的 18 条要求均已有场景或显式范围处置（见 YAML 的 `scenarios` 与 `behavior_matrix`，以及第 3 节矩阵）。若后续运行或权威资料引入新的输入族、响应域或历史条件，必须新增场景/矩阵行并重新分类，不能默认为已覆盖。

## 8. 实现、检查与一致性自检（后续阶段安排）

- 后续测试阶段按本 YAML 的场景 ID 使用 `@pytest.mark.scenario("<ID>")` 建立关联；标签只声明关联，真实原生 DUT 运行、独立比较与完成义务由环境/模型/用例执行。本阶段尚未编写测试、未构建 DUT、未运行仿真，因此所有预期均为计划，不存在可引用的 pass/fail run/nodeid。
- 后续 coverage 阶段需在覆盖实现或 tests 的一致性自检中检查：本文件 `scenarios` 的每个 `requirement` 均属于设计规格 `requirements`；每条要求至少被一个场景或显式范围处置承接；`behavior_matrix` 的 `scenario` 全部存在于 `scenarios`；矩阵状态只取 `planned/gap/na/out-of-domain`（不出现未执行的 pass/fail），非 planned 必有 reason；场景状态只取 `active/deferred/out-of-domain`，非 active 必有非空 reason；每个 active 场景与覆盖标记对账。自检通过只证明账目一致，不证明 oracle/比较/行为全集正确。
- 后续模型/checker 应把第 5 节的独立来源与代表性错误算法落实为可区分正误的成对检查（例如错误年龄比较、错误过滤谓词、按到达顺序误配响应、固定最低索引仲裁、重复消费、错误 vaddr/gpaddr 来源）；不得从 live DUT 读取答案自证，也不得照抄 RTL 边界表达式。
- 后续阶段若修改场景、要求或边界，需同步更新本文件正文矩阵、YAML 与本规格的一致性自检，并按既有复验规则重新执行受影响用例；旧已验签运行与原始证据不覆盖、不删除。

## 9. 退出与残余声明

本阶段（4-functional_specification_refine，边界与等价类细化）仅维护验证规格的场景、行为矩阵、独立 oracle 说明与缺口登记：未运行 DUT、未构建原生工程、未执行任何测试，因此不填写任何 pass/fail，不声称任何场景已通过，也不声称整个 LoadQueueUncache 硬件验收通过。所有 active 场景是后续待实现的计划；所有 deferred/gap/open 项（复位、取消/flush、过滤窗口、FreeList 内部延迟、rollback 周期与 checkpoint、多 MMIO、mask 映射、相位、SID 重用上游合同、已取消回包、req/resp 背压、gpaddr 位宽、req.data 常量、mmioBusy 延迟、协议外域）保持未证明，需按第 7 节关闭条件取得独立资料或设计负责人决定后再关闭。报告交付不等于硬件验收；FAIL/INCOMPLETE/未运行范围不会因工作流阶段结束变为 PASS。

## 10. 基础事务 API 与最小合法事务合同（阶段 9）

本节记录后续基础 API 测试所依赖的最小合法事务、事务 API 生命周期与独立 expected 边界；依据状态沿用全部为 inferred/open，不新增 confirmed。

- **最小合法事务（候选 admitted 域，inferred）**：LDU 单路请求需 `valid=1`、10 个导出异常位全 0、不满足 `need_rep=1 && cause_0=0`、且 `nc/mmio` 恰置其一（`nc=0&mmio=0` 被属性过滤；`nc=1&mmio=1` 属 FILTER-NC-MMIO-BOTH deferred，API 明确拒绝而非当作正常流量）。`robIdx_flag/value/isFormer`、`lqIdx_flag/value`、`paddr` 显式给出；`vaddr` 50 位、`fullva` 64 位、`gpaddr` 64 位、`mask` 16 位按端口宽度校验，未知/缺失字段或越界值在驱动前报错，不静默补零。当前拍 redirect 仅实现精确 ROB 身份覆盖作为候选过滤判据，前 1/2 拍窗口保持 deferred。
- **事务 API 生命周期（区分发射、接受、响应与结束）**：`offer_request(s)` 驱动输入拍并登记 offered 义务（发射）；`accept_request` 观察 `io_uncache_req_valid && io_uncache_req_ready` 上升沿才登记 accepted 与 mid（接受）；`bind_sid` 驱动 idResp 建立独立 mid→sid 绑定，`return_response` 按 sid 返回 resp 并登记 responded（响应）；`await_wakeup` 检查首个有效 wakeup 身份；`consume` 驱动 bypass s0Req 并比较 s1 paddr 与 s2 128 位复制 data/error 后登记 consumed；`complete` 等待消费后的 exceptionInfo 事件并结清完成义务；`finish` 仅在全部义务结清且无意外输出时通过，不 reset/不补响应/不额外 Step。测试仅调用 env 事务 API，不直接操作物理引脚。
- **独立 expected（不读取 DUT 状态/不照抄 RTL）**：请求输出字段来自输入请求与 design spec ARB-REQ-FIELDS（robIdx、addr=paddr、vaddr、cmd=M_XRD=0、nc、memBackTypeMM）；mid 仅检查合法 0..15 并与 idResp 绑定一致，槽位号不固定；`bits_mask`（ARB-MASK-MAP）与 `bits_data`（OBS-REQDATA）列入未比较字段。bypass expected 由输入 paddr 与外部代理响应 ledger 独立给出：s1 paddr=paddr、s2 data 为 64 位响应复制高低两份、nderr=resp.nderr、derr=resp.error。exceptionInfo expected 来自原始请求元信息：vaddr=64 位 fullva（非 50 位 vaddr）、gpaddr 按实际 64 位端口比较（50 位截断冲突保持 open）、robIdx/isHyper/isForVSnonLeafPTE 与 10 位导出向量；响应 error/nderr 到 exceptionVec_5/19 的映射未在提供资料中定义，非干净响应时这两位作为残余不比较。mmioBusy 仅以稳定区间活动 MMIO 账本性质核对，跳变延迟仍为 gap。
- **外部代理账本与非法边界**：AgentLedger 独立维护 mid→sid 绑定、多 mid 共用同 sid 合并写回、未匹配 sid 忽略、7 位 mid>15 不绑定（受控协议外域），并在已响应 sid 未释放前拒绝重叠重用（REUSE-OVERLAP 合同 open）。
- **阶段证据与限制**：`results/20261225T145306Z-1fae5029`（21 PASS，含既有 env/fixture/bundle 自检与新增 API 合同自检）与 `results/20261225T145253Z-368682f9`（7 PASS）为 `selftest/envcheck` 设施自检，只证明事务 API 接线、合法域/未知字段拒绝、独立 expected 与一次最小 NC/MMIO 事务链路可运行，不计入 DUT 功能场景通过；真实基础 API 功能用例在后续阶段实现与验收。

