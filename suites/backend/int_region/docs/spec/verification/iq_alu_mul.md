
# IssueQueueAluMul 验证规格

## 行为划分与结果域

本规格把设计规格中的 12 个功能点展开为 15 个场景和 17 个 `ut_check` 单元。场景均以真实端口事务描述：上游在 `io_enq_0/1` 提供字段，DUT 在 `io_enq_0_ready` 有效且未 flush 的上升沿接受；下游在 `io_deqDelay_0_valid` 有效拍观察发射，在 `io_wakeupToIQ_0_valid` 有效拍观察唤醒，并分别观察 busy table、取消与复位。`io_deqDelay_0` 没有外部 ready，因此有效拍即消费拍；`io_deqOg1Payload_0` 必须与同一有效拍对齐。

结果域覆盖正常接受/发射、ready/flush 拒绝、容量背压、源未就绪等待、匹配与不匹配唤醒、同拍多候选年龄选择、响应成功/失败、flush/cancel 和复位。未启用功能类型、性能计数器和执行单元运算结果不属于本 DUT 结果域，记为 out-of-domain，由上层或消费者承接。

| 行为族 × 结果域 | 正常接受/发射 | 背压、等待或拒绝 | 唤醒、响应与控制 |
|---|---|---|---|
| 入队与容量 | `planned`: S-ENQ-ACCEPT, S-ENQ-PAYLOAD | `planned`: S-ENQ-REJECT, S-ENQ-CAPACITY | `na`: 上游编码合法性由 producer 承接 |
| 源就绪、唤醒与选择 | `planned`: S-SRC-READY, S-AGE-SELECT, S-DEQ-LATENCY, S-DEQ-PAYLOAD | `planned`: S-WAKEUP-REJECT | `planned`: S-WAKEUP-MATCH |
| 忙表与响应 | `planned`: S-BUSY-TABLE | `planned`: S-RESPONSE-LIFECYCLE | `planned`: S-RESPONSE-LIFECYCLE（失败重试/最终释放） |
| 冲刷、取消与复位 | `planned`: S-RESET（复位后新事务） | `planned`: S-CANCEL | `planned`: S-FLUSH |

## 场景与独立预期

所有 expected 都来自输入历史、公开 Chisel/编码合同或明确标为 inferred 的实现观察；不读取 DUT 内部状态作为 golden。`IssueQueueAluMul/chisel.md` 和 `IssueQueueAluMul/FuType.scala.md` 可支持 `confirmed` 部分；`EntriesAluMul.sv`、`OthersEntry_72.sv` 与 `FuBusyTableWrite_35.sv` 只能支持 characterization，相关场景在报告中保持待独立确认。每个场景都在有限拍数或所有已接受条目结清后结束；有限窗口内没有预期发射、重复或幽灵输出均视为完成义务的一部分。

```yaml
kind: verification
dut: IssueQueueAluMul
behavior_matrix:
  - id: M-ENQ-ACCEPT
    scenario: S-ENQ-ACCEPT
    checkpoint: CK-ENQ-HANDSHAKE
    outcome: ready 为高且无 flush 的 valid 入队被接受并在后续合法发射
    status: planned
  - id: M-ENQ-REJECT
    scenario: S-ENQ-REJECT
    checkpoint: CK-ENQ-HANDSHAKE
    outcome: flush 有效或 ready 为低时不接受，且不产生幽灵发射
    status: planned
  - id: M-ENQ-PAYLOAD
    scenario: S-ENQ-PAYLOAD
    checkpoint: CK-ENQ-PAYLOAD
    outcome: 接受条目的身份、控制字段、立即数和源字段在发射时保持一致
    status: planned
  - id: M-ENQ-CAPACITY
    scenario: S-ENQ-CAPACITY
    checkpoint: CK-ENQ-CAPACITY
    outcome: 容量不足时 ready 背压且不覆盖旧条目，释放后恢复入队
    status: planned
  - id: M-SRC-READY
    scenario: S-SRC-READY
    checkpoint: CK-SRC-READY
    outcome: 源未就绪时保持等待，匹配源就绪后有限拍内发射
    status: planned
  - id: M-WAKEUP-MATCH
    scenario: S-WAKEUP-MATCH
    checkpoint: CK-WAKEUP
    outcome: 匹配且未取消的 WB/IQ 唤醒解除等待并使条目可发射
    status: planned
  - id: M-WAKEUP-REJECT
    scenario: S-WAKEUP-REJECT
    checkpoint: CK-WAKEUP
    outcome: 不匹配、rfWen=0 或被取消的唤醒不解除等待
    status: planned
  - id: M-AGE-SELECT
    scenario: S-AGE-SELECT
    checkpoint: CK-AGE-SELECT
    outcome: 每拍至多一项，复杂优先于简单优先于入队槽，同类最老
    status: planned
  - id: M-DEQ-LATENCY
    scenario: S-DEQ-LATENCY
    checkpoint: CK-DEQ-LATENCY
    outcome: 合法候选在选择的下一拍出现，空队列和未就绪不产生伪有效
    status: planned
  - id: M-DEQ-PAYLOAD
    scenario: S-DEQ-PAYLOAD
    checkpoint: CK-DEQ-PAYLOAD
    outcome: 发射有效拍的 deqDelay 与 deqOg1Payload 字段对应同一选中条目
    status: planned
  - id: M-BUSY-TABLE
    scenario: S-BUSY-TABLE
    checkpoint: CK-BUSY-TABLE
    outcome: 忙表输出与后续 ALU/MUL 发射抑制/恢复符合配置生命周期
    status: planned
  - id: M-RESP-HOLD
    scenario: S-RESPONSE-LIFECYCLE
    checkpoint: CK-RESPONSE-LIFECYCLE
    outcome: 最终成功响应前已发射条目不被重复发射
    status: planned
  - id: M-RESP-FAIL-RETRY
    scenario: S-RESPONSE-LIFECYCLE
    checkpoint: CK-RESPONSE-LIFECYCLE
    outcome: 失败响应后同一身份可重新成为候选并再次发射
    status: planned
  - id: M-RESP-SUCCESS-CLEAR
    scenario: S-RESPONSE-LIFECYCLE
    checkpoint: CK-RESPONSE-LIFECYCLE
    outcome: 最终成功响应释放条目且有限窗口内无幽灵输出
    status: planned
  - id: M-FLUSH-REMOVE
    scenario: S-FLUSH
    checkpoint: CK-FLUSH-CANCEL
    outcome: 合法 flush 只移除受影响 ROB 条目，未受影响条目仍可发射
    status: planned
  - id: M-CANCEL-SUPPRESS
    scenario: S-CANCEL
    checkpoint: CK-FLUSH-CANCEL
    outcome: 匹配 og/load cancel 阻止或撤销对应发射/唤醒，不匹配取消无副作用
    status: planned
  - id: M-RESET-CLEAR
    scenario: S-RESET
    checkpoint: CK-RESET
    outcome: 复位清除旧在途条目，释放后 ready 恢复且新事务可正常发射
    status: planned
scenarios:
  - id: S-ENQ-ACCEPT
    requirement: FC-ENQ-HANDSHAKE
    stimulus: 复位释放后，在 io_enq_0_ready 为高的上升沿向 io_enq_0 送入一个合法 ALU 条目，保持字段直到握手完成；随后让源保持就绪并观察输出。
    expected: 该 valid 与 ready 的上升沿被记为唯一接受；对应身份在有限拍内出现在 io_deqDelay_0_valid，且只出现一次。
    oracle: 独立输入历史按 valid&&ready&&!flush 记账，并与公开 DecoupledIO 合同核对。
    completion: 观察到一次对应发射并完成最终响应，或确认有限观察窗口内无旧身份/额外输出。
    status: active
  - id: S-ENQ-REJECT
    requirement: FC-ENQ-HANDSHAKE
    stimulus: 在队列空闲时分别施加 flush 有效且 valid 为高、ready 为低时 valid 为高的入队；撤销条件后观察若干拍。
    expected: 未握手的输入不进入队列，不出现对应身份的有效发射或唤醒。
    oracle: 独立输入历史与公开 flush/enq 握手条件；未满足接受条件的输入不产生条目。
    completion: 覆盖每个拒绝条件并在条件撤销后的有限窗口内确认无幽灵输出。
    status: active
  - id: S-ENQ-PAYLOAD
    requirement: FC-ENQ-PAYLOAD
    stimulus: 依次接受带互异 ROB、chanelIdx、pdest、rfWen、fuOpType、selImm、imm、psrc、srcType 和 load dependency 的 ALU 与 MUL 条目，并让它们依次发射。
    expected: 每个发射有效拍的 deqDelay 与 deqOg1Payload 字段逐项等于对应入队快照；zero/imm/reg 来源和依赖位按公开映射输出。
    oracle: 入队接受沿保存的独立字段快照、FuType/Opcode/package 编码与公开映射规则。
    completion: 两个条目均被比较并完成响应，有限窗口内无错配或额外输出。
    status: active
  - id: S-ENQ-CAPACITY
    requirement: FC-ENQ-CAPACITY
    stimulus: 以源未就绪条目持续合法入队直到 ready 拉低，期间保留未接受输入；随后逐项提供唤醒并完成响应释放条目，再继续合法入队。
    expected: ready 低时不再接受，旧条目不被覆盖；释放后 ready 恢复，所有已接受且未取消条目按身份结清。
    oracle: 独立输入计数、合法握手历史和有限容量不变量；不把 ready 假定为恒高。
    completion: 观察到至少一次 ready 背压和一次恢复，随后在有限窗口内核对全部接受条目。
    status: active
  - id: S-SRC-READY
    requirement: FC-SRC-READY
    stimulus: 接受一个 srcState=0 的条目，在无匹配唤醒时观察若干拍；随后提供合法匹配唤醒并观察后续拍。
    expected: 源未就绪窗口内 io_deqDelay_0_valid 保持低；匹配唤醒后有限拍内该条目被发射一次。
    oracle: 独立源就绪状态机，依据 package.scala 的 SrcState busy/rdy 和输入依赖历史。
    completion: 覆盖等待与解除等待两个阶段，且无提前发射或额外输出。
    status: active
  - id: S-WAKEUP-MATCH
    requirement: FC-WAKEUP
    stimulus: 从干净队列开始，分别向等待条目施加匹配 pdest、rfWen=1 的 WB 唤醒与 IQ 唤醒，并在有效沿后保持输入稳定。
    expected: 对应源被解除等待，条目在模型预测的拍被发射；发射后 io_wakeupToIQ_0 携带该发射条目的目的寄存器与写使能。
    oracle: 公开唤醒端口连接与独立源寄存器匹配模型；精确同拍可见性作为 inferred 观察项记录。
    completion: WB 与 IQ 两种来源均至少覆盖一次发射并完成响应。
    status: active
  - id: S-WAKEUP-REJECT
    requirement: FC-WAKEUP
    stimulus: 对等待条目分别施加 pdest 不匹配、rfWen=0、以及带匹配 load dependency 但被 cancel 的唤醒。
    expected: 等待状态不被错误解除，条目不在拒绝窗口内发射；被取消唤醒不产生后续有效发射。
    oracle: 独立寄存器匹配与取消模型；取消组合作为 inferred 观察项。
    completion: 每种拒绝条件均在有限窗口内确认无发射，并与正对照区分。
    status: active
  - id: S-AGE-SELECT
    requirement: FC-AGE-SELECT
    stimulus: 在同一合法历史中建立可区分的复杂、简单和入队槽候选，使多个候选同时可发射，并按不同到达顺序重复一次。
    expected: 每次只输出一个有效条目；顺序符合复杂优先于简单、简单优先于入队槽、同类最老，所有条目最终各发射一次。
    oracle: 独立年龄/类别队列模型，类别优先级来自公开 IssueQueueImp 选择路径。
    completion: 所有候选完成响应并逐身份对账，未出现重复、丢失或同拍双发。
    status: active
  - id: S-DEQ-LATENCY
    requirement: FC-DEQ-LATENCY
    stimulus: 从空队列开始保持无候选，接受一个已就绪 ALU 候选并撤销入队，随后保持空队列；另以未就绪候选作对照。
    expected: 空队列/未就绪时 valid 为低；已就绪候选在独立周期模型预测的选择后一拍出现，且无外部 ready 依赖。
    oracle: 公开 IssueQueueImp 的 deqBeforeDly 到 deqDelay 寄存器路径和独立周期计数。
    completion: 覆盖空、单有效、空和未就绪四段，逐拍比较 valid。
    status: active
  - id: S-DEQ-PAYLOAD
    requirement: FC-DEQ-PAYLOAD
    stimulus: 让 ALU 与 MUL、不同源来源、不同依赖和不同目的寄存器的条目依次发射，并在每个入队拍保存完整快照。
    expected: io_deqDelay_0 和同拍 io_deqOg1Payload_0 的全部可见字段等于独立模型选中的唯一条目；fuType 只包含对应 alu/mul 位。
    oracle: 输入快照、年龄选择模型与公开端口字段连接，不读取 DUT 内部条目。
    completion: ALU 与 MUL 至少各比较一次，所有字段比较完成后结清条目。
    status: active
  - id: S-BUSY-TABLE
    requirement: FC-BUSY-TABLE
    stimulus: 在队列中预置多个 ALU/MUL，先发射一项，随后在保持响应缺省、失败响应和成功响应三种条件下观察 io_wbBusyTableWrite_0_intWbBusyTable 与下一次发射。
    expected: 忙表位与配置化生命周期一致，忙碌时禁止对应功能类型，释放后恢复发射；不产生永久阻塞。
    oracle: 公开 busy-table 接口和 FuConfig 生命周期；当前缺少独立 FuConfig 文本，精确 0/2 拍映射保持 inferred，运行结果只能作为 characterization 直到补证。
    completion: 覆盖 ALU/MUL、成功/失败和恢复四类观察；若独立生命周期仍缺证，记录残余而不宣称硬件通过。
    status: active
  - id: S-RESPONSE-LIFECYCLE
    requirement: FC-RESPONSE-LIFECYCLE
    stimulus: 发射一个带唯一身份的条目，先保持 og1 最终成功为低观察若干拍，再施加失败响应，随后再次发射同一身份并施加最终成功响应；ALU/MUL 各做一组。
    expected: 响应缺省时不重发；失败响应后同身份在有限拍内重发；最终成功响应后条目释放且无额外输出。
    oracle: 独立条目生命周期模型；响应语义来自生成 RTL，当前标为 inferred，需与正向/失败成对结果一起核对。
    completion: 三种响应阶段均被观察到并绑定同一身份，有限窗口内无幽灵输出。
    status: active
  - id: S-FLUSH
    requirement: FC-FLUSH-CANCEL
    stimulus: 在队列中同时建立不同 ROB 指针的等待条目，施加覆盖部分条目的合法 flush（含 level/former 字段），随后提供剩余条目的源就绪并完成发射。
    expected: 被 flush 的条目不再发射或唤醒；未受影响条目仍按模型完成，旧身份不重新出现。
    oracle: 独立 ROB 顺序、level/former 过滤模型与公开 flush 端口合同；精确移除边界作为 inferred 观察项。
    completion: 受影响的每个已接受条目均无输出，未受影响条目至少一项完成，有限窗口无幽灵输出。
    status: active
  - id: S-CANCEL
    requirement: FC-FLUSH-CANCEL
    stimulus: 对等待或刚发射的条目分别施加匹配/不匹配的 og0Cancel 与 ldCancel，并在取消后保持输入稳定观察若干拍。
    expected: 匹配取消阻止或撤销对应发射/唤醒，不匹配取消不改变正常完成；队列最终可接受新条目。
    oracle: 独立 load dependency/取消匹配模型；具体同拍优先级来自生成 RTL，当前为 inferred。
    completion: 正反对照各覆盖一次，确认无受影响条目继续发射或唤醒。
    status: active
  - id: S-RESET
    requirement: FC-RESET
    stimulus: 先建立等待条目和已发射但未响应条目，施加复位并释放，随后接受带全新 ROB/pdest 的条目。
    expected: 复位后旧条目不再输出或唤醒，ready 按容量恢复，新条目按独立队列模型发射且不与旧身份混淆。
    oracle: 公开复位端口和独立队列清空模型；精确 reset 相位来自生成 RTL，当前为 inferred。
    completion: 旧条目有限窗口内无输出，新条目至少完成一次发射并结清。
    status: active
```
