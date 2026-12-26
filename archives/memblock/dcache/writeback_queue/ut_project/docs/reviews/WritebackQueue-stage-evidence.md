
# WritebackQueue stage_evidence

```yaml
kind: stage_evidence
dut: "WritebackQueue"
reviews:
  refine_tests:
    run: results/20261225T123309Z-848fd0ca
    source: ut_project/docs/spec/verification/WritebackQueue.md#4-硬件事务场景与完成义务
    observation: 当前签名 full results/20261225T123309Z-848fd0ca 完整运行 39 节点（16 功能节点 + 9 随机节点 + 14 selftest）全部 PASS/0 FAIL/0 ERROR/0
      UNCERTAIN，覆盖全部 12 个 active 场景并结清完成义务；逐场景复核：WQ-SC-REQ-HANDSHAKE 核对 valid=0 空闲、issue/accept 分离、ready=0 保持与最低空闲 source 0x11/0x12
      分配（test_handshake_and_idle、test_request_backpressure_hold）；WQ-SC-REQ-CAPACITY 接受 18 条并核对 index14/15 边界 source 0x1F/0x20/0x21/0x22、第
      19 条阻塞与释放后 0x11 复用（test_capacity_block_source_boundary_and_reuse）；WQ-SC-RESP-OPCODE 四个参数节点核对 opcode 7/5/6/4 与独立映射一致；WQ-SC-RESP-PARAM-BOUNDARY
      核对 param 0/1/7 等、corrupt 0/1、48-bit 地址含 bit47/bit6、size=6，并含 Release(channel=1, addr bit6=1, param=3, corrupt=1) 合法请求以补齐
      opcode×channel 交叉；WQ-SC-CHANNEL-SELECT 单通道与双通道并发仅在 addr[6] 选中通道有效；WQ-SC-LIFECYCLE-ACK 匹配 ack 释放、错 source/valid=0/提前 ack
      负例保持占用后可复用；WQ-SC-LIFECYCLE-PROBE voluntary=0 无 D ack 等待直接释放且 grant_ready=0；WQ-SC-LIFECYCLE-HOLD C 未完成/等待 ack 期间 source 与字段保持、释放后新请求复用
      0x11；WQ-SC-MULTIBEAT-ORDER 核对 alloc 后装载拍、hasData=1 两拍低半后高半、hasData=0 单拍 data=0；WQ-SC-MULTIBEAT-STALL 核对拍前/拍间 ready=0 稳定、提前
      ack 忽略与恢复后完成；WQ-SC-ARB-LOCK 同通道多条目 hasData=1 两拍连续不交错且另一通道独立完成（不断言优先级）；WQ-SC-RESET-RECOVER 覆盖空闲复位与完成后复位、释放后 ready=1/C valid=0/grant
      ready=0/block=0，并含占用精确地址的 miss check 合法观察与 valid=0 恢复，同时保持 WQ-SC-MISS-BLOCK-GRANULARITY 同块不同偏移粒度 deferred 不判定；9 个随机节点覆盖
      REQ-HANDSHAKE、REQ-CAPACITY、RESP-PARAM-BOUNDARY、LIFECYCLE-ACK、LIFECYCLE-HOLD、MULTIBEAT-ORDER、MULTIBEAT-STALL、ARB-LOCK、RESET-RECOVER，使用
      seed=136891 与同一独立 expected/完成义务。checker 在每拍独立比较成功后采样：request/release/ack/multibeat/arb/reset 六组 functional-coverage.json
      均 coverage=100%、goal_met=true、collection_complete=true、has_illegal=false（samples 541/177/141/443/177/104）；request.source
      非接受拍传 -1 计入 unmatched 属观察值非非法命中；selftest 期间正式组采样被暂停。原 refine_tests 引用的旧 full results/20261225T120932Z-4300d2e2 的 30 节点与
      samples 248/83/74/188/83/60 已被当前签名全量取代，代码/构建未变而并入 9 个随机节点。未修改 RTL/预期语义/覆盖 bin/goal。
    next_action: 保留 6 个 deferred/open 场景不计验证信用（WQ-SC-ADDR-GRANULARITY、WQ-SC-LIFECYCLE-DACK-CHANNEL、WQ-SC-ARB-PRIORITY、WQ-SC-MISS-BLOCK-GRANULARITY、WQ-SC-RESET-INFLIGHT、WQ-SC-PERF-EVENTS，需设计
      owner 独立规格）；后续阶段执行综合复核，本记录不替代硬件验收。
  random:
    source: ut_project/docs/spec/verification/WritebackQueue.md#4-硬件事务场景与完成义务
    observation: 按 verification 规格逐场景判断随机是否增加输入、历史或组合空间：9 个 active 场景用 @pytest.mark.random 真实 DUT 节点覆盖（REQ-HANDSHAKE、REQ-CAPACITY、RESP-PARAM-BOUNDARY、LIFECYCLE-ACK、LIFECYCLE-HOLD、MULTIBEAT-ORDER、MULTIBEAT-STALL、ARB-LOCK、RESET-RECOVER），由请求历史与
      transactions.py 独立 expected 比较并在每拍/每 ack 结清；RESP-OPCODE、CHANNEL-SELECT、LIFECYCLE-PROBE 为简单可穷举行为保持定向覆盖，6 个 deferred/open
      场景无独立判据不作随机断言。已修正 conftest native_dut fixture 的 seed 接线：原 _requested_seed 读取不存在的 --seed 导致回退为 1，现读取 toffee_ut_seed（136891）并经
      xsp.XSeed 传递给原生构造器，同时声明 toffee_ut_seed 用户属性；随机节点与定向运行均使用 seed=136891，receipt requested_seed 与 declared_native_seed 一致。
    next_action: 保留 6 个 deferred/open 场景的未证明状态；后续全量复核确认随机节点、seed 与功能覆盖仍满足要求，不把随机替代关键定向组合。
    strategies:
    - scenario: WQ-SC-REQ-HANDSHAKE
      status: tested
      nodeid: tests/test_api_random.py::test_random_handshake_stream
    - scenario: WQ-SC-REQ-CAPACITY
      status: tested
      nodeid: tests/test_api_random.py::test_random_capacity_fill_block_and_reuse
    - scenario: WQ-SC-ADDR-GRANULARITY
      status: not-applicable
      reason: deferred/open：io.req 地址冲突粒度（完整 48-bit vs 同块 addr[47:6]）无独立设计规格裁决，不能定义随机 expected；保持 gap/deferred，由设计 owner 提供裁决后补测。
    - scenario: WQ-SC-RESP-OPCODE
      status: not-applicable
      reason: opcode 仅由 (hasData,voluntary) 的 4 种合法组合穷举决定，定向 test_response_opcode 已逐组合核对 opcode 7/5/6/4；随机不增加输入、历史或组合空间。
    - scenario: WQ-SC-RESP-PARAM-BOUNDARY
      status: tested
      nodeid: tests/test_api_random.py::test_random_response_field_boundaries
    - scenario: WQ-SC-CHANNEL-SELECT
      status: not-applicable
      reason: 通道选择仅由 addr[6] 的 0/1 两个取值及单/双通道并发构成，定向 test_channel_select_single_and_concurrent 已逐值穷举且两通道可同时 valid；随机不增加有效组合空间。
    - scenario: WQ-SC-LIFECYCLE-ACK
      status: tested
      nodeid: tests/test_api_random.py::test_random_lifecycle_ack_and_negative_controls
    - scenario: WQ-SC-LIFECYCLE-PROBE
      status: not-applicable
      reason: voluntary=0 的释放规则确定且 hasData 仅 0/1 两种拍数，定向 test_lifecycle_probe_no_ack 已覆盖无 D ack 等待、grant_ready=0 与 source 复用；随机不增加输入或历史空间。
    - scenario: WQ-SC-LIFECYCLE-HOLD
      status: tested
      nodeid: tests/test_api_random.py::test_random_lifecycle_hold_and_reuse
    - scenario: WQ-SC-LIFECYCLE-DACK-CHANNEL
      status: not-applicable
      reason: deferred/open：D ack 通道关联义务未确认（RTL 仅按 source 匹配），无独立 expected；随机刺激统一在条目自身 addr[6] 通道回 ack，不触发/不判定跨通道行为，保持 gap/deferred。
    - scenario: WQ-SC-MULTIBEAT-ORDER
      status: tested
      nodeid: tests/test_api_random.py::test_random_multibeat_order_and_data
    - scenario: WQ-SC-MULTIBEAT-STALL
      status: tested
      nodeid: tests/test_api_random.py::test_random_multibeat_stall_patterns
    - scenario: WQ-SC-ARB-LOCK
      status: tested
      nodeid: tests/test_api_random.py::test_random_arb_lock_and_channel_independence
    - scenario: WQ-SC-ARB-PRIORITY
      status: not-applicable
      reason: deferred/open：仲裁优先级、公平性及 ready=0 未锁定重仲裁/输出稳定性无独立规格，只有 RTL 实现观察；不能以随机断言最低索引或稳定性，保持 gap/deferred。
    - scenario: WQ-SC-MISS-BLOCK-GRANULARITY
      status: not-applicable
      reason: deferred/open：miss 阻塞粒度（同块 addr[47:6] vs 完整 48-bit）存在文档与 RTL 冲突，且上游响应出域；无独立 expected，随机不驱动歧义粒度，保持 gap/deferred。
    - scenario: WQ-SC-RESET-RECOVER
      status: tested
      nodeid: tests/test_api_random.py::test_random_reset_recover_sequence
    - scenario: WQ-SC-RESET-INFLIGHT
      status: not-applicable
      reason: deferred/open：在途复位取消/补发/回报语义及 assert/deassert 时序未确认，RTL 清零仅为观察；随机仅做空闲与完成后复位恢复，不判定在途取消，保持 gap/deferred。
    - scenario: WQ-SC-PERF-EVENTS
      status: not-applicable
      reason: deferred/open：perf 事件定义、阈值边界（含 count==4）、两级寄存延迟与 reset/初值语义无独立合同；RTL 观察不能作为随机 expected，保持 gap/deferred。
  line_coverage:
    run: results/20261225T123309Z-848fd0ca
    source: ut_project/docs/spec/design/WritebackQueue.md#1-范围实例与参数
    observation: 当前签名 full results/20261225T123309Z-848fd0ca（seed=136891，39 PASS/0 FAIL）原生计数实际采集：line 294/296=99.32%、branch
      31/34=91.18%、toggle 3302/3302=100%，build=853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76；与同 build 上一份
      full results/20261225T120932Z-4300d2e2 双向对账：新增命中 2 个 line 零点（WritebackEntry_15.sv:106-107）、0 回零（line 292→294，branch 31→31，toggle
      3302→3302，当前零点集为旧零点集子集）。共 5 个已采集零点，逐点核对源码与规格后全部为生成包装/时间 0 初始化（initial 块单次执行）结构点，按独立依据登记 justified：line 2 点（WritebackQueue_top.sv:123-124
      DPI finish 回调外壳）、branch 3 点（三处 ENABLE_INITIAL_REG_ initial 块的 if(reset) else 分支）；无功能 RTL 行为零点，有效覆盖率 line 294/(296-2)=100%、branch
      31/(34-3)=100%、toggle 100%，三指标均达配置阈值（line 99、branch 99、toggle 90）。
    next_action: 保留 5 项 justified 独立依据；不把 justified 视为全行 100% 或功能通过，6 个 deferred/open 场景仍为未证明要求；若 RTL、构建参数、生成包装或合法启动初值变化，则重新采集当前全量并按受影响零点复评。
    uncovered:
    - metric: branch
      build: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
      source: /home/piyan/XS/workspace/output/task-000010/workspace/WritebackQueue/WritebackEntry.sv
      line: 180
      group:
        scope: source-line
      status: justified
      reason: 该零点为 ENABLE_INITIAL_REG_ 生成的 initial 块内 if(reset) 的 else 分支（L139-L188 的 L180）；initial 块仅在仿真 t=0 执行一次，其条件取值由构建固定初值决定，之后任何端口事务或
        ResetDriver 的复位脉冲都不能重新进入该块，故该分支在本构建的固定启动状态下结构不可达；运行期异步复位由 always @(posedge clock or posedge reset) 处理并由 WQ-SC-RESET-RECOVER（验收
        PASS）核对，验证规格 §1.2 也规定正常事务只在复位释放后送入。
    - metric: branch
      build: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
      source: /home/piyan/XS/workspace/output/task-000010/workspace/WritebackQueue/WritebackEntry_15.sv
      line: 180
      group:
        scope: source-line
      status: justified
      reason: 该零点为 ENABLE_INITIAL_REG_ 生成的 initial 块内 if(reset) 的 else 分支（L139-L188 的 L180）；initial 块仅在仿真 t=0 执行一次，其条件取值由构建固定初值决定，之后任何端口事务或
        ResetDriver 的复位脉冲都不能重新进入该块，故该分支在本构建的固定启动状态下结构不可达；运行期异步复位由 always @(posedge clock or posedge reset) 处理并由 WQ-SC-RESET-RECOVER（验收
        PASS）核对，验证规格 §1.2 也规定正常事务只在复位释放后送入。
    - metric: branch
      build: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
      source: /home/piyan/XS/workspace/output/task-000010/workspace/ut_project/dut/WritebackQueue/WritebackQueue.sv
      line: 1021
      group:
        scope: source-line
      status: justified
      reason: 该零点为 ENABLE_INITIAL_REG_ 生成的 initial 块内 if(reset) 的 else 分支（L946-L1065 的 L1021）；initial 块仅在仿真 t=0 执行一次，其条件取值由构建固定初值决定，之后任何端口事务或
        ResetDriver 的复位脉冲都不能重新进入该块，故该分支在本构建的固定启动状态下结构不可达；运行期异步复位由 always @(posedge clock or posedge reset) 处理并由 WQ-SC-RESET-RECOVER（验收
        PASS）核对，验证规格 §1.2 也规定正常事务只在复位释放后送入。
    - metric: line
      build: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
      source: /home/piyan/XS/workspace/output/task-000010/workspace/ut_project/dut/WritebackQueue/WritebackQueue_top.sv
      line: 123
      status: justified
      reason: WritebackQueue_top.sv 是 BuildToffeeDUT 生成的仿真包装顶层，不在设计 filelist.f 的 WritebackEntry.sv/WritebackEntry_15.sv/WritebackQueue.sv
        内（design 规格 §1）；L123 为 DPI-C finish 回调函数定义头、L124 为仅在其函数体内的 $finish，正常仿真由 conftest.py#L33 的 Python 层 dut.Finish() 收尾而不调用该回调，两行均属仿真控制外壳而非
        DUT 功能逻辑，无对应端口事务或行为场景。
    - metric: line
      build: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
      source: /home/piyan/XS/workspace/output/task-000010/workspace/ut_project/dut/WritebackQueue/WritebackQueue_top.sv
      line: 124
      status: justified
      reason: WritebackQueue_top.sv 是 BuildToffeeDUT 生成的仿真包装顶层，不在设计 filelist.f 的 WritebackEntry.sv/WritebackEntry_15.sv/WritebackQueue.sv
        内（design 规格 §1）；L123 为 DPI-C finish 回调函数定义头、L124 为仅在其函数体内的 $finish，正常仿真由 conftest.py#L33 的 Python 层 dut.Finish() 收尾而不调用该回调，两行均属仿真控制外壳而非
        DUT 功能逻辑，无对应端口事务或行为场景。
  review:
    run: results/20261225T123309Z-848fd0ca
    source: ut_project/docs/spec/verification/WritebackQueue.md#7-残余未分类项与退出义务
    observation: 综合复核以当前签名 full results/20261225T123309Z-848fd0ca（seed=136891、full_selection=true、build=853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76、39
      PASS/0 FAIL/0 ERROR/0 UNCERTAIN：16 功能节点 + 9 随机节点 + 14 selftest）为唯一基线；RTL、构建与测试选择未变，复用该有效完整运行，未修改 RTL 或放宽目标。依次调用 UTProject(audit)
      groups、checkpoints、refine、random 均 ok：设计侧 6 behavior_groups / 11 requirements（全部 inferred 或 open，无 confirmed）/ 11 checkpoints
      引用完整，验证侧 18 个场景与 behavior_matrix（12 active、6 deferred/gap）一致，无后期增删造成的悬空引用。逐场景对账：12 个 active 场景均由当前 full 中 test_api_functional.py
      定向节点或 test_api_random.py 随机节点在真实 native DUT 上执行，由 transactions.py 独立 expected 在 C 握手与 D ack 事件逐字段比较并结清完成义务；9 个 tested
      随机策略的 nodeid 均存在于当前 full 且声明 seed=136891；6 个 deferred/open 场景（WQ-SC-ADDR-GRANULARITY、WQ-SC-LIFECYCLE-DACK-CHANNEL、WQ-SC-ARB-PRIORITY、WQ-SC-MISS-BLOCK-GRANULARITY、WQ-SC-RESET-INFLIGHT、WQ-SC-PERF-EVENTS）无独立判据、不计验证信用。功能覆盖按当前
      full 重查：functional-coverage.json 顶层 coverage=100%、covered=true，6 组 writeback_queue.{request,release,ack,multibeat,arb,reset}
      均 coverage=100%、goal=100%、goal_met=true、items_goal_met=true、has_illegal=false、collection_complete=true、samples=541/177/141/443/177/104，无非法命中；旧
      refine 记录 248/83/74/188/83/60 的差异来自当前 full 并入 9 个随机节点。原生覆盖审阅仍对应本 run：CoverageInfo 返回 line 294/296=99.32%（阈值 99，met，2 justified）、branch
      31/34=91.18%（阈值 99，met，3 justified）、toggle 3302/3302=100%（阈值 90，met），review.state=complete、gaps=0、unreviewed_total=0；5
      个零点为生成包装/初始块（WritebackQueue_top.sv:123-124、WritebackEntry.sv:180、WritebackEntry_15.sv:180、ut_project/dut/WritebackQueue/WritebackQueue.sv:1021），依据沿用
      line_coverage 条目。静态审阅 6 个候选（S-WQ-C-STABLE、S-WQ-GRANT-CH、S-WQ-ADDR-CONFLICT-GRAN、S-WQ-MISS-BLOCK-GRAN、S-WQ-RESET-INFLIGHT、S-WQ-PERF-GAP）在当前
      full 仍无区分性实验与 confirmed 要求，全部保持 unconfirmed；docs/bugs/open 无当前失败记录。冲突与残余披露：自动统计的 39 PASS 与 6 组功能覆盖 100% 只覆盖 12 个 active
      场景及现有覆盖语义，不覆盖全部 inferred/open 要求；因文档模式为 derive、documents={}，全部 11 条 requirement 缺少独立 confirmed 依据，6 个 deferred/open 场景及
      OBS-WQ-GRANT（D 其余字段出域）、OBS-WQ-C-STABLE、OBS-WQ-GRANULARITY、OBS-WQ-RESET-REGS、OBS-WQ-PERF-REG、OBS-WQ-REQREADYDUP 与内部状态不可直接观察等限制仍未证明；两侧证据并存，整体结论不能写成硬件验收通过或完整
      DUT PASS。
    next_action: 保留 6 个 deferred/open 场景、全部 inferred/open 要求与 6 个 unconfirmed 静态候选的未证明状态；请用户/设计 owner 提供独立设计要求与合同（io.req 冲突粒度与
      miss 阻塞粒度裁决、复位取消与复位覆盖合同、仲裁优先级/公平性与 TileLink C 稳定性条款、D ack 通道关联合同、perf 事件/阈值/复位合同）后按各自关闭条件补定向比较并重跑受影响节点；后续由 UTProject(action='summary')
      基于当前签名 full 生成交付报告，不以 Check 通过或 100% 覆盖代替硬件验收。
```
