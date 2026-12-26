
# AgeDetector_36 设计规格

## 范围与来源

本 DUT 为开源 XiangShan LSQ 中 `LoadQueueReplay.scala:113-174` 定义的 `AgeDetector` 生成的 RTL 模块 `AgeDetector_36`（`AgeDetector_36/AgeDetector_36.sv`；`AgeDetector_36/filelist.f` 仅登记该文件）。本层维护条目进入 Replay bank 的相对先后关系，并在调用者给出的 ready 集合中选择最老项；本层不负责判断 ready 是否合法、不负责 replay 调度决策，也不证明三个 bank 实例的组合行为。

本次实际 RTL 端口为 `clock`、`reset`、`io_enq_0/1/2[11:0]`、`io_deq[11:0]`、`io_ready[11:0]`、`io_out[11:0]`，内部状态为 66 个上三角年龄位（`age_0_0`..`age_11_11`），即 **12 entries、3 enq ports**。启动时提供的合同 `AgeDetector_36/design__age.md`（第 3、34 行）记录的是 **40 entries、3 enq ports**，并提示不要误用 36 entries；该参数规模与实际 RTL 的 12-bit 端口和 66 个年龄位冲突。两侧证据均保留，不自动按 RTL 改平；`AGE-POOL` 的槽位规模与索引边界保持 `open`，待设计/接口负责人确认本次目标是 12-entry RTL 还是 40-entry 参数化。

来源状态：`UTProject(action="inspect")` 返回 `document_mode: derive` 且 `documents: {}`，启动时未捕获可登记为独立依据的文档；`AgeDetector_36/design__age.md`、`design__README.md`、`verification__README.md`、`verification__plan.md` 仅为工作区输入且 `design__README.md` 第 3 行声明为验证侧整理、未声明设计 owner 批准。因此所有候选要求按 derive 约定标为 `inferred` 并附 `next_action`，不冒充独立 oracle；参数规模冲突标为 `open`。取得用户/操作者提供的确认文档后重启盘点，方可升级为 `confirmed`。

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| 复位 | `design__age.md` 合法输入、复位和观察域；本层清空旧先后关系 | AGE-RESET | 复位期输出 0 不单独构成证明；依据待确认 |
| 顺序 | `design__age.md` 业务语义与边界；本层按端口 0→1→2 与到达先后建立年龄 | AGE-ORDER | 上层 replay 调度不属本层；依据待确认 |
| ready 选择 | `design__age.md` 业务语义与边界；仅在 ready 子集中选最老 | AGE-READY | 非法 ready（非存活子集）未定义，不证明过滤；依据待确认 |
| 删除 | `design__age.md` 业务语义与边界；移除 bitmap 删除并保持其余相对顺序 | AGE-REMOVE | 删除类情形需后续重用/选择证据；依据待确认 |
| 同拍重叠 | `design__age.md` 业务语义与边界；同拍删除优先、不同 ID 并发 | AGE-OVERLAP | 同 ID 删除优先后的新生命周期需独立 enq；依据待确认 |
| 重用 | `design__age.md` 业务语义与边界；重用 ID 不继承旧年龄 | AGE-REUSE | 全池乱序循环受 AGE-POOL 规模确认约束；依据待确认 |
| 时序 | `design__age.md` 合法输入、复位和观察域；`regOut=true` 用当前寄存年龄组合选择 | AGE-TIMING | 删除后 ready 未撤回的 post-edge 属合法域外，不比较；依据待确认 |
| 保持 | `design__age.md` 人类可读功能点；无 enq/deq 年龄不变 | AGE-HOLD | 仅改 ready 不改变年龄关系；依据待确认 |
| 槽位规模 | `design__age.md` 人类可读功能点（40 entries）与实际 RTL 12-bit 端口冲突 | AGE-POOL | 参数冲突待负责人确认，保持 open |

来源归属核对：`design__age.md` 第 5–20 行的业务语义、合法输入与观察约束，以及第 22–34 行的 9 个人类可读功能点，均已归入上述 9 个行为族并各关联一个已有 requirement（AGE-RESET/ORDER/READY/REMOVE/OVERLAP/REUSE/TIMING/HOLD/POOL），无未分类的 DUT 行为来源；第 36–48 行的覆盖 reached/checked 约定、覆盖迭代历史与首轮行覆盖记录属于验证实施/历史证据说明，不是新的 DUT 行为要求，由后续验证规格与运行阶段承接，不在本层行为分组中伪造为功能点。

## 参数、端口与观察精度

### 端口、方向、位宽与上下游责任

| 端口 | 方向 | 位宽 | 语义与本层/上游责任 | 来源（basis: inferred） |
|---|---|---|---|---|
| `clock` | input | 1 | 上升沿采样 enq/deq 并更新年龄状态；没有时钟使能、门控或 handshake 配对 | `AgeDetector_36/AgeDetector_36.sv:46-55,156-237` |
| `reset` | input | 1 | 异步高有效复位（`always @(posedge clock or posedge reset)`），立即把全部 66 个年龄位清 0；复位期间不执行年龄更新 | `AgeDetector_36/AgeDetector_36.sv:156-236` |
| `io_enq_0` / `io_enq_1` / `io_enq_2` | input | 12 each | 3 个 enq 端口，每端口合法值为 0 或 one-hot，非空端口 ID 互不相同；同拍多入队按端口 0→1→2 建立年龄。上游 `LoadQueueReplay` 的 `s0_remEnqSelVec(rport)` 提供 | `AgeDetector_36/AgeDetector_36.sv:49-51,135-155`；`AgeDetector_36/LoadQueueReplay.scala:116,630-632,645,709` |
| `io_deq` | input | 12 | 删除 bitmap，可同时删除多项；删除不存活 ID 为幂等清理；同拍同 ID enq/deq 删除优先。上游 `s0_remFreeSelVec(rport)` 提供 | `AgeDetector_36/AgeDetector_36.sv:52,238-915`；`AgeDetector_36/LoadQueueReplay.scala:117,652,709` |
| `io_ready` | input | 12 | 调用者给出的 eligible 子集，必须为当前存活项子集；组合影响 `io_out`，不改变年龄状态。上游 `s0_remPriorityReplaySelVec(rport)` 提供 | `AgeDetector_36/AgeDetector_36.sv:53,1095-1239`；`AgeDetector_36/LoadQueueReplay.scala:118,687-709` |
| `io_out` | output | 12 | 在 `io_ready` 子集中选出最老项的 one-hot 选择结果；无 eligible 项时全 0。下游 `LoadQueueReplay` 用 `out.valid := age.io.out.orR` 并把选择结果合并回 36-bit `oldestBitsVec` | `AgeDetector_36/AgeDetector_36.sv:54,1095-1239`；`AgeDetector_36/LoadQueueReplay.scala:119,165-173,183-184,707-725` |

- 无握手、无背压、无时钟使能：`io_enq_*`、`io_deq`、`io_ready` 没有 ready/valid 配对，DUT 也不向上游输出接受信号。每个 `clock` 上升沿（`reset=0`）无条件按当前输入更新年龄，输入必须由上游按拍保持稳定直到上升沿被采样；不得为 DUT 虚构握手完成、保持或背压义务。
- 本层责任：维护 12 项池的相对年龄并输出 `io_out`。上游 `LoadQueueReplay` 负责提供合法 one-hot enq、任意 deq bitmap、存活子集 ready，并自行维护条目 allocated/存活状态；下游负责按 one-hot 或全 0 解释 `io_out`。DUT 不导出 valid/occupancy，也不对 `io_ready` 做内部存活过滤。
- 实例层次：Scala `LoadQueueReplay.scala:709` 在 `(0 until LoadPipelineWidth)` 的每个 `rport` 上实例化 `AgeDetector(LoadQueueReplaySize / LoadPipelineWidth, ...)`，生成 `AgeDetector_36..38`；本 DUT 是其中一个 rport 切片，处理 12 项（36-entry Replay bank 中按 `getRemBits` 步长 3 采样的切片）。三个实例的组合行为不由本 DUT 证明。

### 参数、观察与合法域

- 参数/版本：`AgeDetector_36/AgeDetector_36.sv` SHA-256 `e394737d65a42339d64a91680f69b12bde7a703ede3046d6b50f85a0b360c29d`；Scala 定义 `AgeDetector_36/LoadQueueReplay.scala:113-174`（SHA-256 `4991d110ed6c1f1095e7a29ddc5c911d171dd2373a2521b40a4f0a9157b3fe6b`），apply helper `:176-187`，实例化调用 `:709` 为 `AgeDetector(LoadQueueReplaySize / LoadPipelineWidth, ...)`。
- 实际 RTL 参数：`numEntries=12`、`numEnq=3`、`regOut=true`（由 12-bit 端口、66 个上三角年龄位及 `io.out := best` 的组合选择结构得出，basis: inferred）。
- 内部寄存器计数证据：合同/规格正文所述“66 个上三角年龄位”对应 66 个严格上三角位（i<j）；实际 RTL 另声明 12 个对角有效位 `age_i_i`，共 78 个寄存器（`AgeDetector_36.sv:57-134`，见 `docs/reviews/AgeDetector_36-static-review.md`）。66 位文本与 78 寄存器实际证据两侧保留；内部寄存器仅用于定位，不作为 oracle 或覆盖观察点。
- 可观察输出：仅 `io_out[11:0]` 为公开输出；无公开 valid/occupancy。内部 `age_*` 寄存器仅可用于调试定位，不得作为模型正确答案。
- 观察相位：Driver 在 FallingEdge 后驱动；被动 monitor 在 DriveStable 与 RisingEdge 采样。`regOut=true` 使用当前寄存年龄做组合选择；上升沿后年龄更新，输出随新年龄和稳定 ready 变化。
- 导出断言：Scala apply helper `:710` 的 one-hot 断言未出现在导出 `AgeDetector_36.sv` 中；不得依赖该断言证明 one-hot，需由实际输出比较。
- 合法输入域：每个 enq 端口为 0 或 one-hot，非空端口的 ID 互不相同；不得对仍存活且本拍不删除的 ID 重复 enq；deq 为 12-bit 任意 bitmap（本 RTL 宽度；合同文本写 40 位，随 AGE-POOL 冲突待确认），删除不存活 ID 可视为幂等清理，不产生新项；同 ID enq/deq 的删除优先是定义行为，不当作非法重复分配；ready 必须是当前存活项的子集；reset 中 enq/deq/ready 均为 0。
- 禁止副作用/域外：对无效 ID 给 ready 的结果未定义，不用该输入提高覆盖或宣称无效项过滤已测。同拍删除一个仍在 ready 中的旧项时，DriveStable 的选择仍属旧状态，允许消费者同拍选中并移除它；若上升沿后 ready 暂未撤回、已不属于新存活集，post-edge 输出是合法域之外的瞬时值，不比较、不伪造过滤结果，下一拍需恢复合法 ready 继续检查；只有 ready 同时属于新存活集时才比较 post-edge 结果。
- 复位观察边界：`reset` 异步清空年龄位，但 `io_out` 仍由 `io_ready` 与年龄位组合产生；只有合法域 `io_ready=0` 时才得到全 0 输出。因此“复位期输出 0”只作为合法复位输入下的现象，不单独证明旧生命周期已清除，需在复位释放后按新入队顺序继续比较。

### 观察精度与未证明义务

| id | 字段/行为 | 内部语义宽度 | 实际观察端口 | 消费者需要 | 判断 | 关闭条件/承接 | 影响 |
|---|---|---|---|---|---|---|---|
| OBS-OUT | 最老项 one-hot 选择 | 12-bit | `io_out[11:0]` | `LoadQueueReplay` 需要该 rport 的最老 eligible 选择 | 已导出，可逐位比较 | 用独立有序模型比较全部合法拍 | 不能证明三个 bank 实例的组合行为 |
| OBS-LIVE | 条目存活/占用状态 | 12 个对角年龄位 `age_i_i` | 无公开 valid/occupancy | 上游需知道哪些 ID 存活并约束 `io_ready` 子集 | 未导出（隐藏义务） | 由上游 allocated 合同和合法输入域承接；直接验证需独立端口 | 本层不单独证明 occupancy/valid |
| OBS-AGE | 66 个上三角年龄关系 | 66-bit | 无 | 仅供实现/调试 | 不作为 oracle | 不以内部寄存器或复制年龄矩阵作为 expected | 读取内部状态不能作为正确性证明 |
| OBS-ASSERT | 消费者 one-hot 断言 | Scala `assert` | 导出 RTL 无断言 | 消费者期望 `io_out` 在 valid 时 one-hot | 断言被裁剪，未启用 | 由实际 `io_out` 比较覆盖 | 不能依赖源码断言证明 one-hot |
| OBS-WIDTH | 池规模/索引边界 | 合同 40 entries vs RTL 12 entries | 12-bit 端口 | 上游当前只连接 12-bit 切片 | 参数冲突 open | 负责人确认 12-entry RTL 或 40-entry 参数化 | 池两端与索引边界未定，AGE-POOL 保持 open |

检查点方案共同约定（已与真实端口及 observation-precision 三向核对）：驱动只在 FallingEdge 后更新；被动 monitor 在 DriveStable（pre-edge）和 RisingEdge 采样公开输出 `io_out[11:0]`（无公开 valid/occupancy/接受信号）；独立 expected 仅由输入历史按“到达/端口 0→1→2 追加、删除移除”的有序 ID 列表计算，不复制 RTL 66 位年龄矩阵、不读取内部 `age_*`，不得把内部状态当 oracle。每个合法样本只比较当前寄存年龄下的组合选择：reset=0 且 ready 属于当前存活子集；删除拍 pre-edge 属于旧状态，删除后 ready 未撤回的 post-edge 属合法域外不比较。完成义务按 `design__age.md` 第 36 行：reached 需来自真实输入与状态观察，checked 需对应 `io_out[11:0]` 逐位比较通过；被证明前删除的生命周期不算通过，删除类需后续选择/重建证据，reset 取消旧义务但不以 reset 期输出 0 单独结清。未证明项保持：OBS-LIVE（无公开存活/占用输出）、OBS-AGE（内部年龄位不作 oracle）、OBS-ASSERT（导出 RTL 无 Scala 断言）、OBS-WIDTH（12-entry RTL 与 40-entry 合同冲突，AGE-POOL open）；这些不在检查点设计中冒充已观察或已通过，后续在验证规格中安排场景或范围处置。checkpoints 当前均为设计方案，尚未执行或计为 checked。

## 覆盖目标与退出约定

- 硬件/功能通过要求：所有已声明 active 场景在真实原生 DUT 上执行；stimulus 合法；expected 来自独立有序 ID 列表模型（不复制 RTL 年龄矩阵、不读取内部寄存器）；实际比较 `io_out` 与完成义务（如已接受条目逐身份对账）。真实 FAIL 保留并归因。原生行覆盖按 `guide_doc/ut_coverage.md` 采集并逐项审阅零点。未确认要求（AGE-POOL 参数冲突）在确认前保持未证明，不折算为 PASS；`inferred` 要求在取得确认依据前不冒充独立 oracle。
- 覆盖目标：本任务未给出具体百分比目标；按当前阶段约定记录真实原生行覆盖与语义场景 checked 覆盖，不删除 bin、不降低目标、不把 bin 命中或退出码 0 当作设计正确。若负责人要求具体覆盖率阈值，需另行确认。
- 报告交付与硬件通过的区分：允许如实披露未完成范围与残余的报告交付（记录 reached/checked、独立 oracle、完成义务与残余责任），但报告交付不改变硬件结论；存在未关闭必验缺口、真实 FAIL 或未确认要求时，整体结论保持 INCOMPLETE/FAIL，不宣称通过。
- 需要用户确认的关键条件：1) 本次目标 DUT 是实际 12-entry RTL，还是按 `design__age.md` 的 40-entry 参数化重新构建/提供对应 RTL；2) 是否存在更严格的覆盖目标或必须达到的语义场景清单；3) 是否提供可登记为启动独立来源的需求文档，以将 `inferred` 候选升级为 `confirmed`。

## 可观察性与剩余范围

可观察性限于 `io_out` 的实际输出快照与合法输入历史；内部年龄位只用于定位，不作为 oracle。本阶段完成 DUT 功能与端口理解：核对实际 RTL 端口方向/位宽、异步复位与无握手时序、上游 `LoadQueueReplay` 生产者和下游消费者的责任，以及观察精度与隐藏义务；行为分组和检查点在下文结构化块中声明，供后续分组与检查点设计使用。场景、独立 expected、完成义务与实际运行结果由后续验证阶段补全，本阶段不声称 DUT 已仿真或通过。剩余范围：`AGE-POOL` 的 12-entry/40-entry 参数冲突待负责人确认；非法 ready 与删除后未撤回 ready 的 post-edge 结果保持合法域外；三个 bank 实例的并行组合行为不由本 DUT 证明；所有候选要求的独立确认来源待提供。

```yaml
kind: design
dut: AgeDetector_36
behavior_groups:
  - id: G-RESET
    behavior: 复位终止所有旧先后关系，复位后按新的入队顺序服务
    source: AgeDetector_36/design__age.md#合法输入、复位和观察域
    responsibility: 本层 AgeDetector_36；复位清空旧生命周期
    requirements: [AGE-RESET]
  - id: G-ORDER
    behavior: 旧项先于新项；同拍多入队按端口 0→1→2 建立年龄而非按 ID 数值排序
    source: AgeDetector_36/design__age.md#业务语义与边界
    responsibility: 本层 AgeDetector_36；上层 replay 调度不属于本层
    requirements: [AGE-ORDER]
  - id: G-READY
    behavior: 仅在合法 ready 子集中选择最老项；无 eligible 项时输出 0；改 ready 不改变年龄
    source: AgeDetector_36/design__age.md#人类可读功能点
    responsibility: 本层 AgeDetector_36；非法 ready 的结果未定义
    requirements: [AGE-READY]
  - id: G-REMOVE
    behavior: 单/多项删除后其余项相对顺序保持且不误删其他项
    source: AgeDetector_36/design__age.md#业务语义与边界
    responsibility: 本层 AgeDetector_36
    requirements: [AGE-REMOVE]
  - id: G-OVERLAP
    behavior: 同拍删除和入队构成原子生命周期边界；同 ID 删除优先
    source: AgeDetector_36/design__age.md#合法输入、复位和观察域
    responsibility: 本层 AgeDetector_36
    requirements: [AGE-OVERLAP]
  - id: G-REUSE
    behavior: 重用已删除 ID 作为新年轻项，不继承旧年龄
    source: AgeDetector_36/design__age.md#人类可读功能点
    responsibility: 本层 AgeDetector_36
    requirements: [AGE-REUSE]
  - id: G-TIMING
    behavior: regOut=true 用当前寄存年龄组合选择，不提前使用本拍 enq/deq 的 next-age
    source: AgeDetector_36/design__age.md#合法输入、复位和观察域
    responsibility: 本层 AgeDetector_36；删除后 ready 未撤回的 post-edge 属合法域外
    requirements: [AGE-TIMING]
  - id: G-HOLD
    behavior: 无 enq/deq 时年龄关系不变
    source: AgeDetector_36/design__age.md#人类可读功能点
    responsibility: 本层 AgeDetector_36
    requirements: [AGE-HOLD]
  - id: G-POOL
    behavior: 实际池的全部槽位参与年龄选择；契约文本为 40 项而实际 RTL 为 12 项，参数冲突待确认
    source: AgeDetector_36/design__age.md#人类可读功能点
    responsibility: 本层 AgeDetector_36；槽位规模与索引边界待负责人确认
    requirements: [AGE-POOL]
requirements:
  - id: AGE-RESET
    statement: 复位清空全部旧先后关系；复位后按新的入队顺序选择最老项
    precondition: reset=1 且 enq/deq/ready 为 0；随后在合法输入域下重新入队
    observation: 复位前后及重新入队后的 io_out 选择结果
    timing: reset 为异步高有效，posedge reset 立即清除旧状态；复位释放后按新入队历史逐拍比较
    source: AgeDetector_36/design__age.md#人类可读功能点
    basis: inferred
    next_action: 请用户/操作者提供确认的独立要求文档并重启盘点后再升级为 confirmed
  - id: AGE-ORDER
    statement: 旧存活项先于新项；同拍多入队按端口 0→1→2 建立年龄，不按 ID 数值排序
    precondition: 合法输入域，无重复分配存活 ID，ready 为存活项子集
    observation: 合法拍上升沿后 io_out 的最老项选择
    timing: 入队当拍上升沿更新年龄，之后组合选择体现新顺序
    source: AgeDetector_36/design__age.md#业务语义与边界
    basis: inferred
    next_action: 请用户/操作者提供确认的独立要求文档并重启盘点后再升级为 confirmed
  - id: AGE-READY
    statement: 仅在 ready 子集中选择最老存活项并输出该项 one-hot；没有 eligible 项时输出全 0；改 ready 不改变年龄关系
    precondition: ready 为当前存活项子集
    observation: io_out[11:0] 对空集合、单项、全体、屏蔽全局最老及多次改 ready 的逐位快照
    timing: 同拍组合选择当前寄存年龄；改 ready 后立即反映在输出
    source: AgeDetector_36/design__age.md#人类可读功能点
    basis: inferred
    next_action: 请用户/操作者提供确认的独立要求文档并重启盘点后再升级为 confirmed
  - id: AGE-REMOVE
    statement: 单/多项删除后剩余项相对顺序保持且不丢弃其他项
    precondition: deq 为任意 bitmap；删除不存活 ID 为幂等清理
    observation: 删除后合法拍的 io_out 及后续重新入队/选择
    timing: 删除在上升沿更新年龄；被删项不再被选中
    source: AgeDetector_36/design__age.md#业务语义与边界
    basis: inferred
    next_action: 请用户/操作者提供确认的独立要求文档并重启盘点后再升级为 confirmed
  - id: AGE-OVERLAP
    statement: 同拍删除和入队构成原子生命周期边界；不同 ID 并发生效；同 ID 删除优先，该次入队不建立新生命周期
    precondition: 同拍 enq 与 deq 针对不同 ID 或相同 ID；合法 enq 端口约束
    observation: 同拍前后及下一合法拍的 io_out 与后续重新入队选择
    timing: 上升沿原子更新；同 ID 删除优先
    source: AgeDetector_36/design__age.md#合法输入、复位和观察域
    basis: inferred
    next_action: 请用户/操作者提供确认的独立要求文档并重启盘点后再升级为 confirmed
  - id: AGE-REUSE
    statement: 重用已删除 ID 作为年轻的新项，不继承旧年龄
    precondition: 先删除旧项，再独立重新入队同一 ID
    observation: 重用后各合法拍 io_out 的最老选择
    timing: 重新入队在上升沿建立新生命周期
    source: AgeDetector_36/design__age.md#人类可读功能点
    basis: inferred
    next_action: 请用户/操作者提供确认的独立要求文档并重启盘点后再升级为 confirmed
  - id: AGE-TIMING
    statement: regOut=true 用当前寄存年龄做组合选择，不提前使用本拍 enq/deq 的 next-age
    precondition: 删除当前 ready 最老项且仍有其他 ready 项
    observation: 删除拍 pre-edge 的 io_out 与下一合法拍的 io_out
    timing: pre-edge 选旧最老项；上升沿后按新年龄选择后继
    source: AgeDetector_36/design__age.md#合法输入、复位和观察域
    basis: inferred
    next_action: 请用户/操作者提供确认的独立要求文档并重启盘点后再升级为 confirmed
  - id: AGE-HOLD
    statement: 没有 enq/deq 时年龄关系不变
    precondition: 无 enq/deq 的空闲拍；仅改 ready 或保持 ready
    observation: 空闲与 ready 变化后的 io_out
    timing: 无状态更新，相同 ready 可重复得到相同结果
    source: AgeDetector_36/design__age.md#人类可读功能点
    basis: inferred
    next_action: 请用户/操作者提供确认的独立要求文档并重启盘点后再升级为 confirmed
  - id: AGE-POOL
    statement: 实际 DUT 的全部槽位都能参与年龄选择；契约文本记录 40 entries，实际 RTL 端口为 12 位（12 entries），槽位规模与索引边界尚未确认
    precondition: 合法输入域；池两端与槽位上限取决于参数确认结果
    observation: io_out 对池两端与全池乱序插入/选择的结果
    timing: 合法拍上升沿后按新年龄组合选择
    source: AgeDetector_36/design__age.md#人类可读功能点
    basis: open
    next_action: 请设计/接口负责人确认本次目标为实际 12-entry RTL 还是 40-entry 参数化，并确认对应 RTL 或范围；确认前不宣称 AGE-POOL 已证明
checkpoints:
  - id: C-RESET
    requirement: AGE-RESET
    stimulus: 初始复位（reset=1 且 enq/deq/ready=0）与非空池活动复位；复位释放后在合法域按新顺序重新入队，含与旧顺序相反的 ID 到达顺序
    observation: 在 DriveStable 与 RisingEdge 采样 io_out[11:0]；复位中仅以合法 io_ready 子集比较，复位释放后按新合法拍逐拍采样
    comparison: 与独立有序 ID 列表模型逐位比较 io_out[11:0]：复位清除全部旧生命周期，重新入队后当前 ready 子集的最老项 one-hot 或空集全 0 必须相等；完成义务：旧生命周期的证明义务由复位取消，不以复位期输出 0 单独结清，新入队项须在后续合法选择中比较通过才计 checked
  - id: C-ORDER
    requirement: AGE-ORDER
    stimulus: 单路 enq、同拍多路 enq（含端口 0/1/2 组合与稀疏端口）、ID 数值顺序与端口年龄顺序相反的合法入队
    observation: 在各合法拍（reset=0 且输入满足合法域）于 DriveStable 与 RisingEdge 采样 io_out[11:0]
    comparison: 与独立到达序列模型（按入队拍及端口 0→1→2 追加 ID 的有序列表）逐位比较 io_out[11:0]，不按 ID 数值排序；完成义务：每个仍存活入队项需在后续合法 ready 查询中被选中并比较通过，未证实的生命周期不计 checked
  - id: C-READY
    requirement: AGE-READY
    stimulus: 空集合、单项、全体、屏蔽全局最老及多次改 ready 的合法子集
    observation: 在 DriveStable 与 RisingEdge 采样 io_out[11:0] 及 ready 变化后的逐位输出
    comparison: 与独立有序 ID 列表按 ready 子集求最老项逐位比较 io_out[11:0]；非空子集必须恰好对应最老项 one-hot，空集必须全 0；改 ready 后年龄顺序不变；完成义务：同一批存活项经多次 ready 改写与恢复后选择可重复且年龄顺序保持一致
  - id: C-REMOVE
    requirement: AGE-REMOVE
    stimulus: 合法 bitmap 单/多项 deq（最老、非最老、全部、删除不存活 ID 的幂等空删除）及后续重建；删除后 ready 若含已删 ID 先恢复为合法子集再比较
    observation: 在删除拍及后续合法拍于 DriveStable 与 RisingEdge 采样 io_out[11:0]，pre-edge 与 post-edge 分开处理，域外 post-edge 不比较
    comparison: 与独立有序列表删除操作比较：剩余项相对顺序保持，io_out[11:0] 只选当前 ready 中仍存活的最老项，已删项不再被选中；完成义务：不能仅因 deq 位设置判删除完成，须有删除后的合法选择或重建证据结清被删项生命周期
  - id: C-OVERLAP
    requirement: AGE-OVERLAP
    stimulus: 同拍 enq 与 deq 针对不同 ID（删除旧项并加入新项）；同拍针对相同 ID（删除优先，该次 enq 不建立新生命周期）；随后对同 ID 独立重新 enq 并选择
    observation: 在同拍前后及后续合法拍于 DriveStable 与 RisingEdge 采样 io_out[11:0]；删除后 ready 未撤回的域外 post-edge 不比较
    comparison: 与独立生命周期模型比较：不同 ID 同拍先删后按端口顺序追加形成原子边界；同 ID 删除优先且该次 enq 不产生新项；完成义务：同 ID 生命周期须在后续独立 enq 后被实际选中并比较通过才计 checked
  - id: C-REUSE
    requirement: AGE-REUSE
    stimulus: 删除旧最老 ID 后独立重新 enq 同一 ID；全池合法乱序循环插入/选择与多轮复用（受 AGE-POOL 参数确认约束）
    observation: 在复用后各合法拍于 DriveStable 与 RisingEdge 采样 io_out[11:0]
    comparison: 与独立到达序列模型比较：被复用 ID 不继承旧年龄，按重新入队时刻成为最年轻项，io_out[11:0] 逐位匹配有序列表最老存活项；完成义务：复用前旧生命周期已删除结清，复用后须有实际选择比较证据
  - id: C-TIMING
    requirement: AGE-TIMING
    stimulus: 存在多个 ready 项时删除当前最老项（保持 ready 稳定），随后在合法 ready 状态下继续查询；不把删除拍 ready 未撤回的域外 post-edge 当作期望
    observation: 删除拍 pre-edge（DriveStable）采样 io_out[11:0]；上升沿后 ready 属于新存活集时于下一合法拍 RisingEdge/DriveStable 采样
    comparison: pre-edge 必须按删除前寄存年龄选旧最老项（不得提前使用本拍 enq/deq 的 next-age）；上升沿后与独立模型比较新的最老后继；完成义务：pre 与 post 两相均需逐位比较，域外 post-edge 不比较也不计通过
  - id: C-HOLD
    requirement: AGE-HOLD
    stimulus: 无 enq/deq 的空闲拍保持合法 ready；以及仅改 ready（空/单/全子集）后恢复全 ready
    observation: 在空闲及 ready 变化后的合法拍于 DriveStable 与 RisingEdge 采样 io_out[11:0]
    comparison: 与独立有序列表模型比较：无 enq/deq 时年龄顺序不变，相同 ready 下 io_out[11:0] 逐位可重复相同，仅改 ready 不改变年龄；完成义务：至少覆盖空闲保持与改 ready 后恢复的一次可重复查询比较
  - id: C-POOL
    requirement: AGE-POOL
    stimulus: 待 AGE-POOL 参数规模确认后覆盖本次池两端（12-entry RTL 为 0/11，40-entry 为 0/39）与实际槽位上限的合法插入/选择；确认前不把此方案当作可执行已检查
    observation: 在合法拍于 DriveStable 与 RisingEdge 采样 io_out（宽度按确认的 12-bit 或对应参数端口）
    comparison: 待负责人确认 12-entry RTL 或 40-entry 参数化后，与独立有序列表模型逐位比较池两端与全池最老选择；完成义务：确认前保持 open，不得计为 checked 或 PASS
```

## 规格复核记录

核对范围：`AgeDetector_36/design__age.md` 全文（第 1–48 行，重点业务语义与边界第 5–11 行、合法输入/复位/观察域第 13–20 行、人类可读功能点第 22–34 行、覆盖与完成义务第 36–48 行）、实际 RTL 端口/时序（`AgeDetector_36/AgeDetector_36.sv` 第 46–55、135–237、1095–1239 行）、上游生产者与下游消费者（`AgeDetector_36/LoadQueueReplay.scala` 第 113–187、630–725、709 行）、`ut_project/results/input_inventory.json`、以及本文 behavior_groups、requirements、checkpoints。

| 核对项 | 原文/依据 | 归属与结论 | 修正或处置 |
|---|---|---|---|
| 相对年龄与同拍端口顺序 | design__age.md 第 7 行 | G-ORDER / AGE-ORDER / C-ORDER 一致：旧存活项先于新项，同拍按端口 0→1→2 而非 ID 数值 | 3.2 补明按入队拍与端口顺序构建独立到达序列模型 |
| ready 子集最老选择与空/非空结果 | 第 7、28、34 行 | G-READY / AGE-READY / C-READY 一致：只在 ready 子集选最老存活项，空集全 0，改 ready 不改年龄 | 3.2–3.3 细化 io_out[11:0] 逐位 one-hot/全 0 判据与多次 ready 改写完成义务 |
| 多/单项删除、剩余顺序保持、幂等删除 | 第 9、16、29 行 | G-REMOVE / AGE-REMOVE / C-REMOVE 一致；删除不存活 ID 幂等 | 3.3 明确删除后需合法选择/重建证据，不以 deq 位设置直接判完成 |
| 同拍冲突与生命周期边界 | 第 9、16、30 行 | G-OVERLAP / AGE-OVERLAP / C-OVERLAP 一致：不同 ID 并发，同 ID 删除优先且该次 enq 不建生命周期 | 3.3 明确同 ID 须后续独立 enq 并实际选中才计 checked |
| 重用 ID 不继承旧年龄 | 第 9、31 行 | G-REUSE / AGE-REUSE / C-REUSE 一致 | 3.3 补明复用前旧生命周期删除结清与复用后选择比较义务 |
| regOut=true 当前寄存年龄组合选择 | 第 11、32 行 | G-TIMING / AGE-TIMING / C-TIMING 一致：pre-edge 不得用 next-age；post-edge 随新年龄与稳定 ready 变化 | 3.3 明确 pre/post 两相逐位比较，删除后 ready 未撤回的域外 post-edge 不比较 |
| 无 enq/deq 保持 | 第 20、33 行 | G-HOLD / AGE-HOLD / C-HOLD 一致 | 3.3 补明空闲与改 ready 后可重复查询比较义务 |
| 复位清空与重建 | 第 19、26 行 | G-RESET / AGE-RESET / C-RESET 一致；异步高有效复位；不以复位期输出 0 单独结清 | 3.3 明确旧义务由复位取消，新入队项须后续选择比较通过才计 checked |
| 全部实际槽位参与选择/40-entry 冲突 | 第 3、34 行 vs 实际 RTL 12-bit 端口与 66 位上三角年龄 | G-POOL / AGE-POOL / C-POOL 保留两侧证据；AGE-POOL 保持 open | 参数冲突列为待确认项，确认前不计 checked/PASS |
| 合法输入域与观察域 | 第 15–20 行 | enq 0/one-hot 且非空 ID 互异、deq 任意 bitmap、ready 必须为存活子集、reset 中输入全 0、非法 ready 与 stale-ready post-edge 域外 | 已在 ports/合法域/共同约定段落写明；不将域外样本用于覆盖或 PASS |
| 观察通道、断言与内部状态 | RTL 导出端口与 Scala apply helper 第 710 行 | 仅 io_out[11:0] 公开可比较；无公开 valid/occupancy；内部 66 位年龄不作 oracle；导出 RTL 无 one-hot 断言 | OBS-LIVE/OBS-AGE/OBS-ASSERT 保留未证明，由实际输出比较承接 |
| 完成义务与验证历史说明 | 第 36–48 行 | reached/checked 与删除/复位义务写入 checkpoints；历史首轮 3285 行与 9/26 结果仅作背景，不作为本轮证据 | 本阶段不运行仿真，不引用历史结果冒充当前 checked |

复核结论：原文业务语义与 9 个人类可读功能点均已在 behavior_groups、requirements、checkpoints 中一致归属，无遗漏的独立 DUT 行为要求，引用编号与原文含义对应，未发现错链；未发现需修改原文语义的冲突。实际修正：3.1 增加来源归属核对；3.2 细化 AGE-READY 与 C-READY 的可观察字段与逐位判据；3.3 为全部 checkpoints 补齐有效采样相位、独立比较规则与完成义务，并写明未证明项。待确认项：(1) 本次目标是 12-entry RTL 还是 40-entry 参数化（AGE-POOL open）；(2) 可登记为启动独立来源的确认文档（derive 模式下全部候选仍为 inferred/open）；(3) 若有更严格覆盖目标或必达场景清单需用户确认。因 `document_mode=derive` 且 `documents={}`，本阶段不补造逐行来源映射（3.4.1 未启用/跳过由框架决定）；不宣称已仿真或 DUT 通过。
