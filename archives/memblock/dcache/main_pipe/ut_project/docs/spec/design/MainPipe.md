
# MainPipe 设计规格

本文件是 MainPipe 单 DUT UT 的设计要求入口，记录本次 DUT 身份、配置与接口、责任边界、主要风险、覆盖目标和退出约定。输入准备路径为 `derive`：`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`，且 `ut_dut_package=null`、`ut_native_build_recipe=null`。因此本文所有要求均保持 `inferred` 或 `open`，不冒充 `confirmed`。

## 1. 范围、身份与输入资料

### 1.1 DUT 与工程入口

| 项 | 值 |
|---|---|
| DUT / RTL top | `MainPipe`（`module MainPipe`，RTL 顶层无 Verilog parameter） |
| 工程 | `ut_project`，testbench `mainpipe`，`bench=.` |
| 源码入口 | `MainPipe/MainPipe.sv`（top）及 `MainPipe/filelist.f` 列出的子模块源文件 |
| 构建输入清单 | `AMOALU.sv`、`Arbiter5_MainPipeReq.sv`、`DCacheEccCorrect.sv`、`DCacheEccDetect_160.sv`、`MainPipe.sv`、`skidBufferConnect.sv` |
| 工程入口 | `ut_project/workspace.json`（fixtures=`conftest.py`、environment=`env/__init__.py`、tests=`tests`）、`pytest.ini`、`toffee.toml`；scaffold 已生成骨架，env/fixtures/tests 实现由后续阶段补齐 |
| 规格路径 | design=`docs/spec/design/MainPipe.md`；verification=`docs/spec/verification/MainPipe.md` |
| 构建状态 | 尚无 native 包；未登记 `ut_dut_package` 或 `ut_native_build_recipe`，后续 DUT 创建阶段按实际 RTL 与 filelist 构建 |

输入盘点来自 `ut_project/results/input_inventory.json`，RTL 文件指纹如下；任何 RTL 或头文件变化都需要重新盘点并复验：

| 文件 | SHA-256 |
|---|---|
| `MainPipe/MainPipe.sv` | `329904c2684bf066bff5caa792bd424d446e9dd398ebe4cdf0de1250216cacd4` |
| `MainPipe/AMOALU.sv` | `b5ae7e99cc6a1f26ccc41978e982720c759e11b231fd3455a14e8c2672e9b157` |
| `MainPipe/Arbiter5_MainPipeReq.sv` | `d295ed041c0dcce7d992d76655dc7456f31b84c289ac37945eaeb101273bddcf` |
| `MainPipe/DCacheEccCorrect.sv` | `f2d6f363cfeee1b930530b1511b94f79315cc5e40b65252a2c603d3093f19a85` |
| `MainPipe/DCacheEccDetect_160.sv` | `a52f134a2c9ed55e352da57814963c36ad0d59140a4e98fc3c58342a3aeb03a8` |
| `MainPipe/skidBufferConnect.sv` | `6ca97ca4d1b6b0880de3b38c77a7a09ab7e779fc518e823f15c9e41bd3fe7e08` |
| `MainPipe/MainPipe.scala` | `836c7a9834d0029a4f5e6e3a89ca669c7650364218468f24f3f6f0a6d8a8001a` |
| `MainPipe/DCacheWrapper.scala` | `c52c521b927b8a6519d8e589baf6f612d7f606bf8c9fa47ee61ea6e0cd2beb4b` |

### 1.2 已有参考资料与版本状态

工作区中已有先前工程整理的设计与验证文档：`MainPipe/design__functional-points-main-pipe.md`（MP-FP-001..018）、`MainPipe/design__README.md`、`MainPipe/verification__README.md`、`MainPipe/verification__main-pipe-20261025.md`。这些文档不在 `documents` 登记列表中，且文档自身声明“设计确认待完成”，只能作为候选来源（inferred/open），不能当作已确认独立依据。

历史报告绑定的基线为 XiangShan `kunminghu-v3 @ 893e1580` / DefaultConfig（`soc-split/rtl` 生成）；`design__README.md` 还记录根默认基线曾为 `public-a0c2a26cb`。本轮输入没有独立 git/commit 标识，实际身份以第 1.1 节文件指纹为准；并且当前 RTL 中已能看到相对文档更新过的逻辑（例如错误上报路径和 ECC recovery 门控，见第 5 节），因此基线/版本一致性列为待确认项。

## 2. 参数、配置与接口

### 2.1 参数与固定位宽

以下由 `MainPipe.sv` 端口和现有功能点文档归纳，均为 inferred：

- 顶层无 Verilog parameter；按 DefaultConfig 生成，未在工程中增加单 DUT 配置 override。
- 缓存行 64B（512-bit data）；256 set（`idx` 8 bit）；4 way（`way_en` 4 bit one-hot；replacer 接口的 way 为 2 bit）。
- 32 个数据 bank × 16 bit（`io_data_resp_0..31_raw_data`、`io_data_write_bits_data_0..31`），`data_readline.rmask` 与 `data_write.wmask` 为 32-bit bank 掩码；`word_idx` 3 bit 选择 8 个 bank（16B 窗口）。
- `store_data` 512 bit；`store_mask` 64 bit（每 16-bit bank 2 bit，64B 行内按字节编码）；`amo_data`/`amo_cmp`/`atomic_resp.data` 128 bit；`amo_mask` 16 bit（字节掩码）。
- `addr`/`paddr` 48 bit；`vaddr` 50 bit；`tag_write.tag` 36 bit（paddr[47:12]）；tag/meta 写 `idx` 8 bit、`way_en` 4 bit；`error_flag_write`/flag 写带 idx/way_en。
- `probe_req` 参数包含 `probe_param` 2 bit、`probe_need_data`、`source`/`cmd`/`vaddr`/`addr`/`store_*`/`amo_*`/`word_idx`/`pf_source`/`id` 等；`atomic_resp` 含 `data`、`source`、`miss`、`miss_id`、`replay`、`error`、`tl_error_tl_denied`/`tl_error_tl_corrupt`、`ack_miss_queue`、`id`。
- `MainPipe.sv` 有 1157 个扁平端口（含 `clock`/`reset`）；其中 `io_status_dup_0..71_*` 和 `io_data_write_dup_*` 为复制/导出型状态输出，不是新增独立功能要求。

### 2.2 接口组（由公开端口归纳）

| 接口组 | 端口 | 说明 |
|---|---|---|
| store（Sbuffer） | `io_store_req_*`、`io_store_replay_resp_*`、`io_store_hit_resp_*` | store 请求、反压重试响应、命中/miss 完成响应 |
| atomic（LSU） | `io_atomic_req_*`、`io_atomic_resp_*` | AMO/LR/SC 请求与一次性响应（含窗口数据、miss/replay/error） |
| probe / evict | `io_probe_req_*`、`io_probe_resp_*`、`io_tag_evict_*`、`io_data_evict_*`、`io_evict_done_*` | probe 请求、响应、tag/data evict 与完成 |
| miss / refill（MissQueue） | `io_miss_req_*`、`io_refill_req_*`、`io_refill_info_*`、`io_mainpipe_info_*` | miss 请求、refill 请求/信息、S2/S3 进度与 MSHR 释放信息 |
| WBQ / C 通道 | `io_wbq_conflict_check_*`、`io_wbq_block_miss_req`、`io_wb_*`、`io_store_block_*`、`io_evict_done_*` | 写回阻塞/冲突检查与 C 通道写回握手 |
| 阵列读写 | `io_meta_read/resp/write`、`io_extra_meta_resp`、`io_tag_read/resp/write`、`io_data_readline_*`、`io_data_resp_*_raw_data`、`io_data_ecc_*`、`io_data_write_*` | tag/meta/data/ECC/flag 访问；数据 bank 读写与 ECC 状态 |
| flag/错误/错误旗标 | `io_error_flag_write_*`、`io_prefetch_flag_write_*`、`io_access_flag_write_*`、`io_latency_flag_write_*`、`io_error_*` | extra meta 与 RERI 错误输出 |
| prefetch / replacer | `io_prefetch_req_*`、`io_prefetch_stat_*`、`io_replace_access_*`、`io_replace_way_*`、`io_evict_set`、`io_btot_ways_for_set`、`io_replace_req_*`、`io_replace_block`、`io_misstrack_install_*` | 预取请求/统计、replacer 访问/选路与 BtoT 统计 |
| LR/SC 与性能 | `io_lrsc_locked_block_*`、`io_invalid_resv_set`、`io_update_resv_set`、`io_block_lr`、`io_perf_0..5_value`、`io_status_dup_*` | 保留集导出、控制与性能计数/状态观测 |

### 2.3 合法输入域（尚待独立确认）

现有资料没有给出上游 producer 的正式编码合同；以下内容在后续合法激励阶段必须追到真实来源并区分“生产可达”与“端口压力”：

- `coh` 状态编码及各 `cmd`/`source`/`probe_param`/`amo_*` 编码、对齐与互斥条件；
- store/refill 的 `store_mask` 合法形态与 `store_data`/行数据的字节对应关系；
- MissQueue 反压、WBQ 阻塞、refill 完成时序和 replacer 接口约定；
- tag/meta/extra-meta 的 ECC 码字格式、flag 位定义与 `error` 位的来源；
- LR/SC 保留集匹配/清除的跨模块历史与 `invalid_resv_set`/`block_lr`/`update_resv_set` 的协议。

### 2.4 时钟、复位与握手语义（对照 MainPipe.sv 顶层）

- **时钟与复位**：顶层仅有两个全局输入 `clock` 与 `reset`（`MainPipe.sv` 第 47-48 行）；寄存器更新使用 `posedge clock`，复位为异步高有效（`always @(posedge clock or posedge reset)`，`MainPipe.sv` 4068 行及子模块 `skidBufferConnect.sv` 132 行、`DCacheEccCorrect.sv` 168 行）。因此所有请求接受、状态迁移与响应均以 `clock` 上升沿为准；`reset` 可随时断言并异步清零流水有效位。复位期间在途事务的取消边界与各响应通道的复位后行为尚无独立合同，列为 open（MP-RESET，见下节补充要求），不得以“清零即正确”当作通过依据。
- **握手接口**：以 `io_*_valid` + `io_*_ready` 成对出现者按标准 ready/valid 处理：输入请求在 `valid && ready` 的 `posedge clock` 记一次接受（`probe_req`、`store_req`、`atomic_req`、`refill_req`、`prefetch_req`、`replace_req` 等）；输出响应（`probe_resp`、`store_hit_resp`、`store_replay_resp`、`atomic_resp`、`miss_req`、`wb`、`tag_evict`、`data_evict`、`evict_done` 等）只有在 `valid && ready` 同拍才计为已交付一次。仅有 `valid`/`bits` 而无 `ready` 的输出为只观察型脉冲（例如 `io_error`），不虚构反压义务；仅有 `ready` 的输入同理按真实对端消费规则处理。上述握手均为单拍、允许上游保持 `valid` 直至 `ready`；DUT 不得在未握手时丢弃或重复交付响应。每个接口的具体方向与位宽以 `MainPipe.sv` 顶层声明为唯一实际导出事实。
- **阵列/标志写接口**：`meta_write`、`tag_write`、`data_write`、`error_flag_write`、`prefetch_flag_write`、`access_flag_write`、`latency_flag_write` 为无 ready 的脉冲写输出，在对应 S3 拍有效；其 `way_en` 为 4-bit one-hot、`idx` 8-bit、`wmask` 32-bit bank 掩码，与第 2.1 节一致。

### 2.5 观察点精度与三向核对（规格语义 × 源码读写者 × 实际导出端口）

- **三向核对方法**：每个需求的行为语义来自候选功能点文档（inferred），源码读写者位置来自 `MainPipe.scala`/`MainPipe.sv`，实际导出端口来自 `MainPipe.sv` 顶层声明；三者不一致时保留两侧证据并标为 open/inferred，不以端口现状改小应有观察要求。
- **位宽/端口裁剪核对**：
  - `atomic_resp.data` 为 128-bit（16B 窗口），但 `MainPipe` 内部数据为 32 bank × 16-bit=512-bit；窗口与 `word_idx` 的 8 bank 映射需在比较时以独立模型换算，不能直接把 512-bit 行数据当作 `atomic_resp.data`。
  - `store_mask` 为 64-bit（每 bank 2 bit），而 `data_write.wmask` 与 `data_readline.rmask` 为 32-bit（每 bank 1 bit）；64→32 的合并/映射规则尚无独立书面定义（OPEN-05），必须在后续建模前确认或作为 open 保留。
  - `io_error` 无独立 `report_to_beu` 端口；当前 RTL 以 `errorSource`/`severity` 位表达错误路径（`MainPipe.scala` 1333-1358 附近），规格文档中的 `report_to_beu=0/1` 语义与这些字段的映射尚未确认（OPEN-02）。
  - `io_status_dup_0..71_*` 与 `io_data_write_dup_*` 为已有状态/写口的复制导出，不构成新增功能要求，但可作为内部状态观察的辅助证据（不能替代真实消费者端口的比较）。
  - `probe_resp` 仅含 `valid/id/replay` 而无数据/coh 字段；probe 降级结果只能通过 `meta_write`/`wb` 观察。`refill` 完成通过 `mainpipe_info.s3_refill_resp`/`s3_miss_id` 观察，MSHR 内部状态不可直接观察，属上游 MissQueue 责任。
- **未证明义务（保持 open，不可按端口省略）**：
  - 时钟域/复位取消边界、`reset` 断言时已接受但未交付事务的终态（MP-RESET）。
  - 需要消费者语义但当前导出字段不足以观察的项目：`atomic_resp` 的 `ack_miss_queue`/`tl_error` 来源细分、`wb.corrupt` 与 `io_error` 的 paddr/severity/source 映射、`prefetch_stat` 统计口径（OPEN-02/OPEN-05/OPEN-06）。
  - 以上项均需独立合同或消费者确认后才能关闭，当前仅以 inferred/open 记录，不计入已证明范围。

### 2.6 观察点精度清单（三向核对：规格语义 × 源码读写者 × 实际导出端口）

| id | 字段/行为 | 内部语义宽度 | 观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-01 | atomic_resp.data 窗口 | 512-bit 行 / 32×16-bit bank；word_idx 选 8 bank=128-bit | io_atomic_resp_*_data（128-bit） | LSU 需要目标字所在 16B 窗口 | 留下：需独立 word_idx→8 bank 映射模型，不能把整行当窗口 | 取得消费者合同或独立地址/窗口定义并逐字比较 | 本层 MainPipe + 上层 LSU | 未证明前 atomic 响应窗口正确性未建立 |
| OBS-02 | store_mask→wmask/rmask 映射 | store_mask 64-bit（每 bank 2 bit）；wmask/rmask 32-bit（每 bank 1 bit） | io_store_req_store_mask、io_data_write_wmask、io_data_readline_rmask | Sbuffer/SRAM 需要逐 bank 掩码 | 留下：64→32 合并规则无独立书面定义（OPEN-05） | 取得独立 mask 编码合同；以独立 64B 行模型比较 | 本层 MainPipe + Sbuffer/SRAM 合同 | 未证明前 store 合并/读行判据未建立 |
| OBS-03 | 错误上报路径 | MainPipe.scala errorSource/severity 位；无 report_to_beu 端口 | io_error_valid/bits（errorSource/severity/errorPaddr） | RERI/BEU 需区分 BEU 与本地正确性 | 留下：文档 report_to_beu 语义与 RTL 字段映射未确认（OPEN-02） | 取得独立错误上报合同并确认字段映射 | 上层 RERI/BEU | 未证明前 MP-FP-010/016/017 的错误判据保持 open |
| OBS-04 | 复制导出端口 | io_status_dup_0..71_*、io_data_write_dup_* 为状态/写口复制 | 同导出端口 | 外部状态观察/调试 | 关闭为辅助观察：不构成新增独立功能要求，不替代消费者端口比较 | 仅作辅助证据；功能判据仍以真实消费者端口为准 | 本层 MainPipe | 不产生新的通过信用 |
| OBS-05 | probe_resp 字段裁剪 | probe 降级结果含 coh 与可能数据 | io_probe_resp（仅 valid/id/replay，无 data/coh） | ProbeQueue 需确认降级完成 | 留下：降级结果经 meta_write/wb 间接观察，probe_resp 本身不足以证明 coh/data | 取得 probe_resp 消费者合同或明确间接观察盲区 | 本层 MainPipe + ProbeQueue | 未证明前 probe 响应的 coh/data 义务不能仅靠 probe_resp 关闭 |
| OBS-06 | refill 完成与 MSHR 状态 | MSHR 内部状态不可直接观察 | io_mainpipe_info_s3_refill_resp/s3_miss_id、replace_access/replace_way | MissQueue 释放 MSHR | 留下：仅能通过 mainpipe_info 与阵列写观察完成；MSHR 生命周期由上层承接 | 取得 MissQueue 交接合同并核对 s3_refill_resp 门控（含 ECC recovery） | 上层 MissQueue | MSHR 内部状态不在本 DUT 独立证明范围 |
| OBS-07 | prefetch_stat 统计口径 | 预取统计计数语义未在文档展开 | io_prefetch_stat_* | 上层预取性能/决策 | 留下：统计口径无独立定义（OPEN-06） | 取得 prefetch 统计合同 | 上层 prefetch | 未证明前不得以计数命中声称正确 |
| OBS-08 | atomic_resp.ack_miss_queue/tl_error 细分 | 内部 miss/错误来源细分 | io_atomic_resp_ack_miss_queue/tl_error | LSU/MissQueue 重试与错误处理 | 留下：来源细分无独立合同 | 取得消费者合同或独立错误来源定义 | 本层 MainPipe + LSU/MissQueue | 未证明前该字段仅按导出位观察，不推断来源 |

## 3. 责任边界

### 3.1 本层负责

MainPipe 完成 4 级流水（S0 接收请求并发 tag/meta 读；S1 比较 tag/读行数据；S2 产生 miss/replay 与采样 refill_info；S3 写 tag/meta/data/flags 并产生响应）以及本地保留集与错误汇总。具体候选行为族见第 4 节的设计合同块。

### 3.2 上游/下游承接（不在本 DUT 的独立 UT 中证明）

- tag/meta/data 物理阵列与 ECC 编解码（由阵列模块/DuplicatedTagArray、BankedDataArray 及后续环境承接）；
- MissQueue MSHR 生命周期、refill 数据生成与跨模块握手；ProbeQueue 的 probe 请求与 C 通道对端；WBQ 的真实写回握手；Sbuffer 的请求持久化与重试；LSU 响应消费；replacer 策略实现；
- 整核/DCache 顶层的 load、CMO、中断、CSR、Uncache 等旁路。

### 3.3 不在本轮范围的来源条目（按现有文档）

- ECC 伪错误注入寄存器（`pseudo_*`）的注入时序；
- `tl_error` 在 refill 后对 `atomic_resp`/`store_hit_resp` 的注入时序；
- `sms`/`bloom_filter` 预取请求；`replace_block` 专用替换路径；
- 与 WBQ/MissQueue 的真实跨模块握手（由 DCache 顶层用例覆盖）。

注意：源文档简介中另有“LR/SC 保留集、ECC 伪错误注入、`tl_error` 的错误来源细分不纳入本轮”的表述，但同一文档又列出 MP-FP-013（LR/SC 保留集）和 MP-FP-017（tag/data ECC 错误上报），历史报告也执行了 LR/SC 与 ECC 用例；该范围矛盾列为 open-03，确认前不把 LR/SC 写成已完成范围。

## 4. 行为族、要求与检查点（候选）

以下行为族、要求与检查点从已有功能点文档和当前 RTL 端口归纳，全部保持 inferred/open。检查点只定义观察与比较思路，不是已执行用例或通过结论。

检查点的有效相位与完成义务约定：输入接受按 `valid && ready` 的 `posedge clock` 记一次；输出响应按 `valid && ready` 同拍计为已交付一次；无 `ready` 的脉冲写/观察口在对应流水拍（如 S3）采样，不虚构反压。每个检查点除比较字段外，还须结清其已接受事务的响应次数与身份一一对应、核对无额外/重复响应与禁止副作用、在有限观察窗口内确认无挂死。缺少独立判据或依赖未确认合同的检查点（C-FP-010、C-FP-013、C-FP-016、C-FP-017、C-RESET、C-EXTRA-001）保留未决项，不定义通过判据，也不得冒充 checked；后续在 `docs/spec/verification/MainPipe.md` 中安排对应场景或范围处置。

### 4.1 未分类与范围外来源留项

以下来源条目在现有候选文档或 RTL 中明确出现，但尚未定义独立要求，或按候选文档声明不在本轮单 DUT UT 范围；按“未分类来源明确留项”保留，不归入“其他”，也不当作已覆盖或通过：

| 来源条目 | 位置 | 归属与处置 | 依据状态 / 下一动作 |
|---|---|---|---|
| ECC 伪错误注入寄存器（`pseudo_*`） | `MainPipe/design__functional-points-main-pipe.md#L11,L146` | 不在本轮 UT 范围；由上层/系统用例承接 | open；如纳入需设计负责人提供注入时序合同 |
| `tl_error` 在 refill 后对响应通道的注入时序与错误来源细分 | `MainPipe/design__functional-points-main-pipe.md#L11,L147` | 不在本轮 UT 范围；由上层/系统用例承接 | open；如纳入需独立错误注入合同与错误来源编码 |
| `sms`/`bloom_filter` 预取请求、`replace_block` 专用替换路径 | `MainPipe/design__functional-points-main-pipe.md#L148` | 不在本轮 UT 范围；由上层/系统用例承接 | open；如纳入需 prefetch/replacer producer 合同 |
| 与 WBQ/MissQueue 的真实跨模块握手 | `MainPipe/design__functional-points-main-pipe.md#L149` | 由 DCache 顶层用例覆盖；本层仅按端口合同提供合法激励与观察 | open；跨模块证据由 DCache 顶层验证提供 |
| RTL 额外候选路径（ECC recovery、`s3_replay_to_mq`、`s3_error_beu`、`suppress_clean_only_uec` 等） | `MainPipe/MainPipe.scala`（OPEN-06，仅实现事实） | 尚未分类留项（见 G-UNCLASSIFIED / MP-EXTRA-001） | open；需设计负责人确认范围与独立行为合同 |

```yaml
kind: design
dut: MainPipe
behavior_groups:
  - id: G-STORE
    behavior: "store 请求的流水执行：命中写回、掩码形态、miss 请求与反压 replay"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-001..004"
    responsibility: "本层 MainPipe 完成 tag/meta 读、行数据读回与合并、tag/meta/data 写回和 store 响应；Sbuffer 的请求持久化/重试、MissQueue 的 miss 接管和 WBQ 仲裁不属于本层"
    requirements: [MP-FP-001, MP-FP-002, MP-FP-003, MP-FP-004]
  - id: G-ATOMIC
    behavior: "atomic 请求的流水执行：AMO 读-改-写、miss/replay 与 AMOCAS"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-005..006,014"
    responsibility: "本层 MainPipe 完成目标字读取、AMOALU 调用、结果写回和 atomic_resp；LSU 重试与 MissQueue 的原子操作执行由上层承接"
    requirements: [MP-FP-005, MP-FP-006, MP-FP-014]
  - id: G-PROBE
    behavior: "probe 命中权限降级与 probe miss 响应"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-007..008"
    responsibility: "本层 MainPipe 完成 tag/meta 读、coh 降级、C 通道 wb 组装；ProbeQueue 的请求生成与真实 C 通道对端由上层承接"
    requirements: [MP-FP-007, MP-FP-008]
  - id: G-REFILL
    behavior: "refill 安装、refill 错误标记、prefetch 与地址/way 选择"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-009..012"
    responsibility: "本层 MainPipe 在 refill_req/refill_info 到达后写 tag/data/meta/flags 并返回 s3_refill_resp；MissQueue 生成 refill 数据、replacer 策略实现与写回通道不在本层"
    requirements: [MP-FP-009, MP-FP-010, MP-FP-011, MP-FP-012]
  - id: G-LRSC
    behavior: "LR/SC 保留集建立、匹配写回和清除（范围待确认）"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-013"
    responsibility: "本层 MainPipe 维护 LR/SC 保留集状态并输出 block_lr/update_resv_set/lrsc_locked_block；跨模块保留集与 MissQueue 时序由上层承接"
    requirements: [MP-FP-013]
  - id: G-GROWTH
    behavior: "Branch 行 store 的 BtoT 权限增长及 BtoT 占满阻塞"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-015"
    responsibility: "本层 MainPipe 生成 isBtoT/next_evict_way/cancel 与 store_replay_resp；实际 replacer 选路与 refill 由上层承接"
    requirements: [MP-FP-015]
  - id: G-ERROR
    behavior: "extra meta flag 错误与 tag/data ECC 错误上报"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-016..017"
    responsibility: "本层 MainPipe 汇总错误位并产生 io_error 与 wb.corrupt；RERI/BEU 消费和系统级错误上报不在本层"
    requirements: [MP-FP-016, MP-FP-017]
  - id: G-PIPELINE
    behavior: "同 set 连续请求的 set 冲突与 skid buffer 反压"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-018"
    responsibility: "本层 MainPipe 在 S0..S3 set 冲突时拉低 ready 并保持请求顺序；Sbuffer 上游请求生成与外部背压由上层承接"
    requirements: [MP-FP-018]
  - id: G-RESET
    behavior: "全局异步复位对在途流水与响应通道的取消边界"
    source: "MainPipe/MainPipe.sv#L47-L48,L4068 (端口与复位实现，仅作候选来源)"
    responsibility: "本层 MainPipe 响应全局 reset；复位后新事务与复位取消的在途事务终态由独立合同确认"
    requirements: [MP-RESET]
  - id: G-UNCLASSIFIED
    behavior: "RTL 出现但功能点文档未覆盖的额外候选路径（ECC recovery、s3_replay_to_mq、s3_error_beu、suppress_clean_only_uec 等）；尚未分类，不作为本轮行为承诺"
    source: "MainPipe/MainPipe.scala (OPEN-06，仅实现事实，非独立依据)"
    responsibility: "本层 MainPipe 候选路径留项；是否属于本层 UT 范围及独立行为合同待设计负责人确认，确认前不纳入已证明范围"
    requirements: [MP-EXTRA-001]
requirements:
  - id: MP-FP-001
    statement: "store 命中（tag 匹配且命中 way 的 coh 有写权限）时 S3 产生 data_write，按 store_mask 与 SRAM 原行数据逐字节合并，并返回带原 id 的 store_hit_resp；命中不写 tag，meta_write 仅在 coh 变化（例如 Trunk 到 Dirty）时产生。"
    precondition: "store_req 在 S0 被合法接受；tag 比较命中且 coh 满足写权限；无阻断性 ECC 错误；输入掩码符合编码约束。"
    observation: "S3 的 data_write（wmask/data/way_en/idx）、meta_write 与 store_hit_resp；以输入历史和 64B 行模型比较写回内容与未写字节的保持。"
    timing: "4 级流水 S0 到 S1 到 S2 到 S3；store_hit_resp 与 S3 写回对齐；不早于请求被接受拍完成。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-001"
    basis: inferred
    next_action: "请设计负责人确认写权限定义、Trunk 到 Dirty 条件、S3 响应时序与位宽；取得独立合同后升级为 confirmed。"
  - id: MP-FP-002
    statement: "mask 按行内字节编码，每 bank 对应 2 bit；S1 读行判据为 bank_write 与非 bank_full_write；每个被写 bank 都整 bank 覆盖时不发 data_readline，只要存在部分覆盖 bank 就发 data_readline 且 rmask 只覆盖未整 bank 覆盖的 bank；S3 用读回旧数据保留未掩码字节。"
    precondition: "合法 store 请求被接受；命中行；data_readline 可用；bank 数据与掩码符合编码。"
    observation: "S1 data_readline.valid/rmask/way/addr 与 S3 data_write.wmask/data；64B 行模型旧数据。"
    timing: "S1 判定并发起读行；读回数据在 S3 参与合并写回。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-002"
    basis: inferred
    next_action: "确认 bank_full_write 的精确判据、64-bit mask 到 32-bit wmask 的映射以及读行延迟假设。"
  - id: MP-FP-003
    statement: "tag 不匹配或 coh 无权限时，S2 产生 miss_req：addr 为 64B 对齐物理地址、vaddr 透传、store_data/store_mask 透传、source=STORE_SOURCE、cmd=M_XWR、id 透传；整行 mask 全 1 时 full_overwrite=1；miss 被 MissQueue 接收后 S3 仍返回 store_hit_resp 且 miss=1。"
    precondition: "合法 store 请求被接受且 S1 未命中或权限不足；S2 时 MissQueue 可接收。"
    observation: "miss_req valid/ready 及各字段；store_hit_resp 的 id/miss 与是否产生。"
    timing: "S2 产生并提交 miss_req；被接收后 S3 返回一次 store_hit_resp。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-003"
    basis: inferred
    next_action: "确认 STORE_SOURCE/M_XWR 编码、对齐规则与 full_overwrite 条件；确认 miss 响应的完成义务。"
  - id: MP-FP-004
    statement: "MissQueue 未 ready（或 WBQ 阻塞 miss 请求）时，S2 产生 store_replay_resp（replay=1、miss=1、带原 id），请求留在 Sbuffer 等待重试；此时不产生 store_hit_resp。"
    precondition: "合法 store miss 请求到达 S2；io_miss_req_ready=0 或 WBQ 阻塞。"
    observation: "store_replay_resp.valid/id 与 store_hit_resp.valid/id；miss_req.valid/ready。"
    timing: "S2 反压拍产生 replay 响应；释放反压后重试走正常推进。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-004"
    basis: inferred
    next_action: "确认 WBQ 阻塞到 miss_req 的精确路径、replay 与 store_hit_resp 的互斥条件及重试身份保持。"
  - id: MP-FP-005
    statement: "atomic 请求在 S1 读行，S2 把目标 8 字节字的 SRAM 原值送 AMOALU，S3 返回 atomic_resp（data 为包含目标字的 16B 窗口，即 word_idx 对应的 8 个 bank），同时按 bank 掩码 data_write 写回 ALU 结果；整字操作写 4 个 bank，部分字节操作仍覆盖该字所在 bank 并保留未掩码字节；命中时 miss=0、replay=0。"
    precondition: "合法 atomic 请求被接受；命中行且数据可读；AMOALU 输入与 cmd 合法。"
    observation: "atomic_resp.valid/data/source/miss/replay/id 与 data_write.wmask/data/way_en。"
    timing: "S1 读行、S2 送 ALU、S3 响应与写回同拍完成。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-005"
    basis: inferred
    next_action: "确认 16B 窗口的 word_idx 映射、AMOALU 运算语义与 bank 写掩码规则；建立独立 ALU 参考模型。"
  - id: MP-FP-006
    statement: "AMO miss 时 miss_req 携带 amo_data/amo_mask/amo_cmp/word_idx 以及 addr/vaddr，由 MissQueue 发起原子操作；被接收的 AMO miss 当拍不返回 atomic_resp，仅在 miss 完成（refill 数据回到 MainPipe、S3 执行 ALU 并写回）后返回唯一一次响应，此时 miss=0、data 为操作前的 16B 窗口。MissQueue 反压或 WBQ 阻塞时走 replay：atomic_resp.valid=1、miss=1、replay=1、data=0；本 RTL 中 miss 与 replay 同源。"
    precondition: "合法 atomic miss 被接受；refill 流程或反压条件由环境提供。"
    observation: "miss_req 的 amo 字段、atomic_resp 的 valid 首拍/次数/data/miss/replay/miss_id/id。"
    timing: "被接收的 miss 在 refill 完成后的 S3 才响应；replay 在反压拍响应且 data=0。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-006"
    basis: inferred
    next_action: "确认 AMO miss 的完成时序、refill 回送路径、replay 与 miss 同源的适用范围及 ack_miss_queue 语义。"
  - id: MP-FP-007
    statement: "probe 命中时按 probe_param（toT/toB/toN）把 coh 降到 Trunk/Branch/Nothing，并在 S3 产生 C 通道 wb：param 为 TtoT/TtoB/TtoN、addr 为块地址、voluntary=0；脏行降级时 hasData=1 且 data 为整行 512-bit；probe_need_data=1 时即使干净行也带数据；meta_write 仅在 coh 实际变化时产生且 way_en 指向命中 way。"
    precondition: "合法 probe 请求被接受；tag 命中；前态 coh 与 probe_param 为合法组合。"
    observation: "wb.valid/param/voluntary/hasData/corrupt/data/addr、meta_write.valid/idx/way_en/coh_state、probe_resp。"
    timing: "S0 接收、S1 比较、S3 产生 wb 与 meta_write。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-007"
    basis: inferred
    next_action: "确认 coh 编码、probe_param 到 wb.param 的映射、hasData 条件及干净/脏行数据来源。"
  - id: MP-FP-008
    statement: "probe 的 tag 不匹配时，缓存中无行需要降级：不产生 meta_write，wb 以 NtoN 报告返回且 hasData=0。"
    precondition: "合法 probe 请求被接受；所有 way 的 tag 不匹配。"
    observation: "wb.valid/param/hasData、meta_write.valid 与 probe_resp。"
    timing: "S3 产生 miss 型 wb 响应，不产生写副作用。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-008"
    basis: inferred
    next_action: "确认 probe miss 的响应编码与 probe_resp 的完成/重试关系。"
  - id: MP-FP-009
    statement: "MissQueue 的 refill 请求在 S0 接收，S2 采样 refill_info（整行数据、全 1 掩码、grant param），S3 同时写 tag/data/meta：tag_write.tag 为 paddr[47:12]、way_en 来自 replacer 选中的 way、idx 为 set；data_write.wmask 覆盖全部 bank，数据为 MissQueue 提供的整行；meta_write 的新 coh 由 cmd/grant 决定（load refill 安装为 Trunk，store refill 安装为 Dirty）；S3 输出 mainpipe_info.s3_refill_resp=1 供 MissQueue 释放 MSHR，并写 access/prefetch/latency flag。"
    precondition: "合法 refill_req 被接受；与 miss 请求/refill_info 的身份和时序匹配；无阻断性 ECC 恢复。"
    observation: "tag_write、data_write、meta_write、access/prefetch/latency flag write、mainpipe_info.s3_refill_resp/s3_miss_id 与 replace_access/replace_way。"
    timing: "S0 接收、S2 采样 refill_info、S3 同拍写阵列与输出 refill 响应。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-009"
    basis: inferred
    next_action: "确认 load/store refill 的新 coh 规则、flag 字段语义及 ECC 恢复时 s3_refill_resp/s3_replay_to_mq 的门控；与当前 RTL 的 ECC recovery 逻辑核对。"
  - id: MP-FP-010
    statement: "refill_info.error.tl_denied/tl_corrupt 置位时，S3 在写 meta 的同时写 error_flag_write（denied/corrupt 原样传递），并产生一拍 io_error.valid（report_to_beu=0，因为不是 tag/data ECC 错误）；refill 无错误时也写 error flag（错误位为 0），用于清除该 way 的历史错误标记。"
    precondition: "refill 完成并到达 S3；refill_info.error 的 denied/corrupt 置位或不置位。"
    observation: "error_flag_write.valid/idx/way_en/denied/corrupt、meta_write 与 io_error.valid/bits.errorPaddr/severity/errorSource。"
    timing: "S3 写 meta 同拍写 error flag；文档称同拍产生 io_error.valid 一拍。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-010"
    basis: open
    next_action: "现有文档要求 flag/L2 错误触发 io_error.valid（report_to_beu=0），但当前 MainPipe.scala 仅以 tag/data UEC 与 local_evict CE 生成 io.error，并在注释中称 flag/L2 错误已由 L2 上报、仅保留本地正确性位；需设计负责人确认适用合同版本后再定通过判据。"
  - id: MP-FP-011
    statement: "prefetch 命中时只更新 access flag，不写 tag/data；prefetch miss 以 source=PREFETCH_SOURCE、cmd=M_PFR、pf_source=来源编号进入 MissQueue；对应 refill 安装时把来源编号写入 prefetch_flag_write（source 字段）并把 access 字段写入 access flag。"
    precondition: "合法 prefetch 请求被接受；命中已驻留行或进入 miss/refill 流程。"
    observation: "prefetch 命中路径的 access flag write 与 tag/data 写使能；prefetch miss 路径的 miss_req source/cmd/pf_source；refill 后 prefetch_flag_write/access_flag_write。"
    timing: "命中在 S3 只写访问标志；miss 按 S2 提交并在 refill S3 安装 flags。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-011"
    basis: inferred
    next_action: "确认 prefetch 命中/未命中的判定与 access 字段取值、PREFETCH_SOURCE/M_PFR 编码及 prefetch_stat 的统计口径。"
  - id: MP-FP-012
    statement: "tag/meta 读 index 使用 get_dcache_idx(vaddr)（由 vaddr[47:12] 的 hash 与 vaddr[11:6] 拼接得到）；refill 时向 replacer 发出 replace_access（set 为读 index、way 为候选 way），并用 replace_way 作为最终 way_en；store/AMO 命中时 way_en 为命中 way 的 one-hot；覆盖 set 0、低位、高位、255 与 way 0..3。"
    precondition: "合法 store/AMO/refill 请求；vaddr/addr 对应同一块；replacer 接口返回合法 way。"
    observation: "meta_read/tag_read idx、replace_access.set/way、replace_way、命中 way_en、refill tag_write.tag/idx/way_en。"
    timing: "地址分解在 S0/S1 读取；replace_access 在 refill S3 发出并等待 replace_way。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-012"
    basis: inferred
    next_action: "确认 get_dcache_idx 的独立函数定义、hash 规则与 replace_access/replace_way 的握手协议；不得以 RTL 内部实现作为唯一 oracle。"
  - id: MP-FP-013
    statement: "M_XLR 命中时返回该字的 16B 窗口数据、不写数据，并在 S3 后把块地址写入 lrsc_locked_block（valid=1），随后 block_lr=1 阻止 probe；M_XSC 只有在该块地址仍与保留集匹配时才写回（4 bank 字、按 amo_mask 合并未掩码字节），写成功后清除保留集；不匹配或经 invalid_resv_set 清除后，SC 仍返回响应但不写数据。"
    precondition: "合法 LR/SC atomic 请求；前态命中/不命中、保留集有效/失效与清除事件按场景构造。"
    observation: "lrsc_locked_block.valid/bits、block_lr、update_resv_set、atomic_resp 与 SC 的 data_write。"
    timing: "LR 在 S3 响应后建立保留集；SC 在 S3 判定匹配并写回/清除。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-013"
    basis: open
    next_action: "源文档简介称 LR/SC 保留集不纳入本轮，但 MP-FP-013 与历史报告均包含该行为；请设计负责人确认本轮范围、保留集时效/清除条件及与 MissQueue 的交接边界，确认前保持 open。"
  - id: MP-FP-014
    statement: "M_XA_CASB/H/W/D/Q 在 S1 读取目标宽度（1/2/4/8/16 字节）的原值，与 amo_cmp 比较：相等时把 amo_data 写入对应 bank（B/H/W/D 仍按 bank 对齐写该字所在的 4 bank，未覆盖字节保留原值；Q 覆盖 16B 窗口），不相等时不产生 data_write；atomic_resp.data 始终返回比较前的窗口数据。"
    precondition: "合法 AMOCAS 请求；目标行命中且数据可读；amo_mask/word_idx 与宽度一致。"
    observation: "atomic_resp.data 与 data_write.valid/wmask/data/way_en。"
    timing: "S1 读行、S3 比较并写回/响应。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-014"
    basis: inferred
    next_action: "确认各 CAS 宽度的有效字节/掩码定义、比较运算规则与成功/失败时的写使能。"
  - id: MP-FP-015
    statement: "store 命中 Branch 行时权限不足，按 BtoT 增长处理：miss_req.isBtoT=1，并把 mainpipe_info.s2_next_evict_way 指向该 set 中最低的空闲（非 BtoT）way 供 refill 使用；若该 set 已有 3 个及以上 BtoT way，增长被拒绝：miss_req.cancel=1，同时产生 store_replay_resp，由 Sbuffer 重试而不是交给 MSHR。"
    precondition: "store 命中 Branch 行；io_btot_ways_for_set 表示该 set 当前 BtoT way 情况。"
    observation: "miss_req.isBtoT/occupy_way/cancel、mainpipe_info.s2_next_evict_way/s2_evict_BtoT_way、store_replay_resp/store_hit_resp。"
    timing: "S2 判定增长/拒绝；拒绝时同拍或按流水输出 replay 响应且无 MSHR 接管。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-015"
    basis: inferred
    next_action: "确认 BtoT 占满阈值（3 路）、next_evict_way 选择优先级与 cancel/replay 的精确时序。"
  - id: MP-FP-016
    statement: "tag 命中 way 的 extra_meta.error（prefetch/access 标志区的 denied/corrupt）在 S2 汇入 s2_error，S3 产生一拍 io_error.valid；report_to_beu=0（不是 tag/data ECC 错误），probe 仍完成降级/写回。"
    precondition: "tag 命中 way 的 extra_meta_resp 错误位置位；probe/store 等合法请求到达 S2/S3。"
    observation: "io_error.valid/bits、wb 降级与写回是否继续、extra_meta_resp 字段。"
    timing: "S2 采集、S3 产生一拍 io_error；probe 降级/写回仍按 S3 完成。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-016"
    basis: open
    next_action: "现有文档要求该 flag 错误触发 io_error.valid（report_to_beu=0），但当前 RTL 的 io.error 只在 tag/data UEC 与 local_evict CE 路径有效，且注释称 flag/L2 错误由 L2 上报并保留本地正确性位；需确认合同版本与错误上报分工。"
  - id: MP-FP-017
    statement: "tag 读回码字 ECC 错误时不视为命中：probe 按 miss 返回 NtoN、wb.corrupt=1；bank data 的 readline_error_delayed 使写回行带 corrupt=1；两种错误都产生 io_error.valid 且 report_to_beu=1（BEU 路径），paddr 为块地址。"
    precondition: "合法请求命中路径中出现 tag 读回 ECC 错误或 data readline 错误信号；ECC 编码前态已知。"
    observation: "probe wb.param/corrupt/valid、io_error.valid/bits.errorPaddr/severity/errorSource、atomic_resp.error 与 tag/data 写使能。"
    timing: "S1 读回错误在 S2/S3 传播；io_error 在 S3 后按 RTL 规则产生一拍。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-017"
    basis: inferred
    next_action: "确认 tag/data ECC 错误分类、corrupt 写回条件与 io_error 的 severity/errorSource/paddr 映射；注意当前 RTL 以 errorSource/severity 端口而非 report_to_beu 表达路径。"
  - id: MP-FP-018
    statement: "同一 set 的连续 store 在 S0/S1/S2/S3 存在 set 冲突时 store_req_ready 会拉低，第二个请求停留在 skid buffer，待流水空出后按序接受；两次写回的 id、tag/meta 索引都对应各自请求。"
    precondition: "同一 set 的连续两条合法 store 请求；上游保持请求直到接受；无复位介入。"
    observation: "store_req_ready/valid 接受沿、两次 S3 写回 data_write/meta_write 与 store_hit_resp 的 id/idx。"
    timing: "冲突存在期间 ready 拉低、请求在 skid buffer 停留；冲突解除后按序进入并完成。"
    source: "MainPipe/design__functional-points-main-pipe.md#MP-FP-018"
    basis: inferred
    next_action: "确认 set 冲突判据、skid buffer 深度/保持语义与请求顺序义务。"
  - id: MP-RESET
    statement: "全局 reset 为异步高有效并清零流水有效位；复位断言时已接受但未交付事务的取消边界、复位释放后各输入 ready/输出 valid 的首拍行为尚无独立合同确认。"
    precondition: "存在或不存在在途事务时施加至少一个周期的 reset；复位前后有合法请求/响应。"
    observation: "reset 断言与释放沿前后的 store/atomic/probe/refill 请求接受、miss/wb/响应 valid 与写阵列脉冲；复位释放后新身份事务的完成。"
    timing: "异步复位在 clock 任意相位生效；释放后的首个 posedge clock 起流水按空状态推进。"
    source: "MainPipe/MainPipe.sv#L47-L48,L4068 (仅实现事实，非独立依据)"
    basis: open
    next_action: "请设计负责人或接口合同提供 reset 生效沿、复位持续拍数要求、在途事务取消终态与复位后首拍义务；确认前不得把复位清零当作正确性通过依据。"
  - id: MP-EXTRA-001
    statement: "RTL 中出现但功能点文档未覆盖的额外候选路径（ECC recovery、s3_replay_to_mq、s3_error_beu、suppress_clean_only_uec 等）尚未建立独立行为要求与归属，作为未分类留项保留；在确认前不得视为已覆盖或通过。"
    precondition: "尚未定义；需设计负责人确认这些路径是否属于本层 UT 范围。"
    observation: "尚未定义；候选路径从 MainPipe.scala 静态可见，但不能以 RTL 实现作为正确性 oracle。"
    timing: "尚未定义。"
    source: "MainPipe/MainPipe.scala (OPEN-06，仅实现事实，非独立依据)"
    basis: open
    next_action: "请设计负责人确认这些路径是否纳入本层 UT 及对应独立行为合同；确认前保持未分类留项，不计入已证明范围。"
checkpoints:
  - id: C-FP-001
    requirement: MP-FP-001
    stimulus: "合法复位后构造已驻留行的命中 store 请求（不同 id、可区分数据字节），覆盖同 coh 与 Trunk 到 Dirty 前态。"
    observation: "在 S3 写回与响应时刻采样 data_write、meta_write、store_hit_resp 的 idx/way_en/wmask/data/id。"
    comparison: "用 64B 独立行模型保持旧数据，按 store_mask 合并后逐字节比较；核对未写 bank 保持、tag 未写、响应 id 一一对应。"
  - id: C-FP-002
    requirement: MP-FP-002
    stimulus: "覆盖整 8B 字（含不同对齐）、整行 64B、低 8 字节、单字节/部分 bank 等 mask 形态，并配对上电后的已知旧行数据。"
    observation: "S1 data_readline.valid/rmask/way/addr 与 S3 data_write.wmask/data。"
    comparison: "由输入 mask 独立计算是否读行及 rmask 集合；合并结果与行模型逐字节比较并核对未掩码字节保持。"
  - id: C-FP-003
    requirement: MP-FP-003
    stimulus: "对空 set 或 coh 无权限的 way 提交合法 store miss，包含部分 mask 与整行全 1 mask。"
    observation: "S2/S3 的 miss_req 字段与 store_hit_resp 的 valid/id/miss。"
    comparison: "由输入请求独立推导 addr/vaddr/store_data/store_mask/source/cmd/id/full_overwrite 逐字段比较；被接收后仅产生一次带 miss=1 的 store_hit_resp。"
  - id: C-FP-004
    requirement: MP-FP-004
    stimulus: "在 io_miss_req_ready=0 或 io_wbq_block_miss_req=1 时提交合法 store miss，随后释放反压。"
    observation: "store_replay_resp、store_hit_resp 与 miss_req.valid/ready 的逐拍关系。"
    comparison: "反压期间只有 replay 响应且无 MSHR 接管/无 store_hit_resp；释放后同 id 重试可正常完成且无重复响应。"
  - id: C-FP-005
    requirement: MP-FP-005
    stimulus: "在已知旧行数据的命中行上提交 AMO SWAP/ADD 等写型命令，覆盖被掩码与未掩码字节及不同 word_idx。"
    observation: "S3 atomic_resp.valid/data/source/id/miss/replay 与 data_write.wmask/data。"
    comparison: "用独立 ALU 与行模型由旧 8B 字和请求计算期望；逐字节比较写回，核对 data 为操作前 16B 窗口、未掩码字节保持、miss=0/replay=0。"
  - id: C-FP-006
    requirement: MP-FP-006
    stimulus: "提交被 MissQueue 接受的 AMO miss 并在之后送 refill_info 完成；另构造 miss_req_ready=0/WBQ 阻塞触发 replay。"
    observation: "miss_req 字段与 atomic_resp 的 valid 首拍/次数/data/miss/miss_id/replay/id。"
    comparison: "独立模型核对 miss_req 透传字段；被接收 miss 当拍无 atomic_resp，refill 完成 S3 后仅出现一次 miss=0 且 data 为操作前窗口；replay 路径为 valid=1/miss=1/replay=1/data=0。"
  - id: C-FP-007
    requirement: MP-FP-007
    stimulus: "对已驻留的不同 coh（Dirty/Trunk/Branch）行提交 probe_param 为 toT/toB/toN、probe_need_data=0/1 的合法 probe 请求。"
    observation: "S3 wb.valid/param/voluntary/hasData/data/addr、meta_write 与 probe_resp。"
    comparison: "由前态 coh 与 probe_param 独立推导新 coh 与 wb 参数/数据；核对 wb.addr 为块地址、voluntary=0；脏行进 Trunk/Branch 应带整行数据，need_data 时干净行也带数据；meta_write 仅在 coh 变化时出现且 way_en 命中。"
  - id: C-FP-008
    requirement: MP-FP-008
    stimulus: "对不驻留 tag 提交合法 probe 请求。"
    observation: "wb.valid/param/hasData、meta_write.valid 与 probe_resp。"
    comparison: "应返回 NtoN 且 hasData=0、不产生 meta_write，且无其他写副作用。"
  - id: C-FP-009
    requirement: MP-FP-009
    stimulus: "在 S0 接受合法 refill_req，并在 S2 提供包含可区分整行数据、grant param 与 source 的 refill_info。"
    observation: "S3 tag_write、data_write、meta_write、access/prefetch/latency flag write、mainpipe_info.s3_refill_resp/s3_miss_id 与 replace_access/replace_way。"
    comparison: "独立模型推导写入 set/way/tag/整行数据/新 coh 与 flag 值；逐项比较并在真实 S3 后结清 refill 响应。"
  - id: C-FP-010
    requirement: MP-FP-010
    stimulus: "提交 refill 并分别置位 refill_info.error.tl_denied/tl_corrupt 与均不置位的对照。"
    observation: "error_flag_write、meta_write 与 io_error.valid/bits.errorPaddr/severity/errorSource。"
    comparison: "核对 error_flag_write 原样传递 denied/corrupt 且无错误时写 0 清除历史；io_error 的期望与当前 RTL 存在冲突，待合同确认后再定义通过判据。"
  - id: C-FP-011
    requirement: MP-FP-011
    stimulus: "提交 prefetch 命中（已驻留行）与 prefetch miss 请求，并在 miss 后完成对应 refill。"
    observation: "命中路径 access flag write 与 tag/data 写使能；miss 路径 miss_req 的 source/cmd/pf_source 与 refill 后 flag 写。"
    comparison: "命中只更新 access flag；miss 的 source=PREFETCH_SOURCE、cmd=M_PFR、pf_source 透传；refill 写入来源编号与 access 字段，与独立模型比较。"
  - id: C-FP-012
    requirement: MP-FP-012
    stimulus: "选取 set 0/低位/高位/255、多个 vaddr 以及 way 0..3，提交 store/AMO/refill 请求并驱动 replace_way。"
    observation: "tag/meta 读 index、replace_access、replace_way、命中 way_en 与 refill tag/way_en/idx。"
    comparison: "用独立地址分解函数核对 index 与 set/way 选择；读 index 一致、refill way_en 来自 replace_way、store/AMO 命中 way_en 为命中 way one-hot。"
  - id: C-FP-013
    requirement: MP-FP-013
    stimulus: "构造 LR 命中、SC 同块匹配/不匹配、经 invalid_resv_set 清除后 SC 等合法序列。"
    observation: "lrsc_locked_block.valid/bits、block_lr、update_resv_set、atomic_resp 与 SC 的 data_write。"
    comparison: "独立模型维护保留集：LR 后 valid=1 且 block_lr=1；SC 仅在块地址匹配时写回并清除，否则响应但不写数据；范围确认前不作为已完成检查。"
  - id: C-FP-014
    requirement: MP-FP-014
    stimulus: "对 M_XA_CASB/H/W/D/Q 分别构造比较相等与不相等、不同 amo_mask 与 word_idx 的合法请求。"
    observation: "atomic_resp.data 与 data_write.valid/wmask/data。"
    comparison: "独立模型按目标宽度比较 amo_cmp 与旧值：相等写 amo_data 并保留未覆盖字节，不相等不得产生 data_write；data 始终为比较前窗口。"
  - id: C-FP-015
    requirement: MP-FP-015
    stimulus: "对已驻留 Branch 行发出 store，分别令该 set BtoT way 数少于 3 与达到 3，并驱动 btot_ways_for_set。"
    observation: "miss_req.isBtoT/occupy_way/cancel、mainpipe_info.s2_next_evict_way/s2_evict_BtoT_way、store_replay_resp/store_hit_resp。"
    comparison: "独立模型检查增长请求与空闲 way 选择；BtoT 占满时应 cancel=1、产生 replay、无 store_hit_resp/MSHR 接管。"
  - id: C-FP-016
    requirement: MP-FP-016
    stimulus: "在 tag 命中 way 的 extra_meta_resp 中置位 error（denied/corrupt）并施加 probe/store 场景。"
    observation: "io_error.valid/bits 与 probe wb/meta_write 是否仍完成。"
    comparison: "文档期望 io_error.valid 一拍、report_to_beu=0 且 probe 完成；当前 RTL 的错误上报路径与该描述存在冲突，需独立确认后再定义通过判据。"
  - id: C-FP-017
    requirement: MP-FP-017
    stimulus: "构造 tag 读回码字 ECC 错误与 data readline 错误延迟信号，并触发 probe/写回观察。"
    observation: "probe wb.param/corrupt/valid、io_error.valid/bits.errorPaddr/severity/errorSource 与 atomic_resp.error。"
    comparison: "文档要求 tag UEC 不视为命中且 probe NtoN/corrupt=1、data readline 错误使 wb.corrupt=1，并核对 io_error 的 paddr/severity/source；错误分类需与独立 ECC 编码合同一致。"
  - id: C-RESET
    requirement: MP-RESET
    stimulus: "在空流水与存在在途请求（至少覆盖 store/atomic/probe/refill 之一）两种前态下断言 reset 若干拍后释放，再发起新身份事务。"
    observation: "复位断言/释放沿前后的请求 ready/valid、响应 valid 与阵列写脉冲；释放后的新事务响应。"
    comparison: "待独立合同确认取消终态与首拍规则后定义；当前仅核对无挂死与无伪交付，不作为已完成检查。"
  - id: C-FP-018
    requirement: MP-FP-018
    stimulus: "对同一 set 连续提交两笔合法 store，使 S0..S3 出现 set 冲突并保持若干拍后释放。"
    observation: "store_req_ready/valid 接受沿、两次写回 data_write/meta_write 与 store_hit_resp 的 id/idx。"
    comparison: "检查第二笔在冲突未解除前不被接受、解除后按序接受；两次写回的 id 与 tag/meta 索引对应各自请求，无丢失或交换。"
  - id: C-EXTRA-001
    requirement: MP-EXTRA-001
    stimulus: "不驱动未定义路径；仅在静态审阅中登记 MainPipe.scala 的候选路径（ECC recovery、s3_replay_to_mq、s3_error_beu、suppress_clean_only_uec 等）。"
    observation: "静态源码位置及与现有已声明端口/检查点的覆盖关系。"
    comparison: "核对候选路径未被现有检查点覆盖并保持未分类留项；取得独立行为合同前不作为通过或失败判据。"
```

## 5. 主要风险与未决项

| 编号 | 风险/缺口 | 证据与影响 | 处理/下一动作 |
|---|---|---|---|
| OPEN-01 | 基线/版本与构建配方未确认 | 输入无 git 版本；历史文档绑定 893e1580 / DefaultConfig，`design__README.md` 提到根默认曾为 public-a0c2a26cb；`ut_native_build_recipe=null`、`ut_dut_package=null` | 请用户/设计负责人确认 commit、配置与可接受构建输入；后续构建阶段按实际 RTL/filelist 构建并记录指纹 |
| OPEN-02 | 文档与当前 RTL 存在行为差异 | MP-FP-010/MP-FP-016 描述 refill/flag 错误产生 io_error.valid，但 `MainPipe.scala` 1333-1358 仅由 tag/data UEC 与 local_evict CE 产生 io.error，并把 flag/L2 错误作为本地正确性位；MP-FP-009 的 s3_refill_resp 也被 ECC recovery 门控 | 保留两侧证据，不按 RTL 改平；请设计负责人确认适用合同版本；后续阶段逐条对照并记录冲突 |
| OPEN-03 | LR/SC 范围自相矛盾 | 同一功能点文档简介称 LR/SC 保留集不纳入本轮，但 MP-FP-013 与历史报告包含；当前 RTL 保留 lrsc/block_lr 逻辑 | 请设计负责人确认纳入范围与保留集边界；确认前保持 open |
| OPEN-04 | 交付目标未明确允许报告替代硬件通过 | 用户要求完成 UT 验证功能正确性与覆盖；未明确允许有限范围报告交付 | 默认按严格目标推进：真实执行与比较，未完成范围如实披露且不写 PASS；如允许报告交付需用户明确确认 |
| OPEN-05 | 独立 oracle/合法输入合同缺失 | 目前只有候选功能点文档和 RTL；`get_dcache_idx`、coh 编码、probe_param/cmd/source 编码、ECC 码字与 flag 位定义、probe/replacer 协议缺少独立生产者合同 | 后续规格/环境阶段追到 producer 编码与历史，使用独立 64B 行模型/地址函数/ALU 模型并做区分性自检；不得用 DUT 输出反推 expected |
| OPEN-06 | 文档与 RTL 的额外路径未展开 | `MainPipe.scala` 出现 ECC recovery、`s3_replay_to_mq`、`s3_error_beu`、`suppress_clean_only_uec` 等路径，功能点文档未覆盖；`io_status_dup_*`/`io_data_write_dup_*` 等复制端口无独立要求 | 后续动态/静态分析建立候选并区分 scope；不把未展开路径当作 PASS |
| OPEN-07 | 宽端口面与设施风险 | MainPipe.sv 约 591KB、1157 个顶层端口，含大量扁平 bank/ECC/status 端口，容易发生端口绑定/信号裁剪错误 | 环境阶段按 bundle/driver/monitor/checker 分层并做自检；观察点精度分析核对位宽与真实消费者 |

## 6. 覆盖目标

覆盖目标以本工程当前真实运行的原生证据为准，不引用历史数字作为本轮结论：

- 功能覆盖：按实际实现的功能覆盖组统计真实观察且已比较的事务（参考历史命名候选：store、atomic、probe、refill、prefetch、lrsc、amo_cas、refill_evict、flag_error、ecc、address）；目标是所有已声明组中每个必需 bin 由真实执行命中，未命中 bin 需给出独立依据或保留为 gap；不得通过删 bin、降低 goal、缩小交叉或扩大排除取得绿色结果。
- 行覆盖：DUT-only 源文件（顶层 `MainPipe.sv` 及参与构建的 `Arbiter5_MainPipeReq.sv`、`skidBufferConnect.sv` 等）目标 100% 或逐零点有独立处置；Picker harness 不计入 DUT-only。历史报告 2095/2095 只作参考，本轮必须由 CoverageInfo 读取当前构建结果。
- 分支覆盖：Verilator 原生 branch points；逐零点审阅（历史候选残余类别：pseudo-error 注入、复位块/三元默认臂等结构影子点、端口声明影子点；具体是否适用以实际构建为准），不把未审阅的零点算作已通过。
- Toggle 覆盖：报告并按需分析，不作为通过标准（数据位不要求穷举翻转）；若缺口涉及要求的行为需回到功能覆盖处理。
- 覆盖范围变化（阈值、排除、交叉或目标）如影响验收范围必须说明依据并请用户确认。

## 7. 退出约定与交付

- 阶段门禁：每阶段先由本工作流 Check 通过，记录阶段日志，再完成阶段；最终交付由真实 native 构建、完整选择运行和覆盖审阅证据共同支持。
- 退出前必须核对：真实 native 包与 RTL/构建输入一致；所有 active 场景在真实 DUT 上执行并完成比较与完成义务；功能覆盖与原生覆盖按第 6 节审阅；失败、未确认要求、缺观察点、覆盖缺口和范围排除分别如实记录，不用 PASS 数或退出码替代。
- 交付目标：任务要求“Perform unit test (UT) verification ... validate functional correctness and coverage per the toffee-ut:ut workflow”，未明确授权以有限范围报告替代硬件通过。默认目标是真实功能与覆盖验证；若最终存在 FAIL、INCOMPLETE、未确认要求或必需缺口，报告必须明确未达成，不能宣称整个 DUT 通过。
- 如用户后续确认允许以披露未完成范围的报告交付，需在报告写明范围、残余责任、关闭条件与影响；该许可当前未明确（OPEN-04），按严格标准继续。
- 原始波形、失败证据、已签发回执和交付报告不可覆盖或删除；结论绑定 run、精确 nodeid、构建/源码指纹和同轮覆盖原件。

## 8. 规格复核记录（3.4.2）

- **核对范围**：对照候选来源 `MainPipe/design__functional-points-main-pipe.md`（全文 1-149 行）与 `MainPipe/MainPipe.sv` 顶层端口/复位事实，逐条核对 MP-FP-001..018、范围声明（第 11 行）、未纳入本轮范围条目（第 144-149 行）与本文 `behavior_groups`、`requirements`、`checkpoints` 的行为、合法前提、可观察结果、时序和来源是否表达同一件事；确认原文含多个独立承诺的段落（如 MP-FP-001 的写回/不写 tag/meta 条件、MP-FP-002 的读行判据与 rmask、MP-FP-006 的 miss/replay 两条路径、MP-FP-007 的降级/wb 参数/数据条件、MP-FP-012 的地址分解与 way 选择、MP-FP-017 的 tag/data 两类错误）均在对应要求或检查点中逐条落入，且都有检查办法或显式未决处置。
- **实际修正**：C-FP-002 补充“不同对齐/低 8 字节”mask 形态；C-FP-007 比较补充 wb.addr 块地址与 voluntary=0；C-FP-009 观察补充 mainpipe_info.s3_miss_id；此前已补 G-UNCLASSIFIED/MP-EXTRA-001/C-EXTRA-001 与 2.6 观察点精度清单、4.1 未分类/范围外来源留项、检查点有效相位与完成义务约定。
- **未确认项**：`document_mode=derive`、`documents={}`，候选功能点文档与 RTL 均非已确认独立依据，全部要求保持 inferred/open；未生成逐行映射（不补造映射）。OPEN-01（基线/构建配方）、OPEN-02（MP-FP-009/010/016 的 ECC/错误上报与 RTL 差异）、OPEN-03（LR/SC 范围矛盾）、OPEN-05（独立 oracle/合法输入合同）、OPEN-06（RTL 额外路径未分类）仍待负责人确认，关闭前不得写入 confirmed 或 PASS。
- **未执行声明**：本阶段仅做规格核对与修正，不运行 DUT、不编写激励代码、不声称任何场景已验证；后续阶段按验证规格的场景与范围处置展开。
