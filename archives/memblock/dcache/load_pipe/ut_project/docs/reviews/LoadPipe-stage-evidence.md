
# LoadPipe 分阶段复核证据

## 来源与范围

本文件记录当前签名全量与分阶段复核。当前阶段为静态候选动态验证，复核依据为
`ut_project/docs/spec/design/LoadPipe.md` 的 requirements/checkpoints、
`ut_project/docs/spec/verification/LoadPipe.md` 的 active/deferred 场景与
`ut_project/docs/reviews/LoadPipe-static-review.md`；未确认要求与 OBS-001..013 缺口
保持 open/gap，不因工作流结束变成 PASS。

```yaml
kind: stage_evidence
dut: LoadPipe
reviews:
  refine_tests:
    run: results/20261225T115516Z-db93080f
    source: ut_project/docs/spec/verification/LoadPipe.md
    observation: >-
      复核当前签名全量 results/20261225T115516Z-db93080f（full_selection=true，25/25 PASS，
      functional coverage 3/3 组 100%）。逐 active 场景回查合法输入、真实观察/比较位置与完成义务：
      LP-SC-PIPE-SINGLE 与 LP-SC-PIPE-STREAM 通过真实 S0/S1/S2/S3 对齐快照比较 tag/meta idx、way_en、
      bankMask、data/miss 与 mtrack，并新增 one-cycle-gap 合法流水，所有接受 UID 在 env.finish 结清；
      LP-SC-ADDR-MAP/LP-SC-ADDR-BOUNDARY 用独立地址/哈希模型比较 idx、addr/addr_dup 与 miss 字段，
      vaddrSet 来源差异仍按 OBS/gap 保留；LP-SC-HIT-WAY/LP-SC-HIT-MISS 对 4 way one-hot、coh_state=0、
      resp.miss/data 与 mtrack way 逐字段比较，walking-one 分类修正后数据形态覆盖完整，ECC/权限缺口仍保留；
      LP-SC-MISS-NORMAL/LP-SC-MISS-BLOCK 对全部导出 miss 字段、handled/mshr_id/mq_nack 比较并补齐
      ready/block/mshr 8 类组合，缺失 replay/pc 字段保持 gap；LP-SC-KILL-S1 对三类 kill 后 S2 无
      response/miss/mtrack/spec query 与相邻新请求结清比较，同拍 bank read 副作用保持 OBS-007 gap；
      LP-SC-CONFLICT 在有效 S2 窗口比较 00/01/10/11 同拍直通并记录无请求拍观察；LP-SC-MASK-NORMAL/
      LP-SC-MASK-LOAD128/LP-SC-MASK-PREFETCH 用独立位级 mask 模型比较 4x4 mask×offset 交叉、load128
      连续 8 bank/低 4 位清零及 instrtype=3 排除与对照；LP-SC-SPEC-QUERY 比较 query 条件、
      mshr_full/kill 抑制、无 grant miss 与 hit+grant/specmiss 对照，isSpecMiss/id 独立判定，
      grow/非 spec grant_bits 缺口保持 OBS-011；deferred LP-SC-KILL-S2 与 LP-SC-RESET 保持无测试入口，
      未作为 PASS。所有 active 场景均有合法前态、真实 native DUT 执行、独立 expected、实际字段比较与
      逐 UID 完成义务；未证明范围为 OBS-001..013 与 deferred 场景。
    next_action: 保留 OBS-001..013 与 deferred LP-SC-KILL-S2/LP-SC-RESET 的开放状态并等待设计/接口负责人确认；后续原生覆盖/最终复核按当前签名全量 results/20261225T115516Z-db93080f 重新核对。
  static_validation:
    run: results/20261225T115516Z-db93080f
    source: ut_project/docs/reviews/LoadPipe-static-review.md
    observation: >-
      复核 10 个静态候选的合法可达性、独立要求与当前签名全量证据（full_selection=true，25/25 PASS）：
      S-VADDRSET-SOURCE 以 L217 低 6 位恒等反证并引用 LP-SC-ADDR-MAP/ADDR-BOUNDARY 独立模型比较，
      判为 ruled-out；S-SPEC-GRANT-ALIGN 的 spurious grant 违反 LP-REQ-008 合法输入前提，承接
      MissTrack/MissQueue 生产者合同（OBS-011），判为 out-of-domain，合法 query/grant 对齐由
      LP-SC-SPEC-QUERY 覆盖并 PASS；S-S1KILL-BANKREAD 由 LP-SC-KILL-S1 合法驱动但 checker 显式跳过
      bank_read_valid（OBS-007）且全量无原生波形，保持 unconfirmed；S-CONFLICT-UNGATED 由
      LP-SC-CONFLICT 动态确认未门控直通（OBS-012），S-MISS-ID-GRANT 由 MISS-NORMAL/MISS-BLOCK/
      SPEC-QUERY 动态确认 id 取 grant_bits（OBS-011），S-REQ-READY-CROP 由 LP-SC-PIPE-STREAM 覆盖
      tag_read_ready 门控但缺 meta/s1 端口，均保持 unconfirmed 并写清缺失合同；S-PERM-MISS、
      S-S2KILL-MISS、S-DATAEVICT-KILL、S-RESET-PAYLOAD 的触发条件分别属于未确认 cmd/coh 权限表、
      s2_kill 取消合同、delayed ECC 合法域、复位合同，模型/checker 主动拒绝或未驱动，均保持
      unconfirmed 并写明下一实验。全量未采集到原生波形（cases.json waveform_errors），未声称任何
      rtl 根因，本阶段未新增仿真或修改测试/模型。
    next_action: >-
      取得 owner 对权限/coh 编码、s2_kill valid/cancel 与副作用、s1_kill 同拍 bank 读、生成端口裁剪、
      delayed ECC 合法域、复位合同、无 S2 拍输出默认值和非 spec grant_bits 默认值的确认后，按静态审阅
      各候选下一实验安排最小合法定向对照并补齐波形证据。
  random:
    source: ut_project/docs/spec/verification/LoadPipe.md
    observation: 逐场景对照验证规格判断随机是否增加输入、历史或组合空间：对 50-bit 地址/哈希组合（LP-SC-ADDR-MAP、LP-SC-ADDR-BOUNDARY）、128-bit bank 数据与 way/coh 选择（LP-SC-HIT-WAY、LP-SC-HIT-MISS）、16-bit
      mask×偏移类（LP-SC-MASK-NORMAL）、miss 字段/地址空间（LP-SC-MISS-NORMAL）及 ready/gap 流水历史（LP-SC-PIPE-STREAM）采用有界约束随机；其余场景为固定最小事务、有限布尔/小域枚举或
      deferred open 合同，随机不增加输入/历史/组合空间。当前签名全量 results/20261225T121749Z-becb17e8（full_selection=true，32/32 PASS）包含 7 个 @pytest.mark.random
      真实 DUT 节点，declared_native_seed 与请求 seed 39705 一致；原生构造器无 int seed 重载，seed 用于可复现的 Python 激励生成且未声称原生 seed 生效。
    next_action: 保留已测试随机节点与独立 expected/逐 UID 结清；后续原生覆盖/复核按当前签名全量 results/20261225T121749Z-becb17e8 对账；deferred/未确认场景继续等待独立合同。
    strategies:
    - scenario: LP-SC-PIPE-SINGLE
      status: not-applicable
      reason: 单笔固定最小合法事务的场景目标是 S0→S1→S2→S3 对齐与结清，输入/历史空间由定向固定样本覆盖；随机不增加独立输入或组合空间。
    - scenario: LP-SC-PIPE-STREAM
      status: tested
      nodeid: tests/test_random.py::test_random_pipe_stream_ready_gap_history
    - scenario: LP-SC-ADDR-MAP
      status: tested
      nodeid: tests/test_random.py::test_random_addr_map_independent_model
    - scenario: LP-SC-ADDR-BOUNDARY
      status: tested
      nodeid: tests/test_random.py::test_random_addr_boundary_hash_combinations
    - scenario: LP-SC-HIT-WAY
      status: tested
      nodeid: tests/test_random.py::test_random_hit_way_data_patterns
    - scenario: LP-SC-HIT-MISS
      status: tested
      nodeid: tests/test_random.py::test_random_hit_miss_nonmatching_tags
    - scenario: LP-SC-MISS-NORMAL
      status: tested
      nodeid: tests/test_random.py::test_random_miss_normal_fields
    - scenario: LP-SC-MISS-BLOCK
      status: not-applicable
      reason: ready/wbq_block/handled/mshr_full 为有限布尔控制域，规格明确采用定向成对控制且不合并样本；定向用例已覆盖关键组合，随机不增加合法类别或独立判据。
    - scenario: LP-SC-KILL-S1
      status: not-applicable
      reason: 取消形态仅为 hit/miss/specmiss 三类有限等价类，规格要求三类定向 kill 及紧邻新请求；随机不增加取消类别或完成义务。
    - scenario: LP-SC-CONFLICT
      status: not-applicable
      reason: 两个冲突输入共 2 bit、4 种组合已在有效 S2 窗口全部枚举并带无请求拍观察；随机不增加输入或组合空间。
    - scenario: LP-SC-MASK-NORMAL
      status: tested
      nodeid: tests/test_random.py::test_random_mask_normal_pair_or_shift
    - scenario: LP-SC-MASK-LOAD128
      status: not-applicable
      reason: 合法 16B 对齐下仅 4 个 vaddr[5:4] 偏移类，load128 mask/低 4 位清零规则确定；定向用例已逐类并带普通 load 对照，随机不增加合法等价类。
    - scenario: LP-SC-MASK-PREFETCH
      status: not-applicable
      reason: 场景仅区分 instrtype=3 与合法非 3 的成对谓词控制，单比特域已穷举；完整 prefetch 旁路属 OBS-013 out-of-domain。
    - scenario: LP-SC-SPEC-QUERY
      status: not-applicable
      reason: speculative 为少量单比特控制（specmiss/mshr_full/s1_kill/grant），规格要求关键交叉与无 query 对照定向覆盖；grow 与非 spec grant_bits 缺独立依据保持
        gap，随机不能补造 expected。
    - scenario: LP-SC-KILL-S2
      status: not-applicable
      reason: 场景 deferred：LP-REQ-010/OBS-008 的 s2_kill valid/cancel 表示与副作用无独立合同，无合法 expected 与测试入口，随机不适用。
    - scenario: LP-SC-RESET
      status: not-applicable
      reason: 场景 deferred：LP-REQ-009/OBS-009 复位合同 open，无独立 expected 与测试入口，随机不适用。
  line_coverage:
    run: results/20261225T121749Z-becb17e8
    source: ut_project/docs/spec/verification/LoadPipe.md#范围、依据与责任边界
    observation: 已核对当前签名全量 results/20261225T121749Z-becb17e8：line 131/133（仅 LoadPipe_top.sv 313-314 两物理行零命中），branch 10/10，toggle
      3947/3947 已采集。零命中点是 Toffee/Verilator 生成顶层中的 DPI-C $finish 导出辅助函数（harness-only，不属于 LoadPipe 功能 RTL，正常事务执行不调用），按责任边界属非 DUT
      逻辑、退出服务代码，非功能验证缺口。
    next_action: 保留该 justified 处置并核对覆盖阈值；若后续生成顶层或 DUT 源码/构建变化导致零点变化，再按新全量重新审阅。
    uncovered:
    - metric: line
      build: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006
      source: /home/piyan/XS/workspace/output/task-000005/workspace/ut_project/dut/LoadPipe/LoadPipe_top.sv
      line: 313
      status: justified
      reason: LoadPipe_top.sv 是工程脚手架生成的测试顶层/DPI 桥接文件而非 LoadPipe 功能 RTL（登记 RTL 源为 LoadPipe/LoadPipe.sv 与 DCacheEccDetect_160.sv）；313-314
        行是 harness 终止函数 finish_PbkxQeGYrTA 的定义与 $finish 调用，仅在测试结束时由原生宿主调用，正常事务运行不执行且执行它会终止仿真，验证规格的范围与责任边界明确本层只验证 LoadPipe 主数据通路，故这两行不构成必验功能覆盖缺口。
    - metric: line
      build: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006
      source: /home/piyan/XS/workspace/output/task-000005/workspace/ut_project/dut/LoadPipe/LoadPipe_top.sv
      line: 314
      status: justified
      reason: LoadPipe_top.sv 是工程脚手架生成的测试顶层/DPI 桥接文件而非 LoadPipe 功能 RTL（登记 RTL 源为 LoadPipe/LoadPipe.sv 与 DCacheEccDetect_160.sv）；313-314
        行是 harness 终止函数 finish_PbkxQeGYrTA 的定义与 $finish 调用，仅在测试结束时由原生宿主调用，正常事务运行不执行且执行它会终止仿真，验证规格的范围与责任边界明确本层只验证 LoadPipe 主数据通路，故这两行不构成必验功能覆盖缺口。
  review:
    run: results/20261225T121749Z-becb17e8
    source: ut_project/docs/spec/verification/LoadPipe.md#范围、依据与责任边界
    observation: 复核当前签名全量 results/20261225T121749Z-becb17e8（full_selection=true，32/32 PASS：functional 21、selftest 11；无失败、无未分类项、无
      issue）：14 个 active 场景均有真实 native DUT 节点并通过，LP-SC-KILL-S2/LP-SC-RESET 为 deferred 无节点。功能覆盖 3/3 组 100%（load_pipe.transaction
      174、miss 174、conflict 566 样本，collection_complete=true）；原生覆盖 line 131/133 原始 98.50%、有效 100%（2 个 justified 为生成顶层 LoadPipe_top.sv
      313-314 harness $finish），branch 10/10=100%，toggle 3947/3947=100%，review_state=complete 且 unreviewed_total=0。核对前序 refine_tests/static_validation
      引用的 results/20261225T115516Z-db93080f：RTL 与 native build_id a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006
      及 LoadPipe.sv hash 979bba009d51c2e0a13036416a28214827b2520d926145f9ccb7720ac9a9806c 完全一致，差异仅为新增 tests/test_random.py、tests/test_probe_seed_plugin.py
      与 conftest.py/pytest.ini 更新；当前全量已包含原 25 个用例且 32/32 PASS，故前序结论仍对应同一 RTL 构建，未重复仿真。按 closure-and-residuals 区分：reached=上述
      active 场景与随机节点实际执行；checked=独立模型逐字段比较与逐 UID 结清（selftest 11 含负对照）；独立 oracle=本任务 document_mode=derive、documents={}，LP-REQ-001..008
      均为 inferred、LP-REQ-009/010 为 open，无 confirmed 独立依据；未证明=OBS-001..013、deferred 场景、10 个静态候选（8 unconfirmed/1 out-of-domain/1
      ruled-out）及无原生波形（cases.json waveform_errors）。自动 summary 结论为 INCOMPLETE（unconfirmed_requirements 10 项与 scope_exclusions），与真实缺口一致，无冲突；保留原判，不宣称硬件验收通过。
    next_action: 保持 OBS-001..013、deferred LP-SC-KILL-S2/LP-SC-RESET 与静态 unconfirmed 候选的 open/gap 状态，等待设计/接口负责人提供独立合同（响应握手/S1
      反压、缺失导出字段、bank ready 合同、s1/s2 kill 副作用、复位合同、tag ECC 编码、spec candidate/grow/grant_bits 默认值等）后按静态审阅各候选下一实验补充最小合法定向对照并重跑；在此之前交付报告维持
      INCOMPLETE，不把当前全量当作硬件通过。
```
