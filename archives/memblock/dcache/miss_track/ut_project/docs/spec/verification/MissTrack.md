
# MissTrack 验证规格

本文件依据 `ut_project/docs/spec/design/MissTrack.md` 的 16 条候选要求（MT-REQ-001..016）、5 个行为族与检查点 C-001..016，维护 MissTrack 的验证规格。当前 document_mode=derive 且无独立签核输入文档，全部要求为 inferred 或 open（见设计规格第 2、7 节）；本规格只定义后续要执行的合法事务、独立预期、观察点、完成义务与范围处置，不填写未执行场景的 pass/fail，也不声称 DUT 已验证。实际结果由后续同轮签名运行、原始产物与报告给出。

## 1. 本层职责、接口角色与观察边界

本层 DUT 是 DCache load/miss 中层 MissTrack 顶层：clock 上升沿采样输入，reset 为异步高有效；所有输入为 valid/电平语义，无 ready/握手/背压与时钟使能。唯一导出输出为 io_spec_0..2（每 lane 1-bit）：t 拍采样 s0 查询，t+1 拍由 s1 寄存器给出并受 t+1 拍 io_clear 组合门控；t 拍事件更新表项，对 t+1 拍发起的 s0 查询在 t+1 拍采样后于 t+2 拍响应。

上游接口角色仅在 MissTrack 顶层端口代驱，不把上游整机行为当作本层观察：install 与 clear 来自 DCacheWrapper 延迟一拍寄存器（io_install_valid/bits_vaddr/bits_way、io_clear）；invalidate 来自 tag/meta 写握手（io_invalidate_valid/bits_idx/bits_way）；s0 查询与 s2 准确命中训练来自 LoadPipe（io_loads_0..2_s0_*、io_loads_0..2_s2_*，均为单拍有效事件）。下游 LoadPipe 在下一拍消费 io_spec 作为 specmiss，其后的 miss 处理由上层承接。真实 miss、MSHR 去重、refill、准确命中判定以及旧版 hash/pending/mshr_id/age/retained/valid+candidate 字段不在本层（OBS-006 出域）。本规格使用硬件事务信号名描述激励与完成，不以测试 API 名替代信号。

## 2. 行为族 × 适用结果域矩阵

active/planned 仅表示后续执行计划，不是 PASS；gap、na、out-of-domain 均在行为矩阵 YAML 中写 reason。

| 行为族 / 要求 | 适用结果域与当前处置 |
|---|---|
| G-INTERFACE / MT-REQ-001/002 | 编码一致 [planned: MT-SC-001]；仅 io_spec 可观察 [planned: MT-SC-002]；内部 entries/nextVictim/lastGrant/filterHit 直接观察 [gap: OBS-002..005 未导出，仅可经后续查询间接推断]；背压/握手重试 [na: 无 ready/背压端口]；真实 miss/MSHR/refill 与旧版字段 [out-of-domain: MissQueue/LoadPipe S2/上层承接，OBS-006] |
| G-QUERY / MT-REQ-003/004/005 | 唯一匹配命中→io_spec=0 [planned: MT-SC-003]；无匹配→io_spec=1 [planned: MT-SC-003]；查询后一拍 io_clear→0 [planned: MT-SC-003]；多匹配≥2 [gap: MT-REQ-004 RTL 候选 1 与旧文档 0 冲突，待 owner]；s0_valid=0 气泡 [gap: MT-REQ-005 候选无 retained 与旧文档冲突，待 owner]；气泡后恢复查询 [planned: MT-SC-005] |
| G-EVENTS / MT-REQ-006/007/008 | 合法 one-hot install 接受 [planned: MT-SC-006]；重叠 invalidate/clear 过滤 [planned: MT-SC-006]；非 one-hot way 忽略 [gap: producer 可达性待确认，仅端口边界候选]；3 lane 合法 s2 训练 [planned: MT-SC-007]；prevClear/prevInvalidate/invalidate 抑制 [planned: MT-SC-007]；同槽合并优先级 [planned: MT-SC-008]；不同槽互不遮蔽 [planned: MT-SC-008] |
| G-TABLE / MT-REQ-009/010/011/012/016 | 已有槽刷新/失效优先/不动指针 [planned: MT-SC-009]；单端口插入与落选丢弃 [planned: MT-SC-010]；复位后首次多候选开放集合 [planned: MT-SC-011]；固定初始优先级 [gap: MT-REQ-011 lastGrant 无复位，待 owner]；最低空槽与 nextVictim 轮转/回绕 [planned: MT-SC-012]；已知 lastGrant 轮转 [planned: MT-SC-016]；轮转 confirmed 依据 [gap: MT-REQ-016 inferred 待 owner]；旧版 age/最老替换 [out-of-domain: 本 RTL 无 age] |
| G-LIFECYCLE / MT-REQ-013/014/015 | invalidate 掩码命中/错误 idx/同拍与下一拍训练抑制 [planned: MT-SC-013]；clear 当前拍组合抑制/清表/阻塞插入/下一拍训练抑制 [planned: MT-SC-014]；异步 reset 清空/释放后空表 [planned: MT-SC-015]；reset 后 lastGrant 未复位 [gap: MT-REQ-011 open，仅记录观察] |

## 3. 等价类、关键交叉与区分性样本

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/nodeid | 状态 |
|---|---|---|---|---|---|
| MT-SC-001 | 复位释放；地址位段 [5:0]/[11:6]/[47:12]/[49:6] 与 one-hot way | 只需区分影响 src_vline/idx/way_index 的位段，不穷举 50-bit 空间 | 错误编码改变匹配行或槽身份 | 后续 tests 实现，计划对应 MT-SC-001 | planned |
| MT-SC-002 | 混合命中/未命中/clear/reset 历史 | 只导出 io_spec，内部字段不可直接观察 | 内部状态错误若影响输出则由端口序列暴露 | 后续 tests 实现，计划对应 MT-SC-002 | planned |
| MT-SC-003 | 唯一匹配、无匹配、t+1 拍 clear 对照 | 结果域拆分为命中/放行/组合抑制 | 匹配计数用 idx/hash 代替完整 vline 会给出不同 io_spec | 后续 tests 实现，计划对应 MT-SC-003 | planned |
| MT-SC-004 | 同 src_vline 不同 one-hot way 两条有效表项 | 多匹配为独立冲突结果域 | RTL 候选 1 与旧文档 valid=0 不同 | 后续观察与 owner 确认 | gap |
| MT-SC-005 | s0_valid 1→0→1 历史 | 气泡与恢复查询拆为两个结果域 | retained 语义会改变气泡下一拍输出 | 后续观察与 owner 确认 | gap |
| MT-SC-006 | install one-hot/非 one-hot/重叠 invalidate/clear | 接受、过滤、忽略分支分别判定 | 过滤失效会导致被拒绝行出现在后续查询 | 后续 tests 实现，计划对应 MT-SC-006 | planned |
| MT-SC-007 | 3 lane s2 合法训练与 prevClear/prevInvalidate/invalidate 抑制 | 按屏蔽窗口与 lane 独立等价类划分 | 屏蔽窗口漏判会使训练复活失效行 | 后续 tests 实现，计划对应 MT-SC-007 | planned |
| MT-SC-008 | 同槽 4 通道与不同槽并发 | 槽身份 (idx,way_index) 合并同槽、保留不同槽 | 优先级反转会改写不同 src_vline 且可观察 | 后续 tests 实现，计划对应 MT-SC-008 | planned |
| MT-SC-009 | 已有有效槽刷新、同拍 invalidate、并发新槽插入 | 刷新与插入/失效分开判定 | 刷新若占端口/推进指针会改变后续插入结果 | 后续 tests 实现，计划对应 MT-SC-009 | planned |
| MT-SC-010 | 单候选、多候选不同槽、clear 同拍 | 单端口吞吐与落选丢弃独立结果域 | 排队落选会使后续拍出现额外表项 | 后续 tests 实现，计划对应 MT-SC-010 | planned |
| MT-SC-011 | reset 后首次多候选，无预先授权 | lastGrant 无复位，初始获胜者不可独立确定 | 把某固定优先级当唯一期望会误判 | 仅开放集合不变量可断言 | gap（固定优先级） |
| MT-SC-012 | 空表最低槽、失效后插入、满表轮转、15→0、clear/reset | victim 路径按空槽/满表/回绕/指针复位拆分 | 忽略无效槽或指针不推进会在取代表查询暴露 | 后续 tests 实现，计划对应 MT-SC-012 | planned |
| MT-SC-013 | 多 idx/way 表项；单/多 bit 掩码、错 idx、重叠训练 | 掩码命中与训练抑制分别判定 | 错误掩码会清错行或漏抑制复活 | 后续 tests 实现，计划对应 MT-SC-013 | planned |
| MT-SC-014 | clear 单拍/连续，与 s0/s2/install 并发 | 当前拍组合抑制、沿清表、下一拍训练抑制拆分 | 仅清表不抑制输出/训练会产生可观察差异 | 后续 tests 实现，计划对应 MT-SC-014 | planned |
| MT-SC-015 | 非时钟沿异步 reset、释放后查询与 install | 异步置高、释放后空表、lastGrant 残余拆分 | 未清 s1/prev/pointer 会改变释放后响应 | 后续 tests 实现，计划对应 MT-SC-015 | planned |
| MT-SC-016 | 先单请求定 lastGrant，再全/部分/空请求与 4 起始位置 | 轮转、无授权保持、刷新不移动分别判定 | 固定优先级或从 lastGrant 起始的规则给出不同获胜槽 | 后续 tests 实现，计划对应 MT-SC-016 | planned（basis inferred） |

## 4. 大空间抽样、观察与完成义务

地址与事件空间很大（50-bit vaddr、16 表项、3 lane、4 候选事件与 clear/invalidate 交叉），不要求全笛卡尔积：按影响行为的等价类定向覆盖地址位段、one-hot way、完整虚行匹配、16 槽填满与 15→0 回绕、3 lane 全通道、4 个 RR 起始 lastGrant；并对高风险交叉做有区分性的成对/定向样本（同槽优先级、刷新与插入并发、invalidate/clear 与事件同拍或下一拍、气泡与恢复查询）。这些定向样本使正确规则与代表性错误规则（按 idx 代替 vline、优先级反转、落选排队、刷新推进指针、clear 不抑制输出/训练）产生不同 io_spec 观察；随机测试只可补充大空间，不替代边界与独立 oracle 对照。

有效观察相位统一为：t 拍 clock 上升沿前记录顶层输入快照与采样值，t+1 拍读取 io_spec_0..2 并逐 lane 比较；t 拍事件经 t+1 拍发起的 s0 查询在 t+2 拍比较其可见性；clear 拍当前 io_spec 受组合门控必须立即比较；异步 reset 在置高期间与释放后各拍比较。禁止副作用与完成义务：每个已接受查询在 t+1 拍被比较并结清；每个事件（含被过滤/忽略事件）都须用后续目标与对照查询确认表项效果或无副作用；刷新不得占用插入端口或移动 nextVictim；落选请求不得在后续拍自动出现；所有 lane 同拍比较且不得出现额外响应。内部 entries/nextVictim/lastGrant/filterHit 只可经后续查询间接推断，绝不读取 DUT 内部状态作为 expected。

## 5. 未分类项、残余与后续接口

- OBS-002..005（entries/nextVictim/lastGrant/filterHit 未导出）与 OBS-006（旧版字段不存在且冲突）保持残余/出域，不计入功能通过范围；内部状态正确性仅能由后续查询间接证明。
- MT-REQ-004（多匹配）、MT-REQ-005（无 retained 气泡）、MT-REQ-011（RR 初始 lastGrant）为 open；MT-REQ-016（轮转顺序）为 inferred 待 owner 确认；这些项不得写成 confirmed PASS，矩阵中保留 gap。
- 上游 invalidate.bits_idx 与 DUT get_dcache_idx 的约定、非 one-hot way 的真实 producer 可达性、缺少独立签核规格与 DCacheWrapper.missTrackHashBits=5 残留线索保持 open（design/MissTrack.md#7.5/#7.10），不影响其他有候选依据的场景推进。
- 后续实现时以 @pytest.mark.scenario("MT-SC-xxx") 关联本规格场景；行为覆盖组、独立模型/checker 与一致性自检须同步核对要求 ID、场景 ID、结果域状态与真实采样集合，但自检或标签通过不等于 DUT 行为已验证。规格细化阶段未运行 DUT、未创建测试，不声称任何场景 PASS。

## 6. 基础事务 API、最小合法事务与独立判据（阶段 9）

本阶段在 `ut_project/transactions.py`、`ut_project/env/env.py` 与 `ut_project/checker.py` 提供后续 `@pytest.mark.api` 基础测试使用的稳定事务入口；只定义接口与最小合法事务支撑，不运行尚未实现的全部功能模板，也不把 API 自检当作 DUT 功能场景通过。

- 严格合法域入口：`InstallTxn(vaddr, way)`、`S2TrainTxn(lane, vaddr, way)`、`QueryTxn(lane, vaddr)`、`InvalidateTxn(idx, way)`、`ClearTxn()`。字段均为必填（缺失即 TypeError）、未知关键字拒绝、vaddr 50-bit、idx 8-bit、way 4-bit、lane 0..2；install/s2 训练 way 必须 one-hot（MT-REQ-006/007 合法前提），invalidate way 为 4-bit 掩码（允许单/多 bit，MT-REQ-013）；非 one-hot way 仅能通过显式越域原始 `CycleInput` 边界探针到达，不进入正常事务 API。`env.offer(txn)` 校验类型后发射，`env.install/query/train/invalidate/clear` 是同一严格入口的便捷封装。
- 发射/接受/响应/结束区分：`offered` 为边沿前发射的已校验请求；`accepted` 为上升沿实际采样的输入快照（`DriverBindingError` 保证与 `offered` 一致）；`response` 为该拍观察到的 `io_spec_0..2`（来自上一拍已接受 s0 查询，受本拍 `io_clear` 组合门控）；`settled_lanes` 为本次比较结清的查询义务 lane；`accepted_query_lanes` 为本拍新接受、响应义务在下一拍的 s0 lane。`env.receive(expect_lanes=...)` 显式观察下一拍响应并确认义务结清；`env.settle(max_cycles=...)` 有界推进空闲拍直到结清；`env.finish()` 检查无未结清查询且不自动补响应/复位。测试只调用 env 事务 API，不直接操作物理引脚，不在 Execution 内额外 Step。
- 最小合法事务与独立判据：最小序列为 `reset()` → `install(addr, 0b0001)` → `query(lane, addr)` → `receive()` → `finish()`；独立预期由 `checker.py` 的 `MissTrackReferenceModel` 仅按顶层输入历史推导（不读取 DUT 内部 entries/nextVictim/lastGrant/filterHit，也不读取 actual 生成 expected）：表空 miss 在 t+1 给 `io_spec_lane=1`，已安装同 src_vline 命中给 `0`，t+1 拍 `clear=1` 强制 `0`；`CycleChecker` 逐拍比较整个 `io_spec_0..2` 三元组并跟踪每个 s0 查询的 t+1 响应义务。该判据为后续基础 API 测试的最小独立 expected，不因后续模型阶段可选而取消；多匹配（MT-REQ-004）、气泡（MT-REQ-005）、RR 初始 lastGrant（MT-REQ-011）保持 open，不写成 confirmed PASS。
- 未知/缺失/越域负例在事务构造边界与 `env.offer` 类型检查处拒绝；生产不可达或合同未清项（上游 invalidate idx 约定、非 one-hot producer 可达性、s2/install 终态）保留 `open`/`gap`，不以延长等待或缩小比较范围掩盖。

```yaml
kind: verification
dut: MissTrack
behavior_matrix:
- scenario: MT-SC-001
  outcome: 地址位段与 one-hot way 编码一致（src_vline/idx/way_index）
  status: planned
- scenario: MT-SC-001
  outcome: 背压/ready 握手重试
  status: na
  reason: MT-REQ-001 明确 DUT 无 ready/握手/背压端口，输入均为 clock 上升沿采样的 valid/电平语义，不适用握手重试结果域。
- scenario: MT-SC-002
  outcome: io_spec_0..2 逐拍序列与独立模型一致
  status: planned
- scenario: MT-SC-002
  outcome: 内部 entries/nextVictim/lastGrant/filterHit 直接观察
  status: gap
  reason: OBS-002..005 未导出到顶层，只能经后续 s0 查询 io_spec 间接推断；不得作为 expected，承接为残余（design/MissTrack.md#7.4）。
- scenario: MT-SC-002
  outcome: 旧版 pending/mshr_id/age/retained/valid+candidate 字段
  status: out-of-domain
  reason: 本 RTL 不存在这些字段（OBS-006，design/MissTrack.md#7.2/#7.7）；旧文档与本版冲突且保持 open，不建立本 DUT 行为域或通过信用。
- scenario: MT-SC-002
  outcome: 真实 miss/MSHR 去重/refill 与下游 specmiss 消费
  status: out-of-domain
  reason: 由 MissQueue、LoadPipe S2 与上层下游承接（design/MissTrack.md#3/#7.3），不属 MissTrack 本层观察。
- scenario: MT-SC-003
  outcome: 唯一匹配命中 → t+1 拍 io_spec=0
  status: planned
- scenario: MT-SC-003
  outcome: 无匹配 → t+1 拍 io_spec=1
  status: planned
- scenario: MT-SC-003
  outcome: 查询后一拍 io_clear=1 → 组合强制 io_spec=0
  status: planned
- scenario: MT-SC-004
  outcome: 多匹配 ≥2（RTL 候选 io_spec=1 vs 旧文档 valid=0 冲突）
  status: gap
  reason: MT-REQ-004 basis=open：RTL 候选与旧功能点 MT-FP-005 冲突，缺 confirmed 独立 oracle；仅记录实际观察并提交设计 owner 确认，确认前不写 PASS/FAIL。
- scenario: MT-SC-005
  outcome: s0_valid=0 气泡 → 下一拍 io_spec=0（候选无 retained）
  status: gap
  reason: MT-REQ-005 basis=open：候选 RTL 与旧功能点 MT-FP-009 retained 描述冲突，缺 confirmed 独立 oracle；记录两侧并请 owner 确认。
- scenario: MT-SC-005
  outcome: 气泡后恢复 s0_valid=1 查询 → 正常响应
  status: planned
- scenario: MT-SC-006
  outcome: 合法 one-hot install 接受（新槽插入或已有槽刷新）
  status: planned
- scenario: MT-SC-006
  outcome: 非 one-hot way install 忽略且无副作用
  status: gap
  reason: MT-REQ-006 合法前提要求 way one-hot；非 one-hot 的 producer 可达性在 design/MissTrack.md#7.3 待确认，仅作端口边界候选记录，不扩大为正常功能反例。
- scenario: MT-SC-006
  outcome: 同拍重叠 invalidate 过滤 install
  status: planned
- scenario: MT-SC-006
  outcome: 同拍 io_clear 阻塞插入并清表
  status: planned
- scenario: MT-SC-007
  outcome: 合法 one-hot s2 训练接受（3 lane 独立/并发）
  status: planned
- scenario: MT-SC-007
  outcome: 上一拍 io_clear 或同拍/上一拍重叠 invalidate 抑制训练
  status: planned
- scenario: MT-SC-007
  outcome: 非 one-hot way s2 训练忽略且无副作用
  status: gap
  reason: way one-hot 是 MT-REQ-007 合法前提；非 one-hot producer 可达性在 design/MissTrack.md#7.3 待确认，仅作端口边界候选，不当作正常功能反例。
- scenario: MT-SC-007
  outcome: s2 与 install 同槽同拍并发（与 MT-SC-008 优先级衔接）
  status: planned
- scenario: MT-SC-008
  outcome: 同槽 4 事件 canonical 优先级 install>lane0>lane1>lane2
  status: planned
- scenario: MT-SC-008
  outcome: 不同槽同拍事件互不遮蔽
  status: planned
- scenario: MT-SC-008
  outcome: 被遮蔽事件不产生表更新/不占插入机会（禁止副作用）
  status: planned
- scenario: MT-SC-009
  outcome: 已有槽刷新只更新 src_vline，旧行不命中、新行命中
  status: planned
- scenario: MT-SC-009
  outcome: 刷新同拍 invalidate 命中 → valid=0（失效优先）
  status: planned
- scenario: MT-SC-009
  outcome: 刷新不占插入端口、不移动 nextVictim
  status: planned
- scenario: MT-SC-010
  outcome: 单候选新槽插入
  status: planned
- scenario: MT-SC-010
  outcome: 多候选新槽至多一次插入、落选直接丢弃不排队
  status: planned
- scenario: MT-SC-010
  outcome: 同拍 io_clear 阻塞新槽插入
  status: planned
- scenario: MT-SC-011
  outcome: 复位后首次多候选获胜者属于请求集合（开放集合不变量）
  status: planned
- scenario: MT-SC-011
  outcome: 复位后首次多候选固定初始优先级
  status: gap
  reason: MT-REQ-011 basis=open：RRArbiter4 lastGrant 无复位、初始状态未知，无独立 oracle；记录实际序列交 owner 确认。
- scenario: MT-SC-012
  outcome: 存在无效槽取最低索引无效槽
  status: planned
- scenario: MT-SC-012
  outcome: 满表取 nextVictim 并 nextVictim+1 mod 16（含 15→0 回绕）
  status: planned
- scenario: MT-SC-012
  outcome: clear/reset 将 nextVictim 清 0；刷新不移动指针
  status: planned
- scenario: MT-SC-013
  outcome: invalidate 单 bit/多 bit way 掩码按 idx 命中清除
  status: planned
- scenario: MT-SC-013
  outcome: 错误 idx 不清除、非目标槽保持
  status: planned
- scenario: MT-SC-013
  outcome: 同拍/下一拍重叠 s2 训练被抑制，不复活失效行
  status: planned
- scenario: MT-SC-014
  outcome: clear 当前拍 io_spec=0（组合抑制）
  status: planned
- scenario: MT-SC-014
  outcome: clear 清空全部 valid/nextVictim=0 并阻塞同拍插入
  status: planned
- scenario: MT-SC-014
  outcome: clear 下一拍 s2 训练抑制与连续 clear
  status: planned
- scenario: MT-SC-014
  outcome: clear 拍 s0_valid=1 的下一拍捕获时序
  status: planned
- scenario: MT-SC-015
  outcome: 异步 reset 期间/释放后 io_spec 与表状态清空
  status: planned
- scenario: MT-SC-015
  outcome: 非时钟沿断言异步生效且释放后新查询/install 从空表开始
  status: planned
- scenario: MT-SC-015
  outcome: reset 后 RR lastGrant 未复位（与 MT-REQ-011 交叉）
  status: gap
  reason: lastGrant 不在复位域且初始状态未知（MT-REQ-011 open）；仅记录观察，不固定期望。
- scenario: MT-SC-016
  outcome: 已知 lastGrant 后按 0→1→2→3→0 选首个有效请求
  status: planned
- scenario: MT-SC-016
  outcome: 无授权拍、刷新或落选不更新 lastGrant
  status: planned
- scenario: MT-SC-016
  outcome: 4 个起始 lastGrant 与回绕序列
  status: planned
- scenario: MT-SC-016
  outcome: 轮转规则的 confirmed 独立依据
  status: gap
  reason: MT-REQ-016 basis=inferred（design/MissTrack.md#7.5/#7.8 待设计 owner 确认）；当前按 RTL 候选轮转作计划 oracle，不写 confirmed，确认后补独立依据。
- scenario: MT-SC-012
  outcome: 旧版 age/最老替换策略
  status: out-of-domain
  reason: 本 RTL 无 age 字段，实际为最低无效槽优先 + nextVictim 轮转（design/MissTrack.md#7.2、OBS-003/006）；旧文档策略不适用于本次 RTL。
scenarios:
- id: MT-SC-001
  requirement: MT-REQ-001
  status: active
  stimulus: 复位释放后，在 MissTrack 顶层端口代驱上游接口角色：io_install_valid=1 搭配 one-hot io_install_bits_way（4 个 way 各一组）与 io_install_bits_vaddr[49:0]，分别只改变
    [5:0] block offset、[11:6] idx 低位、[47:12] XOR 折叠位段与 [49:6] 虚行高位；随后在各拍用 io_loads_0..2_s0_valid/io_loads_0..2_s0_vaddr 发起
    s0 查询（单拍有效电平在 clock 上升沿采样，无 ready/背压/握手），并按需驱动 io_invalidate_valid/io_invalidate_bits_idx[7:0]/io_invalidate_bits_way[3:0]
    与 io_clear。
  expected: 独立编码模型给出 src_vline=vaddr[49:6]、idx={XOR(vaddr[47:12] 的 2-bit 对),vaddr[11:6]}、way_index=OHToUInt(way)；仅 [5:0] 不同的地址属同一
    src_vline 并可被同一查询匹配，[49:6] 任一位不同则为不同行；invalidate 以 8-bit idx 与 4-bit way 掩码寻址；对应 lane 的 io_spec_N 在查询后下一拍按该模型响应；所有输入无握手/背压。
  oracle: 独立地址/槽编码模型，依据 MT-REQ-001 与生成 RTL 顶层端口位宽声明（inferred，待设计 owner 或独立接口合同确认，design/MissTrack.md#7.5）；不读取 DUT 内部编码结果。
  completion: 覆盖 [5:0]、[11:6]、[47:12]、[49:6] 位段区分、4 个 one-hot way 与 3 条 load lane；每条 s0 查询在 t+1 拍比较 io_spec，所有事件结果经后续查询结清；确认无额外输出或副作用。本层只观察
    MissTrack 顶层 io_spec_0..2，不检查 LoadPipe 后续 specmiss 消费。
- id: MT-SC-002
  requirement: MT-REQ-002
  status: active
  stimulus: 复位释放后，按合法输入域向 MissTrack 顶层驱动混合历史：合法 one-hot install、3 条 load lane 的 s2 训练与 s0 查询、invalidate、io_clear 与一次异步 reset；每拍在
    clock 上升沿前记录顶层输入快照，并在固定拍延迟后接收 io_spec_0..2。单元测试代驱的上游接口角色仅说明信号来源，不复现 DCacheWrapper/LoadPipe 整机行为；不探测 DUT 内部 entries/nextVictim/lastGrant/filterHit。
  expected: 每个有效采样拍的 io_spec_0..2 等于独立事务模型对同一顶层端口输入历史的预测；内部表项、nextVictim、lastGrant、filterHit 与 XSPerf 计数不是导出端口契约，不作为 expected（OBS-002..005）。不以未导出为由缩小
    query/event 行为要求，也不把内部状态当作可观察输出。
  oracle: 仅以顶层端口输入历史驱动的独立查询/事件模型；OBS-001 io_spec_0..2 为唯一直接硬件观察（inferred，待独立合同确认，design/MissTrack.md#7.4）；内部字段只可用于根因说明。
  completion: 在全运行每个有效拍比较 3 条 lane 的 io_spec；命中、无匹配、clear 与 reset 历史均有对应响应；未导出字段登记为残余/承接而非通过依据；确认本层未消费上游整机结果或 DUT 内部信号。
- id: MT-SC-003
  requirement: MT-REQ-003
  status: active
  stimulus: 复位释放并表空后，在 t0 拍由顶层 io_install_valid=1、one-hot io_install_bits_way 与 io_install_bits_vaddr 写入一条合法表项（!io_clear）；在
    t1 拍通过 io_loads_N_s0_valid=1、io_loads_N_s0_vaddr 发起查询：A 组与已装入行同 src_vline[49:6]（只改 [5:0] 偏移），B 组用不同 src_vline 作对照，覆盖 lane0..2；另在查询后一拍将
    io_clear 置 1 作响应抑制对照。s0 为单拍有效（posedge 采样、无 ready/背压），输出由 s1 寄存器在 t+1 拍给出并受 t+1 拍 io_clear 组合门控。
  expected: t1 拍唯一匹配（恰好 1 条有效表项 src_vline 等于查询 vaddr[49:6] 且 t1 拍 io_clear=0）时 t2 拍对应 io_spec_N=0（若 t2 拍 io_clear=0）；无匹配时
    t2 拍 io_spec_N=1；t2 拍 io_clear=1 时强制 io_spec_N=0。匹配只按完整虚行 [49:6] 精确比较，不按 idx/hash 或真实 miss 判定；其他 lane 输出不受影响。
  oracle: 独立查询模型按已接受事件历史维护表项，按完整 src_vline 计数匹配并在 t+1 拍给出响应（MT-REQ-003，inferred，待独立契约确认，design/MissTrack.md#7.8）；不读取 DUT entries
    作为 expected。
  completion: 3 条 lane 均覆盖唯一匹配、无匹配与 t+1 拍 io_clear 抑制；每条有效 s0 查询在 t+1 拍比较 io_spec 并结清；确认无额外响应、查询不改变表项或下一拍其他 lane 状态。
- id: MT-SC-004
  requirement: MT-REQ-004
  status: active
  stimulus: 复位后，通过 io_install_valid=1 与 one-hot io_install_bits_way 分别以两个不同 way（如 4'b0001 与 4'b0010）、相同 io_install_bits_vaddr
    分两拍装入两条 src_vline 相同但槽不同的合法表项（每拍 !io_clear）；随后在 t 拍用 io_loads_N_s0_valid=1、io_loads_N_s0_vaddr 查询该 src_vline（覆盖各 lane），在
    t+1 拍接收 io_spec_N。s0 与 install 均为 posedge 单拍有效，无握手/背压。
  expected: 按当前 RTL 候选规则，匹配数≥2 时 s0Resident=0，因此该情形在 t+1 拍给出 io_spec_N=1（若 t+1 拍 io_clear=0）；旧功能点 MT-FP-005 称 multi 时 valid=0（不命中也不放行），与本
    RTL 候选冲突。当前按双期望记录实际值，不把任一侧写成 confirmed 期望。
  oracle: 无已确认独立 oracle：MT-REQ-004 basis=open，RTL 候选（MatchCount==1 才抑制）与旧文档 MT-FP-005 冲突（design/MissTrack.md#7.5/#7.8）；需设计
    owner 确认多匹配语义后补充成对预期。
  completion: 执行合法双 way 表项构造，观察并记录 t+1 拍 io_spec_N 实际值及与两侧预期的关系；在 owner 确认前矩阵保持 gap、不写 PASS/FAIL 结论；提交实际观察作为确认证据。
- id: MT-SC-005
  requirement: MT-REQ-005
  status: active
  stimulus: 复位释放后，在 t0 拍通过 io_loads_N_s0_valid=1、io_loads_N_s0_vaddr 发起一次命中或未命中查询；在 t1 拍将同一 lane 的 io_loads_N_s0_valid 置 0（气泡拍，无
    s0 采样），t2 拍恢复 s0_valid=1 查询同一/另一行；在 t2、t3 拍接收 io_spec_N，覆盖 lane0..2。均为 posedge 单拍有效输入、无 ready/背压，输出为 s1 寄存器派生结果并受当前拍 io_clear
    组合门控。
  expected: 按当前 RTL 候选规则，t1 拍 s0_valid=0 使 t2 拍 s1Sampled=0、io_spec_N=0（无 retained 历史复用）；t2 拍恢复有效查询在 t3 拍按命中/未命中给出响应。旧功能点
    MT-FP-009 称气泡保留 retained 结果，与当前候选冲突；当前记录两侧冲突并保持 open。
  oracle: 候选模型 s1Sampled=上一拍 s0_valid，并由当前拍 io_clear 门控（MT-REQ-005，inferred/open，design/MissTrack.md#7.5/#7.8）；旧文档 retained
    期望并存，尚无 confirmed 独立 oracle。
  completion: 3 条 lane 均覆盖 s0_valid 1→0→1 序列，记录气泡后一拍与恢复查询后的 io_spec，逐拍比较候选值并登记冲突；在 owner 确认前不把无 retained 或 retained 任一侧写成
    confirmed PASS，矩阵保持 gap 直至确认。
- id: MT-SC-006
  requirement: MT-REQ-006
  status: active
  stimulus: 复位后由顶层端口代驱 DCacheWrapper 的延迟 install 角色：在 t 拍驱动 io_install_valid=1、io_install_bits_vaddr[49:0]、io_install_bits_way[3:0]，分别构造
    (a) one-hot way 且 !io_clear 的合法 install；(b) 多 bit way（如 4'b0011）与全 0 way；(c) 同拍 io_invalidate_valid=1 且 bits_idx=get_dcache_idx(io_install_bits_vaddr)、bits_way
    与 install way 按位与非 0 的重叠 invalidate；(d) 同拍 io_clear=1。每分支后在 t+1 发起 io_loads_N_s0_valid=1/s0_vaddr 查询目标与对照行，于 t+2 接收 io_spec_N。事件与查询为
    posedge 单拍有效，无握手/背压。
  expected: 合法 one-hot install（!io_clear、无同拍重叠 invalidate）产生事件：新槽进入单端口插入，已有槽只刷新 src_vline，结果在 t+1 拍对 s0 查询可见（t+2 拍响应）；多 bit/全
    0 way 不产生事件且无副作用；同拍重叠 invalidate 过滤该 install；同拍 io_clear 阻塞同拍插入并清空表项。被忽略/过滤分支不得使目标或对照行出现额外匹配。
  oracle: 独立事件接受与表维护模型按 MT-REQ-006 的合法前提、way one-hot、get_dcache_idx 与 invalidate 掩码重叠条件计算（inferred，design/MissTrack.md#7.8；待
    owner 确认 one-hot 合法域与 idx 约定）。
  completion: 逐项执行合法接受、多 bit/全 0 way、同拍重叠 invalidate、同拍 clear 分支；每分支后查询目标行与对照行并比较 io_spec；确认被拒绝事件无副作用、合法事件下一拍查询可见；记录非 one-hot
    way 的 producer 可达性残余。
- id: MT-SC-007
  requirement: MT-REQ-007
  status: active
  stimulus: 复位释放后由顶层端口代驱 LoadPipe 的准确命中训练角色：对 lane0..2 在 t 拍通过 io_loads_N_s2_valid=1、io_loads_N_s2_bits_vaddr[49:0]、io_loads_N_s2_bits_way[3:0]
    驱动合法 one-hot 训练，并分别构造 (a) 上拍 io_clear=0 且同拍/上一拍无重叠 invalidate 的正常训练；(b) 上一拍 io_clear=1；(c) 同拍 io_invalidate_valid=1 且与该
    (idx,way) 重叠；(d) 上一拍 io_invalidate_valid=1 且重叠；(e) 多 bit/全 0 way；(f) 与 install 同槽同拍并发（交由 MT-SC-008）。每次在 t+1 发起 s0 查询、t+2
    接收 io_spec_N。s2 为 posedge 单拍布尔事件，无握手/背压。
  expected: 仅当 s2_valid=1、way one-hot、previousClear=0 且同拍与上一拍均无与 (get_dcache_idx(vaddr), OHToUInt(way)) 重叠的 invalidate 时产生训练：新槽插单端口或已有槽刷新
    src_vline，t+1 查/t+2 拍响应可见；条件不满足时不训练且无副作用；多 bit/全 0 way 被忽略。3 条 lane 独立且可同拍并发。
  oracle: 独立事件接受模型按 MT-REQ-007 过滤条件与表维护规则计算（inferred；previousClear/previousInvalidate 窗口来自 design/MissTrack.md#7.2/#7.8，待
    owner 确认）。
  completion: 覆盖 3 条 lane 的合法训练与全部抑制条件（非 one-hot、上一拍 clear、同拍/上一拍重叠 invalidate），每分支后查询目标与对照行并比较 io_spec；确认抑制条件成立时训练不生效且无遗留状态；记录多
    bit way producer 可达性残余。
- id: MT-SC-008
  requirement: MT-REQ-008
  status: active
  stimulus: 复位并准备槽状态后，在 t 拍同时驱动同槽的 4 个候选事件：io_install_valid=1（通道0）与 io_loads_0/1/2_s2_valid=1（通道1/2/3），使其具有相同 (idx, way_index)
    槽身份但各自可区分 src_vline[49:6]；覆盖全部 4 事件同槽及两两优先级组合。另准备两个已有有效槽，在 t 拍用不同槽的刷新事件同时驱动两槽以验证互不遮蔽。随后在 t+1 逐拍查询各候选 src_vline 与对照行，t+2
    接收 io_spec_0..2。事件为 posedge 单拍有效，无握手/背压。
  expected: 同槽候选经 canonical 合并只保留序号最小者，优先级 install(0) > lane0 训练(1) > lane1 训练(2) > lane2 训练(3)；被遮蔽事件的 src_vline 不应出现在表中（查询无匹配
    io_spec=1），获胜事件 src_vline 可唯一匹配（io_spec=0），且槽只发生一次更新/插入。不同槽事件互不遮蔽，可在同拍分别维护/竞争。
  oracle: 独立同槽 canonical 模型按事件序号与槽身份 (idx,way_index) 合并（MT-REQ-008，inferred，design/MissTrack.md#7.8）；用规则反转（如 lane0 > install）作负对照验证样本可区分优先级。
  completion: 覆盖 install 与各 lane 的同槽优先级及高优先级遮蔽低优先级、不同槽不互相遮蔽；每次事件组合后查询每个候选 src_vline/对照行，比较 io_spec 并确认只有一个槽更新且落选 vline 不可见；结清所有查询。
- id: MT-SC-009
  requirement: MT-REQ-009
  status: active
  stimulus: 复位后先用 io_install_valid=1 在槽 (idx, way_index) 装入旧 src_vline 行；再在 t 拍以同槽、不同 src_vline 的合法刷新事件（one-hot install 或
    s2 训练）驱动且 !io_clear；另构造两类对照：(a) 同拍 io_invalidate_valid=1 命中该槽（重叠过滤使事件失效且 maintained.valid 置0）；(b) 同拍另有一个不同新槽候选事件与刷新并发（验证刷新不占插入端口），以及刷新后继续插入（验证
    nextVictim 不变）。每步 t+1 查询旧行、新行与对照行，t+2 接收 io_spec_N。
  expected: 匹配已有效表项的同槽事件只把该表项 src_vline 更新为事件 vaddr[49:6]，valid/idx/way_index 保持不变；旧 src_vline 查询无匹配（io_spec=1）、新 src_vline
    唯一匹配（io_spec=0）；刷新不进入插入仲裁、不消耗单端口机会、不移动 nextVictim；同拍被 invalidate 命中的表项 valid 清 0（失效优先，事件不复活）。
  oracle: 独立表项维护模型按 MT-REQ-009 仅更新 src_vline 并保持槽身份，维护独立 nextVictim 指针检查刷新不移动（inferred，design/MissTrack.md#7.8）。
  completion: 覆盖旧行→新行刷新、刷新同拍 invalidate 失效优先、刷新与新槽插入并发不占端口、刷新后 nextVictim 未推进（由后续插入/取代表项查询确认）；每步查询旧/新/对照行并比较 io_spec，结清所有行查询。
- id: MT-SC-010
  requirement: MT-REQ-010
  status: active
  stimulus: 复位后空表或已满表状态下，在 t 拍驱动 (a) 单个新槽 canonical 事件（如仅 lane0 s2 或仅 install）；(b) 同拍两个以上不同槽的新 canonical 事件（如 install 与 lane0
    s2，或 lane0 与 lane1 不同槽）；(c) 同拍 io_clear=1 与新槽事件。均 !io_clear（除 c）且 way one-hot。t+1 起逐拍查询每个候选 src_vline，t+2 接收 io_spec_N。事件为
    posedge 单拍有效，无握手/背压。
  expected: 单候选新槽在 !io_clear 下获授权写入 victim 槽；多候选新槽每拍至多 1 个获授权写入（victim 槽由 MT-REQ-012 决定、获胜通道由 RR 决定），其余候选被直接丢弃、不排队到下一拍（后续查询无匹配）；io_clear=1
    时所有新槽插入请求被阻塞。至少一个新槽可在下一拍 s0 查询中唯一匹配，落选槽不得出现。
  oracle: 独立单端口插入模型（每拍至多一次写入、未授权请求不保留）依据 MT-REQ-010；获胜通道按 MT-REQ-011/016 的开放/轮转规则处理（inferred，design/MissTrack.md#7.8）。
  completion: 覆盖单候选、多候选（不同槽）与 clear 同拍阻塞；每次驱动后查询每个候选行与对照行，确认至多一个新槽可见、落选者在后续拍仍不可见（除非重新驱动）；获胜通道按 MT-SC-011 或 MT-SC-016 归因；记录多候选首拍初始状态
    open 残余。
- id: MT-SC-011
  requirement: MT-REQ-011
  status: active
  stimulus: 不预先执行单请求授权，在异步 reset 释放后直接于 t 拍通过顶层端口同时驱动 ≥2 个不同槽的新槽 canonical 事件（如不同槽的 lane0、lane1 s2 或 install+lane0，!io_clear、one-hot
    way），随后在 t+1 起逐拍查询各候选 src_vline，于 t+2 拍接收 io_spec_N。再把单候选授权与后续多候选放进连续序列以推断 lastGrant。事件为 posedge 单拍有效，无握手/背压。
  expected: 复位后初始 ctrl_validMask_grantMask_lastGrant 无复位、未知；首次多候选获胜者只能保证是请求通道集合中的某一通道（exactly one inserted、无集合外插入），不写固定初始优先级期望；一旦出现一次单请求授权，lastGrant
    被确定为该通道，后续轮转按 MT-REQ-016 期望。
  oracle: 仅开放集合不变量（获胜通道 ∈ 当拍有效请求通道集、至多一次插入）可由 MT-REQ-011 独立判定；固定初始获胜者无独立 oracle（open，design/MissTrack.md#7.5/#7.8），需设计 owner
    确认 RRArbiter 初始状态。
  completion: 记录复位后首次多候选实际获胜槽/通道与查询证据，核对获胜者属于请求集合且无额外插入；把固定初始优先级语义留为 gap 并提交 owner；确认单请求授权后的后续轮转由 MT-SC-016 核对。
- id: MT-SC-012
  requirement: MT-REQ-012
  status: active
  stimulus: 复位/clear 后从空表开始，按顺序通过 io_install_valid/one-hot way 或 s2 训练写入 16 个不同槽的合法表项直至填满；(a) 对新插入观察最低索引空槽；(b) 用 io_invalidate_valid/bits_idx/bits_way
    使部分槽（低、中、高索引）失效后再插入，观察是否取最低索引无效槽；(c) 满表且无无效槽时继续多次插入，观察 nextVictim 轮转并覆盖 15→0 回绕；(d) 执行 io_clear 后再插入观察 nextVictim 归 0；(e)
    在槽刷新后继续插入验证刷新不移动指针。每次 t 拍插入后，t+1 起查询新旧候选行，t+2 接收 io_spec_N，以哪些行仍在/被替换推断 victim。
  expected: '插入获授权时若 maintained（含本拍 invalidate 后）存在无效槽，victim 为最低索引无效槽；否则 victim 为 nextVictim 槽；写入后 nextVictim=victim==15
    ? 0 : victim+1；刷新/落选事件不移动 nextVictim；io_clear 与异步 reset 将 nextVictim 清 0。被选为 victim 的旧槽 src_vline 不再匹配（io_spec=1），新槽唯一匹配（io_spec=0）。'
  oracle: 独立分配/victim 模型按 MT-REQ-012 的最低无效槽与 nextVictim 递增规则（inferred，design/MissTrack.md#7.8/#7.9）；用错误策略（如总用 nextVictim 忽略无效槽）作负对照区分样本。
  completion: 覆盖最低空槽、invalidate 后最低无效槽、满表 nextVictim 轮转、15→0 回绕、clear/reset 指针归零、刷新不动指针；每次插入后查询受影响旧行与新行，逐拍比较 io_spec 并结清新旧行，确认
    nextVictim 仅经后续取代表项查询间接闭合。
- id: MT-SC-013
  requirement: MT-REQ-013
  status: active
  stimulus: 复位后写入多个具有不同 idx 与 way_index 的有效表项；在 t 拍驱动 io_invalidate_valid=1、io_invalidate_bits_idx[7:0]、io_invalidate_bits_way[3:0]，分别构造：(a)
    单 bit way 掩码命中一个表项 idx；(b) 多 bit way 掩码同时命中同 idx 下多个 way 表项；(c) 错误 idx 对照；(d) 同拍重叠的合法 s2 训练；(e) 下一拍重叠的合法 s2 训练（previousInvalidate
    窗口）。每分支后 t+1 起查询被命中行与对照行，t+2 接收 io_spec_N。invalidate 为 posedge 单拍有效输入，无握手/背压。
  expected: 对所有有效表项，若 bits_idx == entry.idx 且 (bits_way & (1 << way_index)) != 0，则本沿 valid 置 0；其余表项保持。多 bit 掩码可同时清除同 idx 的多
    way 表项；错误 idx 不清除任何表项。被 invalidate 命中的同槽/下一拍 s2 训练被抑制，不能复活已失效行；无关槽训练不受影响。失效行后续查询无匹配（io_spec=1），未失效对照行仍唯一匹配（io_spec=0）。
  oracle: 独立 invalidate 掩码模型按 idx 相等与 4-bit way 掩码按位与非 0 判定，并独立建模同拍/下一拍训练抑制（MT-REQ-013，inferred，design/MissTrack.md#7.8/#7.9）。
  completion: 覆盖单 bit、多 bit、错误 idx、同拍重叠训练抑制、下一拍重叠训练抑制与无关槽对照；每次失效后查询全部受影响行与对照行，比较 io_spec 并确认无复活、无副作用；结清全部查询。
- id: MT-SC-014
  requirement: MT-REQ-014
  status: active
  stimulus: 先建立非空表并安排 s0/s2 查询与 install 事件处于同一拍；在 t 拍或连续多拍驱动 io_clear=1（同步电平，posedge 采样），同时驱动 io_loads_N_s0_valid、io_loads_N_s2_valid=1
    与 io_install_valid=1；观察 t 拍当前 io_spec（组合受 io_clear 门控），在 t+1 拍查询表是否为空、观察上一拍 clear 对下一拍 s2 训练抑制，并在 clear 拍 s0_valid=1 后释放
    clear 检查下一拍响应；另在 clear 后插入观察 nextVictim=0。输出接收端为各 lane 的 io_spec_0..2。
  expected: io_clear=1 在采样沿清全部表项 valid=0、nextVictim=0；阻止同拍任何新槽插入（insert 请求被 !io_clear 屏蔽）；使当前拍 io_spec_0..2 组合为 0（即使 s1Sampled=1/s1Resident=0）；同拍
    s0Resident 捕获被强制为 0 而 s1Sampled 仍按 s0_valid 捕获；置 previousClear 使下一拍所有 s2 训练被抑制。连续 clear 保持清空；clear 后首次插入走空表最低索引规则；clear
    拍 s0_valid=1 且下一拍 clear=0 时下一拍 io_spec=1。
  oracle: 独立 clear 生命周期模型按 MT-REQ-014 计算当前拍组合抑制、采样沿清表/指针、s0 捕获时序与下一拍训练抑制（inferred，design/MissTrack.md#7.8/#7.9）。
  completion: 覆盖单拍/连续 clear、当前拍 io_spec 组合抑制、clear 拍 s0_valid=1 捕获时序、同拍 install/s2 并发抑制、下一拍 s2 训练抑制与 clear 后指针归零；逐拍比较 3 条
    lane 的 io_spec，查询确认表空与后续插入位置，确认无残留状态或额外响应。
- id: MT-SC-015
  requirement: MT-REQ-015
  status: active
  stimulus: 表非空且 s0/s2/install 可能活跃时，在非 clock 上升沿的任意时刻将 reset 置高（异步高有效电平），观察置高期间 io_spec_0..2 与异步清空；随后释放 reset，在释放后的 t 拍用
    io_loads_N_s0_valid/s0_vaddr 查询任意行，再执行一个合法 install 并在后续拍查询新行与对照行。另记录复位后 RR lastGrant 是否保持（与 MT-SC-011/016 交叉）。输出接收端为顶层
    io_spec_0..2。
  expected: reset 高有效期间异步将全部 entries（valid/idx/src_vline/way_index）、previousInvalidate、previousClear、s1Resident/s1Sampled
    与 nextVictim 清 0；复位期间 io_spec_0..2=0；释放后表为空，对任意行查询在 s0 有效后下一拍得到 io_spec=1（空表无匹配），直到新事件装入；新表从空开始按最低索引插入。RRArbiter lastGrant
    不在复位域，其保持按 MT-REQ-011 记为 open 残余。
  oracle: 独立复位模型按 MT-REQ-015 复位域清空表/s1/prev/nextVictim（inferred，design/MissTrack.md#7.8/#7.9）；RR lastGrant 不复位来自 RRArbiter
    规则并保留 open。
  completion: 覆盖非时钟沿异步断言、置高期间输出为 0、释放后空表查询响应、复位后新 install/查询；逐 lane 比较复位期间与释放后 io_spec 序列，确认无旧表项/旧 s1 残留；把 lastGrant 持续状态作为
    MT-REQ-011 残余记录，不写确认。
- id: MT-SC-016
  requirement: MT-REQ-016
  status: active
  stimulus: 先用单候选新槽请求（如仅通道1 lane0 s2 新槽，或仅通道0 install，!io_clear、one-hot way）在 t 拍获授权以确定 lastGrant=该通道；然后连续拍驱动多组不同槽请求集合：全 4
    通道、缺少轮转首通道的部分集合、仅一个通道，以及无新槽授权拍（仅刷新事件或空请求）；覆盖 4 个起始 lastGrant（分别由单请求确定）与 0→1→2→3→0 回绕。每次仲裁在 t 拍采样，t+1 起查询各候选 src_vline，t+2
    接收 io_spec_N 判断哪个槽写入。请求通道固定为 0=install、1=lane0训练、2=lane1训练、3=lane2训练；事件为 posedge 单拍有效，无握手/背压。
  expected: 已知 lastGrant 后，从 lastGrant 之后的下一个通道起按 0→1→2→3→0 选首个有效请求（如 lastGrant=1 且集合 {0,1,2,3} 时选 2）；仅当存在授权（任一请求有效）时 lastGrant
    更新为被选中通道；无授权拍保持 lastGrant 不变；已有槽刷新不进入仲裁、落选不移动 lastGrant；授权写入与选择同拍，下一拍仲裁使用更新后的 lastGrant。获胜槽唯一匹配（io_spec=0），其他请求槽无匹配（io_spec=1）。
  oracle: 独立轮转函数按已知 lastGrant 与固定通道顺序 0=install,1=lane0,2=lane1,3=lane2 计算预期获胜通道与下一状态（MT-REQ-016，inferred，待 owner 确认，design/MissTrack.md#7.8/#7.9）；用固定优先级或从
    lastGrant 自身开始的错误规则作负对照，确认样本能区分。
  completion: 覆盖 4 个起始 lastGrant、全/部分请求集合、回绕、无授权保持、刷新/落选不移动；每次授权后查询所有候选槽，逐拍比较 io_spec 并逐次确认获胜槽与预期通道一致；结清所有查询并记录 owner 确认残余。
```
