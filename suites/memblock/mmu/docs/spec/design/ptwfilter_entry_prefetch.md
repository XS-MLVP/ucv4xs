# PTWFilterEntry_3 设计规格

基线 `public-9b0eeb0a5`，DefaultConfig，单核。真实顶层 `PTWFilterEntry_3`。RTL 文件 `PTWFilterEntry_3.sv`，SHA-256 为 `4c06702a7eb6a5f80ed56035b1134d09f05f044b290114721ff7bc2f788765ce`。

| 参考规格 | 输入文件 SHA-256 |
|---|---|
| `PTWFilterEntry_design_document_zh.md` | `3981c58a235cce65a9ac3937da9ea1e52c7404b2c2d74cd7ae47c444b70f52fa` |
| `PTWFilter_design_document_zh.md` | `3607818694f3fe55fbca1ff09b6fc367a8dca4e147fac3b16b760b1e71c54138` |

## 合同与判定范围

本单元是 `PTWFilter_1` 的预取请求组，入口 3 路，出口一路。按路使用槽 0–4、5–9、10–15，容量分别为 5、5、6。按 `(vpn[37:0], s2xlate[1:0])` 去重，GPA 请求和预取标志保留首笔。无输入 ready、Ticket、fastResp 或 fastHint 引脚。请求被抑制时，恢复后重投由环境负责。

高有效异步复位，释放后用空拍建立历史。先观察上升沿前组合输出，随后更新影子表。新分配在沿后才进入候选。输出只在 valid 与 ready 同高的沿成交。普通响应按沿前记录比对，未发项亦可被释放。flush 在采样沿使全部占用失效。

本文件依据同族和父级规格推导，接口以本顶层的生成 RTL 为准。父级控制时延只在父级施加。实现细节用于回归比对，缺乏独立依据时列为待设计确认。失败须保留向量、实际沿和差异，不据此直接认定架构缺陷。

## 验证策略与 Testplan

每条用例以顶层名与 CK 编号联合标识。定向向量没有指定的输入置零，翻译及保护权限由每条用例显式给定。先运行正例，再只改变一个决定性字段作负对照。所有有效响应逐路比对，无效数据不计入覆盖。

| 检查点 | 激励与前置条件 | 独立预期及采样 | 覆盖要求 |
|---|---|---|---|
| CK-ALLOC | 全路并发同键 A=0x12340，模式 0，首路 getGpa=1，其余为 0。再试同页异模式。 | 同键最终只成交一次，普通匹配返回沿前 refill=1 且 getGpa=1。异模式不得合并。 | 各路首发、跨路重复、异模式 |
| CK-CAP | 分别只用一路，ready=0，按各组容量 5、5、6 填不同页，再送一页。 | 按组最低空槽分配，不借其他组空间。排空时只见容量内各键。释放与新分配同拍按旧占用处理，下一拍重试可入。 | 每组空、末槽、溢出和重试 |
| CK-ISSUE | 先高号路 A，再低号路 B，等待两拍后拉高 ready。 | 等待阶段不记成交，低槽成为候选可重选。先 B 后 A，各一次。未返回时重复输入不能再成交。 | ready 连低、低号插入、连续成交 |
| CK-RETURN | 模式 0，ASID=3，A 低三位为 2。先回错 ASID，再回正确 tag=A>>3、level=0、valididx[2]=1，改变全局位。 | 非全局错 ASID 不能回填，正确或全局豁免命中。变更 valididx 为邻位应失配。释放后重投可成交。 | 标识、子页、全局和未发送命中 |
| CK-STAGE | 模式 2，VMID=1。只改二级 tag 或 VMID，随后恢复。另对模式 1、3 复用父级返回匹配条件。 | 仅二级按二级页范围及 VMID 匹配。只改一级标签不能改变模式 2 结果。多命中时只取最低命中槽属性。 | 四种模式、单命中和多命中 |
| CK-CLEAR | 等待时置 flush 并同拍送新键，再解除。另在两沿间拉高 reset。 | 冲刷沿前可见旧请求，沿后无旧成交。异步复位清有效，释放后空拍无请求，新键可接受。 | 已发/待发 × flush/reset |

## 退出条件

每条 CK 的正例和负对照各出现至少一次，记录完整输入、预期、采样沿、实测和首个不符。按路、模式与边界分别留覆盖计数。时序模块在取消后加新事务，证明恢复。组合模块同一输入重访时逐位相等。仍缺独立依据、未观察的覆盖箱、未执行和失败均分列。这里只定义用例，不授予通过结论。

## 当前 RTL 端口核对表

| 引脚 | 方向 | 位宽 |
|---|---|---:|
| `clock` | input | 1 |
| `reset` | input | 1 |
| `io_csr_satp_asid` | input | 16 |
| `io_csr_vsatp_asid` | input | 16 |
| `io_csr_hgatp_vmid` | input | 16 |
| `io_tlb_req_0_valid` | input | 1 |
| `io_tlb_req_0_bits_vpn` | input | 38 |
| `io_tlb_req_0_bits_s2xlate` | input | 2 |
| `io_tlb_req_0_bits_getGpa` | input | 1 |
| `io_tlb_req_0_bits_fromHwPrefetch` | input | 1 |
| `io_tlb_req_1_valid` | input | 1 |
| `io_tlb_req_1_bits_vpn` | input | 38 |
| `io_tlb_req_1_bits_s2xlate` | input | 2 |
| `io_tlb_req_1_bits_getGpa` | input | 1 |
| `io_tlb_req_1_bits_fromHwPrefetch` | input | 1 |
| `io_tlb_req_2_valid` | input | 1 |
| `io_tlb_req_2_bits_vpn` | input | 38 |
| `io_tlb_req_2_bits_s2xlate` | input | 2 |
| `io_tlb_req_2_bits_getGpa` | input | 1 |
| `io_tlb_req_2_bits_fromHwPrefetch` | input | 1 |
| `io_ptw_req_0_ready` | input | 1 |
| `io_ptw_req_0_valid` | output | 1 |
| `io_ptw_req_0_bits_vpn` | output | 38 |
| `io_ptw_req_0_bits_s2xlate` | output | 2 |
| `io_ptw_resp_valid` | input | 1 |
| `io_ptw_resp_bits_s2xlate` | input | 2 |
| `io_ptw_resp_bits_s1_entry_tag` | input | 35 |
| `io_ptw_resp_bits_s1_entry_asid` | input | 16 |
| `io_ptw_resp_bits_s1_entry_vmid` | input | 14 |
| `io_ptw_resp_bits_s1_entry_n` | input | 1 |
| `io_ptw_resp_bits_s1_entry_perm_g` | input | 1 |
| `io_ptw_resp_bits_s1_entry_level` | input | 2 |
| `io_ptw_resp_bits_s1_addr_low` | input | 3 |
| `io_ptw_resp_bits_s1_valididx_0` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_1` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_2` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_3` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_4` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_5` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_6` | input | 1 |
| `io_ptw_resp_bits_s1_valididx_7` | input | 1 |
| `io_ptw_resp_bits_s2_entry_tag` | input | 38 |
| `io_ptw_resp_bits_s2_entry_vmid` | input | 14 |
| `io_ptw_resp_bits_s2_entry_n` | input | 1 |
| `io_ptw_resp_bits_s2_entry_level` | input | 2 |
| `io_flush` | input | 1 |
| `io_refill` | output | 1 |
| `io_getGpa` | output | 1 |
| `io_fromHwPrefetch` | output | 1 |
