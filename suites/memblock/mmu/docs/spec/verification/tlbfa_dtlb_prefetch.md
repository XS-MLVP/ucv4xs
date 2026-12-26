# TLBFA_3 验证规格

基线 `public-9b0eeb0a5 / DefaultConfig`。DUT `mmu/tlbfa_dtlb_prefetch`。合法激励、接口、采样边界和规格来源见[设计规格](../design/tlbfa_dtlb_prefetch.md)。

## 验证计划

每条用例以顶层名与 CK 编号联合标识。定向向量没有指定的输入置零，翻译及保护权限由每条用例显式给定。先运行正例，再只改变一个决定性字段作负对照。所有有效响应逐路比对，无效数据不计入覆盖。

| 检查点 | 激励与前置条件 | 独立预期及采样 | 覆盖要求 |
|---|---|---|---|
| CK-COLD | 复位释放后全路并发查询不同 VPN。 | 下一拍每个参与路均 miss，空泡期间即使保留旧 hit 也不消费。 | 逐路和 3 路并发 |
| CK-SECTOR | 模式 0，ASID=3。写 4 KiB 叶项，tag=0x2468，valididx 仅位 2，条目 ppn 端口填 0x34560 >> 3，ppn_low[2]=5，V/R/A=1。 | 写后隔一拍同时查询 VPN 0x12342 和 0x12343。仅前者命中，PPN=0x34565。轮转所有读路。 | 8 个子页、同页并发与异页并发 |
| CK-ID | 非全局命中后单改 ASID，再恢复。对虚拟模式单改 VMID。 | 标识不符导致失配。全局项豁免 ASID，非零模式仍核 VMID。 | 全局/非全局 × ASID/VMID |
| CK-PAGE | 独立复位后写 level 1、2、3 对齐大页，切换 VPN 边界内外，子项位全有效。 | 命中 PPN 低 9、18、27 位分别来自读 VPN。边界外不能命中该项。N=1 零级按低 4 位替换。 | 四级、N、末页和相邻页 |
| CK-CLEAR | 已命中后施加普通全局 sfence，rs1=rs2=1，hv=hg=0。读与栅栏错开，再测同拍。 | 沿后新读失配，旧读单独按采样历史判断。复位后重写可命中。 | 已命中、冲刷、恢复 |
| CK-COLLISION | 同拍读写同一目标路，再单独发起新读。 | 旧目标从当拍比较排除，新值不做同沿旁路。下次读才可消费新值。 | 同路、异路、跨路无串扰 |
| CK-WAY | way 0 和 47 分别写入，相隔一拍后读。对重复标签构造双命中。 | 单命中触摸对应编号。冲突不得任选一路返回有效翻译，等待反馈清除后重查。 | 首末 way、双命中和恢复 |

## 独立运行入口

从仓库根目录执行。

```sh
./scripts/ucv info mmu --dut tlbfa_dtlb_prefetch
./scripts/ucv build mmu --dut tlbfa_dtlb_prefetch --require-unified-baseline
./scripts/ucv run mmu --dut tlbfa_dtlb_prefetch --require-unified-baseline --workers 1
```

本 DUT 的测试源码位于同名 testbench。原始用例结果、覆盖及未决项见[批次报告](evidence/reports/ucagent-9b0eeb0a5.md)。
