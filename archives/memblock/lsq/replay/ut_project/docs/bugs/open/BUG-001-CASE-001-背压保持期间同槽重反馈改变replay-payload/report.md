
# BUG-001-CASE-001 · LoadQueueReplay：s1 背压保持期间同槽 need_rep=1 反馈改变导出 replay payload

**项目/版本**：LoadQueueReplay Toffee UT，当前签名全量 `results/20261226T020915Z-32bcc142`；native build `511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f`，seed 404775。

**主题**：s1 已有效且 `io_replay_0_ready=0` 背压保持期间，对同槽合法提交 `isLoadReplay=1, need_rep=1` 反馈后，导出的 `io_replay_0_bits_vaddr` 由 64 变为 136，违反 LRQ-HOLD 的背压期间 payload 稳定约束。

**依据**：设计规格 `ut_project/docs/spec/design/LoadQueueReplay.md` 的 LRQ-HOLD（basis inferred）与验证规格 `ut_project/docs/spec/verification/LoadQueueReplay.md` 的 SC-HOLD-BACKPRESSURE-STABLE；本节点 call 阶段 checker 诊断；静态候选 S-S1-PAYLOAD-HOLD-6。当前 LRQ-HOLD 为 inferred 且 WaveInfo 无波形原件，分类 unconfirmed。

**报告状态**：FAIL / open / unconfirmed；未修复、未复验。

## 1. Bug 概述

复位释放后分配 1 个槽（lane 0），以 C_DR 首次入队（vaddr=0x40，即 64，pdest=0x21），并在 `ready=(0,0,0)` 下等待到 lane 0 的 `io_replay_0_valid=1` 进入 s1 保持。此时同槽以 `isLoadReplay=1, need_rep=1` 反馈更新为 C_WF、vaddr=0x88（136）、pdest=0x77；该反馈在上升沿被接受后，下一拍仍保持 `io_replay_0_valid=1` 且 `io_replay_0_ready=0`，但 checker 对真实 DUT 输出端口的采样报告 `io_replay_0_bits_vaddr` 从 cycle 7 的 64 变为 cycle 8 的 136（`checker.LqrCheckerError: cycle 8: lane 0 payload 'io_replay_0_bits_vaddr' changed under backpressure: previous=64, current=136`）。这说明背压保持期间导出 payload 未保持稳定；当前仅有 checker 的端口采样原始诊断与源码核对，未取得同轮原始波形原件。

## 2. 问题摘要

| 项目 | 内容 |
|---|---|
| 模块 | LoadQueueReplay 顶层 s1 保持级与 `io_replay_0` 输出路径（候选 S-S1-PAYLOAD-HOLD-6） |
| 触发条件 | 单槽首次入队后 s1 有效且 ready=0；同槽在背压保持期间收到被接受的 `isLoadReplay=1, need_rep=1` 反馈并更新 vaddr |
| 直接错误 | 期望背压保持期间 `io_replay_0_bits_vaddr` 保持 64；实测 cycle 8 变为 136 |
| 受影响机制 | s1 仅寄存选择 one-hot 与部分 uop 字段，vaddr 等输出由槽位寄存器组合读出；同槽反馈更新槽位寄存器后组合输出随变 |
| 最终现象 | 接收端 ready=0 等待第一次握手时，lane 0 的导出 replay payload 已改变 |
| Bug 类型 | 原因未确认（unconfirmed）：真实 checker FAIL 已观察，但 LRQ-HOLD 依据仍 inferred、合法时序边界待设计负责人确认、同轮波形未采集 |
| 修复原则 | 先确认“s1 有效且 ready=0 时对同槽发 need_rep=1 反馈”是否属合法上游时序及 LRQ-HOLD 合同；若合法，s1 背压保持期间同一 UID 的全部导出 payload 必须逐位稳定，直到握手或取消 |

## 3. 相关硬件架构

LoadQueueReplay 顶层有 36 个槽（3 bank × 12，slot % 3 固定映射输出 lane），`io_alloc_0..2` 无 ready，经真实 BitMapFreeList_2 分配并输出 6-bit `io_allocIndex_0..2`；`io_enq_0..2` 无 enq_ready，接受条件为 `valid && !cancelEnq && allocated(schedIndex)`；`io_replay_0..2` 为 valid/ready 握手输出，数据包括 `io_replay_i_bits_vaddr[49:0]`、`fullva[63:0]`、`size`、`mask`、`mshrId` 等。s0 组合选择后写入 s1 保持级 `s1_oldestSel_0_bits_r`（每 bank 一组），`io_replay_0_valid` 由 s1 valid/flush/redirect 条件输出。本节点未录得波形，无法给出实际层次前缀；以下使用导出顶层端口名及 RTL 内部符号名，不伪造波形路径或时间戳。

## 4. 正常行为与规范依据

`ut_project/docs/spec/design/LoadQueueReplay.md` 的 LRQ-HOLD 规定：s1 在 ready=false 时保持同一槽位 UID 与全部适用 payload，不重复调度；s1 仅在 ready 握手、redirect 取消或允许换入时更新。验证规格 SC-HOLD-BACKPRESSURE-STABLE 要求在 ready=0 期间 valid 保持 1 且 UID、replayQueueIdx 与全部适用 payload 字段逐位稳定。按该场景，前态已观察到 s1 有效并记录 vaddr=64，保持 ready=0，随后对同槽提交被接受的 `isLoadReplay=1, need_rep=1` 反馈；预期下一次采样仍为 vaddr=64。需注明：本轮 document_mode=derive，无启动时提供的独立输入文档，LRQ-HOLD 的 basis 仍为 inferred，因此该预期虽与既有规格/检查器一致，尚非独立 confirmed 合同；分类保持 unconfirmed。复现入口为当前全量中的精确节点（如需定向复跑：`RunToffee(targets=["tests/test_static_candidates.py::test_static_s1_same_slot_refeed_payload_stable"], seed=404775)`）。

## 5. 当前 RTL 行为

受验文件 `LoadQueueReplay/LoadQueueReplay.sv`（build 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f）：

- L15406-L15435（lane 0 入队/反馈接受分支 `else if (_GEN_188)`）在时钟沿把 `vaddr_0 <= io_enq_0_bits_vaddr`（L15434）写入槽位 0 的 vaddr 寄存器；同槽 need_rep=1 反馈被接受后会把槽位 vaddr 从 0x40 更新为 0x88。
- L4354-L4366 的 `replay_req_vaddr` 由 `s1_oldestSel_0_bits_r[0] ? vaddr_0 : 50'h0` 等 one-hot 项组合选通得到；L23682 `assign io_replay_0_bits_vaddr = replay_req_vaddr;` 把它直接导出到端口。因此 s1 有效时，只要被选槽的 `vaddr_0` 改变，导出端口随组合传播改变。
- L19947-L19972 的 s1 选择寄存器 `s1_oldestSel_0_bits_r` 仅在 `if (s1_can_go_0)` 时更新；L4367-L4369 的 `s1_can_go_0` 取决于冷却、s1 空/握手（`_lastReplay_WIRE_0`）、`s1_flushed` 与 `s1_needFlush`，不包含“同槽反馈时锁存当前 payload”。因此 ready=0 保持期选择位不变，而槽位 vaddr 被同槽反馈改写后，组合输出 `io_replay_0_bits_vaddr` 随之改变。

上述源码路径与静态候选 S-S1-PAYLOAD-HOLD-6 的假设一致；本节点无原始波形，不能从波形读出精确信号时间，以上为依据同轮 FAIL 采样值与源码行的行为解释。

## 6. 缺陷触发过程

| 阶段／时刻 | 硬件事务与输入引脚 | 内部判定或状态 | 输出：期望／实测 |
|---|---|---|---|
| 前态 | 异步复位后释放；分配 1 个合法槽（lane 0），ready=(0,0,0)；首次入队 C_DR（isLoadReplay=0、need_rep=1、vaddr=0x40、pdest=0x21）并被接受 | 槽位 allocated、scheduled；s0 选中进入 s1 | cycle 7 采样到 lane 0 `io_replay_0_valid=1`、`replayQueueIdx` 匹配槽号，记录 payload（vaddr=64） |
| 触发及首错 | 保持 ready=(0,0,0)；同槽驱动反馈 isLoadReplay=1、need_rep=1、C_WF、vaddr=0x88（136）、pdest=0x77，被接受为 refeed（测试断言 accepted 且 kind=refeed） | 反馈写入槽位 vaddr_0=0x88；s1 选择位保持；`s1_can_go_0` 在 ready=0 无握手/无 redirect 时不触发 | 下一上升沿采样（cycle 8）checker `_check_hold` 报 `io_replay_0_bits_vaddr` previous=64 current=136；期望保持 64 |
| 结果可见 | 测试在断言/lane 采样处停止；call 阶段 FAIL，teardown 正常完成 | 未观察到后续握手或反馈结清；未采集波形（waveform_errors） | 首个对外违约事件为 cycle 8 的导出 vaddr 变化；其他 payload 字段/UID/pdest 是否同时变化未继续观察 |

## 7. 设计意图与边界

必须保持的邻近行为：s1 ready=0 期间同一 UID 的 valid 与全部导出 payload（含 vaddr/fullva/size/mask/mshrId/派生标志）逐位稳定；非匹配 redirect 不应取消保持项；匹配 redirect 取消保持项；握手后换入或下次选择应使用最新反馈元信息；不同槽反馈不得改变当前保持项。边界与未决：LRQ-OWNER 允许已调度槽收到 need_rep=1 反馈更新元信息，但“在 s1 仍有效且 ready=0 的同一窗口内发同槽反馈”是否属于合法上游 LDU 时序，需设计负责人裁定；若属合法域则本 FAIL 指向保持级锁存缺口，若上游保证不在该窗口内反馈则需在合同/合法域显式规定并由验证侧调整激励，不能直接删除或放宽保持断言。未导出字段不参与比较，也不据此声称已覆盖。

## 8. 故障传播与影响

在该背压窗口内，接收端尚未完成握手却可能看到更新后的 vaddr（0x88，即 136 而非原 0x40/64），若其按当前端口值采样，会把同槽反馈的新地址当作原已调度请求的地址，造成首次重放携带新元信息。已实测的仅是 checker 对导出 vaddr 从 64 到 136 的采样变化与测试的 FAIL；checker 在首个差异处抛出，其他导出 payload 字段（size/mask/mshrId/派生标志等）是否同时变化、是否影响后续握手/反馈生命周期均未在本节点继续观察。未验证不同背压长度、其他 lane、redirect 并发或真实上游消费者行为。

## 9. 根因分析

已观察事实支持“s1 未锁存全部 payload，导出字段从槽位寄存器组合读取”的机制：s1 选择位只在 `s1_can_go_0` 更新（L19947-L19972）；`io_replay_0_bits_vaddr` 由 `replay_req_vaddr` 经 one-hot 组合选通 `vaddr_0..vaddr_33`（L4354-L4366、L23682）；同槽反馈在 L15406-L15435 等入队分支更新 `vaddr_0`。因此在选择位不变的情况下，槽位 vaddr 更新会直接改变导出端口。仍存在的解释与未决项：（1）LRQ-HOLD 缺少独立 confirmed 文档，预期本身为 inferred；（2）合法域问题：同槽 need_rep=1 反馈在 s1 背压保持期是否允许，上游 LDU/设计负责人未确认；（3）无原始波形，无法核对引脚级时间戳、时钟沿与确切信号变化窗口，也无法排除 checker 采样相位争议（当前 checker 使用真实 transfer.value 的上一/当前拍比较，且已有 hold 正负对照自检通过）。在这些证据补齐前不将本 case 标为 rtl 或 verification。

## 10. 修复建议

待设计负责人裁定同槽 need_rep=1 反馈在 s1 背压保持期的合法性，并提供 LRQ-HOLD 的独立合同。若确认合法且要求保持：候选修复方向（未应用／未复验）是在 s1 装入/更新前把被选槽的 vaddr/fullva/size/mask/mshrId/cause 派生等全部导出 payload 锁存进 s1 寄存器，并让 L4354-L4366 等组合选择或 L23682 输出改用 s1 锁存值，直到 s1_can_go_0 重新选入或取消；相邻合法行为必须保持：非反馈路径下 payload 仍逐字段等于入队保存值/独立派生规则，握手后新选择使用最新槽位元信息，redirect/复位清空保持项。若确认该反馈窗口不属合法域，则应修订合法域/合同与激励说明，不通过删断言或放宽 checker 消除该节点。

## 11. 修复前后行为对比

| 条件 | 修前实测 | 修后预期 | 修后实测 |
|---|---|---|---|
| 原失败输入（s1 有效且 ready=0，同槽 need_rep=1 反馈更新 vaddr=0x88） | cycle 8：`io_replay_0_bits_vaddr` 64→136，call FAIL | 背压保持 vaddr=64 直至握手/取消 | 未复验 |
| 相邻对照（不同槽反馈 / 握手后同槽再反馈 / 非匹配 redirect） | 本 CASE 未单独测量；当前全量中 SC-OWNER-LIFECYCLE、SC-OWNER-REFEEDBACK-AGE、SC-HOLD-BACKPRESSURE-STABLE 其他节点 PASS（原节点=FAIL 除外） | 不同槽反馈不影响保持 payload；握手后/下次选择使用更新后元信息；非匹配 redirect 不影响保持项 | 未复验 |

## 12. 结论

当前全量 `results/20261226T020915Z-32bcc142` 中该节点真实 FAIL：checker 在 cycle 8 报 lane 0 `io_replay_0_bits_vaddr` 在背压期间由 64 变为 136，本报告保留原判。由于 LRQ-HOLD 仍为 inferred、合法上游时序待确认且 WaveInfo 无波形原件（`UT_WAVEFORM_INVALID`），分类保持 unconfirmed；不能仅凭本条残余或后续 Check 通过宣称硬件通过。关闭条件：设计负责人确认合法域与独立需求依据，完成候选修复或合同裁定；操作者修复 trace/波形采集后对原节点补采同轮 WaveInfo；验证侧复跑原节点及不同槽反馈/握手后重反馈等对照并记录修后 run 与结果。

## 13. 参考信息

运行：`results/20261226T020915Z-32bcc142`（full_selection=true，seed 404775，build `511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f`；95 tests：94 PASS / 1 FAIL，其中该节点为唯一 FAIL）。

完整 nodeid：`tests/test_static_candidates.py::test_static_s1_same_slot_refeed_payload_stable`（SC-HOLD-BACKPRESSURE-STABLE，selftest=false，roles=[]，declared_native_seed=404775；native DUT DUTLoadQueueReplay）。

同轮原件：`results/20261226T020915Z-32bcc142/cases.json`（phases.call.failure 含 `checker.LqrCheckerError: cycle 8: lane 0 payload 'io_replay_0_bits_vaddr' changed under backpressure: previous=64, current=136`）、`manifest.json`、`receipt.json`、`stdout.log`；`waveform_errors=["Native DUT produced no waveform; check trace build and registration before simulation"]`（未采集到波形，不能引用波形时间/取值）。

受验 RTL 定位：`LoadQueueReplay/LoadQueueReplay.sv` L4354-L4366（`replay_req_vaddr` 组合选择）、L23682（`assign io_replay_0_bits_vaddr = replay_req_vaddr`）、L19947-L19972（s1 选择位仅在 `s1_can_go_0` 更新）、L4367-L4369（`s1_can_go_0` 条件）、L15406-L15435（入队反馈写 `vaddr_0`）。

独立需求：LRQ-HOLD（`ut_project/docs/spec/design/LoadQueueReplay.md`，basis inferred）；场景 SC-HOLD-BACKPRESSURE-STABLE（`ut_project/docs/spec/verification/LoadQueueReplay.md`）；静态候选 S-S1-PAYLOAD-HOLD-6（`ut_project/docs/reviews/LoadQueueReplay-static-review.md`）。WaveInfo 调用返回 `UT_WAVEFORM_INVALID`（无 recorded waveform）。

- 交付波形：本轮未登记本例的 DUT 波形。
- 核验记录：`FAIL` / `unconfirmed`；`results/20261226T020915Z-32bcc142`；`tests/test_static_candidates.py::test_static_s1_same_slot_refeed_payload_stable`；[原运行的本例日志](original.log)。
