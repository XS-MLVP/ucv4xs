

# ICacheBuffer 验证报告

## 当前结论

**交付状态：INCOMPLETE**。当前有效签名全量 results/20261225T124941Z-741576f1（full_selection=true，请求 seed 526302，登记测试入口 ut_project/tests，原生 DUT DUTICacheBuffer，构建 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b）已完成真实运行，原始判定与计数以下方生成区及 [delivery-summary.json](delivery-summary.json) 为准。当前全量无 FAIL/ERROR/UNCERTAIN 失败节点，因此本轮不创建任何 docs/bugs/open 或 docs/bugs/closed 的 CASE 目录、report.md、reproduce.md 或 fix.md，也没有在册缺陷报告可链接。整体为 INCOMPLETE 的原因不是硬件失败，而是行为合同未独立确认：本工程 document_mode=derive，启动输入中的 design/verification 文档接口、行为与验证项仍为 TODO，全部行为要求的依据均为 inferred/open，缺 confirmed 独立输入，不能把本轮原始 PASS 或覆盖达标写成硬件功能通过。旧轮尝试（如 results/20261225T103447Z-ffa95b3e 的历史 delta FAIL）保留历史原义，不属于当前签名全量的失败清单。

## 验收范围与已覆盖场景

- 范围：ICacheBuffer 全配置工作流（full configured scope）；仅覆盖本模块 A 通道 auto_in_a 到 auto_out_a 与 D 通道 auto_out_d 到 auto_in_d 的两级队列缓冲、字段透传与 A 通道常量改写；不扩展至上游协议合法性、响应匹配/outstanding 或系统级跨通道仲裁。
- 已实现并真实运行的功能场景（active，10 个）：A-FWD-SINGLE、A-FWD-BURST-BACKPRESSURE、A-CONST、A-PASSTHRU、A-BUFFER、D-FWD-SINGLE、D-FWD-BURST、D-FIELDS、D-BUFFER、INDEP-CONCURRENT；由 ut_project/tests 下 9 个 api 功能节点与 5 个 random 功能节点（declared native seed 526302）逐个在真实原生 DUT 上执行，独立 expected 来自输入历史 FIFO 与固定常量表，检查包含逐拍交付、每项恰好一次、字段逐位比较及 finish 在途归零与空闲窗口无额外输出。
- 场景与要求映射、独立判据与完成义务见 [设计规格](spec/design/ICacheBuffer.md)、[验证规格](spec/verification/ICacheBuffer.md) 与 [阶段证据复核](reviews/ICacheBuffer-stage-evidence.md)。

## 覆盖、审阅与设施状态

- 功能覆盖：按默认 100% 目标要求采集并核对，当前全量功能覆盖目标已达成、无非法命中、无采样回退；覆盖统计与明细以生成区 Functional coverage 行及 results/20261225T124941Z-741576f1/functional-coverage.json 为准。
- 原生覆盖：配置要求采集且已采集，行/分支/翻转审阅状态为 complete、gaps 为空；行覆盖剩余零点仅为构建期生成包装 ICacheBuffer_top.sv L87-L88 的 DPI finish 结束函数，已按独立依据标记 justified，不属受验 ICacheBuffer 行为逻辑；统计与阈值达成情况以生成区 Native metric 表为准。
- 设施与自检：selftest 节点（envcheck、coverage model、fixture smoke）在真实环境执行，原始判定见生成区 selftest 行，均为通过且无设施首错；原生构建与全部节点波形已采集，可由 results/20261225T124941Z-741576f1/cases.json 与 manifest.json 定位。

## 未确认要求、观察盲区与残余

- 全部行为要求仍为未确认：R-A-FORWARD、R-A-CONST、R-A-PASSTHRU、R-A-BUFFER、R-D-FORWARD、R-D-FIELDS、R-D-BUFFER、R-CHANNEL-INDEPENDENCE 依据为 inferred；R-RESET 为 open。缺带版本号的独立 TLBuffer 接口/行为合同（容量、时延、背压与保序语义）、producer/consumer 合法输入域合同、复位合同及 D 通道时序边界。
- 观察盲区（顶层未导出且消费者合同未定）：A 通道内部 mask（32 bit）与 data（256 bit）（O-A-MASK/O-A-DATA）；D 通道 param（2 bit）/size（3 bit）/sink（10 bit）（O-D-PARAM/O-D-SIZE/O-D-SINK）。不能通过合法顶层端口独立比较，保持未证明，未以内部信号自证。
- 范围排除与未证明残余：A-INTERNAL-MASK-DATA、D-INTERNAL-PARAM-SIZE-SINK、RESET-INFLIGHT（R-RESET open）、OOD-UPSTREAM-PROTOCOL 与 OOD-DOWNSTREAM-RESPONSE（由 L1I/L2 与上层承接）。A 通道候选容量 4 项/满条件与 D 通道满状态不可达、auto_out_d_ready 恒 1 仅为 RTL 结构推断，作为观测记录而非已确认 oracle；合法输入域保持 open。详见 [交接清单](reviews/ICacheBuffer-handoff-inventory.md) 与 [静态审查](reviews/ICacheBuffer-static-review.md)。

## 下一步

- 请设计负责人提供：带版本号的 TLBuffer 接口/行为合同（容量、时延、背压、保序语义）、复位合同（同步/异步、在途取消或保留、复位期间 IO 义务）、A 通道容量/满条件与 D 通道满可达性确认，以及是否需将 A mask/data 与 D param/size/sink 纳入本层消费者义务。
- 请上游/下游接口负责人提供：producer/consumer 合法输入域定义及上述未导出字段的消费者合同；系统/协议层提供 OOD 承接范围的真实验证结果。
- 收到独立合同后，将对应要求由 inferred/open 升级为 confirmed 并复核 expected/oracle；若实现、用例、覆盖定义或 seed 变化，按受影响节点定向复验并重新签发完整全量，再调用 UTProject(action="summary") 更新本报告与 delivery-summary.json。当前验证侧无失败节点需归档 CASE。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T124941Z-741576f1](../results/20261225T124941Z-741576f1)
- Full selection: true; requested seed: 526302
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 34 | PASS: 34 |
| functional | 14 | PASS: 14 |
| selftest | 20 | PASS: 20 |

### Scope and evidence gaps

- Unconfirmed requirements: R-A-FORWARD, R-A-CONST, R-A-PASSTHRU, R-A-BUFFER, R-D-FORWARD, R-D-FIELDS, R-D-BUFFER, R-CHANNEL-INDEPENDENCE, R-RESET
- Scope exclusions: A-INTERNAL-MASK-DATA, D-INTERNAL-PARAM-SIZE-SINK, RESET-INFLIGHT, OOD-UPSTREAM-PROTOCOL, OOD-DOWNSTREAM-RESPONSE

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 45 / 47 | 2 | 95.74% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 24 / 24 | 0 | 100.00% | 100.00% | 0 | 0 | 99% (met) |
| toggle | collected | 2678 / 2678 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/results/20261225T124941Z-741576f1/functional-coverage.json](../results/20261225T124941Z-741576f1/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/results/20261225T124941Z-741576f1/coverage.html](../results/20261225T124941Z-741576f1/coverage.html); [/home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/results/20261225T124941Z-741576f1/native/4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b/coverage.dat](../results/20261225T124941Z-741576f1/native/4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/ICacheBuffer.md); [verification](spec/verification/ICacheBuffer.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| A-BUFFER | R-A-BUFFER / inferred | [ICacheBuffer/ICacheBuffer.sv&#35;L60-L115；ICacheBuffer/Queue2&#95;TLBundleA&#95;7.sv&#35;L76-L97](../../ICacheBuffer/ICacheBuffer.sv#L60-L115%EF%BC%9BICacheBuffer%2FQueue2_TLBundleA_7.sv%23L76-L97) | active | [C7](#case-7), [C30](#case-30) | PASS: 2 |
| A-CONST | R-A-CONST / inferred | [ICacheBuffer/ICacheBuffer.sv&#35;L65-L74；ICacheBuffer/ICacheBuffer.sv&#35;L105-L114](../../ICacheBuffer/ICacheBuffer.sv#L65-L74%EF%BC%9BICacheBuffer%2FICacheBuffer.sv%23L105-L114) | active | [C8](#case-8) | PASS: 1 |
| A-FWD-BURST-BACKPRESSURE | R-A-FORWARD / inferred | [ICacheBuffer/ICacheBuffer.sv&#35;L60-L115；ICacheBuffer/Queue2&#95;TLBundleA&#95;7.sv&#35;L76-L97；ICacheBuffer/MemBlock.scala&#35;L293-L303](../../ICacheBuffer/ICacheBuffer.sv#L60-L115%EF%BC%9BICacheBuffer%2FQueue2_TLBundleA_7.sv%23L76-L97%EF%BC%9BICacheBuffer%2FMemBlock.scala%23L293-L303) | active | [C13](#case-13), [C31](#case-31) | PASS: 2 |
| A-FWD-SINGLE | R-A-FORWARD / inferred | [ICacheBuffer/ICacheBuffer.sv&#35;L60-L115；ICacheBuffer/Queue2&#95;TLBundleA&#95;7.sv&#35;L76-L97；ICacheBuffer/MemBlock.scala&#35;L293-L303](../../ICacheBuffer/ICacheBuffer.sv#L60-L115%EF%BC%9BICacheBuffer%2FQueue2_TLBundleA_7.sv%23L76-L97%EF%BC%9BICacheBuffer%2FMemBlock.scala%23L293-L303) | active | [C9](#case-9) | PASS: 1 |
| A-INTERNAL-MASK-DATA | R-A-CONST / inferred | [ICacheBuffer/ICacheBuffer.sv&#35;L65-L74；ICacheBuffer/ICacheBuffer.sv&#35;L105-L114](../../ICacheBuffer/ICacheBuffer.sv#L65-L74%EF%BC%9BICacheBuffer%2FICacheBuffer.sv%23L105-L114) | deferred / A 通道 mask/data 未在顶层导出且无消费者合同（O-A-MASK/O-A-DATA）；无法通过合法顶层端口观察或独立判定。 | No matching call-phase candidates recorded | — |
| A-PASSTHRU | R-A-PASSTHRU / inferred | [ICacheBuffer/ICacheBuffer.sv&#35;L68-L70；ICacheBuffer/ICacheBuffer.sv&#35;L108-L110](../../ICacheBuffer/ICacheBuffer.sv#L68-L70%EF%BC%9BICacheBuffer%2FICacheBuffer.sv%23L108-L110) | active | [C8](#case-8), [C31](#case-31) | PASS: 2 |
| D-BUFFER | R-D-BUFFER / inferred | [ICacheBuffer/ICacheBuffer.sv&#35;L116-L163；ICacheBuffer/Queue2&#95;TLBundleD&#95;7.sv&#35;L71-L93](../../ICacheBuffer/ICacheBuffer.sv#L116-L163%EF%BC%9BICacheBuffer%2FQueue2_TLBundleD_7.sv%23L71-L93) | active | [C12](#case-12), [C33](#case-33) | PASS: 2 |
| D-FIELDS | R-D-FIELDS / inferred | [ICacheBuffer/ICacheBuffer.sv&#35;L116-L163；ICacheBuffer/Queue2&#95;TLBundleD&#95;7.sv&#35;L140-L147](../../ICacheBuffer/ICacheBuffer.sv#L116-L163%EF%BC%9BICacheBuffer%2FQueue2_TLBundleD_7.sv%23L140-L147) | active | [C10](#case-10), [C34](#case-34) | PASS: 2 |
| D-FWD-BURST | R-D-FORWARD / inferred | [ICacheBuffer/ICacheBuffer.sv&#35;L116-L163；ICacheBuffer/Queue2&#95;TLBundleD&#95;7.sv&#35;L76-L97；ICacheBuffer/MemBlock.scala&#35;L293-L303](../../ICacheBuffer/ICacheBuffer.sv#L116-L163%EF%BC%9BICacheBuffer%2FQueue2_TLBundleD_7.sv%23L76-L97%EF%BC%9BICacheBuffer%2FMemBlock.scala%23L293-L303) | active | [C14](#case-14), [C34](#case-34) | PASS: 2 |
| D-FWD-SINGLE | R-D-FORWARD / inferred | [ICacheBuffer/ICacheBuffer.sv&#35;L116-L163；ICacheBuffer/Queue2&#95;TLBundleD&#95;7.sv&#35;L76-L97；ICacheBuffer/MemBlock.scala&#35;L293-L303](../../ICacheBuffer/ICacheBuffer.sv#L116-L163%EF%BC%9BICacheBuffer%2FQueue2_TLBundleD_7.sv%23L76-L97%EF%BC%9BICacheBuffer%2FMemBlock.scala%23L293-L303) | active | [C11](#case-11) | PASS: 1 |
| D-INTERNAL-PARAM-SIZE-SINK | R-D-FIELDS / inferred | [ICacheBuffer/ICacheBuffer.sv&#35;L116-L163；ICacheBuffer/Queue2&#95;TLBundleD&#95;7.sv&#35;L140-L147](../../ICacheBuffer/ICacheBuffer.sv#L116-L163%EF%BC%9BICacheBuffer%2FQueue2_TLBundleD_7.sv%23L140-L147) | deferred / D 通道 param/size/sink 未在 auto&#95;in&#95;d 导出且无消费者合同（O-D-PARAM/O-D-SIZE/O-D-SINK）；无合法顶层观察路径。 | No matching call-phase candidates recorded | — |
| INDEP-CONCURRENT | R-CHANNEL-INDEPENDENCE / inferred | [ICacheBuffer/ICacheBuffer.sv&#35;L60-L163](../../ICacheBuffer/ICacheBuffer.sv#L60-L163) | active | [C6](#case-6), [C32](#case-32) | PASS: 2 |
| OOD-DOWNSTREAM-RESPONSE | R-D-FORWARD / inferred | [ICacheBuffer/ICacheBuffer.sv&#35;L116-L163；ICacheBuffer/Queue2&#95;TLBundleD&#95;7.sv&#35;L76-L97；ICacheBuffer/MemBlock.scala&#35;L293-L303](../../ICacheBuffer/ICacheBuffer.sv#L116-L163%EF%BC%9BICacheBuffer%2FQueue2_TLBundleD_7.sv%23L76-L97%EF%BC%9BICacheBuffer%2FMemBlock.scala%23L293-L303) | out-of-domain / 响应匹配、按 source outstanding、重排/合并/去重与协议错误处理属于 L2/上层责任，本层无对应逻辑。 | No matching call-phase candidates recorded | — |
| OOD-UPSTREAM-PROTOCOL | R-A-FORWARD / inferred | [ICacheBuffer/ICacheBuffer.sv&#35;L60-L115；ICacheBuffer/Queue2&#95;TLBundleA&#95;7.sv&#35;L76-L97；ICacheBuffer/MemBlock.scala&#35;L293-L303](../../ICacheBuffer/ICacheBuffer.sv#L60-L115%EF%BC%9BICacheBuffer%2FQueue2_TLBundleA_7.sv%23L76-L97%EF%BC%9BICacheBuffer%2FMemBlock.scala%23L293-L303) | out-of-domain / 设计规格将上游请求合法性、TL 协议语义、响应匹配/outstanding 与 flush/redirect 划为上下游责任，本层无对应端口或逻辑。 | No matching call-phase candidates recorded | — |
| RESET-INFLIGHT | R-RESET / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / 复位生效沿、在途取消/保留与复位期间 IO 义务均缺独立合同（R-RESET open），不能把实现观察当作正确性依据。 | No matching call-phase candidates recorded | — |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T124941Z-741576f1/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;contract.py::test&#95;api&#95;handles&#95;capacity&#95;boundary&#95;without&#95;loss&#95;or&#95;misattribution</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0199730321764946 | not recorded |
| call | passed | 0.019099007127806544 | not recorded |
| teardown | passed | 0.027366981841623783 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;contract.py::test&#95;api&#95;separates&#95;emission&#95;acceptance&#95;completion&#95;and&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0400528758764267 | not recorded |
| call | passed | 0.009271790971979499 | not recorded |
| teardown | passed | 0.0246781671885401 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;contract.py::test&#95;env&#95;cleanup&#95;releases&#95;resources&#95;and&#95;rejects&#95;post&#95;close&#95;use</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01967119495384395 | not recorded |
| call | passed | 0.010518367867916822 | not recorded |
| teardown | passed | 0.02624218608252704 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;contract.py::test&#95;independent&#95;expected&#95;answers&#95;and&#95;passthrough&#95;properties</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00015175598673522472 | not recorded |
| call | passed | 0.00021011009812355042 | not recorded |
| teardown | passed | 0.000124393031001091 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;contract.py::test&#95;transaction&#95;fields&#95;validate&#95;missing&#95;unknown&#95;and&#95;range</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0004241571296006441 | not recorded |
| call | passed | 0.0010293051600456238 | not recorded |
| teardown | passed | 0.0002049070317298174 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;functional.py::test&#95;a&#95;and&#95;d&#95;same&#95;edge&#95;accept&#95;are&#95;independent</summary>

- selftest: false; roles: api; scenario tags: INDEP-CONCURRENT
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
- Waveform: [results/20261225T124941Z-741576f1/waveforms/main/dut-6.fst](../results/20261225T124941Z-741576f1/waveforms/main/dut-6.fst); DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021410253131762147 | not recorded |
| call | passed | 0.013647527899593115 | not recorded |
| teardown | passed | 0.034323896979913116 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;functional.py::test&#95;a&#95;backpressure&#95;acceptance&#95;and&#95;ordered&#95;drain</summary>

- selftest: false; roles: api; scenario tags: A-BUFFER
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
- Waveform: [results/20261225T124941Z-741576f1/waveforms/main/dut-2.fst](../results/20261225T124941Z-741576f1/waveforms/main/dut-2.fst); DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026566816959530115 | not recorded |
| call | passed | 0.019783099880442023 | not recorded |
| teardown | passed | 0.030823691049590707 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;functional.py::test&#95;a&#95;constants&#95;and&#95;passthrough&#95;boundaries&#95;under&#95;backpressure</summary>

- selftest: false; roles: api; scenario tags: A-CONST, A-PASSTHRU
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
- Waveform: [results/20261225T124941Z-741576f1/waveforms/main/dut-1.fst](../results/20261225T124941Z-741576f1/waveforms/main/dut-1.fst); DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02803020505234599 | not recorded |
| call | passed | 0.013832923024892807 | not recorded |
| teardown | passed | 0.030591284856200218 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api&#95;functional.py::test&#95;a&#95;single&#95;request&#95;first&#95;contract&#95;delivery</summary>

- selftest: false; roles: api; scenario tags: A-FWD-SINGLE
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
- Waveform: [results/20261225T124941Z-741576f1/waveforms/main/dut-0.fst](../results/20261225T124941Z-741576f1/waveforms/main/dut-0.fst); DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026434637838974595 | not recorded |
| call | passed | 0.006702581187710166 | not recorded |
| teardown | passed | 0.030454366002231836 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;api&#95;functional.py::test&#95;d&#95;field&#95;passthrough&#95;boundaries</summary>

- selftest: false; roles: api; scenario tags: D-FIELDS
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
- Waveform: [results/20261225T124941Z-741576f1/waveforms/main/dut-4.fst](../results/20261225T124941Z-741576f1/waveforms/main/dut-4.fst); DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025603676913306117 | not recorded |
| call | passed | 0.011124714044854045 | not recorded |
| teardown | passed | 0.030322992941364646 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;api&#95;functional.py::test&#95;d&#95;single&#95;response&#95;first&#95;contract&#95;beat</summary>

- selftest: false; roles: api; scenario tags: D-FWD-SINGLE
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
- Waveform: [results/20261225T124941Z-741576f1/waveforms/main/dut-3.fst](../results/20261225T124941Z-741576f1/waveforms/main/dut-3.fst); DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025777347153052688 | not recorded |
| call | passed | 0.006554639898240566 | not recorded |
| teardown | passed | 0.030174277955666184 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;api&#95;functional.py::test&#95;d&#95;stream&#95;conservation&#95;with&#95;continuous&#95;and&#95;spaced&#95;offers</summary>

- selftest: false; roles: api; scenario tags: D-BUFFER
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
- Waveform: [results/20261225T124941Z-741576f1/waveforms/main/dut-5.fst](../results/20261225T124941Z-741576f1/waveforms/main/dut-5.fst); DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02581675094552338 | not recorded |
| call | passed | 0.01906616799533367 | not recorded |
| teardown | passed | 0.025506160920485854 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;case&#95;templates.py::test&#95;a&#95;burst&#95;with&#95;backpressure&#95;ordered&#95;delivery</summary>

- selftest: false; roles: api; scenario tags: A-FWD-BURST-BACKPRESSURE
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
- Waveform: [results/20261225T124941Z-741576f1/waveforms/main/dut-7.fst](../results/20261225T124941Z-741576f1/waveforms/main/dut-7.fst); DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06236236705444753 | not recorded |
| call | passed | 0.019006274873390794 | not recorded |
| teardown | passed | 0.031185141997411847 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;case&#95;templates.py::test&#95;d&#95;burst&#95;mixed&#95;continuous&#95;and&#95;spaced&#95;delivery</summary>

- selftest: false; roles: api; scenario tags: D-FWD-BURST
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
- Waveform: [results/20261225T124941Z-741576f1/waveforms/main/dut-8.fst](../results/20261225T124941Z-741576f1/waveforms/main/dut-8.fst); DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027798411902040243 | not recorded |
| call | passed | 0.017133037094026804 | not recorded |
| teardown | passed | 0.03363296901807189 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;coverage&#95;definitions&#95;trace&#95;to&#95;signed&#95;specs</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013087084516882896 | not recorded |
| call | passed | 0.042556908912956715 | not recorded |
| teardown | passed | 0.0001770372036844492 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;coverage&#95;model&#95;is&#95;local&#95;to&#95;project</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00022740010172128677 | not recorded |
| call | passed | 0.0003433970268815756 | not recorded |
| teardown | passed | 0.00012699305079877377 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;pin&#95;groups&#95;bind&#95;to&#95;real&#95;native&#95;ports</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018375347135588527 | not recorded |
| call | passed | 0.0009468500502407551 | not recorded |
| teardown | passed | 0.023864737013354897 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;pin&#95;groups&#95;hit&#95;all&#95;observable&#95;level&#95;bins</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013837311416864395 | not recorded |
| call | passed | 0.005243279039859772 | not recorded |
| teardown | passed | 0.0001435140147805214 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;transaction&#95;groups&#95;hit&#95;all&#95;bins&#95;with&#95;legal&#95;snapshots</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00014128489419817924 | not recorded |
| call | passed | 0.005943691125139594 | not recorded |
| teardown | passed | 0.0001665651798248291 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;bundle&#95;binds&#95;all&#95;real&#95;ports&#95;with&#95;unique&#95;ownership</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01759405992925167 | not recorded |
| call | passed | 0.0011464750859886408 | not recorded |
| teardown | passed | 0.0242377370595932 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;bundle&#95;contract&#95;rejects&#95;missing&#95;duplicate&#95;width&#95;and&#95;direction</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01808580383658409 | not recorded |
| call | passed | 0.002011202974244952 | not recorded |
| teardown | passed | 0.023874776903539896 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;legal&#95;control&#95;and&#95;completion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00017367396503686905 | not recorded |
| call | passed | 0.0002879919484257698 | not recorded |
| teardown | passed | 0.00011028419248759747 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;single&#95;error&#95;controls&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011150608770549297 | not recorded |
| call | passed | 0.0009451780933886766 | not recorded |
| teardown | passed | 0.0018513109534978867 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;claim&#95;conflict&#95;is&#95;rejected&#95;by&#95;execution</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015160199953243136 | not recorded |
| call | passed | 0.0008537289686501026 | not recorded |
| teardown | passed | 0.021085604093968868 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;driver&#95;ownership&#95;rejects&#95;duplicate&#95;and&#95;output&#95;claim</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018031794112175703 | not recorded |
| call | passed | 0.0012833760119974613 | not recorded |
| teardown | passed | 0.3007669358048588 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;legal&#95;a&#95;and&#95;d&#95;transactions</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021262714872136712 | not recorded |
| call | passed | 0.01877169101499021 | not recorded |
| teardown | passed | 0.0227482239715755 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;rejects&#95;inflight&#95;reset&#95;and&#95;reports&#95;unfinished&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020130291813984513 | not recorded |
| call | passed | 0.00685783801600337 | not recorded |
| teardown | passed | 0.021015923004597425 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;same&#95;edge&#95;dual&#95;channel&#95;fires&#95;not&#95;lost</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020615480840206146 | not recorded |
| call | passed | 0.007094335043802857 | not recorded |
| teardown | passed | 0.021202429896220565 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;fixture&#95;smoke.py::test&#95;native&#95;dut&#95;is&#95;real</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01402584183961153 | not recorded |
| call | passed | 0.0002718821633607149 | not recorded |
| teardown | passed | 0.020312962122261524 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;a&#95;buffered&#95;fill&#95;and&#95;ordered&#95;drain</summary>

- selftest: false; roles: random; scenario tags: A-BUFFER
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
- Waveform: [results/20261225T124941Z-741576f1/waveforms/main/dut-10.fst](../results/20261225T124941Z-741576f1/waveforms/main/dut-10.fst); DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02281942404806614 | not recorded |
| call | passed | 0.013380253920331597 | not recorded |
| teardown | passed | 0.025065936846658587 | not recorded |

**setup — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout setup; retained/original chars: 67/67; truncated at capture: false): &#91;random&#93; requested&#95;seed=526302 native&#95;fixture&#95;declared&#95;seed=526302<br>

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;a&#95;stream&#95;identity&#95;and&#95;backpressure</summary>

- selftest: false; roles: random; scenario tags: A-FWD-BURST-BACKPRESSURE, A-PASSTHRU
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
- Waveform: [results/20261225T124941Z-741576f1/waveforms/main/dut-9.fst](../results/20261225T124941Z-741576f1/waveforms/main/dut-9.fst); DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02168060396797955 | not recorded |
| call | passed | 0.017616311088204384 | not recorded |
| teardown | passed | 0.025242314906790853 | not recorded |

**setup — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout setup; retained/original chars: 67/67; truncated at capture: false): &#91;random&#93; requested&#95;seed=526302 native&#95;fixture&#95;declared&#95;seed=526302<br>

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;concurrent&#95;a&#95;and&#95;d&#95;channels</summary>

- selftest: false; roles: random; scenario tags: INDEP-CONCURRENT
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
- Waveform: [results/20261225T124941Z-741576f1/waveforms/main/dut-13.fst](../results/20261225T124941Z-741576f1/waveforms/main/dut-13.fst); DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021374594187363982 | not recorded |
| call | passed | 0.0168711191508919 | not recorded |
| teardown | passed | 0.025756692979484797 | not recorded |

**setup — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout setup; retained/original chars: 67/67; truncated at capture: false): &#91;random&#93; requested&#95;seed=526302 native&#95;fixture&#95;declared&#95;seed=526302<br>

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;d&#95;buffer&#95;stream&#95;conservation</summary>

- selftest: false; roles: random; scenario tags: D-BUFFER
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
- Waveform: [results/20261225T124941Z-741576f1/waveforms/main/dut-12.fst](../results/20261225T124941Z-741576f1/waveforms/main/dut-12.fst); DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02171637210994959 | not recorded |
| call | passed | 0.015869141090661287 | not recorded |
| teardown | passed | 0.026245479006320238 | not recorded |

**setup — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout setup; retained/original chars: 67/67; truncated at capture: false): &#91;random&#93; requested&#95;seed=526302 native&#95;fixture&#95;declared&#95;seed=526302<br>

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;d&#95;field&#95;stream&#95;with&#95;mixed&#95;gaps</summary>

- selftest: false; roles: random; scenario tags: D-FIELDS, D-FWD-BURST
- declared_native_seed: 526302; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4394cb845c4fd27d4c9c6d782868c8b0cd640117b02bef7eaa94bbba04c26b5b
- Waveform: [results/20261225T124941Z-741576f1/waveforms/main/dut-11.fst](../results/20261225T124941Z-741576f1/waveforms/main/dut-11.fst); DUT: class: DUTICacheBuffer; source: /home/piyan/XS/workspace/output/task-000019/workspace/ut&#95;project/dut/ICacheBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024641996016725898 | not recorded |
| call | passed | 0.013109856052324176 | not recorded |
| teardown | passed | 0.026841715909540653 | not recorded |

**setup — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout setup; retained/original chars: 67/67; truncated at capture: false): &#91;random&#93; requested&#95;seed=526302 native&#95;fixture&#95;declared&#95;seed=526302<br>

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 49; sha256: 18f14e42fbe353aae04b3bf6d525f9c8f8cb32089622c61b9ea2ec7594a55542
- Receipt signature: 043254faea844c3f3cfd484793d19a718b722eacc3791bb232020f24db8487ae

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T124941Z-741576f1/cases.json](../results/20261225T124941Z-741576f1/cases.json)
- [results/20261225T124941Z-741576f1/junit.xml](../results/20261225T124941Z-741576f1/junit.xml)
- [results/20261225T124941Z-741576f1/manifest.json](../results/20261225T124941Z-741576f1/manifest.json)
- [results/20261225T124941Z-741576f1/receipt.json](../results/20261225T124941Z-741576f1/receipt.json)
- [results/20261225T124941Z-741576f1/stderr.log](../results/20261225T124941Z-741576f1/stderr.log)
- [results/20261225T124941Z-741576f1/stdout.log](../results/20261225T124941Z-741576f1/stdout.log)

<!-- toffee-ut-summary:end -->
