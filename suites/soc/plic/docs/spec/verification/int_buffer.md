
# int_buffer 验证规格

## 对象与证据范围

验证对象为 `dut:plic/int_buffer`（`M-16ca140ffe10`），基线为 `public-292ba8ef6 / DefaultConfig`，XiangShan commit 为 `292ba8ef6aa8095595a480d08030cbfbd1947259`。叶级 top 为 `IntBuffer`，测试入口登记为 `ut_project/tests`。本合同覆盖设计规格的十条要求和十个检查点。盘点模式为 `derive`，已登记独立规格为零。以下六个 active 场景比较叶级候选行为，四个 deferred 场景保留生产依据缺口。 [设计规格](../design/int_buffer.md) · 输入盘点 (归档路径：`../../../results/input_inventory.json`) · [工程登记](../../../workspace.json)

## 端口事务、相位与判据

- 单元激励代驱局部时钟源的 `clock`、复位源的 `reset` 和数据 producer 的 `auto_in_0`。每个端口一位，数据按 0、1 两个电平安排。候选事务是复位为低时每个 `clock` 上升沿采样一位输入并在沿后可见，以及活动事件之间的电平保持。独立复位断言是单独的清零事件，持续复位跨活动沿时的候选输出为零。四个端口无 valid、ready 或应答。
- 叶级接收观察器在稳定区和事件结算后读取 `auto_out_0`，同一相位保存 `clock`、`reset`、`auto_in_0` 和 `auto_out_0` 的完整快照。沿前快照取自已稳定区，沿后快照在求值、非阻塞更新及输出连线传播结算后、下一次驱动前取得。分步驱动数据、时钟和复位，使所需事件顺序可核对。使用场景内事件序号和相位区分同值、相邻沿、数据变化前后及复位事件。实际父级消费者的采样点归交接场景。
- 候选 expected 由安排好的激励及事件历史给出。显式施加复位后期望 0，最近一次安排的有效采样给出保持值，当沿安排的稳定输入给出新样本。另行核对实际端口及沿序确实满足前提，再比较实际输出。预期与前态来源均为计划历史，禁止从实际输出或内部寄存器回填预期，也不能用启动读数建立已知前态。候选规则源于已验收设计规格对固定 RTL 的推断，语义仍是 `inferred`。独立数据、复位、启动和交接条款分别由下列 OPEN 承接。 叶级端口和运行路径 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L46-L80`) · [设计来源复核](../design/int_buffer.md#来源与规格复核)
- 每个比较绑定到本场景指定的事件或静止区间。前态、事件到达、相位及全部应比快照均须在本场景有限窗口内对账，缺少、重复、错相或未结算的快照不能抵销任何应比项。稳定相位的电平比较约束该观察窗口，模拟级瞬态和未采样区间的脉冲宽度仍需另外取证。

## 要求、检查点与判别样本

| 设计要求与检查点 | 场景 | 区分类别与判别依据 |
|---|---|---|
| `IB-SAMPLE` / `IB-C-SAMPLE` | `IB-SC-SAMPLE` | 相邻上升沿分别取得 1、0。输入先变、沿前仍旧可检出组合直通或在中间下降沿误采，沿后立即见新值可检出漏采或晚一沿。 |
| `IB-HOLD` / `IB-C-HOLD` | `IB-SC-HOLD` | 保持 0、1 两种前态。分别在高、低静止窗口施加相反输入，高相分支还把相反输入保持跨下降沿。若在数据变化后就跟随，定位静止区副作用；若到下降沿才变，定位错沿。 |
| `IB-RESET-ASSERT` / `IB-C-RESET-ASSERT` | `IB-SC-RESET-ASSERT` | 已知高前态、高输入、固定时钟。若等到时钟活动沿才复位，则断言结算后的指定比较仍读 1。 |
| `IB-RESET-PRIORITY` / `IB-C-RESET-PRIORITY` | `IB-SC-RESET-PRIORITY` | 已清零后保持复位为高，依次安排输入 0、1 的活动沿。高输入暴露屏蔽失效或组合扰动，低输入提供对照。 |
| `IB-RESET-RELEASE` / `IB-C-RESET-RELEASE` | `IB-SC-RESET-RELEASE` | 已清零后保持高输入，在无时钟边沿时释放。提前变成 1 可检出释放即采样、恢复旧高值或释放后直通。 |
| `IB-RESET-FIRST-SAMPLE` / `IB-C-RESET-FIRST-SAMPLE` | `IB-SC-RESET-FIRST-SAMPLE` | 两条历史都在输入 0 时释放，首沿分别稳定在 1 和 0。判别分支的沿前仍为 0、沿后为 1，区分释放后直通、丢首样本和多等一沿。输入 0 的对照可检出无条件拉高。 |
| `IB-OPEN-INPUT-DOMAIN` / `IB-C-INPUT-DOMAIN` | `IB-SC-INPUT-DOMAIN` | 核对生产允许的数据编码、稳定窗口及采样、保持和首样本历史。叶级二值输入仅覆盖候选比较。 |
| `IB-OPEN-RESET-TIMING` / `IB-C-RESET-TIMING` | `IB-SC-RESET-TIMING` | 生产复位源及断言、保持、释放时序待确认，含与上升沿精确同刻的断言或释放。 |
| `IB-OPEN-STARTUP` / `IB-C-STARTUP` | `IB-SC-STARTUP` | 启动初态、首个有效输出与首次允许消费之间的次序待确认。 |
| `IB-OPEN-INTEGRATION` / `IB-C-INTEGRATION` | `IB-SC-INTEGRATION` | 逐实例追溯父级 producer、复位源和接收者，核对实际字段、读点、时钟域与交接顺序。 |

## 行为矩阵和场景

结果域以叶级一位电平及可见相位划分，包括采样更新、旧值保持、独立清零、持续清零和首沿更新。针对两个电平、相反前态、静止与边沿及复位历史做定向组合。下降沿保持使用与旧值相反的数据，采样判别样本使用不同于前态的输入，复位优先和首沿恢复增加相反极性的对照。相邻换值让每次漏采都可见。定向交叉覆盖所列错误的判别窗口，任意长度历史和未分类的生产组合留待独立合同确定。

`planned` 表示已安排候选比较。生产语义未确认的格保留 `gap`。握手、背压、错误响应和确认等结果域为 `na`，本叶级无对应端口，也无相关结清义务。X/Z、亚稳态和模拟脉宽仍缺相应观察或适用合同。精确同刻事件的生产可达性和期望保留在复位时序缺口，当前不将它们判为非法或覆盖排除。

```yaml
kind: verification
dut: int_buffer
behavior_matrix:
  - scenario: IB-SC-SAMPLE
    outcome: "正常采样的 0 到 1 和 1 到 0 均在指定上升沿结算后可见"
    status: planned
  - scenario: IB-SC-HOLD
    outcome: "先前样本为 0 或 1，在时钟静止低相、高相及下降沿保持原值"
    status: planned
  - scenario: IB-SC-RESET-ASSERT
    outcome: "无时钟边沿的独立复位断言在稳定高输入下将前态 1 清成 0"
    status: planned
  - scenario: IB-SC-RESET-PRIORITY
    outcome: "已断言复位期间输入变化及输入为 0 或 1 的受测上升沿均保留 0"
    status: planned
  - scenario: IB-SC-RESET-RELEASE
    outcome: "固定时钟、高输入、已清零的释放窗口持续为 0"
    status: planned
  - scenario: IB-SC-RESET-FIRST-SAMPLE
    outcome: "独立释放后的首沿之前保持 0，首沿结算后按稳定输入输出 0 或 1"
    status: planned
  - scenario: IB-SC-INPUT-DOMAIN
    outcome: "生产合法输入历史下的采样、保持与首样本结果"
    status: gap
    reason: "缺当前基线 producer 接线、数据语义、编码和合法时序。由接口/设计负责人提交独立合同和写点证据，逐项确认并验证合法历史。"
  - scenario: IB-SC-RESET-TIMING
    outcome: "生产合法复位顺序下的清零、保持和恢复，含适用时的精确同刻事件"
    status: gap
    reason: "缺同基线拓扑、脉宽和恢复约束及断言或释放与活动沿精确重合的规则。由复位/父级负责人确认适用域、次序及分层验证义务。"
  - scenario: IB-SC-STARTUP
    outcome: "启动首个有效输出及首次获准消费"
    status: gap
    reason: "缺启动序列、输出有效点、消费许可条款和父级实际首读证据。由复位和消费者负责人核对允许时间与首读数据。"
  - scenario: IB-SC-INTEGRATION
    outcome: "同基线真实父实例从 producer 至消费者的交接"
    status: gap
    reason: "缺当前实例层次、接收端合同及字段、时钟域和读点映射。由集成负责人逐实例核对并补齐父级观察。"
scenarios:
  - id: IB-SC-SAMPLE
    requirement: IB-SAMPLE
    status: active
    stimulus: >-
      复位源显式断言并单独释放，建立 0 前态，之后保持 reset=0。时钟源安排相邻两个 clock 上升沿。
      producer 在首沿前的固定低相将 auto_in_0 从已稳定的 0 改为 1。第一个沿结算后，在时钟固定为高时将输入改为 0，
      保持跨过下降沿直至第二个上升沿结算。两个沿前均在数据已稳定时取快照。
    expected: >-
      接收观察器在两次数据变化结算后及对应上升沿前分别看到 auto_out_0=0、1，
      两个上升沿结算后分别看到 1、0。新数据在各自采样沿结算时可见。
    oracle: "显式复位计划给出初始 0，独立登记的两个沿与各自输入给出沿后 1、0。候选采样和保持规则为 inferred，生产依据见 IB-SC-INPUT-DOMAIN。"
    completion: >-
      比对实际数据变化和两个相邻上升沿的顺序，核对 reset=0 及当沿输入。
      每个采样沿对账各一份数据变化结算后、沿前及沿后快照与比较。任一漏采、错相或未结算保留未完成。
  - id: IB-SC-HOLD
    requirement: IB-HOLD
    status: active
    stimulus: >-
      显式复位并释放后保持 reset=0。对每个 q=0、1，由 producer 稳定驱动 auto_in_0=q
      并由上升沿建立已知样本。高相分支在该沿结算后固定 clock=1，将输入改为 1-q 并单独结算，
      再保持相反输入跨 clock 下降沿。低相分支重新建立同一已知样本，以输入 q 通过下降沿，
      在 clock=0 时将输入改为 1-q 并单独结算。受检窗口均无上升沿或复位断言。
    expected: >-
      接收观察器在高、低静止相位的数据变化前后，以及高相分支下降沿前后均读到 auto_out_0=q。
      直通会在静止输入变化时给出 1-q，下降沿采样会在下降结算后给出 1-q。
    oracle: "前一有效上升沿安排的输入 q 给出保留值。静止与下降沿保持为 inferred，生产依据见 IB-SC-INPUT-DOMAIN。"
    completion: >-
      每个极性核对建立样本所用的上升沿及其结算值，再逐一核对高、低静止区间及高相分支的下降沿。
      每个区间都对账实际时钟相位、复位为低、输入前后值及输出前后比较。
  - id: IB-SC-RESET-ASSERT
    requirement: IB-RESET-ASSERT
    status: active
    stimulus: >-
      明确复位并释放后让 producer 保持 auto_in_0=1，通过上升沿建立高前态。
      时钟源固定 clock，分别用采样后的高相、或随后下降沿已结算的低相建立静止窗口，
      复位源在窗口内单独令 reset 从 0 升到 1，数据保持为 1。
    expected: >-
      接收观察器在断言前看到 auto_out_0=1，在断言结算后且任何时钟沿到来前看到 0。
      等待上升沿才清零的行为会在断言后快照留下 1。
    oracle: "先前安排的高输入采样给出 1，单独安排的复位断言给出候选 0。异步清零规则为 inferred，生产依据见 IB-SC-RESET-TIMING。"
    completion: >-
      每个静止相位确认高样本且比较断言前的 1 与断言结算后的 0，
      核对输入始终为 1、复位独立上升且窗口内零个时钟边沿。随后的受测时钟沿不能补齐断言窗口。
  - id: IB-SC-RESET-PRIORITY
    requirement: IB-RESET-PRIORITY
    status: active
    stimulus: >-
      复位源在时钟固定时显式断言并结算，保持 reset=1 跨过两个受测 clock 上升沿。
      producer 为第一沿稳定驱动 0，在两沿之间的固定时钟区间将 auto_in_0 改为 1 并结算，
      使第二沿在高数据输入下发生。
    expected: >-
      接收观察器在复位结算基点、数据改变结算后及两个上升沿的前后均见 auto_out_0=0。
      高输入若覆盖复位，会在数据变化后或第二沿结算后暴露为 1。
    oracle: "预先安排且跨沿保持的复位给出候选 0，独立记录两种当沿输入以分辨优先级。持续清零规则为 inferred，生产依据见 IB-SC-RESET-TIMING。"
    completion: >-
      比较已清零基点、数据改变后及两个上升沿各自的沿前和结算后快照。
      核对受测输入先为 0 后为 1、断言独立发生且早于两沿，复位全窗持续为高。
  - id: IB-SC-RESET-RELEASE
    requirement: IB-RESET-RELEASE
    status: active
    stimulus: >-
      复位已显式释放，producer 稳定驱动 auto_in_0=1，经上升沿采入 1，再独立断言复位建立零前态。
      producer 保持高输入，时钟源固定 clock=0 或 clock=1，复位源在固定相位单独将 reset 从 1 降到 0。
      释放结算后保持驱动，在任何下一时钟边沿之前另取一个稳定快照。
    expected: >-
      接收观察器在释放前、释放结算后和后续同一静止区间均看到 auto_out_0=0。
      释放引发采入高数据、恢复旧高状态或直通时，释放后将观察到 1。
    oracle: "先前独立安排的复位断言决定候选零前态。释放时保持清零值的候选规则为 inferred，生产依据见 IB-SC-RESET-TIMING。"
    completion: >-
      对固定低相和高相各核对三个快照与输出比较，确认该窗口无任何时钟沿，
      输入一直为高且复位仅发生一次下降。最后一个快照早于下一时钟边沿。
  - id: IB-SC-RESET-FIRST-SAMPLE
    requirement: IB-RESET-FIRST-SAMPLE
    status: active
    stimulus: >-
      两条历史均由复位源显式断言清零，clock 保持低，producer 在释放时驱动 auto_in_0=0。
      复位源单独释放并结算，随后保持 reset=0。判别分支在首个上升沿前将输入改为 1 并稳定，
      对照分支在对应窗口保持 0。时钟源在各自输入稳定后产生首个上升沿。
    expected: >-
      接收观察器在释放结算后、首沿输入已稳定时及首沿前均看到 auto_out_0=0。
      该上升沿结算后判别分支见 1，对照分支见 0。沿前变 1 暴露直通，
      判别分支沿后仍为 0 暴露丢失首样本、继续清零或等待额外一沿。
    oracle: "显式复位确定沿前候选 0，预先安排的首沿输入确定沿后候选值。恢复规则为 inferred，生产依据见 IB-SC-INPUT-DOMAIN 与 IB-SC-RESET-TIMING。"
    completion: >-
      两条历史分别核对释放、输入稳定、首沿前和首沿结算后快照并逐一比较。
      确认自释放至受测沿无更早上升沿或复位再断言，且观察到正确的首沿输入。
      后续活动沿不能结清首沿义务。
  - id: IB-SC-INPUT-DOMAIN
    requirement: IB-OPEN-INPUT-DOMAIN
    status: deferred
    stimulus: "取得当前基线数据合同后按 producer 的真实写点、编码和稳定窗口选择 auto_in_0 历史，覆盖采样、保持及复位释放后的首样本。"
    expected: "按生产数据语义及稳定条件确定实际采样时刻、保持义务与相应输出，当前待确认。"
    oracle: "缺当前基线独立接口和数据条款。当前端口位宽及上下文草稿仅帮助定位接线和资料。"
    completion: "接口/设计负责人提交版本匹配的合同与接线，逐项确认前提、样本来源与历史可达性，再比较实际叶级采样及保持。"
    reason: "已知可驱动二值，真实 producer、业务编码、允许变化及稳定窗口仍未知。由接口/设计负责人承接生产合法域确认。"
  - id: IB-SC-RESET-TIMING
    requirement: IB-OPEN-RESET-TIMING
    status: deferred
    stimulus: "取得生产复位拓扑与约束后，由实际复位源选取合法断言、持续、释放和首沿历史，明确 reset 变化和 clock 上升精确同刻是否适用。"
    expected: "按独立复位合同确定清零时序、相对活动沿的先后、持续优先、释放纪律及首样本有效点。"
    oracle: "缺复位来源、极性映射、最小脉宽、恢复时序及同刻规则。已分相的数字实验只能给出对应稳定窗口的候选比较。"
    completion: "复位/父级负责人确认生产时序和允许事件，分配并落实可观察的叶级与父级检查。物理时序义务需取得相应设计或时序证据。"
    reason: "同刻调度结果不足以确立生产允许条件、事件次序或复位树和物理约束。由复位/父级负责人补证。"
  - id: IB-SC-STARTUP
    requirement: IB-OPEN-STARTUP
    status: deferred
    stimulus: "按待确认的启动规则安排上电、首次断言、首个有效采样和父级首次消费，记录对应的叶级端口和真实首读。"
    expected: "独立启动合同应界定首个有效输出、电平语义和允许父级消费的最早时刻。"
    oracle: "缺独立启动序列与消费者许可依据。RTL 条件初始化和仿真初值仅提供配置相关线索。"
    completion: "复位和消费者负责人确认启动序列及有效点，核对实际父级首读是否按许可发生及它看到的数据。"
    reason: "常规叶级场景从显式复位开始。上电、无显式复位的初态与首次消费仍需同基线合同及父级首读证据。"
  - id: IB-SC-INTEGRATION
    requirement: IB-OPEN-INTEGRATION
    status: deferred
    stimulus: "取得同 commit、同配置的父级实现后，选择逐实例合法的真实 producer 至消费者交接历史，追踪 clock、reset、auto_in_0、auto_out_0。"
    expected: "按接收端合同确认位和字段映射、采样域及叶级输出到真实消费的顺序与延迟。"
    oracle: "缺当前父级连接与独立接收端合同。历史实例记录可用于定位，同基线逐实例观察待补。"
    completion: "集成负责人逐实例追踪四端口、接收字段及消费者读点，按合同核对路由和采样时序，并在所需的父级观察面复验。"
    reason: "叶级只导出一位数据电平。父级所需字段、路由、跨域和消费义务需接收端合同及同基线接线支持。"
```

## 覆盖与接受

- 后续实现以稳定场景 ID 关联现有测试入口，按类别与结果域检查收集、到达、实际比较和完成义务。功能采样应取自已核对的实际事件、前态和输出比较，用场景标签追溯测试。新增类别时同步覆盖定义及一致性检查。漏比较或错相应由后续环境和检查器的负对照检出。阶段 4 只记录计划状态。
- 原生门槛为 line **99%**、branch **99%**、toggle **90%**。Toffee 功能覆盖的每个正权重 group、point、cross 默认目标为 **100%**，本合同未声明例外。必验场景和缺口审阅继续适用。逐项说明缺要求、缺用例、缺观察或有证据的配置不适用。 覆盖策略 (归档路径：`../../../../COVERAGE-POLICY.json`)
- 后续报告分别记录构建、冒烟、功能、覆盖及未验证范围，引用当前基线的构建身份、签名全量运行、实际种子、精确 nodeid、覆盖及必要波形窗口。保留真实 FAIL、ERROR、UNCERTAIN、XFAIL、XPASS、SKIP 和未执行项。可如实交付带有限结论和已归因失败的报告。
- 硬件接受要求真实构建与运行，全部必验场景合法到达并实际比较，关键预期具备独立依据，各完成义务结清，覆盖达到目标并完成缺口审阅。真实设计 FAIL、未解决的 ERROR、必验 UNCERTAIN、必验未执行或不可观察、仍 OPEN 的必需独立依据均阻塞相应接受。需补的独立资料由负责人提供版本化本地文件，经操作者纳入启动输入并重启后按适用范围复核。 [设计退出约定](../design/int_buffer.md#覆盖及退出约定)


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### IntBuffer — Verification spec

状态：草稿，尚未实现验证。

#### 范围与假设

TODO

#### 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|

#### 完成条件与缺口

TODO
#### 接入状态（2026-11-16）

`plic/int_buffer` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。

## Schema2 入库与复验

- 来源：Master `8801` / `task-000005` / `034be535d278491e906f4ea1873c7bc6`，签名全量 `results/20261210T050433Z-b4df0b18`。
- Master 项目语义：`INCOMPLETE`；功能覆盖 100.0% 仅适用于已登记计分范围。未确认要求和排除项保持原结论。
- [来源清单](../../../manifest/int_buffer-ucagent.json) 保存收据哈希、逐节点结果和迁移关系。测试入口为当前 suite 的 `ucv run --dut`，历史单项目入口仅用于说明原运行。
