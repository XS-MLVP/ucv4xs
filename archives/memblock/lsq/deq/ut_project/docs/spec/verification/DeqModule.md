
# DeqModule 验证规格

## 1. 范围、来源与状态约定

- 本文件依据 `ut_project/docs/spec/design/DeqModule.md` 的 7 个 behavior_groups、21 条 requirements 与 21 个 checkpoints，维护 DeqModule 的行为族 × 响应结果域矩阵、场景处置、硬件事务描述、独立 oracle 来源、观察点、完成义务与残余。
- 来源状态：`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`；工作区没有已登记且未变化的独立输入资料。因此本文件所有 expected/oracle 只能引用设计规格中的 `inferred`/`open` 候选与独立输入历史，不能声明 `confirmed`，也不能把推导域检查计为已确认硬件验收。
- 本阶段只做规格细化：不运行 DUT、不编写测试或环境实现、不填写任何尚未执行的 pass/fail，也不声称功能或覆盖已经验证。`behavior_matrix.status` 使用 `planned`/`gap`/`na`/`out-of-domain`；`scenarios.status` 使用 `active`/`deferred`/`out-of-domain`。`planned` 只是计划，不是 PASS。
- 硬件事务约定：上游角色为 PSQ/VSQ（提供 rdata/deq 条目、控制位、headRobIdx、validCnt 与指针）及 UQ（提供第二页 paddr 与完整 8 位 SqPtr）；单元测试若代驱上游，只按这些接口角色在 DUT 顶层端口送字段，不把上游整机行为当作本层观察。下游角色为 Sbuffer（消费 `io_writeToSbuffer_req_0/1_*` 并给出 ready）、UncacheBuffer（消费 `io_toUncacheBuffer_req_*` 并返回 idResp/resp）、DCache（消费 `io_toDCache_req_*` 并返回 resp）、ROB/写回消费者（消费 `io_writeBack_*` 与 `io_exceptionInfo_*`）。每个场景明确写出握手、单周期事件、保持电平或组合传播，并在真实时钟沿或组合观察点检查。
- 端口名与位宽以 `DeqModule/DeqModule.sv` 模块头为准；子块 `EnterSbufferQueue dataQueue` 保留在真实层次中，其内部 ready/empty/allocated/entries 无顶层导出端口，只能通过顶层请求、credit 与移动计数间接观察（OBS-10）。

## 2. 行为族 × 响应结果域矩阵

下表是计划矩阵，不是运行结果；每个格子的状态与 YAML `behavior_matrix` 对应。所有 active 场景均未执行，故主路径只标 `planned`；未确认合同、观察不足或与 RTL 冲突候选标 `gap` 并保留 reason；上游/下游承接标 `out-of-domain`；本层不适用的字段标 `na`。

| 行为族 | 正常完成/主路径 | 边界/多拍等待 | 背压/同拍复用 | 错误/异常/替代响应 | 复位/取消 | 未确认域/出域/na |
|---|---|---|---|---|---|---|
| G-RESET | planned：S-RESET-IDLE 空闲态复位后新事务 | planned：S-RESET-IDLE 异步沿与释放边界 | gap：S-RESET-INFLIGHT 在途/队列非空复位 | gap：S-RESET-INFLIGHT 异常寄存器与旧 credit | gap：S-RESET-INFLIGHT 取消终态与生效沿 | gap：R-RESET open；entries 不复位与旧状态取消待确认 |
| G-CACHE | planned：S-CACHE-LANE0-ALIGN、S-LANE1-NORMAL-PAIR、S-SPLIT-SAME-PAGE、S-SPLIT-UQ-CROSS-PAGE、S-WLINE-STORE、S-WLINE-CBO-ZERO、S-WLINE-CBO-NONZERO | planned：S-CACHE-LANE0-ALIGN 16 偏移、S-LANE1-STALL-AND-ORDER、S-LANE1-UQ-ADDR-REPLACE、S-SPLIT-CAPACITY-ATOMIC | planned：S-BP-FILL-DRAIN、S-BP-SAME-CYCLE-REUSE；gap：S-BP-ASYMMETRIC-READY | planned：S-CACHE-LANE0-GATE-IGNORE 候选门控；gap：S-WLINE-CROSS16-CBOZERO | gap：S-RESET-INFLIGHT 队列非空复位 | gap：S-BP-ASYMMETRIC-READY、S-WLINE-CROSS16-CBOZERO；na：lane1 缺失字段与 Sbuffer prefetch/vecValid；out-of-domain：Sbuffer 存储/排空（OBS-08/OBS-09） |
| G-CREDIT | planned：S-CREDIT-DEQ-BOUNDARY、S-RDATAMOVE-SBUF-ENQ、S-RDATAMOVE-COMPLETE-A、S-UQREADY-MATCH-MISMATCH、S-VECINACTIVE-PREFIX | planned：S-CREDIT-DEQ-BOUNDARY 0/1/>=2、S-RDATAMOVE-INACTIVE-PREFIX、S-UQREADY-MATCH-MISMATCH 指针边界 | planned：S-RDATAMOVE-SBUF-ENQ 入队与 fire 拍差、同拍加减 | planned：S-CREDIT-DEQ-INDEPENDENCE；gap：S-CREDIT-WRAP-DOMAIN | gap：S-RESET-INFLIGHT credit 清零 | gap：S-CREDIT-WRAP-DOMAIN、S-VECINACTIVE-OVERLAP；out-of-domain：SQ 分配/退休与 UQ 生产；OBS-02/OBS-11 |
| G-UNCACHE | planned：S-UNCACHE-REQ-FIELDS、S-NC-IDRESP-COMPLETE、S-MMIO-RESP-WB、S-MMIOBUSY-SCOPE | planned：S-UNCACHE-ENTRY-GATE、S-UNCACHE-BACKPRESSURE-HOLD、S-NC-WAIT-AND-STRAY-IDRESP、S-MMIO-RESP-WB | planned：S-UNCACHE-BACKPRESSURE-HOLD、S-MMIO-RESP-WB；gap：S-UNCACHE-PAYLOAD-CHANGE | planned：S-NC-IDRESP-COMPLETE is2lq=1/0；na：Uncache denied/corrupt 错误域；gap：S-MMIOBUSY-SCOPE | gap：S-RESET-INFLIGHT | gap：S-UNCACHE-PAYLOAD-CHANGE、S-MMIOBUSY-SCOPE；out-of-domain：UncacheBuffer 内部处理（OBS-12/OBS-16） |
| G-CBO | planned：S-CBO-ZERO-FLOW、S-CBO-NONZERO-FLOW、S-FORCEWRITE-HYSTERESIS、S-FORCEWRITE-RESET-RANGE | planned：S-CBO-WAIT-BOUNDARY、S-FORCEWRITE-HYSTERESIS 54/55/59/60、S-FORCEWRITE-RESET-RANGE 0/53/61/255 | planned：S-CBO-WAIT-BOUNDARY 各状态等待；S-CBO-NONZERO-FLOW req 背压 | planned：S-EXC-CAPTURE-MAP、S-EXC-STATE3-CLEAR；gap：S-WB-HOLD-CBO-EXC | gap：S-RESET-INFLIGHT | gap：S-CBO-ZERO-FLOW 编码、S-CBO-WAIT-BOUNDARY state1 无超时、S-FORCEWRITE-RESET-RANGE 范围；out-of-domain：Sbuffer flush/empty 与 DCache 响应（OBS-01/OBS-06/OBS-13） |
| G-WB | planned：S-WB-MMIO-PAYLOAD、S-WB-CBO-PAYLOAD、S-EXC-CAPTURE-MAP | planned：S-WB-MMIO-PAYLOAD、S-WB-CBO-PAYLOAD 背压 0/1/2、S-EXC-STATE3-CLEAR | gap：S-WB-HOLD-CBO-EXC、S-WB-HOLD-MMIO-CBO-CONFLICT | planned：S-EXC-CAPTURE-MAP corrupt/denied；gap：S-WB-HOLD-CBO-EXC 异常位丢失；out-of-domain：Uncache 错误路径 | gap：S-RESET-INFLIGHT；planned：S-EXC-CAPTURE-MAP reset 清异常位 | gap：S-WB-HOLD-CBO-EXC、S-WB-HOLD-MMIO-CBO-CONFLICT、debugInfo 解码；out-of-domain：ROB 退休/异常消费（OBS-07/OBS-14/OBS-15/OBS-16） |
| G-IDLE | planned：S-IDLE-PATH-GATES、S-DOMAIN-CONFORMANCE | planned：S-IDLE-OUT-OF-STATE-HANDSHAKES、S-DOMAIN-CONFORMANCE | planned：S-IDLE-PATH-GATES 队列满/空与 cross16 缺入口 | planned：S-IDLE-PATH-GATES hasException/vecInactive 候选；gap：S-VECINACTIVE-OVERLAP | gap：S-RESET-INFLIGHT | gap：S-DOMAIN-CONFORMANCE 独立合同、S-DOMAIN-UNCONFIRMED-BOUNDARIES；out-of-domain：上游 VSQ/PSQ/UQ 字段生产与保持 |

## 3. 行为等价类与合法历史

下表按行为族给出等价类划分依据与区分性样本；它只说明后续定向/抽样计划，不代表已经实现或运行。

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 计划断言/nodeid（本阶段未执行） | 状态 |
|---|---|---|---|---|---|
| EC-CACHE-LANE0 | memoryType_0[1:0]=00、committed_0=1、vecInactive_0=0、isCbo_0=0、cboStall_0=0、cross16Byte_0=0；vaddr[3:0]=0..15，byteMask 与 data 取可区分字节 | 同一旋转/掩码算法可按 vaddr[3:0] 与 byteMask 边界合并；16 个偏移必须定向覆盖，不以随机抽样替代 | 错误旋转方向、漏 unalignMask 相与、地址未 16B 对齐会产生不同 req_0 payload | C-CACHE；后续绑定真实 nodeid | planned |
| EC-CACHE-DUAL-LANE | lane0/lane1 均 cacheable committed、vecInactive=0；lane1 正常项与 cross16Byte_1 被 lane0 阻塞；UQ sqIdx 完整 8 位匹配/不匹配且 valid=0/1 | 按 lane1 是否正常路径、是否 cross16Byte、UQ 是否匹配且 valid 拆分；flags 不同而 value 相同必须保留为独立身份类 | lane1 正常 mask 不与 unalignMask 相与、UQ 最外层替换 lane1 addr、lane1 不得越过 lane0 | C-LANE1 | planned |
| EC-CACHE-SPLIT | cross16Byte_0=1，vaddr[3:0]=1..15；UQ 同页不匹配/匹配跨页，dataQueue 1 空位与 2 空位 | 按第二段地址来源与两入口可用性拆分；两段同拍入队原子性不可与普通双 lane 合并 | 第二段 addr/vaddr/mask、UQ paddr 优先、lane0 deqPtrMove=0/lane1=1、rdata 只计 1 | C-SPLIT | planned |
| EC-QUEUE-BP | 连续 1/2/3 个 cacheable 项；下游 ready 全 0/全 1/同拍出入复用/满队列 | 对称 ready 与同拍复用可在独立 2 槽模型下合并；不对称 ready 属于未确认合同，单独 deferred | 丢项/重项/越序/同拍复用失败/同拍 flow-through 可区分；不对称 ready 的条目迁移与 valid 撤销为合同冲突候选 | C-BACKPRESSURE；S-BP-ASYMMETRIC-READY 保持 gap | planned/gap |
| EC-CREDIT | deq 项 uses_0/uses_1、committed、handleFinish、vecInactive 组合；credit 0/1/>=2；deqPtrExt_0/1 边界；deqPtrMove 同拍回补 | 按 uses 组合与 credit 阈值拆分；lane1 需 credit>=2 且依赖 deqMask_0；7 位回绕/下溢单列 deferred | deqMask/deqCount/deqPtrExtNext 错误阈值、提前/重复消费 credit 可区分 | C-CREDIT；credit 间接观察，OBS-11 保留 | planned/gap |
| EC-RDATAMOVE | Sbuffer 单/双 lane 入队接受、cross16Byte、CBO zero；NC idResp is2lq=0/1；MMIO/CBO writeBack fire；单/双 vecInactive 且 dataQueue 空/非空 | 按 A/P/C/B 事件来源与拍差拆分；入队接受与下游 fire 不可合并；拆分只计 1；A 与 C/B/P 的合法互斥域待确认 | 入队与 fire 混计、拆分计 2、vecInactive 仅 lane1 误计、is2lq=1 误结束可区分 | C-RDATAMOVE | planned |
| EC-UNCACHE | 非 cacheable 非 CBO 项；memoryType 001/010/101/111（011/110 边界）；isNC=1/0；vaddr[3]=0/1；state1 req_ready 背压；resp/idResp 延迟 | 按 NC/MMIO 流程与 payload 半字选择拆分；Uncache 无 denied/corrupt 端口，错误响应不虚构；payload 保持责任单列 deferred | id 7 位截断、addr 低 12 位拼接、data/mask 半字选择、isNC/memBackTypeMM、resp 无 ready 采样错误可区分 | C-UNCACHE/C-NC/C-MMIO/C-MMIOBUSY | planned/gap |
| EC-CBO | cboType=0/1/2/3；isCbo=1、dataValid&addrValid、~hasException、committed；zero 与非 zero 流程；各状态等待 | 按 cboType 全 1（zero）与其他值拆分；状态序列与等待条件必须逐状态定向；cboType 编码合同 open | wline、flush、DCache req opcode/address、resp_ready、writeBack fire 顺序错误可区分 | C-CBO/C-WLINE/C-FORCEWRITE | planned/gap |
| EC-WB-EXC | uncacheState4 与 cboState5；CBO state4 corrupt/denied 四种组合；writeBack_ready 0/1/2 拍；state3 与 CBO state4 并发 | 按 MMIO/CBO 写回来源、异常位组合、背压拍数拆分；背压保持与异常位清除冲突候选单独 deferred | exceptionVec_19/7 映射、debugInfo、vaddr 零扩展、isHyper、背压第二拍清 0 可区分 | C-WB/C-WB-HOLD/C-EXC | planned/gap |
| EC-IDLE-DOMAIN | 逐路径使能失败、非对应状态握手；候选合法域记录字段来源/互斥/保持；未确认编码与互斥仅作诊断 | 按路径门控拆分；hasException/vecInactive 与路径交互、非对称 ready、输入保持责任不能凭 RTL 现状当合法域 | 幽灵请求、幽灵 credit/指针移动、hasException 误阻断 Sbuffer、vecInactive 误阻断 Uncache/CBO 可区分；未确认域保留 gap | C-IDLE/C-DOMAIN | planned/gap/deferred |

大空间抽样说明：16 个 vaddr[3:0] 偏移、4 个 cboType 值、validCnt 54/55/59/60 阈值邻域、CBO/Uncache 状态序列、credit 0/1/>=2 与 8 位 SqPtr 全匹配/flag 失配采用定向覆盖；data/byteMask/memoryType/lane 组合、队列 1/2/3 项与下游 ready 交错的其余空间用约束随机补充。不要求全笛卡尔积，也不为追覆盖率扩大未确认合法域。

## 4. 观察点、独立 oracle 与完成义务

以下内容全部是后续实现与执行的计划，不是本轮运行结论。所有 oracle 都来自 `ut_project/docs/spec/design/DeqModule.md` 的候选要求（basis 为 inferred/open）与输入历史、独立计数/队列/状态模型；不得读取 DUT 内部寄存器或照抄 RTL 表达式作为 expected。

### 4.1 G-RESET（R-RESET）

- 观察点：在 `reset=1` 期间及释放后的 `posedge clock` 检查 `io_writeToSbuffer_req_0/1_valid`、`io_toUncacheBuffer_req_valid`、`io_toDCache_req_valid`、`io_toDCache_resp_ready`、`io_writeBack_valid`、`io_exceptionInfo_valid`、`io_sbufferCtrl_req_flush`、`io_sbufferCtrl_req_forceWrite`、`io_toRob_mmioBusy` 以及 `io_sqDeqCnt`/`io_rdataPtrMoveCnt`/`io_deqPtrExtNext_*`。组合计数输出仍随输入变化，不因 reset 自动清零其组合值；`entries` 与内部状态无顶层端口（OBS-10）。
- 独立 oracle：设计规格 R-RESET 的候选复位分支（basis=open）与输入历史；复位释放后的新合法事务期望由输入字段独立计算。`S-RESET-IDLE` 只检查空闲态可观察收敛与新事务响应；`S-RESET-INFLIGHT` 的在途取消终态、复位生效沿、旧 credit 清零与 entries 不复位可接受性保持 deferred，未取得合同前不计为通过。
- 完成义务：覆盖空闲、非空闲等待、写回态与队列非空前态，覆盖 reset 在时钟沿之间异步拉高/释放；核对无旧事务伪 writeBack/credit/请求；失败证据保留。禁止副作用：复位释放后不得残留幽灵请求、幽灵 credit 或错误异常位。

### 4.2 G-CACHE（R-CACHE、R-LANE1、R-SPLIT、R-BACKPRESSURE、R-WLINE）

- 观察点：PSQ/VSQ 代理在 `io_rdataDataEntries_0/1_*`、`io_rdataCtrlEntries_0/1_*` 送 vaddr/paddrHigh/byteMask/data/memoryType/cboType/isHyper 与 ctrl 位；Sbuffer 消费者在 `io_writeToSbuffer_req_0/1_valid && ready` 的 `posedge clock` 握手沿检查 `addr/vaddr/data/mask/wline`，并核对同拍/下一拍 valid 与队列容量。`EnterSbufferQueue` 的 ready/empty 无顶层端口，只能由下游 fire 与顶层请求时序推断。
- 独立 oracle：按输入 vaddr[3:0]、byteMask、data 独立计算字节左旋（等价 selectOffset 循环右移）与 unalignMask；lane1 正常项 mask 不与 unalignMask 相与；拆分第二段 addr 默认第一段+0x10 且 UQ 完整 8 位 SqPtr 匹配且 valid=1 时以 `io_fromUnalignQueue_bits_paddr` 最外层替换；独立 2 槽 FIFO 模型按实际入队接受与下游 fire 维护占用、顺序与同拍复用；wline 由 isCbo/cboType/cross16Byte 独立判定。不得把 Sbuffer 存储或上层行为作为本层观察。
- 完成义务：`S-CACHE-LANE0-ALIGN` 定向覆盖 16 个偏移与 mask/data 边界，确认下一拍寄存输出而非同拍 flow-through；`S-LANE1-*` 覆盖双 lane、阻塞与 UQ 替换；`S-SPLIT-*` 覆盖两段同拍原子接受、deqPtrMove=0/1 与 rdata 只计 1；`S-BP-*` 覆盖 1/2/3 项、全 0/全 1 ready 与满队列同拍复用；`S-WLINE-*` 覆盖普通 store、CBO zero/non-zero。`S-BP-ASYMMETRIC-READY` 与 `S-WLINE-CROSS16-CBOZERO` 保持 deferred/gap。禁止副作用：无额外请求、无丢项/重项/越序、无非法 partial split。

### 4.3 G-CREDIT（R-CREDIT、R-RDATAMOVE、R-UQREADY、R-VECINACTIVE）

- 观察点：PSQ/VSQ 代理在 `io_deqCtrlEntries_0/1_*`、`io_deqDataEntries_0/1_*`、`io_deqPtrExt_0/1_*` 送 deq 侧字段；在组合拍检查 `io_sqDeqCnt`、`io_deqPtrExtNext_0/1_*`、`io_rdataPtrMoveCnt`、`io_fromUnalignQueue_ready`。credit 内部 7 位寄存器无导出端口（OBS-11），只能通过 deqMask/deqCount 后续行为间接观察；UQ 握手在 `io_fromUnalignQueue_valid && io_fromUnalignQueue_ready` 检查。
- 独立 oracle：独立 7 位 credit 生命周期账本按公开 Sbuffer fire 回补与 deqMask 消费维护，按 8 位 SqPtr 模 256 计算 `deqPtrExtNext`；rdata 移动按 A（NC state2 `idResp_valid & ~is2lq` 或 writeBack fire）、C（`committed_0 & dataQueue_empty & vecInactive_0`）、B（lane1 inactive 前缀条件）、P（`pipelineConnectFireNum` 入队接受计数，CBO zero 为 0、拆分只计 lane0 1 次）逐项独立计算；UQ ready 仅由完整 8 位指针相等且 `|deqCount` 决定，不依赖 valid。
- 完成义务：覆盖 uses_0/uses_1、committed/handleFinish/vecInactive、credit 0/1/>=2、同拍回补与消费、lane1 需 credit>=2 且依赖 deqMask_0、NC is2lq 过滤、单/双 inactive 前缀与 dataQueue 空/非空。credit 7 位回绕/下溢语义与无导出端口的间接观察限制保持 gap/deferred（`S-CREDIT-WRAP-DOMAIN`）；vecInactive 与 Uncache/CBO 入口重叠保持 deferred（`S-VECINACTIVE-OVERLAP`）。禁止副作用：无幽灵 credit、无重复/提前释放、rdata 与 deq 指针不混淆。

### 4.4 G-UNCACHE（R-UNCACHE、R-NC、R-MMIO、R-MMIOBUSY）

- 观察点：PSQ/VSQ 代理送 lane0 rdata 与 `io_fromVirtualStoreQueue_headRobIdx_*`、`io_rdataPtrExt_0_*`；UncacheBuffer 消费者在 `io_toUncacheBuffer_req_valid && ready` 的 `posedge clock` 握手沿检查 `robIdx/addr/vaddr/data/mask/id/nc/memBackTypeMM`；`io_toUncacheBuffer_idResp_valid`（无 ready，state2 采样）与 `io_toUncacheBuffer_resp_valid`（无 ready，state3 采样）为单周期事件/电平输入；ROB 消费者在 `io_writeBack_valid && ready` 检查写回，`io_toRob_mmioBusy` 为状态组合电平。
- 独立 oracle：按输入历史独立计算 48 位 addr=`{paddrHigh, vaddr[11:0]}`、50 位 vaddr、按 vaddr[3] 选择 data/mask 半字、7 位 id=`{1b0, rdataPtrExt_0_value}`（丢弃双 flag，OBS-03）、`nc=memoryType[0]&~memoryType[1]`、`memBackTypeMM=~memoryType[2]`；独立 uncache FSM 模型核对 state1→state2/state3、state2 is2lq=0 结束、state3 resp 无 ready 采样、state4 writeBack fire 回 state0、`mmioBusy=|uncacheState` 且覆盖 NC。
- 完成义务：`S-UNCACHE-REQ-FIELDS` 覆盖候选 memoryType 001/010/101/111 与 vaddr[3] 半字选择、id 截断、字段逐项比较；`S-UNCACHE-ENTRY-GATE` 覆盖 dataValid/addrValid/hasException/committed 门控与 vecInactive 未门控候选；`S-UNCACHE-BACKPRESSURE-HOLD` 覆盖 ready=0 时 valid 保持与稳定输入下 payload 稳定；`S-NC-*` 覆盖 is2lq=1 不结束、is2lq=0 结束并计 1、state2 等待与非 state2 idResp 无副作用；`S-MMIO-*` 覆盖延迟 resp、resp 无 ready 采样、writeBack 背压与 fire 计 1、state3 清异常位。`S-UNCACHE-PAYLOAD-CHANGE`、`S-MMIOBUSY-SCOPE` 与 OBS-03/OBS-04/OBS-12/OBS-16 保持 gap；Uncache denied/corrupt 与 UncacheBuffer 内部处理为 na/out-of-domain，不虚构错误输入。

### 4.5 G-CBO（R-CBO、R-FORCEWRITE）

- 观察点：PSQ/VSQ 代理送 isCbo=1 的 rdata lane0 字段与 cboType；Sbuffer 在 req_0 握手沿检查 `wline`；Sbuffer 控制消费者观察 `io_sbufferCtrl_req_flush` 电平；DCache 在 `io_toDCache_req_valid && req_ready` 握手沿检查 `opcode/address`，并在 `io_toDCache_resp_ready && resp_valid` 沿返回 corrupt/denied；写回消费者在 `io_writeBack_valid && ready` 检查 `robIdx/exceptionVec/debugInfo`；`io_validCnt` 输入在 `posedge clock` 采样，下一拍观察寄存的 `io_sbufferCtrl_req_forceWrite`。
- 独立 oracle：独立 CBO 状态流模型按 `cboType==2b11` 判定 zero 并核对 state0→state1（wline=1 写 Sbuffer）→state2（flush 等待 empty）→state5（writeBack）或非 zero 的 state0→state2→state3（DCache req）→state4（resp 采样与异常捕获）→state5→state0；`opcode={1b0,cboType}`、`address={16h0,paddrHigh,vaddr[11:0]}`；forceWrite 用独立滞回公式 next=(validCnt>59)|(validCnt>54 & old) 逐拍比较并核对 1 拍寄存延迟与 reset 初值。
- 完成义务：覆盖 cboType=0/1/2/3、各状态等待/背压/延迟、zero 与非 zero 分支、异常捕获/清除、forceWrite 53/54/55/59/60/61/255 与复位初值。CBO 2 位编码合同（OBS-01）、state1 无超时/输入保持责任、validCnt 合法范围（OBS-13）与 cross16+CBO zero 组合保持 gap/deferred。禁止副作用：非对应状态无请求/无 flush/无幽灵写回；不删除难验状态。

### 4.6 G-WB（R-WB、R-WB-HOLD、R-EXC）

- 观察点：写回消费者在 `io_writeBack_valid && io_writeBack_ready` 的 `posedge clock` 检查全部 `io_writeBack_bits_*`，并同拍检查 `io_exceptionInfo_valid` 与 `io_exceptionInfo_bits_*`（无独立 ready）；`io_writeBack_valid=1` 且 `ready=0` 的连续拍逐拍记录异常位与直通字段；`io_rdataPtrMoveCnt` 在 fire 拍组合观察；异常寄存器仅经输出可见。
- 独立 oracle：按输入历史与 CBO/MMIO 来源独立计算 robIdx（VSQ headRobIdx）、`exceptionVec_19=hasHardwareError`（CBO state4 resp corrupt）、`exceptionVec_7=hasAccessFault`（CBO state4 resp denied）、`debugInfo_isMMIO=memoryType_0[1]`、`debugInfo_isNCIO=memoryType_0[0]&~memoryType_0[1]`、`exceptionInfo_vaddr={14h0,rdata0_vaddr}`、`isHyper=rdata0_isHyper`；核对 state4 捕获、state5 下一拍输出、离开/复位清零、state3 无条件清零优先的候选行为。
- 完成义务：`S-WB-MMIO-PAYLOAD` 与 `S-WB-CBO-PAYLOAD` 覆盖两种写回来源、背压 0/1/2 拍、fire 推进与 rdata 移动 1；`S-EXC-CAPTURE-MAP` 覆盖 corrupt/denied 四种组合、vaddr 零扩展、isHyper、reset 清零与 Uncache 无错误输入边界；`S-EXC-STATE3-CLEAR` 覆盖 state3 与 CBO state4 并发清除候选。`S-WB-HOLD-CBO-EXC` 与 `S-WB-HOLD-MMIO-CBO-CONFLICT` 因 R-WB-HOLD open/OBS-15 保持 deferred，背压下异常位丢失不得写成 PASS。禁止副作用：无错误路径伪异常、无未 fire 的状态提前离开。

### 4.7 G-IDLE（R-IDLE、R-DOMAIN）

- 观察点：逐路径在顶层输出检查 `io_writeToSbuffer_req_0/1_valid`、`io_toUncacheBuffer_req_valid`、`io_toDCache_req_valid`、`io_writeBack_valid`、`io_sbufferCtrl_req_flush`、`io_toRob_mmioBusy`、`io_sqDeqCnt`、`io_rdataPtrMoveCnt`、`io_fromUnalignQueue_ready`；对非对应状态注入 `req_ready`、`idResp_valid`、`resp_valid` 检查无状态/计数副作用。`S-DOMAIN-CONFORMANCE` 记录每个输入字段的生成来源、编码、互斥与保持窗口，并与候选域逐项对照；不可观察字段列于第 6 节。
- 独立 oracle：按 R-IDLE 的逐路径使能表独立计算期望：Sbuffer 看 memoryType_0[1:0]=00、cboStall_0、committed_0、vecInactive_0 与 cross16 两入口；lane1 看 lane1/lane0 cacheable、isCbo、cboStall、unalignStall_1、committed/vecInactive 与 toSbufferValid_0；Uncache 看 memoryType!=00、isCbo=0、dataValid&addrValid、~hasException、committed；CBO 看 isCbo、dataValid&addrValid、~hasException、committed；deqMask 只看 committed/usesCredit/handleFinish/vecInactive/credit。明确 hasException 不阻断 Sbuffer/deq、vecInactive 不阻断 Uncache/CBO 的候选边界，但互斥合法域待合同确认。
- 完成义务：`S-IDLE-PATH-GATES` 覆盖逐路径使能失败与候选门控边界、无幽灵请求/credit/指针；`S-IDLE-OUT-OF-STATE-HANDSHAKES` 覆盖非对应状态握手输入无副作用；`S-DOMAIN-CONFORMANCE` 覆盖候选合法域生成与来源记录；`S-DOMAIN-UNCONFIRMED-BOUNDARIES` 对未确认编码 011/110、互斥、非对称 ready、背压输入变化、credit 回绕只作诊断，不纳入合法激励扩展。

## 5. 覆盖 bin 与原生覆盖目标（计划）

- 功能覆盖计划：为 G-RESET/G-CACHE/G-CREDIT/G-UNCACHE/G-CBO/G-WB/G-IDLE 建立与检查点对应的语义 bin，至少包括：复位前态（idle/uncache 各态/CBO 各态/Sbuffer 队列 1/2 项）；lane0 vaddr[3:0] 0..15、byteMask 边界、旋转前后字节；lane1 正常/cross16 阻塞/UQ 匹配与失配；cross16 同页/跨页/UQ 替换/容量原子性；2 槽队列满/空/同拍复用/对称 ready；deqMask uses 组合与 credit 0/1/>=2；A/P/C/B 事件与 is2lq 过滤；vecInactive 单/双/仅 lane1；NC/MMIO/MMIOBUSY 各态；CBO zero/非 zero/cboType 四值/各等待状态；forceWrite 54/55/59/60 阈值；writeBack 来源/背压/异常位组合；逐路径门控失败。
- 覆盖只统计实际观察并已比较的样本，不用场景标签代替采样；未确认合法域或 deferred 行为不生成虚假命中。原生覆盖计划对真实闭包 `DeqModule.sv` 与 `EnterSbufferQueue.sv` 采集行/分支/toggle，零点在后续阶段逐项归因（缺用例/缺要求/观察限制/有依据不适用），不删 bin、不降 goal、不扩大排除。本阶段不声称任何覆盖已达标。

## 6. 未分类项、gap、残余与需求承接

### 6.1 未确认项与 gap

- 复位取消：`S-RESET-INFLIGHT` gap，缺在途取消终态、复位生效沿、旧 credit 清零与 entries 不复位的独立合同；承接方设计/规格负责人；关闭条件为提供独立复位合同并补定向比较。
- Sbuffer 双端口：`S-BP-ASYMMETRIC-READY` gap，缺 req_0/req_1 ready 是否可不对称、per-port valid 保持与严格先后顺序合同，及源码低端口无效 XSError 被生成 RTL 移除是否可接受；承接方 Sbuffer 接口负责人；关闭条件为合同确认后补定向比较。
- CBO 与编码：`S-WLINE-CBO-ZERO`/`S-CBO-ZERO-FLOW`/`S-CBO-NONZERO-FLOW` 的编码 gap（OBS-01，2 位 cboType zero=2b11 与历史 3 位冲突）、`S-CBO-WAIT-BOUNDARY` 的 state1 无超时与输入保持 gap、`S-WLINE-CROSS16-CBOZERO` 的 cross16+CBO zero 组合及 credit 影响 gap；承接方设计/CBO 负责人；关闭条件为独立 CBO/DCache 编码与跨页合同。
- 写回保持与异常清除：`S-WB-HOLD-CBO-EXC` 与 `S-WB-HOLD-MMIO-CBO-CONFLICT` gap，缺 writeBack/exceptionInfo 背压保持义务、state5 第二拍异常位清 0 是否缺陷、state3 清除优先级与上游 headRobIdx/rdata 保持责任；承接方设计/ROB 负责人；关闭条件为 MemToRob/Decoupled 合同与 owner 判定。
- 合法域与观察：`S-VECINACTIVE-OVERLAP`、`S-UNCACHE-PAYLOAD-CHANGE`、`S-CREDIT-WRAP-DOMAIN`、`S-DOMAIN-UNCONFIRMED-BOUNDARIES` gap，缺 vecInactive/hasException 互斥、memoryType/cboType 编码、payload 保持责任、credit 7 位回绕/下溢与无导出端口的独立依据；承接方需求/设计/上游接口负责人；关闭条件为独立接口合同与可观察性证明。
- 出域与 na：Uncache denied/corrupt 错误注入（OBS-16，na）、UncacheBuffer/Sbuffer/DCache 内部处理与响应生成（out-of-domain，下游承接）、SQ 分配/退休与 UQ 生产（out-of-domain，上游承接）、ROB 退休与异常消费（out-of-domain，上层承接）、lane1 缺失 dataValid/addrValid/hasException/isHyper 与 rdataPtrExt lane1 缺失（na/out-of-domain，OBS-02/OBS-08，上游承接）、Sbuffer prefetch/vecValid 与 dataQueue empty/full/freeCount 未导出（na/out-of-domain，OBS-09，下游/上层承接）。

### 6.2 需求到场景承接

| 需求 | 场景 | 处置 |
|---|---|---|
| R-RESET | S-RESET-IDLE、S-RESET-INFLIGHT | active + deferred |
| R-CACHE | S-CACHE-LANE0-ALIGN、S-CACHE-LANE0-GATE-IGNORE | active |
| R-LANE1 | S-LANE1-NORMAL-PAIR、S-LANE1-STALL-AND-ORDER、S-LANE1-UQ-ADDR-REPLACE | active |
| R-SPLIT | S-SPLIT-SAME-PAGE、S-SPLIT-UQ-CROSS-PAGE、S-SPLIT-CAPACITY-ATOMIC | active |
| R-BACKPRESSURE | S-BP-FILL-DRAIN、S-BP-SAME-CYCLE-REUSE、S-BP-ASYMMETRIC-READY | active + deferred |
| R-WLINE | S-WLINE-STORE、S-WLINE-CBO-ZERO、S-WLINE-CBO-NONZERO、S-WLINE-CROSS16-CBOZERO | active + deferred |
| R-CREDIT | S-CREDIT-DEQ-BOUNDARY、S-CREDIT-DEQ-INDEPENDENCE、S-CREDIT-WRAP-DOMAIN | active + deferred |
| R-RDATAMOVE | S-RDATAMOVE-SBUF-ENQ、S-RDATAMOVE-COMPLETE-A、S-RDATAMOVE-INACTIVE-PREFIX | active |
| R-UQREADY | S-UQREADY-MATCH-MISMATCH | active |
| R-VECINACTIVE | S-VECINACTIVE-PREFIX、S-VECINACTIVE-OVERLAP | active + deferred |
| R-UNCACHE | S-UNCACHE-REQ-FIELDS、S-UNCACHE-ENTRY-GATE、S-UNCACHE-BACKPRESSURE-HOLD、S-UNCACHE-PAYLOAD-CHANGE | active + deferred |
| R-NC | S-NC-IDRESP-COMPLETE、S-NC-WAIT-AND-STRAY-IDRESP | active |
| R-MMIO | S-MMIO-RESP-WB | active |
| R-MMIOBUSY | S-MMIOBUSY-SCOPE | active |
| R-CBO | S-CBO-ZERO-FLOW、S-CBO-NONZERO-FLOW、S-CBO-WAIT-BOUNDARY | active |
| R-FORCEWRITE | S-FORCEWRITE-HYSTERESIS、S-FORCEWRITE-RESET-RANGE | active |
| R-WB | S-WB-MMIO-PAYLOAD、S-WB-CBO-PAYLOAD | active |
| R-WB-HOLD | S-WB-HOLD-CBO-EXC、S-WB-HOLD-MMIO-CBO-CONFLICT | deferred |
| R-EXC | S-EXC-CAPTURE-MAP、S-EXC-STATE3-CLEAR | active |
| R-IDLE | S-IDLE-PATH-GATES、S-IDLE-OUT-OF-STATE-HANDSHAKES | active |
| R-DOMAIN | S-DOMAIN-CONFORMANCE、S-DOMAIN-UNCONFIRMED-BOUNDARIES | active + deferred |

本阶段没有未分类的输入字段或行为族；所有 21 条 requirements 都有场景或显式 deferred/gap 处置，至少存在 active 场景。后续实现阶段不得把 planned/deferred 写成 PASS，也不得因登记残余就豁免必验缺口。

## 7. 结构化矩阵与场景记录

以下 YAML 是同一份合同的机器记录；`planned` 仅表示后续计划，不是 PASS。所有 active 场景尚未执行，deferred 场景保留非空 reason 与关闭条件，gap/na/out-of-domain 逐项注明依据。

```yaml
kind: verification
dut: DeqModule
behavior_matrix:
  - scenario: S-RESET-IDLE
    outcome: "空闲态复位清零可观察状态与输出，释放后接受新合法 cacheable store"
    status: planned
  - scenario: S-RESET-IDLE
    outcome: "reset 在时钟沿之间异步拉高与释放的边界"
    status: planned
  - scenario: S-RESET-INFLIGHT
    outcome: "在途 Uncache/CBO/写回与 Sbuffer 队列非空时的复位取消"
    status: gap
    reason: >-
      R-RESET basis=open；在途取消终态、复位生效沿、旧 credit 清零与 entries 不复位可接受性未取得独立合同；需设计/规格负责人确认后补定向比较。
  - scenario: S-CACHE-LANE0-ALIGN
    outcome: "vaddr[3:0]=0..15 与 byteMask/data 边界逐字节旋转、掩码与 16B 对齐地址"
    status: planned
  - scenario: S-CACHE-LANE0-ALIGN
    outcome: "Sbuffer 写请求下一拍寄存输出、无同拍 flow-through"
    status: planned
  - scenario: S-CACHE-LANE0-ALIGN
    outcome: "Sbuffer prefetch/vecValid 字段"
    status: na
    reason: >-
      OBS-09：顶层无 prefetch/vecValid 导出端口，本层不适用；由 Sbuffer/上层承接，不能作为已验证字段。
  - scenario: S-CACHE-LANE0-GATE-IGNORE
    outcome: "cacheable committed lane0 不检查 dataValid/addrValid/hasException 的候选门控边界"
    status: planned
  - scenario: S-CACHE-LANE0-GATE-IGNORE
    outcome: "hasException=1 与 cacheable committed 同时出现的合法域"
    status: gap
    reason: >-
      R-DOMAIN/R-IDLE basis=open；需独立接口合同确认 hasException 是否允许进入 Sbuffer 路径，确认前只作候选诊断。
  - scenario: S-LANE1-NORMAL-PAIR
    outcome: "双 lane 正常项 lane1 自身旋转/mask 不屏蔽/addr/vaddr/wline=0 与两笔请求顺序"
    status: planned
  - scenario: S-LANE1-NORMAL-PAIR
    outcome: "lane1 缺失 dataValid/addrValid/hasException/isHyper 字段语义"
    status: na
    reason: >-
      OBS-08：rdataDataEntries_1 无 isHyper、rdataCtrlEntries_1 无 dataValid/addrValid/hasException；本层不适用，由 PSQ/VSQ 上游承接。
  - scenario: S-LANE1-STALL-AND-ORDER
    outcome: "lane1 cross16Byte 被 lane0 阻塞且 lane1 不越过无效/阻塞的 lane0"
    status: planned
  - scenario: S-LANE1-UQ-ADDR-REPLACE
    outcome: "UQ 完整 8 位 SqPtr 匹配且 valid=1 时 lane1 addr 最外层替换为 paddr"
    status: planned
  - scenario: S-LANE1-UQ-ADDR-REPLACE
    outcome: "UQ 地址替换作用于 lane1 全部路径的合同依据"
    status: gap
    reason: >-
      R-LANE1/R-UQREADY basis=inferred/open；需确认 UQ 匹配作用于非 cross16Byte lane1 是否为预期。
  - scenario: S-SPLIT-SAME-PAGE
    outcome: "cross16Byte_0 同页两段 addr/vaddr/data/mask/deqPtrMove 与 rdata 只计 1"
    status: planned
  - scenario: S-SPLIT-SAME-PAGE
    outcome: "UQ 不匹配时第二段回落同页 addr+0x10/vaddr+0x10 的合法性"
    status: gap
    reason: >-
      R-SPLIT basis=inferred/open；需独立跨页/Uncache 合同确认回落规则。
  - scenario: S-SPLIT-UQ-CROSS-PAGE
    outcome: "UQ 匹配跨页时第二段 addr=io_fromUnalignQueue_bits_paddr，vaddr+0x10"
    status: planned
  - scenario: S-SPLIT-CAPACITY-ATOMIC
    outcome: "cross16Byte 仅在两入口可用时同拍接受，否则 lane0 valid=0 且无部分段输出"
    status: planned
  - scenario: S-BP-FILL-DRAIN
    outcome: "1/2/3 项连续入队与下游 ready 全 0/全 1 的无丢重、有序、无同拍 flow-through"
    status: planned
  - scenario: S-BP-FILL-DRAIN
    outcome: "Sbuffer 实际存储/排空与 dataQueue empty/full/freeCount"
    status: out-of-domain
    reason: >-
      OBS-09：dataQueue 状态无顶层端口，Sbuffer 实际存储与排空由下游承接；本层只观察顶层请求与 credit/移动计数后果。
  - scenario: S-BP-SAME-CYCLE-REUSE
    outcome: "满队列同拍下游 fire 释放槽位并同拍入队复用，enq 优先于 deq"
    status: planned
  - scenario: S-BP-ASYMMETRIC-READY
    outcome: "下游 req_0/req_1 ready 不对称时的条目迁移、valid 撤销与顺序"
    status: gap
    reason: >-
      R-BACKPRESSURE basis=open；缺 ready 对称性、per-port valid 保持、严格先后顺序合同，及源码低端口无效 XSError 被生成 RTL 移除是否可接受；需 Sbuffer 接口负责人确认。
  - scenario: S-WLINE-STORE
    outcome: "普通 cacheable store 与 lane1 isCbo=0 时 wline=0"
    status: planned
  - scenario: S-WLINE-CBO-ZERO
    outcome: "CBO.zero（isCbo=1,cboType=2b11）state1 写 Sbuffer 时 wline=1、lane0 deqPtrMove=0"
    status: planned
  - scenario: S-WLINE-CBO-ZERO
    outcome: "CBO zero 的 2 位 cboType 编码 2b11 与历史 3 位冲突"
    status: gap
    reason: >-
      OBS-01/R-WLINE basis=inferred/open；需独立 CBO 编码合同确认 zero=2b11 及其他值语义。
  - scenario: S-WLINE-CBO-NONZERO
    outcome: "CBO 非 zero（cboType=0/1/2）不进入 Sbuffer 写路径、无 wline 请求"
    status: planned
  - scenario: S-WLINE-CBO-NONZERO
    outcome: "CBO 非 zero 的 Sbuffer wline 输出"
    status: na
    reason: >-
      CBO 非 zero 被 cboStall 阻断，不产生 Sbuffer 写请求，wline 在本路径不适用；不能据此断言 wline 表达式已验证。
  - scenario: S-WLINE-CROSS16-CBOZERO
    outcome: "cross16Byte_0 与 CBO.zero 组合的 wline、rdata 移动与 credit 影响"
    status: gap
    reason: >-
      R-WLINE/R-SPLIT basis=open，OBS-01/OBS-11；组合合法性、lane1 deqPtrMove 与 credit 影响未确认，需独立 CBO/跨页合同后补定向比较。
  - scenario: S-CREDIT-DEQ-BOUNDARY
    outcome: "uses_0/uses_1 与 credit 0/1/>=2 下 deqMask/deqCount/deqPtrExtNext 逐拍一致与 8 位指针回绕"
    status: planned
  - scenario: S-CREDIT-DEQ-BOUNDARY
    outcome: "credit 7 位无饱和/下溢保护与无导出端口的间接观察"
    status: gap
    reason: >-
      R-CREDIT basis=inferred/open，OBS-11；credit 无导出端口，7 位回绕/下溢语义需独立合同与间接可观察性证明。
  - scenario: S-CREDIT-DEQ-INDEPENDENCE
    outcome: "deqMask 不随 rdata dataValid/addrValid/hasException 变化"
    status: planned
  - scenario: S-CREDIT-WRAP-DOMAIN
    outcome: "7 位 credit 模 128 回绕/下溢保护语义"
    status: gap
    reason: >-
      R-CREDIT basis=inferred/open，OBS-11；需设计负责人合同确认回绕/下溢与并发计数上限。
  - scenario: S-RDATAMOVE-SBUF-ENQ
    outcome: "单/双 lane 与 cross16Byte 入队接受 P 计数及与下游 fire 的拍差区分"
    status: planned
  - scenario: S-RDATAMOVE-SBUF-ENQ
    outcome: "SQ 条目分配/退休与 UQ 生产行为"
    status: out-of-domain
    reason: >-
      由上层 VSQ/PSQ/UQ 承接；本层只观察接口计数与 rdata 移动，不验证上游分配/退休。
  - scenario: S-RDATAMOVE-COMPLETE-A
    outcome: "NC is2lq=0 与 writeBack fire 当拍 A=1，is2lq=1/ready=0 不计"
    status: planned
  - scenario: S-RDATAMOVE-INACTIVE-PREFIX
    outcome: "C/B vecInactive 前缀在 dataQueue 空/非空、单/双 lane 下计数"
    status: planned
  - scenario: S-UQREADY-MATCH-MISMATCH
    outcome: "完整 8 位 SqPtr 相等且 deqCount!=0 时 ready=1，其余 0，且不依赖 valid"
    status: planned
  - scenario: S-UQREADY-MATCH-MISMATCH
    outcome: "rdataPtrExt lane1 缺失与 UQ 生产/消费实现"
    status: out-of-domain
    reason: >-
      OBS-02：顶层只有 rdataPtrExt_0，lane1 rdata 指针匹配与 UQ 生产由上层/PSQ 承接。
  - scenario: S-VECINACTIVE-PREFIX
    outcome: "vecInactive 无 Sbuffer 请求且 C/B 前缀计数（lane0=1/双=2/仅 lane1=0）"
    status: planned
  - scenario: S-VECINACTIVE-OVERLAP
    outcome: "vecInactive 与 Uncache/CBO 入口条件重叠的合法域"
    status: gap
    reason: >-
      R-VECINACTIVE/R-DOMAIN basis=open；vecInactive 与 dataValid/addrValid/特殊路径互斥未确认，重叠输入只作诊断不扩大合法激励。
  - scenario: S-UNCACHE-REQ-FIELDS
    outcome: "state1 请求 robIdx/addr/vaddr/data/mask/id/nc/memBackTypeMM 逐字段计算与 7 位 id 截断"
    status: planned
  - scenario: S-UNCACHE-REQ-FIELDS
    outcome: "Uncache id 7 位截断与 addr 低 12 位拼接合同"
    status: gap
    reason: >-
      OBS-03/OBS-04 basis=inferred/open；需 UncacheBuffer id 合同与地址翻译合同确认，当前不得声明 id 唯一或低 12 位必然同页。
  - scenario: S-UNCACHE-REQ-FIELDS
    outcome: "Uncache 路径 denied/corrupt 错误响应域"
    status: na
    reason: >-
      OBS-16：DUT 无 denied/corrupt 输入端口，本层错误注入不适用；由 UncacheBuffer/上层承接。
  - scenario: S-UNCACHE-REQ-FIELDS
    outcome: "UncacheBuffer 内部处理与响应生成"
    status: out-of-domain
    reason: >-
      由下游 UncacheBuffer 承接；本层只发请求并观察 idResp/resp 输入。
  - scenario: S-UNCACHE-ENTRY-GATE
    outcome: "memoryType!=00/isCbo=0/dataValid&addrValid/~hasException/committed 入口门控与 vecInactive 未门控候选"
    status: planned
  - scenario: S-UNCACHE-BACKPRESSURE-HOLD
    outcome: "state1 req_ready=0 多拍时 valid 保持且稳定输入下 payload 稳定"
    status: planned
  - scenario: S-UNCACHE-PAYLOAD-CHANGE
    outcome: "state1 背压下上游输入变化时 payload 组合直通与保持责任"
    status: gap
    reason: >-
      R-UNCACHE basis=inferred/open；payload 无专用保持寄存器，保持责任方未确认；需独立接口合同。
  - scenario: S-NC-IDRESP-COMPLETE
    outcome: "NC state1→state2，is2lq=1 不结束，is2lq=0 结束并当拍 rdataPtrMoveCnt+1"
    status: planned
  - scenario: S-NC-WAIT-AND-STRAY-IDRESP
    outcome: "state2 等待无响应保持 busy、非 state2 idResp 无副作用、无伪 writeBack"
    status: planned
  - scenario: S-MMIO-RESP-WB
    outcome: "MMIO state1→state3→state4→state0，resp 无 ready 采样，writeBack fire 计 rdata 移动 1"
    status: planned
  - scenario: S-MMIO-RESP-WB
    outcome: "writeBack 背压 payload 保持与异常位清除"
    status: gap
    reason: >-
      R-WB-HOLD basis=open，OBS-15；背压保持与异常位清除合同未确认，不能写成 PASS。
  - scenario: S-MMIOBUSY-SCOPE
    outcome: "io_toRob_mmioBusy 在 NC/MMIO 全部非空闲态为 1，回到 state0 为 0"
    status: planned
  - scenario: S-MMIOBUSY-SCOPE
    outcome: "mmioBusy 包含 NC 是否符合 ROB 合同"
    status: gap
    reason: >-
      OBS-12/R-MMIOBUSY basis=inferred/open；名称为 mmioBusy 但覆盖 NC，需 toRob 合同确认。
  - scenario: S-CBO-ZERO-FLOW
    outcome: "CBO.zero state0→state1 wline=1 写 Sbuffer→state2 flush/empty→state5 writeBack→state0"
    status: planned
  - scenario: S-CBO-NONZERO-FLOW
    outcome: "CBO 非 zero state0→state2 flush→state3 DCache req→state4 resp→state5 writeBack→state0，opcode/address 零扩展"
    status: planned
  - scenario: S-CBO-NONZERO-FLOW
    outcome: "DCache opcode/address 零扩展与 cboType 编码合同"
    status: gap
    reason: >-
      OBS-01/OBS-06 basis=inferred/open；需 Cache/CBO 编码合同确认 opcode 高位与 address 高 16 位零扩展。
  - scenario: S-CBO-NONZERO-FLOW
    outcome: "Sbuffer flush/empty 与 DCache 响应/错误生成"
    status: out-of-domain
    reason: >-
      由下游 Sbuffer/DCache 承接；本层只观察请求与响应输入。
  - scenario: S-CBO-WAIT-BOUNDARY
    outcome: "state1 等 empty/Sbuffer、state2 等 empty、state3 req_ready、state4 resp、state5 writeBack_ready 多拍等待与无超时"
    status: planned
  - scenario: S-CBO-WAIT-BOUNDARY
    outcome: "state1 无超时退出与多周期输入保持责任"
    status: gap
    reason: >-
      R-CBO basis=inferred/open；state1 条件不满足时无超时退出，输入保持责任方未确认；需设计/CBO 负责人合同。
  - scenario: S-FORCEWRITE-HYSTERESIS
    outcome: "validCnt 54/55/59/60 边界与多拍滞回、1 拍寄存延迟"
    status: planned
  - scenario: S-FORCEWRITE-RESET-RANGE
    outcome: "reset 清 forceWrite=0 与 validCnt 0/53/61/255 边界"
    status: planned
  - scenario: S-FORCEWRITE-RESET-RANGE
    outcome: "validCnt 合法范围 0..128 与阈值常量合同"
    status: gap
    reason: >-
      OBS-13/R-FORCEWRITE basis=inferred/open；8 位输入完整比较但上游合法范围与阈值 60/54 未确认，需上游/设计合同。
  - scenario: S-WB-MMIO-PAYLOAD
    outcome: "uncacheState4 写回 valid/robIdx/exceptionVec/debugInfo 解码与 fire 推进"
    status: planned
  - scenario: S-WB-MMIO-PAYLOAD
    outcome: "debugInfo isMMIO/isNCIO 解码合同"
    status: gap
    reason: >-
      OBS-14 basis=inferred/open；仅由 lane0 memoryType 解码，是否符合 MemToRob 合同未确认。
  - scenario: S-WB-MMIO-PAYLOAD
    outcome: "Uncache 路径硬件错误/访问错误注入"
    status: na
    reason: >-
      OBS-16：Uncache 路径无 denied/corrupt 端口，本层不适用；由 UncacheBuffer/上层承接。
  - scenario: S-WB-MMIO-PAYLOAD
    outcome: "ROB 退休与异常消费"
    status: out-of-domain
    reason: >-
      OBS-07/OBS-15：由 ROB/上层承接；本层只生成 writeBack/exceptionInfo。
  - scenario: S-WB-CBO-PAYLOAD
    outcome: "cboState5 写回 valid/robIdx/异常位/debugInfo 与 fire 回 state0"
    status: planned
  - scenario: S-WB-HOLD-CBO-EXC
    outcome: "writeBack/exceptionInfo 背压保持义务与 RTL 第二拍异常位清 0 冲突"
    status: gap
    reason: >-
      R-WB-HOLD basis=open，OBS-15；需设计/ROB 负责人判定异常位丢失是否为缺陷及上游保持责任；当前不得计为通过。
  - scenario: S-WB-HOLD-MMIO-CBO-CONFLICT
    outcome: "uncacheState3 与 CBO state4 并发响应的清除优先及写回保持"
    status: gap
    reason: >-
      R-WB-HOLD/R-EXC basis=open；state3 无条件清异常位与 CBO 并发捕获优先级未确认，需设计/ROB 合同。
  - scenario: S-EXC-CAPTURE-MAP
    outcome: "CBO state4 corrupt/denied 捕获到 exceptionVec_19/7、vaddr 零扩展、isHyper 透传、离开/复位清零"
    status: planned
  - scenario: S-EXC-CAPTURE-MAP
    outcome: "Uncache 路径 denied/corrupt 与错误响应能力边界"
    status: out-of-domain
    reason: >-
      OBS-16：DUT 无对应输入端口，由 UncacheBuffer/上层承接；本层不虚构错误注入。
  - scenario: S-EXC-STATE3-CLEAR
    outcome: "uncacheState3 并发时无条件清 hasHardwareError/hasAccessFault 的候选优先行为"
    status: planned
  - scenario: S-EXC-STATE3-CLEAR
    outcome: "state3 清异常位优先级是否符合预期"
    status: gap
    reason: >-
      R-EXC basis=inferred/open；清除优先与是否预期未确认，需设计/ROB 合同。
  - scenario: S-IDLE-PATH-GATES
    outcome: "逐路径使能门控与 hasException/vecInactive/memoryType/isCbo 边界，无对应请求或幽灵 credit"
    status: planned
  - scenario: S-IDLE-PATH-GATES
    outcome: "上游 VSQ/PSQ/UQ 字段合法域、互斥与保持责任"
    status: out-of-domain
    reason: >-
      R-DOMAIN basis=open；上游字段生产与保持由上层承接，本层只按接口角色观察与诊断。
  - scenario: S-IDLE-OUT-OF-STATE-HANDSHAKES
    outcome: "非对应状态 req_ready/idResp/resp_valid 不改变状态、不产生请求或计数"
    status: planned
  - scenario: S-DOMAIN-CONFORMANCE
    outcome: "按候选合法域生成并记录每字段来源/编码/互斥/保持窗口，DUT 接收与端口输出对照"
    status: planned
  - scenario: S-DOMAIN-CONFORMANCE
    outcome: "独立接口合同确认 memoryType/cboType/互斥/保持/ready 公平性"
    status: gap
    reason: >-
      R-DOMAIN basis=open；UTProject inspect 返回 documents={}，无 confirmed 来源；需用户提供独立接口合同并重启后再确认。
  - scenario: S-DOMAIN-UNCONFIRMED-BOUNDARIES
    outcome: "未确认编码 011/110、vecInactive/hasException 互斥、非对称 ready、背压输入变化、credit 回绕等边界"
    status: gap
    reason: >-
      R-DOMAIN basis=open；上述边界仅作诊断，不扩大合法激励；需独立合同确认后再决定是否纳入 active 场景。
scenarios:
  - id: S-RESET-IDLE
    requirement: R-RESET
    stimulus: >-
      空闲前态下由测试环境异步驱动 reset=1（覆盖时钟沿之间拉高），保持后释放；PSQ/VSQ 代理在 io_rdataDataEntries_0_* 与 io_rdataCtrlEntries_0_* 送一个合法 committed cacheable lane0 store（memoryType_0[1:0]=00、isCbo_0=0、vecInactive_0=0、cross16Byte_0=0），Sbuffer 消费者在 io_writeToSbuffer_req_0_ready 置 1。生效条件是 reset 释放后的 posedge clock。
    expected: >-
      reset=1 期间 io_writeToSbuffer_req_0/1_valid、io_toUncacheBuffer_req_valid、io_toDCache_req_valid、io_toDCache_resp_ready、io_writeBack_valid、io_exceptionInfo_valid、io_sbufferCtrl_req_flush、io_sbufferCtrl_req_forceWrite、io_toRob_mmioBusy 均为 0；组合计数输出仍按输入组合变化而非自动清零。释放后下一 posedge clock 起新事务按空闲态响应，io_writeToSbuffer_req_0_valid 在入队后下一拍出现且 payload 由输入独立计算，无旧事务请求或伪写回。
    oracle: >-
      设计规格 R-RESET（basis=open）的候选复位分支与输入历史；新事务的 addr/vaddr/data/mask/wline 由输入字段按 R-CACHE 独立计算。
    completion: >-
      Sbuffer 在 io_writeToSbuffer_req_0_valid && io_writeToSbuffer_req_0_ready 的 posedge clock 观察到新事务恰好一次且 payload 全字段匹配；同时核对 reset 期间全部寄存/状态输出为 0、无幽灵 credit/指针移动。在途取消与生效沿合同未确认前不把本场景计为 confirmed。
    status: active
  - id: S-RESET-INFLIGHT
    requirement: R-RESET
    stimulus: >-
      分别在 uncacheState 等待 idResp/resp、uncacheState=4 写回、cboState=1/2/3/4/5、hasHardwareError/hasAccessFault 非零，以及 EnterSbufferQueue 已占用 1/2 槽（io_writeToSbuffer_req_* 有未 fire 项）的前态，由测试环境异步施加 reset=1 后释放，再由 PSQ/VSQ 代理送合法新事务。
    expected: >-
      在途事务取消终态、复位生效沿、旧 credit 清零与 entries 数据不复位但 allocated=0 屏蔽输出的合同尚未独立确认；仅能候选观察 reset 后所有 valid/flush/mmioBusy/forceWrite 输出为 0 及 entries 槽不输出旧项，不能据此定义旧事务必然取消或保留。
    oracle: >-
      尚无独立依据；设计规格 R-RESET basis=open 仅给出候选复位分支，必须由设计/规格负责人提供复位取消合同后才能定义 expected。
    completion: >-
      取得独立复位合同后，在 reset 生效沿与释放后的 posedge clock 检查旧事务无伪 writeBack/请求/credit、entries 行为与新事务响应；关闭条件为负责人确认取消终态、生效沿、旧 credit 与 entries 处理。当前不声称已验证该行为。
    status: deferred
    reason: >-
      R-RESET basis=open；缺在途事务取消终态、复位生效沿、旧 credit 清零与 entries 不复位可接受性的独立合同；承接方设计/规格负责人，取得合同并补定向比较后关闭。
  - id: S-CACHE-LANE0-ALIGN
    requirement: R-CACHE
    stimulus: >-
      PSQ/VSQ 代理在 io_rdataDataEntries_0_* 与 io_rdataCtrlEntries_0_* 送 committed=1、memoryType_0[1:0]=00、isCbo_0=0、vecInactive_0=0、cross16Byte_0=0、cboStall_0=0 的 lane0 store；定向遍历 vaddr_0[3:0]=0..15，byteMask_0 取单字节/低半/高半/全 1 等边界，data_0 取各字节可区分的 128 位值，paddrHigh_0/vaddr_0[49:4] 取可区分地址；Sbuffer 在 io_writeToSbuffer_req_0_ready 置 1，并在 posedge clock 采样请求。
    expected: >-
      在 EnterSbufferQueue 接受沿后的下一拍起，io_writeToSbuffer_req_0_valid=1 且无同拍 flow-through；addr={paddrHigh_0[35:0],vaddr_0[11:4],4b0000}、vaddr={vaddr_0[49:4],4b0000}、data 为按 vaddr_0[3:0] 左旋后的 outData_0、mask=outMask_0 & (16bFFFF << vaddr_0[3:0])、wline=0。该路径不检查 dataValid/addrValid/hasException；同拍只产生该 lane 的请求。
    oracle: >-
      输入历史与独立字节/位级旋转掩码算法（等价 selectOffset=(0-vaddr_0[3:0]) mod 16 的循环右移）及 16B 对齐公式；不读取 DUT 内部 entries 作为答案。设计规格 R-CACHE basis=inferred，旋转方向/对齐语义待独立合同确认。
    completion: >-
      Sbuffer 在每个 io_writeToSbuffer_req_0_valid && ready 的 posedge clock 检查上述全字段，16 个偏移与 mask/data 边界逐项比较且每项恰好一次；核对无多余请求、无同拍输出、队列清空后 valid 撤销。实际 nodeid 由后续运行绑定。
    status: active
  - id: S-CACHE-LANE0-GATE-IGNORE
    requirement: R-CACHE
    stimulus: >-
      在 S-CACHE-LANE0-ALIGN 的合法 cacheable committed lane0 前态上，由 PSQ/VSQ 代理分别驱动 dataValid_0=0、addrValid_0=0、hasException_0=1 以及三者组合，同时保持 memoryType_0[1:0]=00、committed_0=1、vecInactive_0=0、isCbo_0=0、cross16Byte_0=0；Sbuffer ready=1。
    expected: >-
      按 R-CACHE 候选门控，这些 rdata 控制位不阻断 Sbuffer 路径：下一拍仍产生与对应合法输入相同的 io_writeToSbuffer_req_0 payload（addr/vaddr/data/mask/wline）并在握手沿被接受；若出现无请求或 payload 差异即为候选失败。hasException 与 cacheable committed 的合法域本身未确认，结果只能作候选诊断。
    oracle: >-
      输入历史与独立旋转/掩码/对齐算法；门控候选来自设计规格 R-CACHE/R-IDLE basis=inferred/open，hasException 合法域由 R-DOMAIN open 标记。
    completion: >-
      Sbuffer 在 io_writeToSbuffer_req_0 握手沿逐字段比较候选期望，并记录 hasException/dataValid/addrValid 各组合的实际响应；同时记录该组合的合法域 gap，不将候选通过计为 confirmed。
    status: active
  - id: S-LANE1-NORMAL-PAIR
    requirement: R-LANE1
    stimulus: >-
      PSQ/VSQ 代理同时驱动 lane0 与 lane1 正常 cacheable 项：memoryType_0[1:0]=memoryType_1[1:0]=00、committed_0=committed_1=1、vecInactive_0=vecInactive_1=0、isCbo_0=isCbo_1=0、cboStall_0=0、cross16Byte_0=cross16Byte_1=0、unalignStall_1=0；lane1 的 vaddr_1[3:0] 覆盖 0..15 与 byteMask_1/data_1 可区分值，lane0 满足 S-CACHE-LANE0-ALIGN；Sbuffer 两端口 ready=1。
    expected: >-
      两笔请求在下一拍由寄存 entries 输出且顺序对应入队顺序；lane1 的 addr={paddrHigh_1,vaddr_1[11:4],4b0000}、vaddr={vaddr_1[49:4],4b0000}、data 为按 lane1 vaddr_1[3:0] 左旋的 data_1、mask 为左旋后的 byteMask_1 且不再与 unalignMask 相与、wline=0；lane1 仅在 lane0 toSbufferValid_0 有效且自身条件满足时出现。
    oracle: >-
      输入历史与独立 lane1 旋转/地址/掩码算法；注意 lane1 正常路径 mask 不与 unalignMask 相与，来自设计规格 R-LANE1 basis=inferred。
    completion: >-
      Sbuffer 在 req_0/req_1 的 valid && ready 握手沿分别检查两笔 payload 与顺序，lane1 16 个偏移与 mask/data 边界逐项比较；核对无 lane1 独立于 lane0 的幽灵请求。
    status: active
  - id: S-LANE1-STALL-AND-ORDER
    requirement: R-LANE1
    stimulus: >-
      PSQ/VSQ 代理构造三类前态：1) lane1 cross16Byte_1=1 且 lane0 cross16Byte_0=0（unalignStall_1=1）；2) lane0 因 committed_0=0、vecInactive_0=1 或 cboStall_0=1 而 toSbufferValid_0=0 而 lane1 自身条件满足；3) lane0 有效且 lane1 有效；Sbuffer 两端口 ready 先保持 0 再释放。
    expected: >-
      类别 1 中 unalignStall_1 使 lane1 正常路径不有效且不产生 req_1；类别 2 中 lane1 不越过无效 lane0，不产生 req_1；类别 3 中两 lane 按入队顺序在后续拍输出，lane1 不早于 lane0。lane1 cross16Byte_1 在 lane0 cross16Byte_0=0 时被阻塞是候选行为，合同未确认部分记录 gap。
    oracle: >-
      输入历史与独立 lane1 使能条件（lane1/lane0 cacheable、isCbo、cboStall、unalignStall_1、committed/vecInactive 与 toSbufferValid_0）；设计规格 R-LANE1 basis=inferred。
    completion: >-
      在连续 posedge clock 与 req_0/req_1 握手沿检查被阻塞期间无 lane1 请求、释放后顺序与 payload 正确；记录 unalignStall_1 阻塞及 UQ 地址替换对 lane1 全部路径作用的待确认项。
    status: active
  - id: S-LANE1-UQ-ADDR-REPLACE
    requirement: R-LANE1
    stimulus: >-
      PSQ/VSQ 代理驱动合法双 lane cacheable 正常项（lane0 满足 R-CACHE），UQ 代理在 io_fromUnalignQueue_bits_sqIdx_first_flag/second_flag/value 与 io_fromUnalignQueue_valid 上分别给出：完整 8 位等于 io_rdataPtrExt_0_* 且 valid=1、value 相同但 flags 不同且 valid=1、完整不匹配且 valid=1、匹配但 valid=0；io_fromUnalignQueue_bits_paddr 取可与 lane1 自身地址区分的值；lane0 cross16Byte_0=0 与 1 两种情况均覆盖。
    expected: >-
      仅当完整 8 位 {first_flag,second_flag,value[5:0]} 相等且 io_fromUnalignQueue_valid=1 时，lane1 的 addr 被最外层替换为 io_fromUnalignQueue_bits_paddr（不论 cross16Byte_0）；否则 lane1 使用自身对齐地址或拆分第二段默认地址。value 相同而 flags 不同不得误匹配；valid=0 时不替换。
    oracle: >-
      输入历史与独立完整 8 位 SqPtr 比较及地址 mux 模型；设计规格 R-LANE1/R-SPLIT basis=inferred/open，UQ 替换是否应作用于全部 lane1 路径待确认。
    completion: >-
      在 req_1 valid && ready 握手沿检查 addr 与 vaddr/data/mask 的对应关系，覆盖匹配/失配/valid=0/1 与 cross16Byte_0=0/1；记录完整双 flag 匹配与最外层优先的实际结果，并保留合同 gap。
    status: active
  - id: S-SPLIT-SAME-PAGE
    requirement: R-SPLIT
    stimulus: >-
      PSQ/VSQ 代理送 lane0 committed=1、memoryType_0[1:0]=00、vecInactive_0=0、isCbo_0=0、cboStall_0=0、cross16Byte_0=1 的项，vaddr_0[3:0] 取 1..15；UQ 代理给出不匹配完整 8 位或 valid=0；Sbuffer 两端口 ready 均为 1，先空队列再释放。
    expected: >-
      两段在同一个 posedge clock 被 EnterSbufferQueue 接受并随后各自输出：第一段（lane0）addr={paddrHigh_0,vaddr_0[11:4],4b0000}、vaddr={vaddr_0[49:4],4b0000}、data=outData_0、mask=outMask_0 & (16bFFFF << vaddr_0[3:0])、deqPtrMove=0；第二段（lane1）addr=第一段 addr+48h10、vaddr=第一段 vaddr+50h10、data=outData_0、mask=outMask_0 & ~(16bFFFF << vaddr_0[3:0])、deqPtrMove=1；两段同拍入队且 rdata 移动只计 1。
    oracle: >-
      输入历史与独立两段地址/字节/掩码计算，及独立 2 槽队列入队/出队账本；设计规格 R-SPLIT basis=inferred/open。
    completion: >-
      Sbuffer 在两段 req 的 valid && ready 握手沿逐字段比较；核对两段同拍接受、lane0 deqPtrMove=0/lane1=1、io_rdataPtrMoveCnt 只加 1、下游 fire 后 credit 只回补 1；记录 UQ 不匹配回落同页+0x10 的 gap。
    status: active
  - id: S-SPLIT-UQ-CROSS-PAGE
    requirement: R-SPLIT
    stimulus: >-
      PSQ/VSQ 代理送 cross16Byte_0=1 的合法 lane0 项（同 S-SPLIT-SAME-PAGE），UQ 代理在 io_fromUnalignQueue_bits_sqIdx_* 给出与 io_rdataPtrExt_0_* 完整 8 位相等且 io_fromUnalignQueue_valid=1，并在 io_fromUnalignQueue_bits_paddr 给出与第一段+0x10 可区分的 48 位 paddr；另覆盖 flags 不同而 value 相同、valid=0 的失配边界。
    expected: >-
      完整 8 位匹配且 valid=1 时第二段 addr 取 io_fromUnalignQueue_bits_paddr（最外层优先），vaddr 仍为第一段 vaddr+50h10，data/mask 复用第一段 outData_0/outMask_0 拆分表达式；flags 不同或 valid=0 时不替换而回落第一段 addr+48h10。
    oracle: >-
      输入历史与独立完整 8 位 SqPtr 比较、地址优先 mux 与两段掩码算法；设计规格 R-SPLIT/R-UQREADY basis=inferred/open。
    completion: >-
      在 req_0/req_1 握手沿核对第二段 addr/vaddr/data/mask 与第一段同拍入队顺序；覆盖匹配/失配/valid 组合并记录跨页身份合同 gap；实际 nodeid 由后续运行绑定。
    status: active
  - id: S-SPLIT-CAPACITY-ATOMIC
    requirement: R-SPLIT
    stimulus: >-
      PSQ/VSQ 代理先送 1 个 cacheable 项并保持 Sbuffer 两端口 ready=0 使 EnterSbufferQueue 占用 1 槽或 2 槽；再送 cross16Byte_0=1 的合法项，随后分别将 req_0/req_1 ready 从仅一个可 fire 切换到两个都可 fire；观察顶层 req valid 与后续握手。
    expected: >-
      cross16Byte_0=1 时 toSbufferValid_0 需 dataQueue 两入口 ready 同时为 1：任一入口不可用时 lane0 valid=0 且不得只接受第一段或第二段；两入口同时可用时两段同拍入队并保持原子顺序。队列满/半满时不得出现部分拆分、丢段或重复段。
    oracle: >-
      输入历史与独立 2 槽队列模型（按顶层 req fire 与已接受项推断占用）及 R-SPLIT 两入口原子接受规则；内部 dataQueue ready 无顶层端口，只能由顶层握手后果推断（OBS-10）。
    completion: >-
      覆盖队列空/半满/满与 ready 仅一路/两路可用的前态，在 posedge clock 检查无部分段输出、两段同拍接受与最终两段完整交付；核对无丢段/重段。
    status: active
  - id: S-BP-FILL-DRAIN
    requirement: R-BACKPRESSURE
    stimulus: >-
      PSQ/VSQ 代理连续送 1/2/3 个合法 committed cacheable lane0 项，Sbuffer 消费者在 io_writeToSbuffer_req_0/1_ready 上分别施加全 0（填满 2 槽并保持）、全 1（逐拍 drain）与填满后释放的序列；记录每个入队接受拍与下游 fire 拍。
    expected: >-
      EnterSbufferQueue 为 2 槽寄存队列：入队接受后下一拍起在 req_0/req_1 可见，无同拍 flow-through；满队列时不再接受新项；全 1 时按入队顺序无丢项/重项交付；empty 后 req valid 撤销。两端口 ready 对称模式下用独立 2 槽 FIFO 模型可计算每拍输出 payload 与占用。
    oracle: >-
      输入历史、独立 2 槽 FIFO 模型与 R-BACKPRESSURE/R-CACHE 的候选队列语义（basis=open）；不读取 DUT 内部 allocated/entries。
    completion: >-
      Sbuffer 在 req valid && ready 握手沿核对每个已接受项恰好交付一次、payload 逐字段一致、顺序不变；核对满队列背压期间 valid/payload 保持与释放后 drain 完整。对称 ready 结果只作候选，不替代 R-BACKPRESSURE 合同确认。
    status: active
  - id: S-BP-SAME-CYCLE-REUSE
    requirement: R-BACKPRESSURE
    stimulus: >-
      PSQ/VSQ 代理先填满 2 个 cacheable 项且 Sbuffer ready=0；随后在同一 posedge clock 前将某一 req_ready 置 1 使已占用槽同拍 fire，同时送入第 3 个合法项；另覆盖同拍两端口 fire 与仅一个端口 fire 的情况。
    expected: >-
      同拍出队释放的槽位允许同拍入队复用：旧项在该沿交付，新项在同一沿被接受并在下一拍输出；allocated 置位（enq）优先于 deqCancel 清零；队列占用与顺序保持正确，无丢项/重项/同拍覆盖旧数据。
    oracle: >-
      独立 2 槽队列同拍 enq/deq 模型与输入历史；设计规格 R-BACKPRESSURE basis=open（同拍复用语义为候选，需 Sbuffer 合同确认）。
    completion: >-
      在复用沿与下一拍握手沿检查旧项 payload 交付、新项下一拍出现、队列最终清空；核对无气泡丢项、无旧数据覆盖新项；实际结果记录为候选。
    status: active
  - id: S-BP-ASYMMETRIC-READY
    requirement: R-BACKPRESSURE
    stimulus: >-
      在队列有 1/2 个 cacheable 项时，Sbuffer 消费者令 io_writeToSbuffer_req_0_ready=0、io_writeToSbuffer_req_1_ready=1（及反向），并保持多拍；观察 req_0/req_1 valid、payload 与后续 fire 顺序。
    expected: >-
      合同未确认：候选 RTL 可能因 deq 指针按 fire 总数推进而使未握手条目在端口间迁移、对应端口 valid 撤销；是否允许不对称 ready、是否要求 per-port valid 保持与严格先后顺序、源码低端口无效 XSError 被生成 RTL 移除是否可接受均需 Sbuffer 接口负责人确认。
    oracle: >-
      尚无独立合同；设计规格 R-BACKPRESSURE basis=open 只给出候选风险描述，不能据 RTL 现状定义正确 expected。
    completion: >-
      取得 Sbuffer 接口合同后，在每拍 posedge clock 检查 req_0/req_1 valid/payload 保持、条目迁移与顺序并补定向比较；关闭条件为合同确认 ready 模式与低端口无效约束。当前不声称已验证该行为。
    status: deferred
    reason: >-
      R-BACKPRESSURE basis=open；缺 req_0/req_1 ready 对称性、per-port valid 保持与严格先后顺序合同，以及低端口无效 XSError 被生成 RTL 移除是否可接受；承接方 Sbuffer 接口负责人。
  - id: S-WLINE-STORE
    requirement: R-WLINE
    stimulus: >-
      PSQ/VSQ 代理送普通 committed cacheable store（isCbo_0=0，cboType_0 取 0..3 任意值，cross16Byte_0=0），并另送 lane0+lane1 正常 store（isCbo_1=0）；Sbuffer 两端口 ready=1。
    expected: >-
      普通 store 的 io_writeToSbuffer_req_0_bits_wline=0；lane1 正常项 io_writeToSbuffer_req_1_bits_wline=0；请求在入队后下一拍由寄存 entries 输出，wline 不随下游 ready 改变。
    oracle: >-
      输入历史与独立 wline 判定公式 ~cross16Byte & isCbo & (&cboType)（lane0）与 lane1 正常路径 isCbo_1=0；设计规格 R-WLINE basis=inferred。
    completion: >-
      在 req_0/req_1 valid && ready 握手沿检查 wline=0 与 payload 其余字段一致；覆盖 cboType 0..3 的普通 store 与 lane1 isCbo_1=0。
    status: active
  - id: S-WLINE-CBO-ZERO
    requirement: R-WLINE
    stimulus: >-
      PSQ/VSQ 代理送 isCbo_0=1、cboType_0=2b11、memoryType_0[1:0]=00、committed_0=1、vecInactive_0=0、dataValid_0=addrValid_0=1、hasException_0=0 的 CBO.zero 项；先确保 cboState 从 0 进入 state1 且 dataQueue_empty=1，Sbuffer req_0 ready=1；观察 state1 写请求与后续 state2 flush。
    expected: >-
      在 cboState==1 且 dataQueue_empty 时 lane0 被接受，io_writeToSbuffer_req_0_bits_wline=1；lane0 deqPtrMove=0，pipelineConnectFireNum=0，因此该入队不使 io_rdataPtrMoveCnt 增加；随后下一状态 io_sbufferCtrl_req_flush=1（state2），等待 empty 后进入 state5 写回。
    oracle: >-
      独立 CBO zero 流程模型与 wline 判定 isCbo & (&cboType)；设计规格 R-WLINE/R-CBO basis=inferred/open，cboType 2 位编码待独立合同确认（OBS-01）。
    completion: >-
      在 req_0 握手沿检查 wline=1、addr/vaddr/data/mask 与 payload 一致；核对入队拍 io_rdataPtrMoveCnt 不因 headIsCboZero 计 1、后续 flush 电平与 writeBack fire 顺序；编码合同 gap 保留。
    status: active
  - id: S-WLINE-CBO-NONZERO
    requirement: R-WLINE
    stimulus: >-
      PSQ/VSQ 代理分别送 isCbo_0=1、cboType_0=0/1/2、dataValid_0=addrValid_0=1、hasException_0=0、committed_0=1 的 CBO 项；Sbuffer ready=1，观察是否产生 writeToSbuffer 请求与 wline。
    expected: >-
      CBO 非 zero 在 state0 进入 state2 flush，不满足 Sbuffer 路径（cboStall_0=1），因此不产生 io_writeToSbuffer_req_0_valid，也无 wline 请求；随后 io_sbufferCtrl_req_flush=1 并走 DCache req/resp 流程。
    oracle: >-
      输入历史与独立 CBO 非 zero 流程模型（cboType!=2b11）；设计规格 R-WLINE/R-CBO basis=inferred/open。
    completion: >-
      在多个 posedge clock 检查 req_0/req_1 valid 始终为 0、flush 电平与 DCache req 后续出现；记录 CBO 非 zero 下 wline 路径不适用，不据此声称 wline 表达式已验证。
    status: active
  - id: S-WLINE-CROSS16-CBOZERO
    requirement: R-WLINE
    stimulus: >-
      PSQ/VSQ 代理送 isCbo_0=1、cboType_0=2b11、cross16Byte_0=1、committed_0=1、memoryType_0[1:0]=00、vecInactive_0=0、dataValid_0=addrValid_0=1、hasException_0=0 的组合；先使 cboState 进入 state1 且 dataQueue_empty=1，Sbuffer 两端口 ready=1，并观察两段请求与后续 fire/credit。
    expected: >-
      合同未确认：候选 RTL 下 wline=~cross16Byte_0 & isCbo_0 & (&cboType_0)=0，headIsCboZero=1 使 pipelineConnectFireNum=0 而 rdata 不移动；但 cross16Byte_0 与 CBO.zero 组合合法性、lane1 deqPtrMove 与下游 fire 的 credit 影响未确认，不能定义完整正确 expected。
    oracle: >-
      尚无独立 CBO/cross-page 合同；设计规格 R-WLINE/R-SPLIT basis=open，OBS-01/OBS-11 标记编码与 credit 观察缺口。
    completion: >-
      取得独立 CBO 编码与跨页合同后，在 req_0/req_1 握手沿与下游 fire 拍检查 wline、rdataPtrMoveCnt、credit 回补与 deqPtrMove 后果；关闭条件为合同确认组合合法性及 credit 语义。当前不声称已验证该行为。
    status: deferred
    reason: >-
      R-WLINE/R-SPLIT basis=open，OBS-01/OBS-11；cross16Byte_0 与 CBO.zero 组合合法性及 lane1 deqPtrMove/credit 影响未确认；承接方设计/CBO 负责人，取得独立 CBO 与跨页合同后补定向比较。
  - id: S-CREDIT-DEQ-BOUNDARY
    requirement: R-CREDIT
    stimulus: >-
      PSQ/VSQ 代理在 io_deqCtrlEntries_0/1_*、io_deqDataEntries_0/1_* 与 io_deqPtrExt_0/1_* 上构造 deq 项：先用合法 rdata cacheable store 入队并由 Sbuffer 在 req 握手沿 fire 回补 deqPtrMove 使 sbufferCreditCount 到达 0/1/>=2 边界；再分别驱动 uses_0/uses_1（memoryType[1:0]=00 且 isCbo=0 且 vecInactive=0）、committed、handleFinish、vecInactive 组合，覆盖 deqPtrExt_0/1 的 8 位 {first_flag,second_flag,value[5:0]} 在 0x3F/0x40/0xFF 附近取值及同拍 deqPtrMove 回补。
    expected: >-
      组合拍 io_sqDeqCnt=deqMask_0+deqMask_1；deqMask_0 仅在 committed_0 且（uses_0 ? credit!=0 : handleFinish_0|vecInactive_0）时为 1；deqMask_1 还依赖 deqMask_0、committed_1 且 uses_0&uses_1 时 credit>=2；io_deqPtrExtNext_0/1 分别等于各自 8 位 SqPtr 加 deqCount 后按 8 位截断；sbufferCreditCount 按 7 位模 128 同沿加 deqPtrMove_0+deqPtrMove_1 减已消费 credit；deqMask 不看 dataValid/addrValid/hasException。
    oracle: >-
      独立 7 位 credit 生命周期账本与 8 位 SqPtr 算术模型，按公开 Sbuffer fire 事件回补、按输入控制位消费；设计规格 R-CREDIT basis=inferred/open，credit 无导出端口（OBS-11）只能经 deqMask/deqCount 后续行为间接观察。
    completion: >-
      在每个 posedge clock 比较 io_sqDeqCnt 与 io_deqPtrExtNext_0/1，覆盖 credit 0/1/>=2、uses 组合、lane1 需 credit>=2 与同拍回补消费；核对无提前/重复 credit 消费、无幽灵 deq 计数。credit 7 位回绕/下溢与无端口观察限制记录 gap。
    status: active
  - id: S-CREDIT-DEQ-INDEPENDENCE
    requirement: R-CREDIT
    stimulus: >-
      固定合法 deq 侧输入使 deqMask_0/deqMask_1 处于可判定状态（如 committed=1、uses=1、credit>=2），由 PSQ/VSQ 代理改变 rdata 侧的 dataValid_0/addrValid_0/hasException_0 与 rdata 其他控制位，而保持 io_deqCtrlEntries_* 与 io_deqDataEntries_* 不变；观察组合 io_sqDeqCnt/io_deqPtrExtNext_*。
    expected: >-
      deqMask 与 io_sqDeqCnt/io_deqPtrExtNext_0/1 仅随 deq 侧控制位、credit 与 deqPtrExt 变化，不随 rdata 的 dataValid/addrValid/hasException 改变；无额外 deq 计数或幽灵请求。
    oracle: >-
      输入历史与独立 R-CREDIT 使能表；设计规格 R-CREDIT basis=inferred。
    completion: >-
      在每拍 posedge clock 比较改变 rdata 门控字段前后 io_sqDeqCnt 与 deqPtrExtNext 完全一致；记录 rdata 门控与 deq 计数独立的结果。
    status: active
  - id: S-CREDIT-WRAP-DOMAIN
    requirement: R-CREDIT
    stimulus: >-
      构造连续多次合法 Sbuffer fire 回补 deqPtrMove 使 sbufferCreditCount 接近并跨越 7 位上限/下限（含同拍消费与回补），以及 deqMask_0/1 在 credit 边界同时消费；观察后续 deqMask 允许/禁止模式与 io_sqDeqCnt。
    expected: >-
      合同未确认：候选 RTL 对 sbufferCreditCount 做 7 位截断、无饱和/下溢保护；7 位模 128 回绕、下溢后的可见行为与并发计数上限是否满足上层 credit 合同需设计负责人确认，当前不能定义合法 expected。
    oracle: >-
      尚无独立 credit 合同；设计规格 R-CREDIT/OBS-11 仅给出候选 7 位截断描述，不能据 RTL 现状定义正确 expected。
    completion: >-
      取得独立 credit 合同后，通过后续 deqMask/io_sqDeqCnt 间接观察回绕/下溢并补定向比较；关闭条件为确认模语义、饱和/下溢处理与并发上限。当前不声称已验证该行为。
    status: deferred
    reason: >-
      R-CREDIT basis=inferred/open，OBS-11；7 位 credit 回绕/下溢保护与合法并发上限未确认；承接方设计负责人，取得 credit 合同并建立间接可观察性证明后关闭。
  - id: S-RDATAMOVE-SBUF-ENQ
    requirement: R-RDATAMOVE
    stimulus: >-
      PSQ/VSQ 代理送合法 cacheable committed rdata 项：单 lane0、双 lane 正常、cross16Byte_0=1 拆分与 CBO.zero（headIsCboZero=1）分别覆盖；Sbuffer 两端口 ready 先 0 后 1，记录入队接受沿（EnterSbufferQueue 接受 toSbufferValid 的 posedge）与下游 req fire 沿。
    expected: >-
      组合 io_rdataPtrMoveCnt 的 P 项统计进入 EnterSbufferQueue 的接受事件：lane0 单 lane 计 1、双 lane 正常最多计 2、cross16Byte 拆分只计 lane0 1 次、headIsCboZero 时 pipelineConnectFireNum=0 计 0；下游 req fire 不在同一拍计入 P，只通过 deqPtrMove 在后续拍回补 credit；A 与 C/B/P 在合法域下互斥。
    oracle: >-
      独立事件模型按输入与下游 ready 判定入队接受，逐拍计算 P 与总 io_rdataPtrMoveCnt；区分入队接受与下游 fire；设计规格 R-RDATAMOVE basis=inferred/open。
    completion: >-
      在每拍 posedge clock 比较 io_rdataPtrMoveCnt，覆盖单/双 lane、拆分、CBO.zero 与下游 fire 拍差；核对拆分只计 1、无重复计数；记录入队接受与 fire 的拍差结果。
    status: active
  - id: S-RDATAMOVE-COMPLETE-A
    requirement: R-RDATAMOVE
    stimulus: >-
      分别构造：1) NC 请求在 state1 被接受进入 state2 后，UncacheBuffer 在 state2 返回 idResp_valid=1 且 is2lq=0；2) state2 返回 is2lq=1；3) MMIO/CBO 到达 writeBack_valid=1 且 writeBack_ready 先 0 后 1；4) 非 state2 的 idResp_valid=1 与 writeBack_valid=0；观察组合 io_rdataPtrMoveCnt 与 io_sqDeqCnt。
    expected: >-
      A 项在 uncacheState==2 且 idResp_valid=1 且 ~is2lq 的单拍计 1；is2lq=1 不计；writeBack_ready && writeBack_valid 的 fire 拍计 1，ready=0 不计；非 state2 idResp 无计数；A 与 C/B/P 合法域下不同时发生；rdata 与 deq 指针计数独立。
    oracle: >-
      独立事件模型按输入与状态可见事件逐拍计算 A；设计规格 R-RDATAMOVE basis=inferred/open。
    completion: >-
      在 idResp_valid 拍与 writeBack fire 拍比较 io_rdataPtrMoveCnt 与独立模型，覆盖 is2lq=0/1、ready=0/1 与非 state2 输入；核对无伪计数与无状态推进。
    status: active
  - id: S-RDATAMOVE-INACTIVE-PREFIX
    requirement: R-RDATAMOVE
    stimulus: >-
      PSQ/VSQ 代理构造 lane0 仅 vecInactive、lane1 仅 vecInactive、双 lane 同时 vecInactive 的 committed 项，分别覆盖 EnterSbufferQueue 空（dataQueue_empty=1）与非空（dataQueue_empty=0）前态；同时送合法后续活跃项检查前缀推进。
    expected: >-
      C=rdataPtrVectorInactiveValid_0=committed_0 & dataQueue_empty & vecInactive_0；B=committed_1 & dataQueue_empty & vecInactive_1 & (C | pipelineConnectFireNum[0])；因此仅 lane0 inactive 在空队列计 1、双 inactive 在空队列计 2、仅 lane1 inactive 无 C/P 时计 0、队列非空时 inactive 前缀不计；无 Sbuffer 请求，io_sqDeqCnt 按 deq 侧规则独立。
    oracle: >-
      独立 C/B 前缀规则与输入历史；设计规格 R-RDATAMOVE/R-VECINACTIVE basis=inferred/open。
    completion: >-
      在每拍 posedge clock 比较 io_rdataPtrMoveCnt，覆盖单/双/仅 lane1 与空/非空前态；核对无 Sbuffer 请求与无重复计数；记录 lane1 前缀依赖 lane0 的候选行为。
    status: active
  - id: S-UQREADY-MATCH-MISMATCH
    requirement: R-UQREADY
    stimulus: >-
      PSQ/VSQ 代理设置 io_deqPtrExt_0_* 与 deq 侧控制位使 deqCount=0/1/2；UQ 代理在 io_fromUnalignQueue_bits_sqIdx_* 给出完整 8 位相等、value 相同但 flags 不同、value 不同，以及 io_fromUnalignQueue_valid=0/1 的组合；观察组合 io_fromUnalignQueue_ready 与 UQ 侧 valid&&ready 握手。
    expected: >-
      io_fromUnalignQueue_ready = (完整 8 位 {first_flag,second_flag,value[5:0]} 相等) & (|deqCount)，为组合输出；不依赖 io_fromUnalignQueue_valid；匹配且 deqCount!=0 时为 1，否则为 0；UQ 仅在 valid&&ready 的 posedge 被消费，DUT 不存储 UQ 条目。
    oracle: >-
      独立完整 8 位 SqPtr 比较与 deqCount 非零条件；设计规格 R-UQREADY basis=inferred/open，sqIdx 完整双 flag 语义与消费规则待合同确认。
    completion: >-
      在组合拍与 posedge clock 比较 io_fromUnalignQueue_ready，覆盖匹配/flag 失配/value 失配、deqCount 0/1/2 与 valid=0/1；核对 ready 不依赖 valid 且无越界消费。
    status: active
  - id: S-VECINACTIVE-PREFIX
    requirement: R-VECINACTIVE
    stimulus: >-
      PSQ/VSQ 代理送 committed=1、vecInactive=1 的 lane0 仅 inactive、lane1 仅 inactive、双 lane inactive 项，并与前后活跃 cacheable 项交替；覆盖 dataQueue 空/非空、committed=0/1；观察 Sbuffer 请求、io_toUncacheBuffer_req_valid、io_toDCache_req_valid、io_sbufferCtrl_req_flush、io_rdataPtrMoveCnt 与 io_sqDeqCnt。
    expected: >-
      vecInactive 使 toSbufferValid_0/正常 lane1 不产生 Sbuffer 请求；在无特殊路径触发且 dataQueue 空时 C/B 前缀按 R-RDATAMOVE 规则计数（仅 lane0=1、双 lane=2、仅 lane1=0）；deq 侧 vecInactive 使 usesCredit=0 并允许 deqMask 由 vecInactive 条件置位；非 cacheable/CBO 入口未检查 vecInactive 的重叠行为另列 gap。
    oracle: >-
      独立前缀计数与 R-VECINACTIVE 使能表；设计规格 R-VECINACTIVE basis=inferred/open。
    completion: >-
      在每拍 posedge clock 比较 io_rdataPtrMoveCnt 与 io_sqDeqCnt，核对无 Sbuffer 请求、单/双/仅 lane1 计数与不重复计数；记录 vecInactive 与 Uncache/CBO 重叠合法域 gap。
    status: active
  - id: S-VECINACTIVE-OVERLAP
    requirement: R-VECINACTIVE
    stimulus: >-
      在 vecInactive_0=1 的 committed 项上同时满足 Uncache 入口（memoryType_0[1:0]!=00、isCbo_0=0、dataValid_0=addrValid_0=1、hasException_0=0）或 CBO 入口（isCbo_0=1、dataValid_0=addrValid_0=1、hasException_0=0），由 PSQ/VSQ 代理在端口送字段；仅作诊断，不扩展为合法随机域。
    expected: >-
      合同未确认：候选 RTL 的 Uncache/CBO 入口不检查 vecInactive，可能同时产生 toUncache/DCache 路径；合法域是否要求 vecInactive 与 dataValid/addrValid/特殊路径互斥未确认，当前不能定义正确 expected。
    oracle: >-
      尚无独立合法域合同；设计规格 R-VECINACTIVE/R-DOMAIN basis=open 仅记录重叠风险，不能据 RTL 现状定义 expected。
    completion: >-
      取得上游/设计合法域合同后，按合同决定是否将重叠组合列为合法反例或禁止输入，并补对应定向比较；关闭条件为确认 vecInactive 与 dataValid/addrValid/特殊路径互斥。当前不声称已验证该行为。
    status: deferred
    reason: >-
      R-VECINACTIVE/R-DOMAIN basis=open；vecInactive 与 dataValid/addrValid/Uncache/CBO 入口互斥合法域未确认；承接方需求/设计/上游接口负责人，确认互斥后关闭。
  - id: S-UNCACHE-REQ-FIELDS
    requirement: R-UNCACHE
    stimulus: >-
      PSQ/VSQ 代理在 io_rdataDataEntries_0_* 与 io_rdataCtrlEntries_0_* 送非 cacheable 非 CBO 项：memoryType_0 取候选合法 001/010/101/111（另以 011/110 作诊断边界），isCbo_0=0、dataValid_0=addrValid_0=1、hasException_0=0、committed_0=1、vecInactive_0=0；vaddr_0[3]=0/1，paddrHigh_0/vaddr_0/data_0/byteMask_0 取可区分值；VSQ 代理送 io_fromVirtualStoreQueue_headRobIdx_*，PSQ 代理送 io_rdataPtrExt_0_*；UncacheBuffer 在 io_toUncacheBuffer_req_ready 先 0 后 1 握手。
    expected: >-
      入口条件在 posedge clock 采样后进入 uncacheState=1；下一拍 io_toUncacheBuffer_req_valid=1 且 payload 组合取自当前输入：robIdx=fromVirtualStoreQueue_headRobIdx_*，addr={paddrHigh_0[35:0],vaddr_0[11:0]}，vaddr=vaddr_0[49:0]，data=vaddr_0[3]?outData_0[127:64]:outData_0[63:0]，mask=vaddr_0[3]?outMask_0[15:8]:outMask_0[7:0]，id={1b0,rdataPtrExt_0_value[5:0]}（丢弃双 flag），nc=memoryType_0[0]&~memoryType_0[1]，memBackTypeMM=~memoryType_0[2]。
    oracle: >-
      输入历史与独立字段宽度/拼接/半字选择/7 位 id 截断模型；设计规格 R-UNCACHE basis=inferred/open，OBS-03/OBS-04 标记 id 与地址合同缺口。
    completion: >-
      UncacheBuffer 在 io_toUncacheBuffer_req_valid && ready 的 posedge clock 逐字段比较 payload，覆盖 001/010/101/111、vaddr[3]=0/1、ready 背压与 id 高位补 0；核对 state1 握手后下一拍离开 state1；保留 id 7 位与地址拼接 gap，不虚构 UncacheBuffer 内部响应。
    status: active
  - id: S-UNCACHE-ENTRY-GATE
    requirement: R-UNCACHE
    stimulus: >-
      PSQ/VSQ 代理逐项破坏或满足 Uncache 入口条件：uncacheState==0、memoryType_0[1:0]!=00、isCbo_0=0、dataValid_0&addrValid_0、~hasException_0、committed_0，并额外令 vecInactive_0=1 观察候选未门控行为；UncacheBuffer req_ready=1。
    expected: >-
      仅当上述入口条件（除 vecInactive 外）满足且 uncacheState==0 时下一拍进入 state1 并出现 io_toUncacheBuffer_req_valid=1；任一条件失败时不进入 state1、不产生请求。vecInactive_0=1 时候选 RTL 仍可能进入 state1，但该重叠合法域待确认，只作候选诊断。
    oracle: >-
      输入历史与独立入口门控表；设计规格 R-UNCACHE/R-IDLE basis=inferred/open。
    completion: >-
      在入口采样沿后的 posedge clock 检查 req_valid 与后续状态可见效果，覆盖每项门控失败与 vecInactive 候选；记录无幽灵请求与 vecInactive 域 gap。
    status: active
  - id: S-UNCACHE-BACKPRESSURE-HOLD
    requirement: R-UNCACHE
    stimulus: >-
      使合法 Uncache 项进入 state1 后，UncacheBuffer 令 io_toUncacheBuffer_req_ready=0 持续 1/2/多拍，期间 PSQ/VSQ 代理保持 rdata lane0 字段、io_fromVirtualStoreQueue_headRobIdx_* 与 io_rdataPtrExt_0_* 稳定；随后 ready=1 完成握手；覆盖 NC 与 MMIO 两类项。
    expected: >-
      state1 期间 io_toUncacheBuffer_req_valid 由状态保持为 1，payload 在输入稳定前提下保持稳定；ready=1 的 posedge clock 完成唯一一次握手并进入对应 state2/state3；无重复请求、无提前离开 state1。
    oracle: >-
      独立 uncache FSM 与输入历史；设计规格 R-UNCACHE basis=inferred/open，payload 组合直通与上游保持责任待确认。
    completion: >-
      在每拍 posedge clock 检查 req_valid 与 payload 稳定，握手沿核对恰好一次请求与下一状态可见效果；记录稳定输入下的保持结果，并将上游变化场景留给 deferred 项。
    status: active
  - id: S-UNCACHE-PAYLOAD-CHANGE
    requirement: R-UNCACHE
    stimulus: >-
      在 uncacheState=1 且 io_toUncacheBuffer_req_ready=0 背压期间，由 PSQ/VSQ 代理改变 rdata lane0 字段、io_fromVirtualStoreQueue_headRobIdx_* 或 io_rdataPtrExt_0_*，观察 io_toUncacheBuffer_req_bits_* 是否随输入组合变化。
    expected: >-
      合同未确认：候选 RTL 的 payload 为组合直通、无专用保持寄存器；上游在背压期间是否必须保持输入稳定、变化时 payload 跟随是否可接受尚未确认，不能定义正确 expected。
    oracle: >-
      尚无独立接口合同；设计规格 R-UNCACHE basis=open 仅记录组合直通与保持责任待确认。
    completion: >-
      取得上游接口合同后，定义背压期间输入保持责任并补定向比较；关闭条件为合同确认 payload 保持方与变化时的期望。当前不声称已验证该行为。
    status: deferred
    reason: >-
      R-UNCACHE basis=open；state1 背压下上游输入变化时 payload 组合直通、保持责任方未确认；承接方需求/上游接口负责人，取得接口合同后关闭。
  - id: S-NC-IDRESP-COMPLETE
    requirement: R-NC
    stimulus: >-
      PSQ/VSQ 代理送 memoryType_0 使 isNC=1（memoryType_0[0]&~memoryType_0[1]=1，如 001/101）、isCbo_0=0、dataValid_0=addrValid_0=1、hasException_0=0、committed_0=1 的项；UncacheBuffer 在 io_toUncacheBuffer_req_ready=1 的 posedge 接受 state1 请求进入 state2，随后在 state2 分别返回 io_toUncacheBuffer_idResp_valid=1 且 is2lq=1，再返回 is2lq=0；观察 io_toRob_mmioBusy、io_toUncacheBuffer_req_valid、io_rdataPtrMoveCnt 与 io_writeBack_valid。
    expected: >-
      state1 握手沿进入 uncacheState=2；state2 中 req_valid=0、mmioBusy=1；is2lq=1 的 idResp 不结束且 io_rdataPtrMoveCnt 不增加；is2lq=0 的 idResp 在组合拍使 io_rdataPtrMoveCnt 计 1，并在该 posedge 后回到 state0、mmioBusy=0；NC 路径不产生 writeBack_valid。
    oracle: >-
      独立 uncache FSM 模型与输入历史；设计规格 R-NC/R-RDATAMOVE basis=inferred/open。
    completion: >-
      在 state1 握手沿、state2 idResp 组合拍与下一 posedge 检查 mmioBusy、req_valid、io_rdataPtrMoveCnt 与无 writeBack；覆盖 is2lq=1/0 顺序并核对恰好一次完成、rdata 移动计 1。
    status: active
  - id: S-NC-WAIT-AND-STRAY-IDRESP
    requirement: R-NC
    stimulus: >-
      NC 请求在 state1 被接受后保持 io_toUncacheBuffer_idResp_valid=0 持续多拍；另在 state0、state1、state3、state4 注入 io_toUncacheBuffer_idResp_valid=1（is2lq=0/1 均覆盖），并在 state2 保持 idResp_valid=1 多拍观察退出后下一拍行为。
    expected: >-
      state2 无 idResp 时保持 state2：mmioBusy=1、req_valid=0、io_rdataPtrMoveCnt 不因等待增加、无 writeBack；非 state2 的 idResp_valid 不改变状态或计数；state2 收到 is2lq=0 后下一拍回 state0，后续多余 idResp 无副作用。
    oracle: >-
      独立 uncache FSM 模型与输入历史；设计规格 R-NC/R-IDLE basis=inferred/open。
    completion: >-
      在每拍 posedge clock 检查 state2 等待期间输出与计数稳定，非对应状态 idResp 无状态/计数/请求副作用；覆盖无响应等待与多余脉冲。
    status: active
  - id: S-MMIO-RESP-WB
    requirement: R-MMIO
    stimulus: >-
      PSQ/VSQ 代理送 memoryType_0 使 isNC=0（如 010/111，另以 011/110 诊断边界）、isCbo_0=0、dataValid_0=addrValid_0=1、hasException_0=0、committed_0=1 的 MMIO 项；UncacheBuffer 在 req_ready=1 的 posedge 接受 state1 请求进入 state3，延迟 0/1/2 拍后令 io_toUncacheBuffer_resp_valid=1（无 ready 输出，posedge 采样）；到达 state4 后写回消费者令 io_writeBack_ready=0 持续 0/1/2 拍再置 1；VSQ 代理送 io_fromVirtualStoreQueue_headRobIdx_*，rdata lane0 提供 debugInfo 所需 memoryType。
    expected: >-
      state1 握手后进入 state3（mmioBusy=1、req_valid=0）；resp_valid 在 state3 被 posedge 采样后下一拍进入 state4，io_writeBack_valid=1 且 io_exceptionInfo_valid=1；state4 在 writeBack_ready && writeBack_valid 的 posedge 完成 fire，下一拍回 state0 且 io_rdataPtrMoveCnt 在该 fire 拍计 1；state3 无条件清 hasHardwareError/hasAccessFault；MMIO 路径无 denied/corrupt 输入。
    oracle: >-
      独立 uncache FSM、写回 payload 解码（robIdx、debugInfo_isMMIO=memoryType_0[1]、isNCIO=memoryType_0[0]&~memoryType_0[1]）与输入历史；设计规格 R-MMIO/R-WB/R-EXC basis=inferred/open。
    completion: >-
      在 req 握手沿、resp 采样后下一拍、writeBack fire 拍与回 state0 拍检查 valid/bits/mmioBusy/rdataPtrMoveCnt；覆盖延迟 resp 与 0/1/2 拍 writeBack 背压；背压保持与异常位清除 gap 保留，不把背压场景写成 PASS。
    status: active
  - id: S-MMIOBUSY-SCOPE
    requirement: R-MMIOBUSY
    stimulus: >-
      PSQ/VSQ 代理依次驱动空闲、NC state1/state2、MMIO state1/state3/state4、完成后空闲，并在每拍观察 io_toRob_mmioBusy 与公开 req/resp/writeBack 事件的相对拍；覆盖 NC 与 MMIO 两类请求。
    expected: >-
      io_toRob_mmioBusy=|uncacheState：uncacheState 为 state1/2/3/4 任一非空闲态时为 1，回到 state0 时为 0；该信号同时覆盖 NC 与 MMIO，而不是仅 MMIO；入口握手后下一拍为 1，state0 后下一拍为 0。NC 是否应计入 mmioBusy 的 ROB 合同未确认，记录 gap。
    oracle: >-
      独立 uncacheState 非零模型与输入历史；设计规格 R-MMIOBUSY/OBS-12 basis=inferred/open。
    completion: >-
      在每拍 posedge clock 比较 io_toRob_mmioBusy 与独立状态模型，覆盖 NC/MMIO 全流程与完成后；记录 NC 覆盖范围的合同 gap，不把名称当作合同。
    status: active
  - id: S-CBO-ZERO-FLOW
    requirement: R-CBO
    stimulus: >-
      PSQ/VSQ 代理送 isCbo_0=1、cboType_0=2b11、memoryType_0[1:0]=00、committed_0=1、vecInactive_0=0、dataValid_0=addrValid_0=1、hasException_0=0 的 CBO.zero 项；Sbuffer req_0 ready=1 且初始 dataQueue_empty=1；Sbuffer 控制消费者令 io_sbufferCtrl_resp_empty=1；写回消费者令 io_writeBack_ready=1。
    expected: >-
      state0 入口采样后进入 state1；state1 中 dataQueue_empty=1 允许 Sbuffer 路径，lane0 入队时 wline=1，接受沿后下一拍进入 state2；state2 输出 io_sbufferCtrl_req_flush=1，仅在 io_sbufferCtrl_resp_empty & dataQueue_empty 时下一拍进入 state5（cboType=2b11）；state5 输出 io_writeBack_valid=1，writeBack fire 后下一拍回 state0；cboState 3 位中 6/7 不可达。
    oracle: >-
      独立 CBO zero 流程模型与输入历史；设计规格 R-CBO/R-WLINE basis=inferred/open，OBS-01 编码合同 gap 保留。
    completion: >-
      在每拍 posedge clock 检查 state1 写请求 wline=1、state2 flush 电平、state5 writeBack_valid 与 fire 回 state0；核对无多余请求、无 mmioBusy（仅 uncache 路径）；记录编码与输入保持 gap。
    status: active
  - id: S-CBO-NONZERO-FLOW
    requirement: R-CBO
    stimulus: >-
      PSQ/VSQ 代理分别送 isCbo_0=1、cboType_0=0/1/2、dataValid_0=addrValid_0=1、hasException_0=0、committed_0=1 的 CBO 项；Sbuffer 控制消费者令 io_sbufferCtrl_resp_empty=1；DCache 在 io_toDCache_req_ready 上先背压后置 1，在 io_toDCache_resp_ready=1 时返回 io_toDCache_resp_valid=1 与 corrupt/denied 组合；写回消费者令 io_writeBack_ready 先 0 后 1。
    expected: >-
      state0 入口后直接进入 state2（flush=1，等待 resp_empty & dataQueue_empty），随后进入 state3：io_toDCache_req_valid=1、opcode={1b0,cboType_0}、address={16h0000,paddrHigh_0[35:0],vaddr_0[11:0]}；req_ready 握手沿进入 state4（io_toDCache_resp_ready=1）；resp_valid & resp_ready 采样沿进入 state5 并捕获 corrupt/denied；state5 writeBack_valid=1，fire 后回 state0；rdata 输入在流程中保持稳定。
    oracle: >-
      独立 CBO 非 zero 状态流、DCache 请求字段与异常捕获模型；设计规格 R-CBO/R-EXC basis=inferred/open，OBS-01/OBS-06 编码与零扩展 gap 保留。
    completion: >-
      在 flush、DCache req 握手、resp 采样、writeBack fire 各沿检查状态可见输出与 payload，覆盖 cboType 0/1/2 与 req/resp/wb 背压；核对无提前跳转、无幽灵请求；记录编码/零扩展与下游响应 out-of-domain。
    status: active
  - id: S-CBO-WAIT-BOUNDARY
    requirement: R-CBO
    stimulus: >-
      在 CBO zero 与非 zero 流程中分别制造等待边界：state1 令 dataQueue_empty=0 或 memoryType_0[1:0]!=00/vecInactive_0=1 使 Sbuffer 路径不满足；state2 令 io_sbufferCtrl_resp_empty=0 或 dataQueue_empty=0；state3 令 io_toDCache_req_ready=0；state4 令 io_toDCache_resp_valid=0；state5 令 io_writeBack_ready=0；各等待持续 1/2/多拍。
    expected: >-
      各状态在等待条件不满足时保持当前状态：state1 不进入 state2、state2 flush 电平保持且不进入后续、state3 req_valid 保持、state4 resp_ready 保持、state5 writeBack_valid 保持；无超时自动退出、无跳过状态的请求/写回。state1 条件永久不满足时可能卡死，合同未确认，记录 gap。
    oracle: >-
      独立 CBO 状态转移与等待条件模型；设计规格 R-CBO/R-WB-HOLD basis=inferred/open。
    completion: >-
      在每拍 posedge clock 检查各状态可见输出在等待期间保持、释放后按正确顺序推进；覆盖 1/2/多拍等待；记录 state1 无超时/输入保持 gap 与背压写回 gap。
    status: active
  - id: S-FORCEWRITE-HYSTERESIS
    requirement: R-FORCEWRITE
    stimulus: >-
      PSQ/VSQ 代理在 io_validCnt 上按 posedge clock 序列驱动 0、53、54、55、59、60、61 及回退 59、55、54、53，并覆盖同值多拍与 54->55->59->60->59->55->54 连续跨越；观察下一拍 io_sbufferCtrl_req_forceWrite。
    expected: >-
      io_sbufferCtrl_req_forceWrite 为 1 位寄存输出：每拍下一值=(io_validCnt>8h3B)|((io_validCnt>8h36)&旧值)，即 validCnt>=60 置 1、55<=validCnt<=59 保持旧值、validCnt<=54 清 0；相对输入延迟 1 拍；无范围检查或饱和。
    oracle: >-
      独立滞回参考 next=(validCnt>59)|(validCnt>54 & old) 与输入序列；设计规格 R-FORCEWRITE basis=inferred/open，阈值与合法范围待合同确认。
    completion: >-
      在每拍 posedge clock 比较 io_sbufferCtrl_req_forceWrite 与独立滞回模型，覆盖 54/55/59/60 边界、同值多拍与跨阈值往返；记录 1 拍延迟与阈值结果，合法范围 gap 保留。
    status: active
  - id: S-FORCEWRITE-RESET-RANGE
    requirement: R-FORCEWRITE
    stimulus: >-
      先令 io_validCnt>=60 使 io_sbufferCtrl_req_forceWrite=1，再施加 reset=1 并释放；另在释放后驱动 io_validCnt=0、53、61、255 与 128 边界，观察下一拍寄存输出；覆盖 reset 与时钟沿之间异步拉高。
    expected: >-
      reset 异步清零 io_sbufferCtrl_req_forceWrite=0；释放后按滞回公式从旧值 0 重新计算；validCnt=0/53 时输出 0，61/255 时输出 1；8 位输入完整比较，不限制 0..128。
    oracle: >-
      独立滞回参考与 reset 初值 0；设计规格 R-FORCEWRITE/OBS-13 basis=inferred/open。
    completion: >-
      在 reset 期间与释放后各 posedge clock 比较寄存输出，覆盖 reset 清 0 与 0/53/61/255/128 边界；记录合法范围与阈值常量合同 gap。
    status: active
  - id: S-WB-MMIO-PAYLOAD
    requirement: R-WB
    stimulus: >-
      PSQ/VSQ 代理经合法 MMIO 项使 uncacheState 到达 4；VSQ 代理在 io_fromVirtualStoreQueue_headRobIdx_* 送可区分 robIdx，rdata lane0 的 memoryType_0 分别取 010/111/001 等以区分 debugInfo_isMMIO/isNCIO；写回消费者令 io_writeBack_ready=0 持续 1/2 拍再置 1，并观察 io_writeBack_* 与 io_exceptionInfo_*。
    expected: >-
      writeBackValid=(uncacheState==4)|(cboState==5)=1 时 io_writeBack_valid=1、io_exceptionInfo_valid=1；bits_robIdx_flag/value/isFormer 等于 fromVirtualStoreQueue_headRobIdx_*；bits_exceptionVec_19=hasHardwareError、bits_exceptionVec_7=hasAccessFault；bits_debugInfo_isMMIO=memoryType_0[1]、bits_debugInfo_isNCIO=memoryType_0[0]&~memoryType_0[1]；仅在 writeBack_ready && writeBack_valid 的 posedge 下一拍回 state0，fire 拍 io_rdataPtrMoveCnt 计 1；payload 无专用保持寄存器。
    oracle: >-
      独立写回 payload 解码、输入历史与 uncache FSM 模型；设计规格 R-WB/R-MMIO/R-EXC basis=inferred/open，OBS-14 解码合同 gap 保留。
    completion: >-
      写回消费者在 valid && ready 握手沿及连续 ready=0 拍检查全部 bits 与 exceptionInfo；覆盖 MMIO 到达 state4、背压 0/1/2 拍与 fire 后 state0；核对 rdata 移动仅 fire 拍计 1；背压保持/异常位清除 gap 不在本场景关闭。
    status: active
  - id: S-WB-CBO-PAYLOAD
    requirement: R-WB
    stimulus: >-
      PSQ/VSQ 代理经合法 CBO zero 与非 zero 流程分别到达 cboState=5；VSQ 代理送 io_fromVirtualStoreQueue_headRobIdx_*，rdata lane0 送 memoryType_0 与 vaddr/isHyper；写回消费者令 io_writeBack_ready=0 持续 1/2 拍再置 1；CBO 非 zero 另在 state4 注入 corrupt/denied 以观察捕获后的写回 bits。
    expected: >-
      cboState==5 时 io_writeBack_valid=1、io_exceptionInfo_valid=1；payload robIdx=fromVirtualStoreQueue_headRobIdx_*，exceptionVec_19/7 为已捕获的 hasHardwareError/hasAccessFault，debugInfo 由 memoryType_0 解码，exceptionInfo_vaddr={14h0,rdata0_vaddr}、isHyper=rdata0_isHyper；仅在 writeBack_ready && writeBack_valid 的 posedge 下一拍回 state0，fire 拍 io_rdataPtrMoveCnt 计 1；mmioBusy=0（uncache 未活动）。
    oracle: >-
      独立 CBO 状态流、异常捕获映射与写回 payload 解码；设计规格 R-WB/R-CBO/R-EXC basis=inferred/open。
    completion: >-
      写回消费者在 valid && ready 握手沿及连续 ready=0 拍检查全部 bits 与 exceptionInfo；覆盖 zero/non-zero 到达 state5、背压 0/1/2 拍、fire 回 state0；核对 debugInfo/vaddr/isHyper/robIdx 与 rdata 移动；背压保持 gap 保留。
    status: active
  - id: S-WB-HOLD-CBO-EXC
    requirement: R-WB-HOLD
    stimulus: >-
      CBO 非 zero 流程在 state4 由 DCache 返回 corrupt=1/denied=1 捕获后进入 state5；写回消费者令 io_writeBack_ready=0 持续 1/2/多拍，逐拍观察 io_writeBack_bits_exceptionVec_19/7、io_exceptionInfo_bits_exceptionVec_19/7 与其余 bits；另在背压期间改变 io_fromVirtualStoreQueue_headRobIdx_* 与 rdata lane0 属性输入。
    expected: >-
      合同冲突候选：按 Decoupled 保持期望应保持 payload 与已捕获异常位直到 fire；候选 RTL 在 state5 第一拍 exceptionVec 为捕获值，若 ready=0，下一拍因 _GEN_8 且无 resp_ready 将 hasHardwareError/hasAccessFault 清 0，第二拍及以后 exceptionVec_19/7 为 0；robIdx/debugInfo/vaddr/isHyper 为输入直通，上游变化会改变 payload。是否要求保持、异常位丢失是否为缺陷未确认，不能定义正确 expected。
    oracle: >-
      尚无独立 writeBack Decoupled/MemToRob 合同；设计规格 R-WB-HOLD/OBS-15 basis=open 仅记录冲突候选。
    completion: >-
      取得独立写回/ROB 合同后，定义背压保持与异常位清除期望，逐拍检查 ready=0 多拍与上游输入变化；关闭条件为 owner 判定异常位丢失是否为缺陷及上游保持责任。当前不声称已验证该行为，不得计为 PASS。
    status: deferred
    reason: >-
      R-WB-HOLD basis=open，OBS-15；writeBack/exceptionInfo 背压保持义务与 RTL 第二拍异常位清 0 冲突待 owner 判定；承接方设计/ROB 负责人。
  - id: S-WB-HOLD-MMIO-CBO-CONFLICT
    requirement: R-WB-HOLD
    stimulus: >-
      同时启动 MMIO 流程使 uncacheState=3（等待 io_toUncacheBuffer_resp_valid）与 CBO 非 zero 流程使 cboState=4 且 DCache 返回 resp_valid=1、corrupt/denied=1；随后释放 MMIO resp 与 writeBack_ready 0/1，观察 io_writeBack_bits_exceptionVec_19/7、io_exceptionInfo_bits_exceptionVec_19/7、mmioBusy 与写回状态。
    expected: >-
      合同未确认：候选 RTL 在 uncacheState==3 时无条件清零 hasHardwareError/hasAccessFault，即使同拍 cboState==4 捕获 corrupt/denied；state3 清除优先、并发响应是否合法以及写回背压保持责任均未确认，不能定义正确 expected。
    oracle: >-
      尚无独立 MemToRob/ROB 合同；设计规格 R-WB-HOLD/R-EXC basis=open 仅记录候选清除优先行为。
    completion: >-
      取得独立合同后，检查并发 resp 拍与后续写回拍的异常位、mmioBusy 与 payload 保持；关闭条件为确认 state3 清除优先级、并发响应合法性及背压保持。当前不声称已验证该行为。
    status: deferred
    reason: >-
      R-WB-HOLD/R-EXC basis=open；uncacheState3 与 CBO state4 并发响应清除优先及写回保持未确认；承接方设计/ROB 负责人。
  - id: S-EXC-CAPTURE-MAP
    requirement: R-EXC
    stimulus: >-
      PSQ/VSQ 代理经 CBO 非 zero 流程到达 state4，DCache 分别返回 io_toDCache_resp_valid=1 且 corrupt=1/denied=1、仅 corrupt、仅 denied、均 0（uncacheState!=3）；写回消费者令 writeBack_ready=1，并观察 state5 下一拍与离开后一拍；另覆盖 reset=1 清异常位与 rdata lane0 vaddr/isHyper/VSQ headRobIdx 可区分值。
    expected: >-
      hasHardwareError/hasAccessFault 仅在 cboState==4 且 uncacheState!=3 时按 resp_valid&corrupt/denied 在 posedge 捕获，下一拍 state5 输出 io_writeBack_bits_exceptionVec_19/7 与 io_exceptionInfo_bits_exceptionVec_19/7；exceptionInfo_valid=writeBack_valid，robIdx=VSQ headRobIdx，vaddr={14h0000,rdata0_vaddr[49:0]}，isHyper=rdataDataEntries_0_isHyper；离开 state5 或 reset 后清零；Uncache 路径无 denied/corrupt 输入。
    oracle: >-
      独立错误位映射、零扩展与状态时序模型；设计规格 R-EXC/OBS-07/OBS-16 basis=inferred/open。
    completion: >-
      写回消费者在 state5 valid 拍检查 exceptionVec_19/7 与 exceptionInfo 全字段，覆盖 corrupt/denied 四种组合、离开 state5 清 0、reset 清 0；核对 vaddr 高位 14 位为 0 与 isHyper 透传；记录 Uncache 无错误端口为 out-of-domain。
    status: active
  - id: S-EXC-STATE3-CLEAR
    requirement: R-EXC
    stimulus: >-
      先由 CBO state4 捕获 corrupt/denied 使 hasHardwareError/hasAccessFault=1，再在 uncacheState=3（MMIO 等待 resp）期间保持或并发 CBO state4 resp_valid=1，观察下一拍及 state5 写回的 exceptionVec_19/7 与 exceptionInfo_bits_exceptionVec_19/7；覆盖 uncacheState!=3 与 ==3 对照。
    expected: >-
      候选 RTL：hasHardwareError/hasAccessFault 的下一拍值受 ~(uncacheState==3) 门控，uncacheState==3 时无条件清零，即使 cboState==4 同拍 resp_valid=1 也不捕获；该清除优先是否为预期未确认，记录 gap。
    oracle: >-
      设计规格 R-EXC basis=inferred/open 的候选公式；无独立清除优先级合同，不能据 RTL 现状定义最终正确 expected。
    completion: >-
      在并发拍与下一拍检查异常位与 exceptionInfo 输出，并与 uncacheState!=3 对照；记录 state3 清除优先的实际结果与合同 gap，不把候选行为计为 confirmed。
    status: active
  - id: S-IDLE-PATH-GATES
    requirement: R-IDLE
    stimulus: >-
      PSQ/VSQ 代理逐路径构造不满足使能的输入：committed=0、vecInactive=1、hasException=1、dataValid/addrValid 不齐、memoryType[1:0] 分类 00/01/10/11、isCbo 组合、cross16Byte 缺入口、Sbuffer 队列满/空；同时驱动对应合法项作正对照；观察所有请求 valid、flush、writeBack_valid、mmioBusy、sqDeqCnt、rdataPtrMoveCnt、fromUnalignQueue_ready。
    expected: >-
      各路径按独立使能表门控：Sbuffer lane0 需 memoryType_0[1:0]=00、~cboStall_0、committed_0、~vecInactive_0 与 cross16 两入口；lane1 需 lane1/lane0 cacheable、~isCbo、~cboStall、~unalignStall_1、committed/vecInactive 与 toSbufferValid_0；Uncache/CBO 按各自入口条件且不看 vecInactive；deqMask 不看 dataValid/addrValid/hasException；使能失败时无对应请求或幽灵 credit/指针推进；hasException 不阻断 Sbuffer/deq、vecInactive 不阻断 Uncache/CBO 的候选边界只作诊断。
    oracle: >-
      独立逐路径使能表与输入历史；设计规格 R-IDLE/R-DOMAIN basis=inferred/open。
    completion: >-
      在每拍 posedge clock 对照全部顶层输出与独立使能表，覆盖逐路径失败与正对照；核对无幽灵请求/credit/指针；记录 hasException/vecInactive 合法域 gap。
    status: active
  - id: S-IDLE-OUT-OF-STATE-HANDSHAKES
    requirement: R-IDLE
    stimulus: >-
      在 uncacheState=0 时注入 io_toUncacheBuffer_req_ready=1、io_toUncacheBuffer_idResp_valid=1、io_toUncacheBuffer_resp_valid=1；在 cboState=0/1/5 注入 io_toDCache_req_ready=1、io_toDCache_resp_valid=1、io_sbufferCtrl_resp_empty=1；在非 writeBack 状态注入 io_writeBack_ready=1；观察所有请求 valid、状态可见输出与计数。
    expected: >-
      非对应状态的 req_ready/idResp_valid/resp_valid/resp_empty/writeBack_ready 输入不改变状态、不产生请求/写回/flush，不增加 io_rdataPtrMoveCnt/io_sqDeqCnt；仅状态转换条件满足的对应状态握手才有效。
    oracle: >-
      独立 uncache/CBO FSM 与 R-IDLE 门控表；设计规格 R-IDLE/R-NC/R-MMIO/R-CBO basis=inferred/open。
    completion: >-
      在每拍 posedge clock 检查注入前后输出与计数无变化，覆盖各非对应状态；核对无幽灵请求或状态跳转。
    status: active
  - id: S-DOMAIN-CONFORMANCE
    requirement: R-DOMAIN
    stimulus: >-
      测试环境按候选合法域生成输入并记录每字段来源、编码、互斥与保持窗口：memoryType 000/001/010/101/111、cboType 0..3、完整 8 位 SqPtr（含双 flag）、cross16Byte 项与匹配 UQ、validCnt 0..255 诊断范围、多周期流程与背压期间输入保持；PSQ/VSQ/UQ 代理按接口角色在顶层端口送字段，下游 Sbuffer/UncacheBuffer/DCache/写回消费者按候选合同返回 ready/resp。
    expected: >-
      输入字段与候选合法域逐项一致并记录来源；DUT 在候选域内的接收与端口可见输出与 R-DOMAIN 及对应行为要求一致；不可观察字段（OBS-02/OBS-08/OBS-09/OBS-10）记录为观察限制而非已验证。
    oracle: >-
      设计规格 R-DOMAIN 候选合法域（basis=open）与输入来源记录；`UTProject inspect` 返回 `documents={}`，无 confirmed 独立合同。
    completion: >-
      逐场景记录输入字段来源/编码/互斥/保持证据并与候选域对照；独立接口合同确认（memoryType/cboType/互斥/保持/ready 公平性）作为 gap 保留，关闭条件为用户提供独立合同并重启后确认。
    status: active
  - id: S-DOMAIN-UNCONFIRMED-BOUNDARIES
    requirement: R-DOMAIN
    stimulus: >-
      对未确认边界做隔离诊断输入：memoryType 011/110、vecInactive 与 dataValid/addrValid/Uncache/CBO 重叠、hasException 与 cacheable committed、Sbuffer 非对称 ready、背压期间上游输入变化、credit 7 位回绕；每项记录其非合法域/未确认性质，不作为正常功能反例或随机合法域。
    expected: >-
      未确认前不定义正确 expected，不把诊断观察升级为 PASS 或合法功能反例；仅记录候选 RTL 行为与缺口，等待独立合同确认后决定纳入 active 或禁止输入。
    oracle: >-
      尚无独立合法域合同；设计规格 R-DOMAIN 及各 open 项仅记录缺口。
    completion: >-
      输出诊断记录、缺口与关闭条件；取得独立接口合同并重启后，逐项决定合法/非法并补对应定向比较。当前不声称已验证任何未确认边界。
    status: deferred
    reason: >-
      R-DOMAIN basis=open；011/110 编码、vecInactive/hasException 互斥、非对称 ready、背压输入变化、credit 回绕等边界缺独立合同；承接方需求/设计/上游接口负责人，取得独立合同后关闭。
```

## 8. 本阶段未执行范围与交接

- 本阶段仅完成验证规格细化：上述 49 个场景均为计划或 deferred/gap 记录，未运行 DUT、未编写测试或环境实现、未执行任何场景，未产生 pass/fail，也未声称功能或覆盖已验证。
- 后续阶段应按 `guide_doc/ut_contracts.md` 与 `guide_doc/ut_stages.md` 接入真实 DUT、Toffee 环境、独立 checker/model 与 `@pytest.mark.scenario` 关联；实际运行结果引用签名 run 与精确 nodeid，不能以场景标签或覆盖 bin 代替实际比较。
- 需设计/规格/接口负责人提供的独立资料与决定：复位取消与生效沿、Sbuffer 双端口 ready 对称性/per-port 保持/低端口无效约束、CBO 2 位编码与 cross16+CBO zero 组合、validCnt 合法范围与 forceWrite 阈值、memoryType/cboType 合法域与互斥、Uncache id 7 位截断及地址低 12 位拼接、lane1 裁剪字段与 rdataPtrExt lane1、writeBack/exceptionInfo 背压保持与异常位清除、credit 7 位回绕与无导出端口可观察性、Uncache denied/corrupt 能力边界。取得这些资料前保持 inferred/open 与 gap/deferred，不降低验收标准。
