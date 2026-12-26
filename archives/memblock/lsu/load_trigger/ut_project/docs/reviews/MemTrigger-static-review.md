
# MemTrigger 静态候选审查

## 逐源与待确认事项

本轮按 `UTProject(action="inspect")` 返回的 `rtl_paths` 逐份审阅三份已盘点 RTL 源：`MemTrigger/MemTrigger.sv`、`MemTrigger/NewLoadUnit.scala`、`MemTrigger/Debug.scala`。设计规格见 `ut_project/docs/spec/design/MemTrigger.md`，`document_mode=derive`，无 owner 批准的独立规格，全部行为依据仍为 inferred/open。静态审阅后，本阶段对每个候选逐项核对了合法可达性、独立要求与当前签名全量 `results/20261226T051619Z-199919ab` 中的现有原件；候选状态与依据见下方 YAML，未新增仿真或生成 Bug/波形占位。

### MemTrigger/MemTrigger.sv（157 行）

- 端口与位宽（1-42）：4 槽 `matchType[1:0]`/`select`/`timing`/`action[3:0]`/`chain`/`load`/`tdata2[63:0]`、`tEnableVec_0..3`、`debugMode`、`triggerCanRaiseBpExp`、`vaddr[49:0]`、`isVectorUnitStride`、`mask[15:0]`、`isPrf`，仅输出 `triggerAction[3:0]`；无时钟、复位、握手或背压，全部为组合逻辑。
- 命中路径（44-98）：第 44 行把 `vaddr[49:4]` 零扩展为 60 bit 的 `_GEN`；向量路径（`isVectorUnitStride=1`）使用 `!select && !debugMode && tEnable && load`、`_GEN == tdata2[63:4]` 与 `(|(16'h1 << tdata2[3:0] & mask))`，不检查 `isPrf`；标量路径使用 `!select && !debugMode && !isPrf`、`matchType` 为 3 时 `vaddr < tdata2[49:0]`、2 时 `>=`、0 时 `==`、1 时不匹配，并带 `tEnable && load`。运算符优先级核对：`==`/`<`/`>=` 高于 `&`，`<<` 高于 `&`，`&` 高于 `|` 与 `?:`，上述分组与资料一致；`tdata2[63:50]` 仅在向量路径参与 60 bit 比较，标量路径忽略。
- chain 门控（99-142）：槽 0 `canFire = hit & ~chain`；槽 1..3 在前槽 `chain=1` 时要求前槽原始命中（`tiggerVaddrHit_*`，不是前槽 `canFire`）且 `timing` 相等，自身 `chain=1` 禁止触发；槽 3 的命中表达式内联（124-141），与槽 0..2 的表达式逐项一致。未发现 `canFire` 误用或槽号越界。
- 动作聚合（143-155）：任一 `canFire` 槽 `action==4'h1` 优先输出 `4'h1`；否则任一 `canFire` 槽 `action==4'h0` 且 `triggerCanRaiseBpExp=1` 输出 `4'hA`；否则 `4'hF`。与资料 §3 的断点分支 `4'h0` 冲突（候选 S-ACTION-ENC-1），且 `action` 其他编码被静默归入 `4'hF`（候选 S-ACTION-OTHER-1）。
- 状态/时序：无 `always`、寄存器、时钟或复位，无跨拍状态和复位取消义务；控制与位宽静态核对未发现额外逻辑缺陷。

### MemTrigger/NewLoadUnit.scala（相关行 643-664、712-720）

- 第 643 行实例化 `new MemTrigger(MemType.LOAD)`；644-651 行连接 `tdataVec`/`tEnableVec`/`triggerCanRaiseBpExp`/`debugMode`、`vaddr=fullva(VAddrBits-1,0)`、`isVectorUnitStride=accessType.isVector() && VlduType.isUnitStride(fuOpType)`、`mask`、`isPrf=accessType.isPrefetch()`。
- 第 653 行 `noQuery` 时把 `triggerAction` 屏蔽为 `TriggerAction.None`；654 行由 `TriggerAction.isBreakpoint` 得到 `bp`；655-664 行消费 `loadTrigger.io.toLoadStore.triggerVaddr` 与 `triggerMask`，但生成 RTL 未导出这两个端口（候选 S-EXPORT-1）；712-720 行将 `bp` 合入异常和 `uop.trigger`。
- `mask` 的声明不在本文件可见范围，其宽度与 `VLEN/8=16` 的一致性需由上层/类型定义核对（候选 S-MASK-WIDTH-1）；`noQuery`、异常和 `uop.trigger` 属于上层责任，不归入本 DUT 行为结论。

### MemTrigger/Debug.scala（相关行 117-155、212-239、242-331）

- 117-145 行由 `mcontrol6`、`tdata3Match` 和特权级组合出 `triggerEnableVec`/`memAccTriggerEnableVec`，并输出 `memTrigger` 的 `tEnableVec`/`triggerCanRaiseBpExp`/`debugMode`；212-217 行 `CsrTriggerBundle` 与生成端口一致。
- 225-239 行 `BaseTriggerIO` 在 `toLoadStore` 中声明 `triggerAction`、`triggerVaddr`、`triggerMask`；242-299 行 `BaseTrigger` 计算 `lowMatch=UIntToOH(tdata2[lowBitWidth-1:0]) & mask`、`hitVecVectorStride`、`TriggerCheckCanFire` 与动作优先级；281 行用 `TriggerAction.FetchTrigger` 匹配 action、286 行输出 `TriggerAction.MemTrigger`，293-298 行驱动 `triggerVaddr/triggerMask`，但本次生成 RTL 端口未包含这两个输出（S-EXPORT-1）。`TriggerAction` 枚举定义未提供，动作编码冲突无法由源码独立关闭（S-ACTION-ENC-1）。
- 302-331 行 load 版 `MemTrigger`：`getTriggerHitVec` 的标量命中含 `!select && !debugMode && !isPrf` 与 `tEnable && load`；`highBitsEq` 比较 `(vaddr >> lowBitWidth) === (tdata2 >> lowBitWidth)`；load 变体没有 CBO 分支（`isCbo` 缺失时 `getOrElse(false.B)`），与规格一致。

### 待确认残余（不建立行为族）

- 动作编码冲突：资料 `4'h0` 与 RTL `4'hA` 保持 open，expected 未确认前不得计为完成检查。
- 观察边界：`triggerVaddr`/`triggerMask` 在本 DUT 无导出端口，无法用 `triggerAction` 推断其正确性。
- 依据等级：`document_mode=derive`，`design__README.md` 明确未获设计 owner 批准，全部行为依据保持 inferred/open。

## 动态复核与逐项处置

当前签名全量 `results/20261226T051619Z-199919ab`（full_selection，48 PASS / 0 FAIL / 0 ERROR，seed 789854）已覆盖各候选对应的合法输入行为；本轮不安排额外全量或重复仿真，只引用该同轮原件逐项核对：

- S-ACTION-ENC-1：保持 `unconfirmed`。`tests/test_api_functional.py::test_api_action_debug_mode_priority_over_breakpoint` 在真实 DUT 上驱动单槽与多槽 `action=4'h0` 可触发且 `triggerCanRaiseBpExp=1` 的合法样本，checker 按 open 分类（`expected=None`，不计 checked/passed）；同轮 `functional-coverage.json` 的 `memtrigger.action.observed_action` 记录 `breakpoint_4hA=4`、`documented_bp_4h0_conflict=0`，说明 RTL 实测输出为 `4'hA`。因 `R-ACTION-BP` 的 4'hA/4'h0 冲突缺少 owner 确认，不满足 `rtl` 所需 confirmed requirement 条件。
- S-EXPORT-1：`out-of-domain`。`MemTrigger/MemTrigger.sv:1-42` 只导出 `triggerAction[3:0]`，`triggerVaddr/triggerMask` 由上层 `NewLoadUnit.scala:655-664` 承接，本层无观察路径。
- S-VEC-HIGH-1：保持 `unconfirmed`。`tests/test_scenario_templates.py::test_template_vector_mismatch_high60_trunc` 与 `tests/test_api_functional.py::test_api_vector_high60_and_selected_mask_bit` 覆盖 `tdata2[63:50]` 非零样本并 PASS（4'hF），与 inferred 的 60 位零扩展公式一致；缺少 owner 对高位生产者合法域的确认。
- S-ACTION-OTHER-1：保持 `unconfirmed`。`tests/test_scenario_templates.py::test_template_action_none_unsupported` 与 `test_template_action_multi_slot` 覆盖 action=2/3/4/7/A/E/F 并 PASS（4'hF）；缺少 action 合法域与 TriggerAction 枚举确认。
- S-MATCHTYPE-NAPOT-1：保持 `unconfirmed`。`tests/test_scenario_templates.py::test_template_scalar_match_napot` 覆盖 matchType=1 的相等/不等/端点样本并 PASS（4'hF）；缺少 owner 对 matchType=1 语义的确认。
- S-CHAIN-RAW-HIT-1：保持 `unconfirmed`。`tests/test_scenario_templates.py::test_template_chain_raw_not_canfire` 覆盖 (0,1,2) 与 (1,2,3) 的原始命中/canFire 分歧样本并 PASS（后槽 4'h1）；缺少 owner 对 chain 语义的确认。
- S-MASK-WIDTH-1：`out-of-domain`。DUT 端口 `mask[15:0]` 已由 `tests/test_scenario_templates.py::test_template_vector_match_mask_bits` 覆盖位 0..15 正反样本并 PASS；上游 `LoadStageIO.mask` 声明宽度不在本批已盘点源码内，由上层承接。

本轮没有候选满足 `rtl` 分类条件：没有 owner 确认的独立 requirement，当前签名全量也无 FAIL 节点。抽查 `tests/test_api_functional.py::test_api_action_debug_mode_priority_over_breakpoint` 的 `results/20261226T051619Z-199919ab/waveforms/main/dut-6.fst`，`WaveInfo` 仅返回 t=0 初始 x 值，不存在组合稳定后的失败窗口可作 `waveform_evidence`，因此不生成 `rtl` 候选或 Bug 占位。`inferred/open` 依据、断点编码冲突与 `triggerVaddr/triggerMask` 不可观察项保持开放，不因本阶段复核转为 confirmed 或 PASS。

```yaml
kind: static_review
dut: MemTrigger
sources:
  - path: MemTrigger/MemTrigger.sv
    review: "逐项审阅 157 行：端口位宽与组合逻辑（1-42）、标量/向量命中与零扩展（44-98）、四路 chain 门控（99-142）、动作优先级（143-155）。未发现状态/时序问题；候选见 S-ACTION-ENC-1、S-EXPORT-1、S-VEC-HIGH-1、S-ACTION-OTHER-1、S-MATCHTYPE-NAPOT-1、S-CHAIN-RAW-HIT-1。"
  - path: MemTrigger/NewLoadUnit.scala
    review: "审阅 643-664、712-720 的实例化、输入连接、noQuery 屏蔽、triggerVaddr/triggerMask 消费与异常路径；确认 MemTrigger 输入来自 CSR 与 LoadStore，候选见 S-EXPORT-1 与 S-MASK-WIDTH-1。"
  - path: MemTrigger/Debug.scala
    review: "审阅 117-155、212-239、242-331 的 CSR 使能/上下文生成、BaseTrigger 向量/标量命中与动作聚合、triggerVaddr/triggerMask 计算及 load 版 MemTrigger 定义；枚举定义缺失与导出缺口分别见 S-ACTION-ENC-1、S-EXPORT-1。"
candidates:
- id: S-ACTION-ENC-1
  source: MemTrigger/MemTrigger.sv
  line: 154
  hypothesis: 可触发槽 action==4'h0 且 triggerCanRaiseBpExp=1 时 RTL 输出 4'hA，与 design__load-trigger.md §3 的 4'h0 冲突，可能不符合消费者 TriggerAction
    编码；合法触发条件为单槽命中、action=4'h0、triggerCanRaiseBpExp=1。
  status: unconfirmed
  evidence: 动态复核依据：当前签名全量 results/20261226T051619Z-199919ab 中 tests/test_api_functional.py::test_api_action_debug_mode_priority_over_breakpoint
    驱动单槽/多槽 action=4'h0 可触发且 triggerCanRaiseBpExp=1 的合法样本（含 select/chain 抑制 DebugMode 槽后的仅断点对照），checker 按 open 分类（expected=None，不计
    checked/passed）；同轮 functional-coverage.json 的 memtrigger.action.observed_action 记录 breakpoint_4hA=4、documented_bp_4h0_conflict=0，表明真实
    RTL 输出 4'hA。缺少 owner 批准的 TriggerAction 枚举/独立规格（document_mode=derive，R-ACTION-BP basis=open），无法判定期望 4'hA 还是 4'h0，保持 unconfirmed，不声称
    rtl 根因；下一实验：owner 确认断点编码后定义唯一 expected，并对单槽/多槽 bpExp=0/1 成对样本复跑原节点。
- id: S-EXPORT-1
  source: MemTrigger/MemTrigger.sv
  line: 40
  hypothesis: 生成 RTL 只导出 triggerAction[3:0]，未导出 Debug.scala:293-298 计算且 NewLoadUnit.scala:655-664 消费的 triggerVaddr/triggerMask，向量断点
    offset/mask 正确性可能未建立；合法触发条件为向量路径断点命中并进入 vecVaddrOffset/vecTriggerMask 使用路径。
  status: out-of-domain
  evidence: 依据：MemTrigger/MemTrigger.sv:1-42 端口清单只导出 triggerAction[3:0]，无 triggerVaddr/triggerMask；docs/spec/design/MemTrigger.md
    观察精度表 O-TRIGGER-VADDR/O-TRIGGER-MASK 记为未验证并由上层 NewLoadUnit.scala:655-664 承接；Debug.scala:293-298 的赋值在 BaseTrigger 上下文，不在本
    DUT 生成端口。当前签名全量 results/20261226T051619Z-199919ab 也无合法观察路径可采样这两字段。承接：由 NewLoadUnit/上层 owner 确认导出边界，或提供含端口 RTL 后对向量命中样本比较两输出；本层不声称验证其正确性。
- id: S-VEC-HIGH-1
  source: MemTrigger/MemTrigger.sv
  line: 44
  hypothesis: 向量路径把 vaddr[49:4] 零扩展为 60 bit 与 tdata2[63:4] 比较，若生产者允许 tdata2[63:50] 非零则合法向量地址将不匹配；合法触发条件为 isVectorUnitStride=1、其余抑制条件解除、vaddr[49:4]==tdata2[63:4]
    且 tdata2[63:50]!=0。
  status: unconfirmed
  evidence: 动态复核依据：当前签名全量 results/20261226T051619Z-199919ab 中 tests/test_scenario_templates.py::test_template_vector_mismatch_high60_trunc（tdata2
    bit50/bit63 非零与高 60 位单 bit 不等均 4'hF，正对照 4'h1）与 tests/test_api_functional.py::test_api_vector_high60_and_selected_mask_bit（tdata2
    bit50 非零 4'hF）均 PASS，RTL 行为与 inferred 公式 {14'h0,vaddr[49:4]}==tdata2[63:4] 一致。缺少设计 owner 对 tdata2[63:50] 生产者合法域的确认（design
    规格 inferred/open），无法排除上游合法配置高位非零，故保持 unconfirmed；下一实验：owner 确认高位生产约定后，按确认语义定义 expected 并对高位全零/非零成对样本复跑。
- id: S-ACTION-OTHER-1
  source: MemTrigger/MemTrigger.sv
  line: 143
  hypothesis: 可触发槽 action 取 4'h2..4'hF 时被静默当作无动作并输出 4'hF，若 CSR/上层允许其他 TriggerAction 编码则可能丢失动作；合法触发条件为单槽命中且 action 取非 0/1 编码。
  status: unconfirmed
  evidence: 动态复核依据：当前签名全量 results/20261226T051619Z-199919ab 中 tests/test_scenario_templates.py::test_template_action_none_unsupported（action=2/3/4/7/A/E/F
    且 bpExp=0/1 均 4'hF）与 test_template_action_multi_slot（action=2/3/E 组合 4'hF）均 PASS，RTL 对非 0/1 编码静默输出 4'hF。缺少 owner 对 CSR/上层
    action 合法域与 TriggerAction 枚举的定义（design 规格仅列 4'h1/4'h0、其它未定义，inferred/open），无法判定这些编码是否合法或应映射其他动作，保持 unconfirmed；下一实验：owner
    确认 action 合法域与编码语义后，对每种合法编码构造单槽命中样本并更新 expected 复跑。
- id: S-MATCHTYPE-NAPOT-1
  source: MemTrigger/MemTrigger.sv
  line: 55
  hypothesis: 标量路径 matchType=2'h1 (NAPOT) 始终不匹配，若上游按 RISC-V NAPOT 语义配置该编码则合法地址触发会丢失；合法触发条件为 isVectorUnitStride=0、其余抑制解除、matchType=1。
  status: unconfirmed
  evidence: 动态复核依据：当前签名全量 results/20261226T051619Z-199919ab 中 tests/test_scenario_templates.py::test_template_scalar_match_napot
    驱动 matchType=1 的相等/小于/大于/端点样本均输出 4'hF 且 PASS，RTL 行为与 design__load-trigger.md §3 'NAPOT=1 不匹配' 的 inferred 分支一致。该文档由验证侧整理、未获
    owner 批准（document_mode=derive），缺少独立确认 matchType=1 预期语义，无法排除上游按 RISC-V NAPOT 语义配置时合法触发丢失，保持 unconfirmed；下一实验：owner 确认 matchType=1
    语义后，按确认语义定义 expected 并与 matchType=0/2/3 对照复跑。
- id: S-CHAIN-RAW-HIT-1
  source: MemTrigger/MemTrigger.sv
  line: 102
  hypothesis: 链门控在前槽 chain=1 时只要求前槽原始命中 tiggerVaddrHit_0 且 timing 相等，不要求前槽自身可触发；若前槽自身 chain=1（被禁止触发）仍可能放行后槽，链语义可能与“前槽可触发才延续”不同；合法触发条件为相邻槽
    chain_0=1、hit_0=1、hit_1=1、timing 相等且 slot1 chain=0。
  status: unconfirmed
  evidence: 动态复核依据：当前签名全量 results/20261226T051619Z-199919ab 中 tests/test_scenario_templates.py::test_template_chain_raw_not_canfire
    构造 (0,1,2) 与 (1,2,3) 三槽：中间槽 chain=1 且原始命中（自身 canFire=0）、后槽 chain=0 原始命中且 timing 相等时后槽触发 4'h1；中间槽原始不命中或 timing 不等时 4'hF，均
    PASS；tests/test_api_functional.py::test_api_chain_prev_timing_gate 另覆盖相邻槽 timing/前槽原始命中对照。RTL 按前槽原始命中（非 canFire）门控，与 inferred
    资料一致。缺少 owner 对 chain 语义（原始命中 vs 可触发才延续）的确认（R-CHAIN-GATE basis=inferred），保持 unconfirmed；下一实验：owner 确认 chain 语义后，若改为 canFire
    门控需更新独立模型并复跑成对样本。
- id: S-MASK-WIDTH-1
  source: MemTrigger/NewLoadUnit.scala
  line: 650
  hypothesis: NewLoadUnit 将 mask 直接连接到 16 bit 的 fromLoadStore.mask，若上游 LoadStageIO 的 mask 宽度不等于 VLEN/8=16，可能发生静默截断或零扩展并改变向量命中；合法触发条件为向量路径
    mask 高位或宽度相关的非零字节。
  status: out-of-domain
  evidence: 依据：MemTrigger/MemTrigger.sv:33-37 端口 mask 固定为 16 bit，docs/spec/design/MemTrigger.md 记录 VLEN/8=16 且 mask 生产者约定由上层承接；NewLoadUnit.scala:650
    直连 fromLoadStore.mask，其声明宽度来自本批未盘点/未提供的 LoadStageIO 类型定义，无法由 MemTrigger 本层 RTL 证实或证伪截断。当前签名全量 results/20261226T051619Z-199919ab
    中 tests/test_scenario_templates.py::test_template_vector_match_mask_bits 与 test_template_vector_mismatch_mask 已覆盖 DUT
    端口 mask 位 0..15（含 bit15）正反样本并 PASS，说明 DUT 端口 16 bit 行为符合 inferred 公式；上游类型宽度与连接截断属 NewLoadUnit/LoadStageIO 责任。承接：由上层 owner
    核对 LoadStageIO.mask 声明与 VLEN 配置。
```
