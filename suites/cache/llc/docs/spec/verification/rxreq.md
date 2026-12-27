# rxreq 验证规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `RXREQ` · [来源、回归与未命中桶](../../../manifest/rxreq.json)

仅用已核实生产来源的请求计入协议域。普通流量在固定切片的握手沿分配本地请求号，低九位按接受次数回绕。地址位 7 至 6 确定切片号。为避免随机初值导致启动相位漂移，在向 Picker 注册时钟前先驱动低电平。保留初始化阶段的两次非边沿比较。

本次比对完整的 RTL 闭包，排除生成器首行版本注释后未发现字节差异。旧收据仍归属原基线，当前证据来自新构建。

### 回归与阶段 32 的边界

复用 `task-000112` 最近签名全量的 79 个节点，增加 1 个定向节点。使用种子 1、单 worker 完整运行 80 例，得到 80 PASS。原始行命中 11/13（84.62%），功能覆盖率 84.9905%。原有功能组定义与零命中集合均保持一致。阶段 32 仍有 15 个未命中桶，`UT_FUNCTIONAL_COVERAGE_INCOMPLETE` 仍有效。资产验收只确认代码、规格和来源的一致性。

新用例在本地请求号 511 回绕前后组合阻塞、空闲、单字段变化、高位身份、地址高低边界和 size 与偏移相等的输入。对每个稳定拍检查输入保持、接受次数、输出映射与 ID。所有原始位型走独立诊断通道，不建立生产身份。

已核实的普通缓存路径按 64 字节对齐，size 为 6，off 为 0。因而地址位 5 置位及 size 等于 off 不能从该路径获得。高地址和三项身份最高位仍缺真实 RN0 路由见证。九项单字段对照还要求合法生产者在同一固定银行形成成对事务。MMIO、任意改位和未核实的重试流量均不作替代。

运行 `ucv run llc --dut rxreq --workers 1 --seed 1` 前，按主仓库流程完成原生构建。

## 原工程依据（task-000112）

以下保留原基线的合同、来源及结论边界。历史路径通过来源清单追溯。

本规格描述当前 DUT 闭包的计划验证范围。场景状态表示纳入方式，矩阵状态表示验证准备状态。planned 不是 PASS；没有后续同轮签名运行与逐笔比较证据时，不填写 pass/fail。

## 范围与证据等级

DUT 为 llc/rxreq 叶级 RXREQ，共 40 个导出端口。生产者经 RNXbar/Slice 驱动 `io_req_valid` 和 `io_req_bits_*` 并读取 `io_req_ready`，RequestBuffer 入端驱动 `io_task_ready` 并读取 `io_task_valid` 和 `io_task_bits_*`。叶级结果域为双端交接、无交接、组合字段观察和本地编号状态。父级出队、派发、响应消费与释放须在相应观察点另行核对。

13 项要求、15 个检查点均在下文双向追溯。唯一 confirmed 要求是同一笔已接受且 TxnID 适用请求的外部 TgtID、SrcID、TxnID 透传。握手、地址、属性、编号与复位的七项 inferred 要求使用捕获 RTL 的候选关系，预期值来自独立刺激或事件账。五项 OPEN 保留责任与关闭条件。

## RX-CHI-ID 的单笔普通请求见证

以下保留第 4 阶段接受的精确单笔向量及其独立见证。适用基线为 `public-292ba8ef6 / DefaultConfig`，XiangShan `292ba8ef6aa8095595a480d08030cbfbd1947259`、XSCache `a041f0750e8aa2a831298977e3fac3fbdde7c93b`，固定 slice 0 / bank 0。另见下文同基线的相邻两笔计划。

| RXREQ 入口字段 | 值 | RXREQ 入口字段 | 值 | RXREQ 入口字段 | 值 |
| --- | --- | --- | --- | --- | --- |
| `tgtID` | `0x002` | `srcID` | `0x000` | `txnID` | `0x000` |
| `opcode` | `0x26`（ReadNotSharedDirty） | `size` | `6`（64 字节） | `addr` | `0x000080000000` |
| `allowRetry` | `1` | `order` | `0` | `pCrdType` | `0` |
| `memAttr_allocate` | `1` | `memAttr_cacheable` | `1` | `memAttr_device` | `0` |
| `memAttr_ewa` | `1` | `snpAttr` | `1` | `expCompAck` | `1` |

生产捕获中，实际 L2Top 生产者在目录就绪后从空历史接受一笔冷、64 字节对齐、可缓存且无排他权限的 Get。种子 1 的 `build-20261207T071716Z-490650fe` 中，只有生产端 slice 0 MSHR 0 在 2129 ps 分配，2131 ps 转为有效，2135 ps 出现唯一一次 TX REQ valid。原始 flit 为 `0x803a04000080000000c9800000000000000e`。见 [review.md](../../../manifest/rxreq.json)、[allocation.log](../../../manifest/rxreq.json) 和 [emit.json](../../../manifest/rxreq.json) 第 10564–10597 行。

独立接收回放按 `XSTop.sv:920–956,2631–2677` 的路由及发射接线只将 flit 的 TgtID 位 `[14:4]` 写为 2，得到 `0x803a04000080000000c9800000000000002e`。链路应答且信用可用后，RN0 在回放周期 5 发射一次。RNXbar 以地址 `[7:6]=0` 路由到 slice 0。周期 6 该 slice 的 RXREQ 与 `RequestBuffer_4` 入端各接受一次，15 个输入字段与上表一致。见[设计规格的定向输入见证](../design/rxreq.md#ck-chi-identity-定向输入见证)、[release-rtl.sha256](../../../manifest/rxreq.json) 和 [replay-run.log](../../../manifest/rxreq.json) 第 1–19 行。

两次实验由原始 flit 和 XSTop 路由切点关联。证据效力限于本向量的输入资格与首次缓冲入端见证。单笔受管 API 签名运行已在 results/20261211T061119Z-0ba64d33 完成，逐笔 Checker 比较、双端同沿接受和两拍静默尾窗均通过。连续流受管 API 也在同一运行中完成。正式覆盖仍按现有目标审阅，其他合法向量、生产历史与拓扑的证据缺口见下文矩阵。[witness.sha256](../../../manifest/rxreq.json)

### 第 9 阶段事务入口

后续定向用例在登记的原生 fixture 中构造 `ReadNotSharedDirtyWitness(uid=...)`，调用 `await env.offer(witness, ready=True)`，随后用 `await env.finish(observe_cycles=2)` 检查逐 UID 交付守恒和两拍 ready 高静默窗口。见证类型只接收测试 UID，锁定表中全部 15 个字段、生产支持及 TxnID 适用性，并登记基线、配置、slice、bank 和来源。Agent 在驱动前核对已初始化、复位低、bank 0、此前无任何带 payload 的驱动以及首笔 ready 高。此前任何带 payload 的普通、受控叶级或隔离驱动均结束该环境的空 payload 历史。叶级复位只重置局部状态，生产分配历史仍按见证限定。[事务类型](../../../manifest/rxreq.json) · [Agent](../../../manifest/rxreq.json)

通用 `RequestPayload` 要求恰好 15 个已命名字段，逐字段检查无符号整数类型与位宽。受控叶级场景用 `Request(uid, payload)` 检查固定 bank 的握手、等待和字段映射。它只取得叶级结构候选信用。背压返回 `None`，须保持原 UID 和全部字段，放行后由实际双端同沿接受产生该 UID 的不可变 `Handoff`。重复 UID 或 pending 未接受会分别触发入口或收尾检查。由调用者设置的两个布尔资格继续供隔离模型与 checker 自检使用，真实 agent 拒绝以普通 `Request` 的标记取得见证资格。跨 bank、未知位型和复位高电气观察沿用 `diagnostic` 及其门禁。该入口使用原 driver、Execution 和 Monitor。叶级终点为 RequestBuffer 入端，协议响应、派发、释放及外部 TxnID 复用留待父级取证。

## 普通连续请求见证与后续准入

`ordinary-chi-stream-20261211` 锁定同一基线与配置。直接见证的摘要已按 `SHA256SUMS` 复核，`rtl.sha256` 中 RXREQ 摘要与已接受输入一致。生产捕获让真实 L2Top 接收三笔已见证的冷取指 Get，真实 L2 MSHR 分配后连续发射完整 flit。FST 核对三个不同的在途槽在各自发射前生效，发射的上升沿为 tick 2135、2137、2139。捕获期间未返回响应或复用槽位。[见证说明](../../../manifest/rxreq.json) · [SHA256SUMS](../../../manifest/rxreq.json) · [RTL 摘要](../../../manifest/rxreq.json) · [生产 FST](../../../manifest/rxreq.json) · [FST 分配与发射核对第 1–4 行](../../../manifest/rxreq.json)

接收重放单独执行，由冻结 flit 及原 XSTop 路由连接到生产捕获。按 `XSTop.sv:920–956,2631–2677` 的路由与发射接线将 TgtID 设为 2。前两笔沿用单笔见证表其余字段，第二笔只改字节地址与外部 TxnID。下表的独立三元组由锁定的路由及冻结源请求给出。接收日志记录了原 OpenLLC 中实际 RXREQ 与 RequestBuffer 入端双端同沿接受。

| 字节地址 | 生产发射周期 / 接收周期 | 前两笔的 TgtID / SrcID / TxnID 期望 | 本 DUT 的后续计划 |
| --- | --- | --- | --- |
| `0x80000000` | 1056 / 8 | `(2, 0, 0)` | slice 0 首个测试 UID，地址位 8 clear，局部 reqID 候选 0 |
| `0x80000100` | 1057 / 9 | `(2, 0, 1)` | slice 0 下一沿的不同测试 UID，地址位 8 set，三个身份字段彼此可区分，局部 reqID 候选 1 |
| `0x80000040` | 1058 / 10 | — | slice 1，父级路由证据 |

两笔 slice 0 请求的三个身份最高位均为零。接收负对照只在接收重放时把第二笔的 TxnID 改为前一笔的 0，保持冻结期望和其他输入字段，在 slice 0 第二笔的 `txnID` 断言处停止。该结果支持接收侧检查的区分能力。合成模型自检另向 checker 注入错误 expected，保留正确的第二笔合成观察。正式覆盖由后续受管签名运行中实际完成的逐笔比较给出。[冻结生产流第 21–125 行](../../../manifest/rxreq.json) · [正向接收日志第 1–7 行](../../../manifest/rxreq.json) · [负向接收日志第 1–7 行](../../../manifest/rxreq.json)

连续流准入已由 tests/test_api.py::test_adjacent_ordinary_read_identity_stream 定向执行。入口锁定 slice 0 / bank 0，显式初始化并释放复位，从空 payload 历史开始，按上表顺序给出两笔完整固定字段和不同 UID。两个相邻上升沿均为 ready 高、reset 低，且两端各接受一次。测试未插入空闲沿、等待、复位或隔离驱动，Agent 也拒绝这些变体以及重复、乱序和第三笔。既有 driver、Monitor、checker、Handoff 和 finish(observe_cycles=2) 路径完成了顺序、字段、每笔交付和静默尾窗核对。

## 独立参考模型与性质

CK-CHI-IDENTITY 的期望取自启动时接受且未变的 CHI 身份合同（Arm IHI 0050E.b §2.5.1–2.5.2）及源端保存的不可变原事务快照。`model.chi_identity` 从该快照提取 11 位 TgtID、11 位 SrcID 和 12 位外部 TxnID 的完整无符号值。TgtID 标识目标，SrcID 标识来源，适用的 TxnID 关联该 SrcID 作用域内的在途事务。驱动分配独立测试 UID，用于匹配供给、接受与交付。预期仅使用源快照，DUT 输出、回放任务值和本地 reqID 不进入计算。[CHI 身份合同第 7–14 行](../../../manifest/rxreq.json)

显式复位结束且 `reset=0` 后，单元环境代 RNXbar/Slice 在沿前稳定驱动 `io_req_valid=1` 与全部 `io_req_bits_*`，代 RequestBuffer 入端稳定驱动 `io_task_ready=1`。Checker 在 Monitor 读取任务前从合格源事务准备期望。Monitor 在组合稳定后、上升沿前一次读取两端四个握手信号和完整字段。共同上升沿独立形成入口 `io_req_valid && io_req_ready` 和目标 `io_task_valid && io_task_ready` 两份 fire 账，并核对反向 ready 与正向 valid。两端同沿各真实 fire 后，按原事务 UID 比较沿前三字段，成功后记录一次叶级交付和相应覆盖。逐 UID 清点供给、接受、比较和交付，检查顺序并在有限静默窗口排除丢失、重复、额外交付、错绑以及未结清项。

握手、地址、命名属性、内部 reqID 和复位状态使用捕获 RTL 的候选关系。`task_fields` 将源端 48 位字节地址分解为 64 字节行内的字节偏移、行的 bank、set 索引和 tag，另用同一复位窗口中此前复位低且双端核对成立的叶级接受数计算局部编号。沿前取当前编号，接受后低九位取模 512 的后继，空闲或等待保持，离沿断言清零。两笔定向流只能提供局部 reqID 0/1 的候选对照。普通交接终点为 RequestBuffer 入端，父级出队、派发、响应消费、RetryAck、释放和可复用时刻须由各自合同和观察判定。

### 后续模型自检的固定样本

以下是后续模型和 checker 自检样本，三元组按 (TgtID, SrcID, TxnID) 排列。正例使用自检控制的资格和合成同沿 fire。各负例保留相同输入和观察相位，单独改变表中的规则。固定答案来自独立合同、冻结源字段和相应路由。

| 对照 | 输入与固定答案 | 错规则或不适用对照 | 预期 |
| --- | --- | --- | --- |
| 同笔完整身份 | UID 41 为 `(0x405, 0x627, 0x833)`，UID 42 为 `(0x18A, 0x294, 0x033)`，两笔各自返回原三元组 | 在自检的连续两个合成接受沿分别核对 UID 41、42 | 两笔分别比较成功并各交付一次。UID 41 三字段最高位均置位，两笔 TxnID 的低 11 位相同 |
| 交换目标和来源 | UID 41 的固定答案为 `(0x405, 0x627, 0x833)` | 交换 TgtID/SrcID 得 `(0x627, 0x405, 0x833)` | CK-CHI-IDENTITY 拒绝 |
| 分别截掉三个字段最高位 | UID 41 的完整三元组为 `(0x405, 0x627, 0x833)` | 每次只改一字段，对 TgtID 或 SrcID 用 `& 0x3FF` 得 `0x005` 或 `0x227`，对 TxnID 用 `& 0x7FF` 得 `0x033` | 每次均应由 CK-CHI-IDENTITY 拒绝，其他字段仍取固定正确值 |
| 错绑前一笔 UID | UID 42 的固定答案为 `(0x18A, 0x294, 0x033)` | UID 42 fire 时把 UID 41 的 `(0x405, 0x627, 0x833)` 当成预期 | CK-CHI-IDENTITY 在 UID 42 拒绝，UID 41 的正确交付仍成立 |
| 上一笔 TxnID 污染第二笔 | 合成 UID 51、52 依次使用前两笔冻结向量，固定答案分别为 `(2, 0, 0)`、`(2, 0, 1)` | 保留 UID 52 的 TgtID 和 SrcID，错误 expected 只把 TxnID 取为 UID 51 的 0 | UID 51 先正确交付，UID 52 的独立身份比较拒绝旧 TxnID，CHI checked 账无增量。恢复正确 expected 后 UID 52 交付并结清 |
| 资格或接受不成立 | 复用 UID 41 位型和字段答案 | 分别令生产支持或 TxnID 适用条件缺失，或令合格 offer 背压；对照复位高或隔离采样 | 均无独立身份比较与 CHI 覆盖信用；结构比较仍可执行。合格 offer 放行并实际交接后才比较身份 |

自检使用既有 `selftest` / `modelcheck` 分类和 `capture=False`。这些区分性样本只给模型和 checker 自检信用。PrefetchTgt 的 TxnID 按合同不适用，本配置是否支持该操作仍归 OPEN-DOMAIN-01。

## 等价类、合法边界与抽样

| 类别 | 要求与前态 | 定向样本和可区分错误 | 交叉与抽样理由 | 状态 |
| --- | --- | --- | --- | --- |
| 双端交接、空闲、等待、恢复 | P-ACCEPT、P-ACCEPT-WAIT。显式复位后，生产者沿前驱动 valid/payload，消费者驱动 ready | 00、01、10、11 分开观察。以双端握手和 UID 区分空闲误交付、背压误推进、丢失、重复和错序 | 两个已见证的 slice 0 相邻向量核对不同 UID 的顺序；单拍和多拍等待使用受控叶级历史，仍缺生产历史与合同 | active，叶级 inferred，见第 14.1 阶段定向证据 |
| 地址映射与重建 | P-ADDRESS。普通候选受实例固定 bank 约束 | 同笔 tag/set/bank/off 与反拼。普通两笔区分位 8 clear/set，位 5、20、21、47 的结构对照揭示边界错位或截断，位 6、7、全零、全一及四 bank 走隔离快照 | 固定 bank 是路由条件。其他合法地址位变化及其他实例叶级证据仍需补齐 | active，叶级 inferred，位 8 两值已定向比较，其余生产地址变化 gap |
| 外部 CHI 身份 | P-PAYLOAD-CHI-IDENTITY。固定 slice 0 / bank 0 的单笔或精确相邻两笔历史，TxnID 适用 | 精确 15 字段 ReadNotSharedDirty 按 UID 在双端同沿 fire 比较 11、11、12 位。自检区分换位、截位、错绑和前笔 TxnID 污染 | 两笔三个最高位均为零，第二笔三字段彼此可区分。合法最高位置位、各字段独立变化、其他历史与拓扑仍待证 | active，两种普通计划，所列其余范围 gap |
| 命名属性映射 | P-PAYLOAD。字段已知且沿前稳定 | 映射全部 11 个命名字段。定向向量 size=6、off=0，可区分 size 错从 off 派生。单字段变化与等值对照按合法域取样，未知组合隔离 | 单字段差异可揭示漏位、互换或常量化。已见证向量共用一组命名字段 | active，叶级 inferred，普通属性变化 gap |
| 接受编号及环回 | P-ID。显式复位后固定 bank，reset 低；历史按入口实际接受累积 | 候选第 512/513 笔沿前为 511/0；另插空闲和背压核对保持，以区分早增、晚增、按周期计数和不回绕 | 叶级编号验证可用固定 bank 的受控结构序列。合法生产环回及安全复用分别待证，跨 bank 仅隔离 | active，叶级 inferred；生产长历史 gap |
| 异步复位与恢复 | P-ID-RESET。以已核对的叶级接受建立非零低九位 | 离沿清零，高窗口有/无双端 fire 均保持零，释放不更新，首个恢复接受沿前/后 0/1 | 用前态和四类相位区分同步清零、优先级及释放误增。生产复位历史和旧 UID 终态归父级 | active，叶级 inferred；产品复位 gap |
| 复位高组合观察 | P-ID-RESET-INTERFACE。reset 稳定高后改变已知输入 | 比较电平、地址、属性、三身份物理字段与本地编号；另记同高沿，普通交付账无增量 | 组合传播与错误复位门控可区分。产品隔离和旧项处置由父级承接 | active，隔离电气观察 |
| 位型及覆盖辅助对照 | CK-BITPATTERN、CK-COVER-WRAP | 隔离组合快照区分漏位、互换和截断；环回仅关联已由 CK-ID 比较的 UID | 只保留与主场景不同的区分与采样义务，跨 bank、未知编码及诊断位型不计普通信用 | active，结构诊断或候选采样 |

各类优先选能改变观察的边界与历史。二值握手类全枚举，地址切片、身份最高位、size/off、异步复位相位及 511→0 按适用证据进行定向检查。背压及环回用连续与插空配对。合法域确认后可按字段独立变化及关键交叉抽样，约束随机或 pairwise 只补已定义的合法空间。

## OPEN 责任与关闭条件

| OPEN | 当前叶级观察 | 关闭条件与责任方 |
| --- | --- | --- |
| OPEN-DOMAIN-01 | 已见证单笔及精确相邻两笔普通向量及已捕获的叶级握手和字段映射 | OpenLLC 接口负责人和 CHI 请求者提供锁定基线的操作、地址、对齐、属性、身份分配、拓扑及异常规则。提供与各格对应的发射、路由和接受历史；以合法/非法对照观察父级规定处置 |
| OPEN-STABLE-01 | valid、完整 payload、ready 与双端事件 | RNXbar/生产者给出保持、撤回、复位例外和生效沿合同，并提交当前基线波形或已执行属性 |
| OPEN-REUSE-01 | 叶级 reqID 分配和缓冲入端见证 | RequestBuffer、RequestArb、响应消费和回收层分别提供独立生命周期合同及缓冲出队、派发、响应、释放与新项派发的逐 UID 证据 |
| OPEN-RESET-01 | 叶级计数清零和复位高组合电平 | 父级复位控制、Slice、RequestBuffer、RequestArb、请求者给出隔离、生效沿、旧项终态和新代际合同及同版本集成观察 |
| OPEN-EXEC-01 | 既存运行与失败各沿用原始记录；本阶段交付场景规格 | 叶级 ToffeeUT 后续完成真实运行、独立比较、逐 UID 完成义务、覆盖和必要波形。产品验收需同一最终 Checker 返回 ok=true 与 verification_status=PASS |

未确认合法的位型、跨 bank 扫描、故意破坏保持、复位高同高沿使用隔离诊断账。缺口按缺要求、缺样本、缺观察或有依据的不适用分别登记。

## 场景与行为矩阵

active 表示纳入后续执行范围，不表示已通过；deferred 表示依赖 OPEN 前提或外部观察；out-of-domain 表示明确不属于本轮产品域并指出承接方。矩阵 planned 表示计划项，gap 列出缺项及补法。实际执行与判定按场景引用第 14.1 阶段定向证据。

```yaml
kind: verification
dut: rxreq
behavior_matrix:
  - {scenario: RX-ACCEPT, outcome: 候选双端同沿一对一交接与顺序, status: planned}
  - {scenario: RX-ACCEPT, outcome: 生产见证的 slice 0 相邻双端接受与不同 UID 顺序, status: planned}
  - scenario: RX-ACCEPT
    outcome: 其他生产并发、连续和等待历史
    status: gap
    reason: 精确相邻两笔之外仍需 CHI 请求者与 RNXbar 提供合法发射及接受轨迹，归 OPEN-DOMAIN-01；等待合同归 OPEN-STABLE-01
  - {scenario: RX-WAIT, outcome: 候选空闲、单拍和多拍背压及放行原笔, status: planned}
  - {scenario: RX-ADDRESS, outcome: 固定 bank 候选分段与反拼及隔离边界检查, status: planned}
  - {scenario: RX-ADDRESS, outcome: 两笔 slice 0 普通请求的地址位 8 clear/set, status: planned}
  - scenario: RX-ADDRESS
    outcome: 其余合法地址边界、最高位及其他实例叶级样本
    status: gap
    reason: 两笔 slice 0 输入仅区分位 8；第三笔仅给 slice 1 父级路由依据，其他地址许可及对应各实例发射与接受需按 OPEN-DOMAIN-01 补齐
  - {scenario: RX-CHI-ID, outcome: 精确 15 字段 ReadNotSharedDirty 的同笔全宽外部身份比较, status: planned}
  - {scenario: RX-CHI-ID, outcome: 第二笔三字段彼此可区分及前两笔三个身份最高位 clear, status: planned}
  - scenario: RX-CHI-ID
    outcome: 合法普通向量的三个身份最高位置位
    status: gap
    reason: 已见证输入的三个最高位均为零；需 CHI 请求者与 OpenLLC 接口负责人提供锁定配置的节点编码、TxnID 分配范围及对应全字段发射和接受见证，归 OPEN-DOMAIN-01
  - scenario: RX-CHI-ID
    outcome: 合法普通向量的三个身份字段各自独立变化
    status: gap
    reason: 两笔的外部 TxnID 随字节地址共同变化，TgtID 和 SrcID 固定；需请求者与 OpenLLC 路由负责人提供支持域、分配及受控独立变化的合法发射和接受证据，归 OPEN-DOMAIN-01
  - scenario: RX-CHI-ID
    outcome: 其他普通生产历史及拓扑上的适用身份比较
    status: gap
    reason: 叶级计划限 RN0 到 OpenLLC NodeID 2 的 slice 0 单笔或精确相邻两笔；需请求者与集成负责人提供额外路由和生产发射及接收轨迹，等待与编号复用另归 OPEN-STABLE-01 和 OPEN-REUSE-01
  - scenario: RX-CHI-ID
    outcome: TxnID 合同不适用时的全宽 TxnID 判定
    status: na
    reason: 接受的 CHI 合同第 11–14 行限定 TxnID 适用请求；PrefetchTgt 等编码在本配置是否可达归 OPEN-DOMAIN-01
  - {scenario: RX-PAYLOAD, outcome: 候选属性映射及 size/off 独立性, status: planned}
  - scenario: RX-PAYLOAD
    outcome: 合法命名字段单项变化与 size/off 配对样本
    status: gap
    reason: 仅一组获证字段且 size 与 off 不同；需请求者和 OpenLLC 接口负责人提供支持编码、属性配对及真实生产/接收对照，归 OPEN-DOMAIN-01
  - {scenario: RX-LOCAL-ID, outcome: 候选接受历史编号及自然环回, status: planned}
  - scenario: RX-LOCAL-ID
    outcome: 合法生产长历史到达固定 bank 环回
    status: gap
    reason: 当前见证只给固定 bank 的起始历史，至少 513 笔的合法生产序列尚缺证据；需请求者给出可继续分配的完成/重试历史及 OpenLLC 接收轨迹，归 OPEN-DOMAIN-01；安全复用由父级按 OPEN-REUSE-01 补证
  - {scenario: RX-RESET, outcome: 候选异步清零优先级与恢复首笔, status: planned}
  - {scenario: RX-RESET-INTERFACE, outcome: 复位高组合电平及同高沿电气观察, status: planned}
  - scenario: RX-RESET-INTERFACE
    outcome: 从叶端同高沿判定父级产品交接或旧项终态
    status: out-of-domain
    reason: 单叶只暴露组合握手和本地计数。父级隔离与旧项终态由 RX-PARENT-RESET 承接，保持 gap
  - scenario: RX-REQUEST-DOMAIN
    outcome: 产品准入、拒绝或异常应答
    status: gap
    reason: 缺锁定配置合法域、异常处置合同、成对生产样本及父级观察；由 OpenLLC 接口负责人和 CHI 请求者提供
  - scenario: RX-ENV-HOLD
    outcome: 等待保持、撤回和复位例外
    status: gap
    reason: 缺 RNXbar/生产者的保持和允许撤回的独立合同、生效沿与当前基线证据；取得后逐沿核对完整 payload 和终态
  - scenario: RX-PARENT-REUSE
    outcome: 内部编号同号复用、派发与释放
    status: gap
    reason: 叶级无派发和释放观察；需 RequestBuffer、RequestArb、响应消费和回收层合同及合法逐笔跟踪
  - scenario: RX-PARENT-RESET
    outcome: 父级复位隔离、旧项终态和新代际
    status: gap
    reason: 缺父级复位控制、Slice、缓冲、仲裁和请求者的生效沿、隔离、旧项处置合同及同版本集成观察
  - scenario: RX-EXEC-EVIDENCE
    outcome: 当前签名原生运行、完成义务和覆盖证据
    status: gap
    reason: 生产捕获和接收见证仅支持输入资格；叶级 ToffeeUT 须补受管 API、完整必验范围签名原生运行及 Checker 复核
  - {scenario: RX-BITPATTERN, outcome: 隔离位型结构负对照, status: planned}
  - scenario: RX-BITPATTERN
    outcome: 跨 bank 或未知位型直接取得普通产品覆盖信用
    status: out-of-domain
    reason: 单叶常规路径由 RNXbar 固定 bank 路由；产品编码与地址合法性及异常处置归 RX-REQUEST-DOMAIN
  - {scenario: RX-COVER-WRAP, outcome: 已比较环回 UID 的连续及插空覆盖候选, status: planned}
scenarios:
  - id: RX-ACCEPT
    requirement: P-ACCEPT
    checkpoint: CK-ACCEPT
    stimulus: 请求生产者在 reset 低且沿前稳定驱动 io_req_valid 和完整 io_req_bits_*，任务消费者同时驱动 io_task_ready；安排 00、01、10、11。上文精确相邻两笔见证用于区分连续不同 UID 的顺序；其他未见证历史沿用叶级候选检查。
    expected: 分别核对反向 io_req_ready 和正向 io_task_valid；两端在共同 clock 上升沿各用本侧 valid && ready 记账。每个应交接沿恰一笔同 UID，空闲/等待零交接，禁止丢失、重复和错序。
    oracle: 独立驱动历史和双端事件账；直通和同沿规则为 RTL 派生 inferred 候选，产品接口时序待确认。
    completion: 沿前同拍采两端四个握手信号和有效字段，每沿与驱动意图对账；有限静默窗口内无额外交付，所供给、接受和交付的 UID 顺序一致且无未结清。
    status: active
  - id: RX-WAIT
    requirement: P-ACCEPT-WAIT
    checkpoint: CK-WAIT
    stimulus: 显式复位后 reset 低，生产者在沿前稳定给 io_req_valid 和完整 io_req_bits_*；任务消费者将 io_task_ready 拉低一拍或多拍后显式放行。另插入 io_req_valid 低的空闲沿。
    expected: 等待/空闲无双端交接且 reqID[8:0] 保持；放行后原 UID、原请求同沿交付一次，无提前计数、掉笔或重复。组合字段按当前输入另比。
    oracle: 源端快照、消费端就绪驱动和独立事件历史；候选计数关系为 inferred。暂定驱动保持，生产规则由 OPEN-STABLE-01 确认。
    completion: 每个上升沿用沿前快照独立核对两侧 fire、稳定 payload 与低九位，沿后比较保持或后继；显式放行后原 UID 恰交付一次且无积欠。未放行时等待上限由合同确定。
    status: active
  - id: RX-ADDRESS
    requirement: P-ADDRESS
    checkpoint: CK-ADDRESS
    stimulus: reset 低时由 RNXbar/Slice 角色驱动 io_req_valid、固定 bank 的 io_req_bits_addr 和其余稳定字段，由任务消费者驱动 io_task_ready。两笔 slice 0 合格源请求定向区分地址位 8 clear/set。其他切片边界及最高位可用隔离快照定向改变，合法生产样本待补。全零、全一与四 bank 扫描仅作隔离诊断。
    expected: 同笔 io_task_bits_tag/set/bank/off 分别对齐地址 [47:21]/[20:8]/[7:6]/[5:0]，反拼原 48 位字节地址并核对 reqID bank；禁止切片错位、交换或截断。
    oracle: 源端原快照、RTL 派生字段图及独立反拼性质；产品地址许可、对齐与路由归 OPEN-DOMAIN-01。
    completion: 对双端接受上升沿的沿前快照逐 UID 比较完整四段、反拼和 reqID bank，禁止同笔错配；隔离快照在组合稳定后比较并独立清账。
    status: active
  - id: RX-CHI-ID
    requirement: P-PAYLOAD-CHI-IDENTITY
    checkpoint: CK-CHI-IDENTITY
    stimulus: 使用所列精确 15 字段普通 ReadNotSharedDirty 单笔见证或相邻两笔计划，锁定 public-292ba8ef6 / DefaultConfig、slice 0 / bank 0。显式复位释放且 reset 低，按准入条件沿前稳定驱动完整请求，RequestBuffer 入端角色同期驱动 ready 高。
    expected: 按源端分配的 UID 核对每笔入口及目标各自 valid && ready 在同一 clock 上升沿各发生一次。沿前逐字段比较 io_task_bits_tgtID[10:0]、io_task_bits_srcID[10:0]、io_task_bits_txnID[11:0]。单笔或连续流首笔为 (2, 0, 0)，连续流第二笔为 (2, 0, 1)。
    oracle: 启动时接受且未变的 inputs/docs/rxreq-chi-identity.md 第 7–14 行及沿前原事务的不可变快照。换位、截位、错绑、旧 TxnID 与资格和相位对照用于自检；合法最高位置位、独立字段变化及其他历史与拓扑保留 gap。
    completion: 沿前采全两端信号，核对正向 valid、反向 ready 和每笔同沿双端 fire。连续流须以两个不同 UID 在相邻沿按源端顺序完成全宽比较和一次叶级交付。有限静默观察后逐 UID 结清，禁止丢失、重复、额外交付和错绑。受管 API 签名运行证据见第 12 与 14.1 阶段审阅记录。
    status: active
  - id: RX-PAYLOAD
    requirement: P-PAYLOAD
    checkpoint: CK-PAYLOAD
    stimulus: reset 低时由生产者在 io_req_valid 与 io_req_bits_* 给出沿前稳定字段，消费端驱动 io_task_ready。已见证的固定 bank 样本 size=6、addr[5:0]=0；待合法样本补齐后按单字段变化及 size/off 等值选择配对。未知组合只作隔离诊断。
    expected: 输入 opcode 到输出 chiOpcode，合计 11 个命名字段分别等值；禁止漏位、互换、常量化和取 off 代替 size。
    oracle: 独立输入快照与 RTL 派生字段图；产品语义、字段合法组合和变化许可待独立合同。
    completion: 每个双端接受上升沿使用同拍沿前输入和任务字段逐 UID 核对全部命名字段，无遗漏、重复或错绑；隔离组合快照独立清账。
    status: active
  - id: RX-LOCAL-ID
    requirement: P-ID
    checkpoint: CK-ID
    stimulus: 显式复位后 reset 低，代生产者驱动固定 bank 的 io_req_valid 和 io_req_bits_*，代消费者驱动 io_task_ready；叶级候选试验累计至少 513 次接受，配对连续接受及插入空闲或背压间隔的历史。合法生产长历史保持 gap；跨 bank 独立隔离。 两笔普通样本可另给起始局部 reqID 0/1 的候选检查。
    expected: io_task_bits_reqID[11]=0、[10:9] 为同笔 bank、[8:0] 为此前接受数模 512；接受沿前取当前数，接受后更新，第 512/513 笔分别为 511/0，零交接沿不得推进。
    oracle: 独立入口接受历史、源地址和测试 UID；叶级分配规则为 inferred，消费者生命周期归 OPEN-REUSE-01。
    completion: 解算每个上升沿两端实际事件，接受沿前逐 UID 比较完整 reqID，沿后稳定时分别比较后继或保持。结清每笔及第 512/513 笔边界义务，禁止少计、多计和错序。
    status: active
  - id: RX-RESET
    requirement: P-ID-RESET
    checkpoint: CK-RESET
    stimulus: 由请求侧和任务消费者角色先驱动一次或多次叶级接受以建立非零 reqID[8:0]；复位源在两个 clock 上升沿之间断言高有效 reset。隔离驱动复位高的有/无双端 fire 上升沿，随后离沿释放并在 reset 低时驱动恢复首笔。
    expected: 离沿传播后清零，先于下一上升沿；高窗口上升沿保持零，释放不更新，恢复首笔沿前/后 0/1。禁止同步清零、复位高递增及释放误增。
    oracle: 独立驱动的 reset/clock 历史与入口接受账，异步优先规则为 RTL 派生 inferred。父级在途终态另归 OPEN-RESET-01。
    completion: 核对断言前非零、离沿稳定清零、高窗口有/无双端 fire 后保持、释放后保持及同一恢复 UID 沿前/后；高窗口另记电气账，前后普通 UID 均结清，复位高期间普通账无增量。
    status: active
  - id: RX-RESET-INTERFACE
    requirement: P-ID-RESET-INTERFACE
    checkpoint: CK-RESET-INTERFACE
    stimulus: reset 稳定高，生产者角色改变已知 io_req_valid 和 io_req_bits_*，任务消费者角色改变 io_task_ready；覆盖组合输入变化、等待电平和隔离的 valid/ready 同高上升沿。
    expected: 组合稳定后核对请求 ready、任务 valid、地址四段、11 个命名字段和三个外部身份物理端口。reqID bank 随当前地址，最高位与低九位为零；普通交付及 CHI 覆盖账无增量。
    oracle: 原输入快照和 RTL 派生组合映射；独立 CHI 合同的普通接受资格在此电气窗口不适用。
    completion: 每次变化后组合稳定时比较完整快照，在同高上升沿与沿后核对电气事件及低九位，再结清诊断账，检查无误计普通交付或计数推进。
    status: active
  - id: RX-REQUEST-DOMAIN
    requirement: OPEN-DOMAIN-01
    checkpoint: CK-REQUEST-DOMAIN
    stimulus: 锁定合同到位后由真实上游发起合法和非法对照，沿生产发射、RNXbar 固定 bank 路由及叶级请求入口跟踪，另观测父级接收、拒绝或应答。
    expected: 按产品合同判定接受、拒绝、规定应答及时限，并检查无错误接收或额外应答。叶级仅有握手和映射端口。
    oracle: 待提供的独立锁定配置准入、身份支持和异常处置合同。
    completion: 按 UID 对账发起、路由、叶级双端接受和父级规定的观察点，至合法的接受、拒绝或应答终态，核对无重复、无未结清。
    status: deferred
    reason: 已见证单笔与精确相邻两笔之外，缺产品合法域、异常规则、成对生产样本和父级观察，由 OpenLLC 接口负责人及 CHI 请求者提供。
  - id: RX-ENV-HOLD
    requirement: OPEN-STABLE-01
    checkpoint: CK-ENV-HOLD
    stimulus: RNXbar/生产者向叶级驱动有效请求且 RequestBuffer 入端给 io_task_ready=0；暂按候选稳定条件测试。变更 valid 或 payload、主动撤回走隔离对照，待独立合同明确允许历史。
    expected: 合同确认后逐沿核对稳定、允许撤回或复位例外；无故撤回、变更及提前接受应被相应规则拒绝。
    oracle: 待提供 RNXbar/生产者独立时序条款和当前基线观察。
    completion: 自首个有效未就绪上升沿沿前采 valid、完整 io_req_bits_* 及双端事件，经每沿追踪至恰一次接受或合同允许撤回，逐 UID 核对无遗留、重复或抢跑。
    status: deferred
    reason: RNXbar/生产者需提供保持、撤回及复位例外合同、生效沿和当前基线波形或执行属性。
  - id: RX-PARENT-REUSE
    requirement: OPEN-REUSE-01
    checkpoint: CK-PARENT-REUSE
    stimulus: 获得父级合同与观察后，在固定 bank 旧项仍有效时用合法生产历史让同号新项到缓冲，配对旧项有效和释放后的历史，涵盖背压、响应到达及消费。
    expected: 按合同判断旧项有效期间派发阻塞、释放后真正派发的新项身份，检查无提前派发、误释放或新旧身份串线。
    oracle: RequestBuffer、RequestArb、响应消费与回收层的独立生命周期合同及按 UID 关联的原历史。
    completion: 在各自接收沿分开记录缓冲入端、出队与派发，再追踪在途、响应产生/消费和释放；对照旧项释放前后，结清两个 UID 的规定终态。
    status: deferred
    reason: 叶闭包缺父级派发与释放观察，需 RequestBuffer、RequestArb、响应消费与回收层的合同、可执行父级观察和合法同号历史。
  - id: RX-PARENT-RESET
    requirement: OPEN-RESET-01
    checkpoint: CK-PARENT-RESET
    stimulus: 获得父级复位与请求者合同后，在父级构造已接受、背压中以及复位高同高的受控历史，从断言前观察到释放后的恢复。
    expected: 按合同检查隔离窗口、旧 UID 取消/重放/完成、新代际身份，禁止错误交接、重复处置及跨代际副作用。
    oracle: 父级复位控制、Slice、缓冲、仲裁和请求者的独立时序、隔离与终态合同。
    completion: 按合同生效沿及各端接收沿逐 UID 跟踪断言前、隔离、旧项允许终态、释放和首个新代际事务，清点全部完成、取消或重放义务。
    status: deferred
    reason: 父级复位控制、Slice、RequestBuffer、RequestArb 与请求者需给出生效沿、隔离、旧项处置和新代际合同及同版本集成观察。
  - id: RX-EXEC-EVIDENCE
    requirement: OPEN-EXEC-01
    checkpoint: CK-EXEC-EVIDENCE
    stimulus: 后续由叶级 ToffeeUT 按登记配方构建并执行 active 场景与已确认前提的必验范围，含正反对照和受管原生 API 身份用例。
    expected: 用适用的独立判据核对真实 DUT 的观察、完成义务和覆盖，保留原始 FAIL 与待判证据。
    oracle: 各场景所列判据产生 expected，同轮签名回执绑定 RTL、构建、工具、选择、实际种子及精确 nodeid。
    completion: 复核所有必验逐 UID 的比较、等待/复位义务、功能与原生覆盖及必要波形，记录未结清和原始失败。产品关闭须最终同次 Checker 为 ok=true 且 verification_status=PASS。
    status: deferred
    reason: 第 4 阶段只验收规格。当前需叶级 ToffeeUT 补签名原生运行，复核逐笔完成、覆盖与失败归因；生产捕获和接收见证仅支持定向输入资格。
  - id: RX-BITPATTERN
    requirement: P-PAYLOAD
    checkpoint: CK-BITPATTERN
    stimulus: 隔离模式由请求侧驱动已知全一 opcode、交错属性、非零 off、单独翻位身份和跨 bank 地址，任务消费者切换 io_task_ready，分别等待组合稳定。
    expected: 从原位型检查握手、地址、属性和三身份物理端口，区分漏位、互换和截断。普通 UID、合法产品和 CHI 接受信用均无增量。
    oracle: 独立驱动位型与 RTL 派生字段图。
    completion: 每个稳定快照逐字段比较，独立诊断账逐份清点，无普通交付、遗漏或错绑。
    status: active
  - id: RX-COVER-WRAP
    requirement: P-ID
    checkpoint: CK-COVER-WRAP
    stimulus: 复用 RX-LOCAL-ID 固定 bank 候选历史，由请求输入端和任务消费者在第 512/513 笔附近安排连续接受与插入无接受沿的配对。
    expected: 在同一复位窗口用实际接受 UID 和沿号核对 511→0，分别归入连续沿或有间隔的采样。未由 CK-ID 比较的 UID、跨 bank 或跨复位配对均无信用。
    oracle: 独立入口历史和已核对的 reqID 逐笔观察，编号规则为 inferred。
    completion: 对两端各自上升沿事件编号，按 RX-LOCAL-ID 清点两个相邻接受 UID 的沿前/沿后比较，再检查覆盖归属和其余计数义务结清。
    status: active
```

## 双向追溯与验收范围

要求→场景映射：P-ACCEPT→RX-ACCEPT；P-ACCEPT-WAIT→RX-WAIT；P-ADDRESS→RX-ADDRESS；P-PAYLOAD-CHI-IDENTITY→RX-CHI-ID；P-PAYLOAD→RX-PAYLOAD、RX-BITPATTERN；P-ID→RX-LOCAL-ID、RX-COVER-WRAP；P-ID-RESET→RX-RESET；P-ID-RESET-INTERFACE→RX-RESET-INTERFACE；OPEN-DOMAIN-01→RX-REQUEST-DOMAIN；OPEN-STABLE-01→RX-ENV-HOLD；OPEN-REUSE-01→RX-PARENT-REUSE；OPEN-RESET-01→RX-PARENT-RESET；OPEN-EXEC-01→RX-EXEC-EVIDENCE。反查每个场景均关联设计规格中存在的 requirement 和 checkpoint。

15 个检查点均有场景：CK-ACCEPT、CK-WAIT、CK-ADDRESS、CK-CHI-IDENTITY、CK-PAYLOAD、CK-ID、CK-RESET、CK-RESET-INTERFACE、CK-REQUEST-DOMAIN、CK-ENV-HOLD、CK-PARENT-REUSE、CK-PARENT-RESET、CK-EXEC-EVIDENCE、CK-BITPATTERN、CK-COVER-WRAP。五个 OPEN 均保留 deferred 状态、缺项、责任和关闭条件。第 14.1 阶段以 13 个真实 DUT 节点定向执行 10 个 active 场景。逐场景的沿前/沿后观察、完成义务、对照与未证结果域关联至[第 14.1 阶段定向证据](../../../manifest/rxreq.json)。

覆盖门槛保持 Native line/branch/toggle 至少 99%/99%/90%，每个正权重功能 group/point/cross 默认 100%。不删 bin、不降目标、不扩大排除。缺口应定位为缺要求、缺场景、缺观察或有依据的不适用。仅当真实运行、独立判据、实际比较、完成义务与针对性对照均满足，并且最终同一次 Checker 返回 ok=true 与 verification_status=PASS，产品验收才关闭。

阶段 4 的结构验收记录由阶段日志和实际 Checker 保存。既有运行、设施失败及原始回执见 [rxreq-stage-evidence.md](../../../manifest/rxreq.json) 与 [results](../../../manifest/rxreq.json)。

## 功能覆盖采样接口

环境为每个用例创建 `RxreqCoverage(bank=实例路由 bank)`。Monitor 在时钟上升沿之前、输入和组合输出都稳定时，一次读取四个握手信号及同笔字段。沿后稳定时另读低九位。复位离沿断言与释放分别在传播稳定后观察。消费路径调用下表的接口，每个事件采样一次。场景及 Monitor 用 `EdgeSnapshot.diagnostic=True` 标记隔离位型，另以实际 reset 和时钟区分复位高电气快照。未知编码、跨 bank 与复位高电气样本走隔离诊断。固定 bank 且复位低的受控叶级序列仅为编号、等待、交接和结构字段提供候选证据。CK-CHI-IDENTITY 对照与生产属性采样仍受冻结见证资格约束。

`observe_ordinary_edge` 记录已经观察到的输入及两端实际握手，比较失败时仍保留这份触达证据。`record_*_checked` 只在对应的真实快照已比较成功后调用。逐 UID 对账、等待放行、复位窗口清账和观察截止由 checker 负责，保留首错与未结清项。遇到实际 reset 断言，调用 `observe_reset_asserted` 清除连续接受与环回的前序样本。事务派生组由同一 Monitor 消费路径手动采样，避免增加第二条时钟触发路径。

| 覆盖组 | 场景与 checkpoint | 合法域、采样事件与对应比较 |
| --- | --- | --- |
| `rxreq.handoff` | RX-ACCEPT / CK-ACCEPT | 复位低的普通沿按入口 valid 与消费者 ready 划四种组合，按两端各自信号形成双端 fire 联合 bin。`observe_ordinary_edge` 记录触达。核对同笔、顺序、无额外交付后，`record_handoff_checked` 记录相邻沿上两个不同 UID。已见证的 slice 0 两笔在 results/20261211T061119Z-0ba64d33 中由受管签名运行实际比较。 |
| `rxreq.handoff` | RX-WAIT / CK-WAIT | 独立核对复位低的暂定驱动保持、两侧零交接与沿后编号保持，再由 `record_hold_checked` 采样。显式放行且原 UID 恰一次交付后，`record_handoff_checked` 区分单拍和多拍。产品保持、撤回和例外合同仍归 OPEN-STABLE-01。 |
| `rxreq.address` | RX-ADDRESS / CK-ADDRESS | 合法固定 bank 的双端普通接受沿，逐笔比较四段、反拼地址与 reqID bank 后，`record_address_checked` 区分地址位 5、8、20、21、47 的取值及同笔 bank。已见证前两笔在受管运行中提供位 8 clear/set 的实际比较，其他合法位变化及其他实例叶级信用仍为 gap。位 6、7 翻转和跨 bank 扫描归隔离组。 |
| `rxreq.chi_identity` | RX-CHI-ID / CK-CHI-IDENTITY | 精确单笔和相邻两笔按各自准入条件使用。受管双端同沿实际 fire、独立 UID 对账及逐笔全宽比较完成后，`record_chi_identity_checked` 才可为 `tgtID_msb`、`srcID_msb`、`txnID_msb` 的 `clear` 及第二笔的 `distinct_identity_fields.compared` 采样。三个最高位 `set`、独立字段变化和其他历史或拓扑仍缺合法证据。合成错规则对照与独立接收回放仍无正式采样资格。受管运行的两个真实节点均保留逐笔比较和 UID 完成信用。 |
| `rxreq.payload` | RX-PAYLOAD / CK-PAYLOAD | 普通双端接受沿完成 11 个命名字段比较后调用 `record_payload_checked`。单字段变化要求同域两份已比较快照在这 11 项中仅一项不同。冷读和冷 AcquireBlock 的配对检查 opcode。相邻发射的 dirty replacement 和 dirty CBOFlush WriteBackFull 配对检查 Allocate，按同一父级复位历史和冻结路由，在受管叶级保留 15 个间隔空沿、逐 UID 的 15 个输入字段映射、ReqID 0/1 和有界清账。独立期望及父级来源见 `operator_inputs/wb-pair-20261216/review.md`。同一比较器的第二笔 bit132 错值自检和外部回放不参与普通功能采样。其他单字段变化与 size/off 等值仍缺合格对照。 |
| `rxreq.local_id` | RX-LOCAL-ID / CK-ID | 固定 bank 候选历史。比较沿前完整 reqID 和沿后低九位，以独立入口接受数调用 `record_local_id_checked`，记录第 1、512、513 笔。合法生产长历史与父级安全复用分别保持 gap。 |
| `rxreq.local_id` | RX-COVER-WRAP / CK-COVER-WRAP | 同一复位窗口、同一固定 bank，且第 512/513 笔各已由 CK-ID 比较。沿后按两个 UID 的实测沿号区分连续环回和插入无接受沿环回。 |
| `rxreq.reset` | RX-RESET / CK-RESET | 建立非零历史后，比较断言前、离沿断言稳定后、高窗口有/无两端 fire 的上升沿后、释放稳定后以及同一恢复首笔的沿前/沿后。Monitor 从时钟、复位和双端握手选择 `ResetPhase`，比较完成后调用 `record_reset_checked`。 |
| `rxreq.reset_interface` | RX-RESET-INTERFACE / CK-RESET-INTERFACE | 隔离电气窗口中 reset 稳定高，改变输入并采稳定组合快照，另采同高上升沿。检查所有约定映射与普通 UID 账无增量后调用 `record_reset_interface_checked`。等待、输入变化和同高沿均单列。 |
| `rxreq.bitpattern` | RX-ADDRESS / CK-ADDRESS，RX-BITPATTERN / CK-BITPATTERN | 隔离组合快照。地址反拼等比较后调用 `record_bitpattern_checked`，以全零、全一、四 bank 及相对已比较基准的七个单比特差异分箱。结构 payload、身份和握手仅在分别比较成功时提供对应参数。该组只保留结构诊断采样。 |

`DEFERRED_CHECKPOINTS` 将以下检查点与待补依据关联，供后续覆盖和证据复核。

| 仍 OPEN 的场景与 checkpoint | 证据出口 |
| --- | --- |
| RX-REQUEST-DOMAIN / CK-REQUEST-DOMAIN | 等待锁定基线的产品合法域、异常处置与父级应答观察。隔离诊断仅记录现有电气映射。 |
| RX-ENV-HOLD / CK-ENV-HOLD | 等待 RNXbar 或生产者的保持、撤回与复位例外合同及逐沿证据。 |
| RX-PARENT-REUSE / CK-PARENT-REUSE | 等待父级缓冲、实际派发、响应和释放的逐 UID 合同与观察。 |
| RX-PARENT-RESET / CK-PARENT-RESET | 等待父级隔离、生效沿、旧项终态和新代际合同与观察。 |
| RX-EXEC-EVIDENCE / CK-EXEC-EVIDENCE | results/20261211T061119Z-0ba64d33 已提供本阶段同轮真实执行、比较、完成义务和覆盖回执。更广泛的全量覆盖与五项 OPEN 仍按后续阶段验收。 |

同拍握手、size/off、固定 bank 环回与间隔、复位高窗口与两端 fire 使用各自的联合分箱。各正式正权重覆盖组、覆盖点和联合分箱沿用 Toffee 的默认 100% 目标，无豁免。辅助自检创建 `RxreqCoverage(bank=…, capture=False)`，仅检查本地报告。正式功能覆盖 JSON 中的组及实际命中、正反向实际比较以及 native line/branch/toggle 99%/99%/90% 门槛由后续真实执行和复核给出。
