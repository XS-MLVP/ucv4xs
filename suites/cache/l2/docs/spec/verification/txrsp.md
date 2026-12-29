# txrsp 验证规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `TXRSP` · [来源与回归证据](../../../manifest/txrsp.json)

旧版在四个状态位同时命中时丢失进位。当前规则按队列占用数加有效预约数计算，在 14 与 16 处分别阻塞 MSHR 和 Sink B。固定占用 13 时比较 0、1、2、3、4、3 次命中，四命中要求控制向量 011。反向检查翻转阻塞位。父级是否能同时形成四次命中仍未确认。

使用 UCV 的原生构建，种子 1，单 worker，选择该 DUT 的全部测试。按物理行汇总原始行及分支计数，门槛 60%，保留分支与翻转原始统计。功能组按原有目标登记。未闭合项保留，资产验收不代表硬件签核。

父级回放需要 `pywellen==0.25.7` 和历史证据。将本地配置 `historical_roots.l2` 指向包含 `txrsp/operator_inputs/` 与 `txrsp/inputs/` 的证据根，数据来自 `task-000009`。输入仅作刺激来源，运行结果由当前 RTL 重新生成。

### 本次 UCV 回归范围

本次保留前次交付摘要中的 65 个用例节点，当前完整选择共 84 个，包含环境自检。相对前次摘要增加 19 个节点，其中包括预置工程已有的增量。原始行命中 21/26（80.77%），未排除生成封装。功能覆盖率为 83.33%。用例统计为 84 PASS。

仍有功能目标未闭合，涉及 `G-TXRSP-PIPE`、`G-TXRSP-PAYLOAD`、`G-TXRSP-STORAGE`。

## 历史合同与证据范围（task-000009）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 范围与来源

验证对象为 `dut:l2/txrsp`，固定 `public-292ba8ef6 / DefaultConfig`，顶层为 `TXRSP`，闭包包含 `Queue16_CHIRSP` 与 `ram_16x62`。本规格承接设计规格已验收的 8 个行为族、19 项 inferred 要求、6 项 OPEN 和 25 个检查点。原始 P、CK、COV 和质量复核约束通过逐行映射追溯。当前资料盘点中，两份提供的设计资料来自同一次 RTL2Spec 提取。其候选语义可用于诊断固定闭包，独立正式条款及集成可达性的缺口仍依照设计要求保留。[设计规格](../design/txrsp.md) · [逐行映射](../../../manifest/txrsp.json) · [输入盘点](../../../manifest/txrsp.json)

历史 `task-000109` 目前只有 8800 交接索引。未取得旧用例、代码、签名回执、原始波形和覆盖原件，当前方案的复用或复验仍需取得对应原件。[8800 交接索引](../../../manifest/txrsp.json)

## 端口事务及相位

| 角色 | 驱动和实际接收事件 |
| --- | --- |
| Slice/MainPipe | 正常上升沿前令 `io_pipeRsp_valid` 有效并送 `io_pipeRsp_bits_*`，字段为 `denied, tgtID, srcID, txnID, chiOpcode, resp, fwdState, dbID, pCrdType, traceTag`。无 ready 针脚。正常容量内样本使用每沿独立响应。已知空态及输入历史建立沿前占用，之后用有效输出序列验证写入的可观察后果。满态发出、双源竞争和状态施压的父级生产许可仍待确认。 |
| Slice/MSHR | 正常上升沿前驱动 `io_mshrRsp_valid`、`io_mshrRsp_bits_{tgtID,txnID,opcode,traceTag}`。同拍 `io_mshrRsp_valid && io_mshrRsp_ready` 才是实际接受。等待样本跨沿保持相同身份与字段，恢复沿后 ready 的变化属于组合传播。撤回对照为叶端诊断，父级保持、撤回和重试规则由 OPEN 承接。 |
| RequestArb 与 MainPipe 状态源 | 分别代驱 `io_pipeStatusVec_1_*` 及 `io_pipeStatusVec_{2,3,4}_*` 的 `valid, bits_channel, bits_txChannel, bits_mshrTask`。RequestArb 侧观察 `io_toReqArb_blockMSHRReqEntrance`、`io_toReqArb_blockSinkBReqEntrance`。控制探针在两上升沿之间等待稳定并取样，除显式发出场景外两入口在上升沿前撤为无效。三位向量按 `io_mshrRsp_ready, blockMSHR, blockSinkB` 排列。父级承接真正的请求发出与阻塞消费。 |
| 叶端出口接收端 | 驱动 `io_out_ready`。采 `io_out_valid` 与 `io_out_bits_{qos,tgtID,txnID,opcode,respErr,resp,fwdState,cBusy,dbID,pCrdType,tagOp,traceTag}`。有效窗口比较完整负载，仅在正常上升沿前 valid 和 ready 同高时消费。空窗可检查无叶端握手，真实对端消费和链路信贷另有合同。 |
| 时钟与复位控制端 | 正常沿先收集一个全端口快照，后按事件提交历史。沿后等寄存器、RAM 与控制输出稳定，再观察下一队首与控制。复位取 `reset` 上升前、断言稳定且尚无 `clock` 上升沿、保持期的时钟沿以及释放后的首个正常写入和消费沿。复位期暂停正常账本，使用旧项、复位中尝试项、释放后新项三个不同的线可见标记。 |

容量单位是一条响应。令 `Q` 为独立历史的沿前待交付条目数，`H` 为状态诊断表中构造的命中数，`T` 为固定闭包诊断总数。只用真实端口操作建立状态，内部计数、物理地址、指针和 RAM 可用于定位。正常域采用复位释放、单源、容量内、位宽合规的隔离历史。接口级的合法轨迹仍须补固定父级及 CHI 规则，叶端压力独立标注。

## 判据、身份与结清

| 依据 | 能判的义务与适用界限 |
| --- | --- |
| 测试输入意图和驱动快照 | 驱动前分配 epoch、源和自然数序号，用不同 `tgtID/txnID` 组合和非对称字段使历史中并存的身份可区分。预期取自输入字段和输入年龄。配对试验在不同隔离轨迹可重用相同的线可见值，依靠事前确定的两轨迹配对。出口标签只用来核对已期待的队首，不能倒推应出现的身份、源、年龄或字段。 |
| 真正的 valid/ready 与独立列表 | MSHR 实测握手产生必须交付的源身份，并以单独的资格检查揭示错误 ready。Pipe 的候选写入只由事前选择的正常容量内输入及沿前参考历史给出。出口实际握手先与预测旧队首比较，再记消费和同沿新入队。把实际握手日志与预测账本并列保留，ready 或出口异常不可回填预期，也不可据此抹掉未结义务。可判有序性、一次性交付、透传保真、等待期无误接收、背压不变、空窗无消费与受控排空。 |
| 隔离边界和成对控制 | 固定占用改变阻塞向量检验 Pipe 与 block 的关系，固定组合指示改变物理容量检验满边界。旧头与新尾、不同源、等待身份和复位 epoch 都使用可区别的标记。两沿间探针及保持期复位样本隔离正常事务，不将这些引脚组合升级为真实生产可达性。 |
| 固定闭包的候选诊断 | 具体 ready、block 门限、状态门控、四项贡献位宽、两路竞争优先、空态无直通、逻辑复位相位、字段投影与补零按已验收检查点的局部候选比较。诊断可记录实际及差异。缺独立规则的精确值、合法输入域和系统正确性独立保留 gap。模型不得照抄 RTL 公式或读取 DUT 内部状态来给出独立 expected。 |
| 仍需独立的规则 | 适用 CHI 条款、固定父级发出/状态/消费规则、字段生成和承接、系统复位、实际消费者门控以及跨模块签名时序见下列 OPEN 场景。新增独立原件须纳入启动输入并重启确认。 |

受控排空在停源并令出口持续 ready 后，对 `N` 个已知未交付身份检查接下来 `N` 个正常沿，再保留至少两个空观察沿。比较每个有效窗口的字段，真实消费后才给匹配身份销账。空排、正常消费、背压和复位隔离分别核算。任何额外或被拒身份、错误字段、失序、重交付或期限内仍未结清均保留为差异。此完成界限适用于受控排空，父级公平性、链路交付和无界背压不在其证明范围。

## 事务历史与适用结果

表中的 `planned` 表示已给出待实现和执行的比较。闭包诊断的已规划观察和其独立规则缺口同时保留。标为 `na` 的格说明相应结果域为何不适用，`out-of-domain` 给出承接层。场景索引补足检查点、区分对象及处置。

| 行为族与事务／历史类别 | 正常接受或交付 | 延后、拒绝或禁止副作用 | 诊断、复位或跨层结果 |
| --- | --- | --- | --- |
| `G-TXRSP-PIPE`。孤立或连续的容量内 Pipe，同容量不同阻塞 | planned · PIPE-CAPACITY，容量内逐沿写入并按序交付 | planned · FULL-HISTORY 承接满态不写。na · Pipe 无等待握手线，等待重送的系统规则由父级承接 | gap · OPEN-PARENT-PRODUCTION，真实单源发出许可及满时保护 |
| `G-TXRSP-MSHR`。立即握手、门限或 Pipe 阻塞后恢复、撤回和再发 | planned · MSHR-WAIT-NEXT，下一合格沿接受。MSHR-WITHDRAW，重发后一次 | planned · 等待、旧头释放沿及撤回空窗均无额外身份 | gap · FLOW-LIMIT-RULE、OPEN-PARENT-PRODUCTION，独立阻塞规则及等待历史许可 |
| `G-TXRSP-SELECT`。无源、各单源、可区分双源和满时交叉 | planned · SELECT-LEAF，隔离诊断 00/01/10/11 | planned · 非获选项不应偷写，满时出队不让出当前写入资格 | gap · SELECT-RULE、OPEN-PARENT-PRODUCTION，父级允许的竞争和正确优先级 |
| `G-TXRSP-FLOW`。各组状态、0–4 命中、两道门限、高区间、复位稳定期 | na · 组合探针无事务接受，下一合格沿由 MSHR-WAIT-NEXT 记录 | planned · FLOW-LIMIT-LEAF，两路指示和 ready 的实际相位。探针禁止写入 | planned · FLOW-STATUS-12、FLOW-STATUS-34、FLOW-COUNT-LEAF、RESET-FLOW-COMB。gap · FLOW-ENCODING-12、FLOW-ENCODING-34、FLOW-COUNT-RULE、FLOW-LIMIT-RULE |
| `G-TXRSP-PAYLOAD`。Pipe/MSHR 有效项，投影、常量、相邻字段及槽复用 | planned · PIPE-FIELDS、MSHR-FIELDS，透传与源身份对账 | planned · PACKING-LEAF，检查串源、别名及残留。na · 无效数据无有效字段比较义务 | gap · OPEN-CHI-FIELDS、OPEN-GEN-MAPPING，适用域、错误含义及缺失字段承接 |
| `G-TXRSP-DELIVERY`。等待消费到恢复，空窗到新有效项 | planned · DELIVERY-HOLD-DRAIN、INVALID-LEAF，按序交付并完整排空 | planned · 背压保头，无效窗口无本层消费 | gap · OPEN-VALID-CONSUMER。out-of-domain · CHI-LINK-DELIVERY，由集成层对账信贷与链路实际接收 |
| `G-TXRSP-STORAGE`。空和满、非空非满同沿、读写回卷 | planned · EMPTY-FIRST、CONCURRENT-OLD-NEW、WRAP-AGE，首写、旧头新尾与年龄守恒 | planned · FULL-HISTORY，满沿拒绝及下一沿可接受；空态首写无同沿消费 | gap · OPEN-QUEUE-EVIDENCE，需本轮签名时序证据或独立可绑定属性 |
| `G-TXRSP-RESET`。空或有在途、断言和保持、释放恢复 | planned · RESET-ASYNC-EPOCH，释放后新身份按序完成 | planned · RESET-RAM-VISIBLE、INVALID-LEAF，复位窗口无正常账项和旧项回流 | planned · RESET-FLOW-COMB。gap · RESET-RAM-INTERNAL、OPEN-RESET-SYSTEM，存储直接观察及旧事务系统终态 |

## 定向样本、抽样与后续检查

优先实现空首写、容量内 Pipe 与阻塞对照、MSHR 等待到下一沿及提前写见证、两源字段、背压保持和排空、沿前满且同沿消费、非满并发、分相读写回卷、普通复位与恢复。实现阶段再接组合和复位保持期的叶端诊断，每条压力轨迹标注尚未知的父级适用性。满时 A/B 拒绝、容量恢复后 C 接受、复位前旧标记与复位后新标记分别结清。MSHR 保持轨迹中早写和按期写可能同序，因此另保留撤回无接受及 Pipe 顺序见证。

大位域用非对称图样、单字段差分、位边界和有意义的双变量交叉。流水历史先定向采低占用、门限两侧、满态、回卷邻域、受阻/恢复和复位隔离。后续可以对合法域已知的字段及访问次序抽样。抽样遗留的高维位组合、长时序交互、不可见 srcID、无效 RAM 数据的具体值、未界定的状态相关性、父级许可、上电初始化域及端到端错误语义仍受对应 gap、诊断或出域边界约束。初始化和内部 RAM 活动由 RESET-RAM-INTERNAL、OPEN-RESET-SYSTEM 或 OPEN-QUEUE-EVIDENCE 按观察面承接。

后续在现有 `env` 中固定同拍采样，`transactions` 定义源字段与身份，`model` 维护独立输入列表，`checker` 比较沿前有效字段、握手、完成及禁止副作用。位型与时序对照还应在实现阶段准备错误比较样本，例如标签交换、背压丢头、提前记账或残留字段，检查同一比较路径能拒绝它们。coverage 和 tests 随实际实现检查行为族、要求、检查点、场景、结果矩阵、bin、活跃 marker 与实际 collection 的关联，并核对状态与范围。场景标签、命中和关联自检单独记账，实际功能结论使用真实比较与完成证据。

沿用登记目标。原生 line ≥ 99%、branch ≥ 99%、toggle ≥ 90%，每个正权重功能 cover group、point 和 cross 的默认目标为 100%。后续按实际签名全量、精确 nodeid 和选择器复核覆盖及缺口，不以压力样本替代生产可达，也不因缺口修改登记目标。这一阶段仅记录规划、范围与依据，没有用例执行或硬件验收结果。[覆盖策略](../../../manifest/txrsp.json)

## 场景索引与区分条件

索引使用下方场景 ID 去掉共同前缀 `SC-TXRSP-` 的简写。承接的检查点按原 ID 登记。具体端口事务、预期、依据和结清见同一份 YAML。

| 场景 | 主检查点 | 处置 | 区分条件或承接 |
| --- | --- | --- | --- |
| `PIPE-CAPACITY` | `CP-TXRSP-PIPE-ADMIT` | `active` | 同一容量下，误把任一路 block 接到 Pipe 准入会漏掉该组标记。相邻沿的不同标记可辨 valid 仅按跳变接收。 |
| `MSHR-WAIT-NEXT` | `CP-TXRSP-MSHR-HANDSHAKE` | `active` | 把沿后 ready 算作本沿接受会报提前握手。保持轨迹的最终顺序可能相同，另设撤回及插入不同 Pipe 标记的对照检查真实提前写。 |
| `MSHR-WITHDRAW` | `CP-TXRSP-MSHR-HANDSHAKE` | `active` | 可辨在释放容量沿偷写、将 valid 低计为写入、自动重放。撤回是端口诊断。 |
| `SELECT-LEAF` | `CP-TXRSP-SELECT` | `active` | 反转优先级会选错整项，两路并入会多项，错误选择字段会混源，提前接收会把 MSHR 排到见证 Pipe 前面。11 及满时发出仅为端口诊断。 |
| `SELECT-RULE` | `CP-TXRSP-SELECT` | `deferred` | 需要父级合同判定是否允许双 valid 及谁应优先。闭包诊断只给出实际选择行为。 |
| `FLOW-STATUS-12` | `CP-TXRSP-STATUS-12` | `active` | 相反的两路 bit[1] 可辨选线错误、valid 漏门控及误用其他位。 |
| `FLOW-STATUS-34` | `CP-TXRSP-STATUS-34` | `active` | 可辨把或写成交、忽略 txChannel 或沿用组 1、2 的选择器。 |
| `FLOW-ENCODING-12` | `CP-TXRSP-STATUS-12` | `deferred` | 顶层可驱动的相反位和值不证明在真实发出路径上可达。 |
| `FLOW-ENCODING-34` | `CP-TXRSP-STATUS-34` | `deferred` | 直接拨动状态只能刻画叶端，真实流水历史与断言限定待确认。 |
| `FLOW-COUNT-LEAF` | `CP-TXRSP-HIT-COUNT` | `active` | 四项时，全精度或饱和替代算法仍阻塞，粘滞控制在回到三项后也能被辨别。 |
| `FLOW-COUNT-RULE` | `CP-TXRSP-HIT-COUNT` | `deferred` | 叶级四命中回到零的现象无法给出可达性及计数正确性。 |
| `FLOW-LIMIT-LEAF` | `CP-TXRSP-THRESHOLDS` | `active` | 分别辨 13/14、15/16 的偏一，区分两个 block 接反、合并或在 17 至 19 误比较为等于 16。 |
| `FLOW-LIMIT-RULE` | `CP-TXRSP-THRESHOLDS` | `deferred` | 叶端 14、16 指示是候选实现，缺外部依据判其精确值以及实际阻止对象。 |
| `PIPE-FIELDS` | `CP-TXRSP-PIPE-FIELDS` | `active` | 选择彼此不同的字段模式以辨字段互换、错误高位及 respErr 少复制一位。相同协议字段的对照用隔离轨迹配对。 |
| `MSHR-FIELDS` | `CP-TXRSP-MSHR-FIELDS` | `active` | 槽复用和源交错可辨写掩码遗漏或沿用另一源字段。 |
| `PACKING-LEAF` | `CP-TXRSP-PACKING` | `active` | 区别静默串位、错误把 srcID 打入相邻域以及常量受前项污染。出口没有 srcID 针脚，完整发送义务走 OPEN-GEN-01。 |
| `DELIVERY-HOLD-DRAIN` | `CP-TXRSP-CONSUME` | `active` | 追加时头变化可辨尾覆盖头，能区分误在 valid 单高时消费及恢复时跳项。 |
| `INVALID-LEAF` | `CP-TXRSP-INVALID` | `active` | 区分把 ready 单高、陈旧 RAM 数据或原始 payload 的变化误算成有效响应。 |
| `EMPTY-FIRST` | `CP-TXRSP-EMPTY` | `active` | 可辨写入同沿旁路及把沿后新头误作当前消费。 |
| `FULL-HISTORY` | `CP-TXRSP-FULL` | `active` | 同沿前瞻满队列会错误接受 B，忽略满会接受 A，误将 block 当满会拒绝 C。 |
| `CONCURRENT-OLD-NEW` | `CP-TXRSP-CONCURRENT` | `active` | 可辨新写优先、读写只记一个方向、沿后负载替换沿前旧头。 |
| `WRAP-AGE` | `CP-TXRSP-WRAP` | `active` | 可辨指针偏一、只推进一边、按槽匹配以及把指针相等一律判空或判满。 |
| `RESET-ASYNC-EPOCH` | `CP-TXRSP-RESET-LOGICAL` | `active` | 异步与下一 clock 才清空可区分，旧槽残留与有效旧项可区分。 |
| `RESET-RAM-VISIBLE` | `CP-TXRSP-RESET-RAM` | `active` | 复位期请求仅为压力样本。有效响应无外溢可检查，RAM 写地址、内容和写入事实另有观察缺口。 |
| `RESET-RAM-INTERNAL` | `CP-TXRSP-RESET-RAM` | `deferred` | 缺可直接确认 RAM 是否被写的内部观察，叶端的有效性结果不能证明存储无写。 |
| `RESET-FLOW-COMB` | `CP-TXRSP-FLOW-RESET` | `active` | 区分延迟一拍的阻塞和把所有 ready 在复位期强制清零。占用及逐组贡献无顶层导出。 |
| `OPEN-CHI-FIELDS` | `CP-TXRSP-OPEN-CHI` | `deferred` | 当前缺原件和逐 opcode 条件，合法字段、拒绝编码和错误语义无法验收。 |
| `CHI-LINK-DELIVERY` | `CP-TXRSP-OPEN-CHI` | `out-of-domain` | TXRSP 顶层只导出叶端 ready/valid。链路事件和信贷归集成层，OPEN-CHI-01 仍待该层关闭。 |
| `OPEN-PARENT-PRODUCTION` | `CP-TXRSP-OPEN-PARENT` | `deferred` | 现有叶端端口压力只能隔离本层，生产合法性、仲裁、精确资源规则和进展均待证。 |
| `OPEN-GEN-MAPPING` | `CP-TXRSP-OPEN-GEN` | `deferred` | 叶端只有 12 个出口字段，无法判断 srcID 承接、裁剪及常量的设计意图。 |
| `OPEN-RESET-SYSTEM` | `CP-TXRSP-OPEN-RESET` | `deferred` | 本层异步清空可独立观察，系统事务在复位期间的终态、屏蔽和重放仍待证明。 |
| `OPEN-VALID-CONSUMER` | `CP-TXRSP-OPEN-VALID` | `deferred` | 叶端无握手义务可检查，消费者禁止副作用仍需要对端证据。 |
| `OPEN-QUEUE-EVIDENCE` | `CP-TXRSP-OPEN-QUEUE` | `deferred` | 既有源码复核不足以给出 Queue16_CHIRSP 和 RAM 的完整独立时序证据。 |

## 结构化场景与结果矩阵

```yaml
kind: verification
dut: txrsp
behavior_matrix:
  - scenario: SC-TXRSP-PIPE-CAPACITY
    outcome: "接受并有序交付"
    status: planned
  - scenario: SC-TXRSP-MSHR-WAIT-NEXT
    outcome: "等待后在合格沿接受"
    status: planned
  - scenario: SC-TXRSP-MSHR-WITHDRAW
    outcome: "受阻请求撤回后的无交付及重新提交"
    status: planned
  - scenario: SC-TXRSP-SELECT-LEAF
    outcome: "选择诊断及拒绝后的交付对照"
    status: planned
  - scenario: SC-TXRSP-SELECT-RULE
    outcome: "独立竞争优先级与生产可达性"
    status: gap
    reason: "需要父级合同判定是否允许双 valid 及谁应优先。闭包诊断只给出实际选择行为。"
  - scenario: SC-TXRSP-FLOW-STATUS-12
    outcome: "组 1、2 的组合选择诊断"
    status: planned
  - scenario: SC-TXRSP-FLOW-STATUS-34
    outcome: "组 3、4 的组合门控诊断"
    status: planned
  - scenario: SC-TXRSP-FLOW-ENCODING-12
    outcome: "组 1、2 生产编码与状态贡献合同"
    status: gap
    reason: "顶层可驱动的相反位和值不证明在真实发出路径上可达。"
  - scenario: SC-TXRSP-FLOW-ENCODING-34
    outcome: "组 3、4 生产编码与状态贡献合同"
    status: gap
    reason: "直接拨动状态只能刻画叶端，真实流水历史与断言限定待确认。"
  - scenario: SC-TXRSP-FLOW-COUNT-LEAF
    outcome: "三到四再回三命中的组合诊断"
    status: planned
  - scenario: SC-TXRSP-FLOW-COUNT-RULE
    outcome: "四命中可达性及计数精度意图"
    status: gap
    reason: "叶级四命中回到零的现象无法给出可达性及计数正确性。"
  - scenario: SC-TXRSP-FLOW-LIMIT-LEAF
    outcome: "双门限与高区间组合诊断"
    status: planned
  - scenario: SC-TXRSP-FLOW-LIMIT-RULE
    outcome: "独立预留门限与实际准入"
    status: gap
    reason: "叶端 14、16 指示是候选实现，缺外部依据判其精确值以及实际阻止对象。"
  - scenario: SC-TXRSP-PIPE-FIELDS
    outcome: "Pipe 有效字段保真与投影诊断"
    status: planned
  - scenario: SC-TXRSP-MSHR-FIELDS
    outcome: "MSHR 真实握手的保真与零值诊断"
    status: planned
  - scenario: SC-TXRSP-PACKING-LEAF
    outcome: "公共字段与无 srcID 传播诊断"
    status: planned
  - scenario: SC-TXRSP-DELIVERY-HOLD-DRAIN
    outcome: "背压保持及恢复后有界排空"
    status: planned
  - scenario: SC-TXRSP-INVALID-LEAF
    outcome: "无效窗口无本层消费及恢复有效比较"
    status: planned
  - scenario: SC-TXRSP-EMPTY-FIRST
    outcome: "空态首写的无旁路边界"
    status: planned
  - scenario: SC-TXRSP-FULL-HISTORY
    outcome: "满态阻写与释放后下一沿接受"
    status: planned
  - scenario: SC-TXRSP-CONCURRENT-OLD-NEW
    outcome: "非空非满同沿旧头消费与新尾写入"
    status: planned
  - scenario: SC-TXRSP-WRAP-AGE
    outcome: "读写跨两次回卷及同指针两态"
    status: planned
  - scenario: SC-TXRSP-RESET-ASYNC-EPOCH
    outcome: "复位前旧头、异步失效及释放后新头"
    status: planned
  - scenario: SC-TXRSP-RESET-RAM-VISIBLE
    outcome: "复位保持期请求对照的叶端可见结果"
    status: planned
  - scenario: SC-TXRSP-RESET-RAM-INTERNAL
    outcome: "RAM 写使能与第 0 槽的直接观察"
    status: gap
    reason: "缺可直接确认 RAM 是否被写的内部观察，叶端的有效性结果不能证明存储无写。"
  - scenario: SC-TXRSP-RESET-FLOW-COMB
    outcome: "复位前后及保持期的组合控制诊断"
    status: planned
  - scenario: SC-TXRSP-OPEN-CHI-FIELDS
    outcome: "按 RSP opcode 的字段和错误语义"
    status: gap
    reason: "当前缺原件和逐 opcode 条件，合法字段、拒绝编码和错误语义无法验收。"
  - scenario: SC-TXRSP-CHI-LINK-DELIVERY
    outcome: "实际 CHI 链路交付、身份与信贷"
    status: out-of-domain
    reason: "TXRSP 顶层只导出叶端 ready/valid。链路事件和信贷归集成层，OPEN-CHI-01 仍待该层关闭。"
  - scenario: SC-TXRSP-OPEN-PARENT-PRODUCTION
    outcome: "父级发出许可、等待及阻塞消费"
    status: gap
    reason: "现有叶端端口压力只能隔离本层，生产合法性、仲裁、精确资源规则和进展均待证。"
  - scenario: SC-TXRSP-OPEN-GEN-MAPPING
    outcome: "源生成、布局与下游承接"
    status: gap
    reason: "叶端只有 12 个出口字段，无法判断 srcID 承接、裁剪及常量的设计意图。"
  - scenario: SC-TXRSP-OPEN-RESET-SYSTEM
    outcome: "系统复位屏蔽、在途终态及恢复"
    status: gap
    reason: "本层异步清空可独立观察，系统事务在复位期间的终态、屏蔽和重放仍待证明。"
  - scenario: SC-TXRSP-OPEN-VALID-CONSUMER
    outcome: "实际消费者的 valid 门控"
    status: gap
    reason: "叶端无握手义务可检查，消费者禁止副作用仍需要对端证据。"
  - scenario: SC-TXRSP-OPEN-QUEUE-EVIDENCE
    outcome: "绑定当前构建的跨模块 FIFO 证据"
    status: gap
    reason: "既有源码复核不足以给出 Queue16_CHIRSP 和 RAM 的完整独立时序证据。"
scenarios:
  - id: SC-TXRSP-PIPE-CAPACITY
    requirement: TXRSP-PIPE-ADMIT
    stimulus: "MainPipe 单源驱动 io_pipeRsp_valid 和有不同可见标记的 io_pipeRsp_bits_*，MSHR valid=0。以实际写入和消费建立 Q=0、13、15。在固定 Q=13 的隔离轨迹中给 H=0、1、3，使 Pipe 提交沿前的两路 block 候选向量分别为 00、10、11。在 Q=15 给 H=0、1，比较 10 与 11。状态源保持至提交沿前并用快照确认向量，out_ready 保持为 0。另用两个连续非满沿提交不同字。"
    expected: "在这些受控的容量内提交中，每个沿追加该 Pipe 字一次，阻塞状态的变化不改变接收。输出全字段及顺序符合输入历史，追加时不能提前消费。"
    oracle: "输入历史和沿前尚未消耗的条目数支持容量内候选义务。block 由同拍管脚观察确认对照确实到达，门限诊断与父级准入另有缺口。"
    completion: "停源、令出口接收端持续 ready。逐上升沿比较并排空所有预期身份，再观察至少两个空沿。block 未建立时记录对照未到达，不从 block 或消耗端标签确认 Pipe 已接受。"
    status: active
  - id: SC-TXRSP-MSHR-WAIT-NEXT
    requirement: TXRSP-MSHR-HANDSHAKE
    stimulus: "Pipe 先填至 Q=14，状态组无命中并停发。MSHR 驱动同一组 tgtID、txnID、opcode、traceTag 和 valid 至少两个 ready 低的正常沿。出口接收端再令 ready=1 仅消费旧头，等待 ready 组合恢复后，保持 MSHR 至下一上升沿。配 Q=13 的无等待单源对照。"
    expected: "等待各沿包括释放容量的消费沿都没有 MSHR 握手，沿后 ready 恢复，下一沿同拍 valid/ready 才接受一次。每个实际握手都须在对应位置交付输入标记及字段。"
    oracle: "沿前控制快照给出实际握手义务，驱动身份给出独立数据和顺序。Q=14→13 的 ready 相位是单列的固定闭包候选，若 ready 偏离仍保留差异与真实握手账。"
    completion: "握手后撤下 valid，停源并排空，等待标记恰好一次，先前旧项齐全。与 MSHR-WITHDRAW 的无握手窗口及 SELECT-LEAF 的 Pipe 顺序见证共同检查提前入队。"
    status: active
  - id: SC-TXRSP-MSHR-WITHDRAW
    requirement: TXRSP-MSHR-HANDSHAKE
    stimulus: "在 Q=14 状态无命中且 Pipe 停发时，让 MSHR 同一待发身份经历等待及旧头消费的沿。该沿后 ready 变高，在下一上升沿前撤下 valid，在 ready 高的空窗维持至少一沿。一组直接排空，配对组在空窗后重新发同一待发身份并仅握手一次。"
    expected: "无重新提交的轨迹只交付原有队列。配对轨迹在新的实际握手后交付该标记一次，空窗没有自动写入或重放。"
    oracle: "实际入口握手、受控撤下窗口和独立 FIFO 历史。撤回合法性在真实 MSHR 侧待 OPEN-PARENT-01。"
    completion: "出口接收端持续 ready 后按两轨迹分别对账，拒绝未握手标记和重复项。"
    status: active
  - id: SC-TXRSP-SELECT-LEAF
    requirement: TXRSP-SELECT-PRIORITY
    stimulus: "在相同的空态或非满历史，分别给 Pipe/MSHR valid 组合 00、01、10、11。01 分可握手及门限等待。11 给两源不同的标记和可见字段，并补 Q=16 时 out_ready=0/1。增加顺序见证，在门限等待释放容量后下一沿提交有新标记的 Pipe，再撤 Pipe 让保持的 MSHR 握手。"
    expected: "00 无新增。01 有握手才交付。候选 11 使 MSHR ready 低，容量内只选 Pipe，满时只可能消费旧头。顺序见证按旧项、见证 Pipe、后来握手的 MSHR 交付。"
    oracle: "选择与 ready 的精确规则只据固定闭包表诊断。输入侧标记及真实握手支持无混源、无双写、无待发项提前交付的核对，生产优先级另有缺口。"
    completion: "每分支关闭输入、逐字段排空。只在另一个有实际握手的上升沿记后续 MSHR，满时拒绝标记不得形成消费。"
    status: active
  - id: SC-TXRSP-SELECT-RULE
    requirement: TXRSP-SELECT-PRIORITY
    stimulus: "取得固定 Slice 连接及两个生产者同时发出的许可后，以 Pipe 和 MSHR 的不同身份在同一合格沿提出请求。"
    expected: "按接口合同决定获选源、另一源的等待或重发，并在各自可观察事件追踪。"
    oracle: "待父级独立仲裁规则与可达历史。"
    completion: "由 Slice 及生产者负责人核对独立规则、断言启用和同拍轨迹，逐笔交付或证明竞态不可达。"
    status: deferred
    reason: "需要父级合同判定是否允许双 valid 及谁应优先。闭包诊断只给出实际选择行为。"
  - id: SC-TXRSP-FLOW-STATUS-12
    requirement: TXRSP-FLOW-STATUS-12
    stimulus: "建立 Q=13、out_ready=0、两源 valid=0。逐组由 RequestArb 角色驱动第 1 组、MainPipe 角色驱动第 2 组 io_pipeStatusVec_<i>_*，其他组无效。选择 channel[1]/txChannel[1]=10 或 01，交叉 mshrTask=0/1，关闭 valid 并扰动其他通道位。"
    expected: "状态稳定后同拍采 MSHR ready 与两个 block。候选表在 valid=1 时，mshrTask=0 的 10/01 分别为 010/100，mshrTask=1 的 10/01 分别为 100/010。valid=0 均为 100，无关位扰动不改变向量。"
    oracle: "固定版本 RTL2Spec 及设计检查点的诊断真值表。占用由输入历史给出。真实编码可达性由 OPEN-PARENT-01 承接。"
    completion: "两沿间完成每组配对样本，入口没有提交。随后只排空原有身份。"
    status: active
  - id: SC-TXRSP-FLOW-STATUS-34
    requirement: TXRSP-FLOW-STATUS-34
    stimulus: "固定 Q=13、out_ready=0、两源 valid=0。MainPipe 角色逐一驱动第 3、4 组。令 valid 与 txChannel[1] 为 1，分别以 channel[1]/mshrTask=10、01 命中，用 00、关闭 valid 或关闭 txChannel[1] 作对照，并扰动其余位。"
    expected: "两沿间采稳定三位控制向量，两条命中路径按候选表为 010，缺任一必需项为 100。禁止产生队列副作用。"
    oracle: "固定版本 RTL2Spec 诊断表与独立的占用历史。适用的生产编码和断言仍待查。"
    completion: "各组每个对照都有稳定样本。复原输入后逐一排空原身份。"
    status: active
  - id: SC-TXRSP-FLOW-ENCODING-12
    requirement: TXRSP-FLOW-STATUS-12
    stimulus: "在固定版本 RequestArb 及 MainPipe 的状态生命周期中寻找两种 channel 位不等的沿前状态，核对 mshrTask 与 valid 的实际编码。"
    expected: "按独立状态约定判断该事件是否应计入准入资源。"
    oracle: "待父级状态编码及资源预留合同。"
    completion: "由状态生产者提供固定版连接、历史及断言证据，再复验适用的组 1、2 对照。"
    status: deferred
    reason: "顶层可驱动的相反位和值不证明在真实发出路径上可达。"
  - id: SC-TXRSP-FLOW-ENCODING-34
    requirement: TXRSP-FLOW-STATUS-34
    stimulus: "跟踪 MainPipe 状态级间转移，确定两种或项单独成立以及各门控关闭时的历史。"
    expected: "依据独立生产规则判断各条状态路径是否贡献及何时贡献。"
    oracle: "待 MainPipe 状态合同及 channel 断言的有效性。"
    completion: "由 MainPipe 负责人交付可达轨迹或不可达属性，再检查两组适用的贡献和消费。"
    status: deferred
    reason: "直接拨动状态只能刻画叶端，真实流水历史与断言限定待确认。"
  - id: SC-TXRSP-FLOW-COUNT-LEAF
    requirement: TXRSP-FLOW-HIT-COUNT
    stimulus: "以容量内 Pipe 写入建立 Q=13，保持 out_ready=0、两源 valid=0。RequestArb 与 MainPipe 角色在两沿之间依次给 0、1、2、3、4、3 个命中，前后两次三命中使用相同组合。"
    expected: "按 ready、blockMSHR、blockSinkB 次序采候选向量 100、010、010、011、100、011。样本窗口不产生写入或消费。"
    oracle: "RTL2Spec 候选诊断表及固定占用参考历史。四项贡献的正确位宽和生产可达性单列缺口。"
    completion: "稳定采完各组合，复原状态后仅排空 13 个原身份。"
    status: active
  - id: SC-TXRSP-FLOW-COUNT-RULE
    requirement: TXRSP-FLOW-HIT-COUNT
    stimulus: "索取四组状态对应的父级生命周期与同时命中轨迹或互斥属性，并取得资源计数精度约定。"
    expected: "按独立规则判断四命中是否可出现及其应贡献的条目数。"
    oracle: "待父级状态约束及独立计数宽度依据。"
    completion: "RequestArb、MainPipe 及设计负责人提供证据。可达时用独立贡献期望验证，不可达时保留可绑定的互斥证明。"
    status: deferred
    reason: "叶级四命中回到零的现象无法给出可达性及计数正确性。"
  - id: SC-TXRSP-FLOW-LIMIT-LEAF
    requirement: TXRSP-FLOW-THRESHOLDS
    stimulus: "用实际单源写入历史建立 Q=13、14、15、16，状态组先无命中。再比较 Q=15 加一命中、Q=16 加零至三命中。静态探针保持 out_ready=0，两源无提交，两沿间翻转 Pipe valid 后还原。动态探针令下游在 Q=16 无命中时消费一个旧头，比较沿前 011 与沿后 Q=15 的 010；另在 MSHR-WAIT-NEXT 记录从 14 降到 13 的沿前、沿后和下一沿。"
    expected: "无 Pipe valid 时固定闭包候选按 T=13、14、15、16 分别为 100、010、010、011，T=17 至 19 保持 011。Pipe valid 抑制 ready 而两路 block 不变。消费导致的占用变化只影响沿后资格。"
    oracle: "以输入历史建立 Q，T 和具体控制向量仅引用固定闭包候选表。实际入口和出口握手单独记账。"
    completion: "记录两个边界的升降或恢复及高区间采样，探窗禁止任何新接受。受控释放后按身份排空，顺序交叉引用 PIPE-CAPACITY 与 FULL-HISTORY。"
    status: active
  - id: SC-TXRSP-FLOW-LIMIT-RULE
    requirement: TXRSP-FLOW-THRESHOLDS
    stimulus: "取得资源预留单位、门限、消费者受阻请求类型和采样沿，在 RequestArb 产生同历程的门限上下交易。"
    expected: "预期具体门限值、相位和阻塞类别由独立接口合同给出。"
    oracle: "待资源容量与两路 block 的独立消费规则。"
    completion: "由 RequestArb 和设计负责人提供固定版本合同及行为轨迹，分别对账两类请求的真实接受和恢复。"
    status: deferred
    reason: "叶端 14、16 指示是候选实现，缺外部依据判其精确值以及实际阻止对象。"
  - id: SC-TXRSP-PIPE-FIELDS
    requirement: TXRSP-OUT-PIPE-FIELDS
    stimulus: "MainPipe 在复位释放、非满的单源沿提交非对称 tgtID、txnID、dbID、resp、fwdState、pCrdType 和 traceTag。配对变化 denied、chiOpcode 高二位，另改低五位中的一位作阳性。改变高位的样本仅为位宽压力。"
    expected: "出口有效时逐项比较七个传递字段。候选投影在 denied=0/1 时给出 respErr=00/11，opcode 只呈现低五位。其余字段保持对应输入或各自诊断常量。"
    oracle: "输入创建的原始字段和配对差分支持透传。opcode 裁剪与 denied 转换的精确候选值依据固定闭包，协议与生成语义见 OPEN。"
    completion: "在有效窗口采 12 个字段，握手沿逐项对账。高位对照有效向量相同、低位阳性有变化，检查无错位、遗漏和重复。"
    status: active
  - id: SC-TXRSP-MSHR-FIELDS
    requirement: TXRSP-OUT-MSHR-FIELDS
    stimulus: "MSHR 在正常 valid/ready 握手沿发送独立标记和不对称 tgtID、txnID、opcode、traceTag。前置和交错提交 Pipe，令 Pipe denied=1 且 resp、fwdState、dbID、pCrdType 非零，在有效出口检查 Pipe 的这五个字段，包含 denied 的候选投影 respErr。以成功的自然读写序号让 MSHR 复用先前有非零 Pipe 字的槽。"
    expected: "有效 MSHR 队首的四个透传字段来自握手沿输入。候选映射的五个源相关字段 respErr、resp、fwdState、dbID、pCrdType 为零，另比较公共常量。"
    oracle: "输入字段与自然数队列事件支持身份、顺序和保真。补零仅据固定闭包表诊断，槽位信息可用于定位。"
    completion: "按每个正常握手逐字段排空。两源有意保留非零对照，禁止混入上一个 Pipe 的字段、错配源或多交付。"
    status: active
  - id: SC-TXRSP-PACKING-LEAF
    requirement: TXRSP-OUT-PACKING
    stimulus: "分别用两源驱动有效事务。MainPipe 的两条隔离轨迹固定其他字段、时间及可见标记，仅变化 srcID[10:0]。用相邻可见字段的单一位变化作阳性对照。"
    expected: "有效 io_out_bits 中 qos、cBusy、tagOp 按候选布局为零。两条只改变 srcID 的轨迹有效输出相同，阳性仅在目标位变化。"
    oracle: "对照由输入侧选定差异。零值与缺失 srcID 的候选范围来自精确端口表和已验收检查点，生成意图与下游重构尚待独立合同。"
    completion: "每条轨迹完整消费且比对全部有效字段；空态不比较常量或 RAM 内容。"
    status: active
  - id: SC-TXRSP-DELIVERY-HOLD-DRAIN
    requirement: TXRSP-OUT-CONSUME
    stimulus: "由两种单源提交建立不同可见标记的非空历史。出口接收端置 io_out_ready=0 多个沿，保持及追加两种历史各做一组。随后停源并持续 ready。"
    expected: "每个背压沿有有效头，12 个有效字段稳定，零消费。释放首沿仍消费原头，之后按 FIFO 逐沿交付其余项。"
    oracle: "独立有序输入历史、出口背压隔离和真实握手，期待的旧头不从 DUT 第一次 head 快照导入。"
    completion: "检查每个保持窗口的整体向量，实际握手先比较再出账，耗尽后至少两个空观察沿。发现未结清项、重复或幽灵头时保留差异。"
    status: active
  - id: SC-TXRSP-INVALID-LEAF
    requirement: TXRSP-OUT-INVALID
    stimulus: "初始复位、自然排空及有在途后复位各建立一个空窗，下游对 ready=0/1 分别采样。以不同旧标签选择历史，并比较后续新身份。"
    expected: "沿前 out_valid 为 0 时无本层消费。无效 payload 稳定或变化均可。随后有效时恢复全字段检查。"
    oracle: "有效握手与独立输入历史，只支持叶端门控及验证设施的比较条件。"
    completion: "多个空沿不增加消费计数。新项后续真实消费一次，已消费或已清空的旧标记无回流。"
    status: active
  - id: SC-TXRSP-EMPTY-FIRST
    requirement: TXRSP-QUEUE-EMPTY
    stimulus: "用初始及自然排空两种历史建立 Q=0，让接收端 ready=1，MainPipe 单源提交首项，另用 MSHR 真实握手复例。配无提交的空态和有旧头的并发对照。"
    expected: "首写沿前 out_valid 低，该沿无消费。沿后稳定时新头有效，下一正常上升沿才可能消费首项。"
    oracle: "空历史、独立首项标签和沿前握手定界。无同沿直通按候选同步队列时序检查。"
    completion: "分别比较首写沿前、沿后和下一沿。首项仅消费一次，随后两个空沿无额外交付。"
    status: active
  - id: SC-TXRSP-FULL-HISTORY
    requirement: TXRSP-QUEUE-FULL
    stimulus: "MainPipe 在 out_ready=0 时逐沿填入 16 个不同标记。满时仍背压提交 A，下一沿 ready=1 与旧头消费同沿提交 B。释放出容量后下一沿提交 C。A/B 属端口压力；用 Q=15 可读写的历史及 Q=15 加一命中交叉对照。"
    expected: "沿前满时 A/B 不形成有效项，ready=1 的满态沿只消费旧头。下一沿容量允许时 C 入队。两组相同阻塞向量的 Q=15 与 16 历史仍有不同容量结果。"
    oracle: "有序输入历史与固定容量给出候选准入。对比正常域和端口压力；不把 block、内部写使能或输出标签当作 Pipe 回执。"
    completion: "消费旧头后继续有界排空。原 16 项加 C 都且各一次，A/B 禁止出现。核对正常容量内对照实际到达。"
    status: active
  - id: SC-TXRSP-CONCURRENT-OLD-NEW
    requirement: TXRSP-QUEUE-CONCURRENT
    stimulus: "端口历史分别建立 Q=1、Q=15，以 Pipe 新身份和 io_out_ready=1 同沿，并在 Q<14、状态无命中的一组给有效 MSHR 握手。旧队首与新提交使用不同身份与字段。"
    expected: "沿前有效负载仍是旧头，参考历史先移除一项再追加新输入。Q 守恒；Q=1 时沿后是新头，Q=15 时沿后仍是更早的旧项。"
    oracle: "从已接受输入推导的有序列表和同拍输出握手。相对年龄由输入序号给定，不取自槽位。"
    completion: "检查当前沿真正消费的是旧头，随后持续 ready 排空，并查空窗。禁止直通、覆盖及任一方向丢事件。"
    status: active
  - id: SC-TXRSP-WRAP-AGE
    requirement: TXRSP-QUEUE-WRAP
    stimulus: "从已知空态用真实事件在 Q=1、Q=15 组织长串同沿入出队，插入单侧操作让读、写回卷发生在不同沿。跨读写各自第 15/16/17 次及第 31/32/33 次，交叉合法空、满历史。"
    expected: "可见身份一直按输入年龄有序且各交付一次。空无有效头，满有旧头且容量受限。换槽不改变事务身份。"
    oracle: "输入侧标记、有序列表和自然数事件计数。内部地址和指针只供定位。"
    completion: "读写均跨过两个边界，停源排空，核对全部序列及空窗无副作用。配对无回卷短历史查检查器基线。"
    status: active
  - id: SC-TXRSP-RESET-ASYNC-EPOCH
    requirement: TXRSP-RESET-LOGICAL
    stimulus: "复位控制端在两个 clock 上升沿之间从低拉高 reset，分别选空态、有未消费旧身份的历史。两源 valid=0 且隔离接收端。保持高跨一沿，低电平释放后才让 MainPipe 发送不同 epoch 的新标记。另取相同旧历史无复位对照。"
    expected: "候选叶端异步逻辑清空要求下一时钟沿之前 out_valid 已低。释放后首写前仍为空，只在后续有效握手见新标记。无复位时同一旧头仍可读。"
    oracle: "复位前后独立输入身份和无时钟隔离确定差异窗口。逻辑清空相位按固定闭包候选。系统在途终态保留 OPEN。"
    completion: "记录断言前、稳定后且无 clock 沿、保持及释放后的样本，受控排空只消费新项，无旧项回流。"
    status: active
  - id: SC-TXRSP-RESET-RAM-VISIBLE
    requirement: TXRSP-RESET-RAM
    stimulus: "先高 reset 稳定至空态。保持期间用两条同历史轨迹，分别无入口请求及只有 Pipe 携不同于复位前旧项的标记跨一个 clock 上升沿。撤下 valid、释放 reset 后再提交独立新标记。"
    expected: "保持期 out_valid 为 0。尝试写入的标记与旧标记均不能在释放后形成有效消费，新项在自己的正常沿后才可交付。"
    oracle: "受控复位隔离窗口和跨 epoch 的三个独立输入标记。顶层无效读值允许变化，仅为诊断线索。"
    completion: "采跨沿前后控制，复位保持期不计正常接受。释放后有界排空，检查实际交付只有新项。"
    status: active
  - id: SC-TXRSP-RESET-RAM-INTERNAL
    requirement: TXRSP-RESET-RAM
    stimulus: "沿用复位保持期的无请求及跨沿 Pipe 请求对照，在相同 reset 相位取得原生内部观察。"
    expected: "候选诊断在写入沿采 W0_en、W0_addr、W0_data 及沿后第 0 槽读结果，分开异步清空及同步写入。"
    oracle: "固定 RTL 的写入候选，仅用于归因。独立系统屏蔽仍见 OPEN-RESET-01。"
    completion: "验证侧需取得可读的构建内部信号或可绑定的独立属性证据，逐沿记录请求对照。顶层无效字的相同或不同都不足以关闭。"
    status: deferred
    reason: "缺可直接确认 RAM 是否被写的内部观察，叶端的有效性结果不能证明存储无写。"
  - id: SC-TXRSP-RESET-FLOW-COMB
    requirement: TXRSP-FLOW-RESET
    stimulus: "在真实 Q=16、状态无命中历史下由复位控制端在两 clock 上升沿之间断言。稳定后只在沿间改变 Pipe valid、状态 vec，再复原控制；跨沿请求只走 RESET-RAM-VISIBLE。接收端隔离。"
    expected: "复位前候选三位向量为 011。稳定高 reset 时两路 block 为低，Pipe valid=0/1 时稳定向量相应为 100/000。"
    oracle: "从隔离窗与复位前输入历史定位相位，精确组合向量据闭包诊断表。复位期 ready 不构成系统接受。"
    completion: "分别采断言前、无时钟断言后、保持期两种向量及释放后的正常控制和新项。无正常复位期账项。"
    status: active
  - id: SC-TXRSP-OPEN-CHI-FIELDS
    requirement: OPEN-CHI-01
    stimulus: "由协议及接口负责人提供本轮固定的 IHI 0050E.b 适用条款、配置及源侧编码，再以合法 opcode、字段适用和不适用、正常和拒绝响应做配对。"
    expected: "在 MainPipe 或 MSHR 发出、叶端有效出口握手与可观测对端核对适用字段、响应及错误编码。"
    oracle: "待独立 CHI 条款及当前编码合同。位宽与闭包诊断只能定位候选映射。"
    completion: "操作者将独立原件加入启动输入并重启复核。协议和接口负责人按 opcode、字段角色及真实消费比对，补齐已接受响应的依赖。"
    status: deferred
    reason: "当前缺原件和逐 opcode 条件，合法字段、拒绝编码和错误语义无法验收。"
  - id: SC-TXRSP-CHI-LINK-DELIVERY
    requirement: OPEN-CHI-01
    stimulus: "集成端让真实源产生带可区分身份的 RSP，按适用信贷与链路状态驱动发送及接收。"
    expected: "按链路侧完成点观察实际传输、错误端到端语义、匹配、信贷变化。"
    oracle: "待 CHI 系统及消费者合同与版本绑定的集成证据。"
    completion: "集成及协议负责人把叶端握手到链路接收逐笔配对，检查信贷和最终去向。"
    status: out-of-domain
    reason: "TXRSP 顶层只导出叶端 ready/valid。链路事件和信贷归集成层，OPEN-CHI-01 仍待该层关闭。"
  - id: SC-TXRSP-OPEN-PARENT-PRODUCTION
    requirement: OPEN-PARENT-01
    stimulus: "取得固定 Slice.scala 81–82、TXRSP.scala 44–80、父级连线及断言配置后，在 MainPipe、MSHR、RequestArb 的真实历史中逐条核对容量、双 valid、等待保持/撤回重发、四组状态以及两路 block 的消费。"
    expected: "按父级合同判定合法历史的发出、接受、拒绝、重试或不可达。每个 block 的消费须对应实际 RequestArb 请求类型及边沿。"
    oracle: "待固定父级合同、连线和可绑定属性或集成轨迹，历史交接稿仅给索引。"
    completion: "由 Slice 与源和接收端负责人给出满时 Pipe 无损保障、MSHR 终态、竞争和四命中可达性、实际阻塞及恢复。可达场景逐身份闭合，不可达场景附独立约束。"
    status: deferred
    reason: "现有叶端端口压力只能隔离本层，生产合法性、仲裁、精确资源规则和进展均待证。"
  - id: SC-TXRSP-OPEN-GEN-MAPPING
    requirement: OPEN-GEN-01
    stimulus: "按固定生成配置追 MainPipe/MSHR 字段 writer、队列入出端及共享出口 reader，按适用 opcode 选择区分用值。"
    expected: "逐位追踪 srcID、opcode 高位、respErr、零值及 62 位布局，到实际对端确认重构或省略依据。"
    oracle: "待生成原件和独立接口字段合同。"
    completion: "生成与共享出口负责人提供固定源码与合同，验证缺失位承接或具体不适用条款，并对每个有效身份核对无静默截断或串位。"
    status: deferred
    reason: "叶端只有 12 个出口字段，无法判断 srcID 承接、裁剪及常量的设计意图。"
  - id: SC-TXRSP-OPEN-RESET-SYSTEM
    requirement: OPEN-RESET-01
    stimulus: "系统复位负责人定义断言、生效、保持、释放和窗口内允许发出。在真实集成历史保留旧、新 epoch 身份，记录源、接收端与复位事件。"
    expected: "按合同判断该窗口的真实接受屏蔽、已接受项取消或重放及恢复，追踪每项去向。"
    oracle: "待独立系统复位及集成接口合同。组合 ready 与 RAM 活动只能定位。"
    completion: "负责人提供版本绑定轨迹或属性，旧项逐笔到达合同终态，新项有效交付，检查无幽灵响应、重复或错误接收。"
    status: deferred
    reason: "本层异步清空可独立观察，系统事务在复位期间的终态、屏蔽和重放仍待证明。"
  - id: SC-TXRSP-OPEN-VALID-CONSUMER
    requirement: OPEN-VALID-01
    stimulus: "消费者负责人给出规则后，使真实出口 reader 遇到不同旧 RAM 内容的无效窗口，随后送入有不同标记的有效项。"
    expected: "用叶端控制与实际消费者读、接受、提交或其他可见副作用对齐，检查无效窗口无记录和提交。"
    oracle: "待消费者独立规则与可观察事件定义。"
    completion: "由出口消费者与验证侧通过可绑定属性或集成轨迹确认门控，随后对账新有效项一次。"
    status: deferred
    reason: "叶端无握手义务可检查，消费者禁止副作用仍需要对端证据。"
  - id: SC-TXRSP-OPEN-QUEUE-EVIDENCE
    requirement: OPEN-QUEUE-01
    stimulus: "执行空、满、背压、并发、回卷及约定复位的 active 历史，记录沿前入口和出口事件、沿后稳定观察，父级未知样本带诊断标签。"
    expected: "以独立事务列表核对两个子模块形成的接受、交付与有效字段稳定。必要时把观察绑定到队列/RAM 的写入及组合读时序。"
    oracle: "待基于当前构建的有签名独立 FIFO 执行轨迹，或覆盖两模块接口的可绑定独立属性证据。"
    completion: "验证侧绑定 RTL、原生构建、种子、精确节点、签名运行、轨迹与完成义务，复核所有适用边界，无未结项或额外身份。"
    status: deferred
    reason: "既有源码复核不足以给出 Queue16_CHIRSP 和 RAM 的完整独立时序证据。"
```


### 父级首拍 CompAck 的叶端回放

`SC-TXRSP-EMPTY-FIRST` 的补充用例 `tests/test_txrsp_scenarios.py::test_first_packet_compack_replay` 选取 076 L2Top 的 `ack-adj`、`ack-gap` 和 `ack-late` 三笔隔离轨迹。适用历史是地址 0x80020000 的 AcquireBlock NtoB、需要 CompAck 的 ReadNotSharedDirty (0x26) 及两拍组合 CompData。IHI 0050E.b §2.3 第 2-40 页与 Allocating Read 第 2-44 页允许从匹配首拍开始确认，不要求提前发送。CompAck 的 TgtID/TxnID 独立取自该首拍的 HomeNID/DBID，Opcode 按 RSP 表 13-14 取 0x02，其他适用的零字段按表 A-8 比较。 [父级原件与协议来源](../../../manifest/txrsp.json)

父级波形按严格沿前值关联实际请求、两个 DataID、MSHR lane 0 的 RXDAT 事件、MSHR 与 TXRSP 的入口及出口握手。叶端用已录得的 MSHR 负载、相对时序和出口 ready 回放，同拍实取接受和交付，校对独立身份与恰好一次交付，随后验证静默。父级读结清另外核对两拍 GrantData 的数据、source、sink 和匹配的 E 通道 GrantAck。四项隔离反对照在同一账本中检出首拍前确认、错误 TxnID、重复确认和缺末拍的未结清。允许晚于末拍确认的账本对照独立于实际叶端回放。 [实现及节点](../../../manifest/txrsp.json)

三份轨迹的 HomeNID 2／DBID 0x50f 来自受控对端。同号异目标的既有完整读策略和反例继续适用。HomeNID 0x73 的父级分配、双源同时生产、其他应答类别及完整功能组缺口继续由既有 OPEN 和复核记录承接。 [阶段复核](../../../manifest/txrsp.json)
