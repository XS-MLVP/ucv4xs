
# UnalignQueue 静态候选审查

## 逐源与待确认事项

对照 `ut_project/docs/spec/design/UnalignQueue.md`（365 行，`document_mode=derive`、`documents={}`，全部行为要求为 inferred/open）逐文件审阅真实 RTL。初始静态结论只来自源码阅读；本轮已按 `guide_doc/ut_static_review.md`、`guide_doc/ut_waveform.md` 和 `ext/toffee-ut/triage-and-evidence` 复核，引用当前签名全量 `results/20261225T180313Z-53eabd3e`（45 PASS / 0 FAIL）及真实 `WaveInfo` 窗口。复核结果：S-UQ-REDIRECT-CONSUME-1 与 S-UQ-ADMIT-NONONEHOT-1 归为 `out-of-domain`（依据为 inferred 候选规格与适配入口静态拒绝，承接方明确，不冒充 confirmed）；S-UQ-RESET-READY-1 保持 `unconfirmed`（缺独立 reset 期间握手合同，现有全量未覆盖 reset 拍 valid=1）。没有候选被宣称为动态确认的 RTL 缺陷，不把静态疑点写成 Bug。

```yaml
kind: static_review
dut: UnalignQueue
sources:
  - path: UnalignQueue/UnalignQueue.sv
    review: "已逐项审阅 259 行生成 RTL 的控制、状态、位宽与时序：46-84 端口；102-104 full/empty 由 1 位 value 与 1 位 flag 构成 2 项环；105-109 canEnq/doEnq 单次入队与槽选择；110-121 needCancel 使用完整 SqPtr 的 isNotBefore 形式 (first_flag^redirect_first_flag)^{second_flag,value}>={redirect_second_flag,redirect_value} 并受 redirect.valid 与 allocated 门控；122-135 ready=~full & 完整 8 位 sqIdx 相等 & ~redirect.valid；136-147 两路 payload 的按位或选择；148-161 entries 在 doEnq 时写入且不复位；162-195 allocated 清除/置位、enqPtr 按 needCancel 计数回退与 deqPtr 在 ready&~empty 时前进；237-257 输出。位宽核对：paddr[47:12] 36 位拼接 12 位 0；sqIdx 三字段完整导出；无 full/empty/debugRobIdx 端口；源码 XSError 未出现在生成 RTL。静态疑点见下方候选。"
  - path: UnalignQueue/NewStoreQueue.scala
    review: "已审阅 UnalignQueue 定义 1501-1587 行及其直接依赖与连接：SqPtr/needFlush/isNotBefore 包装 34-64、UqPtr 77-89、UnalignBufferEntry 165-171（debugRobIdx 170）、UnalignQueueForwardEntry 173-176；UnalignQueue 的 io 1502-1514、entries/allocated/enqPtr/deqPtr 1518-1521、needCancel 1522/1554-1556、canEnq/doEnq/doEnqReq 1530-1532、入队写 1534-1542（debugEn 下写 debugRobIdx 1538-1541）、allocated 更新 1544-1551、enqPtr 回退与 deqPtr 前进 1558-1570、XSError 1572、输出 1574-1581、ready 1583-1585；父级实例化与接线 1642、1655-1658、1687、1693-1698。观察精度：debugRobIdx 仅源码声明/写入且 top 无对应输入输出端口，属已裁剪的调试字段，不影响本层公开功能但保持未证明；XSError 断言未生成到 RTL，不能作为动态性质；full/empty 仅内部信号，无公开端口。设计文档引用行号 1430-1515 与实际类位置 1501-1587 不一致，保持 UQ-SOURCE-VERSION open。ForwardModule 486-489 的 isBefore 消费者属上层承接，不在本 DUT 义务内。"
candidates:
- id: S-UQ-REDIRECT-CONSUME-1
  source: UnalignQueue/UnalignQueue.sv
  line: 182
  hypothesis: 当 redirect 取消的头条目与同拍 toDeqModule 握手消费为同一条目时，enqPtr 按 needCancel 总数回退而 deqPtr 仍独立前进，可能产生既非空也非满的指针状态（例如单项 D=0/E=1
    经 count=1 与 deq 后变为 D=1/E=0），随后公开 valid/ready 与最老条目身份可能错位。
  status: out-of-domain
  evidence: 本轮复核结论：该假设的触发组合“redirect 取消头条目且同拍 toDeqModule 握手消费同一项”已被当前候选规格 design §4.5 与 verification §2.2 明确列入非法/域外组合（S-EXCLUDED-REDIRECT-COMMITTED），要求适配/参考入口拒绝；该排除依据来自
    derive 候选规格（inferred，documents={}，无启动捕获独立文档，不冒充 confirmed），承接方为 DeqModule committed 前缀与上层 SQ/ROB 及适配入口。动态原件：当前签名全量 results/20261225T180313Z-53eabd3e（45
    PASS/0 FAIL）中 tests/test_api_contract.py::test_api_contract_minimal_four_phases_and_state_guards 在已接受头条目后断言 env.redirect(sq1)
    抛出 IllegalStimulusError（committed-head 取消在驱动前被拒绝）；tests/test_env_selftest.py::test_envcheck_checker_rejects_cancel_side_effect_and_domain_violation
    断言 ledger 拒绝 committed-head 取消与同拍消费被取消 head；合法邻居 tests/test_api_scenarios.py::test_api_scenario_redirect_consume_head_with_younger_cancel
    只消费幸存 head 并取消年轻后缀且 PASS。未执行非法组合，不能算 ruled-out/rtl；也不把非法输入当作正常功能反例。残余/下一步：若设计负责人提供独立 committed-prefix 合同并允许该组合，应重新分类并构造单项/双项在途下
    redirect 取消头条目分别配合 ready=1/0 的成对合法实验；在此之前保持域外说明。
- id: S-UQ-ADMIT-NONONEHOT-1
  source: UnalignQueue/NewStoreQueue.scala
  line: 1532
  hypothesis: 若同一拍两路 fromStaS1 都 valid 且 sqIdx 都等于 addrReadyPtr，则两路 ready 同时为 1，doEnq 只使 enqPtr 前进一次，而 doEnqReq 用按位或将两路 paddr/sqIdx
    合并，可能把两个已接受请求的身份混合后写入单一槽位并丢失另一请求。
  status: out-of-domain
  evidence: 本轮复核结论：触发条件“同拍两路 fromStaS1 均 valid 且 sqIdx 都等于 addrReadyPtr”已被 design §4.1 与 verification §2.2 明确列入非法 one-hot
    输入域（S-EXCLUDED-ADMIT），由 STA/SQ 生产者与适配/参考入口静态拒绝；该依据来自 derive 候选规格（inferred，documents={}，无独立文档，不冒充 confirmed），承接方为 STA/SQ
    生产者与适配层。动态原件：当前签名全量 results/20261225T180313Z-53eabd3e（45 PASS/0 FAIL）中 tests/test_api_contract.py::test_api_contract_rejects_illegal_arguments_before_driving
    对同 SQ 双 valid 的 dual_attempt 与 redirect 同 SQ 双 lane 断言 IllegalStimulusError（驱动前拒绝），且断言拒绝后 accepted/consumed 计数为 0；tests/test_api_scenarios.py::test_api_scenario_admit_dual_different_sq_single_hot
    覆盖合法双 valid 不同 SQ 仅匹配一路接受并 PASS。现有全量未执行该非法组合，不能算反证；未将非法输入当作正常功能反例。残余/下一步：若独立 STA/SQ 合同确认允许同 SQ 双 valid，需重新分类并构造一路匹配与同
    SQ 双匹配的成对实验比较接受数、槽位 payload 与后续 head；否则保持域外。
- id: S-UQ-RESET-READY-1
  source: UnalignQueue/UnalignQueue.sv
  line: 126
  hypothesis: fromStaS1 两路 ready 未由 reset 门控；reset 有效且 addrReadyPtr 与该路 sqIdx 相等、redirect.valid=0 时 ready 可为 1，但同拍上升沿的复位分支会清除
    allocated/enqPtr/deqPtr 而不保留该请求，可能让按 valid&&ready 记账的生产者看到一次未生效的接受；entries 的无复位 always 块也可能在该拍写入未分配槽。
  status: unconfirmed
  evidence: 本轮复核结论：仍为 unconfirmed，未改 rtl/ruled-out/out-of-domain。现有签名全量 results/20261225T180313Z-53eabd3e（45 PASS/0 FAIL）的
    reset 场景仅通过 env.reset() 驱动 reset，env 在 reset 拍强制两路 valid=0，未覆盖 reset 有效期间 valid=1 的握手合同。WaveInfo 复核 tests/test_api_scenarios.py::test_api_scenario_reset_inflight_aborts_without_consuming（波形
    results/20261225T180313Z-53eabd3e/waveforms/main/dut-5.fst，t=19）显示 reset=1、fromStaS1_1.valid=0、fromStaS1_1.sqIdx=010101
    等于 addrReadyPtr=010101 时 fromStaS1_1.ready=1，且 allocated_0/1=0、full=0、empty=1；这动态证实 ready 未被 reset 门控的静态子假设，但该拍 valid=0，没有发生或观测到有效请求被接受/丢弃，也不能证明
    reset 有效期间 valid=1 的合法性与生产者所有权合同。当前规格 design §2/§4 与 verification §2.1 仅定义 reset 为异步中止全部旧 UID、reset 不是 Deq 消费，未定义 reset
    有效期间 valid&&ready 是否应被禁止或忽略；无独立 reset 握手合同，故不能判 rtl 或 out-of-domain，现有全量也未反证。缺失证据与下一实验：请设计负责人确认 reset 有效期间 ready 是否必须为
    0、valid 是否允许以及握手是否产生所有权；确认后构造 reset 有效期间送匹配 valid 与释放后送同一请求的成对实验（需事务 API 或明确标记的隔离 selftest 支持 reset 拍带 valid），检查是否出现未生效接受以及
    entries 写入是否影响后续未分配槽观察；若合同要求 ready=0 而实测为 1，按 guide_doc/ut_results.md 保留原始 FAIL 并取得对应 WaveInfo 窗口。
```

## 本轮动态复核与后续实验

本轮未新增代码或测试，仅按现有签名全量原件复核静态候选；因此无需重跑仿真，原有 45 PASS 全量仍为当前签名证据。逐项结论如下：

- **S-UQ-REDIRECT-CONSUME-1 → out-of-domain（inferred 依据）**：触发组合“redirect 取消头条目且同拍 toDeqModule 消费同一项”被当前 design §4.5 与 verification §2.2 列为非法/域外（S-EXCLUDED-REDIRECT-COMMITTED），承接方为 DeqModule committed 前缀、上层 SQ/ROB 与适配入口。当前全量 `results/20261225T180313Z-53eabd3e` 的 `tests/test_api_contract.py::test_api_contract_minimal_four_phases_and_state_guards` 验证 committed-head 取消在驱动前抛出 `IllegalStimulusError`，`tests/test_env_selftest.py::test_envcheck_checker_rejects_cancel_side_effect_and_domain_violation` 验证 ledger 拒绝 committed-head 取消与同拍消费被取消 head，合法邻居 `tests/test_api_scenarios.py::test_api_scenario_redirect_consume_head_with_younger_cancel` PASS。未执行非法组合，故不判 `ruled-out` 或 `rtl`。若设计负责人提供独立 committed-prefix 合同并允许该组合，再重新分类并构造成对合法实验。
- **S-UQ-ADMIT-NONONEHOT-1 → out-of-domain（inferred 依据）**：同 SQ 双 valid 均匹配被 design §4.1 与 verification §2.2 列为非法 one-hot 输入域（S-EXCLUDED-ADMIT），由 STA/SQ 生产者与适配/参考入口静态拒绝。当前全量 `tests/test_api_contract.py::test_api_contract_rejects_illegal_arguments_before_driving` 断言同 SQ 双 valid 的 `dual_attempt` 与 redirect 同 SQ 双 lane 抛出 `IllegalStimulusError` 且拒绝后接受/消费计数为 0；合法邻居 `tests/test_api_scenarios.py::test_api_scenario_admit_dual_different_sq_single_hot` PASS。现有全量未执行该非法组合，不能算反证；若独立 STA/SQ 合同确认允许同 SQ 双 valid，再重新分类并构造一路匹配与同 SQ 双匹配的成对实验。
- **S-UQ-RESET-READY-1 → unconfirmed**：当前全量 `results/20261225T180313Z-53eabd3e` 的 reset 场景只通过 `env.reset()` 驱动，env 在 reset 拍强制两路 `valid=0`，未覆盖 reset 有效期间 `valid=1` 的握手。`WaveInfo(test_case_name="tests/test_api_scenarios.py::test_api_scenario_reset_inflight_aborts_without_consuming", run="results/20261225T180313Z-53eabd3e", ...)` 的窗口显示，波形 `results/20261225T180313Z-53eabd3e/waveforms/main/dut-5.fst` 在 `t=19`：`reset=1`、`fromStaS1_1.valid=0`、`fromStaS1_1.sqIdx=010101` 等于 `addrReadyPtr=010101` 时 `fromStaS1_1.ready=1`，且 `allocated_0/1=0`、`full=0`、`empty=1`。这动态证实 ready 未被 reset 门控的静态子假设，但该拍 `valid=0`，没有发生或观测到有效请求被接受/丢弃，也不能证明 reset 有效期间 `valid=1` 的合法性与生产者所有权合同。当前规格只定义 reset 为异步中止全部旧 UID、reset 不是 Deq 消费，未定义 reset 有效期间握手合同；无独立 reset 合同，故保持 `unconfirmed`，不判 `rtl` 或 `out-of-domain`。下一实验：请设计负责人确认 reset 有效期间 ready 是否必须为 0、valid 是否允许以及握手是否产生所有权；确认后构造 reset 有效期间送匹配 valid 与释放后送同一请求的成对实验（需事务 API 或明确标记的隔离 selftest 支持 reset 拍带 valid），检查是否出现未生效接受及 entries 写入是否影响后续未分配槽观察；若合同要求 ready=0 而实测为 1，按 `guide_doc/ut_results.md` 保留原始 FAIL 并取得对应 WaveInfo 窗口。

本阶段不生成用例或波形占位，不把静态疑点写成 Bug；两个域外项在独立合同确认前不视为系统已排除，未确认项保留真实残余。
