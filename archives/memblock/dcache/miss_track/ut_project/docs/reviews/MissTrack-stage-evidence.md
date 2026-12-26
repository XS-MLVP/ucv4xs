
# MissTrack 分阶段复核证据

## 来源与范围

本文件记录用例复核（refine_tests）、随机策略、功能覆盖与原生覆盖核对。当前签名全量运行：results/20261225T123530Z-f9f74f5b（31/31 PASS，full_selection=true）。refine_tests 条目保留其原始复核运行 results/20261225T121106Z-0350c0b9（26/26 PASS），random 条目保留 results/20261225T123202Z-2e6b7691（31/31 PASS），line_coverage 条目对应当前全量 results/20261225T123530Z-f9f74f5b。以下复核基于对应运行的 cases.json、functional-coverage.json、manifest.json 及实际源码与规格。

```yaml
kind: stage_evidence
dut: MissTrack
reviews:
  refine_tests:
    run: results/20261225T121106Z-0350c0b9
    source: ut_project/docs/spec/verification/MissTrack.md
    observation: >-
      已逐条对照 design/MissTrack.md 的 16 条要求/检查点与 verification/MissTrack.md 的 MT-SC-001..016，
      核对现有 tests/test_basic_api.py 的合法输入、采样相位（t 拍上升沿采样输入、t+1 拍比较 io_spec_0..2）、
      独立模型 expected（checker.py 仅由输入历史推导，不读取 DUT 内部 entries/nextVictim/lastGrant/filterHit）
      与完成义务（每个已接受 s0 查询在 t+1 比较并 settle，finish 检查 pending_queries=()）。
      本轮修复功能覆盖采样链路：env.py 在 checker.check_and_advance 通过后调用 CoverageSampler
      对同一快照采样（checked=True），coverage.py 的 5 个正式组在签名全量中全部采集，功能覆盖 100%
      （interface/query/events/table/lifecycle 五组均 goal_met=true，无零计数 bin）。
      复核并补齐缺失必验行为：MT-SC-001 增加 [47:12] XOR 折叠位段查询；MT-SC-003 增加命中响应被
      io_clear 组合抑制（3 lane）；MT-SC-005 补齐 lane1/lane2 的 s0_valid 1->0->1 气泡与恢复查询；
      MT-SC-006/007 增加非 one-hot install/s2 way（多 bit 与全 0）边界探针及 clear 同拍 s2 训练，
      均在独立模型比较下确认无副作用（这些结果的 producer 可达性仍按规格保持 gap/open）；
      MT-SC-008 增加 lane1 优先于 lane2 的同槽竞争；MT-SC-009 增加刷新与不同 way invalidate 同拍；
      MT-SC-012 增加 15->0 victim 回绕与刷新不动指针；MT-SC-013 增加同 idx 非匹配 way 掩码 no_match；
      MT-SC-015 增加异步复位后 lastGrant 保留的多候选观察（仅观察证据，MT-REQ-011 仍 open）；
      MT-SC-016 增加 lastGrant=1/2/3 的全四通道仲裁与回绕样本。
      功能覆盖模型同步修正采样语义：多匹配与气泡增加明确分类、增加不适用分类 bin、修正不可达的
      lane2 priority_winner 与旧文档期望 bin，未降低 goal、未删除可达必验 bin、未放宽断言。
    next_action: >-
      保持当前签名全量证据；仍未验证/未确认范围继续按规格披露：MT-REQ-004 多匹配语义 open
      （RTL 候选 io_spec=1 与旧 MT-FP-005 valid=0 冲突）、MT-REQ-005 无 retained 气泡 open、
      MT-REQ-011 复位后初始 lastGrant 未知与复位保持为 open 观察、MT-REQ-016 轮转顺序为 inferred
      待 owner 确认；非 one-hot way 的 producer 可达性、上游 invalidate.bits_idx 与 get_dcache_idx
      约定、缺少独立签核规格保持 open；OBS-002..005 内部字段未导出仅能经后续 io_spec 间接推断，
      不作为 expected。上述项未写 confirmed PASS，矩阵保持 gap/open。
  random:
    source: ut_project/docs/spec/verification/MissTrack.md
    observation: 按 verification/MissTrack.md 的 16 个已声明场景逐项判断随机是否增加输入、历史或组合空间。对 5 个存在大空间或历史组合的场景（MT-SC-001 地址位段/way/lane 组合、MT-SC-002
      混合事件历史、MT-SC-012 victim/nextVictim 槽历史、MT-SC-013 invalidate 掩码与训练抑制窗口、MT-SC-016 RR 请求子集序列）新增真实 DUT 约束随机节点（tests/test_random_scenarios.py，均带
      @pytest.mark.random 与 @pytest.mark.scenario）。任务 seed=871277 的定向运行（5/5 PASS）已合批发布为当前签名全量 results/20261225T123202Z-2e6b7691：31/31
      PASS（26 原有 + 5 随机），0 FAIL/ERROR/UNCERTAIN，full_selection=true；5 个随机节点 declared_native_seed=871277 与 requested_seed 一致，roles
      含 random，真实 DUT 类 DUTMissTrack 注册齐全，且所有周期由 checker.py 独立参考模型逐拍比较，查询义务经 receive/finish 结清。其余 11 个场景因结果域有限可穷举、或语义 open/inferred
      无独立 oracle、或仅由 MT-SC-002 随机混合历史覆盖而标记 not-applicable 并给出逐项理由。说明：DUTMissTrack 原生构造器无 seed 参数，root fixture 通过 record_property('toffee_ut_seed',
      requested_seed) 声明任务 seed，并以该值构造 random.Random 驱动随机激励；声明的 seed 与请求值一致，但不宣称原生 argv seed 生效。
    next_action: 保持当前签名全量与 seed 接线；后续 RTL/测试/环境变更后按任务 seed 871277 重跑受影响的随机节点并重新对账。MT-REQ-004/005/011/016 等 open/inferred 语义与 directed
      边界样本仍按验证规格保持，不由随机替代独立 expected。
    strategies:
    - scenario: MT-SC-001
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mt_sc_001_address_fields_ways_and_lanes
    - scenario: MT-SC-002
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mt_sc_002_mixed_history_against_independent_model
    - scenario: MT-SC-003
      status: not-applicable
      reason: 唯一匹配/无匹配/clear 门控 × 3 lane 的结果域有限，定向 test_mt_sc_003 已逐 lane 覆盖并断言响应；随机不增加合法输入或结果域等价类。
    - scenario: MT-SC-004
      status: not-applicable
      reason: MT-REQ-004 多匹配语义 open（RTL 候选 io_spec=1 与旧 MT-FP-005 valid=0 冲突），定向 test_mt_sc_004 已记录实际观察；缺独立 oracle，随机不能替代 owner
        确认。
    - scenario: MT-SC-005
      status: not-applicable
      reason: s0_valid 1→0→1 气泡/恢复是固定 3 拍序列，定向 test_mt_sc_005 已覆盖 lane0..2；随机不产生新的合法历史类，retained 语义仍 open。
    - scenario: MT-SC-006
      status: not-applicable
      reason: install 接受/非 one-hot 忽略/同拍重叠 invalidate 过滤/clear 阻塞是有限分支，定向 test_mt_sc_006 已逐分支构造目标与对照查询；随机只会重复同一等价类。
    - scenario: MT-SC-007
      status: not-applicable
      reason: s2 训练合法/one-hot 违例/上一拍 clear/同拍与上一拍 invalidate 抑制是有限条件分支，定向 test_mt_sc_007 已逐项覆盖 3 lane；随机交叉由 MT-SC-002 混合历史补充。
    - scenario: MT-SC-008
      status: not-applicable
      reason: 4 通道同槽 canonical 优先级（install>lane0>lane1>lane2）与不同槽独立是有限顺序关系，定向 test_mt_sc_008 已覆盖全部两两优先级及不同槽样本；随机无新增等价类。
    - scenario: MT-SC-009
      status: not-applicable
      reason: 刷新只更新 src_vline、同拍 invalidate 优先、刷新不占插入端口是有限分支，定向 test_mt_sc_009 已逐项覆盖旧行/新行/对照查询；随机不增加结果域。
    - scenario: MT-SC-010
      status: not-applicable
      reason: 单候选插入、多候选落选丢弃不排队、同拍 clear 阻塞是有限结果域，定向 test_mt_sc_010 已覆盖并确认落选后续不可见；随机无新增组合类。
    - scenario: MT-SC-011
      status: not-applicable
      reason: 复位后初始 lastGrant 为 open（MT-REQ-011），仅开放集合不变量（获胜者属于请求集合、至多一次插入）可断言；定向 test_mt_sc_011 已覆盖 4 通道竞争，子集空间小且无固定初始优先级 oracle。
    - scenario: MT-SC-012
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mt_sc_012_victim_and_next_victim_history
    - scenario: MT-SC-013
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mt_sc_013_invalidate_masks_and_training_suppression
    - scenario: MT-SC-014
      status: not-applicable
      reason: 单拍/连续 clear、当前拍 io_spec 组合抑制、clear 拍 s0 捕获与下一拍 s2 抑制、同拍 install 阻塞均为有限分支，定向 test_mt_sc_014 已逐项覆盖；随机 clear 交叉由
        MT-SC-002 混合历史补充。
    - scenario: MT-SC-015
      status: not-applicable
      reason: 异步 reset 清空 entries/s1/previous/nextVictim 且非时钟沿置高与保持复位等价，定向 test_mt_sc_015 已覆盖非沿断言、释放后空表查询与再 install；reset 后状态唯一，随机不增加结果域。
    - scenario: MT-SC-016
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mt_sc_016_round_robin_request_subsets
  line_coverage:
    run: results/20261225T123530Z-f9f74f5b
    source: ut_project/docs/spec/design/MissTrack.md#1
    observation: 当前签名全量 31/31 PASS（full_selection=true）。已核对原生 line/branch/toggle 计数：line 432/434=99.54%、branch 40/40=100%、toggle
      2283/2283=100%，均达到配置阈值（line 99、branch 99、toggle 90）。上一全量 results/20261225T123202Z-2e6b7691 的 40 个 MissTrack.sv line 零点与
      8 个 branch 零点源自 entries_8..15 已有槽刷新路径未覆盖；本批扩展 MT-SC-009 填满16槽并逐槽刷新 slot8..15（交替 install/s2），定向 run results/20261225T123516Z-cae17769
      经 CoverageInfo(view=delta) 证实 40 line + 8 branch 全部新命中且保持既有命中，随后当前全量复核一致。当前仅剩 MissTrack_top.sv lines 75-76 两个 line 零点。
    next_action: 保留当前签名全量与计数；MissTrack_top.sv 75-76 为生成仿真 wrapper 的 DPI-C finish 回调，不属设计 RTL 行为范围，按独立来源登记 justified。若 RTL/测试/构建或配置变化，重新建立全量并按原生零点重新审阅。
    uncovered:
    - metric: line
      build: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
      source: /home/piyan/XS/workspace/output/task-000004/workspace/ut_project/dut/MissTrack/MissTrack_top.sv
      line: 75
      status: justified
      reason: MissTrack_top.sv 75-76 为生成验证 wrapper（不在 design/MissTrack.md#1 登记的 DUT RTL 输入清单中）的 export DPI-C function finish_PfBDHPcThax
        及其 $finish 回调体；仅由仿真收尾控制从外部调用，不对应 MissTrack 顶层任何端口或状态路径，合法 DUT 激励无法使其执行。依据 ut_project/docs/spec/design/MissTrack.md#1
        的 DUT 顶层与 RTL 输入范围，以及 MissTrack_top.sv lines 74-77 的函数语义。
    - metric: line
      build: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
      source: /home/piyan/XS/workspace/output/task-000004/workspace/ut_project/dut/MissTrack/MissTrack_top.sv
      line: 76
      status: justified
      reason: MissTrack_top.sv 75-76 为生成验证 wrapper（不在 design/MissTrack.md#1 登记的 DUT RTL 输入清单中）的 export DPI-C function finish_PfBDHPcThax
        及其 $finish 回调体；仅由仿真收尾控制从外部调用，不对应 MissTrack 顶层任何端口或状态路径，合法 DUT 激励无法使其执行。依据 ut_project/docs/spec/design/MissTrack.md#1
        的 DUT 顶层与 RTL 输入范围，以及 MissTrack_top.sv lines 74-77 的函数语义。
  review:
    run: results/20261225T123530Z-f9f74f5b
    source: ut_project/docs/spec/verification/MissTrack.md#2
    observation: 对当前签名全量 results/20261225T123530Z-f9f74f5b 做综合复核：31/31 PASS（full_selection=true，requested_seed=871277），0 FAIL/ERROR/UNCERTAIN，failing_nodes=[]、missing_scenarios=[]、issues_total=0。需求/场景/检查点对账：design
      的 16 条要求（MT-REQ-001..016）全部归入 5 个 behavior_groups 且各有唯一 checkpoint；verification 的 MT-SC-001..016 均为 active，当前全量中 16 个定向场景节点与
      5 个 @pytest.mark.random 节点全部 PASS（declared_native_seed=871277，真实 DUTMissTrack 注册），无未映射场景。按当前全量重查功能覆盖：interface/query/events/table/lifecycle
      五组均 collection_complete=true、coverage=100、goal_met=true、has_illegal=false。原生覆盖审阅对应当前全量：line 432/434=99.54%、branch 40/40=100%、toggle
      2283/2283=100%，targets 全 met，review state=complete、gap_points=0、unreviewed_total=0；剩余 2 个 MissTrack_top.sv 75-76 line
      零点已按独立依据 justified。静态候选 10 项（6 unconfirmed、4 out-of-domain）与 MissTrack-static-review.md 一致，无 rtl/ruled-out，无失败节点需建 CASE。UTProject(action=audit)
      的 groups/checkpoints/refine/line_map/random 均通过结构复核。自动 summary 判定 INCOMPLETE，原因是 16 条要求均缺 confirmed 独立输入来源（document_mode=derive，旧文档与本
      RTL 版本冲突）及 10 项静态未确认/出域候选，并非存在功能失败或覆盖缺口；两侧证据一致保留，未把 inferred/open 写成 confirmed PASS。
    next_action: 保持当前签名全量 results/20261225T123530Z-f9f74f5b 与既有复核；等待设计 owner 提供与当前 RTL 对应的独立签核规格，确认 MT-REQ-004/005/011 的 open
      语义与 MT-REQ-016 的 inferred 轮转规则，并决定 S-MERGE-1/S-INSTALL-CLEAR-1 的验证侧定向实验；确认前维持 INCOMPLETE 披露，不宣称硬件验收通过。若 RTL/测试/环境/规格变化，重建全量并重查受影响项。
```

## 断言与完成义务复核

- 逐拍比较：env.step 每次 rising-edge 快照均由 CycleChecker 与 MissTrackReferenceModel 比较完整 io_spec_0..2 三元组；任一 lane 错误即抛 CycleCheckError。
- 查询结清：每个被接受的 s0 lane 记录在 pending_query_lanes，t+1 拍比较并计入 settled_lanes/completed_queries；env.finish 要求 pending_queries 为空。
- 事件可见性：install/s2/invalidate/clear 后的表项效果通过后续 s0 查询在 t+1 采样、t+2 响应中比较，并在每次查询后逐 lane 结清。
- 禁止副作用：被过滤/忽略事件（重叠 invalidate、clear、非 one-hot way）后查询目标行与对照行确认无匹配；落选插入在后续拍仍不可见；刷新不占端口、不推进 nextVictim；clear/reset 后表空。
- 独立 oracle：checker.py 不读取 DUT 内部信号，仅按顶层输入历史维护表/指针/previous/s1 状态；对 lastGrant 初始开放状态以候选状态集合比较并在观察后收敛。

## 当前功能覆盖（签名全量）

| 覆盖组 | 覆盖率 | 目标 |
|---|---:|---:|
| interface | 100% | 100% |
| query | 100% | 100% |
| events | 100% | 100% |
| table | 100% | 100% |
| lifecycle | 100% | 100% |

全量用例：tests/test_basic_api.py 16 个场景节点（MT-SC-001..016）+ tests/test_random_scenarios.py 5 + tests/test_api_contract.py 3 + tests/test_env_selftest.py 5 + tests/test_bundle_contract.py 2，共 31 项全部 PASS，0 FAIL/ERROR/UNCERTAIN。本轮 line_coverage 在 MT-SC-009 节点内增加填满 16 槽并刷新 slots 8..15 的定向块，节点数不变。

## 仍未验证与 open 残余

- MT-REQ-004（多匹配）、MT-REQ-005（无 retained）、MT-REQ-011（RR 初始 lastGrant/复位保持）：open，未写 confirmed PASS。
- MT-REQ-016（轮转顺序）：inferred 待设计 owner 确认。
- 非 one-hot way 的真实 producer 可达性、上游 invalidate idx 编码约定、缺少独立签核规格：open。
- OBS-002..005（entries/nextVictim/lastGrant/filterHit）未导出，仅能经后续 io_spec 查询间接推断。
