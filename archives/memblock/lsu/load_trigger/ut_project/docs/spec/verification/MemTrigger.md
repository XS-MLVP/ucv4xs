
# MemTrigger 验证规格

## 范围与依据

本规格对应阶段 4-functional_specification_refine，依据 `ut_project/docs/spec/design/MemTrigger.md` 维护场景、行为矩阵与独立判据。本轮 `document_mode=derive`，无 owner 批准的独立输入文档，所有 `oracle` 与要求保持 `inferred` 或 `open`（承接设计规格中的依据等级），本文件不填写尚未执行的 pass/fail，也不声称已仿真验证。

MemTrigger 是纯组合模块，没有时钟、复位、valid/ready 握手或背压端口，不存在跨拍历史、保持电平、在途事务或取消副作用。本层唯一可观察输出是 `tdataVec_io_toLoadStore_triggerAction[3:0]`，由当前输入向量经组合传播决定；检查在输入变化并完成组合稳定后的采样点进行，不是时钟沿采样。

硬件事务接口角色如下（供各场景复用）：

- 生产者 A（CSR trigger 配置）：通过 `tdataVec_io_fromCsrTrigger_tdataVec_0..3_*`、`tdataVec_io_fromCsrTrigger_tEnableVec_0..3`、`tdataVec_io_fromCsrTrigger_debugMode`、`tdataVec_io_fromCsrTrigger_triggerCanRaiseBpExp` 送入每槽 `matchType/select/timing/action/chain/load/tdata2`、使能与全局控制。
- 生产者 B（LoadStore 本次 load）：通过 `tdataVec_io_fromLoadStore_vaddr[49:0]`、`tdataVec_io_fromLoadStore_isVectorUnitStride`、`tdataVec_io_fromLoadStore_mask[15:0]`、`tdataVec_io_isPrf` 送入本次访问属性。
- 接收者与检查点：下游 `NewLoadUnit` 消费 `tdataVec_io_toLoadStore_triggerAction[3:0]`；本层在输入稳定后对该输出端口采样并与独立公式比较。内部 `tiggerVaddrHit_*`、`triggerCanFireVec_*` 不是端口，仅用于定位，不构成 oracle 或外部答案。
- 观察边界：`triggerVaddr`、`triggerMask` 未出现在本 DUT 端口，由上层 `NewLoadUnit.scala:655-664` 承接，本层不声称可观察或已验证；`noQuery` 屏蔽、断点异常置位与 `uop.trigger` 写入由 `NewLoadUnit.scala:653-664,712-720` 承接。

## 行为等价类划分

以下类别按“合法输入前提与历史 × 响应结果域”划分；MemTrigger 无历史状态，所有类别的前态仅为当前输入向量。大空间（4 槽 × 多字段）不要求全笛卡尔积：单槽隔离覆盖每类单维边界，再以定向多槽组合覆盖动作优先级、chain 相邻槽与代表性强抑制交叉；完整组合未逐一枚举的范围保留为残余说明，不冒充全空间证明。

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/比较位置 | 状态 |
|---|---|---|---|---|---|
| SC-EQ / SC-GE / SC-LT / SC-NAPOT | 单槽 `isVectorUnitStride=0`，抑制条件关闭，matchType 取 0/2/3/1，覆盖 vaddr 与 tdata2[49:0] 的等于、小于、大于及 0/max 边界 | 四种 matchType 产生不同比较方向与不匹配语义，不能合并 | 每类有至少一个使其成立或不成立的边界样本，可区分错误比较方向 | 组合稳定后比较 `triggerAction` 与独立标量公式 | planned |
| SC-HIGHBITS | 标量匹配成立时令 `tdata2[63:50]` 非零，低位不变 | 标量路径只比较 `tdata2[49:0]`，高位忽略是独立易漏点 | 错误地把高位纳入比较会由命中变不命中 | 比较高位全 0 与高位非零同义样本的 `triggerAction` | planned |
| SC-SUPPRESS | 标量匹配正对照成立，分别单独置 select=1、debugMode=1、isPrf=1、tEnable=0、load=0 | 五个抑制源来自不同字段，需分别成对正反对照 | 任一抑制漏接会使本应 4'hF 的样本变为动作值 | 每个抑制条件与未抑制正对照各比较一次 `triggerAction` | planned |
| VEC-HIGH / VEC-TRUNC | `isVectorUnitStride=1`，比较 `vaddr[49:4]` 与 `tdata2[63:4]`，含 `tdata2[63:50]` 非零与单 bit 不等 | 60 位零扩展比较与高位截断是独立边界 | 直接比较 64 位或忽略高位会把不匹配误判为命中 | 比较高 60 位相等、单 bit 不等、高位非零样本 | planned |
| VEC-MASK | 向量地址相等，`tdata2[3:0]` 取 0..15 选择 mask 位，配仅该位为 1、其他位为 1 而选中位为 0、mask 全 0/全 1 | mask 选择语义与“任意 mask 非零”不同 | 错把“mask 任意位为 1”当命中会在选中位为 0 时误判 | 对 16 个选择位及选中位为 0 样本比较 `triggerAction` | planned |
| VEC-ISPRF | 向量命中与不命中各配 isPrf=0/1 | 向量路径不检查 isPrf，与标量路径不同 | 错把标量抑制规则用于向量会使 isPrf=1 命中样本变 4'hF | 四类交叉样本比较 `triggerAction` | planned |
| CHAIN-SELF | 槽 0..3 逐一命中且自身 chain=1，正对照 chain=0 | 自身 chain 禁止触发独立于前槽门控 | 漏掉自身 chain 项会使该槽错误触发 | 每槽 chain=1 与 0 对照各比较一次 | planned |
| CHAIN-PREV | 相邻槽对 (0,1)、(1,2)、(2,3)，前槽 chain=1，配前槽原始命中/不命中、timing 相等/不等、前槽 chain=0 对照 | 相邻槽门控与 timing 比较是独立规则 | 错用 timing 或漏掉前槽命中会改变后槽触发结果 | 每对槽的四类配置比较后槽 action 输出 | planned |
| CHAIN-RAW | 三槽 (0,1,2) 与 (1,2,3)：前槽原始命中为 1 但其自身 canFire 为 0，后槽 timing 相等 | 门控引用前槽原始命中而非前槽 canFire，是易混淆点 | 错误地把 canFire 当前槽门控会错误阻塞后槽 | 原始命中 1 与 0 的成对样本比较后槽输出 | planned |
| ACT-DMODE | 可触发槽 action=4'h1，含单槽、多槽、与 action=4'h0 共存及 bpExp=0/1 | DebugMode 的 any 聚合与优先级是独立规则 | 断点优先或漏聚合会在共存样本产生 4'hA/4'h0 而非 4'h1 | 共存与多槽样本比较 `triggerAction` 与独立聚合公式 | planned |
| ACT-BP | 可触发槽 action=4'h0 且 bpExp=1；另设不可触发候选、bpExp=0 屏蔽样本 | 断点动作编码存在资料与 RTL 冲突；可触发门控是独立规则 | bpExp=0 漏门控会误出断点；启用分支编码未确认不能判 pass | 编码确认前仅比较不可触发与 bpExp=0 分支；启用分支保留 gap | gap/planned |
| ACT-NONE | 无槽命中、命中槽 action 非 0/1、断点被 bpExp=0 屏蔽 | 默认无动作输出 4'hF 是独立结果域 | 未命中或未定义 action 误入断点/DebugMode 分支会产生非 4'hF | 各无动作来源比较 `triggerAction` 均为 4'hF | planned |
| OBS-BOUNDARY | 向量断点的 `triggerVaddr/triggerMask` 消费需求与上层异常处理 | 本层无对应导出端口或职责 | 无法从 triggerAction 推断这两个字段或上层行为 | 不在本层比较，记录为 out-of-domain/残余 | out-of-domain |

## 类别 × 结果域矩阵

结果域按本 DUT 实际可观察的 `triggerAction` 语义划分：命中聚合为 DebugMode（4'h1）、命中聚合为断点动作（编码冲突 open）、无动作/被抑制（4'hF），以及不适用于纯组合模块的时序/状态域。表中 pass/fail 留待后续同轮真实运行填写，本阶段仅给 planned/gap/na/out-of-domain。

| 行为族 × 结果域 | 命中→DebugMode (4'h1) | 命中→断点动作 (4'h0/4'hA open) | 无动作/抑制 (4'hF) | na/out-of-domain |
|---|---|---|---|---|
| G-SCALAR | planned：S-SCALAR-MATCH-EQ/GE/LT/HIGHBITS 配 action=4'h1 | gap：S-ACTION-BP-ENABLED 因 4'h0 与 4'hA 冲突 deferred | planned：S-SCALAR-MATCH-NAPOT、五个 S-SCALAR-SUPPRESS-*、S-ACTION-NONE-UNSUPPORTED | na：无时钟/复位/握手/背压结果域 |
| G-VEC | planned：S-VEC-MATCH-HIGH60/MASK-BITS/ISPRF | gap：S-ACTION-BP-ENABLED 同一编码冲突 | planned：S-VEC-MISMATCH-HIGH60-TRUNC、S-VEC-MISMATCH-MASK、四个 S-VEC-SUPPRESS-* | out-of-domain：triggerVaddr/triggerMask 未导出，由 NewLoadUnit 承接 |
| G-CHAIN | planned：S-CHAIN-PREV-TIMING、S-CHAIN-RAW-NOT-CANFIRE 的后槽命中 | gap：S-ACTION-BP-ENABLED 同一编码冲突且需 chain 门控后断点分支 | planned：S-CHAIN-SELF 与 chain/timing 不满足时的阻塞样本 | na：无状态历史/背压/取消域 |
| G-ACTION | planned：S-ACTION-DMODE、S-ACTION-DMODE-PRIORITY、S-ACTION-MULTI-SLOT | gap：S-ACTION-BP-ENABLED（owner 未确认 TriggerAction 编码）；planned：S-ACTION-BP-PRECONDITION 不可触发时 4'hF | planned：S-ACTION-NONE-DEFAULT、S-ACTION-NONE-BP-DISABLED、S-ACTION-NONE-UNSUPPORTED | out-of-domain：noQuery 屏蔽、异常置位与 uop.trigger 由 NewLoadUnit 承接 |

## 独立判据来源与代表性错误算法

| 判据范围 | 独立来源与条款 | 适用域 | basis | 局限与待确认 |
|---|---|---|---|---|
| 标量匹配 | `MemTrigger/design__load-trigger.md#3-语义`；`matchType` 0=相等、2=>=、3=<、1=不匹配 | isVectorUnitStride=0，抑制条件关闭 | inferred | 无 owner 批准独立规格，合法输入域未确认 |
| 标量抑制 | 同文档 §2-3；`!select && !debugMode && !isPrf && tEnable && load` | 标量路径 | inferred | debugMode/select/isPrf 合法共存关系未确认 |
| 向量匹配 | 同文档 §2-3；`{14'h0,vaddr[49:4]}==tdata2[63:4]` 且 `|(16'h1<<tdata2[3:0]) & mask` | isVectorUnitStride=1 | inferred | mask 与 tdata2[3:0] 生产者约定未确认 |
| 向量抑制 | 同文档 §2-3；select/debugMode/tEnable/load 抑制，isPrf 不参与 | 向量路径 | inferred | 无 owner 合法域；isPrf 忽略语义待确认 |
| chain 门控 | 同文档 §3；自身 chain=1 禁止触发；前槽 chain=1 要求前槽原始命中且 timing 相等 | 四槽相邻槽对 | inferred | CSR chain/timing 合法配置未确认 |
| 动作聚合 | `MemTrigger/Debug.scala:278-296` 与设计规格；any(DebugMode)→4'h1，any(Breakpoint 且 bpExp)→断点，否则 4'hF | 所有可触发槽 | inferred（断点分支 open） | 断点 4'h0 与 4'hA 冲突未解决；action 非 0/1 编码语义未定义 |
| 观察边界 | `MemTrigger.sv` 端口清单与 `NewLoadUnit.scala:655-664` | 本层输出 | inferred | triggerVaddr/triggerMask 无导出端口，本层不证明 |

独立 oracle 不使用 DUT 内部信号或 RTL 边界表达式照抄为答案：模型从文档公式按输入历史直接计算每槽 raw hit 与 canFire，再按优先级聚合动作。代表性错误算法与区分样本：标量把 `tdata2[63:50]` 纳入比较（被 SC-HIGHBITS 区分）、把 matchType=1 当相等（被 SC-NAPOT 区分）、向量把 50 位 vaddr 直接零扩展为 64 位比较（被 VEC-TRUNC 区分）、向量只判 mask 任意位非零而非选中位（被 VEC-MASK 区分）、向量套用 isPrf 抑制（被 VEC-ISPRF 区分）、chain 用前槽 canFire 替代原始命中（被 CHAIN-RAW 区分）、忽略槽自身 chain（被 CHAIN-SELF 区分）、断点优先于 DebugMode（被 ACT-DMODE 区分）、忽略 bpExp 门控（被 ACT-NONE 区分）。断点启用分支的错误算法 4'h0/4'hA 无法在当前依据下判定，保留为 open 而不做单向对齐。

## 场景与完成义务

所有场景为纯组合传播事务：生产者 A/B 在同一时刻给出完整输入向量，无握手、无单周期事件、无保持电平要求；接收者在输入稳定后的组合求值点检查 `tdataVec_io_toLoadStore_triggerAction[3:0]`。每个场景的完成义务均为：所列每个样本恰完成一次输入稳定后采样与逐位比较，无未比较样本、无输出以外的副作用，差异保留为证据而非放宽断言。下表及 YAML 中的 expected 均为独立 oracle 口径，不表示已执行。

```yaml
kind: verification
dut: MemTrigger
behavior_matrix:
  - scenario: S-SCALAR-MATCH-EQ
    outcome: 标量 matchType=0 相等命中→DebugMode(4'h1)
    status: planned
  - scenario: S-SCALAR-MATCH-EQ
    outcome: 背压/复位取消/在途事务结果域
    status: na
    reason: MemTrigger 无时钟、复位、valid/ready 与背压端口，输出仅由当前输入组合决定，该结果域不适用
  - scenario: S-SCALAR-MATCH-GE
    outcome: 标量 matchType=2 的 vaddr>=tdata2 命中与 vaddr<tdata2 不命中
    status: planned
  - scenario: S-SCALAR-MATCH-LT
    outcome: 标量 matchType=3 的 vaddr<tdata2 命中与等于/大于不命中
    status: planned
  - scenario: S-SCALAR-MATCH-NAPOT
    outcome: 标量 matchType=1 不匹配→无动作(4'hF)
    status: planned
  - scenario: S-SCALAR-MATCH-HIGHBITS
    outcome: 标量比较忽略 tdata2[63:50]→命中保持 4'h1
    status: planned
  - scenario: S-SCALAR-SUPPRESS-SELECT
    outcome: select=1 抑制标量命中→4'hF
    status: planned
  - scenario: S-SCALAR-SUPPRESS-DEBUGMODE
    outcome: debugMode=1 抑制全部槽命中→4'hF
    status: planned
  - scenario: S-SCALAR-SUPPRESS-DEBUGMODE
    outcome: debugMode/select/isPrf/chain/timing 的合法生产共存域
    status: gap
    reason: 无 owner 提供的逐字段合法域或互斥约束；当前按端口位宽构造定向样本，需 owner 确认 Debug.scala 生产条件后收窄或补齐
  - scenario: S-SCALAR-SUPPRESS-ISPRF
    outcome: 标量 isPrf=1 抑制命中→4'hF
    status: planned
  - scenario: S-SCALAR-SUPPRESS-TENABLE
    outcome: 标量 tEnable=0 抑制单槽命中→4'hF
    status: planned
  - scenario: S-SCALAR-SUPPRESS-LOAD
    outcome: 标量 load=0 抑制单槽命中→4'hF
    status: planned
  - scenario: S-VEC-MATCH-HIGH60
    outcome: 向量高 60 位相等且 mask 选中位为 1→4'h1，vaddr[3:0] 不影响结果
    status: planned
  - scenario: S-VEC-MATCH-HIGH60
    outcome: triggerVaddr/triggerMask 回传可观察性
    status: out-of-domain
    reason: MemTrigger.sv 未导出 triggerVaddr/triggerMask；NewLoadUnit.scala:655-664 的消费需求由上层承接，本层无观察路径，不能从 triggerAction 推断其正确性
  - scenario: S-VEC-MATCH-MASK-BITS
    outcome: tdata2[3:0] 选择 mask 的 0..15 位，选中位为 1→4'h1
    status: planned
  - scenario: S-VEC-MATCH-MASK-BITS
    outcome: mask 与 tdata2[3:0] 的生产者编码约定
    status: gap
    reason: 设计资料未给出向量 mask 与 tdata2 低位由 CSR/流水生成的上层约定；本轮按文档公式定向覆盖 16 个选择位，需上层 owner 确认后补充合法域或边界
  - scenario: S-VEC-MATCH-ISPRF
    outcome: 向量路径 isPrf=0/1 对命中与不命中结果均无影响
    status: planned
  - scenario: S-VEC-MISMATCH-HIGH60-TRUNC
    outcome: tdata2[63:50] 非零或高 60 位单 bit 不等→不匹配 4'hF
    status: planned
  - scenario: S-VEC-MISMATCH-MASK
    outcome: mask 选中位为 0 或 mask 全 0→不匹配 4'hF
    status: planned
  - scenario: S-VEC-SUPPRESS-SELECT
    outcome: 向量 select=1 抑制→4'hF
    status: planned
  - scenario: S-VEC-SUPPRESS-DEBUGMODE
    outcome: 向量 debugMode=1 抑制→4'hF
    status: planned
  - scenario: S-VEC-SUPPRESS-TENABLE
    outcome: 向量 tEnable=0 抑制→4'hF
    status: planned
  - scenario: S-VEC-SUPPRESS-LOAD
    outcome: 向量 load=0 抑制→4'hF
    status: planned
  - scenario: S-CHAIN-SELF
    outcome: 槽自身 chain=1 禁止触发→4'hF（含槽 0..3 与正对照）
    status: planned
  - scenario: S-CHAIN-PREV-TIMING
    outcome: 前槽 chain=1 时 timing 相等且前槽原始命中才允许后槽触发
    status: planned
  - scenario: S-CHAIN-PREV-TIMING
    outcome: chain/timing 生产者合法配置域
    status: gap
    reason: CSR chain/timing 的合法组合未由 owner 提供；当前按文档门控公式构造相邻槽定向样本并保留反向对照
  - scenario: S-CHAIN-RAW-NOT-CANFIRE
    outcome: 前槽原始命中为 1 但 canFire=0 时后槽仍按原始命中门控
    status: planned
  - scenario: S-ACTION-DMODE
    outcome: 单槽与多槽可触发 action=4'h1→triggerAction=4'h1
    status: planned
  - scenario: S-ACTION-DMODE
    outcome: noQuery 屏蔽、异常置位与 stageInfo.uop.trigger 写入
    status: out-of-domain
    reason: 由 NewLoadUnit.scala:653-664,712-720 上层承接，不属于本 DUT 端口行为
  - scenario: S-ACTION-DMODE-PRIORITY
    outcome: DebugMode 动作优先于断点动作（bpExp=0/1）
    status: planned
  - scenario: S-ACTION-MULTI-SLOT
    outcome: 多槽混合动作聚合与未定义 action 编码的默认无动作
    status: planned
  - scenario: S-ACTION-BP-ENABLED
    outcome: action=4'h0 且 triggerCanRaiseBpExp=1 的断点动作编码 4'hA 对 4'h0
    status: gap
    reason: design__load-trigger.md#3 写 4'h0，MemTrigger.sv:149-155 写 4'hA，owner 未提供 TriggerAction 枚举；需 owner 确认后定义唯一 expected 并补比较，当前不得计为检查完成
  - scenario: S-ACTION-BP-PRECONDITION
    outcome: bpExp=1 但 action=4'h0 槽不可触发时输出 4'hF
    status: planned
  - scenario: S-ACTION-NONE-DEFAULT
    outcome: 全部槽不命中→triggerAction=4'hF
    status: planned
  - scenario: S-ACTION-NONE-BP-DISABLED
    outcome: 断点槽可触发但 triggerCanRaiseBpExp=0→4'hF
    status: planned
  - scenario: S-ACTION-NONE-UNSUPPORTED
    outcome: 可触发槽 action 取 2..4'hF 时不进入 0/1 分支→4'hF
    status: planned
  - scenario: S-ACTION-NONE-UNSUPPORTED
    outcome: action 除 0/1 外编码的架构语义
    status: gap
    reason: 设计资料未定义 action=2..4'hF 的含义，仅按未定义分支观察默认 4'hF；若 owner 赋予其他语义需更新要求与 oracle
scenarios:
  - id: S-SCALAR-MATCH-EQ
    requirement: R-SCALAR-MATCH
    stimulus: 生产者 A 经 tdataVec_i 端口配置单槽 i（select=0、debugMode=0、tEnable_i=1、load_i=1、chain_i=0、timing_i=0、matchType_i=0、action_i=4'h1），生产者 B 经 vaddr/isVectorUnitStride=0/mask/isPrf=0 送入与 tdata2_i[49:0] 相等或相邻不等的 vaddr；边界含 0、2^50-1 及 tdata2[49:0] 最大/最小边界
    expected: 相等样本 triggerAction=4'h1；不等样本 triggerAction=4'hF；无额外输出或副作用
    oracle: design__load-trigger.md#3 标量 matchType==0 比较 vaddr==tdata2[49:0] 的独立布尔公式与动作聚合，basis=inferred
    completion: 每个相等/不等边界样本各完成一次输入稳定后采样与逐位比较，无未比较样本
    status: active
  - id: S-SCALAR-MATCH-GE
    requirement: R-SCALAR-MATCH
    stimulus: 单槽 matchType_i=2、其余配置同 S-SCALAR-MATCH-EQ；生产者 B 依次送 vaddr<tdata2[49:0]、vaddr==tdata2[49:0]、vaddr>tdata2[49:0]，含 0 与 2^50-1 边界
    expected: vaddr>=tdata2[49:0] 时 triggerAction=4'h1；vaddr<tdata2[49:0] 时 4'hF
    oracle: design__load-trigger.md#3 matchType==2 的 vaddr>=tdata2[49:0] 独立比较公式
    completion: 小于/等于/大于及端点边界样本均完成一次稳定采样比较
    status: active
  - id: S-SCALAR-MATCH-LT
    requirement: R-SCALAR-MATCH
    stimulus: 单槽 matchType_i=3、其余配置同 S-SCALAR-MATCH-EQ；生产者 B 送 vaddr<tdata2[49:0]、vaddr==tdata2[49:0]、vaddr>tdata2[49:0]，含 0 与 2^50-1 边界
    expected: vaddr<tdata2[49:0] 时 triggerAction=4'h1；等于或大于时 4'hF
    oracle: design__load-trigger.md#3 matchType==3 的 vaddr<tdata2[49:0] 独立比较公式
    completion: 小于/等于/大于及端点边界样本均完成一次稳定采样比较
    status: active
  - id: S-SCALAR-MATCH-NAPOT
    requirement: R-SCALAR-MATCH
    stimulus: 单槽 matchType_i=1、其余配置同 S-SCALAR-MATCH-EQ；生产者 B 送 vaddr==tdata2[49:0] 与 vaddr!=tdata2[49:0] 两类样本
    expected: matchType=1 不匹配，两类样本 triggerAction 均为 4'hF
    oracle: design__load-trigger.md#3 “其它(NAPOT=1)→不匹配”的独立分支；basis=inferred，待 owner 确认
    completion: 相等与不等样本均完成一次稳定采样比较，确认未按 NAPOT 范围匹配
    status: active
  - id: S-SCALAR-MATCH-HIGHBITS
    requirement: R-SCALAR-MATCH
    stimulus: 标量路径 matchType 取 0/2/3，保持 tdata2_i[49:0] 不变，分别驱动 tdata2_i[63:50]=0 与全 1（含仅最高位非零和仅 bit 50 非零）；生产者 B 的 vaddr 使低 50 位匹配或边界成立
    expected: tdata2[63:50] 不影响标量比较结果，高位全 0 与高位非零的 triggerAction 相同（匹配样本 4'h1，不匹配样本 4'hF）
    oracle: design__load-trigger.md#3 标量公式仅引用 tdata2[49:0]，高位不参与；独立公式显式截取 [49:0]
    completion: 三个 matchType 下高位全 0/非零成对样本均完成采样比较
    status: active
  - id: S-SCALAR-SUPPRESS-SELECT
    requirement: R-SCALAR-SUPPRESS
    stimulus: 生产者 A 配置标量匹配成立的单槽（matchType_i=0、vaddr==tdata2[49:0]、action_i=4'h1、其余抑制关闭），先置 select_i=0 正对照再置 select_i=1
    expected: select_i=0 时 triggerAction=4'h1；select_i=1 时 triggerAction=4'hF
    oracle: design__load-trigger.md#3 标量条件含 !select 的独立公式
    completion: select=0/1 成对样本各完成一次稳定采样比较
    status: active
  - id: S-SCALAR-SUPPRESS-DEBUGMODE
    requirement: R-SCALAR-SUPPRESS
    stimulus: 四个槽均配置标量匹配成立且 action_i=4'h1，先置 debugMode=0 正对照再置 debugMode=1
    expected: debugMode=0 时 triggerAction=4'h1；debugMode=1 时所有槽不命中，triggerAction=4'hF
    oracle: design__load-trigger.md#3 标量条件含 !debugMode 的独立公式
    completion: debugMode=0/1 成对样本各完成一次稳定采样比较
    status: active
  - id: S-SCALAR-SUPPRESS-ISPRF
    requirement: R-SCALAR-SUPPRESS
    stimulus: 标量匹配成立的单槽（isVectorUnitStride=0、action_i=4'h1），生产者 B 分别驱动 isPrf=0 正对照与 isPrf=1
    expected: isPrf=0 时 triggerAction=4'h1；isPrf=1 时 triggerAction=4'hF
    oracle: design__load-trigger.md#2-3 标量条件含 !isPrf 的独立公式
    completion: isPrf=0/1 成对样本各完成一次稳定采样比较
    status: active
  - id: S-SCALAR-SUPPRESS-TENABLE
    requirement: R-SCALAR-SUPPRESS
    stimulus: 标量匹配成立的单槽 i（action_i=4'h1），先置 tEnable_i=1 正对照再置 tEnable_i=0，其他槽保持不命中
    expected: tEnable_i=1 时 triggerAction=4'h1；tEnable_i=0 时 triggerAction=4'hF
    oracle: design__load-trigger.md#3 标量条件含 tEnable 的独立公式
    completion: tEnable=1/0 成对样本各完成一次稳定采样比较
    status: active
  - id: S-SCALAR-SUPPRESS-LOAD
    requirement: R-SCALAR-SUPPRESS
    stimulus: 标量匹配成立的单槽 i（action_i=4'h1），先置 load_i=1 正对照再置 load_i=0，其他槽保持不命中
    expected: load_i=1 时 triggerAction=4'h1；load_i=0 时 triggerAction=4'hF
    oracle: design__load-trigger.md#3 标量条件含 load 的独立公式
    completion: load=1/0 成对样本各完成一次稳定采样比较
    status: active
  - id: S-VEC-MATCH-HIGH60
    requirement: R-VEC-MATCH
    stimulus: 生产者 A 配置单槽 i（select=0、debugMode=0、tEnable_i=1、load_i=1、chain_i=0、action_i=4'h1、matchType_i=0、tdata2_i[63:50]=0、tdata2_i[3:0]=0）；生产者 B 送 isVectorUnitStride=1、isPrf=0、mask[0]=1，使 vaddr[49:4]==tdata2_i[63:4]，并遍历 vaddr[3:0]=0..15；另送 vaddr[49:4] 不等对照
    expected: 地址高 60 位相等且 mask[tdata2[3:0]] 非零时 triggerAction=4'h1，vaddr[3:0] 变化不改变结果；高 60 位不等时 4'hF
    oracle: design__load-trigger.md#3 向量公式 {14'h0,vaddr[49:4]}==tdata2[63:4] 且 mask 选中位非零的独立布尔公式
    completion: vaddr[3:0] 全部 16 个取值与不等对照均完成一次稳定采样比较
    status: active
  - id: S-VEC-MATCH-MASK-BITS
    requirement: R-VEC-MATCH
    stimulus: 向量地址匹配的单槽（vaddr[49:4]==tdata2[63:4]、tdata2[63:50]=0、action_i=4'h1），对 tdata2_i[3:0] 依次取 0..15，生产者 B 对每个选择位送仅该位为 1 的正样本、另送 mask 全 0 与仅其他位为 1 的对照，并含 mask=16'hFFFF
    expected: 所选位 mask[tdata2[3:0]] 为 1 时 triggerAction=4'h1；所选位为 0 时 4'hF（即使其他 mask 位为 1）
    oracle: design__load-trigger.md#3 |(16'h1<<tdata2[3:0]) & mask 的独立位选择公式，不读取 DUT mask 中间值
    completion: 16 个选择位各自正反样本及 mask=0/全 1 样本均完成一次稳定采样比较
    status: active
  - id: S-VEC-MATCH-ISPRF
    requirement: R-VEC-MATCH
    stimulus: 向量路径分别构造命中与不命中配置（命中由高 60 位相等且 mask 选中位为 1 构成；不命中分别由高 60 位不等与 mask 选中位为 0 构成），生产者 B 对每个配置驱动 isPrf=0 与 isPrf=1
    expected: isPrf 不改变向量结果，命中配置在 isPrf=0/1 均输出 triggerAction=4'h1，不命中配置均输出 4'hF
    oracle: design__load-trigger.md#2-3 向量公式不含 isPrf 项，独立模型显式忽略 isPrf
    completion: 命中/不命中 × isPrf=0/1 全部交叉样本完成一次稳定采样比较
    status: active
  - id: S-VEC-MISMATCH-HIGH60-TRUNC
    requirement: R-VEC-SUPPRESS
    stimulus: 向量路径配置 action_i=4'h1、isPrf=0；样本一令 vaddr[49:4]==tdata2[63:4] 且 tdata2[63:50] 非零（仅 bit 50 或仅 bit 63 置 1），样本二令 vaddr[49:4] 与 tdata2[63:4] 单 bit 不等（含 bit 49 与 bit 4 边界），正对照为 tdata2[63:50]=0 且高 60 位相等
    expected: tdata2[63:50] 非零时因 vaddr 零扩展为 60 位比较不等而 triggerAction=4'hF；高 60 位单 bit 不等时 4'hF；正对照 4'h1
    oracle: design__load-trigger.md#3 向量比较为 60 位零扩展相等（等价于 tdata2[63:50]==0 且 vaddr[49:4]==tdata2[49:4]）
    completion: 高位非零、单 bit 不等与正对照样本均完成一次稳定采样比较
    status: active
  - id: S-VEC-MISMATCH-MASK
    requirement: R-VEC-SUPPRESS
    stimulus: 向量地址匹配且 tdata2[63:50]=0，action_i=4'h1；对 tdata2[3:0]=0..15，生产者 B 分别送 mask 中该选择位为 0（可含其他位为 1）的样本、mask=16'h0000 样本，以及该选择位为 1 的正对照
    expected: 选择位为 0 或 mask 全 0 时该槽不命中，triggerAction=4'hF；选择位为 1 正对照输出 4'h1
    oracle: design__load-trigger.md#3 向量 mask 选中位非零条件的独立公式
    completion: 16 个选择位反样本、mask=0 与各自正对照均完成一次稳定采样比较
    status: active
  - id: S-VEC-SUPPRESS-SELECT
    requirement: R-VEC-SUPPRESS
    stimulus: 向量匹配成立的单槽（action_i=4'h1、isPrf=0），先置 select_i=0 正对照再置 select_i=1
    expected: select_i=0 时 triggerAction=4'h1；select_i=1 时 4'hF
    oracle: design__load-trigger.md#3 向量条件含 !select 的独立公式
    completion: select=0/1 成对样本各完成一次稳定采样比较
    status: active
  - id: S-VEC-SUPPRESS-DEBUGMODE
    requirement: R-VEC-SUPPRESS
    stimulus: 四个槽均配置向量匹配成立且 action_i=4'h1，先置 debugMode=0 正对照再置 debugMode=1
    expected: debugMode=0 时 triggerAction=4'h1；debugMode=1 时 4'hF
    oracle: design__load-trigger.md#3 向量条件含 !debugMode 的独立公式
    completion: debugMode=0/1 成对样本各完成一次稳定采样比较
    status: active
  - id: S-VEC-SUPPRESS-TENABLE
    requirement: R-VEC-SUPPRESS
    stimulus: 向量匹配成立的单槽 i（action_i=4'h1、isPrf=0），先置 tEnable_i=1 正对照再置 tEnable_i=0
    expected: tEnable_i=1 时 triggerAction=4'h1；tEnable_i=0 时 4'hF
    oracle: design__load-trigger.md#3 向量条件含 tEnable 的独立公式
    completion: tEnable=1/0 成对样本各完成一次稳定采样比较
    status: active
  - id: S-VEC-SUPPRESS-LOAD
    requirement: R-VEC-SUPPRESS
    stimulus: 向量匹配成立的单槽 i（action_i=4'h1、isPrf=0），先置 load_i=1 正对照再置 load_i=0
    expected: load_i=1 时 triggerAction=4'h1；load_i=0 时 4'hF
    oracle: design__load-trigger.md#3 向量条件含 load 的独立公式
    completion: load=1/0 成对样本各完成一次稳定采样比较
    status: active
  - id: S-CHAIN-SELF
    requirement: R-CHAIN-GATE
    stimulus: 对槽 0..3 逐一作为被测槽 i，配置其标量匹配成立且 action_i=4'h1、其余槽不命中；先置 chain_i=1，再置 chain_i=0 正对照，并含槽 0 自身 chain=1
    expected: chain_i=1 时槽 i 不触发，triggerAction=4'hF；chain_i=0 且命中时 triggerAction=4'h1
    oracle: design__load-trigger.md#3 canFire[i]=hit[i] && !chain[i] 的独立 chain 模型
    completion: 槽 0..3 每个 chain=1 与 chain=0 对照样本均完成一次稳定采样比较
    status: active
  - id: S-CHAIN-PREV-TIMING
    requirement: R-CHAIN-GATE
    stimulus: 对相邻槽对 (0,1)、(1,2)、(2,3)：前槽 chain=1，后槽 chain=0 且 action=4'h1；构造两槽均原始命中且 timing 相等样本、timing 不等反例、前槽原始不命中反例，以及前槽 chain=0 且 timing 不等的正对照
    expected: 前槽 chain=1 时仅当前槽原始命中且两槽 timing 相等，后槽触发 triggerAction=4'h1；否则后槽不触发 4'hF；前槽 chain=0 时 timing 不等仍允许后槽触发 4'h1
    oracle: design__load-trigger.md#3 chain 相邻槽门控公式，前槽原始命中独立计算而非引用 DUT 内部信号
    completion: 三对相邻槽各自的 timing 相等/不等、前槽命中/不命中、前槽 chain=0 样本均完成一次稳定采样比较
    status: active
  - id: S-CHAIN-RAW-NOT-CANFIRE
    requirement: R-CHAIN-GATE
    stimulus: 构造三槽组合 (0,1,2)：槽 0 chain=1 且原始不命中，槽 1 chain=1 且原始命中，槽 2 chain=0 且原始命中 action=4'h1，timing_1==timing_2；再构造槽 0 命中、槽 1 不命中、timing 不等三类反例，并在 (1,2,3) 上重复同类结构
    expected: 槽 2 触发取决于前槽槽 1 的原始命中与 timing 相等，即使槽 1 因槽 0 不命中而 canFire=0，槽 2 仍触发 4'h1；槽 1 原始不命中或 timing 不等时槽 2 输出 4'hF
    oracle: design__load-trigger.md#3 chain 模型显式使用独立计算的 raw hit[1] 且不代入 canFire[1]
    completion: (0,1,2) 与 (1,2,3) 两组三槽的 raw-hit/canFire 分歧样本及反例均完成一次稳定采样比较
    status: active
  - id: S-ACTION-DMODE
    requirement: R-ACTION-DMODE
    stimulus: 配置单槽可触发 action=4'h1，以及两槽或多槽同时可触发 action=4'h1，其余槽不命中；动作分支只依赖可触发槽 action 与 triggerCanRaiseBpExp=0 对照
    expected: 任一可触发槽 action=4'h1 时 triggerAction=4'h1
    oracle: Debug.scala:278-296 与设计规格 any(canFire[i] && action[i]==4'h1) → 4'h1 的独立聚合公式
    completion: 单槽与多槽 DebugMode 样本均完成一次稳定采样比较
    status: active
  - id: S-ACTION-DMODE-PRIORITY
    requirement: R-ACTION-DMODE
    stimulus: 同时配置可触发槽 A action=4'h1 与可触发槽 B action=4'h0，生产者 A 分别驱动 triggerCanRaiseBpExp=0 与 1；交换槽号并加入第三槽重复；另构造槽 A 被 select 或 chain 抑制而不可触发、仅槽 B 可触发的对照
    expected: 任一可触发 DebugMode 槽存在时触发器输出 4'h1，与 bpExp 取值无关；仅 action=4'h0 槽可触发时，bpExp=0 输出 4'hF，bpExp=1 进入 S-ACTION-BP-ENABLED 的 open 分支而不在此断言
    oracle: 设计规格动作优先级 any(DebugMode) 优先于 any(Breakpoint 且 bpExp)；独立公式按槽分别计算 canFire
    completion: 两种槽序、bpExp=0/1 共存样本与仅断点可触发对照均完成一次稳定采样比较（bpExp=1 的断点期望留待编码确认）
    status: active
  - id: S-ACTION-MULTI-SLOT
    requirement: R-ACTION-DMODE
    stimulus: 四槽组合构造多槽同时 action=4'h1、action=4'h0/4'h1 混合、多槽 action=4'h0 且 bpExp=0、部分槽被 chain 或 select 抑制；并含可触发槽 action 取 4'h2、4'h3、4'hE 的未定义编码组合
    expected: 存在任一可触发 action=4'h1 槽时 triggerAction=4'h1；仅可触发 action=4'h0 且 bpExp=0 或仅未定义 action 槽时输出 4'hF；不引入槽号优先级语义
    oracle: 独立聚合公式按 any(DebugMode) 优先、bpExp 门控断点、否则 4'hF 分层，逐槽 canFire 独立计算
    completion: 多槽 DebugMode 优先、多槽断点被 bpExp=0 屏蔽、未定义编码与 chain/抑制组合样本均完成一次稳定采样比较
    status: active
  - id: S-ACTION-BP-ENABLED
    requirement: R-ACTION-BP
    stimulus: 配置任一可触发槽 action=4'h0 且 triggerCanRaiseBpExp=1，且无可触发 action=4'h1 槽；含单槽断点与多槽断点配置
    expected: 未确认——design__load-trigger.md#3 写断点动作 4'h0，MemTrigger.sv:149-155 输出 4'hA；需 owner 确认 TriggerAction 断点编码后定义唯一 expected
    oracle: design__load-trigger.md#3 与 MemTrigger.sv:149-155 冲突，无独立已确认来源，不得按 RTL 改平
    completion: owner 提供 TriggerAction 枚举或确认断点编码后，补齐独立 expected 并完成全部样本比较；在此之前本场景 deferred 且不计为检查完成
    status: deferred
    reason: 资料与 RTL 的断点输出编码 4'h0 对 4'hA 冲突未解决（R-ACTION-BP basis=open）；需设计 owner 提供 TriggerAction 定义，关闭条件为确认编码并补齐独立 expected 与比较
  - id: S-ACTION-BP-PRECONDITION
    requirement: R-ACTION-BP
    stimulus: 配置 action=4'h0 的候选槽且 triggerCanRaiseBpExp=1，同时通过未命中、select=1 或 chain 阻塞使其 canFire=0，且无 DebugMode 槽
    expected: 无可触发断点槽时输出 triggerAction=4'hF，不产生断点动作（配置存在不等于可触发）
    oracle: 设计规格 chain/抑制门控公式计算 canFire 后再做动作聚合；该样本不依赖 4'h0/4'hA 编码选择
    completion: 未命中、select 抑制与 chain 阻塞三类不可触发样本均完成一次稳定采样比较
    status: active
  - id: S-ACTION-NONE-DEFAULT
    requirement: R-ACTION-NONE
    stimulus: 所有槽均不命中（分别由 select、debugMode、tEnable=0、load=0 或地址不匹配造成），并含全槽关闭与空配置对照
    expected: triggerAction=4'hF，无额外动作
    oracle: 设计规格动作聚合 else 分支 4'hF；独立逐槽命中与聚合公式
    completion: 各类不命中来源样本均完成一次稳定采样比较，确认为 4'hF
    status: active
  - id: S-ACTION-NONE-BP-DISABLED
    requirement: R-ACTION-NONE
    stimulus: 单槽与多槽可触发 action=4'h0，且无非可触发 DebugMode 槽，生产者 A 驱动 triggerCanRaiseBpExp=0
    expected: triggerAction=4'hF（断点动作被 triggerCanRaiseBpExp=0 门控）
    oracle: 设计规格动作聚合要求断点分支触发条件含 triggerCanRaiseBpExp=1，否则 4'hF
    completion: 单槽与多槽 bpExp=0 样本均完成一次稳定采样比较
    status: active
  - id: S-ACTION-NONE-UNSUPPORTED
    requirement: R-ACTION-NONE
    stimulus: 可触发槽 action 依次取 4'h2、4'h3、4'h4、4'h7、4'hA、4'hE、4'hF（含输入 action=4'hA 对照），其余槽不命中，triggerCanRaiseBpExp 取 0 与 1
    expected: 不进入 DebugMode 或断点分支，triggerAction 均为 4'hF
    oracle: design__load-trigger.md#3 仅定义 any(DebugMode) 与 any(Breakpoint 且 bpExp) 两分支，其余 4'hF；action 其它编码架构语义为 open，仅按未定义分支观察
    completion: 每个 action 编码样本完成一次稳定采样比较；编码架构语义待 owner 确认的缺口保留在 behavior_matrix gap 行
    status: active
```

## 基础事务 API 与最小合法事务

阶段 9 在 `ut_project/env/__init__.py` 提供稳定的输入事务对象与阶段化 API，不改变已验证的端口合同与场景判据：

- 事务对象 `MemTriggerTransaction`（4 个 `TriggerSlot`、`t_enable_vec[4]`、`debug_mode`、`trigger_can_raise_bp_exp`、`vaddr`、`is_vector_unit_stride`、`mask`、`is_prf`）严格校验：顶层只允许 `csr`/`loadStore`，字段集合必须精确匹配，未知字段与缺失字段均以 `ValueError`（含 `shape mismatch`）在驱动前拒绝；所有字段按设计规格端口位宽做无符号范围校验，不做静默默认补零。
- 合法域边界：API 仅执行已由端口合同确定的位宽与字段集合校验；验证规格中已登记的 producer 合法域缺口（debugMode/select/isPrf/chain/timing 共存关系、向量 mask 与 tdata2[3:0] 生产约定、action 非 0/1 编码语义）保持 `gap`/`inferred`，不以额外限制收窄或冒充确认。
- 阶段 API 区分：`issue`（offered→issued→accepted，完整输入向量由唯一 driver 写入并在 `CombStable` 到达后计为接受；本 DUT 无 ready/valid 握手）→ `receive`（唯一 monitor 消费者取得首个不可变全端口快照，计 observed）→ `complete`（独立 checker 比较触发动作，比较后才计 checked/completed 或记录 open）→ `finish`（对账 offered/issued/accepted/observed/checked/open/completed 与 monitor 捕获数，不补响应、不复位）；`apply` 为三段合成入口。测试不直接驱动/轮询物理引脚，也不在 Execution 内调用 Step。
- 最小合法事务：`MemTriggerTransaction()`/`minimal_legal_transaction()` 为全零输入（四槽均未使能、无命中、无抑制），由动作聚合独立公式（无 DebugMode、无断点候选）固定 expected=`4'hF`，不读取实际输出反推预期；正向最小合法命中事务为单槽标量 `matchType=0` 相等且 `action=4'h1`，独立公式 expected=`4'h1`（basis=`inferred`，沿用本规格依据等级）。
- 仍保留的 open/残余：断点启用分支 `4'h0`/`4'hA` 冲突（`S-ACTION-BP-ENABLED` deferred）、`triggerVaddr/triggerMask` 不可导出（out-of-domain）以及所有 `inferred` 依据；本阶段不运行未实现的功能模板，不声称未执行场景通过。

## 退出与残余

- 本阶段只建立场景、结果域矩阵与独立判据，不给出 pass/fail。全部 active 场景需在后续实现与执行阶段真实运行并比较；deferred 的 S-ACTION-BP-ENABLED 与 behavior_matrix 中的 gap 行（断点编码冲突、合法输入域、action 未定义编码、向量 mask 生产约定、chain/timing 合法配置）在关闭前保持未证明。
- out-of-domain 的 triggerVaddr/triggerMask 与上层 noQuery/异常处理不由本 DUT 证明；无时钟复位握手背压的历史/取消域为 na，不是豁免的必验项。
- 所有 oracle 的 basis 均为 inferred 或 open（document_mode=derive，无独立输入文档），不能因工作流推进转为 confirmed 或宣称硬件通过。
