
# IssueQueueAluI2fBrhNjmp 设计规格

## 1. 本次 DUT、版本与输入盘点

- DUT 顶层：`IssueQueueAluI2fBrhNjmp`
- 基线：`public-9b0eeb0a5` / `DefaultConfig`（来源：`IssueQueueAluI2fBrhNjmp/README.md`）
- 设计来源：OpenXiangShan/XiangShan 9b0eeb0a578200b0cff50e0f03f10d459adef1ab
  `src/main/scala/xiangshan/backend/issue/IssueQueue.scala:70`，设计意图拷贝见
  `IssueQueueAluI2fBrhNjmp/chisel.md`
- 实例样本：`XSTop.core_with_l2.core.backend.inner_intRegion.issueQueueALU2BJU2_AluI2fBrhNjmp`
- 完整 RTL 闭包：`IssueQueueAluI2fBrhNjmp/rtl/`（17 个 `.sv`，主文件
  `IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv`）
- 资料盘点：`ut_project/results/input_inventory.json`（`document_mode=provided`，无
  `outside_review_count`）

本次资料均为源码/设计意图拷贝（`chisel.md`、`FuType.scala.md`、`package.scala.md`、
`Opcode.scala.md`）与生成 RTL，未提供独立的设计说明合同或接口协议文档。因此本规格中
行为要求先按 `inferred` 记录，关键规则未得到独立确认处保持 `open`；后续应以真实 RTL 与
设计来源双向核对，不把 RTL 自身当作独立 oracle。

## 2. 参数与结构概要

按当前 RTL 连接与子模块实例核对，当前配置为：

- 18 个 entry：2 个 enqueue 直通槽（entry 0..1）、6 个 simple 槽（entry 2..7）、10 个
  complex 槽（entry 8..17），见 `EntriesAluI2fBrhNjmp.sv` 的 `io_valid[17:0]`、
  `io_deqSelOH_*_bits[17:0]`。
- 2 个 enqueue 端口（`io_enq_0_*`、`io_enq_1_*`）与 2 个 dequeue 端口
  （`io_deqDelay_0_*`、`io_deqDelay_1_*`）。
- 端口分工：deq0 接受 `FuType.alu`（bit 6）与 `FuType.i2f`（bit 3）；deq1 接受
  `FuType.brh`（bit 2）与 `FuType.njmp`（bit 0）。由此形成
  `AluI2fBrhNjmp` 四合一的 issue queue。
- 同周期 `io_enq_0_ready` 是唯一导出的入队 ready；RTL 中 `enqReady_last_REG` 同时控制
  `io_enq_0` 与 `io_enq_1` 的有效入队（`age_io_enq_0/1`），`io_enq_1_ready` 未作为顶层
  端口导出，按共享 ready 处理并在测试中作为接口观察点记录。
- `io_flush_*` 为 redirect/level/ROB 指针冲刷输入；`io_og0Resp_*`、`io_og1Resp_*` 及
  busy table 输入/输出参与发射后响应与资源忙状态维护。
- `io_wakeupFromWB_*`、`io_wakeupFromIQ_*`、`io_wakeupFromWBDelayed_*`、
  `io_wakeupFromIQDelayed_*` 为源操作数唤醒输入；`io_wakeupToIQ_0_*` 与
  `io_wakeupToIQ_0_bits_*Copy*`、`io_deqOg1Payload_*` 为发射后的唤醒/输出负载。
- `io_ldCancel_*`、`io_og0Cancel_*` 为取消输入；`io_busyTableI2F` 为 i2f 写回忙表输出；
  `io_validCntDeqVec_0/1` 为各 deq 端口可接受的合法 entry 计数。

## 3. 责任边界

本 DUT 负责：

1. 在合法复位/时钟下接受上游入队的指令条目（含 payload、源操作数状态与依赖）。
2. 维护 entry 的 valid/issued/canIssue/源操作数 ready 状态，响应唤醒、busy table、
   flush、cancel 与 og0/og1 响应。
3. 对每个 dequeue 端口按模块配置的 FuType 范围筛选可发射 entry，并按设计选 oldest
   eligible entry，输出 `io_deqDelay_*` 与唤醒/负载输出。
4. 通过 `io_validCntDeqVec_*` 反映当前可发射计数，通过 `io_busyTableI2F` 反映 i2f 写回
   忙状态滑窗。

不由本 DUT 负责（上层/环境承接）：

1. 上层取指、译码、ROB 重命名及真实指令语义计算。
2. 上游发射给本 DUT 的 FuType/srcType/srcState/pdest/robIdx 等编码的生成与合法性保证。
3. 生产阶段真实 EXU 的完整执行、写回数据与访存取消原因本身；本 DUT 只处理这些输入并
   按其端口合同响应。
4. 跨 IQ 的全局调度与死锁/活锁证明；本 DUT 只对单个 IssueQueue 的局部行为负责。

## 4. 主要风险与待确认项

- **缺少独立规格**：目前可从 `chisel.md` 和 RTL 推断契约，但没有独立协议文本；任何
  `confirmed` 之外的结论必须保留 `inferred/open` 和下一步确认动作。
- **端口可观察性**：`io_enq_1_ready` 未导出，需以 `io_enq_0_ready` 与
  `_entries_io_validRegNext`/`age_io_enq_*` 的实际 RTL 连接核对共享 ready 语义；若消费方
  需要独立 ready，应记为观察缺口而非默认成立。
- **年龄/优先级**：complex > simple > enq 的优先级与各池内部 oldest 选择、同拍双发射的
  互斥与资源冲突需要通过可区分输入验证，不能只检查“有输出”。
- **flush/cancel 与在途条目**：flush 的 level/robIdx 比较、og0/og1 失败与 load cancel
  对 entry 有效性、发射和唤醒队列的取消边界需要单独覆盖。
- **唤醒与 busy table 交互**：源操作数由 busy 转为 ready、同拍唤醒与发射、`busyTableI2F`
  的延迟滑窗是主要时序风险。
- **位宽与合法域**：`imm` 在 enq 为 32bit，而 `io_deqOg1Payload_1_imm` 为 20bit，
  `io_deqOg1Payload_0_imm` 为 32bit；需按各输出端口位宽核对，不可把导出裁剪当成需求。

## 5. 覆盖目标与退出条件

本任务按 `ut_project` 当前启用的全部阶段完成验证。退出条件区分两种交付：

1. **硬件通过交付**：所有 active 场景在真实构建的 `IssueQueueAluI2fBrhNjmp` 上执行；
   每条 `planned` 行为单元都有独立来源的预期与实际 `ut_check` 比较；设施自检通过；
   当前完整运行的功能覆盖目标达成，无未关闭的必验缺口或未解释的失败。
2. **如实披露报告交付**：若遇到合法输入下的真实 RTL 失败、缺少独立依据而无法确认的
   要求、或当前配置下无法观察/触达的边界，保留真实 `FAIL`/`INCOMPLETE`，按
   `guide_doc/ut_results.md` 形成逐例 CASE 与交付报告；不得把残余登记当作硬件通过。

覆盖目标：

- 入队：单端口/双端口合法入队、ready 反压与满队列拒绝、复位后恢复、flush 抑制入队。
- 发射：deq0（ALU/I2F）与 deq1（BRH/NJMP）各自合法 FuType；src ready/busy、唤醒后
  可发射；age/class 优先级；单/双发射；`validCntDeqVec` 计数一致。
- 取消/冲刷：flush、og0/og1 失败、load cancel 对未发射/已发射条目的影响。
- 输出与唤醒：`io_deqDelay_*` 负载字段、`io_deqOg1Payload_*`、`io_wakeupToIQ_0`、
  `io_busyTableI2F` 与 busy table 读写交互。
- 覆盖模型必须统计真实观察且经比较的行为；对无法观察/未定义的范围留存缺口说明。

## 6. 功能要求（Requirements）

以下行为要求从 `chisel.md` 与生成 RTL 的读写路径推导；在缺少独立接口协议的情况下，
`basis` 均为 `inferred` 或 `open`，待设计负责人/独立合同确认相关条目后才能转为
`confirmed`。除非另有说明，时间关系均以 `posedge clock` 采样为准。

```yaml
kind: design
dut: IssueQueueAluI2fBrhNjmp
behavior_groups:
  - id: FG-RESET
    behavior: 复位与空闲态下队列状态、忙表状态和输出有效性的基线行为
    source: IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#reset; IssueQueueAluI2fBrhNjmp/chisel.md#L893-L927
    responsibility: 本层 IssueQueueAluI2fBrhNjmp；复位后输入环境保持空闲
    requirements: [FC-RESET]
  - id: FG-ENQUEUE
    behavior: 入队端口的接受、共享 ready 反压、flush 抑制与 entry 池迁移
    source: IssueQueueAluI2fBrhNjmp/chisel.md#L208-L212,L311-L418; IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L532-L533,L1141-L1153,L1885
    responsibility: 本层 IssueQueueAluI2fBrhNjmp；上游负责产生合法入队事务并保持 valid 直到接受
    requirements: [FC-ENQ-ACCEPT, FC-ENQ-SHARED-READY, FC-ENQ-BACKPRESSURE, FC-ENQ-FLUSH-GATE, FC-ENQ-TRANSITION]
  - id: FG-ISSUE-SELECTION
    behavior: 可发射判定、FuType 端口分工、年龄/池优先级、单次发射、双发射与可发射计数
    source: IssueQueueAluI2fBrhNjmp/chisel.md#L215-L263,L427-L595,L745-L764,L1003-L1019; IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L626-L764,L1384-L1389,L1891-L1966
    responsibility: 本层 IssueQueueAluI2fBrhNjmp；执行单元负责消费 deq 输出并提供响应
    requirements: [FC-ISSUE-CANISSUE, FC-ISSUE-FUTYPE-SPLIT, FC-ISSUE-PRIORITY-AGE, FC-ISSUE-ONCE, FC-ISSUE-DUAL, FC-VALIDCNT]
  - id: FG-COMPLETION-CANCEL
    behavior: 冲刷、load/og0 取消及 og0/og1 响应驱动的 entry 生命周期与重发
    source: IssueQueueAluI2fBrhNjmp/rtl/OthersEntry_32.sv#L399-L459,L423-L443,L757-L761,L1128-L1131; IssueQueueAluI2fBrhNjmp/rtl/OthersEntry_38.sv#L351-L363,L420-L425,L499-L502,L655-L726
    responsibility: 本层 IssueQueueAluI2fBrhNjmp；重定向/异常摘要由上游 ROB 与 EXU 提供
    requirements: [FC-FLUSH, FC-CANCEL-LOAD, FC-CANCEL-OG0, FC-RESP-OG0-OG1]
  - id: FG-WAKEUP-BUSY
    behavior: 源操作数唤醒、busy table 屏蔽/写回状态及发射后向其他 IQ 的唤醒生成
    source: IssueQueueAluI2fBrhNjmp/chisel.md#L178-L180,L382-L400,L608-L757,L760-L851,L969-L1001; IssueQueueAluI2fBrhNjmp/rtl/MultiWakeupQueue_2.sv; IssueQueueAluI2fBrhNjmp/rtl/FuBusyTableRead_18.sv; IssueQueueAluI2fBrhNjmp/rtl/FuBusyTableWrite_18.sv
    responsibility: 本层 IssueQueueAluI2fBrhNjmp；上游提供唤醒/busy 输入，下游消费 io_wakeupToIQ_0 与忙表输出
    requirements: [FC-WAKEUP-SRC, FC-BUSYTABLE, FC-BUSYTABLE-I2F, FC-WAKEUP-TO-IQ]
  - id: FG-OUTPUT-PAYLOAD
    behavior: 发射输出端口与 OG1 payload 的字段保真和有效拍对齐
    source: IssueQueueAluI2fBrhNjmp/chisel.md#L853-L891; IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L1038-L1096,L1967-L2018; IssueQueueAluI2fBrhNjmp/rtl/EntriesAluI2fBrhNjmp.sv#L13546-L14346
    responsibility: 本层 IssueQueueAluI2fBrhNjmp；下游 EXU 按端口精度消费 deqDelay/deqOg1Payload
    requirements: [FC-OUT-PAYLOAD]
requirements:
  - id: FC-RESET
    statement: >-
      复位有效时所有 entry 的 valid/issued 状态清零，io_busyTableI2F 清零，
      io_wbBusyTableWrite_0_fpWbBusyTable 清零，io_enq_0_ready 的复位值为 0 并在复位
      释放后的下一拍按就绪公式更新；复位后输入保持空闲且没有合法发射时，
      io_deqDelay_0_valid / io_deqDelay_1_valid 不得表示任何真实 entry 的发射。
    precondition: reset 有效并随后释放；复位后没有入队或唤醒输入。
    observation: io_enq_0_ready、io_deqDelay_0_valid、io_deqDelay_1_valid、
      io_validCntDeqVec_0/1、io_busyTableI2F、io_wbBusyTableWrite_0_fpWbBusyTable。
    timing: reset 采样后的首个上升沿；enq ready 在复位后第 1 个时钟沿更新。
    source: IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L1131-L1153,L1885-L1886; IssueQueueAluI2fBrhNjmp/chisel.md#L893-L927,L1061-L1062
    basis: inferred
    next_action: 与设计负责人确认 deqDelay 寄存器的复位契约；当前 RTL 的 deqDelay_valid 不在复位分支中，需动态核实其初始值是否造成伪发射。

  - id: FC-ENQ-ACCEPT
    statement: >-
      在 io_flush_valid=0 且 io_enq_0_ready=1 的上升沿，对每个 N∈{0,1}，
      io_enq_N_valid=1 的事务被接受并保存其 payload 与源状态；被接受的业务在后续满足
      发射条件时应能从对应 deq 端口观察到，且 payload 字段与输入一致（不可观察的高位按
      观察精度表处理）。
    precondition: 复位完成；io_enq_0_ready=1；io_flush_valid=0；fuType 为 32bit one-hot 且
      仅置位 bit6(alu)/bit3(i2f)/bit2(brh)/bit0(njmp) 之一；srcType/srcState 等编码合法。
    observation: 接受后的 io_validCntDeqVec_* 变化；后续 io_deqDelay_*_valid 与 payload
      字段（robIdx、chanelIdx、fuType、ftqIdx/ftqOffset、psrc/pdest、rfWen/fpWen 等）。
    timing: 上升沿接受；最早在下一拍参与发射选择，deqDelay 输出在再下一拍有效。
    source: IssueQueueAluI2fBrhNjmp/chisel.md#L208-L212,L313-L359,L418; IssueQueueAluI2fBrhNjmp/rtl/EntriesAluI2fBrhNjmp.sv#L11225-L11281
    basis: inferred
    next_action: 获取上游 producer 接口合同，确认 RegionInUop 字段合法域与共享 ready 约定。

  - id: FC-ENQ-SHARED-READY
    statement: >-
      io_enq_0 与 io_enq_1 共用顶层 io_enq_0_ready 作为接受条件；当共享 ready=1 且
      flush=0 时两路可同时被接受，ready=0 时两路均不得被接受。
    precondition: 复位完成；两路 enq 输入均满足合法编码。
    observation: io_enq_0_ready；两路 payload 是否在后续 deq 中出现；io_validCntDeqVec_*。
    timing: 接受发生在 valid && ready && !flush 的上升沿。
    source: IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L532-L533,L1141-L1153,L1885; IssueQueueAluI2fBrhNjmp/chisel.md#L208-L212
    basis: inferred
    next_action: 确认父级是否将 io_enq_0_ready 同接两路 enq；当前 io_enq_1_ready 未导出。

  - id: FC-ENQ-BACKPRESSURE
    statement: >-
      io_enq_0_ready=0 时即使 enq valid=1 也不接受新事务；ready 由 next-state 占用
      计算并寄存输出，只在 (simple 池未近满或 enq 入口槽为空) 且不存在 valid&issued
      的 enq 槽时置 1。在 valid 保持到 ready 重新拉高后事务只被接受一次，不丢失也不重复。
    precondition: 复位完成；持续提供合法 enq；覆盖 ready 从 1 变 0 与从 0 恢复。
    observation: io_enq_0_ready 时序；被接受事务的 deq 出现次数；io_validCntDeqVec_*。
    timing: ready 为寄存输出；接受沿以当前采样 ready 为准。
    source: IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L1141-L1153,L1885; IssueQueueAluI2fBrhNjmp/chisel.md#L1004-L1007,L1044-L1062
    basis: inferred
    next_action: 用独立队列模型核对 ready 反压期间的接受集合；simple 池“近满”阈值需由设计确认。

  - id: FC-ENQ-FLUSH-GATE
    statement: >-
      io_flush_valid=1 的周期内，即使 enq valid 与 ready 同时为高，也不得将 enq 写入
      entry；该事务在后续不产生发射。
    precondition: 复位完成；io_flush_valid=1；enq 请求合法。
    observation: 后续 deqDelay 不出现该 payload；io_validCntDeqVec_* 不因该请求增加。
    timing: flush 与 enq 同拍时优先抑制入队。
    source: IssueQueueAluI2fBrhNjmp/chisel.md#L210-L212,L314; IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L532-L533
    basis: inferred
    next_action: 向设计负责人确认 flush 与 enq 同拍时的优先级合同。

  - id: FC-ISSUE-CANISSUE
    statement: >-
      一个 entry 只有在其 valid=1、未被 flush、issued=0、两路源操作数就绪（或 complex
      entry 获得同拍 IQ wakeup bypass）且未被 busy table mask 时，才可被发射；任一条件
      不满足时不得产生该 entry 的 deq 有效输出。
    precondition: 合法 enq 接受后；分别构造 srcState=0/1、issued=0/1、flush 与 busy mask 组合。
    observation: io_deqDelay_0/1_valid、payload 身份与 io_validCntDeqVec_*。
    timing: canIssue 为组合判定；deqDelay 在下一拍给出寄存后的 valid/payload。
    source: IssueQueueAluI2fBrhNjmp/chisel.md#L215-L263,L427-L463; IssueQueueAluI2fBrhNjmp/rtl/OthersEntry_32.sv#L1416-L1428,L1525-L1526; IssueQueueAluI2fBrhNjmp/rtl/OthersEntry_38.sv#L723-L726,L1340-L1356
    basis: inferred
    next_action: 确认 srcState 与 wakeup bypass 的消费者合同；当前只来自设计源码与 RTL 推断。

  - id: FC-ISSUE-FUTYPE-SPLIT
    statement: >-
      deq0 只发射 FuType.alu（bit6）或 FuType.i2f（bit3）的事务，deq1 只发射
      FuType.brh（bit2）或 FuType.njmp（bit0）的事务；任何 entry 不得出现在不接受的
      deq 端口上。
    precondition: 分别入队四种合法 FuType 的 entry（fuType 为 one-hot，bit6/bit3/bit2/bit0
      之一），源操作数就绪。
    observation: io_deqDelay_0_bits_fuType、io_deqDelay_1_bits_fuType 及对应 robIdx/chanelIdx。
    timing: 每次 deqDelay valid 采样；同拍两端口可分别发射合法类型。
    source: IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L626-L678,L701-L740; IssueQueueAluI2fBrhNjmp/FuType.scala.md#L15-L30
    basis: inferred
    next_action: 获取当前配置 exuBlockParams 的独立配置说明，确认 deq0/deq1 的 FuType 集合。

  - id: FC-ISSUE-PRIORITY-AGE
    statement: >-
      在多个 eligible entry 共存时，每个 deq 端口的选择顺序为：若 complex 池有
      eligible entry 则从其最老项中选择；否则若 simple 池有 eligible entry 则选其最老项；
      否则从 enq 池选最老项。某候选被取消/冲刷时不产生该候选的发射并按同一优先级考虑
      下一个 eligible 项；deq0 与 deq1 独立按各自 FuType 过滤。
    precondition: 构造至少两个可区分身份、按已知顺序入队的同类型/跨池 eligible entry。
    observation: 连续或同拍 deqDelay_*_valid 上的 robIdx/chanelIdx、FuType 与顺序。
    timing: 选择在 deq 组合路径完成；输出在下一拍寄存。
    source: IssueQueueAluI2fBrhNjmp/chisel.md#L533-L595,L745-L764; IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L741-L755,L1384-L1389
    basis: inferred
    next_action: 由设计负责人确认 complex/simple/enq 的优先级及同拍双发射的仲裁合同。

  - id: FC-ISSUE-ONCE
    statement: >-
      同一 entry 在 issued=0 时最多被选中发射一次；发射后 issued 置 1，在最终成功响应
      清除 valid 前不得重复发射；收到失败响应或 load cancel 后 issued 清除，允许重新
      参与发射。
    precondition: 单条合法 entry；分别提供 og0Resp failed=0/1 与 og1Resp finalSuccess=0/1。
    observation: 同一 robIdx/payload 的 deq 次数；io_validCntDeqVec_*；后续是否重发。
    timing: 发射边沿置 issued；响应在对应 og0/og1 采样拍生效到下一状态。
    source: IssueQueueAluI2fBrhNjmp/chisel.md#L853-L891; IssueQueueAluI2fBrhNjmp/rtl/OthersEntry_32.sv#L1128-L1131,L456-L459; IssueQueueAluI2fBrhNjmp/rtl/OthersEntry_38.sv#L499-L502
    basis: inferred
    next_action: 确认 og0Resp/og1Resp 的时序与失败重发语义；当前从 RTL 推断。

  - id: FC-ISSUE-DUAL
    statement: >-
      当 deq0 与 deq1 各自存在 at least 一个 eligible entry 时，两端口可在同一拍同时
      产生有效发射；当某一端口无 eligible entry 时该端口不产生有效输出。
    precondition: 至少分别入队一个 alu/i2f 与一个 brh/njmp，源状态就绪。
    observation: 同拍 io_deqDelay_0_valid、io_deqDelay_1_valid 及其独立的 payload。
    timing: 同一上升沿采样的双端口 valid；输出在下一拍同时可见。
    source: IssueQueueAluI2fBrhNjmp/chisel.md#L533-L595,L902-L927; IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L745-L764,L917,L1113
    basis: inferred
    next_action: 确认 deqDelay 为无 ready 的 Valid 输出；当前顶层未导出 deq ready。

  - id: FC-VALIDCNT
    statement: >-
      每拍 io_validCntDeqVec_0 与 io_validCntDeqVec_1 分别等于：有效且满足对应 deq
      FuType 过滤的 entry 数，减去其中 valid&issued&可接受项数的饱和值（上限 3），再减去
      当拍该端口 finalResp（0/1）；空队列或无可接受 entry 时结果为 0。
    precondition: 覆盖空队列、单 entry、多 entry、已发射、不同 FuType 组合与同拍发射。
    observation: 每拍 io_validCntDeqVec_0/1 与独立模型计数及实际 deq 行为。
    timing: 组合输出随 entry 状态变化；在每拍采样核对。
    source: IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L1891-L1966; IssueQueueAluI2fBrhNjmp/chisel.md#L1003-L1043
    basis: inferred
    next_action: 确认 EnableDispatchIQBalanceOpt 在本次配置中生效，并核对 validCntDeqVec 的消费者定义。

  - id: FC-FLUSH
    statement: >-
      io_flush_valid=1 时，满足本模块 ROB 指针比较条件的在途 entry 被冲刷，不再参与
      发射或产生后续有效输出；不满足比较条件的 entry 保留；同拍 enq 被抑制。level
      与非 level 冲刷按 RTL needFlush 语义处理。
    precondition: 队列中存在不同 robIdx/flag/isFormer 的在途 entry，分别施加 level=1 与
      level=0 的 flush。
    observation: flush 后 io_deqDelay_*_valid/payload、io_validCntDeqVec_*；保留项仍可发射。
    timing: flush 在组合 canIssue 中即时屏蔽，并在上升沿清除状态。
    source: IssueQueueAluI2fBrhNjmp/rtl/OthersEntry_32.sv#L399-L411; IssueQueueAluI2fBrhNjmp/rtl/OthersEntry_38.sv#L351-L363; IssueQueueAluI2fBrhNjmp/chisel.md#L312
    basis: open
    next_action: 缺少独立 Redirect/needFlush 协议；需设计负责人确认 level/flag/value/isFormer 的比较规则与同拍优先级。

  - id: FC-CANCEL-LOAD
    statement: >-
      当某源操作的 srcLoadDependency_k[1] 与对应 io_ldCancel_k_ld2Cancel 命中时，该源
      的相关 entry 被标记为 cancel，不再满足发射条件且其源状态被清除为未就绪；取消解除
      后需等待新的有效唤醒才能重新就绪。
    precondition: 入队 entry 的 srcLoadDependency 含被选中的 ld2Cancel 依赖，先就绪后施加取消。
    observation: 取消拍的 deqDelay_*_valid 被抑制；后续输入匹配 wakeup 后重新发射。
    timing: 取消为组合屏蔽并影响源状态更新；结果在下一拍可见。
    source: IssueQueueAluI2fBrhNjmp/rtl/OthersEntry_32.sv#L423-L443,L757-L761; IssueQueueAluI2fBrhNjmp/rtl/OthersEntry_38.sv#L420-L425,L737-L739
    basis: inferred
    next_action: 确认 LoadCancel 与 srcLoadDependency 的编码/时效合同。

  - id: FC-CANCEL-OG0
    statement: >-
      complex entry 的同拍 IQ wakeup 若对应 io_og0Cancel_* 且 wakeup is0Lat，则该
      wakeup 对相应源操作数被视为已取消，不得仅凭该 wakeup bypass 发射该 entry。
    precondition: 构造 complex entry 源 busy，并同时给出 is0Lat=1 的匹配 wakeup 与对应 og0Cancel。
    observation: 取消拍无该 entry 的 deqDelay 有效输出；未取消对照可发射。
    timing: 同拍组合组合；下一状态按取消后的 wakeup 处理。
    source: IssueQueueAluI2fBrhNjmp/rtl/OthersEntry_38.sv#L655-L726,L765-L769
    basis: inferred
    next_action: 确认 og0Cancel 与 wakeup is0Lat 的消费者合同。

  - id: FC-RESP-OG0-OG1
    statement: >-
      io_og0Resp_i_failed=1 将对应端口已发射 entry 的 issued 状态清除以允许重发，并参与
      busy table 清除；io_og1Resp_i_finalSuccess=1 在没有 load cancel 时使对应已发射 entry
      失效；finalSuccess=0 不使 entry 失效。
    precondition: 先发射 entry，再分别驱动 failed/finalSuccess=1 与 0；区分 deq0/deq1 响应端口。
    observation: 响应后该 entry 是否可再次发射或从队列消失；io_validCntDeqVec_* 与 busy table。
    timing: 响应在上升沿更新 entry 状态，下一拍生效。
    source: IssueQueueAluI2fBrhNjmp/rtl/OthersEntry_32.sv#L456-L459,L1128-L1131; IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L1360-L1384
    basis: inferred
    next_action: 确认 og0/og1 响应是否必须与对应 deq 端口一一对应；当前端口共享响应通道。

  - id: FC-WAKEUP-SRC
    statement: >-
      源操作数 busy（srcState=0）的 integer 源（srcType[0]=1）在收到匹配 pdest 的有效
      wakeup 后变为 ready 并在下一拍可发射。WB 唤醒以 io_wakeupFromWB_1_valid=1 且
      rfWen=1 为有效；IQ/IQDelayed 唤醒当前无独立 valid 端口，以 rfWen=1 为有效限定。
      不匹配 pdest、rfWen=0 或非 integer srcType 的输入不得将源置 ready。
    precondition: 入队带 busy 源的 entry，pdest 与 wakeup 输入可区分配对/不配对。
    observation: wakeup 前后 io_validCntDeqVec_* 与 deqDelay_*_valid；最终发射时机。
    timing: 唤醒在上升沿更新 srcState，下一拍 canIssue 反映。
    source: IssueQueueAluI2fBrhNjmp/rtl/OthersEntry_32.sv#L508-L618,L757-L761,L1080-L1130; IssueQueueAluI2fBrhNjmp/chisel.md#L382-L400
    basis: inferred
    next_action: 确认 wakeupFromIQ 无 valid 端口的设计约定及 WB/IQ 延迟源的映射。

  - id: FC-BUSYTABLE
    statement: >-
      外部 io_wbBusyTableRead_0_fpWbBusyTable 仅 bit3 有效：bit3=1 时屏蔽 fuType[3]
      即 i2f entry 的 deq0 发射，bit[2:0] 在 FuBusyTableRead_21 中不参与 mask。
      内部 FuBusyTableWrite_18 在每次 deq0 发射后更新 4bit 状态；Read_18 在状态
      bit0=1 时屏蔽 alu（fuType[6]），bit3=1 时屏蔽 i2f（fuType[3]）。
      io_wbBusyTableWrite_0_fpWbBusyTable 由 FuBusyTableWrite_21 生成：deq0 发射
      i2f 且 fpWen=1 后置 bit2 并按拍右移；og0Resp failed 且 fuType[3]=1 时按 RTL
      规则清除。写侧 bit2 与外部读侧 bit3 的位对应关系需进一步核对。
    precondition: 分别将外部 busy read 的 bit3 置位/清零，并发起 alu 与 i2f 的 deq0 发射；
      对内部 fuBusyTable 状态的影响通过 canIssue/deq0 行为逐拍观察。
    observation: busy mask 期间 deq0_valid 被抑制的 FuType；io_wbBusyTableWrite_0_fpWbBusyTable
      每拍值及其在发射/失败响应后的变化。
    timing: read mask 当拍组合生效；write 为寄存状态，下一拍可见。
    source: IssueQueueAluI2fBrhNjmp/rtl/FuBusyTableRead_21.sv#L25-L46; IssueQueueAluI2fBrhNjmp/rtl/FuBusyTableWrite_21.sv#L56-L88; IssueQueueAluI2fBrhNjmp/rtl/FuBusyTableRead_18.sv#L25-L65; IssueQueueAluI2fBrhNjmp/rtl/FuBusyTableWrite_18.sv#L56-L88; IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L698-L700,L1710-L1771
    basis: inferred
    next_action: 与设计负责人确认 external fpWbBusyTable 仅 bit3 的合同，以及写侧 bit2/读侧 bit3 和 Write_18/Read_18 位映射是否预期；保留为静态候选待后续验证。

  - id: FC-BUSYTABLE-I2F
    statement: >-
      io_busyTableI2F 为 3 位写回忙状态滑窗：deq0 在某一拍发射带 fpWen 的 entry 时，
      下一拍在最高位见到置位并按拍向低位移动，3 拍后移出；无 fpWen 发射时移入 0。
    precondition: 复位清零；先构造 deq0 发射 fpWen=1 的 i2f，再观察完整 3 拍窗口。
    observation: 连续采样 io_busyTableI2F[2:0] 与 deq0 的 fpWen 发射。
    timing: 发射边沿后的第一个周期 bit2 置位，随后逐拍移位。
    source: IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L1131-L1140,L1886
    basis: inferred
    next_action: 确认 busyTableI2F 的位移方向和消费方年龄要求。

  - id: FC-OUT-PAYLOAD
    statement: >-
      每次 io_deqDelay_*_valid=1 时，输出负载必须对应本次被选中 entry 的身份与字段：
      robIdx、chanelIdx、fuType、dataSources、loadDependency，deq0 的
      rfWen/fpWen/pdest/rfBankRen，deq1 的 ftqIdx/ftqOffset；io_deqOg1Payload_* 在
      同一有效窗口反映相应 entry 的 OG1 payload（宽度按实际端口）。
    precondition: 入队 payload 各字段取互不相同且可区分的合法值，并按序发射。
    observation: 在 deqDelay valid 拍采样全部输出字段，与独立保存的入队 payload 比较。
    timing: deqDelay 与 deqOg1Payload 在发射选择后的有效拍对齐。
    source: IssueQueueAluI2fBrhNjmp/chisel.md#L853-L891; IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L1038-L1096,L1967-L2018; IssueQueueAluI2fBrhNjmp/rtl/EntriesAluI2fBrhNjmp.sv#L13546-L14346
    basis: inferred
    next_action: 确认 deqOg1Payload_1_imm 仅需低 20 位及各 dataSources/exuSources 派生规则。

  - id: FC-WAKEUP-TO-IQ
    statement: >-
      deq0 每次有效发射（finalResp0）都向 MultiWakeupQueue 入队；总线 valid 不按
      rfWen 门控，rfWen/fpWen 仅作为写使能载荷随副本传播，因此 rfWen=0 时不得形成
      rfWen=1 的写唤醒。当前 RTL 连线给 alu 赋 lat=0/is0Lat=1，给 i2f 赋
      lat=3/is0Lat=0，随后 io_wakeupToIQ_0 按 MultiWakeupQueue 管线输出相应的
      pdest/rfWen/loadDependency/rcDest 与 *Copy* 字段。被 redirect flush、
      ldCancel 命中或 io_og0Resp_0_failed（Flush.og0Fail）取消的唤醒不得在后续周期输出。
    precondition: 入队 rfWen=1 的 alu 与 i2f 各一条（可区分 robIdx/pdest），设置
      replaceRCIdx_0；另设 rfWen=0 对照，并覆盖 flush/ldCancel/og0Resp_0_failed 取消。
    observation: deq0 发射时刻与后续每拍 io_wakeupToIQ_0_valid、pdest/rfWen/rcDest、
      *Copy* 字段；取消输入与唤醒窗口的关系。
    timing: alu 走 lat=0 管线，i2f 走 lat=3 管线；输出最后经 lastConnect 寄存，以真实
      valid 拍核对。
    source: IssueQueueAluI2fBrhNjmp/chisel.md#L126-L180,L760-L851,L969-L1001; IssueQueueAluI2fBrhNjmp/rtl/MultiWakeupQueue_2.sv#L172-L205,L316-L362; IssueQueueAluI2fBrhNjmp/rtl/IssueQueueAluI2fBrhNjmp.sv#L1772-L1838
    basis: inferred
    next_action: 仍缺独立 wakeUpFuLatencyMap/copyNum/flush 合同，需设计负责人确认；动态验证先按当前 RTL 的 lat0/lat3 连线核对。

  - id: FC-ENQ-TRANSITION
    statement: >-
      当 enq 入口槽需要腾挪或队列占用增长时，entry 在 enq/simple/complex 池之间迁移
      不改变其身份、payload、source 状态与相对年龄；连续超过 2 笔入队不会丢失或重复。
    precondition: 连续多拍在 ready 允许时入队，构造 enq 槽满、simple 池填充与迁移。
    observation: 所有被接受 robIdx/payload 最终均按年龄顺序发射；validCnt 一致。
    timing: 迁移在时钟边沿完成，不影响下一拍可发射判定。
    source: IssueQueueAluI2fBrhNjmp/rtl/EntriesAluI2fBrhNjmp.sv#L2147-L2316,L14401-L14410; IssueQueueAluI2fBrhNjmp/chisel.md#L311-L415
    basis: inferred
    next_action: 确认 enq/simple/complex 池的容量与迁移策略合同。
checkpoints:
  - id: CK-RESET
    requirement: FC-RESET
    stimulus: >-
      在复位有效时采样输出，释放复位后保持 enq/flush/wakeup/cancel 输入空闲至少 3 拍，
      再施加一次合法入队以确认队列可恢复工作。
    observation: >-
      每拍采样 io_enq_0_ready、io_deqDelay_0/1_valid 与 payload、io_validCntDeqVec_0/1、
      io_busyTableI2F、io_wbBusyTableWrite_0_fpWbBusyTable。
    comparison: >-
      独立期望模型：复位后首个采样拍 enq_ready=0，随后空队列 enq_ready=1；validCnt=0，
      busyTableI2F=0，wbBusyTableWrite=0，无真实 entry 时不应出现可对应到入队身份的
      deqDelay 有效事务。若 deqDelay_valid 在空队列复位首拍出现，记录为复位契约缺口。
    completion: >-
      覆盖复位噪声、复位保持、复位释放后空跑与一次恢复入队；所有采样来自真实 DUT。
  - id: CK-ENQ-ACCEPT
    requirement: FC-ENQ-ACCEPT
    stimulus: >-
      在 flush=0、enq_0_ready=1 时，分别为 io_enq_0 和 io_enq_1 提供一条 srcState=1、
      FuType 合法的可区分事务，robIdx/chanelIdx/pdest/imm/ftqPtr 等字段取互异值。
    observation: >-
      接受后每拍的 io_validCntDeqVec_*；在 deqDelay_*_valid=1 的拍采样 fuType、
      robIdx、chanelIdx、dataSources、loadDependency、pdest、rfWen/fpWen、ftqIdx/ftqOffset
      及 deqOg1Payload 对应字段。
    comparison: >-
      以独立输入历史为预期：每个被接受事务必须在对应端口恰好出现一次，导出字段与输入
      保存值逐项一致（20bit imm 端口比较低 20 位，32bit imm 端口比较全 32 位）。
    completion: >-
      两路入队各至少一次且全部身份结清；不得有未偿还的被接受事务。
  - id: CK-ENQ-SHARED-READY
    requirement: FC-ENQ-SHARED-READY
    stimulus: >-
      分别驱动 io_enq_0_valid=1、io_enq_1_valid=1 的单独请求，以及两者同时为 1 的请求；
      覆盖 io_enq_0_ready=1 与 io_enq_0_ready=0 两种状态。
    observation: >-
      io_enq_0_ready 与两路 payload 是否在后续 deqDelay 出现；记录被接受事务身份集合。
    comparison: >-
      独立期望：仅当共享 ready=1 且 flush=0 时接受 valid=1 的端口；ready 高时两路可
      同拍同时接受，ready 低时两路都不得接受。比较接受集合与后续发射身份集合。
    completion: >-
      覆盖单端口、双端口同拍、ready=0 拒绝；两路均结清或与预期一致。
  - id: CK-ENQ-BACKPRESSURE
    requirement: FC-ENQ-BACKPRESSURE
    stimulus: >-
      先以 srcState=0 或 busyTable mask 阻止发射，连续提供合法 enq 直至 io_enq_0_ready
      变低；保持 valid 并继续驱动，随后解除阻塞并观察 ready 恢复与接受。
    observation: >-
      每拍 io_enq_0_ready；在 ready 高拍被接受集合；后续全部 deqDelay 身份及出现次数；
      io_validCntDeqVec_* 在阻塞与恢复阶段的变化。
    comparison: >-
      独立参考队列/容量模型：ready=0 期间不得新增接受；valid 保持时在 ready 恢复后的首个
      接受拍恰好接受一次；不丢失、不重复。比较模型中的 accepted 集合与 DUT 发射集合。
    completion: >-
      观察到 ready 下降与恢复、至少一次拒绝与阻塞解除后的恢复发射。
  - id: CK-ENQ-FLUSH-GATE
    requirement: FC-ENQ-FLUSH-GATE
    stimulus: >-
      在 enq_0_ready=1 时令 io_flush_valid=1 并同时驱动 enq_0_valid=1（含合法 payload），
      随后拉低 flush 并检查该事务是否在 deq 出现；另跑 flush=0 的成对对照。
    observation: >-
      后续 io_deqDelay_*_valid/payload；io_validCntDeqVec_* 的变化；flush 当拍的 ready。
    comparison: >-
      独立期望：flush 当拍的 enq 不进入队列，其身份不得在后续 deq 出现；对照请求在
      flush=0 时应正常发射。比较接受集合与 enq 有效条件。
    completion: >-
      flush 抑制与 flush=0 对照两侧均执行并比较。
  - id: CK-ENQ-TRANSITION
    requirement: FC-ENQ-TRANSITION
    stimulus: >-
      在 ready 允许时连续入队超过 2 笔（例如 8 笔）带唯一 robIdx 的合法事务，覆盖不同
      FuType 与 srcState 组合，使 enq/simple/复杂池发生占用与迁移；随后释放发射条件。
    observation: >-
      所有 deqDelay_*_valid 的 robIdx 顺序与出现次数；io_validCntDeqVec_*；最终队列是否
      清空。
    comparison: >-
      独立队列模型按入队顺序与端口过滤预测每条事务的发射端口与顺序；核对全部 accepted
      身份集合与 issued 集合一一对应且无重复。
    completion: >-
      连续入队超过入口槽容量且全部事务在有限拍内完成或按模型仍待发出并保持可解释。
  - id: CK-ISSUE-CANISSUE
    requirement: FC-ISSUE-CANISSUE
    stimulus: >-
      入队 srcState=0 的 entry 并保持无 wakeup，观察若干拍无发射；随后发送匹配 wakeup
      使其就绪并观察发射；再分别构造 busyTable mask、flush 与已 issued 状态对照。
    observation: >-
      io_deqDelay_0/1_valid 与 payload；io_validCntDeqVec_*；发射发生拍与 wakeup/状态
      变化拍的关系。
    comparison: >-
      独立 eligibility 模型：仅当 valid、未 flush、未 issued、源 ready（或 complex
      同拍 wakeup bypass）且未被 busy mask 时可发射；比较预测可发射拍集合与实测 valid。
    completion: >-
      覆盖阻塞（busy）、唤醒后发射、busy mask 阻塞、flush/isssued 阻塞对照。
  - id: CK-ISSUE-FUTYPE-SPLIT
    requirement: FC-ISSUE-FUTYPE-SPLIT
    stimulus: >-
      分别入队 FuType 为 alu(bit6)、i2f(bit3)、brh(bit2)、njmp(bit0) 的四条 srcState=1
      事务，使用可区分 robIdx/chanelIdx，随后观察两个 deq 端口的发射。
    observation: >-
      io_deqDelay_0_bits_fuType、io_deqDelay_1_bits_fuType 与对应 robIdx/chanelIdx；
      io_deqDelay_0/1_valid。
    comparison: >-
      独立分流规则：alu/i2f 只能出现在 deq0，brh/njmp 只能出现在 deq1；每条事务在正确
      端口恰好出现一次，错误端口不得出现该身份。
    completion: >-
      四种 FuType 全部被接受并结清，两个端口各有覆盖。
  - id: CK-ISSUE-PRIORITY-AGE
    requirement: FC-ISSUE-PRIORITY-AGE
    stimulus: >-
      先阻塞发射，按已知顺序入队多个可区分事务以形成 complex、simple 与 enq 池里的多层
      候选（同池至少两条）；随后释放阻塞，观察连续/同拍 deq 选择顺序。另跑单端口候选对照。
    observation: >-
      每次 io_deqDelay_*_valid 的 robIdx/chanelIdx 与端口；在双发射拍分别记录两个端口
      选择结果。
    comparison: >-
      独立优先级模型：每个端口先检查 complex oldest、再 simple oldest、再 enq oldest；
      与实测选择身份逐拍比较。同时核对同拍单条目最多被选择一次。
    completion: >-
      覆盖每池内 oldest、跨池优先级和双端口独立选择；全部候选按模型顺序结清。
  - id: CK-ISSUE-ONCE
    requirement: FC-ISSUE-ONCE
    stimulus: >-
      入队一条可发射事务，记录其首次 deq；保持 og1Resp_finalSuccess=0，观察若干拍不得
      重复发射；再给 og1Resp finalSuccess=1 观察其失效；另起一条事务给 og0Resp failed=1
      观察允许重发。
    observation: >-
      同一 robIdx 的 deqDelay_*_valid 次数与时序、io_validCntDeqVec_*、后续是否重发。
    comparison: >-
      独立生命周期模型：首次发射后 issued=1；finalSuccess=0 保持 issued；finalSuccess=1
      清 valid；failed=1 清 issued 允许重发。比较实测发射次数与模型。
    completion: >-
      覆盖一次发射、成功完成、失败重发三条路径并结清。
  - id: CK-ISSUE-DUAL
    requirement: FC-ISSUE-DUAL
    stimulus: >-
      入队一条 alu/i2f 与一条 brh/njmp（均 srcState=1），观察同一拍两个 deqDelay 输出；
      再跑仅 alu 或仅 brh 的单侧对照。
    observation: >-
      同拍 io_deqDelay_0_valid、io_deqDelay_1_valid 与各自 payload 身份。
    comparison: >-
      独立期望：两侧均有 eligible 时同一有效拍两端口均为 1 且身份分别为对应事务；只有
      一侧有候选时仅该侧 valid=1。
    completion: >-
      双发射拍与两侧单发射对照均被观察到。
  - id: CK-VALIDCNT
    requirement: FC-VALIDCNT
    stimulus: >-
      运行空队列、单条 alu、单条 i2f、单条 brh、单条 njmp、多类型混合、已发射未完成及
      同拍发射等状态，每拍同时采样 io_validCntDeqVec_0/1。
    observation: >-
      每拍 io_validCntDeqVec_0/1 与独立维护的 valid/issued/FuType/finalResp 状态。
    comparison: >-
      独立计数模型：validCnt_d = count(valid & deqCanAccept_d) -
      min(count(valid & issued & deqCanAccept_d), 3) - finalResp_d；逐拍与实测 5bit 值比较。
    completion: >-
      覆盖空、非空、各 FuType 过滤、已发射与同拍发射状态；至少一次非零与一次归零。
  - id: CK-FLUSH
    requirement: FC-FLUSH
    stimulus: >-
      入队若干 robIdx 不同（含 isFormer 与 flag 变化）的在途事务；在发射前分别施加
      io_flush_valid=1 的 level=1 与 level=0 序列，覆盖同 robIdx 与不同 robIdx；之后检查
      保留项发射与冲刷项消失。
    observation: >-
      flush 后各拍 io_deqDelay_*_valid 与 payload 身份、io_validCntDeqVec_*；被保留项是否
      按预期继续发射。
    comparison: >-
      按独立 Redirect/needFlush 语义模型计算每条事务是否应被冲刷并与后续发射集合比较；
      因该语义仍为 open，结果同时记录为待确认依据。
    completion: >-
      level=1 与 level=0 均执行；冲刷项与保留项两侧均被观察。
  - id: CK-CANCEL-LOAD
    requirement: FC-CANCEL-LOAD
    stimulus: >-
      入队一条 srcLoadDependency 的某条依赖位 [1]=1 的事务并使其 srcState=1；在待发射
      拍施加匹配 io_ldCancel_k_ld2Cancel=1，再撤销取消并发送匹配 wakeup。
    observation: >-
      取消拍的 io_deqDelay_*_valid、后续取消源是否被清除、重新 wakeup 后是否可发射。
    comparison: >-
      独立模型：被 ldCancel 命中的 entry 在该拍不得发射且源置未就绪，取消解除后必须
      等待新 wakeup；与实测 valid/发射拍比较。
    completion: >-
      覆盖未取消可发射、取消抑制与取消后重新唤醒发射。
  - id: CK-CANCEL-OG0
    requirement: FC-CANCEL-OG0
    stimulus: >-
      入队 complex 池事务且至少一源 busy；同拍给出匹配的 IQ wakeup（is0Lat=1、
      rfWen=1）与对应 io_og0Cancel 位；再跑无 og0Cancel 的成对对照。
    observation: >-
      取消拍与下一拍的 io_deqDelay_*_valid 及 payload；对照事务是否正常发射。
    comparison: >-
      独立模型：og0Cancel 命中且 wakeup is0Lat 时该 wakeup 不生效、不得仅凭 bypass 发射；
      无 cancel 的对照应发射。比较两种情形下的发射拍。
    completion: >-
      取消与对照两侧均执行。
  - id: CK-RESP-OG0-OG1
    requirement: FC-RESP-OG0-OG1
    stimulus: >-
      入队可发射事务，先观察一次发射；分别驱动 io_og0Resp_i_failed=1、io_og1Resp_i
      _finalSuccess=0/1 与不同 deq 端口组合，观察重发与失效。
    observation: >-
      响应后若干拍同一身份是否再次 deq、io_validCntDeqVec_* 与 busy table 输出。
    comparison: >-
      独立响应生命周期模型：failed 清 issued 允许重发；finalSuccess=1（无 load cancel）
      清 valid，之后不再发射；finalSuccess=0 不清 valid/issued。比较事件序列。
    completion: >-
      覆盖 failed 重发、finalSuccess=1 完成与 finalSuccess=0 保持。
  - id: CK-WAKEUP-SRC
    requirement: FC-WAKEUP-SRC
    stimulus: >-
      入队 srcState=0、srcType=1 的 entry；先送 pdest 不匹配或 rfWen=0 的 wakeup，
      观察不得发射；再送匹配 IQ wakeup（rfWen=1）观察发射；另跑 WB valid=0/1 与
      srcType 非整数对照。
    observation: >-
      wakeup 前后 io_validCntDeqVec_* 与 deqDelay_*_valid；最终发射时刻。
    comparison: >-
      独立源状态模型：只有匹配 pdest、rfWen=1 且 srcType 为 integer 的 WB(valid=1)/
      IQ wakeup 将源置 ready；不匹配输入保持 busy。逐拍比较可发射性与发射时刻。
    completion: >-
      覆盖未匹配/无效 wakeup 不触发、IQ 与 WB 有效 wakeup 触发、非整数源对照。
  - id: CK-BUSYTABLE
    requirement: FC-BUSYTABLE
    stimulus: >-
      入队可发射的 alu 与 i2f 事务；将外部 io_wbBusyTableRead_0_fpWbBusyTable 的 bit3
      置位/清零（并分别抄 bit0/bit2 对照），观察 deq0 是否被 mask；再观察 deq0 发射后
      io_wbBusyTableWrite_0_fpWbBusyTable 及 og0Resp failed 对忙表的清除，同时记录内部
      busy table 导致的 canIssue 屏蔽。
    observation: >-
      deq0_valid 被 mask 的 FuType 与拍数、发射时刻；
      io_wbBusyTableWrite_0_fpWbBusyTable 每拍值；不同位设置对 alu/i2f 的屏蔽效果。
    comparison: >-
      独立 busy 规则（按当前 RTL 接线）：外部 read 仅 bit3 屏蔽 i2f，bit[2:0] 不屏蔽；
      write 在 fpWen 的 i2f 发射时置 bit2 并按拍右移，og0 failed 时按 RTL 清除；内部
      Write_18/Read_18 的 bit0->alu、bit3->i2f 映射单独记录。比较 deq0_valid 序列与
      write 状态序列，并登记写 bit2/读 bit3 的潜在不匹配。
    completion: >-
      alu/i2f 外部 mask、内部 mask 观察、发射写表与 failed 清除路径均覆盖。
  - id: CK-BUSYTABLE-I2F
    requirement: FC-BUSYTABLE-I2F
    stimulus: >-
      复位后让 deq0 发射一条 fpWen=1 的 i2f 事务（并确保之前 busyTableI2F=0），随后连续
      采样至少 5 个空闲拍的 io_busyTableI2F；再跑 fpWen=0 的对照事务。
    observation: >-
      连续采样 io_busyTableI2F[2:0] 与 deq0 的发射/ fpWen 时刻。
    comparison: >-
      独立 3bit 移位模型：fpWen 发射后依次期望 3'b100、3'b010、3'b001、3'b000；
      fpWen=0 时不置位。逐拍比较输出与模型。
    completion: >-
      覆盖完整 3 拍窗口与清零恢复，fpWen=0 对照也执行。
  - id: CK-OUT-PAYLOAD
    requirement: FC-OUT-PAYLOAD
    stimulus: >-
      入队 2 条以上字段互异的合法事务（覆盖 deq0 的 alu/i2f 与 deq1 的 brh/njmp），
      在 deqDelay 有效拍同时读取全部输出字段与 deqOg1Payload。
    observation: >-
      io_deqDelay_0/1_bits_* 全部可导出字段与 io_deqOg1Payload_0/1_* 字段；有效拍与 payload
      的对应关系。
    comparison: >-
      与独立入队历史按身份和字段逐项比较；对 deqOg1Payload_1_imm 只比较导出低 20 位并
      记录高位未观察；dataSources/exuSources 按已确认编码规则比较。
    completion: >-
      每个有效拍负载均与某条独立入队记录结清，无多对一或空载荷有效输出。
  - id: CK-WAKEUP-TO-IQ
    requirement: FC-WAKEUP-TO-IQ
    stimulus: >-
      入队 rfWen=1、pdest 唯一且 robIdx 可区分的 alu 与 i2f 事务，设置 replaceRCIdx_0；
      观察 deq0 发射后的 io_wakeupToIQ_0_valid 及字段序列；另跑 rfWen=0 对照，并覆盖
      flush、ldCancel 与 og0Resp_0_failed 在唤醒窗口内取消的对照。
    observation: >-
      发射时刻与后续每拍 io_wakeupToIQ_0_valid、pdest/rfWen/rcDest、pdestCopy*、
      rfWenCopy*、loadDependency* 字段；取消输入与 valid 拍的关系。
    comparison: >-
      独立唤醒模型按当前 RTL 连线：alu lat=0/is0Lat=1，i2f lat=3/is0Lat=0，并经
      MultiWakeupQueue lastConnect 输出；被 flush/ldCancel/og0Fail 命中的唤醒不得输出。
      比较 valid 拍与字段；仍缺独立 latency/copyNum 合同时将延迟部分保留 inferred。
    completion: >-
      rfWen=1 的 alu/i2f 各至少一条、rfWen=0 对照一条，以及 flush/ldCancel/og0Fail
      取消对照覆盖；记录未确认的独立合同缺口。
```

## 7. 接口与观察精度核对

| id | 字段/行为 | 内部语义宽度 | 当前导出端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-ENQ1-READY | enq 端口 1 的 ready | 内部 `enq.ready` 与 `enqReady_last_REG` | 仅 `io_enq_0_ready` | 上游需要知道端口 1 是否被接受 | 共享 ready 为候选；端口 1 独立 ready 不可观察 | 父级连接/接口合同确认共享或补齐导出 | 上层/设计 | 无法独立断言端口 1 ready 时序 |
| OBS-WAKEUP-IQ-VALID | IQ 唤醒有效位 | Chisel `ValidIO` | 无 `io_wakeupFromIQ_*_valid`；以 `rfWen` 限定 | 上游需要表达 valid | 观察缺口，当前按 `rfWen` 作为有效条件 | 生产者合同确认或补齐 valid 端口 | 上层/设计 | valid 语义不可与 rfWen 分离验证 |
| OBS-WAKEUP-WB0 | WB 唤醒槽 0 | 配置中的 wakeupFromWB[0] | 只有 `io_wakeupFromWB_1_*` | 配置映射需要 | 当前配置未见槽 0，按未实例化/常量零记录 | 提供 exuBlockParams 映射 | 上层/设计 | 不能证明槽 0 行为 |
| OBS-DEQ-RDY | deq 下游 ready | Chisel DecoupledIO | 无 `io_deqDelay_*_ready`；RTL 恒 ready | 下游背压 | RTL 把 ready 恒置 1，无端口可驱动背压 | 确认下游始终接收或补齐 ready | 上层/设计 | 无法验证发射背压 |
| OBS-OG1-IMM1 | deq1 OG1 imm | 内部 32bit（entry 保存 32bit） | `io_deqOg1Payload_1_imm[19:0]` | BRH/NJMP 的 20bit 立即数 | 需确认高位是否被消费者使用 | 提供 BRH/NJMP imm 消费者精度合同 | 上层/设计 | 不能证明 imm[31:20] 在 deq1 路径正确 |
| OBS-DEQDLY-RESET | deqDelay valid 复位 | 1bit 寄存器 | `io_deqDelay_*_valid` | 复位后无伪发射 | RTL 未在 reset 分支复位 deqDelay | 设计确认或由动态复位用例证明初始化后行为 | 设计 | 复位首拍 valid 可能依赖仿真器初值 |
| OBS-OG1CANCEL | og1Cancel | Chisel IO 项 | 顶层未见 `io_og1Cancel_*` | 上层取消 | 本配置未导出；按无此输入处理 | 配置/父级确认是否排除 | 上层/设计 | 无法驱动 og1 取消 |
| OBS-DATA-SRC | dataSources/exuSources | 4bit 编码 | deqDelay bits 可见 | 下游选择数据来源 | 可从输出观察，但需独立编码表确认 | FuType/DataSource 编码合同 | 上层/设计 | 错误编码无法仅靠数值猜出语义 |
| OBS-WAKEUP-EXU-I2F-F2I | wakeupFromExu/I2F/F2I 与 busyTableF2I | Chisel 可选端口 | 顶层未导出 | 交叉唤醒路径 | 当前配置未实例化这些可选端口 | 提供 exuBlockParams 的 needWakeup*/needDataFrom* 配置 | 上层/设计 | 不能证明这些可选唤醒路径 |
| OBS-BUSY-WRITE-READ | fpWbBusyTable 写/读位映射 | Write_21 置 bit2，Read_21 查 bit3 | `io_wbBusyTableWrite/Read_0_fpWbBusyTable[3:0]` | 父级把 write 接给其他 IQ 的 read | 写 bit2 与读 bit3 不直接对应，存在候选疑点 | 确认父级连线与位定义，做动态对照 | 设计/上层 | 若父级直连则 i2f 忙状态可能不被屏蔽 |
| OBS-BUSY-INTERNAL | 内部 FuBusyTable 18 读写 | Write_18 对 i2f 置 bit2，Read_18 查 bit0(alu)/bit3(i2f) | 无直接导出，仅经 canIssue 间接观察 | 内部 issue 互锁 | 疑似位映射不匹配，尚无独立合同 | 设计确认 fuLatencyMap 及位映射 | 设计 | 不能判定内部互锁是否正确 |

## 8. 规格复核记录（2026-12-27）

复核范围：`IssueQueueAluI2fBrhNjmp/chisel.md`、7 个盘点源文件的逐行映射，以及设计规格中的
6 个 FG、21 条 FC、21 个 CK 与真实顶层端口/子模块连接的对应关系。

核对与修正：

1. 将 `FuType` 合法域明确为 32bit one-hot 且仅允许 bit6(alu)/bit3(i2f)/bit2(brh)/bit0(njmp)，
   同步更新 `FC-ENQ-ACCEPT` 与 `FC-ISSUE-FUTYPE-SPLIT` 的前提。
2. 核对顶层 busy table 实例后修正 `FC-BUSYTABLE` / `CK-BUSYTABLE`：外部
   `io_wbBusyTableRead_0_fpWbBusyTable` 仅 bit3 经 `FuBusyTableRead_21` 屏蔽 i2f；内部
   `FuBusyTableWrite_18`/`Read_18` 的 bit 映射与外部 write 的 bit2 行为不一致，登记为
   观察/静态候选，待动态验证与设计确认。
3. 核对 `MultiWakeupQueue_2` 顶层连线后补全 `FC-WAKEUP-TO-IQ` / `CK-WAKEUP-TO-IQ`：
   alu 为 lat=0/is0Lat=1，i2f 为 lat=3/is0Lat=0；并纳入 flush、ldCancel 与
   og0Resp_0_failed 对队列内唤醒的取消。
4. 登记 `wakeupFromExu/I2F/F2I`、`busyTableF2I` 可选端口未在本次顶层出现，以及
   `enq_1_ready`、IQ wakeup valid、deq ready、og1Cancel、deq1 imm 20bit 等观察缺口。

待确认：独立接口协议仍未提供，因此所有 FC 保持 `inferred`（FC-FLUSH 为 `open`）；busy
table 位映射、wakeup latency/copyNum 与 flush/needFlush 精确语义需设计负责人确认。
