
# IssueQueueStdMoud 设计规格

## 本次盘点与范围

- DUT：`IssueQueueStdMoud`，基线标识为 `public-9b0eeb0a5 DefaultConfig`，逻辑身份为 `int_region/iq_std_moud`。
- 受验顶层：`IssueQueueStdMoud.sv`；其生成的固定配置包含 16 个条目、2 个入队端口（`io_enq_0_*` / `io_enq_1_*`）和 1 个发射端口（`io_deqDelay_0_*`），并导出 store data IQ 所需的 `io_wakeupToLRQ_0_*`。
- 输入资料：`IssueQueueStdMoud/chisel.md`、`FuType.scala.md`、`Opcode.scala.md`、`package.scala.md` 和绑定说明；顶层 RTL 及 9 个支持 RTL 均在 `input_inventory.json` 登记。`design.md` 与 `verification.md` 只提供切分身份，明确写明接口和独立行为合同仍待评审。
- 本模块消费两个入队指令、源操作数状态/唤醒信息、重定向/取消和写回/发射反馈；负责保存指令、在源操作数满足时择机发射、维护条目状态并把发射结果与 store 地址/数据唤醒送出。上层负责产生合法指令编码、保证响应标识与已发射条目匹配，并消费发射负载。
- 本次不修改 RTL，也不将单个模块 PASS 扩展为整核或父级 issue block 的完成证明。

## 初步风险与观察边界

- 生成源码和 RTL 仅能证明实现意图，关键独立协议期望尚未由 owner 确认；相关要求后续按合同指南标为 `inferred` 或 `open`。
- 两路入队共享 ready，队列满、已发射但未退休条目、同拍入队/发射和背压与取消的优先级是主要风险。
- 发射结果、`wakeupToLRQ` 以及 ARQ payload 只在顶层导出字段上核对；未导出的内部槽位编号、调试信息和私有中间状态不能作为独立 PASS 依据。

## 覆盖目标与退出条件

- 必验范围覆盖复位后的空队列行为、合法单路与双路入队、源 ready 阻塞与唤醒后发射、队列容量/背压、重定向 flush、响应失败与加载依赖取消、store 数据队列 LRQ 唤醒、同拍事务及可重复的随机交叉。
- 每条必验要求必须有独立 oracle、真实 DUT 采样、逐事务比较和有限完成义务；环境或比较器自检与硬件结果分开报告。
- 硬件验收条件：当前有效完整运行中所有必验 active 场景执行并通过，真实 DUT 构建身份与输入一致，无遗留 FAIL、ERROR 或未偿还事务；覆盖缺口已逐项分析，未证明项与合同未确认项如实保留。
- 报告交付条件：若独立合同、工具或真实失败使上述条件无法满足，交付完整报告并保留 FAIL / INCOMPLETE 和复现证据，不把报告完成表述为硬件通过。

## 接口与时序理解

- 时钟为 `clock`，复位为高有效 `reset`；队列有效位与共享 `io_enq_0_ready` 在复位时清除，复位释放后根据队列下一状态重新计算 ready。
- 两个入队端口共享 `io_enq_0_ready`，各带 `valid` 与指令状态、ROB 身份、通道、`fuType`、源类型/物理寄存器/初始 ready、load dependency、reg-cache 与 store queue 索引字段。只有 `valid && ready` 的上升沿形成接受事务。
- 两个端口都只导出一个源操作数（`srcType_0`、`psrc_0`、`srcState_0`）；其他源字段未在本固定配置导出。入队后的条目保留可观察 payload，并参与源 ready、唤醒、发射和响应状态更新。
- `io_deqDelay_0_valid` 是已寄存的一拍延迟发射结果；发射 payload 包含 ROB/通道/`fuType`、寄存器读使能、数据来源、EXU 来源、3 路 load dependency 以及 `io_deqOg1Payload_0_*`。`wakeupToLRQ_0` 与数据队列发射关联，下一拍带 `sqIdx`。
- `io_flush_valid + bits(level, robIdx)` 选择重定向取消的条目；`og0Cancel`、`ldCancel` 参与发射旁路和唤醒取消；`og0Resp/s0Resp/s1Resp` 的失败/最终成功属性决定已发射条目是否转入可重发或清除。
- 顶层没有导出内部 16 项数组、槽位索引、issue timer 或完整源状态；这些内部状态只能通过端口结果间接推断，不能作为本轮独立观测点。

## 观察精度与未证明边界

| ID | 字段/行为 | 源码语义 | 导出观察 | 判断 | 关闭条件与影响 |
|---|---|---|---|---|---|
| OBS-ROB | 重定向目标 ROB 身份 | `robIdx.flag/value/isFormer` | `flush_bits` 与 deq payload 同宽组合 | 三字段均可直接驱动/观察 | 可用于精确匹配与 older 比较测试；不证明父级 ROB 指针生成正确 |
| OBS-SRC0 | 唯一寄存器源 | `srcType[3:0]`、`psrc[7:0]`、`srcState` | 输入与 deq 摘要可见 | 仅证明 src0；其他源由本配置裁剪 | 多源调度不在本 DUT 实例覆盖范围，需另配置 |
| OBS-EXACT-INDEX | 内部条目号 | 16 项内部 valid/issued 与 oldest 位图 | 不导出 | 未验证 | 用可区分 ROB 身份和输出顺序间接验证，不能声称槽位分配正确 |
| OBS-DEBUG | issueTimer/内部探针 | Entry 内部状态 | 不导出 | 不适用为功能输出，但影响可观察重发时序 | 不将内部数值计入 PASS；需要时以重复发射行为验证 |
| OBS-CANCEL | `og0Cancel`/`ldCancel` 关联来源 | 依赖具体 EXU 来源与 load dependency 编码 | 顶层输入存在 | 责任边界未确认 | 需上游合同确认合法来源/依赖编码后补动态检查 |

```yaml
kind: design
dut: IssueQueueStdMoud
behavior_groups:
  - id: FG-CONFIG
    behavior: 固定配置实例身份、顶层接口与导出能力
    source: IssueQueueStdMoud/design.md
    responsibility: 本层核对受验顶层确为登记实例；不证明父级 issue block 或整核配置
    requirements: [FC-IDENTITY]
  - id: FG-ENQUEUE
    behavior: 复位、共享 ready 与入队接受形成的条目生命周期入口
    source: IssueQueueStdMoud/chisel.md
    responsibility: 本层维护 ready、接受并保存两路合法事务；上游保证 payload 与指令编码合法
    requirements: [FC-RESET, FC-ENQ-READY, FC-ENQ-ACCEPT]
  - id: FG-SCHEDULE
    behavior: 源就绪、唤醒、取消与年龄选择共同决定单端口发射资格
    source: IssueQueueStdMoud/chisel.md
    responsibility: 本层对 accepted/ready/issued 状态执行调度；EXU 与 load 取消编码由上游合同承接
    requirements: [FC-ISSUE-ELIGIBLE, FC-SOURCE-READY, FC-ORDER, FC-CANCEL]
  - id: FG-DELIVER
    behavior: 发射事务及 store-data LRQ 唤醒的字段与同拍交付
    source: IssueQueueStdMoud/chisel.md
    responsibility: 本层在 deqDelay 与 wakeupToLRQ 导出身份和负载；父级负责消费者接线
    requirements: [FC-PAYLOAD, FC-WAKEUP-LRQ]
  - id: FG-LIFECYCLE
    behavior: 重定向取消已存条目，最终成功释放，失败后允许重发
    source: IssueQueueStdMoud/chisel.md
    responsibility: 本层按 ROB 与响应属性更新条目；上层提供合法 RobPtr 并消费发射结果
    requirements: [FC-FLUSH, FC-RESPONSE]
requirements:
  - id: FC-IDENTITY
    statement: 本实例是 public-9b0eeb0a5 DefaultConfig 下切出的 IssueQueueStdMoud 顶层，绑定逻辑身份 int_region/iq_std_moud 与固定 2 入队/1 发射配置
    precondition: 使用本次输入盘点登记的 RTL 与生成配置
    observation: 顶层模块名、端口名及固定位宽，与构建后实际 DUT 包一致
    timing: 构建与运行身份核对，不涉及周期语义
    source: IssueQueueStdMoud/design.md#切分与硬件绑定（2026-11-16）
    basis: confirmed
  - id: FC-RESET
    statement: reset 清除所有有效条目及共享 ready 寄存器，复位释放后空队列无发射且 ready 根据下一状态恢复
    precondition: reset 高有效并在时钟沿采样；释放后无有效入队
    observation: io_enq_0_ready、io_deqDelay_0_valid、io_wakeupToLRQ_0_valid 在复位沿及其后空队列周期
    timing: 复位生效后不出现发射；ready 于复位释放后的状态更新拍恢复
    source: IssueQueueStdMoud/rtl/IssueQueueStdMoud.sv
    evidence_refs: IssueQueueStdMoud/rtl/IssueQueueStdMoud.sv:579-589,1019-1020
    basis: inferred
    next_action: 由 issue queue owner 确认 enq ready 的复位后首拍合同；当前按 RTL 观察验证
  - id: FC-ENQ-READY
    statement: 两路 enq 共享 ready；仅当队列存在可接纳位置且前两项不存在未完成已发射项时允许接受
    precondition: 无 reset/flush；valid 与 payload 在握手拍保持合法
    observation: io_enq_0_ready 与两路 valid 的上升沿；接受后是否可继续发射/退休
    timing: ready 是寄存状态，不因当拍 valid 组合改变
    source: IssueQueueStdMoud/chisel.md
    evidence_refs: IssueQueueStdMoud/chisel.md:1003-1062; IssueQueueStdMoud/rtl/IssueQueueStdMoud.sv:579-589
    basis: inferred
    next_action: 需要独立接口合同确认 ready 的精确背压条件；当前只对可见握手与容量行为验证
  - id: FC-ENQ-ACCEPT
    statement: 任一路 enq.valid 与共享 ready 同高时接受该路指令，单拍接受一条，双拍接受两条，并保存其可观察身份与 payload
    precondition: 合法 fuType 位和 src0/ROB/store 字段；未被 flush 同时取消
    observation: 接受后的发射 payload、ROB 身份、opcode/psrc/store index 与后续顺序
    timing: 上升沿接受；条目随后按调度延迟在 deqDelay 出现
    source: IssueQueueStdMoud/chisel.md
    evidence_refs: IssueQueueStdMoud/chisel.md:208-213,311-358; IssueQueueStdMoud/rtl/IssueQueueStdMoud.sv:375-376,643-674
    basis: inferred
    next_action: 需确认双路同拍均接受时两路相对年龄的独立规则
  - id: FC-ISSUE-ELIGIBLE
    statement: 已接受且 src0 ready、尚未发射、属于本 store-data IQ 接受 fuType 的条目会在最早调度拍产生一次 deqDelay valid，且 canceled selected entry 不发射
    precondition: reset 已释放；条目 fuType[17] 或 fuType[18] 至少一位为 1；源 ready 为真；无有效取消/重定向
    observation: io_deqDelay_0_valid 与对应 ROB/opcode/通道/fuType/寄存器读使能
    timing: 调度选择后经一拍 deqDelay 寄存输出；连续条目每拍至多发射一个
    source: IssueQueueStdMoud/chisel.md
    evidence_refs: IssueQueueStdMoud/chisel.md:427-466,533-595,853-927; IssueQueueStdMoud/rtl/IssueQueueStdMoud.sv:433-483,568-577
    basis: inferred
    next_action: 需 owner 确认 fuType 分发集合与同拍入队到发射的最短延迟
  - id: FC-SOURCE-READY
    statement: srcState 置位时源视为就绪；srcState 清零时条目保持未发射，直到匹配物理寄存器与类型的合法 rfWen/fpWen 唤醒将其变为就绪
    precondition: srcType[0] 对应 int 源，srcType[1] 对应 fp 源；唤醒 pdest 等于 psrc 且未被对应取消条件抑制
    observation: 条目在无唤醒时保持不发射，匹配唤醒后于有界拍数内发射
    timing: 唤醒在当前状态更新后影响后续发射选择；不要求同拍组合发射
    source: IssueQueueStdMoud/chisel.md
    evidence_refs: IssueQueueStdMoud/chisel.md:313-333; IssueQueueStdMoud/rtl/EnqEntry_22.sv:1183-1189; IssueQueueStdMoud/rtl/IssueQueueStdMoud.sv:375-376
    basis: inferred
    next_action: 需独立 SrcType/wakeup 合同确认 srcType 编码、is0Lat 与取消窗口
  - id: FC-ORDER
    statement: 当多个 eligible 条目竞争唯一发射口时按队列年龄选择最老条目；未就绪、已发射或已取消条目不阻塞更老/后继 eligible 条目的有界发射
    precondition: 多个合法条目已接受且共享同一发射端口
    observation: 每次 deqDelay valid 的 ROB 身份序列及最终完成集合
    timing: 每次发射只消费一个条目；顺序在独立预测器的有界队列中等价
    source: IssueQueueStdMoud/chisel.md
    evidence_refs: IssueQueueStdMoud/chisel.md:533-595; IssueQueueStdMoud/rtl/AgeDetector_28.sv; IssueQueueStdMoud/rtl/IssueQueueStdMoud.sv:451-483
    basis: inferred
    next_action: 需 owner 明确 simple/comp/enq 三类条目之间的跨类优先级
  - id: FC-PAYLOAD
    statement: 被发射条目的 ROB 三元组、chanelIdx、fuType 摘要、源数据来源、reg-cache 索引和 store ARQ payload 在 deqDelay 输出中保持入队身份与字段值
    precondition: 条目通过正常入队且未被 flush 改写；源字段为合法编码
    observation: io_deqDelay_0_bits_* 与 io_deqOg1Payload_0_*，对照该次接受的输入历史
    timing: 与 deqDelay valid 同拍有效；无有效发射时 payload 不作为事务
    source: IssueQueueStdMoud/chisel.md
    evidence_refs: IssueQueueStdMoud/chisel.md:853-890; IssueQueueStdMoud/rtl/IssueQueueStdMoud.sv:483-566,1026-1047
    basis: inferred
    next_action: 需消费者合同确认 deqDelay 稳定性和带外字段语义
  - id: FC-WAKEUP-LRQ
    statement: store-data 条目成功发射时，对应 wakeupToLRQ valid 在其 store queue 索引上发出且与 ju 发射事件一一对应
    precondition: 合法 store-data fuType 与 sqIdx 字段；发射未被 cancel/flush
    observation: io_wakeupToLRQ_0_valid 与 bits_sqIdx_*，对照同拍 deqDelay 事务
    timing: 本 std IQ 在 deqDelay 产生拍同时给出 LRQ 唤醒
    source: IssueQueueStdMoud/chisel.md
    evidence_refs: IssueQueueStdMoud/chisel.md:934-948; IssueQueueStdMoud/rtl/IssueQueueStdMoud.sv:475-477,577,1020-1025
    basis: inferred
    next_action: 需 LRQ 消费者合同确认唤醒与发射的精确相位和取消行为
  - id: FC-FLUSH
    statement: 有效 flush 对匹配或更老 ROB 条目取消其未来发射；level=1 且 ROB 三元组相同时至少清除该条目
    precondition: flush 使用合法 RobPtr；level 与 isFormer 组合符合上游定义
    observation: flush 后不再发射被取消身份；后续新条目仍可推进
    timing: flush 有效沿更新条目状态，命中条目不在之后形成发射
    source: IssueQueueStdMoud/chisel.md
    evidence_refs: IssueQueueStdMoud/chisel.md:208-213; IssueQueueStdMoud/rtl/EnqEntry_22.sv:362-374,1183-1189
    basis: inferred
    next_action: 需 owner 提供 RobPtr.needFlush 与 level 的独立定义；仅确认本行为的测试不覆盖所有环回边界
  - id: FC-RESPONSE
    statement: 发射后条目保持 issued 以避免重复发射；最终成功响应清除条目并释放容量，失败响应使该条目可重新发射
    precondition: 响应身份与最近发射条目匹配；无 reset/flush/cancel 冲突
    observation: 不发最终成功时无重复 deqDelay；失败后重新出现同身份发射；成功后可接受新条目
    timing: 响应在对应状态更新拍生效，之后按调度延迟重新发射或释放容量
    source: IssueQueueStdMoud/chisel.md
    evidence_refs: IssueQueueStdMoud/chisel.md:597-606,853-927; IssueQueueStdMoud/rtl/EnqEntry_22.sv:336,424-427,961-966,996-1065
    basis: inferred
    next_action: 需响应协议合同确认 failed/finalSuccess 与 s0/s1 阶段映射及重发义务
  - id: FC-CANCEL
    statement: 带合法 load dependency 的取消必须阻止相应末端唤醒/发射旁路，且取消不得误删无关身份
    precondition: 上游按具体 EXU 来源与 loadDependency 编码产生 og0Cancel/ldCancel
    observation: 被取消依赖不产生发射，无关条目正常发射
    timing: 取消窗口与准确来源依赖上游合同
    source: IssueQueueStdMoud/rtl/IssueQueueStdMoud.sv
    evidence_refs: IssueQueueStdMoud/rtl/IssueQueueStdMoud.sv:241-253; IssueQueueStdMoud/chisel.md:285-306,950-965
    basis: open
    next_action: 需要上游生产者/消费者提供 og0Cancel 位与 ldCancel 编码的独立合同后再构造合法反例
checkpoints:
  - id: CK-IDENTITY
    requirement: FC-IDENTITY
    stimulus: 读取登记输入清单并用本次构建配方编译受验顶层
    observation: 构建回执顶层名、源文件集合和输出包身份
    comparison: 与 IssueQueueStdMoud/design.md 及 input_inventory 中登记的实例身份逐项一致
  - id: CK-RESET
    requirement: FC-RESET
    stimulus: 施加至少两个高有效 reset 时钟沿，再释放 reset 并保持两路 enq valid 为低
    observation: reset 拍和释放后 3 拍的 enq ready、deqDelay valid、wakeupToLRQ valid
    comparison: 空队列状态下不产生发射或 LRQ 唤醒；ready 在复位释放后的状态更新拍恢复为 1
  - id: CK-ENQ-READY
    requirement: FC-ENQ-READY
    stimulus: 先保持空队列，再逐条送入可发射或阻塞条目，继续送入直到 ready 拉低并尝试超额入队
    observation: 每个上升沿的 io_enq_0_ready 与两路 valid；仅记录 valid && ready 的接受事务
    comparison: ready 为寄存输出；超容量 valid 不得形成接受或覆盖已存条目，已存条目集合仍完整
  - id: CK-ENQ-ACCEPT
    requirement: FC-ENQ-ACCEPT
    stimulus: 先单路 enq0、再单路 enq1，最后两路同拍 valid 且 ready=1，送入可区分 ROB/opcode/sqIdx
    observation: 接受拍之后分别出现的 deq payload，与接受的输入历史按身份配对
    comparison: 每个握手事务只出现一次；两路同拍接受后恰好产生两个可区分事务，不把未握手输入算入
  - id: CK-ISSUE-ELIGIBLE
    requirement: FC-ISSUE-ELIGIBLE
    stimulus: 在 reset 释放后送入 srcState=1 且 fuType=1<<17、1<<18、两者均置位的单条事务
    observation: 合法等待窗口内 io_deqDelay_0_valid 及其 ROB/fuType；未就绪对照不发射
    comparison: 每个合法 ready 条目在有限窗口内发射一次；非本 IQ fuType 或 srcState=0 在无匹配唤醒时不发射
  - id: CK-SOURCE-READY
    requirement: FC-SOURCE-READY
    stimulus: 送入 srcState=0 的条目，先发出不匹配 psrc 或类型不匹配的唤醒，再发出匹配 rfWen/fpWen 唤醒
    observation: 唤醒前后 io_deqDelay_0_valid 与 ROB；deq 中 dataSources/read enable
    comparison: 不匹配唤醒后仍不发射；匹配唤醒后在有限窗口内发射一次，dataSources 与源类型规则一致
  - id: CK-ORDER
    requirement: FC-ORDER
    stimulus: 连续接受 3 条可区分 ROB 条目，其中一条源未就绪；比较全 ready 与部分阻塞两种序列
    observation: 每拍 io_deqDelay_0_valid 的 ROB 与发射拍序
    comparison: 独立 age-order 模型预测的 eligible 最老条目每次恰好发射一次；阻塞条目不阻塞其他 eligible，无重复
  - id: CK-PAYLOAD
    requirement: FC-PAYLOAD
    stimulus: 用互异的 ROB 三元组、chanelIdx、fuOpType、isRVC、psrc、sqIdx 和源字段接受。
    observation: 对应 deqDelay 与 deqOg1Payload 的每个导出字段，以及 dataSources/rfBankRen/fpRen
    comparison: 与该次握手保存的不可变输入身份逐字段比较；ROB 未匹配或未来未接受的 payload 不得作为期望
  - id: CK-WAKEUP-LRQ
    requirement: FC-WAKEUP-LRQ
    stimulus: 接受带唯一 sqIdx 的合法 store-data 条目并在其首次发射拍采样；另设未发射的阻塞条目对照
    observation: 同拍 io_wakeupToLRQ_0_valid 与 sqIdx 字段，对照 io_deqDelay_0_valid/ROB
    comparison: 首次真实发射与 LRQ 唤醒一一对应且 sqIdx 完全一致；无发射时无额外 valid；重复发射策略由响应场景单独核对
  - id: CK-FLUSH
    requirement: FC-FLUSH
    stimulus: 接受两条不同 ROB 身份且在排队时阻塞；对其中一条施加 level=1、同三元组 flush，释放后再入队新身份
    observation: flush 拍后队列是否发射被取消 ROB，后续新条目是否正常发射
    comparison: 被 flush 身份不再发射；未命中的可发射条目和 flush 后的新条目仍按独立历史产生结果
  - id: CK-RESPONSE
    requirement: FC-RESPONSE
    stimulus: 发射一条 ready 条目，分别保持无最终响应、产生 failed 响应、产生 finalSuccess 响应
    observation: 每个 deqDelay valid 的 ROB 与时间差；响应后容量/ready 和重发行为
    comparison: 无终态不重复发射；failed 后同 ROB 重发一次；finalSuccess 后不重发且条目容量被释放
  - id: CK-CANCEL
    requirement: FC-CANCEL
    stimulus: 待上游合同确认合法 og0Cancel/ldCancel 编码与发射取消窗口后设计成对实验
    observation: 被取消事务及不相关事务的 deqDelay 与 CSR/取消来源
    comparison: 目前无独立合同；必须证明精确取消目标且不误伤无关身份后方可关闭
```
