
# MissTrack 静态候选审查

## 逐源与待确认事项

本阶段对照 `ut_project/docs/spec/design/MissTrack.md` 对四份已盘点 RTL 来源逐文件完成静态审阅，并基于当前签名全量 `results/20261225T121106Z-0350c0b9`（26/26 PASS）对候选逐项做动态复核：仅对已有真实运行原件可覆盖的项引用 run/nodeid，其余写明缺失证据、下一实验或出域承接。生成 RTL `MissTrack/MissTrack.sv` 与 Chisel 源码 `MissTrack/MissTrack.scala` 的事件过滤、同槽合并、唯一匹配查询、表维护、victim 选择、clear 与异步复位语义逐项对应；`RRArbiter4_MissTrackEntry.sv` 的轮转组合逻辑本身正确，但 `lastGrant` 无复位/清除路径；`DCacheWrapper.scala` 的连接整体符合设计规格，但 invalidate 的 idx 编码来源与 tagWrite/metaWrite 载荷来源存在集成疑点。与旧版 `design__functional-points-miss-track.md` 的 entry schema、paddr、多匹配、合并键、age 替换与 retained 语义冲突保持两侧证据；当前候选状态为 6 项 `unconfirmed`、4 项 `out-of-domain`，无 `rtl` 或 `ruled-out` 候选。

```yaml
kind: static_review
dut: "MissTrack"
candidates:
- id: S-ARB-1
  source: MissTrack/RRArbiter4_MissTrackEntry.sv
  line: 86
  hypothesis: RRArbiter4 的 lastGrant 寄存器在复位或 clear 时均无初始化/清除路径，且 initial 仅依赖 RANDOMIZE_REG_INIT；合法触发为释放 reset 后同拍出现 ≥2 个不同槽新事件且
    !io_clear，首次获胜通道在 4-state 仿真可能为 X、默认 2-state Verilator 可能固定为 0，且复位不恢复确定性。
  status: unconfirmed
  evidence: 静态确认 MissTrack.scala:74/154-158 与 RRArbiter4_MissTrackEntry.sv:86-98 中 lastGrant 无复位/clear 路径，initial 104-112
    仅 RANDOMIZE_REG_INIT 下随机。动态证据：签名全量 results/20261225T121106Z-0350c0b9 中 tests/test_basic_api.py::test_mt_sc_011_post_reset_multi_candidate_open_set（MT-SC-011）PASS，复位释放后同拍
    4 个不同槽新事件仅 1 个进入请求集合；tests/test_basic_api.py::test_mt_sc_015_async_reset_clears_table_and_state（MT-SC-015）PASS，先单通道训练固定
    lastGrant=1，异步复位后同拍通道0/2竞争仍选通道2（lane1），说明 lastGrant 未被复位清 0；test_mt_sc_016_round_robin_known_last_grant（MT-SC-016）PASS
    验证已知 lastGrant 轮转。缺失：复位后初始 lastGrant 的独立要求/设计 owner 裁决，以及 4-state 仿真下 X 态证据（当前 Verilator 2-state 无法观察 X）。下一实验：请 owner
    确认 lastGrant 复位/初始态要求；如要求确定初值或需验证 X 传播，使用支持 4-state 的仿真器或带 RANDOMIZE_REG_INIT 的构建复跑复位后多候选对照。
- id: S-MULTI-1
  source: MissTrack/MissTrack.scala
  line: 118
  hypothesis: 同一 src_vline 存在 ≥2 个有效表项时 s0Resident 被强制为 0，下一拍 io_spec=1；合法触发为同一 vaddr 以不同 one-hot way 分别 install 形成两条同 src_vline
    表项后发起 s0 查询。该 RTL 行为与旧功能点 MT-FP-005 的“multi 时 valid=0（既不命中也不放行）”冲突。
  status: unconfirmed
  evidence: 静态确认 MissTrack.scala:114-118 中 s0Resident 仅在唯一匹配时置 1（PopCountAtLeast(...,2) 抑制），多匹配时 s0Resident=0。动态证据：签名全量 results/20261225T121106Z-0350c0b9
    中 tests/test_basic_api.py::test_mt_sc_004_multi_match_observation（MT-SC-004）PASS，捕获 stdout 记录 lane0/1/2 在两条同 src_vline
    表项查询后 io_spec 均为 1；随后 invalidate way0 后查询为唯一匹配 io_spec=0，再 invalidate way1 后为空表 io_spec=1。缺失：设计 owner 对多匹配语义的独立裁决（RTL
    候选 io_spec=1 与旧 MT-FP-005 valid=0 冲突，design/MissTrack.md MT-REQ-004 仍 open），无 confirmed oracle。下一动作：请 owner 确认多匹配期望，确认后按选定侧补断言并更新
    MT-SC-004 结果域；当前仅保留实际观察，不写 PASS/FAIL。
- id: S-RETAIN-1
  source: MissTrack/MissTrack.scala
  line: 122
  hypothesis: s1Sampled 每拍取 s0_valid，s0_valid=0 时下一拍 s1Sampled=0、io_spec=0，不存在旧功能点 MT-FP-009 的 retained 气泡复用；合法触发为先有效查询再令
    s0_valid=0 一拍。若消费者依赖气泡拍 retained 结果，当前 RTL 会输出 0 而非上一次结果。
  status: unconfirmed
  evidence: 静态确认 MissTrack.scala:121-123 中 s1Resident=RegNext(s0Resident)、s1Sampled=RegNext(s0_valid)，io_spec=!s1Resident
    && s1Sampled && !io_clear，无 retained 复用。动态证据：签名全量 results/20261225T121106Z-0350c0b9 中 tests/test_basic_api.py::test_mt_sc_005_bubble_then_recovery_query（MT-SC-005）PASS，lane0/1/2
    的 s0_valid 1→0→1 序列中气泡拍后一拍 io_spec 均断言为 0，恢复查询按命中/未命中返回。缺失：设计 owner 对气泡拍是否应保留旧结果的独立裁决（MT-REQ-005 open，与旧 MT-FP-009 retained
    描述冲突），无 confirmed oracle。下一动作：请 owner 确认 retained 语义，确认后为气泡拍与恢复拍补充独立 expected 并更新 MT-SC-005。
- id: S-PADDR-1
  source: MissTrack/MissTrack.scala
  line: 115
  hypothesis: 表项仅保存 src_vline（vaddr[49:6]）并按完整虚行匹配，不保存或比较 paddr block；旧功能点 MT-FP-004 要求唯一匹配项且 paddr block 相同才算命中、不同 paddr
    block 应输出 candidate=1。合法触发为同一 vaddr 在翻译/上下文变化后对应不同 paddr block 时再次 s0 查询，当前 RTL 仍按同 src_vline 判为 resident（io_spec=0）。
  status: out-of-domain
  evidence: 当前 MissTrack 顶层无 paddr 端口（MissTrack.sv:46-74；design/MissTrack.md#7.1），表项仅 {valid,idx,src_vline,way_index}（MissTrack.scala:47-52），匹配键仅为完整虚行
    vaddr[49:6]（MissTrack.scala:114-118），因此 paddr block 比较不属本层接口/职责；旧 MT-FP-004 来自与当前 RTL 版本冲突的旧功能点文档（design/MissTrack.md#2/#7.5），当前
    DUT 端口无法构造 paddr 差异动态激励。承接范围：翻译/上下文变化后的失效由上游 DCacheWrapper/MainPipe 通过 io_invalidate（idx/way）或上层合同处理；是否扩展 MissTrack 接口需设计
    owner 裁决。未做动态实验因本层无 paddr 输入，且不声称系统已排除 paddr 需求。
- id: S-MERGE-1
  source: MissTrack/MissTrack.scala
  line: 77
  hypothesis: 同拍事件合并键 sameSlot 使用 (idx, way_index)，而旧功能点 MT-FP-007 按同 line（idx+block）合并；合法触发为同拍 install 与某 lane s2 训练具有相同
    vaddr 但不同 one-hot way（同 idx、不同 way_index），当前 RTL 不会互相遮蔽而可能分别刷新/竞争插入两个槽，旧合同期望只产生一次同 line 更新。
  status: unconfirmed
  evidence: 静态确认 MissTrack.scala:76-77 的 sameSlot 使用 (idx, way_index) 相等，132-135 仅遮蔽同槽后续事件。现有动态证据：签名全量 results/20261225T121106Z-0350c0b9
    中 tests/test_basic_api.py::test_mt_sc_008_same_slot_priority_and_distinct_slots（MT-SC-008）PASS，验证同槽 install>lane0>lane1>lane2
    与不同槽互不遮蔽；test_mt_sc_004_multi_match_observation（MT-SC-004）PASS，验证同 vaddr 不同 way 分拍 install 可形成两条同 src_vline 表项；但尚无同拍 install
    way0 + s2 way1 同 vaddr 的定向样本。缺失：合并键 (idx,way_index) 对旧 MT-FP-007 同 line 合并的独立 owner 裁决，以及该同拍不同 way 组合的动态观察。下一实验：在 owner
    确认合并键后，驱动同拍 install way0 与 lane s2 way1（相同 vaddr、不同 way_index），随后分别查询两槽与对照行，确认当前 RTL 的落选/插入行为并与旧合同期望并列记录。
- id: S-VICTIM-1
  source: MissTrack/MissTrack.scala
  line: 166
  hypothesis: 满表插入的 victim 由 nextVictim 轮转指针选择，而旧功能点 MT-FP-008 要求 age 最老项（age 相同最低索引）替换；合法触发为填满 16 个有效槽后再插入第 17 个新槽，当前 RTL
    会替换 nextVictim 指向项而非 age 最老项。
  status: out-of-domain
  evidence: 当前 RTL 表项无 age 字段（MissTrack.scala:47-52），victim 由 maintained 无效槽最低索引优先、否则 nextVictim 轮转选择（MissTrack.scala:160-172；MissTrack.sv:751-789），旧
    MT-FP-008 的 age/最老替换属于版本冲突的旧功能点（design/MissTrack.md#2/#7.5、MT-REQ-012 为 inferred）。动态证据：签名全量 results/20261225T121106Z-0350c0b9
    中 tests/test_basic_api.py::test_mt_sc_012_victim_selection_and_wraparound（MT-SC-012）PASS，验证最低无效槽、满表 nextVictim 轮转、15→0
    回绕、clear 后指针归零与刷新不动指针；仅证明当前 RTL 的 nextVictim 策略，不构成旧 age 需求的证明。承接范围：替换策略是否符合系统预期由设计 owner 确认；若需 age 策略属接口/结构变更，不属当前 RTL
    观察域。
- id: S-CLEAR-1
  source: MissTrack/MissTrack.scala
  line: 122
  hypothesis: io_clear=1 当拍若 s0_valid=1，s1Resident 因 !io.clear 被强制为 0 但 s1Sampled 仍捕获 s0_valid=1；下一拍 io_clear=0 时 io_spec=1。合法触发为
    t 拍 clear=1 且 s0_valid=1、t+1 拍 clear=0。若 clear 意在抑制在途查询的推测输出，该拍查询在下一拍仍会放行 spec。
  status: unconfirmed
  evidence: 静态确认 MissTrack.scala:118/121-123 中 s0Resident 含 !io.clear，而 s1Sampled=RegNext(q.s0_valid) 不含 clear 门控，因此 clear
    拍 s0_valid=1 时下一拍 clear=0 可输出 io_spec=1。动态证据：签名全量 results/20261225T121106Z-0350c0b9 中 tests/test_basic_api.py::test_mt_sc_014_clear_gating_blocking_and_suppression（MT-SC-014）PASS，clear=1
    且 lane2 s0_valid=1 的下一拍断言 response==(0,0,1)，确认当前 RTL 行为；design/MissTrack.md MT-REQ-014/MT-SC-014 将 clear 拍 s0_valid 捕获时序记为
    inferred 期望。缺失：设计 owner 对 clear 是否应抑制在途查询下一拍输出的独立签核（无 confirmed 依据）。下一动作：请 owner 确认 clear 拍查询语义；若要求下一拍仍抑制则需修订 RTL/规格，否则将现有
    MT-SC-014 观察提升为确认期望。
- id: S-INSTALL-CLEAR-1
  source: MissTrack/MissTrack.scala
  line: 101
  hypothesis: install 事件形成条件不含 !previousClear，而 s2 训练含 !previousClear；合法触发为 t 拍 io_clear=1、t+1 拍 io_clear=0 且 io_install_valid=1（one-hot
    way），该 install 仍可刷新/插入表项。若 clear 后应保守抑制所有错误前在途事件，install 是未被覆盖的复活路径。
  status: unconfirmed
  evidence: 静态确认 MissTrack.scala:101-103 的 install 事件条件仅检查 valid、one-hot way 与同拍 overlaps(io.invalidate)，不含 !previousClear；而
    s2 训练条件 110-112 含 !previousClear。现有动态证据：签名全量 results/20261225T121106Z-0350c0b9 中 tests/test_basic_api.py::test_mt_sc_006_install_accept_filter_and_clear（MT-SC-006）PASS
    覆盖同拍 clear 阻塞插入及 clear 后（间隔拍）install 可用；test_mt_sc_014_clear_gating_blocking_and_suppression（MT-SC-014）PASS 覆盖 clear 下一拍
    s2 训练抑制；两者均未覆盖 t 拍 clear=1、t+1 拍 clear=0 立即 install_valid=1 的相邻拍组合。缺失：clear 后下一拍 install 是否应被抑制的独立 owner 裁决及该定向动态观察。下一实验：构造
    t clear=1（无 install）、t+1 install_valid=1/one-hot way、t+2 查询目标与对照行，记录当前 RTL 是否插入/刷新并与 owner 确认的 clear 后事件窗口对照。
- id: S-WRAP-IDX-1
  source: MissTrack/DCacheWrapper.scala
  line: 1459
  hypothesis: wrapper 将 invalidate.bits.idx 固定连接为 metaWrite.bits.idx，而 MissTrack 表项 idx 由 get_dcache_idx(vaddr) 的 XOR 折叠编码产生；若
    metaWrite.bits.idx 的位段/哈希约定与 get_dcache_idx 不同，合法真实写失效将无法匹配对应表项，旧行在表中残留。
  status: out-of-domain
  evidence: MissTrack DUT 构建仅含 MissTrack.sv 与 RRArbiter4_MissTrackEntry.sv（MissTrack/filelist.f），DCacheWrapper.scala 属上游集成层；wrapper
    将 invalidate.bits.idx 直接连 metaWrite.bits.idx（DCacheWrapper.scala:1459），而 MissTrack 表项 idx 来自 get_dcache_idx(vaddr) 的 XOR
    折叠（MissTrack.scala:93、MissTrack.sv:154-184）。当前工作区无 MainPipe/metaWrite 定义可确认两编码一致（design/MissTrack.md#7.5 保持 open），DUT
    级测试直接驱动 io_invalidate_bits_idx，无法验证 wrapper 连接。承接范围：DCacheWrapper/MainPipe 集成验证或设计 owner 确认 metaWrite.bits.idx 与 get_dcache_idx
    编码一致。下一动作：取得 MainPipe metaWrite.bits.idx 生成式或构造 wrapper 级定向地址比较；未做动态实验，不称系统已排除该集成风险。
- id: S-WRAP-TAG-1
  source: MissTrack/DCacheWrapper.scala
  line: 1457
  hypothesis: invalidate.valid 可由 tagWrite.fire 单独置位，但 invalidate.bits.idx/way 始终取 metaWrite.bits.idx/way_en；合法触发为 tagWrite.fire=1
    且 metaWrite.fire=0（若两握手可分离），此时送往 MissTrack 的失效地址/掩码可能不对应本次 tag 写事务，导致错误失效或漏失效。
  status: out-of-domain
  evidence: MissTrack DUT 构建仅含 MissTrack.sv 与 RRArbiter4_MissTrackEntry.sv（MissTrack/filelist.f），DCacheWrapper.scala 属上游集成层；wrapper
    的 invalidate.valid = tagWrite.fire || (metaWrite.fire && !metaWrite.bits.meta.coh.isValid())，而 bits.idx/way 始终取 metaWrite.bits.idx/way_en（DCacheWrapper.scala:1453-1460），注释声称两握手属同一
    MainPipe s3 事务但当前工作区无 MainPipe 源码独立确认。合法触发 tagWrite.fire=1 且 metaWrite.fire=0（若可分离）无法在 DUT 顶层构造。承接范围：DCacheWrapper/MainPipe
    集成验证或设计 owner 确认两握手耦合关系。下一动作：取得 MainPipe tag_write/meta_write 的 fire 关系或 wrapper 级断言/波形观察；未做动态实验，不称系统已排除该集成风险。
sources:
- path: MissTrack/MissTrack.sv
  review: 逐段核对生成 RTL：端口 46-74 与设计规格一致（3 lane、install/invalidate/clear、3×1-bit io_spec）；事件生成 148-313 检查 install/s2 one-hot、同拍/上一拍
    invalidate 重叠过滤、previousClear 与同槽 canonical 优先级；s0 匹配与唯一匹配判断 571-702、1087-1169 及 io_spec 1398-1400 逐 lane 核对，唯一匹配抑制、无匹配放行、多匹配放行与
    clear 组合抑制均与 Chisel 源码一致；维护刷新、victim 选择、nextVictim 更新与 RRArbiter4 实例 703-811、891-1082、1170-1176、1351-1397 逐项核对；异步复位 812-888
    清空 entries/previous*/s1/nextVictim，RRArbiter lastGrant 未接复位；initial 1269-1345 与复位分支一致。未发现生成 RTL 与 Chisel 语义偏离；静态疑点集中在多匹配、clear
    拍查询、RR 初始态、替换策略与 clear 后 install，见 candidates。
- path: MissTrack/MissTrack.scala
  review: 逐行核对 Chisel 源码 74-194：entries 16 项 {valid,idx,src_vline,way_index}，无 paddr/pending/mshr_id/age；makeEntry/get_dcache_idx/OHToUInt
    与生成 RTL 一致；4 路事件（install+3 条 s2 训练）过滤条件、canonical 同槽合并、maintained 刷新、单端口 RR 插入、victim 最低空槽优先+nextVictim 轮转、clear/reset
    行为与生成 RTL 逐项对应。额外观察：line 173 的 assert(nextVictim < cfg.missTrackEntries.U) 未出现在生成 MissTrack.sv 中（当前 4-bit nextVictim 对
    16 项恒真，仅记录生成流程未保留该断言）。与旧功能点 MT-FP-001/002/004/005/007/008/009 在 schema、paddr、多匹配、合并键、age、retained 上存在版本冲突，相关怀疑列为 candidates。
- path: MissTrack/RRArbiter4_MissTrackEntry.sv
  review: 逐行核对 46-122：4 通道 RR 组合选择 87-94 在 lastGrant=0..3 下均按 0→1→2→3→0 顺序选择首个有效请求并回绕；io_out_valid 由所选输入 valid 产生，bits 由 choice
    多路选择；lastGrant 仅在有授权时于 posedge 更新 95-98；寄存器 86 无复位、无 clear 清除路径，initial 104-112 仅在 RANDOMIZE_REG_INIT 下随机初始化。静态候选 S-ARB-1
    记录复位后首次多候选不确定；未发现其他组合逻辑偏差。
- path: MissTrack/DCacheWrapper.scala
  review: 核对配置 74-80（enMissTrack=true、missTrackEntries=16、missTrackHashBits=5 当前 RTL 无消费者）与 wrapper 连接 1433-1469：delayedInstall/delayedClear
    各经一拍 RegNext；misstrack.io.loads 逐 lane 接 ldu.io.mtrack，io.spec 回接 ldu.io.specmiss；invalidate.valid 由 tagWrite.fire 或 metaWrite.fire&&!meta.coh.isValid()
    产生，bits.idx/way 固定取 metaWrite.bits.idx/way_en。整体连接与设计规格 7.3 一致，但 idx 编码对齐与 tagWrite/metaWrite 载荷来源存在静态疑点 S-WRAP-IDX-1、S-WRAP-TAG-1；missTrackHashBits=5
    作为旧 hash 版本残留线索记录。
```

## 动态复核结果

当前签名全量：`results/20261225T121106Z-0350c0b9`（`tests/test_basic_api.py` 16 个场景节点 + 契约/自检节点共 26 PASS，0 FAIL/ERROR/UNCERTAIN；该全量 `waveforms=[]`，本阶段未声明任何 `rtl` 根因，因此不引用波形窗口）。逐项复核结论如下：

| 候选 | 状态 | 现有动态依据/原件 | 缺失证据与下一步 |
|---|---|---|---|
| S-ARB-1 | unconfirmed | `results/20261225T121106Z-0350c0b9`：`tests/test_basic_api.py::test_mt_sc_011_post_reset_multi_candidate_open_set` PASS（复位后同拍 4 请求仅 1 个进入集合）；`tests/test_basic_api.py::test_mt_sc_015_async_reset_clears_table_and_state` PASS（固定 lastGrant=1 后异步复位，通道0/2竞争选通道2）；`tests/test_basic_api.py::test_mt_sc_016_round_robin_known_last_grant` PASS | 缺 owner 对复位/初始 lastGrant 的独立要求及 4-state X 证据；下一实验：确认要求后以 4-state 仿真或 RANDOMIZE_REG_INIT 构建复跑复位后多候选 |
| S-MULTI-1 | unconfirmed | 同上全量 `tests/test_basic_api.py::test_mt_sc_004_multi_match_observation` PASS，捕获 stdout 记录三 lane 对双同 src_vline 表项均输出 io_spec=1；invalidate 单 way 后唯一命中 0、再 invalidate 后 miss 1 | 缺 owner 对多匹配语义（RTL 1 vs 旧 MT-FP-005 valid=0）裁决；确认后补断言并更新 MT-SC-004 |
| S-RETAIN-1 | unconfirmed | 同上全量 `tests/test_basic_api.py::test_mt_sc_005_bubble_then_recovery_query` PASS，三 lane 的 s0_valid 1→0→1 气泡拍后一拍 io_spec=0，恢复查询正常 | 缺 owner 对 retained 气泡语义裁决（MT-REQ-005 open）；确认后补独立 expected |
| S-PADDR-1 | out-of-domain | 顶层无 paddr 端口（MissTrack.sv:46-74），表项无 paddr（MissTrack.scala:47-52），匹配键仅 vaddr[49:6]；旧 MT-FP-004 属版本冲突旧文档（design/MissTrack.md#2/#7.5） | 承接：翻译/上下文变化失效由上游 DCacheWrapper/MainPipe 经 io_invalidate 或上层合同处理；接口是否扩展由 owner 裁决；本层无法构造动态激励 |
| S-MERGE-1 | unconfirmed | 同上全量 `tests/test_basic_api.py::test_mt_sc_008_same_slot_priority_and_distinct_slots` PASS（同槽优先级/不同槽不遮蔽）及 `tests/test_basic_api.py::test_mt_sc_004_multi_match_observation` PASS（同 vaddr 不同 way 分拍可成两表项）；尚无同拍 install way0+s2 way1 样本 | 缺 owner 对合并键 (idx,way_index) 的裁决及该同拍不同 way 定向观察；下一实验按候选 evidence 构造并查询两槽 |
| S-VICTIM-1 | out-of-domain | 当前 RTL 无 age 字段（MissTrack.scala:47-52），victim 为最低无效槽优先/否则 nextVictim 轮转（MissTrack.scala:160-172）；同上全量 `tests/test_basic_api.py::test_mt_sc_012_victim_selection_and_wraparound` PASS 验证当前 nextVictim/回绕/clear/刷新行为 | 旧 MT-FP-008 age 策略属旧版本出域需求；承接：owner 确认替换策略，若需 age 属接口/结构变更 |
| S-CLEAR-1 | unconfirmed | 同上全量 `tests/test_basic_api.py::test_mt_sc_014_clear_gating_blocking_and_suppression` PASS，clear=1 且 lane2 s0_valid=1 下一拍断言 response=(0,0,1)；当前 MT-REQ-014 将此时序记为 inferred | 缺 owner 对 clear 是否抑制下一拍在途查询输出的签核；确认后决定修订 RTL/规格或提升期望 |
| S-INSTALL-CLEAR-1 | unconfirmed | 同上全量 `tests/test_basic_api.py::test_mt_sc_006_install_accept_filter_and_clear` PASS（同拍 clear 阻塞、clear 后间隔拍 install 可用）与 `tests/test_basic_api.py::test_mt_sc_014_clear_gating_blocking_and_suppression` PASS（下一拍 s2 抑制）；未覆盖 t clear=1、t+1 立即 install | 缺 owner 对 clear 后下一拍 install 是否抑制的裁决及定向观察；下一实验构造 t clear、t+1 install、t+2 查询目标/对照 |
| S-WRAP-IDX-1 | out-of-domain | DUT 构建仅含 MissTrack.sv 与 RRArbiter4_MissTrackEntry.sv；wrapper 在 DCacheWrapper.scala:1459 直连 metaWrite.bits.idx，当前无 MainPipe/metaWrite 定义确认编码一致（design/MissTrack.md#7.5 open） | 承接：DCacheWrapper/MainPipe 集成验证或 owner 确认 idx 编码；下一动作取 MainPipe 生成式或 wrapper 级定向比较 |
| S-WRAP-TAG-1 | out-of-domain | DUT 构建仅含 MissTrack.sv 与 RRArbiter4_MissTrackEntry.sv；wrapper 在 DCacheWrapper.scala:1453-1460 以 tagWrite.fire 或 metaWrite.fire 产生 valid，bits 恒取 metaWrite；无 MainPipe 源码确认两握手耦合 | 承接：DCacheWrapper/MainPipe 集成验证或 owner 确认 fire 关系；下一动作取 MainPipe 握手关系或 wrapper 级断言/波形 |

## 后续实验

1. 设计 owner 裁决与确认（S-ARB-1、S-MULTI-1、S-RETAIN-1、S-CLEAR-1）：确认复位/初始 lastGrant、多匹配、retained 气泡与 clear 拍查询语义；S-ARB-1 如需确认 X/初值，使用 4-state 仿真或 RANDOMIZE_REG_INIT 构建复跑。
2. 待补定向实验（S-MERGE-1、S-INSTALL-CLEAR-1）：在 owner 确认合并键/clear 后事件窗口后，分别构造同拍 install way0 + s2 way1 同 vaddr、以及 t clear=1 后 t+1 立即 install 的合法序列，查询目标与对照行并逐拍比较。
3. 出域承接（S-PADDR-1、S-VICTIM-1、S-WRAP-IDX-1、S-WRAP-TAG-1）：paddr/age 属旧版本或上游接口问题；wrapper idx 编码与 tagWrite/metaWrite 耦合需在 DCacheWrapper/MainPipe 集成层取证，当前 DUT 层未宣称系统级排除。

以上动态复核只引用当前签名全量 `results/20261225T121106Z-0350c0b9` 的既有原件，未新增仿真、未改写任何候选为 `rtl` 或 `ruled-out`，也不以静态审阅或文档更新代替硬件验收。
