
# v_best_offset_prefetch 验证规格

## 范围、基线与状态语义

本文件把 [`v_best_offset_prefetch.md`](../design/v_best_offset_prefetch.md) 的 7 个行为族、19 条功能要求（`FC-*`）和 22 个检查点（`CK-*`）细化为硬件事务级场景、边界与历史、响应结果域、独立判据、完成义务和 `behavior_matrix`。固定对象为香山公开主线 `public-9b0eeb0a5`（提交 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`）在 `DefaultConfig` 下生成的 `l2/v_best_offset_prefetch`，RTL top 为 `VBestOffsetPrefetch`。

`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`，输入盘点仍确认 20 个当前 RTL 文件及其哈希。资料模式没有启动时提供的独立接口、协议或算法合同，因此本文件不把 RTL、端口形状、恢复的 Python 资产、历史报告或本文件自身升级为 `confirmed` 来源。全部功能判据保持 `inferred` 或 `open`，只能作为当前基线的 characterization 规划；缺少独立合同的范围保持显式 `gap`。

`previous_project` 只读资料和本工作区恢复的 `reference_model.py`、`coverage.py`、`env/` 与 `tests/` 用于识别既有实现结构、可执行观察线索和场景迁移锚点，不能从测试反推需求全集，也不能沿用旧 receipt、旧构建包或旧结论。本阶段只维护规格，不执行构建或仿真，不产生硬件 `PASS/FAIL` 结论；`results/` 中旧运行不升级为本轮证据。

结构化状态含义如下：

- 场景 `active` 表示进入后续执行阶段时必须构造并运行该事务族，不代表已经通过。
- 矩阵 `planned` 表示后续须在真实 DUT 观察点以对应矩阵 `id` 比较；expected 仍是 `inferred` characterization。
- 矩阵 `gap` 和场景 `deferred` 表示独立判据、合法域、外部时序或可观察完成条件缺失；`reason` 写明缺项、关闭条件和承接方。
- 矩阵 `out-of-domain` 只用于在缺少合法域合同时诊断协议鲁棒性的探针，不能作为正常功能反例或 DUT 缺陷证据。
- 未执行的场景和矩阵项不得填写 `pass` 或 `fail`；后续真实结果必须绑定同轮构建、精确 nodeid、采样窗口和覆盖证据。

## 硬件事务与采样语义

规划场景只使用顶层端口上的真实生产者和消费者行为。恢复的测试 API 或内部信号名只可作为后续实现线索，不能替代下列端口语义。

| 事务/观察 | 生产者、接收端与有效事件 | 字段与完成语义 | 本层约束 |
| --- | --- | --- | --- |
| 训练接受 | 上游在上升沿前驱动 `io_train_valid` 和 `io_train_bits_tag/set/needT/source/vaddr`；DUT 用 `io_train_ready` 反压 | 仅 `reset=0 && io_train_valid && io_train_ready` 的上升沿接受一次并锁存该拍字段 | `io_train_ready` 当前不反映最近表清扫、延迟队满、`io_enable` 或 `io_fdbkDegree`；聚合 ready 原因不可从端口唯一拆分 |
| 候选门控与路由 | 一次训练接受后的候选进入请求缓冲；接收端分别通过 `io_tlb_req_req_valid` 或 `io_req_valid&&io_req_ready` 暴露最终路径 | `io_enable` 同时约束接受沿与下一拍入口；`io_fdbkDegree` 只在下一拍入口判断非零；学生/教师 offset 在接受沿锁存 | 请求缓冲入口无 ready、接受或丢弃指示，只能由后续 TLB/输出身份账本观察最终结果 |
| TLB 请求 | DUT 在上升沿产生 `io_tlb_req_req_valid=1` 的单拍事件，外部 TLB 在无 ready 下接收 `io_tlb_req_req_bits_vaddr` | 只在该 valid 拍读取 vaddr；同页候选不得产生该事件 | 请求无事务 ID；合法响应延迟、顺序和 outstanding 上限未知 |
| TLB/PMP 响应 | 外部在 DUT 响应输入上送 `paddr_0/pbmt/miss/excp_*`，PMP `load/mmio` 为独立一位输入 | 非 miss 响应用于异常、PMP、MMIO 和 PBMT 过滤；首次 miss 触发一次重放；PMP 没有独立 valid | 只有合同定义的响应窗口可判合法回包；窗口外探针保持 out-of-domain |
| 预取交付 | DUT 驱动 `io_req_valid` 与六字段 payload；下游允许时置 `io_req_ready=1` | 只在 `io_req_valid&&io_req_ready` 的上升沿消费一项并更新仲裁状态；一次完整字段快照属于同一请求身份 | `ready=0` 不消费；eligible 集合不变与背压中新增 eligible 必须分开，后者稳定性合同未确认 |
| 延迟与最近表 | 训练接受写入延迟路径；到期项更新学生覆盖并写最近请求表；教师测试读与其竞争 | 延迟值 0 映射 300，其他按 10 位值倒计数；头项保持至消费者接收；测试读优先于写 | 队列满/丢弃无外部指示；最近表清扫完成也无顶层 ready，必须从后续命中后果间接观察 |
| 异步复位与清扫 | 上游可在任意上升沿之间拉高 `reset` 并在指定相位释放 | 复位立即撤销带复位控制 valid/state；释放后 256 拍推进最近表清扫，`ram_hold` 可跳过当拍写且不重试 | 合法释放相位、早训练窗口和取消后事务终态缺独立合同；`valid=0` 的 payload 不比较 |
| 五组 SRAM/MBIST | 外部通过 `bore`、`bore_1..bore_4` 的 `ack/addr/addr_rd/wdata/wmask/selectedOH/re/we/ram_hold` 送命令；业务侧通过内部访问竞争同一单端口 | `ack=1` 覆盖内部访问；`ram_hold` 当前阻断写但不阻断读；数据由对应顶层 `*_rdata` 返回 | `*_rdata` 没有 valid，精确完成拍无独立合同；并发所有权、地址/掩码裁剪和未用低功耗/array 位不能凭端口存在推定 |

训练字段在一次接受中是一个整体身份；`tag/set/vaddr` 的一致性、动态配置许可和解码合法性未被 DUT 校验，也未被独立资料确认。16 槽请求缓冲的身份由 `(vaddr[49:6], needT, source)` 共同定义，输出再与物理 `tag/set` 和虚拟页号联合对账。SRAM 物理槽号、候选 `ptr`、学生池槽号和有效 offset 是不同层次的身份，不得互相代替。

## 行为族与结果域矩阵

结果域只覆盖 DUT 实际暴露的接受、抑制、过滤、重放、交付、取消、存储表征和明确缺口。没有独立故障输出端口的请求缓冲不虚构总线 fault 列。

| 行为族 | 可执行正常/边界结果域（planned） | 契约缺口（gap/deferred） | 出域或禁止推断 |
| --- | --- | --- | --- |
| `FG-TRAIN` | 真实握手接受；`valid&&!ready` 拒绝；`io_enable` 抑制候选但保留学习；ready 与清扫/队满解耦 | `D-TRAIN-HANDSHAKE-CONTRACT`、`D-TRAIN-CONCURRENT-CONTRACT` | 不得把聚合 ready 当作所有内部状态就绪，不得把拒绝拍当副作用 |
| `FG-ISSUE` | 正/负 offset 的同页与跨页地址；enable/disable/issue gate 准入与抑制；`io_fdbkDegree=0/1/2/3` 和常量 `cdpPfDepth` | `D-ISSUE-ADDRESS-CONTRACT`、`D-ISSUE-GATES-CONTRACT`、`D-FDBK-DEPTH-CONTRACT` | 不可达零 offset 不得由非法内部驱动制造；1/2/3 同效不是深度传播证明 |
| `FG-TEACHER` | 延迟 0/1/2/中间值/1023 与 16/17 项背压；最近表命中/未命中碰撞；教师严格更优、饱和、轮次终止、分数 1/2 使能阈值 | `D-DELAY-FEEDBACK-CONTRACT`、`D-RECENT-MATCH-CONTRACT`、`D-TEACHER-PHASE-CONTRACT` | 不得读取内部 FIFO、SRAM 项、分数、`ptr` 或 `bestOffset` 作为 expected；迟到响应不能静默改写为已确认正确 |
| `FG-STUDENT` | 高位折叠、首次建行、位 0/63、四池更新与 clear；空槽、去重、满池 victim、排名 tie-break、issueEnable=0 | `D-STUDENT-FILTER-CONTRACT`、`D-STUDENT-POOL-CONTRACT` | 内部 bitmap、池槽和信心不直接可读；覆盖若不能改变选择或端口结果则不能冒充已观察 |
| `FG-REQUEST` | 连续同页、完整键重复与 1..17 容量；同页快路径、跨页过滤、PBMT=0/3 保留、首次 miss 重放和二次 miss 丢弃；六字段 exactly-once；背压不消费 | `D-REQ-ACCEPT-CONTRACT`、`D-REQ-TLB-FILTER-CONTRACT`、`D-REQ-OUTPUT-CONTRACT`、`D-OUTPUT-STABILITY-CONTRACT`、`D-TLB-PROTOCOL-CONTRACT` | 无 ID/无 PMP valid 时不能证明任意 outstanding/乱序；窗口外响应仅 out-of-domain；新增 eligible 时 stalled payload 是否稳定未确认 |
| `FG-RESET` | 五类在途异步取消；释放后新会话；256/257 拍无 hold 恢复；早启动和 hold 跳过只作表征 | `D-RESET-CONTROL-CONTRACT`、`D-RESET-SCAN-CONTRACT` | 顶层无初始化完成信号；不可把早启动结果当作合法正常反例 |
| `FG-MEM` | 五组业务/外部写读、hold 阻断写不阻断读、恢复业务；外部 `ack` 选择和 64x64 mask 控制映射 | `D-SRAM-HOLD-CONTRACT`、`D-MBIST-ACCESS-CONTRACT` | `rdata` 无 valid，不能臆造完成拍；未用控制位不等于已验证，MBIST 与业务并发所有权保持 OPEN |

## 等价类与可区分样本

等价类按“相同前态与结果域、相同区分错误实现的能力”合并。字段值相同但内部历史不同，例如清扫前/后、首次建行/clear 后复用、空槽/满池、稳态背压/新增 eligible，不自动合并。每个等价类至少保留一个能让正确规则与代表性错误算法产生不同顶层观察的样本。

| 等价类 | 合法前提与关键历史 | 合并/拆分依据 | 代表性错误及顶层差异 | 场景/检查点 | 状态 |
| --- | --- | --- | --- | --- | --- |
| `EQ-TRAIN-HS` | 同一 payload 分别遇 ready=1 与 ready=0；覆盖教师扫描、学生提交、队列满与清扫相位 | 接受改变历史；拒绝不得改变历史 | 按 valid 计数会多出请求或学习副作用 | `S-TRAIN-HANDSHAKE` / `CK-TRAIN-HANDSHAKE` | planned + gap |
| `EQ-TRAIN-CONC` | 同历史只切换 `io_enable=0/1` | 候选结果域不同；学习后果应相同 | 关闭 enable 同时冻结学习会缺少后续教师/学生效果 | `S-TRAIN-CONCURRENT` / `CK-TRAIN-CONCURRENT` | planned + gap |
| `EQ-ISSUE-ADDR` | 已达成的正/负 offset，同页/跨页，页首/尾和域回绕边界 | 地址值和路由结果不同；零 offset 生产可达性未知 | 无符号扩展、符号方向或页比较错误会改字段或 TLB 路径 | `S-ISSUE-ADDRESS` / `CK-ISSUE-ADDRESS` | planned + gap |
| `EQ-ISSUE-GATE` | `io_enable` 两拍采样、学生/教师使能、阶段结束和 `io_fdbkDegree` 零/非零 | 候选准入与学习副作用分开，下一拍配置不得被接受拍值替代 | 少采一拍或门控时撤销学习会改请求数和后果 | `S-ISSUE-GATES` / `CK-ISSUE-GATES` | planned + gap |
| `EQ-FDBK-DEPTH` | 相同历史仅变 `io_fdbkDegree=0/1/2/3`，入槽后再改配置 | 0 与非零形成门控域；1/2/3 仅作等价表征 | 臆测深度映射会多/少请求或改变 depth 字段 | `S-FDBK-DEPTH` / `CK-FDBK-DEPTH` | planned + gap |
| `EQ-DELAY-LAT` | 清洁后延迟 0/1/2/中间值/1023，无测试读阻塞 | 到期相影响首次外部后果；各非零值共享 FIFO 规则 | 0 未映射 300、计数方向反或首拍偏移会改变后果时刻 | `S-DELAY-FEEDBACK` / `CK-DELAY-LATENCY` | planned + gap |
| `EQ-DELAY-BP` | 16/17/更多项，持续/稀疏教师读阻塞，队满同拍 pop/push | 容量、保持与写阻塞形成独立结果域 | 覆盖旧槽、重复消费或满时错误接纳会改变身份集合 | `S-DELAY-FEEDBACK` / `CK-DELAY-BACKPRESSURE` | planned + gap |
| `EQ-RECENT` | 清扫后写，再查哈希碰撞、同 tag/异 set、异 tag/同 set、正负 offset 与高位地址对照 | hit/miss 成对；高位不得影响命中；读优先另验 | 标签漏比、`base+offset` 或取错位宽会改教师命中 | `S-RECENT-MATCH` / `CK-RECENT-MATCH` | planned + gap |
| `EQ-TEACHER` | 零/一/多命中、同分、31 饱和、round 49/50、分数 1/2 阈值、提交中在途响应 | 严格替换、饱和、终止和使能阈值是独立结果域 | 用 `>=`、不饱和、阈值错或处理迟到响应会改 offset/disable | `S-TEACHER-PHASE` / `CK-TEACHER-PHASE` | planned + gap |
| `EQ-STUDENT-FILTER` | 有效池四项下空表首写、重复置位、bit 0/63、高 3 位折叠、clear 后复用 | 首次清行、位图命中与 clear 相位分别可错；结果须影响后续排序 | 漏折叠、旧 coverage 残留或 clear 拍仍写入会改选择 | `S-STUDENT-FILTER` / `CK-STUDENT-FILTER` | planned + gap |
| `EQ-STUDENT-POOL` | 0..5 次互异提交、重复、空槽/满池、信心/覆盖/绝对 offset/有符号 offset tie-break、issueEnable=0 | 插入、去重、victim 与 best 排序分别可错；完全并列仅作可达性诊断 | victim 方向反、用 raw offset 代替绝对值或 stage 提交顺序错会选不同 offset | `S-STUDENT-POOL` / `CK-STUDENT-POOL` | planned + gap |
| `EQ-REQ-ACCEPT` | 连续同页、隔拍同页、完全键重复、只变 needT/source、1..16/17 项 | 连续页、完整键与容量是独立丢弃条件 | 只按 vaddr 去重、满槽覆盖或按 ready 假定接受会改交付集合 | `S-REQ-ACCEPT` / `CK-REQ-DEDUP` | planned + gap |
| `EQ-REQ-TLB` | 同页、跨页正常、GPF/PF/AF、PMP load/MMIO、PBMT=0..3、首次 miss 后成功与二次 miss | 快路径、过滤、重放次数和响应相位分开 | 过滤集合错、首次 miss 不重试或二次再重试会改请求数/输出 | `S-REQ-TLB-FILTER` / `CK-REQ-TLB-PATH`、`CK-REQ-MISS-REPLAY` | planned + gap |
| `EQ-REQ-OUTPUT` | 多项 eligible、低/高半区、持续/脉冲/长停顿 ready | 字段身份与消费条件分开；轮询顺序不混入 exactly-once | 按 valid 消费、重复清除、漏项或字段错位会破坏身份账本 | `S-REQ-OUTPUT` / `CK-REQ-OUTPUT` | planned + gap |
| `EQ-OUTPUT-STALL` | ready=0 且集合不变；ready=0 时新增高优先 eligible | 稳态与新增 eligible 结果域必须成对，后者契约缺失 | 组合仲裁漂移会改变等待 payload；合同缺失时只表征不判缺陷 | `S-OUTPUT-STABILITY` / `CK-OUTPUT-BACKPRESSURE` | planned + gap |
| `EQ-TLB-PROTO` | 跨页请求 vaddr 账本；对齐、提前、延后、乱序响应急诊探针 | 请求发出可独立核对；响应合法窗口未知，窗口外必须出域 | 无 ID 错配会改过滤或重放归属；非法探针不能反推正确性 | `S-TLB-PROTOCOL` / `CK-TLB-ALIGNMENT` | planned + gap + out-of-domain |
| `EQ-RESET` | 五类在途状态异步复位、单/多拍脉冲、不同释放相位和新会话 | 立即撤销与恢复后同历史必须分开 | 仅清顶层 valid 会残留子模块事务或污染新会话 | `S-RESET-CONTROL` / `CK-RESET-ACTIVE`、`CK-RESET-RECOVERY` | planned + gap |
| `EQ-RESET-SCAN` | 释放后 0/1/255/256/257 拍启动，清扫期 hold=0/1 | 256 拍干净基线、早启动和 hold 跳过分别为不同域 | 扫描长度或 hold 重试错误会改变早训练命中与教师选择 | `S-RESET-SCAN` / `CK-RESET-SRAM-SCAN` | planned + gap |
| `EQ-SRAM-HOLD` | 五组业务/外部写后读，hold=0/1，穿插业务读和恢复访问 | 写阻断、读继续、响应流水与恢复分离 | hold 错作用于读或写可见性错误会污染后续业务 | `S-SRAM-HOLD` / `CK-SRAM-HOLD` | planned + gap |
| `EQ-MBIST` | 五组 ack=0/1、addr/addr_rd 异值、selectedOH、wmask、re/we、hold、array/低功耗控制 | 选择、裁剪、mask、完成和并发所有权独立 | 把未用地址位/array 当生效或臆造 rdata 完成拍会产生伪结论 | `S-MBIST-ACCESS` / `CK-MBIST-ACCESS` | planned + gap |

## 合法域与大空间抽样

固定宽度接口不存在可调参数，但完整输入空间不能穷举。抽样先覆盖会改变结果域的边界或历史，再在不改变等价类的空间内按任务种子随机，并记录真实到达的字段、前态和结果域。

- 训练与门控：定向穷举 `io_enable=0/1`、`io_fdbkDegree=0..3`、学生/教师使能、issue gate 下界/退避/饱和可观察序列，以及 `valid&&ready` 正反配对。不展开全部 10 位配置与任意历史的笛卡尔积；系统合法动态切换仍为 gap。
- 地址：以可达 offset 的符号、典型正值和负值覆盖同页/跨页；页首尾和 50/48 位回绕只作推断边界。其余 44 位 vaddr、32 位 tag、10 位 set 按同页、跨页和哈希关系分层。零 offset 当前不可达，不以内部强驱构造。
- 延迟与最近表：延迟定向覆盖 0/1/2/中间值/1023，队列覆盖 1/16/17 与阻塞交错；最近表只扫描区分 hit/miss 的集合/标签碰撞样本，不把整个 256x13 阵列作为黑盒完成条件。
- 教师与学生：教师定向覆盖 72 个候选槽、零/单/多命中、同分、31 饱和、round 49/50、分数 1/2 阈值与迟到响应压力；学生覆盖必须最终改变端口选择。完全并列 victim 只登记可达性诊断，不为填目标制造非法池历史。
- 请求缓冲：定向覆盖 1..17 项、连续/隔拍同页、完整键三维差异、空/满、低/高槽位、ready 停顿、PBMT=0..3、各异常/PMP 与两次 miss；多槽位并发以约束随机交错响应、重放和新 eligible。
- 复位与存储：定向覆盖 0/1/255/256/257 拍、hold=0/1 与五组 SRAM；MBIST 当前只做有界控制映射表征。随机只扩展合法参数和稳定历史，不替代定向边界，也不改变 OPEN 合同。

## 独立 oracle、身份与错误对照

当前没有独立规格，故不存在可作为 `confirmed` 完整架构 oracle 的来源。下表将“由输入历史直接建立的身份/不变量”与“算法上独立编写、但语义仍由 RTL 推导的 characterization 模型”分开。`reference_model.py` 中的扩展整数算术、FIFO、标签表、打分器、请求账本和池排序辅助函数可用于后续比较，但不得读取 DUT 内部状态来消除差异，也不得因模型与 RTL 同答而宣称需求已确认。

| 行为 | oracle 来源与适用范围 | 身份、单位与粒度 | 代表性错误算法 | 区分样本 | 证据等级 |
| --- | --- | --- | --- | --- | --- |
| 训练接受与并行义务 | 从每个端口采样拍建立独立接受账本；`TrainingIdentity` 只由真实握手创建 | 一次握手是一个事务；拒绝拍不入账；四条后果共享根身份 | 只按 valid/电平计数，或 `io_enable=0` 时撤销学习 | 相同 payload 的 ready=0→ready=1；enable 成对历史 | inferred/open |
| 候选地址与门控 | 50/48 位扩展整数二补码算术；`predict_candidate`、`evaluate_issue_gate` 不读取候选内部寄存器 | offset 为 10 位 signed，步长 64B；页比较单位是 4 KiB | 无符号扩展、加减方向反、只采一次 enable、映射 fdbk 深度 | 正负 offset、页边界；接受拍/入口拍配置变化 | inferred/open |
| 延迟反馈 | `DelayFeedbackQueue` 以接受历史、延迟和阻塞驱动独立 FIFO/倒计时 | 项身份为原始未偏移 vaddr；每项最多一个延迟后果 | 0 不映射 300、计数方向反、满槽覆盖或同拍错误接纳 | 0/1/1023；16/17 项；持续/稀疏阻塞 | inferred/open |
| 最近表与教师 | `recent_write_key`、`recent_probe_key`、`RecentRequestTableModel`、`TeacherPhaseModel` | 集合/标签来自明确位域；命中的身份是原测试 `ptr`；映射值才是 offset | 用 `base+offset`、忽略 tag；教师用 `>=`、不饱和或提前终止 | 哈希碰撞、未命中控制、同分、31 饱和、49/50 轮、阈值 1/2 | inferred/open |
| 学生过滤与池 | `student_filter_coordinate`、`student_prediction_address`、`select_student_entry`、`select_victim_slot` | 池槽是物理槽，外部身份是 10 位 offset；coverage 是行为计数 | 少折高位、clear 后复用旧行、置信度无符号比较、victim 方向反 | bit 0/63、四池、五注入、信心/覆盖/绝对值 tie | inferred/open |
| 请求缓冲与 TLB | 输入身份集合账本、`predict_output_payload`、`classify_tlb_response`、`RequestBufferObligations` | 唯一键含物理页号、needT、source；输出六字段联合匹配 | 只按 vaddr 去重、无容量限制、过滤错、首次 miss 不重试或二次重试 | 1..17 项、键字段成对、PBMT/异常矩阵、两次 miss | inferred/open |
| 输出与协议 | 已接受身份集合加本地 ready/valid 不变量；handshake-only 消费 | ready=0 为零消费；每项至多/恰一次；顺序和公平性待合同 | 按 valid 消费、重复清除、字段错位、忽略 ready | 多 eligible、长停顿恢复、新 eligible 注入 | inferred/open |
| 复位与存储 | 独立 reset 边沿/释放相位历史；按实例的 256x13 与 64x64 抽象存储模型 | 旧/新会话身份隔离；五组 SRAM 独立寻址；mask 单位按位 | 只清顶层 valid、扫描少一拍、hold 阻止读、臆造 rdata valid | 五类在途复位、0/255/256/257 拍、hold/ack/mask 成对 | inferred/open |

每个关键算法至少安排一个“错误算法给出不同顶层结果”的合法样本。后续 `test_reference_model.py` 的错误模型自检只证明比较器能拒绝已知错误答案，不证明模型与规格独立，也不替代真实 RTL 运行。

## 场景与结果矩阵说明

下方 `scenarios` 为每个 `FC-*` 定义至少一个 `active` 硬件事务场景；缺失独立合同的专项另建 `deferred` 场景。`behavior_matrix` 把可执行结果、推断边界、合同缺口和诊断出域分开，同一场景可有多个独立结果行，后续比较必须以唯一 `id` 关联。`planned` 只是执行计划，不能解释为已通过。

恢复的 `tests/test_basic_api.py`、`test_active_scenarios.py`、`test_active_batch2.py`、`test_random_scenarios.py` 和 `coverage.py` 已作为当前实现观察线索盘点；其现有场景标签用于后续复用，但本阶段未运行它们，也不根据测试名补足行为全集。覆盖定义保持现有 22 个检查点及原目标；本阶段不删分箱、不降目标、不扩大豁免。

```yaml
kind: verification
dut: v_best_offset_prefetch
behavior_matrix:
- id: M-TRAIN-HS-ACCEPT
  scenario: S-TRAIN-HANDSHAKE
  checkpoint: CK-TRAIN-HANDSHAKE
  outcome: 仅 io_train_valid&&io_train_ready 的上升沿接受一次训练，并形成唯一对应候选与可观察学习根事务
  status: planned
- id: M-TRAIN-HS-REJECT
  scenario: S-TRAIN-HANDSHAKE
  checkpoint: CK-TRAIN-HANDSHAKE
  outcome: io_train_valid=1 且 io_train_ready=0 的保持拍不新增候选、延迟、教师测试或学生查询
  status: planned
- id: M-TRAIN-HS-CONTRACT
  scenario: D-TRAIN-HANDSHAKE-CONTRACT
  checkpoint: CK-TRAIN-HANDSHAKE
  outcome: ready 应覆盖的清扫、队列和配置条件，以及字段一致性属于未确认范围
  status: gap
  reason: 资料模式为 derive；聚合 io_train_ready 不反映所有内部状态且没有独立接口合同。由上游与 DUT 接口负责人确认 ready 语义后关闭。
- id: M-TRAIN-CONCURRENT-LEARN
  scenario: S-TRAIN-CONCURRENT
  checkpoint: CK-TRAIN-CONCURRENT
  outcome: io_enable=0 只抑制候选，延迟、最近表教师测试和学生查询后果仍按接受历史出现
  status: planned
- id: M-TRAIN-CONCURRENT-ISSUE
  scenario: S-TRAIN-CONCURRENT
  checkpoint: CK-TRAIN-CONCURRENT
  outcome: io_enable=1 在同长度历史下额外产生且只产生模型预期的候选事务
  status: planned
- id: M-TRAIN-CONCURRENT-CONTRACT
  scenario: D-TRAIN-CONCURRENT-CONTRACT
  checkpoint: CK-TRAIN-CONCURRENT
  outcome: 训练字段一致性、配置切换许可及并行根事务的独立时序合同待确认
  status: gap
  reason: 没有启动时提供的训练接口或流水合同，当前只能以顶层后果作 RTL characterization。由系统与 DUT 接口负责人提供固定版本规格后关闭。
- id: M-ISSUE-ADDRESS-SAME-PAGE
  scenario: S-ISSUE-ADDRESS
  checkpoint: CK-ISSUE-ADDRESS
  outcome: 同页候选按 10 位二补码 offset 形成物理/虚拟字段，直接可输出且不额外发 TLB 请求
  status: planned
- id: M-ISSUE-ADDRESS-CROSS-PAGE
  scenario: S-ISSUE-ADDRESS
  checkpoint: CK-ISSUE-ADDRESS
  outcome: 跨页候选按扩展算术形成 vaddr，并经仲裁发出一次携带该 vaddr 的 TLB 请求
  status: planned
- id: M-ISSUE-ADDRESS-BOUNDARY
  scenario: D-ISSUE-ADDRESS-CONTRACT
  checkpoint: CK-ISSUE-ADDRESS
  outcome: 4 KiB 页首尾、50/48 位回绕、零 offset 可达性和 tag/set/vaddr 一致性缺少独立定义
  status: gap
  reason: 缺地址符号方向、页边界、回绕和生产可达字段一致性的独立合同；当前合法复位历史不能产生零 offset。由地址与最近表负责人补齐资料后关闭。
- id: M-ISSUE-ADDRESS-UNREACHABLE-ZERO
  scenario: D-ISSUE-ADDRESS-CONTRACT
  checkpoint: CK-ISSUE-ADDRESS
  outcome: selected-offset=0 及 same_page_direct×zero 是可达性诊断，不能以内部强驱制造合法样本
  status: gap
  reason: 教师复位 offset=2、候选表无零且学生空池禁用，当前没有可确认的生产者路径；由教师/学生算法负责人确认零 offset 是否可达后关闭。
- id: M-ISSUE-GATE-ADMIT
  scenario: S-ISSUE-GATES
  checkpoint: CK-ISSUE-GATES
  outcome: 接受沿和入口拍 enable、学生/教师使能、issue gate 及下一拍 fdbkDegree 非零共同决定候选是否进入缓冲
  status: planned
- id: M-ISSUE-GATE-LEARN
  scenario: S-ISSUE-GATES
  checkpoint: CK-ISSUE-GATES
  outcome: 任一准入条件抑制候选时，训练握手仍保留其延迟、教师和学生学习副作用
  status: planned
- id: M-ISSUE-GATE-BACKOFF
  scenario: D-ISSUE-GATES-CONTRACT
  checkpoint: CK-ISSUE-GATES
  outcome: 连续教师阶段结束使 issue gate 递减、归零、加二并饱和到 15 的语义保持待确认
  status: gap
  reason: 门控值与阶段结束不能从顶层唯一读取，退避和动态配置合法域也无独立合同；由预取配置负责人确认规则并提供可区分观察后关闭。
- id: M-FDBK-DEPTH-GATE
  scenario: S-FDBK-DEPTH
  checkpoint: CK-FDBK-DEPTH
  outcome: 相同历史下 io_fdbkDegree=0 抑制候选，1/2/3 在当前实现产生相同的准入结果
  status: planned
- id: M-FDBK-DEPTH-OUTPUT
  scenario: S-FDBK-DEPTH
  checkpoint: CK-FDBK-DEPTH
  outcome: 已入槽请求的 io_req_bits_cdpPfDepth 恒为 2'b00 且不被后续 fdbkDegree 改写
  status: planned
- id: M-FDBK-DEPTH-CONTRACT
  scenario: D-FDBK-DEPTH-CONTRACT
  checkpoint: CK-FDBK-DEPTH
  outcome: 非零深度 1/2/3 的真实语义及 cdpPfDepth 传播意图保持待确认
  status: gap
  reason: 缺反馈预取深度与 cdpPfDepth 编码规格，当前相同结果不能证明深度传播；由预取配置负责人提供编码合同后关闭。
- id: M-DELAY-LATENCY-EFFECT
  scenario: S-DELAY-FEEDBACK
  checkpoint: CK-DELAY-LATENCY
  outcome: 延迟 0/1/2/中间值/1023 按推断 FIFO 倒计时模型在可观察教师或学生后果上保持顺序与值
  status: planned
- id: M-DELAY-LATENCY-PHASE
  scenario: D-DELAY-FEEDBACK-CONTRACT
  checkpoint: CK-DELAY-LATENCY
  outcome: 首个延迟项的确切消费拍与 0→300、周期单位及背压延长语义保持待确认
  status: gap
  reason: 队列输出和倒计时不直接导出，顶层后果不能唯一反推首消费拍；由上层接口负责人确认延迟单位、首消费相位和 0 映射后关闭。
- id: M-DELAY-BP-ORDER
  scenario: S-DELAY-FEEDBACK
  checkpoint: CK-DELAY-BACKPRESSURE
  outcome: 16 个已接纳项在持续或稀疏读阻塞下不覆盖、不重复并按输入身份产生延迟后果
  status: planned
- id: M-DELAY-BP-FULL-DROP
  scenario: D-DELAY-FEEDBACK-CONTRACT
  checkpoint: CK-DELAY-BACKPRESSURE
  outcome: 17 项及以后在队满时静默丢弃且同拍弹出也不接纳替换项的策略保持待确认
  status: gap
  reason: 队满静默丢弃及同拍替换只有 RTL 依据；由上层接口负责人确认溢出合同并补合法输入域后关闭。
- id: M-RECENT-MATCH-HIT
  scenario: S-RECENT-MATCH
  checkpoint: CK-RECENT-MATCH
  outcome: 碰撞、同 tag/不同 set 和正负 offset 命中按 26 位减 offset 与标签比较归属到原测试 ptr
  status: planned
- id: M-RECENT-MATCH-MISS
  scenario: S-RECENT-MATCH
  checkpoint: CK-RECENT-MATCH
  outcome: 不同 tag 或未匹配偏移的查询不推进候选，地址第 25 位以上不得造成额外命中
  status: planned
- id: M-RECENT-MATCH-CONTRACT
  scenario: D-RECENT-MATCH-CONTRACT
  checkpoint: CK-RECENT-MATCH
  outcome: 查询减 offset 与预取加 offset 的方向关系、哈希标签和流水响应语义保持 OPEN
  status: gap
  reason: 缺最近表哈希、标签、减 offset 方向和响应延迟的独立规格；由地址与最近表负责人确认后关闭。
- id: M-TEACHER-SELECT
  scenario: S-TEACHER-PHASE
  checkpoint: CK-TEACHER-PHASE
  outcome: 分数饱和到 31 且仅严格大于 best 时替换，同分保留先到候选并映射到最终 offset 或禁用
  status: planned
- id: M-TEACHER-TERMINATE
  scenario: S-TEACHER-PHASE
  checkpoint: CK-TEACHER-PHASE
  outcome: 新分数为 31 或 round 大于 49 时阶段结束，所选分数至少为 2 才使能后续预取
  status: planned
- id: M-TEACHER-TAIL-CONTRACT
  scenario: D-TEACHER-PHASE-CONTRACT
  checkpoint: CK-TEACHER-PHASE
  outcome: 72 候选表、50 轮边界、复位默认更新和提交后迟到响应的系统意图保持待确认
  status: gap
  reason: 缺候选集合、终止条件、默认值和迟到响应合同；由教师算法负责人提供固定版本规格后关闭。
- id: M-STUDENT-FILTER-UPDATE
  scenario: S-STUDENT-FILTER
  checkpoint: CK-STUDENT-FILTER
  outcome: 高位折叠、首写清行、同集合重复、位 0/63 和四池更新按抽象覆盖模型改变后续排序
  status: planned
- id: M-STUDENT-FILTER-CLEAR
  scenario: S-STUDENT-FILTER
  checkpoint: CK-STUDENT-FILTER
  outcome: 阶段结束和提交拍取消查询或更新并清逻辑行有效，下一次同集合复用不继承旧覆盖
  status: planned
- id: M-STUDENT-FILTER-CONTRACT
  scenario: D-STUDENT-FILTER-CONTRACT
  checkpoint: CK-STUDENT-FILTER
  outcome: 过滤 XOR 高位折叠、覆盖计数和内部 bitmap 不可直接观察的语义保持 OPEN
  status: gap
  reason: 缺过滤编码和覆盖意图合同，部分边界不能映射到唯一候选输出；由学生算法负责人确认规则并给出可观察排序样本后关闭。
- id: M-STUDENT-POOL-INSERT
  scenario: S-STUDENT-POOL
  checkpoint: CK-STUDENT-POOL
  outcome: 0 到 5 个互异注入使用最低空槽，重复 offset 被抑制且新注入本阶段不立即成为选中项
  status: planned
- id: M-STUDENT-POOL-REPLACE
  scenario: S-STUDENT-POOL
  checkpoint: CK-STUDENT-POOL
  outcome: 满池按 victim 排序替换，信心/覆盖更新和教师 issueEnable=0 体现在后续候选
  status: planned
- id: M-STUDENT-POOL-CONTRACT
  scenario: D-STUDENT-POOL-CONTRACT
  checkpoint: CK-STUDENT-POOL
  outcome: 学生 best/worst/victim 排名、信心编码和替换意图保持待确认
  status: gap
  reason: 缺学生池更新与排序合同，且其他门控可能遮蔽选择；由学生算法负责人确认并以可唯一反推 offset 的地址历史关闭。
- id: M-STUDENT-POOL-UNREACHABLE-TIE
  scenario: D-STUDENT-POOL-CONTRACT
  checkpoint: CK-STUDENT-POOL
  outcome: 完全并列 victim 的较高槽可达性只是覆盖诊断，不能人工构造非法池状态
  status: gap
  reason: 教师提交对已有 offset 去重，合法满池项不能具有相同 signed offset；由学生算法负责人确认是否还存在可达并列生产者后关闭。
- id: M-REQ-ACCEPT-UNIQUE
  scenario: S-REQ-ACCEPT
  checkpoint: CK-REQ-DEDUP
  outcome: 1 到 16 个不同页或不同完整键项各接受一次并最终交付一次
  status: planned
- id: M-REQ-ACCEPT-DROP
  scenario: S-REQ-ACCEPT
  checkpoint: CK-REQ-DEDUP
  outcome: 连续同页、完全相同三元组和 17 项容量溢出均不产生额外交付且不覆盖已有项
  status: planned
- id: M-REQ-ACCEPT-CONTRACT
  scenario: D-REQ-ACCEPT-CONTRACT
  checkpoint: CK-REQ-DEDUP
  outcome: 无输入 ready 时的静默丢弃原因、连续页规则、去重键和容量策略保持待确认
  status: gap
  reason: 当前只能由最终集合间接区分多种丢弃原因；由请求缓冲上游与设计负责人确认容量、键和静默丢弃合同后关闭。
- id: M-REQ-TLB-PATH-PAGE
  scenario: S-REQ-TLB-FILTER
  checkpoint: CK-REQ-TLB-PATH
  outcome: 页内候选使用候选物理地址直接输出且不发出 TLB 请求
  status: planned
- id: M-REQ-TLB-PATH-FILTER
  scenario: S-REQ-TLB-FILTER
  checkpoint: CK-REQ-TLB-PATH
  outcome: 跨页正常响应形成物理地址，异常/PMP load/PMP MMIO/PBMT=1/2 过滤而 PBMT=0/3 保留
  status: planned
- id: M-REQ-TLB-PATH-CONTRACT
  scenario: D-REQ-TLB-FILTER-CONTRACT
  checkpoint: CK-REQ-TLB-PATH
  outcome: TLB/PMP 合法响应相位、顺序、outstanding 和过滤优先级保持 OPEN
  status: gap
  reason: 接口无事务 ID 且 PMP 无 valid，窗口外响应不能作为合法功能域；由 TLB/PMP 接口负责人提供时序与优先级合同后关闭。
- id: M-REQ-MISS-REPLAY-FIRST
  scenario: S-REQ-TLB-FILTER
  checkpoint: CK-REQ-MISS-REPLAY
  outcome: 首次 miss 在推断重放窗口后只重试一次，第二次成功时形成唯一物理输出
  status: planned
- id: M-REQ-MISS-REPLAY-SECOND
  scenario: S-REQ-TLB-FILTER
  checkpoint: CK-REQ-MISS-REPLAY
  outcome: 第二次 miss 终止该槽位，不产生输出且不阻塞其他可输出槽位
  status: planned
- id: M-REQ-MISS-REPLAY-CONTRACT
  scenario: D-REQ-TLB-FILTER-CONTRACT
  checkpoint: CK-REQ-MISS-REPLAY
  outcome: 10 拍重放间隔的外部响应合法性和多槽位乱序归属保持待确认
  status: gap
  reason: 重放相位依赖无独立合同的 TLB 响应关联；由 TLB 接口负责人确认延迟、顺序和 outstanding 合同后关闭。
- id: M-REQ-OUTPUT-IDENTITY
  scenario: S-REQ-OUTPUT
  checkpoint: CK-REQ-OUTPUT
  outcome: 每个最终 eligible 身份恰交付一次，tag/set/vaddr/needT/source 与训练来源一致且 cdpPfDepth 为 2'b00
  status: planned
- id: M-REQ-OUTPUT-READY
  scenario: S-REQ-OUTPUT
  checkpoint: CK-REQ-OUTPUT
  outcome: io_req_ready=0 拍不消费，只有真实握手沿清除一个槽位并更新仲裁状态
  status: planned
- id: M-REQ-OUTPUT-FAIRNESS
  scenario: D-REQ-OUTPUT-CONTRACT
  checkpoint: CK-REQ-OUTPUT
  outcome: 两级轮询顺序、低高半区公平性和连续背压后的优先级保持 OPEN
  status: gap
  reason: 缺下游输出公平性/顺序合同；由请求缓冲下游接口负责人确认仲裁要求后关闭。
- id: M-OUTPUT-BP-NOCONSUME
  scenario: S-OUTPUT-STABILITY
  checkpoint: CK-OUTPUT-BACKPRESSURE
  outcome: io_req_ready=0 时任何 stall 拍均不消费当前项，恢复后只握手消费一项且无重复
  status: planned
- id: M-OUTPUT-BP-STABILITY
  scenario: D-OUTPUT-STABILITY-CONTRACT
  checkpoint: CK-OUTPUT-BACKPRESSURE
  outcome: 背压期间 eligible 集合不变或新增高优先项时 payload 是否必须稳定保持 OPEN
  status: gap
  reason: 缺 ready/valid stalled payload 稳定合同；由下游总线接口负责人确认后，以稳定集合和新增集合成对实验关闭。
- id: M-TLB-PROTO-REQUEST
  scenario: S-TLB-PROTOCOL
  checkpoint: CK-TLB-ALIGNMENT
  outcome: 每个被接受的跨页候选在响应前形成可归属的一次 TLB request vaddr 账本
  status: planned
- id: M-TLB-PROTO-ALIGNMENT
  scenario: D-TLB-PROTOCOL-CONTRACT
  checkpoint: CK-TLB-ALIGNMENT
  outcome: 无 ID 响应配对、PMP 采样拍和重复请求归属保持 OPEN
  status: gap
  reason: 缺响应延迟、顺序、outstanding 与 PMP 对齐合同；由 TLB/PMP 接口负责人提供合同后才能定义合法预期。
- id: M-TLB-PROTO-PROBE
  scenario: S-TLB-PROTOCOL
  checkpoint: CK-TLB-ALIGNMENT
  outcome: 提前、延后和乱序响应探针只记录鲁棒性，不能作为正常功能反例
  status: out-of-domain
  reason: 这些响应相位不在当前 RTL 推断对齐窗口内且没有独立合法域依据；仅用于诊断，由 TLB 协议负责人确认后重新分类。
- id: M-RESET-ACTIVE-CANCEL
  scenario: S-RESET-CONTROL
  checkpoint: CK-RESET-ACTIVE
  outcome: 五类在途状态异步复位后撤销可见 valid，旧事务不再输出或伪完成
  status: planned
- id: M-RESET-ACTIVE-NEW
  scenario: S-RESET-CONTROL
  checkpoint: CK-RESET-ACTIVE
  outcome: 复位释放后的新训练会话从干净可观察状态产生预期结果且无旧项残留
  status: planned
- id: M-RESET-RECOVERY-CLEAN
  scenario: S-RESET-CONTROL
  checkpoint: CK-RESET-RECOVERY
  outcome: 多个释放相位等待至少 256 个 hold=0 上升沿后，相同训练历史产生一致结果且无残留
  status: planned
- id: M-RESET-RECOVERY-CONTRACT
  scenario: D-RESET-CONTROL-CONTRACT
  checkpoint: CK-RESET-RECOVERY
  outcome: 顶层 ready 不反映最近表清扫以及释放相位和取消终态的合法性保持待确认
  status: gap
  reason: 缺复位恢复窗口和 ready 覆盖合同；由 DUT 复位负责人确认 256 拍初始化或导出完成状态后关闭。
- id: M-RESET-SCAN-CLEAN
  scenario: S-RESET-SCAN
  checkpoint: CK-RESET-SRAM-SCAN
  outcome: 等待 256 或 257 拍且 hold=0 后，最近表可接受测试读并产生模型预期教师命中
  status: planned
- id: M-RESET-SCAN-EARLY-HOLD
  scenario: D-RESET-SCAN-CONTRACT
  checkpoint: CK-RESET-SRAM-SCAN
  outcome: 0/1/255 拍早启动及清扫期 ram_hold=1 的丢读或旧内容映射只作 characterization
  status: gap
  reason: 清扫期间合法训练和 hold 跳过写的系统语义未确认；由 DUT 复位负责人确认恢复窗口和 hold 合同后关闭。
- id: M-SRAM-HOLD-CHARACTERIZE
  scenario: S-SRAM-HOLD
  checkpoint: CK-SRAM-HOLD
  outcome: 五组在 hold=0/1 下的写可见性、读继续和恢复业务映射按推断 wrapper 模型表征
  status: planned
- id: M-SRAM-HOLD-CONTRACT
  scenario: D-SRAM-HOLD-CONTRACT
  checkpoint: CK-SRAM-HOLD
  outcome: SRAM rdata 完成拍、合法等待上界和未使用控制位适用性保持 OPEN
  status: gap
  reason: rdata 无 valid 且缺 wrapper/宏时序合同；由存储接口负责人确认读写延迟、hold 范围和完成规则后关闭。
- id: M-MBIST-ACCESS-SELECT
  scenario: S-MBIST-ACCESS
  checkpoint: CK-MBIST-ACCESS
  outcome: ack=1 选择外部访问、hold 阻断写、selectedOH 控制 64 位 mask 及地址裁剪映射仅作 RTL 表征
  status: planned
- id: M-MBIST-ACCESS-OWNERSHIP
  scenario: D-MBIST-ACCESS-CONTRACT
  checkpoint: CK-MBIST-ACCESS
  outcome: MBIST 与内部业务并发时的所有权、请求覆盖和恢复隔离保持 OPEN
  status: gap
  reason: 缺 MBIST 宏接口与并发所有权合同；由存储与 MBIST 负责人确认合法并发域和禁止副作用后关闭。
- id: M-MBIST-ACCESS-COMPLETION
  scenario: D-MBIST-ACCESS-CONTRACT
  checkpoint: CK-MBIST-ACCESS
  outcome: rdata 完成时刻、地址/array/mask 裁剪和 low-power 控制语义保持 OPEN
  status: gap
  reason: rdata 无 valid 且多个顶层控制位在生成 RTL 中未使用；由存储与 MBIST 负责人提供宏时序、位裁剪和低功耗合同后关闭。
scenarios:
- id: S-TRAIN-HANDSHAKE
  requirement: FC-TRAIN-HANDSHAKE
  stimulus: reset=0 且最近表完成 256 拍无 hold 清扫后，上游在上升沿前以 io_train_bits_tag/set/vaddr/needT/source 驱动不同训练事务，并在教师扫描、学生提交、延迟队满和最近表清扫相位送入
    io_train_valid=1；分别覆盖 io_train_ready=1 的接受拍和 ready=0 的保持拍。拒绝时将同一 payload 保持到实际 ready=1，接受后停止新训练并等待候选、TLB 与学习后果排空。
  expected: 仅 reset=0 且 io_train_valid&&io_train_ready 的上升沿形成一次训练接受；每次接受至多对应一个候选快照和一次延迟、教师、学生根义务。ready=0 的保持拍不得产生这些副作用，valid=0
    时 payload 不比较。聚合 ready 不反映清扫、队满、enable 或反馈度的当前行为只作 inferred characterization。
  oracle: 由端口逐拍采样建立接受账本，不读取 DUT 内部 valid/state；按每个已接受身份预测后续顶层事件。没有独立 ready 合同，结论保持 inferred/open，不能由旧测试名或总输出数量代替逐身份对账。
  completion: 接受与拒绝相位均覆盖并排空全部候选、TLB 请求和可观察学习后果；接受账本与实际 io_tlb_req_req_valid、io_req_valid&&io_req_ready 及后续后果逐项结清。存在拒绝拍副作用或超窗缺失时保留失败证据；ready
    语义无法由端口确认时保持 OPEN/INCOMPLETE。
  status: active
- id: S-TRAIN-CONCURRENT
  requirement: FC-TRAIN-CONCURRENT
  stimulus: 从相同清洁前态和相同可区分训练序列出发，分别在全过程保持 io_enable=0 和 io_enable=1；训练依次产生候选、延迟反馈、最近表教师测试和学生覆盖关系统计，保持 tag/set/vaddr/needT/source、延迟配置和
    ready 时序一致。序列结束后继续驱动无训练拍，等待请求与学习后果排空。
  expected: 两种历史中的每次真实训练握手都并行形成候选快照、未偏移 vaddr 延迟项、教师测试与学生查询。io_enable=0 只禁止候选进入请求缓冲，不撤销学习；io_enable=1 在同长度历史下按模型额外且仅多出预期候选，不得重复查询、入队或跨根事务串用字段。
  oracle: 把每个真实接受事件展开为四类并行义务的独立账本；比较 enable=0/1 的端口差异和后续学习效果，不读取内部队列或查询脉冲。并行合同没有独立来源，维持 inferred/open。
  completion: 两条历史均完成同长度接受并排空候选、TLB、延迟与学习后果；enable=0 出现可区分学习效果，enable=1 额外出现且只出现模型预期候选。缺任一支路或不能归属到根事务时保持 INCOMPLETE。
  status: active
- id: S-ISSUE-ADDRESS
  requirement: FC-ISSUE-CALC
  stimulus: 先用先导教师或学生历史使独立模型唯一确定 selectedEnable 和 10 位有符号 offset；当前可执行样本覆盖正、负 offset 与同页、跨页基址，并在接受沿前驱动可区分的 io_train_bits_tag/set/vaddr。无法唯一确定
    offset 的向量不进入 expected。候选形成后分别等待页内输出或 TLB 请求及后续响应排空。
  expected: 训练接受沿锁存当拍基址和 issue offset，候选虚拟域按 50 位 base+sign_extend(offset)*64、物理域按 48 位同类算术形成；候选 fullAddr[49:12] 与训练基址页比较决定同页。同页项直接成为可输出候选且不得发
    TLB 请求；跨页项应产生一次携带候选 vaddr 且低 6 位为 0 的 io_tlb_req_req_valid，成功响应后只输出该身份一次。
  oracle: 使用扩展整数独立计算二补码、页号和环回值，不复制 RTL 位切片；错误对照包括无符号扩展与相反符号方向。地址单位、页边界、回绕和零 offset 生产者无独立合同，当前为 inferred/open。
  completion: 每个可唯一确定 offset 的样本都到达同页或跨页路径并逐字段比较 tag/set/vaddr/needT/source 与 path 结果；请求和输出排空后无额外候选。位于 4 KiB 边界、域回绕或零 offset
    的语义缺口保留在对应 gap，不按总输出一致关闭。
  status: active
- id: S-ISSUE-GATES
  requirement: FC-ISSUE-GATING
  stimulus: 先以先导历史建立已知教师/学生选择与可用 executor 前态；在真实训练接受拍和下一拍请求缓冲入口分别改变 io_enable=0/1，覆盖学生 selectedEnable、教师未禁用/禁用、接受沿与入口拍 enable
    不同，以及入口拍 io_fdbkDegree=0/1/2/3。先导历史可影响 issueGate，但内部门控值只作为后续可区分入射序列的输入，不直接读取。
  expected: 候选进入可观察 TLB 或输出路径，当且仅当训练握手成立、接受沿 enable=1、学生选中有效或教师未禁用、接受沿门控许可、入口拍 enable=1 且入口拍 fdbkDegree 非零。任一配置条件抑制候选时，训练已触发的延迟、教师和学生后果不得被撤销。教师阶段结束对后续门控的影响只作推断表征。
  oracle: 独立记录接受沿与下一拍配置并预测候选是否应被准入，同时以接受账本核对被抑制训练的学习后果；错误对照包括只采一次 enable、把入口拍 fdbkDegree 前移或抑制候选时回滚学习。门控合法域与退避合同缺失，结论 inferred/open。
  completion: 允许和每种可观察抑制原因均在真实端口产生可区分的出现或抑制结果，所有被允许候选和已接受训练的学习后果排空；不得用内部寄存器确认门控值。退避与动态配置语义保持 gap。
  status: active
- id: S-FDBK-DEPTH
  requirement: FC-FDBK-DEPTH
  stimulus: 从相同复位后前态和相同训练历史出发，分别令候选进入请求缓冲的采样拍 io_fdbkDegree=0、1、2、3，保持训练字段、offset、ready 和拍序一致；候选相关事件结束后再改变 io_fdbkDegree，等待已接受请求输出以检查是否追溯改写。
  expected: 当前实现下 io_fdbkDegree=0 时对应候选不得进入请求缓冲，1/2/3 产生相同的准入与输出行为；每个真实 io_req_valid&&io_req_ready 交付的 io_req_bits_cdpPfDepth
    恒为 2'b00，入槽后配置变化不得改写已接受字段。此 observation 不证明深度传播意图。
  oracle: 差分模型只预测零与非零的门控差异及 cdpPfDepth 常量，不把 1/2/3 臆造为不同深度；身份来自真实训练接受。缺少深度和输出编码合同，保持 inferred/open。
  completion: 四个编码均完成同历史比较并在入槽后改配置复查；全部请求排空。记录 1/2/3 是否同效和实际 cdpPfDepth；语义合同未补齐前对应矩阵项保持 gap。
  status: active
- id: S-DELAY-FEEDBACK
  requirement: FC-DELAY-FEEDBACK
  stimulus: 最近表完成 256 拍无 hold 清扫后，以真实训练握手和无 ready 的延迟输入分别设置 io_pfCtrlOfDelayLatency=0、1、2、典型中间值和 1023，并使到期项通过教师命中或学生过滤留下可区分后果。背压专项连续送入
    16、17 及更多项，在头项到期时分别驱动持续或稀疏教师读以阻止写，并覆盖同拍可能弹出与不弹出的相位；不读取队列内部 head/tail/full。
  expected: 每个真实训练接受提交未偏移 vaddr 的延迟项；非零值按 10 位无符号倒计数，0 在该实现映射为 300，非复位拍递减，头项到零后保持至消费者可用。读优先和背压延长保持，队满项在当前实现不覆盖旧槽且可静默丢弃；每项至多产生一次延迟后果且保持
    FIFO 顺序。
  oracle: 使用独立 16 项 FIFO/倒计时模型，从接受历史、延迟配置和外部阻塞计算顺序、保持及最早可观察后果；错误对照包括不映射 0→300、计数方向反、覆盖旧槽和重复消费。延迟单位及溢出合同缺失，当前为 inferred/open。
  completion: 正常延迟、1023 上界、16/17 项、阻塞和同拍条件均运行到最后一个可观察后果并额外排空；按身份核对顺序、重复和缺失。不能唯一反推首消费拍或队满策略未确认时保留 OPEN/INCOMPLETE。
  status: active
- id: S-RECENT-MATCH
  requirement: FC-RECENT-MATCH
  stimulus: 复位释放后先等待至少 256 个 ram_hold=0 上升沿。通过真实训练及延迟到期在无教师测试读的空拍形成可区分地址，再用教师训练推进 ptr 0..71 发起查询；定向构造集合异或碰撞、同 tag/不同集合、不同
    tag/同集合、正负 testOffset、26 位下溢与地址第 25 位以上变化的命中/未命中成对控制。查询后继续到教师提交并等待流水响应排空。
  expected: 当前实现用 addr[13:6]^addr[21:14] 选 256 集合、addr[25:14] 为 12 位标签；教师测试先计算 26 位回绕地址减 sign_extend(testOffset)*64，再按同式匹配并在两拍有效流水后保留原
    ptr 与 hit。命中只推进对应候选，未命中不推进，地址第 25 位以上不影响结果；测试读有效时延迟写不推进。
  oracle: 独立 256×12 位表模型与扩展算术计算预期命中及最终教师选择，不读取 SRAM 项；错误对照包括 base+offset 查询、漏 tag 比较和复制位切片。哈希/方向/响应延迟缺独立规格，保持 inferred/open。
  completion: 碰撞、未命中、正负 offset、高位对照和读写竞争均产生可区分教师后果或完整响应，并排空查询。历史不能区分 hit/miss、写阻塞无法观察或合同未确认时对应矩阵项保持 gap。
  status: active
- id: S-TEACHER-PHASE
  requirement: FC-TEACHER-PHASE
  stimulus: 最近表清洁后，用真实训练握手推进 72 个候选 ptr 和最多 50 轮，覆盖复位后首个非教师拍、零命中、单命中、多命中、同分、同一候选 31 次命中、round 49/50、分数 1/2 使能阈值及提交拍仍存在在途测试响应。每次握手使用可区分的训练基址使独立模型能确定测试
    ptr 与命中；阶段结束后继续响应流水并再接受新训练形成候选。
  expected: 复位初值 offset=2、disable=0，下一非教师拍按 score<2 更新 disable；每个接受训练推进一个 ptr 并发测试。命中使 5 位分数饱和加到 31，只有新分数严格大于 best 才替换，同分保持先到。新分数达
    31 或 round 大于 49 触发阶段提交和下一拍阶段结束；所选分数至少为 2 才使能预取。迟到响应不得改最佳、分数或产生额外候选。
  oracle: 独立 72 候选、饱和计数、严格大于替换、round 和阈值模型从接受历史预测最终 offset/disable；错误对照包括 >= 替换、阈值为 1、提前终止和不饱和。不读取内部 ptr、round、分数或 bestOffset；算法合同缺失，保持
    inferred/open。
  completion: 所有列出的结果域均运行到阶段提交与后续候选，或在推断上界内结束，并排空响应。端口不能唯一体现 offset/disable 或缺少独立候选/终止/迟到响应合同时保持 OPEN/UNCERTAIN。
  status: active
- id: S-STUDENT-FILTER
  requirement: FC-STUDENT-FILTER
  stimulus: 先通过教师阶段建立有效四池条目，再在正常训练查询和延迟反馈更新拍覆盖地址 bit 0/63、高 3 位折叠及 addr[49:48] 异或、空表首写、同集合重复置位、四池同步更新、教师阶段结束 clear、学生提交拍 clear
    和 clear 后同集合复用。构造该覆盖差异能改变后续排序或选中 offset 的历史，并在 clear 前后保持其余配置和训练拍一致；不读取 bitmap。
  expected: 正常查询以 addr[11:6] 为位号，以 addr[14:12]^addr[17:15]^...^addr[47:45]^addr[49:48] 形成集合；响应有效且行有效时为对应池的当前覆盖计数。延迟反馈可用时为每个有效池写
    base+sign_extend(offset)*64 的预测位，首次使用集合先清行再置位，后续只置位。阶段结束或提交拍取消查询/更新并清逻辑行有效，复用必须重新首写，不继承旧覆盖。
  oracle: 独立坐标折叠、四张 64x64 位图与四项覆盖模型预测命中、首写、置位、clear 和后续排序；错误对照包括漏折最高位、clear 后复用旧行和提交拍仍写。最终必须映射到外部候选；算法含义无独立资料，保持 inferred/open。
  completion: 所有边界动作都到达可观察排序或输出差异，延迟更新与 clear 排空；不能改变选择且无外部观察的位图内部事件保持 gap。端口结果与推断模型不符时保留失败证据。
  status: active
- id: S-STUDENT-POOL
  requirement: FC-STUDENT-POOL
  stimulus: 从干净教师/学生可观察前态开始，通过真实教师阶段依次提交 0 到 5 个互异 offset，插入重复 offset、空槽、满池、信心或覆盖差异、abs offset 与 signed offset 并列以及教师 issueEnable=0
    的提交。每次阶段后送入下一拍真实训练并观察候选；不读取池 valid、rank 或 victim 槽号。
  expected: 提交仅在教师 issueEnable=1 且 offset 未重复时注入，空槽取最低编号，否则按信心低、上一阶段覆盖低、绝对 offset 大、有符号 offset 小选 victim。学生 best 按当前覆盖高、信心高、绝对
    offset 小、有符号 offset 小；提交时更新信心、滚动覆盖并形成 selectedOffset/selectedEnable，新注入项不在本提交拍立即成为旧选择。完全并列 victim 的物理槽规则只作可达性诊断。
  oracle: 独立四槽排序模型按真实提交历史预测插入、去重、替换、信心、覆盖滚动和最佳 offset，再映射端口候选；错误对照包括置信度按无符号比较、用 raw offset 代替绝对值、victim 方向反和用新注入项立即选择。算法合同缺失，保持
    inferred/open。
  completion: 插入、去重、空槽、满池、各 tie-break、issueEnable=0 和跨阶段选择均形成唯一可辨候选或明确禁用并排空。完全并列 victim 不可达时保留 OPEN 诊断，不以人工内部池状态补覆盖。
  status: active
- id: S-REQ-ACCEPT
  requirement: FC-REQ-ACCEPT
  stimulus: 从清洁复位和清扫后，通过真实训练与已知 issue offset 产生无 ready 的请求缓冲候选，覆盖连续两拍同页不同 offset、隔一拍同页、与活跃槽位 vaddr[49:6]/needT/source 完全相同的三元组、只改变
    needT 或 source、1 到 16 个不同身份以及第 17 项容量压力，并覆盖空缓冲和满载。保持 enable 与反馈门控允许，随后停止训练并排空 TLB 或直接输出。
  expected: 缓冲按最低空槽分配且无外部输入 ready；连续有效输入的页号等于上一输入页时静默丢弃，和活跃槽位完整三元组重复时丢弃，16 槽满时新项丢弃且不覆盖现有身份。其余不同页或完整键项各接受一次并最终在 TLB 请求或 io_req
    输出身份中出现恰一次，禁止重复、覆盖或额外交付。
  oracle: 独立无 ready 接受集合模型按页连续、完整键、容量和对账前态预测接受集合，再以 vaddr/needT/source 与最终输出联合比较；错误对照包括只按 vaddr 去重、用 partial key 或满槽覆盖。丢弃原因只可间接观察，合同缺失，保持
    inferred/open。
  completion: 1..16/17、页连续、完整键差异、空满和排空均按身份结清，额外等待窗口内无输出。两种内部丢弃原因若产生相同外部集合，只声称集合一致；原因和策略合同缺口保留在 M-REQ-ACCEPT-CONTRACT。
  status: active
- id: S-REQ-TLB-FILTER
  requirement: FC-REQ-TLB-FILTER
  stimulus: 通过真实候选形成同页和跨页槽位。同页项等待直接 io_req 输出；跨页项在 io_tlb_req_req_valid 拍记录 vaddr，并按当前推断流水相位送 io_tlb_req_resp_* 与 io_tlb_req_pmp_resp_*，覆盖正常翻译、GPF/PF/AF
    各异常、PMP load、PMP MMIO、PBMT=0/1/2/3、同地址未过滤控制、首次 miss 后成功、连续两次 miss 以及多槽交错。每个实验排空请求与输出。
  expected: 同页候选直接使用候选物理地址且不发 TLB 请求；跨页候选各发一次对应页 vaddr 的请求。非 miss 响应在 GPF/PF/AF、PMP load、PMP MMIO 或 PBMT=1/2 任一成立时丢弃，PBMT=0/3
    且无拒绝时用返回物理地址形成有效输出。首次 miss 经推断重放等待后只重试一次；重放成功形成唯一输出，第二次 miss 终止该槽位且不阻塞其他可输出项。
  oracle: 独立 TLB/PMP 过滤与每请求重放状态机从真实请求和响应采样预测交付/丢弃及请求次数，不读取槽位或响应寄存器；错误对照包括 PBMT 方向反、忽略异常/PMP、首次 miss 不重试或二次再重试。外部时序/ID 合同缺失，结论
    inferred/open。
  completion: 每条过滤原因、同页/跨页、PBMT 保留对照和两次 miss 分支均观察到预期输出、明确过滤或仍是 OPEN 的缺口；所有发出请求按 vaddr 账本结清。响应窗口合同缺失时窗口外探针保持 out-of-domain，不转成正常失败。
  status: active
- id: S-REQ-OUTPUT
  requirement: FC-REQ-OUTPUT
  stimulus: 先使多个同页或 TLB 成功项成为 eligible，覆盖低/高仲裁位置和不同 tag/set/vaddr/needT/source；下游分别驱动 io_req_ready 持续为 1、逐拍脉冲、长停顿后恢复和随机节奏。输入完成后停止新训练，在每个上升沿前采样
    io_req_valid 与六字段，持续到已接受身份全部结清并观察额外静默窗口。
  expected: 每个真实 io_req_valid&&io_req_ready 上升沿仅消费一个槽位并交付同一已接受身份的 tag/set/vaddr/needT/source 与 cdpPfDepth；当前 cdpPfDepth 应为
    2'b00。ready=0 拍不消费，不重复或丢失身份；未被独立模型合法过滤的 accepted 身份恰好出现一次，排空后无额外输出。轮询顺序只作 inferred characterization。
  oracle: 输入接受历史建立 final eligible 集合和完整 payload，按完整身份与次数比较，不读取仲裁 one-hot；错误对照包括按 valid 消费、重复清除、字段错位和遗漏。公平性、固定顺序无合同，保持 open。
  completion: 所有 ready 节奏与多 eligible 样本均逐身份对账并完成有界静默；给出精确输出次数和字段匹配。任何重复、漏项、错误字段或额外输出保留失败证据；仲裁顺序问题单列 gap。
  status: active
- id: S-OUTPUT-STABILITY
  requirement: FC-OUTPUT-STABILITY
  stimulus: 建立至少一个 eligible 项并在上升沿前保持 io_req_ready=0；第一阶段在 eligible 集合不变的多个上升沿逐拍采样 io_req_valid 和六字段，随后恢复 ready。第二阶段在先保持 backpressure
    后通过新训练加入另一 eligible 槽位，再恢复 ready。两阶段都记录首次真实握手和后续排空。
  expected: io_req_ready=0 的所有 stall 拍都不能消费当前项；恢复后每个真实握手只消费一项且无重复。集合不变时当前实现保持选择；集合新增更高优先 eligible 时组合选择是否改变属于开放观察，不以当前 RTL
    行为判为标准稳定协议。
  oracle: 以输入历史与 handshake-only 不变量核对非消费和 exactly-once；对 stalled payload 在集合不变与新增集合两种情况分别记录，合同缺失时不建立 confirmed 稳定 oracle。
  completion: 两类背压均到达真实握手或排空，并保存逐拍 valid/payload 序列；非消费与无重复可比较，集合新增时的稳定性合同未补齐前矩阵项保持 gap，不能称为已通过。
  status: active
- id: S-TLB-PROTOCOL
  requirement: FC-TLB-PROTOCOL
  stimulus: 由多个可区分跨页候选通过真实训练产生并发或顺序 TLB 需求，在每次 io_tlb_req_req_valid 拍记录 vaddr，并在当前推断对齐、提前、延后和乱序时刻分别驱动响应与 PMP 值作为诊断。每个请求最终只以合同允许窗口内的响应用于功能比较；不读取内部
    one-hot 配对状态。
  expected: 每个被接受的跨页候选在合法响应前最多记录一次可归属的请求 vaddr，且 vaddr 低 6 位为 0；对齐窗口内的响应按独立请求账本归属性并决定过滤、重放或交付。提前、延后和乱序探针只记录鲁棒性，不得作为正常功能反例。
  oracle: 先用请求发出与输入历史建立 vaddr 账本，只有存在独立合法窗口时才可判定 response association。无事务 ID 且 PMP 无 valid，当前配置下合同缺失，不能从 RTL 流水反推 confirmed
    oracle。
  completion: 每个真实发出的请求在账本中结清；对齐样本保留完整时间窗口，窗口外样本标 out-of-domain。取得延迟、顺序、outstanding 和 PMP 对齐合同前，协议语义保持 gap。
  status: active
- id: S-RESET-CONTROL
  requirement: FC-RESET-CONTROL
  stimulus: 分别在教师扫描、学生提交、延迟反馈在途、TLB 请求在途和 io_req 背压五类前态拉高 reset，覆盖单拍与多拍脉冲并在不同时钟相位释放；每次释放后注入不同的新训练身份。恢复专项在多个释放相位后保持 ram_hold=0
    至少 256 个上升沿，再以相同独立训练历史运行。整个观察只看顶层握手、valid 和 payload。
  expected: reset 异步撤销 DUT 带复位控制 valid/state；reset=1 及释放后可观察 valid 不得使旧事务伪完成、重复输出或污染新会话。等待完整 256 拍无 hold 清扫后，同等释放历史对新会话应产生一致结果且无旧项残留；valid=0
    的未复位 payload 不解释。
  oracle: 独立边沿/释放相位历史模型隔离旧、新会话并预测顶层撤销与新结果，不读取内部 valid。取消终态和合法恢复窗口没有独立合同，保持 inferred/open。
  completion: 五类在途状态都施加复位并运行新会话，三个以上释放相位完成清扫和同历史排空；无法从端口确认清理或恢复相位合法性时保留 INCOMPLETE/gap，伪完成与残留保留失败证据。
  status: active
- id: S-RESET-SCAN
  requirement: FC-RESET-SCAN
  stimulus: reset 释放后分别等待 0、1、255、256、257 个上升沿启动训练，并令启动历史能形成最近表命中及可区分教师选择；每个相位分别保持清扫期 ram_hold=0 和在 256 拍窗口内令 ram_hold=1。记录真实
    io_train_valid&&io_train_ready、io_tlb_req_req_valid、io_req_valid&&io_req_ready 及教师后果，不读取 SRAM ready 或扫描地址。
  expected: 当前实现释放后每拍推进一个清扫地址，被 hold 阻止的写不重试；256 拍后进入正常读写。顶层 io_train_ready 不反映该清扫窗口，早训练可能在握手后被内部丢弃或受旧数据影响。256/257 拍且 hold=0
    是当前干净 characterize 基线；0/1/255 与 hold=1 不作已确认合法正常域。
  oracle: 独立 256 地址扫描历史模型按释放后拍数与 hold 预测测试读是否可接受和可能后果，不读取 SRAM ready；错误对照包括 255 拍提前完成和 hold 写入后重试。缺独立恢复窗口合同，所有早启动语义 open。
  completion: 五个启动相位乘两种 hold 均运行到请求与学习后果排空并记录可观察映射；256/257 干净基线可作 inferred 比较，早启动与 hold 缺合同前保持 gap。
  status: active
- id: S-SRAM-HOLD
  requirement: FC-SRAM-WRAPPER
  stimulus: 对 bore（256x13）及 bore_1..bore_4（各 64x64）分别通过正常业务路径和外部 ack=1 路径写入互异值；在 ram_hold=0/1 下执行写后读、穿插业务读和写后恢复访问，并翻转 ram_bypass/bp_clken/aux_clk/aux_ckbp/mcp_hold/cgen
    与 array 输入。每次只在已知命令相位后的顶层五组 rdata 或后续业务关切窗口观察，不读取内部 array。
  expected: 当前实现 ram_hold=0 允许写，ram_hold=1 只阻止写而不阻止读或响应流水；被阻止写不得改变后续可见值，恢复后业务访问继续。rdata 没有独立 valid，顶层值只能在已知命令与合法推断窗口内作 characterization；bypass/clock/array
    等控制未参与行为，不得推定为宏契约。
  oracle: 独立每实例存储模型记录写是否被 hold 阻止及相应读窗口，用于对比可见值，不读取内部阵列或 valid；错误对照包括 hold 也阻止读、被阻止写仍生效以及把任意 rdata 变化当完成。缺 wrapper/宏合同，保持
    inferred/open。
  completion: 五组业务写、外部写、hold=0/1、读继续、控制位变化和恢复业务均运行并保存有界窗口。无合法等待上界或读写归属不能唯一判定时保持 INCOMPLETE/gap；推断不一致保留失败证据。
  status: active
- id: S-MBIST-ACCESS
  requirement: FC-MBIST-CONTRACT
  stimulus: 对 bore 和 bore_1..bore_4 分别驱动 ack=0/1、addr 与 addr_rd 异值、256 组 addr[8] 与 64 组 addr[6] 差异、wmask 稀疏/全开、selectedOH=0/1、re/we
    组合、ram_hold=0/1 及 array 输入；另在 ack 切换时制造内部业务候选或写读并发，随后恢复 ack=0 并采集顶层 rdata 与后续业务握手/payload。
  expected: 当前实现 ack=1 选择外部 addr_rd/re/we 并覆盖内部请求，ram_hold 阻断外部写；256x13 路径忽略 addr[8]/wmask/selectedOH，64x64 路径忽略 addr[6] 且仅
    selectedOH=1 采用外部 wmask，array 未参与寻址。rdata 无 valid，所以完成时刻、低功耗位语义和 MBIST/业务并发所有权不作完整功能预期。
  oracle: 只建立控制映射到顶层可观察长度的 characterization 对照，不把未用控制位当已实现，也不从 rdata 变化推完成。缺少宏时序、裁剪、mask 和并发所有权合同，不能形成 confirmed PASS/FAIL
    oracle。
  completion: 五组控制组合和恢复业务均有界执行并保存快照；只有控制映射命中可记 planned 观察，完成时刻与并发所有权保持 gap，未获独立合同时不得关闭整体语义。
  status: active
- id: D-TRAIN-HANDSHAKE-CONTRACT
  requirement: FC-TRAIN-HANDSHAKE
  stimulus: 取得固定版本训练接口合同后，覆盖 ready 的全部内部条件、扫描/队列状态、字段一致性和动态配置合法性。
  expected: 合同补齐前不定义额外 confirmed 预期；当前只以 io_train_valid&&io_train_ready 的可见握手作 inferred characterization。
  oracle: 尚无独立接口合同；聚合 ready 不能证明内部分因。
  completion: 上游与 DUT 接口负责人确认 ready 覆盖与字段协议后，补对应成对实验并复验。
  status: deferred
  reason: 资料模式为 derive，缺训练 ready 与字段一致性合同。
- id: D-TRAIN-CONCURRENT-CONTRACT
  requirement: FC-TRAIN-CONCURRENT
  stimulus: 取得训练并行流水合同后，构造候选、延迟、教师与学生根事务在相同接受沿及差异延迟下的合法历史。
  expected: 合同补齐前不定义四路副作用的更强时序义务；当前只核对 inferable 的并行后果。
  oracle: 尚无独立训练接口/微架构合同。
  completion: 系统与接口负责人提供根事务和流水合同后，逐路核对完成与禁止副作用。
  status: deferred
  reason: 缺训练接口与并行流水时序合同。
- id: D-ISSUE-ADDRESS-CONTRACT
  requirement: FC-ISSUE-CALC
  stimulus: 取得地址算法合同后，构造可达的正、负、边界 offset，4 KiB 页首尾、50/48 位回绕与 tag/set/vaddr 一致性向量。
  expected: 合同补齐前不为零 offset、回绕和字段一致性定义 confirmed 结果；可达正负样本仅作 inferred characterization。
  oracle: 尚无独立地址符号、单位和回绕合同。
  completion: 地址与最近表负责人确认算法和可达域后，补成对合法向量并逐字段复验。
  status: deferred
  reason: 缺地址符号方向、页边界、回绕和零 offset 生产者合同。
- id: D-ISSUE-GATES-CONTRACT
  requirement: FC-ISSUE-GATING
  stimulus: 取得门控和退避合同后，构造连续教师阶段结束、递减、归零、加二、饱和、恢复及动态配置合法序列。
  expected: 合同补齐前不把内部 issue gate 值与阶段结束的反推结果写成 confirmed；当前只表征可从输出区分的准入。
  oracle: 尚无独立门控、退避与动态配置合同。
  completion: 预取配置负责人确认规则并提供可区分观察后，补合法序列并复验。
  status: deferred
  reason: 内部门控值不可直接观察，退避和动态配置合法域无独立合同。
- id: D-FDBK-DEPTH-CONTRACT
  requirement: FC-FDBK-DEPTH
  stimulus: 取得反馈深度与 cdpPfDepth 编码合同后，对四编码使用同一合法历史和相同观察面逐值比较。
  expected: 合同补齐前只保留零/非零门控和常量输出的 characterization，不声称深度传播正确。
  oracle: 尚无反馈深度与输出编码规格。
  completion: 预取配置负责人提供编码、门控和传播合同后，恢复深度语义实验并复验。
  status: deferred
  reason: 缺 io_fdbkDegree 与 cdpPfDepth 的编码和传播合同。
- id: D-DELAY-FEEDBACK-CONTRACT
  requirement: FC-DELAY-FEEDBACK
  stimulus: 取得延迟队列合同后，构造延迟单位、0 映射、首消费相位、16 项满队列及同拍 pop/push 的合法成对序列。
  expected: 合同补齐前不定义首消费和溢出语义；只保留可观察 FIFO 顺序与身份的 inferred characterization。
  oracle: 尚无延迟单位、0→300、溢出与同拍替换合同。
  completion: 上层接口负责人确认单位、首消费、队满和同拍策略后，补 15/16/17 项实验并复验。
  status: deferred
  reason: 延迟单位、0 映射、首消费和队满静默丢弃/同拍替换只有 RTL 依据。
- id: D-RECENT-MATCH-CONTRACT
  requirement: FC-RECENT-MATCH
  stimulus: 取得最近表合同后，构造哈希碰撞、标签匹配、正负 offset、读写竞争和响应流水的命中/未命中成对历史。
  expected: 合同补齐前不定义减 offset 方向和哈希标签的 confirmed 正确性；仅保留推断模型对照。
  oracle: 尚无最近表哈希、标签、查询方向和响应延迟规格。
  completion: 地址与最近表负责人确认编码、方向和流水后，补成对历史并复验。
  status: deferred
  reason: 缺最近表哈希/标签、减 offset 方向和响应延迟合同。
- id: D-TEACHER-PHASE-CONTRACT
  requirement: FC-TEACHER-PHASE
  stimulus: 取得教师算法合同后，构造 72 候选、50 轮、饱和提交、复位默认和提交拍迟到响应的完整合法历史。
  expected: 合同补齐前不把候选表、终止边界、阈值和迟到响应处理升级为 confirmed。
  oracle: 尚无候选表、终止条件和迟到响应归属独立规格。
  completion: 教师算法负责人提供固定版本规范后，补边界拍实验并复验。
  status: deferred
  reason: 缺候选集合、终止、默认值和迟到响应合同。
- id: D-STUDENT-FILTER-CONTRACT
  requirement: FC-STUDENT-FILTER
  stimulus: 取得学生过滤合同后，构造空表首写、高位折叠、bit 0/63、重复、clear 后复用和可唯一反推选择的合法历史。
  expected: 合同补齐前只登记推断折叠、覆盖计数和内部 bitmap 的观察限制。
  oracle: 尚无过滤编码、覆盖含义和可观察映射合同。
  completion: 学生算法负责人确认过滤和覆盖规则并给可观察排序样本后，补边界历史复验。
  status: deferred
  reason: 缺过滤编码与覆盖意图合同，部分内部变化不能映射唯一候选输出。
- id: D-STUDENT-POOL-CONTRACT
  requirement: FC-STUDENT-POOL
  stimulus: 取得学生池合同后，构造插入、去重、替换、best/worst/victim 排序、完全并列可达性和 issueEnable 的合法历史。
  expected: 合同补齐前不把信心编码、abs/signed tie 和 victim 方向升级为 confirmed。
  oracle: 尚无学生池更新、排序、信心和完全并列可达性规格。
  completion: 学生算法负责人确认排名与可达域后，构造可唯一反推 offset 的历史复验。
  status: deferred
  reason: 缺学生池排序合同，且完全并列 victim 当前无合法可达生产者。
- id: D-REQ-ACCEPT-CONTRACT
  requirement: FC-REQ-ACCEPT
  stimulus: 取得请求缓冲入口合同后，构造连续页、完整键重复、容量满载及多种丢弃原因可区分的合法序列。
  expected: 合同补齐前只比较最终接受集合，不把无 ready 静默丢弃原因和容量策略当作 confirmed。
  oracle: 尚无连续页、去重键、容量和丢弃策略的独立合同。
  completion: 请求缓冲上游与设计负责人确认入口合同并提供可区分观察后，补满槽与同拍序列复验。
  status: deferred
  reason: 无输入 ready/丢弃指示，现有端口不能单独确认丢弃原因和容量策略。
- id: D-REQ-TLB-FILTER-CONTRACT
  requirement: FC-REQ-TLB-FILTER
  stimulus: 取得 TLB/PMP/PBMT 协议后，构造响应延迟/顺序/outstanding、PMP 对齐、过滤优先级和多次 miss 重放的合法组合。
  expected: 合同补齐前不定义多 outstanding 归属和过滤优先级；仅确定当前可观察窗口内的 characterization。
  oracle: 尚无 TLB/PMP 响应时序、顺序、outstanding、PMP 对齐和过滤优先级合同。
  completion: TLB/PMP 接口负责人提供协议后，补交错请求、重放相位和成对过滤实验复验。
  status: deferred
  reason: 无请求 ID 且 PMP 无独立 valid，合法响应窗口和过滤优先级未确认。
- id: D-REQ-OUTPUT-CONTRACT
  requirement: FC-REQ-OUTPUT
  stimulus: 取得输出协议后，构造低/高仲裁位置、连续背压、脉冲 ready 和新增 eligible 下的公平性与顺序序列。
  expected: 合同补齐前只核对完整字段与 exactly-once，不把当前轮询次序规定为 confirmed 公平性。
  oracle: 尚无下游输出顺序和公平性合同。
  completion: 下游接口负责人确认仲裁要求后，补低/高半区与背压后优先级实验复验。
  status: deferred
  reason: 缺输出顺序和公平性合同。
- id: D-OUTPUT-STABILITY-CONTRACT
  requirement: FC-OUTPUT-STABILITY
  stimulus: 取得 ready/valid 稳定性合同后，分别在 eligible 集合不变和背压中新增高优先项时逐拍记录完整 stall payload。
  expected: 合同补齐前不定义 stalled payload 必须稳定；当前只保留两种观察。
  oracle: 尚无下游 ready/valid 稳定合同。
  completion: 下游总线接口负责人确认 stall 义务后，完成稳定集合与新增集合成对实验复验。
  status: deferred
  reason: 缺 ready/valid stalled payload 稳定性合同。
- id: D-TLB-PROTOCOL-CONTRACT
  requirement: FC-TLB-PROTOCOL
  stimulus: 取得 TLB/PMP 协议后，构造并发请求、固定或可变延迟、乱序响应以及不同 PMP 采样拍的合法历史。
  expected: 合同补齐前不证明响应归属、PMP 对齐和多 outstanding 正确性；窗口外探针保持 out-of-domain。
  oracle: 尚无响应延迟、顺序、outstanding 与 PMP 对齐合同。
  completion: TLB/PMP 接口负责人提供协议后，以请求 vaddr 账本追踪并复验所有合法响应域。
  status: deferred
  reason: 接口无事务 ID 或 PMP valid，缺合法协议合同。
- id: D-RESET-CONTROL-CONTRACT
  requirement: FC-RESET-CONTROL
  stimulus: 取得复位恢复合同后，在五类在途状态施加复位，覆盖释放相位、取消终态与新会话恢复。
  expected: 合同补齐前不确认子模块取消终态和合法释放相位；只保留可观察顶层撤销与新会话 characterization。
  oracle: 尚无复位取消、释放相位和恢复窗口合同。
  completion: DUT 复位负责人确认恢复窗口或导出完成状态后，补在途复位与恢复成对实验复验。
  status: deferred
  reason: 顶层 ready 不反映清扫，缺复位取消终态和恢复窗口合同。
- id: D-RESET-SCAN-CONTRACT
  requirement: FC-RESET-SCAN
  stimulus: 取得清扫合同后，覆盖释放后 0/1/255/256/257 拍启动与清扫期 ram_hold=0/1 的合法和非合法边界。
  expected: 合同补齐前不把早启动或 hold 跳过写视为已确认正常功能；只作推断影响表征。
  oracle: 尚无清扫窗口、hold 跳过写和可观察完成状态合同。
  completion: DUT 复位负责人确认合法启动窗口、hold 义务或导出完成信号后，补相位×hold 实验复验。
  status: deferred
  reason: 早训练和 ram_hold 跳过清扫写的系统语义未确认。
- id: D-SRAM-HOLD-CONTRACT
  requirement: FC-SRAM-WRAPPER
  stimulus: 取得 SRAM wrapper/宏合同后，覆盖五组 rdata 完成拍、合法等待上界、hold 范围、未用控制位和业务恢复。
  expected: 合同补齐前不定义精确完成拍和控制位适用性；当前只作有界可见值表征。
  oracle: 尚无 wrapper/宏读写延迟、rdata 完成和 hold 范围合同。
  completion: 存储接口负责人确认时序与 hold 合同后，补五组成对实验复验。
  status: deferred
  reason: rdata 无 valid，且缺 wrapper/宏时序、合法等待上界和未用控制合同。
- id: D-MBIST-ACCESS-CONTRACT
  requirement: FC-MBIST-CONTRACT
  stimulus: 取得 MBIST 宏协议后，覆盖地址/array/mask 裁剪、低功耗控制、完成时刻及与内部业务并发所有权。
  expected: 合同补齐前不定义 MBIST 完成拍、控制裁剪或并发隔离；只保留有限控制映射表征。
  oracle: 尚无 MBIST 宏时序、裁剪、完成与并发所有权合同。
  completion: 存储与 MBIST 负责人提供宏合同后，补外部与内部业务并发和各控制成对实验复验。
  status: deferred
  reason: 缺 MBIST 宏时序、地址/掩码/array 裁剪、低功耗和并发所有权合同。
```

## 缺口、关闭条件与残余

以下缺口来自启动时缺少独立材料、外部协议和可观察完成条件，不能通过账目标签或总结果一致关闭。

| 缺口 | 涉及要求/场景 | 缺什么及影响 | 关闭条件与承接方 |
| --- | --- | --- | --- |
| 全部功能语义无独立来源 | 19 条 `FC-*` | 只能做 RTL characterization，不能形成 `confirmed` oracle | 设计与系统负责人提供固定版本接口/算法资料，重新 inspect 后按影响复验 |
| 训练 ready 与配置协议 | `FC-TRAIN-*`、`FC-ISSUE-GATING` | 聚合 ready 不反映清扫/队满；字段一致性、动态配置和退避意图未知 | 上游和 DUT 接口负责人确认 ready、配置拍关系与合法切换 |
| offset 与近期表算法 | `FC-ISSUE-CALC`、`FC-RECENT-MATCH` | 符号方向、页边界、回绕、减 offset 查询和标签公式无外部合同 | 地址/近期表负责人确认单位、符号、回绕、哈希和流水义务 |
| 反馈深度与延迟队列 | `FC-FDBK-DEPTH`、`FC-DELAY-FEEDBACK` | `cdpPfDepth` 常量、1/2/3 语义、0→300、单位和队满静默丢弃未确认 | 预取配置/上层接口负责人确认深度编码、延迟单位、溢出和同拍策略 |
| 教师与学生算法 | `FC-TEACHER-PHASE`、`FC-STUDENT-*` | 72 候选、50 轮、迟到响应、过滤折叠、信心和排序意图未知 | 算法负责人确认固定候选表、终止、过滤和池规则，并给可唯一观察样本 |
| TLB/PMP/PBMT 协议 | `FC-REQ-TLB-FILTER`、`FC-TLB-PROTOCOL` | 无请求 ID、PMP 无 valid，响应窗口/顺序/outstanding 未知 | TLB/PMP 接口负责人提供协议；窗口外探针继续 out-of-domain |
| 输出稳定性与仲裁顺序 | `FC-OUTPUT-STABILITY`、`FC-REQ-OUTPUT` | stalled payload 是否稳定及轮询公平性无合同 | 总线下游负责人确认 ready/valid 稳定和顺序要求后做新增 eligible 成对实验 |
| 复位清扫与恢复窗口 | `FC-RESET-CONTROL`、`FC-RESET-SCAN` | 顶层无扫描完成信号，早训练和 hold 跳过合法性未知 | DUT/系统复位负责人确认恢复窗口或导出完成状态 |
| SRAM/MBIST 时序与所有权 | `FC-SRAM-WRAPPER`、`FC-MBIST-CONTRACT` | rdata 无 valid，部分地址/mask/array/低功耗控制未使用，并发所有权未定义 | 存储/MBIST 负责人提供宏时序、裁剪、mask、完成与并发隔离合同 |
| 不可达诊断 | `CK-ISSUE-ADDRESS.zero`、`CK-ISSUE-ADDRESS same_page_direct×zero`、`CK-STUDENT-POOL tie_victim_high_slot` | 当前合法复位历史不能产生零 offset；教师注入去重也使完全并列 victim 不可达 | 保留 OPEN 与覆盖诊断，不填造刺激；若独立合同要求可达性，补生产者或重新设计观察后再复验 |

本阶段退出时仍没有本轮受管构建、仿真、覆盖或交付结果。后续执行阶段必须使用本工作区新结果复验全部 active 场景，并对 gap 逐项保留真实状态；原始行覆盖率必须严格大于 60%，99/99/90 目标、功能目标和全部真实 `FAIL/ERROR/XFAIL/SKIP/UNCERTAIN` 均不得因本规划文档而改变。
