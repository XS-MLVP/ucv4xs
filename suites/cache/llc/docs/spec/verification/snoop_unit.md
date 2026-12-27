
# snoop_unit 验证规格

## 范围、依据与复用边界

- 本规格对应 `ut_project/docs/spec/design/snoop_unit.md`（`kind: design`，`dut: snoop_unit`），覆盖 5 个行为族 `FG-BYPASS`、`FG-BUFFER`、`FG-DEP`、`FG-OUT`、`FG-RESET`，9 条要求 `FC-BYPASS`、`FC-BUFFER-ALLOC`、`FC-BUFFER-ISSUE`、`FC-BUFFER-FULL`、`FC-CONCURRENCY`、`FC-DEP-MATCH`、`FC-DEP-ACK`、`FC-OUT-HANDSHAKE`、`FC-RESET`，以及对应 9 个检查点 `CK-*`。
- 当前目标是香山公开主线 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab` 的 `DefaultConfig`。`baseline.json` 给出的当前闭包为 `inputs/rtl/SnoopUnit.sv`（SHA-256 `cbe45dd5ccf562a97f5dac36baced327debfc0c5559f739c414dd0a122d5b68d`）与 `inputs/rtl/FastArbiter_119.sv`（SHA-256 `9aac7885a70df1e709c6c4f3a8cd99482be39b0176c9a65f31f1c0b28627283f`）。
- 资料模式仍为 `derive`：`ut_project/results/input_inventory.json` 的 `documents` 为空，没有启动时提供的独立接口或微架构合同。因此，端口和生命周期事实可用于组织测试，但行为期望只能保持设计规格中的 `inferred` 或 `open`，不能由 RTL、测试输出或本规格自身提升为 `confirmed`。
- 本规格优先复用并核对了只读 `previous_project/docs/spec/verification/snoop_unit.md`。保留其全部 26 个旧场景 ID 与旧 FAIL 对应的 `S-ISSUE-BACKPRESSURE`，并按当前设计规格补充生产者、端口、前态、生效沿、接收端、输出字段、独立 oracle、禁止副作用和 completion。
- 操作员补入的当前 `ut_project/env/oracle.py`、`ut_project/env/checker.py`、`ut_project/coverage.py`、`ut_project/tests/test_scenario_templates.py` 与 `ut_project/tests/test_random_scenarios.py` 已按当前路径复核；核心文件 SHA-256 与 `baseline.json` 的 `prior_files` 一致。复用源码中仍有旧提交注释，因此它们只能作为待当前基线重验的独立候选模型与比较设施，不能当作新基线的运行收据，也不能证明新 RTL 已通过。
- 本阶段只维护场景、结果矩阵、独立 oracle、抽样策略、未确认项和完成义务，不构建、不运行测试、不实现用例，也不填写尚未执行的运行状态。

## 硬件事务与采样语义

- **生产者与请求接受。** 上游 snoop 请求源在 `io_in_valid=1` 时，把 `io_in_bits_set[12:0]`、`bank[1:0]`、`tag[26:0]`、`replSnp`、`snpVec_0`、`txnID[11:0]`、`chiOpcode[6:0]`、`retToSrc` 同时送到 `io_in_*`；本 DUT 没有输入 ready。一个 offered 请求由输入侧分配独立 UID，身份来自完整输入快照，不是输出反推值。输入只在两种情况下被本层接受：同拍直通握手，或写入 16 槽缓冲；满缓冲且不能直通时的未接受/丢弃规则仍为 `open`。
- **依赖表与 ack 生产者。** 上游/一致性层在每拍提供 16 组 `io_respInfo_{0..15}_{valid,bits_set,bits_tag,bits_opcode,bits_reqID,bits_w_compack}`，并可通过 `io_ack_valid`、`io_ack_bits_txnID[11:0]`、`io_ack_bits_opcode[6:0]` 送 ack。当前候选匹配要求：请求 `replSnp=1`，某表项 `valid=1`、`{tag,set}` 与请求逐位相等、`opcode∈{0x26,0x07,0x0C}` 且 `w_compack=0`；`bank` 不参与匹配。多表项命中时取最低索引匹配项的 `reqID` 作为 `waitID`。ack 仅在 `io_ack_valid=1`、`opcode=0x02` 且 `txnID==waitID` 时解锁，并按写前等待集合每拍最多解锁最低索引一项。
- **前态、相位与提交沿。** 对每个时钟周期，驱动方在下降沿后的驱动窗口写齐全部非时钟输入，等待组合稳定，在 `clock` 下一个上升沿之前采集同一个不可变全通道快照；`ReferenceModel` 以快照中的实际输入和写前状态预测本拍组合输出，`SnoopUnitChecker` 先更新逐 UID 账本并执行完整可见输出比较，再由唯一 `Execution`/时钟后端提交一个上升沿。因此“同拍”指同一上升沿前已稳定的输入和组合输出；“下一拍”指该上升沿后的新状态在下一个采样窗口可见。
- **输出消费者与握手。** 下游通过 `io_out_ready` 接收结果，只在 `clock` 上升沿 `io_out_valid & io_out_ready` 时消费一次。`io_out_valid` 与全部 payload 是组合输出，`io_out_valid` 不依赖 `io_out_ready`；必须同时核对有效位和 10 个字段：`set[12:0]`、`bank[1:0]`、`tag[26:0]`、`snpVec_0`、`txnID[11:0]`、`fwdNID[10:0]`、`fwdTxnID[11:0]`、`chiOpcode[6:0]`、`retToSrc`、`doNotGoToSD`。
- **输出字段与盲区。** 当前候选规格要求直通与有效缓冲项的 `fwdNID=0`、`fwdTxnID=0`、`doNotGoToSD=1`；这些常量的功能语义仍为 `inferred`。`replSnp` 会参与输入/缓冲内部匹配，但顶层没有 `io_out_bits_replSnp`，不能从本层输出证明端到端传递。无效拍 payload 的协议语义也未确认；当前比较器按候选规格记录完整可见向量，但该严格比较不等同于已确认协议要求，保留 `OBS-INVALID`。
- **背压与缓冲释放。** 候选接口要求 `io_out_valid=1` 且 `io_out_ready=0` 时已呈现项水平保持，但当前 RTL 组合选择没有独立保持寄存器，旧基线曾出现 ack 解锁低槽后无握手切换 payload。该行为必须在新基线合法复验；没有新 run 与波形前，不把旧 FAIL 迁移成当前 PASS，也不删除水平保持断言。
- **内部状态观察精度。** `buffer_*_valid`、`ready`、`waitID`、`chosen`、`insertIdx`、`pendingMask`、`rrGrantMask` 均无顶层端口。场景只能通过输出身份、顺序、出现时机、缺失和每 UID 次数间接核对，不得声称直接观察槽号、waitID 或仲裁掩码。
- **复位。** `reset` 为异步高有效；候选规则在断言时清空 16 槽和仲裁状态，在释放后从空态工作。当前组合直通表达式不包含 `reset`，复位断言期间是否应门控输入/输出以及在途项取消的精确生效沿均无独立合同，保持 `open`，只能记录端口观察，不能自行判定通过或缺陷。

## 行为类与场景关联

| 行为族 / 要求 / 检查点 | 保留场景 | 结果域 | 处置 |
|---|---|---|---|
| `FG-BYPASS` / `FC-BYPASS` / `CK-BYPASS` | `S-BYPASS-EMPTY-READY`、`S-BYPASS-NOMATCH-REPLSNP1`、`S-BYPASS-BACKPRESSURE-BUFFER`、`S-BYPASS-BLOCKED-BY-READY` | 同拍直通、字段保真、逐条件否定、背压后入缓冲、被就绪项阻挡 | 全部 `active`，结构化矩阵为 `planned` |
| `FG-BUFFER` / `FC-BUFFER-ALLOC` / `CK-BUFFER-ALLOC` | `S-ALLOC-FIELD-HOLD`、`S-ALLOC-LOWEST-SLOT`、`S-ALLOC-DEP-WAITING` | 字段保持、最低空闲槽、依赖等待与解锁后发出 | 全部 `active`，`planned` |
| `FG-BUFFER` / `FC-BUFFER-ISSUE` / `CK-BUFFER-ISSUE` | `S-ISSUE-RR-DRAIN`、`S-ISSUE-BACKPRESSURE` | 轮询顺序、每拍一项、握手释放、背压水平保持 | `active`；旧 FAIL `BUG-001-CASE-004` 绑定 `S-ISSUE-BACKPRESSURE`，水平保持矩阵项保持 `gap`，当前基线必须合法复验 |
| `FG-BUFFER` / `FC-BUFFER-FULL` / `CK-BUFFER-FULL` | `S-FULL-DROP-17TH`、`S-FULL-SAMECYCLE-RELEASE`、`S-FULL-BYPASS-WHEN-FULL` | 满缓冲丢弃、同拍释放不复用、全等待时仍可直通 | 前两项 `deferred` 且 `gap`；第三项 `active`、`planned` |
| `FG-BUFFER` / `FC-CONCURRENCY` / `CK-CONCURRENCY` | `S-CONC-ISSUE-ALLOC` | 同拍发出旧项并写新项，写前 valid 不复用释放槽 | `active`，`planned` |
| `FG-DEP` / `FC-DEP-MATCH` / `CK-DEP-MATCH` | `S-DEP-MATCH-POS`、`S-DEP-MATCH-NEG`、`S-DEP-MATCH-MULTI` | 三种合法 opcode、逐项否定、多命中最低索引 reqID | 全部 `active`，`planned` |
| `FG-DEP` / `FC-DEP-ACK` / `CK-DEP-ACK` | `S-DEP-ACK-MATCH`、`S-DEP-ACK-NEG`、`S-DEP-ACK-MULTI`、`S-DEP-ACK-SAMECYCLE-WRITE` | 单/多等待项解锁、非法 ack 保持、新写入不同拍解锁 | 全部 `active`，`planned` |
| `FG-OUT` / `FC-OUT-HANDSHAKE` / `CK-OUT-HANDSHAKE` | `S-OUT-HANDSHAKE`、`S-OUT-CONST-FIELDS`、`S-OUT-REPLSNP-OBS` | 两种来源、握手计数、常量字段、`replSnp` 未导出 | 前两项 `active`、`planned`；`S-OUT-REPLSNP-OBS` 为 `deferred` 且 `gap` |
| `FG-RESET` / `FC-RESET` / `CK-RESET` | `S-RESET-CANCEL`、`S-RESET-BYPASS-DURING`、`S-RESET-POST-EMPTY` | 取消在途、复位期组合直通、释放后空态 | `S-RESET-POST-EMPTY` 为 `active`、`planned`；前两项为 `deferred` 且 `gap` |

## 类别 × 结果域矩阵

下表仅使用本阶段的 `planned`、`gap`、`na`、`out-of-domain`；`planned` 是待执行计划，不是通过。`na` 均给出本层责任不承担的承接原因，当前无已确认的 `out-of-domain` 行为；未确认项没有被改写为不适用。

| 行为族 \ 结果域 | 同拍完成/字段保真 | 背压/缓冲分配 | 仲裁/顺序/释放 | 满缓冲 | 同拍并发 | 依赖匹配/否定 | ack 解锁 | 复位 | 未导出/常量语义 |
|---|---|---|---|---|---|---|---|---|---|
| `FG-BYPASS` | planned：`S-BYPASS-EMPTY-READY` | planned：`S-BYPASS-BACKPRESSURE-BUFFER` | planned：`S-BYPASS-BLOCKED-BY-READY` | na：满缓冲策略由 `FC-BUFFER-FULL` 承接 | na：并发写缓冲由 `FC-CONCURRENCY` 承接 | planned：`S-BYPASS-NOMATCH-REPLSNP1`、`S-DEP-MATCH-NEG` | na：本族不定义 ack 规则，由 `FC-DEP-ACK` 承接 | na：复位职责由 `FG-RESET` 承接 | gap：`replSnp` 输出端口缺失，见 `M-OUT-REPLSNP-BLIND` |
| `FG-BUFFER` | planned：`S-ALLOC-FIELD-HOLD` | planned：`S-ALLOC-LOWEST-SLOT`、`S-ALLOC-DEP-WAITING` | planned：`S-ISSUE-RR-DRAIN`；gap：背压保持见 `M-ISSUE-BP-HOLD` | planned：`S-FULL-BYPASS-WHEN-FULL`；gap：`S-FULL-DROP-17TH`、`S-FULL-SAMECYCLE-RELEASE` 缺满缓冲合同 | planned：`S-CONC-ISSUE-ALLOC` | na：依赖判定由 `FG-DEP` 承接 | planned：`S-ALLOC-DEP-WAITING` 的解锁后发出；其余由 `FC-DEP-ACK` 承接 | na：复位清空由 `FG-RESET` 承接 | gap：背压保持缺独立合同且存在历史 FAIL，旧结果不能迁移 |
| `FG-DEP` | planned：`S-DEP-MATCH-POS`、`S-DEP-MATCH-NEG` | planned：`S-ALLOC-DEP-WAITING` | na：轮询顺序由 `FG-BUFFER` 承接 | na：满缓冲策略不属于本族 | na：并发分配由 `FG-BUFFER` 承接 | planned：`S-DEP-MATCH-POS`、`S-DEP-MATCH-NEG`、`S-DEP-MATCH-MULTI` | planned：`S-DEP-ACK-MATCH`、`S-DEP-ACK-NEG`、`S-DEP-ACK-MULTI`、`S-DEP-ACK-SAMECYCLE-WRITE` | na：复位规则由 `FG-RESET` 承接 | gap：`waitID/ready` 无端口，只能由时机和身份间接核对 |
| `FG-OUT` | planned：`S-OUT-HANDSHAKE` | planned：`S-OUT-HANDSHAKE` 的缓冲背压与恢复 | planned：`S-OUT-HANDSHAKE`；gap：`M-ISSUE-BP-HOLD` 的旧 FAIL 复验 | na：满缓冲来源由 `FG-BUFFER` 承接 | na：同拍并发由 `FG-BUFFER` 承接 | na：匹配由 `FG-DEP` 承接 | na：解锁由 `FG-DEP` 承接 | na：复位输出语义由 `FG-RESET` 承接 | gap：`replSnp` 未导出，`fwdNID/fwdTxnID/doNotGoToSD` 常量语义待确认 |
| `FG-RESET` | gap：`S-RESET-BYPASS-DURING` 缺复位期直通期望 | na：背压保持由 `FG-OUT` 承接 | na：仲裁顺序由 `FG-BUFFER` 承接 | na：满缓冲策略由 `FC-BUFFER-FULL` 承接 | na：并发事件由 `FC-CONCURRENCY` 承接 | na：依赖匹配由 `FG-DEP` 承接 | na：ack 解锁由 `FC-DEP-ACK` 承接 | planned：`S-RESET-POST-EMPTY`；gap：`S-RESET-CANCEL` 缺取消生效沿合同 | na：复位路径无额外未导出协议字段 |

## 等价类与区分性样本

| 类/组合 ID | 合法前提与历史 | 合并或拆分依据 | 正确/代表错误差异 | 计划检查位置 | 状态 |
|---|---|---|---|---|---|
| `E-BYPASS-READY` | 复位后空缓冲、无匹配、`io_out_ready=1` | 字段宽度与直通时序相同，合为一个等价类；不同字段值只用于身份区分 | 正确输出完整输入 payload；错误常为截断/错字段/未同拍有效 | `tests/test_basic_api.py::test_basic_bypass_transaction_offer_response_and_settle`、`M-BYPASS-*` | planned |
| `E-BYPASS-BP` | 空缓冲、无匹配、`io_out_ready=0` 至少一拍 | 数值域等价，背压与恢复历史不同，单独成类 | 正确为背压拍无握手、随后经缓冲一次；错误为重发、丢失或 ready 反向依赖 | `tests/test_scenario_templates.py::test_bypass_backpressure_buffer`、`M-BYPASS-BP-*` | planned |
| `E-BYPASS-BLOCKED` | 已有就绪缓冲项，新无依赖请求同拍到达 | 与空缓冲直通前态不同，不能合并 | 正确当拍输出旧就绪项并把新请求入缓冲；错误为抢占直通或重复 | `tests/test_scenario_templates.py::test_bypass_blocked_by_ready`、`M-BYPASS-BLOCKED` | planned |
| `E-BUFFER-ALLOC` | 写前 0/1/2..4/5..15 占用，背压或依赖阻止直通 | 占用区间改变 `insertIdx` 与可观察顺序，按边界分组；字段值不逐一展开 | 正确为最低空闲槽并保持完整字段；错误为 FIFO/单调指针、覆盖或串扰 | `tests/test_scenario_templates.py::test_alloc_*`、`M-ALLOC-*` | planned |
| `E-ISSUE-RR` | 1/2..4/5..15 项就绪并跨授予新增 | 轮询历史 `pendingMask/rrGrantMask` 不同，不能只按数量合并 | 正确序列符合独立轮询模型且每项一次；错误为固定最低/最高优先级或无待处理回退 | `tests/test_scenario_templates.py::test_issue_rr_drain`、`M-ISSUE-RR/COUNT/RATE/RELEASE` | planned |
| `E-ISSUE-BP-HOLD` | 高索引就绪项已呈现在 `io_out_ready=0`，同拍或背压中 ack 解锁低索引等待项 | 历史状态不同，单独成类；这是 `BUG-001-CASE-004` 的合法复验 | 正确在无握手时保持原 UID；错误为 payload 从槽 5 切到槽 0 | `tests/test_scenario_templates.py::test_issue_backpressure`、`test_issue_backpressure_ack_unlock_hold`、`M-ISSUE-BP-HOLD` | gap |
| `E-FULL` | 16 槽全 valid 且分别全等待或有就绪项 | 全等待时仍可直通；有就绪项时涉及 `open` 丢弃/同拍不复用，必须拆分 | 正确候选分别为直通或拒绝第 17 项；因合同缺失，拒绝行为只观察不判通过 | `tests/test_scenario_templates.py::test_full_*`、`M-FULL-*` | gap |
| `E-CONCURRENT` | 有就绪旧项和至少一个写前空闲槽，同拍握手并送新项 | 与串行两拍历史不同 | 正确为旧项握手、新项写入写前最低空闲槽并在后续一次发出；错误为同拍复用释放槽或当拍直通 | `tests/test_scenario_templates.py::test_conc_issue_alloc`、`M-CONC-*` | planned |
| `E-DEP-MATCH` | 同一匹配维度只改一项形成否定；正例覆盖 `0x26/0x07/0x0C`；多命中跨低/高槽边界 | 每个否定条件与多命中优先级会改变可观察等待/解锁，分别拆分 | 正确为仅全条件匹配时等待，多命中取最低索引 `reqID`；错误为忽略门控或取高索引 | `tests/test_scenario_templates.py::test_dep_match_*`、`M-DEP-MATCH-*` | planned |
| `E-DEP-ACK` | 匹配/不匹配 ack、同 waitID 多项、新写入同拍 ack | 写前 valid 与每拍一项历史不同，分别拆分 | 正确仅合法 ack 解锁最低索引写前等待项；错误为非法 ack 解锁、同拍多解锁或解锁新槽 | `tests/test_scenario_templates.py::test_dep_ack_*`、`M-DEP-ACK-*` | planned |
| `E-OUT` | 直通/缓冲两种来源，`valid×ready` 四态与常量字段 | 来源和握手状态改变可观察性，使用交叉抽样 | 正确只在 `valid&ready` 上升沿计一次并保留候选常量；错误为计数漂移、错源或常量违例 | `tests/test_scenario_templates.py::test_out_*`、`M-OUT-*` | planned |
| `E-OUT-REPLSNP` | 输入 `replSnp=0/1` 经直通与缓冲发出 | 输出字段缺失，不能与可见数据字段合并 | 无本层输出可区分，必须保持未证明 | `M-OUT-REPLSNP-BLIND` | gap |
| `E-RESET` | 在途就绪/等待项、断言期间组合输入、释放后空态 | 三个历史阶段的相位和期望不同，分别拆分 | 释放后空态可计划核对；取消与断言期门控缺独立依据，不能判通过 | `tests/test_scenario_templates.py::test_reset_*`、`M-RESET-*` | gap |

## 独立 oracle、来源与身份/粒度映射

| oracle ID | 来源、版本与适用范围 | 身份与粒度映射 | 代表性错误算法及区分点 | 当前实现/复核位置 |
|---|---|---|---|---|
| `O-HIST` | 当前输入历史 `io_in_*` 与设计规格 `FC-BYPASS/FC-OUT-HANDSHAKE`；`inferred` | 每个 offered 请求分配输入侧 UID；逐字段保存 `set/bank/tag/replSnp/snpVec_0/txnID/chiOpcode/retToSrc`；输出按 7 个可见数据字段逐项比较 | 错误：返回固定值、截断高比特或串用相邻请求；用全 0/全 1/中间值和字段互异样本区分 | `ut_project/env/transactions.py::Request/OutputSnapshot`；`ut_project/env/oracle.py::_record_bypass` |
| `O-BUF-RR` | 独立 16 槽缓冲与 FastArbiter 候选轮询模型 `ReferenceModel`；来源为当前设计规格 `FC-BUFFER-ALLOC/ISSUE/FULL/CONCURRENCY`，`inferred/open` | 语义身份是 UID 与完整请求字段；槽号仅为模型内部资源坐标，不当作架构身份；一个 `process_cycle` 对应一个写前状态到上升沿提交 | 错误：FIFO、固定最高/最低优先级、无 `pendingMask`、同拍复用、丢项或重复；用释放后再分配、跨授予新增及 slot 14/15 边界区分 | `ut_project/env/oracle.py::ReferenceModel`；`tests/test_model_selftest.py::test_model_rr_*`、`test_model_backpressure_*`、`test_model_full_*` |
| `O-DEP` | 独立匹配/解锁状态模型，依据 `FC-DEP-MATCH/ACK`，`inferred` | 匹配键固定为 `{replSnp, valid, tag, set, opcode, w_compack}`；`waitID` 为最低索引命中表项的 12 位 `reqID`；等待者按槽索引排序，但对外只以 UID/时机观察 | 错误：忽略 `replSnp`、`valid`、tag/set、opcode 集合或 `w_compack`，取最高索引 reqID，非法 ack 解锁或一拍多项；用逐条件否定、不同 reqID 与写前/写后 ack 区分 | `ut_project/env/oracle.py::ReferenceModel._match_indices`、`process_cycle`；`tests/test_model_selftest.py::test_model_match_*`、`test_model_ack_*` |
| `O-OUT` | 输入历史 + 独立来源选择与逐 UID 账本，`inferred`；不由 actual 生成 expected | 每拍原子采样 11 个可见输出字段；只有 `io_out_valid&io_out_ready` 计一次完成；常量字段按候选规格核对但语义未确认 | 错误：`valid` 依赖 `ready`、错源、无握手切换、重复/漏项或常量偏离；用直通/缓冲、`valid×ready` 四态、背压与恢复区分 | `ut_project/env/checker.py::compare_output_snapshot/SnoopUnitChecker.observe` |
| `O-CONC` | 写前 valid 与同拍事件模型，依据 `FC-CONCURRENCY`，`inferred` | 以同拍旧 UID 和新 UID 区分；系统先保存写前／释放快照，再提交边沿 | 错误：把新项当拍直通、同拍复用刚释放槽或覆盖旧项；用旧项亮相与新项后续亮相区分 | `ut_project/env/oracle.py::process_cycle`；`M-CONC-*` 与 `tests/test_model_selftest.py` 并发负对照 |
| `O-RESET` | 独立异步清空候选模型，依据 `FC-RESET`，状态 `inferred/open` | 复位前已接受 UID 进入 cancelled，不再允许完成；释放后空态新建 UID | 错误：只清 valid 不清仲裁、取消项仍发出或释放后重复；因取消/门控合同未确认，只记录观察 | `ut_project/env/oracle.py::ReferenceModel.reset_state`、`process_cycle`；`tests/test_model_selftest.py::test_model_reset_*` |

- 当前 `ReferenceModel`、`SnoopUnitChecker` 和功能覆盖均只读取外部输入帧、不可变输出快照与模型状态，不读取 DUT 内部寄存器；`SnoopUnitChecker` 对每个周期通过 `Scoreboard.check(expected=..., actual=...)` 严格比较完整可见输出向量，并拒绝未接受、已取消或重复 UID 的完成。
- 当前 `ReferenceModel` 已按 `baseline.json` 的 public-9b0eeb0a5 / `DefaultConfig` 来源修正适用域。由于资料模式为 `derive`，它是对当前 RTL 与规格的 `inferred` characterization，不是 `confirmed` 独立合同；旧 RTL 原件不在工作区，无法完成逐字节模型差分，不能仅凭模型与 RTL 同答宣称行为正确，也不读取 DUT actual 生成 expected。
- 身份粒度：一个 UID 等于一次 `io_in_valid=1` offer；一次 cycle 等于一个上升沿提交及上升沿前全通道采样；一次 completion 等于一个 `io_out_valid&io_out_ready` 上升沿。`{tag,set}` 是 40 位精确匹配单元；`reqID`/`waitID`、`txnID` 均为 12 位；半开窗口、超时和 `drain(16)` 仅为有界完成检查，不改变硬件周期单位。

## 覆盖与抽样策略

- 必须遵守 `COVERAGE-POLICY.json`：原生目标为 line >= 99%、branch >= 99%、toggle >= 90%，最终原始行覆盖率还须严格大于 60%；功能覆盖按 `toffee-default-goals`，每个正权重 cover group、point 和 cross 目标 100%。这些目标不得降低、删 bin、缩小 cross 或用零权诊断项偷换。
- 当前 `ut_project/coverage.py` 有 9 个对应要求的正式组：`bypass`、`buffer_alloc`、`buffer_issue`、`buffer_full`、`concurrency`、`dep_match`、`dep_ack`、`out_handshake`、`reset`。由同一不可变周期快照采样；比较与覆盖共享快照，但覆盖分类从不反向生成 expected。`buffer_full` 的满溢出诊断、`out_handshake` 的常量违例和 `reset` 的取消/复位期直通诊断当前为 `weight=0`，只保真记录 open/inferred 边界，不能替代正权重验收目标。
- 字段空间（`set` 13 位、`tag` 27 位、`txnID` 12 位等）不展开全笛卡尔积：定向覆盖全 0、全 1、中间值、相邻值和字段互异，以区分截断、错接与串扰。
- 依赖匹配采用单因素否定设计：正例覆盖 `opcode=0x26/0x07/0x0C`，否定例分别只改 `replSnp`、`respInfo.valid`、tag、set、opcode 与 `w_compack` 之一；多命中覆盖槽 2/5 与边界 14/15，以不同 `reqID` 区分最低索引选择。ack 覆盖合法、三类不匹配、同 waitID 多项以及同拍新写入。
- 缓冲与仲裁按写前规模 0、1、2..4、5..15、16 抽样；覆盖释放后再分配、`pendingMask` 跳过后来变大/变小的槽、跨授予新增、每拍一项和最后边界 14/15。满缓冲另保留全等待时直通与有就绪项时第 17 项观察。
- 背压覆盖 `ready=0→0` 持续、`0→1` 恢复、`1→0` 再进入，以及高索引项已呈现时低索引 ack 解锁的区分样本。该样本同时绑定历史 `BUG-001-CASE-004`，用于在本次新构建中合法复验，不以旧波形代替新结果。
- 复位覆盖在途就绪/等待取消、复位断言期间输入/ready 变化、释放后空态的直通与缓冲；`replSnp` 输出短板没有可采样端口，不为其伪造覆盖 bin。大空间剩余组合由后续约束随机定向抽样，并记录真实 seed、到达输入、比较与 ledger；本规格不声称字面穷举全部状态。

## 未确认项、观察缺口与残余

- `FC-BUFFER-FULL` 为 `open`：16 槽全满时静默丢弃第 17 项、同拍释放不复用及上游是否保证不发送，均缺独立合同；`M-FULL-DROP-OBS`、`M-FULL-SAMECYCLE-NOREUSE` 保持 `gap`，对应场景 `deferred`。`S-FULL-BYPASS-WHEN-FULL` 只计划核对全等待且无依赖时可直通，不据此确认丢弃策略。
- 历史 `BUG-001-CASE-004` 属于旧基线、旧构建和旧结果，根因观察是 `io_out_ready=0` 时槽 5 已呈现，合法 ack 解锁低索引槽 0 后无握手却切换 payload。当前新基线必须沿用合法 `S-ISSUE-BACKPRESSURE`（含 `test_issue_backpressure_ack_unlock_hold`）重新构建和运行；`M-ISSUE-BP-HOLD` 保持 `gap`，在新的同轮 run、精确 nodeid 和波形之前不宣称已复现或已修复。
- `FC-RESET` 为 `inferred/open`：异步取消的在途项终态、复位释放后空态之外的断言期组合路径、复位期输入/输出约束均缺独立文档；`M-RESET-CANCEL`、`M-RESET-ARB-CLEAR`、`M-RESET-BYPASS` 保持 `gap`，对应场景 `deferred`。
- `OBS-REPL`：`replSnp` 在输入侧参与匹配且内部缓存，但输出侧无字段，无法从本层证明传递；`M-OUT-REPLSNP-BLIND` 为 `gap`，`S-OUT-REPLSNP-OBS` 为 `deferred`，需消费者合同或明确上层承接。
- `OBS-FWD/OBS-DNSD/OBS-INVALID`：`fwdNID=0`、`fwdTxnID=0`、`doNotGoToSD=1` 的常量值和无效拍 payload 比较仅是当前候选规格的 characterization，功能语义/无效拍 don't-care 规则仍缺独立合同。
- `OBS-WAITID/OBS-CHOSEN/OBS-OCC`：内部 `ready/waitID/chosen/insertIdx/pendingMask/rrGrantMask` 无导出；场景仅通过输出身份、顺序、时机和 UID 账本间接核对，不能把间接一致写成直接内部断言。
- 全部 9 条 `FC-*` 在 `derive` 模式下均无 `confirmed` 行为依据；当前结构化 `planned` 仅表示后续同轮计划。任何真实 FAIL、ERROR、XFAIL、SKIP 或 UNCERTAIN 必须在后续运行中原样保留，不能用文档、模型自测或覆盖标签替代硬件结果。

```yaml
kind: verification
dut: snoop_unit
behavior_matrix:
- id: M-BYPASS-PAYLOAD
  scenario: S-BYPASS-EMPTY-READY
  checkpoint: CK-BYPASS
  outcome: 直通握手拍 set/bank/tag/snpVec_0/txnID/chiOpcode/retToSrc 与同拍 io_in_* 逐项相等
  status: planned
- id: M-BYPASS-CONST
  scenario: S-BYPASS-EMPTY-READY
  checkpoint: CK-BYPASS
  outcome: 直通握手拍候选常量字段 fwdNID=0、fwdTxnID=0、doNotGoToSD=1
  status: planned
- id: M-BYPASS-SAMECYCLE
  scenario: S-BYPASS-EMPTY-READY
  checkpoint: CK-BYPASS
  outcome: 空态无依赖时组合 io_out_valid=1，并在该上升沿恰好握手一次且不占缓冲
  status: planned
- id: M-BYPASS-NOMATCH-REPLSNP1
  scenario: S-BYPASS-NOMATCH-REPLSNP1
  checkpoint: CK-BYPASS
  outcome: replSnp=1 时 valid=0、tag/set 不等、opcode 不在集合或 w_compack=1 任一条件均不建立依赖并同拍直通
  status: planned
- id: M-BYPASS-BP-VALID
  scenario: S-BYPASS-BACKPRESSURE-BUFFER
  checkpoint: CK-BYPASS
  outcome: io_out_ready=0 时组合 io_out_valid 仍为 1 且可见 payload 等于输入请求
  status: planned
- id: M-BYPASS-BP-BUFFERED-ONCE
  scenario: S-BYPASS-BACKPRESSURE-BUFFER
  checkpoint: CK-BYPASS
  outcome: 直通背压拍不握手并写入最低空闲槽，恢复后经仲裁恰好发出一次且字段保持
  status: planned
- id: M-BYPASS-BLOCKED
  scenario: S-BYPASS-BLOCKED-BY-READY
  checkpoint: CK-BYPASS
  outcome: 存在就绪缓冲项时当拍输出旧项而非新请求；新无依赖请求被入缓冲并在后续恰好发出一次
  status: planned
- id: M-ALLOC-FIELDS
  scenario: S-ALLOC-FIELD-HOLD
  checkpoint: CK-BUFFER-ALLOC
  outcome: 全 0、全 1 与互异中间字段写入后逐项保真，无字段截断或串扰
  status: planned
- id: M-ALLOC-NO-DUP-LOSS
  scenario: S-ALLOC-FIELD-HOLD
  checkpoint: CK-BUFFER-ALLOC
  outcome: 全部已接受缓冲请求恰好发出一次，无丢失、重复或额外输出
  status: planned
- id: M-ALLOC-LOWEST-SLOT
  scenario: S-ALLOC-LOWEST-SLOT
  checkpoint: CK-BUFFER-ALLOC
  outcome: 释放低索引槽后再次分配遵循写前最低空闲槽，不由单调指针或 FIFO 替代
  status: planned
- id: M-ALLOC-DEP-WAIT
  scenario: S-ALLOC-DEP-WAITING
  checkpoint: CK-BUFFER-ALLOC
  outcome: 依赖匹配请求入缓冲后保持等待，无匹配 ack 的窗口内不从 io_out 发出
  status: planned
- id: M-ALLOC-DEP-AFTER-ACK
  scenario: S-ALLOC-DEP-WAITING
  checkpoint: CK-BUFFER-ALLOC
  outcome: 匹配 ack 解锁等待项后恰好发出一次且可见字段保持
  status: planned
- id: M-ISSUE-RR-ORDER
  scenario: S-ISSUE-RR-DRAIN
  checkpoint: CK-BUFFER-ISSUE
  outcome: 就绪项输出身份序列与独立 pendingMask/rrGrantMask 轮询模型一致
  status: planned
- id: M-ISSUE-COUNT-ONCE
  scenario: S-ISSUE-RR-DRAIN
  checkpoint: CK-BUFFER-ISSUE
  outcome: 每个已接受就绪项恰好完成一次，无丢失、重复或额外 UID
  status: planned
- id: M-ISSUE-RATE
  scenario: S-ISSUE-RR-DRAIN
  checkpoint: CK-BUFFER-ISSUE
  outcome: 每拍最多发出一个缓冲项，连续排空逐拍推进
  status: planned
- id: M-ISSUE-RELEASE
  scenario: S-ISSUE-RR-DRAIN
  checkpoint: CK-BUFFER-ISSUE
  outcome: 握手后仅释放被选槽，该项以后不再出现
  status: planned
- id: M-ISSUE-BP-HOLD
  scenario: S-ISSUE-BACKPRESSURE
  checkpoint: CK-BUFFER-ISSUE
  outcome: io_out_ready=0 多拍期间已呈现 UID 与全部可见 payload 水平保持，包括低索引 ack 解锁时
  status: gap
  reason: FC-BUFFER-ISSUE 仅 inferred 且旧基线 BUG-001-CASE-004 记录无握手从槽 5 切到槽 0；本基线尚未产生新 run，须用合法 S-ISSUE-BACKPRESSURE 重建、执行并以新波形独立复验
- id: M-ISSUE-BP-RESUME
  scenario: S-ISSUE-BACKPRESSURE
  checkpoint: CK-BUFFER-ISSUE
  outcome: 背压恢复后的上升沿握手当前保持项一次，再按轮询模型推进
  status: planned
- id: M-FULL-DROP-OBS
  scenario: S-FULL-DROP-17TH
  checkpoint: CK-BUFFER-FULL
  outcome: 16 槽全满有就绪项时第 17 个请求未被接受且不覆盖或发出
  status: gap
  reason: FC-BUFFER-FULL 为 open：静默丢弃是否为设计意图、上游是否保证不发送均缺独立合同
- id: M-FULL-SAMECYCLE-NOREUSE
  scenario: S-FULL-SAMECYCLE-RELEASE
  checkpoint: CK-BUFFER-FULL
  outcome: 满缓冲同拍仲裁释放时第 17 项仍被拒绝，释放槽下一拍才可用
  status: gap
  reason: FC-BUFFER-FULL 为 open：写前 valid 导致同拍不复用是否为预期行为缺独立合同
- id: M-FULL-BYPASS-NOREADY
  scenario: S-FULL-BYPASS-WHEN-FULL
  checkpoint: CK-BUFFER-FULL
  outcome: 16 槽全为等待项且无依赖命中时，第 17 个请求同拍直通并握手一次
  status: planned
- id: M-CONC-ISSUE-OLD
  scenario: S-CONC-ISSUE-ALLOC
  checkpoint: CK-CONCURRENCY
  outcome: 同拍 io_out 发出旧就绪项并握手一次，身份/字段正确且不重复
  status: planned
- id: M-CONC-NEW-BUFFERED
  scenario: S-CONC-ISSUE-ALLOC
  checkpoint: CK-CONCURRENCY
  outcome: 同拍新请求不经直通而被写入缓冲，并在后续恰好发出一次
  status: planned
- id: M-CONC-NO-REUSE
  scenario: S-CONC-ISSUE-ALLOC
  checkpoint: CK-CONCURRENCY
  outcome: 新项写入写前最低空闲槽，同拍握手释放槽不被复用
  status: planned
- id: M-DEP-MATCH-NOBYPASS
  scenario: S-DEP-MATCH-POS
  checkpoint: CK-DEP-MATCH
  outcome: 完整匹配成立时 canFlow=0，匹配请求当拍不直通
  status: planned
- id: M-DEP-MATCH-HOLD
  scenario: S-DEP-MATCH-POS
  checkpoint: CK-DEP-MATCH
  outcome: 匹配项写入为等待态，无 ack 窗口内不从 io_out 发出
  status: planned
- id: M-DEP-MATCH-ACK-UNLOCK
  scenario: S-DEP-MATCH-POS
  checkpoint: CK-DEP-MATCH
  outcome: 匹配 ack 后等待项解锁并恰好发出一次且字段保持
  status: planned
- id: M-DEP-MATCH-NEG-REPLSNP
  scenario: S-DEP-MATCH-NEG
  checkpoint: CK-DEP-MATCH
  outcome: replSnp=0 时即使 respInfo 其余字段匹配也不建立依赖并可同拍直通
  status: planned
- id: M-DEP-MATCH-NEG-VALID
  scenario: S-DEP-MATCH-NEG
  checkpoint: CK-DEP-MATCH
  outcome: respInfo valid=0 不构成依赖匹配
  status: planned
- id: M-DEP-MATCH-NEG-TAGSET
  scenario: S-DEP-MATCH-NEG
  checkpoint: CK-DEP-MATCH
  outcome: 仅 tag 或 set 不等均不构成依赖匹配
  status: planned
- id: M-DEP-MATCH-NEG-OPCODE
  scenario: S-DEP-MATCH-NEG
  checkpoint: CK-DEP-MATCH
  outcome: respInfo opcode 不在 {0x26,0x07,0x0C} 时不构成依赖匹配
  status: planned
- id: M-DEP-MATCH-NEG-WCOMPACK
  scenario: S-DEP-MATCH-NEG
  checkpoint: CK-DEP-MATCH
  outcome: respInfo w_compack=1 不构成依赖匹配
  status: planned
- id: M-DEP-MATCH-LOWEST-REQID
  scenario: S-DEP-MATCH-MULTI
  checkpoint: CK-DEP-MATCH
  outcome: 多槽命中时 waitID 取最低索引匹配槽 reqID；较高索引 reqID ack 不解锁
  status: planned
- id: M-DEP-ACK-MATCH-UNLOCK
  scenario: S-DEP-ACK-MATCH
  checkpoint: CK-DEP-ACK
  outcome: valid ack 且 opcode=0x02、txnID=waitID 时解锁等待项，从下一拍起恰好发出一次
  status: planned
- id: M-DEP-ACK-OPCODE
  scenario: S-DEP-ACK-NEG
  checkpoint: CK-DEP-ACK
  outcome: ack opcode 非 0x02 时不解除等待
  status: planned
- id: M-DEP-ACK-TXNID
  scenario: S-DEP-ACK-NEG
  checkpoint: CK-DEP-ACK
  outcome: ack txnID 不等于 waitID 时不解除等待
  status: planned
- id: M-DEP-ACK-VALID
  scenario: S-DEP-ACK-NEG
  checkpoint: CK-DEP-ACK
  outcome: io_ack_valid=0 时不解除等待
  status: planned
- id: M-DEP-ACK-ONE-PER-CYCLE
  scenario: S-DEP-ACK-MULTI
  checkpoint: CK-DEP-ACK
  outcome: 同 waitID 多个等待项每拍只解锁最低索引一项
  status: planned
- id: M-DEP-ACK-NEWWRITE
  scenario: S-DEP-ACK-SAMECYCLE-WRITE
  checkpoint: CK-DEP-ACK
  outcome: 同拍新写入的等待槽不受写前等待集合 ack 解锁，需后续 ack
  status: planned
- id: M-OUT-VALID-INDEP-READY
  scenario: S-OUT-HANDSHAKE
  checkpoint: CK-OUT-HANDSHAKE
  outcome: io_out_valid 不依赖 io_out_ready，候选背压期间 valid 与可见 payload 保持
  status: planned
- id: M-OUT-HANDSHAKE-COUNT
  scenario: S-OUT-HANDSHAKE
  checkpoint: CK-OUT-HANDSHAKE
  outcome: 仅在上升沿 io_out_valid&io_out_ready 计一次完成，计数等于发出 UID 数
  status: planned
- id: M-OUT-SOURCE-SELECT
  scenario: S-OUT-HANDSHAKE
  checkpoint: CK-OUT-HANDSHAKE
  outcome: 直通握手取 io_in 字段，缓冲握手取被选槽字段，无错源
  status: planned
- id: M-OUT-CONST-FWD
  scenario: S-OUT-CONST-FIELDS
  checkpoint: CK-OUT-HANDSHAKE
  outcome: 直通与缓冲握手拍候选常量 fwdNID=0、fwdTxnID=0
  status: planned
- id: M-OUT-CONST-DNSD
  scenario: S-OUT-CONST-FIELDS
  checkpoint: CK-OUT-HANDSHAKE
  outcome: 直通与有效缓冲握手拍候选常量 doNotGoToSD=1
  status: planned
- id: M-OUT-REPLSNP-BLIND
  scenario: S-OUT-REPLSNP-OBS
  checkpoint: CK-OUT-HANDSHAKE
  outcome: 验证 replSnp 端到端传递的输出观察
  status: gap
  reason: OBS-REPL：顶层无 io_out_bits_replSnp，缺消费者合同；当前本层无可观察路径
- id: M-RESET-CANCEL
  scenario: S-RESET-CANCEL
  checkpoint: CK-RESET
  outcome: 异步复位取消在途就绪/等待项，复位后无残留发出
  status: gap
  reason: FC-RESET 仅 inferred/open：取消终态与生效沿缺独立文档
- id: M-RESET-ARB-CLEAR
  scenario: S-RESET-CANCEL
  checkpoint: CK-RESET
  outcome: 仲裁 pendingMask/rrGrantMask 复位清空并从初态重新选择
  status: gap
  reason: FC-RESET 仅 inferred/open：仲裁状态复位后的初始条件只能间接观察且缺独立依据
- id: M-RESET-BYPASS
  scenario: S-RESET-BYPASS-DURING
  checkpoint: CK-RESET
  outcome: 复位断言期间 io_out_valid/payload 随无依赖 io_in 组合变化的候选行为
  status: gap
  reason: FC-RESET 仅 inferred/open：复位期是否门控直通或约束输入缺独立合同
- id: M-RESET-POST-EMPTY
  scenario: S-RESET-POST-EMPTY
  checkpoint: CK-RESET
  outcome: 复位释放后按空态完成一次直通和一次背压入缓冲后发出
  status: planned
scenarios:
- id: S-BYPASS-EMPTY-READY
  requirement: FC-BYPASS
  stimulus: 生产者：上游 snoop 请求源；端口：io_in_valid=1、io_in_bits_* 送一组可区分的 set/bank/tag/replSnp=0/snpVec_0/txnID/chiOpcode/retToSrc，16
    个 io_respInfo 均 valid=0 且 io_ack_valid=0；前态：复位后缓冲为空、仲裁无就绪项；接收端：下游 io_out_ready=1。驱动在下降沿后稳定全部输入，在下一个 clock 上升沿前采组合输出，并由该上升沿提交握手。
  expected: 接收端在上升沿看到 io_out_valid=1 且 io_out_valid&io_out_ready 恰好握手一次；io_out_bits_set/bank/tag/snpVec_0/txnID/chiOpcode/retToSrc
    与输入逐项相同，候选常量 fwdNID=0、fwdTxnID=0、doNotGoToSD=1。禁止副作用：不得写缓冲、覆盖任何槽、生成额外握手或在后续窗口重复该 UID。
  oracle: O-HIST/O-OUT：输入侧 UID 与完整 io_in_* 快照逐字段比较，时序来自 inferred FC-BYPASS/FC-OUT-HANDSHAKE，不读取 DUT 内部或 actual 反推 expected。
  completion: 先在上沿前采集组合输出，再于上沿核对恰好一次握手；随后连续至少 16 个 io_out_ready=1 空闲拍的 UID 账本确认无重复或残余输出。
  status: active
- id: S-BYPASS-NOMATCH-REPLSNP1
  requirement: FC-BYPASS
  stimulus: 生产者：上游 snoop 请求源；端口：缓冲空态下 io_in_valid=1、io_in_bits_replSnp=1，逐次仅令唯一 respInfo 槽满足一种否定条件：valid=0、tag 不等、set 不等、opcode∉{0x26,0x07,0x0C}、w_compack=1，其余槽
    invalid；前态：复位后空缓冲；接收端：io_out_ready=1。各样本在独立下降沿后驱动并在下一上升沿生效。
  expected: 每个否定样本均不建立依赖，io_out_valid=1 同拍直通并只握手一次；7 个可见数据字段等于该次输入，候选常量 fwdNID=fwdTxnID=0、doNotGoToSD=1。禁止副作用：不得因 replSnp=1
    误入等待态、不得占用缓冲、不得要求 ack 或重复发出。
  oracle: O-DEP/O-HIST：输入 UID、请求字段与逐项否定表逐拍独立判定；正确算法为任一匹配条件不成立即无依赖，错误算法为只检查 tag/set 或忽略 replSnp/opcode/w_compack。
  completion: 每个单因素否定样本各核对一次同拍握手和零等待 UID；各样本后有界空闲窗确认无残余输出和 outstanding。
  status: active
- id: S-BYPASS-BACKPRESSURE-BUFFER
  requirement: FC-BYPASS
  stimulus: 生产者：上游 snoop 请求源；端口：空态下 io_in_valid=1 且无依赖匹配，io_out_bits 可区分；前态：复位后缓冲为空；接收端：先令 io_out_ready=0 至少一拍，在该上升沿请求被压入缓冲，随后恢复
    io_out_ready=1。初拍在上升沿前采样组合路径，后续在各自上沿提交写入和握手。
  expected: io_out_ready=0 的请求拍组合 io_out_valid 仍为 1 且可见数据字段等于输入；该上升沿不握手而写入最低空闲槽，不直通完成。恢复后经仲裁仅握手一次、字段保持且候选常量为 0/0/1。禁止副作用：不得因
    ready=0 改写输入或丢失请求，不得在背压拍计握手，不得恢复后重复。
  oracle: O-HIST/O-BUF-RR/O-OUT：输入 UID 与独立缓冲模型预测写入及后续一次发出，并结合 valid 不依赖 ready 的候选输出规则；不读 DUT 槽或仲裁内部。
  completion: 核对背压拍 valid/payload 与零握手，恢复后核对一次且仅一次完成；排空后至少 16 拍无额外 UID，finish 中 accepted=completed=1、outstanding=0。
  status: active
- id: S-BYPASS-BLOCKED-BY-READY
  requirement: FC-BYPASS
  stimulus: 生产者：上游 snoop 请求源先在空态背压写入一个旧就绪项，再在下一拍同送一个新 io_in_valid=1 无依赖请求；端口：旧项已占用缓冲使仲裁存在 ready 输出，io_out_ready=1；前态：至少一个
    valid&ready 槽；接收端在下一上升沿同时观察旧项握手与新项写缓冲。
  expected: 当拍 canFlow=0，io_out 必须呈现并握手旧 UID 而非新请求；新 UID 同拍仅入最低空闲槽，后续经仲裁恰好发出一次，7 个可见数据字段各自保真。禁止副作用：新请求不得绕过就绪项直通，不得覆盖旧项或重复任一
    UID。
  oracle: O-BUF-RR/O-HIST/O-CONC：独立模型按写前就绪集合确认 blocked_by_ready，并分别跟踪旧、新 UID 的发出顺序和次数。
  completion: 同拍确认旧 UID 握手且新 UID 不在当拍输出；后续确认新 UID 一次完成，全部结清后至少 16 个空闲拍无额外输出。
  status: active
- id: S-ALLOC-FIELD-HOLD
  requirement: FC-BUFFER-ALLOC
  stimulus: 生产者：上游 snoop 请求源在 io_out_ready=0 下连续 4 个上升沿驱动 io_in_valid=1、无依赖匹配的 4 个不同 io_in_bits_* 请求；前态：复位后空缓冲、写前至少 4 个空闲槽；端口与接收端：每拍完整字段写入，随后将
    io_out_ready=1 连续排空。样本覆盖全 0、全 1 与中间值，不把字段笛卡尔积展开。
  expected: 4 个请求均写入最低空闲槽且各自字段保持；排空时 4 个 UID 各握手一次，set/bank/tag/snpVec_0/txnID/chiOpcode/retToSrc 与对应输入逐项相同、互不串扰，握手拍候选常量为
    0/0/1。禁止副作用：不得丢弃、重复、覆盖相邻槽或输出未 offered 的 UID。
  oracle: O-HIST/O-BUF-RR/O-OUT：输入侧逐 UID 保存完整 payload，独立缓冲/轮询模型给出期望完成集合；允许顺序按独立仲裁模型核对，不把 DUT actual 当 golden。
  completion: 4 个 UID 全部 accepted 且 completed，逐项与 ledger 对账；随后至少 16 个空闲拍无第 5 次或重复握手，outstanding=0。
  status: active
- id: S-ALLOC-LOWEST-SLOT
  requirement: FC-BUFFER-ALLOC
  stimulus: 生产者：上游 snoop 请求源先在 io_out_ready=0 下写入若干就绪项占低索引槽，随后在 io_out_ready=1 释放一个槽，再于下一拍以 io_out_ready=0 写新请求；前态：写前存在低索引空洞，历史包含释放后再分配；端口：io_in_valid=1、无依赖、独立可区分
    UID；后续由接收端排空。
  expected: 新请求分配写前最低索引空闲槽；输出顺序和身份与独立槽/轮询模型一致，新 UID 最终握手一次且字段保持。禁止副作用：不得使用单调递增指针跳过低空洞、不得同拍复用刚释放槽、不得覆盖仍占用槽或重发旧项。
  oracle: O-BUF-RR/O-HIST：独立 16 槽模型维护写前 valid、最低空闲槽与轮询历史，仅通过输出 UID 顺序和每 UID 次数间接核对槽分配。
  completion: 覆盖释放最低槽与非最低槽两类历史，新 UID 与所有旧 UID 逐项结清；随后至少 16 个空闲拍无额外输出。
  status: active
- id: S-ALLOC-DEP-WAITING
  requirement: FC-BUFFER-ALLOC
  stimulus: 生产者：上游 snoop 请求源在有空闲槽时驱动 io_in_valid=1，io_in_bits_replSnp=1 且一个 io_respInfo 槽 valid/tag/set/opcode={0x26,0x07,0x0C}/w_compack=0
    全匹配；前态：复位空缓冲，直通因依赖命中被阻止；接收端：io_out_ready=1，先保持无 ack 窗口，再驱动合法 io_ack_* 于后续上升沿解锁。
  expected: 请求在写入上升沿入最低空闲槽并保存等待 UID，无 ack 窗口 io_out_valid=0；合法 ack 后的下一拍起，经仲裁仅握手一次且 7 个可见数据字段保持、候选常量为 0/0/1。禁止副作用：等待项不得提前发出，ack
    不得同时解锁其他 UID，不得丢失或重复。
  oracle: O-DEP/O-BUF-RR/O-HIST：独立匹配模型由输入表项确定依赖和 waitID，再由独立等待集合模型在匹配 ack 后解锁该 UID。
  completion: 无 ack 窗口至少 16 拍确认无输出；ack 后确认恰好一次完成，全部账本结清且后续 16 拍空闲无额外输出。
  status: active
- id: S-ISSUE-RR-DRAIN
  requirement: FC-BUFFER-ISSUE
  stimulus: 生产者：上游请求源在 io_out_ready=0 下写入 5 个可区分无依赖就绪项；前态：空到多项占用；接收端：将 io_out_ready=1 连续排空 5 项，再构造 2 项已缓冲时新增 1 项以观察跨授予 pendingMask/rrGrantMask
    历史。每个状态变化只在上升沿提交。
  expected: 每个 UID 恰好发出一次、每拍最多一项；输出 UID 序列与独立轮询模型一致（优先取当前 rrGrantMask&pendingMask 的最低有效置位，否则回退最低索引 valid）。禁止副作用：不得按固定最高/最低优先级重排、不得丢项、重复、同拍释放多项或在
    pendingMask 仍覆盖时错误选择后来就绪的低槽。
  oracle: O-BUF-RR/O-OUT：独立模型显式保存 pendingMask/rrGrantMask、就绪集合与 UID，按每拍写前状态预测下一项；模型自测含最高索引、always-lowest 与历史掩码负对照。
  completion: 全部都已接受 UID 逐项完成且顺序与独立模型一致，accepted=completed、无重复；随后至少 16 个空闲拍确认无额外输出。
  status: active
- id: S-ISSUE-BACKPRESSURE
  requirement: FC-BUFFER-ISSUE
  stimulus: 生产者：上游请求源先经 io_out_ready=0 写入多个无依赖就绪项，再构造历史反例：先写入 5 个依赖等待项（槽 0..4）、写入槽 5 就绪项并在 io_out_ready=0 下呈现，随后同拍保持 io_out_ready=0
    并驱动合法 ack 解锁槽 0。另一子场景在两项就绪后多拍拉低 ready、恢复一次、再进入背压。所有端口变化在下降沿后稳定，握手只在 clock 上升沿生效。
  expected: io_out_ready=0 期间 io_out_valid 保持 1，且从首拍到持续拍再到 ack 解锁后的无握手拍，输出 UID 与全部可见 payload 都保持原呈现项；ack 只改变内部等待状态，不得抢占。恢复
    ready=1 的上升沿只握手当前项一次，随后才按独立轮询推进。禁止副作用：无握手不得切换 payload，不得提前发出低索引新解锁项，不得丢项或重复。
  oracle: O-OUT/O-BUF-RR/O-DEP：独立模型锁定 stalled UID 并逐拍比较全可见输出；历史 BUG-001-CASE-004 仅作为旧基线反例，当前基线必须由新 run 的完整比较器独立给出结果。
  completion: 计划核对正常背压恢复和历史 ack 解锁反例；当前基线须合法执行 tests/test_scenario_templates.py::test_issue_backpressure 与 test_issue_backpressure_ack_unlock_hold。若新
    RTL 仍无握手切换，保留首个 Scoreboard 失配、FAIL 与 BUG 对应；不得弱化水平保持断言。
  status: active
- id: S-FULL-DROP-17TH
  requirement: FC-BUFFER-FULL
  stimulus: 生产者：上游请求源在 io_out_ready=0 下用 16 个可区分无依赖请求填满 16 槽（写前 valid 逐拍增加），再于下一上升沿以 io_in_valid=1 送第 17 个请求；前态：16 槽全 valid
    且存在就绪项；接收端保持 ready=0 后恢复 ready=1 排空。
  expected: 候选 open 行为：写前全满使 alloc=0，第 17 项既不直通也不入缓冲；无输入 ready 或错误端口可报告丢弃。禁止副作用：不得覆盖任一现有槽，不得把第 17 项计作接受或发出，不得重复前 16 项。由于合同未确认，本项只记录观察，不判行为通过。
  oracle: O-BUF-RR/O-HIST：独立占用模型记录写前 16 槽有效和第 17 UID unaccepted；丢弃是否为本配置意图缺独立依据。
  completion: 排空前 16 UID 并在至少 16 个后续空闲拍确认第 17 UID 从未出现；账本记录 offered=17、accepted=completed=16、unaccepted=1、outstanding=0，但保留
    UNCERTAIN/open。
  status: deferred
  reason: FC-BUFFER-FULL 为 open：满缓冲静默丢弃及上游是否保证不发送缺独立合同；合同确认后补最终判据。
- id: S-FULL-SAMECYCLE-RELEASE
  requirement: FC-BUFFER-FULL
  stimulus: 生产者：上游请求源先以 io_out_ready=0 填满 16 个就绪项；前态：写前 16 槽全 valid；接收端在下一上升沿同时令 io_out_ready=1 发出当前项并以 io_in_valid=1 送第 17
    个无依赖请求；之后下一拍再送一个后续请求并排空。
  expected: 候选 open 行为：本拍旧项握手并释放一个槽，但 alloc 按写前 valid 为 0，第 17 项不被接受或直通；释放槽下一拍才可用，后续新请求可进入该槽。禁止副作用：不得同拍复用释放槽、覆盖旧项、把第 17 项计为完成或重复旧项。合同未确认前只保留观察。
  oracle: O-CONC/O-BUF-RR/O-HIST：独立模型以写前 valid 计算 alloc/insertIdx，分别跟踪第 17 UID unaccepted 与下一拍 follow-up UID。
  completion: 核对本拍旧项一次握手、第 17 UID 全程未出现、下一拍 follow-up 可接受并最终发出；排空后 16 个空闲拍无额外输出，并保留 UNCERTAIN/open。
  status: deferred
  reason: FC-BUFFER-FULL 为 open：满缓冲同拍释放不复用是否预期缺独立合同；需负责人确认后再决定 PASS/FAIL。
- id: S-FULL-BYPASS-WHEN-FULL
  requirement: FC-BUFFER-FULL
  stimulus: 生产者：上游请求源先以 replSnp=1 和匹配 respInfo 写满 16 个等待项，前态：16 槽全 valid、全部 ready=0 且仲裁无就绪输出；随后在下一上升沿送第 17 个 io_in_valid=1、replSnp=0
    无依赖请求，接收端令 io_out_ready=1。
  expected: 由于仲裁无就绪项且新请求无依赖，canFlow=1：第 17 个 UID 同拍组合出现在 io_out 且上升沿恰好握手一次，7 个可见字段等于输入、候选常量为 0/0/1；16 个等待项状态不被改变。禁止副作用：不得覆盖等待槽、不得把第
    17 项写入满缓冲、不得无 ack 发出等待项。
  oracle: O-HIST/O-DEP/O-BUF-RR：独立状态模型确认 16 个 waiting UID、可直通路径与第 17 UID 的独立完成；该期望不依赖满缓冲丢弃策略。
  completion: 核对第 17 UID 同拍一次完成；随后至少 16 个 io_out_ready=1 空闲拍无等待项泄漏或重复。记录 16 个等待 UID 仍 outstanding，不能误报全部结清或硬件通过。
  status: active
- id: S-CONC-ISSUE-ALLOC
  requirement: FC-CONCURRENCY
  stimulus: 生产者：上游请求源先以 io_out_ready=0 写入 1 个可区分就绪旧项；前态：旧项 valid&ready 且至少存在 1 个写前空闲槽；接收端在下一上升沿令 io_out_ready=1，同时 upstream
    以 io_in_valid=1 送无依赖的新 UID；随后恢复 ready 并排空。
  expected: 同拍 io_out 必须握手旧 UID 一次，新 UID 不被直通而写入写前最低空闲槽；新 UID 在后续经仲裁恰好发出一次且字段保持。禁止副作用：不得把同拍释放槽用于新项、不得覆盖旧项、不得同拍输出两个 UID 或重复新项。
  oracle: O-CONC/O-BUF-RR/O-HIST：独立模型先保存写前状态，再并发更新旧项完成与新项分配，以两个不同 UID 区分同拍/后续。
  completion: 同拍确认旧 UID 完成且新 UID 未输出；后续确认新 UID 一次完成，二者 ledger 均 completed、outstanding=0，随后 16 个空闲拍无额外输出。
  status: active
- id: S-DEP-MATCH-POS
  requirement: FC-DEP-MATCH
  stimulus: 生产者：上游请求源在空缓冲下驱动 io_in_valid=1、io_in_bits_replSnp=1，并让一个 respInfo 槽 valid=1、tag/set 与请求相等、w_compack=0，合法 opcode
    分别定向取 0x26、0x07、0x0C；前态：无其它缓冲项；接收端先不送 ack，再于后续上升沿送匹配 ack。
  expected: 每个合法 opcode 均构成依赖：请求拍 io_out_valid=0，不能直通；写入后保持等待，无 ack 窗口内不出现；匹配 ack 后的下一拍起恰好发出一次，可见数据字段保持且候选常量为 0/0/1。禁止副作用：不得绕过
    ack 提前发出、丢失字段、重复或误写其它槽。
  oracle: O-DEP/O-HIST：独立匹配模型枚举三种合法 opcode 与单一命中，以输入 UID 和 waitID 跟踪等待/完成。
  completion: 三种 opcode 分别确认匹配拍 no-bypass、无 ack 窗口无输出、ack 后一次完成；每项最终 outstanding=0 且 16 个空闲拍无残余。
  status: active
- id: S-DEP-MATCH-NEG
  requirement: FC-DEP-MATCH
  stimulus: 生产者：上游请求源逐次只在唯一 respInfo 槽改变一个条件：replSnp=0（其余匹配）、valid=0、tag 不等、set 不等、opcode 不在 {0x26,0x07,0x0C}、w_compack=1；前态：复位后空缓冲；端口：io_in_valid=1、io_out_ready=1；每次否定样本在独立上升沿送出。
  expected: 每种非匹配样本均不建立依赖，同拍 io_out_valid=1 并握手一次，可见数据字段与输入一致、候选常量为 0/0/1，无需 ack。禁止副作用：不得等待、占用缓冲、延迟到后续拍或产生第二个完成。
  oracle: O-DEP/O-HIST/O-OUT：独立布尔匹配模型对每例仅否定一个条件，错误算法如只比较 tag/set 或忽略 replSnp/opcode/w_compack 会在对应样本上产生不同等待/输出。
  completion: 每例核对一次同拍直通握手且无等待 UID；每例或整批后至少 16 个空闲拍确认无残余、无重复。
  status: active
- id: S-DEP-MATCH-MULTI
  requirement: FC-DEP-MATCH
  stimulus: 生产者：上游请求源在空缓冲下发送 io_in_valid=1、replSnp=1 的请求，并同时配置多个匹配 respInfo 槽；覆盖普通槽 2/5 与边界槽 14/15，各命中槽的 reqID 互不相同；前态：无其它缓冲项；接收端先后发送较高索引
    reqID 与最低索引 reqID 的合法 ack，均在上升沿生效。
  expected: 多槽命中时 waitID 为最低索引匹配槽 reqID：高索引 reqID ack 不得解除等待，窗口内无输出；最低索引 reqID ack 后该项恰好发出一次、字段保持。禁止副作用：不得取高索引 reqID、不得因错误
    ack 解锁、不得一拍解锁多个或输出多个 UID。
  oracle: O-DEP/O-HIST：独立模型按匹配索引升序选择 reqID，分别跟踪错误与正确 ack 对 write-before valid 等待集合的影响。
  completion: 每个边界用例均确认错误 ack 窗口无输出、正确 ack 后一次完成；随后至少 16 个空闲拍无额外输出且 outstanding=0。
  status: active
- id: S-DEP-ACK-MATCH
  requirement: FC-DEP-ACK
  stimulus: 生产者：上游请求源已写入一个依赖匹配等待 UID，respInfo 命中产生已知 waitID=W；前态：该槽 valid=1、ready=0；接收端在后续上升沿驱动 io_ack_valid=1、io_ack_bits_opcode=0x02、io_ack_bits_txnID=W，并令
    io_out_ready=1。
  expected: ack 上升沿只将等待项置为可发出，从下一采样拍起经仲裁恰好握手一次；7 个可见数据字段保持，候选常量为 0/0/1。ack 同拍不得把尚未就绪项当作已输出完成。禁止副作用：不得重复解锁、丢失 UID、输出他项或改变 payload。
  oracle: O-DEP/O-OUT/O-HIST：独立解锁模型以 W 和写前等待集合匹配，以输入 UID 跟踪下一拍完成。
  completion: 确认 ack 后恰好一次完成且 accepted=completed、无重复；随后至少 16 个空闲拍无额外输出。
  status: active
- id: S-DEP-ACK-NEG
  requirement: FC-DEP-ACK
  stimulus: 生产者：上游请求源已写入 waitID=W 的单个等待项；前态：等待槽 valid=1、ready=0；接收端分别在独立样本的上升沿驱动三类非法 ack：opcode=0x01 且 txnID=W、opcode=0x02
    且 txnID≠W、io_ack_valid=0 且其余匹配，另可附加不匹配表项的 ack 对照。
  expected: 三类非法 ack 均不解除等待，有界窗口内 io_out_valid=0 且无握手；等待项在错误 ack 后仍存活。禁止副作用：不得误解锁、丢项、把非法 ack 计作完成或让下一项替代输出。
  oracle: O-DEP/O-HIST：独立条件模型要求 valid=1、opcode=0x02、txnID=waitID 三者同时成立；每种单因素错误在对应样本上应阻止解锁。
  completion: 每类非法 ack 后观察至少 16 个 io_out_ready=1 窗口仍无输出；随后送一次合法 ack，确认原 UID 恰好完成一次，证明等待项未被破坏且 outstanding=0。
  status: active
- id: S-DEP-ACK-MULTI
  requirement: FC-DEP-ACK
  stimulus: 生产者：上游请求源写入两个具有相同 waitID=W 的等待项；前态：普通低槽用例以及由 14 个不同 waitID 等待项占位后的槽 14/15 边界用例；接收端在同一次 ack 上升沿驱动合法 ack，之后再次驱动同名合法
    ack，io_out_ready=1。
  expected: 第一次 ack 仅解锁写前等待集合中最低索引一项，输出窗口只出现该 UID；另一项继续等待；第二次 ack 才解锁剩余项。每拍最多解锁和发出一项。禁止副作用：不得同拍解锁两项、按高索引优先、丢项或重复第一项。
  oracle: O-DEP/O-BUF-RR/O-HIST：独立模型按写前 valid 索引排序并每拍只选最低匹配等待者，分别核对普通槽与 14/15 边界。
  completion: 每次 ack 后分别确认仅预期一个 UID 完成且顺序正确；两次后所有等待项结清，随后 16 个空闲拍无额外输出。
  status: active
- id: S-DEP-ACK-SAMECYCLE-WRITE
  requirement: FC-DEP-ACK
  stimulus: 生产者：上游请求源在有空闲槽时于一个上升沿写入带依赖匹配的新请求，其 waitID=W；同一拍上游/一致性层同时驱动 io_ack_valid=1、opcode=0x02、txnID=W；前态：缓冲中不存在具有该 waitID
    的旧等待项，写前 valid 不含新槽；接收端 io_out_ready=1。
  expected: ack 只作用于写前 valid 的等待集合，因此同拍不能解锁刚写入的新槽；新 UID 写入后仍为等待态，窗口内不发出。后续补送一次合法 ack 才解锁并恰好完成一次。禁止副作用：不得把写后槽回灌到同拍解锁集合、不得立即直通、丢项或重复。
  oracle: O-DEP/O-HIST：独立模型先保存写前等待集合，再处理同拍 ack 和新写入，以 UID 区分新槽在首拍与补发 ack 后的可见性。
  completion: 同拍后的至少 16 拍确认新 UID 不出现；补发合法 ack 后确认一次完成、outstanding=0，再观察 16 个空闲拍无额外输出。
  status: active
- id: S-OUT-HANDSHAKE
  requirement: FC-OUT-HANDSHAKE
  stimulus: 生产者：上游请求源分别构造缓冲就绪项和空态无依赖直通请求；前态：缓冲来源先经 io_out_ready=0 写入，直通来源在缓冲空时驱动 io_in_valid=1；接收端在缓冲场景多拍令 io_out_ready=0
    再拉高连续排空，在直通场景令 io_out_ready 1 和 0 两种对照，均在上升沿前采样 valid/payload、上升沿计握手。
  expected: io_out_valid 不依赖 io_out_ready；候选背压拍 valid=1 且可见 payload 保持。只有 io_out_valid&io_out_ready 的上升沿计一次完成，握手总数等于发出的 UID
    数；直通握手字段取 io_in，缓冲握手字段取独立模型所选 UID。禁止副作用：不得双计、错源、漏项、背压中切换或产生未对应输入的握手。
  oracle: O-OUT/O-HIST/O-BUF-RR：完整输出向量逐拍比较，逐 UID ledger 核对 offered/accepted/completed；不依据输出反推期望。
  completion: 直通与缓冲来源各至少确认一次握手，并覆盖 valid×ready 四态与 0→1/1→0 转换；所有 UID 结清后至少 16 个空闲拍无额外输出。
  status: active
- id: S-OUT-CONST-FIELDS
  requirement: FC-OUT-HANDSHAKE
  stimulus: 生产者：上游请求源分别触发一次空态无依赖直通与一次背压入缓冲后发出；端口：在两个真实 io_out_valid&io_out_ready 上升沿前采集全部 11 个可见输出字段；接收端 io_out_ready 在握手拍为
    1，数据字段互异以排除常量误配。
  expected: 直通与缓冲握手拍候选常量均为 fwdNID=0、fwdTxnID=0、doNotGoToSD=1；其余可见数据字段与对应输入 UID 逐项相等。禁止副作用：不得把常量字段与相邻请求混用、不得在无效拍冒充握手或在握手拍产生额外完成。
  oracle: O-OUT/O-HIST：常量值只由当前候选规格给出，属于 inferred characterization；输入侧 UID 提供 7 个可见数据字段期望，不自行声称常量功能语义已确认。
  completion: 直通与缓冲各至少一个完整可见输出向量比较通过计划；所有 UID 结清并观察 16 个空闲拍。即使常量值一致，语义未确认项仍保留，不单独宣称接口语义已证明。
  status: active
- id: S-OUT-REPLSNP-OBS
  requirement: FC-OUT-HANDSHAKE
  stimulus: 生产者：上游请求源分别送 io_in_bits_replSnp=0 与 1 的可区分请求，经空态直通与背压缓冲两路尝试在输出侧观察；前态：复位后空缓冲；接收端检查所有已声明 io_out_* 字段但端口集合中没有 replSnp。
  expected: 本候选期望保持未证明：输出端口没有 io_out_bits_replSnp，无法判定 replSnp 是否正确传出；禁止把输入侧匹配使用、内部缓存或相邻字段相等当作端到端证据。
  oracle: 无本层独立输出 oracle；需消费者合同或明确上层承接后指定可观察路径。
  completion: 当前无法由本层端口完成；取得独立消费者合同/上层观察路径后再补端到端核对，保持 deferred 与 gap。
  status: deferred
  reason: OBS-REPL：replSnp 无顶层输出端口，缺消费者合同和可观察路径。
- id: S-RESET-CANCEL
  requirement: FC-RESET
  stimulus: 生产者：上游请求源先经 io_out_ready=0 写入至少两个就绪项和一个依赖等待项；前态：缓冲同时有 ready/valid=1 与 waiting 项、仲裁持有 pendingMask/rrGrantMask；在未发出前于时钟沿之间异步拉高
    reset 并在后续上升沿保持后释放，接收端随后令 io_out_ready=1。
  expected: 候选 open 行为：reset 断言使全部槽和仲裁状态清空、在途 UID 标记 cancelled，复位前后不再以旧 UID 完成；释放后无残留输出。禁止副作用：不得仅清 valid 而保留仲裁或把 cancelled
    UID 再次发出。取消终态与精确生效沿缺独立依据，不判通过。
  oracle: O-RESET/O-OUT/O-HIST：独立候选模型在 reset 样本保存 cancelled UID 并清除等待/仲裁集合；当前只记录实际端口响应，语义未确认。
  completion: 释放后至少 16 个 io_out_ready=1 观察拍确认无旧 UID 输出，并核对账本 cancelled 集合；保留 UNCERTAIN/open，待独立复位合同确认后再关闭。
  status: deferred
  reason: FC-RESET 仅 inferred/open：复位取消终态、精确生效沿和仲裁初始条件缺独立合同。
- id: S-RESET-BYPASS-DURING
  requirement: FC-RESET
  stimulus: 生产者：上游请求源在 reset=1 的多个周期中（并在无时钟沿间切换）令 io_in_valid=0/1、io_in_bits_* 变化，且 io_respInfo 全不匹配；前态：缓冲为空但 reset 组合路径未门控；接收端分别令
    io_out_ready=0/1，在上升沿前组合采样 io_out_valid/payload。
  expected: 候选 open 观察：复位期间 io_out_valid 仍随 io_in_valid&canFlow 组合变化，背压/就绪不改变 valid 的来源；是否应约束复位期输入或门控输出无独立依据。禁止副作用：不得把该组合值当作已确认复位协议、不得计作已确认功能完成或在释放后重放。
  oracle: O-RESET/O-HIST：仅从外部 io_in/reset/ready 快照记录组合关系；无独立复位期输出合同，不能由 RTL 自证。
  completion: 覆盖 io_in_valid=0/1 与 io_out_ready=0/1 的组合变化，保留复位期 in-flight 观察且不判通过；待上层/模块负责人提供复位期门控与输入约束合同后关闭 gap。
  status: deferred
  reason: FC-RESET 的复位期组合直通期望为 open：是否门控输出或约束输入缺独立合同。
- id: S-RESET-POST-EMPTY
  requirement: FC-RESET
  stimulus: 生产者：上游请求源在异步复位释放后的首个上升沿送无依赖 io_in_valid=1 且 io_out_ready=1 的请求，下一拍再送 io_in_valid=1、io_out_ready=0 的请求入缓冲；前态：复位后所有槽与仲裁状态为空；接收端随后令
    io_out_ready=1 发出缓冲项。
  expected: 复位释放后按候选空态工作：首个无依赖 UID 同拍直通并握手一次；第二个请求写入最低空闲槽，恢复后恰好发出一次，7 个可见字段各自保持且候选常量为 0/0/1。禁止副作用：不得出现旧 UID 残余、重复首项、跳过最低槽或串用字段。
  oracle: O-HIST/O-RESET/O-OUT：独立模型从空态分配 UID 并规划一次 bypass 与一次 buffer 完成。
  completion: 直通与缓冲各确认一次完成，所有 UID 结清、outstanding=0；随后至少 16 个空闲拍无额外输出。
  status: active
```
