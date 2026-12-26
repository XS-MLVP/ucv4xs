
# CounterFilter 分阶段复核证据

## 来源与范围

本文件保存 CounterFilter UT 各阶段的复核证据。本轮记录 refine_tests 阶段：以当前签名全量运行和已有设计/验证规格为来源，反查活动场景的断言、合法输入、观察位置、禁止副作用与完成义务。

```yaml
kind: stage_evidence
dut: CounterFilter
reviews:
  refine_tests:
    run: results/20261225T121616Z-1de4d62f
    source: ut_project/docs/spec/verification/CounterFilter.md
    observation: 已对当前签名全量 results/20261225T121616Z-1de4d62f 复核活动场景断言、合法输入、观察位置、禁止副作用与完成义务（full_selection=true，42/42 PASS，0 FAIL/ERROR/UNCERTAIN，seed
      960186，build=cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510）。16 个 active 场景均在 ut_project/tests/test_basic_api.py
      有真实 native DUT 用例并全部 PASS，另含同拍重复批补充用例 test_enq_same_cycle_duplicate_batches；每例以 EnqBatch/EnqPortOffer/QueryBatch 事务构造合法前态，固定独立
      expected 逐拍比较三查询端口，核对无效端口 payload 不入集合、查询无副作用、同拍入队不可见、精确 age0..3/age4 边界，并以 drain/finish(require_drained=True) 结清逐身份守恒。当前全量同时包含
      test_bundle_selftest/test_coverage_selftest/test_env_selftest/test_probe 共 23 个 selftest 与 2 个 random 用例，均 PASS。功能覆盖 100%：counter_filter.query
      1278 samples、counter_filter.enq 280 samples、counter_filter.lifetime 581 samples，三组 goal=100、goal_met/items_goal_met=true、collection_complete=true、无
      illegal hits；未删 bin、降 goal、缩交叉或改采样路径。4 个 deferred 场景（SC-CAPACITY-OVERFLOW、SC-SAME-SLOT-COLLISION、SC-RESET-PIPELINE-SHORT、SC-LEGAL-DOMAIN-OVERFLOW）与全部
      inferred/open 要求来源仍为未证明残余，不因 PASS 或覆盖达标视为已确认。cases.json 全部用例 waveforms=[] 且 waveform_errors 记 'Native DUT produced no waveform;
      check trace build and registration before simulation'，无同轮波形可用于根因定位。
    next_action: 保留当前签名全量的 functional/api 复核证据与 deferred/open 残余；后续仅在测试、RTL、构建或覆盖定义变化时按影响范围复验，并在设计 owner 提供独立合同或本地独立需求文档后重启复核
      confirmed 项。
  random:
    source: ut_project/docs/spec/verification/CounterFilter.md
    observation: 已按验证规格逐场景判断随机是否增加输入、历史或组合空间。定向运行 results/20261225T121321Z-2d78be7b（seed=960186）执行 2 个 @pytest.mark.random 的真实
      native DUT 用例，2/2 PASS，cases.json 记录 roles=[random]、declared_native_seed=960186、native_duts=[DUTCounterFilter]。种子接线已核对：conftest.py
      requested_seed 读取 --toffee-ut-seed，native_dut 以 +verilator+seed+{seed} 构造 DUTCounterFilter 并登记 user_property toffee_ut_seed，env
      以同一 requested_seed 构造；两条随机用例均断言 env.seed == requested_seed 并以同一 seed 播种本地 random.Random。test_random_legal_domain_traffic
      以本地独立输入历史 oracle（全 10-bit 身份、有效端口过滤、4 拍生命周期、15 槽回绕、重复副本）逐拍比较三查询端口与 accepted_lines/occupancy_after，实际覆盖约 96 拍合法域随机流量，含满带宽、单端口、无效端口非零
      payload、重复身份、指针回绕、同拍入队不可见/下一拍可见及 req_valid=0 强制 0。test_random_comb_query_switching 在同一组合拍内多次随机切换三端口请求（命中/未命中/req_valid=0），核对无跨拍寄存与查询无副作用。小空间/固定复位/精确年龄边界/延迟开放场景已由定向用例穷举或缺乏独立判据，不强行构造随机用例。
    next_action: 保留本次随机定向回执；若后续发布新全量，按当前运行回执复核两条 random 节点和 declared_native_seed=960186；deferred/open 场景继续等待设计 owner 独立合同，不由随机测试替代或外推。
    strategies:
    - scenario: SC-RESET-EMPTY-CLEAN
      status: not-applicable
      reason: 清洁复位后已提交集合恒为空，任意合法查询组合结果均为强制 0；定向用例已枚举 req_valid=0/1 与边界 idx/way，随机不增加输入、历史或结果域。
    - scenario: SC-RESET-ASYNC-CLEAR
      status: not-applicable
      reason: 异步复位清空是单个确定性事件与固定组合对照，响应立即归 0，不依赖随机采样；定向用例已覆盖拉高前后对照与清洁释放。
    - scenario: SC-RESET-LONG-CONTROL
      status: not-applicable
      reason: 长复位清洁控制序列固定，旧条目清除与新流量 age0..3/age4 时序由定向用例精确检查；随机复位时刻不能定义未确认的短复位预期。
    - scenario: SC-ENQ-SINGLE-PORT
      status: not-applicable
      reason: 合法端口仅 3 个且边界身份有限，定向用例已逐一覆盖端口 0/1/2 与边界值；随机身份在全 10-bit 全等语义下不增加可区分结果域，宽身份空间由合法域随机用例承接。
    - scenario: SC-ENQ-MULTI-PORT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_domain_traffic
    - scenario: SC-ENQ-PAYLOAD-BOUNDARY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_domain_traffic
    - scenario: SC-ENQ-INVALID-PORT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_domain_traffic
    - scenario: SC-QUERY-HIT-MISS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_domain_traffic
    - scenario: SC-QUERY-PARALLEL-IND
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_comb_query_switching
    - scenario: SC-QUERY-COMBINATIONAL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_comb_query_switching
    - scenario: SC-LIFETIME-SINGLE
      status: not-applicable
      reason: 精确 age0..3→age4 上升沿边界是固定单条时序，定向用例已逐拍比较；随机身份或请求不改变生命周期边界，随机重采样不增加可区分样本。
    - scenario: SC-LIFETIME-BATCH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_domain_traffic
    - scenario: SC-CAPACITY-WRAP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_domain_traffic
    - scenario: SC-CAPACITY-DUP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_domain_traffic
    - scenario: SC-CAPACITY-OVERFLOW
      status: not-applicable
      reason: 该场景为 deferred：合法在途上限 12 与占用 13..15/满溢出处置 basis=open，且无公开 ready/error/occupancy 观察；无已确认独立 expected，随机不能制造合法反例或判据。
    - scenario: SC-SAME-CYCLE-ENQ-QUERY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_domain_traffic
    - scenario: SC-SAME-SLOT-COLLISION
      status: not-applicable
      reason: 该场景为 deferred：CF-FP-006 与 RTL 同槽优先级冲突且合法上限 12 下可达性未确认；无一致独立 oracle，随机不应用于试探未确认优先级并声称通过。
    - scenario: SC-RESET-PIPELINE-SHORT
      status: not-applicable
      reason: 该场景为 deferred：短复位预期与复位长度合同未确认，无复位延迟链属开放缺陷候选；随机短复位不能替代 owner 预期，也不能用长复位随机外推。
    - scenario: SC-LEGAL-DOMAIN-MAX
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_domain_traffic
    - scenario: SC-LEGAL-DOMAIN-OVERFLOW
      status: not-applicable
      reason: 该场景为 deferred：满或越界静默拒绝语义 basis=open 且无公开拒绝/占用端口；随机生成越界流量缺少独立判据，不能作为合法功能反例。
  line_coverage:
    run: results/20261225T121616Z-1de4d62f
    source: ut_project/docs/spec/design/CounterFilter.md#6-覆盖目标与退出约定
    observation: 已核对当前签名全量 results/20261225T121616Z-1de4d62f（full_selection=true，42/42 PASS，含 2 个 random 用例；build cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510）的原生计数：line
      364/366=99.45%（阈值 99 已满足）、branch 35/36=97.22%（阈值 99 未满足）、toggle 382/382=100%（阈值 90 已满足）；功能覆盖 query/enq/lifetime 三组仍 100%。全部
      3 个零点逐点复核为生成包装或时间零 initial 分支，分别以 CounterFilter/filelist.f、conftest.py:52-58、CounterFilter/verification__counter-filter-20261024.md#4-覆盖率闭环
      为独立依据。
    next_action: 保留三条 justified 处置；后续输入、构建或覆盖配置变化时按新 run 重新复核。deferred/open 场景与未确认需求的残余仍按验证规格记录，不把覆盖阈值达标外推为硬件验收通过。
    uncovered:
    - metric: branch
      build: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
      source: /home/piyan/XS/workspace/output/task-000003/workspace/ut_project/dut/CounterFilter/CounterFilter.sv
      line: 686
      group:
        scope: source-line
      status: justified
      reason: 该分支点为 CounterFilter.sv:686 if(reset) 的 else 分支，位于 ENABLE_INITIAL_REG_ 下的 initial 时间零寄存器随机化块（L613-748），每次仿真只在 t=0
        执行一次；conftest.py:52-58 的清洁复位在首个 Step 前将 reset 置 1，故只执行 reset=1 分支，else(reset=0) 为时间零 initial 分支、运行期不可达。历史报告 CounterFilter/verification__counter-filter-20261024.md
        第 4 节同样记录唯一分支缺口为时间零 initial else。
    - metric: line
      build: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
      source: /home/piyan/XS/workspace/output/task-000003/workspace/ut_project/dut/CounterFilter/CounterFilter_top.sv
      line: 67
      status: justified
      reason: CounterFilter_top.sv 是 BuildToffeeDUT 生成的测试顶层包装文件，源工作区 CounterFilter/ 不含该文件且 CounterFilter/filelist.f 仅列 CounterFilter.sv；第
        67-68 行是 export DPI-C finish_C22j8ApRba2 的 $finish 实现，只在仿真终止路径调用，不属于 DUT CounterFilter 行为。当前全量 42 个用例均在 fixture finally
        正常调用 dut.Finish()，这两行计数仍为 0。
    - metric: line
      build: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
      source: /home/piyan/XS/workspace/output/task-000003/workspace/ut_project/dut/CounterFilter/CounterFilter_top.sv
      line: 68
      status: justified
      reason: CounterFilter_top.sv 是 BuildToffeeDUT 生成的测试顶层包装文件，源工作区 CounterFilter/ 不含该文件且 CounterFilter/filelist.f 仅列 CounterFilter.sv；第
        67-68 行是 export DPI-C finish_C22j8ApRba2 的 $finish 实现，只在仿真终止路径调用，不属于 DUT CounterFilter 行为。当前全量 42 个用例均在 fixture finally
        正常调用 dut.Finish()，这两行计数仍为 0。
  review:
    run: results/20261225T121616Z-1de4d62f
    source: ut_project/docs/spec/verification/CounterFilter.md
    observation: 综合复核当前签名全量 results/20261225T121616Z-1de4d62f（full_selection=true，42/42 PASS，0 FAIL/ERROR/UNCERTAIN，seed 960186，build=cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510；17
      个 api 功能用例、2 个 random 用例、23 个 selftest）。需求/行为分组/检查点对账：UTProject inspect 返回 document_mode=derive、documents={}，无启动时独立输入文档；8
      条要求（CF-RESET-EMPTY、CF-ENQ、CF-QUERY、CF-LIFETIME 为 inferred；CF-CAPACITY、CF-SAME-CYCLE、CF-RESET-PIPELINE、CF-LEGAL-DOMAIN
      为 open）、8 个 behavior_groups、8 个 checkpoints 均已关联且 audit groups/checkpoints/refine 通过，无 confirmed 独立来源，未按 RTL 擅改要求。场景矩阵与执行对账：20
      个场景中 16 个 active 均由 test_basic_api.py 的 16 个真实 native DUT 用例执行并逐拍比较三查询端口；4 个 deferred（SC-CAPACITY-OVERFLOW、SC-SAME-SLOT-COLLISION、SC-RESET-PIPELINE-SHORT、SC-LEGAL-DOMAIN-OVERFLOW）保持未证明，behavior_matrix
      的 gap/na/out-of-domain 项均披露，不冒充 PASS；同批多端口物理槽位先后顺序与重复 line 逐槽清除为已知观察限制（OBS-DUP-REMOVE/OBS-OCCUPANCY/OBS-OVERFLOW）。实际比较与自检：功能用例使用固定独立
      expected 与独立生命周期模型逐拍比较，drain/finish(require_drained=True) 结清守恒；env_selftest 含正负对照（错误 expected 被 scoreboard 拒绝、finish 要求
      drained、驱动绑定与事务校验负例）且 23 个 selftest 全部 PASS，无设施自检失败。静态候选对账：S-CF-RESET-PIPE-1 有定向探针 results/20261225T120502Z-7959e64b call
      FAIL（cycle_index=6/edge_index=4 resp expected 1 actual 0），但 CF-RESET-PIPELINE 为 open 且无波形（WaveInfo 返回 UT_WAVEFORM_INVALID），保持
      unconfirmed；S-CF-SAME-SLOT-2 因 CF-FP-006 与 RTL L500-L574 优先级冲突且清洁合法域占用≤12 不可达，保持 unconfirmed；S-CF-OVERFLOW-3 判 out-of-domain；docs/bugs
      未发布 open/closed CASE。功能覆盖对账：counter_filter.query 1278、enq 280、lifetime 581 samples，三组 coverage=100%、goal=100%、goal_met/items_goal_met=true、collection_complete=true、无
      illegal hits。原生覆盖审阅对账：line 364/366、branch 35/36、toggle 382/382，全部 3 个零点逐项 justified（CounterFilter_top.sv:67-68 生成包装 $finish；CounterFilter.sv:686
      时间零 initial else 分支），review.state=complete、unreviewed_total=0、effective 覆盖达标。残余与限制：全部 inferred/open 要求缺独立确认来源；4 个 deferred
      场景、同槽碰撞/短复位/溢出无独立判据；cases.json 对全部用例记录 waveform_errors='Native DUT produced no waveform; check trace build and registration
      before simulation'，无同轮波形；登记残余不构成硬件验收通过，当前交付结论仍为 INCOMPLETE（未确认要求/排除范围/未证明场景未关闭）。与自动汇总结论无冲突：不存在未归因的当前签名 FAIL/ERROR，功能与原生覆盖门槛满足；所有残余按验证规格持续披露。
    next_action: 进入交付报告阶段时用 UTProject(action='summary') 生成当前 run 的 delivery-summary 与 docs/README.md，并保持上述残余处置；后续取得用户/设计负责人本地独立需求/微架构规格或
      owner 合同确认（复位清洁与短复位预期、合法在途上限 12/溢出、同槽优先级与可达性、producer LoadPipe 合同）后重启并复核 confirmed；若需短复位根因，先修复原生波形采集并补同节点窗口。不得因工作流结束把
      deferred/open 或 unconfirmed 项改为 PASS，也不宣称硬件验收通过。
```

## 当前全量证据引用

- 当前签名全量：`results/20261225T121616Z-1de4d62f`（manifest 与 functional-coverage.json 同轮；full_selection=true，42/42 PASS，seed 960186）。
- 当前全量新增用例：`tests/test_random_scenarios.py::test_random_legal_domain_traffic`、`tests/test_random_scenarios.py::test_random_comb_query_switching`（均 PASS，`@pytest.mark.random`）。
- 此前已验签全量：`results/20261225T115647Z-f9c65216`（40/40 PASS，覆盖 refine_tests/static/random 阶段；新增 random 测试源文件后已对当前源码 stale，仅作历史基线引用）。
- 之前已验签全量（基线对比）：`results/20261225T114845Z-55f205cc`（已由新全量替代，计数见上）。
