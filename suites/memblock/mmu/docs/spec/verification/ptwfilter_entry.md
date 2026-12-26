# PTWFilterEntry_1 验证规格

基线 `public-9b0eeb0a5 / DefaultConfig`。DUT `mmu/ptwfilter_entry`。合法激励、接口、采样边界和规格来源见[设计规格](../design/ptwfilter_entry.md)。

## 验证计划

| 优先级 | FC | CK | Style | 关联行为 | 检查机制 | 激励 / 前置条件 | 可观察结果 | Coverage / 场景 | 关闭标准 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0 | FC-INPUT | CK-ENV | Assume | P-ALLOC | 输入检查器 | 解除复位后各路有效 | 采样沿有效键及来源已知 | COV-ALLOC / CASE-NORMAL | 有效向量零未知 |
| P0 | FC-INPUT | CK-ALLOC | Seq | P-ALLOC | Scoreboard | 四路并发、同键异属性、组满同拍释放、响应覆盖 | Ticket 编号和满位、后续发出数及返回属性符合模型 | COV-ALLOC / CASE-NORMAL | 各路分配及抑制零差异 |
| P0 | FC-SEND | CK-ISSUE | Seq | P-ISSUE | Scoreboard | 高号等待时插入低号再拉高 ready | Issue 重选，握手后不重复，未返回仍占位 | COV-SEND / CASE-BOUNDARY | 所有选择与接受日志一致 |
| P1 | FC-SEND | CK-WAIT | Cover | P-ISSUE | Coverage | 空表、全部已发或目标背压 | 分别观察无候选和有效等待 | COV-SEND / CASE-BOUNDARY | 空选与连续等待均命中 |
| P0 | FC-HIT | CK-RETURN | Seq | P-RETURN | 页掩码参考模型 | 改变 Context、模式、层级、低位与有效索引，包含未发项 | Result 有效、首编号、属性、重放及后续释放一致 | COV-HIT / CASE-NORMAL | 命中集合及提示零差异 |
| P1 | FC-HIT | CK-FAST | Seq | P-FAST | 延迟断言 | Early 精确或差一位，叠加普通命中或冲刷 | 次拍 Notice 资格与编号对应采样历史 | COV-FAST / CASE-RECOVERY | 每个样本时序零差异 |
| P0 | FC-CLEAR | CK-CLEAR | Seq | P-CLEAR | Assertion + scoreboard | 非空时异步复位或冲刷并发接受与返回 | 区分沿前输出、清空与首个新请求 | COV-CLEAR / CASE-RECOVERY | 无旧记录复活且新请求可发 |

## 独立运行入口

从仓库根目录执行。

```sh
./scripts/ucv info mmu --dut ptwfilter_entry
./scripts/ucv build mmu --dut ptwfilter_entry --require-unified-baseline
./scripts/ucv run mmu --dut ptwfilter_entry --require-unified-baseline --workers 1
```

本 DUT 的测试源码位于同名 testbench。原始用例结果、覆盖及未决项见[批次报告](evidence/reports/ucagent-9b0eeb0a5.md)。
