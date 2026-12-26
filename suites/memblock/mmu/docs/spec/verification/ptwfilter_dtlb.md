# PTWFilter_1 验证规格

基线 `public-9b0eeb0a5 / DefaultConfig`。DUT `mmu/ptwfilter_dtlb`。合法激励、接口、采样边界和规格来源见[设计规格](../design/ptwfilter_dtlb.md)。

## 验证计划

| 优先级 | FC | CK | Style | 关联行为 | 检查机制 | 激励 / 前置条件 | 可观察结果 | Coverage / 场景 | 关闭标准 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | FC-INPUT | CK-ENV | Assume | P-ALLOC | Assertion | 复位排空后有效提交 | 提交键与属性已知 | COV-IN / CASE-NORMAL | 输入日志零违规 |
| P0 | FC-SEND | CK-SEND | Seq | P-ALLOC、P-ISSUE | Scoreboard | 并行同键、异键及三组竞争 | 分配提示、握手键与轮转顺序符合模型 | COV-SEND / CASE-NORMAL | 逐笔零差异 |
| P1 | FC-SEND | CK-WAIT | Cover | P-ALLOC、P-ISSUE | Coverage + scoreboard | 空表、分区满、背压再加低号键 | 空选无效，等待未取走，满时无新键 | COV-WAIT / CASE-BOUNDARY | 各箱有一致快照 |
| P0 | FC-MATCH | CK-FILL | Seq | P-RETURN | Scoreboard | 连续返回、变更标识、大页多命中与故障 | 组向量、载荷、来源与两种提示对齐 | COV-FILL / CASE-NORMAL | 逐拍零差异 |
| P0 | FC-CANCEL | CK-CLEAR | Assert | P-CLEAR | Assertion | 在途时复位或五类事件与返回交叠 | 清空后旧候选消失，新提交可见 | COV-CLEAR / CASE-RECOVERY | 所有清除窗口零违反 |

## 独立运行入口

从仓库根目录执行。

```sh
./scripts/ucv info mmu --dut ptwfilter_dtlb
./scripts/ucv build mmu --dut ptwfilter_dtlb --require-unified-baseline
./scripts/ucv run mmu --dut ptwfilter_dtlb --require-unified-baseline --workers 1
```

本 DUT 的测试源码位于同名 testbench。原始用例结果、覆盖及未决项见[批次报告](evidence/reports/ucagent-9b0eeb0a5.md)。
