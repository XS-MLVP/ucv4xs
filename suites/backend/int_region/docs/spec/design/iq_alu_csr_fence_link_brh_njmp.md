
# IssueQueueAluCsrFenceLinkBrhNjmp 设计规格

## 本次盘点与范围约定

- DUT：`IssueQueueAluCsrFenceLinkBrhNjmp`。
- 资料模式：`provided`；已运行 `UTProject(action="inspect")` 与 `UTProject(action="scaffold")`，工程入口为 `ut_project`，验证源码入口为 `ut_project/env/__init__.py` 和 `ut_project/tests`。
- 基线：`public-9b0eeb0a5` / `DefaultConfig`，来源为启动时提供的 `IssueQueueAluCsrFenceLinkBrhNjmp/README.md`。
- 逻辑身份与切点：`int_region/iq_alu_csr_fence_link_brh_njmp`，源码位置 `src/main/scala/xiangshan/backend/issue/IssueQueue.scala:70`，样本实例 `XSTop.core_with_l2.core.backend.inner_intRegion.issueQueueALU0BJU0_AluCsrFenceLinkBrhNjmp`；来源为 `IssueQueueAluCsrFenceLinkBrhNjmp/design.md#切分与硬件绑定`。
- 生成 top：`IssueQueueAluCsrFenceLinkBrhNjmp`；输入清单登记 12 个 SystemVerilog 文件。顶层源码未声明参数覆盖，本次按该生成闭包和默认配置验证。
- 输入资料完整：`results/input_inventory.json` 登记 7 份文本资料和 12 个 RTL 文件；未报告缺失构建输入或范围外构建依赖。

## 责任边界与来源状态

提供的 `design.md` 和 `verification.md` 目前是草稿，明确说明接口、合法域、独立行为合同和验证实现尚未评审。因此，本阶段只确认 DUT 身份、基线、源码切点、实例绑定和资料清单；端口语义、事务合法性、响应时序和 checker 判据暂不作为 confirmed 要求。

| 行为域 | 当前依据 | 本层候选责任 | 未确认内容 |
|---|---|---|---|
| 入队与队列状态 | RTL 端口和实现 | 接收指令条目、维护有效条目状态并参与发射选择 | 合法输入域、满队列背压、同拍双入队优先级和状态更新时序 |
| 唤醒与发射 | RTL 端口和实现 | 处理源操作数唤醒、依赖更新、两路发射选择与延迟输出 | 唤醒编码、同拍唤醒/入队/发射顺序、发射延迟和输出义务 |
| flush 与取消 | RTL 端口和实现 | 按 flush 和取消输入清除或屏蔽相关条目 | flush 粒度、取消优先级、在途条目终态和禁止副作用 |
| 复位与可观察性 | RTL 端口和实现 | 复位后建立确定状态并避免伪发射/伪唤醒 | 复位生效沿、输出可见性、上电初始化和 X 语义 |

以上责任边界为候选，后续阶段必须对照真实 RTL、生成接口和提供资料补齐来源与检查点；不得把本表或现有端口形状当作独立合同。

## 主要风险

1. 顶层接口规模较大，包含双路入队、双路发射、多来源唤醒、延迟唤醒、flush、重定向与取消；容易遗漏同拍交叉行为和跨周期依赖。
2. `design.md` 的实例绑定样本日期与当前任务基线不同；后续必须确认本轮生成 RTL 的实际构建身份与端口一致，不能复用旧样本结论。
3. 仅有 RTL 时，行为要求只能标为 `inferred` 或 `open`。checker 若照抄 RTL 会形成同源错误；必须采用由输入历史和接口协议推导的独立预期，并保留无法独立确认的边界。
4. 多周期发射和取消路径需要按真实时钟逐拍采样；只看最终输出数量可能漏掉重复发射、错误 payload、错误唤醒或取消副作用。
5. 输入资料未给出正式功能验收阈值，因此不得用全绿或单一覆盖率百分比代替行为合同和完成义务。

## 覆盖目标与退出条件

本轮目标是在真实生成的 RTL 上建立合法事务环境、独立 oracle/checker、逐拍采样、功能覆盖和定向/随机场景，并完成一次完整执行与证据汇总。覆盖目标按已确认要求和检查点组织，不以删除 bin、降低目标或扩大排除范围取得绿色结果。

退出条件区分两种交付：

- 硬件通过交付：所有已确认的必验行为均有合法动态执行、独立预期、实际比较和完成义务证据；无未归因设施错误、无未解释的 DUT FAIL，功能覆盖目标达到，原生覆盖缺口已按依据处置。
- 报告交付：已启用阶段的真实运行、逐例 PASS/FAIL/UNCERTAIN、覆盖结果和未验证范围均被如实汇总；合法输入下发现的真实 DUT FAIL 保留为 CASE 证据，未确认要求、缺观察、缺资料或覆盖缺口保持 INCOMPLETE，不冒充硬件通过。

本轮按报告交付边界推进，同时尽可能完成硬件通过所需证据；任何真实失败均不得通过放宽断言、删用例或修改预期掩盖。

## 结构化设计合同

以下为当前结构化设计合同；行为分组和检查点由后续阶段继续补充。

## 功能分组与责任

| 功能组 | 行为摘要 | 本层责任 | 上游/父级责任 | 关联要求 | 证据状态 |
|---|---|---|---|---|---|
| FG-ENQUEUE | 复位静默、共享 ready 入队握手、容量背压 | 接受合法入队并在容量边界撤销 ready；flush 同拍阻断入队 | 上游保证合法字段和稳定 valid/payload；上层决定入队来源 | FC-RESET-QUIESCE、FC-ENQ-HANDSHAKE、FC-ENQ-CAPACITY | inferred；复位输出相位待确认 |
| FG-ISSUE-SELECT | 端口资格、oldest 选择、payload 保持、valid 余额 | 选择可发射条目并按端口输出；不重复发射；维持计数 | 上游提供合法 fuType/源状态/响应；父级承接跨队列调度 | FC-DEQ-ELIGIBILITY、FC-DEQ-PAYLOAD、FC-VALID-COUNT | inferred；端口字段裁剪待确认 |
| FG-SOURCE-WAKEUP | 源寄存器匹配唤醒及 load dependency 更新 | 将合法 WB/IQ/EXU 唤醒传播到条目源状态 | 上游保证唤醒编码、相位和负载依赖历史 | FC-WAKEUP-IN | inferred；同拍优先级待确认 |
| FG-EXU-WAKEUP-OUT | EXU 抢占与端口 0 wakeup 输出 | 在 EXU 事件与 deq0 之间执行优先权；生成一次带 copy 的 wakeup | 上游消费 wakeup 并负责下游重放/调度 | FC-EXU-PRIORITY、FC-WAKEUP-OUT | inferred；CSR（fuType[5]）与 copy 合同待确认 |
| FG-RESPONSE-REPLAY | 失败/取消后重发，最终成功释放 | 维护 issued/valid 义务并避免重复完成 | 响应端提供合法 failed/finalSuccess 与取消归属 | FC-RESP-REPLAY | inferred；端口 1 失败语义待确认 |
| FG-FLUSH | flush 对条目和同拍发射的取消 | 阻断或清除匹配 ROB 范围的条目，禁止伪 deq/wakeup | 上层提供合法 ROB 指针和 flush 范围 | FC-FLUSH-CANCEL | open；比较与优先级合同待确认 |

## 逐项判定口径

| 要求 | 条件与事件 | 可判定结果 | 时序/禁止副作用 | 当前状态 |
|---|---|---|---|---|
| FC-RESET-QUIESCE | 复位至少一个沿后释放，且无入队 | 不产生新 deq/wakeup；ready 仅在容量允许后恢复 | 复位期间旧输出寄存器值不作 PASS 依据；至少观察一个释放后沿 | inferred |
| FC-ENQ-HANDSHAKE | ready 且 !flush，任一 enq valid | 该通道被接受并可在后续端口发射 | flush 同拍不得接受；共享 ready 同时约束两路 | inferred |
| FC-ENQ-CAPACITY | 连续入队使简单槽/入队槽接近满或入队条目已发射 | ready 按 next-state 规则撤销，不覆盖未发射条目 | ready 在沿后反映 next-state；满后恢复前不得丢失或重复条目 | inferred |
| FC-DEQ-ELIGIBILITY | 条目合法、源就绪、未发射且未被取消 | 端口 0 仅选择 ALU/CSR/Fence/Link，端口 1 仅选择 Branch/Jump | 同一合法条目同拍不得双发射；失败/取消条目可重选 | inferred |
| FC-DEQ-PAYLOAD | 某端口有效发射 | 输出身份与 payload 等于对应已接受条目，端口专属字段和位宽正确 | valid 同拍比较；无效拍不产生新事务 | inferred |
| FC-WAKEUP-IN | 合法唤醒匹配条目源寄存器 | 源状态、依赖和 source 信息更新，条目按条件可发射 | 同拍/次拍相位与优先序按合同确认 | inferred |
| FC-EXU-PRIORITY | EXU0 valid 与端口 0 普通 deq 同时存在 | deqDelay0 被抑制，EXU 数据进入 wakeup 路径 | 条目不得静默丢失；端口 1 不受该优先权影响 | inferred |
| FC-WAKEUP-OUT | 端口 0 非 CSR（fuType[5]）发射或 EXU0 唤醒 | 后续一拍产生一次 wakeup，主字段与 7 组 copy 一致 | 无事件无伪 wakeup；rcDest 等于 replaceRCIdx0 | inferred |
| FC-RESP-REPLAY | 已发射条目收到 failed/cancel 或 finalSuccess | failed/cancel 后可重发；finalSuccess 后不再发射 | 响应沿更新；重发不得越过取消/flush | inferred |
| FC-FLUSH-CANCEL | flush 与匹配条目或已选 deq 同拍 | 匹配条目不发射、不产生新 wakeup，同拍选择被取消 | exact match、older-than、level 和同拍优先级待合同确认 | open |
| FC-VALID-COUNT | 独立重建当前 valid/issued/response 状态 | 两端口余额等于各自可接受 valid 数减去饱和 issued 数和本拍 finalResp | 每沿比较，不得错误下溢或重复计数 | inferred |

## 规格复核记录

复核范围覆盖 `results/input_inventory.json` 的 7 份文本资料、6 个功能组、11 条要求、11 个检查点及逐行映射。核对结果如下：

- 每条 FC 均归属且仅归属一个 FG，并有一个同要求的 CK。
- 原始资料中的接口、fuType 端口域、源状态/唤醒、deq payload、响应重放、EXU 优先、wakeup 输出、ready 容量和 flush 行为均有对应要求或明确 open 处置。
- `chisel.md` 和 `FuType.scala.md` 只作为设计意图/编码线索；本任务未把仅有 RTL 或 Scala 实现的内容标成 confirmed。
- 复核期间修正了 FC-ENQ-CAPACITY 的模糊描述，改为生成 RTL 的 next-state ready 条件；逐行映射的超长区间已拆分并重新通过 7/7 覆盖检查。
- 保留待确认项：复位断言期间旧输出值、flush 的 exact/older-than/level 语义和同拍优先级、端口 1 失败与 wakeup 归属、端口 fuType 掩码的独立合同、valid count 的消费者上限与饱和语义。以上待确认项不影响继续实现已明确的端口与事务检查，但相关结论保持 inferred/open。

## 检查点设计

| 检查点 | 要求 | 合法刺激 | 有效观察相位 | 独立比较与完成义务 |
|---|---|---|---|---|
| CK-RESET | FC-RESET-QUIESCE | 施加至少一个复位沿后释放，保持无入队 | 复位释放后的每个上升沿 | 比较 deq/wakeup 无效；ready 与容量规则一致；至少观察一个释放后沿，不能把复位期间旧寄存器值算作 PASS |
| CK-ENQ-HANDSHAKE | FC-ENQ-HANDSHAKE | ready 为高时分别/同时驱动 enq0、enq1 可区分 payload；另一组在 flush 有效时驱动 | 入队沿及后续 deq 沿 | 以输入历史重建被接受条目，核对后续 payload；flush 同拍条目不得出现 |
| CK-ENQ-CAPACITY | FC-ENQ-CAPACITY | 连续接受条目，覆盖简单槽 5/6 valid 与 enq 槽 issued 边界 | 每个 ready 更新沿 | 按独立 next-state 模型比较 ready；确认已接受条目未丢失/重复，完成时记录 ready 撤销与恢复 |
| CK-DEQ-ELIGIBILITY | FC-DEQ-ELIGIBILITY | 分别入队端口 0 与端口 1 fuType，源状态就绪；再交叉编码作非法域边界 | deqDelay valid 沿 | 核对端口专属选择与同拍互斥；在有限窗口内等待正确端口发射，不把非法交叉编码当作合法功能反例 |
| CK-DEQ-PAYLOAD | FC-DEQ-PAYLOAD | 入队多个唯一 ROB/FTQ/payload，允许发射并返回成功响应 | deqDelay 与 deqOg1Payload 的 valid 沿 | 逐字段与输入事务历史比较，包括端口专属字段、位宽裁剪和 copy；所有已接受条目最终结清 |
| CK-WAKEUP-IN | FC-WAKEUP-IN | 以 srcState=0 入队，随后发送与 psrc 匹配的合法 WB/IQ/EXU 唤醒 | 唤醒采样沿及后续 deq 沿 | 独立源状态模型判定唤醒是否应使条目可发射；比较 deq 与 source/loadDependency 字段 |
| CK-EXU-PRIORITY | FC-EXU-PRIORITY | 构造可发射 deq0 条目并同时拉高 EXU0 valid，端口 1 保持独立 | 同拍上升沿及下一拍 | 核对 deq0 被抑制、EXU 数据进入 wakeup 路径且端口 1 不受影响；被抑制条目仍在义务集合中 |
| CK-WAKEUP-OUT | FC-WAKEUP-OUT | 发射非 CSR（fuType[5]）端口 0 条目并设置 replaceRCIdx0；另发无事件周期 | 发射后的下一拍及空闲拍 | 核对一次 wakeup、主字段与 7 组 copy、rcDest；空闲拍不得伪有效 |
| CK-RESP-REPLAY | FC-RESP-REPLAY | 发射后依次注入 failed/cancel 与 finalSuccess 响应 | 响应沿后的发射窗口 | 失败/取消后核对同一身份重发，最终成功后核对有限窗口内不再重发 |
| CK-FLUSH-CANCEL | FC-FLUSH-CANCEL | 入队不同 ROB 指针，构造 flush 同拍 deq；按合同确认后覆盖 level/isFormer 组合 | flush 沿前后 | 当前只观察不输出匹配项；exact/older-than 和未匹配项保留规则在合同确认后再形成 PASS/FAIL 判据 |
| CK-VALID-COUNT | FC-VALID-COUNT | 覆盖入队、发射、失败、取消、最终成功和 flush 的组合历史 | 每个上升沿 | 与独立 valid/issued/response 模型逐拍比较两个 5 位计数；最终对账所有入队与响应/取消 |

## 接口、参数与合法域

本配置由生成 top 直接确定：18 个条目槽位，其中 2 个入队槽、6 个简单条目槽、10 个复杂条目槽；2 个入队通道、2 个发射通道和 1 个出队唤醒通道。顶层没有 Verilog parameter 或参数覆盖，输入位宽以 `IssueQueueAluCsrFenceLinkBrhNjmp/rtl/IssueQueueAluCsrFenceLinkBrhNjmp.sv` 的端口声明为准。

| 接口组 | 方向与规模 | 当前可观察字段 | 合法域或责任边界 |
|---|---|---|---|
| 时钟/复位 | 输入 `clock`、`reset` | 所有输出在时钟沿更新 | `reset` 为高有效异步复位；复位期间输出寄存器不一定立即清零 |
| flush | 输入 `io_flush_valid` 及 level、ROB pointer（flag/value/isFormer） | 后续 deq、wakeup、valid count | ROB pointer 比较和取消范围目前仅有实现线索，保持 open |
| enq[0..1] | 两路输入，公共 `io_enq_0_ready`；每路含 ROB 身份、FTQ、fuType/fuOpType、源类型/状态/寄存器号/load dependency、payload 和目的寄存器字段 | 接受后由 deq 与 wakeup 输出间接观察 | 两路共享 ready；同一 fuType 编码是否允许同时命中两路、输入 X/未知编码不在当前合法域 |
| og0/og1 响应 | `og0Resp`、`og1Resp` 的 failed/finalSuccess | 条目是否重发或释放 | 响应按发射端口归属；无独立 `og1Resp_1_failed` 端口，端口 1 的失败语义需合同确认 |
| 唤醒输入 | WB、IQ、WBDelayed、IQDelayed、EXU 多路，含 rfWen、pdest、可选 loadDependency/is0Lat/rcDest | 条目是否变为可发射、deq payload 中的源信息 | 唤醒与取消的编码及同拍优先级来自上游合同；当前资料未给出完整合法性规则 |
| 取消输入 | `og0Cancel`、`ldCancel` | 条目重发、发射取消与 wakeup 副作用 | 取消源按真实端口索引和 load dependency 位匹配 |
| 发射输出 | `deqDelay[0..1]`、`deqOg1Payload[0..1]`、`validCntDeqVec[0..1]` | valid、ROB/FTQ/操作数/目的寄存器字段、计数 | 端口 0 对应 ALU/CSR/Fence/Link，端口 1 对应 Branch/Jump；字段宽度以生成端口为准 |
| 唤醒输出 | `io_wakeupToIQ_0_*` | valid、rfWen、pdest、loadDependency、is0Lat、rcDest 及 7 组 copy 字段 | 仅本配置的一个 IQ wakeup 源；copy 字段必须与主字段一致 |

`srcType` 不是完全透传的：入队时将 `srcType[0] && psrc==0` 映射为 zero data source，非寄存器源映射为 immediate，其余映射为 register；load dependency 仅保留输入第 0 位并左移形成内部状态。`fuType` 只保留部分位参与内部状态与 deq 接受判定，deq 输出再按端口约定重建。以上是观察精度限制，不构成新增 DUT 需求。

## 时钟、复位、时序与上下游责任

- 所有条目状态在 `clock` 上升沿更新；复位异步清除条目有效位和顶层 `io_enq_0_ready`。
- 入队握手在 `valid && ready && !flush_valid` 的上升沿生效；由于两路共享 ready，环境不得把 `io_enq_1_valid` 当作独立 ready 信号。
- 发射选择和 oldest 仲裁在时钟沿前组合形成，`io_deqDelay_*_valid` 与 payload 在下一上升沿可见；`io_validCntDeqVec_*` 反映当前有效条目与已发射条目的组合计数。
- `io_wakeupToIQ_0_valid` 来自独立唤醒队列；正常发射或 EXU 唤醒在时钟沿后输出。端口 0 的 EXU 唤醒输入具有优先权并抑制同拍 `deqDelay_0_valid`。
- 上游必须提供合法 ROB 指针、FTQ 指针、fuType 编码、源状态、唤醒/取消时序和响应语义；本 DUT 不负责产生指令、解析 ISA 操作码或决定上层调度策略。跨接口协作结论由父级/上游合同承接，不以本 DUT 端口 PASS 代替。

## 观察点与未证明边界

- 可观察输出包括入队 ready、两路 deq valid/payload、`deqOg1Payload`、valid count 和端口 0 wakeup 全通道。内部 `valid/issued/canIssue` 向量没有导出到顶层，不能把内部信号断言当作本 DUT 交付证据。
- 顶层没有端口 1 的 wakeup 输出；端口 1 发射后的唤醒是否应由父级另行生成，当前资料未确认。
- 顶层没有 debug、validVec、issuedVec 或内部 age 状态；对条目身份和顺序的判断必须从实际 enqueue 历史与 deq/wakeup 输出重建。
- `MultiWakeupQueue` 和 `deqDelay` 的输出寄存器没有异步复位；复位后至少经过一个上升沿才可由条目状态保证无效。复位断言期间的旧值语义保持 open。
- flush 比较包含 level、ROB flag/value/isFormer 和 wrap 相关表达式；当前没有独立合同说明 exact match 与 older-than 范围，需设计负责人确认后才能把具体 flush 删除集合当作确认要求。
- 生成 RTL 的 `fuType` 接受掩码、端口专属输出字段和顶层 `io_enq_1` 缺少独立 ready 的事实与通用 `IssueQueueIO` 描述存在配置差异；差异保留在观察清单中，不静默改写上游合同。

```yaml
kind: design
dut: IssueQueueAluCsrFenceLinkBrhNjmp
behavior_groups:
  - id: FG-ENQUEUE
    behavior: 复位静默、共享 ready 入队握手和容量背压
    source: IssueQueueAluCsrFenceLinkBrhNjmp/chisel.md#L208-L213
    responsibility: 本层 IssueQueue 接受合法入队、在容量边界撤销 ready，并在 flush 同拍阻断入队；上游保证字段和 valid/payload 合法
    requirements: [FC-RESET-QUIESCE, FC-ENQ-HANDSHAKE, FC-ENQ-CAPACITY]
  - id: FG-ISSUE-SELECT
    behavior: 两端口资格判定、oldest 选择、payload 保持和 valid count 余额
    source: IssueQueueAluCsrFenceLinkBrhNjmp/chisel.md#L427-L595
    responsibility: 本层 IssueQueue 选择可发射条目、按端口输出、避免重复发射并维持计数；上游提供合法 fuType、源状态和响应
    requirements: [FC-DEQ-ELIGIBILITY, FC-DEQ-PAYLOAD, FC-VALID-COUNT]
  - id: FG-SOURCE-WAKEUP
    behavior: 源寄存器匹配唤醒及 load dependency 状态更新
    source: IssueQueueAluCsrFenceLinkBrhNjmp/chisel.md#L287-L306
    responsibility: 本层 IssueQueue 将合法 WB/IQ/EXU 唤醒传播到条目源状态；上游保证唤醒编码、相位和 load dependency 历史
    requirements: [FC-WAKEUP-IN]
  - id: FG-EXU-WAKEUP-OUT
    behavior: EXU 抢占端口 0 发射与后续 wakeup 输出
    source: IssueQueueAluCsrFenceLinkBrhNjmp/rtl/IssueQueueAluCsrFenceLinkBrhNjmp.sv#L1133-L1139
    responsibility: 本层 IssueQueue 执行 EXU/deq0 优先权并产生一次带 copy 字段的 wakeup；上游消费 wakeup 并负责下游调度
    requirements: [FC-EXU-PRIORITY, FC-WAKEUP-OUT]
  - id: FG-RESPONSE-REPLAY
    behavior: 失败或取消后的条目重发与最终成功释放
    source: IssueQueueAluCsrFenceLinkBrhNjmp/rtl/EnqEntry.sv#L542-L545
    responsibility: 本层 IssueQueue 维护 issued/valid 义务并避免重复完成；响应端提供合法 failed/finalSuccess 和取消归属
    requirements: [FC-RESP-REPLAY]
  - id: FG-FLUSH
    behavior: flush 对匹配 ROB 条目及同拍发射的取消
    source: IssueQueueAluCsrFenceLinkBrhNjmp/rtl/EntriesAluCsrFenceLinkBrhNjmp.sv#L14421-L14450
    responsibility: 本层 IssueQueue 阻断或清除匹配范围的条目并禁止伪 deq/wakeup；上层提供合法 ROB 指针和 flush 范围
    requirements: [FC-FLUSH-CANCEL]
requirements:
  - id: FC-RESET-QUIESCE
    statement: 复位释放后，在没有合法入队的前提下，队列不应产生新的 deq 或 wakeup；入队 ready 只能在复位释放后按容量条件恢复。
    precondition: reset 被置高至少一个时钟沿，随后释放；期间和释放后没有合法入队。
    observation: 观察 io_enq_0_ready、io_deqDelay_0/1_valid、io_wakeupToIQ_0_valid 和 valid count。
    timing: 复位异步清除条目 valid 与 enqReady；deq/wakeup 输出寄存器需至少一个上升沿才由条目状态归零。
    source: IssueQueueAluCsrFenceLinkBrhNjmp/rtl/IssueQueueAluCsrFenceLinkBrhNjmp.sv#L1151-L1166
    basis: inferred
    next_action: 向设计负责人确认复位断言期间输出寄存器旧值和复位释放后第一个时钟沿的可见性。
  - id: FC-ENQ-HANDSHAKE
    statement: 当 io_enq_0_ready 为高且 io_flush_valid 为低时，任一 enq 通道的 valid 入队事务应在上升沿被接受，并进入可发射条目集合；flush 有效的同拍入队不得进入队列。
    precondition: 复位已释放；输入字段满足默认配置的合法编码；ready 为高且 flush 无效。
    observation: 通过后续 deq 是否出现对应 payload、valid count 是否反映接受条目，以及 flush 同拍无对应输出间接观察。
    timing: 入队在 valid、ready、非 flush 的上升沿生效；flush 同拍阻断入队。
    source: IssueQueueAluCsrFenceLinkBrhNjmp/chisel.md#L208-L213
    basis: inferred
    next_action: 确认两路 enq 共用 io_enq_0_ready 的合法接受规则及同拍双入队优先级。
  - id: FC-ENQ-CAPACITY
    statement: 公共 enq ready 按 next-state 容量计算：当 6 个简单槽中恰有 5 或 6 个 valid 且两个 enq 槽至少一个 valid，或任一 enq 槽 valid 且 issued 时，ready 应为低；否则在复位释放后允许 ready 为高。
    precondition: 无复位；观察上一拍条目 next-state 与入队槽 valid/issued 状态，输入字段合法。
    observation: 比较 io_enq_0_ready 与独立重建的 next-state 容量条件；同时确认后续 deq 未覆盖或丢失既有条目。
    timing: ready 在时钟沿后反映该沿计算出的 next-state；ready 为低时不得把 enq valid 计为接受。
    source: IssueQueueAluCsrFenceLinkBrhNjmp/rtl/IssueQueueAluCsrFenceLinkBrhNjmp.sv#L1151-L1166
    basis: inferred
    next_action: 确认 18 条目配置下共享 ready 公式、6 简单槽阈值及 enq issued 时撤销 ready 的独立设计依据。
  - id: FC-DEQ-ELIGIBILITY
    statement: 端口 0 只能发射 fuType 属于 ALU/CSR/Fence/Link 且所有源已就绪的未发射条目，端口 1 只能发射 fuType 属于 Branch/Jump 且所有源已就绪的未发射条目；同一合法条目在同一拍不得被两端口重复发射。
    precondition: 条目已合法入队、未被 flush/cancel、源状态满足发射条件；fuType 编码不跨越两个端口域。
    observation: 两路 io_deqDelay_*_valid 与 fuType、ROB、FTQ、源状态派生字段。
    timing: 组合选择在上升沿登记到 deqDelay；发射后条目标记为已发射但可在失败/取消时重发。
    source: IssueQueueAluCsrFenceLinkBrhNjmp/chisel.md#L427-L595
    basis: inferred
    next_action: 确认端口 0/1 的 fuType 掩码、源就绪定义及跨端口同拍互斥的独立合同。
  - id: FC-DEQ-PAYLOAD
    statement: 每次有效发射输出应与被选中入队条目的身份和 payload 对应，并保持生成端口规定的位宽和字段来源；端口 0 输出 rfWen/pdest，端口 1 输出 predTaken/rasAction 等端口专属字段。
    precondition: 条目被合法接受并由某一端口发射；未被 flush/cancel 抑制。
    observation: io_deqDelay_0/1_bits_*、io_deqOg1Payload_0/1_* 与输入事务历史逐字段比较。
    timing: 在 deqDelay valid 的同一拍比较 payload；无有效发射时不得把旧值当作新事务。
    source: IssueQueueAluCsrFenceLinkBrhNjmp/rtl/IssueQueueAluCsrFenceLinkBrhNjmp.sv#L924-L1150
    basis: inferred
    next_action: 确认端口专属字段的消费者合同，特别是端口 1 不导出的 rfWen/pdest 和 20 位 imm 裁剪。
  - id: FC-WAKEUP-IN
    statement: 与已入队条目源寄存器匹配的合法唤醒应更新对应源状态、load dependency 和 source 信息，使条目在满足条件后进入可发射状态。
    precondition: 条目有效且未发射；唤醒的 rfWen、pdest、loadDependency 和源类型符合合法编码。
    observation: 条目随后是否在正确端口 deq，以及 deq payload 中的 source/load dependency 字段。
    timing: 唤醒在上升沿采样；匹配结果可在同拍或下一拍影响发射选择，具体相位待合同确认。
    source: IssueQueueAluCsrFenceLinkBrhNjmp/chisel.md#L287-L306
    basis: inferred
    next_action: 确认各类唤醒（WB/IQ/EXU/delayed）匹配条件、同拍优先级和 loadDependency 左移规则。
  - id: FC-EXU-PRIORITY
    statement: 当 io_wakeupFromExu_0_valid 为高时，端口 0 的普通 deq 输出应被抑制，且 EXU 提供的 pdest/rfWen 优先进入端口 0 的 wakeup 队列。
    precondition: 存在可发射端口 0 条目或 EXU 唤醒输入；输入合法。
    observation: io_deqDelay_0_valid、io_wakeupToIQ_0_valid 及对应字段。
    timing: 在同一时钟沿，EXU 输入优先于 deq0；deq0 的取消/重发义务不得被静默丢弃。
    source: IssueQueueAluCsrFenceLinkBrhNjmp/rtl/IssueQueueAluCsrFenceLinkBrhNjmp.sv#L1133-L1139
    basis: inferred
    next_action: 确认 EXU 唤醒优先时的条目状态、重发时机和 wakeupToIQ 相位。
  - id: FC-WAKEUP-OUT
    statement: 端口 0 的有效非 CSR（fuType[5]）发射或 EXU 唤醒应在后续时钟产生一次 io_wakeupToIQ_0_valid，并携带对应的 pdest、rfWen、loadDependency、is0Lat、rcDest 及一致的 copy 字段；无事件时不得产生伪唤醒。
    precondition: 合法 deq0/EXU 事件；对应 fuType 和 rfWen 字段符合配置；未被 flush/cancel 抑制。
    observation: io_wakeupToIQ_0_valid 与全部 bits、copy 字段。
    timing: 唤醒队列在时钟沿登记事件，顶层输出在下一拍有效；rcDest 直接反映 io_replaceRCIdx_0。
    source: IssueQueueAluCsrFenceLinkBrhNjmp/rtl/MultiWakeupQueue.sv#L149-L201
    basis: inferred
    next_action: 确认 CSR（fuType[5]）禁止端口 0 普通 wakeup、copy 字段的消费者要求及唤醒延迟。
  - id: FC-RESP-REPLAY
    statement: 已发射条目在收到失败、load cancel 或相关取消条件后应可重新进入发射选择；收到最终成功响应且无取消后应释放，不得再次发射。
    precondition: 条目已被发射；og0/og1 响应和取消输入符合合法编码。
    observation: 同一身份的重复/不重复 deq 输出、valid count 和 wakeup 输出。
    timing: 响应/取消在上升沿更新条目状态；重发不得越过尚未处理的取消或 flush。
    source: IssueQueueAluCsrFenceLinkBrhNjmp/rtl/EnqEntry.sv#L542-L545
    basis: inferred
    next_action: 确认 og0Resp/og1Resp 的失败、finalSuccess、取消优先级及端口 1 失败路径的独立语义。
  - id: FC-FLUSH-CANCEL
    statement: flush 有效时，匹配 ROB 范围的条目不得继续发射或产生新的 wakeup；同拍已被选中的 deq 应被取消而不是作为新事务输出。
    precondition: 条目存在且 flush 输入符合合法 ROB 指针编码。
    observation: io_deqDelay_0/1_valid、io_wakeupToIQ_0_valid、valid count 和后续 deq。
    timing: flush 在同拍组合取消 deq 选择，并在上升沿影响条目 valid。
    source: IssueQueueAluCsrFenceLinkBrhNjmp/rtl/EntriesAluCsrFenceLinkBrhNjmp.sv#L14421-L14450
    basis: open
    next_action: 向设计负责人取得 flush 的 ROB 指针比较、level 语义、取消范围和同拍 enq/deq 优先级合同。
  - id: FC-VALID-COUNT
    statement: io_validCntDeqVec_0/1 应按各自端口可接受的当前有效条目数减去已发射但未完成条目数及当前最终响应，反映可继续发射的余额；在合法输入下不得出现错误下溢或重复计数。
    precondition: 条目集合由已接受 enq 历史和响应/取消历史独立重建。
    observation: 每个时钟沿比较 io_validCntDeqVec_0/1 与独立计数。
    timing: 计数反映当前条目 valid/issued 状态及本拍 finalResp，具体实现使用饱和的已发射计数修正。
    source: IssueQueueAluCsrFenceLinkBrhNjmp/rtl/IssueQueueAluCsrFenceLinkBrhNjmp.sv#L1844-L1919
    basis: inferred
    next_action: 确认 validCntDeqVec 的消费者合同、端口容量上限和饱和减法语义。
checkpoints:
  - id: CK-RESET
    requirement: FC-RESET-QUIESCE
    stimulus: 施加至少一个复位沿后释放，保持无合法入队，并继续运行有限个上升沿。
    observation: 在释放后的上升沿采样 io_enq_0_ready、io_deqDelay_0/1_valid、io_wakeupToIQ_0_valid 和 valid count。
    comparison: 与复位后独立空队列状态比较；至少观察一个释放后沿，不将复位断言期间未清零的输出寄存器旧值作为 PASS 依据。
  - id: CK-ENQ-HANDSHAKE
    requirement: FC-ENQ-HANDSHAKE
    stimulus: ready 为高时分别和同时驱动 enq0/enq1 可区分的合法 payload；另在 flush 有效的同拍驱动入队。
    observation: 在入队沿记录握手，在后续有效 deq 沿采样端口、身份和 payload。
    comparison: 由独立输入历史重建被接受条目并核对后续输出；flush 同拍条目不得进入义务集合；完成时对账所有已接受条目。
  - id: CK-ENQ-CAPACITY
    requirement: FC-ENQ-CAPACITY
    stimulus: 连续合法入队，覆盖简单槽 5/6 valid 阈值、enq 槽有 valid、enq 槽 issued 及容量恢复。
    observation: 每个 ready 更新沿采样 io_enq_0_ready，并继续观察后续 deq 以核对条目未丢失。
    comparison: 将 ready 与独立 next-state 容量模型比较；确认已接受条目无丢失、重复或覆盖；完成条件为观察到 ready 撤销与恢复。
  - id: CK-DEQ-ELIGIBILITY
    requirement: FC-DEQ-ELIGIBILITY
    stimulus: 分别入队端口 0 与端口 1 合法 fuType 且源就绪的条目，覆盖两端口同拍可发射情形；交叉 fuType 仅作为非法域边界记录。
    observation: 在 io_deqDelay_0/1_valid 上升沿采样 valid、fuType、ROB 和身份字段。
    comparison: 与独立端口资格和 oldest 模型比较；同一合法条目不得双发射；有限窗口内等待正确端口发射，非法交叉编码不作 PASS/FAIL。
  - id: CK-DEQ-PAYLOAD
    requirement: FC-DEQ-PAYLOAD
    stimulus: 入队多个唯一 ROB/FTQ/payload 条目，允许发射并返回成功响应，覆盖端口 0 与端口 1 的专属字段。
    observation: 在 deqDelay 和 deqOg1Payload 的 valid 沿采样全部导出字段。
    comparison: 按输入事务历史逐字段比较身份、payload、端口专属字段、位宽裁剪和 copy；完成条件为所有已接受条目被成功结清。
  - id: CK-WAKEUP-IN
    requirement: FC-WAKEUP-IN
    stimulus: 以未就绪 srcState 入队，随后发送与 psrc 匹配的合法 WB/IQ/EXU 唤醒，并保留不匹配唤醒作对照。
    observation: 在唤醒采样沿及后续 deq 沿采样条目是否发射及 source/loadDependency 字段。
    comparison: 用独立源状态模型决定唤醒是否满足发射条件；匹配唤醒应解除阻塞，不匹配唤醒不得造成伪发射。
  - id: CK-EXU-PRIORITY
    requirement: FC-EXU-PRIORITY
    stimulus: 构造端口 0 可发射条目，同时拉高 io_wakeupFromExu_0_valid 并给出可区分的 EXU pdest/rfWen；保持端口 1 独立事件。
    observation: 同拍上升沿及下一拍采样 deqDelay_0_valid、deqDelay_1_valid、wakeupToIQ_0 全通道。
    comparison: 独立优先权模型判定 deq0 被抑制且 EXU 数据进入 wakeup 路径；端口 1 不受影响；被抑制条目继续保留完成义务。
  - id: CK-WAKEUP-OUT
    requirement: FC-WAKEUP-OUT
    stimulus: 发射非 CSR（fuType[5]）的端口 0 条目并设置 replaceRCIdx_0；再运行无事件周期作为负对照。
    observation: 在发射后的下一拍及空闲拍采样 io_wakeupToIQ_0_valid、主字段、7 组 copy 和 rcDest。
    comparison: 与独立发射/EXU 历史比较，要求事件恰好产生一次且字段一致、无事件不产生伪 wakeup。
  - id: CK-RESP-REPLAY
    requirement: FC-RESP-REPLAY
    stimulus: 发射后依次注入 failed、load cancel 和 finalSuccess 响应，构造同一身份的重发与释放路径。
    observation: 在响应沿后的有限发射窗口采样同一 ROB/身份是否再次出现在 deq 输出。
    comparison: 独立响应模型要求失败/取消后重发、最终成功且无取消后不再发射；完成条件为每个条目义务被结清。
  - id: CK-FLUSH-CANCEL
    requirement: FC-FLUSH-CANCEL
    stimulus: 入队不同 ROB 指针条目并构造 flush 同拍 deq；合同确认后再展开 level/isFormer 与 wrap 边界。
    observation: 在 flush 沿前后采样 deq valid、wakeup valid、valid count 和未匹配条目的后续 deq。
    comparison: 当前仅确认匹配项不得输出；exact/older-than、level 与同拍优先级缺少独立合同，保留 open，不据此关闭 PASS。
  - id: CK-VALID-COUNT
    requirement: FC-VALID-COUNT
    stimulus: 组合执行入队、发射、失败、取消、最终成功和 flush 历史，覆盖两个端口的有效余额变化。
    observation: 每个上升沿采样 io_validCntDeqVec_0/1。
    comparison: 与独立 valid/issued/response 模型逐拍比较两个 5 位计数，检查饱和减法和最终入队/响应/取消对账。
```
