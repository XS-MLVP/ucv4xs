
# UncacheEntry 分阶段复核证据

## 来源与范围

本文件对 UncacheEntry 当前有效全量运行、功能覆盖模型、活动场景断言与完成义务进行复核。当前运行由本轮独立全量选择产生；未运行或缺少独立依据的范围仍按验证规格保留为待确认或出域，不视为通过。

## 功能点补测与断言复核

当前全量运行：`results/20261226T062846Z-f7e54754`（full_selection=true，seed 319755，构建 e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28）。59 个用例全部 PASS：33 个功能/场景节点（`tests/test_basic_api.py::test_basic_api` 与 `tests/test_case_templates.py` 中 32 个 scenario 节点，含本轮新增 7 个 redirect 命中取消/不命中测试）加 16 个约束随机节点加 10 个环境/端口/夹具/API 自检。无 FAIL/ERROR/XPASS/SKIP/UNCERTAIN，`verification.observed=100.0`、`verification.passing=100.0`、`verification.unhit=0`、`coverage_complete=true`、`functional_groups=11`。上一轮全量 `results/20261226T060419Z-2e30a491` 的 36/36 与 `results/20261226T061630Z-acdbd9ec` 的 52/52 保留为历史回执。

上一份全量 `results/20261226T055304Z-3b5a7049` 虽 36 个用例全部 PASS，但 11 个正式覆盖组 `samples=0`、100% 未命中。原因是 `ut_project/env/__init__.py` 的 `UncacheEntryCoverage` 实例仅保存未接线，Monitor 消费路径从未调用 `sample_*`。本轮修正：

- `ut_project/env/__init__.py`：在单一 Monitor 快照消费路径（`cycle()` 与 `sample_now()`）接入覆盖观察器；保存、发起、总线握手/背压、ID 绑定/保持/释放、响应首包/重复、wakeup 脉冲、Out 背压/载荷/释放、异常脉冲、复位空闲/在途、重用轮次与空闲静默均从真实 DUT 快照采样。各“匹配”类字段用 `expected_bus_payload`/`expected_exception` 等独立期望与实测比较计算，DUT 单字段错误不会获得匹配命中，同时对应 `ut_check` 比较点会失败。复位初始化快照不参与正式覆盖计数，仅记录合法场景中的显式复位。
- `ut_project/coverage.py`：`sample_req` 与 `sample_out` 的默认 `req_backpressure`/`out_backpressure` 由真实 bin 名 `"none"` 改为非匹配占位 `"unobserved"`，避免局部采样意外命中零背压 bin；覆盖目标、bin、交叉与 goal 均未降低或删减。
- `ut_project/tests/test_case_templates.py`：在既有活动场景 `S-REQ-BACKPRESSURE`、`S-OUT-NC` 内补充零背压合法边界（ready 在进入 s_req/s_wait 前已置 1），用同一独立 oracle 检查完整 payload、握手撤回与释放，复用既有矩阵单元 M-REQ-HANDSHAKE、M-OUT-NC-PAYLOAD/M-OUT-NC-RELEASE/M-OUT-NC-MMIO-INVALID，不新增需求或降低判据。

逐场景复核结论：

- 全部活动场景均有真实 DUT 激励、独立请求/响应历史推导的 expected、明确比较拍（保存/发起/请求握手/ID 绑定/响应/唤醒/消费/异常/复位/重用/redirect 命中取消）与完成义务（`env.finish` 检查无未结清有效输出并核对采样位宽；各用例逐拍检查 allocated 与有效位清零）。未发现 `assert False` 占位、放宽断言或空模板。
- 覆盖组与必测 CK 关联：11 个正式组分别以 `[CK-ALLOC]…[CK-REUSE]` 描述关联到 11 个 CK；以累计原样查询本全量 `functional-coverage.json`，11/11 组覆盖率为 100.0%，54 个覆盖点与 9 个交叉全部达标，`has_illegal=false`、`collection_complete=true`，无未命中 bin。各组的采样值分布见同轮功能覆盖报告。
- 环境与自检不依赖当前实现缺陷：10 个设施自检用例全部 PASS，其中对 Out payload、exception bit5/bit19、wakeup 时序和重用归属的单字段反转均在对应比较点触发 `ScoreboardMismatch`；覆盖匹配字段使用独立 expected，未用 DUT 值反推。
- 断言与完成义务复核覆盖当前全部功能/场景节点、16 个随机节点及 10 个设施自检节点；未观察到硬件/环境失败，因此没有需要归档的失败 CASE。

## 仍未验证的范围

- 所有设计要求当前仍为 `inferred`（`document_mode=derive`，无设计负责人确认的独立接口/微架构规格），不能宣称硬件通过。
- ROB 年龄/redirect 命中语义缺少 `HasCircularQueuePtrHelper`/`RobPtr`/`Redirect` 定义；本轮仅以可明确区分的同指针 level=1 命中、同指针 level=0 与同 flag value 关系边界激活并实测 `S-ALLOC-FLUSH-REQ`、`S-REQ-CANCEL`、`S-RESP-CANCEL`、`S-WAKE-CANCEL`、`S-OUT-CANCEL`、`S-FLUSH-HIT-CANCEL`、`S-FLUSH-MISS-OLDER`、`S-REUSE-AFTER-CANCEL` 及 `M-RESET-NEEDFLUSH-REG`（依据仍为 inferred），未编码为正式功能覆盖 bin。`S-ISSUE-MMIO-AGE`、`S-ID-PRIORITY-FLUSH-REQ` 及跨环 flag/former-latter 半环年龄边界仍为 deferred/gap，未计入 100% 功能覆盖的语义。
- 异常向量子集完整性缺少 `FuConfig.LduCfg`/`ExceptionNO` 定义，`S-EXC-SUBSET` 仍为 deferred/gap；bit5/bit19 名称映射仅为源码推断。
- `uncache.req.id` 裁剪、无效拍 payload、重复写活动 entry 等按观察精度与合法输入域记为 out-of-domain，未作为覆盖命中或功能通过。
- 上述功能覆盖 100% 仅代表当前 11 个正式组的已编码观察点与交叉被真实采样命中；不能替代独立规格确认、原生覆盖审阅及后续阶段对根因/缺口的处置。

## 约束随机补测

在任务种子 319755 下新增 `ut_project/tests/test_random.py`（16 个带 `@pytest.mark.random` 的真实 DUT 节点，同时在 `pytest.ini` 登记 `random` 标记），对全字段请求/响应向量、两半 mask 随机值、0..5 拍总线/消费者背压、四类 `nderr`/`error` 结果域、异常位随机子集与元信息、混合类型多轮重用、复位后重用和空闲随机 redirect 编码进行可重放抽样。定向运行 `results/20261226T061600Z-56a07617` 为 16/16 PASS，全部节点在 `cases.json` 中具备 `roles=[random]` 与 `declared_native_seed=319755` 且使用与全量一致的构建 `e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28`；同种子复跑 `results/20261226T061617Z-68c0231e` 的打印输入与比较结果完全一致。更新后全量 `results/20261226T061630Z-acdbd9ec` 为 52/52 PASS（36 个原有节点与 16 个随机节点），无 FAIL/ERROR/XPASS；Stage 18 加入 7 个 redirect 命中取消/不命中测试后最新全量 `results/20261226T062846Z-f7e54754` 为 59/59 PASS，随机节点与种子保持一致、无回归。逐场景随机适用性见下方 `reviews.random.strategies`；deferred/out-of-domain 场景仍保持原有缺口或外域说明，未用随机结果填补。

## 原生覆盖分析与补测（Stage 18）

- 基线全量 `results/20261226T061630Z-acdbd9ec` 的原生零点：line 255/256（s_idle needFlush）、266/267（s_req needFlush）、276/277（s_wakeup needFlush|needFlushReg）与包装层 UncacheEntry_top.sv 211/212（finish DPI 函数）；branch 278 else（s_wakeup 无 wakeup valid，仅非法 nc=mmio=0 可达）与 423 else（initial 寄存器初始化块内 if(reset)）；toggle 行 187 needFlush 未翻转。
- 补测实现：在 `ut_project/tests/test_case_templates.py` 新增 7 个真实 DUT 定向节点（`test_alloc_flush_req`、`test_req_cancel`、`test_resp_cancel`、`test_wake_cancel`、`test_out_cancel`、`test_flush_miss_older`、`test_reset_needflush_reg`），以设计规格 FC-FLUSH（inferred）的同指针 level=1 命中项及同指针 level=0 / req 更年老请求不命中边界构造合法 redirect，用独立请求/响应历史核对状态可见输出、组合撤销、同拍可见性、异常一拍与取消后重用；环境新增 `drive_request_once` 与 `send_response(redirect_after_setup=...)` 两个单拍驱动辅助，不改既有用例语义。
- 定向验证：`results/20261226T062823Z-999332b3` 为 7/7 PASS；`CoverageInfo(view="delta", run=...)` 显示 6/6 个目标行零点命中（255/256/266/267/276/277 计数 1~2）且 toggle 行 187 needFlush 命中（targeted_count=20），其余旧命中无退化。
- 新全量 `results/20261226T062846Z-f7e54754` 为 59/59 PASS；`CoverageInfo` 实际计数：line 109/111=98.20%、branch 22/24=91.67%、toggle 2362/2362=100%，功能覆盖 11/11 组 100%、`has_illegal=false`、`collection_complete=true`。剩余 4 个零点逐项登记为 justified（见下方 `reviews.line_coverage.uncovered`）：包装层 finish DPI 两行、非法输入域 else 分支、initial 时间 0 分支；有效覆盖率在排除 justified 后 line/branch/toggle 均为 100%，三项阈值均 met（原始计数和百分比照实保留）。
- 残余与关闭条件：本轮未新增 FAIL；所有依据仍为 inferred，ROB 跨环/former-latter 年龄边界、S-ISSUE-MMIO-AGE 与 S-ID-PRIORITY-FLUSH-REQ、异常向量子集完整性仍待独立设计规格/RobPtr/Redirect/FuConfig.LduCfg/ExceptionNO 资料补齐后复验，不能据本轮覆盖结论宣称硬件通过。

## 全局复核与遗留问题（Stage 19）

本次复核复用了仍与当前源码、构建和种子一致的有效完整运行 `results/20261226T062846Z-f7e54754`（full_selection=true，seed 319755，构建 `e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28`，59/59 PASS），并使用当前运行逐项重查了 `results/20261226T062846Z-f7e54754/cases.json`、`functional-coverage.json`、`manifest.json` 与 `CoverageInfo`。`UTProject(action="audit")` 的 groups/checkpoints/refine 结果为 11 FG、11 FC、11 CK、39 场景、92 矩阵单元；`84 个 planned 单元`全部在非自检节点的 call 比较中真实执行且 PASS，无 MISSING 与 FAIL；4 个 gap 为 `M-ISSUE-MMIO-AGE-BOUNDARY`、`M-ISSUE-MMIO-AGE-WINDOW`、`M-ID-PRIORITY-FLUSH`、`M-EXC-SUBSET`，4 个 out-of-domain 为 `M-REQ-ID-OOD`、`M-ID-RELEASE-INVALID-BITS`、`M-ID-REPEAT-ILLEGAL`、`M-REUSE-PAYLOAD-INVALID`；34 个 active 场景均有真实用例关联，3 个 deferred（`S-ISSUE-MMIO-AGE`、`S-ID-PRIORITY-FLUSH-REQ`、`S-EXC-SUBSET`）与 2 个 out-of-domain（`S-REQ-ID-UNOBS`、`S-ID-REPEAT-ILLEGAL`）未计为通过。

功能覆盖对当前全量重查：11/11 组（alloc/issue/req/id_bind/resp/wake/out/exc/flush/reset/reuse）均为 100%，54 个 point 与 9 个 cross 全部 `goal_met`，`has_illegal=false`、`collection_complete=true`、manual 采样、unhit=0。原生覆盖：line 109/111=98.20%、branch 22/24=91.67%、toggle 2362/2362=100%；4 个零点均已在 `reviews.line_coverage.uncovered` 按 justified 处置，有效覆盖率 100% 且三项阈值均 met、review state complete。随机审计对当前全量列出 39 个策略，其中 16 个 tested 节点均在当前运行中具 `roles=[random]` 与 `declared_native_seed=319755`，其余 23 个 not-applicable 保留原依据。静态候选按当前全量重新对账：11 个候选全部有当前证据/缺证据定位（0 ruled-out、2 out-of-domain、9 unconfirmed）；S-UNCACHE-SV-4 的原静态假设被 `test_id_priority_wb` 的原生 PASS 推翻但依据仍为 inferred；同指针 level=1 取消/不命中测试已覆盖 S-UNCACHE-SV-1/6/7 的可判定边界，跨环/former-latter 年龄、短复位脉冲、晚到 idResp 与异常子集仍缺独立合同。

`checkpoints_for_review` 为空（triage/comprehensive 返回 failures=0、issues=0、missing_scenarios=[]、targeted_conflicts=[]、unregistered_cases=[]），当前没有需要按同场景失败回查的 CK 冲突；设施自检节点整体 PASS，其中 `test_env_selftest.py` 内由 `pytest.raises(ScoreboardMismatch)` 触发的 M-WAKE-NC-VALID/M-OUT-NC-PAYLOAD/M-EXC-BIT5/M-EXC-BIT19/M-REUSE-ROUNDS 比较 FAIL 是成对负对照，不是 DUT 功能失败或必验单元缺口。`document_mode=derive`、`documents={}`，因此没有已登记输入文档与 `line_map` 可核对（audit specification_review 的 documents=false、mapping_reviewed=false）。残余责任与关闭条件保持：11 条要求依据仍全部为 inferred，缺失独立设计/接口规格、RobPtr/Redirect/HasCircularQueuePtrHelper/GatedRegNext、FuConfig.LduCfg/ExceptionNO、nc/mmio 互斥与 idResp/resp/复位脉冲合同；登记残余不等于硬件验收通过，取得资料后需补测并重新运行受影响的检查与交付摘要。

```yaml
kind: stage_evidence
dut: UncacheEntry
reviews:
  refine_tests:
    run: results/20261226T062846Z-f7e54754
    source: ut_project/docs/spec/verification/UncacheEntry.md
    observation: 当前全量 results/20261226T062846Z-f7e54754 为 59/59 PASS（33 个功能/场景节点、16 个随机节点与 10 个自检），功能覆盖 11/11 组 100% 达标、unhit=0、has_illegal=false、collection_complete=true；原有场景断言、比较拍与
      finish 完成义务保持有效，新增 7 个同指针 level=1/level=0 redirect 命中取消与不命中定向测试补齐 FC-FLUSH/FC-REQ/FC-RESP/FC-WAKE/FC-OUT/FC-ALLOC/FC-REUSE
      的已可判定边界并用独立历史核对，无空模板或未归因失败。残余为 inferred 依据缺失、ROB 跨环/former-latter 年龄边界、S-ISSUE-MMIO-AGE、S-ID-PRIORITY-FLUSH-REQ 与异常子集缺口。
    next_action: 保留 inferred 依据与 deferred 范围；取得独立设计规格、RobPtr/Redirect 与 FuConfig.LduCfg/ExceptionNO 定义后重启核对，不得将当前覆盖与 59/59 PASS
      等同于硬件通过。
  random:
    source: ut_project/docs/spec/verification/UncacheEntry.md#大空间定向与抽样理由
    observation: 任务种子 319755 下 16 个 @pytest.mark.random 真实 DUT 节点在有向运行 results/20261226T061600Z-56a07617 全部 PASS（16/16），同种子复跑
      results/20261226T061617Z-68c0231e 可重放；最新全量 results/20261226T062846Z-f7e54754 为 59/59 PASS，随机节点仍为 16 个且未回归，全部节点记录 roles=[random]
      与 declared_native_seed=319755 且构建与全量一致。未达到的 deferred 场景保持 not-applicable；本轮新增的同指针 level=1/level=0 redirect 取消边界由定向节点覆盖，随机不增加命中编码的确定性时序空间。固定种子的有限抽样不等于穷尽所有字段组合。
    next_action: 保留本轮随机与全量回执；取得 RobPtr/Redirect/HasCircularQueuePtrHelper 与 FuConfig.LduCfg/ExceptionNO 独立定义后，再评估年龄/异常子集场景的随机补测。
    strategies:
    - scenario: S-ALLOC-MMIO
      status: tested
      nodeid: tests/test_random.py::test_random_alloc_mmio
    - scenario: S-ALLOC-NC
      status: tested
      nodeid: tests/test_random.py::test_random_alloc_nc
    - scenario: S-ALLOC-WB-CLEAR
      status: tested
      nodeid: tests/test_random.py::test_random_alloc_wb_clear
    - scenario: S-REQ-BACKPRESSURE
      status: tested
      nodeid: tests/test_random.py::test_random_req_backpressure
    - scenario: S-REQ-MASK
      status: tested
      nodeid: tests/test_random.py::test_random_req_mask
    - scenario: S-RESP-CAPTURE
      status: tested
      nodeid: tests/test_random.py::test_random_resp_capture
    - scenario: S-RESP-DUP
      status: tested
      nodeid: tests/test_random.py::test_random_resp_dup
    - scenario: S-WAKE-NC
      status: tested
      nodeid: tests/test_random.py::test_random_wake_nc
    - scenario: S-WAKE-MMIO
      status: tested
      nodeid: tests/test_random.py::test_random_wake_mmio
    - scenario: S-OUT-NC
      status: tested
      nodeid: tests/test_random.py::test_random_out_nc
    - scenario: S-OUT-MMIO
      status: tested
      nodeid: tests/test_random.py::test_random_out_mmio
    - scenario: S-EXC-REPORT
      status: tested
      nodeid: tests/test_random.py::test_random_exc_report
    - scenario: S-FLUSH-NO-REDIRECT
      status: tested
      nodeid: tests/test_random.py::test_random_flush_no_redirect
    - scenario: S-FLUSH-IDLE-NOREQ
      status: tested
      nodeid: tests/test_random.py::test_random_flush_idle_noreq
    - scenario: S-REUSE-MULTI
      status: tested
      nodeid: tests/test_random.py::test_random_reuse_multi
    - scenario: S-REUSE-AFTER-RESET
      status: tested
      nodeid: tests/test_random.py::test_random_reuse_after_reset
    - scenario: S-ISSUE-NC
      status: not-applicable
      reason: NC 发起时序只由保存后的状态转移决定，与请求字段取值无关；字段空间的随机覆盖已在 S-ALLOC-NC 等随机节点执行，随机不增加发起时序空间。
    - scenario: S-ISSUE-MMIO-EQ
      status: not-applicable
      reason: 仅比较 pendingPtr 寄存副本与 robIdx 相等这一二元谓词，定向场景已覆盖相等与一级寄存延迟；年龄/大小范围属于已保留的 deferred 场景，缺独立 oracle，不随机强造合法判定。
    - scenario: S-ID-BIND
      status: not-applicable
      reason: sid 仅 4 位且定向场景已逐值遍历 0..15，合法 mid 仅 0（父级门控），无剩余组合空间。
    - scenario: S-ID-MID-MISMATCH
      status: not-applicable
      reason: 非零 mid 是父级不可达的端口防御输入，定向场景已覆盖低位/高位别名/全 1 三个代表位型；对不可达输入随机不增加正常功能空间。
    - scenario: S-ID-RELEASE-WB
      status: not-applicable
      reason: 释放结果只由 writeback 握手事件决定，无参数取值依赖；随机字段/类型/背压组合已在 S-OUT-NC、S-OUT-MMIO 与 S-ALLOC-WB-CLEAR 随机节点覆盖。
    - scenario: S-ID-PRIORITY-WB
      status: not-applicable
      reason: 同拍 slaveAck 与 writeback 的优先级结果是单一固定事件顺序，不随取值变化；随机字段空间已由其他全流程随机节点覆盖。
    - scenario: S-OUT-MMIOSELECT
      status: not-applicable
      reason: mmioSelect 是 (state!=0)&&req_mmio 的二值确定性函数，定向场景已覆盖 idle/NC/MMIO 全部状态；随机不增加输出组合空间。
    - scenario: S-RESET-IDLE
      status: not-applicable
      reason: 空闲复位立即清零固定控制输出，复位后的新事务字段空间已由 S-REUSE-AFTER-RESET 随机节点覆盖；空闲复位本身无可随机时序或结果空间。
    - scenario: S-RESET-INFLIGHT
      status: not-applicable
      reason: 四个在途阶段的复位行为是有限确定阶段集合，定向场景已逐一覆盖；字段随机不改变异步复位结果，相关字段空间由全流程随机节点覆盖。
    - scenario: S-REUSE-IDLE-QUIET
      status: not-applicable
      reason: 空闲禁用输入与三路 ready 的 8 种组合是有限可穷举小空间，定向场景已覆盖；随机不增加输入组合空间。
    - scenario: S-ALLOC-FLUSH-REQ
      status: not-applicable
      reason: 定向同指针 level=1 命中项已覆盖同拍 flush+新 req 丢弃并核对独立 expected（test_alloc_flush_req）；随机不增加该命中编码的确定性时序空间，跨环年龄边界仍 deferred。
    - scenario: S-ISSUE-MMIO-AGE
      status: not-applicable
      reason: deferred：缺少 RobPtr/isNotAfterSlot/GatedRegNext 定义，无法建立独立年龄 oracle，随机不能替代未提供的年龄规则。
    - scenario: S-REQ-CANCEL
      status: not-applicable
      reason: 定向同指针 level=1 命中已覆盖 s_req ready=0/1 取消及取消后重用（test_req_cancel）；随机不新增命中时序空间，跨环年龄边界仍 deferred。
    - scenario: S-REQ-ID-UNOBS
      status: not-applicable
      reason: out-of-domain：top 已裁剪 uncache.req.id，本层不可观察或激励，随机无法增加该字段证据。
    - scenario: S-ID-PRIORITY-FLUSH-REQ
      status: not-applicable
      reason: deferred：缺 RobPtr/Redirect 年龄定义，无法合法构造同拍 flush+新 req 命中；随机不能补足缺失的独立判定规则。
    - scenario: S-ID-REPEAT-ILLEGAL
      status: not-applicable
      reason: out-of-domain：重复写活动 entry 属父级 FreeList 保证下的非法输入，随机该域会制造非法刺激，不作为功能空间。
    - scenario: S-RESP-CANCEL
      status: not-applicable
      reason: 定向同指针 level=1 命中已覆盖 s_resp 同拍取消与 needFlushReg 粘滞路径（test_resp_cancel）；随机不增加确定取消相位空间，跨环年龄边界仍 deferred。
    - scenario: S-WAKE-CANCEL
      status: not-applicable
      reason: 定向同指针 level=1 命中已覆盖 NC/MMIO s_wakeup 同拍可见与下一拍 idle（test_wake_cancel）；随机不增加确定相位空间，跨环年龄边界仍 deferred。
    - scenario: S-OUT-CANCEL
      status: not-applicable
      reason: 定向同指针 level=1 命中已覆盖 s_wait ready=0/1 的可见性与 exception（test_out_cancel）；随机不增加确定相位空间，跨环年龄边界仍 deferred。
    - scenario: S-EXC-SUBSET
      status: not-applicable
      reason: deferred：缺少 FuConfig.LduCfg 与 ExceptionNO 定义，无法确认父级选位子集；随机不构造缺少依据的异常向量语义。
    - scenario: S-FLUSH-HIT-CANCEL
      status: not-applicable
      reason: 五阶段命中取消已由定向同指针 level=1 测试覆盖（test_alloc_flush_req/test_req_cancel/test_resp_cancel/test_wake_cancel/test_out_cancel）；随机不增加确定状态机取消空间，跨环年龄边界仍
        deferred。
    - scenario: S-FLUSH-MISS-OLDER
      status: not-applicable
      reason: 同指针 level=0 与 req.value<redirect.value 的明确不命中边界已由 test_flush_miss_older 定向覆盖；其余跨环/former-latter 年龄边界仍缺 RobPtr 定义，不随机强造。
    - scenario: S-REUSE-AFTER-CANCEL
      status: not-applicable
      reason: 取消后重用已由 test_req_cancel/test_resp_cancel 的独立新请求流程覆盖；随机不新增取消前置编码空间，跨环年龄边界仍 deferred。
  line_coverage:
    run: results/20261226T062846Z-f7e54754
    source: ut_project/docs/spec/design/UncacheEntry.md#合法输入域与父子级接线
    observation: 已核对当前全量 results/20261226T062846Z-f7e54754（59/59 PASS，seed 319755，构建 e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28）的原生覆盖：line
      109/111（98.20%）、branch 22/24（91.67%）、toggle 2362/2362（100%）。相对上一全量 results/20261226T061630Z-acdbd9ec，本轮新增同指针 level=1 redirect
      命中/不命中测试命中 s_idle/s_req/s_wakeup 的 needFlush 路径（行 255/256/266/267/276/277）与 needFlush 信号翻转（行 187）；剩余 4 个零点均为有独立结构/输入域依据的不适用项：生成包装层
      finish DPI 函数两行、s_wakeup 在非法 nc=mmio=0 输入下才会进入的 else 分支、initial 寄存器初始化块内仅时间 0 运行一次的 if(reset) 分支。功能覆盖本轮 11/11 组 100%、has_illegal=false、collection_complete=true，无回归。
    next_action: 保留上述 4 个 justified 零点的原始计数并在后续 RTL/包装层/合法输入域变化时重新核对；ROB 跨环/former-latter 年龄边界与异常向量子集仍为验证规格中的 deferred 范围，需外部定义后补测。
    uncovered:
    - metric: branch
      build: e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
      source: /home/piyan/XS/workspace_new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry_continue/ut_project/dut/UncacheEntry/UncacheEntry.sv
      line: 278
      group:
        scope: source-line
      status: justified
      reason: 第 278 行 else 分支是 s_wakeup 在 needFlush|needFlushReg=0 且 io_mmioWakeup_valid_0 与 io_ncWakeup_valid_0 同时为 0 时的空 else；设计规格合法输入域与父级
        LoadQueueUncache.scala L343-L377 要求合法请求满足 req.mmio || req.nc 至少一个为 1，此时对应类型 wakeup valid 恒为 1，因此该 else 仅在非法 nc=mmio=0
        输入下可达，未用非法激励覆盖。
    - metric: branch
      build: e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
      source: /home/piyan/XS/workspace_new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry_continue/ut_project/dut/UncacheEntry/UncacheEntry.sv
      line: 423
      group:
        scope: source-line
      status: justified
      reason: 第 423 行分支位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 寄存器初始化块（行 354-436），该块只在仿真时间 0 执行一次，其 if(reset) 的一个分支取决于启动时复位初值，仿真推进后无法由合法激励再次执行；它属于生成模型初始化脚手架而非
        DUT 顺序功能。顺序异步复位清除由行 238-250 异步复位块及 S-RESET-IDLE/S-RESET-INFLIGHT/M-RESET-NEEDFLUSH-REG 用例实际核对。
    - metric: line
      build: e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
      source: /home/piyan/XS/workspace_new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry_continue/ut_project/dut/UncacheEntry/UncacheEntry_top.sv
      line: 211
      status: justified
      reason: UncacheEntry_top.sv 为构建生成的 Picker 包装层而非设计 RTL（UncacheEntry/filelist.f 仅含 UncacheEntry.sv）；第 211-212 行是导出 DPI-C
        的 finish_PfBDHPAeOeg 包装函数体 $finish，仅在仿真结束 API 被显式调用时执行，不属于 DUT 顺序行为或规格功能点；DUT 控制/复位行为已由 UncacheEntry.sv 与 S-RESET/S-FLUSH
        等测试核对。
    - metric: line
      build: e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28
      source: /home/piyan/XS/workspace_new/task-14@UncacheEntry@toffee-ut@ut@UncacheEntry_continue/ut_project/dut/UncacheEntry/UncacheEntry_top.sv
      line: 212
      status: justified
      reason: UncacheEntry_top.sv 为构建生成的 Picker 包装层而非设计 RTL（UncacheEntry/filelist.f 仅含 UncacheEntry.sv）；第 211-212 行是导出 DPI-C
        的 finish_PfBDHPAeOeg 包装函数体 $finish，仅在仿真结束 API 被显式调用时执行，不属于 DUT 顺序行为或规格功能点；DUT 控制/复位行为已由 UncacheEntry.sv 与 S-RESET/S-FLUSH
        等测试核对。
  review:
    run: results/20261226T062846Z-f7e54754
    source: ut_project/docs/spec/verification/UncacheEntry.md#场景与结果矩阵
    observation: 已按全量范围复核当前有效全量 results/20261226T062846Z-f7e54754（full_selection=true，seed 319755，构建 e29862ce10e490b2b645b224586668a22032294787c678559395f95341b9ed28，59/59
      PASS：33 个功能/场景节点、16 个随机节点与 10 个设施自检，无 FAIL/ERROR/XPASS/SKIP/UNCERTAIN）。UTProject audit groups/checkpoints/refine 为 11
      FG/11 FC/11 CK/39 场景/92 矩阵单元；84 个 planned 单元在非自检节点的 cases.json phases.call.comparisons 中全部真实比较且 PASS（无 MISSING、无 FAIL），4
      个 gap（M-ISSUE-MMIO-AGE-BOUNDARY、M-ISSUE-MMIO-AGE-WINDOW、M-ID-PRIORITY-FLUSH、M-EXC-SUBSET）与 4 个 out-of-domain（M-REQ-ID-OOD、M-ID-RELEASE-INVALID-BITS、M-ID-REPEAT-ILLEGAL、M-REUSE-PAYLOAD-INVALID）保持原处置；34
      个 active 场景均有真实用例关联，3 个 deferred 与 2 个 out-of-domain 未计为通过。当前全量功能覆盖重查为 11/11 组 100%（54 points + 9 crosses 全部 goal_met，has_illegal=false，collection_complete=true，manual
      采样，unhit=0）；原生覆盖为 line 109/111=98.20%、branch 22/24=91.67%、toggle 2362/2362=100%，4 个零点均 justified、有效覆盖率与三项阈值均 met、review
      state complete；audit random 对当前全量 39 个策略中 16 个 tested 节点均具 roles=[random] 且 declared_native_seed=319755，其余 23 个 not-applicable
      理由保留。静态审阅 11 个候选已按当前全量复核（0 ruled-out、2 out-of-domain、9 unconfirmed）：S-UNCACHE-SV-4 的原静态假设被 test_id_priority_wb 当前 PASS
      推翻但仍因 inferred 保持 unconfirmed；同指针 level=1 取消/不命中定向节点已实测 S-UNCACHE-SV-1/6/7 可判定边界；跨环/former-latter 年龄边界、短复位脉冲、晚到 idResp
      与异常子集等仍缺独立合同。document_mode=derive、documents={} 故无登记输入文档与 line_map 可核对；triage/comprehensive 为 INCOMPLETE、failures=0、issues=0、checkpoints_for_review=[]、matrix_gaps=[]、targeted_conflicts=[]；代码与构建在运行后未变故复用该有效完整运行。无必验
      planned 比较缺口，但 11 条要求依据仍全部 inferred，残余未关闭，不能宣称硬件通过。
    next_action: 保留当前全量 results/20261226T062846Z-f7e54754 与 84/84 planned 比较、功能/原生覆盖证据；待取得独立设计/接口规格、RobPtr/Redirect/HasCircularQueuePtrHelper/GatedRegNext、FuConfig.LduCfg/ExceptionNO、nc/mmio
      互斥及 idResp/resp/复位脉冲合同后重启核对，补测 S-ISSUE-MMIO-AGE、S-ID-PRIORITY-FLUSH-REQ、S-EXC-SUBSET 与静态候选 S-UNCACHE-SV-1/2/5/8 等边界，并调用
      UTProject(action='summary') 生成/更新交付摘要与报告。
```
