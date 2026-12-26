
# LoadQueue 验证规格

## 1. 范围、依据与用法

本文件按 `guide_doc/ut_contracts.md` 维护 `kind: verification` 块，把 `docs/spec/design/LoadQueue.md` 的 9 条功能要求（FC）与 9 个检查点（CK）展开为场景（`scenarios`）和结果矩阵（`behavior_matrix`）。每个场景与结果单元使用唯一 ID，并与所属 FC 的 CK 关联；每个矩阵行只登记一个可独立出错的必验结果。

本次资料模式为 `derive`，启动时无独立文档（`documents={}`）。设计规格 9 条 FC 中 7 条为 `inferred`、2 条为 `open`（`FC-REDIR`、`FC-PROTOCOL-DOMAIN`），因此本文所有 oracle 均为“独立输入账本/独立模型 + 候选接口合同（inferred/open）”，不得视为已确认规格。本阶段只登记计划与缺口，不填写未执行的 PASS/FAIL，也不运行 DUT 仿真；实际结果由后续阶段写入 `docs/reviews/` 或交付报告，并引用同轮 run/nodeid。

## 2. 场景与完成义务

### 2.1 场景—FC—CK 关联与处置

| 场景 ID | FC | CK | status | 主要结果域/处置 |
|---|---|---|---|---|
| S-VLQ-SINGLE | FC-VLQ-ALLOC | CK-VLQ-ALLOC | active | 单笔合法 enq 完成；无效路无幽灵 |
| S-VLQ-MULTI8 | FC-VLQ-ALLOC | CK-VLQ-ALLOC | active | 8 路同拍与部分有效拍 |
| S-VLQ-CONTIG | FC-VLQ-ALLOC | CK-VLQ-ALLOC | active | 缺口停顿与补齐推进 |
| S-VLQ-NUMLSELEM | FC-VLQ-ALLOC | CK-VLQ-ALLOC | deferred | numLsElem>1 与上限边界 gap |
| S-VLQ-WRAP120 | FC-VLQ-ALLOC | CK-VLQ-ALLOC | active | 120 项回绕身份守恒；映射 gap |
| S-REDIR-INFLIGHT | FC-REDIR | CK-REDIR | deferred | 在途取消终态 gap |
| S-REDIR-RECOVER-NEW | FC-REDIR | CK-REDIR | deferred | 恢复后新身份隔离 gap |
| S-REDIR-STALE-SUPPRESS | FC-REDIR | CK-REDIR | deferred | 旧输出抑制 gap |
| S-RAR-RECORD-QUERY-HIT | FC-RAR | CK-RAR | active | 命中/非命中 nuke 响应 |
| S-RAR-RELEASE-RECLAIM | FC-RAR | CK-RAR | active | 释放后不命中、其他记录保持；窗口 gap |
| S-RAR-MULTIQUERY | FC-RAR | CK-RAR | active | 3 路同拍查询隔离 |
| S-RAR-WRAP96 | FC-RAR | CK-RAR | active | 96 项回绕不误命中；映射 gap |
| S-RAW-CONFLICT-ROLLBACK | FC-RAW | CK-RAW | active | 冲突 rollback 与 mdpTrain |
| S-RAW-NONCONFLICT | FC-RAW | CK-RAW | active | 无冲突/无关/已退休不得误报 |
| S-RAW-UNREADY | FC-RAW | CK-RAW | active | 未就绪地址不得误报 |
| S-RAW-WRAP56 | FC-RAW | CK-RAW | active | 56 项回绕一致；映射 gap |
| S-REPLAY-ALLOC-EMIT | FC-REPLAY | CK-REPLAY | active | 分配 index、输出身份、allocate/special |
| S-REPLAY-BACKPRESSURE | FC-REPLAY | CK-REPLAY | active | 背压保持与释放后一次握手 |
| S-REPLAY-FEEDBACK-RELEASE | FC-REPLAY | CK-REPLAY | active | 合法反馈后恰好释放一次；编码 gap |
| S-REPLAY-HINT-WAKEUP | FC-REPLAY | CK-REPLAY | active | hint/wakeup 效应；合法域 gap |
| S-REPLAY-WRAP36 | FC-REPLAY | CK-REPLAY | active | 36 项回绕守恒；bank 映射 gap |
| S-UNCACHE-REQ-RESP | FC-UNCACHE | CK-UNCACHE | active | 请求字段、响应匹配、mmioBusy；id 映射 gap |
| S-UNCACHE-ERROR | FC-UNCACHE | CK-UNCACHE | active | 错误保持、exception、nack rollback；异常位 gap |
| S-UNCACHE-BYPASS | FC-UNCACHE | CK-UNCACHE | active | s1/s2 匹配与多路隔离 |
| S-UNCACHE-CAPACITY16 | FC-UNCACHE | CK-UNCACHE | active | 16 项守恒与复用；满条件 gap |
| S-UNCACHE-LATE-ORDER | FC-UNCACHE | CK-UNCACHE | active | 乱序/迟到响应归属；窗口 gap |
| S-TOP-SHARED-LDIN | FC-TOP-GLUE | CK-TOP-GLUE | active | 共享 ldin 分发与过滤 |
| S-TOP-CONCURRENT | FC-TOP-GLUE | CK-TOP-GLUE | active | 五子块并发无重复/串单；内部等价 gap；perf na |
| S-TOP-REDIR-CROSS | FC-TOP-GLUE | CK-TOP-GLUE | deferred | 跨块取消残留 gap |
| S-PDOMAIN-CAPACITY | FC-PROTOCOL-DOMAIN | CK-PROTOCOL-DOMAIN | deferred | 缺失容量/ready 端口 gap |
| S-PDOMAIN-ENQ-DOMAIN | FC-PROTOCOL-DOMAIN | CK-PROTOCOL-DOMAIN | deferred | 合法生产者域与未导出项 gap |
| S-CR-RESET-IDLE | FC-CLOCK-RESET | CK-CLOCK-RESET | active | 空闲复位后新事务；精确初态 gap |
| S-CR-RESET-INFLIGHT | FC-CLOCK-RESET | CK-CLOCK-RESET | active | 在途复位后新事务；终态/异步初态 gap |
| S-CR-PRIORITY | FC-CLOCK-RESET | CK-CLOCK-RESET | deferred | reset 与 redirect 优先级 gap |
| S-VLQ-WRAP-MAP | FC-VLQ-ALLOC | CK-VLQ-ALLOC | deferred | 119→0 flag/value 回绕映射 gap（OBS-LQIDX-WRAP） |
| S-RAR-RELEASE-WINDOW | FC-RAR | CK-RAR | deferred | release/ldWbPtr 合法生产窗口 gap |
| S-RAR-WRAP-MAP | FC-RAR | CK-RAR | deferred | 96 项槽位/flag 回绕映射 gap（OBS-LQIDX-WRAP） |
| S-RAW-WRAP-MAP | FC-RAW | CK-RAW | deferred | 56 项槽位/flag 回绕映射 gap（OBS-LQIDX-WRAP） |
| S-REPLAY-FEEDBACK-ENCODE | FC-REPLAY | CK-REPLAY | deferred | cause/need_rep/credit 合法反馈编码 gap |
| S-REPLAY-HINT-ILLEGAL-GUARD | FC-REPLAY | CK-REPLAY | deferred | hint/wakeup 合法域与无效值处置 gap |
| S-REPLAY-BANK-MAP | FC-REPLAY | CK-REPLAY | deferred | 3 bank×12 槽位/年龄映射与 specialMode 边界 gap |
| S-UNCACHE-ID-MAP | FC-UNCACHE | CK-UNCACHE | deferred | req id/mid/sid/resp id 关联映射 gap（OBS-UNCACHE-ID） |
| S-UNCACHE-EXC-VEC-GAP | FC-UNCACHE | CK-UNCACHE | deferred | 未导出异常位与消费者裁剪边界 gap（OBS-EXCEPTION-VEC） |
| S-UNCACHE-CAP-FULL | FC-UNCACHE | CK-UNCACHE | deferred | 满/容量不足合法生产者域 gap（OBS-CAPACITY-READY） |
| S-UNCACHE-LATE-ORDER-GAP | FC-UNCACHE | CK-UNCACHE | deferred | 外部总线乱序/迟到合法窗口 gap |
| S-TOP-FULL-WAKE-EQUIV | FC-TOP-GLUE | CK-TOP-GLUE | deferred | RAR/RAW full→Replay 与 Uncache wake→Replay 连线等价 gap |
| S-CR-RESET-IDLE-STATE | FC-CLOCK-RESET | CK-CLOCK-RESET | deferred | 复位后精确初态与生效沿 gap（OBS-RESET-STATE） |
| S-CR-RESET-INFLIGHT-GAP | FC-CLOCK-RESET | CK-CLOCK-RESET | deferred | 在途复位终态与混合异步复位块初态 gap（OBS-RESET-STATE） |

### 2.2 行为等价类与区分性样本（behavior-equivalence）

下表的类/组合 ID 与 `behavior_matrix` 的单元 ID 对应；大空间不要求全笛卡尔积，按结果域与能区分错误算法的边界定向选样。

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/nodeid | 状态 |
|---|---|---|---|---|---|
| M-VLQ-SINGLE-COMPLETE | 复位后单笔合法 enq，其余路 valid=0 | 单条正常完成域独立 | 正确：恰好一次完成并按身份前缀推进；错误：漏报/重复完成 | 待实现（计划单元 M-VLQ-SINGLE-COMPLETE） | planned |
| M-VLQ-CONTIG-STALL | 接受 lqIdx=0,1,3 留缺口 | 连续前缀与逐 lqIdx 独立完成是不同算法 | 正确：指针停在缺口前；错误：越过缺口报告 3 | 待实现（计划单元 M-VLQ-CONTIG-STALL） | planned |
| M-VLQ-MULTI8-ALL | 同拍 8 路合法 enq | 同拍多路接受与顺序前缀交叉 | 正确：8 路全建立且有序各完成一次；错误：漏路/覆盖/乱序 | 待实现（计划单元 M-VLQ-MULTI8-ALL） | planned |
| M-VLQ-WRAP-CONSERVE | 定向跨越 120 项回绕 | 非 2 的幂边界，随机难命中 | 正确：身份计数守恒；错误：覆盖旧条目或丢完成 | 待实现（计划单元 M-VLQ-WRAP-CONSERVE） | planned |
| M-RAR-HIT-NUKE | 活动记录后同 paddr 查询 | 命中域独立于非命中域 | 正确：resp_valid 且 nuke=1；错误：漏报 nuke | 待实现（计划单元 M-RAR-HIT-NUKE） | planned |
| M-RAR-MISS-NONUKE | 无关 paddr/身份查询 | 负向对照，区分过度命中 | 正确：不误报 nuke；错误：无关事务被 nuke | 待实现（计划单元 M-RAR-MISS-NONUKE） | planned |
| M-RAR-RELEASED-NOHIT | 合法 release 后再查询旧身份 | 释放回收历史 | 正确：释放后不命中；错误：陈旧记录仍命中 | 待实现（计划单元 M-RAR-RELEASED-NOHIT） | planned |
| M-RAW-CONFLICT-ROLLBACK | 地址/字节重叠且资格满足 | 正向冲突域 | 正确：身份一致 rollback；错误：漏报或身份错配 | 待实现（计划单元 M-RAW-CONFLICT-ROLLBACK） | planned |
| M-RAW-NOCONFLICT-NOROLLBACK | 地址/字节不重叠、已退休、无关 sqIdx | 负向对照，区分整地址误比与未屏蔽退休 | 正确：无 rollback/mdpTrain；错误：误报 | 待实现（计划单元 M-RAW-NOCONFLICT-NOROLLBACK） | planned |
| M-RAW-UNREADY-NOFALSE | 目标 store 地址未就绪 | 就绪条件边界 | 正确：未就绪不误报；错误：忽略就绪位图 | 待实现（计划单元 M-RAW-UNREADY-NOFALSE） | planned |
| M-REPLAY-OUTPUT-IDENTITY | 合法分配后 ready=1 | 正常输出域 | 正确：握手拍身份与账本一致；错误：字段串项/错槽 | 待实现（计划单元 M-REPLAY-OUTPUT-IDENTITY） | planned |
| M-REPLAY-BACKPRESSURE-HOLD | ready=0 多拍后释放 | 背压保持域 | 正确：valid/身份保持且仅一次握手；错误：丢失或替换项 | 待实现（计划单元 M-REPLAY-BACKPRESSURE-HOLD） | planned |
| M-REPLAY-RELEASE-ONCE | 输出后合法反馈再复用 | 反馈释放历史 | 正确：恰好释放一次且可复用；错误：重复释放/提前释放 | 待实现（计划单元 M-REPLAY-RELEASE-ONCE） | planned |
| M-UNCACHE-REQ-FIELDS | 合法 MMIO/NC 触发后请求握手 | 请求字段身份对账 | 正确：字段与账本一致；错误：字段串项/丢 nc/mask | 待实现（计划单元 M-UNCACHE-REQ-FIELDS） | planned |
| M-UNCACHE-RESP-MATCH | 多笔在途返回 idResp/resp | 身份匹配与串单 | 正确：按 id 归属；错误：串单/重复响应 | 待实现（计划单元 M-UNCACHE-RESP-MATCH） | planned |
| M-UNCACHE-ERROR-HOLD | 响应 error/nderr=1 | 错误结果域独立于干净完成 | 正确：错误随身份保持；错误：吞掉错误或串到别项 | 待实现（计划单元 M-UNCACHE-ERROR-HOLD） | planned |
| M-UNCACHE-BYPASS-ISOLATION | 3 路 bypass 匹配/不匹配同拍 | 多路隔离域 | 正确：仅匹配路返回且不串单；错误：返回他人数据 | 待实现（计划单元 M-UNCACHE-BYPASS-ISOLATION） | planned |
| M-TOP-LDIN-DIST | 同拍共享 ldin 且 cause_0 取 0/1 | 分发与过滤规则交叉 | 正确：按条件分发且不重复义务；错误：无条件送 Uncache 或漏送 | 待实现（计划单元 M-TOP-LDIN-DIST） | planned |
| M-TOP-FULL-WAKE-EQUIV | RAR/RAW full→Replay、Uncache wake→Replay | 内部连线等价性 | 正确等价性质需独立合同；当前无判据 | 待合同后实现（计划单元 M-TOP-FULL-WAKE-EQUIV） | gap |
| M-PDOMAIN-CAPACITY | 依赖缺失 lqFull/ready 的反压/容量场景 | 缺端口与合法域 | 无独立接口合同，不得以端口现状补零 | 无法实现，待合同（计划单元 M-PDOMAIN-CAPACITY） | gap |
| M-CR-RESET-ASYNCH | 规范最短脉冲 reset，覆盖混合同步/异步块 | 复位生效沿与初态边界 | 无独立复位合同，清空现象不构成正确性依据 | 待合同后实现（计划单元 M-CR-RESET-ASYNCH） | gap |

### 2.3 大空间定向/抽样理由

- 非 2 的幂容量回绕（VLQ 120、RAR 96、RAW 56、Replay 36=3×12、Uncache 16、SQ 64、ROB 256）：随机样本几乎不会命中边界，故在各 FC 用定向序列构造 119→0 / 95→0 / 55→0 / 35→0 等回绕与首尾槽位复用；只在独立映射合同确认后比较精确 flag/value，当前仅保留守恒不变式或 gap。
- 8 路 enq 组合：定向覆盖单路、8 路同拍、部分有效、相邻与离散 lqIdx、缺口补齐；不枚举全部 payload 笛卡尔积，理由是可区分错误集中在接受集合与连续前缀关系。
- 地址/字节范围（RAW）：定向覆盖地址重叠与不重叠、mask 逐字节边界、未就绪、已退休、年龄前后、wline/同拍多查询；地址全空间只按独立地址/字节/年龄模型在抽样分层时另行定义（本阶段未启用随机）。
- Uncache 16 项与总线组合：定向构造接近/达到容量边界、乱序/迟到响应、错误/nderr、bypass 匹配/不匹配、NC 与 MMIO 属性；不取全部 cmd×id×data 组合。
- Replay hint/wakeup/feedback：定向构造相关与无关提示、背压多拍、反馈后复用；cause 编码与合法 hint 域未确认，非法探针不当作合法反例。
- 所有“上界窗口”记为 W-BOUND：具体周期值须由已确认接口合同给出；当前不得把超时上界当作允许迟到的依据。

### 2.4 场景明细要点

各场景的完整 stimulus / expected / oracle / completion / status 字段见文末 YAML。对每个场景：stimulus 只写真实 DUT 端口事务与合法前态；observation 落在 clock 上升沿真实输出/握手拍；expected 来自独立输入账本或独立模型，不读取 DUT 内部状态；completion 要求逐身份结清并在 W-BOUND 内无额外输出。未确认的接口/复位/编码条件保留为矩阵 gap，不扩大非法激励。

事务接口相位与检查拍约定：

| 接口/信号 | 类型 | 采样/生效约定 |
|---|---|---|
| `io_enq_req_0..7_valid` + payload | 单周期输入事件（无 ready 反压） | clock 上升沿采样；合法生产者条件待 OBS-CAPACITY-READY 合同 |
| `io_lqDeq_valid`/`io_lqDeq_bits` | 寄存器输出，单周期报告（无 ready） | clock 上升沿按有效拍消费；在连续前缀推进拍比较 |
| `io_lqDeqPtr_flag/value`、`io_lqRecoverStall` | 输出电平（保持） | 每个上升沿采样其状态并跨拍比较 |
| `io_lqRedirect_valid` + payload | 寄存器输出，单周期事件 | clock 上升沿按有效拍采样并核对取消前后窗口 |
| `io_ldu_rarNukeQuery_*_req_valid`/`req_ready` | 输入 valid + 输出 ready 握手 | clock 上升沿 `req_valid && req_ready` 记接受，`resp_valid` 拍对账 |
| `io_ldu_rarNukeQuery_*_resp_valid`/`resp_bits_nuke` | 输出寄存器事件 | 在 `resp_valid=1` 拍按请求身份比较 nuke 结论 |
| `io_ldu_rawNukeQuery_*_req_valid`/`req_ready` | 输入 valid + 输出 ready 握手 | clock 上升沿 `req_valid && req_ready` 记接受 |
| `io_nuke_rollback_0..1_valid` + payload | 输出单周期事件 | 在 valid 拍按身份比较；禁止无冲突拍出现 |
| `io_mdpTrain_valid` + payload | 输出事件（源码中为组合选择，采样于上升沿） | 在 valid 拍按独立账本比较身份与拍序窗口 |
| `io_replay_0..2_valid`/`ready` + payload | 输出 valid + 输入 ready 握手 | 上升沿 `valid && ready` 记输出；`ready=0` 时 valid/payload 保持 |
| `io_lrqAlloc_0..2_valid` + payload | 输入单周期分配事件（无 ready） | 上升沿采样并更新分配账本；`io_lrqAllocIndex_*`/`io_lrqCreditUpdate_*` 为输出 |
| `io_uncache_req_valid`/`ready` | 输出 valid + 输入 ready 握手 | 上升沿 `valid && ready` 记请求接受；`ready=0` 时 valid 保持（状态驱动） |
| `io_uncache_idResp_valid`、`io_uncache_resp_valid`（输入） | 外部总线输入事件 | 上升沿采样；DUT 无 ready 回送，生产者合法时序待合同 |
| `io_bypass_*_s0Req_valid` → `s1Resp_valid` → `s2Resp_valid` | 级联阶段响应 | 按真实阶段拍比较 paddr/data/error；精确实拍对齐待合同 |
| `io_exceptionInfo_valid`、`io_nack_rollback_0_valid` | 输出事件 | 有效拍按身份比较；仅适用条件产生 |
| `io_rob_mmioBusy` | 输出电平 | 跨拍电平比较占用/释放边界 |
| `io_replayAllocate`、`io_specialMode` | 输出标志/电平板 | 按合同条件核对置位/清除边界 |
| `io_perf_0..26_value` | 输出寄存器统计（两级打拍） | 仅诊断快照，不构成功能 oracle（OBS-PERF-STAT） |
| `clock`、`reset` | 全局时序/复位输入 | clock 上升沿基准；reset 生效沿、初态与优先级待 OBS-RESET-STATE 合同 |

## 3. 独立 Oracle 与观察精度（independent-oracle）

### 3.1 Oracle 来源表

| 依据/来源 | 版本/条款 | 适用范围 | 抽象层级与粒度 | 状态 |
|---|---|---|---|---|
| `docs/spec/design/LoadQueue.md`（本轮整理） | 无独立版本 | 9 条 FC/CK 的候选定义 | 行为级候选要求 | 非独立，不提升为 confirmed |
| 生成 RTL `LoadQueue/LoadQueue.sv` 与子块 | SHA-256 `a8f6babd...` | 端口形状、容量、内部读写者 | 实现刻画（characterization） | 仅用于理解接口，不作为独立 oracle |
| `LoadQueue/design__load-queue.md`、`verification__plan.md`、`LoadQueue.scala` | 与当前 RTL 版本冲突（Replay 120/40 与 36/12；端口 622/266 与 630/268） | 背景线索 | 不适用 | 不采用 |
| 独立输入 enq/lqIdx 账本 | 测试端在真实输入端口记录 | VLQ 完成前缀、回绕守恒、Replay/Uncache 身份 | 事务身份/顺序级 | planned（输入侧独立） |
| 独立记录/查询/释放模型 | paddr/lqIdx/robIdx/前态历史 | RAR nuke 与回收 | 逐记录/逐查询 | 记录条件与编码 inferred |
| 独立地址/字节/年龄/SQ 就绪模型 | paddr 48b、mask 逐字节、sqIdx、年龄 | RAW 冲突、rollback、mdpTrain | 逐字节/逐身份 | inferred |
| 独立生命週期账本 | 分配→选择→输出→反馈释放 | Replay 槽位、背压、credit、flags | 逐项身份/资源状态 | inferred（cause/反馈编码待确认） |
| 独立 uncache/id 事务账本 | robIdx/lqIdx/req id/mid/sid/resp id | Uncache 请求/响应/bypass/错误 | 逐事务/逐 id | id 映射 inferred（OBS-UNCACHE-ID） |
| 独立新事务账本 + 候选复位/时钟合同 | `LoadQueue.sv:47-48` 等 | Clock/reset 后可观察新事务 | 逐事务 | inferred；精确复位初态 open 子项 |

### 3.2 身份与粒度映射

- 架构身份：`robIdx`（flag+8b value+isFormer）、`lqIdx`（flag+7b value）、`sqIdx`（6b）；身份由输入侧建立，不从输出标签反推。
- 资源槽位与逻辑身份分离：VLQ 120、RAR 96、RAW 56、Replay 36（3 bank×12）、Uncache 16、SQ 64、ROB 256；槽位号不能代替逻辑身份，回绕映射待合同。
- 粒度：RAW/地址重叠按 `paddr`[47:0] 与 16-bit mask 逐字节核对，不用整地址范围替代；Uncache 数据 64b、bypass s2Resp data 128b、错误位 error/nderr 独立保留；Replay 身份含 `mshrId`(4b)、`replayQueueIdx`(6b) 等，逐字段比较。
- 单位：周期以 clock 上升沿计；`io_lqDeq_bits` 为 4-bit 前缀推进计数；`lrqCreditUpdate.returned` 为 2-bit；不把端口宽度直接当作合法范围。

### 3.3 代表性错误算法与正负对照

| 目标 FC | 代表性错误算法 | 能区分的合法样本/对照 | 正负控制位置 |
|---|---|---|---|
| FC-VLQ-ALLOC | 把每个 lqIdx 当作独立完成，忽略连续前缀 | S-VLQ-CONTIG 在缺口存在时报告 lqIdx=3 | 同驱动器切换正确/错误模型（计划单元 M-VLQ-CONTIG-STALL） |
| FC-RAR | 忽略 release 或仅按 paddr 忽略身份/年龄，导致过度命中 | S-RAR-RELEASE-RECLAIM 释放后旧身份查询与未释放对照 | 计划单元 M-RAR-RELEASED-NOHIT / M-RAR-MISS-NONUKE |
| FC-RAW | 忽略 mask 逐字节或忽略就绪位图/已退休屏蔽 | S-RAW-NONCONFLICT / S-RAW-UNREADY 对照 | 计划单元 M-RAW-NOCONFLICT-NOROLLBACK / M-RAW-UNREADY-NOFALSE |
| FC-REPLAY | 背压时丢弃/替换项，或输出即释放而非反馈后释放 | S-REPLAY-BACKPRESSURE / S-REPLAY-FEEDBACK-RELEASE | 计划单元 M-REPLAY-BACKPRESSURE-HOLD / M-REPLAY-RELEASE-ONCE |
| FC-UNCACHE | 响应按任意/最早 id 匹配（串单），或首响后丢错误位 | S-UNCACHE-ERROR / S-UNCACHE-LATE-ORDER | 计划单元 M-UNCACHE-ERROR-HOLD / M-UNCACHE-OOO-RESP |
| FC-TOP-GLUE | 共享 ldin 无条件送 Uncache，或重复建立义务 | S-TOP-SHARED-LDIN 在 cause_0=0/1 对照 | 计划单元 M-TOP-LDIN-FILTER / M-TOP-LDIN-DIST |
| FC-CLOCK-RESET | 假定复位清空即正确/仅同步复位模型 | 空闲与在途复位后新事务对照 | 计划单元 M-CR-RESET-IDLE-NEW / M-CR-RESET-INFLIGHT-NEW（初态仍 gap） |

正负对照与错误模型变体在后续实现阶段按同一驱动器/比较器路径实现并运行；本阶段未执行，不宣称已拒绝错误算法。

### 3.4 未决 oracle/观察缺口（对应设计规格 2.2 OBS-*）

| OBS ID | 缺口 | 本规格承接矩阵单元 | 关闭条件 |
|---|---|---|---|
| OBS-CAPACITY-READY | 顶层缺 lqFull/lq_rep_full/lqEmpty/rarValidCount/ready/canAccept 等 | M-PDOMAIN-CAPACITY、M-UNCACHE-CAP-FULL | 独立接口合同确认缺失原因/承接层或补充导出后重启 inspect |
| OBS-ENQ-NUM-LSELEM | numLsElem 单位/上限/完成规则未确认 | M-VLQ-NUMLSELEM-MULTI/BOUND、M-PDOMAIN-ENQ-DOMAIN | 独立合同定义编码、上限与完成粒度 |
| OBS-LQIDX-WRAP | 非 2 的幂回绕 flag/value 与物理槽映射未确认 | M-VLQ-WRAP-MAP、M-RAR-WRAP-MAP、M-RAW-WRAP-MAP、M-REPLAY-BANK-MAP | 独立合同定义指针/flag 回绕与槽位映射 |
| OBS-UNCACHE-ID | req id(7b)/resp id(4b)/mid(7b)/sid(4b) 关联未证明 | M-UNCACHE-ID-MAP、M-PDOMAIN-UNEXPORTED | 总线协议合同定义 id 分配与回填映射 |
| OBS-EXCEPTION-VEC | 顶层只导出异常向量子集；未导出位未证明 | M-UNCACHE-EXC-VEC-GAP、M-PDOMAIN-UNEXPORTED | 消费者合同证明缺失位由上层承接或补充导出 |
| OBS-PERF-STAT | perf 仅统计，非功能 oracle | M-TOP-PERF-NOT-ORACLE（na）、M-PDOMAIN-PERF（na） | 独立性能合同确认索引与脉冲语义后才可作附加检查 |
| OBS-RESET-STATE | reset 生效沿、初态、与 redirect 优先级未确认（混合异步/无复位寄存器） | M-CR-RESET-IDLE-STATE、M-CR-RESET-INFLIGHT-TERM/ASYNCH、M-CR-PRIORITY、M-REDIR-CANCEL | 独立复位/取消合同 + 定向复位前后真实 DUT 比较 |

内部 full/wake 连线等价性（`RAR/RAW full→Replay`、`Uncache wake→Replay`）无独立可观察等价合同，保留于 M-TOP-FULL-WAKE-EQUIV（gap），不以内部信号或 perf 计数替代功能判据。

## 4. 退出与残余

- 本阶段退出条件：9 条 FC 均有场景与矩阵处置、9 个 CK 均被矩阵引用、每行状态为 `planned`/`gap`/`na` 且非 planned 行有 reason；实际 PASS/FAIL 留给后续执行阶段。
- 当前未运行任何 DUT 仿真：所有 `planned` 仅为待执行单元，所有 `gap`/`na` 明确缺合同或出域。
- 7 条 inferred FC 与 2 条 open FC 均须补充并登记独立设计要求/接口合同（以及版本标识 `Parameters.scala`/`manifest/baseline.json`/commit），重启任务后重新 inspect 核对；在此之前报告只能如实披露覆盖/结果范围，不声称硬件通过。
- 后续执行阶段需把每个 `planned` 单元绑定到 `@pytest.mark.scenario` 用例与 `ut_check(<matrix id>, expected, actual)`，运行后把 run/nodeid 写入 `docs/reviews/`；执行失败保留 FAIL 并归因，不删减本矩阵的合法行为或缺口。

```yaml
kind: verification
dut: LoadQueue
behavior_matrix:
- id: M-VLQ-SINGLE-COMPLETE
  scenario: S-VLQ-SINGLE
  checkpoint: CK-VLQ-ALLOC
  outcome: 单笔合法 enq 完成恰好一次且前缀/指针与独立账本一致
  status: planned
- id: M-VLQ-SINGLE-NO-GHOST
  scenario: S-VLQ-SINGLE
  checkpoint: CK-VLQ-ALLOC
  outcome: 未驱动/未接受路在完成与边界窗口内不产生幽灵完成
  status: planned
- id: M-VLQ-MULTI8-ALL
  scenario: S-VLQ-MULTI8
  checkpoint: CK-VLQ-ALLOC
  outcome: 8 路同拍 enq 全部建立并按 lqIdx 顺序各完成一次
  status: planned
- id: M-VLQ-MULTI8-SUBSET
  scenario: S-VLQ-MULTI8
  checkpoint: CK-VLQ-ALLOC
  outcome: 部分 valid 拍中仅有效路被计入，无效路无完成
  status: planned
- id: M-VLQ-CONTIG-STALL
  scenario: S-VLQ-CONTIG
  checkpoint: CK-VLQ-ALLOC
  outcome: 缺口存在时连续完成前缀不越过缺口
  status: planned
- id: M-VLQ-CONTIG-ADVANCE
  scenario: S-VLQ-CONTIG
  checkpoint: CK-VLQ-ALLOC
  outcome: 补齐缺口后前缀顺序推进且各身份恰好一次
  status: planned
- id: M-VLQ-NUMLSELEM-MULTI
  scenario: S-VLQ-NUMLSELEM
  checkpoint: CK-VLQ-ALLOC
  outcome: numLsElem>1 的多元素分配与完成规则
  status: gap
  reason: OBS-ENQ-NUM-LSELEM：numLsElem>1 的多元素分配与完成规则无独立 oracle，需独立接口合同
- id: M-VLQ-NUMLSELEM-BOUND
  scenario: S-VLQ-NUMLSELEM
  checkpoint: CK-VLQ-ALLOC
  outcome: numLsElem 合法上限/边界值行为
  status: gap
  reason: OBS-ENQ-NUM-LSELEM：numLsElem 合法上限/边界值未确认，不能扩大激励
- id: M-VLQ-WRAP-CONSERVE
  scenario: S-VLQ-WRAP120
  checkpoint: CK-VLQ-ALLOC
  outcome: 跨 120 项回绕时身份计数守恒且无重复/幽灵完成
  status: planned
- id: M-VLQ-WRAP-MAP
  scenario: S-VLQ-WRAP-MAP
  checkpoint: CK-VLQ-ALLOC
  outcome: 119→0 的 flag/value 回绕映射与物理槽区分
  status: gap
  reason: OBS-LQIDX-WRAP：119→0 的 flag/value 回绕映射无独立合同，需独立接口合同确认后再比较
- id: M-REDIR-CANCEL
  scenario: S-REDIR-INFLIGHT
  checkpoint: CK-REDIR
  outcome: 在途事务被 redirect 取消且终态符合合同
  status: gap
  reason: FC-REDIR open：redirect 生效沿与在途事务终态未确认，需独立复位/取消合同
- id: M-REDIR-RECOVER-NEW
  scenario: S-REDIR-RECOVER-NEW
  checkpoint: CK-REDIR
  outcome: 多拍恢复后新身份事务独立完成不继承旧状态
  status: gap
  reason: 多拍恢复拍数与终止状态未确认，旧/新身份隔离无独立判据
- id: M-REDIR-NO-STALE
  scenario: S-REDIR-STALE-SUPPRESS
  checkpoint: CK-REDIR
  outcome: 取消边界后旧身份在有限窗口内零次输出
  status: gap
  reason: 旧输出抑制规则与观察窗口未确认，不得以输出变空作为正确性依据
- id: M-RAR-HIT-NUKE
  scenario: S-RAR-RECORD-QUERY-HIT
  checkpoint: CK-RAR
  outcome: 命中活动记录时 resp_valid=1 且 resp_bits_nuke=1
  status: planned
- id: M-RAR-MISS-NONUKE
  scenario: S-RAR-RECORD-QUERY-HIT
  checkpoint: CK-RAR
  outcome: 无关/无记录查询不误报 nuke（resp_bits_nuke=0）
  status: planned
- id: M-RAR-RELEASED-NOHIT
  scenario: S-RAR-RELEASE-RECLAIM
  checkpoint: CK-RAR
  outcome: 合法 release 后旧身份不再命中
  status: planned
- id: M-RAR-KEEP-UNRELEASED
  scenario: S-RAR-RELEASE-RECLAIM
  checkpoint: CK-RAR
  outcome: 释放某一记录不影响其他活动记录
  status: planned
- id: M-RAR-RELEASE-WINDOW
  scenario: S-RAR-RELEASE-WINDOW
  checkpoint: CK-RAR
  outcome: release/ldWbPtr 合法生产窗口与回收时机
  status: gap
  reason: RAR release/ldWbPtr 合法生产窗口与回写时机未确认，需独立 RAR 合同
- id: M-RAR-3WAY-ISOLATION
  scenario: S-RAR-MULTIQUERY
  checkpoint: CK-RAR
  outcome: 同拍 3 路查询各自响应独立且不串路
  status: planned
- id: M-RAR-WRAP-NO-STALE
  scenario: S-RAR-WRAP96
  checkpoint: CK-RAR
  outcome: 跨 96 项回绕后已释放身份不被误命中
  status: planned
- id: M-RAR-WRAP-MAP
  scenario: S-RAR-WRAP-MAP
  checkpoint: CK-RAR
  outcome: 96 项槽位/flag 回绕映射
  status: gap
  reason: OBS-LQIDX-WRAP：96 项槽位/flag 回绕映射无独立合同，需独立接口合同确认
- id: M-RAW-CONFLICT-ROLLBACK
  scenario: S-RAW-CONFLICT-ROLLBACK
  checkpoint: CK-RAW
  outcome: 地址/字节重叠且资格满足时产生身份一致的 io_nuke_rollback_*
  status: planned
- id: M-RAW-CONFLICT-MDPTRAIN
  scenario: S-RAW-CONFLICT-ROLLBACK
  checkpoint: CK-RAW
  outcome: 适用冲突产生可观察 io_mdpTrain_valid 且身份一致
  status: planned
- id: M-RAW-NOCONFLICT-NOROLLBACK
  scenario: S-RAW-NONCONFLICT
  checkpoint: CK-RAW
  outcome: 无冲突/无关/已退休 store 不误报 rollback 或 mdpTrain
  status: planned
- id: M-RAW-UNREADY-NOFALSE
  scenario: S-RAW-UNREADY
  checkpoint: CK-RAW
  outcome: 未就绪地址不误报 rollback 或 mdpTrain
  status: planned
- id: M-RAW-WRAP-CONSISTENT
  scenario: S-RAW-WRAP56
  checkpoint: CK-RAW
  outcome: 跨 56 项回绕后冲突判定与 rollback 身份一致
  status: planned
- id: M-RAW-WRAP-MAP
  scenario: S-RAW-WRAP-MAP
  checkpoint: CK-RAW
  outcome: 56 项槽位/flag 回绕映射
  status: gap
  reason: OBS-LQIDX-WRAP：56 项槽位/flag 回绕映射无独立合同，需独立接口合同确认
- id: M-REPLAY-ALLOC-INDEX
  scenario: S-REPLAY-ALLOC-EMIT
  checkpoint: CK-REPLAY
  outcome: 合法分配得到与独立账本一致的 lrqAllocIndex/credit 状态
  status: planned
- id: M-REPLAY-OUTPUT-IDENTITY
  scenario: S-REPLAY-ALLOC-EMIT
  checkpoint: CK-REPLAY
  outcome: replay 握手拍 payload 身份与账本一致
  status: planned
- id: M-REPLAY-ALLOCATE-SPECIAL
  scenario: S-REPLAY-ALLOC-EMIT
  checkpoint: CK-REPLAY
  outcome: io_replayAllocate 与 io_specialMode 仅在适用条件置位
  status: planned
- id: M-REPLAY-BACKPRESSURE-HOLD
  scenario: S-REPLAY-BACKPRESSURE
  checkpoint: CK-REPLAY
  outcome: 背压期间 valid/身份保持且释放后恰好一次握手
  status: planned
- id: M-REPLAY-RELEASE-ONCE
  scenario: S-REPLAY-FEEDBACK-RELEASE
  checkpoint: CK-REPLAY
  outcome: 合法反馈后该项恰好释放一次且可复用
  status: planned
- id: M-REPLAY-NO-EARLY-RELEASE
  scenario: S-REPLAY-FEEDBACK-RELEASE
  checkpoint: CK-REPLAY
  outcome: 未收到合法反馈前不重复释放或错误完成
  status: planned
- id: M-REPLAY-FEEDBACK-ENCODE
  scenario: S-REPLAY-FEEDBACK-ENCODE
  checkpoint: CK-REPLAY
  outcome: cause/need_rep/credit returned 合法反馈编码
  status: gap
  reason: cause/need_rep/credit returned 的合法反馈编码未确认，需独立 Replay 合同
- id: M-REPLAY-HINT-EFFECT
  scenario: S-REPLAY-HINT-WAKEUP
  checkpoint: CK-REPLAY
  outcome: 相关 hint/wakeup 按账本影响选择且无关项不变
  status: planned
- id: M-REPLAY-HINT-ILLEGAL-GUARD
  scenario: S-REPLAY-HINT-ILLEGAL-GUARD
  checkpoint: CK-REPLAY
  outcome: hint/wakeup 生产者合法域与无效值处置
  status: gap
  reason: hint/wakeup 生产者合法域与无效值处置未确认，不能构造非法探针当作反例
- id: M-REPLAY-WRAP-CONSERVE
  scenario: S-REPLAY-WRAP36
  checkpoint: CK-REPLAY
  outcome: 跨 36 项回绕无重复分配/释放
  status: planned
- id: M-REPLAY-BANK-MAP
  scenario: S-REPLAY-BANK-MAP
  checkpoint: CK-REPLAY
  outcome: 3 bank×12 槽位/年龄选择映射与 specialMode 边界
  status: gap
  reason: 3 bank×12 槽位/年龄选择映射与 specialMode 边界未确认，需独立 Replay 合同
- id: M-UNCACHE-REQ-FIELDS
  scenario: S-UNCACHE-REQ-RESP
  checkpoint: CK-UNCACHE
  outcome: io_uncache_req_* 握手字段与独立请求账本一致
  status: planned
- id: M-UNCACHE-RESP-MATCH
  scenario: S-UNCACHE-REQ-RESP
  checkpoint: CK-UNCACHE
  outcome: idResp/resp 按 id 匹配正确事务且数据/错误不串单
  status: planned
- id: M-UNCACHE-MMIOBUSY
  scenario: S-UNCACHE-REQ-RESP
  checkpoint: CK-UNCACHE
  outcome: io_rob_mmioBusy 电平在占用/释放边界反映正确状态
  status: planned
- id: M-UNCACHE-ID-MAP
  scenario: S-UNCACHE-ID-MAP
  checkpoint: CK-UNCACHE
  outcome: req id/mid/sid/resp id 关联映射
  status: gap
  reason: OBS-UNCACHE-ID：req id/mid/sid/resp id 映射无独立合同，需总线协议合同
- id: M-UNCACHE-ERROR-HOLD
  scenario: S-UNCACHE-ERROR
  checkpoint: CK-UNCACHE
  outcome: error/nderr 随原身份保持且不串单
  status: planned
- id: M-UNCACHE-EXCEPTION
  scenario: S-UNCACHE-ERROR
  checkpoint: CK-UNCACHE
  outcome: io_exceptionInfo_* 仅在适用条件产生且身份一致
  status: planned
- id: M-UNCACHE-NACK-ROLLBACK
  scenario: S-UNCACHE-ERROR
  checkpoint: CK-UNCACHE
  outcome: io_nack_rollback_0_* 仅在适用条件产生且身份一致
  status: planned
- id: M-UNCACHE-EXC-VEC-GAP
  scenario: S-UNCACHE-EXC-VEC-GAP
  checkpoint: CK-UNCACHE
  outcome: 未导出异常位与消费者裁剪边界
  status: gap
  reason: OBS-EXCEPTION-VEC：未导出异常位与消费者裁剪边界未确认，需消费者合同
- id: M-UNCACHE-BYPASS-MATCH
  scenario: S-UNCACHE-BYPASS
  checkpoint: CK-UNCACHE
  outcome: 匹配 lqIdx/Replay 类型的 bypass 返回正确 paddr/data/error
  status: planned
- id: M-UNCACHE-BYPASS-ISOLATION
  scenario: S-UNCACHE-BYPASS
  checkpoint: CK-UNCACHE
  outcome: 不匹配或多路同拍时不串单
  status: planned
- id: M-UNCACHE-CAP16-CONSERVE
  scenario: S-UNCACHE-CAPACITY16
  checkpoint: CK-UNCACHE
  outcome: 接近/达到 16 项时无覆盖且释放后可复用
  status: planned
- id: M-UNCACHE-CAP-FULL
  scenario: S-UNCACHE-CAP-FULL
  checkpoint: CK-UNCACHE
  outcome: 满/容量不足条件的合法生产者域与公开响应
  status: gap
  reason: OBS-CAPACITY-READY：满/容量不足条件的合法生产者域与公开响应未确认
- id: M-UNCACHE-OOO-RESP
  scenario: S-UNCACHE-LATE-ORDER
  checkpoint: CK-UNCACHE
  outcome: 乱序/迟到响应按 id 正确归属
  status: planned
- id: M-UNCACHE-LATE-ORDER-GAP
  scenario: S-UNCACHE-LATE-ORDER-GAP
  checkpoint: CK-UNCACHE
  outcome: 外部总线乱序/迟到合法窗口
  status: gap
  reason: 外部总线乱序/迟到合法窗口未确认，需总线协议合同
- id: M-TOP-LDIN-DIST
  scenario: S-TOP-SHARED-LDIN
  checkpoint: CK-TOP-GLUE
  outcome: 共享 ldin 按条件分发且不重复建立义务
  status: planned
- id: M-TOP-LDIN-FILTER
  scenario: S-TOP-SHARED-LDIN
  checkpoint: CK-TOP-GLUE
  outcome: 仅 valid&rep_info_cause_0 进入 uncache 请求路径
  status: planned
- id: M-TOP-CONCURRENT-NO-DUP
  scenario: S-TOP-CONCURRENT
  checkpoint: CK-TOP-GLUE
  outcome: 并发子块事务无重复/丢失/跨块串单
  status: planned
- id: M-TOP-FULL-WAKE-EQUIV
  scenario: S-TOP-FULL-WAKE-EQUIV
  checkpoint: CK-TOP-GLUE
  outcome: RAR/RAW full→Replay 与 Uncache wake→Replay 内部连线等价性
  status: gap
  reason: RAR/RAW full→Replay 与 Uncache wake→Replay 内部连线等价性质无独立合同，需顶层组合合同
- id: M-TOP-PERF-NOT-ORACLE
  scenario: S-TOP-CONCURRENT
  checkpoint: CK-TOP-GLUE
  outcome: io_perf 统计仅诊断不作功能判据
  status: na
  reason: io_perf_0..26_value 仅统计诊断，不承担功能判据（OBS-PERF-STAT），由上层性能统计承接
- id: M-TOP-REDIR-CROSS
  scenario: S-TOP-REDIR-CROSS
  checkpoint: CK-TOP-GLUE
  outcome: 跨块取消后无残留且新事务独立完成
  status: gap
  reason: FC-REDIR/FC-CLOCK-RESET 取消/复位合同未确认，跨块取消残留无独立判据
- id: M-PDOMAIN-CAPACITY
  scenario: S-PDOMAIN-CAPACITY
  checkpoint: CK-PROTOCOL-DOMAIN
  outcome: 缺失容量/ready 端口对应的合法生产者域与承接
  status: gap
  reason: FC-PROTOCOL-DOMAIN open：OBS-CAPACITY-READY 缺失端口合法域名与承接层未确认
- id: M-PDOMAIN-ENQ-DOMAIN
  scenario: S-PDOMAIN-ENQ-DOMAIN
  checkpoint: CK-PROTOCOL-DOMAIN
  outcome: numLsElem/lqIdx 回绕合法生产者域
  status: gap
  reason: FC-PROTOCOL-DOMAIN open：OBS-ENQ-NUM-LSELEM/OBS-LQIDX-WRAP 合法生产者域未确认
- id: M-PDOMAIN-UNEXPORTED
  scenario: S-PDOMAIN-ENQ-DOMAIN
  checkpoint: CK-PROTOCOL-DOMAIN
  outcome: 未导出异常位/uncache id/复位初态观察范围
  status: gap
  reason: OBS-EXCEPTION-VEC/OBS-UNCACHE-ID/OBS-RESET-STATE 未导出观察范围无独立合同
- id: M-PDOMAIN-PERF
  scenario: S-PDOMAIN-ENQ-DOMAIN
  checkpoint: CK-PROTOCOL-DOMAIN
  outcome: perf 统计不属于功能必验项
  status: na
  reason: OBS-PERF-STAT 仅统计诊断，不属于功能必验项，由上层性能统计承接
- id: M-CR-RESET-IDLE-NEW
  scenario: S-CR-RESET-IDLE
  checkpoint: CK-CLOCK-RESET
  outcome: 空闲复位释放后新身份事务独立正确完成
  status: planned
- id: M-CR-RESET-IDLE-STATE
  scenario: S-CR-RESET-IDLE-STATE
  checkpoint: CK-CLOCK-RESET
  outcome: 复位后精确初态与生效沿
  status: gap
  reason: OBS-RESET-STATE：复位后精确初态与生效沿未确认，需独立复位/时钟合同
- id: M-CR-RESET-INFLIGHT-NEW
  scenario: S-CR-RESET-INFLIGHT
  checkpoint: CK-CLOCK-RESET
  outcome: 在途复位释放后新身份事务独立完成且旧身份有限窗口零次出现
  status: planned
- id: M-CR-RESET-INFLIGHT-TERM
  scenario: S-CR-RESET-INFLIGHT-GAP
  checkpoint: CK-CLOCK-RESET
  outcome: 在途事务复位终态（取消或保留）
  status: gap
  reason: OBS-RESET-STATE：在途事务复位终态（取消/保留）无独立合同
- id: M-CR-RESET-ASYNCH
  scenario: S-CR-RESET-INFLIGHT-GAP
  checkpoint: CK-CLOCK-RESET
  outcome: 混合同步/异步复位块与无复位寄存器初态
  status: gap
  reason: 混合异步复位块与无复位寄存器初态未确认，清空现象不构成正确性依据
- id: M-CR-PRIORITY
  scenario: S-CR-PRIORITY
  checkpoint: CK-CLOCK-RESET
  outcome: reset 与 redirect 同拍/相邻拍优先级
  status: gap
  reason: OBS-RESET-STATE：reset 与 redirect 的优先级未确认
scenarios:
- id: S-VLQ-SINGLE
  requirement: FC-VLQ-ALLOC
  stimulus: 复位释放后由上游在真实端口 io_enq_req_0 送入单笔合法 enq（valid=1，携带 robIdx/lqIdx/numLsElem=1），其余 io_enq_req_1..7 保持 valid=0；该接口无
    ready 反压，发射许可按待确认合法域由外部容量账本约束。从接受拍起在每个 clock 上升沿采样 io_lqDeq_valid/io_lqDeq_bits 与 io_lqDeqPtr_flag/value。
  expected: 该已接受身份在连续完成前缀中恰好出现一次，io_lqDeq_valid 仅在有效完成拍为 1 且 io_lqDeq_bits 的推进量与该笔一致；io_lqDeqPtr 指向下一未完成位置；未驱动路不产生完成。
  oracle: 独立输入 enq 账本（驱动器在 DUT 输入端口记录的身份→lqIdx/robIdx/numLsElem 与接受拍）+ 候选接口合同（inferred）；不读取 DUT 内部状态。
  completion: 该身份完成输出后继续观察至多一个合同上界窗口 W-BOUND，期间无额外 io_lqDeq_valid 或 io_lqRedirect_valid，输入账本结清；未运行。
  status: active
- id: S-VLQ-MULTI8
  requirement: FC-VLQ-ALLOC
  stimulus: 同一 clock 上升沿驱动 io_enq_req_0..7 全部 valid=1，各带互不相同的 robIdx/lqIdx/numLsElem（连续与离散两种 lqIdx 组合）；另设对照拍仅部分路 valid=1。在上升沿采样
    io_lqDeq_* 与 io_lqDeqPtr_*。
  expected: 所有 valid=1 路按各自 lqIdx 建立/占用，连续完成前缀按 lqIdx 顺序各消费一次；valid=0 路对应 lqIdx 不产生完成或指针推进；同拍 8 路无遗漏/重复/覆盖。
  oracle: 独立逐路输入账本（含同拍接受的 8 笔身份与接受拍）+ 候选接口合同（inferred）。
  completion: 全部已接受身份完成或按合同取消后，W-BOUND 内无额外输出；同拍多路与部分有效拍均逐身份结清；未运行。
  status: active
- id: S-VLQ-CONTIG
  requirement: FC-VLQ-ALLOC
  stimulus: 先经 io_enq_req_0..2 分拍或同拍接受 lqIdx=0,1,3（保留 lqIdx=2 缺口），在缺口存在期间持续采样 io_lqDeq_valid/io_lqDeq_bits 与 io_lqDeqPtr_*；随后再送
    lqIdx=2 补齐。
  expected: 缺口期间连续完成前缀停在缺口之前（不越过 2），不报告 lqIdx=3 完成；补齐后前缀一次性推进覆盖 2 与 3，每身份恰好一次。
  oracle: 独立输入账本 + 连续前缀不变式（候选合同 CNT-IF，inferred）；可区分错误算法是把各 lqIdx 当作独立完成。
  completion: 补齐后所有接受身份完成，W-BOUND 内无额外输出；未运行。
  status: active
- id: S-VLQ-NUMLSELEM
  requirement: FC-VLQ-ALLOC
  stimulus: 保持端口字段可区分，分别以 numLsElem=1 与大于 1 的候选边界值在 io_enq_req_0 送入合法形态 enq，并观察 io_lqDeq_* 与 io_lqDeqPtr_*；具体多元素激励待合同确认。
  expected: 待 OBS-ENQ-NUM-LSELEM 合同确认 numLsElem 单位、上限、与 lqIdx 关系及多元素完成规则后才能定义。
  oracle: 尚无独立合同；numLsElem 语义未确认。
  completion: 取得并登记独立接口合同后重新定义场景并运行；当前不声称已验证。
  status: deferred
  reason: OBS-ENQ-NUM-LSELEM 未确认：缺独立接口合同说明 numLsElem 编码、上限与完成粒度
- id: S-VLQ-WRAP120
  requirement: FC-VLQ-ALLOC
  stimulus: 按合法 enq 域定向推进 lqIdx 序列覆盖 120 项容量并跨越 119→0 边界（含 lqIdx flag 翻转），再送入一轮新身份；大空间采用定向边界序列而非全笛卡尔积，理由是非 2 的幂回绕随机难命中。
  expected: 回绕序列中每个已接受身份保持唯一且恰好完成一次（不重复、不丢失），无幽灵完成；精确 119→0 的 flag/value 映射按独立合同核对（当前未确认）。
  oracle: 独立输入账本与身份计数守恒不变式；精确 flag/value 回绕映射待 OBS-LQIDX-WRAP 合同（inferred）。
  completion: 整轮回绕输入账本结清，W-BOUND 内无额外输出；映射部分保持 gap；未运行。
  status: active
- id: S-REDIR-INFLIGHT
  requirement: FC-REDIR
  stimulus: 在存在已接受未完成条目（前态）时，于 io_redirect_valid=1 施加 redirect（携带 level 与 robIdx 字段）；生效沿按待确认合同。
  expected: 待独立复位/取消合同定义受影响事务是否取消及终态。
  oracle: 无独立复位/重定向合同（FC-REDIR open）。
  completion: 合同确认后补做定向复位前后比较并运行；当前不计 PASS。
  status: deferred
  reason: FC-REDIR 为 open；redirect 生效沿与在途事务终态未确认
- id: S-REDIR-RECOVER-NEW
  requirement: FC-REDIR
  stimulus: redirect 撤销后经历多拍恢复（观察 io_lqRedirect_* 与 io_lqRecoverStall），恢复完成后经 io_enq_req_0 送入全新身份 enq。
  expected: 恢复后新身份事务独立完成、不继承旧状态；恢复拍数与终止状态待合同确认。
  oracle: 待独立重定向/恢复合同。
  completion: 合同确认并补定向比较后才能关闭；当前不计 PASS。
  status: deferred
  reason: 多拍恢复拍数与终止状态未确认
- id: S-REDIR-STALE-SUPPRESS
  requirement: FC-REDIR
  stimulus: 在 redirect 时存在尚未在顶层输出消费的旧身份事务，于取消后持续采样顶层公开输出（含 io_lqRedirect_*、io_lqDeq_*）至 W-BOUND。
  expected: 旧身份在取消后有限窗口内零次出现，且不遗留阻塞新事务的挂起状态；规则待合同确认。
  oracle: 待独立复位/取消合同。
  completion: 合同确认后验证旧身份零次出现与新身份结清；当前不计 PASS。
  status: deferred
  reason: 旧输出抑制规则与观察窗口未确认
- id: S-RAR-RECORD-QUERY-HIT
  requirement: FC-RAR
  stimulus: 经 io_ldu_rarNukeQuery_0_req_valid=1 在 req_valid&&req_ready 握手拍送入可区分 paddr/lqIdx/robIdx/dataValid/nc 的合法查询事务以建立记录/查询前态；随后经
    io_ldu_rarNukeQuery_1/2 送入同 paddr 相关身份（命中）与不同 paddr/无关身份（非命中）查询；用 io_release_valid/paddr 与 io_lqDeqPtr_* 跟踪回收窗口；在 resp_valid
    拍采样 resp_bits_nuke。
  expected: 对活动命中记录返回 resp_valid=1 且 resp_bits_nuke=1；对无关联查询返回 resp_valid=1 且 resp_bits_nuke=0；不出现误命中/漏命中。
  oracle: 独立记录/查询/释放历史模型（按 paddr/身份/前态维护）+ 候选 RAR 合同（inferred；记录条件与响应编码待确认）。
  completion: 所有发出查询在有限窗口内收到 resp_valid，响应逐笔对账，W-BOUND 内无额外 resp_valid；未确认记录条件保留 gap；未运行。
  status: active
- id: S-RAR-RELEASE-RECLAIM
  requirement: FC-RAR
  stimulus: 建立活动记录后，按待确认合法窗口在 io_release_valid=1 拍送 io_release_bits_paddr 并推进 io_lqDeqPtr_*（内部 ldWbPtr）；随后以旧 paddr/身份再查询，并并行查询未释放记录。
  expected: 已释放记录在释放后的查询中不再命中旧身份；未释放记录仍按记录状态响应；释放不得清除活动风险记录。
  oracle: 独立记录/释放账本 + 候选 RAR 合同（release 窗口/回收时机 inferred）。
  completion: 释放前后每笔查询逐身份核对，W-BOUND 内无额外响应；合法释放窗口未确认部分留 gap；未运行。
  status: active
- id: S-RAR-MULTIQUERY
  requirement: FC-RAR
  stimulus: 3 路 io_ldu_rarNukeQuery_0..2 同拍以合法 req_valid 组合（各自按 req_valid&&req_ready 握手）发出不同身份与相同 paddr 查询。
  expected: 每路请求按自身握手拍与独立历史独立判定，响应不串路、不丢路。
  oracle: 独立逐路查询账本 + 候选 RAR 合同。
  completion: 3 路响应均在对账窗口结清，W-BOUND 内无额外响应；未运行。
  status: active
- id: S-RAR-WRAP96
  requirement: FC-RAR
  stimulus: 定向构造跨 96 项容量的记录/查询/释放序列并跨越槽位回绕边界；大空间定向选取边界序列（非 2 的幂回绕需定向构造才能在有限周期命中）。
  expected: 回绕前后已释放记录不被误命中且活动记录身份保持；精确槽位/flag 映射待合同。
  oracle: 独立记录/释放账本 + 回绕不变式；精确映射待 OBS-LQIDX-WRAP 合同。
  completion: 回绕序列内查询/释放逐身份结清，W-BOUND 无额外响应；未运行。
  status: active
- id: S-RAW-CONFLICT-ROLLBACK
  requirement: FC-RAW
  stimulus: 经 io_sta_storeAddrIn_0..1 送入合法 store 地址事务（含 paddr/mask/robIdx/ftq 字段），经 io_sq_stAddrReadySqPtr_* 给出 SQ 就绪指针前态；经
    io_ldu_rawNukeQuery_0..2 送入与 store 地址/字节范围重叠且年龄/身份相关的合法 load 查询；在时钟上升沿采样 io_nuke_rollback_0..1_* 与 io_mdpTrain_*。
  expected: 满足合同冲突条件时对应查询命中并产生带一致身份负载的 io_nuke_rollback_* 与适用 io_mdpTrain_valid，字段与独立账本逐项一致，且只在冲突资格满足时产生。
  oracle: 独立地址/字节范围/年龄/SQ 就绪模型 + 候选 RAW 合同（inferred）。
  completion: 查询、rollback 与 mdpTrain 逐身份对账，W-BOUND 内无误报或孤儿脉冲；未运行。
  status: active
- id: S-RAW-NONCONFLICT
  requirement: FC-RAW
  stimulus: 构造地址不重叠、字节 mask 边界不交叠、store 已退休或无关 sqIdx 的合法对照查询，配合合法 io_sta_storeAddrIn_0..1 与 io_sq_stAddrReadySqPtr_* 前态。
  expected: 不产生 io_nuke_rollback_* 或 io_mdpTrain_valid 误报，查询结论按独立模型为无冲突。
  oracle: 独立地址/字节/年龄/SQ 就绪模型 + 候选 RAW 合同。
  completion: 所有对照查询与输出对账，W-BOUND 内无 rollback/mdpTrain 脉冲；未运行。
  status: active
- id: S-RAW-UNREADY
  requirement: FC-RAW
  stimulus: 以 io_sq_stAddrReadySqPtr_* 使目标 store 地址尚未就绪（未满足就绪条件），再发相关与无关查询。
  expected: 未就绪地址不产生误报，按独立就绪模型仅对满足条件的项响应。
  oracle: 独立 SQ 就绪指针模型 + 候选 RAW 合同。
  completion: 查询逐笔对账，W-BOUND 内无因未就绪地址引起的 rollback/mdpTrain；未运行。
  status: active
- id: S-RAW-WRAP56
  requirement: FC-RAW
  stimulus: 定向推进跨 56 项容量的 store/查询序列覆盖回绕边界；大空间采用定向边界序列（非全笛卡尔）。
  expected: 回绕前后冲突判定与 rollback 身份一致，不产生陈旧或 hash 碰撞误报；精确映射待合同。
  oracle: 独立地址/年龄/就绪模型 + 回绕不变式。
  completion: 回绕序列逐身份结清，W-BOUND 无孤儿脉冲；未运行。
  status: active
- id: S-REPLAY-ALLOC-EMIT
  requirement: FC-REPLAY
  stimulus: 在无未结在途项的合法前态，经 io_lrqAlloc_0..2 送入可区分 robIdx/lqIdx 的合法分配请求，并驱动对应 io_ldu_ldin_0..2、io_sta_storeAddrIn、io_std_storeDataIn、io_sq_*
    就绪位图与合法反馈前态；在 io_replay_0..2_ready=1 时于上升沿采样 valid 握手拍 payload 及 io_lrqAllocIndex_*、io_replayAllocate、io_specialMode。
  expected: 分配得到与独立账本一致的 io_lrqAllocIndex_*；选定项经 io_replay_N_valid&&ready 输出，payload 身份字段与独立账本一致；io_replayAllocate 与 io_specialMode
    仅在合同条件成立时置位。
  oracle: 独立 replay 生命周期账本（分配→选择→输出→反馈释放）+ 候选 Replay 合同（cause 编码/选择策略 inferred）。
  completion: 每个分配项经合法反馈恰好释放一次，输出逐笔结清，W-BOUND 内无重复输出；未运行。
  status: active
- id: S-REPLAY-BACKPRESSURE
  requirement: FC-REPLAY
  stimulus: 令 io_replay_N_ready=0 保持多拍后释放（背压多拍），背压期间保持合法请求与输入稳定，观察 io_replay_N_valid/payload。
  expected: 背压期间 io_replay_N_valid 保持有效且 payload 身份不变，释放后恰好握手一次；不丢失或替换在途身份。
  oracle: 独立生命周期账本 + 握手保持不变式（inferred）。
  completion: 背压释放后该项恰好完成一次，W-BOUND 内无重复输出；未运行。
  status: active
- id: S-REPLAY-FEEDBACK-RELEASE
  requirement: FC-REPLAY
  stimulus: 对已输出项按合法反馈接口送入完成/反馈（io_ldu_ldin 的 need_rep/cause_* 与 io_lrqCreditUpdate_returned 等合法组合，具体编码待合同确认），随后复用同槽位。
  expected: 收到合法反馈后该项恰好释放一次并可重用；未收到合法反馈前不得重复释放或错误完成。
  oracle: 独立生命周期账本 + 候选反馈合同（inferred）。
  completion: 所有已输出项反馈后释放一次，W-BOUND 内无额外输出；反馈编码未确认部分留 gap；未运行。
  status: active
- id: S-REPLAY-HINT-WAKEUP
  requirement: FC-REPLAY
  stimulus: 驱动合法 io_l2_hint_0..1、io_tlb_hint_resp_*、io_fast_tlb_hint_*、io_loadWakeup_0..1、io_wakeupToLRQ_0..3 与 io_lrqAllocIndex_*/io_lrqCreditUpdate_*
    组合，分别构造命中提示/唤醒与无关提示/唤醒。
  expected: 相关项按独立账本被选择/唤醒，无关非法提示不改变结论；有效 hint/wakeup 仅按合同条件生效。
  oracle: 独立 hint/wakeup 生产者账本 + 候选合同（hint/wakeup 语义 inferred）。
  completion: 每个相关项最终完成或保持合同状态，无关提示无副作用，W-BOUND 内无额外输出；未运行。
  status: active
- id: S-REPLAY-WRAP36
  requirement: FC-REPLAY
  stimulus: 定向推进 36 项（3 bank×12）分配/释放循环覆盖回绕与多 bank 选择交叉；大空间定向取样，理由是 3 bank×12 非均匀槽位需定向覆盖边界。
  expected: 回绕后分配槽位/credit 与独立账本一致，无重复占用或释放；精确 bank 选择策略待合同。
  oracle: 独立分配/释放账本 + 回绕不变式。
  completion: 循环内每项恰好释放一次，W-BOUND 无额外输出；未运行。
  status: active
- id: S-UNCACHE-REQ-RESP
  requirement: FC-UNCACHE
  stimulus: 经 io_ldu_ldin_0..2 送合法 MMIO/NC 触发（valid=1 且 rep_info_cause_0=1，携带 robIdx/lqIdx/paddr/vaddr/mask/nc/mmio 等），在 io_uncache_req_ready
    合法拍等待并采样 io_uncache_req_valid&&ready 握手；随后经 io_uncache_idResp_valid（mid/sid）与 io_uncache_resp_valid（data/id/error/nderr）回送与请求
    id 对应的合法响应；用 io_bypass_*_s0Req 请求读取并观察 s1Resp/s2Resp。
  expected: io_uncache_req_* 握手字段与独立请求账本一致；idResp/resp 按独立 mid/sid/id 关联匹配，响应数据/错误经适用公开消费者（bypass s2Resp 等）可见且不串单；io_rob_mmioBusy
    在占用/释放边界按合同电平反映。
  oracle: 独立 uncache 事务账本 + 候选总线/id 合同（inferred；OBS-UNCACHE-ID 待确认）。
  completion: 每个已接受 uncache 请求获得对应响应或按合同终止，rob_mmioBusy 归零，W-BOUND 内无额外响应或重发；未运行。
  status: active
- id: S-UNCACHE-ERROR
  requirement: FC-UNCACHE
  stimulus: 在响应中分别置 io_uncache_resp_bits_error=1 与 nderr=1，构造 error/nderr 结果域（独立于干净完成域），并观察后续例外与 rollback 公开输出。
  expected: 错误/nderr 随原事务身份保持且不串单；io_exceptionInfo_* 仅在适用条件产生并与身份一致；io_nack_rollback_0_* 仅在适用条件产生且身份一致。
  oracle: 独立错误事务账本 + 候选异常/取消合同（inferred；OBS-EXCEPTION-VEC 待确认）。
  completion: 错误事务与公开输出逐身份结清，W-BOUND 内无多余异常或 rollback；未运行。
  status: active
- id: S-UNCACHE-BYPASS
  requirement: FC-UNCACHE
  stimulus: 在存在返回数据的 uncache 项时，3 路 io_bypass_0..2_s0Req_valid 分别以匹配/不匹配 lqIdx 与 isNCReplay/isMMIOReplay 组合请求；观察 s1Resp（paddr）与
    s2Resp（data/nderr/derr）。
  expected: 匹配请求按阶段返回对应项 paddr 与 data/错误；不匹配请求不返回他人数据；多路同拍不串单。
  oracle: 独立 uncache/bypass 账本 + 候选合同（inferred）。
  completion: 每个 bypass 请求阶段响应逐身份对账，W-BOUND 内无额外 s1/s2 输出；未运行。
  status: active
- id: S-UNCACHE-CAPACITY16
  requirement: FC-UNCACHE
  stimulus: 在合法生产域内定向填满或接近 16 项缓冲边界并释放后复用；大空间定向覆盖边界与槽位回绕，理由是容量与 cmd/属性组合大，重点边界定向。
  expected: 16 项容量边界内每项身份正确分配/释放且无覆盖；溢出或满条件下的公开响应仅在合同确认条件产生。
  oracle: 独立容量/释放账本 + 候选合同（inferred）；满条件依赖 OBS-CAPACITY-READY。
  completion: 容量序列每项结清，W-BOUND 内无额外响应；满时合法性留 gap；未运行。
  status: active
- id: S-UNCACHE-LATE-ORDER
  requirement: FC-UNCACHE
  stimulus: 多笔在途请求下以乱序或迟到 io_uncache_idResp_valid 与 io_uncache_resp_valid 回送（按独立 id 账本构造合法响应顺序）。
  expected: 每个响应对应正确事务，不被其他在途项消费；等待期间不错误完成或丢失。
  oracle: 独立 id/事务账本 + 候选总线合同（响应乱序合法性 inferred）。
  completion: 全部在途项最终匹配结清，W-BOUND 无额外响应；未运行。
  status: active
- id: S-TOP-SHARED-LDIN
  requirement: FC-TOP-GLUE
  stimulus: 同一拍向 io_ldu_ldin_0..2 送合法 ldin 事务，分别令 rep_info_cause_0=1（MMIO/NC 条件）与 0；同时驱动 VLQ enq 与 Replay 所需合法前态；在 clock 上升沿同拍采样全部顶层公开输出。
  expected: 共享 ldin 同时影响 VLQ/Replay，而仅 valid&cause_0 才进入 Uncache 路径（表现为对应 io_uncache_req 条件）；同一事务不重复建立义务；无关条件不触发 Uncache。
  oracle: 各子块独立账本合并 + 顶层分发规则（候选合同 inferred；内部 full/wake 等价未确认）。
  completion: 全部并发事务按独立合并账本逐身份结清，无重复/丢失/跨块串单，W-BOUND 内无额外输出；未运行。
  status: active
- id: S-TOP-CONCURRENT
  requirement: FC-TOP-GLUE
  stimulus: 在确认合法域内让五个子块并发活动：同拍共享 io_ldu_ldin_0..2、io_ldu_rarNukeQuery_*、io_ldu_rawNukeQuery_*、Replay 分配与 io_replay_*_ready
    背压、Uncache 请求/响应与 bypass、hint/wakeup 与反馈交叉（各子块刺激满足各自合法域，不叠加非法压力；不包含未确认生效沿的 reset/redirect）。
  expected: 每个公开事务仅产生一次正确效果，跨块无串单/重复；io_perf_* 仅作诊断快照，不作 oracle。
  oracle: 各子块独立账本合并 + 顶层接线规则（候选合同 inferred）。
  completion: 并发窗口内全部输入事务逐身份结清，W-BOUND 无额外输出；未运行。
  status: active
- id: S-TOP-REDIR-CROSS
  requirement: FC-TOP-GLUE
  stimulus: 在多个子块同时在途时施加 redirect/reset，观察跨块取消残留与后续新事务。
  expected: 待独立复位/取消合同明确跨块取消终态后才能定义。
  oracle: 无独立复位/取消合同（FC-REDIR/FC-CLOCK-RESET 缺口）。
  completion: 取得并登记权威复位/取消合同后补定向比较与运行；当前不计 PASS。
  status: deferred
  reason: FC-REDIR/FC-CLOCK-RESET 复位/取消合同未确认，跨块取消残留无独立判据
- id: S-PDOMAIN-CAPACITY
  requirement: FC-PROTOCOL-DOMAIN
  stimulus: 依赖顶层缺失的 lqFull、lq_rep_full、lqEmpty、rarValidCount、debugTopDown、ready/canAccept 的合法生产者/消费者场景在合同确认前不得构造或假设。
  expected: 待独立接口合同确认缺失端口承接层与合法发射条件后才能定义。
  oracle: 无独立接口合同（FC-PROTOCOL-DOMAIN open）。
  completion: 取得并登记权威接口合同后补齐定向独立预期与真实比较；当前不计 PASS。
  status: deferred
  reason: FC-PROTOCOL-DOMAIN open；缺权威接口合同与消费者确认（OBS-CAPACITY-READY）
- id: S-PDOMAIN-ENQ-DOMAIN
  requirement: FC-PROTOCOL-DOMAIN
  stimulus: numLsElem/lqIdx 回绕映射、未导出异常位、uncache id 映射与复位初态等合法域边界在合同确认前不扩大激励。
  expected: 待合同确认合法范围与观察承接。
  oracle: 无独立接口合同（OBS-ENQ-NUM-LSELEM、OBS-LQIDX-WRAP、OBS-EXCEPTION-VEC、OBS-UNCACHE-ID、OBS-RESET-STATE）。
  completion: 取得并登记权威合同后补定向预期与比较；当前不计 PASS。
  status: deferred
  reason: 合法生产者/观察域未确认；缺独立接口与消费者合同
- id: S-CR-RESET-IDLE
  requirement: FC-CLOCK-RESET
  stimulus: 空闲（无在途条目）时以 reset=1 施加高有效复位（脉冲长度与释放相位参数化），clock 持续提供上升沿；释放后经 io_enq_req_0 送入全新身份 enq 并观察顶层输出。
  expected: 复位释放后新身份事务独立正确完成、无旧状态残留；精确初态与 reset 生效沿待合同确认。
  oracle: 候选时钟/复位合同（inferred）+ 独立新事务输入账本；精确初态/生效沿待 OBS-RESET-STATE 合同。
  completion: 释放后新事务结清，W-BOUND 内无意外输出；未运行。
  status: active
- id: S-CR-RESET-INFLIGHT
  requirement: FC-CLOCK-RESET
  stimulus: 在存在已接受未完成条目、完成前缀推进中、多拍恢复流水三种前态分别施加 reset（不同脉冲长度与释放相位），释放后送入新身份事务。
  expected: 释放后新身份事务独立正确完成且旧身份在有限窗口内不再出现；在途事务取消/保留终态与混合同步/异步块初态待合同确认。
  oracle: 候选复位/取消合同（inferred）；终态与异步初态无独立判据。
  completion: 释放后新事务结清且旧身份有限窗口内零次出现；合同确认前终态部分不计 PASS；未运行。
  status: active
- id: S-CR-PRIORITY
  requirement: FC-CLOCK-RESET
  stimulus: 同一拍或相邻拍同时出现 reset 与 io_redirect_valid=1，观察二者优先级与输出。
  expected: 待独立复位/取消合同确认优先级。
  oracle: 无独立合同（OBS-RESET-STATE）。
  completion: 取得并确认复位/取消合同后补定向比较；当前不计 PASS。
  status: deferred
  reason: OBS-RESET-STATE：reset 与 redirect 优先级未确认
- id: S-VLQ-WRAP-MAP
  requirement: FC-VLQ-ALLOC
  stimulus: 定向推进 lqIdx 跨越 120 项回绕边界，记录 119→0 前后 flag/value 与物理槽对应。
  expected: 精确 flag/value 回绕映射与物理槽区分按独立接口合同核对。
  oracle: 待 OBS-LQIDX-WRAP 独立接口合同。
  completion: 取得并登记独立合同后补定向真实比较；当前不计 PASS。
  status: deferred
  reason: OBS-LQIDX-WRAP：119→0 的 flag/value 回绕映射无独立合同
- id: S-RAR-RELEASE-WINDOW
  requirement: FC-RAR
  stimulus: 建立活动记录后按待确认合法生产窗口在 io_release_valid 拍送 paddr 并推进 io_lqDeqPtr。
  expected: release/ldWbPtr 合法生产窗口与回收时机按独立 RAR 合同定义。
  oracle: 待独立 RAR 合同。
  completion: 合同确认后补 release 窗口前后逐笔真实比较；当前不计 PASS。
  status: deferred
  reason: RAR release/ldWbPtr 合法生产窗口与回写时机未确认
- id: S-RAR-WRAP-MAP
  requirement: FC-RAR
  stimulus: 定向推进跨 96 项槽位/flag 回绕映射序列。
  expected: 精确 96 项槽位/flag 回绕映射按独立接口合同核对。
  oracle: 待 OBS-LQIDX-WRAP 独立接口合同。
  completion: 取得并登记独立合同后补定向真实比较；当前不计 PASS。
  status: deferred
  reason: OBS-LQIDX-WRAP：96 项槽位/flag 回绕映射无独立合同
- id: S-RAW-WRAP-MAP
  requirement: FC-RAW
  stimulus: 定向推进跨 56 项槽位/flag 回绕映射序列。
  expected: 精确 56 项槽位/flag 回绕映射按独立接口合同核对。
  oracle: 待 OBS-LQIDX-WRAP 独立接口合同。
  completion: 取得并登记独立合同后补定向真实比较；当前不计 PASS。
  status: deferred
  reason: OBS-LQIDX-WRAP：56 项槽位/flag 回绕映射无独立合同
- id: S-REPLAY-FEEDBACK-ENCODE
  requirement: FC-REPLAY
  stimulus: 按待确认 cause/need_rep/credit returned 编码组合驱动合法反馈。
  expected: 合法反馈编码与释放语义按独立 Replay 合同定义。
  oracle: 待独立 Replay 合同。
  completion: 合同确认后补定向反馈编码比较；当前不计 PASS。
  status: deferred
  reason: cause/need_rep/credit returned 的合法反馈编码未确认
- id: S-REPLAY-HINT-ILLEGAL-GUARD
  requirement: FC-REPLAY
  stimulus: 对 hint/wakeup 生产者合法域与无效值处置边界驱动受控组合。
  expected: 合法域与无效值处置按独立合同定义，不能构造非法探针当作反例。
  oracle: 待独立 Replay hint/wakeup 合同。
  completion: 合同确认后补定向合法域比较；当前不计 PASS。
  status: deferred
  reason: hint/wakeup 生产者合法域与无效值处置未确认
- id: S-REPLAY-BANK-MAP
  requirement: FC-REPLAY
  stimulus: 定向覆盖 3 bank×12 槽位/年龄选择映射与 specialMode 边界。
  expected: 槽位/年龄选择映射与 specialMode 边界按独立 Replay 合同核对。
  oracle: 待独立 Replay 合同。
  completion: 合同确认后补定向映射比较；当前不计 PASS。
  status: deferred
  reason: 3 bank×12 槽位/年龄选择映射与 specialMode 边界未确认
- id: S-UNCACHE-ID-MAP
  requirement: FC-UNCACHE
  stimulus: 跨多笔在途请求构造 req id/mid/sid/resp id 关联映射组合。
  expected: id 分配与回填映射按独立总线协议合同核对。
  oracle: 待 OBS-UNCACHE-ID 总线协议合同。
  completion: 合同确认后补定向 id 映射比较；当前不计 PASS。
  status: deferred
  reason: OBS-UNCACHE-ID：req id/mid/sid/resp id 映射无独立合同
- id: S-UNCACHE-EXC-VEC-GAP
  requirement: FC-UNCACHE
  stimulus: 构造异常条件并核对顶层导出异常位子集与未导出位边界。
  expected: 未导出异常位与消费者裁剪边界按消费者合同确认。
  oracle: 待 OBS-EXCEPTION-VEC 消费者合同。
  completion: 合同确认后补异常位完整性比较；当前不计 PASS。
  status: deferred
  reason: OBS-EXCEPTION-VEC：未导出异常位与消费者裁剪边界未确认
- id: S-UNCACHE-CAP-FULL
  requirement: FC-UNCACHE
  stimulus: 接近或达到 16 项容量时按待确认合法生产者域发请求并观察公开响应。
  expected: 满/容量不足条件的合法生产者域与公开响应按独立接口合同定义。
  oracle: 待 OBS-CAPACITY-READY 独立接口合同。
  completion: 合同确认后补满条件定向比较；当前不计 PASS。
  status: deferred
  reason: OBS-CAPACITY-READY：满/容量不足条件的合法生产者域与公开响应未确认
- id: S-UNCACHE-LATE-ORDER-GAP
  requirement: FC-UNCACHE
  stimulus: 按待确认合法窗口构造外部总线乱序/迟到响应序列。
  expected: 乱序/迟到合法窗口按总线协议合同定义。
  oracle: 待独立总线协议合同。
  completion: 合同确认后补乱序/迟到窗口定向比较；当前不计 PASS。
  status: deferred
  reason: 外部总线乱序/迟到合法窗口未确认
- id: S-TOP-FULL-WAKE-EQUIV
  requirement: FC-TOP-GLUE
  stimulus: 在可观察公开事务上构造 RAR/RAW full→Replay 与 Uncache wake→Replay 的内部连线等价性条件。
  expected: 内部连线等价性质按独立顶层组合合同核对。
  oracle: 待独立顶层组合合同。
  completion: 合同确认后补等价性定向比较；当前不计 PASS。
  status: deferred
  reason: RAR/RAW full→Replay 与 Uncache wake→Replay 内部连线等价性质无独立合同
- id: S-CR-RESET-IDLE-STATE
  requirement: FC-CLOCK-RESET
  stimulus: 空闲复位释放后采样精确复位初态与生效沿边界。
  expected: 复位后精确初态与生效沿按独立复位/时钟合同定义。
  oracle: 待 OBS-RESET-STATE 独立复位/时钟合同。
  completion: 合同确认后补精确初态与生效沿定向比较；当前不计 PASS。
  status: deferred
  reason: OBS-RESET-STATE：复位后精确初态与生效沿未确认
- id: S-CR-RESET-INFLIGHT-GAP
  requirement: FC-CLOCK-RESET
  stimulus: 在途复位前后构造终态与混合同步/异步复位块、无复位寄存器初态观察条件。
  expected: 在途事务复位终态（取消或保留）与混合复位块初态按独立合同核对。
  oracle: 待 OBS-RESET-STATE 独立复位/时钟合同。
  completion: 合同确认后补终态与异步初态定向比较；当前不计 PASS。
  status: deferred
  reason: OBS-RESET-STATE：在途事务复位终态（取消/保留）与混合异步块初态无独立合同
```
