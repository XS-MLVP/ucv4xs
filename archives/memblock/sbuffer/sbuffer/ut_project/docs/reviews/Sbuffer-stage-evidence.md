
# Sbuffer 分阶段复核证据

## 来源与范围

复核对象为当前真实 DUTSbuffer 全量运行与正式覆盖模型，结论仅对应本次运行；不提前宣称后续原生覆盖或硬件验收通过。

```yaml
kind: stage_evidence
dut: Sbuffer
reviews:
  refine_tests:
    run: results/20261226T061620Z-1a45de91
    source: ut_project/docs/spec/verification/Sbuffer.md
    observation: |-
      本轮全量 run results/20261226T061620Z-1a45de91（full_selection=true，seed 431178，构建 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8）共 31 个节点：29 PASS / 2 FAIL，无 ERROR/XPASS。manifest.json 登记 functional_groups=21，未登记的 functional 组为 0；coverage_reports.functional 为 100%，21/21 正式覆盖组 goal_met=true、collection_complete=true、has_illegal=false。
      逐场景断言与完成义务复核：S-ENQ-01 的 3 个节点验证 port0/port1 单路与双路合法接受、port1 依赖及独立行/字节模型写回比较；S-ENQ-02..07 分别以接受历史模型核对 merge/insert/inflight、双端口兄弟字节、lane/mask/wline 零 payload、16 行容量与 sbFull 一拍寄存、跨 vtag merge drain 与 vtag 保留、公开状态 ready 门控，每节点均通过 ut_check 对矩阵项实际比较并以 finish(expected_pending=0) 或 drain_and_release_all 结清 dcache.req.fire。S-WR-01..04 核对超时/容量/冲刷/replay 触发优先级、512b data/64b mask 与对齐 addr/vaddr/id 合法域、同块 inflight 串行及 ready=0 稳定/冲突窗口；新增 test_scenario_wr_01_priority_simultaneous_replay_and_coh 已 PASS 并实际比较 replay-over-drain 与 drain-over-coh 两个同时触发场景。S-FL-01..04 核对两级 empty 一拍延迟、sqempty 分流、req.valid 门控、CMO/普通 flush 完成条件、uarch drain 退出与 flush 升级、eviction 阈值 8/9/15/16 与 force_write 偏移。S-FWD-01/02 核对三路 s0/s1/s2 相位、四 lane 转发数据与 active/inflight 命中、无命中 mask=0、matchInvalid/kill 抑制及告警时数据仍按 vtag 命中。S-RST-01 与 S-RST-02-LOCAL 核对异步复位立即清输出/mask、首沿空标志更新、旧行不可见与新 store 写入。
      失败与证据区分：tests/test_scenario_templates.py::test_scenario_rsp_01_hit_release_and_reallocation 的 M-RSP-01-RELEASE/REALLOC 比较 PASS，M-RSP-01-S0-RACE 在 hit_resp 与 replay-timeout s0 同拍竞争时期望 valid_after_release=0 而实测 1，保留 FAIL（BUG-001-CASE-001）；tests/test_scenario_templates.py::test_scenario_rsp_02_replay_resend_and_window 的 M-RSP-02-RESEND PASS，M-RSP-02-COUNT-RESET 第二次 replay_resp 后期望前 12 拍无写请求而实测第 9 拍出现 valid=1，保留 FAIL（BUG-002-CASE-001）。两节点断言与判据未放宽。
      覆盖计数复核：接受类采样来自实际 valid&&ready 接受历史与独立行模型；写/转发/标志/复位采样来自对应真实端口快照并在比较点保存实际观测。FC-RESP-01.same_cycle_s0_release_wins 与 FC-RESP-02.replay_resets_count 按独立预期/合法触发场景分类计数（前者 metadata 记录实际 valid_after_release=1），不以预期冒充实测输出，合规实现仍通过断言、当前 RTL 错误仍保留 FAIL。其余 19 组全 bin 实测命中。
      仍未验证项：5 个矩阵 gap（M-WR-01-TIMEOUT-RANGE、M-WR-04-VALID-OPEN、M-RSP-02-WINDOW、M-FWD-01-AMBIG、M-FWD-02-REACHABLE）、出域 S-ENQ-04-NZ、deferred S-RST-02-OWNER 保持未关闭；21 条需求均为 inferred（FC-RESET-02 open），缺少签核独立规格/DCache/Load/CSR/父块合同；两个 FAIL CASE 仍 open 且要求为 inferred，根因为未确认分类；原生行覆盖审阅尚属后续阶段。
    next_action: |-
      保留 29 PASS / 2 FAIL 原始记录与两个 open CASE，不改写断言或降低覆盖目标；后续阶段继续静态候选动态核实、随机补测、原生行覆盖审阅与报告汇总。取得签核的 StoreQueue/DCache/Load/MemBlock/CSR 合同后复核 inferred 需求与 5 个 gap，并由设计/接口 owner 处理两个 FAIL 根因。
  random:
    source: ut_project/docs/spec/verification/Sbuffer.md#4-大空间与抽样策略
    observation: 本轮新增 tests/test_random_scenarios.py 的 7 个 @pytest.mark.random 真实 DUT 节点，使用任务 seed 431178（conftest 以 +verilator+seed+431178
      构造原生 DUT，cases.json 的 declared_native_seed 均为 431178），定向 run results/20261226T063345Z-c2773072 与当前全量 results/20261226T063409Z-2bfaabc0
      均 7/7 PASS。相对定向用例新增的合法输入/历史/组合：S-ENQ-01 随机多行 payload、随机 lane/mask/data/wline 零行、随机端口及同拍双端口插入；S-ENQ-02 随机 insert/merge
      次数与同 ptag inflight 新行；S-ENQ-03 随机四类双端口关系及随机重叠字节/非重叠 mask；S-ENQ-04 随机 lane/addr[3:0]/稀疏 mask/wline 零行并抽查随机 forward lane；S-WR-02
      随机多行合并 payload 与随机 1..5 拍 ready=0 背压；S-WR-04 随机背压长度与同拍冲突窗口随机字节写入；S-FWD-01 三路并发随机命中行/lane 与随机无命中查询。每个随机节点均由独立 SbufferModel/forward_expected
      逐字节比较并通过 ut_check 记录矩阵单元，最终经 flush/hit_resp 结清。未到达范围：随机不生成出域非零 wline、不预测 PLRU 槽号、不覆盖 M-WR-01-TIMEOUT-RANGE/M-WR-04-VALID-OPEN/M-RSP-02-WINDOW/M-FWD-01-AMBIG/M-FWD-02-REACHABLE
      等仍缺合同的 gap，也不替代 S-RSP-01/S-RSP-02 已知定向 FAIL 的原始证据；固定种子只覆盖本次抽样组合，不宣称穷举全部状态。
    next_action: 保留 7 个随机节点与当前 36 PASS / 2 FAIL 全量记录；后续若修改随机生成器、fixture seed 接线或规格合法域，按任务 seed 431178 定向复验受影响节点并取得新全量；继续保留 16
      个 not-applicable 场景的有限布尔/容量/确定性语义理由及未确认 gap 的承接说明。
    strategies:
    - scenario: S-ENQ-01
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_enq_01_payload_and_port_patterns
    - scenario: S-ENQ-02
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_enq_02_merge_insert_inflight
    - scenario: S-ENQ-03
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_enq_03_dual_port_overlap
    - scenario: S-ENQ-04
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_enq_04_lane_mask_and_wline
    - scenario: S-ENQ-04-NZ
      status: not-applicable
      reason: S-ENQ-04-NZ 为非零 wline 出域项（缺 StoreQueue 合同），合法父块域仅零 payload；随机不得生成出域输入，不能作为父块可达验证。
    - scenario: S-ENQ-05
      status: not-applicable
      reason: 16 行容量、满时 insert 阻塞/merge 接受与 hit_resp 释放恢复是有限容量状态和布尔转移，定向用例已覆盖全部边界；随机 payload 值不改变容量/ready/sbFull 结果类。
    - scenario: S-ENQ-06
      status: not-applicable
      reason: 跨 vtag merge 触发 drain 是单一布尔触发关系及有限排空/恢复状态，定向用例已覆盖 vtag 保留与恢复；随机字节正确性由 S-ENQ-04/S-WR-02 随机节点覆盖，随机 tag 值不增加结果类。
    - scenario: S-ENQ-07
      status: not-applicable
      reason: 四个公开状态区间与 (canInsert||canMerge)&&state!=x_drain_sbuffer 及 port1 依赖是有限条件组合，定向用例已逐一覆盖各状态接受/阻塞；随机请求值不增加状态结果类。
    - scenario: S-WR-01
      status: not-applicable
      reason: 写候选优先级四类（replay timeout/drain/coh timeout/eviction）有限且定向用例已覆盖同时触发；sbufferTimeout 合法范围与默认值仍为 gap M-WR-01-TIMEOUT-RANGE，随机化超时值会进入未确认合法域。
    - scenario: S-WR-02
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_wr_02_payload_and_backpressure
    - scenario: S-WR-03
      status: not-applicable
      reason: 同 ptag 写请求串行是单对顺序不变量（旧 inflight 阻止新写、hit_resp 后写出），定向用例已覆盖；随机 payload 字节由 S-WR-02 随机节点覆盖，随机化不增加该顺序结果类。
    - scenario: S-WR-04
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_wr_04_backpressure_and_conflict
    - scenario: S-RSP-01
      status: not-applicable
      reason: hit_resp 释放、mask 清零与同块重分配是有限事件序列，定向用例已覆盖并保留同拍 s0 竞争 FAIL（BUG-001-CASE-001）；随机 payload 不改变释放结果域，重分配字节由 S-ENQ-04/S-WR-02
        随机覆盖。
    - scenario: S-RSP-02
      status: not-applicable
      reason: replay 重发精确窗口相位仍为 gap M-RSP-02-WINDOW，第二次 replay 清零计数已有定向 FAIL（BUG-002-CASE-001）；随机化 replay 间隔会落入未确认窗口语义并重复已知失败，不能作为新增合法判据。
    - scenario: S-FL-01
      status: not-applicable
      reason: sbempty/flush.empty/sbFull 是 cmo_empty/all_empty/ValidCount 与一拍寄存的有限布尔函数，定向用例已覆盖复位值、req.valid 门控、sqempty 分流与寄存延迟；随机输入值不增加结果类。
    - scenario: S-FL-02
      status: not-applicable
      reason: flush 完成条件为 isCmo×sqempty 有限布尔矩阵，定向用例已覆盖四格交叉、单拍脉冲与 flush 优先级；随机 flush 时序不产生新的完成条件结果类。
    - scenario: S-FL-03
      status: not-applicable
      reason: uarch drain 触发源仅 merge/forward mismatch 两类，退出仅依赖本层行集清空且定向已覆盖 mshr/sq 非空退出与 flush 升级；随机标签值不增加结果类。
    - scenario: S-FL-04
      status: not-applicable
      reason: eviction 阈值 8/9/15/16 与 force_write 0/1 边界已由定向用例穷举，且 PLRU 槽序不可预测；随机 payload 不增加阈值触发结果类。
    - scenario: S-FWD-01
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_fwd_01_forward_queries
    - scenario: S-FWD-02
      status: not-applicable
      reason: matchInvalid 为 vtag_match!=ptag_match 的有限布尔条件，定向用例已覆盖 kill=0/1 与 drain 触发；单向标签不一致激励的父块可达性仍为 gap M-FWD-02-REACHABLE，不应用随机扩大未确认合法域。
    - scenario: S-RST-01
      status: not-applicable
      reason: 异步复位清零状态/输出/mask 与释放后首沿更新是确定性语义，定向用例已覆盖多行/inflight/replay/mask 残留及旧地址不可见；随机复位前 payload 不改变复位结果类。
    - scenario: S-RST-02-LOCAL
      status: not-applicable
      reason: 本层复位后无旧行/旧请求/旧 mask 可观察为确定性语义，定向用例已覆盖；父块写回义务缺失，随机化不能补证 FC-RESET-02。
    - scenario: S-RST-02-OWNER
      status: not-applicable
      reason: S-RST-02-OWNER 为 deferred，FC-RESET-02 open 且缺 MemBlock/DCache 复位取消合同，无法定义合法随机判据；由父块/DCache owner 承接。
    - scenario: S-WR-01-RANGE
      status: not-applicable
      reason: S-WR-01-RANGE 为 deferred 合同缺口（CSR sbufferTimeout 合法范围/默认值未确认），无已确认合法随机判据；取得 CSR 合同后补边界定向测试。
    - scenario: S-WR-04-VALID
      status: not-applicable
      reason: S-WR-04-VALID 为 deferred 合同缺口（缺 DCache 写请求 ready/valid 握手稳定性合同），随机化冲突窗口不能判定 valid 撤销是否合法。
    - scenario: S-RSP-02-WINDOW
      status: not-applicable
      reason: S-RSP-02-WINDOW 为 deferred 合同缺口（缺 DCache 重放响应精确拍数口径），随机 replay 间隔会落入未确认窗口语义。
    - scenario: S-FWD-01-AMBIG
      status: not-applicable
      reason: S-FWD-01-AMBIG 为 deferred 合同缺口（缺 Load 多行同 vtag 命中唯一性合同），无法为歧义命中定义合法随机判据。
    - scenario: S-FWD-02-REACHABLE
      status: not-applicable
      reason: S-FWD-02-REACHABLE 为 deferred 合同缺口（缺 Load/TLB 标签一致性合同），无法确认单向不一致激励的父块可达性与合法随机域。
  line_coverage:
    run: results/20261226T071720Z-48d9bea6
    source: ut_project/docs/spec/design/Sbuffer.md#6-观察点精度与接口缺口
    observation: 当前全量 run results/20261226T071720Z-48d9bea6（full_selection=true，seed 431178，构建 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8）共
      41 个节点：39 PASS / 2 FAIL（仍为 test_scenario_rsp_01_hit_release_and_reallocation 与 test_scenario_rsp_02_replay_resend_and_window）。本轮仅补充
      tests/test_native_coverage_closure.py 的场景标记、拆分 deferred gap 场景并重跑全量，三个 closure 节点仍全部 PASS。原生计数与上一全量一致：line 10938/12345=88.60%（1407
      零点全为 SbufferData/Sbuffer initial 块 if(reset) 赋值与 Sbuffer_top DPI finish 包装），branch 2405/2408=99.88%（3 零点为两处 initial if 与受外层
      guard 逻辑排除的 else），toggle 42600/42854=99.41%（254 零点按 OBS-07/09/10/14/15 与源码常量接线处置：28 justified、226 optional）。原始计数全部保留，未以已知
      RTL 失败作为排除依据。
    next_action: 保留两个已知 FAIL 与原始覆盖计数；依据 OBS-10 与 OBS-07 维持 initial 块/响应 id 高位等 justified 处置，依据源码常量维持 insert 向量和行基址低 6 位 justified
      处置；对 optional 的 perf 活动位、waitInflightMask 内部行对、cohCount 高位与 ActiveCount 高位，待取得 perf 计数器规格、DCache/StoreQueue 同块串行合同、CSR
      sbufferTimeout 合法范围及内部观测合同后复核；若 RTL、构建、seed 或测试输入变化，重新执行全量并复核本审阅。
    uncovered:
    - metric: branch
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21319
      group:
        scope: source-line
      status: justified
      reason: OBS-10：SbufferData initial 块的 if(reset) 只在时间 0 执行；运行期复位通过异步复位端口作用于 always 块，不会再次进入该 initial 分支，因此该 if 分支零点不可运行期到达，保留原始计数。
    - metric: branch
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 14191
      group:
        scope: source-line
      status: justified
      reason: Sbuffer.sv 14159 外层 guard 为 if (accessIdx_0_valid_REG | accessIdx_1_valid_REG | accessIdx_2_valid)；当执行到 14191
        的 else if (accessIdx_0_valid_REG) 时前两个条件 accessIdx_2_valid 与 accessIdx_1_valid_REG 已为假，guard 成立必然推出 accessIdx_0_valid_REG
        为真，因此该 else if 的隐式 else 分支逻辑不可达，保留原始计数。
    - metric: branch
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16663
      group:
        scope: source-line
      status: justified
      reason: OBS-10：Sbuffer.sv 16663-16998 位于生成 RTL 的 initial 块 if(reset) 中，仅仿真时间 0 初始化执行，常规运行期激励不可到达该 if 分支，保留原始计数。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21320
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21321
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21322
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21323
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21324
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21325
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21326
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21327
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21328
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21329
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21330
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21331
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21332
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21333
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21334
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21335
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21336
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21337
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21338
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21339
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21340
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21341
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21342
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21343
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21344
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21345
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21346
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21347
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21348
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21349
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21350
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21351
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21352
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21353
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21354
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21355
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21356
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21357
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21358
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21359
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21360
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21361
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21362
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21363
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21364
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21365
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21366
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21367
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21368
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21369
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21370
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21371
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21372
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21373
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21374
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21375
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21376
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21377
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21378
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21379
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21380
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21381
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21382
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21383
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21384
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21385
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21386
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21387
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21388
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21389
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21390
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21391
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21392
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21393
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21394
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21395
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21396
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21397
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21398
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21399
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21400
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21401
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21402
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21403
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21404
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21405
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21406
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21407
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21408
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21409
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21410
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21411
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21412
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21413
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21414
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21415
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21416
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21417
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21418
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21419
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21420
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21421
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21422
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21423
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21424
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21425
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21426
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21427
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21428
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21429
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21430
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21431
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21432
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21433
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21434
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21435
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21436
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21437
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21438
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21439
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21440
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21441
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21442
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21443
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21444
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21445
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21446
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21447
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21448
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21449
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21450
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21451
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21452
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21453
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21454
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21455
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21456
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21457
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21458
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21459
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21460
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21461
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21462
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21463
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21464
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21465
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21466
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21467
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21468
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21469
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21470
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21471
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21472
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21473
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21474
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21475
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21476
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21477
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21478
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21479
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21480
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21481
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21482
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21483
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21484
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21485
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21486
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21487
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21488
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21489
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21490
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21491
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21492
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21493
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21494
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21495
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21496
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21497
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21498
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21499
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21500
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21501
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21502
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21503
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21504
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21505
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21506
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21507
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21508
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21509
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21510
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21511
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21512
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21513
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21514
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21515
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21516
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21517
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21518
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21519
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21520
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21521
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21522
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21523
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21524
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21525
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21526
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21527
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21528
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21529
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21530
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21531
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21532
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21533
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21534
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21535
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21536
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21537
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21538
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21539
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21540
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21541
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21542
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21543
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21544
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21545
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21546
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21547
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21548
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21549
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21550
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21551
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21552
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21553
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21554
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21555
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21556
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21557
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21558
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21559
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21560
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21561
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21562
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21563
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21564
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21565
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21566
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21567
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21568
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21569
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21570
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21571
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21572
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21573
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21574
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21575
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21576
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21577
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21578
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21579
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21580
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21581
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21582
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21583
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21584
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21585
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21586
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21587
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21588
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21589
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21590
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21591
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21592
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21593
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21594
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21595
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21596
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21597
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21598
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21599
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21600
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21601
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21602
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21603
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21604
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21605
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21606
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21607
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21608
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21609
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21610
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21611
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21612
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21613
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21614
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21615
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21616
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21617
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21618
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21619
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21620
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21621
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21622
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21623
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21624
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21625
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21626
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21627
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21628
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21629
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21630
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21631
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21632
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21633
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21634
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21635
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21636
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21637
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21638
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21639
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21640
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21641
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21642
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21643
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21644
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21645
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21646
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21647
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21648
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21649
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21650
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21651
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21652
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21653
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21654
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21655
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21656
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21657
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21658
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21659
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21660
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21661
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21662
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21663
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21664
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21665
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21666
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21667
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21668
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21669
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21670
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21671
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21672
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21673
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21674
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21675
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21676
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21677
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21678
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21679
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21680
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21681
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21682
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21683
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21684
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21685
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21686
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21687
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21688
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21689
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21690
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21691
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21692
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21693
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21694
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21695
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21696
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21697
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21698
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21699
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21700
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21701
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21702
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21703
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21704
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21705
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21706
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21707
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21708
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21709
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21710
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21711
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21712
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21713
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21714
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21715
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21716
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21717
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21718
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21719
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21720
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21721
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21722
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21723
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21724
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21725
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21726
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21727
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21728
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21729
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21730
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21731
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21732
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21733
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21734
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21735
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21736
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21737
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21738
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21739
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21740
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21741
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21742
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21743
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21744
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21745
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21746
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21747
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21748
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21749
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21750
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21751
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21752
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21753
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21754
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21755
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21756
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21757
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21758
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21759
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21760
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21761
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21762
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21763
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21764
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21765
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21766
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21767
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21768
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21769
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21770
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21771
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21772
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21773
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21774
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21775
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21776
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21777
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21778
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21779
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21780
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21781
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21782
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21783
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21784
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21785
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21786
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21787
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21788
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21789
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21790
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21791
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21792
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21793
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21794
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21795
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21796
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21797
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21798
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21799
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21800
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21801
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21802
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21803
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21804
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21805
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21806
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21807
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21808
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21809
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21810
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21811
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21812
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21813
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21814
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21815
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21816
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21817
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21818
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21819
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21820
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21821
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21822
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21823
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21824
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21825
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21826
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21827
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21828
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21829
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21830
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21831
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21832
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21833
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21834
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21835
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21836
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21837
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21838
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21839
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21840
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21841
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21842
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21843
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21844
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21845
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21846
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21847
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21848
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21849
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21850
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21851
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21852
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21853
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21854
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21855
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21856
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21857
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21858
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21859
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21860
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21861
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21862
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21863
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21864
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21865
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21866
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21867
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21868
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21869
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21870
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21871
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21872
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21873
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21874
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21875
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21876
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21877
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21878
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21879
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21880
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21881
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21882
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21883
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21884
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21885
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21886
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21887
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21888
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21889
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21890
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21891
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21892
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21893
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21894
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21895
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21896
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21897
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21898
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21899
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21900
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21901
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21902
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21903
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21904
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21905
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21906
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21907
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21908
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21909
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21910
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21911
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21912
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21913
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21914
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21915
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21916
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21917
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21918
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21919
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21920
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21921
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21922
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21923
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21924
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21925
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21926
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21927
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21928
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21929
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21930
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21931
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21932
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21933
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21934
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21935
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21936
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21937
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21938
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21939
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21940
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21941
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21942
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21943
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21944
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21945
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21946
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21947
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21948
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21949
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21950
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21951
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21952
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21953
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21954
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21955
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21956
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21957
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21958
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21959
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21960
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21961
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21962
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21963
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21964
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21965
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21966
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21967
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21968
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21969
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21970
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21971
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21972
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21973
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21974
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21975
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21976
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21977
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21978
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21979
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21980
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21981
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21982
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21983
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21984
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21985
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21986
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21987
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21988
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21989
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21990
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21991
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21992
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21993
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21994
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21995
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21996
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21997
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21998
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 21999
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22000
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22001
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22002
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22003
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22004
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22005
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22006
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22007
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22008
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22009
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22010
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22011
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22012
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22013
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22014
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22015
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22016
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22017
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22018
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22019
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22020
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22021
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22022
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22023
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22024
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22025
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22026
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22027
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22028
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22029
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22030
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22031
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22032
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22033
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22034
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22035
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22036
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22037
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22038
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22039
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22040
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22041
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22042
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22043
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22044
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22045
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22046
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22047
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22048
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22049
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22050
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22051
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22052
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22053
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22054
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22055
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22056
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22057
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22058
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22059
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22060
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22061
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22062
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22063
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22064
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22065
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22066
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22067
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22068
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22069
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22070
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22071
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22072
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22073
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22074
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22075
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22076
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22077
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22078
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22079
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22080
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22081
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22082
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22083
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22084
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22085
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22086
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22087
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22088
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22089
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22090
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22091
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22092
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22093
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22094
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22095
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22096
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22097
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22098
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22099
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22100
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22101
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22102
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22103
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22104
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22105
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22106
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22107
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22108
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22109
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22110
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22111
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22112
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22113
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22114
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22115
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22116
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22117
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22118
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22119
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22120
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22121
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22122
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22123
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22124
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22125
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22126
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22127
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22128
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22129
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22130
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22131
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22132
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22133
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22134
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22135
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22136
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22137
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22138
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22139
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22140
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22141
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22142
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22143
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22144
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22145
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22146
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22147
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22148
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22149
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22150
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22151
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22152
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22153
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22154
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22155
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22156
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22157
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22158
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22159
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22160
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22161
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22162
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22163
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22164
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22165
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22166
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22167
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22168
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22169
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22170
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22171
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22172
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22173
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22174
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22175
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22176
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22177
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22178
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22179
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22180
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22181
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22182
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22183
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22184
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22185
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22186
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22187
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22188
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22189
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22190
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22191
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22192
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22193
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22194
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22195
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22196
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22197
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22198
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22199
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22200
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22201
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22202
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22203
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22204
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22205
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22206
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22207
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22208
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22209
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22210
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22211
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22212
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22213
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22214
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22215
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22216
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22217
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22218
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22219
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22220
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22221
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22222
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22223
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22224
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22225
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22226
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22227
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22228
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22229
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22230
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22231
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22232
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22233
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22234
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22235
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22236
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22237
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22238
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22239
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22240
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22241
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22242
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22243
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22244
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22245
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22246
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22247
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22248
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22249
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22250
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22251
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22252
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22253
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22254
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22255
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22256
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22257
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22258
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22259
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22260
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22261
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22262
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22263
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22264
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22265
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22266
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22267
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22268
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22269
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22270
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22271
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22272
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22273
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22274
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22275
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22276
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22277
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22278
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22279
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22280
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22281
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22282
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22283
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22284
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22285
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22286
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22287
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22288
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22289
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22290
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22291
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22292
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22293
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22294
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22295
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22296
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22297
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22298
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22299
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22300
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22301
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22302
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22303
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22304
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22305
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22306
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22307
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22308
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22309
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22310
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22311
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22312
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22313
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22314
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22315
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22316
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22317
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22318
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22319
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22320
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22321
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22322
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22323
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22324
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22325
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22326
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22327
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22328
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22329
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22330
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22331
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22332
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22333
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22334
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22335
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22336
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22337
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22338
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22339
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22340
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22341
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22342
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22343
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22344
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22345
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22346
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22347
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22348
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22349
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22350
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22351
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22352
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22353
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22354
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22355
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22356
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22357
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22358
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22359
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22360
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22361
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22362
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22363
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22364
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22365
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22366
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22367
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22368
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22369
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22370
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22371
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22372
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22373
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22374
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22375
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22376
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22377
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22378
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22379
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22380
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22381
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22382
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22383
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22384
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22385
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22386
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22387
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22388
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22389
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22390
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/Sbuffer/SbufferData.sv
      line: 22391
      status: justified
      reason: OBS-10（ut_project/docs/spec/design/Sbuffer.md 第 6 节）明确 SbufferData initial 块只在仿真时间 0 执行，其中 if(reset) 赋值分支不可由常规运行期激励到达；源文件
        21319-22392 为单个 initial if(reset) 块，本范围 1072 行全属该不可达初始化分支，原始未命中计数保留，功能复位行为由 S-RST/FC-RESET-01 定向比较承接。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16664
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16665
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16666
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16667
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16668
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16669
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16670
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16671
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16672
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16673
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16674
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16675
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16676
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16677
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16678
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16679
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16680
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16681
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16682
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16683
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16684
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16685
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16686
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16687
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16688
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16689
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16690
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16691
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16692
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16693
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16694
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16695
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16696
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16697
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16698
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16699
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16700
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16701
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16702
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16703
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16704
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16705
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16706
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16707
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16708
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16709
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16710
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16711
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16712
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16713
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16714
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16715
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16716
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16717
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16718
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16719
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16720
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16721
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16722
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16723
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16724
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16725
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16726
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16727
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16728
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16729
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16730
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16731
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16732
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16733
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16734
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16735
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16736
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16737
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16738
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16739
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16740
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16741
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16742
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16743
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16744
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16745
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16746
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16747
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16748
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16749
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16750
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16751
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16752
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16753
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16754
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16755
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16756
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16757
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16758
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16759
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16760
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16761
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16762
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16763
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16764
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16765
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16766
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16767
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16768
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16769
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16770
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16771
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16772
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16773
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16774
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16775
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16776
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16777
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16778
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16779
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16780
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16781
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16782
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16783
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16784
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16785
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16786
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16787
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16788
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16789
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16790
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16791
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16792
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16793
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16794
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16795
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16796
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16797
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16798
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16799
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16800
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16801
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16802
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16803
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16804
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16805
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16806
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16807
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16808
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16809
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16810
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16811
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16812
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16813
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16814
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16815
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16816
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16817
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16818
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16819
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16820
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16821
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16822
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16823
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16824
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16825
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16826
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16827
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16828
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16829
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16830
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16831
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16832
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16833
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16834
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16835
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16836
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16837
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16838
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16839
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16840
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16841
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16842
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16843
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16844
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16845
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16846
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16847
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16848
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16849
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16850
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16851
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16852
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16853
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16854
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16855
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16856
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16857
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16858
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16859
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16860
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16861
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16862
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16863
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16864
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16865
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16866
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16867
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16868
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16869
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16870
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16871
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16872
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16873
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16874
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16875
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16876
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16877
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16878
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16879
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16880
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16881
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16882
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16883
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16884
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16885
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16886
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16887
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16888
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16889
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16890
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16891
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16892
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16893
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16894
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16895
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16896
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16897
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16898
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16899
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16900
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16901
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16902
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16903
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16904
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16905
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16906
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16907
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16908
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16909
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16910
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16911
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16912
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16913
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16914
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16915
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16916
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16917
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16918
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16919
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16920
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16921
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16922
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16923
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16924
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16925
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16926
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16927
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16928
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16929
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16930
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16931
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16932
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16933
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16934
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16935
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16936
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16937
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16938
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16939
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16940
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16941
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16942
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16943
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16944
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16945
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16946
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16947
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16948
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16949
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16950
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16951
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16952
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16953
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16954
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16955
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16956
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16957
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16958
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16959
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16960
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16961
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16962
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16963
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16964
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16965
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16966
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16967
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16968
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16969
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16970
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16971
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16972
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16973
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16974
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16975
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16976
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16977
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16978
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16979
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16980
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16981
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16982
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16983
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16984
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16985
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16986
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16987
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16988
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16989
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16990
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16991
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16992
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16993
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16994
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16995
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 16996
      status: justified
      reason: OBS-10 明确生成 RTL 的 initial 块中 if(reset) 赋值分支不可由常规运行期激励到达；Sbuffer.sv 16663-16998 为该 initial 块内的复位初始化赋值，共 333 行零计数，原始计数保留，工作期复位由环境
        reset 与 S-RST 场景验证。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 353
      status: justified
      reason: Sbuffer_top.sv 352-355 是 Verilator 生成的 DPI-C 导出包装函数 finish_FJ3teDefgRG（函数体仅调用 $finish），不是 DUT 功能逻辑；Python 验证环境不通过该
        DPI 函数终止仿真，合法激励无法调用它，故这两行不可达且不影响功能覆盖结论。
    - metric: line
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 354
      status: justified
      reason: Sbuffer_top.sv 352-355 是 Verilator 生成的 DPI-C 导出包装函数 finish_FJ3teDefgRG（函数体仅调用 $finish），不是 DUT 功能逻辑；Python 验证环境不通过该
        DPI 函数终止仿真，合法激励无法调用它，故这两行不可达且不影响功能覆盖结论。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 65
      group:
        scope: source-line
      status: justified
      reason: Sbuffer.sv 19072-19073 将 io_dcache_req_bits_vaddr/addr 赋值为 {tag,6'h0}；设计规格第 4 节也规定写回 addr/vaddr 为 64B 行基址、低 6
        位恒为 0。本范围零点均为低 6 位地址位，按合同接线为常量 0，无法翻转，保留原始计数。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 66
      group:
        scope: source-line
      status: justified
      reason: Sbuffer.sv 19072-19073 将 io_dcache_req_bits_vaddr/addr 赋值为 {tag,6'h0}；设计规格第 4 节也规定写回 addr/vaddr 为 64B 行基址、低 6
        位恒为 0。本范围零点均为低 6 位地址位，按合同接线为常量 0，无法翻转，保留原始计数。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 71
      group:
        scope: source-line
      status: justified
      reason: OBS-07（design spec 第 6 节）规定 hit_resp/replay_resp id 合法域为 id[5:4]=0、id[3:0] 为 4-bit 槽索引；本范围零点均为响应 id 的高位（bit4/bit5），合法响应驱动不会置
        1，DUT 只索引低 4 位，故这些翻转点处于合法输入域之外，保留原始计数。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 73
      group:
        scope: source-line
      status: justified
      reason: OBS-07（design spec 第 6 节）规定 hit_resp/replay_resp id 合法域为 id[5:4]=0、id[3:0] 为 4-bit 槽索引；本范围零点均为响应 id 的高位（bit4/bit5），合法响应驱动不会置
        1，DUT 只索引低 4 位，故这些翻转点处于合法输入域之外，保留原始计数。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 197
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 198
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 199
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 200
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 201
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 202
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 203
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 204
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 205
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 206
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 207
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 208
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 209
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 210
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 211
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 212
      group:
        scope: source-line
      status: optional
      reason: OBS-15（design spec 第 6 节）明确 perf_*_value 是内部事件寄存活动见证，无独立功能映射、不作功能正确性 oracle；这些位是 6-bit perf 输出的高位活动计数，合法激励覆盖低值事件即可，未翻转高位非功能必验点，保留有效覆盖率分母并待取得
        perf 计数器规格后单独核对。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2331
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2332
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2333
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2334
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2335
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2336
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2337
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2338
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2339
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2340
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2341
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2342
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2343
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2344
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2345
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2346
      group:
        scope: source-line
      status: optional
      reason: OBS-09（design spec 第 6 节）明确内部行槽号、PLRU 与 w_sameblock_inflight/waitInflightMask 细节不预测，正确性由外部 payload 与顺序行为证明；这些零点是个别行对组合下
        waitInflightMask 的内部位，S-WR-03/FC-WRITE-04 及新增 same-block-inflight 全行测试已通过独立模型验证同块串行写回行为，剩余内部行对位模式非独立合同必验点。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2411
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2412
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2413
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2414
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2415
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2416
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2417
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2418
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2419
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2420
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2421
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2422
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2423
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2424
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2425
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2426
      group:
        scope: source-line
      status: optional
      reason: OBS-14（design spec 第 6 节）与验证规格 M-WR-01-TIMEOUT-RANGE 记录 csrCtrl.sbufferTimeout 合法范围/默认值尚未确认；cohCount 高位（bit7..20）只能在极大
        timeout 下计数翻转，本轮仅按已测试典型/边界超时值验证行为，不外推未确认范围，故保留为可选缺口待 CSR owner 确定范围后复核。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2838
      group:
        scope: source-line
      status: justified
      reason: 工程生成 RTL Sbuffer.sv 2838-2855 中 evenInsertVec 的奇数位与 oddInsertVec 的偶数位直接接常量 1'h0（Chisel GetEvenBits/GetOddBits
        奇偶槽分配构造），这些位置不可能翻转；源行接线即独立结构依据，保留原始零计数。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 2855
      group:
        scope: source-line
      status: justified
      reason: 工程生成 RTL Sbuffer.sv 2838-2855 中 evenInsertVec 的奇数位与 oddInsertVec 的偶数位直接接常量 1'h0（Chisel GetEvenBits/GetOddBits
        奇偶槽分配构造），这些位置不可能翻转；源行接线即独立结构依据，保留原始零计数。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer.sv
      line: 13216
      group:
        scope: source-line
      status: optional
      reason: ActiveCount[4] 是内部 5-bit activeMask 计数高位，仅 16 行同时 valid 且非 inflight 时为 1；OBS-09 不要求预测内部槽/替换状态，S-ENQ-05/FC-ENQ-05/FC-FLUSH-04
        已通过独立模型验证 16 行容量、sbFull 以及 ValidCount==16/ActiveCount==15 替换边界，该内部计数高位非独立合同观测点，保留为可选缺口。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 22
      group:
        scope: source-line
      status: justified
      reason: 顶层 Sbuffer_top.sv 22/23 的 io_dcache_req_bits_vaddr/addr 连到 Sbuffer 输出，生成 RTL 固定为 {tag,6'h0} 且设计规格第 4 节要求行基址低 6
        位为 0；零点均为低 6 位地址位常量，保留原始计数。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 23
      group:
        scope: source-line
      status: justified
      reason: 顶层 Sbuffer_top.sv 22/23 的 io_dcache_req_bits_vaddr/addr 连到 Sbuffer 输出，生成 RTL 固定为 {tag,6'h0} 且设计规格第 4 节要求行基址低 6
        位为 0；零点均为低 6 位地址位常量，保留原始计数。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 28
      group:
        scope: source-line
      status: justified
      reason: 顶层 hit_resp/replay_resp id 连线对应 OBS-07 合法域 id[5:4]=0；零点为响应 id 高位 bit4/bit5，合法输入不会置 1，属于合同外域，保留原始计数。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 30
      group:
        scope: source-line
      status: justified
      reason: 顶层 hit_resp/replay_resp id 连线对应 OBS-07 合法域 id[5:4]=0；零点为响应 id 高位 bit4/bit5，合法输入不会置 1，属于合同外域，保留原始计数。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 154
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 155
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 156
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 157
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 158
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 159
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 160
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 161
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 162
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 163
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 166
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 167
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 168
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
    - metric: toggle
      build: 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8
      source: /home/piyan/XS/workspace_new/task-20@Sbuffer@toffee-ut@ut@Sbuffer_continue/ut_project/dut/Sbuffer/Sbuffer_top.sv
      line: 169
      group:
        scope: source-line
      status: optional
      reason: OBS-15：顶层 io_perf_*_value 连线与子模块 perf 输出同属内部活动见证输出，无独立功能合同、非功能 oracle；高位活动计数不翻转不影响功能判据，保留为可选缺口并待 perf 规格确认。
  review:
    run: results/20261226T071720Z-48d9bea6
    source: ut_project/docs/spec/verification/Sbuffer.md#5-场景与完成义务
    observation: 当前全量 run results/20261226T071720Z-48d9bea6（full_selection=true，seed 431178，构建 908d3531cece863406af6e1fe01443773e90304da5c3f5e4acb6d47fa2634ce8）共
      41 个节点：39 PASS / 2 FAIL，无 ERROR/XPASS/UNCERTAIN。两个 FAIL 仍为 tests/test_scenario_templates.py::test_scenario_rsp_01_hit_release_and_reallocation（M-RSP-01-S0-RACE
      期望 valid_after_release=0 实测 1，BUG-001-CASE-003 open）与 test_scenario_rsp_02_replay_resend_and_window（M-RSP-02-COUNT-RESET
      期望第二次 replay 后 12 拍无早发写请求，实测第 9 拍 valid=1，BUG-002-CASE-003 open）；两者要求均为 inferred、根因分类仍 unconfirmed，原始 FAIL 保留。本轮修正：为 tests/test_native_coverage_closure.py
      三个节点补充 S-WR-02/S-FWD-01 场景标记，使 ut_check 的 M-WR-02-PAYLOAD/M-FWD-01-LANE-DATA 属于节点场景的 planned 单元；并把 5 个合同缺失的 gap 矩阵单元归到独立
      deferred 场景（S-WR-01-RANGE、S-WR-04-VALID、S-RSP-02-WINDOW、S-FWD-01-AMBIG、S-FWD-02-REACHABLE），保留 gap 状态与承接理由，不删除条目或降低目标；重跑全量后仅元数据/场景分类变化，节点结果未退化。FG/FC/CK
      对账：6 FG、21 FC、21 CK、28 场景（23 active + 5 deferred）、69 矩阵单元中 62 个 planned 单元均有本轮 ut_check 比较（60 PASS / 2 FAIL），6 个 gap 单元（M-WR-01-TIMEOUT-RANGE、M-WR-04-VALID-OPEN、M-RSP-02-WINDOW、M-FWD-01-AMBIG、M-FWD-02-REACHABLE、M-RST-02-OWNER）与
      1 个 out-of-domain（M-ENQ-04-WLINE-NZ）保持未关闭；S-RST-02-OWNER 等 deferred 场景保持未验证。功能覆盖：21/21 组 goal_met=true、coverage=100%、has_illegal=false，manifest
      登记 functional_groups=21。原生覆盖：line 10938/12345（88.60%，1407 行 justified）、branch 2405/2408（99.88%，3 点 justified）、toggle 42600/42854（99.41%，28
      点 justified + 226 点 optional），原始零点全部保留，阈值处置见 line_coverage 审阅。静态审查：4 个源文件、8 个候选（6 unconfirmed、2 out-of-domain），证据绑定的历史全量
      results/20261226T061620Z-1a45de91 仍保留且 RTL/构建未变，结论沿用；前面 refine_tests/random 复核对应同一构建与测试逻辑，line_coverage 已更新到当前全量，无晚于全量的定向冲突。仍缺签核的
      StoreQueue/DCache/Load/MemBlock/CSR 独立合同与全部 21 条 inferred（FC-RESET-02 open）依据、OBS-01..15 观察缺口，按口径 B 如实披露 INCOMPLETE，不宣称硬件通过。
    next_action: 保留两个 open CASE（BUG-001-CASE-003、BUG-002-CASE-003）与 39 PASS / 2 FAIL 原始记录，不改写断言或降低覆盖目标；取得签核的 StoreQueue/DCache/Load/MemBlock/CSR
      合同后复核 21 条 inferred 要求、6 个 gap（含 5 个 deferred 场景）与 OBS-01..15，由设计/接口 owner 处理两个 FAIL 根因并复验；若 RTL、构建、seed 或测试输入再变化，重新执行全量并更新本审阅。
```

## 规范说明

本文件只记录审阅结论与当前运行绑定，不手工修改运行统计；原始结果位于 `ut_project/results/20261226T061620Z-1a45de91/`。
