# PMP UCAgent 复验记录（2026-12-27）

## 范围与身份

- 对象：`mmu/pmp`，RTL top `PMP`。
- 基线：`public-9b0eeb0a5 / DefaultConfig`。
- 流程：UCAgent 2.7.2 `toffee-ut:ut`。
- 运行：`20261227T184905Z-aaabbf8c`。

## 实际结果

- 功能用例：17 PASS，0 FAIL，0 ERROR。
- 基础设施自检：5 PASS。
- 交付汇总：`INCOMPLETE`，不是硬件验收通过。

全部实际执行节点通过，但以下合同项未获独立确认：

- 未确认要求：`FC-PMP-CFG-WARL`、`FC-PMP-ADDR-FIELD`、`FC-PMA-CFG`、
  `FC-PMA-LOCK`、`FC-RESET-PMP-ZERO`、`FC-RESET-PMA`、`FC-MASK-NAPOT`、
  `FC-MASK-NONNAPOT`、`FC-CSR-UNHANDLED`、`FC-WRITE-TIMING`。
- 静态候选：`S-PMP-MASK-BIT45`；`S-RESET-PMA` 属于范围外，未计作动态缺陷。

## 证据边界

本记录只陈述该轮 UCAgent 独立工程的结果。完整工作区、生成 RTL、日志与波形保存在忽略的
`results/wtz-ut/260-PMP/`，不随 Git 发布。现有 `testbenches/pmp/` 已具备 schema2 实现和
事务边界，本轮没有用它替代或覆盖 UCAgent 工程；后续需要把上述未确认要求补成独立合同，
再决定是否将新增场景合入现有 testbench。
