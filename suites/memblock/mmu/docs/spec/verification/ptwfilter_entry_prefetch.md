# PTWFilterEntry_3 验证规格

基线 `public-9b0eeb0a5 / DefaultConfig`。DUT `mmu/ptwfilter_entry_prefetch`。合法激励、接口、采样边界和规格来源见[设计规格](../design/ptwfilter_entry_prefetch.md)。

## 验证计划

每条用例以顶层名与 CK 编号联合标识。定向向量没有指定的输入置零，翻译及保护权限由每条用例显式给定。先运行正例，再只改变一个决定性字段作负对照。所有有效响应逐路比对，无效数据不计入覆盖。

| 检查点 | 激励与前置条件 | 独立预期及采样 | 覆盖要求 |
|---|---|---|---|
| CK-ALLOC | 全路并发同键 A=0x12340，模式 0，首路 getGpa=1，其余为 0。再试同页异模式。 | 同键最终只成交一次，普通匹配返回沿前 refill=1 且 getGpa=1。异模式不得合并。 | 各路首发、跨路重复、异模式 |
| CK-CAP | 分别只用一路，ready=0，按各组容量 5、5、6 填不同页，再送一页。 | 按组最低空槽分配，不借其他组空间。排空时只见容量内各键。释放与新分配同拍按旧占用处理，下一拍重试可入。 | 每组空、末槽、溢出和重试 |
| CK-ISSUE | 先高号路 A，再低号路 B，等待两拍后拉高 ready。 | 等待阶段不记成交，低槽成为候选可重选。先 B 后 A，各一次。未返回时重复输入不能再成交。 | ready 连低、低号插入、连续成交 |
| CK-RETURN | 模式 0，ASID=3，A 低三位为 2。先回错 ASID，再回正确 tag=A>>3、level=0、valididx[2]=1，改变全局位。 | 非全局错 ASID 不能回填，正确或全局豁免命中。变更 valididx 为邻位应失配。释放后重投可成交。 | 标识、子页、全局和未发送命中 |
| CK-STAGE | 模式 2，VMID=1。只改二级 tag 或 VMID，随后恢复。另对模式 1、3 复用父级返回匹配条件。 | 仅二级按二级页范围及 VMID 匹配。只改一级标签不能改变模式 2 结果。多命中时只取最低命中槽属性。 | 四种模式、单命中和多命中 |
| CK-CLEAR | 等待时置 flush 并同拍送新键，再解除。另在两沿间拉高 reset。 | 冲刷沿前可见旧请求，沿后无旧成交。异步复位清有效，释放后空拍无请求，新键可接受。 | 已发/待发 × flush/reset |

## 独立运行入口

从仓库根目录执行。

```sh
./scripts/ucv info mmu --dut ptwfilter_entry_prefetch
./scripts/ucv build mmu --dut ptwfilter_entry_prefetch --require-unified-baseline
./scripts/ucv run mmu --dut ptwfilter_entry_prefetch --require-unified-baseline --workers 1
```

本 DUT 的测试源码位于同名 testbench。原始用例结果、覆盖及未决项见[批次报告](evidence/reports/ucagent-9b0eeb0a5.md)。
