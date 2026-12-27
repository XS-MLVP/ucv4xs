# TlbStorageWrapper UCAgent 复验记录（2026-12-27）

## 范围与身份

- 对象：`mmu/wrapper`，RTL top `TlbStorageWrapper`，包含真实 `TLBFA` 子块。
- 基线：`public-9b0eeb0a5 / DefaultConfig`。
- 流程：UCAgent 2.7.2 `toffee-ut:ut`。
- 运行：`20261227T185524Z-261f066c`。

## 实际结果

- 全部用例：25 个，24 PASS / 1 FAIL。
- 功能用例：22 个，21 PASS / 1 FAIL；设施自检 3 PASS。
- 交付汇总：`FAIL`。
- 未确认要求：`FC-PF-01`、`FC-MULTIHIT-01`。
- 静态候选：`S-PLRU-1` 已排除；`S-PLRU-B2B-1` 归因为 `rtl`；其余
  `S-PORT-CROP-1`、`S-HFENCE-1`、`S-FAKE-PTE-1`、`S-PF-1` 保持 `unconfirmed`。

唯一 FAIL 为
`tests/test_reset_and_replace.py::test_back_to_back_refills_use_updated_victim`。
四笔背靠背回填使用 touch 更新前的 victim，第二笔覆盖第一笔、第四笔覆盖第三笔；查询
VPN `0x38000` 时预期 `hit=1`、实测 `hit=0`。该结果已登记为
[TLB-STORAGE-WRAPPER-BACK-TO-BACK-PLRU](../../../../bugs/open/TLB-STORAGE-WRAPPER-BACK-TO-BACK-PLRU.md)。

## 证据边界

完整工作区、生成 RTL、日志与波形保存在忽略的
`results/wtz-ut/262-TlbStorageWrapper/`。现有 `testbenches/wrapper/` 的 8 个用例覆盖
透传、PLRU、失效和位翻转，且已通过事务边界审计；本轮保留该实现，没有用 UCAgent 工程
覆盖。背靠背 victim 失败由问题记录承接，后续修复后需把该反例补入现有 wrapper 回归。
