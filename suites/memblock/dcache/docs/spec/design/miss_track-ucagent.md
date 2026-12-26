
# MissTrack 设计规格

## 范围与来源

本工程独立验证固定香山基线 `public-9b0eeb0a5` / DefaultConfig 下的 `MissTrack`。
任务输入为 `MissTrack/inputs/README.md`、`provenance.json` 登记的锁定发布 RTL：
`rtl/miss_track/MissTrack.sv`（SHA-256 `3cfdd5c5...f7708ee`）与
`rtl/miss_track/RRArbiter4_MissTrackEntry.sv`（SHA-256
`fad8b63b...24f0c`），以及 `MissTrack/inputs/reference/` 下的旧基线合同、历史测试
和证据。旧基线 PASS 只作参考，不作为本轮任何功能的信用。

资料模式为 `provided`，`UTProject(action="inspect")` 登记的资料文件与 RTL 路径见
`ut_project/results/input_inventory.json`。

## DUT、参数与版本

- DUT / top：`MissTrack`（生成模块，Verilator 顶层）。
- 层次：DCache load/miss 中层的 16 项推测 miss 历史表（`functional-points-miss-track.md`）。
- 基线：XiangShan `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，`public-9b0eeb0a5`，
  DefaultConfig；RTL 来自锁定发布包，文件哈希见 `MissTrack/inputs/provenance.json`。
- 本工程不新增 RTL 参数、不改受验 RTL；仿真器为 Verilator，原生构建按
  `rtl/miss_track/filelist.f` 所列两个源码文件。
- 实际导出端口（以本轮 RTL 为准）：
  - 时钟复位：`clock`、`reset`。
  - 3 条负载流水 lane：`io_loads_<0..2>_s0_valid`、`io_loads_<0..2>_s0_vaddr[49:0]`、
    `io_loads_<0..2>_s2_valid`、`io_loads_<0..2>_s2_bits_vaddr[49:0]`、
    `io_loads_<0..2>_s2_bits_way[3:0]`。
  - 安装：`io_install_valid`、`io_install_bits_vaddr[49:0]`、`io_install_bits_way[3:0]`。
  - 失效：`io_invalidate_valid`、`io_invalidate_bits_idx[7:0]`、`io_invalidate_bits_way[3:0]`。
  - 清除：`io_clear`。
  - 输出：每 lane 单 bit `io_spec_<0..2>`，不是独立的 valid/candidate 双信号。

## 责任边界

本 DUT 负责：维护 16 项表项（`valid`、8-bit `idx`、44-bit `src_vline`、2-bit
`way_index`），在同拍安装与 S2 训练事件中按合并键去重、更新或经单插入端口轮转仲裁写入，
处理 `invalidate` 与 `clear` 的清除效果，并在 S0 采样后在下一拍对外给出每 lane 的
推测候选指示 `io_spec_<n>`。

本 DUT 不负责：虚地址到物理地址翻译、MSHR/owner 分配与退休、load 流水 S1/S2 数据通路、
DCache 顶层连线与旁路消费。上述内容不能由本层仿真声称已验证。当前实际端口也没有旧合同中
的 `paddr`、`mshr_id`、`owners`、`s2_hit`、`io_alloc_*`、独立 `io_spec_*_valid/candidate`
等信号；这些旧基线行为不在本端口合同内，不能在当前 RTL 上按旧文档直接断言。

## 资料一致性与待确认项

`docs/spec/design/functional-points-miss-track.md`（及历史
`miss-track-20261024.md`）描述的是旧版接口/语义：16 项、8-bit index、5-bit hash、
4-way，带 `paddr` block 比较、`owners`/`mshr_id`、pending/resident 分类、age 替换、
retained 气泡、`valid/candidate` 双输出。当前 RTL 只有 44-bit `src_vline`、2-bit
`way_index`、S0/S2 路径和单 bit `io_spec_<n>`，且没有 hash/paddr/owner/age 字段。
两者冲突时保留两侧证据，不自动按 RTL 改平旧文档。以下待确认项单列：

| 待确认项 | 当前处理 | 关闭条件 |
|---|---|---|
| 旧功能点 MT-FP-002/004/005（paddr/hash/owner/pending/multi-hit 抑制）与当前端口不符 | 仅按当前 RTL 的可见行为和结构记录为 `inferred`/`open`，不冒充 `confirmed` | 设计 owner 提供适配新接口的合同或确认旧条款不适用 |
| 事件合并/更新键是 `idx + way_index` 而非旧合同同 line；更新会改写已有表项 `src_vline` | 记录为 RTL 观察到的候选语义，待合同确认 | 设计 owner 确认是否预期 |
| S2 训练受同拍/上一拍 `invalidate` 与上一拍 `clear` 抑制 | 记录为 RTL 推断语义，待合同确认 | 设计 owner 确认 |
| 表满后替换由 `nextVictim` 指针轮转，不再使用 age | 记录为 RTL 推断语义，待合同确认 | 设计 owner 确认 |
| S0 无历史/多匹配/气泡时单 bit `io_spec` 的取值约定 | 按 RTL 结构记录推断，待合同确认 | 设计 owner 确认外部 candidate 语义 |
| `RRArbiter4_MissTrackEntry` 无复位端口，`lastGrant` 不随 DUT `reset` 清零 | 风险候选；动态仅能观察 Verilator 初始值与重置后行为 | 设计 owner 确认上电/复位授权顺序 |

## 主要风险

1. 旧合同与新 RTL 端口语义冲突，若沿用旧断言会得到伪结论；所有 expected 必须基于当前
   独立模型和已登记的来源依据，不能读取 DUT 内部状态反推答案。
2. `io_spec_<n>` 是单 bit 组合输出且依赖当前拍 `io_clear`；观察必须按 S0→下一拍的时序
   采样，不能把端口问题当成内部状态已验证。
3. 表更新存在多事件合并、更新优先于插入、单端口 RR 仲裁和丢弃未授权事件；测试需区分
   合并键、优先级、仲裁授权与丢弃，不能假定固定 install 优先。
4. 替换策略与寿命、同拍失效/清除、上一拍失效/清除对 S2 训练的抑制、连续查询与 lane
   独立性均可能形成边界交叉；随机激励需保证真实流水可驱动条件。
5. `RRArbiter4` 状态无复位，复位后首次仲裁受仿真初始状态影响；需要在报告中披露且不把
   未定义/未确认行为写成已确认硬件保证。
6. 仅公开端口可观察，内部表/状态需通过后续合法事务的外部行为间接核对；无法由端口观测的
   旧合同字段保持未证明而非补零。

## 覆盖目标与退出条件

覆盖目标按任务约定执行，不降低目标或扩大豁免：

- 功能覆盖：验证规格中所有 `active` 场景及其 planned 行为矩阵单元在真实 DUT 上执行，
  功能覆盖组达到 100% 的定义命中；每个必验功能点/检查点有对应场景和比较证据。
- 原生覆盖：Verilator 原生行覆盖对当前构建的全部可执行物理行采集并复核；所有零点逐项
  给出 `gap`/`justified`/`optional` 处置和独立依据。分支/toggle 计入审阅并逐项处置，
  不用删除 bin、降低 goal 或扩大排除范围换取绿色结果。
- 运行证据：保留本轮真实 `results/<run-id>` 回执，记录版本、构建、用例精确 nodeid、
  固定 seed=1、workers=1 和命中数/分母；保留真实 FAIL/ERROR/XFAIL/UNCERTAIN 与覆盖缺口。

交付区分两种判定：

1. **流程完成（报告交付）**：所有启用阶段完成并通过检查；原生构建、冒烟、场景用例、
   全量回归、覆盖审阅和中文报告均存在且互相一致；未确认要求、排除范围和残余缺口在报告
   与验证规格中如实披露。流程完成不等于硬件通过。
2. **硬件通过（验收）**：所有已确认及有独立依据的必验要求在真实 DUT 的同轮全量运行中
   有通过证据，无未归因 FAIL/ERROR；功能与原生覆盖目标达成或不存在必验缺口；合同中
   无未关闭的阻塞性待确认项。若存在真实设计失败、未确认关键 contract 或未查清必测
   行为，则硬件验收保持未通过/INCOMPLETE，不能用报告交付代替。

## 观察点精度与未证明义务

| id | 字段/行为 | 内部语义宽度 | 实际观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-01 | 每 lane 推测候选指示 | `s1Resident`/`s1Sampled` 各 1 bit | `io_spec_<0..2>` 单 bit | 旧合同期望 valid+candidate 双信号 | 端口裁剪/语义变化，必须按当前端口确认 | 设计 owner 提供新接口消费者合同 | DCache 上层执行 | 不能声称双输出或 multi-hit 抑制已验证 |
| OBS-02 | 表项 `valid/idx/src_vline/way_index` | 1+8+44+2 bit ×16 | 无直接输出 | 本层内部状态，仅通过后续查询/替换间接观察 | 保留但可间接核对 | 通过合法安装/训练/失效/清除后查询推断 | 本层 | 不能直接读取表项作为 oracle |
| OBS-03 | 旧 `paddr/mshr_id/owners/pending/hash/age` | 旧基线内部语义 | 当前端口不存在 | 旧功能点要求 | 不适用/未证明 | 确认旧条款不适用于新接口 | 旧合同 owner | 旧 MT-FP-002/004/005/008/009 不能计为本轮通过 |
| OBS-04 | `RRArbiter4.lastGrant` 初始/复位状态 | 2 bit 内部状态，无 reset 输入 | 无输出；仅能由多事件竞争结果间接推断 | 复位后首次仲裁确定性 | 风险候选，未证明 | 设计 owner 确认复位/上电授权规则 | 上层/设计 | 不能声明任意复位后首次授权固定，仅记录实测 |

## 功能要求

以下要求描述“在前提 C 下发生事件 E，产生结果 R、禁止副作用 F、在给定时序内可观察”。
`confirmed` 引用启动时已提供且内容未变化的旧基线功能点中与当前端口仍然一致的部分；
其余仅由当前 RTL 推断的语义标为 `inferred`，关键规则无法确定时标为 `open`。

```yaml
kind: design
dut: MissTrack
behavior_groups:
  - id: FG-RESET-INDEX
    behavior: 表项索引计算、复位清表与复位后无历史基线、3 lane 共享表与独立输出状态。
    source: docs/spec/design/functional-points-miss-track.md#关键地址函数; rtl/miss_track/MissTrack.sv#L812-L889
    responsibility: 本层 MissTrack 的表索引与复位状态；不包含上层虚拟地址产生与 DCache 复位清扫。
    requirements: [MT-INDEX, MT-RESET, MT-LANES]
  - id: FG-EVENT-ENTRY
    behavior: install 与 3 lane S2 训练事件的合法域、单 bit way 编码、失效同拍抑制与写表。
    source: docs/spec/design/functional-points-miss-track.md#MT-FP-001; rtl/miss_track/MissTrack.sv#L148-L274
    responsibility: 本层 MissTrack 的表项生成/训练；不包含 load 流水 S2 数据与命中判定来源。
    requirements: [MT-INSTALL, MT-INSTALL-INV, MT-S2TRAIN, MT-WAY-ENCODE]
  - id: FG-QUERY
    behavior: S0 采样后下一拍每 lane 的单 bit io_spec 结果，覆盖唯一命中、无匹配、多匹配与气泡。
    source: rtl/miss_track/MissTrack.sv#L571-L702,L1087-L1169,L1398-L1400
    responsibility: 本层 MissTrack 的推测查询输出；不包含 DCache 对 candidate 的消费决策。
    requirements: [MT-QUERY-UNIQUE, MT-QUERY-MISS, MT-QUERY-MULTI, MT-QUERY-BUBBLE]
  - id: FG-MAINT
    behavior: invalidate 按 idx+way 清除、clear 全表清空与输出压制、跨拍抑制副作用。
    source: docs/spec/design/functional-points-miss-track.md#MT-FP-006; rtl/miss_track/MissTrack.sv#L703-L750,L1083-L1086
    responsibility: 本层 MissTrack 的失效/清除语义；不包含上层 cache tag 一致性与 flush 策略。
    requirements: [MT-INVALIDATE, MT-CLEAR, MT-CLEAR-SUPP]
  - id: FG-EVENT-MERGE-ARB
    behavior: 多事件按 idx+way_index 合并/更新已有表项、单插入端口轮转仲裁与丢弃、表项替换与 nextVictim 指针。
    source: docs/spec/design/functional-points-miss-track.md#MT-FP-007; rtl/miss_track/MissTrack.sv#L288-L313,L751-L805,L1170-L1176
    responsibility: 本层 MissTrack 的事件合并、单端口仲裁与替换；不包含旧 alloc/owner 生命周期。
    requirements: [MT-EVENT-MERGE, MT-EVENT-ARB, MT-ARB-ORDER, MT-REPLACE]
requirements:
  - id: MT-INDEX
    statement: 表项索引 idx 为 8 bit，等于 {XOR(vaddr[47:12] 的 18 个 2-bit 对), vaddr[11:6]}；事件与失效按该 idx 及 4-bit way 处理。
    precondition: 合法安装/S2 训练/失效输入携带 50-bit 虚拟地址或 8-bit idx。
    observation: 通过单 way 安装/训练后 S0 查询对应 vline 是否命中，以及失效/合并在 idx 上的效果观察。
    timing: 组合计算，随事件写入在时钟上升沿生效；S0 同拍查询使用更新前的表。
    source: docs/spec/design/functional-points-miss-track.md#关键地址函数
    basis: confirmed
  - id: MT-RESET
    statement: reset 有效时清空 16 项表的 valid 与字段、previousInvalidate、previousClear、s1Resident_*、s1Sampled_* 与 nextVictim，使 S0 查询在复位释放后表现为无历史候选。
    precondition: reset 在时钟边沿有效。
    observation: 复位后先发有效 S0 查询，下一拍观察 io_spec_<n>；表内容只能通过后续查询间接确认。
    timing: 同步复位在有效时钟上升沿生效；复位后下一拍 io_spec 反映空表。
    source: rtl/miss_track/MissTrack.sv#L812-L889
    basis: inferred
    next_action: 请设计 owner 确认同步复位范围是否包含仲裁器 lastGrant 及上电初始态。
  - id: MT-LANES
    statement: 3 条 load lane 共享同一张 16 项表与同一事件合并/插入路径，但各自独立保存 S0 采样标记与唯一命中结果并独立驱动 io_spec_<0..2>。
    precondition: 激励遵守真实 load 流水时序（S2 只对已有 S0 的 lane 在后续拍给出；见责任边界）。
    observation: 在同一时钟周期对 3 个 lane 分别驱动 S0 与 S2，逐 lane 采样 io_spec_<0..2> 并与独立模型比较。
    timing: S0 在 t 拍采样，结果在 t+1 拍 io_spec 输出有效；S2 事件在所在拍上升沿写入。
    source: rtl/miss_track/MissTrack.sv#L48-L73
    basis: inferred
    next_action: 旧合同说明输出按 lane，但未给出新单 bit 端口的 lane 时序；请设计 owner 确认。
  - id: MT-INSTALL
    statement: 当 io_install_valid 有效且 io_install_bits_way 恰为一个 bit 时，把 {idx(vaddr), src_vline=vaddr[49:6], way_index(编码)} 作为 resident 表项写入；多 bit way（popcount≠1）的安装被忽略。
    precondition: install_valid 有效且无同拍冲突失效；way 编码只在单 bit 时有意义。
    observation: 安装后在允许 S0 查询的下一拍，用相同 vline 查询应得到 io_spec=0（命中）；多 bit 安装后仍无历史 io_spec=1。
    timing: 安装在时钟上升沿写入；同拍 S0 查询仍按写入前的表判定。
    source: docs/spec/design/functional-points-miss-track.md#MT-FP-001
    basis: confirmed
  - id: MT-INSTALL-INV
    statement: 安装事件在写表的同一拍若 io_invalidate_valid 有效、invalidate idx 等于安装 vaddr 的 idx 且 invalidate way 与安装 way 有交集，则安装被抑制（不产生插入/更新）。
    precondition: install_valid 与有效单 bit way 且 invalidate_valid 有效。
    observation: 同拍安装+重合失效后查询该 vline，下一拍应表现为无历史 io_spec=1，且不出现该表项被后续查询命中。
    timing: 同拍组合抑制，时钟上升沿不写入。
    source: rtl/miss_track/MissTrack.sv#L148-L173
    basis: inferred
    next_action: 请设计 owner 确认同拍失效是否应压制安装。
  - id: MT-S2TRAIN
    statement: 当某 lane 的 io_loads_<n>_s2_valid 有效且其 s2_bits_way 恰为一个 bit 时产生训练事件，写入 {idx, src_vline, way_index} 的 resident 表项；多 bit way 忽略。训练事件被以下条件抑制：上一拍 clear、当前拍 invalidate 按 idx+way 命中、上一拍 invalidate 按 idx+way 命中。
    precondition: 当前端口没有 s2_hit 输入；合法 load 流水在 S2 有效时驱动 vaddr/way。
    observation: 训练后下一拍起用同 vline S0 查询得到 io_spec=0；被抑制条件下保持无历史/旧表结果。
    timing: 训练在所在拍上升沿生效；同拍 S0 使用更新前表；抑制寄存 previousClear/previousInvalidate 在下一拍仍作用。
    source: rtl/miss_track/MissTrack.sv#L212-L221
    basis: inferred
    next_action: 旧 MT-FP-003 描述 s2.hit 与多 bit way，当前端口无 s2_hit；请设计 owner 确认新训练条件与前后拍抑制规则。
  - id: MT-QUERY-UNIQUE
    statement: 在 t 拍 io_loads_<n>_s0_valid 有效且 s0_vaddr 的 44-bit src_vline 在表中恰有一条 valid 表项完整匹配时，若 t 拍与 t+1 拍均无 clear，则 t+1 拍 io_spec_<n>=0（命中/resident）。
    precondition: S0 有效；表内容来自之前合法事件或复位。
    observation: 在 t+1 拍采样 io_spec_<n>（单 bit）并与独立模型预测比较。
    timing: s0 匹配结果与采样在 t 拍上升沿寄存，t+1 拍组合输出；当前拍 clear 直接压制输出为 0。
    source: rtl/miss_track/MissTrack.sv#L571-L702,L1087-L1169,L1398-L1400
    basis: inferred
    next_action: 旧 MT-FP-004 使用 idx/hash/paddr block 匹配且双输出；请设计 owner 确认当前按 src_vline 唯一匹配及单 bit 极性。
  - id: MT-QUERY-MISS
    statement: S0 有效且无任何表项 src_vline 完整匹配时，若 t 拍与 t+1 拍均无 clear，则 t+1 拍 io_spec_<n>=1（候选）。
    precondition: S0 有效且表为空或无匹配项。
    observation: t+1 拍采样 io_spec_<n>，比较应为 1。
    timing: 与 MT-QUERY-UNIQUE 相同。
    source: rtl/miss_track/MissTrack.sv#L571-L702,L1087-L1169,L1398-L1400
    basis: inferred
    next_action: 请设计 owner 确认无历史/候选语义与新接口一致。
  - id: MT-QUERY-MULTI
    statement: 存在两条及以上 valid 表项的 src_vline 与 S0 vaddr 完整匹配时，t+1 拍 io_spec_<n>=1（候选），而不是旧合同的有效抑制。
    precondition: 表中至少两条表项拥有相同 src_vline 且不同 way_index/idx 合法存在，S0 有效。
    observation: t+1 拍采样 io_spec_<n>，并与独立模型比较为 1。
    timing: 与 MT-QUERY-UNIQUE 相同。
    source: rtl/miss_track/MissTrack.sv#L1087-L1169,L1398-L1400
    basis: inferred
    next_action: 旧 MT-FP-005 声称多命中时 valid=0；当前单 bit 端口仅能给出 candidate=1。请设计 owner 确认多命中语义。
  - id: MT-QUERY-BUBBLE
    statement: 若 t 拍对应 lane 的 s0_valid=0，则 t+1 拍该 lane io_spec=0（不保留上一次有效查询结果用于气泡输出）；连续气泡保持 0。
    precondition: S0 无效。
    observation: 在 t+1 拍采样 io_spec_<n>，比较应为 0。
    timing: s1Sampled 每拍寄存当前 s0_valid，无独立 retained 结果。
    source: rtl/miss_track/MissTrack.sv#L1113,L1141,L1169,L1398-L1400
    basis: inferred
    next_action: 旧 MT-FP-009 描述无复位 retained 寄存器；当前 RTL 无该语义。请设计 owner 确认气泡输出约定。
  - id: MT-INVALIDATE
    statement: invalidate 有效时，对每条 valid 表项，若 inv idx 等于表项 idx 且 inv way 与 (1<<table.way_index) 有交集，则该表项在时钟沿被清除（valid=0）；不改变其它不重叠表项的 idx/src_vline/way。
    precondition: io_invalidate_valid 有效且 idx/way 合法。
    observation: 失效后下一拍用被清除项 vline 查询得到 io_spec=1（若同拍无重装），未命中项仍可命中 io_spec=0。
    timing: 失效在所在拍上升沿生效；同拍事件还受抑制规则约束。
    source: docs/spec/design/functional-points-miss-track.md#MT-FP-006
    basis: confirmed
  - id: MT-CLEAR
    statement: io_clear 有效时在时钟沿清空全部表项 valid、复位 nextVictim=0，并在当前拍组合压制所有 io_spec_<n> 为 0；同拍不产生插入。
    precondition: clear 可在任意表状态有效。
    observation: clear 当拍 io_spec 全为 0；clear 后 S0 查询得到 io_spec=1。
    timing: 当前拍组合输出被 ~io_clear 压制；表清空与 nextVictim 复位在上升沿生效；上一拍 clear 抑制下一拍 S2 训练。
    source: docs/spec/design/functional-points-miss-track.md#MT-FP-006
    basis: confirmed
  - id: MT-CLEAR-SUPP
    statement: 上一拍 clear 会抑制下一拍所有 S2 训练事件（previousClear 寄存器）；clear 有效拍的单拍输出压制独立于表状态。
    precondition: clear 在前一拍或当前拍有效。
    observation: clear 后下一拍施加合法 S2 训练，随后查询应保持无历史（训练被抑制）；clear 当拍观察 io_spec=0。
    timing: previousClear 在 clear 拍上升沿寄存，作用于下一拍 S2 事件有效性。
    source: rtl/miss_track/MissTrack.sv#L217,L254,L298-L303,L1086
    basis: inferred
    next_action: 请设计 owner 确认 clear 对下一拍训练的跨拍抑制是否为预期。
  - id: MT-EVENT-MERGE
    statement: 同拍最多 4 个事件（事件0=install，事件1..3=loads0..2 的 S2 训练）按 {idx, way_index} 合并：同一键只保留顺序最早的有效事件（install > lane0 > lane1 > lane2）；若存在 valid 表项键相同，则更新该表项 src_vline 为该事件 vline（idx/way_index 保持），不占用插入端口；若无匹配则以插入候选进入仲裁。若同一周期多事件指向同一表项，只有规范事件可更新。
    precondition: 各事件自身有效条件成立（单 bit way、非 clear/invalidate 抑制）。
    observation: 经单事件/多事件组合后查询，检查哪条 vline 命中、旧 vline 是否被替换、是否只占用一个槽。
    timing: 合并与匹配组合计算，更新在上升沿写入；表项被更新后同拍 S0 仍见旧 vline。
    source: rtl/miss_track/MissTrack.sv#L288-L313,L507-L570,L897-L902
    basis: inferred
    next_action: 旧 MT-FP-007 说同 line(idx+paddr block) 合并且优先级 install>alloc>training；当前键为 idx+way_index 且无 alloc。请设计 owner 确认合并键与更新语义。
  - id: MT-EVENT-ARB
    statement: 未命中已有表项且未被合并的候选事件竞争单个插入端口，一拍最多授权一个事件写入；未获授权事件直接丢弃，不排队到下一拍；不同键事件间无固定优先级（轮转起点由仲裁器状态决定）。
    precondition: 多个不同键事件同拍有效且均未匹配现有表项。
    observation: 逐个检查哪些 vline 在后续查询中变为命中、哪些保持无历史；同一拍只能新增/改写一个被授权键。
    timing: RRArbiter4 在每个上升沿更新 lastGrant（仅当授权有效）；插入与表项字段更新在授权拍上升沿生效。
    source: docs/spec/design/functional-points-miss-track.md#MT-FP-007
    basis: confirmed
  - id: MT-ARB-ORDER
    statement: RRArbiter4 的授权优先序按当前 lastGrant 轮转（从 lastGrant 之后的下一个有效请求开始扫描），lastGrant 在成功授权后记录被选中的请求编号；该 2-bit 状态没有 reset 输入且不在 DUT reset 中清零。
    precondition: 仲裁器已运行若干授权或刚复位/上电。
    observation: 通过同拍多事件竞争后哪个键被写入间接观察授权顺序；复位后行为需按仿真初值分别记录。
    timing: 组合选择 + 上升沿更新 lastGrant。
    source: rtl/miss_track/RRArbiter4_MissTrackEntry.sv#L86-L98
    basis: inferred
    next_action: 请设计 owner 确认仲裁器无复位状态、上电与复位后首次授权优先级；并确认是否允许依赖 lastGrant 初值。
  - id: MT-REPLACE
    statement: 授权插入时，若插入前（经同拍失效后的 maintained 状态）存在 invalid 表项，则选择索引最低的 invalid 槽；否则选择 nextVictim 指定的表项替换（不看年龄）。每次成功插入后 nextVictim 更新为 (victim_index + 1) mod 16；clear 复位 nextVictim=0。表满后继续插入会淘汰该槽的旧表项。
    precondition: 表有空槽或满表，插入事件获得授权。
    observation: 通过后续查询观察新旧 vline 的命中与淘汰；空槽时最低槽优先只可从后续失效/替换布局间接核对。
    timing: victim 在插入拍上升沿写入，nextVictim 同拍更新。
    source: rtl/miss_track/MissTrack.sv#L751-L805,L1170-L1176,L891-L896
    basis: inferred
    next_action: 旧 MT-FP-008 使用 age 最大/最低索引 tie；当前无 age、用 nextVictim 轮转。请设计 owner 确认替换策略。
  - id: MT-WAY-ENCODE
    statement: 单 bit way 编码为 way_index：0b0001→0，0b0010→1，0b0100→2，0b1000→3；way_index 反转用于 invalidate 的 4-bit way 掩码匹配（1<<way_index）。popcount(way)!=1 的 install/train 事件无效。
    precondition: 事件 way 为 4-bit，单 bit 或多 bit。
    observation: 用不同单 bit way 安装后，通过匹配/不匹配 invalidate way 观察清除了哪些项；多 bit way 安装/训练无效果。
    timing: 组合编码，随事件写入或失效匹配生效。
    source: rtl/miss_track/MissTrack.sv#L185-L186,L703-L750
    basis: inferred
    next_action: 旧合同仅说明多 bit way 忽略，未给 2-bit 编码与失效解码；请设计 owner 确认编码。
checkpoints:
  - id: CK-INDEX
    requirement: MT-INDEX
    stimulus: 构造低 6 bit vaddr[11:6] 与高位 XOR 对分别变化的多组地址，分别以单 way 安装/S2 训练并经不同 idx 的 invalidate 清除。
    observation: 在写入后的 S0→下一拍采样 io_spec_<n> 是否命中，并在 invalidate 后检查被清除/保留项对查询的影响。
    comparison: 独立 Python 模型用同一 idx XOR 公式预测命中/失效结果；只比较公开 io_spec 与模型 expected，不读取 DUT 内部状态。
  - id: CK-RESET
    requirement: MT-RESET
    stimulus: 在表非空、previousClear/previousInvalidate 非零、S0 刚采样后施加 reset，再发有效 S0 查询。
    observation: reset 后下一拍采样 io_spec_<n>；随后通过合法 S0 查询检查表已空。
    comparison: 独立模型预测复位后 io_spec=1（无历史候选），且旧安装项不再命中；同时记录仲裁器状态是否随复位变化。
  - id: CK-LANES
    requirement: MT-LANES
    stimulus: 同拍对 3 条 lane 驱动不同 s0_vaddr 与不同 S2 vaddr/way，分别命中/未命中同一表。
    observation: 在下一拍同时采样 io_spec_0/1/2，并检查各 lane 的 S2 训练是否写入同一张表。
    comparison: 独立模型按每 lane 独立预测输出并与共享表预测比对；检查 lane 间无串扰。
  - id: CK-INSTALL
    requirement: MT-INSTALL
    stimulus: 用合法单 bit way（四种）安装不同 vaddr，再用多 bit way（0b0011/0b1111/0）安装；随后发匹配/不匹配 S0 查询。
    observation: 在安装后下一拍起采样对应 vline 的 io_spec=0/1，并通过 invalidate 间接确认单 bit way 编码。
    comparison: 独立模型预测单 bit 安装命中 io_spec=0、多 bit 安装无表项即 io_spec=1；并检查同拍 S0 使用旧表。
  - id: CK-INSTALL-INV
    requirement: MT-INSTALL-INV
    stimulus: 同拍给出合法 install 与有效 invalidate：分别覆盖 idx 相同/不同、way 重叠/不重叠。
    observation: 后续查询检查 install 是否被抑制；并检查已有其他项是否按 invalidate 被清除。
    comparison: 独立模型对同拍组合预测无安装写入且重叠既有项被清除，逐项对照 io_spec。
  - id: CK-S2TRAIN
    requirement: MT-S2TRAIN
    stimulus: 3 lane 分别给出单 bit/multi-bit way 的 s2_valid，覆盖当前 invalidate 命中、上一拍 invalidate 命中、上一拍 clear、以及无抑制；随后查表。
    observation: 在训练拍之后发 S0 查询，观察对应 vline 是否 io_spec=0；检查被抑制条件保持 io_spec=1/旧状态。
    comparison: 独立模型按 RTL 推断的训练有效方程（含 previousClear/previousInvalidate）预测并逐 lane 对账。
  - id: CK-QUERY-UNIQUE
    requirement: MT-QUERY-UNIQUE
    stimulus: 安装/训练一条 vline 后，以有效 S0 查询相同 vline；另以不同 vline 作对照。
    observation: 在 S0 后下一拍采样 io_spec_<n>=0；检查同拍/下一拍无 clear 条件。
    comparison: 独立模型按 src_vline 精确匹配与唯一性预测 0，对照实际 io_spec 与对照查询的 1。
  - id: CK-QUERY-MISS
    requirement: MT-QUERY-MISS
    stimulus: 空表或仅含其它 vline 时发出有效 S0 查询。
    observation: 下一拍采样 io_spec_<n>=1。
    comparison: 独立模型预测无匹配为候选 1，比较实际 io_spec；并验证被安装/失效/清除操作后查询状态随之变化。
  - id: CK-QUERY-MULTI
    requirement: MT-QUERY-MULTI
    stimulus: 用不同 way_index 安装两条相同 src_vline 的表项（同 idx 不同 way 的合并键不同），再以该 vline 发 S0 查询。
    observation: 下一拍采样 io_spec_<n>=1（候选而非抑制）；并检查移除一条后变 0。
    comparison: 独立模型计算匹配数为 2，预测候选 1；对照实际 io_spec 与清除一条后的预测 0。
  - id: CK-QUERY-BUBBLE
    requirement: MT-QUERY-BUBBLE
    stimulus: 先有有效 S0 查询产生命中，再让该 lane 连续出现 s0_valid=0 气泡，之后恢复有效查询。
    observation: 气泡拍之后下一拍 io_spec=0；恢复有效查询后下一拍按表内容输出。
    comparison: 独立模型以 s1Sampled=s0_valid 预测气泡输出恒 0，不使用上一次查询结果；逐拍比较 3 lane。
  - id: CK-INVALIDATE
    requirement: MT-INVALIDATE
    stimulus: 安装多条不同 idx/way 的表项，施加 idx 相同/不同、way 命中/不命中的 invalidate；覆盖 pending/multi 不存在的当前端口边界。
    observation: 失效后下一拍逐项查询对应 vline，检查被清除项变 1、保留项仍 0。
    comparison: 独立模型按 idx 相等且 way 掩码与 (1<<way_index) 相交预测清除集合；对照所有被影响/未影响项。
  - id: CK-CLEAR
    requirement: MT-CLEAR
    stimulus: 在表非空且 S0 正在采样时拉高 io_clear 一拍，观察当拍及下一拍，再发新查询。
    observation: clear 当拍 io_spec 全 0；clear 后查询无历史 io_spec=1；同拍 install/S2 不生效。
    comparison: 独立模型预测组合压制与上升沿清空；比较三 lane 输出与后续查询。
  - id: CK-CLEAR-SUPP
    requirement: MT-CLEAR-SUPP
    stimulus: clear 有效拍之后紧接一拍施加合法单 bit way S2 训练，再下一拍查询该 vline。
    observation: 观察训练后查询仍为无历史 io_spec=1（训练被 previousClear 抑制）。
    comparison: 独立模型按 previousClear 抑制预测不写入；对照实际查询结果与无 clear 对照组的 0。
  - id: CK-EVENT-MERGE
    requirement: MT-EVENT-MERGE
    stimulus: 同拍组合 install+多 lane S2：相同 {idx,way_index} 不同 vline、相同 vline、以及与既有表项同键；覆盖先后顺序与事件被抑制的情况。
    observation: 后续查询检查哪条 src_vline 命中、旧表项是否被更新 src_vline、表占用数是否只增加一次。
    comparison: 独立模型按规范事件优先级与合并键预测最终表项 src_vline；对照查询结果与未授权/合并项不出现。
  - id: CK-EVENT-ARB
    requirement: MT-EVENT-ARB
    stimulus: 同拍给出多个不同 {idx,way_index} 的未命中事件（install+3 lane S2 组合），记录授权后表变化。
    observation: 后续逐条查询，检查同拍只新增一个键，其余保持无历史；重复多拍观察轮转效果。
    comparison: 独立模型按 RRArbiter4 当前 lastGrant 预测被插入事件；对照实际命中集合与 dropped 项。
  - id: CK-ARB-ORDER
    requirement: MT-ARB-ORDER
    stimulus: 连续同拍多事件竞争，改变事件 lane 编号与有效组合，覆盖 lastGrant=0..3 与复位/clear 前后。
    observation: 由后续查询结果反推每次被授权事件，检查与 lastGrant 轮转一致；记录 reset 后 lastGrant 的实际可观察行为。
    comparison: 独立模型实现 RRArbiter4 选择公式与授权更新，预测每次被写键；对复位后初值不假设为确定硬件规格，单独标注为待确认/观察。
  - id: CK-REPLACE
    requirement: MT-REPLACE
    stimulus: 先填满 16 个不同键，再继续安装/训练触发替换；另在有空槽时插入，以及在失效制造空槽后插入；用 clear 重置 nextVictim 后重复。
    observation: 逐项查询旧/新 vline，观察被淘汰项与保留项；跟进 nextVictim 的间接轮转顺序。
    comparison: 独立模型预测空槽最低索引、满表 nextVictim 指针及 nextVictim=(victim+1)%16 更新；逐项对照命中结果。
  - id: CK-WAY-ENCODE
    requirement: MT-WAY-ENCODE
    stimulus: 对四种单 bit way 分别安装/训练，再用各 way 组合的 invalidate 掩码匹配；同时用多 bit way 事件作负对照。
    observation: 由后续查询判断哪些项被 invalidate 清除、哪些保留；多 bit 事件不产生命中。
    comparison: 独立模型按 way_index 编码与 (1<<way_index) 解码预测失效命中集合，逐项比较。
```
