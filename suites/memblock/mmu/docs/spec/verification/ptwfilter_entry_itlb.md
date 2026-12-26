# PTWFilterEntry 验证规格

基线 `public-9b0eeb0a5 / DefaultConfig`。DUT `mmu/ptwfilter_entry_itlb`。合法激励、接口、采样边界和规格来源见[设计规格](../design/ptwfilter_entry_itlb.md)。

## 验证计划

| 优先级 | FC | CK | Style | 关联行为 | 检查机制 | 激励 / 前置条件 | 可观察结果 | Coverage / 场景 | 关闭标准 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | FC-ENTRY | CK-INPUT | Assume | P-ALLOC | Assertion | 有效候选到沿 | 键与标志已知 | COV-ENTRY / CASE-NORMAL | 合法轨迹无未知输入 |
| P0 | FC-ENTRY | CK-ALLOC | Seq | P-ALLOC | Scoreboard | 重复改标志、满表同时释放、候选被覆盖 | 后续发射无多余键且首次标志保留 | COV-ENTRY / CASE-NORMAL | 逐键比对零差异 |
| P0 | FC-SEND | CK-SEND | Seq | P-ISSUE | Scoreboard | 多项待发并改变 ready | 每次成交键符合最低编号且无重复 | COV-SEND / CASE-BOUNDARY | 全部握手一致 |
| P1 | FC-SEND | CK-WAIT | Cover | P-ISSUE | Coverage | 空选、背压保持或背压时填低号空位 | 无成交，观察空选、保持或改选 | COV-WAIT / CASE-BOUNDARY | 三类事件均命中 |
| P0 | FC-HIT | CK-HIT | Seq | P-MATCH | Reference model | 四模式下切换 CSR、范围及有效位图 | 回填、选中标志及再探测结果一致 | COV-HIT / CASE-MATCH | 所有分箱零差异 |
| P0 | FC-CANCEL | CK-CLEAR | Seq | P-CLEAR | Assertion | 有在途项时复位或冲刷 | 清空后无旧键发射，新键可握手 | COV-CLEAR / CASE-RECOVERY | 两类恢复无残留 |

## 独立运行入口

从仓库根目录执行。

```sh
./scripts/ucv info mmu --dut ptwfilter_entry_itlb
./scripts/ucv build mmu --dut ptwfilter_entry_itlb --require-unified-baseline
./scripts/ucv run mmu --dut ptwfilter_entry_itlb --require-unified-baseline --workers 1
```

本 DUT 的测试源码位于同名 testbench。原始用例结果、覆盖及未决项见[批次报告](evidence/reports/ucagent-9b0eeb0a5.md)。
