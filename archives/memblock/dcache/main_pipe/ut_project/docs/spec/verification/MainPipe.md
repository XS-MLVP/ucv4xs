
# MainPipe 验证规格

本文件在既有工程 docs/spec/verification/MainPipe.md 中维护 MainPipe 单 DUT UT 的行为划分、场景矩阵、独立预期、观察点、完成义务与范围处置。本阶段仅制定场景与判据计划，不运行 DUT、不编写激励代码、不填写未执行的 pass/fail。

## 1. 来源、依据状态与阶段边界

- DUT 与工程身份以 ut_project/workspace.json 与 UTProject(action="inspect") 为准：DUT=MainPipe，工程 ut_project，testbench mainpipe，tests=tests。
- 输入盘点返回 document_mode=derive、documents={}。工作区的候选来源为 ut_project/docs/spec/design/MainPipe.md（下称设计规格）、MainPipe/design__functional-points-main-pipe.md（候选功能点）及 MainPipe/MainPipe.sv 顶层端口；没有启动时已提供且未变化的独立输入文档，全部要求保持 inferred/open，不写 confirmed。
- 本文件场景的 requirement 字段引用设计规格 kind: design 块中的 MP-FP-001..018、MP-RESET、MP-EXTRA-001；checkpoint 关联在设计规格中。每个要求至少有一个场景或显式处置；未执行的计划只标 planned，缺口标 gap 并写关闭条件与承接方。
- 需求与 RTL 的已知冲突（OPEN-02）及范围矛盾（OPEN-03）保留两侧证据，不按 RTL 改平；相应场景 deferred，不定义通过判据。

## 2. 事务时序、握手与观察约定

### 2.1 时钟、复位与流水相位

MainPipe 顶层仅有全局输入 clock 与 reset（MainPipe.sv 第 47-48 行）；寄存器在 posedge clock 更新，reset 为异步高有效（MainPipe.sv 第 4068 行及子模块）。事务按 S0 接收并读 tag/meta、S1 比较 tag 与读行数据、S2 产生 miss/replay 与采样 refill_info、S3 写 tag/meta/data/flags 并产生响应描述。所有接受/交付/写脉冲均以 posedge clock 为采样沿；异步复位断言沿前后的取消终态尚未确认（见 S-RESET-BOUNDARY）。

### 2.2 握手通道与单拍脉冲约定

- 带 ready 的输入：io_probe_req、io_store_req、io_atomic_req、io_refill_req、io_prefetch_req 在 valid && ready 的 posedge clock 记一次接受；上游可保持 valid 与 bits 直至 ready，DUT 不得在未握手时丢弃或重复接受。
- 带 ready 的输出：io_miss_req、io_wb、io_tag_evict、io_data_evict 在 valid && ready 的 posedge clock 记一次交付；下游可令 ready=0 保持反压；DUT 须保持 valid/bits 并在握手后不得重复交付。
- 无 ready 的响应/观察口：io_probe_resp、io_store_hit_resp、io_store_replay_resp、io_atomic_resp、io_evict_done、io_mainpipe_info_s2/s3、io_error、io_error_flag_write、io_prefetch_flag_write、io_access_flag_write、io_latency_flag_write、io_meta_write、io_tag_write、io_data_write 仅以 valid（及 bits）在对应 S3/流水拍表达单拍事件；不虚构反压或握手义务，不得因下游未拉高任何 ready 而期待重发，也不得把它们当成可保持电平。
- 仅 valid 的输入：io_refill_info_valid 在 refill 对应的 S2 拍由 MissQueue 角色提供并采样；其与 io_refill_req 的精确拍位关系按候选 S2 采样描述，确认前按该候选时序建模并保留待确认说明。
- 输入响应口：io_tag_resp_0..3、io_meta_resp_0..3_coh_state、io_extra_meta_resp_0..3_*、io_data_resp_0..31_raw_data、io_data_ecc_0..31_* 由阵列/存储角色在 S1/S3 需要拍返回；其值来自测试环境的独立行/元数据模型，不读取 DUT 内部作为 expected。
- io_data_readline_valid/ready 与 io_tag_read_valid/ready 为读请求握手；io_data_readline_bits_rmask[31:0]、bits_way[1:0]、bits_addr[47:0] 为读行观察字段。

### 2.3 端口与观察精度缺口

以下观察缺口来自设计规格第 2.5/2.6 节的三向核对与本轮对 MainPipe.sv 顶层端口声明的复核；它们限制场景可比较的字段，不能以端口现状改小应有要求，也不能把缺观察写为通过：

| 编号 | 缺口 | 影响场景 | 当前处置 |
|---|---|---|---|
| OBS-V-01 | io_store_req_bits_mask 为 64-bit（每 16-bit bank 2 bit 字节掩码），io_data_write_bits_wmask/io_data_readline_bits_rmask 为 32-bit bank 掩码；合并规则无独立书面定义（设计 OPEN-05） | S-FP-001、S-FP-002、S-FP-009 | 独立模型按每 bank 2 字节由字节掩码推导 wmask/rmask；确认前保持 inferred，不照抄 RTL 布尔表达式 |
| OBS-V-02 | io_atomic_resp_bits_data 为 128-bit 16B 窗口，内部为 32×16-bit bank；word_idx 到 8 个 bank 的映射需独立定义（设计 OBS-01） | S-FP-005、S-FP-006、S-FP-014 | 独立窗口模型按 word_idx[2:0] 选 8 个连续 16-bit bank 拼成；不把整行 512-bit 当窗口，映射定义待确认 |
| OBS-V-03 | io_probe_resp_bits_id 仅 3-bit，而 io_probe_req_bits_id 为 6-bit；probe_resp 无 ready、无 coh/data | S-FP-007、S-FP-008 | 单在途请求按顺序身份核对；完整 6→3 位身份映射与 coh/data 直接观察保持 gap（矩阵项与 OBS-05） |
| OBS-V-04 | io_store_hit_resp 仅导出 valid 与 bits_id[5:0]，无 miss 位；候选文档的 store_hit_resp.miss=1 不可直接观察 | S-FP-003、S-FP-004 | 以 io_miss_req 握手加 store_hit_resp 出现间接约束；miss 位字段比较保持 gap |
| OBS-V-05 | io_store_replay_resp/io_atomic_resp/io_probe_resp 均无 ready；io_atomic_resp.miss 与 replay 同源说法来自候选 RTL 注释 | S-FP-004、S-FP-006、S-FP-007、S-FP-008 | 按单拍 valid 事件采样并统计次数；不虚构反压；同源范围待确认 |
| OBS-V-06 | io_error 仅导出 bits_errorPaddr[47:0]/severity[1:0]/errorSource 1-bit，无 report_to_beu；文档 report_to_beu 语义与字段映射未确认（设计 OBS-03/OPEN-02） | S-FP-010、S-FP-016、S-FP-017 | 对应场景维持 deferred/gap，确认合同后再定义判据 |
| OBS-V-07 | io_prefetch_stat_* 统计口径未定义（设计 OBS-07） | S-FP-011 | 不以统计计数命中作为通过依据 |
| OBS-V-08 | s3_refill_resp 受 ECC recovery 门控、MSHR 内部状态不可直接观察（设计 OBS-06/OPEN-02） | S-FP-009、S-FP-010 | 仅以 mainpipe_info 与阵列写观察；门控规则待确认并保留 gap |
| OBS-V-09 | io_tag_evict/io_data_evict/io_evict_done/io_evict_set/io_misstrack_install/io_prefetch_stat/io_perf_0..5_value/io_status_dup_* 在行为要求中未被任何 MP-FP 覆盖 | 全局 | 作为未映射接口留项单列（第 7 节），不声称覆盖或通过 |
| OBS-V-10 | io_wbq_conflict_check_valid/bits、io_wbq_block_miss_req、io_store_block_req/block、io_replace_req_bits_addr/vaddr 等接口仅有端口形状，合法驱动域与消费者响应未书面化 | S-FP-004、S-FP-006、S-FP-012 | 只在相关场景中按已声明字段使用或作为反压/阻塞控制；未定义语义不扩展成新要求 |

### 2.4 独立 oracle 与错误算法控制

本阶段不改实现，但先确定各行为族的独立 expected 来源、单位/粒度与局限；后续模型与 checker 必须按此实现并做模型自检，禁止读取 DUT 输出或照抄 RTL 表达式生成 expected：

| oracle | 独立来源与适用范围 | 局限与待确认 |
|---|---|---|
| ORA-LINE64 | 64B 行模型：由输入行数据与请求字节掩码按字节合并，身份由请求 id/地址在输入侧建立；用于 store 合并、refill 整行安装、probe 数据与原子窗口底层数据 | 行模型不依赖 DUT 内部 bank 数组；字节/半字粒度必须显式换算，不以整行地址或整齐相等代替；64-bit 字节掩码语义来自候选 MP-FP-002，confirmed 待补 |
| ORA-ALU | 8B 字旧值与 cmd/amo_data/amo_mask 的独立运算模型；支持 AMO 写型与 M_XA_CASB/H/W/D/Q 宽度比较；用于 S-FP-005/006/014 | 运算编码与有效字节定义来自候选 MP-FP-005/006/014，producer 编码合同待确认；不得直接实例化或翻译 AMOALU RTL |
| ORA-COH | 一致性状态表：旧 coh × probe_param（toT/toB/toN）→ 新 coh 与 wb.param(TtoT/TtoB/TtoN/NtoN)、hasData 条件、voluntary=0、addr 为块地址；用于 S-FP-007/008/016/017 | coh 编码、干净/脏行数据条件与 need_data 细则来自候选 MP-FP-007/008，待独立合同确认 |
| ORA-REFILL | refill 安装模型：由 refill_req 与 refill_info 推导 tag=paddr[47:12]、idx=set、way=replace_way one-hot、整行 data、新 coh（load=Trunk/store=Dirty）、flag 值与 s3_refill_resp 身份；用于 S-FP-009/010/011 | ECC recovery 门控与 MSHR 生命周期归上层；flag 字段语义与 coh 规则待确认 |
| ORA-ADDR | 独立地址分解函数：由 vaddr 计算读 index 与 set/way 观察；用于 S-FP-012 | 候选只给出 hash(vaddr[47:12]) 与 vaddr[11:6] 拼接形式，hash 常量/函数无独立合同；必须独立编码，不能抄 RTL；不符时保留 open/FAIL 不按 RTL 改平 |
| ORA-PREF | prefetch 编码/flag 模型：source=PREFETCH_SOURCE、cmd=M_PFR、pf_source 与 access/prefetch flag 字段；用于 S-FP-011 | 编码常量与 access 字段更新规则待确认；prefetch_stat 口径未定义 |
| ORA-RESV | LR/SC 保留集候选模型：块地址匹配、写回、清除与 block_lr；用于 S-FP-013 | 范围矛盾 OPEN-03，保留集时效/清除协议无独立合同，场景 deferred |
| ORA-ECC | ECC 错误分类与错误报告模型；用于 S-FP-016/017 | 缺 ECC 码字格式、flag 位定义与 report_to_beu 映射，场景 deferred，不用 RTL 实现反推 |

后续模型/checker 自检须用代表性错误算法做正负控制并证明检查可拒绝，例如：忽略未掩码字节保留而整 bank 覆盖；store 命中时错误产生 tag_write；probe 把 Dirty 到 Trunk 的 hasData 置 0；把 512-bit 整行当作 atomic_resp.data；CAS 不匹配仍产生 data_write；refill 全 0 错误输入不写 error flag；SC 失配仍写数据。自检通过只证明判据能区分，不代替真实 DUT 比较。

## 3. 行为族 × 适用响应结果域矩阵

下表按行为族列出适用结果域及对应场景/处置（场景 ID 见第 4 节 YAML）；planned 仅表示计划，不是 PASS，gap 表示缺独立判据/观察/合同，na 表示该结果域不适用，out-of-domain 表示由他层承接。

| 行为族 | 正常完成 | 边界/形态 | 背压/重放/保持 | 错误/未决 | 不适用或出域 |
|---|---|---|---|---|---|
| G-STORE | S-FP-001-STORE-HIT planned；S-FP-003-STORE-MISS planned | S-FP-002-STORE-MASK planned | S-FP-004-STORE-REPLAY planned | store_hit_resp.miss 字段观察 gap（OBS-V-04） | 跨模块 WBQ/MissQueue 真实握手 out-of-domain（DCache 顶层） |
| G-ATOMIC | S-FP-005-AMO-HIT planned；S-FP-006-AMO-MISS-REFILL planned | S-FP-014-AMOCAS-MATCH planned；S-FP-014-AMOCAS-MISMATCH planned | S-FP-006-AMO-REPLAY planned | ECC/错误响应由 S-FP-017 承接且 deferred | AMO 命中 miss/replay 域由 replay 场景覆盖 |
| G-PROBE | S-FP-007-PROBE-DIRTY planned；S-FP-008-PROBE-MISS planned | S-FP-007-PROBE-CLEAN-DATA planned | S-FP-007-WB-BACKPRESSURE planned | probe_resp coh/data 直接观察 gap；probe_resp id 映射 gap；probe tag ECC 归 S-FP-017 deferred | probe_resp 背压握手 na（无 ready） |
| G-REFILL | S-FP-009-REFILL-LOAD planned；S-FP-009-REFILL-STORE planned | S-FP-010-ERROR-FLAG planned（仅 flag 写） | 反压/阻塞通过 S-FP-004/006 的 miss 路径观察；refill_req ready 时序待确认 | S-FP-010-IO-ERROR gap（OPEN-02）；S-FP-011 命中/未命中 planned；ECC recovery 门控 gap | prefetch_stat 计数口径未定义，不作判据 |
| G-LRSC | S-FP-013-LRSC-MATCH gap（OPEN-03） | S-FP-013-LRSC-MISMATCH-INVALIDATE gap（OPEN-03） | 待合同确认 | 保留集清除/失配无独立合同 | 候选简介称不纳入但存在范围矛盾，不标 out-of-domain |
| G-GROWTH | S-FP-015-BTOT-GROW planned | 阈值 3 与 way 分布边界 planned | 占满拒绝 S-FP-015-BTOT-SATURATE planned | 阈值/时序待确认（inferred） | 实际 replacer/refill 策略由上层承接 |
| G-ERROR | 无（全部待合同） | 无（全部待合同） | 不适用 | S-FP-016-EXTRA-META-ERROR gap；S-FP-017-ECC-ERROR gap | 系统级 RERI/BEU 消费不在本层 |
| G-PIPELINE | S-FP-018-SET-CONFLICT planned | 同 set 连续两笔冲突边界 planned | 请求保持与 skid 顺序 planned | skid 深度/冲突判据待确认（inferred） | 上游 Sbuffer 请求生成在域外 |
| G-RESET | 不定义（open） | 空/在途复位边界 gap | 释放后首拍义务 gap | S-RESET-BOUNDARY gap（MP-RESET open） | 上层整机复位不属于本层证明 |
| G-UNCLASSIFIED | 不定义 | 不定义 | 不定义 | S-EXTRA-001-UNCLASSIFIED gap（OPEN-06） | 未分类候选路径待设计负责人确认 |

## 4. 结构化行为矩阵与场景

以下 YAML 与 design 规格的 requirement ID 双向对应；scenario 的 status 仅使用 active/deferred/out-of-domain，非 active 均给出 reason；behavior_matrix 的 status 仅使用 planned/gap/na/out-of-domain，gap/na/out-of-domain 均给出 reason。completed 运行结果与 run/nodeid 由后续执行阶段补充，不在本阶段填写 pass/fail。

```yaml
kind: verification
dut: MainPipe
behavior_matrix:
  - scenario: S-FP-001-STORE-HIT
    outcome: "store 命中合并写回与 Trunk 到 Dirty meta 条件"
    status: planned
  - scenario: S-FP-001-STORE-HIT
    outcome: "未掩码字节与未选 way 保持、无 tag 写与无多余响应"
    status: planned
  - scenario: S-FP-002-STORE-MASK
    outcome: "整行/整 8B/低 8B/单字节 mask 形态的读行判定与 rmask"
    status: planned
  - scenario: S-FP-002-STORE-MASK
    outcome: "部分 bank 写回按旧行保留未掩码字节"
    status: planned
  - scenario: S-FP-003-STORE-MISS
    outcome: "store miss 请求字段与 full_overwrite 判定"
    status: planned
  - scenario: S-FP-003-STORE-MISS
    outcome: "store_hit_resp.miss=1 字段直接观察"
    status: gap
    reason: "实际导出 io_store_hit_resp 仅 valid/bits_id[5:0]，无 miss 位；只能由 io_miss_req 握手与响应出现间接约束（OBS-V-04）"
  - scenario: S-FP-004-STORE-REPLAY
    outcome: "miss 反压时 replay 响应且不产生 hit_resp/MSHR 接管"
    status: planned
  - scenario: S-FP-004-STORE-REPLAY
    outcome: "跨模块 WBQ/MissQueue 真实握手"
    status: out-of-domain
    reason: "设计规格 3.3 声明由 DCache 顶层用例承接；本层只驱动/观察 io_miss_req_ready 与 io_wbq_block_miss_req 公开端口"
  - scenario: S-FP-005-AMO-HIT
    outcome: "命中 AMO 16B 响应窗口与写回合并"
    status: planned
  - scenario: S-FP-005-AMO-HIT
    outcome: "不同 word_idx/掩码下的未掩码字节保持与 miss=0/replay=0"
    status: planned
  - scenario: S-FP-006-AMO-MISS-REFILL
    outcome: "被接收 AMO miss 经 refill 完成唯一响应"
    status: planned
  - scenario: S-FP-006-AMO-MISS-REFILL
    outcome: "miss 完成前不返回 atomic_resp、data 为操作前窗口"
    status: planned
  - scenario: S-FP-006-AMO-REPLAY
    outcome: "miss 反压 replay 响应 miss=1/replay=1/data=0"
    status: planned
  - scenario: S-FP-006-AMO-REPLAY
    outcome: "不得出现 miss=1 且 replay=0 的响应"
    status: planned
  - scenario: S-FP-014-AMOCAS-MATCH
    outcome: "M_XA_CASB/H/W/D/Q 比较相等写回"
    status: planned
  - scenario: S-FP-014-AMOCAS-MISMATCH
    outcome: "比较不相等不产生 data_write 且返回比较前窗口"
    status: planned
  - scenario: S-FP-007-PROBE-DIRTY
    outcome: "脏行 probe 降级、wb 参数与整行数据"
    status: planned
  - scenario: S-FP-007-PROBE-DIRTY
    outcome: "probe_resp 直接观察 coh/data"
    status: gap
    reason: "io_probe_resp 仅导出 valid/bits_id[2:0]/replay，无 coh/data 字段（设计 OBS-05）；降级结果只能经 meta_write/wb 间接观察"
  - scenario: S-FP-007-PROBE-DIRTY
    outcome: "probe_resp bits_id[2:0] 与请求 id[5:0] 完整身份映射"
    status: gap
    reason: "端口分别为 3-bit 与 6-bit 且无独立映射合同（OBS-V-03）；多请求身份需先确认"
  - scenario: S-FP-007-PROBE-CLEAN-DATA
    outcome: "干净行 need_data 与 coh 变化条件"
    status: planned
  - scenario: S-FP-007-WB-BACKPRESSURE
    outcome: "wb_ready=0 时 wb 保持与握手后单次交付"
    status: planned
  - scenario: S-FP-008-PROBE-MISS
    outcome: "无命中返回 NtoN/hasData=0 且无 meta 写"
    status: planned
  - scenario: S-FP-008-PROBE-MISS
    outcome: "probe_resp 背压握手"
    status: na
    reason: "io_probe_resp 无 ready 端口（仅 valid/bits_id[2:0]/replay），按单拍脉冲观察，不定义反压交付域"
  - scenario: S-FP-009-REFILL-LOAD
    outcome: "load refill 安装 tag/data/meta/flag 与 s3_refill_resp"
    status: planned
  - scenario: S-FP-009-REFILL-STORE
    outcome: "store refill 安装新 coh=Dirty 与 load 对照"
    status: planned
  - scenario: S-FP-010-ERROR-FLAG
    outcome: "refill error flag 原样传递与零错误清除"
    status: planned
  - scenario: S-FP-010-IO-ERROR
    outcome: "refill flag 错误驱动的 io_error.valid/report_to_beu"
    status: gap
    reason: "OPEN-02：文档要求产生 io_error.valid(report_to_beu=0)，当前 RTL io.error 路径与之冲突且缺字段映射"
  - scenario: S-FP-011-PREFETCH-HIT
    outcome: "prefetch 命中仅写 access flag 不写 tag/data"
    status: planned
  - scenario: S-FP-011-PREFETCH-MISS
    outcome: "prefetch miss 编码与 refill flag 安装"
    status: planned
  - scenario: S-FP-012-ADDR-WAY
    outcome: "边界 set/way 的读 index、replace_access 与 way_en 选择"
    status: planned
  - scenario: S-FP-012-ADDR-WAY
    outcome: "get_dcache_idx hash 独立定义"
    status: gap
    reason: "OPEN-05：候选仅给出 hash(vaddr[47:12]) 与 vaddr[11:6] 拼接形式，未提供独立 hash 常量/函数合同；需设计负责人确认"
  - scenario: S-FP-013-LRSC-MATCH
    outcome: "LR/SC 匹配写回与保留集建立/清除"
    status: gap
    reason: "OPEN-03：候选文档简介称 LR/SC 不纳入本轮，但 MP-FP-013 又要求；保留集时效/清除合同缺失"
  - scenario: S-FP-013-LRSC-MISMATCH-INVALIDATE
    outcome: "SC 失配/清除后不写回与 block_lr 阻止 probe"
    status: gap
    reason: "OPEN-03：保留集失配/清除路径缺独立合同与合法域定义"
  - scenario: S-FP-015-BTOT-GROW
    outcome: "BtoT 未满时增长与 next_evict_way 选择"
    status: planned
  - scenario: S-FP-015-BTOT-SATURATE
    outcome: "BtoT 达到 3 个时 cancel=1 且 replay、无 hit_resp"
    status: planned
  - scenario: S-FP-016-EXTRA-META-ERROR
    outcome: "extra_meta flag 错误 io_error 与 probe 完成"
    status: gap
    reason: "OPEN-02：文档要求 flag 错误触发 io_error.valid(report_to_beu=0)，当前 RTL 路径冲突且缺端口字段映射"
  - scenario: S-FP-017-ECC-ERROR
    outcome: "tag/data ECC 分类、wb.corrupt 与 io_error 上报"
    status: gap
    reason: "缺独立 ECC 码字/错误分类合同及 report_to_beu 到 errorSource/severity 映射（OPEN-05/OPEN-02）"
  - scenario: S-FP-018-SET-CONFLICT
    outcome: "同 set 冲突 ready=0、skid 保持与按序完成"
    status: planned
  - scenario: S-RESET-BOUNDARY
    outcome: "空流水/在途复位取消边界与释放后首拍"
    status: gap
    reason: "MP-RESET basis=open：缺独立复位合同（生效沿、取消终态、首拍 ready/valid 义务）"
  - scenario: S-EXTRA-001-UNCLASSIFIED
    outcome: "未分类 RTL 额外路径范围与合同"
    status: gap
    reason: "OPEN-06：ECC recovery、s3_replay_to_mq、s3_error_beu、suppress_clean_only_uec 等路径未分类且缺独立行为合同"
scenarios:
  - id: S-FP-001-STORE-HIT
    requirement: MP-FP-001
    stimulus: "Sbuffer 角色经 io_store_req_valid/ready 在 S0 上升沿提交合法 store 请求：io_store_req_bits_addr/vaddr 指向已驻留行，bits_data 携带可区分字节，bits_mask 为非零合法字节掩码，bits_id 唯一；前态提供命中 way 的 tag 与 coh=Trunk 或 coh=Dirty，io_tag_resp_0..3/io_meta_resp_0..3_coh_state 与旧行数据在对应 S0/S1 读拍返回；上游保持 valid 直至 ready。"
    expected: "命中 way 在 S3 上升沿：io_data_write_valid=1，bits_wmask 覆盖掩码涉及 bank，bits_data_0..31 按 ORA-LINE64 合并并保留未掩码字节；io_meta_write_valid 仅在 Trunk 到 Dirty 时=1 且 meta_coh_state=Dirty、idx/way_en 指向命中 way；io_tag_write_valid=0；io_store_hit_resp_valid 恰一拍且 bits_id 等于请求 id；无 io_miss_req 握手、无 store_replay_resp。"
    oracle: "ORA-LINE64 加独立 coh 写权限与 Trunk 到 Dirty 规则；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-001（basis=inferred，无独立确认输入文件）。"
    completion: "结清每次已接受 store 请求与其 S3 写回/响应：多次接受按输入 id 一一对应；观察窗口内不得出现同请求第二次 store_hit_resp、未掩码字节或未选 way 写、额外 miss_req；io_store_req_valid 保持时仅在 valid && ready 上升沿计一次接受。"
    status: active
  - id: S-FP-002-STORE-MASK
    requirement: MP-FP-002
    stimulus: "Sbuffer 角色经 io_store_req_valid/ready 提交多组命中 store 请求，覆盖整行 64B mask 全 1、任意对齐整 8B 字（含低 8 字节）、单字节写、跨 bank 部分覆盖；每组在 S0 前装入独立行模型的已知旧行并在 S1 需要拍由 io_data_resp_0..31_raw_data 返回；其它请求通道保持空闲。"
    expected: "由字节掩码独立推导：所有被写 bank 均整 bank 覆盖时 S1 io_data_readline_valid=0；存在部分覆盖 bank 时 io_data_readline_valid=1、bits_rmask 仅置位部分覆盖 bank、bits_way 指向命中 way、bits_addr 为块地址；S3 io_data_write_valid=1、wmask 覆盖被写 bank，整 bank 用新数据、部分 bank 按旧行合并未掩码字节；io_store_hit_resp_bits_id 与各请求一致。"
    oracle: "ORA-LINE64 加 ORA-MASK-INV（由 64-bit 字节掩码独立推导 bank_write/bank_full_write/rmask/wmask）；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-002（basis=inferred；OPEN-05 映射待确认）。"
    completion: "逐个 mask 形态核对 S1 读行决策、rmask 与 S3 写回并结清每个 store 一次响应；检查无多余 data_readline、无未覆写字节改动、无额外响应；控制形态分歧时保留 FAIL/open，不改写 oracle。"
    status: active
  - id: S-FP-003-STORE-MISS
    requirement: MP-FP-003
    stimulus: "Sbuffer 角色经 io_store_req_valid/ready 在 S0 提交合法 store（部分 mask 与整行 64B 全 1 两种），bits_addr/vaddr 指向空 set 或命中 way 的 coh 无写权限；S1 tag_resp/meta_resp 返回不匹配或无权限；S2 令 io_miss_req_ready=1 且 io_wbq_block_miss_req=0。"
    expected: "S2 io_miss_req_valid=1 且字段独立推导：bits_addr 为 64B 对齐块地址、bits_vaddr 透传、bits_store_data/store_mask 透传、bits_source=STORE_SOURCE、bits_cmd=M_XWR、bits_id 透传、整行全 1 时 bits_full_overwrite=1 否则 0；valid && ready 上升沿记一次 miss 接收；S3 无 data_write/meta_write/tag_write，产生恰一拍 io_store_hit_resp_valid 且 bits_id 等于输入 id；实际端口无 miss 位（OBS-V-04），miss=1 只作间接约束。"
    oracle: "ORA-LINE64 加独立请求字段推导；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-003（basis=inferred；STORE_SOURCE/M_XWR 编码待 producer 合同确认）。"
    completion: "每个 store miss 以一次 io_miss_req 握手与一次 store_hit_resp 结清且 id 一一对应；核对无阵列写副作用、无重复 miss_req/store_hit_resp、无无限等待；ready 长期为 0 时转由 S-FP-004-STORE-REPLAY 处理并报告。"
    status: active
  - id: S-FP-004-STORE-REPLAY
    requirement: MP-FP-004
    stimulus: "Sbuffer 角色经 io_store_req_valid/ready 提交合法 store miss 请求，前态同 S-FP-003-STORE-MISS；分别驱动 io_miss_req_ready=0 与 io_wbq_block_miss_req=1 持续若干拍后释放，Sbuffer 按 replay 重新提交同 id 请求直至完成。"
    expected: "反压期间 S2 io_store_replay_resp_valid=1 恰一拍且 bits_id 等于请求 id；io_store_hit_resp_valid=0、io_miss_req 无 valid && ready 握手、无 data_write/meta_write/tag_write；释放后重试请求完成一次 io_miss_req 握手并在 S3 出现一次 store_hit_resp，无重复响应；replay 次数与重试尝试按输入历史对账。"
    oracle: "独立请求/响应历史模型；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-004（basis=inferred；WBQ 阻塞路径与互斥规则待确认）。"
    completion: "逐拍核对 valid/ready 事件：反压拍仅 replay，释放后仅一次 miss_req 握手与一次 hit_resp，id 保持；无 MSHR 接管伪象、无丢失或重复；有限窗口内完成。"
    status: active
  - id: S-FP-005-AMO-HIT
    requirement: MP-FP-005
    stimulus: "LSU 角色经 io_atomic_req_valid/ready 在 S0 提交合法命中 AMO 请求：bits_cmd 为 SWAP/ADD 等写型命令，bits_addr/vaddr 指向已驻留行，bits_word_idx 覆盖不同 16B 窗口，bits_amo_data/amo_mask/amo_cmp 按合法编码；旧行经 io_data_resp_0..31_raw_data 在 S1 读回，前态 coh 有写权限。"
    expected: "S1 发起读行；S3 io_atomic_resp_valid=1 恰一拍：bits_id 等于请求 id、bits_miss=0、bits_replay=0、bits_data 为操作前目标 16B 窗口（word_idx 对应 8 个 16-bit bank 拼成，窗口外不出现）；同拍 io_data_write_valid=1，bits_wmask/bits_data_0..31 与 ORA-ALU 对旧 8B 字运算并按 amo_mask 合并一致，未掩码字节保留、未选 bank/way 保持；无 tag_write。"
    oracle: "ORA-ALU 加 ORA-LINE64；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-005（basis=inferred；cmd 编码与 AMOALU 运算语义待确认）。"
    completion: "每个已接受 AMO 命中请求恰有一次 atomic_resp 与一次对应 data_write；按 id 与输入顺序对账，核对响应 data 为操作前窗口、写回为操作后结果；观察窗口内无额外响应或错 way/bank 写。"
    status: active
  - id: S-FP-006-AMO-MISS-REFILL
    requirement: MP-FP-006
    stimulus: "LSU 角色经 io_atomic_req_valid/ready 提交合法 AMO miss 请求（空 set 或无写权限 coh，携带 cmd/addr/vaddr/word_idx/amo_data/amo_mask/amo_cmp/id）；S2 令 io_miss_req_ready=1、io_wbq_block_miss_req=0 接受 miss；MissQueue 角色随后经 io_refill_req_valid/ready 提交对应 refill_req 并在匹配 S2 拍给 io_refill_info_valid 与含操作前数据的 store_data/store_mask/miss_param、错误位为 0。"
    expected: "S2 io_miss_req_valid=1 且 amo_data/amo_mask/amo_cmp/word_idx/addr/vaddr/source/cmd/id 独立透传；被接收当拍及完成前 io_atomic_resp_valid=0；refill 完成后 S3 仅产生一次 io_atomic_resp_valid=1，bits_miss=0、bits_replay=0、bits_data 为操作前 16B 窗口、bits_id 等于请求 id；同拍 data_write 写回 ALU 结果；不得出现 miss=1 且 replay=0 的响应。"
    oracle: "ORA-ALU 加 ORA-LINE64 加独立 miss/refill 状态机；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-006（basis=inferred；refill 回送时序与 ack_miss_queue 语义待确认）。"
    completion: "对每条已接受 AMO miss 结清一次 miss_req 握手、匹配 refill 安装和唯一一次最终 atomic_resp；核对首响应不早于 refill 完成 S3、data 为操作前窗口、无重复响应与挂死。"
    status: active
  - id: S-FP-006-AMO-REPLAY
    requirement: MP-FP-006
    stimulus: "LSU 角色经 io_atomic_req_valid/ready 提交合法 AMO miss 请求，S2 驱动 io_miss_req_ready=0 或 io_wbq_block_miss_req=1 使 miss 未接收；随后 LSU 按 replay 重试同 id 并释放反压。"
    expected: "反压拍 io_atomic_resp_valid=1 恰一拍且 bits_miss=1、bits_replay=1、bits_data=0、bits_id 等于请求 id；io_miss_req 无 valid && ready 握手；无 data_write/tag_write/meta_write；释放后重试正常走 miss/refill 流程，原 replay 不产生后续重复响应；本 RTL 中不得出现 miss=1 且 replay=0。"
    oracle: "独立 miss/replay 响应模型；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-006（basis=inferred；replay 与 miss 同源范围待确认）。"
    completion: "核对反压拍 replay 响应与释放后重试完成各一次、id 对应、无额外响应；统计 replay 次数与失败尝试一致；有限窗口内无挂死。"
    status: active
  - id: S-FP-014-AMOCAS-MATCH
    requirement: MP-FP-014
    stimulus: "LSU 角色经 io_atomic_req_valid/ready 提交合法 M_XA_CASB/H/W/D/Q 命中请求，覆盖目标宽度 1/2/4/8/16 字节与不同 amo_mask、word_idx；旧行经 S1 data_resp 返回，amo_cmp 等于目标宽度原值，amo_data 为可区分替换值。"
    expected: "S3 io_atomic_resp_valid=1 恰一拍，bits_data 为比较前 16B 窗口、bits_miss=0、bits_replay=0、bits_id 等于请求 id；io_data_write_valid=1，按宽度/掩码模型将 amo_data 写入对应 bank 字节：B/H/W/D 对齐写该字所在 4 bank 且未覆盖字节保留，Q 覆盖 16B 窗口；无 tag/meta 写。"
    oracle: "ORA-ALU 的 CAS 宽度比较/写回模型加 ORA-LINE64；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-014（basis=inferred；各宽度有效字节与 amo_mask 定义待确认）。"
    completion: "每个 CAS 宽度/word_idx 匹配请求结清一次响应和一次写回；按输入历史核对窗口、掩码与未覆盖字节；无额外响应或超范围 bank 写。"
    status: active
  - id: S-FP-014-AMOCAS-MISMATCH
    requirement: MP-FP-014
    stimulus: "LSU 角色提交合法 M_XA_CASB/H/W/D/Q 命中请求，目标宽度原值与 amo_cmp 不相等（与 S-FP-014-AMOCAS-MATCH 成对控制），amo_data 与旧值可区分，覆盖各宽度代表与不同 word_idx。"
    expected: "S3 io_atomic_resp_valid=1 恰一拍，bits_data 仍为比较前 16B 窗口、bits_miss=0、bits_replay=0、bits_id 与输入一致；io_data_write_valid=0 或该拍无有效写回（不得产生 data_write），无 tag/meta 写；无额外响应。"
    oracle: "ORA-ALU 的 CAS 不匹配规则加 ORA-LINE64；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-014（basis=inferred，宽度定义待确认）。"
    completion: "每个不匹配请求结清唯一响应并确认零数据写；与匹配场景成对证明检查器区分写使能差异；无副作用或重复响应。"
    status: active
  - id: S-FP-007-PROBE-DIRTY
    requirement: MP-FP-007
    stimulus: "ProbeQueue 角色经 io_probe_req_valid/ready 在 S0 提交合法 probe 命中请求：bits_probe=1、bits_probe_param=toT/toB/toN、bits_addr/vaddr 指向已驻留脏行、bits_id 唯一、bits_probe_need_data=0/1；前态 coh=Dirty 且数据为已知整行；S1 tag_resp/meta_resp/data_resp 返回命中 way 与旧行。"
    expected: "S3 io_wb_valid=1 且在 io_wb_ready=1 时握手一次：bits_param 为 TtoT/TtoB/TtoN 对应映射、bits_voluntary=0、bits_hasData=1、bits_data 为整行 512-bit、bits_addr 为块地址、bits_corrupt=0（无 ECC 错误前态）；io_meta_write_valid=1 当且仅当新 coh 与旧 coh 不同，bits_idx/way_en 指向命中 way，meta_coh_state 为降级后 Trunk/Branch/Nothing；无 tag_write/data_write 对行内容改写；io_probe_resp_valid 出现一次（无 ready；bits_id 3-bit 映射见 OBS-V-03）。"
    oracle: "ORA-COH 独立一致性降级/写回参数表加 ORA-LINE64；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-007（basis=inferred；coh/probe_param 编码与 TtoT/TtoB/TtoN 映射待确认）。"
    completion: "每次 probe 请求结清一次 wb 握手、按 coh 变化条件 0/1 次 meta_write 与一次 probe_resp；核对无数据/标签内容改写、无额外 wb/meta_write；单在途请求按顺序对应身份，多请求前先解决 OBS-V-03。"
    status: active
  - id: S-FP-007-PROBE-CLEAN-DATA
    requirement: MP-FP-007
    stimulus: "ProbeQueue 角色经 io_probe_req_valid/ready 提交 probe 命中干净行（coh=Trunk/Branch），分别组合 bits_probe_need_data=0/1 与 probe_param 使 coh 变化或不变化的合法降级；S1 提供对应 meta/tag/data_resp。"
    expected: "S3 wb.valid 在 ready 有效时交付一次：bits_param 与旧 coh 到 probe_param 的独立表一致、bits_voluntary=0、bits_addr 为块地址；need_data=1 时 bits_hasData=1 且 bits_data 为完整行；need_data=0 且旧 coh 为干净无数据条件时 bits_hasData 按 ORA-COH 表（候选为 0，待确认）；仅当新 coh 与旧 coh 不同时 io_meta_write_valid=1 且 way_en 指向命中；不写 tag/data。"
    oracle: "ORA-COH；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-007（basis=inferred；干净行数据来源与 need_data 细则待确认）。"
    completion: "成对比较 need_data 与 coh 变化控制下 wb.hasData/meta_write 差异；每个请求结清一次 wb 与一次 probe_resp；无未授权写入或额外响应。"
    status: active
  - id: S-FP-007-WB-BACKPRESSURE
    requirement: MP-FP-007
    stimulus: "ProbeQueue 角色提交合法 probe 命中请求并令消费端 io_wb_ready=0 保持若干拍后拉高；前态与 S-FP-007-PROBE-DIRTY 相同。"
    expected: "io_wb_valid=1 在 io_wb_ready=0 期间保持且 bits_param/voluntary/hasData/data/addr 稳定；io_wb_valid && io_wb_ready 上升沿仅计一次交付；释放反压后 wb 握手一次且 meta_write 条件与单次 probe_resp 不重复；未握手前不得视为已交付或发起第二个响应。"
    oracle: "独立 ready/valid 握手与保持模型加 ORA-COH；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-007 与 MainPipe/MainPipe.sv 顶层 io_wb_valid/io_wb_ready 端口（basis=inferred）。"
    completion: "逐拍验证 wb 反压保持、释放后恰一次握手且字段稳定；无丢弃/重复响应；有限窗口内完成。"
    status: active
  - id: S-FP-008-PROBE-MISS
    requirement: MP-FP-008
    stimulus: "ProbeQueue 角色经 io_probe_req_valid/ready 提交合法 probe 请求，其 addr/vaddr 对应所有 way 的 io_tag_resp_0..3 均不匹配（空 set 或仅其它 tag 驻留）；S1 返回不匹配 tag_resp。"
    expected: "S3 io_wb_valid=1 且 bits_param=NtoN、bits_hasData=0、bits_voluntary=0、bits_addr 为块地址；io_meta_write_valid=0、io_tag_write_valid=0、io_data_write_valid=0；io_probe_resp_valid 出现一次；无错误或额外写副作用。"
    oracle: "ORA-COH 的 NtoN 无命中规则与空 set 前态；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-008（basis=inferred；probe miss 的 probe_resp 完成/重试关系待确认）。"
    completion: "每个 probe miss 结清一次 wb 与一次 probe_resp；核对无 meta/tag/data 写；观察窗口内无额外响应或挂死；probe_resp 无 ready，不虚构背压义务。"
    status: active
  - id: S-FP-009-REFILL-LOAD
    requirement: MP-FP-009
    stimulus: "MissQueue 角色经 io_refill_req_valid/ready 在 S0 接受合法 load refill 请求（cmd 表示 load refill，addr/vaddr/id/occupy_way 等合法）；replacer 角色在对应拍提供 io_replace_way_way[1:0] 并响应 io_replace_access；S2 在匹配拍给 io_refill_info_valid=1 以及可区分整行 store_data、全 1 store_mask、miss_param、error 位为 0。"
    expected: "S3 同时：io_tag_write_valid=1（bits_tag=paddr[47:12]、bits_idx=set、bits_way_en=replace_way one-hot）、io_data_write_valid=1（wmask 覆盖全 32 bank、data_0..31 为 refill 整行）、io_meta_write_valid=1 且新 coh=Trunk（load refill 规则）、io_access_flag_write/io_prefetch_flag_write/io_latency_flag_write 按独立模型发出、io_mainpipe_info_s3_refill_resp=1 且 s3_miss_id 对应请求/refill 身份；replace_access set/way 与 replacer 交互一致；无其它 way/set 写。"
    oracle: "ORA-REFILL 独立安装模型加 ORA-LINE64；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-009（basis=inferred；load/store coh 规则、flag 语义与 ECC recovery 门控待确认）。"
    completion: "每个 refill_req 结清一次 S3 安装写集合与一次 s3_refill_resp；按 id/idx/way 核对字段与写入内容；确认无错 way/错 set 写、无重复 refill_resp；ECC recovery 不确定项按 OBS-V-08 保留。"
    status: active
  - id: S-FP-009-REFILL-STORE
    requirement: MP-FP-009
    stimulus: "MissQueue 角色经 io_refill_req_valid/ready 接受合法 store refill 请求（对应此前 store miss 身份与地址，cmd/参数合法）；replacer 返回 io_replace_way_way；S2 给匹配 io_refill_info_valid 与含 store 数据、全 1 mask、miss_param、error=0 的整行；该 store miss 经 S-FP-003/004 通道进入。"
    expected: "S3 io_tag_write_valid=1（tag=paddr[47:12]、way_en 来自 replace_way、idx=set）；io_data_write_valid=1 且 wmask 全 1、data 为 refill 整行；io_meta_write_valid=1 且新 coh=Dirty（store refill 规则）；flag 写与 io_mainpipe_info_s3_refill_resp=1、s3_miss_id 匹配；无写入非目标 way/set；与 load refill 对照新 coh 不同。"
    oracle: "ORA-REFILL（store refill coh=Dirty 规则）加 ORA-LINE64；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-009（basis=inferred；store refill 规则与身份时序待确认）。"
    completion: "结清 refill 写集合、flag 与 s3_refill_resp；成对比较 load/store refill 的 meta_coh_state 差异；确认无漏写、重复写或错误身份。"
    status: active
  - id: S-FP-010-ERROR-FLAG
    requirement: MP-FP-010
    stimulus: "MissQueue 角色提交合法 refill 请求并在 S2 提供匹配 refill_info；分三组成对控制：error.tl_denied=1/error.tl_corrupt=0、denied=0/corrupt=1、denied=0/corrupt=0（清除历史错误标记），其它输入相同且已知旧 error flag 状态。"
    expected: "S3 与 meta_write 同拍 io_error_flag_write_valid=1，bits_idx/bits_way_en 指向本次安装 set/way，bits_error_tl_denied 与 bits_error_tl_corrupt 原样等于 refill_info 输入（含全 0 清除）；无错误输入仍写 error flag=0。本场景仅核对 error_flag_write 与 meta_write 同拍；io_error.valid 是否产生存在 OPEN-02 冲突，不在本场景判据内（另见 S-FP-010-IO-ERROR）。"
    oracle: "独立 refill 错误标记直通/清除模型；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-010 的 error_flag_write 部分（basis=inferred；io_error 部分为 open）。"
    completion: "每种 error 组合结清一次 error_flag_write 及对应 meta_write，逐位比较 denied/corrupt 与 idx/way_en；确认无错写 way 或漏写清除；本场景完成不表示 MP-FP-010 的 io_error 义务已证明。"
    status: active
  - id: S-FP-010-IO-ERROR
    requirement: MP-FP-010
    stimulus: "MissQueue 角色提交 refill 并在 refill_info.error.tl_denied/tl_corrupt 置位与全 0 对照下观察 S3 io_error_valid 拍与 bits_errorPaddr/severity/errorSource。"
    expected: "待合同确认：候选文档称错误时产生一拍 io_error.valid 且 report_to_beu=0（本地非 ECC 错误），但当前 RTL io.error 生成路径冲突（OPEN-02）；确认前不定义通过判据。"
    oracle: "无独立已确认合同；需设计负责人确认适用版本及 errorSource/severity 与 report_to_beu 映射（MainPipe/design__functional-points-main-pipe.md#MP-FP-010 与 MainPipe/MainPipe.scala 1333-1358 两侧证据）。"
    completion: "确认合同并选定信号映射后再定义可执行比较（错误拍数、paddr 为块地址、severity/source 路径）；当前不得作为已检查或通过。"
    status: deferred
    reason: "OPEN-02：文档要求 refill flag 错误产生 io_error.valid(report_to_beu=0)，当前 RTL 仅 tag/data UEC 与 local_evict CE 路径驱动 io.error；缺独立合同与 report_to_beu 到 errorSource/severity 映射。关闭条件：设计负责人确认合同版本与字段映射；承接方：设计负责人及 RERI-BEU 接口合同。"
  - id: S-FP-011-PREFETCH-HIT
    requirement: MP-FP-011
    stimulus: "prefetch producer 角色经 io_prefetch_req_valid/ready 在 S0 提交合法 prefetch 请求，paddr/vaddr 命中已驻留行；S1 tag/meta_resp 命中，旧 extra_meta access/prefetch 字段已知，bits_pf_source_value 为可区分来源编号。"
    expected: "S3 io_access_flag_write_valid=1 且 bits_idx/way_en 指向命中 way、bits_flag 按独立模型由原 access 更新；io_tag_write_valid=0、io_data_write_valid=0、io_meta_write_valid=0（候选不写 tag/data/meta）；无 io_miss_req 握手；prefetch_stat 不用于通过依据（OBS-V-07）。"
    oracle: "独立 hint/flag 模型加 ORA-LINE64；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-011（basis=inferred；access 字段取值与命中判定待确认）。"
    completion: "每次 prefetch 命中结清一次 access_flag_write；核对无 tag/data/meta 写与无 miss_req；按输入/前态可区分比较字段；有限窗口内无额外写或挂死。"
    status: active
  - id: S-FP-011-PREFETCH-MISS
    requirement: MP-FP-011
    stimulus: "prefetch producer 角色经 io_prefetch_req_valid/ready 提交合法 prefetch miss 请求（空 set 或 tag 不匹配），S2 令 io_miss_req_ready=1；miss 被接收后 MissQueue 角色提交对应 refill_req 并在 S2 提供 refill_info（含 pf_source/access 信息、整行数据与全 1 mask）。"
    expected: "S2 io_miss_req_valid=1 且 bits_source=PREFETCH_SOURCE、bits_cmd=M_PFR、bits_pf_source 等于请求 pf_source_value、addr/vaddr 透传；被接收后 S3 安装时 io_prefetch_flag_write_valid=1 且 bits_source 等于来源编号、io_access_flag_write_valid=1 且 bits_flag 等于本次 access 字段，同时 tag/data/meta/latency 写与 refill 规则一致；s3_refill_resp 一拍；命中路径不触发。"
    oracle: "ORA-REFILL 加独立 prefetch 编码表；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-011（basis=inferred；PREFETCH_SOURCE/M_PFR 编码与 access 字段待确认）。"
    completion: "结清 miss_req 一次握手、对应 refill 安装写入与 flag 写、一次 s3_refill_resp；核对 source/cmd/pf_source 与 flag 字段；无错误 way/set 写或重复响应。"
    status: active
  - id: S-FP-012-ADDR-WAY
    requirement: MP-FP-012
    stimulus: "Sbuffer/LSU/MissQueue 角色分别提交合法 store/AMO/refill 请求，地址集覆盖 set 0、低位、高位、255 的目标 vaddr/addr 与 tag 高位差异，way 覆盖 0..3；refill 时 replacer 提供 io_replace_way_way 并响应 io_replace_access；store/AMO 前态在对应 way 的 tag_resp 返回命中。"
    expected: "S0/S1 io_meta_read_bits_idx 与 io_tag_read_bits_idx 等于 ORA-ADDR 对 vaddr 计算的 index；refill S3 io_replace_access_bits_set 等于读 index、bits_way 为候选 way，最终 io_tag_write_bits_way_en 与 io_meta_write_bits_way_en 等于 io_replace_way_way 解码 one-hot；store/AMO 命中时写回 way_en 等于命中 way one-hot；各写只命中目标索引。"
    oracle: "ORA-ADDR 独立 index/way 模型；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-012（get_dcache_idx(vaddr) 由 hash(vaddr[47:12]) 与 vaddr[11:6] 拼接，basis=inferred；hash 常量与 replace_access/replace_way 协议待设计负责人确认，不能以 RTL 内部实现作唯一 oracle）。"
    completion: "逐地址实例核对读 index、replace_access、replace_way 到 way_en 的一致性与无跨 set/way 写入；验证独立函数在边界 set 与 way 0..3 可区分；若 hash 与独立定义不符保留 FAIL/open，不按 RTL 改 oracle。"
    status: active
  - id: S-FP-013-LRSC-MATCH
    requirement: MP-FP-013
    stimulus: "LSU 角色经 io_atomic_req_valid/ready 提交合法 M_XLR 命中请求并随后提交同块地址的 M_XSC 请求，前态行已驻留且保留集为空；S3 观察 lrsc_locked_block/update_resv_set/block_lr 与 SC data_write。"
    expected: "按候选 MP-FP-013：LR 返回 16B 窗口且不写数据，S3 后 io_lrsc_locked_block_valid=1、bits 为块地址并令 io_block_lr=1；SC 在保留匹配时写回 4 bank 字并清除保留集；但 LR/SC 范围自相矛盾且保留集时效/清除/握手边界未确认，确认前不定义通过判据。"
    oracle: "无独立已确认保留集合同；候选 MainPipe/design__functional-points-main-pipe.md#MP-FP-013 与同文档第 11 行不纳入声明冲突（OPEN-03）。"
    completion: "待设计负责人确认纳入范围、保留集时效/清除条件与跨模块交接后，再补合法序列与独立保留集模型比较；当前不作为已检查或通过。"
    status: deferred
    reason: "OPEN-03：候选文档简介称 LR/SC 保留集不纳入本轮，但 MP-FP-013 与历史报告包含；保留集时效、invalid_resv_set/block_lr 协议与 MissQueue 交接无独立合同。关闭条件：设计负责人确认范围与保留集合同；承接方：MainPipe 负责人及 LSU/MissQueue 接口合同。"
  - id: S-FP-013-LRSC-MISMATCH-INVALIDATE
    requirement: MP-FP-013
    stimulus: "LSU 角色提交 M_XLR 后构造 SC 块地址不匹配，或经 io_invalid_resv_set=1 清除保留集后再提交 SC 请求；另在保留有效时提交 probe 观察 io_block_lr。"
    expected: "按候选 MP-FP-013：不匹配或清除后的 SC 仍返回响应但不产生 data_write；保留有效时 block_lr=1 阻止 probe；具体响应字段与保留清除时序待确认，确认前不定义通过判据。"
    oracle: "无独立已确认保留集/清除合同；候选 MainPipe/design__functional-points-main-pipe.md#MP-FP-013 与范围冲突 OPEN-03。"
    completion: "确认范围与清除时序后，用独立保留集模型检查无写回与清除后行为；当前保持未证明。"
    status: deferred
    reason: "OPEN-03：保留集清除/失配路径缺独立合同与合法性定义；关闭条件同 S-FP-013-LRSC-MATCH；承接方：设计负责人及 LSU/MissQueue 接口合同。"
  - id: S-FP-015-BTOT-GROW
    requirement: MP-FP-015
    stimulus: "Sbuffer 角色经 io_store_req_valid/ready 提交合法 store 命中 Branch 行请求；io_btot_ways_for_set 输入表示该 set 当前 BtoT way 数少于 3（含 0..2 与不同空闲 way 分布），S1 tag/meta_resp 命中 Branch way 与旧行数据。"
    expected: "S2 io_miss_req_valid=1 且 bits_isBtoT=1、bits_occupy_way 等字段按独立模型且与请求身份一致；io_mainpipe_info_s2_valid=1 且 s2_next_evict_way 指向该 set 中最低空闲（非 BtoT）way、s2_evict_BtoT_way 按输入；miss 被接收后 S3 走正常 miss 响应路径（store_hit_resp 一次）；请求数据随 miss_req 透传；后续 refill 使用 next_evict_way。"
    oracle: "独立 BtoT/way 状态模型加 ORA-LINE64；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-015（basis=inferred；阈值与 next_evict_way 优先级待确认）。"
    completion: "对每个少于 3 个 BtoT 前态结清 miss_req 握手、s2_next_evict_way 选择与最终响应；核对无写入非目标 way或参数顺序错误；与饱和场景成对区分。"
    status: active
  - id: S-FP-015-BTOT-SATURATE
    requirement: MP-FP-015
    stimulus: "Sbuffer 角色提交合法 store 命中 Branch 行请求；驱动 io_btot_ways_for_set 表示该 set 已有 3 个及以上 BtoT way（含 3 与 4 边界）；S1 返回 Branch 命中。"
    expected: "S2 io_miss_req_valid=1 且 bits_cancel=1（不提供有效 MSHR 接管）；同拍或流水产生 io_store_replay_resp_valid=1 恰一拍且 bits_id 等于请求 id；io_store_hit_resp_valid=0，无 data_write/meta_write/tag_write；Sbuffer 重试保持同 id；阈值 3 为独立模型规则（待确认）。"
    oracle: "独立 BtoT 占满/拒绝模型；来源 MainPipe/design__functional-points-main-pipe.md#MP-FP-015（basis=inferred；阈值 3、cancel/replay 精确时序待确认）。"
    completion: "核对饱和前态下 cancel=1、仅 replay 响应、无 hit_resp/MSHR 完成与阵列写；与增长允许场景成对比较 cancel 与 next_evict_way；有限窗口内无挂死。"
    status: active
  - id: S-FP-016-EXTRA-META-ERROR
    requirement: MP-FP-016
    stimulus: "对 tag 命中 way 的 io_extra_meta_resp_*_error_tl_denied/corrupt 置位，并提交合法 probe/store 请求使 S2 采样该额外元数据错误；观察 S3 io_error_valid 与 probe wb/meta_write 是否完成。"
    expected: "候选 MP-FP-016 期望 S2 汇入 s2_error 并 S3 一拍 io_error.valid（report_to_beu=0）且 probe 完成降级/写回；但当前 RTL io.error 路径与文档冲突（OPEN-02），且 report_to_beu 到 errorSource/severity 映射未确认，确认前不定义通过判据。"
    oracle: "无独立已确认合同；需设计负责人确认 flag 错误是否及如何上报、与 RTL errorSource/severity 的映射（MainPipe/design__functional-points-main-pipe.md#MP-FP-016 与 MainPipe/MainPipe.scala 两侧证据）。"
    completion: "确认合同与字段映射后，再以独立错误注入/前态和可区分 probe 完成检查定义判据；当前不声称已验证。"
    status: deferred
    reason: "OPEN-02：文档要求 extra_meta flag 错误触发 io_error.valid(report_to_beu=0)，当前 RTL 注释称 flag/L2 错误由 L2 上报并仅保留本地正确性位；缺独立合同与端口字段映射。关闭条件：设计负责人确认适用合同版本；承接方：设计负责人及 RERI-BEU 接口。"
  - id: S-FP-017-ECC-ERROR
    requirement: MP-FP-017
    stimulus: "构造 tag 读回码字 ECC 错误与 bank data io_data_ecc_* 可纠/不可纠及 readline_error_delayed 前态，并提交合法 probe 与写回观察 S3 wb.param/corrupt、atomic_resp.error、io_error.valid 及其 bits_errorPaddr/severity/errorSource 与写使能。"
    expected: "候选 MP-FP-017 期望 tag ECC 错误不视为命中且 probe 返回 NtoN/corrupt=1，data readline 错误使写回行 corrupt=1，两种错误产生 io_error.valid 且 report_to_beu=1、paddr 为块地址；但 ECC 码字格式、错误分类与 report_to_beu 到 errorSource/severity 映射缺独立合同，确认前不定义通过判据。"
    oracle: "无独立已确认 ECC 合同；需设计负责人提供 tag/data ECC 码字、flag 位定义、错误分类与 BEU 报告字段映射（候选 MainPipe/design__functional-points-main-pipe.md#MP-FP-017）。"
    completion: "确认 ECC 合同与错误分类后，用独立 ECC 编码/错误前态构造合法激励并定义 corrupt/error 字段比较；当前保持未证明，不作为通过或失败判据。"
    status: deferred
    reason: "C-FP-017 依赖独立 ECC 编码/错误分类合同与 report_to_beu 到 errorSource/severity 映射（OPEN-05/OPEN-02）；缺独立判据和观察映射。关闭条件：设计负责人提供 ECC/flag 位定义与错误报告字段合同；承接方：设计负责人及阵列/ECC 接口合同。"
  - id: S-FP-018-SET-CONFLICT
    requirement: MP-FP-018
    stimulus: "Sbuffer 角色连续经 io_store_req_valid/ready 提交两笔同 set 的合法 store 请求（id 与写入数据字节可区分，addr/vaddr 映射同一 idx），流水占用期间保持第二个 io_store_req_valid=1；两请求按各自路径在 S1 tag/meta/data 响应返回。"
    expected: "第二条与第一笔在 S0/S1/S2/S3 存在 set 冲突时 io_store_req_ready=0，第二个请求保持在 skid buffer 不被接受；冲突解除后第二个请求在 valid && ready 上升沿被接受且顺序在第一条之后；两次 S3 data_write/meta_write 的 idx/way_en 与各请求匹配，io_store_hit_resp_bits_id 按序分别对应两条 id，无丢失/交换/重复响应。"
    oracle: "独立 set 冲突/skid 顺序模型；参考 MainPipe/design__functional-points-main-pipe.md#MP-FP-018 与 MainPipe/skidBufferConnect.sv 仅作候选时序事实（basis=inferred；skid 深度与冲突判据待确认）。"
    completion: "逐拍记录两请求的 valid/ready、接受沿与 S3 写回/响应；核对冲突期 ready=0 且请求未接受、解除后按序接受并各结清一次写回与响应；确认无丢失/交换/额外响应；有限窗口内完成。"
    status: active
  - id: S-RESET-BOUNDARY
    requirement: MP-RESET
    stimulus: "在空流水前态与存在在途事务前态（至少覆盖 store/atomic/probe/refill 各一例）分别断言 reset=1 若干拍后释放，再以新 id/新地址发起合法事务并观察各输入 ready、输出 valid 与阵列写脉冲。"
    expected: "仅能确认 reset 为异步高有效并清零流水有效位（MainPipe.sv 端口/复位实现事实）；复位断言时已接受未交付事务终态、复位持续拍数要求、释放后首个 posedge clock 的 ready/valid/写使能首拍义务缺独立合同，确认前不定义通过判据；不得把复位清零现象当作取消语义正确。"
    oracle: "无独立复位合同；候选仅 MainPipe/MainPipe.sv#L47-L48,L4068 实现事实（basis=open，非独立依据）。"
    completion: "待设计负责人或接口合同确认 reset 生效沿、在途事务取消终态与释放后首拍义务后，补可执行比较；当前仅登记未决，不作为已完成检查或通过。"
    status: deferred
    reason: "MP-RESET basis=open：reset 断言/释放沿、在途取消终态、复位后首拍 ready/valid 义务无独立合同；不得以清零即正确作为依据。关闭条件：取得接口负责人/设计负责人复位合同；承接方：MainPipe 接口合同。"
  - id: S-EXTRA-001-UNCLASSIFIED
    requirement: MP-EXTRA-001
    stimulus: "本阶段不驱动未定义路径；仅静态登记 MainPipe.scala 中出现的候选路径（ECC recovery、s3_replay_to_mq、s3_error_beu、suppress_clean_only_uec 等）及其与现有已声明端口/检查点的覆盖关系。"
    expected: "这些路径在功能点文档未覆盖且未建立独立行为要求与归属；确认前不定义 expected，不纳入已证明范围，也不以 RTL 实现作为 oracle；仅确认其未被现有场景作为通过依据。"
    oracle: "无独立行为合同；仅 MainPipe/MainPipe.scala 静态实现事实（OPEN-06，非独立依据）。"
    completion: "由设计负责人确认这些路径是否属于本层 UT 范围并提供独立行为合同后，才能新增对应场景与比较；当前保持未分类留项，不作为通过或失败判据。"
    status: deferred
    reason: "OPEN-06：RTL 额外路径（ECC recovery、s3_replay_to_mq、s3_error_beu、suppress_clean_only_uec 等）尚未分类且缺独立行为合同。关闭条件：设计负责人确认范围与独立行为合同；承接方：设计负责人。"
```

## 5. 观察点、禁止副作用与完成义务汇总

- 采样相位：所有输入接受与带 ready 输出交付以 valid && ready 的 posedge clock 计一次；无 ready 的响应/写口在 S3 或对应流水拍以 valid 有效值采样一拍；io_data_readline/io_tag_read 读请求在握手拍采样 idx/way/rmask/addr。不得把组合稳定值当作单拍事件，也不为无 ready 通道虚构重发或反压。
- 禁止副作用：store 命中不写 tag，meta_write 只在 coh 变化时出现，miss/replay 路径不得写 tag/data/meta（除 refill 安装）；probe miss 无 meta_write；probe 不写 tag/data；prefetch 命中只写 access flag 不写 tag/data；CAS 不匹配无 data_write；BtoT 饱和拒绝无 hit_resp/MSHR 接管与阵列写；同 set 冲突 skid 保持不得换序或丢 id。
- 完成义务：每个场景必须把已接受请求与其响应按身份（输入 id/地址/顺序）一一结清，统计响应拍数与写脉冲次数，确认无额外、无重复、无丢失，并在有限观察窗口内证明无挂死；对只观察通道以单拍事件计数，不以“出现一次即结束”跳过结清。无法结清的部分回到 gap 并写明原因。
- 观察点限制：OBS-V-01..10 中未确认的端口裁剪和映射保持 gap，不用端口缺失改小 requirement 或宣称通过；checker 与模型位置将在后续 env/model/tests 阶段实现，本阶段只约定契约。

## 6. 大空间与定向/抽样策略

- store 掩码组合空间（64-bit 字节掩码 × 32 bank × 16-bit 数据 × 4 way × 256 set）不做全笛卡尔积：按等价类覆盖整行 64B、整 8B 字各对齐、低 8 字节、单字节写、跨 bank 部分覆盖，配对上电已知旧行与未掩码字节保持；set/way 在 S-FP-012 中覆盖 0/低位/高位/255 与 way 0..3 代表，其余 set 由地址函数与不变式检查，不声称字面穷举 256×4。
- probe 组合按旧 coh（Dirty/Trunk/Branch）× probe_param（toT/toB/toN）× need_data 代表采样；非法降级/升级组合不构造为合法激励，若 producer 合同未覆盖则该输入域保持 open 并列为残余，不通过端口压力伪造成功能反例。
- AMO/AMOCAS 按命令族 × 宽度（B/H/W/D/Q）× word_idx 边界与掩码形态定向采样；大命令编码空间未确认前仅覆盖候选文档明确的 SWAP/ADD 与 CAS 宽度，新命令族出现时回填分类，不放入“其他”。
- 背压/重放与冲突按多拍序列定向构造（miss_req_ready=0、wbq_block_miss_req=1、wb_ready=0、同 set 连续请求）；不复用单拍样本宣称覆盖多拍保持。
- 独立 oracle 的坐标与单位：响应身份由输入 id/地址历史建立，不从返回标签倒推；64B 行按字节、bank 按 16-bit/2 字节、atomic 窗口按 16B（8 bank）、store_mask 按字节位、wmask/rmask 按 bank 位分别换算；整体地址范围相等不代替逐字节比较。
- 随机/约束随机阶段在后续按实际策略处理；本阶段不声称随机覆盖，也不以随机替代定向边界。

## 7. 范围外、未分类与残余

| 项 | 状态与依据 | 处置/承接方/关闭条件 |
|---|---|---|
| ECC 伪错误注入寄存器 pseudo_*、tl_error refill 后注入时序、sms/bloom_filter 预取与 replace_block 专用路径、与 WBQ/MissQueue 真实跨模块握手 | 设计规格 3.3 与候选文档第 144-149 行声明不在本轮单 DUT UT，或由 DCache 顶层覆盖；basis=open/inferred | 不构造本层通过信用；跨模块由 DCache 顶层用例承接；如纳入需设计负责人提供注入时序/编码/prefetch-replacer 合同 |
| 候选功能点简介与 MP-FP-013 的 LR/SC 范围矛盾 | OPEN-03；S-FP-013 两场景 deferred，矩阵 gap | 设计负责人确认是否纳入及保留集合同；确认前不写 out-of-domain 或 PASS |
| refill flag 错误与 extra_meta 错误的 io_error 路径冲突（MP-FP-010/016） | OPEN-02；S-FP-010-IO-ERROR 与 S-FP-016-EXTRA-META-ERROR deferred，矩阵 gap | 设计负责人确认合同版本与 report_to_beu 到 errorSource/severity 映射；refill error_flag_write 部分仍可在 S-FP-010-ERROR-FLAG 独立核对 |
| tag/data ECC 错误分类与 BEU 报告（MP-FP-017） | OPEN-05/OPEN-02；S-FP-017-ECC-ERROR deferred，矩阵 gap | 设计负责人提供 ECC 码字/flag 位定义与错误报告合同；确认前不定义 corrupt/error 判据 |
| 复位取消边界（MP-RESET） | basis=open；S-RESET-BOUNDARY deferred，矩阵 gap | 接口负责人/设计负责人提供复位合同；不得以清零即正确 |
| 未分类 RTL 额外路径（ECC recovery、s3_replay_to_mq、s3_error_beu、suppress_clean_only_uec 等） | OPEN-06；S-EXTRA-001-UNCLASSIFIED deferred，矩阵 gap | 设计负责人确认范围与独立合同；确认前不纳入已证明范围 |
| 未映射接口/输出端口：io_tag_evict/io_data_evict/io_evict_done/io_evict_set/io_misstrack_install/io_prefetch_stat/io_perf_0..5_value/io_status_dup_*、io_wbq_conflict_check、io_store_block_req/block、io_replace_req_bits_addr/vaddr 等 | 行为要求 MP-FP-001..018 未覆盖（OBS-V-09/V-10）；无独立行为合同 | 作为未映射接口留项登记，不计入覆盖或通过；需设计负责人确认是否属于本层要求并补 requirement/checkpoint |
| 观察缺口 OBS-V-01..08 中的端口裁剪/映射/门控不确定项 | 设计规格 OBS-01..08 与 OPEN-02/05/06 | 确认前相关矩阵项保持 gap；不按端口现状降低要求或删除难验行为 |
| prefetch_stat 统计口径 | OBS-V-07/OPEN-06 | 不由计数命中声称正确；需上层 prefetch 合同 |

审计口径：上述残余与 gap 不会因工作流结束或登记残余自动变成 PASS；最终交付时须如实报告未证明范围与关闭条件。

## 8. 后续实现与一致性自检约定

- tests 中每个 active 场景用例必须使用 @pytest.mark.scenario 关联本文件的场景 ID；标记只声明关联，不代替真实合法驱动、独立 expected、观察比较与完成义务。
- coverage 组与 bin 需对应本文件行为族/结果域并记录真实观察且已比较的事务；coverage 实现或 tests 内建立一致性自检，核对行为族、结果域、场景 ID、scenarios 与 behavior_matrix 无漏行/无孤立场景、非法状态与缺 reason 检查；自检通过只证明账目一致，不证明 oracle 或行为全集正确，不替代仿真。
- env/checker 必须实现第 2.4 节列出的独立 oracle 与禁止副作用检查；模型自检须包含代表性错误算法正负控制，证明能区分正确与错误实现。
- 本阶段不运行 DUT、不写运行用激励代码、不填写场景 pass/fail 或 run/nodeid；后续运行阶段只在当前同轮签名运行和真实 nodeid/波形证据基础上更新矩阵状态与报告。
- 范围变化（删除 bin、降低 goal、缩小交叉、扩大排除、改变场景 active/deferred 或验收阈值）须说明独立依据与影响，涉及验收范围时请用户确认；不得为追覆盖率扩大非法激励或删除难验行为。


## 9. 功能覆盖模型实现（7.1 / 7.2）

### 9.1 覆盖组、追溯与采样归属

`ut_project/coverage.py` 使用 Toffee 的 `CoverGroupDef`、`CoverPointDef`、`CrossDef`、`Bin`、`Iff` 按行为族 × 结果域矩阵建立 7 个正式功能覆盖组（`capture=True`，实例名 `mainpipe.<group>`）。每个 `CoverPointDef.description` 使用精确的 checkpoint ID（例如 `C-FP-001`，分批检查按精确字符串核对）；行为族、需求与场景关联记录在组 `description` 与下表；每个 bin 对应一个 active 场景的合法激励入口、真实采样沿/接口和独立比较器归属。覆盖定义只声明待观察与待比较的语义快照，不表示已运行、已比较或已通过；正式采样只在 Monitor 对同一事务完成独立 checker 比较后调用 `MainPipeCoverage.sample_<group>(snapshot)`。

| 覆盖组 | 行为族 | 需求 | 检查点 | active 场景 | 观察对象与采样接口 | 合法激励入口与比较器 |
|---|---|---|---|---|---|---|
| `mainpipe.store` | G-STORE | MP-FP-001..004 | C-FP-001..004 | S-FP-001-STORE-HIT, S-FP-002-STORE-MASK, S-FP-003-STORE-MISS, S-FP-004-STORE-REPLAY | `outcome/mask_form/hit_coh/miss_reason/full_overwrite/replay_cause/readline`；`sample_store()` | `io_store_req_valid&&ready` S0 接受；S3 `data_write/meta_write/store_hit_resp/store_replay_resp` 与 S2 `miss_req`；ORA-LINE64 + ORA-MASK-INV 比较通过后采样 |
| `mainpipe.atomic` | G-ATOMIC | MP-FP-005, MP-FP-006, MP-FP-014 | C-FP-005, C-FP-006, C-FP-014 | S-FP-005-AMO-HIT, S-FP-006-AMO-MISS-REFILL, S-FP-006-AMO-REPLAY, S-FP-014-AMOCAS-MATCH, S-FP-014-AMOCAS-MISMATCH | `outcome/amo_cmd/cas_width/word_idx/mask_form/replay_cause/write_enable`；`sample_atomic()` | `io_atomic_req_valid&&ready` S0 接受；S3 `atomic_resp/data_write` 与 S2 `miss_req`；ORA-ALU + ORA-LINE64 比较通过后采样 |
| `mainpipe.probe` | G-PROBE | MP-FP-007, MP-FP-008 | C-FP-007, C-FP-008 | S-FP-007-PROBE-DIRTY, S-FP-007-PROBE-CLEAN-DATA, S-FP-007-WB-BACKPRESSURE, S-FP-008-PROBE-MISS | `outcome/old_coh/probe_param/need_data/wb_param/has_data/wb_backpressure/meta_write`；`sample_probe()` | `io_probe_req_valid&&ready` S0 接受；S3 `wb/meta_write/probe_resp`；ORA-COH 比较通过后采样 |
| `mainpipe.refill` | G-REFILL | MP-FP-009, MP-FP-010, MP-FP-011 | C-FP-009, C-FP-010, C-FP-011 | S-FP-009-REFILL-LOAD, S-FP-009-REFILL-STORE, S-FP-010-ERROR-FLAG, S-FP-011-PREFETCH-HIT, S-FP-011-PREFETCH-MISS | `kind/new_coh/error_flag/pf_source/access_flag/tag_data_write`；`sample_refill()` | `io_refill_req`/`io_prefetch_req` `valid&&ready`；S3 `tag/data/meta/flag` 写与 `mainpipe_info`；ORA-REFILL/ORA-PREF 比较通过后采样 |
| `mainpipe.address` | G-REFILL（MP-FP-012） | MP-FP-012 | C-FP-012 | S-FP-012-ADDR-WAY | `request_kind/set_index/hit_way/replace_way/way_en`；`sample_address()` | store/AMO/refill 请求入口；S0/S1 读 index 与 S3 `way_en/replace_way`；ORA-ADDR 比较通过后采样 |
| `mainpipe.growth` | G-GROWTH | MP-FP-015 | C-FP-015 | S-FP-015-BTOT-GROW, S-FP-015-BTOT-SATURATE | `outcome/btot_count/next_evict_way/cancel`；`sample_growth()` | Branch store 命中 + `io_btot_ways_for_set`；S2 `miss_req/mainpipe_info/store_replay_resp`；独立 BtoT 模型比较通过后采样 |
| `mainpipe.pipeline` | G-PIPELINE | MP-FP-018 | C-FP-018 | S-FP-018-SET-CONFLICT | `conflict/order`；`sample_pipeline()` | 同 set 连续 store 的 `valid/ready` 接受沿与两次 S3 写回/响应；独立 set 冲突/skid 顺序模型比较通过后采样 |

### 9.2 覆盖点、bin 与必要交叉

- `mainpipe.store`：`outcome` {hit, miss, replay}；`mask_form` {full_line, aligned_word, low_8b, single_byte, partial_bank}；`hit_coh` {trunk, dirty}（iff outcome=hit）；`miss_reason` {tag_miss, coh_no_permission}（iff outcome=miss）；`full_overwrite` {no, yes}（iff outcome=miss）；`replay_cause` {miss_ready_low, wbq_block}（iff outcome=replay）；`readline` {readline_issued, no_readline}（iff outcome=hit）。交叉 `outcome_x_mask` 仅 include 关键组合 (hit×5 种 mask 形态、miss×full_line/single_byte、replay×single_byte)；`outcome_x_full_overwrite` include (miss,no)/(miss,yes)。
- `mainpipe.atomic`：`outcome` {amo_hit, amo_miss_refill, amo_replay, cas_match, cas_mismatch}；`amo_cmd` {swap, add}（iff AMO 结果域）；`cas_width` {b, h, w, d, q}（iff CAS 结果域）；`word_idx` {w0, w1, w7}；`mask_form` {full, partial}；`replay_cause` {miss_ready_low, wbq_block}（iff amo_replay）；`write_enable` {not_written, written}。交叉 `cas_outcome_x_width` include 5 宽度 × 匹配/不匹配共 10 组；`amo_outcome_x_cmd` include (amo_hit,swap/add)、(amo_miss_refill,swap)、(amo_replay,swap)。
- `mainpipe.probe`：`outcome` {hit_dirty, hit_clean, miss}；`old_coh` {dirty, trunk, branch}（iff hit）；`probe_param` {toT, toB, toN}（iff hit）；`need_data` {no, yes}（iff hit）；`wb_param` {TtoT, TtoB, TtoN, NtoN}；`has_data` {no, yes}；`wb_backpressure` {no_stall, stalled}（iff hit）；`meta_write` {unchanged, written}（iff hit）。交叉 `coh_x_param` include 合法降级/同态组合（dirty×toT/toB/toN、trunk×toT/toB/toN、branch×toB/toN，inferred）；`coh_x_need_data` include 三种 coh × need_data 0/1 共 6 组。
- `mainpipe.refill`：`kind` {load_refill, store_refill, prefetch_hit, prefetch_miss}；`new_coh` {trunk, dirty}（iff load/store refill）；`error_flag` {none, denied, corrupt}（iff load/store refill，仅 error_flag_write，io_error 部分 deferred）；`pf_source` {zero, nonzero}（iff prefetch_miss）；`access_flag` {written}（iff prefetch hit/miss）；`tag_data_write` {not_written, written}。交叉 `kind_x_new_coh` include (load_refill,trunk)/(store_refill,dirty)；`refill_x_error_flag` include (load_refill,none/denied/corrupt)/(store_refill,none)；`prefetch_kind_x_access_flag` include (prefetch_hit,written)/(prefetch_miss,written)。
- `mainpipe.address`：`request_kind` {store_hit, amo_hit, refill}；`set_index` {zero(0), low(1..15), high(240..254), max(255)}；`hit_way` {way0..way3}（iff store_hit/amo_hit）；`replace_way` {way0..way3}（iff refill）；`way_en` {w0=1, w1=2, w2=4, w3=8}。
- `mainpipe.growth`：`outcome` {grow, saturate}；`btot_count` {zero..four}；`next_evict_way` {way0..way3 one-hot}（iff grow/saturate）；`cancel` {no, yes}。`mainpipe_info.s2_next_evict_way = PriorityEncoderOH(~btot_ways_for_set)` 在 grow 与 saturate 两种结果下都驱动该端口，C-FP-015 的观察也包含 `s2_next_evict_way`；way3 仅在 3 个 way 为 BtoT（阈值 3 饱和）时可达，故该覆盖点按 grow/saturate 采样（2026-12-25 复核修正，原 iff grow 使 way3 不可达）。交叉 `outcome_x_cancel` include (grow,no)/(saturate,yes)；`btot_count_x_outcome` include (zero/one/two,grow) 与 (three/four,saturate) 以区分阈值 3 边界。
- `mainpipe.pipeline`：`conflict` {no_conflict, same_set_conflict}；`order` {in_order}。

### 9.3 未建 bin 的延迟项与观察缺口

以下矩阵项缺少独立 expected 或可比较观察，按第 3/7 节保持 gap/deferred，不在本阶段发明 bin 或合法激励：G-LRSC（MP-FP-013；S-FP-013-LRSC-MATCH、S-FP-013-LRSC-MISMATCH-INVALIDATE）、G-ERROR（MP-FP-016/017；S-FP-016-EXTRA-META-ERROR、S-FP-017-ECC-ERROR）、G-RESET（MP-RESET；S-RESET-BOUNDARY）、G-UNCLASSIFIED（MP-EXTRA-001；S-EXTRA-001-UNCLASSIFIED）、S-FP-010-IO-ERROR，以及 OBS-V-01..08 所列端口裁剪/映射/门控不确定项（store_mask 64→32 映射、atomic 16B 窗口映射、probe_resp coh/data 与 id 映射、store_hit_resp.miss 字段、错误上报字段映射、prefetch_stat 口径、ECC recovery 门控、未映射接口）。为满足 checkpoint 到 coverage 实现的逐项关联，`coverage.py` 另设 `DEFERRED_DISPOSITION` 辅助组（`capture=False`，实例 `mainpipe.selfcheck.deferred_disposition`），用精确 description 为 C-FP-013/C-FP-016/C-FP-017/C-RESET/C-EXTRA-001 记录 `open_contract`/`match_open`/`mismatch_invalidate_open` 处置 bin；它只由自检抽样，不是功能 bin，不进入正式功能覆盖 JSON，也不代表 DUT 行为已检查。这些项确认合同后再新增对应覆盖点/bin、场景与自检，不以删 bin 或降 goal 换取绿色结果。

### 9.4 采样接口、辅助自检与当前状态

- `MainPipeCoverage()` 以 `capture=True` 实例化正式组并提供 `sample_store/sample_atomic/sample_probe/sample_refill/sample_address/sample_growth/sample_pipeline(snapshot)` 与通用 `sample(group, snapshot)`；`_validate_snapshot` 拒绝缺字段快照。快照字段为语义值（结果域/coh/param 字符串、0/1 标志、set_index、word_idx、one-hot way_en/next_evict_way、btot_count 等），门控字段在 Iff 为假时为 None。Monitor 仅在独立 checker 比较通过后采样；失败/未比较事务不采样。
- 辅助自检使用 `capture=False` 的 `mainpipe.selfcheck.<group>` 实例，与正式组隔离，不进入正式功能覆盖 JSON：`run_coverage_selfcheck()` 对每个 bin/交叉组合抽样代表性向量并断言 `goal_met`、无 illegal hit、样本数一致；对主字段注入域外值做负对照并断言目标 bin 计数不变；同时核对 verification 规格的 active/deferred 场景集合与 `ACTIVE_SCENARIOS`/`DEFERRED_SCENARIOS` 一致、全部 active 与 deferred 场景出现在覆盖描述中、全部 20 个设计检查点由精确 description 覆盖（含 `DEFERRED_DISPOSITION` 辅助组）、每个覆盖点 bin 非空，以及 goal/weight/at_least 未被改动。`tests/test_coverage_model.py` 以 `@pytest.mark.selftest` 登记该自检。
- 当前阶段只实现覆盖定义、bin/交叉与采样接口，并在本地 selftest 中核对模型自洽（辅助组 `capture=False`）；尚未在真实 DUT 用例中执行正式采样路径，不宣称功能覆盖已命中或功能正确性已通过。正式组命中与计数留待后续环境、模板与全面测试阶段以同轮签名运行核对。

### 9.5 覆盖模型参数与交叉范围核对

- 所有正式组、覆盖点和交叉的 `goal` 保持默认 100.0，未降低目标；覆盖点 `weight=1`、交叉 `weight=1`/`at_least=1`，普通 bin 使用默认 `at_least=1`，无 ignore/illegal bin、无排除项；自检对上述参数做断言。
- 交叉 `include` 仅显式列出 9.2 所列合法组合，不删除必需矩阵单元；延迟/gap 单元按 9.3 不建 bin 并在第 3/7 节保留处置，不以缩小交叉、删除 bin 或扩大排除获取绿色结果。
- 如后续确认新合同需要增删 bin、修改交叉或场景 active/deferred 状态，须在验证规格说明依据、影响与受影响自检/场景，涉及验收范围时请用户确认。


## 10. 基础事务 API 与最小合法事务（阶段 9）

本节记录基础事务 API 的可用入口、最小合法事务与前态构造，以及后续基础 API 测试必须使用的独立判据。
本阶段仅实现并校验接口，不实现或运行尚未实现的功能模板，不把 API 可用或既有环境自检写成 DUT 功能通过。

### 10.1 事务生命周期与 API 职责

- 构造与校验：`make_request(channel, fields)` 与各通道构造器 `make_store_request / make_atomic_request / make_probe_request / make_refill_request / make_prefetch_request` 在入口校验字段集合、类型、位宽和合法域；未知字段、缺失字段、越界值、非法对齐或互斥参数在驱动任何引脚前报错，不静默补零。
- offer/submit：`env.offer(request)`（别名 `env.submit(request)`）只把已校验请求登记到唯一驱动，不推进时钟；返回的句柄记录 `offered/offer_cycle/offer_seq`。同一通道已有在途请求时报错。
- 接受：`env.wait_accepted(handle, timeout_cycles=...)` 推进 Execution 周期，仅在采样快照出现该通道 `valid && ready` 时置 `accepted=True` 并记录 `accepted_cycle`；超时抛 `AcceptanceTimeout`。`env.send_*()` 等价于 offer 后等待接受，不等待响应。
- 响应：`env.receive_response(timeout_cycles=..., kind=..., id=...)` 从唯一事件队列按 kind/id 过滤读取；`env.wait_response(handle, kind=..., timeout_cycles=...)` 按句柄读取。带 ready 的输出（`wb`、`miss_req`）只在同拍 `valid && ready` 记一次交付；无 ready 的响应/脉冲（`store_hit_resp`、`store_replay_resp`、`atomic_resp`、`probe_resp`、`s3_refill_resp`）按 valid 拍记录。写脉冲（tag/meta/data/flag write）不伪造为响应事件，测试从同拍全通道快照或响应事件快照检查写字段。
- 完成：每个请求都有 `completion` 义务（事件种类合取的可选分支）；默认：store={store_hit_resp} 或 {store_replay_resp}，atomic={atomic_resp}，probe={wb, probe_resp}，refill={s3_refill_resp}，prefetch={access_flag_write} 或 {miss_req}；调用方可显式覆盖。`env.wait_completed(handle)` 有界等待义务结清；`env.finish(timeout_cycles=..., observe_cycles=...)` 仅推进合同允许的有限周期，检查 accepted 未完成、offered 未接受、unexpected/duplicate 响应，不自动补响应、复位或发出未授权事务。
- 前态与外部角色：`preload_line(set_index, way, ...)`（兼容 `set_array_line`）建立阵列角色已知行；`clear_array()`；`set_control(name, value)/clear_control(name)` 配置 `tag_read_ready/data_readline_ready/miss_req_ready/wb_ready/tag_evict_ready/data_evict_ready/wbq_block_miss_req/store_block/replace_block/btot_ways_for_set/invalid_resv_set/replace_way`；`provide_refill_info(...)` 排队 MissQueue refill_info，在观察到该请求 S2 拍时驱动；`clear_refill_info()`。测试不调用 bundle.drive、set_input 或额外 Step；所有输入由 env 唯一驱动、同拍全通道快照采样。

### 10.2 最小合法事务与前态构造

| 事务类型 | 最小合法字段/前态 | 独立 expected 判据（后续测试必须实现） | 状态与来源 |
|---|---|---|---|
| store 命中整行 | `addr/vaddr` 64B 对齐且低 12 位页内偏移一致，`mask` 非零且全 1，唯一 `id`；array 预置命中 way 的行（tag 匹配、coh=Trunk/Dirty、已知旧行） | 由输入行与字节掩码独立合并：wmask 覆盖全部 32 bank，data_write 数据等于输入整行，未选 way 保持；`tag_write=0`；`meta_write` 仅在 Trunk→Dirty 时出现；恰一拍 `store_hit_resp` 且 id 匹配，无 miss/replay | inferred：MP-FP-001/002、S-FP-001；mask 映射 OBS-V-01/OPEN-05 保持 open |
| store 命中部分字节 | 同上，`mask` 为单字节或部分 bank；array 预置已知旧行 | 独立按每 bank 2 bit 字节掩码推导 `bank_write/bank_full_write/rmask/wmask`：整 bank 覆盖不读行，部分覆盖发起 data_readline 且 rmask 只含部分 bank；data_write 按旧行逐字节保留未掩码字节；响应 id 匹配且无额外写 | inferred：MP-FP-002、S-FP-002；64→32 映射 OPEN-05 不写 confirmed |
| store miss | 空 set 或 coh 无写权限；`addr/vaddr` 合法；`io_miss_req_ready=1`、`io_wbq_block_miss_req=0` | 由请求独立推导 S2 `miss_req` 的 addr/vaddr/store_data/store_mask/source=STORE_SOURCE/cmd=M_XWR/id/full_overwrite（整行全 1 时 1）；被接受后 S3 一次 `store_hit_resp` 且无阵列写；miss 位无端口（OBS-V-04）不作直接字段比较 | inferred：MP-FP-003、S-FP-003；编码常量待 producer 合同确认 |
| atomic 命中 | `cmd`、`addr/vaddr`、`word_idx`、`amo_data/amo_mask/amo_cmp` 合法；array 预置命中行且 coh 有写权限 | 从旧 8B 字与 amo_* 独立计算 ALU 结果和按掩码合并后的 4 bank 写回；`atomic_resp.data` 为操作前 16B 窗口（8 bank 映射见 OBS-01），`miss=0/replay=0`；无 tag/meta 写 | inferred：MP-FP-005/014、S-FP-005/014；cmd/amo_mask 编码与窗口映射 open |
| probe 命中/未命中 | `probe_req` 全字段由构造器显式提供，`probe=1` 且 local_evict/replace/miss 选择器互斥；array 预置命中行或空 set | 由旧 coh × probe_param 独立查表推导新 coh、wb.param、hasData（脏行或 need_data=1 带整行数据）、voluntary=0、块地址；meta_write 仅在 coh 变化时出现且指向命中 way；无 tag/data 写；probe miss 返回 NtoN/hasData=0 且无 meta 写 | inferred：MP-FP-007/008、S-FP-007/008；coh/probe_param 编码、probe_resp id 3-bit 裁剪与无 coh/data 端口保持 gap |
| refill 安装 | `refill_req` 全字段显式提供；`set_control("replace_way", way)`；`provide_refill_info(...)` 提供完整 store_data/store_mask/miss_param/error_tl_* /refill_latency | 由 refill_req 与 refill_info 独立推导 tag=paddr[47:12]、idx、way_en=replace_way one-hot、整行 data、全 1 wmask、新 coh（load=Trunk/store=Dirty）、flag 写与 `s3_refill_resp` 一次；无错 way/set 写 | inferred：MP-FP-009、S-FP-009；ECC recovery 门控 OBS-V-08/OPEN-02 保持 open；S2 拍位关系待确认 |
| prefetch 命中/未命中 | `prefetch_req` 的 paddr/vaddr/pf_source_value 合法；array 预置命中行或空 set；miss 前态需 miss_req 握手可接受 | 命中：仅 `access_flag_write`（idx/way_en 命中 way，flag 按独立规则），不写 tag/data/meta；未命中：`miss_req` 的 source=PREFETCH_SOURCE、cmd=M_PFR、pf_source 透传；对应 refill 安装时写 prefetch_flag/access flag | inferred：MP-FP-011、S-FP-011；PREFETCH_SOURCE/M_PFR/access 编码与 prefetch_stat 口径 open，计数不作判据 |

最小 API 测试可先以 store 命中整行/部分字节为入口，其余事务类型通过与上表一致的构造器、前态构造和独立判据扩展；未执行的场景不得因 API 存在或接口自检而标记 PASS。

### 10.3 显式校验规则

- 字段集：请求必须提供该通道导出的全部字段且不得含未知字段；字段值必须为非负整数（拒绝 bool 充数）并满足导出位宽；错误消息保留 missing/extra 与位宽位置。
- 对齐与地址关系（inferred）：`store_req/atomic_req/probe_req/refill_req` 的 `addr` 与 `vaddr` 低 6 位必须为 0（64B 块对齐），二者低 12 位页内偏移必须一致；`prefetch_req` 对 `paddr/vaddr` 施加同一规则。物理/虚拟高位页号允许不同，以保留地址翻译语义。
- store 掩码：`store_req.mask != 0`，不静默补掩码；不在此阶段猜测 64→32 bank 映射之外的编码限制。
- probe 互斥：`probe/local_evict/replace/miss` 选择器至多一个为 1；probe 路径要求 `local_evict_tag/local_evict_clean_only/local_evict_way_en=0`；local_evict 路径的 `local_evict_way_en` 必须为 one-hot（1/2/4/8）。
- 前态/控制：预置行字段仅允许已知字段并校验 set 0..255、way 0..3、tag 36-bit、coh 2-bit、data 512-bit 及 flag/ecc 位宽；`set_control` 仅接受语义名并校验目标输入位宽（未知名报错）；`provide_refill_info` 要求全部 6 个导出字段且校验位宽；`completion` 只接受已声明事件种类，空/未知报错。

### 10.4 独立判据来源与未决项回补

独立 expected 仍按第 2.4 节 ORA-LINE64/ORA-MASK-INV/ORA-ALU/ORA-COH/ORA-REFILL/ORA-PREF/ORA-ADDR 实现，不读取 DUT 输出生成 expected；API 的 ledger 与 check_store_hit 仅负责接受/响应/完成对账和字段比较，不替代独立模型。后续阶段需用错误算法正负控制证明判据可拒绝错误实现。

| 未决项 | 当前处理与影响 | next_action |
|---|---|---|
| producer 编码（STORE_SOURCE/M_XWR/AMO 命令/probe_param/coh/access/flags） | derive 模式无 confirmed 输入；最小事务表与校验不把候选编码写成 confirmed，相关 expected 保持 inferred | 请设计负责人提供 producer/LSU/Sbuffer/MissQueue/ProbeQueue 编码合同；确认后回填来源与 confirmed |
| store_mask 64-bit→wmask/rmask 32-bit 映射（OBS-V-01/OBS-02/OPEN-05） | 接口只校验位宽与非零；部分字节独立合并判据保持 inferred，不能按 RTL 改平 | 取得独立 mask 编码合同后实现 ORA-MASK-INV 并做错误算法对照 |
| atomic 16B 窗口 word_idx 映射（OBS-01） | 响应 data 按 128-bit 观察、不从 512-bit 行直接取值；窗口模型待确认 | 确认 word_idx→8 bank 映射后实现独立窗口 expected |
| atomic_req 无 id 端口（静态候选 S-ATOMIC-ID-1）与 probe_resp id 3-bit 裁剪（OBS-V-03） | 请求构造仍完整提供导出字段；atomic/probe 响应按同通道已接受顺序关联，响应 id 仅作观察字段，不伪造请求 id 映射 | 确认上游身份映射/顺序合同；多请求并发前先解决顺序关联边界 |
| probe_resp 无 coh/data 字段（OBS-05） | 仅以 wb/meta_write 间接观察降级结果，probe_resp 只作单拍事件计数 | 取得 ProbeQueue 消费者合同或明确间接观察盲区 |
| tag_resp 43-bit 编码与 ECC 误码前态 | env 目前仅把 36-bit tag 写入低 36 位、其余位保持环境默认值，不等于 ECC 码字合同；基础事务暂以默认 tag/无 ECC 错误前态为合法边界 | 设计负责人提供 tag/meta ECC 码字格式与错误分类合同后补合法 ECC 前态，不以 RTL 反推 |
| 地址 index（get_dcache_idx hash，OPEN-05） | array 预置要求显式 set_index；env 的 _set_from_vaddr 仅用于存储一致性，不是 DUT oracle；不据此声称地址函数正确 | 确认独立地址分解合同后实现 ORA-ADDR 并核对边界 set/way |
| refill info S2 拍位与 replace_way 握手（MP-FP-009/012） | 接口按观察到的 mainpipe_info_s2_valid 驱动排队 refill_info、并允许 set_control(replace_way)；S2 采样拍位与重放边界仍为 inferred | 取得 MissQueue/replacer 握手合同后确认拍位并补重放/ECC recovery 对照 |
| 复位取消与在途终态（MP-RESET） | `reset()` 仅提供合法清账入口，不定义复位取消判据；复位场景保持 deferred | 设计负责人/接口合同确认复位生效沿、取消终态与首拍义务 |
| replay 完成语义 | API 允许一次 replay 响应结清该次尝试；重试作为新 offer 单独记录；不把重试合并成假完成 | 后续 S-FP-004/006 用历史模型逐 identity 对账重试次数，保持原始反馈 |

新增 API 不改变第 3/4 节场景 active/deferred 状态、第 9 节覆盖 bin/goal，也不产生正式功能覆盖命中；基础 API 功能测试与独立模型实现留待后续阶段按同轮真实运行和 nodeid/波形证据验收。
