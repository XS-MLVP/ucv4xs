# coupled_l2 验证规格

## public-9b0eeb0a5 · DefaultConfig

`CoupledL2` · [来源和运行证据](../../../manifest/coupled_l2.json)

四路 A 通道各增加一个 echo_isKeyword 输入。旧父级回放先核对原 150 个非时钟输入与来源哈希，再为四个新增端口补零。新场景独立驱动关键字位，检查提示分组、仲裁、负载和握手间隔。在采样沿对照四个子实例及上层输出，检查 miss 的一级寄存与 64 个性能信号的两级映射。翻译请求沿用受控地址历史和权限对照，实际同时竞争的可达性和各性能事件的业务定义仍待确认。

### 实测范围

独立构建后用种子 1 和 3 个 worker 运行全部 178 个节点，含环境自检。结果为 172 PASS、3 UNCERTAIN、3 FAIL。原始行命中 19058/20566（92.67%），功能覆盖率 0.0000%，零命中桶 98 个。非通过用例及覆盖缺口见来源清单，资产验收不等同于产品功能签核。

父级回放依赖任务 task-2 的 operator_inputs，需配置 historical_roots.l2 下的 coupled_l2 目录并安装 pywellen。保留按测试节点列出的非通过结果以及未达目标的功能组。

本轮沿用交接时的验证工程。另从早期 task-2 恢复四个受约束随机节点、缺失汇总与性能映射各一个节点，在相同原生构建上分别执行，共 6 PASS。该批不并入上面的 UCV 全量统计，见来源清单的 additional_replay。

178 节点运行的历史采样接口只记录辅助事件，正式矩阵 98 个桶均未命中。补回用例的同一批 6 个节点另作独立复验，在真实端口采样并通过关联检查后登记矩阵。D 通道保持检查包含 echo_isKeyword，并检查首次握手前有效位是否撤回。复验中命中 16/98 个桶，按组计算的功能覆盖率为 20.0661%，另有 82 个桶未命中。独立收据、端口对应的观测和未覆盖条目见 checked_matrix_replay。试验使用同一原生构建，两轮用例不重复计数，覆盖率分别报告。

## 原工程合同与历史边界（task-000059）

旧基线的路径、端口与结论仅适用于记录版本。当前行为及变化以上文为准。

## 范围、来源与状态

本文件按 `ut_project/docs/spec/design/coupled_l2.md` 中的 10 个 FG、29 个 FC 和 29 个 CK，把每条功能要求展开为硬件事务级场景、独立预期、观察点、完成义务和 `behavior_matrix`。DUT 为 `coupled_l2`，RTL 顶层为 `CoupledL2`，本次基线为香山公开主线 `public-9b0eeb0a5`（commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，`DefaultConfig`，CIRCT `firtool-1.162.0-param`）。

- 资料模式为 `derive`。任务启动时没有提供独立微架构、TileLink、CHI、TLB 或预取接口规格，因此本文件中的 expected 全部是 `inferred` 或 `open` 的候选，不构成 `confirmed` 依据。升级为 `confirmed` 必须由用户提供启动时已纳入、内容未变化的本地独立资料，并重新执行 `UTProject(action="inspect")`。
- 本阶段只维护验证规格、场景和矩阵，不实现激励或比较代码，不运行 DUT。`planned` 只表示计划由后续真实原生 DUT 运行检查，不代表已执行或已通过；本文件不填写尚未执行的 `pass` 或 `fail`。
- `previous_project` 是只读历史资产快照，历史基线为旧 commit 和旧生成器，且历史判定为 `NO_DELIVERY`。历史场景、模型和覆盖定义仅作为复用思路，不得作为当前基线的独立 oracle 或运行证据。
- 当前基线相对历史快照的关键变化是 Hint 仲裁器改为 `RRArbiter4_L2ToL1HintInsideL2` 轮询。组 0 仅启用 slice 0/2，组 1 仅启用 slice 1/3；`lastGrant` 复位为 0，持续双源争用时组 0 从 slice 2 开始、组 1 从 slice 1 开始交替。该顺序仍是当前 RTL 推断，不是独立 L1 hint 合同。

## 通用采样与完成口径

- 除特别说明外，均在 `posedge clock` 采样；`reset` 为异步高有效。DFT 的 `io_dft_ram_aux_clk` 和测试控制端口不进入普通功能场景。
- 存在 ready 的 L1 A/B/C/D 和 MMIO A/D 通道只在 `valid && ready` 的上升沿记为接受或交付；`valid && !ready` 期间检查 valid 与全部 payload 稳定，不计完成。E 通道只有 `auto_in_N_e_valid` 与 `auto_in_N_e_bits_sink`，不得虚构 ready 握手。
- CHI TX 在 `io_lcreditCHI_tx_{req,rsp,dat}_flitv=1` 的拍采样；`flitpend` 不是进度或完成指示。CHI RX 在 `io_lcreditCHI_rx_{rsp,dat,snp}_flitv=1` 且接收信用允许时采样，`rx_*_lcrdv` 为 DUT 发出的信用。CHI 顶层没有通用 ready。
- Hint 在 `io_l2_hint_0/1_valid=1` 拍采样，是组合/单拍事件且没有 ready。`out_ready_REG` 寄存 `hintFire`，连续两次 fire 至少间隔一拍。顶层只导出 `sourceId` 与 `isKeyword`，不导出 `hasData`/`isDcache`。
- TLB 请求、TLB 响应、预取接收、预取控制、`io_l2Miss`、`io_error_*` 和 `io_perf_*` 按各自 valid、寄存输出或观察拍采样，不虚构 ready。MMIO 和 L1 的 source 身份必须按各自宽度绑定到对应端口与响应，不能把 CHI `srcID` 当作 L1 source。
- 每个被接受或触发的事务必须在场景显式声明的有限观察窗口 `T_max` 内结清。当前没有独立协议超时上界，若 `T_max` 内未完成则保留真实 `FAIL`/`INCOMPLETE` 并记录在途状态，不得用未观察到错误放行。
- 禁止副作用包括重复响应、丢失响应、身份错配、背压期间 payload 变化、未请求的 B/C/E、D、CHI、hint 或 error 流量，以及复位后旧事务残留。核对目标事务时必须同时核对旁路通道和最终静默窗口。
- 任何 expected 都必须在独立 oracle 列中标明来源、适用域和身份/粒度。当前没有 `confirmed` 独立输入，RTL 只能用于反查端口和候选行为，不能作为自证 oracle。

## 行为族 × 结果域矩阵

下表按设计规格的 10 个行为族划分合法历史与适用结果域。每格只记录本阶段的 `planned`、`gap`、`na` 或 `out-of-domain`，不记录尚未执行的运行结果。具体场景和可区分样本见后文及 YAML `behavior_matrix`。

| 行为族 | 正常完成 | 并发/背压 | 错误、替代或重试 | 复位/取消 | 范围外或不适用 |
|---|---|---|---|---|---|
| FG-L1-A-REQ | `planned`：S-L1A-SINGLE | `planned`：S-L1A-CONCURRENT、S-L1A-MULTI-SOURCE | `gap`：TileLink opcode/param/对齐与保持合同未确认 | `gap`：S-RESET-INFLIGHT 的在途取消语义未确认 | `out-of-domain`：DFT/MBIST 控制 |
| FG-L1-RESP | `planned`：S-L1READ-HIT、S-L1WRITE-FULL、S-L1WRITE-PARTIAL、S-L1BCE-PROBE | `planned`：S-L1READ-BACKPRESSURE、S-L1ORDER-BP、S-L1ORDER-BCE-BP | `gap`：D 编码、CMO 与嵌套 snoop 精确映射未确认 | `gap`：复位后旧响应/旧一致性事务边界未确认 | `na`：E 无 ready，按 valid-only 采样 |
| FG-CACHE-STORE | `planned`：S-DIR-LOOKUP、S-DATA-PARTIAL、S-DATA-REFILL、S-REPLACE-FILL | `planned`：S-DIR-BOUNDARY、S-REPLACE-HISTORY | `gap`：内部 meta、victim 策略、ECC/poison 语义未确认 | `gap`：无完整内部状态复位清单 | `out-of-domain`：DFT SRAM bypass |
| FG-MISS-PIPE | `planned`：S-MISS-SAME-LINE、S-MISS-DIFF-LINE、S-PIPE-CONCURRENT | `planned`：S-MISS-DIFF-LINE 的 MSHR 近满与乱序响应 | `gap`：CHI retry、合并规则和 txnID 精确语义未确认 | `gap`：在途 MSHR 复位取消未确认 | `out-of-domain`：对端网络延迟实现 |
| FG-CHI-LINK | `planned`：S-CHI-INIT、S-CHI-TX-MULTI、S-CHI-RX-TARGETS | `planned`：S-CHI-TX-CREDIT、S-CHI-RX-CONCURRENT | `gap`：信用初值/发放、字段编码和仲裁公平性未确认 | `gap`：在途 CHI 对端收敛未确认 | `na`：非法 flit 注入不属于合法功能域 |
| FG-MMIO | `planned`：S-MMIO-REQ-CONVERT、S-MMIO-RESP-NORMAL | `planned`：S-MMIO-REQ-MULTI、S-MMIO-RESP-NORMAL 背压 | `planned`：S-MMIO-RESP-DENIED 不悬挂；`gap`：denied/corrupt 精确传播 | `gap`：MMIO 在途复位边界未确认 | `out-of-domain`：外设和地址映射策略 |
| FG-PREFETCH | `planned`：S-PFTRAIN-ENABLE、S-PFREQ-GEN、S-PFHINT-RR-G0/G1 | `planned`：S-PFHINT-CONTENTION、S-PFHINT-RECOVERY | `gap`：预取策略、配置寄存器、接收无 ready 语义未确认 | `gap`：预取器复位初态与在途请求边界未确认 | `out-of-domain`：预取命中率/策略优劣 |
| FG-TLB | `planned`：S-TLB-REQ-SINGLE、S-TLB-ATTR-VARIANTS 的可观察性 | `planned`：S-TLB-REQ-SINGLE 的 vbop/cdp 竞争 | `gap`：TLB 配对、miss、异常/PMP/MMIO 优先级未确认 | `gap`：TLB 在途复位边界未确认 | `out-of-domain`：页表、PMP 配置和 MMU 正确性 |
| FG-STATUS | `planned`：S-STAT-ERR-SINGLE、S-STAT-MISS-CAUSE、S-STAT-PERF-MAP | `planned`：S-STAT-MISS-CAUSE 多 slice OR | `gap`：错误来源、perf 事件定义和回绕规则未确认 | `gap`：无异步复位的 perf/状态寄存器初态未确认 | `na`：perf 3/20/37/54 无顶层端口 |
| FG-RESET | `planned`：S-RESET-ASSERT、S-RESET-REASSERT | `planned`：S-RESET-INFLIGHT 复位后新请求 | `gap`：完整复位范围与输入约束未确认 | `gap`：S-RESET-INFLIGHT、S-RESET-INFLIGHT-CHI 取消语义 | `out-of-domain`：DFT/MBIST/时钟门控 |

## 等价类与区分性样本

下表说明怎样用同一合法刺激区分正确规则与代表性错误规则。表中的错误实现只用于设计判据和后续模型自检，不冒充当前 DUT 的失败结论。

| 类/组合 ID | 合法前提与历史 | 合并或拆分依据 | 正确与代表性错误差异 | 关联矩阵 |
|---|---|---|---|---|
| EQ-L1A-HANDSHAKE | 复位后，a_ready 先低后高，上游保持字段 | 接受只在 valid&&ready 上升沿发生 | 正确仅接受一次；错误在 ready=0 提前接受或重复接受 | M-L1A-HANDSHAKE、M-L1A-NO-SIDE-EFFECT |
| EQ-L1-IDENTITY | 4 个端口或同端口多 source 并发 | 端口与 source 是独立身份 | 正确逐身份匹配；错误跨端口、重复或丢响应 | M-L1A-CONC-IDENTITY、M-L1A-MULTI-COUNT |
| EQ-L1-BACKPRESSURE | D/B/C 多拍背压后恢复 | 握手前 payload 必须稳定 | 正确保持并恢复；错误撤销、改值或重复交付 | M-L1READ-BP-HOLD、M-L1ORDER-HOLD、M-L1ORDER-BCE-HOLD |
| EQ-DVALID-GATE | 已接受读在顶层门控压低 d_valid 与 d_ready 背压之间切换 | 门控与背压都不是响应丢失 | 正确区分门控、背压和真实挂起；错误把 d_valid=0 直接判丢失 | M-L1ORDER-GATE、M-L1READ-GATE |
| EQ-RAW-BYTES | 已知行后做全写或部分写再读回 | 字节使能与地址粒度决定可见结果 | 正确只更新有效字节；错误旧值、越界改写或破坏无关字节 | M-L1WRITE-READBACK、M-DATA-PARTIAL |
| EQ-REFILL-ORDER | 两拍 256 位 RX dat 填充一行 | 拍序与行内字节位置绑定 | 正确按拍组装；错误交换两拍或错配字节 | M-DATA-REFILL-ORDER、M-DATA-REFILL-READBACK |
| EQ-MISS-MERGE | 同一行或不同行的多个缺失请求并发 | 每请求身份和每行响应分别核对 | 正确每请求恰一次；错误合并丢请求、重复响应或串行号 | M-MISS-MERGE-COUNT、M-MISS-DIFF-ROUTE |
| EQ-REPLACE-WB | 填满 8 路后冲突分配，含 dirty/clean victim | 写回顺序与保留行数据是可区分点 | 正确 dirty 写回先于复用；错误直接覆盖、丢写回或破坏保留行 | M-REPLACE-DIRTY-WB、M-REPLACE-CLEAN-NOWB |
| EQ-CHI-ROUTE | 对端 flit 的 txnID/地址位指向不同目标 | slice、MMIO、stash 和 snoop 路由互斥 | 正确仅影响目标；错误跨目标副作用或错路由 | M-CHI-RX-SLICE、M-CHI-RX-MMIO、M-CHI-RX-STASH、M-CHI-RX-SNP |
| EQ-CREDIT-GATE | TX 信用从 0 累积，RX 信用耗尽后恢复 | 信用不足不得发送或接收 | 正确门控；错误零信用发送、超发或把 flitpend 当进度 | M-CHI-TX-CREDIT-GATE、M-CHI-CREDIT-RX-GATE |
| EQ-MMIO-ROUTE | MMIO A 请求与 CHI rsp/dat 带 bit11 标记 | MMIO 与 slice 路径隔离 | 正确 MMIO 请求/响应一一对应；错误进 slice 或丢 D 响应 | M-MMIO-REQ-COUNT、M-MMIO-RESP-COUNT |
| EQ-HINT-RR-G0 | 复位后组 0 slice 0/2 持续同拍有效 | 当前 RTL 轮询，非固定低编号优先 | 正确首轮 slice 2、随后交替；错误固定优先或永不让出 | M-PFHINT-G0-FIRST、M-PFHINT-G0-ALTERNATE |
| EQ-HINT-RR-G1 | 复位后组 1 slice 1/3 持续同拍有效 | 组 1 独立轮询 | 正确首轮 slice 1、随后交替；错误组间串扰或固定优先 | M-PFHINT-G1-FIRST、M-PFHINT-GROUP-ISOLATION |
| EQ-HINT-SPACING | 连续多拍争用且 out_ready_REG 阻断 | 连续 fire 至少间隔一拍 | 正确有间隔并保留待发 hint；错误连续两拍 fire 或丢 hint | M-PFHINT-SPACING、M-PFHINT-NO-LOSS |
| EQ-ERROR-OR | 单 slice 与多 slice 缺失/错误事件 | 顶层是寄存 OR/仲裁结果 | 正确逐事件可归因；错误漏报、误报或错误 slice 位 | M-STAT-ERR-ADDR、M-STAT-MISS-PULSE |
| EQ-RESET-SCOPE | 运行中复位与再次复位 | 只保证显式异步复位寄存器 | 正确不推断全部内部状态归零；错误宣称完整复位或保留旧响应 | M-RESET-EXPLICIT、M-RESET-SCOPE |
| EQ-TMAX | 对端无响应或背压不释放 | 有限窗口是完成义务 | 正确保留超时 FAIL/INCOMPLETE；错误无限等待后放行 | M-PIPE-BOUND、M-L1A-TMAX |

## 独立 oracle 来源与同源错误反查

| oracle 族 | 当前来源与版本 | 适用域 | 身份与粒度 | 当前依据 | 待确认与下一步 |
|---|---|---|---|---|---|
| L1 A/D | 输入事务历史与推断 TileLink 语义，基于当前 `CoupledL2.sv` | A 接受、D 响应、读命中、写回读 | 端口 N、source[7:0]、地址、size/beat | inferred | 取得 TileLink 接口/编码合同后确认 opcode/param/size/denied/corrupt |
| L1 B/C/E | 输入事务历史与推断一致性配对 | snoop、授权、回传、CMO | 地址 slice 位、B/C 握手、E valid-only | inferred/open | 确认 B/C/E 编码、CMO、嵌套 snoop 与无 ready 规则 |
| 缓存行与数据阵列 | 独立字节存储模型，由写/refill 输入历史计算 | 读写、部分写、refill、替换 | 64 字节行、32 字节拍、字节使能 | inferred | 确认几何、端序、字节使能、ECC/poison 与 victim 策略 |
| CHI TX/RX | 独立 flit/信用/路由模型，由待发源和对端注入历史计算 | 链路、TX 仲裁、RX 路由、信用 | txnID[11:0]、srcID=io_nodeID、每拍 flit | inferred/open | 提供 CHI 协议版本、信用初值、flit 字段与公平性合同 |
| MMIO | 输入 A 字段与对端响应历史模型 | A→CHI 请求、CHI→D 响应 | source[4:0]、64 位数据、mask[7:0]、denied/corrupt | inferred | 确认地址映射、opcode/size、bit11 路由和错误传播 |
| 预取与 Hint | 独立访问/接收历史、门控不变量和 RR 仲裁模型 | 训练后果、预取请求、hint、degree | hint sourceId/isKeyword、组 0/1、slice 0..3 | inferred/open | 确认配置寄存器、degree、接收无 ready 语义和 L1 hint 消费合同 |
| TLB/MMU | 请求历史与独立属性映射模型 | 翻译请求、响应、异常/PMP/MMIO | vaddr[49:0]、paddr[47:0]、isPrefetch、属性位 | open | 提供 TLB 配对、在途数量、miss 重发和属性优先级合同 |
| 状态上报 | 独立事件/地址模型与寄存 OR/仲裁不变量 | error、miss、perf | slice 编号、地址位、perf 编号与 6 位值 | inferred/open | 确认错误来源、miss 定义、perf 事件表与回绕/饱和规则 |
| 复位 | 当前显式异步复位寄存器清单与输入历史 | 复位期间、释放后、再次复位 | 每个顶层输出与在途账本 | inferred/open | 确认完整复位清单、输入约束、最小空闲拍和在途取消/对端协同 |

同源错误反查按以下成对控制执行：Hint 轮询模型必须拒绝固定低编号优先模型；数据模型必须拒绝忽略 `be` 或交换两拍 refill 的算法；响应账本必须拒绝首拍即完成或重复拍；信用模型必须拒绝零信用放行；MMIO 模型必须拒绝错误位宽/端序；复位模型必须拒绝把全部内部寄存器假设为异步清零。模型自检只证明模型拒绝代表性错误，不证明真实 DUT 已通过。

## 组合空间与抽样策略

完整笛卡尔空间（4 个 L1 端口 × 4 个 slice × 8 way × 1024 set × tag/地址 × 数据模式 × size/be × 背压窗口 × 并发组合 × CHI 信用/延迟 × 配置向量 × 复位相位）不可穷举。本规格采用定向优先和分层抽样：

- 定向覆盖边界：tag/set/way 的全 0、全 1、最高/最低有效位；对齐与非对齐合法边界的合法值；mask 单字节、跨 32 字节拍、首末字节；四端口并发；同组双 Hint 持续争用；多 slice 同拍状态事件；信用 0、累积、耗尽与恢复；复位前后首个请求。
- 分层抽样：每个行为族至少覆盖正常完成、背压/并发、替代响应或错误域、复位/取消域中的适用项；大空间内用固定 seed 选取代表端口、slice、tag/set 和数据模式，并记录实际到达的输入与比较。
- 高风险交叉：写后读与替换、同地址合并与乱序 CHI 响应、D 门控与背压、Hint 轮询与 `out_ready_REG`、TX/RX 信用与仲裁、MMIO bit11 路由、复位与在途 MSHR/CHI 事务。pairwise 或随机只补充大空间，不替代这些定向交叉。
- 明确不纳入本层功能目标：DFT/MBIST/时钟门控由实现和生产测试流程承接；预取算法命中率与策略优劣不是本层功能承诺；非法协议编码、越界地址和越权属性不作为合法功能反例，只能保留为 gap 或 out-of-domain。

## 退出与残余

- 6 个 `open` 要求保持未决：FC-CHI-CREDIT、FC-PF-CTRL、FC-PF-RECV、FC-TLB-REQ、FC-TLB-ATTR、FC-RESET-INFLIGHT。其可判定不变量安排 active 场景，语义部分在矩阵中保留 `gap` 并写明关闭条件。
- 6 个 `deferred` 场景不声称已覆盖：S-DIRMETA-SAME-CYCLE、S-MISS-RETRY、S-TLB-REQ-MISS、S-STAT-ERR-MULTI、S-STAT-PERF-WRAP、S-RESET-INFLIGHT-CHI。它们均因合法前态、独立合同或可观察触发方式缺失而暂缓。
- 观察残余保持：OP-DVALID、OP-SLICE-ADDR、OP-TXNID、OP-SOURCE、OP-CHI-FLIT、OP-HINT、OP-HINT-PRIO、OP-TLB、OP-PFRCV-EN、OP-STATUS-PERF、OP-RESET、OP-DIR-META、OP-PF-TRAIN。任何 RTL 推断都不能替代独立合同或同轮运行证据。
- 后续实现阶段必须为每个 active 场景落实真实合法输入、独立 expected、逐拍采样和 `T_max` 完成义务；本阶段不把场景标签、bin 命中或结构检查当成硬件通过。

```yaml
kind: verification
dut: coupled_l2
behavior_matrix:
- id: M-L1A-HANDSHAKE
  scenario: S-L1A-SINGLE
  checkpoint: CK-L1-A-ACCEPT
  outcome: A 请求仅在 a_valid&&a_ready 上升沿接受一次，source 身份进入对应 slice 并在同端口 D 响应回显
  status: planned
- id: M-L1A-NO-SIDE-EFFECT
  scenario: S-L1A-SINGLE
  checkpoint: CK-L1-A-ACCEPT
  outcome: a_ready=0 期间请求不被提前接受，未握手请求不产生 D/B/C/E/CHI 副作用
  status: planned
- id: M-L1A-ENC
  scenario: S-L1A-SINGLE
  checkpoint: CK-L1-A-ACCEPT
  outcome: A 请求 opcode/param/size/对齐及上游保持规则
  status: gap
  reason: 缺少独立 TileLink 合法编码和保持合同，不能把 RTL 推断当作 confirmed 判据。
- id: M-L1A-CONC-IDENTITY
  scenario: S-L1A-CONCURRENT
  checkpoint: CK-L1-A-ACCEPT
  outcome: 4 端口并发请求各自在同端口获得一次匹配 D 响应
  status: planned
- id: M-L1A-CONC-CROSSTALK
  scenario: S-L1A-CONCURRENT
  checkpoint: CK-L1-A-ACCEPT
  outcome: 跨端口无 source、响应或旁路副作用串扰
  status: planned
- id: M-L1A-MULTI-COUNT
  scenario: S-L1A-MULTI-SOURCE
  checkpoint: CK-L1-A-ACCEPT
  outcome: 同端口连续多 source 请求各恰一次 D 响应，无丢失或重复
  status: planned
- id: M-L1A-MULTI-ORDER
  scenario: S-L1A-MULTI-SOURCE
  checkpoint: CK-L1-A-ACCEPT
  outcome: 多 source 响应的相对顺序
  status: gap
  reason: 独立 TileLink 响应顺序合同未确认，当前只核对身份集合和唯一性。
- id: M-L1READ-DATA
  scenario: S-L1READ-HIT
  checkpoint: CK-L1-READ-HIT
  outcome: 读命中 D 数据与独立缓存行模型按 size 有效字节一致
  status: planned
- id: M-L1READ-IDENTITY
  scenario: S-L1READ-HIT
  checkpoint: CK-L1-READ-HIT
  outcome: D 响应 source 等于请求 source 且位于同端口，干净命中 denied=0、corrupt=0
  status: planned
- id: M-L1READ-BEAT-ENC
  scenario: S-L1READ-HIT
  checkpoint: CK-L1-READ-HIT
  outcome: 64 字节行到 256 位 D 的 beat 顺序及 opcode/param/echo_isKeyword 编码
  status: gap
  reason: 缺少独立 TileLink D 通道编码和 size/beat 映射合同。
- id: M-L1READ-BP-HOLD
  scenario: S-L1READ-BACKPRESSURE
  checkpoint: CK-L1-READ-HIT
  outcome: d_valid=1&&d_ready=0 期间 d_valid 与全部 d_bits_* 稳定且不计完成
  status: planned
- id: M-L1READ-BP-RESUME
  scenario: S-L1READ-BACKPRESSURE
  checkpoint: CK-L1-READ-HIT
  outcome: d_ready 恢复后同一响应恰经一次握手交付
  status: planned
- id: M-L1READ-GATE
  scenario: S-L1READ-BACKPRESSURE
  checkpoint: CK-L1-READ-HIT
  outcome: 顶层 d_valid 门控与真实响应丢失分开判定
  status: planned
- id: M-L1WRITE-RESP
  scenario: S-L1WRITE-FULL
  checkpoint: CK-L1-WRITE
  outcome: 写请求在 T_max 内获得恰一次 D 完成响应且 source 回显
  status: planned
- id: M-L1WRITE-READBACK
  scenario: S-L1WRITE-FULL
  checkpoint: CK-L1-WRITE
  outcome: 同地址写后读回数据与独立字节模型一致
  status: planned
- id: M-L1WRITE-ENC
  scenario: S-L1WRITE-FULL
  checkpoint: CK-L1-WRITE
  outcome: 合法写 opcode/param 与完成响应编码
  status: gap
  reason: 合法写编码和响应映射待独立 TileLink 合同确认。
- id: M-L1WRITE-PARTIAL-DATA
  scenario: S-L1WRITE-PARTIAL
  checkpoint: CK-L1-WRITE
  outcome: 部分写仅更新 mask/size 有效字节，未使能字节保持原值
  status: planned
- id: M-L1WRITE-PARTIAL-ORDER
  scenario: S-L1WRITE-PARTIAL
  checkpoint: CK-L1-WRITE
  outcome: 写与后续读按 source 身份各恰一次结清
  status: planned
- id: M-L1WRITE-WB-DATA
  scenario: S-L1WRITE-EVICT
  checkpoint: CK-L1-WRITE
  outcome: 脏行驱逐在复用路前发出 CHI txreq+txdat，写回地址、be 和数据与模型一致
  status: planned
- id: M-L1WRITE-WB-ORDER
  scenario: S-L1WRITE-EVICT
  checkpoint: CK-L1-WRITE
  outcome: 写回先于新行分配后的后续命中或响应
  status: planned
- id: M-L1WRITE-WB-ENC
  scenario: S-L1WRITE-EVICT
  checkpoint: CK-L1-WRITE
  outcome: CHI 写回 flit 的 opcode 和字段编码
  status: gap
  reason: CHI flit 字段与 opcode 编码待独立合同确认。
- id: M-L1BCE-ADDR
  scenario: S-L1BCE-PROBE
  checkpoint: CK-L1-B-C-E
  outcome: B 地址 bits[7:6] 等于 slice 编号 N，其余地址位与触发地址一致
  status: planned
- id: M-L1BCE-HOLD
  scenario: S-L1BCE-PROBE
  checkpoint: CK-L1-B-C-E
  outcome: b_ready=0 期间 b_valid 与全部 b_bits_* 稳定
  status: planned
- id: M-L1BCE-PAIR
  scenario: S-L1BCE-PROBE
  checkpoint: CK-L1-B-C-E
  outcome: C 握手与 E valid-only sink 按账本配对到对应 B/D 事务
  status: planned
- id: M-L1BCE-ENC
  scenario: S-L1BCE-PROBE
  checkpoint: CK-L1-B-C-E
  outcome: B/C/E opcode/param/sink 语义及 CMO/嵌套 snoop 编码
  status: gap
  reason: 独立一致性协议合同缺失，当前只核对地址位、稳定性和配对计数。
- id: M-L1BCE-E-READY
  scenario: S-L1BCE-PROBE
  checkpoint: CK-L1-B-C-E
  outcome: E 通道 ready 握手
  status: na
  reason: 顶层只有 auto_in_N_e_valid 和 e_bits_sink，没有 e_ready，按 valid-only 采样。
- id: M-L1BCE-MULTI-DISPATCH
  scenario: S-L1BCE-MULTI
  checkpoint: CK-L1-B-C-E
  outcome: 多 snoop 各自只向地址对应 N 端口发出 B，bits[7:6]=N
  status: planned
- id: M-L1BCE-MULTI-COUNT
  scenario: S-L1BCE-MULTI
  checkpoint: CK-L1-B-C-E
  outcome: 多事务并发下 B/C/E 每事务恰一次，无重复、丢弃或串扰
  status: planned
- id: M-L1BCE-SLICEADDR
  scenario: S-L1BCE-MULTI
  checkpoint: CK-L1-B-C-E
  outcome: B bits[7:6] 与 RX snoop addr[4:3] 的 slice 编码关系
  status: gap
  reason: 两种地址位约定是否等价缺少独立地址/路由合同。
- id: M-L1ORDER-HOLD
  scenario: S-L1ORDER-BP
  checkpoint: CK-L1-ORDER-BACKPRESSURE
  outcome: d_valid=1&&d_ready=0 期间 d_valid 与全部 d_bits_* 保持稳定
  status: planned
- id: M-L1ORDER-LEDGER
  scenario: S-L1ORDER-BP
  checkpoint: CK-L1-ORDER-BACKPRESSURE
  outcome: 背压恢复后每请求恰一次 D 响应，无丢失、重复或未请求响应
  status: planned
- id: M-L1ORDER-GATE
  scenario: S-L1ORDER-BP
  checkpoint: CK-L1-ORDER-BACKPRESSURE
  outcome: 顶层 d_valid 门控压低不计为丢失，门控允许且无背压时长期不响应保留 FAIL
  status: planned
- id: M-L1ORDER-SEQ
  scenario: S-L1ORDER-BP
  checkpoint: CK-L1-ORDER-BACKPRESSURE
  outcome: 多请求 D 响应顺序
  status: gap
  reason: 响应顺序要求待独立 TileLink/一致性合同确认。
- id: M-L1ORDER-BCE-HOLD
  scenario: S-L1ORDER-BCE-BP
  checkpoint: CK-L1-ORDER-BACKPRESSURE
  outcome: b_valid/c_valid 在未握手前不撤销、不改值
  status: planned
- id: M-L1ORDER-BCE-LEDGER
  scenario: S-L1ORDER-BCE-BP
  checkpoint: CK-L1-ORDER-BACKPRESSURE
  outcome: 背压恢复后 B/C 与关联 A/D 事务按账本结清
  status: planned
- id: M-DIR-LOOKUP
  scenario: S-DIR-LOOKUP
  checkpoint: CK-DIR-LOOKUP
  outcome: 命中访问数据正确，缺失访问产生正确地址 CHI txreq 并在 refill 后完成
  status: planned
- id: M-DIR-ALIAS
  scenario: S-DIR-LOOKUP
  checkpoint: CK-DIR-LOOKUP
  outcome: 不同 tag 不误命中，不同 set 不互相覆盖
  status: planned
- id: M-DIR-META
  scenario: S-DIR-LOOKUP
  checkpoint: CK-DIR-LOOKUP
  outcome: 内部目录 meta 状态和精确命中分类
  status: gap
  reason: 目录内部状态不可直接观察，几何与状态编码缺少独立合同。
- id: M-DIR-BOUNDARY
  scenario: S-DIR-BOUNDARY
  checkpoint: CK-DIR-LOOKUP
  outcome: 边界 tag/set 不产生别名或误命中，同 set 不同 tag 独立区分
  status: planned
- id: M-DIR-GEOM
  scenario: S-DIR-BOUNDARY
  checkpoint: CK-DIR-LOOKUP
  outcome: tag/set/way 几何和地址位域边界
  status: gap
  reason: 缓存几何和地址位域合同未独立确认。
- id: M-DIRMETA-EVICT
  scenario: S-DIRMETA-EVICT
  checkpoint: CK-DIR-META-UPDATE
  outcome: 被驱逐旧 tag 不再命中，新状态可观察响应符合模型，dirty 行写回内容一致
  status: planned
- id: M-DIRMETA-ORDER
  scenario: S-DIRMETA-EVICT
  checkpoint: CK-DIR-META-UPDATE
  outcome: dirty 写回先于 victim 路复用，未涉及行不被破坏
  status: planned
- id: M-DIRMETA-INTERNAL
  scenario: S-DIRMETA-EVICT
  checkpoint: CK-DIR-META-UPDATE
  outcome: 内部 meta、clients/alias、CMO 和嵌套 snoop 精确状态转移
  status: gap
  reason: 内部 meta 无顶层端口，CMO/嵌套 snoop 状态合同未确认。
- id: M-DIRMETA-SAME-CYCLE
  scenario: S-DIRMETA-SAME-CYCLE
  checkpoint: CK-DIR-META-UPDATE
  outcome: 同拍 meta 读写冲突的合法前态与优先级
  status: gap
  reason: 同拍 meta 读写优先级和冲突裁决未确认。
- id: M-DATA-PARTIAL
  scenario: S-DATA-PARTIAL
  checkpoint: CK-DATA-ARRAY
  outcome: 不同 be 模式只更新有效字节，首末字节和跨拍写不越界
  status: planned
- id: M-DATA-ALIGN
  scenario: S-DATA-PARTIAL
  checkpoint: CK-DATA-ARRAY
  outcome: 非法对齐、非法 be 和端序边界
  status: gap
  reason: 合法对齐/字节使能/端序合同未确认，不造非法功能激励。
- id: M-DATA-REFILL-ORDER
  scenario: S-DATA-REFILL
  checkpoint: CK-DATA-ARRAY
  outcome: 两拍 256 位 RX dat 按序组装为 512 位行
  status: planned
- id: M-DATA-REFILL-READBACK
  scenario: S-DATA-REFILL
  checkpoint: CK-DATA-ARRAY
  outcome: refill 后同地址读回逐字节与独立模型一致
  status: planned
- id: M-DATA-POISON
  scenario: S-DATA-REFILL
  checkpoint: CK-DATA-ARRAY
  outcome: dataCheck、poison 和 ECC 错误数据语义
  status: gap
  reason: 错误数据标记与 poison 语义缺少独立合同。
- id: M-REPLACE-DIRTY-WB
  scenario: S-REPLACE-FILL
  checkpoint: CK-REPLACE
  outcome: dirty victim 在复用路前完成写回且内容一致
  status: planned
- id: M-REPLACE-CLEAN-NOWB
  scenario: S-REPLACE-FILL
  checkpoint: CK-REPLACE
  outcome: clean victim 不产生多余写回，新行命中且旧 tag 不再命中
  status: planned
- id: M-REPLACE-VICTIM
  scenario: S-REPLACE-FILL
  checkpoint: CK-REPLACE
  outcome: victim 精确选择和替换策略
  status: gap
  reason: 替换策略缺少独立合同，当前只判写回顺序、保留数据和不丢失。
- id: M-REPLACE-RETAIN
  scenario: S-REPLACE-HISTORY
  checkpoint: CK-REPLACE
  outcome: 不同访问历史替换后保留行数据逐字节一致
  status: planned
- id: M-REPLACE-HISTORY-VICTIM
  scenario: S-REPLACE-HISTORY
  checkpoint: CK-REPLACE
  outcome: victim 选择随访问历史区分
  status: gap
  reason: victim 策略模型缺失，无法判定历史敏感性。
- id: M-MISS-MERGE-COUNT
  scenario: S-MISS-SAME-LINE
  checkpoint: CK-MISS-TRACK
  outcome: 同一行并发缺失请求各恰一次 D 响应，无丢失或重复
  status: planned
- id: M-MISS-MERGE-IDENTITY
  scenario: S-MISS-SAME-LINE
  checkpoint: CK-MISS-TRACK
  outcome: 每个响应 source 与请求身份匹配并回到对应端口
  status: planned
- id: M-MISS-MERGE-RULE
  scenario: S-MISS-SAME-LINE
  checkpoint: CK-MISS-TRACK
  outcome: 同地址合并的内部规则和允许的 CHI 请求数
  status: gap
  reason: MSHR 合并规则和容量未确认。
- id: M-MISS-DIFF-REQ
  scenario: S-MISS-DIFF-LINE
  checkpoint: CK-MISS-TRACK
  outcome: 每个不同行缺失发出地址一致的 CHI txreq，不重复、不丢失
  status: planned
- id: M-MISS-DIFF-ROUTE
  scenario: S-MISS-DIFF-LINE
  checkpoint: CK-MISS-TRACK
  outcome: 乱序 CHI 响应只匹配对应请求行和身份，无跨行串扰
  status: planned
- id: M-MISS-DIFF-TXNID
  scenario: S-MISS-DIFF-LINE
  checkpoint: CK-MISS-TRACK
  outcome: MSHR 容量、txnID 重拼和乱序配对编码
  status: gap
  reason: MSHR 容量与 CHI txnID 编解码合同未确认。
- id: M-MISS-RETRY
  scenario: S-MISS-RETRY
  checkpoint: CK-MISS-TRACK
  outcome: CHI retry 后重发与最终交付
  status: gap
  reason: retry 合法条件、重发语义与次数未确认。
- id: M-PIPE-LEDGER
  scenario: S-PIPE-CONCURRENT
  checkpoint: CK-PIPE-COMPLETION
  outcome: 停止输入并释放背压后已接受集合等于已响应集合，未结清数为 0
  status: planned
- id: M-PIPE-NO-SIDE-EFFECT
  scenario: S-PIPE-CONCURRENT
  checkpoint: CK-PIPE-COMPLETION
  outcome: 结束静默窗口无额外 D/B/C/E/CHI/hint/error 副作用
  status: planned
- id: M-PIPE-BOUND
  scenario: S-PIPE-CONCURRENT
  checkpoint: CK-PIPE-COMPLETION
  outcome: 协议允许的最大完成时间和取消边界
  status: gap
  reason: 没有独立协议超时上界，T_max 仅作为场景完成窗口。
- id: M-CHI-INIT-HANDSHAKE
  scenario: S-CHI-INIT
  checkpoint: CK-CHI-LINK-INIT
  outcome: linkactive、sysco 与 sactive 握手按推断顺序推进且 T_max 内不卡死
  status: planned
- id: M-CHI-INIT-GATE
  scenario: S-CHI-INIT
  checkpoint: CK-CHI-LINK-INIT
  outcome: 链路未激活时 TX req/rsp/dat flitv 保持 0
  status: planned
- id: M-CHI-INIT-NODEID
  scenario: S-CHI-INIT
  checkpoint: CK-CHI-LINK-INIT
  outcome: 激活后 TX flit 的 srcID 与 io_nodeID 一致
  status: planned
- id: M-CHI-INIT-SEQ
  scenario: S-CHI-INIT
  checkpoint: CK-CHI-LINK-INIT
  outcome: LinkMonitor 精确拍序、复位初态和握手超时
  status: gap
  reason: 独立 CHI 链路状态机合同未确认，当前只核对门控、握手推进和 nodeID。
- id: M-CHI-INIT-DELAY-GATE
  scenario: S-CHI-INIT-DELAY
  checkpoint: CK-CHI-LINK-INIT
  outcome: 对端延迟应答期间不提前发送 TX flit
  status: planned
- id: M-CHI-INIT-DELAY-FINAL
  scenario: S-CHI-INIT-DELAY
  checkpoint: CK-CHI-LINK-INIT
  outcome: 延迟结束后链路在 T_max 内到达预期终态
  status: planned
- id: M-CHI-TX-ONE-PER-CYCLE
  scenario: S-CHI-TX-MULTI
  checkpoint: CK-CHI-TX-ARB
  outcome: 每个 TX 通道每拍至多一个 flitv，flit 对应真实待发源
  status: planned
- id: M-CHI-TX-SOURCE
  scenario: S-CHI-TX-MULTI
  checkpoint: CK-CHI-TX-ARB
  outcome: 4 slice、MMIO 与 stash 的 req/rsp/dat 源在 T_max 内无丢失、重复或凭空产生
  status: planned
- id: M-CHI-TX-TXNID
  scenario: S-CHI-TX-MULTI
  checkpoint: CK-CHI-TX-ARB
  outcome: txnID 重拼、bit11/bit8 与 slice bits[10:9] 编码
  status: gap
  reason: CHI txnID 位域和保留值缺少独立合同。
- id: M-CHI-TX-FAIRNESS
  scenario: S-CHI-TX-MULTI
  checkpoint: CK-CHI-TX-ARB
  outcome: TX 仲裁公平性、允许重排与长期无饥饿
  status: gap
  reason: 独立 CHI TX 仲裁策略合同未确认。
- id: M-CHI-TX-CREDIT-GATE
  scenario: S-CHI-TX-CREDIT
  checkpoint: CK-CHI-TX-ARB
  outcome: 对应 TX 信用为 0 时 flitv=0，信用恢复后有限发送
  status: planned
- id: M-CHI-TX-FLITPEND
  scenario: S-CHI-TX-CREDIT
  checkpoint: CK-CHI-TX-ARB
  outcome: flitpend 复位后置 1 并保持，不作为进度或完成指示
  status: planned
- id: M-CHI-TX-CREDIT-SEM
  scenario: S-CHI-TX-CREDIT
  checkpoint: CK-CHI-TX-ARB
  outcome: TX 信用初值、同拍发放/消费顺序和溢出保护
  status: gap
  reason: FC-CHI-CREDIT 为 open，独立信用合同缺失。
- id: M-CHI-RX-SLICE
  scenario: S-CHI-RX-TARGETS
  checkpoint: CK-CHI-RX-ROUTE
  outcome: rsp/dat 按 txnID[10:9] 仅路由到对应 slice
  status: planned
- id: M-CHI-RX-MMIO
  scenario: S-CHI-RX-TARGETS
  checkpoint: CK-CHI-RX-ROUTE
  outcome: txnID bit11 的 rsp/dat 仅进入 MMIOBridge 路径
  status: planned
- id: M-CHI-RX-STASH
  scenario: S-CHI-RX-TARGETS
  checkpoint: CK-CHI-RX-ROUTE
  outcome: txnID bit8 的 rsp/dat 仅进入 Prefetcher stash 路径
  status: planned
- id: M-CHI-RX-SNP
  scenario: S-CHI-RX-TARGETS
  checkpoint: CK-CHI-RX-ROUTE
  outcome: snp 按 addr[4:3] 选 slice 并只产生对应 L1 B 行为
  status: planned
- id: M-CHI-RX-ENC
  scenario: S-CHI-RX-TARGETS
  checkpoint: CK-CHI-RX-ROUTE
  outcome: CHI opcode/字段编码、PCrdGrant 与非法目标拒绝
  status: gap
  reason: 独立 CHI 解包、路由和 PCrdGrant 合同未确认。
- id: M-CHI-RX-CONC-ROUTE
  scenario: S-CHI-RX-CONCURRENT
  checkpoint: CK-CHI-RX-ROUTE
  outcome: 多目标并发 flit 无串扰或丢失
  status: planned
- id: M-CHI-RX-CREDIT-GATE
  scenario: S-CHI-RX-CONCURRENT
  checkpoint: CK-CHI-RX-ROUTE
  outcome: 接收信用为 0 时不消费 flit，信用发放后恢复接收
  status: planned
- id: M-CHI-CREDIT-TX-GATE
  scenario: S-CHI-CREDIT-TX
  checkpoint: CK-CHI-CREDIT
  outcome: TX 信用为 0 不发 flit，lcrdv 累积后有限消费且无下溢
  status: planned
- id: M-CHI-CREDIT-TX-INIT
  scenario: S-CHI-CREDIT-TX
  checkpoint: CK-CHI-CREDIT
  outcome: TX 信用初值、发放时机和溢出语义
  status: gap
  reason: FC-CHI-CREDIT 为 open，独立信用合同缺失。
- id: M-CHI-CREDIT-RX-GATE
  scenario: S-CHI-CREDIT-RX
  checkpoint: CK-CHI-CREDIT
  outcome: RX 仅在已发放未消费信用允许时接收 flit，lcrdv 不超发
  status: planned
- id: M-CHI-CREDIT-RX-INIT
  scenario: S-CHI-CREDIT-RX
  checkpoint: CK-CHI-CREDIT
  outcome: RX 复位初值、发放时机和溢出保护语义
  status: gap
  reason: FC-CHI-CREDIT 为 open，独立信用合同缺失。
- id: M-MMIO-REQ-COUNT
  scenario: S-MMIO-REQ-CONVERT
  checkpoint: CK-MMIO-REQ
  outcome: 每个被接受 MMIO A 请求恰产生一个对应 CHI txreq
  status: planned
- id: M-MMIO-REQ-FIELDS
  scenario: S-MMIO-REQ-CONVERT
  checkpoint: CK-MMIO-REQ
  outcome: 地址、size、mask、data 与 bit11 txnID 映射一致
  status: planned
- id: M-MMIO-REQ-ENC
  scenario: S-MMIO-REQ-CONVERT
  checkpoint: CK-MMIO-REQ
  outcome: MMIO 地址域、opcode 与字段编码合同
  status: gap
  reason: MMIO 合法编码和地址映射合同未确认。
- id: M-MMIO-REQ-MULTI-COUNT
  scenario: S-MMIO-REQ-MULTI
  checkpoint: CK-MMIO-REQ
  outcome: 多 source MMIO 请求在背压和信用节流后各恰一次转换
  status: planned
- id: M-MMIO-REQ-MULTI-IDENTITY
  scenario: S-MMIO-REQ-MULTI
  checkpoint: CK-MMIO-REQ
  outcome: 多 MMIO source 无串扰或重复
  status: planned
- id: M-MMIO-RESP-COUNT
  scenario: S-MMIO-RESP-NORMAL
  checkpoint: CK-MMIO-RESP
  outcome: 每个 MMIO 请求恰一个 D 响应且 source 匹配
  status: planned
- id: M-MMIO-RESP-BP
  scenario: S-MMIO-RESP-NORMAL
  checkpoint: CK-MMIO-RESP
  outcome: d_ready=0 期间 d_valid 与 payload 稳定，恢复后一次交付
  status: planned
- id: M-MMIO-RESP-DATA
  scenario: S-MMIO-RESP-NORMAL
  checkpoint: CK-MMIO-RESP
  outcome: D data 与 CHI 返回数据按 size 和字节使能一致
  status: planned
- id: M-MMIO-RESP-ENC
  scenario: S-MMIO-RESP-NORMAL
  checkpoint: CK-MMIO-RESP
  outcome: MMIO D opcode/param/size/denied/corrupt 编码
  status: gap
  reason: MMIO D 响应编码和错误传播合同未确认。
- id: M-MMIO-RESP-NOHANG
  scenario: S-MMIO-RESP-DENIED
  checkpoint: CK-MMIO-RESP
  outcome: denied/corrupt 变体仍在 T_max 内产生匹配 D 响应，不悬挂
  status: planned
- id: M-MMIO-RESP-PROP
  scenario: S-MMIO-RESP-DENIED
  checkpoint: CK-MMIO-RESP
  outcome: denied/corrupt 到 D 字段和错误码的精确传播
  status: gap
  reason: 错误码和 denied/corrupt 传播映射未确认。
- id: M-PFTRAIN-CAUSE
  scenario: S-PFTRAIN-ENABLE
  checkpoint: CK-PF-TRAIN
  outcome: 合法训练序列产生相关可观察预取后果或合法无预取，且不破坏需求数据
  status: planned
- id: M-PFTRAIN-ALGO
  scenario: S-PFTRAIN-ENABLE
  checkpoint: CK-PF-TRAIN
  outcome: 预取训练字段语义与策略算法正确性
  status: gap
  reason: 预取策略和训练字段合同未确认，策略命中率不作为功能承诺。
- id: M-PFTRAIN-DIS-EN
  scenario: S-PFTRAIN-DISABLE
  checkpoint: CK-PF-TRAIN
  outcome: 禁用窗口不产生新预取请求或 CHI 预取 flit
  status: planned
- id: M-PFTRAIN-DIS-TIMING
  scenario: S-PFTRAIN-DISABLE
  checkpoint: CK-PF-TRAIN
  outcome: 预取使能和禁用配置的生效拍
  status: gap
  reason: 配置生效时序合同未确认。
- id: M-PFREQ-OBS
  scenario: S-PFREQ-GEN
  checkpoint: CK-PF-REQ
  outcome: 预取请求地址合法、最终结清且不破坏需求数据
  status: planned
- id: M-PFREQ-DELAY
  scenario: S-PFREQ-GEN
  checkpoint: CK-PF-REQ
  outcome: 预取延迟和策略字段语义
  status: gap
  reason: 预取延迟与策略合同未确认。
- id: M-PFREQ-QUIET
  scenario: S-PFREQ-QUIET
  checkpoint: CK-PF-REQ
  outcome: 禁用且无训练时不产生自发预取副作用
  status: planned
- id: M-PFHINT-G0-FIRST
  scenario: S-PFHINT-RR-G0
  checkpoint: CK-PF-HINT
  outcome: 复位后组 0 双源持续争用首次允许 fire 选择 slice 2
  status: planned
- id: M-PFHINT-G0-ALTERNATE
  scenario: S-PFHINT-RR-G0
  checkpoint: CK-PF-HINT
  outcome: 组 0 持续争用按 slice 2、slice 0 交替，连续 fire 至少间隔一拍
  status: planned
- id: M-PFHINT-G0-PAYLOAD
  scenario: S-PFHINT-RR-G0
  checkpoint: CK-PF-HINT
  outcome: 每次 hint_0 的 sourceId 与 isKeyword 来自被选 slice，无丢失或重复
  status: planned
- id: M-PFHINT-CONTRACT
  scenario: S-PFHINT-RR-G0
  checkpoint: CK-PF-HINT
  outcome: L1 hint 消费合同、hasData/isDcache 裁剪与独立轮询规则
  status: gap
  reason: 当前顺序仅为 RTL 推断，独立 L1 hint 消费和仲裁合同缺失。
- id: M-PFHINT-G1-FIRST
  scenario: S-PFHINT-RR-G1
  checkpoint: CK-PF-HINT
  outcome: 复位后组 1 双源持续争用首次允许 fire 选择 slice 1
  status: planned
- id: M-PFHINT-G1-ALTERNATE
  scenario: S-PFHINT-RR-G1
  checkpoint: CK-PF-HINT
  outcome: 组 1 持续争用按 slice 1、slice 3 交替
  status: planned
- id: M-PFHINT-GROUP-ISOLATION
  scenario: S-PFHINT-RR-G1
  checkpoint: CK-PF-HINT
  outcome: hint_0 与 hint_1 独立推进，无跨组串扰
  status: planned
- id: M-PFHINT-SPACING
  scenario: S-PFHINT-CONTENTION
  checkpoint: CK-PF-HINT
  outcome: 连续争用中每个 hint 口两次 fire 至少间隔一拍
  status: planned
- id: M-PFHINT-NO-LOSS
  scenario: S-PFHINT-CONTENTION
  checkpoint: CK-PF-HINT
  outcome: 阻断拍不丢 hint，允许拍按 RR 选择且无重复
  status: planned
- id: M-PFHINT-RR-MODEL
  scenario: S-PFHINT-CONTENTION
  checkpoint: CK-PF-HINT
  outcome: 独立 RR 仲裁与 out_ready_REG 间隔模型
  status: gap
  reason: 当前仅有 RTL 推断的 RR 模型，缺少独立 L1 hint 合同。
- id: M-PFHINT-WITHDRAW
  scenario: S-PFHINT-RECOVERY
  checkpoint: CK-PF-HINT
  outcome: 胜者撤销后败者获得服务且 payload 正确
  status: planned
- id: M-PFHINT-SINGLE
  scenario: S-PFHINT-RECOVERY
  checkpoint: CK-PF-HINT
  outcome: 单源 hint 正常单拍 fire，无重复
  status: planned
- id: M-PFHINT-DCACHE
  scenario: S-PFHINT-RECOVERY
  checkpoint: CK-PF-HINT
  outcome: 非 D-cache 路径过滤、hasData/isDcache 裁剪与 L1 消费
  status: gap
  reason: 顶层不导出 hasData/isDcache，独立 L1 hint 合同缺失。
- id: M-PFCTRL-GATE
  scenario: S-PFCTRL-TOGGLE
  checkpoint: CK-PF-CTRL
  outcome: 逐项禁用配置时对应预取路径不产生新预取，需求数据不受破坏
  status: planned
- id: M-PFCTRL-SEM
  scenario: S-PFCTRL-TOGGLE
  checkpoint: CK-PF-CTRL
  outcome: 配置生效拍、寄存器语义和 degree 定义
  status: gap
  reason: FC-PF-CTRL 为 open，独立配置合同缺失。
- id: M-PFRECV-L2-MAP
  scenario: S-PFRECV-L2
  checkpoint: CK-PF-RECV
  outcome: 普通接收地址映射 addr[47:16]→tag、addr[15:6]→set 且 pfSource 透传
  status: planned
- id: M-PFRECV-L2-GATE
  scenario: S-PFRECV-L2
  checkpoint: CK-PF-RECV
  outcome: 使能关闭时不产生新预取，无 ready 时不虚构握手
  status: planned
- id: M-PFRECV-L2-SEM
  scenario: S-PFRECV-L2
  checkpoint: CK-PF-RECV
  outcome: 接收使能延迟、重复 valid、背压和地址域语义
  status: gap
  reason: FC-PF-RECV 为 open，独立接收接口合同缺失。
- id: M-PFRECV-L3-NOCORRUPT
  scenario: S-PFRECV-L3
  checkpoint: CK-PF-RECV
  outcome: L3 接收不破坏需求请求与有效缓存数据，不产生需求响应副作用
  status: planned
- id: M-PFRECV-L3-ROUTE
  scenario: S-PFRECV-L3
  checkpoint: CK-PF-RECV
  outcome: L3 地址域和 StashPrefetcher 目标语义
  status: gap
  reason: L3 接收与 stash 路由合同未确认。
- id: M-PFRECV-INVALID
  scenario: S-PFRECV-GATE
  checkpoint: CK-PF-RECV
  outcome: addr_valid=0 或使能关闭时不产生接收副作用
  status: planned
- id: M-PFRECV-DOMAIN
  scenario: S-PFRECV-GATE
  checkpoint: CK-PF-RECV
  outcome: 非法或越界预取地址的处置
  status: gap
  reason: 预取地址合法域合同未确认，不造非法功能激励。
- id: M-TLB-REQ-FIELDS
  scenario: S-TLB-REQ-SINGLE
  checkpoint: CK-TLB-REQ
  outcome: TLB 请求 valid 拍的 vaddr 与 isPrefetch 和触发路径一致
  status: planned
- id: M-TLB-REQ-PAIR
  scenario: S-TLB-REQ-SINGLE
  checkpoint: CK-TLB-REQ
  outcome: TLB 请求与响应一一配对、在途数量和 paddr 对齐
  status: gap
  reason: 顶层无 req_ready/resp_ready 或显式事务号，配对和在途合同为 open。
- id: M-TLB-REQ-PRIO
  scenario: S-TLB-REQ-SINGLE
  checkpoint: CK-TLB-REQ
  outcome: vbop 与 cdp 同拍请求的固定优先级
  status: gap
  reason: 当前优先级仅为 RTL 推断，缺少独立 TLB 请求合同。
- id: M-TLB-REQ-MISS-SEM
  scenario: S-TLB-REQ-MISS
  checkpoint: CK-TLB-REQ
  outcome: TLB miss 后的重发、异常或终止
  status: gap
  reason: TLB miss 响应语义与在途配对未确认。
- id: M-TLB-ATTR-OBS
  scenario: S-TLB-ATTR-VARIANTS
  checkpoint: CK-TLB-ATTR
  outcome: miss、异常、PMP/MMIO、pbmt 变体在 T_max 内产生可观察结果且不静默丢失
  status: planned
- id: M-TLB-ATTR-MAP
  scenario: S-TLB-ATTR-VARIANTS
  checkpoint: CK-TLB-ATTR
  outcome: 属性到 denied/corrupt/error/MMIO 的精确映射和优先级
  status: gap
  reason: FC-TLB-ATTR 为 open，独立属性映射合同缺失。
- id: M-STAT-ERR-ADDR
  scenario: S-STAT-ERR-SINGLE
  checkpoint: CK-STATUS-ERROR
  outcome: 单错 io_error_valid=1，地址 bits[7:6]=slice N 且其余位与触发地址对应
  status: planned
- id: M-STAT-ERR-TRIGGER
  scenario: S-STAT-ERR-SINGLE
  checkpoint: CK-STATUS-ERROR
  outcome: 错误来源、合法触发方式和上报脉宽
  status: gap
  reason: 顶层无独立合法错误注入合同，错误来源与脉宽未确认。
- id: M-STAT-ERR-PRIO
  scenario: S-STAT-ERR-MULTI
  checkpoint: CK-STATUS-ERROR
  outcome: 多 slice 同拍错误的固定优先级 Slice0>1>2>3
  status: gap
  reason: 多错合法前态无法构造，且固定优先级仅为 RTL 推断。
- id: M-STAT-MISS-HIT
  scenario: S-STAT-MISS-CAUSE
  checkpoint: CK-STATUS-MISS
  outcome: 命中访问不产生 io_l2Miss，缺失事件按寄存一拍关系置起
  status: planned
- id: M-STAT-MISS-PULSE
  scenario: S-STAT-MISS-CAUSE
  checkpoint: CK-STATUS-MISS
  outcome: 多 slice 同拍缺失仍为单比特 OR，无漏报或误报
  status: planned
- id: M-STAT-MISS-DEF
  scenario: S-STAT-MISS-CAUSE
  checkpoint: CK-STATUS-MISS
  outcome: 缺失事件的精确定义、脉宽和与访问的因果窗口
  status: gap
  reason: FC-STATUS-MISS 的精确定义和持续拍数未独立确认。
- id: M-STAT-PERF-MAP
  scenario: S-STAT-PERF-MAP
  checkpoint: CK-STATUS-PERF
  outcome: slice 到全局 perf 编号映射和四级寄存路径符合推断
  status: planned
- id: M-STAT-PERF-QUIET
  scenario: S-STAT-PERF-MAP
  checkpoint: CK-STATUS-PERF
  outcome: 无对应事件时已实例化 perf 计数不增，缺失端口 3/20/37/54 不可观察
  status: planned
- id: M-STAT-PERF-SEM
  scenario: S-STAT-PERF-MAP
  checkpoint: CK-STATUS-PERF
  outcome: perf 事件定义、计数窗口、回绕/饱和规则
  status: gap
  reason: 性能事件定义与计数语义未确认（OP-STATUS-PERF）。
- id: M-STAT-PERF-WRAP
  scenario: S-STAT-PERF-WRAP
  checkpoint: CK-STATUS-PERF
  outcome: 6 位 perf 计数器边界回绕或饱和
  status: gap
  reason: 事件定义和回绕/饱和规则未确认，无法合法达到边界。
- id: M-RESET-EXPLICIT
  scenario: S-RESET-ASSERT
  checkpoint: CK-RESET-STATE
  outcome: 显式异步复位寄存器对应输出进入确定初态，未复位寄存器不被推断归零
  status: planned
- id: M-RESET-FIRST-REQ
  scenario: S-RESET-ASSERT
  checkpoint: CK-RESET-STATE
  outcome: 复位释放后首个合法请求在 T_max 内完成且无已完成事务残留副作用
  status: planned
- id: M-RESET-SCOPE
  scenario: S-RESET-ASSERT
  checkpoint: CK-RESET-STATE
  outcome: 完整复位清单、输入约束和未复位内部寄存器初态
  status: gap
  reason: 顶层、slice 与子模块复位范围不一致，完整复位合同缺失。
- id: M-RESET-DFT
  scenario: S-RESET-ASSERT
  checkpoint: CK-RESET-STATE
  outcome: DFT、MBIST、aux_clk 和时钟门控行为
  status: out-of-domain
  reason: 由实现和生产测试流程承接，不属于普通功能正确性目标。
- id: M-RESET-REASSERT
  scenario: S-RESET-REASSERT
  checkpoint: CK-RESET-STATE
  outcome: 运行后再次复位仍使显式异步复位寄存器归初态，首请求正常完成
  status: planned
- id: M-RESET-INPUT
  scenario: S-RESET-REASSERT
  checkpoint: CK-RESET-STATE
  outcome: 复位期间输入约束和首请求最小空闲拍
  status: gap
  reason: 复位期间输入约束与释放后最小空闲拍未确认。
- id: M-RESET-NEW-REQ
  scenario: S-RESET-INFLIGHT
  checkpoint: CK-RESET-INFLIGHT
  outcome: 存在在途事务时复位，释放后新请求在 T_max 内正常完成
  status: planned
- id: M-RESET-INFLIGHT-CANCEL
  scenario: S-RESET-INFLIGHT
  checkpoint: CK-RESET-INFLIGHT
  outcome: 在途 MSHR/D/B/C 事务的取消、保留和旧响应边界
  status: gap
  reason: FC-RESET-INFLIGHT 为 open，取消生效沿与对端协同未确认。
- id: M-RESET-INFLIGHT-CHI
  scenario: S-RESET-INFLIGHT-CHI
  checkpoint: CK-RESET-INFLIGHT
  outcome: 未完成 CHI 事务复位后的对端收敛与旧响应处理
  status: gap
  reason: FC-RESET-INFLIGHT 为 open，需要独立取消合同后构造并核对。
scenarios:
- id: S-L1A-SINGLE
  requirement: FC-L1-A-ACCEPT
  stimulus: 复位释放后，L1/核侧上游在 auto_in_0 与 auto_in_3 的 A 通道以 a_valid=1 提交合法读请求，source 可区分、地址对齐且 opcode/param/size 取推断合法值；a_ready=0
    时保持 auto_in_N_a_valid 与全部 auto_in_N_a_bits_* 不变，直到 posedge clock 采样到 a_valid&&a_ready；不施加复位。
  expected: 每个 A 请求仅在对应 auto_in_N_a_valid&&auto_in_N_a_ready 的上升沿被接受一次；后续同端口 auto_in_N_d_valid&&auto_in_N_d_ready 拍上的 d_bits_source
    等于已接受 source，且不在其他端口出现；未握手请求不产生 D、B、C、E 或 CHI 副作用。
  oracle: 按 auto_in_N 端口与 source 建立的独立请求账本和输入事务表；当前依据 inferred，TileLink 合法编码与保持规则待独立合同。
  completion: 每个已接受请求在场景显式 T_max 内恰有一次匹配 D 握手，结束时未结清账本为 0；超时或无匹配响应保留 FAIL/INCOMPLETE 并记录在途状态。
  status: active
- id: S-L1A-CONCURRENT
  requirement: FC-L1-A-ACCEPT
  stimulus: 复位释放后，4 个 L1 端口 auto_in_0..3 在同一或相邻拍分别以唯一 source 提交合法 A 请求；上游在 auto_in_N_a_ready=0 时保持 valid 与全部 bits，覆盖同拍多端口竞争。
  expected: 每个端口请求独立进入对应 slice，各获得恰一次同端口匹配 D 响应；不出现其他端口 source 的响应、重复响应或跨端口副作用。
  oracle: 4 个独立端口账本和输入身份表，按端口 N 与 source 一一匹配。
  completion: 4 个端口所有已接受请求在 T_max 内结清，结束时未结清数为 0，无跨端口串扰。
  status: active
- id: S-L1A-MULTI-SOURCE
  requirement: FC-L1-A-ACCEPT
  stimulus: 复位释放后在单一 auto_in_N 端口连续提交多个 source 不同、地址可区分的合法 A 请求，中间施加 a_ready=0 停顿，全部字段保持到握手。
  expected: 每个已接受 source 恰对应一次 D 响应，响应 source 集合与已接受集合一一对应，无重复或丢失；响应顺序合同未确认前不假定固定顺序。
  oracle: 按端口和 source 的输入历史账本，只比较集合、唯一性和身份匹配。
  completion: T_max 内所有已接受请求结清；结束时未结清计数为 0，若长期无响应且无背压或门控阻塞则保留 FAIL/INCOMPLETE。
  status: active
- id: S-L1READ-HIT
  requirement: FC-L1-READ-HIT
  stimulus: 先用合法写或 CHI refill 在目标 slice 建立已知缓存行，再由 L1 上游在对应 auto_in_N_a_* 提交同地址、合法 size/对齐的读请求，source 与建立请求区分；L1 接收端保持 auto_in_N_d_ready=1，避免同地址写、驱逐或
    CMO 冲突。
  expected: 在顶层 auto_in_N_d_valid&&auto_in_N_d_ready 拍返回的数据与独立缓存行字节模型按 size 有效字节一致，source 等于请求 source 且位于同端口，干净命中 denied=0、corrupt=0，每请求恰一次完整
    D 交付；同时记录顶层 d_valid 门控状态。
  oracle: 独立缓存行字节模型，由写或 refill 输入历史计算，不读取 DUT DataStorage；opcode/param/echo_isKeyword 及 64 字节行到 256 位 D 的 beat 映射待独立合同。
  completion: 每个命中读的预期 D beat 在 T_max 内全部完成并逐字段比较，结束时无额外响应；门控压低 d_valid 与真实丢失分开记录。
  status: active
- id: S-L1READ-BACKPRESSURE
  requirement: FC-L1-READ-HIT
  stimulus: 读命中请求发出后，L1 接收端在目标端口将 auto_in_N_d_ready 保持 0 若干拍再释放，逐拍记录 d_valid、d_ready 和全部 d_bits_*。
  expected: auto_in_N_d_valid=1&&d_ready=0 期间 d_valid 与全部 d_bits_* 保持稳定且不计完成；d_ready 恢复后同一响应恰经一次握手交付，无丢失或重复。
  oracle: 请求账本加背压期间逐拍稳定性不变量，对照上一拍已采样字段。
  completion: 背压释放后在 T_max 内完成一次匹配 D 握手并结清账本，背压期间任何字段变化保留 FAIL。
  status: active
- id: S-L1WRITE-FULL
  requirement: FC-L1-WRITE
  stimulus: 复位释放后由 L1 上游在 auto_in_N_a_* 以合法写请求提交整行或合法 size 对齐的数据和掩码，a_ready=0 时保持；写完成后在同地址发起读请求，L1 接收端按 valid&&ready 消费 D
    响应。
  expected: 写请求在 T_max 内获得恰一次 D 完成响应且 source 回显；随后读回数据与独立字节模型一致；合法写 denied=0、corrupt=0；无额外响应或旁路副作用。
  oracle: 独立写后内容模型，按请求 size、mask 和旧行内容计算字节，加请求账本；端序和写编码待合同。
  completion: 写完成响应和后续读回响应在 T_max 内各恰一次并完成比较，结束时无未结清写或读。
  status: active
- id: S-L1WRITE-PARTIAL
  requirement: FC-L1-WRITE
  stimulus: 先建立已知缓存行，再由 L1 上游以合法部分写更新起始、中间和末尾字节，mask/be 与 size/对齐合法；随后同地址读回并保持 D 接收端 ready。
  expected: 仅 mask/size 指定的有效字节被更新，未使能字节保持原值；写和读按 source 身份各恰一次结清，无丢失、重复或越界改写。
  oracle: 独立字节掩码模型，按输入 be/mask 与旧行内容计算新行；字节使能和端序合同待确认。
  completion: T_max 内写响应与后续读回均完成并逐字节比较一致，账本归零。
  status: active
- id: S-L1WRITE-EVICT
  requirement: FC-L1-WRITE
  stimulus: 建立并写入某 set 的 dirty 行，随后通过冲突缺失或驱逐流程触发该行写回；L1 接收端按 valid&&ready 消费 D 响应，CHI 对端在链路激活并发放信用后接收 TX 请求和数据。
  expected: 脏行在被驱逐或复用前发出 CHI txreq 与 txdat 写回，写回地址、字节使能和数据与独立脏行模型一致；写回先于新行分配后的后续命中或响应；每个写回 flit 在窗口内出现且一致。
  oracle: 独立脏行和写回模型，由输入写历史与地址映射推导，不读取 DUT 阵列；CHI 字段编码待独立合同。
  completion: 写响应、写回 flit 与后续访问在 T_max 内结清；缺失写回、顺序颠倒或数据不符保留 FAIL。
  status: active
- id: S-L1BCE-PROBE
  requirement: FC-L1-B-C-E
  stimulus: 由合法 A 请求或 CHI snoop 触发需要 B/C/E 的一致性交互；L1 侧在 b_ready 上施加背压，按 valid&&ready 在 C 通道回传数据或释放，在 E 通道以 auto_in_N_e_valid
    与 e_bits_sink 返回确认，E 不施加 ready。
  expected: 触发的 auto_in_N_b_valid&&b_ready 拍地址 bits[7:6] 等于 slice 编号 N，其余地址位与触发地址一致；b_ready=0 时 b_valid 与全部 b_bits_* 稳定；C
    握手与 E valid-only 拍按账本配对到对应 B/D 事务，无无对应事务的 B/C/E。
  oracle: 独立一致性配对账本，按地址 slice 位和事务身份匹配；B/C/E 编码和 E 无 ready 规则未确认前只核对地址位、稳定性和配对计数。
  completion: 每个触发 B 在 T_max 内完成 B 握手及对应 C/E 或后续 D/CHI 动作；超时、未握手前撤销或改值保留 FAIL。
  status: active
- id: S-L1BCE-MULTI
  requirement: FC-L1-B-C-E
  stimulus: 由多个不同地址、不同 slice 位的合法 snoop 或请求并发触发多个 B 探测，分别落入不同 auto_in_N 端口，叠加 b_ready 和 c_ready 背压。
  expected: 每个 snoop 只向地址对应的 N 端口发出 B，且 bits[7:6]=N；多事务并发下 B/C/E 每事务恰一次，无重复、丢弃或串扰。
  oracle: 独立多事务配对账本和地址 slice 位模型；bits[7:6] 与 RX snoop addr[4:3] 的关系待独立地址合同。
  completion: 所有触发事务在 T_max 内完成 B/C/E 结清，结束时未结清数为 0。
  status: active
- id: S-L1ORDER-BP
  requirement: FC-L1-ORDER-BACKPRESSURE
  stimulus: 复位释放后由 L1 上游在同一 auto_in_N 端口连续提交多个 source 可区分的合法请求，L1 接收端周期性拉低 d_ready 若干拍后恢复；不施加复位，逐拍记录 d_valid、d_bits_* 和 d_ready。
  expected: d_valid=1&&d_ready=0 期间 d_valid 与全部 d_bits_* 保持稳定；d_ready 恢复后每请求恰一次 D 响应，无丢失、重复或未请求响应；门控压低 d_valid 不计为丢失，无背压且门控允许时长期不响应保留
    FAIL/INCOMPLETE。
  oracle: 独立请求和响应账本；响应顺序合同确认前只核对集合、唯一性和身份匹配。
  completion: 释放背压后在 T_max 内全部请求结清，结束时未结清数为 0；背压期间字段变化保留 FAIL 并记录拍号。
  status: active
- id: S-L1ORDER-BCE-BP
  requirement: FC-L1-ORDER-BACKPRESSURE
  stimulus: 在 B/C 一致性交互场景中由 L1 接收端施加 b_ready=0 与 c_ready=0 的多拍背压后恢复，同时保持 A/D 请求账本并记录每个上升沿。
  expected: b_valid/c_valid 在未握手前不撤销、不改值；背压恢复后 B/C 握手数按账本结清，无丢失或重复。
  oracle: 独立 B/C 事务账本加逐拍稳定性不变量。
  completion: 恢复后 T_max 内全部 B/C 与关联 A/D 事务结清，结束时账本归零。
  status: active
- id: S-DIR-LOOKUP
  requirement: FC-DIR-LOOKUP
  stimulus: 复位释放后对 4 个 slice 分别以可区分 tag[29:0] 与 set[9:0] 的地址发起读写请求：对已建立行发命中访问，对未建立地址发缺失访问，覆盖不同 set 与同 set 不同 tag。
  expected: 命中访问返回与独立行模型一致的数据；缺失访问产生指向正确地址的 CHI txreq 并在 refill 后返回一致数据；不同 tag 不误命中，不同 set 不互相覆盖，结束时无未结清请求。
  oracle: 独立缓存几何和目录模型，按输入地址预测命中/缺失，不读取 DUT Directory；几何、tag/set 位域当前为 inferred。
  completion: 每请求在 T_max 内得到命中响应或缺失完成，预期命中/缺失分类与模型一致；内部 meta 不可区分部分保留 gap。
  status: active
- id: S-DIR-BOUNDARY
  requirement: FC-DIR-LOOKUP
  stimulus: 在合法地址范围内选取边界 tag/set 的全 0、全 1 和最高/最低有效位组合，以及同 set 不同 tag 发起访问，覆盖边界冲突与不冲突两类。
  expected: 边界 tag/set 不产生别名或误命中；同 set 不同 tag 独立可区分，不错误覆盖。
  oracle: 独立地址位域模型，按 tag/set 拆分预测别名和冲突；几何合同未确认部分保留 gap。
  completion: T_max 内全部边界访问结清并与模型一致，结束时无未结清请求。
  status: active
- id: S-DIRMETA-EVICT
  requirement: FC-DIR-META-UPDATE
  stimulus: 建立已知 clean 与 dirty 行后触发 refill、evict 和 release 事件序列，使目录状态更新并复用 victim 路；随后访问旧 tag 与新 tag，记录后续 B/C/D 和 CHI 可观察后果。
  expected: 被更新或驱逐的旧 tag 不再命中，新状态响应符合独立模型；dirty 行写回先于复用该路且写回内容一致；不破坏未涉及行。
  oracle: 独立目录和行状态模型，由输入事件历史推导，不读取内部 meta；不可从顶层区分的 meta 转移保留 gap。
  completion: 每个更新事件在 T_max 内产生可观察后续行为并与模型一致，结束时账本归零。
  status: active
- id: S-DIRMETA-SAME-CYCLE
  requirement: FC-DIR-META-UPDATE
  stimulus: 规划在同拍对同一 set/slice 触发多个 meta 写事件及多 slice 并发更新，并要求指定同拍优先级；由于冲突规则未确认，合法前态尚未定义。
  expected: 待独立目录 meta 和冲突合同确认同拍读写顺序与裁决结果后定义 expected，当前不填写运行结论。
  oracle: 尚无独立依据；内部 meta 无顶层端口，不能读取 DUT 内部状态作为 expected。
  completion: 取得独立合同后构造合法同拍冲突前态并逐拍核对；在此之前保持 deferred。
  status: deferred
  reason: 同拍 meta 读写优先级和冲突裁决未确认，无法构造有依据的合法冲突前态。
- id: S-DATA-PARTIAL
  requirement: FC-DATA-ARRAY
  stimulus: 建立已知 512 位行后，以不同 be 模式执行合法部分写并读回，覆盖单字节、首末字节、跨 32 字节拍和连续写后读，L1 接收端正常消费 D 响应。
  expected: 按 be 指定的字节被更新，未使能字节保持；单字节和边界 be 精确生效且不越界改写相邻字节；每次写与读按身份结清。
  oracle: 独立字节使能模型，按输入 be 与旧行计算新行，不读取 DUT 阵列。
  completion: 每次部分写在 T_max 内完成响应并读回逐字节一致，结束时无未结清写或读。
  status: active
- id: S-DATA-REFILL
  requirement: FC-DATA-ARRAY
  stimulus: 对缺失地址发起读，CHI 对端在链路激活和信用允许下返回两拍 256 位 RX dat，两拍数据与 be 可区分；随后对同地址读回整行。
  expected: 两拍 256 位数据按序组装为 512 位行，读回逐字节与独立模型一致；CHI data 的 be/data 字段和拍序不交换。
  oracle: 独立 512 位组装模型，由对端 refill 输入历史推导；拍序、字节位置及 dataCheck/poison 语义待合同。
  completion: refill 与后续读回在 T_max 内完成并逐字节比较，结束时账本归零；poison 语义无依据时单列 gap。
  status: active
- id: S-REPLACE-FILL
  requirement: FC-REPLACE
  stimulus: 在合法配置下将某 set 的 8 路填满可区分 tag 的行，至少包含一个 dirty 行和一个 clean 行，再发起第 9 个冲突地址的缺失分配触发替换。
  expected: 冲突分配在 T_max 内完成替换并给出可观察驱逐、写回和后续命中；dirty victim 在复用该路前完成写回且内容一致，clean victim 不产生多余写回；新行命中正确，被驱逐旧 tag 不再命中，保留行数据不破坏。
  oracle: 独立替换和脏行模型；victim 精确策略未确认时只判写回顺序、无丢失和保留数据正确。
  completion: 冲突分配与后续访问在 T_max 内结清，结束时账本归零；victim 精确策略保留 gap。
  status: active
- id: S-REPLACE-HISTORY
  requirement: FC-REPLACE
  stimulus: 构造两组仅访问和替换历史不同的合法请求序列，具有相同初始 8 路填充，随后施加不同访问模式，再触发第 9 路冲突分配，比较被驱逐结果与保留行读回。
  expected: 不同历史替换后所有保留行读回正确、不丢数据；victim 选择是否随历史区分按独立策略合同判定，当前无合同部分保留 gap。
  oracle: 独立行内容模型只覆盖保留数据正确性；victim 策略模型缺失。
  completion: T_max 内两次替换均完成、保留行数据逐字节一致；victim 策略正确性保持 gap。
  status: active
- id: S-MISS-SAME-LINE
  requirement: FC-MISS-TRACK
  stimulus: 对同一缓存行地址从同端口和不同端口并发发起多个 source 可区分的缺失请求，CHI 对端返回一次或多次合法 rsp/dat refill；记录每请求、每 CHI 响应和最终 D 响应身份。
  expected: 同一行并发请求各恰一次 D 响应，合并不得导致重复或丢失；响应 source 与请求身份匹配并回到对应端口。
  oracle: 独立请求账本，按 source 与地址核对；同源合并条件未确认前只核对每请求恰一次与身份匹配。
  completion: 所有并发请求在 T_max 内完成并逐身份结清，结束时未结清数为 0；合并规则保留 gap。
  status: active
- id: S-MISS-DIFF-LINE
  requirement: FC-MISS-TRACK
  stimulus: 对不同缓存行地址并发发起多个缺失请求，覆盖同端口和跨端口、MSHR 未满与接近满；CHI 对端以可区分延迟和乱序返回 rsp/dat，记录 CHI txreq、RX 与 D 响应。
  expected: 每行缺失各发出对应 CHI txreq，地址与请求一致且不重复、不丢失；乱序 CHI 响应只匹配其请求行和身份，无跨行串扰；MSHR 满时按背压处理且已接受请求最终完成。
  oracle: 独立 MSHR 和事务模型，由输入请求历史与对端响应构造预期；容量、合并、retry 和 txnID 编码未确认部分保留 gap。
  completion: 所有并发请求在 T_max 内完成并逐身份结清；MSHR 满时不得接受导致丢失的请求。
  status: active
- id: S-MISS-RETRY
  requirement: FC-MISS-TRACK
  stimulus: 规划向 CHI 对端注入合法 retry/rsp 变体以触发重发；retry 合法条件、重发次数和重放顺序未确认，合法前态尚未定义。
  expected: 待独立 CHI retry 合同确认后定义重发后重新发出且不重复交付的预期，当前不填写运行结论。
  oracle: 尚无独立依据；retry 条件和重发语义未确认。
  completion: 取得 CHI retry 合同后构造合法重试前态并核对；在此之前保持 deferred。
  status: deferred
  reason: CHI retry 合法性、重发语义与次数未确认，无法构造有依据的合法重试前态与终态判据。
- id: S-PIPE-CONCURRENT
  requirement: FC-PIPE-COMPLETION
  stimulus: 在多端口和多 slice 持续并发提交有限批合法请求，期间周期性施加 D 通道背压，CHI 对端按推断规则持续返回响应与信用；随后释放背压并停止输入，不施加复位。
  expected: 停止输入并释放背压后有限窗口内未完成请求计数归零；已接受集合等于已响应集合，无丢失、重复或未请求响应；旁路 hint/error 无异常；信用充足且背压释放后长期无响应保留 FAIL/INCOMPLETE。
  oracle: 全程输入和响应账本，按端口、source 和地址身份对账，不依赖内部计数。
  completion: 所有已接受请求在场景显式 T_max 内完成并比较，结束时未结清数为 0；有界拍数合同上界保留 gap。
  status: active
- id: S-CHI-INIT
  requirement: FC-CHI-LINK-INIT
  stimulus: 复位释放后，CHI 对端驱动 io_lcreditCHI_rx_linkactivereq、io_lcreditCHI_tx_linkactiveack、io_lcreditCHI_syscoack 与 io_lcreditCHI_rxsactive，io_nodeID
    设为合法节点号；DUT 输出 tx_linkactivereq、rx_linkactiveack、syscoreq 与 txsactive，逐拍采样各握手与 TX flitv。
  expected: 链路按推断状态机逐步激活，不丢失或提前推进；链路未激活时 io_lcreditCHI_tx_{req,rsp,dat}_flitv 保持 0；激活后 TX flit 的 srcID 使用 io_nodeID；txsactive/rxsactive
    终态符合推断顺序，握手在 T_max 内不卡死。
  oracle: 独立 CHI 链路状态机和激活门控不变量；精确拍序、复位初态和超时合同未确认。
  completion: T_max 内到达预期链路终态，握手卡死或 txsactive 提前/不置起保留 FAIL 并记录波形。
  status: active
- id: S-CHI-INIT-DELAY
  requirement: FC-CHI-LINK-INIT
  stimulus: 在 S-CHI-INIT 的合法对端序列上，将 tx_linkactiveack、syscoack、rx_linkactivereq 或 rxsactive 延迟若干拍；延迟期间制造待发 TX 请求，随后完成握手并观察
    TX flitv。
  expected: 对端延迟期间保持未激活门控，不提前发送 TX flit；链路激活后才允许 flitv；最终链路状态在 T_max 内达到预期，握手卡死保留 FAIL。
  oracle: 独立激活门控不变量和链路状态机；精确状态拍序待合同确认。
  completion: 延迟场景在 T_max 内达到预期终态或明确卡死 FAIL，结束时无未结清链路握手。
  status: active
- id: S-CHI-TX-MULTI
  requirement: FC-CHI-TX-ARB
  stimulus: 链路激活且对应 TX 信用可用时，使多个源同时产生 TX 请求：4 个 slice、MMIOBridge 和 Prefetcher stash 的 req，4 个 slice 的 rsp，以及 4 个 slice 和 MMIOBridge
    的 dat；各源地址、opcode 和 payload 可区分，对端周期性控制 tx lcrdv。
  expected: 每个通道每拍至多一个 flitv，flit 对应真实待发源且字段完整；各源请求在 T_max 内发出，无丢失、重复或凭空产生；信用不足时不发；长期有 valid 且信用可用却无 flitv 保留 FAIL/INCOMPLETE。
  oracle: 独立仲裁和编码模型，按真实待发源身份匹配每个 flit；txnID 重拼、仲裁公平性和允许顺序待独立 CHI 合同。
  completion: 所有产生的 TX 请求在 T_max 内发出并逐笔结清，结束时待发账本归零；txnID 和公平性缺口单列。
  status: active
- id: S-CHI-TX-CREDIT
  requirement: FC-CHI-TX-ARB
  stimulus: 链路激活后，对端 tx_{req,rsp,dat}_lcrdv 时开时关，从 0 累积、突然关闭再恢复；同时产生对应通道 TX 请求和数据，观察 flitv、flitpend、flit 与 lcrdv。
  expected: 对应通道信用为 0 时 flitv=0；lcrdv 累积后恢复发送且有限消费，不出现无信用发送；flitpend 复位后首个非复位拍置 1 并保持，不作为进度或完成；rsp 与 dat 通道各自无丢失、重复。
  oracle: 独立信用门控不变量和各通道待发账本；信用初值、发放/消费顺序和溢出语义为 open。
  completion: 关闭和恢复后所有待发 flit 在 T_max 内结清；信用语义未确认部分保留 gap。
  status: active
- id: S-CHI-RX-TARGETS
  requirement: FC-CHI-RX-ROUTE
  stimulus: CHI 对端在接收信用允许下发送指向不同目标的 rsp、dat、snp flit：rsp/dat 的 txnID[10:9] 分别指向 4 个 slice，bit11 指向 MMIO，bit8 指向 stash；snp
    用 addr[4:3] 选 4 个 slice；payload 可区分。
  expected: rsp/dat 仅影响 txnID[10:9] 选中的 slice；snp 仅按 addr[4:3] 选中的 slice 产生对应 B 行为；MMIO bit11 只进入 MMIOBridge，stash bit8 只进入
    Prefetcher 路径；rx_*_lcrdv 不超发，结束无未消费 flit。
  oracle: 独立解包和路由模型，按输入 flit 的 txnID 与地址预测目标和副作用；CHI 字段编码与 txnID 保留值待独立合同。
  completion: 每个注入 flit 在 T_max 内产生预期目标的可观察后果或被合法背压，结束时未消费数为 0；非法目标编码保留 gap。
  status: active
- id: S-CHI-RX-CONCURRENT
  requirement: FC-CHI-RX-ROUTE
  stimulus: 对端并发发送多个不同目标的 rsp、dat、snp flit，同时控制接收信用使 inflight 归零后再发放恢复；记录 rx flitv、flit、lcrdv 与后续 D、MMIO、B 行为。
  expected: 多目标并发 flit 各自到达正确目标，无串扰或丢失；接收信用为 0 时不消费 flit，信用发放后按允许顺序接收并结清；rx lcrdv 不超发。
  oracle: 独立路由账本和信用门控不变量。
  completion: 所有注入 flit 在 T_max 内被消费或正确背压，结束未消费为 0。
  status: active
- id: S-CHI-CREDIT-TX
  requirement: FC-CHI-CREDIT
  stimulus: 链路激活后，对端 tx lcrdv 从 0 开始累积到 0、1 和大计数边界，配合 TX 请求消耗；逐拍观察 tx flitv、lcrdv、flitpend 与 flit。
  expected: TX 信用为 0 时不发 flit，lcrdv 累积后有限消费且不出现无信用发送；flitv 仅在有效信用与待发请求同时成立时置起。
  oracle: 独立信用门控不变量；信用初值、发放时机和溢出/下溢语义为 open（FC-CHI-CREDIT）。
  completion: 当前仅核对可判定门控不变量并记录行为；取得独立 CHI 信用合同后补逐拍语义比较。
  status: active
- id: S-CHI-CREDIT-RX
  requirement: FC-CHI-CREDIT
  stimulus: 链路激活后，对端按 RX 信用发送 rsp、dat、snp flit，观察 rx lcrdv、接收允许和恢复；覆盖复位后初值、inflight 归零与连续接收边界。
  expected: RX 仅在已发放未消费信用允许时接收 flit；rx lcrdv 发放不超过对端可接收能力；不出现无信用消费或超发。
  oracle: 独立信用门控不变量；RX 信用初值（当前 RTL 为 4）、发放时机和溢出保护语义为 open。
  completion: 当前仅核对门控不变量并记录行为；取得独立 CHI 信用合同后补逐拍语义比较。
  status: active
- id: S-MMIO-REQ-CONVERT
  requirement: FC-MMIO-REQ
  stimulus: 复位释放后，核侧生产者在 auto_mmioBridge_mmio_in_a_* 以 a_valid=1 提交合法 MMIO 或非缓存请求，覆盖 opcode、param、size、source[4:0]、address[47:0]、mask[7:0]、data[63:0]；a_ready=0
    时保持字段，CHI 链路激活并发放 TX 信用。
  expected: 每个被接受 MMIO A 请求恰产生一个对应 CHI txreq，不丢失、不重复；CHI 请求地址、size、mask、data 与输入字段映射一致；txnID bit11=1 路由位正确；a_ready=0 期间不提前发出
    CHI 请求。
  oracle: 独立 MMIO 桥字段映射模型和 TX 待发账本；地址域、opcode 和 txnID 映射合同未确认部分保留 gap。
  completion: 每个 MMIO 请求在 T_max 内被接受并产生对应 CHI 请求，结束时无未发请求。
  status: active
- id: S-MMIO-REQ-MULTI
  requirement: FC-MMIO-REQ
  stimulus: 连续或并发提交多个 source[4:0] 可区分的 MMIO 请求，叠加 auto_mmioBridge_mmio_in_a_ready 背压与 TX 信用节流后再恢复。
  expected: 各请求按 source 账本各一次转换为 CHI 请求，背压不丢、不串扰、不重复；恢复后全部结清。
  oracle: 独立 MMIO source 账本和字段映射模型。
  completion: T_max 内所有已接受 MMIO 请求发出并结清，结束时待发和待响应账本均为 0。
  status: active
- id: S-MMIO-RESP-NORMAL
  requirement: FC-MMIO-RESP
  stimulus: 对已发出的 MMIO CHI 请求，由 CHI 对端在信用允许下返回合法 rsp/dat，txnID bit11=1，data 和 size 可区分；核侧先将 auto_mmioBridge_mmio_in_d_ready
    拉低若干拍再释放。
  expected: 每个 MMIO 请求恰一个 D 响应；d_bits_source 回显请求 source；D data 与 CHI 返回数据按 size 和字节使能一致；d_ready=0 期间 d_valid 与全部 d_bits_*
    稳定，恢复后无丢失或重复。
  oracle: 独立 MMIO 响应模型，按请求 source 与 CHI 返回数据推导；D 编码和 denied/corrupt 映射合同未确认部分保留 gap。
  completion: 每请求在 T_max 内完成 D 握手并逐字段比较，结束时账本结清。
  status: active
- id: S-MMIO-RESP-DENIED
  requirement: FC-MMIO-RESP
  stimulus: 对已发出的 MMIO CHI 请求，由对端返回带 denied 或 corrupt 变体的合法 rsp/dat，txnID bit11=1；观察 auto_mmioBridge_mmio_in_d_* 握手拍和 source。
  expected: denied/corrupt 变体仍在 T_max 内产生 D 响应且 source 匹配、不悬挂；传播后的具体 denied/corrupt 值与错误码映射待独立合同确认。
  oracle: 当前只有不悬挂、身份匹配和背压稳定不变量；denied/corrupt 传播语义为 gap。
  completion: T_max 内每个变体均产生匹配 D 响应；传播映射确认后再补精确比较。
  status: active
- id: S-PFTRAIN-ENABLE
  requirement: FC-PF-TRAIN
  stimulus: 通过 io_pfCtrlFromCore_* 配置预取使能，产生不同 tag/set、hit/miss、prefetched、reqsource 和 evict 的合法访问或 refill 序列，经内部训练路径送入 Prefetcher；观察后续
    CHI 预取请求、io_l2_hint_* 和 io_l2_fdbk_pf_ctrl_*Degree。
  expected: 训练后出现与访问序列相关的可观察后果，或明确合法无预取；预取地址合法且不覆盖、不破坏已缓存有效需求数据；需求请求响应保持正确。
  oracle: 独立预取因果和不变量模型，由输入访问历史推导；训练字段语义与算法策略为 open。
  completion: 每个训练序列在 T_max 内产生可观察后果或明确无预取，结束时需求账本归零；内部不可区分部分保留 gap。
  status: active
- id: S-PFTRAIN-DISABLE
  requirement: FC-PF-TRAIN
  stimulus: 通过 io_pfCtrlFromCore_* 禁用预取后，产生与 S-PFTRAIN-ENABLE 相同的访问或 refill 训练序列，并观察后续 CHI 预取请求、hint 和 degree。
  expected: 预取禁用窗口内不产生新的预取请求或 CHI 预取 flit；禁用和使能切换的生效拍待合同确认；需求请求仍正确结清。
  oracle: 门控不变量和需求请求账本；配置生效拍为 gap。
  completion: 禁用窗口内 T_max 不出现新预取请求，需求请求正常结清；使能恢复后的行为单独记录。
  status: active
- id: S-PFREQ-GEN
  requirement: FC-PF-REQ
  stimulus: 使能预取并构造训练或外部接收输入，使 Prefetcher 产生预取请求送入对应 slice；CHI 链路激活并发放信用，观察 CHI 请求、命中变化、hint 和 degree。
  expected: 预取请求地址与训练或接收地址对应且合法，不越界，不破坏需求数据；预取请求最终有响应或合法终止；T_max 内可在 CHI 请求或 hint 上观察到预取后果。
  oracle: 独立预取性质模型，覆盖因果、合法地址和不破坏需求数据；延迟语义与算法策略为 open。
  completion: 预取在 T_max 内产生可观察后果或明确终止，需求账本归零；算法和延迟部分保留 gap。
  status: active
- id: S-PFREQ-QUIET
  requirement: FC-PF-REQ
  stimulus: 预取禁用且不注入训练或外部接收，保持合法需求请求与空闲若干拍，逐拍观察 CHI TX、hint 和 degree。
  expected: 无训练且预取禁用时不产生预取请求或 CHI 预取 flit；需求请求响应不受影响。
  oracle: 门控和无自发预取不变量。
  completion: 观察窗口 T_max 内无预取副作用且需求请求正常结清。
  status: active
- id: S-PFHINT-RR-G0
  requirement: FC-PF-HINT
  stimulus: 复位后配置使组 0 的 slice 0 与 slice 2 在同拍产生有效且 hasData 的 D-cache hint，sourceId 与 isKeyword 可区分；在 out_ready_REG 允许 fire
    的拍观察 io_l2_hint_0_valid、bits_sourceId 和 bits_isKeyword，并持续多轮双源争用。
  expected: 按当前 RTL 轮询模型，组 0 复位后首次允许 fire 时选择 slice 2，随后在持续双源争用下依次选择 slice 0、slice 2、slice 0；每次 payload 来自被选 slice，且连续 fire
    至少间隔一拍。该顺序为 inferred，不是独立 L1 hint 合同。
  oracle: 独立 RR 仲裁状态模型，按 lastGrant 复位值和 enabled slice 0/2 计算期望；L1 hint 消费合同仍为 open。
  completion: 竞争窗口内每次 fire 的胜者、载荷和间隔与 RR 模型一致，无丢失、重复或错误来源；结束时无待发 hint 残留。
  status: active
- id: S-PFHINT-RR-G1
  requirement: FC-PF-HINT
  stimulus: 复位后配置使组 1 的 slice 1 与 slice 3 在同拍产生有效且 hasData 的 D-cache hint，payload 可区分；观察 io_l2_hint_1_valid、bits_sourceId
    和 bits_isKeyword，并同时保持组 0 活动以检查组隔离。
  expected: 按当前 RTL 轮询模型，组 1 复位后首次允许 fire 时选择 slice 1，随后在持续双源争用下依次选择 slice 3、slice 1、slice 3；hint_0 与 hint_1 互不串扰。该顺序为 inferred。
  oracle: 独立 RR 仲裁状态模型和组隔离不变量；独立 L1 hint 合同缺失。
  completion: 竞争窗口内胜者、载荷和组隔离与模型一致，无丢失或重复。
  status: active
- id: S-PFHINT-CONTENTION
  requirement: FC-PF-HINT
  stimulus: 组 0 和组 1 内各让两个 enabled slice 连续多拍同时产生有效 hint，覆盖 out_ready_REG 阻断拍和允许 fire 拍交替；逐拍记录两个 hint 口的 valid、sourceId 与
    isKeyword。
  expected: 每个 hint 口连续两次 fire 至少间隔一拍；阻断拍不丢 hint，允许 fire 时按组内 RR 顺序选择当前有效源并携带其载荷；两个组独立推进，不出现跨组串扰。
  oracle: 独立 hint RR 仲裁和 out_ready_REG 间隔模型；hasData/isDcache 裁剪和 L1 消费语义仍为 gap。
  completion: 连续争用窗口 T_max 内每次 fire 与模型一致，无连续两拍 fire、无丢失、无重复。
  status: active
- id: S-PFHINT-RECOVERY
  requirement: FC-PF-HINT
  stimulus: 胜者 slice 先在双源竞争中 fire 后撤销，败者 slice 保持有效若干拍；另测单 slice 单独有效以及非 D-cache 路径活动，逐拍观察 io_l2_hint_0/1_valid 与 payload。
  expected: 胜者撤销后败者获得服务且 payload 为败者字段；单 slice 有效时正常 fire；非 D-cache 路径不进入 hint 仲裁；io_l2_hint_valid 为单拍脉冲，无错误来源或重复。
  oracle: 独立 RR 恢复、过滤和脉冲模型；顶层不导出 hasData/isDcache，过滤语义与 L1 消费合同保留 gap。
  completion: 恢复和单源在 T_max 内观察到预期 fire 与载荷，结束时无待发 hint；不可区分过滤语义保留 gap。
  status: active
- id: S-PFCTRL-TOGGLE
  requirement: FC-PF-CTRL
  stimulus: 通过 io_pfCtrlFromCore_l2_pf_master_en、pf_recv_en、pbop_en、vbop_en、cdp_en 和 pf_delay_latency[9:0] 逐项改变配置，每项单独变化，并施加合法访问训练或预取输入；观察
    io_l2_fdbk_pf_ctrl_*Degree 与后续预取行为。
  expected: 禁用某项时对应路径不产生新预取，重新使能后行为受控且不破坏需求请求；控制端口无 ready/valid 握手；配置生效拍、寄存器语义和 degree 定义待确认。
  oracle: 当前仅有门控和不破坏需求不变量；配置寄存器与 degree 语义为 open（FC-PF-CTRL）。
  completion: 逐项变化后 T_max 内验证门控和不破坏性质；配置语义与 degree 值保留 gap。
  status: active
- id: S-PFRECV-L2
  requirement: FC-PF-RECV
  stimulus: 在 auto_pf_recv_in_addr[63:0]、auto_pf_recv_in_pf_source[4:0] 和 auto_pf_recv_in_addr_valid 上驱动合法接收事件，覆盖使能/禁用、不同
    tag/set 地址和 source；观察后续预取请求、hint、degree 与需求数据完整性。
  expected: 普通接收将 addr[47:16] 映射为 tag、addr[15:6] 映射为 set 并透传 pfSource；接收使能关闭时不产生新预取；无训练和使能门控下无自发预取；顶层无接收 ready。
  oracle: 独立地址映射模型和门控不变量；接收使能延迟、重复 valid、背压和地址域语义为 open。
  completion: 每个接收事件在 T_max 内产生可观察后果或被门控拒绝，结束时需求账本归零；无 ready 语义保留 gap。
  status: active
- id: S-PFRECV-L3
  requirement: FC-PF-RECV
  stimulus: 在 auto_l3_pf_recv_in_addr[63:0]、auto_l3_pf_recv_in_addr_valid 和 auto_l3_pf_recv_in_pf_en 上驱动合法 L3 接收事件，覆盖不同地址和使能/禁用；同时保持需求请求流，观察
    CHI、hint、degree 和需求响应。
  expected: L3 接收不破坏需求请求与已缓存有效数据；L3 输入只走 StashPrefetcher 路径（当前 RTL 推断），不产生需求响应副作用；无顶层 ready。
  oracle: 当前只验证不破坏需求和路径不串扰不变量；L3 地址域与 stash 目标语义为 open。
  completion: T_max 内需求请求正确结清且无非法副作用；L3 语义部分保留 gap。
  status: active
- id: S-PFRECV-GATE
  requirement: FC-PF-RECV
  stimulus: 在 auto_pf_recv_in 与 auto_l3_pf_recv_in 上驱动 addr_valid=0 的无效事件，以及使能关闭时的有效地址事件，观察后续 CHI、hint、degree 和需求响应。
  expected: addr_valid=0 时不产生接收后果；使能关闭时门控拒绝，不产生新预取；顶层没有接收 ready，不虚构握手。
  oracle: 门控和无效输入不变量；非法或越界地址处置为 gap。
  completion: 观察窗口 T_max 内无接收副作用；非法地址域处置保留 gap。
  status: active
- id: S-TLB-REQ-SINGLE
  requirement: FC-TLB-REQ
  stimulus: 触发 Prefetcher 的 TLB 翻译请求（vbop 或 cdp 路径），在 io_l2_tlb_req_resp_valid 上返回合法 paddr_0[47:0]、pbmt[1:0]、miss、excp_0_gpf_ld/pf_ld/af_ld、pmp_resp_ld/mmio；同时驱动
    vbop 与 cdp 路径观察 io_l2_tlb_req_req_valid、vaddr[49:0] 与 isPrefetch。
  expected: io_l2_tlb_req_req_valid 拍的 vaddr/isPrefetch 与触发路径一致，vbop 路径 isPrefetch=1；vbop 与 cdp 同拍请求时按当前推断的 vbop 优先；触发路径在
    T_max 内发出请求或有可观察后续后果。
  oracle: 独立 TLB 请求字段和优先级模型；请求-响应配对、在途数量、无 ready 保持和 paddr 对齐为 open。
  completion: T_max 内观察到请求与后续使用 paddr 的可观察后果；配对/对齐部分保留 gap。
  status: active
- id: S-TLB-REQ-MISS
  requirement: FC-TLB-REQ
  stimulus: 规划向 TLB 返回 miss 响应并观察重发、异常或终止路径；miss 响应语义和在途配对合同未确认，合法前态尚未定义。
  expected: 待独立 TLB miss 合同确认后定义重发、异常或终止预期，当前不填写运行结论。
  oracle: 尚无独立依据；FC-TLB-REQ 为 open。
  completion: 取得 TLB 合同后构造 miss 响应并核对；在此之前保持 deferred。
  status: deferred
  reason: TLB miss 响应语义、重发/终止与在途配对未确认。
- id: S-TLB-ATTR-VARIANTS
  requirement: FC-TLB-ATTR
  stimulus: 分别对 TLB 请求返回 miss、excp_0_gpf_ld/pf_ld/af_ld、pmp_resp_ld/mmio 与 pbmt[1:0] 变体，观察 auto_in_N_d_*、auto_mmioBridge_mmio_in_d_*、io_error_valid/io_error_address
    与 CHI TX 是否发出及目标属性。
  expected: 各属性变体在 T_max 内产生可观察差异，异常不静默丢失；到 denied、corrupt、error、MMIO 的精确映射和优先级待确认。
  oracle: 当前仅验证可观察、不静默丢失不变量；属性映射和优先级为 gap（FC-TLB-ATTR open）。
  completion: T_max 内记录每个变体的可观察结果；映射合同确认后再判正确性。
  status: active
- id: S-STAT-ERR-SINGLE
  requirement: FC-STATUS-ERROR
  stimulus: 在单个 slice 触发一个错误事件，记录触发地址与时刻；错误来源和合法触发方式待确认，观察 io_error_valid 与 io_error_address[45:0]。
  expected: 单错上报 io_error_valid=1 且 io_error_address bits[7:6]=slice 编号 N，其余位与触发地址对应；非错误拍 io_error_valid=0，无额外错误事件。
  oracle: 独立错误地址重拼和仲裁模型；错误来源与合法触发方式为 gap。
  completion: 错误事件在 T_max 内被上报且地址/有效拍与模型一致；触发方式缺依据时保留不确定。
  status: active
- id: S-STAT-ERR-MULTI
  requirement: FC-STATUS-ERROR
  stimulus: 在多个 slice 同拍产生错误事件，记录各触发地址与时刻，观察多拍 io_error_valid 与 io_error_address 上报顺序；顶层没有合法 ECC/data-error 注入入口，合法多错前态未定义。
  expected: 同拍多错按推断固定优先级 Slice0>Slice1>Slice2>Slice3 上报；每个错误事件在 T_max 内被上报并逐拍结清，无漏报或重复；合法前态和优先级合同确认前不判正确性。
  oracle: 独立固定优先级错误仲裁模型（OP-ERR-ARB，推断）；多错合法触发前态为 gap。
  completion: T_max 内所有错误事件上报且优先级/地址与模型一致；合法触发前态缺依据时保持 deferred。
  status: deferred
  reason: 顶层无合法 ECC/data-error 注入入口，MBIST 固定接 0，无法构造合法多错同拍前态。
- id: S-STAT-MISS-CAUSE
  requirement: FC-STATUS-MISS
  stimulus: 触发命中与非命中访问，覆盖单 slice 与多 slice 同拍缺失；记录 A 握手、D 响应和 CHI 请求以建立因果，逐 posedge 采样 io_l2Miss。
  expected: 命中访问不产生 io_l2Miss；缺失事件后 io_l2Miss 按顶层寄存一拍关系置起；多 slice 同拍缺失时 io_l2Miss 仍为单比特 OR。
  oracle: 独立缺失模型，覆盖寄存 OR 关系和命中/缺失因果；精确缺失定义与持续拍数为 gap。
  completion: 每个缺失/非缺失事件在 T_max 内与模型一致；超时、漏报或误报保留 FAIL。
  status: active
- id: S-STAT-PERF-MAP
  requirement: FC-STATUS-PERF
  stimulus: 在 4 个 slice 上分别产生已知会触发计数的合法访问、缺失或预取事件，逐 posedge 采样 io_perf_1..68_value，覆盖已实例化编号与缺失端口编号，并记录静默窗口。
  expected: slice 到全局 perf 编号映射与 Slice 两级、顶层两级寄存关系符合推断映射；无对应事件时计数不增；perf 3/20/37/54 无端口不可观察；各 perf 事件定义与计数窗口待确认。
  oracle: 推断寄存/映射关系和无事件不增不变量；事件定义和计数语义为 gap（OP-STATUS-PERF）。
  completion: T_max 内核对映射和无事件不增；取得独立 perf 定义后逐编号比较。
  status: active
- id: S-STAT-PERF-WRAP
  requirement: FC-STATUS-PERF
  stimulus: 规划对某个已实例化 perf 计数器产生足够多合法事件以到达 6 位计数器边界并观察回绕或饱和；事件定义和合法大量事件方式未确认。
  expected: 待独立 perf 计数规则确认回绕或饱和行为后定义最终预期，当前不填写运行结论。
  oracle: 尚无独立依据（OP-STATUS-PERF；事件定义与回绕规则未确认）。
  completion: 取得独立 perf 合同后构造合法边界事件序列并核对；在此之前保持 deferred。
  status: deferred
  reason: 6 位计数回绕/饱和规则与事件定义未确认，且需合法大量事件达到边界。
- id: S-RESET-ASSERT
  requirement: FC-RESET-STATE
  stimulus: 在功能时钟不同相位断言异步高有效 reset，保持若干拍后释放；复位期间输入按待确认约束保持，释放后立即发起首个合法请求；逐拍采样全部顶层输出、显式异步复位寄存器和首个请求结果。
  expected: 有异步复位的寄存器对应输出进入确定初态，包括 Hint ready 相关状态和 slice error valid 等当前 RTL 显式复位项；未列异步复位的 io_l2Miss、perf 等寄存器不得推断归零；释放后首个合法请求在
    T_max 内得到正确响应，不残留复位前已完成事务的额外副作用。
  oracle: 独立复位期望仅覆盖当前 RTL 显式异步复位寄存器清单；完整复位范围、输入约束和未复位寄存器初态为 gap（OP-RESET）。
  completion: 复位期间与释放后观察窗口内可定义输出符合期望，首请求正常完成；不可定义初态列残余 gap。
  status: active
- id: S-RESET-REASSERT
  requirement: FC-RESET-STATE
  stimulus: 正常操作若干拍后再次断言异步高有效 reset 并释放，随后发起合法请求；覆盖已运行状态下的再次复位，逐拍记录复位前后输出与首请求。
  expected: 再次复位后显式异步复位寄存器再次进入确定初态，释放后首个合法请求在 T_max 内完成；复位期间输入约束和首请求最小间隔待确认。
  oracle: 独立显式复位寄存器期望；输入约束和最小空闲拍为 gap。
  completion: T_max 内首请求完成且可定义输出符合期望；输入时序部分保留 gap。
  status: active
- id: S-RESET-INFLIGHT
  requirement: FC-RESET-INFLIGHT
  stimulus: 在存在在途 MSHR 缺失、未握手 D/B/C 响应等事务时断言异步高有效 reset 并保持/释放；记录复位前后每拍可观察输出，并在释放后发起新的合法请求。
  expected: 释放后新发起的合法请求在 T_max 内完成、响应与独立模型一致；在途事务的取消语义、丢弃或保留范围与对端协同待确认，当前不判旧事务终态正确。
  oracle: 独立模型仅覆盖复位后新请求；在途取消和对端协同为 gap（FC-RESET-INFLIGHT open）。
  completion: 复位后新请求在 T_max 内结清；在途取消和协同部分保留 gap，不得算作通过。
  status: active
- id: S-RESET-INFLIGHT-CHI
  requirement: FC-RESET-INFLIGHT
  stimulus: 规划在存在未完成 CHI 事务（已发 txreq 等待 rsp/dat 或未发完 txdat）时复位，并与 CHI 对端协同收敛；对端协同和取消合同未确认，合法前态未定义。
  expected: 待独立复位取消和对端协同合同确认后定义旧事务废弃、对端收敛及释放后旧响应约束，当前不填写运行结论。
  oracle: 尚无独立依据（FC-RESET-INFLIGHT open）。
  completion: 取得合同后构造在途 CHI 复位场景并逐拍核对；在此之前保持 deferred。
  status: deferred
  reason: 在途 CHI 事务复位取消、生效沿与对端协同合同缺失。
```
