
# queue 验证规格

本规格对应 `public-9b0eeb0a5 / DefaultConfig` 的 `l2/queue`（RTL top `Queue4_PrefetchTrain`）。规格建立边界、等价类、场景、事务 API 契约和未证明范围，不填写未执行的 `pass`/`fail`，也不把计划中的场景视为已经运行。当前启动输入 `document_mode=derive` 且 `documents={}`，没有独立接口或逐拍行为合同，因此九条可执行候选要求保持 `inferred`，六条合同要求保持 `open`。`previous_project` 仅用于参考候选场景，旧 `74 PASS / INCOMPLETE`、旧覆盖和旧收据均不能作为本轮证据。

## 范围与端口事务

本 DUT 的当前闭包只有 `Queue4_PrefetchTrain` 和四槽 `ram_4x95`。公开入口由 `clock`、高有效 `reset`、`io_enq_valid`、五字段 `io_enq_bits_{tag,set,needT,source,vaddr}`、11 个额外入口字段和 `io_deq_ready` 组成；公开出口只有 `io_deq_valid` 与五字段 `io_deq_bits_{tag,set,needT,source,vaddr}`。顶层没有公开的入口 `io_enq_ready`、接受或拒绝脉冲、占用、错误、完成回调、flush、replay 或参数接口。下文的“接纳”和“拒绝”均指候选输入历史模型的判断，不是可直接从 DUT 端口读到的信号。

- 生产者角色通过 `io_enq_valid=1` 和完整 `io_enq_bits_*` 在上升沿前稳定地提出一条记录。`io_enq_valid` 是沿采样提议；同一电平跨多个普通上升沿时逐沿形成提议。叶级没有公开入口 ready，某条提议是否被接纳必须由沿前输入历史、容量候选和随后完整公开出口序列间接对账。
- 消费者角色在普通上升沿前稳定驱动 `io_deq_ready`。只有沿前稳定的 `io_deq_valid=1` 与 `io_deq_ready=1` 共同构成一次出口握手；`io_deq_ready=0` 是保持电平，等待期间不得记消费。`io_deq_valid` 和有效五字段是逻辑或 RAM 状态变化后的组合传播结果，沿前快照、上升沿握手和沿后稳定快照必须分开。
- 五字段记录按 `(tag[31:0], set[9:0], needT, source[7:0], vaddr[43:0])` 记为完整 95 位向量。输入和输出均按原始位宽逐字段比较，不做业务重编码、单位换算或静默截位。无效出口时五字段没有独立清零或保持合同，只检查 `io_deq_valid=0` 且无握手。
- 正常初始化在 `reset=1` 且 `io_enq_valid=0`、`io_deq_ready=0` 时跨至少一个 `clock` 上升沿，然后在两个上升沿之间释放 `reset=0` 并等待稳定。除非场景明确要求复位边界，正常激励保持二值、宽度内且在采样窗口稳定。
- 除非隔离对照明确改变一个目标字段，11 个额外入口字段保持 0。它们是 `io_enq_bits_hit`、`io_enq_bits_prefetched`、`io_enq_bits_pfsource[3:0]`、`io_enq_bits_reqsource[4:0]`、`io_enq_bits_evict_tag[31:0]`、`io_enq_bits_evict_set[9:0]`、`io_enq_bits_cdp_vpn_train_valid`、`io_enq_bits_cdp_filter_train_hit`、`io_enq_bits_cdp_filter_train_evict`、`io_enq_bits_is_cdp_train`、`io_enq_bits_is_other_train`。当前顶层没有这些字段的叶级消费者或对应出口；合成位型只作为端口压力。
- “排空”指生产者保持 `io_enq_valid=0`、消费者保持 `io_deq_ready=1`，按输入历史中尚存记录数逐上升沿比较并结清，随后再观察一个就绪上升沿确认 `io_deq_valid=0`、无握手、无未结清记录。不得以槽号、内部指针或 RAM 内容替代输入顺序。

## 事务 API 契约与最小基础序列

公共事务入口位于 `env.QueueEnv`；测试只调用其公开方法并消费不可变结果，不直接读写下层物理引脚，也不在环境之外推进时钟。环境进入时取得该原生 DUT 的唯一输入所有权，退出时释放；嵌套或第二份环境尝试同时驱动同一 DUT 必须失败。

| 接口 | 明确语义 | 拒绝或禁止的边界 |
| --- | --- | --- |
| `Offer(uid, payload, extras)` / `Offer.from_fields(...)` | 表示一个完整入口提议。`uid` 标识本轮发射尝试，`payload` 必须按端口顺序给出五字段，`extras` 必须完整给出 11 个额外字段。 | 缺失字段、未知字段、非整数（含布尔值冒充数据位）、位宽越界均报错；不得静默补零。静默 extras 基线必须显式传入 `ZERO_EXTRAS` 或将全部 extras 映射为零。 |
| `await env.step(offer=None, ready=False, idle_payload=None)` | 发射至多一个提议并只推进一个上升沿。`enq`/`offered_uid` 是本沿实际发射；`expected_accepted_uid`/`expected_rejected_uid` 是输入历史模型的准入分类，不是 DUT 反馈；`transfer`/`delivered_uid` 只在沿前握手和全字段比较成立后报告响应。 | `offer` 必须是完整 `Offer` 或 `None`，`ready` 必须是布尔值；已有 UID 不得复用；`idle_payload` 仅能在无 `offer` 时改变无效入口数据位，不能冒充提议。复位不可借此接口暗改。 |
| `await env.set_reset(asserted)` | 仅在两个上升沿之间切换复位电平。断言立即核对逻辑取消并把所有在途 UID 记入 `cancelled_uids`；释放要求入口静默且不补造响应。 | 只接受与当前电平不同的布尔值；复位未释放时不得调用 `drain`；物理 RAM 副作用不属于本接口已证明范围。 |
| `await env.drain(limit=...)` | 最多发出 `limit` 个无新提议、若出口有效则就绪的响应沿；不会自动再发空沿，也不会代替 `finish`。 | `limit` 必须是非负整数，且不得在复位持稳时执行；预算不足时未结清 UID 继续保留并应由 `finish` 报出。 |
| `env.finish()` | 不推进时钟、不清复位、不补响应，只对模型与 checker 的 UID 台账作最终对账。 | 有未结清 UID 时失败且环境保持可继续结清；成功结清后为终态，后续 `step`、`set_reset`、`drain` 与再次 `finish` 均被拒绝。 |

后续基础 API 功能测试的最小合法空态序列固定为：从当前 fixture 复位释放后的空态开始，以 `ready=False` 提交一条完整提议 `A`（五字段固定、extras 显式全零），核对提交沿无消费、沿后首项为 `A`；下一沿保持 `ready=False` 等待，核对 `A` 保持且不追加；再下一沿无新提议、置 `ready=True`，核对沿前握手交付 `A`、沿后回空；随后再过一个 `ready=True` 空沿，核对无握手；最后调用 `finish()` 确认无未结清 UID。该链只调用上表公开事务 API，不直接操作物理引脚，也不在环境外额外 `Step`。

这条链的 expected 由固定输入位向量 `A`、沿表与输入历史容量规则独立给出，不读取实际出口反推答案；它不是自我一致性检查，也不依赖可选模型 fixture 是否启用。其规则等级仍为 `inferred`，不关闭 `Q-OPEN-ORACLE`。`A` 的组合仅证明满足当前端口的位宽编码和静默 extras 边界，尚不能证明真实 `Prefetcher` producer 会生成该位型；满态拒绝、复位期提议及 `idle_payload` 翻转均按叶级端口压力记录，其生产可达性继续由 `S-Q-DOMAIN`、`S-Q-FLOW-CONTRACT` 与 `S-Q-RESET-HELD` 承接。接口设施自检只证明准入、观察、独立 expected、分类与结清链路，不替代后续真实功能场景，也不计作 DUT 功能覆盖。

## 责任边界与未证明范围

| 层次或项目 | 本规格可规定的内容 | 不得据此越界声明 |
| --- | --- | --- |
| 叶级 `Queue4_PrefetchTrain` | 公开 `io_deq_valid`、五字段、`io_deq_ready` 握手及异步复位后的公开逻辑轨迹 | 内部 RAM 清除、父级集成、系统训练结果或独立 oracle 已确认 |
| 存储闭包 `ram_4x95` | 固定四槽结构解释了回绕样本的选择；不得把内部地址或内容当 expected | 物理 RAM 复位、保留、复位期写入及重合沿义务 |
| 两个 Prefetcher 实例 | `vbop_train_buf`、`pbop_train_buf` 的生产、消费、许可、reset 和系统结果由父级与接口合同承接 | 当前闭包不能确认实例适用性、真实字段编码、流控或系统行为 |
| 11 个额外入口字段 | 可在叶级做单变量配对压力，比较公开轨迹是否受其影响 | 不能证明上层不需要、应裁剪或如何消费这些字段 |
| 无效出口五字段 | 没有公开行为承诺，不比较其值 | 不能要求清零、保持或某固定值 |
| 当前来源状态 | 所有可执行规则都是 RTL 与旧候选资料推导出的 `inferred` 规则 | 测试 PASS 不能把 `inferred` 升级成 `confirmed` 或硬件验收通过 |

## 独立 oracle 与反对照设计

候选 oracle 是只接收输入历史和候选容量规则的软件 FIFO 列表。每沿先按沿前列表和候选容量计算预期有效、旧队首、接纳、拒绝与消费，再依据该沿输入更新列表；它不读取 DUT 的 `io_deq_valid`、内部 `io_enq_ready`、指针、RAM 地址或输出值来生成答案。五字段直接来自沿前保存的原始输入位向量，顺序身份来自输入侧序号和互异位型，不能从返回标签反推。所有这类 expected 仍标为 `inferred`，因为候选容量与逐拍规则尚无启动时提供的独立合同。

| 候选正确规则 | 代表性错误规则 | 能区分错误的固定样本 |
| --- | --- | --- |
| 空态提交沿 `io_deq_valid=0` 且不握手，首项最早下一上升沿消费 | 空同沿旁路，在提交沿直接有效或消费 | 空态 `io_deq_ready=1` 时提交 A，核对提交沿无握手、沿后可见、下一沿消费 |
| 非空同沿入出先交付旧首，新项进入队尾 | 优先交付新提议，或把新尾放到旧项之前 | 占用 1 时同时消费 A、提议 B，沿前握手必须为 A，沿后队首为 B |
| 满态按沿前状态拒绝同沿提议，即使 `io_deq_ready=1` 也只消费旧首 | 先释放容量再接纳同沿提议，或隐式缓存并重放 | 满态 A/B/C/D 上同时消费 A、提议 Y，后续有效轨迹必须无 Y |
| 满态消费后下一普通沿才可接纳新项 | 延迟释放容量，或覆盖仍有效旧项 | 满态消费 A 后下一沿消费 B 并提议 Z，最终序列为 A/B/C/D/Z |
| 五字段完整 95 位保存并在等待与握手时保持 | 截断高位、字段串位、交换字段或按业务语义重编码 | 每字段最高位单样本和五字段混合样本 |
| 11 个额外入口字段不影响叶级公开轨迹 | 错把额外字段拼入存储字或影响有效、队列顺序 | 同历史逐字段 0 与非零配对，公开 `io_deq_valid`、五字段和握手序列必须一致 |
| 复位在两个上升沿之间置高后立即令 `io_deq_valid=0` 并取消旧项 | 只在下一时钟同步清空，或保留旧项到释放后 | 非空历史中断言复位，在下一上升沿前稳定点必须已无效 |
| 复位持稳期间入口提议不泄漏到新纪元 | 在复位沿仍写入或推进逻辑，释放后交付复位期记录 | 相同前缀的静默与持稳提议配对，释放后只能交付新纪元 N |
| 四槽跨两轮回绕仍按输入顺序唯一交付并可回空 | 复用旧槽、丢项、重复、越序或结束后多交付 | 同一纪元两轮 A/B/C/D 与 E/F/G/H，重点核对 D、空沿、E |

后续实现必须保留成对正反对照：正对照采用空、等待、同沿交接和回绕的固定答案；负对照至少冻结上述错误预测变体，确认 checker 在首个差异相位拒绝。负对照只证明比较路径有区分性，不证明候选 oracle 已独立确认，也不替代真实 RTL 运行。

### 模型实现、状态与自检绑定

`ut_project/model.py::QueueModel` 的适用配置固定为 `DefaultConfig` 的叶级顶层 `Queue4_PrefetchTrain`，无运行时参数覆盖。模型只接收已发射的 `Offer` 历史、复位电平和本规格的候选容量/顺序规则；不读取 DUT 输出、内部指针或 RAM 内容。测试分配的 `uid` 只标识一次输入发射尝试，队内顺序始终来自提交顺序，不来自物理槽号或 UID 数值顺序。五字段按 `(tag[31:0], set[9:0], needT, source[7:0], vaddr[43:0])` 保留完整 95 位原始向量；11 个额外入口字段只作为输入来源核对信息，不进入逻辑容量或排序。

模型状态显式区分 `offered`、`accepted`、`rejected`、`completed`、`cancelled` 与按提交顺序排列的 `outstanding`；每个 `ExpectedEdge` 给出沿前/沿后逻辑队首、接纳、拒绝、完成、沿前占用数，`epoch` 仅在复位断言时进入新纪元。`checker.py::QueueChecker` 独立维护逐 UID 台账，核对沿前与沿后快照、同拍完成、接纳/拒绝分类、取消集合、重复/缺失完成和最终无未结清 UID；`finish()` 要求所有已接纳 UID 恰好进入完成或取消终态，且真实握手数等于完成数。

固定输入与可区分错误规则位于 `tests/test_queue_model.py`，标记为 `selftest` 与 `modelcheck`：覆盖空态无同沿旁路、等待/背压、同沿旧首与新尾、沿前满态拒绝及下一沿释放、四槽两轮回绕按提交顺序、五字段高位保真、11 个额外入口字段逐项隔离、复位仅取消仍在途 UID、复位持稳提议隔离、重复 UID、错字段/错序、重复或缺失完成、陈旧占用/队首以及取消集合错误。所有固定答案都由输入常量和本规格的候选规则手写构造，不由被测模型当前输出反推；错误规则在指定比较点被 `QueueMismatch` 或状态校验拒绝。

上述自检只验证模型与 checker 的可区分性，不执行真实 DUT 功能场景，不产生 DUT 功能覆盖或硬件通过信用。所有候选规则仍为 `inferred`，合成叶级压力不等于生产合法；`Q-OPEN-ORACLE`、`Q-OPEN-DOMAIN`、`Q-OPEN-FLOW`、`Q-OPEN-FIELDS`、`Q-OPEN-PARENT` 与 `Q-OPEN-RAM` 保持 `open`，不得由本自检关闭。

## 行为等价类与结果域

| 行为族 / 检查点 | 有限合法历史与关键结果域 | 合并或拆分依据 | 代表错误与区分点 | 关联场景与状态 |
| --- | --- | --- | --- | --- |
| `G-SAMPLE / C-SAMPLE` | 空且就绪、非空未就绪、非空就绪；沿前、上升沿、沿后三相位 | `io_deq_valid` 与 `io_deq_ready` 的握手组合决定消费，不能用单一电平代替 | 只看 ready 会在空沿误计，只看 valid 会在等待沿误计，沿后值冒充沿前会提前消费 | `S-Q-SAMPLE` active；独立握手合同为 gap |
| `G-FIELDS / C-FIELDS` | 零值、各字段低位、各字段最高位、多字段混合；有效等待与握手 | 字段位宽和位边界不同，需分别检查截断、串位与组合保真 | 最高位丢失或字段交换在单字段/混合样本出现差异 | `S-Q-FIELDS` active；业务语义由 `S-Q-FIELD-CONTRACT` 承接 |
| `G-FIELDS / C-ISOLATION` | 11 个额外字段逐个单变量配对，公开轨迹一致 | 各字段独立无读者，需逐项排除误拼入存储或控制路径 | 任一额外字段改变 `io_deq_valid`、队首或握手即破坏配对 | `S-Q-ISOLATION` active；上层消费由 `S-Q-FIELD-CONTRACT` 承接 |
| `G-EMPTY / C-EMPTY` | 复位释放空与排空空；空闲沿、提交沿、首项沿后可见、下一沿消费、额外空沿 | 空边界同时约束无同沿旁路与首项最早可见相位 | 空旁路、晚显现、重复或空态握手均可在不同相位区分 | `S-Q-EMPTY` active；独立无旁路条款为 gap |
| `G-FULL / C-FULL` | 满且未就绪提议；满且同拍就绪；释放容量后的下一沿；完整排空 | 沿前容量和同拍优先级改变是否接纳，必须在后续序列确认被拒项缺席 | 先出后入会泄漏 Y，延迟释放会漏 Z，覆盖会吞旧首 | `S-Q-FULL` active；生产许可由 `S-Q-FLOW-CONTRACT` 承接 |
| `G-MIDDLE / C-MIDDLE` | `n=1,2,3` 分别仅入、仅出、同沿入出 | `n=1` 区分首项可见相位，`n>=2` 区分余旧项与新尾相对顺序 | 新项旁路、丢写、丢读或新尾插到旧项前会产生固定序列差异 | `S-Q-MIDDLE` active；独立同沿规则为 gap |
| `G-STALL / C-STALL` | 等待 1 沿与多沿，分别不追加与追加至满，随后恢复就绪 | 等待时长和尾部写入是两个独立干扰源，需有限交叉 | 背压误推进改变队首，写干扰在追加组出现，恢复越过旧首 | `S-Q-STALL` active；系统等待上限由消费者承接 |
| `G-FIFO / C-FIFO` | 同一复位纪元两轮四槽复用，8 条互异记录全结清 | 两轮可区分首轮、回绕边界和第二轮，不以物理槽号为身份 | 旧槽复用、丢项、重复、越序或额外握手均改变固定八笔序列 | `S-Q-FIFO` active；独立唯一性与结束合同为 gap |
| `G-RESET / C-RESET` | 空、部分、满起点；静默断言、持稳沿、释放空沿、新项与持稳提议配对 | 异步立即取消与复位期隔离是两个独立结果域 | 同步清空会残留有效，持稳写入或旧纪元泄漏会交付额外项 | `S-Q-RESET`、`S-Q-RESET-HELD` active；物理 RAM 由 `S-Q-RAM` 承接 |
| `G-RESPONSIBILITY / C-ORACLE` | 独立来源盘点与逐要求确认 | 缺少独立 oracle 影响全部候选要求，不能由测试绿替代 | RTL、旧规格、旧收据或本轮自写文档被误当 confirmed | `S-Q-ORACLE` deferred |
| `G-FIELDS,G-FULL / C-DOMAIN` | 真实生产者编码、满时许可、复位期提议与稳定窗 | 当前只有端口压力和合成位型，不能标成生产可达 | 将未知域当合法会掩盖来源缺口，或将合成压力误报为系统功能 | `S-Q-DOMAIN` deferred |
| `G-FIELDS,G-RESPONSIBILITY / C-FIELD-CONTRACT` | 五字段业务语义、精度及 11 个额外字段上层保存/消费 | 叶级位保真不等于业务语义，额外字段无叶级出口 | 只测 95 位保真会遗漏上层字段裁剪或消费错误 | `S-Q-FIELD-CONTRACT` deferred |
| `G-FULL,G-RESPONSIBILITY / C-FLOW-CONTRACT` | 满、满且同拍出队、拒绝后的保持/重试/丢弃 | 叶级无公开 ready，生产者策略必须在父级观察 | 用候选拒绝规则虚构父级重试或丢弃责任 | `S-Q-FLOW-CONTRACT` deferred |
| `G-RESPONSIBILITY / C-PARENT` | `vbop_train_buf` 与 `pbop_train_buf` 实例、生产、消费、ready/reset | 两个实例可能不同，叶级无法证明父级连接和系统结果 | 单实例或叶级结果被误推到另一实例或整机 | `S-Q-PARENT` deferred；系统结果 `S-Q-PARENT-POLICY` out-of-domain |
| `G-RESET / C-RAM` | 复位期写入、复位与时钟重合、释放后物理槽保留 | RAM 无复位且不导出物理状态，公开逻辑清空不能证明物理义务 | 读 RAM 自证或把公开空态当成物理清零 | `S-Q-RAM` deferred |

矩阵不设“其他”兜底。端口没有错误、故障、重放或独立完成通道，因此不人为增加这些结果域；完成域采用真实 `io_deq_valid && io_deq_ready` 握手，并单列等待、拒绝、取消和恢复。无效出口五字段无行为承诺，归 `na`；训练算法、路由和跨模块系统结果归 `out-of-domain`，由父级消费端承接。

## 大空间选择与抽样理由

95 位五字段和 11 个额外字段的全部位组合是巨大空间，不要求全笛卡尔积。定向样本按“每个字段能暴露截断或串位、每个控制边界能暴露不同状态转移、每个关键交叉能区分代表性错误规则”选择：五字段覆盖零、各字段低位、各字段最高位和多字段混合；额外字段逐个做单变量配对；控制边界覆盖占用 `0/1/2/3/4`、`io_deq_ready` 的等待与恢复、满且同拍出队、`n=1/2/3` 的仅入/仅出/同沿入出、等待一沿与多沿、无追加与追加至满、空/部分/满复位和持稳提议；回绕用同纪元两轮八笔固定顺序，足以跨过第 4/5 笔槽复用。更长等待、更多回绕、多位联动和复杂交错仅在取得合法生产域与约束后做可复现抽样，不能替代上述确定性边界。当前未分类的大空间是两处 Prefetcher 的生产编码、字段关联、许可/重试与复位组合，由对应 deferred 场景承接。

## 场景与行为矩阵

以下 `planned` 仅表示计划中的候选比较，不表示已经执行或通过；`gap`、`na` 和 `out-of-domain` 均给出原因。场景中的 `active` 表示后续阶段应实现并真实运行；`deferred` 表示关闭条件尚缺；`out-of-domain` 表示由上层承接。

```yaml
kind: verification
dut: queue
behavior_matrix:
  - scenario: S-Q-SAMPLE
    outcome: "空且就绪无消费"
    status: planned
  - scenario: S-Q-SAMPLE
    outcome: "提交沿与沿后有效相位分离"
    status: planned
  - scenario: S-Q-SAMPLE
    outcome: "有效未就绪保持与恢复握手"
    status: planned
  - scenario: S-Q-SAMPLE
    outcome: "无效出口五字段固定值"
    status: na
    reason: "公开接口没有规定 io_deq_valid=0 时五字段必须清零、保持或取固定值；本场景只检查无握手。"
  - scenario: S-Q-SAMPLE
    outcome: "独立交接相位与有效保护合同"
    status: gap
    reason: "当前 V/R 采样规则仅为 inferred；生产者与消费者负责人需确认上升沿交接相位和有效字段保护窗。"
  - scenario: S-Q-FIELDS
    outcome: "零值与各字段低位保真"
    status: planned
  - scenario: S-Q-FIELDS
    outcome: "各字段最高位保真"
    status: planned
  - scenario: S-Q-FIELDS
    outcome: "多字段混合位型保真"
    status: planned
  - scenario: S-Q-FIELDS
    outcome: "字段业务编码与精度语义"
    status: gap
    reason: "叶级只能核对原始位向量；独立字段类型、单位、精度和合法编码未提供，由 S-Q-FIELD-CONTRACT 关闭。"
  - scenario: S-Q-ISOLATION
    outcome: "11 个额外字段逐项单变量配对"
    status: planned
  - scenario: S-Q-ISOLATION
    outcome: "11 个额外字段的逐位出口回读"
    status: na
    reason: "当前顶层没有对应输出，直接回读不适用；上层是否保存或消费由 S-Q-FIELD-CONTRACT 处置。"
  - scenario: S-Q-EMPTY
    outcome: "复位释放后空等与沿后首项"
    status: planned
  - scenario: S-Q-EMPTY
    outcome: "排空后空等与沿后首项"
    status: planned
  - scenario: S-Q-EMPTY
    outcome: "下一就绪上升沿唯一交付并回空"
    status: planned
  - scenario: S-Q-EMPTY
    outcome: "独立空边界与首项最早可见沿"
    status: gap
    reason: "当前无同沿旁路规则仅由 RTL 推导；接口负责人需确认空时提交与首项最早可消费相位。"
  - scenario: S-Q-FULL
    outcome: "满且未就绪拒绝并保持旧首"
    status: planned
  - scenario: S-Q-FULL
    outcome: "满且同拍就绪只消费旧首"
    status: planned
  - scenario: S-Q-FULL
    outcome: "容量释放后下一沿接纳并完整清算"
    status: planned
  - scenario: S-Q-FULL
    outcome: "独立满态同沿接纳优先级"
    status: gap
    reason: "候选规则拒绝满态同沿提议；接口负责人需确认沿前容量与同拍入出优先级，生产许可另由 S-Q-FLOW-CONTRACT 承接。"
  - scenario: S-Q-MIDDLE
    outcome: "占用 1、2、3 分别仅入"
    status: planned
  - scenario: S-Q-MIDDLE
    outcome: "占用 1、2、3 分别仅出"
    status: planned
  - scenario: S-Q-MIDDLE
    outcome: "占用 1、2、3 分别同沿入出"
    status: planned
  - scenario: S-Q-MIDDLE
    outcome: "独立同沿旧首与新尾时序"
    status: gap
    reason: "固定输入历史给出候选答案；接口负责人需确认同沿交付旧首、新项入尾及沿后首项可见性。"
  - scenario: S-Q-STALL
    outcome: "单沿等待且不追加，恢复旧首"
    status: planned
  - scenario: S-Q-STALL
    outcome: "多沿等待且不追加，恢复旧首"
    status: planned
  - scenario: S-Q-STALL
    outcome: "单沿等待且追加到满，恢复有序"
    status: planned
  - scenario: S-Q-STALL
    outcome: "多沿等待且追加到满，恢复有序"
    status: planned
  - scenario: S-Q-STALL
    outcome: "独立等待保持与系统等待上限"
    status: gap
    reason: "叶级只能在有限受控窗口观察保持；消费者负责人需确认五字段保持义务及上层是否允许无限等待。"
  - scenario: S-Q-FIFO
    outcome: "第一轮四笔并回空"
    status: planned
  - scenario: S-Q-FIFO
    outcome: "跨第 4、5 笔的四槽回绕边界"
    status: planned
  - scenario: S-Q-FIFO
    outcome: "两轮八笔全部唯一结清"
    status: planned
  - scenario: S-Q-FIFO
    outcome: "独立顺序、唯一性与完成合同"
    status: gap
    reason: "固定八笔轨迹核对候选 FIFO；接口负责人需确认顺序、唯一交付、有限排空和复位纪元边界。"
  - scenario: S-Q-RESET
    outcome: "空态两沿间断言与释放恢复"
    status: planned
  - scenario: S-Q-RESET
    outcome: "部分占用异步取消"
    status: planned
  - scenario: S-Q-RESET
    outcome: "满态异步取消"
    status: planned
  - scenario: S-Q-RESET
    outcome: "释放后空闲、首项沿后可见及唯一交付"
    status: planned
  - scenario: S-Q-RESET
    outcome: "空态旧项取消"
    status: na
    reason: "空态沿前没有在途记录可取消；该起点只检查保持无效和释放后恢复。"
  - scenario: S-Q-RESET
    outcome: "独立异步取消与释放合同"
    status: gap
    reason: "异步清逻辑与释放后重启仅为 inferred；父级复位源、释放窗和取消语义尚需独立确认。"
  - scenario: S-Q-RESET-HELD
    outcome: "复位持稳提议跨沿且无有效交付"
    status: planned
  - scenario: S-Q-RESET-HELD
    outcome: "静默配对与释放后新纪元恢复"
    status: planned
  - scenario: S-Q-RESET-HELD
    outcome: "复位期提议的生产合法性"
    status: gap
    reason: "当前持稳提议只作叶级端口压力；真实生产者是否允许在 reset=1 时保持 io_enq_valid 由 S-Q-DOMAIN 与 S-Q-RAM 确认。"
  - scenario: S-Q-ORACLE
    outcome: "启动输入独立合同与逐要求确认"
    status: gap
    reason: "input_inventory.json 记录 document_mode=derive、documents={}；缺少独立接口或行为合同，不能形成 confirmed oracle。"
  - scenario: S-Q-DOMAIN
    outcome: "真实生产编码、许可、稳定窗与复位期输入"
    status: gap
    reason: "缺少当前 commit 下两处 Prefetcher producer 赋值、许可和保持规则；合成位型不能升级为生产可达。"
  - scenario: S-Q-FIELD-CONTRACT
    outcome: "五字段业务语义、精度和消费者要求"
    status: gap
    reason: "缺少两实例生产类型、消费者路径和独立字段合同；叶级位保真不能证明业务语义。"
  - scenario: S-Q-FIELD-CONTRACT
    outcome: "11 个额外字段的保存、传递或裁剪"
    status: gap
    reason: "当前闭包无这些字段的叶级消费者或出口，需父级赋值与消费路径确认上层义务。"
  - scenario: S-Q-FLOW-CONTRACT
    outcome: "满态与同拍释放时的生产许可和反馈"
    status: gap
    reason: "顶层无公开入口 ready 或拒绝标记；需父级和 producer 合同定义许可、反馈和系统策略。"
  - scenario: S-Q-FLOW-CONTRACT
    outcome: "被拒提议的保持、重试、丢弃与承接"
    status: gap
    reason: "当前只能记录叶级端口压力，不能从被拒提议推断父级会保持、重试还是丢弃。"
  - scenario: S-Q-PARENT
    outcome: "vbop_train_buf 与 pbop_train_buf 的实际绑定"
    status: gap
    reason: "缺少锁定基线父级源码、两实例参数与接线、真实生产者和消费者路径。"
  - scenario: S-Q-PARENT
    outcome: "io_deq_ready 与 reset 的父级驱动"
    status: gap
    reason: "当前闭包没有父级就绪或复位驱动，无法确认系统级等待、取消与恢复时序。"
  - scenario: S-Q-PARENT-POLICY
    outcome: "训练预测、路由及跨模块系统结果"
    status: out-of-domain
    reason: "系统训练和路由由父级及真实消费者验证承接；本叶级只证明公开交接，不观察业务结果。"
  - scenario: S-Q-RAM
    outcome: "复位持稳写入与释放后物理槽保留"
    status: gap
    reason: "ram_4x95 没有复位分支且不导出物理状态；需设计负责人明确 RAM 是否承担物理清零、保留或禁写义务。"
  - scenario: S-Q-RAM
    outcome: "reset 与 clock 上升沿重合的物理副作用"
    status: gap
    reason: "当前只把常规复位断言和释放放在上升沿之间；重合沿的合法性和 RAM 写入后果没有独立合同。"
scenarios:
  - id: S-Q-SAMPLE
    requirement: Q-SAMPLE
    stimulus: "从复位释放后的空前态开始，生产者和消费者按固定沿表驱动。先保持 io_enq_valid=0、io_deq_ready=1 过一个普通上升沿，并在无效出口时改变 io_enq_bits_tag 但保持 io_deq_ready=1。下一沿由生产者在沿前稳定驱动 io_enq_valid=1 和 A 的完整五字段，消费者保持 io_deq_ready=1，跨该上升沿保持。随后撤销 io_enq_valid=0，消费者先令 io_deq_ready=0 过一沿，再恢复 io_deq_ready=1 过下一沿。"
    expected: "空闲沿沿前 io_deq_valid=0 且无握手；A 提交沿沿前仍无握手，沿后组合传播为 io_deq_valid=1 和 A 五字段；等待沿保持有效 A 且无握手；恢复沿恰消费 A，沿后回空。无效出口五字段不设期望值。"
    oracle: "输入控制时间表、输入侧保存的 A 完整五字段和候选沿前状态规则；inferred，不读取 DUT 内部或输出反推答案。"
    completion: "消费者在空闲、提交、等待、恢复四个上升沿分别记录沿前 io_deq_valid、io_deq_ready 与握手次数 0、0、0、1，并在提交沿后、等待沿前后和恢复沿比较有效 A 五字段；恢复后再给一个 io_deq_ready=1、io_enq_valid=0 的空沿，确认 io_deq_valid=0、无额外握手且无未结清记录。"
    status: active
  - id: S-Q-FIELDS
    requirement: Q-FIELDS
    stimulus: "每个样本从已知空态开始。生产者在沿前稳定驱动 io_enq_valid=1 和样本完整五字段，消费者保持 io_deq_ready=0；下一沿撤销 io_enq_valid，消费者保持 io_deq_ready=0 检查等待；再下一沿令 io_deq_ready=1 消费并回空，然后给额外空沿。样本为零元组、五字段各自低位为 1、四个多位字段分别仅最高位为 1、needT=1，以及多字段混合位型。合成位型标为叶级端口压力。"
    expected: "每个样本在提交沿后组合呈现 io_deq_valid=1 且 tag[31:0]、set[9:0]、needT、source[7:0]、vaddr[43:0] 与提交位向量逐位相同；等待期间保持，握手沿只交付一次同一五字段；无效出口不比较五字段。"
    oracle: "输入侧保存的固定完整位向量和字段边界；inferred。按端口位宽直接比较，不从输出标签推断字段，也不读取内部 RAM。"
    completion: "每个样本在提交沿前核对无握手，沿后比较全部 95 位；等待沿前后再次比较完整队首；恢复沿逐字段比较并确认一次握手，随后额外空沿确认 io_deq_valid=0、无额外握手。零值、各字段低高位和混合样本分别结清。"
    status: active
  - id: S-Q-ISOLATION
    requirement: Q-FIELDS-ISOLATION
    stimulus: "每个配对从相同复位释放空前态开始，沿号、clock、reset、io_enq_valid、io_deq_ready 和五字段历史完全一致。第一段 11 个额外入口字段全为 0；第二段仅把一个目标字段改为非零最大值：hit、prefetched、cdp_vpn_train_valid、cdp_filter_train_hit、cdp_filter_train_evict、is_cdp_train、is_other_train 从 0 到 1，pfsource[3:0] 从 0 到 4'hF，reqsource[4:0] 从 0 到 5'h1F，evict_tag[31:0] 从 0 到 32'hFFFFFFFF，evict_set[9:0] 从 0 到 10'h3FF。生产者在提交沿以 io_enq_valid=1 送 A，消费者保持 io_deq_ready=0；下一沿无提议并保持 io_deq_ready=0，再恢复 io_deq_ready=1 排空。"
    expected: "配对两段在相同沿号和相位的 io_deq_valid、有效 A 五字段、等待零握手和恢复后的唯一握手序列完全相同。任一额外字段改变叶级轨迹都构成差异。"
    oracle: "同一输入历史的单变量关系式对照加每段独立的 A 固定答案；inferred。额外字段值只来自输入快照，当前叶级无对应输出。"
    completion: "接收端先核对两段输入仅目标额外字段不同，再逐沿对齐沿前和沿后稳定快照，比较 io_deq_valid、五字段与握手事件；两段均在恢复沿各消费 A 一次，额外就绪空沿均无效无握手。11 个目标字段逐一完成配对。"
    status: active
  - id: S-Q-EMPTY
    requirement: Q-EMPTY
    stimulus: "分别从复位释放稳定空态和已排空空态开始。排空起点先在 io_deq_ready=0 时提交 B，再撤销 io_enq_valid、置 io_deq_ready=1 消费 B 并观察回空。随后两起点执行相同轨迹：消费者保持 io_deq_ready=1，生产者先 io_enq_valid=0 过空闲沿，再在下一沿沿前稳定提交 A（io_enq_valid=1、完整 A 五字段），沿后撤销 io_enq_valid，再保持 io_deq_ready=1 过下一上升沿和额外空沿。"
    expected: "空闲沿和 A 提交沿的沿前 io_deq_valid=0，均无握手；A 提交沿后组合传播为 io_deq_valid=1 与 A；首个后续就绪上升沿恰消费 A，下一沿回空且无握手。两种空前态一致。"
    oracle: "固定输入历史与候选无同沿旁路时间表；inferred，不以沿后输出反推提交沿握手。"
    completion: "消费者对每个起点记录空闲、提交、首次消费和额外空沿四个相位：提交沿无消费，提交沿后完整比较 A，首次消费沿比较并结清 A 一次，额外沿确认 io_deq_valid=0 和零握手。两个起点均无未结清记录。"
    status: active
  - id: S-Q-FULL
    requirement: Q-FULL
    stimulus: "从复位释放空态开始，在 io_deq_ready=0 时由生产者在连续四个上升沿分别以 io_enq_valid=1 提交互异 A、B、C、D，建立候选满态。下一沿仍保持 io_deq_ready=0，生产者以 io_enq_valid=1 提交 X。再下一沿沿前仍从满态出发，消费者令 io_deq_ready=1，生产者同时提交 Y。下一沿保持 io_deq_ready=1 并提交 Z。随后撤销 io_enq_valid，保持 io_deq_ready=1 排空。X、Y 是明确标注的满时端口压力。"
    expected: "X 沿 io_deq_valid=1、队首 A 且无握手；Y 沿只握手 A、沿后队首 B，Y 不进入历史；Z 沿沿前容量已为 3，握手 B 且沿后队首 C，Z 进入队尾。完整交付序列为 A、B、C、D、Z，X 与 Y 均不出现。"
    oracle: "输入历史列表、固定容量四的候选沿前容量规则及互异固定位型；inferred，不读取内部 ready 或指针。"
    completion: "消费者在 X 沿前后比较有效 A 且零握手；在 Y、Z 沿分别比较并结清 A、B，沿后比较 B、C；停送并保持 io_deq_ready=1 的后续三个上升沿结清 C、D、Z，额外沿确认 io_deq_valid=0、零握手、所有有效快照无 X 或 Y，且无未结清记录。"
    status: active
  - id: S-Q-MIDDLE
    requirement: Q-MIDDLE
    stimulus: "对 n=1、2、3 分别从已知空态在 io_deq_ready=0 时建立 A、A/B 或 A/B/C。每个 n 从相同前态分别执行三个独立分支：仅入分支沿前 io_enq_valid=1 提交 Z、io_deq_ready=0；仅出分支 io_enq_valid=0、io_deq_ready=1；同沿入出分支 io_enq_valid=1 提交 Z、io_deq_ready=1。分支控制与载荷跨上升沿稳定，随后 io_enq_valid=0、io_deq_ready=1 排空。"
    expected: "仅入沿无握手，沿后仍以 A 为首且 Z 位于旧项之后；仅出沿消费 A，沿后队首为 B（n>=2）或无效（n=1）；同沿入出沿消费旧首 A，沿后队首为 Z（n=1）或 B（n>=2），余旧项在 Z 之前且存活数保持 n。"
    oracle: "输入旧列表、独立提交项 Z 和沿前容量候选规则；inferred。每沿先由旧列表确定消费，再追加新尾，不从输出反推顺序。"
    completion: "每个 n 的每个分支在目标沿核对沿前有效、握手与沿后稳定队首；随后按仅入 n+1、仅出 n-1、同沿入出 n 的预期存活数排空，逐字段比较固定顺序并在额外就绪空沿确认无握手、无未结清记录。九个子组合全部结清。"
    status: active
  - id: S-Q-STALL
    requirement: Q-STALL
    stimulus: "四组均保持 io_deq_ready=0。单沿不追加组从仅 A 开始，下一沿 io_enq_valid=0 等待一沿；多沿不追加组从仅 A 开始，连续两沿 io_enq_valid=0 等待。单沿追加至满组从 A/B/C 开始，下一沿以 io_enq_valid=1 提交 D 后满。多沿追加至满组从 A/B 开始，连续两沿分别提交 C、D 后满。随后撤销 io_enq_valid 并将 io_deq_ready 置 1 排空。"
    expected: "四组每个 io_deq_ready=0 的稳定观察点均保持 io_deq_valid=1、队首 A 五字段且无握手。恢复 io_deq_ready=1 后首个握手仍交付 A；不追加组随后回空，追加至满组依次交付 B、C、D。"
    oracle: "固定首项 A、输入尾部顺序与候选等待保持规则；inferred。以受控有限窗口验证，不声称系统无限等待上限。"
    completion: "消费者在每个等待上升沿的沿前及沿后稳定点逐字段比较 V=1 与 A，记零握手；恢复沿比较并结清 A；保持 io_enq_valid=0、io_deq_ready=1 按组结清剩余记录，额外就绪空沿确认 io_deq_valid=0、零额外握手且无未结清记录。单沿/多沿与不追加/追加至满四种交叉全部完成。"
    status: active
  - id: S-Q-FIFO
    requirement: Q-FIFO
    stimulus: "同一复位纪元从空态开始，不插入 reset。第一轮在 io_deq_ready=0 时由生产者连续四个上升沿以 io_enq_valid=1 提交互异 A、B、C、D，随后撤销 io_enq_valid 并保持 io_deq_ready=1 跨四个上升沿排空并观察一个空沿。第二轮不复位，在 io_deq_ready=0 时以相同方式提交互异 E、F、G、H，再撤销 io_enq_valid 并保持 io_deq_ready=1 排空及观察额外空沿。"
    expected: "公开有效握手序列固定为 A、B、C、D、E、F、G、H，每条恰好一次且五字段逐位相同。第一轮回空后第二轮只呈现 E/F/G/H，跨第 4/5 笔槽复用时不得出现旧槽 D 或重复项。"
    oracle: "八个输入记录的固定提交顺序、互异完整位型和候选容量四 FIFO 规则；inferred，不以内部读写地址或 RAM 槽内容作为 expected。"
    completion: "消费者在两轮各四个就绪上升沿比较并结清固定队首，特别核对 D、轮间空沿和 E；最后额外就绪空沿确认 io_deq_valid=0、无额外握手，八个预测接纳项与八个匹配握手逐身份对账且无未结清记录。"
    status: active
  - id: S-Q-RESET
    requirement: Q-RESET
    stimulus: "分别建立空态、部分态 A/B 和满态 A/B/C/D，消费者保持 io_deq_ready=0、生产者保持 io_enq_valid=0。在两个普通上升沿之间把 reset 从 0 稳定置为 1，并保持到下一上升沿之前；在 reset=1 期间跨一个 clock 上升沿；再在两个上升沿之间释放 reset=0。释放后保持 io_enq_valid=0、io_deq_ready=1 过一个空闲上升沿，再以 io_enq_valid=1、io_deq_ready=1 提交新纪元 N，撤销提议后继续保持就绪并观察额外空沿。"
    expected: "空起点断言前后 io_deq_valid 保持 0；部分和满起点断言前有效 A，reset 置高稳定后、下一时钟沿前立即 io_deq_valid=0，旧未消费项逻辑取消。复位持稳沿和释放后空闲沿均无效且无握手；N 提交沿沿前无效、无握手，沿后有效并呈现 N，下一就绪上升沿唯一消费 N，旧项和释放后静默不产生额外交付。"
    oracle: "独立输入纪元列表、空/部分/满前态与候选两沿间异步逻辑取消规则；inferred。只观察公开有效、五字段与握手，不读取 RAM 内容作为答案。"
    completion: "每个起点在断言前、断言后稳定且未到下一上升沿、持稳沿、释放后空闲沿、N 提交沿和 N 消费沿逐相位比较；逐项登记旧纪元取消集合，确认 N 五字段完整且仅交付一次，额外空沿无握手。空起点的取消集合为空。"
    status: active
  - id: S-Q-RESET-HELD
    requirement: Q-RESET
    stimulus: "从相同 A/B 非空历史建立两段配对，消费者均保持 io_deq_ready=0，生产者先 io_enq_valid=0。在两沿间把 reset 置 1 并等待稳定。静默段在 reset=1 时保持 io_enq_valid=0；提议段在 reset=1 时于下一上升沿前沿稳定驱动 io_enq_valid=1 和 P 五字段，并跨一个完整上升沿保持，消费者保持 io_deq_ready=0。随后撤销 io_enq_valid，在两沿间释放 reset=0。两段均在释放后以 io_deq_ready=1 过空闲沿，再以 io_enq_valid=1 提交新纪元 N，撤销提议后继续就绪排空。"
    expected: "两段在 reset 持稳上升沿均 io_deq_valid=0、无握手；提议段的 P 在输入端真实跨沿，但不产生有效交付，静默与提议两段的释放后公开轨迹一致。释放后空闲沿无握手；N 提交沿无握手，沿后有效并呈现 N，下一就绪沿唯一消费 N，P 和旧 A/B 均不出现。"
    oracle: "相同输入前缀的关系式配对、独立 A/B/P/N 输入位型和候选复位隔离规则；inferred。P 仅作复位期端口压力，其生产合法性由 S-Q-DOMAIN 承接。"
    completion: "先核对两段输入仅在持稳沿的 io_enq_valid 与 P 五字段不同，再对齐比较持稳沿前后及释放后每个相位的 io_deq_valid、有效五字段和握手。两段旧 A/B 均取消，P 零有效交付，N 恰好消费一次，额外空沿无握手且无未结清记录。"
    status: active
  - id: S-Q-ORACLE
    requirement: Q-OPEN-ORACLE
    stimulus: "独立合同接入后，按该合同指定的输入域和采样窗，由生产者与消费者在真实 Queue 端口重复运行本规格的全部 active 场景；当前阶段先盘点启动输入并记录缺少的独立接口或行为文件。"
    expected: "每条 inferred 要求取得当前基线可定位、不可变、独立于待测 RTL、旧规格和本轮自写文档的条款及适用域；未取得前不产生 confirmed 或硬件通过结论。"
    oracle: "当前仅有 inputs/rtl、baseline.json、COVERAGE-POLICY.json、旧交付和本轮文档，均不能作为独立行为 oracle。"
    completion: "取得并审阅独立合同后，逐条绑定 Q-SAMPLE 至 Q-RESET 的确认状态；在此之前保留 inferred/open 和阻塞结论，测试通过不能替代来源确认。"
    status: deferred
    reason: "设计、接口或验证负责人需提供当前 commit 可引用的独立接口与逐拍行为合同；接入后重新盘点并复核受影响要求。"
  - id: S-Q-DOMAIN
    requirement: Q-OPEN-DOMAIN
    stimulus: "合同确认后，以两处真实 Prefetcher 生产者为对象，在 reset=0 或合同规定的复位期，从合法空或部分占用前态于 clock 上升沿前驱动 io_enq_valid 和实际 io_enq_bits_* 编码。消费者按合同驱动 io_deq_ready=0 或 1；具体允许位型、满时许可、跨沿保持、重试和复位期行为由合同给出。"
    expected: "区分生产可达样本、合法叶级端口压力与未知或非法域；每条真实提议具有独立许可和稳定依据，并按合同给出公开有效与消费轨迹。"
    oracle: "当前缺少两实例 producer 赋值、类型合法域、许可和稳定规则；设计 C-DOMAIN 只给出追溯入口。"
    completion: "在真实生产端逐沿记录 io_enq_valid、完整原始位向量、许可、reset 和 io_deq_ready，在消费者端记录 io_deq_valid 与握手；按合同确认发射合法性和终态。合同缺失时保持 gap，不把合成压力当系统功能。"
    status: deferred
    reason: "两处 Prefetcher 的生产编码、合法组合、满时许可、保持重试和复位期输入合同未提供；由设计与接口负责人关闭。"
  - id: S-Q-FIELD-CONTRACT
    requirement: Q-OPEN-FIELDS
    stimulus: "独立字段合同确认后，在两处真实 Prefetcher 实例从有容量的已知前态由生产者驱动合同给定 io_enq_bits_* 位型，消费者先在 io_deq_ready=0 观察组合有效五字段，再以 io_deq_ready=1 的上升沿接收。对 11 个额外字段同时追踪父级实际读者或非读者。"
    expected: "按合同核对五字段的业务编码、单位、精度、有效保护及接收值，并明确 11 个额外字段在上层应保存、传递、裁剪或忽略的义务。"
    oracle: "当前缺少两实例字段类型、消费者独立所需精度、业务编码及额外字段读者；叶级五字段位保真不能替代这些合同。"
    completion: "在真实生产提交沿、DUT 组合有效队首和消费者 V/R=1 接收沿关联五字段原始位向量；逐字段按合同语义和精度对账，对额外字段追到父级实际读写位置。无消费路径或独立语义时保持 gap。"
    status: deferred
    reason: "两实例生产类型、消费者路径和独立字段合同未提供；由设计、消费者与上层验证负责人确认。"
  - id: S-Q-FLOW-CONTRACT
    requirement: Q-OPEN-FLOW
    stimulus: "合同确认后，从两实例真实生产者与消费者的可达历史建立四项前态。在 reset=0 时由消费者分别保持 io_deq_ready=0 或于下一上升沿置 1，生产者在 io_enq_valid 上按真实许可驱动当前提议，并记录后续沿该提议保持、重试、替换或撤销；当前只规划 S-Q-FULL 的叶级压力轨迹。"
    expected: "独立定义满边界、满且同拍出队时生产许可、反馈是否可见、被拒提议由谁保持/重试/丢弃以及最终去向。"
    oracle: "当前缺少父级流控合同和生产者反馈路径；S-Q-FULL 的候选拒绝答案不定义父级义务。"
    completion: "在真实生产端逐沿记录提议身份、许可和后续动作，在消费者 V/R=1 上升沿记录交付；按原身份逐笔对账抑制、接纳、保持、重试、丢弃或切换，确认合同要求的终态。"
    status: deferred
    reason: "生产者负责人需提供满时许可、反馈、保持重试及最终承接规则；顶层无公开入口 ready 或拒绝脉冲。"
  - id: S-Q-PARENT
    requirement: Q-OPEN-PARENT
    stimulus: "锁定当前基线的 vbop_train_buf 和 pbop_train_buf 两处实例及父级连接后，分别从合同允许的已知前态由真实源在有效上升沿前驱动 io_enq_valid、五字段、io_deq_ready 和 reset；核对真实生产者、消费者、时钟相位和实例参数。"
    expected: "逐实例确认生产、消费、io_deq_ready、reset、实例适用性和系统结果承接，明确叶级五字段握手证据对父级义务的覆盖边界。"
    oracle: "当前只有实例定位和叶级闭包，缺少父级源码、实例参数、真实上下游接线和独立交接合同。"
    completion: "对每个实例从真实生产端沿前提议追到 DUT 组合 io_deq_valid 与五字段，再到真实消费者 V/R=1 上升沿接收，关联 reset、ready 和系统结果；任一链路或合同缺失则保持 gap。"
    status: deferred
    reason: "设计负责人需提供当前 commit 父级源码、两实例参数、上下游接线和系统结果责任。"
  - id: S-Q-PARENT-POLICY
    requirement: Q-OPEN-PARENT
    stimulus: "在叶级边界，从复位释放空态由代驱生产者提交 A，消费者保持 io_deq_ready=0，下一沿撤销 io_enq_valid 并置 io_deq_ready=1，在 V/R=1 上升沿接收 A。接收后的训练预测、路由和跨模块任务由真实父级消费者继续。"
    expected: "叶级交界仅预期 A 五字段恰好一次有效握手和随后空态；预测、路由和跨模块结果不在本 DUT 公开端口。"
    oracle: "设计责任边界与 C-PARENT；叶级可由输入 A 与 V/R 握手核对，系统结果需要父级真实输出和独立合同。"
    completion: "叶级消费者在接收沿比较 A 并确认一次握手，下一空沿确认 io_deq_valid=0 且无额外握手；系统结果由父级集成验证另行完成。"
    status: out-of-domain
    reason: "训练算法、路由与跨模块协作由父级及真实消费者负责，不属于 Queue4_PrefetchTrain 叶级公开输出范围。"
  - id: S-Q-RAM
    requirement: Q-OPEN-RAM
    stimulus: "取得独立物理存储合同后，按合同定义覆盖 reset=1 持稳时的 clock 上升沿、reset 与 clock 上升沿重合以及释放后的首写和读取；在合同允许时由生产者驱动 io_enq_valid 和五字段，消费者驱动 io_deq_ready。当前不把未知重合沿纳入已确认功能样本。"
    expected: "独立合同决定 RAM 是否要求禁写、清零、保留、覆盖或无需承担物理副作用；公开 io_deq_valid 与五字段只在合同规定范围内比较。"
    oracle: "ram_4x95 无 reset 分支且内部 Memory 未导出，当前没有物理存储义务或重合沿合法性依据；不得读取 Memory 自证。"
    completion: "设计负责人确认物理义务后，若存在则按合同在指定边界观察实际写使能、地址、数据和公开后果并独立对账；若确认无物理义务，记录公开逻辑如何遮蔽残留。未确认前保持 gap。"
    status: deferred
    reason: "设计负责人需明确复位期写入、reset/clock 重合和释放后 RAM 保留/清除是否属于接口义务。"
```

## 追溯与阶段边界

| Requirement | 行为族 | 场景 | 当前处置 | 依据等级 |
| --- | --- | --- | --- | --- |
| `Q-SAMPLE` | `G-SAMPLE` | `S-Q-SAMPLE` | active，待后续实现与执行 | inferred |
| `Q-FIELDS` | `G-FIELDS` | `S-Q-FIELDS` | active，待后续实现与执行 | inferred |
| `Q-FIELDS-ISOLATION` | `G-FIELDS` | `S-Q-ISOLATION` | active，待后续实现与执行 | inferred |
| `Q-EMPTY` | `G-EMPTY` | `S-Q-EMPTY` | active，待后续实现与执行 | inferred |
| `Q-FULL` | `G-FULL` | `S-Q-FULL` | active，待后续实现与执行 | inferred |
| `Q-MIDDLE` | `G-MIDDLE` | `S-Q-MIDDLE` | active，待后续实现与执行 | inferred |
| `Q-STALL` | `G-STALL` | `S-Q-STALL` | active，待后续实现与执行 | inferred |
| `Q-FIFO` | `G-FIFO` | `S-Q-FIFO` | active，待后续实现与执行 | inferred |
| `Q-RESET` | `G-RESET` | `S-Q-RESET`、`S-Q-RESET-HELD` | active，待后续实现与执行 | inferred |
| `Q-OPEN-ORACLE` | `G-RESPONSIBILITY` | `S-Q-ORACLE` | deferred，缺独立合同 | open |
| `Q-OPEN-DOMAIN` | `G-FIELDS`、`G-FULL` | `S-Q-DOMAIN` | deferred，缺 producer 合法域 | open |
| `Q-OPEN-FIELDS` | `G-FIELDS`、`G-RESPONSIBILITY` | `S-Q-FIELD-CONTRACT` | deferred，缺字段业务合同 | open |
| `Q-OPEN-FLOW` | `G-FULL`、`G-RESPONSIBILITY` | `S-Q-FLOW-CONTRACT` | deferred，缺父级流控合同 | open |
| `Q-OPEN-PARENT` | `G-RESPONSIBILITY` | `S-Q-PARENT`、`S-Q-PARENT-POLICY` | deferred 与 out-of-domain | open |
| `Q-OPEN-RAM` | `G-RESET` | `S-Q-RAM` | deferred，缺物理存储义务 | open |

本阶段所有场景均为计划、缺口或出域，没有已执行的功能 `pass`/`fail`。后续实现阶段应在既有六职责中落实输入历史模型、同拍监视、独立比较、完成义务和覆盖采样；覆盖实现应使行为族、结果域、场景 ID 与真实 collection 双向一致，并保留 `S-Q-ISOLATION` 的 `na` 项、`S-Q-SAMPLE` 的无效载荷 `na` 项及所有 deferred/out-of-domain 边界。约束随机只能补充大空间，不能替代固定边界和反对照，也不能把合成位型标成生产可达。

## 覆盖、退出与残余

- 后续功能覆盖按行为族和结果域保留正权重组、点与交叉，默认目标为 `100%`；不得删除难验分箱、降低目标或扩大豁免。
- 原生覆盖目标保持 `line 99%`、`branch 99%`、`toggle 90%`，用户附加的最终原始行覆盖率下限为严格大于 `60%`；后者不替代前者。
- 后续实现必须用真实受管构建和本工作区新结果目录运行，保留所有真实 `FAIL`、`ERROR`、`XFAIL`、`XPASS`、`SKIP`、`UNCERTAIN`、未运行项和未确认项。旧收据、旧包、旧覆盖和旧 `74 PASS` 不作本轮证据。
- 所有 active 场景必须在后续阶段实现并真实驱动、观察、比较和完成；覆盖命中或 selftest 通过不能替代 DUT 功能比较。
- 当前退出仅表示验证规格已覆盖 10 个行为族、15 条要求及对应结果域，不表示测试已实现、构建已通过、覆盖达标或硬件验收完成。由于 `Q-OPEN-ORACLE` 等六项仍为 open，最终硬件通过结论仍受独立合同缺失约束。
- 关闭顺序为：先取得独立 oracle 与生产域/字段/流控/父级/物理存储合同，再把受影响场景从 deferred 升级并接入真实观察；任何缺失都保持 `gap`/`deferred` 和 `INCOMPLETE`，不能仅登记残余就宣称目标达成。
