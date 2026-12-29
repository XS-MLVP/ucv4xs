# slice2 验证规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `Slice_2` · [来源与回归证据](../../../manifest/slice2.json)

新增 A 通道 echo_isKeyword 输入。通过当前实例的 SinkA 原生信号检查 valid 和关键字的四种组合及撤销，期望空闲时清零、有效时按输入传递。保留原目录、仲裁、数据和回压场景。此局部检查不能推导跨切片一致性。

使用 UCV 的原生构建，种子 1，单 worker，选择该 DUT 的全部测试。按物理行汇总原始行及分支计数，门槛 60%，保留分支与翻转原始统计。功能组按原有目标登记。未闭合项保留，资产验收不代表硬件签核。

### 本次 UCV 回归范围

本次保留前次交付摘要中的 70 个用例节点，当前完整选择共 71 个，包含环境自检。相对前次摘要增加 1 个节点，其中包括预置工程已有的增量。原始行命中 6034/7518（80.26%），未排除生成封装。功能覆盖率为 18.04%。用例统计为 61 PASS、6 UNCERTAIN、4 FAIL。

仍有功能目标未闭合，涉及 `slice2.c_handshake`、`slice2.hit_miss`、`slice2.mshr`、`slice2.replace`、`slice2.error`、`slice2.hint`、`slice2.prefetch_resp`、`slice2.cdp`、`slice2.b_resp`、`slice2.d_resp`、`slice2.e_ack`、`slice2.tx_req`、`slice2.tx_rsp`、`slice2.tx_dat`、`slice2.rx_rsp`、`slice2.rx_dat`、`slice2.rx_snp`、`slice2.pcrd`、`slice2.stat_refill`、`slice2.stat_miss`、`slice2.stat_perf`、`slice2.bore_ctrl`、`slice2.bore_mbist`、`slice2.reset`、`slice2.reset_cancel`、`slice2.legal_domain`。

当前失败节点中，4 个在旧摘要中也曾失败，0 个为本次新增失败节点。节点重叠不能证明根因相同。保留全部比较和反例，硬件归因待确认。逐例结果见来源清单的 `non_pass` 与 `incremental_review`。

## 历史合同与证据范围（task-42）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 1. 范围、资料与依据状态

本文件针对 DUT `slice2`（`Slice_2`）维护功能验证的场景、独立预期、观察点、完成义务与范围处置。设计依据来自 `ut_project/docs/spec/design/slice2.md` 及 staged RTL；`UTProject(action="inspect")` 确认 `document_mode=derive`、`documents={}`，没有启动时提供且内容未变的独立规格。因此本文件中的预期只能来自输入历史、地址/数据算术、握手不变量和 staged RTL 的候选刻画；需要外部协议或微架构合同才能确认的项在 `oracle` 或矩阵 `reason` 中标为 gap，不伪造 `confirmed`。

本阶段不运行 DUT，不填写实际运行结果。`behavior_matrix` 的 `planned` 表示后续必须由真实 `Slice_2` 运行和 `ut_check` 比较的单元；`gap` 表示当前缺少独立判据、合法激励路径或可观察端口；`out-of-domain` 表示由上游或下游承接。实际运行记录、失败与覆盖证据留在 `docs/reviews/` 和 `results/`，不回填本文件。

## 2. 行为族、等价类与结果域

场景按行为族和结果域划分，不把场景名当成实际观察，也不以测试 API 名代替 DUT 信号。合法前提、历史条件、可区分正误的样本和状态处置如下。

| 行为族或组合 ID | 合法前提与历史 | 合并或拆分依据 | 可检查的正确/错误差异 | 断言或比较位置 | 状态 |
|---|---|---|---|---|---|
| FG-A-ACCEPT | 复位释放；A 通道按 valid/ready 保持；A 与预取请求合法 | A 握手、背压、A 优先于预取、预取 tag/set 折叠分别拆分 | 错误实现可能在 ready=0 时接受、丢失字段、让预取抢占 A 或错误拼接 tag/set | `io_in_a_valid/ready`、`io_prefetch_req_valid/ready`、后续 D/B/tx 端口 | planned 与 gap 并存 |
| FG-C-ACCEPT | 复位释放；C 通道单拍或多拍合法；缓冲未满或正在接收多拍 | 单拍、多拍、缓冲满、4 条目数据、release/refill 写、corrupt 映射分别拆分 | 错误实现可能多收一拍、提前形成任务、覆盖缓冲、拼错 512-bit 数据或混淆 corrupt/denied | `io_in_c_valid/ready`、`io_in_c_bits_*`、后续 D/tx 数据与错误字段 | planned 与 gap 并存 |
| FG-PIPE | 复位释放；SRAM 经合法历史初始化；A/C/RXSNP 合法事务 | 冷缺失、回填后命中、MSHR 合并/容量/重试、8 way 替换、错误、提示、预取训练、CDP 分别拆分 | 错误实现可能重复发 tx 请求、丢响应、错判命中、选错 victim、漏报/重复报错误或提示、错误触发 CDP | D/B/tx、l2Miss、dataRefill、error、l1Hint、prefetch_train/resp、cdp_triggers | planned 与 gap 并存 |
| FG-RESP | 复位释放；存在可返回的 B/D 响应；E 通道由上游发送 | B 地址/别名、D 握手/数据/背压、E sink 释放分别拆分 | 错误实现可能重复响应、丢响应、背压时改 payload、错拼地址或错误释放 sink | `io_in_b_valid/ready/bits_*`、`io_in_d_valid/ready/bits_*`、`io_in_e_valid/bits_sink` | planned 与 gap 并存 |
| FG-NOC | MSHR 或响应路径产生 tx；NoC 按合法节奏返回 rx | tx_req/tx_rsp/tx_dat 背压、rx_rsp 匹配、rx_dat 排序/错误、rx_snp 流控分别拆分 | 错误实现可能背压丢拍、重复/错配 txnID、错误复制数据、错算 beatMask/校验或误匹配 snoop | `io_out_tx_*`、`io_out_rx_*`、D 数据与 dataRefill | planned 与 gap 并存 |
| FG-CRED | MSHR 需要 credit；外部 grant 按合法节奏返回 | 查询归属、grant 前不推进、grant 后一次推进分别拆分 | 错误实现可能无 grant 就发 tx_req、查错端口、重复查询或重复发送 | `io_pCrd_0..15_query_*`、`grant`、`io_out_tx_req_valid` | planned 与 gap 并存 |
| FG-STAT | MSHR 等待 grantfirst 并收到 rxdat；MSHR 活动；相关事件发生 | dataRefill 触发/计数、l2Miss 组合条件、perf 输出分别拆分 | 错误实现可能重复 refill、漏报 l2Miss、在非 grantfirst 触发或错误更新计数器 | `io_dataRefill_*`、`io_l2Miss`、`io_perf_*_value` | planned 与 gap 并存 |
| FG-SRAM | 外部提供合法 SRAM 宏控制或 MBIST/bore 请求；正常访问与测试访问边界待确认 | 18×7 控制透传、Directory/DataStorage bore 分发、范围外 array、all 广播分别拆分 | 错误实现可能错分发 array、错用 ack 条件、错选 outdata 或让控制产生额外事务 | `sigFromSrams_bore_*`、`boreChildrenBd_bore_ack/outdata`、正常访问端口 | planned 与 gap 并存 |
| FG-RESET | 空闲或在途状态；异步高有效 reset；SRAM 不复位 | 空闲复位、SRAM 保持、无复位位、在途取消分别拆分 | 错误实现可能清掉 SRAM、复位未清零 valid、把旧响应归属新事务或假设无复位位为零 | 复位期间/释放后的各 valid/ready、error、SRAM 读回与后续事务 | planned 与 gap 并存 |
| FG-LEGAL | 各通道由上游/下游按合法协议驱动 | A/C/B/D/E、tx/rx、prefetch、credit、MBIST 合法域分别拆分 | 非法探针不能作为正常功能反例；错误实现可能依赖未声明的编码或握手保持假设 | 各通道 valid/ready/字段与外部合同 | gap |

## 3. 硬件事务场景与完成义务

每个场景用真实硬件事务描述：生产者在哪个端口、以何种前态和历史、在什么有效条件下送什么；接收端在哪个时钟沿检查哪个输出；是 valid/ready 握手、单周期事件、保持电平还是组合传播。单元测试代驱的上游只说明接口角色，不把上游整机行为当成本层观察。

`scenarios` 的 `stimulus` 写清合法输入、前态、历史与背压；`expected` 写清正确结果和可区分的错误结果；`oracle` 标明来源与适用范围；`completion` 写清何时算观察完成，包括响应归属、次数、拍序和有限窗口内无额外响应。`behavior_matrix` 逐行把同一 FC 下的场景和 CK 关联到独立可错结果；同一结果可逐笔多次比较，但不把拍号或运行时事务号拼进 `id`。

本轮所有场景保持 `active` 或显式 `deferred/out-of-domain`；`planned` 仅出现在 `active` 场景。独立判据或观察不足的结果保留为 `gap`，并在 `reason` 写明缺什么、如何关闭以及由谁承接。

## 4. 独立 Oracle、身份与粒度

| 来源或方法 | 版本与适用域 | 可独立推导的 expected | 不可推导或保留 gap |
|---|---|---|---|
| staged RTL | `inputs/rtl/*.sv`，本次 node009 基线 `5c80ed989e73627875fc0d7ff03516daee0aec84` | 地址切片、字段拼接、握手/背压公式、计数/脉冲条件、容量边界、固定复位值和寄存器级延迟的候选刻画 | CHI opcode/param/size 编码、响应错误码、替换/重试算法、E-ACK、perf 事件、SRAM 控制语义、复位取消、合法输入域 |
| 输入历史与快照 | A/C/prefetch/refill/地址/数据输入 | 接受次数、输入字段身份、256-bit 拍序、512-bit 拼接、source/txnID/alias 归属 | 下游响应 opcode/param/respErr 编码、内部物理槽号、消费者是否采用提示/预取 |
| 容量与协议不变量 | 16 MSHR、8 way、4×2 C 数据缓冲、10 项 prefetch_resp、18 SRAM bank | 每个已接受请求仅产生对应次数响应、满时反压、恢复后不丢失、不重复、不越界 | victim 选择、MSHR 分配/重试策略、内部状态时序、所有未导出字段 |
| 待确认外部合同 | `pending-owner-confirmation` | 当前不生成 confirmed expected | CHI/微架构接口合同、错误注入合同、SRAM 宏/MBIST 控制合同、复位取消合同、性能事件定义 |

身份与粒度必须显式绑定：`set=address[17:8]`（10 bit）、`tag=address[47:18]`（30 bit）、`off=address[5:0]`（6 bit）；cache line 为 64 B（512 bit），单拍数据为 32 B（256 bit）。A/C 身份使用 `source[7:0]`；NoC 使用 `txnID[11:0]`，但 RXRSP/RXDAT 仅以低 8 位匹配 MSHR（OP-03）；`sink[7:0]`、`pCrd srcID[11:0]`、`tgtID/returnNID/homeNID[11:0]` 分属不同接口。预取 tag/set 折叠（OP-02）、RXDAT 256→512 复制与 dataID 编码（OP-04/OP-05）、hint `source-0x40`（OP-07）、B 通道 data 仅承载 alias（OP-08）、error/perf 无复位位（OP-09）和内部状态不可观察（OP-10）均保持未证明，直到独立合同或观察方案关闭。

## 5. 大空间、定向与抽样策略

状态空间包含 1024 sets × 8 ways × 16 MSHR、4 个 C 数据缓冲条目（每项 2×256-bit 拍槽）、10 项 prefetch 响应队列、16 个 perf 计数器、18×7 SRAM 控制以及多通道背压组合，不要求完整笛卡尔积。

定向边界包括：同一 set 填满 8 way 后触发第 9 次缺失；16 个 MSHR 填满后的第 17 个请求与释放恢复；C 缓冲 0/1/4 条目、单拍/两拍、满时多拍 stall 与单拍边界；两拍数据使用可区分 256-bit pattern 并核对 512-bit 拼接；source 取 0x40/0x63/0x64/0x7F；txnID 低 8 位匹配与高 4 位扰动；dataID 0/1/2 及域外 3；array 取 0x35/0x3E/0x3F/0x46 及范围外；reset 空闲/在途与 SRAM 保持；各 valid/ready 通道的 hold/release 背压。

大地址、大 tag 与大数据的剩余空间采用非零唯一 pattern、成对边界交叉和合法域确认后的种子抽样，并在每次抽样中核对实际到达的输入和比较结果；抽样不代表穷举。替换 victim、MSHR 分配/重试策略、prefetch/CDP metadata、E-ACK/credit 时序、SRAM 宏控制与复位取消等大空间语义当前保留 gap，不用非法探针换取覆盖。

### 5.1 公共事务接口、最小合法事务与基础判据

本节的接口约束用于后续基础 API 测试和功能模板，不替代 §2–§5 已定义的完整功能场景。`ARequest`、`BoreRequest` 和 `ResetPulse` 是测试唯一构造的请求对象：必需身份字段不得缺失，未知键必须拒绝，所有整数字段按生成端口位宽检查；CHI opcode/param/size/source 的协议合法域仍为 `open`，不能把位宽合法偷换成协议已确认。`BoreRequest(array=0x00, all=0)` 只保留为范围外压力对象；历史真实运行中观察到的 ack 继续作为未关闭 OPEN 观察，不因接口可构造或字段合法而记为 PASS。

最小 A 事务使用 `ARequest(opcode=4, param=0, size=6, source=任意 8-bit 值, address=任意 48-bit 对齐候选)`，其余可选 payload 取 0；在没有独立 CHI 合同时，独立预期只检查 accepted 输入历史的 `source` 守恒及 D 响应结构位宽，不能臆造 opcode/param/data 值。最小 bore 事务使用 `BoreRequest(array=0x35, writeen=1, be=0xff, addr=0x12, indata=0x5a5a5a5a 等 148-bit 内的显式非零 pattern, expected_ack=1, expected_outdata=None)`；其独立预期来自本次请求历史中的显式 ack 义务和可选读数据义务，非读事务不臆造 `outdata` 数值，但始终检查其 148-bit 结构宽度。上述请求是基础 API 的合法控制样本；`array=0x35..0x46`、`all` 广播与正常访问互斥仍缺独立合同，保持 inferred/open。

公开生命周期必须区分四件事。`env.submit_a/submit_bore` 仅提交请求并返回 transfer，返回时仍可为 `PENDING`，不证明 DUT 已接受；driver 以真实 `valid && ready` 推进到 `PROCESSING` 才表示接受，并由 scoreboard 在该 accepting history 上运行独立 expected source。`env.send_a/send_bore` 等待同一 transfer 的首次响应，只有接受、monitor 采样和 comparator 完成后才返回；它仍不证明没有额外响应。`env.finish` 在场景停止发请求后等待全部义务并检查缺响应、超时和额外响应；它不得补响应、自动复位、改宽或根据 actual 反向生成 expected。测试不得直接写物理引脚，也不得在 `Execution` 内额外调用 `Step`。

响应对象保存本次 snapshot 中每个 LogicValue 的实际采样宽度（`DResponse.sampled_widths` 覆盖 opcode/param/source/sink/denied/echo_isKeyword/data/corrupt，`BoreResponse.sampled_widths` 覆盖 ack/outdata）；独立 expectation 保存规格宽度（D：4/2/8/8/1/1/256/1，bore：1/148）。比较器先检查所有结构宽度，再比较当前已独立的 source、ack 和可选 outdata；X/Z 经严格 `as_int()` 拒绝，不静默转为零。该阶段的完成条件是公共方法、生命周期语义、封闭 schema 与宽度正反自检全部可调用并通过 Check；它不运行尚未实现的全量功能模板，也不把基础 API 自检算作端到端硬件通过。

### 5.2 独立参考模型、已知样本与未证明范围

独立模型位于 `ut_project/model.py`，只从设计/验证规格、固定配置和接受输入历史计算预期，不读取 actual。其适用范围绑定到固定 `Slice_2` 配置：1024 sets × 8 ways × 64 B line、32 B data beat、16 MSHR、4×2 个 C 256-bit 拍槽、18 个 SRAM bank（Directory `0x35..0x3E`、DataStorage `0x3F..0x46`）。输入身份和单位与 §2、§5 一致：48-bit 字节地址、`source[7:0]`、`txnID[11:0]`、`sink[7:0]`、256-bit 数据拍与 512-bit line；模型显式保留 `address[7:6]` 未进入候选任务字段的事实，避免把实现观察抹平为传统 cache 切片。

模型自检使用 `@pytest.mark.selftest` 与 `@pytest.mark.modelcheck`，不计入 DUT 功能覆盖。根 `conftest.py` 的 `reference_model` fixture 每例构造新的 `Slice2RequestModel`，并在正常或异常退出时调用 `close()` 清空 pending/completed 状态；对应自检覆盖入口可调用、实例隔离和两条 teardown 路径。已知答案覆盖：地址切片与未映射位、预取 `tag[1:0]`/set 折叠、C 单/双拍公式与 `{beat1,beat0}`、hint `0x40/0x63/0x64/0x7F/0xA3` 边界、RXRSP 低 8 位匹配、RXDAT dataID 0/1/2/3 与反相逐字节奇偶、bore 范围边界与 ack 真值表、逐 source 请求-响应守恒。错误规则对照分别使用“只按 size 判拍数”“普通奇偶”“把 0x34..0x47 当连续 bank”“只检查 source 低 6 位的 isDcache”“不按 source 消费义务”等变体，要求与独立模型产生不同结论，防止正负样本同源于错误算法。

以下语义不因模型存在而转为 confirmed：CHI opcode/param/size 与响应编码、C 未知 opcode 的 corrupt/denied 映射、RXDAT dataID=3 和 256→512 复制意图、RXRSP 高 4 位语义、hint `source<0x40` 与事件到 `isKeyword/hasData` 映射、bore `all` 广播/范围外选择/与正常访问互斥、固定延迟、复位取消。对范围外 bore，模型保留 `OPEN` 判定；历史真实运行中的 `ack` 观察仍作为 OPEN 证据保留，不能由模型改成 PASS。该模型自检只证明预期计算与错误规则可区分，后续 active 场景仍须在真实 DUT 上逐例运行并比较。

## 6. 覆盖目标、范围处置与残余

按 `COVERAGE-POLICY.json`，原生覆盖目标为 line ≥ 99%、branch ≥ 99%、toggle ≥ 90%，功能覆盖默认每个正权重 cover group、cover point 和 cross 达到 100%；`required_scenarios_and_gap_review` 保持 unchanged。不得通过删除 bin、降低 goal、缩小交叉或扩大排除取得绿色结果。

本文件只声明计划与范围处置：每个场景和 CK 至少有一条矩阵处置；每个 FC 至少有一个 active 场景；需要独立合同或观察证据的结果保持 `gap`。`out-of-domain` 仅在明确由上游或下游承接时使用，排除不等于通过。未确认的 OP-01..OP-10、FC-E-ACK、FC-STAT-PERF、FC-BORE-CTRL、FC-RESET-CANCEL 和 FC-LEGAL-DOMAIN 均保留未证明状态，后续运行不得静默计入硬件通过。

## 7. 后续执行与证据位置

后续阶段在 `ut_project` 实现环境、比较器、采样与用例，使用登记的 pytest fixture 和构建配方运行真实 `Slice_2`；每个 `planned` 单元必须由对应 nodeid 的真实运行通过 `ut_check` 比较。实际运行结果、失败、覆盖缺口和归因记录写入 `docs/reviews/`、`results/` 与 `docs/bugs/`，不回填本规格。失败使用 `WaveInfo` 查看真实节点与信号窗口，覆盖缺口使用 `CoverageInfo` 与原生 `coverage_batch` 审阅；不得以本阶段的计划替代实际硬件证据。

```yaml
kind: verification
dut: slice2
behavior_matrix:
- id: M-A-ACCEPT-HANDSHAKE
  scenario: SC-A-HANDSHAKE-ACCEPT
  checkpoint: CK-A-HANDSHAKE
  outcome: 每个 valid&&ready 上升沿只接受一笔 A 请求
  status: planned
- id: M-A-ACCEPT-ADDR
  scenario: SC-A-HANDSHAKE-ACCEPT
  checkpoint: CK-A-HANDSHAKE
  outcome: A 请求的地址/身份切片在后续可观察响应或 tx 请求中与输入一致
  status: planned
- id: M-A-ACCEPT-TASK-MAP
  scenario: SC-A-HANDSHAKE-ACCEPT
  checkpoint: CK-A-HANDSHAKE
  outcome: 内部任务 opcode/param/size/alias/vaddr/needHint/cdpPfDepth/fromL2pft 逐字段映射
  status: gap
  reason: 内部 task 非顶层导出端口且 CHI 字段语义缺独立合同；需确认可观察探针或补充合同
- id: M-A-ACCEPT-NO-EXTRA
  scenario: SC-A-HANDSHAKE-ACCEPT
  checkpoint: CK-A-HANDSHAKE
  outcome: 已接受 A 请求不产生重复响应或额外 tx 请求
  status: planned
- id: M-A-BP-STABLE
  scenario: SC-A-HANDSHAKE-BACKPRESSURE
  checkpoint: CK-A-HANDSHAKE
  outcome: ready=0 期间 valid 与字段保持不变且未发生接受
  status: planned
- id: M-A-BP-RESUME
  scenario: SC-A-HANDSHAKE-BACKPRESSURE
  checkpoint: CK-A-HANDSHAKE
  outcome: ready 恢复后的首个握手接受原请求且仅一次
  status: planned
- id: M-PREFETCH-PRIORITY
  scenario: SC-PREFETCH-REQ-PRIORITY
  checkpoint: CK-PREFETCH-REQ
  outcome: A 有效时 prefetch_ready=0；A 无效时 prefetch_ready 跟随 task_ready
  status: planned
- id: M-PREFETCH-ACCEPT-ONCE
  scenario: SC-PREFETCH-REQ-PRIORITY
  checkpoint: CK-PREFETCH-REQ
  outcome: 预取请求仅在 A 无效时握手一次且字段稳定
  status: planned
- id: M-PREFETCH-TAGSET
  scenario: SC-PREFETCH-REQ-PRIORITY
  checkpoint: CK-PREFETCH-REQ
  outcome: 预取 tag[1:0] 拼入 set[9:8] 与训练输出高位补零
  status: gap
  reason: OP-02：预取 tag/set 折叠语义缺独立合同
- id: M-PREFETCH-SOURCE
  scenario: SC-PREFETCH-REQ-PFSRC
  checkpoint: CK-PREFETCH-REQ
  outcome: pfSource=8/9 对应 fromL2pft 及其合法枚举
  status: gap
  reason: 缺少预取接口合同确认 pfSource 合法域与 fromL2pft 下游可观察路径
- id: M-PREFETCH-FIELDS
  scenario: SC-PREFETCH-REQ-PFSRC
  checkpoint: CK-PREFETCH-REQ
  outcome: 预取任务 opcode/size/off/alias/needT/source/vaddr/cdpPfDepth 的完整映射
  status: gap
  reason: 字段映射来自 RTL 候选，缺独立合同；需与预取训练/响应合同一起确认
- id: M-C-HS-SINGLE-READY
  scenario: SC-C-HANDSHAKE-SINGLE
  checkpoint: CK-C-HANDSHAKE
  outcome: 单拍候选 opcode[1]=0 时 ready 并在握手沿接受一次
  status: planned
- id: M-C-HS-SINGLE-FORM
  scenario: SC-C-HANDSHAKE-SINGLE
  checkpoint: CK-C-HANDSHAKE
  outcome: 单拍事务在握手拍形成一次任务且不产生额外拍
  status: planned
- id: M-C-HS-MULTI-BEATS
  scenario: SC-C-HANDSHAKE-MULTI
  checkpoint: CK-C-HANDSHAKE
  outcome: 两拍事务产生两次握手且仅在末拍形成任务
  status: planned
- id: M-C-HS-MULTI-BP
  scenario: SC-C-HANDSHAKE-MULTI
  checkpoint: CK-C-HANDSHAKE
  outcome: 多拍中途 ready=0 时保持 valid/数据且恢复后不丢拍
  status: planned
- id: M-C-HS-MAX2
  scenario: SC-C-HANDSHAKE-MULTI
  checkpoint: CK-C-HANDSHAKE
  outcome: r_counter 为 1-bit，任何合法事务最多接收两拍
  status: planned
- id: M-C-HS-BEAT-FORMULA
  scenario: SC-C-HANDSHAKE-MULTI
  checkpoint: CK-C-HANDSHAKE
  outcome: r_beats1 对 opcode/size 组合的精确公式与 CHI 拍数编码
  status: gap
  reason: CHI 多拍拍数公式缺独立合同，当前仅作 RTL 候选
- id: M-C-HS-FULL-MULTI-STALL
  scenario: SC-C-HANDSHAKE-FULL
  checkpoint: CK-C-HANDSHAKE
  outcome: 4 条目满时多拍首拍 ready=0 且不覆盖已有条目
  status: planned
- id: M-C-HS-FULL-RECOVER
  scenario: SC-C-HANDSHAKE-FULL
  checkpoint: CK-C-HANDSHAKE
  outcome: 释放一个条目后多拍请求 ready 恢复并仅接受一次
  status: planned
- id: M-C-HS-FULL-SINGLE
  scenario: SC-C-HANDSHAKE-FULL
  checkpoint: CK-C-HANDSHAKE
  outcome: 缓冲满时单拍候选 ready=1 的合法性与溢出行为
  status: gap
  reason: 缓冲满时单拍接受语义缺独立合同，可能涉及任务队列溢出，需确认后定义判据
- id: M-C-DATA-ASSEMBLE
  scenario: SC-C-DATA-BUFFER
  checkpoint: CK-C-DATA
  outcome: 同一缓冲条目 beat0/beat1 按 {beat1,beat0} 组装并与后续数据一致
  status: planned
- id: M-C-DATA-CROSS
  scenario: SC-C-DATA-BUFFER
  checkpoint: CK-C-DATA
  outcome: 4 个缓冲条目之间数据不串扰
  status: planned
- id: M-C-DATA-REUSE
  scenario: SC-C-DATA-BUFFER
  checkpoint: CK-C-DATA
  outcome: 条目排空后复用时无旧拍残留
  status: planned
- id: M-C-DATA-SLOT-MAP
  scenario: SC-C-DATA-BUFFER
  checkpoint: CK-C-DATA
  outcome: 内部 bufIdx/beatValids/dataBuf_i_0/1 物理槽映射与字节序
  status: gap
  reason: OP-10 内部状态不可直接导出；需确认合法探针或独立数据路径合同
- id: M-C-DATA-RELEASE-VALID
  scenario: SC-C-DATA-RELEASE
  checkpoint: CK-C-DATA
  outcome: opcode=3'h5 仅在末拍产生一次 releaseBufWrite_valid
  status: planned
- id: M-C-DATA-RELEASE-CONCAT
  scenario: SC-C-DATA-RELEASE
  checkpoint: CK-C-DATA
  outcome: release 512-bit 数据为 {末拍数据, 首拍 probeAckDataBuf}
  status: planned
- id: M-C-DATA-RELEASE-NEG
  scenario: SC-C-DATA-RELEASE
  checkpoint: CK-C-DATA
  outcome: 非 3'h5 事务不产生 releaseBufWrite
  status: planned
- id: M-C-DATA-RELEASE-OPCODE
  scenario: SC-C-DATA-RELEASE
  checkpoint: CK-C-DATA
  outcome: opcode=3'h5 作为 release/probe ack 的独立协议语义
  status: gap
  reason: 缺少 CHI opcode 编码合同
- id: M-C-DATA-REFILL-MATCH
  scenario: SC-C-DATA-REFILL
  checkpoint: CK-C-DATA
  outcome: 匹配 blockRefill MSHR 的 opcode=4'h7 事务产生一次 refillBufWrite
  status: planned
- id: M-C-DATA-REFILL-DATA
  scenario: SC-C-DATA-REFILL
  checkpoint: CK-C-DATA
  outcome: refill 512-bit 数据按 {beat1,beat0} 拼接
  status: planned
- id: M-C-DATA-REFILL-NOMATCH
  scenario: SC-C-DATA-REFILL
  checkpoint: CK-C-DATA
  outcome: 无匹配 MSHR 的 opcode=4'h7 事务不产生 refillBufWrite
  status: planned
- id: M-C-DATA-REFILL-ID
  scenario: SC-C-DATA-REFILL
  checkpoint: CK-C-DATA
  outcome: refillBufWrite_bits_id 到 MSHR 的编码与归属
  status: gap
  reason: 内部 id 编码与匹配规则缺独立合同，需确认可观察后果
- id: M-C-CORRUPT-CLEAN
  scenario: SC-C-CORRUPT-MAP
  checkpoint: CK-C-CORRUPT
  outcome: corrupt=0 的事务不产生 corrupt/denied/poison
  status: planned
- id: M-C-CORRUPT-ONCE
  scenario: SC-C-CORRUPT-MAP
  checkpoint: CK-C-CORRUPT
  outcome: corrupt=1 事务每笔仅产生一次对应错误标记
  status: planned
- id: M-C-CORRUPT-5-7
  scenario: SC-C-CORRUPT-MAP
  checkpoint: CK-C-CORRUPT
  outcome: opcode 3'h5/3'h7 的 corrupt 到 task_corrupt/下游错误映射
  status: gap
  reason: 独立 CHI corrupt/opcode 映射合同缺失
- id: M-C-CORRUPT-4-6
  scenario: SC-C-CORRUPT-MAP
  checkpoint: CK-C-CORRUPT
  outcome: opcode 3'h4/3'h6 的 corrupt 到 task_denied/下游 denied 映射
  status: gap
  reason: 独立 CHI corrupt/opcode 映射合同缺失
- id: M-HIT-MISS-COLD
  scenario: SC-HIT-MISS-COLD-HIT
  checkpoint: CK-HIT-MISS
  outcome: 冷缺失地址产生对应 tx_req 与回填路径
  status: planned
- id: M-HIT-MISS-HIT-DATA
  scenario: SC-HIT-MISS-COLD-HIT
  checkpoint: CK-HIT-MISS
  outcome: 回填后同地址命中返回同一数据且不再发 tx_req
  status: planned
- id: M-HIT-MISS-DIFF
  scenario: SC-HIT-MISS-COLD-HIT
  checkpoint: CK-HIT-MISS
  outcome: 不同 tag/set 地址独立判定且不串数据
  status: planned
- id: M-HIT-MISS-META
  scenario: SC-HIT-MISS-COLD-HIT
  checkpoint: CK-HIT-MISS
  outcome: meta state/clients/alias/prefetch 等命中判定编码
  status: gap
  reason: 微架构目录状态编码缺独立合同
- id: M-HIT-MISS-TIMING
  scenario: SC-HIT-MISS-COLD-HIT
  checkpoint: CK-HIT-MISS
  outcome: 命中/缺失精确流水延迟与响应窗口
  status: gap
  reason: 缺独立时序合同，不能把固定实现延迟当 golden
- id: M-HIT-MISS-TX-BP
  scenario: SC-HIT-MISS-BACKPRESSURE
  checkpoint: CK-HIT-MISS
  outcome: tx_req 背压期间 valid/payload 稳定，恢复后仅发送一次
  status: planned
- id: M-HIT-MISS-D-BP
  scenario: SC-HIT-MISS-BACKPRESSURE
  checkpoint: CK-HIT-MISS
  outcome: D 背压期间响应保持，恢复后仅交付一次
  status: planned
- id: M-HIT-MISS-NO-LOSS
  scenario: SC-HIT-MISS-BACKPRESSURE
  checkpoint: CK-HIT-MISS
  outcome: 并发两笔请求在背压后均结清，无丢失或重复
  status: planned
- id: M-MSHR-MERGE-ONE-TX
  scenario: SC-MSHR-MERGE
  checkpoint: CK-MSHR
  outcome: 同地址可合并请求不重复产生 tx_req
  status: planned
- id: M-MSHR-MERGE-RESP
  scenario: SC-MSHR-MERGE
  checkpoint: CK-MSHR
  outcome: 合并后每个请求各得一次响应且身份/数据不丢
  status: planned
- id: M-MSHR-NOMERGE
  scenario: SC-MSHR-MERGE
  checkpoint: CK-MSHR
  outcome: 不同 set/tag 或非 4'h6/4'h7 请求不合并并各自产生 tx_req
  status: planned
- id: M-MSHR-MERGE-COND
  scenario: SC-MSHR-MERGE
  checkpoint: CK-MSHR
  outcome: mergeA 的 isPrefetch/param/w_grantlast 等精确条件
  status: gap
  reason: 缺独立 MSHR 合并微架构合同
- id: M-MSHR-CAP16-FILL
  scenario: SC-MSHR-CAP16
  checkpoint: CK-MSHR
  outcome: 16 个不同缺失各占一个 MSHR 并产生 16 个 tx_req
  status: planned
- id: M-MSHR-CAP16-STALL
  scenario: SC-MSHR-CAP16
  checkpoint: CK-MSHR
  outcome: 第 17 个不同缺失在 MSHR 满时不产生额外 tx_req 且不覆盖在途
  status: planned
- id: M-MSHR-CAP16-RECOVER
  scenario: SC-MSHR-CAP16
  checkpoint: CK-MSHR
  outcome: 释放一个 MSHR 后第 17 个请求被接受并完成
  status: planned
- id: M-MSHR-ALLOC-POLICY
  scenario: SC-MSHR-CAP16
  checkpoint: CK-MSHR
  outcome: 空闲 MSHR 选择/分配顺序与内部状态
  status: gap
  reason: OP-10 内部状态不可观察且缺分配策略合同
- id: M-MSHR-RETRY-REISSUE
  scenario: SC-MSHR-RETRY-BACKOFF
  checkpoint: CK-MSHR
  outcome: 合法重试触发与 tx_req 重发
  status: gap
  reason: 缺合法重试响应编码和独立协议合同
- id: M-MSHR-BACKOFF-CAP
  scenario: SC-MSHR-RETRY-BACKOFF
  checkpoint: CK-MSHR
  outcome: retryTimes 2-bit 与 backoffTimer 上限 5'h14 的行为
  status: gap
  reason: 重试/退避上限来自 RTL 候选，缺独立微架构合同
- id: M-MSHR-RETRY-NO-DUP
  scenario: SC-MSHR-RETRY-BACKOFF
  checkpoint: CK-MSHR
  outcome: 重试期间不产生未授权额外响应且不丢失原请求
  status: planned
- id: M-REPLACE-FILL8
  scenario: SC-REPLACE-CAP8
  checkpoint: CK-REPLACE
  outcome: 同一 set 前 8 个不同 tag 不触发替换
  status: planned
- id: M-REPLACE-EVICT-ONCE
  scenario: SC-REPLACE-CAP8
  checkpoint: CK-REPLACE
  outcome: 第 9 个缺失仅触发一次替换/写回动作
  status: planned
- id: M-REPLACE-INSTALL
  scenario: SC-REPLACE-CAP8
  checkpoint: CK-REPLACE
  outcome: 新 tag 安装后可访问且未替换 way 保持
  status: planned
- id: M-REPLACE-VICTIM
  scenario: SC-REPLACE-CAP8
  checkpoint: CK-REPLACE
  outcome: replacer/origin 选择具体 victim 的算法
  status: gap
  reason: 缺独立替换算法/origin 合同
- id: M-REPLACE-DIRTY
  scenario: SC-REPLACE-CAP8
  checkpoint: CK-REPLACE
  outcome: dirty 行写回/清理条件与数据完整性
  status: gap
  reason: dirty 状态创建/编码与写回合同缺失
- id: M-ERROR-VALID-PULSE
  scenario: SC-ERROR-CLEAN-AND-ADDR
  checkpoint: CK-ERROR
  outcome: 每个到达 s5 的合法任务产生一次 error_valid
  status: planned
- id: M-ERROR-CLEAN-BITS
  scenario: SC-ERROR-CLEAN-AND-ADDR
  checkpoint: CK-ERROR
  outcome: 无错误任务的 error_bits_valid=0
  status: planned
- id: M-ERROR-ADDRESS
  scenario: SC-ERROR-CLEAN-AND-ADDR
  checkpoint: CK-ERROR
  outcome: error_bits_address 与任务 tag/set/off 一致
  status: planned
- id: M-ERROR-TRIGGER
  scenario: SC-ERROR-INJECT
  checkpoint: CK-ERROR
  outcome: tagErr/dataErr/ECC/poison 触发 error_bits_valid 的条件与合法注入路径
  status: gap
  reason: 缺合法错误注入端口/合同
- id: M-ERROR-INJECT-ADDR
  scenario: SC-ERROR-INJECT
  checkpoint: CK-ERROR
  outcome: 错误触发时 error_bits_address 归属与优先级
  status: gap
  reason: 缺独立错误触发合同
- id: M-ERROR-UNRESET-BITS
  scenario: SC-ERROR-CLEAN-AND-ADDR
  checkpoint: CK-ERROR
  outcome: error_bits_* 无复位导致复位后首拍值不确定
  status: gap
  reason: OP-09：无复位位在复位后未初始化；需独立复位/采样合同
- id: M-HINT-SOURCEID
  scenario: SC-HINT-SOURCE
  checkpoint: CK-HINT
  outcome: 合法 source 的 sourceId=source-0x40
  status: planned
- id: M-HINT-ISDCACHE
  scenario: SC-HINT-SOURCE
  checkpoint: CK-HINT
  outcome: isDcache 在 source=0x63 与 0x64 两侧按公式区分
  status: planned
- id: M-HINT-HASDATA
  scenario: SC-HINT-SOURCE
  checkpoint: CK-HINT
  outcome: GrantData/AccessAckData 的 hasData 与事件一致
  status: planned
- id: M-HINT-BACKPRESSURE
  scenario: SC-HINT-SOURCE
  checkpoint: CK-HINT
  outcome: l1Hint ready=0 时 valid/payload 保持且仅交付一次
  status: planned
- id: M-HINT-TRIGGER
  scenario: SC-HINT-SOURCE
  checkpoint: CK-HINT
  outcome: 提示触发事件集合与 isKeyword 来源
  status: gap
  reason: 缺独立 L1 hint 触发合同
- id: M-HINT-SOURCE-LOW
  scenario: SC-HINT-SOURCE
  checkpoint: CK-HINT
  outcome: source<0x40 的合法性与减 0x40 回绕
  status: gap
  reason: OP-07：source 编码合法域未证明
- id: M-HINT-BP-COUNT
  scenario: SC-HINT-BACKPRESSURE
  checkpoint: CK-HINT
  outcome: 多个提示事件恢复后各交付一次，无丢失/重复
  status: planned
- id: M-HINT-BP-ORDER
  scenario: SC-HINT-BACKPRESSURE
  checkpoint: CK-HINT
  outcome: 提示交付顺序与队列/仲裁优先级
  status: gap
  reason: 提示队列/仲裁顺序缺独立合同
- id: M-PREFETCH-TRAIN-VALID
  scenario: SC-PREFETCH-TRAIN-OTHER
  checkpoint: CK-PREFETCH-RESP
  outcome: 合格 acquire/get+needHint 请求产生一次 prefetch_train_valid
  status: planned
- id: M-PREFETCH-TRAIN-FIELDS
  scenario: SC-PREFETCH-TRAIN-OTHER
  checkpoint: CK-PREFETCH-RESP
  outcome: 训练 tag/set/source/vaddr 等字段来自输入历史且 tag 高位补零
  status: planned
- id: M-PREFETCH-TRAIN-NEG
  scenario: SC-PREFETCH-TRAIN-OTHER
  checkpoint: CK-PREFETCH-RESP
  outcome: needHint=0 或非 acquire/get 且非 mergeA 不产生训练
  status: planned
- id: M-PREFETCH-TRAIN-COND
  scenario: SC-PREFETCH-TRAIN-OTHER
  checkpoint: CK-PREFETCH-RESP
  outcome: 训练触发条件（hit/prefetch/evict）的独立合同
  status: gap
  reason: 缺微架构训练合同
- id: M-PREFETCH-TRAIN-EVICT
  scenario: SC-PREFETCH-TRAIN-OTHER
  checkpoint: CK-PREFETCH-RESP
  outcome: evict_tag/evict_set/cdp_filter_train_evict 与替换历史
  status: gap
  reason: 缺替换与预取训练合同
- id: M-PREFETCH-RESP-ENQ
  scenario: SC-PREFETCH-RESP-QUEUE
  checkpoint: CK-PREFETCH-RESP
  outcome: D 任务 opcode=4'h2 且 fromL2pft=1 进入 prefetch_resp 的条件
  status: gap
  reason: 缺 CHI opcode 与预取响应合同
- id: M-PREFETCH-RESP-BP
  scenario: SC-PREFETCH-RESP-QUEUE
  checkpoint: CK-PREFETCH-RESP
  outcome: prefetch_resp_ready=0 时队列保持/反压，恢复后逐笔交付
  status: planned
- id: M-PREFETCH-RESP-COUNT
  scenario: SC-PREFETCH-RESP-QUEUE
  checkpoint: CK-PREFETCH-RESP
  outcome: 每个合格任务仅产生一次 prefetch_resp，无丢失/重复
  status: planned
- id: M-PREFETCH-RESP-NEG
  scenario: SC-PREFETCH-RESP-QUEUE
  checkpoint: CK-PREFETCH-RESP
  outcome: 非 fromL2pft 或非 4'h2 的 D 任务不产生 prefetch_resp
  status: planned
- id: M-CDP-HIT
  scenario: SC-CDP-HIT-REFILL
  checkpoint: CK-CDP
  outcome: 命中触发条件（opcode 4'h5 + prefetchSrc 1/2/3/9）
  status: gap
  reason: 缺预取 metadata 与 CDP 触发合同
- id: M-CDP-REFILL
  scenario: SC-CDP-HIT-REFILL
  checkpoint: CK-CDP
  outcome: 回填路径的合格事件产生一次 isHit=0 的 CDP 触发
  status: planned
- id: M-CDP-DATA
  scenario: SC-CDP-HIT-REFILL
  checkpoint: CK-CDP
  outcome: 命中数据/回填数据与对应历史一致
  status: planned
- id: M-CDP-META
  scenario: SC-CDP-HIT-REFILL
  checkpoint: CK-CDP
  outcome: pfDepth/pfSource 来源与 metadata 编码
  status: gap
  reason: 缺预取 metadata 合同
- id: M-CDP-NEG
  scenario: SC-CDP-HIT-REFILL
  checkpoint: CK-CDP
  outcome: 不满足条件的请求不产生 CDP 触发
  status: planned
- id: M-B-ADDR
  scenario: SC-B-RESP-ADDR-DATA
  checkpoint: CK-B-RESP
  outcome: B address 由 tag/set 拼接并与输入历史一致
  status: planned
- id: M-B-DATA
  scenario: SC-B-RESP-ADDR-DATA
  checkpoint: CK-B-RESP
  outcome: B data 仅承载 alias 与常量并按输入 alias 比较
  status: planned
- id: M-B-BP
  scenario: SC-B-RESP-ADDR-DATA
  checkpoint: CK-B-RESP
  outcome: B ready=0 时 valid/payload 稳定，恢复后一次握手
  status: planned
- id: M-B-COUNT
  scenario: SC-B-RESP-ADDR-DATA
  checkpoint: CK-B-RESP
  outcome: 每个待响应任务仅一次 B 响应
  status: planned
- id: M-B-ENCODING
  scenario: SC-B-RESP-ADDR-DATA
  checkpoint: CK-B-RESP
  outcome: B opcode/param 编码与合法域
  status: gap
  reason: OP-08/CHI 合同缺失
- id: M-B-CONFLICT
  scenario: SC-B-RESP-ADDR-DATA
  checkpoint: CK-B-RESP
  outcome: 依据 MSHR grantStatus 的冲突避免规则
  status: gap
  reason: 缺 MSHR/B 通道冲突合同
- id: M-D-HANDSHAKE
  scenario: SC-D-RESP-BASIC
  checkpoint: CK-D-RESP
  outcome: D valid/ready 握手一次且背压时 payload 稳定
  status: planned
- id: M-D-SOURCE
  scenario: SC-D-RESP-BASIC
  checkpoint: CK-D-RESP
  outcome: D source 与输入请求 source 对应
  status: planned
- id: M-D-DATA
  scenario: SC-D-RESP-BASIC
  checkpoint: CK-D-RESP
  outcome: 数据响应内容/拍数来自输入或回填历史
  status: planned
- id: M-D-ERROR
  scenario: SC-D-RESP-BASIC
  checkpoint: CK-D-RESP
  outcome: clean 请求的 D corrupt/denied 与输入错误标记一致
  status: planned
- id: M-D-COUNT
  scenario: SC-D-RESP-BASIC
  checkpoint: CK-D-RESP
  outcome: 每笔任务仅一次 D 响应，无重复/丢失
  status: planned
- id: M-D-SINK
  scenario: SC-D-RESP-BASIC
  checkpoint: CK-D-RESP
  outcome: D sink 分配/编码与 E 释放规则
  status: gap
  reason: sink/E 协议缺独立合同
- id: M-D-OPCODE
  scenario: SC-D-RESP-BASIC
  checkpoint: CK-D-RESP
  outcome: D opcode/param 响应类型编码
  status: gap
  reason: 缺 CHI 响应编码合同
- id: M-E-NO-SPURIOUS
  scenario: SC-E-ACK-NO-SPURIOUS
  checkpoint: CK-E-ACK
  outcome: E 脉冲本身不产生额外 D 响应或破坏无关在途数据
  status: planned
- id: M-E-RELEASE
  scenario: SC-E-ACK-NO-SPURIOUS
  checkpoint: CK-E-ACK
  outcome: E sink 释放/credit 回收语义
  status: gap
  reason: FC-E-ACK 为 open，缺 E 通道合同
- id: M-E-REUSE
  scenario: SC-E-ACK-NO-SPURIOUS
  checkpoint: CK-E-ACK
  outcome: sink 复用条件与编码
  status: gap
  reason: 缺 sink 编码与释放合同
- id: M-E-NOMATCH
  scenario: SC-E-ACK-NO-SPURIOUS
  checkpoint: CK-E-ACK
  outcome: 非匹配 sink 的行为与合法性
  status: gap
  reason: 缺 sink 合法域与 E 完成合同
- id: M-TXREQ-HANDSHAKE
  scenario: SC-TX-REQ-MISS-BACKPRESSURE
  checkpoint: CK-TX-REQ
  outcome: 每个请求产生一次 tx_req 握手
  status: planned
- id: M-TXREQ-ADDR
  scenario: SC-TX-REQ-MISS-BACKPRESSURE
  checkpoint: CK-TX-REQ
  outcome: tx_req addr/txnID 与请求身份一致
  status: planned
- id: M-TXREQ-BP
  scenario: SC-TX-REQ-MISS-BACKPRESSURE
  checkpoint: CK-TX-REQ
  outcome: tx_req ready=0 时 valid/payload 稳定
  status: planned
- id: M-TXREQ-COUNT
  scenario: SC-TX-REQ-MISS-BACKPRESSURE
  checkpoint: CK-TX-REQ
  outcome: 无重复或丢失 tx_req
  status: planned
- id: M-TXREQ-ENCODING
  scenario: SC-TX-REQ-MISS-BACKPRESSURE
  checkpoint: CK-TX-REQ
  outcome: opcode/pCrdType/memAttr/order 等 CHI 编码
  status: gap
  reason: 缺 CHI 请求编码合同
- id: M-TXRSP-HANDSHAKE
  scenario: SC-TX-RSP-HANDSHAKE
  checkpoint: CK-TX-RSP
  outcome: 每个响应事件产生一次 tx_rsp 握手
  status: planned
- id: M-TXRSP-ID
  scenario: SC-TX-RSP-HANDSHAKE
  checkpoint: CK-TX-RSP
  outcome: tgtID/txnID 与请求/响应历史对应
  status: planned
- id: M-TXRSP-BP
  scenario: SC-TX-RSP-HANDSHAKE
  checkpoint: CK-TX-RSP
  outcome: tx_rsp ready=0 时 payload 稳定
  status: planned
- id: M-TXRSP-COUNT
  scenario: SC-TX-RSP-HANDSHAKE
  checkpoint: CK-TX-RSP
  outcome: 无重复或丢失 tx_rsp
  status: planned
- id: M-TXRSP-ENCODING
  scenario: SC-TX-RSP-HANDSHAKE
  checkpoint: CK-TX-RSP
  outcome: opcode/respErr/resp/fwdState/cBusy 等 CHI 语义
  status: gap
  reason: 缺 CHI 响应编码合同
- id: M-TXDAT-HANDSHAKE
  scenario: SC-TX-DAT-MULTIBEAT
  checkpoint: CK-TX-DAT
  outcome: 每拍数据产生一次 tx_dat 握手
  status: planned
- id: M-TXDAT-DATA
  scenario: SC-TX-DAT-MULTIBEAT
  checkpoint: CK-TX-DAT
  outcome: tx_dat data/be 与输入/回填历史一致
  status: planned
- id: M-TXDAT-BP
  scenario: SC-TX-DAT-MULTIBEAT
  checkpoint: CK-TX-DAT
  outcome: tx_dat ready=0 时 payload 稳定，恢复后继续
  status: planned
- id: M-TXDAT-COUNT
  scenario: SC-TX-DAT-MULTIBEAT
  checkpoint: CK-TX-DAT
  outcome: tx_dat 拍数/顺序无丢失或重复
  status: planned
- id: M-TXDAT-ENCODING
  scenario: SC-TX-DAT-MULTIBEAT
  checkpoint: CK-TX-DAT
  outcome: opcode/dataSource/dataID/ccID 等 CHI 编码
  status: gap
  reason: 缺 CHI 数据通道编码合同
- id: M-TXDAT-CHECK
  scenario: SC-TX-DAT-MULTIBEAT
  checkpoint: CK-TX-DAT
  outcome: dataCheck 生成算法与 poison 规则
  status: gap
  reason: 缺数据校验/poison 独立合同
- id: M-RXRSP-MATCH
  scenario: SC-RX-RSP-MATCH
  checkpoint: CK-RX-RSP
  outcome: 低 8 位匹配的 rx_rsp 推进对应 MSHR
  status: planned
- id: M-RXRSP-OPCODE
  scenario: SC-RX-RSP-MATCH
  checkpoint: CK-RX-RSP
  outcome: chiOpcode 零扩展与 srcID/dbID/resp/pCrdType/respErr/traceTag 透传
  status: planned
- id: M-RXRSP-NO-READY
  scenario: SC-RX-RSP-MATCH
  checkpoint: CK-RX-RSP
  outcome: 无 ready 时 rx_rsp valid 在时钟沿采样一次
  status: planned
- id: M-RXRSP-NOMATCH
  scenario: SC-RX-RSP-MATCH
  checkpoint: CK-RX-RSP
  outcome: 无匹配 txnID 的响应行为
  status: gap
  reason: 缺 CHI/MSHR 不匹配响应合同
- id: M-RXRSP-HIGH4
  scenario: SC-RX-RSP-MATCH
  checkpoint: CK-RX-RSP
  outcome: txnID 高 4 位语义与是否参与匹配
  status: gap
  reason: OP-03：仅低 8 位匹配，高 4 位语义未证明
- id: M-RXDAT-FIRST-LAST
  scenario: SC-RX-DAT-MULTIBEAT
  checkpoint: CK-RX-DAT
  outcome: dataID 0/2 产生首/末 io_in_valid 与 beatMask
  status: planned
- id: M-RXDAT-MIDDLE
  scenario: SC-RX-DAT-MULTIBEAT
  checkpoint: CK-RX-DAT
  outcome: dataID 1 仅写 refillBuf，不产生首末事件
  status: planned
- id: M-RXDAT-DATA
  scenario: SC-RX-DAT-MULTIBEAT
  checkpoint: CK-RX-DAT
  outcome: 回填/D 数据与输入拍历史一致且不丢拍/重复
  status: planned
- id: M-RXDAT-DUP
  scenario: SC-RX-DAT-MULTIBEAT
  checkpoint: CK-RX-DAT
  outcome: 256→512 数据复制语义
  status: gap
  reason: OP-04：复制是否为设计意图未确认
- id: M-RXDAT-ID3
  scenario: SC-RX-DAT-MULTIBEAT
  checkpoint: CK-RX-DAT
  outcome: dataID 3 被忽略的合法性/语义
  status: gap
  reason: OP-05：dataID 编码未独立确认
- id: M-RXDAT-RESPERR
  scenario: SC-RX-DAT-ERROR
  checkpoint: CK-RX-DAT
  outcome: respErr=2/3 传播为 corrupt
  status: planned
- id: M-RXDAT-POISON
  scenario: SC-RX-DAT-ERROR
  checkpoint: CK-RX-DAT
  outcome: poison 非零传播为 corrupt/poison
  status: planned
- id: M-RXDAT-CLEAN
  scenario: SC-RX-DAT-ERROR
  checkpoint: CK-RX-DAT
  outcome: 合法 dataCheck/respErr/poison=0 不报 corrupt
  status: planned
- id: M-RXDAT-ERR-ONCE
  scenario: SC-RX-DAT-ERROR
  checkpoint: CK-RX-DAT
  outcome: 错误标记随对应数据响应一次传播，无额外副作用
  status: planned
- id: M-RXDAT-PARITY
  scenario: SC-RX-DAT-ERROR
  checkpoint: CK-RX-DAT
  outcome: dataCheck 奇偶校验算法与位序
  status: gap
  reason: 缺独立数据校验合同
- id: M-RXSNP-HANDSHAKE
  scenario: SC-RX-SNP-HANDSHAKE
  checkpoint: CK-RX-SNP
  outcome: valid&&ready 握手接收 snoop，ready=0 时不丢
  status: planned
- id: M-RXSNP-BACKPRESSURE
  scenario: SC-RX-SNP-HANDSHAKE
  checkpoint: CK-RX-SNP
  outcome: 队列满时反压，恢复后继续接收
  status: planned
- id: M-RXSNP-MATCH
  scenario: SC-RX-SNP-HANDSHAKE
  checkpoint: CK-RX-SNP
  outcome: snoop 与 MSHR/目录匹配条件
  status: gap
  reason: 缺 snoop 匹配微架构合同
- id: M-RXSNP-RESPONSE
  scenario: SC-RX-SNP-HANDSHAKE
  checkpoint: CK-RX-SNP
  outcome: snoop 响应/释放类型与数据
  status: gap
  reason: 缺 snoop 协议响应合同
- id: M-RXSNP-NOMATCH
  scenario: SC-RX-SNP-HANDSHAKE
  checkpoint: CK-RX-SNP
  outcome: 无匹配 snoop 的行为
  status: gap
  reason: 缺 snoop 合法域与不匹配响应合同
- id: M-PCRD-QUERY
  scenario: SC-PCRD-QUERY-GRANT
  checkpoint: CK-PCRD
  outcome: 需要 credit 时对应端口 query_valid 与 pCrdType/srcID 出现
  status: planned
- id: M-PCRD-GRANT
  scenario: SC-PCRD-QUERY-GRANT
  checkpoint: CK-PCRD
  outcome: grant 前 tx_req 不发出，grant 后发出一次
  status: planned
- id: M-PCRD-PORT
  scenario: SC-PCRD-QUERY-GRANT
  checkpoint: CK-PCRD
  outcome: 16 端口查询归属正确，无无关端口查询
  status: planned
- id: M-PCRD-TIMING
  scenario: SC-PCRD-QUERY-GRANT
  checkpoint: CK-PCRD
  outcome: 查询/授予时序与 credit 节奏
  status: gap
  reason: 缺 credit 时序合同
- id: M-PCRD-ENCODING
  scenario: SC-PCRD-QUERY-GRANT
  checkpoint: CK-PCRD
  outcome: pCrdType/srcID 枚举与合法域
  status: gap
  reason: 缺 credit 编码合同
- id: M-REFILL-TRIGGER
  scenario: SC-STAT-REFILL-TRIGGER
  checkpoint: CK-STAT-REFILL
  outcome: grantfirst + first/last rx_dat 产生一次 dataRefill
  status: planned
- id: M-REFILL-NO-MIDDLE
  scenario: SC-STAT-REFILL-TRIGGER
  checkpoint: CK-STAT-REFILL
  outcome: dataID=1 或非 grantfirst 不触发 dataRefill
  status: planned
- id: M-REFILL-LATENCY
  scenario: SC-STAT-REFILL-TRIGGER
  checkpoint: CK-STAT-REFILL
  outcome: dataRefill latency[15:0] 与可计算周期差的低 16 位一致
  status: planned
- id: M-REFILL-ONCE
  scenario: SC-STAT-REFILL-TRIGGER
  checkpoint: CK-STAT-REFILL
  outcome: 每笔回填仅一次 dataRefill，完成后无额外脉冲
  status: planned
- id: M-REFILL-HIGH48
  scenario: SC-STAT-REFILL-TRIGGER
  checkpoint: CK-STAT-REFILL
  outcome: timer 高 48 位与真实延迟回绕
  status: gap
  reason: OP-01：仅低 16 位导出
- id: M-MISS-SRC2-3
  scenario: SC-STAT-MISS-SOURCE
  checkpoint: CK-STAT-MISS
  outcome: reqSource=2/3 的有效 MSHR 使 l2Miss=1
  status: planned
- id: M-MISS-OTHER
  scenario: SC-STAT-MISS-SOURCE
  checkpoint: CK-STAT-MISS
  outcome: 其他 reqSource 不置位 l2Miss
  status: planned
- id: M-MISS-CLEAR
  scenario: SC-STAT-MISS-SOURCE
  checkpoint: CK-STAT-MISS
  outcome: MSHR 释放后 l2Miss 清零
  status: planned
- id: M-MISS-OR
  scenario: SC-STAT-MISS-SOURCE
  checkpoint: CK-STAT-MISS
  outcome: 多个 MSHR 的 l2Miss 按 OR 组合
  status: planned
- id: M-MISS-ENUM
  scenario: SC-STAT-MISS-SOURCE
  checkpoint: CK-STAT-MISS
  outcome: reqSource/channel 枚举与 l2Miss 事件定义
  status: gap
  reason: 缺独立微架构事件合同
- id: M-PERF-RANGE-CLOCK
  scenario: SC-STAT-PERF-OBSERVE
  checkpoint: CK-STAT-PERF
  outcome: perf 输出为 6-bit 且仅在时钟边沿变化
  status: planned
- id: M-PERF-EVENT-MAP
  scenario: SC-STAT-PERF-OBSERVE
  checkpoint: CK-STAT-PERF
  outcome: 16 个 perf 计数器的事件定义
  status: gap
  reason: FC-STAT-PERF 为 open，缺事件定义合同
- id: M-PERF-LATENCY
  scenario: SC-STAT-PERF-OBSERVE
  checkpoint: CK-STAT-PERF
  outcome: 两级寄存器延迟与采样周期
  status: gap
  reason: 事件定义未确认，延迟/采样口径缺独立合同
- id: M-PERF-WRAP
  scenario: SC-STAT-PERF-OBSERVE
  checkpoint: CK-STAT-PERF
  outcome: 6-bit 回绕语义
  status: gap
  reason: 缺性能计数器回绕合同
- id: M-PERF-NO-RESET
  scenario: SC-STAT-PERF-OBSERVE
  checkpoint: CK-STAT-PERF
  outcome: perf 无复位位的复位后初值
  status: gap
  reason: OP-09：无复位位未初始化
- id: M-BORE-CTRL-NO-SPURIOUS
  scenario: SC-BORE-CTRL-PASSTHROUGH
  checkpoint: CK-BORE-CTRL
  outcome: SRAM 宏控制输入本身不产生额外顶层 cache 事务
  status: planned
- id: M-BORE-CTRL-MAP
  scenario: SC-BORE-CTRL-PASSTHROUGH
  checkpoint: CK-BORE-CTRL
  outcome: 18×7 控制到 SRAM bank 的语义与合法值
  status: gap
  reason: FC-BORE-CTRL 为 open，缺 SRAM 宏合同
- id: M-BORE-CTRL-OBS
  scenario: SC-BORE-CTRL-PASSTHROUGH
  checkpoint: CK-BORE-CTRL
  outcome: 顶层不可直接观察内部控制效果
  status: gap
  reason: OP-10：SRAM bank 内部控制不可直接观察
- id: M-MBIST-REQ-REG
  scenario: SC-MBIST-DIR-DATA
  checkpoint: CK-BORE-MBIST
  outcome: 请求/控制经一拍寄存，ack=reqReg&(ack0|ack1)
  status: planned
- id: M-MBIST-DIR-ACK
  scenario: SC-MBIST-DIR-DATA
  checkpoint: CK-BORE-MBIST
  outcome: Directory array 0x35..0x3E 的请求可产生 ack/outdata
  status: planned
- id: M-MBIST-DATA-OUT
  scenario: SC-MBIST-DIR-DATA
  checkpoint: CK-BORE-MBIST
  outcome: DataStorage array 0x3F..0x46 的 outdata 高 11 位为 0，低 137 位来自子管线
  status: planned
- id: M-MBIST-OUT-RANGE
  scenario: SC-MBIST-DIR-DATA
  checkpoint: CK-BORE-MBIST
  outcome: array 范围外且 all=0 不激活，不产生 ack/outdata 更新
  status: planned
- id: M-MBIST-ALL
  scenario: SC-MBIST-DIR-DATA
  checkpoint: CK-BORE-MBIST
  outcome: mbist_all 广播语义与 outdata 选择
  status: gap
  reason: FC-BORE-MBIST 的 all/仲裁语义未确认
- id: M-MBIST-SPREAD
  scenario: SC-MBIST-DIR-DATA
  checkpoint: CK-BORE-MBIST
  outcome: 两条子管线内部分发/ack 时序与正常访问互斥
  status: gap
  reason: 内部子管线信号不可直接观察且互斥规则缺独立合同
- id: M-RESET-OUTPUTS
  scenario: SC-RESET-IDLE-RELEASE
  checkpoint: CK-RESET
  outcome: 复位后带复位寄存器输出初值/valid=0
  status: planned
- id: M-RESET-SRAM-PERSIST
  scenario: SC-RESET-IDLE-RELEASE
  checkpoint: CK-RESET
  outcome: 复位扫描清零目录 meta，预填逻辑行不再命中并产生重新取数；原始 SRAM 字内容保留不可由正常端口直接观察
  status: planned
- id: M-RESET-IDLE-ACCEPT
  scenario: SC-RESET-IDLE-RELEASE
  checkpoint: CK-RESET
  outcome: 复位释放后合法新请求可被接受
  status: planned
- id: M-RESET-NO-RESET-BITS
  scenario: SC-RESET-IDLE-RELEASE
  checkpoint: CK-RESET
  outcome: error_bits/perf 寄存器无复位，初值不确定
  status: gap
  reason: OP-09：无复位位未初始化
- id: M-RESET-TIMING
  scenario: SC-RESET-IDLE-RELEASE
  checkpoint: CK-RESET
  outcome: 复位脉冲宽度、同步释放与首采样时机
  status: gap
  reason: 缺复位时序合同
- id: M-RESET-CANCEL-MISATTRIB
  scenario: SC-RESET-CANCEL-INFLIGHT
  checkpoint: CK-RESET-CANCEL
  outcome: 复位后旧事务响应不得被归属给新事务身份
  status: planned
- id: M-RESET-CANCEL-OLD
  scenario: SC-RESET-CANCEL-INFLIGHT
  checkpoint: CK-RESET-CANCEL
  outcome: 在途 MSHR/请求在复位时的取消/丢弃/重放
  status: gap
  reason: FC-RESET-CANCEL 为 open，缺复位/取消合同
- id: M-RESET-CANCEL-STALE
  scenario: SC-RESET-CANCEL-INFLIGHT
  checkpoint: CK-RESET-CANCEL
  outcome: 复位后旧响应清理与归属边界
  status: gap
  reason: 缺独立取消/重放合同
- id: M-RESET-CANCEL-NEW
  scenario: SC-RESET-CANCEL-INFLIGHT
  checkpoint: CK-RESET-CANCEL
  outcome: 复位后新事务完成语义
  status: gap
  reason: 缺复位后首采样与新事务合同
- id: M-LEGAL-A
  scenario: SC-LEGAL-DOMAIN-BOUNDARY
  checkpoint: CK-LEGAL-DOMAIN
  outcome: A 通道 opcode/param/size/address/source 合法域
  status: gap
  reason: FC-LEGAL-DOMAIN 为 open，缺 CHI/微架构合同
- id: M-LEGAL-C
  scenario: SC-LEGAL-DOMAIN-BOUNDARY
  checkpoint: CK-LEGAL-DOMAIN
  outcome: C 通道 opcode/param/size/多拍数据合法域
  status: gap
  reason: 缺 CHI C 通道合同
- id: M-LEGAL-BDE
  scenario: SC-LEGAL-DOMAIN-BOUNDARY
  checkpoint: CK-LEGAL-DOMAIN
  outcome: B/D/E 响应与 sink 合法域
  status: gap
  reason: 缺 CHI B/D/E 与 sink 合同
- id: M-LEGAL-TXRX
  scenario: SC-LEGAL-DOMAIN-BOUNDARY
  checkpoint: CK-LEGAL-DOMAIN
  outcome: tx/rx 通道编码、ID 配对与无 ready 前提
  status: gap
  reason: 缺 NoC/CHI 接口合同
- id: M-LEGAL-PREFETCH
  scenario: SC-LEGAL-DOMAIN-BOUNDARY
  checkpoint: CK-LEGAL-DOMAIN
  outcome: prefetch tag/set/pfSource/needT 合法域
  status: gap
  reason: 缺预取接口合同
- id: M-LEGAL-CRED-MBIST
  scenario: SC-LEGAL-DOMAIN-BOUNDARY
  checkpoint: CK-LEGAL-DOMAIN
  outcome: credit 查询/授予节奏与 MBIST/bore 合法域/互斥
  status: gap
  reason: 缺 credit 与 SRAM/MBIST 合同
scenarios:
- id: SC-A-HANDSHAKE-ACCEPT
  requirement: FC-A-HANDSHAKE
  stimulus: 复位释放后，合法 A 生产者连续在 io_in_a_valid 置 1，携带可区分的 opcode/param/size/address/source/user_reqSource/user_alias/user_vaddr/user_needHint/corrupt
    字段；在 io_in_a_ready 为 0 时保持 valid 和全部字段不变，直到某个 clock 上升沿出现 valid&&ready；随后以另一组不同地址与 source 重复一笔，且此期间不驱动 io_prefetch_req_valid。
  expected: 每个 valid&&ready 的上升沿只接受一笔 A 请求；接受字段按输入快照形成内部任务：set=address[17:8]、tag=address[47:18]、off=address[5:0]、alias=user_alias、vaddr=user_vaddr、opcode/param/size/sourceId
    直传、corrupt=valid&corrupt、needHint=valid&needHint、reqSource=user_reqSource、cdpPfDepth=0、fromL2pft=0。错误实现可能接受未握手请求、漏字段或把两笔请求合并/重复。
  oracle: 输入握手快照、地址切片公式和 valid/ready 保持不变量；字段映射来自 staged RTL 的候选刻画（inferred），不读取 DUT 内部状态作为答案。
  completion: 观察两笔真实 A 握手；按输入历史核对接受次数、地址/身份切片及后续 D/B/tx 可观察后果；在有限观察窗口内确认没有同一请求的额外响应或额外 tx 请求。
  status: active
- id: SC-A-HANDSHAKE-BACKPRESSURE
  requirement: FC-A-HANDSHAKE
  stimulus: 用合法 A 请求填充内部请求路径，直到 io_in_a_ready 在 io_in_a_valid=1 时为 0；保持新请求的 valid 和全部字段多拍不变；通过完成或排空早先合法请求使 ready 恢复为 1，并在首个恢复的握手沿之后撤销
    valid。
  expected: ready=0 期间不发生新请求接受且呈现字段保持不变；ready 恢复后的首个握手沿恰好接受一笔原请求，不重复、不丢失、不改写字段。错误实现可能在 ready=0 时接受或改变已呈现请求。
  oracle: valid/ready 握手保持不变量和输入历史；ready 的产生机制仅作候选时序参考。
  completion: 至少观察一个 valid=1&&ready=0 的周期和后续 valid&&ready 的握手；核对已接受请求数等于握手数，并排空所有在途请求确认无重复响应。
  status: active
- id: SC-PREFETCH-REQ-PRIORITY
  requirement: FC-PREFETCH-REQ
  stimulus: 复位释放后同时置 io_in_a_valid=1 和 io_prefetch_req_valid=1，分别携带可区分的 A 请求与预取 tag/set/source/pfSource/vaddr/needT/cdpPfDepth；保持到
    A 被接受或观察到预取 ready；随后撤销 io_in_a_valid 并保持预取 valid，直到预取握手；再单独提交一次 A 无效时的预取请求。
  expected: io_in_a_valid=1 时 io_prefetch_req_ready=0，预取不得被接受，A 仅在 io_in_a_ready 时接受；io_in_a_valid=0 时 io_prefetch_req_ready=io_in_a_ready，预取握手接受一次。预取任务字段候选为
    opcode=4'h5、size=3'h6、off=0、alias=0、tag=prefetch_tag[31:2]、set={prefetch_tag[1:0], prefetch_set[9:2]}、fromL2pft=(pfSource==8|9)、reqSource=pfSource、cdpPfDepth=prefetch_cdpPfDepth、corrupt=0、needHint=0、param={2'b0,needT}。错误实现可能让预取抢占
    A 或同时接受两者。
  oracle: 输入快照、A 优先的组合不变量和 staged RTL 候选映射；tag/set 折叠和预取字段语义仍缺独立合同。
  completion: 观察 A 有效期间的预取 ready=0、A 握手、A 撤销后的预取握手；核对握手次数和后续可观察的地址/身份后果；确认 A 有效时没有预取接受。
  status: active
- id: SC-PREFETCH-REQ-PFSRC
  requirement: FC-PREFETCH-REQ
  stimulus: 在 io_in_a_valid=0 时分别提交 pfSource=8、pfSource=9 和一个合法非 {8,9} 候选值（如 0 或 1，合法域待确认）的预取请求；tag/set/needT/source/vaddr
    取可区分值，保持 valid 直到 ready，并观察后续 prefetch_train/prefetch_resp 或 tx 可观察后果。
  expected: 仅 pfSource=8 或 9 使 fromL2pft=1，其他候选值使 fromL2pft=0；其余预取字段按输入历史映射。若 pfSource 取值合法性尚未确认，只记录候选行为，不把未确认值当作正常功能反例。
  oracle: 输入 pfSource 历史和 staged RTL 的候选条件；pfSource 合法枚举、fromL2pft 的可观察下游路径仍为 gap。
  completion: 观察三种 pfSource 的预取握手及可观察下游后果；核对 source/fromL2pft 相关身份归属；对未确认合法域保留 gap。
  status: active
- id: SC-C-HANDSHAKE-SINGLE
  requirement: FC-C-HANDSHAKE
  stimulus: 复位释放后，C 生产者驱动单拍候选事务：opcode[1]=0 的不同 opcode/param/size/address/source/data，以及 opcode[1]=1 但 opcode[0]=0 或 size<=5
    的单拍情形；valid 保持到 ready，观察每次握手和后续 D/tx 后果。
  expected: 单拍事务在 valid&&ready 的上升沿被接受一次，last=1，任务在该拍形成；不得提前形成任务或产生额外拍；每笔事务仅产生一次后续响应/tx。错误实现可能多收一拍或漏任务。
  oracle: 输入历史、valid/ready 握手和 staged RTL 的 last 候选公式；CHI 单拍拍数与编码仍待独立合同确认。
  completion: 观察每笔单拍握手和后续响应/tx，核对接受次数、任务形成时机及无重复响应；在有限窗口内确认无额外事务。
  status: active
- id: SC-C-HANDSHAKE-MULTI
  requirement: FC-C-HANDSHAKE
  stimulus: 复位释放后，C 生产者驱动 opcode[1]=1、opcode[0]=1、size>=6 的两拍事务，两个 256-bit 拍使用可区分数据；在拍间通过缓冲背压或下游阻塞使 ready 出现 0 再恢复；另以 size<=5
    且 opcode[0]=1 的候选事务作边界对照。
  expected: 候选 r_beats1=opcode[0] & ~(_r_beats1_decode_T[5])：size>=6 且 opcode[0]=1 时接收两拍，首拍置 r_counter=1，第二拍 last=1 并形成任务；size<=5
    或 opcode[0]=0 时仅一拍；r_counter 为 1-bit，最多两拍。io_c_ready=~opcode[1] | r_counter | (bufValids!=4'hF)。错误实现可能提前提交、接收第三拍或在背压时丢拍。
  oracle: 输入拍历史和握手不变量；拍数公式与合法 size/opcode 组合来自 staged RTL 候选，CHI 合同待确认。
  completion: 核对每笔事务的实际握手拍数、末拍任务形成时机及后续响应/tx；确认最多两拍且无丢拍；把拍数公式确认保留为 gap。
  status: active
- id: SC-C-HANDSHAKE-FULL
  requirement: FC-C-HANDSHAKE
  stimulus: 通过合法 C 事务并阻塞下游，使 4 个 C 缓冲条目均有效且未被取走；在缓冲满时分别呈现一个多拍首拍（opcode[1]=1）和一个单拍候选（opcode[1]=0），观察 io_in_c_ready；随后释放一个条目并再次呈现原多拍请求。
  expected: bufValids=4'hF 且 r_counter=0 时，多拍候选 io_in_c_ready=0，不覆盖已有条目；释放一个条目后 ready 恢复并接受一次；单拍候选在缓冲满时按候选公式 ready=1，但其合法性/是否可能溢出尚待确认，只记录为
    gap，不把未确认行为当作正常功能反例。
  oracle: 4 条目容量不变量、valid/ready 保持和 staged RTL 候选 ready 公式；缓冲满时单拍接受行为缺独立合同。
  completion: 观察满时多拍 stall、释放后的恢复握手和条目计数；确认无覆盖/丢失；对单拍满边界保留 gap。
  status: active
- id: SC-C-DATA-BUFFER
  requirement: FC-C-DATA
  stimulus: 向 4 个 C 缓冲条目分别提交两拍事务，每个条目使用互不相同的 beat0/beat1 256-bit pattern；保持下游不取走以占满条目，再按接受顺序排空并复用同一批条目提交新数据。
  expected: 每个条目按拍保存 beat0 到槽 0、beat1 到槽 1，组装 512-bit 行为 {beat1, beat0}；不同条目之间不串扰；任务释放后条目可复用且不残留旧拍；后续 D/tx 可观察数据与输入历史一致。错误实现可能覆盖条目、交换拍序或混入旧数据。
  oracle: 输入拍历史、接受顺序和 512-bit 拼接不变量；内部 bufIdx/beatValids 物理槽映射仅作候选观察。
  completion: 观察 4 个条目的后续数据路径或合法探针，逐条核对 512-bit 数据和有效拍；确认排空后复用无残留；若顶层端口不足，内部槽映射保留 gap。
  status: active
- id: SC-C-DATA-RELEASE
  requirement: FC-C-DATA
  stimulus: 提交 opcode=3'h5 的两拍 C 事务，beat0 与 beat1 使用可区分 256-bit 数据；同时提交一个非 3'h5 的两拍事务作为对照；观察 releaseBufWrite 有效时机、数据及后续可观察后果。
  expected: opcode=3'h5 时首拍暂存 probeAckDataBuf，末拍产生一次 releaseBufWrite_valid，且 512-bit 数据为 {末拍 io_c_bits_data, 首拍 probeAckDataBuf}；非
    3'h5 不产生 release write。错误实现可能首拍/末拍颠倒、重复有效或对错误 opcode 触发。
  oracle: 输入拍历史与 staged RTL 候选 opcode 条件；opcode 3'h5 的独立 CHI 语义待确认。
  completion: 观察 opcode=3'h5 的末拍 release 有效和拼接数据，确认仅一次；对照非 3'h5 无 release；若内部信号不可直接观察，保留 gap。
  status: active
- id: SC-C-DATA-REFILL
  requirement: FC-C-DATA
  stimulus: 先通过合法缺失建立 set/tag 匹配且 blockRefill 的 MSHR；提交 opcode=4'h7 的两拍 C 数据并确保 set/tag 匹配；再提交 opcode=4'h7 但不匹配任何 MSHR 的对照事务；观察
    refillBufWrite 的有效、id 和 512-bit 数据。
  expected: opcode=4'h7 且存在匹配 blockRefill MSHR 时产生一次 refillBufWrite_valid，id 指向匹配 MSHR，数据为 {beat1, beat0}；无匹配 MSHR 或非 4'h7
    不产生 refill write。错误实现可能错误匹配、漏写或拼错数据。
  oracle: 输入拍历史、MSHR 匹配不变量和 staged RTL 候选条件；opcode/blockRefill 语义及 id 编码待确认。
  completion: 观察匹配与不匹配两种事务的 refill 有效/数据/归属；确认匹配时一次、不匹配时零次；对 id 编码保留 gap。
  status: active
- id: SC-C-CORRUPT-MAP
  requirement: FC-C-CORRUPT
  stimulus: 对 opcode 3'h4、3'h5、3'h6、3'h7 分别提交 corrupt=0 和 corrupt=1 的合法候选 C 事务；保持 valid 到 ready，观察后续 D corrupt/denied 与 tx_dat
    poison 等可观察字段。其他 opcode 在合法域确认前不作为正常功能反例。
  expected: corrupt=0 不产生 corrupt/denied/poison 标记；corrupt=1 时，候选映射为 opcode 3'h5/3'h7 置 task_corrupt 并在后续 D/tx 传播 corrupt/poison，opcode
    3'h4/3'h6 置 task_denied 并在后续 D 传播 denied；每笔仅一次对应错误标记。错误实现可能混淆 corrupt/denied、漏报或重复报错。
  oracle: 输入 opcode/corrupt 历史和 staged RTL 候选映射；独立 CHI corrupt/denied 编码合同缺失。
  completion: 观察每种 opcode 与 corrupt 组合的握手及下游错误字段；确认 clean 对照无错误、错误事务无重复；opcode 映射保留 gap。
  status: active
- id: SC-HIT-MISS-COLD-HIT
  requirement: FC-HIT-MISS
  stimulus: 复位释放后以合法历史确保目标地址 X 为冷缺失候选；发起 X 的 A 请求，观察到 tx_req 后按合法 rx_rsp/rx_dat 返回已知数据并完成 D 响应；随后再次发起同 set/tag 的 X 请求；再发起不同
    tag/set 的 Y 请求作为缺失对照。
  expected: X 的首次请求为缺失，产生恰好一次对应 tx_req 和回填，D 返回已知数据；后续 X 命中，不再产生 tx_req，D 返回同一数据；Y 仍为缺失并产生自己的 tx_req；不同地址之间不串数据。错误实现可能命中误判、重复
    tx_req 或返回错误数据。
  oracle: 输入地址与回填数据历史、cache 容量/身份不变量和候选命中条件；meta 状态编码与精确流水时序待确认。
  completion: 观察冷缺失、回填、命中、不同地址缺失的完整序列；按地址核对 tx_req 次数、D 数据和 dataRefill；确认无额外 tx_req/重复响应。
  status: active
- id: SC-HIT-MISS-BACKPRESSURE
  requirement: FC-HIT-MISS
  stimulus: 在缺失/回填路径中分别把 io_out_tx_req_ready 和 io_in_d_ready 保持为 0 多拍，再释放；在背压期间提交第二笔不同地址的合法请求，随后观察两笔请求的 tx_req 与 D 响应。
  expected: 背压期间 valid 与 payload 保持稳定，不丢请求；恢复后每个已接受请求各自产生一次对应 tx_req 和一次 D 响应，两笔均结清，无重复或丢失。错误实现可能在背压时改 payload、丢响应或把两笔响应合并。
  oracle: valid/ready 保持不变量、输入地址历史和请求/响应计数不变量。
  completion: 观察背压周期、恢复后的握手和两笔请求的结清；核对每地址的 tx_req/D 计数与数据归属；确认有限窗口内无额外响应。
  status: active
- id: SC-MSHR-MERGE
  requirement: FC-MSHR
  stimulus: 先通过合法预取缺失为地址 X 分配 isPrefetch=1 的 MSHR，使其尚未完成且未出现 w_grantlast&w_grant；在 MSHR 有效期间发起同 set/tag、opcode 为 4'h6 或 4'h7
    的 A 请求，param 避开候选排除组合（新 param=1 且原 param=0）；另以不同 set/tag 或非 4'h6/4'h7 请求作非合并对照；观察 tx_req 与 D 响应。
  expected: 候选合并条件满足时，不分配第二个 MSHR、不重复发 tx_req，两个请求在同一 MSHR 下各自完成响应；非合并对照应各自产生 tx_req 和响应；不得丢失任一 source。错误实现可能重复分配、漏响应或错误合并不同地址。
  oracle: 输入地址/opcode/param 历史、MSHR 容量与请求/响应计数不变量；mergeA 的 isPrefetch/param/w_grantlast 精确条件来自 staged RTL 候选，缺独立微架构合同。
  completion: 观察合并与非合并两类事务的 tx_req 次数、D 响应数量和身份；确认合并时一 tx_req、两响应，非合并时各自结清；精确 mergeA 条件保留 gap。
  status: active
- id: SC-MSHR-CAP16
  requirement: FC-MSHR
  stimulus: 在下游不返回响应或 tx_req 背压的条件下，连续提交 16 笔不同 set/tag 的合法缺失请求以占用全部 MSHR；随后呈现第 17 笔不同缺失请求；再按合法 rx_rsp/rx_dat 完成其中一笔 MSHR
    后重新呈现第 17 笔请求。
  expected: 前 16 笔各占用一个 MSHR 并各产生一次 tx_req；第 17 笔在 MSHR 满时不产生额外 tx_req、不覆盖在途条目，表现为 stall/backpressure；释放一个 MSHR 后第 17 笔被接受并产生自己的
    tx_req，最终全部结清。错误实现可能接受第 17 笔、覆盖 MSHR 或丢失响应。
  oracle: 16 MSHR 容量不变量、输入地址历史和每请求一次 tx_req/响应的计数不变量；MSHR 选择策略与内部状态待确认。
  completion: 观察 16 个 tx_req、第 17 笔 stall、完成释放与第 17 笔 tx_req；排空全部 MSHR 并按地址核对响应和计数。
  status: active
- id: SC-MSHR-RETRY-BACKOFF
  requirement: FC-MSHR
  stimulus: 对已分配 MSHR 构造合法重试响应/重发条件（具体合法编码待确认）；在重试期间观察 tx_req 是否重发、retryTimes/backoffTimer 的内部候选变化以及最终完成；同时观察重试期间是否出现额外未授权响应。
  expected: 重试触发后保留原请求身份与地址，按候选上限 retryTimes 为 2-bit、backoffTimer 最大 5'h14 行为；有限窗口内不得无限重试或丢失原请求；精确重试编码、上限/退避时序和取消边界待独立合同确认。
  oracle: staged RTL 的 retry/backoff 候选边界；合法重试编码和独立协议合同缺失。
  completion: 观察到合法重试触发、重发与最终结清，或确认当前无法合法触发；未取得独立判据时保持 gap，不以非法响应注入作为正常功能反例。
  status: active
- id: SC-REPLACE-CAP8
  requirement: FC-REPLACE
  stimulus: 在同一 set 上按顺序通过合法缺失/回填历史装入 8 个不同 tag 的行，每笔完成后再发起下一笔；随后发起第 9 个不同 tag 的缺失请求；观察替换/写回 tx_req、D 响应及后续同 set 命中/缺失行为。
  expected: 前 8 个不同 tag 装入 8 个 way 不触发替换；第 9 个缺失触发恰好一次替换/写回动作并装入新行，被替换行从后续命中集合移除，未替换 way 保持可用；错误实现可能提前替换、重复写回或丢数据。
  oracle: 8 way 容量不变量、输入 tag 历史和替换次数不变量；victim 选择算法、origin 语义与 dirty 写回条件缺独立合同。
  completion: 观察 8 次装入、第 9 次替换动作和后续命中/缺失；确认恰好一次替换且新行可访问；victim/dirty 语义保留 gap。
  status: active
- id: SC-ERROR-CLEAN-AND-ADDR
  requirement: FC-ERROR
  stimulus: 复位释放后发起一笔合法无错误任务使其到达 s5（例如命中/缺失请求且不引入 tag/data 错误）；再发起第二笔具有不同 tag/set/off 的合法任务；在顶层寄存输出观察 io_error_valid、io_error_bits_valid
    与 io_error_bits_address。
  expected: 每笔到达 s5 的任务产生一次 io_error_valid 脉冲；无错误任务的 io_error_bits_valid=0；当 error_bits_valid=1 时地址为 {tag,set,off} 且归属对应任务；不得产生额外错误脉冲。bits
    寄存器无复位，首次有效任务前不假设其初值。
  oracle: 输入任务地址历史、s5 寄存器延迟候选和固定复位值；错误触发条件与无复位位行为待确认。
  completion: 观察两笔任务的 error_valid/address 与 clean bits_valid=0；核对脉冲次数和地址归属；复位后未初始化 bits 保留 gap。
  status: active
- id: SC-ERROR-INJECT
  requirement: FC-ERROR
  stimulus: 仅使用已确认的合法输入和历史尝试触发 tagErr/dataErr 任务（例如合法错误注入路径若存在）；在没有独立注入合同时，不使用非法 SRAM/bore 探针作为正常功能反例；观察 error_bits_valid/address
    与对应任务。
  expected: 若存在合法错误注入，则 error_bits_valid 置位且地址等于触发任务的 {tag,set,off}，无无关错误；若无法合法触发，则该错误域保持未证明，不定义虚假的通过判据。
  oracle: pending-owner-confirmation：缺少 tagErr/dataErr/ECC/poison 的合法注入和触发合同。
  completion: 取得合法注入路径与独立判据后，观察并比较错误脉冲与地址归属；当前保留 gap。
  status: active
- id: SC-HINT-SOURCE
  requirement: FC-HINT
  stimulus: 触发候选提示事件（A opcode 4'h5 的 GrantData、A opcode 4'h1 的 AccessAckData 或 SinkC hint），source 分别取 0x40、0x63、0x64、0x7F；在
    io_l1Hint_ready=0 时保持输出多拍，再释放并观察 io_l1Hint_valid/ready 与 bits。
  expected: 每次提示握手输出 sourceId=source-8'h40；isDcache=(source[7:6]==2'h1 && source[5:0]<6'h24)，因此 0x63 与 0x64 应可区分；hasData/isKeyword
    与提示事件一致；ready=0 时 valid/payload 保持稳定，每事件仅交付一次。source<0x40 不作为正常输入。
  oracle: 输入 source 历史与 staged RTL 候选算术/边界；提示触发事件集合、isKeyword 来源和 source<0x40 合法性待确认。
  completion: 观察四个 source 的提示握手、sourceId/isDcache 与 hasData/isKeyword；确认背压稳定和一次交付；未确认触发/低 source 保留 gap。
  status: active
- id: SC-HINT-BACKPRESSURE
  requirement: FC-HINT
  stimulus: 连续生成多个候选提示事件（至少两个不同 source），保持 io_l1Hint_ready=0 直到提示队列出现反压，再逐拍释放 ready；观察 valid/payload、交付次数与顺序。
  expected: ready=0 期间提示 payload 稳定；每个事件在恢复后仅交付一次，不丢失、不重复；交付顺序若由队列/仲裁决定，需与独立顺序合同比较，当前仅把计数和稳定性作为可独立检查项。
  oracle: valid/ready 保持不变量和输入事件计数；提示队列/仲裁的精确顺序待确认。
  completion: 统计生成与交付的提示数，逐事件核对 source/payload；确认无丢失/重复；顺序语义保留 gap。
  status: active
- id: SC-PREFETCH-TRAIN-OTHER
  requirement: FC-PREFETCH-RESP
  stimulus: 提交 A 请求，opcode 取候选 acquire/get 编码 4'h7 或 4'h4、needHint=1，地址为缺失或已预取命中候选，并携带可区分 tag/set/vaddr/source/reqSource；另提交相同地址但
    needHint=0 的对照请求；观察 io_prefetch_train_valid 与 bits。
  expected: 候选条件满足时产生一次 prefetch_train_valid 脉冲，tag={2'h0, task_tag}、set=task_set，needT/source/vaddr/hit/prefetched/pfsource/reqsource/evict_tag/evict_set/cdp_*
    与任务/元数据/替换历史一致；needHint=0 或非 acquire/get（且非 mergeA）不产生训练。错误实现可能漏脉冲、重复脉冲或丢失 tag/set/source。
  oracle: 输入地址/属性历史和 staged RTL 候选训练条件；精确训练触发、evict 和 cdp 字段语义待独立合同确认。
  completion: 观察训练脉冲、字段和负对照；核对每笔合格任务一次、负对照零次；训练条件与 evict 字段保留 gap。
  status: active
- id: SC-PREFETCH-RESP-QUEUE
  requirement: FC-PREFETCH-RESP
  stimulus: 提交 pfSource=8/9 的预取请求，使其经合法缺失/回填路径最终形成 D 通道 opcode 4'h2 且 fromL2pft=1 的任务；保持 io_prefetch_resp_ready=0 以观察 10 项队列反压，再释放并逐笔接收；另提交非
    fromL2pft 或非 4'h2 的 D 任务作为负对照。
  expected: 仅 D 任务 opcode=4'h2 且 fromL2pft=1 进入 prefetch_resp；队列满时反压，恢复后每个合格任务产生一次 prefetch_resp 握手，无丢失/重复；非合格任务不产生 prefetch_resp。错误实现可能错误入队、重复或丢失。
  oracle: 输入预取历史、队列容量 10 和 valid/ready 不变量；opcode/fromL2pft 入队条件来自 staged RTL 候选，缺独立 CHI 合同。
  completion: 观察合格任务入队、满队列反压、恢复交付和负对照；核对计数与顺序；入队条件保留 gap。
  status: active
- id: SC-CDP-HIT-REFILL
  requirement: FC-CDP
  stimulus: 通过合法预取/回填历史装入带候选 prefetchSrc（1/2/3/9 之一）的行；对命中行发起 opcode=4'h5 请求，观察 io_cdp_triggers_valid 与 isHit/data/pfDepth/pfSource；另对缺失/回填路径发起
    opcode=4'h5 请求观察 refill 触发；再以不满足条件的 opcode/元数据作负对照。
  expected: 每个合格命中或回填事件产生一次 cdp 触发；命中事件 isHit=1 且 data 为命中数据，回填事件 isHit=0 且 data 为回填数据；pfDepth/pfSource 与存储/回填元数据一致；不满足条件的请求不触发；无重复脉冲。错误实现可能错误触发、数据选错或
    isHit 反相。
  oracle: 输入/回填数据历史与 staged RTL 候选触发/数据选择；prefetch metadata 编码与训练合同待确认。
  completion: 观察命中与回填两类触发、负对照和字段；比较 data/isHit/pfDepth/pfSource 与历史；触发元数据条件保留 gap。
  status: active
- id: SC-B-RESP-ADDR-DATA
  requirement: FC-B-RESP
  stimulus: 通过合法 C/RXSNP 历史触发待返回的 B 通道响应，使用可区分 tag/set/alias；在 io_in_b_ready=0 时保持响应多拍，再释放；以两组不同地址与 alias 重复。
  expected: 每个 B 握手输出的 address={2'h0, tag, set, 6'h0}，data={253'h0, alias, 1'h0}；ready=0 时 valid/payload 保持稳定；每个待响应任务仅产生一次
    B 响应，无重复/丢失。错误实现可能错拼地址、把别名放错位或重复响应。
  oracle: 输入 tag/set/alias 历史和 staged RTL 候选拼接；B opcode/param 编码与 MSHR grantStatus 冲突规则待确认。
  completion: 观察两组 B 握手、背压稳定和响应计数；比较 address/data 与输入历史；确认无额外 B 响应。
  status: active
- id: SC-D-RESP-BASIC
  requirement: FC-D-RESP
  stimulus: 发起合法 A/C 请求以产生 D 响应，包含数据响应与无数据响应；对每个响应先保持 io_in_d_ready=0 多拍再释放；记录 D valid/ready 与 opcode/param/source/sink/denied/echo_isKeyword/data/corrupt；对其中一个已分配
    sink 发送 E 完成脉冲。
  expected: 每个任务产生一次对应 D 响应（或声明拍数），source 与输入请求对应，data/corrupt/denied 与输入/回填历史一致；ready=0 时 payload 稳定；响应次数无重复/丢失；sink 分配与
    E 释放的精确编码待确认。错误实现可能重复响应、背压时改数据或错配 source。
  oracle: 输入请求/数据历史、valid/ready 保持和响应计数不变量；D opcode/param/sink/拍数语义待确认。
  completion: 观察所有 D 握手、字段、背压和计数；对已到达的 E 完成观察后续 sink 行为；未确认的 sink/opcode 语义保留 gap。
  status: active
- id: SC-E-ACK-NO-SPURIOUS
  requirement: FC-E-ACK
  stimulus: 在 D 响应分配 sink 后，向 io_in_e_valid 发送一拍对应 sink；另在没有对应未完成 D 响应时发送一个不同 sink 的 E 脉冲；观察是否出现额外 D 响应、无关在途数据是否被改写以及后续 D
    sink 行为。不把未确认的 sink 值当作非法反例。
  expected: E 脉冲在时钟沿采样且不产生新的 D 响应或破坏无关在途数据；匹配 E 应释放对应 sink/credit 并允许复用，但精确 sink 编码与释放语义尚未确认。错误实现可能因 E 产生虚假 D 响应或错误释放。
  oracle: 无额外响应的协议安全不变量；FC-E-ACK 的 sink 编码/完成语义为 pending-owner-confirmation。
  completion: 观察 E 采样和后续 D 行为；确认无虚假响应；sink 释放与复用保留 gap。
  status: active
- id: SC-TX-REQ-MISS-BACKPRESSURE
  requirement: FC-TX-REQ
  stimulus: 触发一个缺失/写回/清理类 tx 请求；在 io_out_tx_req_ready=0 时保持请求多拍，再释放并接收；随后触发第二笔不同身份请求；观察 valid/ready 握手及 qos/txnID/returnNID/opcode/addr/pCrdType/memAttr
    等字段。
  expected: 每个需要发出的请求产生一次 tx_req 握手；ready=0 时 valid/payload 稳定；txnID/addr 与输入请求身份一致；无重复或丢失；第二笔请求在背压解除后也能发出。错误实现可能在背压时改字段、重复发送或漏发。
  oracle: 输入请求/地址历史、valid/ready 保持和计数不变量；CHI opcode/pCrdType/memAttr 等编码待确认。
  completion: 观察两笔 tx_req 的握手、背压稳定、地址/身份和计数；核对每个请求一次；编码字段保留 gap。
  status: active
- id: SC-TX-RSP-HANDSHAKE
  requirement: FC-TX-RSP
  stimulus: 触发两个可区分的 tx_rsp 事件（例如 snoop/probe 响应或 MSHR 响应）；在 io_out_tx_rsp_ready=0 时保持多拍，再释放；观察 tx_rsp valid/ready 与 tgtID/txnID/opcode/respErr/resp/fwdState/cBusy/dbID/pCrdType/tagOp/traceTag。
  expected: 每个响应事件产生一次 tx_rsp 握手；ready=0 时 payload 稳定；tgtID/txnID 与输入/请求历史对应；两笔均交付且无重复/丢失。错误实现可能重复发送、背压时改 ID 或错配响应。
  oracle: 输入/请求身份历史和握手计数；CHI 响应 opcode/respErr/resp/fwdState/cBusy 语义待确认。
  completion: 观察两笔 tx_rsp 握手、背压稳定、ID 归属和计数；确认无额外响应；编码语义保留 gap。
  status: active
- id: SC-TX-DAT-MULTIBEAT
  requirement: FC-TX-DAT
  stimulus: 触发一次数据回写/响应数据路径，使用可区分 256-bit 数据拍和不同 txnID/homeNID；在 io_out_tx_dat_ready=0 时保持拍间背压，再释放；观察 valid/ready 与 tgtID/txnID/homeNID/opcode/dataSource/dataID/be/data/dataCheck/poison。
  expected: 按拍顺序交付数据，每拍一次握手，拍数/顺序无丢失重复；ready=0 时 valid/payload 稳定；data/be/poison 与输入/回填历史一致；txnID/homeNID 归属正确。错误实现可能丢拍、重复拍、错拼数据或背压时改
    payload。
  oracle: 输入/回填数据历史和握手/拍计数不变量；CHI opcode/be/dataCheck/dataID/poison 编码待确认。
  completion: 观察所有数据拍、背压稳定、拍序、data/be/poison 和身份；核对拍数；编码与校验算法保留 gap。
  status: active
- id: SC-RX-RSP-MATCH
  requirement: FC-RX-RSP
  stimulus: 先通过合法缺失分配一个 MSHR；向 io_out_rx_rsp_valid 注入一拍响应，使 txnID[7:0] 等于该 MSHR 的低 8 位身份、txnID 高 4 位取不同值，并携带合法候选 opcode/resp/respErr/pCrdType/srcID/dbID/traceTag；另注入低
    8 位不匹配任何活动 MSHR 的响应作对照。
  expected: 匹配响应在时钟上升沿被采样并推进对应 MSHR；mshrId=txnID[7:0]，chiOpcode={2'b0,opcode}，srcID/dbID/resp/pCrdType/respErr/traceTag 透传到响应路径；不匹配响应不得推进无关
    MSHR。txnID 高 4 位按候选被忽略，但其语义待确认。
  oracle: 输入 txnID/opcode 历史和 MSHR 身份不变量；高 4 位与不匹配响应的独立协议合同缺失。
  completion: 观察匹配响应后的 MSHR 进展和 D/tx 可观察后果；确认不匹配响应未破坏活动 MSHR；高 4 位/不匹配语义保留 gap。
  status: active
- id: SC-RX-DAT-MULTIBEAT
  requirement: FC-RX-DAT
  stimulus: 在 MSHR 有效时向 io_out_rx_dat_valid 依次注入 dataID=0（first）、dataID=1（middle）、dataID=2（last）三拍，使用可区分 256-bit 数据和合法 dataCheck/poison；另以
    dataID=3 作域边界探针并标明合法性待确认；观察 dataRefill、D 数据、beatMask 与 refillBufWrite 可观察后果。
  expected: dataID=0 产生 first/io_in_valid 且 beatMask[0]=1，dataID=1 仅写 refillBuf 且不产生首末事件，dataID=2 产生 last/io_in_valid 且 beatMask[1]=1；候选
    512-bit 数据为 256-bit 拍复制两次；dataID=3 在 RTL 候选下被忽略，但其合法性/语义未确认；回填/D 数据与输入拍历史一致。错误实现可能错排序、错 beatMask、丢拍或重复数据。
  oracle: 输入 dataID/data 历史和 staged RTL 候选；256→512 复制和 dataID 3 语义分别为 OP-04/OP-05 gap。
  completion: 观察 dataID 0/1/2 的 beatMask、refill/D 数据与计数；确认无丢拍/重复；dataID=3 与复制语义保留 gap。
  status: active
- id: SC-RX-DAT-ERROR
  requirement: FC-RX-DAT
  stimulus: 向有效 MSHR 注入 rx_dat first/last 拍，分别设置：(a) respErr=2 或 3；(b) poison 非零；(c) 合法数据但 dataCheck 产生奇偶失配；(d) clean 对照（respErr=0、poison=0、合法
    dataCheck）。观察 D corrupt、tx_dat poison 与相关错误字段。
  expected: respErr=2/3、poison 非零或 dataCheck 失配时产生 corrupt/poison 指示，并随对应数据响应传播；clean 对照不报 corrupt；错误仅归属对应响应，不污染其他事务。精确奇偶校验算法/位序待确认。
  oracle: 输入错误历史、响应身份和 staged RTL 候选；dataCheck 奇偶算法与 CHI 错误编码缺独立合同。
  completion: 观察四类注入的错误传播、clean 对照和响应归属；确认无额外错误；奇偶算法/编码保留 gap。
  status: active
- id: SC-RX-SNP-HANDSHAKE
  requirement: FC-RX-SNP
  stimulus: 为地址 X 建立合法缺失/MSHR；向 io_out_rx_snp_valid 注入匹配与非匹配的候选 snoop（不同 opcode/addr/txnID），并在 io_out_rx_snp_ready=0 时保持多拍以观察队列反压，再释放；观察握手及后续
    B/D/tx 响应/释放。
  expected: snoop 仅在 valid&&ready 的上升沿被接受，ready=0 时不丢事件；队列满时反压，恢复后继续接收；匹配 snoop 生成内部任务并产生对应响应/释放，非匹配 snoop 不破坏无关状态。精确 snoop
    opcode/匹配/响应语义待确认。
  oracle: valid/ready 保持和输入身份历史；snoop 类型、匹配条件与响应/释放协议缺独立合同。
  completion: 观察匹配/非匹配 snoop 的握手、背压和下游后果；核对计数与身份；匹配/响应语义保留 gap。
  status: active
- id: SC-PCRD-QUERY-GRANT
  requirement: FC-PCRD
  stimulus: 触发一个需要 credit 的缺失请求；观察 16 个 io_pCrd_*_query_valid 端口及 query_bits_pCrdType/srcID；保持对应 io_pCrd_*_grant=0 多拍，再在查询端口上置
    grant=1；另触发第二个不同 MSHR/端口的请求以核对归属。
  expected: 需要 credit 时仅在对应端口出现 query_valid，并携带与 MSHR/请求一致的 pCrdType/srcID；grant=0 期间 tx_req 不发出；grant 后 tx_req 发出一次；无关空闲端口不出现查询；查询/授予无重复推进。错误实现可能查错端口、未
    grant 即发请求或重复发请求。
  oracle: 输入请求/MSHR 身份、端口归属和 tx_req 计数不变量；credit 查询/授予时序与编码待确认。
  completion: 观察查询端口/字段、grant 前后 tx_req 行为及第二请求归属；确认一次推进；时序/编码保留 gap。
  status: active
- id: SC-STAT-REFILL-TRIGGER
  requirement: FC-STAT-REFILL
  stimulus: 为缺失请求分配 MSHR 并通过合法授权/响应历史到达等待 grantfirst 状态；按已知时钟间隔注入 rx_dat first 和 last 拍；另注入 dataID=1 中间拍作对照；观察 io_dataRefill_valid
    与 latency[15:0]，完成后继续观察无额外 refill。
  expected: 在等待 grantfirst 时，first/last rx_dat 触发一次 dataRefill_valid；中间拍或非 grantfirst 状态不触发；latency[15:0] 与从 MSHR 分配起的可计算周期差低
    16 位一致；每笔回填仅一次，完成后无额外脉冲。错误实现可能重复 refill、错误触发或漏报。
  oracle: 输入时序/周期计数和 staged RTL 候选触发条件；timer 高 48 位与真实延迟单位/回绕为 OP-01 gap。
  completion: 观察 refill 脉冲、latency 低 16 位、中间拍对照和完成后计数；确认一次且无额外；高 48 位保留 gap。
  status: active
- id: SC-STAT-MISS-SOURCE
  requirement: FC-STAT-MISS
  stimulus: 分别以 reqSource=2、3 和其他候选值（如 0/1/4）发起合法缺失并保持 MSHR 活动，观察 io_l2Miss；完成 MSHR 后观察清零；同时保持两个不同 reqSource 的 MSHR 活动以检查
    OR 行为。
  expected: 存在有效 MSHR 且 channel[0] 且 reqSource 为 2 或 3 时 io_l2Miss=1；其他 reqSource 或 MSHR 释放后 io_l2Miss=0；多个 MSHR 按 OR 组合；组合输出不额外寄存。错误实现可能漏报、误报或清除不及时。
  oracle: 输入 reqSource 历史、MSHR 活动状态和候选 OR 公式；reqSource/channel 枚举与事件定义待确认。
  completion: 观察 reqSource 2/3、其他值、释放后和多 MSHR 的 l2Miss 行为；核对组合条件；枚举语义保留 gap。
  status: active
- id: SC-STAT-PERF-OBSERVE
  requirement: FC-STAT-PERF
  stimulus: 复位释放后，在若干连续 clock 周期内触发受控合法事件（A 命中、A 缺失、预取等），并在事件后至少两个时钟沿采样 io_perf_0/1/3..16_value；同时记录无事件窗口。由于 perf 两级寄存器无复位，不假设复位后初值为零。
  expected: 输出为 6-bit 计数器，只在 clock 边沿变化；事件到输出的延迟候选为两级寄存器；每个事件对应的计数增量、采样周期和 6-bit 回绕需由独立事件定义确认；无事件窗口不得产生无来源的变化（在初值已知的前提下）。
  oracle: pending-owner-confirmation 为事件定义/采样周期/回绕；仅寄存器位宽与时钟边沿行为可从 staged RTL 候选观察。
  completion: 取得独立 perf 事件合同后逐计数器比较增量与延迟；当前观察并记录，事件映射/回绕/初值保留 gap。
  status: active
- id: SC-BORE-CTRL-PASSTHROUGH
  requirement: FC-BORE-CTRL
  stimulus: 在 cache 空闲且外部提供候选安全控制值时，对 18 个 SRAM bank 的 7 个 sigFromSrams_bore_* 控制输入逐个改变为可区分模式，并同时进行一笔合法 cache 访问作为正常行为对照；不使用未确认的非安全控制值作为正常功能反例。
  expected: 控制输入按连接关系透传到对应 SRAM bank，本层不修改其值；控制输入本身不得产生额外顶层 cache 请求/响应握手；精确控制语义、门控时序和合法取值需由 SRAM 宏合同确认。
  oracle: staged RTL 连接关系和顶层无额外事务的安全不变量；SRAM 宏控制语义/合法值/内部效果为 pending-owner-confirmation。
  completion: 观察控制驱动期间顶层无额外事务，并在取得宏合同后核对内部控制效果；当前控制语义与内部观察保留 gap。
  status: active
- id: SC-MBIST-DIR-DATA
  requirement: FC-BORE-MBIST
  stimulus: 分别以 mbist_req=1、mbist_all=0、array=0x35 和 0x3E（Directory）以及 array=0x3F 和 0x46（DataStorage）驱动 bore 请求/写使能/读使能/be/addr/indata/addr_rd；再以范围外
    array 且 all=0、以及 all=1 的候选组合作边界对照；观察 boreChildrenBd_bore_ack 与 outdata。
  expected: 仅在 all=1 或 req=1 且 array 属于 0x35..0x46 时激活；请求/控制经一拍寄存；Directory 数组分发到 pipeline0，DataStorage 数组分发到 pipeline1；ack=reqReg&(ack0|ack1)；outdata
    寄存所选子管线结果，DataStorage 路径高 11 位为 0；范围外且 all=0 不激活、不产生 ack/outdata 更新；all 广播语义待确认。错误实现可能错分发、错 ack 或错选 outdata。
  oracle: 输入 array/控制历史、范围/宽度不变量和 staged RTL 候选；内部子管线分发/ack 时序、正常访问互斥与 all 语义待确认。
  completion: 观察 Directory/DataStorage 范围、范围外和 all 边界的 ack/outdata 与请求寄存；比较高位和选择关系；内部/互斥/all 语义保留 gap。
  status: active
- id: SC-RESET-IDLE-RELEASE
  requirement: FC-RESET
  stimulus: 空闲时异步置 reset=1 至少一个周期后释放；观察复位期间和释放后首个时钟沿的各 valid/ready/error 输出；另先通过合法缺失/回填装入一行数据，再等待 1024 拍 resetFinish 清零扫描结束后访问同一地址，检查目录失效后重新取数。
  expected: 带复位寄存器进入登记初值，valid 输出清零，io_error_valid=0；复位期间不接受新请求；复位释放并完成 1024 拍 meta 清零扫描后，合法新请求可被接受；原预填逻辑行因 meta 失效必须按缺失重新产生 tx_req，不得将陈旧内容当作命中返回。底层 data/tag SRAM 阵列没有复位，但正常请求无法直接证明其原始字内容保持，保留范围 gap；error_bits/perf 无复位位不假设为零。
  oracle: staged RTL 的固定复位值、MainPipe_1.sv resetFinish/resetIdx 的 1024 拍 meta 清零行为与 SRAM 阵列无复位候选；复位脉冲/同步释放/首采样时机及原始阵列内容保持待确认。
  completion: 观察复位期间/释放后的输出、释放后新事务的失效重取与无陈旧响应；确认带复位输出初值、目录失效和重新缺失；原始 SRAM 字保持与无复位位时序保留 gap。
  status: active
- id: SC-RESET-CANCEL-INFLIGHT
  requirement: FC-RESET-CANCEL
  stimulus: 为地址 X 建立活动 MSHR 和已发出的 tx_req（未收到响应），随后异步置 reset=1 并释放；释放后以不同身份 Y 发起新合法事务，观察旧 tx_req/D/B 响应、新请求接受与完成情况。
  expected: 旧在途事务应按复位/取消合同被取消、丢弃或重放；任何旧响应不得被错误归属给新事务 Y；新事务应能正常完成。精确取消/重放/丢弃语义和生效沿尚未确认。
  oracle: pending-owner-confirmation：缺少独立复位/取消合同；只把旧响应不误归属新身份作为安全不变量候选。
  completion: 取得独立取消合同后，观察旧事务终态、旧响应归属和新事务完成；当前保留 gap。
  status: active
- id: SC-LEGAL-DOMAIN-BOUNDARY
  requirement: FC-LEGAL-DOMAIN
  stimulus: 按 A/C/B/D/E、prefetch、tx/rx、credit、MBIST/bore 分通道整理候选合法域，包括 opcode/param/size/地址编码、valid/ready 保持、source/txnID/sink
    唯一性、credit 节奏、array 范围及正常访问互斥；本轮只使用协议安全默认值，不使用非法探针作为正常功能反例。
  expected: 各通道合法域和上游前提必须由独立接口/协议合同确认；在确认前，未声明编码的边界保持未证明，不能把端口压力或非法探针当作功能反例。
  oracle: pending-owner-confirmation：无独立 CHI/微架构/接口合同；staged RTL 仅提供候选约束。
  completion: 取得独立合同后逐通道定义合法域与判据并补充定向场景；当前保持 gap。
  status: active
```
