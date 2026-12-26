
# DuplicatedTagArray stage_evidence

```yaml
kind: stage_evidence
dut: "DuplicatedTagArray"
reviews:
  line_coverage:
    run: results/20261225T122508Z-e7366ff3
    source: ut_project/dut/DuplicatedTagArray/DuplicatedTagArray_top.sv
    observation: 已核对新全量 results/20261225T122508Z-e7366ff3 的 60/60 PASS 与原生覆盖 66/68 行、24/24 分支、8749/8749 翻转；仅有的 2 个行零点仍为生成测试顶层
      217 行 DPI finish 胶水，与旧全量相同，未因新增 7 个随机用例或 conftest 种子接线修复而变化。
    next_action: 保留生成测试顶层 DPI finish 胶水非设计范围的 justified 依据；若生成 wrapper 结构或覆盖工具变化再复核。
    uncovered:
    - metric: line
      build: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
      source: /home/piyan/XS/workspace/output/task-000001/workspace/ut_project/dut/DuplicatedTagArray/DuplicatedTagArray_top.sv
      line: 217
      status: justified
      reason: 第 217-218 行是 BuildToffeeDUT 生成的测试顶层中 export DPI-C function finish_PfBDHPldJFK 的函数体（$finish），仅用于仿真结束胶水，不属于受验
        DuplicatedTagArray RTL 功能或接口合同；当前 pytest 测试运行不调用该导出函数，零计数不表示 DUT 功能缺口。
    - metric: line
      build: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
      source: /home/piyan/XS/workspace/output/task-000001/workspace/ut_project/dut/DuplicatedTagArray/DuplicatedTagArray_top.sv
      line: 218
      status: justified
      reason: 第 217-218 行是 BuildToffeeDUT 生成的测试顶层中 export DPI-C function finish_PfBDHPldJFK 的函数体（$finish），仅用于仿真结束胶水，不属于受验
        DuplicatedTagArray RTL 功能或接口合同；当前 pytest 测试运行不调用该导出函数，零计数不表示 DUT 功能缺口。
  refine_tests:
    run: results/20261225T122508Z-e7366ff3
    source: ut_project/docs/spec/verification/DuplicatedTagArray.md#场景与独立-oracle-明细
    observation: 对当前签名全量 results/20261225T122508Z-e7366ff3（60/60 PASS，0 FAIL，0 UNCERTAIN，seed 751332，build 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7）逐场景复核：verification
      的 41 个 active 场景与 tests/test_api_functional.py 的 41 个 @pytest.mark.scenario 用例一一对应（missing=0/extra=0/duplicate=0），逐例均有合法
      env 事务激励、独立 expected（model.encode_tag 线性公式或显式写历史）、checker 实际比较与 env.finish 完成义务；另有 7 个 @pytest.mark.random 真实 DUT 用例覆盖大空间场景（见
      random 条目），7 个 deferred 与 2 个 out-of-domain 场景保持未执行。当前 manifest functional_groups=5，功能覆盖 JSON 中 dta.reset/dta.read/dta.write/dta.conflict/dta.mbist
      五组及 port_way_cross/array_operation_cross 均 covered=true、coverage=100%；open/deferred 表征点 inflight_kind、read_latency、conflict_kind
      保留 bin 但 weight=0，不计入达标分母（依据 DTA-RESET-INFLIGHT、OBS-MBIST-CONCURRENT、DTA-FP-008 2 vs 3 拍冲突，均在设计/验证规格中明确未确认）。仍未验证项：C-RESET-INFLIGHT、S-MUTEX-PORT0-2-READY、S-MUTEX-RESP-VALID、S-ECC-ORACLE-CONFIRM、S-MBIST-CONCURRENT、S-MBIST-ADDR-PATH/READ-LATENCY/VIS-CROSSPORT
      的合同确认，以及 out-of-domain 的 S-MBIST-ILLEGAL-ARRAY/DFT-CTRL 不纳入功能通过；全部 requirements 仍为 inferred/open（derive 模式无 confirmed 启动输入）。
    next_action: 保留 41 个 active 场景的真实比较与完成义务；open/deferred 项待 design owner 提供独立签核规格/合同后更新 requirement 与 coverage 点并复验受影响场景，若测试或覆盖定义变更则重新运行一次全量。
  random:
    run: results/20261225T122508Z-e7366ff3
    source: ut_project/docs/spec/verification/DuplicatedTagArray.md#场景与独立-oracle-明细
    observation: 逐场景判断 verification 规格 50 个场景（41 active、7 deferred、2 out-of-domain）：7 个具大输入/历史/组合空间的场景映射到 tests/test_random_functional.py
      的 @pytest.mark.random 真实 DUT 节点，在新全量 results/20261225T122508Z-e7366ff3 中全部 PASS 且 declared_native_seed=751332 与请求 seed
      一致；其余 43 个场景因有限可穷举、deferred 合同开放、观察缺口或 out-of-domain 记录 not-applicable 与理由。随机 expected 来自独立 model.encode_tag 或显式写历史影子表，未替代定向组合或独立
      oracle。修复 conftest 种子接线：原 _requested_seed 未读取 RunToffee 的 --toffee-ut-seed 选项导致种子回退 1；现读取该选项并以 record_property('toffee_ut_seed',
      seed) 声明原生种子。新全量 60/60 PASS（原 53 + 新 7），功能覆盖 100%，原生覆盖 66/68 行中仅 2 个已 justified 的测试顶层胶水零点、branch/toggle 100%。
    next_action: 保留 7 个随机节点、独立 expected 与种子接线；若随机场景、输入或 seed 变化则重跑受影响节点并更新全量；deferred/open 合同残余与 out-of-domain 项保持未证明，待 design
      owner 提供独立规格后另开阶段处理。
    strategies:
    - scenario: S-CLK-RST-ASYNC
      status: not-applicable
      reason: 单一异步复位断言行为与端口清单检查，无输入/历史/组合空间；定向用例已覆盖。
    - scenario: S-CLK-RST-READY-MASK
      status: not-applicable
      reason: reset/扫描/空闲/写拍四类相位为有限枚举，ready=~io_write_valid 已逐相位定向核对。
    - scenario: S-RST-SWEEP-ALL-ZERO
      status: not-applicable
      reason: 256 set × 4 way 已定向穷举，随机抽样只减少覆盖，不增加输入空间。
    - scenario: S-RST-SCAN-BLOCK-READ
      status: not-applicable
      reason: 扫描期读阻塞是固定相位谓词，扫描期间各 set 等价，定向覆盖已给出 ready=0 与未接受判定。
    - scenario: S-RST-SCAN-WRITE-IGNORED
      status: not-applicable
      reason: 扫描期写被忽略且扫描后写生效是单点谓词，tag/idx 差异被扫描清零抹平，随机不增加可观察行为。
    - scenario: S-RST-HOLD-RESCAN
      status: not-applicable
      reason: reset 保持多拍与重扫 256 拍为固定时序历史，有限拍数组合已由定向用例核对。
    - scenario: S-RST-INFLIGHT-READ
      status: not-applicable
      reason: deferred：DTA-RESET-INFLIGHT open，缺在途读取消/终态独立合同；随机不能替代独立判据或生成未确认预期。
    - scenario: S-RST-INFLIGHT-WRITE
      status: not-applicable
      reason: deferred：DTA-RESET-INFLIGHT open，写提交/取消边界与复位生效沿未确认；随机无法决定期望结果。
    - scenario: S-RST-INFLIGHT-MBIST
      status: not-applicable
      reason: deferred：DTA-RESET-INFLIGHT open，MBIST 在途复位取消语义未确认；随机不能替代独立判据。
    - scenario: S-READ-4PORT-SAME
      status: not-applicable
      reason: 4 端口同 set 读为固定端口组合的副本一致性，结果域有限；定向已覆盖，跨 set 随机组合由 S-READ-4PORT-DIFFSET 随机节点承担。
    - scenario: S-READ-4PORT-DIFFSET
      status: tested
      nodeid: tests/test_random_functional.py::test_random_4port_different_sets
    - scenario: S-READ-NO-SIDE-EFFECT
      status: not-applicable
      reason: 读无副作用是单一不变性质，重复读定向已覆盖；随机读写历史与读后影子表核对由 S-WAR-CONSECUTIVE-PARTIAL 随机节点承担。
    - scenario: S-SET-BOUNDARY
      status: not-applicable
      reason: 边界 set 0/1/127/128/254/255 为固定枚举，已定向逐一边界与对照读。
    - scenario: S-SET-ISOLATION
      status: not-applicable
      reason: 写某 set 不污染其他 set 为有限对照组合，定向已覆盖邻接与远端 set。
    - scenario: S-SET-UNIQUE-256
      status: not-applicable
      reason: 256 个 set 已定向穷举唯一写入与全遍历读，随机不增加地址空间覆盖。
    - scenario: S-WAY-MASK-SINGLE
      status: not-applicable
      reason: 4 个单 way 掩码为有限枚举已定向穷举，随机不增加掩码空间。
    - scenario: S-WAY-MASK-DOUBLE
      status: not-applicable
      reason: 6 个双 way 掩码为有限枚举已定向穷举，随机不增加掩码空间。
    - scenario: S-WAY-MASK-TRIPLE
      status: not-applicable
      reason: 4 个三 way 掩码为有限枚举已定向穷举，随机不增加掩码空间。
    - scenario: S-WAY-MASK-ALL
      status: not-applicable
      reason: 全掩码 1111 为单点边界，定向已覆盖 4 way 更新。
    - scenario: S-WAY-MASK-ZERO
      status: not-applicable
      reason: 零掩码占端口且不改变存储是单点边界，定向已覆盖 ready=0、读未接受与存储保持。
    - scenario: S-WAR-4PORT-VIS
      status: not-applicable
      reason: 写后 4 端口可见为有限端口组合，定向已覆盖全掩码与部分掩码可见性。
    - scenario: S-WAR-CONSECUTIVE-PARTIAL
      status: tested
      nodeid: tests/test_random_functional.py::test_random_partial_write_history
    - scenario: S-WAR-OVERWRITE-SAME-WAY
      status: not-applicable
      reason: 同 way 连续覆盖最后写者胜为有限顺序语义，定向已覆盖。
    - scenario: S-WAR-WRITE-READ-TURNAROUND
      status: not-applicable
      reason: 写拍后紧邻读拍为固定拍序，定向已覆盖 ready、接受与下一拍响应。
    - scenario: S-MUTEX-READ-ONLY
      status: not-applicable
      reason: 单拍/背靠背读接受与下一拍响应为固定时序，定向已覆盖。
    - scenario: S-MUTEX-WRITE-ONLY
      status: not-applicable
      reason: 写拍 ready=0 与写后恢复为单点时序，定向已覆盖。
    - scenario: S-MUTEX-SAME-CYCLE-RW
      status: not-applicable
      reason: 同拍读写竞争为有限同 set/不同 set 两种关系，定向已分别覆盖。
    - scenario: S-MUTEX-WRITE-HOLD-LEVEL
      status: not-applicable
      reason: write_valid 保持电平为固定多拍时序，定向已覆盖持续 ready=0 与撤销后恢复。
    - scenario: S-MUTEX-ZERO-MASK-BLOCK
      status: not-applicable
      reason: 零掩码写阻塞读为单点组合，定向已覆盖 ready=0、读未接受与存储不变。
    - scenario: S-MUTEX-SCAN-BLOCK
      status: not-applicable
      reason: 扫描期阻塞读与扫描后接受为固定相位，定向已覆盖。
    - scenario: S-MUTEX-PORT0-2-READY
      status: not-applicable
      reason: deferred/gap：端口 0..2 ready 未导出，缺直接观察对象；随机不能观察或替代缺失端口。
    - scenario: S-MUTEX-RESP-VALID
      status: not-applicable
      reason: deferred/gap：响应无 valid 导出，未接受拍无合同语义；随机不增加可观察结果域。
    - scenario: S-ECC-ZERO-TAG
      status: not-applicable
      reason: tag=0 码字全零为单点边界，定向已覆盖全掩码与部分掩码。
    - scenario: S-ECC-SINGLE-BIT
      status: not-applicable
      reason: 36 个单 bit tag 已定向穷举，随机单 bit 不增加已覆盖输入空间。
    - scenario: S-ECC-MULTI-BIT
      status: tested
      nodeid: tests/test_random_functional.py::test_random_ecc_multi_bit_tags
    - scenario: S-ECC-LINEARITY
      status: tested
      nodeid: tests/test_random_functional.py::test_random_ecc_linearity_pairs
    - scenario: S-ECC-LOCATION-INVARIANT
      status: not-applicable
      reason: 位置不变性已由定向 set/way/端口交叉核对，编码性质与位置无关；随机位置不增加结果域。
    - scenario: S-ECC-ORACLE-CONFIRM
      status: not-applicable
      reason: deferred/gap：OBS-ECC-FORMULA 缺独立 SECDED 规格；随机不能替代独立 oracle 或确认绝对编码公式。
    - scenario: S-MBIST-ACK-TIMING
      status: not-applicable
      reason: 8 个合法 array ID 已定向穷举 ack 单拍时序。
    - scenario: S-MBIST-WRITE-READ-RAW
      status: tested
      nodeid: tests/test_random_functional.py::test_random_mbist_raw_row_write_read
    - scenario: S-MBIST-BE-MASK
      status: tested
      nodeid: tests/test_random_functional.py::test_random_mbist_be_mask_sequences
    - scenario: S-MBIST-UNSELECTED-BANK
      status: not-applicable
      reason: 选中/未选中 bank 隔离为有限 8 bank 选择，定向已覆盖选择性写后 4 端口对照，全 bank 由 raw/outdata 用例覆盖。
    - scenario: S-MBIST-ALL-BROADCAST
      status: not-applicable
      reason: all=0/1 为有限控制位枚举，定向已覆盖广播写、outdata 选择与 all=0 对照。
    - scenario: S-MBIST-OUTDATA-SELECT
      status: tested
      nodeid: tests/test_random_functional.py::test_random_mbist_outdata_selection
    - scenario: S-MBIST-ADDR-PATH
      status: not-applicable
      reason: characterization：OBS-MBIST-ADDR open，地址路径由固定可区分探针刻画，随机地址不能给出独立期望。
    - scenario: S-MBIST-READ-LATENCY
      status: not-applicable
      reason: characterization：DTA-FP-008 2 拍 vs 3 拍冲突待 owner 确认，延迟由固定时序观测，随机不能决定期望拍数。
    - scenario: S-MBIST-VIS-CROSSPORT
      status: not-applicable
      reason: characterization：OBS-MBIST-VIS open，单 bank 写跨端口可见性为确定性映射，随机不能替代缺失合同。
    - scenario: S-MBIST-CONCURRENT
      status: not-applicable
      reason: deferred：OBS-MBIST-CONCURRENT open，并发规则未定义且合法域暂按互斥组织；随机并发属未确认域，不生成。
    - scenario: S-MBIST-ILLEGAL-ARRAY
      status: not-applicable
      reason: out-of-domain：非法 array 不属合法功能输入域，随机不得制造非法激励。
    - scenario: S-MBIST-DFT-CTRL
      status: not-applicable
      reason: out-of-domain：功能模式 sigFromSrams_bore_*=0，非零 DFT 控制属 DFT 范围外残余，随机不得驱动非零制造覆盖。
  review:
    run: results/20261225T122508Z-e7366ff3
    source: ut_project/docs/spec/verification/DuplicatedTagArray.md#场景与独立-oracle-明细
    observation: 综合复核当前签名全量 results/20261225T122508Z-e7366ff3（full_selection=true，seed 751332，build 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7）：60/60
      PASS（48 functional + 12 selftest），0 FAIL，0 UNCERTAIN，coverage_complete=true，functional_groups=5。重查功能覆盖达标 Functional coverage
      target met=true；原生覆盖 line 66/68（raw 97.06%，effective 100%，2 个 justified 为生成测试顶层 DPI finish 胶水行 217-218）、branch 24/24（100%）、toggle
      8749/8749（100%），line/branch/toggle 阈值均 met，review state=complete、uncovered_total=0。对账 verification 的 41 个 active 场景均由
      tests/test_api_functional.py 的 41 个 @pytest.mark.scenario 用例执行，其中 7 个大空间场景另有 tests/test_random_functional.py 的 @pytest.mark.random
      真实 DUT 节点，全部 PASS 且 declared_native_seed=751332；7 个 deferred 与 2 个 out-of-domain 场景保持未执行/不纳入功能通过。静态候选 14 项与 docs/reviews/DuplicatedTagArray-static-review.md
      一致（1 ruled-out、1 out-of-domain、12 unconfirmed），无 rtl 确认失败。audit groups/checkpoints/refine/random/line_coverage/comprehensive
      均通过。残余：10 条 requirements 全为 inferred/open（derive 模式无独立 confirmed 输入），scope_exclusions 含 deferred/out-of-domain 场景与静态候选，故交付状态仍为
      INCOMPLETE，不宣称硬件验收通过。
    next_action: 保留当前全量与独立比较证据；请设计 owner 提供独立签核规格（复位在途/扫描边界、MBIST 地址路径/读延迟/跨端口可见性/并发、ECC SECDED 公式、端口 0..2 ready/响应 valid/读
      way_en 裁剪合同）并确认 10 条 requirements 后，更新 requirement/coverage 并复验受影响场景；未确认前保持 INCOMPLETE 与残余披露。
```
