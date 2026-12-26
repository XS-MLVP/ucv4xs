
# ICacheBuffer stage_evidence

```yaml
kind: stage_evidence
dut: "ICacheBuffer"
reviews:
  line_coverage:
    run: results/20261225T124941Z-741576f1
    source: ut_project/docs/spec/design/ICacheBuffer.md
    observation: 当前全量原生行覆盖 45/47（95.74%），分支 24/24（100%）、翻转 2678/2678（100%）；全部功能活跃场景均有真实 DUT 用例覆盖。唯一行零点为 Verilator/XSPCOMM
      生成的顶层封装 ICacheBuffer_top.sv L87-L88 的 DPI finish 结束函数，不属于受验 ICacheBuffer 设计逻辑；A/D 两级队列的端口行为逻辑行均已命中。
    next_action: 保留该生成包装结束函数的 justified 处置；若后续构建脚本变更封装或新增 DUT 逻辑路径，重新按 CoverageInfo 实际零点核对。
    uncovered:
    - metric: line
      build: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
      source: /home/piyan/XS/workspace/output/task-000019/workspace/ut_project/dut/ICacheBuffer/ICacheBuffer_top.sv
      line: 87
      status: justified
      reason: ICacheBuffer_top.sv 是 Verilator/XSPCOMM 构建期生成的冲击包装（实例化 ICacheBuffer 与 DPI finish 结束函数），L87-L88 为 `function void
        finish_PfBDHOh752P` 的 `$finish` 主体，不属于 design/verification 规格定义的 ICacheBuffer 端口行为；任何合法 auto_in_a/auto_out_a/auto_out_d/auto_in_d
        事务激励都不会调用该结束函数，无法通过端到端场景触发，也无独立功能要求对应；其原始计数保留为 0。
    - metric: line
      build: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
      source: /home/piyan/XS/workspace/output/task-000019/workspace/ut_project/dut/ICacheBuffer/ICacheBuffer_top.sv
      line: 88
      status: justified
      reason: ICacheBuffer_top.sv 是 Verilator/XSPCOMM 构建期生成的冲击包装（实例化 ICacheBuffer 与 DPI finish 结束函数），L87-L88 为 `function void
        finish_PfBDHOh752P` 的 `$finish` 主体，不属于 design/verification 规格定义的 ICacheBuffer 端口行为；任何合法 auto_in_a/auto_out_a/auto_out_d/auto_in_d
        事务激励都不会调用该结束函数，无法通过端到端场景触发，也无独立功能要求对应；其原始计数保留为 0。
  refine_tests:
    run: results/20261225T124941Z-741576f1
    source: ut_project/docs/spec/verification/ICacheBuffer.md
    observation: '逐场景复核了当前签名全量 results/20261225T124941Z-741576f1 的 14 个真实原生 DUT 功能节点（9 个 api 节点 + 5 个 random 节点，10 个 active 场景，34 PASS / 0 FAIL / 0 UNCERTAIN；随机节点 tests/test_random_functional.py 5 个均 roles=[random]、declared_native_seed=526302，先定向复验 results/20261225T124927Z-ef4a7d2a 5 PASS 后合批本全量），断言与完成义务均由
      tests 内独立 expected（transactions.py 固定常量表+接受沿输入历史 FIFO）与 checker.py/Scoreboard 逐拍比较，且每个节点 finish(observe_cycles=2) 确认在途归零与无额外
      auto_out_a 交付/auto_in_d 有效拍。A-FWD-SINGLE: 接受1次、交付1次、8个导出字段逐项比较、在途归零、2拍空闲无额外输出 PASS；A-FWD-BURST-BACKPRESSURE: 6个互异请求在>=4拍
      ready=0 背压（实测 out.a valid&&!ready）与交替1/0背压后按接受顺序逐项比较、6借6清、2拍空闲 PASS；A-CONST+A-PASSTHRU: 身份覆盖 source=0/F/5/A、alias=0/3/1/2、address=0/全1/单比特(1<<47)/交替模式，ready=0
      保持后交替1/0背压并断言 a_ready_low_seen，4项逐位比较常量4/0/6/1/0与透传字段、在途归零 PASS；A-BUFFER: 6个互异请求在 out.a ready=0 下持续提交，循环等待并断言新增 env.a_in_ready_low_seen（观察到
      auto_in_a_ready=0、接受数<提交数、accepted==outstanding、delivered==0），释放后6项按序比较并清空 PASS；D-FWD-SINGLE: 单响应恰好一次 in.d 有效拍、5导出字段比较、在途归零、2拍空闲
      PASS；D-FWD-BURST: 6响应含背靠背与1/2/3拍间隔、逐拍5字段比较、6借6清、2拍空闲 PASS；D-FIELDS: opcode 0/F/4、source 0/F/5、data 0/全1/单比特/交替、denied/corrupt
      四组合均逐位比较、在途归零 PASS；D-BUFFER: 8响应含连续对与1/2拍间隔，逐拍按序比较5字段、断言 d_out_ready_low_seen 为 false（全窗口 auto_out_d_ready 未见0）、8借8清、2拍空闲
      PASS；INDEP-CONCURRENT: 4个A请求与4个D响应并发，同拍 A/D 接受沿 tick 相等，A 背压 ready 0→1→0多拍→1 与 D 连续/间隔流量交叉，分别以本通道 FIFO 比较、4/4各自清空、2拍空闲
      PASS。修正项: env/__init__.py 新增 _a_in_ready_low_seen 与属性；tests/test_api_functional.py 为 A-CONST/A-PASSTHRU 补单比特地址与交替背压并断言背压观测，为
      A-BUFFER 补6项持续背压与 auto_in_a_ready=0 观测，为 D-BUFFER 由4项扩为8项并检查 ready 恒高候选观测，为 INDEP-CONCURRENT 由1+1扩为4+4双通道交叉流量与背压相位变化；tests/test_api_contract.py
      容量边界自检补 auto_in_a_ready=0 断言。先定向复验 results/20261225T124015Z-aad3a033（8 PASS）后签发全量 results/20261225T124033Z-646d26f3（29
      PASS）；随机阶段追加 5 个随机节点后签发合批全量 results/20261225T124941Z-741576f1（34 PASS）。功能覆盖核对: 当前全量 8 个功能组全部 goal=100% 且 goal_met=true、collection_complete=true、illegal_hits 为空、无 sampling_fallback；pin
      组 native 后端，transaction 组 manual 在真实 out.a valid&&ready 交付与 auto_in_d_valid（无ready）拍采样；无删bin/降goal/缩交叉。原生核对: line 45/47（95.74%，2个零点仍为生成包装
      ICacheBuffer_top.sv L87-88 的 DPI finish，保留 justified）、branch 24/24、toggle 2678/2678。仍未验证残余（未宣称PASS）: A-INTERNAL-MASK-DATA
      与 D-INTERNAL-PARAM-SIZE-SINK（顶层未导出、无消费者合同）、RESET-INFLIGHT（R-RESET open）、A 精确容量4/满条件与 D 满不可达/out.d ready 恒高（inferred 候选，仅作观测未当确认oracle）、合法输入域
      open、OOD-UPSTREAM-PROTOCOL/OOD-DOWNSTREAM-RESPONSE 出域。'
    next_action: 保留当前签名全量与 refine_tests 复核结论；功能覆盖已达标且所有 active 场景均有真实 DUT 独立比较与完成义务证据。后续阶段继续按 open/inferred 残余处理 A mask/data、D
      param/size/sink、在途复位、A 容量/D 满可达性与合法输入域，不将其当作 confirmed PASS；若受验输入、测试或覆盖定义改变，按受影响节点定向复验并重新签发全量。
  random:
    source: ut_project/docs/spec/verification/ICacheBuffer.md#大空间与定向/抽样理由
    observation: 按 verification 规格的大空间与抽样理由逐场景判断：7 个 active 场景（A-FWD-BURST-BACKPRESSURE、A-PASSTHRU、A-BUFFER、D-FWD-BURST、D-FIELDS、D-BUFFER、INDEP-CONCURRENT）的输入身份/256-bit
      数据/序列历史/背压相位组合空间可由带种子的 @pytest.mark.random 节点补充，已用真实原生 DUT 与现有 env API 实现并比较独立 expected；A-FWD-SINGLE、A-CONST、D-FWD-SINGLE
      的性质与取值无关或为固定常量，定向边界已穷举；A-INTERNAL-MASK-DATA、D-INTERNAL-PARAM-SIZE-SINK、RESET-INFLIGHT 为 deferred/gap（无顶层观察或独立合同），OOD-UPSTREAM-PROTOCOL、OOD-DOWNSTREAM-RESPONSE
      为 out-of-domain。随机 seed 统一使用任务 seed 526302：定向 results/20261225T124927Z-ef4a7d2a 5 PASS；合批全量 results/20261225T124941Z-741576f1
      34 PASS / 0 FAIL / 0 UNCERTAIN，5 个随机节点 roles=[random]、declared_native_seed=526302、requested_seed=526302，且 conftest.py
      把 --toffee-ut-seed 传入 xspcomm.XSeed(seed)，test_random_functional.py 将 fixture 声明的 toffee_ut_seed 与请求值及 RNG 种子交叉断言（captured
      stdout requested_seed=526302 native_fixture_declared_seed=526302）；功能覆盖 8/8 组 100%，原生行 45/47（95.74%）、分支 24/24、翻转 2678/2678
      与上轮持平。随机未暴露 FAIL。
    next_action: 保留当前随机策略与签名全量；后续若受验输入、seed、env API 或随机节点变更，按受影响节点定向复验并重新发布全量，再复核 random.strategies 的 nodeid/seed。
    strategies:
    - scenario: A-FWD-SINGLE
      status: not-applicable
      reason: 单条 A 请求的保序与恰好一次性质与具体身份取值无关；全 0/全 1/单比特/交替身份与背压边界已由定向场景逐项比较，随机取值不产生新的可区分结果。
    - scenario: A-FWD-BURST-BACKPRESSURE
      status: tested
      nodeid: tests/test_random_functional.py::test_random_a_stream_identity_and_backpressure
    - scenario: A-CONST
      status: not-applicable
      reason: 五个导出常量字段为固定答案表（4/0/6/1/0），与输入身份或等待历史无关；定向 A-CONST 已在身份边界与背压交付沿逐项比较，随机身份不产生新的常量期望。
    - scenario: A-PASSTHRU
      status: tested
      nodeid: tests/test_random_functional.py::test_random_a_stream_identity_and_backpressure
    - scenario: A-BUFFER
      status: tested
      nodeid: tests/test_random_functional.py::test_random_a_buffered_fill_and_ordered_drain
    - scenario: D-FWD-SINGLE
      status: not-applicable
      reason: 单条 D 响应恰好一次输出的性质与字段取值无关；D-FIELDS 定向已覆盖全部导出字段边界与 denied/corrupt 控制样本，随机单条不增加新区分点。
    - scenario: D-FWD-BURST
      status: tested
      nodeid: tests/test_random_functional.py::test_random_d_field_stream_with_mixed_gaps
    - scenario: D-FIELDS
      status: tested
      nodeid: tests/test_random_functional.py::test_random_d_field_stream_with_mixed_gaps
    - scenario: D-BUFFER
      status: tested
      nodeid: tests/test_random_functional.py::test_random_d_buffer_stream_conservation
    - scenario: INDEP-CONCURRENT
      status: tested
      nodeid: tests/test_random_functional.py::test_random_concurrent_a_and_d_channels
    - scenario: A-INTERNAL-MASK-DATA
      status: not-applicable
      reason: deferred/gap 场景：A 通道 mask/data 无顶层导出端口、无消费者合同与独立 oracle，不能构造合法随机顶层观察，也不读取内部信号。
    - scenario: D-INTERNAL-PARAM-SIZE-SINK
      status: not-applicable
      reason: deferred/gap 场景：param/size/sink 在 auto_in_d 未导出且无消费者合同与独立 oracle，随机激励无法形成合法顶层比较。
    - scenario: RESET-INFLIGHT
      status: not-applicable
      reason: deferred/gap 场景：R-RESET 为 open，复位生效沿与在途取消/保留语义缺独立合同和 oracle，不能以随机注入在途复位作为功能反例。
    - scenario: OOD-UPSTREAM-PROTOCOL
      status: not-applicable
      reason: out-of-domain：上游 TL 请求合法性/source 唯一性/flush 由 L1I/L2 协议层承接，本层无对应端口或逻辑，随机不适用。
    - scenario: OOD-DOWNSTREAM-RESPONSE
      status: not-applicable
      reason: out-of-domain：响应匹配、按 source outstanding、重排/合并/去重由 L2/上游承接，本层无对应逻辑，随机不适用。
  review:
    run: results/20261225T124941Z-741576f1
    source: ut_project/docs/spec/verification/ICacheBuffer.md
    observation: '对当前签名全量 results/20261225T124941Z-741576f1（full_selection=true，seed=526302，34 PASS / 0 FAIL / 0 UNCERTAIN，9 个 api 功能节点 + 5 个 random 功能节点，20 个 selftest）执行综合复核：UTProject audit 的 groups、checkpoints、refine、random、line_coverage 均返回 ok；refine_tests/line_coverage/random 条目引用的 run 与当前全量一致。9 条要求全部为 inferred/open（R-RESET open），10 个 active 场景（A-FWD-SINGLE、A-FWD-BURST-BACKPRESSURE、A-CONST、A-PASSTHRU、A-BUFFER、D-FWD-SINGLE、D-FWD-BURST、D-FIELDS、D-BUFFER、INDEP-CONCURRENT）均有带场景标签的真实原生 DUT 节点与独立输入历史 FIFO/常量表比较，且每个节点在 call 阶段比较并 finish(observe_cycles=2) 结清在途与空闲窗口；无已知静态候选（candidates=[]）；5 个随机节点 declared_native_seed=526302 与 requested_seed 一致。功能覆盖 8/8 组 goal=100%、coverage=100%、collection_complete=true、illegal_hits 空、无 sampling_fallback；原生覆盖 line 45/47（95.74%，2 个零点为生成包装 ICacheBuffer_top.sv L87-L88 DPI finish，已 justified）、branch 24/24、toggle 2678/2678，三指标 targets met，review.state=complete、gaps=[]。未证明残余持续披露：A-INTERNAL-MASK-DATA 与 D-INTERNAL-PARAM-SIZE-SINK（顶层未导出、无消费者合同）、RESET-INFLIGHT（R-RESET open）、A 精确容量 4/满条件与 D 满不可达/out.d ready 恒高（inferred 候选，仅作观测）、合法输入域 open、OOD-UPSTREAM-PROTOCOL/OOD-DOWNSTREAM-RESPONSE 出域；整体交付状态仍为 INCOMPLETE（缺 confirmed 独立合同），未把结构 Check 通过或覆盖达标写成硬件功能通过。'
    next_action: '保留当前签名全量与综合复核结论，不重跑；若后续输入、用例、覆盖定义或 seed 变化，按受影响节点定向复验并重新发布全量后再复核；未确认残余需设计/接口负责人提供独立合同后才能转为 confirmed，不能由本轮自行豁免。'
```
