# TLBFA_1 设计规格

基线 `public-9b0eeb0a5`，DefaultConfig，单核。真实顶层 `TLBFA_1`。RTL 文件 `TLBFA_1.sv`，SHA-256 为 `a1863f51c5143add0953f328344ab695fdaafcbe6b639e82c344ab6121c6dfcb`。

| 参考规格 | 输入文件 SHA-256 |
|---|---|
| `TLBFA_design_document_zh.md` | `ebe04330ce7dce6bdd841003bb1911828d2dc75c3ef44b234f583dbb5c26fc5d` |
| `TLB_1_design_document_zh.md` | `a7c42f1ae46a791ce82b09ab1bedb38970fed37f588e44165a322713690ea7b9` |

## 合同与判定范围

服务 `TLB_1` 的加载侧，4 个独立读口、共享单写口，48 路全相联、每项 8 个子页。由环境给出 `io_w_bits_wayIdx`，正常写只用 0–47。使用触摸输出检查 way，命中结果以读通路为准。

高有效异步复位。上升沿采入读请求和当拍上下文，下一拍只有上拍对应路 valid 时才消费 hit。没有独立的响应 valid 或响应 backpressure。测试从空表开始，未指定时不同时驱动 fence 和写入。

本文件依据同族和父级规格推导，接口以本顶层的生成 RTL 为准。父级控制时延只在父级施加。实现细节用于回归比对，缺乏独立依据时列为待设计确认。失败须保留向量、实际沿和差异，不据此直接认定架构缺陷。

## 验证策略与 Testplan

每条用例以顶层名与 CK 编号联合标识。定向向量没有指定的输入置零，翻译及保护权限由每条用例显式给定。先运行正例，再只改变一个决定性字段作负对照。所有有效响应逐路比对，无效数据不计入覆盖。

| 检查点 | 激励与前置条件 | 独立预期及采样 | 覆盖要求 |
|---|---|---|---|
| CK-COLD | 复位释放后全路并发查询不同 VPN。 | 下一拍每个参与路均 miss，空泡期间即使保留旧 hit 也不消费。 | 逐路和 4 路并发 |
| CK-SECTOR | 模式 0，ASID=3。写 4 KiB 叶项，tag=0x2468，valididx 仅位 2，条目 ppn 端口填 0x34560 >> 3，ppn_low[2]=5，V/R/A=1。 | 写后隔一拍同时查询 VPN 0x12342 和 0x12343。仅前者命中，PPN=0x34565。轮转所有读路。 | 8 个子页、同页并发与异页并发 |
| CK-ID | 非全局命中后单改 ASID，再恢复。对虚拟模式单改 VMID。 | 标识不符导致失配。全局项豁免 ASID，非零模式仍核 VMID。 | 全局/非全局 × ASID/VMID |
| CK-PAGE | 独立复位后写 level 1、2、3 对齐大页，切换 VPN 边界内外，子项位全有效。 | 命中 PPN 低 9、18、27 位分别来自读 VPN。边界外不能命中该项。N=1 零级按低 4 位替换。 | 四级、N、末页和相邻页 |
| CK-CLEAR | 已命中后施加普通全局 sfence，rs1=rs2=1，hv=hg=0。读与栅栏错开，再测同拍。 | 沿后新读失配，旧读单独按采样历史判断。复位后重写可命中。 | 已命中、冲刷、恢复 |
| CK-COLLISION | 同拍读写同一目标路，再单独发起新读。 | 旧目标从当拍比较排除，新值不做同沿旁路。下次读才可消费新值。 | 同路、异路、跨路无串扰 |
| CK-WAY | way 0 和 47 分别写入，相隔一拍后读。对重复标签构造双命中。 | 单命中触摸对应编号。冲突不得任选一路返回有效翻译，等待反馈清除后重查。 | 首末 way、双命中和恢复 |

## 退出条件

每条 CK 的正例和负对照各出现至少一次，记录完整输入、预期、采样沿、实测和首个不符。按路、模式与边界分别留覆盖计数。时序模块在取消后加新事务，证明恢复。组合模块同一输入重访时逐位相等。仍缺独立依据、未观察的覆盖箱、未执行和失败均分列。这里只定义用例，不授予通过结论。

## 当前 RTL 端口核对表

| 引脚 | 方向 | 位宽 |
|---|---|---:|
| `clock` | input | 1 |
| `reset` | input | 1 |
| `io_sfence_valid` | input | 1 |
| `io_sfence_bits_rs1` | input | 1 |
| `io_sfence_bits_rs2` | input | 1 |
| `io_sfence_bits_addr` | input | 50 |
| `io_sfence_bits_id` | input | 16 |
| `io_sfence_bits_hv` | input | 1 |
| `io_sfence_bits_hg` | input | 1 |
| `io_csr_satp_asid` | input | 16 |
| `io_csr_vsatp_asid` | input | 16 |
| `io_csr_hgatp_vmid` | input | 16 |
| `io_csr_mbmc_BME` | input | 1 |
| `io_csr_mbmc_CMODE` | input | 1 |
| `io_csr_priv_fenceVirt` | input | 1 |
| `io_csr_pfRefresh_enable` | input | 1 |
| `io_multiHit` | output | 1 |
| `io_r_req_0_valid` | input | 1 |
| `io_r_req_0_bits_vpn` | input | 38 |
| `io_r_req_0_bits_s2xlate` | input | 2 |
| `io_r_req_0_bits_fromHwPrefetch` | input | 1 |
| `io_r_req_1_valid` | input | 1 |
| `io_r_req_1_bits_vpn` | input | 38 |
| `io_r_req_1_bits_s2xlate` | input | 2 |
| `io_r_req_1_bits_fromHwPrefetch` | input | 1 |
| `io_r_req_2_valid` | input | 1 |
| `io_r_req_2_bits_vpn` | input | 38 |
| `io_r_req_2_bits_s2xlate` | input | 2 |
| `io_r_req_2_bits_fromHwPrefetch` | input | 1 |
| `io_r_req_3_valid` | input | 1 |
| `io_r_req_3_bits_vpn` | input | 38 |
| `io_r_req_3_bits_s2xlate` | input | 2 |
| `io_r_req_3_bits_fromHwPrefetch` | input | 1 |
| `io_r_resp_0_bits_hit` | output | 1 |
| `io_r_resp_0_bits_ppn_0` | output | 36 |
| `io_r_resp_0_bits_ppn_1` | output | 36 |
| `io_r_resp_0_bits_pbmt_0` | output | 2 |
| `io_r_resp_0_bits_pbmt_1` | output | 2 |
| `io_r_resp_0_bits_g_pbmt_0` | output | 2 |
| `io_r_resp_0_bits_g_pbmt_1` | output | 2 |
| `io_r_resp_0_bits_perm_0_pf` | output | 1 |
| `io_r_resp_0_bits_perm_0_af` | output | 1 |
| `io_r_resp_0_bits_perm_0_v` | output | 1 |
| `io_r_resp_0_bits_perm_0_d` | output | 1 |
| `io_r_resp_0_bits_perm_0_a` | output | 1 |
| `io_r_resp_0_bits_perm_0_u` | output | 1 |
| `io_r_resp_0_bits_perm_0_x` | output | 1 |
| `io_r_resp_0_bits_perm_0_w` | output | 1 |
| `io_r_resp_0_bits_perm_0_r` | output | 1 |
| `io_r_resp_0_bits_perm_1_pf` | output | 1 |
| `io_r_resp_0_bits_perm_1_af` | output | 1 |
| `io_r_resp_0_bits_perm_1_v` | output | 1 |
| `io_r_resp_0_bits_perm_1_d` | output | 1 |
| `io_r_resp_0_bits_perm_1_a` | output | 1 |
| `io_r_resp_0_bits_perm_1_u` | output | 1 |
| `io_r_resp_0_bits_perm_1_x` | output | 1 |
| `io_r_resp_0_bits_perm_1_w` | output | 1 |
| `io_r_resp_0_bits_perm_1_r` | output | 1 |
| `io_r_resp_0_bits_g_perm_0_pf` | output | 1 |
| `io_r_resp_0_bits_g_perm_0_af` | output | 1 |
| `io_r_resp_0_bits_g_perm_0_d` | output | 1 |
| `io_r_resp_0_bits_g_perm_0_a` | output | 1 |
| `io_r_resp_0_bits_g_perm_0_x` | output | 1 |
| `io_r_resp_0_bits_g_perm_0_w` | output | 1 |
| `io_r_resp_0_bits_g_perm_0_r` | output | 1 |
| `io_r_resp_0_bits_g_perm_1_pf` | output | 1 |
| `io_r_resp_0_bits_g_perm_1_af` | output | 1 |
| `io_r_resp_0_bits_g_perm_1_d` | output | 1 |
| `io_r_resp_0_bits_g_perm_1_a` | output | 1 |
| `io_r_resp_0_bits_g_perm_1_x` | output | 1 |
| `io_r_resp_0_bits_g_perm_1_w` | output | 1 |
| `io_r_resp_0_bits_g_perm_1_r` | output | 1 |
| `io_r_resp_0_bits_s2xlate_0` | output | 2 |
| `io_r_resp_1_bits_hit` | output | 1 |
| `io_r_resp_1_bits_ppn_0` | output | 36 |
| `io_r_resp_1_bits_ppn_1` | output | 36 |
| `io_r_resp_1_bits_pbmt_0` | output | 2 |
| `io_r_resp_1_bits_pbmt_1` | output | 2 |
| `io_r_resp_1_bits_g_pbmt_0` | output | 2 |
| `io_r_resp_1_bits_g_pbmt_1` | output | 2 |
| `io_r_resp_1_bits_perm_0_pf` | output | 1 |
| `io_r_resp_1_bits_perm_0_af` | output | 1 |
| `io_r_resp_1_bits_perm_0_v` | output | 1 |
| `io_r_resp_1_bits_perm_0_d` | output | 1 |
| `io_r_resp_1_bits_perm_0_a` | output | 1 |
| `io_r_resp_1_bits_perm_0_u` | output | 1 |
| `io_r_resp_1_bits_perm_0_x` | output | 1 |
| `io_r_resp_1_bits_perm_0_w` | output | 1 |
| `io_r_resp_1_bits_perm_0_r` | output | 1 |
| `io_r_resp_1_bits_perm_1_pf` | output | 1 |
| `io_r_resp_1_bits_perm_1_af` | output | 1 |
| `io_r_resp_1_bits_perm_1_v` | output | 1 |
| `io_r_resp_1_bits_perm_1_d` | output | 1 |
| `io_r_resp_1_bits_perm_1_a` | output | 1 |
| `io_r_resp_1_bits_perm_1_u` | output | 1 |
| `io_r_resp_1_bits_perm_1_x` | output | 1 |
| `io_r_resp_1_bits_perm_1_w` | output | 1 |
| `io_r_resp_1_bits_perm_1_r` | output | 1 |
| `io_r_resp_1_bits_g_perm_0_pf` | output | 1 |
| `io_r_resp_1_bits_g_perm_0_af` | output | 1 |
| `io_r_resp_1_bits_g_perm_0_d` | output | 1 |
| `io_r_resp_1_bits_g_perm_0_a` | output | 1 |
| `io_r_resp_1_bits_g_perm_0_x` | output | 1 |
| `io_r_resp_1_bits_g_perm_0_w` | output | 1 |
| `io_r_resp_1_bits_g_perm_0_r` | output | 1 |
| `io_r_resp_1_bits_g_perm_1_pf` | output | 1 |
| `io_r_resp_1_bits_g_perm_1_af` | output | 1 |
| `io_r_resp_1_bits_g_perm_1_d` | output | 1 |
| `io_r_resp_1_bits_g_perm_1_a` | output | 1 |
| `io_r_resp_1_bits_g_perm_1_x` | output | 1 |
| `io_r_resp_1_bits_g_perm_1_w` | output | 1 |
| `io_r_resp_1_bits_g_perm_1_r` | output | 1 |
| `io_r_resp_1_bits_s2xlate_0` | output | 2 |
| `io_r_resp_2_bits_hit` | output | 1 |
| `io_r_resp_2_bits_ppn_0` | output | 36 |
| `io_r_resp_2_bits_ppn_1` | output | 36 |
| `io_r_resp_2_bits_pbmt_0` | output | 2 |
| `io_r_resp_2_bits_pbmt_1` | output | 2 |
| `io_r_resp_2_bits_g_pbmt_0` | output | 2 |
| `io_r_resp_2_bits_g_pbmt_1` | output | 2 |
| `io_r_resp_2_bits_perm_0_pf` | output | 1 |
| `io_r_resp_2_bits_perm_0_af` | output | 1 |
| `io_r_resp_2_bits_perm_0_v` | output | 1 |
| `io_r_resp_2_bits_perm_0_d` | output | 1 |
| `io_r_resp_2_bits_perm_0_a` | output | 1 |
| `io_r_resp_2_bits_perm_0_u` | output | 1 |
| `io_r_resp_2_bits_perm_0_x` | output | 1 |
| `io_r_resp_2_bits_perm_0_w` | output | 1 |
| `io_r_resp_2_bits_perm_0_r` | output | 1 |
| `io_r_resp_2_bits_perm_1_pf` | output | 1 |
| `io_r_resp_2_bits_perm_1_af` | output | 1 |
| `io_r_resp_2_bits_perm_1_v` | output | 1 |
| `io_r_resp_2_bits_perm_1_d` | output | 1 |
| `io_r_resp_2_bits_perm_1_a` | output | 1 |
| `io_r_resp_2_bits_perm_1_u` | output | 1 |
| `io_r_resp_2_bits_perm_1_x` | output | 1 |
| `io_r_resp_2_bits_perm_1_w` | output | 1 |
| `io_r_resp_2_bits_perm_1_r` | output | 1 |
| `io_r_resp_2_bits_g_perm_0_pf` | output | 1 |
| `io_r_resp_2_bits_g_perm_0_af` | output | 1 |
| `io_r_resp_2_bits_g_perm_0_d` | output | 1 |
| `io_r_resp_2_bits_g_perm_0_a` | output | 1 |
| `io_r_resp_2_bits_g_perm_0_x` | output | 1 |
| `io_r_resp_2_bits_g_perm_0_w` | output | 1 |
| `io_r_resp_2_bits_g_perm_0_r` | output | 1 |
| `io_r_resp_2_bits_g_perm_1_pf` | output | 1 |
| `io_r_resp_2_bits_g_perm_1_af` | output | 1 |
| `io_r_resp_2_bits_g_perm_1_d` | output | 1 |
| `io_r_resp_2_bits_g_perm_1_a` | output | 1 |
| `io_r_resp_2_bits_g_perm_1_x` | output | 1 |
| `io_r_resp_2_bits_g_perm_1_w` | output | 1 |
| `io_r_resp_2_bits_g_perm_1_r` | output | 1 |
| `io_r_resp_2_bits_s2xlate_0` | output | 2 |
| `io_r_resp_3_bits_hit` | output | 1 |
| `io_r_resp_3_bits_ppn_0` | output | 36 |
| `io_r_resp_3_bits_pbmt_0` | output | 2 |
| `io_r_resp_3_bits_g_pbmt_0` | output | 2 |
| `io_r_resp_3_bits_perm_0_pf` | output | 1 |
| `io_r_resp_3_bits_perm_0_af` | output | 1 |
| `io_r_resp_3_bits_perm_0_v` | output | 1 |
| `io_r_resp_3_bits_perm_0_d` | output | 1 |
| `io_r_resp_3_bits_perm_0_a` | output | 1 |
| `io_r_resp_3_bits_perm_0_u` | output | 1 |
| `io_r_resp_3_bits_perm_0_x` | output | 1 |
| `io_r_resp_3_bits_perm_0_w` | output | 1 |
| `io_r_resp_3_bits_perm_0_r` | output | 1 |
| `io_r_resp_3_bits_g_perm_0_pf` | output | 1 |
| `io_r_resp_3_bits_g_perm_0_af` | output | 1 |
| `io_r_resp_3_bits_g_perm_0_d` | output | 1 |
| `io_r_resp_3_bits_g_perm_0_a` | output | 1 |
| `io_r_resp_3_bits_g_perm_0_x` | output | 1 |
| `io_r_resp_3_bits_g_perm_0_w` | output | 1 |
| `io_r_resp_3_bits_g_perm_0_r` | output | 1 |
| `io_w_valid` | input | 1 |
| `io_w_bits_wayIdx` | input | 6 |
| `io_w_bits_data_s2xlate` | input | 2 |
| `io_w_bits_data_s1_entry_tag` | input | 35 |
| `io_w_bits_data_s1_entry_asid` | input | 16 |
| `io_w_bits_data_s1_entry_vmid` | input | 14 |
| `io_w_bits_data_s1_entry_n` | input | 1 |
| `io_w_bits_data_s1_entry_pbmt` | input | 2 |
| `io_w_bits_data_s1_entry_perm_d` | input | 1 |
| `io_w_bits_data_s1_entry_perm_a` | input | 1 |
| `io_w_bits_data_s1_entry_perm_g` | input | 1 |
| `io_w_bits_data_s1_entry_perm_u` | input | 1 |
| `io_w_bits_data_s1_entry_perm_x` | input | 1 |
| `io_w_bits_data_s1_entry_perm_w` | input | 1 |
| `io_w_bits_data_s1_entry_perm_r` | input | 1 |
| `io_w_bits_data_s1_entry_level` | input | 2 |
| `io_w_bits_data_s1_entry_v` | input | 1 |
| `io_w_bits_data_s1_entry_ppn` | input | 41 |
| `io_w_bits_data_s1_ppn_low_0` | input | 3 |
| `io_w_bits_data_s1_ppn_low_1` | input | 3 |
| `io_w_bits_data_s1_ppn_low_2` | input | 3 |
| `io_w_bits_data_s1_ppn_low_3` | input | 3 |
| `io_w_bits_data_s1_ppn_low_4` | input | 3 |
| `io_w_bits_data_s1_ppn_low_5` | input | 3 |
| `io_w_bits_data_s1_ppn_low_6` | input | 3 |
| `io_w_bits_data_s1_ppn_low_7` | input | 3 |
| `io_w_bits_data_s1_valididx_0` | input | 1 |
| `io_w_bits_data_s1_valididx_1` | input | 1 |
| `io_w_bits_data_s1_valididx_2` | input | 1 |
| `io_w_bits_data_s1_valididx_3` | input | 1 |
| `io_w_bits_data_s1_valididx_4` | input | 1 |
| `io_w_bits_data_s1_valididx_5` | input | 1 |
| `io_w_bits_data_s1_valididx_6` | input | 1 |
| `io_w_bits_data_s1_valididx_7` | input | 1 |
| `io_w_bits_data_s1_pteidx_0` | input | 1 |
| `io_w_bits_data_s1_pteidx_1` | input | 1 |
| `io_w_bits_data_s1_pteidx_2` | input | 1 |
| `io_w_bits_data_s1_pteidx_3` | input | 1 |
| `io_w_bits_data_s1_pteidx_4` | input | 1 |
| `io_w_bits_data_s1_pteidx_5` | input | 1 |
| `io_w_bits_data_s1_pteidx_6` | input | 1 |
| `io_w_bits_data_s1_pteidx_7` | input | 1 |
| `io_w_bits_data_s1_pf` | input | 1 |
| `io_w_bits_data_s1_af` | input | 1 |
| `io_w_bits_data_s2_entry_tag` | input | 38 |
| `io_w_bits_data_s2_entry_vmid` | input | 14 |
| `io_w_bits_data_s2_entry_n` | input | 1 |
| `io_w_bits_data_s2_entry_pbmt` | input | 2 |
| `io_w_bits_data_s2_entry_ppn` | input | 38 |
| `io_w_bits_data_s2_entry_perm_d` | input | 1 |
| `io_w_bits_data_s2_entry_perm_a` | input | 1 |
| `io_w_bits_data_s2_entry_perm_x` | input | 1 |
| `io_w_bits_data_s2_entry_perm_w` | input | 1 |
| `io_w_bits_data_s2_entry_perm_r` | input | 1 |
| `io_w_bits_data_s2_entry_level` | input | 2 |
| `io_w_bits_data_s2_gpf` | input | 1 |
| `io_w_bits_data_s2_gaf` | input | 1 |
| `io_w_bits_data_fromHwPrefetch` | input | 1 |
| `io_pfClear` | input | 1 |
| `io_access_0_touch_ways_valid` | output | 1 |
| `io_access_0_touch_ways_bits` | output | 6 |
| `io_access_1_touch_ways_valid` | output | 1 |
| `io_access_1_touch_ways_bits` | output | 6 |
| `io_access_2_touch_ways_valid` | output | 1 |
| `io_access_2_touch_ways_bits` | output | 6 |
| `io_access_3_touch_ways_valid` | output | 1 |
| `io_access_3_touch_ways_bits` | output | 6 |
