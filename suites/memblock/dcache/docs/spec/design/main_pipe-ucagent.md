
# MainPipe 设计规格

本规格约定本次 MainPipe 单元验证的 DUT、版本、责任边界、主要风险、覆盖目标和退出条件。设计依据和检查点在下文 YAML 中维护；要求 ID 沿用输入功能点 `MP-FP-001..018`，并为 `rtl-supplement.md` 的 local_evict 候选行为新增 `MP-RTL-01..03`。

## 1. DUT、版本与构建

- DUT：`MainPipe`（`MainPipe.sv`，含同目录 `AMOALU.sv`、`Arbiter5_MainPipeReq.sv`、`DCacheEccCorrect.sv`、`DCacheEccDetect_160.sv`、`skidBufferConnect.sv`）。
- 基线：香山 `public-9b0eeb0a5` / `DefaultConfig`，`xiangshan_commit=9b0eeb0a578200b0cff50e0f03f10d459adef1ab`、`ucv4xs_commit=e0673139cceded3643681e494429cb816cab0918`，输入哈希见 `MainPipe/inputs/provenance.json`。
- 资料模式：`provided`。启动时提供的独立资料为 `docs/spec/design/functional-points-main-pipe.md`、`design/README.md`、`verification/README.md`、`testbenches/main_pipe/README.md`、`rtl-supplement.md`、`evidence/main-pipe-20261025.md`。
- 仿真：Verilator 原生构建，配方见 `.ucagent/runtime_config.json`；覆盖按 DUT-only 口径统计。

## 2. 责任边界

本层 DUT 是 DCache 的 store/atomic 主流水、refill 安装、probe/local_evict 降级与错误上报。它消费 Sbuffer store 请求、LSU atomic 请求、probe 请求、MissQueue refill 请求及 refill 信息，输出 tag/meta/data/bank 写、miss 请求、store/atomic 响应、probe/writeback 与 error 输出。

- 本层负责：4 级流水（S0 接收/S1 tag 与行数据比较/S2 miss/replay/S3 写与响应）、64B 行内 store 合并、AMO 读改写与 CAS、probe 与 local_evict 降级、refill 安装与错误标记、LR/SC 保留集、同 set 背压。
- 上层/外围承接：MissQueue 的 MSHR 分配/合并与真实 refill 返回、WBQ 协议握手、ProbeQueue 的 probe 产生与 ECC evict、tag/meta SRAM 与 ECC 码字实现、L2 协议。本 UT 在公开端口上提供受控的 tag/meta/extra_meta/data 响应和 ready 反压，不证明跨模块真实时序。
- 不纳入本轮功能验证（残余、非豁免）：`pseudo_*` 伪错误注入时序、`tl_error` 在 refill 后对响应的注入时序、`sms`/`bloom_filter` 预取和 `replace_block` 专用路径、与 WBQ/MissQueue 的真实跨模块握手、复位中取消语义的完整边界。
- local_evict 并发与仲裁、ECC reentry 及多路选择的外部合同未确认，单列待确认（`MP-RTL-01..03` 为 `inferred`）。

## 3. 主要风险

- 新基线端口较旧报告扩展（`local_evict*`、`evict_done`、`extra_meta_resp`、`tl_error*`、`ack_miss_queue` 等），旧用例/输出字段不能直接沿用，需按当前 RTL 重新对齐。
- 历史 S016 类 `extra_meta` 错误上报存在真实失败记录；本次须在真实 DUT 上复现并保留 FAIL 与归因，不能通过放宽容差变绿。
- store/AMO/probe/refill 的独立性依赖行的字节级预期和 tag/meta 码字模型，不能只看 `valid`。
- local_evict 为新增候选域，生产者合同未经设计方确认，属于推断依据。

## 4. 覆盖目标与验收口径

- 功能覆盖：本规格中全部 `confirmed` 要求至少有一个 active 场景和实际比较；覆盖 bin 只在真实比较成功后采样。目标为已声明功能组 100% 命中（不含明确不适用或残余项）。
- 原生行覆盖：DUT-only 行覆盖目标 100%（Picker harness 不计入）；分支有效覆盖目标 >= 99%，其余零点须逐点给出不可达/范围外/待确认的独立依据并保持记录；toggle 不作通过门槛。
- 退出条件区分两种交付：
  1. **硬件验收**：所有 `confirmed` active 场景在固定种子全量运行中实际执行并比较；无未归因 FAIL/ERROR；已知 RTL 缺陷以严格 FAIL/XFAIL 保留并归因；native 行/分支覆盖达到上述目标或逐点有依据地处置；规格残余单列且不冒充 PASS。
  2. **报告交付**：流程阶段完成、真实运行回执与覆盖产物可核验；未完成、未确认、失败与覆盖缺口如实披露，整体标记为 INCOMPLETE 或失败，不等同硬件通过。

## 5. 时钟、复位与接口清点（对照当前 MainPipe.sv 46–1204 行）

- 时钟/复位：`clock` 上升沿采样；`reset` 为高有效异步复位（`always @(posedge clock or posedge reset)`）。无模块参数，位宽为 DefaultConfig 固定值。
- 请求输入：`io_probe_req`（valid/ready，miss、miss_id[3:0]、occupy_way[3:0]、miss_fail_cause_evict_btot、probe、local_evict、local_evict_tag、local_evict_clean_only、local_evict_way_en[3:0]、probe_param[1:0]、probe_need_data、source[3:0]、cmd[4:0]、vaddr[49:0]、addr[47:0]、store_data[511:0]、store_mask[63:0]、word_idx[2:0]、amo_data[127:0]、amo_mask[15:0]、amo_cmp[127:0]、replace、pf_source[2:0]、access、id[5:0]）；`io_store_req`（vaddr[49:0]、addr[47:0]、data[511:0]、mask[63:0]、id[5:0]）；`io_atomic_req`（cmd[4:0]、vaddr[49:0]、addr[47:0]、word_idx[2:0]、amo_data[127:0]、amo_mask[15:0]、amo_cmp[127:0]）；`io_refill_req`（miss_id、occupy_way、miss_fail_cause_evict_btot、source、cmd、vaddr、addr、word_idx、amo_data/mask/cmp、pf_source、access、id）与 `io_refill_info`（store_data[511:0]、store_mask[63:0]、miss_param[1:0]、error_tl_denied/corrupt、refill_latency[15:0]）。
- SRAM 响应输入：`tag_resp_0..3[42:0]`、`meta_resp_0..3_coh_state[1:0]`、`extra_meta_resp_0..3`（error_tl_denied/corrupt、prefetch[2:0]、access、latency[15:0]）、`data_resp_0..31_raw_data[15:0]`、`data_ecc_0..31`（errorMask[15:0]、correctable、uncorrectable）；以及各握手 ready/valid：`io_tag_read*`、`io_data_readline*`（addr[47:0]、rmask[31:0]、way[1:0]）。
- 写/响应输出：`io_tag_write`（idx[7:0]、way_en[3:0]、tag[35:0]）、`io_data_write`（wmask[31:0]、data_0..31[15:0] 及 dup_0..31 valid/way_en/addr）、`io_meta_write`（idx、way_en、coh_state[1:0]）、`io_error_flag_write`、`io_prefetch_flag_write`、`io_access_flag_write`、`io_latency_flag_write`、`io_misstrack_install`；`io_replace_access`/`io_replace_way`、`io_store_block_req`、`io_sms_agt_evict_req`；`io_store_replay_resp`（valid、id[5:0]）、`io_store_hit_resp`（valid、id[5:0]）、`io_atomic_resp`（valid、source[3:0]、data[127:0]、miss、miss_id[3:0]、replay、error、tl_error_tl_denied/corrupt、ack_miss_queue、id[5:0]）；`io_miss_req`（source[3:0]、pf_source[2:0]、cmd[4:0]、addr[47:0]、vaddr[49:0]、vaddrAlias[1:0]、vaddrSet[7:0]、full_overwrite、word_idx[2:0]、amo_data[127:0]、amo_mask[15:0]、amo_cmp[127:0]、req_coh_state[1:0]、id[5:0]、isBtoT、occupy_way[3:0]、cancel、store_data[511:0]、store_mask[63:0]）；`io_wb`（valid/ready、param[2:0]、voluntary、hasData、corrupt、addr[47:0]、data[511:0]）；`io_probe_resp`（valid、id[2:0]、replay）；`io_evict_done`（valid、bits 1 位 local_evict_tag）；`io_error`（valid、errorPaddr[47:0]、severity[1:0]、errorSource）；`io_lrsc_locked_block`（valid、bits[47:0]）、`io_update_resv_set`、`io_block_lr`；`io_tag_evict`/`io_data_evict`（valid/ready、addr/vaddr/way_en/probe/probe_id）；`io_mainpipe_info_s2/s3_*`、`io_wbq_conflict_check`、`io_status_dup_0..71_*`、`io_perf_0..5_value[5:0]`。
- 接口假设与观察精度：
  - 该 RTL 的 `io_store_hit_resp` 仅导出 `valid` 与 `id[5:0]`，未导出旧资料所述 `miss` 位；store miss 的判定只能通过 `io_miss_req` 发出与 `store_hit_resp` 的同一 id 间接核对，`store_hit_resp.miss` 的完整语义在当前端口不可直接观察，记为观察限制而非删除需求。
  - `io_error` 以 `severity[1:0]` 与 `errorSource` 编码错误类型/去向；旧资料中的 `report_to_beu` 不是当前导出端口，按 `errorSource`/`severity` 实际语义核对并在报告中说明映射。
  - `io_probe_req_bits_probe_param` 为 2 位（当前基线），`io_probe_resp_bits_id` 为 3 位而请求 id 为 6 位；`io_atomic_resp_bits_id` 仅承载 `{5'h0, lrsc_valid}`。这些宽度差异影响比较器建模，不能按旧报告字段宽度照搬。
  - `io_status_dup_0..71`、`io_perf_*` 为旁路/性能输出，不作为功能预期的主要判据，仅核对与规格直接相关的可见副作用。

## 6. 残余与待确认

- `MP-RTL-01..03`：依据 `rtl-supplement.md` 与当前 RTL 推断，待设计方确认 local_evict 的系统合同（并发、仲裁、ECC 重入）。
- 伪错误注入、`tl_error` 注入时序、`sms`/`bloom_filter`、`replace_block` 与跨模块握手在规格中声明为范围外，报告中单列。
- 上述边界在 `docs/spec/verification/MainPipe.md` 中以 `out-of-domain`/`deferred` 场景和残余记录承接。

```yaml
kind: design
dut: MainPipe
behavior_groups:
- id: FG-STORE
  behavior: store 命中写回、字节掩码形态、miss 转 MSHR 与 replay、Branch→Trunk 增长阻塞
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-001
  responsibility: 本层 MainPipe；MSHR 分配与真实 refill 由 MissQueue 承接
  requirements:
  - MP-FP-001
  - MP-FP-002
  - MP-FP-003
  - MP-FP-004
  - MP-FP-015
- id: FG-AMO
  behavior: AMO 读改写、miss/反压与 CAS 宽度比较
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-005
  responsibility: 本层 MainPipe；AMO miss 后 refill 由 MissQueue 承接
  requirements:
  - MP-FP-005
  - MP-FP-006
  - MP-FP-014
- id: FG-PROBE
  behavior: probe 权限降级与写回、probe miss、local_evict 指定 way/状态选择与完成
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-007
  responsibility: 本层 MainPipe；ProbeQueue/WBQ 协议握手与外层 ECC evict 由上层承接
  requirements:
  - MP-FP-007
  - MP-FP-008
  - MP-RTL-01
  - MP-RTL-02
  - MP-RTL-03
- id: FG-REFILL
  behavior: refill 安装 tag/data/meta 与 flag、错误标记上报、prefetch 路径
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-009
  responsibility: 本层 MainPipe；真实 refill 数据与协议由 MissQueue/L2 承接
  requirements:
  - MP-FP-009
  - MP-FP-010
  - MP-FP-011
- id: FG-ADDR
  behavior: 地址索引分解、replacer 访问与 way 选择
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-012
  responsibility: 本层 MainPipe；replacer 选择结果由外围提供
  requirements:
  - MP-FP-012
- id: FG-LRSC
  behavior: LR/SC 保留集建立、SC 写回与清除
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-013
  responsibility: 本层 MainPipe；LR/SC 原子性跨核语义由上层承接
  requirements:
  - MP-FP-013
- id: FG-ERROR
  behavior: extra meta 错误与 tag/data ECC 错误上报及 corrupt 写回
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-016
  responsibility: 本层 MainPipe；BEU 处置与伪错误注入由上层承接
  requirements:
  - MP-FP-016
  - MP-FP-017
- id: FG-PIPE
  behavior: 同 set 连续请求的 set 冲突与 skid buffer 反压
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-018
  responsibility: 本层 MainPipe；Sbuffer 请求保持由上层承接
  requirements:
  - MP-FP-018
requirements:
- id: MP-FP-001
  statement: store 命中时 S3 产生 data_write 合并字节并返回带 id 的 store_hit_resp；命中不写 tag，meta_write 仅在 coh 变化时产生
  precondition: 合法 store 请求经 store_req 握手，tag 匹配且 way 的 coh 有写权限
  observation: S3 的 data_write wmask/data、meta_write、tag_write、store_hit_resp.valid/id
  timing: S0 接收，S1 比较/读行，S3 写回并响应
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-001
  basis: confirmed
- id: MP-FP-002
  statement: 每个被写 bank 都整 bank 覆盖时不读行；存在部分覆盖 bank 时发起 data_readline 且 rmask 指向该 bank，S3 保留未掩码字节
  precondition: 合法 store mask 形态：整 8B 字、单字节、整行 64B 等
  observation: S1 data_readline.valid/bits.rmask 与 S3 合并后行
  timing: S1 判据 bank_write & ~bank_full_write，S3 合并
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-002
  basis: confirmed
- id: MP-FP-003
  statement: store miss 时 S2 产生 miss_req（64B 对齐 addr、保留 vaddr、透传 data/mask/source/cmd/id，整行全 1 时 full_overwrite=1），S3 返回带请求
    id 的 store_hit_resp
  precondition: tag 不匹配或 coh 无权限且 MissQueue 接收
  observation: io_miss_req 字段、io_store_hit_resp.valid/id（当前端口未导出 miss 位，miss 由 miss_req 与 hit_resp 同 id 间接确认）
  timing: S2 发起 miss 请求，S3 响应
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-003
  basis: confirmed
- id: MP-FP-004
  statement: MissQueue 未 ready 或 WBQ 阻塞 miss 请求时 S2 产生 store_replay_resp（replay=1、miss=1、带 id），不产生 store_hit_resp
  precondition: 合法 store 命中/miss 路径上 io_miss_req_ready=0 或 io_wbq_block_miss_req=1
  observation: store_replay_resp.valid/id 及 store_hit_resp 是否保持无效
  timing: S2 反压路径
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-004
  basis: confirmed
- id: MP-FP-005
  statement: AMO 命中时 S2 将目标 8B 原值送 AMOALU，S3 返回包含目标字的 16B 窗口并写回 ALU 结果；按 bank 掩码合并未掩码字节，miss=0、replay=0
  precondition: 合法 atomic 请求，tag 命中且 coh 有权限
  observation: atomic_resp.data/miss/replay、data_write.wmask/data
  timing: S1 读行，S3 响应并写回
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-005
  basis: confirmed
- id: MP-FP-006
  statement: AMO miss 发起带 amo_data/amo_mask/amo_cmp/word_idx 的 miss_req，被接收当拍不返回 atomic_resp；refill 完成后 S3 唯一一次响应（miss=0，data
    为操作前窗口）；MQ 反压时返回 replay 响应（miss=1、replay=1、data=0）
  precondition: 合法 AMO 请求的 miss 与反压分支
  observation: miss_req 字段、atomic_resp.valid/data/miss/replay 的次数与内容
  timing: miss 完成后唯一响应；反压周期立即 replay
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-006
  basis: confirmed
- id: MP-FP-007
  statement: probe 命中按 probe_param 将 coh 降至 Trunk/Branch/Nothing 并产生 wb（param=TtoT/TtoB/TtoN、voluntary=0、脏行 hasData=1、need_data
    时带行数据）；meta_write 仅在 coh 变化时产生且 way_en 指向命中 way
  precondition: 合法 probe 命中且 tag 匹配
  observation: wb.valid/param/voluntary/hasData/data/addr、meta_write、最终 coh
  timing: S1 比较，S3 写 meta 并输出 wb
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-007
  basis: confirmed
- id: MP-FP-008
  statement: probe tag 不匹配时不产生 meta_write，wb 返回 NtoN 且 hasData=0
  precondition: 合法 probe miss
  observation: wb.valid/param/hasData 与 meta_write 是否保持无效
  timing: S3 汇报
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-008
  basis: confirmed
- id: MP-FP-009
  statement: refill 请求在 S0 接收、S2 采样 refill_info，S3 写 tag（paddr[47:12]、replacer way、set）、整行 data、meta（load→Trunk，store→Dirty），输出
    s3_refill_resp 并写 flag
  precondition: 合法 refill_req 与 refill_info 握手
  observation: tag_write/data_write/meta_write/flag_write、mainpipe_info.s3_refill_resp、replace_access
  timing: S0 接收，S2 采样信息，S3 写
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-009
  basis: confirmed
- id: MP-FP-010
  statement: refill 的 tl_denied/tl_corrupt 置位时 S3 写 error_flag_write 并产生一拍 io_error.valid（非 tag/data ECC 来源）；无错误时也写清零错误位
  precondition: 合法 refill 完成，refill_info.error 的四种组合
  observation: error_flag_write 字段、io_error.valid/errorSource/severity/errorPaddr
  timing: S3 与 meta 写同拍
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-010
  basis: confirmed
- id: MP-FP-011
  statement: prefetch 命中只更新 access flag；prefetch miss 以 PREFETCH_SOURCE/M_PFR/pf_source 进入 MissQueue，refill 安装时写 prefetch_flag_source
    与 access flag
  precondition: 合法 prefetch 请求及其 miss/refill
  observation: access_flag_write、prefetch_flag_write、miss_req.source/cmd/pf_source
  timing: 命中在 S3 更新 flag；miss 在 S2 发出
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-011
  basis: confirmed
- id: MP-FP-012
  statement: tag/meta 读 index 使用 get_dcache_idx(vaddr)；refill 向 replacer 发 replace_access 并以 replace_way 作为 way_en；store/AMO
    命中 way_en 为命中 way one-hot
  precondition: 合法地址覆盖 set 0/低位/高位/255 与 way 0..3
  observation: tag_read/meta_read idx、replace_access/way、tag_write/data_write/meta_write way_en
  timing: S1 读与 S3 写
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-012
  basis: confirmed
- id: MP-FP-013
  statement: M_XLR 命中返回窗口数据不写数据并在 S3 后建立保留集（valid=1、block_lr=1 阻止 probe）；M_XSC 仅在块地址匹配时写回并清除保留集，不匹配或 invalid_resv_set 后仍响应但不写数据
  precondition: 合法 LR/SC 请求与 invalid_resv_set 控制
  observation: atomic_resp.data、data_write 是否产生、lrsc_locked_block/update_resv_set/block_lr
  timing: S3 后更新保留集
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-013
  basis: confirmed
- id: MP-FP-014
  statement: AMOCAS B/H/W/D/Q 在 S1 读取目标宽度原值与 amo_cmp 比较：相等写 amo_data（B/H/W/D 按 bank 合并，Q 覆盖 16B 窗口），不等不写 data；atomic_resp.data
    始终为比较前窗口
  precondition: 合法 AMO CAS 请求，宽度由 cmd 指定
  observation: atomic_resp.data、data_write.wmask/data、比较结果
  timing: S1 读，S3 比较并写
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-014
  basis: confirmed
- id: MP-FP-015
  statement: store 命中 Branch 行按 BtoT 增长：miss_req.isBtoT=1 且 s2_next_evict_way 指向最低空闲 way；若 set 已有 >=3 个 BtoT way 则拒绝增长（miss_req.cancel=1
    并产生 store_replay_resp）
  precondition: store 命中 coh=Branch 的合法情形，set 中 BtoT 规模 0..3
  observation: miss_req.isBtoT/cancel/occupy_way、mainpipe_info.s2_next_evict_way、store_replay_resp
  timing: S2 增长/取消判据
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-015
  basis: confirmed
- id: MP-FP-016
  statement: 命中 way 的 extra_meta.error（denied/corrupt）在 S2 汇入 s2_error，S3 产生一拍 io_error.valid 且走非 BEU 报告语义（按 errorSource/severity
    实际编码核对），probe 仍完成降级/写回
  precondition: 合法 probe/store 命中 way 的 extra_meta 错误位
  observation: io_error.valid/errorSource/severity/errorPaddr 与 wb 完成
  timing: S3 与正常写回同拍
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-016
  basis: confirmed
- id: MP-FP-017
  statement: tag 读回 ECC 错误不视为命中（probe miss→NtoN 且 wb.corrupt=1）；data readline_error 使写回行 corrupt=1；两者产生 io_error.valid 且走
    BEU 报告语义（severity/errorSource 按实际编码核对），paddr 为块地址
  precondition: 合法 tag/data ECC 错误响应输入
  observation: wb.param/corrupt、io_error.valid/errorSource/severity/errorPaddr
  timing: S2/S3 错误汇入
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-017
  basis: confirmed
- id: MP-FP-018
  statement: 同 set 连续 store 出现 S0/S1/S2/S3 set 冲突时 store_req_ready 拉低，第二请求停在 skid buffer 后按序接受，写回 id/索引对应各自请求
  precondition: 合法背靠背同 set store 请求
  observation: store_req_ready 握手、两次响应 id、data_write/tag/meta 索引
  timing: 冲突期间保持请求，流水空出后接受
  source: docs/spec/design/functional-points-main-pipe.md#MP-FP-018
  basis: confirmed
- id: MP-RTL-01
  statement: local_evict probe 事务域：probe_req.local_evict=1，local_evict_tag 选 data/tag，clean_only 与 one-hot way_en，cmd=0x10、probe_param=2、probe_need_data=1，64B
    对齐 addr/vaddr 与 6-bit id 约束
  precondition: 单笔在途、无并发普通 probe/replace/miss、无 ECC 注入、复位完成
  observation: probe_req 握手、S1/S2/S3 事务跟踪与外部写回/完成输出
  timing: 按 S0..S3 真实握手
  source: MainPipe/inputs/reference/rtl-supplement.md#MP-RTL-01
  basis: inferred
  next_action: 向设计方确认 local_evict 事务域与生产者编码合同；当前按候选规格定向验证
- id: MP-RTL-02
  statement: local_evict 若所选路存在有效 meta 且未命中 clean_only & selected_extra_meta_error，则 S1 hit_way_en 等于请求 one-hot way；否则为 0；data_readline.way
    为所选路索引，clean_only 与所选错误同时出现时取消选路
  precondition: 候选 local_evict 单笔合法域，其他有效 way 可作干扰
  observation: S1 hit_way_en、data_readline.valid/way、所选 way 的 tag/coh/extra_meta/data
  timing: S1 选路与读行
  source: MainPipe/inputs/reference/rtl-supplement.md#MP-RTL-02
  basis: inferred
  next_action: 向设计方确认 clean_only 与 extra_meta 错误组合的合同及 S016 相关失败定位
- id: MP-RTL-03
  statement: 无 ECC recovery 的 local_evict probe 写回路径为 coh!=0 且需 io_wb_ready，coh=0 可直接退休；discard_clean_data=clean_only & coh!=3；正常退休时
    io_evict_done_valid 且 payload=local_evict_tag，不触发普通 probe_resp_valid
  precondition: 候选 local_evict 单笔合法域，wb_ready 可反压
  observation: io_wb_valid/ready、io_evict_done_valid/bits、io_probe_resp_valid、S3 完成
  timing: S2/S3 背压握手，释放 ready 后单次退休
  source: MainPipe/inputs/reference/rtl-supplement.md#MP-RTL-03
  basis: inferred
  next_action: 向设计方确认 local_evict 完成与 WBQ 背压合同；保留 ECC retry 独立路径待确认
checkpoints:
- id: CK-MP-001
  requirement: MP-FP-001
  stimulus: 在已驻留且 coh 允许写入的 way 上提交合法 store 请求
  observation: S3 data_write.wmask/data、meta_write、tag_write、store_hit_resp.valid/id
  comparison: 用独立 64B 行模型与旧行按掩码合并，逐字节比较并核对 id 与无 tag 写
- id: CK-MP-002
  requirement: MP-FP-002
  stimulus: 提交整 bank 覆盖、部分 bank 覆盖、整行覆盖的合法 store mask
  observation: data_readline.valid/rmask 与 S3 写回行
  comparison: 按 bank 全覆盖判据核对是否读行以及合并后整行逐字节结果
- id: CK-MP-003
  requirement: MP-FP-003
  stimulus: 提交 tag 不匹配或 coh 无权限的 store 且令 miss_req_ready=1
  observation: miss_req 字段、store_hit_resp.valid/id/miss
  comparison: 逐字段核对 miss_req 与独立预期并确认 hit_resp miss=1、无 data_write
- id: CK-MP-004
  requirement: MP-FP-004
  stimulus: 在 store miss 路径令 miss_req_ready=0 或 wbq_block_miss_req=1
  observation: store_replay_resp.valid/id、store_hit_resp.valid
  comparison: 核对 replay 响应 id 与字段、无 hit_resp 与无写副作用
- id: CK-MP-005
  requirement: MP-FP-005
  stimulus: 对命中行提交合法 AMO swap/add 请求
  observation: atomic_resp.data/miss/replay、data_write.wmask/data
  comparison: 用独立 16B 窗口与 ALU 结果逐字节比较响应和写回
- id: CK-MP-006
  requirement: MP-FP-006
  stimulus: 提交 AMO miss 并经 refill 完成；另做 miss_req_ready=0 反压
  observation: miss_req 字段、atomic_resp 次数/data/miss/replay
  comparison: 核对无当拍响应、refill 后唯一响应 data 为原窗口，反压返回 miss=1/replay=1/data=0
- id: CK-MP-007
  requirement: MP-FP-007
  stimulus: 对命中行提交 probe_param 的 toT/toB/toN 与 need_data 组合
  observation: wb.param/voluntary/hasData/data/addr、meta_write、coh
  comparison: 按独立 coh 降级表与行模型逐字段比较 wb 与 meta 写
- id: CK-MP-008
  requirement: MP-FP-008
  stimulus: 提交 tag 不匹配的合法 probe
  observation: wb.valid/param/hasData 与 meta_write.valid
  comparison: 核对 NtoN、hasData=0 且无 meta/tag/data 写
- id: CK-MP-009
  requirement: MP-FP-009
  stimulus: 提交合法 refill_req 与 refill_info（load/store 来源、不同 way/set）
  observation: tag_write/data_write/meta_write/flag_write、s3_refill_resp、replace_access
  comparison: 用独立行/标签模型逐字段比较 tag 值、way_en、整行数据与 coh
- id: CK-MP-010
  requirement: MP-FP-010
  stimulus: refill 错误组合 denied/corrupt 的 00/01/10/11
  observation: error_flag_write、io_error.valid/errorSource
  comparison: 核对错误位原样透传、无错误清零与 io_error 报告属性
- id: CK-MP-011
  requirement: MP-FP-011
  stimulus: prefetch 命中与 miss（不同 pf_source）及其 refill 安装
  observation: access_flag_write、prefetch_flag_write、miss_req.source/cmd/pf_source
  comparison: 核对命中只写 access flag 与 miss/refill 字段及 flag 来源
- id: CK-MP-012
  requirement: MP-FP-012
  stimulus: 覆盖 set 0/低位/高位/255 与 way 0..3 的 store/AMO/refill
  observation: tag_read/meta_read idx、replace_access/way、各写 way_en
  comparison: 按独立地址索引函数与 way one-hot 逐字段比较
- id: CK-MP-013
  requirement: MP-FP-013
  stimulus: LR 命中、SC 匹配、SC 不匹配、invalid_resv_set 后 SC
  observation: atomic_resp.data、data_write、lrsc_locked_block/update_resv_set/block_lr
  comparison: 按保留集独立模型核对写回有无与保留集状态
- id: CK-MP-014
  requirement: MP-FP-014
  stimulus: AMOCAS 比较相等与不相等
  observation: atomic_resp.data、data_write.wmask/data
  comparison: 按独立宽度/掩码模型比较响应窗口与写回字节，确认不等不写
- id: CK-MP-015
  requirement: MP-FP-015
  stimulus: 命中 Branch 行且 set BtoT 规模 0/3 等情形
  observation: miss_req.isBtoT/cancel、s2_next_evict_way、store_replay_resp
  comparison: 按独立占用计数核对增长/拒绝与下一驱逐 way 选择
- id: CK-MP-016
  requirement: MP-FP-016
  stimulus: 命中 way 的 extra_meta denied/corrupt 置位并执行 probe/store
  observation: io_error.valid/errorSource/errorPaddr 与正常完成输出
  comparison: 核对一拍错误报告、非 BEU 路径及降级/写回仍完成
- id: CK-MP-017
  requirement: MP-FP-017
  stimulus: tag ECC 错误响应与 data readline ECC 错误输入
  observation: wb.param/corrupt、io_error.valid/report/errorPaddr
  comparison: 核对 tag 错按 miss 处理、corrupt 标记与 BEU 路径上报
- id: CK-MP-018
  requirement: MP-FP-018
  stimulus: 背靠背提交同 set store
  observation: store_req_ready、两次响应 id、data_write/tag/meta 索引
  comparison: 核对请求按序接受、id 与每次写回索引一致、无丢失重复
- id: CK-MP-019
  requirement: MP-RTL-01
  stimulus: 按 rtl-supplement 候选域提交单笔 local_evict probe（data/tag、clean_only、way one-hot）
  observation: probe_req 握手、S1/S2/S3 跟踪、wb 与 evict_done
  comparison: 按候选规格预期核对接受、写回/完成与无普通 probe 响应
- id: CK-MP-020
  requirement: MP-RTL-02
  stimulus: local_evict 指定 way 与其它有效 way 干扰、clean_only 与所选 extra_meta 错误组合
  observation: S1 hit_way_en、data_readline.way、所选 way 数据与错误
  comparison: 核对指定 way 选中/取消选路及数据来源与 clean_only 两方向
- id: CK-MP-021
  requirement: MP-RTL-03
  stimulus: local_evict 有效 meta/脏路/无效 meta 与 wb_ready 反压时间窗
  observation: io_wb_valid/ready、io_evict_done_valid/bits、io_probe_resp_valid
  comparison: 按候选规格核对 coh=0 直接退休、coh!=0 等 ready、单次 evict_done 与 payload
```
