
# DataPath 验证规格

## 范围与依据

本规格针对 `public-9b0eeb0a5 / DefaultConfig` 生成的整数调度 `DataPath` top。独立资料盘点仅确认对象身份、基线、源码切点和端口绑定；提供的设计/验证文档仍为草稿，`DataPath/chisel.md` 是候选行为来源。因此，下列场景的预期来自输入历史、生成端口和候选合同模型，属于 characterization，合同负责人确认前不能把通过结果写成已确认硬件通过。

测试使用真实 `DataPath` top，不读取 DUT 内部状态作为预期。每个场景在输入接受沿记录完整输入快照，在下一拍或约定的有限窗口采样输出；每个 `planned` 矩阵单元都必须由真实 DUT 快照调用 `ut_check` 比较。`gap` 单元不计通过。

## 行为与结果矩阵

| 行为组 | 结果域 | 计划或缺口 |
|---|---|---|
| FG-ISSUE-CONTROL | 无竞争接受 | `M-ISSUE-CLEAN` |
| FG-ISSUE-CONTROL | 竞争阻塞且无副作用 | `M-ISSUE-CONTENTION` |
| FG-ISSUE-CONTROL | 一级传递与字段保持 | `M-S1-PAYLOAD` |
| FG-ISSUE-CONTROL | OG0 阻塞响应 | `M-RESP-OG0-BLOCK` |
| FG-ISSUE-CONTROL | OG1 正常响应 | `M-RESP-OG1-SUCCESS` |
| FG-RF-DATA | 整数读数据 | `M-RF-READ-INT` |
| FG-RF-DATA | 外部 FP 读转发 | `M-RF-READ-FP` |
| FG-RF-DATA | 未选择源默认值 | `M-RF-UNSELECTED` |
| FG-RF-DATA | 写回覆盖与更新 | `M-RF-WRITE-UPDATE` |
| FG-RF-DATA | 非写使能保持 | `M-RF-WRITE-NOWEN` |
| FG-RF-DATA | VL 写后读 | `M-VL-WRITE-READ` |
| FG-RC-BYPASS | 缓存写后读数据 | `M-RC-BYPASS-DATA` |
| FG-RC-BYPASS | 唤醒索引 | `M-RC-WAKEUP` |
| FG-REDIRECT | 当前/上一拍 flush 命中丢弃 | `M-FLUSH-MATCH-DROP` |
| FG-REDIRECT | 不匹配 flush 保持 | `M-FLUSH-NOMATCH-KEEP` |
| FG-REDIRECT | 加载取消命中丢弃 | `M-LOADCANCEL-MATCH-DROP` |
| FG-REDIRECT | 加载取消不匹配保持 | `M-LOADCANCEL-NOMATCH-KEEP` |
| FG-PC-FORWARD | PC 请求映射 | `M-PC-REQUEST` |
| FG-PC-FORWARD | PC 返回转发 | `M-PC-DATA` |
| FG-PC-FORWARD | 目标 PC 返回转发 | `M-PREDTARGET-DATA` |
| FG-OBSERVABILITY | 单通道 issue 计数 | `M-TOPDOWN-SINGLE` |
| FG-OBSERVABILITY | 双通道同拍计数 | `M-TOPDOWN-DUAL` |
| FG-OBSERVABILITY | noStoreIssued 组合 | `M-TOPDOWN-NOSTORE` |
| FG-RESET | 复位状态边界 | `M-RESET-OPEN`（gap） |

## 场景定义

### 输入接受

场景 `SC-ISSUE-ACCEPT` 先保持无 flush、无取消和下游 ready，向一个单源通道送入合法 OG0；随后同时向两个通道送入需要同一整数寄存器读资源的请求。独立模型记录每个请求和可见的 ready，竞争时只允许一个获胜者，阻塞者不得在下一拍产生输出。

### 一级传递

场景 `SC-S1-TRANSFER` 向单源通道送入带唯一 `robIdx`、`fuType`、FTQ 指针和操作数标记的事务，保持无 flush、无取消且下游 ready。输入 fire 拍保存快照，下一拍检查对应 `toIntExu` 的 valid、身份、控制字段和 `loadDependency` 左移结果；两个观察拍内该事务只应出现一次。

### IQ 响应

场景 `SC-IQ-RESP` 分别构造 OG0 被阻塞和 OG1 正常发射。OG0 被阻塞时，输入 valid 保持而 ready 为 0，预期 `og0resp.failed` 为 1 且 `fuType` 等于输入；OG1 正常时，预期一级 `fuType` 保持、`og1resp.failed` 为 0，并在具有 `finalSuccess` 的通道上观察到 1。

### 寄存器堆读写

场景 `SC-RF-WRITE` 先向整数和 VL 寄存器堆写入可区分的旧值和新值，并驱动写使能关闭的事务；场景 `SC-RF-READ` 随后发出单源和双源读事务，同时提供唯一的外部 FP 读数据并在相应源通道观察转发。完成义务是每个写入请求已驱动、等待固定写回窗口、目标/邻近/VL 读取比较完成，且有限窗口内没有额外响应。

### 寄存器缓存与旁路

场景 `SC-RC-BYPASS` 通过 `fromBypassNetwork` 写入唯一的 64 位数据和索引，再以 `dataSources` 选择寄存器缓存读取同一索引。预期 `toBypassNetworkRCData` 反映所写数据，唤醒路径反映对应索引；比较只依据输入历史和候选缓存合同，不读取内部数组。

### flush 与加载取消

场景 `SC-FLUSH-CANCEL` 分别施加命中事务 ROB 的当前 flush、上一拍保存的 flush、不匹配 ROB 的 flush，以及 `loadDependency` 命中/不匹配的加载取消。命中事务不得在下一拍进入对应执行单元；不匹配事务作为正对照必须推进。完成义务是每类条件均实际驱动并比较，不以删除失败样本通过。

### PC 转发

场景 `SC-PC-FORWARD` 向需要 PC 的通道送入唯一 FTQ 指针，并向 PC-target-memory 返回端口提供互不相同的 PC 和目标 PC。请求拍检查 valid/FTQ 绑定，下一拍检查对应执行单元输出中的 PC 或目标 PC，禁止跨通道串线。

### 顶层统计

场景 `SC-TOPDOWN` 依次驱动零 fire、单通道 fire、双通道同拍 fire，并分别驱动包含和不包含 store 通道的组合。下一拍 `uopsIssued`/`uopsIssuedCnt` 与输入 `valid && ready` 的历史一致；`noStoreIssued` 按生成端口中的 store 通道集合比较。

### 复位

场景 `SC-RESET` 需要在空闲和在途事务期间施加复位，但复位有效沿、同步/异步、清零范围和取消语义没有独立合同。该场景保持 `deferred`，矩阵项为 `gap`，不得用实现默认值代替确认。

## 独立 oracle 与对照

独立计算模型只接收测试驱动的事务历史和观测到的合法 ready，不读取 DUT 内部数组、寄存器或中间线。每个场景保留正常对照和至少一个可区分错误结果：接受对阻塞、写入对未写、命中取消对不命中取消、单通道对双通道、匹配 PC 对跨通道 PC。由于独立接口合同尚未提供，模型的来源均标注为候选 characterization；取得合同后须复核并只复验受影响场景。

## 退出与残余

所有 `planned` 单元必须在真实 DUT 上执行并调用 `ut_check`，完整选择需覆盖本 DUT 全部已实现用例。真实 RTL 失败保留 FAIL 并记录 CASE；设施错误先修复。`M-RESET-OPEN`、缺少独立合同、尚未展开的全部通道/随机交叉以及未执行项保持 INCOMPLETE。只有硬件通过交付所需条件全部满足，才能把本轮结论表述为硬件通过。

```yaml
kind: verification
dut: DataPath
behavior_matrix:
  - id: M-ISSUE-CLEAN
    scenario: SC-ISSUE-ACCEPT
    checkpoint: CK-ISSUE-ACCEPT
    outcome: 无竞争合法 OG0 被接受
    status: planned
  - id: M-ISSUE-CONTENTION
    scenario: SC-ISSUE-ACCEPT
    checkpoint: CK-ISSUE-ACCEPT
    outcome: 资源竞争仅一个请求获胜且阻塞者无副作用
    status: planned
  - id: M-S1-PAYLOAD
    scenario: SC-S1-TRANSFER
    checkpoint: CK-S1-TRANSFER
    outcome: 已接受事务下一拍进入对应 EXU 且身份和载荷保持
    status: planned
  - id: M-RESP-OG0-BLOCK
    scenario: SC-IQ-RESP
    checkpoint: CK-IQ-RESP
    outcome: OG0 阻塞时 failed 为 1 且 fuType 保持
    status: planned
  - id: M-RESP-OG1-SUCCESS
    scenario: SC-IQ-RESP
    checkpoint: CK-IQ-RESP
    outcome: OG1 正常发射时 failed 为 0 且通道支持 finalSuccess 时为 1
    status: planned
  - id: M-RF-READ-INT
    scenario: SC-RF-READ
    checkpoint: CK-RF-READ
    outcome: 整数寄存器写后读返回预期源数据
    status: planned
  - id: M-RF-READ-FP
    scenario: SC-RF-READ
    checkpoint: CK-RF-READ
    outcome: 外部 FP 读数据按源通道转发
    status: planned
  - id: M-RF-UNSELECTED
    scenario: SC-RF-READ
    checkpoint: CK-RF-READ
    outcome: 未选择源保持候选合同默认值
    status: planned
  - id: M-RF-WRITE-UPDATE
    scenario: SC-RF-WRITE
    checkpoint: CK-RF-WRITE
    outcome: 有效写回覆盖旧值且邻近地址不受影响
    status: planned
  - id: M-RF-WRITE-NOWEN
    scenario: SC-RF-WRITE
    checkpoint: CK-RF-WRITE
    outcome: 非写使能写回不改变寄存器状态
    status: planned
  - id: M-VL-WRITE-READ
    scenario: SC-RF-WRITE
    checkpoint: CK-RF-WRITE
    outcome: VL 写回可由后续 VL 读取观察
    status: planned
  - id: M-RC-BYPASS-DATA
    scenario: SC-RC-BYPASS
    checkpoint: CK-RC-BYPASS
    outcome: 旁路写后读返回对应缓存数据
    status: planned
  - id: M-RC-WAKEUP
    scenario: SC-RC-BYPASS
    checkpoint: CK-RC-BYPASS
    outcome: 唤醒索引反映对应缓存写回
    status: planned
  - id: M-FLUSH-MATCH-DROP
    scenario: SC-FLUSH-CANCEL
    checkpoint: CK-FLUSH-CANCEL
    outcome: 匹配当前或上一拍 flush 的事务不进入一级
    status: planned
  - id: M-FLUSH-NOMATCH-KEEP
    scenario: SC-FLUSH-CANCEL
    checkpoint: CK-FLUSH-CANCEL
    outcome: 不匹配 flush 的事务正常推进
    status: planned
  - id: M-LOADCANCEL-MATCH-DROP
    scenario: SC-FLUSH-CANCEL
    checkpoint: CK-FLUSH-CANCEL
    outcome: 匹配加载依赖取消的事务不进入一级
    status: planned
  - id: M-LOADCANCEL-NOMATCH-KEEP
    scenario: SC-FLUSH-CANCEL
    checkpoint: CK-FLUSH-CANCEL
    outcome: 不匹配加载取消的事务正常推进
    status: planned
  - id: M-PC-REQUEST
    scenario: SC-PC-FORWARD
    checkpoint: CK-PC-FORWARD
    outcome: PC 请求 valid 与 FTQ 指针映射到正确通道
    status: planned
  - id: M-PC-DATA
    scenario: SC-PC-FORWARD
    checkpoint: CK-PC-FORWARD
    outcome: 返回 PC 转发到对应执行单元输出
    status: planned
  - id: M-PREDTARGET-DATA
    scenario: SC-PC-FORWARD
    checkpoint: CK-PC-FORWARD
    outcome: 返回目标 PC 转发到对应执行单元输出
    status: planned
  - id: M-TOPDOWN-SINGLE
    scenario: SC-TOPDOWN
    checkpoint: CK-TOPDOWN
    outcome: 单通道 fire 下一拍 issued 为 1 且计数为 1
    status: planned
  - id: M-TOPDOWN-DUAL
    scenario: SC-TOPDOWN
    checkpoint: CK-TOPDOWN
    outcome: 双通道同拍 fire 下一拍计数为 2
    status: planned
  - id: M-TOPDOWN-NOSTORE
    scenario: SC-TOPDOWN
    checkpoint: CK-TOPDOWN
    outcome: noStoreIssued 按 store 通道 fire 集合组合计算
    status: planned
  - id: M-RESET-OPEN
    scenario: SC-RESET
    checkpoint: CK-RESET
    outcome: 复位后状态边界
    status: gap
    reason: 缺少独立复位合同，无法确认有效沿、同步/异步、清零范围和在途事务终态
scenarios:
  - id: SC-ISSUE-ACCEPT
    requirement: FC-ISSUE-ACCEPT
    stimulus: 无竞争单源 OG0 后驱动两个同资源读请求，保持复位释放且无取消
    expected: 无竞争请求被接受，竞争时仅一个获胜者，阻塞者下一拍无 toIntExu 输出
    oracle: 输入请求历史与候选仲裁合同；独立合同待确认
    completion: 输入驱动完成后观察下一拍，核对接受计数和无副作用
    status: active
  - id: SC-S1-TRANSFER
    requirement: FC-S1-TRANSFER
    stimulus: 向单源通道送入带唯一身份的合法 OG0，保持无 flush、无取消且下游 ready
    expected: 下一拍对应 toIntExu valid 且身份、控制字段与移位后的 loadDependency 一致
    oracle: 接受拍完整输入快照与候选一级传递合同
    completion: 两个观察拍内恰好观察到一次对应事务
    status: active
  - id: SC-IQ-RESP
    requirement: FC-IQ-RESP
    stimulus: 分别制造 OG0 阻塞和 OG1 正常发射
    expected: failed 与 finalSuccess 和输入、ready、下游 ready 独立计算一致，fuType 保持
    oracle: 输入 valid/ready、下游 ready 与候选响应公式
    completion: 两类事务均观察并比较后结束
    status: active
  - id: SC-RF-READ
    requirement: FC-RF-READ
    stimulus: 写入不同整数寄存器值后发出单源和双源读请求，并在 FP 源通道提供唯一外部读数据
    expected: 整数源返回对应写入值，FP 源与外部数据一致，未选择源保持候选合同默认值
    oracle: 输入写回历史、读地址和 FP 输入数据
    completion: 所有读取事务在有限窗口内完成比较且无额外响应
    status: active
  - id: SC-RF-WRITE
    requirement: FC-RF-WRITE
    stimulus: 向整数和 VL 寄存器堆分别写入旧值、新值及关闭写使能事务，随后读取目标与邻近地址
    expected: 有效写回覆盖旧值，非 wen 保持旧值，邻近地址不受影响，VL 写后可读
    oracle: 仅由输入写回历史维护的独立寄存器状态模型
    completion: 写入窗口结束且目标、邻近与 VL 读取均完成比较
    status: active
  - id: SC-RC-BYPASS
    requirement: FC-RC-BYPASS
    stimulus: 通过旁路网络写入唯一数据与索引，再选择寄存器缓存源读取
    expected: 旁路数据和唤醒索引对应写入，未写索引按候选默认值
    oracle: 输入旁路写历史和候选 RegCache 合同
    completion: 写后读及唤醒输出在有限窗口内完成比较
    status: active
  - id: SC-FLUSH-CANCEL
    requirement: FC-FLUSH-CANCEL
    stimulus: 分别驱动当前 flush、上一拍 flush、不匹配 flush、匹配与不匹配加载取消
    expected: 命中事务不进入一级，不匹配事务正常推进
    oracle: 输入 ROB/loadDependency 历史和候选取消优先级
    completion: 每个匹配与不匹配分支均观察下一拍并比较
    status: active
  - id: SC-PC-FORWARD
    requirement: FC-PC-FORWARD
    stimulus: 向 PC 通道送入唯一 FTQ 指针，并提供互不相同的返回 PC 与目标 PC
    expected: 请求映射正确，PC/目标 PC 仅转发到对应执行单元通道
    oracle: 输入通道、FTQ 与 PC 返回值的独立映射表
    completion: 请求拍与下一拍输出均完成比较
    status: active
  - id: SC-TOPDOWN
    requirement: FC-TOPDOWN
    stimulus: 依次驱动零、单通道、双通道 fire 及含/不含 store 通道的组合
    expected: issued/count 与下一拍 fire 历史一致，noStoreIssued 与 store 集合一致
    oracle: 输入 valid/ready 历史独立计数
    completion: 各组合均观察下一拍并核对计数
    status: active
  - id: SC-RESET
    requirement: FC-RESET
    stimulus: 空闲和在途事务时施加复位并释放后送入新事务
    expected: 待独立复位合同确认
    oracle: 尚无独立依据
    completion: 取得复位合同并定义清零/取消判据后补测
    status: deferred
    reason: 缺少独立复位合同，当前不能用 RTL 默认值自证
```

## 当前运行与残余（2026-12-28）

UCAgent `toffee-ut:ut` 全量运行 `20261228T025537Z-86bfc2e3` 完成 42/42 PASS，
其中功能用例 34 个、设施自检 8 个；23/23 个计划矩阵项通过，6/6 个随机用例使用
seed `20261228` 通过。功能覆盖 100%，原生 raw line 99.75%、branch 98.10%、
toggle 96.28%，按记录处置后有效 line/branch 为 100%、toggle 为 96.40%，均达到配置阈值。

构建使用登记配方和 `ut_project/DifftestMacros.svh` 无宏兼容头完成；`DIFFTEST` 未启用，
RTL 与构建语义未修改。原 1200 秒预算在 Region 同源大闭包编译中超时，DataPath 本 DUT 在
`build-20261228T013028Z-cd5b8c74` 正常完成。

交付仍为 `INCOMPLETE`：10 条行为要求为 inferred/open，`SC-RESET` 缺少独立复位合同，
6 个静态候选未确认。问题记录见
[DATAPATH-CONTRACT-GAPS](../../bugs/open/DATAPATH-CONTRACT-GAPS.md)。
