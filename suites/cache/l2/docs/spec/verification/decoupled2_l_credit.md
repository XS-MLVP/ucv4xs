
# decoupled2_l_credit 验证规格

## 范围、依据与证据边界

本规格验证固定实例 `decoupled2_l_credit` 的叶端 `Decoupled2LCredit`，对应香山公开主线 `public-9b0eeb0a5`、`DefaultConfig` 和 RTL 指纹 `02df95b4b20db5bf9457998b26f9e1f173bc87c4279ae7ef5f6430c3c57522c9`。端口、字段位段和候选时序见[设计规格](../design/decoupled2_l_credit.md)。

请求生产者角色驱动 `io_in_valid` 与 29 个 `io_in_bits_*` 输入；父级及信用返回端角色驱动 `io_state_state` 与 `io_out_lcrdv`。本层观察输入侧的 `io_in_ready`，发送侧的 `io_out_flitpend`、`io_out_flitv` 与 `io_out_flit[161:0]`。本层没有目标 ready、远端接受、响应、取消、重试或错误端口。

输入盘点为 `document_mode=derive`，没有启动时提供且独立于 RTL 的协议、父级或复位文档。因此：

- `baseline.json` 与 `COVERAGE-POLICY.json` 只确认版本身份和门禁，不确认 DUT 行为。
- `P-READY`、`P-POOL`、`P-FLIT` 和 `P-RESET` 的候选规则均保持 `inferred`，只能作 characterization。
- `OPEN-PROTOCOL-01`、`OPEN-PARENT-01`、`OPEN-RESET-01` 和 `OPEN-EXEC-01` 保持 `open`。
- 当前阶段没有 DUT 运行、覆盖采集或通过/失败结果；`active`、`planned` 与 `gap` 均不表示 PASS。

历史工程只作只读参考。其旧基线、旧测试结果、旧收据和旧覆盖不得迁移为当前证据；其中已确认的真实失败、反例和 OPEN 继续保留。

## 事务、采样与完成单位

所有普通事务以上升沿前后的硬件事务定义，不以测试 API 名称定义：

1. **普通请求接受**：请求生产者在 `io_in_valid=1` 时于 29 个输入端口给出完整字段，并在被拒绝时保持同一请求供后续沿观察。非复位上升沿前 `io_in_valid && io_in_ready` 为高时记一次接受；该沿后观察 `io_out_flitv=1` 和完整 `io_out_flit[161:0]`。输入身份由测试侧独立记录，不使用 `txnID` 代替唯一身份。
2. **信用流入**：父级/信用返回端在非复位上升沿前驱动 `io_out_lcrdv=1`，该布尔电平只在该沿采样。其信用单位、额度、产生资格和是否可并发均为 OPEN。
3. **父级状态**：父级角色在两上升沿之间驱动 `io_state_state[1:0]` 电平，等待组合稳定后采样 `io_in_ready`；沿前状态同时参与发送选择和信用更新。状态编码的可达轨迹为 OPEN。
4. **普通发送**：沿前旧信用非零且状态与 `io_in_valid` 构成发送选择时，上升沿后 `io_out_flitv` 为高一个周期；`io_in_valid=1` 时载荷应为 29 个输入字段的固定 162 位打包值。
5. **空 flit**：候选规则中，沿前旧信用非零、`io_state_state=3` 且 `io_in_valid=0` 时产生 `io_out_flitv=1` 与全零 162 位载荷。空 flit 不能由载荷值反推；全零普通请求与空 flit 必须按输入历史分类。
6. **静默与保持**：无发送的沿后 `io_out_flitv=0`；候选规则中 `io_out_flit` 保持上一个寄存器写入值。无效窗原始载荷不证明消费者可见性。
7. **`io_out_flitpend`**：该端口是电平保持状态，不是逐 flit 脉冲或响应；候选规则为复位清零，每个非复位上升沿后置一保持到下次复位。其协议含义为 OPEN。
8. **异步复位**：当前二值稳定窗只在两个上升沿之间断言、传播稳定并跨沿保持 `reset=1`，再在远离上升沿处释放。候选规则为清零本地信用、`io_out_flitpend` 和 `io_out_flitv`；`io_out_flit` 无直接复位。与上升沿同刻、上电未知态和四态传播不由该窗口推断。

有限窗口的完成义务包括：对账所有已提出、已接受与已登记的输入身份；每个身份最多登记一次且字段和顺序正确；检查阻塞沿没有提前接受或额外发送；对账计划内的信用流入和发送事件，并在窗口末尾继续探测一个无输入沿以暴露额外发送；复位、空 flit 和静默沿各自结清。局部窗口完成不表示远端接收、响应、取消或系统进展。

## 独立预期与 oracle 边界

| 判据来源 | 可独立确认的内容 | 不能确认的内容 | 适用场景 |
| --- | --- | --- | --- |
| 测试前冻结的输入历史 | 哪一沿驱动了哪个 `io_in_valid`、`io_state_state`、`io_out_lcrdv` 和 29 个字段；身份分配、顺序和重复施加 | DUT 应如何响应 | 全部 active 场景 |
| 测试侧独立保存的字段 | 普通请求的 29 字段值及输入序号；普通零载荷与空事件的身份差异 | 字段协议语义、合法组合或消费者实际采样 | `P-FLIT` |
| 有限窗口事件账本 | 记录实际发生的沿、输入事件、发送类别和结清身份；检查遗漏、重复和错沿 | 信用算法、空 flit 或 `flitpend` 规则是否正确 | `P-POOL`、`P-FLIT`、复位恢复 |
| 设计规格候选规则 | 后续可实现 RTL characterization 并用错误 expected 对照检查比较路径 | 独立正确性；不能作为协议 oracle | `P-READY`、`P-POOL`、`P-FLIT`、`P-RESET` |
| 独立协议、父级和系统复位合同 | 当前缺失，尚不能提供合法域与系统终态判据 | 信用额度、状态轨迹、字段语义、远端接受、响应和四态边界 | 全部 OPEN |

当前所有核心预期都由现有设计规格中的 RTL 派生规则给出，故是 characterization。后续可为输入历史、身份、顺序、完整位宽和比较器注入错误值做设施负对照，例如错沿、错净额、字段交换、截断、高位丢失、重复 UID 和额外发送；这些对照只证明设施有区分能力，不证明上述 RTL 派生规则本身独立正确。

## 等价类、合法边界与抽样策略

| 类/组合 ID | 前态与合法边界 | 合并或拆分依据 | 正确与代表性错误差异 | 计划观察与状态 |
| --- | --- | --- | --- | --- |
| `EQ-READY-SIZE` | 旧余额取 0、1 及诊断上界 15；状态 0/1/2/3；`io_in_valid` 0/1 | 状态 2/3 与状态 0/1 产生不同 ready；余额零/非零是独立边界 | 错规则会提前开放、阻塞接受，或在首信用沿旁路 | 沿前 ready/valid，沿后 flitv；gap，准入协议缺失 |
| `EQ-FIRST-CREDIT` | 零旧余额、状态 2/3，先等待再在同一进入沿给 `io_out_lcrdv=1`，下一沿撤去 | 同沿新信用与旧信用是不同历史 | 错误算法会在首信用沿发送或下一沿仍拒绝 | 等待沿、首信用沿、下一允许沿分别结清；gap |
| `EQ-POOL-EVENTS` | 小额余额下覆盖只流入、只发送、无事件、同沿流入与发送、最后一份发送 | 四类事件净额不同；末份消费检查耗尽边界 | 错误算法会多计、少计、同沿净额错误或允许下溢 | 逐沿事件与有限排空探测；gap |
| `EQ-POOL-MASK` | 已有余额时切到状态 0 或 1；分别施加 `io_out_lcrdv=1`，再回状态 2 用有限发送次数探测 | 状态 0 保留而忽略流入，状态 1 屏蔽入口但可累计，边界不同 | 错误实现会清余额、错误收信或提前发送 | 沿后 flitv 与返回状态 2 后的排空次数；gap，状态轨迹缺失 |
| `EQ-POOL-WRAP-DIAG` | 端口诊断构造余额 15，分别只流入和同沿流入并发送 | 15 是位宽上界，不是已确认协议额度；仅作诊断 | 饱和、清零与同沿净额会产生不同后续发送次数 | 固定排空与额外请求探针；gap，额度与回绕规则 OPEN |
| `EQ-FLIT-FIELDS` | 至少两笔连续字段差异化普通请求；覆盖全零、各字段边界和非零高低位组合 | 不同字段和发送相邻沿可暴露交换、截断、错沿、重复；不要求 2^162 全笛卡尔积 | 错误打包会改变固定位段或在相邻沿重复旧载荷 | 每笔沿后 flitv 与 162 位逐字段核对；gap，字段独立语义缺失 |
| `EQ-FLIT-CLASS` | 状态 3 且旧余额非零；分别给 `io_in_valid=1` 且 29 字段全零、`io_in_valid=0` | 普通零载荷与空 flit 有不同输入身份和信用义务 | 仅按载荷判空会混淆普通请求与空 flit | 输入历史分类、同沿身份和互斥检查；gap |
| `EQ-FLIT-QUIET-PEND` | 先建立非零载荷，再在状态 2、`io_in_valid=0`、`io_out_lcrdv=0` 保持多个沿 | 静默只应无有效发送；`flitpend` 置位后跨多个非复位沿保持 | 错误状态机可能多发、清载荷或把 flitpend 当脉冲 | 每沿 flitv、原始载荷和 flitpend；gap，无效窗语义缺失 |
| `EQ-RESET-ASYNC` | 空闲与非空前态分别执行；两沿间断言 reset，跨沿保持，分相释放 | 空闲与非空检查有无寄存控制或载荷残留；只在稳定异步二值窗适用 | 错误复位会保留 flitv/flitpend/余额，或错误改写载荷 | 断言前与稳定后四端口快照，另记原始载荷诊断；gap |
| `EQ-RESET-RECOVERY` | 释放后分别不给补信用和给一份补信用；与未复位控制组配对 | 首非复位沿、首信用沿和下一允许沿是不同历史 | 错误恢复会自行发送、丢失首信用或在首信用沿旁路 | 首沿、首信用沿、下一允许沿逐拍结清；gap |
| `EQ-RESET-INGRESS-DIAG` | reset 保持高时在上升沿给单拍 `io_out_lcrdv=1`，释放前撤去 | 仅测试复位优先级；不假定生产许可 | 错误分支会把复位内流入留到释放后 | 释放后无新信用有限探针；gap，生产合法性未确认 |

大空间使用定向边界和分段抽样，不要求字面穷举。状态、`io_in_valid`、`io_out_lcrdv` 与余额边界先做四类事件和关键交叉；29 字段通过多组独立字段模式逐字段检验；连续多沿只覆盖首信用、同沿并发、末份、静默和恢复这些会改变可观察结果的组合。若错误规则在两条历史上产生相同输出，必须换边界或历史，不用增加相同用例数量替代区分性。

未分类项包括真实 producer 的字段合法组合、状态可达轨迹、授还额度与许可、空 flit 协议含义、`flitpend` 语义、复位同刻四态、消费者切片和系统终态。它们保持为适用域 gap，不判为非法或出域。

## 行为矩阵

下表按行为族和结果域列出当前证据状态。`gap` 表示尚未达到可独立判定条件；`na` 表示该行为族不定义该结果域；标记为 out-of-domain 的项由明确外部层承接。表中没有 pass 或 fail，因为本阶段未执行 DUT。

| 行为族 × 结果域 | 普通/准入 | 信用记账 | 普通/空/静默发送 | 复位/恢复 | 外层完成 |
| --- | --- | --- | --- | --- | --- |
| `G-READY / P-READY` | gap：`SC-READY`、`SC-WAIT-FIRST-CREDIT`；独立状态许可与 producer 保持合同缺失 | gap：首信用及同沿旧/新余额时序仍为 inferred | na：载荷字段判据由 `G-FLIT` 承接 | gap：`SC-RESET-RECOVER` 覆盖首信用恢复候选 | gap：`SC-OPEN-PARENT` 缺父级采样与完成合同 |
| `G-POOL / P-POOL` | na：准入响应由 `G-READY` 承接 | gap：`SC-POOL-NET-LAST`、`SC-POOL-STATE-MASK`、`SC-POOL-WRAP-DIAG`；规则和额度 inferred/open | gap：普通与空发送消费的候选记账缺独立信用规则 | gap：`SC-RESET-ASYNC`、`SC-RESET-INGRESS-DIAG` 覆盖清零及复位内流入诊断 | gap：`SC-OPEN-PROTOCOL`、`SC-OPEN-PARENT` 缺真实授还和同步 |
| `G-FLIT / P-FLIT` | na：输入握手判据由 `G-READY` 承接 | gap：发送扣减由 `G-POOL` 承接且规则未独立确认 | gap：`SC-FLIT-FIELDS-SEQUENCE`、`SC-FLIT-EMPTY-ORDINARY`、`SC-FLIT-QUIET`；字段、空 flit 和 flitpend 语义缺失 | gap：`SC-RESET-ASYNC` 仅诊断原始载荷无直接复位 | out-of-domain：远端接受、响应和消费由父级/对端承接，当前 `SC-OPEN-PARENT` 仍为 gap |
| `G-RESET / P-RESET` | gap：`SC-RESET-ASYNC` 检查稳定窗 ready 清零候选 | gap：`SC-RESET-RECOVER`、`SC-RESET-INGRESS-DIAG`；首信用与复位优先规则 inferred | gap：无效窗载荷门控和消费者屏蔽未提供 | gap：`SC-RESET-ASYNC`、`SC-RESET-RECOVER`；系统复位合同缺失 | gap：`SC-OPEN-RESET`、`SC-OPEN-PARENT` 缺系统合同与集成观察 |
| `G-OPEN-PROTOCOL` | gap：`SC-OPEN-PROTOCOL` 缺状态许可和 producer 合同 | gap：缺额度、授还时机、并发及回绕许可 | gap：缺字段、空 flit 与 flitpend 条款 | gap：缺复位期间信用与状态规则 | out-of-domain：由协议与接口负责人定义规则，验证侧按条款补证 |
| `G-OPEN-PARENT` | gap：缺真实父级状态和 producer 连接 | gap：缺信用来源与同步合同 | gap：缺消费者切片、采样和响应观察 | gap：缺在途终态与跨复位恢复证据 | out-of-domain：由父级、对端和集成负责人承接，同时作为当前交付 OPEN |
| `G-OPEN-RESET` | gap：缺系统释放对 ready 的门控 | gap：缺复位信用重同步 | gap：缺消费者无效窗屏蔽 | gap：缺上电、同刻四态和释放沿合同 | out-of-domain：由复位与集成负责人提供合同和四态观察 |
| `G-EVIDENCE` | gap：`SC-OPEN-EXEC` 尚待当前基线构建与真实握手回执 | gap：尚待独立判据负对照和当前净额证据 | gap：尚待当前 162 位 DUT 比较 | gap：尚待当前真实复位波形 | gap：尚待当前签名全量、覆盖、义务结清与残余审查 |

## 场景与检查点

以下 15 个场景承接设计规格八项要求及八类检查点。`active` 表示后续可在当前二值稳定窗做叶端 characterization；`deferred` 表示必须取得外部合同或当前基线执行证据后才能定义验收。所有场景的预期仍是候选，不代表已经执行或通过。

1. `SC-READY`，对应 `P-READY / CK-READY`。复位后由 `io_out_lcrdv` 输入历史建立零或一份旧信用。请求生产者稳定驱动 `io_in_valid` 及 29 字段；父级在两沿之间依次给出 `io_state_state=0/1/2/3`。沿前采 ready/valid/state/lcrdv，沿后采 flitv。候选 expected 为仅旧信用非零且状态 2/3 时可接受，每个接受沿后恰有该身份的普通发送。输入身份可独立核对，准入规则仅为 inferred。禁止阻塞沿发送、漏发或重复登记；完成每个状态边界的稳定观察和有限无额外发送探测。状态 `active`，证据 `gap`。

2. `SC-WAIT-FIRST-CREDIT`，对应 `P-READY / CK-READY`。异步复位后保持 `io_state_state=2` 和固定请求，先观察一个无信用沿，随后在产生首信用的沿驱动 `io_out_lcrdv=1`，下一沿撤去并继续请求。沿前采 ready/valid/lcrdv，沿后采 flitv。候选 expected 为等待沿和首信用沿均不接受或发送，首信用沿后只形成下一旧余额，下一允许沿才接受并同沿登记。身份固定且独立于 `txnID`；来源 inferred。禁止首信用旁路、提前接受和额外发送；完成三个沿和窗口末尾探测。状态 `active`，证据 `gap`。

3. `SC-POOL-NET-LAST`，对应 `P-POOL / CK-POOL`。从可重建的小额旧余额开始，在状态 2 分别安排只流入、只普通发送、无事件、同沿流入与发送及最后一份发送；每沿沿前采 lcrdv/state/valid/ready，沿后采 flitv/flitpend，再以无新流入的请求探针确认耗尽。候选 expected 为逐事件加减一、同沿净额为零、最后一份后不再发送。外部事件账可独立记录输入和实际发送，余额算法本身为 inferred。禁止多计、少计、下溢和额外发送；完成固定次数排空及末次探针。状态 `active`，证据 `gap`。

4. `SC-POOL-STATE-MASK`，对应 `P-POOL / CK-POOL`。先在状态 2 建立已知小额余额，再切到状态 0 施加一次 `io_out_lcrdv=1`，以及切到状态 1 施加一次信用流入；父级分别保持状态并观察 ready/flitv，再回状态 2 用有限不同字段请求排空。候选 expected 为状态 0/1 都屏蔽入口和发送，状态 0 忽略流入且保留旧余额，状态 1 允许流入累计；返回状态 2 后发送次数应反映累计余额。身份与沿由输入计划独立保存，状态编码合法性为 OPEN。禁止状态 0 清余额、状态 1 误开放或返回后提前发送；完成各阶段沿后观察和排空。状态 `active`，证据 `gap`。

5. `SC-POOL-WRAP-DIAG`，对应 `P-POOL / CK-POOL`。作为端口诊断，先用 15 次互不相同的输入沿构造四位表示上界余额，再分两组分别施加只流入一沿和同沿流入及发送，随后停止流入并排空。沿前采输入事件，沿后采 flitv 和 ready，末尾额外探测一沿。候选 expected 为只流入组从 15 回绕到 0，同沿组保持 15；该结论只是位宽 characterization，不是协议额度。禁止将回绕解释为合法授还或许可。完成两组的有限排空、额外探测和标签保留。状态 `active`，证据 `gap`。

6. `SC-FLIT-FIELDS-SEQUENCE`，对应 `P-FLIT / CK-FLIT`。预置至少两份信用，请求生产者在相邻允许沿连续送两笔 29 字段差异化请求，覆盖全零载荷及可区分各字段位置的边界模式；每沿沿前冻结完整字段，沿后采 flitv 和 162 位输出。候选 expected 为每笔身份恰好同沿登记一次，162 位等于设计规格固定字段拼接，顺序和身份由输入历史独立保存；字段语义和消费者精度未确认。禁止字段交换、截断、高位丢失、错沿、重复旧载荷和额外发送；完成两笔身份逐字段结清与末尾探测。状态 `active`，证据 `gap`。

7. `SC-FLIT-EMPTY-ORDINARY`，对应 `P-FLIT / CK-FLIT`。在状态 3 且旧余额非零时成对构造 `io_in_valid=1` 且 29 字段全零的普通请求，以及 `io_in_valid=0` 的空事件；另与零余额首信用沿配对。沿前记录输入历史，沿后采 ready、flitv、flitpend 和载荷。候选 expected 为全零普通请求仍有输入身份并登记零载荷，空事件登记全零载荷但无普通身份，零余额首信用沿不发送。输入历史可区分两类，普通/空选择与空 flit 语义为 inferred/open。禁止仅按载荷判空、重复结清或把首信用旁路；完成每沿唯一类别和后续普通发送探测。状态 `active`，证据 `gap`。

8. `SC-FLIT-QUIET`，对应 `P-FLIT / CK-FLIT`。先发送已知非零普通载荷，再在状态 2、`io_in_valid=0`、`io_out_lcrdv=0` 保持至少两个非复位沿，随后发送不同普通身份。沿前记录静默条件，沿后每沿采 flitv、原始 flit 和 flitpend。候选 expected 为静默沿均无有效发送，原始载荷保持上一写入值，flitpend 在首个非复位沿后持续保持；无效载荷保持只是 RTL characterization。禁止额外发送、将旧载荷当作新有效事件或把 flitpend 当逐拍脉冲；完成后继身份登记和静默窗逐沿对账。状态 `active`，证据 `gap`。

9. `SC-RESET-ASYNC`，对应 `P-RESET / CK-RESET`。空闲组补足旧信用后不发送；非空组先登记已知 162 位载荷并保留旧信用。两组均在两上升沿之间断言 `reset=1`，等待传播稳定后跨至少一个上升沿保持，再在远离上升沿处分相释放。采断言前与稳定后的 ready、flitpend、flitv 和原始 flit。候选 expected 为稳定异步窗控制清零、ready 随零余额落低，原始载荷保持只作诊断，复位保持沿不登记输入。系统四态边界为 OPEN。禁止把控制清零直接判作系统复位正确或把载荷保持当作有效数据；完成空闲、非空、跨沿保持和分相释放观察。状态 `active`，证据 `gap`。

10. `SC-RESET-RECOVER`，对应 `P-RESET / CK-RESET`。复位释放后保持 `io_state_state=2`，分两组：无补信用组继续送固定请求；补信用组在首非复位沿驱动 `io_out_lcrdv=1`，下一沿撤去并继续请求。另设未受第二次复位的控制组。沿前采 reset/state/valid/lcrdv，沿后采 ready/flitv/flitpend。候选 expected 为释放不自行发送，首非复位沿只置 flitpend，无补信用组继续阻塞，补信用沿不旁路，下一允许沿登记新身份。身份为新 producer 序号，跨复位信用同步为 OPEN。禁止自行发送、丢失首信用或提前登记；完成无补信用、首信用、下一允许沿及控制组。状态 `active`，证据 `gap`。

11. `SC-RESET-INGRESS-DIAGNOSTIC`，对应 `P-RESET / CK-RESET`。`reset` 稳定为高时，在状态 2 的一个上升沿给 `io_out_lcrdv=1`，释放前撤去，然后在无新信用条件下送固定请求探测。采复位前后控制与沿后 flitv，有限探测窗观察 ready。候选 expected 为复位优先清零且复位内流入不保留，释放后无新授信时不接受或发送。该场景只作优先级诊断，不确认复位期间信用流入属于生产合法域。禁止把脉冲误计为补信用；完成释放后探测与身份残留检查。状态 `active`，证据 `gap`。

12. `SC-OPEN-PROTOCOL`，对应 `OPEN-PROTOCOL-01 / CK-OPEN-PROTOCOL`。待协议与接口负责人提供当前基线版本化条款后，依据真实 producer 编码构造状态、信用、字段和并发历史，并配套会触发代表性错误算法的对照。当前没有可用 expected 或合法域；oracle 必须来自启动时提供的独立协议，不得由 RTL 自证。完成条件为每条规则绑定版本、身份、单位、字段宽度和实际正反比较。状态 `deferred`，证据 `gap`；缺资料会阻断合法域和 `P-READY/P-POOL/P-FLIT` 独立判定。

13. `SC-OPEN-PARENT`，对应 `OPEN-PARENT-01 / CK-OPEN-PARENT`。待父级与对端负责人提供当前实例连接、消费者切片和采样合同后，在真实集成层驱动普通、空 flit、停顿及在途复位，追踪系统事务身份至目标接受与响应终态。本叶端没有对应观察端口。oracle 必须由同基线父级、消费者和协议条款共同给出；完成条件为逐身份消费、接受、响应和跨复位归宿结清。状态 `deferred`，证据 `gap`；缺集成观察会阻断系统完成义务。

14. `SC-OPEN-RESET`，对应 `OPEN-RESET-01 / CK-OPEN-RESET`。待复位与集成负责人提供系统复位合同及四态观察能力后，分别安排上电、两沿间断言、复位与上升沿同刻、释放以及消费者恢复采样。采四态控制、原始载荷、父级无效窗门控和首个真实消费者采样沿。oracle 为独立系统复位合同，不能用二值稳定窗替代。完成条件为每个调度相位及在途归宿均有合同、真实波形和消费者检查。状态 `deferred`，证据 `gap`；缺系统和四态资料会阻断释放与无效窗判定。

15. `SC-OPEN-EXEC`，对应 `OPEN-EXEC-01 / CK-OPEN-EXEC`。后续执行阶段必须按登记配方构建当前 RTL，运行冒烟、定向、稳定全量和必要负对照，并采集精确 nodeid、实际种子、结果状态、功能覆盖及原始 188 行 RTL 行覆盖。当前阶段没有构建、运行、覆盖或签名回执，不能填写任何通过结论。oracle 为该轮新结果与独立输入/构建绑定；完成条件为当前同轮证据、完成义务和残余审查结清。状态 `deferred`，证据 `gap`。

## 来源映射与残余

当前没有启动时提供的功能源文档，故不虚构逐行源文档映射。候选行为来源只指向当前输入 RTL 和设计规格：

| 当前 RTL 来源 | 设计要求与检查点 | 场景承接 |
| --- | --- | --- |
| `inputs/rtl/Decoupled2LCredit.sv#L87-L93` | `P-READY / CK-READY` 的旧余额、状态、valid 与 ready 候选关系 | `SC-READY`、`SC-WAIT-FIRST-CREDIT` |
| `inputs/rtl/Decoupled2LCredit.sv#L87-L111` | `P-POOL / CK-POOL` 的流入、发送、净额、状态屏蔽和四位更新 | `SC-POOL-NET-LAST`、`SC-POOL-STATE-MASK`、`SC-POOL-WRAP-DIAG` |
| `inputs/rtl/Decoupled2LCredit.sv#L91-L96,L110-L147` | `P-FLIT / CK-FLIT` 的普通/空选择、29 字段打包、原始载荷保持和 flitpend | `SC-FLIT-FIELDS-SEQUENCE`、`SC-FLIT-EMPTY-ORDINARY`、`SC-FLIT-QUIET` |
| `inputs/rtl/Decoupled2LCredit.sv#L97-L113,L114-L147` | `P-RESET / CK-RESET` 的异步控制清零、原始载荷无直接复位、释放与首沿候选 | `SC-RESET-ASYNC`、`SC-RESET-RECOVER`、`SC-RESET-INGRESS-DIAGNOSTIC` |
| `ut_project/docs/spec/design/decoupled2_l_credit.md` 的 OPEN 条款 | 独立协议、父级、系统复位和当前执行证据缺口 | `SC-OPEN-PROTOCOL`、`SC-OPEN-PARENT`、`SC-OPEN-RESET`、`SC-OPEN-EXEC` |

当前残余包括：没有独立协议 oracle；没有父级和消费者观察；没有四态与同刻复位能力；没有当前基线执行证据。功能覆盖仍须守 `COVERAGE-POLICY.json` 的每个正权重 group、point、cross 默认 100%，原生覆盖仍须 line 99%、branch 99%、toggle 90%，并另满足当前原始 188 行 RTL 行覆盖率严格大于 60%。不得以本阶段规划、缺口登记、标签或未来覆盖命中代替真实运行、独立判据和完成义务。

## 功能覆盖检查与采样入口

`ut_project/coverage.py` 保留 5 个正式组、12 个覆盖点和 45 个显式 bin，默认目标均为 100%；未设置降低目标、忽略项或非正权重，也没有删减既有分箱。既有并发与状态组合已由受限的显式 bin 表达，当前不另加无来源的笛卡尔交叉。

正式组采用事务快照采样：`Execution` 持有唯一输入驱动和 `SamplingMonitor(RisingEdge(clock))`，`CreditAgent._snapshot` 在上升沿前和沿后读取全部相关端口；异步复位另用 `CombStable` 取断言/释放稳定快照。`CreditAgent._record` 将同一份冻结记录交给 `CreditCoverage.consume`，由后者依据真实前史计算派生属性并调用正式组的 `sample()`，同时在相同消费路径调用 `CreditChecker.compare`；`CreditChecker.finish` 结清逐 UID 完成义务。这里不把组直接绑定给 `Execution(coverage=...)`，因为覆盖类别依赖跨拍信用历史、请求身份和比较结果，不能由单个端口电平独立判定。`COVERAGE_CHECKS` 与 `validate_group_traceability()` 只维护静态关联，不产生运行信用。

| 检查点 | 正式组与覆盖点 | 合法激励与场景 | 真实采样入口 | 比较与完成义务 | 证据边界 |
| --- | --- | --- | --- | --- | --- |
| `CK-READY` | `ready`：`admission`、`first_credit` | `SC-READY`、`SC-WAIT-FIRST-CREDIT` 的复位后旧余额、四状态 valid 与首信用保持序列 | 上升沿前后快照经 `CreditAgent._record -> CreditCoverage.consume -> ready.sample` | `CreditChecker.compare` 比较沿前 ready/沿后 flitv 并报告 `CK-READY`；`finish` 对账生产者 UID | 候选准入规则为 inferred；bin 命中不替代比较 |
| `CK-POOL` | `pool`：`credit_events`、`masked_ingress`、`last_credit`、`wrap_probe` | `SC-POOL-NET-LAST`、`SC-POOL-STATE-MASK`、`SC-POOL-WRAP-DIAG`、`SC-FLIT-EMPTY-ORDINARY` 的只收、只发、并发、状态屏蔽、末份和 15 上界诊断 | 上升沿前后快照经 `CreditAgent._record -> CreditCoverage.consume -> pool.sample` | 同一回调中的 `CreditChecker.compare` 核对有限事件账；用例完成排空和额外请求探针 | 余额由观察事件间接推导；回绕只作端口诊断，协议额度仍 OPEN |
| `CK-FLIT` | `flit`：`ordinary_fields`、`field_patterns`、`state_3_send`、`quiet` | `SC-FLIT-FIELDS-SEQUENCE`、`SC-FLIT-EMPTY-ORDINARY`、`SC-FLIT-QUIET` 的普通、空、静默与字段差异序列 | 上升沿前后快照经 `CreditAgent._record -> CreditCoverage.consume -> flit.sample` | `CreditChecker.compare` 核对 `flitv`、完整 162 位载荷和每沿预期；`finish` 结清接受身份 | 29 字段语义与空 flit 协议为 inferred/open；字段布局由独立输入与错误对照检查 |
| `CK-RESET` | `reset`：`reset_window`；`recovery`：`recovery` | `SC-RESET-ASYNC`、`SC-RESET-INGRESS-DIAGNOSTIC`、`SC-RESET-RECOVER` 的两沿间断言、保持沿、释放、复位内信用和恢复请求 | `CreditAgent.set_reset/cycle -> CreditAgent._record -> CreditCoverage.consume -> reset.sample/recovery.sample` | `CreditChecker.compare` 比较异步/保持沿控制与载荷；`finish` 结清取消和完成 UID | 只覆盖二值稳定窗；四态、同刻竞争、系统屏蔽与原始载荷消费者语义仍 OPEN |
| `CK-OPEN-PROTOCOL` | 无正式组、无 bin；仅 `EVIDENCE_GAPS` | `SC-OPEN-PROTOCOL`，待版本化独立协议条款 | 不采样、不产生覆盖信用 | 缺独立 oracle，当前无完成检查 | 缺协议时不得从 RTL 自证 |
| `CK-OPEN-PARENT` | 无正式组、无 bin；仅 `EVIDENCE_GAPS` | `SC-OPEN-PARENT`，待同基线父级与消费者连接和合同 | 不采样、不产生覆盖信用 | 叶端无目标接受、响应或在途归宿端口 | 缺父级/消费者证据时保持 OPEN |
| `CK-OPEN-RESET` | 无正式组、无 bin；仅 `EVIDENCE_GAPS` | `SC-OPEN-RESET`，待系统复位合同和四态设施 | 不采样、不产生覆盖信用 | 二值稳定窗不能覆盖上电、同刻和释放竞争 | 缺系统复位与消费者屏蔽证据时保持 OPEN |
| `CK-OPEN-EXEC` | 无正式组、无 bin；仅 `EVIDENCE_GAPS` | `SC-OPEN-EXEC`，待当前基线受管构建、真实节点、稳定全量和同轮覆盖审查 | 不采样、不产生覆盖信用 | 定义与辅助自检不替代当前签名运行回执 | 当前阶段未执行真实用例，不能宣称行为或覆盖通过 |

本阶段只完成覆盖定义、合法激励/采样相位关联和事务路径接线；后续环境自检与真实用例阶段必须用实际 `RunToffee` 报告核对正式组采样、字段比较和完成义务。

## 结构化验证合同

```yaml
kind: verification
dut: decoupled2_l_credit
behavior_matrix:
  - scenario: SC-READY
    outcome: P-READY 的旧余额、状态、valid 与 ready 候选
    status: gap
    reason: 独立状态许可、producer 保持和准入规则未提供；当前只能作 RTL characterization
  - scenario: SC-WAIT-FIRST-CREDIT
    outcome: P-READY 的等待、首信用沿与下一允许沿
    status: gap
    reason: 首信用生效相位和 producer 保持合同未确认
  - scenario: SC-POOL-NET-LAST
    outcome: P-POOL 的同沿净额、只收只发与最后一份消费
    status: gap
    reason: 本地信用算法来源为 inferred，授还资格、额度与并发许可未确认
  - scenario: SC-POOL-STATE-MASK
    outcome: P-POOL 的状态 0 保留余额与状态 1 屏蔽入口并累计
    status: gap
    reason: 状态编码及可达轨迹没有独立合同，内部余额只能通过有限排空间接观察
  - scenario: SC-POOL-WRAP-DIAG
    outcome: P-POOL 的四位上界回绕诊断
    status: gap
    reason: 15 份前态可达性、饱和或回绕规则和协议许可均无独立依据
  - scenario: SC-FLIT-FIELDS-SEQUENCE
    outcome: P-FLIT 的连续普通发送、顺序及 29 字段固定映射
    status: gap
    reason: 输入字段可独立保存并可自检比较路径，但字段协议语义和消费者精度未确认
  - scenario: SC-FLIT-EMPTY-ORDINARY
    outcome: P-FLIT 的状态 3 普通全零载荷与空 flit 分类
    status: gap
    reason: 普通与空选择、空 flit 语义和首信用不旁路均由 RTL 推导，缺少协议条款
  - scenario: SC-FLIT-QUIET
    outcome: P-FLIT 的静默无发送、原始载荷保持与 flitpend 保持
    status: gap
    reason: 无额外发送可由输入历史对账，原始载荷保持和 flitpend 语义仅为 inferred
  - scenario: SC-RESET-ASYNC
    outcome: P-RESET 的两沿间异步清零与原始载荷诊断
    status: gap
    reason: 局部二值规则由 RTL 推断，系统复位、四态及消费者无效窗合同缺失
  - scenario: SC-RESET-RECOVER
    outcome: P-RESET 的释放首沿、首信用与恢复请求
    status: gap
    reason: 首信用时序和跨复位信用同步尚无独立规则
  - scenario: SC-RESET-INGRESS-DIAGNOSTIC
    outcome: P-RESET 的复位内信用脉冲优先级诊断
    status: gap
    reason: 只能表征复位优先候选，不能确认复位期间授信属于生产合法域
  - scenario: SC-OPEN-PROTOCOL
    outcome: OPEN-PROTOCOL-01 的字段、状态、信用与并发规则
    status: gap
    reason: 缺少启动时提供的版本化独立协议，不得从 RTL 自证
  - scenario: SC-OPEN-PARENT
    outcome: OPEN-PARENT-01 的真实消费、目标接受、响应与系统完成
    status: gap
    reason: 缺少同基线父级连接、消费者采样、响应及跨复位终态证据
  - scenario: SC-OPEN-RESET
    outcome: OPEN-RESET-01 的上电、同刻四态、释放与消费者屏蔽
    status: gap
    reason: 缺少系统复位合同、四态设施和真实消费者屏蔽观察
  - scenario: SC-OPEN-EXEC
    outcome: OPEN-EXEC-01 的当前构建、运行、独立判据与覆盖审查
    status: gap
    reason: 当前阶段未执行构建或 DUT，尚无当前基线签名运行与覆盖回执
scenarios:
  - id: SC-READY
    requirement: P-READY
    stimulus: 复位后通过 io_out_lcrdv 输入历史建立零或一份旧信用；producer 在 io_in_valid=1 时稳定驱动 29 个字段，父级在两上升沿之间驱动 io_state_state 为 0、1、2、3；沿前采 ready/valid/state/lcrdv，沿后采 flitv。
    expected: "候选且未执行：仅旧信用非零且状态为 2 或 3 时 io_in_ready 为高；普通请求在非复位上升沿前 valid 与 ready 同时为高时接受并在该沿后登记一次；首信用不旁路。来源为设计规格 inferred。身份为输入侧独立序号，单位为一次上升沿交接，粒度为 ready、flitv 与请求身份。"
    oracle: 输入历史和采样沿可由测试计划独立核对；准入规则不是独立 oracle，仅能作 characterization。
    completion: 每个状态边界均比较沿前 ready/valid 与沿后 flitv，逐身份核对恰好一次登记，并在有限窗末尾确认无漏发、重复或额外发送。
    status: active
  - id: SC-WAIT-FIRST-CREDIT
    requirement: P-READY
    stimulus: 复位后在 io_state_state=2 保持固定请求且先给一个无流信用沿；随后在一个非复位上升沿前驱动 io_out_lcrdv=1，下一沿撤去并保持请求，直至下一允许沿；沿前采 ready/valid/lcrdv，沿后采 flitv。
    expected: "候选且未执行：零余额等待沿和首信用沿均无接受与发送；首信用沿后仅形成一份旧余额，下一允许沿才接受并同沿登记。来源为设计规格 inferred。身份为固定输入侧序号，单位为一份信用和一次上升沿，粒度为握手、flitv 与登记身份。"
    oracle: 输入身份、沿号与信用脉冲可由测试计划独立核对；信用生效相位为 OPEN，不能作为独立协议预期。
    completion: 分别结清等待沿、首信用沿和下一允许沿，确认没有提前接受或发送，并在窗口末尾检查该身份仅完成一次。
    status: active
  - id: SC-POOL-NET-LAST
    requirement: P-POOL
    stimulus: 从可重建的小额旧余额开始，在 io_state_state=2 安排只流入、只普通发送、无事件、同沿流入与发送及最后一份发送；沿前采 lcrdv/state/valid/ready，沿后采 flitv/flitpend，再以无新流入请求做耗尽探针。
    expected: "候选且未执行：状态非零的信用流入在无发送时加一，发送在无合格流入时减一，同沿合格流入与发送净额为零，最后一份后耗尽且不再发送。来源为设计规格 inferred。身份为输入侧序号，单位为单份本地信用，粒度为每上升沿事件和有限排空次数。"
    oracle: 独立输入事件账和身份顺序可核对；余额算法与授还许可不是独立 oracle，仅能作 characterization。
    completion: 固定事件序列逐沿对账，完成末份发送后的额外请求探测，确认没有多计、少计、下溢或额外发送。
    status: active
  - id: SC-POOL-STATE-MASK
    requirement: P-POOL
    stimulus: 先在 io_state_state=2 建立已知小额余额；切到 0 给一次 io_out_lcrdv=1，再切到 1 给一次信用流入；父级保持各状态并观察 ready/flitv，之后回状态 2 用有限不同字段请求排空。
    expected: "候选且未执行：状态 0 和 1 均屏蔽入口与发送；状态 0 忽略流入但保留旧余额，状态 1 可累计余额；返回状态 2 后的发送次数反映保留与累计结果。来源为设计规格 inferred。身份为输入侧序号，单位为一份信用，粒度为每阶段沿后输出和有限排空次数。"
    oracle: 输入沿和字段可独立保存；状态编码、轨迹及余额更新没有独立合同，只能作端口 characterization。
    completion: 对账状态 0 屏蔽窗、状态 1 累计窗和返回状态 2 的完整排空，确认没有清余额、提前开放或额外发送。
    status: active
  - id: SC-POOL-WRAP-DIAG
    requirement: P-POOL
    stimulus: 通过 15 次输入信用沿构造四位表示上界余额；两组分别施加一次只流入沿和一次同沿流入与普通发送，随后停止流入并排空，末尾给无流入请求探针。
    expected: "候选且未执行：只流入组从 15 回绕到 0，同沿流入与发送组保持 15；该结果只表示四位端口表示，不证明协议额度。来源为设计规格 inferred。身份为输入侧序号，单位为一份信用，粒度为一次沿事件和有限排空次数。"
    oracle: 输入事件可独立计数；回绕规则仅为 RTL characterization，合法额度与饱和要求为 OPEN。
    completion: 两组分别完成排空次数、耗尽状态和额外请求探针核对，并保留诊断标签，不把回绕判作生产合法。
    status: active
  - id: SC-FLIT-FIELDS-SEQUENCE
    requirement: P-FLIT
    stimulus: 预置至少两份信用，在相邻允许上升沿连续送两笔 29 字段差异化普通请求，包含全零和非零字段边界模式；每沿沿前冻结完整字段，沿后采 io_out_flitv 与 io_out_flit。
    expected: "候选且未执行：每个输入身份恰好同沿登记一次，162 位输出逐位等于设计规格固定 29 字段映射，连续请求保持输入顺序。来源为输入字段独立保存和设计规格 inferred 映射。身份为独立序号而非 txnID，单位为每笔请求，粒度为 29 字段与 162 位。"
    oracle: 输入字段、身份和顺序可独立保存，比较设施可用错位、交换和截断负对照自检；字段协议语义与消费者精度不是独立 oracle。
    completion: 两笔以上请求逐身份逐字段结清，确认相邻沿无错拍、漏发、重复或旧值冒充，并在有限窗末尾做静默探测。
    status: active
  - id: SC-FLIT-EMPTY-ORDINARY
    requirement: P-FLIT
    stimulus: 在 io_state_state=3 且旧余额非零时成对驱动 io_in_valid=1 且 29 字段全零的普通请求，以及 io_in_valid=0 的空事件；另在零余额状态配首信用沿和下一允许沿；沿前记录输入历史，沿后采 ready、flitv、flitpend 与载荷。
    expected: "候选且未执行：普通全零请求保留输入身份并登记零载荷；无请求空事件登记全零载荷且无普通身份；零余额首信用沿不发送。来源为设计规格 inferred。身份为普通输入序号或无 producer 身份的空事件，单位为一次发送和一份信用，粒度为单沿与 162 位。"
    oracle: 输入历史可独立区分普通零载荷与空事件；普通/空选择、空 flit 合法性和首信用规则为 inferred/open。
    completion: 每沿只结清普通、空或静默一种类别，确认两类互斥，并核对信用后果和后续普通身份恢复。
    status: active
  - id: SC-FLIT-QUIET
    requirement: P-FLIT
    stimulus: 先以普通请求发送已知非零载荷；随后在 io_state_state=2、io_in_valid=0、io_out_lcrdv=0 保持至少两个非复位上升沿；最后发送字段不同的新普通身份；每沿沿后采 flitv、flit 和 flitpend。
    expected: "候选且未执行：静默沿 io_out_flitv=0，io_out_flit 保持上一写入值仅作诊断，io_out_flitpend 在首个非复位沿后保持为高。来源为设计规格 inferred。身份为前一身份及后继身份，单位为每沿，粒度为 flitv、原始 162 位和 flitpend。"
    oracle: 无新输入事件和后续身份由输入历史独立记录；无效载荷保持与 flitpend 语义为 inferred，消费者屏蔽为 OPEN。
    completion: 静默窗逐沿确认无额外有效，后继身份恰登记一次，并记录原始载荷与 flitpend 观察而不赋予协议通过含义。
    status: active
  - id: SC-RESET-ASYNC
    requirement: P-RESET
    stimulus: 空闲组先补足旧信用；非空组先登记已知 162 位载荷并保留信用。两组均在两个上升沿之间断言 reset=1，等待传播稳定，跨至少一个上升沿保持，再在远离上升沿处分相释放；记录断言前和稳定后的 ready、flitpend、flitv、flit。
    expected: "候选且未执行：稳定异步窗内本地信用、flitpend 和 flitv 清零，ready 随零余额落低；原始 flit 在稳定无时钟沿窗保持仅作诊断；复位保持沿不登记输入。来源为设计规格 inferred。身份为复位前史标记，单位为异步调度窗，粒度为控制与原始载荷。"
    oracle: 二值窗口前后的端口快照可独立记录；复位规则和原始载荷保持不是独立协议 oracle，同刻四态与系统屏蔽为 OPEN。
    completion: 空闲、非空、断言稳定、跨沿保持和分相释放分别结清，确认复位保持沿无接受或发送。
    status: active
  - id: SC-RESET-RECOVER
    requirement: P-RESET
    stimulus: 复位释放后保持 io_state_state=2；无补信用组持续送固定请求；补信用组在首非复位沿驱动 io_out_lcrdv=1，下一沿撤去并继续请求；另设未受第二次复位的控制组。沿前采 reset/state/valid/lcrdv，沿后采 ready/flitv/flitpend。
    expected: "候选且未执行：释放不自行发送，首非复位沿只置 flitpend；无补信用组继续阻塞；补信用沿不旁路，下一允许沿登记新身份。来源为设计规格 inferred。身份为新 producer 序号，单位为一份信用和一次沿，粒度为控制、握手和登记。"
    oracle: 输入沿、身份和控制组可独立记录；首信用时序及跨复位信用同步为 inferred/open。
    completion: 无补信用、首信用、下一允许沿和控制组分别结清，确认没有自行发送、丢失首信用或提前登记。
    status: active
  - id: SC-RESET-INGRESS-DIAGNOSTIC
    requirement: P-RESET
    stimulus: 在 reset 稳定为高时，于 io_state_state=2 的一个上升沿驱动 io_out_lcrdv=1，释放前撤去；释放后在无新信用条件下送固定请求并观察有限探测窗。
    expected: "候选且未执行：复位分支优先，复位内信用脉冲不保留；释放后无新授信时不接受、不发送。来源为设计规格 inferred。身份为诊断信用脉冲和探测请求序号，单位为单沿流入，粒度为复位控制和后续握手。"
    oracle: 输入脉冲和探测身份可独立记录；复位优先级仅作 characterization，复位期间授信是否合法为 OPEN。
    completion: 完成复位保持沿观察和释放后无新信用的有限探针，确认没有残留信用或额外发送。
    status: active
  - id: SC-OPEN-PROTOCOL
    requirement: OPEN-PROTOCOL-01
    stimulus: 协议与接口负责人提供当前基线版本化条款后，按真实 producer 字段、状态、信用额度和并发许可构造合法历史及可区分错误控制。
    expected: "来源待补独立协议条款；必须绑定版本、状态轨迹、信用单位与额度、字段语义、空 flit 和 flitpend 规则；当前没有协议 expected。"
    oracle: 缺少启动时提供的独立协议，不得从当前 RTL 生成答案。
    completion: 每条约束绑定独立条款、真实合法激励和能区分代表性错误算法的实际比较。
    status: deferred
    reason: 协议及接口负责人需提供版本化字段、状态和信用合同，影响合法域与 P-READY/P-POOL/P-FLIT 判定。
  - id: SC-OPEN-PARENT
    requirement: OPEN-PARENT-01
    stimulus: 父级、对端和集成负责人提供当前实例连接及消费者合同后，在真实集成层驱动普通、空 flit、停顿和在途复位，追踪系统事务身份。
    expected: "来源待补同基线父级、消费者和协议合同；身份为系统事务身份，单位为目标接受与响应事务，粒度按真实消费者切片、采样和终态定义。"
    oracle: 叶端没有远端接受、响应、取消或进展端口，必须由集成层独立观察。
    completion: 逐身份结清字段消费、目标接受、响应和跨复位在途归宿，并保留停顿与取消边界。
    status: deferred
    reason: 父级及对端负责人需提供真实连接、消费者切片与采样、响应和事务终态证据。
  - id: SC-OPEN-RESET
    requirement: OPEN-RESET-01
    stimulus: 复位与集成负责人给出系统复位和门控合同后，分别安排上电、两沿间断言、复位与上升沿同刻、释放及消费者恢复采样。
    expected: "来源待补系统复位合同和四态观察规则；身份为复位调度窗，单位为断言或释放相位，粒度为四态控制、原始载荷、父级屏蔽和首个消费者采样沿。"
    oracle: 当前只有二值稳定异步窗，不能推断上电、同刻竞争或四态传播。
    completion: 各相位均取得独立合同、真实四态波形、父级屏蔽和消费者采样检查。
    status: deferred
    reason: 缺系统复位合同、四态设施和真实消费者无效窗观察，影响释放和原始载荷判定。
  - id: SC-OPEN-EXEC
    requirement: OPEN-EXEC-01
    stimulus: 后续执行阶段按登记配方构建当前 RTL，运行冒烟、定向、稳定全量及设施负对照，并使用本工作区新结果目录。
    expected: "来源为后续同轮真实回执；身份为构建指纹、精确 nodeid、实际种子和 run，粒度为逐例结果、独立比较、完成义务、功能覆盖及原始 RTL 行覆盖。当前无当前基线执行结果。"
    oracle: 必须由当前基线受管构建、真实 DUT 运行、独立判据对照和同轮原生覆盖共同形成，不能沿用历史收据或旧包。
    completion: 所有必验节点和完成义务逐项复核，保留真实 FAIL、ERROR、XFAIL、SKIP、UNCERTAIN 和 OPEN，并审查同轮覆盖率与残余。
    status: deferred
    reason: 当前阶段只维护规格，执行、覆盖与证据审查由后续授权阶段承接。
```
