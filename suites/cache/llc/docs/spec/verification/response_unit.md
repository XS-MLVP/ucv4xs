
# response_unit 验证规格

## 范围与基线

本文件把 `ut_project/docs/spec/design/response_unit.md` 中的 6 个行为组、20 条候选要求和 20 个检查点展开为可执行的硬件事务场景、结果矩阵、独立 oracle 来源与完成义务。当前对象是香山公开主线 `public-9b0eeb0a5`（提交 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`）的 `DefaultConfig` `llc/response_unit`，顶层 `ResponseUnit`。

`baseline.json` 与 `UTProject(action="inspect")` 给出的当前 RTL 身份为：

| RTL 文件 | SHA-256 | 角色 |
| --- | --- | --- |
| `inputs/rtl/ResponseUnit.sv` | `279021409e055f3f041766e9d2d077d2ca76b5a7f6bd5cac8631c89c3ef7ca1a` | DUT 顶层 |
| `inputs/rtl/FastArbiter_119.sv` | `9aac7885a70df1e709c6c4f3a8cd99482be39b0176c9a65f31f1c0b28627283f` | `txrsp` 仲裁 |
| `inputs/rtl/FastArbiter_121.sv` | `1ddec599dfdb927e375c78bb419ba11778c34c0257c222e3b6d272d42b126763` | `txdat` 仲裁 |

当前资料模式为 `derive`，独立输入文档集合为空。全部行为要求仍只能标为 `inferred` 或 `open`，不能由当前 RTL、只读 `previous_project` 的旧交付或本文件升级为 `confirmed`。本阶段只维护计划、边界、独立判据和缺口，不运行 DUT，也不填写任何尚未产生的 PASS/FAIL。

## 历史复用与基线差异

只读 `previous_project/docs/spec/verification/response_unit.md` 提供了 36 个稳定场景 ID、77 个行为矩阵行（71 个 `planned` 和 6 个 `gap`）以及独立模型布局。本轮保留这些稳定 ID 和开放边界，以便后续真实运行按节点对应迁移；旧工作区的构建、回执、覆盖和通过计数不构成当前基线证据。

基于当前设计规格与只读 RTL 身份，本文件相对旧规格做了以下收紧：

1. `txrsp`/`txdat` 轮询选择写明为先对 `(rrGrantMask & pendingMask)` 取最低置位 `rrSelOH`；仅当该位仍有效时选择它，否则回退当前最低 valid 槽。握手沿更新 `pendingMask <= valids & ~chosenOH` 与高于所选槽的 `rrGrantMask`。
2. `rnRxdat + rnRxrsp` 同拍组合中，组合 snoop 分支不受 `task_replSnp` 门控；只有 `rnRxdat` 的数据、`beatValid`、`state_w_datRsp` 和错误分支受 `task_replSnp=0` 门控，`state_s_urgentRead` 仍按单独 `rnRxrsp` 的新 snoop 向量与旧拍/数据状态计算。
3. `will_free` 是六位状态全 1 的组合条件：该拍 `io_respInfo_i_valid` 提前为 0，但拍前 `buffer_valid` 仍为 1，因此该拍分配仍看到槽被占用；下一个上升沿才清 `valid`。释放后字段不假定清零。
4. 异步复位清零槽和仲裁器寄存器后，各输出 `valid=0` 且寄存器驱动载荷为 0，但 `io_txrsp_bits_chiOpcode` 是无候选时的组合映射，固定为 `7'h04`；不得把“所有无效载荷为 0”写成 expected。
5. `io_respInfo_i_bits_w_compack` 保留同拍组合项与下一拍寄存值的区分；消费者采样相位仍为 `open`。

## 硬件事务与采样约定

下表只描述真实端口事务，场景中的上游驱动者表示单元测试替代的接口角色，不表示已经验证整机行为。

| 真实端口组 | 生产/接收角色与事务 | 生效、相位与观察 |
| --- | --- | --- |
| `io_fromMainPipe_alloc_s4_*` | MainPipe 接口角色送单周期 `valid`、完整任务字段、四个 `state_w_*` 初值和 `is_miss` | 无 ready/ack；在 `clock` 上升沿按拍前空闲槽写入，下一拍观察 `io_respInfo_*` 与后续输出 |
| `io_fromMainPipe_alloc_s6_*` | MainPipe 接口角色送单周期 `valid`、任务字段、`state_w_snpRsp` 与两拍数据 | 无 ready/ack；在 `clock` 上升沿写入并强制内部状态，下一拍观察 `respInfo`、`tx*` 与释放 |
| `io_snRxdat_*` | snoop 数据生产者送 `valid`、`opcode=7'h04`、`txnID`、`dataID[1:0]`、`data` | 无 ready；拍前稳定，上升沿按 `dataID[1]` 更新匹配槽；下一拍比较 `respInfo`，后续握手拍比较 `txdat` |
| `io_snRxrsp_*` | snoop 响应生产者送 `valid`、`opcode`、`txnID` | 无 ready；上升沿更新匹配槽；下一拍由 `respInfo` 与 `txrsp` 资格观察 |
| `io_bypassData_0_*` / `io_bypassData_1_*` | bypass 生产者送 `valid`、`opcode=7'h04`、`txnID`、数据；`bypassData_1` 另带 `dataID[1:0]` | 无 ready；上升沿更新匹配槽，下一拍和 `txdat` 握手拍观察数据、未写拍保持与状态 |
| `io_rnRxdat_*` | RN 数据生产者送 `valid`、`opcode=7'h01`、`txnID`、`srcID`、`resp`、`dataID`、`data` | 无 ready；上升沿按 `task_replSnp=0` 等条件和 `dataID[1]` 更新；下一拍及 `txdat`/`txrsp` 握手拍检查 |
| `io_rnRxrsp_*` | RN 响应生产者送 `valid`、`opcode`、`txnID`、`srcID` | 无 ready；opcode `7'h01` 更新 snoop/urgent 状态，`7'h02` 在条件满足时寄存 `w_compack` |
| `io_txrsp_valid` / `io_txrsp_ready` | ResponseUnit 组合申请，`txrsp` 下游提供 ready 电平 | 接收端只在上升沿 `valid && ready` 接受；握手前沿比较完整响应载荷，握手后比较 `s_comp` 外部后果与释放 |
| `io_txdat_valid` / `io_txdat_ready` | ResponseUnit 组合申请，`txdat` 下游提供 ready 电平 | 接收端只在上升沿 `valid && ready` 接受；握手前沿比较字段及两拍 256-bit 数据，握手后比较释放 |
| `io_urgentRead_valid` / `io_urgentRead_ready` | ResponseUnit 组合申请，`urgentRead` 下游提供 ready 电平 | 接收端只在上升沿 `valid && ready` 接受；握手前沿比较最低合格槽载荷，下一拍检查不再申请 |
| `io_respInfo_0..15_*` | 组合状态视图，无握手 | 如需检查同拍 `w_compack`，在该上升沿前采样；寄存状态在上升沿后采样；`will_free` 拍有效位已组合屏蔽 |
| `reset` | 系统接口角色提供高有效异步电平 | 断言瞬时不清等时钟即读取清零后果；释放后在下一上升沿恢复，并另验新分配 |

所有输入只在 `clock` 上升沿被寄存器消费；组合输出在稳定输入下读取。对于 `ready=0`，只表示下游尚未接受，不能把它当成 DUT 已推进；对于无 ready 的输入通道，驱动者在上升沿前保证单周期事件并保存前后快照。每个有限观察窗口都同时检查预期响应、禁止副作用、无重复输出和全部已接受槽的释放义务。

## 行为等价类与结果域

大空间由 16 个结构对称槽、31 个任务属性、两类数据拍、多个 opcode/响应编码和长历史交叉构成，不做全笛卡尔积。定向样本覆盖最低/中间/最高槽边界、单槽/多槽/满槽、两拍先后、读与非读 opcode、干净/错误/无匹配/同拍竞争/背压/复位结果域，并在槽身份上用互异 `set/tag/reqID/dbID` 区分槽位。组合空间只定向抽取能改变控制条件的交叉，例如 `rnRxdat+rnRxrsp`、bypass 优先级、双通道仲裁和 `will_free` 插分配；随机场景只作为补充，不替代边界和成对错误对照。对称槽不逐个乘积，而通过 0/7/8/15 等代表槽、连续握手和 16 槽 sweep 检查统一规则。

| 行为族 × 结果域 | 干净完成 | 边界/资源满或空 | 错误响应 | 无匹配/负例 | 同拍竞争/优先级 | 背压/稳定性 | 复位/取消 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| FG-ALLOC | `planned`: M-ALLOC-SELECT-SINGLE, M-ALLOC-S4-LOAD, M-ALLOC-S4-FORCED, M-ALLOC-S4-DATAHOLD, M-ALLOC-S6-FORCED, M-ALLOC-S6-DATA, M-ALLOC-FREE-COMB, M-ALLOC-FREE-CLEAR | `planned`: M-ALLOC-SELECT-FULL, M-ALLOC-WILLFREE-NOREUSE, M-ALLOC-FREE-NOREUSE, M-ALLOC-FREE-REUSE, M-ALLOC-FREE-NEG | `na`: 分配输入无错误字段；错误响应由 FG-COLLECT 承接 | `na`: alloc 无匹配键；缺位释放见 M-ALLOC-FREE-NEG | `planned`: M-ALLOC-SELECT-DUAL, M-ALLOC-SELECT-S6PRIO | `na`: alloc 无 ready/ack；满槽丢弃归 M-ALLOC-SELECT-FULL | `out-of-domain`: 在途取消/重放由系统承接；结构清零见 FG-RESET |
| FG-COLLECT | `planned`: M-SNRXDAT-BEATS, M-SNRXDAT-WDATRSP, M-SNRXDAT-DATA, M-RNRXDAT-DATA, M-RNRXDAT-SNP, M-RNRXDAT-TXDAT, M-BYPASS-0-DATA, M-BYPASS-0-OTHER, M-BYPASS-1-DATA, M-SNRXSP-SET, M-SNRXSP-ELIG, M-RNRXSP-SNP-UPDATE, M-RNRXSP-URGENT-RECALC, M-COMPACK-SET, M-COMPACK-RELEASE, M-MATCH-KEY, M-RN-COMBINED-SNP, M-RN-COMBINED-URGENT, M-RN-COMBINED-DATA | `planned`: M-BYPASS-OLD；`gap`: M-SNRXDAT-DUP | `planned`: M-RNRXDAT-ERR-0x7, M-RNRXDAT-ERR-0x8, M-RNRXDAT-ERR-0x26 | `planned`: M-SNRXDAT-NOMATCH, M-RNRXDAT-REPLSNP, M-SNRXSP-NOMATCH, M-RNRXSP-SNP-DONE, M-COMPACK-NEG, M-MATCH-NOMATCH；`gap`: M-MATCH-DUP | `planned`: M-SNRXSP-SUPPRESS, M-BYPASS-PRIO, M-RN-COMBINED-SNP, M-RN-COMBINED-URGENT, M-RN-COMBINED-DATA | `na`: 输入通道无 ready；迟到/重复拍为 M-SNRXDAT-DUP gap | `out-of-domain`: 输入复位后重放由系统承接 |
| FG-OUTPUT | `planned`: M-TXRSP-QUALIFY, M-TXRSP-FIELDS, M-TXRSP-HANDSHAKE, M-TXDAT-QUALIFY, M-TXDAT-FIELDS, M-TXDAT-HANDSHAKE, M-TXARB-RR, M-TXARB-TWOCH, M-TXARB-NOSTARVE | `planned`: M-TXRSP-MAP, M-TXRSP-NOCOMPACK | `na`: 错误响应在 FG-COLLECT 设置后仅按载荷转发 | `na`: 输出只按槽资格选择，无匹配键 | `planned`: M-TXARB-RR, M-TXARB-TWOCH | `planned`: M-TXBP-VALID, M-TXBP-COMB；`gap`: M-TXBP-STABLE | `out-of-domain`: 在途取消未定义 |
| FG-URGENT | `planned`: M-URGENT-RECALC, M-URGENT-PRIO, M-URGENT-HANDSHAKE, M-URGENT-ALLOC | `gap`: M-URGENT-IDLE | `na`: 本层无错误分支 | `planned`: M-URGENT-ALLOC | `planned`: M-URGENT-PRIO | `planned`: M-URGENT-HANDSHAKE | `out-of-domain`: 复位取消由系统承接 |
| FG-INFO | `planned`: M-INFO-VALID, M-INFO-FIELDS, M-INFO-CLEAR, M-INFO-COMPACK-COMB | `planned`: M-INFO-VALID, M-INFO-CLEAR | `na`: 状态视图无错误判定 | `planned`: M-INFO-CLEAR | `planned`: M-INFO-COMPACK-COMB；`gap`: M-INFO-COMPACK-CONTRACT | `na`: 组合视图无握手 | `planned`: M-RESET-ASSERT；`gap`: M-RESET-INFLIGHT |
| FG-RESET | `planned`: M-RESET-ASSERT, M-RESET-RELEASE, M-RESET-CONCURRENT | `planned`: M-RESET-ASSERT | `na`: 复位输入无错误字段 | `na`: 无匹配语义 | `planned`: M-RESET-CONCURRENT | `na`: 复位不与输出握手组合 | `gap`: M-RESET-INFLIGHT |

未分类输入/字段/历史显式保留，不落入“其他”：`dataID[0]` 无读者；`s_comp`、`s_urgentRead`、`beatValids`、`snpVec_0`、`state_w_comp` 与仲裁掩码不可直接观察；多个任务属性未导出；重复/迟到拍、重复 `reqID`、满槽/同拍配额、旧数据保留、错误编码、`txrsp` opcode 映射、背压稳定性、无效 `urgentRead` 载荷、`respInfo` 同拍采样和在途复位取消均保持 `inferred`/`open`。

## 独立 oracle 与区分性对照

所有 oracle 都是纯软件、按硬件事务历史独立计算的规格刻画；它们不得读取 live DUT、实际快照、内部寄存器或波形来生成 expected。当前没有 `confirmed` 外部合同，因此执行这些候选规则并不能关闭协议含义方面的 open。

| oracle | 独立计算与适用范围 | 代表性错误算法/成对控制 | 当前依据 |
| --- | --- | --- | --- |
| `O-ALLOC` | 16 槽占用模型：s6 先取最低空闲槽，s4 取排除 s6 后的最低空闲槽；六位合取生成 `will_free`；释放拍仍占用，下一上升沿清 valid | 错误算法改为最高空闲、s4 优先、释放拍即重用或缺一位仍释放；用同拍 s4+s6、满槽和 `will_free` 插分配作反例 | `inferred`；满槽/配额/释放条件仍 `open` |
| `O-COLLECT` | 按 `valid && task_reqID==txnID` 及各通道条件匹配；按 `dataID[1]` 选拍；独立维护 beat、snoop、completion、compack 与错误状态 | 错误算法改为 sticky OR `w_datRsp`、忽略 `dataID[1]`、忽略 `replSnp` 或错误 opcode；用两拍、0/非 0 `srcID`、错误与单路对照区分 | `inferred`；`dataID[0]`、重复拍、错误编码、reqID 唯一性为 `open` |
| `O-OUTPUT` | 按读/非读资格分别建 `txrsp`/`txdat` 候选，维护两个独立 16-bit pending/rrGrant 状态；只在握手沿推进并置 `s_comp` | 错误算法改为固定最低槽、忽略 ready 或让两仲裁器共享状态；用多槽连续握手、双通道同拍和 `valid&&!ready` 对照区分 | `inferred`；公平性、稳定性、opcode 映射和相对 compack 时序为 `open` |
| `O-URGENT` | 对 `valid && !s_urgentRead` 的槽固定取最低槽号，输出任务映射；握手沿只置所选槽 `s_urgentRead=1` | 错误算法改为最高槽、在分配初值即触发或握手后不置位；用多槽竞争、重算为 0、ready=0/1 对照区分 | `inferred`；协议含义和无效载荷为 `open` |
| `O-INFO` | 组合生成 16 路 `respInfo`：`valid=buffer_valid&&!will_free`，字段映射槽状态，`w_compack` 含同拍 rnRxrsp opcode 2 项，下一拍寄存值按内部接受条件更新 | 错误算法去掉 `will_free` 屏蔽或把同拍组合项当寄存项；用分配、输入更新、`will_free`、接受/拒绝 compack 和释放后对照区分 | `inferred`；消费者采样相位为 `open` |
| `O-RESET` | 固定异步清零模型：全部槽寄存器与两仲裁器掩码清 0；输出 valid 为 0，寄存器驱动载荷为 0，组合 `txrsp.chiOpcode` 为 `7'h04` | 错误算法改为同步复位或把所有 payload（含组合 chiOpcode）都断言为 0；用复位断言前后、保持期、释放后新分配及同拍输入/ready 对照区分 | 结构清零为 `inferred`；在途取消、重放和无效载荷为 `open` |

现有纯 Python 状态机入口为 `ut_project/model.py` 的 `ResponseUnitModel`、`SlotState`、`ArbiterState` 和 `snapshot_differences`，单事务期望入口为 `ut_project/env/api.py`；`ut_project/env/model.py` 仅保留兼容别名且不维护第二份实现。`ut_project/tests/test_model_selfcheck.py` 的 `test_snapshot_differences_rejects_wrong_rule_predictions` 是上述错误算法的后续执行对照位置；本阶段仅登记位置，不把模型自检称为硬件通过。

## 检查点映射

| 检查点 | 要求 | 稳定场景 | 当前处置 |
| --- | --- | --- | --- |
| `CK-ALLOC-SELECT` | `FC-ALLOC-SELECT` | `S-ALLOC-SELECT`, `S-ALLOC-WILLFREE` | planned；满槽、同拍配额和 will_free 拍不可重用规则待独立合同 |
| `CK-ALLOC-S4` | `FC-ALLOC-S4` | `S-ALLOC-S4` | planned；s4 输入初值及旧两拍数据保留待确认 |
| `CK-ALLOC-S6` | `FC-ALLOC-S6` | `S-ALLOC-S6` | planned；s6 强制初值、miss 与事务类型待确认 |
| `CK-ALLOC-FREE` | `FC-ALLOC-FREE` | `S-ALLOC-FREE` | planned；六位释放条件与释放后字段保留待确认 |
| `CK-SNRXDAT` | `FC-SNRXDAT` | `S-SNRXDAT-PAIR`, `S-SNRXDAT-NOMATCH`, `S-SNRXDAT-DUP` | 前两项 planned；重复/迟到拍 deferred gap |
| `CK-RNRXDAT` | `FC-RNRXDAT` | `S-RNRXDAT-CLEAN`, `S-RNRXDAT-ERR`, `S-RNRXDAT-REPL` | planned；错误编码和间接观察边界为 open |
| `CK-BYPASS` | `FC-BYPASS` | `S-BYPASS-0`, `S-BYPASS-1`, `S-BYPASS-PRIO` | planned；单拍完成与未写拍旧数据为 open |
| `CK-SNRXSP` | `FC-SNRXSP` | `S-SNRXSP`, `S-SNRXSP-CONFLICT`, `S-SNRXSP-NOMATCH` | planned；opcode 0x04/0x05 语义和同拍抑制优先级为 open |
| `CK-RNRXSP-SNP` | `FC-RNRXSP-SNP` | `S-RNRXSP-SNP`, `S-RNRXSP-SNP-DONE` | planned；srcID/opcode 语义和 urgent 间接观察为 open |
| `CK-RNRXSP-COMPACK` | `FC-RNRXSP-COMPACK` | `S-RNRXSP-COMPACK`, `S-RNRXSP-COMPACK-NEG` | planned；compack 相对 tx 时序和重试责任为 open |
| `CK-RN-COMBINED` | `FC-RN-COMBINED` | `S-RN-COMBINED` | planned；组合 snoop 不受 replSnp 门控，数据/错误路径受 replSnp=0 门控，同拍合法性为 open |
| `CK-MATCH-UNIQUE` | `FC-MATCH-UNIQUE` | `S-MATCH-UNIQUE`, `S-MATCH-DUP` | 唯一 reqID planned；重复 reqID deferred gap |
| `CK-TX-RSP` | `FC-TX-RSP` | `S-TX-RSP` | planned；opcode 映射及不等待 compack 的时序为 open |
| `CK-TX-DAT` | `FC-TX-DAT` | `S-TX-DAT` | planned；字段裁剪和两拍顺序合同为 open |
| `CK-TX-ARB` | `FC-TX-ARB` | `S-TX-ARB` | planned；按精确 pending/rrGrant 组合规则执行，公平性合同为 open |
| `CK-TX-BACKPRESSURE` | `FC-TX-BACKPRESSURE` | `S-TXBP-OBSERVE`, `S-TXBP-STABLE` | 观察 planned；稳定性 deferred gap |
| `CK-URGENT` | `FC-URGENT` | `S-URGENT`, `S-URGENT-IDLE` | 有效请求 planned；无效载荷 deferred gap |
| `CK-INFO-VIEW` | `FC-INFO-VIEW` | `S-INFO-VIEW` | planned；will_free 提前屏蔽与释放后仅要求 valid=0 |
| `CK-INFO-COMPACK` | `FC-INFO-COMPACK` | `S-INFO-COMPACK-OBS`, `S-INFO-COMPACK-CONTRACT` | 同拍/下拍观察 planned；消费者合同 deferred gap |
| `CK-RESET` | `FC-RESET` | `S-RESET-CLEAR`, `S-RESET-INFLIGHT` | 清零观察 planned；在途取消/重放 deferred gap |

## 结构化场景与行为矩阵

下方 YAML 中 `planned` 只表示计划比较，不表示成功；`gap` 保留缺合同、缺合法输入域或观察不足；场景 `active` 表示后续可执行，`deferred` 表示关闭条件未满足。本阶段 `behavior_matrix` 和 `scenarios` 均不记录运行结果或 PASS/FAIL。

```yaml
kind: verification
dut: response_unit
behavior_matrix:
- id: M-ALLOC-SELECT-SINGLE
  scenario: S-ALLOC-SELECT
  checkpoint: CK-ALLOC-SELECT
  outcome: 单路 s4/s6 在空槽或已有占用下选择最低空闲槽
  status: planned
- id: M-ALLOC-SELECT-DUAL
  scenario: S-ALLOC-SELECT
  checkpoint: CK-ALLOC-SELECT
  outcome: 同拍 s4+s6 且空闲不少于 2 时 s6 取最低槽、s4 取下一个空闲槽且互不覆盖
  status: planned
- id: M-ALLOC-SELECT-S6PRIO
  scenario: S-ALLOC-SELECT
  checkpoint: CK-ALLOC-SELECT
  outcome: 同拍双分配时 s6 的槽选择先于 s4
  status: planned
- id: M-ALLOC-SELECT-FULL
  scenario: S-ALLOC-SELECT
  checkpoint: CK-ALLOC-SELECT
  outcome: 空闲不足时多余分配不写入且已占用槽保持
  status: planned
- id: M-ALLOC-WILLFREE-NOREUSE
  scenario: S-ALLOC-WILLFREE
  checkpoint: CK-ALLOC-SELECT
  outcome: will_free 组合拍槽仍为拍前 valid=1，该拍分配不得重用
  status: planned
- id: M-ALLOC-S4-LOAD
  scenario: S-ALLOC-S4
  checkpoint: CK-ALLOC-S4
  outcome: s4 装载任务字段、task_snpVec_0、is_miss 与输入状态初值
  status: planned
- id: M-ALLOC-S4-FORCED
  scenario: S-ALLOC-S4
  checkpoint: CK-ALLOC-S4
  outcome: s4 强制 state_s_comp=0、state_s_urgentRead=1、beatValids=00
  status: planned
- id: M-ALLOC-S4-DATAHOLD
  scenario: S-ALLOC-S4
  checkpoint: CK-ALLOC-S4
  outcome: s4 不清零旧两拍数据，后续 txdat 保持旧值
  status: planned
- id: M-ALLOC-S6-FORCED
  scenario: S-ALLOC-S6
  checkpoint: CK-ALLOC-S6
  outcome: s6 强制 w_datRsp=1、w_comp=1、w_compack=0、is_miss=0、beatValids=11、s_urgentRead=1、s_comp=0
  status: planned
- id: M-ALLOC-S6-DATA
  scenario: S-ALLOC-S6
  checkpoint: CK-ALLOC-S6
  outcome: s6 装载任务及两拍数据，下一拍具备对应输出申请资格
  status: planned
- id: M-ALLOC-FREE-COMB
  scenario: S-ALLOC-FREE
  checkpoint: CK-ALLOC-FREE
  outcome: 六位全 1 当拍 respInfo_valid 由 will_free 组合屏蔽为 0
  status: planned
- id: M-ALLOC-FREE-CLEAR
  scenario: S-ALLOC-FREE
  checkpoint: CK-ALLOC-FREE
  outcome: will_free 下一上升沿清 buffer_valid，槽不再输出或接收更新
  status: planned
- id: M-ALLOC-FREE-NOREUSE
  scenario: S-ALLOC-FREE
  checkpoint: CK-ALLOC-FREE
  outcome: 释放拍槽仍占用，不可被该拍分配重用
  status: planned
- id: M-ALLOC-FREE-REUSE
  scenario: S-ALLOC-FREE
  checkpoint: CK-ALLOC-FREE
  outcome: valid 清 0 后的下一可用拍同槽可重新分配
  status: planned
- id: M-ALLOC-FREE-NEG
  scenario: S-ALLOC-FREE
  checkpoint: CK-ALLOC-FREE
  outcome: 六位中缺任一状态时不产生 will_free 或释放
  status: planned
- id: M-SNRXDAT-BEATS
  scenario: S-SNRXDAT-PAIR
  checkpoint: CK-SNRXDAT
  outcome: 按 dataID[1] 写对应拍并置对应 beatValid
  status: planned
- id: M-SNRXDAT-WDATRSP
  scenario: S-SNRXDAT-PAIR
  checkpoint: CK-SNRXDAT
  outcome: 首拍后 w_datRsp=0，第二拍写入后按更新前拍数重算为 1
  status: planned
- id: M-SNRXDAT-DATA
  scenario: S-SNRXDAT-PAIR
  checkpoint: CK-SNRXDAT
  outcome: 后续 txdat 两拍与 snRxdat 写入值一致
  status: planned
- id: M-SNRXDAT-NOMATCH
  scenario: S-SNRXDAT-NOMATCH
  checkpoint: CK-SNRXDAT
  outcome: txnID 不匹配或 opcode 非 7'h04 时全部槽无副作用
  status: planned
- id: M-SNRXDAT-DUP
  scenario: S-SNRXDAT-DUP
  checkpoint: CK-SNRXDAT
  outcome: 重复或迟到拍下 w_datRsp 的重算与提前置位边界
  status: gap
  reason: 上游 snRxdat 重复、迟到或乱序拍合法性及 w_datRsp 应否单调未确认（R-DATA-SN-PREMATURE、R-WDAT-CLEAR）；取得生产者合同后补成对比较。
- id: M-RNRXDAT-DATA
  scenario: S-RNRXDAT-CLEAN
  checkpoint: CK-RNRXDAT
  outcome: rnRxdat 按 dataID[1] 写对应拍并置 beatValid
  status: planned
- id: M-RNRXDAT-SNP
  scenario: S-RNRXDAT-CLEAN
  checkpoint: CK-RNRXDAT
  outcome: snpVec_0 与 w_snpRsp 按旧值合取 srcID 更新，w_datRsp 按两拍合取
  status: planned
- id: M-RNRXDAT-TXDAT
  scenario: S-RNRXDAT-CLEAN
  checkpoint: CK-RNRXDAT
  outcome: 后续 txdat 两拍数据及任务字段与模型一致
  status: planned
- id: M-RNRXDAT-ERR-0x7
  scenario: S-RNRXDAT-ERR
  checkpoint: CK-RNRXDAT
  outcome: resp[2]=1 且 chiOpcode=7'h07 时 task_resp bit2 置 1
  status: planned
- id: M-RNRXDAT-ERR-0x8
  scenario: S-RNRXDAT-ERR
  checkpoint: CK-RNRXDAT
  outcome: resp[2]=1 且 chiOpcode=7'h08/7'h09 时 state_w_comp 清 0
  status: planned
- id: M-RNRXDAT-ERR-0x26
  scenario: S-RNRXDAT-ERR
  checkpoint: CK-RNRXDAT
  outcome: resp[2]=1 且 chiOpcode=7'h26 时不走该错误处理
  status: planned
- id: M-RNRXDAT-REPLSNP
  scenario: S-RNRXDAT-REPL
  checkpoint: CK-RNRXDAT
  outcome: task_replSnp=1 时 rnRxdat 不匹配且无槽副作用
  status: planned
- id: M-BYPASS-0-DATA
  scenario: S-BYPASS-0
  checkpoint: CK-BYPASS
  outcome: bypassData_0 写 data_0 并置 w_datRsp=1
  status: planned
- id: M-BYPASS-0-OTHER
  scenario: S-BYPASS-0
  checkpoint: CK-BYPASS
  outcome: bypassData_0 不写 data_1，另一拍保持旧值
  status: planned
- id: M-BYPASS-1-DATA
  scenario: S-BYPASS-1
  checkpoint: CK-BYPASS
  outcome: bypassData_1 按 dataID[1] 写对应拍并置 w_datRsp=1
  status: planned
- id: M-BYPASS-PRIO
  scenario: S-BYPASS-PRIO
  checkpoint: CK-BYPASS
  outcome: 同拍数据写优先级为 bypassData_1>bypassData_0>rnRxdat>snRxdat>alloc_s6
  status: planned
- id: M-BYPASS-OLD
  scenario: S-BYPASS-PRIO
  checkpoint: CK-BYPASS
  outcome: 竞争未写的另一拍保持原旧值
  status: planned
- id: M-SNRXSP-SET
  scenario: S-SNRXSP
  checkpoint: CK-SNRXSP
  outcome: snRxrsp opcode 7'h04/7'h05 置 state_w_comp=1
  status: planned
- id: M-SNRXSP-ELIG
  scenario: S-SNRXSP
  checkpoint: CK-SNRXSP
  outcome: state_w_comp 置位后 txrsp 资格相应成立
  status: planned
- id: M-SNRXSP-SUPPRESS
  scenario: S-SNRXSP-CONFLICT
  checkpoint: CK-SNRXSP
  outcome: 同拍 rnRxdat 错误清 w_comp 优先于 snRxrsp 置位
  status: planned
- id: M-SNRXSP-NOMATCH
  scenario: S-SNRXSP-NOMATCH
  checkpoint: CK-SNRXSP
  outcome: txnID 不匹配或 opcode 非 7'h04/7'h05 时无 w_comp 变化
  status: planned
- id: M-RNRXSP-SNP-UPDATE
  scenario: S-RNRXSP-SNP
  checkpoint: CK-RNRXSP-SNP
  outcome: rnRxrsp opcode 7'h01 按旧 snpVec 与 srcID 非零归约更新并导出 w_snpRsp
  status: planned
- id: M-RNRXSP-URGENT-RECALC
  scenario: S-RNRXSP-SNP
  checkpoint: CK-RNRXSP-SNP
  outcome: state_s_urgentRead 按 newSnpVec_1_0、旧 beatValids 与旧 w_datRsp 重算
  status: planned
- id: M-RNRXSP-SNP-DONE
  scenario: S-RNRXSP-SNP-DONE
  checkpoint: CK-RNRXSP-SNP
  outcome: state_w_snpRsp=1 时 opcode 7'h01 输入无副作用
  status: planned
- id: M-COMPACK-SET
  scenario: S-RNRXSP-COMPACK
  checkpoint: CK-RNRXSP-COMPACK
  outcome: w_datRsp=1、s_comp=1 且 w_compack=0 时接受 compack 并寄存置位
  status: planned
- id: M-COMPACK-RELEASE
  scenario: S-RNRXSP-COMPACK
  checkpoint: CK-RNRXSP-COMPACK
  outcome: w_compack 置位闭合六位后触发 will_free 并释放
  status: planned
- id: M-COMPACK-NEG
  scenario: S-RNRXSP-COMPACK-NEG
  checkpoint: CK-RNRXSP-COMPACK
  outcome: s_comp=0、w_datRsp=0 或已 compack 的负例不改变寄存状态
  status: planned
- id: M-RN-COMBINED-SNP
  scenario: S-RN-COMBINED
  checkpoint: CK-RN-COMBINED
  outcome: 同拍双路 opcode 7'h01 时组合 snoop 分支不受 replSnp 门控并更新 snpVec/w_snpRsp
  status: planned
- id: M-RN-COMBINED-URGENT
  scenario: S-RN-COMBINED
  checkpoint: CK-RN-COMBINED
  outcome: state_s_urgentRead 仍按单独 rnRxrsp 的新 snoop 向量与旧拍/数据状态计算
  status: planned
- id: M-RN-COMBINED-DATA
  scenario: S-RN-COMBINED
  checkpoint: CK-RN-COMBINED
  outcome: 仅当 rnRxdat 自身 replSnp=0 等资格满足时，数据、beatValid、w_datRsp 与错误规则生效
  status: planned
- id: M-MATCH-KEY
  scenario: S-MATCH-UNIQUE
  checkpoint: CK-MATCH-UNIQUE
  outcome: 按 valid 且 task_reqID==txnID 匹配并执行通道前置条件
  status: planned
- id: M-MATCH-NOMATCH
  scenario: S-MATCH-UNIQUE
  checkpoint: CK-MATCH-UNIQUE
  outcome: 不匹配或前置条件不满足时全部槽无副作用
  status: planned
- id: M-MATCH-DUP
  scenario: S-MATCH-DUP
  checkpoint: CK-MATCH-UNIQUE
  outcome: 重复 reqID 时最低槽优先且不广播（合法性待合同确认）
  status: gap
  reason: 在途 reqID 唯一性与重复命中处置合同未提供（R-MATCH-ID）；取得接口合同后定义最低槽优先、无广播或报错期望。
- id: M-TXRSP-QUALIFY
  scenario: S-TX-RSP
  checkpoint: CK-TX-RSP
  outcome: 非读槽满足 valid、w_datRsp、w_snpRsp、w_comp、s_urgentRead 与 !s_comp 后申请 txrsp
  status: planned
- id: M-TXRSP-MAP
  scenario: S-TX-RSP
  checkpoint: CK-TX-RSP
  outcome: chiOpcode 0x1B/0x17/(0x42 且 is_miss) 映射为 7'h05，其余映射为 7'h04
  status: planned
- id: M-TXRSP-FIELDS
  scenario: S-TX-RSP
  checkpoint: CK-TX-RSP
  outcome: txrsp 导出字段与匹配槽任务一致
  status: planned
- id: M-TXRSP-NOCOMPACK
  scenario: S-TX-RSP
  checkpoint: CK-TX-RSP
  outcome: w_compack=0 不阻止 txrsp 申请或握手
  status: planned
- id: M-TXRSP-HANDSHAKE
  scenario: S-TX-RSP
  checkpoint: CK-TX-RSP
  outcome: 仅 valid&&ready 握手沿置 state_s_comp 并推进释放
  status: planned
- id: M-TXDAT-QUALIFY
  scenario: S-TX-DAT
  checkpoint: CK-TX-DAT
  outcome: 读 opcode 7'h07/7'h26 满足资格后申请 txdat，且不要求 w_comp
  status: planned
- id: M-TXDAT-FIELDS
  scenario: S-TX-DAT
  checkpoint: CK-TX-DAT
  outcome: txdat 字段与两拍数据逐项一致
  status: planned
- id: M-TXDAT-HANDSHAKE
  scenario: S-TX-DAT
  checkpoint: CK-TX-DAT
  outcome: 仅 valid&&ready 握手沿置 state_s_comp 并推进释放
  status: planned
- id: M-TXARB-RR
  scenario: S-TX-ARB
  checkpoint: CK-TX-ARB
  outcome: 优先有效 pending 槽，否则最低 valid，并精确更新 pendingMask/rrGrantMask
  status: planned
- id: M-TXARB-TWOCH
  scenario: S-TX-ARB
  checkpoint: CK-TX-ARB
  outcome: txrsp 与 txdat 仲裁独立，同拍可服务不同槽并各自置 state_s_comp
  status: planned
- id: M-TXARB-NOSTARVE
  scenario: S-TX-ARB
  checkpoint: CK-TX-ARB
  outcome: 在有限合法窗口中每个持续合格槽按候选模型各服务一次
  status: planned
- id: M-TXBP-VALID
  scenario: S-TXBP-OBSERVE
  checkpoint: CK-TX-BACKPRESSURE
  outcome: ready=0 时 out_valid 仍等于 |valids，且仲裁状态只在有效握手沿推进
  status: planned
- id: M-TXBP-COMB
  scenario: S-TXBP-OBSERVE
  checkpoint: CK-TX-BACKPRESSURE
  outcome: 等待期候选变化按当前 valids 与历史掩码组合改变所选槽和载荷
  status: planned
- id: M-TXBP-STABLE
  scenario: S-TXBP-STABLE
  checkpoint: CK-TX-BACKPRESSURE
  outcome: valid 且 ready=0 期间载荷与所选槽是否必须保持（合同未定）
  status: gap
  reason: 下游 ready/valid 稳定性合同未提供（R-TX-ARB-STABLE）；取得合同后判定保持义务并保留等待期全窗口波形。
- id: M-URGENT-RECALC
  scenario: S-URGENT
  checkpoint: CK-URGENT
  outcome: rnRxrsp opcode 7'h01 重算为 0 后下一拍出现 urgentRead_valid
  status: planned
- id: M-URGENT-PRIO
  scenario: S-URGENT
  checkpoint: CK-URGENT
  outcome: 多槽 urgent 资格同时为 0 时固定选择最低槽号并输出其字段
  status: planned
- id: M-URGENT-HANDSHAKE
  scenario: S-URGENT
  checkpoint: CK-URGENT
  outcome: valid&&ready 握手沿置所选槽 s_urgentRead=1，下一拍不再申请
  status: planned
- id: M-URGENT-ALLOC
  scenario: S-URGENT
  checkpoint: CK-URGENT
  outcome: s4/s6 分配初值 s_urgentRead=1，不触发 urgentRead
  status: planned
- id: M-URGENT-IDLE
  scenario: S-URGENT-IDLE
  checkpoint: CK-URGENT
  outcome: urgentRead valid=0 时载荷约束待合同确认
  status: gap
  reason: 下游对无效 urgentRead 载荷是否必须为 0 未提供合同（P-10）；取得合同后补判。
- id: M-INFO-VALID
  scenario: S-INFO-VIEW
  checkpoint: CK-INFO-VIEW
  outcome: respInfo_valid=buffer_valid 且非 will_free，will_free 拍提前下降
  status: planned
- id: M-INFO-FIELDS
  scenario: S-INFO-VIEW
  checkpoint: CK-INFO-VIEW
  outcome: 16 路 respInfo 的 set/tag/opcode/reqID/w_snpRsp/w_compdata/is_miss 映射槽状态
  status: planned
- id: M-INFO-CLEAR
  scenario: S-INFO-VIEW
  checkpoint: CK-INFO-VIEW
  outcome: 复位空槽字段清 0；释放后仅要求 valid=0，槽内字段不假定清零
  status: planned
- id: M-INFO-COMPACK-COMB
  scenario: S-INFO-COMPACK-OBS
  checkpoint: CK-INFO-COMPACK
  outcome: 同拍组合 w_compack 只按 rnRxrsp valid/opcode/reqID 出现，不检查内部接受条件
  status: planned
- id: M-INFO-COMPACK-REG
  scenario: S-INFO-COMPACK-OBS
  checkpoint: CK-INFO-COMPACK
  outcome: 下一拍寄存 w_compack 仅在完整内部接受条件满足时置位
  status: planned
- id: M-INFO-COMPACK-CONTRACT
  scenario: S-INFO-COMPACK-CONTRACT
  checkpoint: CK-INFO-COMPACK
  outcome: 消费者对同拍组合或下一拍寄存 w_compack 的采样语义待确认
  status: gap
  reason: respInfo 消费者采样语义未提供（R-INFO-COMPACK、P-07）；取得消费者合同后定义同拍组合项是否合同要求。
- id: M-RESET-ASSERT
  scenario: S-RESET-CLEAR
  checkpoint: CK-RESET
  outcome: reset 异步清零槽与仲裁器；各 valid=0，寄存器载荷=0，txrsp 组合 chiOpcode=7'h04
  status: planned
- id: M-RESET-RELEASE
  scenario: S-RESET-CLEAR
  checkpoint: CK-RESET
  outcome: reset 释放后输出保持静默，新分配在下一上升沿恢复
  status: planned
- id: M-RESET-CONCURRENT
  scenario: S-RESET-CLEAR
  checkpoint: CK-RESET
  outcome: reset 与输入或 ready 同拍时异步复位优先且不接受事务
  status: planned
- id: M-RESET-INFLIGHT
  scenario: S-RESET-INFLIGHT
  checkpoint: CK-RESET
  outcome: 在途复位后的取消、重放与输出协议义务待合同确认
  status: gap
  reason: 系统复位取消与重放合同未提供（R-RESET-INFLIGHT）；取得系统合同后定义终态、生效沿与重放期望。
scenarios:
- id: S-ALLOC-SELECT
  requirement: FC-ALLOC-SELECT
  stimulus: 复位释放后，上游 MainPipe 接口角色在 io_fromMainPipe_alloc_s4_valid 与 io_fromMainPipe_alloc_s6_valid 上送单周期事件和互异任务字段，依次覆盖单路
    s4、单路 s6、同拍 s4+s6、占用 0/7/8/15 邻近槽以及填满 16 槽后的额外分配。输入在 clock 上升沿前稳定；分配无 ready/ack。
  expected: 上升沿按拍前空闲槽写入：s6 先选最低空闲槽，s4 在同一拍排除 s6 已选槽后选最低剩余槽；空闲不足时多出的分配不改写任何已有槽。下一拍 16 路 io_respInfo_i_valid/bits_set/bits_tag/bits_opcode/bits_reqID
    只出现预测的新占用，随后输出身份与成功分配一致。
  oracle: O-ALLOC 独立 16 槽占用模型（最低空闲、s6 先选、同拍互斥、满槽不覆盖）；当前为 inferred 刻画，满槽与配额合同 open。
  completion: 每次事件后的下一上升沿比较全部 16 路 respInfo；空闲不足与满槽场景在固定观察窗口内确认无新增 valid 且旧槽字段不变；对已占槽通过合法 ready 和完成状态逐项结清，只允许预测的槽变化。
  status: active
- id: S-ALLOC-WILLFREE
  requirement: FC-ALLOC-SELECT
  stimulus: 先以合法路径令某有效槽六位状态全 1，在该槽 will_free 组合成立的拍同时由 MainPipe 接口角色拉高 io_fromMainPipe_alloc_s4_valid，并保留另一个真正空闲槽；输入在上升沿前稳定。
  expected: will_free 拍该槽 io_respInfo_i_valid 已因 ~will_free 变为 0，但拍前 buffer_valid 仍为 1，所以该拍分配不能重用此槽而应落到其它最低空闲槽；下一个 clock 上升沿后原槽
    valid 清 0，新槽出现预测任务。
  oracle: O-ALLOC 独立释放占用模型（will_free 组合屏蔽、释放拍仍占用、下一上升沿清 valid）；当前为 inferred，释放条件合同 open。
  completion: 在 will_free 拍上升沿前采样全部 respInfo，再在下一上升沿后逐槽比较；确认原槽未被重用、新槽仅新增一次，并在固定窗口内确认原槽不再输出或接受更新。
  status: active
- id: S-ALLOC-S4
  requirement: FC-ALLOC-S4
  stimulus: 让目标槽先保存可区分的 data_0/data_1 后释放为无效，再由 MainPipe 接口角色在 io_fromMainPipe_alloc_s4_valid 上送单周期任务字段、task_snpVec_0、is_miss
    和四个 state_w_* 输入；s4 无数据端口，输入在上升沿前稳定。
  expected: 上升沿装载导出任务字段、输入状态初值和 is_miss，并强制 state_s_comp=0、state_s_urgentRead=1、beatValids=00；原 data_0/data_1 不清零。下一拍 respInfo
    的 valid/set/tag/opcode/reqID/w_snpRsp/w_compdata/w_compack/is_miss 与模型一致，后续合法输出若可见两拍则仍为旧数据。
  oracle: O-ALLOC 独立 s4 装载模型及旧数据保持刻画；当前为 inferred，s4 输入初值与旧数据保留合同 open。
  completion: 写入后的下一上升沿逐字段比较目标 respInfo 和全槽无额外占用；在固定窗口内经合法输入和 ready 构造输出并核对旧数据、强制初值及最终释放，未导出内部位只能由外部后果间接核对。
  status: active
- id: S-ALLOC-S6
  requirement: FC-ALLOC-S6
  stimulus: 让目标槽带有可区分的旧状态后释放为无效，再由 MainPipe 接口角色在 io_fromMainPipe_alloc_s6_valid 上送单周期任务字段、state_w_snpRsp、task_snpVec_0 和互异两拍
    data；s6 不提供 w_datRsp/w_compack/w_comp/is_miss。
  expected: 上升沿装载任务与两拍数据，并强制 state_w_datRsp=1、state_w_comp=1、state_w_compack=0、is_miss=0、beatValids=11、state_s_urgentRead=1、state_s_comp=0，不依赖旧状态。下一拍
    respInfo 的 w_compdata=1/w_compack=0/is_miss=0，读或非读 opcode 分别具备 txdat 或 txrsp 申请资格。
  oracle: O-ALLOC 独立 s6 强制状态和两拍装载模型；当前为 inferred，s6 事务类型、miss 与强制初值合同 open。
  completion: 上升沿后比较目标 respInfo 全字段；在固定窗口内对预测输出持续提供合法 ready 至握手并逐字段比较两拍数据，核对握手后 s_comp 外部后果和六位闭合释放，全槽不得出现额外输出。
  status: active
- id: S-ALLOC-FREE
  requirement: FC-ALLOC-FREE
  stimulus: 通过 s4 初值、sn/rn 输入、tx 握手、urgentRead 握手和 compack 的不同顺序令目标槽六位状态逐步为 1，并分别构造缺任一位的负例；在 will_free 组合成立拍由 MainPipe 接口角色尝试新分配，随后在
    valid 已清 0 的可用拍再次分配。
  expected: 仅六位全部为 1 时 will_free 成立：该拍 respInfo_valid 组合为 0，下一上升沿 buffer_valid 清 0，释放拍不可重用，之后槽不再输出或接受输入更新，下一可用拍可复用；缺任一位不释放。释放后也仅断言
    valid=0，不断言槽内字段清零。
  oracle: O-ALLOC 独立六位合取与释放生命周期模型；当前为 inferred，是否确需六位全 1 及释放后字段保留语义 open。
  completion: 对每个状态顺序在 will_free 拍、清除后的下一拍及再分配拍连续采样 16 路 respInfo；确认缺位负例不释放、释放拍无重用、下一拍无幽灵输出，并在固定窗口内逐槽结清所有活动义务。
  status: active
- id: S-SNRXDAT-PAIR
  requirement: FC-SNRXDAT
  stimulus: 分配一个读槽并令其初始 w_datRsp=0；snoop 数据生产者在两个相邻 clock 上升沿前分别用 io_snRxdat_valid=1、io_snRxdat_bits_opcode=7'h04、io_snRxdat_bits_txnID
    等于槽 task_reqID、dataID[1]=0 与 1 送互异 256-bit data；dataID[0] 固定为 0，不以低位别名扩充合法域。
  expected: 第一拍写 data_0 并使更新前拍数和为 0，state_w_datRsp 仍为 0；第二拍写 data_1 后由更新前 beatValids 恰有一拍使 state_w_datRsp=1。下一拍 respInfo bits_w_compdata
    与后续 txdat 两拍分别等于注入数据，拍序由 dataID[1] 决定。
  oracle: O-COLLECT 独立拍选择与 w_datRsp 预和模型；当前为 inferred，dataID[0] 与重复拍合同 open。
  completion: 每次输入后的下一上升沿比较全部 respInfo；在固定窗口内拉高 io_txdat_ready 至首次握手，逐拍比较两拍数据和任务字段，握手后核对 s_comp 外部后果与关闭/释放，无额外响应。
  status: active
- id: S-SNRXDAT-NOMATCH
  requirement: FC-SNRXDAT
  stimulus: 先建立一个有唯一 task_reqID 的有效读槽；snoop 数据生产者分别发送 io_snRxdat_valid=1 但 txnID 不匹配，以及 txnID 匹配但 opcode 为非 7'h04 的单周期事件，输入均在上升沿前稳定。
  expected: 两种负例均不写任何 data、beatValid 或 state_w_datRsp；全部 16 路 respInfo 和后续 tx 输出保持输入前模型状态，不出现额外握手。
  oracle: O-COLLECT 独立匹配与 opcode 门控模型；当前为 inferred，非法输入一般不构成额外功能承诺，仅验证规定的无副作用边界。
  completion: 每个负例后下一上升沿逐槽比较 respInfo，并在固定观察窗口内确认没有额外输出或状态变化；随后通过合法输入与 ready 结清预置槽。
  status: active
- id: S-SNRXDAT-DUP
  requirement: FC-SNRXDAT
  stimulus: 在有唯一匹配槽时尝试重复或迟到 dataID[1] 拍及乱序拍序列，并保留单拍/两拍正常序列对照。
  expected: 待确认：上游是否允许重复或迟到拍、w_datRsp 应否单调保留以及乱序拍是否应被忽略尚无独立合同；当前只能记录候选 RTL 的重算后果，不能作为正确性 golden。
  oracle: 尚无独立生产者合同；O-COLLECT 的候选规则不能替代合法性确认。
  completion: 取得 snRxdat 合法拍序列与冲突合同后定义期望和定向对照；在此之前保留为 deferred gap，不对重复或迟到拍判 PASS。
  status: deferred
  reason: 上游 snRxdat 重复、迟到和乱序拍的合法域与终止状态未确认（R-DATA-SN-PREMATURE、R-WDAT-CLEAR）；需生产者合同后补测。
- id: S-RNRXDAT-CLEAN
  requirement: FC-RNRXDAT
  stimulus: 对有效匹配槽令 task_replSnp=0，RN 数据生产者在 clock 上升沿前用 io_rnRxdat_valid=1、opcode=7'h01、匹配 txnID、dataID[1]=0/1、srcID=0 与非
    0、resp[2]=0 和互异 data 送两拍；覆盖 task_snpVec_0=0/1。
  expected: 按 dataID[1] 写对应拍并置 beatValid；snpVec_0<=old&(|srcID)，state_w_snpRsp<=~new_snpVec_0；state_w_datRsp<=&newBeatValids（两拍均有效才为
    1）。下一拍 respInfo bits_w_snpRsp/w_compdata 与后续 txdat 两拍及任务字段符合模型。
  oracle: O-COLLECT 独立 RN 数据与 snoop 归并模型；当前为 inferred，srcID/snpVec 协议语义 open。
  completion: 在数据写入拍后的下一上升沿比较 respInfo，并在固定窗口内提供 io_txdat_ready 至握手；逐拍比较数据与字段，握手后验证状态闭合/释放且无额外响应。
  status: active
- id: S-RNRXDAT-ERR
  requirement: FC-RNRXDAT
  stimulus: 对 chiOpcode=7'h07、7'h08、7'h09、7'h26 的有效匹配槽分别由 RN 数据生产者在上升沿前送 io_rnRxdat_valid=1、opcode=7'h01、匹配 txnID、resp[2]=1，并以
    resp[2]=0 作成对对照；保持 replSnp=0。
  expected: resp[2]=1 时仅 7'h07 槽把 task_resp bit2 置 1，并在 txrsp 输出可见；7'h08/7'h09 槽清 state_w_comp 使其 txrsp 资格消失；7'h26 不触发该错误处理。数据拍仍按正常规则写入；resp[2]=0
    时无错误副作用。
  oracle: O-COLLECT 独立按 chiOpcode 分组的错误响应模型；当前为 inferred，CHI/RN 错误编码合法性 open。
  completion: 输入后的下一上升沿比较 respInfo 与后续 txrsp/txdat 握手拍；覆盖错误/非错误成对对照并在固定窗口内确认资格、载荷、释放及无额外响应。
  status: active
- id: S-RNRXDAT-REPL
  requirement: FC-RNRXDAT
  stimulus: 构造 task_replSnp=1 的有效匹配槽，RN 数据生产者在上升沿前送 io_rnRxdat_valid=1、opcode=7'h01、匹配 txnID、合法 dataID[1] 与 data。
  expected: rnRxdat 的自身资格要求 task_replSnp=0，因此该输入不匹配，不写数据或 beatValid，也不改变 snoop、完成或错误状态；若与 rnRxrsp 同拍，仅组合 snoop 分支另按对应场景判定。
  oracle: O-COLLECT 独立匹配与 replSnp 门控模型；当前为 inferred，replSnp 语义 open。
  completion: 输入后的下一上升沿逐槽比较全部可观察 respInfo，并在固定窗口内确认无额外输出或槽变化；随后按合法路径结清预置槽。
  status: active
- id: S-BYPASS-0
  requirement: FC-BYPASS
  stimulus: 先准备一个带可区分旧 data_0/data_1 的有效读槽，再由 bypass 生产者在 clock 上升沿前送 io_bypassData_0_valid=1、opcode=7'h04、匹配 txnID 和新 data；该端口无
    dataID。
  expected: 上升沿写 data_0、置 beatValid_0=1 并使 state_w_datRsp=1；data_1 保持旧值。下一拍 respInfo bits_w_compdata=1，后续 txdat 的 data_0 为新值、data_1
    为旧值。
  oracle: O-COLLECT 独立 bypassData_0 模型；当前为 inferred，单拍完成和旧拍读取合同 open。
  completion: 输入后的下一上升沿比较 respInfo；在固定窗口内提供 io_txdat_ready 至握手，逐拍比较 data_0/data_1 与任务字段，随后核对释放且无额外响应。
  status: active
- id: S-BYPASS-1
  requirement: FC-BYPASS
  stimulus: 对两个独立有效读槽或两个可观察用例分别令 dataID[1]=0 与 1，由 bypass 生产者在上升沿前送 io_bypassData_1_valid=1、opcode=7'h04、匹配 txnID 和互异 data；dataID[0]
    固定，不推断其语义。
  expected: 按 dataID[1] 写对应拍并置对应 beatValid，同时 state_w_datRsp=1；另一拍保持旧值。下一拍 bits_w_compdata 与后续 txdat 两拍数据符合模型。
  oracle: O-COLLECT 独立 bypassData_1 拍选择模型；当前为 inferred，dataID[0] 与单拍完成合同 open。
  completion: 每次输入后的下一上升沿比较 respInfo 与全槽无额外变化；在固定窗口内通过 txdat ready 完成握手、核对两拍数据和释放，收尾无额外输出。
  status: active
- id: S-BYPASS-PRIO
  requirement: FC-BYPASS
  stimulus: 在同一个上升沿前令 io_bypassData_1_valid、io_bypassData_0_valid、io_rnRxdat_valid、io_snRxdat_valid 和 io_fromMainPipe_alloc_s6_valid
    中可组合者命中同一有效槽，分别使用互异 data 与 dataID[1]，并保留单通道和分配对照；目标槽预置可区分旧两拍数据。
  expected: 对命中的同一数据拍，优先级为 bypassData_1 > bypassData_0（仅 data_0） > rnRxdat > snRxdat > alloc_s6；被写拍采用最高优先级数据，未写拍保持旧值；更高优先级写只覆盖其对应拍，不静默改写另一拍。
  oracle: O-COLLECT 独立并行写优先级模型；当前为 inferred，同拍多生产者合法性 open。
  completion: 在竞争上升沿后的下一拍逐拍比较 respInfo 与所有 16 路槽字段；在固定窗口内以 txdat 握手观察两拍结果，确认未写拍旧值和优先级差异，并完成释放。
  status: active
- id: S-SNRXSP
  requirement: FC-SNRXSP
  stimulus: 建立不要求 state_w_snpRsp=1 的有效匹配槽，snoop 响应生产者在 clock 上升沿前分别送 io_snRxrsp_valid=1、opcode=7'h04 与 7'h05、匹配 txnID。
  expected: 两种 opcode 均置 state_w_comp=1，使原本其余资格满足的非读槽具备 txrsp 申请；下一拍全部 respInfo 除模型预测字段外不变，后续 txrsp 只在握手沿消费。
  oracle: O-COLLECT 独立 snoop 响应状态模型；当前为 inferred，opcode 7'h04/7'h05 协议语义 open。
  completion: 输入后的下一上升沿与首次 txrsp 资格拍分别比较 respInfo、valid 和完整载荷；在固定窗口内提供 io_txrsp_ready 至握手，核对 s_comp 外部后果和释放，无额外输出。
  status: active
- id: S-SNRXSP-CONFLICT
  requirement: FC-SNRXSP
  stimulus: 对 chiOpcode=7'h08/7'h09 的有效匹配槽，在同一 clock 上升沿前由 snoop 响应生产者送 io_snRxrsp_valid=1、opcode=7'h04/7'h05，同时由 RN 数据生产者送
    io_rnRxdat_valid=1、resp[2]=1、相同 txnID，并保留各自单路对照。
  expected: 同拍 rnRxdat 错误分支清 state_w_comp 的效果优先于 snRxrsp 的置位效果，最终不出现 txrsp 资格；单路 snRxrsp 对照仍置 w_comp，单路错误对照仍清 w_comp。
  oracle: O-COLLECT 独立同拍优先级模型；当前为 inferred，冲突生产者合法性与优先级合同 open。
  completion: 冲突后的下一上升沿比较全部可观察 respInfo，并在固定合法观察窗口内确认不出现错误 txrsp；用单路正反例区分优先级，再完成预置槽的合法释放。
  status: active
- id: S-SNRXSP-NOMATCH
  requirement: FC-SNRXSP
  stimulus: 建立唯一有效槽后，由 snoop 响应生产者分别送 io_snRxrsp_valid=1 但 txnID 不匹配，以及 txnID 匹配但 opcode 非 7'h04/7'h05；另保留空槽对照。
  expected: 上述负例均不改变任何槽的 state_w_comp、respInfo 字段或 txrsp 资格；不出现额外输出或释放。
  oracle: O-COLLECT 独立匹配与 opcode 门控模型；当前为 inferred。
  completion: 每个负例后的下一上升沿比较 16 路 respInfo，并在固定观察窗口内确认无输出与状态变化；再通过合法路径结清预置槽。
  status: active
- id: S-RNRXSP-SNP
  requirement: FC-RNRXSP-SNP
  stimulus: 对 state_w_snpRsp=0 的匹配有效槽，RN 响应生产者在 clock 上升沿前送 io_rnRxrsp_valid=1、opcode=7'h01、匹配 txnID、srcID=0 与非 0；组合 task_snpVec_0=0/1、旧
    beatValids 及 state_w_datRsp 不同前态。
  expected: snpVec_0<=old&(|srcID)，state_w_snpRsp<=~new_snpVec_0；state_s_urgentRead<=newSnpVec_1_0 | 旧 beatValid_0 | 旧 beatValid_1
    | 旧 state_w_datRsp，后三项均取更新前寄存器。下一拍 respInfo w_snpRsp 与后续 urgentRead 资格符合模型。
  oracle: O-COLLECT 与 O-URGENT 独立 snoop 与紧急读重算模型；当前为 inferred，srcID/opcode 语义 open。
  completion: 输入后的下一上升沿比较 respInfo；持续提供 io_urgentRead_ready 至首次握手或窗口超时并核对最低槽和载荷，握手后下一拍确认不再申请，并在有限窗口内完成槽结清。
  status: active
- id: S-RNRXSP-SNP-DONE
  requirement: FC-RNRXSP-SNP
  stimulus: 构造 state_w_snpRsp=1 的匹配有效槽，RN 响应生产者在上升沿前送 io_rnRxrsp_valid=1、opcode=7'h01、匹配 txnID，并保留相应 state_w_snpRsp=0 正例。
  expected: state_w_snpRsp=1 时不满足 opcode 7'h01 的匹配前置条件，snpVec/w_snpRsp/s_urgentRead 与全部槽状态保持；正例对照仍按模型更新。
  oracle: O-COLLECT 独立 snoop 完成门控模型；当前为 inferred。
  completion: 输入后的下一上升沿比较全槽 respInfo 与 urgentRead 资格，并在固定窗口内确认无副作用；用正例确认路径可达后按合法方式释放预置槽。
  status: active
- id: S-RNRXSP-COMPACK
  requirement: FC-RNRXSP-COMPACK
  stimulus: 先经合法 txrsp 或 txdat 握手令匹配槽满足 state_w_datRsp=1、state_s_comp=1、state_w_compack=0，再由 RN 响应生产者在 clock 上升沿前送 io_rnRxrsp_valid=1、opcode=7'h02、匹配
    txnID。
  expected: 完整内部接受条件成立，下一上升沿寄存 state_w_compack=1；该位与其余状态闭合后可触发 will_free，下一拍清 valid。同拍 io_respInfo_i_bits_w_compack 可能已由组合项提前为
    1，但寄存置位只在下一拍确认。
  oracle: O-COLLECT 独立 compack 接受模型及 O-INFO 相位模型；当前为 inferred，compack 相对 tx 时序和重试责任 open。
  completion: 分别保存 rnRxrsp 同拍输入前组合 respInfo、下一拍寄存值和释放后的下一拍；至少比较 w_compack、valid 与后续无输出，若无寄存置位或错误释放则记录失败，合同缺失部分保持 open。
  status: active
- id: S-RNRXSP-COMPACK-NEG
  requirement: FC-RNRXSP-COMPACK
  stimulus: 分别构造 state_s_comp=0、state_w_datRsp=0、state_w_compack 已为 1 以及 txnID 不匹配的有效槽，RN 响应生产者在上升沿前送 io_rnRxrsp_valid=1、opcode=7'h02；每种情况保留满足条件的正例对照。
  expected: 上述负例均不接受 compack，下一拍 state_w_compack 的寄存值不变，其他槽字段和输出资格保持；同拍组合 respInfo bits_w_compack 若匹配 task_reqID 可提前出现，但不代表寄存器状态改变。
  oracle: O-COLLECT 独立 compack 前置条件和 O-INFO 同拍/寄存分离模型；当前为 inferred。
  completion: 对每个负例在输入上升沿前采样组合 w_compack，在下一上升沿后采样寄存后果和释放资格；固定窗口内确认无状态改变并完成预置槽结清，不把同拍组合值误判为寄存置位。
  status: active
- id: S-RN-COMBINED
  requirement: FC-RN-COMBINED
  stimulus: 在同一 clock 上升沿前同时由 RN 数据生产者送 io_rnRxdat_valid=1 和由 RN 响应生产者送 io_rnRxrsp_valid=1，双方 opcode=7'h01、相同 txnID 命中 state_w_snpRsp=0
    的槽；覆盖 srcID=0/非 0、resp[2]=0/1、task_replSnp=0/1，并保留单路和异 txnID 对照。
  expected: 专用同拍分支中 snpVec_0<=old&(|rnRxdat.srcID)&(|rnRxrsp.srcID)，state_w_snpRsp<=~newSnpVec_2_0；state_s_urgentRead 仍按仅
    rnRxrsp 的 newSnpVec_1_0 与旧 beatValids/w_datRsp 计算。组合 snoop/urgent 分支不检查 task_replSnp；只有 rnRxdat 自身资格（含 task_replSnp=0）满足时，数据、beatValid、w_datRsp
    与错误规则才生效。
  oracle: O-COLLECT 与 O-URGENT 独立组合更新模型；当前为 inferred，双路同拍合法性和专用分支优先级 open。
  completion: 组合拍后的下一上升沿比较 w_snpRsp/w_compdata 与全槽字段；在固定窗口内分别完成预期 urgentRead 和 tx 输出握手，逐项比较载荷并结清槽，replSnp=0/1 对照必须产生可区分的数据后果。
  status: active
- id: S-MATCH-UNIQUE
  requirement: FC-MATCH-UNIQUE
  stimulus: 建立多个 task_reqID 唯一的有效槽，逐通道由对应生产者发送合法 txnID、opcode 与前置状态，再发送 txnID 不匹配、opcode 不符、槽无效、replSnp=1、w_snpRsp=1 或 w_datRsp/s_comp
    不满足的负例；同拍多通道命中相同或不同槽另作竞争对照。
  expected: 匹配键仅为 valid 槽的 task_reqID==txnID 并按通道条件过滤：sn 不要求 w_snpRsp，rnRxdat 要求 replSnp=0，rnRxrsp opcode 7'h01 要求 w_snpRsp=0，opcode
    7'h02 要求 w_datRsp&s_comp&~w_compack；唯一流只更新预测槽，不广播到其它槽，负例不改变任何槽。
  oracle: O-COLLECT 独立逐通道匹配模型；当前为 inferred，重复 identity 的合法性 open。
  completion: 每次更新后的下一上升沿比较 16 路 respInfo 的实际变化集合，并在固定窗口内用唯一输出身份核对目标槽；负例窗口确认无变化和额外响应，全部活动槽通过合法 ready 与完成路径结清。
  status: active
- id: S-MATCH-DUP
  requirement: FC-MATCH-UNIQUE
  stimulus: 构造两个具有相同 task_reqID 的有效槽，输入生产者发送命中该 txnID 的数据或响应，并保留唯一 reqID 对照。
  expected: 待确认：上游是否保证在途 reqID 唯一以及重复命中应忽略、报错还是按最低槽更新尚无独立合同；候选 RTL 只更新最低槽且不广播，但不能据此作为 golden。
  oracle: 尚无独立合同；O-COLLECT 的最低槽选择只是实现刻画。
  completion: 取得 reqID 唯一性和冲突输入处置合同后定义期望与成对比较；在此之前保留 deferred gap，不判 PASS。
  status: deferred
  reason: 在途 reqID 唯一性与重复命中处置合同未提供（R-MATCH-ID）；需上下游接口合同确认后补测。
- id: S-TX-RSP
  requirement: FC-TX-RSP
  stimulus: 由已分配的合法槽建立非读 opcode 7'h1B、7'h17、7'h42（is_miss=0/1）和其它非读 opcode 前态，满足 valid、w_datRsp、w_snpRsp、w_comp、s_urgentRead、~s_comp；txrsp
    接收端在组合拍前提供 io_txrsp_ready=1，另保留 ready=0 对照。
  expected: 满足资格时 io_txrsp_valid=1，tgtID/srcID/txnID/dbID/resp/fwdState/pCrdType 与槽一致；原 opcode 为 7'h1B、7'h17 或 7'h42 且 is_miss=1
    时输出 chiOpcode=7'h05，否则 7'h04。w_compack=0 不阻止申请或握手；只有上升沿 valid&&ready 才置 state_s_comp 并推进释放。
  oracle: O-OUTPUT 独立 txrsp 资格、字段和 opcode 映射模型；当前为 inferred，映射语义与相对 compack 时序 open。
  completion: 在固定窗口内保持 ready 至首次握手，逐字段比较握手拍并确认没有重复输出；握手后下一拍核对该槽资格消失、s_comp 外部后果与释放结清，窗口内无额外 txrsp。
  status: active
- id: S-TX-DAT
  requirement: FC-TX-DAT
  stimulus: 由已分配合法槽准备读 opcode 7'h07/7'h26、可区分两拍数据及 w_comp=0/1 前态，满足 valid、w_datRsp、w_snpRsp、s_urgentRead、~s_comp；txdat 接收端在组合拍前提供
    io_txdat_ready=1，另保留 ready=0 对照。
  expected: io_txdat_valid=1，task_tgtID/srcID/txnID/homeNID/dbID/resp/fwdState 与槽一致，data_data_0/data_data_1 逐 bit 等于写入值；资格不要求
    state_w_comp 或 state_w_compack。只有上升沿 valid&&ready 置 state_s_comp 并推进释放。
  oracle: O-OUTPUT 独立 txdat 资格与两拍数据模型；当前为 inferred，下游字段裁剪合同 open。
  completion: 在固定窗口内保持 ready 至首次握手，逐字段逐拍比较并确认无重复输出；握手后下一拍核对 s_comp 外部后果与释放，窗口内无额外 txdat。
  status: active
- id: S-TX-ARB
  requirement: FC-TX-ARB
  stimulus: 建立多个 task_reqID/txnID/dbID 唯一的有效槽，使多个槽同时满足 txrsp 或 txdat 资格；在连续 clock 上升沿执行连续握手、穿插 ready=0，以及 txrsp/txdat 同拍服务不同槽，并覆盖低槽、中间槽和
    pending 槽。
  expected: 每个仲裁器 out_valid=|valids；先对 (rrGrantMask&pendingMask) 取最低置位 rrSelOH，若该位仍在当前 valids 中则选它，否则选当前最低 valid 槽；仅 valid&&ready
    上升沿更新 pendingMask<=valids&~chosenOH 和高位 rrGrantMask，并置所选槽 state_s_comp。txrsp 与 txdat 状态互不共享，可同拍分别服务不同槽。
  oracle: O-OUTPUT 独立双仲裁 pending/rrGrant 状态机；当前为 inferred，公平性与无饥饿外部合同 open。
  completion: 逐握手记录输出唯一身份并与模型顺序比较；在固定窗口内让每个持续合格槽至少服务一次或记录超时，检查无重复/漏槽、双通道独立状态以及每次握手后的释放后果。
  status: active
- id: S-TXBP-OBSERVE
  requirement: FC-TX-BACKPRESSURE
  stimulus: 先令一个槽具备 txrsp 或 txdat 资格，由下游在 clock 上升沿前将对应 ready 拉低至少一拍，等待期间加入更高及更低槽号的新合格槽或改变候选状态，再恢复 ready；覆盖两个通道分别背压。
  expected: ready=0 时 out_valid 仍等于 |valids，仲裁 pending/rrGrant 不推进；chosenOH 是当前 valids 与历史掩码的纯组合函数，所以等待期新候选或状态变化可按候选模型改变所选槽与载荷；仅恢复后
    valid&&ready 的上升沿推进并置 s_comp。
  oracle: O-OUTPUT 独立组合仲裁模型；当前只刻画候选行为，不把 RTL 行为自动视作合法稳定性合同。
  completion: 连续保存 ready=0 全窗口每拍的 valid 与完整导出载荷，随后记录候选变化拍和恢复 ready 的握手拍；固定窗口内确认只发生一次握手且槽最终结清，稳定性合同缺失处保持 open/uncertain。
  status: active
- id: S-TXBP-STABLE
  requirement: FC-TX-BACKPRESSURE
  stimulus: 执行标准 ready/valid 稳定性对照：valid=1 且 ready=0 时保持候选不变，并另在等待期加入新合格槽。
  expected: 待确认：下游是否要求 valid 且 ready=0 期间保持所选槽和载荷、加入新候选时是否允许切换尚无独立合同；当前 RTL 无锁存选择寄存器。
  oracle: 尚无独立 ready/valid 稳定性合同。
  completion: 取得下游握手合同后定义保持义务并逐拍比较；若合同要求保持而实际变化则保留 FAIL 与完整等待期波形，若允许则记录依据；当前保持 deferred gap。
  status: deferred
  reason: ready/valid 稳定性合同未提供（R-TX-ARB-STABLE）；需下游握手合同确认 valid&&!ready 期间载荷保持义务。
- id: S-URGENT
  requirement: FC-URGENT
  stimulus: 通过合法的 rnRxrsp opcode 7'h01 重算路径令多个槽 state_s_urgentRead 变为 0（newSnpVec_1_0=0、旧 beatValids=0、旧 w_datRsp=0），由 urgentRead
    接收端交替驱动 io_urgentRead_ready=0/1；另覆盖 s4/s6 分配初值与单槽重算。
  expected: io_urgentRead_valid 为任一 valid 且 s_urgentRead=0 的槽的 OR；固定取最低合格槽，set/bank/tag/tgtID/srcID/pCrdType 来自该槽，txnID 取
    task_reqID。valid&&ready 上升沿只把所选槽 s_urgentRead 置 1，下一拍不再申请；分配初值 s_urgentRead=1 不触发请求。
  oracle: O-URGENT 独立最低槽选择与握手模型；当前为 inferred，协议含义、允许事务类型和时限合同 open。
  completion: 在重算拍后的下一上升沿必须看到预期 valid；持续 ready 至握手或固定窗口超时，逐字段比较多槽顺序和握手后下一拍无重复申请，并合法结清或释放各槽。
  status: active
- id: S-URGENT-IDLE
  requirement: FC-URGENT
  stimulus: 当不存在 valid 且 s_urgentRead=0 的槽时，使 io_urgentRead_valid=0，并采样 io_urgentRead_bits_* 的组合载荷。
  expected: 待确认：当前组合索引在无合格槽时仍由槽 15 一类的寄存器载荷驱动，但下游是否要求 valid=0 时载荷为 0 尚无合同。
  oracle: 尚无独立下游合同；不能以 RTL 当前载荷作为 golden。
  completion: 取得下游无效通道载荷合同后定义期望并补判；在此之前只保存观察并保持 deferred gap，不判 PASS。
  status: deferred
  reason: urgentRead valid=0 时载荷是否必须为 0 的下游合同未提供（P-10）。
- id: S-INFO-VIEW
  requirement: FC-INFO-VIEW
  stimulus: 覆盖 reset 后空槽、单槽与多槽分配、sn/rn/bypass 输入更新、will_free 拍、下一个上升沿清 valid 以及释放后再分配等历史；在输入上升沿前采样同拍组合 respInfo，在每个上升沿后采样寄存变化。
  expected: 每槽 io_respInfo_i_valid=buffer_valid&~will_free，bits_set/tag/opcode/reqID/w_snpRsp/w_compdata/is_miss 与槽寄存器一致，opcode
    为原始 chiOpcode；w_compack 按 FC-INFO-COMPACK 分离组合与寄存。复位空槽字段为 0；释放后只要求 valid=0，不假定槽内字段清零。
  oracle: O-INFO 独立 16 路组合快照模型；当前为 inferred，消费者采样相位与 will_free 提前下降合同 open。
  completion: 每个历史节点覆盖输入前组合拍、下一上升沿后的重置寄存值和释放后的下一拍；逐槽逐字段比较 16 路 respInfo 并确认无额外 valid，随后完成所有已分配槽的合法释放。
  status: active
- id: S-INFO-COMPACK-OBS
  requirement: FC-INFO-COMPACK
  stimulus: 在 io_rnRxrsp_valid=1、opcode=7'h02、指定 txnID 的同拍，由 RN 响应生产者分别命中满足与不满足内部接受条件的有效槽、无效槽和重复 reqID 槽，并设置不同 state_w_compack
    初值；在上升沿前与后分别采样 respInfo。
  expected: 同拍组合 io_respInfo_i_bits_w_compack 只要 rnRxrsp valid/opcode/txnID 匹配该槽 task_reqID 就置 1，不检查槽 valid、w_datRsp、s_comp
    或最低槽优先级；下一拍寄存 state_w_compack 仅在完整内部接受条件成立时置位，因此接受与拒绝槽可出现同拍/下拍差异。
  oracle: O-INFO 与 O-COLLECT 独立组合/寄存分离模型；当前为 inferred，消费者采样语义 open。
  completion: 每个正反例成对保存输入前组合同拍、下一拍寄存值及后续完整观察窗口；比较同拍提前暴露与内部接受条件差异，并在固定窗口内确认状态和释放后果；合同缺失时不因观察吻合判 PASS。
  status: active
- id: S-INFO-COMPACK-CONTRACT
  requirement: FC-INFO-COMPACK
  stimulus: 评估 MainPipe/respInfo 消费者对同拍组合 w_compack 与下一拍稳定寄存值的采样时机和接受条件依赖。
  expected: 待确认：消费者是否允许/要求同拍组合提前暴露，以及是否应以下一拍寄存值判断完成，尚无独立消费者合同。
  oracle: 尚无独立消费者合同；RTL 组合表达式不构成确认依据。
  completion: 取得 respInfo 消费者采样相位合同后定义判据并补定向比较；当前只保留观察和 deferred gap，不判 PASS。
  status: deferred
  reason: respInfo 消费者采样语义（同拍组合或下一拍寄存）未提供（R-INFO-COMPACK、P-07）。
- id: S-RESET-CLEAR
  requirement: FC-RESET
  stimulus: 在空槽、单槽/多槽在途、不同完成阶段、两个仲裁器存在 pending 状态，以及 reset 与输入或 ready 同拍的条件下，由系统接口角色断言高有效 reset 并在保持若干拍后释放，随后发起新分配。
  expected: reset 断言瞬时异步清零全部 16 槽 valid、任务/状态/数据/beatValids/is_miss 和两个仲裁器 pendingMask/rrGrantMask。复位期与释放后各输出 valid=0，寄存器驱动载荷为
    0；但 io_txrsp_bits_chiOpcode 由组合映射为 7'h04。释放后新分配按正常规则恢复。
  oracle: O-RESET 独立异步固定清零模型；当前结构清零为 inferred，在途取消、重放与无效载荷合同 open。
  completion: 在 reset 断言瞬时、保持期、释放后的下一上升沿和新分配恢复拍连续采样全部输出；逐槽确认无旧 valid/输出，新事务在固定窗口内正常出现且无未请求输出。
  status: active
- id: S-RESET-INFLIGHT
  requirement: FC-RESET
  stimulus: 在有不同完成阶段和未偿还事务时断言 reset 后释放，观察已接受事务的取消、重放、新分配以及复位时下游可见性。
  expected: 待确认：在途事务是否必须取消、由谁重放、软件可见终态和复位周期输出协议尚无独立系统合同；当前仅可确认寄存器清零结构后果。
  oracle: 尚无系统复位/取消合同；O-RESET 只覆盖固定清零值。
  completion: 取得系统复位合同后定义生效沿、取消/重放与新事务期望并补定向比较；当前保留 deferred gap，不把清零观察当作完整复位通过。
  status: deferred
  reason: 系统复位取消和重放合同未提供（R-RESET-INFLIGHT）；需系统与接口负责人确认终态、生效沿和重放要求。
```

## 退出与残余

本阶段的完成标准是 6 个行为组、20 条要求、20 个检查点均至少由一个场景承接，全部 36 个稳定场景与 77 个矩阵行可对账，6 个现有 deferred/gap 不被删除或升级，并且不执行仿真、不产生运行结论。后续真实执行时，所有 `planned` 行必须由当前基线的新构建、合法硬件事务和独立预期逐项比较，保留真实 FAIL、ERROR、XFAIL、SKIP、UNCERTAIN 与未确认项；取得独立接口合同前，不得把本规格的 inferred 刻画宣称为硬件通过。
