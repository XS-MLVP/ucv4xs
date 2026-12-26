
# Uncache 分阶段复核证据

## 来源与范围

本文件记录 Uncache Toffee UT 各阶段的复核证据。当前阶段 17（generate_random_test_cases）复核见“阶段 17 约束随机复核”节与下方 `reviews.random`；此前阶段 15（refine_test_cases_based_on_functional_points）的复核保留在 `reviews.refine_tests`。依据 `ut_project/docs/spec/design/Uncache.md` 的 10 个行为族、14 条 requirement、14 个 checkpoint 与 `ut_project/docs/spec/verification/Uncache.md` 的 active 场景、独立判据和完成义务。当前输入盘点 documents 为空，全部 requirement 仍为 inferred/open，未升级为 confirmed。

当前签名全量：`results/20261225T131416Z-3340e1c2`（RunToffee 完整选择，seed=498874，full_selection=true，构建 DUTUncache build_id 3f6bd6e008f86fde8fa62acadeae3093b81d9624e16e33a5ce28af7adc38e1）。用例结果 80 PASS / 4 FAIL（含 8 个新增 random 节点全部 PASS）；4 个 FAIL 保留原始断言与失败证据，均为既有 open 问题报告对应的 DUT 行为候选（分类保留 unconfirmed，因 requirement basis 为 inferred）：

- `tests/test_scenarios.py::test_s_flush_tag_mismatch`（BUG-001-CASE-001，matchInvalid=1 时 forwardMask 仍为 255）
- `tests/test_scenarios.py::test_s_forward_tag_mismatch`（BUG-001-CASE-002，同上）
- `tests/test_scenarios.py::test_s_forward_s1kill`（BUG-002-CASE-001，s1Kill=1 未抑制 forwardMask）
- `tests/test_scenarios.py::test_s_wfi_pending`（BUG-003-CASE-001，waitReturn 未结清时 wfiSafe 提前置 1）

功能覆盖报告（`results/20261225T125350Z-655dcd93/functional-coverage.json`）显示总覆盖率 100%，12 个正式组全部 covered=true、goal_met=true：uncache.buffer.accept、uncache.buffer.merge、uncache.buffer.idresp、uncache.tl.issue、uncache.outstanding、uncache.tl.resp、uncache.lsq.resp、uncache.flush.trigger、uncache.flush.lifecycle、uncache.forward、uncache.wfi、uncache.reri。无缺失报告、未达目标组、非法命中或未采集项。

本轮按功能点复核并补齐的内容：

1. 逐场景复核 active 场景与测试映射：S-ACCEPT-SINGLE、S-TLRESP-DATA-NORMAL 由 `tests/test_api_basic.py` 两个 API 用例覆盖；其余 active 场景各自由 `tests/test_scenarios.py` 对应用例覆盖；新增 `test_idresp_mid_range_extremes` 补充 S-IDRESP-ALLOC-MERGE 的 mid=0/127 极值。deferred/gap（S-IDRESP-NC-GAP、S-LSQRESP-FIELDS-GAP、S-RESET-IDLE/INFLIGHT/REQVALID、S-LEGAL-BOUNDARY）与 out-of-domain（S-TLRESP-OOD-SOURCE、S-LEGAL-OOD-ISOLATED）未计入通过。
2. 修正采样而非放宽判据：`model.py` 在 skid/e0 评估拍（含空 skid 透明直通）按独立条目模型采样 buffer.merge decision/relation/mask_union，补齐同块不兼容/非连续并集/waitReturn 冲突拒绝与同拍 A 争用分配 waitSame；forward 采样按独立条目状态计算 match_kind（miss/hit_inflight/hit_wait_return/hit_mixed），并按 paddr[3] 低/高半区修正 mask_span；补充 forward tag mismatch 在非空缓冲触发排空与空缓冲不触发排空的 flush.trigger 采样，以及排空后 recovered/accepting 的 flush.lifecycle 采样。
3. 修正不可达覆盖 bin（依据写入 verification 规格“功能覆盖模型修订”节）：移除 forward.match_kind 的单独 hit_wait_same（waitSame 新条目必与同块 inflight 旧条目同时匹配，已由 hit_mixed 覆盖）；移除 reri.paddr_align 的 misaligned（Q-RERI 要求 64 字节对齐，由模型 reri_error_paddr 断言直接检查，非可达覆盖目标）。未删除场景、未降低 goal、未缩小交叉。
4. 合法激励补充（均带独立 expected 与字段比较，未改动原有 FAIL 断言）：`test_s_merge_incompatible` 覆盖非连续并集 0x05 与属性不兼容拒绝；`test_s_merge_busy_alloc_waitsame` 覆盖 waitReturn 冲突拒绝与同拍 A 发送争用；`test_s_issue_fields` 增加 store 单字节 mask=0x01（size=0）；`test_s_flush_explicit` 的恢复探针改为 store 以覆盖 store 背压；`test_s_forward_miss` 增加 port 1/2 代表样本；`test_idresp_mid_range_extremes` 覆盖 mid=0/127。
5. 断言与完成义务复核：各用例仍以接受握手为接受事件、逐身份核对 idResp mid/sid/is2lq 与后续 resp.id，逐条目核对 TL A 字段、D 响应归属、LSQ resp 字段与 error/nderr 真值表，并在 `finish` 校验 pending/entries/inflight 为空且 accepted=idresp=alloc+merge、alloc=resp；原有 4 个 FAIL 仍按原断言失败，未被采样修正掩盖。

仍未验证 / 未确认项（保持 open/inferred，不计通过）：Q-DUT-IDENTITY 的来源为 inferred；Q-LEGAL 生产者合法域 open（S-LEGAL-BOUNDARY、S-LEGAL-OOD-ISOLATED）；Q-RESET 复位作用域/在途取消/复位期 req.valid open（S-RESET-IDLE/INFLIGHT/REQVALID）；OBS-IDRESP-NC 与 OBS-RESP-FIELDS 观察缺口（S-IDRESP-NC-GAP、S-LSQRESP-FIELDS-GAP）；OBS-IS2LQ-ENC、OBS-RESET-PAYLOAD、OBS-DIFFTEST、OBS-ASSERT；父级承接的 RERI 消费、WFI 顶层控制、flush 全局重定向、TL 下游响应合法性、loadunit 消费时序与 difftest 事件。4 个 FAIL 的根因确认与设计修复需外部合同/设计侧处理。

## 阶段 19 综合复核

本节对应当前阶段 19（verification_review_and_summary）复核，当前签名全量更新为 `results/20261225T135011Z-929fa5f5`（order 193，full_selection=true，seed=498874，构建 DUTUncache build_id 3f6bd6e008f86fde8fa62acadeae3093b81d9624e16e33a5ce28af7adc38e1；87 个节点 83 PASS / 4 FAIL，coverage_complete=true）。上文阶段 17 节引用的 `results/20261225T131416Z-3340e1c2` 为其历史运行原件，保持不改绑；当前全量已包含后续新增用例并保留相同的 4 个原始 FAIL。

本轮按全量范围复核（结构化记录见下方 `reviews.review`）：

- groups / checkpoints / refine / line_map / random / coverage_groups / coverage_points / coverage_checks / static 审计均通过。
- 功能覆盖：`results/20261225T135011Z-929fa5f5/functional-coverage.json` 顶层 coverage=100.0、covered=true，12 个正式组全部 covered=true、goal_met=true，illegal_policy=raise、gated=0。
- 原生覆盖审阅：line/branch/toggle 有效覆盖率均为 100%（86 line、2 branch、18 toggle justified），无未审阅零点或必验 gap；审阅绑定当前全量。
- 4 个 FAIL 与对应既有 open/unconfirmed 缺陷报告保持原断言：test_s_flush_tag_mismatch、test_s_forward_tag_mismatch、test_s_forward_s1kill、test_s_wfi_pending；已按当前全量补发当前运行的 CASE 报告（BUG-001-CASE-003、BUG-001-CASE-004、BUG-002-CASE-002、BUG-003-CASE-002），历史报告不覆盖不改绑。
- 残余保持：14 条 requirement 全为 inferred/open（无 confirmed 独立输入文档）；S-RESET-*、S-LEGAL-*、S-TLRESP-OOD-SOURCE 与两个观察缺口 S-IDRESP-NC-GAP/S-LSQRESP-FIELDS-GAP 保持 deferred/gap/out-of-domain；父级承接行为不由本层证明。
- 冲突披露：`docs/README.md` 与 `docs/delivery-summary.json` 仍指向较早全量 `results/20261225T131416Z-3340e1c2`（并显示 native coverage review invalid 与 current-run issue record count 0），与当前全量 135011Z 的功能覆盖 100%、line_coverage 审计 met 及新发布当前运行 CASE 不一致；须在 Bug 归档阶段以当前全量重新生成 summary 并核对。该冲突两侧证据均保留，不以 Check 通过替代原任务退出条件。

## 阶段 17 约束随机复核

本轮按验证规格逐场景判断随机是否增加输入、历史或组合空间，结果记录在下方 `reviews.random.strategies`。8 个场景判定为 `tested`，新增 `tests/test_random_scenarios.py` 中 8 个带 `@pytest.mark.random` 的真实 DUT 节点（merge 兼容/不兼容、idResp 分配合并、TL A 字段、并发 outstanding、LSQ resp 背压、forward 跨窗口/部分命中）。随机生成器与原生 fixture 共用 pytest 选项 `toffee_ut_seed`：`conftest.py` 的 `native_dut` 将同一值传入 `DUTUncache(["+verilator+seed+{seed}"])` 并登记 `toffee_ut_seed` 属性，随机用例读取该选项作为 `random.Random` 种子并断言声明值等于请求值。

其余 30 个场景判定为 `not-applicable` 并在策略条目给出理由：静态身份检查、可穷举的有限真值表/状态机/固定容量边界、已由定向用例隔离的已知缺陷触发条件，以及 Q-RESET/Q-LEGAL 未确认与观察缺口/域外场景（随机不能补造独立合同或观察通道）。

定向执行（seed=498874）`results/20261225T131351Z-67f7c5a5`：8/8 PASS，cases.json 中 8 个节点均为 `roles=["random"]`、原生 DUTUncache、`declared_native_seed=498874`。随后合批发布当前签名全量 `results/20261225T131416Z-3340e1c2`（full_selection=true，seed=498874，构建 3f6bd6e008f86fde8fa62acadeae3093b81d9624e16e33a5ce28af7adc38e1）：80 PASS / 4 FAIL，8 个随机节点全部 PASS，原 4 个 FAIL（test_s_flush_tag_mismatch、test_s_forward_tag_mismatch、test_s_forward_s1kill、test_s_wfi_pending）保持原断言与既有 BUG 报告，未被随机替代或放宽。随机未暴露新的真实 FAIL。

```yaml
kind: stage_evidence
dut: Uncache
reviews:
  refine_tests:
    run: results/20261225T125350Z-655dcd93
    observation: "复核当前签名全量 72 PASS/4 FAIL：4 个 FAIL 保留原断言（test_s_flush_tag_mismatch、test_s_forward_tag_mismatch、test_s_forward_s1kill、test_s_wfi_pending），未删断言或放宽判据；功能覆盖 12 个正式组全部 100% covered/goal_met。逐 active 场景核对合法刺激、独立 expected、字段比较与完成义务（idResp/resp/A/D 对账、finish 清空与计数守恒）；修正 skid/e0 采样拍、forward match_kind/mask_span、flush tag-mismatch/空缓冲与恢复采样，并依据 verification 规格移除 hit_wait_same 与 misaligned 两个不可达 bin。新增/扩展合法用例覆盖 mid 极值、store 单字节与背压、非连续并集拒绝、waitReturn 拒绝、同拍 A 争用与 forward port 1/2。"
    source: ut_project/docs/spec/verification/Uncache.md
    next_action: "后续原生覆盖阶段继续按当前签名全量审阅 line/branch/toggle 零点；inferred/open requirement 与 4 个 FAIL 的根因/修复需外部独立合同与设计侧处理，保持不计通过。"
  random:
    source: ut_project/docs/spec/verification/Uncache.md
    observation: 按验证规格逐场景评估随机对输入/历史/组合空间的增量：8 个场景用 @pytest.mark.random 真实 DUT 节点定向并纳入当前签名全量 results/20261225T131416Z-3340e1c2（seed=498874，80
      PASS/4 FAIL，8 个随机节点 PASS）；其余 30 个场景因静态、有限可穷举、已知缺陷定向边界、deferred/open 合同或域外而不适用。fixture 将同一 toffee_ut_seed 传入 DUTUncache
      并登记属性，随机 RNG 使用该值。
    next_action: 后续原生覆盖阶段按新全量审阅 line/branch/toggle 零点；随机未新增真实 FAIL，原 4 个 open/unconfirmed FAIL 与 deferred/out-of-domain 残余保持不变。
    strategies:
    - scenario: S-MERGE-COMPAT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_merge_compat
    - scenario: S-MERGE-INCOMPATIBLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_merge_incompatible
    - scenario: S-IDRESP-ALLOC-MERGE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_idresp_alloc_merge
    - scenario: S-ISSUE-FIELDS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_issue_fields
    - scenario: S-OUTSTANDING-CONCURRENT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_outstanding_concurrent
    - scenario: S-LSQRESP-ORDER-BACKPRESSURE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_lsqresp_backpressure
    - scenario: S-FORWARD-CROSS-MASK
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_forward_cross_mask
    - scenario: S-FORWARD-HIT-PARTIAL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_forward_hit_partial
    - scenario: S-DUT-IDENTITY
      status: not-applicable
      reason: 静态身份/顶层/绑定/入口/RTL 指纹核对无动态输入、历史或组合空间；随机不增加任何可区分样本。
    - scenario: S-ACCEPT-SINGLE
      status: not-applicable
      reason: 单笔最小合法请求的接受、idResp 与 resp 映射是确定性两段流程，API 用例已逐字段比较；随机字段取值不产生新的接受或响应结果域。
    - scenario: S-ACCEPT-SKID-BACKPRESSURE
      status: not-applicable
      reason: skid 容量固定为 1、条目容量固定为 16；定向用例已构造满容量与背压下保持第二笔请求的边界，随机请求字段不改变 ready 门控状态。
    - scenario: S-ACCEPT-CONFLICT-REJECT
      status: not-applicable
      reason: 同块冲突拒绝是有限的 e0 合并判定边界；定向用例覆盖 inflight 冲突、不同块对照与释放后重送，属性/掩码冲突已在随机 S-MERGE-INCOMPATIBLE 中变化，无新增接受域。
    - scenario: S-MERGE-BUSY-ALLOC-WAITSAME
      status: not-applicable
      reason: 忙碌状态空间是有限三态（inflight、waitReturn、同拍 A 发送）；定向用例已逐一枚举并配对检查 waitSame 分配与解除，随机字段不增加状态转移域。
    - scenario: S-ISSUE-SAME-BLOCK-WAIT
      status: not-applicable
      reason: 同块等待/解除是确定性的两条目依赖序列；定向用例已检查 D 响应前 A 发出为 0、之后恰为 1，随机数据或地址不产生新的等待状态。
    - scenario: S-ISSUE-STATE-EXCLUDE
      status: not-applicable
      reason: inflight/waitSame/waitReturn 三态排除与正对照是有限状态集合；定向用例已逐一检查不重发，随机激励不增加排除状态域。
    - scenario: S-OUTSTANDING-SERIAL
      status: not-applicable
      reason: 串行模式约束在途数至多为 1，是结构性有限状态；定向用例已覆盖顺序完成与在途计数，随机时延/字段不增加串行规则（并发模式由随机 S-OUTSTANDING-CONCURRENT 覆盖）。
    - scenario: S-TLRESP-DATA-NORMAL
      status: not-applicable
      reason: load 更新 data、store 保持自身 data 是两情形确定性规则；定向 API/场景用例已逐字段比较，随机数据值不产生新的结果域。
    - scenario: S-TLRESP-ERRORS
      status: not-applicable
      reason: denied/corrupt × load/store 是 2×4 真值表，定向用例已全枚举 8 组合并检查 error/nderr；随机不增加错误结果域。
    - scenario: S-TLRESP-WAITSAME-CLEAR
      status: not-applicable
      reason: D 响应清除同块 waitSame 是单拍确定性转移；定向用例已覆盖正常/异常响应与前后发出次数，随机字段不增加转移状态。
    - scenario: S-LSQRESP-REUSE
      status: not-applicable
      reason: 释放后 sid 复用与 flush_empty 占用条件是确定性检查；定向用例已覆盖释放前后与 empty 对照，随机不增加复用规则。
    - scenario: S-FLUSH-EXPLICIT
      status: not-applicable
      reason: 显式 flush 排空是确定性序列（停止新输入、结清已接受条目、empty 后恢复）；定向用例覆盖 skid 与条目及恢复流程，随机时序不增加协议义务。
    - scenario: S-FLUSH-TAG-MISMATCH
      status: not-applicable
      reason: tag mismatch 是确定性边界且已由定向用例隔离为已知 open BUG-001-CASE-001；随机只会重复同一触发条件，不能替代独立预期或关键定向复现。
    - scenario: S-FORWARD-MISS
      status: not-applicable
      reason: 无匹配 forward 的 mask=0、matchInvalid=0 是确定性结果；定向用例已覆盖端口 0/1/2 与有 store 不同块的 miss，随机地址不增加 miss 结果域。
    - scenario: S-FORWARD-TAG-MISMATCH
      status: not-applicable
      reason: tag mismatch 是确定性边界且已由定向用例隔离为已知 open BUG-001-CASE-002；随机只会重复同一触发条件。
    - scenario: S-FORWARD-S1KILL
      status: not-applicable
      reason: s1Kill 抑制是确定性边界且已由定向用例隔离为已知 open BUG-002-CASE-001；随机只会重复同一触发条件。
    - scenario: S-WFI-IDLE
      status: not-applicable
      reason: 空闲 WFI 是一拍寄存电平函数，无输入/历史组合空间；定向用例已检查延迟、保持与无 A/D/resp 副作用。
    - scenario: S-WFI-PENDING
      status: not-applicable
      reason: pending 状态 WFI 是有限状态核对（未发出、inflight、waitReturn、结清），定向用例已逐阶段检查且关联已知 open BUG-003-CASE-001；随机时序不能替代定向状态检查。
    - scenario: S-WFI-RELEASE
      status: not-applicable
      reason: wfiReq 拉低/重新拉高是确定性一拍寄存序列；定向用例已检查清除与再次置位及无副作用。
    - scenario: S-RERI-STORE-ERROR
      status: not-applicable
      reason: store 异常 RERI 是 3 个 denied/corrupt 组合与 64 字节对齐的有限真值表；定向用例已全枚举并检查同拍字段，随机数据/地址不增加编码域。
    - scenario: S-RERI-NO-EVENT
      status: not-applicable
      reason: 正常 store 与 load 全组合不产生 RERI 是有限负对照集合；定向用例已逐一枚举并与异常 store 正对照配对。
    - scenario: S-IDRESP-NC-GAP
      status: not-applicable
      reason: deferred 观察缺口 OBS-IDRESP-NC：生成 RTL 未导出 idResp.nc 且缺少独立消费者合同；随机无法创建可观察比较通道，待外部合同与观察路径补齐后再评估。
    - scenario: S-LSQRESP-FIELDS-GAP
      status: not-applicable
      reason: deferred 观察缺口 OBS-RESP-FIELDS：nc/miss/replay/tag_error 未导出且无独立消费者合同；随机无法观察这些字段。
    - scenario: S-RESET-IDLE
      status: not-applicable
      reason: deferred（Q-RESET open）：复位作用域/释放相位/释放后首拍受理条件无独立合同；随机复位时序不能提供缺失的正确性预期。
    - scenario: S-RESET-INFLIGHT
      status: not-applicable
      reason: deferred（Q-RESET open）：在途/已接受请求复位取消或保留语义未确认；随机复位时序无法定义 expected。
    - scenario: S-RESET-REQVALID
      status: not-applicable
      reason: deferred（Q-RESET/Q-LEGAL open）：复位期 req.valid 合法前提未确认；随机不得扩张到未确认合法域。
    - scenario: S-LEGAL-BOUNDARY
      status: not-applicable
      reason: deferred（Q-LEGAL open）：LSQ cmd/mask/地址、TL D source 与 forward 时序生产者合同缺失；随机无法在未确认合法域上建立独立判据。
    - scenario: S-TLRESP-OOD-SOURCE
      status: not-applicable
      reason: out-of-domain（Q-LEGAL open）：非在途 source 的 D 响应不在候选合法域；随机不得把域外输入变成功能反例或通过依据。
    - scenario: S-LEGAL-OOD-ISOLATED
      status: not-applicable
      reason: out-of-domain（Q-LEGAL open）：非 XRD/XWR cmd、非连续对齐 mask、非在途 source、复位期 req.valid 仅为隔离观察；随机不得为覆盖命中扩大合法激励。
  line_coverage:
    run: results/20261225T135011Z-929fa5f5
    source: ut_project/docs/spec/verification/Uncache.md
    observation: 'Re-reviewed all current full-run line/branch/toggle zero points (86 line, 2 branch, 18 toggle) for build 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1:
      classified as (a) ENABLE_INITIAL_REG_ initial-block reset prologue unreachable because reset=0 at t=0 (skidBufferConnect_1.sv:129-130,
      Uncache.sv:4256-4339), (b) generated wrapper DPI-C finish hook (Uncache_top.sv:343-344), (c) 64-byte-aligned constant errorPaddr[4]=0
      (Uncache.sv:205, Uncache_top.sv:162), (d) legal-cmd-domain constant cmd[4:1]=0 (Uncache.sv toggle lines 262-343). No mandatory
      coverage gap remains; functional reset path and all legal stimulus are covered by existing scenarios.'
    next_action: Keep justified dispositions while build/init config and candidate legal cmd domain are unchanged; if ENABLE_INITIAL_REG_/reset
      timing, wrapper, alignment contract or legal cmd domain changes, re-review these points. No new simulation required for
      this review-only update.
    uncovered:
    - metric: branch
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/Uncache/skidBufferConnect_1.sv
      line: 129
      group:
        scope: source-line
      status: justified
      reason: Verilator/firrtl random register-init prologue in `ifdef ENABLE_INITIAL_REG_` initial block (skidBufferConnect_1.sv:105-135)
        runs once at t=0; env/drivers.py ResetDriver asserts reset only on a later falling clock edge, so reset=0 at t=0 and this
        `if (reset)` branch is unreachable. Functional reset of occupied_state is the async reset always block (covered by reset
        scenarios); this init-only assignment is not functional RTL behavior.
    - metric: branch
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4256
      group:
        scope: source-line
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/Uncache/skidBufferConnect_1.sv
      line: 130
      status: justified
      reason: Verilator/firrtl random register-init prologue in `ifdef ENABLE_INITIAL_REG_` initial block (skidBufferConnect_1.sv:105-135)
        runs once at t=0; env/drivers.py ResetDriver asserts reset only on a later falling clock edge, so reset=0 at t=0 and this
        `if (reset)` branch is unreachable. Functional reset of occupied_state is the async reset always block (covered by reset
        scenarios); this init-only assignment is not functional RTL behavior.
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4257
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4258
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4259
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4260
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4261
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4262
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4263
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4264
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4265
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4266
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4267
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4268
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4269
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4270
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4271
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4272
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4273
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4274
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4275
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4276
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4277
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4278
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4279
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4280
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4281
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4282
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4283
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4284
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4285
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4286
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4287
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4288
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4289
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4290
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4291
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4292
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4293
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4294
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4295
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4296
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4297
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4298
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4299
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4300
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4301
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4302
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4303
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4304
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4305
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4306
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4307
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4308
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4309
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4310
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4311
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4312
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4313
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4314
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4315
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4316
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4317
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4318
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4319
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4320
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4321
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4322
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4323
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4324
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4325
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4326
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4327
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4328
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4329
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4330
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4331
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4332
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4333
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4334
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4335
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4336
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4337
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4338
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 4339
      status: justified
      reason: 'Same `ifdef ENABLE_INITIAL_REG_` initial-block reset prologue (Uncache.sv:4230-4345): at t=0 reset=0 (env/drivers.py
        ResetDriver drives reset high on a later falling clock edge), so the initial-block `if (reset)` branch and these states_*/uState/noPending_*/do_uarch_drain/io_wfi_wfiSafe_last_REG
        reset assignments never execute. Functional async reset lives in the always block Uncache.sv:3458-3543 and is exercised
        by reset scenarios; this is simulation init-only prologue, not functional RTL behavior.'
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache_top.sv
      line: 343
      status: justified
      reason: Uncache_top.sv is a BuildToffeeDUT-generated simulation wrapper (contains $dumpfile and `export "DPI-C" function
        finish_PfBDHOpVzt7`), not source DUT RTL (source is Uncache/Uncache.sv). Lines 343-344 are the body ($finish) of that
        harness DPI-C finish hook; tests terminate through the Toffee/Verilator runtime and never invoke it. Harness-generated
        code, not a DUT functional obligation.
    - metric: line
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache_top.sv
      line: 344
      status: justified
      reason: Uncache_top.sv is a BuildToffeeDUT-generated simulation wrapper (contains $dumpfile and `export "DPI-C" function
        finish_PfBDHOpVzt7`), not source DUT RTL (source is Uncache/Uncache.sv). Lines 343-344 are the body ($finish) of that
        harness DPI-C finish hook; tests terminate through the Toffee/Verilator runtime and never invoke it. Harness-generated
        code, not a DUT functional obligation.
    - metric: toggle
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 205
      group:
        scope: source-line
      status: justified
      reason: 'io_reriError_bits_errorPaddr[4] is assigned `{_GEN_2[source][47:6], 6''h0}` at Uncache.sv:4507-4508: the low 6
        bits are hardwired to 0 by the Q-RERI 64-byte alignment contract, so bit 4 is constant 0 and never toggles. Structural
        constant, not a missing test.'
    - metric: toggle
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 262
      group:
        scope: source-line
      status: justified
      reason: Candidate legal cmd domain is only XRD=0/XWR=1 (transactions.py is_legal_cmd; verification spec S-LEGAL-OOD-ISOLATED
        treats non-XRD/XWR cmd as out-of-domain), so entries_N_cmd[4:1] is constant 0 under all legal stimulus. The few observed
        cmd[4:1] toggles come solely from the t=0 `ENABLE_INITIAL_REG_` random register init (e.g. Uncache.sv:3738), not functional
        activity. Legal-domain constant bits, not missing tests.
    - metric: toggle
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 271
      group:
        scope: source-line
      status: justified
      reason: Candidate legal cmd domain is only XRD=0/XWR=1 (transactions.py is_legal_cmd; verification spec S-LEGAL-OOD-ISOLATED
        treats non-XRD/XWR cmd as out-of-domain), so entries_N_cmd[4:1] is constant 0 under all legal stimulus. The few observed
        cmd[4:1] toggles come solely from the t=0 `ENABLE_INITIAL_REG_` random register init (e.g. Uncache.sv:3738), not functional
        activity. Legal-domain constant bits, not missing tests.
    - metric: toggle
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 280
      group:
        scope: source-line
      status: justified
      reason: Candidate legal cmd domain is only XRD=0/XWR=1 (transactions.py is_legal_cmd; verification spec S-LEGAL-OOD-ISOLATED
        treats non-XRD/XWR cmd as out-of-domain), so entries_N_cmd[4:1] is constant 0 under all legal stimulus. The few observed
        cmd[4:1] toggles come solely from the t=0 `ENABLE_INITIAL_REG_` random register init (e.g. Uncache.sv:3738), not functional
        activity. Legal-domain constant bits, not missing tests.
    - metric: toggle
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 289
      group:
        scope: source-line
      status: justified
      reason: Candidate legal cmd domain is only XRD=0/XWR=1 (transactions.py is_legal_cmd; verification spec S-LEGAL-OOD-ISOLATED
        treats non-XRD/XWR cmd as out-of-domain), so entries_N_cmd[4:1] is constant 0 under all legal stimulus. The few observed
        cmd[4:1] toggles come solely from the t=0 `ENABLE_INITIAL_REG_` random register init (e.g. Uncache.sv:3738), not functional
        activity. Legal-domain constant bits, not missing tests.
    - metric: toggle
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 298
      group:
        scope: source-line
      status: justified
      reason: Candidate legal cmd domain is only XRD=0/XWR=1 (transactions.py is_legal_cmd; verification spec S-LEGAL-OOD-ISOLATED
        treats non-XRD/XWR cmd as out-of-domain), so entries_N_cmd[4:1] is constant 0 under all legal stimulus. The few observed
        cmd[4:1] toggles come solely from the t=0 `ENABLE_INITIAL_REG_` random register init (e.g. Uncache.sv:3738), not functional
        activity. Legal-domain constant bits, not missing tests.
    - metric: toggle
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 307
      group:
        scope: source-line
      status: justified
      reason: Candidate legal cmd domain is only XRD=0/XWR=1 (transactions.py is_legal_cmd; verification spec S-LEGAL-OOD-ISOLATED
        treats non-XRD/XWR cmd as out-of-domain), so entries_N_cmd[4:1] is constant 0 under all legal stimulus. The few observed
        cmd[4:1] toggles come solely from the t=0 `ENABLE_INITIAL_REG_` random register init (e.g. Uncache.sv:3738), not functional
        activity. Legal-domain constant bits, not missing tests.
    - metric: toggle
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 316
      group:
        scope: source-line
      status: justified
      reason: Candidate legal cmd domain is only XRD=0/XWR=1 (transactions.py is_legal_cmd; verification spec S-LEGAL-OOD-ISOLATED
        treats non-XRD/XWR cmd as out-of-domain), so entries_N_cmd[4:1] is constant 0 under all legal stimulus. The few observed
        cmd[4:1] toggles come solely from the t=0 `ENABLE_INITIAL_REG_` random register init (e.g. Uncache.sv:3738), not functional
        activity. Legal-domain constant bits, not missing tests.
    - metric: toggle
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 325
      group:
        scope: source-line
      status: justified
      reason: Candidate legal cmd domain is only XRD=0/XWR=1 (transactions.py is_legal_cmd; verification spec S-LEGAL-OOD-ISOLATED
        treats non-XRD/XWR cmd as out-of-domain), so entries_N_cmd[4:1] is constant 0 under all legal stimulus. The few observed
        cmd[4:1] toggles come solely from the t=0 `ENABLE_INITIAL_REG_` random register init (e.g. Uncache.sv:3738), not functional
        activity. Legal-domain constant bits, not missing tests.
    - metric: toggle
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 334
      group:
        scope: source-line
      status: justified
      reason: Candidate legal cmd domain is only XRD=0/XWR=1 (transactions.py is_legal_cmd; verification spec S-LEGAL-OOD-ISOLATED
        treats non-XRD/XWR cmd as out-of-domain), so entries_N_cmd[4:1] is constant 0 under all legal stimulus. The few observed
        cmd[4:1] toggles come solely from the t=0 `ENABLE_INITIAL_REG_` random register init (e.g. Uncache.sv:3738), not functional
        activity. Legal-domain constant bits, not missing tests.
    - metric: toggle
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache.sv
      line: 343
      group:
        scope: source-line
      status: justified
      reason: Candidate legal cmd domain is only XRD=0/XWR=1 (transactions.py is_legal_cmd; verification spec S-LEGAL-OOD-ISOLATED
        treats non-XRD/XWR cmd as out-of-domain), so entries_N_cmd[4:1] is constant 0 under all legal stimulus. The few observed
        cmd[4:1] toggles come solely from the t=0 `ENABLE_INITIAL_REG_` random register init (e.g. Uncache.sv:3738), not functional
        activity. Legal-domain constant bits, not missing tests.
    - metric: toggle
      build: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
      source: /home/piyan/XS/workspace/output/task-000013/workspace/ut_project/dut/Uncache/Uncache_top.sv
      line: 162
      group:
        scope: source-line
      status: justified
      reason: Uncache_top.sv:162 is the wrapper-side port declaration for the same io_reriError_bits_errorPaddr[4] net, driven
        by Uncache.sv:4507-4508 `{..., 6'h0}` (64-byte alignment, bit4 constant 0), so it never toggles. Same structural constant
        as Uncache.sv:205.
  review:
    run: results/20261225T135011Z-929fa5f5
    source: ut_project/docs/spec/verification/Uncache.md#退出与残余
    observation: 对当前签名全量 results/20261225T135011Z-929fa5f5（order 193，full_selection=true，seed=498874，构建 DUTUncache build_id
      3f6bd6e008f86fde8fa62acadeae3093b81d9624e16e33a5ce28af7adc38e1）复核：87 个节点 83 PASS / 4 FAIL，coverage_complete=true；功能覆盖报告
      results/20261225T135011Z-929fa5f5/functional-coverage.json 顶层 coverage=100.0、covered=true，12 个正式组（uncache.buffer.accept/merge/idresp、uncache.tl.issue、uncache.outstanding、uncache.tl.resp、uncache.lsq.resp、uncache.flush.trigger/lifecycle、uncache.forward、uncache.wfi、uncache.reri）全部
      covered=true、goal_met=true、illegal_policy=raise、gated=0。原生覆盖审计（UTProject audit line_coverage）line 1095/1095 有效 100%（86
      justified）、branch 284/284 有效 100%（2 justified）、toggle 10699/10699 有效 100%（18 justified），无未审阅或必验 gap；审阅仍绑定当前全量。groups/checkpoints/refine/line_map/random/coverage_groups/coverage_points/coverage_checks/static
      审计均通过。4 个 FAIL 保持原断言：test_s_flush_tag_mismatch、test_s_forward_tag_mismatch、test_s_forward_s1kill、test_s_wfi_pending，对应既有
      docs/bugs/open 中 BUG-001-CASE-001/002、BUG-002-CASE-001、BUG-003-CASE-001（均 unconfirmed，因 requirement basis 为 inferred）；未删断言或降低判据。残余：14
      条 requirement 全部 inferred/open（无 confirmed 独立输入文档）；Q-RESET（S-RESET-IDLE/INFLIGHT/REQVALID）、Q-LEGAL（S-LEGAL-BOUNDARY）、S-TLRESP-OOD-SOURCE、S-LEGAL-OOD-ISOLATED
      保持 deferred/out-of-domain；OBS-IDRESP-NC（S-IDRESP-NC-GAP）与 OBS-RESP-FIELDS（S-LSQRESP-FIELDS-GAP）观察缺口保持 gap；父级承接 RERI/WFI/flush/TL/loadunit/difftest
      不在本层证明。冲突披露：docs/README.md 与 docs/delivery-summary.json 仍为较早全量 results/20261225T131416Z-3340e1c2（80 PASS/4 FAIL，native
      coverage review invalid，current-run issue record count 0），与当前全量 135011Z 的功能覆盖 100% 及 line_coverage 审计 met 不一致；且 comprehensive/final
      审计当前报告 4 个失败节点在 docs/bugs/open 中未对当前运行分类（历史 CASE 报告绑定原 run 且不可改绑/覆盖），需在 Bug 归档阶段按当前全量发布/核对 issue 记录并重新生成 summary；两侧证据均保留。
    next_action: 在 Bug 归档阶段以当前签名全量 135011Z 重新生成 summary，并为 4 个失败节点补齐当前运行的 issue 分类记录（保留历史 CASE 原件不改绑）；向接口/设计负责人取得 Q-RESET、Q-LEGAL、Q-FORWARD、Q-WFI、Q-FLUSH、OBS-IDRESP-NC、OBS-RESP-FIELDS
      等独立合同/观察通道后关闭对应残余与 open/unconfirmed 缺陷。RTL/测试/模型/覆盖定义或构建输入不变时可复用当前完整运行，否则按既有配方重建并重跑完整选择。
```
