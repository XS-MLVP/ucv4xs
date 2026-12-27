
# sink_a 验证规格

## 范围、输入与责任边界

本规格绑定当前工程的 `dut: sink_a`、`top: SinkA` 和活动设计合同 [sink_a 设计规格](../design/sink_a.md)。当前输入盘点 [input_inventory.json](../../../manifest/sink_a.json) 为 `document_mode: derive` 且 `documents` 为空，因此没有启动时提供且未变化的独立协议、编码、地址布局、四态或父级消费文档。以下结构判据均标注为当前实现的候选刻画，不能升级为独立正确性证明；带 `OPEN-*` 的要求继续保持缺口或出域边界。

本规格只覆盖 `SinkA` 的 39 个物理端口和其即时组合叶级行为：A 入口由 A 生产者驱动，prefetch 入口由 prefetch 生产者驱动，task 出口由下游 `RequestBuffer.io_in` 接收。`io_task_valid && io_task_ready` 只表示当前叶级窗口的一次即时交付，不证明 RequestBuffer 之后的分配、合并、直通、重复判定、仲裁、响应或最终完成。`SinkA` 没有时钟、复位、存储、A 数据、字节掩码或 burst 拍号，因此本层证据不使用上升沿、跨窗保持状态或父级终态代替其硬件语义。

## 硬件事务语义与观察窗口

A 生产者向 `SinkA` 驱动 `io_a_valid` 与 `io_a_bits_*`，并从 `io_a_ready` 接收同窗响应。prefetch 生产者向 `SinkA` 驱动 `io_prefetchReq_valid` 与 `io_prefetchReq_bits_*`，并从 `io_prefetchReq_ready` 接收同窗响应。下游接收端驱动 `io_task_ready`，在 `io_task_valid` 有效时接收 `io_task_bits_*`。`SinkA` 由当前输入组合产生两路 ready、`io_task_valid` 和 15 个 task 字段；这是组合传播关系，不是时钟沿采样或寄存保持关系。

每个观察窗先冻结三路输入控制、A 原始载荷和 prefetch 原始载荷，等待组合结果稳定，再在同一个稳定采样点同时读取全部输入与输出。入口接受事实分别取 `io_a_valid && io_a_ready` 与 `io_prefetchReq_valid && io_prefetchReq_ready`；task 候选事实取 `io_task_valid`；task 交付事实取 `io_task_valid && io_task_ready`。仅 ready 或仅 valid 有效不产生入口或 task 事件。等待窗可比较当前候选但不核销交付；只有 task 握手窗核销一次交付。连续等待窗不重复记账，末尾显式无入口 valid 的空窗用于检查零额外事件和待办结清。

A 与 prefetch 在 `io_task_ready=0` 时可呈现有效候选但三路零握手。双 valid 时当前结构选择 A，prefetch 候选可被 A 抢占；A 退场后 prefetch 可重新成为候选。无入口 valid 时 `io_task_valid=0`，此时物理 `io_task_bits_*` 可能仍呈现 prefetch 分支值，但没有可消费事务，不参与有效载荷比较。以上均为结构响应描述，真实生产者是否可达、等待时是否允许保持、撤回或替换，以及服务上界仍由独立合同确认。

## 控制响应基准

下表以 `(io_a_valid, io_prefetchReq_valid, io_task_ready)` 为输入，列出当前候选结构下 `(io_a_ready, io_prefetchReq_ready, io_task_valid)` 与 `(A, prefetch, task)` 三处握手。它只用于二态结构刻画，不把当前方程反写为生产者义务。

| 输入 | 预期控制 | 当前 task 候选 | 同窗握手 |
| --- | --- | --- | --- |
| `000` | `000` | 空 | `000` |
| `001` | `110` | 空 | `000` |
| `010` | `001` | prefetch | `000` |
| `011` | `111` | prefetch | `011` |
| `100` | `001` | A | `000` |
| `101` | `101` | A | `101` |
| `110` | `001` | A | `000` |
| `111` | `101` | A | `101` |

## 判据来源、独立性与同源风险

| 适用范围 | 判据与适用范围 | 同源风险及残余 |
| --- | --- | --- |
| `CK-ARBITRATE`、`CK-COMB` | 使用预登记输入历史和上述控制响应基准，比较同窗两路 ready、task valid、候选来源及三处握手；对相同当前输入比较不同前史。 | 该基准由当前 RTL 推导，属于 characterization，不是独立协议合同。它能发现选路、优先级、握手记账和陈旧候选错误，但不能独立证明当前实现是唯一正确协议。 |
| `CK-A-MAP` | 根据预登记 A 输入与当前设计规格 A 映射列计算 15 个 task 字段，并在有效候选与握手窗逐字段比较；独立输入向量覆盖保留地址片段、直通字段、新增 `isKeyword`、常量字段和等待/交付。 | 映射来源与当前 RTL 同源，不能证明字段编码、地址布局或消费者语义正确；这些风险分别由 `OPEN-SEMANTICS-01` 与 `OPEN-A-ADDR-01` 保持。 |
| `CK-PF-MAP` | 根据预登记 prefetch 输入与当前设计规格 prefetch 映射列计算 15 个 task 字段，覆盖 tag/set 拼接、`needT` 展宽、`isKeyword` 清零、`pfSource` 分类及等待/交付。 | 映射来源与当前 RTL 同源，不能证明合法编码、`set[1:0]` 完整性或消费者语义；这些风险分别由 `OPEN-SEMANTICS-01` 与 `OPEN-PF-SET-01` 保持。 |
| `CK-A-ACCEPT`、`CK-A-WITHDRAW` | 没有本轮独立 A 协议文档；旧交付的精确 ICache Get 见证常量仍用于正式结构覆盖，保留原组、原 bins 和原阈值，但其依据在本轮仅记为 `inferred`，不建立 confirmed 接受判据。 | 正式采样只防止功能分母缩小，不证明当前基线生产者可达、编码合法或撤回/替换协议正确；`SA-A-ACCEPT-01`、`SA-A-WITHDRAW-01` 与 `OPEN-PROTOCOL-01` 保持未关闭。 |
| `CK-OPEN-*` | 没有独立地址、编码、四态或父级消费判据；涉及父级数据、拍序和最终完成的范围由对应父级承接。 | 不以叶端结构一致、DUT actual 或本轮自写文档替代独立 oracle；缺口不转为 PASS。 |

为反查同源错误，后续实现应把预登记输入、期望和实测快照分开保存，并设置代表性错误对照：反转双 valid 优先级、把零握手窗误记成接受、从 task actual 反推来源、交换 tag/set 拼接、误分类 `pfSource=8/9` 邻值、漏比较新增 `isKeyword`、把空窗物理载荷当事务，以及在等待窗重复核销交付。错误对照只证明检查器能拒绝该错误，不证明 RTL 语义独立性。

## 覆盖迁移与旧组分母保留

功能覆盖门禁继续采用每组、每点、每 cross 100% 的正权重目标；迁移不得把旧组改为 `capture=False`、用别名合并分母、删除旧 bin 或降低阈值。旧组、当前组与新增 `isKeyword` 覆盖均在正式运行中注册并采样。`CK-WAIT-EMPTY` 与 `CK-COMB` 分别实例化，但从每个已经完成比较和结清的稳定窗口同步采样。

| 旧 checkpoint / group | 当前 checkpoint / group | bin、cross 与采样处置 |
| --- | --- | --- |
| `CK-A-ACCEPT` / `sink_a.a_accept` | 同名保留 | 保留 4 个 `sample_class`、2 个 `identity_result` 和 4 个 `cross_sample_identity` bin；仅在 checker 完成历史比较和身份结清后，由保留的精确旧见证历史触发。本轮来源状态为 `inferred`，不关闭 `SA-A-ACCEPT-01`。 |
| `CK-A-WITHDRAW` / `sink_a.a_withdraw` | 同名保留 | 保留 2 个 `history_result` 和 2 个 `structural_history_result` bin；旧见证历史与结构撤换历史均正式采样。本轮来源状态为 `inferred`，不关闭 `SA-A-WITHDRAW-01`。 |
| `CK-ARBITRATE` / `sink_a.arbitrate` | 同名保留 | 保留 8 个 `control_cell`、5 个 `selected_result` 和 8 个 `cross_control_selected` bin，无删减。 |
| `CK-WAIT-EMPTY` / `sink_a.wait_empty` | 与 `CK-COMB` 并行保留 | 保留 7 个 `history_class` 和 2 个 `handshake_result` bin；旧 group 独立实例化，不再以别名指向新 group。 |
| 无独立旧组 | `CK-COMB` / `sink_a.comb` | 新增 checkpoint，保留同强度的 7 个 `history_class` 和 2 个 `handshake_result` bin，并与旧组逐窗同步采样。 |
| `CK-A-MAP` / `sink_a.a_map` | 同名扩展 | 保留旧 14 字段 bin 与 `all_14_fields_compared`；新增 `isKeyword`、`all_15_fields_compared`、`keyword_result` 0/1 和 4 个 `cross_keyword_window` bin。15 字段比较通过时同时命中旧 `all_14` 与新 `all_15`。 |
| `CK-PF-MAP` / `sink_a.prefetch_map` | 同名扩展 | 保留旧 14 字段 bin 与 `all_14_fields_compared`；新增 `isKeyword`、`all_15_fields_compared`、`is_keyword_zero` 和 2 个 `cross_keyword_window` bin。15 字段比较通过时同时命中旧 `all_14` 与新 `all_15`。 |

`CHECKPOINT_MIGRATION` 与覆盖模型校验同时核对上述 disposition；任何旧组退出正式 `FORMAL_GROUPS`、`CK-WAIT-EMPTY` 与新组对象相同、旧 `all_14_fields_compared` bin 缺失或迁移表与正式 group 集合不一致，模型校验即失败。

## 独立参考模型、自检样本与适用边界

本轮 `input_inventory.json` 的 `documents` 为空，因此没有可作为 `confirmed` 来源的协议条款。下表明确区分本地抽象性质、预登记身份账目与当前 RTL 同源的结构刻画；`public-9b0eeb0a5 / DefaultConfig` 是当前绑定，不把配置或端口形状本身升级为独立正确性依据。

| 对象 | 来源、版本与适用域 | 身份、单位与粒度 | 同源风险与待确认项 |
| --- | --- | --- | --- |
| `ABeatAcceptanceModel` 接受性质 | 本地抽象性质 `valid && ready`，来源状态为 `inferred`；仅用于一个稳定二态窗口的模型自检和账目交叉检查。 | 每次 `observe` 表示一个抽象 A beat；接受事实按当窗一位控制粒度计算。 | 没有独立协议文档确认采样相位、合法编码、撤回/替换或已开始 burst 义务；不得把模型自检当作 TileLink 合规证明。 |
| 预登记身份账目 | 身份由仿真前登记的 `Offer.uid`/窗口历史提供，来源状态为 `inferred`；适用于逐窗接受、重复与撤回后旧身份检查。 | 一个窗口至多登记一个 A 身份；UID 是输入侧抽象身份，不是物理端口字段。 | A 物理端口没有 UID；不得从 task actual 反推身份。未接受请求的保持、撤回和替换是否生产可达仍由 `SA-A-WITHDRAW-01` 保持 `open`。 |
| `SinkAChecker` 控制与字段投影 | 由当前 RTL 第 44 至 71 行及本规格结构表推导，属于 characterization；适用于当前二态组合叶块的逐窗结构比较。 | 每窗冻结 39 个物理端口，按一个 A/prefetch 候选、一个 task 候选及同窗握手核对。 | 与当前 RTL 同源，不能独立证明 A 优先策略、字段编码、`isKeyword` 语义、`A address[7:6]`、`prefetch set[1:0]`、四态传播或父级消费。 |
| 父级与四态结果域 | 无本轮独立来源，保持 `open`/`out-of-domain`。 | 父级按请求身份追踪至响应和终态；四态需在能保留 X/Z 的工具和明确相位采样。 | 当前模型不预测 RequestBuffer、RequestArb 或完成，也不覆盖四态；分别由 `OPEN-FOURSTATE-01`、`OPEN-CONSUMER-01` 与 `SC-PARENT-*` 承接。 |

实现位置与自检对照如下：

- `ut_project/model.py::ABeatAcceptanceModel` 只计算接受事实并维护预登记 UID 账目，不读取 actual task 生成预期，也不复制 SinkA 的选路算法。
- 正向控制覆盖 `valid/ready` 四种采样类、等待后单次接受、撤回零接受，以及替换为可区分身份后仅接受新身份。
- 负向规则覆盖 valid-only 误记接受（`premature-count`）、错把旧身份当新身份（`stale-identity`）、撤回后旧身份复活（`stale-after-withdrawal`）和同一身份重复接受（`duplicate-acceptance`）；`tests/test_env_history.py` 另以错交付 UID、错字段、错 `isKeyword` 位、102 位保持输入变更、缺窗、尾窗额外事件和未完成历史检验结构检查器。`isKeyword_mapping` 只验证 `echo_isKeyword -> isKeyword` 的逐位结构投影，不验证该标志的业务语义。
- 规范未定义的自由度不被模型固定：模型不预测 ready、优先级、字段映射、吞吐或响应上界；这些行为只在有当前结构刻画或后续独立合同的范围内分别检查。
- 新增 `echo_isKeyword -> isKeyword` 只进入结构字段映射与相应覆盖点；其业务含义仍由 `OPEN-SEMANTICS-01` 保持 `open`。模型自检不读取该映射，也不据此宣称语义正确。

## 行为等价类与结果域

行为族按当前输入选路、下游接受/阻塞、历史切换和字段映射划分；只有在同一观察域内预期和禁止副作用都相同的历史才合并。字段同值但已接受前史不同不自动合并，`isKeyword` 的 0/1、`pfSource` 的分类邻值和两个来源的字段映射也不合并。

| 行为族与检查点 | 合法前提与历史 | 等价类、结果域及区分点 | 状态 |
| --- | --- | --- | --- |
| A 入口接受 `CK-A-ACCEPT` | A 生产者合同待确认；前态和合法编码尚未定义。 | 采样、等待、恢复、已接受身份和系统义务。缺合同，无法区分合法保持、撤回与替换。 | `gap`，见 `SC-A-ACCEPT-HISTORY`。 |
| A 拒后历史 `CK-A-WITHDRAW` | 未接受 A 请求的保持、撤回、替换及 burst 首拍规则待确认。 | 等待身份零接受、撤回身份零接受、替换身份仅自身握手窗接受，以及已接受 burst 后续义务。 | `gap`，见 `SC-A-WITHDRAW-REPLACE`。 |
| 控制与选路 `CK-ARBITRATE` | 二态输入组合；生产可达性另属 `OPEN-PROTOCOL-01`。 | A-only、prefetch-only、双 valid 与下游阻塞/接受构成八格；结果域为无握手、仅 task 候选、A 同窗交付、prefetch 同窗交付。双 valid 且 ready 高时必须区分 A 优先、反向优先和双接受。 | `planned`，见 `SC-ARB-CONTROL-8GRID`。 |
| 组合呈现 `CK-COMB` | 输入在当前窗口稳定并完成组合传播；没有跨窗内部状态。 | 空窗、单路等待、相同当前输入在不同已接受前史后到达、prefetch 等待中 A 抢占、A 退场后恢复。结果域为当前候选、零握手等待和恢复后的唯一交付。 | `planned`，见 `SC-COMB-WAIT-HISTORY`、`SC-PF-PREEMPT-RESUME`、`SC-COMB-EMPTY-WINDOW`。 |
| A 字段映射 `CK-A-MAP` | A valid 高且输入二态稳定；字段语义合法性未确认。 | 地址保留片段、全部直通字段、`isKeyword=0/1`、`fromL2pft=0`、`cdpPfDepth=0`、等待与握手交付。错误算法可交换切片、漏透传或未隔离未选 prefetch。 | `planned`，见 `SC-A-TASK-MAP`。 |
| prefetch 字段映射 `CK-PF-MAP` | A valid 低且 prefetch valid 高，输入二态稳定；合法编码未确认。 | tag/set 拼接两侧、直通字段、`needT` 展宽、常量、`isKeyword=0`、`pfSource` 分类及等待/交付。错误算法可反转拼接、误置关键字或扩大 `fromL2pft` 分类。 | `planned`，见 `SC-PF-TASK-MAP`。 |
| 地址与 set 缺位 `CK-OPEN-A-ADDR`、`CK-OPEN-PF-SET` | 合法地址布局和消费者重构规则缺失。 | A `address[7:6]` 与 prefetch `set[1:0]` 是否必须区分、限制或重构。叶端结构不能关闭消费者语义。 | `gap`，见 `SC-OPEN-A-ADDRESS`、`SC-OPEN-PF-SET`。 |
| 父级协议 `CK-OPEN-PROTOCOL` | 真实生产者的并发、等待、撤回、替换、公平性和服务上界缺失。 | 叶端合法可达历史为 `gap`；已接受 A 首拍后的数据、掩码、拍序与终态由具备状态观察的父级承接，为 `out-of-domain`。 | `gap` / `out-of-domain`，见 `SC-OPEN-PROTOCOL-REACHABILITY`、`SC-PARENT-A-BURST`。 |
| 字段语义 `CK-OPEN-SEMANTICS` | 独立编码表和消费者语义缺失。 | opcode、param、size、用户字段、`isKeyword`、`fromL2pft`、`pfSource`、`needT`、深度和地址布局的正例、常量位与错误分类。 | `gap`，见 `SC-OPEN-ENCODING-SEMANTICS`。 |
| 四态 `CK-OPEN-FOURSTATE` | X/Z 许可、传播、屏蔽和采样相位缺失。 | 四态传播与屏蔽的结果域不能由二态执行覆盖。 | `gap`，见 `SC-OPEN-FOURSTATE`。 |
| 父级消费 `CK-OPEN-CONSUMER` | `RequestBuffer.io_in` 之后的路径与终态合同缺失。 | task 握手后的分配、合并、直通、重复处理、派发、响应和完成。 | `out-of-domain`，见 `SC-PARENT-CONSUMPTION`。 |

## 场景规格与区分样本

`SC-ARB-CONTROL-8GRID` 在固定前态下逐格驱动 `io_a_valid`、`io_prefetchReq_valid` 和 `io_task_ready` 的全部八种二态组合。A 与 prefetch 使用可区分的 `source`、`sourceId`、`reqSource` 和 `vaddr`，在组合稳定后的同一窗口检查六个控制信号、有效候选和三处握手。双 valid 且 `io_task_ready=1` 是区分 A 优先、反向优先和双接受的格子；`io_task_ready=0` 的格子必须区分“有效候选等待”和“已经交付”。最后以两路 valid 均低的空窗结清额外事件。

`SC-COMB-WAIT-HISTORY` 分别保持 A-only 与 prefetch-only 的有效输入并令 `io_task_ready=0`，然后在恢复 ready 的窗口核对一次同窗接受与 task 交付。相同当前输入还从不同前史到达：一是直接进入当前输入，二是前窗已有不同签名请求完成接受，再进入相同当前输入。预期控制与有效候选只由当前稳定输入决定；任何残留旧签名或跨窗保持状态都会在候选或交付字段上产生可区分差异。

`SC-PF-PREEMPT-RESUME` 先让 prefetch 生产者保持同一 P 的七字段 102 位并令 `io_task_ready=0`，随后加入可区分的 A 且继续保持下游阻塞。等待窗中候选应从 P 切到 A，而 P 的 `io_prefetchReq_valid` 与全部字段不变。下游 ready 恢复且 A valid 仍高时，仅 A 与 task 同窗各握手一次；A 退场后，P 在自身 ready 高的窗口与 task 同窗各握手一次。无 A 的对照路径中，同一 P 在下游 ready 恢复时直接接受。该场景区分等待锁住 P、抢占时误接受 P、恢复时丢失 P 或重复计数。

`SC-COMB-EMPTY-WINDOW` 在两路 valid 均低时分别令 `io_task_ready=0/1`，检查 `io_task_valid=0` 与三处零握手，并比较无跨窗待办。无有效 task 时物理载荷没有事务语义，故该结果域标为 `na`；控制与零握手仍为 `planned`。可以在无效 prefetch 载荷上做物理诊断，但不能把它登记成请求或交付。

`SC-A-TASK-MAP` 在 `io_a_valid=1`、prefetch 无效的条件下独立构造 A 输入。保留地址分别覆盖 `address[47:18]`、`address[17:8]`、`address[5:0]` 的全零、全一、边界单置位和交替样本；其他字段覆盖 0、全一及混合值，`io_a_bits_echo_isKeyword` 明确覆盖 0/1。有效 task 必须逐项形成：`set=address[17:8]`、`tag=address[47:18]`、`off=address[5:0]`、`alias=user_alias`、`vaddr=user_vaddr`、`isKeyword=echo_isKeyword`、`opcode/param/size/sourceId/corrupt/needHint/reqSource` 直通，`fromL2pft=0`、`cdpPfDepth=0`。`io_task_ready` 覆盖阻塞与交付，并改变无效 prefetch 载荷以确认未选路隔离。

`SC-PF-TASK-MAP` 在 `io_a_valid=0`、`io_prefetchReq_valid=1` 时独立构造 prefetch 输入。`tag[31:2]` 与 `tag[1:0]`、`set[9:2]` 分别覆盖边界与交替值，保证可区分拼接顺序；`vaddr`、`source`、`cdpPfDepth`、`needT` 覆盖 0、全一和混合值；`pfSource` 至少覆盖 `0`、`7`、`8`、`9`、`10`、`31`。有效 task 必须逐项形成：`set={tag[1:0], set[9:2]}`、`tag=tag[31:2]`、`off=0`、`alias=0`、`vaddr` 直通、`isKeyword=0`、`opcode=4'h5`、`param={2'h0, needT}`、`size=3'h6`、`sourceId=source`、`corrupt=0`、`fromL2pft=(pfSource==8 || pfSource==9)`、`needHint=0`、`cdpPfDepth` 直通、`reqSource=pfSource`。等待窗保持同一 P，字段变化只放在新的请求边界。

`SC-A-ACCEPT-HISTORY`、`SC-A-WITHDRAW-REPLACE` 及六个 `OPEN-*` 场景在 YAML 中保留可关闭条件。旧交付的精确 ICache Get 见证常量与结构撤换历史可用于正式 `CK-A-ACCEPT`、`CK-A-WITHDRAW` 覆盖并保留功能分母，但本轮没有这些独立文档，因此依据仅记为 `inferred`，场景仍保持 `gap`/`deferred`；它们不能因端口可被驱动、结构向量可比较或覆盖命中就转成 confirmed 协议验收。六个 `OPEN-*` 场景继续保持 `gap` 或 `out-of-domain`。

## 大空间抽样与禁止扩域

控制空间的 `(io_a_valid, io_prefetchReq_valid, io_task_ready)` 只有 8 格，采用全枚举。数据空间不追求全笛卡尔积：A/prefetch 字段先按输出映射切片定向，再选择高风险交叉，即“来源 × 下游 ready”、“地址或 tag/set 片段 × 选路”、“`isKeyword` 0/1 × 有效交付”、“`pfSource` 分类边界 × 选路”和“等待/恢复 × 来源抢占”。剩余宽字段由可复现的分层抽样补充，后续实现须记录种子、样本值和生成约束。

结构压力中的任意二态位型只用于端口域刻画，不证明生产者可达或编码合法。没有独立合同前，不构造双 valid 可达性结论、prefetch 背压撤换合法性、A burst 完整拍序、四态传播或父级消费终态。`io_task_valid=0` 时的物理载荷不纳入事务比较；结构字段错误对照不删除原正确样本，且不在本阶段登记实际 PASS/FAIL。

## 实现落位、完成义务与禁止副作用

后续实现阶段应在 env 中为 A、prefetch、task 构造不可变事务值，唯一驱动全部真实输入，并在组合稳定后的同一事件复制 39 个端口的实际值；在 model/checker 中按预登记输入历史计算候选、握手、字段和身份账目；在 coverage 中仅对已经完成对应比较与完成义务的同窗观测采样。以上是职责落位要求，具体文件与类名以实际实现为准，不把测试辅助 API 名当作硬件端口。

每个 active 结构场景的完成义务是：观察并比较全部声明的输入格或历史窗；对每次入口握手和 task 握手逐身份核销；确认 task 无效窗不产生事务；在末尾空窗确认零额外握手与零待核销交付。禁止副作用包括：不从 task actual 反推预期身份，不以实际 ready 自证 ready 回传，不把等待候选记成交付，不重复核销保持窗，不把无效物理载荷当请求，不把结构比较成功宣称为独立语义或父级完成。

## 结构化行为矩阵与场景

以下 `planned` 仅表示后续待执行计划，`gap`、`na` 和 `out-of-domain` 均保留真实范围边界，不表示 PASS。所有场景以 `io_*` 真实端口、稳定组合窗和同窗握手/候选/交付事件描述；动态执行与原始覆盖结论以签名运行回执为准，本矩阵本身不替代执行证据。

```yaml
kind: verification
dut: sink_a
behavior_matrix:
- scenario: SC-ARB-CONTROL-8GRID
  outcome: 两入口 valid 与 io_task_ready 的八格控制、A 优先、握手互斥和同窗 task 交付结构刻画
  status: planned
- scenario: SC-COMB-WAIT-HISTORY
  outcome: 单路有效等待、零握手及相同当前输入在不同前史后的即时组合一致性
  status: planned
- scenario: SC-PF-PREEMPT-RESUME
  outcome: prefetch 等待保持、A 抢占候选及恢复后的逐身份唯一交付
  status: planned
- scenario: SC-COMB-EMPTY-WINDOW
  outcome: 两入口空闲时不同 io_task_ready 下的控制、零握手和零额外交付
  status: planned
- scenario: SC-COMB-EMPTY-WINDOW
  outcome: io_task_valid 为低时的物理 task 载荷事务语义
  status: na
  reason: io_task_valid=0 的窗口没有可消费 task；物理载荷只能作结构诊断，不能登记为请求或交付。
- scenario: SC-A-TASK-MAP
  outcome: A 分支 15 个 task 字段、isKeyword 透传、保留地址片段、常量字段及等待/交付结构对照
  status: planned
- scenario: SC-PF-TASK-MAP
  outcome: prefetch 分支 15 个 task 字段、tag/set 拼接、needT 展宽、isKeyword 清零、pfSource 分类及等待/交付结构对照
  status: planned
- scenario: SC-A-ACCEPT-HISTORY
  outcome: A 合法采样、接受计数和已接受身份的系统义务
  status: gap
  reason: 缺启动时提供的独立 A 接口或 TileLink 合同，无法确认合法编码、采样点及接受后义务；需 A 生产者与协议负责人提供本地合同后补定向运行。
- scenario: SC-A-WITHDRAW-REPLACE
  outcome: 未接受 A 请求的保持、撤回、替换和已开始 burst 边界
  status: gap
  reason: 缺独立 A 协议合同，不能把当前端口压力视为合法历史或定义零接受与替换身份判据；需合同确认后构造成对历史。
- scenario: SC-OPEN-A-ADDRESS
  outcome: A address[7:6] 的合法可变性、限制或消费者重构
  status: gap
  reason: A 生产者与地址消费者未提供合法位域、对齐、别名或重构合同；叶端没有替代观察路径。
- scenario: SC-OPEN-PF-SET
  outcome: prefetch set[1:0] 的合法可变性、限制或消费者索引重构
  status: gap
  reason: prefetch 生产者与消费者未提供 tag/set 布局和低位合同；叶端结构拼接不能证明索引或地址完整。
- scenario: SC-OPEN-PROTOCOL-REACHABILITY
  outcome: 真实生产可达性、双 valid、prefetch 等待规则、公平性和等待上界
  status: gap
  reason: 缺当前基线接口协议、两路生产者可达性、prefetch 规范和父级服务假设；需各负责人提供本地合同。
- scenario: SC-OPEN-ENCODING-SEMANTICS
  outcome: 自定义编码、常量、isKeyword、needT、来源分类和地址字段的消费者语义
  status: gap
  reason: 缺独立编码表和消费者解释合同；结构映射即使一致也不能关闭语义缺口。
- scenario: SC-OPEN-FOURSTATE
  outcome: X/Z 输入的许可、传播、屏蔽、收敛和有效采样
  status: gap
  reason: 缺独立四态合同及保留 X/Z 的观察执行证据；二态结构运行不能覆盖。
- scenario: SC-PARENT-A-BURST
  outcome: A 已接受首拍后的数据、字节掩码、拍序、不可交织和消息完成
  status: out-of-domain
  reason: SinkA 叶端缺 A 数据、mask、拍号和跨窗状态；具备数据路径和 burst 状态的父级承接并提供逐拍终态证据。
- scenario: SC-PARENT-CONSUMPTION
  outcome: task 握手后 RequestBuffer 的分配、合并、直通、重复处理、RequestArb 派发、响应和最终完成
  status: out-of-domain
  reason: SinkA 只观察到 RequestBuffer.io_in 即时握手；父级负责人需提供各路径独立合同和逐身份终态证据。
scenarios:
- id: SC-ARB-CONTROL-8GRID
  requirement: SA-ARBITRATE-01
  stimulus: A 生产者驱动 io_a_valid 与可区分的 io_a_bits_*，prefetch 生产者驱动 io_prefetchReq_valid 与可区分的 io_prefetchReq_bits_*，下游接收端驱动 io_task_ready；在固定前态下逐格遍历三者的八种二态组合，并在组合收敛后的同一稳定采样窗冻结全部控制与载荷。
  expected: 八格分别符合正文控制响应基准：io_a_ready 与 io_prefetchReq_ready 只按当前控制回传，io_task_valid 表示当前候选；双 valid 时只选择 A，io_task_ready=0
    时三处零握手，io_task_ready=1 时仅 A 或 prefetch 的选中源与 task 各握手一次。
  oracle: 预登记输入历史与活动设计规格控制响应基准；该判据是从当前 RTL 推导的结构 characterization，不是独立协议合同，存在 RTL 同源风险。
  completion: 逐窗比较六个控制信号、有效候选和三处握手；每个入口接受与同窗 task 交付逐身份核销一次，末尾双 valid 低的空窗检查零额外事件。
  status: active
- id: SC-COMB-WAIT-HISTORY
  requirement: SA-COMB-01
  stimulus: 分别仅令 io_a_valid=1 或 io_prefetchReq_valid=1 并由生产者保持当前有效载荷，下游先令 io_task_ready=0；随后恢复 io_task_ready=1。相同当前输入分别从直接到达和从一个不同签名请求已接受的前窗到达，每次在稳定组合窗采样。
  expected: 阻塞窗呈现当前来源的有效 task 候选且三处零握手；恢复窗只产生当前来源的一次入口接受与 task 交付。相同当前输入在不同前史后得到相同的控制、候选来源和有效 task 字段，不残留旧身份。
  oracle: 预登记当前输入、前史和活动设计规格即时组合关系；这是二态结构刻画，same-source risk 来自当前 RTL，不证明真实生产者历史合法。
  completion: 对直接到达和前史到达路径逐窗比较控制、候选和字段，核对每次实际入口握手与同窗 task 交付，末尾空窗确认无残留候选或待核销交付。
  status: active
- id: SC-PF-PREEMPT-RESUME
  requirement: SA-COMB-01
  stimulus: prefetch 生产者从首次呈现 P 到本路实际接受保持 io_prefetchReq_valid=1 和全部七字段 102 位不变；下游先令 io_task_ready=0，随后加入可区分的 A，再令 io_task_ready=1
    并在 A 接受后退场，最后让 P 接受。另执行无 A 的相同 P 与 ready 恢复对照。
  expected: P 等待窗中候选为 P 且三处零握手；A 加入后候选切为 A，下游恢复且 A 仍有效时仅 A 与 task 各握手一次；A 退场后 P 恢复候选并在 ready 高的窗口与 task 各握手一次。无 A 对照中 P 在
    ready 恢复时接受一次。
  oracle: 预登记 P/A 输入、下游 ready 历史和活动设计规格当前选路关系；这是二态结构刻画，same-source risk 来自当前 RTL，生产可达性与 prefetch 规范保持 OPEN。
  completion: 输入侧逐窗确认 P 的 valid 和 102 位在等待到接受期间不变；输出侧逐身份比较候选与交付并各核销一次，末尾空窗检查零额外握手和零待办。
  status: active
- id: SC-COMB-EMPTY-WINDOW
  requirement: SA-COMB-01
  stimulus: 两入口生产者令 io_a_valid=0、io_prefetchReq_valid=0，下游分别在两个独立稳定窗令 io_task_ready=0 与 1；可改变无效 prefetch 物理载荷，但不登记有效请求身份。
  expected: 两窗 io_task_valid 均为 0，io_a_ready、io_prefetchReq_ready 和 task 握手均不构成事务事件，三处实际握手为零；空窗物理 task 载荷无事务语义。
  oracle: 预登记空输入历史与活动设计规格控制响应基准；这是二态结构刻画，same-source risk 来自当前 RTL，不能把物理载荷当作独立合同结果。
  completion: 在两个采样点比较实际控制与三个零握手，确认无有效候选、无入口接受、无 task 交付且即时待办为空。
  status: active
- id: SC-A-TASK-MAP
  requirement: SA-A-MAP-01
  stimulus: 令 io_a_valid=1、io_prefetchReq_valid=0，A 生产者独立驱动 address[47:18]、address[17:8]、address[5:0] 的全零、全一、边界单置位和交替值，驱动各直通字段的
    0、全一和混合值，并覆盖 io_a_bits_echo_isKeyword=0/1；下游分别令 io_task_ready=0/1，并在 A 保持时改变无效 prefetch 载荷。
  expected: 有效 task 的 15 个字段符合 A 映射：set=address[17:8]、tag=address[47:18]、off=address[5:0]、alias=user_alias、vaddr=user_vaddr、isKeyword=echo_isKeyword、opcode/param/size/sourceId/corrupt/needHint/reqSource
    直通、fromL2pft=0、cdpPfDepth=0；未选 prefetch 载荷不影响有效 task。
  oracle: 预登记 A 字段和活动设计规格 A 映射列；这是从当前 RTL 推导的结构 characterization，same-source risk 不能证明字段编码、address[7:6] 消费者语义或消费者解释。
  completion: 在有效候选窗和实际 task 握手窗逐字段比较全部 15 个字段，逐身份核销每次 A 接受与同窗交付，确认阻塞窗零握手且末尾空窗无额外事件。
  status: active
- id: SC-PF-TASK-MAP
  requirement: SA-PF-MAP-01
  stimulus: 令 io_a_valid=0、io_prefetchReq_valid=1，prefetch 生产者独立驱动 tag[31:2]、tag[1:0]、set[9:2] 的全零、全一、边界单置位和交替值，覆盖 vaddr、source、cdpPfDepth、needT
    的边界与混合值，并使 pfSource 覆盖 0、7、8、9、10、31；下游分别令 io_task_ready=0/1，等待期间保持同一 P 的全部字段。
  expected: 有效 task 的 15 个字段符合 prefetch 映射：set={tag[1:0], set[9:2]}、tag=tag[31:2]、off=0、alias=0、vaddr 直通、isKeyword=0、opcode=4'h5、param={2'h0,
    needT}、size=3'h6、sourceId=source、corrupt=0、fromL2pft=(pfSource==8 || pfSource==9)、needHint=0、cdpPfDepth 直通、reqSource=pfSource；只有
    pfSource 8/9 置 fromL2pft。
  oracle: 预登记 prefetch 字段和活动设计规格 prefetch 映射列；这是从当前 RTL 推导的结构 characterization，same-source risk 不能证明合法编码、set[1:0] 完整性或分类语义。
  completion: 在有效候选窗和实际 task 握手窗逐字段比较全部 15 个字段；输入侧确认等待期间 P 的七字段未变，输出侧逐身份核销一次交付，末尾空窗无额外事件。
  status: active
- id: SC-A-ACCEPT-HISTORY
  requirement: SA-A-ACCEPT-01
  stimulus: 待独立 A 协议合同确认后，由真实 A 生产者按合同驱动 io_a_valid 与合法 io_a_bits_*，覆盖同窗接受、持续等待、恢复和允许的前态；当前不从二态端口压力构造该历史。
  expected: 按独立合同在明确稳定采样窗判定 io_a_valid && io_a_ready 的接受与逐身份义务，并区分 valid-only、ready-only、等待和实际接受；当前无独立依据，不能定义 confirmed 预期。
  oracle: 尚无独立 A 接口或协议合同；当前 RTL、端口宽度和本轮自写规格均不能作为 confirmed oracle。
  completion: 取得 A 生产者与协议负责人确认的本地合同后，执行合法历史并对账入口接受、task 即时交付和末尾零额外事件；当前保持未执行缺口。
  status: deferred
  reason: 缺独立 A 协议合同以确认合法编码、采样相位、撤回/保持规则和接受后义务；需外部合同到位后补定向运行。
- id: SC-A-WITHDRAW-REPLACE
  requirement: SA-A-WITHDRAW-01
  stimulus: 待 A 生产者与协议负责人确认未接受请求的保持、撤回、替换及已开始 burst 规则后，由真实生产者构造 X 等待后保持、撤回或替换为 Y 的合法窗口历史，并覆盖合同允许的 burst 边界。
  expected: 按独立合同区分等待身份零接受、撤回身份零接受、替换身份仅在自身实际握手窗接受，以及已接受请求的后续义务；当前不得把端口压力当作合法历史或预期。
  oracle: 尚无独立 A 协议合同；当前没有可用于关闭该要求的合法历史与零接受判据。
  completion: 取得合同后逐窗核对 A 原始身份、valid、ready、接受计数与同窗 task 事件，并对未接受和已接受身份分别结清；当前保持缺口。
  status: deferred
  reason: 缺未接受 A 请求保持、撤回、替换和已开始 burst 的独立协议条款；需生产者与协议负责人提供本地合同。
- id: SC-OPEN-A-ADDRESS
  requirement: OPEN-A-ADDR-01
  stimulus: 待 A 生产者与地址消费者提供合法地址布局、对齐、别名和重构合同后，构造能区分 address[7:6] 的合法 A 请求，或按合同给出该两位的合法限制证据。
  expected: 按独立地址合同判断消费者如何解释、限制或重构 address[7:6]；叶端相同 task 输出不能证明缺失两位的地址完整。
  oracle: 尚无独立 A 地址生产与消费合同；当前只有 RTL 切片结构，不能作为正确性 oracle。
  completion: 逐接受身份关联原 48 位 address、叶端即时 task 和父级消费者的实际索引或重构结果，或核对合同限制；当前保持缺口。
  status: deferred
  reason: A 生产者与地址消费者须提供合法位域、对齐、别名或重构合同；当前叶端无 address[7:6] 观察路径。
- id: SC-OPEN-PF-SET
  requirement: OPEN-PF-SET-01
  stimulus: 待 prefetch 生产者与地址消费者提供 tag/set 布局及 set[1:0] 合法域后，构造能区分低两位的合法 prefetch 请求，或按合同给出合法限制证据。
  expected: 按独立布局与消费合同判断 set[1:0] 是否被限制、区分或在父级重构；当前叶端拼接结果不能关闭该要求。
  oracle: 尚无独立 prefetch 地址布局与消费者索引合同；当前 RTL 结构不能作为正确性 oracle。
  completion: 逐接受身份关联原 tag/set、叶端交付字段和父级实际索引或重构结果，或核对合法限制；当前保持缺口。
  status: deferred
  reason: prefetch 生产者与地址消费者须提供 tag/set 布局、set[1:0] 合法域和消费合同；当前缺少独立来源。
- id: SC-OPEN-PROTOCOL-REACHABILITY
  requirement: OPEN-PROTOCOL-01
  stimulus: 待接口与两路生产者、父级服务负责人提供当前基线协议和可达性合同后，由真实生产者构造合同允许的并发、等待、撤回、替换及服务历史。
  expected: 按独立合同判断双 valid 可达性、prefetch 等待时保持或撤换、公平性和等待上界；当前二态结构压力不能证明生产可达。
  oracle: 尚无独立接口、生产者可达性与服务合同；结构响应表只支持叶端二态刻画，不覆盖合法协议与活性。
  completion: 逐身份关联真实生产者、SinkA 握手和 RequestBuffer 入端事件，核对合同内等待行为、允许历史与明确服务界限；当前保持缺口。
  status: deferred
  reason: 缺当前基线协议、两路生产者可达性、prefetch 规范、公平性和服务上界合同；需相关负责人补齐。
- id: SC-OPEN-ENCODING-SEMANTICS
  requirement: OPEN-SEMANTICS-01
  stimulus: 取得独立编码与消费规范后，由合法生产者构造 opcode、param、size、用户字段、isKeyword、fromL2pft、pfSource、needT、深度和地址布局的正例、边界及错误分类对照。
  expected: 按独立编码表和消费者语义逐字段判定常量、直通、分类与解释结果；仅与 RTL 结构映射一致不足以关闭该要求。
  oracle: 尚无独立字段编码、常量、分类和消费者语义合同；当前设计规格仅为候选结构描述。
  completion: 按实际握手身份关联输入字段、有效 task 和消费者解释结果，逐字段结清约定语义；当前保持缺口。
  status: deferred
  reason: 缺设计、接口与消费方确认的独立编码表和语义合同；结构向量即使比较满足也不能关闭。
- id: SC-OPEN-FOURSTATE
  requirement: OPEN-FOURSTATE-01
  stimulus: 待接口负责人确认 X/Z 许可和采样相位后，用能保留四态的工具由生产者施加允许的四态输入并观察入口与输出。
  expected: 按独立四态规则判定 X/Z 的传播、屏蔽、收敛、有效性和采样；二态执行结果不能覆盖该结果域。
  oracle: 尚无独立四态合同及保留 X/Z 的观察证据；二态结构基准不适用于该结果域。
  completion: 在明确四态采样相位记录输入、task 控制与载荷并逐项对账，确认所有允许传播和屏蔽行为；当前保持缺口。
  status: deferred
  reason: 缺独立四态规则和支持四态的观察执行证据；当前没有可关闭该场景的 oracle。
- id: SC-PARENT-A-BURST
  requirement: OPEN-PROTOCOL-01
  stimulus: 由具备 A 数据、字节掩码和 burst 状态的父级接口产生首拍已经接受的合法 burst，并在父级合同规定的后续拍上施加阻塞、恢复或取消。
  expected: 按独立父级协议与父级合同核对不可交织、控制稳定、数据与掩码、被拒拍不推进位置、拍序和消息终态。
  oracle: SinkA 叶端缺少 A 数据、mask、拍号和跨窗状态；需父级协议合同与真实父级状态证据，叶端结构 oracle 不适用。
  completion: 父级按请求身份追踪全部拍和终态，核销数据、mask、拍序与完成义务并检测丢失、重复或额外事件；当前由父级承接。
  status: out-of-domain
  reason: SinkA 只有组合元数据端口，无法观察已接受 A 首拍后的数据、mask、拍号和状态；具备状态的父级承接。
- id: SC-PARENT-CONSUMPTION
  requirement: OPEN-CONSUMER-01
  stimulus: 由父级在 RequestBuffer.io_in 接受 SinkA task 后，按独立消费者合同驱动各请求类别进入后续分配、合并、直通、重复处理、RequestArb 派发和响应路径。
  expected: 按父级合同逐身份核对路径选择、顺序、无丢失、无重复、响应内容和最终完成；SinkA 只负责当前叶级握手。
  oracle: 当前没有 RequestBuffer、RequestArb 和响应路径的独立父级合同与状态观察；叶端 oracle 不适用于该范围。
  completion: 父级将 RequestBuffer.io_in 接受身份追踪到对应终态，结清全部消费义务并检查额外或重复事件；当前由父级承接。
  status: out-of-domain
  reason: SinkA 观察止于 RequestBuffer.io_in 即时握手；后续分配、合并、派发、响应和终态超出本叶块端口与状态。
```

## 未分类项、残余与阶段结论

当前未分类或缺少独立来源的输入与结果包括：A 的合法编码和未接受请求撤换历史、prefetch 的生产可达性与背压规则、A `address[7:6]` 与 prefetch `set[1:0]` 的合法域和消费者重构、所有自定义字段语义、X/Z 四态规则、A 已开始 burst 的数据/掩码/拍序、以及 task 握手之后的 RequestBuffer 与 RequestArb 终态。这些内容分别由 `SC-A-ACCEPT-HISTORY`、`SC-A-WITHDRAW-REPLACE`、`SC-OPEN-PROTOCOL-REACHABILITY`、`SC-OPEN-A-ADDRESS`、`SC-OPEN-PF-SET`、`SC-OPEN-ENCODING-SEMANTICS`、`SC-OPEN-FOURSTATE`、`SC-PARENT-A-BURST` 和 `SC-PARENT-CONSUMPTION` 承接，不放入“其他”兜底。

本阶段只形成验证规格与场景矩阵。六个 active 场景均为待执行的二态结构刻画，其判据存在 RTL 同源风险；开放要求保持 `gap/deferred`，父级责任保持 `out-of-domain`。没有 confirmed 功能来源，没有动态 PASS/FAIL，也没有覆盖率或硬件验收结论；后续构建、执行、独立合同补齐和父级证据必须分别登记。
