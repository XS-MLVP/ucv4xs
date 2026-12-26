
# LLPTW 验证规格

## 范围与依据

本规格展开 `ut_project/docs/spec/design/LLPTW.md` 的 5 个 FG、13 条 FC 与 16 个 CK，并把每条要求落到可观察的硬件事务场景、独立预期与完成义务。唯一 `confirmed` 独立依据是任务启动时提供的 `LLPTW/component_spec.md`（SHA-256 `709630bc4cfa6328227a24a1ddabfc0424c0d978e002375f18171d64be3146f3`，重点 P-SLOT、P-MEM、P-HYP、P-BIT、P-FLUSH、附录 A/B/D/E 与 CK 假设/断言/覆盖条款）。以下内容均为待实现与待执行的规划，本阶段不运行 DUT，不填写任何 PASS/FAIL。

依据分层沿用设计规格：`FC-SLOT`、`FC-READ`、`FC-HYP`、`FC-BIT`、`FC-FLUSH` 为 `confirmed`；`FC-ENV-SRC2`、`FC-ENV-S2X2`、`FC-ENV-SHARE`、`FC-ENV-TAG`、`FC-ENV-FLUSH`、`FC-CACHE-CONC` 为 `open`；`FC-RTL-FIELDS`、`FC-RTL-SIDEBAND` 为 `inferred`。设计规格中的 OBS-01/02 已按确认的 48 位地址域关闭，OBS-03/04/05/06/08/09 与 OPEN-VERIFY 仍未关闭。本阶段不改变任何 `open`/`inferred` 依据或 `next_action`。

## 行为划分与硬件事务描述

以下描述使用信号、端口、时钟沿与电平，不使用测试 API 名。通用时序：`clock` 上升沿采样；`reset` 高有效异步；任何 valid/ready 握手只在上升沿 valid 与 ready 同真时成立；无握手旁带在对应历史拍解释；配置与刷新输入为实时电平；组合关系（如 `io_in_ready` 反映当前拍空槽）在同一拍有效，不等同于已接受。

### FC-SLOT：入口分配、结果与重查移交

- **入口（上游生产者 → DUT 入口端口）**：上游在 `io_in_valid=1` 时把 `io_in_bits_req_info_vpn/s2xlate/source`、`io_in_bits_ppn`、`io_in_bits_bitmapCheck_jmp_bitmap_check/ptes_*/cfs_*/hitway` 放到入口；DUT 组合给出 `io_in_ready` 反映当前空槽。接受发生在 `clock` 上升沿 `io_in_valid && io_in_ready`（且无刷新保留取消时），写入最低空槽；`io_in_ready` 只看空槽，不看各目标 `ready` 或位图使能。等待且无取消时上游保持 `io_in_valid` 与全部负载。满槽当拍即使存在出口握手释放也不接受。
- **结果（DUT → 上游消费者）**：`io_out_valid` 是所有可交付槽的或，DUT 从可交付槽中选择最低槽号驱动 `io_out_bits_id`（槽号零扩展 4 位）、`req_info_*`、`h_resp_entry_*`、`h_resp_gpf/gaf`、`first_s2xlate_fault`、`af`、`bitmapCheck_*`。上游在 `io_out_ready=1` 时于 `io_out_valid && io_out_ready` 上升沿一次性消费；该沿只释放所选槽。背压保留记录但不锁定展示值，且不因展示而释放。空槽不存在入口到结果的组合直通。
- **重查（DUT → 缓存消费者）**：普通非跳转同行请求在无可共享的同行发出机会、且同行已有待交付结果或位图工作或末次翻译时成为重查候选；`io_cache_valid` 为候选的或，`io_cache_bits_vpn/s2xlate/source` 为候选逐位或（单候选时等于选择该项）。缓存于 `io_cache_valid && io_cache_ready` 上升沿采样并释放对应槽；无候选时忽略负载；无握手不释放。
- **满槽等待观测（CK-WAIT）**：未取消且六槽占用时，本拍 `io_in_valid=1` 且 `io_in_ready=0`，分别记录本拍有、无结果/重查握手两类；不产生入口握手。

### FC-READ：保护、同行共享读、回填与方式 3 地址

- **普通直访保护**：非跳转直访被接受后次拍，DUT 用寄存值在保护通道 0 驱动 `io_pmp_0_req_bits_addr = {ppn[35:0], vpn[8:0], 3'b0}`。PMP 在该寄存地址对应的判定拍直接给出 `io_pmp_0_resp_ld/mmio`（无握手、同拍采样）；任一为高产生访问故障且该请求不产生独立访存读；合格项进入读候选。
- **访存读发出**：DUT 在 `io_mem_req_valid && io_mem_req_ready` 上升沿向存储服务发出读，负载 `io_mem_req_bits_addr` 为 48 位 8 字节对齐地址、`io_mem_req_bits_id` 为槽号零扩展 4 位。`io_mem_req_valid` 仅在未刷新且存在合格且未被逐槽 `io_mem_req_mask_N` 屏蔽的候选时有效；背压拍不算发出。六路轮询自上次授予之后向高号查找再回绕，复位历史为 0；屏蔽只排除对应候选。
- **同行共享与返回**：发出读握手后登记等待号；共享键为 `vpn[37:3]` 加 `s2xlate`（来源与 PPN 不参与比较）。同拍被接受的同行请求与同行发出同拍时直接使用仲裁号，否则并入已有同行等待号（按位或）。存储服务以 `io_mem_resp_valid` 给返回（无 ready），DUT 在上升沿采样 `io_mem_resp_bits_id/value`，按等待号向所有同号槽多播；各槽按 `vpn[2:0]` 选 8 个 64 位项之一，N 置位时用 `vpn[3:0]` 替换提取页号低 4 位。返回次拍给出 `io_mem_buffer_it_*`（受前拍自身为低限制，不连续拉高）与由寄存返回号索引的 `io_mem_refill_vpn/s2xlate/source`。
- **同拍返回旁路与刷新锁存**：当新请求与同行返回同拍、返回 ID 指向同行等待项且 `io_mem_flush_latch_<resp_id>=0` 时，新请求直接使用该返回并优先于继续共享等待，但仍注册后交付：方式 0、1 或方式 3 页检查异常项选择结果或位图，方式 3 无异常项选择末次翻译；方式 2 不纳入该直接旁路。逐号锁存只限制同拍旁路，不是所有旧槽返回的总门控。
- **路信息与返回分流**：普通读路径在缓冲指示拍旁路外部 `io_l0_way_info` 并锁存，之后结果用保存值；存储读返回不直接作为结果的八个跳转 PTE。PBMTE、翻译模式与位图使能是实时输入，不随入口接受冻结。
- **方式 3 地址拼接**：方式 3 读使用翻译页号，按 `io_hptw_resp_bits_h_resp_entry_level=1/2/3` 将原 PPN 低 9/18/27 位分别替换，`level=0` 且 N 置位替换低 4 位；取低 36 位再接相同 `vpn[8:0],3'b0` 偏移。翻译读在首次翻译成功次拍走保护通道 1：`io_pmp_1_req_bits_addr = hpaddr[47:0]`，`io_pmp_1_resp_ld/mmio` 在判定拍采样；末次翻译回复供结果消费，不据此发起页表读。

### FC-HYP：方式 3 两次翻译与故障归属

- **翻译请求（DUT → HPTW）**：DUT 在 `io_hptw_req_valid && io_hptw_req_ready` 上升沿发出请求；`io_hptw_req_valid` 等于 `io_hptw_req_ready`、存在仲裁候选、未刷新三者与，携带 `source`、槽号零扩展 3 位 `id`、44 位页号 `gvpn`（接受时来自入口 PPN，读返回后来自 PTE 页号）。`ready=0` 时即使有工作也不展示 valid。首次类（state=1）与末次类（state=7）各自六路轮询且首次类优先；任何未回翻译（state=2/8）存在时不发出另一翻译，回复有效当拍也不并发发出。
- **翻译回复（HPTW → DUT）**：HPTW 以 `io_hptw_resp_valid` 给出回复（无 ready），DUT 在有效沿采样 `id/tag/vmid/n/pbmt/ppn/perm_*/level/gpf/gaf`。仅当 `id` 等于等待号且 `{6'h0,tag}` 等于记录页号时匹配并保存；错 ID 或错 tag 不完成。首次匹配的 GAF、GPF 及无 GAF 且无读权限（缺读权限并入 GPF）均报首次故障；末次按回复记录 GPF/GAF 并供结果消费。
- **配置与 PTE 检查**：方式 3 末次请求要求 PTE 通过检查（保留位非零、PBMT=3、非零 PBMT 未获许可、无效或非叶、只写不读、N 置位但页号低四位非 8 等均阻断）；方式 0 用 `io_csr_mPBMTE`，非零方式用 `io_csr_hPBMTE`。实时 `io_csr_hgatp_mode=8` 检查页号高 15 位、`=9` 检查高 6 位、其余模式该项为零；越界仅对有效且无前级页故障的项生效。首次成功可合并同行读，否则下一拍经保护通道 1 判定；末次回复不再发页表读。

### FC-BIT：位图直送、合并与故障门控

- **跳转入项**：入口 `jmp_bitmap_check=1` 绕过正常读，保存八项 PTE、`hitway` 与 `cfs` 初值，检查页号取 `PTE[vpn[2:0]][45:10]`、N=`PTE[vpn[2:0]][63]`。普通分配清零跳转 PTE；CFS 初值来自入口并在匹配回复覆盖。
- **读派生项**：普通读返回在无需末次翻译、未被页故障阻断且实时 `bitmap_enable = BME & ~CMODE` 为高时进入位图请求；普通读在缓冲指示拍旁路并锁存 `io_l0_way_info`。
- **位图请求/返回**：DUT 在 `io_bitmap_req_valid && io_bitmap_req_ready` 上升沿向位图服务发请求，非刷新候选输出 `bmppn`（低 36 位页号）、`id`、`vpn`、`way_info`、`s2xlate`、`n`；请求握手让同低 36 位页号的待查项共用选中号。两组三路竞争：两组均有效时复位后先高组，连续双方有效且接受时交替；组内历史选中项仍有效则用它，否则低号优先；等待不锁定仲裁总线。任一等待项存在时 `io_bitmap_resp_ready=1`（不校验返回 ID）；服务以 `io_bitmap_resp_valid` 给出 `cf/cfs_*/id`，在 `resp_valid && resp_ready` 上升沿仅等待号相符的槽写入单项 CF 与八项 CFS；错号握手不推断写入。
- **故障门控**：结果 `af` 等于 `bitmap_enable` 与 `cf` 的与值再或保护故障；使能关闭时普通读不新引位图检查且 CF 不贡献 af，但显式跳转与已生成候选不因关闭被撤销；使能实时变化。

### FC-FLUSH：取消边界、复位与统计

- **刷新**：`io_sfence_valid`、`io_csr_satp_changed`、`io_csr_vsatp_changed`、`io_csr_hgatp_changed`、`io_csr_priv_virtChanged` 五源相或，当拍屏蔽 `io_mem_req_valid`、`io_hptw_req_valid`、`io_bitmap_req_valid`（置 0），并在上升沿优先清除全部槽占用；刷新不直接压低 `io_in_ready`、`io_out_valid`、`io_cache_valid`、`io_bitmap_resp_ready`；刷新沿即使入口握手也不保留请求；沿后旧结果与重查不再有效，恢复后可重新接受。刷新不等价于复位仲裁历史，子仲裁可按自身 ready 与候选更新。
- **复位**：`io_reset` 高有效异步，立即清除槽占用、缓冲命中与仲裁历史；复位释放避开采样沿（前提）；释放后首个正常沿即可接受且无旧结果/重查；访存轮询从复位历史 0 起选。
- **非刷新配置变化**：单独改变 BME、CMODE、PBMTE 或 `hgatp_mode` 数值不构成刷新，不清槽、不屏蔽目标请求；统计无使能裁剪。
- **统计**：`io_perf_0..3_value` 依次为入口握手、入口 valid 且未就绪、公开读握手、等待存储返回的槽数；内部 1/1/1/3 位零扩展至 6 位；四路均经两级上升沿寄存、无复位清零，包括刷新拍与复位拍实际采到的事件；只比较历史充分已知拍。

### 开放与推断行为族

`FC-ENV-SRC2`（来源 2）、`FC-ENV-S2X2`（方式 2）、`FC-ENV-SHARE`（共享一致性与旧响应隔离）、`FC-ENV-TAG`（页号高 6 位）、`FC-ENV-FLUSH`（刷新同拍消费与迟到响应隔离）、`FC-CACHE-CONC`（多重查候选并发）保持 `open`；`FC-RTL-FIELDS`（非翻译路径结果翻译字段保留/继承）与 `FC-RTL-SIDEBAND`（空闲拍保护地址与回填旁带）保持 `inferred`。这些行为不进入 active 判据，矩阵保留 `gap` 行与关闭条件，不把 RTL 观察或其他场景的族级结果当作正确性依据。

## 行为族 × 响应结果域矩阵

| 行为族 × 结果域 | 正常完成/接受 | 背压/等待 | 故障/拒绝 | 共享/合并/仲裁 | 取消/恢复 | 未确认/未证明 |
|---|---|---|---|---|---|---|
| FC-SLOT | `planned` S-SLOT-ALLOC-OUT | `planned` S-SLOT-FULL-RELEASE、S-SLOT-WAITCOVER | `planned` 无候选忽略负载、满槽拒绝同拍借用（S-SLOT-FULL-RELEASE） | `planned` S-SLOT-REQCACHE | `planned` 由 FC-FLUSH 覆盖取消后重来 | `gap` S-CACHE-CONC |
| FC-READ | `planned` S-READ-DIRECT-AF、S-READ-VALUE-BUFFER、S-READ-L3-ADDR | `planned` S-READ-ISSUE-SHARE（屏蔽/背压） | `planned` S-READ-DIRECT-AF、S-READ-L3-ADDR、S-READ-RT-CONFIG | `planned` S-READ-ISSUE-SHARE、S-READ-BYPASS-LATCH | `planned` 由 FC-FLUSH 覆盖 | `gap` 方式 2 旁路（S-ENV-S2X2）、旧响应隔离（S-ENV-FLUSH） |
| FC-HYP | `planned` S-HYP-ISSUE-ARB、S-HYP-RESP-MATCH、S-HYP-LAST-FAULT | `planned` S-HYP-ISSUE-ARB（ready 延迟） | `planned` S-HYP-FIRST-FAULT、S-HYP-LAST-FAULT、S-HYP-PTE-GATE、S-HYP-MODE-RANGE、S-HYP-PMP1 | `planned` S-HYP-ISSUE-ARB（首次优先/轮询）、S-HYP-PMP1（同行合并对照） | `planned` 由 FC-FLUSH 覆盖 | `gap` 页号高 6 位 tag（S-ENV-TAG） |
| FC-BIT | `planned` S-BIT-JUMP、S-BIT-READ-DERIVED | `planned` S-BIT-ARB（背压不锁总线） | `planned` S-BIT-READ-DERIVED（使能关闭对照）、S-BIT-SHARE-RESP（错号） | `planned` S-BIT-ARB、S-BIT-SHARE-RESP | `planned` 由 FC-FLUSH 覆盖 | `gap` 共享语义一致性（S-ENV-SHARE） |
| FC-FLUSH | `planned` S-FLUSH-RESET、S-FLUSH-CFG | `planned` S-PERF-STATS（背压事件） | `planned` S-FLUSH-FIVE（刷新拍屏蔽目标请求） | `planned` S-PERF-STATS（四路映射/两级） | `planned` S-FLUSH-FIVE、S-FLUSH-RESET | `gap` 刷新同拍消费/迟到响应（S-ENV-FLUSH） |
| FC-ENV-SRC2 | — | — | — | — | — | `gap` S-ENV-SRC2 |
| FC-ENV-S2X2 | — | — | — | — | — | `gap` S-ENV-S2X2 |
| FC-ENV-SHARE | — | — | — | — | — | `gap` S-ENV-SHARE |
| FC-ENV-TAG | — | — | — | — | — | `gap` S-ENV-TAG |
| FC-ENV-FLUSH | — | — | — | — | — | `gap` S-ENV-FLUSH |
| FC-CACHE-CONC | — | — | — | — | — | `gap` S-CACHE-CONC |
| FC-RTL-FIELDS | — | — | — | — | — | `gap` S-RTL-FIELDS（`inferred`） |
| FC-RTL-SIDEBAND | — | — | — | — | — | `gap` S-RTL-SIDEBAND（`inferred`） |

矩阵说明：`planned` 只对应 active 场景；`gap` 行均带原因与关闭条件（见结构化 `behavior_matrix` 与下文残余）。结果域只取本合同适用项；未分类的输入/字段/历史不放入“其他”，见开放与推断行为族。

## 场景、独立预期与完成义务

下表为定向与关键交叉场景；每个场景有唯一 ID、一个所属 FC、硬件事务激励、独立预期、oracle 来源、完成义务与禁止副作用。详细字段同结构化 YAML。未展开的大空间见下节抽样策略。

| 场景 ID | FC | 合法 stimulus（生产者/端口/前态/生效条件/检查沿） | 独立 expected 与 oracle 来源 | 完成义务与禁止副作用 | 状态 |
|---|---|---|---|---|---|
| S-SLOT-ENV | FC-SLOT | 上游等待拍保持入口 valid 与负载；各对端仅返回已发存活号每号一次、翻译 tag 对应页号、保护响应与寄存地址同拍、位图返回阻塞时保持；复位释放避开上升采样沿 | `component_spec.md` 事务模型、附录 A 协议列、CK-ENV 假设条款 | 持续监视器/断言核对合法域，合法流零违例，负向解除约束可检出；只作激励前提，不当作 DUT 正确性证明 | active |
| S-SLOT-ALLOC-OUT | FC-SLOT | 复位释放后上游逐拍送可区分负载至入口，`io_in_valid && io_in_ready` 上升沿接受；结果端先背压后放开，`io_out_valid && io_out_ready` 上升沿采样 | P-SLOT 分配/结果/背压条款；独立槽账本预测最低空槽、零扩展 ID、字段与顺序 | 逐笔对账接受/分配号/输出字段/释放号；背压不释放、无入口到结果组合直通、无额外结果；结束后无未偿还槽 | active |
| S-SLOT-FULL-RELEASE | FC-SLOT | 六槽占满且未消费；上游保持第七条合法请求。A 轮无出口握手；B 轮同拍令结果或重查握手释放一条，并保持第七条至下一拍 | P-SLOT 满槽与分配/释放边界；独立占用账本 | A 轮 ready=0 无接受；B 轮释放当拍仍拒收，下一拍按释放后最低空槽接受；分配/释放号逐拍一致，无多收漏收 | active |
| S-SLOT-WAITCOVER | FC-SLOT | 六槽占用且未取消，`io_in_valid=1`、`io_in_ready=0`；分别在本拍无出口握手与本拍有结果/重查握手 | P-SLOT CK-WAIT/COV-FULL 覆盖合同 | 两类等待箱各至少一次，样本来自已比较通过的轨迹；不握手、不据展示值推断接受 | active |
| S-SLOT-REQCACHE | FC-SLOT | 分别构造同行待交付结果、同行位图工作、同行末次翻译未回三种前态；提交普通非跳转同行请求且当拍无可共享发出机会；另做存在共享机会对照；缓存在 `io_cache_valid && io_cache_ready` 沿采样 | P-SLOT 重查候选条件、按位或/单候选等价、释放语义；独立槽账本 | 三条件各命中候选，单候选键与释放号一致；共享机会对照不成为候选；无握手不释放；多候选并发不在本场景 | active |
| S-READ-DIRECT-AF | FC-READ | 非跳转方式 0/1 请求被接受后次拍，在保护通道 0 判定拍令 `io_pmp_0_resp_ld` 或 `mmio` 置位（含全 0 对照），存储就绪并返回消费 | P-MEM 地址拼接与保护故障；独立拼接算法 `{ppn[35:0],vpn[8:0],3'b0}` | 地址 8 字节对齐且与输入一致；ld/mmio 任一置位产生 af 且无独立读；合格对照继续读；空闲/跳转拍地址不判错 | active |
| S-READ-ISSUE-SHARE | FC-READ | 六个合格未屏蔽记录就绪，`io_mem_req_ready` 分轮 0/1；构造低 3 位 0/7 同行（同 `vpn[37:3]` 同 s2xlate）、同拍与后到共享、以及不同 s2xlate/source/ppn 对照；置位/撤销 `io_mem_req_mask_N` | P-MEM 轮询、共享键、地址拼接；独立轮询模型与输入历史 | 逐次发出核对地址/ID/握手与等待号；背压未发出；屏蔽仅排除对应项；同键无重复读，s2xlate 不同不共享，source/ppn 差异不拆共享 | active |
| S-READ-BYPASS-LATCH | FC-READ | 已有同行等待返回，在其返回同拍接受同方式同行新请求（方式 0/1、方式 3 异常/无异常）；分别令 `io_mem_flush_latch_<resp_id>` 为 0 与 1；另做无同拍返回对照；方式 2 不做 | P-MEM 同拍返回旁路选择与逐号刷新锁存；独立槽/返回账本 | 锁存低时按分支直达结果/位图/末次翻译且注册后交付、不再共享等待；锁存高阻断旁路；对照无返回不能直用；不屏蔽其他槽返回 | active |
| S-READ-VALUE-BUFFER | FC-READ | 同一 512 位返回分别以 `vpn[2:0]=0..7` 接受，N=0/1 改变 `vpn[3:0]`；返回后次拍观测缓冲/回填并构造连续返回；缓冲有效拍改变 `io_l0_way_info` 后消费 | P-MEM PTE 提取、N 替换、缓冲不连续、回填与路旁路；独立 PTE 提取算法 | 8 项选择、N 替换、缓冲拍时序、回填身份、路信息旁路锁存逐项比较；存储返回不充当跳转 PTE；空闲拍旁带不比较 | active |
| S-READ-L3-ADDR | FC-READ | 方式 3 首次成功后形成读请求；分轮令记录页号与翻译页号在 level=1/2/3 及 level=0(N=0/1) 下不同，低 9/18/27 位可区分；次拍驱动保护通道 1 响应与存储返回 | P-MEM 层级拼接与 P-HYP 末次回复语义；独立拼接算法 | level 0/1/2/3 地址与保护故障逐项比较；ld/mmio 拒绝无独立读；末次翻译后不再发页表读 | active |
| S-READ-RT-CONFIG | FC-READ | 在途读请求接受后至返回/消费间，分别只改变 mPBMTE、hPBMTE、hgatp_mode 或 BME/CMODE 之一，另做不变对照；重走读返回分流 | P-MEM 配置裁剪、P-HYP PBMTE、P-BIT 实时使能；独立组合预测 | 每个单设置变化与对照逐项比较返回分流与结果字段；按实时值而非入口冻结值；不构成刷新 | active |
| S-HYP-ISSUE-ARB | FC-HYP | 方式 3 首次与末次翻译候选分轮单独/并存；`io_hptw_req_ready` 延迟多拍后置 1；刷新拍对照；在 valid&&ready 沿采样 source/id/gvpn | P-HYP 请求门控/首次优先/轮询/未回翻译不并发；独立仲裁模型 | ready=0 无 valid；ready=1 有候选未刷新时 valid=1 且字段一致；首次优先与轮询顺序正确；回复有效拍不并发另一次翻译；次数守恒 | active |
| S-HYP-RESP-MATCH | FC-HYP | 首次/末次翻译发出后，回复拍给匹配 id/tag，另给错 id、错 tag；采样字段写回与完成 | P-HYP 回复匹配谓词 `{6'h0,tag}==记录页号`；独立匹配模型 | 仅匹配时保存 tag/vmid/n/pbmt/ppn/perm/level 并完成；错 ID/tag 不写回、不完成，后续正确回复仍可完成；高 6 位非零不做本场景判据 | active |
| S-HYP-FIRST-FAULT | FC-HYP | 首次翻译回复分轮给 GAF、GPF、GAF=0 且 perm_r=0、以及全合格对照；回复后下一拍观察保护/结果路径 | P-HYP 首次故障归属与缺读权限并入 GPF；独立真值表 | 三种故障输入均报首次故障与对应 GPF/GAF 且只报一次；无读权限并入 GPF；合格对照继续且无故障；不继续发读 | active |
| S-HYP-LAST-FAULT | FC-HYP | 末次翻译回复分轮给 GPF/GAF 与字段组合，另做合格对照；观察结果字段与是否再发页表读 | P-HYP 末次记录与结果字段语义；独立字段映射 | GPF/GAF 与 h_resp_entry_* 逐字段与回复一致；末次成功进入结果且不再发页表读；无额外结果/翻译 | active |
| S-HYP-PTE-GATE | FC-HYP | 合格对照读返回后，分别单独构造保留位非零、PBMT=3、非零 PBMT 未许可、无效/非叶、只写不读、N 置位且页号低 4 位非 8；观察是否产生末次翻译 | P-HYP PTE 检查与 PBMTE 选择；独立检查真值表 | 每个单条件阻断末次翻译并体现对应异常；合格对照正常翻译；方式 0 用 mPBMTE、非零用 hPBMTE；条件互不掩盖 | active |
| S-HYP-MODE-RANGE | FC-HYP | 有效无前级故障页号高位在 mode=8 高 15 位、mode=9 高 6 位、其余模式取非零/零两侧；另做已有前级页故障项；每次只改一个输入 | P-HYP 模式越界规则；独立位域比较模型 | mode 8/9 与其余模式边界两侧越界判定正确；越界仅对有效且无前级故障项生效；前级故障不被再次改变 | active |
| S-HYP-PMP1 | FC-HYP | 首次翻译成功且无同行可合并；下一拍在保护通道 1 判定拍令 ld/mmio 分别合格/拒绝；正确后读返回消费；另在末次响应拍改变旁带不判错 | P-MEM 翻译读保护与 P-HYP 首次成功路径；独立 hpaddr[47:0] 拼接 | 地址与层级拼接一致；ld/mmio 拒绝产生 af 且无独立读；合格对照继续读；末次响应不作 pmp1 判定拍（空闲旁带见 FC-RTL-SIDEBAND） | active |
| S-BIT-JUMP | FC-BIT | `jmp=1` 被接受，八项可区分 PTE、hitway、vpn 低 3 位、s2xlate；位图请求就绪握手，返回给 cf/cfs 与匹配 id；使能开/关对照 | P-BIT 跳转字段与选择、门控；独立 PTE 位域提取与向量映射 | 不发访存读；请求 bmppn/n/way/id/vpn/s2xlate 与独立提取一致；结果 ptes/cfs/af 逐字段正确；使能关闭不撤销已生成显式跳转候选 | active |
| S-BIT-READ-DERIVED | FC-BIT | 普通读返回无需末次翻译、无页故障；使能开时返回，在缓冲拍给 `io_l0_way_info` 后改变；消费前切换 BME/CMODE；另做使能关闭对照 | P-BIT 读派生/路锁存/使能规则；独立提取与门控 | 使能开产生位图请求并锁存路；CFS 初值入口后覆盖；使能关闭无新请求且 CF 不贡献 af；已生成候选不撤销；消费前切换按实时值 | active |
| S-BIT-ARB | FC-BIT | 两组各有多路位图候选；复位后首拍两组均有效；连续两拍双方有效且 ready=1；令组内历史项有效/失效；另做 ready 背压后恢复 | P-BIT 两级三路仲裁协议；独立仲裁历史模型 | 复位先高组、持续接受交替、组内历史优先否则低号；等待不锁总线；选中请求字段逐拍一致；非刷新才有效 | active |
| S-BIT-SHARE-RESP | FC-BIT | 两个等待位图返回项同低 36 位页号（vpn/路可不同）；首项握手后第二项等待期进入共用号；返回给匹配等待号与错号两种 | P-BIT 共享号、resp_ready 不校验 ID、匹配写入；独立等待号/向量账本 | 同页号共享选中号且不比较 vpn/路；有等待即 resp_ready=1；仅匹配号写 CF/CFS；错号握手不写；不同页号不共享 | active |
| S-FLUSH-FIVE | FC-FLUSH | 建立读在途且结果背压（含目标请求）；分五轮单独置高五刷新源之一一拍；刷新拍观察三目标 valid 与入口/结果/重查/位图返回 ready；沿后观察旧结果与重查，排空旧回复后送新键 | P-FLUSH 刷新门控/清除/可见握手语义；独立槽账本与取消拍记录 | 五源当拍三目标 valid=0 且不压低可见 ready/valid；刷新沿清全部槽（含同拍入口握手不保留）；沿后旧结果/重查无效；恢复后新键接受与消费；每源零泄漏 | active |
| S-FLUSH-RESET | FC-FLUSH | 有槽占用、缓冲命中与非零仲裁历史时施加异步复位脉冲（释放避开采样沿）；释放后提交多槽请求观察轮询与接受；另做刷新后仲裁历史对照 | P-FLUSH 复位与刷新差异；独立仲裁历史账本 | 复位立即清占用/缓冲命中/仲裁历史且无旧结果；释放后首沿可接受、轮询从 0 起；刷新只清占用不清历史 | active |
| S-PERF-STATS | FC-FLUSH | 按已知拍序调整入口活动与读背压，中途施加刷新与复位；记录入口握手、入口阻塞、公开读握手、等待槽数事件序列 | P-FLUSH 统计映射/两级延迟/无复位清零/无使能裁剪；独立事件历史计数 | 四路映射、零扩展 6 位、两拍延迟、含刷新拍事件、复位不清、无使能裁剪逐拍正确；仅比较历史充分已知拍 | active |
| S-FLUSH-CFG | FC-FLUSH | 有在途槽时分别单独改变 BME、CMODE、mPBMTE、hPBMTE、hgatp_mode 数值之一，不置刷新源；观察槽与目标请求 | P-FLUSH 刷新表达式与配置裁剪 | 单设置变化不构成刷新：不清槽、不屏蔽目标请求；与实时功能场景交叉引用 | active |
| S-ENV-SRC2 | FC-ENV-SRC2 | 合同确认后在合法域提交 `source=2` 请求并观察是否保留记录与产生结果（当前不执行判定） | 待上游/系统合同确认，无独立判据 | 取得合同后补定向比较；当前保持 deferred/gap，不以 RTL 丢弃行为作依据 | deferred |
| S-ENV-S2X2 | FC-ENV-S2X2 | 合同确认后构造方式 2 同拍返回旁路与同行共享序列 | 待 xlate 模式 2 系统合同，无独立判据 | 取得合同后补预期与观察；当前保持 deferred/gap | deferred |
| S-ENV-SHARE | FC-ENV-SHARE | 合同确认后构造同键共享与错号/过期返回边界 | 待缓存/位图服务的一致性与隔离合同 | 取得合同后定义合法域与隔离职责；当前保持 deferred/gap | deferred |
| S-ENV-TAG | FC-ENV-TAG | 合同确认后构造方式 3 页号高 6 位非零/为零成对输入，观察 tag 匹配 | 待 HPTW/系统确认高 6 位约束 | 取得合同后补匹配判据；当前该输入域不可判定 | deferred |
| S-ENV-FLUSH | FC-ENV-FLUSH | 合同确认后构造刷新与目标握手/迟到返回同拍及刷新后旧响应到达 | 待系统集成确认同拍消费取舍与旧响应隔离 | 取得合同后补预期；当前不得以 RTL 行为关闭 | deferred |
| S-CACHE-CONC | FC-CACHE-CONC | 对重查背压连续输入多个同行请求，观察是否出现多个重查候选并存 | 待缓存合同确认候选互斥或并发语义 | 取得合同或有界实验确认；若并发需记录按位或键与释放号风险 | deferred |
| S-RTL-FIELDS | FC-RTL-FIELDS | 同一槽先后承载翻译路径与直接路径，或新请求加入等待同伴后观察结果翻译字段 | 无独立消费者合同；RTL 保留/继承仅为候选（`inferred`） | 取得上游消费者合同时再定判据；当前只作特性刻画，不将 RTL 值当作 confirmed | deferred |
| S-RTL-SIDEBAND | FC-RTL-SIDEBAND | 在无判定/缓冲的拍改变入口/响应输入并观察空闲拍保护地址与回填旁带 | 无 PMP/存储服务空闲拍采样合同（`inferred`） | 确认空闲拍无要求或只在有效拍采样；默认场景不在无合同空闲拍比较 | deferred |

## 基础 API 最小合法事务与独立判据

本阶段（9-basic_api_implementation）只把常用操作封装为公共事务 API 并提供必要校验，不运行后续功能模板，也不声称 DUT 功能已验证。API 区分四件事：`offer_entry` / `start_entry` 只登记入口请求（`valid` 与负载由环境在下降沿驱动，尚未接受）；`wait_accepted` / `submit_entry` 推进到入口 `valid && ready` 上升沿并返回含分配槽号的接受记录（`kind="accepted"`）；`wait_response` / `receive_result` 返回结果 `valid && ready` 上升沿的响应记录（`kind="response"`，含动作、槽号、完整规格精度 `expected`、本绑定实测 `sampled_widths` 与 `missing_bits`）；`finish` 在有限周期内排空在途槽并在存在未偿还槽时以 `M-SLOT-RESULT` 失败（`kind="finished"`），不自动补响应或复位。用例只调用这些事务方法，不直接操作物理引脚，也不在 Execution 内额外执行 Step。

最小合法事务（对齐 S-SLOT-ALLOC-OUT、S-READ-DIRECT-AF、S-READ-VALUE-BUFFER）：复位释放后提交非跳转、`jmp_bitmap_check=0`、`s2xlate∈{0,1}`、`source∈{0,1}`、各字段位宽合法的直接请求，默认 `BME=0`（bitmap 关闭）、保护通道 0 合格、存储就绪并返回一份 512 位 PTE 行。独立判据由 `component_spec.md` 的 P-SLOT/P-MEM/P-BIT（SHA `709630bc…`）手工推导，不读取 DUT 输出：分配最低空槽；保护地址 `{ppn[35:0], vpn[8:0], 3'b0}` 且次拍采样；访存读地址同上、ID 为槽号零扩展；结果 `id` 为槽号零扩展、`req_info_vpn/s2xlate/source` 等于输入、`jmp=0`、`af=0`、八项 `ptes` 清零、八项 `cfs` 等于入口值；结果握手恰好一次并释放该槽，`finish` 后无未偿还槽。非翻译结果的 `h_resp_entry_*`、`first_s2xlate_fault` 保留 FC-RTL-FIELDS 缺口，不进入本次判据；空闲拍旁带按 FC-RTL-SIDEBAND 不比较。`minimal_legal_request` 与 `expected_direct_result` 在环境中提供该最小事务及全精度独立预期。

采样宽度与规格精度分开记录：响应快照按本次真实绑定读取宽度记录在 `sampled_widths`；独立预期 `expected` 保留规格位宽。绑定宽度小于规格时，比较仍覆盖可读位并通过 `missing_bits` 单列缺位，不缩小规格预期；恢复位宽时同一路径自动比较恢复位。`EntryRequest` 在构造边界拒绝未知字段、缺失必填 `vpn` 与越界/错型取值；`source=2`、`s2xlate=2` 属 OPEN-ENV 开放域，保留为待合同确认的 deferred 范围，不作为已确认功能激励。

未验证范围：本阶段仅交付接口与校验，最小合法事务尚未在真实 DUT 上逐例执行（留待后续基础 API 功能测试阶段）；所有 open/inferred 行为族与 OBS-03/04/05/06/08/09 残余保持原状态。

## 独立 oracle 来源表、身份与粒度

| 判据/模型 | 独立来源（版本/条款） | 适用域与粒度/身份 | 实现位置（规划） | 代表性错误算法与反向对照 |
|---|---|---|---|---|
| 槽分配/释放/出口选择 | `component_spec.md` P-SLOT、附录 A（SHA `709630bc…`） | 六槽 0..5，槽号 3 位零扩展至 4 位；身份由输入接受顺序与负载建立，不从 DUT 输出倒推 | 独立槽账本与结果/重查 checker | 错误算法：借用同拍释放槽或按固定顺序而非最低可交付；用成对释放拍与背压拍检查其可观察差异 |
| 地址拼接与保护/层级替换 | P-MEM 条款 | PPN 输入 44 位仅低 36 位进入地址；地址 48 位字节、8 字节对齐；VPN 38 位中低 9 位偏移、低 3/4 位项选择；level 低 9/18/27 位替换 | 独立地址算法与合成叠加检查器 | 错误算法：高 36 位截断错误、漏 3 位对齐、level 位段错位、level0 N 漏低 4 位替换；与输入历史/PMP 地址拍对照 |
| 同行共享与返回多播 | P-MEM 条款 | 共享键 `vpn[37:3]` 与 `s2xlate`；返回 512 位分 8×64 位 PTE；等待号由独立已发读账本记录 | 独立等待号账本与返回账本 | 错误算法：按完整 VPN 或 source/ppn 拆共享、重复发读、按错 VPN 位选相邻 PTE；控制同键与不同 s2xlate |
| 六路/两级/组内仲裁 | P-MEM、P-HYP、P-BIT 条款 | 访存轮询“上次授予后向高号再回绕、复位 0”；翻译首次优先；位图两组交替且组内历史/低号 | 独立仲裁状态模型 | 错误算法：固定最低号、复位/刷新后历史方向错误、组间不交替、组内忽略历史；用反转优先级样本确认可区分 |
| 翻译故障与 PTE/模式检查 | P-HYP 条款 | tag 38 位零扩展至 44 位；PBMTE 选择；mode 8 高 15 位、mode 9 高 6 位；字段位宽按附录 A | 独立真值表与字段映射检查器 | 错误算法：缺读权限不并入 GPF、GAF/GPF 归错、PBMTE 反选、mode 8/9 位段互换、前级故障误加越界；成对控制验证 |
| 位图字段/向量/门控 | P-BIT 条款 | 检查页号 `PTE[vpn[2:0]][45:10]`、`N=PTE[...][63]`；CF/CFS 逐位；af 为 `bitmap_enable` 与 `cf` 的与再或保护故障 | 独立位域提取与向量检查器 | 错误算法：按错 PTE 索引、把存储返回直接当跳转 PTE、enable 关闭仍撤销已生成候选或错误贡献 CF；正负对照 |
| 刷新/复位/统计 | P-FLUSH 条款 | 五源 OR、异步复位、统计 1/1/1/3→6 位、两级延迟；只对已知历史拍比较 | 独立事件历史计数与取消账本 | 错误算法：刷新压低 ready/valid、刷新清仲裁历史、复位清统计、统计漏刷新拍；用刷新/复位对照验证差异 |
| 环境合法域 | `component_spec.md` CK-ENV/附录 A | 入口保持、返回号与 tag 对应、保护响应同拍、位图背压保持、旧响应隔离、复位释放相位 | 监视器/断言（CK-ENV） | 只作前提；负向解除约束可检出违例，但不作为 DUT 功能通过依据 |

说明：输入负载身份、槽号与共享等待号由输入侧与独立账本建立；不从 DUT 内部或返回值倒推身份。单位与粒度不混用：VPN 是页号（38 位），访存地址是字节（48 位、8 字节对齐），PTE 行是 512 位（8 个 64 位项），槽号 0..5，level 0..3，PBMTE/模式按实时输入值。运行期协商值（就绪何时高、返回何时到、返回数据）由激励与历史定义，不当作固定常量；固定复位值/编码取自确认合同，不读取 DUT 自证。对同源错误的检验：独立 checker 面对错误模型/错误算法变体（如错误 PTE 索引、错误地址位段、反转轮询方向、刷新错清仲裁历史）必须拒绝；仅有干净完成样本不足以证明判据。

## 检查实现位置、完成义务与覆盖映射

- **事务与账本**：后续环境实现将按上述端口角色建立入口生产者驱动、存储/翻译/位图/保护服务端响应、结果与重查消费者；监视器记录每个上升沿握手、阻塞拍、返回、刷新拍与复位沿，写入独立槽/等待号/事件账本。checker/参考模型按上表独立来源预测，不读取 DUT 内部状态作为答案；比较发生在真实握手/返回/结果消费沿或对应历史有效拍，不比较无合同空闲拍旁带。
- **断言/属性**：CK-ENV 的输入保持与返回关联约束由监视器/断言核对（合法流零违例）；CK-HYP 的请求门控、错 ID/tag 不完成、首次拒读故障、末次次数由断言/属性核对；CK-KILL 的刷新拍目标请求无效、沿后无旧结果/重查、复位立即取消与恢复由断言/属性核对；CK-WAIT 的两类满槽等待由覆盖事件核对。生成 RTL 无断言（OBS-07），这些检查需在测试/属性层实现并另行取证。
- **禁止副作用**：保护拒绝不得产生独立访存读；背压不得算发出或释放；错误 ID/tag 不得写回或完成；错号位图返回不得写 CF/CFS；刷新不得保留同拍请求或泄漏旧结果；空槽不得有入口到结果组合直通；不得产生额外结果、额外翻译或重复读；统计不得被使能裁剪或复位清零。
- **覆盖映射**：COV-FULL（满槽等待无释放/同拍释放、单重查握手）由 S-SLOT-FULL-RELEASE/S-SLOT-WAITCOVER/S-SLOT-REQCACHE 检查日志命中；COV-MEM（同行发出同拍/返回同拍、保护拒绝、VPN 低三位 0 与 7）由 S-READ-* 命中；COV-HYP（翻译未就绪等待、首次拒读、成功、末次异常、模式 8/9）由 S-HYP-* 命中；COV-BIT（跳转、读派生、共享、CF 与实时使能交叉）由 S-BIT-* 命中；COV-KILL（五源与复位、有读在途取消）由 S-FLUSH-* 与 S-PERF-STATS 命中。覆盖只统计实际观察且已通过比较的样本；场景标签与覆盖计数不代表结果正确。
- **`ut_check` 单元**：结构化 `behavior_matrix` 的每个 `planned` 行对应一个唯一比较 id，将在实际比较位置按矩阵 id 传入独立 expected 与实际快照；`gap` 行不产生 PASS/FAIL。实际 run、nodeid、波形窗口与结果留到后续执行阶段写入 `docs/reviews/` 与交付报告，不回填本规格正文。

## 大空间、抽样策略与残余

- **定向优先**：高风险交叉与边界一律定向：满槽同拍释放、同拍读发出/返回共享、逐号刷新锁存、方式 3 层级与 N、首次/末次翻译竞争、PTE 检查与模式 8/9 边界、位图两组交替/组内历史、五刷新源与异步复位、两级统计与无复位清零。每个关键规则都安排能让错误实现产生可观察差异的成对样本（如正交方向、错号/错 tag、使能开/关、边界两侧）。
- **抽样理由**：38 位 VPN、44 位 PPN 与 512 位返回的全空间不做笛卡尔穷举；按行为相关位段分层抽样：VPN 低 3/4/9 位与高层共享键位、PPN 低 36 位与高位忽略位、PTE 的 `[45:10]`/`[63]`/保留位与 N 条件、模式/PBMTE/BME/CMODE 单变量切换、六槽占用 0/5/6 边界与取模回绕、屏蔽与就绪的时序组合。定向覆盖高风险边界与同时性，约束随机只在合法域内补充未区分的历史排列（如槽龄、遮蔽模式、背压长度、服务返回延迟），并核对每层实际到达的输入与真实比较；不声称覆盖高维全组合。样本用任务固定种子运行与记录，固定种子不等于覆盖边界。
- **残余与开放项（保持 deferred/gap，不阻断其他 active 场景，但未关闭）**：
  - `FC-ENV-SRC2`（open）：来源 2 的合法系统用途与应产生结果未确认；next_action 向系统/上游规格负责人确认来源 2 合法输入域与可观察结果，确认前不把 RTL 丢弃行为当正确性依据或正常功能反例。
  - `FC-ENV-S2X2`（open）：方式 2 合法范围及同拍返回旁路/同行共享应然行为未确认；next_action 获取 xlate 模式 2 系统合同。
  - `FC-ENV-SHARE`（open）：同行读与同页位图共享的一致性前提及错号/过期返回隔离未确认；next_action 向系统/缓存/位图服务确认共享键一致性与返回隔离规则。
  - `FC-ENV-TAG`（open）：HPTW 38 位 tag 对 44 位页号的高 6 位编码未确认；next_action 获取 HPTW/系统合同确认高位恒零或扩展。
  - `FC-ENV-FLUSH`（open）：刷新当拍对端消费取舍与迟到旧响应隔离责任未确认；next_action 向系统集成确认。
  - `FC-CACHE-CONC`（open）：多重查候选并发与按位或键/释放号语义未确认；next_action 通过缓存合同或有界实验确认互斥或并发语义。
  - `FC-RTL-FIELDS`、`FC-RTL-SIDEBAND`（inferred）：缺少上游消费者/PMP/存储服务采样合同；next_action 取得合同后再定判据，当前仅作特性刻画；默认场景不在无合同拍比较这些旁带或假定非翻译字段清零。
  - OBS-03/04/05/06/08/09 与 OPEN-VERIFY（尚无动态回归、断言编译与覆盖工件）仍未关闭；`CK-ENV` 只核对合法激励前提，不当作 DUT 正确性证明。
- **交付口径**：本阶段未运行任何仿真，不产生 PASS/FAIL 结论。后续必须由真实 DUT 运行、独立 oracle 比较与覆盖审阅支撑硬件签核；若外部合同缺失或本轮预算内无法完成必验范围，只能按报告交付口径如实披露未测范围、已测计数、失败与残余责任，不得以已登记残余代替动态验证，也不得删 bin、降 goal、缩小交叉或放宽断言取得绿色结果。

```yaml
kind: verification
dut: LLPTW
behavior_matrix:
- id: M-SLOT-ENV-HOLD
  scenario: S-SLOT-ENV
  checkpoint: CK-ENV
  outcome: 上游在未接受且无取消时保持 valid 与全负载
  status: planned
- id: M-SLOT-ENV-RESP
  scenario: S-SLOT-ENV
  checkpoint: CK-ENV
  outcome: 对端仅返回存活号每号一次、tag 对应记录页号、保护响应与地址同拍、位图阻塞时保持
  status: planned
- id: M-SLOT-ENV-ISOL
  scenario: S-SLOT-ENV
  checkpoint: CK-ENV
  outcome: 共享键一致且旧响应在号复用前隔离、复位释放避开采样沿、活性无固定上界
  status: planned
- id: M-SLOT-ALLOC
  scenario: S-SLOT-ALLOC-OUT
  checkpoint: CK-SLOT
  outcome: 有空槽时按最低空槽分配零扩展槽号且无入口到结果组合直通
  status: planned
- id: M-SLOT-RESULT
  scenario: S-SLOT-ALLOC-OUT
  checkpoint: CK-SLOT
  outcome: 结果 valid 为可交付项或、最低槽号选择、身份与字段一致
  status: planned
- id: M-SLOT-BACKPRESS
  scenario: S-SLOT-ALLOC-OUT
  checkpoint: CK-SLOT
  outcome: 背压保留记录不因展示释放，仅握手沿释放该槽恰好一次且无额外结果
  status: planned
- id: M-SLOT-FULL-NORELEASE
  scenario: S-SLOT-FULL-RELEASE
  checkpoint: CK-SLOT
  outcome: 六槽占满且无释放时入口 ready=0 拒绝第七条
  status: planned
- id: M-SLOT-FULL-SAMERELEASE
  scenario: S-SLOT-FULL-RELEASE
  checkpoint: CK-SLOT
  outcome: 满槽同拍释放仍拒收，下一拍按释放后最低空槽接受
  status: planned
- id: M-SLOT-REQCACHE-CAND
  scenario: S-SLOT-REQCACHE
  checkpoint: CK-SLOT
  outcome: 同行待交付结果、位图工作、末次翻译三类条件分别使普通同行成为重查候选
  status: planned
- id: M-SLOT-REQCACHE-KEYFREE
  scenario: S-SLOT-REQCACHE
  checkpoint: CK-SLOT
  outcome: 单候选重查键按位或等价于选择且握手沿唯一释放，无候选忽略负载且无握手不释放
  status: planned
- id: M-SLOT-REQCACHE-SHARE
  scenario: S-SLOT-REQCACHE
  checkpoint: CK-SLOT
  outcome: 存在共享发出机会时普通同行请求不成为重查候选
  status: planned
- id: M-SLOT-WAIT-NOHS
  scenario: S-SLOT-WAITCOVER
  checkpoint: CK-WAIT
  outcome: 满槽且本拍无出口握手时记录入口 valid 且未就绪等待箱
  status: planned
- id: M-SLOT-WAIT-HS
  scenario: S-SLOT-WAITCOVER
  checkpoint: CK-WAIT
  outcome: 满槽且本拍有结果或重查握手时记录入口 valid 且未就绪等待箱
  status: planned
- id: M-READ-DIRECT-ADDR
  scenario: S-READ-DIRECT-AF
  checkpoint: CK-MEM
  outcome: 普通直访保护地址等于 ppn 低 36 位拼接 vpn 低 9 位与 3 位零且次拍采样
  status: planned
- id: M-READ-DIRECT-FAULT
  scenario: S-READ-DIRECT-AF
  checkpoint: CK-MEM
  outcome: pmp0 ld 或 mmio 置位产生 af 且无独立读，合格对照继续读
  status: planned
- id: M-READ-ISSUE-ADDR
  scenario: S-READ-ISSUE-SHARE
  checkpoint: CK-MEM
  outcome: 读发出地址 48 位 8 字节对齐、ID 零扩展且背压拍不算发出
  status: planned
- id: M-READ-ISSUE-RR
  scenario: S-READ-ISSUE-SHARE
  checkpoint: CK-MEM
  outcome: 未屏蔽候选六路轮询自上次授予后高号回绕、复位历史 0，屏蔽仅排除对应项
  status: planned
- id: M-READ-SHARE-ID
  scenario: S-READ-ISSUE-SHARE
  checkpoint: CK-MEM
  outcome: 同方式同 vpn[37:3] 同行共享零重复读且同拍发出优先，source/ppn 不拆共享而 s2xlate 不同不共享
  status: planned
- id: M-READ-BYPASS
  scenario: S-READ-BYPASS-LATCH
  checkpoint: CK-MEM
  outcome: 同拍返回且逐号锁存低时方式 0/1 与方式 3 异常走结果/位图、方式 3 无异常走末次翻译并注册后交付
  status: planned
- id: M-READ-LATCH
  scenario: S-READ-BYPASS-LATCH
  checkpoint: CK-MEM
  outcome: 逐号刷新锁存高阻断同拍旁路但不屏蔽其他槽既有返回，无同拍返回对照不能直用
  status: planned
- id: M-READ-PTE
  scenario: S-READ-VALUE-BUFFER
  checkpoint: CK-MEM
  outcome: 按 vpn 低 3 位提取 8 项 PTE，N 置位时提取页号低 4 位被 vpn[3:0] 替换
  status: planned
- id: M-READ-BUFFER
  scenario: S-READ-VALUE-BUFFER
  checkpoint: CK-MEM
  outcome: 返回次拍缓冲指示受前拍为低限制不连续、回填身份由寄存返回号索引、路信息旁路并锁存
  status: planned
- id: M-READ-L3
  scenario: S-READ-L3-ADDR
  checkpoint: CK-MEM
  outcome: 方式 3 层级 1/2/3 替换低 9/18/27 位且层级 0 N 置位替换低 4 位，取低 36 位拼接偏移
  status: planned
- id: M-READ-PMP1
  scenario: S-READ-L3-ADDR
  checkpoint: CK-MEM
  outcome: 翻译读走保护通道 1，ld/mmio 置位产生 af 且无独立读，末次翻译回复不再发页表读
  status: planned
- id: M-READ-RTCFG
  scenario: S-READ-RT-CONFIG
  checkpoint: CK-MEM
  outcome: 实时 PBMTE、模式与位图开关影响返回分流且不随入口冻结，单设置变化不构成刷新
  status: planned
- id: M-HYP-ISSUE-GATE
  scenario: S-HYP-ISSUE-ARB
  checkpoint: CK-HYP
  outcome: ready 低时无请求，ready 高且存在候选未刷新时请求有效并携带 source/id/gvpn
  status: planned
- id: M-HYP-ISSUE-PRIO
  scenario: S-HYP-ISSUE-ARB
  checkpoint: CK-HYP
  outcome: 首次类优先于末次类、各类六路轮询、未回翻译与回复有效拍不并发另一请求
  status: planned
- id: M-HYP-MATCH
  scenario: S-HYP-RESP-MATCH
  checkpoint: CK-HYP
  outcome: 仅 id 与 38 位 tag 补高零匹配时写回并保存 tag/vmid/n/pbmt/ppn/perm/level，错 ID 或 tag 不完成
  status: planned
- id: M-HYP-FIRST-FAULT
  scenario: S-HYP-FIRST-FAULT
  checkpoint: CK-HYP
  outcome: 首次 GAF、GPF 或缺读权限报首次故障并并入 GPF，合格对照继续，故障恰好一次
  status: planned
- id: M-HYP-LAST
  scenario: S-HYP-LAST-FAULT
  checkpoint: CK-HYP
  outcome: 末次按回复记录 GPF/GAF 与翻译字段并进入结果，不再发页表读
  status: planned
- id: M-HYP-PTE-GATE
  scenario: S-HYP-PTE-GATE
  checkpoint: CK-HYP
  outcome: 保留位非零、PBMT=3、未许可、无效非叶、只写不读、N 低四位非 8 阻断末次翻译，方式 0 用 mPBMTE 其余用 hPBMTE
  status: planned
- id: M-HYP-MODE
  scenario: S-HYP-MODE-RANGE
  checkpoint: CK-HYP
  outcome: 模式 8 查高 15 位、模式 9 查高 6 位、其余为零，越界仅对有效且无前级故障项生效
  status: planned
- id: M-HYP-PMP1
  scenario: S-HYP-PMP1
  checkpoint: CK-HYP
  outcome: 首次成功无同行合并时次拍保护通道 1 按 hpaddr[47:0] 判定，ld 或 mmio 置位产生 af 且无独立读
  status: planned
- id: M-BIT-JUMP-FIELDS
  scenario: S-BIT-JUMP
  checkpoint: CK-BIT
  outcome: 跳转绕过正常读不发访存读，检查页号取 PTE[45:10]、N=PTE[63]，请求字段与保存 PTE/路一致
  status: planned
- id: M-BIT-JUMP-RESULT
  scenario: S-BIT-JUMP
  checkpoint: CK-BIT
  outcome: 匹配返回写 CF/CFS 后结果 ptes/cfs/af 按实时使能门控，显式跳转候选不被使能撤销
  status: planned
- id: M-BIT-READ-DERIVED
  scenario: S-BIT-READ-DERIVED
  checkpoint: CK-BIT
  outcome: 使能开时普通读返回进入位图并在缓冲拍旁路锁存路信息，CFS 初值入口后覆盖
  status: planned
- id: M-BIT-READ-DISABLE
  scenario: S-BIT-READ-DERIVED
  checkpoint: CK-BIT
  outcome: 使能关闭时普通读不新引位图且 CF 不贡献 af，已生成候选不撤销、切换后按实时值
  status: planned
- id: M-BIT-ARB
  scenario: S-BIT-ARB
  checkpoint: CK-BIT
  outcome: 两组均有效复位先高组、持续接受交替、组内历史优先否则低号、等待不锁仲裁总线
  status: planned
- id: M-BIT-SHARE
  scenario: S-BIT-SHARE-RESP
  checkpoint: CK-BIT
  outcome: 同低 36 位页号共享选中号且 resp_ready 不校验 ID，仅匹配等待号写 CF/CFS、错号不写
  status: planned
- id: M-FLUSH-GATE
  scenario: S-FLUSH-FIVE
  checkpoint: CK-KILL
  outcome: 五刷新源当拍屏蔽 mem/hptw/bitmap 请求且不压低入口/结果/重查/位图返回 ready
  status: planned
- id: M-FLUSH-CANCEL
  scenario: S-FLUSH-FIVE
  checkpoint: CK-KILL
  outcome: 刷新沿清除全部槽占用且同拍入口握手不保留，沿后旧结果/重查无效、恢复后新键可接受
  status: planned
- id: M-FLUSH-RESET
  scenario: S-FLUSH-RESET
  checkpoint: CK-KILL
  outcome: 异步复位立即清槽占用/缓冲命中/仲裁历史，恢复后无旧结果且轮询从 0 起
  status: planned
- id: M-FLUSH-ARBHIST
  scenario: S-FLUSH-RESET
  checkpoint: CK-KILL
  outcome: 刷新不清仲裁历史而复位清历史，子仲裁按自身 ready 与候选更新
  status: planned
- id: M-PERF-MAP
  scenario: S-PERF-STATS
  checkpoint: CK-PERF
  outcome: 四路统计依次映射入口握手、入口阻塞、读握手、等待槽数并零扩展 6 位
  status: planned
- id: M-PERF-LAT
  scenario: S-PERF-STATS
  checkpoint: CK-PERF
  outcome: 两级上升沿寄存输出与两拍前事件一致、含刷新拍事件、无复位清零与使能裁剪
  status: planned
- id: M-FLUSH-CFG
  scenario: S-FLUSH-CFG
  checkpoint: CK-KILL
  outcome: 单独改变 BME/CMODE/PBMTE/模式不构成刷新，不清槽不屏蔽目标请求
  status: planned
- id: M-ENV-SRC2
  scenario: S-ENV-SRC2
  checkpoint: CK-OPEN-SRC2
  outcome: 来源 2 合法输入域与应然结果
  status: gap
  reason: FC-ENV-SRC2 为 open：来源 2 系统用途与应产生结果未经上游/系统合同确认；取得合同后补定向比较，当前不以 RTL 丢弃行为判定。
- id: M-ENV-S2X2
  scenario: S-ENV-S2X2
  checkpoint: CK-OPEN-S2X2
  outcome: 方式 2 同拍返回旁路与同行共享行为
  status: gap
  reason: FC-ENV-S2X2 为 open：xlate 模式 2 合法范围及应走路径未确认；取得系统合同前保持 deferred。
- id: M-ENV-SHARE
  scenario: S-ENV-SHARE
  checkpoint: CK-OPEN-SHARE
  outcome: 共享键一致性与错号/过期返回隔离
  status: gap
  reason: FC-ENV-SHARE 为 open：共享键语义一致性与旧响应隔离规则需缓存/位图服务确认。
- id: M-ENV-TAG
  scenario: S-ENV-TAG
  checkpoint: CK-OPEN-TAG
  outcome: 方式 3 页号高 6 位经 38 位 tag 回传匹配
  status: gap
  reason: FC-ENV-TAG 为 open：HPTW tag 仅 38 位而页号 44 位，高 6 位约束未确认；确认高位恒零或扩展前该输入域不可判定。
- id: M-ENV-FLUSH
  scenario: S-ENV-FLUSH
  checkpoint: CK-OPEN-FLUSH
  outcome: 刷新同拍目标消费取舍与迟到旧响应隔离归属
  status: gap
  reason: FC-ENV-FLUSH 为 open：系统需确认刷新拍同拍消费取舍与旧响应排空/隔离责任。
- id: M-CACHE-CONC
  scenario: S-CACHE-CONC
  checkpoint: CK-OPEN-CACHE
  outcome: 多重查候选并存的键按位或与释放号
  status: gap
  reason: FC-CACHE-CONC 为 open：缓存合同未确认多候选是否允许并发；需通过合同或有界实验确认互斥或并发语义。
- id: M-RTL-FIELDS
  scenario: S-RTL-FIELDS
  checkpoint: CK-RTL-FIELDS
  outcome: 非翻译路径结果 h_resp_entry_* 保留或继承
  status: gap
  reason: FC-RTL-FIELDS 为 inferred：component_spec 未定义非翻译路径这些字段语义，缺上游消费者合同；RTL 保留值仅作候选不作 confirmed 判据。
- id: M-RTL-SIDEBAND
  scenario: S-RTL-SIDEBAND
  checkpoint: CK-RTL-SIDEBAND
  outcome: 空闲/跳转/末次翻译响应拍保护地址与回填旁带变化
  status: gap
  reason: FC-RTL-SIDEBAND 为 inferred：缺少 PMP/存储服务空闲拍采样合同；仅在有效拍比较旁带，空闲拍变化不判为 DUT 错误。
scenarios:
- id: S-SLOT-ENV
  requirement: FC-SLOT
  stimulus: 上游在 io_in_valid=1 且 io_in_ready=0 且本拍无刷新/复位取消时保持入口 valid 与全负载；各对端只对已发出的存活号返回且每号一次，翻译回复 tag 对应记录页号，保护响应与寄存地址同拍采样，位图返回被背压时保持；共享键对应同一访问语义且旧响应在号复用前隔离；复位释放避开
    clock 上升采样沿；活性等待无固定上界。
  expected: 监视器/断言在阻塞拍、返回拍与取消拍核对上述合法域约束；合法流零违例，负向解除约束可检出，但该检查只作激励前提，不作为 DUT 正确性证明。
  oracle: LLPTW/component_spec.md 事务模型、附录 A 协议列与 CK-ENV 假设条款
  completion: 在全部 active 场景运行期间持续监视；合法流零违例，负向控制可检出违例。
  status: active
- id: S-SLOT-ALLOC-OUT
  requirement: FC-SLOT
  stimulus: 复位释放后，上游向入口逐拍提交可区分的 vpn/s2xlate/source/ppn/jmp 负载，在 io_in_valid && io_in_ready 上升沿接受；结果消费者先保持 io_out_ready=0 若干拍再置
    1，在 io_out_valid && io_out_ready 上升沿采样全部结果负载。
  expected: io_in_ready 组合反映当前最低空槽；接受后分配最低空槽号（3 位槽号零扩展至 4 位 io_out_bits_id）；结果在注册后可用且无入口到结果组合直通；io_out_valid 为所有可交付槽的或并从可交付槽选最低槽号；输出身份与字段逐项与输入账本一致；结果背压不释放、仅握手沿释放该槽恰好一次；结束后无未偿还记录与额外输出。
  oracle: LLPTW/component_spec.md P-SLOT 分配/结果/背压条款；独立槽账本由输入接受历史预测
  completion: 逐笔对账每次接受、分配号、结果字段与释放号；背压期间无释放；无额外结果且结束时全部结清。
  status: active
- id: S-SLOT-FULL-RELEASE
  requirement: FC-SLOT
  stimulus: 先使六槽被未消费且未取消的记录占满，上游持续保持第七条合法请求；A 轮本拍无出口握手；B 轮在本拍令一个结果握手或重查握手释放一条，同时保持第七条至下一拍。
  expected: A 轮 io_in_ready=0 且无入口握手；B 轮释放当拍 io_in_ready 仍为 0 且不接受第七条；下一拍 io_in_ready 反映释放后的最低空槽，在握手沿接受第七条并分配该空槽；分配/释放号逐拍与独立账本一致，无多收或少收。
  oracle: LLPTW/component_spec.md P-SLOT 满槽边界与分配/释放顺序；独立槽占用账本
  completion: 满槽无释放与同拍释放两种情况均比较；B 轮相邻两拍握手与分配/释放号逐笔一致，无借用同拍释放槽。
  status: active
- id: S-SLOT-WAITCOVER
  requirement: FC-SLOT
  stimulus: 六槽占用且未取消时保持入口 io_in_valid=1 且 io_in_ready=0；分别构造本拍无结果/重查握手与本拍有结果或重查握手。
  expected: 两拍均无入口握手；COV-FULL 检查日志分别记录满槽等待的无释放与同拍释放两类；不以展示值推断接受。
  oracle: LLPTW/component_spec.md P-SLOT CK-WAIT 与 COV-FULL 覆盖合同
  completion: 两类等待覆盖箱各至少一次，样本来自已通过槽账本比较的轨迹。
  status: active
- id: S-SLOT-REQCACHE
  requirement: FC-SLOT
  stimulus: 分别构造同行已有待交付结果、同行有位图工作、同行有末次翻译未回三种前态；提交普通非跳转同行请求（同 vpn[37:3] 且同 s2xlate）且当拍无可共享的同行发出机会；另做存在共享发出机会的对照；缓存在 io_cache_valid
    && io_cache_ready 上升沿采样。
  expected: 三类前态分别使合格普通请求成为重查候选，io_cache_valid=1；单候选时 io_cache_bits_vpn/s2xlate/source 与候选键一致（按位或退化为选择）；缓存握手沿只释放对应槽恰好一次且不要求结果握手；无候选时
    io_cache_valid=0 且忽略负载；有共享发出机会的对照请求不成为候选；无握手不因展示释放。
  oracle: LLPTW/component_spec.md P-SLOT 重查形成条件、按位或/单候选等价与释放语义；独立槽账本
  completion: 三类候选条件与共享机会对照各至少一例逐项比较；候选键一致、释放号唯一；多候选并发留待 FC-CACHE-CONC。
  status: active
- id: S-READ-DIRECT-AF
  requirement: FC-READ
  stimulus: 非跳转方式 0/1 请求在入口握手沿被接受后，次拍在保护通道 0 判定拍驱动 io_pmp_0_resp_ld 或 io_pmp_0_resp_mmio 置位（含两输入均为 0 的对照）；存储侧就绪并返回，结果端在握手沿消费。
  expected: 保护地址 io_pmp_0_req_bits_addr 在入口接受后次拍等于 {ppn[35:0], vpn[8:0], 3'b0} 且为 8 字节对齐；ld 或 mmio 任一置位产生访问故障结果且该请求不产生独立访存读；合格对照继续发出读请求且无保护故障；空闲/跳转/刷新拍不按空闲保护地址判错。
  oracle: LLPTW/component_spec.md P-MEM 地址拼接与 PMP 响应判定语义；独立拼接算法与输入历史
  completion: 保护合格、ld 拒绝、mmio 拒绝三种逐笔比较；被拒请求无读握手且故障与判定一致；记录拒绝不凭返回伪造完成。
  status: active
- id: S-READ-ISSUE-SHARE
  requirement: FC-READ
  stimulus: 六个合格未屏蔽记录依次就绪，io_mem_req_ready 分轮为 0/1 并在发出握手沿采样，返回沿驱动 io_mem_resp_valid/id/value；构造低 3 位 0 与 7 的同行请求（同 vpn[37:3]
    同 s2xlate），分别与首项发出同拍被接受及首项发出后进入；另做不同 s2xlate 与仅 source/ppn 不同的对照；置位并撤销 io_mem_req_mask_N。
  expected: 读请求仅在未刷新且有合格未屏蔽候选时有效；背压拍不算发出且不占等待号；每次发出地址为低 36 位页号拼接 vpn[8:0] 与 3 位零且 8 字节对齐，id 为槽号零扩展；六路轮询自上次授予后向高号再回绕且复位历史为
    0；同键同行只发一次读，后到项并入已有等待号（同拍发出优先于旧等待号归并），返回按等待号多播到全部同号槽；source/ppn 差异不拆共享，s2xlate 不同不共享；屏蔽只排除对应候选。
  oracle: LLPTW/component_spec.md P-MEM 轮询、共享键与地址拼接；独立轮询仲裁模型与输入历史
  completion: 逐次发出核对地址、ID、握手与等待号，确认无重复读；屏蔽与背压对照无错误发出；每个候选最终结清。
  status: active
- id: S-READ-BYPASS-LATCH
  requirement: FC-READ
  stimulus: 已有同行等待存储返回；在其返回 valid 同拍接受同方式同行新请求（方式 0/1、方式 3 页检查异常、方式 3 无异常）；分别令 io_mem_flush_latch_<resp_id> 为 0 与 1；另在无同拍返回的对照拍接受同类请求；方式
    2 不在本场景判定。
  expected: 锁存对应位为 0 时，新请求直接使用该返回并优先于继续共享等待，按分支选择结果/位图（方式 0/1 或方式 3 页检查异常）或末次翻译（方式 3 无异常），仍需注册后交付；锁存对应位为 1 时不走直接旁路；无同拍返回的对照不能直接使用；逐号锁存只限制同拍旁路，不屏蔽其他槽的既有返回。
  oracle: LLPTW/component_spec.md P-MEM 同拍返回旁路选择与逐号刷新锁存；独立槽/返回账本
  completion: 四类分支与锁存 0/1 及无返回对照逐笔比较状态选择与结果/翻译去向；无重复交付。
  status: active
- id: S-READ-VALUE-BUFFER
  requirement: FC-READ
  stimulus: 对同一 512 位返回，分别以 vpn[2:0]=0..7 被接受（含边界 0 与 7），并在 N=0 与 N=1 两种情况下改变 vpn[3:0]；返回后次拍观察缓冲指示与回填身份，并构造连续返回；在 io_mem_buffer_it_<N>
    有效拍改变 io_l0_way_info 后消费结果。
  expected: 各槽按 vpn 低 3 位选择对应 64 位 PTE 项，N 置位时提取页号低 4 位被 vpn[3:0] 替换；io_mem_buffer_it_* 在返回次拍给出且受前拍自身为低限制，不连续拉高；io_mem_refill_vpn/s2xlate/source
    由寄存返回号索引并只在缓冲有效拍解释；普通读在缓冲拍旁路外部 io_l0_way_info 并锁存供后续使用；存储读返回不直接充当八个跳转 PTE。
  oracle: LLPTW/component_spec.md P-MEM PTE 提取、N 替换、缓冲不连续、回填与路信息旁路语义；独立 PTE 提取算法
  completion: 8 项选择、N 替换、缓冲时序、回填身份、路信息旁路与锁存逐项比较；空闲拍旁带不比较。
  status: active
- id: S-READ-L3-ADDR
  requirement: FC-READ
  stimulus: 方式 3 首次翻译成功后形成读请求；分轮令记录页号与翻译页号在 io_hptw_resp_bits_h_resp_entry_level=1/2/3 及 level=0（N=0/1）下不同且低 9/18/27 位可区分；下一拍驱动保护通道
    1 响应与存储返回。
  expected: 读地址取翻译页号，按 level=1/2/3 分别将原 PPN 低 9/18/27 位替换为翻译页号对应位，level=0 且 N 置位替换低 4 位，其余 level=0 不加替换；取低 36 位再接相同 vpn[8:0]
    与 3 位零偏移且 8 字节对齐；保护通道 1 地址与寄存地址对应拍采样，ld 或 mmio 置位产生访问故障且无独立读；末次翻译回复不再据此发起页表读。
  oracle: LLPTW/component_spec.md P-MEM 层级拼接规则与 P-HYP 末次回复语义；独立拼接算法
  completion: level 0(N=0/1)、1、2、3 各至少一例地址与故障逐项比较；合格请求读地址与返回结果一致。
  status: active
- id: S-READ-RT-CONFIG
  requirement: FC-READ
  stimulus: 在同一在途读请求接受后至返回/消费之间，分别只改变 io_csr_mPBMTE、io_csr_hPBMTE、io_csr_hgatp_mode 或 io_csr_mbmc_BME/CMODE 其中一个设置；另做所有设置不变的对照；每个变化重新走一次读返回分流。
  expected: 返回分流（是否进入末次翻译/位图、PBMT 许可与模式相关判定）按变化后的实时最新值决定，不随入口接受时冻结；仅改变一个设置不构成刷新也不清槽；结果字段与门控与实时值一致。
  oracle: LLPTW/component_spec.md P-MEM 配置裁剪、P-HYP PBMTE 规则与 P-BIT 实时使能语义；独立组合预测
  completion: 每个单设置变化及不变对照逐项比较分流与结果字段；不出现旧冻结值导致的路由错误。
  status: active
- id: S-HYP-ISSUE-ARB
  requirement: FC-HYP
  stimulus: 方式 3 首次类与末次类翻译候选分轮为仅首次、仅末次与两者并存；io_hptw_req_ready 延迟多拍后置 1；另做刷新拍对照与回复有效拍对照；在 io_hptw_req_valid && io_hptw_req_ready
    上升沿采样 source/id/gvpn。
  expected: io_hptw_req_ready=0 时 io_hptw_req_valid=0；ready=1 且存在仲裁候选且未刷新时 valid=1；两类各自六路轮询且首次类优先于末次类；负载携带 source、槽号零扩展 3
    位与 44 位页号（接受时=入口 PPN，读返回后=PTE 页号）；存在未回翻译时不并发发出另一请求，回复有效当拍也不并发；请求次数与候选守恒。
  oracle: LLPTW/component_spec.md P-HYP 请求门控、首次优先与六路轮询规则；独立仲裁器模型与槽历史
  completion: 每种 ready/候选/刷新组合下 source/id/gvpn 与独立账本一致，无请求次数错配。
  status: active
- id: S-HYP-RESP-MATCH
  requirement: FC-HYP
  stimulus: 首次/末次翻译请求发出后，在回复拍驱动 io_hptw_resp_valid=1；正向让 id 等于等待号且 38 位 tag 等于记录页号低 38 位；负向分别给错 id 与错 tag；采样回复字段写回与请求是否完成。
  expected: 仅 id 等于等待号且 {6'h0,tag} 等于记录页号时匹配，保存 tag/vmid/n/pbmt/ppn/perm/level 并按回复记录 gpf/gaf；错 ID 或错 tag 不写回、不完成、不消费等待项，后续正确回复仍可完成；首次成功无同行读可合并时下一拍经保护通道
    1 判定；末次成功供结果消费；页号高 6 位非零输入域不在本场景判定。
  oracle: LLPTW/component_spec.md P-HYP 回复匹配谓词与字段保存规则；独立匹配模型
  completion: 正负向逐笔比较字段写回与完成情况；错误回复不产生结果或错误写回。
  status: active
- id: S-HYP-FIRST-FAULT
  requirement: FC-HYP
  stimulus: 首次翻译回复分轮携带 GAF=1、GPF=1、GAF=0 且 perm_r=0、以及 GAF=GPF=0 且 perm_r=1 的合格对照；回复后下一拍观察保护/结果路径与是否继续发读。
  expected: GAF、GPF 或无 GAF 且无读权限三种输入均报首次故障（io_out_bits_first_s2xlate_fault），无读权限并入 GPF；对应结果携带首次故障与 GPF/GAF 且不继续发出读请求；合格对照不报首次故障并继续首次成功路径；故障只报一次且无额外结果。
  oracle: LLPTW/component_spec.md P-HYP 首次故障归属规则；独立故障真值表
  completion: 四种输入逐笔比较故障字段、后续请求有无与结果次数。
  status: active
- id: S-HYP-LAST-FAULT
  requirement: FC-HYP
  stimulus: 末次翻译回复分轮携带 GPF/GAF 与字段组合，另做合格对照；在结果消费沿观察 io_out_bits_h_resp_gpf/gaf 与 io_out_bits_h_resp_entry_* 并核对是否再发页表读。
  expected: 末次回复按回复记录 GPF/GAF，匹配回复保存 tag/vmid/n/pbmt/ppn/perm/level；末次成功进入结果且不再发页表读；结果故障与翻译字段逐字段与回复一致；无额外结果或额外翻译。
  oracle: LLPTW/component_spec.md P-HYP 末次记录与结果字段语义；独立字段映射
  completion: 故障与合格各至少一例，结果字段逐项零差异，结果恰好一次。
  status: active
- id: S-HYP-PTE-GATE
  requirement: FC-HYP
  stimulus: 先构造通过检查的对照读返回；分别单独构造保留位非零、PBMT=3、非零 PBMT 未获许可、PTE 无效或非叶、只写不读、N 置位且页号低四位非 8，逐项只改一个条件；观察是否产生末次翻译请求及结果故障。
  expected: 任一阻断条件使该 PTE 不进入后续（不产生末次翻译且不按成功完成）并体现对应异常；合格对照正常产生末次翻译；条件互不掩盖；方式 0 使用 io_csr_mPBMTE，非零方式使用 io_csr_hPBMTE 许可判定。
  oracle: LLPTW/component_spec.md P-HYP PTE 检查与 PBMTE 选择规则；独立检查真值表
  completion: 每个单条件及对照逐项比较是否产生末次翻译与结果故障；无错误进入翻译。
  status: active
- id: S-HYP-MODE-RANGE
  requirement: FC-HYP
  stimulus: 对有效且无前级页故障的页号高位，分别构造 io_csr_hgatp_mode=8 时高 15 位非零/为零、mode=9 时高 6 位非零/为零、其余模式同样输入；另构造已有前级页故障项并令高位越界；每次只改变模式或页号之一。
  expected: 模式 8 检查页号高 15 位、模式 9 检查高 6 位、其余模式该项为零；越界仅对有效且无前级页故障的项产生对应结果；前级页故障已阻断的项不被越界再次改变。
  oracle: LLPTW/component_spec.md P-HYP 模式越界规则；独立位域比较模型
  completion: 各模式边界两侧及前级故障对照逐项比较越界判定与结果。
  status: active
- id: S-HYP-PMP1
  requirement: FC-HYP
  stimulus: 首次翻译成功且无可合并同行读；下一拍在保护通道 1 判定拍采样 io_pmp_1_req_bits_addr，并分别令 io_pmp_1_resp_ld 或 mmio 为合格/拒绝；合格后发出读并返回消费；另在末次翻译响应拍改变
    hpaddr 相关字段但不作为判定拍。
  expected: 首次成功次拍 io_pmp_1_req_bits_addr 等于按层级与低 36 位拼接的 hpaddr[47:0]；ld 或 mmio 置位产生访问故障且不发出独立读；合格对照继续读；末次翻译响应不作为 pmp1 判定拍，空闲旁带按
    FC-RTL-SIDEBAND 保持未证明。
  oracle: LLPTW/component_spec.md P-MEM 翻译读保护地址与 P-HYP 首次成功路径；独立地址拼接模型
  completion: 合格、ld 拒绝、mmio 拒绝三种判定逐笔比较地址、故障与是否发出读。
  status: active
- id: S-BIT-JUMP
  requirement: FC-BIT
  stimulus: 入口 jmp_bitmap_check=1 被接受，给出八项可区分的 PTE、hitway、vpn 低 3 位与 s2xlate；位图服务就绪后完成请求握手，在返回拍驱动 cf/cfs 向量与匹配 id，并分别让一个 cfs
    位不同；另做 bitmap_enable 开/关对照。
  expected: 跳转绕过正常读且不发访存读；保存八项 PTE 与命中路；检查页号取 PTE[vpn[2:0]][45:10]、N=PTE[vpn[2:0]][63]；请求 bmppn/id/vpn/way_info/s2xlate/n
    与独立提取一致；匹配返回写 CF/CFS 后结果 ptes/cfs 与写入一致；结果 af 按实时 bitmap_enable 与 cf 的与再或保护故障计算；使能关闭不撤销已生成的显式跳转候选。
  oracle: LLPTW/component_spec.md P-BIT 跳转字段、选择与门控规则；独立 PTE 位域提取与向量映射
  completion: 请求字段、返回写入、结果 PTE/CFS/af 逐字段比较；无访存读副作用；使能开/关各至少一例。
  status: active
- id: S-BIT-READ-DERIVED
  requirement: FC-BIT
  stimulus: 普通读返回无需末次翻译、无页故障阻断；使能开时返回，在缓冲指示拍给 io_l0_way_info 后改变该输入；消费前切换 BME 或 CMODE 使能；另在使能关闭时产生同类读返回作为对照。
  expected: 使能开时普通读返回进入位图请求；普通读路径在缓冲拍直接旁路外部 io_l0_way_info 并锁存供后续使用；检查页号与 N 按 vpn 低 3 位取 PTE 字段；普通分配清零跳转 PTE，CFS 初值来自入口并在匹配回复覆盖；使能关闭时普通读不新引位图检查且
    CF 不贡献 af；已生成候选不因随后关闭被撤销；消费前切换使能后 af 按实时值计算。
  oracle: LLPTW/component_spec.md P-BIT 读派生、路信息旁路与使能规则；独立提取与门控模型
  completion: 使能开/关、路信息旁路与锁存、结果字段与 af 逐项比较；关闭对照无位图请求且 cf 不致 af。
  status: active
- id: S-BIT-ARB
  requirement: FC-BIT
  stimulus: 构造位图请求两组（高组与低组）各有若干候选；复位后首拍两组均有效；连续两拍两组均有效且 io_bitmap_req_ready=1；交替令组内历史选中项有效与失效；另令握手背压若干拍后恢复。
  expected: 两组均有效时复位后先选高组；连续双方有效且每拍接受时两组交替；组内历史选中项仍有效则选它，否则低号优先；等待期间不锁定仲裁展示，新候选或背压可改变展示；只有非刷新候选才有效；选中请求字段与独立仲裁模型一致。
  oracle: LLPTW/component_spec.md P-BIT 两组三路仲裁协议；独立仲裁历史模型
  completion: 复位后优先、交替、组内历史与低号回退、背压对照逐拍比较选中请求字段。
  status: active
- id: S-BIT-SHARE-RESP
  requirement: FC-BIT
  stimulus: 两个等待位图返回的项具有相同低 36 位页号但 vpn/路不同；首项请求握手后第二项在等待期进入并共用选中号；位图服务分别返回带匹配等待号与不匹配号的响应；在返回前与返回后观察 io_bitmap_resp_ready。
  expected: 请求握手让同低 36 位页号的待查项共用选中号且不比较 vpn 或路；任一等待项存在时 io_bitmap_resp_ready=1 且不校验返回 ID；返回握手仅等待号相符的槽写入单项 CF 与八项 CFS，未匹配槽不写；匹配返回后结果
    cf/cfs 与写入一致；错号握手不推断写入；不同页号不共享。
  oracle: LLPTW/component_spec.md P-BIT 共享号与返回写入规则；独立等待号与向量账本
  completion: 共享请求数不重复、返回 ready 时序、匹配与错号写入及结果逐项比较；无错号写污染。
  status: active
- id: S-FLUSH-FIVE
  requirement: FC-FLUSH
  stimulus: 建立读在途且结果背压的在途状态（含已发出访存读、翻译请求与位图请求候选）；分五轮分别单独置高 io_sfence_valid、io_csr_satp_changed、io_csr_vsatp_changed、io_csr_hgatp_changed、io_csr_priv_virtChanged
    之一一拍；在刷新拍观察三个目标请求 valid、入口 ready、结果/重查 valid 与位图返回 ready，刷新沿后观察旧结果/重查，排空旧回复后送新键。
  expected: 五源相或在刷新当拍屏蔽 io_mem_req_valid、io_hptw_req_valid、io_bitmap_req_valid 为 0；刷新不直接压低 io_in_ready、io_out_valid、io_cache_valid、io_bitmap_resp_ready；刷新沿优先清除全部槽占用，即使当拍入口握手也不保留请求；沿后旧结果与重查不再有效；恢复后可重新接受新请求并完成；每源至少一例零泄漏。
  oracle: LLPTW/component_spec.md P-FLUSH 刷新门控、清除与可见握手语义；独立槽账本与取消拍记录
  completion: 五源逐轮比较刷新拍目标 valid/可见 ready 与沿后旧结果/重查有效性；新键恢复接受与消费；每源零违例。
  status: active
- id: S-FLUSH-RESET
  requirement: FC-FLUSH
  stimulus: 在存在槽占用、缓冲命中与非零仲裁历史时施加 io_reset 高有效异步脉冲（复位释放避开 clock 上升采样沿）；释放后重新提交多槽请求并观察入口接受与访存轮询授予顺序；另做五类刷新后仲裁历史保持的对照。
  expected: 复位异步立即清除槽占用、缓冲命中与仲裁历史；复位后入口可用且无旧结果或重查；释放后首个正常沿可接受；访存轮询自复位历史 0 起选；五类刷新只清槽占用不清仲裁历史，子仲裁按自身 ready 与候选更新。
  oracle: LLPTW/component_spec.md P-FLUSH 复位与刷新差异规则；独立仲裁历史账本
  completion: 复位前后占用/缓冲/结果与恢复后轮询顺序逐项比较；刷新对照仲裁历史保持。
  status: active
- id: S-PERF-STATS
  requirement: FC-FLUSH
  stimulus: 按已知拍序调整入口活动（io_in_valid 与 ready 变化）与读背压（io_mem_req_ready=0/1），并在中途施加一次刷新与一次复位；记录入口握手、入口 valid 且未就绪、公开读握手、等待存储返回的槽数四类事件序列及两级后输出。
  expected: io_perf_0..3_value 依次为入口握手、入口 valid 且未就绪、公开读握手、等待存储返回的槽数；内部 1/1/1/3 位零扩展至 6 位；四路均经两级上升沿寄存，在已知历史拍输出与两拍前事件一致；无复位清零且不裁剪刷新/复位拍事件；统计无使能裁剪。
  oracle: LLPTW/component_spec.md P-FLUSH 统计事件定义、两级延迟、无复位清零与无使能裁剪；独立事件历史计数模型
  completion: 四路计数映射、两级延迟、刷新拍计入、复位保留与宽度零扩展逐拍比较；未知历史拍不比较。
  status: active
- id: S-FLUSH-CFG
  requirement: FC-FLUSH
  stimulus: 有在途槽时分别单独改变 io_csr_mbmc_BME、io_csr_mbmc_CMODE、io_csr_mPBMTE、io_csr_hPBMTE 或 io_csr_hgatp_mode 数值之一（每次只改一项），不置任何刷新源；观察槽占用、目标请求
    valid 与状态。
  expected: 单独配置变化不构成刷新：不产生五源或的屏蔽与清除效果，不清槽、不屏蔽访存/翻译/位图请求；统计无使能裁剪；对应实时功能影响由读返回分流场景比较。
  oracle: LLPTW/component_spec.md P-FLUSH 刷新表达式与配置裁剪条款
  completion: 每项单设置变化及对照观察无取消与无屏蔽副作用，并记录与实时功能场景的交叉引用。
  status: active
- id: S-ENV-SRC2
  requirement: FC-ENV-SRC2
  stimulus: 合同确认后在合法域提交 source=2 请求并观察是否保留记录与产生结果（当前不执行判定）。
  expected: 待上游/系统合同确认，当前无独立判据。
  oracle: pending-owner-confirmation，尚无独立依据
  completion: 取得来源 2 合法输入域与可观察结果合同后补定向比较；当前保持 deferred。
  status: deferred
  reason: FC-ENV-SRC2 为 open：来源 2 系统用途与应产生结果未经上游/系统合同确认；不得以 RTL 丢弃行为作正确性依据或正常反例。
- id: S-ENV-S2X2
  requirement: FC-ENV-S2X2
  stimulus: 合同确认后构造方式 2 同拍返回旁路与同行共享序列（当前不执行判定）。
  expected: 待 xlate 模式 2 系统合同确认，当前无独立判据。
  oracle: pending-owner-confirmation，尚无独立依据
  completion: 取得方式 2 合法范围与应走路径合同后补预期与观察；当前保持 deferred。
  status: deferred
  reason: FC-ENV-S2X2 为 open：s2xlate=2 合法范围与同拍返回/同行共享应然行为未确认。
- id: S-ENV-SHARE
  requirement: FC-ENV-SHARE
  stimulus: 合同确认后构造同键共享与错号/过期返回边界（当前不执行判定）。
  expected: 待缓存/位图服务的一致性与隔离合同确认，当前无独立判据。
  oracle: pending-owner-confirmation，尚无独立依据
  completion: 取得共享键一致性与返回隔离规则后定义合法域与隔离职责；当前保持 deferred。
  status: deferred
  reason: FC-ENV-SHARE 为 open：共享键一致性前提与错号/过期返回隔离规则未确认。
- id: S-ENV-TAG
  requirement: FC-ENV-TAG
  stimulus: 合同确认后构造方式 3 页号高 6 位非零与为零成对输入，观察 tag 匹配（当前不执行判定）。
  expected: 待 HPTW/系统确认 38 位 tag 对 44 位页号高位编码；当前该输入域不可判定。
  oracle: pending-owner-confirmation，尚无独立依据
  completion: 取得高位恒零或扩展 tag 的合同后补匹配判据；当前保持 deferred。
  status: deferred
  reason: FC-ENV-TAG 为 open：HPTW tag 仅 38 位而页号 44 位，高 6 位如何编码未确认。
- id: S-ENV-FLUSH
  requirement: FC-ENV-FLUSH
  stimulus: 合同确认后构造刷新与目标握手/迟到返回同拍及刷新后旧响应到达（当前不执行判定）。
  expected: 待系统集成确认同拍消费取舍与迟到旧响应隔离合同，当前无独立判据。
  oracle: pending-owner-confirmation，尚无独立依据
  completion: 取得同拍消费与旧响应排空/隔离合同后补预期；当前不得以 RTL 行为关闭。
  status: deferred
  reason: FC-ENV-FLUSH 为 open：刷新同拍对端消费取舍与旧响应隔离责任未确认。
- id: S-CACHE-CONC
  requirement: FC-CACHE-CONC
  stimulus: 对重查背压连续输入多个同行请求，观察是否出现多个重查候选并存（当前不执行判定）。
  expected: 待缓存合同确认候选互斥或并发语义；若并发需定义按位或键与释放号应然结果。
  oracle: pending-owner-confirmation，尚无独立依据
  completion: 取得缓存合同或有界实验确认互斥或并发语义；当前保持 deferred。
  status: deferred
  reason: FC-CACHE-CONC 为 open：多个重查候选能否并发未证实，按位或键与释放编号可能不唯一。
- id: S-RTL-FIELDS
  requirement: FC-RTL-FIELDS
  stimulus: 同一槽先后承载翻译路径与直接路径，或新请求加入等待同伴后观察结果翻译字段（仅特性刻画候选）。
  expected: 无独立消费者合同；RTL 保留/继承行为仅作 inferred 候选，不假定非翻译路径字段清零。
  oracle: LLPTW/rtl/LLPTW.sv 实现的候选刻画（inferred），非独立 oracle
  completion: 取得上游消费者合同后确定期望与比较；当前只作特性刻画，不将 RTL 值当作 confirmed。
  status: deferred
  reason: FC-RTL-FIELDS 为 inferred：component_spec 未定义非翻译路径结果翻译字段语义，缺上游消费者合同。
- id: S-RTL-SIDEBAND
  requirement: FC-RTL-SIDEBAND
  stimulus: 在无判定/缓冲的拍改变入口/响应输入并观察空闲拍保护地址与回填旁带（仅特性刻画候选）。
  expected: 无 PMP/存储服务空闲拍采样合同；只在对应判定/缓冲拍解释旁带，空闲拍变化不判为错误。
  oracle: LLPTW/rtl/LLPTW.sv 无复位寄存器的候选刻画（inferred），非独立 oracle
  completion: 确认空闲拍无要求或只在有效拍采样；默认场景不在无合同空闲拍比较这些旁带。
  status: deferred
  reason: FC-RTL-SIDEBAND 为 inferred：缺少 PMP/存储服务空闲拍采样合同。
```
