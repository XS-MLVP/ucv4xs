# PMPChecker 验证规格

基线 `public-9b0eeb0a5 / DefaultConfig`。DUT `mmu/pmp_checker`。合法激励、接口、采样边界和规格来源见[设计规格](../design/pmp_checker.md)。

## 验证计划

| 优先级 | FC | CK | Style | 关联行为 | 检查机制 | 激励 / 前置条件 | 可观察结果 | Coverage / 场景 | 关闭标准 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | FC-REGION | CK-SELECT | Assert | P-MATCH | Reference model | 两表重叠，切换锁和模式，轮换读写取指 | RESP 与首命中模型一致 | COV-REGION / CASE-BOUNDARY | 全部向量零差异 |
| P0 | FC-DECODE | CK-BITS | Assert | P-RESP | Assertion | 固定地址扫描权限、属性和8码 | RESP 五位等于真值表及属性式 | COV-CMD / CASE-NORMAL | 每个组合逐位相等 |
| P1 | FC-REGION | CK-WINDOW | Cover | P-MATCH | Coverage | 窗口两端内外切换调试 | RESP 呈现空选或配置属性 | COV-REGION / CASE-BOUNDARY | 四地址与两调试值交叉均命中 |

## 独立运行入口

从仓库根目录执行。

```sh
./scripts/ucv info mmu --dut pmp_checker
./scripts/ucv build mmu --dut pmp_checker --require-unified-baseline
./scripts/ucv run mmu --dut pmp_checker --require-unified-baseline --workers 1
```

本 DUT 的测试源码位于同名 testbench。原始用例结果、覆盖及未决项见[批次报告](evidence/reports/ucagent-9b0eeb0a5.md)。
