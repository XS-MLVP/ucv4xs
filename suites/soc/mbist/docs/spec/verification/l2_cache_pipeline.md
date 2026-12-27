
# l2_cache_pipeline 验证规格

## 范围、版本与依据

本规格承接 [设计规格](../design/l2_cache_pipeline.md) 中的 7 个行为族、16 条要求和 16 个检查点，对象为 `dut:mbist/l2_cache_pipeline`、Toffee DUT `l2_cache_pipeline`、RTL top `L2Cache`。固定基线为香山公开主线 `public-9b0eeb0a5` / `DefaultConfig`，`baseline.json` 记录 commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab` 与 RTL SHA-256 `7d2c08908fa43b56b22b5a3536163d64fbda7560e09cdd76338644a0ec031485`。

当前输入盘点没有独立接口、时序、物理映射或 MBIST 协议文档，因此本地要求均来自当前 RTL 静态刻画并保持 `inferred`，六项系统义务保持 `open`。本规格中的场景是后续待执行计划，不是本轮已运行结果；本阶段不填写尚未执行的 `pass` 或 `fail`，也不能把旧项目收据、旧节点、固定向量或覆盖命中当成当前硬件通过。

本规格与以下只读参考保持边界：

- [设计规格](../design/l2_cache_pipeline.md)：提供当前候选要求、端口宽度、区间和检查点。
- `baseline.json`：只锁定当前对象、版本与 RTL 指纹，不提供功能 oracle。
- `previous_project/`：仅用于恢复场景意图和旧 ID 对应；旧基线为 `public-292ba8ef6`，其结果不能移植为本基线通过。

## 接口、事务与相位语义

时钟/复位源驱动 DUT 的 `clock` 与高有效 `reset`。上游 MBIST 控制器由单元环境代驱，向 DUT 输入 `mbist_array[6:0]`、`mbist_all`、`mbist_req`、`mbist_writeen`、`mbist_be[63:0]`、`mbist_addr[12:0]`、`mbist_indata[255:0]`、`mbist_readen`、`mbist_addr_rd[12:0]`。DUT 向五路目标输出 `toNextPipeline_<i>_array/all/req/writeen/readen/be/addr/indata/addr_rd`，并从五路目标接收 `toNextPipeline_<i>_ack` 与 `toNextPipeline_<i>_outdata`。上游接收端观察 `mbist_ack` 和 `mbist_outdata[255:0]`，其中 `i=0..4`。

| 路 | 命中 `array` 闭区间 | `array` 输出宽度 | 两地址输出各自宽度 | `be` 宽度 | `indata` 宽度 | 目标 `outdata` 宽度 |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | `0x00..0x10` | 5 | 9 | 64 | 256 | 256 |
| 1 | `0x11..0x22` | 6 | 13 | 8 | 148 | 148 |
| 2 | `0x23..0x34` | 6 | 13 | 8 | 148 | 148 |
| 3 | `0x35..0x46` | 7 | 13 | 8 | 148 | 148 |
| 4 | `0x47..0x58` | 7 | 13 | 8 | 148 | 148 |

硬件事件和电平语义如下：

- `clock` 上升沿是单周期采样事件。比较前以 `t-` 表示同一上升沿前已经稳定并可由输入历史重建的端口值，以 `t+` 表示该上升沿 NBA 与组合传播稳定后的值。
- 入口 `mbist_req`、控制组 `array/all/writeen/readen` 和载荷组 `be/addr/indata/addr_rd` 是上升沿采样的寄存保持电平；未被采样资格选中时保持已有历史，未知初值不参与比较。
- `toNextPipeline_<i>_*` 是由已采寄存历史组合形成的分发电平；同一上升沿后稳定，沿间改变上游输入不应立即改变它们。
- `mbist_outdata` 是上升沿按沿前旧组选择更新的 256 位寄存保持电平；沿间改变目标 `outdata` 不应直通到上游。
- `mbist_ack` 是五路目标 `ack` 的实时组合传播结果，并由已采 `req` 门控。它不是已确认的握手完成指示；当前 `mbist_req`、`mbist_ack` 只按电平观察。
- `reset` 高断言是异步入口事件，立即清零九个入口寄存器并屏蔽 `mbist_ack`；`mbist_outdata` 没有复位分支。复位释放本身不是采样事件，首个有效更新仍须等到下一次 `clock` 上升沿。
- 当前接口没有独立 `valid/ready/error/tag/transaction-id` 端口，也没有已确认的握手、接受、释放、消费、错误、取消或重放合同。上述系统义务不能由本层端口电平替代，分别归 `OPEN-DOMAIN-01`、`OPEN-HANDSHAKE-01`、`OPEN-RESPONSE-01` 与 `OPEN-RESET-01`。

记 `A = mbist_all | (mbist_req & hit(mbist_array))`，其中 `hit` 仅表示当前七位 `array` 落在 `0x00..0x58`。此表达式用于描述当前候选采样资格，不表示生产合法域已经确认。

## 行为族与结果域矩阵

下表只表示本阶段的计划或缺口，不表示动态结果已经通过。`planned` 是后续要执行的场景计划，`gap` 是缺少独立依据或观察，`na` 仅表示本层固定接口没有该字段，`out-of-domain` 表示超出本次固定配置或层次。

| 行为族 | 更新、保持与组合结果域 | 系统完成、消费与终态结果域 | 不适用或出域 |
| --- | --- | --- | --- |
| `G-CAPTURE` | `planned`：`S-CLOCK-PHASE`、`S-INGRESS-*`、`S-PAYLOAD-*`、`S-NOACK-*` 覆盖正沿采样、保持、连续覆写和组合分发。 | `gap`：真实发射许可、等待稳定、背压、接受与完成归 `S-HANDSHAKE-*` 和 `S-DOMAIN-EFFECT`。 | 本层无 fault/ready/valid 端口，错误和背压字段为 `na`；其他配置归出域。 |
| `G-DISPATCH` | `planned`：`S-DISPATCH-*` 覆盖五组端点、别名、广播、越界保持、切片和非选字段。 | `gap`：物理阵列映射、地址/BE 单位、高位精度和非目标无副作用归 `S-DOMAIN-EFFECT`。 | 其他 `DefaultConfig` 之外的生成参数和父级变体为 `out-of-domain`。 |
| `G-ACK` | `planned`：`S-ACK-OR`、`S-ACK-HISTORY` 覆盖已采 `req` 两历史及五路 `ack` 实时 OR。 | `gap`：应答归属、广播完成、释放和吞吐归 `S-HANDSHAKE-*`。 | 本层没有逐操作接受回执，相关字段为 `na`。 |
| `G-RETURN` | `planned`：`S-RETURN-*`、`S-EMPTY-*` 覆盖旧组采样、宽窄零扩展、保持和空选择采零。 | `gap`：返回有效窗口、身份、真零、错误、取消、重放与实际消费归 `S-RESPONSE-*`。 | 本层没有返回 `valid`/错误/标签端口，相关字段为 `na`。 |
| `G-RESET` | `planned`：`S-RESET-*` 与 `S-INIT-ISOLATE` 覆盖异步清零、复位高正沿、释放和启动宏观察。 | `gap`：冷启与在途复位、旧反馈隔离、旧操作终态和首个新消费归 `S-RESET-PROTOCOL`。 | 其他复位源或父级系统状态为 `out-of-domain`。 |
| `G-BINDING` | `gap`：`S-BINDING-PROOF` 等待当前 commit/config 的生成闭包、宏和父子连接原件。 | `gap`：缺少当前绑定原件，不能支持系统级动态归因。 | `S-BINDING-VARIANTS` 为 `out-of-domain`，不继承本次结论。 |
| `G-VERIFY` | `gap`：`S-VERIFY-EVIDENCE` 等待经批准的独立 oracle 和当前受管动态证据。 | `gap`：后续真实运行须保留 `FAIL/ERROR/XFAIL/SKIP/UNCERTAIN` 并逐节点审查。 | 旧基线回执和旧节点为 `out-of-domain`，不能计入当前证据。 |

未分类的本地需求：无。16 条要求均有至少一个场景或明确的范围承接；尚未证明的系统结果单列为 `gap`，不塞入“其他”或伪造成 `na`。

## Oracle、采样与完成策略

当前没有 `confirmed` 功能 oracle。对 10 条 `inferred` 本地要求，后续模型只能使用预先写定的输入历史、静态区间表、声明位宽和固定错误规则展开预期；预期不得读取 DUT 实际输出、覆盖解码结果或 live 状态自证。该做法用于局部端口刻画和判别性检查，不能自动关闭生产合法性、返回有效性或系统完成义务。

| 判据域 | 独立输入与计算边界 | 代表性错误规则 |
| --- | --- | --- |
| 正沿采样与保持 | 按预定相位序列确定沿前历史，比较 `t-`、`t+`、下降沿后和沿间稳定点；未知历史不比较。 | 把沿间输入组合旁路到寄存输出、在下降沿采样、只采读写一侧或让 `ack` 冻结入口。 |
| 分发与切片 | 按固定区间表和每路声明宽度展开已采控制/载荷；非选路的 `req/be/indata` 与清零字段分别计算。 | 先截低位再解码、错减基址、广播时错误求和、对非选路误清零 `req/be/indata`。 |
| `ack` 组合 | 按沿前已采 `req` 历史与五路 `ack` 置高集合计算逻辑与/OR；当前 `req` 只在正沿或复位后影响门控。 | 只用一路 `ack`、异或归约、用当前 `req` 直接门控、让 `ack` 锁存或按选中目标门控。 |
| 回读与空选择 | 用沿前旧 `array`、五路沿前反馈和静态宽度拼接完整 256 位；窄路高位固定零扩展。 | 使用新组选路、对广播多路求和、受 `readen/ack` 门控、符号扩展或沿间直通。 |
| 复位与启动 | 按输入脚本区分异步断言、复位高正沿、沿间释放和首个非复位正沿；启动检查同时记录宏、种子和首个稳定点。 | 把复位误作同步清零、错误清回读、把释放当采样沿，或在宏未确认时把回读默认成零。 |
| 系统结果域 | 仅使用后续负责人提供的当前基线协议、物理映射、身份和消费事件；当前不定义预期。 | 当前没有可执行的独立判据，保持 `gap/deferred`。 |

有限空间采用定向覆盖而不是宣称穷举：扫描五组区间端点与相邻越界、低六位相同但高位不同的 `array` 别名、四种读写使能、五路单高与多高 `ack`、五个旧组及宽窄双向切换、空选择保持/采零、复位各相位。地址和宽载荷的大空间用高低位独立签名，重点翻转各路可见边界位；如后续增加约束随机，只作为补充并保留实际 seed、输入序列和逐字段比较。任何场景完成都必须结清已观察的输入/输出字段、完成义务和禁止副作用，不能只凭 bin 命中或退出码为零。

## 参考模型实现与自检

模型实现位于 `model.py`，环境适配位于 `env/model.py`。`L2CacheModel` 是固定 `public-9b0eeb0a5 / DefaultConfig` 端口切片的不可变状态模型：输入只接受脚本化的上游 `Command` 和五路目标 `Feedback`，不接受 DUT 快照、覆盖解码结果或已有 expected 作为输入。状态包含九个入口寄存值和一个可未知的 256 位 `return_reg`；`return_reg=None` 明确表示未知，不能按零参与比较。`on_rising_edge` 只按沿前模型状态和沿前反馈推进，`on_reset_assert` 异步清入口但保留回读，`observe` 只计算组合 `ack`、五路分发与当前回读保持值。

| Oracle 来源 | 版本/配置 | 适用域与粒度 | 依据状态 |
| --- | --- | --- | --- |
| [设计规格](../design/l2_cache_pipeline.md#固定接口与观察口径) 与 `当前 RTL 候选行为` | `public-9b0eeb0a5 / DefaultConfig` 固定 68 端口切片 | 7 位 `array` 分组码、5/6/6/7/7 位路号、64/8 位 BE、9/13 位地址、256/148 位写数据和 256 位回读；原始位向量，不赋予字节序、物理地址或系统事务身份 | `inferred`，不是独立架构合同 |
| 本规格 `Oracle、采样与完成策略` | 本次固定顶层切片 | 正沿采样与保持、五路分发切片、已采 `req` 门控的实时 `ack` OR、旧组回读、空选择与复位局部后果 | `inferred` 局部性质 |
| `baseline.json` | commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab` | 只锁定对象、版本和当前 RTL 指纹，不提供功能正确答案 | 版本证据，不是功能 oracle |

模型自检位于 `tests/test_model_selfcheck.py`，标记为 `selftest` 与 `modelcheck`，不产生 DUT 功能覆盖信用。自检包含固定返回向量、五组端点与别名、宽窄零扩展、非选路保留字段、`req` 两历史下 `ack` 门控、旧组与广播回读、空选择保持/采零、复位断言/释放/高复位正沿、未知初值不默认零以及输入位宽拒绝；并分别用新组替代旧组、窄路符号扩展、广播求和、用当前 `req` 直通 `ack`、非选路清零 BE、复位清回读和未知回读按零等单项错误算法证明模型答案具有区分力。

上述模型和自检只证明当前 `inferred` 局部模型内部一致并能识别代表性错误规则，不证明 RTL 行为已由独立合同确认，也不覆盖目标 SRAM 副作用、生产合法域、接受/完成、返回有效性与身份、取消/错误或系统终态。`OPEN-VERIFY-01` 及六项系统 `OPEN` 保持未关闭；当前 DUT 的动态判定仍须在后续受管构建和真实节点上执行，并保留原始失败与不确定项。

## 结构化场景与行为矩阵

以下 `planned` 表示本阶段已规划但尚未运行；`gap` 和 `out-of-domain` 均带原因。所有场景均以真实端口、前态、采样资格、接收端和观察相位描述，不使用测试 API 名代替硬件事务。

```yaml
kind: verification
dut: l2_cache_pipeline
behavior_matrix:
  - scenario: S-CLOCK-PHASE
    outcome: 沿间及下降沿保持，合格正沿更新寄存状态
    status: planned
  - scenario: S-INGRESS-HIT
    outcome: 命中 req=1 捕获控制，命中 req=0 仅更新 req 并保持控制
    status: planned
  - scenario: S-INGRESS-MISS
    outcome: 越界且 all=0 时控制保持而 req 独立更新
    status: planned
  - scenario: S-INGRESS-ALL
    outcome: req=0 且 all=1 时仍按资格捕获控制
    status: planned
  - scenario: S-PAYLOAD-SINGLE
    outcome: 读单高和写单高均整组捕获四项载荷
    status: planned
  - scenario: S-PAYLOAD-DOUBLE
    outcome: 双使能高时捕获载荷并支持相邻合格覆写
    status: planned
  - scenario: S-PAYLOAD-HOLD
    outcome: 激活双低及 A=0 双高两类保持
    status: planned
  - scenario: S-NOACK-OVERWRITE
    outcome: 零 ack 窗口内首次与连续第二次覆写
    status: planned
  - scenario: S-NOACK-BREAK
    outcome: 不合格沿保持并打断连续覆写观察
    status: planned
  - scenario: S-DISPATCH-EDGE
    outcome: 五组端点单选、别名区分与非选字段
    status: planned
  - scenario: S-DISPATCH-59
    outcome: 0x59 越界保持及 all=1 广播捕获
    status: planned
  - scenario: S-DISPATCH-7F
    outcome: 0x7f 越界保持及 all=1 广播捕获
    status: planned
  - scenario: S-DISPATCH-ALL
    outcome: 命中广播的 req 两值与逐路切片
    status: planned
  - scenario: S-ACK-OR
    outcome: 已采 req 两历史下五路 ack 的零、单高和多高
    status: planned
  - scenario: S-ACK-HISTORY
    outcome: 非选与广播单高及跨沿门控
    status: planned
  - scenario: S-RETURN-OLD
    outcome: 五个旧组采样与宽窄双向转换
    status: planned
  - scenario: S-RETURN-ALL
    outcome: 广播历史只按旧组采样且不依赖 readen 或 ack
    status: planned
  - scenario: S-RETURN-HOLD
    outcome: A=0 时即使沿前 ack 高仍保持回读
    status: planned
  - scenario: S-EMPTY-HOLD
    outcome: 空选择且 A=0 时保持已知非零回读
    status: planned
  - scenario: S-EMPTY-ZERO
    outcome: 空选择且 A=1 时采全零位值
    status: planned
  - scenario: S-RESET-ASSERT
    outcome: 沿间异步清零入口并保持回读
    status: planned
  - scenario: S-RESET-HIGH
    outcome: 复位稳定高时回读保持或按资格取组 0
    status: planned
  - scenario: S-RESET-RELEASE
    outcome: 复位释放不采样，首个恢复正沿更新
    status: planned
  - scenario: S-INIT-ISOLATE
    outcome: 构建宏、随机种子和首个稳定点的启动隔离
    status: planned
  - scenario: S-DOMAIN-EFFECT
    outcome: 生产合法域、物理映射、高位精度和目标副作用
    status: gap
    reason: 缺少当前基线生产编码、物理路由、地址与 BE 单位、双使能及非法处置合同
  - scenario: S-HANDSHAKE-EVENT
    outcome: 等待稳定、接受、完成、撤回与释放
    status: gap
    reason: 缺少当前上下游 req/ack 周期合同及逐操作身份事件，电平不能替代握手
  - scenario: S-HANDSHAKE-LIMIT
    outcome: 最大在途量、等待上界与吞吐
    status: gap
    reason: 缺少合法重叠容量、饱和许可、性能承诺和测量事件
  - scenario: S-RESPONSE-DELIVER
    outcome: 返回有效、身份关联、真零与实际消费
    status: gap
    reason: 缺少数据参考、有效窗口、身份追踪及上游消费事件
  - scenario: S-RESPONSE-TERMINAL
    outcome: 错误、取消、重放及并发终态
    status: gap
    reason: 缺少响应结果域规则及带身份的消费或处置记录
  - scenario: S-RESET-PROTOCOL
    outcome: 合法冷启、在途复位、旧反馈隔离与首个新消费
    status: gap
    reason: 缺少复位期许可、旧身份终态、旧反馈隔离和首消费观察
  - scenario: S-BINDING-PROOF
    outcome: 当前 commit/config 的生成闭包、宏和五路父子绑定
    status: gap
    reason: 缺少原始生成回执、实际宏和当前逐路连接原件
  - scenario: S-BINDING-VARIANTS
    outcome: 其他配置或历史父实例的整机验证
    status: out-of-domain
    reason: 本次只授权 public-9b0eeb0a5 的 DefaultConfig 固定顶层切片，其他变体由各自配置负责人另立基线
  - scenario: S-VERIFY-EVIDENCE
    outcome: 独立 oracle、真实比较、完成义务和当前受管覆盖签核
    status: gap
    reason: 缺少已批准的独立合同及本基线实际运行与覆盖证据
scenarios:
  - id: S-CLOCK-PHASE
    requirement: L2MB-CLOCK
    checkpoint: CK-INPUT-KNOWN
    status: active
    stimulus: reset=0，时钟源先建立已知命中命令、非零载荷和已知回读历史。上游在沿间改变 mbist_array、mbist_req 与载荷，时钟源给出一个下降沿后再给出合格上升沿；目标反馈在单独相位改变 ack 与 outdata。
    expected: 沿间和下降沿后，五路寄存分发字段及 mbist_outdata 保持旧历史；合格正沿后按采样资格更新入口与回读。目标 ack 改变时 mbist_ack 可按组合门控变化，但不得引起入口或回读旁路。
    oracle: 设计规格 L2MB-CLOCK 与固定输入相位历史；当前为 inferred 局部刻画，不是独立时序合同。
    completion: 目标侧和上游接收端分别在沿间、下降沿后、t- 与 t+ 取稳定快照，比较五路 45 字段、mbist_ack 和完整 256 位 mbist_outdata；未知历史不参与比较。
  - id: S-INGRESS-HIT
    requirement: L2MB-INGRESS
    checkpoint: CK-INGRESS
    status: active
    stimulus: reset=0，上游先以 all=0、命中 array、req=1 和一组控制签名到合格正沿；下一正沿保持命中 array 但将 req=0 并改变当前控制字段。旧控制历史与当前输入可区分。
    expected: 首沿五路 req=1 且控制捕获为输入签名；次沿五路 req=0，array/all/writeen/readen 仍保持首沿控制，因为 A=0 不捕获控制。
    oracle: 设计规格 L2MB-INGRESS、固定两沿输入向量和五路宽度表；当前为 inferred 局部刻画。
    completion: 目标侧在两次 t+ 和各自沿间稳定点比较 25 个分发控制字段，确认 req 独立更新及控制保持；实际接受与释放归 OPEN-HANDSHAKE-01。
  - id: S-INGRESS-MISS
    requirement: L2MB-INGRESS
    checkpoint: CK-INGRESS
    status: active
    stimulus: reset=0，上游先建立命中单选控制并通过 all=0、req=0 的合格沿使已采 req 为低；随后在 all=0 时驱动越界 array=0x59、req=1 及不同当前控制到正沿。越界输入仅作为端口探针。
    expected: 该正沿后五路 req 独立升至 1，但已采 array/all/writeen/readen 保持旧单选，五路非选路仍按旧控制门控。
    oracle: 设计规格 L2MB-INGRESS、固定旧控制与越界输入向量；当前为 inferred 局部刻画，生产越界处置归 OPEN-DOMAIN-01。
    completion: 目标侧在越界沿 t+ 与沿间稳定点比较五路控制字段，分别记录 req 更新和控制保持；不将端口探针记作合法生产事务。
  - id: S-INGRESS-ALL
    requirement: L2MB-INGRESS
    checkpoint: CK-INGRESS
    status: active
    stimulus: reset=0，先建立已知单选历史。上游随后驱动 array=0x59、all=1、req=0 和区别于旧历史的 writeen/readen，保持到正沿。
    expected: A 为 1，五路 all 为 1、req 为 0，控制组按新输入捕获并广播到五路；非选路不再沿用旧单选控制。
    oracle: 设计规格 L2MB-INGRESS 与预定新旧控制签名；当前为 inferred 局部刻画，广播生产合法性待确认。
    completion: 目标侧在 t+ 和沿间稳定点比较 25 个分发控制字段，并记录当前 req 与已采控制的独立关系；实际广播接受归 OPEN-HANDSHAKE-01。
  - id: S-PAYLOAD-SINGLE
    requirement: L2MB-PAYLOAD
    checkpoint: CK-PAYLOAD
    status: active
    stimulus: reset=0，先建立组 0 已知载荷历史。上游在同一命中组和 req=1 下给相邻两个合格正沿，分别驱动 readen/writeen=1/0 与 0/1；每次改变 be、addr、indata 和 addr_rd 的全部可见签名。
    expected: 两个正沿都把四项载荷整组捕获并分发到选中路；读单高时写侧字段也更新，写单高时读地址也更新，不得分侧保持旧值。
    oracle: 设计规格 L2MB-PAYLOAD、固定四字段输入向量和路 0 宽度表；当前为 inferred 局部刻画。
    completion: 目标侧在每个 t+ 比较五路可见 be/addr/indata/addr_rd 及门控控制，并在沿间确认保持；字段语义和高位精度仍归 OPEN-DOMAIN-01。
  - id: S-PAYLOAD-DOUBLE
    requirement: L2MB-PAYLOAD
    checkpoint: CK-PAYLOAD
    status: active
    stimulus: reset=0，先以单使能建立已知载荷。上游在相邻合格正沿分别驱动 writeen=1、readen=1 与两组可区分的四字段载荷，再用不同载荷及单使能捕获作对照；双使能是端口探针。
    expected: 双使能沿满足任一使能资格，四项载荷全部更新；后续合格沿再次按各自输入更新，异或资格或冻结策略会产生不同可见字段。
    oracle: 设计规格 L2MB-PAYLOAD 与预置相邻载荷签名；当前为 inferred 局部刻画，双使能合法性归 OPEN-DOMAIN-01。
    completion: 目标侧在每沿 t+ 与沿间比较全部可见载荷字段和门控控制，确保每个被比较字段在该样本中实际发生变化；不将双使能探针计为已确认合法生产行为。
  - id: S-PAYLOAD-HOLD
    requirement: L2MB-PAYLOAD
    checkpoint: CK-PAYLOAD
    status: active
    stimulus: reset=0，先建立组 0 选中和非零载荷。第一正沿保持命中 array 但使 readen=writeen=0 并改变载荷输入；第二正沿使用 all=0、array=0x59、req=1 且双使能高，令 A=0，同时再次改变载荷输入。
    expected: 第一沿 A=1 仅更新控制，四项载荷保持；第二沿 A=0 控制与载荷均保持。只按 A 或只按使能判断资格会在其中一沿错误更新。
    oracle: 设计规格 L2MB-PAYLOAD、固定基线输入与两组保持对照；当前为 inferred 局部刻画。
    completion: 目标侧在两个 t+ 与沿间比较 D.ctrl/pay，确保选中路可见双地址、be 和 indata 均保持；不把掩码零当作内部载荷清零证据。
  - id: S-NOACK-OVERWRITE
    requirement: L2MB-NOACK
    checkpoint: CK-NOACK
    status: active
    stimulus: reset=0，上游先以组 0、req=1 和可区分的控制/载荷建立前态。保持 req=1，五路目标在整个窗口持续驱动 ack=0；上游在相邻合格正沿把 array 改为组 1 再改为组 2，并给不同控制与载荷签名。
    expected: mbist_ack 在窗口内持续为 0，但两次合格正沿都分别覆写控制与载荷，第二次结果反映组 2 的新签名；零 ack 不会冻结入口。
    oracle: 设计规格 L2MB-NOACK 与预置三组输入签名；当前为 inferred 局部刻画，零 ack 协议合法性待确认。
    completion: 目标侧在每个 t+ 和沿间比较全部分发字段，上游侧同步记录五路 ack 与 mbist_ack；只有连续两个合格沿均完成完整比较才计为场景观察。
  - id: S-NOACK-BREAK
    requirement: L2MB-NOACK
    checkpoint: CK-NOACK
    status: active
    stimulus: 在首次零 ack 合格覆写后，上游保持 req=1，先以 all=0、array=0x59 和不同控制/载荷驱动一个 A=0 正沿，再用新命中 array 和 req=1 驱动下一正沿；五路 ack 持续全低。
    expected: A=0 插入沿控制与载荷保持，且 mbist_ack 保持低；下一合格沿才再次更新两类字段。观察计数不把插入沿误记为连续第二次覆写。
    oracle: 设计规格 L2MB-NOACK 与固定三沿序列；当前为 inferred 局部刻画。
    completion: 目标侧比较三个 t+ 的 D.ctrl/pay，上游侧持续观察 mbist_ack，分别记录保持、重起点和新覆写；不推导系统超时或取消。
  - id: S-DISPATCH-EDGE
    requirement: L2MB-DISPATCH
    checkpoint: CK-DISPATCH
    status: active
    stimulus: reset=0，上游以 all=0、req=1、单使能和可区分的地址/掩码/写数据签名依次送 array 0x00/0x10、0x11/0x22、0x23/0x34、0x35/0x46、0x47/0x58 到合格正沿；另送低六位相同但高位不同的 0x11/0x51 作别名对照。
    expected: 每组端点命中预定路，选中路按声明宽度显示 array、双地址、be、indata 和使能；非选路清 array、all、双地址与读写使能，但保留五路 req、be、indata 的可见值。0x11 与 0x51 必须分别落到路 1 与路 4。
    oracle: 设计规格固定区间表、路宽度表与预置输入签名；当前为 inferred 局部刻画，无物理目标或基址推断。
    completion: 每个端点、别名和对照在 t+ 及沿间稳定点比较五路全部 45 个字段，并检查非选路保留字段与清零字段；物理副作用归 OPEN-DOMAIN-01。
  - id: S-DISPATCH-59
    requirement: L2MB-DISPATCH
    checkpoint: CK-DISPATCH
    status: active
    stimulus: reset=0，上游先从命中 array=0x10、all=0、req=1、写单高和签名 P 建立组 0 单选。随后送 array=0x59、all=0、req=0 和不同于 P 的控制/载荷到正沿；再送 array=0x59、all=1、req=0、读单高和签名 Q 到下一正沿。
    expected: 首个越界沿五路 req 降为 0，旧单选控制和 P 的可见载荷保持；广播沿五路 all=1、req=0、读使能高，按各路宽度显示 0x59 与 Q，双地址可见。不得因 array 越界而丢弃 all 激活。
    oracle: 设计规格 L2MB-DISPATCH、固定 P/Q 输入与五路位宽表；当前为 inferred 局部刻画。
    completion: 目标侧在单选种入、越界保持和广播捕获三个 t+ 及沿间点比较五路各九字段，逐点完成 45 字段比较；生产合法性与实际目标接受保持为 OPEN。
  - id: S-DISPATCH-7F
    requirement: L2MB-DISPATCH
    checkpoint: CK-DISPATCH
    status: active
    stimulus: reset=0，上游先以 array=0x47、all=0、req=1、读单高和签名 R 建立组 4 单选。随后送 array=0x7f、all=0、req=0 和不同载荷到正沿；再送 array=0x7f、all=1、req=1、写单高和签名 S 到下一正沿。
    expected: 首个越界沿五路 req 降为 0，组 4 旧控制与 R 保持；广播沿五路 all=1、req=1、写使能高，按各路宽度显示 0x7f 与 S。旧组保持、req 独立复制与广播选择均须可区分。
    oracle: 设计规格 L2MB-DISPATCH、固定 R/S 输入与路宽度表；当前为 inferred 局部刻画。
    completion: 目标侧在重建单选、越界保持和广播捕获三个 t+ 及沿间点比较五路全部 45 字段；不以局部字段代替整点比较。
  - id: S-DISPATCH-ALL
    requirement: L2MB-DISPATCH
    checkpoint: CK-DISPATCH
    status: active
    stimulus: reset=0，先建立已知单选历史。上游使用命中 array 与 all=1 依次驱动 req=0 和 req=1，并至少令一个读写使能为高；成对改变双地址、be、indata 的可截断位，另用 0x11/0x51 广播作高位别名探针。
    expected: 两种 req 都激活五路广播并独立复制 req；各路 array 与地址按声明宽度取低位，be/indata 按各路宽度裁剪，双地址在窄路可观察高位差异，路 0 保留其可见全宽字段。
    oracle: 设计规格 L2MB-DISPATCH、固定广播输入和逐路位宽表；当前为 inferred 局部刻画。
    completion: 目标侧对每个广播 t+ 和沿间点比较五路 45 字段，并分别确认 req 两值、地址/掩码/数据边界位与别名；实际广播接受和高位重构归 OPEN-DOMAIN-01。
  - id: S-ACK-OR
    requirement: L2MB-ACK
    checkpoint: CK-ACK
    status: active
    stimulus: reset=0，上游与时钟源分别建立已采 req=0 和 req=1 的两种历史。每种历史下，五路目标在沿间依次驱动 ack 全低、仅每路单高、代表多高、全高，再回到全低。
    expected: 已采 req=0 时 mbist_ack 始终为低；已采 req=1 时任一目标 ack 置高使 mbist_ack 组合升高，置高集合归空后下降。当前 req、array、all 和使能不得在无采样沿时替代已采门控。
    oracle: 设计规格 L2MB-ACK、预置反馈集合和沿前 req 历史；当前为 inferred 组合电平刻画。
    completion: 上游接收端在每个反馈变化后的沿间稳定点核对 mbist_ack，目标侧同步记录五路 ack 与五路 req；实际应答归属和完成归 OPEN-HANDSHAKE-01。
  - id: S-ACK-HISTORY
    requirement: L2MB-ACK
    checkpoint: CK-ACK
    status: active
    stimulus: reset=0，先以组 0 单选且已采 req=1 建立历史。未选目标 4 保持 ack=1 跨沿；上游在沿间改变当前 req/all/array 而不先采样，再给一个捕获 req=1 广播的正沿，随后捕获 req=0；另覆盖双使能低与 A=0 历史。
    expected: 未选目标和广播目标单高都使 mbist_ack 为高；当前 req 改变但尚未采样时门控保持旧值，采到 req=0 后才降为低。array、all、使能和是否选中目标均不直接门控 mbist_ack。
    oracle: 设计规格 L2MB-ACK 与预置跨沿 req/ack 历史；当前为 inferred 局部电平刻画。
    completion: 上游在沿间和 t+ 比较 mbist_ack 升降及保持，目标侧同步比较分发控制与 ack；电平不解释为接受、广播完成或释放。
  - id: S-RETURN-OLD
    requirement: L2MB-RETURN
    checkpoint: CK-RETURN
    status: active
    stimulus: reset=0，上游用命中单选依次建立五组旧 array 历史，并定向覆盖相邻合格沿的组 0→1 与 1→0 转换。目标在 t- 驱动五个互异非零 outdata，其中路 0 高位 108 位含 1、窄路 bit147=1；t+ 后在沿间更换反馈签名。
    expected: 每个 t+ 的 mbist_outdata 取沿前旧组的 t- 反馈；路 0 保留全 256 位，路 1 至 4 的低 148 位零扩展到 256 位。当前同沿新 array 不参与本次回读，沿间反馈变化不直通。
    oracle: 设计规格 L2MB-RETURN、预定旧组序列和静态宽度拼接；当前为 inferred 局部回读刻画。
    completion: 对五个旧组与双向转换分别在 t-、t+ 和沿间比较命令分发与完整 256 位 mbist_outdata；有效窗口、身份和消费归 OPEN-RESPONSE-01。
  - id: S-RETURN-ALL
    requirement: L2MB-RETURN
    checkpoint: CK-RETURN
    status: active
    stimulus: reset=0，上游先以命中组 2、all=1 建立广播历史。下一正沿令 A=1、readen=0、五路 ack 全低，目标在 t- 给五个互异且不重叠的 outdata 签名，当前 array 选到另一组。
    expected: 该正沿仍按沿前旧组 2 选择一路反馈并零扩展为 256 位，不按 all 求和，也不因 readen=0 或 ack 全低而保持旧回读。
    oracle: 设计规格 L2MB-RETURN 与预置五路非重叠签名；当前为 inferred 局部回读刻画。
    completion: 上游在 t- 与 t+ 比较五路 outdata、ack 和完整 256 位 mbist_outdata，目标侧同步比较新分发；只记录局部更新，不登记系统消费。
  - id: S-RETURN-HOLD
    requirement: L2MB-RETURN
    checkpoint: CK-RETURN
    status: active
    stimulus: reset=0，上游先建立与当前反馈不同的已知非零回读历史。目标保持一位 ack=1 使沿前 mbist_ack 为高并改变五路 outdata；上游在下一正沿驱动命中 array、req=0、all=0，令 A=0。
    expected: mbist_outdata 保持已知非零历史，即使 t- 的 mbist_ack 为高也不采样新反馈；该正沿可因 req 采低使 mbist_ack 变低。若 ack 错误触发回读，结果会显示新的目标签名。
    oracle: 设计规格 L2MB-RETURN 与先前注入的固定回读签名；当前为 inferred 局部保持刻画。
    completion: 上游记录沿前 ack、t- 与 t+ 的完整 256 位回读，目标反馈在沿间再次变化时复核无旁路；不把保持电平当作返回有效。
  - id: S-EMPTY-HOLD
    requirement: L2MB-EMPTY
    checkpoint: CK-EMPTY
    status: active
    stimulus: reset=0，五路 ack 全低且 outdata 非零互异。上游先建立命中组 0，再用 all=1、array=0x59、req=1 驱动正沿，使旧组 0 的非零反馈在当沿写入回读并捕获越界 array；下一正沿令 all=0、req=0、array=0x59，使 A=0 且沿前 array 为空选择。
    expected: 越界捕获沿的 mbist_outdata 仍取旧组 0 非零签名；下一沿沿前 array 已为空选择但 A=0，因此回读保持非零。已采 all 对分发可见，不能提前用新 array 清回读。
    oracle: 设计规格 L2MB-EMPTY、预定旧组 0 签名与两沿 A 分类；当前为 inferred 局部刻画。
    completion: 上游比较播种沿和保持沿的完整 256 位 mbist_outdata，目标侧同步比较 D.ctrl.all 与分发控制；越界广播只记端口探针。
  - id: S-EMPTY-ZERO
    requirement: L2MB-EMPTY
    checkpoint: CK-EMPTY
    status: active
    stimulus: reset=0，独立重建命中组 0 并以 all=1、array=0x59 捕获越界历史，使 t+ 回读先为已知非零旧组签名。五路 ack 保持低且 outdata 非零；上游在下一 t- 驱动命中 array 与 req=1 使 A=1，此时沿前 array 仍为空选择。
    expected: 该正沿按沿前空选择将 mbist_outdata 采为全 256 位零，同时当前合格命令仍可分发。零只表示位值，不编码空队列、错误或取消。
    oracle: 设计规格 L2MB-EMPTY、预定非零前态和当前合格输入；当前为 inferred 局部刻画。
    completion: 上游比较清零前已知非零和清零后完整 256 位全零，目标侧在 t+ 比较合格分发；有效零与无效零的协议区分归 OPEN-RESPONSE-01。
  - id: S-RESET-ASSERT
    requirement: L2MB-RESET
    checkpoint: CK-RESET
    status: active
    stimulus: 上游与目标先建立非零五路分发字段、已知非零 mbist_outdata、已采 req=1 和至少一路目标 ack=1。时钟无事件的间隙中，复位源独立拉高 reset，上游和目标输入保持不变。
    expected: reset 高断言立即清零九个入口寄存值，使五路 45 个分发字段和 mbist_ack 为低；mbist_outdata 保持已知非零。同步清零会延后，错误复位回读会丢失该非零值。
    oracle: 设计规格 L2MB-RESET 与预置异步断言前历史；当前为 inferred 局部复位刻画。
    completion: 目标侧和上游接收端在断言前后两个无时钟稳定点比较五路分发字段、mbist_ack 和完整 mbist_outdata，并确认正沿尚未出现；系统在途处置归 OPEN-RESET-01。
  - id: S-RESET-HIGH
    requirement: L2MB-RESET
    checkpoint: CK-RESET
    status: active
    stimulus: reset 保持高且入口已清零，先建立可区分的五路目标 outdata 签名。上游在稳定高期间分别驱动 A=0 与 A=1（all=1、req=0）到两个正沿；目标 ack 也在沿间变化。
    expected: 两个正沿的入口寄存器都保持复位值，五路分发字段与 mbist_ack 保持低；A=0 时 mbist_outdata 保持，A=1 时因已清旧 array 为组 0，回读按沿前路 0 反馈更新。不能把复位期正沿当作入口捕获。
    oracle: 设计规格 L2MB-RESET 与预定 A 两值、反馈签名；当前为 inferred 局部复位刻画。
    completion: 目标侧和上游在 A=0 与 A=1 两个正沿的 t-、t+ 及沿间比较入口后果、分发、ack 和完整回读；复位期输入许可仍待 OPEN-RESET-01。
  - id: S-RESET-RELEASE
    requirement: L2MB-RESET
    checkpoint: CK-RESET
    status: active
    stimulus: 入口已清零且 mbist_outdata 已有可比已知历史时，复位源在时钟沿之间释放 reset。上游先摆好组 1 的命中命令与载荷，目标为组 0 和组 1 提供互异反馈并保留一位 ack；随后给首个非复位正沿，再用反馈全低历史作对照。
    expected: 释放沿间本身不更新任何寄存状态。首个正沿捕获组 1 命令和载荷，mbist_outdata 按沿前已清 array 的组 0 反馈更新；若目标 ack 有置高，已采 req 变高后 mbist_ack 才组合升高。
    oracle: 设计规格 L2MB-RESET 与预置释放前后、组 0/1 反馈签名；当前为 inferred 局部复位刻画。
    completion: 目标侧和上游比较释放前后及首沿 t-/t+ 的分发、ack 和完整回读；旧反馈隔离、首个实际消费与系统取消归 OPEN-RESET-01。
  - id: S-INIT-ISOLATE
    requirement: L2MB-INIT
    checkpoint: CK-INIT
    status: active
    stimulus: 为当前受管构建记录实际宏视图、随机种子和启动配置；在 clock 与 reset 均低的初始稳定窗口内观察端口，再分别施加 reset 或首个正沿。只有能在任何外部边沿前隔离 initial 写者时才比较不同启动初值。
    expected: 若 initial 宏启用，随机写可能影响入口或回读；reset 分支只显式清零九个入口字段，不能据此把回读视为零。若宏关闭，后端默认值与 reset 后果须分别记录；未知启动值不进入数值比较。
    oracle: 设计规格 L2MB-INIT、实际构建宏与种子元数据；当前为 inferred 启动刻画，没有独立冷启合同。
    completion: 同轮记录宏视图、种子、clock/reset 和首个稳定点，逐节点区分 initial 写、异步 reset 写和默认值；无法在任何边沿前隔离时保留观察缺口，不以默认零关闭。
  - id: S-DOMAIN-EFFECT
    requirement: OPEN-DOMAIN-01
    checkpoint: CK-DOMAIN
    status: deferred
    reason: 上游、五路目标和父级负责人尚未提供当前基线的生产编码、物理映射、地址与 BE 单位、双使能及越界处置合同。
    stimulus: 取得独立合同后，由真实上游在许可边界向 mbist_* 输入发送合法、禁发和越界编码，并用同低位不同高位、单使能/双使能和地址边界构造对照。
    expected: 按独立映射只有许可目标接受并产生匹配的阵列、地址、BE 和写数据作用；高位若存在保留或重构义务须可追溯。当前不定义该结果。
    oracle: 缺少独立生产与物理映射合同，当前 oracle 为 gap。
    completion: 上游发射点和五路目标接收点在合同规定相位逐身份比较请求、接受和副作用，排除非目标执行及误截断；资料缺失时保持 deferred。
  - id: S-HANDSHAKE-EVENT
    requirement: OPEN-HANDSHAKE-01
    checkpoint: CK-HANDSHAKE
    status: deferred
    reason: 缺少当前实例的 req/ack 周期合同、目标接受与完成事件、允许应答集合及逐操作身份观察。
    stimulus: 合同确认后，上游以相同或不同身份安排等待、进展和合法撤回，五路目标驱动 D_i.ack 及真实接受/完成事件；用相同 mbist_ack 电平但广播部分完成与全部完成的历史作对照。
    expected: 只有合同定义的事件建立在途义务，每个合法目标按身份完成，资源按合同释放；等待期间检查合同规定的稳定字段并拒绝错路接受、过早释放或额外操作。
    oracle: 当前没有独立周期合同与逐身份事件，oracle 为 gap；局部 req/ack 电平不能替代。
    completion: 在 t-/t+ 与沿间取本地端口，并由上游、目标和父级在合同事件相位逐身份对账接受、完成、撤回和释放；合同缺失时保持 deferred。
  - id: S-HANDSHAKE-LIMIT
    requirement: OPEN-HANDSHAKE-01
    checkpoint: CK-HANDSHAKE
    status: deferred
    reason: 缺少最大在途量、合法重叠、饱和、等待上界、吞吐承诺和合同定义的测量条件。
    stimulus: 合同确认后，由上游和五路目标从空闲逐步建立容量边界，覆盖合法重叠、背压、广播/单选及资源饱和；按合同规定的时钟、负载和窗口组织等待与吞吐样本。
    expected: 用合同接受和终态事件重建逐操作在途集合与峰值，检查等待上界和吞吐承诺；持续 ack 高、复用路号但身份不同或广播多目标只对应一个上游操作时必须区分。
    oracle: 缺少容量、性能和事件计量合同，oracle 为 gap。
    completion: 在合同相位记录真实接受、各目标终态和释放，按身份结清所有操作并排除重复、遗漏和额外副作用；合同缺失时保持 deferred。
  - id: S-RESPONSE-DELIVER
    requirement: OPEN-RESPONSE-01
    checkpoint: CK-RESPONSE
    status: deferred
    reason: 缺少数据参考、返回有效窗口、高位精度、身份关联和上游实际消费观察。
    stimulus: 合同许可后，上游发相邻跨组操作，五路目标给互异非零与真零反馈；用与允许无有效位型相同的零作对照，空选择仅作局部探针。
    expected: 上游只消费与正确身份关联的完整结果，每个结果按合同允许次数交付；有效真零、无效同形零和旧组值必须可区分。
    oracle: 当前没有独立数据/有效性合同及消费事件，oracle 为 gap。
    completion: 在 t-/t+ 记录五路 outdata/ack、mbist_outdata/ack 与分发历史，并在目标生产点和上游消费点逐身份比较完整数据、时序和交付次数；合同缺失时保持 deferred。
  - id: S-RESPONSE-TERMINAL
    requirement: OPEN-RESPONSE-01
    checkpoint: CK-RESPONSE
    status: deferred
    reason: 缺少错误、取消、重放、并发许可及带身份的终态记录。
    stimulus: 若合同支持，由目标或父级在同一合法上游命令下分别形成正常、错误、取消或重放历史，并用相邻跨组和重叠控制构造区分性签名。
    expected: 各身份按合同进入允许终态和交付次数；重放建立新尝试关联，取消后不得继续交付，零值不得被自动解释成错误。
    oracle: 当前没有独立响应结果域与并发合同，oracle 为 gap。
    completion: 联合本地反馈/回读快照与目标、父级、上游的合同事件，逐身份对账交付、错误、取消和重放并检查禁止副作用；合同缺失时保持 deferred。
  - id: S-RESET-PROTOCOL
    requirement: OPEN-RESET-01
    checkpoint: CK-RESET-PROTOCOL
    status: deferred
    reason: 缺少生产冷启和在途复位序列、复位期输入限制、旧反馈隔离、旧操作终态及首个有效消费观察。
    stimulus: 合同确定后比较合法冷启、已接受在途操作发生复位及同历史无复位；时钟复位源按许可相位驱动 clock/reset，上游与目标按许可条件驱动命令、ack 和 outdata，释放后发可区分的新身份。
    expected: 依法定复位合同判断旧操作完成或取消、旧反馈是否可见和首个新结果；无复位对照必须能拒绝只清入口或把旧数据贴上新身份的实现。
    oracle: 当前没有独立复位协议与集成终态合同，oracle 为 gap。
    completion: 在合同断言、释放、恢复和终态相位取本地快照及目标/父级/上游事件，逐身份结清旧操作与新操作并检查禁止副作用；合同缺失时保持 deferred。
  - id: S-BINDING-PROOF
    requirement: OPEN-BINDING-01
    checkpoint: CK-BINDING
    status: deferred
    reason: 当前缺少 public-9b0eeb0a5 / DefaultConfig 的原始生成闭包、实际宏和逐路父子连接原件。
    stimulus: 动态归因前，将当前 commit/config 的原始生成回执、RTL SHA、68 个端口、实际宏和五路父子连接逐项核对，并用旧基线 public-292ba8ef6 作负对照。
    expected: 只有当前 commit/config 的生成闭包、宏、端口与五路父子接线逐项一致才可关闭；旧路径、错误配置或交换任意两路必须被识别。
    oracle: baseline.json 只锁定对象和当前 RTL 指纹；生成与集成原件缺失，oracle 为 gap。
    completion: 静态核对生成指纹、配置、全部端口、实际宏与五路连接并可追溯到原件，不产生时钟采样或动态行为信用；原件缺失时保持 deferred。
  - id: S-BINDING-VARIANTS
    requirement: OPEN-BINDING-01
    checkpoint: CK-BINDING
    status: out-of-domain
    reason: 本次任务只授权 public-9b0eeb0a5 的 DefaultConfig 固定顶层切片，其他配置、历史版本和父级整机验证由各自负责人另立基线。
    stimulus: 对其他生成参数、历史父实例或不同 RTL 版本建立范围对照，不向当前 DUT 发射事务。
    expected: 其他变体不继承当前结论，且当前固定实例的绑定缺口仍保留。
    oracle: baseline.json 的固定对象与任务范围仅用于划界，不提供变体正确性判据。
    completion: 在范围表中登记变体、承接方和不可复用旧结论的原因，不授予当前运行或覆盖信用。
  - id: S-VERIFY-EVIDENCE
    requirement: OPEN-VERIFY-01
    checkpoint: CK-VERIFY
    status: deferred
    reason: 当前没有经批准的独立 oracle、当前受管构建、真实节点和同轮覆盖证据。
    stimulus: 取得独立合同后，为每类关键规则准备正确输入和可区分单项错误的对照，在真实 L2Cache 上执行定向与完整选择，并保留原始失败和不确定项。
    expected: 每项结果由独立判据和完整输出比较判定；错路、错沿、错宽、错身份和误终态能被对应负对照识别，实际比较和完成义务均须结清。
    oracle: 当前仅存在 inferred 局部刻画，缺少独立 oracle，oracle 为 gap。
    completion: 绑定当前 RTL、受管构建、实际种子、精确 nodeid、签名回执、波形和同轮覆盖，逐要求审查真实比较与残余；资料和执行证据缺失时保持 deferred。
```

## 覆盖追溯与后续执行

功能覆盖保留 8 个家族，场景标签只声明关联，不能代替真实观察、比较和完成义务：

| 覆盖家族 | 场景承接 |
| --- | --- |
| `COV-INGRESS` | `S-CLOCK-PHASE`、`S-INGRESS-HIT`、`S-INGRESS-MISS`、`S-INGRESS-ALL`。 |
| `COV-PAYLOAD` | `S-PAYLOAD-SINGLE`、`S-PAYLOAD-DOUBLE`、`S-PAYLOAD-HOLD`。 |
| `COV-DISPATCH` | `S-DISPATCH-EDGE`、`S-DISPATCH-59`、`S-DISPATCH-7F`、`S-DISPATCH-ALL`。 |
| `COV-ACK` | `S-ACK-OR`、`S-ACK-HISTORY`。 |
| `COV-RETURN` | `S-RETURN-OLD`、`S-RETURN-ALL`、`S-RETURN-HOLD`。 |
| `COV-EMPTY` | `S-EMPTY-HOLD`、`S-EMPTY-ZERO`。 |
| `COV-RESET` | `S-RESET-ASSERT`、`S-RESET-HIGH`、`S-RESET-RELEASE`、`S-INIT-ISOLATE`。 |
| `COV-NOACK` | `S-NOACK-OVERWRITE`、`S-NOACK-BREAK`。 |

后续实现时，测试只能声明场景关联；真实比较必须同时记录 reached、checked、独立判据、完成义务和禁止副作用。每个 active 场景至少有一个真实节点，节点必须来自当前 `ut_project` 的受管构建和本轮结果目录；旧 `previous_project` 节点不能作为当前证据。定向运行只更新受影响节点，完整运行发布前须核对本 DUT 全部适用场景。

## 退出与残余

本阶段只完成验证规格细化，不执行构建、冒烟或仿真，不把 `planned` 写成 `PASS`。后续受管运行必须保留真实 `FAIL`、`ERROR`、`XFAIL`、`SKIP` 和 `UNCERTAIN`，并按实际 nodeid、种子、构建、波形窗口和同轮覆盖归因。

当前残余保持如下：

- `OPEN-DOMAIN-01`：生产合法域、物理映射、地址与 BE 单位、双使能/越界处置及目标副作用未确认。
- `OPEN-HANDSHAKE-01`：接受、等待稳定、ack 归属、广播完成、释放、容量、等待和吞吐未确认。
- `OPEN-RESPONSE-01`：返回有效、身份、真零、错误、取消、重放和实际消费未确认。
- `OPEN-RESET-01`：冷启/在途复位序列、复位期许可、旧反馈隔离、旧操作终态和首个新消费未确认。
- `OPEN-BINDING-01`：当前 commit/config 的原始生成闭包、实际宏和五路父子绑定未确认。
- `OPEN-VERIFY-01`：独立 oracle 与当前受管动态签核尚未取得。
- `S-INIT-ISOLATE`：当前构建宏和首个稳定点的 initial 写者仍待实际观察；在未隔离前不能默认回读初值为零。

功能覆盖目标保持为所有正权重 cover group、point 和 cross 的默认 100%，不放宽分箱或删除难验行为。原生覆盖目标保持行不低于 99%、分支不低于 99%、toggle 不低于 90%，同时保留用户规定的原始行覆盖严格大于 60% 下限；所有零点须按当前构建、来源和精确选择器审查，未证明的必验 `gap` 不能因总比例达标而转为通过。上述残余未关闭时，报告只能交付如实结果，不能宣称整个 `l2_cache_pipeline` 已通过硬件验收。
