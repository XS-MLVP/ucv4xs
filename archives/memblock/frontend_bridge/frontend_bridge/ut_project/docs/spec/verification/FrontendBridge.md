
# FrontendBridge 验证规格

## 范围、依据状态与硬件事务约定

- 本次 DUT：`FrontendBridge`（顶层 `FrontendBridge/FrontendBridge.sv`，三路缓冲 `icache`/`icachectrl`/`instr_uncache`，每路 A/D 两方向）。`document_mode=derive`、`documents={}`，启动时未提供独立接口/协议/时序文档；本规格所有要求的 basis 仍为 `inferred` 或 `open`，没有 `confirmed` 独立来源，不得把 RTL 或本轮文档当作独立正确性证明。
- 本阶段只定义行为类别、合法边界、历史、响应结果域、场景与独立预期/完成义务；`behavior_matrix` 的 `planned` 是待执行计划，不是已执行结论。未执行场景不填写 pass/fail；独立判据或观察不足保留 `gap`，不扩大非法激励，不删除难验行为。
- 硬件事务约定（均按端口信号，不引用测试 API 名）：
  - A 接受：`reset=0` 且 `posedge clock` 沿前 `auto_<path>_in_a_valid && auto_<path>_in_a_ready` 为唯一接受事件（valid/ready 握手，单周期事件）；`ready=0` 时上游必须保持 valid 与 payload，不得假设已接受。
  - A 交付：对应 `auto_<path>_out_a_valid && auto_<path>_out_a_ready` 的 `posedge clock` 沿前为交付事件；`out_a_ready=0` 为保持电平背压，期间 `out_a_valid` 与全部导出 payload 必须逐拍不变。
  - D 接受：`reset=0` 且 `posedge clock` 沿前 `auto_<path>_out_d_valid && auto_<path>_out_d_ready` 为唯一接受事件（valid/ready 握手）。
  - D 交付：`auto_icachectrl_in_d_valid && auto_icachectrl_in_d_ready` 的 `posedge clock` 沿前为 ICacheCtrl 交付事件；`in_d_ready=0` 为保持电平背压。`auto_icache_in_d_*` 与 `auto_instr_uncache_in_d_*` 无 `in_d_ready` 端口，只在每拍 `posedge clock` 沿前采样 `in_d_valid` 与导出 payload，按候选前提（内部第二级恒接受）逐拍观察，不声称支持外部反压。
  - 字段采样：透传/固定字段在对应输出有效且发生握手（ICacheCtrl）或逐拍有效（无 ready 通路）的沿前采样；固定字段是输出有效时的稳定值，不是单拍组合脉冲。
  - 复位：顶层 `reset` 为高有效异步输入电平；其生效沿、在途取消范围与释放后行为未获独立合同（FBR-INT-04 open），只登记探测场景为 deferred/gap。
  - 容量：每路每方向候选容量 4（两条 2 深 Queue2 串联的 RTL 推断）；满时 ready 组合拉低为 0，同拍读写边界按真实握手沿记账，不预设独立合同之外的固定延迟。
  - 上游/下游接口角色：单元测试代驱的上游请求生产者与下游响应生产者仅提供端口级合法事务；上游取指/仲裁/L2 整机行为不是本层观察对象，也不作为本层 expected。
  - 基础 API 最小合法事务与独立判据：最小合法事务取全部导出字段位于位宽内、默认全零基线的组合（零值只在端口位宽域内合法，不声称 TL 语义合法）；未知字段、缺失字段或越界值必须在构造边界被拒绝，不得以默认零补齐缺字段。独立 expected 只由接受时导出输入字段快照与固定字段规则表/透传映射（inferred）推导，或由固定常量/保持性质判定，不读取 DUT 内部队列、RAM、指针或实际输出来生成答案；未导出字段仍按 OBS 缺口不比较。

## 行为划分、等价类与抽样理由

| 维度 | 等价类/合法边界 | 合并或拆分依据 | 可区分正确/错误的样本 |
|---|---|---|---|
| 路径 | icache / icachectrl / instr_uncache | 三路独立端口、字段宽度与固定字段不同，必须分路；跨路样本用唯一身份区分串路 | 三路唯一身份并发与单路满/停顿隔离 |
| 方向 | A 请求 / D 响应 | 独立缓冲与不同固定/透传字段；同拍并发用于独立性 | A/D 交错与同时背压相位 |
| 前态/历史 | 空、1..3 在途、候选满 4、同拍入出、背压 1 拍/多拍、复位空/在途 | 改变可观察 ready/valid 与顺序义务；复位为 open | 满时继续 valid、同拍读写、背压恢复、复位前后对比 |
| 身份/字段 | 唯一 address/source/mask/data/user 位组合；逐字段变化与 walking pattern | 固定字段与透传字段分离；错接/截断/移位/常量错误可区分 | 多条互异身份、bit-lane 变化、输入变化时固定字段不变 |
| 响应结果域 | 正常完成、背压保持与恢复、容量满/同拍边界、导出透传保持、导出固定生成、复位清理/取消(open)、并发独立、观察缺口、上层出域、独立错误响应(na) | 按合同适用性分类，不给无错误端口 DUT 强加错误响应 | 每格对应独立账本或明确 gap/out-of-domain/na 处置 |
| 大空间抽样 | 256-bit data 等全值域不做全笛卡尔积；定向覆盖身份唯一、bit-lane、字段边界值、不同背压相位、路径×方向并发 | 有限矩阵逐格处置，未展开值域不是功能 gap；TL 合法编码域未确认前不用非法编码作反例 | 以独立账本比较导出字段与顺序，不靠用例名声称覆盖 |

## 类别 × 结果域矩阵

下表状态只使用 `planned`（计划，不是 PASS）、`gap`（缺独立判据或观察）、`na`（不适用）与 `out-of-domain`（上层承接）；详细 reason 见“缺口、出域与未分类项”及 YAML 的 `behavior_matrix`。

| 行为族 × 结果域 | 正常保序交付 | 背压保持与恢复 | 容量满/同拍边界 | 字段保持/固定生成 | 复位清理/取消 | 并发独立 | 观察缺口 | 上层出域/错误响应 |
|---|---|---|---|---|---|---|---|---|
| G-A-TRANSPORT | planned (S-A-SINGLE, S-A-BURST) | planned (S-A-BACKPRESSURE) | planned (S-CAPACITY-A, S-CAPACITY-SAME-CYCLE) | planned (S-A-FIELDS, S-FIXED-ICACHE-A, S-FIXED-INSTRUNCACHE-A) | gap (S-RESET-EMPTY, S-RESET-INFLIGHT) | planned (S-INDEPENDENCE-AD, S-INDEPENDENCE-STALL) | gap (S-A-FIELDS 未导出字段) | out-of-domain (S-OOD-TL-LEGALITY) |
| G-D-TRANSPORT | planned (S-D-SINGLE, S-D-BURST) | planned (S-D-BACKPRESSURE-ICACHECTRL, S-D-NOREADY) | planned (S-CAPACITY-D-ICACHECTRL)；gap (ICache/InstrUncache D 满边界) | planned (S-D-FIELDS, S-FIXED-ICACHECTRL-D) | gap (S-RESET-EMPTY, S-RESET-INFLIGHT) | planned (S-INDEPENDENCE-AD, S-INDEPENDENCE-STALL) | gap (S-D-FIELDS, S-D-NOREADY) | out-of-domain (S-OOD-PAIRING)；na (S-D-FIELDS 独立错误响应) |
| G-FIXED-FIELDS | planned (S-FIXED-ICACHE-A, S-FIXED-INSTRUNCACHE-A, S-FIXED-ICACHECTRL-D) | planned (S-FIXED-ICACHE-A, S-FIXED-INSTRUNCACHE-A, S-FIXED-ICACHECTRL-D) | na（容量边界不改变固定字段规则，由 G-CAPACITY 覆盖） | planned (S-FIXED-ICACHE-A, S-FIXED-INSTRUNCACHE-A, S-FIXED-ICACHECTRL-D) | gap (S-RESET-EMPTY, S-RESET-INFLIGHT) | na（固定字段生成不引入跨路耦合，独立性由 G-INDEPENDENCE 覆盖） | gap (未导出固定字段) | out-of-domain (S-OOD-TL-LEGALITY) |
| G-RESET | gap (S-RESET-EMPTY, S-RESET-INFLIGHT) | gap (S-RESET-INFLIGHT) | gap (S-RESET-INFLIGHT) | gap (S-RESET-EMPTY, S-RESET-INFLIGHT) | gap (S-RESET-EMPTY, S-RESET-INFLIGHT) | gap (S-RESET-EMPTY, S-RESET-INFLIGHT) | gap (S-RESET-EMPTY, S-RESET-INFLIGHT) | out-of-domain (S-OOD-FETCH-CANCEL) |
| G-INDEPENDENCE | planned (S-INDEPENDENCE-AD) | planned (S-INDEPENDENCE-STALL) | planned (S-INDEPENDENCE-STALL) | planned (S-INDEPENDENCE-AD) | gap (S-RESET-EMPTY, S-RESET-INFLIGHT) | planned (S-INDEPENDENCE-AD, S-INDEPENDENCE-STALL) | gap (共用 OBS 观察缺口) | out-of-domain (S-OOD-INTEGRATION) |
| G-CAPACITY | planned (S-CAPACITY-A, S-CAPACITY-D-ICACHECTRL) | planned (S-CAPACITY-A, S-CAPACITY-D-ICACHECTRL, S-CAPACITY-SAME-CYCLE) | planned (S-CAPACITY-A, S-CAPACITY-D-ICACHECTRL, S-CAPACITY-SAME-CYCLE)；gap (无 ready D 满边界) | na（容量不改变字段映射，字段由 G-A/G-D 覆盖） | gap (S-RESET-INFLIGHT) | planned (S-INDEPENDENCE-STALL) | gap (无 ready D 容量/反压观察缺口) | out-of-domain (S-OOD-INTEGRATION) |

## 独立 oracle、观察点与负对照

| oracle / 判据 | 适用场景/要求 | 独立来源与适用范围 | 限制/待确认 |
|---|---|---|---|
| 每路独立输入 FIFO 账本 | S-A-*、S-D-*、S-CAPACITY-*、S-INDEPENDENCE-*（FBR-INT-01/02/05/06/07/08/09/10） | 仅从 DUT 端口握手沿保存导出输入快照并按序出账；expected 来自输入历史与 valid/ready 合同（inferred） | 无 confirmed 独立接口文档；不读 DUT 内部 Queue/RAM/指针；未导出字段不比较 |
| 逐拍稳定性比较器 | S-A-BACKPRESSURE、S-D-BACKPRESSURE-ICACHECTRL、S-INDEPENDENCE-STALL（FBR-INT-08/10/05） | 比较 ready=0 窗口相邻拍 valid 与全部导出 payload | 仅适用于保持电平背压通道；无 ready 通路只逐拍对账 |
| 固定字段规则表 | S-FIXED-*（FBR-INT-03） | 来自 ICacheBuffer.sv / InstrUncacheBuffer.sv / ICacheCtrlBuffer.sv 与 MemBlock.scala 常量观察，inferred | 非独立 TL 合同；未导出 mask/data/opcode/size/source 不比较 |
| 三路独立账本对照 | S-INDEPENDENCE-*（FBR-INT-05） | 同拍全通道采样后各账本独立记账，检查一路满/停顿不改变其他账本 | 无共享存储/仲裁独立合同；并发边界为候选 |
| reset oracle | S-RESET-*（FBR-INT-04） | 无独立 oracle；RTL 仅 characterization | open，deferred/gap，不计通过 |
| 代表性错误算法与负对照（计划，未执行） | 全部 active | 错误规则：满时覆盖旧条目、丢弃/重复/重排、字段错接/截断、背压撤销 valid 或改 payload、固定字段随输入变化、跨路共用账本；正确算法应与独立账本一致，错误变体应被检查拒绝 | 当前阶段不运行；实现阶段在模型/自检中提供成对控制 |

### 观察精度与 OBS 缺口

- ICache A：顶层导出 opcode/param/size/source/address/user_alias/user_reqSource/corrupt（70b）；内部 mask(32)/data(256) 未导出，OBS-ICA-MASK、OBS-ICA-DATA 保持 gap。
- ICache D：顶层导出 opcode/source/denied/data/corrupt（266b）；内部 param(2)/size(3)/sink(10) 未导出，OBS-ICD-PARAM/SIZE/SINK 保持 gap；无 `auto_icache_in_d_ready`，OBS-IC-IN-D-READY 保持 gap。
- ICacheCtrl A：顶层导出 opcode/size/source/address/mask/data（113b）；内部 param(3)/corrupt(1) 未导出，OBS-ICCA-PARAM、OBS-ICCA-CORRUPT 保持 gap。
- ICacheCtrl D：顶层导出全部 80b；导出固定字段的 TL 语义仍为 inferred（OBS-FIXED-SEMANTICS）。
- InstrUncache A：顶层导出 param/address/user_memPageType_NC/user_memBackType_MM/corrupt（54b）；内部 opcode(4)/size(2)/source(1)/mask(8)/data(64) 未导出，OBS-IUA-* 保持 gap。
- InstrUncache D：顶层导出 source/denied/data/corrupt（67b）；内部 opcode(4)/param(2)/size(2)/sink(1) 未导出，OBS-IUD-* 保持 gap；无 `auto_instr_uncache_in_d_ready`，OBS-IU-IN-D-READY 保持 gap。

## 缺口、出域与未分类项

| 项 | 类型 | 受影响要求/场景 | 缺什么/依据 | 关闭条件/补法 | 承接方 |
|---|---|---|---|---|---|
| 复位空缓冲清理 | gap / deferred | FBR-INT-04，S-RESET-EMPTY | 独立 reset 合同缺失，生效沿/复位期间输出要求/释放后行为 open | 取得设计/接口负责人确认的独立 reset 合同并补成对复位检查 | 设计/接口负责人 |
| 在途复位取消 | gap / deferred | FBR-INT-04，S-RESET-INFLIGHT | 取消范围、生效沿与复位后新事务行为 open | 同上，并定义复位后新旧事务成对比较 | 设计/接口负责人 |
| ICache A 未导出 mask/data | gap | FBR-INT-03/07，S-A-FIELDS，S-FIXED-ICACHE-A | 顶层无导出端口，无合法观察路径 | 取得消费者合同或补导出点后复核 | MemBlock/L2 上层（未确认） |
| ICacheCtrl A 未导出 param/corrupt | gap | FBR-INT-07，S-A-FIELDS | 顶层无导出端口，无合法观察路径 | 同上 | MemBlock/L2 上层（未确认） |
| InstrUncache A 未导出 opcode/size/source/mask/data | gap | FBR-INT-03/07，S-A-FIELDS，S-FIXED-INSTRUNCACHE-A | 顶层无导出端口，无合法观察路径 | 同上 | MemBlock/L2 上层（未确认） |
| ICache D 未导出 param/size/sink | gap | FBR-INT-09，S-D-FIELDS | 顶层无导出端口，无合法观察路径 | 取得消费者合同或补导出点后复核 | 上层消费者（未确认） |
| InstrUncache D 未导出 opcode/param/size/sink | gap | FBR-INT-09，S-D-FIELDS | 顶层无导出端口，无合法观察路径 | 同上 | 上层消费者（未确认） |
| ICache/InstrUncache D 无 in_d_ready | gap | FBR-INT-10，S-D-NOREADY | 无 ready 端口，消费者恒接受前提未独立确认 | 合同确认恒接受或补端口 | 上层消费者（未确认） |
| ICache/InstrUncache D 容量满边界 | gap | FBR-INT-06，S-CAPACITY-D-ICACHECTRL | 无 ready 无法合法制造持续满状态；容量/恒接受前提未独立确认 | 合同确认或补端口后补例 | 上层消费者（未确认） |
| TL 合法输入域与字段合法性 | out-of-domain | FBR-INT-01/02/03/07/09，S-OOD-TL-LEGALITY | 无独立 TL 协议合同 | 由协议 review/上层确认合法域；本层不用非法 TL 编码作功能反例 | TL 协议层/Frontend/MemBlock |
| A/D 请求-响应配对与终结状态 | out-of-domain | FBR-INT-09，S-OOD-PAIRING | 本 DUT 为纯结构桥，无配对/终结逻辑 | 上层承接；本层仅保持导出身份字段 | MemBlock/Frontend |
| Frontend 取指取消合同 | out-of-domain | FBR-INT-04，S-OOD-FETCH-CANCEL | 取指取消属上游取指语义，不属本层复位清理 | 上层取指验证承接；本层 reset 保持 deferred | Frontend/MemBlock |
| L2/MemBlock 集成、总线活性与缓存一致性 | out-of-domain | FBR-INT-05，S-OOD-INTEGRATION | 系统集成/活性/一致性不属本层 | 上层系统验证承接 | MemBlock/L2 上层 |
| 独立错误/故障响应生成 | na | S-D-FIELDS | 无独立错误响应生成逻辑与错误端口；denied/corrupt 仅为透传或固定字段 | 不适用，不作为验证缺口 | 不适用 |

未分类项：三路 A/D 顶层端口与导出字段均已逐项映射到场景或 OBS gap；未导出字段单列 OBS；无其他未分类输入事务族。上游整机行为不属本层观察。

## 检查点与场景对应

| 检查点 | 要求 | 关联场景 |
|---|---|---|
| C-A-TRANSPORT | FBR-INT-01 | S-A-SINGLE, S-A-BURST |
| C-A-FIELDS | FBR-INT-07 | S-A-FIELDS |
| C-A-BACKPRESSURE | FBR-INT-08 | S-A-BACKPRESSURE |
| C-D-TRANSPORT | FBR-INT-02 | S-D-SINGLE, S-D-BURST |
| C-D-FIELDS | FBR-INT-09 | S-D-FIELDS |
| C-D-BACKPRESSURE | FBR-INT-10 | S-D-BACKPRESSURE-ICACHECTRL, S-D-NOREADY |
| C-FIXED-FIELDS | FBR-INT-03 | S-FIXED-ICACHE-A, S-FIXED-INSTRUNCACHE-A, S-FIXED-ICACHECTRL-D |
| C-RESET | FBR-INT-04 | S-RESET-EMPTY, S-RESET-INFLIGHT（deferred/gap） |
| C-INDEPENDENCE | FBR-INT-05 | S-INDEPENDENCE-AD, S-INDEPENDENCE-STALL |
| C-CAPACITY | FBR-INT-06 | S-CAPACITY-A, S-CAPACITY-D-ICACHECTRL, S-CAPACITY-SAME-CYCLE |

## 退出与残余（本阶段）

- 全部 active 场景计划在后续阶段以真实原生 DUT 执行并独立比较；本阶段不填写未执行的 pass/fail。
- FBR-INT-04（S-RESET-EMPTY、S-RESET-INFLIGHT）保持 deferred/gap，取得独立 reset 合同前不计通过；未导出字段与无 ready 通路保持 OBS gap；上层协议/集成项为 out-of-domain，不计入本层通过范围。
- 本规格交付为验证报告的一部分，不等同于完整硬件验收；所有 basis 为 inferred/open，无 confirmed 来源。

```yaml
kind: verification
dut: FrontendBridge
behavior_matrix:
- scenario: S-A-SINGLE
  outcome: A 单条正常保序交付
  status: planned
- scenario: S-A-BURST
  outcome: A 多条连续正常保序交付
  status: planned
- scenario: S-A-FIELDS
  outcome: A 导出透传字段保持
  status: planned
- scenario: S-A-FIELDS
  outcome: A 未导出字段保持（ICache mask/data、ICacheCtrl param/corrupt、InstrUncache opcode/size/source/mask/data）
  status: gap
  reason: 顶层无对应导出端口，无合法观察路径；需消费者合同或补导出点；承接 MemBlock/L2 上层（未确认）；当前保持未证明。
- scenario: S-A-BACKPRESSURE
  outcome: A 背压保持与恢复有序
  status: planned
- scenario: S-D-SINGLE
  outcome: D 单条正常保序交付
  status: planned
- scenario: S-D-BURST
  outcome: D 多条连续正常保序交付
  status: planned
- scenario: S-D-FIELDS
  outcome: D 导出透传字段保持
  status: planned
- scenario: S-D-FIELDS
  outcome: D 未导出字段保持（ICache param/size/sink、InstrUncache opcode/param/size/sink）
  status: gap
  reason: 顶层无对应导出端口，无合法观察路径；需消费者合同或补导出点；承接上层消费者（未确认）；当前保持未证明。
- scenario: S-D-FIELDS
  outcome: 独立错误/故障响应生成
  status: na
  reason: 本 DUT 无独立错误/故障响应生成逻辑与错误端口；denied/corrupt 仅作为透传或固定字段按 FBR-INT-03/09 比较，错误响应结果域不适用。
- scenario: S-D-BACKPRESSURE-ICACHECTRL
  outcome: ICacheCtrl D 背压保持与恢复有序
  status: planned
- scenario: S-D-NOREADY
  outcome: ICache/InstrUncache D 逐拍恒接受观察
  status: planned
- scenario: S-D-NOREADY
  outcome: ICache/InstrUncache D 外部反压能力
  status: gap
  reason: 顶层无 in_d_ready 端口（内部第二级 deq_ready=1 为 RTL 推断），消费者恒接受前提未独立确认；需合同确认或补端口；承接上层消费者。
- scenario: S-FIXED-ICACHE-A
  outcome: ICache A 导出固定字段生成
  status: planned
- scenario: S-FIXED-ICACHE-A
  outcome: ICache A 未导出固定字段 mask/data
  status: gap
  reason: 顶层未导出 mask/data，无合法观察路径；需消费者合同或补导出点；承接 MemBlock/L2 上层（未确认）。
- scenario: S-FIXED-INSTRUNCACHE-A
  outcome: InstrUncache A 导出固定字段生成
  status: planned
- scenario: S-FIXED-INSTRUNCACHE-A
  outcome: InstrUncache A 未导出固定字段 opcode/size/source/mask/data
  status: gap
  reason: 顶层未导出 opcode/size/source/mask/data，无合法观察路径；需消费者合同或补导出点；承接 MemBlock/L2 上层（未确认）。
- scenario: S-FIXED-ICACHECTRL-D
  outcome: ICacheCtrl D 导出固定字段生成
  status: planned
- scenario: S-RESET-EMPTY
  outcome: 空缓冲复位清理
  status: gap
  reason: 复位生效沿、复位期间输出/ready 要求与释放后合同 open，无独立 oracle；取得设计/接口负责人确认的独立 reset 合同后补定向比较；当前不计通过。
- scenario: S-RESET-INFLIGHT
  outcome: 在途条目复位取消
  status: gap
  reason: 取消范围、生效沿与复位后行为 open；取得独立 reset 合同并定义成对检查后关闭；当前不计通过。
- scenario: S-INDEPENDENCE-AD
  outcome: 三路及 A/D 并发独立
  status: planned
- scenario: S-INDEPENDENCE-STALL
  outcome: 单路满/停顿不影响其他路
  status: planned
- scenario: S-CAPACITY-A
  outcome: A 容量满边界与恢复（候选容量 4）
  status: planned
- scenario: S-CAPACITY-D-ICACHECTRL
  outcome: ICacheCtrl D 容量满边界与恢复（候选容量 4）
  status: planned
- scenario: S-CAPACITY-D-ICACHECTRL
  outcome: ICache/InstrUncache D 容量满边界
  status: gap
  reason: 无 in_d_ready 且内部第二级 deq_ready=1 为 RTL 推断，合法流量下无法从顶层制造持续满状态；容量合同与恒接受前提未独立确认，需合同确认或补端口；承接上层消费者。
- scenario: S-CAPACITY-SAME-CYCLE
  outcome: 同拍入出与满/空边界
  status: planned
- scenario: S-OOD-TL-LEGALITY
  outcome: TL 协议合法域与字段语义
  status: out-of-domain
  reason: TL 协议合法性/字段语义由 Frontend/MemBlock/TL 协议层承接；本层无协议检查端口，不用非法 TL 编码作功能反例。
- scenario: S-OOD-PAIRING
  outcome: A/D 请求-响应配对与终结状态
  status: out-of-domain
  reason: 纯结构桥无配对/终结逻辑，属 MemBlock/Frontend 上层；本层仅保持导出身份字段。
- scenario: S-OOD-FETCH-CANCEL
  outcome: Frontend 取指取消合同
  status: out-of-domain
  reason: 取指取消属 Frontend 上游语义，不属本层 reset 清理；本层 reset 仍为 open/deferred。
- scenario: S-OOD-INTEGRATION
  outcome: L2/MemBlock 集成、总线活性与缓存一致性
  status: out-of-domain
  reason: 系统集成/活性/一致性由 MemBlock/L2 上层承接，本层只验证三路独立传输。
scenarios:
- id: S-A-SINGLE
  requirement: FBR-INT-01
  stimulus: 'reset 释放（reset=0）后，三路 A 上游生产者（icache/icachectrl/instr_uncache）各自在 auto_<path>_in_a_valid=1 时向 auto_<path>_in_a_bits_*
    送一条唯一身份请求（ICache: source/address/user_alias；ICacheCtrl: opcode/param/size/source/address/mask/data/corrupt；InstrUncache:
    address/user_memPageType_NC/user_memBackType_MM）；下游消费者置 auto_<path>_out_a_ready=1。仅在 posedge clock 沿前 auto_<path>_in_a_valid&&auto_<path>_in_a_ready
    成立时记为接受；ready=0 时生产者保持 valid 与 payload。'
  expected: 每个被接受的请求恰好从对应路径 auto_<path>_out_a_valid 输出一次，并在 auto_<path>_out_a_valid&&auto_<path>_out_a_ready 的 posedge clock
    沿前交付；三路顺序与各自接受顺序一致，导出字段匹配（固定字段按 FBR-INT-03），无丢失、重复或串到其他路径。
  oracle: 每路独立软件 FIFO 账本：只在 in_a 握手沿保存导出输入快照并按序出账；expected 来自输入历史与 valid/ready 握手合同（inferred 自 RTL/草稿，无 confirmed 独立源）；不读取
    DUT 内部队列/RAM/指针。
  completion: 三条 A 账本全部结清且每条已接受请求在 out_a 握手沿比较一次；reset=0 的有界空闲窗口内无额外 out_a_valid。
  status: active
- id: S-A-BURST
  requirement: FBR-INT-01
  stimulus: reset=0；对每路 A 连续（可含无空拍与间隔）接受多条可区分请求（如 8 条，身份/地址/数据字段互异），auto_<path>_out_a_ready 在允许与短暂拉低间变化；valid=1 且 ready=0
    时保持当前请求不变，仅握手沿记接受。
  expected: 所有已接受请求按接受顺序从对应 out_a 交付，逐身份不丢失、不重复、不串路；未握手请求不得出现在输出。
  oracle: 每路独立 FIFO 账本记录所有接受事件快照，按序比对 out_a 握手快照；inferred 握手合同，不读 DUT 内部状态。
  completion: 账本为空且每条请求比较一次；有界空闲窗口无额外 out_a_valid。
  status: active
- id: S-A-FIELDS
  requirement: FBR-INT-07
  stimulus: reset=0；对每路 A 发送多条导出透传字段互异的请求：ICache 变化 auto_icache_in_a_bits_source/address/user_alias；ICacheCtrl 变化 auto_icachectrl_in_a_bits_opcode/size/source/address/mask/data；InstrUncache
    变化 auto_instr_uncache_in_a_bits_address/user_memPageType_NC/user_memBackType_MM；每条在 in_a 握手沿被接受，下游 out_a_ready 允许交付并含背压保持。
  expected: 在对应 out_a 握手沿，全部导出透传字段逐字段等于接受时快照，不截断、不移位、不替换；ICacheCtrl 的 in_a 导出字段 opcode/size/source/address/mask/data 全部保持；ICache
    mask/data、ICacheCtrl param/corrupt、InstrUncache opcode/size/source/mask/data 未导出，不在本场景比较。
  oracle: 每路独立输入历史按身份保存接受时的导出透传字段；expected 来自输入历史与顶层端口映射（inferred 自 RTL/草稿）；未导出字段不读取内部 RAM 作为答案。
  completion: 每条已接受请求的导出透传字段在 out_a 握手沿比较一次且账本结清；未导出字段保留为观察缺口。
  status: active
- id: S-A-BACKPRESSURE
  requirement: FBR-INT-08
  stimulus: reset=0；先在每路 A 接受至少 1 条（含候选容量内多条）请求，使 auto_<path>_out_a_valid=1；下游消费者拉低 auto_<path>_out_a_ready=0 并保持 1 拍及多拍（覆盖不同相位），再置
    1 恢复；上游按 valid/ready 保持已送请求或停送。
  expected: 背压窗口每拍 posedge clock 沿前 auto_<path>_out_a_valid 保持为 1 且全部导出 out_a payload 字段逐拍不变，直到 out_a_ready=1 的握手沿；恢复后按接受顺序交付全部已接受请求，无丢失/重复。
  oracle: 独立逐拍稳定性比较器（比较相邻拍 out_a_valid 与全部导出 payload）加独立 FIFO 账本；expected 来自 valid/ready 背压保持合同（inferred）；不读 DUT 内部。
  completion: 所有背压窗口逐拍比较通过；解除后账本结清；有界空闲窗口无额外 out_a_valid。
  status: active
- id: S-D-SINGLE
  requirement: FBR-INT-02
  stimulus: 'reset=0；下游 D 响应生产者对三路各自在 auto_<path>_out_d_valid=1 时向 auto_<path>_out_d_bits_*（ICache: opcode/param/size/source/sink/denied/data/corrupt；ICacheCtrl:
    opcode/size/source/data；InstrUncache: opcode/param/size/source/sink/denied/data/corrupt）送一条唯一身份响应；ICacheCtrl 消费者置 auto_icachectrl_in_d_ready=1；ICache/InstrUncache
    无 in_d_ready 端口，消费者每拍可接收。仅在 out_d_valid&&out_d_ready 的 posedge clock 沿前记为接受。'
  expected: 每个被接受响应恰好从对应路径 auto_<path>_in_d_valid 输出一次并保持到被采样；ICacheCtrl 在 in_d_valid&&in_d_ready 握手沿交付，ICache/InstrUncache
    在 in_d_valid=1 的每拍按恒接受观察；三路顺序与接受顺序一致、无丢失/重复/串路，导出字段匹配。
  oracle: 每路独立软件响应 FIFO 账本：out_d 握手沿保存导出输入快照并按序出账；expected 来自输入历史与握手合同（inferred）；ICache/InstrUncache 恒接受为前提候选，不读 DUT 内部队列。
  completion: 三路 D 账本全部结清且每条响应比较一次；有界空闲窗口内无额外 in_d_valid。
  status: active
- id: S-D-BURST
  requirement: FBR-INT-02
  stimulus: reset=0；对每路 D 连续接受多条（如 8 条）导出字段可区分的响应，out_d 生产者遵守 valid/ready（out_d_ready=0 时保持），ICacheCtrl 消费者在 in_d_ready 上施加允许/短暂拉低，ICache/InstrUncache
    逐拍接收。
  expected: 所有已接受响应按接受顺序从对应 in_d 输出，逐身份不丢失、不重复、不串路；未握手响应不输出。
  oracle: 每路独立响应 FIFO 账本 + inferred 握手合同；不读 DUT 内部状态。
  completion: 账本为空且每条响应比较一次；有界空闲窗口无额外 in_d_valid。
  status: active
- id: S-D-FIELDS
  requirement: FBR-INT-09
  stimulus: reset=0；对每路 D 注入导出透传字段互异的响应：ICache 变化 auto_icache_out_d_bits_opcode/source/denied/data/corrupt；ICacheCtrl 变化 auto_icachectrl_out_d_bits_opcode/size/source/data；InstrUncache
    变化 auto_instr_uncache_out_d_bits_source/denied/data/corrupt；按 out_d 握手接受，按输出握手或逐拍观察。
  expected: 对应 in_d 输出在握手沿（ICacheCtrl）或每拍有效沿（ICache/InstrUncache）的全部导出透传字段逐字段等于接受时快照，不截断、不移位、不替换；ICache D param/size/sink
    与 InstrUncache D opcode/param/size/sink 未导出，不在本场景比较。
  oracle: 每路独立输入历史按身份保存接受时导出字段；expected 来自输入历史与顶层端口映射（inferred）；未导出字段不读内部 RAM 作为答案。
  completion: 每条已接受响应的导出透传字段比较一次且账本结清；未导出字段保持观察缺口。
  status: active
- id: S-D-BACKPRESSURE-ICACHECTRL
  requirement: FBR-INT-10
  stimulus: reset=0；在 ICacheCtrl D 通道先通过 out_d 握手接受至少 1 条（可至候选容量）响应，使 auto_icachectrl_in_d_valid=1；消费者拉低 auto_icachectrl_in_d_ready=0
    保持 1 拍及多拍后恢复为 1；out_d 生产者遵守 valid/ready。
  expected: 背压窗口每拍 posedge clock 沿前 auto_icachectrl_in_d_valid 保持为 1 且全部导出 in_d payload 字段逐拍不变，直到 in_d_ready=1 握手沿；恢复后按接受顺序交付全部已接受响应。
  oracle: 逐拍稳定性比较器 + 独立响应 FIFO 账本（inferred 背压保持合同）；不读 DUT 内部。
  completion: 所有背压窗口逐拍比较通过；恢复后账本结清；有界空闲窗口无额外 in_d_valid。
  status: active
- id: S-D-NOREADY
  requirement: FBR-INT-10
  stimulus: reset=0；对 ICache 与 InstrUncache 的 D 通道在 out_d 端口接受若干可区分响应（out_d_ready 由 DUT 驱动，生产者遵守 valid/ready）；由于顶层无 auto_icache_in_d_ready
    与 auto_instr_uncache_in_d_ready，消费者在每拍 posedge clock 沿前采样 in_d_valid 与导出 payload。
  expected: 每个已接受响应在 in_d_valid=1 的拍按序出现且导出字段匹配，不丢失、不重复、不串路；每拍有效即按内部第二级恒接受处理，不声称支持外部反压。
  oracle: 独立响应 FIFO 账本按每拍 in_d_valid=1 出账比较；恒接受前提与无 ready 端口来自顶层端口/RTL 观察（inferred，未独立确认）；不读 DUT 内部队列。
  completion: 所有已接受响应在逐拍观察中匹配并结清；有界空闲窗口内 in_d_valid=0；无 in_d_ready 反压能力保留为观察缺口/候选前提。
  status: active
- id: S-FIXED-ICACHE-A
  requirement: FBR-INT-03
  stimulus: reset=0；ICache A 上游生产者发送多条请求，变化 auto_icache_in_a_bits_source/address/user_alias 与上游停顿相位；下游 auto_icache_out_a_ready
    允许交付并含背压。
  expected: 每个 out_a 握手沿导出固定字段恒为 opcode=4'h4、param=3'h0、size=3'h6、user_reqSource=5'h1、corrupt=1'h0，且不随输入透传值或背压拍变化；内部 mask=32'hFFFFFFFF、data=256'h0
    未导出不比较。
  oracle: 独立固定字段规则表（inferred 自 ICacheBuffer.sv 常量与顶层导出映射）；透传字段来自输入历史；不读 DUT 内部 RAM。
  completion: 每个已接受请求在 out_a 握手沿对 5 个导出固定字段比较一次；账本结清；未导出 mask/data 保持观察缺口。
  status: active
- id: S-FIXED-INSTRUNCACHE-A
  requirement: FBR-INT-03
  stimulus: reset=0；InstrUncache A 上游生产者发送多条请求，变化 auto_instr_uncache_in_a_bits_address/user_memPageType_NC/user_memBackType_MM
    与停顿相位；下游 out_a_ready 允许交付并含背压。
  expected: 每个 out_a 握手沿导出固定字段恒为 param=3'h0、corrupt=1'h0，且不随输入变化；内部 opcode=4'h4、size=2'h3、source=1'h0、mask=8'hFF、data=64'h0
    未导出不比较。
  oracle: 独立固定字段规则表（inferred 自 InstrUncacheBuffer.sv/MemBlock.scala 常量与顶层导出映射）；不读 DUT 内部 RAM。
  completion: 每个已接受请求在 out_a 握手沿对导出固定字段比较一次；账本结清；未导出字段保持观察缺口。
  status: active
- id: S-FIXED-ICACHECTRL-D
  requirement: FBR-INT-03
  stimulus: reset=0；ICacheCtrl D 下游响应生产者发送多条响应，变化 auto_icachectrl_out_d_bits_opcode/size/source/data 与停顿相位；消费者通过 auto_icachectrl_in_d_ready
    允许交付并含背压。
  expected: 每个 in_d 握手沿导出固定字段恒为 param=2'h0、sink=1'h0、denied=1'h0、corrupt=1'h0，且不随输入或背压拍变化；导出 opcode/size/source/data 透传按 FBR-INT-09
    另核。
  oracle: 独立固定字段规则表（inferred 自 ICacheCtrlBuffer.sv 常量与顶层导出映射）；透传字段来自输入历史；不读 DUT 内部 RAM。
  completion: 每个已接受响应在 in_d 握手沿对 4 个导出固定字段比较一次；账本结清。
  status: active
- id: S-RESET-EMPTY
  requirement: FBR-INT-04
  stimulus: 复位前缓冲为空（已确认无在途条目后）；对顶层 reset 施加高电平异步复位（覆盖与 clock 沿异步/同步释放相位），释放后发送新请求/响应。
  expected: 待独立 reset 合同确认；当前仅记录 RTL 推断现象（指针/maybe_full 清零、ready=1、valid=0、RAM 不清），不作为独立正确性判据。
  oracle: 无独立 oracle；RTL 观察仅 characterization，不能作为 expected 来源。
  completion: 取得并引用独立 reset 合同后定义复位前后采样与比较义务；当前不执行通过判定。
  status: deferred
  reason: 复位生效沿、复位期间输出/ready 要求与复位后恢复合同缺少独立来源（documents={}，design basis=open）；关闭条件：设计/接口负责人确认并给出独立 reset 合同；承接方：设计/接口负责人；当前不赋予通过信用，也不从
    RTL 清指针现象推定正确。
- id: S-RESET-INFLIGHT
  requirement: FBR-INT-04
  stimulus: 先在每路 A/D 通过真实握手接受可区分的在途条目（含未满与候选满状态），在条目未交付时对顶层 reset 施加高/释放；释放后发送新身份事务；观察 reset 前后 out_a/in_d valid、payload 与
    ready。
  expected: 待独立 reset 合同确认在途条目取消/保留语义、复位期间输出与复位后新事务行为；当前不定义 expected 或 pass/fail。
  oracle: 无独立 oracle；不得以 RTL 仅清指针不清 RAM 的实现细节反推合法取消语义。
  completion: 合同确认后定义复位窗口采样与成对检查（含复位后新事务与旧条目是否重现）；当前保持 deferred。
  status: deferred
  reason: 在途条目取消范围、生效沿与复位后新事务行为未确认（FBR-INT-04 open，无 confirmed 源）；关闭条件：设计/接口负责人确认取消语义与释放后行为并提供独立合同；承接方：设计/接口负责人；当前不赋予通过信用。
- id: S-INDEPENDENCE-AD
  requirement: FBR-INT-05
  stimulus: reset=0；三路及 A/D 两方向同时有合法事务：三路 A 上游在 in_a 端口送不同身份请求，三路 D 下游在 out_d 端口送不同身份响应；同拍驱动不同 out_a_ready/in_d_ready 背压相位（含
    A/D 交错、一路满/停顿而另一路持续传输），每拍 posedge 沿前全通道采样。
  expected: 每路各自独立账本按本路接受顺序交付、导出字段保持、背压稳定与完成；任一路满/停顿/背压不改变其他路的顺序、字段、完成或引入额外丢失/重复/串路。
  oracle: 三路各自独立 FIFO 账本（A 与 D 分开）同拍全通道采样后统一记账；expected 来自各通道输入历史与握手合同（inferred）；不读 DUT 内部共享状态。
  completion: 三路全部 A/D 账本结清且无跨路影响；有界空闲窗口内无额外输出。
  status: active
- id: S-INDEPENDENCE-STALL
  requirement: FBR-INT-05
  stimulus: reset=0；令一路（如 ICache A）被下游 out_a_ready=0 持续阻塞至候选满并保持，其他两路 A 与三路 D 同时持续发送合法事务并完成；随后恢复被阻塞路。
  expected: 被阻塞路仅保留已接受条目且不覆盖；其他两路 A 与 D 的接受、顺序、字段、完成不受该路满/停顿影响；恢复后被阻塞路按序交付全部已接受条目。
  oracle: 三路独立账本与逐拍稳定性比较；expected 来自输入历史与独立账本，不读 DUT 内部指针。
  completion: 阻塞路与其他路账本均结清；阻塞期间其他路无额外延迟/丢失/串路的账本差异。
  status: active
- id: S-CAPACITY-A
  requirement: FBR-INT-06
  stimulus: reset=0；对每路 A 下游保持 auto_<path>_out_a_ready=0，上游在 auto_<path>_in_a 端口连续送可区分请求并遵守 valid/ready（ready=0 时保持）；记录 in_a_ready
    拉低时刻与已接受条数；在候选满后继续置 valid=1 尝试第 5 条但 ready=0 不得假设接受；随后恢复 out_a_ready=1 排空，并覆盖空/未满/满边界。
  expected: 仅 in_a_valid&&in_a_ready 的握手沿接受；候选容量 4（inferred）满时 in_a_ready=0 不接受新条目且不覆盖已存条目；恢复后全部已接受条目按序交付，未接受条目不出现在输出。
  oracle: 独立 FIFO 账本按真实握手记账并记录满时 ready=0；容量 4 与满/同拍行为为 RTL 推断候选（未独立确认）；不读 DUT 内部 RAM 判断覆盖。
  completion: 所有已接受条目结清且满期间未接受条目不入账；有界空闲窗口无额外 out_a_valid。
  status: active
- id: S-CAPACITY-D-ICACHECTRL
  requirement: FBR-INT-06
  stimulus: reset=0；对 ICacheCtrl D 下游保持 auto_icachectrl_in_d_ready=0，响应生产者在 auto_icachectrl_out_d 端口连续送可区分响应并遵守 valid/ready；记录
    out_d_ready 拉低时刻与已接受条数；满后继续 valid=1 但 ready=0 不得假设接受；恢复 in_d_ready=1 排空，覆盖空/未满/满边界。
  expected: 仅 out_d_valid&&out_d_ready 握手沿接受；候选容量 4 满时 out_d_ready=0 不接受不覆盖；恢复后按序交付全部已接受响应，未接受响应不输出。
  oracle: 独立响应 FIFO 账本按真实握手记账；容量 4 与满边界为 RTL 推断候选；不读 DUT 内部 RAM。
  completion: 所有已接受响应结清且未接受不入账；有界空闲窗口无额外 in_d_valid。
  status: active
- id: S-CAPACITY-SAME-CYCLE
  requirement: FBR-INT-06
  stimulus: reset=0；在每路 A 与 ICacheCtrl D 的未满且非空状态（1..3 条在途），同拍在输入端口置 valid=1 并在输出端口置 ready=1，使 in/out 握手同拍发生；同时覆盖满时先出队再下一拍入队及空时只入队边界。
  expected: 同拍入队与出队各按自身握手沿记账，已接受条目总数守恒、顺序保持、无覆盖；候选容量与同拍读写时序为 RTL 推断，不预设独立合同以外的固定延迟。
  oracle: 独立 FIFO 账本按每拍同拍入/出事件更新（先采样后统一记账）；expected 来自输入历史与握手合同（inferred）。
  completion: 同拍边界后账本结清且顺序/字段与账本一致；有界空闲窗口无额外输出。
  status: active
- id: S-OOD-TL-LEGALITY
  requirement: FBR-INT-01
  stimulus: 不由本层构造非法 TL 编码作为功能反例；上层若提供合法 TL 事务，本层仅按端口位宽与握手稳定性观察。
  expected: 不在本层定义 TL 合法性 expected；仅保留为上层出域。
  oracle: 无本层独立 TL 协议 oracle；不得用 RTL 常量反推协议合法性。
  completion: 由上层协议/集成验证承接；本层不赋予通过信用。
  status: out-of-domain
  reason: TL 协议编码合法性、Get/响应字段语义与上游事务合法性由 Frontend/MemBlock 及 TL 协议层承接；本 DUT 仅作结构桥，无协议检查端口，本层只用端口位宽内且遵守 valid/ready 稳定的值；承接方：TL
    协议层/Frontend/MemBlock 上层。
- id: S-OOD-PAIRING
  requirement: FBR-INT-09
  stimulus: 本层仅独立驱动 A 请求与 D 响应并比较各自导出字段；不构造跨通道请求-响应配对假设。
  expected: 不在本层定义配对/终结 expected；导出身份字段保持由 FBR-INT-09 场景覆盖。
  oracle: 无本层配对 oracle；不得从结构桥端口反推上层配对。
  completion: 上层配对/终结验证承接；本层不赋予通过信用。
  status: out-of-domain
  reason: 本 DUT 为纯结构桥，不含 A/D 请求-响应配对或请求终结状态逻辑；配对与终结语义属 MemBlock/Frontend 上层，本层仅按 FBR-INT-09 保持导出身份字段；承接方：MemBlock/Frontend
    上层。
- id: S-OOD-FETCH-CANCEL
  requirement: FBR-INT-04
  stimulus: 本层不把取指取消当作 DUT 合法功能反例；只按顶层 reset 端口描述复位场景。
  expected: 不在本层定义取指取消 expected；复位清理保持 deferred（FBR-INT-04）。
  oracle: 无本层取指取消 oracle；需上层取指合同。
  completion: 上层取指验证承接；本层不赋予通过信用。
  status: out-of-domain
  reason: Frontend 取指取消合同属上游取指语义，不属本 DUT 复位清理行为；本 DUT 仅有顶层 reset 输入且其取消合同为 open；承接方：Frontend/MemBlock 上层。
- id: S-OOD-INTEGRATION
  requirement: FBR-INT-05
  stimulus: 本层以三路独立合法事务与背压相位验证无跨路串扰；不构造整机仲裁/缓存一致性场景。
  expected: 不在本层定义集成活性/一致性 expected；三路独立性由 S-INDEPENDENCE-AD 与 S-INDEPENDENCE-STALL 覆盖。
  oracle: 无本层系统集成 oracle。
  completion: 上层集成验证承接；本层不赋予通过信用。
  status: out-of-domain
  reason: L2/MemBlock 集成、总线死锁/活性、真实缓存一致性与上游仲裁不属本 DUT；本层只验证三路独立传输与候选容量/背压；承接方：MemBlock/L2 集成与上层系统验证。
```
