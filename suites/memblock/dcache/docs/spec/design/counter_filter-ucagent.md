
# CounterFilter 设计规格

## 范围、版本与来源

本次验证的 DUT 是 `CounterFilter`，顶层模块名与输入清单一致。RTL 来自固定香山基线
`public-9b0eeb0a5` / `DefaultConfig`（xiangshan commit
`9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，ucv4xs commit
`e0673139cceded3643681e494429cb816cab0918`），工作区文件
`rtl/counter_filter/CounterFilter.sv` 的 SHA-256 为
`c4c6d80baa5ca0a7a6e765d4788c1ef247dd40b7e3dc5ab9012971799fb95722`。本任务是
provided 资料模式，独立功能合同来自任务启动时提供且内容未变的
`docs/spec/design/functional-points-counter-filter.md`。
旧基线（`public-893e1580b` 等）的 PASS、覆盖数字和用例名仅作背景参考，不作为本轮
验证结论。

CounterFilter 是 DCache 预取反馈叶块，保存最近 3 条 load 流水在 s3 看到的
set/way，并对 3 个查询端口回答“该 cache line 是否刚被访问过”，供上层避免同一条
line 的重复预取命中计数。它不负责预取策略、地址生成、替换或 DCache 上游仲裁。

## 端口、参数与单位

| 项目 | 实际端口/参数 | 说明 |
|---|---|---|
| 时钟/复位 | `clock`、`reset`（高有效） | 所有公开输入在上升沿采样；输出为组合响应 |
| 入队端口 | `io_ld_in_{0,1,2}_valid`、`bits_idx[7:0]`、`bits_way[1:0]` | 3 个端口，无 ready/背压；`valid=1` 时同拍按 0→1→2 顺序占用连续槽位 |
| 查询端口 | `io_query_{0,1,2}_req_valid`、`req_bits_idx[7:0]`、`req_bits_way[1:0]` | 3 个独立组合查询端口 |
| 查询响应 | `io_query_{0,1,2}_resp` | 命中为 1，未命中或 `req_valid=0` 为 0 |
| FIFO 容量 | 15 个物理 entry（`(4+1) × 3`） | 环形 FIFO，指针在 15 处回绕，flag 参与满/空判定 |
| 身份 | `idx` 8 位、`way` 2 位 | 匹配要求 idx 与 way 同时相等；单位为一个 cache line 身份 |

RTL 没有参数化顶层参数，`SIZE = 15`、3 入队端口、3 查询端口、每拍最多 3 次出队均为
固定结构。合法在途占用上限是 4 个可见周期 × 3 端口 = 12 项；其余 3 个物理槽用于
流水写回阶段余量。

## 端口核对与观察精度

| 项 | 规格/源码语义 | 实际导出端口 | 判断与关闭条件 |
|---|---|---|---|
| 时钟与复位 | 上升沿同步，复位清空有效状态与指针 | `clock`、`reset` | 已核对；无复位出队流水单列为 CF-RESET-PIPE |
| 入队身份 | 3 端口各 8 位 idx、2 位 way、1 位 valid | `io_ld_in_{0,1,2}_valid/bits_idx/bits_way` | 全部导出，位宽与合同一致；合法输入域为公开位宽全范围与任意端口 valid 组合 |
| 查询请求 | 3 端口各 8 位 idx、2 位 way、1 位 valid | `io_query_{0,1,2}_req_valid/req_bits_idx/req_bits_way` | 全部导出；无额外请求字段被裁剪 |
| 查询响应 | 每端口 1 位命中 | `io_query_{0,1,2}_resp` | 全部导出；合同只承诺 1 位命中，不要求暴露内部槽位或占用度 |
| FIFO 内部状态 | 15 个 entry 的 idx/way/valid、enq/deq 指针与出队流水 | 无内部端口 | 不是缺失观察字段：合同仅通过 query resp 观察行为；内部状态只作 RTL 静态核对线索，预期由独立输入历史模型计算 |
| 背压/ready | 合同未定义 ready，入队端口无条件接收合法 valid | 无 ready 端口 | 不是缺失字段；上游不得假设存在背压，内部 `canAlloc` 只作溢出保护，合法在途上限 12 项内不触发拒绝 |

源码读写关系：`entries_*` 与 `valids_*` 由入队写、由查询读；`enqPtrExt_*`、
`deqPtrExt_*`、`last3CycleAlloc*` 控制入队/出队槽位与回绕；`io_query_*_resp` 由
`valids_*` 与 `entries_*` 组合比较得到。以上读写者均能在公开端口上通过入队与查询
输入历史间接验证，未发现合同要求但端口缺失的字段。

## 行为要求与责任边界

| 行为族 | 来源与本层责任 | 关联要求 | 尚未证明或上层承接 |
|---|---|---|---|
| 复位与空态 | 独立功能合同 CF-FP-001；本层清空有效 entry、指针与出队计数 | CF-RESET | 无复位出队流水导致短复位偏移是已知疑点，见 CF-RESET-PIPE |
| 入队与身份保存 | CF-FP-002；本层按端口顺序写入 idx/way | CF-ENQ | 上游是否保证 load 事务的合法编码由上游承担 |
| 查询命中语义 | CF-FP-003；本层组合比较 3 个独立查询端口 | CF-QUERY | 查询结果如何影响预取由上层承担 |
| 条目生命周期 | CF-FP-004；本层在 4 个时钟沿内保持可见 | CF-LIFETIME | 预取写回与 load 流水的真实相位由上层系统验证 |
| 重复与容量 | CF-FP-005；本层允许重复身份并在 15 槽内回绕 | CF-CAPACITY | 长时间满带宽压力下的系统级背压不在本层 |
| 同拍语义 | CF-FP-006；本层查询使用已提交集合，同拍同槽以新入队为准 | CF-SAMECYCLE | 跨模块同拍顺序由 DCache 顶层承担 |
| 复位流水边界 | 合同记录 CF-DEQUEUE-PIPELINE-NO-RESET 与 5 拍复位校准 | CF-RESET-PIPE | 是否由上游修复无复位流水待设计 owner 确认 |

`CF-RESET-PIPE` 在资料中是已知的 RTL 偏离：`last3CycleAlloc_REG`、
`last3CycleAlloc_REG_1`、`last3CycleAlloc_REG_2` 位于无复位 `always @(posedge clock)`
块中，短复位后首个时钟沿会按旧值出队，可能把 `deqPtr` 推过 `enqPtr`，使 FIFO
永久偏移。真实系统复位持续数百拍且 DCache 需等待 256 拍 SRAM 清扫，因此该偏离在
系统内可能被掩盖。本轮保留真实 RTL 行为，不修改 RTL；正常流量用例按合同约定采用
足够长的复位（至少 5 拍且期间输入为 0）作为前置条件，并单列短复位场景检查该疑点。

## 主要风险与检查重点

1. **复位与出队流水**：短复位后 `last3CycleAlloc*` 残留旧值导致指针偏移；需要验证
   长复位后空态正确，以及短复位疑点的真实表现。
2. **指针与容量边界**：15 槽回绕、flag 翻转、连续满带宽 12 项在途时是否丢项、重复
   或覆盖未出队 entry。
3. **多端口同拍顺序**：0/1/2 端口同时 valid 时占用槽位顺序、无效端口不占槽位、
   同拍查询只看到已提交集合。
4. **重复身份与生命周期**：相同 `(idx, way)` 多条 entry、age 0..3 命中与 age 4
   之后过期 miss。
5. **组合查询独立性与无效查询**：3 个查询端口互不影响，`req_valid=0` 恒为 0，
   idx/way 全范围覆盖。
6. **观察精度**：输出只有 3 个 1 位 `resp`，内部 FIFO 状态不可直接观察；预期必须
   由独立参考模型根据输入历史计算，不能读取 DUT 内部状态作为答案。

## 覆盖目标

按合同末尾覆盖组执行：

- `cf.query`：命中/未命中/无效查询、3 个查询端口、4 个 way、idx 区间、占用度。
- `cf.enq`：0..3 个端口、同 line 重复/不同 line、满带宽、指针回绕。
- `cf.lifetime`：age 0..3 命中与过期 miss。
- 交叉：查询端口 × 结果、结果 × way、占用度 × 端口数。

功能覆盖目标为全部声明组 100% 命中，且命中只在实际比较成功的观察后采样。原生覆盖
以 DUT-only 行覆盖、分支覆盖和 toggle 覆盖为审阅对象；目标不因实现困难而降低，
任何未命中零点必须区分缺要求、缺用例、缺观察或有独立依据的不适用，不能用删 bin、
缩小交叉或扩大豁免取得绿色结果。

## 退出条件与两种交付

本任务分别判定两件事：

1. **流程/报告交付**：输入盘点、设计规格、验证规格、环境与用例、真实 DUT 运行、
   覆盖审阅、问题记录和中文报告均完成；真实 FAIL、ERROR、XFAIL、UNCERTAIN 与覆盖
   缺口如实保留并归因；规范缺失项单列待确认。即使硬件未通过，也可以按此口径完成
   报告交付，但必须明确写出未通过项和残余范围。
2. **硬件验收**：所有 active 且 confirmed 的要求/场景在当前原生构建、当前 RTL 和
   本轮运行中通过，完整回归无未解释的 FAIL/ERROR/UNCERTAIN，覆盖目标满足或残余
   有独立依据；已知 RTL 偏离若仍未修复，则硬件验收保持 INCOMPLETE，不以报告完成
   或旧基线 PASS 替代。

关键未确认项：设计 owner 对 CF-DEQUEUE-PIPELINE-NO-RESET 是否由上游修复的确认，以及
短复位后 FIFO 永久偏移是否接受为系统前提。在确认前，该行为单列疑点并保留真实运行
证据。

```yaml
kind: design
dut: CounterFilter
behavior_groups:
  - id: FG-RESET
    behavior: 复位后 FIFO 为空且查询返回 0；短复位下无复位出队流水的行为单列疑点
    source: docs/spec/design/functional-points-counter-filter.md#CF-FP-001
    responsibility: 本层 CounterFilter 的复位响应；上游系统复位时长与 SRAM 清扫由上层承担
    requirements: [CF-RESET, CF-RESET-PIPE]
  - id: FG-ENQ
    behavior: 合法 load 入队按端口顺序保存 set/way 到连续槽位，无效端口不占槽位
    source: docs/spec/design/functional-points-counter-filter.md#CF-FP-002
    responsibility: 本层 CounterFilter；上游 load 事务编码与合法性由上游承担
    requirements: [CF-ENQ]
  - id: FG-QUERY
    behavior: 3 个查询端口并行组合判断是否存在 idx/way 同时匹配的有效 entry
    source: docs/spec/design/functional-points-counter-filter.md#CF-FP-003
    responsibility: 本层 CounterFilter；查询结果对预取策略的影响由上层承担
    requirements: [CF-QUERY]
  - id: FG-LIFETIME
    behavior: 条目入队后在 4 个时钟沿内可见，第 4 个沿之后被延迟出队清除
    source: docs/spec/design/functional-points-counter-filter.md#CF-FP-004
    responsibility: 本层 CounterFilter；load 流水 s0→s3 与预取写回相位由上层承担
    requirements: [CF-LIFETIME]
  - id: FG-CAPACITY
    behavior: 允许重复身份，15 槽 FIFO 在合法在途上限 12 项内保持入队/出队平衡与回绕
    source: docs/spec/design/functional-points-counter-filter.md#CF-FP-005
    responsibility: 本层 CounterFilter；系统级长期压力与上游背压由上层承担
    requirements: [CF-CAPACITY]
  - id: FG-SAMECYCLE
    behavior: 查询只看当前已提交 entry 集合，同拍入队下一沿可见，同拍同槽以新入队为准
    source: docs/spec/design/functional-points-counter-filter.md#CF-FP-006
    responsibility: 本层 CounterFilter 的时钟沿语义；跨模块同拍顺序由 DCache 顶层承担
    requirements: [CF-SAMECYCLE]
requirements:
  - id: CF-RESET
    statement: 复位清空 15 个 entry 的 valid/payload、enq/deq 指针和 last3CycleAlloc；复位释放后所有查询返回 0 直到有 load 入队
    precondition: 复位至少保持 5 个时钟沿且期间所有 valid 输入为 0，以冲干净无复位出队流水
    observation: 复位释放后各查询端口的 resp，以及后续入队/查询行为
    timing: 复位生效沿清空状态，复位释放后的时钟沿按正常时序工作
    source: docs/spec/design/functional-points-counter-filter.md#CF-FP-001
    basis: confirmed
  - id: CF-RESET-PIPE
    statement: 3 级出队计数流水寄存器未包含在复位域内；短复位后首个时钟沿可能按残留旧值出队并导致 FIFO 永久偏移
    precondition: 复位前存在非零出队计数流水，且复位持续时间不足以冲干净该流水
    observation: 短复位释放后的查询命中、FIFO 后续入队/出队与指针行为
    timing: 短复位释放后的首个时钟沿起可见
    source: docs/spec/design/functional-points-counter-filter.md#CF-FP-001
    basis: confirmed
    next_action: 向设计 owner 确认该无复位流水是否由上游修复，以及短复位偏移是否作为系统前提接受
  - id: CF-ENQ
    statement: io_ld_in_i_valid=1 时同拍按端口顺序 0→1→2 把 idx/way 写入连续 FIFO 槽位，无效端口不占槽位
    precondition: 复位完成，入队端口输入满足公开位宽与端口编码
    observation: 后续查询对已入队 (idx, way) 的命中结果与顺序影响
    timing: 入队边沿之后对新查询可见
    source: docs/spec/design/functional-points-counter-filter.md#CF-FP-002
    basis: confirmed
  - id: CF-QUERY
    statement: 对任一查询端口，resp = req_valid && 存在 valid entry 使 entry.idx == req.idx 且 entry.way == req.way；3 个查询端口相互独立，无效查询恒为 0
    precondition: 查询使用公开端口位宽内的 idx/way
    observation: 同拍 3 个查询端口的组合 resp
    timing: 组合响应，基于当前已提交 entry 集合
    source: docs/spec/design/functional-points-counter-filter.md#CF-FP-003
    basis: confirmed
  - id: CF-LIFETIME
    statement: 条目在入队边沿后对查询可见并保持 4 个时钟沿（age 0..3），第 4 个沿之后被 dequeue 清除；dequeue 数量是 4 拍前的入队数量
    precondition: 合法入队历史与足够时钟沿推进
    observation: 连续时钟沿上对该条目的查询结果从命中变为未命中
    timing: 入队沿之后 4 个可见周期，随后过期
    source: docs/spec/design/functional-points-counter-filter.md#CF-FP-004
    basis: confirmed
  - id: CF-CAPACITY
    statement: 同拍多个端口可写入相同 (idx, way) 形成多个 entry；FIFO 有 15 个物理槽但合法在途上限为 4 个可见周期 × 3 端口 = 12 项；连续满带宽时入队与出队平衡、不覆盖未出队 entry，指针在 15 处回绕
    precondition: 合法输入在连续满带宽与重复身份下运行
    observation: 连续周期内各身份的查询命中/过期结果以及满载边界行为
    timing: 指针回绕与 4 拍延迟出队共同作用
    source: docs/spec/design/functional-points-counter-filter.md#CF-FP-005
    basis: confirmed
  - id: CF-SAMECYCLE
    statement: 查询使用当前已提交 entry 集合，同拍入队 entry 在下一个时钟沿之后才可见；同拍 dequeue 与 enqueue 命中同一槽位时以新入队为准
    precondition: 存在同拍入队与查询，或同拍入队与出队命中同一槽位
    observation: 同拍查询 resp 与下一沿之后的查询 resp
    timing: 查询为组合、入队在边沿提交
    source: docs/spec/design/functional-points-counter-filter.md#CF-FP-006
    basis: confirmed
checkpoints:
  - id: CK-RESET
    requirement: CF-RESET
    stimulus: 按合同保持复位至少 5 拍且输入全 0 后释放，再发起合法入队与查询
    observation: 复位后各查询端口 resp 与入队后的命中变化
    comparison: 与独立 FIFO 模型在复位后空态比较，并核对后续正常行为
    completion: 复位释放后先观察至少一个无入队周期的 3 个查询端口均为 0，再完成一次合法入队后的命中比较；有界观察窗口内无额外非零响应
  - id: CK-RESET-PIPE
    requirement: CF-RESET-PIPE
    stimulus: 先制造非零出队计数流水，再施加短复位并立即发起合法流量
    observation: 短复位释放后查询 resp、后续入队/出队与指针行为
    comparison: 与合同定义的长复位后独立模型比较，保留真实偏离证据
    completion: 记录短复位后连续有界周期内的查询响应并与长复位模型逐拍对账，确认是否出现永久偏移；该检查不能以长复位结果替代
  - id: CK-ENQ
    requirement: CF-ENQ
    stimulus: 以不同端口组合和不同 idx/way 发起合法入队，包含无效端口
    observation: 后续查询端口对每个入队身份的命中
    comparison: 与独立输入历史模型比较，核对端口顺序与无效端口不占槽位
    completion: 对每个有效入队端口写入的身份在可见窗口内完成命中查询比较，对无效端口身份确认不产生命中；窗口结束后确认过期
  - id: CK-QUERY
    requirement: CF-QUERY
    stimulus: 3 个查询端口并行发起命中、未命中与 req_valid=0 查询，覆盖 way 与 idx 区间
    observation: 同拍 3 个查询端口的组合 resp
    comparison: 与独立 entry 集合模型逐端口逐位比较，并核对无效查询恒 0
    completion: 在条目有效窗口内对 3 个查询端口同拍采样并逐位比较，覆盖命中、未命中、req_valid=0、4 个 way 与 idx 边界；窗口结束后确认不再命中
  - id: CK-LIFETIME
    requirement: CF-LIFETIME
    stimulus: 入队单个或多个身份后在连续时钟沿逐拍查询
    observation: 每个时钟沿的命中/未命中变化
    comparison: 与独立 4 拍生命周期模型逐拍比较 age 0..3 命中与过期 miss
    completion: 从入队后第一个可观察周期起逐拍比较直到确认过期，至少覆盖 age 0..3 命中与随后 miss；每拍结果与独立模型一致
  - id: CK-CAPACITY
    requirement: CF-CAPACITY
    stimulus: 连续多拍满带宽入队、重复身份、不同身份与指针回绕场景
    observation: 连续周期内各查询端口的命中/过期与满载边界
    comparison: 与独立 FIFO/生命周期模型比较，核对无丢失、无重复、无未出队覆盖
    completion: 连续满带宽与重复/不同身份历史运行至超过 15 槽回绕并排空，逐拍查询比较所有在途身份并在结束时确认无残留命中；合法在途占用不超过 12 项
  - id: CK-SAMECYCLE
    requirement: CF-SAMECYCLE
    stimulus: 构造同拍入队与查询、同拍入队与出队命中同一槽位的合法历史
    observation: 同拍查询 resp 与下一沿之后的查询 resp
    comparison: 与独立同拍语义模型比较，核对已提交集合与下一沿可见性
    completion: 同拍查询必须只反映已提交集合（新入队身份为未命中），下一沿查询必须命中；同槽位入队/出队碰撞后按新入队身份在可见窗口内命中并在过期后 miss
```
