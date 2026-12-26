
# LoadPipe 设计规格

## 范围与来源

本 DUT 为 XiangShan DCache 的 3 级 load 流水模块 `LoadPipe`，本次验证对象是工作区
`LoadPipe/` 下的固定源码快照与 `LoadPipe/filelist.f` 所列两份 RTL。生成顶层
`LoadPipe.sv` 是实际可驱动和可观察的物理接口；`LoadPipe.scala` 与
`DCacheWrapper.scala` 用于理解设计意图、端口生产者和消费者关系，二者都不能单独充当
已签核的独立正确性 oracle。

| 来源 | 本阶段用途 | 能力边界 |
|---|---|---|
| `LoadPipe/design__functional-points-load-pipe.md` | LP-FP-001..008 候选功能点与本轮范围 | 由实现整理的性质；`design__README.md` 说明设计确认待完成，不能当作已签核规格 |
| `LoadPipe/design__README.md` | 层次、配置、基线状态与待确认问题 | 明确“设计确认待完成”，历史基线不可外推 |
| `LoadPipe/verification__README.md`、`LoadPipe/verification__load-pipe-20261024.md` | 旧工程接口说明、旧验证语义与历史覆盖记录 | 历史报告绑定旧基线；不是当前 RTL 的运行证据或通过依据 |
| `LoadPipe/LoadPipe.sv`、`LoadPipe/DCacheEccDetect_160.sv` | 当前生成 RTL 的真实端口、位宽、复位和组合/时序关系 | “实现如此”只用于提出候选要求，不能作为独立 expected |
| `LoadPipe/LoadPipe.scala`、`LoadPipe/DCacheWrapper.scala` | 源码读写者、producer/consumer、上游连接和未导出字段线索 | 源码意图与生成端口存在差异；差异必须保留为观察或合同缺口 |
| `ut_project/results/input_inventory.json` | 本次输入盘点、文件指纹和工程入口 | 仅证明输入身份，不证明功能正确 |

输入盘点由 `UTProject(action="inspect")` 与 `UTProject(action="scaffold")` 产生。本次登记为
`document_mode: derive`、`documents: {}`，没有额外登记为独立输入的规格文档；因此本文件
所有行为要求都按 `inferred` 或 `open` 保留，不能当作已签核 oracle。功能点文字与生成 RTL
不一致时，正文同时保留两侧证据，不自动按 RTL 改平要求，并给出下一确认动作。

## 本次 DUT、参数与版本

- DUT 名：`LoadPipe`；工程 testbench：`loadpipe`；顶层模块名：`LoadPipe`。
- 生成顶层 `module LoadPipe` 没有可配置模块参数；位宽和结构由生成源码固定。已核对的
  固定量包括：4 个 way、每 way 43-bit `tag_resp`（低 36-bit 为 tag 数据）、8 个 16-bit
  bank 数据响应、128-bit 响应数据、50-bit vaddr、48-bit paddr、32-bit bankMask、8-bit
  set index、4-bit one-hot way_en、2-bit coh_state。
- 生成顶层共有 146 个标量/向量端口（详见下一节）。`LoadPipe.scala` 中的部分源码端口
  未出现在生成顶层；实际可观察面以生成顶层端口为准，缺失字段按观察点缺口登记，不能
  按现有端口缩小需求。
- RTL 输入（SHA-256 以 `ut_project/results/input_inventory.json` 为准）：
  `LoadPipe/LoadPipe.sv`、`LoadPipe/DCacheEccDetect_160.sv`、`LoadPipe/LoadPipe.scala`、
  `LoadPipe/DCacheWrapper.scala`；构建文件表 `LoadPipe/filelist.f` 列出
  `DCacheEccDetect_160.sv` 与 `LoadPipe.sv`。
- 当前工作区文档同时出现多个历史基线标签（如 `public-e716c7658`、`public-9b0eeb0a5`、
  `public-893e1580b`、`public-a0c2a26cb`）；本轮身份以实际文件路径和输入指纹为准，旧报告
  的 119/119 行覆盖、7 用例结果等不能外推到当前快照或当前构建。

## 时钟、复位与端口清单

### 时钟与复位

- `clock`（input，1-bit，上升沿有效）与 `reset`（input，1-bit）是唯一定时/复位端口；
  生成 RTL 使用 `always @(posedge clock or posedge reset)`，即高有效异步复位（`LoadPipe.sv` 
  L391-L402）。复位分支只把 `s1_valid`、`s2_valid`、`s2_valid_dup` 置 0。
- 名为 `s1_req_*`、`s2_*`、`s3_*`、`s1_bank_oh`、`io_replace_access_*`、`io_perf_*` 的其余
  寄存器不在异步复位分支中（可被综合/初始化选项初始化，不能作为复位合同依据）。
- 复位期间和释放后首笔请求的默认输出、在途取消与可观察有效性没有独立输入合同；
  当前只按生成 RTL 记录“仅清除 valid 链”，见 LP-REQ-009 与 OBS-009。

### 顶层端口清单与实际语义（以生成 RTL 为准）

下表按通道分组，位宽为十进制，方向指生成 `LoadPipe.sv` 模块端口方向；重复端口用
`{0..3}`、`{0..7}` 简写。生成顶层共 146 个端口，所有字段均已纳入端口面核对。

| 通道/端口（方向，位宽） | 生成 RTL 语义与连接关系 |
|---|---|
| `clock`（in,1）、`reset`（in,1） | 上升沿时钟；高有效异步复位，仅清 `s1_valid`、`s2_valid`、`s2_valid_dup` |
| `io_lsu_req_ready`（out,1） | 直接等于 `io_tag_read_ready`（L733），作为 S0 接受使能的一部分 |
| `io_lsu_req_valid`（in,1）、`io_lsu_req_bits_cmd`（in,5）、`vaddr`（in,50）、`vaddr_dup`（in,50）、`mask`（in,16）、`instrtype`（in,4）、`lqIdx_flag`（in,1）、`lqIdx_value`（in,7） | `s0_valid = io_tag_read_ready & io_lsu_req_valid`（L204）；S0 接受时寄存上述字段，无内部 FIFO 或 s1 反压（L496-L515） |
| `io_lsu_resp_bits_data`（out,128）、`miss`（out,1）、`mshr_id`（out,4）、`meta_prefetch`（out,3）、`handled`（out,1）、`error_delayed`（out,1）、`ecc_replay_delayed`（out,1）、`tl_error_delayed_tl_denied`（out,1）、`tl_error_delayed_tl_corrupt`（out,1） | S2 响应字段；`data` 由 `io_banked_data_resp_{0..7}_raw_data` 组合拼接（L734-L742）；`miss=real_miss`（L743）；无 `resp.valid`/`resp.ready` 端口 |
| `io_lsu_s1_kill`（in,1）、`io_lsu_s2_kill`（in,1）、`io_lsu_s1_paddr_dup_lsu`（in,48）、`io_lsu_s1_paddr_dup_dcache`（in,48） | S1/S2 kill 与 S1 两个 paddr duplicate；paddr 高位用于 tag 比较和 miss addr，低位用于 bank 地址 |
| `io_lsu_s2_bank_conflict`（out,1）、`s2_rr_bank_conflict`（out,1）、`s2_mq_nack`（out,1） | 前两者分别直接组合等于 `io_bank_conflict_slow` 与 `io_rr_bank_conflict_slow`（L758-L759）；`s2_mq_nack` 公式见 L760-L762，未整体用 S2 valid 限定 |
| `io_mtrack_s0_valid`（out,1）、`s0_vaddr`（out,50）、`s2_valid`（out,1）、`s2_bits_vaddr`（out,50）、`s2_bits_way`（out,4） | mtrack S0/S2 输出；S2 way 取 s2_real_way_en 子集（L763-L772） |
| `io_specmiss`（in,1）、`io_mshr_full`（in,1）、`io_spec_query_req_valid`（out,1）、`vaddr`（out,50）、`paddr`（out,48）、`grow`（out,2）、`io_spec_query_grant_valid`（in,1）、`grant_bits`（in,4） | S1 speculative query 与 S2 grant；`mshr_full` 只门控 query valid（L773-L778），grant 直接用于 S2 isSpecMiss/id（L851,L855-L858） |
| `io_meta_read_valid`（out,1）、`meta_read_bits_idx`（out,8）、`io_tag_read_ready`（in,1）、`tag_read_valid`（out,1）、`tag_read_bits_idx`（out,8） | S0 同拍 tag/meta 读请求；valid=s0_valid，idx 由 `io_lsu_req_bits_vaddr` hash 生成（L779-L803） |
| `io_meta_resp_{0..3}_coh_state`（in,2 each）、`io_extra_meta_resp_{0..3}_error_tl_denied`（in,1 each）、`error_tl_corrupt`（in,1 each）、`prefetch`（in,3 each） | S1 每 way 的 coh_state、TL error 与 prefetch 元数据；coh_state 非零定义 ECC detect 的 way valid（L219-L222） |
| `io_tag_resp_{0..3}`（in,43 each） | 每 way 43-bit 编码 tag；低 36-bit 与 paddr tag 比较，高 7-bit 进入 DCacheEccDetect_160（L223-L250,L705-L732） |
| `io_banked_data_read_ready`（in,1）、`valid`（out,1）、`bits_way_en`（out,4）、`addr`（out,48）、`addr_dup`（out,48）、`bankMask`（out,32）、`lqIdx_flag`（out,1）、`lqIdx_value`（out,7） | S1 bank data 读请求；`valid = s1_valid & s1_req_instrtype != 4'h3`（L803），不由 ready 或 kill 门控；`way_en` 为 S1 tag 匹配 one-hot（L804） |
| `io_banked_data_resp_{0..7}_raw_data`（in,16 each）、`io_read_correctable_delayed`（in,1）、`io_read_uncorrectable_delayed`（in,1） | S2 数据响应 8×16-bit；ECC delayed 输入参与 S3 delayed error 输出 |
| `io_access_flag_write_valid`（out,1）、`bits_idx`（out,8）、`bits_way_en`（out,4）；`io_prefetch_flag_write_*` 同型；`io_latency_flag_write_*` 同型 | S3 flag/access 写请求；本次主数据通路不要求完整 prefetch/flag 语义，保留为旁路残余 |
| `io_bank_conflict_slow`（in,1）、`io_rr_bank_conflict_slow`（in,1）、`io_miss_req_ready`（in,1）、`io_miss_req_valid`（out,1）、`bits_source`（out,4）、`bits_cmd`（out,5）、`bits_addr`（out,48）、`bits_vaddr`（out,50）、`bits_vaddrAlias`（out,2）、`bits_vaddrSet`（out,8）、`bits_req_coh_state`（out,2）、`bits_id`（out,6）、`bits_isBtoT`（out,1）、`bits_occupy_way`（out,4）、`bits_cancel`（out,1）、`bits_isSpecMiss`（out,1） | S2 miss 请求通道；完整字段映射见 L843-L858；无源码中的 pc/lqIdx/pf_source 端口 |
| `io_miss_resp_id`（in,4）、`io_miss_resp_handled`（in,1） | S2 miss 确认输入；handled 还受 ready/valid/cancel/wbq_block 约束（L746-L748），mshr_id 直接取 id（L744） |
| `io_wbq_conflict_check_valid`（out,1）、`bits`（out,48）、`io_wbq_block_miss_req`（in,1） | S2 wbq 冲突检查与阻塞；block 不压低 miss_req.valid，但压低 handled 并进入 mq_nack 条件 |
| `io_replace_access_valid`（out,1）、`bits_set`（out,8）、`bits_way`（out,2）、`io_occupy_set`（out,8）、`io_occupy_fail`（in,1） | 替换/occupy 旁路；`occupy_fail` 参与 s2_btot_occupy_fail 与 cancel/handled |
| `io_tag_evict_valid`（out,1）、`bits_addr`（out,48）、`bits_vaddr`（out,50）、`bits_way_en`（out,4）、`io_data_evict_valid`（out,1）、`bits_addr`（out,48）、`bits_vaddr`（out,50）、`bits_way_en`（out,4）、`bits_clean_only`（out,1） | ECC evict 旁路；tag_evict 受 s2_kill 抑制，data_evict 由 S3 数据错误条件产生（L871-L888） |
| `io_prefetch_stat_total_prefetch`（out,1）、`pf_late_in_cache`（out,1）、`hit_pf_in_cache`（out,1）、`hit_source`（out,3）、`io_counter_filter_query_req_valid`（out,1）、`bits_idx`（out,8）、`bits_way`（out,2）、`io_counter_filter_query_resp`（in,1）、`io_counter_filter_enq_valid`（out,1）、`bits_idx`（out,8）、`bits_way`（out,2）、`io_perf_{0..6}_value`（out,6 each） | prefetch/counter/perf 旁路；由 S3/S2 事件生成，不在本轮功能点必验范围内 |

### 生成顶层与 Scala 源码接口的差异

以下差异来自生成 RTL 端口表与 `LoadPipe.scala`/`DCacheWrapper.scala` 对照，必须作为
观察能力边界处理，而不是按现有端口缩小需求：

- 源码 `DCacheWordIO.resp` 为 `DecoupledIO`，生成顶层没有 `io_lsu_resp_valid`/
  `io_lsu_resp_ready`，也没有 `resp.bits.id`、`replay`、`replayCarry.real_way_en`、
  `meta_access`、`refill_latency`、`replacementUpdated`、`data_delayed` 等字段。
- 生成顶层没有 `io_dwpu`、`io_vtag_update`、`io_bloom_filter_query`、`io_replace_way`、
  `io_is128Req`、`io_nack`、`io_disable_ld_fast_wakeup` 及 `io_lsu_s0/s1/s2_pc` 等
  源码端口；这些字段的缺失不等于其上游责任已排除。
- 源码 `MissReq` 的 `pc`、`lqIdx`、`pf_source` 与 `MissResp.merged` 未在生成顶层
  出现；生成 `io_miss_req_bits_id` 恒取 `io_spec_query_grant_bits`，非 speculative miss
  也使用该输入（L851）。
- `banked_data_read` 的 `way_en` 只在 S1 请求拍观察；S2 响应没有独立 way_en 字段，
  只能通过 `io_mtrack_s2_bits_way`、`io_miss_req_bits_occupy_way` 或 S1 `way_en`
  间接关联。相关缺口登记在 OBS-001 至 OBS-005。

## 责任边界与未纳入范围

本层 `LoadPipe` 负责：S0 接受 LSU 请求并同拍发出 tag/meta 读；S1 接收 meta/extra_meta/
tag 响应、比较 way 命中并发出 bank data 读；S2 输出 data/miss/handled/mshr_id/
meta_prefetch 等响应字段并产生 miss_req、bank conflict、mtrack 与 speculative query；
S3 产生 access/prefetch/latency flag、evict/delayed error 等旁路输出（旁路只在明确
要求时检查）。

本层不负责（属于上游、下游或顶层，不在本次 DUT 行为证明内）：

- 三条 LoadPipe 之间的 bank 仲裁，以及 BankedDataArray 的真实存储阵列实现；
- MissQueue 的 MSHR 分配、refill、写回，WPU 预测/回写与 `wpu_pred_fail` replay，DCache
  CSR/中断及完整 MemBlock 组合；
- prefetch 源（`instrtype=DCACHE_PREFETCH_SOURCE`）的 flag/access/latency 完整更新；
- tag/data ECC 伪错误注入与 `io_pseudo_error_*` 路径；
- LSU 队列的 replay、重发射和请求身份管理；LoadPipe 相关的 miss/replay 只有导出
  端口可观察，未导出的 replay/id 字段不能由本层替代证明。

上述旁路在后续实现和覆盖中如被观察到，只能按明确契约检查；没有独立依据前保持未证明或
范围外，不用“功能组 100%”替代主数据通路的证明。

### 上下游责任与合法输入域

| 方向 | 责任方/信号 | 合法输入或观察前提 | 未确认点 |
|---|---|---|---|
| 输入 | LSU 请求 `io_lsu_req_*` | 标准 valid/ready 语义下，请求在 `valid && ready` 的时钟沿被接受；字段在未被接受时保持稳定；`vaddr`/`vaddr_dup` 与 S1 两个 duplicate paddr 的页内偏移一致；`cmd`/`instrtype` 属于 load/prefetch 合法编码；mask 与访问宽度/对齐相容；`lqIdx` 稳定 | 标准握手保持、paddr 页内偏移一致、load128 对齐和 mask 规则无独立合同；由 owner 确认 |
| 输入 | kill/duplicate paddr | `s1_kill` 在 S1 对应请求拍有效；`s2_kill` 在 S2 对应请求拍有效；`paddr_dup_dcache` 用于 tag/miss paddr，`paddr_dup_lsu` 用于 bank 地址/vaddr 低 6 位 | S2 kill 对 valid/cancel 的语义、kill 时 bank read 是否允许待确认；见 LP-REQ-010/OBS-007 |
| 输入 | tag/meta/extra_meta 阵列响应 | 在对应 S1 拍稳定返回每个 way 的 `tag_resp`、`coh_state`、error/prefetch；`tag_resp` 为阵列产出的合法编码（否则 ECC detect 改变匹配结果）；合法 cache 状态至多一个 way 匹配 | 当前任务未提供 ECC 生成/编码合同，也未提供“至多一个 way 匹配”的独立证明；按合法前提记录，不能把违规输入当成正常反例 |
| 输入 | banked data 阵列响应 | `banked_data_resp` 在对应 S2 拍返回 8 个 16-bit raw_data；`banked_data_read_ready` 在 S1 反映阵列接受能力；conflict 输入在与 S2 请求对齐的拍驱动 | 生成 RTL 未将 valid 与 ready 握手绑定，ready=0 的后果没有导出 replay 字段；见 OBS-006 |
| 输入 | MissQueue/WBQ/spec | `miss_req_ready`、`miss_resp_id`、`miss_resp_handled` 与 S2 miss/响应拍对齐；`wbq_block_miss_req` 按合同驱动；`spec_query_grant_valid`/`grant_bits` 只对上一拍合法 query 的 S2 对齐响应驱动 | `io_specmiss` 单 bit 的上游 candidate 语义、grant 时序与 `grow` 编码、非 spec miss 时 grant_bits 的默认值均缺独立来源 |
| 输出 | LSU 响应消费者 | 生成 RTL 无响应 valid/ready；合法前提是上游按 S0→S1→S2 两拍对齐并在 S2 拍消费结果（源码 L561 有“lsu should be ready in s2”断言但生成 RTL 未保留）；响应字段仅在 S2 对齐窗口解释 | 无 `resp.valid`/`resp.ready` 时的消费者采样合同、无响应背压行为未证明；见 OBS-001 |
| 输出 | miss/冲突/mtrack/spec 下游 | 下游只应该在对应有效/对齐观察到 valid 或 S2 窗口时消费字段；不能读取 DUT 内部寄存器作为 expected | 冲突输出与 `s2_mq_nack` 未整体 valid 限定；下游采样契约待确认；见 OBS-012 |

**明确边界**：本阶段不运行 DUT，不把上述合法前提或 RTL 观察写成已验证事实；任何输入域
缺口、缺失端口或源-生成差异都必须保留为 inferred/open 或残余，不能按现有端口缩小要求。

## 行为要求与依据状态

| 行为族 | 来源与本层责任 | 关联要求 | 依据状态 |
|---|---|---|---|
| 请求接收与两级流水窗口 | LP-FP-001 与生成 RTL；S0 接受、S1 采样、S2 结果，S1 占用反压、bank data 读相位（S0 同拍 vs S1）与响应端口冲突 | LP-REQ-001 | inferred |
| 地址分解 | LP-FP-002 与生成 RTL；tag/meta idx、bank addr/addr_dup、miss addr/vaddr 及 hash 字段 | LP-REQ-002 | inferred |
| 命中判断与响应数据 | LP-FP-003 与生成 RTL；way 匹配、resp.miss/data 与 S1 way_en 观察 | LP-REQ-003 | inferred |
| miss 请求与抑制/确认 | LP-FP-004 与生成 RTL；miss_req 字段、ready/mshr_full/wbq_block、handled/mshr_id | LP-REQ-004 | inferred |
| S1 kill | LP-FP-005；S1 kill 丢弃 S2 响应/miss/mtrack，同拍 bank read 副作用待确认 | LP-REQ-005 | inferred |
| S2 kill 与 cancel | LP-FP-005 文字与生成 RTL 的 valid/cancel 冲突，待 owner 确认 | LP-REQ-010 | open |
| bank 冲突 | LP-FP-006 与生成 RTL；组合直通及与 S2 对齐的观察边界 | LP-REQ-006 | inferred |
| 掩码与 load128 | LP-FP-007 与生成 RTL；bankMask、地址低 6 位、lqIdx 与 prefetch 排除 | LP-REQ-007 | inferred |
| speculative miss | LP-FP-008 与生成 RTL；query/grant、isSpecMiss、id 与 grow 未确认编码 | LP-REQ-008 | inferred |
| 复位边界 | 输入文档未定义复位合同；生成 RTL 仅清三条 valid 链 | LP-REQ-009 | open |

```yaml
kind: design
dut: LoadPipe
behavior_groups:
  - id: G-PIPE
    behavior: S0 在 io_lsu_req_valid 与 io_lsu_req_ready 同高时接受请求并同拍发出 tag/meta 读；被接受请求下一周期进入 S1、再下一周期进入 S2 单拍响应窗口；生成 RTL 不实现 S1 占用反压且有响应 valid/ready 字段缺失
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-001; LoadPipe/LoadPipe.sv#L204,L391-L402,L733,L779-L803
    responsibility: 本层 LoadPipe 的请求接受、S0/S1/S2 对齐窗口和导出响应字段；上游 LSU 的合法请求/响应消费与下游阵列响应由各自层负责
    requirements: [LP-REQ-001]
  - id: G-ADDR
    behavior: 按 vaddr 生成 tag/meta 读 index；bank 读地址高位来自 vaddr/vaddr_dup、低 6 位来自 S1 duplicate paddr；miss 请求 addr 为 64B 对齐物理地址并携带派生 vaddr 字段
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-002; LoadPipe/LoadPipe.sv#L529-L536,L775-L776,L780-L810,L846-L850
    responsibility: 本层地址分解与导出字段；地址翻译和 TLB duplicate 页内一致性由上游负责
    requirements: [LP-REQ-002]
  - id: G-HIT
    behavior: S1 用 tag_resp[35:0] 与 paddr tag 比较、要求 coh_state 非零且 way 无 tag ECC 错误；S2 resp.miss 仅由无匹配 way 决定，resp.data 拼接 8 个 bank raw_data；S1 bank read 输出匹配 way_en
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-003; LoadPipe/LoadPipe.sv#L219-L250,L305-L346,L733-L745,L803-L813
    responsibility: 本层命中判断、resp.miss/data 和 way_en 观察；cache 阵列内容和 legal ECC 编码由外部环境负责
    requirements: [LP-REQ-003]
  - id: G-MISS
    behavior: S2 按未命中/权限条件发出 miss_req 全字段；mshr_full 只抑制 speculative query，wbq_block_miss_req 影响 handled/mq_nack 而不压低 miss_req.valid；handled 与 mshr_id 按 S2 对齐输入返回
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-004; LoadPipe/LoadPipe.sv#L335-L337,L488-L494,L743-L748,L760-L762,L840-L860
    responsibility: 本层 miss 请求字段、阻塞/确认映射；MissQueue 的接收、MSHR 分配与 WBQ 判定不由本层实现证明
    requirements: [LP-REQ-004]
  - id: G-KILL
    behavior: s1_kill 在 S1 拍丢弃请求使其不进入 S2 响应/miss/mtrack/spec query；生成 RTL 的 banked_data_read.valid 仍不被 s1_kill 门控
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-005; LoadPipe/LoadPipe.sv#L333-L334,L398-L400,L773-L774,L803-L813
    responsibility: 本层 S1 kill 的可见取消边界（LP-FP-005 明确本 UT 仅覆盖 S1 kill 下不出现错误 miss 的形态）；同拍 bank read 副作用和上游 kill 时序需合同确认
    requirements: [LP-REQ-005]
  - id: G-S2KILL
    behavior: 功能点文字要求 s2_kill 取消 S2 miss 请求；生成 RTL 保持 miss_req.valid 并置 cancel，同时抑制 mtrack_s2/tag_evict 与部分 S3 flag 写，期望语义未确定
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-005; LoadPipe/LoadPipe.sv#L333-L334,L584,L760-L762,L767-L770,L855-L858,L861,L871-L872
    responsibility: 本层 S2 kill/cancel 的取消表示和副作用边界；生成 RTL 与功能点文字冲突，必须由设计/接口负责人确认
    requirements: [LP-REQ-010]
  - id: G-CONFLICT
    behavior: bank_conflict_slow 与 rr_bank_conflict_slow 组合直通到 io_lsu_s2_bank_conflict 与 io_lsu_s2_rr_bank_conflict，输出未被 S2 valid 整体门控
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-006; LoadPipe/LoadPipe.sv#L758-L759
    responsibility: 本层冲突标志传递与 S2 对齐观察；实际阵列冲突仲裁在 BankedDataArray/上层
    requirements: [LP-REQ-006]
  - id: G-MASK
    behavior: 普通 load 的 32-bit bankMask 由 mask 成对 OR 后按 vaddr[5:4] 移位；load128Req 时覆盖当前 16B vword 的连续 8 个 2B bank；lqIdx 透传到 banked_data_read，prefetch instrtype=3 时该读 valid 被排除
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-007; LoadPipe/LoadPipe.sv#L205-L217,L403-L413,L505-L514,L803-L813
    responsibility: 本层掩码、bank 地址和 lqIdx 导出；load128/mask 合法生成由上层合同界定
    requirements: [LP-REQ-007]
  - id: G-SPEC
    behavior: S1 在 specmiss 且非 mshr_full、非 s1_kill 时发出 spec_query 请求；S2 在 grant 有效且确认无 tag 匹配/错误/取消时把 miss_req.isSpecMiss 置 1；miss_req.id 取 S2 grant_bits
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-008; LoadPipe/LoadPipe.sv#L251-L304,L773-L778,L851,L855-L858
    responsibility: 本层 speculative 查询和 isSpecMiss/id 输出；MissTrack/MissQueue 的 candidate、grant 时序与预留状态由外部负责
    requirements: [LP-REQ-008]
  - id: G-RESET
    behavior: 生成 RTL 高有效异步复位只清 s1_valid/s2_valid/s2_valid_dup，其他 payload/侧带寄存器无复位；在途取消、输出默认值和释放后首笔事务边界未确认
    source: pending-owner-confirmation
    responsibility: 本层 LoadPipe 复位响应；生效沿/极性之外的取消和默认输出合同待 owner 确认
    requirements: [LP-REQ-009]
requirements:
  - id: LP-REQ-001
    statement: io_lsu_req_valid 与 io_lsu_req_ready 同为 1 且 io_tag_read_ready 为 1 时在时钟沿接受请求并同拍发出 tag/meta 读；被接受请求下一拍进入 S1、再下一拍进入 S2 单拍响应窗口；生成 RTL 固定 S0→S1→S2 对齐但不实现 S1 占用反压，且没有响应 valid/ready 端口
    precondition: 复位已按合同释放；LSU 提供合法请求并在 valid 且未 ready 时保持稳定；meta/tag/banked data 阵列在对应 S1/S2 拍返回稳定响应；无 kill；下游按对齐拍消费 S2 结果
    observation: S0 记录 io_lsu_req_valid/ready、io_tag_read_ready、io_meta_read_valid/idx、io_tag_read_valid/idx；S1 记录 io_banked_data_read_valid/way_en/addr/addr_dup/bankMask/lqIdx；S2 记录 io_lsu_resp_bits_data/miss/handled/mshr_id 与 miss_req/冲突通道，并以请求身份和两拍对齐关联
    timing: 接受沿后下一周期为 S1、再下一周期为 S2；S2 字段只在该单拍窗口按对齐解释，不保持等待 ready；生成 RTL 中 io_lsu_req_ready 仅等于 io_tag_read_ready 且 banked_data 读请求在 S1 发出，与 LP-FP-001 的“S1 占用时反压”及“同一拍发出 tag/meta 读和 bank data 读”文字均冲突
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-001; LoadPipe/LoadPipe.sv#L46-L193,L204,L391-L402,L733,L779-L803; LoadPipe/LoadPipe.scala#L103-L198,L559-L571
    basis: inferred
    next_action: 向设计/接口负责人确认 S1 占用反压与 bank data 读发出相位（S0 同拍还是 S1）是否为本轮要求、响应 valid/ready 是否被生成裁剪以及合法下游消费假定；取得独立接口规格前不得把 RTL 现状当作签核 oracle
  - id: LP-REQ-002
    statement: tag/meta 读 idx 为 8-bit 地址 hash（LP-FP-002 文字为 get_dcache_idx(vaddr)：modeId=1 时 hash(vaddr[47:12]) 与 vaddr[11:6] 拼接）；banked_data_read.addr/addr_dup 的高位[47:6]来自 vaddr/vaddr_dup，低 6 位来自 S1 duplicate paddr 且 load128Req 时低 4 位清零；miss_req.addr 为 64B 对齐 paddr，miss_req.vaddr 保留地址高位并取 S1 paddr_dup_lsu 低 6 位，vaddrAlias/vaddrSet 为 hash 派生字段
    precondition: 请求 vaddr/vaddr_dup 与 S1 两个 duplicate paddr 的页内偏移满足上游 TLB 合法关系；load128Req 对应 16B 对齐访问；请求在 S1 未被 kill；expected 由独立地址模型计算而不读取 DUT 内部状态
    observation: S0 采样 io_meta_read_bits_idx/io_tag_read_bits_idx；S1 采样 banked_data_read.addr/addr_dup；S2 miss_req 有效窗口采样 addr/vaddr/vaddrAlias/vaddrSet/req_coh_state/occupy_way，并核对 addr[5:0]==0
    timing: idx 与 S0 接受同拍组合有效；bank 地址在 S1 有效；miss 地址字段在 S2 miss_req 窗口有效；生成 RTL 的 s2_vaddr_set 使用 s1_req_vaddr[11:6] 而非更新后 s1_vaddr 的低 6 位，此差异需合同确认
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-002; LoadPipe/LoadPipe.sv#L205-L217,L529-L536,L775-L776,L780-L810,L846-L850
    basis: inferred
    next_action: 确认 get_dcache_idx（modeId=1：hash(vaddr[47:12]) 与 vaddr[11:6] 拼接）、modeId/地址分解规则、bank 地址低 6 位来源、duplicate paddr 页内一致前提以及 vaddrSet 计算来源的独立依据
  - id: LP-REQ-003
    statement: S1 每 way 以 tag_resp_w[35:0] 等于 paddr_dup_dcache[47:12]、coh_state 非零且该 way 无 tag ECC 错误判定匹配；S2 resp.miss 仅在 s2_real_way_en 为 0 时为 1；命中时 resp.data 为 banked_data_resp_7..0 的 128-bit 拼接且不按 mask 截取；banked_data_read.way_en 在 S1 给出匹配 way 的 one-hot，S2 无独立 resp.way_en 端口
    precondition: tag/meta/extra_meta 与 banked data 响应由合法阵列在对应 S1/S2 拍稳定返回；tag_resp 为合法 ECC 编码；每个请求至多一个 way 匹配；coh/permission 编码来自合法 meta；S2 拍 banked_data_resp 对应同一请求
    observation: S1 采样各 way tag_resp、meta_resp、extra_meta_resp 与 banked_data_read.way_en；S2 采样 resp.data/miss/meta_prefetch，并在适用时用 mtrack_s2_bits_way 或 miss_req.occupy_way 交叉观察 way；比较 bank0..bank7 拼接与 one-hot
    timing: 匹配在 S1 组合计算并寄存为 s2_real_way_en；resp.data 组合读取 S2 拍 banked_data_resp；resp.miss 组合自 real_miss；tag 匹配但权限或 coh 转移不满足时 resp.miss 仍为 0 而 miss_req.valid 可为 1，需单独确认
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-003; LoadPipe/LoadPipe.sv#L219-L250,L305-L346,L733-L745,L803-L813
    basis: inferred
    next_action: 确认命中/权限/coh 转移语义、tag ECC 合法编码与多 way 匹配禁止前提，以及 S2 无 resp.way_en 时消费者需要的观察方式
  - id: LP-REQ-004
    statement: S2 满足未命中或权限条件时 io_miss_req_valid 为 1 并携带 source/cmd/addr/vaddr/vaddrAlias/vaddrSet/req_coh_state/id/isBtoT/occupy_way/cancel/isSpecMiss；mshr_full 只抑制 speculative query 不压低普通 miss 请求；wbq_block_miss_req 不压低 miss_req.valid 但使 handled 为 0；miss_req_ready 与 miss_resp_handled 有效且无 cancel/block 时 resp.handled 为 1，resp.mshr_id 直接取 io_miss_resp_id
    precondition: S2 存在有效请求且 s2_can_send_miss_req 判定成立；miss_req_ready、miss_resp_id、miss_resp_handled 与 S2 拍对齐；wbq_block_miss_req、mshr_full 合法驱动；下游未接受时上游根据 mq_nack 处理重放
    observation: 在 S2 窗口采样 io_miss_req_valid/ready 及导出全字段，同拍采样 resp.handled/resp.mshr_id、io_lsu_s2_mq_nack、io_wbq_conflict_check_valid/bits；记录 miss_req.valid 不因 ready 低而保持
    timing: miss_req.valid 与 S2 同拍单拍；ready=0 只通过 s2_nack_no_mshr 和 io_lsu_s2_mq_nack 反映而不保持 valid；handled 在同拍组合依赖 ready、valid、cancel、wbq_block 与 miss_resp_handled；mshr_id 始终直接取同拍 miss_resp_id
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-004; LoadPipe/LoadPipe.sv#L335-L337,L488-L494,L743-L748,L760-L762,L840-L860
    basis: inferred
    next_action: 确认 miss 字段编码、mshr_full/wbq_block 边界、ready 背压与 handled 时序、mshr_id 对齐以及缺失 replay/id/way 响应字段的消费者合同
  - id: LP-REQ-005
    statement: S1 拍 io_lsu_s1_kill 为 1 时被接受请求不置位下一拍 s2_valid，不产生 S2 响应窗口、miss_req.valid、mtrack_s2 或 S3 后续副作用；io_spec_query_req_valid 也被 s1_kill 抑制；生成 RTL 的 io_banked_data_read_valid 未被 s1_kill 门控，该同拍读请求是否允许待确认
    precondition: 请求处于 S1 拍；s1_kill 与请求拍对齐；复位已释放；同拍或相邻新请求按合法流水驱动；阵列响应时序合法
    observation: 在 s1_kill 拍和后续两拍记录 io_banked_data_read_valid/way_en/addr/bankMask、S2 resp/miss_req 有效、io_mtrack_s2_valid、io_spec_query_req_valid，并检查后续新请求未被丢弃或重复
    timing: s1_kill 在 S1 拍生效并决定下一沿 s2_valid 为 0；同拍 banked_data_read.valid 仍可按 s1_valid 与 instrtype 条件为 1；S2 及后续副作用应在下一拍起被抑制
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-005; LoadPipe/LoadPipe.sv#L333-L334,L398-L400,L773-L774,L803-L813
    basis: inferred
    next_action: 确认 S1 kill 是否要求抑制 banked_data_read 请求以及 kill 与 spec query/miss/响应字段的完整取消边界
  - id: LP-REQ-006
    statement: S2 对应拍 io_bank_conflict_slow 与 io_rr_bank_conflict_slow 分别反映为 io_lsu_s2_bank_conflict 与 io_lsu_s2_rr_bank_conflict；生成 RTL 为组合直通且未被 s2_valid 整体门控
    precondition: 存在合法 S2 请求窗口且冲突输入按该拍合同驱动；观察者只在与独立模型对齐的 S2 拍解释输出，不假定无请求时输出为 0
    observation: 在 S2 响应窗口采样两个 bank conflict 输出和对应输入，并与请求身份/S2 对齐拍关联；必要时记录无有效 S2 请求时输入变化仍直达输出
    timing: 输入到输出为同拍组合直通；不寄存、不自动限定 S2 valid；合法消费者需在使用时自行按 S2 请求窗口限定
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-006; LoadPipe/LoadPipe.sv#L758-L759
    basis: inferred
    next_action: 确认 bank conflict 是否需要流水寄存、消费者是否按 S2 valid 限定采样以及 rr 冲突的独立定义
  - id: LP-REQ-007
    statement: 普通 load 的 bankMask 由 16-bit mask 成对 OR 为 8 bit 后按 vaddr[5:4] 左移 0/8/16/24 位形成 32-bit 掩码；load128Req=1 时在 s0_req_vaddr 低 4 位清零后以 vaddr[5:1] 为基准置位连续 8 个 2B bank；lqIdx_flag/value 透传到 banked_data_read；instrtype=3 prefetch 时 banked_data_read.valid 被排除
    precondition: vaddr、mask、load128Req 来自合法 LSU；load128Req 对应合法 16B 对齐；检查 bankMask 时请求 instrtype 不是 prefetch；banked_data_read 观察按 S1 有效拍对齐
    observation: 在 S1 有效窗口采样 io_banked_data_read_valid、way_en、addr、addr_dup、bankMask、lqIdx_flag/value，并与独立掩码/地址模型比较；同时记录 ready 和后续 nack 相关输出
    timing: bankMask 与 lqIdx 在 S0 接受时寄存并在 S1 输出；addr 低位在 S1 组合取 S1 duplicate paddr；load128 的地址低 4 位清零和 mask 覆盖作用于对应请求；valid 不等待 ready、也不因 s1_kill 自动清除
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-007; LoadPipe/LoadPipe.sv#L205-L217,L403-L413,L505-L514,L803-L813
    basis: inferred
    next_action: 确认普通/load128 mask 公式、bank 地址低 6 位来源、load128 对齐与 duplicate paddr 一致性规则，以及 prefetch instrtype 不发出 banked_data_read 的合同依据
  - id: LP-REQ-008
    statement: S1 在 io_specmiss=1（LP-FP-008 文字为 specmiss.valid && candidate，对应生成 RTL 的单 bit io_specmiss，candidate 独立语义未导出，见 OBS-011）、io_mshr_full=0、s1_valid=1 且 s1_kill=0 时发出单拍 spec_query 请求并导出 vaddr/paddr/grow；S2 在 spec_query_grant_valid=1 且 s2_valid、无 tag 匹配、无 TL error、无 tag error、无 btot occupy fail、无 s2_kill 时把 miss_req.isSpecMiss 置 1；miss_req.id 恒取 {2'b0, grant_bits}
    precondition: io_specmiss 已由上游按 candidate 语义合法生成；grant_valid/grant_bits 只对上一拍合法 query 在 S2 对齐驱动；mshr_full 为真时上游不得阵发 grant；tag/meta 响应合法且无多 way 匹配；非 speculative miss 时 grant_bits 的驱动值有确定约定
    observation: S1 采样 io_specmiss/mshr_full/kill 与 io_spec_query_req_valid/vaddr/paddr/grow；S2 对齐采样 io_spec_query_grant_valid/bits、io_miss_req_valid/isSpecMiss/id，并检查未获 grant 或无 query 时不得出现错误 isSpecMiss
    timing: query 请求在 S1 组合有效且无 ready；grant 作为 S2 输入在下一拍被直接使用；isSpecMiss 与 miss_req.id 在 S2 组合决定；功能点要求的 candidate 与 grant 配对需要外部时序保证
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-008; LoadPipe/LoadPipe.sv#L251-L304,L773-L778,L851,L855-L858
    basis: inferred
    next_action: 确认 io_specmiss 上游 candidate 定义、grow 的独立编码、grant 的寄存/握手边界、grant_bits 对非 spec miss 的默认值，以及 miss_req.id 与 miss_resp_id/mshr_id 的关系
  - id: LP-REQ-009
    statement: 复位对流水有效状态、输出默认值、在途请求取消和释放后首笔请求的影响尚未确定；生成 RTL 仅将 s1_valid/s2_valid/s2_valid_dup 异步清 0，其余 payload、S2/S3 与侧带寄存器未在复位分支赋值
    precondition: 在空闲或存在 S1/S2 在途请求的状态施加 reset；复位前后输入与阵列响应可按可控激励驱动；观察者不读取未导出内部状态
    observation: 待合同确认复位生效沿、极性、持续时间以及复位期间/释放后 io_lsu_req_ready、tag/meta/banked read valid、io_lsu_resp 字段、io_miss_req_valid、io_mtrack_*、io_spec_query_* 的默认值与首笔新请求窗口
    timing: 生成 RTL 为高有效异步复位，仅 valid 链立即清零；payload 与组合输出可能保留旧值或未初始化值；释放后首笔事务的合法采样拍待确认
    source: pending-owner-confirmation
    basis: open
    next_action: 向设计/接口负责人确认复位合同（同步/异步、极性/宽度、在途事务是否取消、输出默认值、释放后首笔事务边界）后再定义检查；当前不得把复位后零值或旧值写成 PASS
  - id: LP-REQ-010
    statement: 功能点要求 s2_kill 取消 S2 miss 请求；生成 RTL 在 io_lsu_s2_kill=1 时仍可能保持 io_miss_req_valid=1，同时置 io_miss_req_bits_cancel=1、压低 resp.handled，并抑制 io_mtrack_s2_valid/io_tag_evict_valid 及部分 S3 flag 写；取消应由 valid 抑制还是 cancel 字段表达尚未确定
    precondition: S2 存在有效请求且请求本可发出 miss；s2_kill 与该 S2 拍对齐；其他输入合法；当前未取得独立 kill 合同
    observation: S2 采样 io_lsu_s2_kill、io_miss_req_valid/bits_cancel、resp.handled/data/miss、io_lsu_s2_mq_nack、io_mtrack_s2_valid、io_tag_evict_valid/io_data_evict_valid，以及下一拍 access/prefetch/latency flag/replace_access 输出
    timing: s2_kill 在 S2 拍组合进入 cancel 与 mq_nack 条件，并寄存为 s3_kill 在下拍抑制部分 S3 写；生成 RTL 与 LP-FP-005 的取消文字存在冲突，当前不能作为通过判据
    source: LoadPipe/design__functional-points-load-pipe.md#LP-FP-005; LoadPipe/LoadPipe.sv#L333-L334,L584,L760-L762,L767-L770,L855-L858,L861,L871-L872
    basis: open
    next_action: 向设计/接口负责人确认 s2_kill 是否要求 miss_req.valid=0 还是仅置 cancel，以及响应字段、mq_nack、mtrack/evict/flag 副作用和是否纳入本轮必验
checkpoints:
  - id: C-PIPE
    requirement: LP-REQ-001
    stimulus: 合法复位后以单请求、背靠背请求和不同间隙提交合法请求，覆盖 tag_read_ready 0/1；当前模型不额外假定 S1 占用反压
    observation: 在有效相位（S0 接受沿、下一拍 S1、再下一拍 S2 对齐窗口）记录 S0 接受、tag/meta 读 valid/idx、S1 bank read 与 S2 响应字段，并保存请求身份序列
    comparison: 与独立两级对齐模型比较请求不丢失、不额外产生响应、两拍延迟窗口正确；完成义务为每个已接受请求都在有限窗口内结清且无额外响应；对缺失 resp.valid/ready 与 S1 反压冲突单独记录而不假装观测
  - id: C-ADDR
    requirement: LP-REQ-002
    stimulus: 使用覆盖不同 set/tag/offset、vaddr/vaddr_dup、duplicate paddr 页内偏移与 load128 边界的合法地址提交请求
    observation: 在有效相位采样（S0 同拍 tag/meta read idx、S1 bank read addr/addr_dup、S2 miss_req 有效窗口 addr/vaddr/vaddrAlias/vaddrSet）
    comparison: 与独立地址/hash 模型逐字段比较并检查 miss addr 64B 对齐与页内一致前提；完成义务为每个采样请求的 idx/addr/addr_dup 与 miss 字段均已比较；对 vaddrSet 来源差异保留诊断
  - id: C-HIT
    requirement: LP-REQ-003
    stimulus: 对不同 way 的合法 tag 匹配、无匹配、coh_state 无效/不同状态、extra meta 与 8 个 bank 不同数据形态提交请求，包含 tag 匹配但权限不足组合
    observation: S1 记录各 way tag/meta/extra_meta 与 banked_data_read.way_en；S2 记录 resp.data/miss/meta_prefetch 并用 mtrack/miss_req 交叉观察 way
    comparison: 用独立 way 匹配与 bank 拼接模型计算 expected，逐字段比较 data/miss/way_en，检查 one-hot、无额外响应及权限不足时 miss/miss_req 差异；完成义务为每个请求在 S1/S2 有效相位完成比较并确认无额外响应；不把内部寄存器当 expected
  - id: C-MISS
    requirement: LP-REQ-004
    stimulus: 在 miss 请求可接受、ready=0、mshr_full=0/1、wbq_block_miss_req=0/1、miss_resp_handled=0/1 与不同 miss_resp_id 下提交 miss 请求
    observation: 在 S2 miss 请求窗口采样 valid/ready 及全部导出字段，同拍采样 resp.handled/mshr_id、s2_mq_nack 和 wbq_conflict_check
    comparison: 与独立 miss 字段/确认模型比较，检查 mshr_full 只影响 spec_query、wbq_block 不压低 miss_req.valid 但使 handled=0、ready=0 不保持 valid 且反映为 nack；完成义务为每个 S2 miss 请求的导出字段与 handled/mshr_id/mq_nack 均已比较，缺失字段保留未证明
  - id: C-KILL
    requirement: LP-REQ-005
    stimulus: 在本轮范围内于 S1 拍驱动 s1_kill=1，覆盖命中/miss/spec candidate 与紧邻新请求，并观测同拍 bank read
    observation: 观察 kill 后 S2 对齐拍响应/miss_req.valid、io_mtrack_s2_valid、spec_query_req_valid、banked_data_read_valid 及后续新请求
    comparison: 与独立 S1 kill 模型比较无 S2 响应、无错误 miss、无无意 mtrack/spec query；完成义务为 kill 拍后两拍及紧邻新请求均结清；对 bank read 同拍副作用和未确认边界单列
  - id: C-S2KILL
    requirement: LP-REQ-010
    stimulus: 合同确认后在有 S2 miss 请求时驱动 s2_kill=1，并覆盖同时存在 tag error/btot fail 与否的组合
    observation: 待确认的 miss_req.valid/cancel、resp.handled、mq_nack、mtrack_s2/tag_evict/data_evict 与 S3 flag 写窗口
    comparison: 等待设计/接口负责人确认取消表示与副作用终态；当前不得算作已完成检查或写入 PASS
  - id: C-CONFLICT
    requirement: LP-REQ-006
    stimulus: 在合法 S2 请求拍组合驱动 bank_conflict_slow 与 rr_bank_conflict_slow 的 0/1 组合，并单独观察无 S2 请求时的直通现象
    observation: 在 S2 对齐拍采样两个 bank conflict 输出与输入，同时记录无请求拍输出是否随输入变化
    comparison: 与独立直通模型比较同拍值，并检查观察者按 S2 请求窗口限定；完成义务为全部输入组合在 S2 有效相位均已比较；不把无有效请求输出当作错误或默认值合同
  - id: C-MASK
    requirement: LP-REQ-007
    stimulus: 覆盖不同字节 mask、vaddr 对齐形态、load128Req 0/1、不同 lqIdx 与 instrtype=3/非 3 的合法组合
    observation: 在 S1 有效窗口采样 bankMask、addr、addr_dup、way_en、lqIdx 及 valid，记录 ready=0/1 和后续 nack 相关输出
    comparison: 与独立掩码/地址模型比较普通 mask、load128 连续 8 bank、lqIdx 透传和 prefetch 时 valid=0；完成义务为每个合法组合的 S1 bankMask/addr/addr_dup/lqIdx/valid 均已比较；不把 ready 不门控 valid 解释为通过握手
  - id: C-SPEC
    requirement: LP-REQ-008
    stimulus: 对 speculative 候选在 S1 驱动 specmiss、mshr_full、s1_kill 与 S2 对齐 grant_valid/grant_bits 的有/无组合，覆盖无 query 时无 grant 的对照
    observation: 采样 S1 spec_query req valid/vaddr/paddr/grow 与 S2 grant_valid/bits、miss_req.valid/isSpecMiss/id
    comparison: 与独立 candidate/grant 模型比较只有合法 query 且 S2 grant 才允许 isSpecMiss，检查 mshr_full 抑制 query、未获 grant 不置 isSpecMiss、id 与 grant_bits 关系；完成义务为全部有/无 query 与 grant 组合在 S1/S2 有效相位均已比较；grow 编码待确认前保留 expected 缺口
  - id: C-RESET
    requirement: LP-REQ-009
    stimulus: 合同确认后在有在途请求和空闲状态施加复位，覆盖不同复位宽度与释放后首笔新请求
    observation: 待确认复位沿前后 req_ready、读请求 valid、S2/S3 字段、miss_req、mtrack、spec query 与新请求窗口
    comparison: 待负责人确认复位终态与默认输出，当前不得把零值或旧值读回当作正确性依据
```

## 观察点精度与缺口

本节按“语义要求—源码读写者—实际生成端口”三向核对登记，不把端口现状当作需求。关闭项
必须给出消费者合同或独立依据；未关闭项不因本轮结束自动消失。

| id | 字段/行为 | 源码/语义要求 | 生成 RTL 观察端口 | 判断、关闭条件与承接 | 对结论的影响 |
|---|---|---|---|---|---|
| OBS-001 | LSU 响应 valid/ready 与采样窗口 | `DCacheWordIO.resp` 为 Decoupled，源码赋值 `resp.valid=s2_valid` 并断言 s2 拍应 ready（LoadPipe.scala L488-L489,L559-L561） | 生成顶层没有 `io_lsu_resp_valid`/`ready`；仅内部 s2_valid | 留项/裁剪候选；需 owner 确认生成端口是否有意裁剪及外部消费者如何判定 S2 有效，若消费者需要 valid/ready 则本层无法动态验证。承接：设计/接口负责人 | 不能直接观察响应有效或背压；只能按两拍对齐解释，不能声称握手/背压已验证 |
| OBS-002 | resp.replay / replayCarry / real_way_en | 源码响应含 replay、replayCarry.real_way_en 用于 miss/冲突/btot 等重放和 way 保留 | 生成顶层无对应字段；仅有 bank conflict、mq_nack、mtrack_s2_bits_way、occupy_way | 留项；需确认 LSU 消费者是否依赖这些字段以及 mq_nack/conflict 是否足够；若依赖但端口装不下，应由 owner 决定导出或上层承接 | 无法验证 data nack/btot/WPU 的 replay 输出；S2 way 只能非完整间接观察 |
| OBS-003 | resp.id、debug_robIdx、data_delayed、meta_access、refill_latency、replacementUpdated | DCacheWordResp 源码包含这些字段（DCacheWrapper.scala L494-L529） | 生成顶层均无 | 当前 LP-FP 未要求，但属未证明观察面；需 owner 确认消费者是否需要并决定是否纳入；不得用端口缺失反证不适用 | 这些字段的正确性未建立，不能计入通过范围 |
| OBS-004 | miss_req.pc/lqIdx/pf_source 与 miss_resp.merged | 源码 MissReq/MissResp 含这些字段；LP-FP-004 要求字段清单不含它们 | 生成顶层 miss_req 无 pc/lqIdx/pf_source，miss_resp 只有 id/handled | 留项；确认 MissQueue/MainPipe 消费者是否需要这些字段及 merge 区分；若只按 LP-FP-004 则记录范围外但不可冒充已验证 | 无法检查这些字段，也无法区分 merged 与独立 handled |
| OBS-005 | S2 way_en 观察 | LP-FP-003 要求 way_en one-hot；源码 resp.replayCarry.real_way_en 未导出 | 仅 S1 `io_banked_data_read_bits_way_en`；S2 仅 mtrack_s2_bits_way/miss_req_bits_occupy_way 子集 | 留项/间接观察；确认是否接受 S1 way_en 与内部寄存的对应关系，以及无 miss/mtrack 的命中路径如何观察 way；必要时补导出 | 某些 S2 命中场景不能直接观察 real_way_en，只能用 S1 输入关联 |
| OBS-006 | banked_data_read ready/valid 握手 | 源码为 Decoupled，valid=s1_fire&&!nack&&!prefetch；ready 参与 nack_data | 生成 valid=s1_valid&&instrtype!=3，不由 ready/kill 门控；s2_nack_data 未形成导出 replay | 留项；确认阵列 ready 合同和失败时上层重放路径，不能用 valid 一直脉冲视为握手成功 | ready=0 的后果不可从响应 replay 观察，握手语义未证明 |
| OBS-007 | s1_kill 同拍 banked_data_read.valid | LP-FP-005 只写 kill 丢弃 S1 请求、不产生错误 miss/mtrack；源码 banked_data_read 也未加 s1_kill 条件 | 生成 banked_data_read_valid 在 s1_valid 时仍可能为 1 | 留项；需 owner 确认 kill 时是否允许阵列读请求及其副作用，确认前只记录不判 PASS/FAIL | 不能把 kill 后的 bank read 出现直接判为缺陷，也不能声称无任何副作用 |
| OBS-008 | s2_kill 与 cancel 的取消表示 | LP-FP-005 文字称 s2_kill 取消 S2 miss 请求；源码以 s2_request_cancel 实现取消位 | 生成 s2_kill 保持 miss_req.valid 并可置 bits.cancel=1，同时压制 handled/mtrack/tag_evict 及部分 S3 写 | 开放项 LP-REQ-010；需 owner 确认 valid/cancel 合同和副作用清单。承接：设计/接口负责人 | C-S2KILL 不得通过；当前不能声称 S2 kill 已验证 |
| OBS-009 | 复位后输出默认值与在途取消 | 输入文档未定义；生成 RTL 仅清 s1/s2 valid 链，payload/S3/侧带无复位 | 仅能从顶层端口观察复位期间和释放后值；无内部状态观察 | 开放项 LP-REQ-009；需 owner 确认复位合同及默认值；确认前不把任何读回值当作 PASS | 复位后首笔事务与默认值未证明，必须保留 INCOMPLETE/OPEN |
| OBS-010 | tag_resp ECC 合法编码 | 生成 RTL 将 43-bit tag_resp 的低 36-bit 比较、全 43-bit 送入 DCacheEccDetect_160，错误会排除匹配；编码规则未在输入文档给出 | 仅 `io_tag_resp_{0..3}`（43-bit）；无 ECC 编码说明端口 | 合法输入域留项；需 owner/阵列合同提供合法 ECC 编码或明确只用零码字等合法激励。承接：设计/阵列负责人 | 若驱动非合法 ECC 码字，匹配会被错误抑制；不能把结果误判为设计 miss 或正常命中 |
| OBS-011 | speculative grant/grow/id 与上游 candidate | LP-FP-008 要求 candidate 和 grant 语义；源码 grant 直接用于 S2，id 恒取 grant_bits；源码还有 pc 字段但生成无 | `io_specmiss`、`io_spec_query_req_bits_grow`、`io_spec_query_grant_valid/bits`、`io_miss_req_bits_id/isSpecMiss` | 留项；需 MissTrack/MissQueue 生产者确认 io_specmiss 语义、grow 编码、grant 寄存时序、非 spec miss 时 grant_bits 默认值。承接：MissTrack/MissQueue 负责人 | isSpecMiss/id/grow 的独立 expected 未建立；伪 grant 或未对齐 grant 会污染 S2 判定 |
| OBS-012 | conflict/mq_nack 的 S2 valid 限定 | LP-FP-006 以 S2 请求拍语义描述冲突输出；生成组合直通未整体按 s2_valid 门控 | `io_lsu_s2_bank_conflict`/`rr_bank_conflict` 直接随输入；`io_lsu_s2_mq_nack` 部分项未含 valid | 留项；需消费者确认只在 S2 有效窗口采样；若消费者要求无请求时输出为 0，则需额外合同或导出有效限定 | 无请求拍输入变化可能出现在输出；只能按 S2 对齐窗口判定，不能把直通现象直接当缺陷 |
| OBS-013 | flag/evict/prefetch/counter/perf/ECC delayed 旁路 | 生成顶层有 access/prefetch/latency flag、counter_filter、prefetch_stat、tag/data_evict、replace_access、occupy、perf、error_delayed/ecc_replay_delayed 等端口；LP-FP 范围明确排除 WPU/prefetch/ECC 伪错误注入等完整旁路 | 可从顶层端口采样其中一部分，但无独立完整合同 | 范围外/未证明；需 owner 确认后续是否纳入并给合同；当前只记录观察，不用其覆盖或数值替代主通路证明。承接：设计 owner/后续任务 | 不得以旁路命中或未驱动值证明主数据通路；残余责任保留 |

## 可观察性与剩余范围

公开端口可以观察到主数据通路的输入、S0 tag/meta 读、S1 bank 读、S2 主要响应字段与
miss 请求字段；但 S2 响应没有独立 `valid`/`ready` 端口，且缺 `replay`/`id`/
`real_way_en` 等源码字段，必须按 S0→S1→S2 流水对齐解释观察窗口，不能自行假定握手或
背压义务。`io_mtrack_*`、`io_spec_query_*`、`io_access_flag_write_*`、`io_prefetch_flag_write_*`、
`io_latency_flag_write_*`、`io_counter_filter_*`、`io_perf_*`、evict/occupy 等旁路输出中，
未纳入主通路要求的字段按各自合同或范围外处理，不得用未驱动值反推主通路通过。

LP-REQ-009（复位）与 LP-REQ-010（S2 kill/cancel）当前为 `open`，未进入通过范围；确认后
需补齐复位期间/释放后新身份与 S2 kill 的检查。LP-REQ-005 的 S1 kill 已记录同拍 bank
read 副作用缺口。未纳入本轮范围的 WPU、prefetch、ECC 注入、三条 LoadPipe 仲裁与完整
MemBlock 组合列为残余或上层承接，不能算作已排除的缺陷，也不能冒充硬件通过。

## 主要风险

1. **依据等级风险**：本轮为 `derive` 输入路径，功能点文档虽给出 LP-FP-001..008，但
   `design__README.md` 明确“设计确认待完成”，没有独立签核的接口/微架构规格；所有条款
   暂为 `inferred` 或 `open`，可能因后续 owner 确认而修订 expected。
2. **基线混杂风险**：历史报告使用旧基线且 100% 覆盖率是历史运行结果；当前 RTL 指纹和
   构建产物必须重新核对，不能直接复用旧 PASS 或旧覆盖数字。
3. **接口时序风险**：S2 响应没有 valid/ready 端口，S1 占用反压文字也与生成 RTL 的
   `io_lsu_req_ready=io_tag_read_ready` 冲突；tag/meta/bank 响应采样相位、S2 单拍窗口
   和 duplicate paddr 低 6 位容易对齐错误。若环境模型错位，会把设计失败误判为 PASS 或反之。
4. **源-生成端口差异风险**：源码包含但生成顶层缺失的 `replay`、`replayCarry`、`id`、
   `way_en`、`pc`、`lqIdx`、`pf_source` 等字段不能从 RTL 现状直接当作需求消失；相关缺口
   已登记 OBS-001..OBS-012，需消费者合同关闭。
5. **合法输入风险**：tag_resp ECC 编码、duplicate paddr 页内一致、至多一个 way 匹配、
   load128 对齐和 mask 规则没有独立接口规格；错误激励可能产生假命中/假 miss，不能把
   非法探针当作正常功能反例。
6. **kill/reset 风险**：S2 kill 的 valid/cancel 语义、S1 kill 同拍 bank read 副作用以及
   复位只清三条 valid 链的默认值均未确认，当前不能宣称这些行为通过。
7. **旁路字段风险**：WPU、prefetch、ECC 伪错误、perf、evict/flag/counter 等旁路未纳入
   本轮范围，其未驱动或未覆盖的位必须与主通路覆盖数字分开；范围外不等于已排除缺陷。
8. **依赖与构建风险**：`LoadPipe` 依赖 `DCacheEccDetect_160.sv`；构建配方、顶层导出和
   native 包身份需在构建阶段按实际配置确认，不能用历史构建收据替代。

## 覆盖目标

- 功能覆盖目标：所有 active 验证场景必须真实执行并与独立 expected 比较；预期功能覆盖
  组为 `load_pipe.transaction`、`load_pipe.miss`、`load_pipe.conflict`，在实现阶段
  按 guide_doc/ut_coverage.md 建立实际覆盖组并按真实观察统计。目标是已定义的必验行为
  在结果域内全部覆盖，不以命中文案或标签代替真实比较。
- 原生覆盖目标：按工作流默认启用原生行覆盖审阅；当前运行必须能用 `CoverageInfo` 查询
  实际计数并对每个零点逐项给出依据。行覆盖未达到全部已定义路径或存在零点时，区分需求
  缺失、用例缺失、观察缺失和有依据的范围外；不通过删除 bin、降低 goal 或扩大排除取得
  绿色。branch/toggle 缺口逐项处置，不默认要求所有指标 100%。
- 范围外项目（WPU、prefetch、ECC 伪错误注入、多 LoadPipe 仲裁、完整 MemBlock 组合）
  不作为本轮功能覆盖的必验分母，但必须在验证规格和最终报告中明确列出承接方和残余责任。

## 退出约定

本次任务选择 full configured scope，目标是硬件功能验证通过：已声明 active 场景在真实
native DUT 上执行，独立 oracle 比较通过，功能覆盖目标满足，当前基线构建与运行证据可
追溯，未证明范围和残余如实披露；而不是仅交一份允许披露未完成范围的报告就算完成硬件
认可。若关键外部条件缺失（例如设计 owner 必须确认的复位/接口合同、必要的重新构建或
验证工具条件），应按工作流报告阻塞、保留真实 FAIL/INCOMPLETE，并请用户确认补充或调整
范围；不得编造独立依据、删断言、降低目标或把未执行场景写成 PASS。有限范围的报告交付
可以作为如实披露的工作产物，但不等于硬件通过。本阶段只形成功能理解与设计合同，不运行
DUT，也不把任何 inferred/open 项声称为已验证。
