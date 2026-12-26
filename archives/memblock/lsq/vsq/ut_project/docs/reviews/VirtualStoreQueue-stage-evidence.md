
# VirtualStoreQueue stage_evidence

```yaml
kind: stage_evidence
dut: "VirtualStoreQueue"
reviews:
  refine_tests:
    run: results/20261226T021020Z-50a8e746
    source: ut_project/docs/spec/verification/VirtualStoreQueue.md
    observation: 当前签名全量 results/20261226T021020Z-50a8e746（full_selection=true, 51 PASS / 0 FAIL，含原 34 PASS 的全部复核证据）已逐场景复核断言与完成义务：19 个 active
      场景均有通过 call 阶段的真实 DUT 节点（test_api_scenarios.py 7 个 API 场景 + test_scenario_templates.py 12 个模板场景），expected 来自独立输入历史账本
      lifecycle.py 或输入派生指针，checker.py 以 checkpoint ID 记录实际公开输出比较，finish() 核对零未核对义务与 outstanding；无内部寄存器 oracle、无 assert False
      占位、无放宽断言。新增 6 个合法功能点用例覆盖此前未命中 bin（均保持 inferred/open）：test_refine_precommit_state_mask_redirect（S-PRECOMMIT-STATE-MASK，valid=1→redirect
      屏蔽 valid=0 成对控制）、test_refine_release_deq_ptr_boundaries（S-RELEASE-DEQ-REACHES-END，deqPtr below/reaches/beyond end 与
      8-slot window，公开 retiredPtr/empty 比较）、test_refine_redirect_capture_level_boundaries（S-REDIRECT-CAPTURE-SUFFIX，level=0/1
      边界成对控制）、test_refine_redirect_recover_empty_all_suffix（S-REDIRECT-RECOVER-EMPTY，all-suffix 取消后空恢复选 retiredPtr）、test_refine_redirect_recover_head_retired（S-REDIRECT-RECOVER-HEAD-RETIRED，release→walk
      与 empty recover）、test_refine_reset_async_recovering_and_new_txn（恢复中异步复位与复位后新事务）。功能覆盖 9 个正式组全部 100%（coverage=100.0, covered=true），无非法命中，辅助
      capture=False 组隔离；修改限于 env/__init__.py recovering reset 采样、lifecycle.py 推断状态机模型与测试采样/新增合法场景，未删 bin、未降 goal、未缩小交叉、未扩大排除。
    next_action: 保持 derive 模式 inferred/open（无 confirmed 独立输入）：numLsElem=16 与 0-flow 合法域、同拍 raw redirect+dispatch、deqCount
      缺失下 deqPtr 与真实 PSQ 消费事件等价性、redirect level/相位与连续 redirect、reset 断言瞬间旧 sync payload/收敛窗口、无公开 ready/canAccept 的容量阻塞、empty
      是否含物理在途、父级 StoreQueue/PSQ 组合与未保留 XSError 仍为 open/deferred；新执行的 deferred 场景只用推断账本比较，不关闭独立合同缺口，需设计负责人提供固定版本独立规格后确认。
  random:
    run: results/20261226T021020Z-50a8e746
    source: ut_project/docs/spec/verification/VirtualStoreQueue.md#4
    observation: 35 个已声明场景逐项判定：12 个 active 场景以 @pytest.mark.random 真实 DUT 节点实现并纳入当前完整全量 results/20261226T021020Z-50a8e746（51
      PASS/0 FAIL，含既有 34 PASS 与 12 随机 PASS 及新增 5 个原生覆盖定向节点，functional-coverage coverage=100.0/covered=true）；其余 7 个 active 场景为固定有限边界/派生二值/单前态，15 个 deferred
      与 1 个 out-of-domain 场景无独立合同或属出域，均记 not-applicable 并给出 reason，未强造随机。随机节点用请求 seed 派生的 Python random.Random 生成合法历史（ROB flag=0
      递增、end 1..0x7D 保持 deqPtr=0 不释放），expected 只来自独立输入历史账本 lifecycle.py，经 checkpoint 比较公开输出，不读内部寄存器、不删除/放宽既有断言。seed 接线核对：conftest.py
      的 _requested_seed 读取 --toffee-ut-seed 并由 DUTVirtualStoreQueue(f"+verilator+seed+{seed}") 传入原生构造器；随机测试内 _seed() 断言 fixture
      声明值与请求值一致；该全量 receipt seed=606294，随机节点 cases.json requested_seed=606294、declared_native_seed=606294、roles=[random]、native_duts=[DUTVirtualStoreQueue]。全部结论仍为
      derive 模式 inferred/open，随机不替代独立 confirmed 合同。
    next_action: 保持 inferred/open；deferred/out-of-domain 与 wrap 边界不由随机关闭，需设计负责人提供独立合同后补测；当前全量可用于后续全局复核。
    strategies:
    - scenario: S-ADMIT-ORDER-DENSE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_dense_lanes_compact_and_hold
    - scenario: S-ADMIT-ORDER-SPARSE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_sparse_lanes_gating_and_hold
    - scenario: S-ADMIT-SNAPSHOT-IDENTITY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_snapshot_identity_history
    - scenario: S-ADMIT-SNAPSHOT-NUMLSELEM
      status: not-applicable
      reason: deferred/open：numLsElem=16 与 0-flow 合法域缺独立合同，无 confirmed 独立 expected；随机不能替代缺口，保留 gap/deferred 待设计负责人确认
    - scenario: S-ADMIT-REDIRECT-GUARD
      status: not-applicable
      reason: deferred/open：同拍 raw redirect+dispatch 合法性及 enqSet/enqPtrVec 一致性 open，属未确认域；不构造该非法探针
    - scenario: S-ENDPTR-SNAPSHOT-EXPOSE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_endptr_snapshot_expose
    - scenario: S-ENDPTR-SNAPSHOT-WRAP
      status: not-applicable
      reason: 8-bit 物理 end 回绕边界（0x3F/0x40/0x7F/0x80）是有限小集合，定向场景已逐边界全 8-bit 比较；随机抽样主要落在非边界值，不增加边界等价类
    - scenario: S-ENDPTR-TAIL-UPDATE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_endptr_tail_update
    - scenario: S-ENDPTR-TAIL-REDIRECT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_endptr_tail_redirect
    - scenario: S-ENDPTR-TAIL-PRIORITY
      status: not-applicable
      reason: deferred/open：redirectPtr.valid 与 enq 同拍优先级未独立确认，无 PASS 期望；随机不替代契约确认
    - scenario: S-RETIRE-PREFIX-PARTIAL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_retire_prefix_partial
    - scenario: S-RETIRE-PREFIX-FULL8
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_retire_prefix_full8
    - scenario: S-RETIRE-ADVANCE-FLOWS
      status: not-applicable
      reason: deferred/open：retiredPtr 多级寄存延迟精确公开相位未独立确认，不能以随机抽样替代相位合同
    - scenario: S-RETIRE-ADVANCE-WRAP
      status: not-applicable
      reason: 虚拟/物理回绕边界阈值固定（128 槽、0x7F→0x80、物理 flag 进位），定向场景已精确覆盖边界；随机历史不增加独立回绕等价类
    - scenario: S-PRECOMMIT-MATCH-EQUAL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_precommit_match_equal
    - scenario: S-PRECOMMIT-MATCH-MISMATCH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_precommit_match_mismatch
    - scenario: S-PRECOMMIT-STATE-HEAD-NO-RETIRE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_precommit_state_head_no_retire
    - scenario: S-PRECOMMIT-STATE-MASK
      status: not-applicable
      reason: deferred/open：redirectReg.valid 屏蔽与 headRobIdx 无 valid 窗口未独立确认；随机不替代契约确认
    - scenario: S-RELEASE-DEQ-REACHES-END
      status: not-applicable
      reason: deferred/open：SV 无 deqCount 端口，deqPtr 静态电平与真实消费事件等价性及合法前进规则 open；随机不能替代独立释放合同
    - scenario: S-RELEASE-DEQCOUNT-EQUIV
      status: not-applicable
      reason: deferred/open：deqCount 缺失使 deqPtr 与消费事件等价性未证明，无独立 PASS 期望
    - scenario: S-REDIRECT-CAPTURE-SUFFIX
      status: not-applicable
      reason: deferred/open：redirect 锁存/回退相位与 level=0/1 同条目取消边界 open 合同未确认，随机不构造未确认期望
    - scenario: S-REDIRECT-CAPTURE-CONSECUTIVE
      status: not-applicable
      reason: deferred/open：连续 redirect 语义与合法相邻拍 dispatch 边界未确认，无独立 PASS 期望
    - scenario: S-REDIRECT-RECOVER-SURVIVOR
      status: not-applicable
      reason: deferred/open：恢复选择优先级与 P2-P4/stall 相位 open，缺独立规格；随机不能关闭相位缺口
    - scenario: S-REDIRECT-RECOVER-EMPTY
      status: not-applicable
      reason: deferred/open：空恢复选择与 stall/empty 相位 open，缺独立规格
    - scenario: S-REDIRECT-RECOVER-HEAD-RETIRED
      status: not-applicable
      reason: deferred/open：release 后 walk 转移与 deqPtr 合法前进相位 open，缺独立规格
    - scenario: S-RESET-ASYNC-IDLE
      status: not-applicable
      reason: 空闲态异步复位只有一个固定前态（无在途项、无恢复），不存在可随机扩展的输入/历史组合；定向场景已观察断言/保持/释放公开清零
    - scenario: S-RESET-ASYNC-ACTIVE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_reset_async_active_history
    - scenario: S-RESET-CONVERGE
      status: not-applicable
      reason: deferred/open：同步寄存器收敛窗口、最小保持/释放与旧 sync 状态语义 open，无独立 PASS 期望
    - scenario: S-CAPACITY-BOUNDS-VIRTUAL
      status: not-applicable
      reason: 128 虚拟槽容量阈值固定且无公开 occupancy/ready；定向场景已精确构造 128 槽满与 0x7F→0x80 回绕，随机抽样不增加该固定边界等价类
    - scenario: S-CAPACITY-BOUNDS-PHYSICAL
      status: not-applicable
      reason: 8-bit 物理指针进位/flag 翻转边界为有限小集合（0x3F/0x40/0x7F/0x80/0xFF/0x00），定向场景已逐值全 8-bit 比对；随机不增加边界类
    - scenario: S-CAPACITY-DOMAIN-LEGAL
      status: not-applicable
      reason: deferred/open：无公开 ready/canAccept，容量/恢复阻塞不可直接观察且合法 producer 合同 open；随机不能替代合同确认
    - scenario: S-CAPACITY-DOMAIN-OUT-OF-DOMAIN
      status: not-applicable
      reason: out-of-domain：满/恢复期 dispatch、同拍 raw redirect+dispatch、伪造 ready 超出本层合法域，由上游 producer/LsqEnqCtrl 承接，不构造非法激励
    - scenario: S-EMPTY-LIFECYCLE
      status: not-applicable
      reason: io_empty 是完整 8-bit 虚拟头尾相等派生的二值结果，关键状态转换（空→非空→部分退休仍非空→空）已由定向场景定义比较义务；随机历史在 retire/tail 随机用例中已间接比较 empty，不另造重复随机节点
    - scenario: S-EMPTY-WRAP
      status: not-applicable
      reason: 空回绕依赖固定 128 槽完整回绕边界，定向场景已精确覆盖回绕中非空与回绕后等空；有限边界不因随机抽样得到新等价类
    - scenario: S-EMPTY-REDIRECT-ROLLBACK
      status: not-applicable
      reason: deferred/open：回退相位依赖 R-REDIRECT-CAPTURE open 合同，无独立 PASS 期望
  line_coverage:
    run: results/20261226T021020Z-50a8e746
    source: ut_project/docs/spec/design/VirtualStoreQueue.md
    observation: 已核对当前完整全量 results/20261226T021020Z-50a8e746（full_selection=true，51 PASS/0 FAIL，seed 606294，build 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0，与上一全量
      results/20261226T011644Z-648632e7 同构建）的原生计数与全部零点：line 10210/10212（top.sv 229-230 生成 DPI finish 钩子）、branch 295/298（15902/15905
      为合法域/状态编码不可达，17360 为 initial reset-else fixture 不可达）、toggle 5352/5353（仅 retireReqNumReg[8] 受 8×5-bit 求和上界248恒0）。新增 5 个合法定向节点
      ut_project/tests/test_native_coverage_refine.py 经独立 lifecycle ledger 比较，与基线双向对账后清除 1208/1209 个 toggle 零点（enqOH 396、dataEntries
      robIdx_value/flag/isFormer 279、reqNum 149、snapshotQueue 225、needCancel/Reg 120、cancelCount/retireReqNum/输入端口/headRobIdx/deqPtr
      等），保留旧 46 用例全部 PASS；line/branch 已采集零点均按结构/域依据处置。
    next_action: 保留 justified 的结构/合法域依据；若 RTL、参数、fixture 或合法 producer 合同变化（例如允许乱序物理 end/并发 head 与 redirect、改变 reset-first fixture、或把
      retire 上限/numLsElem 位宽扩大），重新复核这 6 个零点并重跑当前全量。功能/inferred-open 局限与未证明范围沿用 refine_tests/random 条目，不由本覆盖处置关闭。
    uncovered:
    - metric: branch
      build: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
      source: /home/piyan/XS/workspace/output/task-000038/workspace/ut_project/dut/VirtualStoreQueue/VirtualStoreQueue.sv
      line: 15902
      group:
        scope: source-line
      status: justified
      reason: state 状态机编码仅0/1/2：state==1 仅在 io_redirect_valid&&headIsRetired 边沿进入；同一拍 retireCarryVec_0 用同一 headIsRetired/allocated
        条件生成并将该 head 槽 allocated 清零。在推断合法 producer 域（ROB head 单调、reqEndPtr 合法单调分配、无乱序 PSQ release）中下一拍 deqPtrVec head 不再满足 allocated&&isBefore(head)，state==1
        下 headIsRetired 恒为0，if(~headIsRetired) 的 else 分支不可达；该 else 仅能由非单调/乱序越域输入触发，不构造非法探针。
    - metric: branch
      build: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
      source: /home/piyan/XS/workspace/output/task-000038/workspace/ut_project/dut/VirtualStoreQueue/VirtualStoreQueue.sv
      line: 15905
      group:
        scope: source-line
      status: justified
      reason: 第15905行 else 是 if(state==2'h1) else if(state==2'h2) 的最终隐式 else，要求 _GEN(=|state) 为真且 state∉{1,2}；2-bit state 只被赋
        0/1/2（15903/15906/15909 与异步复位分支），state==2'b11 结构上永不产生，因此该 else 分支逻辑不可达。
    - metric: branch
      build: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
      source: /home/piyan/XS/workspace/output/task-000038/workspace/ut_project/dut/VirtualStoreQueue/VirtualStoreQueue.sv
      line: 17360
      group:
        scope: source-line
      status: justified
      reason: VirtualStoreQueue.sv:16116 的 initial 随机初始化块只在仿真首次求值执行一次；17360 if(reset) 的 else 分支仅在首次求值时 reset=0 才执行。已登记 fixture
        conftest.py 的 native_dut 在首次 Step 前先 dut.reset.value=1; Step(2); reset=0，全部已声明合法用例都走 reset 初始化分支，else 为本构建 fixture 下的生成初始化不可达路径，非
        DUT 功能，由环境/复位层承接。
    - metric: line
      build: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
      source: /home/piyan/XS/workspace/output/task-000038/workspace/ut_project/dut/VirtualStoreQueue/VirtualStoreQueue_top.sv
      line: 229
      status: justified
      reason: VirtualStoreQueue_top.sv 是构建生成的测试/DPI wrapper，而非设计输入 RTL（design spec 1.1 登记的唯一 DUT RTL 为 VirtualStoreQueue.sv）；第229-230行是自动生成的
        DPI-C finish_PfBDHOYOvi6 钩子函数体（export/$finish）。已登记 Toffee 事务 API 与 fixture teardown 只用时钟步进/DUT.Finish，不调用该钩子，任何合法场景均不会执行，属于非
        DUT 功能的生成脚手架不可达代码，由构建/环境层承接。
    - metric: line
      build: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
      source: /home/piyan/XS/workspace/output/task-000038/workspace/ut_project/dut/VirtualStoreQueue/VirtualStoreQueue_top.sv
      line: 230
      status: justified
      reason: VirtualStoreQueue_top.sv 是构建生成的测试/DPI wrapper，而非设计输入 RTL（design spec 1.1 登记的唯一 DUT RTL 为 VirtualStoreQueue.sv）；第229-230行是自动生成的
        DPI-C finish_PfBDHOYOvi6 钩子函数体（export/$finish）。已登记 Toffee 事务 API 与 fixture teardown 只用时钟步进/DUT.Finish，不调用该钩子，任何合法场景均不会执行，属于非
        DUT 功能的生成脚手架不可达代码，由构建/环境层承接。
    - metric: toggle
      build: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
      source: /home/piyan/XS/workspace/output/task-000038/workspace/ut_project/dut/VirtualStoreQueue/VirtualStoreQueue.sv
      line: 5417
      group:
        scope: source-line
      status: justified
      reason: retireReqNumReg 为 11-bit 寄存器，更新时只把至多 8 个零扩展的 5-bit retireReqNumVec_r 项相加（VirtualStoreQueue.sv:14349-14365）；每项最大31，和上界
        8×31=248<256，因此第8位（以及更高位）在任何配置和任意输入下恒为0，无法翻转；design spec R-RETIRE-PREFIX 规定每拍最多8槽退休、2.1 节规定 numLsElem 为5-bit。
  review:
    run: results/20261226T021020Z-50a8e746
    source: ut_project/docs/spec/verification/VirtualStoreQueue.md
    observation: 综合复核复用当前已签名完整全量 results/20261226T021020Z-50a8e746（full_selection=true, 51 PASS / 0 FAIL，含 34 既有 + 12 随机 + 5 原生覆盖定向节点，seed=606294，build=570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0，receipt 签名 ee8c093fb3c96744e5d1141853411fd71c0093bf957e88368b6693886acf3e87，receipt 记录的 RTL/source hash 与 inspect 一致）。按当前工件依次审计 groups、checkpoints、refine、random、line_coverage、static、static_validation、comprehensive 均通过；derive 模式 documents={} 无独立输入文档，line_map 审计通过且未建物理行映射。需求/场景对账：9 个行为族、17 条 requirement、35 个声明场景（19 active 均有带标签且 call 阶段 PASS 的真实 DUT 节点，经独立输入历史账本 lifecycle.py 与 checker.py checkpoint 实际比较并核对 finish 零未核对义务；15 deferred 与 1 out-of-domain 均保留 reason/承接方与关闭条件）；静态审查 8 个候选维持 2 个 out-of-domain、6 个 unconfirmed、0 个 rtl，因 RTL 源码 hash 未变、当前全量无失败 nodeid 且 receipt waveforms={} 无同轮原生波形，无新证据升级。功能覆盖当前全量 functional-coverage.json coverage=100.0/covered=true、9 个正式组全达标；原生覆盖当前全量 line 10210/10212、branch 295/298、toggle 5352/5353，已采集零点均以结构/合法域依据处置（line 2、branch 3、toggle 1 justified），effective 覆盖 100%/100%/100%，审阅对应当前 run 与 build。全部依据仍为 derive 模式 inferred/open，无 confirmed 独立输入；无失败节点、不建空问题报告。
    next_action: 当前全量仅作为本推断范围的有效证据复用，不构成硬件通过或独立合同确认；需设计负责人提供固定版本独立规格后确认/关闭以下残余：numLsElem=16 与 0-flow 合法域、同拍 raw redirect+dispatch 与 redirectPtr.valid/enq 优先级、deqCount 缺失下 deqPtr 与真实 PSQ 消费事件等价性、redirect level/相位与连续 redirect/恢复选择、reset 断言瞬间旧 sync payload 与收敛窗口、无公开 ready/canAccept 的容量阻塞、empty 是否含物理在途、恢复期 ROB head 语义，以及 8 个静态候选的消费者合同；RTL/参数/测试/覆盖定义变化时先重建并重跑受影响范围。
```
