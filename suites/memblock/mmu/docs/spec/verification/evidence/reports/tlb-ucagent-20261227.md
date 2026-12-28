# TLB UCAgent 复验记录（2026-12-27）

## 范围与身份

- 对象：`mmu/tlb`，RTL top `TLB`。
- 基线：`public-9b0eeb0a5 / DefaultConfig`。
- 流程：UCAgent 2.7.2 `toffee-ut:ut`。
- 运行：`20261227T014300Z-6aa852cd`。

## 实际结果

- 功能用例：30 PASS，0 FAIL，0 ERROR。
- 基础设施自检：2 PASS。
- 交付汇总：`INCOMPLETE`，不是硬件验收通过。

全部实际执行节点通过，但以下范围仍未被独立合同确认：

- 未确认要求：`TLB-ADDR-01`、`TLB-GPADDR-01`、`TLB-PBMT-01`、`TLB-FLUSH-01`、
  `TLB-FLUSH-02`、`TLB-CSRFLUSH-01`、`TLB-PREFETCH-01`、`TLB-PTRMASK-01`、
  `TLB-PREFAULT-01`、`TLB-STAGE2-OPEN-01`。
- 静态候选：`S-PMM-1`、`S-NEEDGPA-1`、`S-FA-MULTIHIT-1`、`S-FA-PFCLEAR-1`、
  `S-DELAY-SFENCE-1`、`S-DELAY-CSR-1`。静态候选未计作动态缺陷。

## 证据边界

本记录只陈述该轮 UCAgent 运行结果。生成的完整工作区、日志和波形保存在忽略的
`results/wtz-ut/41-TLB/`，不随 Git 发布；本轮没有确认的 RTL 缺陷，因此没有新增
问题记录。上述未确认要求和静态候选仍需设计负责人补充独立合同后再验证。
