
# request_arb 验证规格

## 范围、版本与判定层次

本规格承接 [request_arb 设计规格](../design/request_arb.md)，绑定香山公开主线 `public-9b0eeb0a5` 的 `l2/request_arb`、`DefaultConfig` 和当前唯一输入 `inputs/rtl/RequestArb.sv`（SHA-256 `7d08a8cf322512adedcb18a0e5f479ab995eea11231dd63e412a08dd59630c1d`）。托管工程为 `ut_project`，当前基线见 [baseline.json](../../../manifest/request_arb.json)。

本次输入模式为 `derive`；[input_inventory.json](../../../manifest/request_arb.json) 的 `documents` 为空，没有可逐物理行映射的原始设计合同，因此未创建 line map。设计规格中的六个 `P-*` 均为 inferred 候选，四个 `OPEN-*` 保持 open。`previous_project` 只用于复用稳定 ID、场景结构和硬件事务思路，不构成本轮规格、构建或运行证据。

本规格是当前基线的行为划分和未来运行计划，不填写尚未执行的 `pass`/`fail`。矩阵中的 `planned` 表示待绑定真实运行与比较；`gap` 表示当前缺独立资料或父级观察。即使后续叶级场景全部通过，也不能关闭这里的独立语义与跨层缺口。

| 预期来源 | 可执行的本地比较 | 适用域与限制 |
| --- | --- | --- |
| 驱动前分配的 UID、完整输入载荷、固定反馈及预定时钟沿历史 | 在真实握手沿核对接受身份，沿后核对 98 个字段、有效相和按资格选择的伴随输出 | 当前 DUT 公开端口和受控叶级历史；不能证明真实 producer 编码或协议合法性 |
| 设计规格中 `P-SINK` 至 `P-RESET` 的 inferred 规则与固定答案 | 对候选、阻塞、捕获、目录字段、提示、读索引、status 与复位边界做定向正反对照 | 只能 characterization；不得把 RTL 本身或 DUT 输出当作独立正确性证明 |
| 真实父级 producer/consumer、Directory、Hint/Buffer 与复位合同 | 按各层真实 valid/ready、响应、消费和逐 UID 终态对账 | 当前缺失；对应场景为 deferred，矩阵为 gap |

## 硬件事务与采样约定

- UID 由独立输入账在呈报前分配，绑定来源、呈报沿和完整载荷。`mshrId` 是 8 位载荷字段，`set`、`tag` 和 `off` 也不等于 UID；同地址或同 `mshrId` 的不同 UID 必须分开结清。
- Sink A/B/C 和 MSHR 输入侧的单元测试代驱只承担当前 RTL 的上游接口角色：它在 `io_sink{A,B,C}_{valid,bits}` 或 `io_mshrTask_{valid,bits}` 给出合法候选载荷，并仅在非复位上升沿 `valid && ready` 时记为接受。真实 producer 的编码、保持、撤回和公平性仍归 `OPEN-PARENT-01`。
- 当前 RTL 的 `ready`、目录请求、入口通知、两路 Hint、status `vec_0` 是沿前组合观察；`io_taskToPipe_s2`、Refill/Release 读、status `vec_1` 和跨沿状态是采样沿后的观察。单周期事件按对应沿配对，保持电平在持续等待窗逐沿核对，组合传播按沿前稳定输入与输出同相核对。
- `io_taskToPipe_s2`、两路 Hint、入口通知和两路 Buffer 读没有外部 `ready`。本层只能证明发出值和相位；父级是否接收、排队、返回数据或最终消费都由下游合同与轨迹另行证明。
- 在 inferred 测试约定下，未被接受且未被局部复位取消的输入保持同一 UID 与 98 字段，直到真实握手；合法接受或显式复位后允许换新 UID。`valid=0` 时字段不要求保持。直接施加非法提前撤回或改字段的记录只作设施负对照，不计为合法 DUT 激励。
- 高有效异步 `reset` 在采样沿之间断言并等待稳定；局部清除、MSHR 捕获优先级、开放计数和旧 UID 不重现可由本层观察，系统级隔离、目录初始化和外部在途取消仍为 open。

## 行为族与结果域

| 行为族 | 正常完成 | 等待与阻塞 | 重试/替换 | 复位/取消 | 跨层结果 |
| --- | --- | --- | --- | --- | --- |
| G-SINK / P-SINK | planned：单源、双源和三源握手及沿后载荷 | planned：共享门控、目录忙、旧暂存和双入口 | planned：逐路反馈失格后的合法递补 | 不单独归入本族 | gap：真实源合法域、反馈连接和最终退役 |
| G-MSHR / P-MSHR | planned：空槽捕获、普通推进与同沿换入 | planned：共享等待和旧项驻留 | planned：替换目录等待、释放后捕获及禁换入 | 复位清除见 G-RESET | gap：真实 MSHRCtl 分配、取消和消费 |
| G-STALL / P-STALL | planned：异 bank、例外、空拍与流水线捕获 | planned：bank 冷却、Hint 满和双阻塞 | 不适用；本层无重试状态机 | 空沿及复位清历史见本族/G-RESET | gap：MainPipe s3、DataStorage 和 Hint 实际满来源 |
| G-DIR / P-DIR | planned：普通查询、低三位 opcode 与入口通知 | planned：Sink ready 低、替换等待和共享禁止 | planned：retry wayMask 与替换 opcode `{1,2,4,5}` | 复位后的目录初始化归跨层 open | gap：响应、实际 way、CMO 消费与重发 |
| G-BUFFER / P-BUFFER | planned：Hint 事件、两路读与 status 两相 | planned：无读、空沿和 status 候选等待 | planned：Refill/Release 分类及独立索引 | 复位后的陈旧读清除见本族/G-RESET | gap：队列/缓冲分配、数据返回、消费与释放 |
| G-RESET / P-RESET | planned：本地状态清除、开放边界和新 UID | planned：第 1023/1024/1025 沿与 MSHR 提前准入 | 不适用 | planned：四类本地前态和重复复位 | gap：父级同步释放、目录初始化、外部在途终态 |

大空间不为字面笛卡尔积：优先级与阻塞、bank/Hint、目录请求类别、Buffer 读类别采用定向单属性否定和关键交叉；98 字段用全零、全一、互补和走位载荷检查宽度与传递，协议合法性另由父级合同确认。约束随机只作为已列场景的补充，不替代边界与错误对照。

## 场景与检查点追溯

| 行为族 | 检查点 → 场景 | 处置 |
| --- | --- | --- |
| G-SINK / P-SINK | CK-SINK → S-SINK-SELECT | active |
| G-SINK / P-SINK | CK-SINK-WAIT → S-SINK-WAIT | active |
| G-SINK / P-SINK | CK-FEEDBACK-UNUSED → S-FEEDBACK-UNUSED | active |
| G-SINK、G-MSHR / OPEN-PARENT-01 | CK-INPUT-STABLE → S-INPUT-STABLE | active，仅叶级保持设施与 inferred 约定 |
| G-MSHR / P-MSHR | CK-MSHR → S-MSHR-SLOT | active |
| G-MSHR / P-MSHR | CK-MSHR-REPL → S-MSHR-REPL | active |
| G-STALL / P-STALL | CK-STALL → S-STALL-BANK | active |
| G-STALL / P-STALL | CK-HINT-STALL → S-STALL-HINT | active |
| G-STALL / P-STALL | CK-PIPE-CAPTURE → S-PIPE-CAPTURE | active |
| G-STALL / P-STALL | CK-WAIT-SAMPLE → S-WAIT-SAMPLE | active |
| G-DIR / P-DIR | CK-DIR → S-DIR-ACCEPT | active |
| G-DIR / P-DIR | CK-DIR-FIELDS → S-DIR-FIELDS | active |
| G-DIR / P-DIR | CK-ENTRANCE → S-ENTRANCE | active |
| G-BUFFER / P-BUFFER | CK-BUFFER → S-BUFFER-READ | active |
| G-BUFFER / P-BUFFER | CK-HINT-EVENT → S-HINT-EVENT | active |
| G-BUFFER / P-BUFFER | CK-STATUS → S-STATUS | active |
| G-RESET / P-RESET | CK-RESET → S-RESET-CLEAR | active |
| G-RESET / P-RESET | CK-RESET-OPEN → S-RESET-OPEN | active |
| G-SINK、G-MSHR / OPEN-PARENT-01 | CK-PARENT-BOUNDARY → S-PARENT-BOUNDARY | deferred |
| G-DIR / OPEN-DIR-01 | CK-DIR-CONSUMER → S-DIR-CONSUMER | deferred |
| G-BUFFER / OPEN-BUF-01 | CK-HINT-CONSUMER → S-HINT-CONSUMER | deferred |
| G-BUFFER / OPEN-BUF-01 | CK-BUF-CONSUMER → S-BUF-CONSUMER | deferred |
| G-RESET / OPEN-RESET-01 | CK-RESET-CONSUMER → S-RESET-CONSUMER | deferred |

## 独立 oracle 与实现位置

当前不存在 `confirmed` 功能 oracle。`P-*` 的 oracle 是独立输入账、预先固定的沿/反馈历史、固定字段宽度算术和设计规格明确写出的 inferred 调度关系；它只能发现叶级不一致，不能证明协议或整机正确。对于未读反馈，配对实验固定同一外部历史与 UID 账，只比较另一受控历史得到的输出签名；已用反馈则必须出现可区分胜者作为正对照。

预期不得读取 DUT 私有状态、从真实接受者反推预期胜者，或把当前输出复制为 expected。代表性错误包括：反转 C/B/A 优先级、错误双接受或共享阻塞后递补；覆盖旧 MSHR 或允许同沿替换换入；忽略 bank/Hint 例外；目录有效与 ready 错相；retry 清错 bit；Buffer 错索引或遗漏双读；把 status `vec_0` 当提交；只在时钟沿而非异步复位清除旧状态。

实现预期应落在 `ut_project/model.py` 和场景预定的边计划，逐相比较与 UID 身份账由 `ut_project/checker.py` 完成，覆盖观察类别由 `ut_project/coverage.py` 的 `RequestArbCoverage` 记录，独立自检位于 `ut_project/tests/test_model.py`、`ut_project/tests/test_environment.py`；定向和随机入口分别位于 `ut_project/tests/test_request_arb_scenarios.py` 与 `ut_project/tests/test_request_arb_random.py`。本阶段只登记这些实现位置与计划，不声称它们已经在本基线运行通过。`coverage.py` 的 `verify_contract_mapping` 必须把下面全部场景和 `(scenario, outcome)` 对与已声明观察点/显式 gap 精确对账。

## 未分类项、退出与残余

当前没有把任何可达行为放入“其他”兜底。所有公开输入、输出类别均归入上述六族；真实 producer 编码、父级内部状态、Directory 响应、Hint/Buffer 消费和系统复位终态因不在当前 DUT 端口内，保持 gap/deferred，由对应父级负责人承接。

退出本阶段只表示验证规格中的矩阵、场景、oracle 和完成义务已对齐；不表示 DUT 已构建、场景已执行或硬件通过。后续必须在当前 RTL 的新受管构建和结果目录中执行全部 active 场景，并保持本规格中 `planned` 项在获得同轮真实 `run/nodeid` 与实际比较证据前不得写成 pass。OPEN-* 的关闭条件分别是：Slice/Sink/MSHRCtl/MainPipe 提供同基线 producer/consumer 与合法轨迹；Directory/MainPipe 提供初始化、替换/重试、CMO、响应和重发合同；Hint/Refill/Release Buffer/MainPipe 提供队列、分配、retry、数据返回、消费和释放合同；系统复位与 Directory 提供父级复位树、同步释放、隔离和外部在途终态。

```yaml
kind: verification
dut: request_arb
behavior_matrix:
- scenario: S-SINK-SELECT
  outcome: 空闲 ready 与有效分离
  status: planned
- scenario: S-SINK-SELECT
  outcome: 三种单源普通目录与提交
  status: planned
- scenario: S-SINK-SELECT
  outcome: 三组双源和三源竞争
  status: planned
- scenario: S-SINK-SELECT
  outcome: 逐路九项反馈失格及递补
  status: planned
- scenario: S-SINK-SELECT
  outcome: B 专属两项 TX 阻塞及反向非 B 对照
  status: planned
- scenario: S-SINK-SELECT
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-PARENT-01：缺同基线真实 Sink/MSHR/TX/Grant/MainPipe 生产与消费合同及带 UID 轨迹；Slice/Sink/MSHRCtl/MainPipe 负责人补齐合法编码、保持、反馈连接和最终退役后，按真实各层有效沿与逐 UID 义务关闭。"
- scenario: S-SINK-WAIT
  outcome: 共享阻塞胜者不得递补
  status: planned
- scenario: S-SINK-WAIT
  outcome: 目录忙等待
  status: planned
- scenario: S-SINK-WAIT
  outcome: 全部失格与无有效空选择
  status: planned
- scenario: S-SINK-WAIT
  outcome: 旧项优先及释放沿仍禁 Sink
  status: planned
- scenario: S-SINK-WAIT
  outcome: 无旧项时双入口接受和先后提交
  status: planned
- scenario: S-SINK-WAIT
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-PARENT-01：缺同基线真实 Sink/MSHR/TX/Grant/MainPipe 生产与消费合同及带 UID 轨迹；Slice/Sink/MSHRCtl/MainPipe 负责人补齐合法编码、保持、反馈连接和最终退役后，按真实各层有效沿与逐 UID 义务关闭。"
- scenario: S-FEEDBACK-UNUSED
  outcome: 两路未读 G 独立扰动
  status: planned
- scenario: S-FEEDBACK-UNUSED
  outcome: 16组×39字段逐字段及组合差分
  status: planned
- scenario: S-FEEDBACK-UNUSED
  outcome: 已用反馈正对照产生可区分胜者
  status: planned
- scenario: S-FEEDBACK-UNUSED
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-PARENT-01：缺同基线真实 Sink/MSHR/TX/Grant/MainPipe 生产与消费合同及带 UID 轨迹；Slice/Sink/MSHRCtl/MainPipe 负责人补齐合法编码、保持、反馈连接和最终退役后，按真实各层有效沿与逐 UID 义务关闭。"
- scenario: S-INPUT-STABLE
  outcome: 四源持续未接受保持
  status: planned
- scenario: S-INPUT-STABLE
  outcome: 无效字段变化及合法换 UID
  status: planned
- scenario: S-INPUT-STABLE
  outcome: 接受/复位结束持有
  status: planned
- scenario: S-INPUT-STABLE
  outcome: 设施提前撤回和改字段负对照
  status: planned
- scenario: S-INPUT-STABLE
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-PARENT-01：缺同基线真实 Sink/MSHR/TX/Grant/MainPipe 生产与消费合同及带 UID 轨迹；Slice/Sink/MSHRCtl/MainPipe 负责人补齐合法编码、保持、反馈连接和最终退役后，按真实各层有效沿与逐 UID 义务关闭。"
- scenario: S-MSHR-SLOT
  outcome: 空项目录忙准入而无旁路
  status: planned
- scenario: S-MSHR-SLOT
  outcome: 普通旧项共享等待保持
  status: planned
- scenario: S-MSHR-SLOT
  outcome: 四项入口独立拒绝而旧项推进
  status: planned
- scenario: S-MSHR-SLOT
  outcome: 普通旧新同沿换入
  status: planned
- scenario: S-MSHR-SLOT
  outcome: 无后继释放及重复ID不同UID
  status: planned
- scenario: S-MSHR-SLOT
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-PARENT-01：缺同基线真实 Sink/MSHR/TX/Grant/MainPipe 生产与消费合同及带 UID 轨迹；Slice/Sink/MSHRCtl/MainPipe 负责人补齐合法编码、保持、反馈连接和最终退役后，按真实各层有效沿与逐 UID 义务关闭。"
- scenario: S-MSHR-REPL
  outcome: 替换目录有效等待
  status: planned
- scenario: S-MSHR-REPL
  outcome: G 或共享许可阻止查询/提交
  status: planned
- scenario: S-MSHR-REPL
  outcome: 查询接受沿禁换入
  status: planned
- scenario: S-MSHR-REPL
  outcome: 释放后新项捕获及推进
  status: planned
- scenario: S-MSHR-REPL
  outcome: 非替换旧项对照
  status: planned
- scenario: S-MSHR-REPL
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-DIR-01：缺同基线 Directory/MainPipe 初始化、合法分配/替换/重试、CMO、响应与重发合同及轨迹；Directory/MainPipe 负责人补齐低三位 opcode 高位语义、实际 way 与重发终态后按真实响应和逐 UID 结清关闭。"
- scenario: S-STALL-BANK
  outcome: 偶 bank 同组
  status: planned
- scenario: S-STALL-BANK
  outcome: 奇 bank 同组
  status: planned
- scenario: S-STALL-BANK
  outcome: 跨 bank 相邻推进
  status: planned
- scenario: S-STALL-BANK
  outcome: 前 SinkA Hint 建史例外与非A对照
  status: planned
- scenario: S-STALL-BANK
  outcome: 当前候选 Hint 三属性例外及单属性否定
  status: planned
- scenario: S-STALL-BANK
  outcome: 空沿清历史
  status: planned
- scenario: S-STALL-BANK
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-PARENT-01：缺同基线真实 Sink/MSHR/TX/Grant/MainPipe 生产与消费合同及带 UID 轨迹；Slice/Sink/MSHRCtl/MainPipe 负责人补齐合法编码、保持、反馈连接和最终退役后，按真实各层有效沿与逐 UID 义务关闭。"
- scenario: S-STALL-HINT
  outcome: 主 opcode 四个提示类与公共通道否定
  status: planned
- scenario: S-STALL-HINT
  outcome: mergeA 两类与单因子否定
  status: planned
- scenario: S-STALL-HINT
  outcome: C 合格/失格/无效
  status: planned
- scenario: S-STALL-HINT
  outcome: 仅银行与仅满
  status: planned
- scenario: S-STALL-HINT
  outcome: 双阻塞持续满后恢复
  status: planned
- scenario: S-STALL-HINT
  outcome: 均开放正常提交
  status: planned
- scenario: S-STALL-HINT
  outcome: C 目录忙或未开放的外部观察
  status: planned
- scenario: S-STALL-HINT
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-BUF-01：缺同基线 Hint/Refill/Release Buffer/MainPipe 分配、队列占用、retry、读返回、消费与释放合同及轨迹；Hint/Buffer/MainPipe 负责人补齐实际容量、合法身份、数据与消费终态后按逐 UID 结清关闭。"
- scenario: S-STALL-HINT
  outcome: 目录忙或未开放时 C 满对内部共享许可的独立因果观察
  status: gap
  reason: "两种反馈下均无当拍 Sink 提交，叶级无公开 s2_ready；需要同基线合法父级历史或独立内部许可观察补区分，由 MainPipe/Hint 负责人承接。"
- scenario: S-PIPE-CAPTURE
  outcome: 四源有效载荷逐字段转发
  status: planned
- scenario: S-PIPE-CAPTURE
  outcome: 不同源/不同UID相邻沿与空拍
  status: planned
- scenario: S-PIPE-CAPTURE
  outcome: 候选但无提交
  status: planned
- scenario: S-PIPE-CAPTURE
  outcome: 字段宽度及属性定向压力
  status: planned
- scenario: S-PIPE-CAPTURE
  outcome: 错字段/错相位/陈旧有效设施对照
  status: planned
- scenario: S-PIPE-CAPTURE
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-PARENT-01：缺同基线真实 Sink/MSHR/TX/Grant/MainPipe 生产与消费合同及带 UID 轨迹；Slice/Sink/MSHRCtl/MainPipe 负责人补齐合法编码、保持、反馈连接和最终退役后，按真实各层有效沿与逐 UID 义务关闭。"
- scenario: S-WAIT-SAMPLE
  outcome: 共享等待候选有效
  status: planned
- scenario: S-WAIT-SAMPLE
  outcome: 目录忙 Sink 候选无效但有有效输入
  status: planned
- scenario: S-WAIT-SAMPLE
  outcome: 旧 MSHR 替换等待候选
  status: planned
- scenario: S-WAIT-SAMPLE
  outcome: 真空选择
  status: planned
- scenario: S-WAIT-SAMPLE
  outcome: 等待解除后提交
  status: planned
- scenario: S-WAIT-SAMPLE
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-PARENT-01：缺同基线真实 Sink/MSHR/TX/Grant/MainPipe 生产与消费合同及带 UID 轨迹；Slice/Sink/MSHRCtl/MainPipe 负责人补齐合法编码、保持、反馈连接和最终退役后，按真实各层有效沿与逐 UID 义务关闭。"
- scenario: S-DIR-ACCEPT
  outcome: 普通三源目录接受
  status: planned
- scenario: S-DIR-ACCEPT
  outcome: 普通 ready 低无有效
  status: planned
- scenario: S-DIR-ACCEPT
  outcome: 替换 opcode四值有效
  status: planned
- scenario: S-DIR-ACCEPT
  outcome: 替换条件逐项反例
  status: planned
- scenario: S-DIR-ACCEPT
  outcome: 替换 ready低有效等待
  status: planned
- scenario: S-DIR-ACCEPT
  outcome: MainPipe G及共享许可门控
  status: planned
- scenario: S-DIR-ACCEPT
  outcome: 非替换旧项独立推进
  status: planned
- scenario: S-DIR-ACCEPT
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-DIR-01：缺同基线 Directory/MainPipe 初始化、合法分配/替换/重试、CMO、响应与重发合同及轨迹；Directory/MainPipe 负责人补齐低三位 opcode 高位语义、实际 way 与重发终态后按真实响应和逐 UID 结清关闭。"
- scenario: S-DIR-FIELDS
  outcome: 默认全掩码与8个retry清位
  status: planned
- scenario: S-DIR-FIELDS
  outcome: 替换预取dsWen正反
  status: planned
- scenario: S-DIR-FIELDS
  outcome: 完整opcode与目录low3别名压力
  status: planned
- scenario: S-DIR-FIELDS
  outcome: 查询地址/身份/源字段
  status: planned
- scenario: S-DIR-FIELDS
  outcome: 实时A维护字段且选源非A
  status: planned
- scenario: S-DIR-FIELDS
  outcome: 查询等待时实时字段组合观察
  status: planned
- scenario: S-DIR-FIELDS
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-DIR-01：缺同基线 Directory/MainPipe 初始化、合法分配/替换/重试、CMO、响应与重发合同及轨迹；Directory/MainPipe 负责人补齐低三位 opcode 高位语义、实际 way 与重发终态后按真实响应和逐 UID 结清关闭。"
- scenario: S-ENTRANCE
  outcome: 旧metaWen通知及共享关闭
  status: planned
- scenario: S-ENTRANCE
  outcome: 替换等待中重复通知而不提交
  status: planned
- scenario: S-ENTRANCE
  outcome: B/C各自接受通知
  status: planned
- scenario: S-ENTRANCE
  outcome: A或未接受源无通知
  status: planned
- scenario: S-ENTRANCE
  outcome: 通知set的独立优先/无效字段资格
  status: planned
- scenario: S-ENTRANCE
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-DIR-01：缺同基线 Directory/MainPipe 初始化、合法分配/替换/重试、CMO、响应与重发合同及轨迹；Directory/MainPipe 负责人补齐低三位 opcode 高位语义、实际 way 与重发终态后按真实响应和逐 UID 结清关闭。"
- scenario: S-BUFFER-READ
  outcome: Refill CHI替换四opcode及逐属性否定
  status: planned
- scenario: S-BUFFER-READ
  outcome: Refill A向上四opcode含dsWen与通道否定
  status: planned
- scenario: S-BUFFER-READ
  outcome: Release MSHR向下探测
  status: planned
- scenario: S-BUFFER-READ
  outcome: Release A向上使用探测数据
  status: planned
- scenario: S-BUFFER-READ
  outcome: Release非MSHR命中带数据与通道否定
  status: planned
- scenario: S-BUFFER-READ
  outcome: 任务mshrTask位和物理源区分压力
  status: planned
- scenario: S-BUFFER-READ
  outcome: Release独立索引选择并含0/255
  status: planned
- scenario: S-BUFFER-READ
  outcome: 两路同时有效
  status: planned
- scenario: S-BUFFER-READ
  outcome: 有效任务无读
  status: planned
- scenario: S-BUFFER-READ
  outcome: 空沿/复位无陈旧读
  status: planned
- scenario: S-BUFFER-READ
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-BUF-01：缺同基线 Hint/Refill/Release Buffer/MainPipe 分配、队列占用、retry、读返回、消费与释放合同及轨迹；Hint/Buffer/MainPipe 负责人补齐实际容量、合法身份、数据与消费终态后按逐 UID 结清关闭。"
- scenario: S-HINT-EVENT
  outcome: C接受与未接受提示对照
  status: planned
- scenario: S-HINT-EVENT
  outcome: A/B无C提示
  status: planned
- scenario: S-HINT-EVENT
  outcome: 旧MSHR推进与保持
  status: planned
- scenario: S-HINT-EVENT
  outcome: 普通换入沿旧X提示/次沿Y
  status: planned
- scenario: S-HINT-EVENT
  outcome: 沿前事件与沿后组合采样分离
  status: planned
- scenario: S-HINT-EVENT
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-BUF-01：缺同基线 Hint/Refill/Release Buffer/MainPipe 分配、队列占用、retry、读返回、消费与释放合同及轨迹；Hint/Buffer/MainPipe 负责人补齐实际容量、合法身份、数据与消费终态后按逐 UID 结清关闭。"
- scenario: S-STATUS
  outcome: 四地址排列及独立A地址
  status: planned
- scenario: S-STATUS
  outcome: 无效时地址组合传播
  status: planned
- scenario: S-STATUS
  outcome: 旧暂存等待和换入地址
  status: planned
- scenario: S-STATUS
  outcome: 共享等待候选与提交差异
  status: planned
- scenario: S-STATUS
  outcome: 目录忙候选无效
  status: planned
- scenario: S-STATUS
  outcome: 普通/TX两相字段及空沿
  status: planned
- scenario: S-STATUS
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-PARENT-01：缺同基线真实 Sink/MSHR/TX/Grant/MainPipe 生产与消费合同及带 UID 轨迹；Slice/Sink/MSHRCtl/MainPipe 负责人补齐合法编码、保持、反馈连接和最终退役后，按真实各层有效沿与逐 UID 义务关闭。"
- scenario: S-RESET-CLEAR
  outcome: 空前态异步断言
  status: planned
- scenario: S-RESET-CLEAR
  outcome: 单暂存等待取消
  status: planned
- scenario: S-RESET-CLEAR
  outcome: 单流水线有效清除
  status: planned
- scenario: S-RESET-CLEAR
  outcome: 暂存与流水线并存
  status: planned
- scenario: S-RESET-CLEAR
  outcome: 复位内MSHR双高无捕获
  status: planned
- scenario: S-RESET-CLEAR
  outcome: 释放后新UID与旧UID隔离
  status: planned
- scenario: S-RESET-CLEAR
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-RESET-01：缺同基线父级复位树、同步释放、入口隔离、目录初始化及外部在途取消/重送/退役合同与轨迹；系统复位与 Directory 负责人补齐后按各父级沿和逐 UID 终态关闭。"
- scenario: S-RESET-OPEN
  outcome: 第1023沿后仍禁入
  status: planned
- scenario: S-RESET-OPEN
  outcome: 第1024沿前禁入/沿后ready
  status: planned
- scenario: S-RESET-OPEN
  outcome: 第1025沿最早Sink接受
  status: planned
- scenario: S-RESET-OPEN
  outcome: 释放后MSHR先行
  status: planned
- scenario: S-RESET-OPEN
  outcome: 再次复位重新计数
  status: planned
- scenario: S-RESET-OPEN
  outcome: 独立语义与生产可达性确认
  status: gap
  reason: "OPEN-RESET-01：缺同基线父级复位树、同步释放、入口隔离、目录初始化及外部在途取消/重送/退役合同与轨迹；系统复位与 Directory 负责人补齐后按各父级沿和逐 UID 终态关闭。"
- scenario: S-PARENT-BOUNDARY
  outcome: 真实生产者字段/合法域与反馈连接
  status: gap
  reason: "OPEN-PARENT-01：缺同基线真实 Sink/MSHR/TX/Grant/MainPipe 生产与消费合同及带 UID 轨迹；Slice/Sink/MSHRCtl/MainPipe 负责人补齐合法编码、保持、反馈连接和最终退役后，按真实各层有效沿与逐 UID 义务关闭。"
- scenario: S-PARENT-BOUNDARY
  outcome: 持有/撤回/公平与端到端时限
  status: gap
  reason: "OPEN-PARENT-01：缺同基线真实 Sink/MSHR/TX/Grant/MainPipe 生产与消费合同及带 UID 轨迹；Slice/Sink/MSHRCtl/MainPipe 负责人补齐合法编码、保持、反馈连接和最终退役后，按真实各层有效沿与逐 UID 义务关闭。"
- scenario: S-PARENT-BOUNDARY
  outcome: s3合格访问与DataStorage实际MCP2
  status: gap
  reason: "OPEN-PARENT-01：缺同基线真实 Sink/MSHR/TX/Grant/MainPipe 生产与消费合同及带 UID 轨迹；Slice/Sink/MSHRCtl/MainPipe 负责人补齐合法编码、保持、反馈连接和最终退役后，按真实各层有效沿与逐 UID 义务关闭。"
- scenario: S-PARENT-BOUNDARY
  outcome: 合法响应及逐UID退役
  status: gap
  reason: "OPEN-PARENT-01：缺同基线真实 Sink/MSHR/TX/Grant/MainPipe 生产与消费合同及带 UID 轨迹；Slice/Sink/MSHRCtl/MainPipe 负责人补齐合法编码、保持、反馈连接和最终退役后，按真实各层有效沿与逐 UID 义务关闭。"
- scenario: S-DIR-CONSUMER
  outcome: 目录初始化和等待稳定规则
  status: gap
  reason: "OPEN-DIR-01：缺同基线 Directory/MainPipe 初始化、合法分配/替换/重试、CMO、响应与重发合同及轨迹；Directory/MainPipe 负责人补齐低三位 opcode 高位语义、实际 way 与重发终态后按真实响应和逐 UID 结清关闭。"
- scenario: S-DIR-CONSUMER
  outcome: 合法opcode高位充分性及CMO消费
  status: gap
  reason: "OPEN-DIR-01：缺同基线 Directory/MainPipe 初始化、合法分配/替换/重试、CMO、响应与重发合同及轨迹；Directory/MainPipe 负责人补齐低三位 opcode 高位语义、实际 way 与重发终态后按真实响应和逐 UID 结清关闭。"
- scenario: S-DIR-CONSUMER
  outcome: 合法分配/替换/重试掩码及实际way
  status: gap
  reason: "OPEN-DIR-01：缺同基线 Directory/MainPipe 初始化、合法分配/替换/重试、CMO、响应与重发合同及轨迹；Directory/MainPipe 负责人补齐低三位 opcode 高位语义、实际 way 与重发终态后按真实响应和逐 UID 结清关闭。"
- scenario: S-DIR-CONSUMER
  outcome: 返回响应与原请求重发/退役
  status: gap
  reason: "OPEN-DIR-01：缺同基线 Directory/MainPipe 初始化、合法分配/替换/重试、CMO、响应与重发合同及轨迹；Directory/MainPipe 负责人补齐低三位 opcode 高位语义、实际 way 与重发终态后按真实响应和逐 UID 结清关闭。"
- scenario: S-HINT-CONSUMER
  outcome: 真实s1暂存0/1/2与主队列占用交叉
  status: gap
  reason: "OPEN-BUF-01：缺同基线 Hint/Refill/Release Buffer/MainPipe 分配、队列占用、retry、读返回、消费与释放合同及轨迹；Hint/Buffer/MainPipe 负责人补齐实际容量、合法身份、数据与消费终态后按逐 UID 结清关闭。"
- scenario: S-HINT-CONSUMER
  outcome: 合法MSHR/mergeA/C/S3提示源
  status: gap
  reason: "OPEN-BUF-01：缺同基线 Hint/Refill/Release Buffer/MainPipe 分配、队列占用、retry、读返回、消费与释放合同及轨迹；Hint/Buffer/MainPipe 负责人补齐实际容量、合法身份、数据与消费终态后按逐 UID 结清关闭。"
- scenario: S-HINT-CONSUMER
  outcome: 有效retry正确身份弹出不呈递
  status: gap
  reason: "OPEN-BUF-01：缺同基线 Hint/Refill/Release Buffer/MainPipe 分配、队列占用、retry、读返回、消费与释放合同及轨迹；Hint/Buffer/MainPipe 负责人补齐实际容量、合法身份、数据与消费终态后按逐 UID 结清关闭。"
- scenario: S-HINT-CONSUMER
  outcome: 无retry正常呈递
  status: gap
  reason: "OPEN-BUF-01：缺同基线 Hint/Refill/Release Buffer/MainPipe 分配、队列占用、retry、读返回、消费与释放合同及轨迹；Hint/Buffer/MainPipe 负责人补齐实际容量、合法身份、数据与消费终态后按逐 UID 结清关闭。"
- scenario: S-HINT-CONSUMER
  outcome: 无效s2的retry不单独弹出
  status: gap
  reason: "OPEN-BUF-01：缺同基线 Hint/Refill/Release Buffer/MainPipe 分配、队列占用、retry、读返回、消费与释放合同及轨迹；Hint/Buffer/MainPipe 负责人补齐实际容量、合法身份、数据与消费终态后按逐 UID 结清关闭。"
- scenario: S-HINT-CONSUMER
  outcome: 真实仲裁与最终消费/取消
  status: gap
  reason: "OPEN-BUF-01：缺同基线 Hint/Refill/Release Buffer/MainPipe 分配、队列占用、retry、读返回、消费与释放合同及轨迹；Hint/Buffer/MainPipe 负责人补齐实际容量、合法身份、数据与消费终态后按逐 UID 结清关闭。"
- scenario: S-BUF-CONSUMER
  outcome: 合法ID域与资源分配
  status: gap
  reason: "OPEN-BUF-01：缺同基线 Hint/Refill/Release Buffer/MainPipe 分配、队列占用、retry、读返回、消费与释放合同及轨迹；Hint/Buffer/MainPipe 负责人补齐实际容量、合法身份、数据与消费终态后按逐 UID 结清关闭。"
- scenario: S-BUF-CONSUMER
  outcome: Refill/Release实际读及双读数据
  status: gap
  reason: "OPEN-BUF-01：缺同基线 Hint/Refill/Release Buffer/MainPipe 分配、队列占用、retry、读返回、消费与释放合同及轨迹；Hint/Buffer/MainPipe 负责人补齐实际容量、合法身份、数据与消费终态后按逐 UID 结清关闭。"
- scenario: S-BUF-CONSUMER
  outcome: 实际数据消费、释放与错索引/无响应
  status: gap
  reason: "OPEN-BUF-01：缺同基线 Hint/Refill/Release Buffer/MainPipe 分配、队列占用、retry、读返回、消费与释放合同及轨迹；Hint/Buffer/MainPipe 负责人补齐实际容量、合法身份、数据与消费终态后按逐 UID 结清关闭。"
- scenario: S-RESET-CONSUMER
  outcome: 父级复位同步与入口隔离
  status: gap
  reason: "OPEN-RESET-01：缺同基线父级复位树、同步释放、入口隔离、目录初始化及外部在途取消/重送/退役合同与轨迹；系统复位与 Directory 负责人补齐后按各父级沿和逐 UID 终态关闭。"
- scenario: S-RESET-CONSUMER
  outcome: 目录初始化前后合法接受
  status: gap
  reason: "OPEN-RESET-01：缺同基线父级复位树、同步释放、入口隔离、目录初始化及外部在途取消/重送/退役合同与轨迹；系统复位与 Directory 负责人补齐后按各父级沿和逐 UID 终态关闭。"
- scenario: S-RESET-CONSUMER
  outcome: 旧外部UID取消/重送/完成
  status: gap
  reason: "OPEN-RESET-01：缺同基线父级复位树、同步释放、入口隔离、目录初始化及外部在途取消/重送/退役合同与轨迹；系统复位与 Directory 负责人补齐后按各父级沿和逐 UID 终态关闭。"
- scenario: S-RESET-CONSUMER
  outcome: 新旧响应与资源终态
  status: gap
  reason: "OPEN-RESET-01：缺同基线父级复位树、同步释放、入口隔离、目录初始化及外部在途取消/重送/退役合同与轨迹；系统复位与 Directory 负责人补齐后按各父级沿和逐 UID 终态关闭。"
scenarios:
- id: S-SINK-SELECT
  requirement: P-SINK
  stimulus: >-
    reset 释放并经过 Sink 开放边界且 MSHR 暂存为空；代驱在 io_sinkA/B/C_valid/bits 分别呈报不同 UID、set、tag、sourceId 的完整载荷。依次构造空输入、单源 A/B/C、双源 AB/AC/BC 和三源 ABC，并用不满足 A 向上主分支的当前值单变量切换每个 Sink 的逐源阻塞、B 的 TXDAT/TXRSP 阻塞和共享许可；未接受载荷保持到握手。
  expected: >-
    ready 可在 valid=0 时有效，但只有非复位上升沿 valid&&ready 才记接受；C/B/A 中只有逐源合格者参与，最高优先合格者胜出，高优先源失格时允许低优先源递补。每沿至多一个 Sink 接受，胜者与同沿目录接受及沿后 io_taskToPipe_s2 的 98 字段一致；失格源不得接受。status_vec_0 只表示候选资格，不能代替握手。
  oracle: >-
    独立输入账给出 UID、来源和完整 98 字段，预定反馈与沿历史固定每个单变量对照；按设计规格 P-SINK 的 inferred C>B>A 与阻塞关系给出胜者，不读取 DUT 私有状态。真实协议编码和源合法性仍属 OPEN-PARENT-01。
  completion: >-
    沿前同时观察三源与 MSHR 握手、逐源/共享反馈、目录握手、status vec_0 和提示；沿后核对 s2 valid、UID 与全部 98 字段。解除许可后每个已呈报 UID 只能结清一次，所有接受与提交一一对应；尾部两空沿无额外接受或提交。错误优先级、共享递补或双接受必须由相同前后快照产生不同结果。
  status: active
- id: S-SINK-WAIT
  requirement: P-SINK
  stimulus: >-
    Sink 开放后令高优先 C 与低优先 B/A 同时呈报；分别施加共享反馈、逐路全部阻塞、目录 io_dirRead_s1_ready=0、无有效源，以及通过 io_mshrTask 握手建立旧暂存项的占用前态。再在暂存为空的沿同时呈报 Sink 与不同 UID 的新 MSHR Y，并覆盖旧项释放沿。
  expected: >-
    共享门控命中高优先 C 时不得向异 bank 的 B/A 递补；目录忙时 Sink 无有效候选；全部失格或全无效时不接受。旧 MSHR 有效期间及旧项推进/释放沿均压住 Sink ready。暂存为空时 Sink 与 MSHR 可同沿各自接受，但本沿只提交 Sink，Y 最早在下一允许沿推进。
  oracle: >-
    独立输入账固定 C/B/A/Y 的 UID、载荷和旧项历史；由预定反馈、目录 ready 与已接受旧项派发等待或接受义务。该叶级关系来自设计规格 P-SINK/P-MSHR 的 inferred 条件，不能证明真实父级为何阻塞或退役。
  completion: >-
    等待窗逐沿同时保存源/目录握手、status vec_0 和沿后 s2；持续等待至少 2 至 3 沿且不得接受被阻源。恢复许可后按各已接受 UID 唯一提交，旧项释放和双入口顺序与输入账一致；所有呈报排空后留两空沿确认无额外有效。
  status: active
- id: S-FEEDBACK-UNUSED
  requirement: P-SINK
  stimulus: >-
    用完全相同的复位、空闲、三源竞争和已入口接受旧项历史重放；成对实验分别独立翻转两个未读 blockG 输入以及 io_msInfo_0..15 的 39 个字段（逐字段和全字段互补），保持驱动 UID、有效载荷、采样沿和其他反馈一致。另设只翻转一个实际使用反馈的合法对照。
  expected: >-
    当前叶级闭包内，未读反馈的任一已知位型不得改变源 ready、目录、入口通知、s2、提示、Buffer 读或 status 的合法有效输出；实际使用反馈对照必须能改变胜者或接受。该性质只是当前 RTL 外部可观察 characterization，不证明父级不需要这些声明，也不能把无事件空窗当作通过。
  oracle: >-
    配对实验的预期是同一独立输入历史下的输出签名相等，另一组使用已接反馈历史下签名可区分；不读取 DUT 内部状态，不把任一运行读数作为功能正确性 golden。OBS-08 的无读者事实只用于限定当前叶级观察域。
  completion: >-
    每个配对沿前/沿后保存完整可比快照和事件账，至少一个配对含非空接受/推进与全字段比较；未读输入共 2+16×39=626 个字段逐一核对，实际反馈正对照必须出现可区分输出。每个有效对照排空唯一 UID 并留两空沿。
  status: active
- id: S-INPUT-STABLE
  requirement: OPEN-PARENT-01
  stimulus: >-
    受控 Sink A/B/C 与 MSHR 角色在各 valid/bits 端口连续呈报相异 UID；关闭目录、逐源反馈或共享许可 3 个沿使其未接受，随后在首个合法许可沿完成握手；另在无效窗口改变 bits，在真实接受后或显式局部 reset 后换新 UID。设施负对照向同一检查路径注入提前撤回或未握手改字段的记录。
  expected: >-
    依据当前 inferred 测试约定，未接受且未局部复位取消的同 UID 必须保持 valid 和 98 字段，接受或复位后才允许换新 UID，valid=0 时字段不受约束。合法保持历史应被设施接受，提前撤回或改字段必须报设施错误；这项局部保持检查不确认真实 producer 合同。
  oracle: >-
    独立驱动账保存原始呈报 UID/载荷和预定接受沿；合法与错误记录由设施规则分别判定，不读取 DUT 输出反推输入身份。真实 producer 的编码、撤回、公平性和 task 保持仍待同基线合同。
  completion: >-
    设施自检必须有一个合法保持通过和一个单错误负对照失败，且负对照不计作 DUT 功能 FAIL；真实场景确认等待期间无假提交、许可后旧 UID 仅完成一次、复位后旧 UID 不重现。系统级 producer 合法性仅在 S-PARENT-BOUNDARY 取得独立资料后关闭。
  status: active
- id: S-MSHR-SLOT
  requirement: P-MSHR
  stimulus: >-
    从空槽通过 io_mshrTask 握手接受 X 并保持旧项；分别令 MSHR 被共享门控、目录忙或 MainPipe G 等待，切换四项入口许可，随后在普通旧项推进的同一沿呈报不同 UID 的 Y，并设置无后继释放以及相同 mshrId、不同 UID 的对照。替换类任务单独由 S-MSHR-REPL 承接。
  expected: >-
    空槽 accept 只发生在真实握手沿，目录忙不绕过入口；普通旧项等待时不接受新项，推进沿先报告旧 X 的提示并提交 X，同时可在入口许可时接受 Y；释放沿即使无后继也压住 Sink。新旧项 UID 必须独立，不得因 mshrId 相同而覆盖或复用完成。
  oracle: >-
    独立输入账固定 X/Y 的 UID、完整载荷与预定沿；旧槽只有真实先行握手才存在，普通项不依赖替换目录接受。期望来自设计规格 P-MSHR 的 inferred 槽位义务，不读取内部槽。
  completion: >-
    等待窗至少 3 沿确认 X 不被覆盖或提前提交；普通推进沿比较 X 提示、s2 X 和新槽 Y 的后续一次提交；无后继释放与重复 ID 各按独立 UID 对账，最终排空并留两空沿。
  status: active
- id: S-MSHR-REPL
  requirement: P-MSHR
  stimulus: >-
    通过真实 MSHR 入口接受 channel bit0=1、replTask=1、opcode 为 1/2/4/5 的替换 X；在替换等待时切换 io_dirRead_s1_ready 与 MainPipe blockG，并持续呈报新 MSHR Y 以尝试同沿换入；条件释放后推进 X，再在下一允许沿接受并推进非替换 Z。另设非替换旧项在目录忙/G 高下独立推进的对照。
  expected: >-
    替换候选在目录未 ready 或 blockG 时可保持，但作为旧项存在的整个周期 io_mshrTask_ready 均为零；目录接受并解除 blockG 时可提交 X，成功替换沿也不得同沿接受 Y。X 释放后的下一独立沿才可接受 Y，非替换旧项不依赖替换目录接受。
  oracle: >-
    独立输入账固定 X、Y、Z 的 UID/载荷和替换类别；资格与等待关系为设计规格 P-MSHR/P-DIR 的 inferred 规则，目录实际响应、重试与 way 语义仍属 OPEN-DIR-01。
  completion: >-
    每次替换目录等待至少 2 沿，核目录 valid/ready、MSHR ready、旧槽输出和沿后 s2；成功沿比较同一 X，随后确认 Y 不在该沿接受，而在下一个允许沿接受并推进。非替换对照按自身许可唯一提交，所有 UID 对账后留两空沿。
  status: active
- id: S-STALL-BANK
  requirement: P-STALL
  stimulus: >-
    通过真实 Sink 或旧 MSHR 握手建立紧邻前一次推进历史。固定其他许可，令后继任务使用 set 0/1022、1/1023（同 bank 不同地址）及 0/1、1022/1023（跨 bank）；前项分别覆盖 Sink A opcode=5、Sink B/C opcode=5 和其它普通任务，当前候选覆盖 mshrTask=0、channel bit0=1、opcode=5 及其单属性否定，并插入空沿。
  expected: >-
    非 SinkA-op5 的上一沿推进只冷却同 set[0] 的后继，异 bank 可在首个许可沿推进；Sink A opcode=5 不建立该历史。当前候选同时满足非 MSHR、channel bit0=1 和 opcode=5 时不因 bank 被阻，任一属性否定仍按普通 bank 规则。空沿或复位使下一沿历史无效；status vec_0 不是提交。
  oracle: >-
    独立输入账给出前/当前 UID、set[0] 与 opcode/属性，预定相邻沿给出候选期望；不读取 prev 寄存器。该 bank/inferred 例外只刻画叶级关系，MainPipe s3 与实际 DataStorage bank 访问仍属 OPEN-PARENT-01。
  completion: >-
    在前沿后稳定窗和候选沿前同时采源、目录、status 与提示；沿后核对 s2 UID/全字段和两路读。跨 bank、前例外与当前例外在首个许可沿完成，同 bank 经一个不推进沿后可完成；每笔仅一次，尾部两空沿，且以单属性否定证明不是宽泛豁免。
  status: active
- id: S-STALL-HINT
  requirement: P-STALL
  stimulus: >-
    先真实接受旧 MSHR X，再令其满足通道 bit0=1，并分别取设计规格列出的主 opcode {1,4,5,8}，以及 mergeA=1 且 aMergeTask.opcode 为 4/5 的分支；逐项翻转 channel、mergeA、主 opcode 和合并 opcode。无旧项时构造 C valid 且逐路合格、C 因逐路反馈失格而 B 合格、C 无效三种输入；另设 hint_s1QueueFull 与相邻同 bank 历史独立、交叉和均开放，并覆盖目录忙/Sink 未开放时的 C。
  expected: >-
    旧 MSHR 候选仅在 channel bit0=1 且主 opcode 命中 {1,4,5,8}，或 mergeA 且 aMergeTask.opcode 命中 {4,5} 时受 hint_s1QueueFull 门控；无旧项时只有 C 有效且逐路合格受该满门控。C 被共享门控时不得改选 B，C 逐路失格时低源可递补。满与同 bank 可同时阻塞，bank 历史消退后若满保持仍等待；解除后旧 UID 唯一提交。目录忙或未开放时只观察无提交，不能单独分离内部满门控。
  oracle: >-
    独立输入账固定旧 X、合并字段、C/B/A UID 和预定相邻沿；hint_s1QueueFull 由消费者角色按独立反馈输入，不读取真实 Hint 队列。关系来自设计规格 P-STALL 的 inferred 精确析取，真实满来源与消费由 OPEN-BUF-01 承接。
  completion: >-
    沿前采 hint_s1QueueFull、四源/目录、status 和两路提示，沿后核 s2 与读有效；每种提示类、否定因子和 C 对照都要有可区分提交/禁止结果。满等待至少 3 沿，双阻塞按顺序解除；所有许可恢复后原 UID 仅提交一次，排空后两空沿。目录忙/未开放分支保持无提交观察，不记父级通过。
  status: active
- id: S-PIPE-CAPTURE
  requirement: P-STALL
  stimulus: >-
    通过四个输入端口的真实 valid/ready 握手建立相异 UID 与完整 98 字段载荷（tag 30、set 10、off 6、ID/索引 8、属性和控制位均覆盖），跨 bank 交替 A/B/C/MSHR、连续推进、候选等待和空拍；字段使用全零、全一与互补走位。设施负对照注入错字段、错相位和陈旧有效记录。
  expected: >-
    每个非复位上升沿后只有 s1_fire 对应 UID 的 io_taskToPipe_s2_valid 为高，98 字段逐项等于该 UID 的原始输入载荷；无推进沿 valid 清零且两路 Buffer 读不得产生新有效。无效载荷即使保留也不构成新事件。设施负对照必须在同一比较器失败，不计作 DUT 失败。
  oracle: >-
    独立输入账按呈报身份保存原始 Task 字段和预定接受/推进沿；期望由输入 UID 与固定沿计划产生，禁止从 DUT s2 回抄。字段宽度来自公开端口，调度相位仅为设计规格 inferred characterization。
  completion: >-
    每个非复位沿后稳定窗核对 valid 与全部 98 字段，沿前记录源/目录/提示，沿后核对 Buffer 读和 status vec_1；每个已接受 UID 恰好完成一次。所有任务排空后留两空沿确认无陈旧有效；设施错误对照单独报告。
  status: active
- id: S-WAIT-SAMPLE
  requirement: P-STALL
  stimulus: >-
    Sink 开放且暂存为空，分别构造：候选被共享阻塞、候选合格但目录 ready=0、旧 MSHR 已接受且替换目录等待，以及三源全失格/全无效的空选择。稳定等待窗覆盖无入口握手的沿，再在首个解除许可的合法沿同步恢复输入。
  expected: >-
    共享或坐标阻塞但 Sink 本身具备候选资格时，沿前 status vec_0/候选提示可为有效而无提交；目录忙时普通 Sink 候选无效但仍可与真空选择通过输入历史区分；旧 MSHR 替换等待时其候选信息仍可观察。任何等待窗都不得产生 s2 或 Buffer 读；恢复后只提交一次原 UID。
  oracle: >-
    独立输入账给出有效源、UID 和预定阻塞/许可沿；候选与提交期望来自设计规格 P-STALL/P-SINK 的 inferred 相位关系，不读取内部 s2_ready。真实父级持有/撤回仍属 OPEN-PARENT-01。
  completion: >-
    每类等待连续观察 2 至 3 个非复位沿，包括无握手时的沿前快照与沿后 s2/读；持续阻塞过程中不得出现期待之外的提交。恢复许可后比较原 UID 的唯一提交并排空，空选择至少观察两沿。
  status: active
- id: S-DIR-ACCEPT
  requirement: P-DIR
  stimulus: >-
    普通路径由 Sink A/B/C 在目录 ready=1/0 下呈报；替换路径先通过真实 MSHR 入口接受 channel bit0=1、replTask=1、opcode 为 1/2/4/5 的旧项，再分别否定 opcode、channel、replTask 和旧项状态，并单变量切换目录 ready、MainPipe blockG 与共享许可。另设普通旧项在目录忙/G 高下的独立推进对照。
  expected: >-
    普通 Sink 的 io_dirRead_s1_valid 只在 ready=1 时与真实 Sink 接受同沿出现，ready=0 时不得先呈有效。替换旧项在目录未 ready 时仍可呈 valid 并等待，但只有 io_dirRead_s1_valid&&ready 且未被 MainPipe blockG 阻断时才推进；非替换旧项不依赖替换目录接受。失格源或共享禁止不得产生查询或提交。
  oracle: >-
    独立输入账固定每个请求 UID、完整字段和预定控制沿；请求类别与门控为设计规格 P-DIR 的 inferred 关系，本地目录握手不等于响应、实际 way 或重发完成，后者归 OPEN-DIR-01。
  completion: >-
    每条 query 沿前比较 valid、ready、状态/身份字段与入口通知，沿后比较 s2 UID；普通 ready=0 不得出现 query，替换等待至少 2 沿且恢复后同 UID 提交一次；非替换对照无需查询。全部请求结清后留两空沿。
  status: active
- id: S-DIR-FIELDS
  requirement: P-DIR
  stimulus: >-
    通过真实 Sink/旧 MSHR 接受建立不同 tag、set、channel、reqSource、mshrId 与完整 4 位 opcode 的任务；旧 MSHR 分别设 mshrRetry=0/1 和 way=0..7。替换 opcode=2 与 dsWen=0/1 单变量切换，另加非 2 与非替换控制；构造低三位相同、最高位不同的 opcode。A 无效或 B/C/旧 MSHR 胜出时，单切实时 A 的 cmoAll/way，并在替换等待中改变。
  expected: >-
    实际目录查询按独立输入比较 tag、set、channel、reqSource、mshrId、prefetch、refill 等全部公开字段；默认 wayMask=0xFF，retry 清除该 way 的唯一位。目录 replacerInfo_opcode 为该任务 opcode 的低三位，s2 仍保留完整四位。实时 A 的 cmoAll/way 可与当前胜者无关地传播；这是待确认风险候选，不据此确认 Directory/CMO 消费正确。
  oracle: >-
    原始输入载荷给出字段值，固定 8 位算术独立计算 0xFF 与 (0xFF & ~(1<<way))，独立 A 向量控制维护字段；不读取 RTL 分支。低三位 opcode 是否充分、实时 A 字段是否合法归 OPEN-DIR-01。
  completion: >-
    等价 11 个目录字段只在真实目录 valid/ready 握手时与 expected 比较，等待窗另核组合 valid/字段但不偿还请求；每个定向 UID 沿后比较完整 s2 98 字段。way 0..7、retry 正反、opcode 别名和 A 字段更新都有成对结果，排空后两空沿。原请求重发不在此结清。
  status: active
- id: S-ENTRANCE
  requirement: P-DIR
  stimulus: >-
    通过 io_mshrTask 真实接受 X，X 的 metaWen=1/0、set 与 B/C 不同，并在替换目录等待且 s2_ready 可见为 0/1 的前态观察；另在旧 MSHR metaWen=1 时同时呈报 C/B，核对通知 set 的旧项优先，旧项排空后再同时呈报 C/B 核对 C 优先。再令旧项排空后由 Sink B、C 各自真实接受，另设 Sink A 接受、B/C 未接受和共享许可关闭的对照。
  expected: >-
    旧 MSHR 的 io_s1Entrance_valid 由 mshr_valid、s2_ready 与 metaWen 共同决定，不要求 s1_fire，因此替换等待时可逐沿为高但不提交；B/C 通知分别对应各自真实握手，A 或未接受源不产生通知。有效时 set 按旧 MSHR、C、B 优先，无效时 set 组合传播不产生事件义务。入口通知不得计作目录完成或重复消费。
  oracle: >-
    独立输入账固定旧项身份、metaWen、set、B/C UID 和预定完成/等待沿；入口语义为设计规格 P-DIR 的 inferred 关系，真实父级对通知的使用与目录响应仍为 OPEN-DIR-01。
  completion: >-
    每沿前比较 io_s1Entrance valid/set、目录握手、旧项可观察条件和源握手，沿后比较 s2；替换等待 3 沿允许通知持续但不得产生 X 的提交或额外接受，恢复后 X 唯一完成；B/C 各核对一次且 A/无效对照无通知，排空后两空沿。
  status: active
- id: S-BUFFER-READ
  requirement: P-BUFFER
  stimulus: >-
    通过真实 MSHR/Sink 接受建立任务，覆盖 Refill 的 CHI 替换四类别、A 向上类别及其 dsWen/通道/opcode/mshrTask 否定；Release 覆盖 MSHR 向下探测、A 向上使用探测数据、非 MSHR 带数据，以及 snpHitRelease=0/1、不同 mshrId 与 snpHitReleaseIdx（含 0/255 边界）。再构造双读、有效任务无读、空沿和复位无陈旧读。
  expected: >-
    Refill/Release 两路有效由沿后有效 s2 的任务属性独立判定，可同时有效；Refill id 恒取任务 mshrId，Release id 在 snpHitRelease=1 时取 snpHitReleaseIdx、否则取 mshrId，不能因任务来自 MSHR 固定改选。每个单属性否定应关闭对应类别，无效/空沿不得保留陈旧读。0/255 只是字段边界压力，不代表真实已分配资源。
  oracle: >-
    独立输入账固定任务 UID、类别属性和两路 ID；预期资格来自设计规格 P-BUFFER 的 inferred 分类及固定索引选择，不由 DUT 读输出回填。真实容量/ID 域、数据返回、消费与释放缺独立合同。
  completion: >-
    每个非复位沿后同时观察 s2 valid、两路 read valid/id；有效任务逐项核对资格和索引，双读同时比较、无读必须在预期为无效时不报陈旧，复位/空沿清有效。所有本地任务排空后两空沿；未得到 Buffer 消费轨迹前不关闭 S-BUF-CONSUMER。
  status: active
- id: S-HINT-EVENT
  requirement: P-BUFFER
  stimulus: >-
    分别由 Sink C、A、B 以及已真实接受的旧 MSHR X 呈报；在旧 X 推进沿同时由 MSHR 入口呈报普通 Y，并设置无推进等待沿与无后继释放沿。固定其他许可，使提示观察不受目录或 bank 门控混淆。
  expected: >-
    io_sinkCHintQInfo 只在 C 真实握手沿有效且完整载荷等于 C 输入；A/B 不产生 C 提示。io_mshrHintQInfo 只在旧 MSHR X 本地推进沿有效并保持 X 的完整载荷；同沿换入 Y 时沿前提示仍为 X，Y 只在后续推进时提示。等待沿不得多报或重复计事件。
  oracle: >-
    独立输入账固定 C/A/B/X/Y 的 UID、载荷和预定握手/推进沿；提示相位来自设计规格 P-BUFFER 的 inferred 事件关系，不读取内部有效。两路提示没有 ready，父级实际接受与消费归 OPEN-BUF-01。
  completion: >-
    每个沿前采集两路提示 valid/完整 98 字段、源握手与旧推进，沿后核 s2 UID；同一 UID 只对应一次正确沿前事件。等待 3 沿无额外提示，普通换入沿严格分开 X 与 Y，最终排空并留两空沿。
  status: active
- id: S-STATUS
  requirement: P-BUFFER
  stimulus: >-
    在 C/B 输入、独立 io_ATag/io_ASet、A 任务自身 tag/set 及已真实接受的旧 MSHR 上设置互异地址；无有效时改变三源和独立 A 地址，旧项等待/换入时更新旧项字段。用共享阻塞制造沿前候选有效但沿后无提交，用目录忙制造普通 Sink 无候选，并在恢复沿选择不同 channel、txChannel、mshrTask 的 UID。
  expected: >-
    status 四路地址依次对应 C、B、独立 A 与旧 MSHR；A 任务自身 tag/set 不得替代独立 A 输入，无有效时地址仍按组合传播。vec_0 与 vec_toTX_0 表示沿前候选资格，即使 s2_ready=0 也可有效；vec_1 与 vec_toTX_1 只表示沿后 s2 提交。有效时 channel 对应任务；TX 字段另含 txChannel、mshrTask，空拍清除有效。
  oracle: >-
    独立输入账固定四个地址向量、任务属性与预定接受/等待沿；候选/提交相位为设计规格 P-BUFFER 的 inferred 关系。status 实际消费者语义仍属 OBS-07 未确认范围，不能用作父级完成证明。
  completion: >-
    每沿前比较四地址、vec_0 与 TX_0，沿后比较 vec_1/TX_1 与 s2；等待窗 3 沿不得把候选计作提交，恢复后对应 UID 仅提交一次。旧项换入沿分别按沿前旧项与沿后 s2 解释，排空后两空沿；只改变地址不计事务偿还。
  status: active
- id: S-RESET-CLEAR
  requirement: P-RESET
  stimulus: >-
    建立四个可观察本地前态：空闲、仅真实接受的旧 MSHR 等待、仅 s2 有效、以及普通旧项推进同沿换入后的旧暂存与 s2 并存，使用不同 UID。在两个采样沿之间异步置 reset=1 并保持若干沿；另构造 reset 已高且 io_mshrTask valid/ready 均高的已知叶级探针，随后释放并呈报全新 UID。
  expected: >-
    异步稳定后旧 MSHR 可见载荷、s2 valid/98 字段、提示和两路 Buffer 读均清零，三路 Sink ready 关闭，prev 历史因 prev_ds_fire=0 失效；不单独约束 prev_ds_bank。reset 高期间 MSHR valid/ready 双高不得捕获，释放后旧 UID 不得在有效输出或读中重现，新 UID 只能按正常许可接受。
  oracle: >-
    独立输入账保存复位前后 UID、预定断言时刻和探针值；复位基准来自设计规格 P-RESET 的 inferred 关系，不读取内部寄存器作为 golden。真实系统级取消、同步释放和目录初始化不由此确认。
  completion: >-
    在 reset 断言与下一个 clock 上升沿之间采 s2、旧槽/提示/读有效、ready 与公开地址；复位保持各沿验证禁捕获，释放后至少两空沿验证无旧有效，再接受并推进新 UID。已先提交 UID、未提交且被取消 UID 和显式探针分别记账，系统在途仍归 S-RESET-CONSUMER。
  status: active
- id: S-RESET-OPEN
  requirement: P-RESET
  stimulus: >-
    固定目录 ready=1、反馈许可、无 bank/Hint 历史，在非采样沿释放 reset；Sink A/B/C 分别持续呈报可区分 UID，按非复位上升沿计数至第 1025 沿。另一组在释放后尽早通过 MSHR 入口呈报非替换任务；另在已开放后再次复位，重复整套边界。
  expected: >-
    第 1023 个非复位沿后 Sink 仍关闭；第 1024 沿之前不得接受 Sink，沿后组合 ready 才可开放；第 1025 沿是首个允许实际接受合格 Sink 的沿。MSHR 可按其他许可早于 Sink 接受和推进，且不得同沿旁路；再次复位后计数重启而不是沿用已开放状态。
  oracle: >-
    预期由独立非复位沿计数、驱动 UID 载荷和设计规格 P-RESET 的固定 1023/1024/1025 候选阈值产生；不得从 live resetIdx 或 ready 反推阈值。该计数是 inferred 叶级刻画，不是独立系统初始化合同。
  completion: >-
    每沿记录 reset、源/目录握手、ready 与 s2，并分别保存第 1023/1024/1025 沿的前后快照；验证早期 MSHR 的独立接受/提交。重复复位后重新验证同一边界，首个可接受沿及其后按冷却排空全部已呈报 UID，尾部两空沿无额外有效。
  status: active
- id: S-PARENT-BOUNDARY
  requirement: OPEN-PARENT-01
  stimulus: >-
    待取得同基线真实 Sink/MSHRCtl/TX/Grant/MainPipe 生产与消费合同后，以合法协议事务驱动四源，经真实叶级握手关联 MainPipe s3 合格访问、DataStorage 实际使能/银行/周期、目录响应、最终响应与退役；覆盖同/异 bank、前/当前 Hint、保持/撤回/公平、反馈连接和保留字段的合法与错误对照。
  expected: >-
    等待独立合同确定真实 producer 合法编码、有效保持、反馈含义、公平性及端到端时限；每个叶级接受 UID 应按合同映射到唯一 s3/存储/响应和退役，不得丢失、重复或错误消费。当前叶级端口没有父级内部观察，不能定义或声称该结果。
  oracle: >-
    独立 oracle 必须来自同基线 producer/consumer 合同、真实父级源码连接及带 UID 的实际轨迹；当前无这些资料，现有测试和 RTL 输出不能补成独立依据。
  completion: >-
    Slice、Sink/MSHRCtl/TX/Grant 与 MainPipe 负责人补齐合同和合法/错误轨迹后，按每个真实有效沿逐 UID 核对接受、持有、s3、DataStorage、响应与退役；所有在途义务有界结清且无额外事务。在此之前保持 deferred/gap。
  status: deferred
  reason: "OPEN-PARENT-01：缺 Slice/Sink/MSHRCtl/MainPipe 同基线 producer/consumer 合同、合法字段域和实际逐 UID 轨迹；由上述负责人补齐后按真实各层有效沿与最终退役关闭。"
- id: S-DIR-CONSUMER
  requirement: OPEN-DIR-01
  stimulus: >-
    待取得同基线 Directory/MainPipe 初始化、合法分配、维护及替换/重试合同后，由真实源经目录 valid/ready 发出查询；为低三位相同而高位不同的合法 opcode、A 无效/非 A 胜出时的修复字段、目录等待时字段变化、实际 way 与重试回送/原请求重发做合法和错误配对，并采真实响应与消费。
  expected: >-
    等待合同定义低三位 opcode 是否充分、合法 way/retry mask、CMO 字段使用资格、等待稳定、响应实际 way 与原请求重发；每个目录请求应对应唯一正确响应/重试/重发和终态。叶级 valid/ready 或字段相等不足以判断成功。
  oracle: >-
    缺同基线 Directory/MainPipe 合同、源码连接及响应/重发轨迹；当前 RTL、实时 A 直通观察和自写规格不能作为独立 oracle。
  completion: >-
    Directory/MainPipe 负责人补齐初始化、分配、替换/重试、CMO、响应与重发合同和带 UID 轨迹后，按每个真实目录握手、响应、重试和原请求重发沿核对字段、实际 way、额外操作与逐 UID 终态；在此之前保持 deferred/gap。
  status: deferred
  reason: "OPEN-DIR-01：缺同基线 Directory/MainPipe 初始化、合法替换/重试、CMO、响应与重发合同及真实轨迹；由 Directory/MainPipe 负责人补齐后按响应、实际 way 和逐 UID 终态关闭。"
- id: S-HINT-CONSUMER
  requirement: OPEN-BUF-01
  stimulus: >-
    待取得同基线 Hint/MainPipe 合同后，由真实 producer 在 io_mshrTask/io_sinkC 接受合法提示 MSHR、非提示 MSHR、主任务/mergeA 合并源和 C Release/ReleaseData；交织真实 s1 暂存占用 0/1/2 与主 Hint 队列占用，构造有效 s2 retry、无 retry 和无效 s2 retry，观察实际满反馈、仲裁、呈递与最终消费。
  expected: >-
    满反馈须来自合同定义的真实暂存与主队列占用，不得混用；有有效 retry 时只能弹出对应 UID 且不呈递，无 retry 正常呈递，无效 s2 的 retry 不应独立弹出。任何错身份弹出、被重试仍仲裁或错满来源都必须能由同合法前态的错误模型区分。
  oracle: >-
    缺同基线 Hint/MainPipe 暂存、仲裁、retry、满来源、复位和消费合同及真实父级轨迹；单一满输入和两路提示输出不能形成消费 oracle。
  completion: >-
    Hint/MainPipe 负责人提供真实 s1/s3、主 Hint 队列入/出队、满、有效 retry/UID、仲裁、呈递、消费和合法取消轨迹后，按每个接口有效沿逐 UID 结清、核对无重复消费并在合同时限内完成；在此之前保持 deferred/gap。
  status: deferred
  reason: "OPEN-BUF-01：缺 Hint/MainPipe 真实队列占用、retry 身份、仲裁和消费合同及轨迹；由 Hint/MainPipe 负责人补齐后按逐 UID 弹出/呈递/消费终态关闭。"
- id: S-BUF-CONSUMER
  requirement: OPEN-BUF-01
  stimulus: >-
    待取得同基线 Refill/Release Buffer 容量、分配与 MainPipe 消费合同后，建立真实已分配 ID 域、命中释放、探测、替换与 A 向上类别历史；采叶级 read valid/id，并在 Buffer 侧观察读接受、返回数据、消费和释放；加入双读、错索引和无响应对照。
  expected: >-
    由独立分配账决定合法索引、请求源和数据；每个已分配资源应按合同经历读请求、数据返回、对应 UID 消费和释放，不得错槽、额外读、漏响应或消费两次。0/255 字段边界压力不能证明真实资源已分配，叶级 id 也不是返回数据。
  oracle: >-
    缺同基线 Buffer 容量、ID 生命周期、读返回、消费与释放合同及真实轨迹；叶级端口不能独立确认数据、关联和终态。
  completion: >-
    Buffer 与 MainPipe 负责人提供分配至释放的逐 UID 轨迹、合法控制、真实 ready/valid、数据返回、消费与释放行为和有界时限后，逐资源核对请求、双读、数据、消费及释放且无多余副作用；在此之前保持 deferred/gap。
  status: deferred
  reason: "OPEN-BUF-01：缺 Refill/Release Buffer 的容量、分配、读返回、数据消费和释放合同及轨迹；由 Buffer/MainPipe 负责人补齐后按逐 ID 生命周期关闭。"
- id: S-RESET-CONSUMER
  requirement: OPEN-RESET-01
  stimulus: >-
    待取得同基线父级复位树、入口隔离、同步释放和 Directory 初始化合同后，经真实握手建立已接受未发射和已发射未退役 UID；按合法系统复位断言/释放历史对照复位内输入、目录初始化前后新事务，以及旧外部 UID 的取消、合法重送或完成，采父级真实事件。
  expected: >-
    依据独立合同确定各入口隔离、同步释放和目录可用时刻；每个旧外部 UID 必须收敛到明确的取消、合法重送或完成，旧响应不得串入新 UID，资源不得泄漏或重复退役。错误跨复位接受、过早新事务或重复退役应能与合法历史区分。
  oracle: >-
    缺同基线父级复位树、同步释放、入口隔离、目录初始化和外部在途终态合同及真实轨迹；当前只能观察叶级异步清除，不能用它证明系统取消。
  completion: >-
    系统复位、Directory 与各接口负责人补齐合法时序合同和按 UID 的真实复位前后轨迹后，逐沿核对入口、目录初始化、响应/重送、取消、完成和资源终态，并按合同时限结清；在此之前保持 deferred/gap。
  status: deferred
  reason: "OPEN-RESET-01：缺父级复位树、同步释放、入口隔离、目录初始化及外部在途取消/重送/退役合同和轨迹；由系统复位与 Directory 负责人补齐后按逐 UID 终态关闭。"
```
