
# PhysicalStoreQueue 分阶段复核证据

## 来源与范围

本文件记录 PhysicalStoreQueue Toffee UT 各阶段复核证据。

```yaml
kind: stage_evidence
dut: PhysicalStoreQueue
reviews:
  refine_tests:
    run: results/20261226T035330Z-c65dd2e1
    observation: 当前签名全量 results/20261226T035330Z-c65dd2e1 下 75 个节点 73 PASS / 2 FAIL：既有 65 个节点仍 PASS，新增的 coverage slot-array
      场景 PASS，两条静态 probe 的失败在当前 run 分别由 BUG-001-CASE-003 与 BUG-002-CASE-003 记录，原有 BUG-001-CASE-001/002 与 BUG-002-CASE-001/002 保留不改绑；15 个功能覆盖组目标全部达成（总覆盖
      100%），无 illegal 命中。逐场景断言与完成义务复核结论沿用先前记录；静态观察审计在真实断言后采样。已修复 env 清理重复抛出消费者异常导致的 teardown ERROR，重跑后两失败节点均为 call FAIL、teardown passed。残余仍为 device PBMT-NC(memoryType=5) 路由候选、PSQ-RECOVER-001 committed-outside-keep-range
      为 inferred/open、test_toffee_api_probe.py 保持原始占位。
    source: ut_project/docs/spec/verification/PhysicalStoreQueue.md
    next_action: 后续复核 PSQ-RECOVER-001 committed 例外与 device NC 路由 owner 合同；维持全量回归与 100% 功能覆盖门禁，并保留真实 FAIL。
  random:
    source: ut_project/docs/spec/verification/PhysicalStoreQueue.md
    observation: 逐条复核全部 39 个已声明场景后，14 个适合固定种子随机空间（写入/就绪、字节×背压、forward 时延/kill、混合特殊路径与并发 UID 守恒），新增 5 个 @pytest.mark.random 真实
      DUT 节点并在 results/20261226T032402Z-2e3a0d97 以 seed=511117 全部 PASS；cases.json 中每个节点 declared_native_seed=511117 且 requested_seed=511117，原生接线为
      root requested_seed fixture 调 xspcomm.XSeed(seed) 并登记 toffee_ut_seed。其余 25 个场景因可穷举/离散边界、静态审计或独立合同 open/gap 标为 not-applicable
      并给出理由。随机尝试还暴露 checker 把 ESB sbuffer_req_1 当作独立保持通道的验证误判（port0 fire 后两槽队列平移使 port1 呈现下一项），已按设计语义修正 checker 并增加正负自检；未改 DUT、未放宽独立
      expected。
    next_action: 后续全量运行后按上述精确 nodeid 复核 PASS 与 declared_native_seed=511117；保留 open/gap 场景的定向覆盖与 CASE，不将本次定向随机 PASS 当作完整 DUT
      验收。
    strategies:
    - scenario: PSQ-IFACE-VALIDONLY
      status: not-applicable
      reason: Valid-only 接口无 ready，发射拍采样与固定字段宽度由定向场景覆盖，随机 payload 不改变控制/历史组合。
    - scenario: PSQ-IFACE-DECOUPLED
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_byte_alignment_under_backpressure
    - scenario: PSQ-RESET-IDLE
      status: not-applicable
      reason: 复位生效沿/启动未知窗口合同 open（PSQ-RESET-001），定向复位空队列用例覆盖释放后新 UID 完成；随机复位时刻无 confirmed oracle。
    - scenario: PSQ-RESET-INFLIGHT
      status: not-applicable
      reason: 复位取消终态与在途取消边界合同 open（PSQ-RESET-001），随机在途复位时刻缺独立预期；保持定向 in-flight 复位记录。
    - scenario: PSQ-WRITE-STA-LANE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_write_ready_vectors_and_drain
    - scenario: PSQ-WRITE-STA-CANCEL
      status: not-applicable
      reason: 同拍 set/cancel 竞争是离散首末请求组合，定向 test_scenario_psq_write_sta_cancel 已覆盖；跨接口优先级 inferred gap，随机不新增合法历史。
    - scenario: PSQ-WRITE-STD-LANE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_write_ready_vectors_and_drain
    - scenario: PSQ-STAGE-S2-PAIR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_write_ready_vectors_and_drain
    - scenario: PSQ-STAGE-TLB-RETRY
      status: not-applicable
      reason: tlbMiss 抑制与同 UID 重试序列由定向 test_sta_first_last_request_and_tlb_miss_retry 覆盖；重试延迟/producer 合同 gap，随机等待拍数无独立预期。
    - scenario: PSQ-STAGE-MEMTYPE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_seeded_traffic
    - scenario: PSQ-STAGE-CROSS16
      status: not-applicable
      reason: 跨 16B 仅首/末请求与跨页/非跨页两类，拆分掩码/地址由定向 test_scenario_psq_stage_cross16 覆盖；随机数据不改变拆分类别。
    - scenario: PSQ-STAGE-UQ-READY
      status: not-applicable
      reason: UQ ready 为 !full、addrReadyPtr===sqIdx、!redirect 的离散布尔条件，定向 UQ 接受/拒绝用例已逐类覆盖；随机不增加条件组合。
    - scenario: PSQ-READY-VEC
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_write_ready_vectors_and_drain
    - scenario: PSQ-READY-REDIRECT
      status: not-applicable
      reason: redirect 回拨与取消沿/committed 例外合同部分 inferred/open（PSQ-RECOVER-001），随机并发组合缺独立预期；定向 test_scenario_psq_ready_redirect
        覆盖已知边界。
    - scenario: PSQ-READY-EMPTY-FULL
      status: not-applicable
      reason: empty/full/physicalUpper 为精确边界状态，定向 test_scenario_psq_ready_empty_full 已覆盖；full 阈值 >128/>=128 仍为 gap。
    - scenario: PSQ-READY-WRAP
      status: not-applicable
      reason: SqPtr 四圈身份由 128 虚拟项环绕算术确定，定向 test_scenario_psq_ready_wrap 已覆盖完整环绕；随机数据不改变指针身份空间。
    - scenario: PSQ-PERMIT-GATE
      status: not-applicable
      reason: preCommit/retired 许可边界与每拍最多 4 项提交为离散状态，定向 test_scenario_psq_permit_retired_boundary_and_prefix_two 与基本 API 用例已覆盖；随机不新增许可组合。
    - scenario: PSQ-PERMIT-EXCEPTION
      status: not-applicable
      reason: hasException/waitStoreS2 阻塞头为固定离散类别，定向 test_s2_exception_blocks_write_and_unpaired_probe_is_ignored 已覆盖；异常取消政策
        gap。
    - scenario: PSQ-BYTE-SIZE-OFFSET
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_byte_alignment_under_backpressure
    - scenario: PSQ-BYTE-WB-NC
      status: not-applicable
      reason: NC/WB 64-bit data/mask 半区由 vaddr[3] 二值选择，定向 test_scenario_psq_byte_wb_nc 已覆盖两类；随机地址不改变路由类别。
    - scenario: PSQ-FORWARD-PIPE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_forward_lane_kill_timing
    - scenario: PSQ-FORWARD-ALIAS
      status: not-applicable
      reason: VA/PA 别名与 matchInvalid 语义 open（PSQ-FORWARD-002），随机别名历史缺 confirmed 独立预期；定向 test_scenario_psq_forward_alias 保留候选记录。
    - scenario: PSQ-FORWARD-SAFETY
      status: not-applicable
      reason: 多重叠、CBO、UQ 命中、dataInvalid 与等待类安全分类由定向 test_scenario_psq_forward_safety 等用例逐一构造；MDP 等待合同 gap，随机化字节不新增安全语义。
    - scenario: PSQ-DEQ-ORDINARY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_byte_alignment_under_backpressure
    - scenario: PSQ-DEQ-ESB
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_byte_alignment_under_backpressure
    - scenario: PSQ-DEQ-MIXED-ORDER
      status: not-applicable
      reason: 完成身份连续前缀释放顺序合同 open（PSQ-DEQ-003），随机混合顺序无 confirmed 独立判据；定向 test_scenario_psq_deq_mixed_order 记录观察与残余。
    - scenario: PSQ-SPECIAL-NC-IO
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_seeded_traffic
    - scenario: PSQ-SPECIAL-CBO
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_seeded_traffic
    - scenario: PSQ-SPECIAL-EXCEPTION
      status: not-applicable
      reason: hasException 与 DCache denied/corrupt 位为固定离散样本，定向 test_scenario_psq_special_exception 已覆盖；Uncache 错误端口缺失 gap，不能伪造随机响应域。
    - scenario: PSQ-SPECIAL-WB
      status: not-applicable
      reason: writeBack 错误位背压丢失已有定向探针 BUG-001-CASE-001，随机运行由 checker 持续检查 writeBack 背压稳定；随机化保持拍数不增加该缺失错误位的组合语义。
    - scenario: PSQ-RECOVER-REDIRECT
      status: not-applicable
      reason: redirect 取消沿、committed 例外与晚到写归属部分 inferred/open（PSQ-RECOVER-001/002），定向 recover-redirect 用例覆盖已知边界；随机组合缺 confirmed
        oracle。
    - scenario: PSQ-RECOVER-REUSE
      status: not-applicable
      reason: 取消后同槽新 UID 重用是特定恢复历史，定向 test_scenario_psq_recover_reuse 已覆盖；晚到旧写归属 open（PSQ-RECOVER-002）。
    - scenario: PSQ-CAPACITY-BOUNDS
      status: not-applicable
      reason: 物理 64/虚拟 128 边界为精确阈值状态，定向 test_scenario_psq_capacity_bounds 已覆盖；full 阈值口径 gap，随机流量不替代边界构造。
    - scenario: PSQ-CAPACITY-FORCEWRITE
      status: not-applicable
      reason: forceWrite 0x3B/0x36 常量滞回由精确计数阈值决定，定向 test_scenario_psq_capacity_forcewrite 已覆盖上穿/保持/清除；随机流量不新增阈值组合。
    - scenario: PSQ-CONCURRENT-SEEDED
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_seeded_traffic
    - scenario: PSQ-CONCURRENT-CONTROLLED
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_controlled_traffic
    - scenario: PSQ-CHILD-REAL-INST
      status: not-applicable
      reason: 真实五文件构建与顶层子块实例核对为静态证据，无输入随机空间；定向 test_scenario_psq_child_real_inst 覆盖。
    - scenario: PSQ-CHILD-FAIL-REPRO
      status: not-applicable
      reason: 历史子块/组合失败复现要求固定最小激励与端口观察，随机化不构成最小复现；定向静态探针保留当前复现与 CASE。
    - scenario: PSQ-OBS-AUDIT
      status: not-applicable
      reason: 端口/字段三向观察审计为静态核对，无动态随机输入空间；定向 test_scenario_psq_obs_audit 覆盖。
  line_coverage:
    run: results/20261226T035330Z-c65dd2e1
    source: ut_project/docs/spec/verification/PhysicalStoreQueue.md
    observation: Current full run 20261226T035330Z-c65dd2e1 with 73 PASS + 1 known FAIL BUG-001-CASE-003 + 1 known FAIL BUG-002-CASE-003
      (preserved) reaches line 9234/9236 (99.98%), branch 830/830 (100%), toggle 45855/45855 (100%). Added test_scenario_psq_coverage_slot_array_both_lanes_cbo_zero_sweep
      sweeps all 64 physical slots via lane1/lane0 CBO.zero writes across two wrap rounds and compares every drained sbuffer
      payload against independent input-derived expectations; targeted delta proved 1221 new line hits and 45 new branch hits.
      The only remaining zero points are the two PhysicalStoreQueue_top.sv DPI finish-helper lines.
    next_action: Reuse this signed full-run review while inputs, build and tests stay unchanged; rerun full selection and re-review
      if sources, seeds, build, or tests change.
    uncovered:
    - metric: line
      build: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
      source: /home/piyan/XS/workspace/output/task-000040/workspace/ut_project/dut/PhysicalStoreQueue/PhysicalStoreQueue_top.sv
      line: 927
      status: justified
      reason: PhysicalStoreQueue_top.sv is the generated simulation wrapper, not PhysicalStoreQueue DUT RTL; lines 927-928 define
        the DPI export helper finish_PfBDHOqrQOn() whose body is $finish. All Toffee tests complete without calling this finish
        hook, so these two points are harness termination plumbing outside the DUT behavioral contract and cannot be reached
        by functional stimulus.
    - metric: line
      build: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
      source: /home/piyan/XS/workspace/output/task-000040/workspace/ut_project/dut/PhysicalStoreQueue/PhysicalStoreQueue_top.sv
      line: 928
      status: justified
      reason: PhysicalStoreQueue_top.sv is the generated simulation wrapper, not PhysicalStoreQueue DUT RTL; lines 927-928 define
        the DPI export helper finish_PfBDHOqrQOn() whose body is $finish. All Toffee tests complete without calling this finish
        hook, so these two points are harness termination plumbing outside the DUT behavioral contract and cannot be reached
        by functional stimulus.
  review:
    run: results/20261226T035330Z-c65dd2e1
    source: ut_project/docs/spec/verification/PhysicalStoreQueue.md
    observation: 全量综合复核基于当前签名全量 results/20261226T035330Z-c65dd2e1（seed 511117）：75 个节点 73 PASS / 2 FAIL（功能候选 50 个中 48
      PASS / 2 FAIL，自检 25 个全 PASS）。两个真实失败节点在本轮均发布当前 run 的 CASE：BUG-001-CASE-003（tests/test_scenario_templates.py::test_static_s_deq_wberr_cbo_writeback_hold_error_bits，同轮波形
      dut-47.fst [26,33]：t=29 exceptionVec_19/7=1，t=31 writeBack_valid=1 且 io_writeBack_ready=0 时变为 0，内部 hasHardwareError/hasAccessFault 同步 1→0）与 BUG-002-CASE-003（tests/test_scenario_templates.py::test_static_s_esb_port1_ready_without_port0，同轮波形
      dut-48.fst [29,33]：t=31 仅 req_1_ready=1、req_0_ready=0 时 req_1_valid=1 且 addr=0x82000 发生 fire，doDeqNum=01）；原定向复现 CASE BUG-001-CASE-001/BUG-002-CASE-001
      及原 run results/20261226T030446Z-60eb3236、前一全量 CASE-002 及原 run results/20261226T033525Z-d0d33f5f 保留、不改绑。已修复 env 清理重复抛出消费者异常导致的 teardown ERROR（仅当消费者异常尚未送达测试调用者时重抛），重跑全量后两失败节点均为 call FAIL、teardown passed。summary 当前 status=FAIL、unclassified_failures=[]、current-run issue record
      count=2、issues_total=2，与本轮保留真实 FAIL 的结论一致；真实 FAIL 保持 open/unconfirmed 原判，不豁免、不改写为 PASS，整体仍未完成硬件验收。功能覆盖 100.0%（15 组、covered=true、target
      met=true）；原生覆盖审阅完整：line 9234/9236（2 个 wrapper harness 零点 justified）、branch 830/830、toggle 45855/45855；line_coverage audit
      达标。random audit 通过（当前全量 5 个随机节点按 seed 511117 运行 PASS，25 个场景 not-applicable 有依据）。groups/checkpoints/refine audit 通过；derive
      模式无输入文档，line_map 不适用。全部 27 条 requirement 仍为 inferred/open；10 个静态候选中 2 个由 CASE 复现、1 个 out-of-domain、其余保留 unconfirmed 与下一实验。
    next_action: 保持真实 FAIL 与 inferred/open 残余；请设计/接口负责人提供独立设计/协议规格并确认写回保持、复位及 ESB 双端口合同，修复后按原 nodeid 与相邻对照复验；其余 unconfirmed
      候选按 static-review 的下一实验补测。源码、构建与测试未变时可复用本次签名全量。
```
