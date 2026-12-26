
# NewLoadUnit 验证规格

本文件是 NewLoadUnit 在 document_mode=derive 下的验证规格（阶段 4-functional_specification_refine）。本阶段只完成行为族 × 结果域矩阵、场景处置、独立 oracle 来源与完成义务；不填写尚未执行的 pass/fail，实际结果由后续同轮真实原生运行给出。全部场景的 oracle 当前均为 inferred 或 open，不冒充 confirmed；planned 表示计划而非 PASS，gap/deferred 表示尚未具备可判定独立判据或观察条件。

## 范围、依据等级与独立 oracle 来源

本规格沿用 ut_project/docs/spec/design/NewLoadUnit.md 的 14 个 behavior_groups、26 条 requirements 与 26 个 checkpoints，以及 ut_project/docs/spec/verification/NewLoadUnit-line-map.md 的逐行映射。输入盘点（ut_project/results/input_inventory.json）的 documents 为空，启动时未提供独立 owner 签核合同或子合同，因此没有任何场景可以把 oracle 标为 confirmed。

| 来源 | 可支持的内容 | 依据等级 | 适用范围与限制 |
|---|---|---|---|
| NewLoadUnit/design__new-load-unit.md | 模块边界、真实层次、时序摘要、输出分组与功能点 | inferred | 验证侧摘要，非设计 owner 签核；基线版本匹配仍 open |
| NewLoadUnit/design__README.md | 工程范围、层次、合同索引、已知问题与确认状态 | inferred | 文件与层次事实可核对；行为合同与基线映射需 owner 确认 |
| NewLoadUnit/verification__README.md | 历史范围、当前问题、完成条件与外部代理边界 | inferred/open | 历史结果不构成当前基线证据；软件预取写回历史 FAIL 未归因 |
| NewLoadUnit/NewLoadUnit.sv 与 8 个编译子模块 | 实际端口方向/位宽、模块实例化与候选组合行为 | inferred | 只作结构与候选行为来源，不能自证正确性，不作独立 oracle |
| NewLoadUnit/NewLoadUnit.scala、MemBlock.scala | Chisel 源定义与实例化位置参考 | inferred | 参考来源，不作为独立 oracle |
| ut_project/results/input_inventory.json | 静态端口计数与分组 | 静态事实 | 仅支持 R-PORT-01 计数对账；273 vs 276 差异仍 open |
| 待提供的 load-s0..s4/datapath/arbiter/trigger 子合同、gaps/manifest 与 owner 签核 | 独立 expected 与合法输入域 | 未提供（open） | 未取得前相关场景保持 gap，仅记录 reached |

独立 oracle 的建立原则：expected 必须来自输入事务身份/数据历史、设计摘要中的候选规则与独立算法，不得读取 DUT 内部状态或照抄 RTL 边界表达式；同一规则在模型与 RTL 同源时需用错误算法与成对控制反查。由于当前缺独立合同，所有 planned 场景在 owner 确认前只记录 reached，不宣称已 checked。

## 行为划分、接口角色与合法输入域

上游与外部接口角色（只说明协议接口职责，不把整机行为当成本层观察）：上游发射代理在 io_ldin_valid/io_ldin_ready 握手沿经 io_ldin_* 送合法 load；重放代理在 io_replay_valid/io_replay_ready 握手沿经 io_replay_* 送 replay；ROB redirect 源经 io_redirect_valid/io_redirect_* 送取消；TLB/MMU 响应代理在 beat 位于 S1 的拍经 io_tlb_resp_* 给响应；DCache 响应代理与 LSQ/Sbuffer/uncache/MSHR/TLD forward 代理在 beat 位于 S2 的拍给响应；PMP/CSR 配置源驱动 io_pmp_*、io_csrCtrl_*、io_csrTrigger_*；StoreUnit nuke 查询源驱动 io_staNukeQueryReq_*、io_staS2HeadNukeQueryReq_*；RAR/RAW 查询响应源驱动 io_rarNukeQuery_resp_*、io_rawNukeQuery_resp_*。下游消费者包括 ROB、整数/浮点 RF、LQ、向量 RF/V0、预取训练器与性能观察，只观察顶层导出输出，不证明外部子系统正确性。

合法输入域前提（候选，部分 open）：TLB 响应须在 beat 位于 S1 的拍给出；DCache 与 forward 响应须在 beat 位于 S2 的拍给出；redirect 可在任意拍给出；io_tldForward_0_s2Resp_valid 与 io_tldForward_1_s2Resp_valid 每拍至多一个有效（父级断言 NewLoadUnit.sv:1123-1126，非顶层输出）。未提供完整 producer 合同的编码维度包括 fuOpType/size/entrance/pftType 合法枚举、replay 的 lqIdx 年龄与撤销点、CSR trigger 四槽编码、PMP/uncache 许可、DCache denied/corrupt/error 与 forward invalid 合法域；缺合同前端口压力只代表端口可达，不代表生产可达，不得作为功能反例或 PASS 依据。

观察边界：只采样实际导出的顶层端口，不读取 DUT 内部信号；align、unalignHead、pbmt、tlbAccessResult、troubleMaker、shouldFastReplay、pipeOutValid 与内部 unalignTail/fastReplay 握手均无顶层端口（OBS-13），只能经导出后果观察。OBS-1..13 的裁剪/宽度/常量字段保持未证明，见 design 规格与下文残余表。

## 类别 × 适用结果域矩阵

下表按行为类别 × 适用结果域逐格处置。格内状态只使用 planned/gap/na/out-of-domain；planned 是计划而非 PASS，gap 写缺项与补法，na 表示该结果域对本类别不适用，out-of-domain 表示由外部承接。

| 类别/行为组 | 正常完成 | 故障与异常 | 重放与背压 | 取消与复位 | 观察与结构 | 出域承接 |
|---|---|---|---|---|---|---|
| G-RST 时钟/复位/流水基线 | gap S-RST-02-PIPE | na | na | planned S-RST-01-POR；gap S-RST-01-INFLIGHT | na | na |
| G-PORT 接口面/责任边界/合法域 | na | na | na | na | planned S-PORT-01-STATIC、S-PORT-02-DIFF；gap 273vs276、S-PORT-03-LEGAL 合法域 | out-of-domain 外部 LSQ/DCache/TLB/PMP/ROB/CSR 子系统正确性 |
| G-S0 仲裁/地址/请求 | planned S-S0-01-ARB、S-S0-02-ADDR | na | planned S-S0-01-BACKPRESSURE；gap S-S0-01-LOPRIO、S-S0-03-REQ | na | gap S-S0-02-ADDR 跨 bank 合法编码 | na |
| G-WB 写回/数据通路/DCache 错误 | planned S-WB-01-SCALAR、S-WB-01-FP、S-WB-02-MERGE；gap S-WB-02-EXT | gap S-WB-01-EXC、S-WB-03-DCERR | gap S-WB-01-WAKEUP、S-WB-03-DCERR | gap S-WB-01-WAKEUP | gap OBS-5/OBS-6 | na |
| G-TAIL 未对齐 head/tail 合并 | gap S-TAIL-01 | na | gap S-TAIL-01 | gap S-TAIL-01 | gap 内部 unalignTail/S4 环回不可观察 | na |
| G-REPLAY replay/fastReplay | planned S-REPLAY-01-HIPRIO | na | gap S-REPLAY-01-LOPRIO、S-REPLAY-02-FAST、S-REPLAY-03-SPECIAL | gap S-REPLAY-03-SPECIAL | gap 内部 shouldFastReplay/fastReplay 反馈不可观察 | na |
| G-KILL redirect 取消 | planned S-KILL-01-NOMATCH | na | na | planned S-KILL-01-BASIC；gap S-KILL-01-DELAY、S-KILL-01-KILLCOND | na | na |
| G-TLB TLB 响应/异常/hint | planned S-TLB-01-HIT | planned S-TLB-01-FAULT | planned S-TLB-01-MISS；gap S-TLB-01-NOQUERY | na | gap OBS-10 pmp_addr 语义与内部 pbmt/tlbAccessResult | na |
| G-FWD/UNCACHE forward/NC/MMIO | gap S-FWD-01-FORWARD、S-UNCACHE-01-NC、S-UNCACHE-01-MMIO | gap S-FWD-01-CLASS、S-FWD-01-CAUSE、S-UNCACHE-01-MMIO | gap S-UNCACHE-01-NC、S-FWD-01-ROLLBACK | na | gap OBS-6 cause 7/12、OBS-10 | na |
| G-VEC 向量写回 | planned S-VEC-01 | na | na | na | gap S-VEC-01 OBS-7/OBS-8 | na |
| G-TRIG trigger 匹配/bp | gap S-TRIG-01-MATCH | gap S-TRIG-01-NOQUERY、S-TRIG-01-ISVEC | na | na | gap OBS-12 lqWrite 无 trigger 字段 | na |
| G-NUKE nuke 查询/rollback | gap S-NUKE-01-QUERY、S-NUKE-02-STA | gap S-NUKE-01-QUERY | gap S-NUKE-02-STA | gap S-NUKE-01-QUERY rollback/revoke | gap 历史 LSU-S3-KILL-WB-001、LSU-MATCHINV-CAUSE-001 未复验 | na |
| G-PERF/PREFETCH 训练/计数/预取写回 | planned S-PERF-01-TRAIN、S-PERF-01-SWINSTR、S-PREFETCH-01-HW；gap S-PREFETCH-01-SW | na | na | na | gap S-PERF-01-PERF 事件定义、OBS-1..4 未导出 | na |
| G-OBS 观察精度与缺口 | na | na | na | na | planned S-OBS-01-STATIC；gap OBS-1..13 关闭依据 | out-of-domain 消费者/提供方关闭依据 |

## 场景与检查点映射

下表把每个场景关联到已声明 requirement 与 checkpoint；状态为 active 的场景计划在后续阶段实现真实原生驱动、观察与独立比较，deferred 场景保留入口等待合同。planned/gap 仅表示计划或缺口，不代表已运行。

| 场景 ID | 要求 | 检查点 | 场景状态 | oracle 依据等级 | 结果域 |
|---|---|---|---|---|---|
| S-RST-01-POR | R-RST-01 | C-RST-01 | active | inferred | 复位清零与释放 |
| S-RST-01-INFLIGHT | R-RST-01 | C-RST-01 | deferred | inferred | 在途复位取消 |
| S-RST-02-PIPE | R-RST-02 | C-RST-02 | active | open | 流水拍位 |
| S-PORT-01-STATIC | R-PORT-01 | C-PORT-01 | active | inferred | 静态端口对账 |
| S-PORT-02-DIFF | R-PORT-02 | C-PORT-02 | active | open | 静态差集对账 |
| S-PORT-03-LEGAL | R-PORT-03 | C-PORT-03 | active | open | 合法响应域 |
| S-S0-01-ARB | R-S0-01 | C-S0-01 | active | inferred | 仲裁优先级与门控 |
| S-S0-01-LOPRIO | R-S0-01 | C-S0-01 | active | inferred | 低优先级 replay 边界 |
| S-S0-01-BACKPRESSURE | R-S0-01 | C-S0-01 | active | inferred | 反压 |
| S-S0-02-ADDR | R-S0-02 | C-S0-02 | active | inferred | 地址/掩码/对齐 |
| S-S0-03-REQ | R-S0-03 | C-S0-03 | active | inferred | 请求发射与唤醒 |
| S-WB-01-SCALAR | R-WB-01 | C-WB-01 | active | inferred | 标量写回 |
| S-WB-01-FP | R-WB-01 | C-WB-01 | active | inferred | 浮点写回 |
| S-WB-01-EXC | R-WB-01 | C-WB-01 | active | inferred | 异常写回 |
| S-WB-01-WAKEUP | R-WB-01 | C-WB-01 | active | inferred | wakeup/cancel |
| S-WB-02-MERGE | R-WB-02 | C-WB-02 | active | inferred | 逐字节 forward 合并 |
| S-WB-02-EXT | R-WB-02 | C-WB-02 | active | inferred | 扩展/NaN boxing |
| S-WB-03-DCERR | R-WB-03 | C-WB-03 | active | inferred | DCache 错误/ecc replay |
| S-TAIL-01 | R-TAIL-01 | C-TAIL-01 | active | inferred | tail 环回合并 |
| S-REPLAY-01-HIPRIO | R-REPLAY-01 | C-REPLAY-01 | active | inferred | 高优先级 replay |
| S-REPLAY-01-LOPRIO | R-REPLAY-01 | C-REPLAY-01 | active | inferred | 低优先级 replay |
| S-REPLAY-02-FAST | R-REPLAY-02 | C-REPLAY-02 | active | inferred | fastReplay 与仲裁 |
| S-REPLAY-03-SPECIAL | R-REPLAY-03 | C-REPLAY-03 | active | inferred | specialModeReplay |
| S-KILL-01-BASIC | R-KILL-01 | C-KILL-01 | active | inferred | 匹配 redirect 取消 |
| S-KILL-01-NOMATCH | R-KILL-01 | C-KILL-01 | active | inferred | 不匹配 redirect |
| S-KILL-01-DELAY | R-KILL-01 | C-KILL-01 | active | inferred | 延迟 redirect |
| S-KILL-01-KILLCOND | R-KILL-01 | C-KILL-01 | active | inferred | kill 条件 |
| S-TLB-01-HIT | R-TLB-01 | C-TLB-01 | active | inferred | TLB hit |
| S-TLB-01-MISS | R-TLB-01 | C-TLB-01 | active | inferred | TLB miss |
| S-TLB-01-FAULT | R-TLB-01 | C-TLB-01 | active | inferred | TLB fault 异常 |
| S-TLB-01-NOQUERY | R-TLB-01 | C-TLB-01 | active | inferred | noQuery |
| S-FWD-01-CLASS | R-FWD-01 | C-FWD-01 | active | inferred | NC/MMIO 分类 |
| S-FWD-01-FORWARD | R-FWD-01 | C-FWD-01 | active | inferred | forward 数据与 invalid |
| S-FWD-01-CAUSE | R-FWD-01 | C-FWD-01 | active | inferred | cause 编码 |
| S-FWD-01-ROLLBACK | R-FWD-01 | C-FWD-01 | active | inferred | matchInvalid rollback |
| S-UNCACHE-01-NC | R-UNCACHE-01 | C-UNCACHE-01 | active | inferred | NC replay |
| S-UNCACHE-01-MMIO | R-UNCACHE-01 | C-UNCACHE-01 | active | inferred | MMIO replay |
| S-VEC-01 | R-VEC-01 | C-VEC-01 | active | inferred | 向量写回 |
| S-TRIG-01-MATCH | R-TRIG-01 | C-TRIG-01 | active | inferred | trigger 匹配/bp |
| S-TRIG-01-NOQUERY | R-TRIG-01 | C-TRIG-01 | active | inferred | noQuery trigger |
| S-TRIG-01-ISVEC | R-TRIG-01 | C-TRIG-01 | active | inferred | isPrf/向量步进 |
| S-NUKE-01-QUERY | R-NUKE-01 | C-NUKE-01 | active | inferred | rar/raw 查询/rollback |
| S-NUKE-02-STA | R-NUKE-02 | C-NUKE-02 | active | inferred | sta nuke 匹配 |
| S-PERF-01-TRAIN | R-PERF-01 | C-PERF-01 | active | inferred | 预取训练 |
| S-PERF-01-SWINSTR | R-PERF-01 | C-PERF-01 | active | inferred | 软件预取分类 |
| S-PERF-01-PERF | R-PERF-01 | C-PERF-01 | active | inferred | 性能计数 |
| S-PREFETCH-01-HW | R-PREFETCH-01 | C-PREFETCH-01 | active | open | 硬件预取写回抑制 |
| S-PREFETCH-01-SW | R-PREFETCH-01 | C-PREFETCH-01 | active | open | 软件预取写回 |
| S-OBS-01-STATIC | R-OBS-01 | C-OBS-01 | active | open | 观察精度对账 |

## 未分类项、open 项回应与残余

功能条目未分类项：无。design 规格的 14 个 behavior_groups、26 条 requirements 与 26 个 checkpoints 均已在上面矩阵与场景中承接，不使用“其他”兜底。来源侧未分类残余是未随工作区提供的 load-s0.md、load-s1.md、load-s2.md、load-s3.md、load-s4.md、load-datapath.md、load-arbiter.md、gaps/load_*.json、manifest/baseline.json、manifest/toolchain.json 与旧工程 testbenches/new_load_unit/；它们保持 open，不能当作已覆盖或已排除。

已登记 open 项在本规格中的回应与承接如下：

| 编号 | open 项 | 影响场景 | 本规格处置与 next_action |
|---|---|---|---|
| R1 | 权威基线与 elaboration 配置不一致 | 全部场景 | 所有 oracle 仅按候选规则比较，owner 确认提交号与配置后重审 expected；不按 RTL 静默改要求 |
| R2 | 输出数量 276 vs 273 | S-PORT-01-STATIC、S-OBS-01-STATIC | 保留 276 实测与 273 文档差异为 gap；提供方逐组核对并确认是否全部 276 输出纳入检查 |
| R3 | 缺 load-* 子合同与设计 owner 签核 | 全部 gap 场景 | 未提供前保持 inferred/open 与 gap，仅记录 reached；请提供本地独立资料后重启确认 |
| R4 | 外部 producer/consumer 合法域不完整 | S-PORT-03-LEGAL、S-S0-02-ADDR、S-S0-03-REQ、S-REPLAY-*、S-TRIG-*、S-NUKE-02-STA | 端口压力只记边界，不冒充生产可达；请提供 LSQ/DCache/TLB/PMP/ROB/CSR 合同或确认受限合法域 |
| R5 | 同源 oracle 风险 | 全部场景 | 后续模型使用独立算法/ISA/微架构语义，并做错误算法负对照与成对控制；不读取 DUT 内部或照抄 RTL |
| R6 | 复杂时序、环回与取消边界 | S-RST-02-PIPE、S-TAIL-01、S-REPLAY-02-FAST、S-KILL-01-DELAY | 保持 gap 等待 owner 时序合同；后续用定向边界与可复现随机补组合 |
| R7 | 原生构建配方尚未登记 | 全部需运行场景 | 后续构建阶段按真实 9 个 SV 文件与 top NewLoadUnit 配置，不绕过 BuildToffeeDUT |
| R8 | 历史问题未在当前基线复验 | S-NUKE-01-QUERY、S-NUKE-02-STA、S-PERF-01-PERF、S-PREFETCH-01-SW | 当前基线重新构建运行，保留真实 FAIL 并归因，不用旧 PASS 替代 |
| R9 | 覆盖目标与观察不足 | 全部场景与 OBS 缺口 | 后续建立可追溯功能覆盖与原生 line/branch/toggle 审阅，逐零归因，不以 bin 命中替代 reached/checked |

观察缺口 OBS-1..13 的回应（均保持 open，不计 PASS）：

| 缺口 | 内容 | 关联场景 | 关闭条件与承接 |
|---|---|---|---|
| OBS-1 | prefetchReq 未导出 | S-OBS-01-STATIC、S-PREFETCH-01-* | 提供方确认裁剪或补充端口；硬件预取请求注入不可驱动 |
| OBS-2 | debugInfo/topDownInfo 未导出 | S-OBS-01-STATIC、S-UNCACHE-01-* | 提供方确认裁剪或补充端口；仅 debugInfo_isMMIO/isNCIO 可观察 |
| OBS-3 | perfRobHeadPtr/perfLqHeadPtr/perfLqFull/perfMdpAddr 未导出 | S-OBS-01-STATIC、S-PERF-01-PERF | 提供方确认裁剪；相关性能事件/地址不可观察或驱动 |
| OBS-4 | sourceExecuteFailRobHead 未导出 | S-OBS-01-STATIC | 提供方确认裁剪；本端口面不可观察 |
| OBS-5 | exceptionVec 仅导出 10 位子集 | S-WB-01-EXC、S-OBS-01-STATIC | ROB/LQ 消费者合同确认未导出位无需本层输出 |
| OBS-6 | LQ cause 7/12 恒 0 且端口存在 | S-FWD-01-CAUSE、S-OBS-01-STATIC | 消费者/提供方确认 cause 7/12 定义；未确认前不计已检查 |
| OBS-7 | V0 写回仅 64 位而内部 128 位 | S-VEC-01、S-OBS-01-STATIC | 向量 RF/V0 消费者合同确认低 64 位依据；高 64 位不可见 |
| OBS-8 | vldS3WakeUp_pdest 7 位 vs vldout_pdest 8 位 | S-VEC-01、S-OBS-01-STATIC | 向量发射队列消费者合同确认 preg 宽度与高位裁剪 |
| OBS-9 | ldout_toRob 无 vaddr/paddr/data | S-WB-01-SCALAR、S-OBS-01-STATIC | ROB 消费者合同确认是否只读 robIdx/exception/trigger |
| OBS-10 | tlb_req_bits_pmp_addr 接 s1.io_tlbPAddr | S-TLB-01-NOQUERY、S-FWD-01-CLASS | TLB/PMP 消费者合同确认 pmp_addr 是否等于 paddr |
| OBS-11 | 276 vs 273 输出数量差异 | S-PORT-01-STATIC、S-OBS-01-STATIC | 提供方逐组核对并确认检查范围 |
| OBS-12 | io_lqWrite 无 trigger 字段 | S-TRIG-01-MATCH、S-OBS-01-STATIC | LQ 消费者合同确认不需要或补充导出端口 |
| OBS-13 | 内部 align/unalignHead/pbmt/tlbAccessResult/troubleMaker/shouldFastReplay/pipeOutValid 非顶层端口 | 全部运行场景 | 提供方确认无需直接观察或增加观察路径；只记录导出后果 reached |

## 独立 oracle、禁止副作用与完成义务

独立 oracle 来源表（与上文依据等级一致）：输入事务历史（在输入侧建立的 robIdx、lqIdx、vaddr、mask、数据字节身份，不来自 DUT 返回标签）；设计摘要中的候选规则（design__new-load-unit.md 的层次、时序与功能摘要，inferred）；输入盘点静态端口清单（仅结构计数）；待提供的 load-* 子合同与 owner 签核（未提供，open）。任何场景不得读取 DUT 内部状态、子模块内部信号或把 RTL 表达式照抄成 expected；planned 场景在独立合同缺失期间只记录 reached，不宣称 checked 或 PASS。

采样与事务语义约定：所有时序在 clock 上升沿判定，复位为异步高有效并在置位瞬间与释放后沿检查；握手类事务只在 valid && ready 的上升沿记为接受/完成（io_ldin、io_replay、io_rrBankConflictFastReplay candidate/grant、TLB/DCache/forward 响应按各自 valid 拍采样）；组合传播类输出（S0 同拍请求、S2 组合分类、S3 写回组合输出）在接受/采样同拍观察；单周期事件类（redirect kill、kill 输出、revokeLastCycle、预取训练提示、swInstrPrefetch）在有效拍检查；保持电平类（reset、io_dcache_req_ready 反压期间、valid 保持）按连续拍窗口检查。不得用测试 API 名称代替上述信号，也不把上游整机行为当成本层观察。

禁止副作用：每个已接受 beat 必须恰好结清一次（产生预期写回/LQ 写/异常/rollback，或被预期 kill/replay 抑制）；禁止出现预期之外的有效写回、重复 LQ 写（尤其未对齐 tail 合并）、被 kill/reset 后的残留写回、额外 exceptionInfo/rollback/cancel/wakeup、额外预取训练/性能计数脉冲、以及被反压 beat 进入流水。所有在途 beat 需在有限观察窗口内对账，窗口内无额外有效响应。

完成义务：每场景需 (1) 在真实原生 NewLoadUnit 上由合法前态与合法激励驱动；(2) 在声明输出端口取得真实观察快照；(3) 与独立 expected 逐字段比较；(4) 核对已接受与已结清 beat 的身份对账及无额外副作用；(5) 记录 reached/checked 状态与未证明残余。场景标签、bin 命中、退出码 0 与有限观察窗口本身不构成 PASS。

## 大空间抽样策略与定向理由

DUT 顶层 672 端口（396 输入、276 输出），完整笛卡尔积不可行，也不要求全组合。采用定向边界与关键交叉优先、受限随机补充大空间的两层策略：

- 地址/对齐：vaddr[3:0] 取 0、1、7、8、15 与跨 16B bank 边界，src_0/imm 正负与进位回绕；理由是对齐分类、mask、is128Req 与 tail 注入的分界点。
- 仲裁/重放：ldin 与 replay 高/低优先级同时竞争、dcache_req_ready 0/1/多拍反压、entrance[1] 与 lqIdx flag/value 四类比较边界；理由是固定优先级与反压接受边界。
- 取消：beat 位于 S1/S2/S3 × redirect 匹配/不匹配 × level/isFormer × 延迟 0/1/2 拍 × entrance[0] 限定；理由是三级取消与延迟 redirect 的高风险交叉。
- TLB：hit/miss/noQuery × pf/af/gpf × pbmt 0/1/2 × pmp_ld/instr/mmio × tlbHint id/full；理由是异常映射、paddr 选择与 NC/MMIO 分类依赖。
- Forward/数据：各来源单独生效与优先级反转成对样本（SQ > uncacheNC > Sbuffer > MSHR > TLD > rawData）、mask 交集/全覆盖/空覆盖边界、bankOffset 与 fuOpType/fpWen 组合；理由是逐字节优先级与扩展/NaN boxing 易同源漏检。
- 未对齐 tail：head offset 靠近 16B 边界的多组 size/vaddr；理由是 tail 注入、环回与单次合并写回。
- Trigger：四槽匹配/不匹配 × action ∈ {0,1,A,其它} × noQuery × isPrf/isVectorUnitStride × chain；理由是 bp 异常与 trigger 传播的可观察差异。
- Nuke/RAR/RAW：staNukeQueryReq/staS2HeadNukeQueryReq 匹配/不匹配 × matchType 2/其它 × robIdx 年龄 × mask 交集 × sqIdx 匹配 × nuke 响应 × ldldVioCheckEnable；理由是 cause_11、rollback 与查询抑制交叉。
- 预取/性能：entrance[5]/[6] × 硬件/软件 pftType × 异常/uncache/miss/bank conflict/mshr nack；理由是训练提示、写回抑制与计数器延迟。
- 约束随机仅用于上述定向类之后的较大组合空间，需可复现 seed 并记录实际节点；本阶段尚未执行，不预设随机结果。

## 一致性自检与后续同步

当前阶段尚未实现 tests 与 coverage（后续阶段创建）。实现时须加入可执行一致性自检：每个 behavior_group/requirement 至少有一个场景或显式处置；每个场景 requirement 指向已声明 requirement；behavior_matrix 中 scenario 均指向已声明场景且非 planned 项有非空 reason；场景状态非 active 时有非空 reason；coverage collection 与场景标签一致。新增类别或结果域时同步 coverage 实现与 tests 内自检。机械自检通过只证明资料关联一致，不证明 oracle、实际比较或行为全集正确。

## 用例复核补充与不可达 bin 依据（refine_tests）

本次按功能覆盖报告逐点复核后，区分“采样推导缺陷”“缺少合法激励”和“不可达/负向/域外 bin”，只对后者登记 ignore/illegal，并保留其行为为未验证残余，不改写为 PASS。采样推导修复包括：S3 写回类别按真实异常位向量区分 exception 与 scalar_fp、raw_dcache 合并来源按无前递写回归类、按 robIdx 输入历史回溯 wb_ext_kind、tail 合并状态由未对齐 tail 请求窗口跟踪、TLB noQuery/paddr 选择按可观察端口派生、FWD pmp_unaccessible 分类、PERF entrance 与计数器优先级校正。新增合法定向子例覆盖：S-REPLAY-03-SPECIAL（lqHeadPtr_flag=1 与 lqIdx_flag 不等）、S-KILL-01-BASIC（isFormer=1 且 level=1 匹配 redirect）、S-TRIG-01-MATCH（slot 1/2/3 触发）、S-NUKE-02-STA（matchType=1/3 走 paddr[47:4] 分支）、S-TAIL-01（跨边界 head 携带 cause_3 与 tail 合并）。定向与全量运行均无非法 bin 命中。

不可达/负向/域外 bin 的独立依据如下（均已在 coverage.py 以 Bin.ignore/Bin.illegal 标注）：

| 覆盖点/bin | 类别 | 独立依据与影响 |
|---|---|---|
| G-TRIG ldout_trigger.action_0、vldout_trigger.action_0 | 不可达 | MemTrigger.sv 仅输出 1/A/F，noQuery 强制 F（R-TRIG-01）；triggerAction=0 不由当前 RTL 产生。 |
| G-PORT port_audit_status.inventory_mismatch | 负向控制 | 实际 672 端口清单与 C-PORT-01 相符时才 PASS；不匹配是失败控制结果。 |
| G-PORT port_output_count.count_273、other；scala_sv_diff_count.other | 观察/控制 | 实际输出 276（R-PORT-01）；273 为文档差异（OBS-11、R2 保持 open），other 为失配兜底；静态差集实测恰为 8 字段。 |
| G-PORT tld_forward_valid_count.illegal_multi | 非法域 | 父模块 NewLoadUnit.sv:1123-1126 断言同拍至多一个 tldForward 响应（R-PORT-03）。 |
| G-PORT producer_domain.legal_contract | 未确认合同 | R-PORT-03 basis=open，未提供 producer 合同（R4 残余）；仅端口压力域可证据化，不冒充生产可达。 |
| G-TAIL tail_writeback_count.duplicate、tail_lq_write_count.duplicate | 禁止副作用 | 完成义务与 R-TAIL-01 要求单次合并写回/LQ 写，重复是禁止结果，不是目标行为。 |
| G-TAIL tail_rep_info.from_unalign_head_0 | 不可达 | R-TAIL-01：rep_from_unalign_head=useS4HeadReplay，need_rep=useS4HeadReplay\|causeOrR，故 from_head=1 必为 need_rep=1。 |
| G-TLB tlb_pbmt.other | 域外编码 | R-TLB-01/R-FWD-01 及抽样策略定义 pbmt 0/1/2；编码 3 为保留值，无独立合同。 |
| G-FWD fwd_cause.cause_12、other | 不可达/非法 | RTL 编码器不置 bit12（OBS-6 保持 open），故 cause_12 不可达；LQ cause 合同为 one-hot（R-FWD-01），multi-hot（other）为非法结果。 |
| G-PERF perf_entrance_kind.entrance5、both | 不可达 | R-S0-01：Arbiter7 将 lane entrance 重写为 0x01/0x02/0x08/0x40（或 \|0x04），顶层端口面不会出现 entrance[5]=0x20 或同时置位。 |
| G-PERF perf_train_is_hw.high、prefetch_kind.hw_prefetch | 不可达 | ldin 强制 pftType[1]=1（isHwPrefetch=0）；replay/fast lane 的 entrance 不含 bit5/6（prefetchTrain_valid=0），故二者与不可达的 prefetchTrain_valid&isHwPrefetch 相应。 |
| G-PERF perf_counter_event.perf7 | 不可达 | perf7 需 pipeIn_valid&isHwPrefetch&~kill&cause_6，而 isHwPrefetch 要求 instrType[2]=1，cause_6 依赖含 ~instrType[2] 的 troubleMaker，条件互斥；历史 LSU-HWPF-MISS-001 未关闭。 |
| G-OBS obs_audit_status.closed_with_basis | 未闭合 | R-OBS-01 basis=open；OBS-1..13 全部保持 open，无提供方/消费者关闭依据。 |
| G-OBS obs_unexported_field.other、obs_internal_only.other | 兜底 | 静态对账恰为 8 个未导出字段与 7 个内部信号（OBS-13），无“其它”项；other 仅作失配兜底。 |

仍保留的残余：R1-R9、OBS-1..13（含未导出字段与内部观察限制）、缺失的 load-s0..s4/load-datapath/load-arbiter 子合同与 owner 签核、R4 producer/consumer 合法域未闭合、历史 LSU-HWPF-MISS-001/LSU-MATCHINV-CAUSE-001/LSU-S3-KILL-WB-001 未归因项。上述残余不因 bin 命中或 ignore 登记而变为 PASS。

## 退出约定

本阶段退出条件：验证规格正文与 kind: verification YAML 块包含非空 behavior_matrix 与 scenarios，覆盖全部 26 条 requirements，状态仅使用 planned/gap/na/out-of-domain 与 active/deferred/out-of-domain，独立 oracle、完成义务、禁止副作用与残余已记录，且不填写尚未执行的 pass/fail。后续阶段按 active 场景实现真实驱动/监视/独立比较并运行；deferred 与 gap 项在取得独立合同或观察路径前保持未证明，不因工作流结束或登记残余而变为 PASS。报告交付与硬件通过仍按 design 规格的退出约定区分。

```yaml
kind: verification
dut: NewLoadUnit
behavior_matrix:
  - scenario: S-RST-01-POR
    outcome: "上电复位清零控制有效位与释放后无残留写回"
    status: planned
  - scenario: S-RST-01-INFLIGHT
    outcome: "在途 beat 复位取消终态"
    status: gap
    reason: "在途复位取消终态与生效沿未确认，需 owner 提供 reset 合同后关闭"
  - scenario: S-RST-02-PIPE
    outcome: "无取消/无合并标量 load 流水拍位关系"
    status: gap
    reason: "来源表 t2 与 3 个时钟沿注记冲突未确认，owner 确认前只记录 reached"
  - scenario: S-PORT-01-STATIC
    outcome: "672端口/396入/276出静态计数与位宽对账"
    status: planned
  - scenario: S-PORT-01-STATIC
    outcome: "273 vs 276 输出检查范围闭合"
    status: gap
    reason: "OBS-11 输出数量差异未解释，需提供方逐组核对并确认是否全部 276 输出纳入检查"
  - scenario: S-PORT-02-DIFF
    outcome: "Scala LoadUnitIO 与 SV 顶层 8 字段差集对账"
    status: planned
  - scenario: S-PORT-02-DIFF
    outcome: "8 字段对应行为在本端口面的验证或裁剪确认"
    status: gap
    reason: "字段未导出且裁剪依据未确认，需提供方确认裁剪或补充端口"
  - scenario: S-PORT-03-LEGAL
    outcome: "TLB(S1)/DCache与forward(S2)响应拍位及 tldForward 单响应约束"
    status: planned
  - scenario: S-PORT-03-LEGAL
    outcome: "外部 producer 编码/许可/年龄/撤销合法域"
    status: gap
    reason: "LSQ/DCache/TLB/PMP/ROB/CSR 合同未提供，需提供方补合同或确认受限合法域与排除范围"
  - scenario: S-PORT-03-LEGAL
    outcome: "外部 LSQ/DCache/TLB/PMP/ROB/CSR 子系统自身正确性"
    status: out-of-domain
    reason: "由外部代理与子系统合同承接，不在本 DUT 验证范围 (R-PORT-03)"
  - scenario: S-S0-01-ARB
    outcome: "高优先级 replay 对 ldin 的固定优先级与 dcache_req_ready 门控"
    status: planned
  - scenario: S-S0-01-LOPRIO
    outcome: "低优先级 replayIsLoPrio 的 lqIdx flag/value 边界"
    status: gap
    reason: "replayIsLoPrio 位运算优先级与 lqIdx 年龄语义未确认，需 owner 提供 replay 合同"
  - scenario: S-S0-01-BACKPRESSURE
    outcome: "dcache_req_ready 反压不进入 S0 与恢复后单次接受"
    status: planned
  - scenario: S-S0-02-ADDR
    outcome: "vaddr/imm 加法与 16B mask 生成（候选编码域）"
    status: planned
  - scenario: S-S0-02-ADDR
    outcome: "跨 16B bank 边界与合法 fuOpType/size 编码域"
    status: gap
    reason: "合法 fuOpType/size/对齐编码合同未提供，需 producer 合同确认后才算生产可达"
  - scenario: S-S0-03-REQ
    outcome: "各 lane 请求发射、抑制条件与 wakeup 规则"
    status: gap
    reason: "TLB/DCache 抑制条件与请求字段语义未确认，需 owner 提供 S0 请求合同"
  - scenario: S-WB-01-SCALAR
    outcome: "标量整数 load 正常写回与 LQ 写"
    status: planned
  - scenario: S-WB-01-FP
    outcome: "浮点 load 写回 toFpRf"
    status: planned
  - scenario: S-WB-01-EXC
    outcome: "异常与 matchInvalid 的写回/exceptionInfo/io_cancel"
    status: gap
    reason: "异常优先级、exceptionVec 子集与 matchInvalid 合同缺失，需 load-s2/s3 子合同确认"
  - scenario: S-WB-01-WAKEUP
    outcome: "shouldWakeup/shouldWriteback/io_cancel 条件组合"
    status: gap
    reason: "写回类型优先级与 io_cancel 规则未确认，需 owner 签核"
  - scenario: S-WB-02-MERGE
    outcome: "S2 逐字节 forward 优先级与 rawData 选择"
    status: planned
  - scenario: S-WB-02-EXT
    outcome: "移位、符号/零扩展与 FP NaN boxing 映射"
    status: gap
    reason: "fuOpType 扩展与 NaN boxing 映射合同未确认，需独立 ISA/FP 依据"
  - scenario: S-WB-03-DCERR
    outcome: "dcache denied/corrupt/error/ecc_replay 与 cacheErrorEnable 门控"
    status: gap
    reason: "DCache 错误响应语义与 exceptionVec_5/19 映射合同未确认，需提供方/DCache 合同"
  - scenario: S-TAIL-01
    outcome: "跨 16B 未对齐 head/tail 环回合并与单次写回"
    status: gap
    reason: "head/tail 环回相位、合并取消语义与 tail 地址/掩码公式未确认，需 owner 合同"
  - scenario: S-TAIL-01
    outcome: "tail 对 ldin/replay ready 的抢占与无重复 LQ 写"
    status: gap
    reason: "依赖同一未确认环回合同，且内部 unalignTail 握手不可直接观察"
  - scenario: S-REPLAY-01-HIPRIO
    outcome: "高优先级 replay 接受与身份字段写回"
    status: planned
  - scenario: S-REPLAY-01-LOPRIO
    outcome: "低优先级 replay 竞争与 replayIsLoPrio 边界"
    status: gap
    reason: "replayIsLoPrio 比较规则与 lqIdx 年龄语义未确认，需 replay producer 合同"
  - scenario: S-REPLAY-02-FAST
    outcome: "fastReplay 触发条件与 LQ 写抑制/重走流水"
    status: gap
    reason: "fast replay 触发条件、LQ 抑制与 rr bank-conflict 仲裁协议未确认，需 owner 合同"
  - scenario: S-REPLAY-02-FAST
    outcome: "rrBankConflictFastReplay candidate/grant 握手"
    status: gap
    reason: "grant 协议合法域与仲裁时序未确认"
  - scenario: S-REPLAY-03-SPECIAL
    outcome: "specialModeReplay 比较、kill、cause_3 与 fastReplay 排除"
    status: gap
    reason: "io_specialMode 与 io_lqHeadPtr 比较语义及 kill/cause_3 合同未确认"
  - scenario: S-KILL-01-BASIC
    outcome: "S1/S2/S3 同拍匹配 robIdx redirect 取消写回与 kill 输出"
    status: planned
  - scenario: S-KILL-01-NOMATCH
    outcome: "不匹配 robIdx redirect 不取消在途 beat"
    status: planned
  - scenario: S-KILL-01-DELAY
    outcome: "S1 延迟 1-2 拍 redirect 与 entrance[0] 限定"
    status: gap
    reason: "S1 延迟 redirect 语义与 entrance[0] 限定未确认"
  - scenario: S-KILL-01-KILLCOND
    outcome: "killDCache/io_tlb_req_kill 与各 forward kill 条件"
    status: gap
    reason: "killDCache 与 io_tlb_req_kill 条件未确认，需 owner 合同"
  - scenario: S-TLB-01-HIT
    outcome: "TLB hit 响应采样、paddr/pbmt 选择与 tlbHint 传播"
    status: planned
  - scenario: S-TLB-01-MISS
    outcome: "TLB miss cause_3、replay 与写回屏蔽"
    status: planned
  - scenario: S-TLB-01-FAULT
    outcome: "TLB pf/af/gpf 到 exceptionVec_13/5/21 映射"
    status: planned
  - scenario: S-TLB-01-NOQUERY
    outcome: "noQuery paddr 选择与 pmp_addr/dup 输出"
    status: gap
    reason: "noQuery paddr 选择与 OBS-10 pmp_addr 语义未确认"
  - scenario: S-FWD-01-CLASS
    outcome: "NC/MMIO 判定与 pmpUnaccessable 分类"
    status: gap
    reason: "NC/MMIO/PMP 判定合同与 load-s2 子合同缺失"
  - scenario: S-FWD-01-FORWARD
    outcome: "SQ/Sbuffer/uncache/MSHR/TLD forward 数据与 invalid 标志"
    status: gap
    reason: "forward 响应合法域与 invalid 标志合同缺失"
  - scenario: S-FWD-01-CAUSE
    outcome: "cause_0..11 编码与异常重算"
    status: gap
    reason: "异常优先级与 cause 0..11 独立合同缺失"
  - scenario: S-FWD-01-ROLLBACK
    outcome: "matchInvalid 触发的 rollback level=1"
    status: gap
    reason: "matchInvalid 与 rollback 合同缺失，历史 LSU-MATCHINV-CAUSE-001 未复验"
  - scenario: S-UNCACHE-01-NC
    outcome: "NC replay 请求抑制、bypass 数据与 debugInfo_isNCIO"
    status: gap
    reason: "NC/MMIO bypass 数据通路与 debugInfo 条件合同未确认"
  - scenario: S-UNCACHE-01-MMIO
    outcome: "MMIO replay 写回、exceptionInfo 抑制与 nderr/derr 异常"
    status: gap
    reason: "MMIO bypass 与 nderr/derr 异常映射合同未确认"
  - scenario: S-VEC-01
    outcome: "向量 vldout/pdest/vecRf128/vldS3WakeUp 与标量 ldout 互斥"
    status: planned
  - scenario: S-VEC-01
    outcome: "V0 高 64 位与 vldS3WakeUp pdest 7 位宽度合同(OBS-7/8)"
    status: gap
    reason: "向量 RF/V0 与向量 IQ 消费者合同未提供，高 64 位不可观察"
  - scenario: S-TRIG-01-MATCH
    outcome: "四槽 trigger 匹配、triggerAction 与 exceptionVec_3(bp)"
    status: gap
    reason: "trigger 匹配/动作编码与 chain 语义合同缺失，OBS-12 无 lqWrite trigger 端口"
  - scenario: S-TRIG-01-NOQUERY
    outcome: "noQuery 强制 triggerAction=4'hF"
    status: gap
    reason: "noQuery 强制 4'hF 依据未提供，且 io_lqWrite 无 trigger 字段"
  - scenario: S-TRIG-01-ISVEC
    outcome: "isVectorUnitStride/isPrf 对 trigger 匹配与 swInstrPrefetch 的影响"
    status: gap
    reason: "向量/预取 trigger 匹配维度合同未确认"
  - scenario: S-NUKE-01-QUERY
    outcome: "S2 rar/raw 查询、S3 nuke rollback 与 revoke 时序"
    status: gap
    reason: "RAR/RAW nuke 查询与 revoke/rollback 时序合同缺失，历史 LSU-S3-KILL-WB-001 未复验"
  - scenario: S-NUKE-02-STA
    outcome: "staNukeQueryReq/staS2HeadNukeQueryReq 匹配 cause_11/fastReplayNukeFirst 与查询抑制"
    status: gap
    reason: "matchType/robIdx/sqIdx/mask 合法域与 cause_11 合同缺失，历史 LSU-MATCHINV-CAUSE-001 未复验"
  - scenario: S-PERF-01-TRAIN
    outcome: "prefetchTrainHintS1/S2 与 prefetchTrain_valid/bits 延迟输出"
    status: planned
  - scenario: S-PERF-01-SWINSTR
    outcome: "软件预取分类与 swInstrPrefetch_valid/vaddr"
    status: planned
  - scenario: S-PERF-01-PERF
    outcome: "8 个 perf 计数器事件定义与延迟输出"
    status: gap
    reason: "设计未提供 8 个性能计数器事件定义与延迟合同，历史 LSU-HWPF-MISS-001 未复验"
  - scenario: S-PREFETCH-01-HW
    outcome: "硬件预取 instrType[2]&~pftType[1] 抑制 S3 写回并训练"
    status: planned
  - scenario: S-PREFETCH-01-SW
    outcome: "软件预取 instrType[2]&pftType[1]&pftType[0] 写回语义"
    status: gap
    reason: "verification__README.md 软件预取写回历史 FAIL 未归因，硬件/软件预取写回合同未确认"
  - scenario: S-OBS-01-STATIC
    outcome: "OBS-1..13 静态端口/宽度/常量对账清单"
    status: planned
  - scenario: S-OBS-01-STATIC
    outcome: "OBS-1..13 缺口独立依据关闭"
    status: gap
    reason: "提供方/消费者裁剪依据、宽度合同与 cause 7/12 定义未提供"
scenarios:
  - id: S-RST-01-POR
    requirement: R-RST-01
    stimulus: "上电或复位释放前，外部时钟源在 clock 上自由运行；复位源在 reset 上以异步高有效方式在任意非时钟沿置位并保持至少一个完整周期，随后在 clock 上升沿后释放；释放后上游发射代理在 io_ldin_valid=1 时经 io_ldin_* 送一个合法对齐标量 load，前态无在途 beat。"
    expected: "reset=1 期间与释放后首个 clock 上升沿起，实际导出控制有效输出 io_ldout_toRob_valid、io_vldout_toRob_valid、io_lqWrite_valid、io_exceptionInfo_valid、io_rollback_valid、io_cancel、io_prefetchTrain_valid、io_ldout_toIntRf_valid、io_ldout_toFpRf_valid、io_vldout_toVecRf_valid、io_vldout_toV0Rf_valid、io_vldS3WakeUp_wen 为 0，无残留有效写回；复位释放后合法 ldin 按流水推进。"
    oracle: "候选复位合同（design spec R-RST-01，inferred）与导出端口清单；owner 签核前仅记录 reached，不作 confirmed oracle。"
    completion: "在 reset 置位期间、释放沿及释放后有限观察窗口内逐拍检查上述导出有效输出无残留有效；结清释放后注入的 beat 并记录 reached。"
    status: active
  - id: S-RST-01-INFLIGHT
    requirement: R-RST-01
    stimulus: "合法 beat 分别处于 S1、S2、S3 在途拍时，复位源在 reset 上异步高有效置位，随后释放并注入新的合法 ldin；前态含未写回 beat。"
    expected: "在途 beat 的复位终态（取消或保留）与生效沿尚未由 owner 确认，当前不定义可判定 expected；候选为有效位清零且不产生残留写回。"
    oracle: "尚无独立依据；候选见 R-RST-01，需 owner 签核复位取消合同。"
    completion: "取得复位取消合同后定义 expected 并补充成对实验；当前仅保留待执行入口，不计 PASS。"
    status: deferred
    reason: "在途复位取消终态与生效沿未确认；需 owner 提供 reset 合同后关闭。"
  - id: S-RST-02-PIPE
    requirement: R-RST-02
    stimulus: "复位释放后，上游发射代理在 io_ldin_valid=1 且 io_ldin_ready=1 的 clock 上升沿经 io_ldin_* 送一个合法对齐非 replay load，io_dcache_req_ready 保持 1；TLB 响应代理在 beat 位于 S1 的拍在 io_tlb_resp_* 给合法 hit 响应，DCache 响应代理在 beat 位于 S2 的拍在 io_dcache_s2Resp_* 给合法数据；无 redirect、无 unalignTail、无 replay/fastReplay 注入。"
    expected: "候选时序为 ldin 在 t0 握手接受后同拍组合发出 io_tlb_req_valid/io_dcache_req_valid/io_wakeup_valid，下一沿进 S1，再进 S2，S3 写回；来源表记 S3 输出 t2 而同节注记 3 个时钟沿，相位冲突未确认，当前仅记录实际拍间关系。"
    oracle: "来源表与注记冲突（R-RST-02，open）；无独立时序合同，仅记录 reached，不按单一相位判 PASS。"
    completion: "在真实握手沿与后续拍逐拍记录 io_tlb_req_valid、io_dcache_req_valid、io_wakeup_valid、io_ldout_toRob_valid、io_lqWrite_valid、io_exceptionInfo_valid 的拍位，结清该 beat 并核对写回后无额外响应；保留相位冲突证据。"
    status: active
  - id: S-PORT-01-STATIC
    requirement: R-PORT-01
    stimulus: "静态解析 NewLoadUnit/NewLoadUnit.sv 模块头端口声明与 ut_project/results/input_inventory.json 的 interface_summary，不运行 DUT。"
    expected: "顶层共 672 端口：396 输入（2584 bit，含 clock/reset）与 276 输出（2299 bit），方向、位宽与分组逐项与 inventory 一致；同时记录 design__new-load-unit.md:78 所称 273 输出与实测 276 输出的差异为 open。"
    oracle: "NewLoadUnit/NewLoadUnit.sv:46-719 与 input_inventory.json interface_summary（静态结构事实）。"
    completion: "完成逐项对账并记录 276 vs 273 差异；不缩为 273、不宣称 276 全输出已验证。"
    status: active
  - id: S-PORT-02-DIFF
    requirement: R-PORT-02
    stimulus: "静态比对 NewLoadUnit/NewLoadUnit.scala:2035-2098 的 LoadUnitIO 字段与 NewLoadUnit/NewLoadUnit.sv 模块头端口清单，不运行 DUT。"
    expected: "差集恰为 prefetchReq、debugInfo、topDownInfo、perfRobHeadPtr、perfLqHeadPtr、perfLqFull、perfMdpAddr、sourceExecuteFailRobHead 8 个字段，登记为 open，不以端口现状关闭要求。"
    oracle: "NewLoadUnit.scala:2035-2098 与 NewLoadUnit.sv:46-719 的静态差集（R-PORT-02，open）。"
    completion: "输出差集清单并标记 open；确认裁剪依据前不计已验证或已排除。"
    status: active
  - id: S-PORT-03-LEGAL
    requirement: R-PORT-03
    stimulus: "协议代理按受限合法时序在顶层输入驱动外部响应：beat 位于 S1 的拍驱动 io_tlb_resp_*，beat 位于 S2 的拍驱动 io_dcache_s2Resp_* 与各 forward s2Resp；io_tldForward_0_s2Resp_valid 与 io_tldForward_1_s2Resp_valid 同拍至多一个为 1；redirect 可在任意拍驱动；同时记录未提供合同的 producer 编码维度。"
    expected: "DUT 在合法响应拍位下产生对应请求与写回；TLD forward 每拍至多一个响应有效的激励域约束被遵守；端口压力不当作生产可达或功能反例。"
    oracle: "design spec R-PORT-03（open）与父级断言 NewLoadUnit.sv:1123-1126；完整 producer/consumer 合同缺失。"
    completion: "对每类外部响应建立合法拍位约束并在有限窗口核对 DUT 请求/写回；记录缺合同维度为 gap，不计 PASS。"
    status: active
  - id: S-S0-01-ARB
    requirement: R-S0-01
    stimulus: "复位释放后，上游发射代理在 io_ldin_valid=1 送合法 load，同时重放代理在 io_replay_valid=1 送 entrance[1]=1 的高优先级 replay；分别在 io_dcache_req_ready=1 与 0 两种前态下持续至少 2 个 clock 周期；无 unalignTail/fastReplay 内部产生条件。"
    expected: "io_dcache_req_ready=1 时高优先级 replay 优先被接受（io_replay_ready=1、io_ldin_ready=0），ldin 保持反压不进入 S0 寄存器；ready=0 时所有 lane ready 为 0；被接受 lane 的 payload 在后续 io_tlb_req/io_dcache_req/io_wakeup/io_lrqAlloc 与写回中体现。"
    oracle: "候选固定优先级与 ready 门控规则（R-S0-01，inferred）；owner 确认前只记录 reached。"
    completion: "逐拍核对 io_ldin_ready/io_replay_ready 与获胜 lane 的请求/写回后果，结清被接受与反压 beat；记录 reached。"
    status: active
  - id: S-S0-01-LOPRIO
    requirement: R-S0-01
    stimulus: "重放代理在 io_replay_valid=1 且 entrance[1]=0 送低优先级 replay，同时设置 io_ldin_valid 与 io_ldin/io_replay 的 lqIdx flag/value 组合（相等、不同、flag 翻转、value 大小反转），在 io_dcache_req_ready=1 下逐组施加。"
    expected: "候选 replayIsLoPrio=~entrance[1] & ~(ldin_valid & (replay_lqIdx_flag ^ ldin_lqIdx_flag ^ (replay_lqIdx_value > ldin_lqIdx_value))) 的位运算语义待 owner 确认；当前仅记录每组 lqIdx 组合下 io_replay_ready/io_ldin_ready 与获胜 lane 后果。"
    oracle: "RTL 候选表达式（R-S0-01，inferred，语义待确认）；无独立年龄/优先级合同。"
    completion: "覆盖四类 lqIdx 组合并记录接受/丢弃与身份字段；owner 确认比较规则前保持 gap，不计 PASS。"
    status: active
  - id: S-S0-01-BACKPRESSURE
    requirement: R-S0-01
    stimulus: "io_dcache_req_ready 在 io_ldin_valid=1 期间拉低 1 拍后恢复为 1，随后再拉低 2 拍后恢复；ldin payload 在 valid 期间保持不变。"
    expected: "ready=0 的拍 io_ldin_ready=0 且 beat 不进入 S0 寄存器，不产生 io_tlb_req/io_dcache_req 等下游请求；ready 恢复后的首个上升沿握手接受一次，只产生一次后续流水与写回。"
    oracle: "候选 ready 门控规则（R-S0-01，inferred）。"
    completion: "在反压与恢复沿核对 ready 与请求无多余、接受次数恰好一次并结清写回。"
    status: active
  - id: S-S0-02-ADDR
    requirement: R-S0-02
    stimulus: "在候选合法 fuOpType/size 编码域内，上游发射代理经 io_ldin_src_0、io_ldin_imm、io_ldin_fuOpType、io_ldin_size 送多组地址：vaddr[3:0] 取 0/1/7/8/15 边界，src_0 与 imm 正负组合，覆盖不跨与跨 16B bank；io_dcache_req_ready=1。"
    expected: "候选 vaddr=src_0[49:0]+signext(imm[11:0])，16B mask 与 crossBank/unalignHead/is128Req 由 fuOpType[3:1]/[3]、size、vaddr[3:0] 生成；io_tlb_req_bits_vaddr/fullva、io_dcache_req_bits_vaddr/mask、io_dcache_is128Req 与独立地址/掩码算法逐项比较。"
    oracle: "候选地址/掩码/对齐算法（R-S0-02，inferred）；合法 fuOpType/size 编码合同缺失。"
    completion: "对每组地址核对导出 vaddr/fullva/mask/is128Req 及后续 lqWrite vaddr/paddr/mask；记录合法编码域缺口。"
    status: active
  - id: S-S0-03-REQ
    requirement: R-S0-03
    stimulus: "分别让 ldin、高优先级 replay、低优先级 replay 被接受，并在 replay 输入上分别设置 uncacheReplay、forwardDChannel、ncReplay 与 instrType[2]/pftCoh 组合；io_dcache_req_ready=1；不直接驱动内部 unalignTail/fastReplay lane。"
    expected: "候选规则：TLB 请求 valid 来自 unalignTail/replayHi/replayLo/ldin 四类且受 dcache_req_ready 门控；DCache 请求按 instrType[2]&pftType[0] 或 uncacheReplay 抑制；SQ/Sbuffer forward 随仲裁 valid 发出；uncacheForward/uncacheBypass 仅高优先级 replay 且 uncacheReplay；mshr/tld forward 仅高优先级 replay 且 forwardDChannel；io_lrqAlloc 在 firstIssue&~fuOpType[0] 有效；io_wakeup 按 lane accessType[0] 且 ~crossBank。"
    oracle: "候选请求发射规则（R-S0-03，inferred）；字段语义与抑制条件待 owner 确认。"
    completion: "逐组合核对各请求 valid/bits、io_lrqAlloc_valid、io_wakeup_valid 与抑制，核对无多余请求并结清接受 beat；缺合同时保持 gap。"
    status: active
  - id: S-WB-01-SCALAR
    requirement: R-WB-01
    stimulus: "上游发射代理经 io_ldin_* 送合法对齐标量整数 load（非向量、非 uncache、非异常、非预取），io_dcache_req_ready=1；TLB 代理在 S1 拍给 hit，DCache 代理在 S2 拍给有效数据；无 redirect/forward/matchInvalid。"
    expected: "S3 拍组合输出 io_ldout_toRob_valid=1 且 robIdx 与输入一致、exceptionVec 子集为 0；io_lqWrite_valid=1 且 vaddr/paddr/mask/robIdx/lqIdx 与输入一致；io_ldout_toIntRf_valid=1、pdest 与 data 符合扩展结果；io_vldout_toRob_valid=0；写回后无额外响应。"
    oracle: "候选写回规则（R-WB-01，inferred）与独立输入身份/数据；owner 确认前记录 reached。"
    completion: "在 S3 写回拍逐字段比较并核对无额外写回，结清该 beat。"
    status: active
  - id: S-WB-01-FP
    requirement: R-WB-01
    stimulus: "同 S-WB-01-SCALAR，但输入 uop_fpWen=1 走浮点写回路径，数据通路完成扩展/NaN boxing 候选映射。"
    expected: "io_ldout_toFpRf_valid=1 且 pdest/data 与独立预期一致，io_ldout_toIntRf_valid=0，io_lqWrite_valid 与 ldout_toRob_valid 符合标量写回；无额外响应。"
    oracle: "候选写回规则（R-WB-01）与 FP 数据映射（R-WB-02，inferred）。"
    completion: "在 S3 拍核对 fpRf valid/pdest/data 与 intRf 互斥，结清 beat。"
    status: active
  - id: S-WB-01-EXC
    requirement: R-WB-01
    stimulus: "上游注入带前置异常位或 S2 产生 matchInvalid/af/am/hwe 等异常的合法 load，TLB 给 hit，DCache 给数据，无 redirect。"
    expected: "候选 shouldWriteback 包含 exceptionVec 子集与 matchInvalid，S3 输出 io_exceptionInfo_valid、io_ldout_toRob_bits_exceptionVec 子集与 io_cancel 符合候选条件；异常优先级与 matchInvalid 合同未确认，当前仅记录 reached。"
    oracle: "候选异常写回规则（R-WB-01，inferred）；异常优先级与 cause 合同缺失。"
    completion: "逐异常组合记录 exceptionInfo/exceptionVec/cancel 与写回抑制，结清 beat；保持 gap。"
    status: active
  - id: S-WB-01-WAKEUP
    requirement: R-WB-01
    stimulus: "遍历 isUncache、exception、instrType[2]、causeOrR、shouldFastReplay 组合，观察 S2 shouldWakeup/shouldWriteback 经 S3 对 io_ldout_toIntRf_valid、io_vldout_toVecRf_valid、io_lqWrite_valid、io_cancel 的影响；含 dcacheFault/eccReplay。"
    expected: "候选 shouldWakeup=~(causeOrR|shouldFastReplay)&~isUncache&~exception&~instrType[2]，shouldWriteback 含异常位与 matchInvalid；io_cancel=pipeIn_valid&(cancel_T|~shouldWakeup&instrType[0])；规则未确认前仅记录 reached。"
    oracle: "候选 shouldWakeup/shouldWriteback/io_cancel 规则（R-WB-01，inferred）。"
    completion: "覆盖组合并记录 valid/cancel 后果，结清 beat；保持 gap 至 owner 确认。"
    status: active
  - id: S-WB-02-MERGE
    requirement: R-WB-02
    stimulus: "在 S2 拍同时驱动 SQ forward、Sbuffer forward、uncache NC forward、MSHR forward、TLD forward 的 mask/data 与 io_dcache_s2Resp_bits_data（或 NC/MMIO 时 io_uncacheBypass_s2Resp_bits_data），改变各 mask 覆盖字节与交集；beat 为对齐标量 load。"
    expected: "候选逐字节优先级 SQ > (isNCReplay&uncacheForward) > Sbuffer > MSHR > TLD > rawData 生效，导出 io_ldout_toIntRf_bits_data 的每字节来源与独立逐字节合并模型一致；rawData 在 isNCReplay|isMMIOReplay 取 uncacheBypass 否则 dcacheResp。"
    oracle: "候选逐字节合并优先级（R-WB-02，inferred，来自设计摘要）；owner 确认前记录 reached。"
    completion: "按字节身份核对输出数据与优先级，覆盖 mask 交集/覆盖边界，结清 beat。"
    status: active
  - id: S-WB-02-EXT
    requirement: R-WB-02
    stimulus: "对同一合并后数据改变 bankOffset、fuOpType 与 fpWen 组合，覆盖符号/零扩展与 FP NaN boxing 输入边界（含非规范 NaN 候选）。"
    expected: "候选按 bankOffset 与 fuOpType/fpWen 做移位、符号/零扩展与 NaN boxing 的导出 data；映射合同未确认，当前仅记录 reached。"
    oracle: "候选扩展/NaN boxing 映射（R-WB-02，inferred）；无独立 ISA/FP 合同。"
    completion: "逐组合记录导出 data 与候选差异；保持 gap 至确认。"
    status: active
  - id: S-WB-03-DCERR
    requirement: R-WB-03
    stimulus: "beat 位于 S3 拍且 pipeIn_troubleMaker=1，dcache 响应代理在 io_dcache_s2Resp_* 分别给出 denied、corrupt、error、replay 组合，同时切换 io_csrCtrl_cacheErrorEnable=0/1；无 redirect。"
    expected: "候选 cacheErrorEnable 门控下 denied 置 exceptionVec_5 并抑制 19、corrupt 置 exceptionVec_19、eccReplay 追加 cause_5 并抑制 shouldWakeup/shouldWriteback/lqWrite 与 fastReplay；合同未确认前仅记录 reached。"
    oracle: "候选 DCache 错误/异常映射（R-WB-03，inferred）；DCache 响应合同缺失。"
    completion: "逐响应组合记录 exceptionVec_5/19、cause_5、valid/cancel 后果，结清 beat；保持 gap。"
    status: active
  - id: S-TAIL-01
    requirement: R-TAIL-01
    stimulus: "上游发射代理在 io_ldin_* 送跨 16B 边界的未对齐合法 load（候选合法 size/vaddr 组合），io_dcache_req_ready=1；TLB 在 S1 拍给 hit，DCache 在 S2 拍给 head 与 tail 数据；无 redirect；记录 tail 抢占对后续 ldin/replay 的 ready 影响。"
    expected: "候选 S1 对 unalignHead 同拍产生 tail 经 S0 unalignTail 最高优先级环回，head 经 S3 到 S4 环回，S3 在 unalignHead&unalignTailValid 时 cancel_T 并合并为单次写回；io_lqWrite_valid 仅一次、合并数据 s4ShiftHead|tail 按 head offset 拼接、rep_info_need_rep/rep_from_unalign_head 符合候选；相位与公式未确认，仅记录 reached。"
    oracle: "候选 head/tail 环回与合并规则（R-TAIL-01，inferred）；tail 地址/掩码与相位合同缺失。"
    completion: "记录 tail 注入对 ready 的抢占、单次写回/LQ 写、合并数据与 vaddr/paddr/mask；核对无重复写回并结清 head/tail；保持 gap。"
    status: active
  - id: S-REPLAY-01-HIPRIO
    requirement: R-REPLAY-01
    stimulus: "重放代理在 io_replay_valid=1、entrance[1]=1 时送合法 replay，io_dcache_req_ready=1；无 ldin 竞争；记录 io_replay_ready 握手与后续写回身份字段。"
    expected: "高优先级 replay 经 in_1 被接受，io_replay_ready=1；Arbiter7 输出 entrance=0x02；io_ldout_toRob_bits_robIdx、io_lqWrite_bits_uop_robIdx/lqIdx、io_lqWrite_bits_isLoadReplay 与输入身份一致，无多余写回。"
    oracle: "候选高优先级 replay 通道与 entrance 重写（R-REPLAY-01，inferred）。"
    completion: "核对接受握手、entrance 后果与写回身份并结清 beat。"
    status: active
  - id: S-REPLAY-01-LOPRIO
    requirement: R-REPLAY-01
    stimulus: "重放代理在 io_replay_valid=1、entrance[1]=0 时送低优先级 replay，并与 io_ldin_valid 同时竞争，遍历 lqIdx flag/value 组合；io_dcache_req_ready=1。"
    expected: "io_replay_ready 仅在 in_3 被授予且 replayIsLoPrio 成立时有效；低优先级仲裁比较与年龄语义未确认，当前仅记录 reached。"
    oracle: "候选 replayIsLoPrio 与入口重写（R-REPLAY-01，inferred）；年龄/优先级合同缺失。"
    completion: "记录各组合接受/丢弃与身份后果，结清 beat；保持 gap。"
    status: active
  - id: S-REPLAY-02-FAST
    requirement: R-REPLAY-02
    stimulus: "分别通过 S1 tail stall、S2 cause_5 且其余 cause 0、dcache_s2_mq_nack/rr_bank_conflict、cause_11 且非 nuke-first、cause_4 且 stdDataWrite sqIdx 匹配触发候选 fast replay，并将 io_rrBankConflictFastReplay_grant 置 0 后置 1；beat 为合法 replay/load。"
    expected: "候选 S2 计算 shouldFastReplay 与 rrBankConflictFastReplay，输出 io_rrBankConflictFastReplay_candidate；S3 以 allowRRBankConflictFastReplay 门控 fastReplay 与 io_lqWrite_valid 抑制；被接受 fastReplay 反馈 S0 in_2 后重走流水并只产生一次最终写回；触发条件未确认前仅记录 reached。"
    oracle: "候选 fast replay 规则（R-REPLAY-02，inferred）；MSHR nack/bank conflict/nuke-first/stdDataWrite 合同缺失。"
    completion: "逐触发条件核对 candidate/grant、lqWrite 抑制与重走写回身份，结清 beat；保持 gap。"
    status: active
  - id: S-REPLAY-03-SPECIAL
    requirement: R-REPLAY-03
    stimulus: "beat 位于 S1 拍时，外部在 io_specialMode=1 与 io_lqHeadPtr_flag/value 下，分别令 beat 的 uop_lqIdx 与 io_lqHeadPtr 相等/不等；无 redirect。"
    expected: "候选 specialModeReplay=io_specialMode & lqIdx!=lqHeadPtr 时拉高 io_dcache_s1_kill、io_tlb_req_kill、io_sqForward_s1Kill、io_sbufferForward_s1Kill，S2 置 cause_3 并排除 fastReplayEligible，S3 输出 specialModeRequest 与写回抑制；语义未确认前仅记录 reached。"
    oracle: "候选 specialModeReplay 规则（R-REPLAY-03，inferred）。"
    completion: "逐相等/不等组合核对 kill 输出、cause_3 与写回后果，结清 beat；保持 gap。"
    status: active
  - id: S-KILL-01-BASIC
    requirement: R-KILL-01
    stimulus: "beat 依次位于 S1、S2、S3 拍时，ROB redirect 源在 io_redirect_valid=1 下送与 beat robIdx flag/value 匹配的 redirect，level/isFormer 取候选默认组合；io_dcache_req_ready=1，TLB/DCache 响应合法给出。"
    expected: "候选匹配 redirect 取消当前 pipeIn beat：S1/S2/S3 pipeOutValid 不推进，不产生 io_ldout_toRob_valid/io_vldout_toRob_valid/io_lqWrite_valid/io_exceptionInfo_valid 写回，对应 io_tlb_req_kill/io_dcache_s1_kill/io_dcache_s2_kill/forward s1Kill 符合候选；无副作用写回。"
    oracle: "候选三级 redirect 比较规则（R-KILL-01，inferred）；level/isFormer 与 killDCache 条件未确认。"
    completion: "在 redirect 拍与下一沿核对写回/LQ/异常取消与 kill 输出，结清被取消 beat 并核对无额外写回。"
    status: active
  - id: S-KILL-01-NOMATCH
    requirement: R-KILL-01
    stimulus: "同 S-KILL-01-BASIC，但 redirect 的 robIdx flag/value 与 beat 不匹配（至少一位不同）。"
    expected: "beat 不被取消，按正常流水产生写回/LQ 写；redirect 不产生对应该 beat 的 kill 抑制。"
    oracle: "候选 robIdx 比较规则（R-KILL-01，inferred）。"
    completion: "核对不匹配 redirect 后 beat 仍正常写回一次且无异常取消。"
    status: active
  - id: S-KILL-01-DELAY
    requirement: R-KILL-01
    stimulus: "beat 为 entrance[0]=1（ldin）与 entrance[0]=0（replay）两类，在 S1 拍施加 redirect 后延迟 1 拍与 2 拍再施加/保持，覆盖 S1 两级延迟 redirect 寄存器路径。"
    expected: "候选仅 entrance[0] beat 受延迟 redirect 取消；延迟 1-2 拍 redirect 对更老 beat 的取消语义未确认，当前仅记录 reached。"
    oracle: "候选 S1 延迟 redirect 规则（R-KILL-01，inferred）。"
    completion: "记录延迟 redirect 各拍对 pipeOutValid 与写回的影响；保持 gap。"
    status: active
  - id: S-KILL-01-KILLCOND
    requirement: R-KILL-01
    stimulus: "在 S1/S2 拍组合 tlbMiss、tlbException、specialModeReplay、软件预取 fastMiss、redirect kill，观察 killDCache 与 io_tlb_req_kill、各 forward s1Kill 条件。"
    expected: "候选 killDCache=kill|tlbMiss|tlbException|specialModeReplay，io_tlb_req_kill 另含 specialModeReplay 与软件预取 fastMiss，io_uncacheForward_s1Kill=kill；条件未确认前仅记录 reached。"
    oracle: "候选 kill 条件（R-KILL-01，inferred）。"
    completion: "逐条件记录 kill 输出与写回抑制；保持 gap。"
    status: active
  - id: S-TLB-01-HIT
    requirement: R-TLB-01
    stimulus: "beat 位于 S1 拍时，TLB 响应代理在 io_tlb_resp_* 给 valid=1、miss=0、noQuery=0 的 hit 响应，并驱动 paddr_0/paddr_1、pbmt_0、fullva/gpaddr 与 io_tlbHint_id/full；io_tlb_resp_valid 仅在 S1 拍有效。"
    expected: "候选 tlbHit=tlbResp_valid&~miss&~noQuery，paddr=paddr_0、pbmt=pbmt_0、fullva/gpaddr 来自响应、tlbAccessResult=3'h2；S3 输出 io_lqWrite_bits_paddr/fullva/gpaddr、io_dcache_s1_paddr_dup_lsu/dcache 与 rep_info_tlb_id/tlb_full 符合响应与 hint；内部 pbmt/tlbAccessResult 不可直接观察。"
    oracle: "候选 TLB hit 采样规则（R-TLB-01，inferred）；响应相位与 paddr_0/1 选择合同缺失。"
    completion: "在 S1 采样拍与 S3 写回拍核对导出 paddr/fullva/gpaddr/hint 字段并结清 beat；保持记录 reached。"
    status: active
  - id: S-TLB-01-MISS
    requirement: R-TLB-01
    stimulus: "同 S-TLB-01-HIT，但 io_tlb_resp_* 给 valid=1、miss=1。"
    expected: "候选 miss 置 cause_3 并进入 replay、屏蔽正常写回；S3 输出 cause_3 与相应写回抑制；无额外写回。"
    oracle: "候选 TLB miss 规则（R-TLB-01，inferred）。"
    completion: "核对 miss 后 cause_3、写回抑制与 replay 后果，结清 beat。"
    status: active
  - id: S-TLB-01-FAULT
    requirement: R-TLB-01
    stimulus: "同 S-TLB-01-HIT，分别令 excp_0_pf_ld、excp_0_af_ld、excp_0_gpf_ld 为 1（tlbHit 条件成立）。"
    expected: "候选 pf/af/gpf 分别置 exceptionVec_13/5/21，经 S2/S3 输出到 io_exceptionInfo/io_ldout_toRob_bits_exceptionVec 与 io_lqWrite_bits_uop_exceptionVec；异常优先级未确认前仅记录 reached。"
    oracle: "候选 TLB fault 异常映射（R-TLB-01，inferred）。"
    completion: "逐 fault 位核对 exceptionVec 导出与写回后果，结清 beat。"
    status: active
  - id: S-TLB-01-NOQUERY
    requirement: R-TLB-01
    stimulus: "beat 位于 S1 拍时，TLB 响应代理给 valid=1、noQuery=1，分别令 io_uncacheBypass_s2Resp_valid=0/1 并驱动其 paddr，同时观察 io_tlb_req_bits_pmp_addr 与 io_dcache_s1_paddr_dup_lsu/dcache。"
    expected: "候选 noQuery 时 paddr=uncacheBypassResp_valid?uncacheBypassResp.paddr:pipeIn.paddr，tlbAccessResult=3'h1，pmp_addr=noQueryPAddr；paddr 选择与 pmp_addr 语义（OBS-10）未确认，当前仅记录 reached。"
    oracle: "候选 noQuery 规则（R-TLB-01，inferred）；OBS-10 pmp_addr 语义 open。"
    completion: "核对 noQuery 下 paddr 选择、tlbAccessResult 后果与 pmp_addr/dup 输出；保持 gap。"
    status: active
  - id: S-FWD-01-CLASS
    requirement: R-FWD-01
    stimulus: "beat 位于 S2 拍时，TLB 响应给 tlbHit 并设 pbmt_0=1/2/0 与 io_pmp_mmio=0/1、io_pmp_ld/instr，fuOpType 覆盖向量/非向量；无 forward。"
    expected: "候选 isNC=tlbAccessResult[1]&~(exceptionVec_5|13|21)&pbmt==1，isMMIO=同前&(pbmt==2|pbmt==0&io_pmp_mmio)，isUncache=isNC|isMMIO，pmpUnaccessable 按候选条件；分类结果经 io_lqWrite_bits_nc/mmio/memBackTypeMM 与 io_ldout_toRob_bits_debugInfo 等导出；合同未确认前仅记录 reached。"
    oracle: "候选 NC/MMIO/PMP 判定（R-FWD-01，inferred）；load-s2 子合同缺失。"
    completion: "逐 pbmt/pmp 组合核对导出 nc/mmio/memBackTypeMM 与写回数据路径；保持 gap。"
    status: active
  - id: S-FWD-01-FORWARD
    requirement: R-FWD-01
    stimulus: "在 S2 拍分别与组合驱动 SQ/Sbuffer/uncache/MSHR/TLD forward 响应的 mask/data 及 matchInvalid/forwardInvalid/dataInvalid/addrInvalid，beat 为合法标量 load。"
    expected: "候选 fullForward 由 forward mask 与 mask 交集及 mshr/tld 条件决定，invalid 标志进入 cause/rollback/异常；数据按 R-WB-02 优先级合并；合同缺失前仅记录 reached。"
    oracle: "候选 forward 规则（R-FWD-01，inferred）。"
    completion: "逐响应组合核对 fullForward 后果、invalid 导致的异常/cause 与合并数据；保持 gap。"
    status: active
  - id: S-FWD-01-CAUSE
    requirement: R-FWD-01
    stimulus: "在 S2 拍覆盖 cause_0..cause_11（不含 7）候选触发条件，含 pmp/tlbHint/向量 uncache/未对齐 MMIO/mshr&tld denied/corrupt；记录 io_lqWrite_bits_rep_info_cause_0..12。"
    expected: "候选 cause_0..11 编码与 troubleMaker=~instrType[2]&~(exception|isMMIOReplay) 生效，异常重算 af/am/hwe 按候选；异常优先级与 cause 合同缺失，仅记录 reached。"
    oracle: "候选 cause/异常规则（R-FWD-01，inferred）。"
    completion: "逐 cause 条件记录导出 cause 与 exceptionVec，结清 beat；保持 gap。"
    status: active
  - id: S-FWD-01-ROLLBACK
    requirement: R-FWD-01
    stimulus: "在 S2/S3 拍驱动 forward matchInvalid=1 与 io_rarNukeQuery_resp 非 nuke，观察 io_rollback_valid/level。"
    expected: "候选 matchInvalid 产生 rollback（level=1），io_rollback_valid=pipeIn_valid&(...)&~cancel_T；合同未确认前仅记录 reached。"
    oracle: "候选 rollback 规则（R-FWD-01/R-NUKE-01，inferred）。"
    completion: "核对 rollback valid/level/bits 与无额外写回；保持 gap。"
    status: active
  - id: S-UNCACHE-01-NC
    requirement: R-UNCACHE-01
    stimulus: "重放代理在 io_replay_valid=1、entrance[1]=1 且 uncacheReplay=1、ncReplay=1 时送 replay；S0 观察 io_dcache_req_valid 抑制与 io_uncacheForward_s0Req_valid、io_uncacheBypass_s0Req_valid/bits_isNCReplay；S2 拍提供 io_uncacheBypass_s2Resp_bits_data 与 uncacheForward 响应；pmp_mmio=0/1。"
    expected: "候选 NC replay 抑制 DCache 请求、发 uncacheForward/uncacheBypass(isNCReplay=1,isMMIOReplay=0)，S2 以 bypass 数据为 rawData 并按 isNCReplay 选 uncacheForward mask，S3 输出 lqWrite nc=1、debugInfo_isNCIO=uncacheReplay&ncReplay&pmp_mmio；合同未确认前仅记录 reached。"
    oracle: "候选 NC/MMIO bypass 规则（R-UNCACHE-01，inferred）。"
    completion: "核对 S0 请求、S2 数据选择、S3 lqWrite/debugInfo/数据并结清 beat；保持 gap。"
    status: active
  - id: S-UNCACHE-01-MMIO
    requirement: R-UNCACHE-01
    stimulus: "同 S-UNCACHE-01-NC，但 uncacheReplay=1、ncReplay=0，并驱动 io_uncacheBypass_s2Resp_bits_nderr/derr 组合与 pmp_mmio=0/1。"
    expected: "候选 MMIO replay isMMIOReplay=1、debugInfo_isMMIO=uncacheReplay&~ncReplay、不产生 io_exceptionInfo_valid；nderr/derr 分别触发 af/hwe；合同未确认前仅记录 reached。"
    oracle: "候选 MMIO bypass 规则（R-UNCACHE-01，inferred）。"
    completion: "核对 MMIO 写回、exceptionInfo 抑制与 af/hwe 后果，结清 beat；保持 gap。"
    status: active
  - id: S-VEC-01
    requirement: R-VEC-01
    stimulus: "上游发射代理送 uop_vecWen=1 的合法向量 load（分别设 v0Wen=0/1），TLB/DCache 响应合法，无异常/取消，io_dcache_req_ready=1。"
    expected: "候选 S3 输出 io_vldout_toRob_valid=1、io_vldout_pdest 8 位、io_vldout_toVecRf_valid/bits 128 位、io_vldS3WakeUp_wen/pdest 7 位、io_vldout_toV0Rf_valid 与 64 位 bits（v0Wen=1 时），且 io_ldout_toRob_valid=0；V0 高 64 位与 pdest 宽度合同未确认（OBS-7/8），仅记录 reached。"
    oracle: "候选向量写回规则（R-VEC-01，inferred）；OBS-7/8 消费者合同缺失。"
    completion: "在 S3 写回拍核对 vldout/pdest/vecRf/v0Rf/vldS3WakeUp 与 ldout_toRob=0，结清 beat。"
    status: active
  - id: S-TRIG-01-MATCH
    requirement: R-TRIG-01
    stimulus: "外部在 io_csrTrigger_* 配置四槽（matchType/select/timing/action/chain/load/tdata2）与 tEnableVec/debugMode/triggerCanRaiseBpExp，注入匹配/不匹配 vaddr/mask 的合法 load（io_tlbResp_bits_fullva 匹配槽），noQuery=0。"
    expected: "候选 MemTrigger 比较得到 triggerAction，属于 0/1/A 时置 exceptionVec_3(bp)，trigger 经 io_ldout_toRob_bits_trigger/io_vldout_toRob_bits_trigger 与 io_lqWrite_bits_uop_exceptionVec_3 观察；io_lqWrite 无 trigger 端口(OBS-12)；trigger 编码合同缺失，仅记录 reached。"
    oracle: "候选 trigger 匹配规则（R-TRIG-01，inferred）；四槽编码/chain 合同缺失。"
    completion: "逐匹配/动作组合核对 trigger 与 exceptionVec_3 导出，结清 beat；保持 gap。"
    status: active
  - id: S-TRIG-01-NOQUERY
    requirement: R-TRIG-01
    stimulus: "同 S-TRIG-01-MATCH，但令 TLB 响应 noQuery=1，且 csrTrigger 配置匹配/不匹配 vaddr。"
    expected: "候选 noQuery 时 triggerAction 强制 4'hF，经 ldout/vldout trigger 与 exceptionVec_3 观察；依据未确认前仅记录 reached。"
    oracle: "候选 noQuery 强制 4'hF（R-TRIG-01，inferred）。"
    completion: "核对 noQuery 下 trigger 导出与 exceptionVec_3，结清 beat；保持 gap。"
    status: active
  - id: S-TRIG-01-ISVEC
    requirement: R-TRIG-01
    stimulus: "分别设置 instrType[1]&fuOpType[6:5]==0（向量单元步进）与 instrType[2]（isPrf）组合，配合匹配 trigger 槽，观察 io_swInstrPrefetch_valid 与 trigger 后果。"
    expected: "候选 isVectorUnitStride/isPrf 进入 trigger 匹配，isPrf 时 S1 输出 io_swInstrPrefetch_valid；规则未确认前仅记录 reached。"
    oracle: "候选 trigger 匹配维度（R-TRIG-01，inferred）。"
    completion: "记录各 isVectorUnitStride/isPrf 组合下 trigger 与 swInstrPrefetch 后果；保持 gap。"
    status: active
  - id: S-NUKE-01-QUERY
    requirement: R-NUKE-01
    stimulus: "beat 位于 S2 拍时观察 io_rarNukeQuery_req_*/io_rawNukeQuery_req_*；在 S3 拍由外部驱动 io_rarNukeQuery_resp_*（valid/nuke 组合）与 csrCtrl_ldldVioCheckEnable=0/1，并设 matchInvalid=0/1、异常/非异常、causeOrR 组合。"
    expected: "候选 S2 在非 MMIO、非 instrType[2]、无 cause_11 且 pipeIn_valid 时发 rar/raw 查询；S3 采样响应，s3RarViolation 产生 rollback level=0、matchInvalid 产生 level=1，revokeLastCycle/revokeLastLastCycle 按候选条件输出；历史 LSU-S3-KILL-WB-001 未复验，仅记录 reached。"
    oracle: "候选 RAR/RAW nuke 查询与 rollback/revoke 规则（R-NUKE-01，inferred）；时序合同缺失。"
    completion: "核对查询字段、rollback valid/level/bits 与 revoke 输出，结清 beat 并核对无额外写回；保持 gap。"
    status: active
  - id: S-NUKE-02-STA
    requirement: R-NUKE-02
    stimulus: "beat 位于 S1/S2 拍时，外部驱动 io_staNukeQueryReq_0/1 与 io_staS2HeadNukeQueryReq_0/1，遍历 matchType=2'h2/其它、paddr[47:6]/paddr[47:4] 匹配与不匹配、robIdx flag/value/isFormer 年龄、mask 交集、sqIdx 与 uop_storeSetHit/waitSqIdx 组合。"
    expected: "候选 S1 匹配生成 pipeOut cause_11 与 fastReplayNukeFirst；S2 nuke/cause_11 抑制 rar/raw 查询并参与 shouldFastReplay；经 io_lqWrite_bits_rep_info_cause_11、cause_0..12、io_rarNukeQuery_req_valid/io_rawNukeQuery_req_valid、rollback 与 lqWrite_valid 观察；合同缺失前仅记录 reached。"
    oracle: "候选 StoreUnit nuke 匹配规则（R-NUKE-02，inferred）；历史 LSU-MATCHINV-CAUSE-001 未复验。"
    completion: "逐匹配/不匹配组合记录 cause_11 后果、查询抑制与 rollback，结清 beat；保持 gap。"
    status: active
  - id: S-PERF-01-TRAIN
    requirement: R-PERF-01
    stimulus: "上游发射代理送 entrance[5]/[6] 置位的合法 load（非 isSwInstrPrefetch），TLB 给 hit、DCache 给合法数据，分别覆盖 tlbAccessResult[1]、exception、isUncache、uncacheReplay、instrType[1] 条件；观察 S1/S2/父级延迟输出。"
    expected: "候选 io_prefetchTrainHintS1=pipeIn_valid&~kill&(entrance[6]|entrance[5])&~isSwInstrPrefetch，io_prefetchTrain_valid=pipeIn_valid&tlbAccessResult[1]&~exception&~isUncache&~uncacheReplay&(entrance[6]|entrance[5])&~instrType[1]，bits 含 robIdx/vaddr/paddr/miss/metaSource/isFirstIssue/isHwPrefetch，父级延迟一拍；io_prefetchTrainHintS2 对应 S2 valid；训练合同未确认前仅记录 reached。"
    oracle: "候选预取训练规则（R-PERF-01，inferred）；延迟/字段合同缺失。"
    completion: "逐条件核对 S1 提示、S2 训练与父级延迟输出拍位与 bits，结清 beat。"
    status: active
  - id: S-PERF-01-SWINSTR
    requirement: R-PERF-01
    stimulus: "上游送 instrType[2]&pftType[1]&pftType[0] 的软件预取，io_ldin_vaddr 给定值；观察 S1 输出。"
    expected: "候选 io_swInstrPrefetch_valid=pipeIn_valid&isSwInstrPrefetch 且 bits_vaddr=pipeIn_vaddr，io_prefetchTrainHintS1 对软件预取抑制；写回语义见 S-PREFETCH-01-SW。"
    oracle: "候选软件预取分类规则（R-PERF-01，inferred）。"
    completion: "在 S1 拍核对 swInstrPrefetch valid/vaddr 与 hint 抑制，结清 beat。"
    status: active
  - id: S-PERF-01-PERF
    requirement: R-PERF-01
    stimulus: "覆盖 S0 perf0/1、S1 perf0/1、S2 perf0..3 候选事件条件（pipeIn_valid、arb_valid&~dcache_req_ready、tlbResp_miss、cause_6、isHwPrefetch 等），记录 io_perf_0..7_value 延迟输出。"
    expected: "候选 8 个计数器映射 S0 perf0/1、S1 perf0/1、S2 perf0..3 且各经两级+父级两级寄存器延迟；事件定义未提供，当前仅按 RTL 候选记录 reached，不标 PASS。"
    oracle: "RTL 候选事件定义（R-PERF-01，inferred）；设计未提供 perf 事件定义。"
    completion: "逐事件记录计数器增量与延迟拍位；保持 gap，历史 LSU-HWPF-MISS-001 未复验。"
    status: active
  - id: S-PREFETCH-01-HW
    requirement: R-PREFETCH-01
    stimulus: "上游送 instrType[2]=1 且 pftType[1]=0（硬件预取候选编码）的合法 ldin/replay，覆盖 pftCoh 0/1；TLB/DCache 响应合法，无 redirect。"
    expected: "候选 S2 pipeOutValid=~(kill|instrType[2])&pipeIn_valid 抑制进入 S3，故不产生 io_ldout_toRob_valid/io_vldout_toRob_valid/io_lqWrite_valid/io_exceptionInfo_valid；S2 输出 io_prefetchTrain_valid 且 isHwPrefetch=1；硬件预取不写回。"
    oracle: "候选预取写回抑制规则（R-PREFETCH-01，open/inferred）；设计摘要仅明确硬件预取被消费不写回。"
    completion: "核对 S2 后无 S3 写回、无 LQ 写与训练输出 isHwPrefetch=1，结清 beat；记录 reached。"
    status: active
  - id: S-PREFETCH-01-SW
    requirement: R-PREFETCH-01
    stimulus: "上游送 instrType[2]&pftType[1]&pftType[0] 的软件预取候选编码，覆盖 pftCoh 0/1；观察 S1 swInstrPrefetch 与 S2/S3 写回。"
    expected: "候选同样被 S2 pipeOutValid 抑制不写回，但 verification__README.md 保留软件预取写回历史 FAIL 且 RTL/参考模型责任未归因；合同未确认，当前仅记录 reached，不得标 PASS。"
    oracle: "待确认的预取写回合同（R-PREFETCH-01，open）；历史 FAIL 未归因。"
    completion: "记录软件预取实际是否写回及 S1 分类输出；保持 gap 至 owner 明确硬件/软件预取写回语义。"
    status: active
  - id: S-OBS-01-STATIC
    requirement: R-OBS-01
    stimulus: "静态对账 OBS-1..OBS-13 的端口声明、位宽、常量字段与 RTL 赋值位置，不运行 DUT。"
    expected: "记录 OBS-1..13 每项的源码-端口差异与未导出字段，逐项保持 open，不以端口现状关闭要求；关闭项需提供方/消费者独立依据。"
    oracle: "NewLoadUnit.sv/LoadUnitS3.sv/NewLoadUnit.scala 与 design spec OBS-1..13（静态对账，open）。"
    completion: "输出 OBS-1..13 对账清单与关闭条件；未确认项保持 gap，不计 PASS。"
    status: active
```
