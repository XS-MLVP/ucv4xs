
# IssueQueueAluBkuVset 设计规格

## 本次对象与基线

本工程验证 `IssueQueueAluBkuVset`，生成顶层为 `IssueQueueAluBkuVset`，配置为 `DefaultConfig`，任务资料标注基线为 `public-9b0eeb0a5`。输入资料明确给出 9 份文档与 15 个 RTL 文件，原生构建配方登记为 Verilator、顶层 `IssueQueueAluBkuVset`，附加 14 个 RTL 文件，见 `results/input_inventory.json` 与运行时构建配方。

提供的 `IssueQueueAluBkuVset/design.md` 仍含旧日期 `2026-11-16` 的 `public-e716c7658` 切分记录，与本任务 `README.md` 的 `public-9b0eeb0a5` 基线不同。当前只把前者当作历史身份线索；在本轮 RTL 指纹与构建回执建立后，以实际输入指纹和构建记录绑定验收证据。基线差异需要在设计交付说明中保留，不能静默覆盖。

## 责任边界

本 DUT 是一个包含 20 个内部条目的整数共享发射队列切片，面向 ALU、BKU 与 VSET 三类算子。它接收两路入队 uop，维护条目占用、源操作数就绪与唤醒状态，按年龄和可发射条件选择一个尚未发射的条目，产生单路出队延迟寄存器输出，并向上游或同级消费者传播唤醒信息。DUT 不执行 ALU、BKU 或 VSET 运算，不产生架构寄存器值；`vext_vset_insts.sail.md` 只能作为 VSET 配置语义的独立旁证，不能替代本队列切片对载荷传递、顺序和发射权利的合同。

输入侧由上层保证 `fuType`、`srcType`、源寄存器状态、ROB 身份及 cold/wakeup 描述在真实生产者中是可达且自洽的编码。队列负责在接受后保留这些字段，不负责把非法或彼此矛盾的输入改写成合法 uop。下游计算单元、重命名/ROB 与 CSR 状态负责执行 uop 并生成架构结果。对于定向调查提出的 VSET VL 保留行为，本切片最多能证明带相应 `fuOpType`/`vtype`/`vlWen` 字段的 uop 被正确排队、选择和转发；若 `oldVType` 或架构 VL 写入点不在本 DUT 端口，必须把对应行为标为上层承接或未观察，不能据本切片通过声明整套 VSET 行为正确。

## 可观察接口与参数

顶层端口显示：时钟和复位；单路 flush/redirect 描述；两路 enqueue 输入，其中 `io_enq_0_ready` 为共同反压输出，`io_enq_1` 无独立 ready；OG0/OG1 响应与失败反馈；3 位写回忙表输入/输出；写回与队列内唤醒源；延迟唤醒输入；OG0 与 load cancel 输入；寄存器缓存替换索引；队列唤醒输出、有效计数输出，以及单路 `io_deqDelay_0_*` 与 `io_deqOg1Payload_0_*` 出队载荷。

当前可确认的配置常量来自 RTL 结构：20 个队列条目、2 路入队、1 路出队，其中 2 个入队条目、6 个简单条目和 12 个复杂条目。端口位宽以 `IssueQueueAluBkuVset/rtl/IssueQueueAluBkuVset.sv` 中的生成端口为准。功能语义、时序与合法组合在后续阶段逐条编号，当前不把端口名字或 RTL 分支当成独立行为合同。

## 行为要求

下表所有队列行为目前都只能从 `chisel.md` 的设计意图和真实生成 RTL 推断；没有提供独立的发射队列时序合同，故不能标为 `confirmed`。`vext_vset_insts.sail.md` 只约束 VSET 指令的架构语义（特别是非法配置时置 `vill`、写回零 VL），本队列的实际责任仍由切片可观察行为限定。

| 行为 ID / 语义 | 来源版本/条款 | 本层责任与输入前提 | 观察点/禁止副作用 | 上层承接 | 状态与证据 |
|---|---|---|---|---|---|
| FC-ENQ / 双路入队与共同 ready | `chisel.md` IssueQueueIO.enq、IssueQueueImp 入队 ready | 在 ready 且未 flush 时接受有效 enq；支持同拍两路 | `io_enq_0_ready`、接受后状态与最终出队；flush 同拍不得接受 | 上游 dispatcher 保证 valid/bits 稳定和合法类型 | inferred，待设计 owner 确认 |
| FC-COMPLETE / 单路选择与有限完成 | `chisel.md` 入队/年龄仲裁、`deqBeforeDly`、`deqDelay` | 队列有可发射条目时最终在单路产生一次输出 | 出队 `valid`、单次完成、无重复/丢失 | 下游 EXU 消费 `deqDelay` | inferred，待确认选择时序 |
| FC-SOURCE / 源就绪与唤醒门控 | `chisel.md` `canIssue`、`wakeupFromWB/IQ` 接线 | 未就绪条目不得发射；合法唤醒使匹配源可发射 | 源状态/唤醒输入与出队时间关系；禁止未就绪提前发射 | 上游/wakeup source 提供真实 pdest 和 rfWen | inferred，待确认 wakeup 优先级与取消 |
| FC-PAYLOAD / 出队载荷保持 | `chisel.md` `deq.bits`、`deqOg1Payload` 接线 | 被接受 uop 的标识和载荷按字段保持到所选输出 | `deqDelay_0_bits_*`、`deqOg1Payload_0_*` 逐字段比较 | 下游 EXU/ROB/寄存器读端口解释字段 | inferred，字段覆盖见观察表 |
| FC-VSET / VSET 排队与顺序 | `vset-investigation.md`、`Opcode.scala.md#VSetOpcodes`、`vext_vset_insts.sail.md#execute_vsetvl_type` | VSET 编码携带合法 `fuOpType`/`vtype`/`vlWen` 上送；不得重排或篡改 | 输出 `fuType`、`fuOpType`、`vtype_*`、`vlWen` 与相对年龄；`oldVType`/VL CSR 非本切片观察点 | VSetUnit、CSR 与父级负责架构 VL 保留和写入 | inferred；定向假设未确认 |
| FC-BUSY / 忙表阻塞与输出 | `chisel.md` `fuBusyTable*`、`intWbBusyTable*` | 忙表掩码阻止对应条目发射；合法 deq/OG 响应更新输出 | 忙表输入、出队资格、`io_wbBusyTableWrite_0_*` | 写回产生方保证响应和 fuType 对账 | inferred，待确认精确脉冲/清零时序 |
| FC-FLUSH / flush 与取消边界 | `chisel.md` `flushFunc`、`needFlush`、`cancelDeqVec` | flush 阻止同拍入队，并取消匹配或受 load/OG fail 影响的在途项及唤醒 | 取消条目不产生对应出队/唤醒；不误杀保留项 | ROB/redirect/cancel 产生方提供合法 liveness 信息 | inferred，取消优先级与部分匹配待确认 |
| FC-RESET / 复位与空状态 | `chisel.md` 各状态寄存器、生成 RTL reset 分支 | 复位后内部有效、已发射、唤醒管线和出队寄存器有效位清空；ready 受实现门控 | 复位后 `deqDelay.valid=0`、无遗留出队和唤醒，再入队可重新开始 | 顶层 clock/reset 生成器 | inferred，待确认 reset 后 ready 可用拍 |
| FC-COUNT / 有效计数输出 | `chisel.md` `validCntDeqVec` 计算 | 输出反映当前可被单出队接收的有效计数与已发射/完成修正 | `io_validCntDeqVec_0` 与外部独立条目状态模型 | 上层 dispatch 平衡逻辑消费计数 | open：缺少独立计数定义与负数/下溢规则 |
| FC-VSET-ARCH / VL/oldVType 架构保持 | `vset-investigation.md`、`vext_vset_insts.sail.md` | 本切片只观察 VSET 字段转发；`oldVType` 与 VL CSR 不在端口 | 最高可达端口为 `deqDelay`/`deqOg1Payload`，无 `oldVType` 或写入 CSR 的事实 | 上层 IssueQueue 父实例、VSetUnit、CSR | out-of-domain，本 JSON 不伪造成本 DUT 已证明 |

## 观察精度与未证明义务

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-VSET-OLDVT | `oldVType` 保留 | 至少完整 vtype 位数，源码 `VSetUnit` 使用 | 顶层未见 `oldVType` 端口 | VSET 架构配置保持 | 本切片无合法观察路径，保持未验证 | 在 VSetUnit/父级边界观察并比较 | IssueQueue 父实例、VSetUnit、CSR | 不能由本切片 PASS 声称 VL 保持已通过 |
| OBS-PAYLOAD-PSRC | 两个 `psrc`、`psrcVl` | 8/8/5 位 | `deqOg1Payload_0_psrc_*`、`deqDelay_0_bits_*` | EXU/重命名需要源寄存器身份 | 可观察，后续按输出端口比较 | 对合法输入逐字段保持 | 本层 | 不覆盖未导出的调试/控制字段 |
| OBS-VSET-BYTES | `fuOpType`/`vtype_*`/`vlWen` | 12/5/1 位 | `deqDelay_0_bits_fuOpType` 不在该端口，`fuOpType`/`vtype` 在 OG1 payload，`vlWen` 在 deqDelay | VSET 执行与写 VL 控制 | 分端口可观察；跨端口绑定需独立比较 | 同一条 uop 经 deqDelay 与 OG1 payload 关联比较 | 本层 | 不能只比较其中一个端口就声称完整载荷 |
| OBS-DEBUG-FIELDS | debug/rob/源依赖/trace | 多字段 | 仅部分 `robIdx`、load dependency、rcIdx 可用 | 调试与取消 | 只关闭导出字段；其余保持未证明 | 取得完整消费者字段或上层承担 | 上层调试/ROB | 不把生成端口缺失视为功能不适用 |

## 主要风险与待确认项

- 现存 `design.md` 与 `verification.md` 仍是待设计确认草稿，大部分行为没有已确认文字合同；队列仲裁、唤醒、取消、flush 同拍优先级和有限完成条件只能先从 RTL/chisel 线索推断，必须标明 `inferred` 或 `open`。
- 输入资料 `chisel.md` 声明其只提供设计意图，独立协议期望仍需核对；`FuType.scala.md` 与 `Opcode.scala.md` 主要确认编码和类型归属，不证明本实例的端口压力或互斥条件均由真实生产者满足。
- `fuType` 在本切片只保留三个单热位（ALU/BKU/VSET），但顶层输入是 32 位；未导出的类型集合不能被解释成可接受任意值。
- 两路入队共用单路 ready 与单路出队，满队列、双入队、同拍出队、唤醒与 flush/cancel 竞争是主要状态风险。
- VSET 定向调查涉及 `oldVType` 与 VL 保留；本切片没有该观察端口，不能把未观察字段补零或声明为本 DUT 已验证。
- 提供的 `package.scala.md` 列出两段式 VSET 配置/寄存器写回 uop（如 `uvsetvcfg_xx`、`uvmv_v_x`、`uvsetvcfg_vv`），而 `vset-investigation.md` 的 `VsetDecoder` 列出单 uop `uvset_vtypex_*` 编码。二者可能是不同资料快照或不同边界表达；在没有设计 owner 确认前，VSET 定向用例只能按实际登记的解码字段构造合法输入，不能把其中一套 `fuOpType`/写回时序当成另一套的已确认合同。
- 顶层包含大量输入字段，部分仅影响内部状态或条件分支；合法域必须追到真实生产者，端口可驱动不等于生产可达。

## 覆盖目标与退出条件

本轮先以静态度量覆盖已确认接口和生成分支：两路入队、两种条目路径、单条/多条目发射、源未就绪与唤醒、背压/满队列、flush 与 cancel、复位、忙表/唤醒输出，以及 VSET/ALU/BKU 载荷与路由。后续规格细化阶段再把这些目标落成功能覆盖 bin 或显式残余；不能只以测试数量或总通过率代替合同覆盖。

功能验收的退出条件是：所有必验功能点都映射到合法场景、独立预期与真实 DUT 比较；所有 active 场景均在当前 RTL 构建上实际运行，失败保留为有证据的 FAIL，未运行或观察不足的项明确标为未验证。必需功能 bin 全部命中对应合法且已比较样本，原生行覆盖的全部已采集零点均逐项归因为已补测或合同/结构依据充分的残余；不得删除 bin、降低目标或扩大排除范围取得绿色。

交付分为两种结论：报告交付只要求如实列清已测、失败、未测、证据与残余；硬件通过还要求全部必验项在约定范围内通过、没有设施错误或以残余替代必验项。当前阶段只建立范围和退出条件，不声称任何功能已经通过。

```yaml
kind: design
dut: IssueQueueAluBkuVset
behavior_groups:
  - id: FG-ADMIT-ISSUE
    behavior: 双路入队、年龄选择和单路有限发射，以及对外可观察的占用计数
    source: IssueQueueAluBkuVset/chisel.md#IssueQueueImp
    responsibility: 本层队列的准入、条目状态、单路仲裁和计数输出；计算与架构结果由下游承担
    requirements: [FC-ENQ, FC-COMPLETE, FC-COUNT]
  - id: FG-DEPENDENCY-WAKEUP
    behavior: 源操作数就绪、写回/队列唤醒和忙表共同决定发射资格
    source: IssueQueueAluBkuVset/chisel.md#wakeupFromIQ
    responsibility: 本层维护源状态与忙表门控；真实生产者保证唤醒、响应与取消字段合法
    requirements: [FC-SOURCE, FC-BUSY]
  - id: FG-PAYLOAD-VSET
    behavior: 被选 uop 的身份、载荷与 VSET 配置字段跨切片保持，转发给下游
    source: IssueQueueAluBkuVset/chisel.md#deq.payload
    responsibility: 本层只负责载荷和顺序；oldVType、架构 VL 及 CSR 写回由上层 VSetUnit/CSR 承接
    requirements: [FC-PAYLOAD, FC-VSET, FC-VSET-ARCH]
  - id: FG-CONTROL-RECOVERY
    behavior: flush、取消、reset 后的状态清理与有限恢复
    source: IssueQueueAluBkuVset/chisel.md#flushFunc
    responsibility: 本层取消匹配条目和管线；ROB/redirect 产生方提供合法 liveness 信息
    requirements: [FC-FLUSH, FC-RESET]
requirements:
  - id: FC-ENQ
    statement: 当共同 ready 为高且未同时 flush 时，有效 enqueue uop 被接受并可最终被发射；两路同拍有效时应保留两个不同身份
    precondition: 队列有空余容量，输入满足合法 uop 字段与稳定 valid/bits 合同
    observation: 采样 io_enq_0_ready、io_enq_0_valid、io_enq_1_valid、flush 及后续出队身份
    timing: 在采样上升沿按 valid&&ready 判定接受；flush 同拍不视为接受
    source: IssueQueueAluBkuVset/chisel.md#IssueQueueIO
    basis: inferred
    next_action: 向设计 owner 确认双路入队共同 ready、容量和 flush 同拍优先级
  - id: FC-COMPLETE
    statement: 至少一个未发射条目满足源就绪、类型允许和忙表未阻塞时，单路最终选择一个合法条目发射；每个被接受条目在无取消/flush 时应有限完成一次
    precondition: 输入合法，相关源/忙表/唤醒未取消且队列不发生复位或匹配 flush
    observation: io_deqDelay_0_valid 与 io_deqDelay_0_bits_fuType/robIdx 等字段，以及 io_validCntDeqVec_0
    timing: 选择在上升沿进入 deqDelay；后续拍观察有效输出，不以组合中间态代替
    source: IssueQueueAluBkuVset/chisel.md#IssueQueueImp
    basis: inferred
    next_action: 向 owner 确认年龄仲裁、单路选择和最大等待界
  - id: FC-SOURCE
    statement: 任一必需源未就绪的条目不得发射；合法写回/队列唤醒使匹配源就绪后，条目才可入选
    precondition: srcState、psrc、rfWen 与唤醒来源在合法域内，允许取消信号按协议出现
    observation: wakeupFromWB/IQ、srcState、deqDelay.valid 和同一 uop 身份的时间关系
    timing: 同拍或下一拍唤醒是否可用需与实现意图核对；不得在观察前假设优先级
    source: IssueQueueAluBkuVset/chisel.md#wakeupFromIQ
    basis: inferred
    next_action: 向 owner 确认唤醒匹配、同拍旁路和取消优先级的独立时序
  - id: FC-PAYLOAD
    statement: 被选条目的 fuType、ROB 身份、pdest、写使能、源选择、依赖和 OG1 payload 字段应从接受值保持不变地到达对应输出
    precondition: 输入字段满足合法宽度，未发生取消或匹配 flush
    observation: io_deqDelay_0_bits_* 与 io_deqOg1Payload_0_* 逐字段与输入事务身份比较
    timing: 在 deqDelay valid 拍比较，跨端口字段以同一被选 uop 为身份
    source: IssueQueueAluBkuVset/chisel.md#deq.payload
    basis: inferred
    next_action: 向 owner 确认每个输出字段的消费者合同及哪些字段可裁剪
  - id: FC-VSET
    statement: VSET uop 必须按队列规则排序并被转发，携带的 fuOpType、vtype、vlWen 字段不得被队列改写；`oldVType` 和架构 VL 结果不在此切片保证
    precondition: 输入来自 VSET decoder 的合法编码；定向调查中的 x0,x0,x2 场景需由真实解码编码构造
    observation: deqDelay 的 fuType/vlWen/pdestVl/robIdx 与 OG1 payload 的 fuOpType/vtype_*；不声称观察 oldVType 或 CSR
    timing: 与普通 uop 同一发射输出拍比较；若旧 VSET 与新 VSET 同队，按年龄和就绪关系观察无序/顺序
    source: IssueQueueAluBkuVset/vset-investigation.md
    basis: inferred
    next_action: 向 VSET/IssueQueue owner 确认 package.scala 两段式与 VsetDecoder 单 uop 编码的适用版本、x0,x0,x2 定向场景的合法 fuOpType、oldVType 观察边界及上层承接
  - id: FC-BUSY
    statement: 忙表掩码应阻止匹配 fuType 的条目发射；合法 deq 与 OG0/OG1 响应应按字段更新忙表写输出
    precondition: 输入忙表向量和 response fuType/failed/finalSuccess 来自同一合法生产者
    observation: io_wbBusyTableRead_0_intWbBusyTable、io_wbBusyTableWrite_0_intWbBusyTable 和 deqDelay.valid
    timing: 忙表写入与出队/响应的拍级关系按实现或合同核对，不能只看最终稳定值
    source: IssueQueueAluBkuVset/chisel.md#fuBusyTable
    basis: inferred
    next_action: 向 owner 确认忙表位与 fuType 的映射、写脉冲宽度和失败清除规则
  - id: FC-FLUSH
    statement: flush 生效时阻止同拍入队，并取消匹配 ROB 或 load/OG fail 关联的在途条目及其唤醒；未被匹配的条目不受影响
    precondition: redirect.robIdx、level、isFormer 和 loadCancel/ogFail 属于合法协议组合
    observation: io_flush_valid、enq ready/valid、deqDelay.valid、wakeupToIQ.valid 与被取消/保留 uop 的身份
    timing: 同一上升沿生效，后续待发条目不出现；取消与重新有效需成对观察
    source: IssueQueueAluBkuVset/chisel.md#flushFunc
    basis: inferred
    next_action: 向 owner 确认 needFlush 比较规则、同拍 enqueue 和 cancel 的优先级
  - id: FC-RESET
    statement: 复位后不得存在遗留有效条目、发射或唤醒；复位释放后合法新事务可重新被接受和完成
    precondition: clock/reset 按顶层合同驱动，复位期间输入可为非有效或确定值
    observation: reset 前后 io_deqDelay_0_valid、io_wakeupToIQ_0_valid、io_enq_0_ready 及后续新事务
    timing: 以 reset 上升到复位释放后的首拍逐拍观察，不把未知 X 当零
    source: IssueQueueAluBkuVset/rtl/IssueQueueAluBkuVset.sv#reset
    basis: inferred
    next_action: 向 owner 确认复位有效极性、释放拍 ready 语义与在途取消边界
  - id: FC-COUNT
    statement: io_validCntDeqVec_0 应与当前可被单路接收的有效条目计数、已发射条目及本轮选择结果保持合同关系
    precondition: 队列状态和 deq 选择由同拍合法输入驱动
    observation: io_validCntDeqVec_0 与独立状态模型逐拍比较
    timing: 每个时钟沿后采样；需明确组合修正和饱和规则
    source: IssueQueueAluBkuVset/chisel.md#validCntDeqVec
    basis: open
    next_action: 向设计 owner 确认有效计数的精确定义、下溢/饱和和 final response 修正
  - id: FC-VSET-ARCH
    statement: VSET 架构 VL 与 oldVType 的保持/更新由上层 VSetUnit/CSR 负责，本 DUT 端口不提供直接观察
    precondition: 父实例将队列输出交给 VSetUnit 并接收其写回；本层不改变架构寄存器
    observation: 只核对本层 VSET 字段和顺序；架构结果在更高边界观察
    timing: 不在本切片判定架构写回拍
    source: IssueQueueAluBkuVset/vset-investigation.md
    basis: inferred
    next_action: 在 VSetUnit/父实例边界建立并执行 VSET VL 保留场景后再关闭该上层义务
checkpoints:
  - id: CK-ENQ-SINGLE
    requirement: FC-ENQ
    stimulus: 复位后在 ready 高时分别从 enq_0、enq_1 送入可区分 uop，并在另一拍送入双路有效
    observation: 采样共同 ready、valid 和后续 deqDelay 身份；flush 有效拍检查 ready/接受关系
    comparison: 仅把 ready&&valid&&!flush 的项加入独立队列历史，完成时比较出队集合
  - id: CK-ENQ-FLUSH
    requirement: FC-ENQ
    stimulus: 队列非满且 ready 高时同拍拉高 valid 与 flush
    observation: 同拍接受条件与后续出队/唤醒
    comparison: 该拍输入不得出现在独立队列期望中
  - id: CK-ISSUE-AGE
    requirement: FC-COMPLETE
    stimulus: 分别从入队条目、简单条目和复杂条目放入多个不同身份 uop，并保持合法源就绪
    observation: 每个 deqDelay valid 拍的 fuType、robIdx、pdest 与顺序
    comparison: 与独立年龄队列和类型合法性模型比较，优先选择最老可发射项且无重复
  - id: CK-ISSUE-COMPLETE
    requirement: FC-COMPLETE
    stimulus: 连续接受有限数量的合法可发射 uop，不与 cancel/flush 竞争
    observation: 出队 valid 与已被比较的身份集合
    comparison: 在有限观察窗口内核对所有未取消条目恰好完成一次，超时即失败
  - id: CK-SOURCE-GATE
    requirement: FC-SOURCE
    stimulus: 送入一个 srcState 未就绪条目，再以合法写回/队列唤醒使其一个或多个源就绪
    observation: 唤醒前后 deqDelay.valid、出队身份和源状态时序
    comparison: 未满足全部源就绪前不得出队；合法唤醒后可出队，按独立源依赖模型判定
  - id: CK-WAKEUP-ROUTE
    requirement: FC-SOURCE
    stimulus: 发送 rfWen=0 与 rfWen=1 的合法选择 uop，覆盖 ALU/VSET 与 BKU 类型
    observation: io_wakeupToIQ_0_valid、pdest、rfWen、is0Lat 与 deqDelay 的拍距
    comparison: 与独立延迟模型比较唤醒有效性和载荷；无 rfWen 时不得注入错误写者
  - id: CK-PAYLOAD-FIELDS
    requirement: FC-PAYLOAD
    stimulus: 接受多条 fuType、robIdx、pdest、vlWen、psrc、imm、selImm、vtype、依赖互异的 uop
    observation: 在对应 deqDelay valid 拍读取 deqDelay_* 与 deqOg1Payload_* 的可得字段
    comparison: 用事务身份匹配输入记录，逐字段比较，禁止只比较 valid 或 fuType
  - id: CK-VSET-FIELDS
    requirement: FC-VSET
    stimulus: 在普通 VSET 配置与调查目标 x0,x0,x2 编码之间切换，分别送入队列并保持合法源状态
    observation: deqDelay 与 OG1 payload 的 VSET 类型、opType、vtype、vlWen、pdestVl 和 robIdx
    comparison: 与 decoder/opcode 导出的合法编码和输入历史逐字段比较；记录 package.scala 两段式与 decoder 单 uop 的编码差异，不读取 oldVType 作本层 expected
  - id: CK-BUSY-GATE
    requirement: FC-BUSY
    stimulus: 在忙表对应位和未置位条件下分别放入同 fuType 的可发射条目
    observation: io_wbBusyTableRead_0_intWbBusyTable、io_wbBusyTableWrite_0_intWbBusyTable 与 deqDelay.valid
    comparison: 忙表阻塞期间不得发射匹配条目，未阻塞后按合法队列模型发射
  - id: CK-BUSY-RESPONSE
    requirement: FC-BUSY
    stimulus: 对合法出队和 OG0 fail/OG1 final response 组合施加确定的 fuType/状态变化
    observation: 忙表写输出和各响应拍
    comparison: 按独立忙表模型比较写入/清除；若合同未确认则只保留差异和缺口
  - id: CK-FLUSH-BLOCK
    requirement: FC-FLUSH
    stimulus: 队列中有可发射项与不可发射项时，对其中一条 robIdx 发 flush，并保留另一条
    observation: flush 同拍入队、后续 deqDelay 与 wakeupToIQ
    comparison: 匹配项及其派生唤醒不得出现，未匹配项仍应保持并最终完成
  - id: CK-CANCEL-BOUNDARY
    requirement: FC-FLUSH
    stimulus: 分别施加 OG0 cancel、load dependency cancel 与无取消对照
    observation: 被选条目是否形成 deqDelay.valid 或宣告唤醒
    comparison: 与独立取消谓词比较；无合法合同的部分标为未决，不把观察结果反写成需求
  - id: CK-RESET-CLEAR
    requirement: FC-RESET
    stimulus: 先使队列非空并产生一次发射，再拉高 reset 保持若干拍后释放
    observation: reset 期间的 deqDelay.valid、wakeupToIQ.valid、ready 及复位后空队列窗口
    comparison: 复位有效后在约定窗口内不得出现遗留索引/有效输出；未知值不等同于零
  - id: CK-RESET-RECOVER
    requirement: FC-RESET
    stimulus: 复位释放后重新送入一个合法 uop
    observation: 接受条件、后续 deqDelay 和唤醒
    comparison: 新 uop 应可完成一次，且旧 uop 不复活
  - id: CK-COUNT-MODEL
    requirement: FC-COUNT
    stimulus: 覆盖空、单条、多条、发射后与合法响应的组合
    observation: 每拍 io_validCntDeqVec_0 与独立预期状态
    comparison: 需先确认下溢/饱和和 final response 修正；确认前保留为 open
  - id: CK-VSET-ARCH-BOUNDARY
    requirement: FC-VSET-ARCH
    stimulus: 在更高层 VSetUnit/CSR 边界执行合法 x0,x0,x2 配置切换
    observation: 该上层边界的 oldVType、VL 与 CSR 写回，不伪装成本切片内部检查
    comparison: 以 Sail 语义和上层事务历史比较；本切片阶段仅登记责任
```
