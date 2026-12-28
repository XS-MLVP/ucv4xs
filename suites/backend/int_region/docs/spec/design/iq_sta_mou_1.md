
# IssueQueueStaMou_1 设计规格

## 本次对象与版本

- DUT：`IssueQueueStaMou_1`，顶层模块为 `IssueQueueStaMou_1`，无显式模块参数；直接输入来自 `IssueQueueStaMou_1/rtl/IssueQueueStaMou_1.sv` 及其子模块闭包。
- 任务基线：`public-9b0eeb0a5 DefaultConfig`，配置来源为启动时提供的 `IssueQueueStaMou_1/README.md`。
- 输入盘点：`ut_project/results/input_inventory.json` 登记 7 份资料和 10 个 RTL 文件；文档模式为 `provided`。
- 资料冲突：启动时提供的 `IssueQueueStaMou_1/design.md` 同时保留 2026-11-16 的切分记录 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC` 和“接口、合法域与独立行为合同待评审”的说明。它与当前任务基线和已有 RTL 不能直接合并成已确认合同；在取得与 `public-9b0eeb0a5` 一致的独立资料前，不把旧绑定或 RTL 推导当作 `confirmed` 要求。

## 工程入口

验证工程位于 `ut_project/`。设计规格沿用 `ut_project/docs/spec/design/IssueQueueStaMou_1.md`，验证规格沿用 `ut_project/docs/spec/verification/IssueQueueStaMou_1.md`，环境入口为 `ut_project/env/__init__.py`，测试入口为 `ut_project/tests`，运行记录保存在 `ut_project/results`。构建与运行分别使用工作流登记的真实 DUT 构建和测试工具，不另建并行工程。

## 责任边界

本 DUT 是 IssueQueue 中的 Stationary/Move（`StaMou`）发射队列切分。预期本层负责接收两个入队通道、在复位与 flush 条件下维护有效条目、根据源操作数就绪/唤醒及发射许可选择可发射条目、处理发射响应失败或最终成功、并把选中条目的发射载荷送到消费者。该职责概括来自对象名称、生成 RTL 结构和输入资料中的切分身份，当前仅为 `inferred`，仍需与当前基线的独立微架构合同核对。

上游负责提供合法编码、互斥与许可条件，并对其没有能力保证的字段或发射结果承担相应责任；下游负责消费发射载荷并返回响应。跨两个 IssueQueue 切分、ROB 顺序恢复、父级唤醒网络的全局一致性及后端流水级功能不由本 DUT 单独证明。上述划分是后续需求分析的起点，不表示已经确认端口级完整合同。

## 主要风险

- 独立 `design.md` 和 `verification.md` 仍是草稿/TODO，且 `design.md` 的基线记录晚于当前任务基线；若不补权威合同，功能预期只能标为 `inferred` 或 `open`，硬件验收应保持 `INCOMPLETE`。
- 顶层接口同时包含双入队、flush、发射响应、多来源唤醒和发射输出，端口位宽很大；不完整映射容易把合法前态、旁路或观察字段误当成可任意驱动输入。
- 生成 RTL 含 `EnqEntry_18`、`OthersEntry_156/158`、`EnqPolicy_28`、年龄检测及共享条目逻辑；条目回收、取消、失败响应、重复入队和唤醒竞争可能存在易遗漏的状态后果。
- 部分未来比较字段只存在于未导出内部状态或上游接口；不能把导出端口现状缩小为功能要求，也不能仅凭内部探针宣称外部合同已满足。

## 覆盖目标与退出条件

### 必须的验证流程

对已识别的合法行为族建立 FG 功能组、FC 功能点、CK 检查点和验证矩阵；以独立来源定义预期，并以真实 RTL 完成构建和逐例运行。所有功能覆盖 bin 必须由实际观察且发生比较的事务命中；命中计数本身不替代结果比较。

### 硬件通过交付

只有在以下条件同时满足时才能声明本次范围内的硬件通过：

- 当前基线和 RTL 输入身份一致，构建证据可追溯到本次真实 DUT 包。
- 所有 `active` 需求均有独立预期、合法激励、明确观察点、真实比较和完成义务；声明为 `confirmed` 的要求必须有启动时提供且内容一致的独立资料。
- 当前完整测试运行中本轮必测用例全部通过，无未偿还事务、无合法输入下真实 FAIL、无验证设施 ERROR 或占位断言。
- 功能覆盖目标达到；原生行/分支/翻转未命中项已逐点归类为缺用例、缺观察或有独立依据的不适用，不以删 bin、降目标或扩大排除掩盖缺口。
- 失败用例若出现，按稳定 BUG/CASE 身份保留首批错、RTL 定位和可复现证据；真实设计失败不会被改写成通过。

### 报告交付

若关键外部合同、合法输入域或观察能力确实缺失，则不能完成硬件通过，但可以交付有据可查的有限范围报告。报告必须分别说明已运行和未运行场景、真实通过/失败数量、独立预期来源、首错位置、覆盖缺口、残余责任与关闭条件，并保持整体结论为 `INCOMPLETE` 或对应失败态。文档完成、环境可运行或历史 PASS 均不等价于本项硬件通过。

## 端口、配置与时序总览

### 配置与结构

- 顶层无参数。启动时提供的 `IssueQueueStaMou_1/chisel.md` 标示源码为 `IssueQueue.scala` 的 `9b0eeb0a5` 版本；同版生成的 RTL 有 16 个 entry，两个 enq entry、两个 simp entry 和十二个 comp entry。
- 单 deq 输出路径在条目选择后进入 `deqDelay` 寄存器；因此内部选择与 `io_deqDelay_0_valid` 之间有寄存器级延迟。条目状态在发出时更新，外部 `io_deqDelay_0_ready` 只参与 `wakeupToLRQ` 的 fire 记录，不用于阻止选择或保持 `io_deqDelay_0` 的有效载荷。
- `io_flush_*` 送往全部条目并在顶层阻止同一拍的入队接受；`reset` 清除队列有效状态、`enqReady_last_REG`、`deqDelay_0_valid` 和 `wakeupToLRQ_0_valid` 的寄存器状态。

### 端口方向与宽度

以下是从 `IssueQueueStaMou_1/rtl/IssueQueueStaMou_1.sv:46-294` 核对的实际顶层端口类别；它们描述可观察面，不自行证明合法输入域。

| 端口类别 | 方向与宽度/数量 | 用途 |
|---|---|---|
| `clock`, `reset` | 输入，1 bit | 上升沿时序和异步高有效复位 |
| `io_flush_*` | 输入，`valid`、`level`、`robIdx_flag`、`robIdx_value[7:0]`、`robIdx_isFormer` | 按 ROB 指针定向清除条目 |
| `io_enq_0_*`, `io_enq_1_*` | `io_enq_0_ready` 输出 1 bit；两组有效和载荷输入 | 双入队通道；实际导出界面只有一个共享 ready |
| `io_og0Resp_0_failed`, `io_s0Resp_0_failed`, `io_s2Resp_0_failed`, `io_s2Resp_0_finalSuccess` | 输入，各 1 bit | 已发射条目的失败/最终成功响应 |
| `io_wakeupFromWB_1_*` | 输入，valid/rfWen/pdest[7:0] | WB 唤醒源 |
| `io_wakeupFromIQ_0..8_*` | 输入，九组 pdest/rfWen/rcDest 及部分 loadDependency/is0Lat | 同拍 IQ 唤醒源 |
| `io_wakeupFromWB/IQDelayed_*` | 输入，延迟版唤醒源 | 延迟唤醒匹配 |
| `io_wakeupToLRQ_0_*` | 输出，valid 与 `sqIdx` 3 字段 | Sta 发射后唤醒 LRQ |
| `io_og0Cancel_0/2/4/6/7/8`, `io_ldCancel_0..2_ld2Cancel` | 输入，各 1 bit | 0 延迟唤醒取消和 load dependency 取消 |
| `io_validCntDeqVec_0` | 输出，`[4:0]` | 供 dispatch 使用的有效/已发余额 |
| `io_deqDelay_0_*` | 输入 `ready`；输出 `valid` 及 26 个字段 | 发射有效载荷、寄存器握手和字段观察 |
| `io_deqOg1Payload_0_*` | 输出，18 个无 valid 的字段 | 与发射选择对齐的 og1 附加载荷 |
| 输入载荷字段 | 两组 enq，每组含 FTQ、源状态、`fuType[31:0]`、`fuOpType[11:0]`、`imm[31:0]`、ROB/channel、psrc/pdest、SQ 索引等 | 原件与裁剪核对见下表 |

### 观察精度与未证明边界

| id | 字段/行为 | 内部语义宽度或其他来源 | 实际观察端口 | 消费者需要与当前判定 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|
| OB-ENQ1-READY | 第二入队通道是否就绪 | `IssueQueueImp` 对两个 enq 设同一 ready；生成顶层只导出 `io_enq_0_ready` | 无独立 `io_enq_1_ready` | 独立接口契约缺失；可能是等价端口去重，也可能是父级必须复用端口 0。保留未证明 | 核对父级 `issueQueueSTA1_StaMou` 对 enq[1].ready 的实际绑定和合法握手定义 | 父级 IssueQueue 集成 | 不能仅凭顶层形状断言第二通道背压语义 |
| OB-IMM12 | 入队 `imm[31:0]` 到发射 `imm[11:0]` | 输入 32 bit；条目和输出只保留 12 bit；设计意图注释称 IssueQueueSta 不使用 32 bit immediate | `io_enq_*_bits_imm[31:0]`、`io_deqOg1Payload_0_imm[11:0]` | 消费者精确位段合同未提供；保留未证明 | 取得 Sta/Mou 消费者对 immediate 位段和其余高位含义的独立合同 | 发射后端 consumer | 高位丢弃不能由端口宽度本身判为正确或不适用 |
| OB-DEQ-READY | `io_deqDelay_0_ready=0` 时是否应保持 valid/payload | Chisel 声明为 DecoupledIO，但实现只为 `wakeupToLRQ` 使用 ready，不阻止已选择条目进入 `deqDelay` | `io_deqDelay_0_valid/bits`、`io_deqDelay_0_ready` | 是否假设下游恒 ready、允许单拍丢弃，或协议别名均未确认；保留未证明 | 取得下游对 deqDelay 的 ready 保证、稳定要求和取消语义 | deq consumer / 父级 | 不能把通用 ready/valid 背压规则未经确认当作 oracle |
| OB-DEBUG | valid/issued/canIssue/srcReady/wakeupToIQ 等调试或旁路输出 | Chisel 顶接口有相关性能输出，当前切分顶层未导出 | 仅有合法顶层端口 | 当前测试只能使用真实导出输出，不把内部线作为正式外部结果；是否需父级观察未确认 | 核对父级或验证合同是否要求这些观察点 | 父级调试/验证集成 | 内部状态只能辅助定位，不能替代外部端口证据 |

## 行为要求

以下每项都追到实际端口或内部读写关系。因启动时 `design.md` 与 `verification.md` 仍是 TODO，且 `chisel.md` 首行明确标注“Design intent only, independent protocol expectations required”，本阶段没有可标为 `confirmed` 的外部行为要求；候选行为均保持 `inferred`，关键协议边界保持 `open`。

```yaml
kind: design
dut: IssueQueueStaMou_1
behavior_groups:
  - id: FG-LIFECYCLE
    behavior: 复位与 flush 对队列在途状态及在途输出的清除和隔离
    source: IssueQueueStaMou_1/chisel.md
    responsibility: 本层负责清除或屏蔽受影响的队列条目并禁止同拍接受；上层负责产生合法 Redirect 和全局 ROB 顺序规则
    requirements: [FC-RESET, FC-FLUSH]
  - id: FG-ENQUEUE
    behavior: 两个入队通道的接受、容量背压和条目状态/载荷保存
    source: IssueQueueStaMou_1/chisel.md
    responsibility: 本层负责合法 ready/valid 接受与内部条目保存；上层负责合法 uop 编码并保证 valid 在握手前稳定
    requirements: [FC-ENQ]
  - id: FG-ISSUE-SELECT
    behavior: 源就绪后的 Sta/Mou 发射资格判断与单发射口选择顺序
    source: IssueQueueStaMou_1/chisel.md
    responsibility: 本层负责可发判断和仲裁；上层负责提供真实源状态、合法 FuType 与唤醒编码
    requirements: [FC-ISSUE-ELIG, FC-ARB]
  - id: FG-ISSUE-EMIT
    behavior: 发射结果的周期相位、载荷保真和单一出口合同
    source: IssueQueueStaMou_1/rtl/IssueQueueStaMou_1.sv
    responsibility: 本层负责 deqDelay 与 og1 payload 的对应及输出状态；下游负责消费发射并确认 ready 合法域，消费者字段精度仍待独立核对
    requirements: [FC-ISSUE-OUTPUT, FC-PAYLOAD]
  - id: FG-RESPONSE
    behavior: og0/s0/s2 发射响应驱动的失败重试与最终清项
    source: IssueQueueStaMou_1/rtl/EntriesStaMou.sv
    responsibility: 本层负责按 issueTimer 对响应阶段采样并更新 issued/valid；执行单元负责产生与阶段对齐的合法响应
    requirements: [FC-ISSUE-RESP]
  - id: FG-WAKEUP
    behavior: WB/IQ 同拍与延迟唤醒、load cancel 和 0 延迟取消对源就绪状态的作用
    source: IssueQueueStaMou_1/rtl/OthersEntry_158.sv
    responsibility: 本层负责按条目保存的源信息匹配唤醒和取消；唤醒网络生产者负责提供互斥/时序合法的有效信号
    requirements: [FC-WAKEUP]
  - id: FG-HANDOFF
    behavior: 发射握手后的 LRQ 唤醒以及供 dispatch 使用的有效余额视图
    source: IssueQueueStaMou_1/rtl/IssueQueueStaMou_1.sv
    responsibility: 本层负责生成 LRQ 唤醒和 validCnt 视图；LRQ 与 dispatch 负责确认 fire 相位、SQ 指针消费和余额折扣合同
    requirements: [FC-LRQ-WAKEUP, FC-VALID-COUNT]
requirements:
  - id: FC-RESET
    statement: 高有效复位期间及复位释放后的首个合法条件到来前，队列中不存在可发射条目；enq ready、deq valid 和 LRQ wakeup valid 不得把复位前事务继续送出。
    precondition: 复位可在任意条目/发射状态有效时断言，允许异步抬高。
    observation: 复位及释放后的 io_enq_0_ready、io_deqDelay_0_valid、io_wakeupToLRQ_0_valid；仅在 valid 为高时解释 payload。
    timing: reset 高有效时相关寄存器异步清零，释放后由时钟沿重新建立状态。
    source: IssueQueueStaMou_1/chisel.md
    source_detail: IssueQueueStaMou_1/rtl/IssueQueueStaMou_1.sv:697-706,1161-1167; IssueQueueStaMou_1/chisel.md:394-395,924-945
    basis: inferred
    next_action: 取得当前基线独立 reset/abort 协议，确认复位生效沿及输出 quiet 条件
  - id: FC-ENQ
    statement: 当非复位、无 flush 且共享 enq ready 为高时，合法 enq 通道的事务被接受并保留全部导出的条目状态与载荷；两通道同拍可各接受一笔；容量不足或 enq 槽已有已发事务时 ready 置低以背压。
    precondition: 入队载荷满足当前 Sta/Mou producer 的编码、互斥和许可合同；flush 无效；enq valid 保持到握手。
    observation: io_enq_0_ready、两个 io_enq_*_valid 与后续条目可发射/输出行为；接受不能产生额外重复条目。
    timing: 在时钟上升沿且 valid、ready、非 flush 时接受；ready 是寄存后的容量状态，不保证同拍组合预测空位释放。
    source: IssueQueueStaMou_1/chisel.md
    source_detail: IssueQueueStaMou_1/rtl/IssueQueueStaMou_1.sv:398-399,697-706; IssueQueueStaMou_1/chisel.md:1044-1062
    basis: inferred
    next_action: 取得第二通道 ready 绑定与两条 enq 并发/容量合同；核对 flush 拍 ready 的 allowable handshake
  - id: FC-ISSUE-ELIG
    statement: 仅有效、未发射、未被 flush、源状态就绪且可由当前 deq 接受的 Sta/Mou 条目进入发射选择；等待源可通过合法同拍 IQ/WB 唤醒旁路变为可发，被 load-cancel 或 0 延迟取消的旁路不得发射。
    precondition: FuType 为本配置合法的 stu 或 mou 编码；源类型、psrc、loadDependency 和取消关系由合法 producer 给出。
    observation: 跟踪已接受事务在 io_deqDelay_0_valid 上出现的时机；不得从已失效、已发或源未就绪事务产生新发射。
    timing: 条目状态与唤醒/取消在时钟沿更新，选择结果经 deqDelay 寄存器在下一拍导出；同拍旁路是否允许发射按实现候选处理。
    source: IssueQueueStaMou_1/chisel.md
    source_detail: IssueQueueStaMou_1/chisel.md:219-227,427-466,853-891; IssueQueueStaMou_1/rtl/IssueQueueStaMou_1.sv:398-493,583-590
    basis: inferred
    next_action: 取得独立 source-ready、wakeup bypass、cancel 优先级及 deq 支持 FuType 合同
  - id: FC-ARB
    statement: 单发射口在可发条目中按候选最老策略选出一笔：comp 区优先于 simp 区，simp 区优先于两个 enq entry，区内由年龄状态打破均势；每笔最多被选择一次。
    precondition: 至少一个条目满足 FC-ISSUE-ELIG；年龄状态已由复位建立并在新入队时更新。
    observation: io_deqDelay_0_valid 与候选条目的可区分身份字段（robIdx、ftqIdx/offset、fuOpType、psrc/pdest）。
    timing: 选择和有效条目更新按每拍执行；发射结果下一拍在 io_deqDelay_0_valid 输出。
    source: IssueQueueStaMou_1/chisel.md
    source_detail: IssueQueueStaMou_1/chisel.md:533-595; IssueQueueStaMou_1/rtl/AgeDetector_17.sv,AgeDetector_28.sv,NewAgeDetector.sv
    basis: inferred
    next_action: 取得独立 youngest/oldest 和 comp/simp/enq 优先级合同；若系统只要求 eventually issue，则放宽 oracle
  - id: FC-PAYLOAD
    statement: 一笔合法事务在发射时，io_deqDelay_0 与 io_deqOg1Payload_0 的导出字段对被选中条目保持一致，包括 ROB/channel、FTQ、FuType、rfWen/pdest、src metadata、uop/immediate/SQ 字段；不得串入其他条目的值。
    precondition: 输入满足合法域，未发生作用于该条目的 flush、取消或覆盖；在有效输出拍读取。
    observation: 将 io_deqDelay_0_bits_* 与 io_deqOg1Payload_0_* 按事务身份与入队原件比较；imm 仅按已证明的位段比较。
    timing: io_deqDelay_0_valid 为高时 payload 与同拍 og1 payload 描述同一被选条目；无效拍的 payload 不作为事务。
    source: IssueQueueStaMou_1/chisel.md
    source_detail: IssueQueueStaMou_1/chisel.md:351-354,853-891,902-928; IssueQueueStaMou_1/rtl/IssueQueueStaMou_1.sv:590-695,1223-1227
    basis: inferred
    next_action: 补齐 OB-IMM12 和各字段消费者位段合同；确认 og1 payload 与 deqDelay 的精确拍对齐
  - id: FC-ISSUE-OUTPUT
    statement: 发射选择在下一拍产生至多一笔 io_deqDelay_0_valid；该 valid 是脉冲式消费记录，io_deqDelay_0_ready 仅控制同拍 fire 是否向 LRQ 产生后续 wakeup，不改变已生成的 deq valid 或 payload。
    precondition: 允许当前下游按该命名接口接受每笔 valid；若下游可能长期 ready=0，则该前提尚未确认。
    observation: 对比 deqDelay valid/bits 与 deqDelay ready，并在下一拍观察 wakeupToLRQ；禁止误把 ready=0 当成条目仍可再次发射。
    timing: 选择后一拍 valid 导出；若该拍 ready 为高，则其 fire 再延迟一报到 wakeupToLRQ valid。
    source: IssueQueueStaMou_1/rtl/IssueQueueStaMou_1.sv
    source_detail: IssueQueueStaMou_1/chisel.md:902-945; IssueQueueStaMou_1/rtl/IssueQueueStaMou_1.sv:583-591,690-695,1161-1167
    basis: open
    next_action: 确认 OB-DEQ-READY：下游是否保证 ready、输入 ready=0 是否为合法压力，以及 DecoupledIO 名义与实现差异是否被上层消除
  - id: FC-ISSUE-RESP
    statement: 已发射事务若收到对应流水级的 failed 响应，应撤销 issued 状态并在仍有效时允许重新发射；若收到 s2 finalSuccess 且未被取消，则应清除该条目且不得再次发射。
    precondition: 响应脉冲在 issueTimer 对齐的 og0/s0/s2 阶段产生，failed 与 finalSuccess 不冲突；事务在响应前未被 flush。
    observation: 对同一事务跟踪首次 io_deqDelay_0_valid、失败后是否可再次导出、最终成功后是否彻底消失；总发射次数与响应历史一致。
    timing: og0、s0、s2 信号分别匹配条目发射后的对应阶段；最终成功仅在该事务达到 s2 对齐拍时清条目。
    source: IssueQueueStaMou_1/rtl/EnqEntry_18.sv
    source_detail: IssueQueueStaMou_1/rtl/EntriesStaMou.sv:2258-2268; IssueQueueStaMou_1/rtl/EnqEntry_18.sv:917-922,1057-1061; IssueQueueStaMou_1/chisel.md:1026-1032
    basis: inferred
    next_action: 取得独立 issue response 阶段和失败重试/最终清项合同，并确认失败与成功同时有效的合法性
  - id: FC-WAKEUP
    statement: 等待中的源在 WB/IQ 或延迟唤醒满足合法匹配条件时变为就绪；匹配到取消条件的 0 延迟 wakeup 或被 load cancel 命中的依赖不得错误推进；唤醒不会创建不存在或已接受事务的发射。
    precondition: wakeup 的 rfWen、pdest、rcDest、loadDependency、is0Lat 与 cancel 信号来自合法 producer；psrc/srcType 与匹配语义满足独立合同。
    observation: 对等待源发送可区分 pdest 唤醒，观察对应条目是否在随后或同拍获准发射；不匹配 pdest 或取消命中时不得就绪。
    timing: WB/IQ 在时钟沿更新条目；合法旁路允许在匹配拍参与选择，取消优先级以独立合同为准。
    source: IssueQueueStaMou_1/rtl/OthersEntry_158.sv
    source_detail: IssueQueueStaMou_1/chisel.md:285-306,382-405; IssueQueueStaMou_1/rtl/OthersEntry_158.sv:500-576
    basis: inferred
    next_action: 补齐 pdest/srcType/rcDest/loadDependency 独立编码与取消优先级合同
  - id: FC-FLUSH
    statement: flush 有效时不接受新 enq；被 flush 判定命中的现有条目不得继续发射或产生 LRQ wakeup，并在随后状态中失效；未命中的合法条目不被误删。
    precondition: flush ROB 指针、level 与 isFormer 满足合法 Redirect 编码；该拍 enq 与 flush 的优先级由合同明确规定。
    observation: 分别构造命中与不命中的 ROB 指针，检查 deq valid、wakeupToLRQ 和后续新事务；禁止只检查内部 valid。
    timing: flush 在断言拍组合排除命中条目，并在时钟沿清除其状态；同拍 enq valid 不产生接受副作用。
    source: IssueQueueStaMou_1/rtl/OthersEntry_158.sv
    source_detail: IssueQueueStaMou_1/rtl/IssueQueueStaMou_1.sv:398-399; IssueQueueStaMou_1/rtl/OthersEntry_158.sv:325-337; IssueQueueStaMou_1/chisel.md:210-212
    basis: open
    next_action: 缺少 Redirect.needFlush 的独立合同；需确认 level、isFormer、环形 ROB 比较和 flush 拍 ready/valid 握手的合法域
  - id: FC-LRQ-WAKEUP
    statement: 当 io_deqDelay_0_valid 与 io_deqDelay_0_ready 在同一拍成立时，下一拍产生一次 io_wakeupToLRQ_0_valid，并携带该次发射条目的 SQ 指针三字段；未 fire 时不产生 wakeup。
    precondition: 该配置为 Sta IQ 且下游 ready 含义合法；事务的 SQ 指针来自一次合法 enq。
    observation: 对齐 deqDelay fire、下一拍 wakeup valid 和 sqIdx first/second/value，并与被发射条目的原始 SQ 字段比较。
    timing: fire 后一拍的 wakeup valid；仅一次，不因后续空拍重复。
    source: IssueQueueStaMou_1/rtl/IssueQueueStaMou_1.sv
    source_detail: IssueQueueStaMou_1/chisel.md:923-949; IssueQueueStaMou_1/rtl/IssueQueueStaMou_1.sv:690-695,1161-1167
    basis: inferred
    next_action: 确认 Sta IQ 配置、deqDelay fire 相位以及 LRQ 对 sqIdx 三字段的消费合同
  - id: FC-VALID-COUNT
    statement: io_validCntDeqVec_0 给出当前可被 deq 接受的合法有效条目数量，并按至多三个已发条目折扣；对合法且已发数量不超过三的场景等于未发有效条目数。
    precondition: 所有有效条目属于本配置支持的 FuType；已发但未完成的未结事务数量及 dispatch 余额优化开关与独立合同一致。
    observation: 在入队、选择、失败和最终成功前后比较 io_validCntDeqVec_0 与独立未发条目计数，并防止下溢。
    timing: 该输出是组合状态视图，反映当前拍有效/issued 状态；与同拍选择或下一拍 deqDelay fire 的对应关系需按合同核对。
    source: IssueQueueStaMou_1/rtl/IssueQueueStaMou_1.sv
    source_detail: IssueQueueStaMou_1/rtl/IssueQueueStaMou_1.sv:1168-1199; IssueQueueStaMou_1/chisel.md:1003-1043
    basis: open
    next_action: 缺少父级对 validCntDeqVec 的消费者合同；需确认折扣上限 3、同拍 feasibility 和是否允许 issued count 大于 3
checkpoints:
  - id: CK-RESET
    requirement: FC-RESET
    stimulus: 先接受并保留在途条目，再在条目等待或已发射时异步断言 reset，保持若干拍后释放并重新接受一笔带唯一身份的合法事务。
    observation: 在 reset 高期间及释放后的每个上升沿采样 io_enq_0_ready、io_deqDelay_0_valid、io_wakeupToLRQ_0_valid；新事务有效后采样 deq 输出。
    comparison: 复位高期间 enq ready、deq valid 和 LRQ valid 必须为低；释放后在合法新事务出现前不得输出旧身份，且新事务只返回一次。复位前 payload 在 valid 低时可忽略。
    completion: 覆盖复位前等待条目和已发条目两种前态；释放后经过足够窗口无旧输出，并观察到新事务或明确有限超时。
  - id: CK-ENQ
    requirement: FC-ENQ
    stimulus: 分别在 enq0、enq1 以及同拍双通道送入载荷互不相同的合法 Sta/Mou 事务，并继续填充到 ready 拉低；保持 ready 低时 valid，随后通过发射/成功回收制造空间并重试。
    observation: 每个上升沿记录 io_enq_0_ready、io_enq_*_valid 和 io_validCntDeqVec_0；发射后按事务身份观察 deq 输出。
    comparison: 只在 ready 高且 flush 低时把 valid 记为接受；每个被接受的身份必须被观察且不得重复或串载荷，未接受事务不得擅自出现；ready 低期间不得丢失或覆盖在途条目。
    completion: 两通道单发和同拍双发均有接受/完成证据；填满、阻塞、释放空间后继续接受在同一场景闭环，或在有界窗口记录未完成。
  - id: CK-ELIG
    requirement: FC-ISSUE-ELIG
    stimulus: 接受源已就绪和源未就绪的区分条目；对未就绪条目分别施加匹配唤醒、不匹配唤醒、load-cancel 与 0 延迟取消组合，并保持全局无干扰信号。
    observation: 每个周期记录 deqDelay valid/payload、wakeup 输入和取消输入；在下一拍按恒等字段识别被选条目。
    comparison: 源未就绪且未获合法旁路、已发射未失败、已 flush 或只得到不匹配/取消信号的条目不得出现；满足就绪或有合法旁路的条目可在合同时序内出现，且不得因一次发射重复选择。
    completion: 已就绪正向、未就绪负向、匹配唤醒正向、不匹配与取消负向均作过比较；所有已接受身份最终获得唯一发射或明确超时。
  - id: CK-ARB
    requirement: FC-ARB
    stimulus: 构造同一拍多个 ready 条目，只在 comp、simp、enq 三区之间两两交换唯一身份；再在区内交换入队先后，并以最终成功逐笔回收，确保获胜者变化。
    observation: 在 deqDelay 有效拍记录 payload 身份与 age 前置历史，必要时通过下一笔输出判别首个胜者。
    comparison: 对成对置换必须按 inferred 的 comp>simp>enq 及区内 oldest 规则改变选中的身份；每个身份最多一次，失败重试前不得重复。若独立合同只要求 progress，则把精确顺序项保留待确认而不据此判硬件失败。
    completion: 三区优先级每对边界各有可区分正反对照，区内年龄至少一组反向对照；所有候选在有限周期内得到发射或最终超时。
  - id: CK-PAYLOAD
    requirement: FC-PAYLOAD
    stimulus: 为每次入队构造唯一且互相冲突的 ROB/channel、FTQ、FuType、rfWen/pdest、uop、psrc/src metadata、SQ 与 immediate 低 12 位图案，并让多笔条目在队列共存。
    observation: 只在 io_deqDelay_0_valid 为高时抓取同拍 deqDelay 全字段与 io_deqOg1Payload_0 字段；用事务身份在独立输入账本中查找原件。
    comparison: 逐字段与对应接受身份比较，且 deq 与 og1 两组导出字段必须来自同一身份；imm 仅比较已确认的 [11:0] 位段，高位保留 OB-IMM12。
    completion: 至少覆盖两类 FuType、两个 enq 通道及多条目共存后的输出；所有有效输出均完成字段比较，无缺失字段被静默补零。
  - id: CK-ISSUE-OUTPUT
    requirement: FC-ISSUE-OUTPUT
    stimulus: 在单条 ready 事务上分别设置 io_deqDelay_0_ready=1 和 0，保持与释放 ready，并另测连续两笔可发事务；记录选择和输出各拍。
    observation: 采样 deqDelay valid/bits、deqDelay ready、下一拍 wakeupToLRQ valid，并记录被选身份。
    comparison: 已确认部分为每拍至多一笔 valid、无空候选不误发；根据实现候选，ready 只影响 wakeup fire 而不阻止 valid。ready=0 时是否允许 valid 丢弃或必须保持尚无独立合同，结果单列开放项。
    completion: ready=1 的正向相位证据完整；ready=0 的硬件观测保留但不得宣称满足通用 ready/valid，直到 OB-DEQ-READY 关闭。
  - id: CK-ISSUE-RESP
    requirement: FC-ISSUE-RESP
    stimulus: 对唯一身份事务分别注入 og0、s0、s2 failed，等待重发后在同一条目上注入对齐的 s2 finalSuccess；另以不注入响应作负对照。
    observation: 连续记录该身份每次 deqDelay valid 拍、响应输入拍和最终成功后的 deqDelay/LRQ 输出。
    comparison: failed 对应命题是在达到对齐阶段后允许同身份重发；finalSuccess 后同身份不得再出现且 valid count 回收。任何失败未重发、成功后再发或重试载荷变化均按诊断核对，阶段时序本身在独立合同补齐前标 inferred。
    completion: 三个失败阶段至少各有一次重发证据，最终成功清除在两种条目存储类型上分别验证；有限窗口无该身份，且失败/成功冲突非法域单列。
  - id: CK-WAKEUP
    requirement: FC-WAKEUP
    stimulus: 接受 pdest 已知且 srcState=0 的事务；先发不匹配 pdest，再发匹配 WB/IQ 或延迟唤醒并置 rfWen，另组合同拍给匹配信号并拉起 is0Lat 取消或对应 ldCancel。
    observation: 每拍记录 wakeup/cancel 输入与 deqDelay 输出；用 pdest、rcDest、源类型和取消历史建立独立匹配账本。
    comparison: 不匹配或取消命中的唯一身份不得因此发射；匹配且未取消的等待条目应变为可发并只发射一次；无关活跃条目的发射不得被该源更新误伤。
    completion: 正向 WB/IQ 与至少一个延迟源、负向错 pdest、0 延迟取消和 load cancel 均完成；所有等待条目最终发射或记录未就绪原因。
  - id: CK-FLUSH
    requirement: FC-FLUSH
    stimulus: 在队列中放入多个可区分的 ROB 指针，分别选择同拍无 flush、全命中式许诺 flush、以及 ROB 环边界处的部分 flush；flush 有效拍同时给 enq valid，并随后继续观察新事务。
    observation: 记录 flush 五字段、enq ready/valid、被命中候选身份和之后 deqDelay/LRQ 输出。
    comparison: 无 flush 对照不得丢项；flush 拍不得接受 enq，命中条目不得产生新发射或 LRQ 唤醒；未命中集合及 level/isFormer/flag 环顺序待 Redirect.needFlush 独立合同确认，当前仅核对 RTL 候选并保留差距。
    completion: flush 拍禁止接受和全清除候选有真实输出证据；部分命中边界在取得合同后补正反对照，未补齐前保持开放。
  - id: CK-LRQ-WAKEUP
    requirement: FC-LRQ-WAKEUP
    stimulus: 连续发射两笔 SQ 指针三字段不同的合法事务，第一笔 deqDelay ready=1，第二笔 ready=0，再补一笔 ready=1 作恢复对照；每笔保持到 deqDelay valid。
    observation: 逐拍同步采样 deqDelay valid/ready、当前事务身份以及下一拍 wakeupToLRQ valid/sqIdx；跨越至少一个空拍确认无重复。
    comparison: fire=valid&&ready 必须一对一产生下一拍 LRQ valid 且三字段等于该 fire 身份的 SQ 原值；ready=0 和后续空拍不得产生额外 wakeup。因通用 ready 合法域未确认，ready=0 结果保留为候选证据。
    completion: 至少两次不同 SQ 的正向 wakeup、一次未 fire 负向和空拍静默均完成；fire 相位与消费者合同不一致时回补规格。
  - id: CK-VALID-COUNT
    requirement: FC-VALID-COUNT
    stimulus: 从空队列依次做单笔 enq、同拍双 enq、连续发射至 committed 未结数 1..3、失败重试和 finalSuccess 回收；每拍保持合法 FuType。
    observation: 对应每拍采样 io_validCntDeqVec_0 并维护独立的有序状态账本（valid、issued、成功清除）。
    comparison: 在已发未结数不超过 3 的范围内，输出应等于独立未发有效条目数且不得在空队列下溢；超过 3 或同拍选择后的组合可见性属于未确认域，单列为 OB count 候选。
    completion: 空、1、2、3 及失败回退/成功回收均真实采样比较；边界超过 3 的期望待 dispatch 合同补齐，不能据此宣称完整覆盖。
```

## 当前可观察性与剩余范围

顶层可以直接观察 enq ready、deq valid/payload、og1 payload、LRQ wakeup、valid count 及返回的响应/取消/唤醒输入所引起的行为。所有外部 expected 目前都来自同版本设计意图，不能冒充独立协议 oracle；后续场景可据此动态检查实现是否自洽和发现缺陷，但在缺少独立合同时不得把全部 inferred behavior 宣布为硬件合同已满足。

## 规格来源复核

本次复核了 `IssueQueueStaMou_1-line-map.md` 中 7 份来源的物理行处置、7 个 FG、11 条 FC 和 11 个 CK。原文中的独立承诺按行为族归入以下位置：

- flush 与 enq 声明分别进入 `FG-LIFECYCLE` 与 `FG-ENQUEUE`，没有把 flush 拍优先级只留在旁路说明中。
- `FuType`、store/AMO opcode、`SrcType`、`SrcState`、`SelImm` 和 `Uop` 载荷定义分别支撑合法输入域、唤醒匹配和载荷保真；未把 load、ALU、CSR、向量等不属于本 slice 的编码域纳入应测行为。
- `IssueQueue.scala` 的 deq 选择、发出寄存、响应连接、LRQ wakeup 和 valid count 分别追到对应 CK；对待导出端口观察器化的性能字段、busy-table 和未导出的 `wakeupToIQ` 明确标记 `IGNORE`，不把这些路径当作 DUT 已通过证据。
- 复核后修正了行映射中三处问题：超过 100 行的区间被拆分；不存在的 `CK-ISSUE-ELIG` 改为真实 ID `CK-ELIG`；一行附近同时出现的 flush/enq、valid count/debug、response/arbitration/wakeup 与 LRQ/cancel 语义被拆成独立区间和各 CK 的明确说明。

当前不能关闭的要求与检查点保持如下状态：

- `FC-RESET`、`FC-ENQ`、`FC-ISSUE-ELIG`、`FC-ARB`、`FC-PAYLOAD`、`FC-ISSUE-RESP`、`FC-WAKEUP`、`FC-LRQ-WAKEUP` 为设计意图推导的 `inferred`。
- `FC-ISSUE-OUTPUT`、`FC-FLUSH`、`FC-VALID-COUNT` 为 `open`，分别缺少 deqDelay ready 协议、`Redirect.needFlush` 成员规则和 `validCntDeqVec` 消费者折扣合同。
- `OB-ENQ1-READY`、`OB-IMM12`、`OB-DEQ-READY`、`OB-DEBUG` 仍未关闭；它们不因原文有对应 RTL 或代码注释而被当作 `confirmed`。

复核后规格仍包含明确的未证明范围；后续场景和运行只能把与这些 CK 对应的实测结果归档，不能把 inferred/open 项自动改写成硬件通过。
