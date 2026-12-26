

# Arbiter3_StoreStageIO 验证规格

## 1. 行为划分与场景来源

本次 DUT `Arbiter3_StoreStageIO` 为无时钟、无复位、无状态的纯组合模块（真实端口见 `Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L2-L67`）。上游有两个生产者接口角色：生产者 A（unalignTail）向 `io_in_0_valid` / `io_in_0_bits_*` 提供请求与 19 个载荷字段，该端口在 DUT 没有 ready，本层必须按当前求值无条件接收；生产者 B（scalarIssue）向 `io_in_1_valid` / `io_in_1_bits_*` 提供请求与 19 个载荷字段，并接收 DUT 导出的电平 `io_in_1_ready`。下游接收端（父块 StoreUnitS0 接口角色）读取 `io_out_valid`、`io_out_bits_entrance` 与 21 个 payload 字段；输出端口没有 ready，本层不能证明下游接收能力。所有输出是当前输入在单次组合求值后的传播结果（0 拍，无时钟沿）；`io_in_1_valid && io_in_1_ready` 表示该次求值中 B 的请求被接受一次，属于组合电平握手语义，不是跨拍寄存。

本任务资料模式为 `derive`，`UTProject(action="inspect")` 返回 `documents: {}`，没有独立依据文档。设计规格中的 8 条 FC 均为 `inferred` 或 `open`（R-BUBBLE、R-OBS-IN1-FIELDS 为 `open`）；下述场景的 expected 与 oracle 均按该候选规格建立，属于待独立合同确认的参考判据，不宣称为已确认架构义务。尚未执行的 pass/fail 不在此处填写。

| 行为族 × 结果域 | 单路有效选中 | 同拍双有效优先级 | 双无效控制/载荷 | 背压与接受 | 合法域边界与无损 |
|---|---|---|---|---|---|
| 两路固定优先级仲裁 (FG-ARBITRATION) | `planned`：M-PRIORITY-01/M-PRIORITY-10 | `planned`：M-PRIORITY-11 | `planned`：M-PRIORITY-00 | — | `planned`：M-PRIORITY-00/01/10/11 四组合穷举 |
| 背压与不可反压 (FG-ARBITRATION) | — | — | — | `planned`：M-READY-IN0-LOW/HIGH、M-READY-IN1-HANDSHAKE | `planned`：M-READY-IN0-ACCEPT |
| 载荷逐字段透传 (FG-PAYLOAD) | `planned`：M-IN0-PASS-*、M-IN1-PASS-* | `planned`：M-IN0-PASS-FIELDS/边界 | — | — | `planned`：M-IN0-PASS-BOUNDARY、M-IN1-PASS-BOUNDARY |
| 未选中隔离与 valid-gated (FG-PAYLOAD) | `planned`：M-ISOL-GATED-* 11 字段、M-ISOL-FLIP-* | `planned`：M-ISOL-FLIP-IN0SEL | `planned`：M-ISOL-FLIP-BUBBLE | — | 逐 gated 字段 0/源值两态 |
| bubble 默认载荷 (FG-BUBBLE) | — | — | `planned`：M-BUBBLE-CTRL/ENTRANCE/CONST-*（S-BUBBLE）；`gap`：M-BUBBLE-CONTRACT（deferred S-BUBBLE-CONTRACT） | — | 载荷全 1/交替边界 |
| 组合无状态 (FG-TIMING) | `planned`：M-COMB-REPEAT | `planned`：M-COMB-ALTERNATE | `planned`：M-COMB-PAYLOAD-CHANGE | — | 重复/交替/载荷变化无历史残留 |
| 观察精度与缺失字段 (FG-PAYLOAD) | `planned`：M-OBS-IN1-INSTRTYPE/EXCV19、M-OBS-IN0-SSID/SET（S-OBS）；`gap`：M-OBS-CONSUMER-CONTRACT（deferred S-OBS-CONSUMER-CONTRACT） | — | — | — | 无输入端口字段以实际端口清单对账 |

### 类别与组合一致性表

| 类别/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/nodeid | 状态 |
|---|---|---|---|---|---|
| S-PRIORITY / M-PRIORITY-00/01/10/11 | 两路 valid 任意组合；无历史 | 真值表四组合各能独立区分错误优先级/入口编码 | 反转优先级或入口编码会在 11/01/10/00 出现 out_valid/entrance 差异 | 待后续实现与同轮运行绑定 nodeid | planned |
| S-READY / M-READY-* | 两路 valid 任意组合；反压保持请求 | ready 公式与 in_0 不可阻塞为独立义务 | 错用 in_1_valid 门控 ready 或阻塞 in_0 会在 10/11 或 00/01 暴露 | 待后续实现与同轮运行绑定 nodeid | planned |
| S-IN0-PASS / M-IN0-PASS-* | in_0_valid=1，in_1_valid=0/1；输入可翻转 | 21 字段中 19 源于 in_0、2 字段无端口合成 0，拆分保持各结果独立 | 字段错选、位宽截断或 ssid/storeSetHit 泄漏会自动值快照暴露 | 待后续实现与同轮运行绑定 nodeid | planned |
| S-IN1-PASS / M-IN1-PASS-* | in_0_valid=0，in_1_valid=1；输入可翻转 | 19 源于 in_1、2 常量合成独立成项 | 错选 in_0、常量错误或位宽截断会与 in_1 快照/常量表不符 | 待后续实现与同轮运行绑定 nodeid | planned |
| S-ISOLATION / M-ISOL-FLIP-*、M-ISOL-GATED-* | 选中一路或双无效，未选中载荷翻转；保持选中源不变 | 三个翻转不变性结果 + 11 个 gated 字段各自可独立接错 | 漏掉某字段 valid 门控或未选中源泄漏会在成对翻转/逐字段 0 检查暴露 | 待后续实现与同轮运行绑定 nodeid | planned |
| S-BUBBLE / M-BUBBLE-CTRL、ENTRANCE、CONST-*、CONTRACT | 两路 valid=0，载荷非默认 | 控制、入口、非零常量、零常量分项；合同承诺本身保留 gap | bubble 常量错误表现为字段与候选表不符；合同缺失无法用运行结果关闭 | 待后续实现与同轮运行绑定 nodeid | planned/gap |
| S-COMB / M-COMB-REPEAT、ALTERNATE、PAYLOAD-CHANGE | 任意合法输入序列，无时钟复位 | 相同重复、交替转换、载荷变化三种性质分别可错 | 存在隐藏状态时重复不一致或跨求值残留上一载荷 | 待后续实现与同轮运行绑定 nodeid | planned |
| S-OBS / M-OBS-IN1-INSTRTYPE、EXCV19、IN0-SSID、SET、CONSUMER-CONTRACT | 选中对应源；真实端口清单 | 四个缺失端口字段观察与消费者合同确认分项 | 观察值与端口清单可对账；消费者是否接受常量需合同，非运行可判定 | 待后续实现与同轮运行绑定 nodeid | planned/gap |

## 2. 端口级激励、观察、禁止副作用与完成语义

- **激励**：生产者 A 仅通过 `io_in_0_valid` 与 `io_in_0_bits_*` 驱动 19 个字段，无 ready 可等待；生产者 B 通过 `io_in_1_valid` 与 `io_in_1_bits_*` 驱动 19 个字段，在 `io_in_1_valid && !io_in_1_ready` 时保持请求与载荷（合法反压前态）。所有 4 种 valid 组合均为合法输入，不施加互斥约束；`valid=0` 时载荷为 don't-care，测试仍驱动确定非默认值以检查不泄漏。
- **观察**：每次先施加当前输入电平并等待组合传播稳定，再一次性采样输入快照与 23 个输出信号（`io_in_1_ready`、`io_out_valid`、`io_out_bits_entrance`、21 个 `io_out_bits_*`）。比较发生在同一次组合求值的稳定输出上，不做跨拍采样。
- **禁止副作用**：未选中源及 `valid=0` 源的载荷不得改变任何输出；不得残留上一组合求值的载荷/valid 历史；11 个 valid-gated 字段在对应源未被选中时不得为 1；in_0 有效时不得被阻塞或丢失；不得产生额外或重复的响应归属（in_1 仅在 `io_in_1_valid && io_in_1_ready` 的求值中贡献一次，in_0 每次求值至多贡献一次）。bubble 载荷是否属合同承诺保持 open，不作为已确认架构义务通过。
- **Completion**：每个场景在其“场景与完成义务”列出的组合/翻转/重复序列全部完成比较后关闭；同一结果可逐次比较，但必须在全部要求序列上完成。失败立即保留原始交验结果，不通过重试掩盖。

## 3. 观察点、checker/模型位置与覆盖 bin 计划

- **观察点**：`io_out_valid` 与 `io_out_bits_entrance`（控制）；`io_in_1_ready`（反压）；21 个 payload 字段逐字段对账，重点区分 17 个两路共有字段、in_0 独有的 `accessType.instrType` 与 `uop.exceptionVec_19`、in_1 独有的 `ssid` 与 `storeSetHit`。
- **模型与比较位置（后续阶段实现）**：独立参考模型按第 1 节结果域及 design 规格的候选规则逐字段生成 expected，不读取 DUT 内部或输出作为答案；比较器按 `behavior_matrix` 的唯一 id 调用 `ut_check`，每个 planned 单元都必须在真实 DUT 快照上实际比较。文件位置将在后续环境/测试实现阶段登记到 `docs/reviews/` 与 `tests/`。
- **覆盖 bin 计划**：4 种 valid 组合；entrance 的 3 个可达编码（`4'h1`、`4'h8`、`4'h2`）；in_0/in_1 各自选中下的 21 字段透传保真；11 个 gated 字段的每字段“未选中=0 / 选中=源值”交叉；未选中源翻转不变性；bubble 控制与常量字段；重复/交替/载荷变化的无状态序列。实际命中计数留待后续同轮运行统计，不以声明代替采样。

## 4. 大空间与抽样说明

输入载荷位宽总和很大，两路载荷全笛卡尔积不可行且无必要：本模块无状态，输出只取决于当前两路 valid 与当前载荷。对控制维度（valid 4 组合、in_1 handshake）采用定向穷举；对每个 gated 字段采用“选中源 0/1 × 未选中源 0/1”定向成对样本；对宽字段采用全 1、交替位、单比特边界与互补翻转模式检查位宽保真与截断；对输入序列采用重复相同快照、四组合交替和固定 valid 下翻转载荷三类序列覆盖无历史性质。其余随机载荷样本由后续约束随机/定向抽样补充，不把未展开的载荷组合声称为已覆盖。

## 5. 退出与残余

8 条 FC 均至少有一个 active 场景（共 10 个场景：8 个 active 加 2 个 deferred）；矩阵中 41 行 `planned` 由真实 DUT 上逐项 `ut_check` 比较，2 行 `gap` 归入独立 deferred 场景并保留未确认依据：R-BUBBLE 的 bubble 载荷合同承诺（S-BUBBLE-CONTRACT / M-BUBBLE-CONTRACT）和 R-OBS-IN1-FIELDS 的消费者合同确认（S-OBS-CONSUMER-CONTRACT / M-OBS-CONSUMER-CONTRACT）。全部 FC 当前为 inferred/open，资料模式为 derive 且无独立文档，因此交付 A（硬件通过型交付）现在不成立；退出时按交付 B 如实披露实测结果、未确认项和残余风险。实际 run/nodeid/通过失败数量写入 `docs/reviews/` 与最终报告，不回填到本规格。

```yaml
kind: verification
dut: Arbiter3_StoreStageIO
behavior_matrix:
- id: M-PRIORITY-00
  scenario: S-PRIORITY
  checkpoint: CK-PRIORITY
  outcome: 双无效（in_0_valid=0,in_1_valid=0）：out_valid=0 且 entrance=4'h2
  status: planned
- id: M-PRIORITY-01
  scenario: S-PRIORITY
  checkpoint: CK-PRIORITY
  outcome: 仅 in_1 有效：out_valid=1 且 entrance=4'h8
  status: planned
- id: M-PRIORITY-10
  scenario: S-PRIORITY
  checkpoint: CK-PRIORITY
  outcome: 仅 in_0 有效：out_valid=1 且 entrance=4'h1
  status: planned
- id: M-PRIORITY-11
  scenario: S-PRIORITY
  checkpoint: CK-PRIORITY
  outcome: 同拍双有效：in_0 优先，out_valid=1 且 entrance=4'h1
  status: planned
- id: M-READY-IN0-LOW
  scenario: S-READY
  checkpoint: CK-READY
  outcome: in_0_valid=0（in_1_valid=0/1）时 io_in_1_ready=1
  status: planned
- id: M-READY-IN0-HIGH
  scenario: S-READY
  checkpoint: CK-READY
  outcome: in_0_valid=1（in_1_valid=0/1）时 io_in_1_ready=0，与 in_1_valid 无关
  status: planned
- id: M-READY-IN0-ACCEPT
  scenario: S-READY
  checkpoint: CK-READY
  outcome: in_0_valid=1 的每次求值均被接受：out_valid=1、entrance=4'h1，无阻塞或丢弃
  status: planned
- id: M-READY-IN1-HANDSHAKE
  scenario: S-READY
  checkpoint: CK-READY
  outcome: in_1 仅在 io_in_1_valid=1 且 io_in_1_ready=1 的求值（01）完成一次提交；被反压的组合（11）不产生 in_1 响应归属
  status: planned
- id: M-IN0-PASS-FIELDS
  scenario: S-IN0-PASS
  checkpoint: CK-IN0-PASS
  outcome: in_0_valid=1 且 in_1_valid=0/1 时 out_valid=1、entrance=4'h1，19 个有 in_0 输入来源的输出字段逐字段等于 in_0 当前输入
  status: planned
- id: M-IN0-PASS-SYNTH-SSID
  scenario: S-IN0-PASS
  checkpoint: CK-IN0-PASS
  outcome: 选中 in_0 时 io_out_bits_ssid 恒为 6'h0
  status: planned
- id: M-IN0-PASS-SYNTH-SET
  scenario: S-IN0-PASS
  checkpoint: CK-IN0-PASS
  outcome: 选中 in_0 时 io_out_bits_storeSetHit 恒为 1'b0
  status: planned
- id: M-IN0-PASS-BOUNDARY
  scenario: S-IN0-PASS
  checkpoint: CK-IN0-PASS
  outcome: in_0 19 字段全 1/交替位/单比特翻转边界模式下输出逐字段保真，无位宽截断或粘连
  status: planned
- id: M-IN1-PASS-FIELDS
  scenario: S-IN1-PASS
  checkpoint: CK-IN1-PASS
  outcome: in_0_valid=0/in_1_valid=1 时 out_valid=1、entrance=4'h8，19 个有 in_1 输入来源的字段（含 ssid/storeSetHit）逐字段等于 in_1 当前输入
  status: planned
- id: M-IN1-PASS-INSTRTYPE
  scenario: S-IN1-PASS
  checkpoint: CK-IN1-PASS
  outcome: 选中 in_1 时 io_out_bits_accessType_instrType 恒为 3'h1
  status: planned
- id: M-IN1-PASS-EXCV19
  scenario: S-IN1-PASS
  checkpoint: CK-IN1-PASS
  outcome: 选中 in_1 时 io_out_bits_uop_exceptionVec_19 恒为 1'b0
  status: planned
- id: M-IN1-PASS-BOUNDARY
  scenario: S-IN1-PASS
  checkpoint: CK-IN1-PASS
  outcome: in_1 19 字段全 1/交替位/单比特翻转边界模式下输出逐字段保真，无位宽截断或粘连
  status: planned
- id: M-ISOL-FLIP-IN0SEL
  scenario: S-ISOLATION
  checkpoint: CK-ISOLATION
  outcome: 选中 in_0 时翻转 in_1_valid 与 in_1 全部载荷，23 个输出信号全部保持不变（in_1 不泄漏）
  status: planned
- id: M-ISOL-FLIP-IN1SEL
  scenario: S-ISOLATION
  checkpoint: CK-ISOLATION
  outcome: 选中 in_1（in_0_valid=0）时翻转 in_0 全部载荷，23 个输出信号全部保持不变（in_0 载荷不泄漏）
  status: planned
- id: M-ISOL-FLIP-BUBBLE
  scenario: S-ISOLATION
  checkpoint: CK-ISOLATION
  outcome: 双无效（00）时翻转两路全部载荷，23 个输出信号全部保持不变（无效源不泄漏）
  status: planned
- id: M-ISOL-GATED-ISCBO
  scenario: S-ISOLATION
  checkpoint: CK-ISOLATION
  outcome: accessType.isCbo 仅在源被选中时等于源值，未选中或双无效时为 0
  status: planned
- id: M-ISOL-GATED-ISCBONZ
  scenario: S-ISOLATION
  checkpoint: CK-ISOLATION
  outcome: accessType.isCboNoZero 仅在源被选中时等于源值，未选中或双无效时为 0
  status: planned
- id: M-ISOL-GATED-ISRVC
  scenario: S-ISOLATION
  checkpoint: CK-ISOLATION
  outcome: uop.isRVC 仅在源被选中时等于源值，未选中或双无效时为 0
  status: planned
- id: M-ISOL-GATED-FTQFLAG
  scenario: S-ISOLATION
  checkpoint: CK-ISOLATION
  outcome: uop.ftqPtr.flag 仅在源被选中时等于源值，未选中或双无效时为 0
  status: planned
- id: M-ISOL-GATED-ROBFLAG
  scenario: S-ISOLATION
  checkpoint: CK-ISOLATION
  outcome: uop.robIdx.flag 仅在源被选中时等于源值，未选中或双无效时为 0
  status: planned
- id: M-ISOL-GATED-ROBFORMER
  scenario: S-ISOLATION
  checkpoint: CK-ISOLATION
  outcome: uop.robIdx.isFormer 仅在源被选中时等于源值，未选中或双无效时为 0
  status: planned
- id: M-ISOL-GATED-SQFIRST
  scenario: S-ISOLATION
  checkpoint: CK-ISOLATION
  outcome: uop.sqIdx.first_flag 仅在源被选中时等于源值，未选中或双无效时为 0
  status: planned
- id: M-ISOL-GATED-SQSECD
  scenario: S-ISOLATION
  checkpoint: CK-ISOLATION
  outcome: uop.sqIdx.second_flag 仅在源被选中时等于源值，未选中或双无效时为 0
  status: planned
- id: M-ISOL-GATED-EXCV19
  scenario: S-ISOLATION
  checkpoint: CK-ISOLATION
  outcome: uop.exceptionVec_19 仅在 in_0 被选中时等于 io_in_0_bits_uop_exceptionVec_19，in_1 选中或双无效时恒为 0
  status: planned
- id: M-ISOL-GATED-SSID
  scenario: S-ISOLATION
  checkpoint: CK-ISOLATION
  outcome: io_out_bits_ssid 仅在 in_1 被选中时等于 io_in_1_bits_ssid，in_0 选中或双无效时恒为 0
  status: planned
- id: M-ISOL-GATED-SET
  scenario: S-ISOLATION
  checkpoint: CK-ISOLATION
  outcome: io_out_bits_storeSetHit 仅在 in_1 被选中时等于 io_in_1_bits_storeSetHit，in_0 选中或双无效时恒为 0
  status: planned
- id: M-BUBBLE-CTRL
  scenario: S-BUBBLE
  checkpoint: CK-BUBBLE
  outcome: 双无效时 out_valid=0 且 io_in_1_ready=1
  status: planned
- id: M-BUBBLE-ENTRANCE
  scenario: S-BUBBLE
  checkpoint: CK-BUBBLE
  outcome: 双无效时 entrance=4'h2
  status: planned
- id: M-BUBBLE-CONST-NONZERO
  scenario: S-BUBBLE
  checkpoint: CK-BUBBLE
  outcome: 双无效时 payload 中 instrType=3'h4、size=3'h4、mask=16'hFFFF
  status: planned
- id: M-BUBBLE-CONST-ZERO
  scenario: S-BUBBLE
  checkpoint: CK-BUBBLE
  outcome: 双无效时其余 18 个 payload 字段均为 0
  status: planned
- id: M-BUBBLE-CONTRACT
  scenario: S-BUBBLE-CONTRACT
  checkpoint: CK-BUBBLE
  outcome: bubble 固定载荷是否为架构合同承诺待设计 owner 确认
  status: gap
  reason: R-BUBBLE 依据为 open：没有独立合同说明 bubble 载荷是 don't-care 还是必须常量；补齐设计 owner 确认并重启核对后关闭该 gap，当前常量比较仅记录生成实现表征
- id: M-COMB-REPEAT
  scenario: S-COMB
  checkpoint: CK-COMB
  outcome: 相同输入快照重复组合求值，23 个输出完全一致
  status: planned
- id: M-COMB-ALTERNATE
  scenario: S-COMB
  checkpoint: CK-COMB
  outcome: 两路 valid 四种组合交替变化时，每次求值输出仅跟随当前输入，无历史残留
  status: planned
- id: M-COMB-PAYLOAD-CHANGE
  scenario: S-COMB
  checkpoint: CK-COMB
  outcome: 固定 valid 组合下改变两路载荷时，输出立即按当前载荷重新组合，不保留上一载荷
  status: planned
- id: M-OBS-IN1-INSTRTYPE
  scenario: S-OBS
  checkpoint: CK-OBS-FIELDS
  outcome: 选中 in_1 时 io_out_bits_accessType_instrType 观察值为 3'h1 且 in_1 无 instrType 输入端口
  status: planned
- id: M-OBS-IN1-EXCV19
  scenario: S-OBS
  checkpoint: CK-OBS-FIELDS
  outcome: 选中 in_1 时 io_out_bits_uop_exceptionVec_19 观察值为 1'b0 且 in_1 无 exceptionVec_19 输入端口
  status: planned
- id: M-OBS-IN0-SSID
  scenario: S-OBS
  checkpoint: CK-OBS-FIELDS
  outcome: 选中 in_0 时 io_out_bits_ssid 观察值为 6'h0 且 in_0 无 ssid 输入端口
  status: planned
- id: M-OBS-IN0-SET
  scenario: S-OBS
  checkpoint: CK-OBS-FIELDS
  outcome: 选中 in_0 时 io_out_bits_storeSetHit 观察值为 1'b0 且 in_0 无 storeSetHit 输入端口
  status: planned
- id: M-OBS-CONSUMER-CONTRACT
  scenario: S-OBS-CONSUMER-CONTRACT
  checkpoint: CK-OBS-FIELDS
  outcome: in_1 常量 instrType=3'h1/exceptionVec_19=0 与 in_0 的 ssid/storeSetHit=0 是否符合消费者合同需求
  status: gap
  reason: 缺少独立消费者/父块接口合同（NewStoreUnit.scala:507-511 读取 ssid/storeSetHit 等仅为实现上下文）；取得设计 owner 确认并重启核对后关闭 gap
scenarios:
- id: S-PRIORITY
  requirement: R-PRIORITY
  stimulus: 生产者 A/B 在 io_in_0_valid/io_in_1_valid 上依次驱动 00、01、10、11 四种合法电平组合；每种组合下 A 与 B 的 19 个载荷字段均驱动互不相等、非零且可区分的确定值（valid=0
    时保持不同确定值作为 don't-care）。无时钟/复位/输出 ready；组合求值稳定后一次性读取 io_out_valid 与 io_out_bits_entrance。
  expected: 00→out_valid=0、entrance=4'h2；01→out_valid=1、entrance=4'h8；10→out_valid=1、entrance=4'h1；11→out_valid=1、entrance=4'h1（in_0
    优先）。out_valid 等于 io_in_0_valid | io_in_1_valid。
  oracle: 按 R-PRIORITY 真值表独立建模的优先级参考模型（仅依赖两路 valid 与规格编码，不读取 DUT 输出；R-PRIORITY 当前依据 inferred，待独立合同确认）。
  completion: 四种 valid 组合各完成一次组合稳定后的 out_valid 与 entrance 比较；任一组合不符即保留 FAIL，不重复重试掩盖；单次组合求值即判定，无响应丢失窗口或多次响应计数。
  status: active
- id: S-READY
  requirement: R-READY-BACKPRESSURE
  stimulus: 在 00、01、10、11 四种 valid 组合下驱动两路载荷为不同确定值；生产者 B 在 io_in_1_valid && !io_in_1_ready 时保持其在 io_in_1_* 上的请求与载荷不变（合法反压前态），在
    io_in_1_valid && io_in_1_ready 的单次求值中提交一次后再改变载荷。每组组合组合求值稳定后读取 io_in_1_ready、io_out_valid、io_out_bits_entrance。
  expected: io_in_1_ready = ~io_in_0_valid，与 io_in_1_valid 无关：in_0=0 时 ready=1（00、01），in_0=1 时 ready=0（10、11）；in_1 仅在 01 情形完成一次接受（io_in_1_valid
    && io_in_1_ready）；in_0_valid=1 的每个求值均 out_valid=1 且 entrance=4'h1，in_0 不被阻塞或丢弃。
  oracle: 按 R-READY-BACKPRESSURE 独立建模的反压/接受模型（ready=~in_0_valid，in_0_valid=>out_valid=1/entrance=4'h1；inferred，待独立合同确认）。
  completion: 四种 valid 组合下 ready、out_valid、entrance 全部比较完毕；in_0_valid=1 的每个求值均确认被接受；in_1 仅在 ready=1 且 valid=1 的求值计一次提交，无重复或遗漏计数。
  status: active
- id: S-IN0-PASS
  requirement: R-PASSTHROUGH-IN0
  stimulus: 生产者 A 令 io_in_0_valid=1，向 io_in_0_bits_* 的 19 个输入字段驱动非零、互异且含全 1/交替位/单比特边界的确定载荷；分别在生产者 B 的 io_in_1_valid=0 与 =1
    两种情形下进行，B 的 19 个载荷驱动与 A 不同的非零值并做互补翻转；每次组合稳定后读取 io_out_valid、io_out_bits_entrance 与 21 个输出 payload 字段。
  expected: 两种 in_1_valid 情形下 out_valid=1、entrance=4'h1；17 个两路共有字段等于 A 在 io_in_0_bits_* 的当前输入；accessType.instrType 与 uop.exceptionVec_19
    等于 A 的对应输入；io_out_bits_ssid=6'h0、io_out_bits_storeSetHit=1'b0。输入翻转后输出逐字段跟随 A 当前快照，不随 B 变化。
  oracle: 独立输入快照透传模型：将 19 个 in_0 输入字段逐一映射到对应输出字段，并对无输入端口字段固定期望 0（依据 R-PASSTHROUGH-IN0，inferred；ssid/storeSetHit 合成语义另见 R-OBS-IN1-FIELDS
    open）。
  completion: in_0_valid=1 且 in_1_valid=0/1 两种情形、每种至少两组可区分载荷模式（含翻转与边界）下，21 个输出字段逐字段比较完毕；同输入重复求值一致；无响应丢失或额度计数。
  status: active
- id: S-IN1-PASS
  requirement: R-PASSTHROUGH-IN1
  stimulus: 生产者 A 保持 io_in_0_valid=0（其载荷驱动非默认非零 don't-care 值），生产者 B 令 io_in_1_valid=1 并向 io_in_1_* 的 19 个输入字段驱动非零互异、含全 1/交替位/单比特边界的载荷并在求值间翻转；每次组合稳定后读取
    io_out_valid、io_out_bits_entrance 与 21 个输出 payload 字段。
  expected: out_valid=1、entrance=4'h8；17 个共有字段等于 B 在 io_in_1_* 的当前输入；ssid、storeSetHit 等于 B 的对应输入；accessType.instrType 固定 3'h1、uop.exceptionVec_19
    固定 1'b0；输出不随 A 的 don't-care 载荷变化。
  oracle: 独立输入快照透传模型：17 共有字段及 ssid/storeSetHit 来自 in_1 当前输入，instrType 固定 3'h1、exceptionVec_19 固定 0（R-PASSTHROUGH-IN1 inferred；合成常量语义
    open）。
  completion: in_0_valid=0/in_1_valid=1 下至少两组可区分载荷（含翻转与边界）完成 21 字段逐字段比较与合成常量核对；无多次响应或额外输出。
  status: active
- id: S-ISOLATION
  requirement: R-ISOLATION-GATED
  stimulus: 分别选中 in_0（io_in_0_valid=1，in_1_valid 取 0 与 1）与选中 in_1（io_in_0_valid=0, io_in_1_valid=1），并对未选中源的全部载荷（含各 gated 字段）做单比特/多比特翻转；在双无效（00）下将两路全部载荷翻转为全
    1/交替模式。成对求值保持选中源与 valid 组合不变，组合稳定后读取 out_valid、entrance 与全部 21 个 payload 字段。
  expected: 未选中源载荷翻转不改变任何输出；11 个 valid-gated 字段在对应源未被选中或 valid=0 时恒为 0，在源被选中时等于源值：accessType.isCbo、isCboNoZero、uop.isRVC、ftqPtr.flag、robIdx.flag、robIdx.isFormer、sqIdx.first_flag、sqIdx.second_flag（两路共有），uop.exceptionVec_19（仅
    in_0），ssid、storeSetHit（仅 in_1）。
  oracle: 独立隔离/门控模型：对每个 gated 字段按'选中源决定、未选中/无效源贡献 0'求值，并对未选中源翻转前后做不变性比较（R-ISOLATION-GATED inferred）。
  completion: 选中 in_0 与选中 in_1 两种情形下对未选中源逐字段翻转的成对比较全部完成；11 个 gated 字段各自在未选中=0 与选中=源值两种条件下均完成比较；双无效下翻转两路载荷输出保持不变。
  status: active
- id: S-BUBBLE
  requirement: R-BUBBLE
  stimulus: 生产者 A 与 B 同时令 io_in_0_valid=0、io_in_1_valid=0；两路 19 个载荷字段驱动非默认确定值（全 1 与交替位模式）以确认不泄漏；组合稳定后读取 io_out_valid、io_in_1_ready、io_out_bits_entrance
    与 21 个 payload 字段。
  expected: out_valid=0、io_in_1_ready=1；entrance=4'h2；accessType.instrType=3'h4、size=3'h4、mask=16'hFFFF；其余 18 个 payload 字段为
    0。
  oracle: 生成 RTL 候选 bubble 常量表（按 R-BUBBLE 记录的实现观察；依据 open，不是已确认架构合同）；另以双无效下载荷翻转不变性作独立于具体常量值的一致性对照。
  completion: 两路 valid=0 且载荷非默认下完成一次全字段比较；在 R-BUBBLE 独立确认前，常量值仅作为生成实现表征保持 open，不得据此声明已确认架构义务通过。
  status: active
- id: S-COMB
  requirement: R-COMB-NO-STATE
  stimulus: 连续进行多组组合求值：输入在两路 valid 的四种组合间交替、在相同输入快照上重复求值，并在每组内改变两路载荷；无时钟、无复位、不插入等待拍，每次仅施加当前输入电平并等待组合传播稳定后读取全部 23 个输出信号（out_valid、in_1_ready、entrance、21
    payload）。
  expected: 每次求值的 23 个输出仅等于当前输入快照经组合规则所得结果；相同输入重复求值输出完全相同；后续输入变化立即映射到新输出且不残留上一快照历史（例如上一求值选中 in_0 的载荷不得出现在仅 in_1 有效或双无效输出）。模块端口无
    clk/rst，不存在跨拍记忆。
  oracle: 无状态组合参考模型：对每个当前输入快照独立求值且不保存历史状态（R-COMB-NO-STATE inferred；以重复求值一致性和跨快照不残留为独立性质检查）。
  completion: 覆盖至少四组 valid 组合交替序列、同一输入重复求值、固定 valid 下载荷变化三类序列后，所有求值与当前输入快照一致且无历史残留；完成全部比较后方算完成。
  status: active
- id: S-OBS
  requirement: R-OBS-IN1-FIELDS
  stimulus: 定向选中 in_1（io_in_0_valid=0, io_in_1_valid=1）并改变两路载荷，读取 io_out_bits_accessType_instrType 与 io_out_bits_uop_exceptionVec_19；定向选中
    in_0（io_in_0_valid=1，in_1_valid=0/1）并改变 io_in_1_bits_ssid/storeSetHit 与两路载荷，读取 io_out_bits_ssid 与 io_out_bits_storeSetHit；同时对照工作区生成
    RTL 端口清单记录这四个字段在各路的输入端口缺失情况。
  expected: in_1 被选中时输出 instrType 恒为 3'h1、exceptionVec_19 恒为 1'b0，且 in_1 无对应输入端口；in_0 被选中时 ssid 恒为 6'h0、storeSetHit 恒为 1'b0，且
    in_0 无对应输入端口。独立消费者合同尚未提供，常量是否满足消费者需求保持 open。
  oracle: 生成 RTL 端口清单（Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv 端口列表）与实际输出观察对账；无独立消费者合同，字段语义保持 open，不以常量观察替代需求确认。
  completion: 四个缺失字段端口在对应选中源下均完成观察与端口清单对账；在消费者合同/设计 owner 确认前保持 open，不作为已确认需求 PASS；确认后复核并关闭 gap。
  status: active
- id: S-BUBBLE-CONTRACT
  requirement: R-BUBBLE
  stimulus: 待设计 owner 确认 bubble 载荷是否属架构合同承诺后定义；当前不构造额外激励，也不以生成 RTL 常量表征冒充已确认合同
  expected: 待确认；bubble 载荷可能为 don't-care 或必须为固定常量，M-BUBBLE-CONTRACT 保持 gap
  oracle: 无独立设计合同；当前仅记录生成 RTL 候选常量表作为实现观察
  completion: 取得设计 owner 对 bubble 载荷的确认并重启核对后定义 expected、补齐独立比较并关闭 gap；在此之前保持 deferred 且不得判为已确认架构义务通过
  status: deferred
  reason: R-BUBBLE 依据为 open：没有独立合同说明 bubble 载荷是 don't-care 还是必须常量；补齐设计 owner 确认并重启核对后关闭该 gap，当前常量比较仅记录生成实现表征
- id: S-OBS-CONSUMER-CONTRACT
  requirement: R-OBS-IN1-FIELDS
  stimulus: 待提供独立消费者/父块接口合同后定义；当前仅保留 S-OBS 的选中源常量观察与端口清单对账，不构造额外合同激励
  expected: 待确认；in_1 常量 instrType=3'h1/exceptionVec_19=0 与 in_0 的 ssid/storeSetHit=0 是否符合消费者需求尚无独立依据，M-OBS-CONSUMER-CONTRACT 保持 gap
  oracle: 无独立消费者/父块合同；NewStoreUnit.scala 等仅是实现上下文，不能作为已确认来源
  completion: 取得独立消费者/父块接口合同并重启核对后确认常量合成语义、补齐必要检查并关闭 gap；在此之前保持 deferred 且不得宣称已确认需求 PASS
  status: deferred
  reason: 缺少独立消费者/父块接口合同（NewStoreUnit.scala:507-511 读取 ssid/storeSetHit 等仅为实现上下文）；取得设计 owner 确认并重启核对后关闭 gap
```
