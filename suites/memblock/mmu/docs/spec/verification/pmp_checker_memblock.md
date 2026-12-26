# PMPChecker_9 验证规格

基线 `public-9b0eeb0a5 / DefaultConfig`。DUT `mmu/pmp_checker_memblock`。合法激励、接口、采样边界和规格来源见[设计规格](../design/pmp_checker_memblock.md)。

## 验证计划

| 优先级 | FC | CK | Style | 关联行为 | 检查机制 | 激励 / 前置条件 | 可观察结果 | Coverage / 场景 | 关闭标准 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | FC-SAMPLE | CK-INPUT | Assume | P-SAMPLE | 输入监视 | 有效沿驱动查询与策略 | 采样字段已知且稳定 | COV-SAMPLE / CASE-NORMAL | 无输入违例且有接受 |
| P0 | FC-SAMPLE | CK-HOLD | Assert | P-SAMPLE | 记分板 | 连续两笔再空拍改策略 | 顺序更新后保持 | COV-SAMPLE / CASE-NORMAL | 四位逐拍相等 |
| P0 | FC-CHECK | CK-DECODE | Assert | P-MATCH、P-RESULT | 参考模型 | 两表独立命中或失配，遍历命令 | 判定与模型一致 | COV-CMD / CASE-NORMAL | 全命令无差异 |
| P1 | FC-CHECK | CK-EDGE | Cover | P-MATCH、P-RESULT | 定向覆盖 | 重叠、窗口端点及掩码变化 | 首项及失配对应的判定 | COV-EDGE / CASE-BOUNDARY | 所有指定箱命中且无差异 |
| P0 | FC-RESET | CK-CLEAR | Assert | P-RESET | 异步断言 | 有结果后插入复位并恢复 | 分类置位且首笔正确 | COV-RESET / CASE-RECOVERY | 清除及重启比较均一致 |

## 独立运行入口

从仓库根目录执行。

```sh
./scripts/ucv info mmu --dut pmp_checker_memblock
./scripts/ucv build mmu --dut pmp_checker_memblock --require-unified-baseline
./scripts/ucv run mmu --dut pmp_checker_memblock --require-unified-baseline --workers 1
```

本 DUT 的测试源码位于同名 testbench。原始用例结果、覆盖及未决项见[批次报告](evidence/reports/ucagent-9b0eeb0a5.md)。
