# directory 验证规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `Directory` · [来源与回归证据](../../../manifest/directory.json)

标签 ECC 生成和校验的组合表达式重排。保留元数据隔离、并发回填和占用回放，增加零、最高位、全一及交替位标签的写后命中检查。干净读回不能证明所有多位错误均可检测，父级证据不足的用例仍按 UNCERTAIN 记录。

使用 UCV 的原生构建，种子 1，单 worker，选择该 DUT 的全部测试。按物理行汇总原始行及分支计数，门槛 60%，保留分支与翻转原始统计。功能组按原有目标登记。未闭合项保留，资产验收不代表硬件签核。

父级回放需要 `pywellen==0.25.7` 和历史证据。将本地配置 `historical_roots.l2` 指向包含 `directory/operator_inputs/` 与 `directory/inputs/` 的证据根，数据来自 `task-000013`。输入仅作刺激来源，运行结果由当前 RTL 重新生成。

### 本次 UCV 回归范围

本次保留前次交付摘要中的 100 个用例节点，当前完整选择共 105 个，包含环境自检。相对前次摘要增加 5 个节点，其中包括预置工程已有的增量。原始行命中 602/612（98.37%），未排除生成封装。功能覆盖率为 100.00%。用例统计为 95 PASS、10 UNCERTAIN。

## 历史合同与证据范围（task-000013）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

本规格面向 `dut:l2/directory` 的 CoupledL2 Directory（`public-292ba8ef6 / DefaultConfig`）。场景和矩阵记录验证计划及范围处置，所有实测判定由后续真实 DUT 回执给出。[设计主规格](../design/directory.md) · [来源逐行映射](../../../manifest/directory.json)

## 事务、采样与结清

- 功能定向场景在清扫候选窗口外运行，命令和写端默认空闲，hold 释放。复位后至少预留完整的 512 个候选清扫边沿及流水空拍。使用已知写入建立数据前态。清扫完整性、父级准入时刻和复位保留分别取证。仅采用可追溯的常规生产者编码、单 way 写及已建立的唯一 tag 命中。无法证实编码、顺序或并发许可的分支落入对应 gap。
- E0 是 `clock` 上升沿。RequestArb 角色在边沿前提供 `io_read_valid` 和 `io_read_bits_*`，仅 `valid && ready` 同高构成接受。账本按复位轮次、接受边沿及序号分配 UID，另保存 set、tag、类型、replacerInfo、适用的 mshrId 和掩码。拒绝、等待和资格分别记录，预期应被接受的正向样本在预算内收不到握手也留缺口证据。只有输入侧事务历史能创建预期义务。
- E0 后稳定采 s2，下一上升沿 E1 后稳定采 s3。监视器在同一快照采普通 `io_resp_valid`、替换 `io_replResp_valid`、适用字段及无独立 valid 的侧带，然后对账。普通按接受序和 set/replacerInfo 匹配，替换另匹配 `mshrId`。这是叶端采样计划，MainPipe 和 MSHRCtl 的真实消费窗由 CK-OPEN-002 关闭。valid-only 每拍可有新事件，孤立 refill 的 E2 hold 是单独的持续电平，不增加反馈计数。
- 写通道送单拍意图。写义务以边沿、通道、set 与 wayOH 建立，实际访问由批准的使能/行/mask 证据或可区分的后继读回结清。MBIST 按命令边沿、阵列 ID、bank、行和选路窗口独立结算 ack、访问与回读。连续采样覆盖等待、空拍和尾窗。普通与替换响应的候选尾窗到最后一个相关 E3，写和 MBIST 另给出有限读回序列，清扫观察覆盖完整模板候选窗，父级时限须由独立合同给定。
- 每个通道检查应到未到、无预期 valid、重复事件、错身份、字段差异和尾窗仍未偿付。保留带不同测值的目标与哨兵，排除 stale read 假装新读、全掩码假装单 way、不同 bank 别名及相邻事务串线。覆盖样本关联实际接受及适用的观察和比较，单次命中仅为对应事务和字段提供证据。

## 行为族与适用结果

结构化 `behavior_matrix` 按场景逐结果保留细项。下表从行为族及原检查点反向索引场景。

| 行为族 | 检查点和场景 | 选择与结果域 |
| --- | --- | --- |
| G-RESET | CK-RESET → S-RESET-EPOCH、S-RESET-OUTSTANDING；CK-SWEEP → S-RESET-SWEEP；CK-OPEN-001 → S-OPEN-RESET | 空闲复位和首笔新请求计划比较。按同一历史成对改变在途取消或重复复位，清扫另辨计数、实际写及保留，等待独立合同和真实访问。 |
| G-ACCEPT | CK-HOLD-REQ → S-INGRESS-ACCEPT、S-INGRESS-BLOCK；CK-OPEN-002 → S-OPEN-CONSUMERS | 孤立、无 valid、实际接受的并行读按握手归属。相同 set、同 bank 异 set、异 bank 区分完整地址/银行判断，精确许可及保持/撤回留缺口。 |
| G-ARRAY | CK-BANK → S-ARRAY-ISOLATION、S-ARRAY-ACCESS；CK-SWEEP、CK-MBIST 提供各自访问窗口 | 两 bank、首尾及邻行的地址哨兵用于 tag/meta 读回。四类实际访问与清扫、hold、接管交叉需要批准观察和模式条款。 |
| G-RESPONSE | CK-RESPONSE → S-RESP-FRAMING、S-RESP-REFILL；CK-OPEN-002 → S-OPEN-CONSUMERS | 孤立、bubble、相邻普通按实际接受对账。已纳入孤立冷行 ID0 的双 valid 与 hold 尾拍。相邻异 ID、完整路由和父级消费留缺口。 |
| G-LOOKUP | CK-HIT → S-LOOKUP-HISTORY；CK-OPEN-003 → S-OPEN-ENCODING | 唯一有效命中、同 tag 无效、有效异 tag 分别比较。普通 miss 未签认载荷和多重有效匹配留缺口。 |
| G-UPDATE | CK-MASK → S-WRITE-ISOLATION、S-WRITE-PAIR；CK-OPEN-003 → S-OPEN-ENCODING | 比较单路写与未选项保持，以及冷回填同 set、同 way 的 tag/meta 同写。异目标并写及扩展掩码待生产者许可。 |
| G-CMO | CK-CMO → S-CMO-SOURCES；CK-OPEN-003 → S-OPEN-ENCODING | 指定 way 和原始命中的主/旁路分流、无效指定及原始无匹配分别处置。生产、侧带与错误消费条款缺失。 |
| G-RETRY | CK-OCC → S-OCC-MATCH；CK-RESPONSE → S-RESP-REFILL；CK-OPEN-004 → S-OPEN-REISSUE、S-OPEN-GRANT | 一空/全忙先辨 E0 快转和同身份 E1 反馈，前序保留再交叉相邻/bubble。父级实际重发和系统 Grant 按各自层级取证。 |
| G-POLICY | CK-CHOICE → S-REPLACE-CHOICE；CK-POLICY → S-REPLACE-UPDATE | 比较获准空候选、PSEL 未饱和分区变化与实际宏访问。回退、重试、独立命中更新和存储值规则保留缺口。 |
| G-ERROR | CK-METERR → S-ERROR-META；CK-CODE → S-ERROR-CODE；CK-OPEN-005 → S-OPEN-ERROR | 叶端比较合法写入标记的读回。标记完整生产域、注错和分类、门控及上层处置各需独立来源。 |
| G-MBIST | CK-MBIST → S-MBIST-SINGLE、S-MBIST-CONTROL；CK-OPEN-006 → S-OPEN-DFT、S-OPEN-DFT-MACRO | M0 ack、M1 操作及 M2 数据分开处置。模式交叠、广播及非法 ID 需签认，物理宏和 DFT 由集成层验收。 |

## 判据、定向样本与剩余范围

| 判据及来源 | 适用域 | 可区分的错误 |
| --- | --- | --- |
| 测试输入的写入记录及固定样本前态 | 完整 10 位 set 和逻辑 way 为键，分别保存 30 位 tag 和十个 metadata 字段。只比较已建立并可读回的合法数据。 | 漏写、更新串 way、误开全部 lane、跨 bank 别名、陈旧响应、忽略 tag 或忽略失效。 |
| 源端实际握手及输入字段守恒 | 独立于 DUT 返回 ID 记账，支持已接受身份的次数、适用字段及次序检查。 | 无接受的额外响应、漏响应、逐周期计数丢失、普通和替换通道串线。 |
| 启动输入的已验收 RTL2Spec 及补充设计 | 提供配置、位宽、结构和 E0/E1、M0–M2 的候选观察窗。11 条 P 要求维持 inferred，6 条独立合同继续 OPEN。 | 静态定位帮助构造相异历史。CMO 适用窗、占用/策略、错误分类和 DFT 语义的正确预期仍需签认。 |

1024 set、8 way 与 30 位 tag 的组合很大，先定向取首末行、相邻行、两 bank 同行、way 0/7 和 tag 宏分组边界 3/4。用区分性的非零前态交叉地址、bank、掩码与命中结果，避免不同机制恰好返回相同数据。并发以孤立、bubble、相邻和同拍争用的成对历史为单位。占用用 0/1/7/8 及单条资格变化定位空闲边界，按合同再覆盖保留与重发。MBIST 合同到位后应逐个覆盖十个物理目标与四类宽度。更大的合法参数空间可在确定性边界之外使用可复跑种子的分层抽样，保持目标、未选项、UID 和有效比较检查。抽样只给实际样本的证据。

未签认域包括任意编码、重复有效 tag、零或多位写掩码、读掩码语义、普通 miss 消费、剩余 MSHR 字段的协议用途、跨 set 保留、注错、广播、物理 DFT 和模式交叠。新增可达行为或字段用途时，核对设计来源与矩阵，再同步实际覆盖实现和一致性自检。后续自检对账 11 个行为族、17 条要求、20 个检查点、所有场景与结果域，以及 active 场景的节点、实际观察和完成义务。超域和缺口的关闭由对应场景记录。

覆盖使用已登记政策，原生行 99%、分支 99%、翻转 90%，uc-toffee 每个正权重 group、point 和 cross 默认 100%，仅按验证合同显式声明的例外适用。签名回执与同轮覆盖支持后续报告交付，硬件验收还需合法可达、独立比较、完整结清及适用 OPEN 的独立关闭证据。[覆盖政策](../../../manifest/directory.json)

## 叶端定向执行和生产资格

- 跨 bank 同拍的两种方向分别由 `test_cross_bank_read_and_single_way_write` 的 `read0-write1`、`read1-write0` 参数节点执行。以写前四项已知读回为对照，在同一实际 E0 核对普通接受和另一 bank 的单 way meta 写意图。E1 比较读 bank 原值，随后按独立历史逐字段比较写目标的别名变化、未选 way、邻行及原读 bank 同本地行同 way 的写后保持，所有 UID 结清至末笔 E3。覆盖入口要求这些完整的前后比较凭据，移除写后另 bank 读回凭据应拒绝采样资格。环境自检只扰动后续另 bank 的 metadata.alias，验证监视器比较能拒绝迟到的错 bank 写可见结果。此处任意 alias 更新缺同基线生产许可与对应逐拍发射轨迹。两节点即使字段比较通过也保留 UNCERTAIN，该刺激域仍属 OPEN-002/003。追加的准确 Release 样本另见下文。
- `test_metadata_marks_read_back_independently_of_ordinary_error` 的 `tag-mark`、`data-mark` 参数节点从零标记出发，分别只改变一个可编码的标记位，以同 epoch 未选 way 的写前及写后读取作为保持对照，目标和邻项均逐 UID 核对 E1 全部命中字段与 E3 结清。比较器检查同一未改写 tag 的两个普通 error 相等，成功后才在两笔回执中登记 error 字段和相互匹配的对端 UID。覆盖入口要求本次实际成对凭据和同一监测窗口的邻项前后保持，无 error 配对的完整普通字段回执仍不足以采样。环境自检只翻转第二个监视器采样的 error，要求比较器报错。CK-METERR 定位叶端；非零组合的生产资格、绝对错误类别及 snoop 消费留在 OPEN-005。节点即使比较通过也保留 UNCERTAIN，生产资格覆盖不计命中。


- 新增 `test_parent_release_overlaps_other_bank_acquire[edge1136]` 与 `[edge1149]` 对应两份有完整读回的 Release TtoN/AcquireBlock 窗口。叶端以已知写账建立前态，显式驱动 C 目录读和两沿后的 A 读与写意图，保留目标再次读的 13/12 沿间距。父级 A 自己后续的 MainPipe 更新和外围 TL 消费位于切点之外。独立的另 way、邻行和原读 bank 辅助读明确属于叶端控制，采用其自身的初始化账。两 bank 同行同 way 此处 tag 与最终 metadata 相同，另用只读 monitor 采实际两组 metadata 宏内存的 RW0 使能、写模式、行、掩码，在完整监控窗口中只接受一笔正确的 bank/row/mask 写。测试仍逐 UID 比较前后完整字段及末笔 E3，拒绝缺原读 bank 的晚读回及隐蔽重复写到另一 bank 的模拟凭据。两条正式方向 bin 从当前叶端实测采样。[设计适用条件](../design/directory.md#追加的同基线生产者样本) · [两向原件](../../../manifest/directory.json)
- 新增 `test_parent_release_data_marks_only_selected_way`。clean 和 marked 各自复位、初始化同一个目标与邻项，完整执行相同 C ReleaseData 目录读、写意图和 A 读回，保留从写到目标/邻项读接受的 +4/+21 沿间距。叶端以完整 metadata 写 payload 投影 C corrupt 的上游效果，两个历史均有 dirty/state/clients 合法更新，组间唯有 dataErr 变化。宏端访问检查和独立写入账对照目标和未选 way 的前后数据。普通 error 通过五对实际 E1 的相同事务比较及双向 UID 回执结清，拒绝错误对端、缺邻项、其它字段篡改及未获准 tagErr 写。环境自检只改实际 marked 响应的 error 并确认比较器报错；其目的为检错能力验证。仅这组成对历史计 `selected_and_neighbor`，旧 mark-only 的检查仍用于原两条 UNCERTAIN 历史。错误分类、组合标记、实际生产核注错及消费一律保留 OPEN-005。[成对来源](../../../manifest/directory.json) · [独立写入与生产条件](../design/directory.md#追加的同基线生产者样本)

- `test_parent_release_data_ordinary_readback_context` 覆验配对 FST 中第 1141、1158 沿的普通 A 读回。先核两份原件哈希及 RequestArb 到 Directory 的实际接受，使用 `reqSource=3` 的 set12/tag8256 way1 目标和 tag8257 way0 邻项。E1 按实际提交的请求字段与独立前态、写入账核对标记及完整元数据，逐 UID 结清到 E3，并比较各自 clean/marked 的普通 error。样本只限这两个读回。其它 reqSource 编码、替换候选和错误终态的 OPEN 条目保留。[成对来源](../../../manifest/directory.json)

- `test_additional_parent_cold_replay[cross]` 复现两 bank 的冷读与回填。 `[same_set]` 检查 tag8257 和已有 tag8257 的同 set 中冷 tag8256，分别用独立写入建立前态。两个 data 原件的冷窗口逻辑输入相同，由来源自检核对。比较合法接受、MSHR0 有效帧、E1 同 UID 双反馈、E2 hold、E3 结清。替换 way 须属于已知无效集合，且掩码必须与该 way 一致。已合格的实际反馈用于路由 tag/meta 同写，实际宏访问和后续 C 读、Release 写后读及邻项保持分别按输入账核对。两个节点保留 UNCERTAIN。优先级、此地址域的 PSEL、非法/跨 MSHR 域、错误清除与父级消费仍待独立证明。[跨 bank 来源](../../../manifest/directory.json) · [同 set 来源](../../../manifest/directory.json)

- `test_full_set_live_victim_history` 限于同基线独立来源 [满组替换原件](../../../manifest/directory.json)。64 组 set=16g+1（g=0..63），每组先经已知无效前态，预取 tag=8256+g，随后八个同组 I-cache Get tag=8256+g+64n（n=1..8）。逐沿核 RequestArb 和 MSHRCtl 的实际唯一 MSHR0 有效帧、普通/替换 valid、hold 及 MainPipe 完整输入写。前八笔候选须属空路集合，最后一笔须来自八个真实已写入有效项。根据实际选中 way 查询独立写账，比较被逐出 tag 和全部十个 metadata 字段。以合格叶端候选路由同拍写并核实际四类宏访问，每组末逐 UID 读回所有保留项和新增项，并确认逐出 tag miss；无额外响应，义务结清至 E3。11 个原生检错对照分别破坏满组 victim tag 或任一 metadata 字段。场景保留 UNCERTAIN，具体替换优先级、通用 CDP 生产与消费、PSEL/origin 数据策略、全忙/重试、其他 ID 与组合域仍 OPEN。来源独立探索覆盖只作选点依据。

```yaml
kind: verification
dut: directory
behavior_matrix:
- scenario: S-RESET-EPOCH
  outcome: 空闲复位与首个新身份
  status: planned
- scenario: S-RESET-OUTSTANDING
  outcome: 在途普通与 refill 取消
  status: gap
  reason: Slice 需提供合法断言与旧义务终态。
- scenario: S-RESET-OUTSTANDING
  outcome: 重复复位与已写 tag/meta 保留
  status: gap
  reason: Slice 需签认保留和准入规则，再用非零历史读回。
- scenario: S-RESET-SWEEP
  outcome: 两个 bank 首末行有效零写
  status: gap
  reason: 缺批准的预置与独立实际写见证。
- scenario: S-RESET-SWEEP
  outcome: 计数推进但实际写被压制
  status: gap
  reason: DFT 需界定合法交叠与清扫恢复语义。
- scenario: S-INGRESS-ACCEPT
  outcome: 孤立接受与 valid 低对照
  status: planned
- scenario: S-INGRESS-ACCEPT
  outcome: 跨 bank 合法呈递的已接受读对账
  status: planned
- scenario: S-INGRESS-BLOCK
  outcome: 同 set/同 bank 异 set 的写争用
  status: gap
  reason: 独立仲裁优先级和普通/暂存 replacement 资格待签认。
- scenario: S-INGRESS-BLOCK
  outcome: 保持等待/撤回/冲突后释放
  status: gap
  reason: 保持与撤回合同决定哪些历史可驱动。
- scenario: S-INGRESS-BLOCK
  outcome: 零掩码或受抑写意图与真实 SRAM 写分离
  status: gap
  reason: 待生产者确认零掩码、DFT 确认 hold 组合。
- scenario: S-ARRAY-ISOLATION
  outcome: 首尾行与异 bank 同行地址隔离
  status: planned
- scenario: S-ARRAY-ISOLATION
  outcome: 已接受跨 bank 读与目标写读回
  status: planned
- scenario: S-ARRAY-ACCESS
  outcome: 四类阵列访问及真实写仲裁
  status: gap
  reason: 需审批独立观察及内部替换写合法前态。
- scenario: S-ARRAY-ACCESS
  outcome: 清扫、hold 或 MBIST 下地址更新但访问缺失
  status: gap
  reason: DFT 确认合法交叠后按实际操作取证。
- scenario: S-RESP-FRAMING
  outcome: 孤立、bubble 的普通 valid 与身份
  status: planned
- scenario: S-RESP-FRAMING
  outcome: 相邻普通请求逐拍守恒
  status: planned
- scenario: S-RESP-REFILL
  outcome: 普通与替换双 valid 及相邻异 ID
  status: gap
  reason: 单独的 96 笔同基线孤立 ID0 已有可执行证据；相邻且不同 ID 的生产历史和消费算法保持未证。
- scenario: S-RESP-REFILL
  outcome: 孤立 hold 尾拍与相邻覆盖
  status: gap
  reason: 孤立尾拍已比较；相邻覆盖与其它字段的消费者时序保持未证。
- scenario: S-LOOKUP-HISTORY
  outcome: 唯一有效命中的可见载荷
  status: planned
- scenario: S-LOOKUP-HISTORY
  outcome: 同 tag 无效与有效异 tag 的 miss
  status: planned
- scenario: S-LOOKUP-HISTORY
  outcome: 普通 miss 载荷或多重有效匹配
  status: gap
  reason: MainPipe/生产者需签认消费字段及重复 tag 准入。
- scenario: S-WRITE-ISOLATION
  outcome: tag-only 更新和旧 tag 负对照
  status: planned
- scenario: S-WRITE-ISOLATION
  outcome: meta-only 更新与未选项保留
  status: planned
- scenario: S-WRITE-PAIR
  outcome: 同目标/不同目标并行更新
  status: gap
  reason: 所列冷行同目的已纳入；两路异目的写及可见中间态缺独立合同。
- scenario: S-WRITE-PAIR
  outcome: 多位/全零掩码
  status: gap
  reason: 待确认生产合法性与独立写作用。
- scenario: S-CMO-SOURCES
  outcome: A≠B 时主选择与原始匹配分流
  status: gap
  reason: 需 CMO 生产与消费者合同。
- scenario: S-CMO-SOURCES
  outcome: 指定无效、同 way、原始无匹配及普通控制
  status: gap
  reason: 需 invalid 与无匹配侧带适用域。
- scenario: S-CMO-SOURCES
  outcome: CMO 与 refill/错误的交叠
  status: gap
  reason: OPEN-003/005 先确认合法组合和门控。
- scenario: S-OCC-MATCH
  outcome: 空闲/全忙分界及同身份两相反馈
  status: gap
  reason: MSHR 负责人需证明 7/8 合法前态及资格。
- scenario: S-OCC-MATCH
  outcome: 重复、异 set/无效/资格与 E0 后变化
  status: gap
  reason: 待确认 occupancy 生效和采样条款。
- scenario: S-OCC-MATCH
  outcome: 前序同/跨 set hit/refill/retry 保留
  status: gap
  reason: 待确认流水中同拍保留的适用域。
- scenario: S-REPLACE-CHOICE
  outcome: 无效优先、全有效唯一/平局
  status: gap
  reason: 需要独立优先级及替换值的可见前态。
- scenario: S-REPLACE-CHOICE
  outcome: 首选被挡的回退区别于仅一空/全忙
  status: gap
  reason: 需要独立回退规则和合法占用场景。
- scenario: S-REPLACE-UPDATE
  outcome: 成功/重试与独立命中更新的四格
  status: gap
  reason: 冷 miss 成功与普通对照已有定向；重试及独立命中组合缺外部许可和策略。
- scenario: S-REPLACE-UPDATE
  outcome: PSEL 分区/饱和、预取和 origin 前后态
  status: gap
  reason: 合法 unsaturated 分区比较及 origin 写控制已纳入；饱和、预取与 origin 存储值缺独立合同。
- scenario: S-ERROR-META
  outcome: 已知标记在唯一匹配 way 的读回
  status: planned
- scenario: S-ERROR-META
  outcome: 四种标记生产可达、snoop 消费或绝对错误类别
  status: gap
  reason: 可靠性/生产者需签认标记组合和错误用途。
- scenario: S-ERROR-CODE
  outcome: 检查位/比较位干扰与干净对照
  status: gap
  reason: 缺独立码字规范、注错许可及完整读回。
- scenario: S-ERROR-CODE
  outcome: state、CMO、无匹配及 snoop 门控
  status: gap
  reason: 需各消费者与 miss 适用条款。
- scenario: S-MBIST-SINGLE
  outcome: 单 ID ack 与实际访问分离
  status: gap
  reason: 需 DFT 的 ID 和 M0/M1 合法合同。
- scenario: S-MBIST-SINGLE
  outcome: 两地址分离及 M2 目标/未选读回
  status: gap
  reason: 需地址、数据掩码和保持选路的有效窗合同。
- scenario: S-MBIST-CONTROL
  outcome: 实时 hold 时 ack 与落库分离
  status: gap
  reason: 需合法 hold 时序、读回和写屏蔽合同。
- scenario: S-MBIST-CONTROL
  outcome: 广播/非法 ID/接管处置
  status: gap
  reason: 需 DFT/MBIST 独立指令与互斥规则。
- scenario: S-OPEN-RESET
  outcome: 父级准入、复位终态与保留
  status: gap
  reason: Slice/DFT 提供合同，并结合 CK-RESET/CK-SWEEP 的边界和读回轨迹。
- scenario: S-OPEN-CONSUMERS
  outcome: 背压期间保持或许可撤回
  status: gap
  reason: RequestArb 需提供实际发射合同。
- scenario: S-OPEN-CONSUMERS
  outcome: 有效任务的 hint、s3 路由、miss/旁路及 hold 消费
  status: gap
  reason: MainPipe/MSHRCtl 提供签认合同和同基线动态轨迹。
- scenario: S-OPEN-ENCODING
  outcome: 合法编码、重复 tag、读写掩码及双写/CMO 适用
  status: gap
  reason: 由 Directory 与生产者交付条款和实际历史；涉及重发的掩码另见 CK-OPEN-004。
- scenario: S-OPEN-REISSUE
  outcome: 容量变化后的同身份匹配重发
  status: gap
  reason: MSHR/RequestArb 提供独立规则和实际新 E0，叶端 wayMask 只有静态声明。
- scenario: S-OPEN-GRANT
  outcome: 系统 refill、数据与 Grant 完成
  status: out-of-domain
  reason: Slice/数据路径负责人从集成接口提供真实完成证据。
- scenario: S-OPEN-ERROR
  outcome: 受控错误的分类、消费、上报或恢复
  status: gap
  reason: 可靠性和消费者需交付独立合同、批准注入与动态证据。
- scenario: S-OPEN-DFT
  outcome: 合法互斥、指令选择、实时 hold 与回读窗口
  status: gap
  reason: MBIST/DFT/Slice 提供签认条款和准许的阵列访问观察。
- scenario: S-OPEN-DFT-MACRO
  outcome: 物理宏、时钟、低功耗及 DFT 签核
  status: out-of-domain
  reason: 目标宏及 DFT 集成层独立取证，数字访问与 hold 仍留在本叶端范围。
- scenario: S-RESP-REFILL
  outcome: 孤立冷行 ID0 双反馈与仅 hold 尾窗
  status: planned
- scenario: S-WRITE-PAIR
  outcome: 冷行同 set 同 way tag/meta 写与 Release 读回
  status: planned
- scenario: S-REPLACE-UPDATE
  outcome: 96 笔冷行 PSEL 增减与保持及替换宏实际访问
  status: planned
scenarios:
- id: S-RESET-EPOCH
  requirement: P-RESET
  status: active
  stimulus: Slice 复位角色在已知无未偿事务且没有业务 valid 或 MBIST 请求时断言高电平 reset，hold 释放。释放后保持静默，先等各模板完整的候选清扫窗口并留空拍，再由 RequestArb 在 io_read_*
    提交已初始化后可判定的新普通查询。另跑相同空闲历史而无第二次 reset 的对照。
  expected: 空闲和复位后的静默期均无普通或替换响应；首笔真实接受的新请求恰有一笔同身份普通响应。该比较只覆盖空闲复位的请求隔离。
  oracle: 输入发射历史、握手接受集合与独立写入账。清扫等待是静态相位定位，父级准入及存储是否保留另见 CK-OPEN-001。
  completion: 监视器连续采两路 valid 并按复位轮次隔离身份；在首个新 E0 后 E1 候选窗对账，再采至 E3。无接受却有有效、缺首笔响应或静默结束时还有未偿身份均单独报告。
- id: S-RESET-OUTSTANDING
  requirement: P-RESET
  status: deferred
  stimulus: 由 Slice 批准后成对送普通及 refill，并在实际 E0 与 E1 之间将 reset 拉高。与相同前态无复位对照，观察释放后空拍直到新 UID；另读回复位前已写入的目标及邻项。
  expected: 比较独立约定的旧身份取消、辅助历史终止和 tag/meta 保留；区分普通 valid、替换 valid、hold 和快转是否受取消限定。
  oracle: 待 Slice 复位及保留合同。设计规格与 RTL2Spec 的异步清位描述用于选采样点。
  completion: 从断言前到首个新 E1 逐拍对两路 valid、io_replResp_bits_validHold、io_retryFastFwd，另结清正确 epoch 的读回。复位期间禁止新流量，以约定的静默及终止窗口拒绝旧
    UID 冒领。
  reason: OPEN-001 缺在途取消、数据保留和父级重新准入合同；现阶段无法判定在途终态或已有存储是否必须保留。
- id: S-RESET-SWEEP
  requirement: P-RESET
  status: deferred
  stimulus: 以批准的访问预置两 bank 的 repl/origin 行 0、1、511 为可区分非零，复位后保持功能静默并比较 hold 释放的清扫和获准的 hold 或 MBIST 接管对照。重复复位前重建同样的非零样本。
  expected: 计数推进与真正使能零写分开。只有实际允许写入的目标全 lane 零化才能结清对应清扫义务，未写控制保留原样。
  oracle: 待 Slice/DFT 独立清扫和交叠合同、获准探针或独立 MBIST 地址读回。模板给出观察点。
  completion: 从 release 后首个清扫边沿覆盖 512 行候选窗口，并在首末行及中间见证实际 RAM enable、写模式、地址、零数据、mask 和 hold 来源；按复位轮次×阵列×bank×行结清，各目标保持对照也读回。
  reason: OPEN-001/006 由 Slice/DFT 提供合法交叠和实际写观察，方能比较清扫完成。
- id: S-INGRESS-ACCEPT
  requirement: P-INGRESS
  status: active
  stimulus: 清扫窗口外对默认 Get 配置 valid=0 对照及孤立 E0。另执行两向受审 AcquireBlock 与对侧 Release TtoN 单 way0 meta 写同拍，先建立 C 已接受的目录读历史。任意 alias
    并发只保留 UNCERTAIN 的叶端控制。
  expected: 实际 valid&&ready 上升沿产生一个普通响应义务；无接受无响应。并行同拍的读归其独立 UID，写归其意图、实际目标和写后读回。
  oracle: 同基线 RequestArb/MainPipe 资格与 1136/1149 父级窗口，加 E0 输入账和独立存储历史。其他并发准入交 S-INGRESS-BLOCK。
  completion: E0 前采 valid/ready、完整读 payload 及同拍写意图；E1 核对 C 和 A 两笔读的 UID、身份及完整命中字段，后继查目标与另 bank、同 set 未选 way、邻行，至末笔 E3。缺真实接受、访问或读回即留欠账。
- id: S-INGRESS-BLOCK
  requirement: P-INGRESS
  status: deferred
  stimulus: 在 RequestArb 准许的普通 sink 与已暂存 replacement 历史中，以相同读 payload 对比无竞争、相同 set、同 bank 异 set、异 bank。分别令 io_tagWReq_valid、io_metaWReq_valid
    或已见证的内部替换写意图形成竞争，释放前阻塞一拍/多拍。保持、撤回和零 wayOH 仅依签认条款安排。
  expected: 用独立仲裁合同判 ready/资格，阻塞拍不产生新接受；保持获准的同一呈递释放后只接受一次，获准的撤回无后续响应。先前已接受身份可能在阻塞拍正常返回。
  oracle: 待 RequestArb 发射及保持/撤回合同和替换策略合法历史，静态 bank 仲裁只作为定向线索。
  completion: 逐上升沿前采三种写意图、payload 和 io_read_valid/ready，判定组合 ready 与真实接受各自窗口。对每条真实 E0 关联 E1 普通及适用替换反馈，经预定释放边沿、E1 和两空拍结清，无意图被当成接受或吞掉前一响应。
  reason: OPEN-002/003/004/006 由生产者和 DFT 提供资格、仲裁及合法掩码或 hold 条款，无法用 DUT ready 定义正确优先级。
- id: S-ARRAY-ISOLATION
  requirement: P-ARRAY
  status: active
  stimulus: 以独立可辨前态查 set 0/1、1022/1023 和邻行。跨 bank 读写采用 1136/1149 两向 AcquireBlock 与 Release TtoN，另 way 和邻行保留有判别力的控制，原读 bank
    同行同 way 同数据保持真实。
  expected: 唯一匹配及写后读回归属完整 set 与 way。未选 way、邻行、原读 bank 的后继读保持。相同数据时，两组实际元数据宏只允许正确一组在目标行和掩码写一次。
  oracle: 受审合法父级历史、独立事务存储表和观察到的宏实际写。按已知 bank/row 布局匹配，与从 DUT 回包反推预期独立。
  completion: 记录 E0 接受及两组元数据宏实际 bank/row/mask，E1 按 UID 逐字段比较。目标和未选对照前后读回直至最后 E3。四类实际阵列访问及模式交叉仍由 S-ARRAY-ACCESS 结清。
- id: S-ARRAY-ACCESS
  requirement: P-ARRAY
  status: deferred
  stimulus: 在同 set、同 bank 异 set、跨 bank 和无竞争四个历史中，对照 tag/meta/替换写；经批准另外在清扫、DFT hold 或 MBIST 接管相位观察意图与访问分离。两 bank 的目标和邻行先置可辨前态。
  expected: 分别计顶层接受、局部许可、捕获地址及实际读写。只在已签认模式和观测域按对应阵列的地址、使能、写模式及 mask 结清，寄存地址变化不代表读成功。
  oracle: 固定配置用于选择物理目标；实际访问规则与互斥由 Directory/DFT 合同及批准的 RW0 探针、独立诊断读回支持。
  completion: 在 E0 与后续实际写边沿逐目标采 tag 两组、meta、repl、origin 的 RW0_en/wmode/addr 与有效 mask；E1 关联可见读回。以有界后续读回或探针证明缺访问、假访问、目标混淆。
  reason: OPEN-001/004/006 保留四类内部读写和控制交叠证据，不能从 s3 valid 推导成功访问。
- id: S-RESP-FRAMING
  requirement: P-RESP
  status: active
  stimulus: 复位后空拍建立空流水；RequestArb 安排孤立普通、普通×普通连续及两者间插 bubble。不同 set 和受支持的 replacerInfo 区分身份，可安排连续 valid 高而 payload 不同。只有真实接受的读入账。
  expected: 每个普通接受身份有且仅有一次普通 valid，set 和四个 replacerInfo 等于对应请求；bubble 无新增 valid，普通流无替换 valid。命中载荷另由独立写入账检查。
  oracle: 边沿前接受账、输入字段守恒及普通/替换通道的责任边界。E1 是候选定位窗，父级消费约定留 CK-OPEN-002。
  completion: 监视器 E1 后同拍读 io_resp_valid 与 io_replResp_valid，普通按 E0 边沿/顺序匹配，无 mshrId。连续每拍对账，最后正常响应用两个空拍排查重复/迟到，预定窗末检查所有 UID。
- id: S-RESP-REFILL
  requirement: P-RESP
  status: active
  stimulus: 分别重放同基线 reverse 的 96 笔 set1023–928/tag8263 冷行，以及 cross set12/13-tag8256 与 data set12-tag8257/8256 的四个外部冷接受窗口。E0−15
    普通 A AcquireBlock miss，E0 opcode5、wayMask255、refill1，reqSource 为该来源的 2 或 3。仅相同目标的非阻塞 MSHR0 有效，parent 逐拍重放其完整帧。
  expected: E1 普通 miss 和替换 valid，核请求 set/replacerInfo、替换 set/ID0/no retry。reverse 维持获准 way0 判据，新增 parent 比较独立写历史给出的 invalid/free
    集合、state0 和 one-hot 一致性。新增 64 组 CDP/I-cache 真实串行前八次空路、末次满组；末次按合格实际 way 对独立写账比较旧 tag 和全部 metadata，具体优先级开放。E2 仅 hold，E3 撤销，普通读无替换反馈。
  oracle: reverse 用 operator_inputs/directory-refill-187-20261222/review.md。新增 parent 读 operator_inputs/directory-parents-20261222/review.md
    and operator_inputs/directory-dataerr-20261222/review.md 对应的哈希原件、外部地址与逐沿合法输入；候选资格由初始无效、独立写账、孤立 MSHR0 和无前序保留给出，优先级与 invalid
    tag 未定义。
  completion: 按实际 E0 UID 对账 E1 双反馈和 E2/E3，保留原 wrong-ID、missing、duplicate 和 early-hold 对照，新增 occupied-way 与 wrong-source 对照。
  reason: 64组满组受控来源详见 operator_inputs/directory-fullset-20261222/review.md。OPEN-002/004 保留相邻异 ID、其余占用组合、保留/重发、候选优先级与父级消费。
- id: S-LOOKUP-HISTORY
  requirement: P-LOOKUP
  status: active
  stimulus: MainPipe 用 io_tagWReq_* 与 io_metaWReq_* 建立全 8 way 可知且 tag 不重复的目标 set。RequestArb 在 io_read_* 作普通非 refill/CMO 读。比较唯一有效匹配、同
    tag 失效、有效但异 tag 的历史；way 0/7、set 0/1023 加同 bank 邻行及异 bank 对照。
  expected: 唯一有效匹配返回输入历史中的 way、低 30 位 tag、10 个 meta 字段和对应 wayOH。无有效匹配只比较普通 hit=0 和合法响应身份。使用不相同的 tag/meta，误纳无效项、漏比较 tag、错 way/bank
    或陈旧读会产生分歧。
  oracle: 独立写入/失效历史下的集合匹配和固定样本预期。状态和请求仅取可追溯的常规编码，完整编码域和 miss 消费仍 OPEN-002/003。
  completion: 在 E0 判请求实际接受，并用独立可辨数据关联实际访问；在 E1 普通有效的同一 UID 上核对字段。若所用数据来源不能与陈旧读区分则保留未见证。最后观察至 E3 并检查输出数和未偿读。
- id: S-WRITE-ISOLATION
  requirement: P-WRITE
  status: active
  stimulus: 功能模式、清扫外、无 MBIST/hold。MainPipe 在独立 io_tagWReq_valid/wayOH/set/wtag 或 io_metaWReq_valid/wayOH/set/wmeta_* 发出单 way
    意图，分别做 tag-only 与 meta-only，建立目标和未选 way、邻 set、异 bank 哨兵；way 3/4 跨 tag 宏分组边界。并写仅在生产者时序已证时进入 S-WRITE-PAIR。
  expected: tag-only 时新 tag 命中携带旧 meta、旧 tag 失去原匹配；meta-only 时 tag 保持，新 meta 通过同 tag 唯一命中返回。未选项逐字段保持。目标和哨兵不同，使全掩码写、漏写、串线均可区分。
  oracle: 用例输入中的原值、新值与目标 set/way，由独立存储表按通道更新。读回不依赖未确认的 CMO 域或 DUT 读数建 expected。
  completion: 按通道/写沿/set/way 建写义务，单周期 valid 意图无 ready/ack。预定有限序列读取新/旧 tag 和未选项，按 E0/E1 对账并排空至 E3；仅确实可辨的读回或批准访问见证结清该条写。
- id: S-WRITE-PAIR
  requirement: P-WRITE
  status: active
  stimulus: 按绑定 reverse 与新增 cross/data parent 历史，在 refill E0+2 对同一 set、同一获准 way 单路 tag/meta 写；E0+9 C Release 查询。按源写账建立同 set
    的另一有效 way 或异 bank 邻项。新增 64 组九次串行安装，最后一笔逐出已写有效项，保留每路完整写账。
  expected: 在实际 tag/meta/replacement/origin 宏端核 bank、row、tag 分片和掩码。后续 C readback 逐 UID 返回实际写入的新 tag 和十字段 metadata，新增 parent
    的 Release meta 写也有独立后继读回，未选项保持。
  oracle: reverse 的 MainPipe 来自 operator_inputs/directory-refill-187-20261222/review.md。新增 parent 的输入载荷和写时序来自 operator_inputs/directory-parents-20261222/review.md
    and operator_inputs/directory-dataerr-20261222/review.md 对应原件。候选通过资格检查后用于写路由，目标和邻项比较来自输入写账。
  completion: 核 E2 实际宏访问和写意图，按 C Release E0/E1 与后续回读结清 tag/meta，核新增样本的邻项写前后和末笔 E3。
  reason: 新增满组合法来源同上，每组末逐 UID 读回八个保留或新安装项并确认逐出 tag miss。OPEN-003/004 保留其它并写、掩码、PSEL 新域和多候选优先级。
- id: S-CMO-SOURCES
  requirement: P-CMO
  status: deferred
  stimulus: 由获准 CMO 生产者经 RequestArb 在 io_read_* 送 cmoAll/cmoWay 及已知 set/tag。MainPipe 的独立写先建立原始唯一匹配 A 和不同的指定 B；变更 B 的有效态并对照
    A=B、无原始匹配及相同 prestate 的普通读。CMO 与 refill 交叠单列。
  expected: 在确认的适用域分别用 B 的已知存储比较主 hit/wayOH/way/tag/meta 和 invalid，用 A 的历史比较 metaOnHit 与适用 errOnSnp。准备 A/B 不同载荷以识别主/旁路同取一路。error
    的 CMO 屏蔽及未命中侧带另索取消费条款。
  oracle: 独立输入存储账可提供 A/B 的值；选择语义、生产许可及有效窗口需 OPEN-002/003/005 的签认。现有来源仅作字段和相位定位。
  completion: 对 E0 接受的 CMO 绑定 E1 io_resp_valid 与各主字段，同一快照采 io_cmoHitInvalid、io_metaOnHit_*、io_errOnSnp，分别结清主与有效旁路，至 E3 核对无额外响应。无独立
    valid 的侧带变化不产生事务。
  reason: Directory、RequestArb、MainPipe 及 snoop 消费者提供模式和侧带合同后才能判主选或旁路正确性。
- id: S-OCC-MATCH
  requirement: P-OCC
  status: deferred
  stimulus: MSHR 角色在 E0 前提供 io_msInfo_{0..15} 的 valid/set/way/blockRefill/dirHit，RequestArb 提供同一 refill 意图。在无前序保留的初态对照 0/1/7/8
    个占用、7↔8 单项翻转、重复 way、同 bank 异 set、无效项及单个资格标志变化。再成对改变 E0 后输入，并以 bubble 对照前序 s3 hit/refill/retry 的同 set 或跨 set 历史。
  expected: 一空对照核对仅有空闲 way 的候选和无 retry；全忙核对 s2 快转及相同 set/mshrId 的 s3 retry、空 replWayOH，未选 tag/meta/编码 way 不作为 victim。多个空位只能在独立策略定义后比较具体候选。
  oracle: 签认的占用成员集合与合法保留历史。独立预期在 E0 用输入侧业务身份建立；现有 RTL 公式仅定位待分辨的资格和跨 set 保留。
  completion: E0 前同拍记录 16 路有效信息与当拍 s3 来源，E0 后给 s2 接收角色采 io_retryFastFwd，E1 给替换接收角色采 io_replResp_valid/set/mshrId/retry 与 io_replWayOH；再采至
    E3 排除重复、错身份、漏反馈或 hold 代结算。全忙只结清 retry，不结 victim、重发或 Grant。
  reason: OPEN-004 待生产者快照合法性和保留规则；叶端快转结果仅提供候选相位证据。
- id: S-REPLACE-CHOICE
  requirement: P-REPLACE
  status: deferred
  stimulus: 通过可证明的合法历史给目标 set 建多无效、全有效的唯一最大/平局、首选被挡但仍多空、仅一空与全满。使用已确认口径的 MSHR 快照，在 io_read_* 实际接受同类 refill，并为每个 way 保留不同 tag/meta
    哨兵。
  expected: 按将来签认的策略比较候选、平局及回退，选择让反向优先级不会选同一 way。仅一空比较该 way 的载荷，全忙只记 retry 和空向量。
  oracle: 目录策略合同与有见证的独立前态。无法证明替换值时保留 gap；DUT 候选及 RTL 最大值/优先编码式仅用于选择反例。
  completion: E1 匹配 io_replResp_valid、set/mshrId/retry 后比较 io_replWayOH 及适用 way/tag/meta，与输入 UID 同拍对账至 E3，禁止多选、错 lane、错 ID
    和 retry 上虚构 victim。
  reason: Directory/MSHR 策略负责人提供 OPEN-003/004 条款和可辨前态，之后才能逐候选判定。
- id: S-REPLACE-UPDATE
  requirement: P-REPLACE
  status: active
  stimulus: 对同一份 96 笔反向冷回填逐项重放，包含 set1023/1022/992。普通 miss 对照维持同一 PSEL，后续 C Release 读回不增加 refill 反馈。新增 64 组九次合法 refill 从空路到满组，满组只比较被选有效项的独立写账与实际访问。
  expected: 按 set 的高低五位相等、互补、其余，分别更新 PSEL +1、−1、0。初始 512，分布为 3 增/3 减/90 保持。成功冷回填 E2 观察 replacement 与 origin 的目标宏写，检查 bank/row
    和适用的 origin way0 mask。
  oracle: operator_inputs/directory-refill-187-20261222/review.md 及 185 review.md 所附外端物理地址顺序与操作者授权的地址分区规则。PSEL 按输入计算；宏访问按已选叶端目标和当前观测通道比较。
  completion: reverse 整个过程逐拍核对 PSEL；E0 接受点观察读，E2 观察实际宏写。满组历史执行所有合法源帧、候选与 victim 比较及全部存活项读回，11 个逐字段反例拒绝篡改。全量历史及末尾普通/替换账完整结清。
  reason: OPEN-003/004：替换整字与 origin 数据值、饱和、预取、其它原点、全忙与命中交叉保持未证。
- id: S-ERROR-META
  requirement: P-ERROR
  status: active
  stimulus: 以同基线 C ReleaseData.corrupt 的两份历史在独立复位轮次重放 set12/tag8256/way1 更新，way0/tag8257 作为前后邻项。相同带数据释放在组间只变 dataErr。原 tag-mark/data-mark
    的 mark-only 叶端对照保留 UNCERTAIN。
  expected: 独立账核对 C 前态、dirty/state/clients 合法改变、dataErr、全部其它字段以及邻项保持。每对相同普通事务的 E1 error 相等，绝对类别与消费保持开放。
  oracle: DCache WritebackQueue → L2 SinkC/MainPipe 的受审生产条件、控制输入及独立写入历史；普通 error 的成对相等使用同时受验的干净同历史。
  completion: 每个独立复位轮次核对五笔实际接受和完整 E1，全程唯一正确 meta 宏写，目标和邻项均读回至末笔 E3。五对普通 error 要有精确的双向 UID 回执，缺邻项、错端点或其他字段篡改均不能采样。
- id: S-ERROR-CODE
  requirement: P-ERROR
  status: deferred
  stimulus: 在同一已知 set/bank/way 的干净历史下，经批准的 MBIST 或可定位注入分别扰动码字检查位和比较数据位，再做 state=0、无原始匹配和 CMO 控制。以定位的物理访存或码字读回先证明变更实际发生。
  expected: 用独立编码与错误规则分别比较保持 tag 匹配时的分类、数据位变化后的匹配与适用错误门控，分开主 error、原始 errOnSnp、metadata 标记和外部处理。
  oracle: 待可靠性与消费者合同、注错批准以及完整 37 位存储观测。普通输出 tag 为 30 位，error 为 1 位，无法单独证明纠正和分类。
  completion: 先按阵列/行/way/bit 结清注错，普通/CMO 请求在 E0 和 E1 按 UID 关联主 error、有效 errOnSnp 和标记，至 E3 核对响应，另在消费者合同窗口查处置。错误输入或可见域不足则保留未结清。
  reason: OPEN-002/005 由缓存可靠性和消费方划定注错与采样后，才可形成错误正确性结论。
- id: S-MBIST-SINGLE
  requirement: P-MBIST
  status: deferred
  stimulus: DFT/MBIST 角色在清扫外且功能入口、写端静默时，通过 boreChildrenBd_bore_{array,all,req,writeen,readen,be,addr,addr_rd,indata} 发批准的单
    ID 独立写、再读。分别预置 addr 和 addr_rd 代表的可辨行并检查未选 lane，交叉十个 ID、四类宽度和不同 bank；地址高位别名仅在合法时对照。
  expected: 依签认的阵列映射和访问窗口分别期待 M0 捕获/ack、M1 目标实际操作、M2 归属当前命令的回读。独立数据按批准的地址、mask 及数据宽度入账。tag 4×37、meta 8×16、origin 8×1、repl
    16 位整字及窄输出零扩展是待核对的候选布局。
  oracle: 受控写入的原始数据能给独立读回值；合法模式、ID、地址单位、byte enable/整字语义和 M2 选路来自独立 DFT/MBIST 合同，静态模板仅指示候选观察。
  completion: M0 记录命令边沿、ID 和 boreChildrenBd_bore_ack，M1 见证目标宏 RW0_en/wmode/addr/mask 与实时 hold，M2 采匹配 ID 的 148 位 boreChildrenBd_bore_outdata。控制器保持签认的选路窗口，因无读回
    valid，须前后不同哨兵和真实读使能排除旧值。检查非目标、未选 lane 和 M2 后空窗，三项分别结清。
  reason: OPEN-006 待批准 MBIST 激励与独立回读合同。ack 单独可见，不能判通过或存储已写。
- id: S-MBIST-CONTROL
  requirement: P-MBIST
  status: deferred
  stimulus: 由 DFT 批准后成对在 M1 改对应 sigFromSrams_bore[_n]_ram_hold，区分释放与有效压制；另对批准的广播、非法 ID 负控制及功能/清扫接管单列，初始化旧 ID 和其它目标不同的数据。
  expected: 分别判定命令管线 ack、访问是否合规及数据是否更新。ack 仍出现时保留真实写/读未完成的差异；无独立 read valid 的旧选路不得冒充新读回，广播需逐目标核对。
  oracle: 待 DFT 模式切换及 hold/广播/非法 ID 规则与授权访问观察。闭包的行为包装只支持已定位的数字侧观察。
  completion: 每个命令按 M0–M2 逐目标结清并在模式退出后检查合法功能读回及邻项；单变更 hold 时刻，辨认延迟使用而非 M1 实时门控；顺序误差和旧值不得由 ack 掩盖。
  reason: OPEN-001/006 由 DFT/MBIST/Slice 提供适用规则；物理宏控制另在 S-OPEN-DFT-MACRO 承接。
- id: S-OPEN-RESET
  requirement: OPEN-001
  status: deferred
  stimulus: Slice 和 DFT 确认 reset 的断言/释放和合法控制。用已知非零历史成对运行普通复位与重复复位，在父级分别记录静默、流量屏蔽及首个允许的 io_read_valid&&ready。
  expected: 依据签认的发布规则比较清扫前禁入、各 bank 实际清扫终点、首个准入和已有 tag/meta 读回。单看顶层 ready 或地址计数不足以结清。
  oracle: 缺 Slice/DFT 的版本化复位、清扫、hold 与 tag/meta 保留合同，静态来源仍是候选。
  completion: 按复位轮次在观察到异步断言、逐行清扫访问与受控首个 E0/E1 后对账；明确父级允许边沿和未结清旧事务的处置。
  reason: 缺失规则影响复位后的首个安全请求和既有数据有效性；Slice/DFT 负责签认及集成证据。
- id: S-OPEN-CONSUMERS
  requirement: OPEN-002
  status: deferred
  stimulus: 获准后由真实 RequestArb 运行保持/撤回、普通 miss、CMO/snoop、孤立 refill 和相邻异 ID 对照；对 s2 保留有/无本拍有效任务两种条件。
  expected: 按签认条款区分普通发射资格和已暂存 replacement；仅有效 s2 任务消费 fastRetry 取消相应 hint，s3 按 valid/ID 路由。普通 miss 数据和 hold 尾拍仅在明确消费窗口核对。
  oracle: 缺同基线父级原件、独立生产/消费合同及动态轨迹。已验收静态父级参考提供定位。
  completion: 同一 UID 逐段沿核对资格/实际握手、task_s2.valid 与 hint、s3 替换 valid/ID 以及 MainPipe hold 消费，按签认窗口查错路由和额外取消。父级重发另见 S-OPEN-REISSUE。
  reason: 缺生产者原件和消费者有效窗，叶端波形只能描述对应端口输出。
- id: S-OPEN-ENCODING
  requirement: OPEN-003
  status: deferred
  stimulus: 生产者给出 state/channel/opcode/reqSource、io_read_bits_wayMask、两路写 wayOH 及 cmoAll/cmoWay 的合法域后，构造有区分力的单匹配、重复 tag、掩码及双写次序对照。
  expected: 用批准的状态与操作定义选真匹配和更新副作用；读掩码的协议义务按生产者和消费者判断。端口可编码的其它样本仅按批准的压力域处置。
  oracle: 缺 Directory/RequestArb/MainPipe 的签认编码、中间态、两路一致性和 CMO 适用条款。已知存储账支持已建立历史的有限逐字段比较。
  completion: 按输入发射资格、读接受沿、实际写边沿及 E1 有效响应回溯，给每个合法-非法成对样本记录独立许可和有界观察，有错编码、串项或漏写时按来源分开归因。
  reason: 完整编码与掩码域未签认，影响扩展场景的正确性适用性。
- id: S-OPEN-REISSUE
  requirement: OPEN-004
  status: deferred
  stimulus: 真实 MSHR 调度与 RequestArb 以同一逻辑身份/原 mshrId 建立合法全忙，匹配 retry 后释放容量；对照一空及其它 mshrId 反馈，带实际 wayMask 再呈递。另验证策略历史由生产者真实产生。
  expected: 有界父级链应按签认条款逐项消费匹配反馈、更新对应调度并在容量变化后真实重发，非匹配反馈无同身份副作用。重新握手建立新接收 UID，与原逻辑身份关联。
  oracle: 缺 Directory/MSHR 的独立占用、策略和重发规则及同基线 Slice、RequestArb、MSHR、MSHRCtl/MainPipe 原件，已有静态摘要仅作定位。
  completion: 记录原 E0→s2 valid/fastRetry/hint→s3 valid/ID/retry→匹配调度→容量改变→父级实际 valid&&ready 与当拍 8 位 wayMask→新 UID。使用父级明示时限检查漏发、误发、重复重发和错掩码，调度与呈递均只记中间事件。
  reason: 缺父级合同与动态链，叶端 retry 无法结清调度、重发和掩码义务。
- id: S-OPEN-GRANT
  requirement: OPEN-004
  status: out-of-domain
  stimulus: 由 Slice 与数据链路在真实重发握手之后执行 refill、数据传输和 Grant，跟踪相同逻辑身份。
  expected: 以系统独立合约比较接受、数据和终态，仅在父级结算实际 refill/Grant；叶端全忙历史产生的 victim/Grant 完成计数为零。
  oracle: Slice 与系统一致性/数据路径合同和动态证据由该层负责。
  completion: 集成监视器依系统有界窗口查实际数据及 Grant 消费。Directory 的 s3 替换反馈与 hold 均无此完成义务。
  reason: 当前闭包不含数据通道和 Grant 消费者；只将此义务移交集成层，叶端必须核对的 retry 仍见 S-OCC-MATCH。
- id: S-OPEN-ERROR
  requirement: OPEN-005
  status: deferred
  stimulus: 错误负责人签认标记生产者、注入位置与许可后，以同一合法历史做干净、受控码字扰动、state/CMO 屏蔽及 snoop 对照，并追踪实际消费端。
  expected: 独立分类及上报/恢复合同分别约束 E1 错误、原始匹配 snoop、写入标记的消费和系统终态。
  oracle: 缺可靠性规范、允许注错方案、实际码字证据和 MainPipe/snoop 与系统报告合同。
  completion: 按故障位置和输入 UID 核对实际存储变更与 E1 端口采样，然后在独立时限内核对消费/上报或恢复，不用 1 位 error 代结算系统动作。
  reason: OPEN 项影响码字正确性和系统处置；已知 metadata 标记读回仅给有限叶端结论。
- id: S-OPEN-DFT
  requirement: OPEN-006
  status: deferred
  stimulus: 由 MBIST/DFT 与 Slice 指定功能、清扫、单 ID、广播及切换所允许组合后，驱动 boreChildrenBd_bore_* 和对应 sigFromSrams_bore* 控制，给各模式及 hold 访问沿造可辨历史。
  expected: 按独立条款分别比较命令接收、访问、保持/屏蔽和回读，包括整替换字与实际地址；非法 ID、无读回或模式冲突按照签认规则单列。
  oracle: 缺合法模式互斥、ID/掩码/地址、选路窗口及控制条款，静态闭包仅定位可观测行为。
  completion: 逐命令/目标在 M0/M1/M2 候选边沿见证有效操作、回读和模式切换后关联读回；规则、动态观察和适用条件齐备才结清。
  reason: 缺规则影响 MBIST 的合法正确性比较及清扫/功能交叠；由 DFT/MBIST 与 Slice 签认。
- id: S-OPEN-DFT-MACRO
  requirement: OPEN-006
  status: out-of-domain
  stimulus: 物理宏和 DFT 集成层对真实 bypass/bp_clken、辅助时钟、绑值、低功耗与宏时序配置执行已签认的模式转换。
  expected: 以目标宏合同和签核视图比较受控时序、模式切换和数据稳定，行为阵列测试只提供叶端可观察控制证据。
  oracle: 由宏和 DFT 集成方提交目标宏库、约束、模式绑定及物理验证证据。
  completion: 集成层按实际宏和时钟路径闭环；当前行为包装的端口存在或无输出变化都不结清物理义务。
  reason: 物理宏闭包未提供，宏行为由 DFT 和物理集成负责人承接。
```
