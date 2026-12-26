
# LoadUnitS4 分阶段复核证据

## 本轮范围

本文件记录功能点测试补充（refine_tests）、约束随机（random）、原生覆盖（line_coverage）与综合复核（review）的复核证据。当前签名全量为
`ut_project/results/20261226T051559Z-857184fd`（24 PASS、0 FAIL/UNCERTAIN/ERROR、`full_selection=true`、构建 `39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f`、任务 seed 336257），完整选择 24 个用例全部 PASS，功能覆盖 4 个正式组达到 100% 且 `covered=true`；前次全量 `ut_project/results/20261226T050637Z-9aa016dd`（22 PASS）已被当前全量包含且 `delta_count=0`。

```yaml
kind: stage_evidence
dut: LoadUnitS4
reviews:
  refine_tests:
    run: results/20261226T051559Z-857184fd
    source: ut_project/docs/spec/verification/LoadUnitS4.md
    observation: >-
      逐场景复核当前签名全量 results/20261226T051559Z-857184fd（24 PASS，0 FAIL/UNCERTAIN/ERROR，
      构建 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f，任务 seed 336257）
      中 7 个 active 功能节点（S-VALID-TOGGLE、S-VALID-INDEP、S-PAYLOAD-DIRECTED、
      S-PAYLOAD-SWAP、S-PAYLOAD-SAMECYCLE、S-LEGAL-PORT-PRESSURE、S-OBS-EXPORT-MAP）与
      2 个随机节点（tests/test_random.py::test_random_port_pressure_payloads、
      tests/test_random.py::test_random_distinct_payload_identity）均通过真实原生 LoadUnitS4 执行：
      每个事务在 CombStable 同事件消费首个输出快照，与独立输入快照比较 valid 和 valid=1 时
      全部 43 字段/301 bit 的按名恒等关系；完成义务由 offered=accepted=observed=completed、
      outstanding=0、monitor_captures=count、scoreboard_failed=0 结清，15 个环境/束/覆盖
      自检用例验证错字段、错身份、缺失/多余/XZ、丢响应、零接受、额外响应、首个响应错误和
      覆盖模型映射均被对应检查点拒绝。当前全量功能覆盖正式组 valid/payload/legal/obs_boundary
      全部 100% 且 covered=true（4 组，24 PASS，0 FAIL/UNCERTAIN）；采样仅在独立比较通过后的
      同一消费路径执行，自检期间受管功能采样保持暂停，未给正式组记入自检信用；相对前次全量
      results/20261226T050637Z-9aa016dd（22 PASS）新增 2 个随机节点且 delta_count=0，无回归。
      S-PAYLOAD-VALID0、S-LEGAL-PRODUCER-CANDIDATE、S-OBS-UNEXPORTED 仍为 deferred/gap
      （valid=0 载荷仅观察不计比较、端口压力不冒充 producer 可达、未导出 LoadStageIO 字段
      无本层观察路径），S-HANDSHAKE-NO-READY 仍为 out-of-domain，均未计为 PASS。
    next_action: >-
      保持 deferred/out-of-domain 项的残余与承接方说明，等待设计/上游负责人
      确认 valid=0 载荷口径、producer 合法域、LoadStageIO 未导出字段承接和
      always-ready 生成边界；后续原生覆盖与综合复核沿用当前签名全量。
  random:
    run: results/20261226T051559Z-857184fd
    source: ut_project/docs/spec/verification/LoadUnitS4.md
    observation: 逐场景复核 11 个已声明场景的随机适用性：S-LEGAL-PORT-PRESSURE 与 S-PAYLOAD-SWAP 在端口压力合法域和可区分同宽字段序列约束下由任务 seed 336257 生成随机向量，定向运行
      results/20261226T051546Z-595d3bde 及当前全量 results/20261226T051559Z-857184fd 中 2 个 @pytest.mark.random 真实原生 DUT 节点均 PASS；其余
      9 个场景因小空间穷举、固定对照/历史或 deferred/out-of-domain 缺独立判据而记为 not-applicable。fixture 将请求 seed 传给 DUTLoadUnitS4(+verilator+seed+...)，回执
      requested_seed 与节点 declared_native_seed 均为 336257。
    next_action: 保持随机节点与任务 seed 对账；后续若新增场景或合法域合同，再评估随机适用性并重新定向执行。
    strategies:
    - scenario: S-VALID-TOGGLE
      status: not-applicable
      reason: valid 仅 0/1 两值且规定序列 0→1→0 已由定向场景穷举；载荷取值变化已由随机 payload 场景补充，随机化 valid 边界不增加历史或组合空间。
    - scenario: S-VALID-INDEP
      status: not-applicable
      reason: 两组极值对照 (valid=0/all-ones 与 valid=1/all-zeros) 已穷举且用于区分 valid 被载荷门控的错误算法；随机取值不能替代该特定角点对照。
    - scenario: S-PAYLOAD-DIRECTED
      status: not-applicable
      reason: 301 bit 的全 0、全 1、walking-1、walking-0 已由定向场景逐位穷举；随机抽样不能保证单比特边界覆盖。
    - scenario: S-PAYLOAD-SWAP
      status: tested
      nodeid: tests/test_random.py::test_random_distinct_payload_identity
      seed: 336257
      reason: 43 字段/301 bit 可区分载荷组合空间大；在“同宽字段值序列两两不同”约束下用任务 seed 随机生成 8 组载荷并逐字段按名比较，补充定向 6 向量之外的身份组合空间。
    - scenario: S-PAYLOAD-SAMECYCLE
      status: not-applicable
      reason: 区分性由固定 A→B→A 无延迟/保持历史决定，A/B 取值空间已由 S-PAYLOAD-SWAP 随机身份检查补充；随机化 A/B 不增加该同拍时序机制空间。
    - scenario: S-PAYLOAD-VALID0
      status: not-applicable
      reason: valid=0 payload 比较口径存在文档冲突 R2 且未获设计负责人确认，无独立 expected；随机化不能替代缺失的独立判据，保持 deferred/gap。
    - scenario: S-LEGAL-PORT-PRESSURE
      status: tested
      nodeid: tests/test_random.py::test_random_port_pressure_payloads
      seed: 336257
      reason: 43 字段位宽内端口压力向量空间巨大且规格明确要求固定种子随机位模式；用任务 seed 随机生成 32 组 valid 0/1 与 43 字段值，按端口边界恒等独立比较并结清完成义务。
    - scenario: S-LEGAL-PRODUCER-CANDIDATE
      status: not-applicable
      reason: 缺独立 producer 合法域合同 (REQ-LEGAL open)；随机生成不能冒充生产可达合法域，保持 deferred/gap。
    - scenario: S-HANDSHAKE-NO-READY
      status: not-applicable
      reason: 生成 DUT 无 ready/背压端口与握手沿，握手行为出域并由 NewLoadUnit 父块集成层承接；不存在本层可随机化的握手空间。
    - scenario: S-OBS-EXPORT-MAP
      status: not-applicable
      reason: 44 端口映射与 43 对字段身份已由静态端口差集和逐字段定向比较穷举；随机取值不增加观察路径或映射检查空间。
    - scenario: S-OBS-UNEXPORTED
      status: not-applicable
      reason: 未导出 LoadStageIO 字段在本层无观察路径，随机激励不能为不可观察字段建立检查，保持 gap。
  line_coverage:
    run: results/20261226T051559Z-857184fd
    source: ut_project/docs/spec/design/LoadUnitS4.md#6-覆盖目标
    observation: 已用 CoverageInfo 核对当前签名全量 results/20261226T051559Z-857184fd（manifest 24 PASS，full_selection=true，构建 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f）：toggle
      1208/1208=100%（604 个输入/输出端口位双向翻转均命中），branch state=not_collected（RTL 仅 44 条连续 assign，无条件分支），line 5 点命中 3、零点 2 个均位于 picker
      生成测试封装 dut/LoadUnitS4/LoadUnitS4_top.sv 的 DPI-C finish 导出函数第 197-198 行（非 DUT RTL，仿真期间未被调用），DUT RTL LoadUnitS4.sv 无原生可执行行点但由
      toggle 100% 佐证端口赋值实际执行。
    next_action: 保留生成封装 glue 行的 justified 依据；若后续 RTL/封装/用例或签名变化，重新运行完整全量并复核受影响覆盖点；未决规格残余（valid=0 payload 口径 R2、producer 合法域、未导出
      LoadStageIO 字段）保持 deferred/open，不计入 PASS。
    uncovered:
    - metric: line
      build: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f
      source: /home/piyan/XS/workspace/output/task-000047/workspace/ut_project/dut/LoadUnitS4/LoadUnitS4_top.sv
      line: 197
      status: justified
      reason: 第 197-198 行是 picker export 生成测试封装 LoadUnitS4_top.sv 的 export "DPI-C" finish_ExAjvk4E3xY 函数声明与 $finish 体，属于测试平台仿真控制
        glue，不是 DUT 行为 RTL；设计规格 §1 指明唯一 RTL 文件为 LoadUnitS4/LoadUnitS4.sv，§6 原生行覆盖目标为 LoadUnitS4.sv:93-138 的 44 条 assign。Python/toffee
        运行通过自身生命周期结束仿真，未调用该 DPI finish 函数，故两行计数为 0；其不承载任何 REQ/检查点，不构成必验缺口。
    - metric: line
      build: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f
      source: /home/piyan/XS/workspace/output/task-000047/workspace/ut_project/dut/LoadUnitS4/LoadUnitS4_top.sv
      line: 198
      status: justified
      reason: 第 197-198 行是 picker export 生成测试封装 LoadUnitS4_top.sv 的 export "DPI-C" finish_ExAjvk4E3xY 函数声明与 $finish 体，属于测试平台仿真控制
        glue，不是 DUT 行为 RTL；设计规格 §1 指明唯一 RTL 文件为 LoadUnitS4/LoadUnitS4.sv，§6 原生行覆盖目标为 LoadUnitS4.sv:93-138 的 44 条 assign。Python/toffee
        运行通过自身生命周期结束仿真，未调用该 DPI finish 函数，故两行计数为 0；其不承载任何 REQ/检查点，不构成必验缺口。
  review:
    run: results/20261226T051559Z-857184fd
    source: ut_project/docs/spec/verification/LoadUnitS4.md
    observation: >-
      对当前签名全量 results/20261226T051559Z-857184fd（manifest 24 PASS，0 FAIL/UNCERTAIN/ERROR，
      full_selection=true，构建 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f，
      任务 seed 336257）完成综合复核：receipt.json 的 source_after 与当前 env/__init__.py、
      env/checker.py、env/driver.py、env/bundle.py、tests/*.py、coverage.py、conftest.py、
      docs/spec/design/LoadUnitS4.md、docs/spec/verification/LoadUnitS4.md、
      dut/LoadUnitS4/LoadUnitS4.sv、dut/LoadUnitS4/LoadUnitS4_top.sv 的 SHA-256 逐一相符，
      说明当前代码未变化，复用已发布全量而非重跑；UTProject(action="runs") 的 full_run 指向
      该运行、delta_count=0，前次全量 results/20261226T050637Z-9aa016dd 的 22 PASS 被当前
      全量包含且无回归。逐项对账：7 个 active 功能节点覆盖 REQ-VALID、REQ-PAYLOAD、
      REQ-LEGAL(port-pressure 域) 与 REQ-OBS-BOUNDARY 导出端口映射，按名逐位比较同拍输入快照与
      43 字段/301 bit 恒等（valid=0 仅比较 valid，payload 观察不计比较）；完成义务由
      offered=accepted=observed=completed、outstanding=0、monitor_captures=count、
      scoreboard_failed=0 结清，15 个环境/束/覆盖自检验证错字段、错身份、缺失/多余/XZ、丢响应、
      零接受、额外响应、首个响应错误和覆盖模型映射被拒绝。当前全量 functional-coverage.json
      顶层 coverage=100.0、covered=true，4 个正式组 LoadUnitS4.valid/payload/legal/obs_boundary
      均 coverage=100.0、covered=true、goal_met=true、samples 分别 1281/53922/1281/55203，
      当前签名全量重查功能覆盖达标。静态候选 S-FIELDS-1、S-READY-1、S-CAUSE-1 仍为
      out-of-domain（未导出 LoadStageIO 字段、always-ready、cause_7/12 无本层端口或观察路径，
      由 NewLoadUnit 父块集成/设计 owner 承接），未改标 rtl，docs/bugs 无 open/closed 报告。
      随机策略沿用当前全量 2 个 @pytest.mark.random 真实原生 DUT 节点
      tests/test_random.py::test_random_port_pressure_payloads 与
      tests/test_random.py::test_random_distinct_payload_identity，声明 seed 336257 与 receipt
      seed 一致，其余 9 个场景 not-applicable 理由保持。原生覆盖审阅沿用当前全量：line 5 点
      命中 3，2 个零点为测试封装 LoadUnitS4_top.sv:197-198 的 DPI-C finish glue（justified），
      toggle 1208/1208=100%，branch not_collected（结构无分支），line_coverage audit 通过。
      对当前工件 audit groups、checkpoints、refine、random、comprehensive 均返回 ok=true；
      该结构证据通过不替代行为正确性证明。残余持续披露且不计 PASS：S-PAYLOAD-VALID0（R2 文档
      冲突）、S-LEGAL-PRODUCER-CANDIDATE（REQ-LEGAL open）、S-OBS-UNEXPORTED（OBS-19/OBS-21）、
      S-HANDSHAKE-NO-READY（OBS-20 out-of-domain），以及 R1 字段清单冲突、R3 无设计 owner 签核、
      R4 合法输入域未确认。自动汇总的 24 PASS 与四组功能覆盖达标只证明当前已声明 active 的
      端口压力/导出字段直通范围，与上述残余缺口并不矛盾，不得写成整个 LoadUnitS4 硬件验收 PASS。
    next_action: >-
      保留当前签名全量与四组功能覆盖达标证据；对已声明 active 场景与已导出端口无需重跑。
      待设计/上游负责人提供 valid=0 payload 口径决定、producer 合法域合同、LoadStageIO 定义/
      soc-split 裁剪依据或父块承接合同、设计 owner 签核与 always-ready 裁剪确认后，再关闭
      S-PAYLOAD-VALID0、S-LEGAL-PRODUCER-CANDIDATE、S-OBS-UNEXPORTED、S-HANDSHAKE-NO-READY
      与 OBS-19/OBS-20/OBS-21；若 RTL/测试/覆盖定义/构建输入变化，重建并发布新全量后重新审计。
```

## 原生覆盖复盘与残余（line_coverage_analysis_and_improvement）

本轮以当前签名全量 `results/20261226T051559Z-857184fd`（`UTProject(action="runs")` 的 `full_run`，`full_selection=true`，manifest 24 PASS，构建 `39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f`）为基线，用 `CoverageInfo` 分别核对三个已采集指标，复用既有回执，不重跑仿真：

- **line**：5 个原生行点命中 3，零点 2 个均位于 picker export 生成的测试封装 `ut_project/dut/LoadUnitS4/LoadUnitS4_top.sv:197-198` 的 `export "DPI-C" finish_ExAjvk4E3xY` 函数声明与 `$finish` 体。该两行是测试平台仿真控制 glue，不是 DUT 行为 RTL；设计规格 §1 指明唯一 RTL 文件为 `LoadUnitS4/LoadUnitS4.sv`，§6 原生行覆盖目标为 `LoadUnitS4.sv:93-138` 的 44 条 assign。运行由 Python/toffee 生命周期结束仿真，未调用该 DPI finish，两行判为 `justified`；有效行覆盖 100%（3/5 命中 + 2 justified），达到配置阈值 99%。
- **branch**：`not_collected`（0 点）。设计规格 §6 约定模块无条件分支（RTL 仅 44 条连续 assign，无 `if`/`case` 或条件选择），原生工具报告无 branch 点，记不适用，不虚构分支点。
- **toggle**：1208/1208 命中（100%，达到阈值 90%）。对应输入/输出 604 个端口位的 0→1 与 1→0 双向翻转全部命中，覆盖全部 44 条 assign 的端口位行为；DUT RTL 为纯连续赋值，无原生可执行行点，toggle 100% 作为端口赋值实际执行的独立佐证。

**补缺盘点与合批结论**：当前全量的零点仅剩上述 2 个测试封装 glue 行，且均无合法刺激可使其计数变化（DPI finish 由测试框架生命周期取代），DUT RTL 无可做的新命中缺口；因此不修改用例、不新增定向节点，也不发布新全量。依据 `closure-and-residuals` 方法逐项对账：

- reached/checked：当前签名全量 24 PASS；功能覆盖 4 个正式组 `valid/payload/legal/obs_boundary` 达到 `covered=true`；原生 line 有效覆盖 100%、toggle 100%、branch 结构不适用。
- 未关闭规格残余（不计入 PASS，不因工作流结束而豁免）：`S-PAYLOAD-VALID0`（valid=0 payload 比较口径 R2 冲突，设计负责人确认）、`S-LEGAL-PRODUCER-CANDIDATE`（REQ-LEGAL open，设计/上游确认合法域）、`S-OBS-UNEXPORTED`（OBS-19/OBS-21 未导出字段，NewLoadUnit 父块/设计 owner 承接）、`S-HANDSHAKE-NO-READY`（OBS-20/always-ready 出域，NewLoadUnit 承接）。
- 退出判定：原生行/分支/翻转已采集零点全部处置并通过原审计（`UTProject(action="audit", phase="line_coverage")`）；本结论只证明当前轮覆盖复盘与残余登记，不把上述未确认规格项宣称为硬件验收 PASS。

## 综合复核与残余（verification_review_and_summary）

本轮以当前签名全量 `results/20261226T051559Z-857184fd` 为唯一基线，不重跑仿真。`UTProject(action="inspect")` 显示盘点身份未变（`LoadUnitS4/LoadUnitS4.sv` SHA-256 `52714405...f343`，`LoadUnitS4/NewLoadUnit.scala` SHA-256 `02e66167...bf05`）；`receipt.json` 的 `source_after` 与当前 `env/`、`tests/`、`coverage.py`、`conftest.py`、规格与生成 DUT 文件逐一 SHA-256 相符，`UTProject(action="runs")` 的 `full_run` 指向该运行且 `delta_count=0`，因此复用已发布全量。

- **结构与关系审计**：对当前工件依次调用 `UTProject(action="audit", phase="groups")`、`checkpoints`、`refine` 均返回 `ok=true`；`line_map` 也返回 `ok=true`（`document_mode=derive`、`documents={}`，无启动时提供的可逐物理行审阅原始文档，按 `guide_doc/ut_stages.md` 不补造逐行映射）。`random`、`line_coverage`、`comprehensive` 审计均通过；`review` 审计在补记本条 `review` 后复核。结构证据通过只证明工件关联一致，不证明行为正确性。
- **需求与场景对账**：7 个 active 场景（S-VALID-TOGGLE、S-VALID-INDEP、S-PAYLOAD-DIRECTED、S-PAYLOAD-SWAP、S-PAYLOAD-SAMECYCLE、S-LEGAL-PORT-PRESSURE、S-OBS-EXPORT-MAP）在当前全量真实执行并逐字段比较同拍输入快照与 43 字段/301 bit 恒等；valid=0 仅比较 valid、payload 观察不计比较（R2 open）。完成义务由 `offered=accepted=observed=completed`、`outstanding=0`、`monitor_captures=count`、`scoreboard_failed=0` 结清；15 个环境/束/覆盖自检用例通过并验证负对照被拒绝。`S-PAYLOAD-VALID0`、`S-LEGAL-PRODUCER-CANDIDATE`、`S-OBS-UNEXPORTED` 保持 deferred/gap，`S-HANDSHAKE-NO-READY` 保持 out-of-domain，均未计入 PASS。
- **功能覆盖目标重查**：当前全量 `functional-coverage.json` 顶层 `coverage=100.0`、`covered=true`；4 个正式组 `LoadUnitS4.valid/payload/legal/obs_boundary` 均 `coverage=100.0`、`covered=true`、`goal_met=true`，样本数分别为 1281/53922/1281/55203。覆盖目标 100% 只对已声明 active 的端口压力/导出字段直通范围成立，不替代未确认规格项。
- **静态候选处置**：`docs/reviews/LoadUnitS4-static-review.md` 的 S-FIELDS-1、S-READY-1、S-CAUSE-1 均保持 `out-of-domain`（未导出 `LoadStageIO` 字段、always-ready 输出、`cause_7/cause_12` 无本层端口或观察路径），未改标 `rtl`，`docs/bugs/open` 与 `docs/bugs/closed` 无报告；当前全量中的导出端口比较不覆盖这些字段。
- **随机策略**：当前全量含 2 个 `@pytest.mark.random` 真实原生 DUT 节点（`tests/test_random.py::test_random_port_pressure_payloads`、`tests/test_random.py::test_random_distinct_payload_identity`），`declared_native_seed` 与 `receipt.json` 的 seed 336257 一致；其余 9 个场景 `not-applicable` 理由保持，随机审计通过。
- **原生覆盖审阅**：沿用当前全量审阅（line 5 点命中 3，2 个零点为测试封装 `LoadUnitS4_top.sv:197-198` 的 DPI-C finish glue 并判 `justified`；toggle 1208/1208=100%；branch `not_collected`），`line_coverage` 审计通过。
- **残余与退出区分**：自动汇总的 24 PASS 与四组功能覆盖达标结论，与未关闭的规格残余并不矛盾：前者只覆盖当前已声明的 active 端口压力/导出字段直通范围，后者（S-PAYLOAD-VALID0 的 R2 文档冲突、S-LEGAL-PRODUCER-CANDIDATE 的 REQ-LEGAL open、S-OBS-UNEXPORTED 的 OBS-19/OBS-21、S-HANDSHAKE-NO-READY 的 OBS-20，以及 R1 字段清单冲突、R3 无设计 owner 签核、R4 合法输入域未确认）保持未证明并需设计/上游负责人确认或父块承接，不能写成整个 LoadUnitS4 硬件验收 PASS，也不因工作流结束而豁免。
