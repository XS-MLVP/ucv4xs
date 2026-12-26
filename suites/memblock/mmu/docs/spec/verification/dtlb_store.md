# TLB_2 验证规格

基线 `public-9b0eeb0a5 / DefaultConfig`。DUT `mmu/dtlb_store`。合法激励、接口、采样边界和规格来源见[设计规格](../design/dtlb_store.md)。

## 验证计划

| 优先级 | FC | CK | Style | 关联行为 | 检查机制 | 激励 / 前置条件 | 可观察结果 | Coverage / 场景 | 关闭标准 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | FC-PIPE | CK-INPUT | Assume | P-PIPE | Assertion | 复位释放并预热两拍 | Query 有效字段已知，接收端持续采样 | COV-PIPE / CASE-NORMAL | 环境违约零次 |
| P0 | FC-PIPE | CK-ALIGN | Seq | P-PIPE | Scoreboard | 双路连续、空泡、复位穿插 | 下一拍 Reply 和 Protect 对齐，复位清有效，统计按延迟对应 | COV-PIPE / CASE-NORMAL | 全序列零错拍、零计数差 |
| P0 | FC-ADDR | CK-SELECT | Seq | P-LOOKUP | Reference model | 同页不同返回页号、非规范地址、A/D 缺失 | 比较物理地址、PBMT、缺失与异常优先级 | COV-ADDR / CASE-BOUNDARY | 各来源与异常逐位一致 |
| P0 | FC-REFILL | CK-FENCE | Seq | P-WALK | Scoreboard | 冷缺失后分别取消、正常回填、延迟失效撞回填 | 比较 Walk 有效及等待旁路消退后重查的命中 | COV-RETRY / CASE-RECOVERY | 发出及重查零差异 |
| P1 | FC-REFILL | CK-GPA | Cover | P-WALK | Coverage + model | 冷缺失对照双路表命中客户故障、改变 ROB 匹配及重定向 | 核对冷缺失补取位低，区分命中后补取发出、冲突抑制、释放后重试 | COV-GPA / CASE-RECOVERY | 三类事件均命中且模型一致 |

## 独立运行入口

从仓库根目录执行。

```sh
./scripts/ucv info mmu --dut dtlb_store
./scripts/ucv build mmu --dut dtlb_store --require-unified-baseline
./scripts/ucv run mmu --dut dtlb_store --require-unified-baseline --workers 1
```

本 DUT 的测试源码位于同名 testbench。原始用例结果、覆盖及未决项见[批次报告](evidence/reports/ucagent-9b0eeb0a5.md)。
