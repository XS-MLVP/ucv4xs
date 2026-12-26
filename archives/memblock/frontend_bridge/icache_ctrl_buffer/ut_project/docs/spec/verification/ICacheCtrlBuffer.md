
# ICacheCtrlBuffer 验证规格

## 范围、来源与依据状态

本文件在阶段 4 细化 ICacheCtrlBuffer 的行为等价类、场景、独立判据、观察点与完成义务。依据为 ut_project/docs/spec/design/ICacheCtrlBuffer.md（SHA256 f999828e80db38c4d880ea76ef1e0f9832b67883b74a416da796263085dec239）及其引用的真实 RTL 源码。本次输入准备模式为 derive：启动输入中的设计/验证草稿只确认设计身份、来源与当前验证状态，没有独立行为合同；全部行为要求保持 inferred/open，不写 confirmed，不在本阶段填写尚未执行的 pass/fail，也不声称任何场景已通过。

### Oracle 来源与适用域

| 来源 | 版本/条款 | 适用域 | basis | 说明与 next_action |
|---|---|---|---|---|
| ut_project/docs/spec/design/ICacheCtrlBuffer.md | 5 个 behavior_groups、16 条 requirements、16 个 checkpoints | 全部行为族 | inferred | 当前候选 oracle 的唯一整理来源；其语义来自生成 RTL 与端口形状，独立合同确认前不构成独立正确性证明；按 O-1 向设计 owner/用户索取本地 TileLink Buffer 合同 |
| ICacheCtrlBuffer/design__icache_ctrl_buffer.md | 启动草稿（30 行） | 身份、来源、切点 | confirmed | 仅确认设计身份与绑定样本，无行为/接口条款；逐行映射见 ICacheCtrlBuffer-line-map.md |
| ICacheCtrlBuffer/verification__icache_ctrl_buffer.md | 启动草稿（21 行） | 验证状态 | confirmed | 仅确认尚未实现环境/激励/oracle/checker/覆盖，无独立行为合同；逐行映射见 ICacheCtrlBuffer-line-map.md |
| ICacheCtrlBuffer/MemBlock.scala:305-315 | ICacheCtrlBuffer/ICacheCtrlBufferImpl 串联两级 BufferParams.default | 容量/延迟 | inferred | BufferParams.default 具体参数值未在启动输入中独立给出（O-1）；容量 4 与最小 2 拍延迟仅为当前 RTL 推断 |
| ICacheCtrlBuffer/ICacheCtrlBuffer.sv:61-156 | A/D 通道两级 Queue2 例化与端口字段裁剪/绑零 | 全部通道行为与字段边界 | inferred | 端口形状与连线来源；字段裁剪切点待 O-2 确认 |
| ICacheCtrlBuffer/Queue2_TLBundleA_9.sv、Queue2_TLBundleD_10.sv:75-147 | 2 深 FIFO 读写指针、maybe_full、复位与读写逻辑 | 顺序、容量、背压、无直通、同拍入出队、复位 | inferred | 行为候选来自 RTL；不得把 RTL 分支当独立需求全集 |
| ICacheCtrlBuffer/ram_2x117.sv、ram_2x80.sv:71-75 | 2 项同步写、组合读、无复位 RAM | 存储与未初始化可见性 | open | RAM 无复位、空态内容未定义（O-3）；只可在 valid 有效时消费输出数据 |
| TileLink 协议与上游 producer 约束 | 未在启动输入提供 | 合法输入域（valid/payload 保持、ready 模式、编码域） | open | 当前按端口级合法握手描述；按 O-4 请用户提供协议/上游约束或确认采用 TileLink 标准条款 |

### 身份、单位与采样相位

- 事务身份在输入握手沿建立：A 通道为 auto_in_a_bits_opcode[3:0]/size[1:0]/source[4:0]/address[29:0]/mask[7:0]/data[63:0]（输入完整 117 bit 还含 param[2:0] 与 corrupt），D 通道为 auto_out_d_bits_opcode[3:0]/size[1:0]/source[4:0]/data[63:0]；每次合法握手赋接受序号，输出按接受序号逐身份比较，不从输出标签或 DUT 内部状态反推身份。
- 单位与粒度：一个条目等于一次有效握手事务；A 导出端口可见 113 bit，D 导出端口可见 75 bit 另有 param[1:0]/sink/denied/corrupt 恒零位；单时钟域 clock，异步高有效 reset。
- 采样相位：全部握手以 clock 上升沿前稳定值为准，valid && ready 同时为 1 记为一次单沿接受/交付事件；valid 与 ready 是电平信号，未握手期间按场景要求保持；reset 为异步高有效电平，单独在复位期间与释放后采样，不与普通握手拍混淆。
- Oracle 独立性限制：软件 FIFO 参考模型仅由已记录输入握手历史推进，不读取 DUT 内部指针、状态或输出反推答案；其容量 4、两级 2 深、无组合直通、最小 2 拍延迟均来自 inferred 要求，独立合同确认前不能作为独立正确性证明。

## 行为族、合法历史与响应结果域

本 DUT 没有错误、拒绝、重试或权限故障响应端口，响应结果域只取本合同适用项：有序完成、背压保持、容量边界（enq_ready=0）、相位与无组合直通、字段保真、复位观察、跨通道独立、裁剪/恒零字段。故障/重试/权限错误域为 na；跨通道事务配对、仲裁、一致性、死锁避免为 out-of-domain，由父级 frontend_bridge 与上下游 TileLink 节点承接。

### 等价类与区分性样本

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/检查点计划 | 状态 |
|---|---|---|---|---|---|
| EQ-A-ORDER | 复位释放后，A 上游按合法 valid/payload 保持握手，覆盖空态单条、连续多条、多段背压与长流指针回绕 | 同一 FIFO 顺序语义，按历史长度/背压形态拆分以覆盖空、满与回绕边界 | 正确：按接受序号恰好交付一次；代表错误：丢项、重复、乱序或旧项再现 | C-A-ORDER；S-A-ORDER-BASIC、S-A-ORDER-BACKPRESSURE、S-A-POINTER-WRAP | planned |
| EQ-A-CAP | 下游 auto_out_a_ready=0 填至 4 项、第 5 项尝试、排空；以及空态保持 | 满/空为容量边界两侧独立结果域 | 正确：满后 enq_ready=0 且恰收 4 项；错误：第 5 项被接受或提前拒绝/覆盖 | C-A-CAPACITY；S-A-CAPACITY-FULL、S-A-CAPACITY-EMPTY | planned |
| EQ-A-BP | A 队列非空（1 至 4 项）时下游拉低 auto_out_a_ready 多拍，期间继续合法尝试注入 | 背压保持与接受上限为两个可区分结果 | 正确：valid 保持 1、payload 稳定、接受不超空闲容量；错误：valid 掉低、payload 变化或覆盖未消费项 | C-A-BACKPRESSURE；S-A-BACKPRESSURE-HOLD、S-A-BACKPRESSURE-LIMIT | planned |
| EQ-A-NOBYPASS | 空态同拍入队且 out_ready=1；满态同拍 out_ready=1 并请求入队 | 空态相位与满态拒绝为两个边界 | 正确：空态入队沿 out_valid=0 且最早 2 拍后输出；满态同拍 enq_ready=0；错误：组合直通或满态同拍接受 | C-A-NO-BYPASS；S-A-NO-BYPASS-EMPTY、S-A-NO-BYPASS-FULL | planned |
| EQ-A-SIMUL | 两级均非满且输出级非空、out_ready=1，同拍持续注入新请求 | 同拍入出队是独立并发历史，正确性看占用稳定与顺序 | 正确：同拍各 1 项接受/交付且无额外空拍；错误：插入空拍、丢/重/覆盖 | C-A-SIMUL；S-A-SIMUL-STEADY | planned |
| EQ-A-FIELDS | 逐条提交全 0、全 1、单比特走 1、交替与唯一身份 payload | 字段保真独立于顺序；覆盖位模式边界 | 正确：6 组可见字段逐位等于输入历史；错误：串位、错位或字段丢位 | C-A-FIELDS；S-A-FIELDS-PATTERNS | planned |
| EQ-D-ORDER | 复位释放后，D 下游生产者按合法 valid/payload 保持握手，覆盖空态单条、连续多条、多段背压与长流回绕 | 与 A 对称，但端口角色相反（生产者在 auto_out_d，消费者在 auto_in_d） | 正确：按接受序号恰好交付一次；代表错误：丢项、重复、乱序或旧项再现 | C-D-ORDER；S-D-ORDER-BASIC、S-D-ORDER-BACKPRESSURE、S-D-POINTER-WRAP | planned |
| EQ-D-CAP | 上游 auto_in_d_ready=0 填至 4 项、第 5 项尝试、排空；以及空态保持 | 满/空为容量边界两侧独立结果域 | 正确：满后 auto_out_d_ready=0 且恰收 4 项；错误：第 5 项被接受或提前拒绝/覆盖 | C-D-CAPACITY；S-D-CAPACITY-FULL、S-D-CAPACITY-EMPTY | planned |
| EQ-D-BP | D 队列非空（1 至 4 项）时上游拉低 auto_in_d_ready 多拍，期间继续合法尝试注入 | 背压保持与接受上限为两个可区分结果 | 正确：auto_in_d_valid 保持 1、payload 稳定、接受不超空闲容量；错误：valid 掉低、payload 变化或覆盖 | C-D-BACKPRESSURE；S-D-BACKPRESSURE-HOLD、S-D-BACKPRESSURE-LIMIT | planned |
| EQ-D-NOBYPASS | 空态同拍入队且 auto_in_d_ready=1；满态同拍 auto_in_d_ready=1 并请求入队 | 空态相位与满态拒绝为两个边界 | 正确：空态入队沿 auto_in_d_valid=0 且最早 2 拍后输出；满态同拍 auto_out_d_ready=0；错误：组合直通或满态同拍接受 | C-D-NO-BYPASS；S-D-NO-BYPASS-EMPTY、S-D-NO-BYPASS-FULL | planned |
| EQ-D-SIMUL | 两级均非满且输出级非空、auto_in_d_ready=1，同拍持续注入新响应 | 同拍入出队是独立并发历史 | 正确：同拍各 1 项接受/交付且无额外空拍；错误：插入空拍、丢/重/覆盖 | C-D-SIMUL；S-D-SIMUL-STEADY | planned |
| EQ-D-FIELDS | 逐条提交全 0、全 1、单比特走 1、交替与唯一身份 D 响应 | 字段保真独立于顺序；覆盖位模式边界 | 正确：opcode/size/source/data 逐位等于输入历史；错误：串位、错位或字段丢位 | C-D-FIELDS；S-D-FIELDS-PATTERNS | planned |
| EQ-INDEP | 一侧保持满队列/背压，另一侧独立注入并消费；覆盖 A 侧停/D 侧流与 D 侧停/A 侧流 | 两方向角色不同，拆分两侧主测以避免只测一侧 | 正确：停侧不改变流侧接受/交付/顺序；错误：跨通道组合耦合或互相阻塞 | C-INDEPENDENCE；S-INDEP-A-STALL-D-FLOW、S-INDEP-D-STALL-A-FLOW | planned |
| EQ-RESET | 空态与有在途条目时异步断言并释放 reset，释放后注入新条目 | 复位合同未确认，空态/在途/部分写入与 RAM 未初始化需分别确认 | 可观察空态与是否再现旧条目可区分；独立期望缺失 | C-RESET；S-RESET-BOUNDARY | gap |
| EQ-FIELD | A 输入非零 param/corrupt；D 输入无 param/sink/denied/corrupt 源字段 | 裁剪与绑零为接口边界，不是正常透传结果域 | 导出端口无 A 对应位、D 对应位恒 0；是否为预期切点未确认 | C-FIELD-A-CROP、C-FIELD-D-ZERO；S-FIELD-A-CROP、S-FIELD-D-ZERO | gap |
| OOD-CROSS | 跨 A/D 事务配对、仲裁、重排序、一致性、死锁避免 | 不属于本层独立缓冲行为 | 无本层检查点，由父级与上下游承接 | 无（out-of-domain） | out-of-domain |

### 类别 × 结果域矩阵

| 行为族 | 正常有序完成 | 背压与保持 | 容量/无直通边界 | 同拍入出队 | 字段保真 | 复位/裁剪/独立性 |
|---|---|---|---|---|---|---|
| A 通道缓冲 | S-A-ORDER-BASIC、S-A-ORDER-BACKPRESSURE、S-A-POINTER-WRAP（planned） | S-A-BACKPRESSURE-HOLD、S-A-BACKPRESSURE-LIMIT（planned） | S-A-CAPACITY-FULL、S-A-CAPACITY-EMPTY、S-A-NO-BYPASS-EMPTY、S-A-NO-BYPASS-FULL（planned） | S-A-SIMUL-STEADY（planned） | S-A-FIELDS-PATTERNS（planned） | 错误/拒绝/重试响应域：na（DUT 无对应响应端口；非法协议输入域 open O-4） |
| D 通道缓冲 | S-D-ORDER-BASIC、S-D-ORDER-BACKPRESSURE、S-D-POINTER-WRAP（planned） | S-D-BACKPRESSURE-HOLD、S-D-BACKPRESSURE-LIMIT（planned） | S-D-CAPACITY-FULL、S-D-CAPACITY-EMPTY、S-D-NO-BYPASS-EMPTY、S-D-NO-BYPASS-FULL（planned） | S-D-SIMUL-STEADY（planned） | S-D-FIELDS-PATTERNS（planned） | 错误/拒绝/重试响应域：na（DUT 无对应响应端口；D 恒零字段见下） |
| 复位响应 | 空态复位观察（gap） | 不适用 | 不适用 | 不适用 | 不适用 | S-RESET-BOUNDARY（gap：O-3 复位合同未确认） |
| 跨通道独立 | S-INDEP-A-STALL-D-FLOW、S-INDEP-D-STALL-A-FLOW（planned） | 同左（planned） | 同左（planned） | 不适用 | 不适用 | 跨通道事务协作：out-of-domain（父级 frontend_bridge 承接） |
| 字段边界 | 不适用 | 不适用 | 不适用 | 不适用 | 可见字段保真归 A/D-FIELDS（planned） | S-FIELD-A-CROP、S-FIELD-D-ZERO（gap：O-2 接口合同未确认） |

### 大空间与抽样策略

- payload 位宽空间为 2^117（A 输入）与 2^80（D 输入），无法穷举；定向样本覆盖全 0、全 1、单比特走 1、交替位模式和唯一身份组合，用于区分串位/错位/截断等代表性错误。其余位模式在后续阶段可用固定 seed 的约束随机补充，但随机结果必须按具体 nodeid 与 seed 对账，不能由族级结果反推。
- valid/ready 时序空间同样巨大；用有界合法历史覆盖空、单项、多项、满容量、多拍背压、同拍入出队和指针回绕。未穷举全部时序组合，残余在报告中如实列出。
- 非法协议序列（valid 拉高后撤销或握手前改变 payload）不作为合法功能反例；合法输入域按 O-4 保持 open，取得协议/上游约束后再补充合法域边界。

## 场景定义

以下场景均以硬件事务描述：A 通道生产者为上游 auto_in_a_* 驱动端、消费者为下游 auto_out_a_ready/auto_out_a_* 观察端；D 通道生产者为下游 auto_out_d_* 驱动端、消费者为上游 auto_in_d_ready/auto_in_d_* 观察端。所有场景当前仅处于 planned 或 deferred 状态，尚未执行，不在本阶段填写 pass/fail。

- 检查点关联：C-A-ORDER 对应 S-A-ORDER-BASIC、S-A-ORDER-BACKPRESSURE、S-A-POINTER-WRAP；C-A-CAPACITY 对应 S-A-CAPACITY-FULL、S-A-CAPACITY-EMPTY；C-A-BACKPRESSURE 对应 S-A-BACKPRESSURE-HOLD、S-A-BACKPRESSURE-LIMIT；C-A-NO-BYPASS 对应 S-A-NO-BYPASS-EMPTY、S-A-NO-BYPASS-FULL；C-A-SIMUL 对应 S-A-SIMUL-STEADY；C-A-FIELDS 对应 S-A-FIELDS-PATTERNS。
- D 通道对称：C-D-ORDER 对应 S-D-ORDER-BASIC、S-D-ORDER-BACKPRESSURE、S-D-POINTER-WRAP；C-D-CAPACITY 对应 S-D-CAPACITY-FULL、S-D-CAPACITY-EMPTY；C-D-BACKPRESSURE 对应 S-D-BACKPRESSURE-HOLD、S-D-BACKPRESSURE-LIMIT；C-D-NO-BYPASS 对应 S-D-NO-BYPASS-EMPTY、S-D-NO-BYPASS-FULL；C-D-SIMUL 对应 S-D-SIMUL-STEADY；C-D-FIELDS 对应 S-D-FIELDS-PATTERNS。
- 其他检查点：C-RESET 对应 S-RESET-BOUNDARY；C-INDEPENDENCE 对应 S-INDEP-A-STALL-D-FLOW、S-INDEP-D-STALL-A-FLOW；C-FIELD-A-CROP 对应 S-FIELD-A-CROP；C-FIELD-D-ZERO 对应 S-FIELD-D-ZERO。

```yaml
kind: verification
dut: ICacheCtrlBuffer
behavior_matrix:
  - scenario: S-A-ORDER-BASIC
    outcome: "A 通道空态单条与连续多条按接受顺序恰好交付一次"
    status: planned
  - scenario: S-A-ORDER-BACKPRESSURE
    outcome: "A 通道下游多段背压下有序交付与恢复"
    status: planned
  - scenario: S-A-POINTER-WRAP
    outcome: "A 通道长流与多次指针回绕下顺序与唯一交付"
    status: planned
  - scenario: S-A-CAPACITY-FULL
    outcome: "A 通道背压下满容量 4 项接受边界与排空"
    status: planned
  - scenario: S-A-CAPACITY-EMPTY
    outcome: "A 通道空态 ready/valid 电平与单条排空回空"
    status: planned
  - scenario: S-A-BACKPRESSURE-HOLD
    outcome: "A 通道输出背压期间 valid 保持与 payload 稳定"
    status: planned
  - scenario: S-A-BACKPRESSURE-LIMIT
    outcome: "A 通道背压期间接受不超过空闲容量且不覆盖"
    status: planned
  - scenario: S-A-FIELDS-PATTERNS
    outcome: "A 通道可见字段全 0、全 1、走 1、交替模式逐位保真"
    status: planned
  - scenario: S-A-NO-BYPASS-EMPTY
    outcome: "A 通道空态同拍入队无组合直通与最小 2 拍相位"
    status: planned
  - scenario: S-A-NO-BYPASS-FULL
    outcome: "A 通道满态同拍出队时 enq_ready 仍为 0"
    status: planned
  - scenario: S-A-SIMUL-STEADY
    outcome: "A 通道非满且输出非空时同拍接受与交付无额外空拍"
    status: planned
  - scenario: S-D-ORDER-BASIC
    outcome: "D 通道空态单条与连续多条按接受顺序恰好交付一次"
    status: planned
  - scenario: S-D-ORDER-BACKPRESSURE
    outcome: "D 通道上游多段背压下有序交付与恢复"
    status: planned
  - scenario: S-D-POINTER-WRAP
    outcome: "D 通道长流与多次指针回绕下顺序与唯一交付"
    status: planned
  - scenario: S-D-CAPACITY-FULL
    outcome: "D 通道上游背压下满容量 4 项接受边界与排空"
    status: planned
  - scenario: S-D-CAPACITY-EMPTY
    outcome: "D 通道空态 ready/valid 电平与单条排空回空"
    status: planned
  - scenario: S-D-BACKPRESSURE-HOLD
    outcome: "D 通道输出背压期间 valid 保持与 payload 稳定"
    status: planned
  - scenario: S-D-BACKPRESSURE-LIMIT
    outcome: "D 通道背压期间接受不超过空闲容量且不覆盖"
    status: planned
  - scenario: S-D-FIELDS-PATTERNS
    outcome: "D 通道可见字段全 0、全 1、走 1、交替模式逐位保真"
    status: planned
  - scenario: S-D-NO-BYPASS-EMPTY
    outcome: "D 通道空态同拍入队无组合直通与最小 2 拍相位"
    status: planned
  - scenario: S-D-NO-BYPASS-FULL
    outcome: "D 通道满态同拍出队时 enq_ready 仍为 0"
    status: planned
  - scenario: S-D-SIMUL-STEADY
    outcome: "D 通道非满且输出非空时同拍接受与交付无额外空拍"
    status: planned
  - scenario: S-INDEP-A-STALL-D-FLOW
    outcome: "A 侧背压满队列不阻塞 D 侧正常接受与交付"
    status: planned
  - scenario: S-INDEP-D-STALL-A-FLOW
    outcome: "D 侧背压满队列不阻塞 A 侧正常接受与交付"
    status: planned
  - scenario: S-RESET-BOUNDARY
    outcome: "空态与在途条目异步复位的可观察空态及取消语义"
    status: gap
    reason: "复位生效沿、在途条目取消与 RAM 未初始化可见性缺独立合同（O-3）；由设计 owner/协议 owner 提供本地复位合同并确认后补定向比较"
  - scenario: S-FIELD-A-CROP
    outcome: "A.param/corrupt 导出裁剪与端到端透传"
    status: gap
    reason: "auto_out_a_bits_* 无 param/corrupt 导出位，无独立可观察判据（O-2）；需设计 owner 提供接口合同或合法观察路径"
  - scenario: S-FIELD-D-ZERO
    outcome: "D.param/sink/denied/corrupt 常量绑零语义"
    status: gap
    reason: "D 输入侧无 param/sink/denied/corrupt 源字段，恒零仅结构观察且裁剪是否预期未确认（O-2）；需设计 owner 确认接口合同"
  - scenario: S-A-ORDER-BASIC
    outcome: "A 通道错误、拒绝与重试响应域"
    status: na
    reason: "DUT 导出端口无错误/拒绝/重试响应字段；非法协议输入不构成本层合法功能结果域（O-4）"
  - scenario: S-D-ORDER-BASIC
    outcome: "D 通道错误、拒绝与重试响应域"
    status: na
    reason: "DUT 导出端口无错误/拒绝/重试响应字段；D denied/corrupt 绑零语义见 S-FIELD-D-ZERO（O-2、O-4）"
scenarios:
  - id: S-A-ORDER-BASIC
    requirement: REQ-A-ORDER
    stimulus: "复位释放后，上游 A 生产者在 auto_in_a_* 端口以 auto_in_a_valid=1 依次提交可唯一区分的 A payload（data/source/address 各不同），在 auto_in_a_valid=1 且 auto_in_a_ready=0 时保持 valid 与 payload 不变直至握手；下游保持 auto_out_a_ready=1；先空态单条，再连续多条并排空。"
    expected: "每个在 clock 上升沿 auto_in_a_valid&&auto_in_a_ready 同时为 1 被接受的 A 请求，按接受序号从 auto_out_a_valid&&auto_out_a_ready 的握手沿交付且恰好一次；首个输出不早于接受沿后第 2 个 clock 上升沿出现；不丢失、不重复、不乱序。"
    oracle: "仅由 auto_in_a_* 握手历史推进的独立软件 FIFO 模型（容量 4、两级 2 深、无组合直通、最小 2 周期延迟）按接受序号给出期望输出；模型语义来自 inferred 的 REQ-A-ORDER 与 RTL 结构，待 O-1 独立合同确认，不读取 DUT 内部状态或从输出反推答案。"
    completion: "排空后核对全部已接受 A 条目与已交付条目逐身份一一对应；最后一条交付后至少 4 个 clock 上升沿的观察窗口内 auto_out_a_valid=0 且无额外输出；D 通道无副作用。"
    status: active
  - id: S-A-ORDER-BACKPRESSURE
    requirement: REQ-A-ORDER
    stimulus: "复位释放后，上游 A 生产者按合法 valid/payload 保持规则连续提交多条互不相同 A 请求；下游在 auto_out_a_ready 上施加多段非周期背压（含单拍、连续多拍与恢复），背压期间上游可继续提交至队列容量边界，随后释放并排空。"
    expected: "每次 auto_in_a 握手接受的请求仍按接受序号从 auto_out_a 握手交付且恰好一次；背压只延迟交付，不改变顺序、不丢失、不重复；最小接受沿到输出握手沿不少于 2 个 clock 周期。"
    oracle: "仅由 auto_in_a_* 握手历史与下游 ready 历史推进的独立软件 FIFO 模型；不读取 DUT 内部状态；模型容量/延迟语义为 inferred，待 O-1 确认。"
    completion: "全部已接受条目逐身份结清，无丢失/重复/乱序；排空后有限观察窗口内 auto_out_a_valid=0 且无额外输出；D 通道无副作用。"
    status: active
  - id: S-A-POINTER-WRAP
    requirement: REQ-A-ORDER
    stimulus: "复位释放后，上游 A 生产者以超过队列深度的连续流（至少 8 个可唯一区分 A 条目）经 auto_in_a_* 提交，中间插入多段单拍与多拍下游 auto_out_a_ready=0 背压使读写指针多次回绕，随后释放并排空；未握手时保持 valid 与 payload。"
    expected: "跨越指针回绕后仍按接受序号逐条从 auto_out_a 握手交付且恰好一次；无旧条目再现、无新条目覆盖未消费条目、无重复或丢失；背压与恢复不改变顺序。"
    oracle: "仅由 auto_in_a_* 握手历史推进的独立软件 FIFO 模型（2 项/级、2 级、容量 4），按接受序号核对全部交付；模型来自 inferred 语义，待 O-1 确认。"
    completion: "至少 8 个已接受条目全部逐身份结清；排空后至少 4 个 clock 上升沿内无额外输出；无覆盖或残留。"
    status: active
  - id: S-A-CAPACITY-FULL
    requirement: REQ-A-CAPACITY
    stimulus: "复位释放后下游保持 auto_out_a_ready=0，上游 A 生产者在 auto_in_a_valid=1 下连续提交互不相同 A payload 并在未握手时保持；观察 auto_in_a_ready，在 auto_in_a_ready=0 后继续尝试第 5 项至少 2 拍；随后拉高 auto_out_a_ready 逐项排空。"
    expected: "空态时 auto_in_a_ready=1 且 auto_out_a_valid=0；背压下恰接受 4 项后 auto_in_a_ready=0，第 5 项在容量未释放前不被接受；释放 auto_out_a_ready 后按接受顺序交付全部 4 项，排空后 auto_in_a_ready 恢复 1、auto_out_a_valid=0。"
    oracle: "独立软件 FIFO 模型容量为 4（两级各 2 项），仅由 auto_in_a_* 握手历史推进；容量数值来自 inferred 的 BufferParams.default 结构，待 O-1 确认。"
    completion: "已接受 4 项与已交付 4 项逐身份对账且无覆盖；第 5 项在释放前始终未被接受；排空后有限窗口内无额外输出且空态电平成立。"
    status: active
  - id: S-A-CAPACITY-EMPTY
    requirement: REQ-A-CAPACITY
    stimulus: "复位释放后在空队列状态保持 auto_in_a_valid=0 若干拍，观察 auto_in_a_ready 与 auto_out_a_valid；随后单拍经 auto_in_a_* 提交 1 项并在 auto_out_a_ready=1 下排空，再次回到空态继续观察。"
    expected: "空态每拍 auto_in_a_ready=1 且 auto_out_a_valid=0；单条接受后输出最早在第 2 个 clock 上升沿可见并握手交付；排空后恢复空态电平；无虚假 valid 或提前输出。"
    oracle: "独立软件 FIFO 模型（空态 deq_valid=0、enq_ready=1、无组合直通）与 auto_in_a_* 握手历史；语义为 inferred，待 O-1 确认。"
    completion: "空态观察窗口内电平稳定；单条接受与交付逐身份结清；排空后有限窗口内无额外输出。"
    status: active
  - id: S-A-BACKPRESSURE-HOLD
    requirement: REQ-A-BACKPRESSURE
    stimulus: "复位释放后先经 auto_in_a_* 接受至少 1 项（覆盖 1 项与多项），下游拉低 auto_out_a_ready 持续多拍；期间上游可继续以合法握手提交新 A 请求；在背压期间每拍采样 auto_out_a_valid 与 auto_out_a_bits_* 全部可见字段；随后释放 auto_out_a_ready。"
    expected: "背压期间 auto_out_a_valid 保持 1；auto_out_a_bits_opcode/size/source/address/mask/data 逐拍逐位稳定，不随新接受条目变化；未消费条目不被覆盖；释放后按接受顺序继续交付。"
    oracle: "独立软件 FIFO 模型输出队首身份，以及背压期间输出 valid 保持与 payload 稳定不变量；不读取 DUT 内部状态；语义为 inferred，待 O-1 确认。"
    completion: "背压各拍稳定观察记录完整；释放后全部已接受条目逐身份结清；无覆盖、丢失、重复或额外输出。"
    status: active
  - id: S-A-BACKPRESSURE-LIMIT
    requirement: REQ-A-BACKPRESSURE
    stimulus: "复位释放后在 auto_out_a_ready=0 下经 auto_in_a_* 填至不同占用水平（1、2、3、4 项），每个水平保持背压并继续以合法握手尝试注入；记录背压期间实际接受次数与 auto_in_a_ready；随后排空。"
    expected: "背压期间接受的条目数不超过队列空闲容量，总数不超过 4；满后 auto_in_a_ready=0；释放后所有已接受条目按接受顺序结清且无覆盖。"
    oracle: "独立软件 FIFO 模型按 auto_in_a_* 握手历史与容量 4 计算占用和接受上限；语义为 inferred，待 O-1 确认。"
    completion: "各占用水平接受数不超容量且逐身份对账；排空后有限窗口无额外输出、无覆盖或残留。"
    status: active
  - id: S-A-FIELDS-PATTERNS
    requirement: REQ-A-FIELDS
    stimulus: "复位释放后经 auto_in_a_* 按接受顺序注入多条 A 请求，逐条覆盖 opcode[3:0]、size[1:0]、source[4:0]、address[29:0]、mask[7:0]、data[63:0] 的全 0、全 1、单比特走 1、0xAAAA 与 0x5555 交替及可唯一识别组合；输入侧 param/corrupt 可同时变化但不作为本场景判据。"
    expected: "每条在 auto_out_a 握手沿输出的 opcode/size/source/address/mask/data 与 auto_in_a 输入握手沿记录的对应字段逐位相等；字段间无串位或错位，条目按接受序号交付且恰好一次。"
    oracle: "独立输入握手历史（auto_in_a_* 沿采样）按位宽 4/2/5/30/8/64 逐字段比较；不读取 DUT 内部存储；字段映射为 inferred，待独立接口合同确认。"
    completion: "所有位模式样本逐字段比较完成且全部条目逐身份结清；排空后有限窗口无额外输出；无字段串位或丢失。"
    status: active
  - id: S-A-NO-BYPASS-EMPTY
    requirement: REQ-A-NO-BYPASS
    stimulus: "复位释放后在空队列状态保持 auto_out_a_ready=1，在某个 clock 上升沿前经 auto_in_a_* 驱动 auto_in_a_valid=1 提交 1 项，并在该上升沿同时采样 auto_in_a_valid/auto_in_a_ready 与 auto_out_a_valid；随后保持输入空闲并逐拍观察 auto_out_a_valid 及握手沿。"
    expected: "空队列同拍入队沿 auto_out_a_valid 必须为 0，不存在输入到输出 valid 的组合直通；该条目最早在接受沿后第 2 个 clock 上升沿才在 auto_out_a 握手交付；auto_out_a_valid 不依赖同拍 auto_out_a_ready。"
    oracle: "独立软件 FIFO 相位模型（2 级×2 深、无组合直通、输出 valid 由已寄存空态决定）与输入握手沿时刻；语义为 inferred，待 O-1 确认。"
    completion: "入队沿与后续拍相位观察完整；该条目逐身份交付一次；排空后有限窗口无额外输出。"
    status: active
  - id: S-A-NO-BYPASS-FULL
    requirement: REQ-A-NO-BYPASS
    stimulus: "复位释放后下游 auto_out_a_ready=0，经 auto_in_a_* 连续接受 4 项使队列满；随后在某个 clock 上升沿前同时驱动 auto_out_a_ready=1 与 auto_in_a_valid=1（新第 5 项），在该上升沿采样 auto_in_a_ready、auto_out_a_valid/ready 及两端 payload；下一拍继续观察容量释放。"
    expected: "满队列即使同拍 auto_out_a_ready=1，auto_in_a_ready 在该上升沿仍为 0，第 5 项不被同拍接受；该拍仅交付最早条目，下一拍 auto_in_a_ready 才释放为 1；无丢失、重复或覆盖。"
    oracle: "独立软件 FIFO 模型（满态 enq_ready=0 不依赖同拍 deq_ready，下一拍容量释放）与输入/输出握手历史；语义为 inferred，待 O-1 确认。"
    completion: "同拍边界采样记录完整；第 5 项在下一拍才被接受并逐身份交付；全部条目结清且有限窗口无额外输出。"
    status: active
  - id: S-A-SIMUL-STEADY
    requirement: REQ-A-SIMUL
    stimulus: "复位释放后先经 auto_in_a_* 注入条目使两级队列处于非满且输出级非空状态（覆盖总 1 项与两级各 1 项），保持 auto_out_a_ready=1，同时上游连续多拍驱动 auto_in_a_valid=1 提交互不相同 A 请求，随后停止输入并排空。"
    expected: "在满足非满且输出级非空的每个 clock 上升沿，可同拍发生 auto_in_a 接受与 auto_out_a 交付，不插入额外空拍；连续拍维持每拍最多 1 项接受与 1 项交付，总占用稳定；接受顺序保持，不丢失、不重复、不覆盖。"
    oracle: "独立软件 FIFO 模型按同时 enq/deq 历史推进（占用与队首身份），不读取 DUT 指针；语义为 inferred，待 O-1 确认。"
    completion: "连续拍同拍事件逐拍记录并核对占用稳定与顺序；停止输入后全部已接受条目结清；有限窗口无额外输出。"
    status: active
  - id: S-D-ORDER-BASIC
    requirement: REQ-D-ORDER
    stimulus: "复位释放后，下游 D 生产者在 auto_out_d_* 端口以 auto_out_d_valid=1 依次提交可唯一区分的 D 响应 payload（data/source 等各不同），在 auto_out_d_valid=1 且 auto_out_d_ready=0 时保持 valid 与 payload 不变直至握手；上游保持 auto_in_d_ready=1；先空态单条，再连续多条并排空。"
    expected: "每个在 clock 上升沿 auto_out_d_valid&&auto_out_d_ready 同时为 1 被接受的 D 响应，按接受序号从 auto_in_d_valid&&auto_in_d_ready 的握手沿交付且恰好一次；首个输出不早于接受沿后第 2 个 clock 上升沿出现；不丢失、不重复、不乱序。"
    oracle: "仅由 auto_out_d_* 握手历史推进的独立软件 FIFO 模型（容量 4、两级 2 深、无组合直通、最小 2 周期延迟）按接受序号给出期望输出；模型语义来自 inferred 的 REQ-D-ORDER 与 RTL 结构，待 O-1 独立合同确认，不读取 DUT 内部状态或从输出反推答案。"
    completion: "排空后核对全部已接受 D 条目与已交付条目逐身份一一对应；最后一条交付后至少 4 个 clock 上升沿的观察窗口内 auto_in_d_valid=0 且无额外输出；A 通道无副作用。"
    status: active
  - id: S-D-ORDER-BACKPRESSURE
    requirement: REQ-D-ORDER
    stimulus: "复位释放后，下游 D 生产者按合法 valid/payload 保持规则经 auto_out_d_* 连续提交多条互不相同 D 响应；上游在 auto_in_d_ready 上施加多段非周期背压（含单拍、连续多拍与恢复），背压期间下游可继续提交至队列容量边界，随后释放并排空。"
    expected: "每次 auto_out_d 握手接受的响应仍按接受序号从 auto_in_d 握手交付且恰好一次；背压只延迟交付，不改变顺序、不丢失、不重复；最小接受沿到输出握手沿不少于 2 个 clock 周期。"
    oracle: "仅由 auto_out_d_* 握手历史与上游 ready 历史推进的独立软件 FIFO 模型；不读取 DUT 内部状态；模型容量/延迟语义为 inferred，待 O-1 确认。"
    completion: "全部已接受条目逐身份结清，无丢失/重复/乱序；排空后有限观察窗口内 auto_in_d_valid=0 且无额外输出；A 通道无副作用。"
    status: active
  - id: S-D-POINTER-WRAP
    requirement: REQ-D-ORDER
    stimulus: "复位释放后，下游 D 生产者以超过队列深度的连续流（至少 8 个可唯一区分 D 响应）经 auto_out_d_* 提交，中间插入多段单拍与多拍上游 auto_in_d_ready=0 背压使读写指针多次回绕，随后释放并排空；未握手时保持 valid 与 payload。"
    expected: "跨越指针回绕后仍按接受序号逐条从 auto_in_d 握手交付且恰好一次；无旧条目再现、无新条目覆盖未消费条目、无重复或丢失；背压与恢复不改变顺序。"
    oracle: "仅由 auto_out_d_* 握手历史推进的独立软件 FIFO 模型（2 项/级、2 级、容量 4），按接受序号核对全部交付；模型来自 inferred 语义，待 O-1 确认。"
    completion: "至少 8 个已接受条目全部逐身份结清；排空后至少 4 个 clock 上升沿内无额外输出；无覆盖或残留。"
    status: active
  - id: S-D-CAPACITY-FULL
    requirement: REQ-D-CAPACITY
    stimulus: "复位释放后上游保持 auto_in_d_ready=0，下游 D 生产者在 auto_out_d_valid=1 下经 auto_out_d_* 连续提交互不相同 D 响应并在未握手时保持；观察 auto_out_d_ready，在 auto_out_d_ready=0 后继续尝试第 5 项至少 2 拍；随后拉高 auto_in_d_ready 逐项排空。"
    expected: "空态时 auto_out_d_ready=1 且 auto_in_d_valid=0；背压下恰接受 4 项后 auto_out_d_ready=0，第 5 项在容量未释放前不被接受；释放 auto_in_d_ready 后按接受顺序交付全部 4 项，排空后 auto_out_d_ready 恢复 1、auto_in_d_valid=0。"
    oracle: "独立软件 FIFO 模型容量为 4（两级各 2 项），仅由 auto_out_d_* 握手历史推进；容量数值来自 inferred 的 BufferParams.default 结构，待 O-1 确认。"
    completion: "已接受 4 项与已交付 4 项逐身份对账且无覆盖；第 5 项在释放前始终未被接受；排空后有限窗口内无额外输出且空态电平成立。"
    status: active
  - id: S-D-CAPACITY-EMPTY
    requirement: REQ-D-CAPACITY
    stimulus: "复位释放后在空队列状态保持 auto_out_d_valid=0 若干拍，观察 auto_out_d_ready 与 auto_in_d_valid；随后单拍经 auto_out_d_* 提交 1 项并在 auto_in_d_ready=1 下排空，再次回到空态继续观察。"
    expected: "空态每拍 auto_out_d_ready=1 且 auto_in_d_valid=0；单条接受后输出最早在第 2 个 clock 上升沿可见并握手交付；排空后恢复空态电平；无虚假 valid 或提前输出。"
    oracle: "独立软件 FIFO 模型（空态 deq_valid=0、enq_ready=1、无组合直通）与 auto_out_d_* 握手历史；语义为 inferred，待 O-1 确认。"
    completion: "空态观察窗口内电平稳定；单条接受与交付逐身份结清；排空后有限窗口内无额外输出。"
    status: active
  - id: S-D-BACKPRESSURE-HOLD
    requirement: REQ-D-BACKPRESSURE
    stimulus: "复位释放后先经 auto_out_d_* 接受至少 1 项（覆盖 1 项与多项），上游拉低 auto_in_d_ready 持续多拍；期间下游可继续以合法握手提交新 D 响应；在背压期间每拍采样 auto_in_d_valid 与 auto_in_d_bits_opcode/size/source/data 及恒零字段；随后释放 auto_in_d_ready。"
    expected: "背压期间 auto_in_d_valid 保持 1；auto_in_d_bits_opcode/size/source/data 逐拍逐位稳定，不随新接受响应变化；未消费条目不被覆盖；释放后按接受顺序继续交付。"
    oracle: "独立软件 FIFO 模型输出队首身份，以及背压期间输出 valid 保持与 payload 稳定不变量；不读取 DUT 内部状态；语义为 inferred，待 O-1 确认。"
    completion: "背压各拍稳定观察记录完整；释放后全部已接受条目逐身份结清；无覆盖、丢失、重复或额外输出。"
    status: active
  - id: S-D-BACKPRESSURE-LIMIT
    requirement: REQ-D-BACKPRESSURE
    stimulus: "复位释放后在 auto_in_d_ready=0 下经 auto_out_d_* 填至不同占用水平（1、2、3、4 项），每个水平保持背压并继续以合法握手尝试注入；记录背压期间实际接受次数与 auto_out_d_ready；随后排空。"
    expected: "背压期间接受的条目数不超过队列空闲容量，总数不超过 4；满后 auto_out_d_ready=0；释放后所有已接受条目按接受顺序结清且无覆盖。"
    oracle: "独立软件 FIFO 模型按 auto_out_d_* 握手历史与容量 4 计算占用和接受上限；语义为 inferred，待 O-1 确认。"
    completion: "各占用水平接受数不超容量且逐身份对账；排空后有限窗口无额外输出、无覆盖或残留。"
    status: active
  - id: S-D-FIELDS-PATTERNS
    requirement: REQ-D-FIELDS
    stimulus: "复位释放后经 auto_out_d_* 按接受顺序注入多条 D 响应，逐条覆盖 opcode[3:0]、size[1:0]、source[4:0]、data[63:0] 的全 0、全 1、单比特走 1、0xAAAA 与 0x5555 交替及可唯一识别组合。"
    expected: "每条在 auto_in_d 握手沿输出的 opcode/size/source/data 与 auto_out_d 输入握手沿记录的对应字段逐位相等；字段间无串位或错位，条目按接受序号交付且恰好一次；恒零字段另见 S-FIELD-D-ZERO。"
    oracle: "独立输入握手历史（auto_out_d_* 沿采样）按位宽 4/2/5/64 逐字段比较；不读取 DUT 内部存储；字段映射为 inferred，待独立接口合同确认。"
    completion: "所有位模式样本逐字段比较完成且全部条目逐身份结清；排空后有限窗口无额外输出；无字段串位或丢失。"
    status: active
  - id: S-D-NO-BYPASS-EMPTY
    requirement: REQ-D-NO-BYPASS
    stimulus: "复位释放后在空队列状态保持 auto_in_d_ready=1，在某个 clock 上升沿前经 auto_out_d_* 驱动 auto_out_d_valid=1 提交 1 项，并在该上升沿同时采样 auto_out_d_valid/auto_out_d_ready 与 auto_in_d_valid；随后保持输入空闲并逐拍观察 auto_in_d_valid 及握手沿。"
    expected: "空队列同拍入队沿 auto_in_d_valid 必须为 0，不存在输入到输出 valid 的组合直通；该条目最早在接受沿后第 2 个 clock 上升沿才在 auto_in_d 握手交付；auto_in_d_valid 不依赖同拍 auto_in_d_ready。"
    oracle: "独立软件 FIFO 相位模型（2 级×2 深、无组合直通、输出 valid 由已寄存空态决定）与输入握手沿时刻；语义为 inferred，待 O-1 确认。"
    completion: "入队沿与后续拍相位观察完整；该条目逐身份交付一次；排空后有限窗口无额外输出。"
    status: active
  - id: S-D-NO-BYPASS-FULL
    requirement: REQ-D-NO-BYPASS
    stimulus: "复位释放后上游 auto_in_d_ready=0，经 auto_out_d_* 连续接受 4 项使队列满；随后在某个 clock 上升沿前同时驱动 auto_in_d_ready=1 与 auto_out_d_valid=1（新第 5 项），在该上升沿采样 auto_out_d_ready、auto_in_d_valid/ready 及两端 payload；下一拍继续观察容量释放。"
    expected: "满队列即使同拍 auto_in_d_ready=1，auto_out_d_ready 在该上升沿仍为 0，第 5 项不被同拍接受；该拍仅交付最早条目，下一拍 auto_out_d_ready 才释放为 1；无丢失、重复或覆盖。"
    oracle: "独立软件 FIFO 模型（满态 enq_ready=0 不依赖同拍 deq_ready，下一拍容量释放）与输入/输出握手历史；语义为 inferred，待 O-1 确认。"
    completion: "同拍边界采样记录完整；第 5 项在下一拍才被接受并逐身份交付；全部条目结清且有限窗口无额外输出。"
    status: active
  - id: S-D-SIMUL-STEADY
    requirement: REQ-D-SIMUL
    stimulus: "复位释放后先经 auto_out_d_* 注入响应使两级队列处于非满且输出级非空状态（覆盖总 1 项与两级各 1 项），保持 auto_in_d_ready=1，同时下游连续多拍驱动 auto_out_d_valid=1 提交互不相同 D 响应，随后停止输入并排空。"
    expected: "在满足非满且输出级非空的每个 clock 上升沿，可同拍发生 auto_out_d 接受与 auto_in_d 交付，不插入额外空拍；连续拍维持每拍最多 1 项接受与 1 项交付，总占用稳定；接受顺序保持，不丢失、不重复、不覆盖。"
    oracle: "独立软件 FIFO 模型按同时 enq/deq 历史推进（占用与队首身份），不读取 DUT 指针；语义为 inferred，待 O-1 确认。"
    completion: "连续拍同拍事件逐拍记录并核对占用稳定与顺序；停止输入后全部已接受条目结清；有限窗口无额外输出。"
    status: active
  - id: S-INDEP-A-STALL-D-FLOW
    requirement: REQ-INDEPENDENCE
    stimulus: "复位释放后令 A 通道下游 auto_out_a_ready=0 并经 auto_in_a_* 填满 A 队列保持持续背压，同时在 D 通道由下游生产者经 auto_out_d_* 提交若干互不相同 D 响应、上游 auto_in_d_ready=1 接收；随后释放 A 并排空。"
    expected: "A 通道背压/满队列期间，D 通道的 auto_out_d_ready 接受与 auto_in_d_valid 交付按独立 FIFO 预期正常推进，顺序与延迟不受 A 影响；A 侧条目在释放后按序结清；两侧互不覆盖、无额外响应。"
    oracle: "两个彼此独立的软件 FIFO 模型（A 与 D 各自由自身输入握手历史推进）；语义为 inferred，待 O-1 确认。"
    completion: "两侧全部已接受条目逐身份结清；D 侧在 A 背压期间无额外阻塞或丢失；排空后有限窗口无额外输出。"
    status: active
  - id: S-INDEP-D-STALL-A-FLOW
    requirement: REQ-INDEPENDENCE
    stimulus: "复位释放后令 D 通道上游 auto_in_d_ready=0 并经 auto_out_d_* 填满 D 队列保持持续背压，同时在 A 通道由上游生产者经 auto_in_a_* 提交若干互不相同 A 请求、下游 auto_out_a_ready=1 接收；随后释放 D 并排空。"
    expected: "D 通道背压/满队列期间，A 通道的 auto_in_a_ready 接受与 auto_out_a_valid 交付按独立 FIFO 预期正常推进，顺序与延迟不受 D 影响；D 侧条目在释放后按序结清；两侧互不覆盖、无额外响应。"
    oracle: "两个彼此独立的软件 FIFO 模型（A 与 D 各自由自身输入握手历史推进）；语义为 inferred，待 O-1 确认。"
    completion: "两侧全部已接受条目逐身份结清；A 侧在 D 背压期间无额外阻塞或丢失；排空后有限窗口无额外输出。"
    status: active
  - id: S-RESET-BOUNDARY
    requirement: REQ-RESET
    stimulus: "分别在空队列与有在途条目（A/D 各若干已接受但未交付）状态下，在非 clock 上升沿时刻异步断言 reset 为高并保持若干拍后释放；释放后经 auto_in_a_* 与 auto_out_d_* 注入新条目并尝试从 auto_out_a_* 与 auto_in_d_* 消费，记录复位前旧条目身份与复位后新条目身份。"
    expected: "可观察部分：reset 有效期间及释放后队列表现为空（auto_in_a_ready=1、auto_out_a_valid=0、auto_out_d_ready=1、auto_in_d_valid=0），复位后可接受并交付新条目；在途旧条目是否取消、部分写入终态、RAM 未初始化可见性及释放后准入拍边界待独立合同确认，当前不判 PASS。"
    oracle: "尚无独立复位/协议合同（O-3）；仅能从 RTL 推断指针与 maybe_full 清零而 RAM 无复位，不能作为独立证明，也不把清空现象当正确性依据。"
    completion: "由设计 owner/协议 owner 提供本地复位合同并确认生效沿、在途取消与释放后准入规则后，补定向比较并核对新旧条目结清；确认前保持 deferred，不声称已验证。"
    status: deferred
    reason: "复位生效沿、在途条目取消与 RAM 未初始化可见性缺独立合同（O-3）；由设计 owner/协议 owner 提供本地复位合同并重启确认"
  - id: S-FIELD-A-CROP
    requirement: REQ-FIELD-A-CROP
    stimulus: "复位释放后由上游 A 生产者在 auto_in_a_* 提交携带非零 param[2:0] 与 corrupt=1 的合法 A 请求并完成到 auto_out_a_* 的握手交付，同时覆盖其余可见字段的可识别取值。"
    expected: "auto_out_a_bits_* 导出端口无 param/corrupt 位，无法从顶层观察内部 117 bit 中这两位是否透传；其余 opcode/size/source/address/mask/data 的字段保真归 S-A-FIELDS-PATTERNS；不伪造 param/corrupt 端到端 PASS。"
    oracle: "无独立可观察判据（O-2）；仅端口形状确认裁剪存在，是否为预期接口切点需独立接口合同确认。"
    completion: "设计 owner 提供 A 通道接口合同或父级/接口层合法观察路径后，定义 param/corrupt 的期望并补端到端比较；确认前保持 deferred 与 gap。"
    status: deferred
    reason: "auto_out_a_bits_* 无 param/corrupt 导出位，无独立可观察判据（O-2）；需设计 owner 提供接口合同或合法观察路径"
  - id: S-FIELD-D-ZERO
    requirement: REQ-FIELD-D-ZERO
    stimulus: "复位释放后由下游 D 生产者在 auto_out_d_* 提交多条合法 D 响应（覆盖不同 opcode/size/source/data 取值）并完成到 auto_in_d_* 的握手交付；在每个 auto_in_d_valid&&auto_in_d_ready 上升沿采样 auto_in_d_bits_param/sink/denied/corrupt。"
    expected: "可观察结构事实：auto_in_d_bits_param[1:0]/sink/denied/corrupt 恒为 0（D 输入侧无这些源字段）；裁剪是否为预期切点及非零 denied/corrupt 语义待独立合同确认，不把恒 0 计为功能透传 PASS。"
    oracle: "无独立接口合同（O-2）；端口形状显示输入侧缺少对应源字段并绑常量 0，不能证明上游需要的一致性或错误语义。"
    completion: "设计 owner 确认 D 侧常量绑零是否为预期切点；若上游需要 denied/corrupt 等语义则提供接口合同或修复端口并重新启动确认；确认前保持 deferred 与 gap。"
    status: deferred
    reason: "D 输入侧无 param/sink/denied/corrupt 源字段，恒零仅结构观察且裁剪是否预期未确认（O-2）；需设计 owner 确认接口合同"
```

## 观察点、禁止副作用与完成义务

- 观察点：每个场景在对应输入/输出握手上升沿采样两端 valid/ready 与 payload，记录接受序号与交付序号；A 输出字段为 opcode[3:0]/size[1:0]/source[4:0]/address[29:0]/mask[7:0]/data[63:0]，D 输出字段为 opcode[3:0]/size[1:0]/source[4:0]/data[63:0] 以及 param[1:0]/sink/denied/corrupt；背压期间逐拍采样输出电平与 payload 稳定性。
- 禁止副作用：A 通道活动不得改变 D 通道输出、ready 或完成时间，反之亦然；单通道场景中另一侧保持空闲时不得出现虚假 valid；仅复位场景断言 reset；任何场景不得写 DUT 内部状态或依赖内部指针值作为判据。
- 完成义务：所有在输入握手沿被接受的条目必须在有限观察窗口内逐身份交付且恰好一次；最后一条交付后至少 4 个 clock 上升沿内无额外输出；背压期间无覆盖或丢失；输入侧不得遗留未说明的 accepted 条目；未执行场景不得标为 PASS。

## 未分类来源与残余范围

| 来源/项目 | 分类 | 处置与承接 |
|---|---|---|
| ICacheCtrlBuffer/design__icache_ctrl_buffer.md | 仅身份与切点 | 无行为条款，不产生行为要求；逐行映射见 ICacheCtrlBuffer-line-map.md |
| ICacheCtrlBuffer/verification__icache_ctrl_buffer.md | 仅验证状态 | 无独立行为合同；逐行映射见 ICacheCtrlBuffer-line-map.md |
| ICacheCtrlBuffer/MemBlock.scala:305-315 | 参数化实例 | BufferParams.default 具体值未独立确认（O-1）；容量 4 与两级结构仅为当前生成 RTL 推断 |
| ICacheCtrlBuffer/filelist.f | 构建入口 | 非行为来源，不产生检查点 |
| ICacheCtrlBuffer/ram_2x117.sv、ICacheCtrlBuffer/ram_2x80.sv | 存储原语 | RAM 无复位、空态内容未定义（O-3）；不产生独立可验证行为 |
| 跨通道事务配对、仲裁、重排序、一致性、死锁避免 | out-of-domain | 父级 frontend_bridge 与上下游 TileLink 节点承接，本层不设检查点 |
| 非法协议输入（valid 撤销、握手前改 payload） | 不在合法功能域 | O-4 待用户提供协议/上游约束；不作为合法功能反例 |
| 故障、拒绝、重试与权限错误响应 | na | DUT 导出端口无对应响应字段；D denied/corrupt 绑零语义见 S-FIELD-D-ZERO |

残余与未确认项：O-1（独立行为合同与 BufferParams.default 参数值）、O-2（A 裁剪与 D 绑零接口切点）、O-3（复位语义与在途取消）、O-4（合法输入域与 TileLink producer 约束）、O-5（版本基线）、O-6（验收口径）。全部行为要求保持 inferred/open；S-RESET-BOUNDARY、S-FIELD-A-CROP、S-FIELD-D-ZERO 为 deferred/gap，关闭前不声称已验证，不将清空现象或恒零观察当作功能正确性证明。

## 实现与检查计划

后续阶段按本文件场景 ID 实现 tests 与模型/checker：每个 active 场景以 pytest 场景标记关联唯一 ID，驱动端按硬件事务描述在 auto_in_a_* 或 auto_out_d_* 送合法事务并遵守 valid/payload 保持，观察端在对应握手沿采样并用独立软件 FIFO/输入历史比较；覆盖组按行为族与结果域建立语义 bin，并在 tests 或 coverage 中实现一致性自检，核对每个 requirement 至少有一个场景或显式处置、矩阵引用的 scenario 均存在、未执行场景不出现 pass/fail。本阶段只维护验证规格与来源映射，不运行测试，也不提前填写执行结果。

## 基础 API 事务接口与最小合法判据

阶段 9 在现有 env/__init__.py 与 transactions.py 职责内固定基础事务 API 语义，供后续基础 API 测试调用；测试不直接写物理引脚，也不在 Execution 内调用额外 Step。

- 请求发射（queued intent）：`submit_a(ARequest)` / `submit_d(DResponse)` 仅把事务交给唯一 Producer Driver 排队，返回句柄；返回句柄不代表 DUT 已接受或响应已交付，也不改变 ready 电平。
- 输入接受（acceptance）：`send_a/send_d` 与 `await_submit(handle)` 等到输入握手沿（输入 valid && ready 同拍为 1），只确认输入被接受，不等待响应；接受序号由独立模型在输入握手历史中按序建立。
- 响应交付（delivery）：`wait_delivery_a/wait_delivery_d`（别名 `receive_a/receive_d`）等待输出握手沿并返回 `Delivery` 记录。`Delivery.expected_fields` 来自 env 按输入握手沿记录的独立输入历史（队首、零基接受序号），不读取 DUT 输出或内部状态生成；`observed_fields` 是同一 `DriveStable` 不可变快照上的输出字段。checker 已在同快照逐字段比较，测试可再用 `mismatches()/assert_matches()` 核对记录；超时返回明确 TimeoutError，不补造响应。
- 结束（settle）：`finish(timeout_cycles, observe_cycles)` 等待 Producer 队列与模型 outstanding 均结清，核对全部已接受条目逐身份交付一次，并在观察窗口内确认无额外输出；不 reset、不改 ready、不补响应，未结清时抛 TimeoutError。
- 合法域与字段校验：`ARequest` 必须提供全部 8 个 A 输入字段 opcode[3:0]/param[2:0]/size[1:0]/source[4:0]/address[29:0]/mask[7:0]/data[63:0]/corrupt；`DResponse` 必须提供全部 4 个 D 输入字段 opcode[3:0]/size[1:0]/source[4:0]/data[63:0]。`from_mapping` 与直接构造均拒绝未知字段、缺失字段、布尔/非整数类型和越界无符号值（`ValueError`/`TypeError`），不默认补零、不截断。env 的 ready 电平只接受 bool，周期/超时参数只接受正整数。未确认的协议级 producer 约束（对齐、opcode/mask 组合、valid 撤销规则）保持 O-4 open，不臆造拒绝规则。
- 最小合法事务与独立判据：后续基础 API 测试的最小合法事务即满足上述真实导出输入字段全集与位宽边界的单条 A 请求或 D 响应（如单条 A 请求输入所有字段后，输入沿后第 2 个上升沿起由 auto_out_a 握手交付；单条 D 响应经 auto_out_d 接受后由 auto_in_d 交付），独立 expected 取输入历史记录或软件 FIFO 模型队首的可见字段（A 为 opcode/size/source/address/mask/data，D 为 opcode/size/source/data），并核对恰好交付一次、排空后无额外输出及另一通道无副作用；即使模型阶段被关闭或后续才实现，这一独立 expected 也不可取消。A 的 param/corrupt 与 D 的 param/sink/denied/corrupt 观测边界仍受 O-2 约束，不因 API 交付记录而升级为功能 PASS。

## 退出与残余

当前交付为阶段 4 的验证规格细化：16 条 requirement 均有场景或显式 deferred 处置，至少一个 active 场景；所有 active 场景为 planned，尚未执行，不填写 pass/fail。S-RESET-BOUNDARY、S-FIELD-A-CROP、S-FIELD-D-ZERO 保持 deferred/gap，须取得 O-1、O-2、O-3 独立合同后补做；跨通道事务协作为 out-of-domain，由父级承接。最终结果以后续真实运行与 Checker 验收为准。
