
# UnalignQueue stage_evidence

```yaml
kind: stage_evidence
dut: "UnalignQueue"
reviews:
  refine_tests:
    run: results/20261225T182137Z-6013018a
    source: ut_project/docs/spec/verification/UnalignQueue.md
    observation: 按功能点反查 11 behavior_groups/13 requirements/13 checkpoints 与 28 active 场景到真实 DUT 节点、合法输入、唯一 monitor/checker 消费路径及独立输入历史
      oracle：当前签名全量 results/20261225T182137Z-6013018a（full_selection=true, seed=969254）核查 45/45 PASS（0 FAIL/0 uncertain；13 selftest
      + 32 functional）与 11 组功能覆盖 100%/covered=true。28 个 active 场景在 cases.json 中均有带 @pytest.mark.scenario 标签的 passed call 节点。原
      5 组缺口已处置：(1) admit 补 dual_valid_diff_sq_lane0_accept 镜像用例与 redirect 拍两路合法 valid 请求阻断采样（S-REDIRECT-ZERO-AND-BLOCK，env.redirect
      支持并发 LaneSample）；(2) forward 在 aborting reset 快照采样 cleared_by_reset（前态槽清空经 forwardValid=0 比较确认）；(3) redirect 改为同拍多标签分类（equal_cutoff/older_prefix_survives/younger_suffix_cancelled/consume_with_cancel/consecutive/boundary），并在
      S-REDIRECT-CONSECUTIVE 以 committed 前缀为空（head_committed=False）的合法 cancel_count=2 用例覆盖两项未提交后缀回退；(4) reset 在 1/2 在途、背压、回绕状态逐类采样，新增
      S-RESET-INFLIGHT 的单在途与回绕双在途复位，并在 reset 后首个比较周期核对 no_old_identity_after_reset；reset 不计消费、新 UID 接受消费仍由独立账本逐拍比较；(5) concurrent
      不再由 accept/consume 单标签遮蔽 wrap_round 与 drained_empty，每类均基于同拍比较后的账本采样。断言与完成义务复核：所有场景经 checker 逐拍比较 ready/valid/paddr/sqIdx/forwardValid/forwardEntries，finish
      要求全部 UID 结清（取消项同槽新 UID 消费见证、reset 中止与新 UID 消费）；未删断言、未降 goal/删 bin。阶段17 修改 conftest 种子接线与随机测试后已按当前签名全量复核受影响范围，未发现断言或完成义务退化，本次仅更新运行引用，不重跑仿真。
    next_action: 保留残余：全部要求/场景 oracle 仍为 inferred（document_mode=derive 无启动捕获独立规格，next_action 请设计负责人提供）；UQ-EXIT-SCOPE/UQ-SOURCE-VERSION
      保持 open，S-EXCLUDED-ADMIT/S-EXCLUDED-REDIRECT-COMMITTED/S-UPPER-SECOND-PAGE/S-UNALLOCATED-NA 及 deferred 场景未由本层仿真闭合；cancel_count=2
      依赖 committed 前缀为空（head_committed=False）的 inferred 合法域解释，需设计负责人确认 committed-prefix 合同；原生覆盖、随机与最终交付复核由后续阶段按当前签名全量继续处理。
  random:
    source: ut_project/docs/spec/verification/UnalignQueue.md#8-场景与行为矩阵
    observation: 逐场景评估 34 个已声明场景：仅 S-CONCURRENT-RANDOM 增加高维合法输入/历史组合空间，其余定向穷举/边界或 illegal/out-of-domain/deferred 场景不适用。定向执行
      tests/test_scenario_templates.py::test_scenario_concurrent_random（@pytest.mark.random, seed=969254）于 results/20261225T182125Z-89d4f2ba
      PASS，随后全量 results/20261225T182137Z-6013018a（full_selection=true, seed=969254）45 PASS/0 FAIL，functional coverage 100%/covered=true；该节点在回执中
      roles=[random]、真实 native DUT DUTUnalignQueue、requested_seed=969254 且 declared_native_seed=969254。核对并修正种子接线：conftest.py
      在 ToffeeUT runner 提供 --toffee-ut-cases 时读取 --toffee-ut-seed 作为请求种子并写入 toffee_ut_seed 元数据，同时 xspcomm.XSeed(seed) 与 env.seed
      使用同一值；随机测试由 env.seed 派生 2 个可复现子种子，未删除断言、未放宽 expected 或改成自检，不施加 reset 且保持合法单 hot/背压/redirect 约束。
    next_action: 保留全部 oracle 与合法域为 inferred 的依据残余；任何 conftest 种子接线或随机测试变更后需重新定向并发布新全量，再按当前运行回执核对 nodeid 与 requested/declared
      seed。
    strategies:
    - scenario: S-RESET-EMPTY
      status: not-applicable
      reason: 复位后空态与单个合法请求的接受/消费结果唯一，定向场景已按公开 ready 公式和下一拍 head 义务逐项比较；随机不增加合法状态或历史空间。
    - scenario: S-RESET-INFLIGHT
      status: not-applicable
      reason: 1/2 项在途、背压保持与双槽回绕后的 reset 中止组合已定向穷举，reset 记为中止且不计消费是固定结果；S-CONCURRENT-RANDOM 明确不施加 reset，随机无新增历史分支。
    - scenario: S-ADMIT-MATCH
      status: not-applicable
      reason: 两入口各一次完整 SQ 匹配 single-hot 请求的接受/消费是有限确定路径，定向已分别覆盖 fromStaS1[0] 与 [1]；随机不增加输入取值或结果域。
    - scenario: S-ADMIT-MISMATCH
      status: not-applicable
      reason: first_flag/second_flag/value 单字段扰动及 0/63 边界已定向枚举并带正对照，完整 SQ 身份域本身有限；随机采样不保证边界与三字段负例，不增加覆盖。
    - scenario: S-ADMIT-DUAL-DIFF-SQ
      status: not-applicable
      reason: 双路不同 SQ 恰一路完整匹配是单条门控规则，定向镜像样本已覆盖两 lane；随机双路组合只在该固定规则上重复，不新增状态。
    - scenario: S-ADMIT-SQ-IDENTITY-256
      status: not-applicable
      reason: 8 位完整 SqPtr 的 256 种匹配编码及各字段扰动负例已定向全遍历，随机反而会遗漏或重复编码，不增加身份等价类。
    - scenario: S-CAP-FILL-FULL
      status: not-applicable
      reason: 容量 2 的填满/满池拒绝/消费后恢复序列可穷举，定向状态序列已按旧占用账本定义独立比较；随机不增加容量状态或结果域。
    - scenario: S-CAP-FULL-CONSUME-SAME-CYCLE
      status: not-applicable
      reason: 满池同拍消费不偷接、下一拍恢复接受是单拍边界，需同一拍精确构造消费与新请求；随机命中该精确组合概率低且不增加规则空间。
    - scenario: S-CAP-EMPTY-NO-BYPASS
      status: not-applicable
      reason: 空池无组合直通与接受后下一拍出现 head 是单拍时序边界，定向固定前态即可完整比较，随机不增加观察义务。
    - scenario: S-ORDER-SPARSE
      status: not-applicable
      reason: 严格 SQ 顺序、稀疏间隙、双 lane 交替与背压恢复已由定向 6 笔多 gap 序列覆盖，顺序不变量不随随机取值产生新域。
    - scenario: S-ORDER-WRAP
      status: not-applicable
      reason: 双物理槽 4 轮 accept/consume 已定向覆盖槽位=接受序号 mod 2 与多轮回绕；随机交易不增加槽位归属等价类。
    - scenario: S-PAGE-WALK
      status: not-applicable
      reason: 36 位页号 walking-1/walking-0 与全 0/全 1 共 74 样本已定向逐位覆盖并按有效 head/forward 比较；随机抽样无法保证逐位与边界穷举，不增加页号保存依据。
    - scenario: S-PAGE-TWO-SLOT
      status: not-applicable
      reason: 双槽同时占用并各自公开页号/完整 sqIdx、不串槽是确定两槽状态，定向两笔请求即可定义独立比较，随机无新增状态。
    - scenario: S-FORWARD-ACTIVE
      status: not-applicable
      reason: 单槽与双槽活跃时 forwardValid 和有效 forwardEntries 按独立槽位归属逐拍比较，状态组合有限，定向遍历即可；随机不增加观察域。
    - scenario: S-FORWARD-CLEAR
      status: not-applicable
      reason: 消费、redirect 取消与 reset 三种清除事件的沿前/沿后相位固定，定向各观察一次即覆盖全部清除路径，随机不增加边沿分类。
    - scenario: S-HOLD-BACKPRESSURE
      status: not-applicable
      reason: 背压多拍期间 head/forward 稳定、禁用输入变化不影响旧条目、释放后只消费一次已由定向窗口逐拍比较；随机背压不增加稳定性不变量。
    - scenario: S-IDLE-EMPTY
      status: not-applicable
      reason: 空态无 head/forward 义务与 ready 公式对禁用输入相等/不等组合的检查域有限，定向逐拍枚举即可，随机不增加结果域。
    - scenario: S-IDLE-DISABLED-PAYLOAD
      status: not-applicable
      reason: 禁用 lane payload 逐拍变化不影响旧条目与 ready 公式，定向变化序列已定义逐拍比较；随机 payload 取值不增加旧条目稳定规则。
    - scenario: S-REDIRECT-ZERO-AND-BLOCK
      status: not-applicable
      reason: 空队列 redirect 拍两路 ready=0 阻断与零取消是单拍精确事件，定向同拍双 lane 请求已覆盖，随机不增加合法组合。
    - scenario: S-REDIRECT-EQUAL-CUTOFF
      status: not-applicable
      reason: 等 cutoff 也取消（isNotBefore）与较老前缀幸存是固定身份关系，定向覆盖 value/flag 边界即可，随机不保证边界分类。
    - scenario: S-REDIRECT-PREFIX-SUFFIX
      status: not-applicable
      reason: 较老已提交前缀幸存、年轻后缀取消与 tail 回退是唯一两槽分类，定向构造即定义完整独立账本，随机无新增结果域。
    - scenario: S-REDIRECT-CONSUME-WITH-CANCEL
      status: not-applicable
      reason: 同拍消费幸存 head 并取消年轻后缀是精确同拍组合，需定向精确构造沿前 valid/bits 与 redirect；随机不增加同拍账本规则。
    - scenario: S-REDIRECT-SQ-FLAGS-WRAP
      status: not-applicable
      reason: 四圈 SqPtr 身份边界（value 0/63、second_flag/first_flag 翻转及 0xFF→0x00 回绕）已用 12 组定向样本覆盖分类；随机不保证边界关系且受半圈 128 合法域限制。
    - scenario: S-REDIRECT-CONSECUTIVE
      status: not-applicable
      reason: 连续/相邻 redirect 的 0/1/2 取消组合及 committed 前缀为空时 cancel_count=2 已定向逐步构造并结清同槽见证，状态有限，随机不增加组合域。
    - scenario: S-REUSE-AFTER-CONSUME
      status: not-applicable
      reason: 消费后同槽新 UID 的身份/页号公开与消费是固定定向转移，随机不增加槽位或身份等价类。
    - scenario: S-REUSE-AFTER-CANCEL
      status: not-applicable
      reason: 取消后 tail 回退、同槽新 UID 消费见证旧取消项是固定完成义务，定向构造即可完整对账，随机不增加义务域。
    - scenario: S-REUSE-SAME-PAGE
      status: not-applicable
      reason: 同页不同完整 SqPtr 身份不串旧 sqIdx 是定向身份对照，随机不增加身份粒度或页号组合依据。
    - scenario: S-CONCURRENT-RANDOM
      status: tested
      nodeid: tests/test_scenario_templates.py::test_scenario_concurrent_random
    - scenario: S-EXCLUDED-ADMIT
      status: not-applicable
      reason: out-of-domain：同 SQ 双 valid 均匹配、重复活跃 SQ、半圈 128 年龄越界等属非法输入域，由上游生产者/适配入口静态拒绝，随机不得将其作为合法激励。
    - scenario: S-EXCLUDED-REDIRECT-COMMITTED
      status: not-applicable
      reason: out-of-domain：redirect 取消已提交 head 或同拍消费被取消 head 属 committed 前缀合法域外，本层不证明非法组合，随机不能采样该域。
    - scenario: S-UPPER-SECOND-PAGE
      status: not-applicable
      reason: out-of-domain：整核第二页可见性与 ForwardModule/DeqModule 上层行为不由本层端口/账本证明，随机不增加本层独立判据。
    - scenario: S-UNALLOCATED-NA
      status: not-applicable
      reason: na：未分配/已取消槽 forwardEntries payload 与输入 offset 无比较义务，仅 forwardValid=1 比较，随机不产生新增观察域。
    - scenario: S-EXIT-SCOPE
      status: not-applicable
      reason: deferred/gap：缺用户对交付验收口径确认，非 DUT 事务与仿真可闭合，随机不适用。
    - scenario: S-SOURCE-VERSION
      status: not-applicable
      reason: deferred/gap：缺设计负责人对目标基线与文档权威性确认，非 DUT 仿真范围，随机不适用。
  line_coverage:
    run: results/20261225T182137Z-6013018a
    source: ut_project/docs/spec/verification/UnalignQueue.md
    observation: 已核对当前签名 full（full_selection=true, 45 PASS/0 FAIL, 功能覆盖 100%）的原生物理行/分支/翻转计数：line 44/46、branch 11/12、toggle 761/761；全部
      3 个零计数点（2 个物理行 + 1 个分支）均为构建初始化/顶层 DPI 退出包装代码，非 DUT UnalignQueue 事务 RTL 功能路径，逐项按实际源码行与独立输入清单核对后登记 justified；无未审零点。
    next_action: 保留 DUT UnalignQueue.sv 已有 44 行与 11 分支真实命中作为功能覆盖证据；若构建初始化配置、顶层生成或启动复位相位改变，按当前新 full 重新复核这两个非 RTL 零点。
    uncovered:
    - metric: branch
      build: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
      source: /home/piyan/XS/workspace/output/task-000036/workspace/ut_project/dut/UnalignQueue/UnalignQueue.sv
      line: 224
      group:
        scope: source-line
      status: justified
      reason: 该零点为 UnalignQueue.sv:224 的 FIRRTL 生成初值块（`ifdef ENABLE_INITIAL_REG_`, 196-236 行）中 `if (reset)` 的 else 分支。该 initial
        块只在时间 0 初始化寄存器一次，不是时钟沿 DUT 功能逻辑；ut_project/env/driver.py:70-72 在进入执行前将 reset 置 1 建立确定空态（验证规格 2.1-2.2 的异步高有效复位合同），实际计数也表明只走
        reset 真分支，故 else 在全部当前合法运行中不可达。
    - metric: line
      build: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
      source: /home/piyan/XS/workspace/output/task-000036/workspace/ut_project/dut/UnalignQueue/UnalignQueue_top.sv
      line: 95
      status: justified
      reason: 这两行是 Picker 生成的 UnalignQueue_top.sv:94-97 DPI-C 退出导出 finish_EL1t3W5RFQ6 的函数体（仅 $finish），不属于设计 RTL；ut_project/results/input_inventory.json:8-21
        登记的设计 RTL 只有 UnalignQueue/UnalignQueue.sv 与 NewStoreQueue.scala，UnalignQueue_top.v 不含该函数，仓库中无测试/事务调用入口。它是仿真顶层退出包装，不是
        DUT 功能路径（触发即终止进程），当前构建不可由合法功能场景覆盖。
    - metric: line
      build: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
      source: /home/piyan/XS/workspace/output/task-000036/workspace/ut_project/dut/UnalignQueue/UnalignQueue_top.sv
      line: 96
      status: justified
      reason: 这两行是 Picker 生成的 UnalignQueue_top.sv:94-97 DPI-C 退出导出 finish_EL1t3W5RFQ6 的函数体（仅 $finish），不属于设计 RTL；ut_project/results/input_inventory.json:8-21
        登记的设计 RTL 只有 UnalignQueue/UnalignQueue.sv 与 NewStoreQueue.scala，UnalignQueue_top.v 不含该函数，仓库中无测试/事务调用入口。它是仿真顶层退出包装，不是
        DUT 功能路径（触发即终止进程），当前构建不可由合法功能场景覆盖。
  review:
    run: results/20261225T182137Z-6013018a
    source: ut_project/docs/spec/verification/UnalignQueue.md#7-退出与残余
    observation: '按当前签名全量 results/20261225T182137Z-6013018a（full_selection=true, seed=969254, 45 PASS/0 FAIL/0 uncertain；13
      selftest + 32 functional）综合对账：design 11 behavior_groups/13 requirements/13 checkpoints 与 verification 28 active 场景及矩阵均有真实
      DUT 比较路径，28 个 active 场景在 cases.json 中均有带标签 passed call 节点（含 S-CONCURRENT-RANDOM: tests/test_scenario_templates.py::test_scenario_concurrent_random,
      roles=[random], declared_native_seed=969254, native DUT DUTUnalignQueue）；功能覆盖 100%/covered=true（11 组）；原生覆盖审阅 run 同当前全量，line
      44 eligible+2 justified、branch 11+1 justified、toggle 761，阈值 99/99/90 全部 met，3 个零点均为非 DUT 事务 RTL（UnalignQueue.sv:224 FIRRTL
      初值块 else 分支、UnalignQueue_top.sv:95/96 Picker DPI 退出包装）；UTProject audit(groups/checkpoints/refine/random/line_coverage/static/comprehensive/tests/static_validation/line_map)
      均返回 ok=true；静态审阅 2 个候选 out-of-domain（inferred 依据）、1 个 unconfirmed 保持；refine_tests 引用已按当前全量更新复核，未重跑仿真。'
    next_action: 仍披露残余（不等于硬件验收）：(1) document_mode=derive、documents={}，requirements/oracles 全部 inferred 且缺启动时捕获独立规格，需设计负责人提供并重启确认；(2)
      UQ-EXIT-SCOPE（交付口径）与 UQ-SOURCE-VERSION（源码行号/基线及 owner 批准）保持 open/deferred，需用户/负责人确认；(3) S-EXCLUDED-ADMIT、S-EXCLUDED-REDIRECT-COMMITTED、S-UPPER-SECOND-PAGE、S-UNALLOCATED-NA
      域外/不适用未闭合，S-EXIT-SCOPE/S-SOURCE-VERSION deferred；(4) S-UQ-RESET-READY-1 仍 unconfirmed，需独立 reset 握手合同及 reset 拍带 valid 的成对实验；(5)
      cancel_count=2 依赖 inferred committed-prefix 解释（head_committed=False），需确认；(6) 未分配/已取消槽 payload 不比较，debugRobIdx 无导出端口属上层；登记残余不等于完成硬件验收。
```
