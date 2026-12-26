# TLB_1 验证规格

基线 `public-9b0eeb0a5 / DefaultConfig`。DUT `mmu/dtlb_load`。合法激励、接口、采样边界和规格来源见[设计规格](../design/dtlb_load.md)。

## 验证计划

| 优先级 | FC | CK | Style | 关联行为 | 检查机制 | 激励 / 前置条件 | 可观察结果 | Coverage / 场景 | 关闭标准 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | FC-PIPE | CK-ENV | Assume | P-ISSUE | 输入监视 | 复位释放后灌入两拍空请求 | 上下文稳定且直通为零 | COV-PIPE / CASE-NORMAL | 每次启动满足约束 |
| P0 | FC-PIPE | CK-VALID | Seq | P-ISSUE | Assertion | 四路连续有效穿插取消和异步复位 | 下拍资格逐路匹配，复位立即清除 | COV-PIPE / CASE-NORMAL | 全部沿零不符 |
| P0 | FC-MAP | CK-ADDR | Seq | P-LOOKUP | Scoreboard | 标签同异、预检越界、权限冲突 | 页号、偏移、类型、异常与两种缺失符合模型 | COV-MAP / CASE-NORMAL | 各源及异常零差异 |
| P1 | FC-RETRY | CK-WRITE | Seq | P-FILL | 影子表 | 空表至满表，返回与延迟栅栏重叠 | 隔开旁路后重查，仅允许写的项可命中 | COV-FILL / CASE-BOUNDARY | 替换及禁写重查一致 |
| P0 | FC-RETRY | CK-WALK | Seq | P-WALK | Assertion | 未命中叠加匹配返回、晚取消、补取冲突和重定向 | 发出与重放按候选和阻塞互斥，页号正确 | COV-WALK / CASE-RECOVERY | 每拍符合且无重复发出 |
| P1 | FC-PIPE | CK-PMP | Seq | P-SIDE | Scoreboard | 交替直通与普通地址，改变发出路数 | 实时地址、命令、特权和两级计数对齐 | COV-SIDE / CASE-BOUNDARY | 所有有效样本零差异 |
| P1 | FC-RETRY | CK-CONFLICT | Cover | P-WALK | Coverage | 占用期间不同页候选被阻塞 | 观察 Retry 且无 Walk | COV-WALK / CASE-RECOVERY | 冲突箱至少一次 |

## 独立运行入口

从仓库根目录执行。

```sh
./scripts/ucv info mmu --dut dtlb_load
./scripts/ucv build mmu --dut dtlb_load --require-unified-baseline
./scripts/ucv run mmu --dut dtlb_load --require-unified-baseline --workers 1
```

本 DUT 的测试源码位于同名 testbench。原始用例结果、覆盖及未决项见[批次报告](evidence/reports/ucagent-9b0eeb0a5.md)。
