
# NewLoadUnit 分阶段复核证据

## 来源与范围

本文件记录 NewLoadUnit 验证流程中主观复核阶段的证据。当前条目基于最新签名全量运行、验证规格和实际测试文件，未确认项与历史残余保持 open，不以覆盖 bin 命中替代行为结论。

```yaml
kind: stage_evidence
dut: NewLoadUnit
reviews:
  refine_tests:
    run: results/20261226T071404Z-37735231
    observation: "当前签名全量运行共 56 PASS/0 FAIL/0 uncertain（49 个功能测试节点覆盖全部 active 场景，另 7 个环境自检）。逐场景复核断言与完成义务：每个 active 场景均在真实 NewLoadUnit 上由合法前态/激励驱动，并在声明输出端口与独立输入历史/候选规则比较；ledger/checker 结清每个已接受 beat 的响应或取消且无额外写回、重复 LQ 写或非法副作用。本轮新增合法子例 S-REPLAY-03-SPECIAL（lqHeadPtr_flag=1 与 lqIdx_flag 不等触发）、S-KILL-01-BASIC（isFormer=1 且 level=1 匹配 redirect）、S-TRIG-01-MATCH（slot 1/2/3 触发）、S-NUKE-02-STA（matchType=1/3）、S-TAIL-01（跨 16B head 携带 cause_3 与 tail 合并），均带独立 expected 并通过。功能覆盖报告 coverage=100%，14/14 组 covered=true，has_illegal=false；此前 11 个未达目标组已全部清零。不可达/负向/域外 bin 的独立依据见验证规格“用例复核补充与不可达 bin 依据（refine_tests）”。"
    source: ut_project/docs/spec/verification/NewLoadUnit.md
    next_action: "继续后续阶段（静态候选动态验证、原生覆盖提升与全局复核）；OBS-1..13、R1-R9、缺失的 load-* 子合同与 owner 签核及历史问题保持 open，待提供独立合同/证据后再关闭，不因当前 bin 命中而改写为 PASS。"
  random:
    source: ut_project/docs/spec/verification/NewLoadUnit.md
    observation: 逐场景判断随机是否增加输入/历史/组合空间：5 个大数据组合场景（S-S0-02-ADDR、S-WB-02-MERGE、S-WB-02-EXT、S-FWD-01-FORWARD、S-TRIG-01-MATCH）新增 tests/test_random_scenarios.py
      中带 @pytest.mark.random 的真实 DUT 节点，均由 seed fixture 派生 10 组向量，使用独立地址/掩码、逐字节合并/扩展/优先级与 trigger 匹配候选模型逐字段比较并结清全部 beat；其余 44
      个场景为有限标志枚举、静态对账或合同 open，记录 not-applicable 及理由。定向 seed=664997 5/5 PASS 后已合并发布当前签名全量 results/20261226T073930Z-23a78ac0（seed=664997，61
      PASS/0 FAIL/0 uncertain）：5 个随机节点均在该全量中存在且 PASS，roles 含 random、native_duts 匹配 DUTNewLoadUnit、declared_native_seed=664997。核对
      fixture 接线时发现原 _requested_seed 未读取 toffee_ut_seed 而回退为 1，已修正 conftest.py 并在 native_dut 把请求 seed 写入 toffee_ut_seed 用户属性；seed
      同时经 XSeed 与 +verilator+seed argv 传入原生构造器。随机只使用已由定向用例确立的合法域（SQ/Sbuffer/MSHR/uncache 响应 valid=1 且以 forwardMask 选字节，TLD 以 valid
      覆盖全字节）；valid=0+非零 mask 的组合缺独立合同，未冒充功能反例。所有 oracle 仍为 inferred/open，随机 PASS 不关闭 R1-R9/OBS-1..13。
    next_action: 后续全局复核/原生覆盖阶段按当前全量 results/20261226T073930Z-23a78ac0 复核随机节点、覆盖零点与残余；若需扩展随机域（如 valid=0+非零mask、tail 合并）须先取得独立 producer/合并合同并重新评估。随机节点不替代缺失合同或关键定向组合。
    strategies:
    - scenario: S-RST-01-POR
      status: not-applicable
      reason: 复位高有效/释放与有效输出清零为固定两态序列，无数据或历史大空间；定向已逐拍检查，随机不增加新判据
    - scenario: S-RST-01-INFLIGHT
      status: not-applicable
      reason: deferred 场景，复位期间在途 beat 的取消或保留终态无独立合同与可判定 expected，不能靠随机生成反例
    - scenario: S-RST-02-PIPE
      status: not-applicable
      reason: 单 beat 固定流水相位观察，输入的地址/数据历程由 S-S0-02-ADDR 与写回随机节点覆盖；相位冲突合同 open，随机不新增已确认时序判据
    - scenario: S-PORT-01-STATIC
      status: not-applicable
      reason: 静态端口清单对账（编译期结构事实），无可随机激励
    - scenario: S-PORT-02-DIFF
      status: not-applicable
      reason: 静态 Scala/SV 字段差集对账，无可随机激励
    - scenario: S-PORT-03-LEGAL
      status: not-applicable
      reason: 合法响应拍位为单周期 S1/S2 约束且 tldForward 单有效为二值约束，定向已覆盖；完整 producer 编码合同 open
    - scenario: S-S0-01-ARB
      status: not-applicable
      reason: 两条 lane 的固定优先级与 dcache_req_ready 0/1 为可穷举小域，定向已覆盖竞争与反压
    - scenario: S-S0-01-LOPRIO
      status: not-applicable
      reason: 低优先级比较仅 lqIdx flag/value 四类组合（相等/不等/flag 翻转/value 大小反转），定向已逐组覆盖
    - scenario: S-S0-01-BACKPRESSURE
      status: not-applicable
      reason: 反压仅 ready=0/1 的 1/2 拍长度组合，定向已覆盖门控与恢复单次接受；随机拍数不增加新判据
    - scenario: S-S0-02-ADDR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_s0_02_addr_matrix
      strategy: '10 random vectors per seed: fuOpType in {0,2,4,6}, 16B-aligned src_0, random signed imm with forced nibbles
        0/1/7/8/15, random robIdx/pdest/lqIdx and 128-bit data; compare S0 vaddr/fullva/mask/is128Req and single lqWrite vaddr/paddr/mask/fullva
        against independent address/mask model (crossing beats assert tail request and one merged lqWrite)'
      seed: 664997
    - scenario: S-S0-03-REQ
      status: not-applicable
      reason: 请求发射/抑制矩阵为固定 lane × 标志组合，定向已覆盖 plain ldin、软件/写预取、高/低 replay、uncacheReplay NC/MMIO、forwardDChannel 与 instrType[2]
        抑制；字段语义合同 open，随机不增加已确认判据
    - scenario: S-WB-01-SCALAR
      status: not-applicable
      reason: 标量单 beat 的写回身份/有效通道为固定契约，逐字节数据空间由 S-WB-02-MERGE 与 S-WB-02-EXT 随机节点覆盖
    - scenario: S-WB-01-FP
      status: not-applicable
      reason: 浮点写回通道/身份为固定契约，扩展与 NaN boxing 数据空间由 S-WB-02-EXT 随机节点覆盖
    - scenario: S-WB-01-EXC
      status: not-applicable
      reason: 异常位/matchInvalid 为有限标志组合，定向已逐项覆盖 exceptionInfo/exceptionVec/cancel；异常优先级合同 open
    - scenario: S-WB-01-WAKEUP
      status: not-applicable
      reason: shouldWakeup/shouldWriteback 为有限标志组合，定向已遍历组合；随机不增加已确认规则
    - scenario: S-WB-02-MERGE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_wb_02_merge_priority
      strategy: 10 random vectors per seed mixing ldin and NC replay beats with random SQ/Sbuffer/MSHR/uncache masks and byte
        data, random TLD valid on ldin, random DCache/bypass raw data; compare merged intRf data byte-by-byte against independent
        priority model (SQ > uncache > Sbuffer > MSHR > TLD > raw) and settle all beats
      seed: 664997
    - scenario: S-WB-02-EXT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_wb_02_ext_matrix
      strategy: 10 random vectors per seed over candidate fuOpType set, legal offsets 0..16-nbytes, fpWen/normal path and random
        128-bit DCache data; compare RF data and fp/int channel against independent shift/extension/NaN-boxing model and settle
        all beats
      seed: 664997
    - scenario: S-WB-03-DCERR
      status: not-applicable
      reason: denied/corrupt/error/ecc_replay 与 cacheErrorEnable 0/1 为有限枚举矩阵，定向已逐组合检查 exceptionVec_5/19 与 cause_5
    - scenario: S-TAIL-01
      status: not-applicable
      reason: 跨 16B 环回相位与合并公式合同 open；跨 bank 地址/掩码空间已由 S-S0-02-ADDR 随机覆盖，tail 合并数据/相位需独立合同后再扩随机
    - scenario: S-REPLAY-01-HIPRIO
      status: not-applicable
      reason: 高优先级 replay 字段与 entrance 重写固定，定向已覆盖接受握手、Arbiter 重写与身份写回
    - scenario: S-REPLAY-01-LOPRIO
      status: not-applicable
      reason: 低优先级仲裁域仅为 lqIdx 比较四类与竞争存在性，定向已穷举；年龄语义合同 open
    - scenario: S-REPLAY-02-FAST
      status: not-applicable
      reason: fastReplay 触发条件（S1 tail/S2 cause/nack/bank-conflict/nuke/stdDataWrite）与 grant 0/1 为有限枚举，定向已逐项覆盖
    - scenario: S-REPLAY-03-SPECIAL
      status: not-applicable
      reason: specialMode 相等/不等与 cause_3/写回排除为二值组合，定向已覆盖
    - scenario: S-KILL-01-BASIC
      status: not-applicable
      reason: S1/S2/S3 三个拍位 × 匹配 robIdx 为有限枚举，定向已逐拍覆盖取消与 kill 输出
    - scenario: S-KILL-01-NOMATCH
      status: not-applicable
      reason: 不匹配 redirect 为有限 robIdx 差异位组合，定向已覆盖 beat 正常写回
    - scenario: S-KILL-01-DELAY
      status: not-applicable
      reason: 延迟 redirect 仅 1/2 拍 × entrance[0] 两类，定向已覆盖；语义合同 open
    - scenario: S-KILL-01-KILLCOND
      status: not-applicable
      reason: killDCache/tlb_req_kill/forward s1Kill 条件为有限标志枚举，定向已覆盖；条件合同 open
    - scenario: S-TLB-01-HIT
      status: not-applicable
      reason: hit 响应字段与 hint 组合为有限枚举；地址/全地址值空间由 S-S0-02-ADDR 随机覆盖，定向已检查 paddr/hint 传播
    - scenario: S-TLB-01-MISS
      status: not-applicable
      reason: miss 标志固定，定向已检查 cause_3、replay 与写回屏蔽
    - scenario: S-TLB-01-FAULT
      status: not-applicable
      reason: pf/af/gpf 三个 fault 位为有限枚举，定向已逐位检查 exceptionVec_13/5/21
    - scenario: S-TLB-01-NOQUERY
      status: not-applicable
      reason: noQuery=1 与 bypass valid 0/1 为二值组合，定向已覆盖 paddr 选择；OBS-10 pmp_addr 语义 open
    - scenario: S-FWD-01-CLASS
      status: not-applicable
      reason: pbmt 0/1/2 × pmp_mmio × pmp_ld/instr × 向量/非向量为有限枚举，定向已逐组覆盖；分类合同 open
    - scenario: S-FWD-01-FORWARD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_fwd_01_forward_priority
      strategy: 10 random vectors per seed with random SQ/Sbuffer/MSHR forward masks and byte data, random TLD valid/data and
        random DCache raw data; compare merged intRf data byte-by-byte against independent forward priority model (SQ > Sbuffer
        > MSHR > TLD > raw) and settle all beats
      seed: 664997
    - scenario: S-FWD-01-CAUSE
      status: not-applicable
      reason: cause_0..11 触发条件为有限枚举矩阵，定向已覆盖（cause 7/12 由 OBS-6 保持 open）；随机不增加已确认 cause 合同
    - scenario: S-FWD-01-ROLLBACK
      status: not-applicable
      reason: matchInvalid 与 rar response 组合为有限枚举，定向已覆盖 rollback level=1 与无额外写回
    - scenario: S-UNCACHE-01-NC
      status: not-applicable
      reason: uncacheReplay=1、ncReplay=1 与 pmp_mmio 0/1 为有限组合，定向已覆盖请求抑制与 bypass 数据路径
    - scenario: S-UNCACHE-01-MMIO
      status: not-applicable
      reason: uncacheReplay=1、ncReplay=0 与 nderr/derr × pmp_mmio 为有限枚举，定向已覆盖 exceptionInfo 抑制与 af/hwe
    - scenario: S-VEC-01
      status: not-applicable
      reason: 向量写回仅 v0Wen 0/1 与固定通道契约，定向已覆盖 vldout/v0Rf/vldS3WakeUp 互斥；OBS-7/8 宽度合同 open
    - scenario: S-TRIG-01-MATCH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_trig_01_match_slots
      strategy: 10 random vectors per seed over 4 trigger slots, matchType 0/2/3 with matched/mismatched tdata2, action 0/1/2,
        triggerCanRaiseBpExp, enable/select/debug/load, vector/scalar writeback and random fullva/data; compare trigger action,
        exceptionVec_3 and writeback channel against independent candidate match/action model
      seed: 664997
    - scenario: S-TRIG-01-NOQUERY
      status: not-applicable
      reason: noQuery 强制 triggerAction=0xF 为固定规则，定向已覆盖匹配与不匹配两类配置
    - scenario: S-TRIG-01-ISVEC
      status: not-applicable
      reason: isVectorUnitStride/isPrf 为有限布尔组合，定向已逐项覆盖 swInstrPrefetch 与 trigger 后果
    - scenario: S-NUKE-01-QUERY
      status: not-applicable
      reason: rar/raw 响应 valid/nuke × ldldVioCheckEnable 0/1 为有限枚举，定向已覆盖查询/rollback/revoke；时序合同 open
    - scenario: S-NUKE-02-STA
      status: not-applicable
      reason: 候选 nuke 匹配维度为有限枚举（matchType 1/2/3、paddr 匹配/不匹配、robIdx 年龄、mask 交集、sqIdx），定向已覆盖关键组合；合同 open，随机不增加已确认判据
    - scenario: S-PERF-01-TRAIN
      status: not-applicable
      reason: entrance[5]/[6] 与训练抑制条件为有限枚举，定向已覆盖 S1/S2 训练提示与 bits
    - scenario: S-PERF-01-SWINSTR
      status: not-applicable
      reason: 软件预取分类由固定 instrType/pftType 组合决定，定向已覆盖 swInstrPrefetch 与 hint 抑制
    - scenario: S-PERF-01-PERF
      status: not-applicable
      reason: 8 个性能计数器事件定义缺失（gap），定向仅按候选事件检查增量与延迟；随机计数只会重复未确认映射，需先提供事件合同
    - scenario: S-PREFETCH-01-HW
      status: not-applicable
      reason: 硬件预取 pftCoh 0/1 为有限枚举，定向已覆盖 S3 写回抑制与训练输出；R-PREFETCH-01 合同 open
    - scenario: S-PREFETCH-01-SW
      status: not-applicable
      reason: 软件预取 pftCoh 0/1 为有限枚举；verification__README 历史写回 FAIL 未归因且写回合同 open，随机不增加已确认判据
    - scenario: S-OBS-01-STATIC
      status: not-applicable
      reason: OBS-1..13 为静态端口/宽度/常量对账，无可随机激励
  line_coverage:
    run: results/20261226T081053Z-168ecd33
    source: ut_project/docs/spec/verification/NewLoadUnit.md
    observation: '基于当前全量 results/20261226T081053Z-168ecd33 (66 PASS) 核对全部原生零点: line 2 点仅 NewLoadUnit_top.sv 生成的 DPI finish 回调;
      branch 6 点均为生成 RTL initial RANDOMIZE_REG_INIT 的 if(reset) 隐式 else; toggle 148 点已逐点归因: 结构常量 112 点 (entrance 19, perf 零扩展
      47, s3ShiftAndExtData 高 64 位 30, pftType 1, dcache cmd/instrtype 9, cause 7/12 6) 与 producer 编码合同未确认的 fuOpType[10,8,7]
      36 点 (optional)。'
    next_action: 保持 R1-R9 与 OBS-1..13 的 open 残余不变；如需关闭 fuOpType 高位与 OBS-6 等缺口，请提供方给出 load-* 子合同/producer 编码合同与 cause 7/12 定义。本轮不修改
      docs/spec，不再补测以规避未提供合同的端口压力。
    uncovered:
    - metric: branch
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitDataPath.sv
      line: 693
      group:
        scope: source-line
      status: justified
      reason: 该分支是生成 RTL 的 initial RANDOMIZE_REG_INIT 时间 0 初始化块中 if (reset) 的隐式 else（false 分支）。按 design/NewLoadUnit.md:52 与
        R-RST-01，数据寄存器故意不复位且复位在首次求值前保持高有效；该 else 仅是仿真随机初始化路径，不是 POR 复位后可到达的功能状态。
    - metric: branch
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS0.sv
      line: 662
      group:
        scope: source-line
      status: justified
      reason: 该分支是生成 RTL 的 initial RANDOMIZE_REG_INIT 时间 0 初始化块中 if (reset) 的隐式 else（false 分支）。按 design/NewLoadUnit.md:52 与
        R-RST-01，数据寄存器故意不复位且复位在首次求值前保持高有效；该 else 仅是仿真随机初始化路径，不是 POR 复位后可到达的功能状态。
    - metric: branch
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS1.sv
      line: 697
      group:
        scope: source-line
      status: justified
      reason: 该分支是生成 RTL 的 initial RANDOMIZE_REG_INIT 时间 0 初始化块中 if (reset) 的隐式 else（false 分支）。按 design/NewLoadUnit.md:52 与
        R-RST-01，数据寄存器故意不复位且复位在首次求值前保持高有效；该 else 仅是仿真随机初始化路径，不是 POR 复位后可到达的功能状态。
    - metric: branch
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS2.sv
      line: 977
      group:
        scope: source-line
      status: justified
      reason: 该分支是生成 RTL 的 initial RANDOMIZE_REG_INIT 时间 0 初始化块中 if (reset) 的隐式 else（false 分支）。按 design/NewLoadUnit.md:52 与
        R-RST-01，数据寄存器故意不复位且复位在首次求值前保持高有效；该 else 仅是仿真随机初始化路径，不是 POR 复位后可到达的功能状态。
    - metric: branch
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS3.sv
      line: 750
      group:
        scope: source-line
      status: justified
      reason: 该分支是生成 RTL 的 initial RANDOMIZE_REG_INIT 时间 0 初始化块中 if (reset) 的隐式 else（false 分支）。按 design/NewLoadUnit.md:52 与
        R-RST-01，数据寄存器故意不复位且复位在首次求值前保持高有效；该 else 仅是仿真随机初始化路径，不是 POR 复位后可到达的功能状态。
    - metric: branch
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 1228
      group:
        scope: source-line
      status: justified
      reason: 该分支是生成 RTL 的 initial RANDOMIZE_REG_INIT 时间 0 初始化块中 if (reset) 的隐式 else（false 分支）。按 design/NewLoadUnit.md:52 与
        R-RST-01，数据寄存器故意不复位且复位在首次求值前保持高有效；该 else 仅是仿真随机初始化路径，不是 POR 复位后可到达的功能状态。
    - metric: line
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit_top.sv
      line: 1365
      status: justified
      reason: NewLoadUnit_top.sv:1364-1367 生成的 DPI-C 导出 finish_MnBWItBzytO 函数体 $finish 仅由外部 C 侧显式调用；当前 Toffee 环境在 ut_project/conftest.py:62
        用 dut.Finish() 结束仿真，从不调用该导出且 DUT 功能路径不调用它。该两行属 harness 结束回调，不属于 NewLoadUnit 行为。
    - metric: line
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit_top.sv
      line: 1366
      status: justified
      reason: NewLoadUnit_top.sv:1364-1367 生成的 DPI-C 导出 finish_MnBWItBzytO 函数体 $finish 仅由外部 C 侧显式调用；当前 Toffee 环境在 ut_project/conftest.py:62
        用 dut.Finish() 结束仿真，从不调用该导出且 DUT 功能路径不调用它。该两行属 harness 结束回调，不属于 NewLoadUnit 行为。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/Arbiter7_LoadStageIO.sv
      line: 17
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/Arbiter7_LoadStageIO.sv
      line: 88
      group:
        scope: source-line
      status: justified
      reason: Arbiter7_LoadStageIO.sv:262-269 将 lane entrance 重写为 0x01/0x02/0x08/0x40（in_2 透传同域）及无 valid 默认 0x80；verification/NewLoadUnit.md:189-190
        (R-S0-01) 明确端口面不会出现 entrance[5]=0x20 或同拍组合，bit4=0x10/bit5=0x20 从不置位，bit7=0x80 仅无 valid 默认分支且 pipeOut 仅在 valid 捕获。所有
        S0-S4/Arbiter entrance 零点均为该重写后的常量/不可达位。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/Arbiter7_LoadStageIO.sv
      line: 101
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/Arbiter7_LoadStageIO.sv
      line: 174
      group:
        scope: source-line
      status: justified
      reason: LoadUnitS0.sv:842 将 ldin lane 的 accessType_pftType 固定为 {1'h1, scalarIssue_bits_noQuery}，verification/NewLoadUnit.md:190
        也记录 ldin 强制 pftType[1]=1；因此 Arbiter io_in_5_bits_accessType_pftType[1] 恒 1，翻转零点为结构常量。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/Arbiter7_LoadStageIO.sv
      line: 208
      group:
        scope: source-line
      status: justified
      reason: Arbiter7_LoadStageIO.sv:262-269 将 lane entrance 重写为 0x01/0x02/0x08/0x40（in_2 透传同域）及无 valid 默认 0x80；verification/NewLoadUnit.md:189-190
        (R-S0-01) 明确端口面不会出现 entrance[5]=0x20 或同拍组合，bit4=0x10/bit5=0x20 从不置位，bit7=0x80 仅无 valid 默认分支且 pipeOut 仅在 valid 捕获。所有
        S0-S4/Arbiter entrance 零点均为该重写后的常量/不可达位。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/Arbiter7_LoadStageIO.sv
      line: 221
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitDataPath.sv
      line: 51
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitDataPath.sv
      line: 204
      group:
        scope: source-line
      status: justified
      reason: LoadUnitDataPath.sv:704-705 显式将 io_s3ShiftAndExtData 高 64 位固定为 64'h0，仅低 64 位由扩展器驱动；高半部位 30 个翻转零点恒 0，属结构常量（OBS-7
        高 64 位不可观察缺口保持 open）。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitDataPath.sv
      line: 209
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS0.sv
      line: 50
      group:
        scope: source-line
      status: justified
      reason: Arbiter7_LoadStageIO.sv:262-269 将 lane entrance 重写为 0x01/0x02/0x08/0x40（in_2 透传同域）及无 valid 默认 0x80；verification/NewLoadUnit.md:189-190
        (R-S0-01) 明确端口面不会出现 entrance[5]=0x20 或同拍组合，bit4=0x10/bit5=0x20 从不置位，bit7=0x80 仅无 valid 默认分支且 pipeOut 仅在 valid 捕获。所有
        S0-S4/Arbiter entrance 零点均为该重写后的常量/不可达位。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS0.sv
      line: 63
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS0.sv
      line: 109
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS0.sv
      line: 181
      group:
        scope: source-line
      status: justified
      reason: Arbiter7_LoadStageIO.sv:262-269 将 lane entrance 重写为 0x01/0x02/0x08/0x40（in_2 透传同域）及无 valid 默认 0x80；verification/NewLoadUnit.md:189-190
        (R-S0-01) 明确端口面不会出现 entrance[5]=0x20 或同拍组合，bit4=0x10/bit5=0x20 从不置位，bit7=0x80 仅无 valid 默认分支且 pipeOut 仅在 valid 捕获。所有
        S0-S4/Arbiter entrance 零点均为该重写后的常量/不可达位。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS0.sv
      line: 194
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS0.sv
      line: 273
      group:
        scope: source-line
      status: justified
      reason: LoadUnitS0.sv:1009-1018 生成 io_dcacheReq_bits_cmd={3'h0, ...} 与 io_dcacheReq_bits_instrtype={2'h0, {2{instrType[2]}}}；因此
        cmd[2] 与 instrtype[3:2] 恒 0。顶层 NewLoadUnit.sv/top 仅从 S0 透传这两个字段。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS0.sv
      line: 277
      group:
        scope: source-line
      status: justified
      reason: LoadUnitS0.sv:1009-1018 生成 io_dcacheReq_bits_cmd={3'h0, ...} 与 io_dcacheReq_bits_instrtype={2'h0, {2{instrType[2]}}}；因此
        cmd[2] 与 instrtype[3:2] 恒 0。顶层 NewLoadUnit.sv/top 仅从 S0 透传这两个字段。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS0.sv
      line: 307
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS0.sv
      line: 308
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS0.sv
      line: 444
      group:
        scope: source-line
      status: justified
      reason: Arbiter7_LoadStageIO.sv:262-269 将 lane entrance 重写为 0x01/0x02/0x08/0x40（in_2 透传同域）及无 valid 默认 0x80；verification/NewLoadUnit.md:189-190
        (R-S0-01) 明确端口面不会出现 entrance[5]=0x20 或同拍组合，bit4=0x10/bit5=0x20 从不置位，bit7=0x80 仅无 valid 默认分支且 pipeOut 仅在 valid 捕获。所有
        S0-S4/Arbiter entrance 零点均为该重写后的常量/不可达位。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS0.sv
      line: 457
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS1.sv
      line: 50
      group:
        scope: source-line
      status: justified
      reason: Arbiter7_LoadStageIO.sv:262-269 将 lane entrance 重写为 0x01/0x02/0x08/0x40（in_2 透传同域）及无 valid 默认 0x80；verification/NewLoadUnit.md:189-190
        (R-S0-01) 明确端口面不会出现 entrance[5]=0x20 或同拍组合，bit4=0x10/bit5=0x20 从不置位，bit7=0x80 仅无 valid 默认分支且 pipeOut 仅在 valid 捕获。所有
        S0-S4/Arbiter entrance 零点均为该重写后的常量/不可达位。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS1.sv
      line: 63
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS1.sv
      line: 190
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS1.sv
      line: 209
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS1.sv
      line: 312
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS1.sv
      line: 313
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS2.sv
      line: 109
      group:
        scope: source-line
      status: justified
      reason: Arbiter7_LoadStageIO.sv:262-269 将 lane entrance 重写为 0x01/0x02/0x08/0x40（in_2 透传同域）及无 valid 默认 0x80；verification/NewLoadUnit.md:189-190
        (R-S0-01) 明确端口面不会出现 entrance[5]=0x20 或同拍组合，bit4=0x10/bit5=0x20 从不置位，bit7=0x80 仅无 valid 默认分支且 pipeOut 仅在 valid 捕获。所有
        S0-S4/Arbiter entrance 零点均为该重写后的常量/不可达位。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS2.sv
      line: 128
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS2.sv
      line: 374
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS2.sv
      line: 375
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS2.sv
      line: 376
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS2.sv
      line: 377
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS2.sv
      line: 582
      group:
        scope: source-line
      status: justified
      reason: Arbiter7_LoadStageIO.sv:262-269 将 lane entrance 重写为 0x01/0x02/0x08/0x40（in_2 透传同域）及无 valid 默认 0x80；verification/NewLoadUnit.md:189-190
        (R-S0-01) 明确端口面不会出现 entrance[5]=0x20 或同拍组合，bit4=0x10/bit5=0x20 从不置位，bit7=0x80 仅无 valid 默认分支且 pipeOut 仅在 valid 捕获。所有
        S0-S4/Arbiter entrance 零点均为该重写后的常量/不可达位。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS2.sv
      line: 601
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS3.sv
      line: 50
      group:
        scope: source-line
      status: justified
      reason: Arbiter7_LoadStageIO.sv:262-269 将 lane entrance 重写为 0x01/0x02/0x08/0x40（in_2 透传同域）及无 valid 默认 0x80；verification/NewLoadUnit.md:189-190
        (R-S0-01) 明确端口面不会出现 entrance[5]=0x20 或同拍组合，bit4=0x10/bit5=0x20 从不置位，bit7=0x80 仅无 valid 默认分支且 pipeOut 仅在 valid 捕获。所有
        S0-S4/Arbiter entrance 零点均为该重写后的常量/不可达位。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS3.sv
      line: 69
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS3.sv
      line: 136
      group:
        scope: source-line
      status: justified
      reason: Arbiter7_LoadStageIO.sv:262-269 将 lane entrance 重写为 0x01/0x02/0x08/0x40（in_2 透传同域）及无 valid 默认 0x80；verification/NewLoadUnit.md:189-190
        (R-S0-01) 明确端口面不会出现 entrance[5]=0x20 或同拍组合，bit4=0x10/bit5=0x20 从不置位，bit7=0x80 仅无 valid 默认分支且 pipeOut 仅在 valid 捕获。所有
        S0-S4/Arbiter entrance 零点均为该重写后的常量/不可达位。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS3.sv
      line: 190
      group:
        scope: source-line
      status: justified
      reason: Arbiter7_LoadStageIO.sv:262-269 将 lane entrance 重写为 0x01/0x02/0x08/0x40（in_2 透传同域）及无 valid 默认 0x80；verification/NewLoadUnit.md:189-190
        (R-S0-01) 明确端口面不会出现 entrance[5]=0x20 或同拍组合，bit4=0x10/bit5=0x20 从不置位，bit7=0x80 仅无 valid 默认分支且 pipeOut 仅在 valid 捕获。所有
        S0-S4/Arbiter entrance 零点均为该重写后的常量/不可达位。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS3.sv
      line: 289
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS3.sv
      line: 342
      group:
        scope: source-line
      status: justified
      reason: LoadUnitS3.sv:555-590 的 13-bit one-hot cause 编码器只产生 bit0..6 与 bit8..11 (13'h1..13'h800)，bit7 与 bit12 从未赋值而恒 0；verification/NewLoadUnit.md:134/188
        的 OBS-6 明确记录 cause 7/12 恒 0 且定义未闭合。此处置只针对结构常量零点，不关闭 OBS-6 缺口。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS3.sv
      line: 347
      group:
        scope: source-line
      status: justified
      reason: LoadUnitS3.sv:555-590 的 13-bit one-hot cause 编码器只产生 bit0..6 与 bit8..11 (13'h1..13'h800)，bit7 与 bit12 从未赋值而恒 0；verification/NewLoadUnit.md:134/188
        的 OBS-6 明确记录 cause 7/12 恒 0 且定义未闭合。此处置只针对结构常量零点，不关闭 OBS-6 缺口。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS3.sv
      line: 353
      group:
        scope: source-line
      status: justified
      reason: Arbiter7_LoadStageIO.sv:262-269 将 lane entrance 重写为 0x01/0x02/0x08/0x40（in_2 透传同域）及无 valid 默认 0x80；verification/NewLoadUnit.md:189-190
        (R-S0-01) 明确端口面不会出现 entrance[5]=0x20 或同拍组合，bit4=0x10/bit5=0x20 从不置位，bit7=0x80 仅无 valid 默认分支且 pipeOut 仅在 valid 捕获。所有
        S0-S4/Arbiter entrance 零点均为该重写后的常量/不可达位。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS3.sv
      line: 366
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS3.sv
      line: 594
      group:
        scope: source-line
      status: justified
      reason: Arbiter7_LoadStageIO.sv:262-269 将 lane entrance 重写为 0x01/0x02/0x08/0x40（in_2 透传同域）及无 valid 默认 0x80；verification/NewLoadUnit.md:189-190
        (R-S0-01) 明确端口面不会出现 entrance[5]=0x20 或同拍组合，bit4=0x10/bit5=0x20 从不置位，bit7=0x80 仅无 valid 默认分支且 pipeOut 仅在 valid 捕获。所有
        S0-S4/Arbiter entrance 零点均为该重写后的常量/不可达位。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS4.sv
      line: 4
      group:
        scope: source-line
      status: justified
      reason: Arbiter7_LoadStageIO.sv:262-269 将 lane entrance 重写为 0x01/0x02/0x08/0x40（in_2 透传同域）及无 valid 默认 0x80；verification/NewLoadUnit.md:189-190
        (R-S0-01) 明确端口面不会出现 entrance[5]=0x20 或同拍组合，bit4=0x10/bit5=0x20 从不置位，bit7=0x80 仅无 valid 默认分支且 pipeOut 仅在 valid 捕获。所有
        S0-S4/Arbiter entrance 零点均为该重写后的常量/不可达位。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/NewLoadUnit/LoadUnitS4.sv
      line: 48
      group:
        scope: source-line
      status: justified
      reason: Arbiter7_LoadStageIO.sv:262-269 将 lane entrance 重写为 0x01/0x02/0x08/0x40（in_2 透传同域）及无 valid 默认 0x80；verification/NewLoadUnit.md:189-190
        (R-S0-01) 明确端口面不会出现 entrance[5]=0x20 或同拍组合，bit4=0x10/bit5=0x20 从不置位，bit7=0x80 仅无 valid 默认分支且 pipeOut 仅在 valid 捕获。所有
        S0-S4/Arbiter entrance 零点均为该重写后的常量/不可达位。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 192
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 245
      group:
        scope: source-line
      status: justified
      reason: LoadUnitS3.sv:555-590 的 13-bit one-hot cause 编码器只产生 bit0..6 与 bit8..11 (13'h1..13'h800)，bit7 与 bit12 从未赋值而恒 0；verification/NewLoadUnit.md:134/188
        的 OBS-6 明确记录 cause 7/12 恒 0 且定义未闭合。此处置只针对结构常量零点，不关闭 OBS-6 缺口。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 250
      group:
        scope: source-line
      status: justified
      reason: LoadUnitS3.sv:555-590 的 13-bit one-hot cause 编码器只产生 bit0..6 与 bit8..11 (13'h1..13'h800)，bit7 与 bit12 从未赋值而恒 0；verification/NewLoadUnit.md:134/188
        的 OBS-6 明确记录 cause 7/12 恒 0 且定义未闭合。此处置只针对结构常量零点，不关闭 OBS-6 缺口。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 290
      group:
        scope: source-line
      status: justified
      reason: LoadUnitS0.sv:1009-1018 生成 io_dcacheReq_bits_cmd={3'h0, ...} 与 io_dcacheReq_bits_instrtype={2'h0, {2{instrType[2]}}}；因此
        cmd[2] 与 instrtype[3:2] 恒 0。顶层 NewLoadUnit.sv/top 仅从 S0 透传这两个字段。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 294
      group:
        scope: source-line
      status: justified
      reason: LoadUnitS0.sv:1009-1018 生成 io_dcacheReq_bits_cmd={3'h0, ...} 与 io_dcacheReq_bits_instrtype={2'h0, {2{instrType[2]}}}；因此
        cmd[2] 与 instrtype[3:2] 恒 0。顶层 NewLoadUnit.sv/top 仅从 S0 透传这两个字段。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 711
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 712
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 715
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 716
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 1135
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 1136
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 1138
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 1139
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 1141
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 1143
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 1145
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 1146
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 1147
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit.sv
      line: 1149
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit_top.sv
      line: 149
      group:
        scope: source-line
      status: optional
      reason: verification/NewLoadUnit.md:26,118,485 与 R4 明确：fuOpType/size 合法 producer 编码合同未提供，缺合同前端口压力只代表端口可达、不代表生产可达，也不得作为功能反例或
        PASS 依据。fuOpType[10,8,7] 在当前候选/定向场景 (0x0..0x14,0x72 等) 未出现，且无独立合同证明其不可达或由生产方驱动；toggle 实际有效覆盖率 99.376% >= 90% 阈值，按 guide_doc/ut_coverage.md
        将这一组合同未确认位登记 optional，保留 R4/S-S0-02-ADDR 缺口 open，不计 PASS。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit_top.sv
      line: 202
      group:
        scope: source-line
      status: justified
      reason: LoadUnitS3.sv:555-590 的 13-bit one-hot cause 编码器只产生 bit0..6 与 bit8..11 (13'h1..13'h800)，bit7 与 bit12 从未赋值而恒 0；verification/NewLoadUnit.md:134/188
        的 OBS-6 明确记录 cause 7/12 恒 0 且定义未闭合。此处置只针对结构常量零点，不关闭 OBS-6 缺口。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit_top.sv
      line: 207
      group:
        scope: source-line
      status: justified
      reason: LoadUnitS3.sv:555-590 的 13-bit one-hot cause 编码器只产生 bit0..6 与 bit8..11 (13'h1..13'h800)，bit7 与 bit12 从未赋值而恒 0；verification/NewLoadUnit.md:134/188
        的 OBS-6 明确记录 cause 7/12 恒 0 且定义未闭合。此处置只针对结构常量零点，不关闭 OBS-6 缺口。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit_top.sv
      line: 247
      group:
        scope: source-line
      status: justified
      reason: LoadUnitS0.sv:1009-1018 生成 io_dcacheReq_bits_cmd={3'h0, ...} 与 io_dcacheReq_bits_instrtype={2'h0, {2{instrType[2]}}}；因此
        cmd[2] 与 instrtype[3:2] 恒 0。顶层 NewLoadUnit.sv/top 仅从 S0 透传这两个字段。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit_top.sv
      line: 251
      group:
        scope: source-line
      status: justified
      reason: LoadUnitS0.sv:1009-1018 生成 io_dcacheReq_bits_cmd={3'h0, ...} 与 io_dcacheReq_bits_instrtype={2'h0, {2{instrType[2]}}}；因此
        cmd[2] 与 instrtype[3:2] 恒 0。顶层 NewLoadUnit.sv/top 仅从 S0 透传这两个字段。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit_top.sv
      line: 668
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit_top.sv
      line: 669
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit_top.sv
      line: 672
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
    - metric: toggle
      build: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
      source: /home/piyan/XS/workspace/output/task-000048/workspace/ut_project/dut/NewLoadUnit/NewLoadUnit_top.sv
      line: 673
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL LoadUnitS0.sv:1092-1093 / LoadUnitS1.sv:879-880 / LoadUnitS2.sv:1131-1134 将 1-bit 事件计数值零扩展为 {5'h0, bit}；父块
        NewLoadUnit.sv:1170-1182 仅寄存并复制该 6-bit 值到 io_perf_*_value_REG*/io_perf_*_value (NewLoadUnit.sv:2854-2861)。故所有 perf 输出
        bit>=1 恒 0，属结构常量；S-PERF-01-PERF/OBS-1..4 的事件定义缺口保持 open。
  review:
    run: results/20261226T081053Z-168ecd33
    source: ut_project/docs/spec/verification/NewLoadUnit.md
    observation: '综合复核当前签名全量 results/20261226T081053Z-168ecd33：66 PASS / 0 FAIL / 0 uncertain（59 个功能节点 + 7 个环境自检），与 refine_tests/random/line_coverage
      条目对应的现有完整运行一致；RTL 与测试代码未变化，复用当前全量原始回执、覆盖和波形，不重复仿真。UTProject audit 的 groups、checkpoints、refine、line_map、random 均通过；验证规格
      14 个 behavior_groups、26 条 requirements、26 个 checkpoints、48 个 active 场景（1 个 deferred）与全量场景标签及节点对账一致；功能覆盖报告 14/14 组 covered、无
      illegal 命中，Functional coverage target met: true；原生覆盖审阅 state=complete（line 759/761 raw 99.74%/effective 100%，justified
      2；branch 40/46 raw 86.96%/effective 100%，justified 6；toggle 23578/23726 raw 99.38%/effective 99.85%，justified 112、optional
      36），当前无必验 gap 阻塞覆盖门槛。静态候选 22 条均已维护：3 条 out-of-domain、19 条 unconfirmed，当前全量无动态 FAIL、docs/bugs/open 无失败节点。残余保持 open：R1-R9、OBS-1..13、全部
      26 条 requirements 的 basis 为 inferred/open、缺失的 load-* 子合同与设计 owner 签核、外部 producer/consumer 合法域及历史 LSU-HWPF-MISS-001/LSU-MATCHINV-CAUSE-001/LSU-S3-KILL-WB-001
      尚未闭合；交付状态 INCOMPLETE 来自未确认依据与排除范围，而非功能节点失败。观察仅来自顶层导出端口，OBS-13 内部信号不可直接观察，登记残余不表示硬件验收通过。'
    next_action: 综合复核已完成，无新增必验功能或原生覆盖 gap；保持 R1-R9、OBS-1..13、19 条 unconfirmed 静态候选和缺失子合同/owner 签核为 open，待提供独立合同与消费者依据后按受影响场景、静态候选及覆盖点重新评估并补测；后续归档与交付继续复用当前签名全量
      results/20261226T081053Z-168ecd33，不把 INCOMPLETE 改写为 PASS。
```

## 逐场景复核说明

- 48 个 active 场景（含本轮补充的合法子例）由当前全量中的 49 个功能测试节点执行；每个场景均检查输入身份（robIdx/lqIdx/pdest 等）与预期结果，并在有限窗口结清响应/取消，核对无额外 valid 脉冲或重复写回。
- 1 个 deferred 场景与所有 gap/open 项保持未证明状态；静态对账与观察缺口（OBS-1..13、R1-R9）不因测试 PASS 或功能 bin 达到 100% 而关闭。
- 仅对不可达/负向/域外行为登记 Bin.ignore/Bin.illegal，并在验证规格中保留其独立依据与影响；相关行为仍作为未验证残余跟踪。
