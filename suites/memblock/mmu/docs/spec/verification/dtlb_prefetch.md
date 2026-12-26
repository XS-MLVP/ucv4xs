# TLB_3 验证规格

基线 `public-9b0eeb0a5 / DefaultConfig`。DUT `mmu/dtlb_prefetch`。合法激励、接口、采样边界和规格来源见[设计规格](../design/dtlb_prefetch.md)。

## 验证计划

| 优先级 | FC | CK | Style | 关联行为 | 检查机制 | 激励 / 前置条件 | 可观察结果 | Coverage / 场景 | 关闭标准 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | FC-PIPE | CK-ENV | Assume | P-PIPE | 输入监视 | 配置预热，三路独立激励 | 沿前有效输入已知 | COV-PIPE / CASE-NORMAL | 输入违规零次 |
| P0 | FC-PIPE | CK-PIPE | Assert | P-PIPE | 时序断言 | 连续三路后插空拍 | 次拍有效向量及保护地址一致 | COV-PIPE / CASE-NORMAL | 各路零错拍 |
| P0 | FC-DATA | CK-DATA | Seq | P-XLATE | 翻译模型 | 改变模式、权限、偏移和 PBMT | 比对直达、翻译地址与异常优先级 | COV-DATA / CASE-NORMAL | 所有有效样本零差异 |
| P0 | FC-WALK | CK-WALK | Seq | P-WALK | 历史记分板 | 同页返回错开零到两拍，注入 GPF 和重定向 | 比对旁路页号、缺失、补查及来源 | COV-WALK / CASE-BOUNDARY | 零漏发或重复发出 |
| P1 | FC-WALK | CK-BLOCK | Cover | P-WALK | 交叉覆盖 | 占用时送异页或并发返回 | 有效缺失但补查受抑 | COV-WALK / CASE-BOUNDARY | 每种抑制样本至少一次 |
| P0 | FC-TABLE | CK-TABLE | Seq | P-STORE | 表项模型 | 预填后加入延迟栅栏、变化、复位 | 隔拍重查与模型一致 | COV-TABLE / CASE-RECOVERY | 无旧命中及误写 |

## 独立运行入口

从仓库根目录执行。

```sh
./scripts/ucv info mmu --dut dtlb_prefetch
./scripts/ucv build mmu --dut dtlb_prefetch --require-unified-baseline
./scripts/ucv run mmu --dut dtlb_prefetch --require-unified-baseline --workers 1
```

本 DUT 的测试源码位于同名 testbench。原始用例结果、覆盖及未决项见[批次报告](evidence/reports/ucagent-9b0eeb0a5.md)。
