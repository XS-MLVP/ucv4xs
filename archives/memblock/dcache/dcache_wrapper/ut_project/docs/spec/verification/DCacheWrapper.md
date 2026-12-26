
# DCacheWrapper 验证规格

## 范围与依据状态

本验证规格依据 `ut_project/docs/spec/design/DCacheWrapper.md` 的设计合同，维护 `DCacheWrapper` 的行为矩阵与场景。`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`，没有启动时提供的独立输入文档；因此设计规格中所有要求的 `basis` 仅为 `inferred` 或 `open`，本文件不把任何 RTL 推断结果提升为 `confirmed`。

expected 只能来自独立软件模型、协议不变量、地址/字节算术、端口声明静态解析或输入历史，不能读取 DUT 内部状态或照抄 RTL 边界表达式。当前缺少独立合同的语义保留为 `gap` 或 `deferred`，并写明缺什么、怎么补、承接方和影响。本阶段只填写计划、判据和完成义务，不填写尚未执行的 pass/fail；`planned` 不是 PASS。

## 行为划分与来源映射

行为族按设计规格的 `behavior_groups` 组织；每个场景只关联一个 requirement。下表说明本层可观察范围、出域范围和未证明范围。

| 类别 ID | 行为族 / 来源 | 合法前提与历史 | 合并/拆分依据 | 正确与错误差异 | 观察点 | 状态 |
|---|---|---|---|---|---|---|
| E-STRUCT | G-PORTMAP、G-BASELINE-CONFLICT、G-ADDR-DOMAIN（静态）、G-RENAME-SPEC（静态）、G-IFACE（静态） | 当前工作区 RTL 文本不变 | 结构对账可静态穷举；动态事务另列 | 端口/连接分类错误会使计数或映射偏离 857=437+420、857=779+36+42 | 模块端口声明、唯一 DCache 实例连接、always 块、302 个 bore/SRAM 端口 | planned / gap（见矩阵） |
| E-LOAD | G-LOAD（R-LOAD-HIT、R-LOAD-MISS-REFILL） | 合法复位与清扫完成；LSU 3 lane valid/ready；目标行冷/热 | 按命中、并行 lane、部分 mask、冷 miss→refill 重放、背压拆分 | 数据字节、响应字段或响应次数偏离独立行模型；背压下丢失/重复响应 | io_lsu_load_0/1/2_* 与 L2 A/D 通道 | planned |
| E-STORE | G-STORE-ATOMIC-CMO（R-STORE-PATH） | 合法 store 请求与合法 L2 响应；复位与清扫完成 | 按 hit、miss→replay、同 line 两笔部分 store 合并拆分 | 最终内存字节、hit/replay id 或写回数据偏离模型；已知 MQ-STORE-MERGE-DATA-PENDING 丢字节 | io_lsu_store_*、A/D/C 通道 | planned |
| E-ATOMIC | G-STORE-ATOMIC-CMO（R-ATOMIC-PATH） | 合法 atomic 请求与合法 L2 响应；复位与清扫完成 | 按 hit 与 miss/refill 拆分；block_lr 仅观察 | AMO 运算结果、响应字段或 A/D 事务偏离独立 AMO 模型 | io_lsu_atomics_*、A/D 通道 | planned |
| E-CMO | G-STORE-ATOMIC-CMO（R-CMO-PATH） | 合法 CMO 请求与合法 L2 响应；复位与清扫完成 | 按 clean/flush/inval 正常响应与 denied/corrupt 结果域拆分 | opcode/address/响应错误位或响应次数偏离协议模型 | io_cmoOpReq/Resp_*、A/C 通道 | planned |
| E-PROBE-EVICT | G-PROBE-EVICT（R-PROBE-ACK、R-VICTIM-EVICT） | 合法 B/C/E 通道握手与 ReleaseAck；复位与清扫完成 | 按 probe 命中/未命中、dirty/clean victim、Release 阻塞恢复拆分 | ProbeAck/Release 字段、数据、握手顺序或阻塞恢复错误 | auto_client_nodes_out_0/1_b/c/e_* | planned / gap（语义） |
| E-ERROR | G-ERROR（R-ERROR-PROP） | 合法 refill 响应中注入 denied 或 corrupt | 按 denied 与 corrupt 结果域拆分 | io_error_valid/errorPaddr 或响应 tl_error 位未如实反映注入；severity/errorSource 映射未确认 | io_error_*、LSU load/atomic tl_error、CMO resp | planned / gap（映射） |
| E-DUAL-CH | G-DUAL-CHANNEL（R-DUAL-CHANNEL） | 分别对通道 0/1 对应地址发起 refill；复位与清扫完成 | 按通道 0、通道 1 拆分；第三条通道出域 | 错误通道活动、身份 source/sink 改写或另一通道非空闲 | auto_client_nodes_out_0/1_* A/B/C/D/E | planned / out-of-domain |
| E-PREFETCH-WFI | G-PREFETCH（R-PREFETCH-HINT、R-WFI-PATH） | 合法复位与清扫完成；上游按接口协议驱动 | 按 prefetch valid/ready 握手与无 ready 的保持电平端口拆分 | 直连端口值、方向位宽或握手时序被改写；语义未确认项保留 gap | io_prefetch_*、io_l2_hint_*、io_l2_pf_store_only、io_pf_ctrl_*、io_sms_agt_evict_*、io_wfi_* | planned / gap（语义） |
| E-LSU-SIDE | G-LSU-SIDEBAND（R-LSU-FORWARD、R-LSU-EVENT） | 合法 load/store miss 或 mshr 生命周期；复位与清扫完成 | 按 forward 字段组与 wakeup/release/l1Miss/mshr_store_empty 事件拆分 | mshrId/paddr/forwardData 身份或同拍关系被改写；事件时机语义未确认 | io_lsu_forward_*、io_lsu_loadWakeup_*、io_lsu_release_*、io_l1Miss、io_mshr_store_empty | planned / gap（语义） |
| E-PERF | G-PERF（R-PERF-LATENCY） | 当前 RTL 静态不变；动态需触发公开 perf 事件 | 静态两级寄存结构与动态延迟/复位值分开 | 两级寄存器结构或位宽错误；动态总延迟/复位值无独立合同 | io_perf_0..41_value | planned / gap（动态） |
| E-RESET-IDLE | G-RESET-IDLE（R-RESET-SCRUB-IDLE） | 对 wrapper 施加 reset 并保持合法空闲输入 | 空闲边界与清扫周期/生效沿分开 | 复位/清扫/空闲窗口出现非法活动或首个 load 时机错误；清扫周期数未确认 | reset、A/C valid、B/D ready、LSU resp、首个 load | planned / gap（清扫） |

### 来源到 DUT 的映射

| 上游/下游事务族 | 字段与历史条件 | 本层责任 | 出域承接 | 未证明/待确认 |
|---|---|---|---|---|
| LSU 3 条 load lane | io_lsu_load_0/1/2_* 的 cmd/vaddr/mask/lqIdx 与 resp 字段 | wrapper 边界保真与端到端回放，独立行模型比较 | DCache 内部微架构/ECC 由 DCache 合同承接 | s1_kill/s2_kill 与 load 响应字段语义待 owner 确认 |
| LSU store | io_lsu_store_* 的 data(512)/mask(64)/addr(48)/id(6) | wrapper 边界保真；MQ-STORE-MERGE-DATA-PENDING 复现时保留 FAIL | store miss 内部队列由 DCache 承接 | 错误结果域未在 requirement 定义；写回阻塞细节待合同 |
| LSU atomics | io_lsu_atomics_* 的 amo_data/amo_cmp(128)/amo_mask(16)/word_idx(3)/block_lr | wrapper 边界保真与独立 AMO 模型比较 | DCache 内部 AMO 执行由 DCache 承接 | block_lr 语义待 owner 确认 |
| CMO 发起方 | io_cmoOpReq/Resp_* 的 opcode(3)/address(64)/denied/corrupt | wrapper 边界保真与 CMO/协议模型比较 | DCache 内部 CMO 执行由 DCache 承接 | opcode 与响应编码语义待 owner 确认 |
| L2 通道 0/1 | auto_client_nodes_out_0/1_* A/B/C/D/E | wrapper 通道选择、身份保持与协议边界保真 | Uncache/仲裁/flush/drain、第三条通道由 MemBlock 承接 | 通道选择位与 source/sink 语义待独立合同 |
| speculative miss fabric | auto_dcache_spec_fabric_source_out_* candidate/resolve | wrapper 36 端口改名透传 | fabric 消费者行为由 fabric 合同承接 | 空闲值、candidate 握手、resolve 无 ready 语义待 owner；旧 committed_* 输入当前不存在，列 open |
| prefetch/hint/WFI/agent | io_prefetch_*、io_l2_hint_*、io_l2_pf_store_only、io_pf_ctrl_*、io_sms_agt_evict_*、io_wfi_* | wrapper 直连与方向位宽 | prefetch 过滤与优先级由 DCache 内部/上游承接 | 过滤、hint 优先级、pf_ctrl/agent evict、wfiSafe 语义待 owner |
| LSU forward/wakeup/release | io_lsu_forward_*、io_lsu_loadWakeup_*、io_lsu_release_*、io_l1Miss、io_mshr_store_empty | wrapper 直连与身份保持 | 消费方合同由 LSU/DCache 承接 | forward 字段、mshrStData、wakeup/release 时机、l1Miss 定义待 owner |
| SRAM/bore | boreChildrenBd_bore_*（22）、sigFromSrams_bore_*（280） | 302 端口静态直连对账 | SRAM 宏动态协议由 SRAM 宏/DCache 内部 UT 承接 | SRAM 宏协议、读写时序与 bank 语义缺失，保持 open |
| perf | io_perf_0..41_value（各 6 位） | wrapper 两级寄存器静态结构 | DCache 内部 perf 计数源由 DCache 承接 | 公开事件到输出的总延迟、复位值、42 路事件语义待 owner |

## 事务与观察约定

- **握手**：LSU load（3 lane）、store、atomics 的请求通道、CMO req/resp、prefetch req、L2 A/C（valid 出、ready 入）、B/D（ready 出、valid 入）、E（ready 入、valid 出）、spec candidate（valid 出、ready 入）仅在 `posedge clock` 上 `valid && ready` 时记为接受或交付；请求在未接受前必须保持 payload。resolve、`io_error_*`、`io_lsu_loadWakeup_*`、`io_lsu_release_*`、`io_l1Miss`、`io_mshr_store_empty`、`io_pf_ctrl_*`、`io_sms_agt_evict_*`、`io_perf_*` 无 ready 握手，不得虚构握手义务。补充（按实际端口）：LSU load 响应仅有 `resp_bits_*` 输出、无 valid/ready 端口；store `main_pipe_hit_resp`/`replay_resp` 与 atomics `resp` 为 valid-only 事件（无 ready）；prefetch req 有 valid/ready 且无响应端口；不得为这些端口虚构握手。
- **单周期事件、保持电平与组合传播**：loadWakeup/release/resolve valid/error_valid 等为单周期事件或有效电平，按对应时钟沿观察；hint、pf_store_only、wfiReq/wfiSafe、pf_ctrl、sms_agt_evict、forward s2Resp 等为保持电平或组合直连，同拍观察其电平与方向位宽；`io_perf_*` 为两级 posedge clock 寄存器输出。
- **复位与时钟**：wrapper 只有一个 `clock` 与一个 `reset` 输入直连 DCache；DCache 侧复位为异步高有效。复位释放后的清扫周期数与生效沿待 owner 确认；清扫完成前不发起功能事务，不把未确认窗口算作通过。
- **上游角色**：单元测试代驱的 LSU、CMO 发起方、L2 下游、speculative fabric 与 SRAM sideband 只作为接口角色提供合法激励/响应；不把上游整机行为、测试 API 名或目录结构当成本层观察。
- **身份与粒度**：load/store/atomic 的请求 id、lqIdx、mshrId，L2 A/D 的 source(6)/sink(10)，以及字节 mask（load 16 位、store 64 位）都在输入侧建立并按身份/字节逐项结清；不得从返回标签倒推身份，不得用整体地址范围替代逐字节语义。
- **采样窗口**：在 `posedge clock` 后按握手沿或有效电平采样；比较使用独立 expected，不使用 DUT 内部 `_dcache_io_perf_*`、队列或阵列状态作为答案；有界窗口内检查无额外响应或未偿还项。

## 基础事务 API 与最小合法事务

基础事务 API 在 `ut_project/env/` 与 `ut_project/transactions.py` 内实现，后续基础 API 用例只调用环境事务方法，不直接写物理引脚、不在 Execution 内额外 `Step`，也不以 monitor 原始 recv 代替身份/完成账本。API 约定：

- **合法域与字段校验**：事务记录在构造时校验字段类型、位宽和已确认的合法域（load/store 的字节 mask 全 0 不属于合法域）；缺失字段、未知字段在事务构造或驱动边界立即报错，不默认补零、不静默忽略未知键。load cmd/instrtype/lqIdx、CMO opcode、L2 param/size/opcode 等 producer 编码尚无独立合同，当前只保证位宽合法，语义编码保留 open。
- **四个时刻分开记录**：`offered` 表示请求已提交驱动（valid 发出）；`accepted` 表示 `valid && ready` 握手沿已发生；`responded` 表示从该通道唯一 monitor 或同拍快照记录到响应；`completed` 表示调用方已用独立 expected 比较并关闭该身份。显式放弃用 `cancelled` + 非空 reason 记录；`finish()` 只检查账本与有界窗口，不自动补响应、不复位、不清空未偿项。
- **响应消费者唯一**：每个通道响应只由环境提供的一个 monitor/快照路径消费；`receive_response`/`record_response` 记录响应，`complete` 在合同要求响应时拒绝“未响应即完成”。load 响应无 valid/ready 端口，只允许通过同拍快照记录，其有效相位/计数判据保持 open。
- **独立 expected 不因模型阶段关闭而取消**：即使后续可选独立模型阶段关闭，基础 API 用例仍必须使用输入身份回显、握手不变量、协议性质或简单固定答案作为独立 expected；不得读取 DUT 实际输出反推 expected。

最小合法事务与独立判据（通道合同同时登记在 `env/api.py` 的 `CHANNEL_CONTRACTS`）：

| 通道 | 最小合法事务（构造器/字段） | 独立 expected / 终态判据 | 当前 open 项 |
|---|---|---|---|
| prefetch | `minimal_prefetch_request()`: paddr=0x1000, vaddr=0x1000, pf_source_value=0 | req `valid&&ready` 恰好接受一次；无响应义务；不得伪造握手 | prefetch 过滤/优先级/A/D 副作用语义待 owner |
| CMO req | `minimal_cmo_request()`: opcode=0, address=0x1000 | req 接受一次；resp `valid&&ready` 恰好一次；无错误注入时 denied=0/corrupt=0（注入时反映注入） | opcode/响应编码待 owner；需合法 L2 A/C 对端响应才完成 |
| load lane 0/1/2 | `minimal_load_request(lane=N)`: cmd=0, vaddr=0x1000, vaddr_dup=0x1000, mask=0xFF, instrtype=0, lqIdx=0, is128Req=0, kill=0, s1_paddr_dup_lsu/dcache=0x1000 | req `valid&&ready` 恰好接受一次；响应 bits 只能由同拍快照观察 | load resp 无 valid/ready 端口，响应有效相位/计数判据 open；s1_kill/s2_kill 与响应字段语义待 owner |
| store | `minimal_store_request()`: vaddr=0x1000, addr=0x1000, data=0, mask=0x1, id=1 | req 接受一次；hit_resp 或 replay_resp valid-only 事件恰好一次且 bits_id==1（输入身份回显）；最终字节由独立行模型核对 | hit/replay 无 ready；store 错误结果域与写回阻塞细节待 owner |
| atomics | `minimal_atomic_request()`: cmd=0, vaddr=0x1000, addr=0x1000, word_idx=0, amo_data=0, amo_mask=0x1, amo_cmp=0 | req 接受一次；resp_valid 事件恰好一次且 非错误标志为 0（请求无 id 端口，resp bits_id 来源/编码 open）；数据由独立 AMO 模型核对 | AMO 运算/block_lr 语义待 owner |
| L2 B probe | `minimal_l2_b_request()`: param=0, address=0x1000, data=0 | B `valid&&ready` 接受一次；C ProbeAck 每个 probe 恰好一次握手；E sink 属 MissEntry refill grantack finish，不由 probe 产生 | probe 生命周期/C/E 字段语义待 owner；probe 响应仅走 C monitor |
| L2 D refill | `minimal_l2_d_request()`: opcode=0, param=0, size=5, source=0, sink=0, denied=0, echo_isKeyword=0, data=0, corrupt=0 | 仅在观察到同通道 A Acquire 且 source/sink/address 匹配后合法；D `valid&&ready` 接受一次 | 独立发送 D 属越域探针；opcode/size/param 编码待 owner |
| 电平输入（hint/pf_store_only/wfi/spec ready/forward/bore/sram） | 完整字段映射，缺字段/未知字段立即报错 | 保持电平，无 ready 握手；不得虚构握手或额外寄存 | hint 优先级、wfiSafe、forward/mshrStData、SRAM 宏协议语义待 owner |
| reset/idle | `reset(assert_cycles=2, release_cycles=1)` 后保持合法空闲输入 | reset 释放后为 0；空闲时 A/C valid=0、l1Miss=0 等空闲不变量；无请求不得产生响应 | 复位生效沿与清扫周期数待 owner，未确认窗口不得判通过 |

## 类别 × 结果域矩阵

下表按类别汇总适用结果域；格内为场景 ID 与状态（`planned` 为计划、`gap` 为缺独立判据或观察、`na` 为当前合同不适用、`out-of-domain` 为出域）。机器可读的逐场景记录见下文 YAML `behavior_matrix`。

| 类别 | 正常完成 | 背压/重放 | denied/corrupt 错误 | 复位/空闲 | 静态结构/直连透传 | 已知缺陷/语义未确认 |
|---|---|---|---|---|---|---|
| E-STRUCT | planned：S-PORTMAP-EXT、S-PORTMAP-INST、S-CLOCK-RESET、S-BORE-SRAM-STRUCT | na：静态结构无时序背压维度 | na：结构检查不注入总线错误 | planned：S-RESET-IDLE | planned：S-ADDR-DOMAIN、S-RENAME-SPEC | gap：S-BASELINE-CONFLICT、S-BORE-SRAM-DYNAMIC、S-PERF-DYNAMIC；语义 gap 见对应场景 |
| E-LOAD | planned：S-LOAD-HIT-SINGLE、S-LOAD-HIT-PARALLEL、S-LOAD-HIT-PARTIAL-MASK | planned：S-LOAD-MISS-REFILL、S-LOAD-REFILL-BACKPRESSURE | planned：S-ERROR-DENIED、S-ERROR-CORRUPT（severity/errorSource 映射 gap） | na：由 S-RESET-IDLE 统一承接 | na：动态路径结构由 E-STRUCT 承接 | gap：s1_kill/s2_kill 与 load 响应语义待 owner |
| E-STORE | planned：S-STORE-HIT | planned：S-STORE-MISS-REPLAY | na：store 响应无独立 error 字段，R-STORE-PATH 未声明该结果域 | na：由 S-RESET-IDLE 统一承接 | na：动态路径结构由 E-STRUCT 承接 | planned：S-STORE-MERGE-PARTIAL（已知缺陷复现保留 FAIL） |
| E-ATOMIC | planned：S-ATOMIC-HIT | planned：S-ATOMIC-MISS-REFILL | planned：S-ERROR-DENIED、S-ERROR-CORRUPT | na：由 S-RESET-IDLE 统一承接 | na：动态路径结构由 E-STRUCT 承接 | gap：block_lr 语义待 owner |
| E-CMO | planned：S-CMO-NORMAL | planned：S-CMO-NORMAL（valid/ready 保持） | planned：S-CMO-DENIED-CORRUPT | na：由 S-RESET-IDLE 统一承接 | na：动态路径结构由 E-STRUCT 承接 | gap：opcode/响应编码语义待 owner |
| E-PROBE-EVICT | planned：S-PROBE-HIT、S-PROBE-MISS、S-VICTIM-DIRTY-EVICT、S-VICTIM-CLEAN-EVICT | planned：S-VICTIM-RELEASE-BLOCKED | gap：probe/release corrupt 错误语义未独立定义 | na：由 S-RESET-IDLE 统一承接 | na：动态路径结构由 E-STRUCT 承接 | gap：probe 生命周期/写回合同待 owner |
| E-ERROR | na：错误域不定义干净完成 | na：错误场景不定义重放 | planned：S-ERROR-DENIED、S-ERROR-CORRUPT | na：由 S-RESET-IDLE 统一承接 | na：动态错误域 | gap：severity/errorSource 映射与上报时序待 owner |
| E-DUAL-CH | planned：S-DUAL-CH0、S-DUAL-CH1 | planned：S-LOAD-REFILL-BACKPRESSURE 覆盖 A/D 背压 | na：R-DUAL-CHANNEL 未声明错误结果域 | planned：S-DUAL-CH0/CH1 覆盖另一通道空闲 | na：动态通道映射 | gap：通道选择位/source/sink 语义待 owner；out-of-domain：S-OOD-THIRD-CHANNEL |
| E-PREFETCH-WFI | planned：S-PREFETCH-REQ、S-PREFETCH-HINT-LEVEL、S-WFI-PATH | planned：S-PREFETCH-REQ（ready 背压） | na：无独立错误响应域 | na：由 S-RESET-IDLE 统一承接 | planned：静态方向位宽由对应场景与 E-STRUCT 承接 | gap：prefetch 过滤、hint 优先级、pf_ctrl/agent evict、wfiSafe 语义待 owner |
| E-LSU-SIDE | planned：S-LSU-FORWARD、S-LSU-EVENT | na：无 ready 握手，不定义背压 | na：无独立错误响应域 | na：由 S-RESET-IDLE 统一承接 | planned：静态方向位宽由对应场景与 E-STRUCT 承接 | gap：forward 字段、mshrStData、wakeup/release 时机、l1Miss 定义待 owner |
| E-PERF | na：perf 输出不是事务完成域 | na：无背压握手 | na：无错误响应域 | gap：S-PERF-DYNAMIC（复位值未确认） | planned：S-PERF-STRUCT | gap：公开事件总延迟与 42 路事件语义待 owner |
| E-RESET-IDLE | na：复位/空闲不是事务完成域 | na：无背压握手 | na：无错误响应域 | planned：S-RESET-IDLE；gap：S-RESET-SCRUB-FIRST-LOAD | planned：S-CLOCK-RESET | gap：清扫周期数与复位生效沿待 owner |

## 大空间定向与抽样理由

- 地址与数据空间很大：LSU vaddr 为 50 位、store data 为 512 位、store mask 为 64 位、L2 data 为 256 位，不可能做全笛卡尔积。本规格按等价类选择能区分正确与代表性错误规则的定向边界，后续随机只作为大空间补充。
- 定向维度：字节 mask（单字节、首/末字节、跨字、全 1；全 0 或非法组合不进入合法域）、3 条 load lane 并行、冷/热行、通道 0/1、probe 命中/未命中、dirty/clean victim、Release 背压与 ReleaseAck 恢复、denied/corrupt 注入、同一 cache line 两笔部分 store。
- 数据与身份抽样：数据字节模式覆盖 0x00/0xFF/0x55/0xAA/递增序列；地址覆盖低 6 位 offset 与高位边界；source/sink/id/mshrId 使用可区分且不冲突的代表值，逐身份对账。抽样不宣称穷举所有位模式。
- 结构检查对 857 个对外端口、857 条实例连接和 302 个 bore/SRAM 端口做全量静态穷举，不抽样；动态 SRAM 宏行为因缺合同保持 deferred。

## 场景与结果矩阵

```yaml
kind: verification
dut: DCacheWrapper
behavior_matrix:
- scenario: S-PORTMAP-EXT
  outcome: 静态结构/端口配对
  status: planned
- scenario: S-PORTMAP-EXT
  outcome: 动态时序/背压
  status: na
  reason: 静态端口声明解析不涉及时钟与握手背压，动态路径由 load/store 等场景承接
- scenario: S-PORTMAP-INST
  outcome: 静态结构/连接配对
  status: planned
- scenario: S-BASELINE-CONFLICT
  outcome: 版本差异/权威基线未确认
  status: gap
  reason: 旧文档 861 端口/53 改名/committed 与当前 RTL 差异未获 owner 权威基线确认；需用户提供权威版本后关闭
- scenario: S-ADDR-DOMAIN
  outcome: 字段域/同拍地址观察
  status: planned
- scenario: S-ADDR-DOMAIN
  outcome: user_vaddr/user_alias/paddr 协议语义
  status: gap
  reason: MissEntry.sv 赋值仅作 characterization，协议语义与高位约定待 owner 确认
- scenario: S-RENAME-SPEC
  outcome: 直连透传/握手时序
  status: planned
- scenario: S-RENAME-SPEC
  outcome: 空闲值与 candidate 握手语义
  status: gap
  reason: 空闲值、candidate 握手与 resolve 仅输出语义待 owner 确认；当前 RTL 无 committed 输入
- scenario: S-CLOCK-RESET
  outcome: 静态结构/时钟复位边界
  status: planned
- scenario: S-CLOCK-RESET
  outcome: 动态事务完成
  status: na
  reason: 静态时钟/复位结构检查不驱动事务，动态行为由 load/store 等场景承接
- scenario: S-BORE-SRAM-STRUCT
  outcome: 静态结构/302 端口直连
  status: planned
- scenario: S-BORE-SRAM-DYNAMIC
  outcome: 动态 SRAM 宏协议/时序
  status: gap
  reason: SRAM/bore 宏协议、读写时序与 bank 语义缺独立合同，端口直连不能替代动态证明
- scenario: S-LOAD-HIT-SINGLE
  outcome: 正常完成
  status: planned
- scenario: S-LOAD-HIT-PARALLEL
  outcome: 同拍并行/多 lane 正常完成
  status: planned
- scenario: S-LOAD-HIT-PARTIAL-MASK
  outcome: 边界 mask/正常完成
  status: planned
- scenario: S-LOAD-MISS-REFILL
  outcome: miss→refill 重放
  status: planned
- scenario: S-LOAD-REFILL-BACKPRESSURE
  outcome: 背压/重放
  status: planned
- scenario: S-STORE-HIT
  outcome: 正常完成
  status: planned
- scenario: S-STORE-MISS-REPLAY
  outcome: miss→replay
  status: planned
- scenario: S-STORE-MERGE-PARTIAL
  outcome: 已知缺陷复现/字节合并
  status: planned
- scenario: S-ATOMIC-HIT
  outcome: 正常完成
  status: planned
- scenario: S-ATOMIC-MISS-REFILL
  outcome: miss→refill
  status: planned
- scenario: S-CMO-NORMAL
  outcome: 正常完成
  status: planned
- scenario: S-CMO-DENIED-CORRUPT
  outcome: 错误响应 denied/corrupt
  status: planned
- scenario: S-PROBE-HIT
  outcome: 命中 probe ack
  status: planned
- scenario: S-PROBE-MISS
  outcome: 未命中 probe ack
  status: planned
- scenario: S-VICTIM-DIRTY-EVICT
  outcome: dirty 写回
  status: planned
- scenario: S-VICTIM-CLEAN-EVICT
  outcome: clean 写回
  status: planned
- scenario: S-VICTIM-RELEASE-BLOCKED
  outcome: 背压/阻塞恢复
  status: planned
- scenario: S-ERROR-DENIED
  outcome: 错误响应 denied
  status: planned
- scenario: S-ERROR-DENIED
  outcome: severity/errorSource 映射
  status: gap
  reason: severity 与 errorSource 映射及上报时序缺独立错误合同
- scenario: S-ERROR-CORRUPT
  outcome: 错误响应 corrupt
  status: planned
- scenario: S-ERROR-CORRUPT
  outcome: severity/errorSource 映射
  status: gap
  reason: severity 与 errorSource 映射及上报时序缺独立错误合同
- scenario: S-DUAL-CH0
  outcome: 通道 0 选择/身份保持
  status: planned
- scenario: S-DUAL-CH1
  outcome: 通道 1 选择/身份保持
  status: planned
- scenario: S-OOD-THIRD-CHANNEL
  outcome: 第三条 L2 通道/仲裁
  status: out-of-domain
  reason: DCacheWrapper 只有两条 L2 通道；第三条通道与 Uncache/仲裁/flush/drain 由 MemBlock 或对应子块承接
- scenario: S-PREFETCH-REQ
  outcome: 握手接受/背压
  status: planned
- scenario: S-PREFETCH-HINT-LEVEL
  outcome: 保持电平直连
  status: planned
- scenario: S-PREFETCH-HINT-LEVEL
  outcome: hint 优先级/prefetch 过滤/pf_ctrl 语义
  status: gap
  reason: prefetch 过滤、hint 优先级与 pf_ctrl/agent evict 语义待 owner 合同确认
- scenario: S-WFI-PATH
  outcome: 保持电平直连
  status: planned
- scenario: S-WFI-PATH
  outcome: wfiSafe 安全判定语义
  status: gap
  reason: wfiReq/wfiSafe 安全判定窗口与语义待 owner 合同确认
- scenario: S-LSU-FORWARD
  outcome: 直连透传/身份保持
  status: planned
- scenario: S-LSU-FORWARD
  outcome: forward 字段与 mshrStData 语义
  status: gap
  reason: forward 字段与 mshrStData 消费方语义待 owner 合同确认
- scenario: S-LSU-EVENT
  outcome: 直连透传/事件身份
  status: planned
- scenario: S-LSU-EVENT
  outcome: wakeup/release 时机与 l1Miss 定义
  status: gap
  reason: wakeup/release 时机与 l1Miss/mshr_store_empty 定义待 owner 合同确认
- scenario: S-PERF-STRUCT
  outcome: 静态结构/两级寄存
  status: planned
- scenario: S-PERF-DYNAMIC
  outcome: 动态延迟/复位值
  status: gap
  reason: 公开事件到输出的总延迟与复位值缺独立合同；内部 perf 源不可观察
- scenario: S-RESET-IDLE
  outcome: 复位/空闲边界
  status: planned
- scenario: S-RESET-IDLE
  outcome: 清扫周期数与复位生效沿
  status: gap
  reason: 复位生效沿与清扫周期数未独立确认，未确认窗口不能判通过
- scenario: S-RESET-SCRUB-FIRST-LOAD
  outcome: 清扫后首个 load
  status: gap
  reason: 清扫周期数与首个 load 允许时机未独立确认
scenarios:
- id: S-PORTMAP-EXT
  requirement: R-PORTMAP-EXTERNAL
  stimulus: 静态解析工作区 DCacheWrapper/DCacheWrapper.sv 与 DCache.sv 的模块端口声明；按 36 个 auto_spec_fabric_source_out_* → auto_dcache_spec_fabric_source_out_*
    改名映射配对；不驱动时钟或引脚。
  expected: DCacheWrapper 对外端口 857 个 = 437 输入 + 420 输出，名称/方向/位宽与唯一 DCache 实例的 857 个端口一一对应；42 个 io_perf_N_value 均为 6 位输出，36
    个改名端口配对无缺漏。
  oracle: 独立端口声明解析器对两份模块文本逐项配对；DCacheWrapper.sv 与 DCache.sv 端口文本（inferred，待 owner 确认封装边界）
  completion: 857 个端口全部配对并输出可审计计数；差异数为 0 或逐项登记为 open。
  status: active
- id: S-PORTMAP-INST
  requirement: R-PORTMAP-INSTANCE
  stimulus: 静态解析 DCacheWrapper.sv 中唯一实例 DCache dcache 的 857 条端口连接文本，不运行仿真。
  expected: 连接总数 857 = 779 identity + 36 rename（3 candidate + 3 resolve）+ 42 perf 内部 wire（_dcache_io_perf_N_value 经两级寄存器到
    io_perf_N_value）；重复连接 0、悬空连接 0。
  oracle: 独立连接文本解析器与端口集合双向对账；DCacheWrapper.sv 实例化文本（inferred）
  completion: 连接集合与对外端口集合双向结清，每端口恰连接一次；差异逐项登记。
  status: active
- id: S-BASELINE-CONFLICT
  requirement: R-BASELINE-CONFLICT
  stimulus: 对比既有分析文档 design__functional-points-dcache-wrapper.md / verification__dcache-wrapper-20261025.md 的 WFP-001/002/003
    记录与当前 RTL 端口、改名组、cacheCtrlOpt/committed 端口存在性及 bore/SRAM 端口数量；不驱动事务。
  expected: 记录 861 vs 857 端口、53 vs 36 改名、cacheCtrlOpt→uncache 与 committed_* 在当前 RTL 不存在、新增 302 个 bore/SRAM 直连端口；权威基线未确认前不定义通过判据。
  oracle: 尚无独立权威基线；当前仅有既有分析文档与 RTL 的差异对照（open）
  completion: 形成差异清单和 owner 确认问题；确认权威基线前该场景保持 deferred，不计入通过。
  status: deferred
  reason: 缺少用户/设计 owner 确认的权威基线及 cache-control/committed 入口归属；需提供权威版本后才能定义独立 expected。
- id: S-ADDR-DOMAIN
  requirement: R-ADDR-DOMAIN
  stimulus: 在合法复位/清扫后由 LSU 发起 50 位 vaddr 的 load/store/prefetch/spec 请求，并在 L2 A 通道与请求同拍观察 address/user_vaddr/user_alias；地址包含非零低
    6 位 offset 与高位边界值，保持 valid/ready 握手至接受。
  expected: LSU/prefetch/spec 端口保持 50 位 vaddr；A 通道 address 为 48 位 paddr、user_vaddr 44 位等于 vaddr[49:6]、user_alias 2 位；不得跨域静默截断。字段协议语义待
    owner 确认。
  oracle: 端口字段位宽定义 + 独立地址算术（vaddr>>6 取 44 位）；MissEntry.sv 赋值仅作 characterization，不作为独立协议依据（inferred/open）
  completion: 静态位段对账完成并留存请求/A 通道同拍快照；user_vaddr/user_alias/paddr 协议语义未确认部分保持 gap。
  status: active
- id: S-RENAME-SPEC
  requirement: R-RENAME-SPEC
  stimulus: 合法复位/清扫后由 LSU load miss 等合法请求触发 DCache speculative fabric；外部按协议驱动 auto_dcache_spec_fabric_source_out_candidate_{0..2}_ready，在
    valid 时观察 candidate 的 vaddr/paddr/grow/id/alias/prefetch/channel 与 resolve 的 valid/id/commit；覆盖空闲、candidate 产生与 resolve
    三类窗口。
  expected: 36 个改名端口与 DCache 实例对应端口同拍组合直连，不额外寄存、不改写；resolve 无 ready 输入且当前 RTL 无 committed 输入；空闲值/candidate 握手语义待 owner 确认。
  oracle: 静态改名映射表（auto_spec_fabric_source_out_* → auto_dcache_spec_fabric_source_out_*）+ 独立 fabric 事务模型；空闲值与握手语义 open
  completion: 空闲/candidate/resolve 三类样本均有同拍快照且无额外延迟；未确认空闲值与握手语义在矩阵中保持 gap。
  status: active
- id: S-CLOCK-RESET
  requirement: R-CLOCK-RESET
  stimulus: 静态检查 DCacheWrapper 模块端口、DCache 实例连接与全部 always 块；不驱动时钟。
  expected: 仅 1 个 clock 与 1 个 reset（各 1 位输入）直连 DCache 实例；42 个 perf 两级寄存器由 posedge clock 驱动且无 reset 分支；sigFromSrams_bore_*
    的 aux_clk/aux_ckbp/cgen 为 SRAM sideband 输入直连，不驱动 wrapper 逻辑；不虚构其他时钟域。
  oracle: 独立静态文本/always 块解析；DCacheWrapper.sv 端口与寄存器结构（inferred）
  completion: 全部端口、实例连接与 always 块核对完成，差异为 0 或逐项登记。
  status: active
- id: S-BORE-SRAM-STRUCT
  requirement: R-BORE-SRAM
  stimulus: 静态提取 22 个 boreChildrenBd_bore_*（18 入/4 出）与 280 个 sigFromSrams_bore_*（全输入）的方向、位宽和 wrapper/DCache 两侧直连关系。
  expected: 302 个端口全部同名直连、方向与位宽一致、wrapper 不修改其值；SRAM 宏协议与动态时序不在本场景判据内。
  oracle: 独立端口解析与连接对账；DCacheWrapper.sv 端口/实例文本（inferred）
  completion: 302 端口对账完成；动态 SRAM 行为保持 open。
  status: active
- id: S-BORE-SRAM-DYNAMIC
  requirement: R-BORE-SRAM
  stimulus: 在合法 SRAM/bore 输入激励下运行存储访问，观察 boreChildrenBd_bore_* req/ack/writeen/readen/be/addr/indata/outdata 与 sigFromSrams_bore_*
    sideband 时序。
  expected: 需独立 SRAM/bore 宏接口合同定义读写时序、bank 语义与 ack 关系；当前无独立合同，不能定义正确 expected。
  oracle: 尚无独立 SRAM/bore 合同（open）
  completion: owner 提供宏接口合同后补定向比较；在此之前保持 deferred。
  status: deferred
  reason: SRAM 宏协议、读写时序和 bank 语义缺失独立合同；端口直连不能替代动态行为证明。
- id: S-LOAD-HIT-SINGLE
  requirement: R-LOAD-HIT
  stimulus: 合法复位/清扫并预热目标行后，LSU 在 io_lsu_load_0_req_valid=1 且 io_lsu_load_0_req_ready=1 的上升沿送单条 load（含 vaddr/mask/cmd/lqIdx）；load resp 仅输出 bits 字段、无 valid/ready 端口，响应有效窗口/相位未独立确认（open），不得虚构 resp 握手；不并发其他 lane。
  expected: 返回的 128 位 resp_bits_data 与独立内存行模型对应字节一致，resp_bits_miss=0、handled/mshr_id/meta 等响应字段符合模型；响应恰好一次且无额外响应的判据在 owner 确认响应有效窗口后适用，当前响应相位/计数判据保持 open，不得以无握手端口推断 PASS。
  oracle: 独立内存行模型（按字节记录 store/refill 历史）与 load 语义；不读取 DUT 内部状态（inferred）
  completion: 请求接受后在有界窗口内收到并按请求身份结清一次响应；随后检查无未偿还 load。
  status: active
- id: S-LOAD-HIT-PARALLEL
  requirement: R-LOAD-HIT
  stimulus: 同一拍或相邻拍由 LSU 同时向 io_lsu_load_0/1/2_req 发起 3 条不同 vaddr/mask 的合法命中 load；各 lane 独立 req valid/ready 握手，逐 lane 在 req 握手与同拍快照采样 resp bits；resp 无 valid/ready 端口（open）。
  expected: 3 条请求各自返回与独立内存行模型一致的 128 位数据与响应字段；同拍多 lane 先采样后记账，无串 lane 数据、无丢失或重复响应。
  oracle: 独立内存行模型 + 每 lane 请求身份队列（inferred）
  completion: 3 个请求身份逐 lane 全部结清；有界窗口内无额外响应。
  status: active
- id: S-LOAD-HIT-PARTIAL-MASK
  requirement: R-LOAD-HIT
  stimulus: 预热一行后，LSU 送 mask 非全 1（含单字节、跨字、首/末字节边界）的合法 load 请求，按 req valid/ready 握手与同拍快照采样 resp bits；resp 无 valid/ready 端口（open）。
  expected: resp_bits_data 中由 mask 选中的字节与内存行模型一致，未选中字节按独立 load 语义处理（不污染其他字节）；响应字段与请求身份一致。
  oracle: 独立内存行模型 + 字节 mask 语义（inferred）
  completion: 每个边界 mask 请求各收到一次响应并逐字节比较；无未结清请求。
  status: active
- id: S-LOAD-MISS-REFILL
  requirement: R-LOAD-MISS-REFILL
  stimulus: 复位/清扫后 LSU 发冷 miss load（目标行不在缓存），观察 wrapper 在选定 L2 通道 auto_client_nodes_out_{0,1}_a_valid/ready 的 Acquire 握手，再在
    d_valid/ready 送合法 refill 数据；load resp 无 valid/ready 端口，在重放窗口按同拍快照采样 resp bits，响应有效相位待 owner 确认（open）。
  expected: A 通道发出与 miss 地址/身份对应的 Acquire，D refill 数据进入缓存后 load 返回与独立内存行模型一致的 128 位数据；允许中间背压与重放；响应相位/计数判据 open，不得虚构握手或据此宣称不丢失/不重复响应。
  oracle: 独立内存行模型 + 独立 TileLink A/D 事务合同（inferred）
  completion: 每个已接受 miss 请求最终完成重放并结清；refill 后数据与模型一致；无额外响应。
  status: active
- id: S-LOAD-REFILL-BACKPRESSURE
  requirement: R-LOAD-MISS-REFILL
  stimulus: 冷 miss load 后，在 A 通道 ready=0 与 D 通道 valid 延迟/背压组合下保持请求，随后释放 ready 完成 refill 与重放；覆盖 D 数据分拍到达。
  expected: 请求在未接受前保持；refill 完成后重放数据仍与独立模型一致，响应身份不串、不丢失、不重复（load resp 无 valid/ready 端口，响应相位/计数判据 open）；背压期间不提前消费。
  oracle: 独立内存行模型 + valid/ready 握手不变量（inferred）
  completion: 背压释放后请求完成并结清（req 与 A/D 握手可核；load resp 相位 open）；有界窗口内无额外响应或未偿还项的判据待 owner 确认。
  status: active
- id: S-STORE-HIT
  requirement: R-STORE-PATH
  stimulus: 预热目标行后，LSU 在 io_lsu_store_req_valid/ready 握手沿送合法 store（vaddr/addr/data 512 位/mask 64 位/id 6 位），在 main_pipe_hit_resp_valid
    与 bits_id 观察 hit 响应。
  expected: hit_resp 的 id 与请求 id 一致且恰好一次；独立内存行模型按 mask 更新字节后的行内容与后续 load 一致。
  oracle: 独立内存行模型 + 字节 mask 语义（inferred）
  completion: store 请求被接受并按 id 收到 hit 响应结清；后续读回与模型一致。
  status: active
- id: S-STORE-MISS-REPLAY
  requirement: R-STORE-PATH
  stimulus: 对冷行发合法 store，观察 A/D/C 通道事务与 replay_resp_valid/bits_id；L2 按协议提供 refill/写回响应。
  expected: store miss 经 A/D/C 通道完成并返回与请求 id 匹配的 replay_resp；最终内存行字节与独立模型一致，无重复或丢失。
  oracle: 独立内存行模型 + 独立 TileLink 事务模型（inferred）
  completion: 每个 store 请求按 id 收到 hit 或 replay 响应并结清；最终行内容与模型一致。
  status: active
- id: S-STORE-MERGE-PARTIAL
  requirement: R-STORE-PATH
  stimulus: 对同一 cache line 连续发两笔不同字节掩码的合法部分 store（第一笔后第二笔部分合并），再发 load 读回整行。
  expected: 独立内存行模型要求第二笔仅修改其 mask 覆盖字节且保留第一笔已写字节；若 DUT 出现已知 MQ-STORE-MERGE-DATA-PENDING 丢字节则保留严格 FAIL 并归因，不改为 PASS。
  oracle: 独立内存行模型逐字节合并（inferred）；已知缺陷来自既有文档，仅作归因线索
  completion: 两笔 store 均按 id 结清，读回整行逐字节比较；差异保留 FAIL 证据。
  status: active
- id: S-ATOMIC-HIT
  requirement: R-ATOMIC-PATH
  stimulus: 预热目标字后，LSU 在 io_lsu_atomics_req_valid/ready 握手沿送合法 AMO（cmd/word_idx/amo_data/amo_mask/amo_cmp），在 io_lsu_atomics_resp_valid
    与 bits_data/id 观察响应，并观察 block_lr。
  expected: resp_bits_data 等于独立 AMO 模型（swap/add 等按 cmd 与 mask 计算）的结果，resp_bits_id 与请求一致，resp_bits_miss/replay/error 与场景一致；block_lr
    仅按协议观察，不虚构 ready 握手。
  oracle: 独立 AMO 算术模型（按 cmd/mask/word_idx 计算）+ 内存行模型（inferred）
  completion: 每个 atomic 请求收到一次响应并结清；数据与独立模型一致。
  status: active
- id: S-ATOMIC-MISS-REFILL
  requirement: R-ATOMIC-PATH
  stimulus: 对冷行发合法 atomic 请求，经对应 L2 通道完成 Acquire 与 D refill，再观察 atomic resp 与 A/D 通道握手。
  expected: miss/refill 完成后返回的 128 位结果与独立 AMO 模型一致；A/D 事务与请求地址/身份对应；允许背压，最终完成。
  oracle: 独立 AMO 模型 + 独立 TileLink 合同（inferred）
  completion: miss 请求最终完成并结清，数据与模型一致，无额外响应。
  status: active
- id: S-CMO-NORMAL
  requirement: R-CMO-PATH
  stimulus: 在合法复位/清扫后，CMO 发起方在 io_cmoOpReq_valid/ready 握手沿送 clean/flush/inval（opcode 3 位、address 64 位），在 io_cmoOpResp_valid/ready
    握手沿接收响应，并观察 A/C 通道事务。
  expected: 请求在未接受前保持；对应 opcode/address 产生协议允许的 A/C 事务；io_cmoOpResp 的 denied/corrupt 与场景注入一致；响应恰好一次。
  oracle: 独立 CMO/协议模型（inferred，opcode 与响应编码待 owner 确认）
  completion: 每个 CMO 请求收到响应并结清；A/C 事务与模型一致。
  status: active
- id: S-CMO-DENIED-CORRUPT
  requirement: R-CMO-PATH
  stimulus: CMO clean/flush/inval 请求过程中由 L2 返回 denied 或 corrupt 标志，在 io_cmoOpResp 握手沿观察 bits_denied/bits_corrupt。
  expected: io_cmoOpResp 的 denied/corrupt 位如实反映注入的 L2 响应错误，响应仍恰好一次；不因错误丢失请求或重复响应。
  oracle: 独立协议错误模型（注入错误与消费结果对应）（inferred）
  completion: denied 与 corrupt 两个分支各完成一次请求/响应结清并比对错误位。
  status: active
- id: S-PROBE-HIT
  requirement: R-PROBE-ACK
  stimulus: 先由合法 load 将目标行装入缓存，随后下游在 auto_client_nodes_out_0_b_valid/ready 握手沿送合法 B 通道 probe（param/address/data），并在 c_valid/ready
    握手沿接收 ProbeAck。
  expected: 对命中行返回协议规定的 C 通道 ProbeAck（opcode/param/size/source/address/data/corrupt）；ProbeAck 未被接受前不提前消费或改写；每个
    probe 恰好一次 ack；E sink 不由 probe 产生。
  oracle: 独立 TileLink probe 生命周期合同 + 已缓存行数据模型（inferred）
  completion: probe 收到完整 C ProbeAck 响应并结清；无额外 ack。
  status: active
- id: S-PROBE-MISS
  requirement: R-PROBE-ACK
  stimulus: 对未缓存行送合法 B 通道 probe，观察 C 通道 ProbeAck（无数据/按协议）；可与命中 probe 交错发送。
  expected: 未命中行按独立 TileLink 合同返回对应 C ProbeAck；命中/未命中交错时响应身份与顺序不串、不丢失；E sink 不由 probe 产生。
  oracle: 独立 TileLink probe 合同（inferred）
  completion: 每个 probe 完成 ack 结清；有界窗口内无额外 ack。
  status: active
- id: S-VICTIM-DIRTY-EVICT
  requirement: R-VICTIM-EVICT
  stimulus: 使含 dirty 数据的行被替换（例如冲突地址/容量压力下装入新行），观察 C 通道 c_valid/ready 上 Release(Data) 的 opcode/param/size/source/address/data/corrupt
    握手。
  expected: Release 数据/地址与独立行模型中的 dirty 行内容一致；Release 被接受前不提前消费或改写；写回后阻塞解除。
  oracle: 独立内存行模型 + 独立 TileLink Release 合同（inferred）
  completion: victim 写回完成并结清；后续同 block 事务可继续；无额外 Release。
  status: active
- id: S-VICTIM-CLEAN-EVICT
  requirement: R-VICTIM-EVICT
  stimulus: 使 clean 行被替换，观察 C 通道 Release(无数据) 事务与握手字段。
  expected: clean victim 按协议发出不含数据（或按合同字段）的 Release，地址/source 与 victim 身份一致；不错误携带 dirty 数据。
  oracle: 独立内存行模型 + TileLink Release 合同（inferred）
  completion: clean victim 事务完成并结清；后续事务继续。
  status: active
- id: S-VICTIM-RELEASE-BLOCKED
  requirement: R-VICTIM-EVICT
  stimulus: 在 dirty victim 发出 Release 时令 c_ready=0 保持多拍，同时尝试访问同一 block；随后释放 c_ready 并返回 ReleaseAck，再发同 block 请求。
  expected: Release 未被接受时保持字段不变且不提前消费；阻塞期间同 block 请求按写回阻塞合同被拒/等待；ReleaseAck 后阻塞解除，后续同 block 事务成功且数据与模型一致。
  oracle: 独立 TileLink 写回阻塞合同 + 行模型（inferred）
  completion: 观察阻塞拒绝、Release 接受与 ReleaseAck 恢复全过程；最终事务结清。
  status: active
- id: S-ERROR-DENIED
  requirement: R-ERROR-PROP
  stimulus: 在合法 refill 响应（D 通道）中置 d_bits_denied=1 注入 denied 错误，观察 io_error_valid/errorPaddr/severity/errorSource 及 load/atomic
    响应 tl_error_delayed_tl_denied 或 tl_error_tl_denied。
  expected: 在约定响应窗口内观察到 io_error_valid，errorPaddr 与请求/refill 的 48 位物理地址一致，对应 LSU 响应 denied 位为 1；severity/errorSource 映射待 owner
    合同，不臆造数值。
  oracle: 独立协议错误模型 + 请求地址历史（inferred）；severity/errorSource 映射 open
  completion: 每个注入 denied 在 io_error 与响应错误位被观察到并结清；未确认映射保持 gap。
  status: active
- id: S-ERROR-CORRUPT
  requirement: R-ERROR-PROP
  stimulus: 在合法 refill 响应中置 d_bits_corrupt=1 注入 corrupt 错误，观察 io_error_* 与响应 tl_error_tl_corrupt 位。
  expected: 在响应窗口内 io_error_valid 可见且 errorPaddr 与请求地址一致，对应响应 corrupt 位为 1；severity/errorSource 映射待合同。
  oracle: 独立协议错误模型（inferred）；severity/errorSource 映射 open
  completion: 注入 corrupt 在 io_error 与响应错误位被观察到并结清；未确认映射保持 gap。
  status: active
- id: S-DUAL-CH0
  requirement: R-DUAL-CHANNEL
  stimulus: 对映射到通道 0 的地址发起合法冷 miss load，观察 auto_client_nodes_out_0_* 的 A/D 握手与字段，同时监视 auto_client_nodes_out_1_*。
  expected: 仅通道 0 出现与请求对应的 A/D 事务，source(6)/sink(10) 与请求身份原样保持；通道 1 在无请求时保持空闲（valid=0）；wrapper 不重排/不缓冲。
  oracle: 独立通道映射模型（地址选择位待 owner 确认）+ TileLink 身份保持不变量（inferred）
  completion: 通道 0 完成 refill 与 load 结清；通道 1 无非法活动；请求身份逐项保持。
  status: active
- id: S-DUAL-CH1
  requirement: R-DUAL-CHANNEL
  stimulus: 对映射到通道 1 的地址发起合法冷 miss load，观察 auto_client_nodes_out_1_* 的 A/D 握手与字段，同时监视 auto_client_nodes_out_0_*。
  expected: 仅通道 1 出现与请求对应的 A/D 事务，source/sink 保持；通道 0 空闲；无重排/缓冲。
  oracle: 独立通道映射模型（inferred）
  completion: 通道 1 完成 refill 与 load 结清；通道 0 无非法活动。
  status: active
- id: S-OOD-THIRD-CHANNEL
  requirement: R-DUAL-CHANNEL
  stimulus: 不施加激励；检查 DCacheWrapper 模块无第三条 L2 通道或 Uncache/仲裁/flush/drain 状态机。
  expected: 第三条 L2 通道及仲裁/flush/drain 不属于 DCacheWrapper 边界，由 MemBlock 或对应子块承接，本层不定义行为判据。
  oracle: 设计责任边界（DCacheWrapper.sv 无相应实例/端口）
  completion: 登记为出域项；不产生本层通过信用。
  status: out-of-domain
  reason: DCacheWrapper 只含两条 L2 通道；Uncache/DCache 仲裁、flush/drain、CSR/中断和第三条通道由 MemBlock 或对应子块承接，不属于本 DUT 验证范围。
- id: S-PREFETCH-REQ
  requirement: R-PREFETCH-HINT
  stimulus: 合法复位/清扫后，上游在 io_prefetch_req_valid=1 且 bits_paddr/bits_vaddr/bits_pf_source_value 有效时向 wrapper 送 prefetch 请求；下游观察
    io_prefetch_req_ready 的握手，并覆盖 ready=0 背压多拍与 ready=1 接受。
  expected: 请求在 io_prefetch_req_valid&&io_prefetch_req_ready 上升沿记为接受；wrapper 不额外寄存、不改变 valid/ready 时序与 payload；背压期间 payload
    保持；接受后按协议可观察对应 A/D 事务。
  oracle: 独立 valid/ready 握手合同 + 端口直连映射（inferred）
  completion: 背压与接受样本各记录握手沿与 payload；请求按协议完成；无虚构无 ready 端口的握手。
  status: active
- id: S-PREFETCH-HINT-LEVEL
  requirement: R-PREFETCH-HINT
  stimulus: 在合法复位/清扫后驱动 io_l2_hint_0/1_{valid,bits_sourceId} 与 io_l2_pf_store_only 电平，并观察输出 io_pf_ctrl_0/1_{enable,confidence}、io_sms_agt_evict_req_{valid,bits_vaddr}
    及 A/D 通道事务；覆盖有效/无效与多拍保持。
  expected: hint/pf_store_only 为保持电平输入、pf_ctrl/sms_agt_evict 为保持电平输出，均无 ready 握手；wrapper 不额外寄存或改写方向位宽；prefetch 过滤、hint 优先级、pf_ctrl/agent
    evict 语义待 owner 确认。
  oracle: 端口直连映射 + 独立输入/输出电平观察（inferred）；优先级/过滤语义 open
  completion: 记录各输入组合下的同拍/保持输出样本；无虚构握手；未确认语义保持 gap。
  status: active
- id: S-WFI-PATH
  requirement: R-WFI-PATH
  stimulus: 在合法复位/清扫后驱动 io_wfi_wfiReq 为 0/1 并保持，观察 io_wfi_wfiSafe 与 LSU 空闲状态；覆盖请求上升、保持与撤销。
  expected: io_wfi_wfiReq 为组合直连输入、io_wfi_wfiSafe 为组合直连输出，二者无 ready 握手；wrapper 不额外寄存；wfiSafe 安全判定窗口与语义待 owner 合同确认。
  oracle: 端口直连映射 + 独立电平观察（inferred）；wfiSafe 语义 open
  completion: 记录 wfiReq 各状态对应的 wfiSafe 同拍值；无虚构握手；未确认语义保持 gap。
  status: active
- id: S-LSU-FORWARD
  requirement: R-LSU-FORWARD
  stimulus: 在合法 load/store miss 与 mshr 生命周期中，由上游驱动 io_lsu_forward_D_{0..2}_{0,1}_s0Req_{valid,bits_mshrId}、s1Req_paddr 与 mshr_0..2、mshrStData_0..2
    对应输入，观察 wrapper 的 s2Resp_{valid,forwardData_0..15,forwardMask_0..15,denied,corrupt} 等输出。
  expected: 252 个 forward 端口直连透传、不额外寄存或改写请求/响应字段与 mshrId 身份；s2Resp 输出与对应 mshr 身份在同一拍可观察；forward 字段与 mshrStData 语义待 owner 消费方合同确认。
  oracle: 端口直连映射 + 独立 mshr 身份跟踪（inferred）；字段语义 open
  completion: 静态方向位宽对账完成；动态请求/响应样本逐 mshrId 比对；未确认语义保持 gap。
  status: active
- id: S-LSU-EVENT
  requirement: R-LSU-EVENT
  stimulus: 在合法 load/store miss 与 mshr 生命周期中，观察 io_lsu_loadWakeup_0/1_{valid,bits_mshrId}、io_lsu_release_{valid,bits_paddr}、io_l1Miss、io_mshr_store_empty
    输出与对应请求/A-D 事务的同拍关系。
  expected: 上述事件/电平端口由 DCache 直连透传到 wrapper 输出，不额外寄存或改写 mshrId/paddr 身份；wakeup/release/l1Miss/mshr_store_empty 无 ready 握手，不虚构握手义务；时机与定义待
    owner 确认。
  oracle: 端口直连映射 + 独立 mshr/地址身份跟踪（inferred）；时机定义 open
  completion: 静态对账完成；动态样本记录事件值、身份与同拍关系；未确认语义保持 gap。
  status: active
- id: S-PERF-STRUCT
  requirement: R-PERF-LATENCY
  stimulus: 静态检查 DCacheWrapper.sv 中 42 组 io_perf_N_value 两级 posedge clock 寄存器（声明 948-1031、always 1032-1117、输出 2080-2121）及与
    DCache 实例 .io_perf_N_value(_dcache_io_perf_N_value) 的连接。
  expected: 42 路各 6 位，内部 wire 经两级 posedge clock 寄存器到 io_perf_N_value；两级寄存器无 reset 分支；公开事件到输出的总延迟不等同于 2 拍。
  oracle: 独立静态文本/always 块解析（inferred）
  completion: 两级寄存器结构、位宽、连接与无 reset 事实核对完成；动态延迟/复位值保持 open。
  status: active
- id: S-PERF-DYNAMIC
  requirement: R-PERF-LATENCY
  stimulus: 复位前后与触发公开 perf 事件（如 load miss）后逐拍在 posedge clock 后采样 io_perf_0..41_value，观察复位断言/释放与事件后的值变化。
  expected: 需要独立 perf 事件模型与复位值合同定义 expected；当前只能记录输出确定性，不能把公开事件后 2 拍或复位后立即为 0 当作已确认要求。
  oracle: 内部 perf 源与总延迟不可由公开端口独立确定（open）
  completion: owner 确认 perf 语义与复位值后补定向比较；此前保持 deferred。
  status: deferred
  reason: wrapper 两级寄存器无 reset 分支，公开事件到输出的总延迟与复位值缺少独立合同；内部 _dcache_io_perf_* 不可观察。
- id: S-RESET-IDLE
  requirement: R-RESET-SCRUB-IDLE
  stimulus: 对 wrapper 施加 reset（合法异步高有效复位）并保持合法空闲输入：LSU req valid=0、B/D valid=0、CMO/prefetch valid=0；观察复位断言/释放沿前后 A/C valid、B/D
    ready、io_l1Miss/io_mshr_store_empty 与 LSU resp valid。
  expected: wrapper 不新增复位、清扫或输出门控逻辑，复位与空闲行为原样呈现；空闲无请求时 A/C valid 与 LSU resp valid 无非法活动；复位释放后清扫期间不发起功能事务。
  oracle: 独立空闲/协议不变量（无请求不得产生响应）+ 复位直连结构（inferred）；清扫周期数与生效沿 open
  completion: 记录复位前后与空闲窗口逐拍输出；清扫完成前不判通过；未确认窗口保持 gap。
  status: active
- id: S-RESET-SCRUB-FIRST-LOAD
  requirement: R-RESET-SCRUB-IDLE
  stimulus: 复位释放后等待清扫完成，再发起首个合法 load 命中请求，观察首个 load 响应与清扫期间 A/C/B/D 活动。
  expected: 清扫周期数、复位生效沿及清扫后首个 load 的允许时机尚未独立确认；需 owner 合同定义后方可比较 expected。
  oracle: 既有文档称 256 拍清扫，未独立确认（open）
  completion: owner 确认复位生效沿与清扫周期数后补定向观察；此前保持 deferred。
  status: deferred
  reason: 复位生效沿与清扫周期数未独立确认；不能在未确认窗口内断言通过。
```

## 观察点、禁止副作用与完成义务

- 只使用 wrapper 公开端口观察；不启用 VPI 或内部信号配置。内部 `_dcache_io_perf_N_value`、DCache 内部 perf 源、队列/阵列状态不可直接观察。
- 禁止副作用：不得改写直连 payload；不得提前消费未接受的 ProbeAck/Release/响应；不得重复响应或产生无请求的 valid；不得把上游整机行为或测试 API 名当作本层观察；不得读取 DUT 内部状态作为 expected。
- 完成义务：每个已接受请求按身份结清；有界观察窗口内无额外响应；Release/ProbeAck 阻塞解除后后续事务继续；静态对账差异为 0 或逐项登记 open；已知缺陷复现保留 FAIL 证据。
- checker/model 位置（后续阶段实现）：`ut_project/model/` 放置独立内存行模型、AMO 模型、TileLink/CMO/错误协议模型与端口结构解析；`ut_project/env/` 负责唯一驱动、监视和同拍采样；`ut_project/tests/` 以场景 ID 标签关联测试。本阶段只定义判据，未实现、未运行。

## 未分类项、残余与退出

以下项目保持 `deferred`/`gap`，不得在后续报告中被表述为已验证通过：

- R-BASELINE-CONFLICT：旧文档 861 端口/53 改名/committed_* 与当前 RTL 857 端口/36 改名/无 committed 的差异，需用户/设计 owner 提供权威基线与 cache-control/committed 入口归属。
- R-PERF-LATENCY：公开事件到 `io_perf_*` 的总延迟、复位值与 42 路计数事件语义缺独立合同；wrapper 两级寄存器无 reset 分支。
- R-RESET-SCRUB-IDLE：复位生效沿与清扫周期数（既有文档称 256 拍）未独立确认。
- R-BORE-SRAM：SRAM/bore 宏协议、读写时序与 bank 语义缺失独立合同，动态行为未证明。
- R-ADDR-DOMAIN：user_vaddr[43:0]=vaddr[49:6]、user_alias 与 48 位 paddr 高位约定待 owner 确认；当前仅作 characterization。
- R-RENAME-SPEC：candidate 握手、resolve 仅输出语义、空闲值及旧 committed_* 是否删除待 owner 确认。
- R-ERROR-PROP：severity/errorSource 映射与上报时序待独立错误合同。
- R-PREFETCH-HINT / R-WFI-PATH / R-LSU-FORWARD / R-LSU-EVENT：过滤、hint 优先级、pf_ctrl/agent evict、wfiSafe、forward 字段与事件时机语义待 owner 合同。
- R-DUAL-CHANNEL：通道选择位（既有文档称 paddr[6]）与 source/sink 语义待独立合同确认。
- 已知缺陷 MQ-STORE-MERGE-DATA-PENDING：若在当前基线复现必须保留 FAIL 并归因，不得当作 PASS。

本阶段只交付计划与判据：所有 active 场景尚未执行，`planned` 不是 PASS，`gap`/`deferred` 不是通过；不得据此宣称 DCacheWrapper 已通过硬件验收。
