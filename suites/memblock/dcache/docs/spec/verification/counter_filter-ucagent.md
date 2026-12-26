
# CounterFilter 验证规格

## 范围、行为划分与观察

本规格把设计规格中的 7 条要求展开为可执行场景与结果矩阵。DUT 是 `CounterFilter`
（`public-9b0eeb0a5` / `DefaultConfig`，RTL SHA-256 `c4c6d80...`）。激励只通过公开
端口：3 个入队端口 `io_ld_in_{0,1,2}_valid/bits_idx/bits_way`，3 个查询端口
`io_query_{0,1,2}_req_valid/req_bits_idx/req_bits_way`，以及 `clock`/`reset`；观察只
取 3 个组合输出 `io_query_{0,1,2}_resp`。

行为按 FG 分为：复位与空态（含短复位流水疑点）、入队身份保存、组合查询、4 拍生命周期、
重复与容量回绕、同拍语义。每个场景的预期来自独立输入历史模型（不读取 DUT 内部
`entries_*`/`valids_*`/指针作为答案），并在每个时钟沿的查询响应上逐端口比较。入队
在上升沿采样，查询响应为组合输出；测试在每个上升沿前/后按固定采样相位读取，保证
同拍入队与查询的可见性判据一致。

合法输入域为公开位宽内的任意 idx/way 与任意端口 valid 组合；合同声明无 ready/背压，
合法在途占用不超过 12 项。定向场景覆盖端口组合、way 0..3、idx 边界/中段、重复身份、
连续满带宽、指针回绕、age 0..3/过期与同拍查询；混合随机场景在合法域内抽样补组合，
不要求全笛卡尔积。已知偏离 `CF-DEQUEUE-PIPELINE-NO-RESET` 单列为 active 场景，真实
结果保留并在后续归因，不用长复位结果替代。

## 行为矩阵

| 行为族 × 结果域 | 复位/空态 | 入队身份 | 查询命中 | 生命周期 | 容量/回绕 | 同拍语义 |
|---|---|---|---|---|---|---|
| 定向计划 | `planned`：M-RESET-EMPTY、M-RESET-PIPE-EMPTY/OFFSET | `planned`：M-ENQ-PORT-COMBOS、M-ENQ-IDX-WAY-RANGE | `planned`：M-QUERY-INDEPENDENT、M-QUERY-INVALID、M-QUERY-WAY-IDX | `planned`：M-LIFETIME-AGE03、M-LIFETIME-EXPIRE | `planned`：M-CAPACITY-DUPLICATE、M-CAPACITY-FULLBANDWIDTH、M-CAPACITY-WRAP、M-MIXED-LEGAL | `planned`：M-SAMECYCLE-SAME-CYCLE、M-SAMECYCLE-NEXT-EDGE；`out-of-domain`：M-SAMECYCLE-COLLISION |
| 处置/缺口 | 长复位与短复位分别检查；短复位预期保留真实偏离 | 无效端口不占槽位 | 3 端口独立、无效查询恒 0 | age 0..3 命中与 age 4 后 miss | 合法在途 ≤12；回绕超过 15 槽 | 同槽碰撞仅在满 15 槽/复位偏移后可达，合法域内出域并记录残余 |

`M-SAMECYCLE-COLLISION` 的合法域说明：FIFO 物理深度 15，而合同合法在途上限是 12；
稳态合法输入下 `enqPtr` 与 `deqPtr` 相差 12 个槽，不会在同拍指向同一物理槽。该优先级
只在占满 15 槽（超出合法域）或复位偏移异常后可达，因此不作为合法功能反例；复位偏移
由 S-RESET-PIPE 单独检查。所有未执行结果不在本规格填写，后续以同轮运行 nodeid 写入
复核记录或报告。

```yaml
kind: verification
dut: CounterFilter
behavior_matrix:
  - id: M-RESET-EMPTY
    scenario: S-RESET-EMPTY
    checkpoint: CK-RESET
    outcome: 复位释放后空态查询恒为 0 且入队后正常命中
    status: planned
  - id: M-RESET-PIPE-EMPTY
    scenario: S-RESET-PIPE
    checkpoint: CK-RESET-PIPE
    outcome: 短复位释放后首个释放沿前空态查询为 0
    status: planned
  - id: M-RESET-PIPE-OFFSET
    scenario: S-RESET-PIPE
    checkpoint: CK-RESET-PIPE
    outcome: 短复位后新入队身份可见性与生命周期与独立复位模型一致
    status: planned
  - id: M-ENQ-PORT-COMBOS
    scenario: S-ENQ-PORTS
    checkpoint: CK-ENQ
    outcome: 各端口组合的有效身份全部命中且无效端口不占槽
    status: planned
  - id: M-ENQ-IDX-WAY-RANGE
    scenario: S-ENQ-RANGE
    checkpoint: CK-ENQ
    outcome: idx/way 全范围与边界精确匹配
    status: planned
  - id: M-QUERY-INDEPENDENT
    scenario: S-QUERY-PORTS
    checkpoint: CK-QUERY
    outcome: 3 个查询端口并行命中/未命中互不影响
    status: planned
  - id: M-QUERY-INVALID
    scenario: S-QUERY-PORTS
    checkpoint: CK-QUERY
    outcome: req_valid=0 查询恒为 0
    status: planned
  - id: M-QUERY-WAY-IDX
    scenario: S-QUERY-PORTS
    checkpoint: CK-QUERY
    outcome: 查询覆盖 4 个 way 与 idx 边界并精确匹配
    status: planned
  - id: M-LIFETIME-AGE03
    scenario: S-LIFETIME
    checkpoint: CK-LIFETIME
    outcome: 条目 age 0..3 命中
    status: planned
  - id: M-LIFETIME-EXPIRE
    scenario: S-LIFETIME
    checkpoint: CK-LIFETIME
    outcome: age 4 后同身份查询 miss
    status: planned
  - id: M-CAPACITY-DUPLICATE
    scenario: S-CAPACITY-DUP
    checkpoint: CK-CAPACITY
    outcome: 重复身份形成多个 entry 且命中持续到最晚 entry 过期
    status: planned
  - id: M-CAPACITY-FULLBANDWIDTH
    scenario: S-CAPACITY-FULLWRAP
    checkpoint: CK-CAPACITY
    outcome: 连续满带宽 12 项在途保持入队/出队平衡且无丢失
    status: planned
  - id: M-CAPACITY-WRAP
    scenario: S-CAPACITY-FULLWRAP
    checkpoint: CK-CAPACITY
    outcome: 指针回绕超过 15 槽后身份仍正确命中与过期
    status: planned
  - id: M-SAMECYCLE-SAME-CYCLE
    scenario: S-SAMECYCLE
    checkpoint: CK-SAMECYCLE
    outcome: 同拍入队对同拍查询不可见
    status: planned
  - id: M-SAMECYCLE-NEXT-EDGE
    scenario: S-SAMECYCLE
    checkpoint: CK-SAMECYCLE
    outcome: 同拍入队下一沿查询可见
    status: planned
  - id: M-SAMECYCLE-COLLISION
    scenario: S-SAMECYCLE
    checkpoint: CK-SAMECYCLE
    outcome: 同拍 dequeue 与 enqueue 命中同一槽位时以新入队为准
    status: out-of-domain
    reason: 合法在途上限为 12 小于物理深度 15，稳态合法输入下 enqPtr 与 deqPtr 不会指向同一物理槽；该优先级仅在满 15 槽或复位偏移异常后可达，作为残余披露，复位偏移由 S-RESET-PIPE 检查
  - id: M-MIXED-LEGAL
    scenario: S-MIXED-LEGAL
    checkpoint: CK-CAPACITY
    outcome: 混合合法流量逐拍 3 查询端口与独立模型一致
    status: planned
scenarios:
  - id: S-RESET-EMPTY
    requirement: CF-RESET
    stimulus: 上电后保持 reset 至少 5 个上升沿且所有 valid=0；释放后先在无入队周期用 3 个查询端口分别以 req_valid=1/0 与不同 idx/way 查询，再在入队端口 0 送一个合法身份 (idx=0x5A, way=2)，下一沿及后续周期查询该身份与其他身份
    expected: 复位释放后无入队时所有 query resp=0（无论 req_valid 或 idx/way）；入队后下一个可观察周期起该身份在 age 0..3 命中，其他身份不命中，过期后 miss
    oracle: 独立 FIFO/生命周期模型与 functional-points-counter-filter.md CF-FP-001/CF-FP-003
    completion: 复位后空态 3 端口查询比较完成，入队后命中/未命中及过期比较完成，有界窗口内无额外非零响应
    status: active
  - id: S-RESET-PIPE
    requirement: CF-RESET-PIPE
    stimulus: 长复位后连续 4 拍在 3 个入队端口写满有效身份以形成非零出队计数流水；随后仅保持 reset 1 个上升沿且所有输入为 0，释放后立即在入队端口 0 写一个不同身份并在多个周期逐拍查询
    expected: 按合同复位清空全部状态；释放后空态查询为 0，新入队身份在 age 0..3 命中并在过期后 miss，与独立长复位模型一致；若出现永久偏移则保留真实 FAIL
    oracle: 独立 FIFO/生命周期模型（以合同定义的复位语义为准）与 functional-points-counter-filter.md CF-FP-001 及 CF-DEQUEUE-PIPELINE-NO-RESET 记录
    completion: 短复位后空态查询与至少一个完整入队/查询/过期窗口逐拍比较完成，保留与独立模型的首次偏差和后续影响
    status: active
  - id: S-ENQ-PORTS
    requirement: CF-ENQ
    stimulus: 长复位后依次以端口子集 {0}、{1}、{2}、{0,1}、{0,2}、{1,2}、{0,1,2} 入队互不相同的合法 idx/way；每次入队后的下一个可观察周期用 3 个查询端口查询所有写入身份以及未写入端口的身份
    expected: 每个有效入队端口的身份均命中，多端口同拍写入的身份全部可见，无效端口不产生额外 entry（查询其身份为 0）；过期后均 miss
    oracle: 独立输入历史/FIFO 模型与 CF-FP-002/CF-FP-003
    completion: 7 种端口子集各完成一次有效端口命中比较和无效端口不命中比较，并确认过期
    status: active
  - id: S-ENQ-RANGE
    requirement: CF-ENQ
    stimulus: 长复位后分轮在 3 个入队端口写入 idx 边界与中段值（0x00、0x01、0x7F、0x80、0xFE、0xFF）与 way 0..3 的组合；每轮用 3 个查询端口同时查询已写入身份及仅 idx 或仅 way 不同的相邻身份
    expected: idx 与 way 同时相等才命中，任一字段不同均不命中；4 个 way 与 idx 边界/中段均被精确保存和查询
    oracle: 独立输入历史模型与 CF-FP-002/CF-FP-003
    completion: 所有声明边界 idx 与 4 个 way 至少完成一次命中比较，相邻不同身份完成未命中比较，过期后确认 miss
    status: active
  - id: S-QUERY-PORTS
    requirement: CF-QUERY
    stimulus: 长复位后入队多个互不相同身份（覆盖不同 way 与 idx），在同一拍对 3 个查询端口并行设置命中/未命中/req_valid=0 组合；后续拍交换端口角色并查询 4 个 way 与 idx 边界，最后查询已过期身份
    expected: 每个查询端口独立输出 req_valid && 存在匹配有效 entry；3 端口同拍组合逐位正确，req_valid=0 恒为 0，已过期身份不命中
    oracle: 独立 entry 集合模型与 CF-FP-003
    completion: 同拍 3 端口命中/未命中/无效组合逐位比较完成，覆盖 4 个 way 与 idx 边界，过期后确认不再命中
    status: active
  - id: S-LIFETIME
    requirement: CF-LIFETIME
    stimulus: 长复位后在端口 0 入队身份 A，从入队沿后第一个可观察周期起连续多拍在查询端口查询 A；在后续拍再入队身份 B 并逐拍查询 B；保持空闲足够周期直到两者过期
    expected: 每个身份在入队后 4 个可见周期（age 0..3）命中，第 4 个时钟沿之后查询变为 miss；不同入队时刻的身份按各自生命周期独立过期
    oracle: 独立 4 拍生命周期模型（dequeue 数量为 4 拍前入队数量）与 CF-FP-004
    completion: A、B 从各自首个可观察周期起逐拍比较直到均确认过期，命中/未命中序列与独立模型一致
    status: active
  - id: S-CAPACITY-DUP
    requirement: CF-CAPACITY
    stimulus: 长复位后在同一拍由 3 个入队端口写入相同身份并连续保持 2 拍，形成多个重复 entry；期间每拍查询该身份；停止入队后逐拍查询直到过期；再用另一身份重复类似组合
    expected: 重复身份形成多个 entry，查询命中持续到最晚入队的 entry 过期，不提前 miss、不丢失；排空后同身份查询为 miss
    oracle: 独立多 entry 生命周期模型与 CF-FP-005
    completion: 重复身份连续入队、逐拍命中、排空后过期比较完成，确认无额外响应
    status: active
  - id: S-CAPACITY-FULLWRAP
    requirement: CF-CAPACITY
    stimulus: 长复位后连续 8 拍每拍在 3 个入队端口写入 3 个不同身份以保持满带宽并越过 15 槽回绕；每拍用 3 个查询端口检查最早、最新及中间在途身份；停止入队后连续排空并逐拍查询所有身份直到全部过期；重新填满到 12 项在途后分别以 1 个和 2 个有效入队端口继续合法入队，配合早先条目的过期保持占用不超过 12 项
    expected: 合法在途占用不超过 12；每拍入队与 4 拍前入队数平衡；所有身份在各自 4 个可见周期命中、过期后 miss；指针回绕不造成丢失、重复命中或覆盖未出队 entry；满在途 12 项下 1/2 端口合法入队不丢失新身份且不提前清除早先条目
    oracle: 独立 FIFO/生命周期模型（15 槽回绕、4 拍延迟出队）与 CF-FP-005
    completion: 连续满带宽超过 15 槽入队并完全排空，逐拍比较所有在途身份，覆盖满在途占用度与 0/1/2/3 入队端口数的合法组合，结束时无残留命中且无额外响应
    status: active
  - id: S-SAMECYCLE
    requirement: CF-SAMECYCLE
    stimulus: 长复位后在空闲状态同拍对端口 0 入队新身份 N 并在 3 个查询端口查询 N；下一沿及后续周期继续查询 N。随后在已有身份 E 有效期间同拍入队新身份 N2 并同时查询 E 与 N2；继续运行到两者过期
    expected: 同拍查询只反映已提交集合，N 在同拍查询为 0、下一沿起命中；E 同拍仍命中，N2 同拍为 0、下一沿起命中；过期后均 miss
    oracle: 独立同拍语义模型与 CF-FP-006
    completion: 同拍查询与下一沿查询逐位比较完成，N/N2 生命周期结束并确认 miss；同槽位碰撞按矩阵处置记录为合法域外残余
    status: active
  - id: S-MIXED-LEGAL
    requirement: CF-CAPACITY
    stimulus: 长复位后在合法输入域内生成可重放的混合入队/查询历史：每拍 0..3 个端口有效，随机选择 idx/way，同时用 3 个查询端口查询已入队身份、未入队身份和 req_valid=0，持续多个周期后停止入队并排空
    expected: 每个时钟沿的 3 个查询响应与独立输入历史/生命周期模型逐位一致，合法在途不超过 12，排空后无残留命中
    oracle: 独立输入历史 FIFO/生命周期模型与 CF-FP-001..006
    completion: 本场景在固定种子下运行并逐拍比较所有查询响应，结束时确认全部在途身份过期；实际节点和种子在后续运行记录中核对
    status: active
```
