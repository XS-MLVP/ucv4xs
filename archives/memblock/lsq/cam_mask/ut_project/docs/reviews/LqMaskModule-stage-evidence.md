
# LqMaskModule stage_evidence

```yaml
kind: stage_evidence
dut: "LqMaskModule"
reviews:
  refine_tests:
    run: results/20261225T164645Z-a0d0df94
    source: ut_project/docs/spec/verification/LqMaskModule.md#硬件事务与场景计划
    observation: 按当前签名完整全量 results/20261225T164645Z-a0d0df94 复核（前次 refine_tests 指向旧全量 results/20261225T145505Z-acf966db）。当前全量
      20 PASS：13 功能 + 7 selftest；0 FAIL/UNCERTAIN；manifest committed、coverage_complete=true、functional_groups=10、requested seed
      829034；前次与本次之间仅修改 tests/test_api_functional.py 与 conftest.py 的随机 seed 接线与 pytest 标记，未削弱断言，故以当前全量重新核对：逐场景反查 design 8 条要求/8
      个 checkpoint 与 verification 21 个 active 场景，W-SINGLE-ALL/W-BANK-MULTI/W-BOUNDARY-ALIAS/P-WRITE-ALL 由 test_api_offer_accept_response_finish、test_api_all_write_ports_all_slots、test_api_bank_multi_and_boundary_aliases
      在真实 DUT 上经 3 写口×56 槽位与 16 个 bank 边界写后在 pre/post 稳定窗口比较两查询口完整 2×56 位；T-EDGE-PAIR/T-QUERY-COMBO/T-PIPE-DRAIN 在 N_pre/N_post/N1_pre/N1_post
      四窗口覆盖两种键转换与连续写排空；H-IDLE-POISON/H-MIXED-POISON 覆盖全禁用毒化与混合启用/在途写；M-EMPTY-SINGLE-MULTI/M-FULL-POOL/M-NO-FILTER 比较完整 56 位候选集合且
      56 槽位均命中与不命中；P-QUERY-INDEP/P-QUERY-CROSS 同拍与相邻拍双查询独立；B-ZERO-DISJOINT/B-SINGLE-BIT-SWEEP/B-MULTI-SLOT 覆盖 16 字节位命中/不命中、7 类相交分类与
      16 次单 bit 还原；R-SAME-SLOT-CONSEC/R-CROSS-BANK/R-CONCURRENT-PORTS/R-RANDOM 覆盖相邻拍同槽覆盖、8 bank 交错、跨口覆盖与固定种子随机。断言与独立判据复核：SlotModel
      仅由合法请求历史按 N+1 可见时间排队推导 expected，不读取 DUT 内部 data/DelayN 或实际输出反推；env.check_query 与 check_inputs 在 pre/post 双相位比较完整 112 位并校验输入；每场景结束调用
      _finish 施加空闲拍并要求 outstanding_writes=0；非法域（同拍同地址多写、waddr 56..63）与删除端口不作为合法输入或 PASS 依据。功能覆盖接入与复核：在 env/__init__.py 的同一快照消费路径接入
      LqMaskCoverage 采样（未写槽位按 M-INIT None 屏蔽，match_slots 仅在 56 槽均已知时采样）；当前全量 functional-coverage.json coverage=100.0 且 covered=true，10
      组为 write_route/timing_edges/timing_pipeline/hold_gating/match_set/match_slots/port_independence/byte_bits/byte_classes/slot_reuse；selftest
      的受管功能采样由 runner 排除。仍未验证/残余：I-UNWRITTEN-QUERY 与 M-INIT/C-INIT 保持 deferred/open（无 reset 与设计 owner 确认的初值/屏蔽合同，验证侧以 None 屏蔽且不计入通过）；X-SAME-ADDR-MULTI/X-OOB-WADDR/X-DELETED-PORTS
      为 out-of-domain；M-WRITE/M-TIMING/M-HOLD/M-MATCH/M-PORTS/M-BYTES/M-REUSE 仍为 inferred，derive 模式无设计 owner 独立确认文档，不宣称整体硬件通过。
    next_action: 保留当前全量功能覆盖 100% 与 20 PASS 证据；后续最终交付按同轮签名与 UTProject(action="summary") 刷新；M-INIT 与非法域残余需设计 owner 独立输入后另行补测。
  random:
    source: ut_project/docs/spec/verification/LqMaskModule.md#硬件事务与场景计划
    observation: 逐场景判断约束随机是否增加输入/历史/组合空间：仅 R-RANDOM（EQ-R-RANDOM）存在 0~3 路合法写×地址互异×16 位 wdata×双查询 mask×禁用口毒化的长历史大空间，定向场景无法穷举交互，已用
      @pytest.mark.random 标记真实 DUT 节点 tests/test_api_functional.py::test_api_constrained_random_history 并以独立 SlotModel/OR-MATCH-FN
      逐拍比较全池 112 位；其余 active 场景均为有限可穷举的固定类别、边界、窗口或逐口遍历（如 3×56 写口槽位、16 边界槽、四时序窗口、16 字节位、五类相交、8 bank 交错），随机不增加可区分输入或结果域，给 not-applicable。I-UNWRITTEN-QUERY
      因 M-INIT open/deferred 且无独立初值合同无法构造随机期望；X-* 为 out-of-domain。种子接线复核：conftest 现从 pytest 选项 toffee_ut_seed 读取请求 seed，经 +verilator+seed
      原生构造 argv 与 xspcomm.XSeed 传入，并向 runner 声明 toffee_ut_seed；R-RANDOM 的 random.Random 使用 requested_seed（非硬编码），请求 seed 829034
      定向运行与当前完整运行 results/20261225T164645Z-a0d0df94（20 PASS：13 功能+7 selftest）回执均记录 declared_native_seed=829034。残余：随机仅覆盖 seed
      829034 的固定 32 拍+重建历史，不宣称随机空间全穷举；M-INIT/open 与非法域/删除端口保持未验证或 out-of-domain。
    next_action: 保留 R-RANDOM 精确 nodeid 与请求/声明 seed 829034 的当前回执；最终报告继续列出 M-INIT/open、X-* out-of-domain 与有限 seed 随机空间残余，后续如需扩大随机空间须以可复现
      seed 复验。
    strategies:
    - scenario: W-SINGLE-ALL
      status: not-applicable
      reason: 单写口×56槽位共3×56=168个写口×槽位组合已由定向场景完整枚举，各槽位共享同一写存储语义，随机不增加可区分的输入或结果域
    - scenario: W-BANK-MULTI
      status: not-applicable
      reason: 8个bank的同bank内多写与跨bank多写组合已按bank边界定向枚举且56槽位均参与比较，无更大未明结果域，随机不能替代定向边界
    - scenario: W-BOUNDARY-ALIAS
      status: not-applicable
      reason: 16个bank边界槽（0/6/7/.../49/55）及相邻槽的别名风险已逐一固定定向枚举，边界集合有限且穷举，无需随机
    - scenario: T-EDGE-PAIR
      status: not-applicable
      reason: 写可见延迟仅涉及N前/N后/N+1前/N+1后四个固定观察窗口与两种键转换方向，已逐一成对定向比较，随机不增加时间域取值
    - scenario: T-QUERY-COMBO
      status: not-applicable
      reason: 查询为纯组合传播，已定向覆盖零/单bit/全1查询及写生效前后的组合变化，结果由OR函数确定且无需随机抽样
    - scenario: T-PIPE-DRAIN
      status: not-applicable
      reason: 连续N/N+1/N+2写与后续空闲拍排空为固定短序列，已逐拍定向检查每次N+1可见及无迟到写，序列空间有限
    - scenario: H-IDLE-POISON
      status: not-applicable
      reason: 空闲禁用拍毒化地址取边界与已写槽位、数据取全1，保持语义对合法毒化值无差别，定向样本已覆盖等价类，随机不增加结果域
    - scenario: H-MIXED-POISON
      status: not-applicable
      reason: 混合启用/禁用、在途写加禁用毒化三类固定历史已定向枚举，只有启用口按自身N+1生效，语义与毒化值无关
    - scenario: M-EMPTY-SINGLE-MULTI
      status: not-applicable
      reason: 候选集合由OR_b(mask[b]&data[j][b])确定，零/单/多/跨bank/极值位类别已定向覆盖且每槽位均完成命中与不命中比较，随机不增加等价结果域
    - scenario: M-FULL-POOL
      status: not-applicable
      reason: 56个可区分槽位写入及全1/单bit/字节模式查询已覆盖完整56位候选集合，输入尺寸有限且穷举比较
    - scenario: M-NO-FILTER
      status: not-applicable
      reason: 多命中完整集合与单命中对照已定向构造并比较完整56位，输出无valid/年龄过滤的集合语义确定，随机不增加过滤结果域
    - scenario: P-QUERY-INDEP
      status: not-applicable
      reason: 两口同拍不同mask及零/全1对照已定向覆盖，端口独立性由纯组合函数确定，差异结果域（串用/不串用）已由正反例区分
    - scenario: P-QUERY-CROSS
      status: not-applicable
      reason: 相邻拍交换两口mask及随写改变已生效槽位为固定短序列，已逐拍比较完整112位，无更大历史空间
    - scenario: P-WRITE-ALL
      status: not-applicable
      reason: 3写口×56槽位=168次写入已全部逐一执行并经查询比较，是有限穷举空间，随机不能增加覆盖
    - scenario: B-ZERO-DISJOINT
      status: not-applicable
      reason: 存储值与被查询mask的零/不相交/部分相交/完全包含五类相交关系已按OR语义穷举分类，每类结果确定
    - scenario: B-SINGLE-BIT-SWEEP
      status: not-applicable
      reason: 16个字节位命中/不命中和16次单bit还原已逐一穷举，位宽固定为16，随机不增加位域
    - scenario: B-MULTI-SLOT
      status: not-applicable
      reason: 至少8个不同字节模式槽位并行与完整56位比较已定向覆盖同bank/跨bank，逐槽独立OR语义确定，随机不增加跨槽结果域
    - scenario: R-SAME-SLOT-CONSEC
      status: not-applicable
      reason: 相邻拍同槽位A/B/C连续覆盖（同口与跨口）及每个可见边沿已定向验证，覆盖旧键失效与N+1优先级，深度3关键转换已穷举
    - scenario: R-CROSS-BANK
      status: not-applicable
      reason: 覆盖8个bank的跨bank交错写并覆盖旧槽位的固定序列已逐拍全池比较，每槽位只受自身最后可见写影响，语义确定
    - scenario: R-CONCURRENT-PORTS
      status: not-applicable
      reason: 写口0→写口1连续同槽位A/B覆盖与写口2写另槽C的固定跨口历史已验证，关键竞争组合已定向覆盖
    - scenario: R-RANDOM
      status: tested
      nodeid: tests/test_api_functional.py::test_api_constrained_random_history
    - scenario: I-UNWRITTEN-QUERY
      status: not-applicable
      reason: deferred/gap：M-INIT open，无reset与独立初值/屏蔽合同，OR-INIT无独立expected，无法构造可验证的随机期望；验证侧以None屏蔽且不计入通过
    - scenario: X-SAME-ADDR-MULTI
      status: not-applicable
      reason: out-of-domain：源码LoadQueueData.scala:127-132 assert禁止且父块freeList保证同拍地址互异，不定义功能期望，不能作为合法随机输入
    - scenario: X-OOB-WADDR
      status: not-applicable
      reason: out-of-domain：父块freeList只产生0..55且生成RTL仅路由bits[55:0]，waddr 56..63不属于合法功能域
    - scenario: X-DELETED-PORTS
      status: not-applicable
      reason: out-of-domain：生成RTL无ren/raddr/rdata/release*/violationCheckLine/reset端口且父块未使用，不可驱动或观察
  line_coverage:
    run: results/20261225T164645Z-a0d0df94
    source: ut_project/dut/LqMaskModule/LqMaskModule_top.sv
    observation: 已用 CoverageInfo 核对当前签名完整全量 results/20261225T164645Z-a0d0df94 与比较全量 results/20261225T145505Z-acf966db（同构建 ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb、同
      seed 829034、均 20 PASS）：line 296/298=99.33%（阈值 99%）、branch 116/116=100%（阈值 99%）、toggle 1761/1761=100%（阈值 90%）；全部已采集零点仅为
      LqMaskModule_top.sv:269-270 两个物理行（两行分别是生成 wrapper 的 export 'DPI-C' finish_PfBDHPe990n 函数声明与 $finish 调用，属于 picker/Verilator
      wrapper 模块 LqMaskModule_top，不是 design RTL 端口行为；inspect.rtl_paths 仅登记 LqMaskModule.sv 及 DelayN 辅助 RTL，design 规格范围也把设计 RTL
      定义为 LqMaskModule.sv 等；conftest 在 20 个用例 teardown 均调用 dut.Finish() 但这两行仍为 0，说明正常 native 仿真无法经合法 DUT 端口或交易到达该 wrapper DPI
      终止钩子，对 DUT 输出行为无影响）。两次同构建完整运行的原生点集与计数一致：branch/toggle 零点集均空，line 零点集均为 {269,270}，故新增命中 0、回零 0；其余 296 行、116 分支点、1761 翻转点在两次运行中均保持命中。
    next_action: 该两个 wrapper 零点的 justified 处置已独立核对并写入；保留当前签名完整全量，不补等价 wrapper 钩子用例；若构建/输入变化或换用其他 wrapper 路径导致零点集变化，再按新 run 重查。M-INIT/open、X-*
      out-of-domain 等残余仍按验证规格记录，不因覆盖阶段通过而宣称硬件验收通过。
    uncovered:
    - metric: line
      build: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb
      source: /home/piyan/XS/workspace/output/task-000028/workspace/ut_project/dut/LqMaskModule/LqMaskModule_top.sv
      line: 269
      status: justified
      reason: 这两行位于 picker/Verilator 生成的 wrapper 模块 LqMaskModule_top（文件第 1 行及第 268-271 行），仅为 export 'DPI-C' 的 finish_PfBDHPe990n
        终止钩子（$finish），不连接任何 DUT 端口（clock/io_wen/io_waddr/io_wdata/io_violationMdata/io_violationMmask），不属于设计 RTL 功能行为；inspect.rtl_paths
        只登记 LqMaskModule.sv 与 DelayN 辅助块，design 规格也明确生成 RTL 为 LqMaskModule.sv 等而非该 wrapper。20 个真实 DUT 用例均在 conftest.py:84-85
        teardown 调用 dut.Finish()，该函数仍保持零计数，证明本原生 Verilator 构建下合法交易与 Finish() 路径均不执行此 DPI 包装函数；对 DUT 功能输出无影响，无可构造的合法输入使该两行命中，故按当前构建不可达/非
        DUT 功能范围处置为 justified。
    - metric: line
      build: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb
      source: /home/piyan/XS/workspace/output/task-000028/workspace/ut_project/dut/LqMaskModule/LqMaskModule_top.sv
      line: 270
      status: justified
      reason: 这两行位于 picker/Verilator 生成的 wrapper 模块 LqMaskModule_top（文件第 1 行及第 268-271 行），仅为 export 'DPI-C' 的 finish_PfBDHPe990n
        终止钩子（$finish），不连接任何 DUT 端口（clock/io_wen/io_waddr/io_wdata/io_violationMdata/io_violationMmask），不属于设计 RTL 功能行为；inspect.rtl_paths
        只登记 LqMaskModule.sv 与 DelayN 辅助块，design 规格也明确生成 RTL 为 LqMaskModule.sv 等而非该 wrapper。20 个真实 DUT 用例均在 conftest.py:84-85
        teardown 调用 dut.Finish()，该函数仍保持零计数，证明本原生 Verilator 构建下合法交易与 Finish() 路径均不执行此 DPI 包装函数；对 DUT 功能输出无影响，无可构造的合法输入使该两行命中，故按当前构建不可达/非
        DUT 功能范围处置为 justified。
  review:
    run: results/20261225T164645Z-a0d0df94
    source: ut_project/docs/spec/verification/LqMaskModule.md#硬件事务与场景计划
    observation: 以当前签名完整全量 results/20261225T164645Z-a0d0df94 对账（UTProject(action="runs")：full_run=results/20261225T164645Z-a0d0df94、comparison_run=results/20261225T145505Z-acf966db；manifest
      committed、pytest_exitstatus=0、coverage_complete=true、functional_groups=10；pytest 20 PASS = 13 功能 + 7 selftest，0 FAIL/ERROR/UNCERTAIN；requested
      seed 829034；native build ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb；receipt signature f06f727689e9a7657adc78ab83bde2a8f61226dc51f68724ee4aa23f2139749d）。依次调用
      UTProject(action="audit") phase=groups/checkpoints/refine/random 均返回 ok=true（仅结构证据，不证明行为正确）。需求对账：design 规格 8 条要求 M-WRITE/M-TIMING/M-HOLD/M-MATCH/M-PORTS/M-BYTES/M-REUSE
      为 inferred、M-INIT 为 open，全部归入 8 个 behavior_groups 并各有对应 checkpoint（C-*），无未分类行为族；未确认 next_action 均要求设计 owner 独立确认。场景矩阵对账：verification
      规格共 25 个场景 = 21 active + I-UNWRITTEN-QUERY（deferred/gap，M-INIT open）+ X-SAME-ADDR-MULTI/X-OOB-WADDR/X-DELETED-PORTS（out-of-domain）；21
      个 active 场景均映射到当前全量 13 个真实 DUT 功能用例（call 阶段 PASS）并经独立 SlotModel/OR-MATCH-FN 比较完整 2×56 位与 finish 排空义务。静态候选当前状态：6 个候选 =
      S-TIMING-1/S-WRITE-1/S-HOLD-1 ruled-out、S-INIT-1 unconfirmed、S-CONFLICT-1/S-OOB-1 out-of-domain（static_review 仍以当前全量证据核对，无
      rtl 失败节点、无需波形窗口）。功能覆盖：当前全量 manifest functional_groups=10 且 coverage_complete=true，functional-coverage.json coverage=100.0、covered=true，10
      组为 write_route/timing_edges/timing_pipeline/hold_gating/match_set/match_slots/port_independence/byte_bits/byte_classes/slot_reuse。原生覆盖审阅与当前回执一致：line_coverage.run=results/20261225T164645Z-a0d0df94，line
      296/298=99.33%（阈值 99%）、branch 116/116=100%（阈值 99%）、toggle 1761/1761=100%（阈值 90%），2 个已采集零点仅为 LqMaskModule_top.sv:269-270
      的 wrapper DPI $finish 钩子且 justified。随机对账：R-RANDOM 精确 nodeid tests/test_api_functional.py::test_api_constrained_random_history，@pytest.mark.random，请求/申报
      seed 829034 与 conftest 原生 argv 接线一致；只覆盖该固定种子的 32 拍合法随机历史，不宣称随机空间穷举。残余与冲突披露：M-INIT/C-INIT、I-UNWRITTEN-QUERY 保持 open/deferred；X-*
      保持 out-of-domain；M-WRITE 等 7 条 inferred 在 derive 模式无设计 owner 独立确认文档，不宣称整体硬件通过；ut_project/docs/README.md 与 delivery-summary.json
      是旧生成物（引用 results/20261225T144259Z-41357686，显示 functional coverage 未采集/line review missing），与当前全量结论不一致，保留两侧证据，未改生成统计或 manifest，留待阶段
      20 UTProject(action="summary") 刷新。
    next_action: 保持当前签名全量 evidence；阶段 20 用 UTProject(action="summary") 从当前有效全量刷新 README/delivery-summary 并核对失败清单；设计 owner 需提供
      M-WRITE/M-TIMING/M-HOLD/M-MATCH/M-PORTS/M-BYTES/M-REUSE 独立确认与 M-INIT 初值/屏蔽语义后另立补测；在取得独立依据及关闭必验缺口前不宣称硬件通过。
```
