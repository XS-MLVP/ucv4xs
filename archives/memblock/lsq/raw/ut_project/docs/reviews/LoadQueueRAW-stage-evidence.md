
# LoadQueueRAW 分阶段复核证据

## 来源与范围

本阶段复核 LoadQueueRAW 在真实原生 DUT 上的 32 个 active 场景、独立输入历史 oracle、比较与完成义务，以及正式功能覆盖采样路径。阶段 18 完成原生覆盖补缺与复盘后，当前签名全量为 `results/20261226T013036Z-c7621bd9`（62 PASS / 0 FAIL / 0 UNCERTAIN / 0 ERROR，完整选择；包含 `test_coverage_closure.py` 新增的 7 个真实 DUT 覆盖收尾节点）；`refine_tests` 与 `random` 条目中的运行编号保留为各自阶段的历史证据，原生行/分支/翻转零点处置见 `reviews.line_coverage`。

正式覆盖组由 `ut_project/coverage.py` 定义，采样统一接入 `ut_project/env/checker.py` 的唯一消费路径：仅在独立 Scoreboard 比较通过后，基于已捕获快照和独立输入历史账本分类并调用 `sample_*`。`AUX-COVERAGE-SELFCHECK` 保持 `capture=False`，不进入正式功能覆盖报告。

本阶段修正了两个与实测/规格记录不一致的覆盖 bin 语义（未删除 bin、未降低 goal 或缩小交叉）：

- `pipeline_case.same_cycle_alloc_visible`：原名称 `same_cycle_alloc_invisible` 与 S-PIPE-PHASE 实测候选（同拍新分配对该 store 结果可见）相反；改名并更新描述，仍由同拍分配对照覆盖。
- `redirect_case.output_window_not_filtered`：原名称 `output_window_cancelled` 与验证规格记录的观察限制（输出窗口延迟 redirect 未过滤在途响应，独立合同 open）相反；改名并在 S-REDIRECT-WINDOW 增加延迟 3 的合法输出窗口 redirect 观察对照，按实测候选核对响应仍输出原 load 身份，同时保留原取消断言。

为覆盖 `C-ADDRESS × C-MASK` 的 `(no_match, disjoint)` 冲突项，在 S-ADDR-MISMATCH 基础 API 用例中增加地址不匹配且 mask 不相交的合法负探针对照；验证规格同步记录。

```yaml
kind: stage_evidence
dut: LoadQueueRAW
reviews:
  refine_tests:
    run: results/20261225T184628Z-46be83d8
    source: ut_project/docs/spec/verification/LoadQueueRAW.md
    observation: >-
      当前全量 51 个节点全部 PASS（非 selftest 功能用例 32 个 active 场景：S-ALLOC-BASIC/S-ROLLBACK-NONE/S-ADDR-MISMATCH/S-MASK-DISJOINT/S-DATA-INVALID
      由 tests/test_api_functional.py 执行，其余 27 个 active 场景由 tests/test_scenario_templates.py 执行；selftest/环境与覆盖定义检查同时通过）。
      逐场景复核确认：合法激励均由环境事务 API 驱动并经捕获沿核验，expected 仅由 expectations.py 从输入 query/store 历史与候选规则推导，每个有效 rollback/mdpTrain 经 EnvChecker 的 Scoreboard 逐字段比较并由 finish_check 结清义务，负探针窗口逐拍比较；无 assert False 占位或放宽断言。
      正式功能覆盖报告 functional-coverage.json 顶层 coverage=100.0、covered=true，六组 G-ALLOC/G-CONFLICT/G-ORDER/G-PIPELINE/G-OUTPUT/G-RESET 均 goal_met=true（各 100%），交叉 addr_mask_term 四组合全部命中；采样均发生在独立比较之后，AUX 自检组未混入正式报告。
      仍未验证项：独立权威需求/producer 合同缺失，全部要求保持 inferred/open；RAW-RESET 生效沿/保持/暖机与在途终态、OBS-ROLLBACK-EXTRA/OBS-MDPTRAIN-ID 未导出字段、RAW-PIPELINE 精确相位与同拍可见性、输出窗口 redirect 过滤合同、S-REVOKE-HISTORY 的 1 拍旧快照盲区仍按验证规格保留为 open/gap，不因本轮覆盖达标转为 confirmed 或硬件通过。
    next_action: >-
      保留当前签名全量作为 refine_tests 证据；后续阶段继续按 open/gap 清单核对静态候选与原生覆盖，取得独立合同后再补 confirmed 判据，不把本轮功能覆盖 100% 表述为硬件全部通过。
  random:
    run: results/20261226T011409Z-0cf746c1
    source: ut_project/docs/spec/verification/LoadQueueRAW.md#3-场景独立-oracle-与完成义务
    observation: 逐场景复核 34 个已声明场景（32 active、S-REVOKE-ILLEGAL out-of-domain、S-RESET-INFLIGHT deferred）：16 个场景的输入/历史/组合空间显著大于定向边界，新增
      2 个 @pytest.mark.random 真实 DUT 节点（test_random_address_mask_age_store_selection 覆盖地址/mask/age/former 选择与双端口，test_random_packing_and_continuous_store_pipeline
      覆盖随机稀疏三 lane 压紧与随机连续/tlbMiss/双端口 store 流水），其余 18 个场景按可穷举、有限边界、不变量或 open/deferred 合同给出 not-applicable 理由，不为覆盖强造随机。conftest
      的 native_seed 与 native_dut 共用 toffee_ut_seed，native_dut 将 +verilator+seed+{seed} 传入构造函数并登记 user_property；定向运行 requests
      seed=384624，两随机节点 cases.json declared_native_seed=384624 且 roles=[random]，均 PASS。期望值仅来自输入历史与 expectations.select_oldest_violation，不读取
      DUT 输出或内部状态。
    next_action: 保留 results/20261226T011409Z-0cf746c1 作为随机节点定向回执；后续发布全量后核对两随机节点与声明 seed。open/gap（复位合同、redirect 输出窗口、revoke 旧快照、pipeline
      相位）不因随机 PASS 变为 confirmed 或硬件通过。
    strategies:
    - scenario: S-ALLOC-BASIC
      status: not-applicable
      reason: 单 lane 合法 query+store 最小事务只有一个准入/身份投影路径；合法字段取值由定向 S-ALLOC-BASIC 与 API 用例逐字段核对，随机改值不增加新的输入历史或结果域。
    - scenario: S-ALLOC-PACK
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_packing_and_continuous_store_pipeline
    - scenario: S-ALLOC-SQ-EQUAL
      status: not-applicable
      reason: 准入只取决于 sqIdx 是否晚于 SqPtr 的边界比较（相等/晚于两态），定向场景已用满/非满池两种前态穷举；随机 payload 不改变该谓词结果域。
    - scenario: S-ALLOC-REDIRECT-CANCEL
      status: not-applicable
      reason: 同拍 redirect 取消/幸存由 needFlush 边界谓词决定，定向场景已覆盖取消与对照幸存；随机 payload 不增加合法历史，且 redirect level 合同仍 inferred。
    - scenario: S-CAP-FILL
      status: not-applicable
      reason: 56 槽填充、回收延迟和复用槽生命周期由定向 S-CAP-FILL 全量遍历；容量/槽位行为与 query payload 数据无关，随机抽样只重复同一容量路径。
    - scenario: S-CAP-OVERFLOW
      status: not-applicable
      reason: 满池 ready=0 拒绝与回收后接受是有限容量状态机（满/恢复两边界），定向场景已逐拍对账；随机 payload 不改变可分配状态。
    - scenario: S-ADDR-WORD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_address_mask_age_store_selection
    - scenario: S-ADDR-LINE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_address_mask_age_store_selection
    - scenario: S-ADDR-MISMATCH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_address_mask_age_store_selection
    - scenario: S-ADDR-ALIAS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_address_mask_age_store_selection
    - scenario: S-MASK-OVERLAP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_address_mask_age_store_selection
    - scenario: S-MASK-DISJOINT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_address_mask_age_store_selection
    - scenario: S-DATA-VALID
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_address_mask_age_store_selection
    - scenario: S-DATA-INVALID
      status: not-applicable
      reason: dataValid=0 排除是单个二值门控，槽位复用重新初始化是定向生命周期边界；随机 payload 不增加该二值条件后的新结果域，S-DATA-VALID 随机场景已覆盖 dataValid 混合选择。
    - scenario: S-ORDER-AGE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_address_mask_age_store_selection
    - scenario: S-ORDER-FORMER
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_address_mask_age_store_selection
    - scenario: S-ORDER-TWO-PORT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_address_mask_age_store_selection
    - scenario: S-PIPE-PHASE
      status: not-applicable
      reason: 精确响应相位（实测 T+8）与同拍新分配可见性是固定时序边界，定向场景覆盖单 store/同拍分配/紧邻写读；随机延时会改变相位类别而非输入组合空间，且相位合同仍 inferred。
    - scenario: S-PIPE-CONT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_packing_and_continuous_store_pipeline
    - scenario: S-PIPE-TLBMISS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_packing_and_continuous_store_pipeline
    - scenario: S-REDIRECT-QUERY
      status: not-applicable
      reason: needFlush 取消/幸存只由有限 robIdx 边界（前后槽、former/latter、前后拍）决定，定向场景已覆盖边界与幸存集合；随机 robIdx 采样重复同一谓词，redirect 语义合同仍 inferred。
    - scenario: S-REDIRECT-WINDOW
      status: not-applicable
      reason: 采样/选择/输出窗口过滤取决于精确拍点，且输出窗口 redirect 合同为 open/gap；定向场景已覆盖同拍/1/2 拍及延迟观察对照，随机时序没有独立 expected 可定义。
    - scenario: S-REVOKE-HISTORY
      status: not-applicable
      reason: 合法撤销只允许真实接受的 1/2 拍历史窗口，定向场景已覆盖两窗口、同拍 store 与容量回收；窗口外随机撤销属于 S-REVOKE-ILLEGAL 非法探针。
    - scenario: S-REVOKE-ILLEGAL
      status: not-applicable
      reason: 该场景明确为 out-of-domain 非法探针且无合法 producer 合同，不可构造随机合法激励；不为覆盖率扩大非法域。
    - scenario: S-DRAIN-PTR
      status: not-applicable
      reason: SqPtr 越过与 63→64/127→128 回绕是确定性指针边界，定向场景已覆盖回绕与多圈；随机指针只重复同一 before/after 谓词，且 SqPtr 环语义合同仍 inferred。
    - scenario: S-DRAIN-COMBINED
      status: not-applicable
      reason: 同拍多原因合并释放是有限原因组合（ptr/redirect/revoke），定向场景已覆盖同拍/相邻拍多原因与幸存记录；随机时序不增加合并规则的结果域。
    - scenario: S-ROLLBACK-FIELDS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_address_mask_age_store_selection
    - scenario: S-ROLLBACK-NONE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_packing_and_continuous_store_pipeline
    - scenario: S-TRAIN-SELECT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_address_mask_age_store_selection
    - scenario: S-TRAIN-IDLE
      status: not-applicable
      reason: 两端口 rollback 均无效时 mdpTrain valid=0 是单一不变量，定向 idle/tlbMiss 负探针已核对；随机 payload 在 valid=0 下不产生新结果域。
    - scenario: S-PERF-EVENT
      status: not-applicable
      reason: perf_0/1 输出域是有限计数 0..3 与 0/1 加固定延迟和高位零，定向场景已枚举全部计数；随机事件只映射到同一有限计数结果。
    - scenario: S-IDLE-QUIET
      status: not-applicable
      reason: 空闲/毒化无效 payload 的不变行为已由定向全字段毒化与暖机窗口覆盖；valid=0 下随机 payload 不改变可观察结果，扩展随机没有合法触发意义。
    - scenario: S-RESET-RECOVERY
      status: not-applicable
      reason: reset 生效沿/保持拍数/暖机拍数及在途终态为 open/gap，缺独立权威合同；随机复位时序没有独立 expected，定向候选观察已保留为 open。
    - scenario: S-RESET-INFLIGHT
      status: not-applicable
      reason: 场景 deferred 且 reset 合同 open；在途选择/输出窗口复位终态无独立 expected，不能为随机测试定义判据。
  review:
    run: results/20261226T013036Z-c7621bd9
    source: ut_project/docs/spec/verification/LoadQueueRAW.md
    observation: >-
      综合复核当前签名全量 results/20261226T013036Z-c7621bd9（build 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199，full_selection=true，选择 tests，seed 626037，62 PASS / 0 FAIL / 0 UNCERTAIN / 0 ERROR）。
      UTProject audit 的 groups、checkpoints、refine、random、line_coverage 均为 ok；document_mode=derive、documents={}，无输入文档，不适用 line_map。
      功能覆盖重查：functional-coverage.json 顶层 coverage=100.0、covered=true，6 个正式组（G-ALLOC/G-CONFLICT/G-ORDER/G-PIPELINE/G-OUTPUT/G-RESET）均达标，AUX-COVERAGE-SELFCHECK 保持 capture=False 未进入正式报告；
      UTProject summary 输出 PASS 62（functional 43、selftest 19）、problems=[]、unclassified_failures=[]、missing_scenarios=[]、status=INCOMPLETE，原因为 12 条 inferred 要求和 7 条 scope_exclusions（S-REVOKE-ILLEGAL、S-RESET-INFLIGHT 及 5 个静态候选）。
      场景矩阵对账：32 个 active 场景均有当前全量节点执行且 PASS；S-REVOKE-ILLEGAL 保持 out-of-domain、S-RESET-INFLIGHT 保持 deferred；实际比较仍由 EnvChecker/Scoreboard 在独立输入历史 expected 上执行并结清义务，无新 FAIL。
      静态候选与随机策略沿用已有有效原件：static-review 的 6 个候选（5 unconfirmed、S-SQPTR-COMPARE ruled-out）原引用 results/20261225T184628Z-46be83d8 与 results/20261226T010613Z-400096f2；当前全量已重跑相同 nodeid（test_scenario_redirect_window/addr_alias/cap_fill/drain_ptr/perf_event/reset_recovery 与 test_static_revoke_inflight_observation/test_static_freelist_recovery_observation）且均 PASS，代码与 RTL 未变化，继续复用历史对象；所有真实 DUT 节点仍记录 Native DUT produced no waveform，候选保持 unconfirmed，不改标 rtl。
      随机策略：两个 @pytest.mark.random 节点 test_random_address_mask_age_store_selection、test_random_packing_and_continuous_store_pipeline 在当前全量中 PASS，roles=[random]、declared_native_seed=626037；原随机定向回执 results/20261226T011409Z-0cf746c1 保留。
      原生覆盖审阅行/分支/翻转 effective_coverage 均为 100（line 4906/5150、branch 551/556、toggle 9908/9941；justified 244/5/33，gaps=0），审计为 ok。
      残余：独立 confirmed 需求来源缺失，全部要求保持 inferred；复位合同、未导出字段观察缺口、输出窗口 redirect 过滤、revoke 旧快照盲区与 pipeline 精确相位保持 open/gap；因此交付结论为 INCOMPLETE，不构成硬件验收通过。
    next_action: >-
      保留当前签名全量 results/20261226T013036Z-c7621bd9 及本次复核；取得独立 producer/consumer 合同后再将 inferred/open 要求升级为 confirmed 并补合同锚定判据；修复 trace/波形构建后为静态候选节点补采真实信号窗口；不因 Check 通过或功能覆盖 100% 改称硬件通过。
  line_coverage:
    run: results/20261226T013036Z-c7621bd9
    source: ut_project/docs/spec/design/LoadQueueRAW.md#1-本次-dut参数与版本
    observation: 当前签名全量 results/20261226T013036Z-c7621bd9（62 PASS / 0 FAIL）的原生覆盖为 line 4906/5150、branch 551/556、toggle 9908/9941。阶段
      18 新增 test_coverage_closure.py 的 7 个真实 DUT 节点（4 次全槽位 lane 写模式、3 个全槽位选择顺序、FreeList 多槽 refill/逐槽 revoke、store paddr 翻转、56
      槽 winner 扫描），定向 delta 确认新增命中 line 1969（6509-6840/13950-15940/16142-17168 及 BitMapFreeList 1324-1325）、branch 10、toggle
      1349，随后发布新全量。剩余零点仅：生成 initial 块 reset 分支 242 行 + 5 branch、top DPI finish 2 行、56 槽配置不可达的 writeAddrDec[56..63] 20 翻转点、perf
      常量高位 12 翻转点、sum_55[2] 常量位 1 翻转点；均给出独立 RTL/配置依据登记 justified，无 gap/optional。
    next_action: 保留当前全量 results/20261226T013036Z-c7621bd9 与审阅；后续若 RTL/参数/harness 启动方式变化，重新核对 initial-block 分支与 56 槽/性能位宽依据。
    uncovered:
    - metric: branch
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/BitMapFreeList_1.sv
      line: 1562
      group:
        scope: source-line
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: branch
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/DelayNWithValid.sv
      line: 94
      group:
        scope: source-line
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: branch
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/DelayNWithValid_158.sv
      line: 108
      group:
        scope: source-line
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: branch
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/DelayNWithValid_159.sv
      line: 94
      group:
        scope: source-line
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: branch
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18378
      group:
        scope: source-line
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/BitMapFreeList_1.sv
      line: 1563
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/BitMapFreeList_1.sv
      line: 1564
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/BitMapFreeList_1.sv
      line: 1565
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/BitMapFreeList_1.sv
      line: 1566
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/BitMapFreeList_1.sv
      line: 1567
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/BitMapFreeList_1.sv
      line: 1568
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/BitMapFreeList_1.sv
      line: 1569
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/BitMapFreeList_1.sv
      line: 1570
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/BitMapFreeList_1.sv
      line: 1571
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/BitMapFreeList_1.sv
      line: 1572
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/DelayNWithValid.sv
      line: 95
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/DelayNWithValid.sv
      line: 96
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/DelayNWithValid_158.sv
      line: 109
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/DelayNWithValid_158.sv
      line: 110
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/DelayNWithValid_159.sv
      line: 95
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/DelayNWithValid_159.sv
      line: 96
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18379
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18380
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18381
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18382
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18383
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18384
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18385
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18386
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18387
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18388
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18389
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18390
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18391
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18392
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18393
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18394
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18395
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18396
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18397
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18398
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18399
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18400
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18401
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18402
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18403
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18404
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18405
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18406
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18407
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18408
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18409
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18410
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18411
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18412
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18413
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18414
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18415
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18416
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18417
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18418
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18419
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18420
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18421
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18422
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18423
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18424
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18425
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18426
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18427
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18428
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18429
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18430
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18431
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18432
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18433
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18434
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18435
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18436
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18437
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18438
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18439
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18440
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18441
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18442
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18443
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18444
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18445
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18446
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18447
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18448
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18449
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18450
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18451
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18452
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18453
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18454
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18455
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18456
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18457
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18458
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18459
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18460
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18461
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18462
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18463
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18464
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18465
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18466
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18467
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18468
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18469
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18470
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18471
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18472
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18473
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18474
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18475
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18476
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18477
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18478
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18479
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18480
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18481
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18482
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18483
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18484
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18485
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18486
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18487
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18488
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18489
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18490
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18491
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18492
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18493
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18494
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18495
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18496
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18497
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18498
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18499
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18500
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18501
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18502
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18503
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18504
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18505
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18506
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18507
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18508
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18509
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18510
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18511
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18512
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18513
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18514
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18515
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18516
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18517
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18518
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18519
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18520
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18521
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18522
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18523
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18524
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18525
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18526
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18527
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18528
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18529
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18530
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18531
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18532
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18533
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18534
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18535
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18536
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18537
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18538
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18539
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18540
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18541
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18542
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18543
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18544
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18545
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18546
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18547
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18548
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18549
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18550
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18551
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18552
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18553
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18554
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18555
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18556
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18557
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18558
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18559
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18560
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18561
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18562
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18563
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18564
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18565
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18566
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18567
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18568
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18569
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18570
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18571
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18572
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18573
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18574
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18575
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18576
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18577
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18578
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18579
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18580
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18581
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18582
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18583
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18584
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18585
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18586
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18587
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18588
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18589
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18590
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18591
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18592
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18593
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18594
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18595
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18596
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18597
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18598
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18599
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18600
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18601
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18602
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18603
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 18604
      status: justified
      reason: 'Generated firtool initial block if(reset) branch (LoadQueueRAW.sv:18378-18605; BitMapFreeList_1.sv:1562-1573;
        DelayNWithValid*.sv:94-97/108-112): the initial block is evaluated once when the native model is constructed with reset=0,
        so the static-init reset branch is unreachable under the registered native fixture; runtime reset behavior is exercised
        through the always @(posedge clock or posedge reset) reset branch and is already hit by every test''s reset_env. This
        is generated simulation-init code, not a runtime DUT requirement.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW_top.sv
      line: 259
      status: justified
      reason: 'Generated top-level DPI finish hook (function void finish_*) is never invoked by the Toffee/native test harness:
        tests teardown via DUT.Finish() and do not call $finish. This is testbench wrapper exit code, not LoadQueueRAW runtime
        behavior; the DUT outputs are checked through the normal transaction path.'
    - metric: line
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW_top.sv
      line: 260
      status: justified
      reason: 'Generated top-level DPI finish hook (function void finish_*) is never invoked by the Toffee/native test harness:
        tests teardown via DUT.Finish() and do not call $finish. This is testbench wrapper exit code, not LoadQueueRAW runtime
        behavior; the DUT outputs are checked through the normal transaction path.'
    - metric: toggle
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/BitMapFreeList_1.sv
      line: 210
      group:
        scope: source-line
      status: justified
      reason: sum_55 is a 3-bit expression {2'h0, refillSlotOH_selected_0} + {1'h0, 2'(_GEN_1 + _GEN_2)} where the two 2-bit
        addends each carry at most 1; the maximum value is 3 (2'b011), so sum_55[2] is structurally constant zero and unreachable
        (BitMapFreeList_1.sv:153-155,208-210). Refill count selection is covered through the reachable sum bits.
    - metric: toggle
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/LqMaskModule.sv
      line: 301
      group:
        scope: source-line
      status: justified
      reason: writeAddrDec_0/1/2 bits 56..63 are one-hot write-address decode bits for slot indices 56..63. LoadQueueRAWSize=56
        (design spec section 1/RAW-CAPACITY), so FreeList allocation indices and query lane write addresses are always in 0..55
        and these decode bits can never assert; the reachable slot-index bits are covered.
    - metric: toggle
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/LqMaskModule.sv
      line: 302
      group:
        scope: source-line
      status: justified
      reason: writeAddrDec_0/1/2 bits 56..63 are one-hot write-address decode bits for slot indices 56..63. LoadQueueRAWSize=56
        (design spec section 1/RAW-CAPACITY), so FreeList allocation indices and query lane write addresses are always in 0..55
        and these decode bits can never assert; the reachable slot-index bits are covered.
    - metric: toggle
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/LqMaskModule.sv
      line: 303
      group:
        scope: source-line
      status: justified
      reason: writeAddrDec_0/1/2 bits 56..63 are one-hot write-address decode bits for slot indices 56..63. LoadQueueRAWSize=56
        (design spec section 1/RAW-CAPACITY), so FreeList allocation indices and query lane write addresses are always in 0..55
        and these decode bits can never assert; the reachable slot-index bits are covered.
    - metric: toggle
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/LqPAddrModule_1.sv
      line: 303
      group:
        scope: source-line
      status: justified
      reason: writeAddrDec_0/1/2 bits 56..63 are one-hot write-address decode bits for slot indices 56..63. LoadQueueRAWSize=56
        (design spec section 1/RAW-CAPACITY), so FreeList allocation indices and query lane write addresses are always in 0..55
        and these decode bits can never assert; the reachable slot-index bits are covered.
    - metric: toggle
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/LqPAddrModule_1.sv
      line: 304
      group:
        scope: source-line
      status: justified
      reason: writeAddrDec_0/1/2 bits 56..63 are one-hot write-address decode bits for slot indices 56..63. LoadQueueRAWSize=56
        (design spec section 1/RAW-CAPACITY), so FreeList allocation indices and query lane write addresses are always in 0..55
        and these decode bits can never assert; the reachable slot-index bits are covered.
    - metric: toggle
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/LoadQueueRAW/LqPAddrModule_1.sv
      line: 305
      group:
        scope: source-line
      status: justified
      reason: writeAddrDec_0/1/2 bits 56..63 are one-hot write-address decode bits for slot indices 56..63. LoadQueueRAWSize=56
        (design spec section 1/RAW-CAPACITY), so FreeList allocation indices and query lane write addresses are always in 0..55
        and these decode bits can never assert; the reachable slot-index bits are covered.
    - metric: toggle
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 164
      group:
        scope: source-line
      status: justified
      reason: 'io_perf_0_value[5:2] and io_perf_1_value[5:1] are constant-zero high bits: RAW-PERF defines perf_0 as PopCount
        of 3 query fires (0..3, 2 bits) and perf_1 as OR of rollback valid (0..1, 1 bit), and the checker asserts (perf_0>>2)==0
        and (perf_1>>1)==0 on every checked snapshot. The reachable low bits toggle and are covered.'
    - metric: toggle
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW.sv
      line: 165
      group:
        scope: source-line
      status: justified
      reason: 'io_perf_0_value[5:2] and io_perf_1_value[5:1] are constant-zero high bits: RAW-PERF defines perf_0 as PopCount
        of 3 query fires (0..3, 2 bits) and perf_1 as OR of rollback valid (0..1, 1 bit), and the checker asserts (perf_0>>2)==0
        and (perf_1>>1)==0 on every checked snapshot. The reachable low bits toggle and are covered.'
    - metric: toggle
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW_top.sv
      line: 121
      group:
        scope: source-line
      status: justified
      reason: Top-level io_perf_0_value[5:2] and io_perf_1_value[5:1] simply mirror the DUT perf outputs; RAW-PERF defines perf_0
        in 0..3 and perf_1 in 0..1, so these high bits are constant zero and cannot toggle. Reachable low bits are covered.
    - metric: toggle
      build: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
      source: /home/piyan/XS/workspace/output/task-000032/workspace/ut_project/dut/LoadQueueRAW/LoadQueueRAW_top.sv
      line: 122
      group:
        scope: source-line
      status: justified
      reason: Top-level io_perf_0_value[5:2] and io_perf_1_value[5:1] simply mirror the DUT perf outputs; RAW-PERF defines perf_0
        in 0..3 and perf_1 in 0..1, so these high bits are constant zero and cannot toggle. Reachable low bits are covered.
```

## 未证明范围

独立需求与参数文档未提供，全部 expected 仍为 inferred/open；复位合同、导出端口缺口、输出窗口 redirect 过滤边界与 revoke 旧快照盲区继续保留在验证规格残余中。
