
# LoadQueueUncache stage_evidence

## 用例复核（refine_tests）

```yaml
kind: stage_evidence
dut: LoadQueueUncache
reviews:
  refine_tests:
    run: results/20261226T014804Z-dfc647b5
    source: ut_project/docs/spec/verification/LoadQueueUncache.md
    observation: >-
      当前签名全量 results/20261226T014804Z-dfc647b5 为 78/78 PASS（57 个非 selftest
      功能/API/随机/模型节点 + 21 个 selftest/envcheck 设施节点；其中 6 个随机节点、
      44 个 active 场景均有真实执行标签），uncertain=0、unexpected_events=0、ledger
      outstanding=0；functional-coverage.json 17/17 组均为 100% 且 covered=true（7 个
      native 信号组与 10 个 manual 事务行为组），无未命中 bin。覆盖修订说明：前一全量
      results/20261226T013735Z-69e93565 中 loadqueueuncache.rollback_signals 为 91.67%，
      零点为 level.low（high=5492/low=0，seed=571376）。核对 RTL LoadQueueUncache.sv:3490
      与 3508-3541：io_rollback_bits_r_level 仅在 oldestRedirect_valid 时由 oldestOneHot
      OR 更新为 1，且该寄存器无 reset；有效 rollback 恒 level=1，low 仅可能来自随机寄存器
      初值在无效拍的陈旧值（旧全量 011722/seed 387307 曾随机命中），不是功能合同目标。
      按 C-ROLLBACK 仅约束有效拍 level 及事务组 rollback 已只要求 high 的既有依据，将
      coverage.py ROLLBACK_SIGNAL_GROUP.level 同步修订为只要求 high；未降低 goal、未改变
      验收范围，旧全量 013735 保留为问题证据。修订后定向复验 test_rb_oldest_identity PASS，
      再发布本全量，17/17 组 100%。逐场景断言复核：44 个 active 场景均有真实执行节点；
      定向场景逐节点核对独立 oracle 断言，包括排序/过滤/容量与 rollback 身份、NC/MMIO
      仲裁与背压保持、idResp/resp 路由与乱序/共享 sid 合并/mid 16、17、127 越界、wakeup
      身份、bypass s1 paddr 与 s2 128 位复制 data/nderr/derr、exceptionInfo 10 位向量与
      元信息、mmioBusy 稳定性质；test_coverage_refine.py 与 test_coverage_fsm_refine.py
      的场景用例亦逐项比较 observed 与由输入请求/代理账本独立计算的 expected。完成义务
      复核：每个被接受身份经 bind_sid、return_response、await_wakeup、consume、complete
      在有限窗口内结清并由 finish 核对 outstanding=0；被过滤项与容量拒绝项无隐藏 entry/
      副作用，容量拒绝项核对最老被拒身份 rollback；越界 mid 不绑定不误路由，未匹配 sid
      无写回副作用；EXC-MULTI-PRIORITY 同拍多 entry 仅报低索引完整元信息，未获选高索引项
      的后续补报残余按 spec 保留记录。未验证/残余项：spec §7 中 gpaddr 50/64 位语义冲突、
      reset 在途终态、redirect 前两拍窗口、bypass/wakeup/exceptionInfo 精确相位、已取消
      待回包映射与 SID 重叠重用等 gap 仍按合同保留，不因功能覆盖 100% 视为已验证。
    next_action: >-
      保留当前签名全量作为本阶段覆盖与用例复核证据；后续修改测试或 coverage 定义后须
      重跑定向复验受影响节点并发布新的当前签名全量，再复核覆盖与逐场景断言。spec §7
      所列残余 gap 待设计负责人/用户确认独立合同后再补激励与比较，不以覆盖 bin 命中替代。
  random:
    run: results/20261226T014804Z-dfc647b5
    source: ut_project/docs/spec/verification/LoadQueueUncache.md
    observation: 当前签名全量 results/20261226T014804Z-dfc647b5 为 78/78 PASS（seed=571376，78 个用例中 6 个为 @pytest.mark.random 真实原生 DUT
      节点，无 FAIL/uncertain）。6 个随机节点均 selftest=false、roles 含 random、native_duts 非空且 declared_native_seed=571376，内部固定 PRNG 种子 0x51A7E001..006
      保证可复现；覆盖 31 个场景（有约束随机 lane/年龄/属性混合、容量-拒绝-回收多轮、NC 两级 RR waiter 集合、共享 SID 唤醒/合并、异常优先级），逐身份独立账本核对握手顺序、字段传播、唤醒/bypass/exceptionInfo
      与完成义务，不替代定向 expected。其余 33 个场景（13 个 active 的简单穷举/确定性组合，19 个 deferred 与 1 个 out-of-domain）按 reason 记为 not-applicable。调试期前两次定向
      run 的失败已定位为随机激励/判据兼容性问题并修正，未发现 DUT FAIL。
    next_action: 保留当前签名全量及 6 个随机节点的证据；后续若修改随机测试或 seed，须先精准定向复验 tests/test_random_scenarios.py 并重发当前全量，按当前用例回执复核 nodeid、roles/scenarios、native_duts
      与 declared_native_seed。
    strategies:
    - scenario: SORT-LANE-PERM
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机 3 路稀疏/全有效 lane 与 ROB 年龄窗口，校验握手顺序、身份集合与完成义务
    - scenario: SORT-SPARSE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机稀疏 lane 掩码与年龄偏移，独立账本核对仅有效 lane 入队并按年龄顺序完成
    - scenario: SORT-FORMER-WRAP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机 flag/value 回绕窗口与 isFormer 组合，独立总序模型核对身份顺序
    - scenario: FILTER-EXCEPTION
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_filtered_redirect_and_bypass_mismatch
      seed: 571376
      constraints: 随机异常位组合（10 导出位）与合法项混合，核对过滤项无副作用且合法项完成
    - scenario: FILTER-REDIRECT-NOW
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_filtered_redirect_and_bypass_mismatch
      seed: 571376
      constraints: 随机当前拍 redirect 覆盖/不覆盖身份，核对被覆盖项过滤、未覆盖项正常完成且不误报 rollback
    - scenario: FILTER-MIXED-COMPRESS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_filtered_redirect_and_bypass_mismatch
      seed: 571376
      constraints: 随机 3 路混合异常/need_rep/属性过滤与合法项，核对压缩入队与过滤项零副作用
    - scenario: ALLOC-COMPRESS-123
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机 1/2/3 路合法请求，独立身份账本核对每身份唯一 entry 生命周期与完成
    - scenario: ALLOC-FILL16
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_and_rollback
      seed: 571376
      constraints: 随机批次填满 16 槽后提交第 17 项，核对容量拒绝与无隐藏 entry
    - scenario: ALLOC-FREE-REUSE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机消费/取消释放与后续新请求，核对槽位复用且旧身份不复活
    - scenario: CAP-REMAIN-012
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_and_rollback
      seed: 571376
      constraints: 随机剩余容量 0/1/2 与 1/2/3 lane 请求，核对接受集合、最老被拒项 rollback
    - scenario: CAP-MULTI-ROUND
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_and_rollback
      seed: 571376
      constraints: 随机多轮满池-拒绝-回收-重用，核对每轮 rollback 与跨轮身份无混淆
    - scenario: RB-OLDEST-IDENTITY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_and_rollback
      seed: 571376
      constraints: 随机容量拒绝年龄集合，核对 rollback 身份为最老被拒项
    - scenario: RB-MULTI-REUSE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_and_rollback
      seed: 571376
      constraints: 随机 rollback 后重用与多轮拒绝，核对独立 rollback 与身份不残留
    - scenario: ARB-NC-RR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_nc_rr_waiter_sets
      seed: 571376
      constraints: 随机 NC waiter 集合与到达顺序，两级 RR 独立模型核对握手顺序
    - scenario: ARB-REQ-FIELDS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机合法请求字段与仲裁混合场景，核对请求字段传播与仲裁行为
    - scenario: ID-MID-ROUTE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机 mid/sid 分配与响应路由，核对 id 返回与身份对应
    - scenario: ID-RESP-MERGE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机共享 SID 多身份响应到达，核对合并与逐身份消费
    - scenario: ID-RESP-OUT-OF-ORDER
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机乱序响应返回，核对逐身份路由与握手/响应序
    - scenario: WAKE-MMIO-MULTI
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_wake_multi_shared_sid
      seed: 571376
      constraints: 随机共享 SID 多 MMIO 唤醒，核对唤醒身份集合与消费顺序
    - scenario: WAKE-NC-MULTI
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_wake_multi_shared_sid
      seed: 571376
      constraints: 随机共享 SID 多 NC 唤醒，核对唤醒身份集合与消费顺序
    - scenario: WAKE-CROSS-TYPE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机 MMIO/NC 混合在途项，核对交叉类型唤醒无串扰
    - scenario: BYP-MATCH-TYPE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_filtered_redirect_and_bypass_mismatch
      seed: 571376
      constraints: 随机 MMIO/NC 响应类型与 replay 匹配/不匹配，核对仅匹配项产生 bypass
    - scenario: BYP-RESP-FIELDS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机响应 data/error/nderr/derr 字段，核对 bypass s1/s2 传播 128 位复制语义
    - scenario: BYP-NONMATCH-NOSIDE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_filtered_redirect_and_bypass_mismatch
      seed: 571376
      constraints: 随机不匹配类型 replay，核对无 bypass 副作用且原响应仍可由正确路径消费
    - scenario: BYP-ERROR-DOMAIN
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机错误域组合，核对 bypass 错误传播与身份路由
    - scenario: EXC-VECTOR-10BITS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机 10 位异常向量输入组合，核对过滤及异常路径一致性
    - scenario: EXC-META
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机异常元信息组合，核对 exceptionInfo 身份与元信息完整
    - scenario: EXC-MULTI-PRIORITY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_exception_priority
      seed: 571376
      constraints: 随机同拍多异常 entry，核对低索引优先与逐项完成
    - scenario: REUSE-NORMAL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机 SID 完成后再分配，核对正常复用无残留响应
    - scenario: IDLE-MMIO-BUSY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机 MMIO 在途与空闲交替，核对 mmioBusy 稳定与完成
    - scenario: IDLE-NO-SIDE-EFFECT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_legal_traffic_roundtrips
      seed: 571376
      constraints: 随机空闲拍穿插，核对空闲阶段无额外请求/唤醒/rollback 副作用
    - scenario: FILTER-NEEDREP
      status: not-applicable
      reason: need_rep/cause_0 仅 4 种布尔组合且已有定向模板逐项覆盖；随机不增加输入、历史或组合空间
    - scenario: FILTER-ATTR
      status: not-applicable
      reason: nc/mmio 合法属性类仅 3 种，定向场景已穷举；随机不增加可区分样本
    - scenario: CAP-CONCURRENT-FREE
      status: not-applicable
      reason: 同拍 allocate/free 的精确 FreeList 可见性与延迟合同未确认；随机只会混淆逐拍容量账本，应保留定向+gap
    - scenario: RB-REDIRECT-COVER
      status: not-applicable
      reason: rollback 被 redirect 覆盖抑制为单点确定性组合，定向已覆盖；随机不增加新组合
    - scenario: ARB-MMIO-PERMIT
      status: not-applicable
      reason: MMIO 候选仅少量可穷举许可组合，定向已逐项覆盖；随机不增加区分度
    - scenario: ARB-MMIO-SELECT-BLOCK
      status: not-applicable
      reason: 选择阻塞是确定性单点时序行为，定向已覆盖；随机不增加输入空间
    - scenario: ARB-CAND-WITHDRAW
      status: not-applicable
      reason: 候选撤回的精确相位为确定性时序边界，定向已覆盖；随机不增加历史空间
    - scenario: PIPE-HOLD
      status: not-applicable
      reason: 背压保持为两态确定性协议行为，定向已覆盖；随机不增加组合空间
    - scenario: PIPE-REDIRECT-KEEP
      status: not-applicable
      reason: 单拍 redirect 保持/覆盖组合由定向模板逐项验证，随机不增加历史组合
    - scenario: PIPE-MMIO-PRIORITY
      status: not-applicable
      reason: MMIO 管道优先级为少量确定性组合，定向已覆盖；随机无新增空间
    - scenario: ID-MID-OOR
      status: not-applicable
      reason: mid 越界 16/17/127 为离散边界三类，定向已穷举；随机不增加取值空间
    - scenario: ID-RESP-UNMATCHED
      status: not-applicable
      reason: 未匹配 sid 无副作用为单点确定性反例，定向已覆盖；随机不增加空间
    - scenario: BYP-REPEAT-LANE
      status: not-applicable
      reason: 重复 lane 握手为确定性协议组合，定向已覆盖；随机不增加历史或字段空间
    - scenario: FILTER-REDIRECT-WINDOW
      status: not-applicable
      reason: deferred：redirect 前 1/2 拍窗口合同冲突且缺独立预期；未确认前随机不能建立正误判定
    - scenario: FILTER-NC-MMIO-BOTH
      status: not-applicable
      reason: deferred：nc 与 mmio 同置的合法域/优先级缺上游编码合同；随机可能生成非法或无预期输入
    - scenario: ALLOC-FREELIST-LATENCY
      status: not-applicable
      reason: deferred：真实 FreeList 预分配/回收延迟缺独立合同与槽位观察；随机无法逐拍比较
    - scenario: CAP-REJECT-CYCLE
      status: not-applicable
      reason: deferred：拒绝输入到 rollback 的精确拍相位合同未确认；随机化相位只产生无预期样本
    - scenario: RB-REDIRECT-WINDOW
      status: not-applicable
      reason: deferred：redirect 覆盖 rollback 的前 1/2 拍窗口合同未确认；随机无法判定预期
    - scenario: RB-CHECKPOINT
      status: not-applicable
      reason: deferred：rollback checkpoint 精确语义与拍序缺独立合同；随机不适用
    - scenario: ARB-MASK-MAP
      status: not-applicable
      reason: deferred：仲裁掩码映射合同未确认；随机无法定义独立预期
    - scenario: ARB-MMIO-MULTI
      status: not-applicable
      reason: deferred：多 MMIO 候选并发语义合同未确认；随机不适用
    - scenario: PIPE-PHASE
      status: not-applicable
      reason: deferred：管道精确拍相位合同未确认；随机无法逐拍核对
    - scenario: ID-RESP-CANCELLED
      status: not-applicable
      reason: deferred：已取消待回包映射合同缺失；随机无法建立独立预期
    - scenario: ID-PROTOCOL-DUP
      status: not-applicable
      reason: out-of-domain：协议明确不保证重复响应，不在本层验证域；随机不适用
    - scenario: WAKE-CANCEL-VISIBILITY
      status: not-applicable
      reason: deferred：取消后唤醒可见性边界合同未确认；随机不适用
    - scenario: BYP-PHASE
      status: not-applicable
      reason: deferred：bypass 精确拍相位合同未确认；随机无法建立逐拍比较
    - scenario: EXC-TIMING
      status: not-applicable
      reason: deferred：exceptionInfo 精确时序合同未确认；随机不适用
    - scenario: RESET-INFLIGHT
      status: not-applicable
      reason: deferred：在途复位收敛语义缺独立合同；随机可能生成无预期状态
    - scenario: FLUSH-STAGES
      status: not-applicable
      reason: deferred：flush 跨级合同未确认；随机无法独立判定
    - scenario: REUSE-OVERLAP
      status: not-applicable
      reason: deferred：SID 重叠重用合同未确认；随机不适合越权定义合法域
    - scenario: OBS-READY
      status: not-applicable
      reason: deferred：背压 ready 接口合同为 open gap；随机不能替代合同确认
    - scenario: OBS-GPADDR
      status: not-applicable
      reason: deferred：gpaddr 50/64 位语义冲突未确认；随机无法定义独立预期
    - scenario: OBS-REQDATA
      status: not-applicable
      reason: deferred：uncache.req.data 常量 0 与消费者需求未确认；随机不适用
  line_coverage:
    run: results/20261226T014804Z-dfc647b5
    source: ut_project/docs/spec/verification/LoadQueueUncache.md
    observation: 已复核当前签名全量 results/20261226T014804Z-dfc647b5（78/78 PASS，seed=571376，功能覆盖 17/17 组 100%）：native 原始 line 3146/3148 (99.94%)、branch
      420/442 (95.02%)、toggle 31207/33086 (94.32%)，与前一全量 013735 同构建同计数（build 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66）；
      新增 test_coverage_fsm_refine.py 覆盖 16 个 entry 的 state0/state1/state3 redirect 取消、wakeup 低槽位优先级竞争（state3 wakeup else）与
      state4 Out-valid 等待（state4 else）及 16 项共享 sid 正常完成。剩余零点逐项处置：line 2 点为 picker 生成 DPI finish 回调（非 DUT 功能）；branch 22 点含
      21 个 initial 块 if(reset) else 仿真初始化分支与 1 个 slot0 state3 wakeup 不可达 else（nc|mmio 准入不变量）；toggle 1879 点中 196 点为常量绑定（仲裁 id、cmd、data）
      justified，1683 点为有限激励模式未翻转 optional（toggle 目标 90% 已满足）。coverage.py 修订仅修正 rollback_signals.level 的无效 low bin（有效拍 level 恒 1），
      不改变 native 计数与零点。不把覆盖处置当作硬件功能或 open 合同通过。
    next_action: 保留当前签名全量作为覆盖与用例复核证据；后续若修改测试/coverage/构建/seed，须先定向复验受影响节点并重发当前全量，再按新零点复核；LQU-FLUSH/RESET-INFLIGHT 等规格 open 残余继续按验证规格保留，不因覆盖处置视为硬件通过。
    uncovered:
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/BitMapFreeList_3.sv
      line: 546
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 260
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/PipelineRegModule.sv
      line: 140
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 266
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 278
      group:
        scope: source-line
      status: justified
      reason: 不可达 else 分支：UncacheEntry.sv:278 位于 state==3 且 _GEN_4==0 时的 wakeup 条件判断；FILTER-ATTR/LQU-FILTER 要求被接受 entry 必为 nc|mmio
        至少一位为 1，且 _GEN_4=needFlush|needFlushReg=0 蕴含 needFlushReg=0，故 io_mmioWakeup_valid_0|io_ncWakeup_valid_0 必为 1，该 else
        分支对合法准入 entry 不可达；已用独立准入谓词与所有合法场景核对。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 423
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_1.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_2.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: branch
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 3729
      group:
        scope: source-line
      status: justified
      reason: 仿真初始化块分支：位于 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 生成的 initial 块 `if (reset)` 路径（寄存器随机/复位初始化，非综合时钟逻辑）；本签名全量在 time
        0 复位为高，已执行 if 分支（初始化赋值行命中），else（time 0 reset=0）分支未执行；DUT 时钟复位行为由 always 块同步/异步复位路径覆盖；LQU-RESET 在途终态仍按验证规格保留 open，不以此断言复位通过。
    - metric: line
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 409
      status: justified
      reason: picker 生成的顶层 LoadQueueUncache_top.sv 中 DPI-C finish 回调函数 finish_DTcbsB998LC（function void finish_DTcbsB998LC;
        $finish; endfunction）；本工程 pytest/Toffee 通过 Python dut.Finish() 结束仿真，从不调用该 DPI 回调；属于生成 harness 辅助代码而非 DUT 功能逻辑，故不适用。
    - metric: line
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 410
      status: justified
      reason: picker 生成的顶层 LoadQueueUncache_top.sv 中 DPI-C finish 回调函数 finish_DTcbsB998LC（function void finish_DTcbsB998LC;
        $finish; endfunction）；本工程 pytest/Toffee 通过 Python dut.Finish() 结束仿真，从不调用该 DPI 回调；属于生成 harness 辅助代码而非 DUT 功能逻辑，故不适用。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/BitMapFreeList_3.sv
      line: 71
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 54
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 57
      group:
        scope: source-line
      status: justified
      reason: 结构性常量绑定：TwoLevelRRArbiter_1 将 FastArbiter_2 的 io_in_0..7_bits_id 固定连接为常量 0..7（LoadQueueUncache/TwoLevelRRArbiter_1.sv
        低层仲裁实例端口），这些位在硬件上不可能翻转；仲裁身份与顺序由独立账本场景覆盖。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 65
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 68
      group:
        scope: source-line
      status: justified
      reason: 结构性常量绑定：TwoLevelRRArbiter_1 将 FastArbiter_2 的 io_in_0..7_bits_id 固定连接为常量 0..7（LoadQueueUncache/TwoLevelRRArbiter_1.sv
        低层仲裁实例端口），这些位在硬件上不可能翻转；仲裁身份与顺序由独立账本场景覆盖。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 79
      group:
        scope: source-line
      status: justified
      reason: 结构性常量绑定：TwoLevelRRArbiter_1 将 FastArbiter_2 的 io_in_0..7_bits_id 固定连接为常量 0..7（LoadQueueUncache/TwoLevelRRArbiter_1.sv
        低层仲裁实例端口），这些位在硬件上不可能翻转；仲裁身份与顺序由独立账本场景覆盖。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 87
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 90
      group:
        scope: source-line
      status: justified
      reason: 结构性常量绑定：TwoLevelRRArbiter_1 将 FastArbiter_2 的 io_in_0..7_bits_id 固定连接为常量 0..7（LoadQueueUncache/TwoLevelRRArbiter_1.sv
        低层仲裁实例端口），这些位在硬件上不可能翻转；仲裁身份与顺序由独立账本场景覆盖。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 98
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 101
      group:
        scope: source-line
      status: justified
      reason: 结构性常量绑定：TwoLevelRRArbiter_1 将 FastArbiter_2 的 io_in_0..7_bits_id 固定连接为常量 0..7（LoadQueueUncache/TwoLevelRRArbiter_1.sv
        低层仲裁实例端口），这些位在硬件上不可能翻转；仲裁身份与顺序由独立账本场景覆盖。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 109
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 112
      group:
        scope: source-line
      status: justified
      reason: 结构性常量绑定：TwoLevelRRArbiter_1 将 FastArbiter_2 的 io_in_0..7_bits_id 固定连接为常量 0..7（LoadQueueUncache/TwoLevelRRArbiter_1.sv
        低层仲裁实例端口），这些位在硬件上不可能翻转；仲裁身份与顺序由独立账本场景覆盖。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 120
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 123
      group:
        scope: source-line
      status: justified
      reason: 结构性常量绑定：TwoLevelRRArbiter_1 将 FastArbiter_2 的 io_in_0..7_bits_id 固定连接为常量 0..7（LoadQueueUncache/TwoLevelRRArbiter_1.sv
        低层仲裁实例端口），这些位在硬件上不可能翻转；仲裁身份与顺序由独立账本场景覆盖。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 134
      group:
        scope: source-line
      status: justified
      reason: 结构性常量绑定：TwoLevelRRArbiter_1 将 FastArbiter_2 的 io_in_0..7_bits_id 固定连接为常量 0..7（LoadQueueUncache/TwoLevelRRArbiter_1.sv
        低层仲裁实例端口），这些位在硬件上不可能翻转；仲裁身份与顺序由独立账本场景覆盖。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 142
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/FastArbiter_2.sv
      line: 169
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/PipelineRegModule.sv
      line: 54
      group:
        scope: source-line
      status: justified
      reason: 结构性常量绑定：LoadQueueUncache.sv:6704/6773 将 pipelineReg.io_in_bits_cmd 固定 5'h0、io_in_bits_data 固定 64'h0，故 cmd/data
        寄存与输出位恒 0；设计规格 LQU-ARB 明确总线请求 cmd 固定 M_XRD=0，LQU-OBS-REQDATA 明确生成件 uncache.req.data 常量 0，这些位不可能翻转。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/PipelineRegModule.sv
      line: 55
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/PipelineRegModule.sv
      line: 57
      group:
        scope: source-line
      status: justified
      reason: 结构性常量绑定：LoadQueueUncache.sv:6704/6773 将 pipelineReg.io_in_bits_cmd 固定 5'h0、io_in_bits_data 固定 64'h0，故 cmd/data
        寄存与输出位恒 0；设计规格 LQU-ARB 明确总线请求 cmd 固定 M_XRD=0，LQU-OBS-REQDATA 明确生成件 uncache.req.data 常量 0，这些位不可能翻转。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/PipelineRegModule.sv
      line: 59
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/PipelineRegModule.sv
      line: 68
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/PipelineRegModule.sv
      line: 70
      group:
        scope: source-line
      status: justified
      reason: 结构性常量绑定：LoadQueueUncache.sv:6704/6773 将 pipelineReg.io_in_bits_cmd 固定 5'h0、io_in_bits_data 固定 64'h0，故 cmd/data
        寄存与输出位恒 0；设计规格 LQU-ARB 明确总线请求 cmd 固定 M_XRD=0，LQU-OBS-REQDATA 明确生成件 uncache.req.data 常量 0，这些位不可能翻转。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/PipelineRegModule.sv
      line: 84
      group:
        scope: source-line
      status: justified
      reason: 结构性常量绑定：LoadQueueUncache.sv:6704/6773 将 pipelineReg.io_in_bits_cmd 固定 5'h0、io_in_bits_data 固定 64'h0，故 cmd/data
        寄存与输出位恒 0；设计规格 LQU-ARB 明确总线请求 cmd 固定 M_XRD=0，LQU-OBS-REQDATA 明确生成件 uncache.req.data 常量 0，这些位不可能翻转。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/PipelineRegModule.sv
      line: 85
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/PipelineRegModule.sv
      line: 87
      group:
        scope: source-line
      status: justified
      reason: 结构性常量绑定：LoadQueueUncache.sv:6704/6773 将 pipelineReg.io_in_bits_cmd 固定 5'h0、io_in_bits_data 固定 64'h0，故 cmd/data
        寄存与输出位恒 0；设计规格 LQU-ARB 明确总线请求 cmd 固定 M_XRD=0，LQU-OBS-REQDATA 明确生成件 uncache.req.data 常量 0，这些位不可能翻转。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/PipelineRegModule.sv
      line: 89
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 54
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 64
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 74
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 84
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 94
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 104
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 124
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 134
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 141
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 144
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 145
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 154
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 155
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 161
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 163
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 171
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 172
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 174
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 175
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 185
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 194
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 195
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 204
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 205
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 214
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/TwoLevelRRArbiter_1.sv
      line: 217
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 94
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 105
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 112
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 125
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 128
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 133
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 138
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 152
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 162
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 163
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 199
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 219
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 221
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 225
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry.sv
      line: 230
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_1.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_1.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_1.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_1.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_1.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_1.sv
      line: 128
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_1.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_1.sv
      line: 151
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_1.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_1.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_1.sv
      line: 201
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_1.sv
      line: 222
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_1.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 86
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 92
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 104
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 115
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 132
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 141
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 151
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 152
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 155
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 163
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 166
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 167
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 177
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 201
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 219
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 225
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_10.sv
      line: 233
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 86
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 89
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 111
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 113
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 115
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 131
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 132
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 138
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 141
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 151
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 153
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 154
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 155
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 158
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 160
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 163
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 166
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 201
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 219
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 224
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 225
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 230
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_11.sv
      line: 233
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 89
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 96
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 108
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 111
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 112
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 115
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 128
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 130
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 132
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 136
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 138
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 141
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 150
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 152
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 155
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 156
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 158
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 159
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 163
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 167
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 176
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 201
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 222
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 223
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 225
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 228
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 230
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_12.sv
      line: 233
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 89
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 96
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 108
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 115
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 139
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 141
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 163
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 166
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 167
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 176
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 201
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 231
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_13.sv
      line: 233
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 86
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 89
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 90
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 115
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 139
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 141
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 143
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 146
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 152
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 155
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 157
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 163
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 219
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 231
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 233
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_14.sv
      line: 235
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 89
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 90
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 96
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 108
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 115
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 127
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 128
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 130
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 132
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 136
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 137
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 141
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 146
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 151
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 153
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 156
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 163
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 166
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 167
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 176
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 221
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 222
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 223
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 225
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 228
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 229
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_15.sv
      line: 233
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_2.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_2.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_2.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_2.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_2.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_2.sv
      line: 130
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_2.sv
      line: 135
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_2.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_2.sv
      line: 154
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_2.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_2.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_2.sv
      line: 223
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_2.sv
      line: 227
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_2.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 131
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 135
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 136
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 157
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 201
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 224
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 227
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 228
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_3.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 131
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 132
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 153
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 224
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 225
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_4.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 133
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 150
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 157
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 201
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 226
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_5.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 130
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 131
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 151
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 152
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 223
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 224
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_6.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 141
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 150
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 154
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 155
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 201
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_7.sv
      line: 233
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 128
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 130
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 132
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 150
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 151
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 152
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 154
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 222
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 223
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 225
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_8.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 76
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 86
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 96
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 108
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 111
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 115
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 128
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 130
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 132
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 137
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 141
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 151
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 157
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 158
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 163
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 166
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 176
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 201
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 219
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 222
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 223
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 225
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 229
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/LoadQueueUncache/UncacheEntry_9.sv
      line: 233
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 79
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 80
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 111
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 112
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 121
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 125
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 143
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 144
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 166
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 168
      group:
        scope: source-line
      status: justified
      reason: 结构性常量绑定：顶层 io_uncache_req_bits_data 由 pipelineReg 的常量 0 输入派生（LoadQueueUncache.sv:6773/6917），设计规格 LQU-OBS-REQDATA
        明确生成件 uncache.req.data 为常量 0 且不是有效 store 数据，这些位不可能翻转。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 187
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 198
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 209
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 219
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 228
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 237
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1146
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1147
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1159
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1177
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1178
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1189
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1195
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1196
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1208
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1209
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1444
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1521
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1532
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1543
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1554
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1565
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1576
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1606
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1639
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1651
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1663
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1675
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1681
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1687
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1693
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1699
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1705
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1713
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1776
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1788
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1794
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1806
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1820
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache.sv
      line: 1885
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 36
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 37
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 52
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 68
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 69
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 78
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 82
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 100
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 101
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 123
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 125
      group:
        scope: source-line
      status: justified
      reason: 结构性常量绑定：顶层 io_uncache_req_bits_data 由 pipelineReg 的常量 0 输入派生（LoadQueueUncache.sv:6773/6917），设计规格 LQU-OBS-REQDATA
        明确生成件 uncache.req.data 为常量 0 且不是有效 store 数据，这些位不可能翻转。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 144
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 155
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 166
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 176
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 185
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
    - metric: toggle
      build: 0f786e887cadc200166a313e6756730e51cbd093b57d8965d0f0e5935fd89c66
      source: /home/piyan/XS/workspace/output/task-000033/workspace/ut_project/dut/LoadQueueUncache/LoadQueueUncache_top.sv
      line: 194
      group:
        scope: source-line
      status: optional
      reason: 非必验 toggle 缺口：该位属于地址/数据/身份/控制/异常字段在当前有限激励模式下的未翻转位，可达但未被逐位模式枚举；verification spec §2/§3 以事务行为等价类、独立输入/身份/容量/代理账本和字段传播比较覆盖正确性，不要求逐位翻转枚举；当前
        toggle 有效覆盖 94.32% ≥ 配置阈值 90%，按项目依据保留为 optional（仍计入有效覆盖分母）。
  review:
    run: results/20261226T014804Z-dfc647b5
    source: ut_project/docs/spec/verification/LoadQueueUncache.md
    observation: >-
      综合复核以当前签名全量 results/20261226T014804Z-dfc647b5 为准：78/78 PASS
      （57 个非 selftest 功能/API/随机/模型节点 + 21 个 selftest/envcheck 设施节点），
      seed=571376，uncertain=0、unexpected_events=0、ledger outstanding=0；functional
      17/17 组 100% 且 covered=true（含修订后的 rollback_signals.level 只要求 high）；
      native 原始 line 3146/3148 (99.94%)、branch 420/442 (95.02%)、toggle
      31207/33086 (94.32%)，按 line_coverage 审阅处置后阈值均满足（line/branch 有效
      100%，toggle 94.88% ≥ 90%）。已重查 groups/checkpoints/refine/line_map（derive
      模式无输入文档，line_map 不适用）/static_validation/comprehensive/case_batch 均 ok；
      需求 18 条、场景 64 个（44 active、19 deferred、1 out-of-domain）与行为矩阵对账一致；
      44 个 active 场景均有真实原生 DUT 执行节点并逐身份比较与结清，无未分类失败/问题报告；
      静态候选保持 static-review 既有分类（unconfirmed/ruled-out/out-of-domain），本轮无
      新增动态失败，不将静态怀疑当作动态缺陷。随机策略已按当前全量 6 个 @pytest.mark.random
      节点与 seed=571376 重核（31 tested + 33 not-applicable）。前次 refine_tests/random/
      line_coverage 的 run 引用已同步到当前全量；旧全量 013735 的 rollback_signals 91.67%
      作为覆盖模型问题证据保留。残余：spec §7 的复位/取消/flush、redirect 窗口、FreeList
      内部延迟、rollback 周期与 checkpoint、多 MMIO、mask 映射、相位、SID 重用上游合同、
      已取消回包、req/resp 背压、gpaddr 位宽、req.data 常量、mmioBusy 延迟与协议外域等
      open/deferred/out-of-domain 项仍未证明，报告交付不等于硬件验收。
    next_action: >-
      保留当前签名全量及旧全量问题证据；后续若修改 RTL/测试/coverage/seed 须重新发布全量
      并更新对应审阅。上述 open/deferred 残余须由设计负责人/用户提供独立合同或决定后再补
      激励与比较；在此之前不得宣称 LoadQueueUncache 硬件验收通过。
```
