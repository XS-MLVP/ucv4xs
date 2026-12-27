# TLBFA UCAgent 复验记录（2026-12-27）

## 范围与身份

- 对象：`mmu/tlbfa`，RTL top `TLBFA`。
- 基线：`public-9b0eeb0a5 / DefaultConfig`。
- 流程：UCAgent 2.7.2 `toffee-ut:ut`。
- 运行：`20261227T190303Z-632621e1`。

## 实际结果

- 全部用例：55 个，48 PASS / 1 FAIL / 6 UNCERTAIN。
- 功能用例：52 个，45 PASS / 1 FAIL / 6 UNCERTAIN；设施自检 3 PASS。
- 49 个 active 场景与 49 个 planned 矩阵项均完成比较。
- 交付汇总：`FAIL`。
- 功能覆盖：9 个覆盖组全部 100%；原生覆盖线 99.96%、分支 99.04%、toggle 99.98%，
  5 个可定位零点按包装器、初始化分支和合法 VMID 域外高位登记为 justified。

唯一 FAIL 为 `tests/test_lookup.py::test_allstage_fake_pte_level_intent`：allStage
fake PTE 与 s2 异常同时存在时，注释意图要求合并 level 3，RTL 实际合并 level 0；仅改变
VPN[18] 后预期命中、实测 `hit=0`。波形在 `t=15` 观测到 `hitVecReg_7=0`。该结果已补充到
[TLBFA-LEVEL3-FAKE-PTE-UNREACHABLE](../../../../bugs/open/TLBFA-LEVEL3-FAKE-PTE-UNREACHABLE.md)，
CASE 分类仍为 `unconfirmed`，等待设计 owner 确认合同。

六个 UNCERTAIN 合同为 `TLBFA-HIT-04`、`TLBFA-PPN-03`、`TLBFA-PREFETCH-01..03`、
`TLBFA-MULTIHIT-01`。静态候选还包括不匹配作用域 `hfence.gvma` 与 refill 同拍、pfClear
优先级、大页 PPN 切片和 touch/refill 并发；这些均未计作已确认 RTL 缺陷。

## 证据边界

完整工作区、生成 RTL、日志与波形保存在忽略的 `results/wtz-ut/263-TLBFA/`。现有
`testbenches/tlbfa/` 已具备 5 个测试文件和 schema2 事务边界，且已有针对实现行为的
fake-PTE 特征化用例；本轮保留该实现，没有用 UCAgent 工程覆盖。当前基线的真实 FAIL 与
合同缺口已写入问题记录，整体仍未达到硬件验收通过。
