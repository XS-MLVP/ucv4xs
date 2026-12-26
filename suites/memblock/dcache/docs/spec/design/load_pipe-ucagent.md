
# LoadPipe 设计规格

## 1. 本次 DUT、参数与版本

| 项 | 值 |
| --- | --- |
| DUT | `LoadPipe`（DCache 3 级 load 流水，`ldu_0` 实例同型） |
| 基线 / 配置 | 香山 `public-9b0eeb0a5`（commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`），DefaultConfig |
| 受验 RTL | `rtl/load_pipe/LoadPipe.sv`（SHA-256 `979bba009d51c2e0a13036416a28214827b2520d926145f9ccb7720ac9a9806c`）、`rtl/load_pipe/DCacheEccDetect_160.sv`（SHA-256 `a52f134a2c9ed55e352da57814963c36ad0d59140a4e98fc3c58342a3aeb03a8`） |
| 构建配方 | `simulator=verilator`，`source_file=rtl/load_pipe/LoadPipe.sv`，`top=LoadPipe`，`filelist=[rtl/load_pipe/DCacheEccDetect_160.sv]`，`include_dirs=[LoadPipe/inputs/rtl]` |
| 资料模式 | `provided`；启动时盘点清单见 `ut_project/results/input_inventory.json` |

资料与实现身份来自 `LoadPipe/inputs/README.md`、`LoadPipe/inputs/provenance.json` 与 `UTProject(action="inspect")` 的指纹。

## 2. 责任边界

LoadPipe 负责一笔 LSU 请求在 S0→S1→S2 三级流水中的地址分解、tag/meta/bank-data 读请求、命中判定、S2 响应字段、miss 请求与抑制、speculative miss 查询，以及 S3 的延迟错误/evict/flag 副作用。

| 行为族 | 本层责任 | 上层或环境承接 |
| --- | --- | --- |
| 请求接收与流水时序 | S0 接受请求并发出 tag/meta 读；S1 采样 tag/meta 与 bank-data；S2 输出响应 | 上游 LSU 保证合法命令/地址/掩码；S1/S2 时序由本层寄存器决定 |
| 地址与掩码分解 | 生成 tag/meta idx、bankMask、bank-data 地址、miss addr/vaddr/alias/set | 上游提供一致的 vaddr 与 TLB 副本 paddr；地址函数由独立模型计算 |
| tag 命中与 ECC | 4 路 tag 比较、meta 有效性与 ECC 检测、way_en 掩码、tag error 分类 | tag SRAM 的编码与 ECC 码字由环境按 SECDED 合同提供；真实 tag array 行为不在本 DUT |
| miss 请求与确认 | 产生 miss 请求字段、speculative grant 关联、cancel/handled/nack | MissQueue 提供 `miss_req_ready`、`miss_resp_id/handled`；是否接受由上层决定 |
| kill 与冲突 | S1 kill 丢弃、S2 kill 取消、bank/rr 冲突与 occupy_fail 输出 | 上层按 replay/nack 字段处理重放 |
| 延迟副作用 | S3 延迟错误、evict、access/prefetch/latency flag、counter-filter 查询与入队、perf 计数 | 下游 SRAM/flag/CounterFilter 消费；本层只负责发出 |
| 未纳入或待确认 | WPU 不在本版端口；3 条 LoadPipe 间仲裁属于 BankedDataArray/DCache 顶层；重复 tag 多路命中合法性、上游命令集合、部分旁路的系统语义待设计方确认 | 需要时由系统级或对应 DUT 验证承接 |

## 3. 合法输入与前提

- 复位后 `io_tag_read_ready` 控制 S0 接受；`io_lsu_req_valid && io_tag_read_ready` 时接受。
- 合法请求由上游 LSU 产生：`cmd`、`instrtype`、`mask`、`vaddr` 与 `vaddr_dup`、TLB 副本 `io_lsu_s1_paddr_dup_lsu/dcache` 保持页内偏移一致；`load128Req` 时低 4 位对齐。
- tag 响应 43 bit 为 SECDED 码字，低 36 bit 为物理 tag；meta `coh_state` 非零表示该路有效。错误注入用例单独标注并只驱动协议允许的错误位。
- 本工程只通过公开端口驱动/观察，不修改受验 RTL，不降低覆盖目标或扩大豁免。

## 4. 主要风险与待确认项

1. 新 RTL 增加 tag ECC（`DCacheEccDetect_160`），旧基线环境直接写 tag 会随机产生 ECC 错误；必须按独立 SECDED 合同生成合法码字，并单测错误分支。
2. 旧功能点文档称 `req_ready` 在 S1 占用时反压，而当前 RTL `io_lsu_req_ready = io_tag_read_ready`，需以真实 RTL 记录差异并单列待确认。
3. 多路重复 tag 的 way_en 为按位或、coh_state 按位或，合法性/期望 one-hot 约束待设计方确认（`LP-RTL-01` 为 inferred）。
4. S2 kill、`occupy_fail`、BtoT、延迟错误与 evict 的优先级和副作用缺少设计 owner 逐条确认，均为 inferred/open。
5. 旧基线 PASS 与旧覆盖数字仅作参考，不能外推到当前 RTL。

## 5. 覆盖目标与退出条件

- 功能覆盖：按设计规格定义的全部正式功能组目标 100%；待确认/出域项保留范围与依据，不制造命中。
- 原生覆盖：沿用任务默认阈值（行 99%、分支 99%、翻转 90%）；每个零点按独立依据处置，必验缺口保持 `gap`，不靠删 bin、降低 goal 或扩大豁免取得绿色。
- 硬件通过交付条件：全部 active 场景在真实 DUT 上执行，比较器使用独立预期且通过；功能覆盖达标；原生覆盖达标或缺口有独立依据；真实 FAIL/ERROR/UNCERTAIN 保留并归因。
- 报告交付条件：若存在未确认规范、必测缺口或真实失败，如实披露未完成范围、证据位置和下一步，不宣称硬件通过。

```yaml
kind: design
dut: LoadPipe
behavior_groups:
- id: FG-LP-REQ
  behavior: 请求接收、三级流水时序、地址与掩码分解、命中数据拼接、冲突输出、复位与多路命中特征。
  source: docs/spec/design/functional-points-load-pipe.md#LP-FP-001
  responsibility: 本层 LoadPipe；上游 LSU 提供合法请求与一致地址副本，tag/meta/bank SRAM 提供响应，3 条 LoadPipe 间仲裁不由本层证明。
  requirements:
  - LP-FP-001
  - LP-FP-002
  - LP-FP-003
  - LP-FP-006
  - LP-FP-007
  - LP-RST-001
  - LP-RTL-01
  - LP-RTL-11
- id: FG-LP-MISS
  behavior: miss 请求字段、handled/suppression、speculative miss 查询与 grant 关联、coherence 升级/BtoT/occupy_fail、S1/S2 kill 取消。
  source: docs/spec/design/functional-points-load-pipe.md#LP-FP-004
  responsibility: 本层 LoadPipe；MissQueue 决定接收与 handled，上层处理 replay/nack。
  requirements:
  - LP-FP-004
  - LP-FP-005
  - LP-FP-008
  - LP-RTL-03
  - LP-RTL-04
  - LP-RTL-05
- id: FG-LP-ECC
  behavior: tag SECDED 检测与 evict，S3 延迟错误/ecc_replay、TL 错误与 data evict。
  source: LoadPipe/inputs/reference/rtl-supplement.md#LP-RTL-02
  responsibility: 本层 LoadPipe 与实例化 DCacheEccDetect_160；tag SRAM 的合法码字由环境提供。
  requirements:
  - LP-RTL-02
  - LP-RTL-08
- id: FG-LP-SIDE
  behavior: mtrack S0/S2 更新、vaddr alias/set 与地址副本、access/prefetch/latency flag 与 counter filter、perf 计数。
  source: rtl/load_pipe/LoadPipe.sv
  responsibility: 本层 LoadPipe 发出副作用信号；下游 mtrack、flag、CounterFilter 与 perf 消费者承接。
  requirements:
  - LP-RTL-06
  - LP-RTL-07
  - LP-RTL-09
  - LP-RTL-10
requirements:
- id: LP-FP-001
  statement: S0 在 req_valid 且 tag_read_ready 有效时接受请求，同拍发出 tag/meta 读；S1 采样 tag/meta 与 bank-data 响应；S2 输出 data/miss/handled/mshr_id
    等响应字段，S0 到 S2 固定两拍。
  precondition: 复位已释放，请求合法，无 kill；上游在 S1 提供对应 tag/meta 与 bank-data 响应。
  observation: S0 的 req_ready、tag/meta read valid 与 idx；S1 的 tag/meta/bank read 信号；S2 的 resp.data/miss/mshr_id/handled/meta_prefetch
    及 miss_req 字段。
  timing: S0 接受；S1 响应采样；S2 输出结果；无 resp valid 端口，按固定相位在 S2 采样。
  source: docs/spec/design/functional-points-load-pipe.md#LP-FP-001
  basis: confirmed
- id: LP-FP-002
  statement: tag/meta 读 idx 等于 get_dcache_idx(vaddr)（vaddr[47:12] 两两异或哈希与 vaddr[11:6] 拼接）；miss 请求 addr 为 64B 对齐物理地址，vaddr
    保留虚拟地址。
  precondition: 合法 vaddr 与 TLB 副本 paddr 保持页内偏移一致。
  observation: S0 tag_read_bits_idx 与 meta_read_bits_idx；S2 miss_req_bits_addr 与 miss_req_bits_vaddr。
  timing: idx 在 S0 组合可见；miss addr/vaddr 在 S2 有效。
  source: docs/spec/design/functional-points-load-pipe.md#LP-FP-002
  basis: confirmed
- id: LP-FP-003
  statement: S1 用 tag_resp 与 paddr tag 比较并要求命中路 coh_state 有效；S2 resp.miss 等于无任何 tag 匹配；命中时 resp.data 为 8 个 16-bit bank 原始数据按
    bank0 到 bank7 拼接的 128-bit 值，banked_data_read.way_en 为命中路掩码。
  precondition: S1 提供合法 tag/meta 响应；当前 RTL 还要求命中路 tag ECC 无错（ECC 新增条件见 LP-RTL-02）。
  observation: S1 banked_data_read_bits_way_en 与 bankMask；S2 resp.data 与 resp.miss。
  timing: way_en 在 S1；resp.data/miss 在 S2 采样。
  source: docs/spec/design/functional-points-load-pipe.md#LP-FP-003
  basis: confirmed
- id: LP-FP-004
  statement: miss 时 io_miss_req.valid 为 1，携带 source/cmd/block addr/vaddr/vaddrSet/vaddrAlias/coh/occupy_way/cancel/isSpecMiss；mshr_full
    只抑制 speculative 预留不抑制普通 miss 请求；wbq_block_miss_req 不抑制请求但使 handled 为 0；miss_resp.handled 且请求被 MissQueue 接收时 resp.handled
    为 1，否则上层 replay；resp.mshr_id 直接来自 miss_resp_id。
  precondition: S1/S2 提供合法 miss 响应与 MissQueue 握手信号；无 kill。
  observation: S2 miss_req valid/字段、resp.handled、resp.mshr_id、io_lsu_s2_mq_nack。
  timing: S2 输出；miss 请求握手与 resp.handled 同拍。
  source: docs/spec/design/functional-points-load-pipe.md#LP-FP-004
  basis: confirmed
- id: LP-FP-005
  statement: s1_kill 在 S1 丢弃请求使其不进入 S2；s2_kill 取消 S2 的 miss 请求；kill 后不产生新的 miss 请求且不更新 mtrack。
  precondition: 存在已接受的在途请求，kill 在其 S1 或 S2 周期施加。
  observation: S2 miss_req valid/cancel/handled/mq_nack；io_mtrack_s2_valid；后续周期无残留请求。
  timing: S1 kill 阻止 S2 有效；S2 kill 在 S2 组合取消并影响 S3 副作用。
  source: docs/spec/design/functional-points-load-pipe.md#LP-FP-005
  basis: confirmed
- id: LP-FP-006
  statement: bank_conflict_slow 在 S2 反映为 io_lsu_s2_bank_conflict=1；rr_bank_conflict_slow 反映为 io_lsu_s2_rr_bank_conflict=1，用于上层
    replay。
  precondition: 合法请求在 S2 且对应 slow 冲突输入为 1。
  observation: S2 的 io_lsu_s2_bank_conflict 与 io_lsu_s2_rr_bank_conflict。
  timing: S2 组合反映对应输入。
  source: docs/spec/design/functional-points-load-pipe.md#LP-FP-006
  basis: confirmed
- id: LP-FP-007
  statement: 普通 load 的 bankMask 由 vaddr 与字节 mask 决定；load128Req=1 时强制覆盖整个 16B vword（bank 掩码扩大）；lqIdx 透传到 bank data 读请求。
  precondition: 合法 mask 与 vaddr；load128Req 时地址低 4 位对齐。
  observation: S1 banked_data_read_bits_bankMask、addr/addr_dup、lqIdx_flag/value。
  timing: S1 输出，来自 S0 请求寄存。
  source: docs/spec/design/functional-points-load-pipe.md#LP-FP-007
  basis: confirmed
- id: LP-FP-008
  statement: speculative miss 只有在 S2 收到 spec_query_grant_valid 时把 miss_req.isSpecMiss 置 1；未获得预留的 speculative 候选不产生带 isSpecMiss
    的 miss 请求。
  precondition: S1 发起 speculative miss 查询，S2 提供 grant 输入；无 tag error、TL error、BtoT occupy_fail 与 kill。
  observation: S2 miss_req_bits_isSpecMiss、spec_query_grant_valid、miss_req_bits_id。
  timing: S2 组合判断。
  source: docs/spec/design/functional-points-load-pipe.md#LP-FP-008
  basis: confirmed
- id: LP-RST-001
  statement: 复位为异步高有效，清除 s1_valid、s2_valid、s2_valid_dup，使复位后不产生来自旧请求的 miss 请求、mtrack 更新或 S3 副作用。
  precondition: 时钟运行，reset 在任意时刻拉高后释放。
  observation: 复位释放后若干周期的 miss_req_valid、mtrack_s2_valid、access/prefetch/latency flag、evict 与 perf 输出。
  timing: reset 上升沿立即清零有效位；释放后在时钟沿推进。
  source: rtl/load_pipe/LoadPipe.sv
  basis: inferred
  next_action: 请设计 owner 确认 LoadPipe 异步复位合同及复位释放后的清扫等待要求。
- id: LP-RTL-01
  statement: 多路重复 tag 命中时，各路匹配位 m[i] 由 tag 相等、该路有效且无 tag 错误共同决定；banked_data_read.way_en={m[3],m[2],m[1],m[0]}，总匹配为各位或，命中 meta
    一致性状态为各命中路 coh_state 按位或。
  precondition: 复位后单笔合法 load 被接受，S1 地址 DC/LSU 副本一致，四路 tag/meta 按 S1 时序驱动且 tag ECC 正确。
  observation: S1 io_banked_data_read_bits_way_en；S2 resp.miss/miss_req 字段；命中路 coh_state 参与结果。
  timing: S1 组合匹配，S2 寄存结果。
  source: LoadPipe/inputs/reference/rtl-supplement.md#LP-RTL-01
  basis: open
  next_action: 重复 tag 激励的系统合法性和应否 one-hot/报错待设计 owner 确认；确认前多路命中只作 RTL 特征记录，不作为正式验收依据。
- id: LP-RTL-02
  statement: tag 响应为 43-bit SECDED 码字；干净码字须偶校验且零 syndrome；单比特错误标记 correctable 并使该路不参与命中，S2 tag_error 取消 miss 请求并置 mq_nack，S2
    产生 tag_evict（仅 correctable 且无 uncorrectable、无 kill），S3 产生 ecc_replay_delayed；双比特错误标记 uncorrectable，S3 产生 error_delayed，不产生
    tag_evict。
  precondition: 合法请求与 coh_state 非零的路，按 SECDED 合同驱动干净码字或单/双比特翻转；无 kill。
  observation: S2 miss_req cancel/handled、io_lsu_s2_mq_nack、io_tag_evict_valid/way_en/addr/vaddr；S3 io_lsu_resp_bits_error_delayed、ecc_replay_delayed。
  timing: S1 检测，S2 寄存错误标志与 evict，S3 输出延迟错误。
  source: rtl/load_pipe/LoadPipe.sv
  basis: inferred
  next_action: 请设计 owner 确认 tag ECC 码定义、错误分类与 evict/延迟错误响应合同。
- id: LP-RTL-03
  statement: coherence 许可索引 r=(cmd_cat<<2)|hit_coh_state，许可集合为 {1,2,3,6,7,14,15}，下一状态表为 [0,1,2,3,1,2,2,3,0,0,0,0,1,2,3,3]；S1
    有效且不满足 tag match、许可与 coh 等于下一状态三条件时产生 miss 发送候选；isBtoT 在下一状态为 2、无当前许可且 LSU 地址副本干净 tag 匹配时为 1；occupy_fail 且 isBtoT 时 cancel=1、handled=0、mq_nack=1，非
    BtoT 的 occupy_fail 不取消。
  precondition: 合法 cmd、coh_state 与地址副本；错误注入关闭。
  observation: S2 miss_req valid/isBtoT/req_coh_state/occupy_way/cancel、resp.handled、mq_nack。
  timing: S1 计算，S2 输出。
  source: LoadPipe/inputs/reference/rtl-supplement.md#LP-RTL-03
  basis: inferred
  next_action: 请设计 owner 确认合法 cmd/coherence 编码、BtoT 上游可达性与重试合同。
- id: LP-RTL-04
  statement: S2 取消条件 cancel = s2_kill | s2_tag_error | s2_btot_occupy_fail；对无错误且无 occupy_fail 的 S2 kill，具备发送条件的 miss 请求 valid
    仍可能为 1 而 cancel 必须为 1，handled 必须为 0，io_mtrack_s2_valid 必须为 0；真实 miss 时 io_lsu_s2_mq_nack 为 1。
  precondition: 真实 miss 或命中请求到达 S2，在 S2 周期施加 kill，提供 ready/handled 组合对照。
  observation: S2 miss_req valid/cancel、resp.handled、mq_nack、mtrack_s2_valid；后续周期清空与下一笔不受影响。
  timing: S2 组合；S3 与后续周期无残留。
  source: LoadPipe/inputs/reference/rtl-supplement.md#LP-RTL-02
  basis: inferred
  next_action: 请设计 owner 确认 S2 kill 的取消、nack 与 mtrack 抑制合同。
- id: LP-RTL-05
  statement: io_spec_query_req_valid = io_specmiss & ~io_mshr_full & s1_valid & ~io_lsu_s1_kill；请求携带 s1_vaddr、paddr_dup_dcache
    与按 cmd 类别计算的 grow；miss_req.id = {2'b0, spec_query_grant_bits}；isSpecMiss 还要求 s2_valid、grant_valid、非 tag match、无 TL/tag
    错误、无 BtoT occupy_fail 且无 S2 kill。
  precondition: S1 有效请求与 io_specmiss/mshr_full 合法输入。
  observation: S1 io_spec_query_req_valid 与 bits；S2 miss_req_bits_id/isSpecMiss。
  timing: S1 请求，S2 关联 grant。
  source: rtl/load_pipe/LoadPipe.sv
  basis: inferred
  next_action: 请设计 owner 确认 io_specmiss 与旧文档 specmiss.valid&&candidate 的映射及 grow 编码。
- id: LP-RTL-06
  statement: io_mtrack_s0_valid = s0_valid & ~load128Req & cmd==0 & instrtype==0，vaddr=s0_req_vaddr；io_mtrack_s2_valid = s2_valid
    & ~s2_kill & ~tag_error & 无 TL error & ~load128Req & cmd==0 & instrtype==0 & tag_match & 有许可 & coh==下一状态，bits_vaddr=s2_vaddr、bits_way=s2_real_way_en。
  precondition: 合法请求，错误注入关闭。
  observation: S0/S2 mtrack valid 与 vaddr/way。
  timing: S0 与 S2 各自有效。
  source: rtl/load_pipe/LoadPipe.sv
  basis: inferred
  next_action: 请设计 owner 确认 mtrack 消费者合同与 cmd/instrtype 编码。
- id: LP-RTL-07
  statement: miss_req.vaddrAlias 为 vaddr[47:12] 两两异或结果，vaddrSet={alias, vaddr[11:6]}；S2 vaddr 低 6 位来自 TLB 副本 paddr_dup_lsu（load128
    低 4 位清零）；banked_data_read.addr 使用 s1_vaddr[47:6] 与上述低 6 位，addr_dup 使用 vaddr_dup[47:6] 与 paddr_dup_dcache 低 6 位。
  precondition: 合法 vaddr/vaddr_dup 与 paddr 副本保持页内偏移一致。
  observation: S1 banked_data_read_bits_addr/addr_dup；S2 miss_req_bits_vaddr/vaddrAlias/vaddrSet。
  timing: S1 与 S2 输出。
  source: rtl/load_pipe/LoadPipe.sv
  basis: inferred
  next_action: 请设计 owner 确认 alias/set 定义与地址副本一致性前提。
- id: LP-RTL-08
  statement: S3 延迟错误与 evict：error_delayed 覆盖 tag/data uncorrectable（clean-data 特例除外）与 TL denied/corrupt，且仅在 s3_hit 或 s3_tag_error
    且 s3_valid 时有效；ecc_replay_delayed 覆盖 correctable 或 clean-state uncorrectable；tag_evict_valid 仅在 correctable-only 且无 kill；data_evict_valid
    覆盖 data correctable 或 clean-state uncorrectable，clean_only 由 s3_clean_data_uec 决定；clean_data_uec_permission = hit coh
    != 3 且无 tag error 且无 TL error。
  precondition: 合法请求在 S3 有效，按场景提供延迟 ECC/TL 错误输入与命中状态。
  observation: S3 error_delayed、ecc_replay_delayed、tl_error_delayed_tl_denied/corrupt、tag_evict_*、data_evict_*。
  timing: S3 输出；evict 在 S2/S3 对应周期。
  source: rtl/load_pipe/LoadPipe.sv
  basis: inferred
  next_action: 请设计 owner 确认延迟错误优先级、clean-state 策略与 evict 合同。
- id: LP-RTL-09
  statement: meta_prefetch 为匹配路 extra_meta_resp prefetch 的按位或；access_flag_write_valid = s3_valid & s3_hit & instrtype!=3 &
    ~s3_kill；replace_access_valid = s3_valid & s3_hit & ~s3_kill；prefetch_flag_write、latency_flag_write、counter_filter_query_req/enq
    由 s3_hit & instrtype!=3 & ~kill & hit_prefetch[2:1]!=0 触发，query_resp 抑制 enq 与 flag 写；idx 为 hash(vaddr)，way 由命中路编码。
  precondition: 合法请求与匹配路 meta 响应，提供 counter_filter_query_resp 对照。
  observation: S2 resp.meta_prefetch；S3 access/prefetch/latency flag、replace_access、counter_filter 输出。
  timing: S2 meta_prefetch；S3 副作用。
  source: rtl/load_pipe/LoadPipe.sv
  basis: inferred
  next_action: 请设计 owner 确认 prefetch flag/counter filter 协议与 way 编码。
- id: LP-RTL-10
  statement: perf_0..6 为对应事件延迟两拍的脉冲：perf_0=s0_valid；perf_1=s2_valid&replay；perf_2=replay&nack_data；perf_3=replay&nack_no_mshr；perf_4=replay&bank_conflict_slow；perf_5=s2_valid&instrtype!=3；perf_6=s2_valid&instrtype!=3&real_miss。
  precondition: 合法请求与对应 replay/冲突/类型条件。
  observation: S4 对应周期 perf_0..6_value。
  timing: 事件后两拍输出单周期脉冲。
  source: rtl/load_pipe/LoadPipe.sv
  basis: inferred
  next_action: 请设计 owner 确认 perf 事件定义与计数口径。
- id: LP-RTL-11
  statement: 旧功能点文档称 req_ready 在 S1 占用时反压；当前 RTL 为 io_lsu_req_ready = io_tag_read_ready，没有基于 S1 占用的反压。
  precondition: 连续请求或 S1 占用时观察 req_ready。
  observation: S0/S1 连续请求下 io_lsu_req_ready 与 tag/meta 读接受情况。
  timing: S0 组合。
  source: docs/spec/design/functional-points-load-pipe.md#LP-FP-001
  basis: open
  next_action: 请设计 owner 确认 S1 占用反压是否为已废弃旧文档要求或新 RTL 缺口。
checkpoints:
- id: CK-LP-FP-001
  requirement: LP-FP-001
  stimulus: 复位后合法请求在 req_valid 且 tag_read_ready 有效时送入 S0，并在 S1 提供对应 tag/meta/bank-data 响应。
  observation: S0 req_ready、tag/meta read valid 与 idx；S1 tag/meta/bank read valid/way/bankMask/addr；S2 resp.data/miss/mshr_id/handled/meta_prefetch
    与 miss_req 字段。
  comparison: 与独立时序模型比较 S0 接受、S1 读请求与 S2 输出相位及字段；两拍后观察并结清唯一在途事务。
- id: CK-LP-FP-002
  requirement: LP-FP-002
  stimulus: 送入带明确 vaddr 与一致 TLB 副本 paddr 的合法请求（命中与 miss 各一）。
  observation: S0 tag/meta idx；S2 miss_req.addr/vaddr。
  comparison: idx 与独立 dcache_index 哈希比较；miss.addr 与 paddr 向下 64B 对齐比较，miss.vaddr 与输入 vaddr 比较。
- id: CK-LP-FP-003
  requirement: LP-FP-003
  stimulus: 四路逐一构造 clean tag ECC、coh_state 非零的命中请求，以及无 tag 匹配的 miss 请求。
  observation: S1 banked_data_read.way_en；S2 resp.data 与 resp.miss。
  comparison: way_en 与命中路 one-hot 比较；data 与 bank0..bank7 拼接的独立期望比较；miss 与是否有匹配路比较。
- id: CK-LP-FP-004
  requirement: LP-FP-004
  stimulus: 合法 miss 下组合 mshr_full、wbq_block_miss_req、miss_handled、miss_req_ready 与 miss_id。
  observation: S2 miss_req valid 与 source/cmd/addr/vaddr/vaddrSet/vaddrAlias/coh/occupy_way/cancel/isSpecMiss；resp.handled/mshr_id；mq_nack。
  comparison: 按独立字段公式与握手公式比较；mshr_full 不抑制请求、wbq 仅清 handled、handled=ready&valid&~cancel&~wbq&miss_resp_handled。
- id: CK-LP-FP-005
  requirement: LP-FP-005
  stimulus: 命中与 miss 请求分别配对施加 s1_kill 与 s2_kill。
  observation: S2/S3 的 miss_req valid/cancel/handled、mtrack_s2_valid 与后续周期输出。
  comparison: kill 后无对应 miss 请求与 mtrack 更新，且下一笔不受影响；与未 kill 对照比较。
- id: CK-LP-FP-006
  requirement: LP-FP-006
  stimulus: 在 S2 分别置位 bank_conflict_slow 与 rr_bank_conflict_slow，并保留全零对照。
  observation: S2 io_lsu_s2_bank_conflict 与 io_lsu_s2_rr_bank_conflict。
  comparison: 两输出分别与对应 slow 输入相等；全零对照均为 0。
- id: CK-LP-FP-007
  requirement: LP-FP-007
  stimulus: 覆盖单字节、连续字节、全掩码与 load128Req=1 的不同 vaddr，并变化 lqIdx_flag/value。
  observation: S1 banked_data_read.bankMask、addr/addr_dup、lqIdx_flag/value。
  comparison: bankMask 与独立掩码/地址公式比较；load128 掩码为 16B 覆盖；addr/addr_dup 与输入地址副本比较；lqIdx 与输入相等。
- id: CK-LP-FP-008
  requirement: LP-FP-008
  stimulus: 对 miss 请求分别提供 specmiss/grant_valid=0/1 与 mshr_full 组合。
  observation: S2 miss_req.isSpecMiss、spec_query_grant_valid、miss_req.id。
  comparison: 仅 grant_valid 且无错误/取消时 isSpecMiss=1；id 低 4 位与 grant_bits 比较；未确认候选 isSpecMiss=0。
- id: CK-LP-RST-001
  requirement: LP-RST-001
  stimulus: 在途请求进行中或 S3 副作用周期拉高 reset 后释放。
  observation: 复位释放后 miss_req_valid、mtrack_s2_valid、flag、evict 与 perf 输出。
  comparison: 比较为无旧请求残留；复位后新请求可正常推进。
- id: CK-LP-RTL-01
  requirement: LP-RTL-01
  stimulus: 构造单路匹配对照与两路以上重复 tag 且 coh 相同的请求（open 特征记录）。
  observation: S1 way_en；S2 resp.miss 与 miss_req 字段。
  comparison: 按匹配位逐位比较 way_en 与各匹配路 OR；记录 multi-hot 现象，是否 one-hot 待确认前不作正式验收依据。
- id: CK-LP-RTL-02
  requirement: LP-RTL-02
  stimulus: 同一 tag 构造干净码字、单比特翻转、双比特翻转，coh_state 非零。
  observation: S2 cancel/handled/mq_nack、tag_evict_valid/way_en；S3 error_delayed/ecc_replay_delayed。
  comparison: 与独立 SECDED 分类比较：干净无错；单比特 correctable 触发 tag_evict 与 ecc_replay_delayed；双比特 uncorrectable 触发 error_delayed 且无
    tag_evict；对应路不参与命中。
- id: CK-LP-RTL-03
  requirement: LP-RTL-03
  stimulus: 构造 cmd=0x1、coh=1、干净匹配 tag 的 BtoT 候选，并配对 occupy_fail=0/1；另构造非 BtoT 请求 occupy_fail=1 对照。
  observation: S2 miss_req.valid/isBtoT/req_coh_state/occupy_way/cancel、resp.handled、mq_nack。
  comparison: 与独立许可索引表及 BtoT 条件比较；BtoT+occupy_fail 时 cancel=1/handled=0/mq_nack=1；非 BtoT occupy_fail 不取消。
- id: CK-LP-RTL-04
  requirement: LP-RTL-04
  stimulus: 真实 miss 在 S2 施加 s2_kill，配对 ready/handled 与 kill=0/1，并随后发送下一笔请求。
  observation: S2 miss_req.valid/cancel、resp.handled、mq_nack、mtrack_s2_valid；后续周期清空。
  comparison: kill 请求 cancel=1、handled=0、mq_nack=1、mtrack=0；下一笔正常对照不受前笔 kill 影响。
- id: CK-LP-RTL-05
  requirement: LP-RTL-05
  stimulus: 在 S1 变化 io_specmiss、mshr_full、s1_kill 与 cmd，并在 S2 变化 grant_valid/bits。
  observation: S1 spec_query_req_valid 与 vaddr/paddr/grow；S2 miss_req.id/isSpecMiss。
  comparison: 请求有效与字段、grow 按独立 cmd 类别表比较；id 与 grant_bits 比较；isSpecMiss 与所有门控条件比较。
- id: CK-LP-RTL-06
  requirement: LP-RTL-06
  stimulus: 正常 load 命中/miss、load128、instrtype=3、cmd!=0 与 s2_kill 配对。
  observation: S0 mtrack_s0_valid/vaddr；S2 mtrack_s2_valid/vaddr/way。
  comparison: 与独立条件公式比较；只有普通 load 命中且有许可、无错误无 kill 时 mtrack_s2 有效；way 与命中路掩码相等。
- id: CK-LP-RTL-07
  requirement: LP-RTL-07
  stimulus: 选择不同高位 vaddr、vaddr_dup 与 paddr_dup 低 6 位，含 load128 与非 load128。
  observation: S1 banked_data_read.addr/addr_dup；S2 miss_req.vaddr/vaddrAlias/vaddrSet。
  comparison: 与独立 alias/set 异或公式和地址拼接公式比较；load128 低 4 位清零。
- id: CK-LP-RTL-08
  requirement: LP-RTL-08
  stimulus: 命中请求下注入 read_correctable/uncorrectable_delayed、extra_meta_resp TL denied/corrupt，并配对 coh=1/2/3。
  observation: S3 error_delayed、ecc_replay_delayed、tl_error_delayed_*、tag_evict_*、data_evict_* 与 clean_only。
  comparison: 与独立错误分类/clean-state 策略比较；correctable 触发 data_evict 与 ecc_replay；coh!=3 uncorrectable 触发 clean_only evict 与 ecc_replay；coh=3
    uncorrectable 与 TL 错误触发 error_delayed；tag_evict 仅 correctable-only 且无 kill。
- id: CK-LP-RTL-09
  requirement: LP-RTL-09
  stimulus: 命中请求下变化匹配路 extra_meta_resp prefetch、instrtype=3/0、counter_filter_query_resp=0/1 与 kill。
  observation: S2 resp.meta_prefetch；S3 access_flag_write、prefetch_flag_write、latency_flag_write、replace_access、counter_filter_query_req/enq
    与 idx/way。
  comparison: meta_prefetch 与匹配路 prefetch 或比较；flag/query/enq 与独立条件比较；query_resp=1 抑制 enq 与 flag 写；instrtype=3 不写 access flag；kill
    抑制 flag/replace。
- id: CK-LP-RTL-10
  requirement: LP-RTL-10
  stimulus: 构造 s0 接受、replay 的 nack_data/nack_no_mshr/bank_conflict 分支与普通 miss/命中/prefetch 请求。
  observation: 事件后两拍 io_perf_0..6_value。
  comparison: 每个 perf 输出与独立事件模型延迟两拍的单周期脉冲比较。
- id: CK-LP-RTL-11
  requirement: LP-RTL-11
  stimulus: 在 S1 占用期间连续送入请求，并变化 tag_read_ready=0/1。
  observation: S0 io_lsu_req_ready 与 tag/meta read valid/idx。
  comparison: 记录 RTL 行为并与旧文档反压声明对比；open 项不作通过/失败断言，待设计 owner 确认。
```
