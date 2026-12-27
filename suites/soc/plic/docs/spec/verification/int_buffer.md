
# int_buffer 验证规格

## 对象与证据范围

验证对象为 `dut:plic/int_buffer`，实际 RTL top 为 `IntBuffer`，工作流 DUT 键与 testbench 均为 `int_buffer`。本次基线为香山公开主线 `public-9b0eeb0a5` 的 `DefaultConfig`，XiangShan commit 为 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`；当前 RTL 为 [inputs/rtl/IntBuffer.sv](../../../manifest/int_buffer.json)，SHA-256 为 `d317ae2322b50f7e8499c1c0a5a97afab344f3d1f7433a26c60d38e3246d8fdf`。这些版本与范围与 [设计规格](../design/int_buffer.md) 和 [baseline.json](../../../manifest/int_buffer.json) 一致。

设计规格已登记 8 个行为族、10 条要求和 10 个检查点。本工程盘点模式为 `derive`，启动时没有独立设计或验证文档；因此六条叶级候选行为保持 `inferred`，四条生产输入域、复位时序、启动和父级交接要求保持 `open`。`previous_project/` 仅作为只读的稳定 ID 与结构参考，不构成本轮独立来源、旧收据或当前基线运行信用。本文件只定义验证场景、判据和残余范围；本阶段不执行构建或仿真，不填写尚未执行的 `pass` 或 `fail`。

## 端口事务、相位与判据

- 本层硬件接口只有四个单比特端口：`clock` 由局部时钟源驱动，`reset` 由局部复位源驱动，`auto_in_0` 由局部数据 producer 驱动，`auto_out_0` 由叶级接收观察器读取。单元测试代驱上游端口只说明接口角色，不把上游整机行为或测试 API 名称当成本层事务。
- 接口没有 `valid`、`ready`、`enable`、地址、事务 ID、应答、背压、flush/redirect、异常或响应端口。因此本层事务只有两类：一是具有明确前态的**单周期事件**，例如 `clock` 上升沿采样、`reset` 断言或释放；二是事件之间的**保持电平或静止窗口**。本层不凭空建立握手、重放、取消或错误响应语义。
- 每次比较都要求先由显式复位或已结算的活动沿建立可区分前态。事件前快照取稳定区；事件后快照取求值、非阻塞更新和输出连线传播均完成、下一次驱动之前。静止窗口要在窗口两端确认没有遗漏的 `clock` 上升沿、`reset` 断言或其他更新事件。
- 接收观察器在每个所需相位同时记录 `clock`、`reset`、`auto_in_0`、`auto_out_0`，按场景事件序号和 `before`/`after`/`quiet` 相位对账。`auto_out_0` 是唯一输出；不从 DUT 内部寄存器、实际输出或启动读数回填 expected。
- 六个 active 场景的 expected 由预先安排的复位、时钟、数据电平历史及当前设计规格的候选规则给出。该判据独立于运行时 DUT 输出，但语义仍是 `inferred`，不能替代同基线独立生产合同；四条 deferred 场景没有独立 oracle，保持 `gap`。每个场景都有有限事件窗口和完成义务，漏拍、重复、错序、错相、未结算或出现额外输出变化都使该场景未完成。

## 要求、检查点与判别样本

| 设计要求与检查点 | 场景 | 判别样本与观察义务 |
|---|---|---|
| `IB-SAMPLE` / `IB-C-SAMPLE` | `IB-SC-SAMPLE` | `reset=0` 时安排相邻两个 `clock` 上升沿，沿前稳定输入依次为 `1`、`0`。每个沿前 `auto_out_0` 保持上一已结算样本，沿后分别变为 `1`、`0`；可区分组合直通、错沿、漏采和晚一沿。 |
| `IB-HOLD` / `IB-C-HOLD` | `IB-SC-HOLD` | 先建立已知样本 `q=0` 和 `q=1`，在 `clock` 固定低相、固定高相以及下降沿窗口把 `auto_in_0` 改为 `1-q`。窗口前后 `auto_out_0` 均保持 `q`；相反输入可区分数据直通或下降沿误采。 |
| `IB-RESET-ASSERT` / `IB-C-RESET-ASSERT` | `IB-SC-RESET-ASSERT` | 先经上升沿建立高前态并保持 `auto_in_0=1`，在 `clock` 固定的低相和高相分别单独令 `reset` 从 `0` 升到 `1`。断言前读 `1`，断言结算后且无任何时钟沿时读 `0`；可区分仅同步复位或复位不生效。 |
| `IB-RESET-PRIORITY` / `IB-C-RESET-PRIORITY` | `IB-SC-RESET-PRIORITY` | 复位已断言并清零后保持 `reset=1`，分别让 `auto_in_0=0` 和 `1` 跨过上升沿。复位基点、数据变化后以及每个受测沿前后 `auto_out_0` 均为 `0`；高输入是判别样本，低输入是对照。 |
| `IB-RESET-RELEASE` / `IB-C-RESET-RELEASE` | `IB-SC-RESET-RELEASE` | 经显式复位建立零前态，保持 `auto_in_0=1`，在 `clock` 固定低相和高相分别单独令 `reset` 从 `1` 降到 `0`。释放前、释放结算后以及下一时钟沿前的静止快照均为 `0`；可区分释放即采样、恢复旧值或组合直通。 |
| `IB-RESET-FIRST-SAMPLE` / `IB-C-RESET-FIRST-SAMPLE` | `IB-SC-RESET-FIRST-SAMPLE` | 在输入 `0` 时释放复位；判别分支在首个上升沿前把输入稳定改为 `1`，对照分支保持 `0`。两分支首沿前均为 `0`，首沿结算后分别等于当沿输入；可区分首沿直通、丢失首样本、额外等待一沿或恒定拉高。 |
| `IB-OPEN-INPUT-DOMAIN` / `IB-C-INPUT-DOMAIN` | `IB-SC-INPUT-DOMAIN` | 需取得同基线 producer 的实际接线、数据编码、合法变化历史和稳定窗口，才能判断采样、保持和首样本的生产可达性；当前只保留 gap。 |
| `IB-OPEN-RESET-TIMING` / `IB-C-RESET-TIMING` | `IB-SC-RESET-TIMING` | 需取得同基线复位拓扑、极性映射、最小脉宽、恢复窗口及复位与时钟精确同刻的允许规则；当前只保留 gap。 |
| `IB-OPEN-STARTUP` / `IB-C-STARTUP` | `IB-SC-STARTUP` | 需取得同基线上电启动序列、首个有效输出和消费者首次获准读取时刻，并核对父级首读；当前只保留 gap。 |
| `IB-OPEN-INTEGRATION` / `IB-C-INTEGRATION` | `IB-SC-INTEGRATION` | 需取得同 commit、同 `DefaultConfig` 的父级实例、接收端字段、时钟域、读点和交接延迟；当前只保留 gap。 |

## 行为矩阵、等价类与抽样依据

本层结果域按单比特输出及可观察事件划分：采样更新、旧样本保持、独立清零、持续清零、释放后保持零和复位后首沿更新。对两个电平、相反前态、静止相位、下降沿和复位历史做定向组合。由于接口只有三个一位输入和一个一位输出，不存在可枚举的宽地址、事务 ID 或 payload 空间；下面的有界定向样本覆盖每个候选规则的判别边界，不声称穷举任意长度历史。任何生产合法历史在 `IB-OPEN-INPUT-DOMAIN` 和 `IB-OPEN-RESET-TIMING` 关闭前都不能被当成已确认域。

| 行为族 | 合法实验边界与历史 | 适用结果域 | 定向抽样依据与处置 |
|---|---|---|---|
| `IB-G-SAMPLE` | `reset=0`；已知前态 `0/1`；相邻两个上升沿 | 正常：沿后更新为当沿输入；对照：沿前保持旧值 | 输入取相反值 `1`、`0`，使直通、错沿和晚一沿产生不同快照；`IB-SC-SAMPLE` 为 planned，生产合法域由 `IB-SC-INPUT-DOMAIN` 保留 gap。 |
| `IB-G-HOLD` | `reset=0`；已知样本 `q=0/1`；低相、高相和下降沿 | 正常：静止及下降沿保持 `q`；错误：直通或下降沿误采为 `1-q` | 在每个相位和下降沿前安排相反输入，覆盖两个极性；`IB-SC-HOLD` 为 planned，生产扰动窗口保留 gap。 |
| `IB-G-RESET-ASSERT` | 已知高前态、`auto_in_0=1`、固定时钟低相/高相、单独复位上升 | 正常：断言后无时钟沿即清零；错误：等到上升沿才清零 | 断言前后快照和“无时钟边沿”前提共同区分异步清零与同步清零；`IB-SC-RESET-ASSERT` 为 planned，精确时序保留 gap。 |
| `IB-G-RESET-PRIORITY` | `reset=1` 跨过活动上升沿；输入分别稳定为 `0`、`1` | 正常：输出持续为 `0`；错误：高输入覆盖复位 | 低输入提供对照，高输入提供判别；`IB-SC-RESET-PRIORITY` 为 planned，生产复位保持纪律保留 gap。 |
| `IB-G-RESET-RELEASE` | 已清零、`auto_in_0=1`、固定时钟低相/高相、单独复位下降 | 正常：释放窗口保持 `0`；错误：释放即采样或恢复旧值 | 三处静止快照（释放前、释放后、下一沿前）核对释放副作用；`IB-SC-RESET-RELEASE` 为 planned，释放约束保留 gap。 |
| `IB-G-RESET-FIRST-SAMPLE` | 释放时输入 `0`；首个上升沿前输入为 `1` 或 `0` | 正常：首沿结算后为当沿输入；错误：直通、丢首样本、晚一沿或恒定高 | 两条同复位历史只改变首沿输入，形成判别与对照；`IB-SC-RESET-FIRST-SAMPLE` 为 planned，恢复和首样本许可保留 gap。 |
| `IB-G-STARTUP` | 上电、无显式复位或首次显式复位、首次有效输出与首次消费 | gap：当前没有独立启动结果域 | 条件初始化只提供实现线索，不能定义生产有效点；`IB-SC-STARTUP` 为 deferred。 |
| `IB-G-HANDOFF` | 同基线父实例中的 producer、reset 源、consumer 及读点 | gap：当前没有父级交接结果域 | 叶级只有 `auto_out_0` 一位电平，父级字段和读点未提供；`IB-SC-INTEGRATION` 为 deferred。 |

握手、背压、错误/故障响应、重放、refill、取消、flush/redirect、tag/ID/槽位以及系统级性能、功耗和模拟时序均属于当前端口的 out-of-domain 范围：DUT 没有相应输入或响应端口，也没有独立合同支持这些结果域，因此不制造伪场景或把它们计作通过。X/Z、亚稳态、未采样脉冲和物理脉宽也不在叶级数字快照的证明范围内；精确同刻事件归 `IB-SC-RESET-TIMING` 的 deferred 范围。

`planned` 只表示已定义待执行比较，不是 PASS；`gap` 表示缺少独立依据、观察或合法输入域，必须由对应负责人补齐后才能关闭。场景状态 `active` 表示本轮计划执行；`deferred` 表示当前不能按独立 oracle 合法执行，不能因登记了场景而视为已覆盖。

## 独立 oracle、身份与完成义务

| Oracle/判据 | 来源、版本与条款 | 适用域 | 独立性与限制 |
|---|---|---|---|
| `O-PLAN` | 本文件预先安排的复位、时钟和 `auto_in_0` 历史；当前设计规格 `ut_project/docs/spec/design/int_buffer.md` 的 `IB-SAMPLE` 至 `IB-RESET-FIRST-SAMPLE`；基线 `public-9b0eeb0a5 / DefaultConfig` | 六个 active 叶级候选场景 | 独立于运行时 DUT 输出和内部状态，但不独立于从 RTL 推导的候选语义；状态为 `inferred`，不得标成 `confirmed` 或用于关闭四条 OPEN。 |
| `O-PROD-INPUT` | 同基线 producer 接线、数据编码、合法变化历史和稳定窗口；当前缺失 | `IB-SC-INPUT-DOMAIN` 及采样/保持/首样本的生产合法域 | 无独立来源；保持 gap。 |
| `O-RESET` | 同基线复位拓扑、极性、最小脉宽、恢复窗口和精确同刻规则；当前缺失 | `IB-SC-RESET-TIMING` 及复位候选的生产时序域 | 无独立来源；保持 gap。 |
| `O-STARTUP` | 同基线上电启动序列、首个有效输出和消费者首次许可；当前缺失 | `IB-SC-STARTUP` | 无独立来源；保持 gap。 |
| `O-INTEGRATION` | 同基线父级实例、consumer 字段、时钟域、读点和交接延迟；当前缺失 | `IB-SC-INTEGRATION` | 无独立来源；保持 gap。 |

身份与粒度绑定如下：数据身份是单比特 `auto_in_0` 的稳定电平，输出单位是单比特 `auto_out_0`；场景内以事件序号和 `before`/`after`/`quiet` 相位区分同值重复事件，不使用不存在的地址、tag、槽位或事务 ID。父级 consumer 的字段身份和读点尚未提供，归 `IB-SC-INTEGRATION`，不能用叶级输出值反推。

代表性错误算法与正负对照已在 active 场景中安排：组合直通由沿前/静止输入改变与旧输出快照区分；下降沿误采由下降沿前后相反输入区分；仅同步复位由固定时钟下的独立断言区分；数据覆盖复位由持续复位时的高输入与低输入对照区分；释放即采样由高输入释放窗口区分；丢失首样本或额外等待一沿由首沿输入 `1` 与 `0` 两条历史区分。后续实现应把上述规则放入 `ut_project` 的 model、checker、coverage、env 和 tests；历史 `previous_project` 文件只作只读参考，本阶段不声称当前实现已经存在或已通过。

完成义务按场景分别结算：先核对复位/前态确实建立，再核对事件顺序、相位和全部预期快照，最后确认有限窗口内没有遗漏、重复或额外输出变化。后续测试节点、实际运行、波形和覆盖只能证明相应 active 场景的候选比较；deferred 场景在取得独立合同并完成实际比较前仍为未证明。

## 覆盖、接受与残余

- 原生覆盖目标保持 line **99%**、branch **99%**、toggle **90%**，用户要求最终原始行覆盖率严格大于 **60%**；该下界不替代原生目标。Toffee 功能覆盖按 `toffee-default-goals`，每个正权重 group、point 和 cross 目标为 **100%**；不得删分箱、降低目标、缩小交叉或扩大豁免。
- 后续实现必须把每个 active 场景绑定到真实测试节点、独立/候选 expected、逐事件比较、有限完成义务和覆盖定义。场景标签或覆盖命中不能替代实际比较；实际运行必须来自本工作区的新构建和新结果目录，不能沿用 `previous_project` 的旧收据或覆盖包。
- 当前阶段的 `planned` 场景只完成规格规划，未执行仿真，因此不能宣称功能通过或硬件接受。后续报告需分别记录构建、冒烟、定向、稳定全量、原生/功能覆盖和证据审查，并保留真实 `FAIL`、`ERROR`、`XFAIL`、`XPASS`、`SKIP`、`UNCERTAIN` 及未执行项。
- 四条 OPEN 残余继续阻塞硬件通过：`IB-OPEN-INPUT-DOMAIN` 缺同基线 producer 合同；`IB-OPEN-RESET-TIMING` 缺复位拓扑与精确时序合同；`IB-OPEN-STARTUP` 缺启动和首次消费依据；`IB-OPEN-INTEGRATION` 缺父级与 consumer 证据。它们分别由 `IB-SC-INPUT-DOMAIN`、`IB-SC-RESET-TIMING`、`IB-SC-STARTUP`、`IB-SC-INTEGRATION` 承接，取得版本化本地依据后还需重新核对受影响的要求、场景、oracle 和实际运行。

```yaml
kind: verification
dut: int_buffer
behavior_matrix:
- scenario: IB-SC-SAMPLE
  outcome: 正常采样：两个相邻上升沿沿后分别更新为 1、0，沿前保持旧样本
  status: planned
- scenario: IB-SC-HOLD
  outcome: 旧值保持：已知 0/1 前态在静止低相、高相及下降沿遇相反输入仍保持原值
  status: planned
- scenario: IB-SC-RESET-ASSERT
  outcome: 独立清零：固定时钟、已知高前态和高输入下，复位断言结算后无时钟沿即变 0
  status: planned
- scenario: IB-SC-RESET-PRIORITY
  outcome: 持续清零：复位为高时输入 0/1 的变化及受测上升沿均保持输出 0
  status: planned
- scenario: IB-SC-RESET-RELEASE
  outcome: 释放保持：固定时钟下复位释放结算后及下一沿前保持 0
  status: planned
- scenario: IB-SC-RESET-FIRST-SAMPLE
  outcome: 首沿更新：释放后首个上升沿沿前为 0，沿后按当沿输入为 1 或 0
  status: planned
- scenario: IB-SC-INPUT-DOMAIN
  outcome: 生产合法输入历史下的采样、保持与首样本结果
  status: gap
  reason: 缺同基线 producer 接线、数据语义、编码和合法时序；接口/设计负责人提供合同并完成合法历史比较后关闭。
- scenario: IB-SC-RESET-TIMING
  outcome: 生产复位拓扑和精确时序下的断言、持续、释放与首样本结果
  status: gap
  reason: 缺同基线复位拓扑、脉宽/恢复约束及精确同刻规则；复位/父级负责人确认适用域与分层检查后关闭。
- scenario: IB-SC-STARTUP
  outcome: 上电启动的首个有效输出与首次允许消费
  status: gap
  reason: 缺同基线启动序列、首个有效输出和消费者首次许可；复位与消费者负责人提供依据并核对父级首读后关闭。
- scenario: IB-SC-INTEGRATION
  outcome: 同基线父实例到真实消费者的交接
  status: gap
  reason: 缺同基线父实例、consumer 字段/读点/时钟域合同；集成负责人逐实例核对并完成所需父级观察后关闭。
scenarios:
- id: IB-SC-SAMPLE
  requirement: IB-SAMPLE
  status: active
  stimulus: 复位源显式断言 reset=1 并单独释放到 reset=0，建立已知零前态；时钟源随后产生两个相邻 clock 上升沿。producer 在首沿前固定低相将 auto_in_0 从 0 稳定为 1 并保持到首沿结算；首沿后在固定高相将
    auto_in_0 改为 0，保持跨下降沿并稳定到第二上升沿。
  expected: 接收观察器在两次数据变化结算后、每个上升沿前分别看到 auto_out_0=0、1，在两个上升沿结算后分别看到 1、0；每个沿前仍为上一已结算样本。
  oracle: 显式复位历史给出初始 0，两个预先安排的上升沿及其稳定输入给出沿后 1、0；候选采样规则为 inferred，独立于运行时 DUT 输出，生产依据仍见 IB-SC-INPUT-DOMAIN。
  completion: 核对两次数据变化和两个相邻上升沿的实际顺序、reset=0 与当沿输入，并对账每个数据变化后、沿前和沿后快照及比较；任一漏采、错相、未结算或额外输出变化均保留未完成。
- id: IB-SC-HOLD
  requirement: IB-HOLD
  status: active
  stimulus: 显式复位并释放后保持 reset=0。对 q=0 和 q=1，producer 先稳定驱动 auto_in_0=q 并由 clock 上升沿建立已知样本；随后在 clock 固定低相和固定高相分别把 auto_in_0
    改为 1-q 并结算，另让 1-q 保持跨过下降沿；每个受检窗口均无上升沿或复位断言。
  expected: 接收观察器在输入变化前后、固定低/高相以及下降沿前后均看到 auto_out_0=q；直通或下降沿误采会给出 1-q。
  oracle: 上一已结算上升沿安排的输入 q 给出应保持值；静止相位和下降沿保持规则为 inferred，独立于运行时 DUT 输出，生产依据见 IB-SC-INPUT-DOMAIN。
  completion: 两个极性分别核对建立样本的上升沿、固定低/高相的数据变化以及下降沿窗口；逐窗口对账 clock 相位、reset=0、输入前后值和输出比较，确认无遗漏上升沿或复位断言。
- id: IB-SC-RESET-ASSERT
  requirement: IB-RESET-ASSERT
  status: active
  stimulus: 显式复位并释放后，producer 保持 auto_in_0=1，经 clock 上升沿建立 auto_out_0=1 前态。时钟源分别固定在采样后的高相和下降沿后的低相；在每个静止窗口中，复位源单独令 reset 从
    0 升至 1，数据保持 1，且断言到观察点之间不产生时钟边沿。
  expected: 接收观察器在断言前看到 auto_out_0=1，在断言结算后且尚无任何时钟沿时看到 0；若等待上升沿才清零，断言后快照仍为 1。
  oracle: 先前高输入上升沿安排确定前态 1，单独安排的复位断言候选清零为 0；异步清零规则为 inferred，独立于运行时 DUT 输出，生产时序依据见 IB-SC-RESET-TIMING。
  completion: 低/高固定相位各确认高前态并比较断言前 1 与断言后 0，核对 auto_in_0=1、reset 独立上升及窗口内零个时钟边沿；后续时钟沿不能补齐断言窗口。
- id: IB-SC-RESET-PRIORITY
  requirement: IB-RESET-PRIORITY
  status: active
  stimulus: 复位源在时钟固定时显式断言 reset=1 并结算为零，随后保持 reset=1 跨过两个 clock 上升沿。producer 在第一沿前稳定驱动 auto_in_0=0，在两沿之间时钟固定时改为 1 并结算，使第二沿在高输入下发生。
  expected: 接收观察器在复位清零基点、数据变化结算后及两个上升沿前后均看到 auto_out_0=0；高输入若覆盖复位会在数据变化后或第二沿后暴露为 1。
  oracle: 预先安排并跨沿保持的 reset=1 给出持续清零候选，独立记录的 0/1 当沿输入用于区分优先级；持续复位规则为 inferred，生产复位保持纪律见 IB-SC-RESET-TIMING。
  completion: 比较清零基点、数据变化后以及两个上升沿各自的沿前/沿后快照；核对输入先 0 后 1、reset 断言早于两个沿且全窗持续为高。
- id: IB-SC-RESET-RELEASE
  requirement: IB-RESET-RELEASE
  status: active
  stimulus: 先显式释放并让 auto_in_0=1 经上升沿采样，再单独断言 reset=1 建立零前态。保持 auto_in_0=1；时钟源固定在低相或高相，复位源在该固定相位单独令 reset 从 1 降至 0。释放结算后保持驱动，并在下一时钟边沿前另取静止快照。
  expected: 接收观察器在释放前、释放结算后及下一沿前均看到 auto_out_0=0；释放即采样、恢复旧高值或组合直通会在释放后给出 1。
  oracle: 先前显式复位断言确定候选零前态，释放时保持零的规则为 inferred，独立于运行时 DUT 输出，生产释放约束见 IB-SC-RESET-TIMING。
  completion: 固定低相和高相各核对释放前、释放后、下一沿前三处快照及输出比较；确认窗口内无时钟边沿、auto_in_0 持续为 1 且 reset 仅下降一次。
- id: IB-SC-RESET-FIRST-SAMPLE
  requirement: IB-RESET-FIRST-SAMPLE
  status: active
  stimulus: 两条历史均由复位源显式断言 reset=1 清零，clock 保持低相，producer 在释放时稳定驱动 auto_in_0=0；随后复位源单独释放 reset=0。判别分支在首个 clock 上升沿前把 auto_in_0
    稳定改为 1，对照分支保持 0；时钟源在各输入稳定后产生首个上升沿。
  expected: 接收观察器在释放结算后、首沿输入稳定时及首沿前均看到 auto_out_0=0；该首沿结算后判别分支为 1、对照分支为 0。沿前变 1 暴露直通，判别分支沿后仍 0 暴露丢失首样本、继续清零或额外等待一沿。
  oracle: 显式复位历史确定沿前候选 0，预先安排的首沿输入确定沿后候选 1 或 0；恢复规则为 inferred，独立于运行时 DUT 输出，生产依据见 IB-SC-INPUT-DOMAIN 与 IB-SC-RESET-TIMING。
  completion: 两条历史分别核对释放、输入稳定、首沿前和首沿结算后的快照并逐项比较；确认释放到受测沿间无更早上升沿或复位再断言，后续活动沿不能结清首沿义务。
- id: IB-SC-INPUT-DOMAIN
  requirement: IB-OPEN-INPUT-DOMAIN
  status: deferred
  stimulus: 取得当前基线的 producer 接线、数据编码、允许变化历史和稳定窗口后，按真实写点选择 auto_in_0 的采样、保持与复位释放后首样本历史；当前二值叶级激励只用于候选实验。
  expected: 按独立生产数据合同确定合法采样时刻、保持义务和相应 auto_out_0；当前待确认。
  oracle: 缺少同基线独立 producer 接线、数据语义和时序条款；RTL 候选及历史参考不能作为独立 oracle。
  completion: 接口/设计负责人提供版本匹配的合同与接线，逐项确认前态、合法历史、采样和首样本前提，再在真实 DUT 上完成比较。
  reason: 缺当前基线 producer 接线、数据含义、编码、允许变化和稳定窗口；由接口/设计负责人承接。
- id: IB-SC-RESET-TIMING
  requirement: IB-OPEN-RESET-TIMING
  status: deferred
  stimulus: 取得同基线复位拓扑与约束后，由实际复位源选择合法的 reset 断言、持续、释放和首沿历史，并确认 reset 与 clock 上升精确同刻是否属于合法域。
  expected: 按独立复位合同确定清零时序、复位与活动沿的先后、持续优先、释放纪律及首样本有效点。
  oracle: 缺少同基线复位来源、极性映射、最小脉宽、恢复窗口和精确同刻规则；稳定分相数字实验不能确立生产时序合同。
  completion: 复位/父级负责人提供版本匹配的拓扑、时序条款和适用域，分配并落实叶级与父级检查；物理时序义务另取设计或时序证据。
  reason: 缺同基线复位拓扑、最小脉宽、恢复约束及精确同刻规则；由复位/父级负责人承接。
- id: IB-SC-STARTUP
  requirement: IB-OPEN-STARTUP
  status: deferred
  stimulus: 取得同基线上电启动序列和消费许可规则后，按实际顺序安排上电、首次显式复位、首个有效采样及父级首次读取，记录叶级四端口和真实首读。
  expected: 独立启动合同界定首个有效输出、电平语义及消费者最早允许读取时刻。
  oracle: 缺少同基线启动序列、输出有效点和消费者许可；RTL 条件初始化与仿真初值仅提供实现线索。
  completion: 复位与消费者负责人确认启动序列、有效点和首次许可，核对父级首读顺序及数据。
  reason: 缺同基线上电启动序列、首个有效输出和首次消费依据；由复位与消费者负责人承接。
- id: IB-SC-INTEGRATION
  requirement: IB-OPEN-INTEGRATION
  status: deferred
  stimulus: 取得同 commit、同 DefaultConfig 的父级实现后，逐实例选择合法 producer 到 consumer 的交接历史，追踪 clock、reset、auto_in_0、auto_out_0。
  expected: 按接收端独立合同确认位/字段映射、采样域、读点及叶级输出到真实消费的顺序和延迟。
  oracle: 缺少同基线父级接线、consumer 字段、时钟域和读点合同；历史实例只作定位。
  completion: 集成负责人逐实例核对端口映射、字段、时钟域和读点，并在需要时从父级观察面复验交接。
  reason: 缺同基线父级实例、consumer 合同和字段/读点映射；由集成负责人承接。
```
