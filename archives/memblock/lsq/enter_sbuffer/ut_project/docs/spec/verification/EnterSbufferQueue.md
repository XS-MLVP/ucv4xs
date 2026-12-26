

# EnterSbufferQueue 验证规格

## 范围与依据状态

本文件与 `docs/spec/design/EnterSbufferQueue.md` 是同一份验证合同。当前 `document_mode=derive`，工作区没有独立原始规格或接口合同，因此全部 expected 依据均为 `inferred` 或 `open`，没有 `confirmed` 要求。本阶段只维护场景与类别 × 结果域矩阵，矩阵中的 `planned` 表示计划，不是 PASS；尚未执行的场景不填写 pass 或 fail。真实结果由后续同轮原生运行、比较和完成义务给出。

所有预期答案来自设计规格中已声明的 20 条 requirements 与独立软件账本，不读取 DUT 内部 `allocated_*`、`entries_*`、`enqPtrVec_*`、`deqPtrVec_*` 作为 oracle。

## 硬件事务与观察约定

### 时钟、复位与握手

本 DUT 在 `clock` 上升沿采样并更新状态寄存器；`reset` 为异步高有效输入，复位期间和释放后的观察点均为公开端口。输入接受是握手事件：上游 DeqModule 在 `clock` 上升沿同时满足 `io_fromDeqModule_i_valid=1` 与 `io_fromDeqModule_i_ready=1` 时，该路请求才被接受并获得新的 UID；未握手的输入尝试不分配 UID、不写入、不产生 credit。输出完成也是握手事件：下游 Sbuffer 在 `clock` 上升沿同时满足 `io_toSbuffer_req_i_valid=1` 与 `io_toSbuffer_req_i_ready=1` 时，该路请求被消费；仅在该输出真实 fire 且请求保存的 credit 为真时，组合输出 `io_deqPtrMove_i` 在同一拍为 1。`io_empty` 是反映当前排队请求数的电平输出，在上升沿更新后按新的排队数反映。

### 端口角色与责任边界

- 上游生产者 DeqModule 通过 `io_fromDeqModule_0` 与 `io_fromDeqModule_1` 送请求，每路 payload 为 `bits_addr[47:0]`、`bits_vaddr[49:0]`、`bits_data[127:0]`、`bits_mask[15:0]`、`bits_wline`；仅 lane0 有 `bits_deqPtrMove`，lane1 的 credit 固定为 true。单元测试代驱的上游只承担接口角色，不把 DeqModule 的 ROB 退休、地址旋转、跨页拆分或 CBO FSM 行为当作本层观察。
- 下游消费者 Sbuffer 通过 `io_toSbuffer_req_0/1` 接收输出并驱动 `io_toSbuffer_req_0_ready` 与 `io_toSbuffer_req_1_ready`；本层只检查这两个输出端口的 valid、payload、握手与消费脉冲，不证明 Sbuffer 内部合并和写回时序。
- 消费观测端 SQ 通过 `io_deqPtrMove_0` 与 `io_deqPtrMove_1` 接收组合消费脉冲；脉冲与本拍输出 fire 对齐，不是跨拍寄存器事件。
- 合法输入域使用前缀约束：`io_fromDeqModule_1_valid=1` 时 `io_fromDeqModule_0_valid` 必须为 1；`io_toSbuffer_req_1_ready=1` 时 `io_toSbuffer_req_0_ready` 必须为 1。非法前缀与越宽 payload 由适配层静态拒绝，不作为 DUT 动态反例；ready 前缀来源仍为 open。

### 独立 oracle 与身份记账

独立 oracle 由三部分组成：按接受事件维护的 UID 队列、按 UID 保存的输入 payload 与 credit 标记、以及按已接受与已消费事件维护的排队数。UID 只在输入握手沿建立，payload 在输入握手沿从对应输入端口采样；credit 对 lane0 采样 `io_fromDeqModule_0_bits_deqPtrMove`，对 lane1 固定为 true。输出有效 lane 的 payload 在每次输出 fire 拍逐字段比较；`io_deqPtrMove_i` 的 expected 为对应输出 fire 与该 UID 保存 credit 的逻辑与。无效 lane 的 payload 不比较。代表性错误算法包括 ready 使用旧占用 n 而不含同拍 d、接受拍组合直通新 payload、未按 lane 压紧、empty 在满队列同拍等量出入时产生伪空拍、credit 不随压紧或复用更新、未用 fire 门控 deqPtrMove、复位后仍输出旧 UID；场景设计使正确算法与这些错误产生不同观察。

## 类别 × 结果域矩阵

下表为行为族 × 适用结果域的分类矩阵；每格给出状态与场景 ID。`planned` 仅为计划，不是 PASS；`gap`、`na`、`out-of-domain` 均在正文与 YAML `behavior_matrix` 中给出理由与承接方。

| 行为族 × 结果域 | 正常完成 | 背压保持 | 同拍复用 | credit 脉冲 | 复位取消 | 开放缺口与出域 |
|---|---|---|---|---|---|---|
| G-RESET | planned S-RESET-IDLE | na 复位场景不消费旧请求 | na 复位清空 | planned S-RESET-OUTSTANDING | planned S-RESET-IDLE、S-RESET-OUTSTANDING | gap S-RESET-EDGE、S-RESET-DATA；out-of-domain 上下游复位由各自层承接 |
| G-ADMIT | planned S-ADMIT-SINGLE、S-ADMIT-DUAL、S-ADMIT-PARTIAL、S-ADMIT-BLOCKED | planned S-ADMIT-PARTIAL、S-ADMIT-BLOCKED | planned S-ADMIT-READY | planned S-ADMIT-PARTIAL | na 由 G-RESET 承接 | gap S-DOMAIN-STATIC；out-of-domain 未接受后项重排由 DeqModule 承接 |
| G-ORDER | planned S-ORDER-FIFO | planned S-ORDER-COMPACT | planned S-ORDER-NO-BYPASS | planned S-ORDER-FIFO | na 由 G-RESET 承接 | out-of-domain full/freeCount 观察缺口；na 无错误响应域 |
| G-HOLD | planned S-HOLD-BACKPRESSURE | planned S-HOLD-BACKPRESSURE | planned S-HOLD-BACKPRESSURE | planned S-HOLD-BACKPRESSURE | na 由 G-RESET 承接 | out-of-domain Sbuffer 内部合并与接收时序 |
| G-REUSE | planned S-REUSE-ONE-ONE、S-REUSE-TWO-TWO、S-REUSE-ONE-TWO、S-REUSE-TWO-ONE | planned S-REUSE-TWO-ONE | planned S-REUSE-ONE-ONE、S-REUSE-TWO-TWO、S-REUSE-ONE-TWO、S-REUSE-TWO-ONE、S-REUSE-FULL | planned S-CREDIT-SAME-CYCLE | na 由 G-RESET 承接 | out-of-domain 上游重排由 DeqModule 承接 |
| G-CREDIT | planned S-CREDIT-PRESERVE | planned S-CREDIT-PRESERVE | planned S-CREDIT-SAME-CYCLE | planned S-CREDIT-PRESERVE、S-CREDIT-SPLIT-PAIR、S-CREDIT-SPLIT-SEPARATE、S-CREDIT-ZERO | planned S-RESET-OUTSTANDING | out-of-domain credit 生成算法由 DeqModule 与 CBO 承接 |
| G-PAYLOAD | planned S-PAYLOAD-WALK、S-PAYLOAD-ROTATE | planned S-PAYLOAD-ROTATE | planned S-PAYLOAD-ROTATE | na 由 G-CREDIT 承接 | gap S-RESET-DATA | out-of-domain prefetch/vecValid 未导出 |
| G-IDLE | planned S-IDLE-NOISE | planned S-IDLE-NOISE | na 空队列无复用 | na 无请求消费 | na 由 G-RESET 承接 | out-of-domain 上游无有效输入时不发射不由本层证明 |
| G-CONCURRENT | planned S-CONCURRENT-CONSERVE、S-CONCURRENT-THROUGHPUT | planned S-CONCURRENT-CONSERVE | planned S-CONCURRENT-THROUGHPUT | planned S-CONCURRENT-CONSERVE | na 由 G-RESET 承接 | out-of-domain 上游随机生产者分布由环境建模 |

大空间说明：本 DUT 固定为 2 个物理槽和 2 路前缀接口，占用、ready 组合、输入 valid 前缀与 credit 组合的合法状态空间有限，因此对容量、压紧、复用、credit 门控和复位采用定向穷举关键交叉；持续流量与长随机序列由带记录种子的合法前缀随机场景补足。不要求全笛卡尔积，但每个高风险的时序交叉均给出可区分样本。


## 场景与完成义务

每个场景只关联一条已声明 requirement，stimulus 用硬件事务描述生产者、端口、前态与生效条件，expected 指明接收端在哪个沿检查哪个输出以及握手、单周期事件、保持电平或组合传播语义。`status: active` 表示计划在原生 DUT 上执行；开放项与观察缺口在 `behavior_matrix` 中保持 `gap`，不把计划写成 PASS。

```yaml
kind: verification
dut: EnterSbufferQueue
behavior_matrix:
  - scenario: S-RESET-IDLE
    outcome: 复位期间与释放后状态及新 UID 正常完成
    status: planned
  - scenario: S-RESET-OUTSTANDING
    outcome: 在途请求复位取消且旧 UID 无消费脉冲
    status: planned
  - scenario: S-RESET-OUTSTANDING
    outcome: 上游分配与下游 Sbuffer 复位行为
    status: out-of-domain
    reason: 上游 DeqModule 分配与下游 Sbuffer 复位由各自层承接，本层只观察 EnterSbufferQueue 端口
  - scenario: S-RESET-EDGE
    outcome: 复位断言与释放相位端口观察
    status: planned
  - scenario: S-RESET-EDGE
    outcome: 复位生效沿与最小保持拍数合同判定
    status: gap
    reason: R-RESET-EDGE 为 open，缺少设计 owner 确认的同步或异步语义、最小保持拍数和释放后可用拍，需合同确认后补定向比较
  - scenario: S-RESET-DATA
    outcome: 有效 lane payload 逐位比较
    status: planned
  - scenario: S-RESET-DATA
    outcome: 无效 lane payload 确定性约定
    status: gap
    reason: R-RESET-DATA-OPEN 为 open，data entry 无复位且缺设计 owner 对无效 lane payload 的约定，当前不比较无效 lane
  - scenario: S-DOMAIN-STATIC
    outcome: 非法 valid 前缀与越宽 payload 静态拒绝
    status: planned
  - scenario: S-DOMAIN-STATIC
    outcome: Sbuffer ready 前缀合同确认
    status: gap
    reason: R-DOMAIN-LEGAL 为 open，工作区无 Sbuffer.scala 或 Sbuffer 接口合同，ready1 蕴含 ready0 的来源待确认，需设计 owner 或上层接口提供合同
  - scenario: S-ADMIT-READY
    outcome: 占用 0/1/2 与合法 ready 组合的容量 2-n+d 正常完成
    status: planned
  - scenario: S-ADMIT-SINGLE
    outcome: 单路 lane0 接受与消费正常完成
    status: planned
  - scenario: S-ADMIT-DUAL
    outcome: 双路同拍接受与按序消费正常完成
    status: planned
  - scenario: S-ADMIT-PARTIAL
    outcome: 仅 lane0 接受且未握手后项重排
    status: planned
  - scenario: S-ADMIT-PARTIAL
    outcome: 未接受后项的上游重排整机行为
    status: out-of-domain
    reason: 未接受后项重排由 DeqModule 承接，本层只核对未握手不分配 UID 及重排后的接口角色
  - scenario: S-ADMIT-BLOCKED
    outcome: 满队列无输出 fire 时输入阻塞
    status: planned
  - scenario: S-ORDER-FIFO
    outcome: 多 UID 顺序消费不重复不丢失
    status: planned
  - scenario: S-ORDER-FIFO
    outcome: full 与 freeCount 观察
    status: out-of-domain
    reason: full 与 freeCount 未导出到当前 top 端口，按设计规格观察缺口由 DeqModule 组合层承接，需上层消费者合同或导出新 top 后补测
  - scenario: S-ORDER-FIFO
    outcome: 错误或故障响应结果域
    status: na
    reason: EnterSbufferQueue 无错误端口或故障响应域，当前合同不适用错误结果域
  - scenario: S-ORDER-COMPACT
    outcome: 仅消费 lane0 后旧第二项压紧到 lane0
    status: planned
  - scenario: S-ORDER-NO-BYPASS
    outcome: 接受拍无组合直通且边沿后新 payload 可见
    status: planned
  - scenario: S-ORDER-EMPTY
    outcome: 逐拍 empty 与排队数一致及排空
    status: planned
  - scenario: S-HOLD-BACKPRESSURE
    outcome: 多拍背压保持稳定且恢复后恰好消费
    status: planned
  - scenario: S-HOLD-BACKPRESSURE
    outcome: Sbuffer 内部合并与接收时序
    status: out-of-domain
    reason: Sbuffer 内部合并、接收与写回时序由下游 Sbuffer 层承接，不由本 DUT 证明
  - scenario: S-REUSE-ONE-ONE
    outcome: n=1 d=1 同拍一进一出复用
    status: planned
  - scenario: S-REUSE-TWO-TWO
    outcome: n=2 d=2 同拍两进两出复用
    status: planned
  - scenario: S-REUSE-ONE-TWO
    outcome: n=1 d=1 同拍一出一进二
    status: planned
  - scenario: S-REUSE-TWO-ONE
    outcome: n=2 d=1 同拍一出二进一与压紧
    status: planned
  - scenario: S-REUSE-FULL
    outcome: 满队列 d=0/1/2 的 ready 与接受上限
    status: planned
  - scenario: S-CREDIT-PRESERVE
    outcome: credit 保存与仅在真实 fire 时门控脉冲
    status: planned
  - scenario: S-CREDIT-SPLIT-PAIR
    outcome: 半写对同拍消费总 credit 为 1
    status: planned
  - scenario: S-CREDIT-SPLIT-SEPARATE
    outcome: 半写对分拍消费总 credit 为 1
    status: planned
  - scenario: S-CREDIT-ZERO
    outcome: credit 为假请求消费无脉冲
    status: planned
  - scenario: S-CREDIT-SAME-CYCLE
    outcome: 同拍新旧 credit 隔离
    status: planned
  - scenario: S-CREDIT-SAME-CYCLE
    outcome: credit 生成算法
    status: out-of-domain
    reason: 跨页拆分与 CBO.zero 的 credit 生成算法在 DeqModule 与 CBO 逻辑，本层只保存并门控输出
  - scenario: S-PAYLOAD-WALK
    outcome: 5 字段 walking 位模式逐位保留
    status: planned
  - scenario: S-PAYLOAD-ROTATE
    outcome: 槽位回绕与压紧下 payload 不串扰
    status: planned
  - scenario: S-PAYLOAD-ROTATE
    outcome: prefetch 与 vecValid 字段透传
    status: out-of-domain
    reason: prefetch 与 vecValid 未导出到当前 top 端口，由上层 Sbuffer 或 DeqModule 或设计 owner 承接，需接口合同或导出新 top 后补测
  - scenario: S-IDLE-NOISE
    outcome: 禁用输入噪声无副作用及后续正常事务
    status: planned
  - scenario: S-IDLE-NOISE
    outcome: 空闲拍 credit 为真消费脉冲
    status: na
    reason: 禁用输入且空队列时无请求接受与输出，credit 消费结果域不适用
  - scenario: S-CONCURRENT-CONSERVE
    outcome: 带种子随机流量 UID 守恒与最终排空
    status: planned
  - scenario: S-CONCURRENT-THROUGHPUT
    outcome: 持续 ready 与合法前缀流量守恒无停顿
    status: planned
scenarios:
  - id: S-RESET-IDLE
    requirement: R-RESET-STATE
    stimulus: 队列为空且 io_empty=1 时上游 DeqModule 在 io_fromDeqModule_0_valid 与 io_fromDeqModule_1_valid 保持 0，驱动 reset 从低变高并保持至少一个 clock 上升沿再释放；释放后在 io_fromDeqModule_0 端口以合法前缀提交一个新 UID 的 addr/vaddr/data/mask/wline 与 deqPtrMove=true。
    expected: 复位有效期间及释放后首个 clock 上升沿 io_empty 为 1、io_toSbuffer_req_0_valid 与 io_toSbuffer_req_1_valid 为 0、io_fromDeqModule_0_ready 与 io_fromDeqModule_1_ready 为 1、io_deqPtrMove_0 与 io_deqPtrMove_1 为 0；新 UID 仅在 io_fromDeqModule_0_valid 与 io_fromDeqModule_0_ready 同时为真的上升沿被接受，随后在 io_toSbuffer_req_0_valid 与 io_toSbuffer_req_0_ready 同时为真的上升沿返回一次且 io_deqPtrMove_0 在同拍为 1。
    oracle: 独立 UID 账本与设计规格 R-RESET-STATE（inferred，无独立文档）；不读取 DUT 内部 allocated 或指针。
    completion: 复位释放后观察至少一个新 UID 的接受、输出握手与消费脉冲，账本无旧 UID 残留且最终 io_empty=1；复位期间逐拍检查输出状态。
    status: active
  - id: S-RESET-OUTSTANDING
    requirement: R-RESET-STATE
    stimulus: 先在队列中保留 1 项或 2 项在途请求（包含 lane0 credit=false 与 lane1 credit=true 组合），在下游 io_toSbuffer_req_0_ready 与 io_toSbuffer_req_1_ready 为 0 的背压下断言 reset 并保持至少一个 clock 上升沿后释放；释放后通过 io_fromDeqModule_0/1 提交新 UID 并消费。
    expected: reset 断言后及释放后首拍旧 UID 不出现在 io_toSbuffer_req_0/1_valid 或有效 lane 的 payload，io_empty=1，io_deqPtrMove_0/1 不因旧请求产生脉冲；新 UID 在真实输出 fire 拍才按保存的 credit 产生脉冲，旧 UID 由复位中止并独立记账。
    oracle: 独立 UID 账本记录旧 UID 为 reset-aborted、新 UID 正常接受与消费；依据设计规格 R-RESET-STATE（inferred）。
    completion: 旧 UID 均无输出且无消费脉冲，新 UID 恰好消费一次，最终 io_empty=1 且账本无未结清项。
    status: active
  - id: S-RESET-EDGE
    requirement: R-RESET-EDGE
    stimulus: 在空闲与存在 1 项在途请求两种前态下由测试环境在 clock 上升沿之外及靠近上升沿的相位驱动 reset 断言与释放，并在断言前后逐拍记录 io_empty、io_fromDeqModule_0/1_ready、io_toSbuffer_req_0/1_valid 与 io_deqPtrMove_0/1；具体同步或异步语义待合同确认。
    expected: 记录 reset 断言与释放沿前后各端口值，并与当前 RTL 推断的异步高有效行为对照；独立合同未确认前不把某一相位判为合同通过，保持 open。
    oracle: 无独立合同；仅作设计规格 R-RESET-EDGE（open）的观察记录，不构成正确性证明。
    completion: 完成两种前态的复位相位观察并登记复位生效沿、最小保持拍数与释放后可用拍的 gap；取得设计 owner 合同后补定向比较。
    status: active
  - id: S-RESET-DATA
    requirement: R-RESET-DATA-OPEN
    stimulus: 复位释放后在队列为空或仅有 1 项时观察 io_toSbuffer_req_0/1_valid 为 0 的无效 lane 以及有效 lane；随后接受新 UID 并消费，仅对 valid lane 取 payload。
    expected: 有效 lane 的 payload 与独立保存的输入字段逐位一致；无效 lane 的 payload 不参与比较并保持 open 残余。
    oracle: 有效 lane 依据设计规格 R-PAYLOAD-FIELDS 与 R-RESET-DATA-OPEN（inferred/open）；无效 lane 无独立约定。
    completion: 所有有效 lane payload 比较通过并结清新 UID，无效 lane 未比较范围记录为 open；取得设计 owner 对无效 lane payload 的约定前不关闭。
    status: active
  - id: S-DOMAIN-STATIC
    requirement: R-DOMAIN-LEGAL
    stimulus: 适配层在运行前静态生成合法输入域记录并注入非法前缀样本，包含 io_fromDeqModule_1_valid=1 且 io_fromDeqModule_0_valid=0 的 valid 非法前缀、io_toSbuffer_req_1_ready=1 且 io_toSbuffer_req_0_ready=0 的 ready 非法前缀以及越宽 payload 字段；动态 DUT 运行只使用合法前缀样本。
    expected: 静态自检拒绝全部非法 valid 前缀、非法 ready 前缀与越宽 payload 样本，且动态场景的输入域记录只含合法前缀；ready 前缀合同来源未确认前记录 open。
    oracle: 设计规格 R-DOMAIN-LEGAL（open）与适配层静态域规则；不把非法探针计入 DUT 动态反例。
    completion: 静态自检确认合法域生成并拒绝非法样本，动态运行仅使用合法输入；ready 前缀合同确认项保持 gap 并写明承接方。
    status: active
  - id: S-ADMIT-READY
    requirement: R-ADMIT-READY
    stimulus: 在旧排队数 n=0、1、2 的前态下，下游 Sbuffer 分别驱动合法 ready 组合 (io_toSbuffer_req_0_ready, io_toSbuffer_req_1_ready) 为 (0,0)、(1,0)、(1,1)，同时上游 DeqModule 在 io_fromDeqModule_0/1_valid 为 (0,0)、(1,0)、(1,1) 下驱动合法输入，使本拍实际输出 fire 数为 d=0、1、2。
    expected: 每拍在 clock 上升沿前组合检查 io_fromDeqModule_0_ready 与 io_fromDeqModule_1_ready 等于独立容量模型 2-n+d 的可用槽判断且 io_fromDeqModule_1_ready 受 io_fromDeqModule_0_ready 门控；ready 不因输入 valid 假设出队。
    oracle: 独立模型按已接受未消费队列长度 n 与本拍输出 fire 数 d 计算容量，依据设计规格 R-ADMIT-READY（inferred）；不读取 DUT 内部指针。
    completion: 覆盖 n=0/1/2 与全部合法 ready 组合的逐拍 ready 比较，确认未握手尝试未进入接受账本，随后排空所有已接受 UID。
    status: active
  - id: S-ADMIT-SINGLE
    requirement: R-ADMIT-ACCEPT
    stimulus: 空队列时上游 DeqModule 仅在 io_fromDeqModule_0 送一个合法请求，io_fromDeqModule_0_valid=1、io_fromDeqModule_1_valid=0，并在上升沿握手接受后撤回 valid；下游 Sbuffer 之后令 io_toSbuffer_req_0_ready=1 完成一次输出握手。
    expected: 仅该 UID 在 io_fromDeqModule_0_valid 与 io_fromDeqModule_0_ready 同时为真的上升沿被接受一次；下一拍起 io_toSbuffer_req_0_valid=1 且 payload 对应此 UID，io_toSbuffer_req_1_valid=0；输出 fire 后恰好消费一次并回到 io_empty=1。
    oracle: 独立接受队列与 UID 账本，依据设计规格 R-ADMIT-ACCEPT 与 R-ORDER-FIFO（inferred）。
    completion: 已握手 UID 在后续输出真实消费一次，未握手尝试无输出无 credit，最终队列排空。
    status: active
  - id: S-ADMIT-DUAL
    requirement: R-ADMIT-ACCEPT
    stimulus: 空队列时上游 DeqModule 在 io_fromDeqModule_0_valid=1 与 io_fromDeqModule_1_valid=1 同拍送两个可区分 UID 的合法请求（lane0 credit 可取 false 或 true，lane1 credit 固定 true），两者在上升沿同时握手接受；下游随后依次或同拍消费。
    expected: 同拍接受两个 UID，下一拍 io_toSbuffer_req_0_valid=1 与 io_toSbuffer_req_1_valid=1，payload 分别对应先 lane0 后 lane1 的请求；消费时每个 UID 恰好一次且顺序保持。
    oracle: 独立 UID 账本与 payload 存储按接受顺序建模，依据设计规格 R-ADMIT-ACCEPT 与 R-ORDER-FIFO（inferred）。
    completion: 两个已接受 UID 均按序真实消费一次，最终 io_empty=1 且无多余输出。
    status: active
  - id: S-ADMIT-PARTIAL
    requirement: R-ADMIT-ACCEPT
    stimulus: 队列已有 1 项且本拍下游 ready 使实际输出 fire 数 d=0（容量 1）时，上游 DeqModule 驱动合法前缀 io_fromDeqModule_0_valid=1 与 io_fromDeqModule_1_valid=1；lane0 握手接受，lane1 因 io_fromDeqModule_1_ready=0 未握手；下一拍上游按接口角色将未接受项重新呈现在 lane0。
    expected: 本拍 io_fromDeqModule_0_ready=1、io_fromDeqModule_1_ready=0，仅 lane0 新 UID 被接受；未握手 lane1 不分配 UID、不写入、不产生 credit；重排后的同一 UID 后续在 lane0 被接受并恰好消费一次。
    oracle: 独立 UID 账本与接受事件记录，依据设计规格 R-ADMIT-ACCEPT（inferred）；上游重排只说明接口角色，不把 DeqModule 整机行为当作本层观察。
    completion: 仅已握手 UID 进入账本并在后续输出真实消费一次，未握手尝试无输出无 credit，最终排空。
    status: active
  - id: S-ADMIT-BLOCKED
    requirement: R-ADMIT-ACCEPT
    stimulus: 队列已满 2 项且下游 io_toSbuffer_req_0_ready=0 与 io_toSbuffer_req_1_ready=0（d=0，容量 0）时，上游 DeqModule 驱动合法前缀 io_fromDeqModule_0_valid=1 与 io_fromDeqModule_1_valid=1 一拍，随后在恢复下游 ready 后重新提交同一 UID。
    expected: 本拍 io_fromDeqModule_0_ready=0 与 io_fromDeqModule_1_ready=0，两路输入均不握手，不写入且不产生 credit；恢复消费释放槽位后该 UID 才被接受并最终消费一次。
    oracle: 独立 UID 账本与容量模型，依据设计规格 R-ADMIT-ACCEPT 与 R-REUSE-FULL-BLOCK（inferred）。
    completion: 被阻塞拍无 UID 进入账本，恢复后新 UID 恰好接受并消费一次，原两项排空且 io_empty=1。
    status: active
  - id: S-ORDER-FIFO
    requirement: R-ORDER-FIFO
    stimulus: 通过 io_fromDeqModule_0/1 按合法前缀连续接受 3 个以上不同 UID 请求使物理槽位回绕，下游 Sbuffer 分别采用单拍消费、连续消费和背压后消费；在每个 clock 上升沿检查输出握手与 payload。
    expected: io_toSbuffer_req_0 始终对应最早未消费 UID，io_toSbuffer_req_1 对应第二个；仅 1 项时 io_toSbuffer_req_1_valid=0；每个 UID 按接受顺序恰好真实消费一次，不重复不丢失。
    oracle: 独立 FIFO 队列按接受顺序保存 UID 与 payload，依据设计规格 R-ORDER-FIFO（inferred）；不读取 DUT 内部 enqPtrVec 或 deqPtrVec。
    completion: 所有已接受 UID 按序真实消费且恰好一次，最终 io_empty=1 且观察窗口内无多余输出。
    status: active
  - id: S-ORDER-COMPACT
    requirement: R-ORDER-COMPACT
    stimulus: 队列含 2 项时下游令 io_toSbuffer_req_0_ready=1 与 io_toSbuffer_req_1_ready=0，仅消费 lane0；下一拍恢复 io_toSbuffer_req_0_ready=1 消费剩余项，期间保持合法 ready 前缀。
    expected: 消费拍后下一拍旧第二项移动到 io_toSbuffer_req_0，其 payload 对应旧第二项，io_toSbuffer_req_1_valid=0；随后该 UID 从 lane0 恰好消费一次。
    oracle: 独立 UID 账本与 Decoupled 压紧模型，依据设计规格 R-ORDER-COMPACT（inferred）。
    completion: 观察压紧后旧第二项从 lane0 消费恰好一次，lane1 无残留，最终 io_empty=1。
    status: active
  - id: S-ORDER-NO-BYPASS
    requirement: R-ORDER-NO-BYPASS
    stimulus: 前态分两类，空队列时上游 DeqModule 在 io_fromDeqModule_0_valid=1 拍接受新 UID，以及队列满 2 项且下游同拍真实消费 2 项时上游接受新 UID 复用槽位；检查接受拍输出端口与上升沿后下一拍输出端口。
    expected: 接受拍 io_toSbuffer_req_0/1_valid 与 payload 只反映旧状态，不出现新 UID 的组合直通；满队列同拍出入时输出仍为旧 payload；新 payload 仅在 clock 上升沿后下一拍可见。
    oracle: 独立 UID 账本按旧队列快照与新接受事件分离建模，依据设计规格 R-ORDER-NO-BYPASS（inferred）。
    completion: 核对新项在边沿后才可见且后续真实消费一次，最终账本结清且 io_empty=1。
    status: active
  - id: S-ORDER-EMPTY
    requirement: R-ORDER-EMPTY
    stimulus: 从空队列开始经 io_fromDeqModule_0/1 逐步入队到满 2 项，在满队列执行同拍等量出入（2 项出 2 项入），再逐步消费到 0 项；每拍记录 io_empty 与独立模型排队数。
    expected: io_empty 当且仅当独立排队数为 0 时为 1；满队列同拍等量补充不产生伪空拍，最后一次真实输出消费后的下一拍 io_empty 才变为 1。
    oracle: 独立排队数由已接受与已消费事件维护，依据设计规格 R-ORDER-EMPTY（inferred）。
    completion: 全程 io_empty 与独立排队数逐拍一致，排空后 io_empty=1 且无额外输出。
    status: active
  - id: S-HOLD-BACKPRESSURE
    requirement: R-HOLD-BACKPRESSURE
    stimulus: 对单项目标和双项目标分别令下游 Sbuffer 将 io_toSbuffer_req_0_ready 与 io_toSbuffer_req_1_ready 保持为 0 多拍，随后恢复合法 ready 前缀完成消费；期间上游可继续以合法前缀尝试输入。
    expected: 背压各拍输出 valid 与有效 lane payload 保持稳定，不丢失请求，io_deqPtrMove_0/1 均为 0；恢复 ready 后每个 UID 在真实输出 fire 拍恰好返回一次并按保存 credit 产生脉冲。
    oracle: 独立 UID 与 payload 账本，依据设计规格 R-HOLD-BACKPRESSURE（inferred）。
    completion: 背压期间无消费且内容稳定，恢复后各 UID 各消费一次并真实排空，最终 io_empty=1。
    status: active
  - id: S-REUSE-ONE-ONE
    requirement: R-REUSE-CAPACITY
    stimulus: 旧队列 n=1 且本拍输出 fire 数 d=1 时，上游 DeqModule 同拍在 io_fromDeqModule_0 提交 1 个新 UID 请求，使接受数与消费数同为 1。
    expected: 本拍 io_fromDeqModule_0_ready=1、io_fromDeqModule_1_ready=0；输出端口该拍仍为旧 UID payload，新 UID 仅在上升沿后可见；新旧 UID 独立记账，旧 UID 恰好消费一次、新 UID 后续恰好消费一次。
    oracle: 独立新旧 UID 账本与容量模型 2-n+d，依据设计规格 R-REUSE-CAPACITY（inferred）。
    completion: 新旧 UID 在各自时序真实消费一次，账本守恒且最终 io_empty=1。
    status: active
  - id: S-REUSE-TWO-TWO
    requirement: R-REUSE-CAPACITY
    stimulus: 旧队列 n=2 且本拍两路输出真实 fire（d=2）时，上游 DeqModule 同拍在 io_fromDeqModule_0 与 io_fromDeqModule_1 提交 2 个新 UID 请求。
    expected: 本拍 io_fromDeqModule_0_ready=1、io_fromDeqModule_1_ready=1；输出仍为两个旧 UID payload，新两个 UID 仅在上升沿后按接受顺序可见；四个 UID 独立记账，无新旧混淆。
    oracle: 独立新旧 UID 账本与容量模型，依据设计规格 R-REUSE-CAPACITY（inferred）。
    completion: 旧两 UID 与新两 UID 均按各自时序真实消费一次，账本守恒且最终 io_empty=1。
    status: active
  - id: S-REUSE-ONE-TWO
    requirement: R-REUSE-CAPACITY
    stimulus: 旧队列 n=1 且本拍输出 fire 数 d=1 时，上游 DeqModule 同拍提交 2 个新 UID 请求，利用 2 个可用槽。
    expected: 本拍 io_fromDeqModule_0_ready=1、io_fromDeqModule_1_ready=1；旧 UID 在该拍输出消费，新两 UID 在上升沿后占据 2 项且顺序为先 lane0 后 lane1；三 UID 均独立记账。
    oracle: 独立新旧 UID 账本与容量模型，依据设计规格 R-REUSE-CAPACITY（inferred）。
    completion: 旧 UID 与新两 UID 均恰好消费一次，顺序正确，账本守恒且最终 io_empty=1。
    status: active
  - id: S-REUSE-TWO-ONE
    requirement: R-REUSE-CAPACITY
    stimulus: 旧队列 n=2 且本拍仅 lane0 输出真实 fire（d=1，io_toSbuffer_req_0_ready=1、io_toSbuffer_req_1_ready=0）时，上游 DeqModule 同拍在 lane0 提交 1 个新 UID 请求。
    expected: 本拍 io_fromDeqModule_0_ready=1、io_fromDeqModule_1_ready=0；旧 lane1 未被消费，上升沿后旧第二项压紧到 lane0、新 UID 位于 lane1；新旧 UID 与 payload 隔离。
    oracle: 独立新旧 UID 账本与压紧模型，依据设计规格 R-REUSE-CAPACITY 与 R-ORDER-COMPACT（inferred）。
    completion: 旧两项与新 UID 均按序真实消费一次，无重复丢失，最终 io_empty=1。
    status: active
  - id: S-REUSE-FULL
    requirement: R-REUSE-FULL-BLOCK
    stimulus: 旧队列满 2 项时下游 Sbuffer 分别令本拍输出 fire 数 d=0、1、2（合法 ready 组合 (0,0)、(1,0)、(1,1)），每组分别在 io_fromDeqModule_0/1_valid 为 (0,0) 与 (1,1) 下驱动合法输入，核对 ready 与接受上限。
    expected: d=0 时 io_fromDeqModule_0/1_ready 均为 0 且接受 0 项；d=1 时 ready0=1、ready1=0 且最多接受 1 项；d=2 时 ready0=1、ready1=1 且最多接受 2 项；ready 不依赖输入 valid。
    oracle: 独立容量模型 2-n+d 与 UID 账本，依据设计规格 R-REUSE-FULL-BLOCK（inferred）。
    completion: 三组 fire 数场景均核对 ready 与接受上限，并用后续真实消费结清所有新 UID，最终 io_empty=1。
    status: active
  - id: S-CREDIT-PRESERVE
    requirement: R-CREDIT-PRESERVE
    stimulus: 接受 lane0 credit=false 与 credit=true 的普通请求以及 lane1 请求（其 credit 固定为 true），使请求经历背压、压紧和槽位复用后在真实输出 fire 拍消费；每拍记录输出 fire 与 io_deqPtrMove_0/1。
    expected: io_deqPtrMove_i 仅在对应 io_toSbuffer_req_i_valid 与 io_toSbuffer_req_i_ready 同时为真且该请求保存 credit 为真时当拍为 1；无 valid、背压或 credit=false 拍均为 0；credit 随请求压紧与槽位复用保持正确。
    oracle: 独立请求 credit 账本在输入握手沿保存 lane0 的 io_fromDeqModule_0_bits_deqPtrMove 与 lane1 固定 true，依据设计规格 R-CREDIT-PRESERVE（inferred）。
    completion: 所有请求真实输出后总消费脉冲等于独立 credit 为真的请求数，背压、无效与 credit=false 拍均无脉冲，最终账本结清且 io_empty=1。
    status: active
  - id: S-CREDIT-SPLIT-PAIR
    requirement: R-CREDIT-SPLIT
    stimulus: 同拍通过 io_fromDeqModule_0 与 io_fromDeqModule_1 接受一对半写请求，lane0 的 io_fromDeqModule_0_bits_deqPtrMove=false、lane1 的 credit 固定 true；下游分别同拍消费两半与分拍消费两半。
    expected: lane0 消费拍 io_deqPtrMove_0=0，lane1 消费拍 io_deqPtrMove_1=1；两半总脉冲精确为 1，不提前不遗漏，分拍时各自按自身输出 fire 拍产生或不产生脉冲。
    oracle: 独立 credit 账本按半写请求保存，依据设计规格 R-CREDIT-SPLIT（inferred）。
    completion: 两半各自真实消费后总脉冲等于独立 credit 总和 1，账本结清且最终 io_empty=1。
    status: active
  - id: S-CREDIT-SPLIT-SEPARATE
    requirement: R-CREDIT-SPLIT
    stimulus: 先通过 io_fromDeqModule_0 接受 lane0 credit=false 的第一半请求并消费，再在后续拍通过 io_fromDeqModule_1 接受第二半请求（credit 固定 true）并消费，使两半跨不同接受拍与消费拍。
    expected: 第一半消费拍 io_deqPtrMove_0=0，第二半消费拍 io_deqPtrMove_1=1；两半总脉冲精确为 1，不因分拍或压紧改变 credit 归属。
    oracle: 独立 credit 账本，依据设计规格 R-CREDIT-SPLIT（inferred）。
    completion: 两半各自真实消费后总脉冲等于独立 credit 总和 1，最终 io_empty=1。
    status: active
  - id: S-CREDIT-ZERO
    requirement: R-CREDIT-SPLIT
    stimulus: 通过 io_fromDeqModule_0 接受单个 lane0 credit=false 请求（CBO.zero 或无需 SQ dequeue 的合法请求），经过至少一拍背压后消费。
    expected: 该请求输出 fire 拍 io_deqPtrMove_0=0 与 io_deqPtrMove_1=0，总消费脉冲为 0；请求本身仍按 FIFO 恰好返回一次。
    oracle: 独立 credit 账本，依据设计规格 R-CREDIT-SPLIT（inferred）。
    completion: credit 为假的消费无脉冲且总脉冲为 0，请求恰好消费一次，最终 io_empty=1。
    status: active
  - id: S-CREDIT-SAME-CYCLE
    requirement: R-CREDIT-SAME-CYCLE
    stimulus: 同拍消费旧请求并使用其释放槽位接受新请求，构造两组新旧 credit 不同的前态，旧 credit=true 新 credit=false 与旧 credit=false 新 credit=true；观察旧消费拍与下一拍新请求消费拍的 io_deqPtrMove。
    expected: 旧消费拍的 io_deqPtrMove 使用旧请求保存的 credit，新请求 credit 仅在 clock 上升沿后生效；下一拍新请求真实消费时脉冲与新 credit 匹配，两组前态产生可区分结果。
    oracle: 独立新旧 credit 账本按边沿分离建模，依据设计规格 R-CREDIT-SAME-CYCLE（inferred）。
    completion: 旧消费拍与下一拍新请求消费的脉冲分别与新旧 credit 匹配，账本结清且最终 io_empty=1。
    status: active
  - id: S-PAYLOAD-WALK
    requirement: R-PAYLOAD-FIELDS
    stimulus: 通过两路输入在不同物理槽和不同接受拍提交 walking one/zero 与全 1/全 0 的 addr[47:0]、vaddr[49:0]、data[127:0]、mask[15:0]、wline 位模式，覆盖 lane0、lane1 及压紧后从 lane0 输出的路径。
    expected: 每个有效输出握手拍 io_toSbuffer_req_i_bits_addr/vaddr/data/mask/wline 与独立保存的该 UID 输入字段逐位相同，无字段丢失、错 lane 或重新生成；无效 lane 不比较 payload。
    oracle: 独立 payload 存储按 UID 保存输入握手沿采样值，依据设计规格 R-PAYLOAD-FIELDS（inferred）。
    completion: 每个有效输出握手拍 5 字段逐位比较通过，所有接受 UID 真实消费并排空，最终 io_empty=1。
    status: active
  - id: S-PAYLOAD-ROTATE
    requirement: R-PAYLOAD-FIELDS
    stimulus: 连续接受与消费至少 4 个不同 payload 的 UID，使 2 个物理槽位多次回绕，并在中途执行 lane0 单消费压紧与满队列同拍出入。
    expected: 每次有效输出握手拍的 5 字段与对应 UID 原始输入逐位一致，槽位回绕与压紧不产生字段串扰或身份错配；无效 lane payload 不比较。
    oracle: 独立 UID payload 存储与回绕账本，依据设计规格 R-PAYLOAD-FIELDS（inferred）。
    completion: 全部 UID 在回绕与压紧路径上真实消费且字段比较通过，最终 io_empty=1。
    status: active
  - id: S-IDLE-NOISE
    requirement: R-IDLE-NOISE
    stimulus: 在空队列以及队列有 1 项且下游背压两种前态下，保持 io_fromDeqModule_0_valid=0 与 io_fromDeqModule_1_valid=0，持续随机翻转两路 payload 与输出 ready 组合若干拍；随后提交合法请求并消费。
    expected: 禁用拍不写入、不改变占用、不产生 credit，io_toSbuffer_req_0/1_valid 在空队列为 0 且 io_deqPtrMove_0/1=0；空队列时 io_fromDeqModule_0/1_ready=1；随后合法事务仍能正常接受并消费。
    oracle: 独立占用账本与设计规格 R-IDLE-NOISE（inferred）。
    completion: 观察窗口内无占用变化、无有效输出、无消费脉冲，随后合法事务正常接受并消费，最终 io_empty=1。
    status: active
  - id: S-CONCURRENT-CONSERVE
    requirement: R-CONCURRENT-CONSERVE
    stimulus: 使用记录种子的合法前缀随机流量，上游 DeqModule 在 io_fromDeqModule_0/1 每拍按前缀合法约束随机产生 valid 与可区分 payload/credit，下游 Sbuffer 按合法 ready 前缀随机施加消费与背压，运行窗口结束后公平消费排空。
    expected: 逐拍核对已接受 UID 账本等于已消费 UID 加仍存活 UID，输出顺序与接受顺序一致且无重复丢失；最终所有接受 UID 恰好消费一次且 io_empty=1，记录种子与失败节点。
    oracle: 独立 UID 账本与 FIFO 模型，依据设计规格 R-CONCURRENT-CONSERVE（inferred）。
    completion: 记录种子与每拍 UID 守恒直至排空，所有接受 UID 恰好消费一次且最终 io_empty=1。
    status: active
  - id: S-CONCURRENT-THROUGHPUT
    requirement: R-CONCURRENT-THROUGHPUT
    stimulus: 下游 Sbuffer 持续驱动 io_toSbuffer_req_0_ready=1 与 io_toSbuffer_req_1_ready=1，上游 DeqModule 在连续多拍窗口保持合法前缀流量（如 io_fromDeqModule_0_valid=1 与 io_fromDeqModule_1_valid=1），随后排空。
    expected: 窗口内每拍 io_fromDeqModule_0/1_ready 与输入 valid 决定接受数，io_toSbuffer_req_0/1_valid 与 ready 决定消费数，独立模型核对接受、消费与剩余逐拍守恒且无无依据停顿；窗口后所有在途 UID 排空。
    oracle: 独立计数模型与 UID 账本，依据设计规格 R-CONCURRENT-THROUGHPUT（inferred）。
    completion: 连续窗口内核对每拍接受、消费与剩余守恒且无无依据停顿，窗口后所有在途 UID 排空且 io_empty=1。
    status: active
```

## 独立 oracle 与来源表

当前为 `derive` 模式且 `input_inventory.documents` 为空，没有启动时已提供且内容未变化的独立输入文件；因此本表不包含任何 `confirmed` 来源，全部 expected 为 `inferred` 或 `open`。取得设计 owner 或上游接口合同并重启后再升级依据。

| oracle 组成 | 来源与条款 | 适用域 | 身份与粒度 | 禁止依赖 | 待确认项 |
|---|---|---|---|---|---|
| UID 接受与消费账本 | 设计规格 R-ADMIT-ACCEPT、R-ORDER-FIFO、R-CONCURRENT-CONSERVE（inferred） | 所有动态场景与复位中止记账 | 每次输入握手沿分配唯一 UID，输出按 UID 顺序比较 | DUT 内部 allocated_*、enqPtrVec_*、deqPtrVec_* | 上游前缀重排合同 |
| 容量模型 2-n+d | 设计规格 R-ADMIT-READY、R-REUSE-CAPACITY、R-REUSE-FULL-BLOCK（inferred） | 每拍组合 ready 检查 | n 为独立账本旧排队数，d 为本拍输出 fire 数 | DUT ready 自身或内部槽位状态 | ready 组合公式独立合同 |
| payload 与 credit 存储 | 设计规格 R-PAYLOAD-FIELDS、R-CREDIT-PRESERVE、R-CREDIT-SPLIT、R-CREDIT-SAME-CYCLE（inferred） | 每次有效输出握手拍 | 按 UID 保存 5 字段原始输入采样与 credit 标记 | 输出端口回读作为 expected；无效 lane payload | 无效 lane payload 约定；credit 生成算法归属 |
| 复位与空标志模型 | 设计规格 R-RESET-STATE、R-RESET-EDGE、R-ORDER-EMPTY（inferred/open） | 复位前后与逐拍 empty 比较 | 复位清空旧 UID 并单独记为 reset-aborted，排队数为 0 时 empty=1 | 复位后残留寄存器值 | 复位生效沿、最小保持拍数、释放后可用拍 |
| 合法域静态检查 | 设计规格 R-DOMAIN-LEGAL（open） | 运行前输入域生成与非法样本拒绝 | 前缀 valid 与 ready 约束、字段位宽检查 | 非法探针作为动态反例 | Sbuffer ready 前缀来源合同 |

区分性说明：每个场景的 expected 均针对至少一个代表性错误算法给出可观察差异，例如容量模型区分含同拍 d 与不含 d 的 ready、压紧模型区分旧第二项停留 lane1 与移动到 lane0、同拍复用区分新 payload 直通与边沿后可见、credit 模型区分用 fire 门控与未门控、payload 比较区分截断或错 lane。该差异用于后续实现时构造成对控制，当前阶段不声称已执行。

## 未分类项、观察缺口与残余

- 未分类输入、字段或历史：当前 9 个行为族与 20 条 requirements 均有场景承接，未发现未分类项；若后续新增类别或结果域，需同步场景矩阵、coverage 实现与 tests 内的一致性自检。
- R-RESET-EDGE（open）：缺少设计 owner 确认的 reset 同步或异步语义、最小保持拍数与释放后可用拍；关闭条件为提供独立复位接口合同后按约定相位补定向比较，承接方为设计 owner。
- R-RESET-DATA-OPEN（open）：data entry 无复位，缺少设计 owner 对复位后无效 lane payload 是否要求确定值的约定；当前仅比较 valid lane，关闭条件为取得约定后补无效 lane 比较，承接方为设计 owner。
- R-DOMAIN-LEGAL（open）：工作区无 Sbuffer.scala 或 Sbuffer 接口合同，ready1 蕴含 ready0 的前缀约束来源未确认；关闭条件为提供接口合同，承接方为设计 owner 或上层 Sbuffer 接口。
- 观察缺口 full 与 freeCount：未导出到当前 top 端口；按设计规格由 DeqModule 组合层承接，取得上层消费者合同或导出新 top 后补测。
- 观察缺口 prefetch 与 vecValid：未导出到当前 top 端口；由上层 Sbuffer 或 DeqModule 或设计 owner 承接，提供 Sbuffer 接口合同或导出含该字段的新 top 后补测。
- 上游重排、上游 credit 生成算法、Sbuffer 内部合并与写回时序、上游随机生产者分布均由上层或环境承接，不作为本 DUT 已证明范围。

## 事务 API 与基础事务合同

本节由阶段 9（事务 API 实现）回补，只记录公共事务 API 的稳定入口、合法域校验、最小合法事务与独立判据约定；不改变上文场景矩阵的 `planned`/`gap` 状态，也不把未执行场景写成 PASS。当前仍为 `document_mode=derive`，全部合同保持 `inferred`/`open`，没有 `confirmed` 来源。

### 公共事务对象与阶段区分

- `Payload(addr, vaddr, data, mask, wline)`：五个字段均为必填参数，无静默默认值；宽度分别为 48/50/128/16/1。字段必须为非负 `int` 且非 `bool`、不超过位宽，否则抛出 `LegalDomainError`。缺失字段或未知字段由构造器立即抛出 `TypeError`，不补零、不忽略。
- `Request(uid, payload, credit)`：`uid` 必须为非负 `int` 且非 `bool`；`payload` 必须为 `Payload`；`credit` 必须为 `bool` 且必填（lane1 的合法 credit 固定为 true，lane0 由测试显式给出 `io_fromDeqModule_0_bits_deqPtrMove` 的取值）。`Request` 不携带物理槽位号，UID 仅用于环境账本身份，不穿过 DUT 端口。
- `InputOffer(lane0, lane1)`：表示一拍输入 offer；合法前缀要求 `lane1` 存在时 `lane0` 必须存在；`lane1.credit` 必须为 true；同一次 offer 内 UID 不得重复；空 offer 被拒绝，空闲拍使用 `None`。`lane1` 无 `bits_deqPtrMove` 物理引脚，静态拒绝 `credit=False`。
- `OfferResult`：`env.cycle`/`env.send` 的返回值，只描述**请求发射与接受**：`accepted`/`accepted_lanes` 与 `rejected`/`rejected_lanes` 由上升沿前实际观察到的 `io_fromDeqModule_i_valid && io_fromDeqModule_i_ready` 决定；接受不等于输出完成。被部分接受后的未握手项不分配 UID、不写入、不产生 credit，由上游在下一拍作为新的 lane0 offer 重新呈现（同一 UID、同一 payload 重试合法；改变数据或重复使用已接受/已完成 UID 由 checker 抛出 `EnvironmentProtocolError`）。
- `CycleSnapshot`：`DriveStable` 相位抓取的一拍不可变全端口快照，同时供 checker 比较与覆盖采样使用；无效输出 lane 的 payload 保留在快照中但不参与比较。
- `CompletedTransfer(tick, lane, request, payload)`：仅在某拍 `io_toSbuffer_req_i_valid && io_toSbuffer_req_i_ready` 真实 fire 时由 checker 生成，表示**响应/完成**；`payload` 为该有效 lane 的输出 payload，必须等于 `request.payload`；无效 lane 不产生完成记录。`env.completed` 按完成顺序返回全部 `CompletedTransfer`。
- `env.finish(observe_cycles=0)`：**结束结清**入口，要求当前无活动 offer、独立队列为空、所有已接受 UID 已完成或已被复位取消；未结清时抛出 `AssertionError` 并保留债，不自动补响应、不自动复位、不自动排空。

### 公共环境入口

- `env.reset(cycles=1)`：经唯一 driver 驱动异步高有效 reset，至少保持一个时钟上升沿后释放，不直接调用 `Step`。
- `env.cycle(offer=None, ready=None)`：驱动一拍；`offer` 为空表示空闲拍，`ready` 为合法输出 ready 前缀（`(0,0)`、`(1,0)`、`(1,1)`），非法 `(0,1)` 由 `set_ready` 静态拒绝。
- `env.send(offer, ready=None, timeout_cycles=64)`：保持非空合法 offer 直到至少一路在上升沿被接受；超时抛出 `DriverTimeoutError`；返回部分接受结果，未接受 lane 由上游重排重试。
- `env.receive(ready=(1,0), timeout_cycles=64)`：返回下一个尚未被 `receive` 取走的 `CompletedTransfer`；若已有记录则直接按完成顺序返回，否则以给定合法 ready 驱动空闲拍直到出现新的真实输出 fire；超时抛出 `DriverTimeoutError`。该入口不按 expected 值筛选响应，也不改变已接受义务。
- 身份查询：`env.completed`、`env.completed_uids`、`env.accepted_uids`、`env.offered_uids`、`env.cancelled_uids`、`env.queue_uids`、`env.ledger()`（`offered`/`accepted`/`completed`/`cancelled`/`outstanding`/`cycles_checked`/`checks`/`passed`）。

### 最小合法事务、合法前态与独立 expected

- 最小合法事务：复位释放后队列为空（`io_empty=1`），`Payload(addr=0, vaddr=0, data=0, mask=0, wline=0)` 或任意合法位宽字段，`Request(uid=0, payload=..., credit=True)` 经 `InputOffer(lane0=...)` 在 `ready=(0,0)` 下由 `env.cycle` 在上升沿接受；输出侧以 `ready=(1,0)` 经 `env.receive` 消费。两路事务使用 `InputOffer(lane0=..., lane1=...)`，lane1 credit 固定 true。
- 合法前态：复位后空闲队列、已有 1/2 项且下游施加合法 ready 前缀、部分接受后同 UID 重排到 lane0。前态通过真实 `env.cycle`/`env.send` 建立，不直接写物理引脚或绕过 driver。
- 独立 expected：基础 API 测试的 expected 来自输入事务本身与独立软件 FIFO 账本（固定答案与性质）：接受顺序即输出顺序、每个有效输出握手拍五字段与对应 UID 输入逐位相等、`io_deqPtrMove_i = output_fire_i && saved_credit`、`io_empty` 与账本排队数一致、每个接受 UID 恰好完成一次或被复位取消。expected 不读取 DUT 内部 `allocated_*`/`entries_*`/`enqPtrVec_*`/`deqPtrVec_*`，也不从实际输出反推；即使后续可选模型阶段被关闭，这些固定答案/性质仍承担独立 expected 职责，不取消比较。
- 终态合同：已接受请求必须在真实输出 fire 拍完成，或由 `reset` 明确取消并计入 `cancelled`；`finish` 只校验结清，不补响应、不延长等待、不缩小比较范围。producer 侧合同（上游合法前缀、lane1 credit 固定 true、未接受项重排、复位中止）与消费者侧（Sbuffer ready 前缀）沿用上文，未确认的 ready 前缀来源、复位沿与无效 lane payload 仍保持 open。

## 实现与检查（planned）

- 环境与事务 API：已在 `ut_project/transactions.py`、`ut_project/env/`、`ut_project/checker.py` 实现事务对象、唯一驱动、逐拍监视和 scoreboard，公共入口与合法域校验见上一节；驱动器只按接口角色驱动上游端口，监视器在每个 clock 上升沿采样输入握手、输出 valid/payload/ready 与 io_deqPtrMove_0/1；checker 使用本文件独立 oracle，不读取 DUT 内部信号。环境设施自检仅验证设施本身，不代表 DUT 功能场景通过。
- 测试入口：后续阶段在 `ut_project/tests` 为每个 active 场景建立测试入口并以 `@pytest.mark.scenario("S-*")` 关联；场景标签只声明关联，真实比较与完成义务由 checker 和用例执行。
- 覆盖：后续阶段在 `ut_project/coverage` 建立与实际观察路径绑定的功能覆盖 bin 和一致性自检；bin 命中不等于设计正确，矩阵 `planned` 也不等于 PASS。
- 当前阶段只完成场景、独立判据、观察点、完成义务和残余的规格细化，不填写未执行的 pass/fail。

## 退出与残余

全部 active 场景必须在真实原生 EnterSbufferQueue 上执行并完成独立比较与结束义务后，才能把对应 `behavior_matrix` 条目更新为实际结果；`gap`、`na`、`out-of-domain` 条目保持各自理由与承接方。R-RESET-EDGE、R-RESET-DATA-OPEN、R-DOMAIN-LEGAL 在独立合同确认前保持 open，不宣称已通过；full 与 freeCount、prefetch 与 vecValid 观察缺口不因端口缺失而视为不适用。最终报告需逐项列出已确认范围、未验证范围、open 项、观察缺口、承接方与下一动作，不能宣称整个 EnterSbufferQueue 已通过。
