
# MemTrigger 分阶段复核证据

## 来源与范围

本文件记录 MemTrigger Toffee UT 各阶段的主观复核证据，当前记录阶段 15（refine_tests）、阶段 17（随机策略）与阶段 18（line_coverage 原生覆盖复盘）的复核。所有结论以同轮签名运行和实际覆盖报告为准；开放项与 inferred/open 依据保持未确认，不代表硬件通过。

## 阶段 15：按功能点补充测试（refine_tests）

已读取 `ut_project/docs/spec/design/MemTrigger.md` 的 behavior_groups/requirements/checkpoints 与 `ut_project/docs/spec/verification/MemTrigger.md` 的场景及完成义务，并对照当前签名全量 `results/20261226T051619Z-199919ab` 的功能覆盖报告和用例执行结果。本次补齐了前期全量暴露的未命中 bin 及若干场景完成义务中缺失的合法样本，所有样本仍由 `MemTriggerEnv` 唯一 driver 驱动、在组合稳定后由唯一 monitor 采样、由独立 `checker.py` 公式比较并逐例通过 `env.finish()` 对账，未读取 DUT 实际输出反推预期，也未引入额外输出或副作用观察。开放断点分支仅记录 checker 显式 open 分类与到达覆盖，不计为 checked/completed/pass。

```yaml
kind: stage_evidence
dut: MemTrigger
reviews:
  refine_tests:
    run: results/20261226T052851Z-0ef5d51d
    source: ut_project/docs/spec/verification/MemTrigger.md#场景与完成义务
    observation: 当前签名全量 results/20261226T052851Z-0ef5d51d 为 full_selection，51 PASS / 0 FAIL / 0 ERROR（较上一全量 051619 的 48 PASS 新增
      3 个随机节点，其余 48 节点未变）；功能覆盖 memtrigger.scalar=100%、memtrigger.vector=100%、memtrigger.chain=100%、memtrigger.action=100%（四组 samples
      2284/2340/4624/1156，coverage=100%、covered=true、goal_met=true、has_illegal=false）。逐场景复核断言与完成义务：所有 29 个 active 场景均由非 selftest
      用例实际驱动并经独立 checker 公式（标量 matchType 0/2/3/1、五类抑制、向量高 60 位/mask 选中位/忽略 isPrf、四槽 chain 门控、DebugMode 优先/断点 bpExp 门控/默认 4'hF）逐位比较，env.finish()
      核对 offered/issued/accepted/observed/checked/open/completed 守恒；已补齐 S-SCALAR-MATCH-EQ 的 0 与 2^50-1 边界、S-SCALAR-MATCH-NAPOT
      的 vaddr<tdata2 样本、S-VEC-MATCH-HIGH60 的 vaddr[3:0] 全部 0..15 取值、S-VEC-MATCH-ISPRF 的高 60 位失配与选中 mask 位为 0 交叉 isPrf=0/1、S-CHAIN-PREV-TIMING
      的 (0,1)/(1,2)/(2,3) 三对相邻槽及前槽命中/不命中/timing 相等不等/前槽 chain=0 对照、S-ACTION-DMODE 的 DebugMode+bpExp=1 样本、S-ACTION-DMODE-PRIORITY
      的槽位交换/第三槽重复/select 与 chain 抑制 DebugMode 槽/仅断点可触发 bpExp=0(4'hF) 与 bpExp=1(open) 单槽多槽样本、S-ACTION-NONE-DEFAULT 各类不命中来源和 S-ACTION-NONE-BP-DISABLED
      多槽样本。断点 action=4'h0 且 bpExp=1 的合法样本由 checker 显式判为 open（checked=false、passed=false、expected=None、basis=open，ledger open 单列），仅记录已到达的观察编码与输入分类覆盖（observed_action
      breakpoint_4hA、priority_class bp_enabled 等），不作为正确性断言。仍未解决/未验证：S-ACTION-BP-ENABLED 因 design__load-trigger.md 的 4'h0 与 MemTrigger.sv:149-155
      的 4'hA 冲突保持 deferred/open，无固定 expected 与 PASS；triggerVaddr/triggerMask 未由 DUT 导出，属上层 NewLoadUnit 承接且本层不可观察；全部 oracle/requirements
      依据维持 inferred/open（document_mode=derive，无 owner 批准输入），生产者合法域缺口（debugMode/select/isPrf/chain/timing 共存关系、向量 mask 与 tdata2[3:0]
      约定、action 非 0/1 编码语义、matchType=1 语义）未由 owner 确认。
    next_action: 保留全部 open/inferred 依据与 S-ACTION-BP-ENABLED 的 deferred 状态，不宣称硬件通过；请设计 owner 确认 TriggerAction 断点编码（4'hA 对 4'h0）、triggerVaddr/triggerMask
      导出边界或上层承接决定，以及 CSR/流水生产者合法输入域后，再更新独立 expected 并补做对应比较与全量签发。当前原生覆盖审阅已对齐同一全量 results/20261226T052851Z-0ef5d51d。
  random:
    source: ut_project/docs/spec/verification/MemTrigger.md#场景与完成义务
    observation: 已逐场景判断随机是否增加输入、历史或组合空间：MemTrigger 为纯组合模块，无时钟/复位/握手/跨拍历史，随机仅补充 50/60/64 位输入空间与四槽组合空间。新增 ut_project/tests/test_random_scenarios.py
      的三个 @pytest.mark.random 真实 DUT 节点 test_random_scalar_path(240 样本)、test_random_vector_path(240 样本)、test_random_multislot_chain_action(400
      样本)，分别经 RunToffee(targets=[精确节点], seed=789854) 定向执行并全部 PASS（results/20261226T052445Z-34bc7849、results/20261226T052452Z-9c9e73f7、results/20261226T052458Z-9f9cce0b）；各
      run 的 cases.json 记录 roles=[random]、native_duts=[DUTMemTrigger]、declared_native_seed=789854，与 requested_seed=789854 一致。所有样本经单一
      MemTriggerEnv 事务 API、唯一 driver、CombStable 后唯一 monitor 快照、独立 checker 公式比较及 env.finish() 守恒对账；断点 action=4'h0 且 triggerCanRaiseBpExp=1
      的未确认分支保持 open 分类，不计 checked/passed。单比特穷举、常量行为和 deferred 场景按 not-applicable 保留 reason；随机未替代定向边界与独立 expected。
    next_action: 保留 open/inferred 与 S-ACTION-BP-ENABLED deferred；合批全量发布后按当前全量回执复核三个随机节点的 roles/seed/结果；待设计 owner 确认断点编码与生产者合法域后，再更新独立
      expected 与策略。
    strategies:
    - scenario: S-SCALAR-MATCH-EQ
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scalar_path
    - scenario: S-SCALAR-MATCH-GE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scalar_path
    - scenario: S-SCALAR-MATCH-LT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scalar_path
    - scenario: S-SCALAR-MATCH-NAPOT
      status: not-applicable
      reason: matchType=1 标量结果恒为不匹配，与 vaddr/tdata2 取值无关；定向用例已覆盖相等/小于/大于/0/max，随机地址不增加可区分输入或结果类
    - scenario: S-SCALAR-MATCH-HIGHBITS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_scalar_path
    - scenario: S-SCALAR-SUPPRESS-SELECT
      status: not-applicable
      reason: select 为单比特且定向已有 select=0/1 成对正反样本，取值空间已穷举，随机不增加输入或组合空间
    - scenario: S-SCALAR-SUPPRESS-DEBUGMODE
      status: not-applicable
      reason: debugMode 为单比特且定向对四槽同时命中配置覆盖 debugMode=0/1 对照，穷举完成，随机不增加可区分结果
    - scenario: S-SCALAR-SUPPRESS-ISPRF
      status: not-applicable
      reason: isPrf 为单比特且定向覆盖标量命中正对照与 isPrf=1 抑制成对样本，穷举完成，随机不增加可区分结果
    - scenario: S-SCALAR-SUPPRESS-TENABLE
      status: not-applicable
      reason: tEnable 为单比特且定向覆盖 tEnable=1/0 成对样本，穷举完成，随机不增加可区分结果
    - scenario: S-SCALAR-SUPPRESS-LOAD
      status: not-applicable
      reason: load 为单比特且定向覆盖 load=1/0 成对样本，穷举完成，随机不增加可区分结果
    - scenario: S-VEC-MATCH-HIGH60
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_vector_path
    - scenario: S-VEC-MATCH-MASK-BITS
      status: not-applicable
      reason: 向量匹配只依赖 tdata2[3:0] 选中的单一 mask 位；定向已对 16 个选择位分别覆盖选中位 1/0、mask=0 与全 1 的等价类，随机 16 位 mask 不增加可区分结果类
    - scenario: S-VEC-MATCH-ISPRF
      status: not-applicable
      reason: isPrf 为单比特且定向覆盖命中/不命中 × isPrf=0/1 全部交叉，穷举完成，随机不增加可区分结果
    - scenario: S-VEC-MISMATCH-HIGH60-TRUNC
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_vector_path
    - scenario: S-VEC-MISMATCH-MASK
      status: not-applicable
      reason: 选中位为 0 或 mask=0 的不匹配谓词仅依赖单一选中位；定向已对 16 个选择位覆盖反样本、mask=0 与正对照，随机 mask 不增加可区分结果类
    - scenario: S-VEC-SUPPRESS-SELECT
      status: not-applicable
      reason: 单比特抑制且定向有 select=0/1 正反对照，穷举完成，随机不增加可区分结果
    - scenario: S-VEC-SUPPRESS-DEBUGMODE
      status: not-applicable
      reason: 单比特抑制且定向覆盖 debugMode=0/1 四槽向量匹配对照，穷举完成，随机不增加可区分结果
    - scenario: S-VEC-SUPPRESS-TENABLE
      status: not-applicable
      reason: 单比特抑制且定向覆盖 tEnable=1/0 成对样本，穷举完成，随机不增加可区分结果
    - scenario: S-VEC-SUPPRESS-LOAD
      status: not-applicable
      reason: 单比特抑制且定向覆盖 load=1/0 成对样本，穷举完成，随机不增加可区分结果
    - scenario: S-CHAIN-SELF
      status: not-applicable
      reason: 四槽自身 chain 位各为单比特且定向已对槽 0..3 逐一覆盖 chain=1 与 chain=0 对照，穷举完成，随机不增加可区分结果
    - scenario: S-CHAIN-PREV-TIMING
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multislot_chain_action
    - scenario: S-CHAIN-RAW-NOT-CANFIRE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multislot_chain_action
    - scenario: S-ACTION-DMODE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multislot_chain_action
    - scenario: S-ACTION-DMODE-PRIORITY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multislot_chain_action
    - scenario: S-ACTION-MULTI-SLOT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multislot_chain_action
    - scenario: S-ACTION-BP-ENABLED
      status: not-applicable
      reason: 场景 deferred/open（design__load-trigger.md 的 4'h0 与 RTL 4'hA 冲突），无独立 expected；随机不能替代独立判据，保留定向 open 分类与残余，不构造随机正确性断言
    - scenario: S-ACTION-BP-PRECONDITION
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multislot_chain_action
    - scenario: S-ACTION-NONE-DEFAULT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multislot_chain_action
    - scenario: S-ACTION-NONE-BP-DISABLED
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multislot_chain_action
    - scenario: S-ACTION-NONE-UNSUPPORTED
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multislot_chain_action
  line_coverage:
    run: results/20261226T052851Z-0ef5d51d
    source: ut_project/docs/spec/design/MemTrigger.md#范围参数与版本
    observation: 当前签名全量 results/20261226T052851Z-0ef5d51d 为 full_selection，51 PASS / 0 FAIL / 0 ERROR，功能覆盖报告 coverage=100% (covered=true)。原生计数：line
      5 点命中 3（raw 60%），branch not_collected（native coverage.dat 仅含 v_line/v_toggle 页，无分支记录），toggle 755/755=100% 达 90% 阈值。与同构建
      25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46 的前一全量 results/20261226T051619Z-199919ab（48 PASS）双向对账：toggle
      由 537/755 升至 755/755，新增命中 218 点、无回零点；line 仍 3/5；branch 仍 not_collected。当前仅剩 2 个行零点，均位于生成封装 MemTrigger_top.sv:99-100 的
      DPI finish 钩子，不属于受验 DUT 组合行为，有独立规格边界依据，登记 justified。
    next_action: 保留 MemTrigger_top.sv:99-100 的 justified 边界依据；若 RTL 源码、构建配方或 wrapper 生成方式改变使该块成为受验行为则重新复核。branch 本构建未采集，保持 not_collected；S-ACTION-BP-ENABLED
      等 open/inferred 功能残余仍不因原生覆盖审阅通过而变为 PASS。
    uncovered:
    - metric: line
      build: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
      source: /home/piyan/XS/workspace/output/task-000041/workspace/ut_project/dut/MemTrigger/MemTrigger_top.sv
      line: 99
      status: justified
      reason: MemTrigger_top.sv 是 picker 生成的仿真顶层封装而非受验 DUT 行为源码：docs/spec/design/MemTrigger.md §范围、参数与版本 明确本次唯一 RTL 源为 MemTrigger/MemTrigger.sv（filelist.f
        仅含该文件），§接口、合法输入域与观察精度 规定本 DUT 为纯组合逻辑、唯一可观察输出为 triggerAction。99-100 行块仅为 export DPI-C finish_Ge6tvSmGkjp / $finish 的仿真终止钩子，不含组合逻辑；51
        个用例 teardown 均经 conftest 调用 dut.Finish() 后该块计数仍为 0，正常 Python 驱动流程不可达，由仿真基础设施承接，不构成 DUT 必验缺口。
    - metric: line
      build: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
      source: /home/piyan/XS/workspace/output/task-000041/workspace/ut_project/dut/MemTrigger/MemTrigger_top.sv
      line: 100
      status: justified
      reason: MemTrigger_top.sv 是 picker 生成的仿真顶层封装而非受验 DUT 行为源码：docs/spec/design/MemTrigger.md §范围、参数与版本 明确本次唯一 RTL 源为 MemTrigger/MemTrigger.sv（filelist.f
        仅含该文件），§接口、合法输入域与观察精度 规定本 DUT 为纯组合逻辑、唯一可观察输出为 triggerAction。99-100 行块仅为 export DPI-C finish_Ge6tvSmGkjp / $finish 的仿真终止钩子，不含组合逻辑；51
        个用例 teardown 均经 conftest 调用 dut.Finish() 后该块计数仍为 0，正常 Python 驱动流程不可达，由仿真基础设施承接，不构成 DUT 必验缺口。
  review:
    run: results/20261226T052851Z-0ef5d51d
    source: ut_project/docs/spec/verification/MemTrigger.md#场景与完成义务
    observation: 综合复核基于当前签名全量 results/20261226T052851Z-0ef5d51d（full_selection，51 PASS / 0 FAIL / 0 ERROR，requested seed 789854；较上一全量
      051619 新增 3 个随机节点，其余 48 节点源码与行为未变）。核对 UTProject audit 的 groups/checkpoints/refine/line_map/random/static/comprehensive
      均 ok；有输入文档？document_mode=derive、无输入文档，不生成逐行映射。需求/场景矩阵/实际比较：设计规格 4 个 behavior_groups、8 条 requirements、8 个 checkpoints 与验证规格
      29 个 active 场景及 1 个 deferred 场景对账；全部 active 场景由非 selftest 用例在真实 DUTMemTrigger 上执行，经唯一 driver/CombStable 后唯一 monitor 采样、独立
      checker 公式逐位比较并 env.finish() 守恒对账；断点 action=4'h0 且 bpExp=1 的 S-ACTION-BP-ENABLED 保持 deferred/open，checker 记 open 不计 checked/passed。功能覆盖对当前全量重查：coverage=100%
      covered=true，memtrigger.scalar/vector/chain/action 四组均 coverage=100%、goal_met=true、has_illegal=false（samples 2284/2340/4624/1156）。随机策略：当前全量中
      tests/test_random_scenarios.py::test_random_scalar_path、test_random_vector_path、test_random_multislot_chain_action 均 PASS，roles=[random]、native_duts=DUTMemTrigger、declared_native_seed=789854
      与 requested_seed 一致，audit random ok。静态候选：docs/reviews/MemTrigger-static-review.md 的 S-ACTION-ENC-1、S-VEC-HIGH-1、S-ACTION-OTHER-1、S-MATCHTYPE-NAPOT-1、S-CHAIN-RAW-HIT-1
      保持 unconfirmed，S-EXPORT-1、S-MASK-WIDTH-1 为 out-of-domain，当前全量无 FAIL 节点，不满足 rtl 分类条件；该复核所引用节点在当前全量仍全部 PASS，代码未变化可复用有效完整运行。原生覆盖审阅：line_coverage
      仍对应当前全量 052851，line 3/5 命中且 2 个零点为 MemTrigger_top.sv:99-100 生成封装 DPI finish 钩子（justified），toggle 755/755=100% 达 90% 阈值，branch
      not_collected；audit line_coverage ok。残余与未确认：全部 oracle/requirements 为 inferred/open（derive 且无 owner 批准独立输入），S-ACTION-BP-ENABLED
      断点编码 4'hA 对 4'h0 冲突、triggerVaddr/triggerMask 未导出、生产者合法域缺口（debugMode/select/isPrf/chain/timing、向量 mask 与 tdata2[3:0]、action
      非 0/1、matchType=1 语义）保持开放；本轮不新增全量、不宣称硬件通过。
    next_action: 保留当前签名全量 results/20261226T052851Z-0ef5d51d 与所有 open/inferred/out-of-domain 残余；请设计 owner 提供 TriggerAction 枚举并确认断点分支编码（4'hA
      或 4'h0）、triggerVaddr/triggerMask 导出边界或上层承接决定及 CSR/流水生产者合法输入域后，更新独立 expected 并补做对应比较与全量签发。若源码、构建配方或用例变化，按变更影响重新执行受影响用例并在新全量上重跑本复核与覆盖审阅。
```

## 剩余工作

阶段 18 已按当前签名全量 results/20261226T052851Z-0ef5d51d 处置全部已采集原生零点：toggle 755/755
达标，line 2 个零点为生成封装 DPI finish 钩子（justified），branch 本构建 not_collected；该审阅不替代
DUT 硬件验收。开放项（断点编码 4'hA/4'h0 冲突、triggerVaddr/triggerMask 不可观察、inferred/open 依据、
生产者合法域缺口）继续保留并将在最终报告中如实说明。
